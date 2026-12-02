# Bên gửi yêu cầu (client), bên phục vụ (server) và thông điệp HTTP

## 1. Bức tranh tổng thể: ai hỏi, ai trả lời, họ thống nhất điều gì?

Khi một người mở trang sản phẩm, trình duyệt cần lấy dữ liệu từ hệ thống bán hàng. Khi người đó bấm “Đặt mua”, ứng dụng cần gửi thông tin đơn hàng và nhận kết quả. Nếu mỗi bên tự tạo một định dạng giao tiếp riêng, tích hợp sẽ khó kiểm thử, khó thay thế và khó chẩn đoán khi xảy ra lỗi.

**HTTP (Hypertext Transfer Protocol)** cung cấp một quy ước trao đổi ở tầng ứng dụng: **client** chủ động gửi **request** đến **server**, rồi server gửi lại **response** gắn với request đó. HTTP định nghĩa ngữ nghĩa của phương thức, đích yêu cầu, trạng thái, các trường metadata và nội dung thông điệp. Với HTTPS, dữ liệu giao tiếp còn được bảo vệ bằng TLS/QUIC.

Hai vai trò quan trọng:

| Vai trò | Trách nhiệm trong một lượt gọi HTTP | Ví dụ |
|---|---|---|
| **Client (bên gửi yêu cầu)** | Chọn đích, method, header, body nếu cần; gửi request; nhận và diễn giải response; xử lý timeout hoặc lỗi kết nối. | Trình duyệt, ứng dụng di động, HTTP client trong Java, một backend gọi API khác. |
| **Server (bên phục vụ)** | Lắng nghe và nhận request; kiểm tra, định tuyến, thực thi hành động phù hợp; trả status, header và body nếu có. | Web server, REST API, gateway nhận request bên ngoài, microservice nhận lời gọi nội bộ. |

Điều cần nhớ: **client và server là vai trò của một tương tác**, không phải “thiết bị cá nhân” và “máy tính lớn”. Một dịch vụ vừa là server đối với ứng dụng di động vừa là client khi chính nó gọi dịch vụ kho. HTTP cũng không đòi hỏi client và server viết cùng ngôn ngữ lập trình.

> Một request thường là “Tôi muốn gì ở tài nguyên nào, kèm điều kiện gì?”. Một response là “Server xử lý yêu cầu ấy ra sao và đang trả về điều gì?”. Toàn bộ hai thông điệp phải được đọc cùng ngữ nghĩa HTTP, không chỉ nhìn JSON body.

## 2. Vai trò có thể thay đổi trong cùng một luồng nghiệp vụ

Giả sử ứng dụng bán hàng hỏi API đơn hàng, API đơn hàng tiếp tục hỏi API kho:

```mermaid
sequenceDiagram
    autonumber
    participant B as Trình duyệt
    participant G as API Gateway
    participant O as Dịch vụ đơn hàng
    participant I as Dịch vụ kho
    B->>G: POST /orders
    G->>O: Chuyển tiếp yêu cầu
    O->>I: GET /inventory/P-42
    I-->>O: 200 OK + tồn kho
    O-->>G: 201 Created + đơn hàng
    G-->>B: 201 Created + đơn hàng
```

Trong chuỗi này:

1. **Trình duyệt là client** của gateway.
2. **Gateway là server** đối với trình duyệt nhưng cũng có thể đóng vai **client** khi chuyển request sang dịch vụ đơn hàng.
3. **Dịch vụ đơn hàng là server** của lượt gọi từ gateway, đồng thời là **client** của API kho.
4. **Dịch vụ kho là server** của request đọc tồn kho.

Mỗi mũi tên có request/response riêng. Các trạng thái HTTP thuộc về **lượt gọi tương ứng**: API kho trả `200` không tự bảo đảm API đơn hàng sẽ trả `201`; nghiệp vụ tạo đơn còn cần kiểm tra và ghi dữ liệu. Một request của người dùng có thể làm phát sinh nhiều request phụ, dẫn đến nhiều nguồn độ trễ và lỗi.

Các hệ thống còn có thể được sắp xếp khác: trình duyệt gọi thẳng một API, load balancer phân phối sang nhiều instance, hay CDN trả nội dung đã cache. Cách tổ chức không làm thay đổi nguyên tắc client khởi xướng request và bên nhận tạo response.

## 3. Thông điệp HTTP gồm những thành phần nào?

Một cặp thông điệp HTTP có thể được hiểu theo sơ đồ:

```mermaid
flowchart LR
    C[Client] -->|Request: method + target + headers + body tùy chọn| S[Server]
    S -->|Response: status + headers + body tùy chọn| C
```

| Thành phần | Trong request | Trong response |
|---|---|---|
| **Thông tin điều khiển** | Method và request target; ví dụ `GET /v1/products/P-42`. | Status code; ví dụ `200 OK`. |
| **Header fields** | Metadata về đích, định dạng gửi/nhận, quyền, điều kiện cache, nội dung. | Metadata về kiểu dữ liệu trả, vị trí tài nguyên, chính sách cache, retry... |
| **Body** | Dữ liệu gửi lên nếu thao tác cần, ví dụ JSON tạo đơn. | Biểu diễn tài nguyên hoặc chi tiết lỗi nếu phản hồi có body. |

Trong dạng văn bản dễ đọc của **HTTP/1.1**, request bắt đầu bằng một *request line*, response bắt đầu bằng một *status line*. Phía sau là các header, một dòng trống đánh dấu hết phần header, rồi đến body (nếu có). Dấu xuống dòng theo giao thức HTTP/1.1 là **CRLF** (`\r\n`), và thứ tự các dòng trong ví dụ là thứ tự logic trên dây truyền.

```text
REQUEST                         RESPONSE
METHOD target HTTP/1.1           HTTP/1.1 status reason
Header-Name: value              Header-Name: value
Header-Name: value              Header-Name: value
                                  
[optional request body]         [optional response body]
```

**Không nhầm dạng minh họa này với byte truyền của mọi phiên bản.** HTTP/2 và HTTP/3 biểu diễn các trường điều khiển bằng pseudo-header và dùng frame nhị phân, nhưng vẫn giữ ngữ nghĩa method, status, header và nội dung. Một số dòng như `Host` hoặc `HTTP/1.1 200 OK` được trình bày ở đây chủ yếu để người học dễ quan sát.

### Một thông điệp không luôn có body

- `GET` thường không mang request body; nội dung của request `GET` không có ngữ nghĩa chung được định nghĩa, nên nhiều hệ thống không hỗ trợ body ở `GET`.
- `POST`, `PUT`, `PATCH` thường có body, nhưng sự hiện diện và schema phụ thuộc hợp đồng API.
- Response của `HEAD` không có body; `204 No Content` và `304 Not Modified` cũng không mang response content theo ngữ nghĩa HTTP.
- Response `200 OK` cho một request `GET` thường có body, nhưng client vẫn phải tuân thủ status và framing thực nhận.

## 4. Đọc một request GET đầy đủ

Giả sử client muốn đọc tồn kho của sản phẩm `P-42`. Địa chỉ URL đầy đủ:

```text
https://api.shop.example/v1/products/P-42?view=inventory
```

Phân tích URL:

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Scheme | `https` | Cách truy cập tài nguyên qua HTTP được bảo vệ. |
| Host | `api.shop.example` | Tên máy chủ dịch vụ hoặc gateway. |
| Port | Ngầm định `443` | Cổng mặc định của HTTPS nếu không chỉ rõ. |
| Path | `/v1/products/P-42` | Tài nguyên sản phẩm theo thiết kế API. |
| Query | `view=inventory` | Tham số bổ sung cho representation muốn đọc. |

Nếu URL có fragment `#stock`, fragment **không được gửi trong request HTTP**; đó là phần do client xử lý. Query có thể xuất hiện ở log và lịch sử truy cập, vì vậy không dùng query để truyền token bí mật.

Request minh họa:

```http
GET /v1/products/P-42?view=inventory HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Language: vi
Authorization: Bearer <access-token>

```

Ý nghĩa từng phần:

1. `GET` là method: đọc representation của tài nguyên, không yêu cầu thay đổi trạng thái nghiệp vụ.
2. `/v1/products/P-42?view=inventory` là request target dạng *origin-form* thường thấy khi client gửi trực tiếp đến origin server.
3. `HTTP/1.1` là phiên bản được biểu diễn trong request line.
4. `Host` xác định tên host đích trong HTTP/1.1.
5. `Accept` nói client muốn **nhận** nội dung dạng JSON; `Accept-Language` bày tỏ ngôn ngữ ưu tiên.
6. `Authorization` mang credential theo cơ chế bảo mật của API giả định. Nó không tự chứng minh client được cấp mọi quyền; server vẫn phải xác thực và phân quyền.
7. Dòng trống kết thúc phần header; request này **không có body**.

Với `GET`, HTTP xác định method là **safe** và **idempotent**. Safe nghĩa là client không có ý định yêu cầu tác động nghiệp vụ, dù server vẫn có thể ghi log/thống kê. Idempotent nghĩa là lặp lại cùng ý định sẽ có tác động mong muốn tương đương gửi một lần; dữ liệu trả về vẫn có thể thay đổi do thế giới bên ngoài.

### URL và request target không luôn trùng nhau

URL `https://api.shop.example/...` được client dùng để chọn kết nối và đích. Nhưng request line ví dụ chỉ ghi **path + query**, còn host nằm trong header `Host`. Khi gửi qua forward proxy hoặc khi dùng method `CONNECT`, dạng request target có thể khác. HTTP/2 và HTTP/3 lại dùng pseudo-header như `:method`, `:scheme`, `:authority` và `:path` để thể hiện những thông tin tương ứng.

## 5. Đọc response cho GET: status, header và JSON

Giả sử server xử lý thành công:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "p42-v5"
Content-Length: 45

{"id":"P-42","name":"Notebook","available":5}
```

Body JSON minh họa chứa toàn ký tự ASCII, dài **45 byte UTF-8**, nên `Content-Length: 45` tương ứng với payload này. Nếu body chứa ký tự Unicode nhiều byte như tiếng Việt có dấu, không được nhầm số **ký tự** với số **byte**. Trong giao thức thực tế, cách đóng khung nội dung còn phụ thuộc phiên bản và cách truyền; không phải response nào cũng bắt buộc có `Content-Length`.

| Trường | Bên đọc nên hiểu |
|---|---|
| `HTTP/1.1 200 OK` | Server trả kết quả HTTP thành công cho request đọc. |
| `Content-Type: application/json` | Body đang trả là JSON, cần parse theo schema đã thống nhất. |
| `Cache-Control: private, max-age=30` | Cache riêng tư có thể tái sử dụng response trong khoảng thời gian fresh theo chính sách cache. |
| `ETag: "p42-v5"` | Định danh phiên bản representation hỗ trợ xác thực lại cache. |
| `Content-Length: 45` | Kích thước content được truyền trong ví dụ HTTP/1.1 là 45 byte. |
| `available: 5` | Giá trị tồn khả dụng từ representation đã trả; chưa phải cam kết giữ hàng. |

Client không nên đánh đồng response `200` với “mọi thứ trong nghiệp vụ đã hoàn tất”. `200` chỉ khẳng định request được xử lý thành công theo ngữ nghĩa HTTP; nội dung có đúng schema hay phản ánh trạng thái nghiệp vụ kỳ vọng phải được kiểm tra thêm.

Một client được lập trình đúng sẽ đọc **status trước**, xem header cần thiết, rồi quyết định cách đọc body. Chẳng hạn response `204 No Content` không nên bị ép parse JSON. Response `304 Not Modified` cần xử lý cùng bản đã cache thay vì cố đọc một body mới.

## 6. POST: client gửi body để server thay đổi trạng thái

Giả sử người dùng muốn đặt mua hai sản phẩm `P-42`. Client tạo một request mới:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access-token>
Idempotency-Key: create-order-demo-204
Content-Length: 27

{"sku":"P-42","quantity":2}
```

Body JSON trên dài **27 byte UTF-8**. Từ ví dụ ta phân biệt:

- `POST` biểu đạt yêu cầu tài nguyên đích xử lý payload; việc **tạo đơn** là quy ước của API giả định này.
- `Content-Type` là media type của **request body đang gửi**, khác `Accept` là media type client **muốn nhận ở response**.
- `Authorization` truyền credential; server phải kiểm tra quyền đặt hàng.
- `Idempotency-Key` là quy ước bổ sung **chỉ có hiệu lực khi server API hỗ trợ** cách ghi nhận và chống xử lý trùng.
- `Content-Length` giúp xác định độ dài nội dung trong ví dụ HTTP/1.1; thư viện HTTP thường tự quản lý trường đóng khung này.

Server giả định tạo đơn thành công:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/order-204
Cache-Control: no-store
Content-Length: 37

{"id":"order-204","status":"created"}
```

Response JSON dài **37 byte UTF-8**. `201 Created` báo đã tạo tài nguyên; `Location` cho biết URI của đơn mới tạo; `Cache-Control: no-store` hướng cache không lưu thông điệp phản hồi. Client có thể giữ ID để gọi `GET /v1/orders/order-204` theo quyền truy cập của mình.

Tuy vậy, status nghiệp vụ `created` không có nghĩa “đã giao” hoặc “đã thanh toán”. Nếu việc đặt hàng được xử lý nền, server có thể dùng `202 Accepted` cùng mã theo dõi tác vụ: điều đó chỉ xác nhận đã chấp nhận yêu cầu để xử lý, chưa hứa rằng kết quả cuối cùng đã thành công.

### Nếu server từ chối tạo đơn

Ví dụ, nếu tồn kho không đủ, API có thể dùng `409 Conflict` với body lỗi:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json
Cache-Control: no-store
Content-Length: 54

{"code":"OUT_OF_STOCK","message":"Insufficient stock"}
```

Body lỗi trong ví dụ dài **54 byte UTF-8**. Response có status và metadata giống về cấu trúc với response thành công, nhưng mang ý nghĩa khác. Client cần kiểm tra status và schema lỗi, sau đó thông báo cho người dùng hoặc điều chỉnh yêu cầu. Cách chọn chính xác status và định dạng lỗi phải được hai bên thống nhất trong hợp đồng API.

## 7. Header là metadata có ngữ nghĩa, không phải những chuỗi tùy ý

Header có tên và giá trị; **tên field không phân biệt chữ hoa/chữ thường** về ngữ nghĩa HTTP. Phần lớn tên header thường thấy dùng dạng `Content-Type`, nhưng `content-type` vẫn là cùng field. Trật tự header thường không có ý nghĩa riêng, ngoại trừ các quy định cụ thể về field và cách kết hợp giá trị.

| Header | Phía gửi thường dùng | Vai trò |
|---|---|---|
| `Host` / `:authority` | Request | Xác định host đích theo phiên bản HTTP. |
| `Authorization` | Request | Gửi credential cho cơ chế xác thực của API. |
| `Content-Type` | Cả hai | Mô tả media type của body trong **chính thông điệp đang gửi**. |
| `Accept` | Request | Định dạng representation mà client muốn nhận. |
| `Accept-Language` | Request | Ngôn ngữ ưu tiên của client. |
| `Content-Language` | Response (hoặc request có nội dung) | Ngôn ngữ của representation. |
| `Accept-Encoding` / `Content-Encoding` | Request / Response | Những cách mã hóa nội dung (ví dụ nén) chấp nhận được / đã áp dụng. |
| `Cache-Control`, `ETag`, `If-None-Match` | Response / request có điều kiện | Chính sách cache và xác thực lại representation. |
| `Location` | Response | URI chuyển hướng hoặc vị trí tài nguyên mới tạo, tùy status. |
| `Retry-After` | Response | Gợi ý thời gian chờ trước khi thử lại trong trường hợp thích hợp. |
| `traceparent` / request ID riêng | Thường qua cả hai chiều | Liên kết thông tin truy vết xuyên các dịch vụ. |

### Content negotiation trong thực tế

Client có thể gửi:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br

```

Server được phép lựa chọn representation phù hợp tùy năng lực. Nếu phản hồi có nhiều biến thể theo `Accept-Language`, server có thể dùng `Vary: Accept-Language` để cache biết rằng request có header khác có thể nhận body khác. Nếu định dạng response client yêu cầu không được hỗ trợ, `406 Not Acceptable` có thể phù hợp; nếu **media type request body** không được hỗ trợ, `415 Unsupported Media Type` mới là mã điển hình.

Đừng suy ra `Accept: application/json` có nghĩa request body là JSON. Request `GET` ở trên không có body; còn một `POST` có thể gửi `image/png` và muốn nhận JSON mô tả kết quả xử lý.

## 8. Status code: ngữ nghĩa của câu trả lời

Status code gồm ba chữ số; chữ số đầu xác định nhóm:

| Nhóm | Ý nghĩa | Ví dụ |
|---|---|---|
| **1xx** | Thông tin tạm thời trong quá trình trao đổi. | `100 Continue`, `103 Early Hints` |
| **2xx** | Yêu cầu được xử lý thành công theo ngữ nghĩa HTTP. | `200 OK`, `201 Created`, `202 Accepted`, `204 No Content` |
| **3xx** | Chuyển hướng hoặc phục vụ cơ chế xác thực cache. | `301`, `302`, `303`, `304`, `307`, `308` |
| **4xx** | Có vấn đề với request hoặc điều kiện phía client. | `400`, `401`, `403`, `404`, `409`, `415`, `422`, `429` |
| **5xx** | Server hoặc một thành phần trung gian không hoàn tất được xử lý. | `500`, `502`, `503`, `504` |

Một số cặp dễ nhầm:

- `401 Unauthorized` thường có nghĩa client thiếu hoặc chưa có credential hợp lệ; `403 Forbidden` nghĩa là server hiểu yêu cầu nhưng từ chối cấp quyền.
- `400 Bad Request` liên quan vấn đề ở request; `422 Unprocessable Content` có thể dùng cho nội dung đúng cú pháp nhưng không thể xử lý theo quy tắc API.
- `502 Bad Gateway` là phản hồi không hợp lệ từ upstream; `504 Gateway Timeout` là gateway chờ upstream quá lâu.
- `204 No Content` thể hiện thành công mà không có body; `304 Not Modified` nói bản cache đã lưu phù hợp với điều kiện xác thực và không mang response body.

Trong HTTP/1.1, status line có thể kèm *reason phrase* như “OK”. Ở HTTP/2 và HTTP/3, pseudo-header `:status` mang mã trạng thái; reason phrase không có trong biểu diễn thông điệp. **Client phải dựa vào mã trạng thái**, không dựa vào reason phrase có thể khác nhau giữa máy chủ.

## 9. Client–server đi qua mạng và kết nối ra sao?

Quy trình thường gặp với URL HTTPS:

```mermaid
flowchart TD
    A[Client phân tích URL] --> B[Phân giải tên miền nếu cần]
    B --> C[Chọn hoặc tạo kết nối bảo mật]
    C --> D[Truyền request]
    D --> E[Server / proxy nhận và xử lý]
    E --> F[Truyền response]
    F --> G[Client đọc status, header, body]
```

Mức giao thức và mức kết nối cần được phân biệt:

| Giao thức | Đặc điểm truyền tải | Tác động lên request–response |
|---|---|---|
| **HTTP/1.1** | Thông điệp dạng văn bản trên TCP; có TLS nếu dùng HTTPS; kết nối thường được tái sử dụng. | Nhiều request có thể dùng cùng một kết nối theo thời gian; không cần bắt tay mới cho mỗi request. |
| **HTTP/2** | Frame nhị phân trên TCP, nén header và multiplex nhiều stream; web công khai thường dùng TLS. | Nhiều request–response có thể đồng thời chạy trên các stream của cùng một kết nối. |
| **HTTP/3** | Chạy trên QUIC qua UDP, TLS 1.3 tích hợp, hỗ trợ multiplex nhiều stream. | Giảm tình trạng dữ liệu của một stream bị chặn bởi mất gói thuộc stream khác theo cơ chế TCP. |

Đừng đồng nhất **một request = một TCP connection**. Cũng đừng suy ra việc tái sử dụng cùng một kết nối biến hai request thành một giao dịch nghiệp vụ. HTTP là giao thức stateless ở tầng ứng dụng: mỗi request phải mang đủ ngữ cảnh cần thiết để server diễn giải, dù ứng dụng vẫn có thể lưu trạng thái đăng nhập và đơn hàng.

TLS cung cấp kênh mã hóa và xác thực máy chủ cho HTTPS; ứng dụng vẫn phải tự kiểm tra người dùng có quyền đọc hoặc thay đổi tài nguyên hay không. Hạ tầng có thể kết thúc TLS tại gateway trước khi chuyển tiếp request nội bộ, khi đó các chặng sau phải được bảo vệ phù hợp với yêu cầu hệ thống.

## 10. Thành phần trung gian ảnh hưởng thế nào đến thông điệp?

Client có thể liên hệ một endpoint nhưng response đến từ hoặc đi qua nhiều thành phần:

```mermaid
flowchart LR
    C[Client] --> P[CDN / Reverse proxy]
    P --> G[API Gateway]
    G --> S[Origin server]
```

Các thành phần này có thể:

- **Reverse proxy/gateway:** định tuyến URL, cân bằng tải, xác thực sơ bộ, giới hạn tốc độ, ghi log hoặc chuyển đổi một số header.
- **CDN/cache:** trả nội dung đã lưu nếu chính sách HTTP cho phép, không nhất thiết gọi origin cho mọi request.
- **Forward proxy:** thay mặt client truy cập đích; một số dạng request target và cách thiết lập tunnel khác với request gửi trực tiếp tới origin.
- **Load balancer:** phân phối request đến một instance có khả năng phục vụ.

Cần hiểu hai kiểu thông tin: metadata có ngữ nghĩa **đầu cuối** (chẳng hạn `Content-Type`, `ETag`) và metadata chỉ có ý nghĩa cho **một kết nối/chặng**. Trong HTTP/1.1, `Connection` dùng để chỉ định một số trường liên quan hop-by-hop; các trường thuộc chặng kết nối không được chuyển tiếp như metadata đầu cuối. Trong HTTP/2 và HTTP/3, header kết nối kiểu HTTP/1.1 như `Connection` bị cấm trong thông điệp theo quy tắc riêng của các phiên bản đó.

Khi đo latency, không nên mặc định toàn bộ thời gian nằm ở server cuối. Một yêu cầu có thể chậm vì DNS, TLS, mạng, queue tại gateway, kết nối đến upstream hoặc truy vấn cơ sở dữ liệu. Một gateway trả `504` là **HTTP response của gateway**, dù upstream có thể chưa trả kết quả kịp.

## 11. Cache và redirect: không phải request nào cũng đến origin hoặc trả 200

### Cache có thể thay mặt server phục vụ representation

Giả sử response đọc sản phẩm gồm:

```http
Cache-Control: private, max-age=30
ETag: "p42-v5"
```

Cache riêng tư có thể dùng representation trong thời gian fresh theo chính sách; khi cần xác thực lại, nó gửi request có điều kiện:

```http
GET /v1/products/P-42?view=inventory HTTP/1.1
Host: api.shop.example
If-None-Match: "p42-v5"

```

Nếu representation tương ứng không đổi, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v5"
Cache-Control: private, max-age=30

```

`304` không chứa body; client/cache dùng lại representation đã lưu. Nếu thay đổi, server có thể trả `200 OK` cùng body mới. `no-cache` nghĩa là cần **xác thực lại trước khi tái sử dụng** response đã lưu, không có nghĩa “cấm lưu”; `no-store` mới là chỉ thị yêu cầu không lưu response.

**Cache ảnh hưởng đến độ mới của dữ liệu**. Tồn kho hiển thị từ một `GET` có thể đã thay đổi trước khi server xử lý `POST` đặt hàng; đặt hàng cần kiểm tra lại điều kiện nghiệp vụ.

### Redirect là một kiểu response yêu cầu xử lý đích tiếp theo

Khi endpoint được dời, server có thể trả:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/products/P-42

```

Các mã `307` và `308` giữ method và body khi client theo redirect; `303 See Other` hướng đến lấy tài nguyên mới bằng `GET` (hoặc `HEAD` trong trường hợp tương ứng). Với `301` và `302`, một số client lịch sử có thể chuyển `POST` thành `GET`. Không được nhầm `304 Not Modified` với redirect tới URL khác.

Khi viết HTTP client, cần hiểu thư viện **có tự động theo redirect không**, giới hạn số lần đi theo, có giữ method/body, và có gửi lại credential sang origin mới hay không. Header xác thực không nên bị chuyển tiếp tới host không đáng tin cậy.

## 12. Khi client không nhận được response thì sao?

Một lượt HTTP có thể không nhận được response cuối cùng: DNS thất bại, TLS handshake lỗi, không mở được kết nối, bị ngắt mạng hoặc client timeout. **Lỗi truyền tải không có HTTP response thì không có HTTP status code để đọc**. Ví dụ `curl` có thể in `000` trong trường hợp không nhận được mã HTTP, nhưng `000` không phải status HTTP.

Trường hợp nghiêm trọng xuất hiện ở request ghi:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server
    C->>S: POST /v1/orders
    Note over S: Đã tạo đơn order-204
    S--xC: 201 Created bị mất trên đường truyền
    Note over C: Timeout: không biết đơn đã tạo hay chưa
```

Vì client **không thể xác định chắc điều gì đã xảy ra chỉ từ timeout**, việc tự gửi lại `POST` có thể tạo thêm đơn. Thực hiện an toàn hơn bằng:

1. **Timeout rõ ràng** cho kết nối và chờ response; không chờ vô hạn.
2. **Phân loại lỗi:** có HTTP response `4xx/5xx` hay lỗi không có response? Lỗi nghiệp vụ và lỗi truyền tải cần hướng xử lý khác nhau.
3. **Retry có điều kiện:** ưu tiên những method có ngữ nghĩa idempotent; với thao tác ghi, dùng idempotency key nếu server hỗ trợ hoặc tra cứu trạng thái bằng mã yêu cầu.
4. **Backoff và jitter:** giới hạn số lần retry, giãn khoảng cách giữa các lần để không gây bão tải.
5. **Theo dõi giao dịch:** dùng request ID, trace ID, ID đơn và log đã ẩn thông tin nhạy cảm để so khớp ở các hệ thống.

Các method `GET`, `HEAD`, `PUT`, `DELETE` có ngữ nghĩa idempotent ở cấp method, trong khi `POST` và `PATCH` **không được bảo đảm** idempotent mặc định. Idempotent không có nghĩa response lần nào cũng cùng status; ví dụ `DELETE` có thể trả `204` rồi `404` khi tài nguyên đã bị xóa.

## 13. Ranh giới trách nhiệm và bảo mật giữa client với server

Trong tích hợp HTTP, **client không phải nguồn đáng tin cậy cho dữ liệu nghiệp vụ có quyền lực**, ngay cả khi giao diện do chính đội phát triển kiểm soát. Người dùng hoặc phần mềm trung gian có thể sửa method, body, header và tham số.

| Trách nhiệm client | Trách nhiệm server |
|---|---|
| Gửi request đúng URL, method, schema và header theo hợp đồng. | Kiểm tra request, giới hạn kích thước, parse dữ liệu an toàn và xác thực. |
| Quản lý credential an toàn, không đặt bí mật trong URL/log. | Phân quyền theo tài nguyên và hành động cho từng request. |
| Hiển thị trạng thái theo response, không tự suy đoán thành công. | Trả status, schema lỗi nhất quán và đủ thông tin để client xử lý. |
| Đặt timeout, xử lý lỗi, retry đúng điều kiện. | Thiết kế xử lý chống lặp và nhất quán nghiệp vụ cho thao tác cần thiết. |
| Chỉ cache dữ liệu theo chính sách được công bố. | Đưa ra cache policy thích hợp, nhất là cho response chứa thông tin cá nhân. |

**HTTPS** bảo vệ thông điệp trên các chặng được TLS/QUIC bảo vệ, nhưng không tự xác thực vai trò nghiệp vụ của người dùng. `Authorization` có thể chứa Bearer token, nhưng server vẫn phải kiểm tra quyền, thời hạn token và phạm vi sử dụng theo hệ thống xác thực.

Trong trình duyệt, **CORS** chi phối việc JavaScript ở một origin có được phép đọc response từ origin khác hay không. CORS không phải cơ chế xác thực hay phân quyền API; một lời gọi bị trình duyệt chặn đọc response có thể đã đến server. Giao tiếp backend-to-backend thông thường không bị ràng buộc bởi cơ chế CORS của trình duyệt, nhưng vẫn cần bảo mật riêng.

## 14. Thực hành quan sát client và server bằng curl

Các lệnh dưới đây minh họa cách quan sát HTTP. Miền `api.shop.example` là **địa chỉ tài liệu giả định**, và `<access-token>` là placeholder; khi thực hành thật, thay bằng API/test environment được phép sử dụng.

### 14.1. Xem cả response headers và body

```bash
curl -i 'https://api.shop.example/v1/products/P-42?view=inventory' \
  -H 'Accept: application/json' \
  -H 'Authorization: Bearer <access-token>'
```

`-i` cho phép quan sát status line và headers, sau đó body (nếu có). Hãy tìm `Content-Type`, `Cache-Control`, `ETag` và xem status có thuộc nhóm `2xx` hay không.

### 14.2. Quan sát kết nối và đường đi

```bash
curl -v 'https://api.shop.example/v1/products/P-42'
```

`-v` cho biết nhiều thông tin về kết nối, TLS, protocol và request/response headers. Output verbose có thể lộ token hoặc cookie; phải ẩn credential và dữ liệu cá nhân trước khi chia sẻ log.

### 14.3. Gửi request có body

```bash
curl -i 'https://api.shop.example/v1/orders' \
  -H 'Authorization: Bearer <access-token>' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: create-order-demo-204' \
  --data '{"sku":"P-42","quantity":2}'
```

Tùy chọn `--data` khiến `curl` mặc định gửi `POST`. Công cụ tự xử lý các chi tiết truyền tải như xác định độ dài body khi phù hợp. Không gửi lại lệnh này vào một API sản xuất khi chưa hiểu quy tắc tạo đơn và idempotency.

### 14.4. Đọc conditional request

```bash
curl -i 'https://api.shop.example/v1/products/P-42?view=inventory' \
  -H 'If-None-Match: "p42-v5"'
```

Nếu server đánh giá ETag vẫn khớp với representation phù hợp, response có thể là `304` không body. Lệnh này chỉ minh họa cơ chế giao thức; không có nghĩa server nào cũng triển khai ETag.

### 14.5. Tự hỏi khi đọc một thông điệp

1. **Ai đang là client và server của lượt gọi này?** Có gateway hoặc lời gọi tiếp theo làm các vai trò đổi chỗ không?
2. **Request nhắm vào tài nguyên nào, dùng method gì?** URL, path, query và header `Host` có nhất quán không?
3. **Request có body không?** Nếu có, `Content-Type` và schema có đúng hợp đồng không?
4. **Có nhận được response không?** Nếu có, status là gì, có body hay không và body có đúng `Content-Type` không?
5. **Có điều kiện khác tác động?** Cache, redirect, chọn định dạng, quyền truy cập, timeout hoặc retry có ảnh hưởng không?

## 15. Bài tập áp dụng và đáp án gợi ý

### Bài tập 1 — vai trò chuyển đổi

Backend A nhận `GET /profile/7` từ ứng dụng di động, sau đó gọi `GET /users/7` đến backend B. Hỏi A là client hay server?

**Đáp án:** A là server đối với ứng dụng di động, đồng thời là client của B. Mỗi request có response riêng.

### Bài tập 2 — đọc header

Một client gửi `POST` với `Content-Type: application/json` và `Accept: application/xml`. Client đang gửi dữ liệu ở định dạng nào và muốn nhận định dạng nào?

**Đáp án:** Body request là JSON; client ưu tiên response XML. Nếu server không thể trả định dạng client chấp nhận, `406` có thể phù hợp. Nếu server không hỗ trợ định dạng body gửi lên, `415` có thể phù hợp.

### Bài tập 3 — đọc status/body

Server trả `204 No Content`. Client cố parse JSON body và báo lỗi. Sai ở đâu?

**Đáp án:** Client không được kỳ vọng có body ở `204`. Cần xử lý status trước khi quyết định có parse body hay không.

### Bài tập 4 — timeout tạo đơn

Client gửi `POST /orders`, hết thời gian chờ và không có response. Có thể khẳng định server chưa tạo đơn không?

**Đáp án:** Không. Response có thể mất sau khi server đã tạo đơn. Dùng idempotency key theo hợp đồng hoặc tra cứu trạng thái trước khi thử lại.

### Bài tập 5 — cache và redirect

Client nhận `304 Not Modified` nhưng muốn lấy URL mới từ `Location` như khi nhận `307`. Sai ở điểm nào?

**Đáp án:** `304` xác thực representation đã cache và không phải redirect; `307` là chuyển hướng tạm thời, khi đi theo vẫn giữ method và body.

### Bài tập 6 — kết nối và phiên bản

Hai request HTTP/2 chạy trên cùng một TCP connection có phải chỉ là một request không?

**Đáp án:** Không. HTTP/2 hỗ trợ nhiều stream độc lập về ngữ nghĩa request–response trên cùng kết nối. Cùng kết nối không có nghĩa cùng giao dịch.

## 16. Checklist khi thiết kế giao tiếp client–server

| Câu hỏi cần chốt | Hệ quả nếu bỏ qua |
|---|---|
| Ai khởi xướng request và server nào chịu trách nhiệm? | Gọi sai endpoint hoặc không rõ quyền sở hữu dữ liệu. |
| URL/method/query có mô tả đúng ý định? | Gây tác động nghiệp vụ ngoài mong muốn; cache/retry khó an toàn. |
| Header và schema body đã thống nhất? | `400`, `415`, `406` hoặc parse dữ liệu sai. |
| Các trường hợp thành công, lỗi và response không có body đã định nghĩa? | Client không diễn giải được trạng thái hoặc lỗi. |
| Chính sách cache, redirect và content negotiation đã rõ? | Dữ liệu cũ, đi sai đích hoặc biến thể representation không phù hợp. |
| Timeout, retry và khử trùng lặp khi ghi dữ liệu đã có? | Thao tác trùng, nghẽn dịch vụ, kết quả mơ hồ sau lỗi mạng. |
| Credential, phân quyền, log và trace đã kiểm soát? | Lộ dữ liệu, truy cập trái phép hoặc khó điều tra lỗi. |

**Điểm cần ghi nhớ:** trong HTTP, **client là bên khởi xướng một request; server là bên diễn giải yêu cầu và tạo response**. Vai trò đó thay đổi theo từng lượt gọi, kể cả khi cùng một dịch vụ vừa nhận request vừa gọi dịch vụ khác. Một thông điệp không chỉ là JSON: cần đọc method, request target, status code, header, body và điều kiện truyền tải. Nắm cấu trúc và trách nhiệm hai phía là nền tảng để hiểu chính xác toàn bộ hành trình HTTP request–response, xử lý cache/redirect/content negotiation và tránh sai lầm khi kết nối hoặc truyền tải thất bại.
