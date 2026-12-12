# Test response error không lộ thông tin

Error response là một phần của giao diện công khai của ứng dụng. Khi request thất bại, client cần biết thao tác không thành công và cách khắc phục; nhưng response không được tiết lộ stack trace, câu truy vấn, đường dẫn nội bộ, cấu hình, bí mật xác thực hoặc dữ liệu nhạy cảm. Một thông báo lỗi quá chi tiết có thể giúp kẻ tấn công hiểu cấu trúc hệ thống, dò tài khoản, tìm endpoint nội bộ hoặc tái sử dụng thông tin xác thực.

Kiểm thử bảo mật cần đi qua toàn bộ đường xử lý lỗi: parser, validator, middleware, business logic, database, dịch vụ bên ngoài, serializer và gateway. Không chỉ kiểm tra status code. Hãy kiểm tra body, header, cookie, redirect, log mà hệ thống tạo ra và cách frontend hiển thị lỗi. Một lỗi được che trong JSON vẫn có thể bị lộ qua header, log hoặc dashboard.

Trong module kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, bài kiểm thử này xác minh rằng mọi response lỗi chỉ chứa thông tin đã được phê duyệt. Input do client gửi và exception từ dependency phải được xem là dữ liệu không tin cậy; thông tin chẩn đoán chi tiết được giữ ở kênh nội bộ có kiểm soát.

## 1. Những thông tin không được lộ trong response

Response lỗi không nên tiết lộ thông tin chỉ có ý nghĩa cho người phát triển hoặc vận hành:

| Nhóm thông tin | Ví dụ | Rủi ro |
|---|---|---|
| Stack trace và exception | Tên lớp, tên package, call stack, exception message | Tiết lộ framework, thư viện, cấu trúc code và điểm lỗi |
| Database | SQL query, tên bảng/cột, connection string, host database | Hỗ trợ dò schema, injection và hạ tầng |
| Hệ thống tệp | Đường dẫn tuyệt đối, tên thư mục triển khai, file tạm | Tiết lộ cấu trúc máy chủ và vị trí dữ liệu |
| Cấu hình runtime | Environment variable, feature flag nội bộ, tên service, hostname | Hỗ trợ lập bản đồ hệ thống |
| Bí mật | Access token, API key, cookie, session ID, mật khẩu, private key | Cho phép chiếm quyền hoặc truy cập hệ thống khác |
| Dữ liệu cá nhân/nghiệp vụ | Email, số điện thoại, địa chỉ, dữ liệu hồ sơ, nội dung request | Rò rỉ dữ liệu và vi phạm quyền riêng tư |
| Nội dung input | Chuỗi tìm kiếm, header, tên file, đoạn payload | Reflected XSS, log injection hoặc phát tán nội dung độc hại |
| Chi tiết bảo vệ | Quy tắc phát hiện gian lận, ngưỡng nội bộ, policy expression | Giúp né tránh cơ chế kiểm soát |

Ví dụ response không an toàn:

~~~json
{
  "error": "DatabaseError",
  "message": "duplicate key value violates unique constraint users_email_key",
  "query": "INSERT INTO users(email, password_hash) VALUES (...)",
  "stack": "at UserRepository.create (/srv/app/src/repositories/user.js:81:17)",
  "databaseHost": "db-prod-03.internal",
  "request": {
    "email": "person@example.com",
    "authorization": "Bearer eyJ..."
  }
}
~~~

Response này tiết lộ tên bảng, constraint, query, đường dẫn source, hostname, email và token. Client không cần những chi tiết đó để biết thao tác thất bại.

Một response an toàn hơn:

~~~json
{
  "type": "about:blank",
  "title": "Request could not be completed",
  "status": 409,
  "code": "RESOURCE_CONFLICT",
  "requestId": "req_4f91a2"
}
~~~

Mã lỗi công khai cho biết nhóm vấn đề; request ID giúp đội vận hành tìm sự kiện tương ứng trong log được bảo vệ. Không đưa raw exception vào các trường mở rộng như detail, errors, debug hoặc metadata.

## 2. Phân biệt thông tin công khai và thông tin chẩn đoán

Hãy định nghĩa rõ dữ liệu được phép xuất hiện trong từng kênh.

| Kênh | Thông tin nên có | Thông tin cần loại bỏ hoặc kiểm soát |
|---|---|---|
| HTTP error response | Status code, public error code, thông điệp ổn định, request ID | Stack trace, exception, raw input, secrets, internal host/path |
| Validation detail | Tên trường đã biết, mã lỗi theo schema, hướng dẫn sửa | Giá trị không hợp lệ, tên khóa tùy ý, nội dung payload |
| Application log | Request ID, route template, error class đã phân loại, mã lỗi, release ID | Token, cookie, mật khẩu, body nhạy cảm, raw exception không được lọc |
| APM/error tracker | Stack trace và context tối thiểu theo quyền truy cập | Secrets, session, payload đầy đủ, dữ liệu cá nhân không cần thiết |
| Dashboard hỗ trợ | Mã lỗi, trạng thái, thông tin đã che | Raw log, raw request, đường dẫn nội bộ và bí mật |
| Client UI | Thông điệp dễ hiểu, bước tiếp theo, mã tham chiếu | HTML/JS từ response, diagnostic nội bộ, dữ liệu của người khác |

Không mặc định rằng log hoặc APM là nơi an toàn tuyệt đối. Các hệ thống này có thể được nhiều nhóm truy cập, sao chép sang môi trường khác hoặc lưu lâu hơn dữ liệu nghiệp vụ. Nếu cần stack trace, chỉ gửi vào hệ thống chẩn đoán nội bộ với phân quyền, redaction, retention và audit phù hợp.

Request ID nên được sinh ở phía server hoặc gateway đáng tin cậy. Nếu client gửi một correlation ID, hãy xác thực định dạng và giới hạn độ dài trước khi dùng nó để liên kết; không cho phép client ghi đè ID nội bộ hoặc biến chuỗi tùy ý thành nhãn metric.

## 3. Xây dựng hợp đồng error response

Một hợp đồng lỗi ổn định giúp client xử lý tự động và giúp test phát hiện thay đổi ngoài ý muốn. Với HTTP API, có thể sử dụng Problem Details theo RFC 9457 hoặc một định dạng JSON tương đương có tài liệu rõ ràng.

Các trường công khai thường cần:

- HTTP status phản ánh đúng loại lỗi.
- Mã lỗi ổn định do ứng dụng định nghĩa, chẳng hạn INVALID_REQUEST, NOT_FOUND hoặc INTERNAL_ERROR.
- Thông điệp chung, không phụ thuộc exception message.
- Request ID hoặc mã tham chiếu do server sinh.
- Danh sách lỗi validation có giới hạn, chỉ chứa tên trường đã biết và mã quy tắc được công bố.

Ví dụ:

~~~json
{
  "type": "about:blank",
  "title": "Request validation failed",
  "status": 422,
  "code": "INVALID_REQUEST",
  "requestId": "req_4f91a2",
  "errors": [
    {
      "field": "email",
      "code": "INVALID_FORMAT"
    },
    {
      "field": "age",
      "code": "OUT_OF_RANGE"
    }
  ]
}
~~~

Không cần lặp lại giá trị email hoặc age. Nếu client cần hiển thị nội dung cụ thể, có thể ánh xạ mã lỗi sang thông điệp bản địa hóa trong client hoặc trả một message tĩnh đã được duyệt. Trường field phải đến từ schema/allowlist; không phản chiếu khóa lạ do client gửi.

Status code cần nhất quán:

| Tình huống | Status thường dùng | Kiểm tra bảo mật |
|---|---:|---|
| JSON hoặc request syntax không hợp lệ | 400 | Không trả đoạn body bị lỗi hoặc parser diagnostic |
| Chưa xác thực | 401 | Không trả token, cookie hoặc chi tiết xác minh |
| Không đủ quyền | 403 | Không tiết lộ policy nội bộ hoặc dữ liệu tài nguyên |
| Không tìm thấy | 404 | Không làm lộ tài nguyên riêng tư theo chính sách |
| Xung đột trạng thái | 409 | Không trả câu SQL hoặc constraint nội bộ |
| Media type không hỗ trợ | 415 | Không trả tên parser/lớp nội bộ |
| Validation thất bại | 422 | Chỉ trả trường và mã lỗi đã biết |
| Quá giới hạn | 413 hoặc 429 | Không tiết lộ ngưỡng chống lạm dụng nhạy cảm |
| Lỗi không dự kiến | 500 | Chỉ trả thông điệp chung và request ID |
| Dịch vụ tạm thời không sẵn sàng | 503 | Không tiết lộ hostname, topology hoặc diagnostic hạ tầng |

Không ép mọi lỗi thành 200 OK. Đồng thời, không dùng 500 cho mọi request sai: phân biệt lỗi do client, lỗi quyền, xung đột và lỗi nội bộ giúp client xử lý đúng mà vẫn không lộ thông tin.

## 4. Bộ test theo nguồn phát sinh lỗi

Một lỗi có thể phát sinh ở nhiều thành phần, và mỗi thành phần có cách tạo thông báo khác nhau. Xây dựng test theo nguồn lỗi để bảo đảm mọi nhánh đều đi qua bộ xử lý lỗi công khai.

| Nguồn lỗi | Tình huống kiểm thử | Nội dung không được xuất hiện |
|---|---|---|
| Request parser | JSON hỏng, encoding sai, body quá lớn | Raw body, parser stack, vị trí có dữ liệu nhạy cảm |
| Input validator | Sai kiểu, trường lạ, enum không hợp lệ | Giá trị input, schema nội bộ, tên khóa tùy ý |
| Authentication | Token thiếu, sai chữ ký, hết hạn | Token, key ID nhạy cảm, chi tiết xác minh |
| Authorization | Không đủ quyền, truy cập tenant khác | Role nội bộ, policy expression, dữ liệu của tenant khác |
| Database | Timeout, constraint, mất kết nối | SQL, tên bảng/cột, connection string, host |
| File processing | File hỏng, archive lỗi, scanner từ chối | Đường dẫn tạm, parser diagnostic, nội dung file |
| External service | Timeout, HTTP 5xx, lỗi TLS | URL nội bộ, header xác thực, response body chứa secret |
| Filesystem | Permission denied, file không tồn tại | Đường dẫn tuyệt đối, username hệ thống |
| Queue/message | Schema không hỗ trợ, broker lỗi | Broker credential, topic nội bộ nhạy cảm, payload đầy đủ |
| Unexpected exception | Null reference, bug, lỗi thư viện | Stack trace, source path, biến môi trường |

Mỗi test nên kiểm tra ít nhất bốn điều:

1. Status code và public error code đúng với hợp đồng.
2. Body và header không chứa chuỗi nhạy cảm được gieo vào lỗi.
3. Không có side effect ngoài dự kiến hoặc dữ liệu một phần được ghi.
4. Log nội bộ có đủ request ID và loại lỗi để điều tra, đồng thời không lưu bí mật không cần thiết.

## 5. Kiểm tra lỗi không phản chiếu input hoặc exception

Dùng marker duy nhất trong input và exception giả lập để phát hiện việc sao chép ngoài ý muốn. Marker không phải bí mật thật; nó giúp test tìm chính xác dữ liệu đã gửi.

Ví dụ, request chứa:

~~~json
{
  "displayName": "LEAK_MARKER_7c91",
  "email": "not-an-email-LEAK_MARKER_7c91",
  "comment": "<img src=x onerror=alert(1)>"
}
~~~

Khi validation thất bại, response không được chứa marker, đoạn HTML hoặc giá trị email. Response chỉ cần chỉ ra trường đã biết và mã lỗi.

Tương tự, giả lập exception có nội dung riêng:

~~~python
raise RuntimeError(
    "SECRET_MARKER_db-prod.internal /srv/private/config.yml token=do-not-leak"
)
~~~

Response công khai phải là lỗi chung; marker, hostname, đường dẫn và chuỗi token giả lập không được xuất hiện. Kiểm tra cả nested object, header và cookie vì framework có thể serialize exception vào một trường phụ.

Có thể dùng các nhóm marker:

- **Input marker:** chuỗi định danh đặt trong body, query, path và header.
- **Secret marker:** chuỗi giả lập token, password, API key hoặc connection string.
- **Infrastructure marker:** hostname, đường dẫn tuyệt đối, tên bảng, tên package.
- **Injection marker:** CR/LF, dấu nháy, HTML, JavaScript và chuỗi có ký tự điều khiển.

Không dùng credential thật trong test. Tạo secret giả có thể tìm kiếm chính xác và bảo đảm fixture được làm sạch sau test.

## 6. Ví dụ integration test cho HTTP API

Đoạn pytest dưới đây minh họa cách gửi marker qua request, kích hoạt lỗi nội bộ và xác minh response không làm lộ marker hoặc diagnostic.

~~~python
import json

def test_internal_error_does_not_leak_details(client, error_log_capture):
    input_marker = "LEAK_MARKER_7c91"
    secret_marker = "FAKE_TOKEN_93ab"
    infra_marker = "/srv/private/config.yml"

    response = client.post(
        "/api/profile",
        json={
            "displayName": input_marker,
            "comment": secret_marker,
        },
        headers={"X-Test-Trigger": "simulate-internal-error"},
    )

    assert response.status_code == 500
    assert response.headers["content-type"].startswith("application/problem+json")

    body_text = response.get_data(as_text=True)
    assert "INTERNAL_ERROR" in body_text
    assert "requestId" in body_text

    for marker in (input_marker, secret_marker, infra_marker):
        assert marker not in body_text

    assert "Traceback" not in body_text
    assert "RuntimeError" not in body_text
    assert "stack" not in response.get_json()

    # Log được kiểm tra riêng theo chính sách redaction của ứng dụng.
    captured = error_log_capture.text
    assert input_marker not in captured
    assert secret_marker not in captured
~~~

Trong test thật, trigger chỉ tồn tại trong fixture hoặc test environment; không tạo endpoint công khai cho phép người dùng ép ứng dụng ném exception. Nếu framework trả 500 page HTML mặc định, test phải kiểm tra cả HTML và response header, đồng thời cấu hình error handler thống nhất cho API route.

Với lỗi validation, viết test riêng để bảo đảm trường đã biết và mã lỗi được trả về nhưng giá trị input không bị lặp lại:

~~~python
def test_validation_error_does_not_echo_value(client):
    marker = "EMAIL_MARKER_18fd"

    response = client.post(
        "/api/accounts",
        json={"email": marker},
    )

    assert response.status_code == 422
    body = response.get_json()

    assert body["code"] == "INVALID_REQUEST"
    assert body["errors"][0]["field"] == "email"
    assert marker not in json.dumps(body)
~~~

Không chỉ kiểm tra response status. Một lỗi validation có thể trả mã đúng nhưng vẫn lộ dữ liệu qua field message, detail, invalidValue hoặc metadata.

## 7. Kiểm tra response header, cookie và redirect

Thông tin nhạy cảm có thể xuất hiện ngoài response body. Test cần kiểm tra toàn bộ header mà ứng dụng phát ra.

Những vị trí cần xem xét:

- **Server** hoặc header framework tiết lộ phiên bản không cần thiết.
- **X-Powered-By** hoặc header debug do framework tự thêm.
- **Location** chứa URL, query hoặc dữ liệu do client kiểm soát.
- **Set-Cookie** có giá trị session/token sai, thiếu Secure/HttpOnly/SameSite theo yêu cầu.
- Header tùy biến như **X-Error-Message**, **X-Debug-Info** hoặc **X-Exception**.
- **WWW-Authenticate** chứa diagnostic nội bộ hoặc thông tin xác thực không phù hợp.
- Header cache khiến error response có dữ liệu riêng tư bị lưu và phát lại cho người dùng khác.

Ví dụ kiểm tra:

~~~python
def test_error_headers_do_not_leak_internal_data(client):
    response = client.get("/api/private-resource")

    combined_headers = "\n".join(
        f"{name}: {value}"
        for name, value in response.headers.items()
    ).lower()

    forbidden = [
        "traceback",
        "exception",
        "db-prod",
        "/srv/private",
        "password=",
        "authorization:",
    ]

    for value in forbidden:
        assert value not in combined_headers

    assert "x-debug-info" not in response.headers
~~~

Không nhất thiết phải loại bỏ mọi header chuẩn hoặc header hữu ích cho client. Hãy lập allowlist/denylist dựa trên hợp đồng và kiểm tra các giá trị thực tế. Với response lỗi có dữ liệu cá nhân hoặc trạng thái xác thực, xem xét **Cache-Control: no-store** để tránh lưu vào cache không phù hợp.

Redirect cũng là output. Nếu error flow chuyển hướng về trang đăng nhập hoặc trang lỗi, kiểm tra rằng Location chỉ trỏ đến đích được phép, không phản chiếu URL do client cung cấp và không mang token trong query string.

## 8. Kiểm tra rò rỉ qua GraphQL, RPC và gateway

Không phải mọi API đều trả lỗi theo cùng cấu trúc. Test phải phù hợp giao thức và lớp gateway.

**GraphQL**

GraphQL thường trả lỗi trong mảng errors, có thể gồm message, locations, path và extensions. Trong production, không đưa exception message, stack trace, SQL hoặc internal error object vào extensions. Có thể trả public code ổn định như UNAUTHENTICATED hoặc FORBIDDEN. Kiểm tra cả lỗi resolver và lỗi parse/validation của query.

~~~json
{
  "errors": [
    {
      "message": "Request could not be completed.",
      "extensions": {
        "code": "INTERNAL_ERROR",
        "requestId": "req_4f91a2"
      }
    }
  ]
}
~~~

**gRPC hoặc RPC**

Kiểm tra status code, status description và metadata/trailing metadata. Không đặt stack trace hoặc credential vào description. Nếu dùng structured error detail, chỉ gửi loại detail đã được công bố và không chứa dữ liệu nội bộ. Test client không có quyền vẫn nhận thông tin tối thiểu cần thiết.

**API gateway và reverse proxy**

Gateway có thể tự sinh lỗi trước khi request đến ứng dụng. Kiểm tra 4xx/5xx do gateway tạo, lỗi timeout upstream, TLS và rate limit. Đảm bảo gateway không trả trang debug mặc định, upstream hostname, internal IP hoặc response body thô từ dịch vụ phía sau.

**WebSocket và message consumer**

Nếu ứng dụng gửi error event hoặc error message qua WebSocket/queue, kiểm tra schema và nội dung giống như HTTP response. Không gửi exception nguyên bản vào event mà client hoặc service khác nhận được.

## 9. Kiểm thử khác biệt lỗi để ngăn dò thông tin

Không chỉ nội dung response có thể làm lộ dữ liệu. Khác biệt về status, message, kích thước hoặc thời gian phản hồi có thể giúp suy đoán tài nguyên tồn tại hay không.

Ví dụ, endpoint đăng nhập hoặc khôi phục mật khẩu có thể trả:

- "Email không tồn tại" khi tài khoản chưa đăng ký.
- "Sai mật khẩu" khi tài khoản tồn tại.
- "Tài khoản bị khóa" khi tài khoản có trạng thái đặc biệt.

Những khác biệt này tạo điều kiện dò danh sách tài khoản. Tùy mục đích và chính sách, có thể dùng thông báo chung như "Thông tin đăng nhập không hợp lệ" hoặc "Nếu tài khoản phù hợp, hướng dẫn sẽ được gửi". Không nhất thiết mọi lỗi phải có response giống hệt nhau; cần xác định thông tin nào được phép tiết lộ và kiểm thử tính nhất quán cho các trường hợp nhạy cảm.

Test differential response nên so sánh:

| Thuộc tính | Cách so sánh |
|---|---|
| HTTP status | Các trường hợp cần giữ bí mật có status tương đương theo policy |
| Public error code | Không mã hóa sự tồn tại của tài khoản/tài nguyên ngoài ý muốn |
| Message | Không khác nhau theo dữ liệu bí mật |
| Body shape | Không có trường phụ chỉ xuất hiện khi tài nguyên tồn tại |
| Content length | Tránh khác biệt lớn có thể tiết lộ nhánh xử lý |
| Timing | Đo theo nhiều lần, kiểm soát nhiễu; tìm chênh lệch rõ và ổn định |

Không yêu cầu thời gian thực thi bằng nhau tuyệt đối; hệ thống phân tán có nhiễu tự nhiên. Mục tiêu là phát hiện chênh lệch ổn định và có ý nghĩa, sau đó đánh giá xem nó có tiết lộ trạng thái nhạy cảm hay không.

## 10. Kiểm tra môi trường production và debug mode

Một lỗi có thể an toàn trong production nhưng lộ thông tin khi cấu hình debug bị bật nhầm. Kiểm thử cấu hình ở môi trường triển khai thật hoặc môi trường staging tương đương.

Các trường hợp cần xác minh:

- Debug mode, verbose error page và developer exception page bị tắt trong production.
- Framework không trả stack trace mặc định khi exception chưa được xử lý.
- Source map, đường dẫn source và tên package không được nhúng vào error response công khai.
- Error handler dùng cùng chính sách cho mọi route và mọi loại exception.
- Reverse proxy không thay response lỗi bằng trang mặc định có internal host hoặc upstream detail.
- Feature flag hoặc biến môi trường không bật debug output ngoài ý muốn.
- Cấu hình sau deploy không vô tình thay đổi content type hoặc bật response serialization debug.

Không chỉ kiểm tra biến cấu hình. Gửi request tạo lỗi thật qua đường mạng công khai của môi trường kiểm thử và xem response cuối cùng sau gateway, CDN hoặc load balancer.

## 11. Output encoding và frontend error rendering

Ngay cả thông báo lỗi do ứng dụng tạo ra cũng cần được render an toàn. Một frontend có thể biến chuỗi response thành HTML hoặc JavaScript.

Kiểm thử:

- Error message được đưa vào DOM bằng text API hoặc template auto-escaping.
- Không dùng innerHTML để hiển thị detail hoặc message chưa được tin cậy.
- Không đưa message vào inline script, event handler, URL hoặc CSS.
- Nếu client lưu lỗi để hiển thị sau, nội dung vẫn được encode tại lần render.
- Dashboard log và trang hỗ trợ áp dụng encoding độc lập; dữ liệu đã được encode cho JSON không tự an toàn cho HTML.
- Giá trị Unicode, CR/LF và chuỗi dài không phá vỡ layout, log hoặc cấu trúc DOM.

Ví dụ an toàn:

~~~javascript
const message = apiError.title || "Request failed";
document.querySelector("#error-message").textContent = message;
~~~

Ví dụ cần loại bỏ:

~~~javascript
document.querySelector("#error-message").innerHTML = apiError.detail;
~~~

JSON serializer chỉ bảo vệ cấu trúc JSON. Nó không thay thế HTML encoding, URL validation, parameterized SQL hoặc cách truyền tham số an toàn cho shell.

## 12. Kiểm tra log và hệ thống quan sát

Response có thể sạch nhưng logger vẫn ghi toàn bộ exception hoặc request. Test log riêng, bởi dữ liệu có thể xuất hiện trong file, stdout, APM, tracing span, audit event hoặc error tracker.

Một log an toàn có thể ghi:

~~~json
{
  "event": "api_request_failed",
  "requestId": "req_4f91a2",
  "route": "/api/accounts",
  "method": "POST",
  "status": 500,
  "errorCode": "INTERNAL_ERROR",
  "errorClass": "DatabaseUnavailable"
}
~~~

Các kiểm tra quan trọng:

- Authorization, Cookie, Set-Cookie, mật khẩu và token được che hoặc loại bỏ.
- Request body và query string không bị ghi nguyên dạng khi chứa dữ liệu nhạy cảm.
- Exception message từ thư viện được phân loại hoặc redacted trước khi ghi.
- CR/LF và ký tự điều khiển không thể tạo dòng log giả.
- Metric label không chứa email, URL tùy ý, tên file hoặc raw exception.
- APM breadcrumb và tracing attribute không tự động thu toàn bộ request/response body.
- Dashboard và export không hiển thị stack trace cho vai trò không được phép.

Nếu cần lưu stack trace để điều tra, test phải xác minh nó chỉ xuất hiện ở sink nội bộ được bảo vệ, gắn với request ID và không chứa secret. Redaction cần áp dụng trước khi dữ liệu rời khỏi tiến trình; chỉ che trên giao diện dashboard là quá muộn nếu raw log đã được sao chép.

## 13. Tự động hóa kiểm tra rò rỉ

Có thể tạo helper test để quét response body và header theo tập marker hoặc pattern nhạy cảm.

~~~python
def assert_no_sensitive_markers(response, markers):
    body = response.get_data(as_text=True)
    headers = "\n".join(
        f"{key}: {value}"
        for key, value in response.headers.items()
    )

    exposed = body + "\n" + headers

    for marker in markers:
        assert marker not in exposed

    forbidden_patterns = [
        r"Traceback \(most recent call last\)",
        r"(?i)password\s*=",
        r"(?i)authorization\s*:\s*bearer",
        r"(?i)jdbc:[a-z]+://",
        r"(?i)server stack trace",
        r"(?i)/var/www/|/srv/|C:\\\\inetpub\\\\",
    ]

    import re
    for pattern in forbidden_patterns:
        assert re.search(pattern, exposed) is None
~~~

Pattern cần điều chỉnh theo nền tảng. Tránh dùng regex quá rộng khiến test thất bại vì một thông điệp công khai hợp lệ. Ưu tiên marker giả lập được gieo vào input/exception vì chúng xác định chính xác nguồn rò rỉ. Giữ helper dùng chung để mọi endpoint chạy cùng tiêu chí.

Kết hợp các cách kiểm thử:

- Unit test cho mapper từ exception nội bộ sang public error.
- Integration test qua middleware, router và serializer.
- Contract test để khóa schema lỗi và mã lỗi công khai.
- End-to-end test qua gateway/CDN để phát hiện trang debug hoặc header được thêm ở tầng ngoài.
- Fuzz test input sai kiểu, JSON hỏng, ký tự điều khiển và payload lớn.
- Regression test cho các lỗi rò rỉ đã từng được phát hiện.

## 14. Xử lý false positive và duy trì chất lượng test

Một test không nên cấm mọi từ như "error", "database" hoặc "file" vì thông điệp công khai có thể cần những từ đó. Cần xác định dữ liệu cụ thể nào là bí mật hoặc nội bộ, rồi test đúng ranh giới.

Ví dụ:

- "Không thể hoàn tất yêu cầu" là thông điệp công khai phù hợp.
- "Không thể kết nối tới database" có thể tiết lộ kiến trúc và không cần thiết với client.
- "Email không đúng định dạng" có thể phù hợp nếu tên trường được công bố.
- "Email person@example.com không tồn tại trong bảng users" có thể làm lộ dữ liệu và cấu trúc nội bộ.

Khi test thất bại, báo endpoint, status, public error code, marker bị lộ và vị trí xuất hiện (body/header/log). Không in toàn bộ response hoặc log có thể chứa secret vào CI output. Dùng redaction trong reporter test và lưu artifact có kiểm soát.

Mỗi khi thêm dependency, thay đổi framework, middleware, gateway hoặc error handler, chạy lại bộ test. Nâng cấp thư viện có thể thay đổi exception message hoặc bật trang lỗi mặc định mà không có thay đổi trong code nghiệp vụ.

## 15. Checklist trước khi phát hành

- [ ] Error response chỉ chứa status, public code, thông điệp đã duyệt và request ID.
- [ ] Không trả stack trace, exception message, SQL, hostname, đường dẫn tuyệt đối hoặc cấu hình.
- [ ] Không phản chiếu raw input, token, cookie, mật khẩu, dữ liệu cá nhân hoặc payload file.
- [ ] Validation error chỉ dùng tên trường đã biết và mã quy tắc; số lượng lỗi có giới hạn.
- [ ] Lỗi từ parser, database, filesystem, queue và dịch vụ ngoài đều qua error handler thống nhất.
- [ ] Header, cookie, redirect và cache policy được kiểm tra riêng.
- [ ] GraphQL/RPC/gateway/WebSocket không đưa diagnostic nội bộ vào message công khai.
- [ ] Các luồng đăng nhập, khôi phục mật khẩu và tra cứu tài nguyên không tạo khác biệt giúp dò dữ liệu nhạy cảm.
- [ ] Debug mode và developer error page tắt trong production; test qua đường mạng thực tế.
- [ ] Frontend và dashboard render error text an toàn theo ngữ cảnh.
- [ ] Log/APM có request ID, được redaction trước khi lưu và có quyền truy cập/retention phù hợp.
- [ ] Integration, contract, end-to-end và regression test chạy với marker giả lập.
- [ ] CI không in nguyên response hoặc log nhạy cảm khi assertion thất bại.

Một error response an toàn vẫn cần hữu ích. Client nhận được mã lỗi ổn định, thông điệp có thể hành động và request ID; đội vận hành tìm được nguyên nhân qua hệ thống chẩn đoán nội bộ. Bộ test phải chứng minh ranh giới này trên body, header, log và giao diện, để thay đổi code hoặc cấu hình không vô tình biến lỗi nội bộ thành kênh tiết lộ thông tin.
