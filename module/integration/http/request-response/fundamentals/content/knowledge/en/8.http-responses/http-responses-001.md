# Mã trạng thái, trường phản hồi và nội dung trả về

Khi client gửi một HTTP request, server (hoặc một thành phần trung gian như reverse proxy, gateway, CDN) trả về **HTTP response** để thông báo kết quả xử lý và, nếu phù hợp, chuyển dữ liệu cho client. Đọc đúng response đòi hỏi kết hợp **mã trạng thái (status code)**, **các trường header**, **nội dung phản hồi (body/content)** và **ngữ cảnh request** gồm URL, method, header, phiên bản HTTP. Không thể kết luận đầy đủ chỉ từ một mã `200` hay một chuỗi JSON.

Ví dụ, khi ứng dụng gọi `GET /v1/orders/42` với `Accept: application/json`, một phản hồi HTTP/1.1 có thể được biểu diễn như sau:

```http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, max-age=60
ETag: "order-42-v3"

{"id":42,"state":"paid"}
```

Trong ví dụ này, dòng `HTTP/1.1 200 OK` bắt đầu **phản hồi**, các dòng tiếp theo trước dòng trống là **response headers**, còn JSON sau dòng trống là **body**. URL và `Accept` thuộc **request**, không thuộc response. Đây là bản trình bày dạng văn bản để dễ đọc, không phải cách HTTP/2 hoặc HTTP/3 mã hóa dữ liệu trên đường truyền.

## 1. Cấu trúc một HTTP response

Với HTTP/1.1, cấu trúc thông điệp phản hồi thường được viết:

```text
HTTP-version SP status-code SP reason-phrase CRLF
Header-Name: value CRLF
Header-Name: value CRLF
...
CRLF
[response content, nếu được phép và có]
```

| Thành phần | Vai trò | Điều cần nhớ |
|---|---|---|
| **Status code** | Cho biết kết quả theo ngữ nghĩa HTTP, ví dụ `200`, `404`, `503` | Phải đọc cùng request method và các header |
| **Reason phrase** | Cụm từ giải thích trong status line HTTP/1.x, ví dụ `OK` | Dành cho người đọc; client nên quyết định bằng mã số, không dựa vào câu chữ |
| **Response headers** | Chứa metadata và chỉ dẫn: kiểu nội dung, cache, redirect, xác thực, cookie, v.v. | Tên header không phân biệt chữ hoa/chữ thường; một số có thể xuất hiện nhiều giá trị |
| **Dòng trống** | Kết thúc phần header trong cú pháp HTTP/1.x | Không thuộc body |
| **Content/body** | Dữ liệu trả về khi response có nội dung, như JSON, HTML, ảnh hoặc luồng byte | Không phải mã trạng thái nào cũng cho phép có body |

Trong **HTTP/2 và HTTP/3**, không có status line dạng văn bản trên wire; status được truyền qua pseudo-header `:status` và header/content được đóng gói thành frame. Công cụ phát triển có thể hiển thị lại thành dạng dễ đọc như “HTTP/2 200”. **Ý nghĩa của status code và phần lớn trường header vẫn thống nhất giữa các phiên bản**. Cơ chế đóng khung, quản lý luồng và kết nối khác nhau, vì vậy không nên đồng nhất “đã nhận đủ response” với “kết nối TCP đã đóng”.

Một kết nối cũng có thể mang nhiều request/response theo thời gian; một số phản hồi `1xx` là **phản hồi tạm thời** xuất hiện trước phản hồi cuối cùng. Client cần chờ phản hồi cuối, trừ khi giao thức được chuyển đổi theo đúng quy tắc.

## 2. Hiểu năm nhóm mã trạng thái

Mã trạng thái HTTP gồm ba chữ số; chữ số đầu tiên phân loại kết quả:

| Nhóm | Ý nghĩa | Cách diễn giải |
|---|---|---|
| `1xx` — Informational | Thông tin trung gian | Chưa phải kết quả cuối cùng của request |
| `2xx` — Successful | Request đã được tiếp nhận/xử lý thành công theo ngữ nghĩa mã cụ thể | Không đồng nghĩa response luôn có JSON hay body |
| `3xx` — Redirection | Cần dùng tài nguyên đã lưu hoặc thực hiện hành động bổ sung để hoàn tất | Có thể là redirect đến URL khác hoặc revalidation cache |
| `4xx` — Client Error | Request có vấn đề ở phía client hoặc không thể được đáp ứng trong ngữ cảnh hiện tại | Không phải lúc nào cũng do cú pháp request sai |
| `5xx` — Server Error | Server hoặc một tầng trung gian không thể hoàn thành request | Cần xem khả năng retry, idempotency và lỗi upstream |

### 2.1. Các mã 1xx và 2xx thường gặp

| Mã | Ngữ nghĩa | Ví dụ và lưu ý |
|---|---|---|
| `100 Continue` | Server cho phép client tiếp tục gửi phần request content đã dự định | Thường liên quan `Expect: 100-continue`; sẽ có response cuối sau đó |
| `101 Switching Protocols` | Server đồng ý chuyển giao thức theo cơ chế thích hợp | Gặp trong một số luồng nâng cấp kết nối, chẳng hạn WebSocket qua HTTP/1.1 |
| `103 Early Hints` | Gợi ý header sớm trước phản hồi cuối | Có thể hỗ trợ chuẩn bị tài nguyên, không phải kết quả thành công cuối |
| `200 OK` | Request thành công | Với `GET` thường có representation; với method khác, ý nghĩa body có thể khác |
| `201 Created` | Request đã tạo một hoặc nhiều tài nguyên | Thường dùng sau `POST`; `Location` có thể chỉ URI tài nguyên được tạo |
| `202 Accepted` | Request đã được chấp nhận để xử lý | **Chưa bảo đảm tác vụ bất đồng bộ đã hoàn thành hoặc sẽ thành công** |
| `204 No Content` | Request thành công và không có nội dung phản hồi | Hợp với `DELETE` hoặc cập nhật không cần trả dữ liệu; không parse JSON |
| `205 Reset Content` | Server yêu cầu client đặt lại giao diện nhập liệu tương ứng | Không có response content |
| `206 Partial Content` | Chỉ gửi phần representation được yêu cầu qua range request | Với một byte range, thường có `Content-Range`; dùng khi tải từng phần |

Ví dụ, một API tạo tài nguyên có thể trả:

```http
HTTP/1.1 201 Created
Location: /v1/orders/43
Content-Type: application/json

{"id":43,"state":"pending"}
```

Ngược lại, `DELETE /v1/orders/43` có thể trả `204 No Content`; client hiểu thao tác thành công dù không có JSON. Nếu server chọn `202 Accepted` cho thao tác xóa chạy nền, client cần cơ chế kiểm tra tiến trình/kết quả thay vì coi việc xóa đã hoàn tất.

### 2.2. Các mã 3xx thường gặp

| Mã | Ý nghĩa | Tác động đến request tiếp theo |
|---|---|---|
| `301 Moved Permanently` | Tài nguyên đã chuyển URI lâu dài | Client có thể ghi nhớ URI mới; với một số user agent, `POST` có thể bị đổi thành `GET` khi tự theo redirect |
| `302 Found` | Tài nguyên tạm ở URI khác | Trong thực tế một số client cũng đổi `POST` thành `GET`; không dựa vào `302` để bảo toàn method |
| `303 See Other` | Nên lấy tài nguyên khác, thường là kết quả sau xử lý `POST` | Thường theo `Location` bằng `GET` (hoặc `HEAD` khi phù hợp) |
| `304 Not Modified` | Representation trong cache còn hợp lệ theo điều kiện request | **Không có body**; dùng bản đã cache và cập nhật metadata theo quy tắc cache |
| `307 Temporary Redirect` | Chuyển hướng tạm thời | Khi tự theo redirect, client **không được tự đổi method** |
| `308 Permanent Redirect` | Chuyển hướng lâu dài | Khi tự theo redirect, client **không được tự đổi method** |

Phần lớn phản hồi redirect dùng `Location` để chỉ URI đích. Ví dụ:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.example.com/v2/orders/43
```

Nếu request gốc là `POST`, client xử lý `307` cần giữ nguyên method khi gửi lại đến đích và cân nhắc khả năng phát lại body. Redirect liên miền cần được kiểm soát cẩn thận để tránh gửi nhầm thông tin xác thực hoặc dữ liệu nhạy cảm. `304` **không phải redirect sang trang khác**; đây là tín hiệu tái sử dụng representation trong cache.

### 2.3. Các mã 4xx thường gặp

| Mã | Diễn giải | Điều client nên kiểm tra |
|---|---|---|
| `400 Bad Request` | Request không thể được xử lý do lỗi liên quan request | Cú pháp, tham số, định dạng, dữ liệu |
| `401 Unauthorized` | Request thiếu thông tin xác thực hợp lệ cho tài nguyên | Xem `WWW-Authenticate`; có thể cần đăng nhập/làm mới credentials |
| `403 Forbidden` | Server hiểu request nhưng từ chối đáp ứng | Quyền truy cập/chính sách; có xác thực vẫn có thể bị từ chối |
| `404 Not Found` | Không tìm thấy representation của tài nguyên đích hoặc không muốn tiết lộ nó | URI, định danh, phạm vi truy cập |
| `405 Method Not Allowed` | Method đã dùng không được hỗ trợ cho tài nguyên này | Header `Allow` liệt kê các method được hỗ trợ |
| `406 Not Acceptable` | Không có representation phù hợp điều kiện thương lượng được yêu cầu | `Accept`, `Accept-Language` hoặc biến thể representation |
| `408 Request Timeout` | Server không nhận được request hoàn chỉnh trong thời gian sẵn sàng chờ | Mạng, tải lên, điều kiện retry |
| `409 Conflict` | Request xung đột với trạng thái hiện tại của tài nguyên | Version, chuyển trạng thái, cập nhật đồng thời |
| `412 Precondition Failed` | Một điều kiện request (như `If-Match`) đánh giá là sai | ETag/điều kiện cập nhật |
| `413 Content Too Large` | Nội dung request lớn hơn mức server chấp nhận | Giới hạn upload; có thể có `Retry-After` |
| `415 Unsupported Media Type` | Server không hỗ trợ định dạng nội dung request | `Content-Type` hoặc content coding của **request** |
| `422 Unprocessable Content` | Hiểu kiểu/cú pháp nội dung nhưng không xử lý được chỉ dẫn bên trong | Ràng buộc nghiệp vụ hoặc dữ liệu không hợp lệ |
| `429 Too Many Requests` | Client đã gửi quá nhiều request trong một khoảng | Rate limit, `Retry-After` nếu server cung cấp |

**Phân biệt `401` và `403`:** `401` gắn với yêu cầu xác thực và response phải có challenge `WWW-Authenticate`; `403` thể hiện việc từ chối đáp ứng. **Phân biệt `406` và `415`:** `406` nói về định dạng **response mà client muốn nhận**; `415` nói về định dạng **request mà client đã gửi**.

### 2.4. Các mã 5xx thường gặp

| Mã | Ý nghĩa | Hướng chẩn đoán |
|---|---|---|
| `500 Internal Server Error` | Lỗi server chung làm request không hoàn thành | Log, exception, cấu hình, dependency |
| `501 Not Implemented` | Server không hỗ trợ chức năng cần để xử lý request | Khả năng hỗ trợ method/chức năng |
| `502 Bad Gateway` | Gateway/proxy nhận phản hồi không hợp lệ từ upstream | Server đích, proxy, cân bằng tải |
| `503 Service Unavailable` | Server tạm thời không đáp ứng, ví dụ quá tải/bảo trì | `Retry-After` nếu có, tình trạng hệ thống |
| `504 Gateway Timeout` | Gateway/proxy không nhận được phản hồi upstream kịp thời | Timeout giữa các tầng, độ trễ upstream |

Không retry vô hạn chỉ vì gặp `5xx`. Với `POST` hoặc thao tác có tác dụng phụ, phát lại có thể tạo hai đơn hàng/thanh toán nếu request đầu đã được xử lý trước khi mất response. Khi cần retry, hãy xét tính **idempotent** của thao tác, idempotency key do API hỗ trợ, giới hạn lần thử, backoff và `Retry-After`.

## 3. Response headers: đọc dữ liệu và chỉ dẫn xử lý

Header là các **trường metadata**. Chúng giúp client quyết định đọc body thế nào, chuyển hướng ra sao, có được dùng cache không và cần xử lý lỗi thế nào. Header không làm thay đổi bản chất của status code.

| Header | Chức năng chính | Ví dụ |
|---|---|---|
| `Content-Type` | Media type của nội dung/representation trả về | `application/json`, `text/html; charset=utf-8` |
| `Content-Encoding` | Cách mã hóa nội dung trước khi truyền | `gzip`, `br` |
| `Content-Length` | Số byte của content theo cách định nghĩa của giao thức, khi trường này hợp lệ | `Content-Length: 1240` |
| `Transfer-Encoding` | Cách đóng khung truyền tải trong HTTP/1.1 | `chunked`; không dùng cơ chế này làm framing trong HTTP/2/3 |
| `Location` | URI của tài nguyên mới hoặc đích redirect | `/v1/orders/43` |
| `Cache-Control` | Quy tắc lưu, dùng lại, làm mới cache | `private, max-age=60`, `no-store` |
| `ETag` | Validator nhận diện phiên bản representation | `"order-42-v3"` |
| `Last-Modified` | Thời điểm sửa đổi representation, dùng khi cần validation | `Sun, 29 Nov 2026 09:00:00 GMT` |
| `Vary` | Header của request có ảnh hưởng đến việc chọn representation để cache phân biệt | `Accept-Encoding`, `Accept-Language` |
| `WWW-Authenticate` | Cơ chế xác thực/challenge (đặc biệt với `401`) | `Bearer realm="orders"` |
| `Allow` | Những method được tài nguyên hỗ trợ, đặc biệt trong `405` | `GET, HEAD, OPTIONS` |
| `Retry-After` | Gợi ý thời gian nên chờ trước khi thử lại | `120` (giây) hoặc HTTP-date |
| `Set-Cookie` | Yêu cầu user agent lưu cookie theo quy tắc áp dụng | `session=...; HttpOnly; Secure` |

Một số điểm dễ nhầm:

- `Accept: application/json` là **request header**, thể hiện lựa chọn mà client ưu tiên. `Content-Type: application/json` trong **response** mô tả nội dung server thực sự trả về. Server không bắt buộc trả JSON ở mọi lỗi, nên client cần kiểm tra `Content-Type` trước khi giải mã.
- `Content-Encoding: gzip` nghĩa là nội dung được mã hóa gzip; client thường giải nén trước khi parse JSON hoặc hiển thị văn bản. `Content-Type` vẫn mô tả kiểu dữ liệu **sau khi giải mã**.
- `Content-Length` không phải số ký tự và không phải lúc nào cũng xuất hiện. Với HTTP/1.1, response có thể dùng `Transfer-Encoding: chunked`; HTTP/2/3 dựa vào frame. Không tự suy ra “response lỗi” vì thiếu `Content-Length`.
- Các trường cache như `Cache-Control`, `ETag` và `Vary` phối hợp với **request method** và các điều kiện như `If-None-Match`. `no-store` khác `no-cache`: `no-cache` cho phép lưu nhưng yêu cầu xác thực lại trước khi dùng lại trong những trường hợp áp dụng; `no-store` yêu cầu không lưu trữ.
- Việc truyền cookie, CORS hoặc header xác thực còn chịu quy tắc của trình duyệt, bảo mật, chính sách của API; có response trên mạng không có nghĩa JavaScript trong browser luôn được đọc response đó.

## 4. Response body: khi nào có và đọc thế nào?

Body có thể là một đối tượng JSON, HTML, văn bản thuần, hình ảnh, file nhị phân hoặc các byte được gửi dần. Client phải chọn cách diễn giải phù hợp với `Content-Type` và trường mã hóa nội dung.

| Content-Type | Ví dụ nội dung | Cách sử dụng |
|---|---|---|
| `application/json` | `{"id":42}` | Parse JSON, xác thực cấu trúc dữ liệu |
| `application/problem+json` | JSON mô tả vấn đề theo Problem Details | Đọc lỗi theo cấu trúc, không dựa vào string tự do |
| `text/plain; charset=utf-8` | `Processing queued` | Đọc văn bản theo charset |
| `text/html; charset=utf-8` | `<html>...</html>` | Render trang hoặc xử lý chuỗi HTML |
| `application/octet-stream` | Các byte nhị phân | Lưu/stream dữ liệu; không ép parse JSON |
| `image/png` | Dữ liệu ảnh PNG | Giải mã bằng bộ đọc ảnh |

**Không phải response nào cũng có content.** Với các trường hợp sau, client không được mong đợi response body:

- Mọi phản hồi `1xx`, `204 No Content`, `205 Reset Content` và `304 Not Modified`.
- Response cho request **`HEAD`**: metadata mô tả kết quả tương ứng `GET` nhưng không truyền content.
- Response `2xx` cho **`CONNECT`** thành công theo ngữ nghĩa tunnel: sau phần header, kết nối được dùng làm đường hầm, không phải content HTTP thông thường.

Ở `HEAD` và `304`, một số header liên quan độ dài có thể mô tả response `GET`/`200` tương ứng dù **không có body trong phản hồi đang xét**. Vì vậy không thể chỉ nhìn `Content-Length` để quyết định có đọc body hay không. Chuỗi JSON `null`, JSON `{}` và response **không có body** là ba trường hợp khác nhau.

### Một body lỗi có cấu trúc

Server có thể phản hồi lỗi bằng Problem Details, một định dạng JSON chuẩn cho thông tin lỗi HTTP:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Unprocessable Content",
  "status": 422,
  "detail": "quantity phải lớn hơn 0"
}
```

Ở đây **mã `422` trong response HTTP** quyết định nhóm kết quả; trường `status` trong JSON chỉ là thông tin bổ sung. Tránh đưa stack trace, token hoặc dữ liệu nhạy cảm vào body lỗi. Client cũng cần xử lý trường hợp body lỗi rỗng, HTML từ proxy hoặc nội dung không khớp định dạng dự kiến.

## 5. Ghép status, headers và body theo tình huống thực tế

### Tình huống A — GET dùng cache và nhận 304

Lần đầu, client tải tài nguyên:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "item-7-v2"
Cache-Control: private, max-age=0

{"id":7,"name":"Sổ tay"}
```

Client đã lưu representation và validator `ETag`. Khi cần kiểm tra bản cache, client gửi điều kiện:

```http
GET /v1/items/7 HTTP/1.1
Host: api.example.com
If-None-Match: "item-7-v2"

HTTP/1.1 304 Not Modified
ETag: "item-7-v2"
Cache-Control: private, max-age=60
```

`304` cho biết representation đang có vẫn thích hợp để tái sử dụng theo quy tắc cache. Server **không gửi lại JSON**; client sử dụng body đã lưu và cập nhật metadata cache có liên quan. Nếu ETag đã đổi, server thường trả `200 OK` kèm nội dung mới. Quy trình này giảm dữ liệu truyền và tránh tải lại không cần thiết.

### Tình huống B — GET chỉ lấy một phần file

```http
GET /files/archive.bin HTTP/1.1
Host: api.example.com
Range: bytes=0-3

HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-3/100
Content-Length: 4

DATA
```

Response chuyển bốn byte đầu tiên của representation dài 100 byte. `Content-Range` mô tả đoạn đã gửi; `Content-Length: 4` là số byte của content response này. Client không được coi `206` là toàn bộ file. Nếu range không thể đáp ứng, server có thể trả `416 Range Not Satisfiable`.

### Tình huống C — Content negotiation và lỗi định dạng

Client gửi `Accept: application/json` để yêu cầu representation JSON. Khi server có thể đáp ứng, `200` cùng `Content-Type: application/json` là một kết quả hợp lý. Nếu server không có representation nào phù hợp yêu cầu thương lượng, nó có thể trả `406 Not Acceptable`.

Nếu client gửi `POST` với `Content-Type: application/xml` nhưng endpoint chỉ hỗ trợ JSON, server có thể trả `415 Unsupported Media Type`. Còn khi client gửi JSON có cú pháp hợp lệ nhưng `quantity = -1` vi phạm ràng buộc nghiệp vụ, `422 Unprocessable Content` có thể phù hợp. Ba kết quả giải quyết **ba loại vấn đề khác nhau**.

### Tình huống D — Server yêu cầu thử lại sau

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
Content-Type: application/problem+json

{"type":"about:blank","title":"Service Unavailable","status":503}
```

`Retry-After: 120` biểu thị gợi ý chờ **120 giây** trước lần thử lại. Client vẫn cần giới hạn số lần retry và xét tính an toàn của thao tác được gửi lại. `429` cũng có thể kèm `Retry-After` khi bị giới hạn tần suất.

## 6. Lỗi HTTP khác lỗi kết nối, timeout và truyền tải

Một status `404`, `408`, `500` hoặc `504` chỉ tồn tại khi client **thực sự nhận được phản hồi HTTP** mang mã đó. Nếu thất bại khi phân giải DNS, thiết lập TLS, mở kết nối hoặc kết nối bị cắt trước khi nhận đủ phản hồi, client có thể chỉ có **network exception/transport error**, hoàn toàn **không có status code** để kiểm tra.

| Quan sát từ client | Ý nghĩa điển hình | Hướng xử lý |
|---|---|---|
| Nhận `404` và body JSON | Server đã gửi response hợp lệ báo không tìm thấy | Xem URI, tài nguyên, quyền |
| Nhận `504` từ gateway | Gateway có response nhưng đợi upstream quá hạn | Theo dõi upstream và chiến lược retry |
| Request timeout khi chưa nhận response | Client không biết chắc server đã xử lý hay chưa | Kiểm tra timeout, kết nối, idempotency |
| TLS handshake thất bại | Chưa hoàn tất thiết lập kênh an toàn | Kiểm tra chứng chỉ, cấu hình TLS, kết nối |
| Đang tải body thì kết nối bị ngắt | Có thể đã nhận status/header nhưng content chưa đầy đủ | Xác định dữ liệu thiếu; không dùng nội dung dở dang như dữ liệu hoàn chỉnh |

Trên HTTP/1.1, việc nhận đủ body phụ thuộc quy tắc xác định độ dài, như `Content-Length`, chunked encoding hoặc đóng kết nối trong những trường hợp phù hợp. HTTP/2/3 xác định kết thúc stream theo framing riêng. **Nhận status `200` không đủ để khẳng định đã tải thành công mọi byte của file** nếu luồng truyền bị lỗi sau đó.

## 7. Đọc và kiểm tra response bằng công cụ

Dưới đây là lệnh minh họa cho một API giả định tại `api.example.com` (không mặc định có endpoint thật):

```bash
# Xem response headers lẫn body.
curl -i -H "Accept: application/json" https://api.example.com/v1/orders/42

# Gửi HEAD, chỉ yêu cầu metadata response.
curl -I https://api.example.com/v1/orders/42

# Xem chi tiết trao đổi và đường chuyển hướng.
curl -v -L https://api.example.com/v1/orders/42

# Tự xử lý nội dung nén khi server có hỗ trợ.
curl --compressed -i https://api.example.com/v1/orders/42
```

Với `curl -i`, đọc status trước, sau đó đối chiếu `Content-Type`, `Location`, cache headers và body. `-I` gửi **HEAD**, nên response có thể khác một request GET thực tế. `-L` cho phép curl tự theo redirect: nếu cần nghiên cứu từng bước 3xx thì bỏ `-L`. `-v` hiển thị thông tin request/response và kết nối; tránh chia sẻ log chứa token hoặc cookie.

### Ví dụ Java 11+: xử lý dựa trên status và header

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class ReadHttpResponse {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/v1/orders/42"))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());

        int status = response.statusCode();
        String contentType = response.headers()
                .firstValue("Content-Type")
                .orElse("(không có)");

        System.out.println("HTTP status: " + status);
        System.out.println("Content-Type: " + contentType);

        if (status == 204 || status == 304) {
            System.out.println("Không đọc response content.");
        } else if (status >= 200 && status < 300) {
            System.out.println("Kết quả: " + response.body());
        } else if (status >= 300 && status < 400) {
            System.out.println("Location: " + response.headers()
                    .firstValue("Location").orElse("(không có)"));
        } else {
            System.out.println("HTTP error body: " + response.body());
        }
    }
}
```

Đây là ví dụ **quan sát response**, chưa phải client production. Nó tắt auto-redirect để thấy status `3xx`; các status `1xx` trung gian được HTTP client xử lý theo giao thức. Trong ứng dụng thực tế, cần thêm timeout, xử lý `IOException`/`InterruptedException`, giới hạn kích thước body, kiểm tra `Content-Type` trước khi parse JSON và chính sách retry/caching phù hợp.

## 8. Quy trình đọc response nhất quán

Khi debug giao tiếp client–server, có thể thực hiện theo thứ tự:

1. **Xác định có HTTP response hay chỉ có lỗi truyền tải.** Nếu không nhận được response, chưa có status code để giải nghĩa.
2. **Đối chiếu request.** Ghi nhận method, URL, `Accept`, `Content-Type` và các điều kiện `If-*`; cùng mã status có thể mang ý nghĩa khác khi method khác.
3. **Đọc chính xác mã trạng thái.** Phân biệt `201` với `202`, `204` với `200`, `304` với redirect và `401` với `403`.
4. **Xem các header điều khiển.** `Location` cho redirect/tạo tài nguyên, `Retry-After` cho retry, `ETag`/`Vary`/`Cache-Control` cho cache, `WWW-Authenticate` cho xác thực.
5. **Quyết định có body hay không.** Tôn trọng quy tắc của `HEAD`, `1xx`, `204`, `205` và `304`; không cố parse body rỗng như JSON.
6. **Giải mã và kiểm tra nội dung.** Dựa vào `Content-Encoding`, `Content-Type` và độ toàn vẹn của dữ liệu; không xem body lỗi như luôn có cùng schema với body thành công.
7. **Chọn hành động kế tiếp.** Hiển thị dữ liệu, theo redirect có kiểm soát, dùng lại cache, sửa request, yêu cầu xác thực hoặc retry có giới hạn.

**Nguyên tắc cốt lõi:** status code thông báo **kết quả theo ngữ nghĩa HTTP**; response headers quy định **cách diễn giải và xử lý**; body mang **nội dung khi có**. Chỉ khi đọc cả ba trong bối cảnh request và điều kiện kết nối, client mới xử lý đúng cache, redirect, thương lượng nội dung và lỗi truyền tải.
