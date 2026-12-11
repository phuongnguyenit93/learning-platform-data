# Quan hệ giữa ứng dụng gọi, HTTP client, máy chủ đích và hạ tầng trung gian

## 1. Một lời gọi HTTP đi qua những ai?

Trong hệ thống tích hợp dịch vụ, câu lệnh “gọi API đơn hàng” thường trông rất ngắn trong mã nguồn. Tuy nhiên, từ lúc ứng dụng quyết định gọi cho đến khi nhận được phản hồi, có thể có nhiều thành phần cùng tham gia: **ứng dụng gọi**, **thư viện HTTP client**, **hệ điều hành và mạng**, **proxy/gateway/load balancer**, và cuối cùng là **máy chủ xử lý yêu cầu**. Hiểu đúng ranh giới trách nhiệm của từng thành phần là nền tảng để thiết kế HTTP client tin cậy, lựa chọn timeout, retry, xác thực, quản lý kết nối và chẩn đoán sự cố.

Xét tình huống: dịch vụ thanh toán cần lấy thông tin đơn hàng qua `GET https://orders.example.com/v1/orders/42`. Dòng lệnh trong Java chỉ biểu diễn *ý định gửi yêu cầu*. Nó không bảo đảm rằng yêu cầu sẽ đến đúng một máy chủ cố định, cũng không bảo đảm mã trạng thái trả về luôn do ứng dụng đơn hàng tạo ra.

Sau bài này, người học có thể:

- Phân biệt vai trò và trách nhiệm của ứng dụng gọi, HTTP client, máy chủ đích và các lớp trung gian.
- Mô tả đường đi của request/response, phân biệt địa chỉ API công khai với kết nối mạng thực tế.
- Xác định điểm có thể phát sinh lỗi, timeout, mã trạng thái, thay đổi header và vấn đề xác thực.
- Giải thích vì sao retry, connection pooling, deadline và khả năng quan sát phải được thiết kế theo toàn bộ chuỗi gọi.
- Đọc một đoạn mã JDK `HttpClient` và xác định chính xác những gì mã nguồn kiểm soát được.

## 2. Bốn nhóm vai trò và ranh giới trách nhiệm

| Thành phần | Việc chính | Ví dụ | Điều không nên mặc định |
| --- | --- | --- | --- |
| **Ứng dụng gọi (caller)** | Quyết định *khi nào*, *vì sao* và *với dữ liệu gì* cần gọi dịch vụ; áp dụng quy tắc nghiệp vụ; quản lý ngân sách thời gian, chính sách retry và kết quả cuối cùng | Dịch vụ thanh toán cần kiểm tra trạng thái đơn trước khi thu tiền | Ứng dụng không tự biết request đã được xử lý thành công nếu kết nối bị mất trước khi nhận phản hồi |
| **HTTP client** | Chuyển ý định thành HTTP request; thiết lập hoặc tái sử dụng kết nối; gửi/nhận byte; thực thi cấu hình timeout, redirect, proxy, TLS, xử lý body và những chính sách được bật | JDK `HttpClient`, Spring `RestClient`, Spring `WebClient` | Client không tự hiểu tính an toàn nghiệp vụ của một thao tác POST hoặc tự giải quyết mọi lỗi mạng |
| **Hạ tầng trung gian (intermediaries)** | Định tuyến, bảo vệ, xác thực, cân bằng tải, cache, giám sát hoặc chuyển tiếp lưu lượng; đôi khi tự sinh response | Forward proxy, API gateway, CDN, WAF, reverse proxy, load balancer, service-mesh proxy | Không phải mọi trung gian đều nhìn thấy/được phép chỉnh sửa nội dung HTTP; còn phụ thuộc lớp mạng và nơi kết thúc TLS |
| **Máy chủ đích (origin/upstream)** | Nhận request đã được chuyển đến, kiểm tra nghiệp vụ và quyền truy cập, thực hiện xử lý, tạo response | Dịch vụ đơn hàng sau API gateway | Một tên miền không đồng nghĩa với một tiến trình hoặc một máy chủ vật lý duy nhất |

Tên gọi **“client”** cần đọc theo ngữ cảnh:

- *Ứng dụng gọi* là bên có mục tiêu nghiệp vụ; nó sở hữu lựa chọn gọi API.
- *HTTP client* là thành phần phần mềm mà ứng dụng sử dụng để thực thi giao thức.
- *Client của một kết nối* là đầu khởi tạo kết nối ở một hop cụ thể. Một gateway đóng vai **server** đối với kết nối đi vào, đồng thời đóng vai **client** khi gọi tiếp dịch vụ phía sau.

Máy chủ đơn hàng cũng có thể trở thành “ứng dụng gọi” nếu nó tiếp tục gọi dịch vụ kho. Như vậy, vai trò **caller/client/server** là vai trò *tương đối với một lời gọi*, không phải nhãn cố định của toàn hệ thống.

### Sơ đồ một chuỗi gọi thường gặp

```mermaid
flowchart LR
    A["Ứng dụng gọi<br/>(quyết định nghiệp vụ)"] --> B["HTTP client<br/>(tạo và gửi request)"]
    B --> C["Forward proxy / egress<br/>(nếu có)"]
    C --> D["CDN / WAF / API gateway<br/>(nếu có)"]
    D --> E["Load balancer / reverse proxy<br/>(nếu có)"]
    E --> F["Máy chủ đích<br/>(xử lý nghiệp vụ)"]
    F -. "Response theo đường ngược lại" .-> A
```

Đây là **sơ đồ logic**, không phải khẳng định mọi request đều đi qua đủ các hộp. Một lời gọi nội bộ có thể đi trực tiếp từ client đến server; một hệ thống khác có thêm DNS, NAT, firewall, service mesh hoặc nhiều tầng gateway. Thiết bị mạng lớp 3/lớp 4 như router và một số load balancer chuyển tiếp gói/kết nối mà không đọc nội dung HTTP. Proxy HTTP lớp 7 có thể đọc, điều hướng hoặc tạo response nếu điều kiện TLS và chính sách cho phép.

## 3. Theo dấu một request từ đầu đến cuối

Giả sử ứng dụng gọi địa chỉ:

```http
GET /v1/orders/42?include=items HTTP/1.1
Host: orders.example.com
Accept: application/json
Authorization: Bearer <access-token>
traceparent: 00-<trace-id>-<span-id>-01
```

Các định danh trên chỉ có tính minh họa. Token và mã tracing thực tế phải được lấy từ cơ chế cấp phát hợp lệ.

### Bước 1 — Ứng dụng hình thành yêu cầu

Ứng dụng chọn **method** (`GET`), **URI**, query, header, body nếu có, và thông tin xác thực. Ứng dụng cần xác định kỳ vọng: kết quả nào là thành công, 404 có ý nghĩa nghiệp vụ gì, có được thử lại không, và thao tác này được phép kéo dài bao lâu.

Ở bước này, phân biệt ba tầng cấu hình:

1. **Mục tiêu nghiệp vụ:** “đọc đơn hàng 42 trước khi thanh toán”.
2. **Mục tiêu HTTP:** `https://orders.example.com/v1/orders/42?include=items`, method `GET`.
3. **Mục tiêu kết nối:** một IP/port của máy chủ hoặc proxy cụ thể do hệ điều hành, DNS và cấu hình mạng xác định.

Không nên đồng nhất ba tầng: khi cân bằng tải đổi máy chủ phía sau, mục tiêu HTTP có thể giữ nguyên.

### Bước 2 — HTTP client chuẩn bị request và kết nối

Client kiểm tra URI, thiết lập header, mã hóa body và quyết định dùng kết nối sẵn có hay mở kết nối mới. Nếu cần mở kết nối trực tiếp, thường phải phân giải tên miền qua DNS, thiết lập TCP và bắt tay TLS đối với HTTPS. HTTP/3 dùng QUIC thay cho TCP; khả năng sử dụng phụ thuộc client, server và hạ tầng.

Khi có **forward proxy**, client thường kết nối với proxy trước. Với HTTPS qua HTTP proxy, client có thể dùng `CONNECT host:port` để thiết lập đường hầm; sau đó phiên TLS đến đích chạy qua đường hầm. Việc phân giải tên đích và khả năng proxy nhìn thấy nội dung HTTP phụ thuộc cấu hình. Không được giả định proxy nào cũng giải mã HTTPS.

**HTTP/1.1** có thể tái sử dụng kết nối keep-alive; **HTTP/2** có thể ghép nhiều stream trên một kết nối khi hai đầu hỗ trợ. Pool, thời gian nhàn rỗi, giới hạn số kết nối và việc xử lý kết nối hỏng phụ thuộc thư viện/transport. Chỉ đặt connect timeout không tương đương với đặt thời hạn cho toàn bộ giao dịch.

### Bước 3 — Request đi qua hạ tầng trung gian

Một chuỗi minh họa:

```mermaid
sequenceDiagram
    autonumber
    participant A as Ứng dụng gọi
    participant C as HTTP client
    participant P as Proxy egress
    participant G as API gateway
    participant S as Dịch vụ đơn hàng
    A->>C: GET /v1/orders/42, deadline
    C->>P: Kết nối / gửi request
    P->>G: Chuyển tiếp đến điểm vào
    G->>G: Xác thực, giới hạn lưu lượng, định tuyến
    G->>S: Request đến upstream
    S-->>G: HTTP 200 + JSON
    G-->>P: Response
    P-->>C: Response
    C-->>A: Status, headers, body
```

Ở gateway, địa chỉ công khai `orders.example.com` có thể được ánh xạ tới `orders-service.internal:8080`; đường dẫn `/v1/orders/42` có thể được giữ nguyên hoặc viết lại. Load balancer có thể chọn một trong nhiều instance đang khỏe. CDN có thể trả bản cache mà không hỏi origin. WAF có thể chặn request trước khi nó đến ứng dụng. Các tầng này cũng có thể gắn correlation ID, ghi log, giới hạn kích thước body hoặc áp dụng quota.

Những thay đổi đó phải tuân thủ thỏa thuận của hệ thống: việc đổi method, bỏ header xác thực hoặc chỉnh body thiếu kiểm soát có thể thay đổi ngữ nghĩa request. Các header dành riêng cho từng hop, như `Connection`, không nên được chuyển tiếp tùy tiện.

### Bước 4 — Máy chủ đích xử lý

Máy chủ nhận request thực sự được chuyển đến, thực hiện xác thực/ủy quyền còn thuộc trách nhiệm của mình, kiểm tra dữ liệu, gọi database hoặc dịch vụ khác, và tạo status + headers + body. Máy chủ có thể trả `200`, `404`, `409`, `500`… tùy tình huống. Ngay cả khi gateway đã xác thực, origin vẫn cần bảo vệ các tài nguyên và ranh giới tin cậy theo kiến trúc của hệ thống.

### Bước 5 — Response quay lại

Response thường đi theo chuỗi trung gian theo hướng ngược, nhưng có thể được chỉnh sửa ở các tầng có chức năng HTTP: thêm header, nén, chuyển đổi, cache hoặc thay status khi upstream không sẵn sàng. HTTP client nhận response, giải mã body theo handler và trả đối tượng kết quả hoặc ngoại lệ cho ứng dụng.

Lưu ý: **nhận được response HTTP với status 4xx/5xx không giống việc không nhận được response**. Client nhiều thư viện vẫn nhận đủ status, headers và body trong trường hợp 4xx/5xx; có thư viện lại tự ném ngoại lệ khi dùng API tiện ích. Ứng dụng cần phân biệt hai nhóm này khi xử lý lỗi.

## 4. Địa chỉ logic, DNS, TLS và các hop kết nối

Một URI như `https://orders.example.com/v1/orders/42` gồm:

| Thành phần | Ví dụ | Tác dụng |
| --- | --- | --- |
| Scheme | `https` | Yêu cầu giao thức HTTP chạy qua kết nối có bảo vệ TLS theo đường đi phù hợp |
| Host | `orders.example.com` | Tên dịch vụ logic; thường được phân giải thành địa chỉ mạng hoặc dùng trong kết nối qua proxy |
| Port | `443` (ngầm định với HTTPS) | Cổng kết nối mặc định nếu URI không chỉ định cổng khác |
| Path | `/v1/orders/42` | Định danh tài nguyên/route ở cấp HTTP; có thể được gateway viết lại theo cấu hình |
| Query | `include=items` | Tham số của thao tác; không phải nơi lưu bí mật vì có thể xuất hiện trong log hoặc lịch sử |

**DNS** trả lời câu hỏi “tên miền này trỏ đến địa chỉ nào ở thời điểm tra cứu?”, không trả lời “instance nào cuối cùng xử lý request?”. DNS có thể trả nhiều IP, thay đổi do failover hoặc CDN. Sau DNS có thể còn load balancer, gateway và nhiều instance dịch vụ. Với proxy, quá trình phân giải tên đích có thể diễn ra ở phía proxy thay vì máy của caller.

**TLS** tạo kênh bảo mật cho đoạn kết nối mà nó bao phủ. Nếu TLS chấm dứt tại gateway, gateway có thể mở một kết nối TLS khác tới origin hoặc, tùy chính sách, dùng kết nối nội bộ khác. Vì vậy phải hỏi **TLS kết thúc ở đâu**, **mỗi hop được bảo vệ ra sao** và **ai được quyền đọc request**. Không nên gọi toàn bộ đường đi là mã hóa đầu cuối chỉ vì client dùng `https://`.

Trong HTTPS, **SNI** giúp máy chủ TLS chọn chứng chỉ/dịch vụ phù hợp và **Host** của HTTP/1.1 (hoặc `:authority` của HTTP/2) biểu thị authority của request. Chúng liên quan nhưng không đồng nhất; việc cấu hình tên miền, chứng chỉ, proxy và virtual host sai có thể gây lỗi TLS hoặc định tuyến tới dịch vụ không mong muốn.

**Kết nối thực tế là theo từng hop.** Ví dụ, kết nối client → gateway có thể dùng HTTP/2 qua TLS, còn gateway → origin dùng HTTP/1.1 qua TLS khác. HTTP request về mặt ngữ nghĩa vẫn nhằm tới tài nguyên đã yêu cầu, nhưng mỗi hop có timeout, pool, protocol và lỗi kết nối riêng. Một timeout ở client không chứng minh origin chưa xử lý xong request.

## 5. Các loại trung gian: giống nhau ở đâu, khác nhau ở đâu?

| Thành phần | Thường đứng ở đâu | Chức năng nổi bật | Tác động mà caller cần biết |
| --- | --- | --- | --- |
| **Forward proxy / egress proxy** | Phía mạng của caller | Kiểm soát outbound, ghi nhận truy cập, áp chính sách mạng | Có thể cần cấu hình proxy và xác thực proxy; lỗi `407 Proxy Authentication Required` khác `401` từ tài nguyên đích |
| **Reverse proxy** | Trước một hoặc nhiều origin | Nhận request của client và chuyển cho backend; TLS termination, routing | Response hoặc lỗi có thể được tạo ngay ở proxy |
| **API gateway** | Điểm vào các API | Route, auth, rate limit, quota, transformation, đo lường | Có thể trả `401`, `403`, `429` mà request chưa vào handler nghiệp vụ |
| **Load balancer** | Trước nhóm instance | Chọn backend khỏe, phân phối tải | Instance nhận request thay đổi; lỗi một instance không nhất thiết phản ánh toàn dịch vụ |
| **CDN / HTTP cache** | Gần client hoặc phía trước origin | Lưu và phát lại response đủ điều kiện cache | Response có thể phục vụ từ cache; cần hiểu `Cache-Control`, `Vary`, chính sách dữ liệu nhạy cảm |
| **WAF / lớp bảo vệ** | Trước endpoint công khai | Kiểm tra và chặn lưu lượng đáng ngờ | Request hợp lệ có thể bị chặn bởi policy; cần correlation ID để điều tra |
| **Service-mesh sidecar / egress** | Trong hạ tầng dịch vụ | mTLS, telemetry, retry, routing theo chính sách | Có thêm một lớp deadline/retry và điểm phát sinh lỗi ngoài code ứng dụng |

Tên sản phẩm có thể gom nhiều vai trò vào cùng một thành phần, chẳng hạn một API gateway đồng thời là reverse proxy và load balancer. Bởi vậy, cách phân loại hữu ích nhất là **vị trí trong đường đi, chính sách mà nó áp dụng và những phản hồi mà nó có thể tự tạo**.

Một số câu hỏi khi đọc sơ đồ hạ tầng:

- Request đi **trực tiếp** hay qua proxy? Proxy nào được cấu hình trên client, hệ điều hành hoặc sidecar?
- TLS được kết thúc ở đâu? Có mTLS giữa các dịch vụ không?
- Ai xác thực bearer token, API key hoặc client certificate? Ai chịu trách nhiệm ủy quyền truy cập dữ liệu?
- Những tầng nào có quyền retry, cache, redirect, sửa path/header/body hoặc chặn request?
- Để tìm request trong log, cần trace ID ở những hop nào?

## 6. Header, danh tính và ranh giới tin cậy

Header mang cả dữ liệu giao thức và ngữ cảnh của lời gọi. Một số header có ý nghĩa xuyên suốt các tầng ứng dụng, một số chỉ có ý nghĩa giữa hai hop.

| Header / nhóm header | Ai thường thiết lập | Điều cần cẩn trọng |
| --- | --- | --- |
| `Authorization` | Caller / HTTP client dựa trên thông tin xác thực được cấp | Token chỉ được gửi tới origin/đối tượng được phép; che khỏi log; kiểm soát redirect và phạm vi chuyển tiếp |
| `Proxy-Authorization` | Client khi proxy yêu cầu | Dùng cho xác thực với proxy; không đồng nghĩa với quyền truy cập API origin |
| `Host` hoặc `:authority` | HTTP client / tầng protocol | Phù hợp URI và cấu hình route; không tự sửa tùy tiện |
| `Content-Type`, `Accept` | Caller / client | Phân biệt định dạng body gửi và dạng phản hồi mong muốn |
| `traceparent`, `tracestate` | Hệ thống distributed tracing | Cho phép ghép các span giữa dịch vụ; không chứa bí mật; cấu hình propagation nhất quán |
| `X-Request-ID` | Client hoặc gateway tùy thỏa thuận | Hữu ích để tìm log, nhưng không thay thế distributed tracing |
| `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto` | Reverse proxy / gateway tin cậy | Chỉ sử dụng cho quyết định an ninh khi có cấu hình trust proxy và chuẩn hóa đầu vào; caller ngoài Internet có thể giả mạo header |
| `Connection` và header hop-by-hop liên quan | Thành phần quản lý kết nối | Không chuyển tiếp nguyên xi qua các hop; HTTP/2 còn có quy tắc riêng đối với `Connection` |
| `Via` | Proxy HTTP khi phù hợp | Có thể cho biết một phần đường chuyển tiếp, nhưng không bảo đảm thấy toàn bộ topology |

Ví dụ bảo mật điển hình: một dịch vụ dùng `X-Forwarded-For` để giới hạn theo IP nhưng lại tin giá trị mà bất kỳ client Internet nào có thể tự gửi. Kẻ tấn công có thể giả địa chỉ. Cách đúng là điểm vào tin cậy phải loại bỏ hoặc chuẩn hóa các giá trị từ vùng không tin cậy và ứng dụng chỉ đọc chuỗi proxy theo cấu hình tin cậy của mình.

**Xác thực có thể xuất hiện ở nhiều lớp:**

1. Caller lấy credential đúng phạm vi và gắn vào lời gọi.
2. Proxy outbound có thể yêu cầu credential riêng.
3. Gateway có thể xác minh token hoặc áp quota.
4. Origin vẫn thực thi quy tắc nghiệp vụ và phân quyền thuộc phạm vi của nó.

TLS/mTLS xác minh danh tính của các đầu kết nối theo cấu hình chứng chỉ; bearer token hoặc chữ ký request có thể xác thực quyền của chủ thể ứng dụng. Các cơ chế này bổ sung cho nhau chứ không thay thế mặc định. Đặc biệt, **không đưa access token, cookie, mật khẩu hoặc dữ liệu cá nhân vào log request đầy đủ, query string hay thông điệp lỗi**.

## 7. Ai sinh response và ai chịu trách nhiệm khi lỗi?

Ứng dụng gọi thường chỉ nhìn thấy một kết quả cuối cùng, nhưng nguyên nhân có thể nằm ở nhiều hop. Cần tách ba câu hỏi:

1. Có thiết lập được kết nối để gửi request không?
2. Có nhận được **HTTP response** hợp lệ không, và tầng nào tạo ra nó?
3. Origin có thể đã thực hiện tác vụ nghiệp vụ chưa?

| Quan sát tại caller | Nguồn có thể phát sinh | Điều có thể kết luận | Hướng kiểm tra tiếp |
| --- | --- | --- | --- |
| DNS lookup thất bại | Resolver, DNS, mạng caller, tên cấu hình sai | Chưa có kết nối trực tiếp thành công tới hostname đó | Tên host, DNS, proxy, môi trường chạy |
| Connect timeout / connection refused | Đường mạng, firewall, proxy, listener, IP đích | Không hoàn thành bước mở kết nối đó | IP/port, route, firewall, tình trạng listener và pool |
| Lỗi handshake TLS / xác minh chứng chỉ | Cấu hình TLS giữa hai hop | Kết nối bảo mật của hop này không thiết lập thành công | Chứng chỉ, trust store, SNI, thời hạn, hostname |
| HTTP `401` / `403` | Gateway hoặc origin | Một thành phần HTTP đã từ chối truy cập | Nguồn response, phạm vi token và policy |
| HTTP `407` | Forward proxy | Proxy yêu cầu xác thực cho việc chuyển tiếp | Cấu hình và credential proxy |
| HTTP `429` | Gateway, rate limiter hoặc origin | Bị giới hạn lưu lượng tại một tầng | Quota, `Retry-After`, backoff, chính sách phía gọi |
| HTTP `502` | Gateway / proxy | Tầng trung gian gặp lỗi khi liên hệ upstream | Log gateway, trạng thái upstream, kết nối giữa các hop |
| HTTP `503` | Gateway hoặc origin | Dịch vụ tạm không sẵn sàng theo tầng trả lời | Capacity, health checks, deploy, overload |
| HTTP `504` | Gateway / proxy | Tầng trung gian đã hết thời gian chờ upstream | Deadline gateway, log upstream, thời gian xử lý |
| Client read/request timeout, reset kết nối | Một hop hoặc quá trình nhận dữ liệu | Caller không có kết quả hoàn chỉnh | Các span/log liên quan; kiểm tra origin đã xử lý hay chưa |
| HTTP `200` nhưng JSON không đúng schema | Origin hoặc tầng có biến đổi/cache | Có response thành công về mặt HTTP, chưa chắc thỏa hợp đồng ứng dụng | Contract, phiên bản API, serialization, cache |

Mã trạng thái **không chỉ ra chắc chắn** thành phần phát sinh nó. Chẳng hạn `503` có thể do origin đang quá tải hoặc gateway không tìm được backend khỏe. Muốn xác định nguồn cần đối chiếu access log, tracing, response headers đáng tin cậy và cấu hình hạ tầng.

### Trường hợp nguy hiểm: request đã xử lý nhưng caller timeout

```mermaid
sequenceDiagram
    participant A as Dịch vụ thanh toán
    participant C as HTTP client
    participant G as Gateway
    participant S as Máy chủ tạo đơn
    A->>C: POST /orders
    C->>G: Gửi request
    G->>S: Chuyển tiếp
    S->>S: Ghi đơn hàng thành công
    S-->>G: 201 Created
    Note over G,C: Kết nối lỗi hoặc hết thời gian chờ
    G--xC: Không giao được response
    C-->>A: Timeout / IOException
```

Ứng dụng nhận timeout **không có bằng chứng** rằng đơn hàng chưa được tạo. Nếu tự động gửi lại `POST /orders`, có thể tạo đơn trùng. Đây là trạng thái *kết quả không chắc chắn* của hệ thống phân tán.

Hướng xử lý phụ thuộc hợp đồng API: dùng **idempotency key** nếu server hỗ trợ và lưu nhận diện yêu cầu; tra cứu trạng thái theo mã giao dịch; hoặc có cơ chế đối soát. Chỉ đặt retry trong HTTP client không thể giải bài toán này.

## 8. Timeout, deadline và retry qua nhiều tầng

### 8.1. Timeout là nhiều đồng hồ khác nhau

| Giới hạn | Nó bảo vệ điều gì? | Điều thường bị hiểu nhầm |
| --- | --- | --- |
| DNS/resolve timeout (nếu stack hỗ trợ) | Đợi phân giải tên | Không phải mọi thư viện đều cung cấp riêng |
| Connect timeout | Thời gian tạo kết nối mới đến một hop | Không giới hạn toàn bộ thời gian của request khi kết nối được tái sử dụng |
| TLS handshake timeout (nếu có) | Thời gian đàm phán kênh TLS | Có thể do transport/library quản lý, không luôn là một tùy chọn độc lập |
| Response/request timeout | Thời gian đợi response hoặc giao dịch theo hợp đồng thư viện | Ngữ nghĩa khác nhau giữa JDK HttpClient, Spring và transport phía dưới; cần đọc tài liệu đúng phiên bản |
| Read/inactivity timeout (nếu có) | Thời gian không nhận dữ liệu như mong đợi | Một response truyền rất chậm vẫn có thể kéo dài nếu chỉ giới hạn “không hoạt động” |
| **Deadline nghiệp vụ** | Ngân sách thời gian tối đa caller cho phép để hoàn tất toàn bộ thao tác, gồm cả retry | Phải tính thời gian chờ, backoff và nhiều lời gọi con, không chỉ một lần kết nối |

Ví dụ một thao tác có **deadline 2,5 giây**; gateway có thể giới hạn tối đa **2 giây** cho upstream và origin dành một phần nhỏ hơn cho xử lý. Các giá trị chỉ mang tính minh họa; thực tế cần tính độ trễ mạng, xếp hàng, retry, p95/p99 và mức ưu tiên nghiệp vụ. Một tầng bên trong có timeout **dài hơn** deadline của caller thường tạo ra công việc tiếp tục chạy sau khi caller đã từ bỏ kết quả.

Khi caller hủy lời gọi hoặc timeout, server **không nhất thiết** hủy được công việc đã bắt đầu; điều này phụ thuộc giao thức, khả năng truyền tín hiệu hủy và cách xử lý của ứng dụng.

### 8.2. Retry có thể khuếch đại tải

Giả sử HTTP client thử tối đa **3 lần** và gateway cũng thử tối đa **3 lần** cho mỗi lần nhận request. Một thao tác ở caller có thể gây ra tới **9 lần gửi xuống origin** nếu các điều kiện retry đều kích hoạt. Nếu còn thêm lớp retry, tải tăng mạnh trong lúc hệ thống vốn đã sự cố.

Nguyên tắc:

- Đặt retry ở **một hoặc ít tầng có chủ đích**, thống nhất giới hạn số lần, ngân sách deadline và khả năng hủy.
- Chỉ retry khi **ngữ nghĩa thao tác cho phép**. Các phương thức có tính idempotent theo HTTP như GET/PUT khác với một POST tạo giao dịch; ngay cả GET cũng có thể gây tải lớn, còn POST có thể an toàn để retry nếu API thiết kế idempotency.
- Phân biệt lỗi tạm thời với lỗi cấu hình/quyền truy cập. `400`, `401`, `403` thường không được giải quyết bằng retry y nguyên; `429` và một số `5xx` có thể retry theo hợp đồng API.
- Dùng exponential backoff có jitter, tuân thủ `Retry-After` khi thích hợp, và dừng khi hết deadline.
- Đặt circuit breaker, concurrency limit hoặc bulkhead tại nơi thật sự cần ngăn một upstream lỗi làm cạn tài nguyên caller; các cơ chế này không thay cho timeout.

Tránh dùng câu “retry mọi IOException” như quy tắc tổng quát: một lỗi đọc response của POST có thể xảy ra **sau khi** server đã ghi dữ liệu.

### 8.3. Pool kết nối cũng chịu tác động của hạ tầng

Tái sử dụng `HttpClient` và pool thường giảm chi phí thiết lập kết nối, TLS và giảm socket churn. Tuy nhiên, gateway/load balancer có thể chủ động đóng idle connection; DNS có thể đổi IP; proxy có thể đặt giới hạn kết nối; client có thể gặp “stale connection”. Thư viện cần quản lý việc mở lại kết nối và ứng dụng cần theo dõi lỗi, số kết nối đang dùng, hàng đợi chờ kết nối và thời gian chờ.

Không tạo client/connection pool mới cho **mỗi request** nếu không có lý do đặc biệt. Với Spring `RestClient` hoặc `WebClient`, lựa chọn request factory / connector / transport sẽ quyết định chi tiết pooling, TLS và các timeout khả dụng; không suy diễn hành vi từ tên API cấp cao.

## 9. Ví dụ Java: phần client kiểm soát và phần bên ngoài kiểm soát

Ví dụ sau dùng **JDK HttpClient** (Java 11 trở lên) gọi API đơn hàng minh họa. Các hostname và token là giả định; đây là đoạn minh họa cấu hình, không thực hiện request thật.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

public final class OrderGateway {
    // Tái sử dụng client để tận dụng việc quản lý kết nối.
    private final HttpClient httpClient = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public String fetchOrder(String accessToken)
            throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://orders.example.com/v1/orders/42"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + accessToken)
                .GET()
                .build();

        try {
            HttpResponse<String> response =
                    httpClient.send(
                            request,
                            HttpResponse.BodyHandlers.ofString());

            if (response.statusCode() == 200) {
                return response.body();
            }
            if (response.statusCode() == 404) {
                throw new IOException("Order does not exist");
            }
            throw new IOException(
                    "Upstream returned HTTP " + response.statusCode());
        } catch (HttpTimeoutException e) {
            throw new IOException(
                    "Timed out while calling order API", e);
        }
    }
}
```

Trong ví dụ:

- **Ứng dụng** quyết định gọi đơn hàng 42, lấy access token từ cơ chế quản lý bí mật và quyết định cần xử lý status nào.
- **HTTP client** quản lý transport, connect timeout, cấu hình redirect và thời gian yêu cầu. `HttpRequest.timeout` giới hạn thời gian nhận response theo hợp đồng của JDK API; không nên tự suy ra mọi dạng streaming/body/logic nghiệp vụ đều có cùng deadline.
- **Mạng, DNS, proxy, TLS, gateway và origin** vẫn có thể làm phát sinh trễ hoặc lỗi ngoài khả năng kiểm soát trực tiếp của đoạn mã.
- Đoạn mã **chưa triển khai retry, idempotency, logging, distributed tracing, kiểm tra JSON hay deadline tổng cho chuỗi thao tác**. Những chính sách này cần bổ sung theo yêu cầu thực tế. Nếu bắt `InterruptedException` ở tầng trên, cần xử lý đúng tín hiệu hủy hoặc khôi phục trạng thái interrupt theo hợp đồng của tầng đó.

Nếu hệ thống cần forward proxy, `HttpClient.Builder.proxy(ProxySelector)` cho phép cấu hình theo chính sách môi trường; proxy có thể đòi xác thực riêng. Không gán nhầm `Authorization` dành cho origin thành credential của proxy.

Với Spring:

- `RestClient` phù hợp code gọi đồng bộ theo mô hình imperative; khả năng timeout/connection pool phụ thuộc `ClientHttpRequestFactory`/transport được chọn. API `retrieve()` có quy tắc xử lý status lỗi riêng cần cấu hình hoặc bắt đúng loại ngoại lệ.
- `WebClient` cung cấp API phản ứng bất đồng bộ theo Reactor; timeout, pool, TLS và proxy phụ thuộc connector như Reactor Netty. Không nên gọi `block()` tùy tiện trong đường xử lý non-blocking.
- Cả hai chỉ là **cách ứng dụng sử dụng HTTP client**; chúng không làm biến mất gateway, proxy, DNS hoặc các ranh giới tin cậy bên ngoài.

Một chính sách tốt cần được mô tả rõ thành **hợp đồng client**: base URL, auth, timeout/deadline, redirect, số retry tối đa, loại lỗi retry được, cách log/trace và ý nghĩa của từng status. Đừng rải rác các quy tắc đó vào nhiều call site khó kiểm soát.

## 10. Chẩn đoán một lời gọi lỗi qua nhiều hop

Ví dụ production: caller báo “`GET /v1/orders/42` đôi khi trả `504`”. Sơ đồ giả định:

```text
Caller (deadline 2500 ms)
  -> HTTP client
  -> Gateway (upstream timeout 2000 ms)
  -> Orders service
  -> Database
```

Một cách phân tích có cơ sở:

1. **Xác định đầu ra thực tế:** caller nhận HTTP `504` hay tự ném timeout? Nếu là `504`, có thành phần HTTP đã tạo response; nếu là timeout của client, caller không nhận response hoàn chỉnh.
2. **Ghép dấu vết:** kiểm tra trace ID/correlation ID qua caller, gateway, orders service và database; so thời gian và mã kết quả. Tránh đưa token hoặc dữ liệu cá nhân vào log.
3. **Xác định hop bị giới hạn:** nếu gateway trả `504` tại mốc gần 2.000 ms, kiểm tra upstream có đang chờ database, pool connection, lock hoặc một dịch vụ con hay không. Nếu orders không thấy request, xem routing, connection và logs gateway.
4. **Kiểm tra retry và tính tải:** caller, gateway hoặc service mesh có thử lại không? Nếu có, số request thực tế vào orders có thể lớn hơn số yêu cầu nghiệp vụ.
5. **Kết luận theo bằng chứng:** mã `504` chỉ nói gateway không nhận được kết quả upstream đúng hạn; chưa chứng minh origin không xử lý hay dữ liệu không được ghi.

Nên quan sát tối thiểu: lượng request, tỉ lệ thành công/lỗi theo status và *nguồn lỗi*, latency theo percentiles, thời gian DNS/connect/TLS nếu đo được, pool và số kết nối đang sử dụng, timeout, retry, retry attempts, queueing, thời gian ở gateway và origin. Trace span riêng cho từng downstream call giúp nhìn ra phần lớn thời gian tiêu ở hop nào.

### Một số điểm dễ nhầm khi điều tra

| Triệu chứng | Cách hiểu thiếu an toàn | Cách hiểu đúng hơn |
| --- | --- | --- |
| Origin không có log | “Request chắc chắn chưa đến server” | Có thể bị chặn trước origin, lỗi trước khi log, sai instance hoặc thiếu log |
| Client timeout sau POST | “Server chưa ghi dữ liệu” | Kết quả chưa biết; cần idempotency/tra cứu trạng thái |
| Response `401` | “Token do client gửi luôn sai” | Có thể do token hết hạn, audience/scope, gateway hoặc origin policy |
| DNS trả một IP | “Chỉ có một server nhận request” | IP có thể thuộc LB/CDN/gateway rồi định tuyến tới nhiều instance |
| HTTPS thành công | “Mọi hop đều mã hóa đầu cuối” | Cần kiểm tra vị trí TLS termination và kết nối phía sau |
| Tăng mọi timeout | “Giảm hẳn lỗi” | Có thể làm cạn thread/connection, tăng thời gian giữ tài nguyên và che giấu nghẽn |

## 11. Bài thực hành suy luận kiến trúc

**Tình huống A — 429 tại gateway.** Một ứng dụng đồng thời gửi 500 yêu cầu đọc dữ liệu. Gateway có quota 100 request/giây và trả `429` kèm `Retry-After`. Bạn sẽ sửa ở đâu?

*Gợi ý:* ứng dụng và client nên giới hạn concurrency/rate ở phía gọi, tôn trọng hướng dẫn retry của API, dùng backoff có jitter và deadline. Tăng số retry vô điều kiện sẽ làm áp lực lên gateway lớn hơn.

**Tình huống B — POST thành công ở server nhưng caller timeout.** Caller muốn gửi lại ngay vì không thấy `201`. Bạn cần kiểm tra điều gì?

*Gợi ý:* xác minh API có idempotency key, mã giao dịch hay API tra cứu trạng thái không; đo lại thời gian từng hop; không coi timeout là bằng chứng yêu cầu chưa được thực hiện.

**Tình huống C — Chỉ lỗi tại môi trường công ty.** Cùng URI gọi được trên laptop cá nhân nhưng fail với `407` trong mạng công ty.

*Gợi ý:* tìm forward proxy outbound và cơ chế xác thực của proxy; xác thực proxy khác xác thực API; kiểm tra liệu HTTPS đi qua CONNECT hay cấu hình proxy đặc thù.

**Tình huống D — HTTPS tới gateway, nội bộ service mesh.** Nhóm bảo mật hỏi đường truyền đã bảo vệ đến đâu.

*Gợi ý:* vẽ từng hop, chỉ ra TLS termination, việc mở kết nối mới, mTLS giữa các workload và điểm nào có thể đọc hoặc sửa HTTP message. Chỉ nhìn scheme `https://` tại caller là chưa đủ.

## 12. Checklist thiết kế trước khi tích hợp HTTP

- [ ] Xác định caller, thư viện HTTP client, endpoint logic và từng trung gian thực tế.
- [ ] Biết ai quản lý DNS, proxy, TLS/mTLS, chứng chỉ và connection pooling.
- [ ] Phân biệt auth của proxy, gateway, service và quyền truy cập nghiệp vụ.
- [ ] Xác định status nào do gateway/origin có thể tạo; giữ trace/correlation ID xuyên các hop.
- [ ] Đặt connect timeout, request/response timeout thích hợp và **deadline tổng** của thao tác.
- [ ] Chỉ retry khi hợp đồng API cho phép; có giới hạn, backoff/jitter và idempotency khi cần.
- [ ] Bảo vệ token, header nhạy cảm, body và dữ liệu cá nhân khi logging/tracing.
- [ ] Kiểm thử DNS lỗi, mất kết nối, TLS lỗi, 401/403/407/429/502/503/504, response chậm, response không hợp lệ và trường hợp server xử lý xong nhưng caller không nhận phản hồi.

**Ghi nhớ:** Ứng dụng chịu trách nhiệm về **ý nghĩa và kết quả nghiệp vụ**; HTTP client chịu trách nhiệm **thực thi lời gọi theo cấu hình**; hạ tầng trung gian chịu trách nhiệm **chuyển tiếp và áp chính sách theo từng hop**; máy chủ đích chịu trách nhiệm **xử lý tài nguyên/nghiệp vụ**. Một request có thể thành công ở hop này nhưng thất bại ở hop khác. Thiết kế HTTP client tin cậy bắt đầu từ việc nhìn toàn bộ chuỗi, chứ không chỉ từ một lệnh `send()` hay `retrieve()`.
