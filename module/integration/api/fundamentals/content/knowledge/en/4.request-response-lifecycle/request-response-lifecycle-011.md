# Diễn giải một cuộc trao đổi request–response từ đầu đến cuối

> **Chương:** Vòng đời request–response và ranh giới lỗi qua mạng  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Một lời gọi API tưởng như đơn giản: ứng dụng gửi một request và nhận một response. Nhưng từ lúc người dùng nhấn nút đến khi ứng dụng hiển thị kết quả, dữ liệu có thể đi qua thư viện HTTP, DNS, kết nối mạng, TLS, proxy, API gateway, dịch vụ nghiệp vụ, cơ sở dữ liệu và các dịch vụ phụ thuộc. Ở từng chặng, request có thể bị từ chối, chậm hoặc mất phản hồi. **Không nhận được response không đồng nghĩa server chưa làm gì**, còn **nhận HTTP thành công không nhất thiết chứng minh toàn bộ nghiệp vụ đã hoàn tất**.

Trong học phần `INTEGRATION_API_FUNDAMENTALS`, API được xem là **hợp đồng giao tiếp giữa các hệ thống**. Hiểu vòng đời request–response là nền tảng để thiết kế cách trao đổi dữ liệu, ngữ nghĩa HTTP, thông báo lỗi, phiên bản, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích theo nhu cầu tích hợp.

Sau bài này, bạn có thể:

1. Kể lại các giai đoạn của một cuộc trao đổi từ lúc client chuẩn bị yêu cầu tới khi nó xử lý phản hồi.
2. Phân biệt **ranh giới mạng**, **ranh giới HTTP** và **ranh giới nghiệp vụ**; hiểu mỗi phản hồi chứng minh điều gì.
3. Đọc request/response gồm method, URL, header, body, status code và metadata tương quan.
4. Xác định điểm lỗi có thể xảy ra ở DNS, kết nối, TLS, gateway, service, lưu dữ liệu và đường trả response.
5. Giải thích timeout, retry, idempotency và sự không chắc chắn của một yêu cầu có tác dụng phụ.
6. Thiết kế ví dụ hợp đồng, đo độ trễ và viết tiêu chí chấp nhận cho một hành trình request–response.

## 1. “Một lần gọi API” thực chất gồm những gì?

Ở mức khái niệm, **request** là thông điệp bên yêu cầu gửi tới một hệ thống để thực hiện thao tác hoặc tra cứu; **response** là thông điệp hệ thống trả lại về kết quả xử lý theo giao thức và hợp đồng. Với HTTP, client thường khởi tạo yêu cầu và server phát phản hồi tương ứng.

Một lần gọi HTTP **không phải** một giao dịch nguyên tử trên mọi hệ thống. Nó chỉ là một cuộc trao đổi qua mạng; xử lý nghiệp vụ có thể bao gồm nhiều thao tác nội bộ, ghi dữ liệu hoặc gọi API khác. Với xử lý bất đồng bộ, response đầu tiên thậm chí chỉ xác nhận **yêu cầu đã được tiếp nhận**, còn kết quả cuối đến sau.

### 1.1. Ví dụ dẫn dắt: tạo yêu cầu giao hàng

Giả sử hệ thống bán hàng có dịch vụ `order-service`. Khi nhân viên kho xác nhận đã đóng gói, `order-service` gửi yêu cầu đến API hãng vận chuyển:

> “Hãy tiếp nhận yêu cầu tạo vận đơn cho lần giao của đơn `order-8245`. Nếu phải gửi lại do đứt mạng, chỉ xử lý cùng một ý định theo cơ chế chống trùng đã thống nhất.”

Hãng vận chuyển xử lý việc tạo vận đơn bất đồng bộ. Nó nhận request, tạo mã theo dõi yêu cầu, trả `202 Accepted` và cho phép truy vấn trạng thái sau đó. Đây là tình huống **giả định để học**, không phải hợp đồng của một hãng vận chuyển cụ thể.

Một hành trình có thể gồm:

1. Kho ghi nhận đóng gói; `order-service` quyết định cần tạo vận đơn.
2. Client xây request HTTP với dữ liệu, thông tin xác thực và khóa chống gửi trùng.
3. Thư viện HTTP tìm đường kết nối và chuyển request qua mạng.
4. Gateway và dịch vụ vận chuyển xác thực, phân quyền, kiểm tra dữ liệu và quy tắc nghiệp vụ.
5. Server tiếp nhận bền vững một yêu cầu xử lý, tạo kết quả HTTP `202`.
6. Response quay qua các chặng mạng; client giải mã, lưu ID theo dõi và hiển thị “đang tạo vận đơn”.
7. Client tiếp tục tra cứu hoặc nhận thông báo kết quả cuối: tạo thành công hay thất bại.

Bước (7) **không nằm trong cùng một request–response ban đầu**, nhưng cần được mô tả để hợp đồng phục vụ trọn vẹn mục tiêu nghiệp vụ.

## 2. Các tác nhân và ranh giới trên đường đi

Một hệ thống điển hình có thể trông như sau:

```mermaid
flowchart LR
    U[Nhân viên kho] --> C[Ứng dụng / order-service]
    C --> L[HTTP client]
    L -->|DNS, kết nối, TLS, HTTP| G[Reverse proxy / API gateway]
    G -->|HTTP / RPC nội bộ| S[Shipping service]
    S --> D[(Cơ sở dữ liệu)]
    S --> Q[Hàng đợi xử lý]
    Q --> W[Worker tạo vận đơn]
    W --> D
    S -->|HTTP response| G
    G -->|HTTP response| L
    L --> C
```

Đây là **một cấu hình minh họa**, không phải tất cả API đều cần gateway, hàng đợi hoặc nhiều dịch vụ. Trong môi trường nhỏ, client có thể gọi thẳng một server; ở môi trường lớn, một request có thể đi qua nhiều lớp proxy và dịch vụ.

| Thành phần | Trách nhiệm trong cuộc trao đổi | Điều cần tránh hiểu nhầm |
| --- | --- | --- |
| **Người dùng / hệ thống kích hoạt** | Khởi phát một mục tiêu nghiệp vụ. | Người dùng không nhất thiết trực tiếp gửi HTTP request. |
| **API consumer / HTTP client** | Tạo request, quản lý credential, deadline, nhận và diễn giải response. | Client không thể biết chắc tác dụng phụ chỉ từ việc có/không có kết nối. |
| **DNS và mạng** | Hỗ trợ tìm endpoint và vận chuyển các gói dữ liệu. | Kết nối thành công không chứng minh server đã xử lý nghiệp vụ. |
| **TLS endpoint / reverse proxy / gateway** | Có thể kết thúc TLS, định tuyến, kiểm tra sơ bộ, áp giới hạn tải. | Proxy có thể tự tạo response; không phải mọi HTTP status đều do service nghiệp vụ phát. |
| **Dịch vụ API** | Thực thi hợp đồng: xác thực, phân quyền, validation, xử lý hoặc điều phối yêu cầu. | HTTP `2xx` có thể có nhiều ngữ nghĩa khác nhau tùy hợp đồng. |
| **DB / hệ thống phụ thuộc** | Lưu dữ liệu hoặc thực hiện thao tác hỗ trợ nghiệp vụ. | Ghi thành công ở một hệ thống không tự đồng bộ mọi bản sao. |
| **Worker bất đồng bộ** | Tiếp tục thực hiện công việc sau phản hồi tiếp nhận. | Response `202` không phải kết quả cuối của worker. |

Trong vận hành, mỗi lớp có thể có **timeout, log, metric và người sở hữu riêng**. Khi sự cố xảy ra, cần xác định lỗi nằm ở chặng nào thay vì gọi chung “API lỗi”.

## 3. Bước đầu tiên: quyết định thao tác và xây request

Trước cả việc gửi byte nào qua mạng, bên gọi phải biết mình đang **tra cứu dữ liệu**, **yêu cầu thay đổi**, hay **gửi thông báo**. Cách lựa chọn method, tài nguyên, payload và phản hồi phải xuất phát từ ý nghĩa nghiệp vụ.

### 3.1. Cấu tạo một HTTP request

Ví dụ request tạo yêu cầu vận đơn:

```http
POST /v1/shipment-requests HTTP/1.1
Host: shipping.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: shipment-attempt-8245
X-Request-Id: req-8245-01

{
  "shipmentRequestId": "shipment-attempt-8245",
  "orderId": "order-8245",
  "recipient": {
    "name": "Nguyen Van A"
  },
  "package": {
    "weightGrams": 850
  }
}
```

Các header và đường dẫn trên là **ví dụ giả định**; `Idempotency-Key` và `X-Request-Id` cần được provider hỗ trợ/định nghĩa trong hợp đồng. Một SDK hoặc thư viện HTTP thực tế có thể tự sinh `Host`, tính độ dài nội dung, nén hoặc chọn phiên bản HTTP.

| Thành phần | Vai trò | Điều phải xác định trong hợp đồng |
| --- | --- | --- |
| **Method**: `POST` | Yêu cầu server xử lý dữ liệu theo ngữ nghĩa tài nguyên. | Tác dụng phụ, việc tạo tài nguyên, tính idempotent nếu có. |
| **Request target**: `/v1/shipment-requests` | Xác định tài nguyên/giao diện được gọi. | Version, quy tắc định danh, đường dẫn, tham số và method hợp lệ. |
| **Host / địa chỉ đích** | Chọn tên dịch vụ sẽ kết nối. | Môi trường, endpoint, chính sách DNS/TLS và định tuyến. |
| **Authorization** | Mang thông tin xác thực hoặc quyền truy cập theo cơ chế đã chọn. | Cách cấp token, phạm vi quyền, hết hạn và xoay credential. |
| **Content-Type** | Nói body **được gửi** ở dạng nào. | JSON/schema, mã hóa ký tự, định dạng dữ liệu. |
| **Accept** | Nêu những representation client có thể chấp nhận. | Cách server chọn định dạng trả về nếu hỗ trợ nhiều loại. |
| **Idempotency-Key** | Giúp server nhận ra các lần gửi lại của cùng một ý định theo hợp đồng riêng. | Phạm vi khóa, thời hạn giữ, cách so sánh payload và phản hồi khi trùng. |
| **X-Request-Id** | Hỗ trợ ghép log và điều tra một tương tác. | Quy tắc tạo/truyền ID; không đồng nghĩa khóa idempotency. |
| **Body JSON** | Dữ liệu cần để xử lý yêu cầu. | Kiểu, trường bắt buộc, giới hạn kích thước, validation và quyền sử dụng. |

### 3.2. Những kiểm tra nên thực hiện ở client

Client nên xác minh dữ liệu đầu vào cơ bản để phát hiện lỗi sớm, ví dụ trọng lượng là số nguyên dương và mã lần giao đã được cấp. Nhưng **validation phía client không thay thế validation phía server**: bên nhận vẫn phải kiểm tra mọi giá trị, quyền và điều kiện nghiệp vụ theo dữ liệu có thẩm quyền.

Client cũng cần xác định **deadline** (hạn chờ tổng thể), quy tắc retry, cách lưu `shipmentRequestId` và thông tin nào phải đi theo request để phục hồi sau lỗi. Không nên sinh mã ý định mới cho mỗi lần gửi lại của cùng một lần giao.

### 3.3. Phân biệt URL, query parameter, header và body

- **Path** thường định danh tài nguyên/nhóm tài nguyên, ví dụ `/v1/shipments/{id}`.
- **Query parameter** thường biểu đạt bộ lọc, phân trang hoặc tùy chọn truy vấn, ví dụ `?status=IN_TRANSIT&limit=20`.
- **Header** mang metadata giao thức hoặc hợp đồng, ví dụ xác thực, content negotiation và điều kiện truy vấn.
- **Body** mang representation/dữ liệu của thao tác, chẳng hạn thông tin yêu cầu tạo vận đơn.

Không gửi token bí mật trong URL nếu có thể dùng cơ chế xác thực chuẩn hơn: URL có thể xuất hiện trong lịch sử, log, referrer và các công cụ giám sát. Khi thiết kế request chứa dữ liệu cá nhân, chỉ gửi phần dữ liệu cần thiết và sử dụng kênh truyền được bảo vệ.

## 4. Từ client tới server: tên miền, kết nối và TLS

Đây là phần nhiều lập trình viên không nhìn thấy vì thư viện HTTP xử lý hộ. Tuy vậy, hiểu nó giúp phân biệt lỗi mạng với lỗi nghiệp vụ.

### 4.1. Tìm đích và thiết lập đường truyền

Với một endpoint HTTPS điển hình:

1. **Phân giải tên**: client cần biết địa chỉ mạng cho tên miền. Có thể lấy từ DNS cache, resolver, cấu hình hệ thống hoặc cơ chế khám phá dịch vụ.
2. **Thiết lập hoặc tái sử dụng kết nối**: với HTTP/1.1 và HTTP/2 qua TCP, client thiết lập hoặc dùng lại kết nối TCP; có thể đi qua proxy. HTTP/3 thường dùng QUIC trên UDP với cách thiết lập khác.
3. **Bắt tay TLS**: với HTTPS, hai bên xác lập kênh mã hóa và client kiểm tra chứng thư/tên máy chủ theo cấu hình tin cậy. TLS có thể kết thúc ở edge gateway, sau đó dịch vụ nội bộ giao tiếp qua kênh khác cần được bảo vệ phù hợp.
4. **Gửi request HTTP**: thư viện mã hóa phần đầu và body theo phiên bản giao thức được thương lượng.
5. **Nhận response**: trả header/status và có thể một body, tùy method, status và ngữ nghĩa hợp đồng.

Thời gian phân giải DNS hay bắt tay TLS **không xuất hiện ở mọi request**. Kết nối có thể được tái sử dụng; HTTP/2 có thể ghép nhiều stream trên một kết nối, HTTP/3 dùng QUIC. Khi đo hiệu năng, cần phân biệt kết nối mới và kết nối tái sử dụng.

### 4.2. Một số loại lỗi trước khi service nghiệp vụ được gọi

| Giai đoạn | Lỗi có thể gặp | Ý nghĩa khi chẩn đoán |
| --- | --- | --- |
| DNS | Không phân giải được tên, quá thời gian tìm tên. | Client chưa có đường tới endpoint; service nghiệp vụ có thể chưa nhận gì. |
| Kết nối | Từ chối kết nối, không có đường mạng, kết nối bị reset. | Chưa thể kết luận request có tới proxy/server hay không chỉ từ một thông báo lỗi chung. |
| TLS | Chứng thư không hợp lệ, tên miền không khớp, không thương lượng được bảo mật. | Kênh bảo mật không hình thành; không nên vô hiệu hóa kiểm tra chứng thư để “chữa lỗi”. |
| Proxy/gateway | Không định tuyến được, giới hạn tải, upstream không khả dụng. | Response có thể do gateway tạo trước khi service nghiệp vụ xử lý. |
| Truyền body | Mất kết nối khi đang upload. | Server có thể nhận một phần hoặc toàn bộ body; chỉ log phía server mới giúp xác định. |

**HTTP status code** chỉ có khi có HTTP response hợp lệ. Lỗi DNS, lỗi TLS hay một TCP reset không mặc nhiên là `500`, `502` hoặc `504`; thư viện client thường ném lỗi giao tiếp riêng. Mã HTTP do proxy trả cần được phân biệt với lỗi truyền tải không có response.

## 5. Gateway, proxy và các chính sách ở ranh giới

Trước khi tới mã nghiệp vụ, request có thể đi qua reverse proxy, load balancer, WAF hoặc API gateway. Các thành phần này thường đảm nhận **định tuyến**, **xác thực sơ bộ**, **giới hạn tần suất**, **giới hạn kích thước**, **ghi log** hoặc **truyền metadata truy vết**.

Ví dụ:

- Một gateway có thể trả `413 Content Too Large` nếu body vượt giới hạn cấu hình, trước khi service đọc được dữ liệu.
- Gateway có thể trả `429 Too Many Requests` theo chính sách tần suất; `Retry-After` có thể cung cấp hướng dẫn thời gian thử lại khi được cấu hình.
- Gateway có thể trả `502 Bad Gateway` nếu nhận phản hồi upstream không hợp lệ, hoặc `504 Gateway Timeout` khi không nhận kịp phản hồi từ upstream.
- Gateway có thể kiểm tra token trước khi định tuyến, nhưng service vẫn cần thực thi **phân quyền nghiệp vụ** phù hợp đối với tài nguyên và tenant.

Những hành vi này phải nhất quán với hợp đồng được công bố: nếu gateway và service trả hai schema lỗi hoàn toàn khác nhau, consumer khó phân loại lỗi và phục hồi.

### 5.1. Trust boundary khi có nhiều proxy

Một header như `X-Forwarded-For` có thể ghi lại địa chỉ client qua proxy, nhưng ứng dụng không nên mặc nhiên tin mọi header do client tự gửi. Cần cấu hình các **proxy tin cậy** và cách lấy địa chỉ/IP gốc theo hạ tầng. Tương tự, token, trace ID và các header bảo mật phải được xử lý đúng ranh giới để tránh spoofing hoặc lộ dữ liệu.

## 6. Server nhận request: phân tích, xác thực và phân quyền

Khi request tới service, hành trình xử lý thường bao gồm nhiều lớp logic. Thứ tự cụ thể phụ thuộc framework và thiết kế; đây là một trình tự minh họa.

### 6.1. Đọc và kiểm tra thông điệp

Server nhận method, target, header và body, sau đó kiểm tra:

1. **Giới hạn giao thức**: body có vượt kích thước cho phép không, Content-Type có được hỗ trợ không?
2. **Khả năng giải mã**: JSON có hợp lệ, encoding có đúng, payload có thể parse không?
3. **Schema/validation**: có đủ trường, đúng kiểu, đúng miền giá trị và giới hạn độ dài không?
4. **Xác thực** (*authentication*): ai đang gọi, credential có hợp lệ và còn hạn không?
5. **Phân quyền** (*authorization*): danh tính đó có được yêu cầu tạo vận đơn cho đơn hàng/tenant này không?
6. **Điều kiện nghiệp vụ**: đơn đã đóng gói, chưa có vận đơn đang hoạt động cho cùng lần giao, kho và địa chỉ phù hợp?

Thứ tự có thể thay đổi để tối ưu bảo mật và chi phí. Ví dụ nhiều hệ thống xác thực sớm trước khi đọc một body lớn; một gateway có thể kiểm tra giới hạn kích thước trước service.

### 6.2. Phân biệt lỗi kỹ thuật và lỗi nghiệp vụ

| Tình huống | Phân loại | Phản hồi HTTP thường có thể xem xét |
| --- | --- | --- |
| JSON hỏng hoặc request không đúng định dạng | Không thể hiểu yêu cầu | `400 Bad Request`. |
| Loại media không được hỗ trợ | Không thể giải mã theo hợp đồng | `415 Unsupported Media Type`. |
| Thiếu/không hợp lệ thông tin xác thực | Chưa được xác thực | `401 Unauthorized`; lưu ý tên HTTP có thể gây hiểu nhầm. |
| Có danh tính nhưng không được phép thực hiện | Không đủ quyền | `403 Forbidden`. |
| Dữ liệu hợp cú pháp nhưng vi phạm validation nghiệp vụ | Không đáp ứng quy tắc nội dung | Có thể là `422 Unprocessable Content` hoặc mã được hợp đồng quy định. |
| Yêu cầu xung đột với trạng thái hiện có | Conflict | `409 Conflict` khi phù hợp. |
| Quá tải theo rate limit | Giới hạn tần suất | `429 Too Many Requests`. |
| Server gặp sự cố không dự kiến | Lỗi phía server | `500 Internal Server Error` hoặc mã thích hợp khác. |

**Không có ánh xạ duy nhất từ mọi lỗi nghiệp vụ sang một mã HTTP.** Provider phải chọn mã phản ánh ngữ nghĩa, tài liệu hóa schema lỗi ổn định và cung cấp thông tin giúp consumer quyết định sửa dữ liệu, chờ, thử lại hay chuyển hỗ trợ.

### 6.3. Ví dụ response khi từ chối do dữ liệu

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://shipping.example.test/problems/invalid-package",
  "title": "Package information is invalid",
  "status": 422,
  "code": "INVALID_PACKAGE_WEIGHT",
  "detail": "Trọng lượng kiện hàng phải lớn hơn 0.",
  "requestId": "req-8245-01"
}
```

Đây là **schema lỗi minh họa** sử dụng media type Problem Details. Các trường mở rộng như `code` hoặc `requestId` cần được hợp đồng định nghĩa. Không trả stack trace, credential hoặc dữ liệu nhạy cảm trong thông báo lỗi.

## 7. Thực thi nghiệp vụ và tương tác với hệ thống phụ thuộc

Sau validation, server vẫn chưa chắc đã hoàn tất yêu cầu. Service có thể phải:

- Đối chiếu ID đơn hàng và quyền của đối tác với nguồn tin cậy.
- Kiểm tra khóa idempotency và trạng thái của ý định đã gửi trước đó.
- Ghi hồ sơ yêu cầu vận đơn vào DB.
- Đưa công việc vào hàng đợi để worker tạo vận đơn sau.
- Gọi một dịch vụ khác, kiểm tra kết quả hoặc phối hợp nhiều trạng thái.

Trong ví dụ đang xét, server cần xác định **đã tiếp nhận ở mức nào** trước khi trả `202`. Một hợp đồng đáng tin cậy có thể cam kết rằng khi trả `202`, yêu cầu và mã theo dõi đã được lưu bền vững để có thể tiếp tục xử lý. Nhưng **mã `202` tự nó không bảo đảm mức bền vững này**; phải có mô tả rõ trong hợp đồng và triển khai.

### 7.1. Ranh giới giao dịch không kéo dài tự động qua mạng

Ví dụ một service ghi DB thành công rồi bị mất kết nối trước khi trả response. Bên gọi chỉ thấy timeout; **không thể kết luận DB chưa ghi**. Nếu service còn gọi một hệ thống khác, những hệ thống đó cũng có thể đã xử lý một phần.

Một transaction của DB chỉ bảo đảm điều đã được DB đó cam kết trong phạm vi của nó. Nó không tự bao trùm một request HTTP bên ngoài, message broker, email hay các DB độc lập. Những luồng nhiều bước cần trạng thái trung gian, outbox, xử lý bù hoặc đối soát theo nghiệp vụ.

### 7.2. Tác dụng phụ xảy ra trước hay sau response?

Có ba mô hình thường gặp:

| Mô hình | Response đầu tiên có thể nói gì? | Điều cần làm rõ |
| --- | --- | --- |
| **Đồng bộ hoàn tất** | `201 Created` khi tài nguyên thực sự đã tạo theo hợp đồng. | Tác dụng phụ nào đã được cam kết, có phiên bản/URI để đọc lại không? |
| **Bất đồng bộ được tiếp nhận** | `202 Accepted` và `operationId` hoặc `statusUrl`. | Thời gian xử lý, trạng thái cuối, lỗi cuối, tra cứu và thông báo. |
| **Thực hiện một phần nhiều bước** | Có thể trả trạng thái riêng của quy trình. | Những bước nào hoàn tất, có rollback/bù trừ không, dữ liệu có thể quan sát ở đâu? |

Đừng viết `status: SUCCESS` trong body chỉ vì hệ thống đã đưa công việc vào queue. Hãy phân biệt `ACCEPTED` / `PROCESSING` / `SUCCEEDED` / `FAILED` hoặc những trạng thái tương đương được hai bên thống nhất.

## 8. Server tạo HTTP response: status, header và body

Nếu request hợp lệ và hồ sơ xử lý được ghi nhận theo hợp đồng, server tạo response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/shipment-requests/shipment-attempt-8245
Cache-Control: no-store
X-Request-Id: req-8245-01

{
  "shipmentRequestId": "shipment-attempt-8245",
  "processingStatus": "PENDING",
  "statusUrl": "/v1/shipment-requests/shipment-attempt-8245"
}
```

| Thành phần | Vai trò trong response |
| --- | --- |
| **HTTP status** | Thông báo kết quả xử lý **của lần trao đổi HTTP** theo ngữ nghĩa được chuẩn và hợp đồng xác định. |
| **Content-Type** | Cho biết dạng representation trong body trả về. |
| **Location** | Có thể chỉ URI liên quan tài nguyên/điểm theo dõi theo quy ước API; ý nghĩa phụ thuộc status và hợp đồng. |
| **Cache-Control** | Hướng dẫn các cache; với dữ liệu nhạy cảm/trạng thái không nên lưu tùy tiện, `no-store` là một lựa chọn. |
| **X-Request-Id** | Giúp phía nhận và vận hành tìm trace/log của cuộc trao đổi này. |
| **Body** | Mang ID, trạng thái, dữ liệu hoặc lỗi theo schema thống nhất. |

`Content-Type` là thông tin **trong response**; `Accept` là yêu cầu lựa chọn dạng dữ liệu từ client. Hai header không thay thế nhau. Trong HTTP có các response không có body, chẳng hạn `204 No Content`; vì vậy client cần xử lý theo status và hợp đồng, không luôn giả định `response.json()` sẽ có JSON.

### 8.1. Một số status thường liên quan vòng đời

| Status | Tình huống thường gặp | Cần hiểu đúng |
| --- | --- | --- |
| `200 OK` | Trả kết quả truy vấn hoặc thao tác thành công có representation. | Xem schema để biết dữ liệu có phải kết quả nghiệp vụ cuối không. |
| `201 Created` | Tài nguyên được tạo thành công. | Nên làm rõ URI/ID và trạng thái mới theo hợp đồng. |
| `202 Accepted` | Tiếp nhận xử lý nhưng chưa nhất thiết hoàn tất. | Client cần cách theo dõi hoặc xác định kết quả cuối. |
| `204 No Content` | Thành công nhưng không có nội dung phản hồi. | Không cố giải mã body JSON. |
| `304 Not Modified` | Kết quả kiểm tra điều kiện cache: representation chưa đổi theo validator. | Không phải lỗi; thường không có body của representation. |
| `400/401/403/404/409/422` | Các loại yêu cầu, quyền, tài nguyên hoặc trạng thái không phù hợp. | Phân loại dựa trên ngữ nghĩa, không dùng một mã cho mọi tình huống. |
| `429 Too Many Requests` | Client vượt giới hạn đã áp dụng. | Cân nhắc `Retry-After` và backoff nếu hợp đồng hỗ trợ. |
| `500 Internal Server Error` | Lỗi server không dự kiến. | Không chứng minh tác dụng phụ chưa xảy ra. |
| `502 Bad Gateway` | Gateway nhận phản hồi upstream không hợp lệ hoặc gặp lỗi phía upstream theo xử lý gateway. | Có thể xảy ra sau khi upstream đã thực hiện một phần. |
| `503 Service Unavailable` | Dịch vụ tạm không khả dụng. | Có thể kèm `Retry-After`; cần giới hạn retry. |
| `504 Gateway Timeout` | Gateway chờ upstream quá hạn. | Không chứng minh upstream chưa xử lý hay đã rollback. |

Không trộn lẫn **mã lỗi truyền tải** (ví dụ TLS thất bại), **mã HTTP** (ví dụ `503`) và **mã lỗi nghiệp vụ** trong body (ví dụ `INSUFFICIENT_STOCK`). Client có thể cần cả ba tầng để quyết định hành động.

## 9. Response đi ngược qua mạng và được client xử lý

Server tạo được response chưa có nghĩa client đã nhận. Response còn có thể:

1. Đi qua proxy/gateway, nơi có thể thêm header, nén hoặc áp chính sách.
2. Được vận chuyển qua kết nối mạng đang hoạt động.
3. Được thư viện client đọc phần đầu, sau đó đọc body theo cơ chế streaming/buffering phù hợp.
4. Được ứng dụng kiểm tra status, Content-Type, schema và dữ liệu.
5. Được chuyển thành hành vi nghiệp vụ: lưu `shipmentRequestId`, cập nhật trạng thái “đang xử lý”, tiếp tục polling hoặc đợi event.

### 9.1. Nhận header chưa đồng nghĩa đã đọc đủ body

Với response lớn hoặc streaming, client có thể nhận status và header trước khi tải xong body. Kết nối bị ngắt giữa chừng có thể khiến body JSON không đầy đủ hoặc file tải xuống bị thiếu. Vì vậy, các phép đo **time to first byte**, **thời gian nhận header**, **thời gian đọc hết body** và **thời gian parse** là những mốc khác nhau.

Ứng dụng cần xử lý body bị cắt, sai Content-Type hoặc dữ liệu không khớp schema. Nhận `200 OK` ở header không bảo đảm ứng dụng đã có đủ dữ liệu hợp lệ để sử dụng.

### 9.2. “Client đã nhận response” vẫn khác “người dùng đã thấy”

Sau khi client parse thành công, ứng dụng còn có thể phải cập nhật DB của chính nó, làm mới cache hoặc giao diện. Một API call thành công chưa chứng minh nhân viên kho đã thấy mã vận đơn. Nếu yêu cầu nghiệp vụ cần xác nhận hiển thị, phải định nghĩa thêm mốc quan sát ở client/UI, độc lập với mốc hoàn tất HTTP.

## 10. Sơ đồ trình tự của một cuộc trao đổi

Sơ đồ tổng hợp các bước chính của **request–response đầu tiên** và ranh giới với xử lý bất đồng bộ tiếp theo:

```mermaid
sequenceDiagram
    autonumber
    actor User as Nhân viên kho
    participant App as Order Service
    participant Net as HTTP client / mạng
    participant Edge as Gateway
    participant API as Shipping API
    participant DB as CSDL / Queue
    User->>App: Xác nhận đã đóng gói
    App->>App: Chuẩn bị JSON, token, deadline, idempotency key
    App->>Net: POST /v1/shipment-requests
    Note over Net,Edge: DNS, kết nối, TLS (nếu cần)
    Net->>Edge: HTTP request
    Edge->>Edge: Kiểm tra routing / giới hạn
    Edge->>API: Chuyển request
    API->>API: Parse, xác thực, phân quyền, validation
    API->>DB: Lưu yêu cầu theo quy tắc idempotency
    DB-->>API: Đã ghi nhận
    API-->>Edge: 202 + requestId + PENDING
    Edge-->>Net: HTTP response
    Net-->>App: Response đã nhận, parse thành công
    App-->>User: Đang tạo vận đơn
    Note over App,API: Kết quả cuối sẽ có trong lần trao đổi khác
    App->>API: GET trạng thái theo requestId (sau đó)
    API-->>App: SUCCEEDED + shipmentId (khi hoàn tất)
    App-->>User: Hiển thị mã vận đơn
```

Đây là **một hành trình hợp lệ theo giả định**. Nếu gateway từ chối token, service sẽ chưa được gọi. Nếu server đã lưu request nhưng response mất trên đường về, phía client có thể chỉ thấy timeout dù công việc đã được chấp nhận. Các nhánh lỗi phải được đưa vào thiết kế, không chỉ một đường thành công trong sơ đồ.

## 11. Ranh giới lỗi: điều gì có thể biết chắc?

Một lỗi nhìn từ client cần được phân tích theo **điểm cuối mà ta có bằng chứng**.

| Chặng lỗi | Client có thể quan sát | Điều có thể khẳng định | Điều **không** thể tự suy ra |
| --- | --- | --- | --- |
| DNS không phân giải | Lỗi tên miền, không có HTTP response. | Chưa có địa chỉ phù hợp để kết nối trong lần thử này. | API nghiệp vụ đang lỗi. |
| Kết nối/TLS không thành công | Lỗi kết nối hoặc xác thực máy chủ. | Chưa có cuộc trao đổi HTTP hoàn chỉnh qua kết nối đó. | Mọi bản sao của request trong các lần retry đều chưa được xử lý. |
| Gateway từ chối với response | HTTP `401`, `413`, `429`… | Tầng trả status đã ra quyết định theo chính sách của nó. | Service nghiệp vụ đã chạy; cần xem nguồn response. |
| Service trả lỗi validation | HTTP `4xx` và body lỗi. | Server đã đọc đủ để đánh giá yêu cầu theo hợp đồng. | Có thể tự retry cùng payload mà không cần sửa lỗi. |
| Service đang xử lý rồi timeout ở client | Timeout hoặc abort, không có response hoàn chỉnh. | Client không nhận kết quả trong hạn. | Provider chưa thực hiện thao tác, đã rollback hoặc chưa ghi DB. |
| Gateway trả `504` | Response timeout do gateway. | Gateway không nhận kịp upstream trong hạn của nó. | Upstream chưa hoàn tất tác dụng phụ. |
| Server trả `202` | HTTP response hợp lệ kèm ID. | Request đã được chấp nhận theo mức hợp đồng công bố. | Nghiệp vụ cuối đã thành công. |
| Server trả `201` nhưng body bị ngắt | Có thể thấy status nhưng parse body lỗi. | Server đã phát status tạo thành công theo hợp đồng của nó. | Client đã có đủ mã/representation; cần đường tra cứu nếu thiếu. |
| Client parse thành công nhưng cập nhật local thất bại | Ứng dụng log lỗi sau network. | Response đã tới ứng dụng. | Dữ liệu local/UI đã nhất quán với server. |

### 11.1. Tình huống nguy hiểm nhất: mất response sau khi ghi

Giả định:

```text
10:00:00.000  Client gửi POST tạo yêu cầu vận đơn (khóa K).
10:00:00.120  Provider nhận, kiểm tra, ghi nhận yêu cầu K.
10:00:00.180  Provider phát HTTP 202 + requestId.
10:00:00.190  Kết nối mạng bị cắt trước khi client nhận đủ response.
10:00:02.000  Client hết hạn chờ và chỉ nhìn thấy timeout.
```

Từ phía client: **không biết** server đã làm gì. Từ phía provider: yêu cầu K đã được ghi nhận. Nếu client tạo khóa K2 và gửi một yêu cầu nghiệp vụ mới, có nguy cơ tạo trùng. Cách đúng phụ thuộc hợp đồng: gửi lại **cùng ý định và khóa K**, hoặc tra cứu theo mã nghiệp vụ ổn định, hoặc đối soát trước khi tiếp tục.

### 11.2. Client hủy request có hủy được nghiệp vụ không?

`AbortController`, đóng trình duyệt, mất mạng hoặc timeout ở proxy có thể ngừng chờ response và cắt một phần truyền dữ liệu. **Chúng không tự rollback một transaction đã commit hoặc ngừng worker đã nhận việc**. Nếu nghiệp vụ cần hủy thật sự, phải có thao tác hủy riêng và quy tắc chấp nhận hủy theo trạng thái hiện tại.

## 12. Timeout là ngân sách thời gian của nhiều chặng

Một cuộc gọi có thể tiêu tốn thời gian ở DNS, mở kết nối, TLS, upload request, chờ service xử lý, nhận response và parse body. Khi có proxy hay downstream API, mỗi lớp có thể áp timeout riêng.

| Loại giới hạn | Nó theo dõi điều gì? | Hệ quả nếu vượt |
| --- | --- | --- |
| **Connect timeout** | Thời gian để thiết lập kết nối theo client/thư viện. | Có thể chưa gửi được request qua kết nối đó. |
| **TLS handshake timeout** | Thời gian hoàn thành bắt tay bảo mật, nếu được cấu hình riêng. | Kết nối bảo mật chưa sẵn sàng. |
| **Read / response timeout** | Thời gian chờ phản hồi hoặc dữ liệu, theo cách thư viện định nghĩa. | Không nhận đủ response trong hạn; server có thể đã xử lý. |
| **Total deadline** | Tổng thời gian client sẵn sàng dành cho cuộc trao đổi hoặc cả chuỗi retry. | Client ngừng chờ; không nói lên kết quả nghiệp vụ cuối. |
| **Gateway/upstream timeout** | Thời gian proxy chờ service phía sau. | Proxy có thể trả `504` hoặc đóng kết nối theo cấu hình. |
| **Business deadline** | Hạn để tác vụ nghiệp vụ hoàn tất theo yêu cầu. | Có thể chuyển trạng thái trễ hạn, xử lý lỗi/bù trừ hoặc đối soát. |

**Không có cấu hình “timeout = 5 giây” tự động áp dụng đồng nhất cho mọi thư viện**. Một số thư viện chỉ giới hạn thời gian chờ đọc, một số hỗ trợ tổng deadline, và vài tầng có thể tiếp tục công việc sau khi client hết hạn. Đội thiết kế phải tài liệu hóa tầng nào áp hạn nào.

### 12.1. Ví dụ ngân sách thời gian

Giả sử một hành trình người dùng có ngân sách **3 giây** cho lần trao đổi ban đầu (số liệu **chỉ minh họa**, chưa phải SLO). Nếu gọi thêm API phụ thuộc, phải chừa thời gian cho kết nối, xử lý và trả response. Không thể cấp cho mỗi downstream timeout 3 giây rồi kỳ vọng cả chuỗi vẫn dưới 3 giây.

Với hai bước tuần tự có độ trễ `L1` và `L2`, thời gian thực tế xấp xỉ:

\[
L_{\mathrm{total}} = L_{\mathrm{client}} + L_{\mathrm{network}} + L_{\mathrm{gateway}} + L_1 + L_2 + L_{\mathrm{return}}
\]

Cần cộng cả overhead đo/parse và thời gian chờ hàng đợi khi đáng kể. Nếu có nhiều lời gọi song song, tổng thời gian thường phụ thuộc nhánh chậm nhất cộng phần xử lý khác; không đơn giản là tổng các lời gọi. Chính sách timeout, retry và caching cần phục vụ **ngân sách đầu cuối**, không chỉ tối ưu từng service riêng lẻ.

### 12.2. Retry đúng cách

Retry chỉ nên áp dụng khi có lý do lỗi có thể phục hồi, trong giới hạn thời gian và tải cho phép:

- **GET** thường có ngữ nghĩa an toàn về tác dụng phụ theo HTTP, nhưng vẫn cần giới hạn retry để không gây quá tải hoặc vượt rate limit.
- **POST có tác dụng phụ** phải có hợp đồng idempotency, tra cứu kết quả hoặc quy tắc khác bảo đảm gửi lại an toàn; không retry mù quáng sau mọi timeout.
- Lỗi **validation hoặc không đủ quyền** thường cần sửa dữ liệu/credential trước khi thử lại.
- Với `429` hoặc `503`, xem hướng dẫn `Retry-After` nếu được gửi và áp dụng chính sách backoff phù hợp.
- Retry nên có **backoff, jitter, số lần tối đa, tổng deadline và khả năng dừng khi kết quả cuối đã rõ**.

Nếu nhiều lớp cùng tự động retry (SDK, gateway, service), số lần gọi tới downstream có thể tăng mạnh. Cần phối hợp chính sách giữa các tầng.

## 13. Idempotency: giữ nguyên ý định qua nhiều lần gửi

**Idempotency** trong bối cảnh một thao tác nghiệp vụ là bảo đảm việc gửi lại cùng yêu cầu theo quy tắc đã thống nhất **không tạo thêm tác dụng phụ không mong muốn**. Phải phân biệt:

- **Idempotent theo HTTP**: ví dụ `PUT` và `DELETE` được định nghĩa là idempotent theo ngữ nghĩa method, nhưng response của các lần gọi không nhất thiết giống nhau và ứng dụng vẫn cần kiểm soát cạnh tranh.
- **Idempotent theo nghiệp vụ**: một API tạo vận đơn dùng `POST` có thể hỗ trợ khóa idempotency, nhờ đó gửi lại cùng ý định không tạo thêm vận đơn. Đây là **cam kết ứng dụng**, không phải bảo đảm mặc định của mọi `POST`.

Ví dụ:

```text
Lần 1: POST /v1/shipment-requests
        Idempotency-Key: shipment-attempt-8245
        → Provider ghi nhận yêu cầu, response bị mất.

Lần 2: POST /v1/shipment-requests
        Idempotency-Key: shipment-attempt-8245
        → Provider trả kết quả của cùng ý định theo hợp đồng.
```

Những câu hỏi phải chốt:

1. Khóa áp dụng theo consumer, tenant, loại tài nguyên hay phạm vi nào?
2. Khóa tồn tại bao lâu; sau khi hết hạn, gửi lại có thể tạo ý định mới không?
3. Nếu cùng khóa nhưng payload khác, hệ thống trả lỗi gì?
4. Nếu lần đầu còn đang xử lý, lần sau nhận trạng thái nào?
5. Nếu phản hồi đầu bị mất, có thể tra cứu theo mã yêu cầu bền vững không?
6. Nếu đơn có **nhiều lần giao hợp lệ**, cách phân biệt từng `shipmentAttemptId` là gì?

**`X-Request-Id`, trace ID và khóa idempotency không phải một**. Request ID thường đổi theo từng lần gửi và giúp truy vết; khóa idempotency phải giữ ổn định cho cùng ý định nghiệp vụ theo hợp đồng.

## 14. Những vòng đời request–response không nhất thiết sửa dữ liệu

Không phải API nào cũng là `POST`. Một lời gọi tra cứu cũng có vòng đời tương tự: xây request, kết nối, định tuyến, xác thực, đọc dữ liệu, tạo response, parse và hiển thị. Nhưng ngữ nghĩa an toàn, cache và điều kiện đọc có thể khác.

### 14.1. Ví dụ GET và caching có điều kiện

Client truy vấn trạng thái vận đơn:

```http
GET /v1/shipments/ship-501 HTTP/1.1
Host: shipping.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Một response có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "shipment-501-repr-v17"
Cache-Control: private, max-age=30

{
  "shipmentId": "ship-501",
  "status": "IN_TRANSIT",
  "sourceVersion": 17
}
```

Nếu client có validator phù hợp, nó có thể gửi:

```http
GET /v1/shipments/ship-501 HTTP/1.1
Host: shipping.example.test
If-None-Match: "shipment-501-repr-v17"
```

Khi điều kiện khớp và representation được xác định là chưa thay đổi, server có thể trả `304 Not Modified` mà không gửi lại representation. Đây là **phản hồi kiểm tra điều kiện**, không phải lỗi nghiệp vụ.

Ví dụ này dùng cache riêng trong thời gian ngắn **chỉ để minh họa**. Với trạng thái vận chuyển hoặc dữ liệu nhạy cảm, cần lựa chọn `Cache-Control` theo độ mới yêu cầu, phạm vi người dùng, quyền truy cập và nguy cơ chia sẻ dữ liệu. `ETag` là validator của representation HTTP; **không tự đồng nhất** với version nghiệp vụ trừ khi provider định nghĩa rõ.

### 14.2. Kết quả đọc có thể cũ hơn nguồn

API `GET` có thể đọc từ cache hoặc read replica. Việc client nhận `200 OK` không chứng minh đã đọc trạng thái cập nhật mới nhất tại nguồn nếu hợp đồng không cam kết điều đó. Nếu một thao tác ghi vừa hoàn tất và người dùng cần đọc thấy thay đổi của chính mình, phải thống nhất bảo đảm **read your writes** hoặc đường đọc phù hợp.

## 15. Bảo mật xuyên suốt vòng đời

Một request đi qua nhiều ranh giới tin cậy. Bảo mật không chỉ là đặt token trong header.

| Giai đoạn | Yêu cầu bảo mật cần cân nhắc |
| --- | --- |
| **Tạo request** | Không đặt token bí mật hoặc dữ liệu nhạy cảm trong URL; giới hạn dữ liệu cần gửi, kiểm tra nguồn input. |
| **Kết nối** | Dùng TLS hợp lệ với kiểm tra chứng thư/tên máy chủ; quản trị CA và cấu hình kênh nội bộ phù hợp. |
| **Gateway** | Áp chính sách truy cập, giới hạn kích thước/tần suất và chỉ tin header từ proxy được xác định. |
| **Service** | Xác thực danh tính, phân quyền theo đối tượng/tenant, chống lộ dữ liệu qua lỗi hoặc response. |
| **Lưu trữ/queue** | Chỉ lưu dữ liệu cần thiết, kiểm soát quyền truy cập, thời hạn lưu và xử lý thông tin cá nhân theo yêu cầu áp dụng. |
| **Log/trace** | Ghi ID tương quan, trạng thái và thời gian; tránh ghi access token, bí mật hoặc toàn bộ body nhạy cảm. |
| **Response** | Trả dữ liệu đúng quyền, đúng Content-Type và cache policy; không để response của tenant này lộ sang tenant khác. |

Không nên tắt xác thực TLS hoặc bỏ qua phân quyền chỉ để request “chạy được”. Nếu một API hỗ trợ thao tác thay mặt người dùng, cần xác định danh tính dịch vụ, người được đại diện và quyền ủy quyền tương ứng.

## 16. Quan sát cuộc trao đổi bằng log, metric và trace

Để hiểu request mất thời gian ở đâu và lỗi xảy ra chặng nào, các nhóm cần **bằng chứng liên kết theo một cuộc trao đổi**.

### 16.1. Ba lớp quan sát

| Tín hiệu | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Log** | Một lần gọi đã qua bước nào, lỗi gì? | Request ID, method, route dạng mẫu, status, mã lỗi nghiệp vụ. |
| **Metric** | Tần suất, tỷ lệ lỗi và phân bố độ trễ thay đổi thế nào? | Request per second, `4xx/5xx`, p95/p99 latency, timeout, backlog. |
| **Distributed trace** | Một request đi qua gateway, service và downstream thế nào? | Span tại gateway, xử lý validation, gọi DB và gọi API phụ thuộc. |

Có thể dùng quy ước trace context được hỗ trợ giữa các dịch vụ, ví dụ header `traceparent`. Nhưng mọi hệ thống phải có cấu hình tin cậy, sampling và chính sách ẩn dữ liệu phù hợp. Một mã trace **không thay thế** mã ý định nghiệp vụ, và việc tạo ID tương quan không tự bảo đảm đã tìm được tác dụng phụ bị mất response.

### 16.2. Mốc thời gian nên đo

Tùy hạ tầng, có thể đo:

- **Client total latency:** từ lúc khởi tạo lời gọi đến khi nhận/đọc đủ response hoặc tới deadline.
- **DNS/connect/TLS timing:** khi thư viện và hệ điều hành có cung cấp dữ liệu.
- **Gateway latency:** thời gian gateway xử lý/chờ upstream.
- **Service processing time:** thời gian service nhận, xác thực, validation, gọi downstream và tạo response.
- **Downstream latency:** từng DB/query hoặc API phụ thuộc.
- **Time to first byte:** thời gian tới byte đầu response, khi đo được.
- **Business completion latency:** với `202`, từ lúc yêu cầu được chấp nhận đến khi worker có kết quả cuối.

**Không cộng vô điều kiện thời gian ở nhiều lớp** vì có thể đo các khoảng trùng nhau hoặc có thao tác song song. Đặt định nghĩa mốc bắt đầu/kết thúc và dùng cùng phương pháp đo khi so sánh.

### 16.3. Ví dụ timeline cho một lời gọi

Số liệu bên dưới **giả định**:

| Mốc | Thời gian tính từ lúc client bắt đầu | Điều xảy ra |
| --- | ---: | --- |
| T0 | 0 ms | Ứng dụng tạo yêu cầu và bắt đầu gọi. |
| T1 | 25 ms | Có kết nối bảo mật sẵn sàng sau các bước cần thiết. |
| T2 | 45 ms | Gateway nhận request. |
| T3 | 65 ms | Service qua xác thực và validation. |
| T4 | 145 ms | Service lưu yêu cầu vào nơi tiếp nhận theo hợp đồng. |
| T5 | 165 ms | Server phát response `202`. |
| T6 | 200 ms | Client đọc đủ response và lấy `requestId`. |
| T7 | 2.300 ms | Worker hoàn tất tạo vận đơn; kết quả có thể tra cứu. |

**Độ trễ HTTP ban đầu** ở ví dụ là 200 ms; **thời gian nghiệp vụ hoàn tất** là 2.300 ms kể từ T0. Không được báo “API xử lý xong trong 200 ms” nếu mục tiêu nghiệp vụ là vận đơn đã tồn tại. Tùy hợp đồng, phản hồi nhanh và kết quả cuối đều cần có chỉ tiêu riêng.

### 16.4. Nên ghi lại điều gì khi có sự cố?

Một hồ sơ hỗ trợ tối thiểu có thể gồm mã ý định `shipmentRequestId`, request ID của từng lần thử, trace ID, thời điểm gửi/nhận, status HTTP hoặc lỗi truyền tải, trạng thái nghiệp vụ cuối, mã lỗi và các mốc cập nhật. Lưu ý **chỉ ghi dữ liệu cần thiết**, hạn chế lộ thông tin cá nhân và token.

## 17. Tương thích hợp đồng qua từng chặng

Kể cả khi transport và kết nối hoạt động tốt, consumer có thể lỗi vì **hợp đồng dữ liệu thay đổi**:

- Client gửi enum `serviceLevel` mà server chưa hỗ trợ.
- Server đổi một trường từ chuỗi sang số, khiến parser của client lỗi.
- Response chuyển từ `201 Created` hoàn tất sang `202 Accepted` bất đồng bộ mà consumer vẫn hiển thị thành công ngay.
- Provider thêm trạng thái `ON_HOLD` khiến consumer cũ không có nhánh xử lý.
- Gateway thay đổi schema lỗi hoặc chính sách cache mà consumer đang phụ thuộc.

Khi version API thay đổi, cần xét **cả cấu trúc request/response và ngữ nghĩa vòng đời**: lúc nào request được chấp nhận, lúc nào có kết quả cuối, các mã lỗi nào có thể retry, thời hạn idempotency, quyền truy cập và tính mới của dữ liệu.

Tài liệu hợp đồng có thể bao gồm **OpenAPI**, ví dụ HTTP, schema, mã lỗi, idempotency, hướng dẫn timeout, quy tắc version và bộ kiểm thử consumer–provider. Một đặc tả chỉ có tên endpoint và JSON trường là chưa đủ để điều phối hành trình qua mạng đáng tin cậy.

## 18. Hướng dẫn đọc một lần gọi thực tế

Khi điều tra lỗi tích hợp, nên lần lượt hỏi:

1. **Ý định nghiệp vụ là gì?** Query hay command? Có tác dụng phụ không? Định danh ý định nào cần giữ qua retry?
2. **Client đã gửi gì?** Method, route, query, header, Content-Type, body, credential và deadline có đúng hợp đồng?
3. **Đã hình thành kết nối chưa?** Có lỗi DNS/TLS/kết nối, hay đã có HTTP response?
4. **Ai phát response?** Gateway hay service nghiệp vụ? Có ID/trace/log nào xác nhận?
5. **Yêu cầu đã được chấp nhận ở mức nào?** Parse/validation, xác thực, ghi bền vững, hoặc xử lý nghiệp vụ hoàn tất?
6. **Response gồm gì?** Status, header, body có đúng schema và ngữ nghĩa không? Client đã đọc đủ/parse được chưa?
7. **Nếu response không đến thì sao?** Có thể tra cứu theo ID? Retry cùng khóa có an toàn? Có cần đối soát?
8. **Người dùng cần nhìn thấy gì?** Kết quả HTTP, trạng thái trung gian hay kết quả nghiệp vụ cuối?

### 18.1. Một số lỗi thường gặp

| Sai lầm | Hệ quả | Cách tránh |
| --- | --- | --- |
| “HTTP status 200/201/202 đều là thành công cuối” | UI và quy trình tiếp tục quá sớm. | Giải thích riêng kết quả giao thức và kết quả nghiệp vụ. |
| “Timeout = chưa chạy” | Retry command tạo trùng tác dụng phụ. | Dùng khóa idempotency, tra cứu kết quả, đối soát. |
| Chỉ đặt timeout cho downstream, không có tổng deadline | Chuỗi gọi vượt thời gian người dùng chấp nhận. | Thiết kế ngân sách đầu cuối và chính sách retry. |
| Tưởng lỗi DNS là `500` | Chẩn đoán sai và đổ lỗi không đúng tầng. | Phân loại transport exception và HTTP response. |
| Bỏ qua phân quyền vì gateway đã xác thực | Tenant có thể đọc/ghi dữ liệu của nhau. | Phân quyền ở hệ thống có thẩm quyền về tài nguyên. |
| Ghi toàn bộ request/response vào log | Có thể lộ token và dữ liệu cá nhân. | Chỉ log metadata và mã tương quan cần thiết. |
| Client luôn gọi `response.json()` | Lỗi với `204`, body rỗng hoặc trả không đúng Content-Type. | Xử lý theo status, schema, Content-Type và kích thước body. |
| Không phân biệt độ trễ HTTP và độ trễ nghiệp vụ | Đánh giá sai hiệu năng của API bất đồng bộ. | Đo riêng mốc tiếp nhận và kết quả cuối. |
| Lấy `X-Request-Id` làm khóa chống trùng | Retry tạo ID mới dẫn đến lệnh mới ngoài ý muốn. | Định nghĩa idempotency theo ý định nghiệp vụ. |
| Coi nhận header là đọc đủ nội dung | Dữ liệu lỗi khi body bị cắt giữa chừng. | Kiểm tra tải body và parse thành công. |

## 19. Bài thực hành: lần theo request–response khi cấp chứng chỉ

**Bối cảnh:** Nền tảng học trực tuyến gọi API của dịch vụ chứng chỉ khi học viên hoàn thành khóa. Việc tạo PDF mất vài giây, nên dịch vụ trả ngay `202 Accepted` cùng `issuanceRequestId`. Nền tảng học thỉnh thoảng hết hạn chờ hoặc gặp `503`; học viên đôi khi nhấn lại nút “Cấp chứng chỉ”. Hệ thống chỉ được phát hành một chứng chỉ cho **một lần hoàn thành hợp lệ**, nhưng có thể cho phép học viên học lại và được cấp chứng chỉ mới theo quy tắc nghiệp vụ.

Hãy thực hiện:

1. Viết request HTTP cho `POST /v1/certificate-requests` với ID lần hoàn thành, mã yêu cầu ổn định, xác thực và body JSON.
2. Vẽ sơ đồ hoặc bảng mốc từ client chuẩn bị request → kết nối → gateway → service → DB/queue → `202` → client parse → truy vấn kết quả → UI tải chứng chỉ.
3. Nêu ít nhất **bốn điểm lỗi**, trong đó có một lỗi trước khi có HTTP response và một lỗi sau khi provider đã ghi yêu cầu.
4. Viết chính sách retry khi timeout, khi `422`, khi `429` hoặc `503`, và giải thích khi nào cần ngừng retry.
5. Phân biệt `requestId` cho từng lần HTTP, `issuanceRequestId` của ý định nghiệp vụ và ID chứng chỉ được cấp khi hoàn tất.
6. Đề xuất hai chỉ tiêu đo: thời gian phản hồi HTTP lần đầu và thời gian từ tiếp nhận đến khi PDF sẵn sàng. Ghi rõ các ngưỡng định lượng cần được xác nhận.
7. Viết tối thiểu ba tiêu chí Given–When–Then cho luồng thành công, response bị mất và lỗi nghiệp vụ.

### 19.1. Gợi ý hướng giải

| Câu hỏi | Hướng xử lý có thể chấp nhận |
| --- | --- |
| ID chống trùng dựa vào đâu? | Có thể dùng `(learnerId, courseId, completionAttemptId)` nếu chủ nghiệp vụ xác nhận một chứng chỉ cho mỗi lần hoàn thành hợp lệ. |
| Sau `202` ứng dụng hiển thị gì? | `PENDING`/`PROCESSING` theo hợp đồng; chưa hiển thị nút tải cho đến khi `ISSUED` và tệp thực sự sẵn sàng. |
| Timeout sau khi gửi `POST`? | Giữ nguyên khóa của cùng ý định, tra cứu hoặc gửi lại an toàn theo cơ chế provider hỗ trợ. |
| `422` cho dữ liệu không hợp lệ? | Sửa dữ liệu; không retry mù quáng cùng payload. |
| `429`/`503`? | Xem `Retry-After`, áp backoff và giới hạn tổng deadline; kết quả trước đó vẫn có thể cần kiểm tra. |
| Provider đã cấp nhưng response cuối mất? | Tra cứu theo ID bền vững hoặc đối soát để biết kết quả; không tự cấp lại bằng ID mới. |
| Học viên học lại? | Tạo ý định mới chỉ khi lần hoàn thành mới hợp lệ theo quy tắc, không dùng ID HTTP lần gửi làm ID nghiệp vụ. |

**Tiêu chí AC-01 — Tiếp nhận không được bị hiểu là hoàn tất**

```gherkin
Given một lần hoàn thành khóa hợp lệ và chưa có yêu cầu cấp chứng chỉ tương ứng
When client gửi POST yêu cầu cấp chứng chỉ
And service trả 202 Accepted với issuanceRequestId và trạng thái PENDING
Then client lưu được mã theo dõi
And giao diện hiển thị đang xử lý
And chỉ hiển thị nút tải sau khi kết quả cuối là ISSUED và tệp sẵn sàng
```

**Tiêu chí AC-02 — Mất response vẫn không cấp trùng**

```gherkin
Given provider đã ghi nhận ý định cấp chứng chỉ nhưng response bị mất trên mạng
When client gửi lại cùng ý định theo khóa idempotency đã chốt
Then hệ thống không tạo thêm chứng chỉ cho cùng lần hoàn thành
And client có thể xác định mã yêu cầu và trạng thái hiện tại
```

**Tiêu chí AC-03 — Lỗi dữ liệu phải có đường xử lý rõ**

```gherkin
Given yêu cầu cấp chứng chỉ thiếu định danh lần hoàn thành bắt buộc
When client gửi request tới API
Then server trả lỗi validation theo schema hợp đồng
And không ghi nhận một chứng chỉ đã cấp cho yêu cầu lỗi
And consumer nhận được mã lỗi để sửa dữ liệu trước khi thử lại
```

## 20. Checklist trước khi kết luận một cuộc trao đổi đã thành công

- [ ] Biết mục tiêu nghiệp vụ và ý nghĩa của method/tài nguyên được gọi.
- [ ] Request có URL, header, body, thông tin xác thực, quyền và định danh đúng hợp đồng.
- [ ] Phân biệt được lỗi trước HTTP response với lỗi có status HTTP hợp lệ.
- [ ] Biết gateway/proxy nào có thể chặn hoặc tự tạo response.
- [ ] Service đã xác thực, phân quyền, validation và kiểm tra điều kiện nghiệp vụ thích hợp.
- [ ] Biết phản hồi hiện tại là **tiếp nhận**, **hoàn tất**, **từ chối** hay **lỗi chưa rõ kết quả**.
- [ ] Với `202`, có đường lấy kết quả cuối, trạng thái trung gian và cách xử lý thất bại.
- [ ] Với request có tác dụng phụ, có quy tắc retry/idempotency và tra cứu theo mã ý định ổn định.
- [ ] Timeout được xác định theo tầng và có ngân sách thời gian đầu cuối.
- [ ] Client kiểm tra status, Content-Type, body/schema; xử lý body rỗng hoặc bị cắt.
- [ ] Có log, metric và trace phù hợp để xác định chặng xảy ra lỗi, không lộ bí mật.
- [ ] Biết độ trễ request ban đầu khác với thời gian hoàn tất nghiệp vụ.
- [ ] Những thay đổi version/schema/status không phá vỡ ngữ nghĩa consumer đang phụ thuộc.
- [ ] Có tiêu chí chấp nhận cho thành công, lỗi validation, mất response và retry an toàn.

**Ghi nhớ:** một cuộc trao đổi request–response bắt đầu từ **ý định nghiệp vụ và request được chuẩn bị**, đi qua **kết nối, giao thức, gateway, validation và xử lý server**, rồi trở lại client dưới dạng **status, header và body**. Mỗi bước có thể lỗi hoặc chậm. API đáng tin cậy phải nêu rõ **response xác nhận điều gì và còn điều gì chưa chắc chắn**, để các hệ thống xử lý đúng timeout, retry, lỗi, trạng thái cuối và quyền truy cập, đồng thời duy trì hiệu năng và khả năng tương thích theo nhu cầu tích hợp.
