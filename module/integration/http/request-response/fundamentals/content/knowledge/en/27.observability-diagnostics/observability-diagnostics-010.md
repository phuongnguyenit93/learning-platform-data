# Ẩn thông tin xác thực, cookie và dữ liệu cá nhân trong bằng chứng chẩn đoán

> **Chương:** Quan sát và chẩn đoán  
> **Phạm vi:** HTTP request-response và các bằng chứng dùng để điều tra lỗi giữa client, proxy, gateway và server.

Một yêu cầu hỗ trợ kỹ thuật thường bắt đầu bằng câu “Hãy gửi request/response, ảnh Network hoặc log để xem lỗi”. Những bằng chứng đó rất hữu ích để phân tích URL, method, status code, header, body, phiên bản HTTP, redirect, cache và lỗi truyền tải. Nhưng chúng cũng có thể chứa **mật khẩu, access token, session cookie, thông tin cá nhân và dữ liệu nghiệp vụ**. Nếu sao chép nguyên trạng vào issue, email, công cụ theo dõi lỗi hoặc nhóm chat, người nhận có thể vô tình được trao quyền truy cập tài khoản hay dữ liệu mà họ không cần.

Bài học này hướng dẫn cách **giữ lại tín hiệu kỹ thuật cần thiết để chẩn đoán HTTP** trong khi loại bỏ hoặc thay thế giá trị nhạy cảm trước khi lưu trữ hoặc chia sẻ. Mục tiêu không phải xóa hết mọi thứ: một bằng chứng tốt vẫn cho biết request nào gặp lỗi, ở bước nào, lỗi HTTP hay lỗi mạng, và có liên quan đến header, body, redirect, content negotiation hoặc cache hay không.

## 1. Bằng chứng chẩn đoán HTTP là gì và vì sao có rủi ro?

**Bằng chứng chẩn đoán** là dữ liệu ghi lại một phần hoạt động của request-response để điều tra sự cố, ví dụ:

- Request/response thô: request line, status line, header và body.
- Log của ứng dụng Java, client HTTP, servlet filter, reverse proxy, API gateway hoặc load balancer.
- Bản xuất **HAR** (HTTP Archive) và mục **Network** trong Developer Tools của trình duyệt.
- Lệnh `curl` sao chép từ trình duyệt, kết quả `curl -v`, `curl --trace`, Postman hoặc công cụ thử API.
- Trace/span phân tán, log APM, dữ liệu thu từ OpenTelemetry, báo cáo lỗi và ảnh chụp màn hình.
- Bản ghi gói tin hoặc dữ liệu tại proxy có khả năng giải mã TLS trong môi trường được cấp phép.

Mỗi nguồn có cách ghi khác nhau. Có công cụ chỉ lưu metadata, nhưng cũng có công cụ lưu **toàn bộ request/response header, query string, cookie hoặc body**. Không nên suy luận rằng dữ liệu “chỉ để debug” nên mặc nhiên an toàn.

Ví dụ: request `GET /v1/profile` trả `401 Unauthorized`. Người hỗ trợ chỉ cần biết endpoint, status, thời điểm tương đối, loại xác thực được dùng và request ID. Họ **không cần giá trị** của access token hoặc cookie. Nếu file HAR chứa những giá trị đó, việc đính kèm HAR chưa kiểm tra có thể gây lộ phiên đăng nhập.

### Cần phân biệt ba thao tác

| Thao tác | Ý nghĩa | Hệ quả khi chia sẻ |
|---|---|---|
| **Không thu thập** (*data minimization*) | Tránh ghi dữ liệu nhạy cảm ngay từ đầu | Ưu tiên cao nhất: dữ liệu không tồn tại trong log sẽ không bị lộ từ log |
| **Ẩn hoặc loại bỏ** (*redaction*) | Thay giá trị bằng dấu đại diện hoặc bỏ trường trước khi xuất bản bằng chứng | Phù hợp khi không cần biết giá trị ban đầu |
| **Thay bằng mã giả** (*pseudonymization*) | Dùng định danh thay thế để liên kết các sự kiện mà không hiển thị giá trị gốc | Vẫn có thể liên kết đến cá nhân; không đồng nghĩa dữ liệu đã ẩn danh hoàn toàn |

Trong thực tế, **không thu thập** thường an toàn hơn **thu thập rồi mới xóa**. Bản log gốc, bản sao trong bộ nhớ đệm, file tạm hoặc ảnh chụp màn hình vẫn có thể chứa thông tin chưa được làm sạch.

## 2. Nhận diện thông tin nhạy cảm ở mọi phần của HTTP

Không chỉ header `Authorization` mới nguy hiểm. Cùng một giá trị bí mật có thể xuất hiện nhiều lần: trong URL, header, body, response, redirect và log được nối chuỗi từ nhiều nguồn.

| Vị trí trong thông điệp | Ví dụ thường gặp | Vì sao cần kiểm soát |
|---|---|---|
| **URL — query string** | `?access_token=...`, `?api_key=...`, `?email=...`, mã khôi phục hoặc mã ủy quyền | URL dễ xuất hiện trong log, lịch sử, analytics, `Referer` hoặc ảnh |
| **URL — path** | `/users/123456789`, `/customers/user@example.test`, số đơn hàng | Định danh cá nhân hoặc mã nghiệp vụ có thể bị ghi nguyên dạng |
| **Request headers** | `Authorization`, `Proxy-Authorization`, `X-API-Key`, `Cookie`, custom secret header | Có thể chứa thông tin dùng để xác thực hoặc chiếm phiên |
| **Response headers** | `Set-Cookie`, `Location` mang mã/token, custom token header | Server có thể cấp phiên mới hoặc đưa bí mật vào URL redirect |
| **Request body** | `password`, `otp`, JSON, form, GraphQL variables, XML, multipart upload | Chứa thông tin xác thực, dữ liệu cá nhân hoặc file đính kèm |
| **Response body** | Hồ sơ khách hàng, địa chỉ, mã xác minh, thông tin thanh toán, dữ liệu lỗi trả lại input | Có thể chứa dữ liệu nhạy cảm dù status là `200`, `400` hoặc `500` |
| **Metadata và trace** | IP, `X-Forwarded-For`, `Forwarded`, user ID, thiết bị, thời gian, `baggage` | Có thể giúp xác định, định vị hoặc liên kết hoạt động của một cá nhân |
| **Ảnh và file xuất** | HAR, ảnh Network, “Copy as cURL”, file trace, CSV, log nén | Có thể bao gồm các phần bị khuất trên màn hình hoặc metadata ẩn |

**Token phải được coi như mật khẩu trong phạm vi quyền mà token cấp.** Với HTTP Basic, chuỗi Base64 chỉ là cách mã hóa có thể giải ngược, **không phải mã hóa bảo mật**. Với Bearer token, JWT hoặc session ID, không nên cho rằng có thể công khai vì chuỗi trông ngẫu nhiên hoặc có chữ ký. JWT có thể chứa claim nhạy cảm trong phần payload có thể giải mã; dù claim không nhạy cảm, **toàn bộ token** vẫn có thể được dùng để truy cập API cho đến khi hết hạn hoặc bị thu hồi.

**Cookie cũng là thông tin xác thực tiềm năng.** Cờ `HttpOnly` giúp JavaScript trên trang không đọc được cookie theo cách thông thường; nó không khiến giá trị cookie an toàn khi được xuất hiện trong bản HAR, request HTTP hay log server. Cờ `Secure` và `SameSite` cũng không thay thế việc che cookie trước khi chia sẻ bằng chứng.

Dữ liệu cá nhân bao gồm thông tin nhận diện trực tiếp (họ tên, email, điện thoại, địa chỉ) và thông tin có thể liên kết gián tiếp (IP, tài khoản, mã đơn hàng, định danh thiết bị, vị trí, lịch sử thao tác). Một chuỗi `request_id` hoặc `trace_id` có thể cần để đối chiếu log, nhưng vẫn phải hạn chế người xem và thời gian lưu vì nó có thể mở đường đến dữ liệu khác.

## 3. Giữ được gì khi không thể chia sẻ giá trị gốc?

Khi điều tra lỗi HTTP, hãy xác định **câu hỏi kỹ thuật trước**, sau đó chỉ thu bằng chứng cần để trả lời nó.

| Câu hỏi chẩn đoán | Bằng chứng thường đủ dùng | Thông tin nên tránh ghi nguyên giá trị |
|---|---|---|
| Client gọi đúng API chưa? | Method, hostname được phép công bố, **route template** như `/v1/orders/{orderId}` | URL có query token, email, ID thật |
| Vì sao nhận `401` hoặc `403`? | Status, loại cơ chế xác thực, `auth_present=true`, mã lỗi không nhạy cảm, request ID | Mật khẩu, `Authorization`, cookie phiên, mã OTP |
| Cache có dùng lại phản hồi sai? | `Cache-Control`, `ETag` hoặc `Vary` đã được xem xét, status `304`, diễn biến cache | `ETag` có nhúng định danh/token hoặc nội dung cá nhân |
| Redirect đi sai đâu? | Số lần redirect, status `301`/`302`/`307`/`308`, scheme/host/path **đã làm sạch** | Query `code`, `state`, token trong `Location` |
| Content negotiation bị lỗi? | `Accept`, `Content-Type`, `Accept-Encoding`, status `406`/`415` | Request body, custom header mang thông tin khách hàng |
| Client/server không trao đổi được? | Phân loại DNS/TLS/timeout/reset, giao thức HTTP, thời gian xử lý, correlation ID thích hợp | Bản trace chứa cookie, payload hoặc URL bí mật |
| Dịch vụ trả body không đúng schema? | JSON schema, tên field cho phép, loại dữ liệu, kích thước, bản ghi tổng hợp hoặc fixture giả | JSON thật chứa email, địa chỉ, thông tin thanh toán |

**Route template** là dạng mẫu của endpoint, ví dụ `/v1/users/{userId}`. Nó khác với đường dẫn thực `/v1/users/83924`. Chỉ ghi mẫu khi thực sự có mẫu đã được hệ thống định nghĩa; đổi tên path tùy tiện sau khi ghi mà không kiểm tra có thể làm mất tín hiệu lỗi routing.

Ngay cả dữ liệu có vẻ vô hại như hostname nội bộ, địa chỉ IP, timestamp chính xác đến mili giây, một trace ID hay `ETag` cũng cần cân nhắc theo phạm vi chia sẻ. Với đối tượng ngoài nhóm vận hành, có thể cần làm mờ thêm các thành phần này.

## 4. Ví dụ làm sạch một HTTP request và response

Tình huống giả định: frontend đặt hàng, nhận lỗi sau một request có token, cookie và email. Đoạn dưới chỉ là dữ liệu **minh họa**, không chứa thông tin xác thực thật.

### 4.1. Bằng chứng thô không nên chuyển tiếp

```http
POST /v1/orders?campaign=autumn&customerEmail=demo%40example.test HTTP/1.1
Host: api.example.test
Authorization: Bearer EXAMPLE_ACCESS_TOKEN
Cookie: session=EXAMPLE_SESSION; locale=vi
Content-Type: application/json
X-Request-Id: req-demo-17

{"customerEmail":"demo@example.test","deliveryAddress":"EXAMPLE_ADDRESS","productId":"sku-27","quantity":2}
```

```http
HTTP/1.1 302 Found
Location: https://app.example.test/checkout/callback?code=EXAMPLE_ONE_TIME_CODE
Set-Cookie: session=EXAMPLE_NEW_SESSION; HttpOnly; Secure; SameSite=Lax
Cache-Control: no-store
```

Dù đây là ví dụ giả, một log thực có cùng cấu trúc có thể cho người đọc thấy **token, session cookie, email, địa chỉ giao hàng và mã dùng một lần trên redirect**.

### 4.2. Bằng chứng đã che cho việc trao đổi kỹ thuật

```http
POST /v1/orders?campaign=autumn&customerEmail=[REDACTED_EMAIL] HTTP/1.1
Host: api.example.test
Authorization: [REDACTED_SECRET]
Cookie: [REDACTED_COOKIE]
Content-Type: application/json
X-Request-Id: req-demo-17

{"customerEmail":"[REDACTED_EMAIL]","deliveryAddress":"[REDACTED_ADDRESS]","productId":"sku-27","quantity":2}
```

```http
HTTP/1.1 302 Found
Location: https://app.example.test/checkout/callback?code=[REDACTED_SECRET]
Set-Cookie: [REDACTED_COOKIE]
Cache-Control: no-store
```

Dấu `[REDACTED_*]` cho biết **đã có trường nhưng giá trị bị loại bỏ**. Trong thực tế có thể dùng ký hiệu nhất quán như `[REDACTED]`, `<TOKEN_REMOVED>`, miễn là không khiến người đọc tưởng đây là giá trị HTTP thật có thể gửi lại. Đoạn đã che là **tài liệu phục vụ chẩn đoán**, không phải request có thể chạy nguyên văn.

Các tín hiệu còn giữ được:

1. Request dùng `POST`, HTTP/1.1, `Content-Type: application/json`.
2. Yêu cầu có header xác thực và cookie; có thể ghi thêm `authorization_present=true`, `cookie_present=true` mà không nêu giá trị.
3. Server trả `302`, chuyển hướng sang callback và có thiết lập cookie mới.
4. Response có `Cache-Control: no-store` — chi tiết có thể quan trọng khi phân tích hành trình đăng nhập hoặc thanh toán.
5. `X-Request-Id` minh họa cách liên kết một request với log phía server; trong môi trường thật, chia sẻ ID này theo đúng phạm vi được cấp.

Khi chỉnh body, phải kiểm tra tính nhất quán của metadata: `Content-Length` cũ không còn đúng với body đã thay; `Content-Encoding`, checksum, chữ ký, `Digest` hoặc header toàn vẹn có thể không còn phù hợp. Với **bằng chứng đã chỉnh sửa để giải thích**, nên bỏ các header không còn đáng tin hoặc chú thích rõ “body đã được thay đổi”. Không đem bản đã che dùng làm dữ liệu đối chứng byte-for-byte khi phân tích chữ ký hay lỗi nén.

## 5. Quy tắc che dữ liệu theo vị trí

### 5.1. Request và response header

**Mặc định loại bỏ toàn bộ giá trị** của header xác thực, kể cả khi tên header được viết khác chữ hoa/chữ thường:

```text
Authorization: [REDACTED]
Proxy-Authorization: [REDACTED]
Cookie: [REDACTED]
Set-Cookie: [REDACTED]
X-API-Key: [REDACTED]
```

Danh sách này không đầy đủ: ứng dụng có thể dùng `X-Auth-Token`, `Api-Key`, `X-Session-Id` hoặc header tự thiết kế. Xây quy tắc từ **schema và hợp đồng API thực tế**, không chỉ một regex tìm chữ “password”. Nếu cần chứng minh đã có header hay chưa, lưu **tên header** và một cờ Boolean, không lưu giá trị.

Có thể giữ các header mang ngữ nghĩa HTTP như `Accept`, `Content-Type`, `Cache-Control`, `Vary`, `Content-Encoding` sau khi xem xét chúng có chứa định danh hoặc thông tin nội bộ không. Riêng `Location`, `Referer`, `Forwarded`, `X-Forwarded-For`, `Content-Disposition` và custom response header cần kiểm tra vì có thể nhúng URL, IP hoặc tên file có dữ liệu cá nhân.

### 5.2. URL, query và đường dẫn

URL cần được phân tích thành **scheme, host, port, path và từng cặp query key/value** trước khi làm sạch. Không chỉ tìm `token=` trong chuỗi nguyên trạng.

- Với query key bí mật như `access_token`, `api_key`, `code`, `password`, `refresh_token`, `signature`: bỏ giá trị; tùy chính sách có thể bỏ luôn cặp key/value.
- Với email, điện thoại, số định danh trong query: thay giá trị bằng dấu đại diện. Kiểm tra cả query key lặp và cách viết khác nhau như `customer_email`, `emailAddress`.
- Với định danh trong path: dùng route template có sẵn hoặc thay riêng segment nhạy cảm.
- Với URL nhúng trong header `Location` và `Referer`: áp dụng **cùng quy tắc** như URL ở request line.
- Không bỏ qua fragment, URL chứa `user:password@host`, hoặc URL được mã hóa URL-encoding/Base64 rồi đặt trong tham số khác.

Ví dụ:

```text
Trước: GET /v1/accounts/83924?email=demo%40example.test&debug=true
Sau:   GET /v1/accounts/{accountId}?email=[REDACTED]&debug=true
```

Trong hệ thống ghi log mới, lưu riêng `http.route=/v1/accounts/{accountId}` hoặc trường tương đương thường tốt hơn ghi `url.full` rồi sửa về sau.

### 5.3. Body JSON, form, XML và multipart

Nếu cần giữ cấu trúc để điều tra serialization hoặc content negotiation, hãy **phân tích cú pháp theo định dạng**, rồi loại bỏ field nhạy cảm ở mọi cấp lồng nhau:

```json
{
  "orderId": "[REDACTED_ID]",
  "customer": {
    "email": "[REDACTED_EMAIL]",
    "phone": "[REDACTED_PHONE]"
  },
  "items": [
    {"sku": "sku-27", "quantity": 2}
  ],
  "payment": "[REDACTED_OBJECT]"
}
```

Cũng phải xét JSON array, GraphQL `variables`, key động, form `application/x-www-form-urlencoded`, multipart có file, XML attribute và text node. Với nội dung không rõ cấu trúc hoặc file nhị phân, mặc định **không đính kèm body**; có thể ghi `body_present=true`, MIME type, kích thước hoặc schema/fixture giả nếu thực sự phục vụ điều tra.

Không bao giờ xem thông báo lỗi là tự động an toàn. Server đôi khi phản hồi lại email, body gốc, tên file, token hoặc một đoạn stack trace có dữ liệu riêng tư khi trả `400` hoặc `500`. Log response cần được kiểm soát như log request.

### 5.4. Ảnh chụp, HAR và bản xuất công cụ

Trong DevTools, một request có thể có nhiều tab: **Headers**, **Payload**, **Preview**, **Response**, **Cookies**. Che một chỗ trên màn hình không có nghĩa bản xuất HAR sạch, vì HAR có thể lưu các trường khác không đang hiển thị.

Trước khi chia sẻ:

1. Ưu tiên ảnh chỉ hiển thị phần có liên quan, hoặc tạo bản xuất metadata đã cho phép.
2. Nếu cần ảnh, **cắt bỏ vùng không cần thiết**; với dữ liệu nhạy cảm còn lại, che kín bằng hình chữ nhật đặc rồi xuất thành ảnh phẳng. Kiểm tra file cuối để chắc chắn không còn lớp văn bản hoặc thông tin phụ đính kèm.
3. Với HAR/JSON/log, kiểm tra toàn bộ file và các bản ghi liên quan, không chỉ dòng đang xem. Có thể có cả `request.cookies`, `response.cookies`, `postData`, `text`, `headers` và URL.
4. Mở lại **chính file sẽ gửi** để xem nó còn chứa token, cookie, email, số điện thoại, file upload hoặc URL có bí mật không.

**“Copy as cURL” không an toàn theo mặc định**: lệnh sao chép có thể bao gồm `Authorization`, `Cookie` và body. Dán lệnh đó vào issue, tài liệu hoặc terminal được ghi lịch sử có thể làm lộ thông tin xác thực. Cần che trước khi chia sẻ và cân nhắc nơi lệnh được lưu. Tương tự, các chế độ `curl -v` hoặc `curl --trace` có thể đưa header và nội dung truyền tải vào output tùy phiên bản và cấu hình; không mặc định coi chúng là bản log sạch.

## 6. Thu thập có chủ đích thay vì log toàn bộ request

Một bản ghi chẩn đoán cho lỗi HTTP thường có thể thu gọn thành thông tin như sau:

```json
{
  "event": "http_client_response",
  "method": "POST",
  "route": "/v1/orders",
  "http_version": "HTTP/2",
  "status": 403,
  "duration_ms": 184,
  "response_content_type": "application/problem+json",
  "auth_present": true,
  "request_body_logged": false,
  "correlation_id": "diag-example-17"
}
```

Đây là **ví dụ cấu trúc log**, không phải thông tin liên hệ hay định danh thật. Nó cho biết giao thức, method, route, mã lỗi, thời gian, content type và có hay không cơ chế xác thực, trong khi không ghi token, cookie, query và body.

Với ứng dụng Java, một helper quan sát có thể được thiết kế chỉ nhận metadata đã được kiểm soát:

```java
public final class HttpDiagnosticLog {
    private HttpDiagnosticLog() {}

    // routeTemplate phải đến từ danh sách route cho phép, không lấy nguyên URL/path.
    public static void record(
            String method,
            String routeTemplate,
            int status,
            long durationMs,
            String correlationId) {
        System.out.printf(
            "method=%s route=%s status=%d duration_ms=%d correlation_id=%s%n",
            method, routeTemplate, status, durationMs, correlationId);
    }
}
```

Hàm minh họa cố ý **không nhận** `HttpRequest`, request headers, body hoặc URL đầy đủ, nhờ đó người gọi khó vô tình ghi toàn bộ dữ liệu. Nhưng giá trị `routeTemplate` và `correlationId` vẫn phải được hệ thống cấp và kiểm tra; đưa raw user input vào hai tham số này vẫn có thể lộ dữ liệu hoặc gây log injection. Với log sản xuất nên dùng structured logging, encoding an toàn và quy tắc kiểm soát truy cập thay vì nối chuỗi đầu vào không tin cậy.

Trong ứng dụng thực tế, logging interceptor/filter nên tập trung vào:

- **Method và route template** thay cho URL đầy đủ có query.
- **Status code, lỗi mạng đã phân loại, HTTP version, thời gian xử lý**.
- **Header cho phép** hoặc dấu hiệu có/không có header nhạy cảm, thay cho toàn bộ map headers.
- **Kích thước** hoặc schema thay cho body, trừ lúc có lý do rõ ràng để thu thêm.
- **Trace/correlation ID có chính sách** để truy vết giữa client, gateway và service.

Cần tránh gắn thông tin bí mật vào `span attributes` hoặc `baggage` của trace; một trường trong trace có thể được truyền qua nhiều dịch vụ và lưu ở hệ thống quan sát khác.

### Ví dụ gọi curl với đầu ra tối thiểu

Khi chỉ cần xác nhận status và thời gian cho một endpoint có thể kiểm tra công khai hoặc đã được phép, không cần in body hay header:

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'http_status=%{http_code} total_seconds=%{time_total}\n' \
  'https://api.example.test/health'
```

Lệnh trên giúp đo một số tín hiệu cơ bản. Nó **không tạo bộ chứng cứ đầy đủ** cho mọi lỗi: nếu đang điều tra redirect, TLS hay content negotiation, có thể cần thêm metadata đã chọn. Tránh in URL thực khi URL có token, hoặc xuất trọn verbose/trace rồi gửi đi. Không đưa secret thẳng vào lệnh chia sẻ vì command history, process listing và log terminal có thể lưu chuỗi đó.

## 7. Thiết kế quy trình redaction đáng tin cậy

Một quy trình che thông tin đáng tin cậy nên có **nhiều lớp**:

```mermaid
flowchart TD
  A[Phát sinh HTTP request/response] --> B{Có cần ghi nội dung thô?}
  B -->|Không| C[Chỉ thu metadata đã cho phép]
  B -->|Có, được phê duyệt| D[Thu tối thiểu ở vùng bảo vệ]
  D --> E[Phân tích URL, header, body theo cấu trúc]
  E --> F[Loại bỏ credential, cookie, PII và trường riêng]
  F --> G[Kiểm tra bản xuất cuối cùng]
  C --> G
  G --> H{Còn dữ liệu nhạy cảm?}
  H -->|Có| E
  H -->|Không| I[Chia sẻ theo phạm vi và thời hạn phù hợp]
```

**Bước 1 — Xác định mục đích.** Ví dụ: tìm vì sao `POST` nhận `415 Unsupported Media Type`. Khi đó `Content-Type` và format payload mẫu thường cần hơn nội dung hồ sơ khách hàng thật.

**Bước 2 — Dùng allowlist làm mặc định.** Xác định trước trường được phép ghi. Một danh sách chỉ chặn `password` và `token` sẽ bỏ sót các trường mới như `sessionKey`, `clientSecret`, `loginCode` hoặc header tự thiết kế.

**Bước 3 — Phân tích dữ liệu theo cấu trúc.** Parse HTTP header không phân biệt hoa/thường ở tên; parse URL theo thành phần; parse JSON, form, XML theo kiểu dữ liệu. Cần lưu ý giá trị được encode, key lặp, dữ liệu lồng nhau, escape sequence và header do proxy thêm vào. Chỉ dùng regex trên toàn bộ file là biện pháp bổ trợ, **không đủ để bảo đảm che sạch**.

**Bước 4 — Kiểm tra cả hai chiều.** Request và response có thể cùng chứa bí mật, đặc biệt là `Authorization` ở request và `Set-Cookie`, `Location` ở response. Error body và redirect response cũng nằm trong phạm vi cần kiểm tra.

**Bước 5 — Kiểm tra bằng mẫu giả lập.** Thử các tình huống token trong header, query, JSON lồng nhau, key viết hoa khác nhau, cookie nhiều cặp, request lặp lại qua redirect, và giá trị đã URL-encode. Dùng token giả, không dùng phiên đăng nhập thật khi thử cơ chế che dữ liệu.

**Bước 6 — Chỉ chia sẻ bản đã kiểm tra.** Mở lại file/ảnh cuối cùng và xác minh không còn giá trị thật. Giới hạn người truy cập, thời gian lưu và nơi xuất dữ liệu theo chính sách tổ chức. Bản ghi thô, nếu buộc phải giữ để điều tra, cần nằm ở vùng riêng có quyền truy cập hạn chế; không đính kèm cùng bản đã làm sạch.

### Cẩn thận với việc thay token bằng hash

Nếu cần biết hai request có dùng **cùng một** định danh hay không, có thể cân nhắc mã giả ổn định có kiểm soát, ví dụ HMAC với khóa bảo mật do hệ thống quản lý:

```text
userId thật       -> pseudonym có kiểm soát
request thứ nhất   -> actor_7f3c...
request thứ hai    -> actor_7f3c...
```

Chỉ dùng cách này khi có nhu cầu tương quan và phạm vi lưu trữ rõ ràng. Hash thông thường như `SHA-256(email)` **không tự động ẩn danh an toàn**: email, số điện thoại và các giá trị có không gian dự đoán nhỏ dễ bị dò bằng từ điển. Mã giả vẫn là dữ liệu có khả năng liên kết; người có quyền với khóa/ánh xạ có thể khôi phục quan hệ danh tính. Nếu không cần tương quan, thay bằng `[REDACTED]` thường phù hợp hơn.

## 8. Các lỗi thường gặp khi che dữ liệu

| Cách làm tưởng an toàn | Vấn đề thực tế | Cách xử lý |
|---|---|---|
| Chỉ che header `Authorization` | Cookie, query token, request body hoặc response vẫn chứa bí mật | Xác định đầy đủ bề mặt request **và** response |
| Chỉ che phần đang thấy trong Network tab | File HAR hoặc “Copy as cURL” chứa thêm giá trị không hiển thị | Kiểm tra file xuất cuối cùng |
| Thay vài ký tự cuối của access token rồi giữ phần còn lại | Một phần token, claim JWT hoặc tiền tố có thể tiết lộ thông tin; cũng khó kiểm chứng mức an toàn | Loại toàn bộ giá trị trừ khi có chính sách chuyên biệt |
| Ghi URL đầy đủ cho mọi request | URL có thể chứa email, mật khẩu, mã xác thực hoặc query bí mật | Ghi route template và query key được phép |
| Log mọi body khi có lỗi `5xx` | Nhánh lỗi cũng mang thông tin cá nhân, đôi khi nhiều hơn nhánh thành công | Thu schema, kích thước, loại lỗi; chỉ mở rộng có kiểm soát |
| Dùng regex tìm `password` | Bỏ sót tên field khác, nested object, URL encoding và header custom | Allowlist + parser cấu trúc + kiểm tra bổ sung |
| Lưu hash email rồi coi như hoàn toàn vô danh | Có thể dò từ điển hoặc liên kết nhiều bản ghi | Dùng pseudonym có kiểm soát, giới hạn quyền và mục đích |
| Che một ô bằng lớp phủ trong tài liệu có thể chỉnh sửa | Dữ liệu gốc có thể nằm dưới lớp phủ hoặc trong metadata | Cắt/làm sạch từ nguồn và kiểm tra bản xuất phẳng |
| Có hệ thống logging an toàn nhưng bật debug tạm thời và quên tắt | Log có thể bắt đầu ghi lại raw header/body trong thời gian dài | Giới hạn quyền, phạm vi, thời hạn; tắt và rà soát sau khi chẩn đoán |

**Đặc biệt lưu ý:** `401`/`403` là lỗi xác thực/phân quyền thường khiến người phát triển muốn in token để so sánh; trong hầu hết trường hợp chỉ cần biết loại token, thời điểm cấp/hết hạn (đã làm tròn hoặc không nhận diện được người dùng), tên claim/schema phù hợp và lý do kiểm tra thất bại từ phía hệ thống xác thực. Không sao chép bearer token thật vào ticket để người khác thử.

## 9. Nếu lỡ chia sẻ bằng chứng chưa che thì làm gì?

Một giá trị đã xuất hiện trong nhóm chat, issue, tài liệu hoặc hệ thống log có thể đã được sao lưu, lập chỉ mục hoặc sao chép. **Xóa một tin nhắn hiển thị không đảm bảo bản sao và quyền truy cập đã biến mất.**

Các bước thực tế, theo mức độ phù hợp với sự cố:

1. **Ngừng chia sẻ thêm** và xác định loại thông tin bị lộ, nơi đã gửi, ai có thể xem và khoảng thời gian có thể truy cập.
2. Nếu lộ access token, API key, cookie phiên hoặc mật khẩu, **thu hồi hoặc xoay vòng** thông tin xác thực theo cơ chế của hệ thống; kết thúc phiên bị ảnh hưởng nếu cần. Không dựa vào việc token “có vẻ sắp hết hạn”.
3. Thông báo cho người vận hành bảo mật/phụ trách dữ liệu theo quy trình nội bộ; xem xét log truy cập và dấu hiệu sử dụng bất thường trong phạm vi được phép.
4. Hạn chế hoặc gỡ bằng chứng ở các nơi có thể, bao gồm bản đính kèm, bản sao log, liên kết công khai và hệ thống có cơ chế retention riêng.
5. Thay bằng **bản đã làm sạch**, ghi nhận nguyên nhân bị lộ để bổ sung quy tắc thu thập, redaction và kiểm tra trước chia sẻ.

Với thông tin cá nhân, việc xử lý cần tuân thủ yêu cầu bảo mật và quy trình ứng phó sự cố của tổ chức. Không nên tự đặt thời hạn giữ log hoặc tự kết luận không phải sự cố chỉ vì dữ liệu ở môi trường thử nghiệm: môi trường thử nghiệm đôi khi vẫn chứa tài khoản hoặc dữ liệu thật.

## 10. Bài thực hành: tìm tín hiệu đủ để chẩn đoán

### Tình huống A: HTTP 401 sau khi triển khai frontend

Có các dữ kiện: endpoint, method, request ID, status `401`, `Authorization: Bearer ...`, cookie phiên và response body giải thích lỗi.

**Nên chia sẻ:** method, route template, status, thời gian, request ID có kiểm soát, `authorization_present=true`, mã lỗi server đã rà soát. **Không chia sẻ:** Bearer token, cookie và body có thể lặp lại dữ liệu người dùng. Nếu nghi ngờ token thiếu scope, báo tên scope/loại kiểm tra thiếu khi không chứa dữ liệu riêng; không gửi token thật.

### Tình huống B: Redirect 302 khiến callback thất bại

Header `Location` có dạng `/callback?code=...&state=...`. Việc giữ nguyên `Location` có an toàn không?

**Đáp án:** Không. Mã ủy quyền và `state` có thể là giá trị nhạy cảm hoặc phục vụ bảo mật quy trình đăng nhập. Giữ status `302`, đích callback ở dạng đã xử lý, **tên** tham số cần phân tích và trạng thái “có mặt/không có mặt”, nhưng loại giá trị thật. Nếu cần kiểm tra tính khớp, thực hiện ở môi trường kiểm soát bằng phép so sánh phía server, không công khai chuỗi.

### Tình huống C: API báo 415 Unsupported Media Type

Client gửi `Content-Type: text/plain`, server mong đợi `application/json`. Có cần chia sẻ body chứa thông tin khách hàng không?

**Đáp án:** Thường không. `Content-Type`, status `415`, method và schema/fixture giả có thể đủ để tìm lỗi content negotiation. Chỉ thu payload thật nếu thực sự không có cách tái hiện bằng dữ liệu giả và đã được cấp phép xử lý an toàn.

### Tình huống D: Cần so sánh hai yêu cầu có cùng người dùng hay không

Có nên đưa email hoặc `SHA-256(email)` lên dashboard chung?

**Đáp án:** Không nên mặc định làm vậy. Trước hết xét có thể dùng session correlation ID được kiểm soát, request ID hoặc mã giả ngắn hạn hay không. Nếu bắt buộc liên kết người dùng, thiết kế pseudonym có khóa được quản lý, giới hạn quyền và retention. Hash email thông thường có thể bị dò và liên kết.

### Tình huống E: Sau khi chụp ảnh Network và che cookie, bản HAR có an toàn?

**Đáp án:** Không thể suy ra. HAR là file dữ liệu độc lập có thể chứa cookie, request/response headers, query và body, kể cả dữ liệu không hiển thị trên ảnh. Cần làm sạch **bản HAR thực tế**, rồi mở lại bản xuất để kiểm tra; tốt hơn là chỉ trích xuất metadata cần dùng.

## 11. Danh sách kiểm tra trước khi đưa bằng chứng ra khỏi phạm vi làm việc

- [ ] Tôi biết câu hỏi HTTP cần giải đáp và đã chọn ít dữ liệu nhất để trả lời.
- [ ] URL, path, query và mọi `Location`/`Referer` đã được kiểm tra, che giá trị bí mật hoặc định danh.
- [ ] `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, API key và header tùy biến đã được loại giá trị.
- [ ] Request **và** response body, kể cả lỗi `4xx`/`5xx`, đã được rà soát; file đính kèm được xử lý riêng.
- [ ] IP, tên người dùng, email, số điện thoại, địa chỉ, ID và dữ liệu có thể liên kết đã được xử lý đúng phạm vi chia sẻ.
- [ ] Bằng chứng vẫn giữ method, status, header ngữ nghĩa, thông tin redirect/cache, phiên bản giao thức và phân loại lỗi cần thiết.
- [ ] Nếu đã thay body, các header về kích thước, mã hóa và tính toàn vẹn đã được cập nhật, bỏ hoặc chú thích.
- [ ] Tôi đã **mở lại bản xuất cuối cùng** (HAR, ảnh, log, cURL, tài liệu), không chỉ xem bản nháp.
- [ ] Quyền truy cập, thời gian lưu và kênh chia sẻ phù hợp; bản thô nếu có được giữ riêng trong môi trường được bảo vệ.

**Ghi nhớ:** Bằng chứng HTTP tốt nhất không phải bản dump dài nhất. Nó là bản ghi **đủ để xác định bước lỗi trong hành trình request-response** — URL/route, method, status, header ngữ nghĩa, body/schema khi cần, redirect, cache, giao thức và kết nối — trong khi **không làm lộ token, cookie hoặc dữ liệu cá nhân**.
