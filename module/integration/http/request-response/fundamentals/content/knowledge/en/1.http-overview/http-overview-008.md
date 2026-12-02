# Phân biệt HTTP, HTTPS, REST và API

## 1. Bức tranh tổng thể: bốn thuật ngữ thuộc bốn lớp khái niệm

Khi lập trình tích hợp client–server, ta thường nghe các câu như “gọi REST API bằng HTTPS”, “API này trả JSON” hoặc “đổi HTTP sang HTTPS để bảo mật”. Chúng có thể cùng mô tả một hệ thống nhưng **không phải bốn tên gọi của cùng một công nghệ**.

Giả sử ứng dụng bán hàng muốn lấy thông tin sản phẩm `P-42`. Ứng dụng có thể gọi:

```text
https://api.shop.example/v1/products/P-42
```

Trong ví dụ này:

- **API** là *giao diện/hợp đồng* mà dịch vụ sản phẩm cung cấp để ứng dụng khác biết **được gọi thao tác nào, dữ liệu gì và kết quả gì**.
- **HTTP** là *giao thức ứng dụng* quy định **request và response** được mô tả bằng method, địa chỉ đích, header, status code, body và các ngữ nghĩa đi kèm.
- **HTTPS** là cách giao tiếp **HTTP qua kênh bảo mật**: trên HTTP/1.1/2 thường dùng TLS trên TCP, còn HTTP/3 dùng QUIC có TLS 1.3 tích hợp. Nó giúp bảo vệ thông điệp khi truyền.
- **REST (Representational State Transfer)** là *phong cách kiến trúc* với một số ràng buộc để xây dựng hệ thống phân tán, thường được áp dụng khi thiết kế API trên HTTP.

Một API **có thể** dùng HTTP và HTTPS; API đó **có thể** được thiết kế theo REST. Mỗi từ trả lời một câu hỏi khác nhau:

| Khái niệm | Thuộc loại nào? | Câu hỏi chính |
|---|---|---|
| **API** | Giao diện/hợp đồng giữa các thành phần phần mềm | “Bên ngoài có thể tương tác với chức năng hoặc dữ liệu nào, theo quy tắc gì?” |
| **HTTP** | Giao thức tầng ứng dụng | “Client gửi request và server gửi response theo ngữ nghĩa nào?” |
| **HTTPS** | HTTP được bảo vệ bằng cơ chế TLS/QUIC | “Các thông điệp HTTP được bảo vệ khi truyền ra sao?” |
| **REST** | Phong cách kiến trúc | “Hệ thống nên tổ chức tài nguyên và tương tác theo những ràng buộc kiến trúc nào?” |

> **Điểm phân biệt cốt lõi:** API định nghĩa **cái gì được cung cấp**; HTTP định nghĩa **cách trao đổi thông điệp**; HTTPS bảo vệ **kênh trao đổi**; REST định hướng **cách tổ chức tương tác và tài nguyên**.

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, bốn khái niệm này là nền để hiểu hành trình URL → method → header/body → kết nối → status → response, cũng như cache, redirect, content negotiation và lỗi truyền tải.

## 2. Một sơ đồ để thấy các khái niệm liên hệ nhau

```mermaid
flowchart TD
    C["Ứng dụng client"]
    A["API: hợp đồng GET /v1/products/{id}"]
    R["Thiết kế API theo phong cách REST (nếu chọn)"]
    H["HTTP: method, URI, header, status, body"]
    S["HTTPS: bảo vệ HTTP khi truyền"]
    T["TCP + TLS (HTTP/1.1, HTTP/2) hoặc QUIC (HTTP/3)"]
    O["Dịch vụ và dữ liệu server"]
    C --> A
    A -. "Lựa chọn kiến trúc" .-> R
    A --> H
    H --> S
    S --> T
    T --> O
```

Sơ đồ cho thấy một tổ hợp thường gặp, **không phải quan hệ bắt buộc trong mọi hệ thống**:

- API không bắt buộc là web API; API thư viện Java như `List.add()` cũng là một API, không cần HTTP.
- Một HTTP API không bắt buộc phải REST: có thể dùng RPC, GraphQL, SOAP hoặc giao thức trao đổi được thiết kế riêng trên HTTP.
- REST cũng không phải một “phiên bản HTTP”; phần lớn REST API trên web tận dụng ngữ nghĩa HTTP nhưng REST là tập ràng buộc kiến trúc rộng hơn.
- HTTPS không quyết định API theo REST hay không. Một HTTP API dạng RPC vẫn có thể được bảo vệ bằng HTTPS.

## 3. API: hợp đồng giữa người cung cấp và người sử dụng

**Application Programming Interface** là giao diện mà một thành phần phần mềm công bố để thành phần khác gọi hoặc tương tác. API có thể tồn tại ở nhiều mức:

| Loại API | Ví dụ | Có nhất thiết dùng HTTP? |
|---|---|---|
| API thư viện trong một tiến trình | `java.util.List.add()` | Không |
| API hệ điều hành | Đọc file, mở socket qua API của OS | Không |
| API cơ sở dữ liệu | JDBC hoặc giao diện driver | Không |
| Web API | `GET /v1/products/P-42` | Thường dùng HTTP/HTTPS |
| API dịch vụ RPC | Gọi hàm/operation ở dịch vụ khác | Tùy công nghệ; có thể dùng HTTP/2 |
| API sự kiện/thông điệp | Công bố hoặc nhận một sự kiện theo schema | Có thể dùng message broker, HTTP hoặc giao thức khác |

Đối với **HTTP API**, hợp đồng thường cần định nghĩa:

1. **Địa chỉ:** scheme, host, path, query và phiên bản endpoint.
2. **Thao tác:** method được phép và ý nghĩa mỗi lời gọi.
3. **Dữ liệu request:** header, body, media type, schema và quy tắc xác thực.
4. **Dữ liệu response:** status code, header, body, schema thành công và schema lỗi.
5. **Quy tắc vận hành:** timeout, retry, giới hạn tốc độ, idempotency, cache, redirect và thay đổi phiên bản.

Ví dụ hợp đồng cho dịch vụ sản phẩm:

| Mục | Quy định minh họa |
|---|---|
| Endpoint | `GET /v1/products/{id}` |
| Mục tiêu | Lấy representation sản phẩm có định danh `id` |
| Request | Header `Accept: application/json`, token nếu tài nguyên riêng tư |
| Thành công | `200 OK` và JSON có `id`, `name`, `price`, `currency` |
| Không tìm thấy | `404 Not Found` |
| Không đủ quyền | `401 Unauthorized` hoặc `403 Forbidden` tùy tình huống |
| Cache | Theo `Cache-Control`/`ETag` nếu API cung cấp |

**HTTP chỉ chuyển thông điệp theo ngữ nghĩa chuẩn; nó không tự biết trường `price` mang đơn vị tiền nào, `quantity` có được âm không hoặc đơn hàng có cần thanh toán trước khi giao không.** Những điều đó phải được mô tả ở hợp đồng và xử lý bởi ứng dụng.

## 4. HTTP: giao thức trao đổi request–response

HTTP viết đầy đủ là **Hypertext Transfer Protocol**. Nó khởi đầu với nhu cầu truyền tài liệu web và hiện được dùng rộng rãi cho API tích hợp giữa trình duyệt, ứng dụng di động, gateway và các backend.

Trong một lượt HTTP:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server
    C->>S: Request: method + target + headers + body nếu có
    Note over S: Định tuyến, kiểm tra quyền, xử lý
    S-->>C: Response: status + headers + body nếu có
```

Một HTTP request cần thể hiện **đích** và **ý định thao tác**. Một response mang **kết quả ở cấp HTTP**. Cùng một hệ thống có thể đóng server với lời gọi từ trình duyệt, đồng thời đóng client khi gọi dịch vụ khác.

### Ví dụ request GET trong HTTP/1.1

```http
GET /v1/products/P-42?currency=VND HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Language: vi

```

Giải nghĩa:

- `GET`: method yêu cầu đọc representation của tài nguyên.
- `/v1/products/P-42?currency=VND`: request target, ở đây gồm **path** và **query**.
- `HTTP/1.1`: phiên bản và cú pháp minh họa của request line.
- `Host`: host đích trong HTTP/1.1.
- `Accept`, `Accept-Language`: client muốn nhận kiểu dữ liệu và ngôn ngữ nào.
- Dòng trống kết thúc phần header; request này **không có body**.

URL đầy đủ cho lời gọi là:

```text
https://api.shop.example/v1/products/P-42?currency=VND
```

Phần `https` là scheme, `api.shop.example` là host, `/v1/products/P-42` là path, `currency=VND` là query. Nếu URL có fragment `#details` thì fragment **không được gửi trong HTTP request**. HTTP method không nằm trong URL; **cùng URL** có thể hỗ trợ `GET` để đọc và `PUT` để cập nhật theo hợp đồng.

### Ví dụ response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "product-p42-v7"

{"id":"P-42","name":"Notebook A5","price":120000,"currency":"VND"}
```

Response gồm **status line**, header, dòng trống và body. Status `200 OK` báo request được xử lý thành công ở cấp HTTP; `Content-Type` mô tả định dạng body; `Cache-Control` và `ETag` định hướng việc lưu và kiểm tra lại representation.

Hai ví dụ dạng văn bản cố ý **rút gọn header đóng khung body** để tập trung vào ngữ nghĩa. Trong HTTP/1.1 thực tế, việc xác định độ dài và kết thúc nội dung phải tuân thủ quy tắc framing. Trên HTTP/2 và HTTP/3, thông điệp được truyền bằng frame nhị phân và pseudo-header chứ không có request/status line văn bản như vậy.

## 5. HTTPS: HTTP được bảo vệ trên đường truyền

Địa chỉ bắt đầu bằng `https://` cho biết client dùng HTTP qua cơ chế kết nối bảo mật. Thông thường:

- **HTTP/1.1 và HTTP/2 qua HTTPS:** sử dụng TLS trên TCP.
- **HTTP/3 qua HTTPS:** sử dụng QUIC trên UDP, tích hợp TLS 1.3.

TLS bảo vệ ba thuộc tính chính của dữ liệu trong kết nối được bảo vệ:

| Thuộc tính | Ý nghĩa trong lời gọi HTTPS |
|---|---|
| **Tính bí mật (confidentiality)** | Người quan sát mạng không thể đọc trực tiếp nội dung HTTP đã được mã hóa khi kết nối được thiết lập an toàn. |
| **Tính toàn vẹn (integrity)** | Sửa đổi trái phép dữ liệu bảo vệ trên đường truyền có thể bị phát hiện. |
| **Xác thực máy chủ (server authentication)** | Client kiểm tra danh tính máy chủ qua chứng chỉ và cơ chế xác thực TLS để giảm nguy cơ giả mạo. |

### Hành trình khái quát của HTTPS

```mermaid
flowchart TD
    A["Client phân tích URL https://..."] --> B["Tra DNS khi cần"]
    B --> C{"Chọn giao thức vận chuyển"}
    C -->|HTTP/1.1 hoặc HTTP/2| D["TCP connection + TLS handshake"]
    C -->|HTTP/3| E["QUIC + TLS 1.3"]
    D --> F["Trao đổi HTTP được bảo vệ"]
    E --> F
    F --> G["Server / proxy xử lý và phản hồi"]
```

Đây là sơ đồ logic; kết nối, phiên TLS hoặc kết quả DNS có thể đã được tái sử dụng. Với HTTP/2, nhiều request có thể đồng thời đi qua các stream trên một TCP connection; HTTP/3 dùng multiplexing ở QUIC. **HTTPS không mặc nhiên tạo một kết nối mới cho mỗi request**.

### Chuyển từ HTTP sang HTTPS thay đổi điều gì?

| Khía cạnh | `http://` | `https://` |
|---|---|---|
| Bảo vệ đường truyền | HTTP thông thường không được TLS bảo vệ | HTTP được bảo vệ bởi TLS/QUIC |
| Cổng mặc định | Thường `80` | Thường `443` |
| URL scheme | `http` | `https` |
| Method, status, body và ngữ nghĩa HTTP | Vẫn có `GET`, `POST`, `200`... | **Không đổi** về bản chất |
| Xác thực API/người dùng | Phải thiết kế ở ứng dụng | **Vẫn phải thiết kế ở ứng dụng** |

Nếu dùng HTTP không mã hóa để gửi Bearer token, người quan sát được đường truyền có thể thu được credential. Vì vậy API có danh tính, dữ liệu nhạy cảm hoặc thao tác nghiệp vụ quan trọng phải được bảo vệ bằng HTTPS cùng cấu hình TLS phù hợp.

### HTTPS giúp gì và không giúp gì?

HTTPS **giúp bảo vệ dữ liệu trên những chặng được mã hóa**, nhưng không tự động:

- Bảo đảm người dùng có quyền xem đơn hàng hay thao tác trên sản phẩm.
- Ngăn server trả nhầm dữ liệu nhạy cảm trong JSON.
- Xác minh mọi quy tắc nghiệp vụ, ví dụ giá và tồn kho.
- Ngăn tất cả hình thức tấn công ở tầng ứng dụng như SQL injection hoặc xử lý input sai.
- Giấu toàn bộ metadata mạng, chẳng hạn IP đích và một phần thông tin kết nối.
- Bảo vệ các chặng phía sau một gateway nếu TLS đã kết thúc tại gateway và kết nối upstream không được bảo vệ thích hợp.

Đối với lỗi chứng chỉ hoặc TLS handshake thất bại, client thường **không nhận được HTTP response**, vì giao tiếp HTTP có thể chưa bắt đầu. Không nên bỏ qua xác thực chứng chỉ chỉ để cho lời gọi “chạy được”.

## 6. REST: phong cách kiến trúc, không phải giao thức vận chuyển

**REST (Representational State Transfer)** là một **phong cách kiến trúc** cho hệ thống phân tán. REST khuyến khích thiết kế tương tác dựa trên tài nguyên, representation và một giao diện nhất quán. HTTP là phương tiện phổ biến để hiện thực REST API trên web nhờ sẵn có URI, method, status, header và cache.

REST không định nghĩa một kiểu gói tin mới thay thế HTTP, một media type bắt buộc là JSON, hay một endpoint `/rest`. Gọi một API là “REST API” chỉ vì nó có `GET`/`POST` và JSON vẫn chưa đủ để chứng minh các ràng buộc kiến trúc REST đã được đáp ứng.

### Các ràng buộc REST cần biết

| Ràng buộc | Ý tưởng chính | Liên hệ thực hành |
|---|---|---|
| **Client–server** | Tách trách nhiệm giao diện client với cung cấp dữ liệu/logic server. | Client không phụ thuộc vào bảng dữ liệu nội bộ. |
| **Stateless interactions** | Mỗi request chứa đủ ngữ cảnh để server hiểu; không phụ thuộc vào hội thoại phiên client bị server giữ ngầm. | Dùng URI/ID, thông tin xác thực và ngữ cảnh phù hợp trong request; có thể lưu **trạng thái tài nguyên** trên server. |
| **Cacheable** | Response tự mô tả việc có thể lưu/tái sử dụng hay không. | Dùng `Cache-Control`, validator phù hợp. |
| **Uniform interface** | Tương tác tài nguyên theo một giao diện thống nhất, thông điệp tự mô tả. | URI định danh tài nguyên, representation thể hiện dữ liệu, method/status có ngữ nghĩa. |
| **Layered system** | Client không phải biết có bao nhiêu lớp trung gian giữa nó với server. | Có thể dùng proxy, gateway, cache, load balancer. |
| **Code on demand (tùy chọn)** | Server có thể chuyển mã thực thi giúp mở rộng chức năng client khi phù hợp. | Ví dụ website nhận JavaScript; đây **không phải điều kiện bắt buộc** cho mọi REST API. |

Ràng buộc **uniform interface** trong REST còn bao gồm các ý quan trọng: tài nguyên được định danh trong request, có thể được thao tác thông qua representation, thông điệp tự mô tả, và **hypermedia** dẫn dắt trạng thái tương tác của ứng dụng (thường gọi HATEOAS). Nhiều HTTP API theo quy ước tài nguyên nhưng chỉ cung cấp URL được tài liệu hóa cố định, nên mức độ đáp ứng các ràng buộc REST có thể khác nhau.

### Stateless trong REST khác gì tính chất của HTTP?

HTTP không bắt buộc một session ứng dụng giữa các request; tuy vậy **ứng dụng HTTP vẫn có thể dùng cookie và session server-side** để duy trì đăng nhập. Ràng buộc stateless của REST yêu cầu chặt hơn ở cấp kiến trúc: server không giữ ngữ cảnh phiên client khiến request tiếp theo phụ thuộc vào một bước hội thoại ẩn. REST **không cấm** server lưu tài nguyên như đơn hàng, sản phẩm, tác vụ hay tài khoản.

Ví dụ `GET /orders/O-501` mang thông tin định danh và credential cần thiết có thể được xử lý độc lập; server vẫn đọc trạng thái đơn từ database. Một API `POST /next` mà server chỉ hiểu “bước tiếp theo” nhờ trạng thái wizard giữ riêng cho từng client sẽ phụ thuộc nhiều hơn vào session hội thoại.

## 7. Resource và representation: vì sao REST không đồng nghĩa JSON?

**Resource** là thứ được định danh và tương tác: sản phẩm, đơn hàng, danh sách, một công việc đang xử lý. **Representation** là thông tin mô tả trạng thái tài nguyên được chuyển trong thông điệp HTTP tại một thời điểm.

Ví dụ:

```text
Resource: sản phẩm P-42
URI:      /v1/products/P-42
JSON:     {"id":"P-42","name":"Notebook A5"}
HTML:     <h1>Notebook A5</h1>
```

Cùng một resource có thể có nhiều representation. Điều này liên hệ trực tiếp đến content negotiation: nếu server hỗ trợ, request `Accept: application/json` có thể nhận JSON, còn `Accept: text/html` có thể nhận HTML. HTTP có thể sử dụng `Vary: Accept` để cache phân biệt các representation được lựa chọn theo `Accept`.

REST không yêu cầu resource phải tương ứng một bản ghi database. Chẳng hạn `/v1/reports/monthly?month=2026-11` có thể là một resource được tạo từ kết quả tổng hợp. URI mô tả cách định danh; representation có thể được sinh ra động và thay đổi theo thời gian.

## 8. Thiết kế API theo resource so với thiết kế theo lệnh

Cùng một nhu cầu “tạo đơn hàng”, nhiều cách thiết kế API đều có thể chạy trên HTTPS.

**API hướng tài nguyên:**

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json

{"sku":"P-42","quantity":2}
```

Server có thể trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/O-501
Cache-Control: no-store

{"id":"O-501","status":"pending_payment"}
```

**API dạng lời gọi thủ tục (RPC-like) trên HTTP:**

```http
POST /rpc HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json

{"method":"createOrder","params":{"sku":"P-42","quantity":2}}
```

Cả hai đều là **HTTP API**; cả hai có thể được bảo vệ bằng **HTTPS**. Cách thứ nhất dùng tài nguyên `orders` cùng method HTTP để diễn đạt hành động. Cách thứ hai truyền tên thủ tục trong body rồi để server diễn giải. API RPC-like có thể hoạt động tốt theo hợp đồng riêng, nhưng không vì dùng HTTP/JSON mà trở thành REST.

### Bảng đối chiếu

| Câu hỏi | API hướng tài nguyên | API dạng RPC |
|---|---|---|
| Đích yêu cầu thường đại diện gì? | Một resource/collection được định danh | Một endpoint thực thi operation |
| Hành động được biểu đạt bằng gì? | Chủ yếu bằng method HTTP và URI | Thường bằng tên hàm/operation, có thể trong URI hoặc body |
| Có dùng HTTP được không? | Có | Có |
| Có dùng HTTPS được không? | Có | Có |
| Có nhất thiết trả JSON? | Không | Không |
| Tự động trở thành REST khi dùng HTTP? | Không, còn các ràng buộc khác | Không |

## 9. RESTful API thường dùng HTTP method như thế nào?

Các method HTTP có ngữ nghĩa riêng; thiết kế API nên tận dụng thay vì biến mọi yêu cầu thành một `POST` chung.

| Method | Ví dụ | Ý định phổ biến | Safe? | Idempotent? |
|---|---|---|---|---|
| `GET` | `GET /v1/products/P-42` | Đọc representation | Có | Có |
| `HEAD` | `HEAD /v1/products/P-42` | Nhận metadata như `GET` nhưng không có response body | Có | Có |
| `POST` | `POST /v1/orders` | Gửi payload để xử lý, thường tạo resource mới | Không | Không được bảo đảm |
| `PUT` | `PUT /v1/products/P-42` | Tạo/thay thế trạng thái tài nguyên đích theo hợp đồng | Không | Có |
| `PATCH` | `PATCH /v1/products/P-42` | Yêu cầu thay đổi một phần | Không | Không được bảo đảm |
| `DELETE` | `DELETE /v1/products/P-42` | Yêu cầu loại bỏ resource/association theo hợp đồng | Không | Có |
| `OPTIONS` | `OPTIONS /v1/products/P-42` | Hỏi khả năng giao tiếp; có thể liên quan CORS preflight | Có | Có |

*Safe* nghĩa là client không chủ đích yêu cầu thay đổi trạng thái nghiệp vụ; server vẫn có thể ghi log hoặc thống kê. *Idempotent* nghĩa là lặp lại **cùng yêu cầu** có tác động dự kiến tương đương một lần, không bắt buộc status/body của mọi lần giống nhau. Ví dụ `DELETE` lần đầu có thể trả `204`, lần sau trả `404`.

**HTTP định nghĩa các đặc tính method; REST khuyến khích dùng chúng đúng ngữ nghĩa.** Không có tiêu chuẩn HTTP nào bắt buộc `POST` chỉ được tạo mới hay `PUT` luôn phải là SQL UPDATE; hợp đồng API quyết định chi tiết nghiệp vụ trong phạm vi ngữ nghĩa method.

## 10. HTTP status code không phải “mã lỗi REST”

Status code thuộc **HTTP**, không thuộc riêng REST. Một API RPC/GraphQL trên HTTP cũng có HTTP status; tuy nhiên, cách phản ánh lỗi nghiệp vụ bằng status và body có thể khác nhau theo hợp đồng.

| Nhóm | Ý nghĩa | Ví dụ trong một HTTP API |
|---|---|---|
| `1xx` | Thông tin tạm thời | `100 Continue` |
| `2xx` | Request xử lý thành công theo HTTP | `200 OK`, `201 Created`, `202 Accepted`, `204 No Content` |
| `3xx` | Điều hướng hoặc cache validation | `301`, `302`, `303`, `304`, `307`, `308` |
| `4xx` | Vấn đề request hoặc điều kiện phía client | `400`, `401`, `403`, `404`, `409`, `415`, `422`, `429` |
| `5xx` | Lỗi server hoặc trung gian | `500`, `502`, `503`, `504` |

Trong ví dụ đặt hàng:

- `201 Created`: tài nguyên đơn được tạo, có thể có `Location`.
- `202 Accepted`: server đã chấp nhận xử lý nhưng kết quả cuối **chưa chắc xong**.
- `409 Conflict`: thao tác xung đột với trạng thái hiện tại, ví dụ kho không còn đủ theo hợp đồng.
- `415 Unsupported Media Type`: server không hỗ trợ kiểu body request.
- `429 Too Many Requests`: client gọi vượt giới hạn được công bố.
- `503 Service Unavailable`: dịch vụ tạm không sẵn sàng.

**Status HTTP và trạng thái nghiệp vụ là hai lớp.** `201` cho biết đơn hàng đã được tạo, còn JSON `"status":"pending_payment"` cho biết **chưa thanh toán**. Một API khác có thể trả `200` kèm trường lỗi trong body; phải đọc hợp đồng, nhưng khi thiết kế API mới nên dùng status đúng ngữ nghĩa và schema lỗi rõ ràng.

## 11. Header và body: REST không quyết định định dạng duy nhất

Khi client gửi JSON:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json

{"sku":"P-42","quantity":2}
```

**`Content-Type`** mô tả media type của **body đang gửi**; **`Accept`** cho biết kiểu representation client mong muốn **nhận**. Request có thể gửi `image/png` và mong response `application/json`. HTTP chuyển các byte cùng metadata; REST không bắt buộc cả request và response đều dùng JSON.

Các header thường gặp:

| Header | Vai trò |
|---|---|
| `Content-Type` | Kiểu nội dung body hiện có, ví dụ JSON/HTML/PDF |
| `Accept` | Media type client muốn nhận |
| `Accept-Language` / `Content-Language` | Ngôn ngữ ưu tiên / ngôn ngữ nội dung được trả |
| `Accept-Encoding` / `Content-Encoding` | Content coding có thể nhận / đã sử dụng, ví dụ `gzip` |
| `Authorization` / `Cookie` | Mang ngữ cảnh xác thực nếu API yêu cầu |
| `Location` | URI chuyển hướng hoặc URI resource mới tạo |
| `Cache-Control`, `ETag`, `If-None-Match` | Chính sách cache và xác thực lại representation |
| `Retry-After` | Gợi ý thời điểm thử lại ở một số response phù hợp |

Nếu client không chấp nhận được representation mà server có thể cung cấp, `406 Not Acceptable` có thể phù hợp. Nếu body gửi lên có media type server không hỗ trợ, `415 Unsupported Media Type` là mã thường dùng. Đừng nhầm hai trường hợp này.

## 12. Cache là tính năng HTTP, đồng thời hữu ích trong REST

Vì HTTP có ngữ nghĩa cache, server có thể hướng dẫn browser, proxy hoặc CDN tái sử dụng response. Với tài nguyên đọc ít thay đổi:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
ETag: "product-p42-v7"

{"id":"P-42","price":120000}
```

Cache có thể lưu representation theo chính sách; khi cần kiểm tra còn mới không, client/cache gửi:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
If-None-Match: "product-p42-v7"

```

Nếu representation tương ứng chưa thay đổi, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "product-p42-v7"
Cache-Control: private, max-age=60

```

`304 Not Modified` **không có response body**; cache dùng lại representation đã lưu. `no-cache` cho phép lưu nhưng phải **xác thực lại trước khi tái sử dụng**, còn `no-store` yêu cầu không lưu. `private` không cho shared cache lưu response, phù hợp khi nội dung chỉ dành cho một người dùng theo chính sách.

Khi server chọn representation khác nhau theo `Accept-Language` hoặc `Accept`, header `Vary` giúp cache phân biệt biến thể. Tính **cacheable** là một ràng buộc của REST, và HTTP cung cấp các công cụ chuẩn để hiện thực ràng buộc đó.

Lưu ý: số lượng tồn kho trả trong response `GET` có thể thay đổi ngay sau khi client đọc. **Cache không bảo đảm dữ liệu còn chính xác tại thời điểm đặt hàng**; server đơn hàng phải xác nhận lại trạng thái nghiệp vụ.

## 13. Redirect: tính năng HTTP, không phải REST điều hướng “bằng phép màu”

Server có thể trả response chỉ client sang địa chỉ khác:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/products/P-42

```

Một client HTTP có thể quyết định theo `Location` và tạo **request mới**. Các mã khác nhau có ngữ nghĩa khác nhau:

| Status | Ý nghĩa | Phương thức khi đi theo |
|---|---|---|
| `301 Moved Permanently` | Chuyển lâu dài | Một số client lịch sử đổi `POST` thành `GET` |
| `302 Found` | Chuyển tạm thời | Một số client lịch sử đổi `POST` thành `GET` |
| `303 See Other` | Xem resource khác | Thường dùng `GET`; trường hợp `HEAD` có quy tắc tương ứng |
| `307 Temporary Redirect` | Chuyển tạm thời | **Giữ method và body** |
| `308 Permanent Redirect` | Chuyển lâu dài | **Giữ method và body** |
| `304 Not Modified` | Xác thực cache | **Không phải redirect sang URL khác** |

Redirect thuộc HTTP, không yêu cầu API là REST. Client phải hiểu hành vi tự động theo redirect của thư viện, đặc biệt khi request `POST` thay đổi dữ liệu. Không gửi Bearer token hoặc cookie nhạy cảm sang một origin khác không đáng tin cậy chỉ vì nhận được `Location`.

## 14. Các API phổ biến khác REST có thể cùng sử dụng HTTPS

Không nên đánh giá chất lượng API chỉ bằng câu hỏi “có phải REST không?”. Kiểu tương tác cần phù hợp nghiệp vụ và hợp đồng.

| Kiểu giao diện | Cách tiếp cận | Liên hệ HTTP/HTTPS |
|---|---|---|
| **HTTP API theo REST** | Resource, URI, method, representation, các ràng buộc REST | Thường chạy qua HTTPS |
| **HTTP RPC** | Gọi operation/hàm do server công bố | Có thể dùng HTTP/HTTPS với endpoint và body riêng |
| **GraphQL API** | Client gửi query/mutation theo schema GraphQL | Thường dùng HTTP/HTTPS; một endpoint có thể xử lý nhiều loại truy vấn |
| **gRPC** | Giao diện service/method với protobuf và RPC semantics | Triển khai gRPC phổ biến dùng HTTP/2; có thể bảo vệ bằng TLS |
| **SOAP Web Service** | Thông điệp XML theo các đặc tả SOAP và hợp đồng liên quan | Có thể truyền qua HTTP/HTTPS, ngoài ra còn có binding khác |
| **WebSocket** | Kênh trao đổi hai chiều, tồn tại lâu | Có cơ chế thiết lập qua HTTP; sau đó giao tiếp theo giao thức WebSocket |

Ví dụ **GraphQL qua HTTPS** vẫn có URL, HTTP method, headers và HTTP response, nhưng query GraphQL có ngữ nghĩa khác một endpoint REST thông thường. Tương tự, **gRPC qua HTTP/2** có cả status ở tầng HTTP và cơ chế báo trạng thái RPC của nó.

**Kết luận lựa chọn:** REST là một phong cách hữu ích, không phải tiêu chuẩn bắt buộc của mọi API. Cần đánh giá yêu cầu tương tác, schema, khả năng cache, streaming, công cụ, tính tương thích và nhu cầu vận hành.

## 15. Hai tầng bảo mật: HTTPS và kiểm soát truy cập API

Giả sử client gửi yêu cầu xem đơn hàng:

```http
GET /v1/orders/O-501 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Accept: application/json

```

Có hai câu hỏi riêng biệt:

1. **Đường truyền có được bảo vệ?** HTTPS với TLS/QUIC giúp chống đọc và sửa dữ liệu trên những chặng được bảo vệ.
2. **Người gọi có quyền xem đơn này?** Server cần xác minh token/session và kiểm tra chủ sở hữu hoặc quyền theo từng tài nguyên. HTTPS không biết người dùng có được phép xem `O-501` hay không.

Một số quy tắc thực tế:

- Dùng HTTPS và kiểm tra chứng chỉ máy chủ đúng chuẩn.
- Không đặt access token, mật khẩu hoặc dữ liệu nhạy cảm trong URL query vì URL có thể bị ghi log hoặc chia sẻ.
- Giới hạn quyền/token, kiểm tra hạn sử dụng và phạm vi truy cập; bảo vệ cookie với các thuộc tính phù hợp.
- Phân quyền **theo từng resource**: biết URI không có nghĩa sở hữu URI đó.
- Khi dùng gateway kết thúc TLS, bảo vệ và xác thực các chặng tới backend theo yêu cầu hệ thống.
- Với trình duyệt, CORS kiểm soát việc JavaScript đọc response từ origin khác; **CORS không thay thế xác thực, phân quyền hoặc chống CSRF**.

HTTPS an toàn về đường truyền là điều kiện quan trọng, nhưng API vẫn có thể sai về quyền hoặc nghiệp vụ nếu phía server xử lý thiếu kiểm tra.

## 16. Lỗi mạng không phải HTTP status; REST cũng không sửa được lỗi truyền tải

Khi gọi API, client có thể gặp hai nhóm kết quả:

| Nhóm | Ví dụ | Điều cần hiểu |
|---|---|---|
| **Có HTTP response** | `200`, `201`, `400`, `409`, `429`, `502`, `504` | Client đã nhận status; đọc header/body theo hợp đồng. |
| **Không nhận được HTTP response** | DNS lỗi, chứng chỉ TLS không hợp lệ, không mở được kết nối, ngắt mạng, timeout phía client | Không có status HTTP để diễn giải; chưa chắc request đã được server xử lý hay chưa. |

**`504 Gateway Timeout`** là một HTTP response do gateway tạo ra khi chờ upstream quá lâu. **“Client timeout”** chỉ nói client đã hết thời gian chờ, không nhất thiết nhận được response `504`.

Ví dụ client gửi `POST /v1/orders`, server tạo đơn `O-501` nhưng response `201 Created` bị mất:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server đơn hàng
    C->>S: POST /v1/orders
    Note over S: Đã tạo O-501
    S--xC: 201 Created bị mất
    Note over C: Timeout, kết quả chưa rõ
```

Gửi lại cùng `POST` có thể tạo hai đơn nếu server không có cơ chế chống lặp. Một số API hỗ trợ `Idempotency-Key`, nhưng header **chỉ có tác dụng khi server có triển khai chính sách nhận diện và lưu kết quả theo khóa**. Trước khi retry thao tác ghi, nên tra cứu trạng thái bằng ID hoặc khóa tương quan theo hợp đồng; khi retry thì giới hạn số lần, dùng backoff/jitter và tôn trọng `Retry-After` khi thích hợp.

HTTP là stateless ở cấp giao thức, nhưng server vẫn lưu **trạng thái tài nguyên** và cần cơ chế nhất quán. REST cũng không tự bảo đảm thao tác nghiệp vụ được thực hiện “exactly once”. HTTPS bảo vệ đường truyền nhưng không làm biến mất lỗi timeout hoặc sự mơ hồ về kết quả.

## 17. Ví dụ toàn trình: cùng một API, bốn khái niệm đóng vai trò gì?

Giả sử người dùng mở trang sản phẩm và bấm đặt mua:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Ứng dụng client
    participant G as HTTPS gateway
    participant P as Product API
    participant O as Order API
    U->>C: Mở trang sản phẩm P-42
    C->>G: HTTPS GET /v1/products/P-42
    G->>P: Chuyển tiếp HTTP request
    P-->>G: 200 OK + JSON sản phẩm
    G-->>C: HTTPS response
    C-->>U: Hiển thị sản phẩm
    U->>C: Đặt 2 cuốn
    C->>G: HTTPS POST /v1/orders + JSON
    G->>O: Chuyển tiếp HTTP request
    O-->>G: 201 Created + Location
    G-->>C: HTTPS response
    C-->>U: Đã tạo đơn, chờ thanh toán
```

Trong cùng một kịch bản:

- **API** xác định có thao tác đọc sản phẩm và tạo đơn, schema JSON, trạng thái thành công và lỗi.
- **HTTP** xác định `GET`, `POST`, URI, headers, `200`, `201`, `Location` và body response.
- **HTTPS** bảo vệ request/response trên kết nối giữa client và gateway; khi gateway chuyển tiếp tới service khác, cần chú ý bảo vệ **chặng tiếp theo**.
- **REST** là lựa chọn kiến trúc để tổ chức các resource `products` và `orders`, sử dụng uniform interface và các ràng buộc tương ứng. Luồng giao tiếp này **có thể** là một phần của API REST, nhưng chỉ một sơ đồ GET/POST chưa đủ chứng minh mọi ràng buộc REST.

## 18. Thực hành quan sát HTTP/HTTPS và hợp đồng API bằng curl

Các lệnh sau dùng miền `api.shop.example` **chỉ để minh họa**; muốn chạy thật phải thay bằng API thử nghiệm được phép. Các ví dụ không mang credential thật.

### Xem status và header của response

```bash
curl -i 'https://api.shop.example/v1/products/P-42' \
  -H 'Accept: application/json'
```

`-i` giúp đọc status, `Content-Type`, cache headers và body. Bạn đang kiểm tra **HTTP response** của một **API** qua **HTTPS**; cách URI và method được tổ chức có thể phản ánh thiết kế resource theo REST.

### Xem TLS và kết nối bằng verbose

```bash
curl -v 'https://api.shop.example/v1/products/P-42'
```

`-v` cho thông tin chi tiết kết nối và headers trong phạm vi công cụ hỗ trợ, ví dụ TLS và phiên bản HTTP được thương lượng. Đừng chia sẻ output verbose chứa Bearer token/cookie khi chưa che thông tin nhạy cảm.

### Thử request có body

```bash
curl -i 'https://api.shop.example/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: demo-intent-501' \
  --data '{"sku":"P-42","quantity":2}'
```

`curl --data` mặc định dùng `POST`. Hãy kiểm tra status `201`, `Location` và response body khi giả định tạo đơn thành công; nếu nhận `409` thì xem schema lỗi và trạng thái nghiệp vụ. Không gửi lệnh tạo đơn lên production khi chưa rõ tác động và chính sách chống lặp.

### Xác thực lại representation trong cache

```bash
curl -i 'https://api.shop.example/v1/products/P-42' \
  -H 'If-None-Match: "product-p42-v7"'
```

Nếu server có hỗ trợ validator và representation không đổi, có thể nhận `304 Not Modified` không body. Nếu thay đổi, có thể nhận `200 OK` với body mới.

## 19. Java HttpClient: sử dụng API HTTP qua HTTPS

Đoạn mã Java 11+ minh họa một chương trình làm **HTTP client**. Nó không cần biết API có được gắn nhãn REST hay không: chương trình gửi request đúng **hợp đồng của endpoint** và đọc response.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ApiProtocolDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.shop.example/v1/products/P-42"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Protocol version: " + response.version());
        System.out.println("Content-Type: " +
            response.headers().firstValue("Content-Type").orElse("(none)"));

        if (response.statusCode() == 200) {
            System.out.println("JSON representation: " + response.body());
        } else {
            System.out.println("Xử lý response theo hợp đồng API");
        }
    }
}
```

Ở mức Java:

- **API Java** của `HttpClient` là giao diện thư viện để lập trình request.
- **HTTP** là giao thức mà đối tượng `HttpClient` sử dụng khi gửi lời gọi.
- URL `https://...` yêu cầu **HTTPS**, nên TLS/chứng chỉ được xử lý trong stack kết nối theo phiên bản tương ứng.
- Endpoint `/v1/products/P-42` có thể thuộc một **API thiết kế theo REST**, nhưng điều này tùy kiến trúc của server.

Với `404` hoặc `503`, Java `HttpClient` thông thường vẫn trả đối tượng `HttpResponse` để code đọc `statusCode()`; với DNS/TLS/kết nối thất bại, `send()` có thể ném exception. Ví dụ dùng host giả định và chưa có xác thực, parse/validate JSON, retry hoặc log production; cần bổ sung theo hợp đồng và môi trường thực tế.

## 20. Các hiểu lầm thường gặp

| Khẳng định | Đúng hay sai? | Cách hiểu chính xác |
|---|---|---|
| “HTTP và HTTPS là hai kiến trúc API khác nhau.” | **Sai** | Chúng sử dụng cùng ngữ nghĩa HTTP; HTTPS bổ sung bảo vệ truyền tải. |
| “Một HTTP API không dùng REST thì không thể dùng HTTPS.” | **Sai** | RPC, GraphQL và nhiều kiểu API khác vẫn dùng HTTPS. |
| “Mọi API đều là API web.” | **Sai** | API còn là giao diện thư viện, OS và nhiều hệ thống khác. |
| “REST chính là HTTP + JSON.” | **Sai** | REST là phong cách kiến trúc với nhiều ràng buộc; JSON là media type. |
| “Có HTTPS nghĩa là endpoint đã phân quyền đúng.” | **Sai** | TLS không tự kiểm tra quyền theo tài nguyên. |
| “Mã 404 chỉ tồn tại ở REST API.” | **Sai** | `404` là status HTTP. |
| “Cache và ETag chỉ dùng cho REST.” | **Sai** | Chúng là cơ chế của HTTP, API phù hợp nào cũng có thể sử dụng. |
| “Dùng HTTP/2 hay HTTP/3 thì không cần quan tâm method/status.” | **Sai** | Ngữ nghĩa HTTP được giữ; chủ yếu thay đổi cách truyền tải. |
| “HTTPS ngăn được server xử lý hai lần khi client retry POST.” | **Sai** | Muốn chống trùng phải có cơ chế nghiệp vụ/idempotency. |
| “Một API tài nguyên dùng GET/POST có thể là REST API.” | **Đúng, nhưng chưa đủ kết luận** | Phải xét cả các ràng buộc REST khác. |

## 21. Bài tập tự kiểm tra và gợi ý trả lời

### Tình huống 1: tên gọi chính xác

Bạn viết backend Java mở một endpoint `POST /v1/orders` trả JSON, dùng TLS. Người khác nói: “Chúng ta đang dùng HTTPS nên API đã là REST”.

**Gợi ý:** Không đúng. HTTPS chỉ bảo vệ HTTP khi truyền. API có thể áp dụng REST hoặc kiểu thiết kế khác; cần đánh giá các ràng buộc REST và cách tổ chức tài nguyên.

### Tình huống 2: API không có mạng

Chương trình gọi `List.add("item")` trong Java. Có phải API không? Có cần HTTP/HTTPS?

**Gợi ý:** Đây là API của thư viện Java. Không cần HTTP/HTTPS vì lời gọi trong chương trình không nhất thiết qua mạng.

### Tình huống 3: cùng endpoint nhưng hai định dạng

Client A gửi `Accept: application/json` và client B gửi `Accept: text/html` cùng URI. Nếu server hỗ trợ cả hai, có bắt buộc là hai resource khác nhau?

**Gợi ý:** Không. Đó có thể là hai representation của một resource; dùng `Content-Type` và `Vary` phù hợp khi cần.

### Tình huống 4: lỗi TLS

Java HttpClient báo không xác thực được chứng chỉ máy chủ trước khi gửi HTTP request. Bạn có status `401` hay `500` để xử lý không?

**Gợi ý:** Thường **không có HTTP response/status**, vì bước TLS đã thất bại; phải xử lý exception kết nối/bảo mật. Không nên tắt kiểm tra chứng chỉ.

### Tình huống 5: retry tạo đơn

Client gửi `POST`, server đã tạo đơn nhưng response bị mất. Có thể kết luận chưa tạo đơn vì chưa nhận `201` không?

**Gợi ý:** Không. Cần kiểm tra trạng thái/khóa tương quan hoặc dùng idempotency key đã được server hỗ trợ trước khi gửi lại.

### Tình huống 6: nhóm status

Một API GraphQL trên HTTPS trả HTTP `200` với payload chứa trường `errors`. Có mâu thuẫn vì “chỉ REST mới có status” không?

**Gợi ý:** Không. HTTP status và lỗi ở tầng GraphQL là hai cơ chế khác nhau; phải đọc hợp đồng GraphQL và HTTP response.

### Tình huống 7: cache

`GET` có `ETag` và cache nhận `304`. Tính năng này thuộc HTTP, REST, HTTPS hay riêng JSON?

**Gợi ý:** `ETag`/`If-None-Match` và `304` là cơ chế HTTP cache. Chúng hữu ích với API REST, có thể được truyền qua HTTPS và không phụ thuộc JSON.

## 22. Checklist trước khi gọi một dịch vụ qua HTTP

1. **Xác định API:** endpoint/operation, request schema, response schema và quy tắc nghiệp vụ đã rõ chưa?
2. **Xác định giao thức:** dùng HTTP method nào, URL ra sao, header/body cần gì, status nào có thể nhận?
3. **Bảo vệ kết nối:** dùng HTTPS, xác minh chứng chỉ, không lộ credential qua query/log hoặc redirect?
4. **Đánh giá kiểu thiết kế:** API hướng tài nguyên theo REST hay RPC/GraphQL/gRPC? Client đã theo đúng hợp đồng thay vì mặc định mọi API đều REST chưa?
5. **Đọc dữ liệu đúng:** `Content-Type`, `Accept`, JSON/schema, status và body có được kiểm tra?
6. **Cache và redirect:** có đọc `Cache-Control`, `ETag`, `304`, `Location` và hành vi theo redirect an toàn?
7. **Xử lý lỗi truyền tải:** phân biệt HTTP response `4xx/5xx` với lỗi DNS/TLS/timeout không có response?
8. **An toàn khi retry:** với thao tác thay đổi trạng thái, có cơ chế chống lặp hoặc tra cứu kết quả trước khi thử lại?

**Điểm cần ghi nhớ:** **API** là giao diện phần mềm; **HTTP** quy định request–response; **HTTPS** bảo vệ cách truyền HTTP; **REST** là phong cách kiến trúc cho tương tác tài nguyên. Một hệ thống có thể kết hợp cả bốn, nhưng hiểu từng khái niệm riêng mới giúp đọc chính xác URL, method, status, header và body, vận hành cache/redirect/content negotiation đúng nghĩa, bảo vệ đường truyền và xử lý lỗi tích hợp an toàn.
