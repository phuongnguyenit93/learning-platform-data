# Các thành phần trung gian và yêu cầu giữ đúng ngữ nghĩa HTTP

## 1. Vì sao các thành phần trung gian là một phần của hợp đồng API?

Trong một hệ thống tích hợp, client hiếm khi giao tiếp trực tiếp với tiến trình ứng dụng xử lý yêu cầu. Trước khi đến dịch vụ đích, một request có thể đi qua CDN, reverse proxy, Web Application Firewall (WAF), API gateway, load balancer hoặc proxy của service mesh. Response có thể đi ngược qua nhiều tầng tương tự.

Ví dụ, ứng dụng bán hàng gửi `POST /v1/payments` để thu tiền. API gateway giới hạn tốc độ, một proxy đặt timeout, dịch vụ thanh toán ghi nhận giao dịch, nhưng response bị mất trên đường quay về. Nếu gateway tự động gửi lại POST mà không có cơ chế chống trùng, người mua có thể bị thu tiền hai lần. Ngược lại, với `GET /v1/products`, CDN lưu cache đúng cách có thể giảm tải rất lớn cho hệ thống danh mục.

Các tầng trung gian tạo ra giá trị về **bảo mật, định tuyến, hiệu năng và độ tin cậy**; tuy nhiên, chúng cũng là điểm có thể làm sai ý nghĩa request–response nếu tự ý đổi method, status, header, nội dung hay hành vi retry. Đây là trọng tâm của bài **Các thành phần trung gian và yêu cầu giữ đúng ngữ nghĩa HTTP**, thuộc chương **Nền tảng HTTP và cấu trúc thông điệp** trong module `INTEGRATION_API_FUNDAMENTALS`.

Sau bài này, người học có thể:

- Phân biệt vai trò của forward proxy, reverse proxy, API gateway, load balancer, CDN và service mesh.
- Giải thích phần nào của thông điệp HTTP được phép biến đổi, phần nào phải giữ đúng ngữ nghĩa.
- Phân biệt **header theo từng kết nối** (*hop-by-hop*) với metadata cần truyền xuyên các tầng.
- Phân tích ảnh hưởng của cache, nén nội dung, chuyển hướng, timeout và retry đến hợp đồng API.
- Thiết kế các kiểm thử qua nhiều tầng để bảo đảm bảo mật, đúng dữ liệu và không tạo tác động nghiệp vụ ngoài ý muốn.

## 2. Một request đi qua những thành phần nào?

Một kiến trúc minh họa cho API công khai:

```mermaid
flowchart LR
    C[Mobile/Web Client] --> CDN[CDN / Edge Cache]
    CDN --> WAF[WAF / Reverse Proxy]
    WAF --> GW[API Gateway]
    GW --> LB[HTTP Load Balancer]
    LB --> S1[Orders Service A]
    LB --> S2[Orders Service B]
    S1 --> DB[(Orders DB)]
    S2 --> DB
    S1 -.-> M[Payment Service qua mesh proxy]
    S2 -.-> M
```

Không phải mọi hệ thống đều cần đầy đủ các tầng này; một sản phẩm có thể kết hợp nhiều chức năng trong cùng một dịch vụ, hoặc load balancer hoạt động ở tầng vận chuyển mà không hiểu HTTP. Khi xem xét lỗi, cần xác định **tầng nào thực sự đã nhận, chuyển tiếp, biến đổi hoặc tự tạo phản hồi**.

| Thành phần | Vai trò điển hình | Điểm cần lưu ý về HTTP |
|---|---|---|
| **Forward proxy** | Đại diện phía client truy cập máy chủ bên ngoài, kiểm soát egress | Xác định đích, hỗ trợ proxy authentication, tunnel hoặc chính sách outbound; không được âm thầm làm sai request. |
| **Reverse proxy** | Là điểm vào phía server; chuyển tiếp đến origin hoặc backend | Bảo toàn host/authority, phương thức, URI và metadata theo chính sách; trả lỗi upstream chính xác. |
| **Load balancer** | Phân phối lưu lượng sang nhiều instance | Loại hoạt động ở tầng 4 có thể chỉ xử lý kết nối; loại tầng 7 có thể đọc và biến đổi thông điệp HTTP. |
| **API gateway** | Xác thực, định tuyến, hạn mức, version, quan sát, đôi khi chuyển đổi hợp đồng | Phải có quy tắc rõ ràng khi thêm header, đổi URL, đổi status hoặc retry. |
| **CDN / HTTP cache** | Lưu và tái sử dụng phản hồi phù hợp | Phải tuân thủ `Cache-Control`, `Vary`, validator và ngữ cảnh quyền truy cập. |
| **WAF** | Phát hiện/chặn các mẫu request nguy hiểm | Có thể chủ động trả `403`; phải phân biệt phản hồi do WAF tạo với lỗi nghiệp vụ từ origin. |
| **Service mesh proxy / sidecar** | Quan sát, định tuyến và bảo vệ giao tiếp giữa các service | Timeout, retry, TLS và circuit breaking phải phù hợp ngữ nghĩa từng thao tác. |

Một proxy HTTP có thể biết method, URI, status và header. Một thành phần chỉ truyền byte qua TCP hoặc tunnel TLS thường không nhìn thấy nội dung HTTP đã mã hóa. Do đó, không nên giả định “load balancer đã sửa header” nếu tầng đó thực tế chỉ cân bằng kết nối TCP.

### Ba loại kết nối dễ nhầm

- **Client → proxy → origin:** Proxy HTTP có thể nhận, phân tích và chuyển tiếp thông điệp HTTP; thông điệp ở chặng sau có thể được mã hóa lại theo phiên bản giao thức khác.
- **HTTPS bị kết thúc ở edge:** Edge giải mã TLS của client, sau đó mở kết nối mới đến backend (có thể dùng TLS). Đây là một **ranh giới tin cậy** về nội dung và danh tính kết nối.
- **Tunnel (ví dụ `CONNECT`):** Proxy thiết lập đường hầm; khi tunnel hoạt động, nó thường chuyển byte thay vì diễn giải từng thông điệp HTTP bên trong.

## 3. “Giữ đúng ngữ nghĩa HTTP” có nghĩa là gì?

**Giữ đúng ngữ nghĩa** không có nghĩa mọi byte phải giống hệt giữa hai kết nối. HTTP cho phép các intermediary mã hóa lại thông điệp, quản lý kết nối, xử lý cache và trong một số trường hợp biến đổi biểu diễn. Điều bắt buộc là các thành phần phải giữ hoặc cố ý định nghĩa lại **ý nghĩa mà hai đầu đã thỏa thuận**.

Xét request:

```http
GET /v1/products/p_204?currency=VND HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access_token>
```

Client kỳ vọng một biểu diễn sản phẩm mà mình có quyền xem. Một reverse proxy có thể chuyển request sang `catalog.internal:8080`, đổi HTTP/2 thành HTTP/1.1 hoặc thêm trace ID; nhưng nó không nên âm thầm đổi `GET` thành lệnh ghi, bỏ `currency=VND`, làm mất header xác thực cần thiết, hoặc trả dữ liệu cá nhân của client khác từ cache.

Một bảng nguyên tắc thiết kế:

| Thành phần thông điệp/hợp đồng | Biến đổi thường hợp lệ khi được thiết kế đúng | Sai lệch cần tránh |
|---|---|---|
| **Method** | Giữ nguyên khi chuyển tiếp; chỉ đổi khi có quy tắc được công bố và phù hợp giao thức | Tự biến `POST` thành `GET` hoặc retry lệnh ghi không an toàn. |
| **Target URI / authority** | Viết lại tuyến nội bộ nhưng giữ đúng tài nguyên được yêu cầu | Làm rơi path, query hoặc định tuyến nhầm tenant. |
| **Request headers** | Loại header thuộc từng kết nối; thêm thông tin truy vết đáng tin cậy | Làm mất `Accept`, giả mạo `Authorization` hoặc tin header client tự khai là danh tính đã xác thực. |
| **Request body** | Chuyển tiếp đầy đủ hoặc biến đổi theo hợp đồng cụ thể | Cắt body, giải nén mà không cập nhật metadata hoặc thay nội dung đã ký. |
| **Status code** | Có thể trả status do gateway tạo khi chính gateway từ chối/lỗi | Đổi mọi lỗi thành `200 OK` hoặc biến timeout thành “nghiệp vụ thất bại”. |
| **Response headers** | Cập nhật framing, cache metadata hoặc Content-Encoding nếu biểu diễn thực sự đổi | Giữ `Content-Length` cũ sau nén, bỏ `Vary` gây trộn cache. |
| **Response body** | Cache/chuyển mã có quy tắc, giữ đúng media type và nội dung | Trả body ở những response không cho phép có body hoặc làm sai dữ liệu JSON. |

Các thành phần **được phép tạo response** của riêng mình, chẳng hạn gateway trả `401 Unauthorized` trước khi đi đến service. Điều này cần được ghi trong hợp đồng và quan sát được bằng log/trace để phía client biết lỗi từ lớp nào.

## 4. Định tuyến đến đúng tài nguyên: URI, Host và authority

URI nhận dạng đích mà client yêu cầu. Trong HTTP/1.1, request thường có request-target dạng đường dẫn và trường `Host`. Với HTTP/2/HTTP/3, giao thức dùng các pseudo-header như `:method`, `:scheme`, `:authority` và `:path` thay cho dòng bắt đầu HTTP/1.1. Proxy chuyển đổi giữa các phiên bản cần ánh xạ các thông tin này nhất quán.

Ví dụ bên ngoài:

```http
GET /v1/orders/o_204?include=items HTTP/1.1
Host: orders.example.test
Accept: application/json
```

Gateway có thể định tuyến tới backend theo một mapping nội bộ:

```text
Public route:  https://orders.example.test/v1/orders/o_204?include=items
Internal route: http://orders.internal:8080/orders/o_204?include=items
```

Việc bỏ prefix `/v1` có thể hợp lệ **nếu route được định nghĩa cụ thể** và backend vẫn hiểu đúng tài nguyên. Tuy nhiên, proxy không được vô tình:

- Xóa `?include=items` hoặc thay đổi cách diễn giải tham số có dấu ký tự đặc biệt.
- Làm lẫn hai hostname/tenant vốn có chính sách truy cập khác nhau.
- Tự giải mã hoặc chuẩn hóa đường dẫn không thống nhất với backend, dẫn đến vượt qua kiểm soát quyền.
- Chuyển người dùng tới host ngoài danh sách tin cậy chỉ vì một giá trị `Host` hoặc header chuyển tiếp do client cung cấp.

Cần quản lý nhất quán cách xử lý dấu gạch chéo, percent-encoding, dot-segments, chữ hoa/thường (nơi có phân biệt), query string và authority. Với URL đã ký, ngay cả thay đổi encoding tưởng vô hại cũng có thể làm sai chữ ký. Hợp đồng phải chỉ rõ URL nào là công khai, URL nào chỉ dùng nội bộ, và proxy có được quyền rewrite ở đâu.

## 5. Phương thức HTTP và tác động nghiệp vụ phải được giữ nguyên

HTTP method là một phần của hợp đồng về hành vi. Trung gian không được coi mọi request là thao tác có thể gửi lại tùy ý.

| Method | Ngữ nghĩa chính | Ảnh hưởng lên intermediary |
|---|---|---|
| `GET` | Đọc biểu diễn; safe và idempotent | Có thể cache/retry khi phù hợp, nhưng phải giữ quyền và độ mới dữ liệu. |
| `HEAD` | Metadata tương ứng GET, **không có response body** | Không tạo body kể cả khi status lỗi; không được diễn giải `Content-Length` như body của HEAD. |
| `POST` | Yêu cầu tài nguyên đích xử lý nội dung theo ngữ nghĩa được công bố | Không tự động retry lệnh tạo/thu tiền nếu không có bảo đảm chống trùng. |
| `PUT` | Đặt/thay thế trạng thái tài nguyên tại URI đích; idempotent | Có thể retry có điều kiện; vẫn phải giữ precondition và xử lý xung đột. |
| `PATCH` | Áp dụng tài liệu sửa đổi một phần | Không mặc định idempotent; tránh lặp patch kiểu “tăng số lượng”. |
| `DELETE` | Yêu cầu gỡ liên kết tài nguyên với chức năng hiện tại; idempotent | Kết quả lặp lại có thể đổi status; không suy ra lần đầu thất bại chỉ vì lần sau trả `404`. |
| `OPTIONS` | Hỏi khả năng giao tiếp được hỗ trợ | Gateway cần phân biệt preflight CORS với kiểm tra quyền thao tác thực tế. |

Ví dụ sai:

```text
Client → Gateway: POST /v1/payments
Gateway → Payments: POST /v1/payments
Payments: đã commit khoản thu
Gateway: timeout rồi tự retry POST
Payments: tạo khoản thu thứ hai
```

Đây là lỗi ngữ nghĩa nghiệp vụ ở tầng trung gian, dù nó có thể làm giảm tỷ lệ lỗi HTTP bề mặt. Với lệnh có tác động như thanh toán, gửi email hoặc tạo đơn, cần có **idempotency key được cả hệ thống thực thi đúng**, cơ chế kiểm tra trạng thái và chính sách retry đã thống nhất.

### Điều không được làm với GET

Một endpoint `GET /v1/orders/o_204/cancel` mà server thực sự hủy đơn là thiết kế sai. CDN, crawler, prefetcher hoặc công cụ giám sát có thể chủ động gọi GET. Nếu GET có tác động nghiệp vụ, những lần truy cập tưởng chỉ để đọc sẽ làm thay đổi trạng thái hệ thống. Phải chuyển sang command qua phương thức và tài nguyên phù hợp, ví dụ `POST /v1/orders/o_204/cancellation-requests`, đồng thời xác thực ý định và quyền.

## 6. Header theo kết nối và header mang ngữ nghĩa đầu-cuối

Một HTTP intermediary có thể tạo **kết nối mới** tới hop kế tiếp. Một số trường header có ý nghĩa **chỉ cho kết nối hiện tại** (*hop-by-hop*), không được chuyển tiếp như metadata đầu-cuối.

Trong HTTP/1.1, `Connection` có thể liệt kê tên các trường dành riêng cho hop hiện tại:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Connection: X-Hop-Debug
X-Hop-Debug: local-value
Accept: application/json
```

Khi proxy chuyển tiếp, nó phải xử lý các connection options theo HTTP, loại trường `X-Hop-Debug` được nêu trong `Connection` và loại chính trường `Connection` ở hop sau. Không được chuyển tiếp một trường chỉ dành cho kết nối hiện tại chỉ vì tên nó không quen thuộc. Các trường liên quan đến quản lý kết nối/framing như `Transfer-Encoding`, `Upgrade` và những cơ chế tương tự phải được xử lý theo phiên bản giao thức, không sao chép máy móc.

Đối với HTTP/2 và HTTP/3, đa số trường header riêng cho kết nối của HTTP/1.1 là **không hợp lệ**; `TE: trailers` là ngoại lệ cụ thể ở HTTP/2 theo quy tắc giao thức. Proxy chuyển đổi HTTP/1.1 ↔ HTTP/2 cần tạo lại framing/metadata hợp lệ cho từng phía. Không được giả định mọi cặp request-response qua proxy đều có byte header giống nhau.

### Các header cần phân biệt rõ

| Header/nhóm | Vai trò | Nguyên tắc khi qua intermediary |
|---|---|---|
| `Host` / `:authority` | Xác định authority đích | Định tuyến nhất quán, chống giả mạo host và nhầm tenant. |
| `Authorization` | Credential truy cập origin | Chỉ chuyển đến đích được phép; không log giá trị hoặc chuyển sang host lạ. |
| `Proxy-Authorization` | Credential cho proxy phù hợp | Không được coi là token truy cập ứng dụng đích. |
| `Accept`, `Accept-Language`, `Accept-Encoding` | Chọn biểu diễn | Giữ đúng hoặc cập nhật nếu proxy chủ động thương lượng lại; liên quan `Vary`. |
| `Content-Type` | Kiểu media của nội dung | Không được để `application/json` nếu thực tế body bị chuyển sang dạng khác. |
| `Content-Encoding` | Cách mã hóa biểu diễn | Nếu nén/giải nén phải cập nhật metadata tương ứng. |
| `Content-Length` | Độ dài nội dung được truyền theo quy tắc HTTP | Phải đúng với nội dung thực tế của message phù hợp từng trường hợp. |
| `ETag`, `Last-Modified` | Validator của biểu diễn | Không tái sử dụng validator sai khi nội dung/biến thể thay đổi. |
| `Cache-Control`, `Vary` | Quy tắc cache và chọn biến thể | Phải được tôn trọng bởi shared/private cache. |
| `traceparent` | Ngữ cảnh trace theo W3C | Có thể truyền theo chính sách tin cậy; không xem trace ID là bằng chứng xác thực. |

### Via và thông tin chuyển tiếp

HTTP có header chuẩn `Via` để ghi nhận những trung gian chuyển tiếp thông điệp và hỗ trợ chẩn đoán phiên bản/protocol hops theo RFC 9110. Các proxy khi chuyển tiếp theo vai trò được chuẩn quy định phải tạo/cập nhật thông tin `Via` thích hợp. Không nên dùng `Via` làm nguồn duy nhất để xác định danh tính người dùng hoặc thực thi quyền nghiệp vụ.

Header chuẩn `Forwarded` có thể mang thông tin `for`, `by`, `host`, `proto`; trong triển khai cũng thường có `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`. Đây là **metadata do các thành phần trung gian khai báo**, không tự chứng minh tính xác thực. Gateway chỉ nên tin chúng khi đến từ proxy được cấu hình tin cậy; cần loại bỏ/chuẩn hóa giá trị do client không tin cậy tự gửi trước khi thêm thông tin xác định.

Ví dụ, nếu service dùng `X-Forwarded-Proto: https` để tạo link tuyệt đối, nó phải biết header này đã được edge đáng tin đặt đúng. Tin một header giả mạo có thể làm ứng dụng tạo redirect sai hoặc bỏ qua kiểm tra HTTPS.

## 7. Giữ đúng body, framing và encoding

Proxy không nhất thiết phải gửi body theo cùng các khung byte trên cả hai kết nối. HTTP/1.1 có cách phân định nội dung qua framing; HTTP/2/HTTP/3 dùng cơ chế frame riêng. Dù chuyển giao thức, **nội dung mà client nhận phải phù hợp với metadata và ý nghĩa biểu diễn**.

### 7.1. `Content-Length` không được cũ sau khi biến đổi

Giả sử origin trả JSON chưa nén:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 62

{"id":"p_204","name":"Bottle","available":true,"price":249000}
```

Body JSON ASCII trong ví dụ dài đúng **62 octet**; trong HTTP thực tế `Content-Length` **phải bằng đúng số octet của body**. Nếu intermediary nén JSON bằng gzip, nội dung byte đã đổi. Nó phải gửi `Content-Encoding: gzip` và làm đúng framing/`Content-Length` của phiên bản mã hóa thực tế, hoặc bỏ `Content-Length` khi giao thức và cách gửi cho phép. Không giữ độ dài cũ hoặc giữ ETag/metadata biểu diễn không còn phù hợp.

**Không được nhầm**:

- `Content-Type` cho biết *loại dữ liệu* (ví dụ JSON).
- `Content-Encoding` cho biết *mã hóa nội dung* (ví dụ gzip).
- `Transfer-Encoding` trong HTTP/1.1 xử lý *framing theo kết nối* và có quy tắc chuyển tiếp riêng; nó không phải bản sao ý nghĩa của `Content-Encoding`.

Với `HEAD`, dù không có response body, server có thể trả `Content-Length` thể hiện độ dài nội dung của GET tương ứng nếu xác định chính xác. Với `204 No Content` và `304 Not Modified`, có những quy tắc đặc biệt về body và metadata; không được lấy quy tắc của response `200` áp đặt một cách máy móc.

### 7.2. Content negotiation và biến thể

Hai request cùng URL có thể chọn hai biểu diễn khác nhau:

```http
GET /v1/catalog/p_204 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Encoding: gzip
```

Nếu CDN nén phản hồi phụ thuộc `Accept-Encoding`, nó phải bảo đảm cache phân biệt biến thể theo chính sách phù hợp, thường qua `Vary: Accept-Encoding`. Khi nội dung còn phụ thuộc `Accept-Language` hoặc `Accept`, các header đó cũng có thể cần xuất hiện trong `Vary`. Không được trả body gzip cho client không hỗ trợ gzip, hoặc trả HTML khi client trông đợi JSON mà không có hợp đồng nội dung phù hợp.

Nếu phản hồi đã được ký hoặc có kiểm tra tính toàn vẹn ở tầng ứng dụng, một proxy **không thể tùy ý sửa body** mà bỏ qua quy tắc xác thực/chữ ký. Chuyển đổi representation đòi hỏi xem lại validator, digest, signature và khả năng tương thích client.

### 7.3. Response không mang body

Một số phản hồi hoặc phương thức có giới hạn rõ về content: `HEAD` không trả body; status `1xx`, `204` và `304` không mang nội dung phản hồi theo HTTP. Proxy không được bọc những phản hồi đó trong một JSON lỗi tùy ý hoặc “thêm body cho dễ debug”. `304` dùng để xác nhận bản cache còn phù hợp, không phải cơ hội gửi lại toàn bộ JSON.

## 8. Bảo toàn mã trạng thái và ý nghĩa lỗi

Một gateway có thể chủ động từ chối request vì chưa xác thực, quá hạn mức hoặc lỗi định tuyến. Client cần biết **lỗi thuộc giao thức, gateway, upstream hay nghiệp vụ**, và status phải mô tả đúng.

| Status | Tình huống thường gặp | Điều cần bảo toàn |
|---|---|---|
| `200 OK` | Đọc hoặc thao tác trả biểu diễn thành công | Không biến lỗi nghiệp vụ thành `200` chỉ để frontend “dễ xử lý”. |
| `201 Created` | Tạo tài nguyên | Nếu có `Location`, target phải nhất quán với URI công khai và quyền truy cập. |
| `202 Accepted` | Đã nhận để xử lý sau | Không hiểu là đã hoàn tất; cung cấp cách tra cứu trạng thái. |
| `204 No Content` | Thành công không có body | Không chèn JSON hoặc body tùy tiện. |
| `206 Partial Content` | Đáp ứng `Range` hợp lệ | Giữ `Content-Range`/byte range đúng với biểu diễn đã chọn. |
| `301` / `302` | Redirect có lịch sử xử lý method đặc biệt | Cẩn thận thay đổi method khi client theo redirect; không dùng bừa cho lệnh ghi. |
| `307` / `308` | Redirect bảo toàn method theo chuẩn | Bảo toàn phương thức và ngữ nghĩa body; bảo vệ credential khi chuyển host. |
| `304 Not Modified` | Tái xác thực cache | Không có body; cập nhật cache metadata đúng cách. |
| `401` / `403` | Chưa xác thực hoặc bị cấm | Không biến thành `404`/`200` tùy ý khi không có chính sách bảo mật rõ. |
| `404 Not Found` | Không tìm thấy hoặc cố ý che giấu tài nguyên | Phân biệt lỗi route của gateway với không tìm thấy ở backend khi chẩn đoán. |
| `409 Conflict` | Xung đột trạng thái nghiệp vụ | Không retry nguyên xi khi không xét nguyên nhân. |
| `429 Too Many Requests` | Rate limit | Tôn trọng `Retry-After` nếu có. |
| `502 Bad Gateway` | Gateway/proxy nhận phản hồi upstream không hợp lệ | Không tự kết luận tác động nghiệp vụ ở upstream chưa xảy ra. |
| `503 Service Unavailable` | Thành phần chưa sẵn sàng | Có thể dùng `Retry-After`; cân nhắc backoff. |
| `504 Gateway Timeout` | Gateway không nhận phản hồi upstream kịp | **Không chứng minh upstream đã rollback**. |

### Ví dụ: lỗi nghiệp vụ phải giữ ý nghĩa

Origin từ chối hủy đơn vì đơn đã giao:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "The order has already shipped"
}
```

Gateway không nên trả `200 OK` rồi bọc body thành `{"error": true}`, vì nhiều client, monitoring và chính sách retry dựa vào status HTTP. Nếu gateway cần biến đổi schema lỗi cho hợp đồng công khai, nó phải giữ **tính tương đương về ngữ nghĩa** và công bố mapping một cách nhất quán.

### Redirect không làm thay đổi ý định một cách bất ngờ

Giả sử `POST /v1/payments` được trả `302` đến host khác. Một số client có hành vi lịch sử chuyển request tiếp theo sang GET; điều đó có thể đánh mất body hoặc thay đổi ý định ban đầu. Nếu muốn chuyển hướng mà giữ method và body, `307 Temporary Redirect` hoặc `308 Permanent Redirect` thể hiện rõ ngữ nghĩa bảo toàn phương thức, nhưng vẫn phải đánh giá việc gửi lại credential, khả năng phát lại body và chính sách xử lý lệnh ghi. Tốt hơn là gateway thường định tuyến nội bộ tới backend đúng mà không buộc client vòng qua redirect để thực hiện thanh toán.

## 9. CDN và HTTP cache: nhanh nhưng phải trả đúng dữ liệu

Cache đúng cách giúp giảm độ trễ và tải origin. Cache sai cách có thể làm dữ liệu cũ, nhầm ngôn ngữ hoặc **rò rỉ thông tin giữa người dùng**. Khi một intermediary tự tạo phản hồi từ bản lưu, nó vẫn phải tuân thủ hợp đồng biểu diễn và quyền truy cập.

### 9.1. Các chỉ thị thường gặp

| Chỉ thị | Ý nghĩa khái quát | Ứng dụng |
|---|---|---|
| `Cache-Control: public, max-age=60` | Cho phép lưu ở shared cache khi các điều kiện khác phù hợp; tươi tối đa khoảng 60 giây | Danh mục sản phẩm công khai, chấp nhận độ trễ. |
| `Cache-Control: private` | Không để shared cache lưu; cache riêng có thể lưu nếu điều kiện cho phép | Dữ liệu phụ thuộc người dùng. |
| `Cache-Control: no-store` | Cache không được lưu thông điệp theo chỉ thị | Dữ liệu nhạy cảm hoặc khi chính sách yêu cầu không lưu. |
| `Cache-Control: no-cache` | Có thể lưu nhưng phải tái xác thực trước khi dùng lại | Dữ liệu cần kiểm tra độ mới. |
| `s-maxage` | Tuổi thọ trong shared cache theo hợp đồng caching | Cấu hình CDN độc lập với cache riêng khi cần. |
| `Vary: Accept-Encoding` | Phân biệt các phản hồi theo giá trị header chọn biểu diễn | Không trộn gzip với biến thể khác. |

**`no-cache` không đồng nghĩa với `no-store`.** Header `Authorization` cũng có quy tắc riêng đối với shared cache: không được giả định một phản hồi có xác thực được lưu dùng chung chỉ vì đó là GET. Cần tuân thủ RFC 9111 và thiết kế policy an toàn cho dữ liệu cá nhân hóa.

Cache key phải phân biệt tài nguyên theo các thành phần URI liên quan, host/authority, biến thể do `Vary` và những ranh giới khác mà chính sách của hệ thống đòi hỏi. Ví dụ `GET /v1/orders/o_204` cho người dùng A và B không được lấy chung một response riêng tư không được kiểm soát quyền chỉ vì đường dẫn giống nhau.

### 9.2. Conditional GET và ETag đi qua proxy

Lần đầu origin trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-p_204-v7"

{"id":"p_204","price":249000}
```

Khi bản lưu cần kiểm tra lại, intermediary hoặc client có thể gửi:

```http
GET /v1/products/p_204 HTTP/1.1
Host: api.example.test
If-None-Match: "product-p_204-v7"
```

Nếu biểu diễn chưa đổi, origin có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "product-p_204-v7"
Cache-Control: public, max-age=60
```

Proxy/cache sử dụng quy tắc HTTP để cập nhật metadata và tái sử dụng body đã lưu hợp lệ. Nó không nhận body mới từ `304`. Nếu biểu diễn đã đổi, origin trả `200` với body và validator mới.

Nếu proxy nén/chuyển đổi nội dung, validator và biến thể phải được quản lý đúng. Không gắn cùng một strong ETag cho hai biểu diễn có byte khác nhau rồi giả định client dùng `If-Match` hoặc `If-Range` vẫn nhận được bảo đảm về tính đồng nhất byte.

### 9.3. Cache không thay thế kiểm tra giao dịch

Giá hiển thị ở cache có thể đủ tốt cho trang danh mục; khi xác nhận đơn, hệ thống chịu trách nhiệm vẫn phải kiểm tra giá và tồn kho theo quy tắc nghiệp vụ. CDN không bảo đảm một ảnh chụp nhất quán xuyên Payments, Inventory và OMS. Nếu phản hồi cho phép dữ liệu trễ, hợp đồng nên nói rõ mức độ mới và bước kiểm tra lại khi nghiệp vụ cần kết quả có thẩm quyền.

## 10. Timeout, retry và sự không chắc chắn qua nhiều hop

Một request có thể chạy qua nhiều ngân sách thời gian: client đặt timeout 5 giây, gateway 4 giây, service 3 giây, và mỗi service còn gọi hệ thống phụ. Nếu cấu hình thiếu thống nhất, gateway có thể trả lỗi trước khi backend ghi xong hoặc ngược lại.

Ví dụ:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant O as Orders Service
    participant P as Payments
    C->>G: POST /orders + Idempotency-Key
    G->>O: POST /orders
    O->>P: Thu tiền theo paymentIntentId
    P-->>O: Đã ghi nhận thanh toán
    Note over G,O: Gateway hết thời gian chờ
    G-->>C: 504 Gateway Timeout
    Note over O: OMS có thể tiếp tục xử lý sau 504
    O-->>G: Response thành công nhưng đã quá trễ
```

**`504` là thông tin về thất bại quan sát tại gateway**, không phải bản án cuối cùng về giao dịch nghiệp vụ. Nếu gateway hoặc client gửi lại POST với một key mới, nguy cơ trùng lặp sẽ tăng.

Quy tắc thiết kế:

1. **Phân biệt yêu cầu idempotent:** GET/HEAD có thể retry có giới hạn khi phù hợp. Với POST/PATCH có tác động, chỉ retry nếu hợp đồng cho phép an toàn.
2. **Dùng định danh ý định:** Idempotency key hoặc operation ID phải được giữ **nguyên** giữa các lần retry cùng một hành động nghiệp vụ; backend phải thực thi chống trùng, không chỉ gateway.
3. **Có cơ chế truy vấn trạng thái:** Khi mất response, client cần kiểm tra một nguồn có thẩm quyền bằng operation ID, tránh đoán rằng giao dịch thất bại.
4. **Có ngân sách chung:** Timeout, số lần retry, backoff, jitter và `Retry-After` phải tránh khuếch đại tải khi upstream chậm.
5. **Quan sát từng hop:** Biết gateway đã chuyển tiếp, upstream có nhận, có commit không và response đã mất ở đâu thông qua logs/traces được liên kết.

### Retry ở gateway đặc biệt dễ bị bỏ sót

Một client có thể đã triển khai chống retry POST, nhưng proxy hoặc service mesh lại có cấu hình retry tự động cho tất cả `5xx` hoặc timeout. Khi kiểm tra hợp đồng, cần rà soát **mọi tầng** có thể phát lại lệnh. “Client chỉ gửi một request” không đủ để bảo đảm service chỉ nhận một request.

## 11. Ranh giới bảo mật và danh tính qua proxy

### 11.1. TLS termination và kết nối giữa các tầng

HTTPS bảo vệ kết nối giữa client với điểm kết thúc TLS. Nếu TLS được kết thúc ở reverse proxy, đoạn proxy → backend là kết nối khác và cần chính sách bảo vệ tương ứng, thường là TLS hoặc mạng nội bộ được kiểm soát theo mô hình rủi ro. Việc client thấy biểu tượng HTTPS không chứng minh tự động mọi kết nối nội bộ đều đã mã hóa.

Gateway cần xác thực token và truyền danh tính theo hợp đồng đã tin cậy. Backend không được chấp nhận một header tự đặt như `X-User-Role: admin` chỉ vì nó xuất hiện trong request; phải biết header do thành phần tin cậy xác lập, được bảo vệ trên đường đi, và quyền thực sự được kiểm tra.

### 11.2. Tin cậy vào IP và host một cách có điều kiện

`X-Forwarded-For` có thể chứa một chuỗi IP qua nhiều proxy. Nếu trực tiếp dùng giá trị đầu tiên do client có thể tự gửi, hệ thống rate limit hoặc kiểm soát truy cập theo IP có thể bị đánh lừa. Cần xác định proxy nào được phép ghi header, chuẩn hóa/loại dữ liệu không tin cậy, và tính địa chỉ nguồn theo chuỗi hop đã xác minh.

Tương tự, ứng dụng không nên dùng `Host` hoặc `X-Forwarded-Host` không được xác minh để tạo link đặt lại mật khẩu, URL callback hoặc redirect đến domain ngoài danh sách cho phép. Đây là vấn đề bảo mật lẫn toàn vẹn hợp đồng URI.

### 11.3. Phân tích HTTP không nhất quán tạo lỗ hổng

Nếu proxy và backend diễn giải khác nhau một thông điệp HTTP/1.1 mơ hồ, ví dụ các trường framing `Content-Length` và `Transfer-Encoding` xung đột hoặc xuất hiện bất thường, có thể dẫn đến **request smuggling** hoặc nhầm ranh giới giữa hai request. Các tầng phải tuân thủ quy tắc parsing/framing nghiêm ngặt, từ chối thông điệp không hợp lệ và không tái diễn giải thành một request khác khi chuyển tiếp.

Các trường hợp cần chú ý khi thiết kế kiểm thử: header trùng, độ dài không hợp lệ, ký tự điều khiển trong header, URI được mã hóa nhiều lớp, path traversal, kích thước header/body vượt giới hạn và sự khác biệt giữa HTTP/1.1 và HTTP/2. Không cần công bố chi tiết cấu hình bảo vệ nhạy cảm trong hợp đồng công khai, nhưng phải xác nhận các tầng xử lý nhất quán.

### 11.4. Những dữ liệu không nên đi qua trung gian một cách vô điều kiện

- Token/secret: không ghi nguyên vào log, không tự gửi đến host mới khi redirect.
- Cookie và thông tin phiên: không dùng lại sai miền, path hoặc tenant; kiểm tra `Secure`, `HttpOnly`, `SameSite` khi phù hợp với trình duyệt.
- Dữ liệu cá nhân hóa: không cache công khai nếu chưa có quy tắc an toàn.
- Header nội bộ mang danh tính: chỉ tiếp nhận từ thành phần đã được xác thực và cho phép.
- Đường dẫn callback/webhook: không mở kết nối đến địa chỉ nội bộ hoặc origin không tin cậy chỉ vì dữ liệu người gọi yêu cầu.

## 12. Hiệu năng và độ tin cậy: tối ưu không được làm hỏng hợp đồng

Các tầng trung gian thường được bổ sung để nâng hiệu năng: giữ kết nối, multiplex HTTP/2, nén dữ liệu, cache edge, phân phối tải và bảo vệ upstream. Nhưng mỗi tối ưu có điều kiện áp dụng.

| Tối ưu | Lợi ích | Rủi ro nếu thiếu hợp đồng |
|---|---|---|
| Connection pooling / keep-alive | Giảm thiết lập kết nối | Sai ranh giới thông điệp có thể ảnh hưởng request kế tiếp. |
| HTTP/2 multiplexing | Nhiều stream trên một kết nối | Cần xử lý đúng pseudo-header, flow control và giới hạn stream. |
| Nén response | Tiết kiệm băng thông | Sai `Content-Encoding`, `Content-Length`, `Vary` hoặc validator. |
| Edge caching | Giảm độ trễ và tải origin | Dữ liệu cũ hoặc lộ phản hồi cá nhân hóa. |
| Load balancing | Phân phối tải, tăng khả năng sẵn sàng | State/phiên nội bộ không nhất quán; health check không phản ánh đủ nghiệp vụ. |
| Timeout và circuit breaker | Hạn chế chờ kéo dài, tránh lỗi lan rộng | Không có response chưa chắc backend chưa thực hiện lệnh. |
| Rate limiting | Bảo vệ hạ tầng | Client cần nhận `429`/`Retry-After` nhất quán, tránh retry đồng loạt. |
| Retry ở mesh/gateway | Có thể phục hồi lỗi tạm thời | Lặp tác động ở POST/PATCH nếu không có idempotency. |

Một health check `GET /health` phù hợp khi chỉ quan sát và không gây thay đổi nghiệp vụ. Tuy nhiên, HTTP `200` từ reverse proxy không tự chứng minh hệ thống thanh toán phụ thuộc đang hoạt động đầy đủ; nên phân biệt liveness, readiness và kiểm tra nghiệp vụ theo yêu cầu vận hành.

## 13. Theo dõi một request xuyên nhiều tầng

Khi phát sinh lỗi, câu hỏi thực tế là: “Phản hồi này do đâu tạo ra, và request gốc đã được xử lý đến đâu?”. Cần gắn kết dữ liệu quan sát qua các tầng.

### Ví dụ phân tích trace

Một khách gửi:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: 9f37c62c-8c22-49b3-bde4-5f791ba3cf90
Content-Type: application/json
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

{"cartId":"cart_204"}
```

Các log có thể tương ứng:

| Tầng | Quan sát | Ý nghĩa |
|---|---|---|
| Edge | Request nhận lúc 10:00:00.000; xác thực và chuyển tiếp | Chứng minh edge thấy request, chưa chứng minh OMS commit. |
| Gateway | Gửi upstream lúc 10:00:00.020; deadline 3 giây | Biết thời điểm chuyển tiếp và ngưỡng chờ. |
| OMS | Tiếp nhận operation key, tạo bản ghi xử lý | Có dấu vết idempotency; chưa chắc kết quả cuối. |
| OMS/DB | Commit đơn `o_204` lúc 10:00:02.700 | Tác động nghiệp vụ đã được xác nhận tại nguồn. |
| Gateway | Hết hạn chờ và trả `504` lúc 10:00:03.000 | Gateway không nhận kịp response. |
| Client | Nhận `504` và đánh dấu chưa xác định | Phải tra cứu theo key/operation ID thay vì tạo lệnh mới. |

Dữ liệu ở bảng **chỉ minh họa** một chuỗi sự kiện có thể xảy ra. Trong vận hành thật, cần đồng bộ thời gian và kết nối logs/traces một cách thích hợp; dấu thời gian giữa máy có thể sai lệch. `traceparent` phục vụ truy vết, còn idempotency key giúp nhận diện ý định nghiệp vụ. Không dùng trace ID làm khóa chống trùng khi chưa có hợp đồng và nơi lưu bền vững.

Các metric hữu ích: tỷ lệ `4xx`/`5xx` theo tầng tạo, cache hit/miss, latency theo hop, upstream timeout, số retry, số lần request bị chặn WAF/rate limit, số lỗi sai encoding và tỷ lệ idempotency replay.

## 14. Kiểm thử hợp đồng qua intermediary

Kiểm thử trực tiếp service chưa đủ: API công khai vận hành **qua toàn bộ chuỗi proxy/gateway/cache**. Test cần đi từ endpoint mà client thật sử dụng, đồng thời đối chiếu với kết quả có thẩm quyền từ backend.

| Bài kiểm thử | Cách kiểm tra | Kết quả kỳ vọng |
|---|---|---|
| **Định tuyến URI** | Gửi cùng method và query qua gateway; dùng ký tự cần percent-encode | Backend nhận đúng tài nguyên và tham số, không nhầm tenant. |
| **Method semantics** | Thử GET, HEAD, POST, PUT, PATCH theo hợp đồng | Method không bị thay ngoài ý muốn; HEAD không có body. |
| **Status mapping** | Origin trả `201`, `202`, `204`, `409`, `429`, `503` | Gateway giữ/ánh xạ nhất quán ý nghĩa; không “bọc `200`”. |
| **Hop-by-hop fields** | Gửi HTTP/1.1 `Connection` kèm trường được liệt kê | Trường chỉ theo kết nối không bị chuyển tiếp như end-to-end metadata. |
| **Compression** | Gọi với và không có `Accept-Encoding: gzip` | Content-Encoding, length, Vary, body và validator hợp lệ. |
| **Conditional GET** | ETag khớp/không khớp | `304` không có body; bản cache đúng; `200` có dữ liệu mới khi cần. |
| **Private cache** | Hai người/tenant gọi cùng URI với quyền khác nhau | Không nhận dữ liệu của nhau; shared cache tuân thủ chính sách. |
| **Range request** | Gọi GET với `Range` tới tệp được hỗ trợ | `206` và `Content-Range` phù hợp, không trả vùng byte sai. |
| **Redirect** | Test `307`/`308` và link chuyển host | Method/body được giữ đúng; không phát tán credential sang host lạ. |
| **Timeout sau commit** | Mô phỏng mất response giữa backend và gateway | Client thấy chưa xác định; không tạo trùng giao dịch khi phục hồi. |
| **Retry nhiều tầng** | Gateway/mesh và client cùng có cơ chế retry | Tổng tác động nghiệp vụ vẫn đúng theo idempotency contract. |
| **Forwarded metadata** | Thử giả mạo `X-Forwarded-For`/`Host` từ internet | Quyết định quyền/IP/redirect không tin giá trị do client giả mạo. |
| **HTTP version conversion** | Gọi HTTP/1.1 và HTTP/2 qua cùng edge | Cùng method/target/biểu diễn/ngữ nghĩa; không rò connection-specific headers. |
| **Parsing bất thường** | Header trùng, framing xung đột, đường dẫn mã hóa bất thường trong test an toàn | Các tầng từ chối nhất quán hoặc xử lý theo quy tắc rõ ràng. |

Một công cụ thử nhanh header:

```bash
curl -i --max-time 10 \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/products/p_204'
```

Để thử HEAD:

```bash
curl -I --max-time 10 \
  'https://api.example.test/v1/products/p_204'
```

Các URL thuộc miền `example.test` trong bài chỉ là ví dụ, không phải dịch vụ đang hoạt động. Khi chạy với hệ thống thật, dùng môi trường thử nghiệm và credential được quản lý an toàn. Kết quả `curl` quan sát từ phía client cần được đối chiếu log/trace của gateway và backend khi điều tra sự cố.

## 15. Bài tập tình huống: gateway, CDN và dịch vụ đơn hàng

Một nhóm triển khai kiến trúc: Mobile Client → CDN → API Gateway → Orders Service. Họ đề xuất các cấu hình sau:

1. CDN cache mọi response `GET /v1/orders/{id}` trong 10 phút với key chỉ gồm path.
2. Gateway tự retry mọi request khi upstream trả `504`, kể cả `POST /v1/orders`.
3. Reverse proxy nén response JSON bằng gzip nhưng giữ nguyên `Content-Length` và strong `ETag` do origin tạo cho body chưa nén.
4. Gateway đổi mọi `409 Conflict` từ Orders Service thành `200 OK` với body `{"success":false}`.
5. Backend dùng `X-Forwarded-For` đầu tiên để quyết định giới hạn theo IP dù client được phép gửi header đó.
6. API trả `GET /v1/orders?limit=50` cùng header cache công khai, còn đơn hàng riêng đòi hỏi xác thực.

**Câu hỏi:** Với mỗi cấu hình, hãy chỉ ra rủi ro ngữ nghĩa HTTP hoặc bảo mật, và đề xuất điều chỉnh. Trường hợp nào có nguy cơ tạo tác động nghiệp vụ trùng? Trường hợp nào có nguy cơ lộ dữ liệu?

**Gợi ý giải quyết:**

- **(1)** Cache mọi đơn riêng theo path có thể trả dữ liệu của người dùng/tenant khác, đồng thời gây dữ liệu cũ. Cần phân quyền ở origin/gateway và chính sách `private`/`no-store` hoặc cấu hình shared cache được phân tách đúng, dựa trên quy tắc RFC 9111; không dùng cache key path đơn thuần.
- **(2)** `504` không chứng minh backend chưa ghi đơn. Cấm retry POST mù quáng; dùng idempotency key bền vững, tra cứu trạng thái, giới hạn số lần và thời hạn retry.
- **(3)** Nén thay đổi nội dung byte nên phải điều chỉnh `Content-Encoding`, framing/`Content-Length`, `Vary: Accept-Encoding` và validator phù hợp; cần kiểm tra chữ ký/digest nếu có.
- **(4)** `409` truyền đạt xung đột trạng thái; đổi thành `200` làm client, metric và retry hiểu sai. Giữ `409` hoặc công bố mapping thật sự bảo toàn ngữ nghĩa cùng schema lỗi.
- **(5)** Header chuyển tiếp phải được chuẩn hóa bởi proxy tin cậy; backend chỉ dựa vào chuỗi hop đã xác minh. Không coi header tùy ý do client gửi là IP xác thực.
- **(6)** GET danh mục công khai có thể cache theo chính sách phù hợp; GET đơn hàng riêng phải tuân thủ quyền và cache riêng. Không có quy tắc duy nhất áp cho mọi GET chỉ vì cùng phương thức.

**Bài tập mở rộng:** Vẽ lại chuỗi kết nối với các điểm kết thúc TLS và deadline của từng tầng. Thiết kế một thử nghiệm “upstream commit rồi mất response” và mô tả làm sao chứng minh duy nhất một đơn hàng được tạo dù gateway có thể retry. Sau đó lập một bảng contract test dành riêng cho `ETag`, `304`, `Accept-Encoding` và dữ liệu của hai tenant.

## 16. Những điểm cần ghi nhớ

**Thành phần trung gian có thể thay đổi cách thông điệp được vận chuyển, nhưng phải giữ đúng ngữ nghĩa HTTP và hợp đồng nghiệp vụ.** URI, method, status, header và representation mang thông tin mà client và server dựa vào để quyết định; việc proxy làm hỏng một thành phần có thể gây từ lỗi hiển thị đến giao dịch trùng hoặc rò dữ liệu.

Cần phân biệt rõ **hop-by-hop** với metadata mang ý nghĩa giữa các đầu giao tiếp; tôn trọng caching và content negotiation; bảo vệ thông tin danh tính qua TLS/proxy; kiểm soát redirect, timeout và retry; đặc biệt không suy ra thao tác thất bại chỉ vì gateway trả `504`. Một API tích hợp đáng tin cậy được kiểm thử **qua chính chuỗi thành phần mà người dùng thật đi qua**, với bằng chứng về cả response HTTP và trạng thái nghiệp vụ cuối cùng.

**Tài liệu tham khảo:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (method, status, intermediaries, header, representation); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (cache và conditional requests); [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) (message framing và parsing); [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114) (phiên bản giao thức); [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239) (metadata chuyển tiếp); [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288) (quan hệ liên kết); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (biểu diễn lỗi); [W3C Trace Context](https://www.w3.org/TR/trace-context/) (tracing xuyên tầng).
