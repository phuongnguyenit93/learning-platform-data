# Cổng vào API (API gateway) và bộ cân bằng tải: vị trí trong luồng HTTP

Khi một ứng dụng gọi `https://api.example.test/v1/orders/123`, URL chỉ cho client biết **điểm vào công khai** của hệ thống. Phía sau tên miền đó có thể là nhiều máy chủ, nhiều bản sao của cùng một dịch vụ và nhiều dịch vụ khác nhau. **API gateway** giúp đưa request tới đúng API và áp dụng các chính sách ở điểm vào; **load balancer (bộ cân bằng tải)** phân phối lưu lượng giữa các đích có thể phục vụ request. Hai thành phần thường cùng tham gia vào hành trình HTTP request–response nhưng giải quyết các vấn đề khác nhau.

Bài học thuộc nhóm **Thành phần giao tiếp** và tập trung vào câu hỏi thực hành: *Gateway đứng ở đâu, load balancer đứng ở đâu, ai quyết định route, ai chọn instance, ai trả status code và cách lần theo một request qua các chặng?* Từ đó, ta có thể đọc chính xác URL, method, header, body, status, cache, redirect, content negotiation, phiên bản HTTP và lỗi truyền tải.

## 1. Hai chức năng cốt lõi: chọn API và chọn instance

**API gateway** là điểm vào xử lý request ở tầng ứng dụng, thường hiểu HTTP. Gateway có thể:

- Chọn **dịch vụ logic** dựa trên hostname, method, path, version hoặc chính sách route.
- Thực thi **chính sách API**: xác thực, kiểm tra quyền theo phạm vi được giao, giới hạn tốc độ, quota, CORS, giới hạn kích thước body.
- Chuyển tiếp, bổ sung hoặc biến đổi request/response theo hợp đồng; đôi khi tổng hợp dữ liệu từ nhiều upstream.
- Quan sát request bằng log, metric, trace ID; quản lý timeout và quy tắc phản hồi lỗi.

**Load balancer** chọn một **đích phục vụ** trong nhóm đích khả dụng nhằm chia tải và duy trì tính sẵn sàng. Một đích có thể là **gateway instance**, **origin server instance** hoặc **service replica**. Tùy loại bộ cân bằng tải, việc chọn đích diễn ra theo kết nối/luồng mạng hoặc theo HTTP request.

Ví dụ, hai quyết định khác nhau:

1. Gateway đọc `GET /v1/products/42` và chọn **Product Service**, trong khi `POST /v1/orders` được route tới **Order Service**.
2. Load balancer chọn một trong các instance `order-1`, `order-2`, `order-3` đang hoạt động để xử lý request thuộc Order Service.

Có thể biểu diễn bằng hai câu hỏi:

| Thành phần | Câu hỏi chính | Ví dụ quyết định |
| --- | --- | --- |
| API gateway | **Request này thuộc API/dịch vụ nào và có được đi tiếp không?** | `/v1/orders/**` → Order Service; yêu cầu token hợp lệ |
| Load balancer | **Trong các đích có thể phục vụ, chọn đích nào cho lưu lượng này?** | `order-2:8080` trong nhóm ba replica đủ điều kiện |

> **Quan trọng:** Đây là phân biệt về **chức năng**, không bắt buộc phải là hai sản phẩm hay hai tiến trình. Một API gateway có thể tự load balance các upstream; một load balancer L7 cũng có thể route theo path và áp dụng một số chính sách. Ranh giới thực tế phụ thuộc kiến trúc.

## 2. Vị trí trong hành trình client → server

Một kiến trúc có nhiều instance gateway và nhiều replica backend:

```mermaid
flowchart LR
    C["Client\nBrowser / Mobile / Service"] --> E["CDN / WAF\n(tùy chọn)"]
    E --> L1["Load balancer đầu vào\nchia tải gateway"]
    L1 --> G1["API Gateway A"]
    L1 --> G2["API Gateway B"]
    G1 --> P["Pool / service discovery\nchọn instance"]
    G2 --> P
    P --> O1["Order Service 1"]
    P --> O2["Order Service 2"]
    P --> O3["Order Service 3"]
    O1 --> D[("Database")]
    O2 --> D
    O3 --> D
```

Trong ví dụ, client chỉ biết `api.example.test`. Load balancer đầu vào phân phối kết nối hoặc request tới các gateway instance. Gateway kiểm tra chính sách, chọn Order Service theo URL và gửi tới một instance backend; việc chọn instance có thể do chính gateway, client-side service discovery hoặc một load balancer nội bộ đảm nhận.

Một request không nhất thiết đi qua **tất cả** các ô trên hình. Một số hệ thống nhỏ chỉ có một reverse proxy kiêm gateway và load balancer; một số hệ thống lớn có CDN, ingress, API gateway, service mesh và nhiều tầng LB. Không nên tự suy ra số hop chỉ từ tên miền công khai.

### Ba cách sắp xếp đều có thể hợp lệ

```mermaid
flowchart TB
    subgraph A["Mô hình A: LB đứng trước gateway"]
        C1["Client"] --> LBA["LB"]
        LBA --> GA["Gateway 1 / Gateway 2"]
        GA --> OA["Backend"]
    end
    subgraph B["Mô hình B: gateway chọn replica"]
        C2["Client"] --> GB["Gateway + thuật toán cân bằng"]
        GB --> OB["Replica 1 / Replica 2"]
    end
    subgraph C["Mô hình C: gateway rồi LB nội bộ"]
        C3["Client"] --> GC["Gateway"]
        GC --> LBC["LB nội bộ"]
        LBC --> OC["Replica 1 / Replica 2"]
    end
```

- **LB trước gateway:** giúp một hostname phục vụ nhiều gateway instance và tiếp tục hoạt động khi một gateway không sẵn sàng.
- **Gateway tự chọn replica:** thuận tiện khi gateway tích hợp service discovery/load balancing cho từng dịch vụ.
- **LB sau gateway:** gateway quyết định dịch vụ logic, LB nội bộ chọn instance và xử lý sức khỏe endpoint.

Cả ba có thể cùng hiện diện trong cùng hệ thống ở những tầng khác nhau. “Gateway trước hay sau load balancer?” **không có một thứ tự cố định cho mọi kiến trúc**; cần hỏi *LB đang cân bằng nhóm đích nào*.

## 3. Load balancer tầng 4 và tầng 7 khác nhau ra sao?

Load balancer thường được mô tả theo lớp thông tin nó dùng để đưa ra quyết định.

| Tiêu chí | L4 (transport/network flow) | L7 (HTTP-aware) |
| --- | --- | --- |
| Thông tin để phân phối | Địa chỉ IP, port, thông tin flow TCP/UDP và tình trạng backend | Có thể đọc hostname/authority, path, method, header, cookie; cũng xét tình trạng backend |
| Đơn vị phân phối điển hình | Kết nối TCP hoặc luồng mạng như UDP flow | HTTP request/stream hoặc kết nối, tùy sản phẩm và cấu hình |
| Có nhất thiết giải mã HTTPS? | Không; có thể chuyển tiếp lưu lượng TLS mà không đọc HTTP | Muốn route theo path/header bên trong HTTPS, thường phải có điểm giải mã TLS phù hợp |
| Có sửa HTTP header/body được không? | Thường không | Có thể, nếu được cấu hình |
| Phù hợp | Cân bằng TCP/UDP, TLS passthrough, hiệu năng mạng | Route theo URL/API, chính sách HTTP, header-based routing |
| Lưu ý | Không biết `GET /orders` hay `POST /payments` khi chỉ chuyển byte mã hóa | Phải quản lý HTTP semantics, request parsing, timeout, TLS và trust boundary |

### L4: một kết nối có thể mang nhiều request

Giả sử L4 LB chọn `gateway-1` cho một kết nối TCP. HTTP/1.1 có thể tái sử dụng kết nối, HTTP/2 có thể mang nhiều **stream** trên cùng kết nối. Khi đó nhiều request của client có thể tiếp tục đi qua cùng gateway instance; thuật toán phân phối **kết nối** không có nghĩa mỗi HTTP request sẽ được chia đều qua các backend.

Với HTTP/3, dữ liệu chạy trên **QUIC qua UDP**, nên thiết bị cân bằng ở lớp thấp hơn cần xử lý flow/connection QUIC theo thiết kế; không thể giả định mô hình một TCP connection giống HTTP/1.1.

### L7: có thể phân phối theo request

Một LB hiểu HTTP có thể chọn upstream theo method/path, cookie hoặc chính sách khác. Nó có thể phục vụ nhiều virtual host trên cùng địa chỉ và áp dụng giới hạn về request/header/body. Khi L7 LB đứng trước gateway, nó có thể chọn **gateway instance**; khi đứng sau gateway, nó có thể chọn **application replica**.

Từ đó có một hệ quả thực tế: **LB L7 và API gateway có phần chức năng giao nhau**. Khi kiến trúc cần auth, API keys, quota, versioning, chính sách theo consumer và quan sát API, vai trò gateway thường được mô tả rõ hơn; nhưng một sản phẩm triển khai có thể gộp các khả năng đó.

## 4. Diễn giải một request đi qua gateway và LB

Giả sử hệ thống có hostname public `api.example.test`, hai gateway instance và ba bản sao Order Service. Người dùng gọi:

```http
GET /v1/orders/123?include=items HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
X-Request-ID: req-123

```

`<access-token>` chỉ là ký hiệu minh họa, không phải token thật. Khi đọc luồng xử lý, tách các bước theo trách nhiệm:

1. **URL/DNS:** client phân tích `https://api.example.test`, tra DNS. Địa chỉ trả về có thể là CDN/LB hoặc một điểm vào khác, không nhất thiết là IP của Order Service.
2. **Kết nối/TLS:** client thiết lập kết nối bảo mật tới điểm kết thúc TLS tương ứng. Nếu L4 LB dùng TLS passthrough, TLS có thể kết thúc tại gateway; nếu edge/L7 LB terminate TLS, gateway có thể nhận một kết nối HTTP/TLS khác.
3. **Chọn gateway instance:** LB đầu vào chọn gateway đang hoạt động theo thuật toán và tình trạng endpoint. Client thường không thấy tên instance này.
4. **Nhận HTTP message:** gateway đọc method `GET`, path/query, authority, header và xác định route hợp lệ.
5. **Áp dụng chính sách:** kiểm tra token/quota/rate limit/body size hoặc các quy tắc khác; nếu bị từ chối, gateway **có thể tạo HTTP response ngay tại đây**.
6. **Chọn dịch vụ logic:** route `GET /v1/orders/**` đến Order Service, trong khi một route khác sẽ chọn Product Service.
7. **Chọn replica:** gateway hoặc LB nội bộ chọn `order-2:8080` trong tập instance khỏe mạnh.
8. **Gọi upstream:** gửi HTTP request lên chặng nội bộ. Có thể giữ nguyên path hoặc viết lại theo cấu hình; method, body và các header liên quan phải được truyền đúng hợp đồng.
9. **Xử lý ở origin:** Order Service xác thực/phân quyền cần thiết, đọc đơn hàng và tạo status/header/body; có thể truy vấn DB hoặc gọi dịch vụ khác.
10. **Đường về:** response đi qua gateway/LB, nơi có thể thêm metadata, nén, cache hoặc chuyển đổi theo chính sách, sau đó về client.
11. **Client xử lý:** đọc status (ví dụ `200`), `Content-Type` và body JSON; xử lý lỗi nếu có.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant L as LB đầu vào
    participant G as Gateway instance
    participant B as LB / chọn replica
    participant O as Order Service replica

    C->>L: GET /v1/orders/123
    L->>G: Chuyển kết nối / request
    Note over G: Route + auth + quota
    alt Chính sách không cho phép
        G-->>L: 401 / 403 / 429
        L-->>C: HTTP response tương ứng
    else Chính sách cho phép
        G->>B: GET /v1/orders/123
        B->>O: Chọn instance đang khỏe
        O-->>B: 200 OK + JSON
        B-->>G: HTTP response upstream
        G-->>L: 200 OK + JSON
        L-->>C: 200 OK + JSON
    end
```

Điều cần quan sát là **hai thời điểm có thể dừng**: gateway từ chối trước khi gọi backend, hoặc gateway gửi request đến origin rồi phản hồi. Một số LB cũng có thể tự trả lỗi khi không tìm được backend/gateway khỏe mạnh.

## 5. Gateway định tuyến theo những thành phần nào của HTTP?

Gateway thường có một **bảng route** do người vận hành cấu hình. Ví dụ:

| Điều kiện | Dịch vụ logic | Xử lý thêm |
| --- | --- | --- |
| `GET /v1/products/{id}` | Product Service | Có thể cho phép cache GET công khai |
| `GET /v1/orders/{id}` | Order Service | Yêu cầu access token/permission đọc đơn |
| `POST /v1/orders` | Order Service | Kiểm tra body, auth, kích thước, idempotency key nếu API dùng |
| `POST /v1/payments` | Payment Service | Quota và chính sách xác thực chặt chẽ |
| `OPTIONS /v1/orders` với CORS preflight hợp lệ | Có thể xử lý tại gateway | Trả các header CORS theo chính sách nếu gateway chịu trách nhiệm |
| URL không khớp route | Không có upstream | Gateway có thể trả `404 Not Found` ngay |

Bảng giả định để minh họa cách thiết kế, **không phải quy định bắt buộc của HTTP**. Một router thực tế còn có thể khớp theo hostname, version, query, header, tên consumer hoặc các điều kiện khác. Quy tắc ưu tiên route phải xác định rõ để tránh request đi nhầm dịch vụ.

### Route không giống redirect

Khi gateway *route* request tới upstream, client thường vẫn ở cùng URL public và không biết hostname nội bộ. Khi gateway trả `301`, `302`, `307` hoặc `308` kèm `Location`, đó là **redirect**, khiến client có thể tạo **request mới** tới URL khác.

```text
Route/forward:
Client -> Gateway -> Order Service -> Gateway -> Client
  (client không cần mở URL mới)

Redirect:
Client -> Gateway -- 308 Location: /v2/orders/123 --> Client
Client -> Gateway với URL /v2/orders/123
  (một request mới được khởi tạo)
```

Các quy tắc redirect ảnh hưởng method/body: `307` và `308` giữ nguyên method/body khi client tự theo redirect; `303` hướng tới GET (trừ HEAD), còn `301`/`302` có hành vi tương thích lịch sử đối với một số request POST.

### Path rewrite và header Host

Giả sử public API dùng `/api/v1/orders/123` nhưng ứng dụng nội bộ chỉ hiểu `/v1/orders/123`. Gateway có thể bỏ tiền tố `/api` **nếu cấu hình chủ đích**. Khi đó backend thấy path khác client, nhưng thao tác nghiệp vụ cần giữ đúng ý nghĩa.

`Host` (HTTP/1.1), `:authority` (HTTP/2/HTTP/3) và SNI của TLS phục vụ các mục đích liên quan nhưng không đồng nhất. Gateway phải định nghĩa rõ authority nào dùng cho routing, authority nào gửi upstream, cách tạo `Location` và absolute URL, tránh tạo link sai hoặc tin giá trị giả mạo do client gửi.

## 6. Gateway thực thi chính sách trước khi gọi origin

API gateway thường là nơi hợp lý để áp dụng chính sách dùng chung giữa các API, nhưng điều đó **không làm mất trách nhiệm bảo mật/nghiệp vụ của origin**.

### Xác thực, phân quyền và identity

- Gateway có thể yêu cầu API key, OAuth access token, chữ ký request hoặc định danh từ mTLS.
- Gateway có thể kiểm tra tính hợp lệ của token, phạm vi `scope` hoặc quyền được định nghĩa trong chính sách; request không hợp lệ có thể bị chặn.
- Với API dùng bearer token, phải xác minh thông tin theo hợp đồng (chữ ký hoặc introspection, issuer, audience, thời hạn, quyền...), không coi việc chuỗi token tồn tại là đủ.
- Origin vẫn cần bảo vệ tài nguyên theo **người dùng/tenant/đối tượng** và không mặc định tin header do client tự khai báo. Nếu gateway truyền identity nội bộ, phải có ranh giới mạng/tin cậy và cơ chế không cho client giả mạo.

Phân biệt status thường gặp:

| Status | Tình huống thường thấy |
| --- | --- |
| `401 Unauthorized` | Thiếu hoặc không có thông tin xác thực hợp lệ đối với tài nguyên; response `401` cần thông tin thử thách xác thực phù hợp (`WWW-Authenticate`) |
| `403 Forbidden` | Đã hiểu yêu cầu nhưng không cho phép thực hiện, có thể vì thiếu quyền |
| `407 Proxy Authentication Required` | **Forward proxy** đòi xác thực với chính proxy; không phải cơ chế mặc định của API gateway đối với người dùng API |
| `429 Too Many Requests` | Vượt rate limit/quota theo chính sách |
| `413 Content Too Large` | Kích thước request body vượt giới hạn được áp dụng |

Status cho client biết loại kết quả HTTP, **không cho biết chắc lớp nào tạo ra status**. Gateway có thể tạo `403`, nhưng origin cũng có thể trả `403` rồi gateway chuyển tiếp nguyên mã đó.

### Rate limit khác load balancing

Hai cơ chế thường bị nhầm:

- **Load balancing**: phân phối request/kết nối giữa các instance có thể phục vụ.
- **Rate limiting**: quyết định **có cho request tiếp tục hay không** dựa vào mức sử dụng, danh tính hoặc quota trong cửa sổ thời gian.

Ví dụ một người dùng gọi 1.000 request/giây, có mười backend khỏe mạnh **không tự động có nghĩa** 1.000 request/giây được phép. Gateway có thể giới hạn riêng người dùng, client ID, API key hoặc endpoint. Khi vượt hạn mức, `429` có thể kèm `Retry-After` để client biết thời gian nên chờ, nhưng không phải hệ thống nào cũng cung cấp header đó.

Khi có nhiều gateway instance, rate limiter cần chiến lược nhất quán phù hợp (ví dụ bộ đếm dùng chung) nếu chính sách yêu cầu **quota toàn hệ thống**. Bộ đếm độc lập tại mỗi instance có thể khiến giới hạn quan sát được thay đổi theo quyết định cân bằng tải.

### CORS, body, content negotiation

Gateway có thể xử lý **CORS preflight `OPTIONS`**, chèn hoặc kiểm tra các header CORS theo chính sách của ứng dụng. CORS chủ yếu được **trình duyệt** thực thi để kiểm soát khả năng JavaScript đọc response cross-origin; nó không thay thế xác thực server.

Gateway có thể chặn request quá lớn, kiểm tra `Content-Type`, hoặc thương lượng/chuyển đổi biểu diễn. Cần tách:

- `Content-Type` của request: media type **body client đang gửi**.
- `Accept` của request: media type client **muốn nhận** trong response.
- `Accept-Encoding`: các cách mã hóa nội dung mà client có thể hiểu.
- `Content-Encoding` và `Vary`: metadata response cần nhất quán nếu gateway nén hoặc thay đổi biểu diễn để cache sử dụng đúng biến thể.

Một gateway sửa JSON body phải cập nhật metadata liên quan như `Content-Type`, độ dài, validator/cache và chữ ký nếu có. Chính sách có thể khiến gateway trả `406 Not Acceptable` hoặc `415 Unsupported Media Type`, tùy lỗi và hợp đồng API.

## 7. Load balancer chọn backend dựa trên tiêu chí gì?

Sau khi gateway quyết định **gọi Order Service**, việc chọn một replica có thể theo nhiều chiến lược:

| Chiến lược | Cách chọn điển hình | Ưu/nhược điểm cần nhớ |
| --- | --- | --- |
| Round robin | Luân phiên các endpoint được xem là khả dụng | Đơn giản, phù hợp instance gần tương đương; chưa phản ánh tải công việc của từng request |
| Weighted round robin | Instance có trọng số cao nhận tỷ phần lựa chọn lớn hơn | Dùng khi năng lực máy khác nhau hoặc rollout; trọng số phải được quản lý hợp lý |
| Least connections / least requests | Ưu tiên backend ít kết nối hoặc ít request đang xử lý, tùy thuật toán | Có thể hữu ích khi request dài/ngắn khác nhau; cách tính phụ thuộc sản phẩm |
| Hash theo khóa | Chọn backend dựa trên hash của khóa như session/user ID | Có thể tạo tính ổn định điểm đến; cần tránh lệch tải, thay đổi membership |
| Consistent hashing | Phân bố khóa sao cho thay đổi tập endpoint làm xáo trộn ít khóa hơn so với hash modulo đơn giản | Phù hợp một số trường hợp gắn state/cache; không đảm bảo cân bằng tuyệt đối |
| Random / power of two choices | Chọn ngẫu nhiên hoặc so sánh tải giữa hai ứng viên | Hữu ích ở quy mô lớn khi có chỉ số tải phù hợp |

Các chiến lược trên **không thay thế kiểm tra sức khỏe**. LB cần biết tập endpoint nào có thể nhận request.

### Health check và khả năng sẵn sàng

- **Active health check:** định kỳ gọi endpoint kiểm tra hoặc kết nối đến đích để đánh giá.
- **Passive health check:** dựa vào kết quả lưu lượng thật như thất bại kết nối hoặc response lỗi theo cấu hình.
- **Readiness khác liveness:** một tiến trình có thể còn chạy (live) nhưng chưa sẵn sàng nhận traffic (not ready), ví dụ chưa kết nối database hoặc đang khởi động.
- **Drain/graceful shutdown:** khi rút một instance khỏi pool, hệ thống cần giảm/ngừng cấp request mới và cho request đang chạy hoàn thành trong giới hạn thiết kế.

Không có backend healthy có thể khiến LB/gateway trả `503 Service Unavailable` hoặc lỗi khác theo sản phẩm, thay vì gửi tới một endpoint bất kỳ.

### Sticky session và trạng thái ứng dụng

Nếu ứng dụng giữ session chỉ trong bộ nhớ của một instance, một số hệ thống cấu hình **session affinity/sticky session** bằng cookie hoặc khóa định tuyến. Cách này có thể giúp phiên đi về cùng backend nhưng làm cân tải khó hơn và dễ ảnh hưởng khi instance bị loại. Thiết kế API stateless, session store chung hoặc cơ chế di chuyển state thường giúp scale/resilience tốt hơn.

**Cẩn thận với retry/failover:** nếu request `POST` đã được origin xử lý nhưng response bị mất, LB/gateway gửi lại request tới instance khác có thể tạo tác dụng phụ trùng. Không bật retry không điều kiện cho nghiệp vụ thanh toán/đơn hàng; dùng giới hạn retry và idempotency key theo hợp đồng API.

## 8. Một request có thể được cân bằng ở nhiều cấp

Xét hành trình:

```mermaid
sequenceDiagram
    autonumber
    participant C as Mobile Client
    participant L1 as Edge LB (L4/L7)
    participant G as Gateway B
    participant L2 as Internal LB
    participant O as Order Service 2
    participant D as Database

    C->>L1: POST /v1/orders
    L1->>G: Chọn Gateway B
    Note over G: Validate token, rate limit, route
    G->>L2: Chọn nhóm Order Service
    L2->>O: Chọn Order Service 2
    O->>D: Ghi đơn hàng
    D-->>O: Đơn hàng #123
    O-->>L2: 201 Created + Location
    L2-->>G: 201 Created
    G-->>L1: 201 Created
    L1-->>C: 201 Created
```

Mỗi mũi tên HTTP đại diện **chặng giao tiếp logic**, không nhất thiết mỗi ô tạo một kết nối TCP mới cho mỗi request; hệ thống có thể tái sử dụng kết nối và multiplexing. `201 Created` có thể được origin tạo rồi đi qua nhiều tầng trước khi đến client. Khi quan sát response, client không thể suy ra ngay instance nào đã ghi dữ liệu nếu không có cơ chế tracing/log.

Nếu gateway tự cân bằng replica, `L2` có thể biến mất; nếu LB đầu vào là L4 passthrough, nó chuyển luồng TLS và không nhìn thấy body HTTP. Kiến trúc thực tế phải được xác định từ cấu hình và quan sát chặng tương ứng.

## 9. Header và kết nối khi request đi qua gateway/LB

### Những thông tin HTTP cần giữ đúng

| Nhóm thông tin | Tại gateway/L7 LB cần quan tâm |
| --- | --- |
| Method `GET`/`POST`/`PUT`/`DELETE` | Giữ ý nghĩa thao tác; rewrite không được âm thầm đổi method gây thay đổi nghiệp vụ |
| Path/query và authority | Route đúng API; không đánh mất query quan trọng hoặc sai hostname public |
| `Authorization`, `Cookie` | Chuyển tiếp hoặc thay thế theo kiến trúc bảo mật; tuyệt đối không ghi token nhạy cảm vào log |
| `Accept`, `Content-Type` | Giữ yêu cầu định dạng/kiểu body để origin phân tích đúng |
| `Cache-Control`, `ETag`, `Vary` | Tôn trọng tính cacheable và biến thể dữ liệu, đặc biệt với dữ liệu cá nhân |
| `Location` | Khi backend trả redirect hoặc `201`, phải là URI client có thể hiểu/truy cập theo hợp đồng |
| Request/trace ID | Liên kết log gateway và origin để điều tra một request |
| `Connection` và các field hop-by-hop | Chỉ có hiệu lực ở kết nối/chặng tương ứng; phải được xử lý đúng khi proxy |
| Content framing | `Content-Length`/`Transfer-Encoding` và cách truyền body phải nhất quán sau khi proxy biến đổi |

### Chuyển tiếp thông tin client

Origin thường chỉ thấy **địa chỉ mạng của gateway/LB** làm peer trực tiếp. Hệ thống có thể thêm `Forwarded` hoặc các header thông dụng `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`, song client Internet cũng có thể **tự giả mạo chúng**.

Cần thiết lập **trusted proxy boundary**: gateway ở biên xóa/chuẩn hóa các giá trị không đáng tin theo chính sách, rồi origin chỉ dựa vào thông tin đến từ proxy được tin cậy. Nếu LB L4 cần chuyển địa chỉ peer gốc, một số triển khai dùng **PROXY protocol**; đây là metadata ở tầng kết nối, **không phải HTTP header**, và cả hai đầu kết nối phải hỗ trợ/cấu hình đồng bộ.

### Mỗi chặng có thể dùng phiên bản HTTP khác nhau

```text
Client             Edge L7 LB          API Gateway         Origin
   | HTTP/3 (QUIC)    |                    |                 |
   |----------------->| HTTP/2 over TLS    |                 |
   |                  |------------------->| HTTP/1.1        |
   |                  |                    |---------------->|
   |                  |                    |<----------------|
   |                  |<-------------------|                 |
   |<-----------------|                    |                 |
```

HTTP/1.1, HTTP/2 và HTTP/3 có cùng ngữ nghĩa chính về method, status và header field, nhưng khác cách framing, kết nối và multiplexing. Edge có thể dùng HTTP/3 với browser, HTTP/2 với gateway, trong khi gateway dùng HTTP/1.1 với origin.

TLS cũng có thể **kết thúc tại edge hoặc gateway**, rồi được thiết lập lại ở chặng kế tiếp. HTTPS phía client **không tự chứng minh** mọi chặng upstream đều mã hóa. LB L4 dùng TLS passthrough lại có thể không giải mã nội dung HTTPS.

## 10. Cache, redirect và response có thể được tạo ở gateway

### Cache

Một gateway hoặc CDN có cache có thể trả response `200 OK` cho `GET` **ngay tại edge** mà không gọi origin. Nếu bản sao đã cũ, cache có thể revalidate với `If-None-Match`; origin trả `304 Not Modified` không có body, còn cache ghép metadata với body đã lưu để trả biểu diễn phù hợp cho client.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / Cache
    participant O as Product Origin
    C->>G: GET /v1/products/42
    alt Cache HIT còn fresh
        G-->>C: 200 OK + body đã lưu
    else Cache cần xác thực lại
        G->>O: GET + If-None-Match
        O-->>G: 304 Not Modified
        G-->>C: 200 OK + body đã lưu
    else Cache MISS
        G->>O: GET /v1/products/42
        O-->>G: 200 OK + ETag + Cache-Control + body
        G-->>C: 200 OK + body
    end
```

`Cache-Control: public, max-age=60` chỉ phù hợp khi dữ liệu thực sự công khai và các điều kiện cache thỏa mãn. API chứa dữ liệu theo người dùng cần chính sách `private`/`no-store` hoặc biện pháp khác phù hợp để tránh lộ dữ liệu qua shared cache. `Vary` cần được tôn trọng khi biểu diễn phụ thuộc vào header request như `Accept-Language`.

### Redirect

Gateway có thể trả:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.test/v2/orders/123

```

Đây là **HTTP response** để client cân nhắc tạo request mới. Không nên nhầm với gateway **forward** request tới một upstream khác, vốn thường không yêu cầu client đổi URL.

### Response chưa chắc đến từ origin

Gateway có thể tạo `401`, `403`, `404`, `413`, `429`; LB có thể tạo `503`; upstream có thể tạo `200`, `201`, `304` hoặc `500`. Status đơn lẻ **không chứng minh** tầng tạo ra response. Muốn phân biệt, cần trace/log và dữ liệu chặng upstream thay vì đoán từ status.

## 11. Đọc lỗi: gateway, load balancer hay origin?

Một số tình huống thường gặp:

| Biểu hiện ở client | Nguồn có thể xảy ra | Cách kiểm tra |
| --- | --- | --- |
| `401 Unauthorized` | Gateway hoặc origin yêu cầu credential hợp lệ | Kiểm tra `WWW-Authenticate`, chính sách xác thực, request ID |
| `403 Forbidden` | Gateway chặn hoặc origin từ chối quyền | Kiểm tra policy và phân quyền theo tài nguyên |
| `404 Not Found` | Gateway không có route hoặc origin không có tài nguyên | So đối chiếu route và log origin |
| `429 Too Many Requests` | Gateway/rate limiter hoặc origin đặt hạn mức | Kiểm tra khóa giới hạn, quota, `Retry-After` nếu có |
| `502 Bad Gateway` | Gateway/proxy không nhận được upstream response hợp lệ | Kiểm tra DNS nội bộ, TCP/TLS, giao thức và log upstream |
| `503 Service Unavailable` | Không có instance healthy, backend quá tải/bảo trì hoặc upstream từ chối phục vụ | Kiểm tra health/readiness, connection pool, tải và deploy |
| `504 Gateway Timeout` | Gateway/proxy chờ upstream quá lâu | So sánh thời gian chờ theo chặng, trace, truy vấn phụ thuộc |
| `500 Internal Server Error` | Lỗi xử lý ở một thành phần sinh response, thường ứng dụng | Kiểm tra exception/log của thành phần thực sự tạo response |
| Lỗi DNS/TCP/TLS trước khi có HTTP | Client, mạng, điểm kết nối hoặc TLS handshake | Không suy ra có HTTP status; kiểm tra lỗi transport riêng |

Cụ thể, `504` là **HTTP response do một gateway/proxy sinh ra** trong một tình huống timeout upstream. Ngược lại, nếu client mất mạng trước khi nhận response, nó có thể chỉ thấy exception hoặc timeout và **không có status code HTTP**.

### Timeout nhiều tầng

```text
Client timeout: 8s
    -> Gateway upstream timeout: 5s
        -> Order Service timeout tới Inventory: 4s
            -> Inventory xử lý lâu
```

Khi một phụ thuộc chậm, gateway có thể trả `504` trước khi origin hoàn thành; hoặc origin có thể tự trả một `503`/`500` theo cách xử lý lỗi của nó. Những ví dụ thời gian chỉ là mô hình giả định. Thời gian chờ ở chặng dưới phải được thiết kế tương thích với ngân sách thời gian của chặng trên để hạn chế công việc vô ích và lỗi dây chuyền.

### Retry theo method và tác dụng phụ

- Thử lại `GET` khi lỗi kết nối tạm thời có thể hợp lý nếu tuân thủ giới hạn số lần, backoff/jitter và tổng timeout.
- Không được tự động thử lại mọi `POST` chỉ vì gặp `502` hoặc mất kết nối: request có thể **đã tạo đơn hàng/thanh toán** trước khi response bị mất.
- Với thao tác cần retry an toàn, thiết kế **idempotency key** hoặc cơ chế kiểm tra kết quả nghiệp vụ, truyền key nhất quán qua gateway tới origin.
- Retry ở **nhiều tầng** (client + gateway + service) có thể nhân số lượng request và làm hệ thống quá tải; cần xác định rõ tầng chịu trách nhiệm retry.

LB loại một replica không khỏe rồi chuyển request mới sang replica khác giúp tăng khả dụng; đó **không đảm bảo** việc phát lại request có tác dụng phụ là an toàn.

## 12. Quan sát theo request ID: ai đã nhận, ai đã xử lý?

Để lần theo lỗi thực tế, dùng ID nhất quán do tầng biên được tin cậy tạo hoặc kiểm tra, ví dụ:

```http
GET /v1/orders/123 HTTP/1.1
Host: api.example.test
Accept: application/json
X-Request-ID: req-2026-001

```

Gateway có thể tạo **span** trong distributed tracing và chuyển tiếp `traceparent` theo cơ chế của hệ thống. Origin ghi log cùng trace ID để tìm được một request qua gateway, service replica và các phụ thuộc. Tuy nhiên, **ID do client gửi cần được xác thực/chuẩn hóa phù hợp** và không được dùng như bằng chứng danh tính.

Một bảng log minh họa:

| Chặng | request ID | Route/instance | Kết quả | Thời gian |
| --- | --- | --- | --- | --- |
| Edge LB | `req-2026-001` | `gateway-B` | Chuyển tiếp | 12 ms |
| Gateway B | `req-2026-001` | `order-service` | Auth pass, route match | 8 ms |
| Internal LB | `req-2026-001` | `order-2` | Chọn replica | 2 ms |
| Order Service 2 | `req-2026-001` | `GET /v1/orders/123` | `200 OK` | 43 ms |

Các số liệu chỉ là **minh họa**, không phải cộng thức chuẩn: thời gian ở các chặng có thể chồng lắp và phụ thuộc định nghĩa metric. Đọc latency và route cần xác định nơi đo, cách lấy mẫu và đồng hồ.

Khi nhận `502`/`504`, một chuỗi kiểm tra có ích:

1. **Client và điểm vào:** URL/hostname, TLS handshake, HTTP version, lỗi kết nối hay response HTTP, request ID.
2. **LB trước gateway:** có gateway healthy không, đã chọn instance nào, có kết nối/tunnel lỗi không.
3. **Gateway:** route match, auth/rate limit, cache HIT/MISS, upstream được gọi, status do gateway tạo hay chuyển tiếp.
4. **LB nội bộ:** danh sách replica healthy, lý do chọn hoặc bỏ instance, lỗi connect/read timeout.
5. **Origin:** handler nào xử lý, status/body nào được tạo, đã ghi dữ liệu hay chưa, thời gian phụ thuộc.
6. **Response path:** có redirect, cache, rewrite, compression hoặc mất kết nối trên chặng về không.

## 13. Cấu hình minh họa: phân phối Order Service bằng Nginx

Ví dụ dùng Nginx làm **L7 reverse proxy và load balancer** cho ba replica Order Service. Giả sử Nginx chạy trong mạng nội bộ, các hostname `order-1`, `order-2`, `order-3` đã phân giải được và client/gateway gọi tới port `8080`. Đây là một cấu hình **minh họa chức năng cân bằng tải**, không phải cấu hình production hoàn chỉnh:

```nginx
upstream order_backends {
    least_conn;
    server order-1:8080 max_fails=3 fail_timeout=10s;
    server order-2:8080 max_fails=3 fail_timeout=10s;
    server order-3:8080 max_fails=3 fail_timeout=10s;
}

server {
    listen 8080;
    server_name orders.internal.example.test;

    location /v1/orders/ {
        proxy_pass http://order_backends;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_connect_timeout 2s;
        proxy_read_timeout 10s;
    }
}
```

Đọc cấu hình:

1. `upstream order_backends` khai báo **pool ba instance**; `least_conn` ưu tiên đích có ít kết nối đang hoạt động theo thuật toán của Nginx.
2. `max_fails` và `fail_timeout` là các tham số đánh giá thất bại **thụ động** khi chọn upstream trong điều kiện tương ứng; chúng không biến ví dụ thành hệ thống active health check đầy đủ.
3. `location /v1/orders/` chỉ khớp đường dẫn có tiền tố `/v1/orders/`. Route cho chính `/v1/orders` (không có dấu `/` cuối) cần được cấu hình riêng nếu API dùng URL đó.
4. `proxy_pass http://order_backends` không khai báo URI phía sau upstream nên giữ đường dẫn request phù hợp với cơ chế Nginx (không tự bỏ tiền tố `/v1/orders/`).
5. `$request_id` tạo/đọc ID phía Nginx phục vụ correlation; backend có thể dùng ID này để ghi log nếu hợp đồng tracing thống nhất.
6. `$remote_addr` là **IP peer trực tiếp Nginx nhìn thấy**. Nếu gateway nằm trước, nó có thể là IP gateway, không phải IP người dùng cuối. Xử lý IP thật cần cấu hình trusted proxy phù hợp.
7. `$scheme` là scheme của **chặng gửi tới Nginx**. Vì ví dụ dùng HTTP nội bộ tại port `8080`, nó có thể là `http` dù user truy cập HTTPS tới edge trước đó. Muốn truyền **public scheme** phải thiết kế chuỗi proxy/header đúng và tin cậy.

Không dùng `X-Forwarded-For` từ Internet một cách mặc định để xác định IP người dùng. Nếu đặt Nginx sau một API gateway, còn cần bảo đảm proxy chỉ được gateway gọi, route bảo vệ đúng, upstream transport và timeout phù hợp. Cũng cần cấu hình logging, TLS/mTLS nếu kiến trúc yêu cầu, size limits, readiness và cơ chế dừng instance có kiểm soát.

### Gateway route là bước khác với upstream balancing

Ví dụ sau chỉ là **pseudoconfiguration** (không phải cú pháp sẵn chạy của sản phẩm cụ thể) để thấy gateway quyết định dịch vụ logic trước khi pool chọn replica:

```yaml
# Pseudoconfiguration: minh họa ý tưởng, không phải file để deploy
routes:
  - match:
      host: api.example.test
      pathPrefix: /v1/orders
      methods: [GET, POST]
    policies:
      authentication: required
      rateLimit: enabled
    upstreamService: order-service

services:
  order-service:
    endpoints:
      - order-1:8080
      - order-2:8080
      - order-3:8080
    loadBalancing: least-connections
```

Trong thực tế, nên dùng cấu hình chính thức của gateway/LB đang triển khai; cách viết route, policy, discovery, health check và thuật toán phụ thuộc từng sản phẩm.

## 14. Thực hành quan sát gateway và cân bằng tải

Các tên miền `*.example.test` chỉ dùng minh họa và không cam kết có server hoạt động. Thay chúng bằng endpoint môi trường của bạn.

### 14.1. Đọc status, header và chuyển hướng

```bash
# Hiện status, header và body của API
curl --include \
  --header 'Accept: application/json' \
  https://api.example.test/v1/products/42

# Quan sát các thông tin client nhìn thấy về kết nối và giao thức
curl --verbose https://api.example.test/v1/products/42

# Chủ động theo redirect (mặc định curl không tự theo Location)
curl --include --location https://api.example.test/old-path
```

Dùng `--verbose` cẩn thận vì có thể in thông tin xác thực hoặc cookie. Output thường chỉ cho thấy **chặng client giao tiếp** và phản hồi công khai, không tự chứng minh backend replica nào đã xử lý.

### 14.2. Gửi nhiều request và kiểm tra response

```bash
# Quan sát nhiều lượt; chỉ suy ra instance khi hệ thống có cơ chế hiển thị phù hợp
curl --include https://api.example.test/v1/orders/123
curl --include https://api.example.test/v1/orders/123
curl --include https://api.example.test/v1/orders/123
```

Không có bảo đảm rằng ba request trên sẽ đến ba replica khác nhau: LB có thể dùng keepalive, sticky session, hashing, caching, trọng số hoặc thuật toán dựa trên kết nối. Thực nghiệm cân bằng tải cần kiểm tra **access log/metrics** tại LB hoặc **service trace**; không suy đoán chỉ từ việc response JSON giống nhau.

### 14.3. Quan sát request có body và kết quả nghiệp vụ

```bash
# Lệnh minh họa; chỉ thực hiện trên môi trường test được phép ghi dữ liệu
curl --include \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/json' \
  --data '{"productId":42,"quantity":1}' \
  https://api.example.test/v1/orders
```

Nếu response là `201 Created`, client có thể kiểm tra `Location` để biết tài nguyên vừa tạo. Nếu request timeout sau khi gửi đi, **không tự động gửi lại POST** trước khi kiểm tra hợp đồng idempotency hoặc trạng thái đơn hàng.

### 14.4. Cách đọc một số header hữu ích

| Header | Diễn giải đúng |
| --- | --- |
| `Location` | URI mục tiêu redirect hoặc tài nguyên được tạo, tùy status |
| `Retry-After` | Thông tin thời gian chờ trước khi gửi lại, nếu được cung cấp |
| `Via` | Có thể cho biết một số intermediary HTTP đã xử lý thông điệp; không phải bản đồ tin cậy đầy đủ |
| `Age` | Gợi ý response được phục vụ qua cache theo quy tắc HTTP caching |
| `X-Request-ID` / `traceparent` | Hỗ trợ đối chiếu log/trace khi các thành phần thực sự truyền thông tin nhất quán |
| `Server` / các header riêng của CDN | Chỉ là thông tin công khai do thành phần phát response đặt; không đủ chứng minh tầng nào xử lý nghiệp vụ |
| `Cache-Control` / `Vary` | Quan trọng để đánh giá có thể cache hay phải tách các biến thể |

## 15. Những nhầm lẫn cần tránh

- **“API gateway và load balancer luôn là hai hộp vật lý riêng.”** Không. Một proxy L7 có thể đảm nhiệm cả routing API và balancing; nhiều hệ thống lại chia chúng thành nhiều lớp.
- **“LB luôn nằm trước gateway.”** Không có thứ tự cố định; LB có thể cân bằng **gateway instances** hoặc **application replicas** phía sau gateway.
- **“Load balancing nghĩa là mỗi request đi đến một backend khác.”** Không. L4 thường phân phối kết nối/flow; keepalive, HTTP/2 multiplexing hoặc affinity có thể giữ nhiều request ở cùng một đích.
- **“Gateway xử lý auth thì backend không cần kiểm tra quyền.”** Không. Origin vẫn cần bảo vệ tài nguyên/tenant và chỉ tin identity qua ranh giới tin cậy đã thiết kế.
- **“Có `429` tức backend đang quá tải.”** Không nhất thiết. Đây có thể chỉ là quota/rate limit ở gateway dù backend còn rảnh.
- **“Có `200` tức origin vừa chạy.”** Không. Cache gateway/CDN có thể trả response mà không liên hệ origin.
- **“Nhìn `502` biết ngay code backend lỗi.”** Không. Lỗi upstream TCP/TLS, proxy framing hoặc phản hồi không hợp lệ cũng có thể gây `502`.
- **“HTTP/3 ở client nghĩa là toàn hệ thống dùng HTTP/3.”** Không. Các chặng gateway/LB/origin có thể dùng giao thức khác nhau.
- **“Retry mọi request qua LB là an toàn.”** Không. `POST` có thể đã ghi dữ liệu khi response bị mất.
- **“X-Forwarded-For luôn là IP thật.”** Không. Phải kiểm tra chuỗi trusted proxy và tránh dữ liệu giả mạo.

## 16. Tình huống tự kiểm tra

**Tình huống 1.** Một API gateway có ba instance. LB đặt ở trước gateway và có ba Order Service replica ở phía sau. Cần cân bằng **những nhóm đích nào**, và gateway còn vai trò gì?

**Tình huống 2.** Client dùng HTTP/2 và giữ một kết nối lâu dài tới LB L4. Nhiều request liên tiếp đều tới cùng gateway instance. Có chắc thuật toán cân bằng tải bị lỗi không?

**Tình huống 3.** Gateway trả `429 Too Many Requests`. Backend Order Service không có log request này. Đây có nhất thiết là lỗi log không? Kiểm tra gì?

**Tình huống 4.** Gateway có route `/v1/payments` đến Payment Service, LB nội bộ chọn replica `payment-2`. Client mất kết nối sau khi gửi `POST` mà chưa nhận response. Có nên retry ngay qua `payment-3` không?

**Tình huống 5.** Một gateway nhận HTTPS từ client và gọi HTTP tới origin; trình duyệt nhìn thấy biểu tượng HTTPS. Như vậy toàn bộ đường truyền đã được mã hóa chưa?

**Tình huống 6.** Client nhận `504 Gateway Timeout` trong khi origin log cho thấy nó đã ghi đơn hàng. Giải thích vì sao hai quan sát này có thể đồng thời đúng.

### Gợi ý đáp án

1. LB đầu vào cân bằng **gateway instance**; gateway chọn **dịch vụ logic** theo route và áp chính sách; gateway hoặc LB nội bộ có thể cân bằng **Order Service replica**.
2. Không. L4 có thể giữ một TCP connection về cùng đích, trong khi HTTP/2 mang nhiều stream/request qua kết nối đó.
3. Không nhất thiết. Gateway có thể dừng request ở chính sách rate limit và tự tạo `429`. Kiểm tra cấu hình quota, khóa nhận diện, log gateway và header `Retry-After` nếu có.
4. Không retry tùy tiện. Request có thể đã tạo giao dịch; cần idempotency key/cơ chế đối soát và chính sách retry được API định nghĩa.
5. Chưa chắc. HTTPS bảo vệ chặng đến điểm kết thúc TLS; nếu gateway dùng HTTP tới origin, cần đánh giá riêng chặng nội bộ và thiết kế bảo mật phù hợp.
6. Gateway có thể hết thời gian chờ upstream và tạo `504` **sau khi origin đã thực hiện tác dụng phụ**, nhưng trước khi gateway nhận được HTTP response tương ứng.

---

**Ghi nhớ:** **API gateway** quyết định một HTTP request được phép đi tiếp hay không và định tuyến đến **dịch vụ logic** nào; **load balancer** quyết định đích phục vụ trong một **tập instance** khỏe mạnh, có thể ở trước hoặc sau gateway. Một hệ thống có thể gộp hai chức năng hoặc triển khai nhiều tầng. Muốn hiểu đúng toàn bộ hành trình request–response, hãy lần theo **URL → điểm vào → chính sách gateway → route → replica → origin → status/header/body → đường về**, đồng thời xác định từng chặng HTTP/TLS, cache, redirect và các điểm có thể sinh lỗi.
