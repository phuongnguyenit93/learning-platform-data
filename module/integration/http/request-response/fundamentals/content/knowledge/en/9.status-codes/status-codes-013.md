# 500, 501, 502, 503 và 504: lỗi máy chủ, trung gian và dịch vụ phụ thuộc

Trong hành trình HTTP request–response, một request có thể được client tạo đúng, đi tới đúng URL, sử dụng đúng method và có body hợp lệ, nhưng server vẫn **không hoàn tất yêu cầu**. Các tình huống này thường được mô tả bằng nhóm **`5xx Server Error`**. Năm mã quan trọng cần phân biệt là **`500 Internal Server Error`**, **`501 Not Implemented`**, **`502 Bad Gateway`**, **`503 Service Unavailable`** và **`504 Gateway Timeout`**.

Tất cả đều thuộc nhóm `5xx`, nhưng chúng **không nói cùng một điều**. `500` là lỗi xử lý phía server chưa có mô tả chuyên biệt hơn. `501` cho biết server không hỗ trợ chức năng cần thiết. `502` và `504` thường liên quan đến một **gateway/proxy giao tiếp với upstream**: một bên nhận phản hồi không hợp lệ, bên kia không nhận phản hồi kịp thời. `503` diễn đạt dịch vụ **tạm thời chưa thể đáp ứng**, thường vì quá tải hoặc bảo trì.

Đây là bài trong chương **Mã trạng thái**, thuộc mô-đun **HTTP request–response fundamentals**. Để hiểu đúng, cần đọc toàn bộ hành trình từ **URL, HTTP method, status code, headers, body, phiên bản giao thức, kết nối** tới các tầng trung gian và dịch vụ phụ thuộc. Đặc biệt, phải phân biệt **HTTP response có status `5xx`** với **lỗi DNS, TLS, TCP hoặc timeout mà client không hề nhận được response**.

> **Ghi nhớ:** `500`: *server gặp lỗi nội bộ*. `501`: *server không hỗ trợ chức năng cần thiết*. `502`: *gateway nhận phản hồi upstream không hợp lệ*. `503`: *dịch vụ chưa sẵn sàng, thường tạm thời*. `504`: *gateway không nhận phản hồi upstream kịp hạn*.

## 1. Bảng so sánh năm mã `5xx`

| Mã | Tên chuẩn | Cốt lõi ngữ nghĩa | Thành phần thường phát | Client nên làm trước |
|---|---|---|---|---|
| **`500`** | Internal Server Error | Server gặp điều kiện bất ngờ, không thể hoàn thành request | Ứng dụng hoặc thành phần xử lý server | Ghi nhận lỗi; chỉ retry có kiểm soát khi hợp lý |
| **`501`** | Not Implemented | Server không hỗ trợ chức năng cần thiết để đáp ứng request | Origin server, đôi khi intermediary | Kiểm tra method/khả năng hỗ trợ; không retry y nguyên vô hạn |
| **`502`** | Bad Gateway | Gateway/proxy nhận **response không hợp lệ** từ upstream khi cố hoàn thành request | Gateway, reverse proxy, load balancer | Kiểm tra upstream, kết nối và retry an toàn |
| **`503`** | Service Unavailable | Server **chưa sẵn sàng xử lý**, thường do quá tải/bảo trì tạm thời | Origin hoặc gateway | Xem `Retry-After`, giảm tải, chờ có giới hạn |
| **`504`** | Gateway Timeout | Gateway/proxy **không nhận kịp response** từ upstream cần dùng | Gateway, reverse proxy, load balancer | Kiểm tra timeout theo hop; không giả định nghiệp vụ đã hủy |

Các mã chỉ cho biết **nguyên nhân được thành phần phát status công bố**. Chúng không chứng minh request đã tới database, có side effect hay chưa; không khẳng định retry sẽ thành công; và cũng không cho biết chính xác microservice nào hỏng nếu chưa có log/trace.

### Một request có thể đi qua bao nhiêu tầng?

```text
Browser / mobile / Java client
          |
          v
      CDN / WAF
          |
          v
  API Gateway / Reverse Proxy
          |
          v
       API server
          |
     +----+----+
     |         |
     v         v
  Database   Payment / Search / External API
```

Một response `5xx` có thể được tạo ở **bất kỳ tầng HTTP phù hợp nào** trong chuỗi. Nếu gateway nhận được `500` hợp lệ từ API server, nó có thể **chuyển tiếp chính mã `500`** cho client. Ngược lại, nếu gateway không nhận được response hợp lệ từ API, nó có thể tự tạo `502` hoặc `504`. Vì vậy phải hỏi: **“Thành phần nào đã tạo status code này?”**

## 2. Nhận diện một HTTP response thật

Ví dụ client yêu cầu danh sách báo cáo:

```http
GET /api/reports HTTP/1.1
Host: api.example.test
Accept: application/json

```

Server có thể đáp ứng:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/internal-error",
  "title": "Internal server error",
  "status": 500,
  "detail": "Không thể xử lý yêu cầu ở thời điểm hiện tại."
}
```

`HTTP/1.1 500 Internal Server Error` là **status line** của HTTP/1.1. Trong ví dụ minh họa này, response dùng `Connection: close`, nên body được giới hạn bởi việc đóng kết nối; các server thực tế thường dùng `Content-Length` hoặc framing hợp lệ khác. `Content-Type: application/problem+json` mô tả định dạng body, còn `Cache-Control: no-store` là chính sách không lưu response.

Trong **HTTP/2** và **HTTP/3**, không có status line văn bản `HTTP/1.1 500 ...` trên đường truyền. Mã được truyền qua pseudo-header **`:status`**:

```text
:status: 500
content-type: application/problem+json
cache-control: no-store
```

Các ví dụ HTTP/2/3 chỉ minh họa giá trị trường header; framing thực tế dùng frames/streams. **Không sao chép `Connection: close` của HTTP/1.1 sang HTTP/2/3** vì connection-specific headers bị cấm trong các phiên bản ấy.

### Lỗi không có HTTP status

Nếu kết nối TLS thất bại trước khi gửi request, hoặc client bị timeout trước khi đọc response headers, công cụ có thể báo một **network exception**. Trường hợp đó **không tự động là `500`, `502` hay `504`**. Chỉ ghi nhận status khi một thành phần thực sự tạo response HTTP và client/thiết bị quan sát được nó.

## 3. `500 Internal Server Error`: điều kiện bất ngờ trong xử lý

Theo RFC 9110, `500` chỉ ra server gặp **một điều kiện không mong đợi khiến nó không thể hoàn tất request**. Đây là lựa chọn tổng quát khi server biết request đã được nhận nhưng không có mã `5xx` chuyên biệt hơn mô tả đúng tình huống.

Ví dụ nguyên nhân thường gặp trong ứng dụng:

- Exception không được xử lý trong controller, middleware hoặc business logic.
- Bug khiến chương trình gặp trạng thái không hợp lệ.
- Lỗi nội bộ khi chuẩn bị response hoặc serialize dữ liệu.
- Lỗi tích hợp dịch vụ phụ thuộc được ứng dụng phân loại là lỗi nội bộ tổng quát.
- Cấu hình runtime thiếu hoặc không nhất quán khiến chức năng đang có không chạy được.

Danh sách trên là **ví dụ triển khai**, không phải nội dung `500` bảo đảm. **`500` không khẳng định server bị “crash”**, không khẳng định database bị lỗi và cũng không tự xác định một stack trace cụ thể.

### Ví dụ: xử lý báo cáo phát sinh exception

```http
POST /api/reports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/problem+json

{"from":"2026-11-01","to":"2026-11-28"}
```

Ứng dụng gặp lỗi không mong đợi và trả:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/internal-error",
  "title": "Internal server error",
  "status": 500,
  "detail": "Yêu cầu hiện chưa thể được hoàn tất.",
  "requestId": "req-7b2c"
}
```

`requestId` là **trường mở rộng do API lựa chọn**, không bắt buộc theo HTTP hay RFC 9457. Nó cho phép hỗ trợ và vận hành đối chiếu log nội bộ mà **không lộ stack trace, SQL, đường dẫn tệp, credential hoặc thông tin nhạy cảm** cho client.

### Khi nào không nên dùng `500`?

| Request/thành phần có vấn đề | Mã mô tả rõ hơn |
|---|---|
| JSON request sai cú pháp | `400 Bad Request` có thể phù hợp |
| Client không có credential hợp lệ | `401 Unauthorized` với `WWW-Authenticate` |
| Client không có quyền thực hiện | `403 Forbidden` |
| Tài nguyên không được tìm thấy | `404 Not Found` |
| Body request quá lớn | `413 Content Too Large` |
| Media type request không hỗ trợ | `415 Unsupported Media Type` |
| Server cố ý tạm từ chối vì bảo trì/quá tải | `503 Service Unavailable` |
| Gateway không nhận phản hồi kịp từ upstream | `504 Gateway Timeout` |

Không dùng `500` làm “thùng chứa” cho mọi lỗi chỉ vì ứng dụng chưa viết nhánh phân loại. Trong thiết kế API, status chuẩn giúp client quyết định có sửa request, đăng nhập lại, chờ, hay báo sự cố.

### `500` có thể đã xảy ra sau một tác dụng phụ

Giả sử handler tạo đơn hàng:

```text
POST /orders
  1. Ghi đơn hàng vào database thành công
  2. Gửi email xác nhận
  3. Tạo JSON response
  4. Bước 3 ném exception -> trả 500
```

**Client nhận `500` không thể kết luận đơn hàng chưa được tạo.** Đặc biệt với `POST`, việc gửi lại ngay có thể tạo bản ghi trùng. Hợp đồng API nên cung cấp **idempotency key**, mã giao dịch hoặc endpoint tra cứu kết quả khi cần.

## 4. `501 Not Implemented`: chức năng cần thiết chưa được hỗ trợ

`501` nghĩa là server **không hỗ trợ chức năng cần thiết để đáp ứng request**. RFC 9110 nêu trường hợp quan trọng: server **không nhận diện HTTP method** trong request và không thể hỗ trợ nó cho bất kỳ tài nguyên nào.

### Ví dụ: HTTP method không được server hỗ trợ

```http
CUSTOMSYNC /api/documents/42 HTTP/1.1
Host: api.example.test

```

Nếu server không nhận diện `CUSTOMSYNC` như một method được hỗ trợ, nó có thể trả:

```http
HTTP/1.1 501 Not Implemented
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{"title":"Method not implemented","status":501}
```

`CUSTOMSYNC` chỉ là method giả định dùng để minh họa, **không phải HTTP method chuẩn**. Trong thực tế, server có thể từ chối request theo cơ chế khác nếu cú pháp method hoặc framing không hợp lệ; bài toán `501` ở đây giả định method được gửi đúng cú pháp token nhưng server không hỗ trợ chức năng.

### `501` khác `405 Method Not Allowed`

Đây là điểm rất dễ nhầm:

| Trường hợp | Mã thường phù hợp | Vì sao? |
|---|---|---|
| Server biết `PATCH`, nhưng tài nguyên `/api/reports/42` chỉ cho `GET` | **`405 Method Not Allowed`** | Method đã biết nhưng **không được tài nguyên đích hỗ trợ** |
| Server không biết/không hỗ trợ chức năng của method `CUSTOMSYNC` ở mức triển khai | **`501 Not Implemented`** | Server thiếu **khả năng cần thiết** |
| Server nhận `GET` bình thường nhưng handler `GET` có bug | **`500 Internal Server Error`** | Chức năng có tồn tại nhưng xử lý lỗi ngoài dự kiến |
| Server hỗ trợ method nhưng tạm không thể phục vụ do bảo trì | **`503 Service Unavailable`** | Tình trạng không sẵn sàng thường mang tính tạm thời |

Với `405`, origin server **phải** gửi header **`Allow`** liệt kê các methods hiện được tài nguyên đích hỗ trợ:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Length: 0

```

`501` **không có quy tắc bắt buộc `Allow` tương tự `405`**. Không thay `501` bằng `405` chỉ vì cả hai có chữ “method”.

### `501` có đồng nghĩa “tính năng nghiệp vụ chưa lập trình xong”?

Không tự động. Một API chưa xây dựng chức năng “xuất Excel” có thể chọn `404` nếu route chưa tồn tại, `405` nếu method không hỗ trợ trên tài nguyên, hoặc một response nghiệp vụ theo hợp đồng. `501` có ngữ nghĩa **server không hỗ trợ chức năng cần thiết để đáp ứng request**, đặc biệt trong khả năng xử lý HTTP; dùng nó chỉ để thay cho một `TODO` trong code mà không xét ngữ nghĩa có thể gây hiểu nhầm.

### Khía cạnh cache của `501`

Trong các `5xx` đang học, **`501 Not Implemented` là mã có thể được cache theo heuristic freshness** nếu các điều kiện HTTP caching cho phép. Điều này phản ánh việc một khả năng chưa được triển khai có thể không thay đổi ngay lập tức, nhưng **không có nghĩa mọi `501` đều chắc chắn được lưu**. Nếu tính năng sắp ra mắt hoặc method hỗ trợ sẽ thay đổi, cần công bố `Cache-Control` phù hợp để tránh cache giữ status lỗi quá lâu.

## 5. `502 Bad Gateway`: gateway nhận response upstream không hợp lệ

`502` mô tả một server **đang đóng vai trò gateway hoặc proxy** và trong lúc cố thực hiện request đã **nhận response không hợp lệ từ server inbound/upstream** mà nó truy cập.

Trong kiến trúc:

```text
Client --> Reverse Proxy --> Application Server
               |
               +-- Nhận response upstream không hợp lệ
               |
               +--> Tạo HTTP 502 cho client
```

Chính **reverse proxy/gateway** là bên phát `502` cho client; điều đó không nhất thiết chứng minh ứng dụng upstream từng gửi một status `502`.

### Ví dụ: response từ upstream bị hỏng

Client:

```http
GET /api/catalog HTTP/1.1
Host: api.example.test

```

Gateway chuyển request đến `catalog-service`. Upstream trả response với framing/headers sai, hoặc đóng kết nối trong lúc gateway đang cố lấy một HTTP response hợp lệ. Gateway có thể trả:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/bad-gateway",
  "title": "Bad Gateway",
  "status": 502,
  "detail": "Không thể nhận phản hồi hợp lệ từ dịch vụ phụ thuộc."
}
```

Các nguyên nhân triển khai có thể gồm: upstream reset kết nối, sai giao thức giữa proxy và backend, HTTP response malformed, upstream process chết trước khi có response hợp lệ, hoặc sự cố TLS tới upstream. **Không phải mọi lỗi kết nối đều bị mọi gateway ánh xạ thành `502`**; việc ánh xạ cụ thể phụ thuộc proxy, trạng thái handshake và chính sách lỗi.

### Nếu upstream trả `500` hợp lệ thì có phải `502`?

**Không tự động.** Ví dụ upstream gửi response HTTP hoàn chỉnh:

```http
HTTP/1.1 500 Internal Server Error
Content-Length: 0

```

Gateway **đã nhận một response HTTP hợp lệ**, dù status là lỗi. Nó có thể chuyển tiếp `500` cho client, thay vì đổi thành `502`. Một số proxy có chính sách tùy biến để chặn/thay error response, nhưng hành vi đó là **cấu hình triển khai**, không phải ngữ nghĩa bắt buộc của `502`.

### `502` không nói upstream đã nhận đủ request chưa

Gateway có thể đã gửi đủ request cho upstream, hoặc bị lỗi kết nối trước khi gửi xong. `502` không cung cấp bằng chứng chắc chắn về việc upstream đã thực hiện nghiệp vụ gì. Với `POST` tạo thanh toán hoặc đơn hàng, client cần cơ chế xác minh kết quả trước khi thử lại.

## 6. `503 Service Unavailable`: dịch vụ tạm thời chưa sẵn sàng

`503` chỉ ra server hiện **không thể xử lý request vì quá tải tạm thời hoặc bảo trì theo kế hoạch**, và tình trạng này có khả năng sẽ được giải quyết sau một khoảng thời gian. Ví dụ:

- Hệ thống đang triển khai hoặc bảo trì và tạm tắt khả năng xử lý.
- Hàng đợi tác vụ hoặc connection pool đã đầy.
- Dịch vụ đang chịu quá tải, cần *load shedding* thay vì nhận thêm công việc.
- Một dịch vụ phụ thuộc quan trọng ngừng hoạt động khiến API quyết định chưa thể phục vụ.
- Gateway không có backend khỏe mạnh để định tuyến theo chính sách vận hành.

`503` không nói **chính xác nguyên nhân gốc** và cũng không bảo đảm hệ thống sẽ hồi phục theo một deadline nhất định.

### Ví dụ: bảo trì có `Retry-After`

```http
GET /api/reports HTTP/1.1
Host: api.example.test
Accept: application/json

```

Server:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/maintenance",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "Dịch vụ đang bảo trì, hãy thử lại sau."
}
```

`Retry-After: 120` là gợi ý client **chờ 120 giây** trước khi thử lại. Header này **không bắt buộc** trong mọi response `503`, và không cam kết sẽ thành công sau đúng thời gian đó.

### Hai dạng `Retry-After`

**Dạng số giây không âm:**

```http
Retry-After: 60
```

**Dạng ngày giờ HTTP-date:**

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Retry-After: Sun, 29 Nov 2026 09:05:00 GMT
```

Ví dụ thứ hai hướng dẫn chờ đến **09:05 GMT**, khoảng 5 phút từ giá trị `Date` minh họa. Client nên xét lệch đồng hồ, độ trễ truyền và chính sách giới hạn thời gian chờ; không giả định server đồng bộ thời gian hoàn hảo với thiết bị.

### `503` khác `429 Too Many Requests`

| Tình huống | Mã thường rõ nghĩa hơn | Lý do |
|---|---|---|
| Một token vượt quota 100 request/phút | **`429 Too Many Requests`** | Vượt giới hạn request áp dụng cho đối tượng |
| Server quá tải chung và từ chối thêm request | **`503 Service Unavailable`** | Dịch vụ chưa đủ khả năng phục vụ |
| Bảo trì toàn hệ thống trong 10 phút | **`503 Service Unavailable`** | Không sẵn sàng vì maintenance |
| Client gửi body upload quá lớn | **`413 Content Too Large`** | Giới hạn kích thước request, không phải bảo trì |

`429` và `503` **đều có thể kèm `Retry-After`**, nhưng khác nhau về điều kiện kích hoạt. Nếu hệ thống trả `503` do quá tải, tăng số luồng retry đồng thời thường khiến tình hình xấu hơn.

### `503` có phải lỗi “dịch vụ đã chết”?

Không nhất thiết. Server có thể **chủ động** trả `503` khi còn đang hoạt động bình thường nhưng muốn giảm tải hoặc chuyển lưu lượng. Một gateway khỏe mạnh cũng có thể trả `503` khi không có upstream đủ điều kiện nhận request. Việc thấy `503` không chứng minh bản thân tiến trình phát status đã bị crash.

## 7. `504 Gateway Timeout`: gateway không nhận kịp response upstream

`504 Gateway Timeout` xảy ra khi một server **đang làm gateway/proxy**, trong quá trình cố thực hiện request, **không nhận được response kịp thời** từ upstream cần dùng.

### Ví dụ: API gateway chờ quá hạn

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant A as Report Service
    C->>G: GET /api/reports/large
    G->>A: GET /reports/large
    Note over A: Xử lý truy vấn hoặc chờ dịch vụ phụ thuộc
    Note over G: Hết hạn chờ upstream response
    G-->>C: 504 Gateway Timeout
    Note over A: Công việc upstream có thể vẫn đang diễn ra
```

Giả sử gateway cấu hình chờ upstream tối đa 10 giây nhưng report service không gửi response kịp. Gateway có thể trả:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/gateway-timeout",
  "title": "Gateway Timeout",
  "status": 504,
  "detail": "Dịch vụ phụ thuộc không phản hồi kịp thời."
}
```

**Mốc 10 giây chỉ là giả định của ví dụ**. Chuẩn HTTP không quy định một timeout cố định cho `504`. Gateway có thể đặt những deadline khác nhau theo route, kết nối, header, body hoặc upstream.

### `504` không đồng nghĩa upstream “chưa làm gì”

Với request tạo giao dịch:

```text
Client              Gateway                Order Service
  | POST /orders        |                          |
  |-------------------->| POST /orders             |
  |                     |------------------------->|
  |                     |                          | Ghi đơn thành công
  |                     |                          | Chưa kịp gửi response
  |<----- 504 ----------| hết thời gian chờ        |
```

Client nhận `504` có thể đang ở trạng thái **không biết tác vụ đã thực hiện chưa**. Nếu gửi lại `POST` vô điều kiện, có nguy cơ tạo **hai đơn**. Cần idempotency key, endpoint tra cứu, request ID hoặc cơ chế đối chiếu giao dịch theo hợp đồng API.

### `504` khác `408 Request Timeout`

- **`408 Request Timeout`:** Server **không nhận được request hoàn chỉnh** trong thời gian nó sẵn sàng chờ.
- **`504 Gateway Timeout`:** Gateway/proxy **không nhận được response upstream kịp thời** để hoàn thành request.

Nói ngắn: `408` thường liên quan **client → server**, còn `504` liên quan **gateway → upstream** trong luồng xử lý. Đừng chọn `408` chỉ vì người dùng phàn nàn “API trả kết quả chậm”.

## 8. `502` hay `504`: lỗi phản hồi và lỗi chờ phản hồi

Đây là cặp mã dễ nhầm nhất trong hệ thống microservices.

| Gateway quan sát điều gì? | Mã thường cân nhắc | Ví dụ |
|---|---|---|
| Nhận response upstream **không hợp lệ** | **`502 Bad Gateway`** | Upstream trả status line/header malformed |
| Upstream đóng/reset kết nối trước khi có response hợp lệ | **`502`** có thể được dùng | Kết nối upstream kết thúc bất thường |
| Chờ upstream nhưng **hết timeout trước khi nhận response cần thiết** | **`504 Gateway Timeout`** | Upstream xử lý quá lâu |
| Upstream trả `500` **hợp lệ** | Thường chuyển tiếp **`500`** | Lỗi trong application handler |
| Gateway không có instance khỏe mạnh để nhận request, chủ động giảm tải | **`503`** có thể phù hợp | Không có backend available |
| Proxy không hỗ trợ chức năng/method cần thiết | **`501`** có thể phù hợp | Không triển khai khả năng cần thiết |

**Không có một bảng ánh xạ bắt buộc cho mọi sản phẩm reverse proxy.** Một hệ thống có thể trả `502` khi lỗi kết nối upstream, hoặc trả `503` khi không có backend hoạt động, tùy cấu hình và chính sách. Hãy đọc **log ở tầng phát response** thay vì suy nguyên nhân gốc chỉ từ status code.

### Thứ tự kiểm tra khi thấy `502` hoặc `504`

1. Xác định **gateway/proxy nào** tạo status.
2. Xác định upstream nào đã được chọn và có thể thiết lập kết nối không.
3. Kiểm tra **DNS nội bộ, TLS tới upstream, HTTP protocol/framing**.
4. Kiểm tra thời gian **connect**, **send request**, **wait first byte**, **read response**.
5. Đối chiếu logs/traces của upstream: request đã đến và đã xử lý tới đâu?
6. Kiểm tra retry phía gateway có khiến request tác dụng phụ bị gửi nhiều lần không.

Nếu upstream hoàn tất sau khi gateway đã trả `504`, ứng dụng cần cơ chế xác định outcome và dừng các lần thử lại không cần thiết, thay vì tăng timeout ở mọi tầng một cách mù quáng.

## 9. Một chuỗi request, nhiều status có thể xuất hiện

Giả sử client gọi `GET /api/checkout/summary`, gateway chuyển đến checkout service, checkout service lại gọi pricing service.

```mermaid
flowchart LR
    C[HTTP Client] --> G[API Gateway]
    G --> A[Checkout Service]
    A --> P[Pricing Service]
    P --> D[Pricing Database]
```

Các kết quả có thể xảy ra:

| Đường đi cụ thể | Status client có thể thấy | Giải thích |
|---|---|---|
| Checkout service xử lý exception không mong đợi, trả response `500` hợp lệ | **`500`** | Gateway có thể chuyển tiếp status |
| Gateway nhận response malformed từ checkout service | **`502`** | Gateway không có response upstream hợp lệ |
| Gateway không nhận response từ checkout service đúng hạn | **`504`** | Timeout ở hop gateway → checkout |
| Checkout service còn hoạt động nhưng tạm từ chối vì quá tải | **`503`** | Tự công bố dịch vụ chưa sẵn sàng |
| Checkout service không hỗ trợ một chức năng HTTP cần thiết | **`501`** nếu phù hợp | Thiếu khả năng cần thiết |

**Pricing database chậm** không tự động tạo `504` cho client. Checkout service có thể tự chuyển lỗi thành `500` hoặc `503`, hoặc gateway chờ quá hạn và phát `504`. **Status nhìn thấy ở ngoài phụ thuộc tầng nào quyết định response và chính sách xử lý lỗi.**

### Trace cần ghi những thông tin gì?

```text
requestId=req-7b2c
client_method=GET
client_path=/api/checkout/summary
gateway_status=504
upstream_service=checkout
upstream_connect_ms=8
upstream_wait_ms=10000
upstream_status=unknown
```

Đây là **schema log minh họa**, không phải header/format chuẩn. Trường `upstream_status=unknown` nói gateway **không nhận được status hợp lệ**, không khẳng định checkout service không thực hiện công việc. Trong hệ thống thật, nên dùng correlation ID và distributed tracing; chỉ log thông tin cần thiết, tránh token, cookie, payload nhạy cảm.

## 10. Response lỗi: body, `Retry-After` và bảo mật

`5xx` có thể có response body HTML, JSON, Problem Details, text hoặc không có body. **Không có quy tắc rằng mọi `5xx` phải trả JSON**.

### Dùng Problem Details một cách nhất quán

RFC 9457 định nghĩa media type **`application/problem+json`**:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 60
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/temporary-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "Hệ thống tạm thời không thể xử lý yêu cầu.",
  "requestId": "req-7b2c"
}
```

Các fields `type`, `title`, `status`, `detail` thuộc định dạng Problem Details. `requestId` là **extension tùy API**, có ích để đối chiếu log; không phải field bắt buộc của RFC 9457.

### Không đưa chi tiết lỗi nội bộ ra ngoài

Không trả về các thông tin như:

- Stack trace, tên lớp Java nội bộ hoặc đường dẫn source code/server.
- SQL query thô, thông tin kết nối database hoặc host/IP nội bộ.
- API key, access token, refresh token, cookies hoặc chuỗi bí mật.
- Nội dung giao dịch của user khác hoặc dữ liệu có thể dùng để dò hệ thống.

Client chỉ cần **thông điệp ngắn, loại lỗi, khả năng retry, request ID và hướng dẫn hợp lệ**. Chi tiết điều tra nên nằm trong logging/tracing có kiểm soát truy cập.

### Header `Retry-After` có ở mã nào?

`Retry-After` được mô tả trong HTTP Semantics, đặc biệt thường thấy ở **`503 Service Unavailable`**; cũng có thể dùng với **`429 Too Many Requests`** và một số response khác theo chính sách/giao thức.

**`500`, `501`, `502` hoặc `504` không mặc định có `Retry-After`.** Nếu một triển khai bổ sung header này, client cần hiểu theo hợp đồng và kiểm tra hợp lệ thay vì cho rằng cứ lỗi `5xx` là nên chờ đúng một thời gian cố định.

### `HEAD` vẫn không có body

Nếu client gửi `HEAD`, response **không có body**, kể cả status là `500` hay `503`:

```http
HEAD /api/health HTTP/1.1
Host: api.example.test

```

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 60
Cache-Control: no-store

```

Client phải dựa vào status và headers, không cố parse JSON từ response `HEAD`.

## 11. Retry `5xx` và vấn đề idempotency

Một retry là **request mới**, không phải sự tiếp tục của response cũ. Retry có thể khắc phục lỗi nhất thời, nhưng làm tăng tải và có thể gây tác dụng phụ không mong muốn.

### Bảng định hướng retry

| Mã | Có nên retry ngay không? | Lý do |
|---|---|---|
| **`500`** | **Không mặc định** | Có thể là bug bền vững; request có thể đã gây tác dụng phụ |
| **`501`** | **Thường không** khi request không đổi | Chức năng chưa được hỗ trợ, chờ vài giây thường không giải quyết |
| **`502`** | **Có thể** retry có giới hạn | Có thể là lỗi upstream tạm thời; vẫn phải xét idempotency |
| **`503`** | **Có thể**, ưu tiên `Retry-After` nếu có | Dịch vụ tạm chưa sẵn sàng; cần giảm tải |
| **`504`** | **Có thể** với request an toàn | Gateway timeout; upstream có thể đã thực hiện nghiệp vụ |

HTTP định nghĩa:

- **Safe methods** như `GET`, `HEAD`: nhằm truy xuất thông tin, không yêu cầu thay đổi trạng thái theo ý định client.
- **Idempotent methods** như `GET`, `HEAD`, `PUT`, `DELETE`: nhiều request giống nhau có **hiệu ứng dự định** tương đương một lần.
- **`POST` không mặc định idempotent**; `PATCH` cũng không mặc định idempotent.

Idempotent **không có nghĩa** response giống nhau giữa các lần retry, cũng không có nghĩa có thể retry vô hạn bất chấp quá tải.

### Tại sao `504` sau `POST` đặc biệt nguy hiểm?

```text
POST /orders -> Order Service ghi thành công -> chưa kịp trả response
                |
                +--> Gateway hết hạn chờ -> trả 504

Client gửi lại POST /orders:
                |
                +--> Có thể tạo thêm đơn thứ hai nếu API không chống trùng
```

Nếu hệ thống hỗ trợ một **idempotency key** ở tầng API, client có thể gửi cùng key cho cùng thao tác để server nhận diện request lặp. Ví dụ:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-submit-7b2c

{"productId":42,"quantity":1}
```

`Idempotency-Key` ở đây là **hợp đồng API minh họa**: server phải định nghĩa phạm vi, thời hạn lưu, dữ liệu gắn với key và cách phát lại kết quả. Chỉ thêm header trên client **không tự đảm bảo idempotency** nếu backend không triển khai đúng.

### Chính sách retry an toàn hơn

1. **Giới hạn số lần** và tổng deadline.
2. **Dùng exponential backoff và jitter** để tránh hàng loạt client cùng gửi lại.
3. **Tôn trọng `Retry-After` hợp lệ**, không thử sớm hơn chỉ vì jitter nhỏ.
4. **Chỉ tự retry method phù hợp**; với request ghi, phải có cơ chế chống trùng hoặc xác minh outcome.
5. **Không retry `501` như lỗi kết nối nhất thời** nếu server thiếu chức năng.
6. **Phối hợp retry giữa các tầng**: client, gateway và service không nên đều retry nhiều lần làm số request nhân lên.
7. **Dừng khi quá tải tiếp diễn**; cân nhắc circuit breaker, queue, giảm concurrency và graceful degradation.

### Backoff minh họa

```text
Lần thử lại 1: khoảng 1 giây
Lần thử lại 2: khoảng 2 giây
Lần thử lại 3: khoảng 4 giây
Lần thử lại 4: khoảng 8 giây
Giới hạn mỗi lần ví dụ 30 giây, có jitter và dừng sau deadline.
```

Đây **không phải công thức bắt buộc của RFC**. Tham số phụ thuộc độ trễ yêu cầu, chi phí server, SLA và hướng dẫn chính thức của API.

## 12. Cache và `5xx`: đừng mặc định có hoặc không có

Trong HTTP Caching, **không phải tất cả các response `5xx` đều có cùng hành vi lưu**.

| Mã | Có được cache theo heuristic freshness mặc định? | Ghi chú |
|---|---|---|
| **`500`** | Không nằm trong danh sách heuristic mặc định | Có thể được lưu trong một số trường hợp nếu có freshness rõ ràng và quy tắc cache cho phép |
| **`501`** | **Có thể** cache heuristically | Cần cân nhắc khi vừa triển khai chức năng mới |
| **`502`** | Không nằm trong danh sách heuristic mặc định | Không nên vô tình giữ lỗi gateway dài hạn |
| **`503`** | Không nằm trong danh sách heuristic mặc định | Hữu ích khi có `Retry-After`, nhưng `Retry-After` **không phải** `Cache-Control` |
| **`504`** | Không nằm trong danh sách heuristic mặc định | Không nên coi timeout cũ là tình trạng upstream hiện tại |

**Cacheability vẫn phụ thuộc nhiều điều kiện**, như method, headers, `Authorization`, chính sách shared/private cache, `Cache-Control` và RFC 9111. “Không được cache heuristically theo mặc định” **không có nghĩa mọi cách lưu đều bị cấm tuyệt đối**. Ví dụ response có thông tin freshness tường minh có thể có quy tắc lưu khác nếu không bị hạn chế.

### Vì sao `501` dễ gây bất ngờ?

Giả sử ứng dụng ban đầu không hỗ trợ một method và trả `501`. Sau đó phiên bản mới đã triển khai tính năng, nhưng một cache vẫn giữ response `501` đủ fresh theo chính sách: client có thể tiếp tục thấy lỗi dù server gốc đã hỗ trợ. Khi chuẩn bị mở tính năng hoặc thay đổi route, nên cấu hình freshness và khả năng invalidation phù hợp.

### `Cache-Control: no-store` trong response lỗi

Nhiều API chọn:

```http
Cache-Control: no-store
```

... để yêu cầu cache không lưu các phản hồi lỗi này, đặc biệt nếu có dữ liệu nhạy cảm, request ID nội bộ hoặc trạng thái thay đổi nhanh. `no-cache` **khác `no-store`**: `no-cache` có thể cho phép lưu nhưng yêu cầu xác thực trước khi tái sử dụng. `private` hạn chế shared cache, không giống với lệnh cấm lưu hoàn toàn.

### `stale-if-error` là cơ chế riêng

Một cache có thể được phép dùng **biểu diễn stale** theo các quy tắc áp dụng khi việc xác thực/tải mới gặp lỗi, ví dụ với chỉ thị **`stale-if-error`** nếu được hỗ trợ và hợp lệ. Điều này có thể giúp một trang tĩnh tiếp tục hiển thị nội dung đã lưu trong lúc origin trả `500` hoặc `503`. Tuy nhiên:

- Không phải mọi tài nguyên/cache đều cho phép dùng stale.
- Không dùng dữ liệu đã quá hạn để thực hiện thao tác tài chính hoặc bảo mật nếu hợp đồng không cho phép.
- Một client nhận nội dung stale **không nhất thiết nhìn thấy `5xx`** mà origin vừa trả; cần phân biệt trace giữa cache và origin.

## 13. HTTP/1.1, HTTP/2, HTTP/3 và lỗi truyền tải

Ngữ nghĩa `500`–`504` giống nhau giữa các phiên bản HTTP, nhưng framing và cơ chế kết nối khác.

| Giao thức | Status xuất hiện thế nào? | Lỗi không phải HTTP status |
|---|---|---|
| **HTTP/1.1** | Status line `HTTP/1.1 502 Bad Gateway` | TCP reset, kết nối bị đóng trước status line, TLS lỗi |
| **HTTP/2** | Pseudo-header `:status`, ví dụ `502` | Stream reset, GOAWAY, lỗi framing/connection |
| **HTTP/3** | Pseudo-header `:status`, ví dụ `504` | QUIC stream reset, connection error, TLS/QUIC handshake thất bại |

**Không phải mọi lỗi transport đều chuyển thành HTTP `5xx`**. Một HTTP client chỉ có thể đọc `response.status` nếu nó đã nhận response headers có status hợp lệ trong ngữ cảnh ấy.

### Phân biệt các deadline

```text
Client request deadline: 8 giây
Gateway upstream timeout: 5 giây
Application handler timeout: 3 giây
Database query timeout: 2 giây
```

Đây là **các giá trị minh họa**, không phải khuyến nghị chung. Tùy thứ tự và cách xử lý:

- Database timeout có thể được ứng dụng xử lý thành `500` hoặc `503`.
- Application handler có thể tự phát response lỗi trước khi gateway timeout.
- Gateway hết 5 giây chờ upstream có thể phát `504`.
- Client tự hết 8 giây trước khi thấy response có thể chỉ gặp **client timeout**, không có HTTP status.

Hệ thống nên thiết kế timeout **có ngân sách giữa các tầng**, tránh cấu hình mâu thuẫn hoặc để một gateway đã bỏ request nhưng backend vẫn tiêu tốn tài nguyên vô hạn.

### Có thể phân biệt status cuối với chuỗi redirect không?

Nếu client theo redirect tự động, URL ban đầu có thể trả `301` hoặc `307`, còn URL đích mới trả `503`. Khi đó ứng dụng có thể chỉ thấy **status cuối là `503`**, nên phải xem *redirect chain* để biết lỗi thuộc đích nào. Việc tự theo redirect với `POST` cần đặc biệt kiểm soát method và body.

## 14. Kiểm tra với `curl` và Developer Tools

Các URL miền `example.test` dưới đây **chỉ là ví dụ**, không phải endpoint chạy được. Hãy thay bằng endpoint trong môi trường thử nghiệm được phép truy cập. Đừng cố tạo quá tải hoặc gây lỗi cho dịch vụ không thuộc quyền quản lý.

```bash
# Xem status line, response headers và body.
curl -i https://api.example.test/api/reports

# Xem chi tiết kết nối và HTTP trao đổi.
curl -v https://api.example.test/api/reports

# In status cuối, thời gian kết nối và tổng thời gian.
curl -sS -o /dev/null \
  -w 'HTTP=%{http_code} connect=%{time_connect}s total=%{time_total}s\n' \
  https://api.example.test/api/reports

# Client tự đặt tổng deadline 8 giây; nếu hết hạn,
# đây có thể là lỗi curl mà không có HTTP response.
curl --max-time 8 -i https://api.example.test/api/reports

# Chỉ xem headers bằng HEAD; không tải response body.
curl -I https://api.example.test/api/reports
```

**Điểm quan trọng khi dùng `curl`:** Mặc định `curl` có thể kết thúc với exit code thành công dù server trả HTTP `500` hoặc `503`, miễn là trao đổi HTTP hoàn tất. `curl --fail` có thể làm `curl` báo lỗi với HTTP `4xx`/`5xx`, nhưng đó là **chính sách exit code của công cụ**, không phải server tự đổi status. Khi đánh giá, xem **HTTP status** và **lỗi transport** riêng biệt.

### Hướng dẫn đọc tab Network

| Quan sát | Cần làm rõ |
|---|---|
| **Request URL / Method** | URL cuối cùng sau redirect là gì? Request `GET` hay `POST`? |
| **HTTP status** | `500`, `501`, `502`, `503`, `504` hay không có status? |
| **Response headers** | Có `Retry-After`, `Cache-Control`, `Via`/proxy metadata hoặc request ID không? |
| **Timing** | Chậm ở kết nối, gửi request, đợi byte đầu, hay đọc body? |
| **Response body** | JSON Problem Details, HTML của proxy hay nội dung rỗng? |
| **Initiator / Redirects** | Request nào được gửi đầu tiên và có tự retry/redirect không? |
| **Cache / Service worker** | Có nhận body từ cache thay vì origin không? |
| **CORS** | JavaScript có được phép đọc response và headers không? |

`Via` hoặc các headers do proxy thêm vào có thể hỗ trợ điều tra, nhưng **không phải bằng chứng tuyệt đối về toàn bộ đường đi**: triển khai có thể thêm, biến đổi hoặc ẩn metadata. Kết hợp Network, log gateway và distributed tracing để xác định tầng lỗi.

### Lỗi từ gateway có thể khác lỗi ở application log

Nếu proxy trả `504` trước khi upstream hoàn thành, application log có thể không ghi một HTTP `504` nào; ứng dụng không phải bên tạo status. Tương tự, gateway có thể tự phát `502` do upstream response không hợp lệ. Vì vậy hãy dùng **request ID**, timestamp, upstream address, connection result và timeout details theo từng hop.

## 15. JavaScript Fetch: xử lý response `5xx` và lỗi mạng

Browser `fetch()` **không reject Promise chỉ vì server trả `500`, `502`, `503` hoặc `504`**. Khi có một response HTTP đọc được, code có thể kiểm tra `response.status`/`response.ok`; Promise thường reject khi xảy ra lỗi mạng, CORS, abort hoặc các tình huống ngăn truy cập response.

### Ví dụ đọc status và body lỗi một cách an toàn

```js
async function getReport(reportId) {
  let response;

  try {
    response = await fetch('/api/reports/' + encodeURIComponent(reportId), {
      method: 'GET',
      headers: { Accept: 'application/json, application/problem+json' }
    });
  } catch (error) {
    // Không có Response mà JavaScript truy cập được.
    return { kind: 'network_or_policy_error', message: String(error) };
  }

  if (response.ok) {
    return { kind: 'success', data: await response.json() };
  }

  let detail = null;
  const type = response.headers.get('Content-Type') || '';
  if (type.includes('json')) {
    const raw = await response.text();
    if (raw) {
      try {
        detail = JSON.parse(raw);
      } catch {
        detail = { title: 'Response lỗi không có JSON hợp lệ' };
      }
    }
  }

  switch (response.status) {
    case 500:
      return { kind: 'internal_error', detail };
    case 501:
      return { kind: 'not_implemented', detail };
    case 502:
      return { kind: 'bad_gateway', detail };
    case 503:
      return {
        kind: 'service_unavailable',
        retryAfter: response.headers.get('Retry-After'),
        detail
      };
    case 504:
      return { kind: 'gateway_timeout', detail };
    default:
      return { kind: 'http_error', status: response.status, detail };
  }
}
```

Đây là ví dụ **phân loại**, chưa triển khai retry hay parse mọi kiểu response thành công. Nếu `response.ok` nhưng body là `204 No Content`, code gọi `response.json()` sẽ lỗi vì không có body; trong API thực, phải đọc đúng hợp đồng status/content type. Nếu error body là HTML hoặc rỗng, ví dụ không cố parse JSON.

### Retry giới hạn chỉ với `GET`

Ví dụ tiếp theo áp dụng cho **`GET`**, vì đây là phương thức truy xuất an toàn theo ngữ nghĩa HTTP:

```js
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

function retryAfterMs(value, dateHeader) {
  if (!value) return null;
  const trimmed = value.trim();
  if (/^\d+$/.test(trimmed)) {
    const seconds = Number(trimmed);
    return Number.isFinite(seconds) ? seconds * 1000 : null;
  }

  const targetMs = Date.parse(trimmed);
  if (!Number.isFinite(targetMs)) return null;
  const serverNowMs = dateHeader ? Date.parse(dateHeader) : Date.now();
  if (!Number.isFinite(serverNowMs)) return null;
  return Math.max(0, targetMs - serverNowMs);
}

async function getWithLimitedRetry(url) {
  const maxAttempts = 4;

  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    const response = await fetch(url, { method: 'GET' });
    if (response.ok) return response;

    // 501 và 500 không được retry tự động theo chính sách ví dụ.
    const transient = [502, 503, 504].includes(response.status);
    if (!transient || attempt === maxAttempts - 1) {
      throw new Error('HTTP ' + response.status);
    }

    const retryAfter = response.status === 503
      ? retryAfterMs(
          response.headers.get('Retry-After'),
          response.headers.get('Date'))
      : null;

    const exponential = Math.min(30000, 1000 * (2 ** attempt));
    const backoff = Math.floor(Math.random() * exponential);
    const delayMs = retryAfter === null
      ? backoff
      : Math.max(retryAfter, backoff);

    if (delayMs > 120000) {
      throw new Error('Retry-After vượt giới hạn chờ của ứng dụng');
    }
    await sleep(delayMs);
  }
}
```

**Giới hạn:** Đây là code minh họa, chưa có tổng deadline, `AbortSignal`, queue dùng chung, xử lý lỗi mạng trong vòng retry hoặc tính đầy đủ `Age`/clock skew cho `Retry-After` dạng ngày. Không dùng nguyên xi làm HTTP client production. Khi nhận `503` có `Retry-After` hợp lệ, nên tránh gửi sớm hơn chỉ dẫn. Đồng thời, hệ thống nhiều worker cần điều phối tổng số retry.

### CORS có thể che response `5xx`

Khi gọi API khác origin, browser có thể chặn ứng dụng đọc response nếu server/gateway **không trả CORS headers phù hợp**, kể cả upstream đã tạo `503`. Vì vậy một lỗi `fetch()` không chứng minh backend không trả status. Nếu JavaScript cần đọc `Retry-After` trên response cross-origin, server có thể cần:

```http
Access-Control-Expose-Headers: Retry-After
```

Ngoài ra, **CORS preflight `OPTIONS`** có thể thất bại trước khi request chính được gửi. Cần xác định chính request nào nhận status và tầng nào xử lý CORS.

## 16. Java `HttpClient`: status so với ngoại lệ kết nối

Trong Java 11+, `java.net.http.HttpClient` hỗ trợ request timeout và đọc status. Đoạn mã này giúp phân biệt **response `5xx`** với **timeout do Java client quan sát**:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

public class ServerErrorExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/api/reports"))
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        try {
            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            switch (response.statusCode()) {
                case 500:
                    System.out.println("Lỗi nội bộ server");
                    break;
                case 501:
                    System.out.println("Server không hỗ trợ chức năng");
                    break;
                case 502:
                    System.out.println("Gateway nhận response upstream không hợp lệ");
                    break;
                case 503:
                    String wait = response.headers()
                        .firstValue("Retry-After").orElse("(không có)");
                    System.out.println("Dịch vụ tạm unavailable; Retry-After: " + wait);
                    break;
                case 504:
                    System.out.println("Gateway chờ upstream quá hạn");
                    break;
                default:
                    System.out.println("HTTP status: " + response.statusCode());
            }
        } catch (HttpTimeoutException ex) {
            // Timeout ở phía client, không tự đồng nghĩa HTTP 504.
            System.out.println("Java client timeout, chưa có status HTTP để đọc");
        }
    }
}
```

Ví dụ chưa xử lý tất cả `IOException`, lỗi TLS hay interrupted request; ứng dụng thật cần phân nhánh exception phù hợp. **`HttpTimeoutException` không phải HTTP `504`**. `504` chỉ là status nếu một gateway/proxy đã phát response HTTP và client nhận được.

## 17. Quan sát vận hành: log, metrics và tracing

Khi một API có tỷ lệ `5xx` tăng cao, cần phân loại chính xác thay vì gộp mọi lỗi vào một nhóm “server down”.

### Các chỉ số hữu ích

| Chỉ số | Giúp chẩn đoán điều gì? |
|---|---|
| `http_server_requests_total{status="500"}` | Lỗi nội bộ tại thành phần phát response |
| `http_server_requests_total{status="501"}` | Method/chức năng chưa được hỗ trợ |
| `http_gateway_requests_total{status="502"}` | Gateway gặp upstream response/connection bất thường |
| `http_server_requests_total{status="503"}` | Tình trạng unavailable, overload, maintenance |
| `http_gateway_requests_total{status="504"}` | Gateway hết thời gian chờ upstream |
| `upstream_request_duration` | Độ trễ xử lý giữa gateway và upstream |
| `client_timeout_total` | Client tự hết deadline, kể cả khi không có HTTP status |
| `retry_attempts_total` | Retry có đang nhân tải hoặc tạo request trùng không? |

Tên metrics chỉ là **gợi ý minh họa**, không phải tiêu chuẩn bắt buộc. Đừng dùng một nhãn có cardinality quá lớn như raw URL có ID ngẫu nhiên; nên chuẩn hóa route, giới hạn log và tránh credential/PII.

### Checklist truy vết một `504`

1. Lấy request ID từ client (nếu có) và thời điểm xảy ra.
2. Tìm **gateway log** tạo `504`; xác định upstream target và timeout stage.
3. Tìm **application log/trace** tương ứng, xem request đã đến chưa.
4. Kiểm tra database/external API latency, thread pool và connection pool.
5. Xác nhận có retry ở gateway hay client và có tạo tác dụng phụ trùng không.
6. Đối chiếu timeout budgets của các tầng, điều chỉnh khi có bằng chứng.

### Checklist truy vết một `502`

1. Kiểm tra upstream DNS, health check, TLS, kết nối và protocol mismatch.
2. Kiểm tra upstream có gửi response malformed, đóng/reset kết nối hoặc chết bất thường không.
3. Xem gateway ghi “bad header”, “upstream reset”, “protocol error” hoặc dấu hiệu tương tự gì.
4. Nếu upstream trả `500` hợp lệ, xác định proxy có chính sách **chặn/thay status** không.
5. Kiểm tra deploy/config thay đổi gần thời điểm lỗi, nhưng không kết luận từ status một mình.

### Checklist truy vết `503` và `500`

- `503`: Xem tải CPU/memory, queue, saturation, số instance khỏe mạnh, maintenance window, autoscaling, throttling và `Retry-After`.
- `500`: Xem exception counts, handler, code path, lỗi dependency, correlation ID, error budget; xác định lỗi thuộc server và phản hồi client an toàn.

Nếu toàn bộ hệ thống đang quá tải, **giảm retry và giảm tải** có thể quan trọng hơn tăng timeout; kéo dài thời gian chờ có thể khiến tài nguyên bị chiếm dụng lâu hơn.

## 18. Những hiểu nhầm phổ biến

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “`500` nghĩa là server đã crash hoàn toàn.” | Server có thể vẫn chạy; chỉ một request gặp điều kiện bất ngờ. |
| “`500` bảo đảm `POST` chưa tạo dữ liệu.” | Tác dụng phụ có thể đã xảy ra trước khi server trả lỗi. |
| “`501` là lỗi tạm, nên cứ retry sau 1 giây.” | Thường thiếu chức năng; retry y nguyên không giải quyết nếu chưa thay đổi triển khai. |
| “`501` và `405` giống nhau.” | `405`: method được biết nhưng tài nguyên không hỗ trợ (**`Allow` bắt buộc**); `501`: server không hỗ trợ chức năng cần thiết. |
| “`502` nghĩa là application server đã gửi HTTP `502`.” | Gateway có thể tự tạo `502` vì upstream response không hợp lệ. |
| “Upstream gửi `500` thì proxy bắt buộc đổi thành `502`.” | `500` là response HTTP hợp lệ, gateway có thể chuyển tiếp nguyên status. |
| “`502` và `504` đều là upstream chậm.” | `502` nhấn vào **response không hợp lệ**; `504` nhấn vào **không kịp nhận response**. |
| “`503` nghĩa là hệ thống bị tấn công.” | Có thể bảo trì, quá tải hoặc chủ động load shedding; không xác định nguyên nhân cụ thể. |
| “`503` và `429` đồng nghĩa.” | `429` là vượt hạn mức request, `503` là dịch vụ tạm chưa sẵn sàng. |
| “Mọi `503` luôn có `Retry-After`.” | Header hữu ích nhưng **không bắt buộc** cho mọi response `503`. |
| “`Retry-After: 120` là 120 ms.” | Đó là **120 giây**. |
| “`504` chắc chắn backend không thực hiện thao tác.” | Backend có thể đã hoàn tất nhưng không trả response kịp gateway. |
| “Timeout của `fetch` chính là HTTP `504`.” | Timeout phía client có thể không có HTTP response nào. |
| “Mọi `5xx` đều có thể retry tự động.” | Phải xét nguyên nhân, method, idempotency, quota và retry budget. |
| “`501` không thể cache vì thuộc `5xx`.” | `501` có thể được cache heuristically khi quy tắc HTTP cho phép. |
| “Mọi `5xx` không bao giờ được cache.” | Khả năng cache phụ thuộc status, freshness rõ ràng và các quy tắc áp dụng. |
| “Có CORS error nghĩa là server không gửi response.” | Browser có thể chặn ứng dụng đọc một response `5xx` đã tồn tại. |
| “Chỉ cần tăng timeout gateway là hết `504`.” | Cần phân tích upstream latency, năng lực xử lý và tác dụng phụ; tăng timeout có thể làm nặng tải. |
| “`Connection: close` dùng cho mọi HTTP/2/3 response lỗi.” | Connection-specific headers không được dùng giống HTTP/1.1 ở HTTP/2/3. |

## 19. Tình huống tự kiểm tra và đáp án

**Tình huống 1 — Exception trong handler.** Request `GET` hợp lệ, handler Java ném exception chưa được xử lý. API trả lỗi chung. Mã nào thường phù hợp?

**Đáp án:** **`500 Internal Server Error`** nếu server gặp điều kiện bất ngờ và không có mã cụ thể hơn.

**Tình huống 2 — HTTP method không được server biết.** Client gửi một method token hợp lệ về cú pháp nhưng server không nhận diện và không hỗ trợ chức năng ấy ở bất kỳ tài nguyên nào. Chọn `501` hay `405`?

**Đáp án:** **`501 Not Implemented`**. `405` dành cho method đã được server biết nhưng tài nguyên đích không hỗ trợ; `405` cần `Allow`.

**Tình huống 3 — Tài nguyên chỉ cho đọc.** Server biết `PATCH` và hỗ trợ trên các tài nguyên khác, nhưng `PATCH /api/reports/42` không được tài nguyên này hỗ trợ. Chọn `501` hay `405`?

**Đáp án:** **`405 Method Not Allowed`**, với header `Allow` liệt kê các methods hiện hỗ trợ.

**Tình huống 4 — Upstream response malformed.** Gateway kết nối upstream, nhưng upstream gửi HTTP response không hợp lệ. Gateway có thể dùng mã nào?

**Đáp án:** **`502 Bad Gateway`** vì vấn đề là response không hợp lệ của upstream.

**Tình huống 5 — Upstream gửi HTTP `500` hợp lệ.** Gateway nhận response hợp lệ chứa status `500`. Gateway có bắt buộc đổi thành `502` không?

**Đáp án:** **Không.** Gateway có thể chuyển tiếp `500`. Việc che/thay error là lựa chọn triển khai, không phải yêu cầu của `502`.

**Tình huống 6 — Đang bảo trì.** API server nhận request nhưng tạm dừng phục vụ để bảo trì dự kiến 5 phút. Mã nào?

**Đáp án:** **`503 Service Unavailable`**, có thể kèm `Retry-After` dạng giây hoặc HTTP-date.

**Tình huống 7 — Quota token hết.** Client gửi 1.000 request trong 10 giây, vượt quota 100 request/phút/token. `503` hay `429` thường rõ hơn?

**Đáp án:** **`429 Too Many Requests`**, vì vượt hạn mức của đối tượng, không nhất thiết cả dịch vụ unavailable.

**Tình huống 8 — Gateway chờ response.** Gateway nhận đủ request, đã chuyển lên upstream nhưng quá hạn chờ response. `408` hay `504`?

**Đáp án:** **`504 Gateway Timeout`**. `408` liên quan server không nhận đủ request kịp hạn.

**Tình huống 9 — Client tự timeout.** `fetch()` bị hủy bởi `AbortController` sau 8 giây; không nhận được response headers. Có thể ghi “HTTP `504`” vào báo cáo không?

**Đáp án:** **Không.** Đây là timeout/abort phía client, có thể không có HTTP status.

**Tình huống 10 — POST tạo đơn và gateway `504`.** Client nhận `504` sau khi gửi `POST /orders`. Có nên tự gửi lại cùng body ngay?

**Đáp án:** **Không mặc định.** Upstream có thể đã tạo đơn. Cần idempotency key hoặc cơ chế kiểm tra outcome theo hợp đồng.

**Tình huống 11 — `Retry-After`.** Server trả `503` cùng `Retry-After: 90`. Giá trị này nghĩa là gì?

**Đáp án:** Gợi ý **chờ 90 giây** trước khi thử lại; không bảo đảm lần thử tiếp theo sẽ thành công.

**Tình huống 12 — Cache `501` cũ.** Server vừa triển khai hỗ trợ method, nhưng client vẫn nhận `501`. Một giả thuyết về cache là gì?

**Đáp án:** `501` có thể được cache theo heuristic khi điều kiện cho phép; cần kiểm tra freshness/invalidation và response thực tế từ origin.

**Tình huống 13 — Browser chỉ báo CORS.** Gateway có thể đã trả `503` nhưng JavaScript không đọc được response vì thiếu CORS headers. `fetch()` có nhất thiết cung cấp `response.status === 503` không?

**Đáp án:** **Không.** Browser có thể chặn ứng dụng đọc status; cần kiểm tra Network và response headers.

**Tình huống 14 — Database quá chậm.** Application gọi database bị timeout rồi tự trả HTTP `500` hợp lệ cho gateway; client thấy mã nào nếu gateway chỉ chuyển tiếp?

**Đáp án:** **`500`**. Lỗi DB chậm không tự động biến thành `504` trừ khi gateway thực sự không nhận response upstream kịp thời và tạo status đó.

**Tình huống 15 — Tất cả các tầng đều retry.** Browser retry 3 lần, gateway retry mỗi request 3 lần, service tiếp tục retry DB 3 lần. Vì sao nguy hiểm?

**Đáp án:** Số lượt gọi có thể bị **nhân lên qua các tầng**, tăng tải và nguy cơ side effects trùng. Cần retry budget và điều phối ở cấp kiến trúc.

## 20. Checklist gỡ lỗi `500`–`504`

Khi gặp một status nhóm này, làm theo thứ tự:

1. **Xác minh có HTTP response thật.** Nếu chỉ có TCP/TLS/DNS/timeout exception, không tự ghi status `5xx`.
2. **Đọc method và URL.** `GET` truy xuất hay `POST`/`PATCH` có tác dụng phụ? Có redirect trước đó không?
3. **Phân loại mã chính xác.** `500` nội bộ, `501` thiếu chức năng, `502` upstream response không hợp lệ, `503` unavailable, `504` gateway timeout.
4. **Xác định thành phần phát status.** Origin, API gateway, reverse proxy, CDN hay một proxy khác?
5. **Đọc response headers.** `Retry-After` khi có `503`, `Cache-Control`, content type, request ID và metadata có thể hỗ trợ trace.
6. **Đọc body lỗi đúng định dạng.** Không mặc định có JSON; không lộ stack trace hoặc dữ liệu nhạy cảm.
7. **Đối chiếu logs/traces và thời gian theo hop.** Kết nối upstream, first-byte latency, timeouts, queue, database và external APIs.
8. **Chọn retry theo method và idempotency.** Không retry `POST` vô điều kiện khi outcome chưa rõ; giới hạn attempts/deadline/backoff.
9. **Kiểm tra cache và CORS.** Một response cache hoặc browser policy có thể che status origin; `501` còn có thể được cache heuristically.
10. **Khắc phục gốc thay vì chỉ đổi timeout.** Với `502` xem protocol/connection; với `503` xem capacity; với `504` xem upstream latency; với `500` xem code path; với `501` xem chức năng cần hỗ trợ.

**Kết luận:** Cùng là lỗi nhóm **`5xx`**, nhưng `500`, `501`, `502`, `503` và `504` chỉ đến **những tầng và kiểu thất bại khác nhau**. Hiểu đúng ai đã tạo response, request đã đi tới đâu và thao tác có thể đã có tác dụng phụ hay chưa là nền tảng để client retry an toàn, server chọn status đúng và đội vận hành xử lý lỗi nhanh chóng.

### Tài liệu tham khảo

- [RFC 9110 — `500 Internal Server Error](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.1): điều kiện không mong đợi khi server xử lý request.
- [RFC 9110 — `501 Not Implemented](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.2): server không hỗ trợ chức năng cần thiết, bao gồm method không nhận diện.
- [RFC 9110 — `502 Bad Gateway](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.3): gateway/proxy nhận response upstream không hợp lệ.
- [RFC 9110 — `503 Service Unavailable](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.4): dịch vụ tạm không sẵn sàng và `Retry-After`.
- [RFC 9110 — `504 Gateway Timeout](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.5): gateway/proxy không nhận response upstream kịp thời.
- [RFC 9110 — `405 Method Not Allowed](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.6), [`408 Request Timeout](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.9) và [Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): các tình huống cần phân biệt và yêu cầu retry.
- [RFC 6585 — `429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): khác biệt giữa rate limiting và unavailable do quá tải.
- [RFC 9110 — `Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3): thời gian chờ theo số giây hoặc HTTP-date.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): heuristic freshness, response cacheability và điều kiện sử dụng lại.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): cấu trúc lỗi `application/problem+json`.
