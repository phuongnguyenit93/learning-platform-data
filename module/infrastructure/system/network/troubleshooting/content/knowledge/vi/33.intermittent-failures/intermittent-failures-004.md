# Phân tích lỗi sau thời gian rỗi hoặc khi mở kết nối đầu tiên

Một API gọi thành công khi có lưu lượng liên tục, nhưng sau 10–15 phút không hoạt động, yêu cầu đầu tiên thường gặp `Connection reset by peer` hoặc timeout; gọi lại ngay thì thành công. Một hệ thống khác có triệu chứng trái ngược: sau khi ứng dụng khởi động, request đầu tiên chậm 2–5 giây, những request sau chỉ 50 ms. Hai mẫu cùng được gọi “lỗi gián đoạn” nhưng có cơ chế rất khác. Mẫu thứ nhất gợi ý **kết nối đã tồn tại nhưng trạng thái ở một chặng bị xóa hoặc hết hiệu lực**; mẫu thứ hai gợi ý **các công việc chỉ phát sinh lúc tạo kết nối/khởi tạo lần đầu** như DNS, ARP, TCP/TLS, tải cấu hình, tạo connection pool hoặc cold start backend.

Bài thuộc chương **Lỗi gián đoạn** của module **NETWORK_TROUBLESHOOTING**. Mục đích là xây dựng quy trình **xác định triệu chứng → định lượng thời gian rỗi và mức độ lặp lại → kiểm DNS/IP/routing/TCP/TLS/HTTP → đối chiếu packet capture, log, metrics và cấu hình → xác nhận nguyên nhân**. Không đổi timeout, route, firewall, NAT hay restart service theo phỏng đoán khi chưa đo được điểm mất trạng thái hoặc nguồn của chi phí kết nối đầu tiên.

> **Phạm vi:** Các tên `api.lab.test`, `db.lab.test`, IP `10.20.1.10`/`10.30.2.25`, public IP `198.51.100.20` và thời gian/metric trong bài đều **giả lập để học**, không phải dữ liệu của một hạ tầng đang chạy. Lệnh probe hoặc packet capture phải dùng **máy, interface, tài khoản cloud/VPN, service và khoảng thời gian có quyền**. Tạo connection, chạy health check, thay keepalive, sửa NAT state hoặc bật debug trên production là thay đổi có tác động; chỉ thực hiện với owner, phạm vi, giới hạn tải, bảo mật và kế hoạch rollback.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **idle-reuse failure**, **first-new-connection failure**, **first-request cold start**, **periodic flap** và **tail latency spike** bằng tín hiệu đo.
2. Định nghĩa khoảng rỗi theo **connection**, **application request**, **gRPC stream**, **NAT mapping**, **VPN tunnel** hoặc **backend instance**; không dùng “15 phút không có request” làm mặc định cho mọi hop.
3. Lập timeline từ **request cuối cùng thành công → khoảng rỗi → request đầu tiên lỗi → retry/thành công**, phân biệt event time và ingestion time.
4. Giải thích state/timeouts ở **client pool, proxy/load balancer, firewall/conntrack, NAT gateway, server, TLS session, DNS cache và ARP/Neighbor Discovery**.
5. Phân biệt **TCP keepalive**, **HTTP/1.1 keep-alive**, **HTTP/2 PING/gRPC keepalive**, **application heartbeat**, **NAT keepalive** và **pool idle eviction**.
6. Đọc gói **SYN/SYN-ACK/ACK, FIN, RST, retransmission, ACK-only probe, TLS ClientHello** theo đúng 5-tuple, source/dest và thời điểm; hiểu giới hạn của packet capture.
7. Phân tích nguyên nhân **DNS cache/negative cache, IPv4/IPv6 fallback, TLS full vs resumed handshake, lazy pool init, backend scale-from-zero** gây chậm ở request đầu.
8. Chẩn đoán **JDBC/HikariCP, JDK HttpClient, Apache HC, OkHttp, Reactor Netty, gRPC**, Kubernetes Service/sidecar, VPN/IPsec và cloud NAT/LB khi có idle threshold.
9. Thiết kế kiểm thử **một biến mỗi lần**, có baseline và đối chứng, không tạo traffic không được phép hoặc làm tăng retry storm.
10. Viết báo cáo root cause phân biệt **sự kiện quan sát, cơ chế đã chứng minh, phần còn thiếu, change/rollback và hậu kiểm**.

## 2. Năm mẫu lỗi thời gian thường gặp

| Mẫu quan sát | Khi lỗi xuất hiện | Giả thuyết ưu tiên | Không được kết luận vội |
|---|---|---|---|
| **Idle-reuse failure** | Request đầu trên **socket đã mở từ trước**, sau khi im lặng N phút | LB/firewall/NAT idle state hết; server đóng idle; pool reuse socket stale | “DNS fail” nếu không có DNS lookup mới |
| **First TCP connection failure** | SYN đầu tiên thất bại, lần mở TCP sau thành công | Route/ARP/ND first-packet, firewall/NAT state, SYN retransmit, LB target, routing convergence | “HTTP app lỗi” khi chưa có HTTP |
| **Cold first request** | Request đầu sau start/deploy/wake-up chậm, socket mới nhưng không nhất thiết lỗi | DNS/TLS handshake, lazy initialization, pool creation, JIT, DB connection, scale-to-zero | “Network latency” khi CPU/app init chiếm phần lớn |
| **Periodic flap** | Gián đoạn tại chu kỳ xấp xỉ cố định bất kể traffic | BGP/VPN rekey, DHCP lease, secret/cert rotation, LB health transitions, scheduled jobs | “Idle timer” nếu vẫn có lưu lượng |
| **Burst-dependent failure** | Sau quiet period hoặc đột ngột sau burst, nhiều requests đồng thời thất bại | Pool/DB exhaustion, thundering herd, cache expiry đồng loạt, connection creation limit | “Cần tăng timeout” khi bottleneck capacity chưa rõ |

**Đường chẩn đoán đầu tiên:** hỏi **kết nối TCP mới hay được tái sử dụng?** Nếu socket đã tồn tại, DNS/TCP connect/TLS handshake *có thể không* xảy ra ở request đang lỗi. Nếu là new connection, cần đo các bước **trước khi gửi HTTP request**. Nhiều client libraries tự retry/connect lại khiến log ứng dụng chỉ có một logical call nhưng packet trace có nhiều attempts.

### 2.1. Từ “sau thời gian rỗi” phải chốt thời gian rỗi của cái gì

```text
Logical HTTP requests:
  t=00:00 request success
  t=00:12 no application request for 12 min
  t=12:01 request fails
  t=12:02 retry succeeds

But under the hood:
  TCP keepalive probes?           perhaps yes
  HTTP/2 PING?                    perhaps yes
  LB connection idle timer?       perhaps 10 min
  NAT mapping timer?              perhaps another value
  DNS cache TTL?                  maybe expired during quiet period
  Backend pod remained running?   maybe scaled down
```

Không đồng nhất các đồng hồ. Một thiết bị xem *idle* là **không có data packets trên connection**, thiết bị khác tính **last packet**, gRPC/proxy có thể có **max connection age** bất kể traffic, một số LB bỏ qua TCP keepalive ACK khi áp application idle timer. Tìm tài liệu/config/telemetry của **đúng sản phẩm/version** và đo thực tế, không áp một con số “10 phút là mặc định của mọi LB”.

## 3. Sơ đồ nhiều tầng: trạng thái có thể mất ở đâu?

```text
Java/Browser client
  HTTP pool -> cached DNS -> TCP socket/TLS
      |
      | source network / NAT mapping
      v
  Enterprise firewall / cloud security device
      |
      | LB frontend connection state / idle or max-age timer
      v
  L4/L7 load balancer, ingress gateway, reverse proxy
      |
      | backend TCP connection pool (separate state)
      v
  Kubernetes Service / Pod / app server
      |
      | JDBC pool / DB proxy / database
      v
  Database
```

**Hai kết nối độc lập** có thể tồn tại ở proxy L7: client→proxy vẫn sống, proxy→backend đã bị đóng; hoặc client→proxy bị idle-closed nhưng backend pool vẫn healthy. Một gRPC channel giữ một TCP/HTTP2 connection lâu, có nhiều streams. Với UDP/QUIC, trạng thái kết nối/idle timeout và NAT mapping có quy tắc **khác TCP**.

| Thành phần | Loại trạng thái | Tín hiệu khi hết hạn |
|---|---|---|
| Client HTTP pool | Socket idle, max lifetime, validation | Reuse stale socket, EOF/RST, transparent retry |
| TCP endpoint | ESTABLISHED/CLOSE_WAIT/FIN_WAIT, keepalive timers | FIN/RST, send failure, retransmissions |
| NAT/conntrack | 5-tuple/translation và idle timers | Drop packet hoặc mapping mới/khác |
| Stateful firewall | Flow session, policy state | Mid-flow packet bị drop; new SYN có thể được phép |
| L4 LB | Frontend connection, backend flow, idle/max-age | RST/FIN hoặc silent drop tùy sản phẩm |
| L7 proxy | HTTP keep-alive/h2 streams, upstream pool | 502/503/504, upstream reset/EOF |
| TLS | Session tickets/PSK/session cache, cert/trust state | Full handshake thay resumed hoặc verify error |
| DNS | Positive/negative cache, address selection | Re-resolve, chọn địa chỉ khác, timeout/resolver failure |
| ARP/ND | IP→MAC neighbor entry | ARP/NS cho packet đầu, thất bại với stale next hop |
| VPN/IPsec | IKE SA/Child SA, NAT-T mapping, DPD/rekey | SA expired/rekey race, chậm first data |
| Backend runtime | Pod/VM scale state, process/class loading, DB pool | Cold response, queue/pool acquisition |
| DB session | TCP/JDBC connection idle, server wait_timeout | “server has gone away”, invalid pooled connection |

## 4. Định nghĩa kết quả quan sát: lỗi, chậm và tự phục hồi

Một **lỗi** có thể là HTTP client exception không có response, HTTP 502/503/504 từ proxy, gRPC `UNAVAILABLE`/`DEADLINE_EXCEEDED`, SQL timeout, TLS handshake fail hoặc user-facing timeout. Ghi **ai phát lỗi**; HTTP 504 là response từ một proxy/server, không giống client-side socket timeout.

- **Lỗi giao thức:** TCP không established, TLS alert/verify error hoặc HTTP status tương ứng.
- **Chậm:** phân vị latency tăng nhưng request có thể vẫn thành công; phải biết phần tăng nằm ở DNS, connect, TLS, TTFB hay xử lý app.
- **Tự phục hồi:** retry/new socket/backend khác giúp thành công, nhưng **chưa định vị root cause**. Retry có thể làm ẩn first-attempt failure và nhân tải.
- **Lệch từng node:** chỉ một Pod/VM/zone/IP family lỗi; hệ thống tổng vẫn hiển thị healthy vì tỉ lệ thành công cao.
- **Gián đoạn khó tái hiện:** log có sampling, packet capture không nằm đúng interface hoặc sự kiện có thời gian ngắn; cần thiết kế telemetry trước khi thử sửa.

### 4.1. Một timeline tối thiểu

```text
UTC event                  Source/proxy/backend evidence
10:00:00.100               Last request 200, same TCP connection C1
10:00..10:10               No HTTP request; check other packets/keepalive
10:10:00.000               LB idle timer may have expired (hypothesis)
10:12:00.120               Client reuses C1, sends HTTP request
10:12:00.124               Receives RST or EOF / proxy 502
10:12:00.210               Client opens C2 and retries
10:12:00.330               New TCP+TLS complete, HTTP 200
```

Đây là **mô phỏng**, chưa đủ chứng minh LB đóng. Để nâng lên root cause cần biết **RST/FIN phát từ đâu, LB logs/config/counters, client C1 age, 5-tuple và backend path**. Nếu packet capture chỉ có RST trên client, nguồn RST trong IP header có thể bị NAT/proxy giả lập/chuyển tiếp; chỉ dựa vào IP source của RST **chưa chứng minh thiết bị vật lý phát nó**.

## 5. Thiết kế thí nghiệm: điều tra ngưỡng rỗi có kiểm soát

### 5.1. Một biến mỗi lần, tránh nhầm với rollout

1. Ghi một **logical request** thành công, kèm connection ID, remote IP:port, source port, TLS/HTTP version và timestamp.
2. Để connection thực sự **idle** trong khoảng N theo yêu cầu test; xác nhận không có app/heartbeat/keepalive từ phía khác làm reset timer.
3. Phát **một request được phép** trên cùng client/connection khi khả thi, ghi latency/error và attempt count.
4. Nếu lỗi, đối chứng **mở connection mới** theo một cách có kiểm soát, giữ cùng hostname/IP, method và policy.
5. Lặp ở các ngưỡng 30s, 2m, 5m, 10m, 15m nếu thích hợp, không tăng rate/burst bất thường; điều chỉnh theo thời gian sự cố thực, không coi các ngưỡng minh họa là giá trị provider.
6. So **một client khác/subnet khác** nhưng tương đồng thư viện và đích; tách yếu tố local NAT, Wi-Fi, VPN, endpoint pool.
7. Lặp một lần khi **traffic liên tục** nhưng cùng thời lượng: nếu chỉ lỗi sau idle, tăng ưu tiên idle-state hypothesis.
8. Xác minh kết quả với **server/proxy logs**, không chỉ HTTP client status; một retry thành công có thể che attempt đầu lỗi.
9. Tài liệu hóa **từng version/config/policy**, tránh thay nhiều biến cùng lúc.
10. Có tiêu chí dừng, tránh tạo traffic liên tục vào hệ thống nhạy cảm, có owner phê duyệt và rollback.

### 5.2. Ma trận thử nghiệm minh họa

| Thử nghiệm | Thời gian rỗi | Connection sử dụng | Kết quả giả lập | Ý nghĩa |
|---|---:|---|---|---|
| A | 30 s | Reuse C1 | 200 | Không chứng minh ngưỡng tối đa |
| B | 5 min | Reuse C1 | 200 | Kết nối còn sử dụng được ở lần đo |
| C | 11 min | Reuse C1 | EOF/connection reset | Nghi idle state/peer close |
| D | 11 min | Fresh C2 | 200 | Giảm ưu tiên DNS/route/server-down tổng quát |
| E | 11 min | Reuse C1 + heartbeat được duyệt | 200 | Hỗ trợ idle mechanism, chưa định vị hop |
| F | 0 min | Fresh C3 | 2s chậm, 200 | Có thể là cold connect/TLS/DNS thay vì stale reuse |

Để kiểm tra mốc thời gian, tránh kết luận chỉ từ một lần: có jitter, server rollouts, backend selection và GC pauses. Cần **nhiều lần thử, cùng nguồn, cùng IP/route, có correlation** và phân tích độ biến thiên, nhưng không làm probe gây tác động sản xuất.

## 6. TCP keepalive, HTTP keep-alive và heartbeat: ba cơ chế khác nhau

### 6.1. HTTP keep-alive có nghĩa gì?

Trong HTTP/1.1, *persistent connection* (thường được gọi HTTP keep-alive) cho phép **nhiều HTTP requests dùng một TCP connection** thay vì mở TCP mới mỗi lần. Từ “keep-alive” ở đây **không bảo đảm phát packet định kỳ**. Khi request kết thúc và application im lặng, socket có thể hoàn toàn không có traffic suốt thời gian idle.

HTTP/2/gRPC cũng có **một connection dài với nhiều streams**, nhưng stream không hoạt động không có nghĩa TCP channel được gửi PING. HTTP connection pool của client có thể giữ socket quá lâu so với một proxy/LB.

### 6.2. TCP keepalive là probe ở lớp transport

TCP keepalive của OS (khi được bật trên socket và được hỗ trợ) có thể gửi các probes khi connection idle, để phát hiện peer/path không còn đáp ứng. Linux thường có các tunables:

```bash
# Chỉ đọc, không thay sysctl production
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
sysctl net.ipv4.tcp_user_timeout
```

- `tcp_keepalive_time`: khoảng idle trước probe đầu, trong đơn vị giây trên Linux.
- `tcp_keepalive_intvl`: thời gian giữa probes khi không có phản hồi.
- `tcp_keepalive_probes`: số lần probe thất bại trước khi TCP đánh giá peer không còn.
- `tcp_user_timeout`: giới hạn thời gian dữ liệu đã truyền nhưng **chưa được ACK** theo semantics Linux, **không phải TCP keepalive idle interval**.

Giá trị thực có thể khác giữa OS, container host, socket options và JVM library. Các defaults Linux lịch sử có thể dài nhiều giờ, **không nên giả định chúng nhỏ hơn idle timeout của cloud LB**. Một socket có thể dùng `SO_KEEPALIVE` nhưng runtime/app hoặc thiết bị trung gian vẫn có idle policy riêng.

### 6.3. HTTP/2 PING, gRPC keepalive và heartbeat ứng dụng

- **HTTP/2 PING/gRPC keepalive:** kiểm connection transport liveness, tạo frames theo chính sách gRPC/channel; server/proxy có thể giới hạn tần suất PING và gửi `GOAWAY` / `ENHANCE_YOUR_CALM` nếu client gửi quá nhiều.
- **Application heartbeat:** một HTTP request hoặc message nghiệp vụ theo định kỳ; có thể đi qua nhiều hop/proxy khác HTTP/2 PING, song tăng traffic/tải.
- **NAT keepalive:** mục đích duy trì một translation/flow state theo mapping/protocol và thiết bị; gửi packet **không bảo đảm** mọi LB/firewall/app idle timer đều xem packet ấy là “activity”.
- **OS TCP keepalive:** thường là packet transport không lộ ở app access logs như một request; có thể không reset application-level idle timer.

Một cách phòng tránh hợp lý là **đồng bộ client pool idle eviction nhỏ hơn thời điểm server/proxy chắc chắn đóng và chủ động kiểm tính hợp lệ của socket trước reuse**, nếu library hỗ trợ. Đừng bật heartbeat 1 giây cho hàng triệu connections để “giữ chúng sống” mà chưa đo tải, quotas, middlebox policies và yêu cầu bảo mật.

### 6.4. Bẫy: keepalive phát quá ít để ngăn state bị xóa

```text
App requests:              one every 12 minutes
Stateful firewall idle:     around 8 minutes (example only)
OS TCP keepalive first:     around 2 hours (example only)
Client HTTP pool eviction:  around 30 minutes (example only)

At 12 minutes:
  client has socket C1
  firewall no longer tracks C1
  client sends HTTP data on C1 -> mid-flow packet dropped/rejected
  client retries on NEW TCP C2 -> firewall creates new state
```

Ở mô hình này, “TCP keepalive đã bật” **không có hiệu lực thực tế trước 12 phút**, vì probe đầu chưa đến. Cần xác minh TCP keepalive thực được bật cho socket, các timeout effective và firewall session counters. Không dùng các con số trên như giá trị mặc định của sản phẩm thật.

## 7. Idle close có FIN/RST và silent drop: ba hiện tượng cần tách

### 7.1. Peer đóng kết nối sạch bằng FIN

```text
TCP connection C1 established
           |
Server/LB idle policy decides close
           |
           +-- sends FIN --------------------------> Client receives FIN
                                                        |
                                                        +-- pool should stop reuse
```

Nếu pool theo dõi FIN và xóa connection đúng thời điểm, request sau có thể mở socket mới mà user **không thấy lỗi**. Nếu FIN đến muộn hoặc race với một request mới, client có thể gặp EOF, broken pipe hoặc request error. Một FIN từ phía server **không tự chứng minh** timeout ở server process; middlebox/LB có thể đóng frontend.

### 7.2. Middlebox gửi RST hoặc endpoint đã mất connection

Một số thiết bị đóng connection bằng TCP RST khi idle state hết hoặc khi thấy packet không khớp session hiện có. Client có thể gặp `ECONNRESET`, `Connection reset` hoặc `SocketException`. **Source IP của RST có thể được thiết bị mạng giả dạng như peer** và có NAT/proxy, vì thế RST từ IP server **chưa đủ** chứng minh server app phát RST; cần captures/telemetry ở nhiều điểm.

### 7.3. Silent drop làm timeout lâu hơn RST

Nếu NAT/firewall mất state rồi **im lặng drop** data packet của established TCP connection:

```text
C1 client sends HTTP request bytes (PSH, ACK)
       |
Firewall no longer has connection state for C1
       |
Packet dropped silently
       |
Client retransmits unacknowledged TCP data
       |
Read/write/request deadline expires
```

Ở đây, client không nhận FIN/RST, có thể ném `SocketTimeoutException` hoặc request deadline. Capture ở client thấy retransmissions, nhưng **không biết chính xác hop nào drop** nếu chưa có capture/counter trước–sau firewall. Cần phân biệt silent drop với backend đang xử lý rất chậm: nếu server thực sự nhận HTTP request và **ACK đầy đủ request bytes**, nhưng không trả HTTP, ưu tiên server queue/application delay.

### 7.4. FIN/RST và timer race trong first-after-idle

```text
At t=300s: proxy queues FIN (or triggers idle close)
At t=300s+1ms: client sends first request after idle
At t=300s+2ms: client receives FIN/RST
At t=300s+30ms: new connection can succeed
```

Đây có thể là **race condition** giữa timer đóng connection và request mới, không nhất thiết một bug của TCP. Nếu client library có stale-connection validation/connection eviction hoặc retry transparent cho idempotent request, người dùng có thể chỉ thấy latency tăng. Đừng retry non-idempotent POST mù: server có thể đã xử lý trước khi response bị mất.

## 8. NAT, conntrack và firewall sau khoảng rỗi

### 8.1. Bảng trạng thái khác bảng định tuyến

Routing table quyết định **next hop theo IP/policy**; NAT/conntrack giữ metadata **flow/state/translation**. Việc router vẫn có route tới `10.30.2.25` không chứng minh NAT mapping của socket cũ còn tồn tại. Stateful firewall có thể từ chối **ACK/data giữa phiên** sau khi quên connection, nhưng cho phép **SYN mở phiên mới**.

```text
Client 10.20.1.10:49152 --- SNAT ---> 203.0.113.50:62001
                                  ---> Server 198.51.100.20:443

After idle threshold:
  NAT mapping client:49152 -> public:62001 expires
  Client still holds local socket ESTABLISHED
  Reused TCP data cannot use original valid translation
  New socket client:49153 -> newly allocated public:62002 succeeds
```

Dải `203.0.113.0/24` và `198.51.100.0/24` chỉ dành cho tài liệu. Một cloud NAT implementation có thể sử dụng idle timeout, port allocation và TCP state tracking khác; thiết bị có thể tự reset hoặc silently drop, không suy cùng hành vi cho mọi sản phẩm.

### 8.2. Chỉ đọc conntrack và network state khi có quyền

```bash
# Trên Linux gateway/host có conntrack tools và quyền:
# Các lệnh dưới chỉ đọc; số lượng entries có thể rất lớn.
sudo conntrack -L -p tcp 2>/dev/null | head -n 30

# Nếu không có conntrack tool:
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# Xem routes và sockets (tại đúng namespace)
ip route get 198.51.100.20
ss -tanopi
```

**Cẩn trọng:** `conntrack -L` có thể chứa nhiều tenant flows và PII/IP nội bộ; giới hạn/che đầu ra. `head` trên pipeline có thể làm `conntrack` bị broken pipe hoặc đi qua dữ liệu lớn, nhưng không xóa state. **Không dùng** `conntrack -F`, `conntrack -D` hoặc restart firewall để “làm mới bảng” production; đó là thao tác phá session hàng loạt.

### 8.3. Khi state table đầy, lỗi có thể xảy ra cả trên kết nối đầu tiên

Nếu conntrack count tiến sát max, **new SYN** có thể bị drop dù không có khoảng idle. Đây là cơ chế **capacity**, không phải một idle timer. Một request đầu sau giờ thấp điểm có thể trùng lúc batch jobs mở hàng nghìn connections; cần xem count/max, kernel messages, NAT port exhaustion, SYN drops và mức độ concurrency. Không quy lỗi cho “timeout 10 phút” khi thực tế các ngưỡng khác nhau theo tải.

### 8.4. Hairpin NAT và return path là trường hợp khác

Nếu client nội bộ gọi public IP của dịch vụ cùng mạng, NAT hairpin có thể cần DNAT/SNAT để reply đi qua stateful gateway. Nó không tự là lỗi idle. Tuy nhiên sau thời gian rỗi, mapping stale và asymmetric return path có thể lộ ra. Phân biệt **đường request/return** và **state expiration** bằng hai chiều capture; không đề xuất NAT hairpin rules mới chỉ từ một exception sau idle.

## 9. Load balancer và reverse proxy: client-facing và backend-facing timers

### 9.1. L7 proxy có thể cất giữ connection ở cả hai phía

```text
Client --- TCP C1/TLS --- L7 proxy --- TCP C2/TLS? --- App backend

Idle timers:
  C1: frontend keep-alive/idle
  C2: upstream pool idle/connection max age
  HTTP request timeout/response timeout
  HTTP/2 max streams/GOAWAY/lifetime
```

**C1 và C2 không nhất thiết cùng vòng đời**. Một L7 proxy có thể trả 502 nếu cố dùng **upstream pooled socket C2 vừa bị backend đóng**, dù frontend C1 vẫn tốt. Một TCP L4 LB có thể giữ mapping front/backend và hết idle theo connection. Tên timeout ở LB vendor khác nhau; có loại tính **connection idle time**, có loại tính **request idle/data activity** hoặc max connection duration. Phải xác nhận sản phẩm/listener/protocol/version.

### 9.2. Cách phân loại HTTP 502/503/504 sau idle

| Quan sát | Nghi vấn có điều kiện | Bằng chứng bổ sung |
|---|---|---|
| Proxy 502 ngay ở request đầu | Upstream stale connection/EOF/RST, protocol mismatch | Upstream reset detail, backend capture |
| Proxy 503, `no healthy upstream` | Target health/readiness, scale-to-zero | Endpoint health timeline, proxy flags |
| Proxy 504 sau fixed duration | Upstream response budget, backend cold start, queue | Request ID, TTFB, backend processing |
| Client `Connection reset` không HTTP code | Client-side connection bị đóng/drop | Frontend TCP capture, LB logs |
| Request đầu chậm nhưng 200 | New TLS/connection/DNS, warming backend | Step timing DNS/connect/TLS/app |
| HTTP 401/403 sau idle | Token/session expiry, refreshed credentials | Auth logs, not a TCP failure |

HTTP 503/504 là response **từ một responder**, không tự chứng minh backend đã tạo response đó. Nếu proxy/ingress trả mã, phải xem **upstream status/transport failure reason** và record backend cùng request ID.

### 9.3. Trùng ngưỡng giữa các thiết bị

```text
Client pool idle eviction:       30 min
Frontend LB idle close:          10 min
Backend app keepalive idle:       5 min
Firewall flow idle threshold:     8 min
```

Đây là ngưỡng **mô phỏng**. Request sau 12 phút có thể gặp lỗi bởi **nhiều trạng thái cùng hết hạn**; so duration của từng connection/last byte và packet path để biết timer nào thực sự tác động. Nếu proxy upstream pool chỉ giữ backend connection 2 phút nhưng frontend 30 phút, xử lý upstream race sẽ khác xử lý frontend close.

## 10. Client pool, stale socket và chủ động làm mới hợp lệ

### 10.1. Pool có thể giữ tài nguyên “còn mở” nhưng không usable

Một HTTP/JDBC pool có thể nhìn socket `ESTABLISHED` ở local host trong khi remote/LB đã đóng connection hoặc NAT state mất. **TCP state của client không phải distributed truth**; chỉ khi gửi/nhận packet hoặc có keepalive/validation phù hợp client mới phát hiện được. Một số pools cung cấp **validate after inactivity**, idle eviction, max connection lifetime hoặc ping validation trước borrow.

| Chiến lược | Tác dụng | Rủi ro nếu áp mù |
|---|---|---|
| Evict idle before downstream idle close | Giảm reuse stale sockets | Nhiều new TCP/TLS, tăng CPU/latency/port use |
| Validate stale connection trước borrow | Phát hiện một số dead sockets | Tốn RTT/validation load, không loại hết race |
| Max connection lifetime | Tránh socket quá già | Connection churn và thundering herd |
| TCP keepalive | Phát hiện dead peers/duy trì một số mapping | Không reset mọi proxy app idle timer |
| HTTP/2 PING/gRPC keepalive | Giữ transport liveness theo policy | PING quá dày có thể bị GOAWAY/ENHANCE_YOUR_CALM |
| Safe retry on connection failure | Che một số stale reuse errors | Ghi trùng nếu operation không idempotent |
| Health-check prewarming | Giảm first request delay | Che cold-start, tốn tài nguyên và có thể vi phạm auto-scaling intent |

### 10.2. Một phương án hợp lý cần căn cứ

Nếu LB **được xác nhận** đóng socket idle sau 10 phút và client pool giữ socket 30 phút, owner có thể xét idle eviction của pool **nhỏ hơn mốc LB** cộng khoảng an toàn, hoặc bật validation trên borrow. Nhưng nếu chỉ chỉnh timeout LB từ 10→60 phút mà không kiểm memory/connection quotas và security posture, có thể giữ hàng triệu sockets idle và làm tăng tải. Không có một bộ keepalive/eviction value đúng cho mọi ứng dụng.

## 11. Lần kết nối đầu tiên: DNS cache, A/AAAA và chọn backend

### 11.1. DNS cold lookup khác stale pooled connection

Sau một khoảng thời gian không gọi dịch vụ, một DNS cache có thể hết TTL. Request đầu tiên cần truy vấn resolver, có thể nhận **IP mới, timeout resolver hoặc một record AAAA khác**; request tiếp theo dùng cache nên nhanh. Đây là **first-new-connection cost** nếu có resolve, không phải bằng chứng NAT socket cũ bị xóa.

```text
t=00: DNS A api.lab.test -> 10.30.2.25, TTL 300s
t=10: cache TTL expired; no active socket
t=11: first request does a new DNS lookup
      resolver latency 1500ms / selected IPv6 endpoint unavailable
t=12: next request resolves from cache or uses alternate address
```

Nếu client **reuse socket**, nó có thể không cần lookup DNS dù record TTL hết. Ngược lại một Java/Netty/OS resolver có cache riêng; `dig` từ laptop/bastion không chứng minh JVM trên Pod cũng thấy cùng IP. Với DNS failover, cũ/nhiều A/AAAA records có thể làm tỉ lệ lỗi phụ thuộc phân bố backend, không phụ thuộc chính thời gian rỗi.

### 11.2. DNS negative cache có thể làm sự cố khó hiểu

Một lookup gặp `NXDOMAIN` hoặc resolver failure có thể được cache trong một số stacks; sau khi DNS record được sửa, client vẫn báo `UnknownHostException` cho tới khi negative cache hết. Java `InetAddress` có positive/negative caching theo security properties và JDK; Reactor Netty/OkHttp/JDK transport có thể dùng resolver khác. Không tự đặt toàn fleet DNS cache TTL=0: có thể tăng mạnh lượng truy vấn, làm resolver trở thành bottleneck.

### 11.3. Chụp timeline DNS đúng process

```bash
# Linux, read-only; chạy tại đúng host/namespace được phép
date -Is
getent ahosts api.lab.test
resolvectl status
resolvectl query api.lab.test

# Nếu có dig: quan sát câu trả lời theo resolver đã chọn
dig +time=2 +tries=1 api.lab.test A
dig +time=2 +tries=1 api.lab.test AAAA
```

`dig` tạo DNS queries (không phải quan sát thụ động), chỉ dùng khi có quyền; nó không nhất thiết dùng cùng JVM cache/DoH/custom resolver. Lưu **DNS answer, IP family, resolver, TTL, thời gian lookup, selected remote IP và kết quả TCP**. Khi cần phân biệt IPv4/IPv6 dùng đối chứng theo hostname/SNI, không dùng một IP thô rồi vô tình bỏ qua certificate validation.

## 12. ARP/Neighbor Discovery, L2 sleep và packet đầu

### 12.1. Lần đầu phải tìm MAC của next hop

IPv4 dùng ARP cho neighbor trên L2; IPv6 dùng Neighbor Discovery (ICMPv6 Neighbor Solicitation/Advertisement). Nếu neighbor cache trống/stale, packet đầu cần resolve MAC. **Trễ vài mili giây** là bình thường ở nhiều mạng; nếu ARP/ND không được trả lời, có thể dẫn đến timeout TCP hoặc packet loss cho lần đầu, trong khi lần thứ hai sau khi neighbor state cập nhật thành công.

```text
Client wants 10.30.2.25
  route lookup -> next hop 10.20.1.1 on eth0
  neighbor cache missing
  ARP who-has 10.20.1.1
  ARP reply from router MAC
  Ethernet frame with TCP SYN then transmitted to next hop
```

**ARP cho next hop**, không nhất thiết ARP trực tiếp cho IP remote. Nếu subnet đích là on-link, host có thể ARP trực tiếp remote IP. Trong VPN/TUN, ARP có thể không tồn tại trên tunnel 3-layer; phải hiểu interface type/overlay.

### 12.2. Dấu hiệu neighbor stale vs TCP idle

| Bằng chứng | Gợi ý |
|---|---|
| Delay trước SYN vì ARP resolution | L2 neighbor/next-hop, không phải socket read timeout |
| SYN đến router nhưng không tới server | Route/firewall/transit, chưa chắc ARP |
| ARP duplicate/replies MAC thay đổi | IP conflict, MAC mobility, L2 failover |
| Sau Wi-Fi sleep/roam mới lỗi lần đầu | Reassociation, power saving, DHCP/route/captive portal |
| Chỉ IPv6 sau idle fail | ND/RA lifetime, ICMPv6 filtering, IPv6 route |
| TCP connection đã established, data bị drop | Không đơn giản là ARP cold, kiểm mapping/state và neighbor path |

### 12.3. Quan sát an toàn

```bash
ip -4 neigh show
ip -6 neigh show
ip route get 10.30.2.25

# Capture có quyền trên interface cần quan sát
sudo tcpdump -ni eth0 -tttt -c 100 \
  '(arp or icmp6 or (tcp and host 10.30.2.25 and port 443))'
```

`tcpdump -i any` và packet offload có thể cho frame trùng/khác checksum; lưu interface thực, BPF filter, dropped capture count và đồng hồ. Nếu chỉ một Wi-Fi client bị lỗi sau sleep nhưng Ethernet client cùng app tốt, ưu tiên client L2/sleep/wake/VPN restoration hơn server timeout.

## 13. TCP SYN đầu: retransmission, SYN backlog và connection admission

### 13.1. Đo connect first packet

```text
t=0ms     Client SYN -> destination
t=1000ms  SYN retransmit (interval example, not universal)
t=3000ms  another attempt/retry by application
t=3020ms  SYN-ACK from backend
t=3040ms  ACK, TCP established
```

Một SYN bị drop do firewall, ARP, server SYN backlog hoặc LB target health có thể làm TCP connect chậm/timeout; **SYN retransmission schedule** do OS quyết định, không phải một giá trị cố định áp mọi Linux/Windows. Một app auto-retry ở t=3s có thể dùng **source port mới**, tạo 5-tuple khác và đi backend khác. Phải ghép individual TCP connection và attempt ID.

### 13.2. Tách SYN drop với RST (connection refused)

- **SYN không nhận SYN-ACK/RST:** route/ACL/firewall drop, return path, middlebox state, server overload; cần hai điểm capture.
- **SYN nhận RST nhanh:** không listener/wrong targetPort hoặc active reject; không cần chờ connect timeout để thấy kết quả.
- **SYN-ACK về nhưng client không ACK:** client path/host state, SYN-ACK capture/ACK route, middlebox.
- **Handshake xong nhưng TLS ClientHello không có:** client app/pool/proxy chưa gửi TLS hoặc bị queue; không quy SSL certificate.
- **Handshake và TLS OK, HTTP delayed:** chuyển app/server/DB queue, không tiếp tục suy SYN backlog.

### 13.3. Tình huống “mở kết nối đầu tiên” khi server mới được mở cổng

Sau Pod/VM start hoặc firewall policy rollout, application có thể chưa bind port, LB chưa mark healthy, endpoint chưa được gắn hoặc route chưa converge. Lần SYN đầu nhận RST/no target, vài giây sau thành công. Đọc **readiness/startup probes, endpoint publish timestamps, LB health transitions, socket listening state và rollout events**. Không coi request thứ hai thành công là bằng chứng client NAT idle state.

## 14. TLS handshake đầu, resumption và cert-path work

### 14.1. Full TLS handshake vs reused/resumed

Khi kết nối TLS mới được thiết lập, có thể phát sinh:

- TCP connect (nếu HTTPS trên TCP), proxy CONNECT (nếu có).
- TLS ClientHello/ServerHello, certificate exchange/validation, ALPN negotiation.
- CPU cryptographic work, TLS session ticket/PSK cache, OCSP stapling/cert-chain processing theo stack.
- mTLS client certificate selection/validation nếu được cấu hình.

Sau đó cùng TCP connection dùng lại **không cần handshake mới**; connection mới với TLS resumption có thể nhanh hơn full handshake nếu được hỗ trợ/đủ điều kiện. Một lần đầu sau **JVM startup/TLS cache expiry/cert rotation** có thể chậm mà mạng không mất packet.

### 14.2. Không dùng TLS failure như bằng chứng TCP fail

```text
TCP SYN -> SYN-ACK -> ACK: 20ms
TLS ClientHello -> ... -> alert: 200ms
Java error: SSLHandshakeException PKIX path building failed
```

Root cause ở trust/certificate/SNI/TLS policy, không phải connect timeout. Nếu TLS handshake timeout chỉ sau idle, còn có thể là proxy upstream stale channel/crypto CPU/PKI service delay; xem đúng **TLS hop** và certificate metadata. Debug JSSE `-Djavax.net.debug=ssl,handshake` là **bật logging**, không phải lệnh đọc thụ động; có thể ảnh hưởng hiệu năng và lộ host/cert metadata, chỉ bật khi được phê duyệt.

### 14.3. TLS 1.3 early data (0-RTT) không là cách chữa chung

TLS 1.3 có cơ chế early data ở những stacks hỗ trợ, nhưng **0-RTT có rủi ro replay** và không nên dùng cho operations có side effects nếu chưa có bảo vệ phù hợp. Dùng TLS session resumption/connection pooling theo client/provider policy, không tắt certificate validation hoặc mTLS để giảm latency first request.

## 15. Backend cold start, lazy initialization và scale-to-zero

### 15.1. Không phải mọi “first request” đều có network cause

Một Java/Spring process sau startup có thể mất thời gian ở **class loading, JIT compilation, dependency initialization, TLS keystore load, datasource pool creation, connection validation, lazy cache fill hoặc warmup CPU**. Cloud functions/containers scaled-to-zero có thể cần **start process, pull image, mount volumes, initialize runtime, register endpoint** trước khi trả lời. Khi backend đã nhận request rất sớm nhưng **chờ vài giây mới gửi HTTP headers**, không thể quy mọi latency cho TCP route.

### 15.2. Nhìn ba mốc khác nhau

```text
t0: Client starts request
t1: TCP/TLS ready, request bytes delivered to proxy
t2: Backend accepts request
t3: Backend starts executing handler
t4: Backend sends first response byte
t5: Client finishes response body

Network connection establishment = t1 - t0 (when fresh socket)
Proxy/backend queue            = t3 - t2
App processing to first byte   = t4 - t3
Response transfer              = t5 - t4
```

Với HTTP/2 connection reuse hoặc async queues, các stage có thể chồng nhau; đo bằng distributed traces và per-attempt spans. Backend scale-to-zero có thể được proxy giữ request chờ instance wake; client có thể thấy HTTP 503/504 từ gateway trước khi handler nhận request. Phải đối chiếu **autoscaler events, cold start metrics, readiness/target health và proxy response flags**.

### 15.3. Phân biệt warmup lợi và masking lỗi

Một synthetic health request 30 giây/lần có thể giữ service luôn nóng, làm triệu chứng biến mất. Điều đó **ủng hộ cold/idle mechanism**, nhưng chưa giải thích chi phí: startup, connection pool, DNS, TLS, LB hoặc NAT state. Nếu tiếp tục heartbeat vô hạn, nó có thể ngăn scale-to-zero và tăng chi phí đáng kể; cần phân tích SLO vs cost và giới hạn tải được owner duyệt.

## 16. VPN/IPsec và hybrid link: SA, DPD, rekey, NAT-T sau idle

### 16.1. Outer VPN session khác inner application connection

```text
Java client TCP to cloud private IP
         |
  enterprise routing
         |
  VPN gateway A
    IKE SA / Child SA / ESP or UDP NAT-T
         |
  Internet / NAT / firewall
         |
  VPN gateway B -> cloud backend
```

IKE SA có thể vẫn `ESTABLISHED` trong khi Child SA đã hết hạn, selector không match, NAT-T UDP mapping mất, gateway chưa khôi phục route hoặc rekey đang chạy. **VPN status Up không chứng minh inner TCP SYN đến cloud**. Nếu lần đầu sau idle kích hoạt DPD/rekey hoặc cấp Child SA mới, request đầu có thể chậm hoặc fail, request sau thành công khi đường đã khôi phục.

### 16.2. DPD và rekey không phải application heartbeat

- **Dead Peer Detection (DPD):** cơ chế theo dõi phản hồi peer trong IKE, không chứng minh inner TCP/HTTP endpoint healthy.
- **IKE/Child SA lifetimes:** có thể expire/rekey dựa trên thời gian/bytes, không nhất thiết sau “10 phút không có HTTP”.
- **NAT-T UDP mapping:** có thể hết khi UDP/4500 im lặng dù IKE control state ở gateway vẫn được hiển thị Up.
- **Route/BGP convergence:** prefix có thể mất rồi được quảng bá lại; session Up không có nghĩa effective FIB tại cloud/subnet đã phục hồi.
- **Asymmetric return:** SYN đi qua tunnel A nhưng reply theo route B có thể bị stateful gateway drop vì thiếu state.

### 16.3. Bộ bằng chứng đúng vị trí

| Vị trí | Đọc gì | Hạn chế |
|---|---|---|
| Client/branch | Route đến inner destination và source address | Không khẳng định IPsec SA healthy |
| VPN gateway A | IKE/Child SA, traffic selectors, DPD/rekey events, encrypt counters | Counter tăng chưa chứng minh cloud backend |
| WAN/NAT | UDP/500, UDP/4500 hoặc ESP metadata, NAT mapping state | Payload mã hóa, không thấy inner app |
| VPN gateway B | Decrypt counters, selector policy, next-hop | Chưa chứng minh server nhận SYN |
| Cloud route/firewall | Effective routes/flow logs đúng VPC/VNet | ACCEPT không là TCP handshake |
| Backend | PCAP TCP, TLS/HTTP log | Request đến backend không bảo đảm reply về |

**Không clear SA/restart VPN production để test**: làm gián đoạn nhiều luồng và xóa bằng chứng. Nếu cần synthetic checks qua tunnel, chọn **host/port được phép**, tần suất thấp, và giám sát ngay cả sau giờ rỗi.

## 17. UDP, DNS và QUIC/HTTP/3: không dùng mô hình TCP máy móc

### 17.1. UDP mapping thường có động học khác TCP

NAT/firewall có thể giữ UDP mapping với idle timer ngắn hơn TCP established; UDP **không có SYN/FIN/RST**. Với DNS query sau idle, packet đầu có thể bị drop do NAT mapping/route/ACL, request tiếp theo thành công do ứng dụng retransmit/query lại. Nhưng DNS timeout cũng có thể do resolver/cache/capacity, không kết luận NAT chỉ vì UDP retry.

### 17.2. QUIC không phải HTTP/2 trên TCP

QUIC dùng UDP, có handshake TLS 1.3 tích hợp, **Connection IDs**, idle timeout, path validation/migration và connection resumption theo implementation. Khi NAT UDP mapping hết sau idle:

- Một connection QUIC cũ có thể không còn đường qua tuple cũ.
- Endpoint có thể tạo mapping mới/path migration và tiếp tục nếu implementation/protocol hỗ trợ.
- Application có thể rơi về HTTP/2/TCP, khiến “retry thành công” thực ra dùng protocol khác.
- QUIC `CONNECTION_CLOSE`, idle timeout hoặc handshake timeout **khác** TCP RST/FIN.

### 17.3. Để so sánh công bằng

```bash
# Chỉ khi endpoint HTTPS được phép và curl hỗ trợ options/protocol
curl -v --connect-timeout 3 --max-time 8 \
  --http1.1 https://api.lab.test/health

# Không phải curl build nào cũng có HTTP/2 hoặc HTTP/3:
# curl --http2  https://api.lab.test/health
# curl --http3  https://api.lab.test/health
```

Ghi **HTTP version thực sau negotiation**, remote IP, IPv4/IPv6, proxy và source. Dùng TCP capture/filter cho HTTP/3 sẽ bỏ lỡ UDP/443 hoàn toàn. Một fallback từ HTTP/3 sang HTTP/2 có thể che mất mapping issue; không gán kết quả của hai transport thành một.

## 18. Java HTTP clients: reusable socket và first-call timing

### 18.1. JDK HttpClient, Apache HttpClient, OkHttp

| Client | Quan sát/config cần kiểm | Vì sao có first-after-idle lỗi |
|---|---|---|
| `java.net.http.HttpClient` | Connection reuse, `connectTimeout` và per-`HttpRequest.timeout`, cause chain | Socket pooled invalid, first new connect/DNS/TLS, total request timeout |
| Apache HttpClient 4.x | Connection request timeout, connect, socket/read, stale validation/eviction, pool stats | Lease wait hoặc stale backend socket sau idle |
| Apache HttpClient 5.x | Connection manager, `ConnectionConfig`/`RequestConfig`, response timeout, lifetime | Pool reuse/eviction và response budget khác phiên bản |
| OkHttp | `connectTimeout`, `readTimeout`, `writeTimeout`, `callTimeout`, `ConnectionPool`, `EventListener` | Reused connection closed by LB, route fallback/retry, cold DNS/TLS |
| Spring RestTemplate | **Request factory đang chạy** và underlying client | Cấu hình trên bean không dùng không kiểm soát socket thật |
| Spring WebClient/Netty | Reactor Netty `ConnectionProvider`, pending acquire, response timer, channel event logs | Pool eviction/keepalive, event-loop starvation, timeout operator |
| Feign/declarative HTTP | Underlying transport + Retryer config | Retry ngầm che attempt đầu lỗi |

Một “request đầu sau 10 phút” cần biết **library có thực sự dùng cùng physical connection C1 không**. Nếu client đã evict C1 và tạo socket mới C2, cơ chế stale C1 **không giải thích được** lỗi. Thời gian cold DNS/TLS hoặc LB admission mới đáng kiểm.

### 18.2. Cách đo ở mức event trong OkHttp

Các event như `dnsStart/dnsEnd`, `connectStart/connectEnd`, `secureConnectStart/secureConnectEnd`, `connectionAcquired`, `requestHeadersStart`, `responseHeadersStart` và `callFailed` giúp phân biệt **new connection vs reused pooled connection**. Tên sự kiện/availability khác theo version; kiểm library đang chạy. Không bật body logging interceptor ở production vì có thể ghi credentials/tokens.

### 18.3. Một request đầu lỗi nhưng người dùng không nhìn thấy

```text
Logical GET /catalog
   Attempt #1 on idle pooled TCP C1:
      write -> RST from proxy
   Attempt #2 on new TCP C2:
      connect, TLS, GET -> HTTP 200

Application UI: HTTP 200, total latency 650ms
Proxy/LB: one rejected/reset attempt + one success
```

Chỉ nhìn HTTP success rate có thể che lỗi stale socket. Cần đếm **attempts/logical request**, retries by cause và latency tail. Retry được chấp nhận hơn với GET idempotent, nhưng một POST thanh toán có side effect **không an toàn** nếu response mất sau server commit.

## 19. JDBC/DB connection pools sau idle

### 19.1. HikariCP và hai loại failure bị gọi nhầm cùng một tên

- **Pool acquisition timeout:** `HikariPool - Connection is not available, request timed out after...` nghĩa caller không mượn được connection, có thể chưa tạo network socket.
- **Stale borrowed JDBC connection:** pool trao logical connection còn sống trong bộ nhớ, nhưng server/DB proxy/LB đã đóng physical connection sau idle; query đầu gặp `Connection reset`, `Communications link failure`, `EOFException` hoặc vendor-specific error.
- **Physical connection cold creation:** pool trước đó đã giảm idle connections hoặc process vừa start, nên `getConnection` đầu phải DNS/TCP/TLS/login; thời gian tăng nhưng socket không stale.
- **DB overload/lock:** connections bị giữ vì transaction/query chậm làm pool pending tăng; lỗi đến sau giờ rỗi có thể do batch workload trùng thời điểm.

### 19.2. Các timeout HikariCP không đồng nghĩa nhau

| Hikari property | Dùng làm gì | Không đồng nghĩa |
|---|---|---|
| `connectionTimeout` | Chờ lấy connection từ pool | TCP connect timeout của JDBC driver |
| `validationTimeout` | Kiểm connection trước khi xác nhận usable | HTTP request timeout |
| `idleTimeout` | Cơ chế retire idle connections theo policy của pool | NAT/LB idle timeout |
| `maxLifetime` | Tuổi connection trong pool trước khi retire | DB statement execution timeout |
| `keepaliveTime` | Thử keepalive/validation connections idle theo chính sách Hikari | HTTP/2 PING hay OS TCP keepalive |

Không lấy một tên giống nhau rồi suy đơn vị. Một số Hikari properties tính mili giây; driver pgJDBC `socketTimeout/connectTimeout` phổ biến tính giây; MySQL Connector/J thường dùng mili giây. Kiểm phiên bản và config effective.

### 19.3. So DB server-side idle close với pool lifetime

MySQL có các cơ chế `wait_timeout`/`interactive_timeout`; PostgreSQL hoặc proxy/managed DB có thể có các timeout idle/session và cấu hình riêng. Một PostgreSQL server thường không đóng mọi TCP connection đang idle chỉ vì “mặc định 10 phút” như một số MySQL/server/proxy setup, nên **không gán một giá trị cho mọi DB**. Đối chiếu connection idle age, DB logs và query error time.

Khi database server xác nhận đã đóng idle session có FIN và pool vẫn dùng socket, có thể xét **keepalive/validation/idle eviction/max lifetime** theo owner; không “fix” bằng tăng DB idle timeout 100 lần nếu DB giới hạn số connections. Hậu kiểm cả pool reuse và DB capacity.

### 19.4. Query đầu sau idle có thể treo ở authentication/pool lazy init

```text
t=0  Hikari pool starts with minimumIdle=0 (illustrative)
t=10 minutes idle
t=10m+ request arrives -> Hikari creates physical JDBC connection
    DNS (perhaps cold) -> TCP -> TLS -> authentication -> validation
    then SQL execute
t=10m+ next request reuses same DB connection -> faster
```

Nếu lỗi đầu chỉ xảy ra khi **pool không còn idle connections** chứ không phải socket cũ stale, cách chữa khác: provision pool phù hợp SLO, tối ưu startup/auth, kiểm DB max connections và backpressure; không cần bật aggressive keepalive để giữ sockets vô hạn.

## 20. gRPC HTTP/2: channel idle, PING, GOAWAY và deadline

### 20.1. Deadline dùng để kết thúc RPC, không giữ channel sống

`DEADLINE_EXCEEDED` có thể xảy ra vì caller queue, connect/TLS, server slow hoặc retry/backoff. gRPC channel có thể ở trạng thái `IDLE`, `CONNECTING`, `READY`, `TRANSIENT_FAILURE` hoặc `SHUTDOWN` theo client API. **Chuyển từ IDLE sang CONNECTING** có thể khiến RPC đầu chậm hơn requests khi channel READY; đây không tự là lỗi LB idle close.

### 20.2. Kiểm `waitForReady` và keepalive có ranh giới

- `waitForReady` giúp RPC chờ connection/peer sẵn sàng trong một số trạng thái; **không tạo deadline** và không đảm bảo RPC sẽ thành công.
- `withDeadlineAfter(...)` giới hạn tổng thời gian RPC và có thể chịu deadline từ parent context; phải tính **remaining budget**.
- gRPC keepalive/PING policy phải tương thích **server/proxy enforcement**, vì PING quá thường xuyên có thể bị `GOAWAY ENHANCE_YOUR_CALM` hoặc disconnect.
- HTTP/2 `GOAWAY` có thể là **connection draining/max age/deploy**, không nhất thiết do keepalive abuse; đọc debug/data frame reason và timing.
- Một gRPC stream dài có behavior khác unary request sau idle; phân biệt **stream idle** vs **channel idle** vs **VPN/NAT idle**.

### 20.3. Retry phải bảo đảm idempotency

Nếu upstream đã xử lý `CreatePayment` rồi response gRPC mất vì proxy close, `UNAVAILABLE` hoặc `DEADLINE_EXCEEDED` phía client không chứng minh operation chưa commit. Không bật transparent/application/service-mesh retries đồng loạt cho write mà không có idempotency keys. Với unary read-only RPC có bounded retry trong deadline, ghi **attempt count, backoff và peer endpoint** để xem first failure có được che không.

## 21. Kubernetes, service mesh, autoscaling và rollout gây lỗi ở lần đầu

### 21.1. Service VIP không nói backend Pod nào nhận request

```text
Java Pod source
    |
  Kubernetes Service ClusterIP:port
    |
  kube-proxy/IPVS/eBPF / service-mesh routing
    |
  Pod A Ready   Pod B Terminating   Pod C Starting
```

Một request đầu sau quãng rỗi có thể được chuyển tới **Pod vừa khởi động**, chưa warm cache/pool hoặc vừa chuyển trạng thái Ready; retry sau đó đi Pod khác. Nếu Service endpoint/EndpointSlice thay đổi vì rollout/autoscaling, “lần đầu thất bại” có thể chỉ là **trùng thời điểm target health/readiness chuyển**. Kiểm timeline Pod restarts, readiness transitions, EndpointSlice, proxy endpoint state và remote Pod IP thật theo 5-tuple.

### 21.2. L7 mesh retries che lỗi upstream socket

Với sidecar/ambient gateway/ingress, client có thể duy trì HTTP/2 channel tới proxy; proxy có pooled connections tới backend. Một upstream stale socket gây `upstream reset` ở request đầu có thể được Envoy/ingress thử lại nếu route policy cho phép, tạo latency spike nhưng HTTP 200 cuối cùng.

Đọc **proxy response flags/details, upstream transport failure reason, retry count, upstream cluster/host, request ID**, thay vì chỉ nhìn mã HTTP cuối. Đừng gắn mọi `503 UF` với certificate lỗi; upstream connection refused/stale/endpoint health cũng có thể xảy ra, và tên flags thay theo proxy/version.

### 21.3. Quy tắc lifecycle của Pod

- **Startup probe:** ứng dụng có thời gian khởi động trước khi bị liveness can thiệp; không thay thế readiness.
- **Readiness probe:** giúp tránh gửi traffic đến Pod chưa sẵn sàng, nhưng probe quá hời hợt có thể báo Ready khi DB/TLS/route pool chưa usable.
- **PreStop/termination grace/draining:** backend cần ngừng nhận connection mới, xử lý các connection đã mở và thông báo proxy; một request sau idle trúng socket Pod đang terminating có thể bị reset.
- **Horizontal autoscaling/scale-to-zero:** service có thể cần warm pod/node/image, tạo connection đầu; latency thật có thể ở **backend startup**, không phải RTT mạng.
- **Node/CNI policy convergence:** eBPF/iptables/route update hoặc cloud ENI attachment có thể làm một số new flows fail trong cửa sổ ngắn sau scaling.

Không tăng readiness timeout chỉ để che lỗi. Cần backend logs, endpoint readiness và trace timing để xác định **điểm nào chưa sẵn sàng**.

## 22. Ghi lại bằng chứng từ hệ thống: bốn loại thời gian

### 22.1. Event timestamp, monotonic elapsed, log ingestion và sampling

Một log có thể mang:

1. **Event time:** khi request/packet thật phát sinh (UTC, đồng hồ host có thể drift).
2. **Duration/elapsed:** chênh lệch đo bằng monotonic clock để phân chia DNS/connect/TLS/TTFB/idle.
3. **Ingestion time:** khi collector nhận log, có thể trễ sau incident.
4. **Aggregation window:** flow log 1–10 phút hay metrics 30s/1m (tùy sản phẩm), không phải timestamp chính xác cho một SYN.

Không so thứ tự theo ingestion rồi nói proxy closed sau client request. Cần đồng bộ clock, lưu timezone, precision, request/connection ID và xử lý sampling/drop. Khi chỉ có flow logs tổng hợp, không gán chính xác một RST ở giây 03:01:23 nếu window dài một phút.

### 22.2. Log tối thiểu để phân biệt logical call và attempts

| Field | Tại sao quan trọng |
|---|---|
| Request/trace ID | Ghép client–proxy–server |
| Attempt index | Biết request đã retry ngầm hay chưa |
| Connection/socket ID | Phân biệt old C1 với new C2 |
| Local/remote IP:port, protocol | Match 5-tuple và NAT path |
| Connection age, idle since last byte | Tìm ngưỡng thay vì “gần 10 phút” |
| DNS answer/selected address family | First lookup và IPv4/IPv6 failover |
| Timers effective | Pool idle, LB idle, request budget, read/write |
| Stage durations | Pool, DNS, TCP, TLS, write, TTFB, body |
| Error class/status, cause chain | FIN/RST/drop vs TLS/HTTP/DB |
| Retry reason/backoff | Biết tự phục hồi đã làm gì |
| Backend Pod/target/zone/version | Phân biệt cold target và reused connection |
| NAT/proxy translation metadata | Ghép packets qua middlebox |
| App business outcome | Server có xử lý/commit trước response loss không? |

Không log cookie, bearer/JWT, DB passwords, raw payload chứa PII hoặc private keys; log connection IP/port cũng có thể là dữ liệu nhạy cảm theo tổ chức.

### 22.3. Biểu diễn một timeline rõ ràng

```text
Event 12:00:00.000  GET /health via C1         -> HTTP 200
Event 12:00:00.020  C1 idle begins
Event 12:08:00.020  LB idle close/forget state -> verify source
Event 12:10:00.000  GET /health attempt 1 C1   -> RST/EOF at 12:10:00.010
Event 12:10:00.030  New TCP C2 started
Event 12:10:00.065  TCP three-way handshake OK
Event 12:10:00.140  TLS complete
Event 12:10:00.210  GET /health attempt 2 C2 -> HTTP 200
```

Khi proxy logs không có connection ID, sử dụng 5-tuple + timestamp + upstream host, nhưng nhận diện rằng NAT/port reuse và HTTP/2 multiplexing có thể làm phép ghép không duy nhất. Ghi **mức chắc chắn** và giới hạn định danh.

## 23. Công cụ Linux: đọc route, sockets, TCP timers và trạng thái host

### 23.1. Chụp snapshot không thay cấu hình

```bash
date -Is
hostname
ip -brief addr
ip route get 10.30.2.25
ip -6 route show

# Socket state, timers; quyền xem PID tùy user
ss -nto
ss -tanpi

# Kernel TCP keepalive effective defaults của namespace/host
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
sysctl net.ipv4.tcp_user_timeout

# Conntrack capacity nếu có và được phép
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
```

`ss -o` cho timers (tên/ý nghĩa theo kernel), có thể giúp phát hiện retransmit/RTO, keepalive timers của socket. **Đừng suy “không thấy timer” nghĩa socket không có idle threshold tại LB**; timer trung gian không hiển thị trong OS.

### 23.2. Phép đo TCP/HTTPS có quyền

```bash
# Chỉ thử endpoint hợp lệ, tránh batch/port scan.
nc -vz -w 3 10.30.2.25 443

# Curl tạo một request mới; không đo được cùng pooled socket Java.
curl -v --connect-timeout 3 --max-time 8 \
  -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://api.lab.test/health
```

Các `time_*` của curl thường là **cumulative durations từ lúc bắt đầu chuyển giao**, ví dụ TLS phase riêng khoảng `time_appconnect - time_connect` nếu phù hợp và không proxy complication; `ttfb` có thể bao cả DNS/connect/TLS. **Không cộng trực tiếp** các cumulative values và gọi thành total. `curl` cũng có resolver/truststore/proxy khác JVM, nên chỉ làm **đối chứng**, không thay Java per-connection trace.

### 23.3. Packet capture trên đúng interface

```bash
# Ví dụ chỉ khi có quyền, interface eth0 và endpoint là mẫu.
sudo tcpdump -ni eth0 -tttt -vv -c 160 \
  'tcp and host 10.30.2.25 and port 443'

# Khi nghi DNS/UDP mới thất bại và có quyền:
sudo tcpdump -ni eth0 -tttt -c 120 \
  'udp and port 53'
```

Nếu DoH/DoT được dùng, filter UDP/53 có thể không thấy DNS; nếu service mesh/Pod chạy trên overlay, `eth0` ở host/Pod khác nhau; HTTP/3/QUIC dùng UDP/443, không có TCP SYN. PCAP có thể chứa metadata hoặc payload nhạy cảm, giới hạn số gói và retention. Capture một điểm **không** cho biết packet mất ở đâu nếu không có đối chứng chặng khác.

## 24. Windows/macOS và remote-client sleep/reconnect

### 24.1. Windows (PowerShell read-only trừ phép probe)

```powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetTCPConnection -State Established
Get-NetTCPConnection -State TimeWait

# Các lệnh tạo kết nối/test DNS, chỉ thực hiện có phép:
Resolve-DnsName api.lab.test
Test-NetConnection -ComputerName api.lab.test -Port 443 -InformationLevel Detailed
```

Khi lỗi chỉ sau laptop sleep/hibernate, ghi **Wi-Fi reassociation, DHCP renew, VPN re-establish, route metric, DNS resolver và source IP**. TCP socket có thể vẫn tồn tại trong process nhưng đường NAT/VPN đã đổi, khiến request đầu dùng stale socket. Không restart router/VPN hoặc disable security software chỉ để làm thử nghiệm khi chưa có phép.

### 24.2. macOS

```bash
date -u
ifconfig
netstat -rn -f inet
route -n get 10.30.2.25
scutil --dns
netstat -anv -p tcp
```

VPN `utun*`/Network Extension và per-app routing có thể làm route của terminal khác app đang lỗi. So network service order/source, route selection và capture từ đúng context theo quyền. Sleep/wake có thể thay IPv6 RA/ND và IP family, không mặc định “keepalive quá lớn”.

## 25. Đọc multi-point packet captures: SYN, data, reply và stale reuse

### 25.1. Bảng chẩn đoán nhanh

| Client thấy | Gateway/LB thấy | Backend thấy | Hướng suy luận |
|---|---|---|---|
| ARP/NS trước SYN rất chậm | Không có SYN tới gateway | Không có request | Neighbor/next-hop/L2 cold |
| SYN retransmits | SYN chỉ ở phía nguồn | Không có SYN | Drop giữa hai điểm, route/ACL/return path |
| SYN/SYN-ACK/ACK hoàn tất | Flow established | Có TLS handshake | TCP tốt; đo TLS/HTTP tiếp |
| Data trên **old C1**, không ACK | Không còn session C1 | Không thấy data | NAT/firewall state expired, cần xác nhận |
| Client nhận RST khi reuse C1 | LB logs idle reset | Không thấy request | L4/L7 stale connection candidate |
| Client nhận HTTP 502 | Proxy upstream reset | Backend reset/FIN | Upstream C2 stale, không phải frontend C1 |
| TCP/HTTP request đến server | Proxy/route tốt | Handler mất 5s ở init | Backend warmup/cold start |
| Old C1 fail, fresh C2 success | New connection state created | New request accepted | Hỗ trợ idle reuse, chưa chỉ tên thiết bị |
| UDP/443 first fails | NAT UDP mapping expired? | QUIC path migration/fallback | QUIC/UDP, không dùng TCP FIN/RST |

### 25.2. 5-tuple và sequence number

TCP 5-tuple gồm source IP/port, destination IP/port và protocol=6. Để khẳng định packet **cùng connection C1**, có thể dùng cùng tuple cùng thời gian, TCP sequence/ack numbers và transport/proxy IDs; NAT có thể đổi tuple giữa hai đầu. Một **new socket C2** có ephemeral source port khác hoặc tái dùng port sau một thời gian; không dùng port duy nhất để nhận diện connection không xét timestamp/sequence.

### 25.3. Packet capture không thay thế policy logs

Client thấy SYN retransmit nhưng gateway không thấy SYN có thể do interface/capture filter sai, hardware offload, BPF bị drop hoặc routing qua attachment khác. Chỉ khi **capture trước và sau một boundary**, cùng flow/time và scope đã kiểm, cộng firewall/NAT counters, mới có căn cứ mạnh để nói drop ở boundary. Không kết luận “AWS security group chặn SYN” từ một pcap duy nhất ở laptop.

## 26. Cây quyết định khi lỗi xuất hiện sau rỗi hoặc ở lần đầu

```mermaid
flowchart TD
  A["First request fails or slows after quiet interval"] --> B["Record source, dst IP:port, UTC, client version, attempt ID"]
  B --> C{"Physical connection reused?"}
  C -->|"Yes"| D["Check age, last byte, FIN/RST or silent drop on C1"]
  C -->|"No / unknown"| E["Measure pool wait, DNS, ARP/ND, TCP connect, TLS"]
  D --> F{"Old C1 fails; fresh C2 succeeds?"}
  F -->|"Yes"| G["Compare LB/NAT/firewall/server idle close; multi-point capture"]
  F -->|"No"| H["Check backend processing, HTTP response, timers and network"]
  E --> I{"TCP handshake completed?"}
  I -->|"No"| J["SYN/ARP/ND/route/firewall/return path, peer readiness"]
  I -->|"Yes"| K{"TLS and HTTP request completed?"}
  K -->|"TLS slow/fails"| L["Full handshake, resumption, trust, proxy, CPU"]
  K -->|"HTTP request delivered"| M["TTFB, cold backend, DB pool, queue, rollout"]
  H --> N["Correlate proxy and backend logs by request/connection ID"]
  G --> O["Find exact expired state owner and timer semantics"]
  J --> N
  L --> N
  M --> N
  O --> P{"Safe to retry current operation?"}
  N --> P
  P -->|"No / unknown"| Q["Do not replay writes; reconcile server outcome"]
  P -->|"Yes"| R["Bounded retries with jitter and global deadline"]
  Q --> S["Controlled change + negative/security regression tests"]
  R --> S
```

**Giải thích:** Nếu client không expose connection reuse state, không được tự nhảy sang nhánh Yes chỉ vì thời điểm trùng một idle threshold. Thu event timeline/pcap hoặc pool logs. Nếu socket C1 fail và C2 OK, nghi **stale connection**, nhưng còn phải xác định **LB, firewall/NAT, server idle close hay proxy backend socket** là nơi phát sinh. Nếu C2 cũng chậm và server backend vừa khởi động, điều tra **cold start** thay vì kéo dài keepalive.

## 27. Case study A — Client pooled connection sống lâu hơn LB idle timer

**Bối cảnh giả lập:** Ứng dụng Java dùng HTTP/1.1 keep-alive qua L4 load balancer. Client pool giữ socket idle tới 30 phút, LB được owner xác nhận xử lý connection idle sau khoảng 10 phút. Request đầu sau 12 phút nhận `Connection reset by peer`; retry GET trên TCP mới thành công.

### 27.1. Dòng thời gian có thể kiểm

```text
12:00:00  GET /products via C1                HTTP 200
12:00:01  C1 becomes idle in client pool
12:10:xx  LB idle-state transition             confirm via LB logs
12:12:00  GET /products via SAME C1            RST/EOF
12:12:00  New TCP C2 / TLS                    success
12:12:01  GET /products via C2                 HTTP 200
```

**Bằng chứng phân biệt:** client event logs có `connectionAcquired C1`, không có DNS/connect mới ở attempt đầu; PCAP ghi RST/FIN đúng C1; LB connection/idle logs/counters hoặc two-point capture khớp thời điểm; new C2 được cấp state. **Không kết luận chỉ từ “10 phút”**: một server idle close/Apache HttpClient stale pool hoặc firewall cũng có thể gây cùng triệu chứng.

**Hướng xử lý có điều kiện:** owner xét idle eviction/validation ở client sao cho kết nối cũ không được reuse sau thời điểm upstream đã đóng, hoặc phối hợp idle timers nếu design yêu cầu. Không mặc định tăng LB idle tới hàng giờ. Hậu kiểm 30s/5m/12m/20m, first-attempt error rate, latency và connection churn; đảm bảo GET retry không che error của writes.

## 28. Case study B — Firewall quên TCP state sau idle nhưng client còn ESTABLISHED

**Bối cảnh:** Client trực tiếp dùng TCP kết nối dài tới DB. Stateful firewall giữa hai phía có idle flow expiry theo policy được owner xác nhận; ứng dụng không gửi packet khi idle, TCP socket local còn `ESTABLISHED`.

```text
Client TCP C1: ESTABLISHED, no recent user data
Firewall:      state entry for C1 expired (verified counters/log)
First query:   client sends TCP data with ACK, no new SYN
Firewall:      rejects/drops mid-flow packet without state
Client:        retransmissions and socket timeout
New C2:        SYN creates firewall state -> query succeeds
```

**Chẩn đoán:** cùng TCP sequence/5-tuple C1, firewall session log `expired`, capture **trước** firewall thấy data, **sau** firewall không thấy tương ứng; new SYN C2 được phép và backend nhận query. Một `ACK` giữa flow bị drop **không** chứng minh route table sai; route có thể hoàn toàn ổn nhưng session state hết.

**Hành động:** owner đánh giá ứng dụng cần connection dài không, validation/keepalive, firewall policies, session table capacity và timer semantics. Đừng thêm rule allow-all hoặc flush state; hậu kiểm existing/idle/new connections, throughput, security control và DB query correctness.

## 29. Case study C — NAT mapping hết sau rỗi; application retry đổi source port

**Bối cảnh:** Client `10.20.1.10:49152` gọi public API `198.51.100.20:443` qua cloud NAT; sau idle lâu, reused socket bị drop, application tự mở connection mới `10.20.1.10:49153` và request thành công.

| Quan sát giả lập | C1 sau idle | C2 mới |
|---|---|---|
| Client tuple | `10.20.1.10:49152→198.51.100.20:443` | `10.20.1.10:49153→198.51.100.20:443` |
| NAT translated source | Mapping cũ không còn | New public IP:port mapping |
| Client packet | TCP data retransmits | SYN, SYN-ACK, ACK |
| External server | Không thấy request của C1 | Nhận GET và trả 200 |
| User-facing | Timeout hoặc retried | Thành công |

**Điều kiện chứng minh:** NAT connection metadata/counters cho mapping C1 đã hết, packet path hai phía của NAT, request/response timestamps và exact translated tuples. Chỉ nhìn hai source ports khác nhau **chưa đủ**: một client retry luôn mở socket mới có thể xảy ra dù không có NAT issue.

**Biện pháp:** theo owner cân nhắc client pool max idle/keepalive, NAT idle policy và connection management; so tài nguyên NAT port allocation. Không quảng bá giữ mọi connection sống vĩnh viễn, không tắt security logging hoặc tăng NAT capacity theo phỏng đoán.













## 30. Case study D — Proxy frontend sống, upstream stale gây HTTP 502

**Bối cảnh giả lập:** Browser giữ HTTPS connection tới ingress proxy; proxy dùng pool connection riêng đến backend Java. Backend đóng keep-alive idle sau 5 phút, proxy giữ upstream socket 15 phút. Sau 8 phút im lặng, browser nhận HTTP 502 nhanh; request sau 200.

```text
Browser -- frontend TCP C1 (healthy) --> L7 Proxy
                                            |
                                  reuses upstream C2
                                            |
                                 Backend closed C2 after idle
                                            |
                                Upstream reset/EOF -> HTTP 502
Next request:
    New upstream C3 -> backend -> HTTP 200
```

**Bằng chứng:** frontend TLS/TCP và request đến proxy tốt; proxy **tạo** 502 và log `upstream reset before response`/equivalent, backend không ghi nhận request HTTP của attempt đầu; capture backend-side có FIN/RST hoặc upstream C2 đã closed. C1 và C2 là **hai connections khác nhau** nên không sửa frontend idle timeout khi nguồn lỗi là upstream C2.

**Hướng xử lý:** owner cân chỉnh upstream idle eviction/validation và backend connection close/drain, retry chỉ cho operations thực sự an toàn. Hậu kiểm sau 5/8/15 phút, proxy flags, HTTP p99 và backend error count.

## 31. Case study E — MySQL đóng idle session, Hikari pool reuse socket cũ

**Bối cảnh:** DB hoặc DB proxy có idle close 10 phút theo cấu hình đã xác minh; Hikari pool vẫn giữ physical socket C1. Sau 12 phút không query, lệnh SQL đầu nhận `Communications link failure`, physical connection C2 mới thành công.

| Bằng chứng | Cách hiểu |
|---|---|
| C1 age > DB/proxy idle threshold | Có nguy cơ stale reuse |
| DB/proxy log đóng C1 ở thời điểm rỗi | Nguồn đóng đã xác định |
| Borrow từ pool trao C1 chưa được validation đủ | Pool chưa phát hiện unusable socket |
| First SQL fail và DB không nhận SQL tương ứng | Phù hợp stale session |
| Fresh JDBC C2 tạo/login/query thành công | DB reachable khi mở connection mới |

**Không suy từ exception đơn lẻ:** `Communications link failure` còn có thể do route, TLS hoặc server disconnect trong khi query. Ghép DB session IDs, connection close time và TCP captures để biết **server đã nhận/commit query chưa**.

**Hậu kiểm:** idle eviction/validation/Hikari keepalive/maxLifetime tương thích DB idle policy, không tăng số connections vượt giới hạn DB. Không retry raw INSERT/COMMIT khi outcome chưa xác định; kiểm idempotency và transaction integrity.

## 32. Case study F — JDBC đầu sau scale-up chậm do lazy physical connection

**Bối cảnh:** Spring service mới scale, pool chưa tạo physical DB connection; `getConnection` đầu phải resolve tên, TCP, TLS, DB authentication rồi mới SQL; các request sau reuse.

```text
First request after deployment:
  Hikari pool idle=0
  DNS          100ms
  TCP/TLS      250ms
  DB login     600ms
  SQL           40ms
  Total       ~990ms

Subsequent:
  Reused physical connection + SQL ~40ms
```

**Phân biệt case E:** Không có old C1 stale; request đầu tạo **connection mới đúng quy trình**. Đo pool creation duration, JDBC connect/auth, DB session logs và readiness. Đây có thể là chi phí cold start, không phải NAT drop.

**Hướng xử lý:** nếu SLO đòi, owner prewarm pool với giới hạn hợp lý, cải thiện startup/readiness và xem tổng DB max_connections trên tất cả replicas; không tạo 100 connections mỗi Pod khi DB capacity không đáp ứng.

## 33. Case study G — DNS TTL hết, new connect chọn backend lỗi

**Bối cảnh:** `api.lab.test` có A records `10.30.2.25` (unhealthy) và `10.30.2.26` (healthy) trong cửa sổ rollout. Khi có traffic liên tục client reuse TCP C1 tới .26. Sau idle, pool evict C1, process DNS refresh, attempt đầu chọn .25 và TCP SYN timeout; retry chọn .26 trả 200.

```text
Before idle:
  Reuse C1 -> backend 10.30.2.26, HTTP 200
After idle:
  Client evicts C1, resolves A records [.25, .26]
  Attempt #1 -> .25 SYN timeout
  Attempt #2 -> .26 TCP+TLS+HTTP 200
```

**Chẩn đoán:** old C1 đã đóng nên không có stale reuse. Root cause candidate là **backend selection/endpoint health** tại lần new connect. Lưu selected remote IP per attempt, DNS answer/resolver/cache source, route và EndpointSlice/LB target health trong đúng window; `dig` trên laptop không chứng minh JVM đã chọn cùng IP.

**Hậu kiểm:** owner sửa endpoint membership/health/DNS/rollout, xem IPv4/IPv6 và attempts/logical request, không ép tất cả clients DNS TTL=0 để che backend unhealthy.


## 34. Case study H — First TLS handshake chậm, kết nối reuse rất nhanh

**Bối cảnh:** Client HTTPS lần đầu sau process startup mất khoảng 1,2s, các requests tiếp theo 40ms; không có timeout exception. Client team quy kết “first TCP packet loss”.

```text
Fresh connection:
  DNS query            70ms
  TCP SYN -> SYN-ACK    25ms
  Full TLS handshake  650ms
  App TTFB            400ms
  Body                 55ms
Subsequent reused connection:
  No DNS/TCP/TLS handshake
  App TTFB + body      40ms
```

**Bằng chứng:** pcap không có SYN retransmissions, client event timing phân biệt `connect` và `secureConnect`, server/proxy certificate validation time, TLS session cache status và CPU. **Không khẳng định 650ms đều thuộc network RTT**: TLS server CPU/PKI/trust path/certificate checks có thể đóng góp.

**Biện pháp:** owner đánh giá TLS session resumption/connection reuse, truststore/chain optimization, certificate fetching, TLS termination và warmup có giới hạn; không tắt validation hoặc dùng TLS 0-RTT cho write có nguy cơ replay. Hậu kiểm first-call latency theo process startup và cert rotation, TLS correctness, không giảm security.

## 35. Case study I — Wi-Fi wake-up và ARP next-hop gây chậm TCP SYN đầu

**Bối cảnh:** Laptop hoạt động bình thường, sau sleep 20 phút thì request đầu tới corporate API chậm/timeout; request thứ hai tốt. Ethernet client cùng application không lỗi.

```text
Laptop resumes:
  Wi-Fi reassociation + DHCP/route update
  Kernel route to API: via gateway 192.168.1.1
  Neighbor state for gateway: STALE/INCOMPLETE
  ARP who-has 192.168.1.1 retransmits
  ARP reply arrives after reassociation completes
  TCP SYN finally goes out / later attempt succeeds
```

**Kết luận trong scope:** nếu delay nằm **trước khi SYN rời Wi-Fi**, nguyên nhân thuộc L2/neighbor/wake path; cloud load balancer idle state không phải giả thuyết ưu tiên. Kiểm Wi-Fi association time, DHCP renew, ARP/ND, VPN status, new source IP và PCAP. `ip neigh STALE` **không tự là lỗi**; neighbor state cần đo cùng ARP/packet evidence.

**Hậu kiểm:** làm lại sleep/wake với quyền, đo first TCP connect, LAN gateway ARP, route/VPN restore, không tự thay router/AP firmware hoặc tắt firewall nhằm “test nhanh”.

## 36. Case study J — VPN IKE Up nhưng Child SA/NAT-T phải khởi tạo lại sau idle

**Bối cảnh:** Site-to-site IPsec báo Up; sau 30 phút im lặng, SYN đầu tới cloud private service timeout, vài giây sau TCP tốt. Gateway events thể hiện Child SA rekey và NAT-T UDP mapping recovery trong khoảng first attempt.

| Tín hiệu đo | Diễn giải |
|---|---|
| IKE status Up | Control channel có trạng thái, chưa đủ cho inner flow |
| Child SA expired/rekey event | Có biến động data-plane key/state |
| Encrypt counter không tăng ở SYN đầu | Packet có thể chưa match route/selector/SA |
| NAT-T mapping event/change | Đường UDP/4500 có thể bị NAT idle expiry |
| SYN thứ hai đến gateway B/cloud backend | Đường sau recovery hoạt động |

**Kết luận:** nếu gateway logs/counters và capture chứng minh first inner packet không được encrypt/forward cho đến khi SA/state khôi phục, đây là **VPN path restoration**. Không kết luận chỉ từ trùng thời gian: có thể BGP route convergence, cloud firewall hoặc backend cold start.

**Hậu kiểm:** owner xác nhận DPD/rekey/NAT-T keepalive policy, tunnel redundancy, BGP effective routes và return path. Không clear SA, rotate PSK hoặc bật keepalive tần suất quá cao ngoài phê duyệt.

## 37. Case study K — Service scale-to-zero khiến request đầu trả 504

**Bối cảnh:** Một internal service nhận ít traffic, được phép scale-to-zero. Sau 30 phút im lặng, proxy giữ request trong khi kích hoạt Pod mới; request đầu mất 12s, gateway timeout 10s trả HTTP 504. Request thứ hai trên Pod đã Ready mất 60ms.

```text
t=00  incoming GET /report
t=00  autoscaler schedules new Pod
t=04  container starts
t=08  app and DB pool initialize
t=11  ready endpoint announced
t=10  gateway already generated HTTP 504 for first request
t=12  next request -> new ready backend -> HTTP 200 (60ms)
```

**Kết luận:** gateway 504 là một **HTTP response** do timeout chờ backend, không phải client TCP connect timeout. Pod startup/readiness, autoscaler event, proxy upstream queue và request ID xác nhận cold start path.

**Cân nhắc:** SLO vs cost: warm minimum replicas, prewarm có hạn chế, cải thiện image/runtime/connection initialization hoặc điều chỉnh timeout có tính toán. Không mặc định keepalive requests liên tục (làm mất hiệu quả scale-to-zero); không mở SG hoặc đổi DNS khi endpoint chỉ chưa Ready.



## 38. Case study L — gRPC PING quá dày bị proxy/server đóng channel

**Bối cảnh:** gRPC Java client giữ HTTP/2 connection lâu tới service mesh. Team bật PING mỗi vài giây để tránh idle timeout của LB. Sau một khoảng thời gian, logs báo `GOAWAY`/`ENHANCE_YOUR_CALM` hoặc `too_many_pings`, request đầu sau rỗi gặp `UNAVAILABLE` rồi gRPC channel reconnect.

```text
Client keepalive PING interval: very short
Server/proxy minimum accepted PING interval: longer
Connection:
  PING frames repeatedly while no RPC streams
  Server sends GOAWAY (too_many_pings, for example)
  Client RPC on draining channel fails/retries
  New HTTP/2 connection succeeds
```

**Điều cần chứng minh:** debug logs/proxy HTTP/2 GOAWAY details, client channel lifecycle, keepalive config và effective server enforcement. `UNAVAILABLE` **không tự chứng minh keepalive abuse**: có thể no healthy upstream/connection refused; phải có GOAWAY reason và timestamps.

**Biện pháp:** owner phối hợp client/server/proxy keepalive policy, idle/max-age budgets, request deadlines và số lượng channels. Không giảm PING xuống 1 giây hoặc bật retry vô hạn để che connection churn. Hậu kiểm long-idle unary/streaming RPC, channel reconnect rate và proxy CPU.

## 39. Case study M — QUIC/HTTP3 sau idle chuyển sang HTTP/2/TCP

**Bối cảnh:** Browser kết nối HTTP/3 qua UDP/443 tới public API. Khi không có traffic 15 phút, đường NAT UDP mapping biến mất; request tiếp theo trên QUIC connection cũ gặp path validation/idle failure, client cuối cùng fallback sang HTTP/2/TCP và response thành công.

```text
Original:
  QUIC (UDP/443), Connection ID Q1, NAT mapping N1

After long idle:
  NAT mapping N1 expired
  Client may attempt QUIC migration/new connection/path validation
  Some attempts timeout or fail depending implementation
  Browser fallback opens TCP/443 and negotiates HTTP/2

Observed:
  First navigation delay; final HTTP 200
```

**Không thể dùng TCP RST làm bằng chứng trong QUIC**; UDP không có RST/FIN. Cần capture UDP/443, QUIC diagnostic logs/qlog nếu được phép, proxy HTTP version telemetry và NAT state. Chỉ đo `curl --http1.1` có thể thành công mà không kiểm đường HTTP/3 lỗi.

**Hậu kiểm:** chính sách UDP idle, QUIC idle timeout/path migration, HTTPS fallback và authorization; tránh ép người dùng tắt QUIC hoặc gửi keepalive dày ngoài thiết kế.

## 40. Case study N — SYN đầu vào một target vừa xuất hiện bị drop

**Bối cảnh:** Service sau rollout chọn backend Pod mới; request đầu tới một IP:port chưa có listener hoặc network policy/eBPF rules chưa converged, SYN đầu thất bại. Retry sau 1–2 giây thành công, ngay cả khi **không có khoảng idle trước đó**.

| Bằng chứng | Tín hiệu |
|---|---|
| Request đầu tạo TCP C1 mới | Không reuse socket cũ |
| DNS/Service endpoint/Pod target | Backend vừa chuyển Ready hoặc target được đăng ký |
| Client PCAP | SYN không được ACK hoặc nhận RST tùy thời điểm |
| Pod readiness/listening | Application chưa bind port hoặc endpoint chưa sẵn |
| Request hai tạo C2 | Success sau rollout/health transition |
| Nhiều nguồn cùng lỗi | Không phụ thuộc riêng home NAT/pool idle |

**Kết luận:** ưu tiên **readiness/target admission/convergence**, không gọi là stale LB idle connection nếu chưa tồn tại old socket. Nếu client SYN tới server nhưng server RST khi listener chưa lên, kiểm process/socket; nếu SYN không tới backend, kiểm service routing/policy tại boundary.

**Hậu kiểm:** app không được đưa vào healthy target trước khi sẵn sàng; probe startup/readiness, rollouts/draining và first request success rate. Không “sửa” bằng chờ retry 10 lần nếu deployment liên tục phục vụ traffic khi chưa Ready.

## 41. Case study O — Sau idle POST đã commit nhưng response mất, retry ghi trùng

**Bối cảnh:** Payment client reuse TCP C1 sau 12 phút. Request POST tới backend thực được server nhận và commit; proxy/connection reset **khi trả response**. Client thấy timeout, tự retry POST qua new C2 và tạo hai thanh toán.

```text
Attempt #1 (C1):
  Client -> Proxy -> Backend: POST /payments with businessId X
  Backend commits payment X (server log + DB transaction ID)
  Response lost/reset at proxy/client after commit

Client:
  sees timeout; assumes "request did not reach backend"

Attempt #2 (C2):
  New TCP connection, same business action
  Without stable idempotency key -> duplicates possible
```

**Điều khác các ca stale socket:** server **đã nhận và xử lý request đầu**, nên retry không phải giải pháp an toàn chỉ vì “socket cũ bị reset”. Chốt **request/trace ID, attempt number, server arrival, DB commit status** và idempotency key; một HTTP timeout không xác nhận server rollback.

**Hành động:** idempotency key ổn định qua retry, unique constraint/reconciliation API, bounded retry theo business safety, hủy abandoned work khi thích hợp và audit. Không xóa duplicate bằng cách sửa mỗi TCP idle timeout mà bỏ qua lớp bảo vệ nghiệp vụ.

**Hậu kiểm:** fault-injection trong lab được phê duyệt, cố ý làm mất response **sau** server commit để chứng minh chỉ một kết quả business, đồng thời đảm bảo availability và security controls khi connection reuse/close.



## 42. Ba mươi nhận định sai thường gặp

1. **“Lỗi sau 10 phút chắc là LB có idle timeout 10 phút.”** Nhiều components có timers; đo actual connection state và logs.
2. **“Một lần retry thành công chứng minh DNS đã được sửa.”** Có thể new TCP/NAT state/backend selection, hoặc retry ẩn dưới client.
3. **“Không có request HTTP nghĩa TCP connection idle.”** TCP keepalive/PING/heartbeat vẫn có thể phát packet.
4. **“Bật HTTP keep-alive đồng nghĩa gửi gói định kỳ.”** HTTP persistent connections có thể hoàn toàn im lặng.
5. **“TCP SO_KEEPALIVE bật nghĩa probe sẽ chạy mỗi 30 giây.”** Interval tùy OS/socket, có thể nhiều giờ.
6. **“TCP keepalive có thể giữ mọi LB session sống.”** Một số LB dùng application request idle/max-age, không xem ACK probe là activity.
7. **“Khi thấy client socket ESTABLISHED, NAT mapping chắc tồn tại.”** TCP local state và middlebox state độc lập.
8. **“RST với source IP server chắc chắn do app server phát.”** NAT/LB/firewall có thể inject/relay RST.
9. **“FIN sau idle luôn báo lỗi ứng dụng.”** Có thể clean idle close; pool đúng phải xử lý.
10. **“Silent drop sẽ có RST rõ ràng.”** Drop im lặng thường gây retransmission và timeout.
11. **“Mất conntrack thì không thể có SYN mới thành công.”** New SYN thường tạo flow state mới.
12. **“Conntrack count gần max nghĩa mọi lỗi đều do idle expiration.”** Capacity exhaustion khác state expiry theo thời gian.
13. **“Frontend proxy TCP OK nghĩa backend TCP cũng OK.”** L7 proxy dùng upstream connection pool riêng.
14. **“HTTP 502 là response của backend.”** Gateway/proxy có thể tự tạo 502 vì upstream reset.
15. **“HTTP 504 và client SocketTimeoutException giống nhau.”** 504 là HTTP status; client exception có thể không có HTTP response.
16. **“Không thấy SYN ở client tức chưa thử network.”** Có thể reuse socket, nhưng cũng có thể capture sai interface.
17. **“First request slow chắc là TCP retransmission.”** DNS/TLS/ARP/DB pool/JIT/backend startup cũng tạo delay.
18. **“DNS TTL hết nghĩa tất cả requests phải lookup lại ngay.”** Reused socket/cache khác nhau có thể không resolve.
19. **“`dig` trên bastion chứng minh JVM đã resolve IP mới.”** Resolver/cache/context khác nhau.
20. **“ARP luôn hỏi MAC của remote server.”** Với off-subnet destination, ARP thường hỏi **next hop gateway**.
21. **“Neighbor state STALE tự chứng minh packet loss.”** Nhiều hệ thống hoạt động bình thường với STALE neighbor entry.
22. **“IKE Up nghĩa TCP private qua VPN chắc hoạt động.”** Child SA/selectors/NAT-T/route/return path khác.
23. **“BGP Established chứng minh cloud route đã cài vào FIB.”** Route có thể bị filter/không active.
24. **“TLS session resumption là bỏ qua cert trust.”** Resumption có điều kiện; không nên bypass authentication.
25. **“TLS 0-RTT luôn an toàn cho POST.”** Early data có rủi ro replay, cần quy tắc nghiệp vụ.
26. **“Pool maxLifetime là HTTP request deadline.”** Nó quản trị tuổi connection, khác request budget.
27. **“DB CommunicationsException nghĩa query chưa commit.”** Response có thể mất sau commit.
28. **“gRPC UNAVAILABLE sau idle nghĩa cứ bật retry mọi methods.”** Cần idempotency, deadline và attempt ownership.
29. **“Heartbeat 1 giây là giải pháp miễn phí.”** Có tải, chi phí, quota, bảo mật và có thể phá scale-to-zero.
30. **“Tăng mọi timeout/keepalive và restart toàn hệ thống sẽ tìm ra root cause.”** Thay nhiều biến làm mất baseline, có thể che lỗi và gây outage rộng.

**Nguyên tắc học thuật:** một timer có giá trị định hướng khi **ngưỡng thực nghiệm, connection ID và log component sở hữu timer** khớp nhau. Không biến trùng hợp thời gian thành quan hệ nhân quả mà chưa có bằng chứng packet/state.

## 43. Hai mươi lăm bài luyện tập có đáp án

**Bài 1.** HTTP/1.1 keep-alive có tự gửi request/PING mỗi phút để giữ socket sống không?

*Đáp án:* Không. Nó cho phép reuse TCP connection; cơ chế định kỳ là TCP keepalive, HTTP/2 PING/gRPC keepalive hoặc application heartbeat, mỗi loại có timer khác.

**Bài 2.** TCP client local hiển thị ESTABLISHED sau 12 phút nhưng firewall conntrack entry đã hết. Có mâu thuẫn không?

*Đáp án:* Không. Client TCP state và middlebox session state độc lập; request data trên old tuple có thể bị drop, new SYN tạo state mới.

**Bài 3.** Request sau idle gặp RST, request sau ngay đó thành công. Có đủ nói LB là nguồn RST?

*Đáp án:* Chưa. RST có thể do peer, firewall/NAT/proxy, hoặc race close. Cần two-point capture/log/counters và connection ID.

**Bài 4.** Khi server gửi FIN hợp lệ sau idle, client pool phải làm gì?

*Đáp án:* Ngừng reuse closed connection, làm mới khi cần theo contract thư viện; FIN không tự là lỗi, nhưng race với request mới có thể gây EOF.

**Bài 5.** Một proxy frontend TCP C1 giữ được 30 phút, backend socket C2 bị đóng lúc 5 phút. Request đầu sau 8 phút trả 502. Cần kiểm phía nào?

*Đáp án:* Ưu tiên upstream pool C2, backend idle close và proxy reset reason; frontend C1 vẫn có thể hoàn toàn tốt.

**Bài 6.** Firewall silently drops old TCP data sau 10 phút. Client capture thấy gì thay vì RST?

*Đáp án:* Có thể thấy TCP data retransmissions và request/read timeout, không có ACK/FIN/RST phản hồi. Định vị drop cần captures/counters nhiều điểm.

**Bài 7.** NAT connection C1 hết mapping, C2 dùng source port mới thành công. Có đủ chứng minh NAT root cause?

*Đáp án:* Chưa. Cần NAT mapping logs/counters và packet path/5-tuple; client retry mở port mới là hành vi phổ biến ở nhiều lỗi khác.

**Bài 8.** Một client gọi liên tục tốt, sau 10 phút idle lần đầu chậm 1.5s nhưng không lỗi; không có packet loss. Có thể do gì?

*Đáp án:* Fresh DNS lookup, new TCP/TLS handshake, connection pool creation hoặc backend warmup; đo per-stage timeline, tránh mặc định network drop.

**Bài 9.** HTTP client reuse socket; DNS TTL vừa hết. Request tiếp theo chắc chắn query DNS trước khi gửi không?

*Đáp án:* Không. Socket đã nối tới remote IP cũ có thể được reuse không cần DNS lookup; tùy client/resolver/pool.

**Bài 10.** IPv4 request đầu tốt, IPv6 request đầu fail sau idle. Có thể dùng IPv4 TCP capture để kết luận IPv6 tốt không?

*Đáp án:* Không. Kiểm AAAA, v6 route/ND, firewall, client address selection và remote IP mỗi attempt.

**Bài 11.** ARP who-has `10.20.1.1` trước SYN đến `10.30.2.25` nghĩa gì?

*Đáp án:* Host đang resolve MAC của **next-hop gateway** `10.20.1.1`, không trực tiếp của off-subnet server.

**Bài 12.** Wi-Fi resume, ARP cho gateway kéo dài 2s, SYN chưa phát đi. Có nên sửa cloud LB idle timeout không?

*Đáp án:* Không có cơ sở; delay xảy ra trước khi SYN ra LAN, ưu tiên L2 Wi-Fi/reassociation/DHCP/neighbor path.

**Bài 13.** VPN IKE SA Established nhưng Child SA counter không tăng khi gửi request private. Cần kiểm gì?

*Đáp án:* Route/traffic selectors, Child SA/rekey/DPD, NAT-T mapping, IPsec gateway logs và actual inner packet path; IKE control state chưa đủ.




**Bài 14.** QUIC/HTTP/3 dùng UDP/443 và lỗi sau idle. Có thể kiểm RST/FIN như TCP không?

*Đáp án:* Không. QUIC là UDP-based, cần QUIC connection ID/idle/path migration logs, UDP/NAT mapping và protocol fallback; RST/FIN là TCP.

**Bài 15.** HTTP/3 request đầu bị stall, browser fallback HTTP/2 thành công. Điều gì còn chưa biết?

*Đáp án:* Lý do QUIC/UDP thất bại, NAT UDP timeout/path validation/connection close hoặc server. HTTP/2 success trên TCP không chứng minh UDP/443 healthy.

**Bài 16.** gRPC client gửi HTTP/2 PING quá thường xuyên, server ghi GOAWAY/too_many_pings. Có nên giảm PING interval hơn nữa không?

*Đáp án:* Không. Cần khớp client keepalive với server/proxy enforcement và request deadline; PING dày hơn có thể tăng disconnect/load.

**Bài 17.** Một gRPC unary call fail `DEADLINE_EXCEEDED` sau wake-up. Có đủ nói VPN TCP connect hết hạn không?

*Đáp án:* Không. Deadline RPC có thể cạn trong queue, channel IDLE→CONNECTING, DNS/TLS, server processing hoặc retry; cần stage timings/context/peer logs.

**Bài 18.** Hikari `connectionTimeout` 2s và DB server idle close 10 phút. Lỗi pool acquire và stale physical socket có phải một không?

*Đáp án:* Không. Acquire timeout là chờ borrow; stale socket lỗi khi borrow/validation/query trên physical connection không còn usable. Cần pool metrics, DB session logs, socket events.

**Bài 19.** SQL query timeout trên reused JDBC socket, backend đã commit rồi response mất. Có thể tự động retry INSERT không?

*Đáp án:* Không. Outcome phía client ambiguous; dùng idempotency key, reconciliation và business transaction IDs trước khi retry.

**Bài 20.** Một Pod mới scale từ zero mất 12s mới Ready, gateway timeout 10s. Browser nhận mã HTTP 504. Đây có phải client connect timeout?

*Đáp án:* Không. Gateway đã trả HTTP response; cần autoscaler, startup/readiness, proxy queued request và backend trace.

**Bài 21.** Lệnh `curl -w` có `time_namelookup=0.08`, `time_connect=0.15`, `time_appconnect=0.40`, `time_total=1.2`. Có thể cộng cả bốn rồi nói 1.83s không?

*Đáp án:* Không. Các timings kiểu curl đó thường là **cumulative từ đầu request**; ước tính TLS phase bằng chênh `time_appconnect-time_connect` (nếu đúng path) và app time bằng mốc khác. Total đã chứa các chặng.

**Bài 22.** Một PCAP client chỉ có retransmission, firewall log chưa bật. Đã đủ kết luận firewall drop không?

*Đáp án:* Chưa. Có thể route/return path/backend/capture khác; cần xác minh interface và multi-point captures/flow logs trước-sau boundary.

**Bài 23.** Lần đầu sau idle chỉ lỗi ở một replica Java, trong khi replica khác tốt. Cần so những yếu tố nào?

*Đáp án:* Process/JVM start time, connection pool connection age, DNS cache, selected backend IP, network namespace/zone, proxy routing, worker queue, GC, TLS session state, release/rollout và config effective.

**Bài 24.** Sau khi bật heartbeat mỗi giây, symptom hết. Có thể kết luận đã sửa root cause chưa?

*Đáp án:* Chưa. Heartbeat có thể giữ NAT/LB state, cache, Pod hay DB pool nóng, nhưng cũng tốn capacity/cost, phá scale-to-zero và che lỗi; cần tách cơ chế nào bị tác động và hậu kiểm với traffic thực.

**Bài 25.** Source client retry một POST sau idle; first attempt được server nhận rồi response bị reset. Yêu cầu tối thiểu để retry-safe?

*Đáp án:* Idempotency key ổn định qua attempts, server enforcement/unique business constraint, khả năng reconcile kết quả commit và retry bounded trong deadline. Không coi exception timeout là bằng chứng operation chưa thực thi.

### 43.1. Bài tổng hợp: một sự cố nhưng ba kết luận khác nhau

```text
Client (Java HTTP/1.1):
  C1 idle for 12 minutes; sends GET /balance; receives RST

L7 proxy:
  Frontend connection C1 was closed by proxy idle timer earlier
  No upstream application request for attempt #1

Retry:
  New C2 TCP+TLS+GET; proxy sends to backend; HTTP 200

Server:
  No GET /balance request #1
  GET /balance request #2 succeeded
```

*Hỏi:* Điều gì được chứng minh? Điều gì còn cần kiểm?

*Đáp án:* Các dữ liệu hỗ trợ **client attempted reuse of a stale frontend connection** và proxy idle close **nếu connection ID/timestamps/source close được xác minh**. Không phải server xử lý GET rồi mất response ở attempt đầu; không có backend request theo logs có coverage. Cần loại trừ NAT/LB khác trước proxy, cấu hình/effective idle timer, HTTP client eviction/validation và repeatability. New C2 success chỉ chứng minh fresh path ở thời điểm đó.

### 43.2. Bài tổng hợp: một request sau idle có hai nguyên nhân nối tiếp

```text
12:00:00  User request after quiet period
12:00:00  Old socket C1 fails quickly after proxy reset
12:00:00  Client retries GET on new socket C2
12:00:01  DNS cache miss adds 600ms
12:00:01  TCP connect good; TLS full handshake adds 400ms
12:00:02  Backend cold cache adds 900ms
12:00:03  HTTP 200, user sees ~3s
```

*Đáp án:* Thấy request tổng 3s không có nghĩa “LB idle timeout bằng 3s”. Có ít nhất **stale reuse failure** ở C1 và **cold DNS/TLS/app** ở C2. Nếu chỉ sửa keepalive C1, user latency vẫn có thể tăng vì C2 cold. Cần ghi từng attempt, từng timer và backend request outcome; không trộn elapsed từ retries thành một connect timeout.


## 44. Mẫu biên bản sự cố và bảng xác minh trước–sau

Bảng là **dữ liệu giả lập**, không đại diện cho môi trường thật. Biên bản cần phân biệt **quan sát từ đúng request/connection**, **suy luận** và **cấu hình policy được xác minh**. Không đính kèm raw packet capture/credentials/PII vào ticket chung.

### 44.1. Ví dụ báo cáo một idle-reuse failure

| Trường | Dữ liệu giả lập |
|---|---|
| Incident ID/owner | `INC-INTERMITTENT-004` / Application + Platform + Network |
| Thời gian | `2026-12-08T03:10:00Z` đến `03:40:00Z` |
| Triệu chứng | GET đầu sau 11–13 phút idle gặp connection reset, lần sau 200 |
| Source | Java Pod `catalog-a` / namespace `shop` |
| Destination | `api.lab.test:443`, remote IP `10.30.2.25`, IPv4 |
| HTTP client/version | Apache HC5 classic (version được ghi thực) |
| Protocol | HTTP/1.1 persistent TCP+TLS qua L4 LB |
| Client pool | Idle eviction sau 30 phút, config effective đã xác minh |
| LB/target | LB frontend connection idle threshold khoảng 10 phút (trong ví dụ) |
| Logical request/attempt | `req-123` / attempt 1 trên C1, attempt 2 trên C2 |
| C1 tuple | `10.20.1.10:49152 → 10.30.2.25:443/TCP` |
| C1 age/last activity | Age 13m, last data ~12m trước attempt |
| Observed attempt 1 | No DNS/connect new event, write on C1, RST/EOF |
| Observed attempt 2 | New DNS/TCP/TLS C2, HTTP 200 |
| Source PCAP | C1 reset trong cửa sổ lỗi, C2 handshake thành công |
| LB log | Idle-close event/connection state cho C1 theo source LB |
| Backend log | Không có request attempt 1, attempt 2 nhận và trả 200 |
| DNS/router | Same remote IP, route và TLS peer; loại bớt backend selection |
| Giả thuyết đã giảm ưu tiên | DNS cold, TLS cert mismatch, server handler chậm |
| Root cause (flow đo) | Client tái sử dụng stale C1 sau khi LB đã đóng idle state |
| Còn thiếu | Chưa kiểm mọi replica, HTTP/2, IPv6 và các source zones |
| Change có thể cân nhắc | Idle eviction/validation client trước LB close, theo owner |
| Nguy cơ | TCP/TLS churn, connection quotas, logic retry của POST |
| Hậu kiểm | GET sau 30s/5m/12m/20m; no stale reuse; p99 và error rate tốt |
| An ninh | Không cho phép traffic bị cấm; TLS validation không bị nới |
| Rollback | Change ID, ngưỡng metric và owner khôi phục cấu hình cũ |

### 44.2. Mẫu câu kết luận khi bằng chứng đủ

> Trong cửa sổ `03:10–03:40Z`, request `req-123` từ Pod `catalog-a` dùng lại TCP connection `C1` sau khoảng 12 phút không có dữ liệu ứng dụng. Client không tạo DNS/TCP handshake mới ở attempt đầu và nhận RST/EOF; LB connection log của đúng C1 cho thấy idle-close ở khoảng 10 phút, backend không nhận attempt đầu. Retry dùng TCP C2 mới tới cùng endpoint và trả HTTP 200. Các dữ kiện **hỗ trợ kết luận kết nối cũ bị đóng ở chặng LB nhưng client pool vẫn thử tái sử dụng**, trong phạm vi flow/timestamps đã kiểm. Đề nghị owner thử idle eviction/validation trước LB close theo change có rollback, đồng thời hậu kiểm user-facing p99, connection churn, TLS và idempotency.

**Lưu ý:** Nếu chỉ có client RST và LB config idle=10 phút nhưng không có logs/captures chứng minh C1, chưa đủ nói “LB đã phát RST”. Hãy ghi mức chắc chắn và dữ liệu còn thiếu thay vì thổi phồng.

### 44.3. Mẫu kết luận khi bằng chứng chưa đủ

> API client báo reset/timeout sau khoảng 10 phút không có request; retry thường thành công. Chưa biết physical socket có được reuse hay không, chưa có connection ID/selected remote IP, chưa thu LB/NAT/DB session logs hoặc packet capture cùng thời điểm. **Các giả thuyết còn mở** gồm stale pooled TCP, middlebox idle state expiry, DNS/new connection fallback và backend cold start. Bước kế tiếp: thu attempts/logical call, pool reuse events, DNS/connect/TLS/TTFB timings, source/LB/backend correlated logs trong một test idle được duyệt. Chưa đề xuất thay idle timer production hoặc bật keepalive tần suất cao.

Đây là kết luận **đúng mức bằng chứng**, không phải điều tra thất bại. Khi kết quả không thể tái hiện mà telemetry thiếu, yêu cầu bổ sung quan sát là hợp lý hơn thay cấu hình.

### 44.4. Template sao chép vào ticket nội bộ

```text
INCIDENT_ID:           <id>
EVENT_TIME_UTC:        <window and clock sync>
BUSINESS_SYMPTOM:      <error/latency, user impact, SLO>
SOURCE:                <host/Pod/app/library/version/zone>
DESTINATION:           <FQDN, actual remote IP:port, IPv4/IPv6>
NETWORK_PATH:          <client -> NAT -> firewall -> LB/proxy -> backend>
REQUEST_ID:            <trace ID and application ID>
ATTEMPTS:              <number, retry owners, backoff and delays>
CONNECTION_IDS:        <C1, C2; observed tuples; source ports>
IDLE_MEASURE:          <last byte/request/PING and idle duration>
TIMERS_EFFECTIVE:      <client pool, server, LB, firewall/NAT, VPN>
TIMELINE:              <DNS, TCP, TLS, HTTP, error, reconnect, response>
CLIENT_EVIDENCE:       <event logs, pool metrics, exception cause chain>
PACKET_EVIDENCE:       <where FIN/RST/SYN/data was seen>
MIDDLEBOX_EVIDENCE:    <logs, session expiry, NAT mapping, target>
SERVER_EVIDENCE:       <arrival time, response, business commit outcome>
HYPOTHESES:            <supported, falsified, unknown>
CLAIM_CONFIDENCE:      <observed vs inferred and limits>
CHANGE_PLAN:           <owner, authorization, blast radius, rollback>
SECURITY_CONSTRAINTS:  <TLS/mTLS, AuthZ, prohibited sources>
REGRESSION:            <after idle, fresh, steady, cold start, load>
```

### 44.5. Ma trận hậu kiểm cần cả positive và negative controls

| Phép kiểm | Yêu cầu sau change |
|---|---|
| Cũ C1 sau idle vượt ngưỡng | Không tạo user-visible lỗi ngoài policy; không reuse stale socket |
| New TCP C2 after idle | TCP+TLS tốt, latency trong budget |
| Continuous traffic | Không bị rớt connection bất thường do keepalive/eviction |
| LB/proxy upstream và frontend | Không còn upstream reset/EOF có thể tránh được |
| NAT/firewall session | Không tăng state exhaustion, port usage hoặc dropped flows |
| DNS cache refresh | Chọn backend đúng, không tăng resolver load ngoài kế hoạch |
| IPv4/IPv6 và HTTP/1.1/H2/H3 | Không phá transport/family vốn hoạt động |
| VPN idle/rekey | Control/data plane vẫn ổn, các prefixes được phép reachable |
| DB JDBC idle session | Không stale borrow, pool latency/capacity tốt |
| Backend cold startup | Readiness phù hợp SLO, không reset liên tục |
| gRPC channel idle | Không PING abuse/GOAWAY storm, RPC deadlines đúng |
| POST/transaction với response lost | **Không** sinh duplicate business operation |
| Client không được phép | **Vẫn bị từ chối** theo firewall/NSG/NetworkPolicy/AuthZ |
| Logging/monitoring | Attempts, conn age, p99, RST, proxy flags có đủ metadata |
| Rollback/scope | Có đo tác động/owner/rollback, không đổi ngầm nhiều lớp |

**Đóng incident chỉ sau khi xác nhận ứng dụng và bảo mật:** một GET 200 có thể che attempts RST; một POST trả 200 vẫn có thể tạo ghi trùng; một heartbeat làm symptom hết nhưng khiến DB/network quá tải không phải remediation tốt.

## 45. Checklist cuối bài và tổng kết

- [ ] Đã chốt source, destination FQDN/real IP:port, IPv4/IPv6, protocol, môi trường/zone và event UTC.
- [ ] Đã phân biệt **request đầu sau rỗi trên socket cũ** với **new TCP/TLS connection đầu**, không gộp thành một.
- [ ] Đã ghi rõ idle duration từ **last application data/last byte/last packet** theo từng component.
- [ ] Đã xác định connection ID/5-tuple C1/C2, remote backend/Pod và attempt count/retries.
- [ ] Đã xem log/timer cấu hình **effective** ở client pool, LB frontend, proxy upstream, server, NAT/firewall.
- [ ] Không dùng timeout mặc định của một cloud/vendor làm mặc định chung của mọi môi trường.
- [ ] Đã phân biệt **HTTP keep-alive**, TCP keepalive, HTTP/2 PING, gRPC keepalive và heartbeat application.
- [ ] Đã xem mức TCP keepalive probe thực và liệu nó có chạy trước idle threshold hay không.
- [ ] Không khẳng định keepalive ACK/PING reset mọi app/LB idle timers nếu chưa có bằng chứng.
- [ ] Đã kiểm FIN/RST/silent drop bằng PCAP và proxy/LB logs; không quy nguồn RST chỉ từ IP header.
- [ ] Với SYN timeout lần đầu, đã kiểm ARP/ND, route, ACL/SG, target readiness và return path.
- [ ] Nếu không có SYN mới, đã kiểm connection reuse, pool queue, HTTP/2/gRPC channel và capture interface.
- [ ] Đã phân biệt conntrack state expiration với conntrack table exhaustion/capacity.
- [ ] Với NAT, đã ghép original và translated 5-tuple và chú ý idle mapping/port allocations.
- [ ] Với L7 proxy, đã vẽ **hai TCP connections** frontend và backend, kiểm upstream pool.
- [ ] Với DNS, đã đo cache/TTL/resolver, A/AAAA và remote IP được client thực sự chọn.
- [ ] Với first TLS handshake, đã kiểm full vs resumed, SNI/SAN/trust/ALPN và không bỏ verification.
- [ ] Với Wi-Fi sleep, đã kiểm association/DHCP/ARP/ND và VPN restore trước khi sửa cloud.
- [ ] Với VPN/IPsec, đã kiểm IKE/Child SA, DPD/rekey, NAT-T, encrypt/decrypt counters và cloud return route.
- [ ] Với UDP/QUIC, đã dùng đúng logs/captures UDP/443 và quan sát fallback, không tìm TCP FIN/RST.
- [ ] Với Java HTTP client, đã xác định pool idle eviction/validation, connect/read/request timeout và retry ngầm theo version.
- [ ] Với JDBC/Hikari, đã phân biệt stale socket, lazy physical connection creation và pool acquisition timeout.
- [ ] Với gRPC, đã kiểm channel IDLE/CONNECTING/READY, keepalive PING policy, GOAWAY và per-RPC deadline.
- [ ] Với Kubernetes, đã kiểm Pod startup/readiness/termination, EndpointSlice, sidecar/LB health và scale-to-zero.
- [ ] Đã tách **DNS/connect/TLS/TTFB/response-body** bằng event spans/timing thay vì chỉ total latency.
- [ ] Đã dùng cùng source/test method, một biến mỗi lần và các khoảng rỗi đủ đối chứng, không stress hệ thống ngoài quyền.
- [ ] Có logs từ **client, boundary trung gian và backend**; thiếu vantage nào được ghi là giới hạn.
- [ ] Không flush conntrack, clear VPN SAs, tăng mọi idle timeout, tắt firewall hay restart mọi service để xóa bằng chứng.
- [ ] Không bật heartbeat/PING rất dày mà không xét server enforcement, load/cost/quota/security.
- [ ] Retry chỉ áp cho thao tác retry-safe/idempotent, bounded, có jitter và global deadline.
- [ ] Với writes, đã xác minh **server commit outcome** và idempotency trước khi replay sau timeout.
- [ ] Sau thay đổi, đã kiểm cả **sau idle**, **fresh connection**, **steady traffic**, **cold startup**, **tải thực** và nguồn không được phép.
- [ ] Đã đo p50/p95/p99, first-attempt failure, retries per logical request, connection churn, backend/DB load và user impact.
- [ ] Biên bản có sự kiện, giả thuyết, bằng chứng, mức chắc chắn, change owner, rollback và tiêu chí hoàn thành.

### Ghi nhớ

**Một request lỗi sau thời gian rỗi không đủ để xác định lỗi mạng tại đâu.** Trước tiên phải biết **socket đã tồn tại hay connection mới**, khoảng rỗi được tính từ **event nào**, và mỗi thiết bị trên đường có **state/timer riêng**. Socket ở client còn `ESTABLISHED` trong khi NAT/firewall/LB đã quên flow là một cơ chế thường gặp; nhưng request đầu chậm sau restart/scale-out có thể do DNS, ARP, TLS, lazy connection pool hoặc backend warmup hoàn toàn khác. Retry nhanh thành công thường là **tín hiệu giúp thiết kế phép đo**, không phải kết luận root cause.

Quy trình đáng tin là **khóa source/đích/UTC → phân tách logical request và physical attempts → đo C1 reuse hay C2 fresh → ghi DNS/TCP/TLS/HTTP stages → ghép captures và state logs ở client, NAT/firewall/LB, backend → chứng minh timer/policy nào tác động → khắc phục có owner/rollback → hậu kiểm latency, load, an ninh và không ghi trùng**. Không thay timeout hoặc bật retry/keepalive theo phỏng đoán khi chưa biết **packet đầu đã đến đâu và state nào thực sự hết hạn**.

