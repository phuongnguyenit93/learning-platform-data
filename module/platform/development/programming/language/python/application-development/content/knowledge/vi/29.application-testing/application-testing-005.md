# Dùng test client của framework đã chọn để nghiệm thu hợp đồng HTTP, xác thực, phân quyền và truy cập chéo người dùng

> **Trọng tâm bài học:** Dùng test client trong tiến trình để nghiệm thu đồng thời hợp đồng HTTP, danh tính, quyền chức năng và quyền trên tài nguyên của ứng dụng mô phỏng được sở hữu. **Nguyên tắc cốt lõi:** Mỗi ca phải có kết quả mong đợi độc lập từ chính sách, kiểm tra cả thành công hợp lệ lẫn từ chối mặc định và xác nhận dữ liệu chỉ thay đổi khi được phép.

## Mục tiêu học tập

- Chuyển yêu cầu HTTP thành bộ tiêu chí về trạng thái, JSON, header và thay đổi dữ liệu.
- Phân biệt xác thực danh tính, quyền theo vai trò và quyền trên từng tài nguyên.
- Thiết kế fixture độc lập cho nhiều người dùng mà không trộn trạng thái.
- Kiểm chứng cả thao tác hợp lệ và các kết quả từ chối mặc định đã quy định.
- Xác định chính xác bộ test trong tiến trình chứng minh được gì và chưa chứng minh được gì.

Một route trả về `200` trong trình duyệt của người phát triển chưa đủ để được nghiệm thu. Với cùng một tài nguyên, ứng dụng cần trả đúng nội dung cho người có quyền, từ chối đúng cách với người không có quyền và giữ nguyên dữ liệu khi thao tác bị từ chối. Những quyết định đó phải trở thành hợp đồng có thể kiểm tra lặp lại trước khi đóng gói và phát hành ứng dụng Python.

Bài này chọn **Flask và pytest**, dùng ứng dụng mô phỏng do nhóm phát triển sở hữu cùng test client chạy trong tiến trình. Toàn bộ danh tính, thông tin xác thực giả và tài nguyên đều được khai báo trước trong fixture. Mục tiêu là nghiệm thu hành vi đúng của các route đã được bảo vệ, không phải tìm kiếm điểm yếu hay thử nghiệm trên hệ thống đang hoạt động.

## 1. Ranh giới nghiệm thu: đi qua HTTP của ứng dụng, không mở máy chủ

Test client của Flask gửi yêu cầu vào ứng dụng mà không cần chạy máy chủ thật. Các API dùng trong bài gồm `app.test_client()`, phương thức gửi yêu cầu và đối tượng response. [Flask: Testing Flask Applications](https://flask.palletsprojects.com/en/stable/testing/).

```mermaid
flowchart TD
    A["pytest: ca và fixture đã khai báo"] --> B["Flask test client trong tiến trình"]
    B --> C["Hook xác thực danh tính fixture"]
    C --> D{"Có danh tính hợp lệ?"}
    D -->|Không| E["401 và dữ liệu không đổi"]
    D -->|Có| F["Route kiểm tra sở hữu và vai trò"]
    F --> G{"Được phép thực hiện?"}
    G -->|Không| H["403 hoặc 404 theo hợp đồng; dữ liệu không đổi"]
    G -->|Có| I["Đọc hoặc sửa kho dữ liệu fixture"]
    E --> J["Response JSON và after_request"]
    H --> J
    I --> J
    J --> K["Assertion HTTP và hậu trạng thái"]
```

Sơ đồ mô tả các endpoint `/api/` đã nêu; `/healthz` là ngoại lệ công khai được chỉ định rõ, không đi qua nhánh yêu cầu xác thực này.

Đây là kiểm thử tích hợp ở biên ứng dụng: test không gọi trực tiếp hàm view và không thay thế hàm quyết định phân quyền. Nó kiểm tra việc ghép các thành phần của ứng dụng qua một giao diện giống HTTP. Test client nền tảng của Flask dựa trên Werkzeug; chi tiết request/response dành cho kiểm thử được mô tả tại [Werkzeug: Testing WSGI Applications](https://werkzeug.palletsprojects.com/en/stable/test/).

Giới hạn phải giữ rõ:

| Bộ test này kiểm tra | Không suy ra từ bộ test này |
|---|---|
| Routing, hook, JSON và chính sách quyền của ứng dụng mô phỏng | Cấu hình reverse proxy, TLS hoặc máy chủ WSGI khi triển khai |
| Ánh xạ thông tin xác thực fixture sang danh tính fixture | Quy trình đăng nhập thực, chữ ký token, vòng đời token hoặc nhà cung cấp danh tính |
| Quy tắc sở hữu và vai trò trên các bản ghi đã khai báo | Ràng buộc, giao dịch và cách ly của cơ sở dữ liệu thật |
| Kết quả đồng bộ khi trả response | Tác vụ nền, thư điện tử hoặc dịch vụ bên ngoài |

Không có URL bên ngoài, không gọi mạng, không dùng tài khoản thật và không chạy `app.run()`. Các đoạn mã dưới đây là mẫu để đọc và xây dựng bộ nghiệm thu trong kho học tập riêng. Bài không đưa ra kết quả đã chạy hay số test đã vượt qua.

## 2. Viết chính sách trước khi viết assertion

### 2.1. Ba câu hỏi khác nhau

1. **Xác thực:** yêu cầu hiện tại gắn với danh tính nào?
2. **Phân quyền chức năng:** vai trò đó có được thực hiện thao tác này không?
3. **Phân quyền tài nguyên:** danh tính đó có quyền trên đúng bản ghi đang được yêu cầu không?

Trong ví dụ, “đã xác thực” không đồng nghĩa “được sửa”, và “được sửa ghi chú của mình” không đồng nghĩa “được sửa mọi ghi chú”. Vai trò `auditor` chỉ có quyền xem số lượng tổng hợp được cho phép, không có quyền đọc nội dung ghi chú của người khác.

Quy tắc mặc định từ chối của mô hình:

- Chỉ endpoint sức khỏe `health` được công khai.
- Các endpoint còn lại cần thông tin xác thực fixture được ứng dụng nhận biết.
- Đọc ghi chú cần là chủ sở hữu.
- Sửa ghi chú cần **đồng thời** là chủ sở hữu và có vai trò `editor`.
- Xem tổng hợp cần vai trò `auditor`.
- Không có quyền ngầm do biết mã tài nguyên hoặc do có một vai trò khác.

### 2.2. Danh tính và tài nguyên đã phân công

Tất cả dữ liệu trong bảng là giả, chỉ có ý nghĩa bên trong ứng dụng mô phỏng này.

| Tên fixture | Subject do ứng dụng xác định | Vai trò | Header xác thực giả đã cấp |
|---|---|---|---|
| `an` | `user-an` | `editor` | `Authorization: Bearer fixture-an` |
| `binh` | `user-binh` | `reader` | `Authorization: Bearer fixture-binh` |
| `chi` | `user-chi` | `auditor` | `Authorization: Bearer fixture-chi` |

| Mã tài nguyên cố định | Chủ sở hữu | Tiêu đề ban đầu |
|---|---|---|
| `note-an` | `user-an` | `Kế hoạch của An` |
| `note-binh` | `user-binh` | `Ghi chú của Bình` |

Các ca truy cập chéo dùng chính hai mã đã biết này và xác nhận ứng dụng trả kết quả từ chối theo hợp đồng. Không có bước suy đoán mã, liệt kê mã, tìm tài nguyên mới hoặc thay đổi cơ chế bảo vệ.

### 2.3. Hợp đồng HTTP của mô hình

Tất cả response của các thao tác `/api/` đã liệt kê trong mô hình có `Content-Type` biểu diễn JSON và `Cache-Control: no-store`. Response thành công dùng khóa `data`; response lỗi nghiệp vụ dùng cấu trúc lồng `error` rồi `code`, chẳng hạn `{"error": {"code": "forbidden"}}`. Nội dung ghi chú chỉ công khai hai trường `id`, `title`, không công khai `owner_id` hay dữ liệu xác thực. Hợp đồng này không quy định response cho đường dẫn hay phương thức ngoài danh sách; bài không bổ sung ca khám phá các đường dẫn đó.

| Endpoint và phương thức | Điều kiện | Kết quả cần nghiệm thu |
|---|---|---|
| `GET /healthz` | Không cần xác thực | `200`, `{"status": "ok"}` |
| `GET /api/me` | Một trong ba danh tính đã cấp | `200`, đúng `id` và `role` của danh tính đó |
| `GET /api/notes` | Đã xác thực | `200`, danh sách chỉ gồm ghi chú thuộc người gọi |
| `GET /api/notes/<note_id>` | Là chủ sở hữu | `200`, đúng biểu diễn công khai của ghi chú |
| `PATCH /api/notes/<note_id>` | Chủ sở hữu, vai trò `editor`, nội dung hợp lệ | `200`, tiêu đề được cập nhật; chỉ bản ghi đó thay đổi |
| `PATCH /api/notes/note-binh` | Bình có vai trò `reader` | `403`, mã `forbidden`, dữ liệu không đổi |
| Đọc hoặc sửa ghi chú fixture không thuộc người gọi | Đã xác thực nhưng không sở hữu | `404`, mã `not_found`, dữ liệu không đổi |
| `GET /api/audit` | Chi có vai trò `auditor` | `200`, `{"data": {"note_count": 2}}` |
| `GET /api/audit` | An hoặc Bình | `403`, mã `forbidden` |
| Mọi thao tác `/api/` đã nêu | Không gửi thông tin xác thực | `401`, mã `authentication_required`, có `WWW-Authenticate` |

`401` dành cho yêu cầu thiếu thông tin xác thực hợp lệ và đi kèm challenge `WWW-Authenticate`. `403` thể hiện từ chối thực hiện yêu cầu. `404` cũng có thể dùng khi máy chủ không muốn công khai sự tồn tại của tài nguyên. Bài chọn `404` cho ghi chú không thuộc người gọi; đây là quyết định hợp đồng của ứng dụng, không phải mọi framework đều tự chọn như vậy. [RFC 9110, các mục 15.5.2, 15.5.4, 15.5.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2).

Thứ tự kiểm tra đã thống nhất là: xác thực → xác định ghi chú thuộc người gọi → xét vai trò sửa → kiểm tra nội dung → ghi dữ liệu. Vì vậy Bình sửa ghi chú của mình nhận `403`; Bình sửa ghi chú của An nhận `404`. Test phải phản ánh quyết định này, không chấp nhận tùy ý một mã bất kỳ trong nhóm `4xx`.

## 3. Sản phẩm mẫu: bộ nghiệm thu HTTP cho ghi chú nội bộ

Kịch bản đầu-cuối dùng ba danh tính và hai ghi chú ở mục 2.2. An cần đọc rồi cập nhật kế hoạch của mình; Bình chỉ đọc được ghi chú riêng; Chi xem tổng hợp nhưng không xem nội dung riêng. Sản phẩm hoàn chỉnh gồm factory ở mục này, fixture ở mục 4 và toàn bộ test ở mục 5, ghép theo đúng cấu trúc file bên dưới với Flask và pytest trong môi trường học tập riêng. Đây là mã minh họa đầy đủ của mô hình, không phải báo cáo một lượt thực thi.

| Bước nghiệm thu | Dữ kiện cụ thể | Đầu ra bắt buộc |
|---|---|---|
| Xác định danh tính | An gửi thông tin fixture đã cấp tới `/api/me` | `200`, `user-an` và `editor` |
| Đọc trạng thái đầu | An đọc `note-an` | `200`, tiêu đề `Kế hoạch của An`, chỉ có `id` và `title` |
| Cập nhật hợp lệ | An sửa `note-an` thành `Kế hoạch đã duyệt` | `200`; đọc lại thấy tiêu đề mới; `note-binh` và hai chủ sở hữu không đổi |
| Nghiệm thu ngoại lệ quyền | Bình sửa chính `note-binh` với tiêu đề hợp lệ | `403`, `forbidden`; toàn bộ kho ghi chú không đổi |
| Nghiệm thu phạm vi dữ liệu | Chi đọc danh sách của mình và tổng hợp được cấp | Danh sách rỗng `200`; tổng hợp `200` với `note_count` bằng `2` |
| Nghiệm thu từ chối mặc định | Danh tính fixture đọc/sửa ghi chú chéo đã phân công, hoặc yêu cầu API thiếu xác thực | Lần lượt `404` hoặc `401` có challenge, không đổi dữ liệu |

Các hàng thể hiện tiêu chí sản phẩm; mỗi test tạo lại trạng thái đầu thay vì phụ thuộc hàng trước. Ca cập nhật hợp lệ có bước đọc lại ngay trong cùng test để kiểm tra vòng đời ghi–đọc. Ba lựa chọn thiết kế chính là: factory sao chép seed để cô lập từng ca; kiểm tra sở hữu trước vai trò để giữ đúng thứ tự quyết định `404`/`403`; và so sánh cả response lẫn kho ghi chú để không nhầm “trả lỗi” với “không có tác dụng phụ”. Trường hợp biên Chi không có ghi chú vẫn là thành công danh sách rỗng, không phải từ chối xác thực.

### 3.1. Ứng dụng mô phỏng có bảo vệ đầy đủ

Cấu trúc mã minh họa:

```text
http-contract-example/
├── mock_app.py
└── tests/
    ├── conftest.py
    └── test_http_contract.py
```

Đây là ứng dụng kiểm thử chuyên biệt. Bảng ánh xạ các chuỗi `Bearer fixture-*` là **bộ xác thực giả có kiểm soát**, chỉ chấp nhận thông tin đã khai báo trong fixture. Nó không phải triển khai OAuth, JWT hoặc quản lý phiên để đưa vào môi trường thật. Tuy vậy, tất cả yêu cầu vẫn đi qua hook xác thực và kiểm tra quyền của mô hình; test không gán thẳng danh tính vào context của request.

Nội dung `mock_app.py`:

```python
from copy import deepcopy

from flask import Flask, g, jsonify, request


def create_mock_app(seed):
    app = Flask(__name__, static_folder=None)
    store = deepcopy(seed)
    app.extensions["fixture_store"] = store

    def error_response(status, code):
        response = jsonify(error={"code": code})
        response.status_code = status
        if status == 401:
            response.headers["WWW-Authenticate"] = 'Bearer realm="fixture"'
        return response

    @app.before_request
    def authenticate():
        # Duy nhất endpoint này được công khai trong ứng dụng mô phỏng.
        if request.endpoint == "health":
            return None

        authorization = request.headers.get("Authorization", "")
        subject_id = store["credentials"].get(authorization)
        principal = store["principals"].get(subject_id)
        if principal is None:
            return error_response(401, "authentication_required")

        g.principal = principal
        return None

    @app.after_request
    def set_api_response_policy(response):
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def public_note(note):
        return {"id": note["id"], "title": note["title"]}

    def owned_note(note_id):
        note = store["notes"].get(note_id)
        if note is None or note["owner_id"] != g.principal["id"]:
            return None
        return note

    @app.get("/healthz")
    def health():
        return jsonify(status="ok")

    @app.get("/api/me")
    def me():
        return jsonify(data={
            "id": g.principal["id"],
            "role": g.principal["role"],
        })

    @app.get("/api/notes")
    def list_notes():
        notes = [
            public_note(note)
            for note in store["notes"].values()
            if note["owner_id"] == g.principal["id"]
        ]
        notes.sort(key=lambda note: note["id"])
        return jsonify(data=notes)

    @app.route("/api/notes/<note_id>", methods=["GET", "PATCH"])
    def note_detail(note_id):
        note = owned_note(note_id)
        if note is None:
            return error_response(404, "not_found")

        if request.method == "GET":
            return jsonify(data=public_note(note))

        if g.principal["role"] != "editor":
            return error_response(403, "forbidden")

        body = request.get_json(silent=True)
        if not isinstance(body, dict) or set(body) != {"title"}:
            return error_response(400, "invalid_input")
        title = body["title"]
        if not isinstance(title, str) or not title.strip() or len(title) > 100:
            return error_response(400, "invalid_input")

        note["title"] = title.strip()
        return jsonify(data=public_note(note))

    @app.get("/api/audit")
    def audit():
        if g.principal["role"] != "auditor":
            return error_response(403, "forbidden")
        return jsonify(data={"note_count": len(store["notes"])})

    return app
```

Các điểm cần đọc kỹ:

- Vai trò và `owner_id` do dữ liệu phía ứng dụng quyết định, không lấy từ nội dung sửa ghi chú.
- `owned_note()` trả cùng một kết quả không khả dụng khi không có bản ghi hoặc khi bản ghi không thuộc người gọi. Route không đưa chủ sở hữu thật vào thông báo lỗi.
- Kiểm tra quyền xảy ra trước phép gán `note["title"]`. Response lỗi không phải là cơ chế hoàn tác một lần ghi đã xảy ra.
- `public_note()` là danh sách trường đầu ra được cho phép. Không trả nguyên bản ghi nội bộ rồi trông chờ test bỏ qua các trường thừa.
- Hook `before_request` bảo vệ mặc định ở mức xác thực. Điều đó không thay thế kiểm tra sở hữu và vai trò trong từng chức năng.
- Nhánh `invalid_input` làm rõ hợp đồng cập nhật, nhưng bộ ca trong bài chỉ gửi nội dung cập nhật thông thường, hợp lệ. Bài không bao gồm tập dữ liệu bất thường hay kiểm thử tìm lỗi đầu vào.

Ứng dụng thật cần bộ kiểm thử riêng cho cơ chế xác thực thật và tầng lưu trữ thật. Không dùng việc mô hình này có kiểm tra quyền để suy ra rằng bảng token giả đủ an toàn cho triển khai.

## 4. Fixture: mỗi ca có một thế giới dữ liệu riêng

Fixture không chỉ giúp bớt lặp mã. Nó là bản mô tả danh tính, tài nguyên và trạng thái ban đầu mà các assertion dựa vào. Với pytest, test yêu cầu fixture qua tên tham số; phạm vi mặc định là từng hàm test. [pytest: How to use fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html).

Nội dung `tests/conftest.py`:

```python
import pytest

from mock_app import create_mock_app


@pytest.fixture
def seed():
    return {
        "principals": {
            "user-an": {"id": "user-an", "role": "editor"},
            "user-binh": {"id": "user-binh", "role": "reader"},
            "user-chi": {"id": "user-chi", "role": "auditor"},
        },
        "credentials": {
            "Bearer fixture-an": "user-an",
            "Bearer fixture-binh": "user-binh",
            "Bearer fixture-chi": "user-chi",
        },
        "notes": {
            "note-an": {
                "id": "note-an",
                "owner_id": "user-an",
                "title": "Kế hoạch của An",
            },
            "note-binh": {
                "id": "note-binh",
                "owner_id": "user-binh",
                "title": "Ghi chú của Bình",
            },
        },
    }


@pytest.fixture
def app(seed):
    app = create_mock_app(seed)
    app.config.update(TESTING=True)
    return app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def auth_headers():
    return {
        "an": {"Authorization": "Bearer fixture-an"},
        "binh": {"Authorization": "Bearer fixture-binh"},
        "chi": {"Authorization": "Bearer fixture-chi"},
    }
```

`seed` và `app` đều có phạm vi từng ca; factory còn sao chép dữ liệu để trạng thái của ứng dụng không làm thay đổi đầu vào seed. Không nâng các fixture chứa dữ liệu thay đổi lên phạm vi `session` chỉ để tiết kiệm vài thao tác khởi tạo. Một test sửa tiêu đề không được làm test kế tiếp bắt đầu với tiêu đề đã sửa.

`TESTING=True` không có nghĩa là bỏ xác thực. Trong ví dụ, hook bảo vệ vẫn hoạt động như cũ. Khi không đổi cấu hình lan truyền ngoại lệ mặc định, chế độ kiểm thử của Flask làm ngoại lệ được lan truyền, giúp phát hiện lỗi thay vì vô tình coi một response lỗi máy chủ là kết quả nghiệp vụ. [Flask API: testing](https://flask.palletsprojects.com/en/stable/api/#flask.Flask.testing).

Không đặt header xác thực làm mặc định toàn cục của mọi client. Test ẩn danh phải thực sự không gửi header; test của Bình phải gửi đúng thông tin đã cấp cho Bình. Bài dùng header rõ ràng theo từng yêu cầu nên không có phiên đăng nhập được dùng chung giữa các ca.

## 5. Bộ nghiệm thu tại biên HTTP

Nội dung các mục 5.1 đến 5.6 nối tiếp nhau trong cùng file `tests/test_http_contract.py`. Các tập tham số là danh sách hữu hạn lấy từ ma trận nghiệp vụ, không phải cơ chế tìm kiếm endpoint hay tài nguyên. `pytest.mark.parametrize` tạo những ca độc lập từ các bộ giá trị đã khai báo. [pytest: Parametrizing test functions](https://docs.pytest.org/en/stable/how-to/parametrize.html#pytest-mark-parametrize-parametrizing-test-functions).

### 5.1. Helper kiểm tra hợp đồng chung và endpoint công khai

```python
from copy import deepcopy

import pytest


def assert_api_response(response, status, expected_json):
    assert response.status_code == status
    assert response.mimetype == "application/json"
    assert response.get_json() == expected_json
    assert response.headers["Cache-Control"] == "no-store"
    assert "Location" not in response.headers


def test_health_is_public(client):
    response = client.get("/healthz", follow_redirects=False)

    assert response.status_code == 200
    assert response.mimetype == "application/json"
    assert response.get_json() == {"status": "ok"}
```

Kiểm tra `mimetype` tập trung vào loại nội dung, không phụ thuộc cách viết tham số bổ sung trong header. So sánh JSON đã giải mã tránh phụ thuộc thứ tự khóa hoặc cách mã hóa ký tự tiếng Việt. Trong mô hình nhỏ này, so sánh toàn bộ JSON còn phát hiện trường nội bộ bị đưa nhầm ra ngoài.

`follow_redirects=False` thể hiện rõ API không được tự chuyển sang trang đăng nhập HTML. Hợp đồng yêu cầu `401`, không phải một chuỗi chuyển hướng cuối cùng trả `200`. Helper không áp vào `/healthz` vì chính sách `no-store` trong ứng dụng chỉ được quy định cho `/api/`.

### 5.2. Không xác thực: từ chối và không thay đổi dữ liệu

```python
@pytest.mark.parametrize(
    "method,path,body",
    [
        ("GET", "/api/me", None),
        ("GET", "/api/notes", None),
        ("GET", "/api/notes/note-an", None),
        ("PATCH", "/api/notes/note-an", {"title": "Tiêu đề mới"}),
        ("GET", "/api/audit", None),
    ],
    ids=["me", "list", "detail", "update", "audit"],
)
def test_api_requires_authentication(app, client, method, path, body):
    notes = app.extensions["fixture_store"]["notes"]
    before = deepcopy(notes)
    kwargs = {"json": body} if body is not None else {}

    response = client.open(
        path, method=method, follow_redirects=False, **kwargs
    )

    assert_api_response(
        response, 401, {"error": {"code": "authentication_required"}}
    )
    assert response.headers["WWW-Authenticate"] == 'Bearer realm="fixture"'
    assert notes == before
```

Ca cập nhật vẫn có nội dung hợp lệ thông thường. Nhờ đó, kết quả `401` nghiệm thu đúng điều kiện thiếu xác thực, không bị lẫn với lỗi nội dung. Snapshot là bản sao sâu: nếu chỉ gán `before = notes`, cả hai tên cùng trỏ vào dữ liệu có thể thay đổi và assertion mất ý nghĩa.

### 5.3. Danh tính hợp lệ, đọc đúng ghi chú và danh sách đã giới hạn

```python
@pytest.mark.parametrize(
    "actor,subject,role",
    [
        ("an", "user-an", "editor"),
        ("binh", "user-binh", "reader"),
        ("chi", "user-chi", "auditor"),
    ],
)
def test_me_reports_authenticated_principal(
    client, auth_headers, actor, subject, role
):
    response = client.get("/api/me", headers=auth_headers[actor])

    assert_api_response(
        response, 200, {"data": {"id": subject, "role": role}}
    )


@pytest.mark.parametrize(
    "actor,note_id,title",
    [
        ("an", "note-an", "Kế hoạch của An"),
        ("binh", "note-binh", "Ghi chú của Bình"),
    ],
)
def test_owner_can_read_own_note(client, auth_headers, actor, note_id, title):
    response = client.get(
        f"/api/notes/{note_id}", headers=auth_headers[actor]
    )

    assert_api_response(
        response, 200, {"data": {"id": note_id, "title": title}}
    )


@pytest.mark.parametrize(
    "actor,expected_notes",
    [
        ("an", [{"id": "note-an", "title": "Kế hoạch của An"}]),
        ("binh", [{"id": "note-binh", "title": "Ghi chú của Bình"}]),
        ("chi", []),
    ],
)
def test_list_contains_only_owned_notes(
    client, auth_headers, actor, expected_notes
):
    response = client.get("/api/notes", headers=auth_headers[actor])

    assert_api_response(response, 200, {"data": expected_notes})
```

Các giá trị mong đợi được viết từ hợp đồng, không tạo bằng cách gọi lại hàm `owned_note()` hoặc `public_note()` của ứng dụng. Nếu test dùng lại chính hàm quyết định đang cần kiểm tra, một lỗi trong hàm đó có thể xuất hiện ở cả kết quả thật lẫn kết quả mong đợi.

Ca danh sách không chỉ kiểm tra “có ghi chú của An”. Nó kiểm tra toàn bộ tập kết quả cần có và không có. Chi vẫn nhận danh sách rỗng `200`: đã xác thực nhưng chưa có ghi chú riêng là trạng thái hợp lệ, không phải lỗi quyền của endpoint danh sách.

### 5.4. Sửa hợp lệ và từ chối sửa khi thiếu quyền chức năng

```python
def test_editor_updates_only_owned_note(app, client, auth_headers):
    notes = app.extensions["fixture_store"]["notes"]
    expected_state = deepcopy(notes)
    expected_state["note-an"]["title"] = "Kế hoạch đã duyệt"

    response = client.patch(
        "/api/notes/note-an",
        headers=auth_headers["an"],
        json={"title": "Kế hoạch đã duyệt"},
    )

    expected_wire = {
        "data": {"id": "note-an", "title": "Kế hoạch đã duyệt"}
    }
    assert_api_response(response, 200, expected_wire)
    assert notes == expected_state

    read_back = client.get(
        "/api/notes/note-an", headers=auth_headers["an"]
    )
    assert_api_response(read_back, 200, expected_wire)


def test_reader_cannot_update_even_own_note(app, client, auth_headers):
    notes = app.extensions["fixture_store"]["notes"]
    before = deepcopy(notes)

    response = client.patch(
        "/api/notes/note-binh",
        headers=auth_headers["binh"],
        json={"title": "Tiêu đề mới"},
    )

    assert_api_response(response, 403, {"error": {"code": "forbidden"}})
    assert notes == before
```

Ở ca thành công, so sánh toàn bộ trạng thái ghi chú xác nhận cả ba điều: tiêu đề của An thay đổi đúng, chủ sở hữu không thay đổi và ghi chú của Bình không thay đổi. Đọc lại qua HTTP chứng minh giá trị trả về không chỉ là nội dung ứng dụng vừa nhận rồi phản chiếu mà chưa lưu vào kho mô phỏng.

Ở ca bị từ chối, không đủ nếu chỉ assert `403`. Một ứng dụng ghi dữ liệu rồi mới trả lỗi vẫn phải bị bộ nghiệm thu loại. Snapshot giúp kiểm tra điều kiện hậu trạng thái không đổi. Với ví dụ hiện tại, kho mô phỏng không có tác vụ nền; assertion này không được diễn giải thành bảo đảm về dịch vụ bên ngoài.

### 5.5. Truy cập chéo: xác nhận đúng kết quả từ chối của các cặp đã phân công

```python
@pytest.mark.parametrize(
    "actor,subject,note_id",
    [
        ("an", "user-an", "note-binh"),
        ("binh", "user-binh", "note-an"),
        ("chi", "user-chi", "note-an"),
        ("chi", "user-chi", "note-binh"),
    ],
)
@pytest.mark.parametrize("method", ["GET", "PATCH"])
def test_other_users_notes_are_unavailable(
    app, client, auth_headers, actor, subject, note_id, method
):
    # Đối chứng: cùng client và cùng thông tin fixture được xác thực đúng.
    me = client.get("/api/me", headers=auth_headers[actor])
    assert me.status_code == 200
    assert me.get_json()["data"]["id"] == subject

    notes = app.extensions["fixture_store"]["notes"]
    before = deepcopy(notes)
    kwargs = {"json": {"title": "Tiêu đề mới"}} if method == "PATCH" else {}

    response = client.open(
        f"/api/notes/{note_id}",
        method=method,
        headers=auth_headers[actor],
        follow_redirects=False,
        **kwargs,
    )

    assert_api_response(response, 404, {"error": {"code": "not_found"}})
    assert notes == before
```

Đối chứng `/api/me` làm rõ đây là người dùng đã xác thực bị từ chối trên tài nguyên không thuộc mình, không phải một yêu cầu ẩn danh vô tình thiếu header. Các ca đọc chính chủ ở mục 5.3 là đối chứng bổ sung rằng ghi chú fixture có thể được chủ sở hữu đọc hợp lệ.

Hai chiều An–Bình đều quan trọng vì hai người có vai trò khác nhau. Các ca của Chi xác nhận quyền xem tổng hợp không kéo theo quyền xem hoặc sửa nội dung riêng. Mọi đường dẫn trong bảng tham số đều lấy trực tiếp từ fixture đã phân công; không sinh thêm giá trị ngoài bảng.

### 5.6. Quyền tổng hợp và sự tách biệt giữa các yêu cầu

```python
def test_auditor_can_read_allowed_summary(client, auth_headers):
    response = client.get("/api/audit", headers=auth_headers["chi"])

    assert_api_response(response, 200, {"data": {"note_count": 2}})


@pytest.mark.parametrize("actor", ["an", "binh"])
def test_other_roles_cannot_read_summary(app, client, auth_headers, actor):
    notes = app.extensions["fixture_store"]["notes"]
    before = deepcopy(notes)

    response = client.get("/api/audit", headers=auth_headers[actor])

    assert_api_response(response, 403, {"error": {"code": "forbidden"}})
    assert notes == before


def test_identity_is_scoped_to_each_request(client, auth_headers):
    an = client.get("/api/me", headers=auth_headers["an"])
    assert_api_response(
        an, 200, {"data": {"id": "user-an", "role": "editor"}}
    )

    binh = client.get("/api/me", headers=auth_headers["binh"])
    assert_api_response(
        binh, 200, {"data": {"id": "user-binh", "role": "reader"}}
    )

    anonymous = client.get("/api/me")
    assert_api_response(
        anonymous, 401, {"error": {"code": "authentication_required"}}
    )
    assert anonymous.headers["WWW-Authenticate"] == 'Bearer realm="fixture"'
```

Ca cuối dùng cùng client liên tiếp nhưng khai báo thông tin xác thực cho từng yêu cầu. Nó nghiệm thu hợp đồng không mang danh tính của yêu cầu trước sang yêu cầu sau trong mô hình bearer giả này. Không áp kết luận đó cho hệ thống dùng cookie đăng nhập: một client có cookie jar là một ngữ cảnh phiên khác và cần fixture phiên riêng theo hợp đồng của hệ thống đó.

## 6. Đọc kết quả theo điều kiện nghiệp vụ, không chỉ theo màu xanh

Một bộ nghiệm thu có giá trị cần chỉ rõ yêu cầu nào được chứng minh bằng ca nào:

| Điều kiện phát hành ở biên ứng dụng | Bằng chứng trong bộ test |
|---|---|
| Endpoint công khai được chỉ định rõ | `test_health_is_public` |
| Các thao tác API đã nêu đều yêu cầu xác thực | `test_api_requires_authentication` |
| Mỗi thông tin fixture gắn với đúng subject và vai trò | `test_me_reports_authenticated_principal` |
| Chủ sở hữu đọc được dữ liệu đúng, không thừa trường | `test_owner_can_read_own_note` |
| Danh sách không chứa dữ liệu ngoài phạm vi sở hữu | `test_list_contains_only_owned_notes` |
| Chủ sở hữu có vai trò phù hợp sửa đúng một bản ghi | `test_editor_updates_only_owned_note` |
| Sở hữu không tự cấp quyền sửa cho vai trò chỉ đọc | `test_reader_cannot_update_even_own_note` |
| Các cặp người dùng–tài nguyên chéo đã định nghĩa bị từ chối | `test_other_users_notes_are_unavailable` |
| Quyền xem tổng hợp được tách khỏi quyền trên ghi chú | Hai test của `/api/audit` và các ca của Chi |
| Danh tính được xác định lại theo từng yêu cầu | `test_identity_is_scoped_to_each_request` |

Khi assertion không khớp, chẩn đoán theo thứ tự:

1. Xác nhận trạng thái fixture đầu ca đúng với bảng nghiệp vụ, không đọc dữ liệu từ một test khác.
2. Xác nhận yêu cầu dùng đúng phương thức, đường dẫn cố định và thông tin fixture của actor đã chọn.
3. Xác nhận code trạng thái trước khi giải thích nội dung JSON. `500` không phải từ chối quyền hợp lệ; `302` không tương đương `401`.
4. So sánh cấu trúc response với hợp đồng độc lập, rồi kiểm tra trạng thái dữ liệu trước và sau.
5. Nếu yêu cầu sản phẩm thay đổi, thống nhất lại ma trận quyền trước khi thay expected value. Không đổi test chỉ để khớp với hành vi hiện tại.

## Lỗi thường gặp và cách sửa

Những lỗi dưới đây làm mất ý nghĩa nghiệm thu dù báo cáo test có thể vẫn hiển thị thành công:

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| `assert response.status_code < 500` | Cả chấp nhận nhầm và từ chối sai đều có thể lọt | Assert đúng `200`, `401`, `403` hoặc `404` của từng ca |
| Chỉ kiểm tra có khóa `data` | Không xác nhận đúng người, đúng bản ghi hay trường thừa | So sánh JSON mong đợi từ đặc tả |
| Chỉ kiểm tra response khi từ chối sửa, hoặc gán `before = notes` | Không phát hiện dữ liệu đã bị thay đổi trước khi trả lỗi; phép gán chỉ tạo thêm tên cho cùng đối tượng | Dùng `before = deepcopy(notes)` trước yêu cầu và `assert notes == before` sau khi kiểm tra response |
| Chỉ có test từ chối | Ứng dụng từ chối tất cả vẫn có thể vượt qua | Có đối chứng đọc/sửa/tổng hợp hợp lệ |
| Thay toàn bộ hàm kiểm tra quyền bằng mock | Không còn nghiệm thu chính sách của ứng dụng | Giữ nguyên hook và kiểm tra quyền; chỉ dùng kho và danh tính fixture |
| Dùng chung app chứa dữ liệu thay đổi giữa nhiều ca | Kết quả phụ thuộc thứ tự | Tạo app và seed riêng theo từng ca |
| Đi theo redirect rồi chỉ assert response cuối `200` | Trang đăng nhập HTML có thể bị coi là API đã chấp nhận yêu cầu | Đặt `follow_redirects=False`, assert chính xác `401`, JSON lỗi, challenge và không có `Location` |
| Đặt header của An làm mặc định cho client | Ca được đặt tên “ẩn danh” có thể vẫn có danh tính An, dẫn tới kiểm chứng sai điều kiện | Truyền `headers=auth_headers[actor]` theo từng yêu cầu; yêu cầu ẩn danh không truyền header và phải nhận `401` |

Bộ test này là một điều kiện nghiệm thu có phạm vi rõ, không phải bằng chứng tuyệt đối rằng ứng dụng “an toàn toàn bộ”. Khi chuyển sang cơ sở dữ liệu, API xác thực và tác vụ nền thật trong module phát triển ứng dụng Python, cần thêm bằng chứng cho từng tích hợp đó. Không thay thế các bằng chứng ấy bằng một kết quả test client trên kho bộ nhớ.

## Bài thực hành

Mỗi bài độc lập, bắt đầu bằng seed nguyên bản ở mục 4, chỉ dùng ba danh tính và hai ghi chú đã phân công. Dùng app được bảo vệ nguyên vẹn, test client trong tiến trình và helper `assert_api_response` ở mục 5.1. Không thêm máy chủ, tài khoản, mã tài nguyên, đường dẫn hay dịch vụ bên ngoài. Đầu ra là mã test hoặc bảng nghiệm thu để rà soát, không cần thực thi trong bài học này.

### Bài 1. Nghiệm thu một lần đọc hợp lệ

**Đầu vào:** Bình là `reader`, sở hữu `note-binh` với tiêu đề `Ghi chú của Bình`; toàn bộ kho có hai ghi chú ban đầu.

**Yêu cầu đầu ra:** Viết một test gửi `GET /api/notes/note-binh` bằng thông tin fixture của Bình. Kiểm tra chính xác trạng thái, JSON, loại nội dung, chính sách cache, không có redirect và toàn bộ dữ liệu trước–sau không đổi. Không dùng hàm chuyển đổi dữ liệu của ứng dụng để tạo expected JSON.

### Bài 2. Trường hợp biên danh sách rỗng không phải lỗi quyền

**Đầu vào:** Chi có vai trò `auditor`, không sở hữu ghi chú; kho vẫn có `note-an` và `note-binh`.

**Yêu cầu đầu ra:** Viết một test với ba yêu cầu cố định của Chi: xem danh sách, xem tổng hợp, đọc `note-an`. Hai yêu cầu đầu thành công lần lượt với danh sách rỗng và `note_count` bằng `2`; yêu cầu cuối trả `404`, mã `not_found`. Kiểm tra hợp đồng JSON/header cho từng response và dữ liệu không đổi sau cả chuỗi. Giải thích vì sao ba kết quả không mâu thuẫn nhau.

### Bài 3. Phân biệt thiếu xác thực, thiếu vai trò và thiếu sở hữu

**Đầu vào:** Ba ca cố định sau đều gửi cập nhật hợp lệ `{"title": "Tiêu đề đã duyệt"}`; mỗi ca dùng seed riêng.

| Ca | Danh tính được cấp | Thao tác đã quy định |
|---|---|---|
| A | Không gửi thông tin xác thực | `PATCH /api/notes/note-an` |
| B | Bình | `PATCH /api/notes/note-binh` |
| C | An | `PATCH /api/notes/note-binh` |

**Yêu cầu đầu ra:** Lập bảng ba kết quả gồm status, mã lỗi và điều kiện quyết định; sau đó viết một test tham số hóa đúng ba hàng này. Ca B và C cần đối chứng `/api/me` với đúng subject/role; ca A kiểm tra challenge. Mọi ca phải kiểm tra toàn bộ kho không đổi, không chấp nhận một tập mã `4xx` thay cho mã cụ thể.

### Bài 4. Nghiệm thu thay đổi hợp lệ không làm trộn danh tính

**Đầu vào:** Cùng một client thực hiện chuỗi đã chỉ định: An sửa `note-an` thành `Kế hoạch tuần tới`; Bình đọc `note-binh`; một yêu cầu không gửi thông tin xác thực đọc `/api/me`; An đọc lại `note-an`. Mỗi yêu cầu xác thực phải khai báo header của chính người đó.

**Yêu cầu đầu ra:** Viết một test tổng hợp với trạng thái lần lượt `200`, `200`, `401`, `200`; kiểm tra JSON/header từng response, challenge ở bước ẩn danh và hậu trạng thái sau từng bước. Kết quả cuối chỉ được thay đổi tiêu đề của An; ghi chú Bình cùng mọi `owner_id` giữ nguyên. Giải thích vai trò riêng của kiểm tra kho dữ liệu và bước đọc lại qua HTTP.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

Các lời giải dưới đây dùng `deepcopy` và helper đã khai báo trong file test ở mục 5; không sửa hay thay thế các quyết định quyền của app.

**Bài 1.** Bình được phép đọc bản ghi của mình dù không được sửa. So sánh JSON đầy đủ loại trừ cả trường thừa; snapshot xác nhận thao tác đọc không thay đổi kho mô phỏng.

```python
def test_practice_1_reader_reads_without_mutation(app, client, auth_headers):
    notes = app.extensions["fixture_store"]["notes"]
    before = deepcopy(notes)

    response = client.get(
        "/api/notes/note-binh",
        headers=auth_headers["binh"],
        follow_redirects=False,
    )

    assert_api_response(
        response,
        200,
        {"data": {"id": "note-binh", "title": "Ghi chú của Bình"}},
    )
    assert notes == before
```

**Bài 2.** Quyền truy cập endpoint danh sách cho người đã xác thực không bảo đảm danh sách có phần tử. Vai trò `auditor` cho phép tổng hợp nhưng không cấp sở hữu ghi chú; vì vậy `200`, `200`, `404` là ba kết quả đúng cho ba thao tác khác nhau.

```python
def test_practice_2_empty_list_and_allowed_summary(app, client, auth_headers):
    notes = app.extensions["fixture_store"]["notes"]
    before = deepcopy(notes)
    cases = [
        ("/api/notes", 200, {"data": []}),
        ("/api/audit", 200, {"data": {"note_count": 2}}),
        ("/api/notes/note-an", 404, {"error": {"code": "not_found"}}),
    ]

    for path, status, expected_json in cases:
        response = client.get(
            path, headers=auth_headers["chi"], follow_redirects=False
        )
        assert_api_response(response, status, expected_json)
        assert notes == before
```

**Bài 3.** Bảng kết quả độc lập từ chính sách:

| Ca | Status | Mã lỗi | Vì sao |
|---|---|---|---|
| A | `401` | `authentication_required` | Chưa xác thực; hook dừng trước khi xét sở hữu |
| B | `403` | `forbidden` | Bình sở hữu `note-binh` nhưng vai trò `reader` không được sửa |
| C | `404` | `not_found` | An không sở hữu `note-binh`; điều kiện này được xét trước vai trò `editor` |

```python
@pytest.mark.parametrize(
    "actor,subject,role,path,status,code",
    [
        (None, None, None, "/api/notes/note-an", 401,
         "authentication_required"),
        ("binh", "user-binh", "reader", "/api/notes/note-binh", 403,
         "forbidden"),
        ("an", "user-an", "editor", "/api/notes/note-binh", 404,
         "not_found"),
    ],
    ids=["A", "B", "C"],
)
def test_practice_3_declared_denials(
    app, client, auth_headers, actor, subject, role, path, status, code
):
    notes = app.extensions["fixture_store"]["notes"]
    before = deepcopy(notes)
    headers = auth_headers[actor] if actor is not None else {}
    if actor is not None:
        me = client.get("/api/me", headers=headers, follow_redirects=False)
        assert_api_response(
            me, 200, {"data": {"id": subject, "role": role}}
        )

    response = client.patch(
        path, headers=headers, json={"title": "Tiêu đề đã duyệt"},
        follow_redirects=False,
    )
    assert_api_response(response, status, {"error": {"code": code}})
    if actor is None:
        assert response.headers["WWW-Authenticate"] == 'Bearer realm="fixture"'
    assert notes == before
```

**Bài 4.** Expected state sao chép toàn bộ kho rồi chỉ sửa trường được phép, nên kiểm tra được cả phạm vi thay đổi. Đọc lại qua HTTP kiểm tra biểu diễn công khai có phản ánh dữ liệu đã lưu; hai phép kiểm tra không thay thế nhau. Bước ẩn danh vẫn phải bị từ chối dù trước đó có hai yêu cầu hợp lệ trên cùng client.

```python
def test_practice_4_update_and_request_identity(app, client, auth_headers):
    notes = app.extensions["fixture_store"]["notes"]
    expected_state = deepcopy(notes)
    expected_state["note-an"]["title"] = "Kế hoạch tuần tới"
    an_json = {"data": {"id": "note-an", "title": "Kế hoạch tuần tới"}}

    updated = client.patch(
        "/api/notes/note-an", headers=auth_headers["an"],
        json={"title": "Kế hoạch tuần tới"}, follow_redirects=False,
    )
    assert_api_response(updated, 200, an_json)
    assert notes == expected_state

    binh = client.get(
        "/api/notes/note-binh", headers=auth_headers["binh"],
        follow_redirects=False,
    )
    assert_api_response(
        binh, 200,
        {"data": {"id": "note-binh", "title": "Ghi chú của Bình"}},
    )
    assert notes == expected_state

    anonymous = client.get("/api/me", follow_redirects=False)
    assert_api_response(
        anonymous, 401, {"error": {"code": "authentication_required"}}
    )
    assert anonymous.headers["WWW-Authenticate"] == 'Bearer realm="fixture"'
    assert notes == expected_state

    read_back = client.get(
        "/api/notes/note-an", headers=auth_headers["an"],
        follow_redirects=False,
    )
    assert_api_response(read_back, 200, an_json)
    assert notes == expected_state
```

</details>

## Câu hỏi tự kiểm tra

Trước khi xem đáp án, dùng đúng dữ liệu fixture và hợp đồng của bài để trả lời:

1. Bình đọc ghi chú của mình có được không? Bình sửa ghi chú đó nhận kết quả nào?
2. Chi xem được số lượng ghi chú thì có được đọc `note-an` không?
3. An gửi yêu cầu sửa ghi chú của mình nhưng không gửi thông tin xác thực thì điều kiện nào được xét trước?
4. Vì sao ca sửa bị từ chối phải so sánh toàn bộ kho ghi chú với snapshot thay vì chỉ xem JSON lỗi?
5. Nếu mọi ca truy cập chéo đều nhận `404`, còn mọi ca chính chủ cũng nhận `404`, bộ nghiệm thu đã đạt chưa?
6. Bộ test này có chứng minh proxy triển khai và cơ sở dữ liệu thật hoạt động đúng không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đọc được, trả `200`. Sửa bị từ chối `403` vì Bình là `reader`, dù là chủ sở hữu; kho ghi chú phải giữ nguyên.
2. Không. `auditor` chỉ được cấp quyền xem tổng hợp; đọc `note-an` trả `404` theo chính sách tài nguyên của mô hình.
3. Xác thực được xét trước, trả `401` với challenge; không sửa dữ liệu.
4. Response lỗi không tự bảo đảm chưa có phép ghi. Snapshot kiểm tra điều kiện hậu trạng thái không đổi cho mọi ghi chú trong kho mô phỏng.
5. Chưa. Các đối chứng hợp lệ phải thành công; từ chối mọi yêu cầu là sai hợp đồng.
6. Không. Những thành phần đó nằm ngoài ranh giới của ứng dụng mô phỏng trong tiến trình.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ dùng app mô phỏng được sở hữu, test client trong tiến trình và các endpoint đã liệt kê; không có kết nối tới hệ thống thật.
- [ ] Ba danh tính, thông tin xác thực giả và hai ghi chú khớp bảng fixture; không phát sinh mã hay danh tính ngoài dữ kiện được cấp.
- [ ] Seed và app có phạm vi từng test; snapshot dùng bản sao sâu và không bị thay đổi theo kho hiện tại.
- [ ] Mọi yêu cầu có danh tính đều truyền header đúng actor; ca ẩn danh thực sự không gửi header xác thực.
- [ ] Xác thực, sở hữu và vai trò được kiểm tra bởi code của app nguyên vẹn, không bị mock bỏ qua.
- [ ] Có đối chứng thành công cho đọc chính chủ, sửa chính chủ với `editor` và xem tổng hợp với `auditor`.
- [ ] Các ca từ chối kiểm tra đúng `401`/`403`/`404` cùng mã lỗi; `401` có challenge và không bị che bởi redirect.
- [ ] Response API trong ma trận có JSON đầy đủ, `application/json`, `no-store` và không có trường nội bộ thừa.
- [ ] Ca sửa hợp lệ đối chiếu toàn bộ kho và đọc lại qua HTTP; chỉ tiêu đề của bản ghi được phép thay đổi.
- [ ] Mọi ca từ chối sửa kiểm tra toàn bộ kho không đổi; ca danh sách rỗng của Chi vẫn được ghi nhận là thành công.
- [ ] Phạm vi báo cáo tách rõ kiểm thử trong tiến trình với proxy, xác thực thật, cơ sở dữ liệu và tác vụ nền; không tuyên bố kết quả chưa chạy.

## Ghi nhớ

Điểm cốt lõi: một ca nghiệm thu quyền cần chỉ rõ **ai**, **thao tác gì**, **trên tài nguyên nào**, **mong đợi response gì** và **dữ liệu được phép thay đổi ra sao**. Test client biến năm phần đó thành bằng chứng kiểm tra được, miễn là fixture độc lập và kết quả mong đợi xuất phát từ chính sách đã thống nhất.

## Tài liệu tham khảo

- [Flask — Testing Flask Applications](https://flask.palletsprojects.com/en/stable/testing/): Tra cứu app fixture, test client, cách gửi yêu cầu và đọc response mà không mở máy chủ thật.
- [Werkzeug — Testing WSGI Applications](https://werkzeug.palletsprojects.com/en/stable/test/): Tra cứu client WSGI, dữ liệu request và đối tượng response nền tảng của kiểm thử Flask.
- [pytest — How to use fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html): Tra cứu tiêm fixture, vòng đời và phạm vi fixture để cô lập dữ liệu giữa các ca.
- [pytest — Parametrizing test functions](https://docs.pytest.org/en/stable/how-to/parametrize.html#pytest-mark-parametrize-parametrizing-test-functions): Tra cứu cách biểu diễn ma trận ca hữu hạn bằng tham số hóa và đặt định danh ca.
- [RFC 9110 — HTTP Semantics, mục 15.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2): Tra cứu ý nghĩa `401`, `403`, `404` và yêu cầu challenge cho `401` để định nghĩa hợp đồng từ chối chính xác.
