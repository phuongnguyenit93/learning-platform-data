# Kiểm tra health check khác với yêu cầu ứng dụng thực tế

Một dashboard cân bằng tải báo **100% backend healthy** nhưng người dùng vẫn nhận `502 Bad Gateway`, `503 Service Unavailable`, `504 Gateway Timeout`, lỗi TLS hoặc gRPC `UNAVAILABLE`. Đây không phải mâu thuẫn: **health check chỉ đo một hợp đồng kiểm tra cụ thể**, từ một nguồn cụ thể, vào những thời điểm cụ thể. Nó không chứng minh mọi yêu cầu nghiệp vụ đi qua cùng đường mạng, hostname, protocol, route, quyền truy cập, tải hoặc dependency đều thành công.

Ví dụ, load balancer dùng `GET /healthz` qua HTTP tới `10.20.0.15:8080` và nhận `200 OK`. Người dùng lại gửi `POST /api/orders` qua HTTPS với `Host: shop.example.com`, JWT, JSON body, HTTP/2, và request cần truy cập cơ sở dữ liệu. Probe chỉ chứng minh cổng HTTP và một handler trả 200 từ vị trí của load balancer; nó **chưa kiểm chứng** TLS client-facing, route `/api/orders`, xác thực, kết nối database hay khả năng xử lý dưới tải.

Bài thuộc chương **Proxy và cân bằng tải** của mô-đun **NETWORK_TROUBLESHOOTING**. Phương pháp là xác định triệu chứng và phạm vi, dựng lại đường đi DNS → IP/routing → TCP → TLS → HTTP/gRPC, so health check với request thật ở **từng chặng**, đọc log và packet capture để khoanh vùng nguyên nhân trước khi thay cấu hình.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **health check chủ động/bị động**, L4 TCP và L7 HTTP/gRPC, liveness, readiness và startup; biết kết quả `healthy` **thực sự xác nhận điều gì**.
2. Lập bảng so sánh health check và yêu cầu ứng dụng theo nguồn IP, đích, hostname/SNI, protocol, method, path, headers, authentication, body, status mong đợi và thời gian/tải.
3. Tách hai chặng **client → proxy/load balancer** và **proxy → backend**; tìm đúng thành phần tạo `502/503/504` hoặc gRPC error bằng request ID và upstream logs.
4. Dùng `curl`, `openssl s_client`, công cụ quan sát DNS/TCP và gRPC health probe (khi có) để tạo phép thử có kiểm soát, tránh làm thay đổi dữ liệu production.
5. Phân tích các tình huống false healthy, false unhealthy, chênh lệch theo node/zone, khác biệt HTTP/1.1–HTTP/2, sticky sessions và dependency overload.
6. Đọc threshold, interval, timeout, trạng thái chuyển tiếp, connection draining và cơ chế phục hồi; không nhầm health state hiển thị với sự thật của mọi request hiện tại.
7. Viết báo cáo có bằng chứng, chỉ ra lớp thất bại đầu tiên, rủi ro khi sửa và phép xác minh sau thay đổi.

Trong ví dụ, các hostname `shop.example.com`, `api.example.com` và địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` dùng cho **tài liệu**, không phải endpoint để kiểm thử Internet thực. IP private như `10.20.0.15` chỉ minh họa mạng nội bộ. Thay bằng địa chỉ và tên hệ thống được phép kiểm tra.

## 2. Trước hết xác định health check đang kiểm tra lớp nào

### 2.1. Các loại probe không tương đương

| Loại | Phép thử minh họa | Điều nó chứng minh khi pass | Điều chưa chứng minh |
| --- | --- | --- | --- |
| **L3/ICMP** nếu có | ICMP echo tới host | Có phản hồi ICMP qua tuyến probe. | TCP port, HTTP, TLS, app hoặc DB. |
| **L4/TCP** | TCP connect tới `10.20.0.15:8080` | Có thể hoàn tất TCP handshake từ probe source trong cửa sổ đo. | HTTP response đúng, auth, TLS certificate, gRPC. |
| **TLS handshake** | TLS connect tới `app.example.com:443` | TLS handshake có thể hoàn tất theo client/policy thử. | Certificate hostname verify hoặc ALPN đúng nếu không kiểm tra chúng; HTTP nghiệp vụ. |
| **HTTP L7** | `GET /healthz`, kỳ vọng status `200` | Handler probe đáp ứng điều kiện HTTP đã cấu hình. | Các route khác, body, JWT, database, tải cao. |
| **gRPC health** | Gọi `grpc.health.v1.Health/Check` | Health service trả status phù hợp cho tên service được hỏi. | Mọi gRPC method, dependency hoặc quyền user thành công. |
| **Synthetic transaction** | Thực hiện một luồng đọc dữ liệu kiểm thử có kiểm soát | Một workflow gần nghiệp vụ hoạt động từ nguồn synthetic. | Mọi biến thể payload, user, region, thời điểm tải. |

Cần phân biệt **kết quả TCP connect** với **nghe được HTTP 200**, và HTTP 200 với **thành công nghiệp vụ**. Có thể một backend accept TCP nhưng application thread pool kẹt; health endpoint được xử lý trong một executor riêng nên vẫn trả 200.

### 2.2. Chủ động (active) và bị động (passive)

- **Active health check:** proxy/load balancer gửi probe định kỳ và cập nhật trạng thái backend theo điều kiện như status, timeout, số lần thành công/thất bại.
- **Passive health / outlier detection:** proxy quan sát lỗi từ **traffic thực**, ví dụ TCP connect failures, reset hoặc tỷ lệ HTTP/gRPC upstream failures, rồi có thể eject hoặc giảm chọn target theo policy.
- **Health state tổng hợp:** một sản phẩm có thể kết hợp hai loại hoặc dùng mô hình riêng. Không giả định mọi load balancer hỗ trợ passive outlier hay dùng cùng HTTP status codes.

Passive health có lợi thế nhìn thấy lỗi request thật, nhưng cũng có hạn chế: ít traffic làm ít mẫu, lỗi có thể do client/payload, và eject nhầm nhiều node gây thiếu năng lực. Active health có tần suất đều nhưng thường quá đơn giản. Phải đọc cấu hình/metrics **đúng thiết bị đang sử dụng**.

### 2.3. Liveness, readiness và startup

Trong kiến trúc ứng dụng/container, các khái niệm này có mục đích khác nhau:

- **Liveness:** tiến trình có cần được khởi động lại vì không còn vận hành như kỳ vọng không? Liveness fail có thể dẫn tới restart theo orchestrator.
- **Readiness:** instance đã sẵn sàng nhận traffic qua đường phục vụ chưa? Readiness fail thường khiến nó không còn là endpoint được chọn sau quá trình cập nhật cấu hình/endpoint tương ứng.
- **Startup:** instance có hoàn tất giai đoạn khởi động dài trước khi áp các probe khác không, tùy nền tảng.

Trong Kubernetes, liveness/readiness/startup probes có cơ chế riêng; readiness **không tự đảm bảo** toàn bộ database hoặc từng user request thành công, và thay đổi EndpointSlice/routing thường không tức thời theo thời gian tuyệt đối. Đừng coi một `/live` trả 200 là đủ làm `/ready` cho dịch vụ cần bootstrap, đăng ký handler hoặc nạp cấu hình.

**Tránh tạo lỗi dây chuyền:** liveness phụ thuộc database bên ngoài có thể khiến cả cụm restart khi DB chập chờn; readiness phụ thuộc quá nhiều shared services có thể khiến toàn bộ backend cùng bị rút khỏi pool. Phải chọn dependency cho từng probe theo thiết kế và rủi ro, không đơn giản “health càng kiểm tra nhiều càng tốt”.

## 3. Một ứng dụng có nhiều đường kết nối

### 3.1. Frontend và upstream là hai chặng độc lập

~~~mermaid
flowchart LR
    U["User / client"] -->|"DNS, TCP/TLS, HTTP/2"| L["LB / reverse proxy"]
    H["Health checker"] -->|"GET /healthz HTTP/1.1"| B1["Backend A"]
    H -->|"GET /healthz HTTP/1.1"| B2["Backend B"]
    L -->|"HTTP/1.1 hoặc h2/gRPC upstream"| B1
    L -->|"HTTP/1.1 hoặc h2/gRPC upstream"| B2
    B1 --> D["Database / cache / queue"]
    B2 --> D
~~~

Đây là sơ đồ **khái niệm**. Health checker có thể nằm ngay trong LB, trong sidecar hoặc một control plane khác; nó có thể dùng mạng quản trị riêng. Một số LB làm TLS passthrough, số khác terminate TLS và tạo kết nối upstream mới, số khác dùng QUIC/HTTP/3 ở frontend. Cần ghi cấu trúc **thực tế của từng request**.

### 3.2. Hai kết quả healthy và request fail có thể cùng đúng

Ví dụ:

~~~text
Probe:
  10.20.0.10 -> 10.20.0.15:8080
  HTTP/1.1 GET /healthz
  Host: 10.20.0.15
  Không có authorization, không có body
  200 OK trong 4 ms

Yêu cầu thật:
  Client -> shop.example.com:443 -> LB
  TLS SNI: shop.example.com, ALPN: h2
  POST /api/orders (JWT, JSON, content-type application/json)
  LB -> 10.20.0.15:8080 hoặc 10.20.0.16:8080
  Handler cần DB và hàng đợi
  503/504 hoặc timeout ở một chặng
~~~

Probe có thể đánh giá **đúng** theo hợp đồng probe và request vẫn thất bại. Việc điều tra là tìm **sự khác nhau nào có quan hệ nhân quả với lỗi**, chứ không sửa probe để nó “đỏ” cho phù hợp cảm giác.

## 4. Lập ma trận đối chiếu health check với yêu cầu thực

Đây là công cụ quan trọng nhất của bài.

| Thuộc tính | Health check | Yêu cầu thực tế | Rủi ro nếu khác |
| --- | --- | --- | --- |
| **Nguồn** | IP/subnet của LB hoặc node probe | Client qua Internet/VPN hoặc một proxy | ACL/routing cho probe nhưng chặn user; khác đường đi/đường về |
| **Đích** | IP target trực tiếp, port `8080` | VIP `443` và backend upstream cụ thể | TLS/frontend/port/protocol khác |
| **DNS** | IP tĩnh/target registry | Hostname có A/AAAA, split DNS | Client chọn IP/edge khác |
| **SNI** | Không có SNI hoặc tên health riêng | `shop.example.com` | TLS virtual host/certificate/routing khác |
| **ALPN/HTTP version** | HTTP/1.1 | HTTP/2 hoặc gRPC trên h2 | Lỗi frontend/upstream protocol, h2 streams |
| **Method** | GET | POST/PUT/PATCH | Handler khác, idempotency/side effect, WAF rules |
| **Path** | `/healthz` | `/api/orders` | Routing rule hoặc API handler lỗi |
| **Host/:authority** | Backend IP/hostname nội bộ | Hostname public của khách hàng | Virtual host/multi-tenant route khác |
| **Headers** | User-Agent probe, không có token | Authorization, Origin, Content-Type, cookies | Auth, CORS, WAF, routing, session affinity |
| **Request body** | Rỗng | JSON/protobuf hoặc upload lớn | Size limit, parser, storage, stream timeout |
| **Dependency** | Không cần DB | Đọc/ghi DB, queue, cache, object store | Probe 200 nhưng nghiệp vụ 5xx |
| **Thời gian** | Mỗi 10–30 giây, body nhỏ | Burst nhiều request/s, giờ cao điểm | Worker pool hết, slow query, saturation |
| **Status kỳ vọng** | Thường đúng một mã/range | HTTP status + JSON schema hoặc `grpc-status` | HTTP 200 vẫn sai nghiệp vụ |
| **Connection reuse** | Kết nối mới hoặc health pool riêng | Keep-alive, HTTP/2 multiplex, upstream pool | Stale socket, max connections, idle timeout |
| **Client identity** | Exempt auth/WAF có chủ ý | User/role/tenant cụ thể | Chỉ một nhóm khách hàng thất bại |
| **TLS trust/mTLS** | TLS disabled hoặc trust khác | Certificate hostname/mTLS policy | Probe healthy nhưng handshake client fail |

**Không nhất thiết làm probe giống hệt request thật.** Một probe đại diện cho readiness phải rẻ, nhanh, không gây tác dụng phụ và có ý nghĩa vận hành. Để phát hiện lỗi nghiệp vụ sâu, hãy bổ sung **synthetic transaction** hoặc metrics thực tế tách biệt; không biến probe được gọi hàng chục lần/phút thành một POST tạo đơn hàng trên production.

## 5. Đọc thiết kế health check như một hợp đồng

### 5.1. Những câu hỏi phải trả lời từ cấu hình

Trước khi chạy công cụ, ghi rõ:

1. **Target group/pool** nào? Những IP/port, node, zone, version và weight nào được đăng ký?
2. Probe là **TCP**, **TLS**, **HTTP/HTTPS** hay gRPC? Dùng IPv4/IPv6 và cổng nào?
3. Method/path/Host header/SNI nào? Có authorization, client cert hoặc ALPN gì không?
4. Status nào được xem là healthy? Có kiểm tra response body hay chỉ header/code?
5. Interval, timeout, success/failure thresholds, warm-up/startup/grace period là bao nhiêu?
6. Kết quả healthy lưu đến khi nào, ai cập nhật? Có passive health/ejection không?
7. Khi node unhealthy, **new connections** và **existing connections** xử lý thế nào?
8. Khi tất cả backend unhealthy, thiết bị trả 503, fail-open hay chính sách khác?
9. Có deregistration delay, connection draining và sticky sessions không?
10. Có nhiều health check khác nhau giữa CDN, API gateway, service mesh, LB và orchestrator không?

Không suy threshold/interval mặc định từ một tài liệu chung vì mỗi sản phẩm/phiên bản có cơ chế riêng. Cũng không kết luận một node healthy trên dashboard nghĩa là **mọi LB instance** ở mọi vùng đang có cùng trạng thái.

### 5.2. Threshold và cửa sổ quan sát

Giả sử cấu hình **giả định**:

~~~text
interval = 10 s
timeout = 2 s
unhealthy_threshold = 3 consecutive failures
healthy_threshold = 2 consecutive successes
~~~

Nếu instance bắt đầu hỏng ngay sau lần probe thành công, nó có thể tiếp tục được chọn trong một khoảng cho đến khi đủ ba lần fail; thêm thời gian timeout, scheduling, propagation và cập nhật state. **Không được nói luôn đúng 30 giây** mới đánh dấu unhealthy; thời điểm thực phụ thuộc lịch probe và cơ chế của LB.

Ngược lại, một backend vừa phục hồi có thể trả 200 cho request trực tiếp nhưng vẫn chưa vượt success threshold để quay lại pool. So state transition timestamps, probe logs và request errors theo cùng mốc UTC.

### 5.3. Health state khác traffic state

Một backend có thể:

- **Healthy + đang nhận traffic**: bình thường.
- **Healthy + không có traffic**: weight bằng 0, route không match, sticky sessions, zone policy hoặc không được chọn.
- **Unhealthy + vẫn có kết nối cũ**: connection draining/in-flight requests chưa hoàn tất.
- **Unhealthy + vẫn nhận request**: chính sách đặc biệt, stale state, tất cả target unhealthy và fail-open, hoặc đường bypass LB.
- **Not registered + có traffic**: traffic tới từ đường trực tiếp, cache/config cũ, một mesh/LB khác.
- **Đã phục hồi app nhưng LB vẫn unhealthy**: chờ threshold, probe route mismatch, health state propagation.

Không quy nguyên nhân chỉ từ nhãn dashboard; cần đối chiếu **target selection logs và đường traffic thực**.

## 6. Những khác biệt L4/TLS thường làm probe pass nhưng user fail

### 6.1. TCP health pass chưa đảm bảo HTTP service khỏe

TCP connect thành công chứng minh tại thời điểm probe có đường thiết lập TCP tới listener; nó không bảo đảm:

- Handler xử lý đúng HTTP route;
- Thread/worker pool còn năng lực phục vụ request;
- HTTP response được tạo trong SLA;
- Backend truy cập DB/cache/queue;
- TLS certificate hợp lệ hoặc HTTP/2 được hỗ trợ;
- Request body lớn được tiếp nhận và hoàn tất.

Một hệ thống có listener tách riêng với workers xử lý nghiệp vụ có thể tiếp tục accept connect trong khi xử lý request thật chậm hoặc lỗi.

### 6.2. TLS handshake có thể khác vì SNI và trust

Probe có thể dùng HTTP plain tới backend cổng 8080, còn client vào HTTPS cổng 443 tại edge. Nếu edge certificate sai hostname, **backend vẫn healthy**. Một backend TLS có nhiều virtual hosts cũng có thể:

- Trả certificate mặc định cho probe không có SNI;
- Trả certificate đúng cho SNI probe nhưng sai cho tenant hostname khác;
- Yêu cầu mTLS với upstream thật nhưng probe không dùng client cert;
- Chọn ALPN `http/1.1` trong khi upstream gRPC yêu cầu `h2`.

Chứng minh đúng bằng TLS handshake tới **đúng peer, port và SNI** của chặng lỗi. Không coi `openssl s_client` trực tiếp tới backend là thay thế phép thử browser→edge khi TLS termination ở edge.

### 6.3. IPv4/IPv6 và đường về

Một LB probe dùng IPv4 từ subnet nội bộ trong khi client chọn AAAA/IPv6 của VIP. IPv4 health pass không kiểm tra khả năng IPv6 routing/ACL/ND hoặc kết nối từ người dùng. Một chiều SYN tới backend có thể thành công từ LB nhưng SYN-ACK quay về client từ đường khác bị chặn khi test trực tiếp.

Cần ghi **source IP, destination IP và 5-tuple** ở mỗi chặng, gồm cả SNAT/PROXY protocol/X-Forwarded-For nếu có. Phân biệt địa chỉ được **log ở HTTP header** với IP thực của TCP peer; header `X-Forwarded-For` chỉ đáng tin khi được thiết lập qua chuỗi proxy đáng tin và được kiểm soát.

## 7. Những khác biệt L7 thường quan trọng hơn số healthy

### 7.1. Host và path routing

Ở reverse proxy dùng virtual hosts, `Host` của HTTP/1.1 hoặc `:authority` của HTTP/2 có thể quyết định route:

~~~text
Probe:       GET /healthz
Host:        10.20.0.15
Route:       default health handler -> 200

User:        POST /api/orders
Host:        shop.example.com
Route:       application v2 -> DB -> timeout / 503
~~~

Thay đổi path, method và Host cùng lúc khiến không xác định được biến gây lỗi. Một đối chứng tốt có thể kiểm tra cùng path qua hostname gốc và IP backend bằng `curl --resolve`, giữ SNI/Host; nhưng chỉ sử dụng phương thức **không gây tác dụng phụ** khi kiểm tra production, hoặc payload test được ủy quyền.

### 7.2. Phương thức và body

`GET /healthz` không đo:

- `POST /api/orders` có ghi dữ liệu được không;
- Backend xử lý JSON/protobuf, validate schema, upload file;
- Request body/chunked transfer/HTTP2 stream có bị proxy cắt do giới hạn size/timeout;
- Transaction phải truy cập DB, queue, payment provider;
- Idempotency key, auth scope hoặc session state theo user.

Muốn test tuyến có side effect, cần môi trường sandbox, test tenant, idempotency/cleanup, giới hạn tần suất và sự chấp thuận. Không tự phát lệnh POST tạo đơn hàng thật để chứng minh health.

### 7.3. Authorization và WAF

Health checker thường được phép truy cập một path public/allowlisted, còn người dùng đi qua JWT, API key, CSRF/CORS, WAF, rate limiting hoặc policy theo geo/IP. Khi health 200 nhưng user 401/403/429, đây **không nhất thiết là backend unhealthy**. Cần đọc thành phần phát status:

- 401: thiếu/không hợp lệ authentication, có thể do proxy hoặc ứng dụng.
- 403: bị từ chối authorization/WAF/policy.
- 429: rate limiting hoặc quota.
- 404: path/virtual host route không tồn tại hoặc chưa được deploy.
- 500: lỗi nội bộ ở một thành phần xử lý.
- 502: gateway không nhận được response upstream hợp lệ theo ngữ cảnh.
- 503: không có khả năng phục vụ hoặc một service/gateway chủ động báo unavailable.
- 504: gateway chờ upstream quá thời gian áp dụng.

Các mã chỉ **gợi ý lớp lỗi**, không là ánh xạ root cause tuyệt đối. Đối chiếu response headers, server/gateway logs và request ID để xác định ai phát mã.

### 7.4. HTTP/2, gRPC và WebSocket

Health L7 có thể dùng HTTP/1.1 GET trong khi request thật sử dụng:

- HTTP/2 trên TLS với ALPN `h2`;
- gRPC chuẩn trên HTTP/2, cần đúng protocol upstream và trailers `grpc-status`;
- WebSocket handshake `Upgrade` hoặc streaming lâu dài;
- HTTP/3 trên QUIC/UDP frontend, sau đó proxy tới backend bằng HTTP/2 hoặc HTTP/1.1.

Nếu gRPC client→gateway chọn h2 nhưng gateway→backend chỉ nói h1, health HTTP GET 200 **không chứng minh hợp đồng gRPC upstream được đáp ứng**. Để xác minh phải kiểm tra gRPC health/method theo đúng chặng, không chỉ một GET health endpoint.

## 8. Tải, dependency và thời điểm: false healthy không phải luôn cấu hình probe sai

### 8.1. Health endpoint có thể tách khỏi dependency

Một `/healthz` chỉ trả chuỗi `ok` từ bộ nhớ có thể vẫn chạy khi DB không reachable, cache cluster lỗi hoặc message queue ngừng phục vụ. Đó có thể là thiết kế **liveness hợp lệ**, nhưng không đủ làm readiness cho một workload phụ thuộc DB theo cách phục vụ request.

Không có một lựa chọn duy nhất cho mọi hệ thống:

- Liveness nên tránh phụ thuộc mong manh gây restart dây chuyền.
- Readiness có thể kiểm tra **khả năng phục vụ cơ bản** và điều kiện nội bộ cần thiết, nhưng cần cân nhắc shared dependency outage có khiến mọi node bị rút không.
- Synthetic probes ngoài pool giúp theo dõi luồng nghiệp vụ mà không dùng nó làm trigger eject từng node.
- Metrics/errors từ traffic thật giúp phản ánh failure mode mà probe đơn giản bỏ sót.

### 8.2. Health probe nhẹ, request thật chịu tải lớn

Một probe mỗi 10 giây có thể trả 200 ngay cả khi backend:

- Chỉ còn một worker rảnh nhưng nhiều request đang queue;
- Có slow DB queries chỉ trên một API route;
- Cạn FD/connection pool trên outbound calls;
- Chịu GC pause/CPU throttle dưới tải;
- Bị rate limit theo tenant hoặc cache miss storm.

Để chứng minh lỗi phụ thuộc tải, so **p50/p95/p99 latency, error rate, active requests, queue depth, CPU, memory, FD, connection pool, DB latency** theo cùng cửa sổ. Đừng chỉ lấy average latency của /healthz làm đại diện cho p99 của POST /api/orders.

### 8.3. Mismatch về nguồn dữ liệu và vùng

Một node vùng A có kết nối DB region A khỏe, node vùng B lỗi DB hoặc secret rotation, trong khi cả hai trả /healthz 200. Hoặc probe từ mạng quản trị qua một tuyến riêng, user traffic đi qua WAF/CDN với policy khác.

Phải phân nhóm **region/AZ, zone, backend ID, phiên bản deploy, nguồn client và endpoint**. Một tỷ lệ lỗi tổng 5% có thể che việc backend B lỗi 100% nhưng chỉ nhận 5% traffic.

## 9. Các tín hiệu vận hành của load balancer cần đọc cùng nhau

| Chỉ số | Nó giúp trả lời | Bẫy |
| --- | --- | --- |
| Target healthy/unhealthy count | Pool hiện nhìn nhận node nào khả dụng? | Không cho biết mỗi request đi tới node nào. |
| Health check success/failure + reason | Probe hỏng ở TCP, TLS, status hay timeout? | Có thể không được log chi tiết nếu không bật đúng mức. |
| Target selection/upstream IP | LB đã chọn backend nào cho request ID? | Một request có thể retry qua nhiều upstream. |
| Frontend response status | Client nhận gì từ edge? | Không phải status thực của backend nếu proxy tạo lỗi. |
| Upstream status/connect/header/response time | Lỗi nằm ở chặng proxy→backend nào? | Semantics metric khác nhau giữa LB/ngữ cảnh. |
| Retry count / passive ejection | LB có retry hoặc tránh node không khỏe? | Retry có thể che lỗi, tăng tải và thay mẫu thống kê. |
| Request/connection rate | Traffic thật so với tải probe? | Request/s không đồng nghĩa new connections/s. |
| Queue depth / saturation | Có bị nghẽn ở worker/pool không? | Cần phân biệt frontend queue và backend queue. |
| TLS errors, SNI, ALPN | TLS nào fail trước HTTP? | Frontend và upstream TLS là hai lần khác nhau. |
| HTTP/gRPC status và app request ID | Nghiệp vụ có thực sự hoàn tất? | HTTP 200 không đảm bảo gRPC `grpc-status: 0` hoặc JSON đúng. |

Nên ghi **trạng thái probe ở đúng thời điểm request lỗi**, không chỉ chụp dashboard sau sự cố. Cần tính đến delay của UI/metrics pipeline và bộ đếm đã được aggregate.

## 10. Công cụ nền: DNS và TCP trước khi kiểm tra HTTP health

### 10.1. Kiểm tra tên và IP thực được chọn

~~~bash
# Trên hệ có dig: đọc A/AAAA và CNAME, gồm RCODE/TTL.
dig app.example.com A
dig app.example.com AAAA
dig app.example.com CNAME

# Thử đường kết nối ứng dụng qua cùng URL; remote_ip có thể là VIP/proxy.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://shop.example.com/healthz
~~~

Các mốc của cURL chủ yếu là **mốc tích lũy** từ lúc bắt đầu transfer; không cộng `dns + tcp + tls` làm total. `remote_ip` là peer cURL kết nối, có thể là VIP, CDN hay forward proxy, không chắc là backend.

Một lần `dig` từ terminal không chứng minh resolver/DoH/cache ứng dụng đã dùng đúng kết quả đó; ghi client, thời điểm và resolver thật.

### 10.2. Kiểm tra TCP/TLS từng chặng

Nếu TCP connect tới backend thất bại, health L7 có thể vẫn xanh ở **cổng khác** hoặc chặng khác. Trên Linux:

~~~bash
# Trạng thái socket đang phục vụ thật.
ss -tnp state established
ss -lntp

# Route đến IP minh họa, thay bằng IP thật đã xác minh.
ip route get 10.20.0.15
~~~

Với HTTPS và TLS virtual host, thử đúng SNI:

~~~bash
openssl s_client \
  -connect 192.0.2.40:443 \
  -servername shop.example.com \
  -verify_hostname shop.example.com \
  -verify_return_error \
  -alpn h2,http/1.1 -brief </dev/null
~~~

Đây là phép thử **TLS peer được kết nối**, không tự thực hiện HTTP request hay gRPC method. Nếu LB terminate TLS rồi gọi backend plain HTTP, chạy OpenSSL tới backend plain có thể fail **đúng thiết kế**; trước tiên xác định protocol thực của chặng.

## 11. Dùng cURL so probe và request thật có kiểm soát

### 11.1. Bước đầu: chạy cùng phép thử probe

Ví dụ thiết kế health checker gửi HTTP GET tới backend nội bộ:

~~~bash
# Lệnh mô phỏng, chạy từ nguồn có quyền tới backend.
curl --http1.1 --retry 0 --connect-timeout 2 --max-time 5 \
  -sS -D - -o /dev/null \
  -w 'code=%{http_code} remote=%{remote_ip} total=%{time_total}s\n' \
  http://10.20.0.15:8080/healthz
~~~

Nhưng đây **chưa chắc là cùng health check** nếu LB còn gửi Host header khác, custom headers, dùng proxy/network namespace khác hoặc có TCP/TLS check ở một cấp khác. Không nói “emulate exact LB probe” khi thiếu request format và source vantage.

### 11.2. Giữ Host phù hợp với virtual host

Nếu backend định tuyến theo `Host: shop.example.com` và HTTP plain:

~~~bash
curl --http1.1 --retry 0 --connect-timeout 2 --max-time 10 \
  -H 'Host: shop.example.com' \
  -sS -D - -o /dev/null \
  http://10.20.0.15:8080/healthz
~~~

Với HTTPS, chỉ đặt `Host` bằng header **không đảm bảo SNI và certificate verification cũng dùng đúng hostname**. Phải giữ hostname trong URL hoặc dùng `--resolve` để ép IP mà vẫn giữ đúng TLS identity.

### 11.3. Ép IP backend HTTPS, giữ hostname gốc

~~~bash
# Chỉ khi backend tự terminate TLS/HTTPS tại :443.
curl --resolve shop.example.com:443:192.0.2.40 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -D - -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://shop.example.com/healthz
~~~

`--resolve` giữ URL `shop.example.com` nên TLS SNI và hostname verification trong kết nối HTTPS trực tiếp dùng tên đó. Nó giúp so nhiều IP nhưng **không bảo đảm bypass forward proxy**: khi cURL đi qua proxy, origin có thể do proxy resolve. Kiểm tra `curl -v` và cấu hình proxy; không tự bỏ qua proxy bắt buộc của tổ chức.

Nếu backend dùng port khác, có thể dùng `--connect-to` phù hợp và ghi rõ chặng thử:

~~~bash
curl --connect-to shop.example.com:443:10.20.0.15:8443 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null -w 'code=%{http_code} remote=%{remote_ip}\n' \
  https://shop.example.com/healthz
~~~

Lệnh này **chỉ có nghĩa** nếu backend port 8443 được thiết kế phục vụ TLS với SNI/hostname đó. Nếu upstream là HTTP plain thì phải test theo protocol plain, không ép TLS sai kiến trúc.

### 11.4. So chính route người dùng với probe

Ví dụ API có endpoint **đọc dữ liệu, không có side effect** được ủy quyền:

~~~bash
# A. Probe path (không yêu cầu auth).
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -D - -o /dev/null \
  -w 'probe http=%{http_code} remote=%{remote_ip} total=%{time_total}s\n' \
  https://shop.example.com/healthz

# B. Route đọc nghiệp vụ, chỉ dùng endpoint/test account được cho phép.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -D - -o /dev/null \
  -H 'Accept: application/json' \
  -w 'app http=%{http_code} remote=%{remote_ip} total=%{time_total}s\n' \
  https://shop.example.com/api/catalog
~~~

Nếu app route cần authorization, dùng credential thử nghiệm đã được cấp qua cơ chế bảo mật phù hợp; **không nhúng bearer token thật vào tài liệu, script công khai hoặc log verbose**. `GET /api/catalog` chỉ là tên đường dẫn minh họa, cần chọn route read-only sẵn có.

Một probe trả 200 trong khi route app trả 503 chỉ cho biết **hai code paths có hành vi khác nhau**; để xác định nguyên nhân còn cần upstream/app logs và dependency telemetry.

### 11.5. Đừng để retry che lỗi

Để thấy một request lỗi thực, dùng `--retry 0` và ghi exit code:

~~~bash
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} total=%{time_total}s\n' \
  https://shop.example.com/api/catalog
printf 'curl_exit=%s\n' "$?"
~~~

`curl` có thể trả exit code 0 dù HTTP response là 503, nếu không bật logic xử lý HTTP error riêng; phải xem `http_code`. Proxy hoặc SDK vẫn có thể retry nội bộ, vì vậy một cURL request có thể không mô phỏng đầy đủ hành vi trình duyệt/SDK.

## 12. Thử một yêu cầu thật từ góc nhìn của LB

### 12.1. Cùng nguồn mới là so sánh công bằng

Nếu health check do LB xuất phát từ `10.20.0.10` nhưng kỹ sư thử từ laptop ngoài Internet, có thể đã thay nguồn IP, firewall ACL, route và proxy. Kết luận “health backend đúng” hay “network backend sai” từ phép thử khác nguồn cần ghi **giới hạn**.

Ưu tiên nơi có quyền vận hành:

- Diagnostic shell/sidecar trên cùng segment/namespace với proxy, nếu được cho phép;
- Upstream request metrics/logs của chính LB;
- Synthetic probe được triển khai cùng đường ingress của user;
- Packet capture theo 5-tuple ở proxy/backend khi nghi network.

Không tự ssh vào thiết bị hay thay firewall rule vượt quyền. Đừng chạy active probes dày làm tăng tải production; giữ tần suất thấp và thời gian giới hạn.

### 12.2. So local vs external response

Ví dụ:

| Điểm đo | Request | Kết quả minh họa | Điều suy ra |
| --- | --- | --- | --- |
| LB health checker | `GET /healthz` tới `10.20.0.15:8080` | 200, 5 ms | Endpoint probe đáp ứng. |
| Diagnostic shell cùng segment | `GET /api/catalog` tới backend | 503, 130 ms | Route app fail ngay cả khi bỏ qua edge. |
| User qua VIP | `GET /api/catalog` | 503, 145 ms | Lỗi hiển thị qua LB, nhiều khả năng gắn app path. |
| User qua VIP | `GET /healthz` | 200, 20 ms | Edge/front-end route tới health path hoạt động. |

Nếu probe path pass cả trực tiếp và qua VIP nhưng route ứng dụng fail **trực tiếp từ cùng vantage**, xác suất lỗi ở handler/dependency cao hơn lỗi DNS/client-facing TLS. Tuy vậy vẫn phải đối chiếu log và các backend vì một kết quả trực tiếp có thể chọn nhầm instance so với đường LB.

## 13. Dùng request ID và log để tìm chặng phát 502/503/504

### 13.1. Một yêu cầu có thể đi qua nhiều ứng dụng

~~~text
Client
  |  request-id: req-0187
  v
CDN/WAF  -- frontend status 503?
  |
  v
Reverse proxy / gateway
  |  upstream: 10.20.0.16:8080
  |  upstream_status: 504?
  v
Backend B
  |  DB query timeout?
  v
Database / external dependency
~~~

Nếu response client là 504, hỏi: **ai phát 504?** CDN có thể timeout khi gọi gateway; gateway có thể timeout khi gọi backend; backend cũng có thể tự trả 504 trong logic ứng dụng. Chỉ dựa status client không đủ để định vị.

### 13.2. Những trường log cần có

Đề xuất bộ fields tối thiểu (tên thực phụ thuộc sản phẩm):

| Log field | Giá trị phục vụ điều tra |
| --- | --- |
| UTC timestamp, trace/request ID | Ghép các chặng của cùng một request. |
| Host/:authority, method, path | Phân biệt probe với app route. |
| Source/client IP, forwarded chain đã tin cậy | Biết vantage thực, policy ACL/WAF. |
| Frontend protocol, TLS SNI/ALPN | Tìm khác biệt HTTP/1.1/h2/gRPC và virtual host. |
| Selected backend/upstream address | Xác định target thực, không chỉ target healthy tổng. |
| Upstream connect/header/response time | Lỗi connect, chờ header hay truyền body. |
| Frontend status và upstream status | Biết status do ai phát, có retry hay không. |
| Retry attempts, response flags, reset reason | Phân biệt một request qua nhiều upstream. |
| Application error/DB/queue metrics | Tìm dependency và bão hòa. |
| Health probe type/state/time | So probe với request lỗi trong cùng cửa sổ. |

Trên các proxy phổ biến, một số trường tương ứng như `$upstream_addr`, `$upstream_status`, `$request_time` ở NGINX hoặc các trường upstream cluster/response flags ở Envoy; không giả định sản phẩm nào cũng có đúng field name. Log access có thể không ghi body hoặc header nhạy cảm vì bảo mật.

### 13.3. Ví dụ tổng hợp chứng cứ

~~~text
10:00:00 LB health probe target=B GET /healthz -> 200 (3 ms)
10:00:01 client req-0187 GET /api/catalog -> edge 504
10:00:01 gateway req-0187 upstream=B (10.20.0.16:8080)
10:00:06 gateway req-0187 upstream_timeout after 5 s
10:00:06 backend B req-0187 DB pool acquisition timeout
10:00:07 LB health probe target=B GET /healthz -> 200 (4 ms)
~~~

Đây là **dữ liệu giả định**. Bằng chứng cho thấy health handler không động chạm DB connection pool, trong khi app route đang timeout khi xin connection. Không có cơ sở “giảm threshold cho LB” để chữa tận gốc. Cần xử lý DB pool saturation hoặc thiết kế readiness/synthetic monitoring theo đánh giá phù hợp.

## 14. gRPC health check so với gRPC method thực

### 14.1. Health service chuẩn kiểm tra một danh tính service

Trong gRPC, API health check chuẩn `grpc.health.v1.Health/Check` có thể trả tình trạng như `SERVING`, `NOT_SERVING` hoặc các giá trị liên quan cho service name được hỏi. Một server có thể báo `SERVING` cho chuỗi service rỗng (tổng quát), nhưng một service cụ thể không sẵn sàng, hoặc một method vẫn lỗi do dependency.

Ví dụ nếu có công cụ `grpc_health_probe` phù hợp, cú pháp minh họa:

~~~bash
# Chỉ dùng nếu công cụ đã cài và backend thật hỗ trợ gRPC health service.
grpc_health_probe -addr=10.20.0.15:50051 -service=inventory.v1.Inventory
~~~

Nếu backend dùng TLS/SNI/mTLS, cần thêm tùy chọn transport/trust/certificate tương ứng với phiên bản công cụ. **Không dùng lệnh plain gRPC** tới cổng chỉ phục vụ TLS rồi kết luận service unhealthy. Lưu ý health service là API riêng; nếu backend không triển khai nó, phép thử có thể trả UNIMPLEMENTED dù các method nghiệp vụ hoạt động.

### 14.2. HTTP/2 ALPN và backend gRPC

Một probe HTTP/1.1 `GET /healthz` trên port 8080 có thể pass trong khi gRPC listener port 50051 không lắng nghe, handshake TLS `h2` thất bại hoặc proxy chuyển upstream sang HTTP/1.1 không tương thích. Phải kiểm tra:

- Cổng và protocol thực của gRPC backend;
- TLS/mTLS, SNI và ALPN `h2` khi là gRPC chuẩn trên TLS/TCP;
- Route `/package.Service/Method`, content type và deadline;
- Status gRPC `grpc-status` trong trailers; HTTP/2 `:status 200` **không đủ** chứng minh RPC thành công;
- Upstream reset/cancellation và flow-control trong streaming.

Nếu client→gateway h2 nhưng gateway→backend h1, kết luận chỉ có ý nghĩa khi backend/ứng dụng yêu cầu gRPC chuẩn và proxy không chuyển đổi hợp lệ. Đừng dùng `curl --http2` gọi một health HTTP path để tuyên bố toàn bộ RPC hoạt động.

### 14.3. Streaming gRPC và idle timeout

gRPC health có thể là unary ngắn, trong khi method thực là server-streaming kéo dài nhiều phút. Một proxy có idle timeout 30 giây có thể ngắt stream giữa hai message; unary health probe vẫn pass. Cần xem streaming deadline/heartbeat, envoy/nginx timeout semantics, gRPC status và RST_STREAM/transport resets theo request ID.

Không biến health probe thành streaming vô hạn chỉ để “bắt đúng lỗi”; dùng synthetic streaming riêng, giới hạn tài nguyên, có cơ chế cleanup.

## 15. Sticky sessions, phân phối tải và canary

### 15.1. Healthy không đồng nghĩa mọi backend được chọn đều khỏe ở app path

Giả sử pool có ba backend A/B/C đều có health 200. Route `/api/catalog` trên B bị lỗi do thiếu config. Nếu LB chia đều new requests, tỷ lệ lỗi có thể gần 1/3; nhưng thực tế sticky sessions, weights và client distribution có thể khiến tỷ lệ khác.

| Backend | Probe `/healthz` | App route `/api/catalog` | Nhận xét |
| --- | --- | --- | --- |
| A | 200 | 200 | Khỏe cho phép thử này. |
| B | 200 | 500 | Lỗi app path riêng ở B. |
| C | 200 | 200 | Khỏe cho phép thử này. |

Một cURL từ một client có session affinity có thể luôn vào A và không tái hiện lỗi B. Cần dùng **backend ID / upstream address** để phân nhóm thay vì chỉ đếm tổng 200/500.

### 15.2. Canary và version skew

Node B chạy version mới, health path vẫn 200 nhưng API mới có bug. Muốn khoanh vùng, so:

- Version/build/deploy hash và feature flags;
- Host/path/method/payload cụ thể;
- Backend selection và sticky key;
- New traffic vs existing connections;
- Cache/versioned APIs, DB schema migration state.

Rollback canary có thể là cách khôi phục trong incident theo thẩm quyền vận hành, nhưng **báo cáo cần bằng chứng** request lỗi tập trung vào version B, không chỉ “sau deploy có lỗi”.

### 15.3. Đừng đánh giá bằng test quá ít mẫu

Với lỗi gián đoạn, một `curl` thành công không bác bỏ lỗi. Ghi mỗi attempt gồm timestamp, remote IP/VIP, backend/zone (nếu có từ log), status, latency và request ID. Không tự tạo tải lớn production; dùng tần suất nhỏ, số mẫu được phê duyệt và kết hợp metrics traffic thật.

Nếu một trong ba backend có lỗi 100%, tổng tỷ lệ lỗi phụ thuộc weight/stickiness; không mặc định nó đúng 33,3%. Cần tính trên **số request thực đã được chọn tới từng backend** và tính cả retry/ejection.

## 16. Health state chuyển tiếp: startup, deploy, drain và flapping

### 16.1. Khởi động nhanh nhưng ứng dụng chưa sẵn sàng

Một container mở port và /healthz trả 200 trước khi load config, warm cache hoặc đăng ký routes. Load balancer có thể đưa nó vào pool quá sớm; những request đầu lỗi 404/503. Hướng đánh giá:

1. Timeline process start → bind port → liveness OK → readiness OK → target registered → first real request;
2. App logs về bootstrap, migration, secret fetch, dependency connection;
3. Health path có đúng mục tiêu readiness hay chỉ liveness;
4. Startup/warm-up/grace period được cấu hình có đáp ứng nhu cầu hay không.

Đừng chỉ tăng health interval dài hơn để “né” lỗi nếu readiness đang định nghĩa sai khả năng nhận traffic.

### 16.2. Drain và kết nối đang tồn tại

Một backend bị đánh dấu unhealthy có thể ngừng nhận **new flows**, nhưng các TCP/HTTP/2 connections cũ còn phục vụ in-flight requests theo connection draining policy. Nếu app bị shutdown trước khi hoàn thành stream, client có thể nhận reset/truncated response dù health dashboard đúng.

Kiểm tra:

- Thời gian deregistration, drain, SIGTERM và grace period;
- Có ngừng nhận request mới trước khi hủy worker không?
- HTTP/2 GOAWAY, gRPC stream termination, TCP FIN/RST và proxy retries;
- In-flight request count và thời gian tối đa hợp lệ của request;
- Có route vẫn gửi traffic qua proxy/cấu hình cũ không?

Không kỳ vọng node unhealthy thì **mọi kết nối** biến mất ngay hoặc ngược lại.

### 16.3. Probe flapping

Nếu timeout probe quá ngắn so với tail latency hoặc GC pauses, trạng thái có thể chuyển healthy↔unhealthy liên tục. Điều này làm pool nhỏ đi, backend còn lại chịu tải lớn hơn, gây phản hồi dây chuyền. Cần đồ thị probe latency, CPU, GC, timeouts, error rate và target state transitions. Tăng timeout không phải giải pháp nếu node thực sự không phục vụ request đúng SLA; phải đánh giá cả false positives và false negatives.

## 17. Tình huống A — TCP health pass, HTTP route bị treo

**Bối cảnh giả định:** LB kiểm tra TCP connect `10.20.0.15:8080` và đánh dấu healthy. Người dùng gọi `GET /api/catalog` qua VIP, nhận 504. Lỗi chỉ xuất hiện ở backend A sau khi tải tăng.

**Bằng chứng:**

~~~text
10:00:00 TCP probe to A: connect success in 2 ms
10:00:01 Client req-301: GET /api/catalog -> edge 504
10:00:01 Edge req-301: selected upstream A
10:00:06 Edge req-301: upstream response timeout
10:00:06 App A req-301: DB pool wait exceeded deadline
10:00:10 TCP probe to A: connect success in 2 ms
~~~

**Phân tích:** TCP connect thành công vì listener chấp nhận kết nối; handler route cần DB pool đang cạn. Probe L4 không đại diện nghiệp vụ. Không có căn cứ DNS/route tới VIP sai nếu frontend và upstream connect còn hoạt động.

**Xử lý:** điều tra DB pool/slow queries/worker saturation và retry storm; đánh giá thêm readiness/synthetic detection riêng, không biến liveness thành test nặng gây restart toàn cụm.

**Xác minh:** cùng tải, endpoint nghiệp vụ đạt tỷ lệ thành công/SLO, DB pool có biên, probe và app logs nhất quán.

## 18. Tình huống B — Health path đúng nhưng virtual host khác

**Bối cảnh giả định:** `GET /healthz` không có Host theo tên public đi vào default vhost và trả 200, nhưng client với `Host: shop.example.com` nhận 404/503. Chỉ một edge hoặc canary bị ảnh hưởng.

**Đối chứng an toàn:**

~~~bash
# Truy vấn HTTPS giữ hostname/SNI gốc, ép đến edge ví dụ.
curl --resolve shop.example.com:443:192.0.2.41 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -D - -o /dev/null \
  https://shop.example.com/api/catalog

# Với backend plain HTTP trong mạng được phép, so Host khác nhau.
curl -sS -D - -o /dev/null \
  http://10.20.0.15:8080/healthz

curl -sS -D - -o /dev/null \
  -H 'Host: shop.example.com' \
  http://10.20.0.15:8080/api/catalog
~~~

**Phân tích:** nếu `/api/catalog` chỉ fail khi Host public, kiểm tra ingress route/virtual host/multi-tenant config và backend route. Đừng tự gọi health checker sai; nó có thể được thiết kế kiểm tra default handler chứ không phải route nghiệp vụ.

**Xử lý:** sửa route/vhost/config trên node hoặc proxy theo bằng chứng. Nếu cần readiness cho từng virtual host, cân nhắc probe có Host phù hợp nhưng tránh một probe quá nhiều trường hợp gây phức tạp không cần thiết.

**Xác minh:** hostname gốc, SNI, certificate, Host/:authority, path và response nghiệp vụ đều đúng trên từng edge và backend liên quan.

## 19. Tình huống C — TLS và ALPN h2 bị lỗi, health HTTP/1.1 vẫn xanh

**Bối cảnh giả định:** health checker gọi HTTP/1.1 plain `GET /healthz` tới cổng 8080 và nhận 200. gRPC client gọi HTTPS tới gateway, handshake hoặc RPC lỗi trên một upstream.

**Bằng chứng cần:**

1. Client→gateway: TLS SNI, hostname certificate, negotiated ALPN `h2` hay không?
2. Gateway→backend: TCP/TLS hay cleartext, protocol h2 hay h1, cổng và SNI nào?
3. Gateway errors: upstream protocol mismatch, stream reset, TLS certificate, mTLS/ALPN error?
4. Backend gRPC health service có `SERVING` theo service name thật không?
5. gRPC method có `grpc-status` và request ID không?

**Kết luận:** một `GET /healthz` trên HTTP/1.1 không kiểm tra gRPC upstream, nên health 200 không bác bỏ lỗi ALPN/gRPC. Nhưng cũng chưa đủ nói “ALPN sai”: phải xác minh chặng thực thất bại.

**Xử lý:** nếu upstream yêu cầu h2 mà gateway dùng h1, sửa cấu hình gRPC/h2 upstream có kiểm soát; nếu certificate/mTLS sai, xử lý TLS identity. Không đổi DNS khi các IP/routing đã đúng.

**Xác minh:** gRPC health và RPC method thực với đúng TLS/SNI/ALPN, status/trailers và payload thành công ở cùng chặng từng lỗi.

## 20. Tình huống D — Node mới healthy trước khi warm-up

**Bối cảnh giả định:** sau deploy, version B bind port sau 3 giây và /healthz trả 200, nhưng nạp cấu hình/khởi tạo connection pool mất 40 giây. LB bắt đầu gửi traffic sau vài probe thành công; người dùng gặp lỗi 503 trong 30 giây đầu.

**Timeline giả định:**

~~~text
10:00:00 process B starts
10:00:03 TCP listener ready
10:00:05 GET /healthz -> 200
10:00:15 LB marks B healthy; begins sending new requests
10:00:17 POST/GET app route -> 503 (config/DB pool not ready)
10:00:40 app bootstrap complete; app routes start serving normally
~~~

**Phân tích:** “listen + health handler” không đồng nghĩa “ready nhận nghiệp vụ”. Xem startup/readiness policy, trạng thái config và thời điểm traffic vào thực, không mặc định LB đã sai timer.

**Xử lý:** thiết kế readiness phản ánh điều kiện ứng dụng tối thiểu để nhận requests, đồng bộ với graceful startup; đặt grace period hợp lý theo nền tảng, tránh đưa instance vào pool quá sớm. Không cần probe trực tiếp tạo transaction để xác nhận readiness.

**Xác minh:** deploy canary mới không nhận request nghiệp vụ trước khi sẵn sàng, trong khi liveness không gây vòng restart và sau startup hệ thống phục vụ SLO.

## 21. Tình huống E — Health và app route đi qua dependency khác nhau

**Bối cảnh giả định:** backend A/B đều trả `/healthz 200`. `GET /api/catalog` từ A trả 200, từ B trả 500 do B không đọc được cache/DB vùng tương ứng. Tổng lỗi chỉ vài phần trăm vì B có trọng số thấp.

| Target | Health HTTP | Catalog HTTP | DB/cache logs |
| --- | --- | --- | --- |
| A | 200 | 200 | Kết nối bình thường |
| B | 200 | 500 | Kết nối từ B bị từ chối |
| C | 200 | 200 | Kết nối bình thường |

**Điều tra:** dùng request ID ghép target B, log dependency, firewall source IP và deployment config. Nếu B không được phép tới DB vì security group route khác, health path không chạm DB sẽ vẫn pass.

**Xử lý:** chỉnh đúng route/ACL/config dependency sau khi xác nhận; đánh giá readiness có nên báo không sẵn sàng khi connection pool tới dependency thiết yếu không, cân nhắc rủi ro shared outage khiến all nodes bị rút.

**Xác minh:** B xử lý route nghiệp vụ, dependency errors giảm, request success phân nhóm theo node/region ổn định, không còn passive ejection bất thường.

## 22. Tình huống F — Tất cả node unhealthy, nhưng LB vẫn có traffic

**Bối cảnh giả định:** dashboard báo 0 target healthy, nhưng một số request vẫn tới backend và trả response, số khác nhận 503. Kỹ sư nghi dashboard sai.

**Giải thích cần phân biệt:**

- **Fail-open** theo chính sách của một số LB khi toàn bộ targets unhealthy, vẫn phân phối traffic để tránh outage hoàn toàn.
- **Connection draining/existing connections** còn tiếp tục dù target không nhận new selections.
- **Nhiều LB layers/regions:** dashboard một target group không đại diện toàn bộ ingress path.
- **Stale metrics/UI:** delay cập nhật state, các LB nodes chưa hội tụ.
- **Bypass path:** client hoặc internal service gọi backend trực tiếp.

**Bằng chứng:** target group/LB version thực, trạng thái từ từng node trong cùng mốc, selected target logs, connection ID, in-flight sessions, DNS/VIP và fail-open policy. Không giả định mọi thiết bị đều fail-open.

**Xử lý:** nếu fail-open đang gây lỗi, phải cân nhắc trade-off giữa trả 503 ngay và gửi request tới backend đang fail; chỉnh chỉ khi có policy approved. Không thay tất cả threshold một cách cảm tính.

**Xác minh:** traffic behavior khớp policy trong cả trạng thái healthy, partial unhealthy và all unhealthy, thông báo lỗi người dùng/metrics nhất quán.

## 23. Tình huống G — Sticky session che node lỗi

**Bối cảnh giả định:** hai user từ hai mạng có hành vi khác nhau. User A luôn vào node A và thành công; user B theo cookie/sticky key vào node B, route `/checkout` lỗi. Cả A/B đều `/healthz 200`.

**Phân tích:** một test bằng cURL không có cookie/session có thể chỉ vào A và bỏ sót lỗi B; một client browser cũ giữ cookie có thể chỉ vào B. Cần log target selection, session affinity key, target version và route. Không thu cookie/token thật vào ticket công khai.

**Đối chứng:** với tài khoản test/sessions synthetic đã cấp quyền, so route read-only liên quan từ những client thuộc nhóm lỗi/không lỗi và log backend ID. Nếu cần test POST/checkout, dùng sandbox và dữ liệu không tạo giao dịch tài chính thật.

**Kết luận:** health check đo endpoint chung, không đo route/tenant/session cụ thể. Root cause có thể là version/config ở B; sticky chỉ làm phạm vi lỗi khó thấy.

**Xác minh:** cả A/B phục vụ đúng route, session traffic không lỗi sau remediation, không lạm dụng xóa cookie người dùng để “khắc phục”.

## 24. Phương pháp thu mẫu nhỏ nhưng đủ phân biệt

Khi lỗi gián đoạn, nên thu nhiều request với timestamp và không retry tự động. Dùng endpoint **read-only được phép**, ví dụ:

~~~bash
for i in $(seq 1 12); do
  printf 'ts=%s n=%02d ' "$(date -u +%FT%TZ)" "$i"
  curl --retry 0 --connect-timeout 3 --max-time 10 \
    -sS -o /dev/null \
    -w 'code=%{http_code} remote=%{remote_ip} total=%{time_total}s\n' \
    https://shop.example.com/api/catalog
  printf 'curl_exit=%s\n' "$?"
  sleep 3
done
~~~

Điểm chú ý:

- Một lần chạy cURL mới có thể làm **kết nối mới**, khác browser/SDK dùng connection pool; OS/cache/proxy vẫn có thể giữ dữ liệu.
- Một request có thể retry **bên trong LB**, và `remote_ip` ở client chỉ là VIP/proxy. Cần ghép request ID/upstream logs để biết backend.
- Tỷ lệ lỗi nên tính theo **request thực**, có thể có nhiều upstream attempts cho một request.
- Không tính chỉ các request `200` rồi bỏ timeout/reset vì không có remote backend trong log.
- Tần suất/số mẫu cần phù hợp môi trường và được phê duyệt; không dùng test loop tạo tải vào backend đang sự cố nặng.

Một bảng phân tích tốt:

| Timestamp | Request ID | Client path | Selected target | Health state lúc đó | App result | Ghi chú |
| --- | --- | --- | --- | --- | --- | --- |
| 10:00:01 | R01 | `GET /api/catalog` | A | Healthy | 200 | Baseline |
| 10:00:03 | R02 | `GET /api/catalog` | B | Healthy | 503 | DB pool timeout |
| 10:00:05 | R03 | `GET /healthz` | B | Healthy | 200 | Handler không dùng DB |
| 10:00:08 | R04 | `GET /api/catalog` | B | Healthy | 503 | Cùng route/dependency |
| 10:00:12 | R05 | `GET /api/catalog` | A | Healthy | 200 | Có tính chọn lọc theo target |

Số liệu chỉ là minh họa. Kết luận đúng là **health 200 không phủ định app path failure ở B**; nguyên nhân DB pool cần được xác minh bằng log/counter và phép đối chứng, không chỉ nhìn status.

## 25. Bài tập tự kiểm tra và đáp án

### Bài 1 — Health TCP pass có chứng minh HTTP không?

Load balancer TCP connect được tới cổng 8080, ứng dụng GET /api trả 504. Có mâu thuẫn không?

**Đáp án:** Không. TCP health chỉ kiểm tra handshake. Lỗi có thể ở HTTP handler, dependency, proxy timeout hoặc tải; xem upstream logs và request ID.

### Bài 2 — Liveness và readiness

Một app mở port và /live trả 200 nhưng chưa nạp cấu hình route. Nên đưa traffic user vào ngay không?

**Đáp án:** Chưa. Liveness có thể đúng trong khi readiness chưa đạt. Cần readiness theo khả năng nhận request thiết yếu và startup/grace period phù hợp.

### Bài 3 — Header Host khác nhau

Probe gửi GET /healthz với Host là IP backend, user gửi Host là shop.example.com tới /api. Cần so gì?

**Đáp án:** Virtual host/route, HTTP version, method/path và source network. Nếu HTTPS, phải giữ cả SNI/hostname verify, không chỉ sửa Host header.

### Bài 4 — Method và side effect

Có nên thay probe GET bằng POST /checkout để “check toàn bộ nghiệp vụ” trên production mỗi 10 giây?

**Đáp án:** Không nên mặc định. POST có tác dụng phụ và chi phí cao; dùng probe readiness nhẹ, synthetic transaction trong sandbox/test tenant có kiểm soát nếu cần giám sát nghiệp vụ.

### Bài 5 — Proxy 504 và backend health 200

App route nhận 504, /healthz backend trả 200. Bằng chứng nào giúp xác định ai phát 504?

**Đáp án:** Request ID, frontend status, upstream status/latency, selected backend, backend logs và dependency timeout. Không suy từ status bên client.

### Bài 6 — Health h1, gRPC h2

Backend trả 200 cho GET /healthz qua HTTP/1.1, gRPC method qua gateway báo UNAVAILABLE. Có đủ kết luận backend healthy cho gRPC không?

**Đáp án:** Không. Phải kiểm tra gRPC health/method thật, TLS/ALPN h2 ở từng hop, upstream proxy protocol và `grpc-status`.

### Bài 7 — Healthy threshold

Probe mỗi 10 giây, unhealthy threshold 3. Sau khi app lỗi lúc 10:00:01, có chắc 10:00:31 node mới unhealthy không?

**Đáp án:** Không. Lịch probe, timeout, điểm bắt đầu chuỗi fail, propagation và chính sách sản phẩm quyết định thời gian; ghi state transition thực.

### Bài 8 — Backend unhealthy vẫn có request

LB đánh dấu node unhealthy nhưng log node vẫn có HTTP requests. Đây có nhất thiết là bug không?

**Đáp án:** Không. Có thể in-flight connections/draining, fail-open, stale state hoặc đường bypass. Cần selection logs, connection ID và chính sách của LB đó.

### Bài 9 — 401/403 nhưng health 200

Health check 200, user 403. Có nên đánh backend unhealthy?

**Đáp án:** Chưa. 403 có thể do quyền/WAF/policy đúng thiết kế; xem auth context và thành phần phát status trước khi xác định node không sẵn sàng.

### Bài 10 — Chỉ lỗi trên một backend

Ba node healthy nhưng node B trả 500 cho route /api. Nên làm gì đầu tiên?

**Đáp án:** Phân nhóm request theo selected upstream/version/zone, đối chiếu B với A/C, đọc app/dependency logs; không chỉnh DNS/LB toàn cụm theo phỏng đoán.

### Bài 11 — Health từ nguồn khác

Probe đi từ subnet quản trị tới backend, user từ Internet qua WAF. Probe pass có kiểm chứng firewall WAF dành cho user không?

**Đáp án:** Không. Đường đi, ACL, NAT, SNI, policy và proxy khác; cần synthetic từ client vantage và logs từng hop.

### Bài 12 — Hai HTTP protocols

Health GET /healthz qua HTTP/1.1 pass, browser HTTP/2 có protocol error. Chỉ có thể do DNS không?

**Đáp án:** Không. Xem ALPN, HTTP/2 frames, gateway virtual host/route và upstream; health h1 không kiểm tra h2.

### Bài 13 — Probe quá nặng

Một liveness probe truy cập DB và queue; khi DB lỗi, tất cả replicas restart. Thiết kế có vấn đề gì?

**Đáp án:** Liveness quá phụ thuộc shared dependency, tạo restart cascade. Phân biệt liveness với readiness/synthetic checks, đánh giá policy không làm mọi node tự hạ khi dependency chung lỗi.

### Bài 14 — Sticky session

User A truy cập luôn thành công, user B luôn lỗi dù cùng URL và pool báo healthy. Chỉ số nào cần ghép?

**Đáp án:** Session affinity/target selection, cookie/tenant không nhạy cảm, version/backend, request ID và error route; không loại trừ node B từ một probe không sticky.

### Bài 15 — Health 200 dưới tải cao

/healthz p95=3ms, /api p95=5s và HTTP 503 tăng. Có thể dùng p95 health để kết luận service latency tốt không?

**Đáp án:** Không. Hai handler có chi phí/dependency khác nhau. Đọc request latency theo route, worker/DB pool, queue, saturation, error rates cùng cửa sổ.

### Bài 16 — Có nhiều tầng LB

CDN health báo healthy, gateway health báo healthy, nhưng backend trả 503. Tại sao cả hai health có thể không phát hiện?

**Đáp án:** Mỗi probe kiểm tra một path/endpoint và có thể không chạm route hoặc dependency backend. Cần trace theo request thật qua từng tầng và xem probe semantics.

## 26. Mẫu biên bản điều tra

~~~text
INCIDENT:
Ticket, timestamp UTC, phạm vi user/region:
Hostname, URL, method, path, source network:
HTTP/gRPC error, request/trace ID:
DNS/IP remote thực, TCP/TLS/QUIC đã pass bước nào?
Có deploy/config/timeout/LB change gần thời điểm lỗi?

HEALTH CHECK:
LB/target group/pool, product/version, zone:
L4 TCP, TLS, HTTP hoặc gRPC health?
Source IP/namespace, target IP:port, IPv4/IPv6:
Method, Host, SNI, ALPN, path, headers, body:
Expected status/body/service name và timeout:
Interval, healthy/unhealthy thresholds:
Active/passive health, target state, timestamp:
Fail-open, draining, warm-up/startup, sticky sessions:
Dữ liệu probe success/failure và lý do cụ thể:

REQUEST THỰC:
Client source, URL, Host/:authority, method/path:
TLS SNI, certificate validation, HTTP version:
Authorization/role/tenant (không ghi secrets):
Payload type/size, streaming, dependency cần dùng:
Frontend response status, proxy status:
Selected upstream IP:port, retries, latency/error:
Backend app logs/DB/cache/queue status và ID:
Có khác probe ở nguồn, route, auth, protocol, tải không?

ĐỐI CHỨNG:
Kết quả probe mimic từ cùng vantage:
Kết quả app read-only test từ cùng vantage:
Per-backend/per-zone/version/error rate:
Hiện tượng khi làm direct backend so qua VIP:
Log/capture TCP SYN-SYNACK/TLS/HTTP khi liên quan:
Bằng chứng cho phép định vị hop thất bại đầu tiên:

KẾT LUẬN VÀ THAY ĐỔI:
Điều đã chứng minh, điều còn thiếu:
Health check có phù hợp mục đích không?
Thay đổi được duyệt, canary, rollback:
Xác minh cả health state lẫn request ứng dụng:
Theo dõi dưới tải/chu kỳ lỗi và các nguồn bị ảnh hưởng:
~~~

Một kết luận có bằng chứng: **“Trong cửa sổ 10:00–10:15 UTC, backend B được LB đánh dấu healthy vì GET /healthz từ subnet kiểm tra trả 200 dưới 5ms. Các request GET /api/catalog với Host shop.example.com được gateway chọn tới B lại nhận 503, đồng thời B log lỗi cấp kết nối từ DB pool. Backend A phục vụ cùng route bình thường. Sự khác biệt nằm ở dependency của handler nghiệp vụ, không ở TCP probe; cần khắc phục DB pool và đánh giá chiến lược readiness/synthetic monitoring riêng.”**

## 27. Checklist nghiệm thu

- [ ] Xác nhận **health check loại gì**, nguồn nào, target nào, port, path/method, status và khoảng thời gian nào.
- [ ] Tách **health state** khỏi **traffic state** và tính đến thresholds, propagation, draining, fail-open và retry.
- [ ] So probe với request thật theo Host/SNI/ALPN, HTTP/gRPC protocol, auth, headers, body và dependency.
- [ ] Ghi rõ client→LB và LB→backend là các kết nối/protocol có thể khác nhau.
- [ ] Không lấy TCP connect thành công làm bằng chứng HTTP/gRPC route khỏe.
- [ ] Không lấy /healthz HTTP 200 làm bằng chứng tất cả API/tenant hoặc DB đều hoạt động.
- [ ] Nếu dùng gRPC, xác minh health service, HTTP/2 h2, method thực và grpc-status; tránh đồng nhất với HTTP 200.
- [ ] Thu upstream backend ID, request ID, status, latency, retry và log app cho cùng request lỗi.
- [ ] Phân nhóm theo node/zone/version/canary/sticky để không bị tỷ lệ tổng che lỗi.
- [ ] Với request streaming hoặc upload, xem timeout, body limit, draining và stream reset; probe nhỏ không thay phép thử đó.
- [ ] Không dùng probe có tác dụng phụ hoặc credential thật trong script/log; synthetic phải được cấp quyền và giới hạn tải.
- [ ] Nếu thay readiness/liveness, cân nhắc shared dependency outage và nguy cơ restart/eject toàn cụm.
- [ ] Chỉ thay một yếu tố có kiểm soát, có rollback và so lại ở nguồn/tải/route từng lỗi.
- [ ] Kết luận nêu rõ lớp thất bại đầu tiên, điều chưa có bằng chứng và kết quả nghiệp vụ sau sửa.

**Nguyên tắc cốt lõi:** **“Healthy” không có nghĩa “mọi request đều thành công”; nó chỉ nói health checker đã đạt điều kiện kiểm tra của chính nó trong cửa sổ vừa qua.** Chẩn đoán đúng cần dựng lại **probe là gì**, **request thật khác probe ở đâu**, **chặng proxy/backend nào thực sự xử lý**, rồi ghép DNS → IP → TCP → TLS → HTTP/gRPC với log/packet capture có timestamp. Từ bằng chứng đó mới quyết định sửa readiness, route, TLS, dependency, timeout hay chính sách cân bằng tải.

