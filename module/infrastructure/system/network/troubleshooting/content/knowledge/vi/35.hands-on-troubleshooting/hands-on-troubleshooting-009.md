# Tìm nguyên nhân lỗi gián đoạn do idle timeout hoặc cạn cổng SNAT

## 1. Bối cảnh thực hành: lúc đầu tốt, thỉnh thoảng timeout, thử lại lại thành công

Một ứng dụng chạy trong Kubernetes gọi HTTPS tới `api.example.com:443` qua NAT gateway. Phần lớn request trả HTTP 200. Sau khi hệ thống ít tải 10–20 phút, request đầu tiên đôi khi gặp `Connection reset` hoặc read timeout; retry có thể thành công. Ở giờ cao điểm, một nhóm pod lại có connect timeout khi tạo nhiều kết nối mới đến cùng external API. Người trực ca quan sát thấy cả hai biểu hiện “gián đoạn” và muốn tăng thời gian chờ toàn ứng dụng.

Hai cơ chế thường bị nhầm:

1. **Idle timeout / stale connection:** một thiết bị hoặc client pool đã đóng, quên hay không còn chấp nhận trạng thái kết nối sau thời gian im lặng; ứng dụng cố tái sử dụng socket cũ hoặc gửi trên NAT mapping đã hết hạn.
2. **Cạn cổng SNAT / translation allocation exhaustion:** nhiều luồng đồng thời, tỷ lệ mở mới quá lớn, số lượng đích hoặc hạn mức của NAT pool khiến thiết bị không cấp phát đủ ánh xạ source IP:port; lỗi tập trung vào **kết nối mới**, thường tương quan với tải.

Hai cơ chế có thể **đồng thời tồn tại** và cùng tạo connect/reset/timeout ở ứng dụng. Không kết luận từ một exception hoặc vài lần `curl`. Phải quan sát **thời điểm idle, connection reuse, TCP handshake, NAT mapping, thiết bị có state, số lượng kết nối, counters, logs và tải** rồi thử cách bác bỏ từng giả thuyết.

Bài là nội dung **Thực hành tổng hợp** của module **NETWORK_TROUBLESHOOTING**. Người học đi từ xác định triệu chứng/phạm vi tới DNS, IP/routing, TCP, TLS, HTTP, logging và packet capture, nhằm tìm nguyên nhân thay vì điều chỉnh cấu hình theo phỏng đoán.

### 1.1. Kết quả học tập

Sau bài học, người học có thể:

1. Mô tả vòng đời TCP, connection pool, NAT translations, firewall state và các idle timers ở từng hop.
2. Phân biệt `idle timeout` với `connection timeout`, `read timeout`, `request deadline`, `TCP keepalive` và `HTTP keep-alive`.
3. Giải thích SNAT/PAT biến đổi source IP:port, giới hạn tuple, port allocation policies, connection churn, state hold times và NAT pool quotas.
4. Dựng sơ đồ đường đi, ánh xạ 5-tuples **trước/sau NAT**, DNS A/AAAA, proxy/LB và thời gian của từng flow.
5. Thiết kế hai thí nghiệm an toàn: **idle-gap sweep với reused/new socket** và **quan sát áp lực NAT theo số kết nối mới**.
6. Đọc logs, metrics, traces và PCAP để chứng minh một request bị lỗi **trước kết nối**, **sau idle khi reuse**, **trong TLS**, hoặc **ở backend/HTTP**.
7. Tính những giới hạn định lượng cơ bản, sử dụng mẫu số đúng, hiểu tính độc lập và tránh suy cổng SNAT từ một công thức đơn giản.
8. Lập giả thuyết cạnh tranh, ma trận đối chứng, báo cáo sự cố, kiểm chứng remediation, rollback và dọn công cụ tạm.

### 1.2. Phạm vi, an toàn và dữ liệu ví dụ

Mọi IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32`, hostname `api.example.com` và tên pod trong bài là dữ liệu giả lập. Không chạy trực tiếp các lệnh ví dụ tới Internet hoặc sản xuất mà chưa thay bằng endpoint được phép. Các lệnh **đọc-only** được phân biệt với thao tác có tác động; mọi thử nghiệm gửi request phải giới hạn tốc độ, thời gian, số kết nối, endpoint an toàn và có owner.

> **Nguyên tắc:** Một lỗi xảy ra sau idle không tự chứng minh NAT timeout; một lỗi xuất hiện lúc cao tải không tự chứng minh SNAT cạn cổng. Điều cần xác định là **request thất bại ở giai đoạn nào, connection mới hay cũ, thiết bị nào sở hữu state, và có bằng chứng allocation failure hay không**.

## 2. Nắm đường đi: kết nối logic, TCP socket và NAT translation không phải một

### 2.1. Sơ đồ một request qua egress NAT

~~~text
Java / Python / Go client
  app worker / connection pool
             |
      Pod IP 10.20.4.15:52100
             |
        CNI / node path / routing
             |
      NAT gateway / firewall
      inside:  10.20.4.15:52100 -> 198.51.100.20:443 TCP
      outside: 203.0.113.6:41000 -> 198.51.100.20:443 TCP
             |
      Internet / VPN / transit / proxy?
             |
       External LB / TLS endpoint
             |
      Backend server 198.51.100.20:443
             |
      Response -> 203.0.113.6:41000
             |
      NAT reverse lookup -> 10.20.4.15:52100
~~~

Sơ đồ đã giản lược: trong thực tế có thể có thêm node-level SNAT, sidecar, HTTP CONNECT proxy, egress gateway, public LB, DNAT, TLS termination hoặc nhiều NAT layers. Với một full-proxy, client→proxy và proxy→server là **hai TCP connections khác nhau**. Với HTTP/2/gRPC, nhiều requests/streams có thể chia sẻ một TCP connection; TCP/UDP tuples không nhất thiết tương ứng 1:1 với request.

### 2.2. Các danh tính phải ghi

| Danh tính | Ví dụ | Dùng để đối chiếu |
| --- | --- | --- |
| Request ID / trace ID | `req-00042` | Một logical request và retries |
| Client connection ID | `conn-c-311` | Reused vs fresh client socket |
| Original 5-tuple | `10.20.4.15:52100 → 198.51.100.20:443/TCP` | Gói trước NAT, local port |
| Translated 5-tuple | `203.0.113.6:41000 → 198.51.100.20:443/TCP` | Ánh xạ SNAT thật tại NAT gateway |
| NAT device/pool/member | `nat-egress-b` | Đơn vị state, quota hoặc port pool |
| Protocol/family | TCP/IPv4; TLS 1.3; HTTP/2 | Phân tích đúng transport và multiplex |
| Time/phase | idle 600 s; connect 20 ms; read timeout 5 s | Phân biệt stale và connect failure |
| Upstream/backend | LB route/selected backend | Loại trừ backend lỗi hoặc L7 timeout |

Không suy translated source port chỉ từ local source port. `203.0.113.6:41000` chỉ có thể khẳng định khi có NAT flow log/state, capture phía ngoài hoặc telemetry từ peer đủ tin cậy. Và một public egress IP chưa chắc tương ứng duy nhất một physical NAT device.

### 2.3. Một request có thể mở không kết nối mới nào

~~~text
09:00 TCP/TLS connection established
09:00 HTTP GET /health => 200
09:00..09:20 no app data; pool still holds socket
09:20 GET /orders reuses same TCP connection (NO new SYN)
09:20 connection reset / read timeout
09:20 retry opens new TCP/TLS connection, status 200
~~~

Nếu bạn chạy `tcpdump` chỉ lọc SYN và thấy **không có SYN mới** khi request đầu sau idle lỗi, đó có thể là **bình thường vì reuse**; không có SYN không có nghĩa mạng làm mất SYN. Ngược lại, một lỗi `ConnectException: timed out` khi tạo **socket mới** cần nhìn SYN, route, NAT allocation và return packets.

### 2.4. Một user request có thể tạo nhiều kết nối

~~~text
logical request R42
  attempt 1 -> pooled TCP connection C1 -> RST
  attempt 2 -> fresh TCP connection C2 -> TLS success -> HTTP 200
final user status: 200
~~~

Nếu chỉ quan sát HTTP 200 cuối cùng, các failed attempts bị ẩn. Một backend/LB cũng có thể retry phía upstream, làm request→client connection→proxy connection mapping phức tạp hơn. Muốn phân tích idle vs SNAT cần ghi **attempt number và connection creation/reuse**.

## 3. Idle timeout: thiết bị và thư viện có nhiều bộ đếm riêng

### 3.1. Các timeout thường bị gọi chung là “timeout”

| Timeout / state | Bắt đầu đo từ đâu? | Hành vi khi hết hạn | Vùng cần kiểm |
| --- | --- | --- | --- |
| Client pool idle eviction | Socket không được client sử dụng (theo library) | Evict/close connection trong pool | Java/OkHttp/Apache/Netty/gRPC |
| HTTP server/LB keep-alive idle | Không có HTTP traffic hợp lệ trên connection (theo implementation) | FIN, RST, drain hoặc close | Reverse proxy, server |
| Stateful firewall/NAT idle | Không thấy traffic thuộc state trong thời gian định nghĩa | Xóa state/translation; packet tiếp có thể drop/reject | NAT/firewall/conntrack |
| TCP keepalive idle | Không có TCP traffic theo TCP stack/OS | Kernel gửi keepalive probes nếu enabled | Client/server OS |
| Application heartbeat idle | Không có ping/pong/heartbeat ở tầng app | Application coi peer chết/renew | gRPC/WebSocket/custom client |
| TCP connect timeout | Đang chờ TCP handshake | Connect failure/exception | Route, SYN/SYN-ACK, NAT allocation |
| Read/response timeout | Đang chờ bytes hoặc response | Request fail dù TCP từng established | Client, proxy, backend |
| Total request deadline | Tổng thời gian logic call | Deadline exceeded, có thể bao gồm queue/retries | HTTP/gRPC/app |
| DNS cache TTL | Tuổi của resolved result | Lookup lại hoặc giữ cache theo policy | JVM/library/resolver |

Mỗi implementation có semantics khác: bộ đếm idle có thể được làm mới bởi packet/data/ACK theo policy cụ thể; không áp dụng một quy tắc chung “cứ có ACK là reset timer”. **Không khẳng định mặc định của bất kỳ cloud NAT/LB/OS/JDK nào** khi chưa đọc version/config/provider.

### 3.2. Sự khác biệt giữa HTTP keep-alive và TCP keepalive

**HTTP persistent connection/keep-alive** cho phép client tái sử dụng TCP connection qua nhiều HTTP requests. **TCP keepalive** là tùy chọn ở TCP stack gửi probe khi socket idle để phát hiện peer không còn reachable; mặc định, khoảng thời gian và số probes phụ thuộc OS và socket config. **HTTP/2 PING** và **gRPC keepalive** là frame/control ở tầng protocol riêng, có chính sách của server/gateway; gửi quá thường xuyên có thể bị server coi là lạm dụng hoặc gửi GOAWAY.

Không giả định TCP keepalive enabled trên mọi client hoặc “bật keepalive” chắc chắn giữ NAT mapping: thiết bị trung gian có thể xử lý keepalive/probe khác data packets; TLS proxy có thể chấm dứt một leg; server có thể có `maxConnectionAge` hay keepalive enforcement riêng.

### 3.3. Timeline idle mismatch điển hình

~~~text
t=0 s      Client opens TCP/TLS via NAT, GET returns 200
t=10 s     Client pool keeps connection C-1 idle
t=300 s    NAT or firewall expires mapping for idle C-1
t=600 s    Application obtains C-1 from its pool
t=600.001  Client writes bytes on old socket; NO new SYN
t=600.010  Device has no matching state; may drop / reject
t=605 s    Application read deadline expires
t=605.1    Retry creates NEW C-2, NAT mapping succeeds, 200
~~~

Đây là **một** kịch bản, không mặc định NAT lúc nào cũng silently drops. NAT/firewall có thể gửi RST/ICMP hoặc chỉ lọc; server/LB có thể chủ động FIN/RST trước đó, nhưng client chưa đọc/kiểm tra socket. Capture hai phía cùng socket và state logs cần xác định cơ chế thực.

### 3.4. Server chủ động đóng connection vs NAT âm thầm quên state

**Nếu peer/LB gửi FIN:** kết thúc TCP bình thường; một client tốt thường nhận và loại connection khỏi pool, nhưng race, queue hoặc library behavior có thể khiến request kế tiếp gặp EOF/connection closed. **Nếu gửi RST:** client thấy reset; source của RST có thể là server, LB hoặc middlebox, cần capture và validate source. **Nếu NAT quên state không gửi gì:** client có thể retransmit data trên connection cũ và read timeout, peer không thấy packet. Nếu client thấy RST do socket stale, **chưa đủ** kết luận NAT; kiểm LB idle close và pool implementation.

### 3.5. “Request đầu sau idle” phải đo như thế nào?

Thu cùng lúc:

1. Last successful application request timestamp trên connection C1.
2. Last *network packet* timestamp nhìn tại NAT (nếu có), khác app idle.
3. Connection C1 age, pooled idle duration, client keepalive settings.
4. LB/server idle timeout, NAT/firewall state idle timeout trong phạm vi thực tế.
5. First request after gap `g`: reused/new? có SYN? có FIN/RST? phase nào timeout?
6. Retry attempt: dùng C1 hay C2? translated tuple mới/old? response status?
7. Clock offsets, capture quality và changes trong test.

Nếu không biết connection identity và nó có được reuse không, chỉ nói “sau 10 phút lỗi” là **tương quan theo thời gian** chứ chưa biết idle timer ở đâu.

## 4. SNAT/PAT: một bảng ánh xạ có thể thiếu tài nguyên cho flow mới

### 4.1. SNAT đổi địa chỉ nguồn và đôi khi cổng nguồn

~~~text
Inside original flow:
  src=10.20.4.15:52100   dst=198.51.100.20:443   TCP

After SNAT/PAT:
  src=203.0.113.6:41000 dst=198.51.100.20:443   TCP

Return:
  src=198.51.100.20:443 dst=203.0.113.6:41000
                     |
             matching NAT state
                     v
  src=198.51.100.20:443 dst=10.20.4.15:52100
~~~

SNAT/PAT cần ánh xạ để return traffic đi về đúng socket; quản lý state/cổng có thể thuộc Linux kernel, firewall appliance, egress gateway, cloud NAT hoặc cả vài lớp. Một NAT gateway có thể có nhiều public IPs, NAT device members, port allocations, destination-specific quotas hoặc policy per tenant. Không suy architecture từ địa chỉ public duy nhất.

### 4.2. Vì sao nói “một IPv4 có 65.536 cổng” là không đủ?

Source port thuộc miền 16 bit, nhưng **không** có nghĩa một public IP có đúng 65.536 usable concurrent TCP connections cho mọi trường hợp. Có các yếu tố:

- Port 0 và những ranges do thiết bị/OS dành riêng hoặc không thể sử dụng.
- Port allocation theo pool, per-destination limits, block allocation hoặc reserved service ports.
- Khả năng **tái dùng** translated source port với các destination tuples khác nếu NAT implementation cho phép unique external flow identification.
- TCP state retention, TIME_WAIT hoặc mapping hold sau close và UDP idle lifetimes.
- Lượng state memory, quotas, rate limits, conntrack buckets/hash collisions, hardware capacities và HA replication.
- IPv4 vs IPv6, NAT44/NAT64, TCP vs UDP, proxy layers và các policy riêng.

Vì vậy **đọc counter allocation failure/used ports per pool** của đúng NAT và device version mới xác định exhaustion. `nf_conntrack_count` trên application host cao không thay thế được NAT port allocation telemetry ở gateway chuyên dụng.

### 4.3. “Hết cổng” và “hết trạng thái” có thể khác nhau

| Hiện tượng | Giới hạn chính | Dấu vết cần tìm |
| --- | --- | --- |
| SNAT port allocation exhaustion | Không còn tổ hợp public source IP:port phù hợp policy/đích | Allocation failures, block utilization, per-dst/egress-IP errors |
| Conntrack table exhaustion | Không thể lưu thêm connection/flow state | State insert failures, `nf_conntrack_count/max`, drops |
| OS ephemeral port exhaustion tại client | Client không cấp được local bind port | `EADDRNOTAVAIL`/`Cannot assign requested address`, local port range, sockets |
| File descriptor/socket exhaustion | Process không tạo được socket descriptor | `EMFILE`/`Too many open files`, limits, pool metrics |
| Upstream connection quota | LB/backend/API reject vượt hạn mức | HTTP 429/503, TCP RST, provider quotas/status |
| Backend saturation | Server queue, thread/DB pool full | Long server spans, HTTP 5xx/504, per-backend metrics |

Không gọi mọi `ConnectTimeout` khi nhiều connections là “SNAT exhausted”. Chỉ khi đo đúng NAT state/port resource + failed mappings trong incident mới có bằng chứng đủ.

### 4.4. Vì sao SNAT exhaustion thường xuất hiện khi tăng connection churn?

Giả sử mỗi request tạo một TCP/TLS connection mới, phát sinh mapping mới, trong khi đã đóng sockets vẫn chiếm translation slot một thời gian. Với arrival rate `λ` (flows/s) và average state holding time `W` (s), một trực giác kiểu Little's Law trong điều kiện ổn định là:

\[
L \approx \lambda W.
\]

Nếu `λ = 800` new mappings/s và average hold `W = 90` s, occupancy kỳ vọng có thể khoảng `72.000` mappings trong mô hình giản lược. Đây không phải công thức số **ports cần thiết** vì mappings có thể chia theo destination, egress IP và thiết bị; service times/distributions/churn không ổn định. Nhưng nó cho thấy **giảm tạo kết nối mới và thời gian state hold** có thể quan trọng hơn tổng số HTTP requests/s.

### 4.5. Vì sao một remote destination dễ có vấn đề hơn nhiều đích?

Một số NAT implementation giới hạn allocation per destination tuple hoặc dùng port-block mapping. Nếu đa số clients cùng gọi `198.51.100.20:443`, collision/limit cho một destination có thể tăng dù total public IP pool còn khả năng phục vụ destinations khác. Một provider cũng có thể dùng per-VIP/per-peer throttling hoặc egress policy. Phải kiểm **đúng semantics của NAT/provider**; không kết luận mọi NAT đều cho phép nhiều connections chỉ nhờ thêm destination IP.

### 4.6. Churn và concurrency không đồng nhất

100.000 HTTP requests/s qua 1.000 TCP keep-alive connections có thể tạo **rất ít new NAT mappings** mỗi giây, trong khi 10.000 requests/s mở/đóng 10.000 sockets/s có thể gây áp lực allocation lớn. L4 connections, L7 requests, TLS handshakes và NAT mappings là những đơn vị khác nhau. Hãy đo:

~~~text
requests_per_second
new_tcp_connections_per_second
established_tcp_connections
connections_closed_per_second
mapped_source_ports_used / port_alloc_failures
NAT state_count and state_age_distribution
per-destination / per-egress-IP / per-zone usage
client retries and connection reuse ratio
~~~

Nếu upstream L7 proxy multiplex nhiều requests lên một connection, giảm app connections có thể không ảnh hưởng NAT ở hop khác; cần biết **connection boundary** thực.

## 5. Ma trận nhận diện nhanh: idle timeout hay SNAT exhaustion?

| Dấu vết | Nghiêng về idle/stale connection | Nghiêng về SNAT exhaustion | Giới hạn |
| --- | --- | --- | --- |
| Thời điểm | Lỗi ngay request đầu **sau khoảng không hoạt động dài** | Lỗi lúc **tăng new connections/concurrency** | Cả hai có thể cùng xảy ra |
| Connection | Reused socket, no new SYN từ client | Fresh socket, SYN/connect attempts mới | Client/proxy có thể reuse trên hop khác |
| Retry | New connection thường thành công | Retry ngay có thể tiếp tục lỗi khi resource full | Có retries che lỗi đầu |
| NAT state | Idle mapping đã expired/no matching state | Failed allocation/port block/capacity | Phải đọc đúng device/namespace |
| Packet capture | Client data trên old TCP seq, FIN/RST hoặc blackhole | SYN không được translate, drops mới trên NAT ingress | Đôi khi SYN vẫn ra tùy policy/implementation |
| Tải | Thường tương quan idle gap hoặc idle close boundary | Thường tương quan new-flow rate/peak/port utilization | Server idle timeout cũng phụ thuộc tải |
| Error | Read timeout, EOF, connection reset | Connect timeout/refused/resource error | Không có 1:1 mapping exception→root cause |
| Client pool | Idle lifetime dài hơn NAT/LB timeout | Pool quá ít reuse hoặc churn cao | Pool exhaustion là giả thuyết khác |
| Provider counters | Idle session expiration (nếu expose) | SNAT allocation failure/per-pool drops | Counter aggregate cần mapping |
| Khả năng bác bỏ | Fresh socket cùng path cũng lỗi tương đương | Allocation failures = 0 với traffic tương đương, no NAT capacity pressure | Counter có thể không đầy đủ hoặc không đúng scope |

### 5.1. Dấu hiệu thứ ba phải luôn xét: backend/LB hoặc kết nối phía proxy

Một LB có upstream idle timeout 300 s có thể khiến proxy reuse upstream connection lỗi dù client→proxy TCP vẫn tốt. Một backend không ổn định có thể trả 504 lúc cao tải mà NAT không thiếu cổng. Một JVM connection pool chờ slot 2 giây cũng tạo “request timeout” **trước khi SYN xuất hiện**. Vì vậy hãy tách DNS, TCP connect, TLS, HTTP/gRPC và pool-acquire phases, không phân loại bằng mỗi chữ `timeout`.

### 5.2. Dấu hiệu thứ tư: nhiều destination IPs hoặc IP families

Nếu hostname có A và AAAA, client IPv6 có thể đi đường khác và không dùng SNAT44; nếu DNS trả nhiều A records, chỉ một VIP/backend path lỗi có thể tạo tỷ lệ thất bại giống một NAT pool. Ghi **actual destination IP/family**, DNS resolution của ứng dụng và proxy settings. Không dựa một `dig`/`curl` sau incident để khẳng định request production đã dùng IP nào.

## 6. Chuẩn bị incident: xác định phạm vi và khóa điều kiện phép thử

### 6.1. Từ “đôi lúc timeout” tới câu hỏi có thể đo

Đặt một bảng triệu chứng theo **process/client**, **request**, **connection**, **NAT device/egress IP** và **time window**. Ví dụ:

~~~text
Incident: INC-NAT-IDLE-09 (mô phỏng)
UTC window: 2026-12-08T03:00:00Z .. 03:30:00Z
Service: checkout-api / namespace=prod
Client: pod checkout-7b4 on node-03, zone-b
Destination: api.example.com:443 (selected IPv4 198.51.100.20)
Protocol: TCP/TLS/HTTP1.1 (confirm per connection)
Observed 1: first reused request after 10-15min idle -> reset
Observed 2: at 03:25 burst of new connections -> connect timeout
Result: retry/final status vs first-attempt status recorded separately
Known: client p95, connection pool stats, app error logs
Unknown: actual NAT allocation failures, translated tuple
~~~

Không tự suy mọi lỗi đều thuộc một nguyên nhân. Có thể mở **hai giả thuyết song song** với nguồn đo riêng.

### 6.2. Những câu hỏi phạm vi quan trọng

| Câu hỏi | Ý nghĩa khi trả lời |
| --- | --- |
| Chỉ một process/pod hay mọi replica? | Per-client pool/runtime vs NAT shared gateway |
| Chỉ một node/subnet/AZ? | CNI, route, NAT egress assignment, gateway member |
| Chỉ một remote destination/IP? | Per-dst NAT allocation, peer policy, backend/VIP |
| Chỉ sau idle 5/10/30 phút? | Timer boundary, stale reuse, idle connection drain |
| Chỉ khi new connections/s tăng? | Port/state allocation pressure, retries/churn |
| Có retry tự động? | First-attempt failure bị final 200 che |
| Chỉ IPv4 hay cả IPv6? | NAT44/NAT64 khác, route/family mismatch |
| Chỉ HTTP/2, HTTP/3 hay gRPC? | Multiplex, PING, UDP state và pooling |
| Chỉ sau deploy/failover? | Pool state, connection draining, NAT HA sync |
| Có proxy/sidecar? | NAT mapping và timer có thể nằm ở proxy→origin leg |

### 6.3. Trạng thái “unknown” là hợp lệ

Nếu NAT gateway thuộc nhà cung cấp cloud và ứng dụng không thể xem NAT mapping, ghi `UNKNOWN` cho translated port/device; hỏi team có quyền hoặc lấy flow logs. **Không** cố chứng minh thiết bị NAT chỉ bằng `ss`/`ip route` trong pod. Nếu capture trước NAT không thấy packet sau NAT vì không có quyền phía ngoài, có thể kết luận “packet đã rời namespace/hook” ở mức đó, **không** biết nó đến Internet.

### 6.4. Sơ đồ đúng một request có retry

~~~text
Client request R42
  |
  +-- Attempt 1
  |     connection C1 (created 20 min ago)
  |     last_used=10 min ago, socket reused
  |     original tuple old; NAT state=UNKNOWN
  |     error=read timeout, 5 s
  |
  +-- Attempt 2
        connection C2 NEW, TCP SYN observed
        original tuple new -> NAT mapping M2 (if confirmed)
        TCP/TLS established -> HTTP 200
        total user latency includes failed attempt
~~~

HTTP 200 cuối không xóa được chứng cứ attempt 1. Nếu LB/upstream cũng retry, cần ghi **client attempts** và **proxy upstream attempts** riêng.

## 7. Clock, identity và logging: những thứ phải thu trước khi capture

### 7.1. Một record quan sát tối thiểu

~~~json
{
  "time_utc": "2026-12-08T03:12:10.250Z",
  "service": "checkout-api",
  "pod": "checkout-7b4",
  "node": "node-03",
  "zone": "zone-b",
  "request_id": "req-0042",
  "attempt": 1,
  "connection_id": "client-conn-1001",
  "connection_created_utc": "2026-12-08T02:50:00Z",
  "connection_reused": true,
  "idle_duration_ms": 612000,
  "target_host": "api.example.com",
  "selected_remote_ip": "198.51.100.20",
  "remote_port": 443,
  "transport": "tcp",
  "phase": "read_response",
  "error_class": "SocketTimeoutException",
  "elapsed_ms": 5000
}
~~~

Đây là JSON minh họa, không phải schema mặc định của một client. Dữ liệu `idle_duration_ms` phải được instrument từ connection lifecycle **trong cùng client instance**; không thể suy chính xác từ một log request duy nhất. NAT mapping chỉ thêm khi có nguồn authoritative (NAT state/log/peer capture), không tự điền bằng client local port.

### 7.2. Đo cùng cửa sổ thời gian

Clock giữa client, NAT, LB và backend có thể lệch. Nên dùng timestamps UTC/ISO 8601, ghi clock sync status và offset/uncertainty; elapsed durations trong cùng process nên dùng monotonic clock khi instrumentation hỗ trợ. Phân biệt event timestamp với collector ingestion timestamp. Nếu NAT log xuất hiện 300 ms “trước” client gửi, có thể do clock skew hoặc event buffering, không nhất thiết causal order đảo ngược.

### 7.3. Key để ghép qua các hop

| Hop | Khóa nên có | Ghi chú |
| --- | --- | --- |
| App → client pool | request/trace ID, attempt, connection ID | Request có thể reuse pool socket |
| Client socket → node | 5-tuple, local port, selected remote IP | Source IP có thể khác pod IP sau node SNAT |
| Node → NAT | Original 5-tuple, interface/zone, timestamp | CNI/eBPF/iptables có thể thay tuple |
| NAT inside → outside | Translation ID, original/translated tuples, state age | Cần quyền NAT/flow logs |
| NAT outside → peer/LB | Translated source IP:port, destination IP:port, time | Peer log thường chỉ thấy flows đã đến |
| Proxy → backend | Upstream connection/attempt ID, selected backend | Full proxy tạo tuple mới |

Không đưa raw ephemeral ports hoặc request IDs vào label của tất cả metrics do cardinality; lưu per-flow data trong structured logs có retention và ACL, metrics nhóm theo egress IP/pool/zone/service khi phù hợp.

### 7.4. Thu evidence sớm để không xóa dấu vết

Trước khi restart gateway, chỉnh NAT pool, bật keepalive, tăng timeouts hoặc deploy bản mới, hãy lấy **bằng chứng đọc-only**: counters theo window, flow mappings cho mẫu tốt/xấu, current client connection state, NAT configuration/timer (nếu được phép), proxy timeout, DNS selection và recent change events. Một thao tác restart có thể xóa state cần chứng minh nguyên nhân.

## 8. Lệnh chẩn đoán read-only trên Linux và Kubernetes

### 8.1. Xác minh host, interface, IP và routing

~~~bash
# Chạy đúng host/netns của process, trong phạm vi được cấp quyền.
date -u +%FT%TZ
ip -br address
ip -s link show
ip route show
ip -6 route show
ip rule show
ip route get 198.51.100.20

# DNS OS/NSS, không thay thế cache trong JVM/custom resolver.
getent ahosts api.example.com
cat /etc/resolv.conf
~~~

`ip route get` mô tả quyết định route local cho input cung cấp, **không** xác định ECMP path ở router phía xa, NAT mapping do cloud provider hay proxy egress. `/etc/resolv.conf` trong pod do K8s/DNS policy quản lý có thể khác host. Với Java `InetAddress`, Netty, gRPC custom resolver và connection pool, DNS thực của ứng dụng có thể khác `getent` chạy lúc sau.

### 8.2. TCP socket states và process limits

~~~bash
# Đọc snapshot socket và tổng trạng thái.
ss -s
ss -tanp '( dport = :443 or sport = :443 )'
ss -tinp '( dport = :443 or sport = :443 )'

# Đọc limits của đúng process nếu có quyền.
cat /proc/1234/limits

# Trên Linux có thể xem phạm vi ephemeral local ports (read-only).
sysctl net.ipv4.ip_local_port_range
sysctl net.ipv4.ip_local_reserved_ports
~~~

Snapshot `ss` có thể bỏ lỡ connection sống vài millisecond hoặc đã fail trước khi snapshot; `TIME_WAIT` không phải lỗi tự thân. Local ephemeral port range thuộc **client kernel**, không phải translated port inventory của cloud NAT. `ss -p`/`/proc/PID` đòi quyền và có thể expose process details; hạn chế log/copy raw output.

### 8.3. Conntrack Linux chỉ đúng khi host/namespace thực sự là state owner

~~~bash
# Chỉ đọc, paths có thể không tồn tại tùy kernel/namespace.
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# Chỉ nếu conntrack-tools đã cài và có quyền.
conntrack -S
conntrack -L -p tcp \
  --orig-src 10.20.4.15 --orig-dst 198.51.100.20
~~~

`nf_conntrack_count` cho state count mà kernel/netns đó quan sát; nó không biết quota và port usage của cloud NAT ngoài host. `conntrack -S` có per-CPU/statistics phụ thuộc phiên bản kernel; phải xem **delta** trước/sau incident, so namespace, traffic và policy. `conntrack -L` có thể xuất dữ liệu nhạy cảm; tránh dump toàn bộ flow table. **Không chạy `conntrack -F`** để chẩn đoán hoặc “giải phóng ports”: xóa live state có thể gây outage.

### 8.4. Kubernetes: biết pod/node/Service nhưng đừng nhầm với NAT state

~~~bash
# Ví dụ read-only. Thay namespace/pod bằng chính incident target.
kubectl get pods -n prod -o wide
kubectl get svc -n prod -o wide
kubectl get endpointslice -n prod -o wide
kubectl describe pod -n prod checkout-7b4
kubectl logs -n prod checkout-7b4 -c app \
  --timestamps --since-time='2026-12-08T03:00:00Z' --tail=300
~~~

`kubectl logs --tail=300` chỉ lấy đoạn cuối và có thể không bao phủ toàn window; với pods restart cần lịch sử log có quyền. Pod trên một node khác có thể dùng route/CNI egress khác, nhưng chỉ nhìn node ID không chứng minh NAT gateway nào đã xử lý flow. Một Service có endpoint healthy không chứng minh external NAT capacity. Nếu dùng service mesh, phải ghi sidecar egress path/connection reuse.

### 8.5. Đọc network policy/firewall nhưng không thay

~~~bash
# Trong host/netns do bạn có quyền kiểm; không nhất thiết tồn tại hết.
nft -a list ruleset
iptables -S
iptables -t nat -S
ip6tables -S
~~~

Lưu ý: `iptables -t nat -S` trên Linux có thể cho thấy node-level SNAT, **không** phản ánh mọi NAT gateway bên ngoài; K8s có thể dùng eBPF dataplane nên iptables không trình bày đầy đủ. Không flush rules, tắt firewall/NetworkPolicy hoặc thêm allow-all chỉ để “xem timeout có hết không”.

### 8.6. Local error khác network NAT exhaustion

Nếu log có `java.net.BindException: Cannot assign requested address`/`EADDRNOTAVAIL`, `Too many open files`/`EMFILE` hoặc client pool-acquire timeout trước connect, kiểm **local resource** trước. Đây có thể là:

~~~text
client ephemeral port pressure
too many sockets/file descriptors
socket leak or too-short HTTP connection lifecycle
connection pool queue / deadlock / CPU starvation
container/pod resource limits
~~~

Các lỗi có thể cùng hiện lúc peak và khiến NAT có vẻ đáng nghi, nhưng nếu **không có SYN/new NAT allocation attempt** và NAT gateway counters bình thường, chưa thể quy cho cạn cổng SNAT.

## 9. Windows và cloud NAT: phải dùng đúng nguồn trạng thái

### 9.1. Windows client

~~~powershell
# Read-only snapshot ở đúng Windows host.
Get-Date -Format o
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetTCPConnection |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
Get-NetAdapterStatistics
netsh winhttp show proxy
~~~

`Get-NetTCPConnection` chỉ cho socket states hiện tại, có thể không bắt kịp short-lived failures; `netsh winhttp show proxy` chỉ phản ánh WinHTTP proxy, không đại diện cho Java/browser/app-specific proxy. Với WFP/firewall hoặc NAT trong Windows, dùng ETW/`pktmon` theo quyền và chính Windows build, không giả định `pktmon` cho biết state của cloud NAT gateway.

### 9.2. Cloud NAT có các giới hạn riêng

Nhiều cloud providers có metrics về **port utilization/allocation failures**, **dropped packets/connections**, **active connections**, **idle timeouts** hoặc flow logging; **tên metric, semantics, cardinality, quota, per-destination rules và idle timer mặc định khác nhau theo provider, tier, region và thời gian**. Phải xác minh tài liệu và configuration của **đúng NAT resource**.

| Nhóm dữ liệu cloud | Câu hỏi cần trả lời |
| --- | --- |
| NAT resource/ID, route table association | Client subnet/node thực sự đi NAT nào? |
| Public egress IP pool | Flows nào dùng source IP/port nào? |
| Port alloc failures / block exhaustion | Có resource exhaustion **trong incident** không? |
| New connections/s / active state count | Có peak churn hoặc quota nào? |
| Idle/state expiration counters (nếu có) | Có state hết hạn tại khoảng idle liên quan? |
| Flow logs / translation records | Có mapping từ original tuple→outside tuple không? |
| Firewall/ACL/peer logs | Có source IP cụ thể bị deny ở ngoài NAT không? |
| HA/failover events | State owner/sync/route có thay đổi không? |

Một metric “NAT dropped packets” tổng hợp không đủ để nói **port exhausted**: drop có thể do idle expired, deny policy, invalid state, malformed traffic, capacity hoặc vendor-specific reasons. Phải biết **counter reason/code** và match với failed flow.

### 9.3. Làm rõ chiều return path

Client SYN có thể tới NAT, ra ngoài với translated tuple, server gửi SYN-ACK, nhưng return bị ACL, route bất đối xứng hoặc NAT state mismatch. Nếu chỉ có client-side timeout và NAT allocation failures **không tăng**, một vấn đề return path vẫn phù hợp. Cần capture/log hai phía theo tuple/translation, không chỉ nhìn một dashboard.

## 10. Bắt gói đúng flow: nhận diện reused socket vs new SYN

### 10.1. Quy tắc thu packet

Chỉ capture theo **incident time window và IP/port thực**; chọn đúng interface, namespace và điểm trước/sau NAT. PCAP có thể chứa payload, hostnames, TLS metadata và thông tin nhạy cảm; dùng snaplen, packet count/time limit, storage ACL và retention. `tcpdump` kernel drop count là mất **capture observations**, không tự chứng minh link/network packet loss. Offload có thể khiến checksum/segment size trông bất thường.

### 10.2. Capture ở client/netns (minh họa)

~~~bash
# Được phép trong lab/incident đã phê duyệt, sửa interface và địa chỉ.
# 15 giây hoặc 250 packets, lưu tối đa phần header mỗi packet.
timeout 15s tcpdump -i eth0 -nn -s 128 -c 250 \
  -w /var/tmp/incident-009-client.pcap \
  'host 198.51.100.20 and tcp port 443'

# Đọc lại ở UTC với timestamps.
TZ=UTC tcpdump -tttt -nn -r /var/tmp/incident-009-client.pcap
~~~

Lệnh `timeout` có thể trả exit code do time limit dù file PCAP hợp lệ; phải đọc thông báo capture/file, không đánh giá thành công chỉ từ exit status. `eth0` có thể không phải interface thực của pod/host; trong Kubernetes capture trên node host thường cần định danh veth/CNI hook riêng. Nếu dùng HTTP CONNECT proxy, TCP peer thực của client là **proxy IP**, không phải origin `198.51.100.20`; đổi filter tương ứng.

### 10.3. Bộ lọc đọc offline với TShark

~~~bash
# Read-only với PCAP đã thu.
tshark -r /var/tmp/incident-009-client.pcap -T fields \
  -e frame.number -e frame.time_epoch -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport -e tcp.flags.syn \
  -e tcp.flags.ack -e tcp.flags.reset -e tcp.seq -e tcp.ack

# Wireshark display filter không phải BPF tcpdump capture filter.
tshark -r /var/tmp/incident-009-client.pcap \
  -Y 'tcp.analysis.retransmission || tcp.flags.reset == 1'
~~~

`tcp.stream` (khi hiển thị) được Wireshark tự đánh số trong **một analysis file**, không phải connection ID toàn hệ thống. Không so `tcp.stream=5` từ client với `tcp.stream=5` ở server. Nếu traffic encrypted HTTP/2, một TCP connection mang nhiều streams, không thể quy retransmissions cho một request cụ thể chỉ từ ciphertext.

### 10.4. Mẫu PCAP phù hợp với stale reuse

~~~text
09:00:00  C1 SYN -> SYN-ACK -> ACK; TLS; GET/200
09:05:00  (NAT mapping M1 expired silently; no PCAP at client)
09:10:00  C1 sends TCP PSH,ACK with OLD seq, NO NEW SYN
09:10:01  Same TCP data retransmitted, no ACK
09:10:05  Application read timeout
09:10:05  C2 NEW SYN -> SYN-ACK -> ACK, TLS, HTTP 200
~~~

Đây là **pattern**, không chứng minh NAT expired nếu chưa có state expiry log/peer capture. Một peer mất route, firewall drop hoặc server/app không đọc data cũng có thể dẫn tới retransmission/timeout. Nếu NAT-side mapping đã hết và outside capture không thấy old data đi ra, H-idle mạnh lên; nếu outside vẫn thấy data tới backend và server không trả response, chuyển sang upstream/server.

### 10.5. Mẫu PCAP và NAT log phù hợp SNAT port exhaustion

~~~text
10:00:00.000  New connection C10 SYN (inside) towards 198.51.100.20:443
10:00:00.001  NAT records allocation failure for this tuple/pool
10:00:01.000  Client SYN retransmits
10:00:03.000  Client connect timeout
10:00:03.050  NAT port pool utilization high, alloc_fail delta >0

Outside NAT capture: no translated SYN for C10
Client C11 using an existing established mapping may still transfer data OK
~~~

Những dòng giả lập chỉ mạnh khi **lấy được failed allocation event gắn 5-tuple và incident timestamp**, không phải một counter global tăng bởi workload khác. Có thiết bị NAT gửi ICMP/RST thay vì drop, hoặc dùng queue/port reservation behavior riêng; capture pattern có thể khác.

### 10.6. Khi nào phải chụp hai đầu?

| Client thấy | NAT inside/outside hoặc server thấy | Giả thuyết |
| --- | --- | --- |
| Old TCP data after idle, repeated | NAT inside nhận, outside không thấy; expiry event | NAT/firewall state expired có bằng chứng |
| Old TCP data after idle | NAT outside/server thấy data và ACK | Không phải NAT silent-drop; xem LB/backend/read path |
| New SYN repeated | NAT allocation failed + outside không có translated SYN | SNAT allocation exhaustion được củng cố |
| New SYN repeated | NAT outside có SYN, server có SYN-ACK | Return path/ACL/NAT reverse-state |
| No new SYN, app timeout | Pool pending-acquire duration > total deadline | Client pool starvation, không phải SNAT |
| FIN/RST từ LB sau idle | Client reuse socket cũ | LB idle close / client pooling race |
| TCP/TLS successful, HTTP 504 | Upstream logs server chậm | Backend/proxy time budget, không phải TCP connect failure |

## 11. Phép thử A — Idle-gap sweep mà không tăng tải đột ngột

### 11.1. Mục đích và các giả thuyết

**H-idle:** reused TCP connection bị lỗi khi idle vượt ngưỡng timer ở client pool, LB, NAT hoặc firewall. **H-load:** mọi fresh connections cũng lỗi tương tự khi NAT thiếu ports hoặc backend quá tải. Bài thử tạo **một số ít** connections có kiểm soát, với các khoảng idle khác nhau, có control là **fresh connection** cùng thời điểm/đường.

### 11.2. Thiết kế trong lab

~~~text
Condition | Pooled connection | Idle gap  | New connection? | Expected observation
A1        | C1               | 15 s      | No              | baseline success
A2        | C2               | 60 s      | No              | baseline success
A3        | C3               | 300 s     | No              | find boundary
A4        | C4               | 600 s     | No              | find boundary
B1        | independent C5   | none      | Yes             | fresh control at A3 time
B2        | independent C6   | none      | Yes             | fresh control at A4 time
~~~

Các khoảng là ví dụ, **không gợi ý NAT idle timeout mặc định 300/600 s**. Chọn khoảng dựa vào config thực/symptom, không cần mở hàng nghìn connections. Lặp lại trên một số connections/clients để tránh nhầm với một server/cert/route duy nhất. Nếu proxy/LB nằm giữa, ghi connection identities **cho từng leg**.

### 11.3. Thế nào là thực sự reuse connection?

Đừng giả định một lần `curl` trong vòng lặp tạo request trên cùng TCP socket. Mỗi process curl mới thường tạo connection mới. Cần **một client instance duy trì connection pool** hoặc test harness chuyên biệt có callback/telemetry cho `connection_created`, `connection_reused`, local/remote socket và request attempts. Với HTTP/1.1, server có thể gửi `Connection: close`; với HTTP/2 nhiều streams share socket; client pool có thể evict C3 tự động khi idle. Nếu A4 thực tế mở C3 **mới**, bài thử không đo reused-connection stale state.

### 11.4. Ghi dữ liệu per attempt

~~~text
request ID, client ID, trial condition
created_at, last_io_at, app_idle_gap_ms, socket_age_ms
connection_reused? actual socket/5-tuple
NAT translation ID and last-seen time if available
proxy/LB downstream and upstream connection IDs
first write timestamp, FIN/RST, read/write error
HTTP status and error class; retry count, final result
clock uncertainty and capture source
~~~

Phân biệt app idle gap với NAT idle: TCP keepalive probes, HTTP/2 PING, WebSocket pings hoặc proxy upstream activity có thể refresh thiết bị NAT ngay cả khi không có request nghiệp vụ.

### 11.5. Cách diễn giải khi thử ra khác biệt

- **A4 reused fail, B2 fresh success:** nghi stale reuse/idle mismatch, nhưng có thể backend close, proxy idle hoặc client pool race. Xem FIN/RST/translation expiry.
- **A4 và B2 cùng fail khi tải thấp:** không chỉ stale; kiểm DNS route, ACL, TLS, destination và NAT status.
- **A3 fail, A4 success:** timer boundary không đơn giản; có thể samples khác backend/connection, load/time, observer loss hoặc retries. Tăng evidence, không tùy ý “sửa 300 s”.
- **A4 không reuse:** không có chứng cứ cho H-idle từ thử nghiệm đó, cần điều chỉnh harness trong lab.
- **Tất cả A/B thành công:** không loại trừ lỗi hiếm; ghi sample size/conditions, xem logs historical và sampling bias.

### 11.6. Không dùng heartbeat làm “biện pháp chứng minh” ngay

Nếu bật TCP keepalive hoặc HTTP/2 PING và lỗi giảm, điều đó gợi ý quan hệ idle/state nhưng **cũng thay traffic và client/proxy behaviors**. Keepalive quá ngắn có thể gây tải, tiêu pin/bandwidth, bị gateway giới hạn hoặc chỉ mask stale socket. Chỉ thử trong lab/canary có owner với rollback; trước đó phải có baseline và phép đo per connection.

## 12. Phép thử B — Cạn cổng SNAT: dùng counters và dữ liệu sẵn có trước, không stress production

### 12.1. Câu hỏi thí nghiệm

**H-SNAT:** một NAT pool/egress IP hoặc giới hạn destination-specific không thể cấp translation mới khi số lượng new flows/state vượt mức; lỗi xảy ra trong **connection-creation phase**, tăng cùng port/allocation pressure. **H-backend:** lỗi do upstream server overload/connection limit. **H-local:** client socket/ephemeral port/file descriptor hoặc pool-acquire bị giới hạn trước khi NAT thấy SYN.

Do phép thử này có thể tăng tải và làm cạn cổng thực sự, **ưu tiên phân tích passive counters, historical load, flow logs và request/error traces của incident**. Khi phải chủ động tạo connection mới, chỉ trong lab hoặc canary có quota/ngưỡng an toàn và approval.

### 12.2. Thiết kế so trước và trong peak bằng dữ liệu thụ động

| Interval UTC | HTTP request/s | New TCP conn/s | NAT active mappings | NAT alloc_fail/s | Fresh connect timeouts | Reused request errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 03:00–03:05 | 6.000 | 80 | 9.200 | 0 | 0,1% | 0,1% |
| 03:05–03:10 | 6.800 | 900 | 42.000 | 30 | 8,0% | 0,3% |
| 03:10–03:15 | 6.500 | 1.100 | 47.000 | 48 | 11,0% | 0,2% |
| 03:15–03:20 | 6.100 | 90 | 12.000 | 0 | 0,2% | 0,1% |

Tất cả số liệu **mô phỏng**. Bảng gợi ý quan hệ giữa new connection rate, occupancy, allocation failures và fresh connect errors; tuy nhiên chúng ta cần xác minh rằng `alloc_fail/s` xuất phát từ **đúng NAT pool** của clients đang lỗi, samples/denominator đã khớp, không có deploy/routing/peer ACL change đồng thời.

### 12.3. Chọn “mẫu số” đúng

Không lấy failed HTTP requests chia cho all HTTP traffic rồi gọi là tỷ lệ **SNAT allocation failures**, vì connection reuse có thể phục vụ hàng trăm requests qua một mapping. Để đo exhaustion:

\[
p_{\text{new flow failure}} =
\frac{N_{\text{new connection attempts failed for target cause}}}
     {N_{\text{all new connection attempts in the same scope}}}.
\]

Nếu có provider counter:

\[
\text{NAT allocation failure rate}
\approx \frac{\Delta \text{NAT failed allocations}}
                 {\Delta t},
\]

với caveat: counter có thể đếm attempts/retries ở mức khác, theo NAT device/pool/protocol, và không nhất thiết map 1:1 với client attempts. Không cộng counters ở nhiều replicas/shards khi cùng event có thể được ghi lặp trừ khi semantics đã rõ.

### 12.4. Ghép original và translated tuples, tránh selection bias

~~~text
client new attempts list:
  F1 original 10.20.4.15:52001 → 198.51.100.20:443
  F2 original 10.20.4.15:52002 → 198.51.100.20:443
  F3 original 10.20.4.15:52003 → 198.51.100.20:443

NAT flow records:
  F1 mapped → 203.0.113.6:42001 (ESTABLISHED)
  F2 allocation failed (no outside tuple)
  F3 mapped → 203.0.113.7:42003 (ESTABLISHED)

server access logs:
  F1 / F3 might be visible after TCP/TLS/HTTP
  F2 has NO server access log (expected if no translation)
~~~

Đếm failures từ **server access logs** sẽ thiếu F2 và làm sai mẫu số vì server không nhìn thấy những connections bị drop trước NAT. Cần client attempts + NAT allocation events (hoặc capture trước NAT) để biết **bao nhiêu flows đã cố** kết nối.

### 12.5. Mẫu đối chứng tối thiểu cho peak

| Nhóm | Điều kiện giữ cố định | Biến quan sát |
| --- | --- | --- |
| A | Một pod, một remote IP:443, TCP/TLS, cùng zone | Số new connections/s theo thời gian tự nhiên |
| B | Pod khác cùng zone và NAT pool | Khác biệt client pool behavior |
| C | Pod qua NAT pool/egress khác nếu kiến trúc đã có | Sự khác biệt per-pool |
| D | Một flow **đã established** trong cùng NAT pool | Existing sessions còn truyền data khi new allocation fail? |
| E | Control tới dependency khác (nếu được phép) | Per-destination limit so với global capacity |

Không “ép route” sang egress pool khác trên production mà không qua change control; dùng populations vốn tồn tại hoặc lab simulation. Nếu external provider allowlist chỉ cho IP A, nhóm C qua IP B có thể timeout vì policy dù SNAT còn ports; phải kiểm peer-side logs.

### 12.6. Cách biết resource pressure đến từ client churn

Một service có 1.000 HTTP requests/s, nhưng pool có 200 persistent connections và `new_connection_rate=5/s`, khó quy port exhaustion **chỉ từ requests/s**. Ngược lại `new_connection_rate=800/s` sau khi deployment tắt keep-alive có thể tăng occupancy; hãy kiểm:

- `Connection: close`/client policy, max connections, idle eviction và connection TTL.
- Pod replicas và tổng concurrency, per-pod open sockets, new/closed per second.
- HTTP/2 multiplexing hoặc HTTP/1.1 reuse ratio, proxy upstream pooling.
- Retries/backoff: retry storm nhân new connections khi gateway đã quá tải.
- DNS record changes/failover tạo churn dù request throughput không tăng.
- NAT state hold after FIN/RST và TIME_WAIT/port preservation policies.

### 12.7. Vì sao không chạy load test để xác nhận exhaustion ngay?

Chạy thêm hàng nghìn connections/s vào NAT đã gần cạn có thể **làm trầm trọng sự cố và ảnh hưởng workloads không liên quan**. Trong production, tài liệu này chỉ cho phép mô hình hóa và phân tích logs/metrics thụ động. Nếu cần tái hiện, dùng môi trường cô lập hoặc staged test với giới hạn concurrency, rate, duration, network quota, owner/stop conditions và khả năng rollback.

## 13. Tính toán và giả định dung lượng SNAT: làm đúng, không thần thánh hóa 64K

### 13.1. Bài toán occupancy và state hold

Giả sử NAT ghi nhận trung bình `λ = 200` new mappings/s, thời gian state occupancy trung bình `W = 120` s, mô hình ổn định ước tính:

\[
L \approx \lambda W = 200 \times 120 = 24{.}000
\]

mappings đang tồn tại. Nếu burst tăng `λ` thành 700/s trong 120 s, có thể tạo áp lực occupancy lớn. Đây là **estimate**, không tự suy mapping=ports với tất cả destinations. Bắt buộc biết NAT cấp ports thế nào, có preserve port/reuse theo tuples, quotas/device resources, mapping age distribution và pool egress IPs.

### 13.2. Một số giới hạn cần được phân biệt

| Giới hạn | Đơn vị | Cách kiểm chứng |
| --- | --- | --- |
| Client ephemeral ports | Local sockets/IP/interface/OS | OS ephemeral range, `EADDRNOTAVAIL`, socket state |
| Client file descriptor/socket capacity | Per-process/container | `ulimit`/process limits, `EMFILE`, connections |
| Client pool max active/pending | Per client instance/target | Pool active/idle/pending metrics, wait time |
| NAT port allocation | Per pool/egress IP/destination policy | Allocation errors, used/free port blocks |
| NAT state table | Per device/namespace/zone | Conntrack count/insert fail, gateway state metrics |
| External peer connection quota | Per source IP/account/destination | Peer errors, 429/503/RST, documented quota |
| LB/backend request concurrency | Per endpoint/route/zone | Queue depth, upstream timing, 5xx/504 |

Nếu client báo `Cannot assign requested address` **trước khi SYN phát** và NAT metrics không có failed allocation, ưu tiên local ephemeral port/bind state. Nếu NAT báo `failed to allocate source port` đúng original tuple, evidence SNAT mạnh hơn. Nếu backend trả HTTP 429 hoặc TLS alert, TCP đã tới peer; đó không phải bằng chứng “NAT không cấp được port”.

### 13.3. Port reuse với destination khác là chi tiết cần kiểm

Trong NAT truyền thống, unique external tuple còn phụ thuộc remote destination IP/port và protocol; một implementation có thể tái sử dụng cùng public source IP:port cho **nhiều destinations khác nhau** nếu vẫn đảm bảo return packet demultiplexing và policy cho phép. Nhưng có thiết bị yêu cầu endpoint-independent mapping hoặc port-preserving behavior khác, làm capacity thực khác. **Không lấy cùng một công thức port capacity áp mọi cloud NAT/firewall.**

### 13.4. Áp lực do nhiều NAT layers

Trong Kubernetes, có thể có pod→node SNAT, node→cloud NAT và cloud→proxy. Một lỗi `EADDRNOTAVAIL` ở node không chứng minh cloud NAT exhausted; một cloud NAT counter cao có thể đến từ workloads ngoài namespace. Cần tô rõ layers:

~~~text
Pod (src 10.20.4.15:50001)
  |
Node-SNAT? (src 10.0.0.8:43001)
  |
Cloud NAT? (src 203.0.113.6:41001)
  |
External LB (dst 198.51.100.20:443)
~~~

Nếu IP/ports sau mỗi hop không được đo thì đánh dấu **unverified**, không tự điền từ sơ đồ logic.

### 13.5. Khi lỗi chỉ xuất hiện với cùng một remote IP

Một đích nóng `198.51.100.20:443` có thể đụng quota per destination của NAT hoặc rate limit của peer. So NAT alloc failures per destination, client new conn attempts, peer SYN/counters và external provider status. Giảm request rate tới peer chỉ là **thay workload**, có thể giảm cả backend rate limits; để xác nhận SNAT cần counters/mapping cụ thể.

### 13.6. Quan hệ retry và amplification

Giả sử mỗi failure tạo 2 retry attempts ngay lập tức, có thể tăng `new_conn/s`, làm NAT port pressure cao hơn, lại gây failure nhiều hơn. Đây là **positive feedback loop**:

~~~text
NAT allocation failures
   -> client connect timeout
   -> retries create additional new sockets
   -> allocation pressure and port/state occupancy increase
   -> more NAT failures
~~~

Một remediation có thể cần rate limiting/backoff/reuse/budget để cắt vòng khuếch đại, nhưng **không tự bật retry vô hạn**: request business có thể không idempotent và backend load cũng bị tăng. Phải xác định owner và retry safety.

## 14. Trình bày dữ liệu bằng logs, metrics và traces

### 14.1. Structured event ở client

~~~json
{
  "time_utc": "2026-12-08T03:20:00.400Z",
  "request_id": "req-077",
  "attempt": 1,
  "instance": "checkout-7b4",
  "phase": "tcp_connect",
  "connection_reused": false,
  "remote_ip": "198.51.100.20",
  "remote_port": 443,
  "local_port": 52077,
  "connect_timeout_ms": 3000,
  "result": "timeout"
}
~~~

Mã lỗi thường nằm trong cause chain, không chỉ message cuối. Log cần phân biệt `ConnectException`, `SocketTimeoutException`, pool acquire timeout, TLS `SSLHandshakeException`, HTTP status, gRPC `UNAVAILABLE` và `DEADLINE_EXCEEDED`. Không log raw Authorization/Cookie/session IDs hoặc full URLs chứa tokens.

### 14.2. NAT event nếu provider hỗ trợ

~~~json
{
  "time_utc": "2026-12-08T03:20:00.401Z",
  "nat_resource": "nat-egress-b",
  "pool": "egress-1",
  "original_src": "10.20.4.15:52077",
  "original_dst": "198.51.100.20:443",
  "protocol": "tcp",
  "outcome": "allocation_failed",
  "reason": "port_pool_exhausted"
}
~~~

Đây chỉ là **schema minh họa**, không phải output của provider. Một số NAT devices không xuất log per-flow allocation failure và chỉ có aggregate metric. Khi không có original tuple, đánh dấu match là “temporal correlation” chứ không tự tuyên bố NAT event thuộc request req-077. Nếu NAT event ghi failure reason khác như `invalid_state`/`policy_deny`, không gom vào port exhausted.

### 14.3. Metrics queries (PromQL giả định)

Tên metrics sau đây **tự đặt để dạy cú pháp**, không phải chuẩn tên nào cũng có:

~~~promql
# New TCP connections/s theo service/zone khi có instrumentation.
sum by (service, zone) (
  rate(client_tcp_connections_created_total{service="checkout-api"}[5m])
)
~~~

~~~promql
# NAT allocation failures/s theo NAT pool.
sum by (nat_gateway, pool) (
  rate(nat_port_allocation_failures_total[5m])
)
~~~

~~~promql
# Client connect timeout fraction trong tập new connection attempts.
sum by (zone) (
  rate(client_tcp_connect_attempts_total{
    service="checkout-api",result="timeout"
  }[5m])
)
/
sum by (zone) (
  rate(client_tcp_connect_attempts_total{
    service="checkout-api"
  }[5m])
)
~~~

Khi mẫu số 0, phải biểu diễn `no traffic/no data` thay vì tự coi 0% lỗi. Đọc counter resets, missing scrapes, label scope và averaging window. `rate(...[5m])` phản ánh **xu hướng trong khoảng**, không gắn một failed socket với NAT counter event chính xác đến millisecond. Đừng trộn metric request count với new connection attempts vì reuse làm denominator sai.

### 14.4. Histogram thời gian chờ theo phase

Nếu có **classic Prometheus histogram** `client_connect_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, zone) (
    rate(client_connect_duration_seconds_bucket{
      service="checkout-api"
    }[5m])
  )
)
~~~

Tên metric/bucket, labels và loại classic/native histogram phụ thuộc SDK/exporter. `p95 connect duration` có thể loại bỏ failed connections nếu instrumentation chỉ ghi successful attempts; kiểm metric semantics trước khi suy. Không lấy trung bình p95 theo pod để gọi là p95 toàn hệ thống.

### 14.5. Traces giúp định vị thời gian nhưng sampling có giới hạn

~~~text
Trace R77
  app HTTP client span        3,100 ms
    pool-acquire             4 ms
    DNS resolution           8 ms
    TCP connect              3,000 ms -> timeout
    TLS                      not started
    HTTP request             not submitted
~~~

Nếu trace xác nhận timeout **ở TCP connect**, ưu tiên đường SYN/NAT/route/peer; nếu pool-acquire chiếm 3.000 ms mà connect chưa bắt đầu, ưu tiên client pool. **Thiếu span** không chứng minh operation không xảy ra khi instrumentation/sampling không đầy đủ. Client connect span cũng có thể bao gồm proxy CONNECT hoặc async resolver tùy thư viện; kiểm semantics của chính client.

### 14.6. Cross-source timeline phải hiệu chỉnh thời gian

Ví dụ client clock +100 ms, NAT clock −25 ms:

| Nguồn | Observed timestamp | Offset | UTC corrected | Event |
| --- | --- | --- | --- | --- |
| Client | 03:20:00.500 | +100 ms | 03:20:00.400 | SYN attempt |
| NAT | 03:20:00.376 | −25 ms | 03:20:00.401 | Allocation failure |
| Client | 03:20:03.500 | +100 ms | 03:20:03.400 | Connect timeout |

Các giá trị giả định và có uncertainty. Hai events cách 1 ms không tự tạo causal link nếu clock uncertainty ±10 ms; cần original tuple/mapping ID hoặc capture flow. Nếu NAT metrics có scrape interval 15 s, không được gán allocation failure counter delta cho đúng millisecond.

### 14.7. Phân nhóm theo egress IP, AZ và remote destination

| Egress NAT | Remote dst | New attempts | Failures | Alloc failures | Ghi chú |
| --- | --- | ---: | ---: | ---: | --- |
| nat-A | 198.51.100.20:443 | 430 | 2 | 0 | control |
| nat-B | 198.51.100.20:443 | 410 | 82 | 79 | suspect |
| nat-B | 203.0.113.30:443 | 210 | 1 | 0 | may be per-destination |

Đây là bảng mô phỏng. Cần xác minh clients thực sự đi qua nat-B và failed attempts có trong mẫu số. Nếu chỉ log translated IP từ server trên **thành công**, những failures bị NAT chặn sẽ biến mất khỏi dataset. Chênh lệch giữa hai destinations có thể do NAT per-destination limits **hoặc** peer policy/backend; không kết luận vội.

## 15. Phép thử C — Đối chứng ở tầng TCP/TLS/HTTP mà không đổi quá nhiều biến

### 15.1. Hai nhóm đối chứng bắt buộc

**Nhóm reused:** sử dụng cùng configured application client instance, cùng TCP connection nếu instrumentation xác nhận, giữ request method/route/headers an toàn và thử sau một số idle gaps. **Nhóm fresh:** dùng connection mới trong cùng pod/namespace, cùng destination/IP family, TLS hostname/proxy/HTTP protocol. Một GET health từ curl process khác chỉ **gần tương đương** ở network namespace, không đảm bảo dùng cùng SSLContext/proxy/resolver/upstream pool.

### 15.2. Curl probe đơn lẻ: chỉ là quan sát fresh connection

~~~bash
# GET chỉ dành cho endpoint đã cấp quyền, giới hạn thời gian.
curl --http1.1 -sS -o /dev/null \
  --connect-timeout 3 --max-time 9 \
  -w 'http=%{http_code} remote=%{remote_ip} local=%{local_ip} sport=%{local_port} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/health
~~~

`curl --write-out` placeholders tùy phiên bản, kiểm `curl --version`; `time_connect`/`time_appconnect`/`time_starttransfer`/`time_total` là **elapsed markers từ đầu transfer**, không phải durations độc lập để cộng. Mặc định curl có thể exit 0 với HTTP 4xx/5xx, phải đọc HTTP status cùng exit code. Nếu dùng proxy, `remote_ip` thường là proxy peer (hoặc endpoint trên TCP leg của curl), không tự chứng minh origin IP.

### 15.3. Vòng lặp bounded GET để khảo sát, không để stress

~~~bash
# Một phép khảo sát lab: chỉ 10 trials, mỗi trial một curl process,
# giãn cách và timeout giới hạn. KHÔNG dùng để tạo SNAT exhaustion.
for trial in $(seq 1 10); do
  printf 'trial=%02d utc=%s ' "$trial" "$(date -u +%FT%TZ)"
  curl -sS --http1.1 -o /dev/null \
    --connect-timeout 2 --max-time 7 \
    -w 'status=%{http_code} remote=%{remote_ip} sport=%{local_port} t_connect=%{time_connect} t_total=%{time_total}\n' \
    'https://api.example.com/health'
  printf 'curl_exit=%d\n' "$?"
  sleep 1
done
~~~

Mỗi curl process mới thường tạo client-side TCP connection mới, nhưng **HTTP proxy có thể reuse upstream connection**; và ECMP hash có thể không đổi nếu chỉ source port khác. Nếu 10/10 thành công, không kết luận NAT còn nhiều ports hay idle không tồn tại. Không chạy loop có concurrency cao để tạo artificial exhaustion.

### 15.4. Ghim origin IP mà không thay Host/SNI

~~~bash
# Nếu hostname có nhiều A records, thử một IP cụ thể vẫn giữ URL hostname.
curl --resolve api.example.com:443:198.51.100.20 \
  --connect-timeout 3 --max-time 9 \
  -sS -o /dev/null -w 'status=%{http_code} dst=%{remote_ip}\n' \
  https://api.example.com/health
~~~

Với HTTP proxy CONNECT, proxy có thể tự resolve hostname, nên `--resolve` ở client **không đảm bảo** origin được ghim; phải kiểm route/peer logs. Thay URL thành `https://198.51.100.20/` có thể đổi SNI/hostname verification, tạo TLS error giả. Không dùng `-k` để bypass cert và gọi phép thử “đã thành công”.

### 15.5. Tầng TLS và HTTP server có thể đánh lừa kết luận SNAT

Nếu TCP SYN/SYN-ACK/ACK đã hoàn tất và TLS handshake fail do truststore/cipher/SNI, đó không phải bằng chứng NAT không cấp port. Nếu HTTP 504 từ gateway nhưng TCP/TLS tới gateway ổn, có thể upstream connect/read timeout **sau** gateway và cần kiểm NAT ở gateway→backend leg hoặc backend logs. Chọn đúng capture point theo connection leg.

## 16. Cây quyết định phân biệt idle-timeout, SNAT port exhaustion và nguyên nhân khác

### 16.1. Quy trình bằng dấu vết quan sát

~~~text
                     Intermittent request failure
                                 |
                                 v
                   Record request/attempt/connection
                   IDs, timestamp, source, dest, phase
                                 |
                  +--------------+---------------+
                  |                              |
                  v                              v
             Reused socket?                 New connection?
                  |                              |
                  v                              v
        Error after idle gap?            Error before established?
                  |                              |
            +-----+-----+                 +------+--------+
            |           |                 |               |
            v           v                 v               v
           YES         NO              SYN present?    No SYN?
            |           |                 |               |
            v           v                 v               v
         Compare     Inspect TLS/    NAT inside/outside   Local bind,
         FIN/RST,    HTTP/backend    and allocation       FD, pool acquire,
         pool idle    & active path   logs/state           DNS/proxy
         timeout                        |
            |                           v
            v                    Allocation failure?
      NAT mapping expired?              |
            |                   +-------+-------+
         +--+---+               |               |
         |      |               v               v
        YES    NO              YES              NO/UNKNOWN
         |      |               |               |
         v      v               v               v
       H-idle  Check          H-SNAT         Return route,
       strong  LB/server,     strong         ACL, backend,
               CNI/proxy,                    TCP/MTU, capture
               socket state                  quality
                    \                       /
                     +---------------------+
                                 |
                                 v
                 Competing hypotheses + falsifying test
                                 |
                                 v
             Evidence-backed conclusion, safe remediation plan
~~~

Một câu trả lời như “NAT có vấn đề” vẫn quá rộng. Phải chỉ **NAT nào**, original/translated tuple, state/table/port allocation, time window, và lý do request lỗi tại boundary ấy.

### 16.2. Tám bước triage trong 15 phút

1. **Chốt thời điểm và request:** request ID, error class/cause, status, deadline, client pod/node và selected destination IP:port.
2. **Chốt pha lỗi:** DNS, pool acquire, TCP connect, TLS handshake, HTTP/gRPC request/response hay after-idle socket reuse.
3. **Kiểm connection identity:** new vs reused, idle duration, socket age, retry attempts, last successful I/O.
4. **Xem quá trình tạo kết nối:** SYN có xuất hiện không? local bind/FD/pool có lỗi không?
5. **Lấy NAT/device metadata:** route/egress NAT pool, alloc failures, state count, translated tuple hoặc UNKNOWN.
6. **Đối chiếu thời gian:** idle vs peak; new connections/s; NAT capacity/error counters; backend latency.
7. **So nhóm control:** fresh/reused, cùng đích/zone, NAT pool khác nếu có sẵn, normal load vs burst window.
8. **Chọn phép đo tiếp:** capture/flow log/trace đúng ranh giới; không flush state, không đổi global timers.

### 16.3. Một vài kết quả quan trọng và giới hạn

| Kết quả quan sát | Điều có thể kết luận | Điều chưa được kết luận |
| --- | --- | --- |
| Reused socket fail sau 600 s, fresh succeeds | Stale connection/timer race đáng nghi | Timer nằm ở NAT chứ không phải LB |
| NAT log có expiry đúng tuple trước request | NAT state expired với flow này | Expiry là nguyên nhân duy nhất nếu peer cũng close |
| NAT alloc_fail per tuple đúng lúc new SYN | Thiết bị NAT không cấp mapping mới | Vì sao capacity cạn, ai tạo connection churn |
| New connections fail ở high load, existing sessions OK | Resource dành cho new flows có vấn đề | Chắc chắn là SNAT chứ không phải listener quota |
| `EADDRNOTAVAIL` và không có SYN | Local bind/port pressure đáng kiểm | Cloud SNAT port exhaustion |
| LB log 504 nhưng backend không thấy HTTP | Failure trước HTTP handler hoặc log missing | Chắc chắn mất packet |
| 0 NAT allocation failures trong window | Không có lỗi được metric đó ghi nhận | Loại trừ mọi NAT issue (có thể thiếu metric/scope) |
| Backend HTTP 500 có request ID | Request đã đến app handler | Không có network degradation ở các requests khác |

### 16.4. Chú ý bất đồng bộ thời gian và dữ liệu thiếu

Một log NAT chỉ có phút, app log tới millisecond; một HTTP client trace có sampling 1%; PCAP mất 20% packets khi đầy buffer. Khi thiếu identity/time fidelity, không kết luận “NAT không thấy flow” hay “không có FIN/RST” nếu capture không bao phủ đúng namespace/interface/clock window. Dùng `UNKNOWN` và xây next measurement.

## 17. Mười hai tình huống chẩn đoán có lời giải

Tất cả tình huống mô phỏng, không phải kết quả đo thực của một provider. Mục đích là phân biệt symptom, cơ chế, chứng cứ và giới hạn kết luận.

### Tình huống A — Request đầu sau idle 12 phút gặp RST, fresh retry thành công

**Triệu chứng:** Java application gọi API sau nhiều phút không có traffic. Attempt 1 được lấy từ connection pool, gặp `Connection reset`. Attempt 2 mở socket mới và trả 200 trong 40 ms. Điều này lặp lại sau giờ thấp tải.

**Bằng chứng ban đầu:** Pool logs có `connection_reused=true`, idle age 720 s. Client capture thấy RST khi gửi trên connection cũ; không có fresh SYN cho attempt 1. LB logs ghi downstream idle connection close tại 600 s, NAT logs chưa có dữ liệu.

**Giả thuyết:** Client pool giữ stale connection lâu hơn LB idle timeout; NAT expiry là giả thuyết cạnh tranh nhưng chưa có state log.

**Thử bác bỏ:** Theo dõi FIN/RST source ở cả client/LB, so LB idle close timers và C1 age; chạy reused vs fresh trong lab với cùng LB. Nếu LB chủ động close rõ ràng và NAT mapping vẫn tồn tại, H-LB được củng cố.

**Kết luận:** Đây là lỗi liên quan reuse-after-idle; chưa được gọi là SNAT exhaustion vì lỗi không tập trung new allocations và không có alloc failure. Remediation như client idle eviction/drain phải theo client/library/owner với rollback.

### Tình huống B — Silent NAT expiry, client gửi data trên TCP cũ

**Triệu chứng:** Một TCP connection thiết lập lúc 09:00, không có traffic 15 phút; request đầu lúc 09:15 read timeout. Không thấy RST/FIN tại client.

**Bằng chứng:** NAT owner xác nhận mapping M1 của original tuple hết hạn ở 09:10. Client-side capture thấy old TCP data retransmitted lúc 09:15, NAT inside thấy data nhưng outside không có translated packets; fresh connection M2 thành công.

**Giả thuyết:** NAT state hết hạn trước client pool eviction. **Giả thuyết khác:** ACL drop ở NAT hoặc capture outside thiếu. NAT expiry event đúng ID + controls giảm nghi ngờ.

**Thử bác bỏ:** So thời gian expiry của M1 và quyền sở hữu NAT state, kiểm interface filter/capture loss. Nếu một outside capture đầy đủ lại thấy data và ACK tới peer, silent NAT-drop không đúng.

**Kết luận:** Có bằng chứng NAT idle expiry cho flow M1 gây stale mapping; không cần suy cổng SNAT cạn. Cách xử lý có thể là lifecycle client pool hoặc điều chỉnh connection age/timers được phê duyệt, không tự tăng all NAT timers.

### Tình huống C — NAT allocation failures khi deployment tạo nhiều connections mới

**Triệu chứng:** Sau deploy, client library mới tắt keep-alive. Requests/s gần như không đổi nhưng new connections/s tăng 20 lần; connect timeouts xuất hiện ở zone-b.

**Bằng chứng:** NAT-b pool counters `port_allocation_failures` tăng cùng thời gian, per-flow logs map failed inside tuples từ zone-b, while existing TCP sessions còn hoạt động. Backend không thấy SYN/HTTP cho failed attempts.

**Giả thuyết:** NAT port allocation exhaustion do connection churn; chưa biết nguyên nhân library config change gây churn đã được xác minh hay chỉ là correlation với deploy.

**Thử bác bỏ:** Đối chiếu application configuration/actual creation/reuse ratio trước/sau deploy trong cùng environment; kiểm NAT per-pool failure reason và mapping. So other zones/pools với traffic tương đương.

**Kết luận:** H-SNAT mạnh khi có per-flow allocation failures + path matching; remediation cần giảm churn/restore reuse đúng cách hoặc capacity review có owner. Không tạo additional load test trên NAT-b đang quá tải.

### Tình huống D — Client ephemeral port exhaustion bị nhầm thành cạn SNAT

**Triệu chứng:** Một Linux pod báo `Cannot assign requested address` sau khi tạo nhiều outbound sockets. Cloud NAT allocation-fail metric vẫn zero trong same window.

**Bằng chứng:** Client snapshot cho thấy local ephemeral port range hẹp, nhiều sockets/TIME_WAIT và failure xảy ra ở local bind trước khi SYN xuất hiện; peer/NAT không có new attempt tương ứng.

**Giả thuyết:** Client local ephemeral port allocation/bind pressure, không phải SNAT pool exhaustion. Còn có thể do bind source address không tồn tại hoặc policy route.

**Thử bác bỏ:** Kiểm exact system call/error phase/limits, local bind address, TCP states và local port reservations; so controlled clients khác cùng NAT. Không suy nguyên nhân chỉ từ `ss -s` mà thiếu logs.

**Kết luận:** Mức local socket đáng điều tra; tăng NAT public IPs không sửa root cause nếu client không tạo được socket.

### Tình huống E — Pool acquire timeout trước khi có packet mới

**Triệu chứng:** Application nhận total request deadline exceeded 2 s; tcpdump không thấy SYN nào cho request. Người trực nghi firewall chặn SYN.

**Bằng chứng:** HTTP client pool `maxConnections` đã đạt, pending acquire queue chờ 1,950 ms; request expired trước bước DNS/connect. Existing sockets vẫn established.

**Giả thuyết:** Pool saturation hoặc leak, backend latency kéo dài làm giữ slots. Không có new SYN là **kỳ vọng**, không phải packet loss.

**Thử bác bỏ:** So pool active/idle/pending, open sockets, response/connection release metrics, thread/event-loop health. Đối chiếu backend latency và load để tìm nguyên nhân pool bị chiếm.

**Kết luận:** Giới hạn client pool là bước đầu cần điều tra. Không tăng NAT ports hoặc flush firewall; không mặc định tăng max pool nếu leak chưa được kiểm.

### Tình huống F — Một NAT egress IP bị provider đích deny

**Triệu chứng:** Tỷ lệ connect timeout khoảng 15%, chỉ một nhóm flows qua public IP B. Dashboard NAT port utilization trung bình thấp.

**Bằng chứng:** NAT allocation success cho mapped tuples, outside NAT capture thấy SYN rời, peer firewall log drop source `203.0.113.7` vì IP B chưa allowlist; source IP A được allow.

**Giả thuyết:** Peer ACL/allowlist theo public source IP, không phải NAT thiếu ports. Nếu peer không cung cấp logs, cần phối hợp authorized remote owner.

**Thử bác bỏ:** Match translated 5-tuples/time với peer ACL drop rule, compare IP A vs B same destination/protocol. Không bypass NAT/allowlist trái policy.

**Kết luận:** Egress-branch intermittent do policy; NAT có đủ mapping. Bổ sung IP B theo least privilege và change approval nếu phù hợp, không đổi idle timer.

### Tình huống G — NAT HA failover khiến old mappings không được nhận

**Triệu chứng:** Sau HA failover lúc 03:10, nhiều persistent TCP sockets reset/time out; fresh sockets sau 03:12 hoạt động bình thường.

**Bằng chứng:** NAT state-sync logs ghi old mapping không được copy sang new active; client attempts reuse old socket, return traffic qua new NAT owner không có state; outside capture/invalid-state counters khớp.

**Giả thuyết:** HA state persistence/replication issue, không phải cạn cổng hay client DNS.

**Thử bác bỏ:** Ghép NAT owner/device IDs, failover timestamp, original/translated tuple, state lookup và sample of unaffected new flows. Không kết luận chỉ từ coincident deploy event.

**Kết luận:** Lỗi state khi failover. Remediation thuộc NAT HA/routing/client lifecycle owner; không xóa conntrack để “reproduce”.

### Tình huống H — Backend LB idle close bị hiểu thành NAT expiry

**Triệu chứng:** gRPC call đầu sau thời gian idle thất bại `UNAVAILABLE`; call kế tiếp ổn định. NAT gateway metrics không có errors.

**Bằng chứng:** HTTP/2 GOAWAY hoặc upstream connection close ở L7 proxy, backend rolling drain, gRPC channel reused. Proxy logs/trace indicate request failed before/after selecting upstream, không liên quan public NAT leg.

**Giả thuyết:** Proxy/backend connection lifecycle và gRPC keepalive/drain, không phải NAT idle state. Có thể NAT counters không expose hết nên vẫn cần đúng path.

**Thử bác bỏ:** Gắn gRPC attempt/channel/subchannel với upstream connection ID; kiểm GOAWAY/drain logs và actual NAT mapping for downstream leg. So fresh vs reused gRPC channel trong lab.

**Kết luận:** Tập trung L7 proxy/backend timeout enforcement và client handling; không tăng NAT capacity chỉ vì lỗi sau idle.

### Tình huống I — SNAT port pressure tập trung một destination tuple

**Triệu chứng:** Cùng NAT public IP/pool, traffic tới `198.51.100.20:443` có connect failures lúc peak; tới `203.0.113.30:443` hoạt động bình thường.

**Bằng chứng:** Provider có per-destination allocation utilization/error counters; target A vượt per-dst port block/quota, target B không; peer ACL không deny và backend chưa thấy failed SYN.

**Giả thuyết:** NAT mapping capacity/policy per destination, không nhất thiết NAT **global** exhausted.

**Thử bác bỏ:** Kiểm semantics của provider, per-dst allocation errors gắn failed tuples, connection reuse/close holds và selected remote IP. So alternative hypothesis peer destination B route khác.

**Kết luận:** Có thể phát biểu “per-destination SNAT allocation pressure” khi metrics/logs đủ; không dùng công thức 65K toàn cục như capacity của mọi mục.

### Tình huống J — Một địa chỉ AAAA sai route, lỗi giống SNAT

**Triệu chứng:** Dual-stack clients đôi lúc connect timeout, IPv4-only clients tốt. Người trực thấy new connection failures và nghi NAT ports.

**Bằng chứng:** DNS có A/AAAA; failures map tới IPv6 remote IP `2001:db8::20`, client IPv4 A tốt; IPv6 route/return path hoặc firewall policy lỗi. NAT44 alloc failures không tăng.

**Giả thuyết:** IPv6 routing/ACL/return path, không phải SNAT44 port pool. Với NAT64 cần kiểm riêng nếu hệ thống thật dùng.

**Thử bác bỏ:** Kiểm actual IP selection, `curl -4`/`curl -6` theo quyền, two-sided IPv6 capture, DNS cache và proxy selection, giữ Host/SNI.

**Kết luận:** Phân nhóm IP family trước; không kết luận NAT exhaustion từ lỗi mới mở kết nối chỉ trên IPv6.

### Tình huống K — HTTP/3/QUIC UDP idle state vs TCP SNAT

**Triệu chứng:** Browser HTTP/3 call sau idle gặp handshake/recovery delay; fallback HTTP/2 TCP thành công. Cloud NAT dashboard TCP port allocation bình thường.

**Bằng chứng:** Edge logs cho biết QUIC connection ID/migration/handshake, UDP flow path; NAT UDP state expiration counters (nếu có) tăng; TCP route không lỗi.

**Giả thuyết:** UDP/QUIC mapping timeout hoặc QUIC path migration/state issue, không phải TCP stale socket hay TCP port exhaustion. Còn có thể là QUIC server policy, MTU hay UDP filtering.

**Thử bác bỏ:** Gắn QUIC CID, UDP original/translated tuple, server/client logs và capture hai phía; kiểm idle interval và NAT UDP timeout policy thực. Không dùng Wireshark TCP retransmission để suy QUIC packet loss.

**Kết luận:** Chỉ định rõ transport là QUIC/UDP; remediation phải kiểm gRPC/HTTP/3/library semantics, không sao chép TCP keepalive settings.

### Tình huống L — Một load spike làm xuất hiện đồng thời idle và SNAT problems

**Triệu chứng:** Sau 10 phút idle, một số reused connections reset. Ngay sau đó client retries tạo nhiều new sockets; NAT pool bị allocation-fail trong lúc burst. Dashboard gộp tất cả thành “network timeout 12%”.

**Bằng chứng:** Attempt 1 lỗi trên old socket với no SYN và NAT state expiry; attempt 2/3 dùng fresh connection, lúc cao tải NAT allocation failures có per-flow evidence. Tỷ lệ retry tăng dẫn tới new_conn/s spike.

**Giả thuyết:** Có **hai cơ chế**: stale reuse làm tăng retries và new-flow pressure, rồi SNAT exhaustion làm trầm trọng lỗi. Thứ tự causal cần mapping/timing và baseline, không suy từ hai biểu đồ cùng tăng.

**Thử bác bỏ:** So sample of original first attempts trước peak, NAT alloc failures sau retry burst, new_conn rates và control workloads; trong lab thử giới hạn retries/connection lifecycle một biến mỗi lần.

**Kết luận:** Không ép chọn một nguyên nhân duy nhất. Cần kế hoạch remediation hai tầng, đánh giá retry/idempotency, capacity và before/after metrics; giữ root cause distinctions trong incident report.

### 17.1. Mức độ chắc chắn của các ca

| Mức | Cách diễn đạt |
| --- | --- |
| Quan sát | “Attempt trên socket reused C1 gặp read timeout sau 600 s idle.” |
| Tương quan | “NAT alloc_fail/s tăng cùng new connections/s.” |
| Ghép identity | “NAT allocation log F42 trùng original 5-tuple và timestamp client F42.” |
| Giả thuyết mạnh | “NAT mapping M1 expired trước packet đầu sau idle; outside capture không có data.” |
| Xác minh nguyên nhân | “Rule/timer/state owner xác nhận đúng flow, controlled before/after và nhóm control loại trừ alternatives.” |

**Không viết:** “TCP timeout = NAT hết port” hoặc “connection reset = NAT idle timeout” nếu thiếu identity/clock/connection lifecycle.

## 18. Tám bài thực hành tổng hợp có tiêu chí đánh giá

Những bài này dành cho **lab cô lập, dữ liệu mô phỏng hoặc môi trường được phê duyệt**. Mặc định không được tạo connection burst nhằm làm cạn NAT production, thay đổi timeout trên gateway, flush conntrack hoặc kích hoạt firewall bypass. Mỗi bài phải nộp **giả thuyết**, **dữ liệu quan sát**, **đơn vị thử**, **phép đối chứng**, **kết luận có giới hạn** và **bước kiểm chứng an toàn**.

### Lab 1 — Phân loại logs theo pha và giả thuyết

**Dữ liệu đầu vào** (giả định):

~~~text
R1 time=03:00:00 connection_reused=true idle_ms=720000
   phase=read_response error=SocketTimeoutException
   new_SYN_for_attempt=false

R2 time=03:00:05 connection_reused=false
   phase=tcp_connect error=ConnectTimeout
   SYN_retries=3; nat_alloc_fail=UNKNOWN

R3 time=03:00:06 phase=pool_acquire
   pool_wait_ms=2000 connect_started=false

R4 time=03:00:07 phase=tls_handshake
   error=SSLHandshakeException/PKIX

R5 time=03:00:08 phase=http_response
   HTTP_status=504; proxy_upstream_time=1800ms
~~~

**Nhiệm vụ:**

1. Với mỗi request, ghi phase và **tối thiểu hai giả thuyết**; ví dụ R1 có NAT expired hoặc LB idle close.
2. Chỉ ra request nào **không nên** kiểm SNAT allocation đầu tiên: R3 (pool acquire chưa connect) và R4 (TCP established rồi TLS PKIX fail).
3. Chọn một phép đo/read-only tool và một evidence source từ peer cho mỗi case.
4. Đối với R2, yêu cầu flow/NAT allocation evidence trước khi kết luận SNAT.
5. Viết một câu báo cáo không vượt quá chứng cứ cho R1 và R2.

**Hướng dẫn đáp án:** R1 ưu tiên reuse/stale; R2 có thể NAT capacity, route/ACL hoặc return path; R3 pool starvation; R4 JSSE/CA/SNI; R5 upstream proxy/backend latency. Không suy một exception trực tiếp thành root cause.

### Lab 2 — Lập flow mapping qua NAT và xác định missing data

**Dataset:**

~~~text
Client app:
  F101  10.20.4.15:51001 -> 198.51.100.20:443/TCP   new  OK
  F102  10.20.4.15:51002 -> 198.51.100.20:443/TCP   new  timeout
  F103  10.20.4.15:51003 -> 198.51.100.20:443/TCP   new  OK

NAT records:
  F101  203.0.113.6:42001 -> 198.51.100.20:443  success
  F102  allocation_failed / reason=port_pool
  F103  203.0.113.7:42003 -> 198.51.100.20:443  success

Peer:
  sees 203.0.113.6:42001
  sees 203.0.113.7:42003
~~~

**Nhiệm vụ:**

1. Lập bảng original tuple→translated tuple/outcome; F102 không có translated source port.
2. Xác định vì sao peer logs không thấy F102 là **hợp lý** khi allocation fail.
3. Viết kết luận giới hạn về F102 (có per-flow allocation event; không đủ để giải thích **mọi** timeouts).
4. Nêu ít nhất ba điều cần kiểm trước khi kết luận NAT pool “global exhausted” (per-dst limit, quotas, source IP/member, time).
5. Xác định mẫu số cho tỷ lệ failures trong dataset: 3 new attempts, 1 confirmed NAT alloc failure.

**Đáp án:** Confirmed allocation-fail fraction theo dataset = 1/3 ≈ 33,3%, **không** phải production rate đáng tin vì n=3 và cohort giả lập.

### Lab 3 — Tính occupancy khi connection churn tăng

**Giả định mô hình ổn định:** average mapping rate `λ=150/s`, average state hold `W=80s`.

**Nhiệm vụ:**

1. Tính `L≈λW=12.000` active mappings kỳ vọng.
2. Khi `λ=500/s`, `W` không đổi, occupancy estimate `40.000`.
3. Chỉ ra ba lý do không gọi `40.000` là số ports SNAT bắt buộc (multi-dst reuse, public IP pool/quotas, nonstationarity).
4. Vẽ causal chain: client keep-alive disabled → new_conn/s↑ → NAT mappings↑ → allocation pressure.
5. Lập kế hoạch **passive** để kiểm giả thuyết từ metrics, không tạo load test.

**Đáp án định hướng:** Đây là capacity intuition có điều kiện chứ không phải định luật xác định port capacity của cloud NAT. Phải đo allocation failure và implementation-specific port mapping.

### Lab 4 — Idle-gap sweep: thiết kế mà không tự nhầm connection

**Điều kiện:** Một lab NAT/firewall có thể được cấu hình idle timer **giả định** khoảng 240 s, client pool có max idle 600 s. Học viên không biết trước chính xác timer vì giảng viên giấu thông số.

**Nhiệm vụ:**

1. Tạo ma trận gaps 30, 120, 300, 600 s trên một vài connections, kèm fresh controls cùng thời điểm.
2. Định nghĩa telemetry tối thiểu để chứng minh trial sau idle **thực sự reuse TCP socket**, không mở SYN mới.
3. Chỉ ra cách HTTP/2 PING/TCP keepalive có thể làm NAT state được refresh trong thời gian app idle.
4. Dự đoán client/server/NAT capture khi mapping expired silently vs LB gửi FIN.
5. Viết kết luận nếu A4 reuse fail nhưng B4 fresh success trong khi chưa có NAT state logs.

**Đáp án:** Chỉ nói “stale connection hoặc một idle boundary đang gây lỗi” khi chưa phân biệt NAT vs LB/server; cần packet/state evidence. Không đặt TCP keepalive cực ngắn chỉ để bài thử “pass”.

### Lab 5 — Đối chiếu capture ở hai phía NAT

**PCAP mô phỏng:**

~~~text
Client C1 (old):
  03:10:00.000 DATA seq=10001
  03:10:01.010 DATA retransmission seq=10001
  03:10:03.100 DATA retransmission seq=10001

NAT inside:
  receives old DATA seq=10001

NAT outside:
  NO DATA for original tuple C1 mapping

NAT event:
  mapping M1 expired at 03:05:00 (matching tuple)

Client C2 (new):
  03:10:04.000 SYN
  03:10:04.020 SYN-ACK
  03:10:04.021 ACK, then TLS/HTTP 200
~~~

**Nhiệm vụ:**

1. Vẽ timeline UTC, nêu state owner và mapping evidence.
2. Chỉ ra tại sao không có SYN của C1 **không** phải bằng chứng router làm rơi SYN.
3. Giải thích vì sao old DATA retransmission không tự quy cho backend.
4. Liệt kê capture caveats: clock offset, filter, snaplen, NIC offload, kernel drops, proxy/NAT tuple remapping.
5. Đưa ra một phép thử có thể bác bỏ H-NAT-expiry nếu dữ liệu này còn chưa đủ chính xác.

**Đáp án:** Client tái sử dụng existing connection; NAT expiry event + inside/outside difference củng cố H-idle. Cần xác nhận outside capture đầy đủ và mapping đúng flow.

### Lab 6 — Tách lỗi cạn cổng client, NAT và pool

**Dataset:**

~~~text
Client A: EADDRNOTAVAIL, connect not started, NAT alloc_fail=0
Client B: pool acquire timed out, pending=250, connect not started
Client C: SYN observed, NAT event allocation_failed reason=port_pool
Client D: SYN+SYN-ACK+ACK OK, TLS handshake PKIX fail
Client E: HTTP 504, backend queue time > client deadline
~~~

**Nhiệm vụ:** Gán layer/root-cause **hypothesis** cho từng case và cách xác nhận (client local ports/`ss`/`/proc/.../limits`, pool metrics, NAT logs, JSSE truststore, upstream traces). Đề xuất phép thử an toàn và giải thích vì sao “tăng số public IPs” không sửa cả năm.

**Đáp án:** Chỉ C có per-flow NAT port allocation failure trực tiếp; A là local bind, B là pool, D là TLS, E là upstream request path. Có thể có nhiều lỗi đồng thời nhưng phải ghi đúng bằng chứng.

### Lab 7 — Retry amplification và phán đoán error rate

**Dữ liệu:**

~~~text
Logical request A: attempt1 reused C1 -> read timeout; attempt2 new C2 -> 200
Logical request B: attempt1 new C3 -> NAT alloc failure;
                   attempt2 new C4 -> NAT alloc failure; final timeout
Logical request C: attempt1 existing C5 -> HTTP 200
Logical request D: attempt1 new C6 -> NAT alloc failure;
                   attempt2 new C7 -> HTTP 200
~~~

**Nhiệm vụ:**

1. Đếm logical requests (4), total attempts (7), successful logical requests (3) và user-visible failures (1).
2. Đếm NAT allocation failures (3/7 attempts) **nếu** tất cả attempts cùng cohort; nêu vì sao 3/7 không phải per-new-flow denominator khi reused attempts A1/C1 nằm trong 7.
3. Đếm new connection attempts trong dataset: C2/C3/C4/C6/C7 = **5** (nếu C2..C7 như mô tả); NAT failures = 3/5.
4. Nêu vì sao final HTTP 200 có thể che first-attempt lỗi và latency.
5. Nêu rủi ro duplicate actions khi retry POST có side effects; yêu cầu idempotency key và retry policy review.

**Đáp án:** User-visible failure fraction = 1/4 = 25%; per-new-flow NAT allocation-fail fraction = 3/5 = 60% trong **dataset nhỏ giả định**. Không được lấy các mẫu bé ấy làm production SLO.

### Lab 8 — Incident report và đề xuất remediate an toàn

Giả lập hai đợt lỗi:

~~~text
03:00-03:10:
  reused connections first-after-idle: 35/140 errors
  fresh connections at low load: 1/150 errors
  NAT expiry logs exist for 30 reused flows

03:20-03:30:
  fresh connection attempts: 95/500 errors
  NAT pool B alloc_fail count delta: 83
  existing connection data success: 99.9%
  new_conn/s increased sharply after retry policy change
~~~

**Nhiệm vụ:**

1. Đưa ra **hai cơ chế có thể cùng tồn tại**, không ép cả hai đợt thành một root cause.
2. Nêu gaps trong evidence: 5 lỗi reused không có expiry event, 12 fresh failures không map allocation fail, peer/route/backend confounders.
3. Thiết kế per-connection instrumentation và NAT mapping evidence để làm rõ phần còn thiếu.
4. Đề xuất **review** client pool idle eviction/heartbeat và retry budget; NAT capacity/concurrency review có owner. Không tự thay global timers.
5. Soạn report theo mục 21, có before/after success/error, NAT alloc fail, latency, connection churn, security và cleanup.

**Tiêu chí đạt:** Báo cáo phân biệt đã xác minh vs giả thuyết; có source tuple, NAT gateway, time windows, mẫu số và rollback; không yêu cầu stress production để “chứng minh”.

### 18.1. Bảng tiêu chí chấm thực hành

| Tiêu chí | Chưa đạt | Đạt |
| --- | --- | --- |
| Định danh | Chỉ nói “HTTP timeout” | Request/attempt/connection, IP/family/tuple/zone/time |
| Phân tầng | Ghép mọi timeout vào NAT | Chia DNS/pool/connect/TLS/HTTP + socket reuse |
| Bằng chứng | Chỉ dựa một curl hoặc dashboard | NAT logs, PCAP đúng điểm, pool/peer telemetry |
| Idle | Không chứng minh reuse | Ghi conn ID, idle gap, last I/O, FIN/RST/expiry |
| SNAT | Dựa vào 65K và requests/s | New-flow denominator, alloc failures theo pool/dst |
| Tính toán | Cộng request và connection count | Đúng model/assumptions và giới hạn |
| An toàn | Flush conntrack/load test peak | Passive first, bounded lab probe, owner/rollback |
| Báo cáo | Khẳng định root cause quá mức | Hai giả thuyết, falsification test, UNKNOWN |

## 19. Ba mươi cạm bẫy chẩn đoán lỗi idle/SNAT

1. **Một lần curl 200 đủ chứng minh mạng tốt.** Lỗi intermittent phụ thuộc socket, flow, NAT pool hoặc thời gian.
2. **Sau 10 phút idle lỗi thì chắc NAT expired.** LB, server và client pool có idle timers riêng.
3. **`Connection reset` đồng nghĩa NAT hết cổng.** RST có thể do peer/LB/middlebox, thường TCP đã established.
4. **`ConnectTimeout` đồng nghĩa SNAT exhausted.** SYN/return route, ACL, LB listener hoặc backend overload cũng có thể.
5. **Không thấy SYN mới nghĩa firewall drop.** Reused TCP socket hoặc pool-acquire timeout không tạo SYN.
6. **TCP keepalive và HTTP keep-alive là một.** Khác tầng và semantics.
7. **Bật TCP keepalive chắc chắn giữ được mọi NAT mapping.** Thiết bị/leg/OS behavior có thể khác.
8. **NAT idle time mặc định giống mọi cloud provider.** Policy thay theo resource/version/tier.
9. **Chỉ ghi HTTP request count rồi suy số NAT translations.** Persistent connections có thể phục vụ nhiều requests.
10. **Áp đúng con số 65.536 cho mọi NAT public IP.** Port quotas, reuse, per-dst/hold policies khác.
11. **Coi NAT state table count và số free SNAT ports là một.** State memory và allocation block khác nhau.
12. **Đọc conntrack trên application host rồi nói cloud NAT đầy.** Phải đúng NAT state owner.
13. **Coi `TIME_WAIT` tự thân là sự cố.** Cần nhìn local bind availability, churn và error evidence.
14. **Nhầm `EADDRNOTAVAIL` với NAT alloc failure.** Có thể local port/bind source issue.
15. **Không xem HTTP client connection pool.** Pool starvation có thể expire request trước TCP.
16. **Xem final 200 rồi bỏ qua retries.** Hidden attempts tạo churn và latency.
17. **Dùng server access logs làm mẫu số của flows bị NAT drop.** Những failures chưa tới server sẽ biến mất.
18. **Đồng nhất original local source port với translated source port.** NAT có thể rewrite.
19. **Một egress public IP là một NAT device.** Shared IP/HA/pool có thể phá giả định.
20. **Không ghi destination IP/family.** IPv6 khác NAT44; nhiều A records/canary khác đường.
21. **`curl -4` thành công thì NAT chắc tốt.** Đã thay IP family và network path.
22. **Thử direct HTTPS bằng IP mà không giữ SNI.** Tạo sai hostname/cert path.
23. **Dùng `curl -k` và nói TLS hết lỗi.** Đã bypass validation.
24. **Không so proxy/sidecar egress leg.** NAT có thể ở proxy→origin chứ không client→origin.
25. **Coi `tcp.analysis.retransmission` là kết luận on-wire packet loss.** Wireshark heuristic chịu capture loss/reorder/offload.
26. **Coi tcpdump kernel drops là router drops.** Đó là thất thoát quan sát ở capture path.
27. **So timestamps các máy mà bỏ clock offset.** Không thể gán thứ tự chính xác.
28. **Thêm public IP, tăng timeout hoặc retry không có evidence.** Có thể che vấn đề, tăng blast radius hoặc duplicate transactions.
29. **Flush conntrack / restart NAT khi chưa thu evidence.** Làm mất state và cắt connections đang tốt.
30. **Đánh dấu resolved sau một lần test.** Idle boundary/load burst/rollout cần monitoring đủ thời gian và traffic scope.

## 20. Hai mươi lăm câu hỏi tự kiểm tra và đáp án

**Câu 1.** Vì sao một request đầu sau thời gian dài không hoạt động thất bại nhưng retry thành công chưa đủ chứng minh NAT idle timeout?

**Đáp án:** Client pool có thể reuse stale socket do server/LB idle close, TLS/upstream connection có thể bị drain, hoặc NAT state expired. Cần connection ID, idle age, TCP FIN/RST/data và NAT state/mapping evidence theo cùng flow.

**Câu 2.** Phân biệt HTTP keep-alive, TCP keepalive và HTTP/2 PING.

**Đáp án:** HTTP keep-alive là cơ chế giữ persistent connection để reuse giữa requests; TCP keepalive là TCP-layer probes do OS/socket cấu hình; HTTP/2 PING là control frame trong HTTP/2 connection, có enforcement policy riêng. Không tự suy một cơ chế bảo đảm state ở mọi NAT/proxy legs.

**Câu 3.** Khi nào `ConnectTimeout` ưu tiên nghi SNAT exhaustion hơn idle timeout?

**Đáp án:** Khi request dùng **fresh connection**, SYN/new mapping attempts gặp lỗi, tỷ lệ failure tăng cùng new connection load và NAT allocation-fail events/counters đúng pool/tuple/time. Chỉ có ConnectTimeout chưa đủ.

**Câu 4.** Nếu client application báo read timeout nhưng không có SYN ở lúc request, điều đó có ý nghĩa gì?

**Đáp án:** Request có thể reuse established connection nên không tạo SYN; cũng có thể pool-acquire chờ mà chưa connect. Phải xem connection lifecycle/phase và TCP data packets, không kết luận SYN bị firewall drop.

**Câu 5.** NAT mapping bị quên sau idle khác backend gửi FIN ở chỗ nào?

**Đáp án:** Với NAT silent expiry, middlebox không còn translation state, old data có thể bị drop; với backend/LB gửi FIN, TCP close đã được phát và có thể quan sát. Cần capture trước/sau NAT, server/LB logs và RST/FIN nguồn để phân biệt.

**Câu 6.** Vì sao cần biết `last packet seen` tại NAT chứ không chỉ `last HTTP request`?

**Đáp án:** TCP keepalive/HTTP2 PING, proxy activity hoặc protocol control có thể làm refresh NAT state giữa các application requests; app idle 10 phút chưa chắc NAT đã idle 10 phút.

**Câu 7.** Cổng source nội bộ `10.20.4.15:52100` có nhất thiết bằng cổng public NAT không?

**Đáp án:** Không. SNAT/PAT có thể đổi thành `203.0.113.6:41000` hoặc một mapping khác tùy policy. Chỉ NAT state/flow logs hoặc capture outside mới xác minh translation.

**Câu 8.** Một public IPv4 có chính xác 65.536 connections dùng được với một remote API không?

**Đáp án:** Không mặc định. Port reservations, per-destination quotas, allocation algorithms, reuse rules, state holds, số egress IPs và device implementation quyết định capacity thực.

**Câu 9.** Tại sao tổng requests/s cao chưa chắc gây cạn cổng SNAT?

**Đáp án:** Nhiều requests có thể reuse một số TCP/HTTP2 connections; NAT allocation pressure liên quan new flow creation rate, occupancy và state lifetime hơn HTTP request rate.

**Câu 10.** Nếu `λ=200` new mappings/s và average state hold `W=120` s, mô hình `L≈λW` cho bao nhiêu?

**Đáp án:** Khoảng 24.000 mappings đang active/retained theo giả định steady-state. Không tự gọi đó là 24.000 *unique public ports* vì mapping/port reuse tùy NAT.

**Câu 11.** `nf_conntrack_count` cao tại app node có chứng minh cloud NAT hết cổng không?

**Đáp án:** Không. Count thuộc local kernel/namespace; cloud NAT có state/capacity riêng. Count cũng không trực tiếp bằng số SNAT port allocations.

**Câu 12.** Tại sao `EADDRNOTAVAIL` có thể không liên quan SNAT?

**Đáp án:** Client không bind được local address/port, thường xảy ra **trước** network SYN/NAT translation. Cần kiểm local ephemeral ports, socket state, address binding và process limits.

**Câu 13.** Một pool-acquire timeout có cần new NAT mapping không?

**Đáp án:** Không nếu request timeout trước khi lấy connection/socket và không có connect attempt mới. Điều tra pool max active, pending waits, leaks và backend latency.

**Câu 14.** Vì sao server access logs không đủ làm mẫu số tính NAT allocation failure rate?

**Đáp án:** Các failed connections bị chặn trước NAT/HTTP không xuất hiện ở server logs, gây selection bias. Cần client new attempts và NAT per-flow failure/count telemetry.

**Câu 15.** `tcpdump` ghi “packets dropped by kernel” có nghĩa mạng đang làm mất packet không?

**Đáp án:** Không. Đó là capture pipeline kernel drops theo OS semantics; không tự là on-wire packet loss. Ghi capture quality, interface/filter và dùng peer capture khi cần.

**Câu 16.** Vì sao Wireshark đánh dấu `tcp.analysis.retransmission` chưa xác định được NAT/root cause?

**Đáp án:** Đây là phân loại dựa capture TCP observations; retransmissions có thể do ACK loss, packet reordering hoặc missing capture, và có nhiều hop gây mất. Cần flow/tuple mapping và captures hai phía.

**Câu 17.** Khi NAT allocation metric = 0, có thể loại trừ mọi lỗi NAT không?

**Đáp án:** Không. Có thể NAT idle-state expiry, asymmetric return path, policy deny hoặc metric không bao phủ device/pool đúng. Chỉ nói counter được quan sát không tăng trong scope đó.

**Câu 18.** Một HTTP 504 từ proxy cho biết NAT client→proxy exhausted không?

**Đáp án:** Không. 504 có thể do proxy timeout khi kết nối/đọc backend, và NAT có thể nằm ở proxy→backend leg. Cần upstream timings, selected backend, proxies/NAT tuples và request ID.

**Câu 19.** Một gRPC `DEADLINE_EXCEEDED` có chỉ lỗi TCP connect không?

**Đáp án:** Không. Deadline gồm pool queue, DNS, connect/TLS, client/server processing, dependency wait và retries. Cần per-phase traces/metrics.

**Câu 20.** Vì sao `curl --resolve` đôi khi không ghim origin IP như mong muốn?

**Đáp án:** Khi dùng HTTP CONNECT proxy, proxy có thể resolve origin; curl overrides client resolver nhưng remote peer có thể là proxy. Phải kiểm actual route/upstream logs.

**Câu 21.** Idle probe cần gì để đảm bảo request sau 600 s dùng socket cũ?

**Đáp án:** Một configured client instance có pool giữ connection, ID/5-tuple, creation/last-I/O timestamps và telemetry `connection_reused`/SYN. Fresh curl process riêng không tái hiện chắc reused socket.

**Câu 22.** Khi nào một request HTTP final 200 vẫn là bằng chứng network degradation?

**Đáp án:** Khi first attempt bị stale reset hoặc new NAT allocation fail nhưng retry sang connection khác thành công; final 200 che latency và failed attempts, cần per-attempt logs.

**Câu 23.** Lỗi chỉ một NAT public egress IP còn có nguyên nhân nào ngoài port exhaustion?

**Đáp án:** Peer allowlist/ACL, routing, HA state, per-device policy, firewall drops hoặc destination-specific behavior. Phân biệt bằng translation success, peer logs, route/capture và allocation error reasons.

**Câu 24.** Phân biệt SNAT exhaustion với QUIC UDP idle issue như thế nào?

**Đáp án:** Xác định transport/family và connection identity; QUIC dùng UDP/connection IDs và NAT UDP state timers, không TCP SYN/keepalive. Kiểm QUIC/edge telemetry, UDP NAT mappings và handshake/fallback, không chỉ TCP allocation counters.

**Câu 25.** Điều kiện nào cho phép tuyên bố “root cause là SNAT port exhaustion”?

**Đáp án:** Đúng NAT owner/pool/destination, failed **new** client connections được ghép với NAT allocation failures/port resource pressure theo 5-tuple/time, alternative local bind/ACL/return/backend causes được kiểm, có controls và before/after validation theo change được phê duyệt. Nếu thiếu mapping, chỉ ghi “suspected SNAT exhaustion”.

## 21. Mẫu báo cáo điều tra có thể kiểm toán

~~~text
INCIDENT:
  ID, owner, severity, affected clients/users/services:
  Symptom and exact error classes/cause chains:
  UTC start/end window, time sync/offset uncertainty:
  First seen after which deploy/route/NAT/LB/config event?:
  Impact by node/pod/zone/namespace/IP family:

REQUEST/CLIENT IDENTITY:
  Request and trace IDs (sanitized), retry attempt:
  Client process/runtime/library and pool config:
  Target scheme/hostname/port/method/route template:
  DNS A/AAAA result and actual selected IP/family:
  HTTP/gRPC/QUIC version/proxy/sidecar route:

CONNECTION:
  Client connection ID and original 5-tuple:
  New or reused? created_at, last I/O, idle_duration:
  Client pool max active, idle/pending, acquire wait:
  TCP connect/TLS/read/total timeout configuration:
  SYN/SYN-ACK/RST/FIN/read/write packet evidence:
  Was a new connection attempt created for this request?:

NAT/STATE:
  Egress gateway/NAT resource, owner, subnet/AZ association:
  NAT inside/original tuple, translated outside tuple:
  NAT pool/public IP/destination class, state ID/age:
  Idle mapping timeout, observed expiry event if any:
  Used/available allocation quota or port block metrics:
  Per-flow allocation failure reason (if available):
  Conntrack state/insert-failed counters in correct namespace:
  Return path/ACL/peer logs:

OBSERVABILITY:
  Client log event timestamp and request/attempt:
  NAT logs/events, backend/proxy logs and matched IDs:
  Metrics names, labels, counter resets, scrape interval:
  New connections/s, request/s, state usage, failures/s:
  Trace sampling and per-phase spans:
  PCAP source/interface/filter/snaplen/capture loss/clock:
  Mapping confidence and missing observations:

COMPETING HYPOTHESES:
  H1 Idle reuse mismatch: evidence for/against:
  H2 SNAT allocation exhaustion: evidence for/against:
  H3 Local bind/pool/DNS/route/TLS/backend: for/against:
  Falsifying test and expected result for each:
  Confirmed facts, likely hypothesis, UNKNOWN fields:

CONTROLLED VALIDATION:
  Fresh vs reused trial population, independent flow count:
  Idle gaps and actual socket reuse:
  Low vs peak load, new-flow rate and sampling:
  NAT resource/pool and destination matching:
  Before/after metric windows with denominators:
  Allowed endpoint, rate/time budget, approval:

REMEDIATION / HANDOFF:
  Proposed action, owner, security/availability risks:
  Change ID, canary scope, rollback/stop conditions:
  Before/after TCP/TLS/HTTP/gRPC health and SLO:
  NAT allocation/expired mapping counters and workload trend:
  Monitoring soak window, alert thresholds:
  Diagnostic tools and capture cleanup, evidence retention:
  Approval and incident closure decision:
~~~

### 21.1. Ví dụ viết kết luận đúng mức chứng cứ

**Dữ liệu mô phỏng:** Trong khoảng 03:20–03:30 UTC, số fresh TCP connections/s tăng từ ~80 lên ~900; NAT pool B có allocation failure counter tăng 230 lần, trong đó 180 events được match với original tuples của client connect timeouts. Reused connections của cùng clients vẫn trao đổi dữ liệu bình thường. Một số failed flows chưa được match; DNS/backend route khác chưa kiểm đủ.

**Diễn đạt đúng:**

> Có bằng chứng mạnh về **SNAT allocation failures ở pool B** đối với 180 client connection attempts đã match được. Mức new connection churn tăng trùng thời gian với port pool pressure; chưa xác định đầy đủ nguyên nhân tạo churn và chưa chứng minh các connect timeout còn lại cùng một cơ chế. Cần đối chiếu client connection reuse configuration, retry behavior, peer policy và NAT per-destination quotas trước khi thay capacity/timers.

**Diễn đạt sai:**

> 10% HTTP timeouts tức một trong mười NAT ports hỏng; tăng timeout và restart gateway là đủ.

### 21.2. Mẫu kết luận riêng cho idle timeout

**Dữ liệu mô phỏng:** Sau idle >600 s, request trên connection C1 lỗi; NAT log cho mapping M1 expired đúng original tuple 300 s trước khi client gửi lại. Client capture có old TCP data retransmitted, NAT inside nhận nhưng outside không forward; fresh C2 thành công. Không có evidence NAT port-allocation failures.

**Kết luận hợp lệ:**

> Trong flow C1/M1, NAT state đã hết hạn trước request reuse; packet data trên connection cũ không được forward qua NAT, còn fresh connection C2 được cấp mapping và thành công. Đây là failure liên quan mismatch giữa client connection reuse lifecycle và NAT state idle time của flow này, **không phải** bằng chứng thiếu ports toàn gateway. Cần đánh giá pool idle eviction/keepalive policy và NAT/LB timers với owner, kiểm các luồng khác trước khi thay cấu hình.

### 21.3. Phân loại mức xác nhận cho Prime/incident owner

| Mức | Ý nghĩa | Câu từ dùng |
| --- | --- | --- |
| Observed | Event/packet/log được đo tại một điểm | “Client gửi TCP data trên C1 lúc …” |
| Correlated | Time/labels tương quan, chưa có mapping | “NAT alloc_fail tăng cùng new_conn/s” |
| Flow-matched | Request/5-tuple/translation ID khớp | “Flow F2 có NAT allocation_failed event” |
| Mechanism-likely | Nhiều nguồn độc lập chỉ cùng boundary | “Phù hợp mạnh với NAT idle expiry” |
| Root-cause verified | Mechanism + controls/falsifiers + owner validation | “Đã xác minh … qua state/capture và before-after” |

Khi còn lỗ hổng do sampling/clock sync/capture loss hoặc provider không có per-flow logs, phải giữ mức “likely/consistent with” và ghi phạm vi, không gắn nhãn “confirmed” chỉ vì dashboard đẹp.

## 22. Khắc phục, kiểm chứng và thu dọn công cụ sau thí nghiệm

### 22.1. Không thay cấu hình ngay khi mới có tương quan

Các thay đổi sau **có thể** liên quan, nhưng chỉ được đánh giá sau khi xác minh cơ chế và owner:

| Chẩn đoán có bằng chứng | Hướng remediation để owner cân nhắc | Rủi ro/đối chứng |
| --- | --- | --- |
| Client giữ stale pooled TCP sockets sau NAT idle expiry | Evict idle sockets sớm hơn state idle; kết nối mới an toàn; kiểm TCP/HTTP keepalive khi phù hợp | Thêm connections/TLS handshakes có thể tăng SNAT churn; cần đo kết nối mới |
| LB/server đóng idle trước client pool | Đồng bộ client pool idle lifetime/drain, xử lý FIN/RST và stale socket retry an toàn | Bảo toàn connection reuse, hạn chế latency/retry side effects |
| SNAT allocation fail do churn quá lớn | Khôi phục reuse, hạn chế new-connection rate/retry storm, capacity/pool/quota review | Giảm quá nhiều concurrency có thể tăng queue, thay NAT pool ảnh hưởng peer allowlists |
| NAT state-table exhaustion | Điều tra state leak/hold, profile traffic; capacity/quota plan | Không flush conntrack; có thể mất live sessions |
| Client local ephemeral ports hết | Kiểm bind/port range, connection lifecycle, socket leaks | Không tăng NAT public IPs theo phản xạ |
| Peer ACL deny public IP B | Đồng bộ allowlist/egress policy qua security owner | Không bypass policy hoặc thay route không review |
| Return path bất đối xứng sau NAT failover | Kiểm state sync/routing symmetry với NetworkOps | Rehash/route changes có blast radius lớn |
| gRPC/HTTP2 upstream idle close | Kiểm channel/subchannel/GOAWAY/keepalive enforcement, proxy drain | PING quá thường xuyên có thể bị server throttle |
| UDP/QUIC state expiry | Kiểm NAT UDP timers, QUIC migration/heartbeat/fallback logs | Không áp TCP SYN/keepalive rules cho QUIC |

Một remediation tưởng hợp lý có thể tạo tác dụng ngược. Ví dụ giảm client pool max-idle từ 15 phút xuống 60 giây tránh stale reuse nhưng làm **nhiều sockets phải mở lại**, tăng new TCP/TLS connections và **làm trầm trọng cạn cổng SNAT**. Cần đo đồng thời cả first-after-idle failure rate **và** new_conn/s, NAT alloc failures, latency/capacity trước/sau.

### 22.2. Thứ tự xử lý có thể áp dụng trong incident

1. **Giữ bằng chứng:** before snapshots, request/flow IDs, translated tuple, per-phase errors, NAT/provider counters và capture files đã bảo vệ.
2. **Xác minh root cause/giới hạn:** điều nào đã chắc chắn, điều nào còn competing hypotheses.
3. **Chọn change nhỏ nhất:** client pool, retry policy, NAT capacity, LB idle config hay peer allowlist; một biến/canary nếu có thể.
4. **Đánh giá blast radius:** zone/subnet/egress IP, HTTP/TLS stack, existing TCP connections, sidecar/backend, quotas và customer traffic.
5. **Lập rollback/stop conditions:** mức error/latency/NAT allocation failure threshold, automatic vs manual response, owner.
6. **Triển khai có kiểm soát:** theo change management, không flush NAT state, không bypass TLS/firewall.
7. **Xác minh hai chế độ:** low-traffic after-idle và peak new-connection windows tương ứng với hai failure mechanisms.
8. **Theo dõi đủ thời gian:** ít nhất qua khoảng idle gap liên quan và một load/time window đại diện nếu được phép, với sample/denominator hợp lý.
9. **Thu dọn:** dừng các bounded captures/traces, khôi phục debug logging/sampling tạm, bảo toàn evidence và đóng tạm quyền.
10. **Bàn giao:** residual risks, owner, alert thresholds, rollback readiness, evidence và incident summary.

### 22.3. Ma trận kiểm chứng sau remediation

| Phép đo | Trước thay đổi | Sau thay đổi | Cần khớp gì? |
| --- | --- | --- | --- |
| Reused after-idle error rate | N lỗi / N reused trials | Cùng cohort/idle gaps | Connection identity, path, times |
| Fresh connect failure rate | N thất bại / N new attempts | Same NAT pool/destination/zone | Đúng mẫu số |
| NAT port allocation failures/s | Delta counters đúng resource | Same traffic/load windows | Scrape resets, per-pool scope |
| New TCP connections/s | Churn/peak | Sau pool/retry config | Không tạo port pressure mới |
| NAT active/held mappings | Port state occupancy | Theo same interval/load | Semantics device/provider |
| TCP SYN/RST/retransmissions | Flow-matched captures | Targeted observations | Clock and capture quality |
| TLS handshake + HTTP/gRPC status | Same target/protocol/client | Same SNI/route/deadline | Không thay path vô tình |
| p95/p99 latency và error budget | Correct labels/histograms | Same population/traffic | Không lấy mean-of-p95 |
| Debug exposure/resources | Capture/logging/tunnels active? | Gone/retained-approved | Security and evidence retention |

Nếu sau cleanup một HTTP GET health trả 200 nhưng production gRPC/HTTP/3 vẫn lỗi, validation chưa đủ. Nếu NAT allocation failure giảm nhưng client pool wait và backend 504 tăng, chỉ có **một phần** vấn đề cải thiện.

### 22.4. Kiểm thử chức năng và bảo mật

Phép kiểm cuối nên dùng đúng network namespace, proxy/sidecar, selected IP family, DNS behavior, TLS trust/SNI và HTTP/gRPC route như production. Thử negative security access (đảm bảo diagnostic temporary allow/tunnel đã đóng) chỉ từ nguồn có quyền; không quét cổng mạng rộng. Xác minh read-only routes/firewall/NAT state sau change, logs/metrics/traces chuẩn vẫn hoạt động và GitOps/IaC không tái tạo debug overrides.

### 22.5. Thu dọn capture và lưu evidence

Đóng **đúng capture process/session** đã được phê duyệt (graceful stop), xác minh file flush, checksum/metadata và chuyển vào kho lưu có ACL/retention; không xóa raw PCAP hoặc NAT flow logs trước khi incident owner xác nhận evidence đã bảo toàn. Nếu triển khai debug pods/port-forward, đóng đúng session/resource theo owner; không xóa production pods hay flush conntrack chỉ để “dọn sạch”. Không để extra logging hoặc TLS debug secrets tiếp tục tồn tại vô hạn.

### 22.6. Khi nào chưa được tuyên bố “resolved”?

- Không có mapping từ request→flow→NAT dù kết luận “port exhausted”.
- Một cohort after-idle vẫn gặp stale timeout dù peak đã ổn.
- NAT allocation failures về 0 nhưng traffic/new_conn rate giảm mạnh do tải chuyển nơi khác; chưa so cùng điều kiện.
- Retry ẩn lỗi first attempts; final HTTP 200 che request latency tăng.
- Một egress IP/zone/destination chưa được kiểm và thuộc nhóm ảnh hưởng ban đầu.
- Captures có packet loss/clock skew lớn mà inference dựa timing chính xác.
- Remediation chưa qua đủ idle/load window hoặc GitOps reconcile cycle.
- Temporary access/logging/capture chưa thu dọn, evidence chưa bảo quản.

Chọn trạng thái **partially mitigated**, **monitoring**, **root cause likely** hoặc **pending validation** theo dữ liệu thực, không đánh dấu đóng cho đẹp dashboard.

## 23. Kết luận: hai cơ chế khác nhau, một quy trình đo chứng cứ

Lỗi gián đoạn sau idle và lỗi cạn cổng SNAT có thể giống nhau ở tầng ứng dụng, nhưng tạo dấu vết khác khi nhìn **vòng đời kết nối và NAT mapping**:

- **Idle mismatch:** connection **đã từng hoạt động**, client reuse sau một khoảng im lặng; LB/server/NAT/firewall có thể đã đóng hoặc quên state. Tập trung vào **connection age, last-I/O, reused=true, FIN/RST/data retransmission và state expiry**.
- **SNAT exhaustion:** thiết bị NAT không cấp được mapping cho một số **new flows** khi port blocks/state/quota chịu áp lực. Tập trung vào **new connections/s, original/translated tuples, allocation failure reason, per-pool/egress/destination utilization và control groups**.
- **Các nguyên nhân giả dạng:** local ephemeral port, file descriptor hoặc pool starvation; DNS/IP-family/route; peer ACL; LB upstream/backend queue; TLS validation; HTTP/gRPC/QUIC. Các nguyên nhân này phải được loại trừ bằng phép đo ở **đúng giai đoạn và đúng network leg**.

### 23.1. Sáu câu hỏi ghi nhớ

1. **Request lỗi là attempt nào?** Logical request, retry và connection ID có khớp không?
2. **Kết nối mới hay cũ?** Có SYN mới, được reuse hay timeout ở pool trước connect?
3. **Lỗi sau idle hay tại peak new-connection rate?** Có phân nhóm theo idle gap/time/load không?
4. **Đã nhìn được NAT thật chưa?** Original tuple, translated tuple, state owner, alloc failure/expiry log có khớp không?
5. **Có bằng chứng độc lập không?** Client logs, NAT counters/flow logs, peer/LB traces và two-sided captures có chung identity/time không?
6. **Thay đổi nào an toàn nhất và kiểm chứng ra sao?** Có owner, giới hạn, rollback, so fresh/reused & peak/idle, cleanup/retention không?

### 23.2. Một câu báo cáo mẫu

> “Lỗi gián đoạn đã được tách thành hai cohorts: request trên reused connections sau idle và connect attempts tạo fresh NAT mappings lúc peak. Các flow đã xác minh được ghép với NAT expiry hoặc allocation failure theo original tuple/time; những requests chưa match được tiếp tục để UNKNOWN và cần peer capture/log kiểm thêm. Thay đổi remediation chỉ được phê duyệt sau khi đo đồng thời stale-after-idle, new-connection churn, NAT allocations và HTTP/TLS success.”

**Thông điệp cuối:** Muốn tìm nguyên nhân lỗi gián đoạn do idle timeout hoặc cạn cổng SNAT, hãy đo đúng **kết nối cũ hay mới, ánh xạ NAT có còn hay được cấp không, packet đi qua ranh giới nào, và request ở pha nào**, rồi kiểm chứng bằng logs, metrics, traces và capture trước khi thay cấu hình theo phỏng đoán.
