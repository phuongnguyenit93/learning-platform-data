# HTTP là gì và vai trò trong tích hợp giữa các hệ thống

## 1. Bức tranh tổng thể: HTTP giải quyết bài toán gì?

Giả sử ứng dụng bán hàng cần lấy giá sản phẩm từ hệ thống quản lý danh mục, gửi đơn hàng tới dịch vụ xử lý đơn và tra cứu trạng thái giao hàng từ đối tác vận chuyển. Các hệ thống có thể được viết bằng ngôn ngữ khác nhau, chạy trên máy khác nhau và do các nhóm khác nhau vận hành. Chúng cần một cách giao tiếp mà cả hai phía đều hiểu.

**HTTP (Hypertext Transfer Protocol)** là giao thức ở tầng ứng dụng quy định cách một **client** gửi *request* (yêu cầu) và một **server** trả *response* (phản hồi). HTTP ban đầu phục vụ việc tải tài liệu web, nhưng hiện là nền tảng phổ biến để xây dựng API, giao tiếp giữa các dịch vụ và tích hợp hệ thống.

Trong một lần trao đổi HTTP, hai phía thống nhất các thông tin cốt lõi:

- **Đến đâu?** URL xác định tài nguyên hoặc điểm cuối API.
- **Muốn làm gì?** Method như `GET`, `POST`, `PUT`, `PATCH`, `DELETE` mô tả ý định.
- **Trao đổi dữ liệu dưới dạng nào?** Header mô tả ngữ cảnh và định dạng; body (nếu có) mang nội dung.
- **Kết quả ra sao?** Status code cho biết nhóm kết quả; response header và body cung cấp thông tin chi tiết.

HTTP là một **giao thức trao đổi thông điệp**, không đồng nghĩa với JSON, REST hay một ngôn ngữ lập trình cụ thể. HTTP có thể chở HTML, JSON, ảnh, tệp nhị phân hoặc dữ liệu truyền liên tục. REST là một kiểu thiết kế API thường sử dụng HTTP; cũng có các API dùng GraphQL, RPC hoặc cách tổ chức riêng trên HTTP.

### HTTP đứng ở đâu trong hệ thống tích hợp?

```mermaid
sequenceDiagram
    autonumber
    participant A as Ứng dụng bán hàng (client)
    participant G as API Gateway / Reverse Proxy
    participant B as Dịch vụ đơn hàng (server)
    A->>G: POST /v1/orders qua HTTPS
    G->>B: Chuyển tiếp request
    B-->>G: 201 Created + dữ liệu đơn hàng
    G-->>A: 201 Created + dữ liệu đơn hàng
```

Ở đây, ứng dụng bán hàng đóng vai trò client đối với API đơn hàng. Trong một luồng xử lý khác, chính dịch vụ đơn hàng có thể trở thành **client** khi gọi API kho. Vai trò client/server được xác định theo **từng lượt giao tiếp**, không cố định cho cả một ứng dụng. Gateway, proxy và load balancer có thể đứng giữa, nhưng hai đầu vẫn tuân theo ngữ nghĩa HTTP.

## 2. Một vòng đời request–response

Khi client gọi `https://api.example.com/v1/orders`, hành trình khái quát là:

1. **Xác định đích:** client phân tích URL, có thể tra DNS để tìm địa chỉ IP của tên miền. DNS là bước hỗ trợ kết nối, không phải một phần của thông điệp HTTP.
2. **Thiết lập hoặc tái sử dụng kết nối:** HTTPS thiết lập kênh bảo mật bằng TLS (trên TCP với HTTP/1.1 và HTTP/2; với HTTP/3, TLS tích hợp trong QUIC). Kết nối sẵn có có thể được dùng lại.
3. **Gửi request:** client truyền method, đích yêu cầu, header và body nếu cần.
4. **Xử lý:** server hoặc các thành phần trung gian xác thực, định tuyến, đọc dữ liệu, thực hiện nghiệp vụ và tạo phản hồi.
5. **Nhận response:** client đọc status, header và body, sau đó quyết định hiển thị dữ liệu, tiếp tục quy trình hay xử lý lỗi.

Một giao dịch HTTP có thể đi qua nhiều máy và nhiều thành phần trung gian. Thời gian chờ có thể phát sinh ở DNS, kết nối, TLS, mạng, gateway, cơ sở dữ liệu hoặc chính logic nghiệp vụ. Vì thế, “API chậm” chưa đủ để kết luận server xử lý chậm.

### Ví dụ thông điệp HTTP/1.1

Request tạo đơn hàng (địa chỉ, mã hàng và dữ liệu đều là **minh họa**, không phải API có thật):

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access-token>
Content-Length: 30

{"sku":"BOOK-42","quantity":2}
```

Response tương ứng:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_123
Cache-Control: no-store
Content-Length: 64

{"id":"ord_123","sku":"BOOK-42","quantity":2,"status":"created"}
```

Trong biểu diễn HTTP/1.1 này, **dòng đầu** là request line hoặc status line; tiếp theo là các header, một dòng trống, rồi đến body nếu có. Trên đường truyền, cú pháp thông điệp HTTP/2 và HTTP/3 khác HTTP/1.1 (dùng frame nhị phân và pseudo-header); các ví dụ dạng văn bản vẫn hữu ích để hiểu **ngữ nghĩa** chung.

Đọc ví dụ theo thứ tự:

| Thành phần | Ý nghĩa trong ví dụ |
|---|---|
| `POST` | Đề nghị server xử lý việc tạo đơn hàng. |
| `/v1/orders` và `Host` | Xác định tài nguyên đích trong phạm vi máy chủ. |
| `Content-Type: application/json` | Body request chứa JSON. |
| `Accept: application/json` | Client muốn nhận representation dạng JSON. |
| `Authorization: Bearer ...` | Truyền thông tin xác thực theo hợp đồng bảo mật của API. |
| `201 Created` | Server thông báo đã tạo tài nguyên. |
| `Location` | Cung cấp URI của đơn hàng vừa tạo (ở đây là đường dẫn tương đối). |
| Body response | Trả về dữ liệu để client sử dụng ở bước tiếp theo. |

Header thực tế có thể còn có `Date`, `Content-Length`, `Transfer-Encoding`, `traceparent` và các trường khác tùy phiên bản HTTP, server và hạ tầng. **Không phải request hoặc response nào cũng có body**; ví dụ `HEAD`, `204 No Content` và `304 Not Modified` không mang nội dung phản hồi theo cách một response `200 OK` thông thường.

## 3. URL, method và tài nguyên

### URL nói cho client biết đang liên hệ với đâu

Xét URL:

```text
https://api.example.com:443/v1/products/42?currency=VND#details
```

- **Scheme** `https` chỉ định sử dụng HTTP qua kênh bảo mật; `http` là giao tiếp HTTP không có lớp bảo vệ TLS.
- **Host/port** xác định nơi kết nối (với HTTPS, cổng mặc định thường là `443`; HTTP thường là `80`).
- **Path** giúp xác định tài nguyên, như sản phẩm `42`.
- **Query** truyền tham số, như tiền tệ cần hiển thị. Query là một phần đích request và thường xuất hiện trong log, lịch sử, cache key; tránh đặt mật khẩu hoặc token bí mật ở đây.
- **Fragment** `#details` được xử lý ở phía client, **không được gửi trong HTTP request** đến server.

URL xác định đích; **method** mới diễn đạt thao tác được yêu cầu. Cùng một path có thể hỗ trợ các method khác nhau.

### Method mang ngữ nghĩa, không chỉ là tên thao tác

| Method | Công dụng thường gặp | Safe? | Idempotent? |
|---|---|---|---|
| `GET` | Đọc biểu diễn tài nguyên. | Có | Có |
| `HEAD` | Lấy metadata tương tự `GET` nhưng không có response body. | Có | Có |
| `POST` | Gửi dữ liệu để tài nguyên đích xử lý; thường dùng để tạo mới. | Không | Không được bảo đảm |
| `PUT` | Tạo hoặc thay thế trạng thái tài nguyên tại URI xác định. | Không | Có |
| `PATCH` | Áp dụng thay đổi một phần. | Không | Không được bảo đảm |
| `DELETE` | Yêu cầu xóa tài nguyên. | Không | Có |
| `OPTIONS` | Hỏi các lựa chọn giao tiếp của tài nguyên; có thể dùng trong CORS preflight. | Có | Có |

**Safe** nghĩa là method không nhằm yêu cầu server thay đổi trạng thái có ý nghĩa đối với người dùng (việc ghi log hoặc đếm truy cập vẫn có thể diễn ra). **Idempotent** nghĩa là *ý định tác động* của việc gửi cùng một yêu cầu nhiều lần tương đương gửi một lần; không có nghĩa mọi response phải có status giống nhau. Chẳng hạn, `DELETE` lần đầu có thể trả `204`, lần sau trả `404`, nhưng tài nguyên vẫn ở trạng thái đã bị xóa.

Ngữ nghĩa này đặc biệt quan trọng khi client bị timeout và cân nhắc gửi lại. Lặp `POST` tạo đơn không có cơ chế kiểm soát có thể tạo **hai đơn hàng**. Một số API hỗ trợ khóa chống lặp (`Idempotency-Key`); chỉ sử dụng khi hợp đồng API định nghĩa rõ cách server xử lý khóa đó.

## 4. Status code: kết quả HTTP khác kết quả nghiệp vụ

Status code có ba chữ số, nhóm theo chữ số đầu:

| Nhóm | Diễn giải | Ví dụ cần nhớ |
|---|---|---|
| `1xx` | Thông tin tạm thời trong quá trình trao đổi. | `100 Continue` |
| `2xx` | Request được xử lý thành công theo ngữ nghĩa HTTP. | `200 OK`, `201 Created`, `202 Accepted`, `204 No Content` |
| `3xx` | Chuyển hướng hoặc dùng bản đã lưu phù hợp. | `301`, `302`, `303`, `304`, `307`, `308` |
| `4xx` | Có vấn đề với request hoặc điều kiện phía client. | `400`, `401`, `403`, `404`, `409`, `415`, `422`, `429` |
| `5xx` | Server hoặc thành phần trung gian không xử lý được request hợp lệ. | `500`, `502`, `503`, `504` |

Những mã thường bị nhầm khi tích hợp:

- `200 OK`: thành công, thường có body; `201 Created`: đã tạo tài nguyên; `202 Accepted`: đã chấp nhận xử lý nhưng **chưa cam kết hoàn tất**; `204 No Content`: thành công nhưng không có response body.
- `400 Bad Request`: cú pháp hoặc định dạng request không hợp lệ; `401 Unauthorized`: thiếu hoặc sai thông tin xác thực; `403 Forbidden`: server hiểu yêu cầu nhưng từ chối quyền truy cập; `404 Not Found`: không tìm thấy tài nguyên; `405 Method Not Allowed`: method không được hỗ trợ cho tài nguyên.
- `409 Conflict`: xung đột với trạng thái hiện tại, ví dụ sản phẩm đã được đặt chỗ; `415 Unsupported Media Type`: không chấp nhận định dạng body gửi lên; `422 Unprocessable Content`: cú pháp hợp lệ nhưng nội dung không thể xử lý; `429 Too Many Requests`: vượt giới hạn tần suất.
- `500 Internal Server Error`: lỗi phía server; `502 Bad Gateway`: gateway nhận phản hồi không hợp lệ từ upstream; `503 Service Unavailable`: tạm không sẵn sàng; `504 Gateway Timeout`: gateway chờ upstream quá lâu.

**Status HTTP và kết quả nghiệp vụ không luôn đồng nhất.** Một request `202 Accepted` có thể khởi động tác vụ chạy nền; client cần hỏi trạng thái qua endpoint khác. Ngoài ra, một API thiết kế kém có thể trả `200` kèm `{"success":false}`: khi đó phải đọc **hợp đồng API**, không đoán thành công chỉ từ body hay status riêng lẻ. Với API mới, nên dùng status đúng ngữ nghĩa và định dạng lỗi nhất quán.

Quan trọng hơn: khi DNS thất bại, TLS handshake hỏng hoặc kết nối bị ngắt trước khi nhận response, client có thể **không nhận được status HTTP nào**. “Connection timed out” ở phía client không phải là một status `504` trừ khi gateway đã thực sự gửi response `504`.

## 5. Header và body: dữ liệu được diễn đạt như thế nào?

Header là metadata của thông điệp, được dùng cho định dạng dữ liệu, xác thực, cache, điều phối và chẩn đoán.

| Header | Vai trò điển hình |
|---|---|
| `Content-Type` | Kiểu media của **body đang gửi**, như `application/json`, `text/plain; charset=utf-8`. |
| `Accept` | Các kiểu media client **muốn nhận**, ví dụ `application/json`. |
| `Accept-Language` / `Content-Language` | Ngôn ngữ ưu tiên / ngôn ngữ nội dung được trả về. |
| `Accept-Encoding` / `Content-Encoding` | Cách nén client chấp nhận / cách mã hóa nội dung phản hồi (như `gzip`, `br`). |
| `Authorization` | Thông tin xác thực để gọi API theo cơ chế đã thống nhất. |
| `Cache-Control`, `ETag`, `If-None-Match` | Chính sách cache và xác thực lại bản đã lưu. |
| `Location` | URI tài nguyên mới tạo hoặc địa chỉ chuyển hướng. |
| `Retry-After` | Gợi ý thời điểm thử lại, thường gặp ở một số phản hồi `429` hoặc `503`. |
| `traceparent` hoặc request ID riêng | Liên kết log/trace của một lời gọi qua nhiều dịch vụ. |

Body chứa nội dung thực tế: JSON phổ biến với REST API nhưng HTTP cũng truyền XML, HTML, ảnh, file, `multipart/form-data` hoặc các luồng dữ liệu khác. `Content-Type` mô tả **body hiện có**, còn `Accept` mô tả **kỳ vọng về response**. Hai giá trị này có thể khác nhau; ví dụ client gửi ảnh `image/png` và nhận JSON chứa kết quả nhận dạng.

### Content negotiation: chọn representation phù hợp

Client có thể yêu cầu:

```http
GET /v1/reports/7 HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br
```

Server có thể trả JSON tiếng Việt và nén dữ liệu nếu được hỗ trợ. Khi tài nguyên có nhiều representation, server nên trả `Vary` phù hợp (ví dụ `Vary: Accept, Accept-Language`) để cache không dùng nhầm phiên bản cho client khác. Nếu không thể đáp ứng kiểu response được yêu cầu, server có thể trả `406 Not Acceptable`; nếu **body gửi lên** sai kiểu, trường hợp điển hình là `415 Unsupported Media Type`.

## 6. Cache và redirect ảnh hưởng trực tiếp đến tích hợp

### Cache: không phải lúc nào response cũng được tạo mới

Cache có thể nằm ở trình duyệt, ứng dụng, CDN hoặc proxy trung gian. Với dữ liệu thích hợp, cache giúp giảm độ trễ và tải cho server; nhưng chính sách sai có thể khiến client thấy dữ liệu cũ hoặc vô tình lưu nội dung nhạy cảm.

Ví dụ phản hồi cho phép lưu trong 60 giây và kèm định danh phiên bản:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-42-v3"

{"id":42,"price":250000}
```

Khi cần kiểm tra bản đã lưu còn mới hay không, client/cache có thể gửi:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.com
If-None-Match: "product-42-v3"
```

Nếu tài nguyên chưa thay đổi, server có thể trả `304 Not Modified` **không có body**, để client dùng lại nội dung đã cache. `Cache-Control: no-store` yêu cầu không lưu response; `no-cache` có nghĩa bản lưu phải được **xác thực lại trước khi tái sử dụng**, không phải “cấm lưu”. Với dữ liệu cá nhân, cần cân nhắc `private` và `no-store` theo mức độ nhạy cảm. Không mặc định rằng mọi `POST` hay dữ liệu có token sẽ được cache như một `GET` công khai.

### Redirect: status 3xx có thể làm thay đổi hành trình

Server có thể gửi `Location` để hướng client đến URI khác:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.example.com/v2/orders
```

Các mã dễ phân biệt:

| Status | Ý nghĩa chính | Ảnh hưởng đến method |
|---|---|---|
| `301 Moved Permanently`, `308 Permanent Redirect` | Chuyển lâu dài. | `308` giữ nguyên method và body; với `301`, một số client lịch sử có thể đổi `POST` thành `GET`. |
| `302 Found`, `307 Temporary Redirect` | Chuyển tạm thời. | `307` giữ nguyên method và body; với `302`, một số client lịch sử có thể đổi `POST` thành `GET`. |
| `303 See Other` | Chỉ đến tài nguyên xem kết quả, thường sau `POST`. | Client dùng `GET` (hoặc `HEAD` nếu request trước là `HEAD`) để lấy URI mới. |
| `304 Not Modified` | Bản cache được xác thực là còn dùng được. | **Không** phải redirect tới một URL mới. |

Đối với API ghi dữ liệu, client phải biết thư viện HTTP có tự đi theo redirect không, có giữ method/body không và có chuyển tiếp header chứa thông tin xác thực đến đích mới hay không. Không tự động gửi lại credential đến một host khác khi chưa kiểm tra độ tin cậy.

## 7. HTTP/1.1, HTTP/2 và HTTP/3 có gì khác?

**Ngữ nghĩa** của method, status và phần lớn header vẫn nhất quán giữa các phiên bản; sự khác biệt quan trọng nằm ở cách biểu diễn thông điệp và cách truyền tải.

| Phiên bản | Truyền tải | Đặc điểm nổi bật |
|---|---|---|
| **HTTP/1.1** | Thường trên TCP, thêm TLS khi dùng HTTPS. | Thông điệp dạng văn bản; kết nối có thể tái sử dụng; nhiều request trên một kết nối thường phải xử lý tuần tự trong thực tế. |
| **HTTP/2** | TCP; thường kết hợp TLS trên web công khai. | Frame nhị phân, nén header, nhiều stream được ghép trên một kết nối (multiplexing). Vẫn chịu ảnh hưởng khi mất gói ở tầng TCP. |
| **HTTP/3** | QUIC trên UDP, có TLS 1.3 tích hợp. | Multiplexing ở tầng QUIC; giảm tác động chặn giữa các stream khi mất gói, có cải tiến về thiết lập và di chuyển kết nối. |

**HTTPS** nghĩa là HTTP được bảo vệ bằng mã hóa và xác thực qua TLS/QUIC; đây không phải một method hoặc phiên bản HTTP mới. Dù dùng HTTPS, backend vẫn cần kiểm tra danh tính, quyền truy cập, dữ liệu đầu vào và cách bảo vệ thông tin nhạy cảm. Nếu TLS kết thúc ở gateway hoặc reverse proxy thì các chặng phía sau cũng phải có biện pháp bảo vệ phù hợp.

Với tích hợp API, thường để HTTP client và server thương lượng phiên bản được hỗ trợ. Điều quan trọng nhất với người viết ứng dụng là dùng đúng URL, method, header, xử lý status, timeout và chính sách retry; không nên gắn logic nghiệp vụ vào chi tiết frame của HTTP/2 hay HTTP/3.

## 8. Khi request lỗi: tách lỗi HTTP, lỗi mạng và lỗi nghiệp vụ

Một hệ thống tích hợp cần phân biệt **server đã trả HTTP response** hay **request chưa nhận được response**.

| Hiện tượng | Ví dụ | Hướng xử lý |
|---|---|---|
| Lỗi trước khi có response | DNS không phân giải được, TLS certificate không hợp lệ, lỗi kết nối, timeout phía client. | Kiểm tra DNS, endpoint, chứng chỉ, firewall, mạng và timeout; có thể chưa biết server đã xử lý request hay chưa. |
| Response `4xx` | `400`, `401`, `403`, `404`, `409`, `422`. | Sửa request/quyền hoặc xử lý xung đột nghiệp vụ; thường không retry y hệt một cách vô hạn. |
| Response `429` | Bị giới hạn tần suất. | Tôn trọng `Retry-After` nếu có, giới hạn tốc độ gọi và dùng backoff. |
| Response `5xx` | `500`, `502`, `503`, `504`. | Ghi nhận lỗi phía dịch vụ hoặc gateway, cân nhắc retry có kiểm soát nếu thao tác an toàn. |
| Response `2xx` nhưng dữ liệu không như mong đợi | Thiếu trường theo hợp đồng, trạng thái nghiệp vụ không hợp lệ. | Kiểm tra schema/hợp đồng API, log và trạng thái nghiệp vụ; không chỉ dựa vào status. |

### Timeout và retry là bài toán về tính đúng đắn

Giả sử client gửi `POST /v1/orders`, server tạo đơn thành công nhưng response bị mất trên đường truyền. Client chỉ thấy timeout; gửi lại `POST` một cách mù quáng có thể tạo đơn thứ hai.

Để xử lý đáng tin cậy:

1. Đặt timeout hợp lý cho kết nối và cho việc chờ phản hồi; phân biệt timeout của client với `504` do gateway trả.
2. Chỉ tự động retry với thao tác có ngữ nghĩa an toàn cho việc lặp, hoặc đã có cơ chế khử trùng lặp được server xác nhận. Dùng exponential backoff kèm jitter và giới hạn số lần thử.
3. Với thao tác tạo/thu tiền/đặt hàng, dùng mã yêu cầu hoặc idempotency key theo hợp đồng API; nếu kết quả chưa rõ, ưu tiên **tra cứu trạng thái giao dịch** trước khi thực hiện lại.
4. Ghi request ID, method, endpoint đã loại bỏ dữ liệu nhạy cảm, status, latency và mã lỗi; đối chiếu log/trace của cả hai phía.

Một lưu ý khi tích hợp với ứng dụng web: **CORS** là cơ chế trình duyệt kiểm soát việc trang web đọc response từ origin khác; một request bị trình duyệt chặn bởi CORS có thể vẫn đã đi đến server. Gọi API giữa hai backend thường không chịu cơ chế CORS của trình duyệt, dù vẫn phải xác thực và phân quyền bình thường.

## 9. Thực hành đọc một lượt gọi API

Công cụ dòng lệnh `curl` cho phép xem response và header (các URL sau là ví dụ giả định, cần thay bằng endpoint thực tế khi thử):

```bash
# Xem status, response headers và body.
curl -i 'https://api.example.com/v1/products/42' \
  -H 'Accept: application/json'

# Xem thêm chi tiết kết nối và quá trình gửi/nhận.
curl -v 'https://api.example.com/v1/products/42'

# Gửi JSON để tạo tài nguyên.
curl -i 'https://api.example.com/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"sku":"BOOK-42","quantity":2}'
```

`curl --data` mặc định dùng `POST`. Trong thực tế, API có thể yêu cầu token xác thực và header riêng. Khi chia sẻ output `curl -v` hoặc log, cần **ẩn token, cookie và thông tin cá nhân** trước khi gửi cho người khác.

Khi phân tích một lần gọi, tự hỏi theo thứ tự:

1. URL, path và query có trỏ đúng tài nguyên không? Method có đúng ngữ nghĩa không?
2. Client đã gửi `Content-Type` đúng với body chưa? `Accept` có phù hợp kiểu dữ liệu cần nhận không?
3. Có nhận được status HTTP không? Nếu có, thuộc nhóm nào và response body/header nói gì?
4. Có redirect, cache, gateway, timeout hay retry làm thay đổi kết quả nhìn thấy không?
5. Nếu request ghi dữ liệu bị mất response, có cách tra cứu kết quả hoặc chống tạo trùng không?

## 10. Từ HTTP đến thiết kế tích hợp đáng tin cậy

Một hợp đồng HTTP tốt mô tả cụ thể **endpoint, method, schema request/response, status code, lỗi, xác thực, giới hạn tốc độ, timeout, retry và cơ chế chống lặp**. Đó là nền tảng để hai hệ thống phát triển độc lập nhưng vẫn tương tác nhất quán.

Ví dụ với dịch vụ đơn hàng và kho:

- `GET /v1/products/42` đọc dữ liệu sản phẩm; kết quả có thể hỗ trợ cache nếu không nhạy cảm và chính sách cho phép.
- `POST /v1/reservations` yêu cầu giữ hàng; cần định nghĩa xử lý khi hết hàng (`409` chẳng hạn), retry và chống trùng đặt chỗ.
- `GET /v1/reservations/{id}` cho phép tra cứu trạng thái khi một `POST` đã được chấp nhận nhưng client không nhận được kết quả cuối.
- `429` và `503` báo cho client cần điều tiết tốc độ hoặc xử lý gián đoạn tạm thời, thay vì liên tục gửi yêu cầu dồn dập.

HTTP rất phù hợp với tương tác client–server và API đồng bộ, nhưng một request–response không tự bảo đảm giao dịch xuyên nhiều hệ thống, việc giao thông điệp đúng một lần hay xử lý tác vụ dài hạn. Những yêu cầu đó có thể cần thêm idempotency, hàng đợi, webhook, sự kiện hoặc cơ chế bù trừ nghiệp vụ. HTTP cũng có thể dùng cho streaming và các kiểu tương tác khác; không nên đồng nhất HTTP với việc *luôn luôn* trả JSON ngay lập tức.

**Điểm cần ghi nhớ:** hiểu HTTP là hiểu đầy đủ hành trình **URL → method → request headers/body → kết nối và trung gian → status → response headers/body → quyết định xử lý tiếp**. Khi nắm được ngữ nghĩa của từng bước và phân biệt lỗi mạng với lỗi HTTP, việc tích hợp API sẽ dễ kiểm tra, dễ khắc phục và an toàn hơn.
