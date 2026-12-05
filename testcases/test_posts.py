"""测试 /posts 接口"""

import pytest

# JSONPlaceholder 数据集固定为 1-100 共 100 条，边界由数据集本身决定。
POST_ID_MIN = 1
POST_ID_MAX = 100
POST_ID_OUT_OF_RANGE = 101
POST_COUNT = 100


def assert_post_shape(post, post_id):
    """校验单篇文章的响应结构与主键，不只看状态码。"""
    assert isinstance(post, dict), f"期望返回对象，实际为 {type(post).__name__}"
    assert {"userId", "id", "title", "body"} <= post.keys(), f"字段缺失: {post.keys()}"
    assert post["id"] == post_id, f"返回的 id 与请求不一致: {post['id']} != {post_id}"


class TestPosts:
    """测试 /posts 接口"""

    def test_get_all_posts(self, api_client):
        """获取所有文章，验证返回 200、数量准确且每条字段完整"""
        response = api_client.get("posts")
        assert response.status_code == 200
        posts = response.json()
        assert isinstance(posts, list)
        assert len(posts) == POST_COUNT
        assert all({"userId", "id", "title", "body"} <= post.keys() for post in posts)

    # ── 类 1：合法边界值，必须 200 且内容正确 ────────────────────────────
    @pytest.mark.parametrize("post_id", [POST_ID_MIN, POST_ID_MAX])
    def test_get_post_by_id_boundary(self, api_client, post_id):
        """数据集上下界的合法 id 应命中资源，且返回内容与请求一致"""
        response = api_client.get(f"posts/{post_id}")
        assert response.status_code == 200
        assert_post_shape(response.json(), post_id)

    @pytest.mark.parametrize("post_id", [2, 50])
    def test_get_post_by_id_normal(self, api_client, post_id):
        """常规合法 id 的抽样校验"""
        response = api_client.get(f"posts/{post_id}")
        assert response.status_code == 200
        assert_post_shape(response.json(), post_id)

    # ── 类 2：越界整数，应 404 且响应体为空对象 ──────────────────────────
    @pytest.mark.parametrize("post_id", [0, POST_ID_OUT_OF_RANGE, 999999, -1])
    def test_get_post_by_id_out_of_range(self, api_client, post_id):
        """整数但超出 1-100 范围时，服务端应判定资源不存在"""
        response = api_client.get(f"posts/{post_id}")
        assert response.status_code == 404
        assert response.json() == {}

    # ── 类 3：非整数字面量，应 404 ──────────────────────────────────────
    @pytest.mark.parametrize("post_id", ["abc", "1.5", "001", "null", "true", "[]"])
    def test_get_post_by_id_not_a_number(self, api_client, post_id):
        """非整数字面量无法对应任何资源，应返回 404"""
        response = api_client.get(f"posts/{post_id}")
        assert response.status_code == 404
        assert response.json() == {}

    # ── 类 4：注入与穿越载荷 ────────────────────────────────────────────
    # 注意边界：GET /posts/{id} 不执行 SQL、不读写文件系统，这些载荷之所以
    # 返回 404，是因为它们不是合法整数、无法匹配路由，而不是服务端做了
    # 注入防护。本组用例只验证「非法路由输入不会命中资源」，不能作为
    # SQL 注入 / XSS / 路径穿越防护的证据。真正的注入测试需要被测服务具备
    # 数据库与文件访问，并配合可观测的 Mock 服务单独设计。
    @pytest.mark.parametrize(
        "post_id",
        ["1' OR '1'='1", "1; DROP TABLE posts;", "<script>alert(1)</script>", "../admin", "..\\admin"],
    )
    def test_get_post_by_id_injection_payload_is_rejected(self, api_client, post_id):
        """攻击性载荷应被当作非法 id 挡掉，不得命中任何资源"""
        response = api_client.get(f"posts/{post_id}")
        assert response.status_code == 404
        assert response.json() == {}

    # ── 类 5：服务端实际存在的异常分支 ──────────────────────────────────
    def test_get_post_by_id_null_byte_returns_400(self, api_client):
        """含空字节的字面量会被服务端直接拒绝为 400，与普通 404 区分开"""
        response = api_client.get("posts/%00")
        assert response.status_code == 400

    def test_create_post(self, api_client):
        """创建文章，验证返回 201 且响应回显了全部入参"""
        new_post = {"title": "测试文章标题", "body": "这是测试文章的内容", "userId": 1}
        response = api_client.post("posts", data=new_post)
        assert response.status_code == 201
        result = response.json()
        assert result["title"] == new_post["title"]
        assert result["body"] == new_post["body"]
        assert result["userId"] == new_post["userId"]
