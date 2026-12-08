# Đối chiếu timeout, retry, giới hạn kết nối và circuit breaker

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Vẽ **đúng hành trình một request** qua client, ingress/egress gateway, sidecar hoặc ambient dataplane, ứng dụng upstream, và nhận ra timeout/cancellation/retry xảy ra ở hop nào.
- Phân biệt **logical downstream request**, **upstream attempt**, **TCP connection**, **HTTP/2 stream**, **pending request** và **request in flight** để giải thích vì sao lỗi trả cho người dùng khác số lỗi mà backend ghi nhận.
- Phân tích các nhóm timeout: **TCP connect timeout**, **route/request timeout**, **per-try timeout**, **stream/idle timeout**, **gRPC deadline**, timeout ở gateway/app và tác động của retry lên deadline tổng.
- Phân biệt **retry tự động** với các loại **connection pool/circuit-breaking thresholds**, **outlier detection** và **health checking**; không hiểu mọi phản hồi HTTP 503 đều là circuit breaker mở.
- Đọc một cấu hình minh họa của **Istio VirtualService và DestinationRule**, đối chiếu với **cấu hình hiệu lực của Envoy**, và nhận biết những khác biệt khi dùng Linkerd, ambient mesh hoặc phiên bản plugin khác.
- Phân tích **retry storm**, khuếch đại yêu cầu qua nhiều tầng, retry an toàn theo idempotency, queue và overload; gắn các metrics, logs và tracing với từng lớp.
- Thực hành dùng `kubectl`, `istioctl`, metrics Envoy, application logs, `curl`/`grpcurl`, packet capture đúng chỗ để khoanh vùng, không đổi cấu hình một cách phỏng đoán.
- Viết biên bản sự cố xác định **request ID, timestamp, hop, attempt count, response code/flags, queue/circuit breaker state, source/route, giả thuyết và bước xác minh**.

Bài thuộc chương **Service mesh** của mô-đun **NETWORK_TROUBLESHOOTING**: rèn quy trình chẩn đoán mạng từ triệu chứng, phạm vi ảnh hưởng đến DNS/IP/routing/TCP/TLS/HTTP bằng phép đo, log và gói tin; ưu tiên bằng chứng hơn điều chỉnh tham số theo cảm tính.

> **Phạm vi áp dụng:** Các ví dụ dùng mô hình Kubernetes + Istio/Envoy để giải thích cơ chế vì phổ biến, **không mặc định mọi service mesh dùng Envoy hoặc cùng các trường API**. Linkerd, Consul, Kuma, Cilium service mesh, Istio ambient mode, các phiên bản Envoy/Istio và chính sách của tổ chức có thể khác. Tất cả địa chỉ như `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` là địa chỉ tài liệu; `api.shop.example.test`, `api.shop.svc.cluster.local` là tên minh họa. Không thực thi các lệnh đổi cấu hình, gửi tải lớn hoặc tắt mTLS trong môi trường thật nếu chưa được phê duyệt.

## 1. Đường đi thực của request qua service mesh

### 1.1. Mô hình sidecar có hai chiều proxy

~~~text
User/Client
     |
     | A: TCP/TLS/HTTP client → gateway
     v
[Ingress gateway (nếu có)]
     |
     | B: gateway → service/frontend
     v
[Frontend Pod]
  App (downstream client logic)
     |
     | app HTTP/gRPC outbound
     v
  Outbound sidecar/Envoy ──► mesh connection ──► Inbound sidecar/Envoy
                                                      |
                                                      v
                                               [API upstream app]
                                                      |
                                                      v
                                                 DB/queue
~~~

Mỗi đoạn có thể có **DNS, TCP connection pool, mTLS, retry policy, timeout và circuit breaker khác nhau**. Một request tới API có thể thành công ở đoạn A, nhưng timeout ở đoạn B hoặc đoạn từ frontend sidecar sang API. Nếu chỉ nói “kết nối service mesh bị 504” mà không xác định **proxy nào tạo response và upstream cluster nào bị lỗi**, chưa khoanh vùng được.

**Các ý quan trọng:**

- Client kết nối tới một **proxy** chứ không nhất thiết tới app backend trực tiếp.
- Một proxy nhận **một downstream request** có thể gửi **nhiều upstream attempts** sau retry.
- Proxy đích (inbound) có thể tạo code khác với proxy nguồn (outbound) hoặc app.
- Khi sidecar sử dụng connection pooling, nhiều HTTP requests/HTTP/2 streams có thể chung TCP connection.
- Control plane phân phối cấu hình; **data plane** mới xử lý từng packet/request. Cấu hình YAML đã apply không đồng nghĩa proxy đang chạy cấu hình ấy.

### 1.2. Ambient mesh, sidecar và gateway không cùng topology

Istio sidecar mode thường có Envoy trong từng Pod được tiêm sidecar. Istio ambient mode có thể sử dụng **ztunnel cho L4** và **waypoint proxy cho L7** tùy workload/route. Các chính sách retry/timeout/circuit breaking L7 cần có thành phần **thực thi L7** phù hợp; không khẳng định một luồng chỉ qua ztunnel có đủ hành vi HTTP/2/retry của Envoy sidecar.

Linkerd dùng dataplane proxy và cấu hình retry/timeout/circuit-breaker riêng theo phiên bản/tính năng; không chuyển trực tiếp `VirtualService`/`DestinationRule` của Istio sang mesh khác. Khi điều tra, **xác định mesh type, version, mode và proxy nhận flow**, không chỉ thấy nhãn injection rồi suy toàn bộ topology.

### 1.3. Service discovery và routing là bước trước timeout

~~~text
Host/FQDN / URI / SNI
        |
    VirtualHost/Route
        |
      Cluster
        |
  Endpoints / load balancing
        |
   Pool / connect / mTLS
        |
      Request
        |
    Response
~~~

Cần phân biệt:

- `No route`: không chọn được route/cluster; có thể trả lỗi ngay, **chưa có upstream attempt**.
- `No healthy upstream`: cluster có route nhưng không có endpoint đủ điều kiện.
- `Connect failure`: có upstream endpoint nhưng tạo TCP/TLS connection thất bại.
- `Request timeout`: đã có attempt nhưng không hoàn tất theo thời hạn tương ứng.
- `Overflow`: pool/circuit-breaker limit đạt ngưỡng; proxy có thể từ chối hoặc queue/drop tùy limit.

Không kết luận circuit breaker chỉ vì client nhận HTTP 503: nhiều nguyên nhân cùng tạo 503.

## 2. Từ vựng chẩn đoán: một request có nhiều đại lượng

### 2.1. Định nghĩa các đơn vị

| Đại lượng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Logical request** | Một yêu cầu theo góc nhìn caller/người dùng | POST `/checkout` có request ID `abc-42` |
| **Downstream request** | Một request được một proxy cụ thể nhận từ client phía trước | Frontend sidecar nhận 1 request |
| **Upstream attempt** | Một lần proxy thử gửi logical request tới upstream | Attempt 1 timeout, attempt 2 thành công |
| **TCP connection** | Một kết nối transport tới endpoint/cluster | 1 TCP connection có thể chở nhiều HTTP/2 streams |
| **HTTP/2 stream** | Một request/response stream trên HTTP/2 connection | 20 streams đồng thời trên 1 TCP connection |
| **Pending request** | Request đang chờ có connection/slot thực thi | 10 requests trong queue pool |
| **Active/in-flight request** | Request đang xử lý theo phạm vi metric của proxy/app | 40 requests đang có attempt upstream |
| **Retry** | Attempt bổ sung sau một điều kiện có thể retry | Attempt 2 sau upstream reset |
| **Hedge** | Attempt bổ sung song song trước khi attempt đầu hoàn tất | Không đồng nghĩa retry tuần tự; cần policy riêng |
| **Outlier ejection** | Tạm loại endpoint khỏi cân bằng tải do health/error signal | Eject endpoint B trong 30 s |
| **Circuit-breaker overflow** | Từ chối/giới hạn request/connection vượt ngưỡng pool/cluster | HTTP 503 cờ overflow ở Envoy |

**Không cộng số upstream retries rồi gọi đó là số request từ người dùng**. Một request logic có thể tạo nhiều upstream attempts, được ghi trong access logs ở các proxy khác nhau. Đồng thời, một TCP connection có thể được tái sử dụng qua hàng nghìn requests.

### 2.2. Ví dụ một request logic có hai attempts

~~~text
T=0.000  Client ──logical request #abc42──► Frontend sidecar
T=0.005  Proxy → API endpoint A, attempt #1
T=0.805  Per-try timeout, attempt #1 bị hủy/đánh dấu lỗi
T=0.830  Proxy → API endpoint B, attempt #2
T=1.070  Endpoint B trả 200
T=1.080  Proxy → Client: 200
~~~

Trong ví dụ:

- Caller thấy **1 logical request, HTTP 200, latency ~1,08 s**.
- Proxy thấy **2 upstream attempts**, gồm một timeout.
- Endpoint A có thể đã xử lý xong nhưng response không về đúng hạn; cancellation **không bảo đảm** ứng dụng/DB rollback.
- Endpoint B thấy request thứ hai; nếu phương thức ghi không idempotent có thể gây **tác dụng phụ lặp**.

Do đó một dashboard chỉ nhìn HTTP 200 tại gateway có thể **che lỗi upstream** trong các attempts trước đó. Phải quan sát final outcome và per-attempt outcome đồng thời.

### 2.3. Retry có thể không tạo connection mới

Khi proxy retry sang cùng endpoint/pool, nó có thể dùng TCP connection khác hoặc **tái sử dụng connection hiện có**, tùy protocol/pool/state. Với HTTP/2, retry thường tạo stream/request attempt mới trên connection đã tồn tại nếu còn healthy. Do đó:

> “upstream attempts tăng 3 lần” không đồng nghĩa “TCP SYN tăng 3 lần”.

Ngược lại, upstream connect failures có thể khiến attempts liên tục tạo connections; cần đo riêng `upstream_rq_*` và `upstream_cx_*`, sockets/PCAP.

## 3. Tập hợp timeouts: cần gọi đúng tên và đúng hop

### 3.1. Timeout taxonomy

| Nhóm | Bắt đầu/đếm thời gian | Phạm vi và ý nghĩa |
| --- | --- | --- |
| **Connect timeout** | Khi thiết lập upstream connection | Không hoàn thành connect TCP/TLS transport đủ sớm; quy trình/metric cụ thể tùy proxy |
| **Route/request timeout** | Trong vòng đời request được proxy điều phối | Ngân sách hoàn thành request ở hop đó; Istio `VirtualService.http.timeout` thường dùng cho route HTTP |
| **Per-try timeout** | Cho từng upstream attempt | Mỗi attempt có giới hạn riêng, có thể kích hoạt retry nếu policy/budget cho phép |
| **Stream idle timeout** | Khi stream không có hoạt động trong khoảng | Khác tổng request deadline; đặc biệt quan trọng streaming/gRPC |
| **Connection idle timeout** | Khi connection nhàn rỗi trong pool | Có thể đóng connection keepalive, tạo connect mới; không phải timeout của request đang chạy |
| **Application timeout** | Theo HTTP client/DB/SDK/app | Có thể ngắn hơn hoặc dài hơn mesh deadline |
| **gRPC deadline** | Được client/runtime truyền qua deadline metadata khi áp dụng | Caller có thể hủy trước mesh timeout; upstream có thể nhận cancellation |
| **Gateway/LB timeout** | Giữa client–edge–mesh | Có thể kết thúc request trước khi sidecar xong |

Một số trường hợp còn có **max connection duration**, **request headers timeout**, **TCP idle timeout**, timeout cho TLS handshake, **max stream duration** hoặc **per-route gRPC timeout**. Không dùng từ “timeout” mà không chỉ rõ **bộ đếm, điểm bắt đầu, thành phần thực thi và ngưỡng**.

### 3.2. Timeline deadline: tổng ngân sách không bằng phép cộng tùy ý

~~~text
T0   Client gửi request
|----- DNS / connect / mTLS, nếu cần -----|
|-------- Upstream attempt 1 ------------| timeout
                   | backoff |
                   |-------- Upstream attempt 2 -----| 200
Tend Client nhận response

Client deadline:        1.0 s
Proxy route timeout:    2.0 s
Per-try timeout:        0.8 s
Backoff:                0.1 s
Backend app timeout:    3.0 s
~~~

Nếu **client deadline chỉ 1,0 s**, proxy có thể hoàn tất retry và ghi upstream success sau thời điểm caller đã hủy; nhưng client vẫn trả timeout. Cách truyền/cancel deadline qua mesh và giao thức tùy implementation, không mặc định tất cả proxies tự động đồng bộ deadline ứng dụng.

Ngược lại, nếu proxy route timeout `0,9 s` nhưng client chờ `4 s`, proxy có thể tự trả 504/timeout ở 0,9 s dù backend thực cần 1,1 s để phản hồi.

### 3.3. Kích thước timeout phải xuất phát từ SLA và phân bố latency

Giả sử business SLA p99 1,5 s, service có 3 hop tuần tự:

~~~text
Client → Gateway → Frontend → API → Database

Client overall deadline       1500 ms
Gateway/route budget          <=1500 ms, có chừa network/serialization
Frontend upstream budget      <= còn lại tại thời điểm gọi
API DB/query timeout          <= còn lại, có chừa phần response
~~~

Không có công thức “mỗi hop 1,5 s nên tổng vẫn 1,5 s”. Nếu cùng mỗi hop được cộng trọn 1,5 s thì e2e deadline có thể bị vượt. Các cách thực thi deadline propagation khác nhau; thực tế nên phân bổ **ngân sách còn lại** và chừa khoảng cho jitter, queue, serialization, TLS.

**Đừng nhầm p95/p99 latency với timeout threshold**. Đặt timeout thấp hơn tail latency bình thường sẽ biến biến động hợp lệ thành errors/retries, có thể gây overload.

### 3.4. Connect timeout không xác định duy nhất lỗi L3

Connect timeout có thể do:

- Không có route đến endpoint, ACL/security group/drop SYN hoặc return path.
- Endpoint SYN backlog quá tải, kernel/iptables drop hoặc proxy upstream network policy.
- CNI/mesh mTLS/TLS handshake/tunnel setup bị chậm theo version/implementation.
- DNS/service discovery trả endpoint không reachable.
- Connection pool xếp hàng trước connect khiến user thấy latency cao nhưng `connectTimeout` bản thân chưa bị kích hoạt.

Cần logs về **giai đoạn connect** và SYN/SYN-ACK/handshake; không quy “router lỗi” chỉ từ một cờ timeout.

### 3.5. Per-try timeout khác route timeout

Ví dụ:

~~~text
route timeout = 2500 ms
perTryTimeout = 800 ms
retry attempts configured = 2   (tối đa thêm hai retries sau attempt đầu,
                                  nếu điều kiện retry/budget cho phép)
~~~

Với policy này, về lý thuyết có thể có **tối đa ba upstream attempts** nhưng **không đảm bảo đủ thời gian để thử cả ba**: còn backoff, queue, connect, headers, mesh overhead và request deadline. Route timeout có thể cắt ngang attempt bất kỳ trước khi đủ retries.

Đặt per-try timeout dài hơn route timeout thường khiến per-try budget **không phải bộ giới hạn hữu dụng**, vì route budget hết trước. Cấu hình hiệu lực, precedence và behavior timeout bằng 0/phủ định cần xem tài liệu phiên bản, không đoán.

### 3.6. Streaming/gRPC: idle không tương đương thời lượng tổng

Một gRPC stream giữ hoạt động bằng messages có thể chạy lâu hơn route timeout mặc định theo hành vi protocol/mesh và timeout configuration; một stream không gửi data trong khoảng có thể bị **stream idle timeout** mặc dù request e2e deadline dài. HTTP/2 ping/keepalive, gRPC deadlines và Envoy stream-idle semantics **không phải một**.

Khi nhận `DEADLINE_EXCEEDED` hoặc HTTP 504:

1. Xác định đó là gRPC application deadline, proxy route timeout, per-try timeout, stream idle hay upstream response timeout.
2. Ghi có hay không response headers/message đầu tiên, streaming chunk activity và trailers.
3. Xem client cancellation và service app logs.
4. Không chỉ tăng HTTP route timeout lên vô hạn để “sửa” streaming.

## 4. Retry: điều kiện, phạm vi và giới hạn

### 4.1. Retry không tự động là một phép chữa lỗi

Retry có thể có ích nếu gặp lỗi **tạm thời**, endpoint đã chuyển sang healthy khác, hoặc một connection keepalive cũ vừa bị đóng. Nó có thể gây hại khi backend đang overload hoặc request gây tác dụng phụ không idempotent.

Các điều kiện một proxy HTTP có thể hỗ trợ retry **tùy cấu hình và phiên bản** gồm:

- `connect-failure`, `refused-stream`, `reset`, `retriable-status-codes`.
- `5xx` hoặc `gateway-error` theo định nghĩa policy cụ thể.
- gRPC `UNAVAILABLE` hoặc mã retry được cấu hình đúng.
- Per-try timeout/hết attempt, nếu policy cho phép retry kiểu đó.
- Route match, header conditions, retry budget/maxRetries và idempotency/application semantics.

**Không mặc định** mọi HTTP 500/503 hoặc gRPC DEADLINE_EXCEEDED được retry. Ví dụ sai credentials dẫn 401/403 thường không phải transient. Các lỗi DNS/route không thể “sửa” bằng việc retry liên tục vào cùng đích.

### 4.2. Istio `retries.attempts` là số retries được cấu hình

Trong ví dụ Istio `VirtualService`:

~~~yaml
retries:
  attempts: 2
  perTryTimeout: 700ms
  retryOn: "connect-failure,refused-stream,gateway-error"
~~~

`attempts: 2` thường được hiểu là cho phép **tối đa hai lần retry ngoài lần gửi đầu**, khi điều kiện và các giới hạn khác cho phép; tối đa ba upstream attempts cho một downstream request. Đừng đọc nó là “toàn bộ hai attempts” nếu đang dùng semantics của API này. Hành vi thực còn phụ thuộc effective Envoy config, request body replayability, route timeout, retries disabled/budget và trạng thái upstream.

### 4.3. Retry an toàn và commit ambiguity

| Operation | Có nên retry tự động? | Cần lưu ý |
| --- | --- | --- |
| GET idempotent/read-only | Có thể, nếu upstream error tạm thời và deadline còn | GET vẫn có side effects trong ứng dụng triển khai sai; kiểm tra thực |
| HEAD/read-only health | Có thể với rate hạn chế | Không benchmark bằng request vô hạn |
| PUT theo resource ID, idempotent đúng nghĩa | Có thể với cùng payload/idempotency model | Versioning/concurrency, storage commit |
| POST tạo đơn hàng/thanh toán | Rủi ro cao nếu chưa có dedup | Idempotency key, transaction state, duplicate side effects |
| gRPC unary “Read*” | Có thể nếu semantics idempotent | gRPC status code không tự nói operation safe |
| gRPC streaming bidirectional | Thường khó retry vô hình sau khi truyền dữ liệu | Stream replayability và sequence acknowledgment |
| Request có body không thể buffer/replay | Có thể không retry được dù policy ghi retries | Proxy buffering/limits |

**Timeout không chứng minh attempt đầu chưa commit.** Backend có thể đã ghi DB nhưng response bị timeout/reset. Nếu retry một POST không có idempotency key và dedup server-side, có thể tạo **hai giao dịch** dù caller chỉ thấy một logical request.

### 4.4. Retry nhiều tầng gây khuếch đại tải

~~~text
Client SDK:           tối đa 2 attempts
Ingress gateway:      tối đa 3 attempts cho mỗi request
Frontend sidecar:     tối đa 3 attempts cho mỗi gateway attempt
API client library:   tối đa 2 attempts cho mỗi sidecar attempt
---------------------------------------------------------------
Worst-case mô hình:   2 × 3 × 3 × 2 = 36 backend attempts
                      cho 1 logical user action
~~~

Con số 36 là **upper bound có điều kiện**, không phải sẽ xảy ra ở mọi request: deadline, retry conditions, policy limits, cancellation và app behavior có thể cắt bớt. Nhưng nó minh họa vì sao mỗi tầng tự cho “hai retries nhỏ” có thể dẫn tới **retry amplification**, CPU/DB connection pool cạn và incident kéo dài.

Cần xem **tất cả nơi sở hữu retry**: SDK, browser/client, edge LB/CDN, gateway, sidecar/waypoint, application HTTP/gRPC client, service mesh policy, database driver. Không chỉ đọc một VirtualService.

### 4.5. Backoff, jitter và retry budget

Một chính sách tốt thường có:

- Retry chỉ cho **lỗi được phân loại transient**.
- **Giới hạn tổng attempts** nhỏ, có deadline/budget end-to-end.
- **Exponential backoff có jitter** để tránh các callers retry cùng lúc.
- Tôn trọng `Retry-After`/server overload hints **nếu client/proxy cụ thể hỗ trợ và policy quy định**.
- **Retry budget** hoặc rate/percentage cap để số retries không vượt tỷ lệ tải gốc.
- Tránh retry khi upstream saturation, queue đã đầy, destination hoàn toàn không healthy.
- Idempotency key và chống trùng tác dụng phụ đối với write operations.

Cơ chế `backoff`/`jitter` mặc định và trường API có thể khác tùy Envoy/Istio/Linkerd version, vì vậy cần đọc **effective config** thay vì khẳng định mọi mesh đều áp một công thức cố định.

### 4.6. Retry cuối cùng thành công vẫn làm xấu tail latency

~~~text
Normal path:           120 ms -> HTTP 200
Retry path:         700 + 80 + 130 = 910 ms -> HTTP 200
Final 5xx rate:     gần 0%
Upstream timeout:   15%
p99 latency:        tăng mạnh
Backend CPU:        tăng do attempts lặp
~~~

Nếu dashboard chỉ nhìn **downstream final success**, lỗi upstream có thể bị che khuất. Nên theo dõi đồng thời request count, upstream attempt count, retry rate/success, per-try timeout/reset, p95/p99 latency và resource saturation.

## 5. Giới hạn kết nối và HTTP request: không phải một tham số duy nhất

### 5.1. Connection pool và HTTP/2 multiplexing

~~~text
Envoy upstream cluster "outbound|8080||api..."
             |
   2 TCP connections (ví dụ)
             |
  ┌──────────┴──────────┐
  │                     │
TCP conn #1          TCP conn #2
  │                     │
20 HTTP/2 streams   15 HTTP/2 streams
  │                     │
Requests in flight: 35
~~~

**35 requests không có nghĩa 35 TCP connections.** Với HTTP/2, nhiều streams cùng sử dụng một TCP connection, bị giới hạn bởi peer `MAX_CONCURRENT_STREAMS`, pool thresholds và implementation. Với HTTP/1.1 keepalive, request concurrency và connection reuse có cấu trúc khác. Các giới hạn `maxConnections`, `http2MaxRequests`, `http1MaxPendingRequests` và `maxRetries` của Istio/Envoy **không phải các tên khác của cùng một bộ đếm**.

### 5.2. Các nhóm giới hạn thường thấy

| Giới hạn/khái niệm | Ý nghĩa thực tế cần đối chiếu |
| --- | --- |
| **Max connections** | Số upstream TCP connections mà pool/cluster được phép mở theo cấu hình |
| **Max pending requests** | Requests chờ có connection/slot để upstream xử lý |
| **Max active requests** | Requests/streams đang chạy trên upstream, bao gồm HTTP/2 |
| **Max concurrent retries** | Số retries đang được thực hiện cùng lúc; khác cấu hình retries per request |
| **Max requests per connection** | Số requests có thể được gửi trên một connection trước khi được drain/đóng theo policy |
| **Idle timeout** | Khi connection/request/stream nhàn rỗi, có thể bị đóng tùy loại |
| **Max connection duration** | Giới hạn tuổi connection; có thể kích hoạt reconnect/GOAWAY tùy protocol |
| **Backend concurrency limit** | Giới hạn ứng dụng/worker thread/DB pool, có thể nằm ngoài proxy |
| **HTTP/2 peer stream limit** | Giới hạn streams bởi peer SETTINGS, có thể thấp hơn pool config mong đợi |

**Một giới hạn chỉ có ý nghĩa trong scope thực thi**: cluster vs host/priority, listener, upstream endpoint, connection pool instance, proxy instance, mỗi Pod. Đặt `maxConnections=100` trên DestinationRule **không thể suy** toàn mesh có đúng tổng 100 connections; cần biết cách Envoy tạo clusters/pools và số proxy instances. Tổng trên 50 sidecars có thể lớn hơn nhiều so với một proxy.

### 5.3. Pending queue không miễn phí

Nếu requests đến nhanh hơn upstream xử lý:

~~~text
Downstream requests arrive: 200 rps
Backend can finish:         120 rps
                    |
     active slots / upstream connections đầy
                    |
       pending queue tăng
                    |
         queue delay + memory tăng
                    |
    pending limit overflow / timeout / 503
~~~

Tăng pending queue chỉ **đổi lỗi overflow thành latency/timeout** nếu backend throughput không tăng. Queue kéo dài khiến downstream deadline hết, caller retry, lượng arrivals lại tăng. Đây là cơ chế điển hình của **retry storm + queue collapse**.

### 5.4. HTTP/2 có thể giới hạn bởi stream dù còn TCP slots

Một upstream HTTP/2 connection còn active, nhưng peer `MAX_CONCURRENT_STREAMS` thấp và request rate cao. Đôi khi cần thêm connections/pools/endpoint capacity, nhưng số `maxConnections` cao không bảo đảm Envoy sẽ mở nhiều connections theo mong đợi: pool routing/HTTP2 behavior và scheduler quyết định.

Đo **upstream connections active, active requests, pending requests, queue time, HTTP2 flow control, per-endpoint load** thay vì chỉ `netstat` thấy ít TCP connections rồi kết luận “connection pool bị giới hạn”.

### 5.5. Max requests per connection khác max active requests

`maxRequestsPerConnection` giới hạn tổng requests được chở trên một connection trong vòng đời; hết ngưỡng có thể làm drain/reconnect, tăng churn, CPU TLS handshakes/TIME_WAIT và latency. `http2MaxRequests`/active request breaker thường giới hạn **đồng thời**; số connection thấp không có nghĩa max requests per connection quá thấp.

Nếu quan sát nhiều connection opens/reconnects khi không có pending queue, đọc keepalive/idle/max duration/maxRequestsPerConnection trước khi tăng `maxConnections`.

## 6. Circuit breaker: ít nhất hai nhóm cơ chế khác nhau

### 6.1. Circuit breaker theo giới hạn tài nguyên upstream

Trong Envoy/Istio, `connectionPool` thường ánh xạ tới các **circuit-breaker thresholds** bảo vệ pool/cluster:

~~~text
New attempt arrives
       |
       v
Has capacity to establish/use upstream connection?
       |
     Yes -> send / queue within limit
       |
      No -> pending limit / active request / connection overflow
                 |
                 v
            local failure (often 503)
~~~

Các metrics/flags kiểu `upstream_cx_overflow` hoặc `upstream_rq_pending_overflow` hỗ trợ giả thuyết overflow. Chúng **không tự chứng minh** backend process lỗi; chính proxy có thể từ chối vì đã đạt ngưỡng hoặc backend không kịp trả để giải phóng slots.

### 6.2. Outlier detection: tạm loại endpoint có lỗi

Một cơ chế khác là **outlier detection**: proxy quan sát lỗi liên tiếp hoặc tỷ lệ lỗi trên từng upstream endpoint, rồi **eject endpoint** khỏi load balancing trong một khoảng thời gian, theo điều kiện đủ hosts và giới hạn ejection.

~~~text
API endpoints:
 A: healthy
 B: repeated 5xx / connect failures
 C: healthy

Outlier detector -> eject B temporarily
Load balancer    -> select A, C
After ejection interval/probe conditions -> B may rejoin
~~~

Không gọi outlier detection đồng nghĩa “circuit breaker open” theo nghĩa chỉ số connection/pending. **Một proxy ejected endpoint B không có nghĩa Kubernetes xóa Pod B hoặc Service Endpoints object**; nhiều Envoy proxies có quan sát riêng. Một gateway có thể eject B trong khi sidecar khác vẫn gửi B nếu các proxy có trạng thái/observation khác.

### 6.3. Health checks và outlier detection là hai nguồn khác nhau

- **Kubernetes readiness** quyết định Pod có sẵn trong EndpointSlice/Service discovery theo control plane.
- **Envoy active health checks** (nếu được cấu hình hỗ trợ) tự probe upstream, tùy mesh.
- **Envoy outlier detection** thường dựa trên kết quả traffic thực (passive health).
- **Application health status** có thể khác network connectivity/TLS behavior.

Một Pod `Ready=True` nhưng Envoy eject vì upstream 5xx có thể không mâu thuẫn: readiness và passive health theo những tín hiệu khác nhau. Ngược lại, khi tất cả endpoints bị eject hoặc không có healthy endpoint, proxy có thể trả `no healthy upstream`; cần đọc cluster health/ejection state, không đơn giản tăng retry.

### 6.4. Min hosts, ejection percentage và panic/healthy mode

Outlier detection thường có các guardrails như interval, consecutive error thresholds, minimum hosts, base ejection time, max ejection percentage và các logic bảo vệ availability. Ý nghĩa và defaults của các field thay đổi theo phiên bản/Envoy/Istio.

Ví dụ nếu cluster chỉ có hai endpoints, policy ejection quá mạnh có thể làm capacity còn rất ít hoặc hết healthy upstream. Nhưng không mặc định “đúng 50% luôn bị eject” khi cấu hình `maxEjectionPercent: 50`: còn điều kiện phát hiện, threshold, health status, runtime overrides và load balancing.

### 6.5. Circuit-breaker overflow không nhất thiết giảm tải thật

Một proxy từ chối sớm có thể bảo vệ backend; nhưng nếu caller retry qua proxy khác hoặc LB tiếp tục gửi sang endpoint còn lại thì tổng tải vẫn tăng. Cần đo **aggregate attempts và concurrency trên tất cả proxies/endpoints**, không chỉ một proxy thấy overflow giảm.

### 6.6. Những biểu hiện cần phân biệt

| Dấu hiệu | Nhánh ưu tiên |
| --- | --- |
| `pending_overflow` tăng khi backend latency dài | Pool queue limit, upstream saturation, retry amplification |
| `cx_overflow` tăng | Connection pool capacity, connection churn/connection establishment |
| `max_retries`/retry overflow | Concurrent retry budget/threshold của proxy; retries per request không đồng nhất |
| `outlier_detection.ejections_active` tăng | Endpoints đang bị eject ở proxy tương ứng |
| `no healthy upstream` / cờ không có healthy endpoints | Endpoint health/discovery/outlier/routing |
| `upstream_cx_connect_fail` tăng | TCP/mTLS/route/listener/firewall hoặc upstream quá tải |
| HTTP 503 từ **backend app** | Ứng dụng đang quá tải/maintenance/error, không nhất thiết proxy circuit breaker |
| HTTP 504 từ **gateway/proxy** | Timeout ở một hop; cần xác định timer và upstream request phase |

**Tên metrics và cờ là ví dụ phổ biến**, không phải hợp đồng ổn định của mọi Envoy/Istio distribution/version. Xác minh bằng metadata, /stats, tài liệu và actual access-log fields của proxy đang xử lý request.

## 7. Đối chiếu VirtualService, DestinationRule và cấu hình hiệu lực

### 7.1. Cấu hình khai báo chỉ là điểm bắt đầu

Trong Istio sidecar/waypoint/gateway có xử lý HTTP, các policy thường nằm tại:

- **VirtualService**: match hostname/path/header, chọn route, timeout và retry HTTP.
- **DestinationRule**: cấu hình phía destination như connection pool, outlier detection, subset, load balancing và TLS.
- **Gateway/mesh config/Sidecar scope**: xác định listener, host visibility và nơi policy được áp dụng.
- **Proxy runtime**: Envoy nhận cấu hình từ control plane (ví dụ qua xDS) và thực thi per-request.

Một YAML đã được API server chấp nhận **không chứng minh** outbound proxy đang dùng route đó; policy có thể không match host/port/path, ở namespace khác, bị giới hạn visibility, hoặc proxy chưa nhận/ACK cấu hình. Một DestinationRule cho `api.shop.svc.cluster.local` có thể áp ở caller-side outbound proxy trong sidecar mode; không mặc định mọi inbound proxy chịu cùng pool thresholds.

### 7.2. VirtualService minh họa timeout và retry

YAML chỉ dùng cho **bài học**, không áp trực tiếp production:

~~~yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: api-route
  namespace: shop
spec:
  hosts:
    - api.shop.svc.cluster.local
  http:
    - match:
        - uri:
            prefix: /v1/
      route:
        - destination:
            host: api.shop.svc.cluster.local
            port:
              number: 8080
      timeout: 3s
      retries:
        attempts: 2
        perTryTimeout: 800ms
        retryOn: "gateway-error,connect-failure,refused-stream"
~~~

Cách đọc **nếu request thật match route**:

1. Match host `api.shop.svc.cluster.local` và URI `/v1/...`.
2. Proxy chọn upstream cluster/service trên port 8080.
3. `timeout: 3s` là route-level request timeout budget trong ngữ cảnh Istio/Envoy phiên bản đó.
4. `attempts: 2` thường là **tối đa hai retries ngoài lần gửi đầu**, không phải “hai attempts tổng”.
5. `perTryTimeout: 800ms` giới hạn một upstream attempt, nhưng tổng attempts có thể bị cắt bởi route deadline, connect/pending delay, cancellation, retry budget và policy.
6. `retryOn` chỉ retry các điều kiện được liệt kê; HTTP 500 do ứng dụng trả **không tự động** retry nếu không thuộc điều kiện của route.

Không dùng cấu hình này để suy request khác route `/checkout` cũng có timeout 3s. VirtualService có nhiều rules, route order, gateways, host aliases, subsets, header/URI matches; phải đọc **effective match**.

### 7.3. DestinationRule minh họa pool/circuit breaker/outlier

~~~yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: api-traffic
  namespace: shop
spec:
  host: api.shop.svc.cluster.local
  trafficPolicy:
    connectionPool:
      tcp:
        connectTimeout: 500ms
        maxConnections: 100
      http:
        http1MaxPendingRequests: 100
        http2MaxRequests: 500
        maxRequestsPerConnection: 1000
        maxRetries: 50
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 50
~~~

**Các số là giả định, không phải khuyến nghị production.** Giải nghĩa:

- `connectTimeout` cho giai đoạn upstream connection establishment, không thay route timeout.
- `maxConnections` liên quan số upstream connections được phép trong scope proxy/pool; không phải 100 connections tổng toàn cluster.
- `http1MaxPendingRequests` giới hạn pending requests; cách áp dụng cần đối chiếu pool/protocol và Envoy config.
- `http2MaxRequests` giới hạn active requests theo mapping/semantics được sinh ra; tên chứa “http2” không cho phép suy tất cả traffic HTTP/1.1 miễn áp dụng.
- `maxRequestsPerConnection` giới hạn requests trong vòng đời connection, có thể làm connections drain/reconnect.
- `maxRetries` giới hạn **outstanding/concurrent retries** trong pool/cluster, không phải retries per logical request.
- `consecutive5xxErrors`, `interval`, `baseEjectionTime`, `maxEjectionPercent` chi phối việc phát hiện/tạm eject endpoints theo sức khỏe quan sát.

Defaults, scope, cách ánh xạ sang Envoy, trường deprecated hoặc hỗ trợ chỉ áp dụng khi kiểm tra Istio/Envoy phiên bản thực. **Đặt maxConnections=100 không có nghĩa 100 concurrent HTTP/2 requests**, vì HTTP/2 multiplex và active-request limits khác.

### 7.4. Một policy không tác động mọi proxy

Giả sử có 40 frontend Pods, mỗi outbound proxy có pool tới API. Ngưỡng `maxConnections=100` không tự giới hạn API ở **100 connections toàn cluster**; nhiều proxy instances/pools có thể cộng tải lớn hơn. Một Gateway cũng có pool/route riêng. Cần đo capacity backend thực, số sidecars, cluster/endpoint distribution và metric scope.

Trong Istio ambient, traffic L4 qua ztunnel mà không qua waypoint L7 có thể không nhận cùng HTTP routing/retry behavior như sidecar Envoy. Trong Linkerd, policy API và timeout/retry semantics khác; không copy VirtualService/DestinationRule.

## 8. Đối chiếu cấu hình khai báo với proxy thực chạy

### 8.1. Xác định đúng proxy, workload và endpoint

Các lệnh đọc Kubernetes API dưới đây dùng khi có quyền và tên phù hợp:

~~~bash
kubectl config current-context
kubectl get pods,svc -n shop -o wide
kubectl get endpointslices -n shop
kubectl get virtualservice,destinationrule -n shop
kubectl get virtualservice -A
kubectl get destinationrule -A
~~~

`-A` có thể lộ metadata toàn cluster, chỉ dùng khi phạm vi/RBAC cho phép. Kiểm tra Pod `frontend` thực đã inject sidecar hay đang ambient, proxy revision, service host/targetPort, EndpointSlices/Ready conditions, Gateway and Sidecar scopes, mTLS mode. EndpointSlice Ready không chứng minh backend DB hoặc HTTP handler khỏe.

Đọc đúng resource khi tên thật đã được xác minh:

~~~bash
kubectl get virtualservice api-route -n shop -o yaml
kubectl get destinationrule api-traffic -n shop -o yaml
kubectl describe pod frontend-abc-example -n shop
~~~

Đây là cấu hình **API mong muốn** tại thời điểm đọc. Nó có thể khác Git file vì GitOps/Helm/controllers đã apply phiên bản mới hoặc proxy chưa đồng bộ.

### 8.2. Đọc cấu hình Envoy hiệu lực khi Istio hỗ trợ

Nếu có `istioctl` phiên bản phù hợp và được cấp quyền đọc:

~~~bash
istioctl proxy-status
istioctl proxy-config listeners frontend-abc-example -n shop
istioctl proxy-config routes frontend-abc-example -n shop
istioctl proxy-config clusters frontend-abc-example -n shop
istioctl proxy-config endpoints frontend-abc-example -n shop
~~~

Cú pháp/filter và output có thể khác theo bản Istio. Tập trung:

1. Listener thực nhận flow: IP/port/protocol TLS/HTTP.
2. VirtualHost/Route match hostname, path, headers, route context.
3. Effective route request timeout, retries, perTry timeout, retryOn.
4. Upstream cluster, connectionPool/circuit-breaker thresholds và transport socket.
5. Endpoint list, health status và outlier ejection state.
6. Proxy revision, control plane sync và warnings/rejections/warming nếu có.

`proxy-status SYNCED` nghĩa sync theo hệ thống hiển thị, **không chứng minh route match đúng một request** hay upstream thật khỏe. Nếu tool/RBAC không đủ, ghi rõ “effective config chưa xác minh” thay vì tự xin cluster-admin, mở admin port hoặc thay workload.

### 8.3. Tìm điểm override

Một request có client deadline 900ms, gateway route timeout 1s, frontend proxy route timeout 3s và backend app timeout 4s. Client có thể bỏ cuộc ở 900ms dù proxy nhận config 3s đúng. Để biết timer nào thắng, phải ghép timestamps và failure reporter.

Các nguồn ghi đè/khác scope: Gateway, VirtualService khác namespace/gateway, service alias/FQDN, port-level DestinationRule, proxy EnvoyFilter, mesh defaults, application HTTP client/SDK, CDN/ingress-controller trước Istio. Không tự tăng một timeout trong resource có tên giống route nếu **không chứng minh nó là effective route**.

## 9. Logs, response flags và metrics để nhận diện tầng lỗi

### 9.1. Một log line cần nhiều hơn HTTP code

Record minh họa để định hình fields; không phải output nguyên văn của Envoy:

~~~text
ts=2026-12-08T10:20:31.230+07:00
request_id=req-42
reporter=frontend-outbound-proxy
route=api-v1
upstream_cluster=outbound|8080||api.shop.svc.cluster.local
upstream_endpoint=10.244.8.19:8080
response_code=503
response_flags=UO
response_code_details=overflow-related
duration_ms=81
attempts_observed=2
~~~

Một Envoy không nhất thiết ghi `attempts_observed` hoặc `response_code_details` nếu log format không hỗ trợ/chưa cấu hình. Không tin request ID từ internet nếu chưa chuẩn hóa ở trust boundary.

### 9.2. Response flags giúp định hướng, không tự chỉ root cause

| Flag Envoy thường gặp | Cách đọc sơ bộ | Cần đối chiếu |
| --- | --- | --- |
| `UO` | Upstream overflow | Pool limit/pending/active/connection breaker metrics |
| `UH` | No healthy upstream | EDS/health/outlier endpoints |
| `UF` | Upstream connection failure | TCP SYN/SYN-ACK/TLS/mTLS, listener, route |
| `UT` | Upstream request timeout | Route/per-try/client deadline, timeline |
| `URX` | Upstream retry limit exceeded | Retry policy/attempts/max concurrent retries |
| `NR` | No route | Listener, SNI, VirtualHost, route matching |
| `DC` | Downstream connection termination | Client cancellation/edge/proxy transport |
| `UC` | Upstream connection termination | Backend reset/close, stale pool, idle timer |

Cờ, response code details và message có thể khác theo Envoy version; hãy đọc **chính cluster/route, timestamps, status và cờ** thay vì hiểu một flag là kết luận cuối.

### 9.3. Những nhóm metrics nên đo đồng thời

| Nhóm | Ví dụ metric trong Envoy/Istio | Ý nghĩa |
| --- | --- | --- |
| User-facing HTTP | `istio_requests_total`, duration histogram, HTTP status | Downstream final result ở reporter được chọn |
| Upstream attempts | `upstream_rq_total`, `upstream_rq_5xx` | Request/response tại cluster; có thể gồm retries |
| Retry | `upstream_rq_retry`, `upstream_rq_retry_success`, `upstream_rq_retry_overflow` | Extra attempts/budget |
| Timeout | `upstream_rq_timeout` và response flags/details | Timeout xảy ra trên upstream route/cluster |
| Connections | `upstream_cx_active`, `upstream_cx_connect_fail`, `upstream_cx_overflow` | Pool và connect behavior |
| Pending queue | `upstream_rq_pending_active`, `upstream_rq_pending_overflow` | Pending depth/overflow |
| Active requests | `upstream_rq_active` và stats HTTP2 | Concurrency/streams |
| Outlier | `outlier_detection.ejections_active`, `outlier_detection.ejections_total` | Endpoint ejection active/cumulative |
| Backend app | CPU/GC, worker queue, DB pool, app errors | Capacity nguyên nhân nằm sau proxy |

Các thống kê Envoy thường **có cluster prefixes** và có thể không được expose/giữ theo default stats filters. Các nhãn/duration units trong Istio telemetry thay đổi theo version; đừng tự tạo truy vấn Prometheus với metric chắc chắn tồn tại trước khi xem thực.

### 9.4. Đếm đúng denominator

Trong mesh có `reporter=source` và `reporter=destination` (tùy telemetry), nhiều proxies có thể ghi **cùng một logical request**. Không cộng bừa metrics của cả hai reporters rồi gọi tổng request của users.

Phân biệt:

- Downstream requests/response codes tại ingress.
- Service calls từ caller app.
- Upstream attempts + retries tại outbound proxy.
- Requests thực vào inbound proxy/backend app.
- TCP connections/pending/active streams (không phải số requests người dùng).

Nếu gateway trả final 200 nhưng có 5xx trong upstream attempts, **edge success không loại trừ upstream instability**. Đọc retry rate/success, attempt count và p99 latency.

### 9.5. Counters phải tính theo delta và kiểm tra restart

~~~text
10:20:00 upstream_rq_retry = 4000
10:21:00 upstream_rq_retry = 4720
delta = 720 retries/min trong cùng proxy/cluster counter
~~~

Lấy delta hoặc rate theo cùng cửa sổ và labels; proxy restart/reset counter có thể làm số giảm. `ejections_total` tăng từ tuần trước không cho biết có endpoint bị eject hiện tại; kiểm tra `ejections_active` và events đúng thời gian.

### 9.6. Trace/attempt-number có thể không đầy đủ

~~~text
Trace logical request r-742 (user view ~1.18s)
   Ingress gateway
     Frontend app
       Outbound proxy
         attempt 1 -> API-A (~800ms timeout)
         backoff (~50ms)
         attempt 2 -> API-B (~300ms HTTP 200)
~~~

Không phải tracing pipeline nào cũng có **span riêng cho mỗi retry**; sampling, span suppression và header propagation có thể che attempts. Header như `x-envoy-attempt-count` chỉ hữu ích trong cấu hình hỗ trợ và trust boundary đúng; không mặc định có hoặc thể hiện SDK/CDN retries.

## 10. Capacity math: offered load, concurrency và queue

### 10.1. Little's Law dùng để ước lượng

Khi hệ tương đối ổn định:

\[
L \approx \lambda W
\]

Trong đó `L` là average in-flight requests ở một scope, `\lambda` là completed throughput req/s, `W` là average time/scope. Nếu backend xử lý 200 req/s với mean 0,4 s, concurrency khoảng 80. Nếu mean tăng thành 1,5 s, concurrency có thể lên ~300 với cùng completed throughput.

**Không so 300 HTTP requests với 100 TCP connections** mà kết luận pool chắc chắn overflow: HTTP/2 multiplex, active request limits và pending slots khác connection count. Cũng không dùng average thay p99/burst và queue pressure.

### 10.2. Retry làm tăng tải thực

~~~text
Logical user traffic:       400 req/s
Giả định 20% cần retry một lần: 80 extra attempts/s
Upstream offered traffic:   480 attempts/s
Amplification:              1,2x
~~~

Trong overload, retry probability tăng cùng saturation, nên hệ có thể vào vòng lặp: chậm → timeout → retry → tải/queue tăng → chậm hơn. Nếu nhiều layers đều retry, upper bound có thể nhân theo số attempts mỗi layer, nhưng deadline/conditions/budgets thường giảm số thực.

### 10.3. Queue không tạo ra backend capacity mới

~~~text
Requests arriving:  200/s
Backend completion: 120/s
     |
Active slots maxed
     |
Pending requests increase
     |
Pending overflow / deadline expiry / 503
     |
Caller retries -> even more offered traffic
~~~

Tăng pending queue có thể giảm ngay `UO` nhưng đẩy p99 latency lên, làm timeout ở caller tăng. Tăng maxConnections có thể chuyển bottleneck từ Envoy sang backend accept queue/DB pool. Chỉ tune sau khi đo **upstream service time, worker count, pending wait, accepted RPS, CPU/DB capacity và downstream SLAs**.

### 10.4. Scope: per-proxy vs toàn cụm

Nếu có 8 frontend sidecars, mỗi sidecar có pool threshold `maxConnections:100`, không có nghĩa API phục vụ tối đa 100 connections trên toàn cụm. Số pools, endpoint selection, mTLS connection reuse và HTTP/2 multiplex đều ảnh hưởng. Ngược lại, backend chỉ có 40 workers thì nâng proxy max active requests lên 500 **không tự nâng** backend throughput.

## 11. Phân biệt HTTP 429, 502, 503, 504 và lỗi gRPC theo từng hop

### 11.1. Cùng status, nhiều nguồn

| Triệu chứng | Nguồn có thể tạo | Câu hỏi chẩn đoán |
| --- | --- | --- |
| HTTP 429 | App rate limiter, gateway rate limit service, proxy overload policy | Cái gì phát 429, quota nào, request ID/Retry-After? |
| HTTP 502 | Gateway nhận upstream response không hợp lệ, upstream reset/TLS/protocol error | Upstream cluster nào, TCP/TLS có hoàn thành? |
| HTTP 503 | App tạm unavailable, no healthy upstream, connection/pending overflow, proxy local reply | Có flag `UO`/`UH` hay app access log 503? |
| HTTP 504 | Route/edge/gateway hết thời gian chờ upstream | Timer nào hết trước? Có per-try retry không? |
| TCP reset/refused | Không listener, firewall REJECT, stale connection, upstream process restart | SYN/ACK/RST từ đâu, cờ `UF`/`UC`? |
| gRPC `UNAVAILABLE` | Endpoint/proxy/app/HTTP2 transport error | `grpc-status`, HTTP2 reset, proxy local reply |
| gRPC `DEADLINE_EXCEEDED` | Client/mesh/app deadline | Người nào tạo deadline, cancel truyền tới đâu? |
| gRPC `RESOURCE_EXHAUSTED` | App/queue/rate/quota hoặc proxy mapping | Giới hạn ở app, mesh hay gateway? |

Không dựa vào HTTP code một mình để gọi “breaker mở”. Một app trả 503 qua proxy vẫn là 503; khi proxy tự tạo 503 vì upstream overflow, access log tại proxy có thể có flag/details khác.

### 11.2. Final status khác upstream attempts

~~~text
Gateway downstream:
  1 client request
  final HTTP 200 (sau 1,08s)

Gateway/upstream:
  attempt #1 -> API-A: HTTP 503
  attempt #2 -> API-B: HTTP 200

Backend app logs:
  API-A có 1 lỗi 503
  API-B có 1 thành công 200
~~~

Ở dashboard gateway theo downstream request, error rate có thể gần 0%. Ở upstream attempts, 5xx có thể lên 50% trong ví dụ. Cần so các counters có **cùng denominator**. Retry có thể che lỗi nhưng làm p99 tăng, tạo tải thêm và tăng nguy cơ duplicate writes.

### 11.3. Response source là một trường quan trọng

Ghi một trong các loại: `proxy-local`, `backend-app`, `upstream-proxy`, `gateway` hoặc `unknown`. Cách xác định:

1. Proxy logs `response_flags`, `response_code_details` (nếu có) và upstream cluster/endpoint.
2. Backend app có nhận logical request/attempt tương ứng không?
3. Có upstream status/headers/trailers chưa?
4. Trace spans ở gateway và proxy outbound có tương ứng không?
5. HTTP status có thể do upstream trả nhưng gateway map/override trong một filter nào đó không?

Nếu không chứng minh được nơi tạo response, báo `response_source=unknown`. Không gán mọi 504 ở ingress cho backend “quá chậm” nếu gateway route timeout quá ngắn.

### 11.4. Deadline và gRPC trailers

Với gRPC, HTTP status ở wire không phải lúc nào phản ánh business RPC status: một HTTP/2 response có thể dùng `grpc-status` trong trailers. Client có thể nhận `DEADLINE_EXCEEDED` do chính deadline của nó mà proxy ghi downstream cancel. Cần xem:

- HTTP/2 connection/stream state, reset reason, `grpc-status`.
- Metadata `grpc-timeout` khi có và behavior của SDK; không phải client nào cũng phát trong cùng format.
- Envoy route/per-try timeout và stream idle timers.
- App server method handling và cancellation/DB side effects.
- Retry đã được app gRPC SDK thực hiện chưa, ngoài retry của mesh?

Một lệnh `curl GET /health` thành công không đại diện đầy đủ cho gRPC unary/streaming call khác đường/mTLS/authority.

## 12. Thu cùng một request ID qua gateway, sidecar và app

### 12.1. Timeline có điều kiện

Ví dụ:

~~~text
10:20:00.000  Caller: request r-742, deadline 1500ms
10:20:00.010  Gateway: nhận request /v1/orders
10:20:00.018  Frontend outbound: route đến API:8080
10:20:00.020  API-A attempt 1 bắt đầu
10:20:00.820  Proxy per-try timeout API-A
10:20:00.870  Backoff xong, retry API-B
10:20:01.170  API-B trả 200
10:20:01.180  Gateway trả 200, total 1180ms
~~~

Khi đọc logs phải tách:

- Caller có gửi request một lần hay SDK đã retry từ trước?
- Outbound proxy có bao nhiêu upstream attempts và mỗi attempt đến endpoint IP nào?
- Backend A có hoàn tất tác vụ/commit sau T=820ms không?
- Gateway/ingress có route timeout khác frontend sidecar không?
- Cấu hình retries/perTryTimeout áp lên route nào? Có retry budget/overflow?
- Caller có hủy trước khi final response gửi về không?

Một backend có thể xử lý xong lúc 1,6 s trong khi client deadline hết ở 1,5 s: backend log ghi 200, caller nhận timeout. Không gọi backend 200 là bằng chứng end-to-end success.

### 12.2. Clocks, trace spans và sampling

Các proxy Pods/nodes có thể dùng clocks/offset khác nhau. Ghi ISO timestamp có timezone, NTP sync và duration đo từ từng process thay vì trừ hai wall clocks không đồng bộ. Tracing sampling có thể thiếu retries; proxy có thể log một downstream record nhưng không có span cho mỗi attempt. Nếu cần attempt-level bằng chứng, đọc attempt counters/Envoy debug stats **với quyền và thời gian giới hạn**, không mặc định log thường đủ.

### 12.3. Idempotency và cancellation trong postmortem

Nếu retry một POST tạo đơn hàng:

~~~text
Request key: order-20261208-42
Attempt #1: DB commit xong nhưng response timeout
Attempt #2: backend khác cũng nhận request
Caller: final response thành công
~~~

Nếu server không có **idempotency key/dedup transaction**, một logical user action có thể tạo 2 orders. Sidecar retry không tự làm POST trở thành idempotent. Đội sản phẩm/DB cần xác minh commit history, unique constraints và event dedup; ops không chỉ tăng perTryTimeout rồi nói đã xử lý rủi ro ghi trùng.

## 13. Phép thử an toàn từ đúng workload

### 13.1. Thứ tự quan sát ít tác động

1. Đọc metrics/log hiện có ở gateway/outbound proxy/app.
2. Đọc policy và effective proxy config.
3. Chạy **một request read-only** tới endpoint thử được phép, nếu thực sự cần tái hiện.
4. So request ID và thời gian ở các hops.
5. Nếu nghi lỗi TCP/TLS, quan sát socket/capture theo phê duyệt; không tạo flood để ép breaker.

**Không tạo fault injection, tắt sidecar, nâng retry nhiều lần hoặc gửi tải cao lên payment/checkout production** để “thấy circuit breaker mở”.

### 13.2. Curl từ Pod trong cùng context (khi được phép)

Giả sử Pod đã có `curl`, container app tên `frontend`:

~~~bash
kubectl exec -n shop frontend-abc-example -c frontend -- curl -sS \
  --connect-timeout 3 --max-time 5 \
  -o /dev/null \
  -w 'remote=%{remote_ip} http=%{http_code} connect=%{time_connect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'http://api.shop.svc.cluster.local:8080/v1/health'
~~~

- `-o /dev/null` không ghi body xuống file, nhưng vẫn tạo request/tải server.
- `time_connect`, `time_starttransfer`, `time_total` là **các mốc tính từ đầu transfer**, không phải thời gian riêng lẻ của từng giai đoạn.
- `http=000` là không có HTTP response hợp lệ theo kết quả curl, không phải HTTP status 000 do server trả.
- Request `curl` có method/headers/auth, connection pool, proxy config khác SDK của app; **kết quả này là đối chứng, không mặc định mô phỏng production**.
- `kubectl exec` tạo process mới trong container; image distroless có thể không có curl. Không tự cài tools/restart Pod.

### 13.3. Gọi DNS vs TCP vs HTTP

~~~bash
# Nếu Pod có getent:
kubectl exec -n shop frontend-abc-example -c frontend -- \
  getent hosts api.shop.svc.cluster.local
~~~

DNS pass chưa chứng minh kết nối đến endpoint/port. Trong mTLS strict mode, thử direct TCP/TLS đến PodIP ngoài mesh có thể thất bại **đúng security policy**, không chứng minh mesh path lỗi. Phải đo cùng ingress/egress interception path và service port mà workload sử dụng.

### 13.4. grpcurl và streaming

Nếu có `grpcurl` trong môi trường đã cho phép, chỉ dùng read-only method có quyền, đúng authority, TLS/mTLS, token policy và deadline. Đọc `grpc-status`/trailers, method/service name và HTTP/2 errors. Đừng thử reflection/streaming nặng nếu service không cho phép. Một gRPC stream chờ data có thể chịu stream idle timer khác request timeout unary.

### 13.5. Không nhầm host/Pod proxy context

Với Istio sidecar, `kubectl exec -c frontend -- curl` từ Pod có thể bị traffic interception và đi outbound proxy (nếu đúng cấu hình). Một `curl` chạy trên node host, Pod `hostNetwork` hoặc Pod không inject có thể **bypass** hành vi đó. Nếu host curl PASS và app Pod FAIL, ưu tiên route/policy/proxy/ngữ cảnh, không kết luận backend hỏng ngay.

## 14. Bộ lệnh đọc-only ở Kubernetes/Istio

### 14.1. Kiểm tra scope của request và policy

~~~bash
kubectl config current-context
kubectl get pods,svc -n shop -o wide
kubectl get endpointslices -n shop
kubectl get virtualservice,destinationrule -n shop
kubectl get virtualservice api-route -n shop -o yaml
kubectl get destinationrule api-traffic -n shop -o yaml
~~~

Tên resource là giả định. `-o yaml` có thể chứa metadata/topology nhạy cảm. Đối với Pod bị lỗi và backend:

~~~bash
kubectl describe pod frontend-abc-example -n shop
kubectl describe pod api-abc-example -n shop
~~~

Tìm container `istio-proxy` nếu sidecar mode, labels/subsets, app readiness, backend endpoints, status/restarts, mTLS certificates/cert rotation events và cấu hình service port. Ở ambient mode, kiểm tra ztunnel/waypoint associations theo công cụ vận hành phù hợp.

### 14.2. Nếu istioctl được cấp quyền và cùng version tương thích

~~~bash
istioctl proxy-status
istioctl proxy-config routes frontend-abc-example -n shop
istioctl proxy-config clusters frontend-abc-example -n shop
istioctl proxy-config endpoints frontend-abc-example -n shop
istioctl proxy-config listeners frontend-abc-example -n shop
~~~

Các lệnh có thể trả output rất lớn hoặc khác theo phiên bản; cần lọc đúng host/route/cluster. `SYNCED` trong status không chứng minh timeout/retry policy thật match một request cụ thể. So effective route timeout/retries, cluster breaker thresholds, endpoint health và proxy revision.

### 14.3. Khi phải xem metrics/admin Envoy

Envoy có stats admin interface, nhưng **không mở admin port/port-forward ra ngoài nếu chưa được phê duyệt**. Ưu tiên Prometheus/Grafana/structured proxy access logs có RBAC. Nếu nhờ mesh operator truy vấn stats, chỉ yêu cầu nhóm metric liên quan:

~~~text
upstream_rq_retry / upstream_rq_timeout
upstream_rq_pending_active / upstream_rq_pending_overflow
upstream_rq_active
upstream_cx_active / upstream_cx_connect_fail / upstream_cx_overflow
outlier_detection.ejections_active / ejections_total
response_flags and response_code_details per route/cluster
~~~

Không mặc định tất cả fields có trong một phiên bản. Một metric bị thiếu có thể do stats filter/scrape config; ghi `not observed`, không viết `zero`.

### 14.4. Khi nghi upstream transport chứ không phải breaker

Chỉ khi `UF`/reset/connection failures có bằng chứng:

- DNS/EDS và Pod/EndpointSlice IP:port.
- TCP SYN/SYN-ACK/RST từ đúng source Pod/proxy tới đúng endpoint.
- CNI NetworkPolicy, host firewall, mTLS/SDS trust.
- Socket backlog, accept queue, CPU/GC, keepalive stale connections.
- HTTP/2 GOAWAY/RST_STREAM và max concurrent streams.

Nếu `UO`/pending overflow tăng rõ trong khi TCP connect bình thường và app worker queue dài, điều tra capacity/pool/budget trước; thay DNS/route/MTU không dựa trên evidence sẽ chỉ tạo thay đổi không cần thiết.

## 15. Quy trình 12 bước chẩn đoán hoàn chỉnh

1. **Định nghĩa request**: caller, FQDN/route/path, method, request ID, deadline, Pod và thời gian.
2. **Vẽ hops**: gateway, app, outbound proxy, inbound proxy, upstream app, DB và ambient/waypoint nếu có.
3. **Ghi outcome caller**: final HTTP/gRPC status, duration và client cancellation.
4. **Xác minh route hiệu lực**: VirtualService/DestinationRule/Gateway, listener/route/cluster/endpoints xDS tại đúng proxy.
5. **Lập bảng timers**: client overall, gateway, route, perTry, connect, idle/stream, app/DB.
6. **Đếm attempts**: retries thực, retries ở SDK/gateway/sidecar, request replayability và backoff.
7. **Đọc pool**: TCP connections, active HTTP requests/streams, pending queue và max concurrent retries.
8. **Đọc breaker/outlier**: overflow counters, endpoint ejection, healthy endpoints, readiness/EDS.
9. **Đọc backend capacity**: CPU per-core, cgroup throttling, worker queue, DB pool, GC, app errors.
10. **Đối chứng một biến**: cùng route/endpoint nhưng Pod/node/proxy khác, hoặc canary được duyệt.
11. **Ghép logs/trace/PCAP**: request ID, attempts, upstream endpoint, response flags/details và TCP state cùng timestamps.
12. **Đề xuất thay đổi hẹp và kiểm chứng**: owner/approval/rollback, đo lại final success, retry amplification, queue, p99, ejections và tải backend.

Báo cáo phải phân biệt **observed / hypothesis / not proven**. Nếu không có effective proxy config hoặc attempt-level telemetry, không tuyên bố chắc “đã retry hai lần” chỉ vì YAML có `attempts:2`.

## 16. Tình huống A — Per-try timeout che lỗi upstream khi final response là 200

**Bối cảnh giả định:**

~~~text
User deadline:             2500 ms
Gateway route timeout:     2200 ms
Outbound proxy route:      2000 ms
Per-try timeout:            600 ms
Retry budget:             tối đa 2 retries ngoài initial
API-A latency:              900 ms
API-B latency:              120 ms
~~~

**Quan sát:** User nhận HTTP 200 sau ~800–900 ms; backend API-A ghi request đến nhưng response muộn; proxy retry count tăng.

**Quy trình:**

1. Xác minh timer 600ms **trên effective outbound route**.
2. So route timeout 2000ms còn ngân sách đủ sau attempt #1 và backoff không.
3. Trace/log cho attempt #1 tới API-A timeout, attempt #2 tới API-B success.
4. Đọc API-A app logs/DB: attempt #1 có xử lý/commit sau T=600ms không?
5. So downstream p99, upstream attempt errors, retry rate và tổng tải API.

**Kết luận:** Final HTTP 200 không có nghĩa attempt đầu thành công. Per-try timeout có thể **che tail latency** bằng retry nhưng tăng tải; với writes có rủi ro duplicate. Không tăng retries ngay; điều tra nguyên nhân tail latency và idempotency.

## 17. Tình huống B — Client deadline hết trước timeout của mesh

**Bối cảnh:** gRPC client đặt deadline 1s; frontend sidecar route timeout 3s; backend xử lý 1,4s. Client trả `DEADLINE_EXCEEDED` nhưng backend app ghi kết quả thành công.

**Các phép đo cần ghép:**

- Client deadline và thời điểm cancel, có metadata `grpc-timeout` không.
- Proxy route/per-try timeout, downstream connection termination flags.
- Backend method/DB commit timestamp và có nhận cancellation signal không.
- SDK có retry khi caller thấy deadline exceeded không; có idempotency key không.
- Gateway timeout có thể ngắn hơn hoặc dài hơn cả client deadline.

**Kết luận:** Đây là mismatch **deadline ownership**. Tăng route timeout 3s thành 6s không kéo dài client deadline 1s. Phải điều chỉnh ngân sách end-to-end hoặc tối ưu backend theo SLA, kiểm tra cancellation propagation.

## 18. Tình huống C — Retry nhiều tầng khuếch đại tải backend

**Bối cảnh:** Client SDK có tối đa 2 attempts, ingress gateway tối đa 3 attempts, outbound sidecar tối đa 3 attempts; backend đang overload trả 503.

~~~text
Logical user request
  Client SDK:       2 attempts
    Ingress:        3 attempts / SDK attempt
      Sidecar:      3 attempts / ingress attempt
Worst-case bound:   2 × 3 × 3 = 18 backend attempts
~~~

Con số 18 là **upper bound có điều kiện**, không phải mọi request đều tạo 18 attempts: timers, retry conditions, budgets/cancellation và short-circuit có thể làm ít hơn.

**Cách phân tích:** Đếm logical request IDs ở ingress, retries ở SDK/gateway/sidecar, upstream attempt RPS và backend 503/CPU/DB queue. So thời điểm retry counters và pending overflow bắt đầu tăng. Đọc retryOn, per-try deadlines, backoff/jitter và safe replay. Không dùng traffic flood để tái hiện production.

**Kết luận:** Retry có thể cải thiện transient errors nhưng tạo vòng lặp **slow → retry → more load → slower**. Chọn một tầng làm retry owner khi hợp lý, áp retry budgets và bảo vệ backend; đừng tăng retries ở mọi proxy.

## 19. Tình huống D — HTTP 503/UO do pending queue overflow

**Bối cảnh:** outbound Envoy trả HTTP 503, response flag `UO`. `upstream_rq_pending_overflow` tăng đúng giờ cao điểm; API CPU/DB pool/worker queue đều bão hòa.

**Chứng cứ cần có:**

1. `UO`/response details là **proxy-local overflow**, không phải app tự gửi 503.
2. `pending_active`/`pending_overflow` và `rq_active` tăng cùng thời điểm.
3. `maxConnections`/pending/active thresholds hiệu lực được đọc từ cluster của proxy.
4. Backend service latency cao và concurrency/DB queue vượt capacity.
5. Retry attempts tăng có thể là nguồn tải thêm.

**Kết luận:** Breaker threshold đang bảo vệ tài nguyên. Tăng `http1MaxPendingRequests` có thể làm 503 giảm tạm thời nhưng queue delay/p99/timeout tăng; tăng `maxConnections` có thể chỉ chuyển bottleneck sang app. Ưu tiên phân tích capacity/overload, không đổi DNS/MTU khi không có dấu hiệu L3/L4.

## 20. Tình huống E — HTTP/2 nhiều streams trên ít TCP connections

**Bối cảnh:** Proxy có 6 TCP connections nhưng 400 HTTP/2 requests đang active, p99 tăng.

**Phân tích:** HTTP/2 multiplex không đòi một TCP connection mỗi request. Cần xem `http2MaxRequests`, peer `MAX_CONCURRENT_STREAMS`, `upstream_rq_pending_active`, HTTP/2 flow control, GOAWAY/RST_STREAM, backend worker queue và DB pool. Nếu connections ít mà pending thấp và backend CPU bão hòa, tăng maxConnections có thể không có ích.

**Kết luận:** Số TCP connections không phản ánh trực tiếp HTTP concurrency. Phải đo **active streams, pending queue, request latency, backend capacity** rồi mới quyết định pool tuning.

## 21. Tình huống F — Max requests per connection thấp gây churn

**Bối cảnh:** `maxRequestsPerConnection` đặt quá nhỏ; metrics cho thấy upstream connections mở/đóng liên tục, TLS handshakes và TIME_WAIT tăng; `pending_overflow` không nhiều.

**Điều tra:** Đọc effective maxRequestsPerConnection/idle/max duration, connection creation/close rates, request count per connection, HTTP/1.1 keepalive vs HTTP/2 GOAWAY, TLS CPU và source-port/conntrack pressure. Không mặc định mọi reset do mất packet; proxy có thể chủ động drain.

**Kết luận:** Connection churn có thể làm tăng latency mà không phải network bandwidth limit. Tuning cần test canary và theo dõi connection reuse/CPU/response errors.

## 22. Tình huống G — Outlier eject một endpoint làm phần còn lại quá tải

**Bối cảnh:** API có endpoints A, B, C; B trả 5xx liên tiếp và bị eject ở một số proxies. A/C bắt đầu nhận thêm tải, CPU/queue tăng; sau đó proxy trả thêm 503.

**Các câu hỏi:**

- `ejections_active` tại proxy nào và từ thời điểm nào?
- Endpoint B bị eject vì consecutive 5xx, connect failure hay health signal khác?
- A/C có capacity dự phòng không, hay đột ngột bão hòa?
- `UH`/no healthy upstream, `UO`/pool overflow hay app A/C tự trả 503?
- Kubernetes readiness có thay không? Passive Envoy ejection không bắt buộc đổi Pod Ready.

**Kết luận:** Outlier detection có thể bảo vệ khỏi endpoint xấu nhưng **dồn tải sang endpoints còn lại**. Không tắt ejection hoặc tăng baseEjectionTime tùy tiện; điều tra API-B và toàn cụm capacity.

## 23. Tình huống H — `No healthy upstream` trong khi Pods Ready

**Bối cảnh:** Kubernetes Service có EndpointSlices Ready, nhưng một sidecar báo `UH`/no healthy upstream.

**Khả năng:**

- Envoy EDS chưa nhận endpoint mới, bị config rejected/warming.
- Endpoints bị eject theo quan sát của sidecar đó.
- DestinationRule subset labels không match endpoint.
- Route/cluster/port không phải Service mong đợi.
- Endpoint snapshot đang đọc không trùng thời gian khi lỗi.

**Chẩn đoán:** Đối chiếu `istioctl proxy-config routes/clusters/endpoints` đúng proxy, `kubectl get endpointslices`, Pod labels/subsets, outlier stats và xDS status. Không tự restart sidecar hay xóa Kubernetes Service trước khi biết nguyên nhân không có healthy endpoints.

## 24. Tình huống I — Stale keepalive connection bị reset

**Bối cảnh:** Envoy tái sử dụng upstream keepalive sau lúc rảnh. Backend/LB có idle timeout ngắn hơn, đóng connection; request đầu tiên sau idle gặp reset `UC`, retry dùng connection mới và thành công.

**Kiểm chứng:**

1. TCP capture hoặc backend/LB logs cho thấy close/RST vào lúc tái sử dụng connection.
2. So Envoy pool idle/max duration, server/LB idle timeout và keepalive policy.
3. Phân biệt connection age với request age: connection cũ 2 phút không nghĩa request đã chờ 2 phút.
4. Đếm connection churn, resets, attempt retries, TCP connect failures và thời gian idle.
5. Kiểm tra safe retry/idempotency nếu write request được retry sau reset.

**Kết luận:** Đây có thể là **idle timeout mismatch**, không phải mạng bị packet loss liên tục. Cần phối hợp timeout/keepalive ownership giữa app, Envoy, LB và upstream.

## 25. Tình huống J — gRPC stream bị ngắt vì idle timeout

**Bối cảnh:** Một gRPC bidirectional stream kéo dài 20 phút nhưng không truyền message trong 5 phút. Proxy cắt stream dù client overall deadline dài hơn.

**Cần phân biệt:**

- `streamIdleTimeout`, route timeout, max stream duration và connection idle timeout.
- HTTP/2 PING/keepalive có được proxy tính là hoạt động cho **stream** timer hay chỉ **connection** timer không.
- gRPC server có chủ động gửi message/heartbeat đúng design không.
- Client nhận `grpc-status` nào, có `RST_STREAM`/GOAWAY không.
- Khi stream tái lập có checkpoint/resume/idempotency không.

**Kết luận:** Đây có thể là stream-idle semantics, không sửa được bằng cách tăng `perTryTimeout` cho unary RPC. Retry nguyên stream không có resume protocol có thể lặp/mất dữ liệu.

## 26. Tình huống K — VirtualService đã apply nhưng request không match

**Bối cảnh:** `VirtualService api-route` cấu hình retries cho URI `/v1/`, nhưng app gọi `/checkout` hoặc dùng `:authority` khác. Request không được retry dù upstream trả 503.

**Quy trình:** So actual hostname/HTTP Host, SNI, path, port, gateway context với route match/order. Đọc `istioctl proxy-config routes` và proxy revision, kiểm tra DestinationRule host/port/subsets, log selected cluster. Nếu checkout là POST không idempotent, không retry có thể là chính sách cố ý.

**Kết luận:** YAML tồn tại ≠ request match. Không bật retry rộng cho mọi URL khi chưa phân loại business safety.

## 27. Tình huống L — mTLS handshake failure bị nhầm là breaker

**Bối cảnh:** Caller thấy 503, outbound proxy có `UF` và upstream connect failures tăng; `upstream_rq_pending_overflow` và `upstream_cx_overflow` không tăng. Sau cert rotation, một số sidecars fail mTLS identity verification.

**Chẩn đoán:** Đối chiếu TCP handshake, Envoy SDS/cert/trust logs, SPIFFE identities/SAN, DestinationRule TLS mode và PeerAuthentication nếu dùng Istio. Xác nhận có TCP SYN/SYN-ACK nhưng TLS alert/failure; xem selected upstream endpoints, revision và cert lifetime.

**Kết luận:** 503 do **upstream mTLS connection failure** có thể giống 503 breaker ở client nhưng không cùng nguyên nhân. Không dùng `curl -k` hoặc tắt mTLS production để “sửa nhanh”.

## 28. Tình huống M — Ingress gateway 504 dù backend ghi 200

**Bối cảnh:** Gateway timeout 800ms, frontend sidecar timeout 3s, API xử lý 1,2s. User nhận 504; API logs ghi HTTP 200.

**Phân tích:** Gateway đã trả local timeout trước khi API hoàn tất. Xác định gateway request ID, effective timeout/flag, client deadline, frontend proxy timeline, app commit và khả năng cancellation. API gửi response trễ không làm gateway hồi phục request đã đóng.

**Kết luận:** Timer hết đầu tiên trên đường đi có thể quyết định final response. Không tăng app timeout 3s nếu ingress chỉ đợi 800ms; phải đồng bộ deadline budget với SLA và tối ưu service time.

## 29. Tình huống N — HTTP 429 bị retry, quota càng nghẽn

**Bối cảnh:** Gateway trả 429 do per-client rate limit. SDK retry ngay, không jitter và không tôn trọng `Retry-After`; RPS/attempts tăng, proxy pending/connection pressure xuất hiện.

**Cần đo:** nguồn phát 429, quota window/key, SDK có retry 429 thực không, actual backoff/budget, retry counters ở các tầng, final success/p99 và impact lên other tenants. Không mặc định default Istio retryOn luôn bao gồm 429.

**Kết luận:** Rate limiting thường là tín hiệu **giảm tốc**, không phải retry ngay. Tăng maxConnections sẽ không sửa quota. Điều chỉnh retry ownership, backoff/jitter, circuit/proxy budgets theo team vận hành.

## 30. Tình huống O — Transport/CNI lỗi tạo UF, không phải overflow

**Bối cảnh:** Sidecar outbound không kết nối được Pod upstream `10.244.8.19:8080` sau thay đổi CNI/NetworkPolicy. Proxy ghi `UF`, breaker overflow counters không tăng.

**Thu bằng chứng:**

- EDS endpoint IP/port có đúng Pod đang Ready/Service targetPort không?
- TCP SYN rời caller Pod, qua node/CNI và đến upstream node/Pod không?
- Có RST/refused, SYN timeout hay TLS handshake error? Những lỗi này khác nhau.
- NetworkPolicy, node route, overlay/CNI, host firewall, backend listener/accept backlog.
- Đối chứng endpoint cùng node với endpoint khác node, đúng method/time window.
- Capture completeness, offload và return route trước khi quy một device drop.

**Kết luận:** `UF` hỗ trợ nhánh transport/connection, không tự đồng nghĩa circuit breaker overflow. Tăng `maxConnections` hay `maxRetries` không sửa một đường TCP không tới upstream.

## 31. Ma trận quyết định theo các dấu hiệu

| Quan sát với đúng request/hop/time | Điều ưu tiên kiểm tra | Chưa thể kết luận |
| --- | --- | --- |
| Final 200 nhưng upstream retries/timeouts tăng | Retry masking, backend tail latency, app capacity | Không có lỗi upstream |
| Per-try timeout dài hơn route timeout | Deadline budget/preference | Per-try timer chắc chắn đã fire |
| Client deadline 1s, proxy route 3s | Caller timeout/cancellation | Mesh bỏ qua 3s |
| `upstream_rq_pending_overflow` tăng | Pending queue breaker/upstream saturation | DNS lỗi |
| `upstream_cx_overflow` tăng | Connection pool threshold/churn | Phải tăng maxConnections |
| `upstream_rq_retry_overflow` tăng | Outstanding retries threshold/budget | Retry attempts per request bằng maxRetries |
| Nhiều H2 streams, ít TCP connections | HTTP/2 active streams/peer limit | Connection count là concurrency |
| Ejections active tăng, remaining endpoints nghẽn | Outlier detection và capacity/health | Ejected Pod đều đã chết |
| `UH` trong khi Kubernetes Ready | Proxy EDS/health/ejection/subsets | Kubernetes readiness sai |
| `UF` và TLS errors nhưng không overflow | mTLS/identity/transport | Breaker đã mở |
| Backend trả HTTP 503, Envoy forward | App overload/maintenance | Envoy local overflow |
| Gateway HTTP 504, app phản hồi muộn | Gateway route/client deadline | App không xử lý gì |
| `UC` sau idle, retry thành công | Stale upstream connection/idle mismatch | Mạng mất packet liên tục |
| gRPC stream idle rồi reset | Stream idle/HTTP2/client deadline | Per-try timeout unary |
| SDK + gateway + sidecar đều retry | Retry amplification, ownership | Mọi request đạt worst-case attempts |
| VirtualService áp nhưng proxy không retry | Host/URI/port match, xDS, body replayability | Istio chắc chắn lỗi |
| HTTP 429 và retries đồng loạt | Rate-limit/SDK retry behavior | Thêm connection sẽ vượt quota |
| Counters Envoy giảm sau rollout | Proxy restart/series reset | Lỗi đã hết |
| Client cURL qua node PASS, Pod mesh FAIL | Pod context/mesh interception/policy/mTLS | Backend hoàn toàn khỏe |
| `istio_requests_total` source + destination cao hơn app RPS | Reporter double-count/attempt differences | User thực gửi nhiều requests |

## 32. Hai walkthrough: đọc cùng một symptom theo hai nguyên nhân khác nhau

### 32.1. Walkthrough 1 — 503 do breaker overflow, không phải upstream app

**Bối cảnh giả định:**

~~~text
10:01:00  Incoming: 200 req/s vào frontend
10:01:10  Backend API p99: 120ms -> 1600ms
10:01:12  Envoy upstream_rq_pending_active tăng mạnh
10:01:14  Envoy upstream_rq_pending_overflow bắt đầu tăng
10:01:14  Envoy local HTTP 503, response flag UO
10:01:15  Caller retries tăng, backend attempts tăng
10:01:16  API worker queue và DB pool vẫn gần ngưỡng
~~~

**Bước đối chiếu:**

1. Xác định proxy outbound cụ thể phát `UO`, route/cluster và thời điểm.
2. Kiểm tra DestinationRule/Envoy cluster thresholds (connection, pending, active).
3. Xem backend processing rate, worker queue, DB pool và CPU cùng cửa sổ.
4. So initial logical incoming rate với total upstream attempts: có retry amplification không?
5. Xác minh API app **không nhận một số requests** đã bị proxy overflow; không thể đổ mọi 503 cho app.
6. Dùng canary/đổi cấu hình hẹp sau approval nếu cần; theo dõi final success, p99, retry count, queue, backend resource.

**Kết luận dự kiến:** Proxy breaker là nơi trả lỗi, nhưng **backend saturation và retries có thể là nguyên nhân nền**. Tăng pending queue không tăng capacity; nếu p99 đã vượt client deadline, tăng queue có thể làm user experience tệ hơn.

### 32.2. Walkthrough 2 — 503 do no healthy upstream sau outlier ejection

**Bối cảnh giả định:**

~~~text
10:11:00  API pods: A, B, C đều Ready=True ở Kubernetes
10:11:05  API-B trả 5xx nhiều
10:11:10  Outlier detector của một proxy eject B
10:11:12  API-A/C tăng tải, bắt đầu 5xx
10:11:20  Cluster healthy endpoints giảm; proxy trả UH/503
10:11:25  Một proxy khác vẫn thấy B, output không giống proxy đầu
~~~

**Bước đối chiếu:**

1. So Pod Ready/EndpointSlice với **Envoy endpoints health** ở **đúng proxy**.
2. Đọc outlier active/total ejections và loại lỗi khiến eject.
3. Kiểm tra `maxEjectionPercent`, consecutive errors, base ejection, min host semantics và config runtime.
4. Đọc API-B app logs/CPU/DB queue, phân biệt lỗi ứng dụng thật và TCP/TLS local failure.
5. Kiểm tra các proxies khác có cùng observation không; ejection state có thể cục bộ.
6. Theo dõi tải chuyển sang A/C; 503 sau đó có thể là UH hoặc UO, **không phải cùng một nguyên nhân**.

**Kết luận dự kiến:** Một lỗi ứng dụng/endpoint có thể kích hoạt outlier ejection rồi làm thiếu capacity. Không sửa bằng tắt toàn bộ outlier detection; cần root cause API-B, capacity redundancy, ejection policy và staged recovery.

## 33. Mẫu biên bản sự cố timeout, retries, pool và circuit breaker

Tất cả dữ liệu trong mẫu là **giả định**, không phải một kết quả đo thực:

~~~yaml
incident_id: NET-MESH-20261208-006
lesson: "Đối chiếu timeout, retry, giới hạn kết nối và circuit breaker"
status: investigating
window:
  from: "2026-12-08T10:20:00+07:00"
  to: "2026-12-08T10:22:00+07:00"
  clock_offset: "chưa đối chiếu pod/proxy/node"
scope:
  kubernetes_context: "cluster-example; phải xác minh thật"
  namespace: shop
  source_workload: frontend
  source_pod: frontend-abc-example
  source_proxy_instance: "chưa xác minh"
  destination_workload: api
  destination_service: api.shop.svc.cluster.local
  destination_port: 8080
  mesh: "Istio sidecar; ví dụ"
  istio_envoy_version: "chưa xác minh"
  control_plane_revision: "chưa xác minh"
request:
  request_id: "req-42; minh họa"
  trace_id: "chưa có"
  protocol: "HTTP/2 (giả định)"
  method: GET
  path: /v1/health
  hostname: api.shop.svc.cluster.local
  destination_ip: "10.244.8.19; ví dụ"
  caller_deadline_ms: 2500
  user_final_status: 200
  user_latency_ms: 1080
routing:
  virtualservice: "api-route"
  destinationrule: "api-traffic"
  route_match: "FQDN/path/port cần đọc effective Envoy"
  selected_upstream_cluster: "chưa xác minh"
  gateway_and_proxy_hops: "cần vẽ toàn bộ"
effective_timeouts:
  gateway_timeout_ms: "chưa xác minh"
  route_timeout_ms: "chưa đọc config hiệu lực"
  per_try_timeout_ms: "chưa đọc config hiệu lực"
  connect_timeout_ms: "chưa đọc config hiệu lực"
  stream_idle_timeout_ms: "chưa xác minh"
  app_db_timeout_ms: "chưa xác minh"
retries:
  retry_configured_attempts: 2
  retry_on: "cần đọc policy thật"
  observed_upstream_attempt_count: "chưa có attempt-level logs"
  observed_attempt_endpoints: "chưa xác minh"
  client_sdk_retries: "chưa xác minh"
  ingress_gateway_retries: "chưa xác minh"
  outbound_proxy_retries: "chưa xác minh"
  idempotency_and_replay_safety: "GET read-only giả định"
pools:
  protocol: "HTTP/2; phải xác minh"
  max_connections: "cần đọc effective cluster"
  max_pending: "cần đọc effective cluster"
  max_active_requests: "cần đọc effective cluster"
  max_concurrent_retries: "cần đọc effective cluster"
  connections_active_delta: "chưa có"
  pending_active_and_overflow: "chưa có"
  active_requests: "chưa có"
breaker_and_health:
  response_flags: "chưa trích từ proxy log"
  response_code_details: "chưa có"
  outlier_ejections_active: "chưa có"
  endpoint_health_status: "chưa đối chiếu EDS và readiness"
  application_cpu_worker_db_queue: "chưa có metrics đồng thời"
network:
  dns_and_route: "chưa xác minh"
  tcp_connect_and_reset: "chưa có capture"
  mtls_sds_certificate: "chưa xác minh"
  node_cni_firewall: "chưa có chứng cứ cần kiểm tra"
observed:
  - "User sees HTTP 200 with high latency; hypothetical"
hypotheses:
  - "Một upstream attempt timeout trước khi proxy retry"
  - "Backend tail latency làm tăng retries và pending queue"
not_proven:
  - "Chưa xác minh route/per-try timeout hiệu lực"
  - "Chưa chứng minh active circuit breaker overflow"
  - "Chưa loại trừ client SDK hoặc gateway retries"
next_tests:
  - "Ghép request ID giữa ingress, outbound proxy và API"
  - "Đọc Envoy route/cluster/EDS và active ejection state"
  - "Tính rate retries/overflows cùng p99, backend queue"
  - "Canary read-only cùng endpoint khi owner đồng ý"
changes_made: "Không đổi timeout, retries, breaker, mTLS hoặc network"
rollback_plan: "chỉ lập khi đã xác định change cụ thể"
owner: "mesh platform + frontend/API service owners + SRE"
security:
  scrub_tokens_and_traces: true
  raw_log_and_pcap_access: "theo RBAC/retention của tổ chức"
~~~

Mẫu cố ý điền nhiều trường `chưa xác minh` để nhắc rằng **không được biến giả định thành dữ kiện**. Với incident thực, phải bổ sung source timestamps, tool/version, query filters, counters trước/sau trong cùng cửa sổ, policy revision và cách tái hiện.

## 34. Bài tập và đáp án định hướng

### Bài A — Một logical request, bao nhiêu attempts?

**Đề:** Proxy được cấu hình `attempts:2` trong Istio VirtualService. Một request ban đầu bị connect-failure, lần retry thứ nhất timeout, lần retry thứ hai thành công. Có bao nhiêu upstream attempts tối đa theo ví dụ?

**Đáp án:** Tối đa **3** (initial + 2 retries) nếu retryOn/per-try/overall budget cho phép. Phải kiểm tra actual logs và effective config; không tự suy vì YAML có thể không match.

### Bài B — Retry có tạo TCP mới?

**Đề:** `upstream_rq_retry` tăng 100 nhưng số SYN trong capture chỉ tăng 10. Có mâu thuẫn không?

**Đáp án:** Không. Retry attempt có thể tái sử dụng TCP/HTTP2 connection pool. Requests/streams khác TCP connections.

### Bài C — Per-try và route timeout

**Đề:** Route timeout 1200ms, perTryTimeout 900ms, attempts=2. Có đảm bảo 3 attempts không?

**Đáp án:** Không. Backoff, queue/connect, deadline và conditions có thể chỉ cho một hoặc hai attempts. Route budget 1200ms có thể hết trong retry thứ hai.

### Bài D — Client deadline ngắn hơn mesh

**Đề:** gRPC client deadline 800ms, mesh route 3s, backend 1,2s. Caller nhận gì?

**Đáp án:** Caller có thể nhận `DEADLINE_EXCEEDED` dù backend ghi success muộn. Cần xem cancellation/deadline propagation; tăng mesh route timeout không sửa client 800ms.

### Bài E — Worst-case khuếch đại

**Đề:** Client tối đa 2 attempts, gateway 2 attempts mỗi request, sidecar 3 attempts mỗi gateway attempt. Upper bound backend attempts cho một logical action?

**Đáp án:** `2 × 2 × 3 = 12` attempts, với điều kiện mọi lớp đều retry và không bị budget/cancellation cắt sớm.

### Bài F — 503/UO có chứng minh app trả 503?

**Đề:** Proxy log có HTTP 503 và flag `UO`, `upstream_rq_pending_overflow` tăng. Có chắc backend app trả 503?

**Đáp án:** Không. `UO` hỗ trợ local proxy circuit-breaking/overflow; đối chiếu app access logs, proxy response details và pool counters.

### Bài G — HTTP2 requests và TCP connections

**Đề:** Có 120 active HTTP/2 requests nhưng 3 upstream TCP connections. Pool có sai không?

**Đáp án:** Không nhất thiết. HTTP/2 multiplex cho phép nhiều streams/connection. Đọc max active requests, peer concurrent stream limit, pending queue và CPU/DB backend.

### Bài H — Max concurrent retries khác attempts

**Đề:** DestinationRule `maxRetries: 50`, VirtualService `attempts:2`. Có cho một request retry 50 lần không?

**Đáp án:** Không. `maxRetries` ở connection pool liên quan outstanding/concurrent retries, còn `attempts` giới hạn retries của một request theo route.

### Bài I — Pending queue overflow

**Đề:** Pending queue/overflow tăng, backend DB pool saturated. Có nên tăng pending limit gấp 10?

**Đáp án:** Không tự động. Queue lớn có thể tăng p99 và timeout, không tăng service capacity. Đo backend worker/DB capacity, arrival rate, retry budgets và SLA trước.

### Bài J — Outlier ejection vs Kubernetes readiness

**Đề:** Kubernetes Pods Ready nhưng Envoy ejected một endpoint. Có mâu thuẫn?

**Đáp án:** Không. Kubernetes readiness và Envoy passive outlier detection có cơ chế/scope khác. Đọc EDS/health/ejections tại proxy cụ thể và app logs.

### Bài K — No healthy upstream

**Đề:** Proxy có `UH` nhưng `kubectl get endpointslices` hiện có healthy endpoints. Nhánh điều tra đầu?

**Đáp án:** Effective cluster/EDS/subset/route, outlier ejection, xDS sync/revision và timestamps; không xóa Kubernetes Service.

### Bài L — 503 từ backend

**Đề:** API access log cho thấy đã trả HTTP 503; proxy chuyển tiếp code 503 không có overflow flag. Có chắc circuit breaker đã mở?

**Đáp án:** Không. Đây có thể là app maintenance/overload hoặc business error. Cần app capacity/log và proxy response source/flags.

### Bài M — Stale keepalive

**Đề:** Request đầu sau 60s idle bị reset, retry sau đó thành công. Ưu tiên tìm gì?

**Đáp án:** Idle timeout/close behavior của upstream LB/server, Envoy pool reuse, connection reset timing và safe retry; không tự suy DNS hoặc MTU.

### Bài N — Retry non-idempotent

**Đề:** POST thanh toán timeout nhưng DB đã commit, proxy retry POST một lần. Điều gì có thể xảy ra?

**Đáp án:** Duplicate side effect nếu không có idempotency key/dedup/transaction isolation. Timeout không chứng minh attempt đầu chưa commit.

### Bài O — gRPC stream idle

**Đề:** gRPC stream có deadline 1h nhưng bị cắt sau 5 phút không có messages. Nên tăng perTryTimeout unary?

**Đáp án:** Chưa. Kiểm tra stream idle/max stream duration, HTTP/2 keepalive, app heartbeat và gRPC resume semantics.

### Bài P — Gateway 504, backend 200

**Đề:** Gateway timeout 1s, backend trả 200 sau 2s. Có thể báo người dùng đã thành công vì backend ghi 200?

**Đáp án:** Không. Caller đã nhận 504 ở 1s; cần kiểm tra backend side effect/commit và deadline propagation. Final user outcome khác app completion.

### Bài Q — Route match

**Đề:** VirtualService có retries cho `/v1/` nhưng request là `/checkout`. Retry count không tăng. Mesh hỏng?

**Đáp án:** Chưa. Request không match route minh họa. Đọc effective route theo Host/:authority, path và proxy revision; route checkout có thể cố ý không retry.

### Bài R — Circuit breaker khi không có network loss

**Đề:** TCP handshake thành công, nhưng proxy có `UO` và HTTP 503. Có cần chỉnh route Linux?

**Đáp án:** Không có bằng chứng. Ưu tiên connection/pending/active breaker thresholds, backend saturation/queue và retry amplification.

### Bài S — Rate limit 429

**Đề:** SDK retry HTTP 429 ngay, làm tăng request rate. Có nên tăng Envoy maxConnections?

**Đáp án:** Không tự động. 429 là dấu hiệu quota; kiểm tra nguồn 429, backoff/jitter/Retry-After nếu được hỗ trợ, phân loại retry owner và tránh thundering herd.

### Bài T — Metrics source/destination

**Đề:** Dashboard cộng `istio_requests_total` với reporter source và destination, ra gấp đôi app RPS. Người dùng có thật gửi gấp đôi không?

**Đáp án:** Không thể kết luận. Metrics được ghi tại nhiều reporters/hops; phải định nghĩa denominator và phân tách attempts, downstream requests, backend processed requests.

### Bài U — mTLS vs overflow

**Đề:** HTTP 503, `UF` tăng và mTLS handshake errors xuất hiện, còn `pending_overflow` bằng 0. Lỗi ưu tiên điều tra là gì?

**Đáp án:** Upstream connection/TLS identity/trust/SDS/route/listener. Không suy circuit breaker khi chưa thấy overflow signal; không tắt mTLS để thử.

### Bài V — Đổi nhiều knobs cùng lúc

**Đề:** Khi 504 tăng, operator định tăng route timeout, attempts, maxConnections, maxPending và tắt outlier detection cùng lúc. Vì sao không nên?

**Đáp án:** Nhiều thay đổi phá khả năng xác định nguyên nhân, tăng tải/latency, mở rủi ro ghi trùng và giảm bảo vệ backend. Phải chọn một giả thuyết, canary, baseline và rollback, so client outcome/attempts/p99/queue.

## Checklist kiểm tra cuối buổi

1. Đã xác định **mesh type/version/mode, Pod/gateway/sidecar/waypoint và proxy thật xử lý request** chưa?
2. Có vẽ rõ **downstream logical request vs upstream attempts** của từng hop?
3. Có phân biệt TCP connections, HTTP/2 streams, pending và active requests?
4. Có xác định IP/port/hostname/SNI/route/cluster/endpoint của request theo **effective proxy config**?
5. Có ghi client deadline, gateway timeout, route timeout, perTryTimeout, connect/idle/stream timeout và app/DB timeout?
6. Có kiểm tra `VirtualService` thật sự match URI/headers/Host/port/gateway context không?
7. Có xem `DestinationRule` connectionPool thresholds/outlierDetection ở scope proxy/cluster cụ thể?
8. Có phân biệt `retries.attempts` là retries per request và `connectionPool.http.maxRetries` là concurrent retry threshold?
9. Có ghi retryOn, backoff, jitter, budget, multiple retry owners và idempotency của write operations?
10. Có theo dõi **final status + upstream attempt status** cùng p99, không chỉ downstream HTTP 200?
11. Có tách `UO` overflow, `UH` no healthy upstream, `UF` connection failure, `UT` timeout và backend 503?
12. Có xem `pending_active/overflow`, `rq_active`, `cx_active/overflow` và retry overflow theo delta cùng cửa sổ?
13. Có kiểm tra `outlier_detection.ejections_active`, endpoint health và Kubernetes readiness **riêng biệt**?
14. Có so proxy xDS sync và **effective listener/route/cluster/EDS** thay vì chỉ đọc YAML?
15. Có đọc application CPU/GC/worker/DB queue và backend processing time, không mặc định proxy là root cause?
16. Với gRPC, có xem `grpc-status`, deadlines, stream-idle và HTTP/2 reset/GOAWAY?
17. Có ghép request ID/trace ID/attempt/endpoints và timestamps của gateway, outbound/inbound proxy, app và DB?
18. Có nhớ source/destination reporters và retries làm **khác denominators** khi đọc metrics?
19. Nếu phải test, có dùng endpoint read-only, đúng workload/context, giới hạn traffic, không bypass mTLS/auth?
20. Trước khi đổi timeout/retry/pool/outlier, có **owner, approval, canary, baseline, rollback và metric đánh giá hậu thay đổi**?

## Ghi nhớ

**Timeout, retry, connection limit và circuit breaker có thể cùng xuất hiện trong một incident nhưng không phải một cơ chế.** Timeout quyết định khi nào dừng chờ; retry tạo thêm upstream attempts; pool limits giới hạn connections/pending/active requests; outlier detection loại endpoint dựa trên health; và app deadline có thể hết trước mesh. Để khoanh vùng đúng, hãy đo **logical requests và attempts riêng, deadline từng hop, effective route/cluster/endpoint config, Envoy response flags/details, queue/overflow/ejection metrics, backend CPU/DB capacity và request timeline**, phân biệt proxy-local reply với app response. Mỗi thay đổi nên nhắm một nguyên nhân đã có bằng chứng, được canary và có rollback; không tăng mọi timeout, retries hoặc pool limits theo phỏng đoán.
