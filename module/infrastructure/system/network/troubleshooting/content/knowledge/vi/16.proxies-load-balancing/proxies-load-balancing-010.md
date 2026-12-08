# Theo dõi drain kết nối khi thêm, bỏ hoặc triển khai lại backend

## 1. Bối cảnh và mục tiêu bài học

Một hệ thống có ba backend đang phục vụ qua load balancer. Trong đợt rolling deployment, backend cũ B1 nhận tín hiệu dừng. B1 biến mất khỏi danh sách endpoint, nhưng vài giây sau người dùng vẫn nhận `502 Bad Gateway` và một gRPC stream đang mở bị ngắt với `UNAVAILABLE`. Kỹ sư nhìn thấy số pod mới đã `Ready`, nên kết luận bản triển khai ổn. Một sự cố ngược lại: khi thêm B4 vào pool, request được phân tới B4 ngay khi nó vừa khởi động, dẫn đến spike độ trễ vì cache/connection pool chưa khởi tạo xong.

Hai trường hợp cho thấy **lifecycle backend** không chỉ là thêm hoặc bỏ IP trong danh sách. Cần theo dõi **trạng thái nhận request mới**, **các kết nối/stream đã thiết lập**, **khả năng hoàn tất request đang xử lý**, **đồng bộ trạng thái tới các proxy** và **thời hạn buộc đóng**. Từ góc nhìn người dùng, mục tiêu cuối cùng là không phát sinh lỗi ngoài SLO trong suốt thay đổi.

Bài thuộc chương **Proxy và cân bằng tải** của mô-đun **NETWORK_TROUBLESHOOTING**. Cách tiếp cận nhất quán là xác định triệu chứng và phạm vi; dùng DNS, IP, routing, TCP, TLS, HTTP/gRPC, metric và log để khoanh vùng; không tăng timeout, khởi động lại proxy hay nới chính sách theo phỏng đoán.

Sau bài học, bạn có thể:

1. Phân biệt **deregister/remove backend**, **readiness thay đổi**, **ngừng nhận request mới**, **drain các request đang chạy** và **tắt hẳn tiến trình**.
2. Vẽ timeline add, drain, remove và rolling deployment; nhận biết race giữa Kubernetes EndpointSlice, service proxy, ingress, load balancer và ứng dụng.
3. Theo dõi chính xác các con số **new connections, active connections, idle keep-alive, in-flight requests, streams, retry, 5xx, TCP FIN/RST** và elapsed drain time.
4. Hiểu sự khác nhau của HTTP/1.1 keep-alive, HTTP/2 GOAWAY, gRPC streaming, WebSocket và HTTP/3/QUIC trong graceful shutdown.
5. Kiểm tra điều kiện warm-up khi thêm backend; xác minh readiness/health, TLS, connection pool, cache và capacity trước khi phân phối tải thật.
6. Đọc các trạng thái, metric và log bằng lệnh quan sát trên Linux, Windows và Kubernetes; đối chiếu chính xác backend được chọn ở mỗi thời điểm.
7. Bàn giao kết luận dựa trên chứng cứ, nêu rõ giới hạn quan sát và hành động tiếp theo được phê duyệt.

> **Nguyên tắc cốt lõi:** “Backend không nhận request mới” **khác** “mọi kết nối cũ đã đóng”, và cả hai **khác** “mọi request/stream nghiệp vụ đã hoàn tất”. Một rollout được gọi là thành công về mặt trải nghiệm chỉ khi đường client→proxy→backend vẫn phục vụ đúng theo yêu cầu.

Các IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` là dải dành cho tài liệu; hostname `api.example.com`, `backend.internal` và tên resource dưới đây là ví dụ. Thay bằng tài nguyên **được phép quan sát** trong thực tế. Không tạo traffic phá hoại, kill pod hoặc xóa backend chỉ để học nếu chưa được ủy quyền.

## 2. Drain kết nối là gì và không phải gì?

*Connection draining* hay *graceful deregistration* là một quy trình giảm và chấm dứt **lưu lượng tới một backend đang rời dịch vụ**, với mục tiêu hạn chế ngắt các công việc hiện hữu. Tùy sản phẩm, `drain` có thể là một **trạng thái của pool**, một thao tác ngừng phân phối mới, hoặc chuỗi hành động của ứng dụng khi chuẩn bị dừng.

Trong thực hành, cần tách các lớp:

| Thành phần | Chuyển trạng thái | Nó đảm bảo điều gì? | Điều nó **không** đảm bảo |
| --- | --- | --- | --- |
| Bộ điều phối | Pod/process chuẩn bị terminate, instance được deregister | Có tín hiệu thay đổi lifecycle | Mọi proxy đã nhận và áp trạng thái mới |
| Discovery/health | Endpoint `ready=false`, health check thất bại hoặc pool đánh dấu draining | Backend có thể bị loại khỏi tập chọn cho request mới | Các connection pool đã mở sẽ biến mất ngay |
| Proxy/load balancer | Không lựa chọn backend này cho **phân phối mới** | New routing có thể chuyển qua backend khác sau propagation | Request đã gửi tới backend được giải quyết xong |
| Kết nối TCP/QUIC | Giữ, đóng idle hoặc yêu cầu ngừng stream mới | Có thể giảm số connection/stream còn mở | Giao dịch đã hoàn tất nghiệp vụ và được lưu bền vững |
| Ứng dụng | Dừng nhận công việc mới, kết thúc job/stream và shutdown | Có thể hoàn thành in-flight work theo deadline | Chắc chắn không còn timeout từ tầng proxy/client |
| Hệ thống giám sát | Ghi request, errors, active/in-flight, reset/timeout | Có bằng chứng về hành vi đang xảy ra | Mọi request đều được đếm nếu telemetry thiếu phạm vi |

### 2.1. Bốn trạng thái cần theo dõi riêng

~~~text
RUNNING
  - Có thể nhận kết nối/request mới
  - Có thể xử lý request/stream cũ
      |
      v
NOT_READY / DRAINING
  - Ngừng lựa chọn backend cho request mới theo chính sách
  - Có thể vẫn giữ connection cũ và hoàn tất in-flight work
      |
      v
QUIESCED
  - Không còn request/stream cần hoàn tất
  - Có thể vẫn còn idle keep-alive/conntrack chưa hết hạn
      |
      v
STOPPED
  - Tiến trình hoặc listener đã đóng
  - Socket có thể còn xuất hiện trong kernel ở trạng thái TCP đóng
~~~

Đây là mô hình khái niệm để tổ chức số liệu, **không phải state machine chuẩn chung** của mọi proxy. Một số sản phẩm cho phép drain trong khi server vẫn health=UP; sản phẩm khác chuyển server thành health=DOWN hoặc out-of-rotation. Phải xác minh **ngữ nghĩa cấu hình và bản phần mềm đang dùng**, không suy từ tên trạng thái.

### 2.2. “Không có kết nối mới” và “không có request mới” khác nhau

Một HTTP/2 connection có thể đã tồn tại trước lúc drain và vẫn tạo nhiều stream/request sau đó. Một HTTP/1.1 keep-alive connection cũng có thể gửi request tiếp theo trên cùng socket. Vì vậy:

- Bộ đếm `new TCP connections = 0` **chưa** chứng minh backend không nhận **new HTTP requests**.
- Bộ đếm `active connections = 10` **chưa** chứng minh có 10 request đang xử lý: nhiều kết nối có thể idle.
- `in-flight requests = 0` **chưa** chứng minh có thể kill ngay nếu còn gRPC/WebSocket sessions cần giữ hoặc background jobs chưa hoàn tất.
- Một proxy có thể ngừng chọn endpoint cho connection mới nhưng **tái sử dụng upstream keep-alive** tới endpoint draining nếu implementation/policy cho phép.

Hãy xác định **đơn vị drain** là connection, request, stream hay session; các thành phần khác nhau có thể áp chính sách khác nhau.

## 3. Đường đi qua nhiều bộ cân bằng tải

Một request trong môi trường cloud/Kubernetes có thể đi qua nhiều tầng:

~~~text
Client / Mobile / API consumer
            |
            v
DNS + external LB (L4/L7)
            |     Có connection tracking, health checks, drain timeout
            v
Ingress / Gateway / Envoy / NGINX / HAProxy
            |     Có upstream pool, keep-alive, retries, HTTP/2 streams
            v
Kubernetes Service / CNI / service mesh (nếu dùng)
            |     Endpoints, policy, conntrack, sidecar
            +--------------------+--------------------+
            v                    v                    v
       Backend B1             Backend B2           Backend B3
       terminating            serving              serving
            |
     app listener, job queue, database, streaming
~~~

Một thay đổi `ready=false` ở B1 cần đi qua **chuỗi phân phối trạng thái**. Không có đảm bảo mọi tầng cập nhật đồng thời trong cùng mili giây:

1. Workload/health của B1 thay đổi.
2. Bộ điều phối/discovery ghi trạng thái endpoint mới.
3. Các proxy/agents/controller nhận cập nhật (có độ trễ).
4. Mỗi thành phần áp trạng thái vào cơ chế chọn endpoint/connection pool.
5. B1 nhận tín hiệu shutdown và xử lý các request còn lại.
6. Sau grace period hoặc timeout, kết nối/tiến trình có thể bị đóng cưỡng bức.

Nếu bước 5 xảy ra **trước** khi bước 4 hoàn tất, request mới vẫn có thể tới B1 sau khi listener đã dừng: lỗi `connection refused`, `502` hoặc retry storm có thể xuất hiện dù deployment spec hợp lệ.

### 3.1. Hai con đường phải đo riêng

| Đường | Cần quan sát | Câu hỏi |
| --- | --- | --- |
| **Client → proxy** | DNS/IP, TCP/TLS, HTTP status, latency, request ID | Người dùng có truy cập frontend bình thường không? |
| **Proxy → backend** | Selected upstream, connect/TLS, request/stream count, reset/retry, backend response | Proxy còn đẩy lưu lượng tới B1 đang drain không? |

Nếu client nhận `502`, chưa đủ nói backend lỗi. Proxy có thể không kết nối được tới B1, bị TLS upstream thất bại, hoặc gặp response không hợp lệ. Nếu client nhận `504`, cần tách upstream connect timeout và response/header timeout. Dữ kiện quyết định là **log proxy với upstream address/route/attempts** cùng thời điểm backend shutdown.

## 4. Timeline drain an toàn khi bỏ một backend

Một luồng lý tưởng có thể trông như sau:

~~~text
Thời điểm  Trạng thái backend B1                Proxy/discovery

t0         RUNNING, đang phục vụ                 B1 eligible
t1         Bắt đầu drain; ngừng nhận việc mới    Thông báo B1 rời pool
t2         Vẫn trả request in-flight             Proxy ngừng chọn B1 cho request mới
t3         In-flight=0, stream còn lại=0         Không còn request mới đến B1
t4         Đóng idle sockets có kiểm soát        Connections giảm dần
t5         App shutdown hoàn tất                B1 được remove/terminate
~~~

**Điều quan trọng:** Thứ tự và thời điểm t1/t2 có thể khác giữa hệ thống. Kubernetes bắt đầu termination và cập nhật endpoint theo cơ chế bất đồng bộ; không thể giả định từng bước diễn ra tuần tự chính xác như sơ đồ. Cần thiết kế **một khoảng chờ propagation**, readiness/health signaling, graceful shutdown và deadline phù hợp với proxy/client. Các số mốc t0–t5 **không phải** timeout đề xuất chung cho sản xuất.

### 4.1. Hai điều kiện thành công khác nhau

**Điều kiện kiểm soát lưu lượng mới:** Sau khi các thành phần phân phối cập nhật xong, không có request mới nào được chọn tới B1, hoặc các request có lý do ngoại lệ được ghi rõ (connection cũ, sticky session, proxy được thiết kế như vậy).

**Điều kiện hoàn tất công việc cũ:** Những request/stream đã bắt đầu trên B1 có kết quả đúng hoặc được kết thúc theo hợp đồng với client; không tăng bất thường reset/timeout, 5xx, số request bị hủy, trùng giao dịch hoặc job bị mất.

Chỉ kiểm tra **backend đã bị xóa khỏi danh sách endpoints** chưa đủ chứng minh điều kiện thứ hai. Ngược lại, vẫn thấy TCP `ESTABLISHED` ở B1 không đồng nghĩa drain lỗi nếu đó là connection idle đang đợi deadline hoặc session dài được phép kéo dài.

### 4.2. Thời hạn drain cần tính từ nhiều lớp

| Thời hạn | Ai kiểm soát? | Hậu quả nếu ngắn hơn thời gian cần |
| --- | --- | --- |
| Endpoint propagation | Controller, kube-proxy/CNI, ingress/LB | Request mới có thể đến backend chuẩn bị tắt |
| Deregistration/drain delay | External LB/proxy | Backend bị ngắt khi request chưa kết thúc hoặc tiếp tục giữ connection quá lâu |
| Application grace shutdown | Process/framework | In-flight request/stream bị kill hoặc reset |
| Pod termination grace | Kubelet/runtime | Process còn chạy có thể bị buộc dừng khi hết grace |
| Proxy upstream request/stream timeout | Reverse proxy/gateway | Client nhận 504/stream reset trước khi backend hoàn tất |
| Client deadline/timeout | Browser, SDK, RPC client | Client bỏ request dù server vẫn đang xử lý |
| Job/session TTL | Ứng dụng nghiệp vụ | Công việc có thể cần lưu trạng thái để resume/handoff |

Không có công thức “chọn 30 giây là đủ”. Thời gian hợp lý phụ thuộc **p95/p99 latency, duration của gRPC/WebSocket, backend propagation, tải peak và policy sản phẩm**. Một request streaming không có điểm kết thúc tự nhiên cần chiến lược riêng để không giữ deployment vô thời hạn.

## 5. Theo dõi khi **thêm** backend: warm-up không phải drain

Thêm B4 vào pool là trường hợp đảo chiều: cần biết **backend đã đủ điều kiện nhận tải chưa** và proxy ramp lưu lượng vào nó thế nào. Không gọi việc thêm node mới là draining node mới; thay vào đó dùng các trạng thái **starting → warming → ready → eligible → serving** theo thiết kế.

### 5.1. Các rủi ro khi backend vừa xuất hiện

| Yếu tố chưa sẵn sàng | Hậu quả ở đợt nhận traffic đầu tiên | Phép đo |
| --- | --- | --- |
| Server đã bind nhưng dependency chưa kết nối | Health TCP tốt, request thật trả 503 | Readiness nghiệp vụ, DB/cache/secret readiness, log |
| JIT/warm caches/connection pool lạnh | TTFB/p99 tăng mạnh ở B4 | Latency per-instance và pool warm-up |
| TLS certificate/trust chưa hợp lệ | Proxy→B4 handshake failure, 502 | SNI, chain, CA, mTLS identity, log proxy |
| HTTP/2/gRPC không có ALPN/path đúng | Unary/stream bị lỗi khi route sang B4 | Protocol/authority/health RPC per-instance |
| DNS/discovery chưa cập nhật đủ | Proxy không tìm thấy B4 hoặc dùng IP cũ | Endpoint list, config revision, DNS/cache nếu áp dụng |
| Resource sizing hoặc giới hạn kết nối khác | B4 overload ngay khi nhận full share | CPU, FD, queues, active/in-flight, throttling |
| Canary/weight/affinity lệch | Một nhóm user gặp lỗi, nhóm khác tốt | Selected backend per request, weights, version |

**Readiness ≠ warm-up hoàn chỉnh.** Một probe đơn giản trả `200` chưa bảo đảm cache đã nóng hoặc tất cả feature/tenant đã sẵn sàng. Nếu proxy/LB hỗ trợ *slow start*, *warmup weight* hoặc canary ramp, cần đọc đúng chức năng của phiên bản đang triển khai; không suy mọi sản phẩm tự động tăng traffic từ 0 lên 100% an toàn.

### 5.2. Timeline thêm backend

~~~text
t0  B4 start, chưa eligible → không nhận request ngoài readiness probe
t1  Khởi tạo dependencies, TLS, worker, cache/pool cần thiết
t2  Readiness/health đạt theo tiêu chí được phê duyệt
t3  Discovery/LB thêm B4 vào upstream pool
t4  Traffic được phân dần hoặc theo trọng số chính sách
t5  Đo 2xx/4xx/5xx, latency, saturation, reset, retries riêng B4
t6  Chỉ tăng tải nếu các chỉ số và chức năng đạt SLO
~~~

Thay đổi traffic có thể xảy ra sớm hơn hoặc muộn hơn do state propagation; cần đo **khi request thật bắt đầu tới B4**, không coi thời điểm pod Ready là thời điểm LB bắt đầu route. Nếu rollout dùng canary, ghi chính xác version, route rule và weight/selector.

## 6. Bỏ backend theo kế hoạch khác sự cố đột ngột

| Trường hợp | Có thể drain trơn tru? | Rủi ro chính |
| --- | --- | --- |
| Rolling deploy/chuyển phiên bản theo kế hoạch | Thường có cơ hội báo trước, đợi drain và graceful stop | Propagation race, idle conn, streaming, timeout không đồng bộ |
| Scale down có kiểm soát | Có nếu orchestrator/proxy hỗ trợ và cấu hình đúng | Xóa quá nhiều capacity, inflight trên các node bị giảm |
| Thay instance vì unhealthy | Có thể giới hạn, tùy lỗi còn cho app chạy | Server đã mất khả năng trả kết quả; giữ lâu gây 5xx |
| Node crash/network partition | Thường không có tín hiệu graceful từ process | Chỉ còn health checking, failover/retry và timeout |
| Force delete/kill -9/mất điện | Không thể bảo đảm handler cleanup chạy | TCP reset/mất stream/job dang dở |
| Maintenance tại external LB | Tùy hỗ trợ deregistration/drain | Một tầng còn route dù tầng khác đã remove |

**Không thể “drain thành công” một backend đã mất điện.** Trong lỗi đột ngột, cần phân biệt failover của load balancer, retry policy, idempotency, persisted work và client recovery. Đừng lấy hành vi xử lý crash để kết luận grace period của planned rollout đã cấu hình sai.

### 6.1. Capacity khi bớt node

Nếu 4 backend mỗi node đang xử lý 60% công suất an toàn và loại 1 node, tải chia cho 3 node còn lại có thể tăng. Nếu request có affinity hoặc workload không cân bằng, tải thật có thể dồn không đều. Trước khi drain theo lô, kiểm tra:

- Số replica thật, số backend healthy/eligible **theo từng pool/zone**.
- CPU, bộ nhớ, kết nối, request rate, error rate, tail latency và DB pool.
- PDB/rollout strategy, `maxUnavailable`/`maxSurge` theo deployment.
- Traffic theo tenant/session và khả năng failover.
- Cơ chế rollback/canary, nếu latency/error vượt ngưỡng.

Không bắt đầu bằng “restart tất cả proxy/backends” để xóa kết nối khi chưa kiểm tra capacity và phạm vi ảnh hưởng.

## 7. HTTP/1.1: keep-alive làm drain phức tạp ra sao?

HTTP/1.1 thường cho phép **nhiều request tuần tự trên một TCP connection keep-alive**. Sau khi B1 bị gỡ khỏi tập chọn mới, proxy có thể vẫn giữ upstream connection idle tới B1 trong pool; request sau đó có thể được tái sử dụng lên cùng socket **tùy chính sách**.

~~~text
P ─── TCP established ───► B1
      GET /a → 200
      idle keep-alive

      [B1 bắt đầu drain]

      GET /b → ?    (có được route trên socket cũ không?)
                    phụ thuộc policy của proxy và server
~~~

Phương án graceful có thể bao gồm:

- Proxy **không chọn** B1 cho request mới, kể cả trên upstream connection đã có.
- Ứng dụng B1 hoàn tất request đang chạy và từ chối/đóng idle connection **có kiểm soát**.
- Trên HTTP/1.1, server có thể sử dụng `Connection: close` ở response phù hợp để báo không tái sử dụng connection sau khi response đó hoàn tất.
- Khi cần chấm dứt connection TCP, ưu tiên đóng theo giao thức thay vì kill cứng khiến request/response bị cắt.

**Chỉ thấy connection `ESTABLISHED` không nói nó còn request đang xử lý.** Cần log/metric *active requests* và *idle upstream connections*; TCP không phân biệt thông điệp HTTP ở mức trạng thái socket.

### 7.1. FIN và RST mang ý nghĩa khác nhau

| Quan sát TCP | Gợi ý | Điều không thể kết luận ngay |
| --- | --- | --- |
| FIN theo chu trình đóng bình thường | Một phía báo không gửi thêm dữ liệu trên connection | Mọi HTTP request đã thành công về nghiệp vụ |
| RST trong lúc request đang chạy | Connection bị hủy đột ngột hoặc stack/proxy reset | Phía nào tạo lỗi nếu không biết nguồn RST |
| Nhiều `TIME-WAIT` | Các TCP connection đã đóng và đang trong vòng đời kernel | Accept backlog quá tải hoặc có lỗi |
| Nhiều `CLOSE-WAIT` kéo dài | Peer đã gửi FIN nhưng process chưa đóng socket tương ứng | Chắc chắn do load balancer drain; có thể app không cleanup |
| `ESTABLISHED` giảm dần | Connection đang rời backend | Request in-flight cũng giảm theo cùng tỷ lệ |

Nếu client đọc response chưa hoàn tất và bị RST, có thể thấy `ECONNRESET`, `EPIPE`, `502` hay lỗi HTTP parser tùy vị trí reset. Packet capture hai đầu và log upstream giúp xác định điều kiện thực.

## 8. HTTP/2 và gRPC: một connection có thể chứa nhiều stream

HTTP/2 multiplex nhiều stream trên cùng TCP connection. Đây là lý do quan sát **new TCP connects = 0** đặc biệt không đủ đánh giá drain. Sau khi quyết định ngừng phục vụ stream mới, endpoint/HTTP/2 proxy cần có cơ chế tín hiệu thích hợp.

### 8.1. GOAWAY và graceful drain

HTTP/2 có frame `GOAWAY` để thông báo endpoint sẽ không chấp nhận stream mới trên connection theo giới hạn stream ID; các stream đã được phép có thể tiếp tục được xử lý. Client nên chuyển request/stream mới sang connection khác theo hành vi giao thức và chính sách retry.

~~~text
Client  ───── HTTP/2 connection ─────────► Proxy hoặc backend
         Stream #1: RPC A đang xử lý
         Stream #3: RPC B đang xử lý
                     |
         [Drain bắt đầu]
                     |
         ◄──────── GOAWAY ───────────────────
            Không tạo stream mới vượt phạm vi cho phép
         Stream #1/#3 tiếp tục nếu policy và deadline cho phép
                     |
         Hoàn thành stream, sau đó đóng connection
~~~

Đây là mô hình học thuật; chi tiết `last_stream_id` và thứ tự gửi GOAWAY, thời gian chờ, các stream được phép xử lý phụ thuộc giao thức và implementation. **GOAWAY không đồng nghĩa mọi stream đã xong** và cũng không tự đảm bảo client không retry một RPC gây side effect.

### 8.2. gRPC unary và streaming không thể có cùng grace period

| Loại RPC | Điều kiện graceful | Rủi ro khi drain |
| --- | --- | --- |
| Unary ngắn | Hoàn tất request và trả `grpc-status` đúng | Retry gây duplicate nếu method không idempotent |
| Server streaming | Kết thúc stream theo giao thức, hoặc có cách resume | Stream bị reset giữa payload |
| Client streaming | Nhận đủ message và gửi status cuối | Sender đã gửi nhiều message nhưng mất ACK ứng dụng |
| Bidirectional streaming | Điều phối hai chiều hoặc chuyển phiên với resume | Không có điểm kết thúc tự nhiên, drain quá deadline |
| Long polling/subscription | Có cách reconnect và bảo toàn cursor | Gap/duplicate event sau chuyển backend |

Một gRPC stream lỗi khi backend bị drain có thể báo `UNAVAILABLE`, `CANCELLED` hoặc `DEADLINE_EXCEEDED` tùy vị trí và thời gian. Không mặc định mọi mã này do drain: đối chiếu request ID, selected backend, GOAWAY/RST_STREAM và timeline shutdown.

**Tuyệt đối không mặc định retry mọi RPC.** Với request thay đổi dữ liệu, client/server cần idempotency keys, deduplication hoặc semantic retry đúng thiết kế. Một proxy tự retry khi response bị mất có thể tạo tác vụ trùng nếu backend đã commit nhưng client chưa nhận kết quả.

### 8.3. Idle HTTP/2 connection và giữ phiên quá lâu

Không có active stream nhưng một HTTP/2 connection còn mở là trạng thái có thể bình thường. Nếu muốn tắt backend, ứng dụng/proxy cần ngừng stream mới, chờ stream cũ và đóng connection trong giới hạn thích hợp. Nếu để stream không kết thúc vô thời hạn, rollout có thể bị giữ chờ hoặc hệ thống sẽ cưỡng bức đóng khi hết grace. Hệ thống cần **chính sách giới hạn tuổi session và reconnect/resume** phù hợp nghiệp vụ.

## 9. WebSocket, SSE và HTTP/3/QUIC

### 9.1. WebSocket là kết nối dài

Một WebSocket thường bắt đầu bằng HTTP upgrade hoặc bootstrap theo giao thức phù hợp, rồi duy trì connection hai chiều. Không thể đánh giá drain chỉ bằng tỷ lệ request GET ngắn trả 200. Cần:

- Số WebSocket sessions mở theo backend và tuổi phiên.
- Lý do close, close code nếu có, tốc độ client reconnect và số event bị thiếu/trùng.
- Endpoint có gửi thông báo chuyển phiên/đóng có kiểm soát theo hợp đồng ứng dụng không.
- Session state/subscription/cursor được lưu ở đâu; backend mới có thể tiếp tục không.

Một chiến lược thường dùng là báo client reconnect tới điểm frontend, chờ một thời hạn, rồi đóng theo protocol. **Không thể đảm bảo giữ mọi WebSocket vô thời hạn** khi triển khai lại tiến trình.

### 9.2. Server-Sent Events (SSE) và long polling

SSE là HTTP response dài, thường cần client tự reconnect. Nếu service trả event ID/cursor, client có thể tiếp tục và giảm gap; nếu không có cơ chế resume, drain có thể mất event dù HTTP request ban đầu thành công. Đo **active SSE streams**, reconnect rate, duplicate/gap và event delivery latency, không chỉ số socket.

### 9.3. HTTP/3/QUIC qua UDP

HTTP/3 sử dụng QUIC/UDP, không phải HTTP/2/TCP. QUIC có **connection ID**, cơ chế connection close và các tín hiệu graceful shutdown ở tầng HTTP/3 như `GOAWAY`. Một QUIC connection có thể sống qua thay đổi 5-tuple do connection migration theo điều kiện giao thức và endpoint; đó **không có nghĩa** load balancer nào cũng giữ đúng mapping backend khi thay đổi đường đi.

Khi drain QUIC backend:

- Theo dõi **connection IDs/active streams và path** bằng telemetry được phép, không chỉ bảng TCP `ss -tan`.
- Phân biệt UDP 443 frontend với kết nối/flow tới QUIC backend; có thể có proxy terminate QUIC rồi dùng HTTP/2 tới backend.
- Kiểm tra load balancer affinity/routing theo connection ID hoặc policy thực tế.
- Đọc GOAWAY/CONNECTION_CLOSE/HTTP3 status và reconnect behavior khi có telemetry; pcap QUIC mã hóa không tự giải thích mọi stream.
- Không coi `nc -vz host 443` (TCP) thành công là phép kiểm tra HTTP/3.

## 10. Kubernetes: readiness, EndpointSlice và shutdown timeline

Trong Kubernetes, xóa hoặc thay pod thường tạo **nhiều thay đổi đồng thời**, và đây là nguồn gây lỗi drain phổ biến.

### 10.1. Readiness không đồng nghĩa liveness

| Cơ chế | Dùng để làm gì? | Lưu ý |
| --- | --- | --- |
| `readinessProbe` | Thể hiện pod có phù hợp nhận traffic Service thông thường không | Ready false giúp rút pod khỏi tập endpoint mới **sau khi hệ thống propagate**, không tự hoàn tất request cũ |
| `livenessProbe` | Phát hiện process cần restart khi không còn phục hồi được | Dùng liveness để “drain” có thể gây restart và cắt in-flight |
| `startupProbe` | Cho ứng dụng khởi động chậm trước khi áp các probe khác theo cấu hình | Không thay readiness kiểm tra phụ thuộc nghiệp vụ |
| `preStop` lifecycle hook | Thực hiện công việc trước tín hiệu dừng chính theo quy trình kubelet | Chạy **trong** termination grace budget; phải tính thời gian hook |
| `terminationGracePeriodSeconds` | Thời hạn pod được dừng graceful trước khi buộc dừng | Không hứa mọi request sẽ hoàn tất nếu deadline quá ngắn |
| EndpointSlice conditions | Cung cấp trạng thái `ready`/`serving`/`terminating` của endpoint | Phải hiểu trạng thái theo phiên bản, trường hợp đặc biệt và service proxy |
| Rollout strategy | Điều tiết thêm/bớt replicas trong Deployment | `maxSurge/maxUnavailable` ảnh hưởng available capacity, không đảm bảo flow drain |

### 10.2. EndpointSlice: ba điều kiện không phải một

Trong Kubernetes hiện đại, EndpointSlice có các điều kiện liên quan:

- `ready`: endpoint được xem là sẵn sàng cho cách chọn thông thường; endpoint đang terminating thường có `ready=false` theo thiết kế tương thích (có các ngoại lệ/cấu hình Service như publish-not-ready cần xét).
- `terminating`: endpoint đang trong quá trình kết thúc; giúp consumer phân biệt **đang rời** với endpoint chưa sẵn sàng thông thường.
- `serving`: thể hiện trạng thái phục vụ, có thể vẫn true khi endpoint đang terminating để consumer biết nó còn khả năng xử lý connection cũ trong giai đoạn drain.

**Không suy** `ready=false` rằng socket đã đóng hoặc mọi session đã kết thúc. Ngược lại, `serving=true, terminating=true` không phải mệnh lệnh mọi LB tiếp tục gửi request mới vào endpoint đó. Cần xem implementation service proxy/ingress/LB đang tiêu thụ EndpointSlice và cách nó phân loại endpoint.

### 10.3. Sơ đồ termination Kubernetes giản lược

~~~text
Kubernetes API: pod bắt đầu terminating, có deletionTimestamp
            |
            +-- EndpointSlice/controller propagate trạng thái
            |   (bất đồng bộ với vòng shutdown của kubelet)
            |
            +-- Kubelet chạy preStop hook nếu có
            |   và pod đang được kết thúc theo quy trình thông thường
            |
            +-- Sau preStop, kubelet gửi stop signal cho container
            |   (thường SIGTERM; có thể có cấu hình khác)
            |
            +-- Ứng dụng xử lý graceful shutdown
            |   ngừng nhận việc mới, hoàn tất in-flight, close sockets
            |
            +-- Hết termination grace budget: có thể bị force kill
~~~

**Không có bảo đảm thứ tự chính xác giữa mọi nhánh trên.** Thời điểm EndpointSlice được cập nhật, proxy nhận event và preStop hoàn tất có thể xen kẽ. Vì vậy, nhiều hệ thống thiết kế một *drain delay* hoặc readiness transition trước khi app thực sự ngừng listener, đồng thời quan sát sự kiện propagation. Việc dùng `sleep` trong preStop có thể có ích với một kiến trúc nhưng **không là công thức chính xác cho mọi cluster**; ngủ mù quáng làm mất thời gian grace còn lại.

**Lưu ý:** `terminationGracePeriodSeconds` thường bắt đầu tính khi pod bị kết thúc, bao gồm thời gian `preStop` và shutdown còn lại. Nếu preStop chiếm gần hết grace, ứng dụng có thể không còn đủ thời gian để finish request/stream. Không cộng hai thời hạn này như thể độc lập.

### 10.4. Lệnh kiểm tra read-only trong cluster

~~~bash
# Namespace/service/pod là tên minh họa, phải thay khi kiểm tra thật.
# Pod IP, node, readiness và trạng thái tổng quát
kubectl get pods -n demo -o wide

# Chỉ đọc strategy và grace trong spec được giao
kubectl get deployment -n demo api \
  -o jsonpath='{.spec.replicas}{"\n"}{.spec.strategy.type}{"\n"}{.spec.strategy.rollingUpdate}{"\n"}'

# Xem trạng thái pod, thời điểm bắt đầu terminating và grace period
kubectl get pod -n demo api-abc123 \
  -o jsonpath='{.metadata.deletionTimestamp}{"\n"}{.spec.terminationGracePeriodSeconds}{"\n"}{.status.phase}{"\n"}'

# Endpoints của một Service (bao gồm điều kiện nếu được xuất ra)
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=api

# Đọc metadata và điều kiện của EndpointSlice cụ thể khi cần:
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=api -o yaml

# Đọc trạng thái Service và labels/policy của workload
kubectl get svc -n demo api
kubectl get networkpolicy -n demo
kubectl get pod -n demo --show-labels
~~~

Chỉ trích các trường cần thiết; output YAML có thể chứa IP, topology, metadata và thông tin cấu hình nội bộ. Đừng đưa toàn bộ resource/secret vào ticket công khai. Lệnh `kubectl get endpointslice` chỉ phản ánh snapshot API tại thời điểm hỏi; muốn tìm race cần có nhiều mốc và log controllers/ingress để biết từng thành phần nhận cập nhật khi nào.

### 10.5. Log khi rollout và drain

~~~bash
# Đọc log trong một cửa sổ ngắn, không thay đổi workload
kubectl logs -n demo api-abc123 -c app --since=15m

# Nếu container đã restart và log trước còn được giữ
kubectl logs -n demo api-abc123 -c app --previous --since=15m

# Trạng thái rollout (read-only; có thể phản ánh tiến độ)
kubectl rollout status deployment/api -n demo --timeout=10s
~~~

`--previous` không phải lúc nào có log: container/pod cũ có thể bị xóa, logging agent có retention giới hạn. Dùng hệ thống log tập trung nếu sẵn có. `rollout status` báo Deployment đạt trạng thái triển khai theo Kubernetes, **không** khẳng định các gRPC streams/WebSockets cũ không bị cắt hoặc nghiệp vụ không có lỗi.

### 10.6. Deployment strategy, PDB và cưỡng bức dừng

- `maxUnavailable` giới hạn số pod có thể không available trong rolling update theo strategy; `maxSurge` cho phép có thêm pod tạm thời. Cần đối chiếu số replica và nhu cầu capacity.
- **PodDisruptionBudget (PDB)** bảo vệ một số loại *voluntary eviction* theo cơ chế eviction API, nhưng **không** bảo đảm mọi cách xóa pod/rolling update đều bị chặn như nhau; không thay drain logic.
- Node crash, force delete, OOM kill, eviction khẩn hoặc thời gian grace hết có thể làm ứng dụng không hoàn tất shutdown như kế hoạch.
- Một ứng dụng có worker/batch job ngoài HTTP nên có phương thức ngừng nhận job mới, hoàn tất/lease transfer và idempotent recovery riêng.

## 11. Proxy/LB: drain ở pool không đồng nghĩa dừng app

### 11.1. Reverse proxy và trạng thái upstream

Các sản phẩm như NGINX, HAProxy, Envoy, managed LBs và service mesh cung cấp **cơ chế khác nhau** cho health, remove, drain, connection reuse và retry. Cần đọc tài liệu/metric đúng phiên bản triển khai; không gán một lệnh “drain” chung cho tất cả.

| Nơi | Điều cần xác minh | Nguy cơ nếu bỏ qua |
| --- | --- | --- |
| External managed LB | Deregistration delay, connection tracking, graceful termination behavior | LB còn chuyển request vào backend đang tắt |
| NGINX/Ingress | Upstream selection, worker reload/drain, keep-alive pools và controller propagation | Một worker/config revision còn giữ backend cũ |
| HAProxy | Backend server state UP/DRAIN/MAINT theo chế độ/cấu hình, active sessions, queue | DRAIN chỉ chặn một loại lựa chọn, không tự kết thúc mọi session |
| Envoy/service mesh | EDS/cluster endpoint updates, draining listeners/connections, GOAWAY, upstream pool | Cập nhật cluster chưa tới sidecar hoặc connections cũ còn được dùng |
| Kubernetes service proxy/CNI | Endpoint updates/conntrack, readiness và chính sách flow | Endpoint đã xóa nhưng một số flow cũ vẫn đi theo mapping trước |
| Ứng dụng backend | Dừng accept/request mới, hoàn tất in-flight, close sockets | Proxy đã rút nhưng tiến trình bị kill trước khi xong |

**Đừng đồng nhất `health=DOWN` với `draining gracefully`.** Một backend có thể bị rút khỏi new routing nhưng tiếp tục trả các request cũ; một backend chết thật có thể bị health=DOWN mà không còn khả năng hoàn tất gì.

### 11.2. Connection tracking và session affinity

Ở L4, packet cho một TCP flow đang tồn tại thường cần tiếp tục tới cùng backend; chuyển một flow đang mở sang backend khác **không tự mang theo trạng thái TCP/TLS/HTTP**. Ở L7, proxy có thể mở connection mới tới backend khác cho request mới, nhưng không thể “di chuyển giữa chừng” một request/stream chưa có cơ chế resume.

Vì vậy, sau khi B1 bị bỏ:

- **New selection** có thể tránh B1, nhưng flow cũ vẫn có mapping tới B1 theo conntrack/affinity.
- Sticky cookie/consistent hash có thể gắn một nhóm người dùng vào B1; cần xác minh chính sách khi endpoint draining.
- Nếu B1 biến mất trước khi flow hoàn tất, client có thể nhận reset/timeout.
- Cân bằng tải mới là một vấn đề; **bảo toàn trạng thái connection/transaction cũ** là vấn đề khác.

Không tự xóa conntrack toàn node hoặc tắt session affinity trong production để “cho sạch kết nối”. Những thay đổi đó có thể cắt nhiều phiên ngoài phạm vi bài học.

### 11.3. Retry không thay được drain chuẩn

Proxy có thể retry request khi upstream B1 reset. Với GET/idempotent operation được thiết kế đúng, retry có thể che lỗi. Nhưng:

- Retry có thể làm tăng tải đúng lúc capacity đang giảm.
- Một backend có thể **đã thực hiện xong thao tác** nhưng response mất; retry POST có nguy cơ xử lý trùng.
- Với gRPC stream, retry không tự khôi phục các message/ACK/cursor đã mất.
- Thành công sau retry không có nghĩa drain không làm rơi attempt đầu.

Theo dõi cả **final client response** và **upstream attempts/retries**. Không bật retry vô hạn để làm biểu đồ 5xx đẹp hơn.

## 12. Những metric quan trọng để theo dõi drain

Một dashboard tốt cần hiển thị *cùng cửa sổ thời gian* ở **frontend, proxy và từng backend**.

| Metric | Đơn vị/scope | Dấu hiệu bình thường khi B1 drain | Cảnh báo |
| --- | --- | --- | --- |
| B1 eligibility/weight | trạng thái/weight | Dần rời tập chọn cho request mới theo cấu hình | Vẫn eligible khi process đã dừng |
| New upstream requests tới B1 | req/s theo backend | Giảm về 0 sau propagation (xét ngoại lệ reuse) | Tiếp tục tăng bất thường sau thời điểm drain |
| New TCP connects tới B1 | conn/s theo backend | Giảm theo chính sách | 0 chưa chứng minh new HTTP/2 streams = 0 |
| In-flight requests trên B1 | số đang chạy | Giảm dần đến 0 | Tăng trở lại hoặc kẹt vượt deadline |
| Active TCP connections B1 | connection count | Có thể giảm chậm hơn request | Còn idle connections; không tự gọi lỗi |
| Active HTTP/2/gRPC streams | stream count | Giảm, hoặc có close/resume theo hợp đồng | Stream reset/GOAWAY không đúng lúc |
| WebSocket/SSE sessions | session count | Chuyển/đóng có kiểm soát | Reconnect storm, gap, duplicate |
| Proxy upstream connect errors | lỗi/s | Gần baseline | Spike `connection refused` tới B1 |
| Resets, 502/503/504, RPC errors | lỗi/s theo route/backend | Không tăng vượt ngưỡng SLO | Tương quan với tắt pod |
| Retry attempts và retry success | attempts/request | Có thể tăng ngắn nếu sự cố, phải hiểu tại sao | Retry che lỗi hoặc làm quá tải B2/B3 |
| Backend request latency p95/p99 | ms theo version/backend | Không tăng bất thường ở B2/B3 | Capacity giảm gây queue và tail latency |
| Termination/drain duration | s theo instance | Trong budget, đủ cho in-flight | Pod bị force kill hoặc kéo dài vô hạn |

### 12.1. Phân biệt gauge, counter và event

- `active_connections`, `in_flight_requests` và `queue_depth` thường là **gauge**: ảnh chụp tại thời điểm đo, không phải số cộng dồn.
- `requests_total`, `resets_total`, `retries_total` và `http_5xx_total` thường là **counter**: so delta hoặc rate giữa hai mốc trong cùng scope.
- Event `SIGTERM received`, `readiness false`, `drain begun`, `GOAWAY sent`, `listener closed`, `process exit` cần timestamp có múi giờ.

Không cộng `HTTP 502` ở proxy với `connection reset` ở backend rồi gọi đó là tổng số request mất: một request có thể tạo nhiều events/retries/counters. Phải thống nhất **đơn vị giao dịch** và hệ quy chiếu.

### 12.2. Công thức kiểm tra hướng thay đổi

~~~text
Trong cửa sổ đo T giây, với counter tăng đơn điệu:

new_request_rate_B1 = Δrequests_to_B1 / T
error_rate_proxy    = Δproxy_5xx / T
retry_rate          = Δupstream_retry_attempts / T

Tỷ lệ lỗi 5xx = Δ5xx_responses / Δall_responses
  (chỉ khi cùng route, cùng tập request, cùng cửa sổ)

drain_elapsed = t_last_inflight_finished - t_drain_marked
  (phải xác định chính xác mốc t_drain_marked)
~~~

**Ví dụ giả định:** Trước drain, B1 nhận 100 req/s; sau khi proxy xác nhận cập nhật routing, B1 còn 0 req/s mới, nhưng đang có 20 request in-flight và 5 WebSocket sessions. Hai mươi request có thể hoàn tất trong 3 giây, trong khi WebSocket có thể kéo dài hàng giờ. Nếu policy cho phép tắt sau 20 giây mà không có reconnect/resume, nhóm WebSocket sẽ bị cắt dù HTTP short requests không có lỗi.

Khi backend restart, counter process có thể reset. Đừng tính delta âm hay tỷ lệ sai; phân biệt instance identity trước/sau rollout (pod UID, PID start time, process version) và ghi reset.

## 13. Lệnh quan sát TCP và tiến trình trên Linux

Các lệnh sau chỉ **đọc**. Chạy ở đúng namespace/host được cấp quyền, thay IP/cổng thật và giới hạn phạm vi.

~~~bash
# Tìm TCP listener và PID cho port 8443
ss -H -lntp 'sport = :8443'

# Theo dõi những TCP connections có local port 8443
ss -tanp 'sport = :8443'

# Các connection đã thiết lập ở namespace đang chạy
ss -tan state established

# Tóm tắt trạng thái TCP trên máy
ss -s

# Xem địa chỉ interface và route tới proxy hoặc backend
ip -br addr
ip -4 route
ip -4 route get 198.51.100.20

# Nếu đã xác minh PID app, so netns và process limits
APP_PID=4242
readlink /proc/$APP_PID/ns/net
cat /proc/$APP_PID/limits
~~~

**Diễn giải đúng:**

- `LISTEN` cho biết server có socket lắng nghe ở địa chỉ/cổng **trong namespace đo**; không chứng minh LB còn chọn nó.
- `ESTABLISHED` trên server không cho biết request đang hoạt động hay chỉ idle keep-alive, càng không chứng minh HTTP/2 stream đã hoàn tất.
- `CLOSE-WAIT` tăng kéo dài có thể gợi ý process chưa đóng socket sau FIN của peer; cần log/runtime để xác minh.
- `TIME-WAIT` là phần bình thường của vòng đời TCP, không tự nói drain lỗi.
- `ss -p` có thể không hiện PID vì quyền/namespace; không có PID trong output không đồng nghĩa socket không có chủ.

Trên một host chạy container, `ss` ở host network namespace **không thấy đầy đủ** socket của app pod/container khác namespace. Khi cần, đo trong container hoặc `nsenter` chỉ sau khi xác định đúng PID/namespace; lệnh `nsenter -n` không tự đổi mọi mount/PID context.

### 13.1. Windows: socket và process

~~~powershell
# Listener và connection theo port, nếu chạy trên Windows host thực
Get-NetTCPConnection -State Listen -LocalPort 8443
Get-NetTCPConnection -State Established |
    Where-Object { $_.LocalPort -eq 8443 } |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

# PID đã xác minh từ OwningProcess
Get-Process -Id 4242

# Trạng thái địa chỉ/route trên host
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
~~~

Ở Windows container hoặc VM, ngữ cảnh socket có thể khác host. Không dùng bộ đếm Linux `TcpExtListenOverflows` hoặc cách đọc `ss` để suy thẳng ra Windows. Với IIS/HTTP.sys hoặc load balancer trên Windows, cần performance counters/ETW và log HTTP platform tương ứng.

### 13.2. Packet capture để xác minh đóng kết nối

~~~bash
# Chỉ quan sát chặng proxy→backend được cho phép.
# Thay eth0, IP backend và cổng trước khi dùng.
sudo tcpdump -ni eth0 -tttt -s 128 -c 120 \
  'host 203.0.113.20 and tcp port 8443'
~~~

Capture có thể cho thấy SYN mới, FIN, RST và retransmission. Tuy nhiên **một RST không tự chứng minh ai gây lỗi** nếu có NAT, firewall hoặc proxy giữa đường. Cần đối chiếu ở cả hai đầu và log ứng dụng. Với HTTP/2 over TLS, gói TCP không hiển thị rõ `GOAWAY` hay `grpc-status` nếu payload mã hóa; dùng endpoint logs hoặc telemetry hợp lệ.

## 14. Đọc log proxy, ingress và backend khi drain

### 14.1. NGINX/Ingress: upstream address và kết quả từng attempt

Một số trường log proxy hữu ích (khi đã được cấu hình ghi và có quyền đọc):

| Trường NGINX | Giúp trả lời |
| --- | --- |
| `$upstream_addr` | Request này đã thử IP:port backend nào? |
| `$upstream_status` | Backend nào đã trả HTTP status, hay proxy lỗi trước khi có response? |
| `$upstream_connect_time` | Proxy mất bao lâu để kết nối upstream? |
| `$upstream_header_time` | Chờ header từ backend lâu không? |
| `$upstream_response_time` | Thời gian upstream response theo từng attempt |
| `$request_time` | Tổng thời gian xử lý request trong NGINX |
| `$status` | Proxy đã trả HTTP status nào cho client? |
| Request ID / connection ID | Ghép request qua các lớp; nhận biết retry và connection reuse |

Giá trị `$upstream_addr` và các trường time/status có thể chứa **nhiều entries** nếu proxy retry. Lưu số attempts và địa chỉ từng backend; **không gộp một response cuối 200** thành “không có lỗi trước đó”. Khi config reload hoặc worker shutdown, process cũ có thể còn connections theo ngữ nghĩa phiên bản và cấu hình; phải đọc log actual worker/config revision.

Không tự chạy full config dump chứa secret/credential hay sửa access log format trong production nếu không có quyền. Đọc logging/tracing đang có, chỉ trích thông tin cần thiết và che cookie/token.

### 14.2. HAProxy và Envoy: xem trạng thái thật

Với HAProxy, các thống kê thường cần: backend/server state, active sessions, current queue, connection errors, response errors, retries, backend health và chính sách drain/maintenance. Với Envoy hoặc service mesh, cần: cluster membership, endpoint health, active upstream/downstream connections, pending requests, connection destroy reasons, GOAWAY/drain metrics và xDS/EDS update timestamps.

Các admin/stats endpoints của proxy là **mặt quản trị nhạy cảm**. Chỉ truy cập bằng cơ chế đã được tổ chức cấp quyền; không công bố admin socket/port ra mạng công cộng. **Không gửi lệnh làm thay đổi trạng thái drain** khi yêu cầu chỉ quan sát. Việc đọc metric khác với thực thi `drain_listeners`, `disable server` hoặc xóa endpoint.

### 14.3. Log ứng dụng nên có những mốc nào?

~~~text
2026-12-08T03:40:00Z B1 lifecycle=RUNNING version=v1
2026-12-08T03:45:00Z B1 lifecycle=DRAINING reason=rollout
2026-12-08T03:45:02Z B1 readiness=false
2026-12-08T03:45:05Z B1 new_requests_per_sec=0 (theo quan sát)
2026-12-08T03:45:05Z B1 in_flight=14 streams=2
2026-12-08T03:45:12Z B1 in_flight=0 streams=2
2026-12-08T03:45:20Z B1 stream_close/reconnect_requested=2
2026-12-08T03:45:21Z B1 open_sessions=0 listener_closed=true
2026-12-08T03:45:22Z B1 exit=graceful
~~~

Đây là **chuỗi log mô phỏng**; trong hệ thật có thể không xuất đủ metric. Nếu chỉ có “SIGTERM received” và “process exit” thì chưa chứng minh in-flight hoàn tất. Ưu tiên bổ sung metric **active/inflight/per-backend**, thời điểm nhận drain, lần cuối có request mới, số stream bị hủy và termination reason trong telemetry do ứng dụng hỗ trợ.

## 15. Timeline đối chứng: rollout tốt và rollout gây lỗi

### 15.1. Ví dụ tốt (số liệu giả định)

| Mốc | B1/Orchestrator | Proxy | Người dùng |
| --- | --- | --- | --- |
| 10:00:00 | B1 running, 20 in-flight | 100 req/s tới B1 | Lỗi ở baseline |
| 10:00:01 | B1 báo draining | Endpoint update bắt đầu propagate | Không thay đổi đáng kể |
| 10:00:04 | B1 vẫn phục vụ request cũ | B1 hết eligible cho new routing | 5xx không tăng |
| 10:00:08 | In-flight còn 2 | New request tới B1 = 0 | Latency ổn |
| 10:00:11 | In-flight = 0 | B2/B3 nhận traffic mới, trong SLO | Không reset |
| 10:00:15 | B1 đóng connection idle, exit | Connection count về 0 sau đó | Không ảnh hưởng |

**Kết luận có giới hạn:** Dữ liệu từ hai tầng phù hợp một drain tốt cho request ngắn trong cửa sổ đo. Nếu hệ thống có WebSocket/gRPC stream dài chưa được tính, **chưa đủ** kết luận tất cả session đều được bảo toàn.

### 15.2. Ví dụ lỗi (số liệu giả định)

| Mốc | B1/Orchestrator | Proxy | Người dùng |
| --- | --- | --- | --- |
| 11:00:00 | B1 running | Proxy còn B1 trong upstream set | Bình thường |
| 11:00:01 | B1 nhận SIGTERM, ngừng listener ngay | Endpoint update chưa tới P2 | Chưa rõ |
| 11:00:02 | B1 đã đóng TCP listener | P2 vẫn chọn B1 cho 12 req mới | 502 tăng |
| 11:00:03 | B1 có 7 in-flight bị hủy | P2 logs “upstream reset/refused” | gRPC UNAVAILABLE tăng |
| 11:00:05 | Pod biến mất | P2 nhận update sau đó | Tỷ lệ lỗi trở về baseline |

**Nhận định:** Nghi vấn mạnh là **backend tắt listener trước khi proxy P2 ngừng chọn nó**, cộng với in-flight không được drain. Cần xác minh PID/termination reason, trạng thái endpoint theo thời gian, config update timestamp tại P2 và backend request logs. Không nhất thiết chỉ tăng `terminationGracePeriodSeconds` là đủ nếu ứng dụng vẫn đóng ngay khi có SIGTERM; phải thiết kế cả **ngừng nhận mới, chờ propagation và hoàn tất request cũ**.

### 15.3. Công thức tính lỗi theo cửa sổ

Giả sử trong 60 giây trước rollout proxy trả 30.000 responses và 15 lỗi 5xx; trong 60 giây drain trả 30.500 responses và 320 lỗi 5xx:

~~~text
Baseline 5xx ratio = 15 / 30.000 = 0,05%
Drain 5xx ratio    = 320 / 30.500 ≈ 1,05%

Tăng khoảng 1 điểm phần trăm trong cửa sổ tương ứng.
~~~

Đây là **tương quan thời gian**, chưa đủ chứng minh mọi lỗi do drain. Phải phân nhóm **route, source, selected backend, status subtype, gRPC status và retry attempts**. So cùng cửa sổ, cùng định nghĩa response; không cộng lại các attempts như client requests.

## 16. Quy trình chẩn đoán drain theo bằng chứng

~~~text
Thay đổi add/remove/rollout backend gây lỗi hoặc latency tăng
                          |
                          v
            Chốt operation, time window, affected routes
                          |
                          v
           Backend nào đang add/drain/terminating?
                          |
                          v
           Khi nào endpoint/health đổi ở discovery?
                          |
                          v
           Từng proxy đã cập nhật pool lúc nào?
               | Chưa rõ → controller/proxy logs, config revision
               | Đã rõ
               v
           Sau mốc đó có new request/stream tới old B không?
               | Có → reuse, affinity, delayed config, LB path
               | Không
               v
           Old B còn in-flight/stream/work cần hoàn tất?
               | Có → grace, GOAWAY, reconnect/resume, job handoff
               | Không
               v
           Connection đã đóng theo protocol hay bị reset/force kill?
               | Reset/kill → SIGTERM handler, deadline, TCP trace
               | Graceful
               v
           Error rate/latency/retries trên remaining pool có tăng?
               | Có → capacity, warm-up, pool/health/timeouts
               | Không → đối chiếu SLO và dữ liệu thật của client
~~~

### Tám bước thao tác

1. **Ghi sự kiện thay đổi:** Add, remove, scale down, rolling deploy, drain thủ công hay node failure? Bắt đầu/kết thúc lúc nào, backend IDs nào, ai sở hữu operation?
2. **Khoanh triệu chứng:** Những route/tenant/client nào lỗi, HTTP/gRPC/WebSocket hay QUIC, trước hay sau mốc tắt? Ghi request ID, response/reset/deadline và baseline.
3. **Xác nhận topology:** Client→external LB→ingress/mesh→Service→backend, điểm terminate TLS, chặng L4/L7 và mỗi nơi chọn endpoint.
4. **Đọc trạng thái theo từng lớp:** Deployment/pod Ready/deletion timestamp, EndpointSlice conditions, proxy upstream eligibility/health/weight và config revision timestamp.
5. **Đo traffic mới và tồn đọng:** Requests/s, TCP connects/s, HTTP/2 streams, inflight requests, long-lived sessions và pending queue **theo backend**.
6. **Đối chiếu thời hạn và close behavior:** App SIGTERM/preStop/grace, LB deregistration delay, proxy idle/request timeout, FIN/RST/GOAWAY và lý do kill.
7. **Kiểm tra tải sau khi rút node:** Warm-up/health backend mới, capacity remaining pool, latency p95/p99, 5xx, retries và rate limit. Một rollout “Available” có thể vẫn vi phạm SLO.
8. **Đề xuất phép thử phân biệt và bàn giao:** Trình bày chuỗi nhân quả có mốc thời gian; chỉ thay **một** yếu tố trong lab/canary được phê duyệt (ví dụ grace, readiness propagation delay hoặc ứng dụng shutdown handler) rồi đo lại cùng traffic.

## 17. Các tình huống thực hành có lời giải

### Tình huống A — Pod thoát ngay khi SIGTERM, ingress còn chọn endpoint

**Bối cảnh giả định:** Deployment ba replica. Khi rollout, B1 nhận `SIGTERM` và đóng listener trong 100 ms. Controller cập nhật EndpointSlice nhanh, nhưng một ingress replica mất thêm vài giây mới ngừng chọn B1.

**Bằng chứng:** Ingress P2 vẫn ghi upstream_address=B1 trong 3 giây sau SIGTERM; B1 logs listener_closed ngay; client có spike `502/connect refused` đúng cửa sổ đó.

**Nhận định:** Vấn đề ưu tiên là **race giữa shutdown backend và propagation routing**, không phải DNS client. Hãy kiểm chứng timestamp ở B1/P2/controller và thiết kế drain hai giai đoạn: ngừng eligible trước/đồng thời có khoảng thời gian bảo vệ, vẫn giữ listener xử lý request đang được gửi, rồi shutdown khi đã an toàn. Không xem “thêm `sleep 5`” là đáp án chung nếu chưa đo propagation và grace budget.

### Tình huống B — Readiness false, HTTP/2 connection cũ vẫn tạo stream mới

**Bối cảnh giả định:** B1 bị đánh draining trong proxy pool. New TCP connections đến B1 giảm về 0; nhưng B1 vẫn nhận nhiều unary gRPC RPC sau thời điểm đó.

**Bằng chứng:** Proxy có upstream HTTP/2 connection cũ tới B1; `new_connection_rate=0` nhưng `new_stream_rate_B1` vẫn dương, B1 access log tiếp tục có RPC mới.

**Nhận định:** Drain **đã tác động đến kết nối mới nhưng chưa chặn stream mới trên connection cũ** theo policy thực. Cần kiểm tra cơ chế pool drain/reuse, GOAWAY, last stream ID và hành vi client/proxy; không đếm chỉ TCP SYN để xác nhận thành công.

### Tình huống C — gRPC bidirectional stream dài hơn grace period

**Bối cảnh giả định:** B1 giữ stream đồng bộ dữ liệu 30 phút; pod termination grace 45 giây. Rollout tạo `UNAVAILABLE` cho một nhóm client ở khoảng giây 45.

**Bằng chứng:** App ghi in-flight HTTP short requests về 0 nhưng active bidi streams còn 7; khi hết grace kubelet force kill, clients ghi stream reset.

**Nhận định:** Grace cho request ngắn **không đủ** cho stream dài. Cần thiết kế reconnect/resume, lưu cursor/transaction state và gửi tín hiệu drain/GOAWAY phù hợp; grace vô hạn không phải giải pháp bền vững. Với RPC thay đổi dữ liệu, phải có cơ chế tránh xử lý trùng khi client reconnect.

### Tình huống D — Backend mới Ready nhưng gây p99 latency spike

**Bối cảnh giả định:** Khi thêm B4, readiness HTTP 200 ngay, nhưng request đầu bị chậm vì cache, JIT và DB connections. LB phân đều lưu lượng tới B4 ngay khi health UP.

**Bằng chứng:** p99 theo backend B4 cao hơn B1–B3, B4 CPU/DB pool pending tăng; route và TLS đều đúng, 5xx ít nhưng latency SLO bị vi phạm.

**Nhận định:** Vấn đề nằm ở **warm-up/capacity readiness và traffic ramp**, không phải drain backend cũ. Cần xác định dependency thật của readiness và cơ chế slow start/canary của LB nếu có; theo dõi riêng B4 trước khi tăng weight. Không tự tạo lượng lớn request thử lên production.

### Tình huống E — External LB còn giữ kết nối sau deregistration

**Bối cảnh giả định:** B1 đã bị rút khỏi tập chọn request mới của external LB, nhưng `ss` vẫn thấy hàng chục TCP connections mở từ LB; vài session dài còn hoạt động.

**Bằng chứng:** New sessions tới B1 bằng 0, active sessions giảm chậm; traffic hợp lệ vẫn qua connections trước khi rút; sau deadline LB/app đóng có kiểm soát.

**Nhận định:** **Chưa có bằng chứng drain thất bại** chỉ vì vẫn còn `ESTABLISHED`. Cần so active requests/streams, idle connections, LB dereg delay và close codes. Nếu deadline buộc đóng cắt session dài, đó là nhánh thiết kế reconnect/grace cần xử lý riêng.

### Tình huống F — Một proxy replica stale route sau khi pod biến mất

**Bối cảnh giả định:** B1 bị xóa khỏi EndpointSlice; P1 đã cập nhật pool, P2 vẫn dùng config cũ 10 giây do lỗi đồng bộ control plane.

**Bằng chứng:** Request errors tập trung ở client được phân đến P2; P2 logs vẫn chọn B1, trong khi P1 chọn B2/B3; config revision/EDS timestamp ở P2 cũ.

**Nhận định:** Khoanh vùng vào **propagation/config synchronization của một proxy instance**, không phải mọi backend hoặc DNS đều lỗi. Kiểm tra controller→P2 event delivery, xDS/endpoint watch health và restart/reconciliation theo quy trình, tránh reload đồng loạt khi P1 còn phục vụ tốt.

### Tình huống G — Retry che lỗi drain nhưng tạo giao dịch trùng

**Bối cảnh giả định:** Client POST tạo đơn hàng; B1 hoàn tất commit nhưng connection bị reset trước khi response tới proxy. Proxy retry sang B2 và tạo đơn thứ hai, sau đó trả 200.

**Bằng chứng:** Final HTTP status 200, nhưng upstream attempts=2, business logs có hai transaction IDs cho cùng thao tác logic; request đầu B1 đã commit.

**Nhận định:** **Retry không an toàn** trên thao tác không idempotent làm mất tính đúng đắn dù biểu đồ 5xx đẹp. Phải xem retry policy, response timing và idempotency key/deduplication theo thiết kế, không chỉ tăng drain delay. Phép kiểm thử phải dùng môi trường không tạo giao dịch thật.

### Tình huống H — Scale down làm quá tải các backend còn lại

**Bối cảnh giả định:** Pool đang phục vụ ở mức tải cao. B1 rút và drain khá tốt, new requests chuyển hết sang B2/B3, nhưng hai backend còn lại tăng latency và trả 503 vì connection pool cạn.

**Bằng chứng:** Không thấy upstream requests tới B1 sau propagation; B2/B3 request rate tăng, pool pending/cpu tăng và p99 xấu đi; error theo backend mới chứ không phải B1.

**Nhận định:** Lỗi trọng tâm là **thiếu capacity khi rút backend**, không phải B1 bị xóa quá sớm. Cần tính lại replica/headroom, rolling strategy, autoscaling và giới hạn concurrent connection; drain đúng thủ tục vẫn có thể tạo sự cố nếu không đủ công suất.

### Tình huống I — TCP FIN bình thường nhưng stream nghiệp vụ mất dữ liệu

**Bối cảnh giả định:** WebSocket clients nhận close có kiểm soát khi B1 được drain; TCP không có RST và HTTP 5xx không tăng. Tuy nhiên client báo thiếu một số event realtime sau reconnect.

**Bằng chứng:** App không gửi last event ID/cursor; backend mới không biết offset event trước, consumer metrics ghi gap.

**Nhận định:** **Transport shutdown graceful không đồng nghĩa chuyển phiên nghiệp vụ lossless**. Cần cơ chế resume/replay/ack và đo event-level continuity. Nếu chỉ nhìn FIN vs RST sẽ bỏ sót tác động thật tới người dùng.

## 18. Những lỗi chẩn đoán thường gặp

1. **Thấy pod `Terminating` rồi coi nó đã ngừng nhận lưu lượng.** Proxy có thể chưa nhận endpoint update.
2. **Thấy pod `Ready` rồi coi rollout không lỗi.** Readiness không kiểm tra mọi route/tenant/stream và SLO.
3. **Thấy new TCP connections = 0 rồi coi new RPC requests = 0.** HTTP/2/gRPC có nhiều streams trên một connection.
4. **Đếm tất cả `ESTABLISHED` thành request đang chạy.** Nhiều connection có thể idle keep-alive.
5. **Xóa pod đột ngột để “thử drain”.** Force kill không tương đương planned graceful shutdown.
6. **Tăng `terminationGracePeriodSeconds` mà app vẫn tắt listener ngay.** Không sửa propagation race.
7. **Thêm preStop sleep dài mà quên nó ăn vào grace budget.** Có thể làm app không đủ thời gian xử lý.
8. **Đọc một mốc EndpointSlice rồi kết luận mọi proxy đã cập nhật.** Các consumer cập nhật bất đồng bộ.
9. **Cho rằng GOAWAY hoàn tất mọi stream.** GOAWAY chỉ là tín hiệu giới hạn stream mới, cần quan sát stream cũ.
10. **Thay đổi retries để che reset.** Có thể gây duplicate writes hoặc retry storm.
11. **Thấy HTTP 200 sau retry rồi bỏ qua attempt lỗi.** Proxy phải ghi từng backend attempt.
12. **Nhầm drain TCP với QUIC/WebSocket.** Đơn vị connection/path/stream và close semantics khác nhau.
13. **Nhìn CPU trung bình thấp rồi bỏ qua backend bận.** Có thể thread/worker/DB pool cạn hoặc LB dồn traffic vào một replica.
14. **Không đo capacity khi scale down.** Drain mượt vẫn có thể gây 503/latency ở remaining nodes.
15. **Tắt health/LB policy để ép request tới backend** khi không có phép thử được cấp quyền. Có thể làm ảnh hưởng toàn pool.
16. **Kết luận nhân quả chỉ từ cùng thời điểm deploy.** Cần upstream ID, log request/stream và packet/metrics theo thời gian.

## 19. Mẫu ghi chép kỹ thuật bàn giao

~~~text
Tên thay đổi: add/remove/scale down/rolling deploy/drain
Giờ bắt đầu/kết thúc + múi giờ, người/team phụ trách: ...
Affected host/Service/Ingress/API route; backend IDs/versions: ...
SLO baseline, người dùng/tenant/site bị ảnh hưởng: ...
Đường client→external LB→ingress/mesh→backend, L4/L7/TLS: ...
Mốc readiness/health/drain marked/terminating theo từng backend: ...
Mốc EndpointSlice/Service discovery update: ...
Mốc mỗi proxy nhận config/endpoint revision: ...
Selected upstream, new TCP connections/s, new HTTP requests/s: ...
In-flight requests, active/idle connections, gRPC/WebSocket/SSE sessions: ...
TerminationGrace, preStop duration, app SIGTERM/handler times: ...
LB deregistration delay, upstream idle/request/stream timeout: ...
Last request/stream accepted và finished ở backend cũ: ...
GOAWAY/FIN/RST/CONNECTION_CLOSE, errors/close codes: ...
Proxy 502/503/504, grpc-status, retry attempts và lý do: ...
CPU/FD/worker/DB connection pool, remaining backend capacity: ...
Health/readiness/warmup của backend mới, traffic weight: ...
T1/T2 metric snapshots và delta counter (cùng scope): ...
Log request IDs, source/proxy/backend IP, packet captures nếu cần: ...
Đã xác minh điều gì; điều gì chưa đủ bằng chứng: ...
Giả thuyết phân biệt, phép thử an toàn, action owner, rollback: ...
~~~

**Bảo vệ dữ liệu:** Log proxy/ingress, flow traces và pcap có thể chứa IP nội bộ, URL query, API keys, cookie, user identifiers hoặc payload. Chỉ thu các trường cần thiết, che secret, giới hạn thời gian và quyền truy cập. Không chia sẻ raw session tokens, mTLS private keys hoặc connection dumps nhạy cảm. Chỉ thực hiện drain/remove/restart thật theo kế hoạch đã phê duyệt; các lệnh trong bài ưu tiên đọc và quan sát.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** B1 đã bị gỡ khỏi upstream pool nhưng `ss` vẫn thấy 12 TCP `ESTABLISHED`. Có thể nói drain lỗi không?

**Đáp án:** Chưa. Có thể là connection cũ đang phục vụ hoặc idle keep-alive. Cần new request rate, in-flight requests, streams, thời hạn drain và close behavior.

**Câu 2.** Vì sao `new TCP connection rate = 0` vẫn có thể thấy new gRPC RPC trên B1?

**Đáp án:** HTTP/2 multiplex nhiều stream trên một TCP connection đã tồn tại; proxy có thể tiếp tục gửi new streams trên upstream connection cũ theo policy.

**Câu 3.** Kubernetes EndpointSlice báo `terminating=true, serving=true, ready=false`. Có phải app đã dừng xử lý mọi request?

**Đáp án:** Không. Điều kiện có thể thể hiện endpoint đang rời pool nhưng còn khả năng phục vụ in-flight work. Cần đo trạng thái app, request/stream và hành vi các proxy tiêu thụ endpoints.

**Câu 4.** `preStop` ngủ 25 giây, `terminationGracePeriodSeconds=30`. Có chắc app còn 30 giây xử lý SIGTERM không?

**Đáp án:** Không. PreStop dùng chung grace budget; nếu hook chiếm 25 giây thì ứng dụng có thể chỉ còn thời gian rất ngắn trước khi bị force kill.

**Câu 5.** Ngay khi SIGTERM, app đóng listener; một ingress cập nhật endpoint chậm thêm 3 giây. Triệu chứng dự kiến?

**Đáp án:** Ingress có thể còn chọn backend đã đóng listener, gây connect refused/reset và 502 cho request mới. Cần log selected upstream, propagation timestamps và shutdown handler.

**Câu 6.** HTTP/2 server đã gửi GOAWAY. Có đủ kết luận tất cả RPC đã hoàn tất không?

**Đáp án:** Không. GOAWAY là tín hiệu quản lý connection/stream mới; các stream đã tồn tại có thể vẫn chạy. Cần in-flight stream metrics và kết quả/trailers.

**Câu 7.** WebSocket bị đóng có close handshake bình thường và không có HTTP 5xx; người dùng vẫn thiếu event. Vì sao?

**Đáp án:** Graceful transport shutdown chưa bảo đảm chuyển session/cursor hay replay dữ liệu. Cần kiểm tra event IDs, reconnect và continuity nghiệp vụ.

**Câu 8.** B4 mới được đánh Ready nhưng p99 tăng mạnh khi LB chia lưu lượng tới B4. Hướng điều tra?

**Đáp án:** Warm-up readiness, cache/JIT, DB pool, resource limits, slow-start/canary và capacity của B4. Readiness 200 không chứng minh tất cả tài nguyên đã nóng.

**Câu 9.** Retry khi B1 reset làm client cuối cùng nhận 200. Có thể coi không có mất mát không?

**Đáp án:** Chưa. Phải xem upstream attempts, response gốc, idempotency và liệu thao tác đã commit tại B1 trước khi retry sang B2 hay chưa.

**Câu 10.** B1 drain đúng quy trình, nhưng B2/B3 xuất hiện 503 và p99 xấu sau scale down. Hướng nghi vấn?

**Đáp án:** Remaining pool thiếu capacity hoặc dồn tải không đều; xem concurrency, CPU, worker/DB pool, requests/s theo backend và rollout strategy, không chỉ B1.

**Câu 11.** `kubectl rollout status` báo thành công. Có chứng minh gRPC streams cũ không bị cắt không?

**Đáp án:** Không. Đó là trạng thái Deployment theo orchestrator. Phải đọc stream close/reset, client errors, deadline và business continuity.

**Câu 12.** Một TCP RST xuất hiện trong cửa sổ drain. Có thể chỉ từ đó quy lỗi cho app B1?

**Đáp án:** Không. RST có thể do peer, proxy, firewall hoặc stack. Cần capture hai đầu, source/dest, NAT và log shutdown.

**Câu 13.** Vì sao external LB vẫn giữ flow cũ tới B1 sau khi deregister có thể là hành vi bình thường?

**Đáp án:** Connection tracking/affinity và drain policy có thể duy trì flow đã thiết lập để kết thúc, trong khi ngừng chọn B1 cho flow mới. Cần phân biệt active và new traffic.

**Câu 14.** Khi B1 đã bị remove khỏi Kubernetes Service, vì sao một sidecar vẫn có thể dùng endpoint cũ trong thời gian ngắn?

**Đáp án:** Endpoint updates phân phối bất đồng bộ; sidecar có thể còn cached cluster config, connection pool hoặc long-lived connections. Kiểm tra EDS/config revision timestamps và request routing.

**Câu 15.** QUIC HTTP/3 có được kiểm tra drain đầy đủ chỉ bằng `ss -tan` và TCP 443 không?

**Đáp án:** Không. QUIC hoạt động qua UDP và có connection IDs/streams riêng; cần telemetry QUIC/HTTP3, LB path và close/reconnect metrics.

**Câu 16.** Vì sao PDB không thể thay thế graceful shutdown ứng dụng?

**Đáp án:** PDB điều tiết một số voluntary evictions; không triển khai cơ chế ngừng request mới, chờ stream cũ, close sockets hay lưu trạng thái công việc.

**Câu 17.** Khi đo drain, vì sao phải ghép logs theo selected backend và request ID thay vì chỉ nhìn tổng 5xx?

**Đáp án:** Tổng 5xx không phân biệt backend lỗi, proxy stale route, timeout phía client hay capacity thiếu. Selected upstream, attempts và timeline cho biết chặng gây lỗi.

**Câu 18.** Bộ đếm active connections giảm từ 100 xuống 20, nhưng in-flight requests giảm từ 5 xuống 0. Có thể suy đúng 80 request đã hoàn tất không?

**Đáp án:** Không. Connection count và request count là hai đơn vị khác nhau, có idle connections, keep-alive và HTTP/2 multiplexing; chỉ dùng metric request-specific để xác nhận hoàn tất request.

## 21. Bài thực hành tổng hợp

Trong **lab được cấp phép**, mô phỏng một proxy và ba backend B1/B2/B3. Sử dụng traffic GET không gây tác dụng phụ, thêm một stream dài giả lập nếu có môi trường phù hợp. Chuẩn bị hai bản timeline: (A) B1 được đánh draining, proxy ngừng phân phối mới rồi mới đóng listener; (B) B1 đóng listener trước khi một proxy replica nhận cập nhật pool.

Trong mỗi timeline, ghi **thời điểm readiness/EndpointSlice hoặc health thay đổi**, **proxy route revision**, **new TCP connection rate**, **new HTTP request/stream rate**, **in-flight count**, **active session count**, **FIN/RST/GOAWAY**, **5xx/RPC errors**, **selected backend và request IDs**. Khi thêm B4, đo readiness và p99 riêng của B4 trong giai đoạn warm-up trước khi tăng traffic weight.

Viết hai giả thuyết cạnh tranh cho mỗi lỗi (ví dụ **proxy cập nhật chậm** so với **backend tự ngắt in-flight**), nêu một phép đo phân biệt không thay đổi nhiều biến. Kết luận đạt yêu cầu khi người học chứng minh bằng dữ liệu sự khác nhau giữa **ngừng chọn backend cho yêu cầu mới**, **hoàn tất request/stream cũ**, **đóng connection**, **giữ đủ capacity sau rollout** và **bảo toàn chức năng nghiệp vụ**; không cần tắt proxy, force kill hoặc tạo tải nguy hiểm trên hệ thống sản xuất.
