# Nhận diện chỉ một nhánh ECMP, NAT hoặc backend hoạt động không ổn định

## 1. Bài toán: cùng một API, lúc thành công lúc thất bại

Một dịch vụ đặt hàng gọi `https://api.example.com/v1/orders`. Trong 15 phút có khoảng 8–12% request timeout, phần lớn request khác nhanh và trả HTTP 200. Người vận hành thử `curl` một lần từ laptop thì thành công; thử lại ba lần từ máy chủ cũng thành công. Giám sát cho thấy p95 latency tăng nhưng DNS không báo lỗi diện rộng. Một kỹ sư đề nghị tăng timeout toàn bộ client, người khác muốn restart tất cả backend, người khác lại nghi đường truyền ISP.

Đây là kiểu **lỗi gián đoạn theo một nhánh xử lý**: một tập con kết nối hoặc request bị phân phối vào đường mạng, thiết bị NAT hoặc backend không ổn định, trong khi những nhánh khác vẫn phục vụ bình thường. Nếu chỉ thử một kết nối, ta có thể luôn rơi vào nhánh tốt và không tái hiện lỗi; nếu thử rất nhiều request trên **một** TCP keep-alive connection, ta cũng có thể liên tục mắc ở một nhánh xấu rồi kết luận sai rằng toàn hệ thống hỏng.

Bài học thuộc chương **Lỗi gián đoạn** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình từ **triệu chứng → phạm vi ảnh hưởng → DNS, IP, routing, TCP, TLS, HTTP → đối chiếu log, metrics và gói tin**, khoanh vùng nguyên nhân thay vì thay đổi cấu hình theo phỏng đoán.

### 1.1. Kết quả học tập

Sau bài, bạn có thể:

1. Giải thích tại sao ECMP, NAT, load balancer và client connection pool tạo ra mô hình “một phần thành công, một phần thất bại”.
2. Phân biệt **flow-level**, **connection-level**, **request-level**, **client/zone-level** và **time-window-level** intermittency.
3. Lập bản đồ 5-tuple trước/sau SNAT, DNAT, proxy và backend selection; không nhầm một request logic với một TCP connection.
4. Hiểu ECMP hashing, source port, IP family, flow stickiness, route churn, return-path symmetry và giới hạn của traceroute.
5. Kiểm tra conntrack/NAT table, port allocation, session state, TCP reset/timeout và per-egress-IP behavior.
6. So sánh backend theo instance, version, zone, health check, sticky session, weighted routing, canary và upstream attempt logs.
7. Thiết kế phép thử có kiểm soát trên **nhiều flow độc lập**, tính tỷ lệ lỗi kèm độ bất định thay vì suy từ vài lần `curl`.
8. Sử dụng các lệnh đọc-only, captures giới hạn và logs/counters để cô lập nhánh lỗi; viết báo cáo có chứng cứ và phương án xác minh an toàn.

### 1.2. Nguyên tắc

> **Một lần thành công không bác bỏ lỗi gián đoạn.** Một tỷ lệ lỗi khoảng 1/n có thể gợi ý một trong n nhánh xấu, nhưng **không chứng minh** có đúng n nhánh: traffic weights, hashing không đều, retries, connection reuse, NAT pool và thay đổi theo thời gian có thể tạo cùng tỷ lệ.

Địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, IPv6 `2001:db8::/32` và hostname `api.example.com` dưới đây chỉ dành cho ví dụ tài liệu. Không thực hiện capture hoặc kết nối tới hệ thống chưa được cấp phép; mọi lệnh thử phải có thời gian, tốc độ và phạm vi nhỏ.

## 2. Nhánh lỗi có thể nằm ở đâu?

### 2.1. Mô hình tổng thể

~~~text
                           DNS A/AAAA
Client / service ────────────────────────────────────────────┐
   |                                                         |
   | TCP/UDP flow                                             |
   v                                                         v
Client gateway/route                                      VIP/hostname
   |
   +-- ECMP hash ── path A ── router/uplink A (healthy) ──┐
   |                                                      |
   +-- ECMP hash ── path B ── router/uplink B (loss) ─────┤
                                                          v
                                              NAT / firewall / egress
                                                 |           |
                                            SNAT IP-1     SNAT IP-2
                                                 |           |
                                                 +-----------+
                                                         |
                                                         v
                                               L4/L7 load balancer
                                                  |    |     |
                                                  v    v     v
                                               pod-1 pod-2 pod-3
                                               good  bad   good
~~~

Sơ đồ chỉ minh họa các lớp phân phối có thể có, **không** khẳng định mọi hệ thống đều nối các thành phần đúng thứ tự trên. ECMP có thể có ở nhiều hop; NAT có thể xảy ra trước hoặc sau ECMP; L4 LB có thể DNAT/DSR, L7 LB thường tạo kết nối upstream riêng. Một request có thể đi qua nhiều điểm phân nhánh cùng lúc.

### 2.2. Ba kiểu “một nhánh xấu” chính

| Phạm vi | Cơ chế điển hình | Dấu vết thường thấy | Cần xác minh |
| --- | --- | --- | --- |
| **ECMP / đường mạng** | Hash một phần flows vào next-hop/uplink lỗi, MTU khác, ACL hoặc route bất đối xứng | Cùng đích nhưng một số 5-tuples SYN lặp/mất gói, latency khác nhau | Next-hop/route hash thực, counters per link, captures hai phía |
| **NAT / stateful firewall** | Chỉ một egress IP, port block, conntrack shard, failover node hoặc state bị lỗi | Lỗi gắn public source IP/port, NAT allocation failure, conntrack invalid/drop | NAT mapping, connection/state table, drop/port metrics |
| **Backend / LB** | Một endpoint unhealthy nhưng còn trong pool, canary lỗi, sticky session hoặc retry sai | Lỗi gắn backend ID/zone/version; proxy trả 502/503/504; một pod logs lỗi | Per-backend health/status/timing, route/weight/affinity, direct safe probe |

Các kiểu này có thể cùng tồn tại. Ví dụ một backend chỉ lỗi khi nhận traffic qua **một** path NAT, hoặc một AZ bị lỗi return route nhưng LB vẫn coi endpoint healthy.

### 2.3. Cần phân biệt “nhánh” theo đơn vị nào

| Đơn vị quan sát | Có thể thay đổi ở mỗi lần thử? | Ví dụ |
| --- | --- | --- |
| DNS resolution | Địa chỉ A/AAAA, cache, CDN steering | IP A tốt, IP B lỗi |
| TCP/UDP flow | Source IP/port, destination IP/port, protocol, ECMP hash | TCP port 52001 đi path A, 52002 đi path B |
| NAT mapping | Translated source IP/port hoặc destination | Cùng internal client được gán egress IP khác |
| TCP connection | Connection pool, reuse, idle timeout | Một connection cũ reset, connection mới OK |
| HTTP/2 / gRPC stream | Nhiều requests trên cùng TCP connection | Một stream/backend route lỗi nhưng không có SYN mới |
| HTTP request | L7 routing, cookies, headers, canary, retry attempts | Request header X đi backend thử nghiệm |
| Client/pod/zone | Node, subnet, route table, mesh config | Chỉ pod trên node-7 timeout |
| Thời điểm | Failover, route churn, rollout, saturation | Tất cả lỗi trong 30 giây khi BGP convergence |

Nếu không xác định **đơn vị thử**, không thể tính tỷ lệ lỗi đáng tin. 100 request trên một TCP connection không phải 100 quan sát độc lập đối với ECMP hash; nhưng có thể là 100 quan sát khác nhau đối với một bộ chọn backend theo từng HTTP request ở L7.

## 3. ECMP: cơ chế và điều không được giả định

### 3.1. ECMP là gì?

**Equal-Cost Multi-Path (ECMP)** cho phép thiết bị định tuyến chọn một trong nhiều next-hop có cùng cost tới cùng prefix đích. Để giảm packet reordering, nhiều thiết bị chọn theo **flow hash** và giữ các packet của cùng flow trên một next-hop. Hash input có thể gồm source/destination IP, protocol, TCP/UDP ports, IPv6 flow label hoặc dữ liệu encapsulation, tùy thiết bị và cấu hình.

~~~text
5-tuple: (src IP, src port, dst IP, dst port, protocol)
                           |
                           v
                    hash / hash policy
                           |
               +-----------+-----------+
               |                       |
          next-hop A               next-hop B
          90% packet OK            packet loss / MTU issue
~~~

Đây là sơ đồ *phân luồng*, không có nghĩa ECMP luôn chia đúng 50/50 hoặc luôn dùng đầy đủ 5-tuple. Một số platform dùng L3-only hash, weighted UCMP, per-packet load balancing, flowlet switching hoặc resilient hashing. Phải kiểm **thiết bị cụ thể** và trạng thái tại thời điểm incident.

### 3.2. Vì sao thay source port có thể đổi đường?

Hai kết nối TCP mới cùng source/destination IP nhưng khác source port tạo hai 5-tuples. Nếu hash có tính L4 ports, có thể đi hai next-hop. Điều này giải thích vì sao:

~~~text
192.0.2.10:51001 -> 198.51.100.20:443   => path A => OK
192.0.2.10:51002 -> 198.51.100.20:443   => path B => timeout
192.0.2.10:51003 -> 198.51.100.20:443   => path A => OK
~~~

Các mapping trên là ví dụ giả định; hash có thể không đổi khi source port đổi nếu cấu hình chỉ dùng IP, hoặc thay đổi sau NAT. Nếu kết quả request phụ thuộc source port, nó **gợi ý phân nhánh theo flow**, không riêng ECMP: L4 LB và NAT allocators cũng dùng port/hash.

### 3.3. NAT làm thay đổi đầu vào hash

Giả sử client nội bộ `10.20.0.15:51001` đi qua SNAT thành `203.0.113.5:42001`. ECMP **sau** NAT có thể hash trên tuple translated; ECMP **trước** NAT hash trên tuple nội bộ. Nếu có thêm tunnel, underlay ECMP có thể hash trên **outer IP/UDP ports** thay vì inner flow. Khi so đường đi phải đánh dấu **từng điểm NAT/encapsulation**; không dùng source port nhìn từ client để suy next-hop của một router ở phía sau SNAT.

### 3.4. Lỗi chỉ một next-hop biểu hiện như thế nào?

Một số mẫu:

- **SYN timeout:** một next-hop/ACL drops SYN hoặc SYN-ACK ở một chiều.
- **TCP connect OK nhưng tải lớn timeout:** MTU/PMTUD black hole, link errors, policing hoặc fragmentation issues trên nhánh B.
- **Chỉ UDP/QUIC lỗi:** hash/policy cho UDP khác TCP, UDP timeout/state, tunnel MTU.
- **Một flow ổn định bị gián đoạn khi route thay đổi:** rehash sau link failover, BGP/OSPF convergence, stateful firewall return path thay đổi.
- **Một AZ/subnet lỗi:** ECMP áp dụng tại router khác, source-IP based hash, route/policy ràng buộc theo vùng.

### 3.5. Bẫy “ECMP chia theo request”

ECMP thường chọn **theo flow**. Nếu một ứng dụng gửi 100 HTTP/2 requests trên cùng TCP connection, chúng có thể đi cùng nhánh ECMP. Ngược lại, gateway HTTP ở tầng 7 có thể phân phối từng request tới backend khác ngay cả khi client giữ một connection. Một người thấy tỷ lệ 25% HTTP errors không thể kết luận “1 trong 4 ECMP next-hops” khi chưa kiểm request→connection→path mapping.

### 3.6. Traceroute có thể dẫn tới kết luận sai

Traditional traceroute thường tạo probes có khác destination port, source port hoặc sequence; nếu ECMP hash theo các fields này, mỗi TTL probe có thể đi **nhánh khác** và dựng nên một “đường đi” mà không flow nào thật sự đi trọn vẹn. Paris-traceroute style probing cố giữ hash-relevant fields ổn định để suy một flow path tốt hơn, nhưng không bảo đảm biết mọi hash field/device behavior. ICMP TTL exceeded có thể bị rate limit, filter hoặc sinh ở control plane, không phản ánh loss trong data plane.

**Không kết luận một hop mất gói** chỉ vì traceroute/mtr hiển thị `* * *` ở một hop trung gian trong khi các hop sau và đích vẫn phản hồi bình thường. Cần đối chiếu end-to-end loss, counters interface, two-sided capture hoặc flow-aware telemetry.

## 4. NAT và stateful firewall: nhánh lỗi nằm ở phiên ánh xạ

### 4.1. SNAT và DNAT thay đổi tuple

~~~text
Inside client:
  10.20.0.15:51001 -> 198.51.100.20:443/TCP
                       |
                       v
SNAT firewall/egress:
  203.0.113.5:42001 -> 198.51.100.20:443/TCP
                       |
                       v
Outside server sees:
  203.0.113.5:42001 -> 198.51.100.20:443/TCP
~~~

NAT phải duy trì mapping/connection state để chuyển response về client. `source port` ngoài và trong có thể khác; source IP cũng có thể được chọn từ một **SNAT pool**. Khi multiple NAT devices/paths cùng tham gia, return traffic có thể đi thiết bị không có state của flow rồi bị drop.

**DNAT** thường đổi destination VIP/port thành backend; **full-proxy LB** terminate kết nối và mở kết nối mới, không nên xem như DNAT đơn thuần. Firewall có thể dùng conntrack/state ngay cả khi không NAT.

### 4.2. Tại sao chỉ một NAT node/IP gặp lỗi?

| Nhóm | Hiện tượng có thể | Dấu vết |
| --- | --- | --- |
| Egress pool một IP lỗi | Peer allowlist/geo/ACL chỉ chặn public IP B | Lỗi gắn `translated.src_ip=B` |
| Port allocation | NAT port block/capacity hoặc port exhaustion | Allocation failures, per-pool utilization, conntrack failures |
| State table | Conntrack table đầy, stale state hoặc timeout quá ngắn | `insert_failed`/`drop` counters, state lookup logs |
| Asymmetric path | SYN đi NAT-A, SYN-ACK về NAT-B thiếu state | Client SYN retransmission; NAT-B invalid/no state |
| Firewall policy | Rule áp khác theo zone/interface/translated tuple | Policy/rule counters, drop logs có tuple |
| Session timeout | TCP/UDP idle mapping bị quên trước client | Reset/timeout sau idle, retransmission |
| NAT failover | Mapping không replicate hoặc state mất khi chuyển active node | Lỗi cụm thời gian failover, state-sync metrics |

Conntrack capacity và NAT port allocation là hai vấn đề liên quan nhưng **không đồng nhất**. `nf_conntrack_count` cao không tự chứng minh NAT hết cổng; hệ thống có thể không dùng Linux conntrack hoặc dùng thiết bị NAT chuyên dụng. Tương tự `conntrack -L` chỉ hiển thị state trên **chính network namespace/host** mà lệnh nhìn thấy, không phải state của cloud NAT gateway ngoài máy.

### 4.3. Sử dụng port lại và giới hạn số cặp đích

NAT có thể dùng đồng thời các translated source ports giống nhau cho những flows khác nhau **nếu toàn bộ external tuple khác nhau và implementation cho phép**; không tính dung lượng bằng cách đếm 65.536 ports × số IP một cách máy móc. Số ports khả dụng còn phụ thuộc reserved ranges, port allocation policy, connection tracking, peer tuple, TCP TIME_WAIT/state hold và limits per destination. Khi nghi SNAT exhaustion, cần **counter allocation failures theo chính NAT device/pool** và mapped source IP/port; không chỉ nhìn `ss -s` trên application host.

### 4.4. NAT gateway và DNS

Client có thể resolve nhiều IP và mỗi đích dùng NAT mapping/egress IP khác; backend/CDN cũng có thể allowlist theo egress IP. Vì vậy cần ghi:

~~~text
hostname -> resolved A/AAAA -> selected destination IP
inside source IP:port
translated source IP:port
NAT device ID / zone / time
backend / peer response status
~~~

Nếu chỉ thấy DNS answer và public IP ở một web “what is my IP” endpoint, chưa chắc request production dùng cùng NAT path (proxy, route policy, dual stack hoặc per-destination hashing có thể khác).

## 5. Backend và load balancing: một endpoint không ổn định

### 5.1. Pool tốt/xấu và các tầng LB

~~~text
Client connection -> L4 LB (flow choice) -> backend-1, -2 or -3

Client HTTP/2 -> L7 gateway
               |
               +-- HTTP request A -> backend-1
               +-- HTTP request B -> backend-2
               +-- HTTP request C -> backend-3
~~~

L4 load balancer thường phân phối theo connection/flow; L7 gateway có thể chọn upstream theo request, route, header, cookie hoặc sticky policy. Một L7 proxy còn có **upstream connection pool**, nên nhiều downstream requests có thể chia cùng backend TCP connection. Đừng suy backend routing từ số lượng client TCP SYN.

### 5.2. Vì sao health check báo healthy nhưng request lỗi?

Health probes có thể chỉ GET `/healthz`, không đụng database thật, auth, write path, TLS/mTLS policy, gRPC method hoặc dữ liệu vùng. Một backend có thể:

- Trả 200 cho health probe nhưng lỗi 500 khi gọi `/v1/orders`.
- Có cert/trust/mTLS riêng sau rollout làm gateway→backend TLS fail.
- Có route/port/socket bind đúng ở health port nhưng ứng dụng thật không lắng nghe đúng port.
- Có connection pool cạn, GC pause, CPU throttling, memory pressure hoặc file descriptor exhaustion.
- Đang draining, terminated hoặc readiness thay đổi nhưng LB membership/caches chưa đồng bộ.
- Chỉ lỗi khi sticky session/hash key cụ thể dẫn traffic tới shard lỗi.

Health check “healthy” chỉ xác nhận **tiêu chí health check đó** trong một cửa sổ, không xác nhận mọi endpoint nghiệp vụ.

### 5.3. Tỷ lệ lỗi 25% không chứng minh một trong bốn backend xấu

Nếu một pool có bốn backend với weights bằng nhau, traffic phân đều thực và **mỗi request chọn một backend độc lập**, một backend hoàn toàn lỗi sẽ cho khoảng 25% errors. Nhưng:

- Weights có thể 60/20/10/10 hoặc canary split 5%.
- LB có least-connections, consistent hashing, affinity hoặc locality routing.
- Client retries có thể che first-attempt failures, làm client-visible rate thấp hơn.
- Một backend có thể chỉ lỗi cho một route, payload hoặc session.
- Connection-level stickiness làm mẫu request liên tiếp không độc lập.
- DNS và NAT branch cũng có thể tạo 25%.

Do đó cần phân nhóm bằng **backend ID trên *mỗi upstream attempt***, không chỉ suy từ tỷ lệ tổng.

### 5.4. Các trường log upstream hữu ích

| Field | Dùng để xác định |
| --- | --- |
| Request/trace ID, attempt number | Cùng request logic qua retries |
| Downstream local/remote tuple | Nhánh client→LB |
| Upstream IP:port, backend/pod ID, zone, version | Backend nào được chọn |
| Upstream connect/handshake/header/response timing | Lỗi ở connect, TLS hay xử lý |
| Upstream status/error reason | Backend trả lỗi hay gateway tự tạo |
| LB policy/route/weight/stickiness key **dạng hash đã che** | Vì sao request được chọn nhánh |
| Health status và membership change timestamp | Backend có đang trong pool không |

Không log trực tiếp cookie/session ID, tokens hoặc nguyên vẹn sticky key chứa PII. Nếu có nhiều upstream attempts, hãy giữ **từng** attempt; một HTTP 200 sau retry vẫn có thể che 502/timeout ở backend A.

## 6. Chẩn đoán bắt đầu từ định danh flow, thời gian và pha lỗi

### 6.1. Một dòng chứng cứ tối thiểu

~~~text
UTC timestamp                  2026-12-08T03:10:15.240Z
client/pod/node/zone           checkout-7f9 / node-3 / zone-b
request/trace ID               diag-req-0017 / trace-... (redacted)
target                         https://api.example.com:443/v1/orders
DNS answer / chosen IP         198.51.100.20 / IPv4
inside 5-tuple                 10.20.0.15:52117 -> 198.51.100.20:443 TCP
proxy / service mesh           direct / sidecar ID if present
translated source              203.0.113.5:42117 (from NAT state)
ECMP next-hop                  unknown (not inferred from port alone)
LB downstream / upstream       connection ID, attempt ID, backend-2
backend/pod/version            backend-2, zone-c, release-42
phase and error                TCP connect timeout, elapsed=3000 ms
captured SYN/SYN-ACK/RST       SYN retransmissions, no SYN-ACK at client
time/clock quality             UTC; offsets and ± uncertainty
~~~

Tất cả giá trị trên là dữ liệu **giả lập**. Không nhất thiết hệ thống có sẵn mọi field; đánh dấu `UNKNOWN` thay vì tự điền. Để liên kết NAT source từ client với IP public sau NAT, phải có **NAT device log/state** hoặc capture đúng hai phía; việc `curl` cho biết local port không chứng minh translated port.

### 6.2. TCP 5-tuple, UDP flow và request ID

TCP connection thường phân biệt bằng source IP, source port, destination IP, destination port và TCP protocol. UDP không có connection establishment tương đương TCP; thiết bị có thể theo dõi pseudo-flow/state theo tuple và timeout. QUIC có connection IDs và khả năng migration — chỉ dùng UDP 5-tuple có thể không đại diện toàn vòng đời QUIC connection.

Một TCP connection có thể mang nhiều HTTP/1.1 sequential requests hoặc HTTP/2 multiplexed streams; một HTTP request có thể trải nhiều connections vì retry, redirects, proxy hoặc failover. Vì vậy:

- **Khi điều tra ECMP**: đơn vị so là flows/hashes và next-hops, thường cần source port/tuple sau các điểm biến đổi.
- **Khi điều tra NAT**: đơn vị so là NAT translations, public IP/port, device, state transitions và flow times.
- **Khi điều tra backend**: đơn vị so là **upstream attempts** và selected backend, không chỉ client connections.
- **Khi điều tra HTTP/gRPC**: đơn vị so là request/RPC, retry, stream và response status.

### 6.3. Xác định pha thất bại

~~~text
resolve DNS
    |
choose A/AAAA / route / proxy
    |
TCP SYN -> handshake         (or UDP/QUIC handshake)
    |
TLS handshake / ALPN / SNI
    |
HTTP request submitted
    |
LB chooses upstream / NAT state / backend
    |
server process / dependency / response
    |
HTTP/gRPC result or timeout
~~~

| Dấu hiệu chính | Câu hỏi ưu tiên | Một nhánh lỗi có thể biểu hiện |
| --- | --- | --- |
| `UnknownHostException` hoặc DNS timeout | Resolver, cache, A/AAAA và namespace | Chỉ DNS resolver/zone/path B lỗi |
| TCP SYN không được đáp | Source/dest tuple, path/NAT/LB, return route | Một ECMP hop/NAT shard/drop policy |
| SYN→RST / refused | Ai gửi RST? Có listener? Proxy/LB reset? | Một backend không listen, một path reject |
| TCP OK, TLS fail | SNI/CA/trust/cipher/mTLS/ALPN | Một backend/cert chain hoặc termination node lỗi |
| TLS OK, HTTP 502/503/504 | LB upstream status/timings, backend/pool | Một backend slow/health mismatch |
| TCP established, read timeout | Socket reuse, flow control, server queue | Một upstream/backend chậm; NAT state hết hạn |
| Lỗi chỉ HTTP/2/QUIC/gRPC | Multiplex, ALPN, UDP path, retries/deadlines | Một protocol path khác TCP health check |

**Phân pha giúp tránh thử sai tầng:** tăng TCP connect timeout không sửa TLS certificate; sửa DNS không giải quyết một backend `/healthz` tốt nhưng business route 500; restart JVM không phải chứng minh NAT state đúng.

### 6.4. Phân nhóm thay vì cộng gộp error rate

Nếu có logs/metrics, nhóm theo:

~~~text
client zone/node/pod
destination resolved IP / IP family
protocol TCP / UDP-QUIC / HTTP version
inside source IP / translated public IP
proxy/egress gateway/NAT device
LB listener/route/backend ID/backend version
time bucket (minute/second tùy resolution)
connection new/reused; attempt number
error phase/status
~~~

Không đưa raw `trace_id`, request ID, full URL hoặc ephemeral port vào metrics labels vì cardinality và quyền riêng tư. Những field chi tiết phù hợp với **logs hoặc incident table**, còn metrics thường dùng zone, route template, status class, backend pool và device.

### 6.5. Thời gian phải so được giữa các máy

Log client, NAT gateway, LB và backend có thể lệch clock. Ghi UTC, timezone/offset và độ không chắc chắn; phân biệt **event timestamp** với log ingest/index time. Nếu client timestamp sai +300 ms, backend lại −200 ms, có thể xuất hiện “backend trả lời trước khi client gửi”. Không khẳng định thứ tự trong vài millisecond khi clock uncertainty lớn hơn độ chênh.

Elapsed `time_connect`/`time_appconnect`/`time_starttransfer` từ một curl process thường được dùng để đo các pha ở **một điểm**, nhưng có thể bị ảnh hưởng proxy, DNS cache, socket reuse hay redirects; không suy one-way network latency bằng cách trừ hai host timestamps chưa đồng bộ.

## 7. Preflight: đọc trạng thái trước khi thử thay đổi

### 7.1. Thu bối cảnh deploy, route và sự cố

Đặt một incident window rõ ràng:

~~~text
2026-12-08T03:00:00Z .. 2026-12-08T03:15:00Z
Symptom: ~10% new TCP connects to api.example.com:443 timeout
Population: pods in zone-b? all zones? only one destination IP?
First seen: after route update? backend rollout? NAT failover?
Controls: working clients/pods in same time window
Unknown: actual ECMP next-hop, translated egress IP
~~~

Phải phân biệt thời điểm thực của event với thời điểm dashboard ingest logs. Một lần test sau khi failover tự hồi phục không bác bỏ sự cố trước đó. Thu change timeline (routing, firewall, NAT, LB membership, health check, deployment) nhưng **không suy cause chỉ vì xảy ra gần nhau**.

### 7.2. Linux: hệ điều hành, interface, route và TCP sockets

~~~bash
# Lệnh đọc-only, chạy trong đúng host/network namespace có quyền.
date --iso-8601=seconds
ip -br address
ip -s link show
ip route show
ip -6 route show
ip rule show

# Route lookup local tới đích hiện tại; không phản ánh mọi ECMP hop phía xa.
ip route get 198.51.100.20

# Tổng quan TCP; không đảm bảo mọi process socket có thể nhìn thấy.
ss -s
ss -tnpi 'dport = :443'
~~~

`ip route get` có thể cho selected nexthop trong **kernel local** cho bộ tham số probe, nhưng không cho biết router ECMP ở xa đã chọn nhánh nào. Để kiểm đường theo source IP/table/mark/port, cần dùng các selector do phiên bản `iproute2` và chính route policy hỗ trợ; route lookup đơn giản không mô phỏng toàn bộ application socket, NAT, service mesh hoặc policy routing.

### 7.3. Linux: DNS và actual destination

~~~bash
# Kiểm OS/NSS name resolution: có thể khác Java/Netty DNS cache.
getent ahosts api.example.com

# Nếu có dig, xem A và AAAA; output chỉ thuộc thời điểm test.
dig api.example.com A
dig api.example.com AAAA

cat /etc/resolv.conf
~~~

Nếu hostname có nhiều A/AAAA và chỉ một đích lỗi, đây có thể là **DNS/CDN address selection** chứ không phải ECMP sau cùng một IP. Không bỏ qua Happy Eyeballs, IPv4/IPv6, TTL và client-specific DNS cache. Từ `dig` bên ngoài pod không xác nhận IP mà request production thật sự chọn.

### 7.4. Kubernetes: pod, node, EndpointSlice và LB population

~~~bash
# Chỉ đọc object trong namespace được phép.
kubectl get pods -n demo -o wide
kubectl get service -n demo -o wide
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=api-service -o wide

# Đọc một pod/sidecar liên quan, thay tên thật.
kubectl describe pod -n demo api-pod-1
~~~

Tên namespace/service/pod trong ví dụ không tồn tại mặc định. `EndpointSlice` báo endpoints và điều kiện trạng thái do control plane cung cấp; không chứng minh traffic từ client đã chọn backend đó hoặc backend ứng dụng đang xử lý tốt mọi route. Service selection có thể chịu tác động kube-proxy/eBPF dataplane, topology hints, client routing, ingress/controller và service mesh; **không** giả định một Service luôn round-robin per request. Chỉ khi biết dataplane thực mới diễn giải backend selection chính xác.

### 7.5. Windows: đọc socket/route/NIC statistics

~~~powershell
Get-Date -Format o
Get-NetAdapter | Format-Table Name, Status, LinkSpeed
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetTCPConnection -State Established |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State
Get-NetAdapterStatistics | Format-Table Name, ReceivedBytes, OutboundBytes
~~~

Driver/platform khác nhau có thể expose thêm counters. Windows `pktmon` hỗ trợ packet/drop observations ở một số components tùy build; không coi nó là hardware tap của router phía xa. Snapshot socket không luôn giữ connection đã timeout và biến mất.

### 7.6. Cần quyền đến đúng lớp hệ thống

App owner có thể đọc app request logs nhưng không xem NAT table cloud; network owner có thể xem ECMP route/counters nhưng không xem user payload; SRE có thể nhìn load balancer backend health nhưng thiếu TLS truststore client. Hãy xác định owner và bằng chứng cần lấy, **không tự mở rộng quyền đọc/ghi** hoặc dump toàn bộ config hệ thống khác.

## 8. Tạo mẫu thử an toàn: nhiều connection, nhiều request, không gây thêm sự cố

### 8.1. Mẫu probe GET có kiểm soát bằng curl

~~~bash
# Dành cho lab hoặc endpoint health read-only được phê duyệt.
# Mỗi lần khởi chạy curl riêng thường tạo client TCP connection mới.
# Giới hạn 20 lượt và giãn cách 1 giây; không kèm credentials.
for i in $(seq 1 20); do
  printf 'trial=%02d ts=%s ' "$i" "$(date -u +%FT%TZ)"
  curl --http1.1 -sS --output /dev/null \
    --connect-timeout 2 --max-time 8 \
    --write-out 'http=%{http_code} remote=%{remote_ip} local=%{local_ip} local_port=%{local_port} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
    'https://api.example.com/health'
  printf 'curl_exit=%d\n' "$?"
  sleep 1
done
~~~

`--write-out` fields có thể khác theo curl version; kiểm `curl --version` và `curl --help all` tại máy, nhất là `local_port`. Các mốc `time_connect`, `time_appconnect`, `time_starttransfer` và `time_total` là **thời gian tích lũy từ lúc bắt đầu transfer**, không phải bốn duration độc lập; `time_appconnect` còn chịu ảnh hưởng proxy/CONNECT nếu có. Một lần `curl` kết thúc có thể thành công về TCP nhưng HTTP 503: phân biệt **exit code**, **HTTP status**, **time to connect**, **time to first byte** và **server/proxy logs**. Không mặc định `curl_exit=0` nghĩa HTTP 2xx; mặc định curl không fail exit code với mọi HTTP 4xx/5xx nếu không dùng `--fail`. Khi connect thất bại, một số timing/remote-IP fields có thể rỗng hoặc zero.

### 8.2. Vì sao 20 lần curl vẫn chưa đủ để kết luận?

- Mỗi curl process mới thường tạo fresh client connection, nhưng HTTP proxy hoặc sidecar vẫn có thể **reuse upstream connections**; thế nên không bảo đảm 20 upstream flows độc lập.
- ECMP hash có thể chọn nhánh theo **source IP** chứ không theo port; 20 source ports từ một pod vẫn cùng next-hop.
- Mỗi test cách nhau một giây: nếu có route churn trong 20 giây, kết quả có time dependence.
- Một request GET health có thể bỏ qua database, auth hoặc app route đang lỗi.
- Một backend trong pool có sticky affinity theo cookie/source IP; fresh curl vẫn dính cùng backend.
- 20 lần có thể bỏ sót nhánh xấu rất hiếm. Đừng nói “không còn lỗi” khi chưa đủ mẫu.

### 8.3. Hai trục thử nghiệm riêng

**Trục flow hash:** cố định hostname, destination IP/family, source host/zone, protocol và request semantics; tạo một số TCP connections mới có source ports khác nhau, ghi local port và translated source port nếu có NAT logs. **Trục backend selection:** cố định client path, route/method, session/affinity và nếu được phép dùng backend selection telemetry; ghi upstream address từng attempt.

Khi đổi hai trục cùng lúc (ví dụ chuyển source node và đổi HTTP/2 thành HTTP/1.1), khác biệt kết quả không cho biết yếu tố nào tác động. Một phép thử có giá trị phải **chỉ đổi một biến**, có nhóm control và đo đúng identity.

### 8.4. Thử theo IP đã ghim nhưng giữ hostname/TLS SNI

~~~bash
# So hai A records khi DNS có nhiều kết quả.
# Giữ URL hostname, Host và TLS SNI qua --resolve.
curl --resolve api.example.com:443:198.51.100.20 \
  --connect-timeout 2 --max-time 8 \
  -sS -o /dev/null -w '%{http_code} %{remote_ip} %{time_total}\n' \
  https://api.example.com/health

curl --resolve api.example.com:443:203.0.113.30 \
  --connect-timeout 2 --max-time 8 \
  -sS -o /dev/null -w '%{http_code} %{remote_ip} %{time_total}\n' \
  https://api.example.com/health
~~~

Điều này kiểm hai **destination IPs** mà vẫn dùng hostname cho TLS/HTTP, nhưng không giống Java DNS cache/client pool. Nếu request đi **HTTP proxy**, proxy có thể tự resolve origin và `--resolve` không thật sự ghim origin như dự tính; phải kiểm actual peer và logs. Cả hai ví dụ sử dụng dải IP tài liệu, không dành để chạy nguyên xi trên Internet.

### 8.5. Không vô tình thay đổi tầng đang đo

`curl -4` và `curl -6` thay IP family, `--http1.1` thay application protocol, `--resolve` thay DNS destination, `--interface` thay local interface/source, `-H 'Connection: close'` có thể đổi reuse behavior với HTTP/1.1, và `--local-port` (nếu dùng) thay source port/port range, có thể fail do port đang bận hoặc cấu hình OS. Mỗi option **là một phép can thiệp**, không phải “trong suốt”; ghi vào báo cáo. Không tắt certificate verification bằng `-k`, không giả mạo auth/session, không tạo request gây side effect chỉ để tăng mẫu.

## 9. Định lượng lỗi hiếm: thống kê đúng đơn vị phân nhánh

### 9.1. Mô hình xác suất đơn giản

Giả sử mỗi **flow mới, độc lập**, có xác suất `p` đi vào một nhánh xấu và khi vào đó chắc chắn thất bại. Xác suất sau `n` flows vẫn **chưa gặp lỗi** là:

\[
P(\text{không gặp nhánh xấu trong }n\text{ flow})=(1-p)^n.
\]

Nếu `p = 0,05` và tạo 20 **flows độc lập**, xác suất không thấy lỗi vẫn khoảng `0,95^20 ≈ 35,8%`. Vì vậy 20 lần thành công không loại trừ lỗi 5%. Để xác suất gặp ít nhất một lần lỗi đạt ≥95% với `p = 0,05`, cần tối thiểu:

\[
n \ge \frac{\ln(0,05)}{\ln(0,95)} \approx 58,4
\quad\Longrightarrow\quad n = 59.
\]

Đây là **tính toán mô hình**, không phải khuyến nghị gửi 59 kết nối vào production. Giới hạn thử nghiệm theo load budget/owner; ưu tiên phân tích logs/counters sản xuất sẵn có khi error rare.

### 9.2. Khi thấy 0 lỗi thì suy được gì?

Nếu có **0 failures trong n phép thử Bernoulli độc lập có xác suất lỗi không đổi**, xấp xỉ “rule of three” cho giới hạn trên một phía mức khoảng 95% là `p ≲ 3/n` khi n đủ lớn. Ví dụ 0/100 không chứng minh tỷ lệ lỗi 0%; nó chỉ tương thích với nhiều giá trị p nhỏ, upper bound xấp xỉ 3%. Với n nhỏ hoặc khi cần chính xác, dùng giới hạn nhị thức một phía phù hợp.

**Điều kiện độc lập rất quan trọng:** 100 HTTP requests trên một TCP/HTTP2 connection dính cùng ECMP next-hop không phải 100 phép thử độc lập về nhánh ECMP. Khi nhánh còn chịu ảnh hưởng sticky session, time-window bursts hoặc cùng NAT shard, effective sample size nhỏ hơn nhiều.

### 9.3. Phân biệt tỷ lệ lỗi theo request và theo flow

| Thiết kế đo | 100 samples là gì? | Suy luận hợp lệ |
| --- | --- | --- |
| 100 GET trên 1 HTTP/2 TCP connection | 100 RPC/HTTP streams, **1** connection | Đánh giá L7 per-request nếu backend assignment thay theo stream |
| 100 fresh TCP connections từ 1 pod | Có thể 100 distinct source ports, nhưng cùng source IP | Kiểm hashing theo ports khi ECMP/L4 dùng ports |
| 10 pods × 10 flows, 3 zones | Nhiều sources/paths, có clustering | Khoanh sự khác biệt theo node/zone/source |
| 100 flows qua cùng egress NAT device | Có thể nhiều NAT mappings nhưng chỉ một NAT shard | Không kiểm hết các NAT pool members |
| 100 requests sau 1 restart | Chỉ một trạng thái phần mềm/time window | Không kiểm intermittent failover theo thời gian |

Muốn thống kê, đếm `n_flows`, `n_connections`, `n_requests` và `n_upstream_attempts` riêng. Nếu có retries, một user request có thể tạo 2–3 upstream attempts; client-visible success rate không tương ứng thẳng với backend first-attempt failure rate.

### 9.4. Mô hình mixture theo nhánh

Nếu branch `j` nhận tỷ trọng `w_j` của **đơn vị đang đo**, có failure probability `p_j`, thì tỷ lệ lỗi kỳ vọng trong mô hình ổn định:

\[
p_{\mathrm{total}}=\sum_{j=1}^{k}w_jp_j,
\qquad \sum_j w_j=1.
\]

Ví dụ một NAT egress IP chỉ chiếm 10% connections và fail 100%, tổng failure rate có thể khoảng 10%; **cũng có thể** một backend chiếm 20% traffic và fail 50%. Cả hai cho 10% aggregate failure rate. Chỉ khi có label `egress_ip`, `backend_id` hoặc equivalent mapping thực mới phân biệt được.

### 9.5. Tránh selection bias khi chọn phép thử

Chỉ probe từ **một pod đang rảnh** có thể bỏ sót node/zone có lỗi; test đúng vào lúc ít tải có thể bỏ qua queue/port exhaustion; health GET có thể bỏ qua business route; chỉ kiểm IPv4 có thể che IPv6; chỉ nhìn final HTTP 200 có thể che retry thất bại. Phân tầng theo **đúng population** ảnh hưởng, ghi traffic weights, thời gian và thử với nhóm control. Không cố làm đẹp số lượng bằng cách lặp một test không độc lập.

## 10. Định vị một nhánh ECMP lỗi bằng chứng cứ đa điểm

### 10.1. Bắt đầu từ flow examples tốt và xấu

Lấy ít nhất một flow lỗi và một flow tốt **trong cùng thời gian**, càng giống nhau về source/destination/service/protocol càng tốt, ghi:

~~~text
Flow F-good:
  inside 10.20.0.15:53011 -> 198.51.100.20:443/TCP
  NAT translated tuple: known/unknown
  router/next-hop label: link-A (from telemetry, if available)
  SYN RTT / connect time: 22 ms
  result: 200

Flow F-bad:
  inside 10.20.0.15:53012 -> 198.51.100.20:443/TCP
  NAT translated tuple: known/unknown
  router/next-hop label: link-B (from telemetry, if available)
  SYN retransmission count: 3
  result: connect timeout
~~~

Nếu chỉ biết source ports khác và result khác, label `link-A/link-B` vẫn **UNKNOWN**, chưa được tự gán. Route/forwarding telemetry của thiết bị ECMP, per-interface counters hoặc flow-sampling có thể cho biết branch; cần xác minh path selection tại thiết bị thực.

### 10.2. Đọc local routes và next-hop cấu hình

~~~bash
# Dùng ở Linux host/router được cấp quyền.
ip route show
ip -6 route show
ip route get 198.51.100.20
ip -s link show

# Có thể thấy nhiều 'nexthop via ...' nếu local kernel có ECMP route.
# Không giả định remote router ECMP dùng cùng bảng route này.
~~~

Nếu Linux local route có nhiều next-hops, `ip route get` trả một quyết định local cho input cụ thể; kernel version và hash policy quyết định các trường xét. Không dùng kết quả này để tuyên bố trên toàn WAN có bao nhiêu next-hop. Với ECMP ở thiết bị router/hardware/cloud fabric, phải lấy route/FIB/ECMP-group và counters của **thiết bị đó** hoặc telemetry được nhà cung cấp hỗ trợ.

### 10.3. Traceroute TCP có ích nhưng không phải lời giải cuối

~~~bash
# Chỉ là ví dụ nếu chương trình có trên máy và được phép.
# TTL-limited probes có thể bị ACL/rate limit; hop không trả lời vẫn chuyển data.
traceroute -T -p 443 api.example.com

# Nếu mtr build hỗ trợ TCP probes và có quyền:
mtr --report --report-cycles 10 --tcp --port 443 api.example.com
~~~

Các option cụ thể khác nhau theo traceroute/mtr build; đọc help trước. Traditional traceroute có thể đổi tuple qua các probes, dẫn đến ECMP path divergence. Nếu cần **flow-consistent** path, dùng Paris-traceroute style/flow-aware telemetry khi có sẵn, với hash field đủ ổn định; vẫn không đảm bảo data plane giống ứng dụng. TTL-exceeded reply thiếu có thể chỉ do router không ưu tiên control-plane, **không chứng minh** data-plane drop.

### 10.4. Thu packet ở hai đầu ranh giới nghi vấn

~~~bash
# Ví dụ được phép trên Linux, chỉ header + một flow/time window.
# Thay interface, địa chỉ và đường lưu theo thực tế.
timeout 15s tcpdump -i eth0 -nn -s 128 -c 300 \
  -w /tmp/ecmp-flow.pcap \
  'host 198.51.100.20 and tcp port 443'
~~~

Một capture phía client chứng minh packet **được quan sát tại capture hook đó**, chưa chứng minh packet thực sự ra wire hoặc tới hop tiếp theo. So ở router egress/ingress kế cận, peer backend hoặc NAT (khi tuple đổi). Đồng bộ timestamps và ghi capture loss, NIC offload, filter, namespace. Không sao chép pcap chứa payload/metadata nhạy cảm lên ticket công khai.

### 10.5. Khoanh mất trên từng chiều

| Client-side capture | Server-side capture | Giả thuyết ưu tiên |
| --- | --- | --- |
| Client SYN gửi, không SYN-ACK | Server không thấy SYN (đúng tuple/mapping) | Forward path/ACL/NAT hoặc capture thiếu |
| Client SYN gửi, không SYN-ACK | Server thấy SYN và gửi SYN-ACK | Return path/NAT state/asymmetry hoặc capture thiếu |
| Client thấy SYN-ACK, hoàn tất TCP | Server thấy TCP established | Lỗi có thể ở TLS/HTTP/backend; không đổ ngay ECMP |
| Chỉ flows thuộc next-hop B loss | Per-next-hop counters B errors/drops đồng tăng | Có bằng chứng mạnh về branch B, cần xác minh interface/queue/ACL |
| Traceroute hop B không reply ICMP | Đích vẫn replies đều | Không chứng minh hop B làm mất user traffic |

Nếu ranh giới nghi ngờ là **một** next-hop, cần chứng minh mapping flow→next-hop và event trên link đó, không chỉ dựa số lượng hash buckets hoặc traceroute output. Với flowlet switching hoặc đường bất đối xứng, một flow có thể đổi path trong lifetime; phải ghi time window của mapping.

### 10.6. MTU/PMTUD làm lỗi trông như “chỉ một nhánh”

Một path B có MTU thấp hơn hoặc chặn ICMP Fragmentation Needed/ICMPv6 Packet Too Big có thể cho:

- TCP handshake và GET ngắn thành công.
- Request/body lớn hoặc TLS handshake certificate chain lớn bị treo.
- TCP retransmit liên tiếp cùng sequence/segment size.
- Lỗi chỉ trên IPv6/tunnel hoặc giữa các zones.

Đây là **giả thuyết**, cần kiểm packet sizes, DF/PTB messages, tunnel encapsulation và interface MTUs trên đúng path. Đừng giảm global MTU để “thử” trên toàn production; có thể che lỗi và ảnh hưởng throughput.

## 11. Định vị NAT/conntrack: trạng thái đúng thiết bị, đúng chiều

### 11.1. Phân biệt inside và outside state

~~~text
app client 10.20.0.15:53011 -> VIP 198.51.100.20:443
              |
          NAT-1 or NAT-2
              |
outside SNAT 203.0.113.5:42011 -> VIP 198.51.100.20:443
              |
           backend/LB
              |
reply to 203.0.113.5:42011
              |
correct NAT owner? state lookup? reverse translation?
              |
back to 10.20.0.15:53011
~~~

Nếu NAT-1 tạo mapping nhưng return packet đi NAT-2 không có state, packet có thể bị xem là invalid/drop. Một số HA NAT clusters đồng bộ state; một số không hoặc sync chậm, đặc biệt khi failover. Không kết luận từ topology diagram; cần per-device logs/conntrack stats và mapped 5-tuple trong window lỗi.

### 11.2. Lệnh Linux có điều kiện khi chính máy là NAT state owner

~~~bash
# Đọc-only, có thể không tồn tại trên kernel/container.
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# conntrack-tools cần cài sẵn, thường cần CAP_NET_ADMIN/root.
# -S xem counters theo CPU/namespace; interpretation phụ thuộc kernel.
conntrack -S

# Chỉ dành cho môi trường được quyền xem state; filter tuple hẹp.
# Xem help theo phiên bản trước khi chạy.
conntrack -L -p tcp \
  --orig-src 10.20.0.15 --orig-dst 198.51.100.20
~~~

`nf_conntrack_count/max` là state count/capacity tại kernel network namespace được quan sát; nó **không phải** số ports SNAT còn lại hay số connections riêng của API. `conntrack -S` gồm counters có thể cần đọc delta trước/sau test; tên và semantics thay theo kernel. `conntrack -L` có thể trả nhiều flows và thông tin nhạy cảm, vì vậy chỉ xem trong phạm vi hẹp có cấp quyền. Trong cloud NAT gateway chuyên dụng, các lệnh trên application host **không đọc được** NAT state của gateway; thay bằng provider flow logs, NAT allocation/error counters và egress IP mapping theo quyền.

### 11.3. Các dấu hiệu phân biệt NAT từ ECMP

| Quan sát | Nghi NAT nhiều hơn khi | Nhưng cần kiểm |
| --- | --- | --- |
| Lỗi chỉ khi public egress IP B | Peer firewall/allowlist chỉ reject B, hoặc NAT-B lỗi | Thực tế NAT device/egress mapping và route đi |
| NAT allocation failure tăng | Counter trùng thời gian lỗi và pool/port scoped | Có phải đúng dst/zone/tenant và đã match flow? |
| Conntrack insert_failed/drop tăng | Tại NAT node đích, đúng window và traffic class | Counter tổng có thể do workloads khác |
| Client SYN lặp, server thấy SYN-ACK đi ra | NAT reverse-state hoặc return path | ACL/route giữa server và client, capture completeness |
| Idle flow reset sau NAT timeout | NAT mapping hết hạn trước TCP pool keepalive | LB/firewall idle timeout, backend close và TCP resets |
| Lỗi chỉ trong failover | State sync/mapping mất hoặc route asymmetry | Change timeline, HA logs, per-device states |

**Quan trọng:** Cùng egress IP không đảm bảo cùng NAT device; cluster có thể dùng shared public IP, hoặc NAT/PAT nhiều thiết bị cùng pool tùy kiến trúc. Đồng thời một thiết bị NAT lỗi có thể ảnh hưởng nhiều public IPs. Chỉ public source IP là một chiều nhóm, **không** là bằng chứng định danh node NAT cuối cùng.

### 11.4. Đọc failure rate theo source egress thay vì theo request tổng

Một báo cáo thực tế nên có:

~~~text
Window UTC: 03:00–03:10
egress_ip       attempted_flows  connect_fail  fail_rate  note
203.0.113.5       420              3            0.7%    control
203.0.113.6       405            102           25.2%    suspect
203.0.113.7       391              1            0.3%    control
~~~

Bảng **giả định**, chưa tính confidence intervals. Chỉ dùng những flows mà NAT mapping thực sự được ghi; nếu chỉ có IP seen từ server log của các flows **thành công**, sẽ có **selection bias** (failed SYN chưa tới server nên không có server log). Cần client flow attempts + NAT allocation/translation telemetry để có **mẫu số chính xác**, không tính `fail_rate` từ tập flows mà server đã nhận.

### 11.5. Không “flush” conntrack hoặc đổi NAT pool khi đang chứng minh

Các lệnh như xóa toàn bộ conntrack entries, restart firewall/NAT, tắt stateful inspection, đổi route/egress IP hoặc tăng global capacity có thể **ngắt các connections đang chạy** và xóa bằng chứng lịch sử. Chỉ xem read-only state/log trước; thay đổi phải do owner phê duyệt, có blast-radius, rollback và before/after flow measurements.

## 12. Định vị một backend xấu: gắn từng upstream attempt với endpoint

### 12.1. Tập bằng chứng cần nhất

~~~text
request ID: r-1001
time: 2026-12-08T03:10:15.240Z
client path: node-3 -> LB VIP
LB route: /v1/orders
selected backend: backend-2:8443
attempt: 1
upstream connect: 12 ms
upstream TLS: 25 ms
upstream response: timeout at 1000 ms
LB final status: 504
backend app log: request r-1001 arrived, DB pool wait 940 ms
~~~

Nếu proxy logs chỉ ghi **final status** và không ghi selected backend/attempt, bạn chưa thể nhóm lỗi theo pool member chính xác. Cần log upstream identifiers, proxy metrics per backend và server logs. Dấu `backend-2` phải xuất phát từ logs/trace, không phỏng đoán từ DNS round-robin.

### 12.2. Quan sát per-backend bằng log và metrics

| Trường/metric | Phép so sánh | Cách tránh sai |
| --- | --- | --- |
| `backend_id`, zone, version | Error/timeout rate theo backend | Dùng mẫu số attempts thực của từng backend |
| Upstream connect time | Chỉ backend-2 connect chậm? | Phân biệt upstream network vs connection-pool wait |
| Upstream response/TTFB | Một backend trả headers chậm? | Có thể là app/DB, không phải link loss |
| HTTP status và upstream error | 500 từ backend hay 502/504 do proxy tạo? | Nhìn raw upstream status, retry attempts |
| Backend readiness/health | Healthy khi nào? Probe route là gì? | Không xem health 200 là mọi route OK |
| CPU/GC, open FDs, thread/pool queue | Chỉ backend-2 resource pressure? | Metrics timestamp/scrape và instance lifecycle |
| TLS handshake errors per backend | Cert/config mismatch? | SNI/trust/ALPN đúng upstream route |

**Phân tách lỗi của LB và backend**: 502/503/504 có thể do LB/gateway tạo khi không kết nối được backend, backend không healthy, timeout upstream, protocol mismatch; backend cũng có thể trả 5xx theo nghiệp vụ. Cùng status code không chứng minh cùng nguyên nhân.

### 12.3. Đọc logs một backend K8s (ví dụ)

~~~bash
# Read-only, thay namespace/pod/container bằng thực tế.
kubectl logs -n demo api-pod-2 -c app --timestamps \
  --since-time='2026-12-08T03:00:00Z' --tail=300

# Kiểm state/readiness/changes của pod.
kubectl describe pod -n demo api-pod-2
~~~

`--tail=300` chỉ lấy cuối log, có thể bỏ mất incident window trong service nhiều traffic. Khi cần đầy đủ, tìm đúng nguồn log tập trung đã được cấp quyền; không dump toàn bộ logs ra nơi thiếu bảo mật. `kubectl describe` cho trạng thái/control-plane events hiện có, không chứng minh packet nào đã đến pod.

### 12.4. So trực tiếp backend với qua LB, giữ Host/SNI

Nếu backend cho phép **trực tiếp HTTPS** và owner đã phê duyệt:

~~~bash
# Thử VIP công khai theo URL nguyên vẹn.
curl --connect-timeout 2 --max-time 8 \
  -sS -o /dev/null -w 'vip http=%{http_code} total=%{time_total}\n' \
  https://api.example.com/health

# Thử cùng Host/SNI nhưng connect trực tiếp IP/port backend.
# --connect-to đổi điểm TCP connect, không đổi URL hostname.
curl --connect-to api.example.com:443:203.0.113.30:8443 \
  --connect-timeout 2 --max-time 8 \
  -sS -o /dev/null -w 'direct http=%{http_code} total=%{time_total}\n' \
  https://api.example.com/health
~~~

Đối chứng chỉ có giá trị khi backend thật hỗ trợ cùng TLS hostname/SNI/trust, HTTP route, auth và proxy policy. Nếu TLS chỉ terminate ở LB rồi upstream là HTTP plaintext hoặc mTLS với cert client riêng, gọi trực tiếp bằng curl sẽ **không tương đương**; phải ghi khác biệt thay vì dùng `-k`/bypass mTLS. Một số ingress/backend chỉ cho phép traffic từ LB; không phá network policy để thử.

### 12.5. Tách connection-level stickiness và request-level routing

- L4 LB: một client TCP connection có thể gắn một backend cho suốt lifetime.
- L7 LB: request sau có thể đi backend khác trên cùng downstream connection.
- Sticky cookie/source affinity: nhiều requests từ cùng client có thể luôn vào một backend.
- Hash theo user/session/tenant: có thể chỉ một nhóm users lỗi, dù HTTP health GET từ admin luôn thành công.
- HTTP/2/gRPC: nhiều streams trên một connection; gRPC LB policy còn có subchannels/backoffs.
- Weighted canary: một version mới chỉ nhận 5% requests và fail hoàn toàn; tỷ lệ tổng khoảng 5% nhưng backend pool không phải “20 nodes”.

Với L7 request routing, ghi selected upstream **mỗi attempt**; với L4 flow routing, ghi selected member **mỗi connection**. Nếu client tự retries, ghi cả attempt thất bại và lần cuối thành công.

### 12.6. Khi không nên thử trực tiếp backend

Không thử direct backend nếu endpoint chỉ cho internal traffic, backend có side effects, cần auth/mTLS production, có risk bypass WAF/authorization hoặc quy trình không cấp quyền. Thay bằng LB upstream logs, backend access logs, trace IDs, request timings và controlled health check của owner. “Backend direct 200” không tự chứng minh LB route đúng; “backend direct timeout” cũng có thể chỉ do đường direct không được hỗ trợ.

## 13. Ghép logs, metrics, traces và packet capture để biết “chính nhánh nào”

### 13.1. Bốn loại dữ liệu không thay thế nhau

| Dữ liệu | Cho phép biết | Giới hạn khi điều tra nhánh |
| --- | --- | --- |
| **Application/proxy logs** | Request ID, selected backend, upstream status/time, retries | Thiếu flows fail trước HTTP; không tự cho router ECMP hop |
| **Metrics** | Per-zone/backend errors, NAT allocation failures, link drops, p95 latency | Thường aggregate theo time window, không nhận diện packet/request cụ thể |
| **Distributed traces** | Client→proxy→backend spans, queue/wait, dependency timing | Sampling và instrumentation thiếu; không tự map TCP flow |
| **Packet capture** | TCP SYN/ACK/RST, retransmissions, DNS/ICMP, 5-tuple ở điểm thu | HTTPS mã hóa, NAT/proxy remap, offload/capture loss |

Một kết luận vững là **hai hoặc nhiều nguồn độc lập**, cùng incident window và khớp identity, cùng chỉ vào ranh giới lỗi. Nếu chỉ có metric TCP retransmission node-level tăng cùng HTTP 504 mà không map flow/zone, mới là **tương quan**, chưa đủ chỉ ra ECMP B.

### 13.2. Structured log tối thiểu để phân nhóm

~~~json
{
  "ts": "2026-12-08T03:10:15.240Z",
  "service": "checkout",
  "instance": "checkout-pod-7",
  "zone": "zone-b",
  "request_id": "diag-req-0017",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "attempt": 1,
  "route": "GET /health",
  "selected_remote_ip": "198.51.100.20",
  "proxy_route": "direct",
  "connection_reused": false,
  "phase": "tcp_connect",
  "elapsed_ms": 3000,
  "result": "connect_timeout"
}
~~~

Đây là log **giả định**. Để có NAT/ECMP mapping cần logs từ đúng thiết bị (không thể lấy bằng cách thêm một field `nat_ip` ở client mà không có nguồn). Khi production dùng HTTP/2 hoặc gRPC, cần thêm client connection ID/stream/attempt; nếu gắn mỗi error vào request ID nhưng không biết actual socket, chưa thể xác định ECMP path.

### 13.3. PromQL để nhìn theo backend và vùng

Đây là **metric names giả định**, chỉ dùng để minh họa cú pháp. Hãy kiểm exporter thực, labels và scope:

~~~promql
# Upstream attempts per second theo backend.
sum by (backend, zone) (
  rate(lb_upstream_requests_total{service="checkout"}[5m])
)
~~~

~~~promql
# Tỷ lệ upstream attempts lỗi theo backend, giữ mẫu số đúng nhóm.
sum by (backend) (
  rate(lb_upstream_requests_total{
    service="checkout",result="error"
  }[5m])
)
/
sum by (backend) (
  rate(lb_upstream_requests_total{service="checkout"}[5m])
)
~~~

Nếu backend không có requests trong window, mẫu số bằng 0; phải phân biệt **no traffic**, **missing time series** và **0% errors**. Với LB retries, `lb_upstream_requests_total` có thể đếm attempts; không trộn với client HTTP request count. Nếu metric chỉ có final client status, nó có thể che failed attempts.

~~~promql
# NAT allocation failures (giả định) theo NAT device/pool.
sum by (nat_device, pool) (
  rate(nat_allocation_failures_total[5m])
)

# Per-interface discards (tên exporter có thể khác).
sum by (instance, device) (
  rate(node_network_transmit_drop_total[5m])
)
~~~

NAT device metrics có thể là provider cloud, firewall vendor hoặc dataplane eBPF, không nhất thiết expose metric `nat_allocation_failures_total`. Counter NAT failures tăng là dấu hiệu đáng điều tra, không chứng minh mọi failed application flows thuộc thiết bị đó nếu chưa ghép IP/port/time. NIC discard counters có thể bao gồm traffic không liên quan.

### 13.4. Không dùng metrics labels có cardinality cực lớn

Phân nhóm metrics theo `service`, `route` template, `backend`, `zone`, `nat_pool`, `egress_group`, `interface` hoặc HTTP status class khi số giá trị được kiểm soát. Không thêm `request_id`, `trace_id`, raw 5-tuple, ephemeral source port, cookie, user ID hoặc full URL làm labels. Khi cần per-flow data, ghi vào access logs, flow logs hoặc incident analytics table có retention/ACL phù hợp.

### 13.5. Tập capture đối chứng trên hai nhánh

~~~text
Capture C1: client egress hook / inside tuple
Capture C2: NAT outside or suspect router next-hop
Capture C3: LB upstream or backend ingress

Match:
  incident window UTC + offsets
  DNS-selected destination IP/family
  inside tuple -> NAT translated tuple -> LB upstream tuple
  TCP seq/ACK where one TCP connection remains intact
  request ID where proxy terminates/re-originates TCP
~~~

Không so TCP sequence numbers giữa downstream và upstream của **full proxy**; hai connections khác nhau có sequence spaces độc lập. Với NAT không terminate TCP, sequence thường giữ quan hệ (ngoại trừ đặc biệt protocol helpers/seq adjustment), nhưng tuple đổi. TLS encrypted bytes không cung cấp request ID để ghép HTTP/2 streams nếu thiếu proxy/client instrumentation.

### 13.6. PCAP analysis với Wireshark/TShark

~~~bash
# Offline, chỉ đọc file đã capture theo quyền.
# TCP SYN, RST, retransmission và timestamp epoch.
tshark -r /tmp/ecmp-flow.pcap -T fields \
  -e frame.time_epoch -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport -e tcp.flags.syn \
  -e tcp.flags.reset -e tcp.seq -e tcp.ack

# Wireshark display filter, khác BPF của tcpdump:
tshark -r /tmp/ecmp-flow.pcap \
  -Y 'tcp.analysis.retransmission || tcp.flags.reset == 1'
~~~

`frame.time_epoch` phụ thuộc timestamp source/precision của capture; `tcp.stream` là ID nội bộ một analysis/file, không mang sang hai máy. Với IPv6 dùng `ipv6.src`/`ipv6.dst`; với UDP/QUIC không dùng TCP retransmission heuristics. Nếu capture có offload, packets với checksum “incorrect”/large segments có thể là artifacts của điểm thu. Ghi `packets dropped by kernel` của capture để phân biệt packet **không thu được** với packet **bị mạng drop**.

### 13.7. Timeline đa nguồn theo một flow

~~~text
03:10:15.240Z  App request r17 starts
03:10:15.245Z  DNS answer: 198.51.100.20
03:10:15.251Z  Client SYN flow F17 (src port 52117)
03:10:16.264Z  Client retransmits SYN F17
03:10:17.270Z  Client retransmits SYN F17
03:10:18.250Z  App connect timeout F17

03:10:15–18   NAT-B allocation/drop counter ↑ [aggregate]
03:10:15.xxx  NAT log: no state / allocation reject (if correlated)
03:10:15–18   Backend r17 access log absent
~~~

Giả định clock đã được hiệu chỉnh với uncertainty đủ nhỏ. **Thiếu backend access log** phù hợp với failure-before-HTTP nhưng không chứng minh packet drop, bởi request có thể bị proxy/TLS chặn hoặc log không ghi. Nếu có NAT log chính xác 5-tuple/timestamp của F17, bằng chứng NAT mạnh hơn; counter NAT-B aggregate tăng chỉ là correlation cần kiểm source.

### 13.8. Dấu vết từ retry

~~~text
client request r-42
  upstream attempt 1 -> backend-2 -> connect timeout
  upstream attempt 2 -> backend-3 -> HTTP 200
  client final status -> HTTP 200
~~~

Nếu chỉ thấy client HTTP 200, incident vẫn có degraded latency và pressure từ attempts đầu; metrics final HTTP success che tình trạng pool. Khi ghép, giữ attempt number/backend ID/error cause để tránh đánh giá sai nhánh. Retry có thể làm request duplicate nếu không idempotent, vì vậy không tự bật retries toàn diện.

## 14. Những yếu tố gây nhầm lẫn: DNS, proxy, TLS, HTTP/2, gRPC, QUIC

### 14.1. Một DNS address lỗi có thể giống ECMP một nhánh lỗi

~~~text
api.example.com -> 198.51.100.20  (healthy)
                -> 203.0.113.30   (unhealthy)
~~~

Nếu resolver/client luân phiên chọn A records, request có thể lúc timeout lúc 200. Đây là **destination selection**, không nhất thiết ECMP. Trước khi thử source ports và ECMP hash, hãy chốt DNS answer và actual remote IP/port ở client; đối với Java/Netty/gRPC cần nhớ resolver cache và connection reuse có thể không giống `dig`/`curl` trong shell.

### 14.2. HTTP proxy làm nguồn TCP và DNS khác

Client gọi `https://api.example.com` qua HTTP CONNECT proxy sẽ mở TCP tới **proxy**. IP origin có thể do proxy resolve, và flow ECMP client-side đi tới proxy chứ không phải origin. Khi cùng một application request có nhiều TCP legs, hãy nhóm ở từng leg. `curl --resolve` không tự đảm bảo ghim origin nếu proxy vẫn resolve; kiểm output và proxy upstream logs.

### 14.3. TLS SNI và certificate ở từng backend

Một LB/backend có certificate chain cũ, SNI virtual host sai, TLS version/cipher bị lệch, mTLS requirement khác hoặc ALPN HTTP/2 không thống nhất. Khi TCP connect hoàn tất nhưng JSSE/curl báo TLS handshake error, kiểm hostname/SNI, truststore và TLS termination point. Không dùng `curl -k` hoặc tắt hostname verification để “chứng minh đường tốt”.

### 14.4. HTTP/2 multiplexing và gRPC channel

Một gRPC channel có thể giữ HTTP/2 TCP connection và nhiều streams. ECMP branch selection thường gắn connection; một downstream request có thể qua L7 proxy tạo upstream connection khác. gRPC `UNAVAILABLE` hoặc `DEADLINE_EXCEEDED` không tự chỉ ECMP: có thể DNS, transport, TLS, queue, load balancer, backend app hoặc deadline. Ghi channel target/resolver, selected address, subchannel, backend route và retry/attempt.

### 14.5. HTTP/3/QUIC chạy UDP

QUIC handshake, connection IDs, migration và UDP state timeouts khác TCP. Một NAT idle timeout với UDP hoặc một ECMP hash cho outer UDP flow có thể tạo lỗi chỉ trên HTTP/3; khi fallback HTTP/2 TCP lại tốt, cần so protocol/family/path. Wireshark có thể không nhận ra QUIC nếu thiếu Initial hoặc unsupported version; UDP 443 không tự chứng minh QUIC. Không tìm `tcp.analysis.retransmission` để đo QUIC loss.

### 14.6. Sticky session và canary rollout

Một cookie/session, header, tenant hash, user shard hoặc feature flag có thể đưa một nhóm request vào backend phiên bản mới. Error rate ổn định khoảng 5% có thể xuất hiện ngay sau canary rollout. Nếu thử bằng curl **không có sticky identity**, curl có thể luôn được đưa nhánh tốt. Để kiểm, dùng audit logs đã che danh tính, route/weight, selected upstream và control group; không sao chép cookie/token production vào script.

### 14.7. Client pooling và tính độc lập của mẫu

Một client dùng connection pool có thể tái sử dụng TCP socket đã established trước khi NAT state/LB membership đổi. Một kết nối stale có thể reset sau idle, trong khi fresh curl luôn thành công. Ngược lại, L4 LB affinity có thể giữ kết nối cũ vào backend tốt dù pool member mới đã lỗi. Muốn kiểm phải đo **new vs reused connection** trong cùng library/client hoặc quan sát socket lifecycle, không chỉ chạy fresh curl ngoài app.

## 15. Cây quyết định chẩn đoán nhánh lỗi

~~~text
                    Intermittent failure
                            |
                            v
               Gắn request/time/client/phase
                            |
               +------------+-------------+
               |                          |
               v                          v
        DNS resolution?           DNS OK / selected IP?
           unstable                      |
               |                         v
               v                New flow or reused socket?
       Group by A/AAAA,                  |
       DNS cache/zone                    v
                               Error before TCP established?
                                       |
                         +-------------+------------+
                         |                          |
                         v                          v
                        YES                         NO
                         |                          |
                         v                          v
                 Map 5-tuple before          TLS / HTTP / gRPC?
                 and after NAT                     |
                         |                          v
                +--------+---------+        Map LB upstream
                |                  |        backend/attempt
                v                  v                |
          Correlates with     Correlates with        v
          ECMP next-hop?      NAT IP/state?    Per-backend errors?
                |                  |                |
                v                  v                v
           Two-side path      NAT mapping/     Backend/health,
           captures + link    conntrack/logs   route/pool/timing
           counters           + peer capture   + direct safe probe
                \                  |                /
                 +-----------------+---------------+
                                   |
                                   v
                   Compare control + falsify alternative
                                   |
                                   v
                         Evidence-based conclusion
~~~

**Điểm rẽ quan trọng:** Nếu TCP connect đã established và server trả HTTP 504, không tự gọi là ECMP SYN loss. Nếu SYN timeout từ một pod, không tự gọi là backend lỗi khi backend chưa thấy request. Nếu có một public egress IP lỗi, không tự kết luận NAT node hỏng khi peer firewall allowlist vẫn có thể reject IP đó.

### 15.1. Quy trình thực hành 10 bước

1. **Định danh:** error class/status, time window UTC, user impact, client location, request ID, selected DNS IP/family.
2. **Lập topology:** ECMP devices/next-hops, NAT positions/pools, LB listeners/upstreams, TLS termination, Kubernetes/eBPF/service mesh.
3. **Khóa đơn vị mẫu:** request, TCP/UDP flow, NAT translation hay upstream attempt; ghi connection reused/new.
4. **Lấy đối chứng:** flows tốt và xấu cùng source/target/time và control ở node/zone khác; không chỉ thử một curl.
5. **Phân tích pha:** DNS, TCP SYN/RST/connect, TLS, HTTP/gRPC, backend queue và retries.
6. **Ghép identity:** source/destination 5-tuple qua NAT, LB upstream attempt ID/backend, timestamps đã chỉnh clock.
7. **Dùng metrics đúng scope:** per-next-hop/interface/NAT pool/backend, sample counts, errors và rate window.
8. **Bổ sung captures khi cần:** đúng 2 điểm ở ranh giới nghi ngờ, filter hẹp, ghi capture loss/offload.
9. **Đặt hai giả thuyết:** cơ chế, dự đoán, dấu vết có thể bác bỏ và lựa chọn phép đo an toàn ít tác động nhất.
10. **Kết luận/kiểm chứng:** xác nhận chỉ một branch khi mapping và bằng chứng trùng khớp; mọi remediation phải có owner, blast-radius, rollback và before/after.

### 15.2. Hướng tìm dữ liệu theo triệu chứng

| Nếu… | Xem đầu tiên | Đừng làm đầu tiên |
| --- | --- | --- |
| Một số SYN timeout, cùng IP đích | Per-flow tuple, egress source, NAT/route, capture hai đầu | Tăng global timeout |
| Một zone/pod bị, zone khác tốt | Node/subnet route, egress NAT, labels, policy | Restart tất cả pods |
| Lỗi chỉ sau 15 phút idle | Connection reuse, NAT/LB idle timeout, FIN/RST | Đổi DNS TTL |
| 502/504 gắn backend-2 | Upstream attempt, backend health/latency, pool | Hạ MTU toàn cluster |
| Lỗi chỉ HTTP/3 | UDP/QUIC path, NAT UDP state, fallback logs | Chỉ chạy TCP ping |
| Error rate tăng sau canary | Backend version/weight/route, response status | Reset conntrack toàn NAT |
| TCP good, TLS fail | SNI/cert/CA/mTLS/ALPN per termination | Tắt TLS verification |
| Một public egress IP lỗi | Peer allowlist, NAT mapping/counters, reverse path | Đổi egress IP toàn hệ thống ngay |

## 16. Thiết kế A/B kiểm chứng và chứng cứ “chỉ một nhánh”

### 16.1. Ma trận có nhóm control

Ví dụ cần xác định nhánh ECMP hay backend. Chọn các cặp trials đã được cấp quyền trong cùng cửa sổ, có cơ chế gắn upstream backend:

| Nhóm | Source/zone | 5-tuple/ECMP branch | NAT egress | Backend | Kết quả |
| --- | --- | --- | --- | --- | --- |
| C1 | node-A/zone-1 | link-A (đã map) | IP-1 | B1 | OK |
| C2 | node-A/zone-1 | link-B (đã map) | IP-1 | n/a (chưa chọn) | TCP timeout |
| C3 | node-A/zone-1 | link-B (đã map) | IP-1 | n/a (chưa chọn) | TCP timeout |
| C4 | node-B/zone-2 | link-A (đã map) | IP-2 | B2 | OK |

Nếu link-B có chứng cứ drop trước backend selection thì ECMP branch B được củng cố; nhưng bảng cần **mapping thực**, không tự gán link dựa trên source port. Với C2 và C3 lỗi trước TCP, backend chưa được chọn nên cột đó ghi **n/a**, không gán backend tưởng tượng. Bảng trên chỉ là ví dụ thiết kế; để so backend B1/B2 thực sự cần phép thử **sau** khi LB đã lựa chọn upstream và ghi rõ upstream attempt.

### 16.2. A/B riêng cho NAT

~~~text
A: same destination/backend, egress NAT-IP1, same protocol/time
B: same destination/backend, egress NAT-IP2, same protocol/time

Check:
  translated source IP/port and NAT device (not inferred)
  NAT allocation/drop/state counters per branch
  peer ACL/allowlist for public source IP
  SYN/SYN-ACK across NAT boundaries
  return route / asymmetric path
~~~

Muốn “ép” traffic qua egress IP khác có thể cần thay route/NAT policy, **không** thực hiện trong production chỉ để thử. Thay bằng passive flow logs và các clients vốn được route qua các egress khác nhau, hoặc lab có điều kiện kiểm soát.

### 16.3. A/B riêng cho backend

~~~text
A: same route/method/headers/TLS semantics -> backend-1
B: same route/method/headers/TLS semantics -> backend-2

Check:
  selected upstream recorded in LB logs
  backend receives request with same correlation ID
  per-backend error status/connect/response time
  health probe coverage vs business route
  canary version and sticky/session selection
~~~

Không dùng direct backend probe nếu nó bypass WAF, mTLS hoặc auth cần thiết. Nếu chỉ có logs thụ động, so matched requests và kiểm confounders (source, route, payload size, time, retries). Cách kiểm mạnh nhất thường là **đối chứng tốt/xấu khác duy nhất backend** trong lab/staging, rồi xác nhận từ proxy/endpoint logs.

### 16.4. Tiêu chí xác nhận một nhánh

Để nói “nhánh B không ổn định” nên có:

1. Định danh B rõ: ECMP next-hop/device, NAT node/pool/IP hoặc backend instance/zone/version.
2. Mapping các flows/attempts lỗi vào B từ telemetry **đúng tầng**, không suy theo tỷ lệ.
3. Nhóm control A tương đương nhưng không lỗi hoặc lỗi thấp hơn với sample sizes hợp lý.
4. Evidence tại B: link drops/CRC/ACL, NAT allocation/state failures, hoặc backend error/latency/logs.
5. Time alignment: các dấu vết cùng incident window; loại trừ change/clock skew và sampling bias.
6. Một phép thử có khả năng bác bỏ giả thuyết và kết quả đã được ghi.

Nếu thiếu 1–2 điều kiện, dùng “suspected”, “consistent with” và ghi rõ “not established”. **Không có lỗi trong 10 lần thử** không chứng minh nhánh khỏe, đặc biệt khi lỗi hiếm hoặc sticky.

## 17. Mười hai tình huống có lời giải: chỉ một nhánh lỗi

Các số liệu sau đều **giả định**. Mỗi tình huống mô tả evidence, giả thuyết cạnh tranh, phép thử phân biệt và kết luận trong phạm vi bằng chứng; không có hành động sửa sản xuất chưa được phê duyệt.

### Tình huống A — Một ECMP next-hop có lỗi CRC/receive discard

**Bối cảnh:** Client làm 200 fresh connections tới một VIP; nhóm lỗi TCP connect timeout khoảng 22%. Cùng hostname/IP/port, nhiều source ports khác nhau. Thời điểm không có rollout hoặc NAT pool change.

**Quan sát:** Router có ECMP group 4 next-hops, flow telemetry map những 5-tuples lỗi vào link B; per-interface `rx_errors`/CRC hoặc discards của link B tăng đúng incident window, link A/C/D không có tăng tương ứng. Client capture thấy SYN retransmission; capture sau link B không thấy một số SYN đã có trước link.

**Phân tích:** Bằng chứng trực tiếp mạnh hơn tỷ lệ 22%: mapping flow→next-hop và link counters/capture trên chính nhánh B. Tỷ lệ không phải bằng chứng độc lập cho “1 trong 4”.

**Giả thuyết khác:** Capture filter thiếu packet trên link B, interface counters do traffic khác, NAT/policy ngay sau hop B. Kiểm capture quality và đối chứng multi-flow.

**Kết luận:** Có bằng chứng nhánh ECMP/link B làm mất một phần flows; xác định root cause cụ thể (cáp, optics, port, queue, ACL hoặc driver) cần thêm interface/switch peer telemetry. Không chủ động disable link sản xuất khi chưa qua change process.

### Tình huống B — ECMP nhánh B có PMTU black hole

**Bối cảnh:** TCP handshake nhanh cho mọi flow, GET /health ngắn 200; gửi response lớn qua HTTPS thì khoảng 1/3 flows treo. Một nhánh đi qua tunnel với effective MTU thấp hơn.

**Quan sát:** PCAP của flows lỗi có TCP data segments tương đối lớn được retransmit, còn SYN/SYN-ACK thành công; capture ở nhánh B chỉ ra fragment/PTB issue hoặc ICMP Packet Too Big không tới nguồn. Router/path A không gặp.

**Giả thuyết:** PMTUD black hole hoặc tunnel encapsulation overhead ở B, **không** phải backend chậm đồng loạt.

**Thử phân biệt:** Giữ cùng backend/request, đo packet sizes, DF/PTB/ICMPv6 và two-point captures theo branch; đối chiếu MTU tunnel/path B bằng telemetry của owner. Không dựa trên `ping` mặc định 32/56-byte payload.

**Kết luận:** Path B có vấn đề với packet size/PMTUD trong phạm vi đo; không giảm MTU toàn cluster trước khi xác minh ảnh hưởng.

### Tình huống C — ECMP return path bất đối xứng qua stateful firewall

**Bối cảnh:** Kết nối đến server đôi lúc timeout, nhưng server capture cho thấy SYN đến và SYN-ACK rời. Các connections thành công có reverse traffic quay đúng firewall state owner, connections lỗi quay firewall khác.

**Quan sát:** Flow mapping: request từ source port P được route A→server, SYN-ACK về stateful firewall B; B log `no matching state` hoặc invalid conntrack cho translated tuple. Cùng thời điểm, routing/convergence update xảy ra.

**Giả thuyết:** ECMP/asymmetric routing qua stateful path làm mất return packets; không chỉ một chiều forward có loss.

**Thử phân biệt:** Ghép client/server/NAT devices captures và state table per device; phân biệt route asymmetry với stale NAT mapping, đảm bảo tuple/timestamps đúng.

**Kết luận:** Có bằng chứng flow return path không đi qua state owner; thiết kế state-sync/routing cần owner đánh giá. Không flush conntrack hoặc tắt stateful firewall để “thử”.

### Tình huống D — SNAT port allocation cạn ở một pool

**Bối cảnh:** Nhiều application pods đi qua ba public egress IPs; chỉ traffic dịch vụ X tới một external API có connect timeout tăng mạnh khi batch job chạy.

**Quan sát:** NAT pool B có allocation failure counter tăng cùng incident window; translated source IP B nhận phần lớn failed flow attempts trong NAT flow logs, trong khi IP A/C có utilization thấp. Client socket attempts có SYN nhưng không có translation thành công cho một số flows; peer log không có connection tương ứng.

**Giả thuyết:** Capacity/policy của SNAT allocation pool B; có thể phụ thuộc per-destination port blocks/connection cardinality.

**Thử phân biệt:** So NAT allocation errors theo pool/destination và client attempts; kiểm active mapping counts, hold times và flow ages; không lấy `nf_conntrack_count` của application host thay cho NAT gateway state.

**Kết luận:** Có thể xác nhận NAT-B allocation là ranh giới lỗi nếu per-flow logs/metric cùng chứng minh, nhưng cần owner phân tích quota, port behavior và design changes. Không mở thêm connections để tái hiện khi pool gần cạn.

### Tình huống E — NAT HA failover làm mất state trên một nhánh

**Bối cảnh:** Sau failover 03:20 UTC, các TCP keep-alive connections lâu sống reset; kết nối mới thành công. HTTP requests đầu tiên sau idle có tỷ lệ reset cao.

**Quan sát:** HA event log đổi active NAT owner; state-sync lag; captures có response packets trở về device mới nhưng không có mapping cho pre-failover flows; `ss` trên clients thấy sockets cũ trước khi lỗi.

**Giả thuyết:** Mất/không đồng bộ NAT state trong failover, không phải DNS hay backend.

**Thử phân biệt:** Ghép NAT session IDs trước/sau failover và packet tuple, so live connections cũ vs fresh sockets, kiểm LB idle timeout/cert changes như giả thuyết khác.

**Kết luận:** Chỉ nhóm connections được tạo trước failover bị ảnh hưởng, hỗ trợ lỗi state persistence. Giải pháp có thể là HA state sync/connection lifetime policy, cần change review.

### Tình huống F — Một public egress IP bị upstream allowlist chặn

**Bối cảnh:** Hai NAT egress IPs phục vụ cùng client subnet. Một IP mới không có trong allowlist của external provider; khoảng 15% outbound connects timeout.

**Quan sát:** Peer firewall logs ghi drop với source `203.0.113.6`, còn `203.0.113.5` được allow; NAT mappings xác minh các flows lỗi sử dụng source B. NAT counters allocation bình thường.

**Giả thuyết:** Peer ACL chỉ chặn egress IP B; không có bằng chứng NAT device B hỏng hoặc ECMP link lỗi.

**Thử phân biệt:** Owner phía peer xác nhận policy version/allowlist, kiểm match tuple/port/direction và thời điểm. Không chỉ dùng website phản hồi public IP.

**Kết luận:** Đây là lỗi policy/allowlist phụ thuộc **nhánh egress IP**, không nhất thiết lỗi NAT state. Thay policy cần owner và least privilege; không bypass NAT để kiểm.

### Tình huống G — Một backend trả 500 trên business route nhưng health 200

**Bối cảnh:** Pool có ba backend, health GET luôn 200. Khoảng 30% POST /checkout trả 500; chỉ backend-2 có DB connection pool leak sau một deploy.

**Quan sát:** LB upstream attempt logs ghi selected backend-2 trên những requests lỗi; backend-2 app logs cho request IDs trùng, DB acquire timeout. Backend-1/3 cùng route, cùng time window xử lý tốt; backend-2 `/healthz` không kiểm DB.

**Giả thuyết:** Backend-2 application/dependency error, không phải ECMP/NAT.

**Thử phân biệt:** So application pool metrics/DB wait và per-backend request attempts; health-check coverage khác business path. Không cần capture toàn mạng nếu server logs chứng minh HTTP request đã tới backend-2.

**Kết luận:** Có bằng chứng lỗi app/dependency trên backend-2; remediation phải do app owner quyết định (drain/rollback/fix), không reset network global.

### Tình huống H — Canary backend 5% lỗi TLS upstream

**Bối cảnh:** Gateway mới chuyển 5% request sang backend version B. Client thấy 502 gián đoạn; các lần curl direct đến VIP phần lớn 200.

**Quan sát:** Gateway logs selected upstream B và TLS handshake failure, certificate/SNI chain khác A; metrics 502 tăng đúng rollout, app B không có access logs vì fail-before-HTTP.

**Giả thuyết:** TLS mismatch giữa proxy và backend B, không phải TCP routing.

**Thử phân biệt:** Kiểm upstream TLS termination, certificate, SAN, truststore/mTLS/ALPN và proxy error logs cho cùng attempt; đối chứng backend A cùng route và time.

**Kết luận:** Canary B/TLS upstream là branch lỗi; không dùng `curl -k` để che trust issue. Cân nhắc rollback canary theo quy trình thay đổi.

### Tình huống I — Sticky session dồn một tenant vào backend lỗi

**Bối cảnh:** Nhiều người dùng thành công, một nhóm tenant/session liên tục 503, nhưng tỷ lệ lỗi tổng nhỏ.

**Quan sát:** LB logs cho thấy consistent hash/sticky affinity nhóm đó tới backend-4; backend-4 cạn queue/thread pool, route khác vẫn healthy. Test curl không có session/tenant context luôn vào backend-1.

**Giả thuyết:** Sticky selection + backend-4 overloaded, không phải lỗi “chỉ một subnet”.

**Thử phân biệt:** So backend assignment đã pseudonymize theo affinity key hash, client network locations khác nhau, backend metrics và attempts. Không in raw session cookies.

**Kết luận:** Có thể mô tả branch theo affinity/backend, chưa được quy cho ECMP hash mặc dù user population giống một nhóm cố định.

### Tình huống J — HTTP/2 downstream connection tốt, upstream connection pool lỗi

**Bối cảnh:** Một gRPC client duy trì HTTP/2 connection tới gateway, chỉ một số RPC nhận `UNAVAILABLE`. Client-side TCP capture không có SYN lỗi.

**Quan sát:** Gateway L7 chọn backend-5 cho những RPC lỗi; upstream TCP connections tới backend-5 bị reset/GOAWAY/idle-close theo logs. Các RPC tới backend-3 thành công trên **cùng downstream connection**.

**Giả thuyết:** Upstream backend/channel lifecycle issue, không phải ECMP branch trên client→gateway.

**Thử phân biệt:** Ghép gRPC attempt/subchannel, upstream connection ID, GOAWAY/RST_STREAM/transport errors, server logs, backend draining events. Không chỉ chạy `ping` từ client.

**Kết luận:** Chứng cứ định vị upstream leg, minh họa tại sao một TCP connection tốt từ client vẫn có intermittent gRPC errors.

### Tình huống K — Một địa chỉ AAAA lỗi, giống ECMP nhánh xấu

**Bối cảnh:** Chỉ client IPv6-enabled lỗi intermittently; IPv4-only clients luôn thành công. Hostname có A và AAAA, IPv6 backend route bị sai.

**Quan sát:** Client telemetry ghi IPv6 remote IP khi lỗi; `curl -4` health thành công, `curl -6` cùng endpoint gặp connect timeout; packet trace IPv6 không nhận SYN-ACK. No NAT/ECMP branch mapping evidence.

**Giả thuyết:** IPv6 destination/route/return path problem, không thể gắn lỗi cho ECMP chỉ từ ~50% failures.

**Thử phân biệt:** So resolved addresses, selected IP/family, routes/ACL và two-sided IPv6 capture, giữ hostname/TLS semantics. Kiểm Happy Eyeballs/fallback và Java custom resolver.

**Kết luận:** Phân nhóm theo **IP family/destination** trước khi điều tra một ECMP hop; tránh bật global IPv4-only khi chưa có phê duyệt.

### Tình huống L — HTTP/3 UDP intermittent, fallback TCP che vấn đề

**Bối cảnh:** Trên một ISP/zone, browser HTTP/3 handshake thỉnh thoảng thất bại rồi fallback HTTP/2; người dùng chỉ thấy latency tăng.

**Quan sát:** Edge logs theo `protocol=HTTP/3` cho thấy QUIC handshake failures trên một egress/return path; UDP 443 packet captures/loss telemetry bất thường. HTTP/2/TCP retries thành công nên final HTTP status 200.

**Giả thuyết:** UDP/QUIC ECMP/NAT-state issue ở một nhánh, không phải HTTP backend 500.

**Thử phân biệt:** So HTTP/3 vs HTTP/2 protocol selection cùng endpoint/time/source, outer UDP tuples/QUIC connection IDs, NAT UDP idle state, return path; kiểm client/edge logs. Không suy UDP 443 luôn là QUIC hoặc cố đọc TCP retransmission trên UDP.

**Kết luận:** Có thể xác định vùng UDP/QUIC trong incident nếu telemetry đủ; cần mapping path/egress để phân biệt ECMP với NAT state.

### 17.1. Mẫu kết luận từ tình huống

| Mức bằng chứng | Diễn đạt nên dùng |
| --- | --- |
| Chỉ tỷ lệ | “10% connection attempts lỗi; chưa xác định branch.” |
| Có phân nhóm | “Error tập trung trên translated egress IP B; NAT device hoặc peer policy chưa xác định.” |
| Có mapping | “Các 5-tuples lỗi đều được router telemetry map vào ECMP next-hop B.” |
| Có bằng chứng tại ranh giới | “Capture trên link B và interface drops cùng timestamp xác nhận một phần packet không đến hop sau.” |
| Root cause xác minh | “Owner xác nhận rule/counter/port error đúng tuple, cùng before/after kiểm chứng; thay đổi được phê duyệt khôi phục flow.” |

Một root cause có thể là **ACL của peer**, **backend software** hoặc **NAT state sync**, mặc dù kiểu triệu chứng đều là “một nhánh không ổn định”. Tên nhánh cần gắn với cơ chế chứ không thay thế phân tích nguyên nhân.

## 18. Ba mươi lỗi suy luận và thao tác cần tránh

1. **Một lần curl 200 nghĩa hệ thống khỏe.** Lỗi hiếm/nhánh xấu có thể không được chọn.
2. **20 lần curl 200 loại trừ 5% errors.** Xác suất bỏ sót vẫn lớn nếu sampling độc lập; còn có stickiness.
3. **100 requests trên một HTTP/2 connection bằng 100 ECMP paths.** Đa số thiết kế ECMP gắn per-flow, không per-stream.
4. **25% errors = một trong bốn ECMP links.** LB weights, retry, NAT pool, DNS hay canary có thể tạo cùng tỷ lệ.
5. **Nghĩ thay source port luôn đổi ECMP next-hop.** Hash policy có thể L3-only hoặc dùng outer tuple khác.
6. **Nghĩ một TCP flow không bao giờ đổi path.** Failover/flowlet/per-packet modes, route churn có thể thay đổi.
7. **Dùng traceroute truyền thống để vẽ đúng data flow qua mọi ECMP hop.** Probe tuples/TTL/control-plane khác nhau.
8. **Router không trả TTL exceeded nghĩa nó drop production traffic.** ICMP rate limit/ACL/control plane là lý do phổ biến.
9. **Chỉ xem forward path, bỏ return path.** SYN tới server nhưng SYN-ACK có thể lạc route/state.
10. **Không ghi IP family.** Một AAAA lỗi trông giống path-based intermittency.
11. **Nhìn DNS hiện tại rồi suy JVM cũ dùng đúng IP.** Cache và pooled socket có thể giữ đích cũ.
12. **Coi local port ở client chính là translated NAT port.** SNAT có thể rewrite; cần NAT mapping.
13. **Coi một public egress IP đồng nghĩa một NAT node.** HA/shared IP/pool architecture có thể phức tạp.
14. **Coi conntrack_count cao đồng nghĩa hết SNAT ports.** State capacity khác port allocation và peer tuple.
15. **Đọc conntrack của app pod rồi tưởng là cloud NAT gateway.** Phải đọc đúng state owner.
16. **Coi 0 server logs là packet drop.** Có thể fail trước HTTP hoặc logging/sampling thiếu.
17. **Đọc error rate từ server logs chỉ gồm flows đã đến server.** Sẽ bỏ qua failed-at-NAT attempts, làm sai mẫu số.
18. **Coi HTTP 503/504 luôn do backend gửi.** Proxy/LB có thể tự tạo status.
19. **Coi health check 200 chứng minh business route hoạt động.** Health route có thể bỏ qua dependencies.
20. **Suy backend ID từ source port khi L7 gateway phân phối theo request.** Cần upstream attempt logs.
21. **Bỏ qua retries.** Final 200 có thể che first-attempt timeout trên backend lỗi.
22. **Không phân biệt client connection với LB upstream connection.** Full-proxy tạo tuple/sequence khác.
23. **Coi HTTP/2/gRPC streams là các TCP connections độc lập.** Connection multiplex.
24. **Tìm TCP retransmission để giải thích UDP/QUIC loss.** QUIC có recovery riêng.
25. **Coi `tcp.analysis.retransmission` chắc chắn on-wire loss.** Capture gaps/reorder/offload có thể ảnh hưởng heuristic.
26. **Coi `tcpdump packets dropped by kernel` là switch đang drop.** Đó là capture-pipeline loss counter.
27. **So timestamps nhiều hosts không đồng bộ rồi suy one-way latency.** Cần offset/uncertainty.
28. **Thay route/MTU/firewall/NAT pool, flush conntrack hoặc restart toàn hệ thống trước khi thu bằng chứng.** Có thể mất state và tạo sự cố mới.
29. **Tăng retries/timeout mặc định không xem idempotency.** Có thể tạo duplicate transactions, tăng áp lực lên nhánh lỗi.
30. **Không ghi giới hạn/UNKNOWN trong báo cáo.** Một sơ đồ tô đỏ một branch chưa được đo có thể dẫn đến quyết định nguy hiểm.

### 18.1. Những thay đổi chỉ thực hiện qua owner và change control

| Thay đổi | Rủi ro | Bằng chứng/điều kiện tối thiểu trước khi đề xuất |
| --- | --- | --- |
| Drain/remove ECMP next-hop | Traffic dồn sang link khác, rehash connections | Per-link mapping, drop/counter/packet evidence; capacity/rollback |
| Sửa route/ECMP hash policy | Thay flow distribution/return path, mất stickiness | Topology/peer constraints, route simulation/test, rollout plan |
| Thay NAT pool/public egress IP | Break allowlists/sessions, invalidates mappings | NAT allocation or peer policy evidence, destination impact |
| Flush conntrack/restart NAT | Cắt sessions, mất forensic state | Chỉ trong outage recovery được phê duyệt với owner |
| Drain backend/canary rollback | Giảm capacity, chuyển tải và dữ liệu session | Per-backend error evidence, remaining capacity, drain semantics |
| Giảm MTU | Giảm throughput hoặc che PMTUD issue | Actual path MTU/ICMP evidence, test plan và rollback |
| Tăng retry/timeouts | Tăng load và side effects, che vấn đề | Per-phase timing, idempotency, retry budget/backoff |
| Tắt TLS/WAF/firewall | Giảm bảo mật, đổi bản chất phép thử | **Không dùng như chẩn đoán mặc định**; chỉ theo chính sách bảo mật riêng |

### 18.2. Nguyên tắc giảm tác động quan sát

Phép đo trong production ưu tiên **passive telemetry** (access logs, backend metrics, NAT flow logs, router counters) hơn active probe. Nếu phải active, dùng endpoint GET health an toàn, giới hạn số connections/thời gian, lập nhóm control và tránh giờ cao điểm khi không cần. PCAP cần filter hẹp, snaplen tối thiểu, retention và redaction. Không “săn” một nhánh xấu bằng cách tạo flood hoặc hàng nghìn concurrent connections.

## 19. Tám bài thực hành tổng hợp và hướng dẫn đánh giá

Các bài có thể thực hiện bằng dataset/trace **mô phỏng**, không bắt buộc có quyền router/NAT production. Nếu thực hành live trong lab, đảm bảo có owner của endpoint, giới hạn rate và không thao tác thay route/rules ngoài bài lab được thiết kế.

### Lab 1 — Phân biệt flow-level và request-level intermittency

**Đầu vào:**

~~~text
Run A: 100 HTTP/2 requests over 1 TCP connection, 98 OK, 2 HTTP 500.
Run B: 40 fresh TCP connections, 30 OK, 10 connect timeouts.
Run C: 100 L7 upstream attempts across 4 backends; all errors from B2.
~~~

**Yêu cầu:**

1. Xác định số **TCP flows độc lập tối đa về mặt quan sát** ở mỗi run; nêu vì sao A không đo phân phối ECMP bằng 100 mẫu.
2. Giải thích B có thể bị ECMP, NAT hay L4 LB; không kết luận một nhánh chỉ từ tỷ lệ 10/40.
3. Với C, kiểm selected upstream IDs, weights, control group và retry attempts trước khi nói backend B2 lỗi.
4. Nêu một phép đo độc lập có thể bác bỏ giả thuyết ECMP.

**Đáp án định hướng:** A chỉ có một downstream TCP connection, HTTP 500 có thể là L7; B có nhiều client flows nhưng chưa chứng minh mỗi flow đi một ECMP next-hop; C có backend correlation mạnh nếu logs đúng per-attempt.

### Lab 2 — Tính xác suất bỏ sót và kiểm giả định độc lập

**Đầu vào:** xác suất chọn nhánh xấu `p=0,05` theo giả định; n=20, n=59 independent fresh flows.

**Yêu cầu:**

1. Tính `(1-0,05)^20≈0,358` và `(1-0,05)^59≈0,0485`; diễn giải “không thấy lỗi” ở hai cỡ mẫu.
2. Nếu 59 requests cùng một HTTP/2 connection, giải thích vì sao công thức không áp trực tiếp.
3. Với 0/100 independent Bernoulli failures, dùng rule-of-three upper bound xấp xỉ 3%; ghi giả định.
4. Giải thích vì sao không nên chạy 59 flows vào NAT gateway đang gần hết capacity chỉ vì công thức.

**Tiêu chí đạt:** Học viên phân biệt xác suất thống kê và chính sách thử production; không xem 0 lỗi là proof of zero risk.

### Lab 3 — So flow hashes trước và sau NAT

**Đầu vào:**

~~~text
inside:
  10.20.0.15:51001 -> 198.51.100.20:443
  10.20.0.15:51002 -> 198.51.100.20:443

NAT outside:
  203.0.113.5:42001 -> 198.51.100.20:443
  203.0.113.6:42002 -> 198.51.100.20:443

ECMP router:
  after-NAT hash; known mapping:
    flow-1 -> next-hop-A
    flow-2 -> next-hop-B
~~~

**Yêu cầu:** Dựng bảng inside→outside→next-hop, giải thích vì sao source port trong app không đủ để suy next-hop sau NAT; chỉ ra nếu có tunnel thì outer tuple lại có thể khác. Cho biết muốn xác nhận B drop cần counters/capture nào.

**Đáp án:** NAT mapping và per-router flow steering là bridge, không thể chỉ lấy ip route get từ client rồi tự gán next-hop.

### Lab 4 — Phân biệt SNAT port exhaustion và peer allowlist

**Đầu vào:** Flows qua public IP B có 25% failure; NAT allocation errors theo pool B tăng nhẹ, peer ACL drops từ IP B cũng tăng. Các flows lỗi có log NAT mapping thành công và một số không có mapping.

**Yêu cầu:**

1. Chia flows thành **allocation failed trước translation** và **translated successfully nhưng bị peer block**.
2. Tạo hai giả thuyết cạnh tranh: port allocation capacity vs peer allowlist.
3. Chọn nguồn client attempts, NAT translation/error logs, peer ACL logs và đúng window.
4. Nêu lý do không thể dùng backend access logs làm mẫu số duy nhất.

**Đáp án:** Hai cơ chế có thể cùng tồn tại. Không gộp toàn bộ failure của IP B thành lỗi port exhaustion.

### Lab 5 — ECMP next-hop hoặc path-MTU issue

**Đầu vào:** GET nhỏ luôn thành công, response 1 MiB timeout ở khoảng 20% fresh flows; flow telemetry chỉ ra next-hop B; traces cho thấy TCP handshake nhanh.

**Yêu cầu:** Phân biệt MTU/PMTUD black hole với backend large-response performance và proxy buffering. Thiết kế capture hai phía B, kiểm ICMP PTB/DF/tunnel MTU, packet sizes và server-send timings; xác định test nào có thể bác bỏ giả thuyết MTU.

**Tiêu chí đạt:** Không kết luận “link B mất SYN” khi SYN đã thành công; không giảm global MTU không kiểm soát.

### Lab 6 — Backend health probe đánh lừa

**Đầu vào:** `/healthz` của B1/B2/B3 đều 200; `/v1/orders` lỗi 500 chỉ ở B2; LB logs có backend per-attempt và app B2 có DB pool wait.

**Yêu cầu:** Viết bảng attempt ID→backend→status→timings→DB metrics; giải thích health route không đại diện business route. Phân biệt lỗi app/backend với LB 502/504 generated. Đề xuất cách cải thiện readiness/monitoring mà không gây database load quá mức.

**Đáp án:** Backend B2 không hoạt động ổn định cho business path, chứ không nhất thiết network mất packet.

### Lab 7 — Retry che first-attempt failure

**Đầu vào:**

~~~text
r100: attempt1 -> B2 timeout; attempt2 -> B3 200; final 200.
r101: attempt1 -> B1 200; final 200.
r102: attempt1 -> B2 timeout; attempt2 -> B2 timeout; final 504.
~~~

**Yêu cầu:** Đếm 3 logical requests, 5 upstream attempts, 3 failed attempts và một client-visible failure (giả định như dữ liệu). Tính failure rates theo **logical request** và theo **upstream attempt**; giải thích vì sao khác nhau và rủi ro retry với POST không idempotent.

**Đáp án:** Logical request failure = 1/3 ≈33,3%; upstream attempt failure = 3/5 =60%. Cần nhớ các con số là dataset nhỏ, không phải ước lượng production đáng tin.

### Lab 8 — Báo cáo sự cố có phép thử bác bỏ

**Đề bài:** Lúc 03:15 UTC, 12% HTTP requests lỗi. Dashboard tăng retransmissions trên node; NAT pool B allocation errors tăng; backend-4 có spike 504. Chưa có request→flow→NAT→backend mapping.

**Yêu cầu:**

1. Lập ít nhất **ba giả thuyết**: ECMP path loss, NAT B allocation, backend-4 slow/failed.
2. Ghi loại dữ liệu cần thêm cho từng: router per-flow/next-hop, NAT mapping/alloc counter, LB attempt logs/backend timings.
3. Chỉ định 2–3 controlled comparisons đủ phân biệt và nguồn clock/uncertainty.
4. Viết kết luận trung thực khi chỉ có aggregate metrics.
5. Chỉ đề xuất thay đổi sau khi xác định owner và rollback.

**Tiêu chí đạt:** Không suy branch chỉ từ 12%, không gọi TCP retransmits aggregate là bằng chứng ECMP, không coi NAT counters tăng đồng nghĩa mọi failed requests ở NAT B.

## 20. Hai mươi lăm câu hỏi tự kiểm tra và đáp án

**Câu 1.** Vì sao một lần `curl` thành công không bác bỏ lỗi gián đoạn của một nhánh ECMP?

**Đáp án:** Curl có thể chọn một 5-tuple được hash vào nhánh khỏe. Những fresh flows khác, source IP/port khác hoặc vào thời điểm khác có thể đi nhánh xấu; một sample không đủ.

**Câu 2.** Tỷ lệ lỗi đúng 25% có chứng minh một trong bốn ECMP links không?

**Đáp án:** Không. Weighted load balancing, canary, NAT egress distribution, backend instability hoặc DNS address selection có thể tạo cùng tỷ lệ; cần mapping flow→branch.

**Câu 3.** Vì sao thay TCP source port đôi khi đổi đường?

**Đáp án:** ECMP hash hoặc L4 LB/NAT selector có thể dùng L4 ports trong 5-tuple. Tuy nhiên nhiều thiết bị dùng L3-only/outer tuple hoặc hash policy khác, nên không đảm bảo source port đổi nghĩa path đổi.

**Câu 4.** Một flow có nhất thiết đi cùng next-hop suốt đời không?

**Đáp án:** Không tuyệt đối. Nhiều ECMP implementations sticky per-flow, nhưng route churn, resilient hashing, flowlets hoặc per-packet behavior có thể đổi path; cần xem device.

**Câu 5.** Vì sao traditional traceroute có thể trình bày một path không ứng với flow production?

**Đáp án:** Các TTL probes có thể đổi source/destination ports hoặc hash fields, mỗi probe đi next-hop khác; ICMP control plane có thể không phản hồi dù forwarding tốt.

**Câu 6.** `* * *` tại hop 4 nhưng hop 5 và đích trả lời đầy đủ có chứng minh hop 4 làm rơi packet user không?

**Đáp án:** Không. TTL-exceeded reply có thể bị rate limit/filter; kiểm end-to-end data traffic và counters/capture phù hợp.

**Câu 7.** Khi SNAT xảy ra trước ECMP router, hash có thể dựa trên source port nào?

**Đáp án:** Có thể dựa translated source port sau NAT (hoặc fields khác), không nhất thiết source port của app; cần NAT mapping và router hash configuration.

**Câu 8.** `nf_conntrack_count` đạt cao có đồng nghĩa NAT hết source ports không?

**Đáp án:** Không. Conntrack state occupancy khác NAT port allocation; có thể dùng external NAT device. Cần per-pool allocation failures/translated tuple.

**Câu 9.** Vì sao chỉ biết public egress IP B không đủ kết luận NAT node B hỏng?

**Đáp án:** Nhiều thiết bị có thể dùng shared IP/pool; đồng thời peer ACL có thể chặn riêng IP B. Cần NAT device/state/peer logs.

**Câu 10.** SYN đến server, server gửi SYN-ACK nhưng client không thấy; tập trung kiểm gì?

**Đáp án:** Return path, NAT reverse-state, asymmetric routing, firewall/ACL và capture quality; phải map translated tuple trên hai phía.

**Câu 11.** Vì sao backend health probe 200 chưa đủ bác bỏ lỗi một backend?

**Đáp án:** Probe có thể chỉ kiểm process đơn giản, không kiểm route nghiệp vụ, DB, auth, TLS upstream hoặc dependency; per-backend request logs/metrics cần thiết.

**Câu 12.** HTTP 504 từ gateway có chắc backend đã trả HTTP 504 không?

**Đáp án:** Không. Gateway có thể tự sinh 504 khi upstream connect/response timeout; kiểm upstream status/error và attempt logs.

**Câu 13.** Request final 200 có loại trừ backend lỗi không?

**Đáp án:** Không. LB/client có thể retry từ backend lỗi sang backend khỏe; cần logs từng attempt, retry counts và latency.

**Câu 14.** Một HTTP/2 connection mang 100 requests có thể kiểm 100 ECMP next-hops không?

**Đáp án:** Không. Nhiều streams chia một TCP 5-tuple, thường cùng ECMP flow branch. Muốn kiểm flow selection cần fresh independent flows với tuple differences phù hợp.

**Câu 15.** Vì sao HTTP/2 downstream tốt nhưng gRPC `UNAVAILABLE` vẫn có thể do một backend?

**Đáp án:** L7 proxy có upstream connection/route riêng, gRPC channel/subchannel có retry/GOAWAY/draining; lỗi upstream không phá downstream TCP established.

**Câu 16.** Thấy `getent` trả IP khác request Java, nên kết luận gì?

**Đáp án:** Chưa đủ để kết luận DNS server sai; JVM/custom resolver cache, proxy resolution, connection reuse và thời điểm có thể khác. Ghi actual remote IP của request thật.

**Câu 17.** Nếu p=5% và 20 independent flows đều OK, xác suất chưa gặp branch xấu là bao nhiêu?

**Đáp án:** `0,95^20≈35,8%`. 20 successes không loại trừ nhánh xấu có xác suất chọn 5%.

**Câu 18.** 0 failures trong 100 trials independent có chứng minh tỷ lệ lỗi bằng 0 không?

**Đáp án:** Không. Với giả định Bernoulli ổn định và độc lập, rule-of-three upper bound khoảng `3%` ở mức 95% một phía; trials tương quan làm xấp xỉ không hợp lệ.

**Câu 19.** Vì sao sample size phải tính theo flow khi điều tra ECMP nhưng theo attempt khi điều tra L7 backend?

**Đáp án:** ECMP thường hash theo flow, còn L7 chọn upstream theo request/attempt. Một connection có nhiều requests; retry tạo nhiều attempts, làm đơn vị thống kê khác nhau.

**Câu 20.** `curl --resolve` giữ điều gì khi thử một destination IP?

**Đáp án:** Thường giữ URL hostname để HTTP Host và TLS SNI/hostname verification hoạt động, chỉ override resolution của curl; với proxy, actual origin resolution có thể không được ghim như mong muốn.

**Câu 21.** `curl -k` có phải phép thử thích hợp để loại trừ TLS trust issue không?

**Đáp án:** Không. Nó bỏ qua certificate validation, làm thay đổi tiêu chí an toàn và có thể che đúng lỗi. Phải kiểm chain/SNI/truststore trên path tương đương.

**Câu 22.** Một packet bị đánh dấu `tcp.analysis.retransmission` có chứng minh network đang drop không?

**Đáp án:** Không tự đủ. Wireshark dùng heuristic trên capture; ACK loss, reorder, capture gaps/offload có thể gây khác biệt. Cần peer captures và counters theo flow.

**Câu 23.** Nếu chỉ một egress IP có error rate cao, hai giả thuyết mạnh là gì?

**Đáp án:** NAT allocation/state/pool issue và peer-side ACL/allowlist chỉ chặn IP đó; còn route/return path cũng cần xét. Kiểm NAT translation/error metrics và peer logs.

**Câu 24.** Cần gì để xác nhận next-hop B thực sự lỗi?

**Đáp án:** Flow→next-hop mapping từ thiết bị, comparison với next-hop A cùng thời gian/traffic, per-link drop/CRC/ACL counters hoặc two-point captures, và kiểm confounders/capture quality.

**Câu 25.** Khi hai giả thuyết ECMP B loss và backend B2 slow đều phù hợp dashboard, nên làm gì?

**Đáp án:** Không chọn một root cause từ dashboard tổng. Ghép request→flow→NAT→LB upstream attempt; kiểm per-next-hop captures/counters và per-backend logs/queue/response timings. Thực hiện phép đo đủ bác bỏ một giả thuyết, có owner và không thay cấu hình khi chưa có bằng chứng.

## 21. Mẫu báo cáo sự cố nhánh ECMP/NAT/backend

~~~text
INCIDENT:
  ID / Owner / Severity / affected services & users:
  Symptom and exact error/status/cause chain:
  Start/end UTC, event vs ingest time, source clock offsets:
  Scope: clients, zones, nodes, IP families, app routes:
  Change timeline: deploy, route, NAT, firewall, LB, DNS, certificates:

SERVICE & REQUEST:
  Client process/pod/node/namespace/zone:
  URL scheme/hostname/port/method/route template:
  DNS A/AAAA and actual selected destination IP:
  Client library/HTTP version/TLS SNI/proxy policy:
  Connection new/reused; HTTP2/gRPC stream or QUIC ID if available:
  Request/trace ID; retry attempts; client-visible final status:

FLOW & NETWORK:
  Original TCP/UDP 5-tuple, direction, timestamps:
  ECMP device/group and hash inputs (known/unknown):
  Verified next-hop/path from device telemetry:
  NAT device/pool/translated source IP:port / DNAT mapping:
  LB downstream connection ID:
  LB upstream tuple and selected backend per attempt:
  Peer source/target IP family; return path:

EVIDENCE & DATA QUALITY:
  Logs with request/attempt/connection IDs:
  Metrics exact query, labels, window, sample counts, resets:
  Per-next-hop interface errors/discards, route changes:
  NAT allocation/state/port utilization and peer ACL logs:
  Backend health, upstream connect/response timings, version:
  Pcap interface/namespace, filter, snaplen, capture loss/offload:
  Two-point capture packet IDs/seq/ACK/RST and clock uncertainty:
  Trace sampling and missing-span limitations:

CONTROLLED SAMPLES:
  Unit: HTTP request / TCP flow / NAT mapping / upstream attempt
  Control population & suspected population:
  Sample sizes, errors, traffic weights:
  Independence/stickiness assumptions:
  Observed fail rates and uncertainty:
  Source/destination/route/time conditions held constant:
  Any test configuration that changed path/protocol:

HYPOTHESES & VALIDATION:
  H1 ECMP next-hop: supporting / contradicting evidence:
  H2 NAT state/egress: supporting / contradicting evidence:
  H3 backend/LB: supporting / contradicting evidence:
  Other causes: DNS/address choice, TLS, QUIC, queue:
  Falsifying test selected (with owner and limits):
  Confirmed facts vs likely vs not established:

NEXT ACTION:
  Measurement or approved remediation:
  Scope/blast radius, risk and rollback:
  Before/after comparison by same units and time windows:
  Capacity/concurrency/retry/idempotency review:
  Artifact ACL, redaction, retention and closure criteria:
~~~

### 21.1. Ví dụ báo cáo không phán đoán quá mức

**Dữ kiện:** trong 03:10–03:20 UTC có 79/850 TCP connect attempts thất bại từ một tập pods. Trong 34 failed flows đã thu được NAT translation logs, có 28 flows sử dụng public IP B. NAT device log ghi allocation failures đồng thời nhưng thiếu per-flow ID cho 6 flows còn lại. Peer ACL logs cũng có một số denies từ IP B. Không có flow→ECMP next-hop mapping; backend access logs vắng mặt cho phần lớn requests failed-before-TCP.

**Nhận định hợp lệ:**

> Lỗi tập trung ở flows được quan sát qua public egress IP B, nhưng các mẫu chưa có đầy đủ NAT mapping. Hai giả thuyết còn lại là SNAT allocation/state issue và peer ACL không cho phép IP B. Chưa có đủ chứng cứ chỉ ECMP next-hop hoặc backend. Cần đối chiếu đúng 5-tuples/timestamp với NAT allocation events và peer ACL denies, đồng thời xác định mẫu số attempts bao gồm flows fail trước translation.

**Nhận định không hợp lệ:**

> Có 9% lỗi nên chắc chắn một trong mười NAT/ECMP paths hỏng, hãy restart NAT và remove backend-2.

### 21.2. Mẫu quyết định sau khi có bằng chứng

| Chẩn đoán xác nhận | Quyết định đề xuất qua owner | Xác minh sau thay đổi |
| --- | --- | --- |
| ECMP link B drops/CRC | Kiểm vật lý/optics/queue/ACL, cân nhắc drain link theo change plan | Per-link counters, flow→next-hop, connect error rate và load trên links còn lại |
| Return path vào sai state owner | Đánh giá routing symmetry/state sync/HA | Two-sided captures/state lookups và success rate flow qua failover |
| SNAT allocation failures pool B | Capacity/port distribution/timers design review | Per-pool alloc failures, active states và connect attempts |
| Peer allowlist chặn egress IP B | Đồng bộ allowlist theo least privilege | Peer denies về 0 cho tuple hợp lệ, requests không đổi auth/path |
| Backend B2 app/DB wait | App owner sửa pool leak/rollback/drain an toàn | Per-attempt status/TTFB/DB wait, traffic redistribution, error rate |
| TLS upstream mismatch backend B | Chỉnh CA/SNI/cert/mTLS theo chính sách | Handshake success và cert validation trên đúng upstream path |
| HTTP/3 UDP branch issue | Điều tra UDP NAT/ECMP/QUIC endpoint | QUIC handshake/fallback metrics, cùng source/time/protocol scope |

Mọi phép xác minh before/after phải dùng **cùng population, request semantics, thời gian quan sát phù hợp, error budgets và sample unit**. Nếu sau thay đổi số lỗi giảm nhưng traffic đã chuyển zone và giờ thấp tải, kết luận “change X đã sửa” còn cần kiểm confounders.

### 21.3. Checklist cuối

- [ ] Chỉ thực hiện **một** bài được giao, đúng `menuLevel2` và phạm vi chapter.
- [ ] Xác định service/module, triệu chứng và time window.
- [ ] Có phân loại errors theo DNS/TCP/TLS/HTTP/gRPC và phase.
- [ ] Biết request logic, connection, flow, NAT mapping và backend attempt là các đơn vị khác nhau.
- [ ] Có đối chứng tốt/xấu trong cùng thời gian và cùng điều kiện liên quan.
- [ ] Không suy ECMP next-hop từ source port khi chưa biết hash/outer tuple.
- [ ] Có mapping trước/sau NAT hoặc đánh dấu UNKNOWN.
- [ ] Phân biệt NAT device error với peer allowlist/policy.
- [ ] Backend assignment lấy từ upstream logs per attempt, không từ tỷ lệ lỗi.
- [ ] Health probe coverage được so với business route thực.
- [ ] Statistics có sample unit, n, independence caveats và time windows.
- [ ] Capture có point/interface/filter/caplen, loss/offload, clock sync.
- [ ] Metrics không dùng raw trace/request IDs làm labels.
- [ ] Có ít nhất hai competing hypotheses và test có thể bác bỏ.
- [ ] Không tắt firewall/TLS, flush conntrack, đổi route hoặc flood traffic để “kiểm”.
- [ ] Có owner, change process, rollback và tài liệu che dữ liệu nhạy cảm.

## 22. Tóm tắt và quy tắc ghi nhớ

**Nhận diện một nhánh ECMP, NAT hoặc backend hoạt động không ổn định bắt đầu bằng việc tìm ra *đơn vị phân nhánh thực sự*.**

ECMP thường chọn đường theo flow hash, và hash có thể dựa trên tuple **sau NAT** hoặc encapsulation. NAT cần state và translated tuple; các lỗi chỉ theo một egress IP có thể do thiếu ports, state failover, route bất đối xứng hoặc **ACL phía peer**. Load balancer/backend có thể chọn theo connection, request, cookie, weight hoặc retry; một backend “healthy” vẫn có thể hỏng ở nghiệp vụ thực.

Để kết luận đúng, hãy:

1. Chốt thời gian UTC, source/target thực, request ID, phase và error class.
2. Ghi connection/5-tuple, NAT translation, selected next-hop và backend/upstream attempt **từ nguồn thực**, không đoán từ tỷ lệ.
3. So **nhiều flows hoặc attempts độc lập đúng đơn vị**, với nhóm control và giới hạn tải.
4. Ghép application/proxy logs, per-branch counters, traces và captures ở **hai phía ranh giới** nghi ngờ.
5. Đặt giả thuyết ECMP vs NAT vs backend (cộng DNS/TLS/proxy/QUIC khi cần), tìm bằng chứng có thể bác bỏ từng giả thuyết.
6. Chỉ đưa thay đổi vào hệ thống sau khi có bằng chứng, owner, blast-radius/rollback và phép đo xác minh.

**Thông điệp cuối:** “Đôi lúc lỗi” không có nghĩa là “không đo được”. Khi biết phải đo **đúng flow, đúng NAT translation, đúng backend attempt và đúng thời điểm**, ta có thể chứng minh một nhánh bất ổn mà không cần thay cấu hình theo phỏng đoán.
