# Xác minh cả IPv4, IPv6, kết nối mới và kết nối tồn tại khi phù hợp

Một nhóm vừa sửa firewall để dịch vụ HTTPS hoạt động trở lại. Lệnh `curl https://api.lab.test/health` trả `200 OK`, ticket được đánh dấu “resolved”. Năm phút sau, người dùng sử dụng mạng hỗ trợ IPv6 vẫn gặp timeout; một nhóm khác duy trì WebSocket lâu lại bị ngắt giữa phiên. Kiểm thử duy nhất bằng một URL không chứng minh bản sửa hoạt động với **mọi họ địa chỉ, mọi đường đi và mọi vòng đời kết nối**.

Trong bài thuộc chương **Khắc phục và xác minh** của module **NETWORK_TROUBLESHOOTING**, chúng ta học cách xác minh remediation bằng bằng chứng: so sánh **trước/sau**, kiểm riêng **IPv4 và IPv6** khi dịch vụ được thiết kế hỗ trợ, kiểm **kết nối TCP/QUIC mới và kết nối đang tồn tại** khi có ý nghĩa, rồi đi sâu tới DNS, routing, TCP, TLS, HTTP, gRPC, database, firewall/NAT, load balancer và ứng dụng. Không xem “một lần ping/curl thành công” là bằng chứng hết lỗi, cũng không thay cấu hình mạng theo phỏng đoán.

> **Quy ước và an toàn:** Các địa chỉ `198.51.100.20`, `203.0.113.45`, `2001:db8:100::20`, `10.20.1.10` và tên `api.lab.test`/`db.lab.test` đều là ví dụ, không phải đích thật để chạy probe. Các dải public thuộc không gian dành cho tài liệu (RFC 5737/RFC 3849); hãy thay bằng endpoint được cấp quyền khi thực hành. Đoạn lệnh quan sát chỉ thực hiện trên máy, container, VPC/VNet, VPN và dịch vụ thuộc phạm vi cho phép. Bật capture, tạo traffic, sửa rule, rút kết nối hay gây failover production cần approval/change owner, giới hạn tải, kiểm soát dữ liệu và rollback. **Không tắt TLS verification, mở firewall quá rộng hoặc flush conntrack để “thử”**.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Lập ma trận **IPv4/IPv6 × fresh connection/existing connection**, ghi rõ các ô **áp dụng, không áp dụng hoặc chưa kiểm chứng** theo kiến trúc.
2. Phân biệt **DNS A/AAAA, chọn IP của client, route IPv4/IPv6, chính sách firewall, NAT và TLS/HTTP application**; một bên thành công không mặc nhiên chứng minh bên kia.
3. Xác minh connection mới bằng **DNS/IP selection → SYN/SYN-ACK/ACK hoặc QUIC handshake → TLS/mTLS → HTTP/gRPC/DB operation**, có đúng nguồn và target.
4. Xác minh connection tồn tại bằng **cùng physical TCP/HTTP2 channel hoặc stream/session** nếu có thể, không nhầm “cùng HttpClient object” với “cùng socket”.
5. Đọc khác biệt policy khi **stateful firewall/conntrack/NAT** giữ flow cũ trong lúc new connections bị chặn, hoặc ngược lại.
6. Đánh giá **LB connection draining/GOAWAY, certificate rotation, DNS failover, pool eviction và server deploy** tác động thế nào đến kết nối cũ và mới.
7. Dùng phép kiểm **positive + negative**, nhiều nguồn/zone/address families và đường về, không làm mất bảo mật để đạt HTTP 200.
8. Đo **p95/p99, connection establishment, retries, retransmissions, reset rate, server outcome, long-lived session continuity** trước/sau và trong monitoring window.
9. Thiết kế canary, rollback và exit criteria có số liệu; phân biệt **sự cố đã được sửa** với **một phép đo chưa đủ coverage**.
10. Lập biên bản bằng chứng, chỉ ra giới hạn, chủ sở hữu và các thao tác được phép, tránh tạo traffic có tác dụng phụ hoặc che lỗi bằng retry.

## 2. Ma trận 2 × 2: không phải một kết quả “PASS” duy nhất

| Đường thử | **New connection** (TCP/QUIC mới) | **Existing connection** (phiên đang sống) |
|---|---|---|
| **IPv4** | IPv4-N: mở kết nối mới sau thay đổi, kiểm IP đích, route, policy, TLS, ứng dụng | IPv4-E: tiếp tục gửi/nhận trên socket/session IPv4 đã mở trước hoặc trong change |
| **IPv6** | IPv6-N: mở kết nối IPv6 mới, kiểm AAAA, route v6, ND/ICMPv6, TLS, ứng dụng | IPv6-E: duy trì phiên IPv6 lâu qua thời điểm change/draining, kiểm stream/app liên tục |

**Mỗi ô phải gắn với một phép đo thực**, ví dụ `source pod A → FQDN api.lab.test:443 / TCP + TLS / GET /health`, ngày giờ UTC, IP đích thực và policy version. Một status `200` chỉ thuộc **đường thử đã thực hiện**, không tự lấp bốn ô.

### 2.1. Khi nào đánh dấu N/A là đúng?

- Dịch vụ **cố ý chỉ IPv4**, không công bố AAAA/IPv6 listener và network design không yêu cầu IPv6. Hai ô IPv6 có thể **N/A với lý do và owner chấp thuận**, không gọi “IPv6 PASS” cũng không tự gọi failure.
- Dịch vụ dùng **request-per-connection** hoặc không có long-lived sessions được hỗ trợ; “existing connection” có thể N/A cho **loại workload cụ thể**, nhưng các pool/client khác vẫn có reuse. Không tự đánh dấu N/A chỉ vì `curl` CLI mở một request.
- Dịch vụ phía client là IPv6-only nhưng đi **NAT64/DNS64** tới backend IPv4: phải kiểm **con đường IPv6 client → translation → IPv4 server**; không bắt backend đáp IPv6 trực tiếp nếu không thuộc thiết kế.
- Chỉ khi thay đổi ảnh hưởng route/policy/session của live connections thì existing-flow test có ý nghĩa; nhiều triển khai serverless chỉ có requests rất ngắn nhưng vẫn có **HTTP/2/gRPC streams, JDBC pools hoặc proxy upstream connections** cần xét.

### 2.2. PASS, FAIL, N/A và UNKNOWN phải khác nhau

| Trạng thái | Nghĩa |
|---|---|
| **PASS** | Bằng chứng đúng phạm vi, request và network path đáp tiêu chí |
| **FAIL** | Phép thử hợp lệ chỉ ra lỗi/không đạt SLO hoặc vi phạm policy |
| **N/A** | Architecture/owner xác nhận không hỗ trợ hoặc không cần ô này |
| **UNKNOWN / NOT TESTED** | Chưa chạy hoặc telemetry thiếu, không được coi là PASS |

**Chỉ gọi remediation hoàn tất khi các ô áp dụng đều có bằng chứng**, đồng thời những nguồn không được phép vẫn không truy cập được.

## 3. Mô hình một thay đổi và bốn luồng kiểm thử

```text
                 DNS A -> 198.51.100.20
IPv4 client ----------------------------+
  new socket N4 / live socket E4        |
                                        v
                              L4/L7 LB or firewall
                                        |
                                        v
                                 service backend
                                        ^
IPv6 client ----------------------------+
  new socket N6 / live socket E6        |
                 DNS AAAA -> 2001:db8:100::20

                      Other hops:
     corporate proxy, VPN, NAT, NAT64, WAF, service mesh
```

Mỗi luồng có thể đi **đường vật lý khác nhau**. IPv4 có thể đi qua NAT44 và route table A; IPv6 có thể đi thẳng qua default v6 và firewall khác. LB có thể có listeners, target groups, health checks và frontends khác nhau. Cũng có thể **A và AAAA trỏ vào các CDN POPs khác nhau**: cùng hostname nhưng không cùng backend path.

### 3.1. Ví dụ thay đổi tưởng đã sửa

**Trước thay đổi:** IPv4 TCP/443 bị NACL deny, IPv6 TCP/443 vốn hoạt động. Người vận hành mở lại IPv4 ingress/egress. Test bằng một laptop dual-stack nhận `200`. **Vấn đề:** laptop đã chọn IPv6 trước/sau, nên một status 200 **chưa chứng minh IPv4 rule đã được sửa**.

**Sau thay đổi khác:** sửa IPv4 route để new SYN đi đúng, nhưng một WebSocket trên **existing TCP connection** qua old LB target bị reset trong rollout. Test mở kết nối mới sẽ PASS nhưng **continuity failure** còn tồn tại. Hai ví dụ cho thấy yêu cầu vừa **tách IP family** vừa **tách vòng đời**.

## 4. Baseline trước thay đổi: giữ một ảnh chụp có thể đối chiếu

Trước khi điều chỉnh cấu hình (hoặc khôi phục bằng chứng incident nếu change đã diễn ra), thu những dữ liệu tối thiểu:

| Nhóm bằng chứng | Trước thay đổi cần ghi | Vì sao |
|---|---|---|
| Triệu chứng | Error text, tỷ lệ lỗi, tần suất, first/steady/after-idle, thời gian UTC | Có đối chứng đúng |
| DNS | A/AAAA records, TTL/view, resolver, IP thực được ứng dụng chọn | Chống nhầm fallback/route |
| Network | Source subnet/zone, selected interface/next hop, policy rule ID, NAT path | Cùng một scope |
| Transport | SYN/retransmit/RST, socket age, new vs reused, HTTP version | Biết mức network đã đạt |
| TLS | Hostname/SNI, SAN/trust status, mTLS identity, cert expiry | Không che lỗi bằng verify-off |
| Application | Request ID, HTTP/gRPC status, DB transaction outcome, p50/p95/p99 | TCP khỏe chưa là nghiệp vụ khỏe |
| State | Conntrack/NAT mapping, pool active/idle, LB existing flows, draining status | Đo live-flow effect |
| Bảo mật | Allowed/denied source matrix, WAF/AuthZ, TLS policy | Không nới quyền vô ý |
| Change | Rule/config version, diff được duyệt, owner, phạm vi/rollback | Liên hệ nhân quả |
| Observability | Logging filters/sampling, captures, clock synchronization | Thiếu log không tự là drop |

Không tải về secrets/private keys hoặc request payload nhạy cảm. Nếu không có baseline do sự cố quá gấp, ghi rõ **baseline chưa có** và dùng known-good source/canary có đối chứng; không tạo số liệu “trước” bằng suy đoán.

## 5. Dịch vụ thực hỗ trợ gì: family, transport, proxy và session

Trước khi áp ma trận, xác định **contract** dịch vụ:

- **Address families:** DNS công bố A, AAAA hay DNS64 synthetic AAAA? Listener/gateway có bind IPv4, IPv6 hay dual-stack? Firewall có v6 policy riêng không?
- **Transport:** HTTPS TCP/443, HTTP/2, WebSocket, gRPC, HTTP/3/QUIC UDP/443, JDBC TCP/5432, UDP DNS/53...? **Không áp test TCP SYN cho QUIC**.
- **Application semantics:** one-shot read, POST có side effects, streaming RPC, long-poll, push notifications, DB transactions hay subscription.
- **Connection ownership:** browser, JVM client pool, API gateway, proxy sidecar, gRPC channel, HikariCP, load balancer, managed NAT.
- **Network source:** máy thật/người dùng/Pod/VM/VPN/branch region; source policy/route có thể khác nơi chạy lệnh kiểm.
- **TLS termination:** client→edge và edge→backend có thể là **hai TLS sessions** với cert và policy riêng.
- **Change scope:** DNS, security policy, route, LB target, TLS cert, CNI, NAT, proxy retry, timeout, IPv6 enable hay server deployment.

Một phép thử không biết **client đang qua proxy hay direct**, hoặc thực tế dùng IPv4/IPv6 nào, chỉ là phép “smoke test” và phải được gọi đúng tên.



## 6. DNS A/AAAA và IPv4/IPv6 Happy Eyeballs: một URL che hai con đường

### 6.1. Phân giải tên khác chọn đường kết nối

```text
URL: https://api.lab.test/orders

DNS A     -> 198.51.100.20
DNS AAAA  -> 2001:db8:100::20

Application:
  getaddrinfo / custom resolver -> candidate addresses
  address selection/fallback     -> choose actual endpoint
  TCP/TLS request                -> remote IP actually used
```

Một kết quả `dig AAAA` cho thấy DNS có record IPv6, **không chứng minh** ứng dụng thật đã gọi IPv6. Nhiều clients hỗ trợ **Happy Eyeballs**: đua/luân phiên thử kết nối IPv6 và IPv4 với chính sách riêng nhằm giảm trễ; nếu IPv6 bị lỗi, client có thể kết nối IPv4 nhanh và trả 200. Đây là **cơ chế tăng tính sẵn sàng**, nhưng che lỗi IPv6 trong validation nếu chỉ xem HTTP status cuối cùng.

### 6.2. Phân biệt năm khả năng

| Quan sát | Cách diễn giải đúng |
|---|---|
| DNS chỉ có A | IPv4 path là yêu cầu hiện hành, trừ khi DNS64/proxy/architecture biến đổi |
| DNS có A và AAAA | Hai candidates, cần biết transport thật đã dùng IP nào |
| `curl -4` thành công | Có bằng chứng cho đường IPv4 của **curl/source đang chạy**, không phải mọi client |
| `curl -6` thất bại | Có thể v6 route, resolver, IPv6 source, proxy, listener, TLS hoặc app; phân chặng |
| GET mặc định thành công | Chưa biết v4 hay v6 nếu không có remote IP/connection event |
| IPv6-only dùng DNS64 | AAAA có thể synthetic và đi NAT64 đến backend IPv4; kiểm **đường đã thiết kế** |

Đừng tự gỡ AAAA record để “làm web chạy” khi không có bằng chứng: đó có thể là **tắt IPv6 service** và che root cause. Nếu cần disable trong incident, đó là **change có owner/rollback** và phải nêu mất khả năng hỗ trợ IPv6.

### 6.3. Split-horizon DNS và nhiều nguồn

Tên nội bộ có thể trả IP private ở VPN và public ở Internet; mỗi zone/client subnet/Pod có resolver, search suffix, cache khác. Trong validation, lưu DNS response **từ nguồn thực**, selected remote IP trong kết nối và thời điểm TTL đổi. Một câu trả lời DNS trên bastion ở ngoài VPN không đại diện cho container production. Đừng dùng `--resolve` chỉ để pass mà bỏ qua lỗi split DNS thực: khi override resolution, kiểm DNS phải được đánh dấu **N/A trong phép forced-target** và kiểm riêng.

## 7. Kiểm IPv4 fresh connection: trước hết xác nhận đúng 5-tuple

### 7.1. Một TCP mới bắt đầu từ SYN

```text
Client src 10.20.1.10:49152 -> server 198.51.100.20:443, TCP
  SYN         ---> 
              <--- SYN, ACK
  ACK         --->
  TLS ClientHello (if HTTPS) --->
              <--- TLS response / handshake completion
  HTTP request --->
              <--- HTTP response
```

Nếu SYN đi mà không có SYN-ACK/RST, kiểm route/ACL/NAT/return path. Nếu RST ngay khi connect, tìm listener/port/reject; nếu TCP xong, chuyển TLS/HTTP. Một `connect()` thành công ở layer 4 **không chứng minh** TLS hostname hợp lệ hoặc API trả business outcome đúng.

### 7.2. Linux/macOS `curl -4` từ nguồn được phép

```bash
# api.lab.test là placeholder; thay bằng dịch vụ hợp lệ được duyệt.
# Mỗi invocation curl mới thường tạo kết nối riêng trong process.
curl -4 -sS -v --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'family=IPv4 remote=%{remote_ip} local=%{local_ip} code=%{http_code} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://api.lab.test/health
```

Ghi **đích remote thực**, status và từng thời gian. `%{time_connect}`, `%{time_appconnect}` và `%{time_starttransfer}` là các mốc **cộng dồn từ lúc bắt đầu request**, không nên cộng lại thành total. Nếu client đi HTTP proxy, `remote_ip` có thể là **proxy**, `-4` có thể chỉ ràng buộc kết nối tới proxy; cần đối chiếu proxy CONNECT/upstream logs và không âm thầm bypass proxy bắt buộc. Dùng probe an toàn kiểu `GET /health` nếu endpoint được owner chấp thuận.

### 7.3. Ép IPv4 đích nhưng vẫn giữ hostname, TLS SNI

```bash
# Chỉ trong lab/endpoint được phép và khi DNS đã được kiểm riêng.
curl -4 -v --connect-timeout 3 --max-time 10 \
  --resolve 'api.lab.test:443:198.51.100.20' \
  https://api.lab.test/health
```

`--resolve` gắn hostname với IP cụ thể cho lời gọi curl, vẫn giữ URL hostname để gửi SNI/HTTP Host và xác minh cert theo hostname. Nó **bỏ qua DNS resolution bình thường cho entry đó**, nên không được dùng như bằng chứng DNS đã được sửa. Nếu proxy còn hoạt động, override có thể không tác động đích như mong đợi; xem output và log proxy.

### 7.4. Khi HTTP endpoint dùng CDN/LB

Remote IP từ client là LB/CDN edge, không nhất thiết là backend VM/Pod. Để chứng minh “bản sửa cloud backend” cần request ID, edge/ingress logs, actual target và upstream status. Một edge health 200 có thể được trả **tại edge cache** hoặc gateway, không đi qua đường đã sửa; chọn endpoint test có contract rõ và phân biệt cache hits/target path.

## 8. Kiểm IPv6 fresh connection: đủ DNS, route, ICMPv6 và transport

### 8.1. IPv6 không chỉ là “IPv4 viết dấu hai chấm”

IPv6 có bảng routing riêng, source-address selection, Neighbor Discovery (ND), Router Advertisements (RA), SLAAC/DHCPv6 tùy môi trường và nhiều firewall rules độc lập. Đối với đường có VPN, transit, cloud và LB, IPv6 có thể đi không qua NAT44 nhưng **vẫn qua firewall/route policy**. IPv4 OK không loại bỏ lỗi IPv6.

```bash
# Chỉ trên Linux/network namespace được phép.
ip -6 -brief address show
ip -6 route show
ip -6 route get 2001:db8:100::20
ip -6 neigh show

# Ép IPv6 qua hostname; không tắt kiểm tra certificate.
curl -6 -sS -v --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'family=IPv6 remote=%{remote_ip} local=%{local_ip} code=%{http_code} total=%{time_total}\n' \
  https://api.lab.test/health
```

`2001:db8:100::20` là IP tài liệu, không phải route thực. Dùng route lookup đến **IP v6 thật** đã được cấp quyền. Nếu máy không có IPv6 global/ULA route phù hợp, lỗi `Network is unreachable` xảy ra trước TCP handshake; không suy firewall đích drop.

### 8.2. Ép IPv6 remote IP, vẫn giữ URL hostname

```bash
# Cú pháp IPv6 trong --resolve dùng dấu [ ] quanh literal địa chỉ.
curl -6 -v --connect-timeout 3 --max-time 10 \
  --resolve 'api.lab.test:443:[2001:db8:100::20]' \
  https://api.lab.test/health
```

Khi thực thi với IP lab được phép, kiểm output thật đi tới **IPv6 remote**. Không dùng `https://[2001:db8:...]/` để so với hostname nếu certificate chỉ có DNS SAN; điều đó tạo **TLS hostname mismatch** không liên quan route. IPv6 link-local `fe80::/10` cần scope/interface khi dùng; đừng thử gọi một host trên Internet bằng link-local literal.

### 8.3. ICMPv6 là thành phần thiết yếu, không mở/đóng tùy tiện

ICMPv6 phục vụ Neighbor Discovery, Router Advertisement và `Packet Too Big` cho PMTUD. Chặn bừa tất cả ICMPv6 có thể làm **IPv6 hoạt động với response nhỏ nhưng treo khi truyền gói lớn**, hoặc khiến next-hop không được resolve. Không mở toàn bộ inbound không phân biệt; owner chọn ICMPv6 types/codes bắt buộc theo chính sách và tiêu chuẩn đang áp dụng. Cần kiểm cả chiều trả về.

### 8.4. DNS64/NAT64: mô hình kiểm chứng khác

Một IPv6-only client có thể hỏi AAAA và nhận synthetic IPv6 từ DNS64 cho server chỉ có A. Gói đi tới NAT64 gateway rồi thành IPv4 backend. Không kết luận dịch vụ “IPv6 sai” chỉ vì backend **không có IPv6 listener**. Hãy kiểm: v6 client resolve/route, NAT64 translation, IPv4 backend receive/reply và return path. Nếu NAT64 không nằm trong thiết kế, N/A hoặc FAIL phải theo **hợp đồng dịch vụ đã được owner xác nhận**.

## 9. Biểu mẫu kiểm thử fresh connection có thể tái lập

| Trường | IPv4-N | IPv6-N |
|---|---|---|
| Source host/interface/namespace | Ghi thực | Ghi thực |
| DNS answer | A + selected IP | AAAA/DNS64 + selected IP |
| Route/next hop | IPv4 FIB | IPv6 FIB/ND |
| Source IP/port | IPv4 tuple | IPv6 tuple |
| New connection proved | SYN hoặc new socket event | SYN hoặc new socket event; QUIC handshake nếu dùng UDP |
| TLS SNI/Host/ALPN | Ghi cert/HTTP version | Ghi cert/HTTP version |
| Application response | HTTP/gRPC/DB business operation | Tương đương cùng contract |
| Return path + firewall | Flow cả hai chiều | Flow cả hai chiều, ICMPv6 policy |
| Duration/error | Connect/TLS/TTFB/total | Connect/TLS/TTFB/total |
| Evidence | Client/edge/server trace + capture | Client/edge/server trace + capture |
| Result | PASS/FAIL/N/A/UNKNOWN | PASS/FAIL/N/A/UNKNOWN |

Một test chỉ khác IP family nhưng **đi backend khác nhau** vẫn hữu ích để định vị lỗi, nhưng không phải kiểm soát hoàn hảo cho phép so p99. Ghi điều kiện khác biệt (route zone, CDN pop, proxy, target) để tránh quy khác biệt latency cho IPv6 protocol mà chưa đo.

## 10. Phân biệt “new physical connection” với “new HTTP request”

Các tình huống sau đều là **new logical requests** nhưng **không nhất thiết** là new TCP connections:

- Browser gửi GET tiếp theo trên HTTP/1.1 keep-alive socket cũ.
- HTTP/2 hoặc gRPC mở **stream mới** trên cùng TCP/TLS channel.
- Java OkHttp/Apache HttpClient lấy pooled connection đã established.
- HikariCP cho code mượn một `Connection` logical nhưng reuse physical TCP tới database.
- HTTP proxy giữ client TCP session, đồng thời mở backend TCP mới.
- QUIC dùng Connection ID và có thể đổi UDP 4-tuple khi migrate, không nên đồng nhất tuple mới với QUIC connection mới.

**Bằng chứng cần để nói “fresh”:** OS/client connection event, SYN mới/sequence ở đúng interface, source ephemeral port (có timestamp), TLS handshake metadata và server/proxy connection ID. Một tiến trình `curl` mới thường tạo own socket, nhưng nếu đi qua proxy/connection relay hoặc có hệ thống interception, backend **vẫn có thể reuse một connection khác**. Bởi vậy tiêu chí “new” phải được xác định ở **đúng connection boundary** đang khắc phục.



## 11. Kiểm IPv4-E/IPv6-E: phiên đang tồn tại qua thời điểm thay đổi

### 11.1. Bài kiểm “existing” phải thực sự giữ cùng connection

Giả sử ứng dụng có một WebSocket TCP/443, một gRPC streaming RPC, một HTTP/2 channel lâu dài hoặc một JDBC connection trong pool. Kiểm “existing” chỉ có giá trị nếu nó theo dõi **cùng physical session hoặc stream mà change có thể ảnh hưởng**, không phải gọi cùng FQDN bằng một tiến trình mới.

```text
t0: Establish TCP C1 (IPv4 or IPv6) -> TLS -> application stream
t1: Verify C1 exchange of authorized heartbeat or read-only event
t2: Apply approved firewall/route/LB/cert change
t3: Continue exchange on SAME C1 and observe sequence + app outcome
t4: Wait within defined validation window; check resets/retransmissions
t5: In parallel, create fresh C2 and verify new connection
```

Giữ một **old session** qua change khác với tạo một **new session sau change rồi để nó idle**. Nên kiểm cả hai nếu incident có trường hợp idle-stale hoặc long-lived flows. Session được khởi tạo sẵn **trước khi thay đổi** có thể tiếp tục dùng NAT/conntrack entry cũ; session khởi tạo **sau** change dùng policy mới. Nếu không thể giữ old C1 trong môi trường hiện có, đánh dấu **NOT TESTED** và nêu giới hạn; không bịa “existing PASS”.

### 11.2. Một stream HTTP/2 không phải một TCP connection riêng

Trên cùng HTTP/2 TCP/TLS channel, có thể mở nhiều streams mới trong khi TCP C1 vẫn cũ. Phép thử **“RPC mới qua channel cũ”** kiểm tính hợp lệ của channel reuse, nhưng **chưa kiểm khả năng tạo TCP connection C2 mới**. Tương tự, WebSocket gửi PING/PONG là kiểm liveness trên socket cũ nhưng chưa chắc business subscription/state còn chính xác; cần một thông điệp nghiệp vụ được phép và kiểm sequence/data integrity.

### 11.3. Kiểm kết nối lâu có hiệu lực ứng dụng, không chỉ TCP ESTABLISHED

| Workload | “Existing” có nghĩa | Acceptance |
|---|---|---|
| WebSocket | Cùng TCP/TLS websocket session | Không disconnect bất thường; app messages đúng thứ tự, xác thực còn hiệu lực |
| gRPC server-stream/bidi | Cùng channel và stream/RPC theo contract | Không `UNAVAILABLE` ngoài policy, stream data/heartbeat và deadline phù hợp |
| HTTP/2 long-lived | Cùng TCP C1 và các streams đang active | In-flight streams hoàn tất hoặc drain theo contract |
| JDBC | Cùng physical DB session | Read-only query/transaction đúng, không stale pool borrow |
| MQTT/TCP | Cùng client session/keepalive semantics | Session/publish/subscribe theo QoS và chính sách |
| SSH/VPN TCP tunnel | Cùng phiên được duyệt | Data traffic và return traffic ổn, không chỉ transport control state |
| HTTP/3 QUIC | Cùng logical QUIC connection/Connection ID khi có thể | Stream continuity/path validation theo protocol, không dùng TCP socket test |

Không dùng thao tác ghi, charge, email, tạo order thật để kiểm “connection continuity” khi chưa có endpoint test an toàn và owner phê duyệt.

### 11.4. Test cũ và mới song song có thể làm thay đổi idle behavior

Một application heartbeat liên tục có thể **giữ firewall/NAT state**, khiến lỗi “sau 10 phút idle” biến mất. Muốn kiểm tồn tại *qua idle*, cần thiết kế hai trường hợp riêng: **active long-lived** có traffic hợp lệ liên tục, và **idle long-lived** không có application data rồi gửi request sau rỗi. Không gộp hai kết quả; TCP keepalive/HTTP2 PING có thể vẫn tác động timer. Có cân nhắc dữ liệu và giới hạn tải.

## 12. Kết nối cũ sống nhưng kết nối mới lỗi: stateful policies và conntrack

### 12.1. Stateful firewall có thể cho phép return flow cũ

Một thay đổi rule có thể áp dụng khác nhau lên **new** và **established/related** flows, tùy thiết bị, connection tracking, rule evaluation, policy commit và flushing state. Ví dụ:

```text
Before change:
  Client A -> Server:443 TCP C1 established
  Firewall conntrack C1 = ESTABLISHED

After new ingress rule changed to deny new source B:
  Existing C1 may continue if ESTABLISHED path accepted
  Fresh SYN C2 from B may be rejected
```

Ngược lại, nếu policy engine reevaluate mỗi packet, reallocate state hoặc có change phá state table, **existing C1 cũng có thể bị rớt**. Đừng mặc định mọi vendor/cloud security group đều xử lý rule changes giống nhau. Một kết nối cũ đang hoạt động **không chứng minh** rule cho phép **mở kết nối mới**.

### 12.2. Bằng chứng cần tách

| C1 existing | C2 fresh | Giả thuyết ưu tiên |
|---|---|---|
| PASS | FAIL | New SYN bị policy/route/target/port/listener chặn; established state vẫn đi |
| FAIL | PASS | Flow C1 stale, conntrack/NAT/LB reset, route failover, draining; new path đã phục hồi |
| PASS | PASS | Có dấu hiệu tốt ở cả hai state, còn phải kiểm family/app/negative cases |
| FAIL | FAIL | Lỗi chung route/policy/target/TLS/app hoặc hai nguyên nhân khác nhau |
| UNKNOWN | PASS | Chỉ kiểm được new; chưa tuyên bố session continuity |

**Hai kết quả không suy nguyên nhân duy nhất**: old fail + fresh pass còn có thể do backend deploy cắt WebSocket cũ, TLS/session expiry, proxy pool stale hoặc idle mapping hết, không riêng conntrack.

### 12.3. Quan sát conntrack trên Linux gateway khi được phép

```bash
# Chỉ đọc, có thể yêu cầu quyền root và có dữ liệu nhiều tenant.
sudo conntrack -L -p tcp 2>/dev/null | head -n 40
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
ss -tanopi
```

Đọc đúng **network namespace/gateway**, ghép 5-tuple trước/sau NAT, session timestamps và kernel counters. `conntrack -L` có thể rất lớn, chứa IP nhạy cảm; giới hạn scope/output theo quyền. Không chạy `conntrack -F`/`-D`, clear state tables hoặc restart firewall để ép test “fresh”, vì làm gián đoạn các flows khác và có thể khiến phép so trước/sau vô nghĩa.

## 13. NAT và đường trả lời: hai chiều của new/existing

### 13.1. NAT mapping là trạng thái per-flow

```text
Client private IPv4:
  10.20.1.10:51000  -> 198.51.100.20:443
NAT public translation:
  203.0.113.45:62001 -> 198.51.100.20:443
Backend reply:
  198.51.100.20:443 -> 203.0.113.45:62001
NAT reverse translate:
  198.51.100.20:443 -> 10.20.1.10:51000
```

Đây là tuple giả lập. Nếu route mới cho outgoing traffic chuyển sang NAT gateway B nhưng C1 mapping/state nằm ở NAT A, **existing flow có thể timeout** dù **new C2 tạo mapping ở B** thành công. Với active-active/HA, không tự giả định có state synchronization và return symmetry; phải xác minh thiết kế.

### 13.2. Kiểm một thay đổi route/NAT bằng cả old/new

- **New IPv4:** capture SYN từ source, route đúng NAT egress, original/translated tuple được ghi, backend thấy request, response về đúng mapping.
- **Existing IPv4:** sau route failover/change, C1 còn nguyên tuple/state hay bị reset? Nếu thiết kế **cho phép reset**, acceptance phải được chủ sở hữu phê duyệt và client reconnect idempotent; không báo PASS là “seamless” khi thực tế có disconnect.
- **IPv6 native:** có thể không cần NAT44 nhưng vẫn có stateful firewall/route. Nếu dùng NAT66/NPTv6 hoặc proxy, kiểm translated address/prefix theo thiết kế, không mặc định “IPv6 không có NAT”.
- **NAT64:** client IPv6→gateway→IPv4 backend phải kiểm trạng thái ở **hai họ địa chỉ** và translation mapping/return path; một phép `curl -4` từ host khác không đại diện.

### 13.3. Chẩn đoán bất đối xứng

Client có thể gửi request tới server nhưng reply đi tuyến khác qua firewall không có conntrack/NAT state, gây timeout. Kiểm **source/destination addresses đúng trước/sau translation ở từng hop**, route lookup ở backend cho source đã nhìn thấy, policy trên đường về và captures SYN/SYN-ACK. Đừng chỉ mở ingress firewall khi SYN đã đến đích nhưng reply không quay lại.

## 14. Load balancer, proxy và connection draining

### 14.1. L7 proxy có hai kết nối khác nhau

```text
Client -- TCP/TLS frontend C1 --> LB/Proxy -- TCP/TLS backend C2 --> Server
                   |                            |
            IPv4 or IPv6?                IPv4 or IPv6?
            old/new state?               old/new state?
```

Một dual-stack LB có thể nhận **IPv6 frontend** rồi dùng **IPv4 backend**, vì vậy phép kiểm end-to-end phải ghi **family ở từng chặng**. Bản sửa IPv6 listener không chứng minh backend IPv6; có thể backend cố ý IPv4-only. Proxy có thể giữ frontend C1 nhưng làm mới upstream C2, hoặc ngược lại.

### 14.2. Deployment draining làm “existing” khác “new”

Khi rollout/reload LB, backend Pods/VMs có thể nhận **no new connections** nhưng vẫn phục vụ **in-flight streams** trong drain window. HTTP/2 `GOAWAY` cho client biết connection đang drain và có thể chuyển streams mới sang connection khác; WebSocket/gRPC streaming có thể bị cắt khi drain timeout. Một số ingress/LB chủ động đóng frontend idle connections. Phải so acceptance với **contract triển khai**: ví dụ “existing streams hoàn thành trong 60 giây” hoặc “client phải reconnect trong 3 giây, không mất event” thay vì tuyên bố mọi kết nối sẽ sống vô hạn.

### 14.3. LB target health che ở phép test

Nếu probe new connection đi vào **target healthy A** nhưng old stream đang giữ ở **target B vừa terminating**, hai kết quả khác nhau là hợp lý. Lưu target ID/zone/version cho từng connection, proxy response flags và request ID. Một `/health` trả 200 tại proxy có thể không đi tới backend thực; kiểm đúng endpoint có phụ thuộc backend để xác minh remediation.

### 14.4. Idle timer có thể làm case existing bị bỏ sót

Một test “existing” kéo dài 2 phút không đủ chứng minh đã sửa lỗi **kết nối cũ idle 15 phút**. Kiểm theo thời lượng incident và timer thực, cùng client pool retention, proxy upstream idle close, OS keepalive. Không bật heartbeat dày để “đỡ fail” rồi nói đã sửa root cause; heartbeat có thể giữ state và che vấn đề.

## 15. TLS certificate, SNI và handshake mới so với session cũ

### 15.1. Cert rotation có thể chỉ ảnh hưởng connection mới

Một TLS connection **đã thiết lập** thường không renegotiate certificate cho mỗi HTTP request. Khi certificate mới được triển khai sai chain/SAN/trust policy, C1 còn sống và request HTTP trên C1 vẫn 200, nhưng **fresh C2 TLS handshake** báo `SSLHandshakeException`/verify failure. Vì vậy test chỉ trên existing connections **không phát hiện cert rollout lỗi**.

Ngược lại, thay đổi làm proxy restart/close sessions có thể khiến C1 bị reset trong khi C2 TLS thành công. Không xem `200 OK` từ C1 là bằng chứng listener hiện đang phục vụ đúng certificate.

### 15.2. TLS session resumption không đồng nghĩa full handshake

C2 mới có thể tái sử dụng TLS session tickets/PSK; một kết nối TCP mới **không luôn làm full certificate handshake với cùng kiểm chứng hiển thị**. Nếu mục tiêu xác minh **certificate chain mới**, chọn phép kiểm được thiết kế để nhận và xác minh peer certificate từ phiên mới theo stack; lưu ý resumption, SNI và proxy TLS termination. Không tắt resumption/đổi TLS settings production chỉ để chụp cert.

### 15.3. Kiểm bằng hostname, không bỏ xác minh

```bash
# Đảm bảo trust chain theo đúng máy/cert store; endpoint là minh họa.
curl -4 -v --connect-timeout 3 --max-time 10 \
  https://api.lab.test/health
curl -6 -v --connect-timeout 3 --max-time 10 \
  https://api.lab.test/health
```

Không dùng `curl -k`, `--insecure`, trust-all `X509TrustManager` hoặc bỏ hostname verifier để làm test “PASS”. Nếu đã cấu hình mTLS, cần kiểm client certificate/identity theo quyền, không in private key/tokens. Nếu C1 kết nối trực tiếp origin nhưng C2 đi qua khác proxy sau DNS change, kết quả không so sánh được nếu không ghi **TLS termination point**.

## 16. DNS failover và pooled connection: TTL hết không làm đổi IP của socket cũ

```text
t0  api.lab.test A -> 198.51.100.20   (old edge A)
t1  Client opens TCP C1 to old edge A
t2  DNS change -> 198.51.100.21        (new edge B)
t3  Existing C1 may still talk to A
t4  Fresh TCP C2 after DNS refresh may connect to B
```

Một HTTP client pool hoặc gRPC channel có thể **giữ kết nối tới IP cũ dù DNS TTL đã hết**. Cũng có client/OS/JVM caches giữ A/AAAA records; `dig` trả IP mới trên bastion không chứng minh ứng dụng đã rời old endpoint. Với rollout DNS, cần đo **time-to-converge** từ các client resolvers, observed remote IP mới, connection age và policy decommission old target.

**Acceptance cần hai mặt:** new connections nên dùng đúng target theo DNS/policy (có allowance cho TTL/caching), còn existing connections tới old target phải **được drain hoặc reconnect trong giới hạn đã thỏa thuận**, không mất nghiệp vụ. Đừng xóa old backend ngay sau cập nhật DNS nếu còn long-lived connections hợp lệ.



## 17. Java HTTP clients, JDBC và gRPC: xác minh connection reuse thực sự

### 17.1. JDK HttpClient, Apache, OkHttp, Reactor Netty

Trong Java, **cùng object client** không phải luôn cùng TCP socket. HTTP pool có thể close/recycle, HTTP/2 có thể multiplex, proxy có thể giữ backend TCP riêng. Khi xác minh change:

| Stack | New connection check | Existing connection check |
|---|---|---|
| JDK `java.net.http.HttpClient` | New client/process hoặc instrumentation khẳng định new socket event, IPv4/IPv6 remote IP | Nhiều HTTP requests qua connection reuse đã xác minh; kiểm `HttpRequest.timeout`, exception causes |
| Apache HC4/HC5 | Connection manager events, new TCP/TLS session, pool lease | Same pooled physical connection, stale validation/eviction, old connection age |
| OkHttp | `EventListener.connectStart`, `secureConnectStart`, remote IP family | `connectionAcquired` reuse, response headers events, reset/fail timings |
| Spring `RestTemplate` | Request factory và underlying HTTP library thật | Factory/client pool object không đủ, cần physical connection ID |
| Spring `WebClient`/Reactor Netty | Channel connected/remote IP, `ConnectionProvider` metrics | Same Netty channel, HTTP/2 streams, pending acquire vs network timeout |
| gRPC Java | New channel/transport ready + RPC deadline | Same HTTP/2 transport and streaming RPC, GOAWAY/keepalive and reconnect |
| JDBC/HikariCP | New physical driver TCP/TLS/auth session | Existing DB server session ID, pool borrowed physical connection, transaction outcome |

**Không tự kill connection production** để tạo “new”: có thể mất transactions/stream subscriptions. Dùng canary pool riêng/được phép hoặc synthetic client quá trình mới; record có thật một SYN/QUIC handshake mới từ đúng source.

### 17.2. HTTP retry có thể làm ô FAIL thành PASS bề mặt

Một logical GET có thể thử C1 stale rồi tự kết nối C2 và trả 200, nhưng first-attempt fail rate tăng. Một logical POST có thể đã ghi vào server ở C1 nhưng response mất và retry qua C2, gây duplicate. Kiểm **attempts per logical operation**, reset/retry reasons, server business outcome/idempotency và p99; không chỉ user-visible status.

### 17.3. Khi test JDBC existing

Một `DataSource.getConnection()` từ HikariCP không mặc định tạo TCP mới: nó mượn logical connection được backing bởi physical server session. Nếu cần chứng minh existing physical DB connection còn tốt sau thay đổi, cần DB session/connection ID, socket tuple và query **read-only hợp lệ** từ đúng borrower. Mượn rồi trả vào pool không đảm bảo lần sau lấy chính physical socket ấy (pool selection, maxLifetime, validation). Không giữ transaction/pool connection hàng giờ chỉ để làm phép thử nếu có thể gây DB capacity pressure.

## 18. gRPC, WebSocket và QUIC: định nghĩa continuity theo giao thức

### 18.1. gRPC HTTP/2

Một RPC unary mới có thể được gửi trên **existing channel**. Muốn kiểm “fresh network connection”, cần instrumentation/channel transport mới được tạo (trong canary riêng); muốn kiểm “existing”, duy trì stream có business events/ack theo contract. `withDeadlineAfter` là **deadline của RPC**, không phải thời gian giữ HTTP/2 channel. `waitForReady` có thể khiến RPC chờ channel READY, không chứng minh new TCP đã được thiết lập đúng lúc caller tạo call.

gRPC `GOAWAY` có thể là graceful draining hoặc policy ping abuse. Nếu drain là thiết kế, acceptance có thể là **RPC in-flight hoàn tất, RPC mới được chuyển sang channel mới mà không vượt SLO**. Nếu server yêu cầu no interruption cho bidi stream, cần thiết kế reconnect/replay offsets riêng; không gọi toàn bộ stream continuity “PASS” chỉ vì unary gRPC health check thành công.

### 18.2. WebSocket

WebSocket là một HTTP upgrade hoặc extended CONNECT (tùy HTTP version) thành connection hai chiều. Phép kiểm `GET /health` không chứng minh WebSocket keepalive, authentication refresh, subscription delivery và behavior qua LB drain. Nên dùng **một WebSocket session synthetic** được phép để đọc/nhận message có thể đối chiếu, theo dõi cùng connection ID và close code. Không broadcast dữ liệu giả vào topic sản xuất nếu consumer có side effects.

### 18.3. QUIC/HTTP/3

QUIC chạy trên **UDP**, có Connection ID và có thể hỗ trợ path migration. Một UDP source port mới **không nhất thiết** là một QUIC connection mới: nó có thể là cùng logical connection di chuyển đường. Ngược lại, HTTP/3 request mới trên same QUIC connection vẫn là reuse. Kiểm:
- QUIC handshake mới vs stream mới vs connection migration;
- actual UDP/443 path, NAT UDP timeout, protocol negotiated;
- app response và security/TLS policy;
- proxy/CDN fallback từ HTTP/3 sang HTTP/2 có được ghi không.

**Không dùng TCP `SYN/FIN/RST` để đánh giá HTTP/3**. Một `curl -4` mặc định không chắc đã kiểm QUIC nếu không ép HTTP/3 với build hỗ trợ; cần ghi protocol thực và không vượt scope.

## 19. IPv4/IPv6 MTU và PMTUD: “request nhỏ OK” chưa đủ

Một `GET /health` với response 32 bytes có thể thành công, nhưng tải dữ liệu thật ở đường VPN/IPv6 bị treo vì Path MTU Discovery, tunnel overhead, TCP MSS hoặc ICMPv6 `Packet Too Big` bị chặn. IPv4 có thể cần ICMP `Fragmentation Needed` khi DF được bật; IPv6 routers không thực hiện fragmentation của forwarded packets theo kiểu IPv4, nên **đường PMTUD/Packet Too Big đặc biệt quan trọng**.

### 19.1. Kiểm payload theo kích thước có kiểm soát

| Phép thử | Để loại trừ gì | Cẩn trọng |
|---|---|---|
| Small health response | DNS/connect/TLS/app path cơ bản | Không chứng minh bulk transfer |
| Medium authorized payload | HTTP body transfer/route MTU | Không tạo load vào endpoint nhạy cảm |
| Large file/read-only streaming | Sustained transfer, MSS/PMTUD/backpressure | Giới hạn kích thước/rate/time |
| Same payload IPv4 vs IPv6 | Đường MTU/family khác | CDN/backend targets có thể khác |
| New vs existing streaming | Connection migration/draining và body continuity | Biết retries/resume mechanism |

Nếu SYN/SYN-ACK/ACK và TLS handshake đủ, request nhỏ OK nhưng large response ở IPv6 fail, đừng sửa hostname/SNI hoặc SG ingress bừa. Tìm retransmissions, MSS, ICMPv6 Packet Too Big, firewall policy và captures đa điểm. Không tự giảm MTU toàn hệ thống theo phỏng đoán; nếu cần đổi, đó là controlled change.

## 20. Kubernetes và service mesh: “new” tại client không phải “new” tại backend

```text
Client Pod A
   |
   | IPv4 or IPv6 TCP to Service / sidecar
   v
Service/Proxy (may terminate TLS/H2)
   |
   | Upstream new/reused connection to Pod B (possibly other family)
   v
Backend B
```

- **Service ClusterIP/EndpointSlice:** kiểm IP family của Service và endpoints, targetPort, readiness, route/NetworkPolicy/CNI. Dual-stack Service có thể có `ipFamilies`/`ipFamilyPolicy` theo cấu hình cluster, nhưng không coi dual-stack tự động đồng nghĩa mọi Pod listener dual-stack.
- **Sidecar/mesh:** client→sidecar và sidecar→backend là các connections khác nhau. gRPC HTTP/2 channel ở client có thể tốt nhưng upstream proxy pool đang stale.
- **Deployment/drain:** old Pod B có thể đang terminating; new connections chọn Pod C trong khi streaming RPC cũ trên B bị reset. Cần kiểm grace/termination/trailing stream behavior đã được thiết kế.
- **NetworkPolicy:** ingress/egress policies có thể khác IPv4/IPv6 và Pod labels; một probe từ privileged toolbox Pod có chính sách khác app Pod, không đại diện.
- **Readiness:** new socket có thể connect vào endpoint đã Ready trong khi business dependency DB chưa sẵn; test phải gọi đúng operation contract.

Với Kubernetes, phân biệt **“client container kết nối Service IP”** với **“backend Pod nhận request”**, đối chiếu EndpointSlices, selected backend, proxy flags và request IDs. Không chỉ xem một Pod Ready hoặc một Service IP open port.

## 21. VPN/hybrid/cloud: mỗi chiều và mỗi family có routes riêng

Một hệ thống có branch office qua IPsec, private cloud subnet, public LB và remote access VPN. Các routes có thể độc lập theo family; cloud transit/hub có thể propagate IPv4 nhưng không IPv6, hoặc IPv6 dùng tunnel/hub khác. VPN IKE/Child SA và BGP neighbor Up **không chứng minh** forwarding IPv6 hay new/old session continuity.

```text
Branch client IPv4 -> VPN A -> cloud IPv4 subnet -> backend
Branch client IPv6 -> VPN B or native IPv6 route -> cloud IPv6 backend
                         ^ depends on actual architecture
```

Kiểm **effective route tại source/hub/destination**, return route cho selected source IP, Child SA/traffic selectors nếu policy-based VPN, NAT-T/conntrack state, BGP advertised/learned/installed FIB, cloud SG/NSG/firewall policies và flow logs. Đừng suy AWS/Azure/GCP cùng có route priority hay stateful behavior giống nhau; đọc **product thực** trong quyền được cấp.

Với VPN failover, một new C2 có thể chọn tunnel B và thành công nhưng existing C1 dùng tunnel A mất state. Nếu service contract không bảo đảm stateful seamless failover, acceptance phải bao gồm **reconnect time, lost messages/transactions và rollback**, không bắt buộc “old C1 sống mãi” trái thiết kế.

## 22. Negative tests: bản sửa không được tạo lỗ hổng bảo mật

Chỉ kiểm nguồn hợp lệ và thấy `200` có thể bỏ sót một rule mới mở quá rộng. Trước/sau change, thiết kế **positive/negative controls được owner duyệt**:

| Loại | Ví dụ phép kiểm hợp lệ | Kỳ vọng |
|---|---|---|
| Positive source | App Pod/office VPN user được phép tới TCP/443 | New/existing theo contract, business operation OK |
| Negative source | Canary test identity/subnet **được ủy quyền để thử deny** | Vẫn bị deny đúng lớp/rule |
| Negative method | Identity không được phép gọi admin API | AuthZ 403 theo app policy, không tự thay bằng firewall drop |
| TLS negative | Client thiếu trust/client certificate trong lab có kiểm soát | TLS/mTLS fail theo chính sách |
| Wrong port | TCP port không được xuất bản | Không vô tình listen/allow |
| IPv6 exposure | IPv6 listener/policy ngoài chủ đích | Không public exposure ngoài thiết kế |
| Proxy bypass | Direct route không thuộc policy | Không đi vòng WAF/egress proxy theo thiết kế |

**Cấm suy phép âm tính = port scanning/attack simulation.** Chỉ tạo số ít requests đến canary/identity được duyệt, không scan cả /24 hoặc liên tục gửi bad credentials. Negative PASS nghĩa **bảo mật còn nguyên**, không phải “gửi packet bất hợp pháp”. Nếu chưa được phép test deny từ nguồn độc lập, đánh dấu UNKNOWN và dùng effective policy audit đã được cấp quyền, nêu giới hạn.



## 23. Công cụ read-only trên Linux: cùng nguồn, cùng thời điểm, đúng IP family

### 23.1. Snapshot route, DNS và network namespace

```bash
# Những lệnh đọc này cần chạy trên đúng host/Pod/namespace theo quyền.
date -u +'%Y-%m-%dT%H:%M:%SZ'
hostname
ip -brief address
ip -4 route show
ip -6 route show

# Thay IP tài liệu bằng IP thật đã được phép.
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:100::20

getent ahosts api.lab.test
getent ahostsv4 api.lab.test
getent ahostsv6 api.lab.test
# Nếu systemd-resolved hoạt động:
resolvectl status
resolvectl query api.lab.test
```

Lệnh `getent`/`resolvectl` có thể dùng resolver/cache khác ứng dụng Java có custom DNS client, proxy hoặc DoH. Chúng là **đối chứng**, không thay application connection event. Với container, nhập đúng network namespace khi có quyền; route từ node không nhất thiết là route từ Pod.

### 23.2. Socket state và TCP timers

```bash
# Socket state; PID/process details phụ thuộc quyền.
ss -tna
ss -tnpi
ss -nto

# Các sysctls chỉ đọc, giá trị OS không thay LB timers.
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
```

`ss` hiển thị TCP state local; một socket `ESTABLISHED` **không bảo đảm** NAT/firewall/LB state còn tồn tại trên từng hop. Một socket `TIME-WAIT` từ connect trước đó cũng không chứng minh latest probe thành công. Với IPv6 nhìn các IPv6 addresses/socket entries thực, không suy qua IPv4 sysctl.

### 23.3. Packet capture có giới hạn

```bash
# Lọc cả TCP/443 IPv4 và IPv6, nếu capture interface đúng.
# Chỉ khi owner cho phép bắt gói ở đây.
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and port 443'

# Khi cần IPv6 ND/PMTUD:
sudo tcpdump -ni eth0 -tttt -c 120 \
  'icmp6'

# Với HTTP/3 hoặc QUIC cần UDP:
sudo tcpdump -ni eth0 -tttt -c 120 \
  'udp and port 443'
```

Để chứng minh **new TCP** cần SYN không phải retransmit của same tuple; để chứng minh **existing C1** cần match tuple/sequence/connection ID và thời gian trước change. IPv4/IPv6 filters phải tương thích backend/source; đừng capture cả production traffic không giới hạn. Offload/GRO/TSO, dropped capture frames, NAT/sidecar translation và clock skew làm phép suy luận sai nếu chỉ có một điểm.

## 24. Windows và macOS: đừng để phép thử khác app path

### 24.1. Windows PowerShell

```powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
Get-NetTCPConnection -State Established

# Phép đo có tạo DNS query/TCP connection; dùng đích có quyền.
Resolve-DnsName api.lab.test -Type A
Resolve-DnsName api.lab.test -Type AAAA
Test-NetConnection -ComputerName api.lab.test -Port 443 -InformationLevel Detailed
```

`Test-NetConnection` không nhất thiết ép IPv4/IPv6 chỉ vì FQDN có hai records; cần quan sát `RemoteAddress` trong output và thử địa chỉ literal **được cấp phép** để xác nhận transport family khi phù hợp. `Test-NetConnection` kiểm TCP chứ **không thực thi TLS handshake hoặc HTTP request business**. Nếu app chạy sau corporate proxy/VPN per-app/WFP, terminal path có thể khác app.

### 24.2. macOS

```bash
date -u
ifconfig
netstat -rn -f inet
netstat -rn -f inet6
route -n get 198.51.100.20
route -n get -inet6 2001:db8:100::20
scutil --dns
netstat -anv -p tcp
```

Scoped routes, `utun*` interfaces/Network Extension VPN và per-app routing có thể làm terminal route khác process đang lỗi. Nếu mục tiêu là validate một ứng dụng macOS, cần app logs/connection IDs/OS network diagnostics có quyền thay vì suy toàn bộ từ `curl` ở terminal.

## 25. Thời gian đo của `curl` và HTTP semantics: không cộng trùng

```bash
# Một request nhỏ có phép; mỗi process mới thường mở transport riêng.
curl -4 -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'ip=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} status=%{http_code}\n' \
  https://api.lab.test/health
```

Các `time_namelookup`/`time_connect`/`time_appconnect`/`time_starttransfer` thường được đo **cộng dồn từ đầu transfer**. Không cộng bốn giá trị lại rồi gọi đó là total. Ví dụ:

```text
time_namelookup    = 0.050 s
time_connect       = 0.130 s
time_appconnect    = 0.300 s
time_starttransfer = 0.450 s
time_total         = 0.480 s

Approx increments (direct HTTPS, no complicated proxy/retry):
  DNS          ~0.050 s
  TCP          ~0.080 s (0.130 - 0.050)
  TLS          ~0.170 s (0.300 - 0.130)
  TTFB after TLS ~0.150 s (0.450 - 0.300)
  Body         ~0.030 s (0.480 - 0.450)
```

Với proxy, DNS cache, redirects, protocol upgrades, TLS resumption và retries, stage breakdown có thể khác; kiểm `-v`/trace library để biết mốc nào mang nghĩa gì. Tránh `curl --no-keepalive` để ép “new HTTP connection”: option đó liên quan **TCP keepalive probes**, không phải một chứng minh backend connection mới. Đối với multiple requests trong một curl invocation, library có thể reuse; muốn kiểm existing hãy dùng client harness/instrumentation rõ connection ID.

## 26. Flow logs và cloud metrics: quyết định tại một điểm không là end-to-end PASS

| Nguồn | Chứng minh được | Chưa chứng minh |
|---|---|---|
| VPC/VNet network flow log | Observation/action/tuple theo schema/product tại điểm đo | TCP handshake, TLS/HTTP business success |
| Firewall rule log | Rule/decision tại policy boundary nếu log chứa | Packet qua tất cả downstream hops |
| NAT gateway logs/counters | Mapping/port allocation, translations và state (theo product) | Server nhận application request |
| LB access/connection logs | Frontend status, upstream/target, latency/retry/close reason | Backend đã commit nếu không có correlated app log |
| Proxy/mesh access logs | Upstream selected endpoint, reset reason, HTTP status | Client cũ TCP có sống khi proxy retry thành công |
| Backend application logs | Request arrived/processing/outcome theo request ID | Return packet đến caller nếu không có telemetry |
| TCP packet trace hai điểm | SYN/SYN-ACK/RST/ACK và path qua boundary | Không tự cho biết business correctness khi payload encrypted |

Với **IPv6**, lọc log records theo đúng IPv6 addresses/family; với NAT64, log ở client side là IPv6, backend side có thể IPv4 và translation mapping. Log sampling/aggregation, `NODATA`/`SKIPDATA`/filter và ingestion lag phải được ghi rõ; **absence of flow record không tự là deny**. Không dùng một acceptance log ở IPv4 để “PASS IPv6”.

## 27. Thiết kế canary và rollout có khả năng phát hiện regression

### 27.1. Thay đổi nhỏ, đo đủ matrix trước khi mở rộng

```text
Step A:  Baseline  (pre-change, same source+dest as feasible)
Step B:  Change 1 limited canary endpoint/region/policy scope
Step C:  Run IPv4-N, IPv6-N, IPv4-E, IPv6-E as applicable
Step D:  Verify negative security tests (authorized canaries)
Step E:  Monitor p95/p99, RST, TCP errors, retry ratio, backend outcome
Step F:  Expand rollout if all applicable gates PASS
Step G:  Roll back if predefined failure threshold is exceeded
```

Canary source nên có **same routing, identity, proxy policies và workload path** với users thực; nếu cần nhiều access zones, có thể dùng vài canary probes đại diện thay vì một privileged debug Pod. Test GET/health phải kiểm được đúng target sau đổi, không chỉ proxy trả cached 200.

### 27.2. Không trộn các tiêu chí có thể độc lập

| Gate | Ví dụ tiêu chí cụ thể (minh họa) |
|---|---|
| Family correctness | Cả IPv4 và IPv6 theo thiết kế đều đạt business response; không fallback che lỗi |
| Fresh connection | New TCP/QUIC accepted, TLS/mTLS thành công, request p99 trong SLO |
| Existing continuity | Không reset bất thường; reconnect/draining đúng contract |
| Security | Các nguồn bị cấm vẫn deny; TLS verification còn nguyên |
| Operations | NAT/conntrack/connection limits không tiệm cận ngưỡng; không retry storm |
| Data integrity | Không duplicate writes/mất event khi reconnect hoặc retry |
| Observability | Trace/flow logs đủ coverage, client/library backend được xác định |
| Rollback | Rule/route/app config có snapshot và owner, thực hiện được trong change window |

Mục tiêu p99/reconnect time, thời gian monitoring và mức error threshold phải đến từ **SLO/incident baseline/service contract**, không lấy con số chung cho mọi hệ thống.

## 28. Theo dõi sau change: lỗi gián đoạn cần thời gian

Một request thành công ngay sau deployment **không đủ** để xác nhận lỗi idle 15 phút, TTL 30 phút hoặc cert/cache hết hạn theo chu kỳ. Observation window phải bao phủ **ngưỡng mà incident xuất hiện**, với margin cho jitter/retries/connection eviction, và có ít nhất vài chu kỳ hợp lệ nếu ít tốn chi phí.

```text
Original symptom:
  first request after 12–15 min idle fails

Insufficient validation:
  run GET once at t+30s -> 200

More relevant canary:
  t0: old C1 established, last activity timestamp recorded
  t0+15min: authorized request on C1, observe first attempt
  in parallel: fresh C2 from same source; correlate outcome
  repeat with IPv4 and IPv6 if supported
  verify LB/firewall/NAT policy logs, app response and retry count
```

Không gửi “heartbeat test” giữa khoảng rỗi rồi tin đã tái tạo trạng thái idle, vì heartbeat có thể reset timer. Nếu phải đo long-lived session mà có heartbeat bắt buộc của giao thức, ghi rõ nó và xem timer của thiết bị có được reset bởi loại packet đó hay không.

### 28.1. Các chỉ số không nên bỏ qua

- **New connection success rate** và latency phân theo IPv4/IPv6, source zone và backend target.
- **Existing connection reset/close rate**, unexpected GOAWAY, WebSocket/gRPC stream interruptions.
- **Attempts per logical request**, retries/fallbacks và nguyên nhân; HTTP status cuối có thể che first-attempt fail.
- TCP retransmissions/SYN retries/RST/FIN (theo sampling và thực tế).
- TLS handshake failures và peer cert/SNI validity; HTTP/2 vs HTTP/3 negotiated path.
- LB healthy targets, proxy upstream error details, NAT port usage/conntrack capacity và routing anomalies.
- Backend business outcome, data integrity, duplicate event/transaction count.
- Application p50/p95/p99, error rate, saturation/queue, memory/CPU và costs từ prewarming/keepalive.

## 29. Rollback và biên giới thay đổi: không sửa triệu chứng bằng cách bỏ an ninh

### 29.1. Điều kiện rollback có thể đo

Một rollback hợp lý phải có **tín hiệu và phạm vi**: IPv6 fresh failures tăng vượt baseline, gRPC streams cũ đứt ngoài contract, negative-source test bất ngờ PASS truy cập, TCP resets tăng, WAF bị bypass, duplicate writes xuất hiện hoặc backend latency p99 vượt SLO. **An ninh fail** có thể là lý do rollback ngay dù ứng dụng user-facing vẫn 200.

Không chỉ xem “rollback về config cũ” là kết thúc: nếu change đã tạo NAT mapping/state, DNS TTL cache, sessions ở client, connection pools hoặc LB draining, **hoàn nguyên cấu hình không nhất thiết khôi phục toàn bộ runtime state tức thì**. Cần đo lại ma trận và loại trừ side effects sau rollback.

### 29.2. Những thao tác không dùng làm “phép kiểm”

- `conntrack -F` hoặc flush NAT sessions làm đứt toàn bộ flows.
- Mở `0.0.0.0/0`/`::/0` tới backend chỉ vì health check fail.
- Tắt TLS/mTLS hostname/cert verification để ép `200`.
- Xóa AAAA record hoặc disable IPv6 âm thầm thay cho remediation được duyệt.
- Restart/recreate LB/VPN/cloud gateway khi chưa có plan vì có thể xóa bằng chứng và cắt existing sessions.
- Bật HTTP/gRPC/DB write retries vô hạn hoặc bỏ idempotency để “cho pass”.
- Chạy port scan, packet flood, iperf full rate, test load không giới hạn trên production chỉ để kiểm new connection.

### 29.3. Khi chỉ đủ bằng chứng một phần

Nếu không có quyền giữ kết nối tồn tại qua change, ghi “IPv4-E: UNKNOWN (không có test harness duy trì C1)” thay vì PASS. Nếu thiết kế IPv4-only, ghi “IPv6-N/E: N/A (architecture owner xác nhận)”, không viết “IPv6 OK”. Nếu source thử chưa có cùng IPv6 route/policy như users thực, ghi **scope limitation** và đề xuất test ở điểm phù hợp qua owner; không tăng quyền hoặc bypass policy chỉ để làm đủ bảng.



## 30. Sơ đồ quyết định xác minh remediation theo bốn luồng

```mermaid
flowchart TD
  A["Approved change ready for validation"] --> B["Record service contract, exact source, DNS A/AAAA, UTC, baseline"]
  B --> C["Select applicable matrix cells: IPv4-N/E and IPv6-N/E"]
  C --> D{"Is this address family supported?"}
  D -->|"No, owner-confirmed"| E["Mark family N/A with rationale; verify designed translation path"]
  D -->|"Yes"| F["Force correct family; observe actual remote IP, route, policy"]
  F --> G{"Fresh connection proven?"}
  G -->|"No"| H["Find new TCP SYN/QUIC handshake, proxy/connection-pool boundary"]
  G -->|"Yes"| I["Verify TCP or QUIC, TLS/SNI/mTLS, application response"]
  I --> J{"New call PASS by business SLO?"}
  J -->|"No"| K["Capture DNS, route, SYN/RST, TLS, HTTP and server logs"]
  J -->|"Yes"| L["Check existing pre-change C1 or streaming channel if applicable"]
  L --> M{"Existing session behavior meets contract?"}
  M -->|"No"| N["Inspect conntrack/NAT state, draining, idle close, TLS and return path"]
  M -->|"Yes"| O["Check negative security cases and both return paths"]
  H --> K
  K --> P["Record failed cell and evidence, evaluate rollback"]
  N --> P
  O --> Q{"Security and p99/retry/data-integrity gates PASS?"}
  Q -->|"No"| P
  Q -->|"Yes"| R["Monitor for original failure interval and rollback thresholds"]
  E --> O
  R --> S{"Any regression in observation window?"}
  S -->|"Yes"| P
  S -->|"No"| T["Document PASS/N/A/UNKNOWN per cell, release with evidence"]
```

### 30.1. Bốn câu hỏi không được nhảy bước

1. **Đã đi đúng family chưa?** Không kết luận IPv4 hoặc IPv6 chỉ từ một URL/hostname.
2. **Đã kiểm đúng vòng đời chưa?** HTTP request mới không phải TCP connection mới; socket cũ đang truyền dữ liệu không phải socket cũ đã idle.
3. **Đã tới đúng service chưa?** Firewall ACCEPT/TCP connect/TLS success chưa chứng minh business operation/correct backend.
4. **Có an toàn và bền vững không?** Một `200` có thể che retries, cache, bypass auth hay duplicate writes; cần theo dõi đủ ngưỡng incident và negative tests.

## 31. Case study A — IPv4 PASS, IPv6 FAIL bị Happy Eyeballs che

**Tình huống giả lập:** Dịch vụ `api.lab.test` quảng bá A và AAAA, yêu cầu cả hai families. Sau change IPv4 NACL, laptop dual-stack dùng URL mặc định trả HTTP 200. Một số khách hàng IPv6-first vẫn timeout.

```text
DNS A:       198.51.100.20
DNS AAAA:    2001:db8:100::20

Client default request:
  IPv6 connect attempt -> SYN retransmission / timeout
  Happy Eyeballs fallback -> IPv4 TCP+TLS
  User response -> HTTP 200

Forced tests:
  curl -4 -> HTTP 200, remote=198.51.100.20
  curl -6 -> connect timeout, remote=2001:db8:100::20
```

**Điều được chứng minh:** default 200 đi theo **IPv4 fallback**, không chứng minh IPv6. Chỉ khi capture/effective route/firewall counters cho đúng tuple mới định vị chặn ở IPv6. Kiểm AAAA, v6 source prefix/route, SG/NSG/firewall v6 rules, IPv6 listener, ICMPv6 return path và v6 proxy/LB. Không xóa AAAA hoặc bật `::/0` tùy tiện.

**Hậu kiểm:** IPv4-N và IPv6-N gọi đúng hostname/SNI đều đạt business contract; selected remote family được log, retry/fallback rate và p99 không tăng. Nếu IPv6-E áp dụng, kiểm live stream tiếp tục hoặc reconnect theo contract.

## 32. Case study B — IPv6 PASS, IPv4 FAIL do route/NAT44 sau thay đổi

**Tình huống:** Team sửa firewall v6, kiểm default URL thấy `200` và đóng ticket. Nhưng một branch office chỉ có IPv4 không thể truy cập. IPv6 ở cloud đi native tới LB, IPv4 đi NAT gateway A vừa mất route return.

| Đường | Quan sát |
|---|---|
| IPv6 new | TCP+TLS+HTTP 200; route v6 OK |
| IPv4 new | SYN đến LB qua NAT44, SYN-ACK không về đúng NAT state |
| Branch office IPv4-only | Timeout |
| Browser dual-stack | Chọn IPv6, trả 200 |
| Cloud route table | New IPv4 return route qua NAT B thay vì NAT A trong session flow |

**Kết luận có điều kiện:** nếu capture/flow logs và NAT translation chứng minh reply IPv4 không quay lại mapping tại NAT A, đây là **IPv4 asymmetric return/NAT state**. Không “mở IPv6 firewall” thêm để sửa source IPv4-only.

**Hậu kiểm:** branch IPv4-N từ cùng source/route và IPv4-E theo contract, IPv6-N/E không regression; actual source/translated tuples, policy denied controls và TCP/HTTP response khớp.

## 33. Case study C — Existing C1 PASS nhưng new C2 bị chặn sau rule change

**Tình huống:** C1 TCP/443 mở trước firewall tighten rule, vẫn trao đổi data nhờ ESTABLISHED state. Sau change, ứng dụng được phép đáng lẽ mở C2 mới nhưng TCP SYN bị deny vì rule match sai source CIDR.

```text
Before:
  IPv4 C1 established (authorized source 10.20.1.10)

After:
  C1 ACK/data: ESTABLISHED policy path -> accepted
  C2 SYN: NEW policy evaluation -> denied
  Application pool reuses C1 -> HTTP 200
  Fresh canary client -> TCP timeout/refused
```

**Kết luận:** **existing PASS không phải fresh PASS**. Cần matched firewall rule/counters cho C2, route/source IP, stateful semantics theo thiết bị thực; chỉ vì C1 tiếp tục không có nghĩa rule đã đúng.

**Biện pháp:** owner xem rule intended CIDR/port/zone mà không mở rộng vượt least privilege; sau fix kiểm IPv4-N/E, IPv6 nếu áp dụng, negative-source still-denied, và khi existing C1 cuối cùng đóng thì C2 tiếp tục hoạt động.

## 34. Case study D — New C2 PASS nhưng old C1 rớt khi NAT failover

**Tình huống:** HA NAT A→B chuyển đổi egress. New HTTPS C2 dùng B tạo mapping mới và thành công. Existing WebSocket C1 tạo trên A mất state ở B, bị reset/timeout.

```text
Old connection:
  C1 private tuple -> NAT A public translation
  Change: failover A -> B
  NAT B has no mapping for C1 (unless state sync designed)
  Old C1 data: dropped/reset

Fresh connection:
  C2 SYN -> NAT B creates new mapping
  TLS/HTTP/WebSocket handshake -> success
```

**Kết luận:** Fresh success chứng minh đường **mới** đã phục hồi, nhưng session continuity **chưa đạt** nếu kiến trúc hứa seamless failover. Nếu contract cho phép reset, acceptance phải là reconnect trong thời hạn, resume subscription/offset và không duplicate write; không hứa old C1 sống nếu nền tảng không hỗ trợ state synchronization.

**Hậu kiểm:** monitor old/new sessions, NAT mappings, return symmetry, WebSocket reconnect count, lost/doubled events, p99 và rollback; không clear NAT state production để tái hiện.



## 35. Case study E — Rotate certificate: old HTTPS connection OK, new TLS handshake FAIL

**Tình huống:** Edge TLS certificate được rotate. Browser connection C1 tạo trước thay đổi còn sống và HTTP/2 streams mới trên C1 trả 200; một Java client mới tạo C2 nhận `SSLHandshakeException: PKIX path building failed`.

```text
Before rotation:
  C1 TCP+TLS established with old trusted chain

After rotation:
  C1 reused -> no new server certificate handshake -> HTTP 200
  C2 fresh TCP -> TLS handshake presents incomplete/new chain
  Java trust store cannot build chain -> handshake fail
```

**Bằng chứng:** TLS termination point, peer chain và SNI trong fresh handshake; client truststore/JDK/version, certificate validity/SAN, backend/edge cert configuration. `HTTP 200 trên C1` không xác nhận certificate mới. Nếu C2 dùng TLS resumption, phải biết nó có kiểm chain mới hay không, tránh suy một TLS session đã resumed là full cert validation.

**Hậu kiểm:** fresh C2 IPv4-N/IPv6-N đều xác minh hostname, chain và mTLS theo contract; C1/E connection drain/reconnect không gây lỗi bất thường, không dùng `curl -k` hoặc trust-all chỉ để test pass.

## 36. Case study F — DNS đổi sang LB mới nhưng existing connection vẫn đến LB cũ

**Tình huống:** Blue/green traffic chuyển từ edge A sang B bằng A/AAAA update. `dig` ở workstation thấy IP mới, fresh canary dùng B, nhưng gRPC channel cũ vẫn TCP-connected tới A trong nhiều phút.

```text
t0 DNS -> A4/A6       client channel C1 connected to edge A
t1 DNS -> B4/B6       change published
t2 new client C2      resolves/calls edge B -> OK
t3 existing C1        still sends RPC streams to edge A
t4 edge A terminated  C1 receives GOAWAY or RST depending drain
```

**Đừng gọi C1 lỗi chỉ vì vẫn dùng A:** DNS TTL không buộc socket đang kết nối chuyển endpoint. Acceptance cần **old edge drain contract** (in-flight finish/reconnect offset), deadline của RPC, số active channels trước khi decommission và kết quả business. Nếu source IP vẫn đến A sau TTL, kiểm pool reuse vs JVM DNS cache, không lập tức suy cache DNS hỏng.

**Hậu kiểm:** fresh v4/v6 chọn target B theo effective DNS/cache policy; existing sessions ở A hoàn thành hoặc reconnect đúng giới hạn; edge A không bị xóa khi còn in-flight non-idempotent operations.

## 37. Case study G — IPv6 small response PASS nhưng large response treo vì ICMPv6 bị chặn

**Tình huống:** Sau khi bật IPv6, `GET /health` (32 bytes) trả HTTP 200. Tải tệp read-only hợp lệ lớn trên IPv6 bị retransmissions và timeout. IPv4 tải tốt qua route khác.

| Dữ liệu | Diễn giải |
|---|---|
| IPv6 SYN/SYN-ACK/ACK | TCP connectivity cơ bản tốt |
| IPv6 TLS handshake hoàn tất | TLS policy/cert cơ bản đúng |
| Small HTTPS 200 | Đường ứng dụng nhỏ đi được |
| Large IPv6 payload stalls | PMTUD/MSS/ICMPv6 Packet Too Big cần kiểm |
| Router sends Packet Too Big, firewall drops | Bằng chứng cụ thể nếu capture/policy logs xác nhận |

**Kết luận:** phép kiểm tiny health không đủ phủ trường hợp bulk transfer; không quy lỗi DNS hoặc TLS chỉ vì TCP nhỏ OK. Xem actual IPv6 MTU, ICMPv6 type/code cần thiết, tunnel overhead và capture các điểm. Không mở mọi ICMPv6 hay giảm MTU toàn fleet tùy tiện.

**Hậu kiểm:** medium/large payload IPv4/IPv6 theo rate limit đã duyệt, TCP retransmission/timeout giảm, ICMPv6 control messages vẫn đúng security policy, p99 bulk transfer đạt SLO.

## 38. Case study H — Proxy dual-stack frontend, backend IPv4-only: chọn phạm vi PASS đúng

**Tình huống:** LB công bố A và AAAA, proxy nhận clients IPv4/IPv6 nhưng upstream chỉ có IPv4 endpoints. Chủ dự án yêu cầu kiểm **dịch vụ client dual-stack**, không yêu cầu backend phải có listener IPv6.

```text
IPv4 client -- TCP4/TLS --> Dual-stack Proxy -- TCP4 --> Backend
IPv6 client -- TCP6/TLS --> Dual-stack Proxy -- TCP4 --> Backend
```

**Diễn giải:** IPv6-N PASS nghĩa client IPv6 thực kết nối proxy v6, TLS/SNI/HTTP thành công và request tới backend qua TCP4 như thiết kế. Không kiểm `curl -6` trực tiếp tới backend IPv4-only rồi báo FAIL ngoài scope; cũng không nói “backend IPv6 PASS”. Với proxy có connection pool, cùng một request IPv6 frontend có thể dùng **upstream TCP4 existing** nên backend new-connection test là **trục riêng** nếu change liên quan backend route/policy.

**Hậu kiểm:** frontend new/existing IPv4/IPv6, proxy upstream new/existing IPv4, identity propagation/trace ID, route/firewall và negative controls. Nếu proxy vô tình cho public IPv6 vượt WAF, việc trả 200 vẫn là **security regression**.

## 39. Case study I — Existing JDBC session OK, new database connections FAIL sau DB firewall thay đổi

**Tình huống:** Service Java có HikariCP pool 20 physical PostgreSQL TCP connections đã mở; các queries đọc vẫn thành công. Sau policy change, pool thử mở connections mới khi tăng tải thì bị TCP connect timeout vì source Pod subnet mới chưa được allow.

```text
t0: 20 JDBC physical connections C1..C20 established
t1: DB firewall rules changed
t2: Existing queries reuse C1..C20 -> success
t3: Hikari needs C21 -> fresh SYN denied
t4: Additional request callers wait for pool / fail acquisition
```

**Kết luận:** existing query PASS **không** chứng minh new JDBC connection có thể đăng nhập. Phân biệt Hikari `connectionTimeout` (pool lease) với JDBC driver `connectTimeout` (new TCP), xác định selected source IP, DB server accepts, TLS/auth, SQL query. Các lệnh `nc db:5432` từ bastion khác subnet không đủ chứng minh app Pod route.

**Hậu kiểm:** từ canary trong cùng namespace/policy thử new physical connection + read-only `SELECT 1` được phép, existing physical sessions vẫn hoạt động, pool active/pending giảm, không mở DB firewall `0.0.0.0/0`. Không kill pooled DB connections production chỉ để chứng minh fresh path nếu có thể dùng canary riêng.



## 40. Case study J — Kubernetes rollout: new Pod PASS, streaming RPC cũ bị cắt

**Tình huống:** Sau rollout, `/health` ở Pod mới và new gRPC unary RPC đều PASS. Nhưng phiên gRPC server-stream kéo dài trên Pod cũ bị reset trước khi chuyển xong, mất message events.

| Evidence | Kết quả |
|---|---|
| New gRPC unary trên Pod B | OK |
| Old gRPC streaming trên Pod A | `UNAVAILABLE` giữa luồng |
| Pod A timeline | Terminating, grace period thấp hơn stream completion |
| Proxy/mesh logs | Connection draining/GOAWAY hoặc upstream reset |
| Client reconnect | Có, nhưng không resume offset/subscription |
| Business state | Mất message sequence trong một số sessions |

**Kết luận:** rollout đạt **new-connection availability**, nhưng không đạt **existing-stream business continuity**. Muốn remediation hoàn tất cần owner xem Pod lifecycle, readiness, drain timeout và gRPC reconnect/replay/offset contract, không chỉ tăng Kubernetes liveness timeout hoặc giảm maxRetries.

**Hậu kiểm:** canary có streaming session C1 trước rollout và new unary/channel C2 sau rollout, bao gồm v4/v6 nếu dịch vụ dual-stack; kiểm message sequence, resume, duplicate prevention và quota.

## 41. Case study K — Dual-stack Kubernetes Service nhưng Pod listener chỉ bind IPv4

**Tình huống:** Service có IPv4 ClusterIP và IPv6 ClusterIP, DNS trả A/AAAA; app process ở Pod chỉ listen `0.0.0.0:8080` trên IPv4 và không có IPv6 listener theo cấu hình runtime. Một số môi trường CNI/service proxy có thể dịch hoặc forward theo network family, nên kết quả phụ thuộc kiến trúc thực.

```text
Source Pod:
  IPv4 Service address -> request succeeds
  IPv6 Service address -> TCP connect timeout/refused

Service:
  ipFamilies includes IPv4, IPv6

Backend Pod:
  Inspect actual listening sockets / effective service routing
  Do not assume a dual-stack Service automatically gives IPv6 listener
```

**Kết luận:** endpoint published dual-stack không đủ chứng minh backend and policy readiness. Xác định đường kube-proxy/eBPF/CNI, endpoint family và Pod listen socket; nếu proxy chuyển v6→v4 theo thiết kế có thể vẫn hoạt động dù Pod v4-only, nhưng nếu kiến trúc yêu cầu native IPv6 end-to-end thì sẽ FAIL.

**Hậu kiểm:** from actual app Pod, fresh IPv4/IPv6 requests, proxy/target logs, TLS/SNI và stream continuity; không sửa IP family policy của Service khi chưa biết backend support.

## 42. Case study L — IPv6-only user qua DNS64/NAT64: kiểm đúng hành trình

**Tình huống:** Mobile client IPv6-only truy cập `api.lab.test`, backend IPv4-only. DNS64 tổng hợp AAAA từ A, NAT64 gateway chuyển IPv6 client traffic sang IPv4. Team thấy `curl -6` từ một bastion dual-stack không dùng DNS64 fail rồi báo IPv6 “unsupported”.

```text
Client IPv6-only
      |
      | DNS64 synthesized AAAA (prefix is deployment-specific)
      v
IPv6 route -> NAT64 translator
      |
      | IPv4 translated flow to backend
      v
Backend IPv4:198.51.100.20:443
      |
      | Reply -> NAT64 reverse mapping
      v
IPv6 client receives HTTPS response
```

**Kết luận:** phép thử phải xuất phát từ **source IPv6-only với DNS64/NAT64 thực**; backend không nhất thiết có IPv6 listener. Kiểm DNS64 response, v6 route, translation mapping, v4 backend reply và return path, TLS hostname/cert unchanged. Một bastion với IPv6 route nhưng không có DNS64/NAT64 có **test path khác**, không đủ bác bỏ design.

**Hậu kiểm:** IPv6 client-new và existing session qua translator theo yêu cầu; IPv4 users vẫn truy cập được, không expose backend ngoài policy, NAT64 state/port capacity và application errors được theo dõi.

## 43. Case study M — HTTP/3 QUIC connection migration, đo nhầm new vs existing

**Tình huống:** Client mobile dùng HTTP/3, đổi từ Wi-Fi sang mạng di động trong phiên. UDP source tuple thay, QUIC Connection ID vẫn đại diện cùng logical connection nhờ path migration (nếu implementation/support phù hợp). Nhóm kiểm tra thấy source port mới và kết luận “new connection PASS”, nhưng stream đang phát bị gián đoạn.

**Bằng chứng cần:** QUIC Connection ID/connection lifecycle/qlog có phép, path challenge/response, actual UDP/443 tuples, migration support và app-level stream offset. New UDP 5-tuple **không nhất thiết** là new QUIC connection; HTTP/3 GET success sau fallback sang TCP/H2 cũng không chứng minh QUIC path đã sửa.

**Hậu kiểm:** đúng trường hợp architecture có HTTP/3, phân biệt new QUIC handshake, existing logical QUIC migration và HTTP/2 fallback, IPv4/IPv6 UDP paths; kiểm dữ liệu stream đúng và không double-send writes. Không ép mọi client disable QUIC chỉ để làm dashboard xanh.

## 44. Case study N — Retry che first-attempt reset trên connection tồn tại

**Tình huống:** Java OkHttp gửi một GET sau idle 12 phút. Attempt #1 dùng stale C1, gặp reset; thư viện tự mở C2 và trả HTTP 200. Dashboard tổng báo 100% success, nhưng p99 tăng và LB RST tăng.

```text
Logical GET /catalog:
  Attempt 1 C1 old pooled TCP -> connection reset
  Attempt 2 C2 new TCP+TLS   -> HTTP 200
  UI: success, total=950ms

Metrics:
  HTTP final error rate = 0%
  attempts/logical call > 1
  connection reset rate high
  tail latency increased
```

**Kết luận:** new C2 PASS, nhưng existing C1 **không đạt** yêu cầu “không fail trên reuse” (nếu contract áp dụng). Retry thành công làm triệu chứng ẩn, không loại root cause stale pool/LB/firewall state. Cần EventListener, connection IDs, LB idle logs và một phép sau-idle có kiểm soát.

**Hậu kiểm:** xác nhận no stale reuse hoặc reconnect được thiết kế, latency p99 và attempts ratio giảm; không áp retry tương tự lên POST/payment nếu chưa có idempotency key.

## 45. Case study O — HTTP 200 nhưng negative-source IPv6 được phép ngoài ý muốn

**Tình huống:** Team sửa ingress IPv6 rule vì user reports timeout. Sau change, IPv6 GET từ nguồn hợp lệ PASS. Nhưng rule được thêm quá rộng, cho phép cả nguồn guest/canary-denied truy cập endpoint nội bộ trên `[::]:443`; IPv4 policy vẫn giới hạn đúng.

| Test | Kết quả | Trạng thái mong đợi |
|---|---|---|
| Authorized IPv4 user | 200 | PASS |
| Authorized IPv6 user | 200 | PASS |
| Denied IPv4 canary | Denied | PASS security |
| Denied IPv6 canary | **200** | **FAIL security** |
| TLS certificate | Valid | Không đủ thay thế AuthZ/NetworkPolicy |

**Kết luận:** remediation **FAIL** vì mở rộng quyền truy cập ngoài chủ đích. Không coi 2/2 valid-user 200 là success khi denied-source v6 được nhận. Owner cần kiểm v6 CIDR, rule precedence, source identity, proxy bypass, WAF/AuthZ và effective policy; rollback ngay nếu ngưỡng security đã định bị vi phạm.

**Hậu kiểm:** positive **và negative** v4/v6 đúng permission; mọi test deny chỉ ở canary/identity được phép để tránh tự tạo unauthorized scanning. Ghi matched rule/log và giới hạn coverage.



## 46. Ba mươi ngộ nhận dễ khiến bản sửa bị xác nhận sai

1. **“Một GET 200 chứng minh IPv4 và IPv6 đều tốt.”** Client có thể fallback sang một family.
2. **“Có AAAA record nghĩa backend hỗ trợ IPv6 native.”** Có proxy dual-stack hoặc DNS64/NAT64.
3. **“Không có AAAA thì IPv6 luôn FAIL.”** Nếu dịch vụ IPv4-only theo contract, đó có thể là N/A; DNS64 có thể tạo synthetic AAAA.
4. **“curl -4 PASS nghĩa mọi IPv4 client được phép.”** Chỉ đúng source/proxy/route/target đã thử.
5. **“curl -6 PASS nghĩa HTTP/3 cũng tốt.”** HTTPS của curl có thể dùng TCP/HTTP1.1 hoặc H2; QUIC UDP/443 cần test riêng.
6. **“Hệ thống có default route IPv6 nghĩa route tới đích đúng.”** Cần selected source, next hop, ND, firewall và return.
7. **“Ping IPv6 OK đủ kiểm TCP/TLS/HTTP.”** ICMPv6 echo khác TCP listener và ứng dụng.
8. **“Chặn hết ICMPv6 cho an toàn, TCP vẫn tốt.”** ND/RA/Packet Too Big cần policy đúng để mạng hoạt động.
9. **“Một TCP SYN-ACK chứng minh TLS đã thành công.”** Chỉ chứng minh handshake TCP đến point đã đo.
10. **“Một TLS handshake thành công chứng minh URL nghiệp vụ OK.”** Còn SNI/Host, AuthZ, HTTP/DB state, business response.
11. **“HTTP 200 từ CDN luôn tới backend thật.”** Có thể được cache/gateway trả.
12. **“Một HTTP request mới luôn là một TCP connection mới.”** HTTP/1.1 keep-alive, H2, gRPC và pools có reuse.
13. **“Một TCP source port mới luôn là QUIC connection mới.”** QUIC connection migration có thể thay UDP tuple.
14. **“Cùng Java HttpClient object nghĩa dùng cùng TCP socket.”** Pool có eviction/reconnect; cần event/connection ID.
15. **“`curl --no-keepalive` ép HTTP connection mới.”** Nó chủ yếu tác động TCP keepalive, không thay thế chứng cứ physical connection.
16. **“Kết nối đã ESTABLISHED nghĩa NAT/firewall state chắc còn.”** Middlebox có thể quên state.
17. **“C1 established PASS chứng minh firewall rule mới allow new SYN.”** C1 có state cũ, C2 có thể bị deny.
18. **“C2 connect PASS chứng minh WebSocket C1 không rớt khi failover.”** Existing-state/stream continuity là kiểm thử khác.
19. **“Stateful firewall đều re-evaluate policy changes giống nhau.”** Vendor/product/version/config có semantics khác.
20. **“NAT64 backend không có IPv6 listener nên dịch vụ IPv6 FAIL.”** Client IPv6-to-IPv4 translation có thể là thiết kế.
21. **“Thay DNS là mọi pooled connection lập tức dùng IP mới.”** C1 còn TCP-connected tới endpoint cũ.
22. **“Rotate cert và C1 HTTPS 200 nghĩa cert mới đúng.”** C1 có thể không handshake cert mới.
23. **“TCP mới luôn làm full TLS handshake lấy cert mới.”** TLS resumption/tickets/PSK có thể đổi behavior.
24. **“LB frontend IPv6 thì LB backend cũng IPv6.”** Proxy có hai chân, backend có thể IPv4.
25. **“Backend Pod Ready nghĩa gRPC stream cũ luôn được drain an toàn.”** Readiness không tự cung cấp replay/offset/draining contract.
26. **“Small /health PASS nghĩa MTU/large-body transfer PASS.”** PMTUD, ICMPv6 PTB và MSS có thể chỉ lỗi payload lớn.
27. **“Không thấy flow log là packet bị deny.”** Logging scope/filter/sampling/ingestion có thể thiếu.
28. **“Retry thành công nghĩa first attempt không lỗi.”** Hidden retry làm tăng p99 và tạo double-write risks.
29. **“Sửa bằng cách mở `::/0` hoặc bỏ TLS verify vẫn là PASS.”** Vi phạm security gate, không phải remediation hợp lệ.
30. **“Rollback cấu hình là trạng thái traffic tự lập tức trở về cũ.”** DNS cache, NAT state, pooled sessions và draining còn tồn tại.

**Điểm mấu chốt:** report kết quả **theo từng ô matrix, từng source và từng network boundary**. Một ô PASS không được tự chép sang ô khác. Những khoảng trống telemetry phải ghi **UNKNOWN**, không suy thành PASS.

## 47. Hai mươi lăm bài luyện tập có đáp án

**Bài 1.** Dịch vụ yêu cầu dual-stack, client GET mặc định trả 200. Đã đủ PASS IPv4-N và IPv6-N chưa?

*Đáp án:* Chưa. Client có thể chỉ dùng IPv4 hoặc IPv6 (Happy Eyeballs/fallback); cần ép và ghi actual remote IP cho từng family, cùng TLS/HTTP outcome.

**Bài 2.** IPv6 không nằm trong kiến trúc được owner xác nhận, service chỉ IPv4. Hai ô IPv6 nên ghi FAIL hay N/A?

*Đáp án:* Ghi **N/A có lý do** và xác nhận từ architecture owner, không ghi PASS. Nếu có yêu cầu truy cập từ IPv6-only qua NAT64/proxy, vẫn phải kiểm đường translation đã thiết kế.

**Bài 3.** Ở IPv4-N, `curl -4` có code 200 nhưng `remote_ip` là corporate proxy. Đã chứng minh origin IPv4 TCP trực tiếp chưa?

*Đáp án:* Chưa. Curl có thể nối proxy IPv4, proxy kết nối origin bằng IP/family khác. Cần proxy CONNECT/upstream logs và origin request ID.

**Bài 4.** `--resolve api.lab.test:443:198.51.100.20` làm phép thử nào không còn kiểm bình thường?

*Đáp án:* Override DNS mapping cho endpoint đó. Nó hữu ích để ép một target trong lab, giữ URL hostname/SNI, nhưng **không chứng minh DNS A/AAAA/caching đang đúng**.

**Bài 5.** IPv6-N connect fail `Network is unreachable` trước SYN. Có được quy blame firewall đích không?

*Đáp án:* Không có cơ sở. Kiểm source IPv6 address, route table/next hop, VPN policy/VRF và selected source trước; packet chưa ra network path đích.

**Bài 6.** TCP IPv6 handshake và TLS OK, health body 32 bytes OK, tải tệp lớn treo. Khả năng cần ưu tiên đo?

*Đáp án:* PMTUD/ICMPv6 Packet Too Big/MSS/tunnel overhead hoặc application streaming/backpressure, cùng captures đa điểm. Health nhỏ không đủ kiểm large transfer.

**Bài 7.** Existing TCP C1 mở trước firewall change vẫn truyền data nhưng fresh C2 SYN bị deny. Mâu thuẫn?

*Đáp án:* Không. Stateful established tracking có thể cho phép C1, trong khi new flow C2 phải match rule mới và bị chặn.

**Bài 8.** Sau NAT failover A→B, fresh C2 thành công, WebSocket C1 bị rớt. Có phải change đạt yêu cầu “seamless session preservation”?

*Đáp án:* Không. Nếu contract yêu cầu old sessions liên tục, E FAIL. Nếu contract chỉ hứa reconnect/resume, phải đo thời gian, mất/double events; chỉ có N PASS chưa đủ.

**Bài 9.** Frontend IPv6 client→proxy tốt, proxy→backend IPv4, backend không có IPv6 listener. Có thể IPv6-N client PASS không?

*Đáp án:* Có, nếu architecture hỗ trợ IPv6 edge và proxy chuyển tiếp v4 đúng, TLS/HTTP business response hợp lệ. Nhưng không gọi backend native IPv6 PASS.

**Bài 10.** Chạy hai GET riêng biệt bằng cùng process có chứng minh TCP connection đã reuse không?

*Đáp án:* Chưa. Client có thể mở C2, redirect hoặc qua proxy. Cần event/connection ID/5-tuple+sequence/TLS handshake để xác nhận physical reuse.

**Bài 11.** Một HTTP/2 RPC mới đi trên channel cũ có tính là new TCP connection test không?

*Đáp án:* Không. Đó là **new stream/logical RPC trên existing TCP channel**; muốn N phải kiểm new transport handshake.

**Bài 12.** Client UDP/QUIC đổi source port khi network migration. Có đủ nói new QUIC connection không?

*Đáp án:* Không. QUIC Connection ID/path migration có thể duy trì cùng logical connection; cần QUIC logs/handshake/connection IDs.

**Bài 13.** TLS certificate rotation diễn ra khi C1 đã thiết lập, C1 GET 200. Đã chứng minh C2 có cert chain mới đúng chưa?

*Đáp án:* Chưa. C1 không cần handshake cert mới; cần fresh TLS validation với đúng SNI, truststore, cert chain và chú ý session resumption.




**Bài 14.** DNS đã đổi từ edge A sang B. Client C1 vẫn gửi requests tới A sau DNS TTL. Có nhất thiết là DNS resolver hỏng?

*Đáp án:* Không. C1 vẫn có pooled TCP connection tới IP cũ và không cần resolve lại. Phải tách reuse với DNS cache stale; kiểm new C2 remote IP và old-edge drain.

**Bài 15.** Kubernetes rollout: Pod B mới nhận GET 200, gRPC stream cũ trên Pod A mất event. Matrix có thể PASS toàn bộ không?

*Đáp án:* Không. N đã PASS cho đường đo, E continuity/data integrity FAIL nếu stream cần duy trì hoặc resume không mất events. Kiểm drain/GOAWAY/replay offsets.

**Bài 16.** JDBC Hikari pool có 20 physical sessions cũ đang query OK, nhưng new C21 TCP connect bị policy chặn. Có thể chỉ dựa vào `SELECT 1` trên pooled C1 để đóng incident?

*Đáp án:* Không. Phải kiểm new physical JDBC TCP/TLS/auth từ đúng app source và existing session theo contract.

**Bài 17.** IPv6-only client dùng DNS64 và NAT64 tới IPv4 server. Có cần backend native IPv6 listener để IPv6 client PASS?

*Đáp án:* Không, nếu translation path là kiến trúc được duyệt. Kiểm DNS64 AAAA, IPv6 client route, NAT64 mapping, IPv4 backend reply và HTTPS business response.

**Bài 18.** Source subnet guest không được phép đã test IPv4 bị deny, còn IPv6 guest nhận HTTP 200 sau change. Về remediation nên báo gì?

*Đáp án:* **FAIL security**, owner cần điều tra IPv6 effective rule/zone/identity/WAF; không đóng ticket dù legitimate v4/v6 users 200. Rollback theo security gate.

**Bài 19.** Một proxy trả cached `200` cho `/health`, backend database vẫn không reachable. Phép test có đủ kiểm business path?

*Đáp án:* Không. Cần một read-only operation có dependency backend theo contract, request ID và server logs, không chỉ TCP/edge cached response.

**Bài 20.** `time_namelookup=0.05`, `time_connect=0.13`, `time_appconnect=0.30`, `time_starttransfer=0.45`, `time_total=0.48`. Được cộng các mốc thành 1.41s không?

*Đáp án:* Không; chúng là cumulative durations. Total vẫn ~0.48s. TCP increment ~0.08s, TLS increment ~0.17s và phần từ TLS tới first byte ~0.15s (nếu là direct HTTPS path đơn giản).

**Bài 21.** Firewall flow log ghi ACCEPT cho IPv6-N nhưng client không nhận SYN-ACK. Đã đủ ghi IPv6-N PASS không?

*Đáp án:* Chưa. ACCEPT ở một observation point chưa chứng minh return path, TCP handshake, TLS và app. Kiểm captures đa điểm, policy chiều trả, source/dest IPv6 và selected target.

**Bài 22.** Incident cũ chỉ xuất hiện sau 15 phút idle. Team kiểm 30 giây sau change và được HTTP 200. Có nên đóng ticket không?

*Đáp án:* Chưa. Cần test idle longer than incident threshold (không gửi heartbeat làm reset timer), old C1/new C2 và v4/v6 khi áp dụng, theo dõi nhiều lần có đủ coverage.

**Bài 23.** Một test TCP từ laptop workstation tốt nhưng production Java Pod vẫn lỗi. Những biến nào có thể khác?

*Đáp án:* Source subnet/policy/namespace/route/VPN/proxy, DNS resolver/cache, IP family/backend selection, Java pool, TLS truststore/mTLS identity và timing/connection state. Phải đo từ source thật hoặc canary tương đương.

**Bài 24.** Một thay đổi đã rollback về rule cũ. Có chắc các TCP connections, DNS cache và NAT mappings cũng trở về trạng thái trước change?

*Đáp án:* Không. Runtime state/connection pools/DNS TTL/NAT mapping, route convergence và LB draining có thể còn. Phải đo lại matrix và business outcomes sau rollback.

**Bài 25.** Dịch vụ cố ý IPv4-only, không có long-lived operations; test fresh IPv4 đầy đủ và negative canary PASS, không test existing/IPv6. Có được đánh bốn ô PASS?

*Đáp án:* Không. Ghi IPv4-N PASS; IPv4-E N/A nếu owner xác nhận workload/transport không cần kiểm existing; IPv6-N/E N/A vì service contract IPv4-only. Có thể đóng remediation **theo scope và bằng chứng**, không tô xanh các ô N/A.

### 47.1. Bài tổng hợp: vì sao 3/4 ô PASS vẫn không đủ?

```text
Change: tighten firewall source CIDR on dual-stack API.
IPv4-N PASS:       authorized Pod C2 opens TCP4+TLS, HTTP 200
IPv4-E PASS:       pre-change TCP4 C1 continues requests
IPv6-E PASS:       pre-change TCP6 C3 continues requests
IPv6-N FAIL:       authorized Pod fresh SYN6 denied by wrong v6 CIDR rule
Security negative: denied source remains blocked on v4/v6
```

*Hỏi:* Có thể report success sau change không và phải điều tra gì?

*Đáp án:* **Không**, vì IPv6-N là ô **áp dụng** và FAIL. Existing IPv6 C3 có thể tiếp tục nhờ stateful established path; new C4 phải match effective IPv6 ingress rule. Đọc selected IPv6 source prefix, matched rule ID, firewall/state tracking và route/ND/return path, sau đó owner sửa **hẹp**. Không mở `::/0` hoặc tắt AAAA để che. Hậu kiểm cả 4 ô, negative canaries và monitoring window.

### 47.2. Bài tổng hợp: fresh pass nhưng business fail

Một payment API qua L7 proxy có IPv4-N/IPv6-N TCP+TLS thành công. Sau LB failover, old HTTP/2 channel bị ngắt; client retry POST và tạo hai khoản thanh toán. Matrix new TCP có thể PASS; kết quả remediation cuối cùng thế nào?

*Đáp án:* **FAIL về business integrity**. Existing channel chưa đạt contract reconnect an toàn và request POST không idempotent được phát lại. Cần idempotency key ổn định, unique constraint/reconciliation, proxy/client retry ownership, gRPC/HTTP2 draining và telemetry theo attempt/request ID. Không chỉ tăng timeout hoặc báo “TLS success”.


## 48. Mẫu biên bản xác minh remediation và quyết định release

Mẫu dưới đây là **tình huống giả lập**, không phải dữ liệu lấy từ hệ thống của một khách hàng hay cloud account thật. Nó minh họa cách diễn giải **ô kiểm thử và mức chắc chắn**, bao gồm security regressions và những phần chưa quan sát.

### 48.1. Tình huống giả lập: sửa rule cho dịch vụ HTTPS dual-stack

| Trường | Bằng chứng ví dụ |
|---|---|
| Incident ID | `INC-NET-VALIDATE-005` |
| Change ID/owner | `CHG-20261208-005` / Network + App + Security |
| Thời gian UTC | `2026-12-08T03:00:00Z` – `04:10:00Z` |
| Business SLO | GET read-only order status thành công, p99 dưới ngưỡng được owner phê duyệt |
| Source chính | Pod `orders-a`, namespace `checkout`, route và egress policy xác minh |
| Đích | `https://api.lab.test:443/orders/status` (endpoint giả lập) |
| DNS A | `198.51.100.20` (địa chỉ tài liệu) |
| DNS AAAA | `2001:db8:100::20` (địa chỉ tài liệu) |
| Proxy/LB | HTTPS dual-stack frontend; backend TCP/IPv4 |
| Transport | Client TCP/TLS HTTP/2; proxy upstream TCP/IPv4 |
| Change scope | Sửa IPv6 source CIDR của rule ingress và return policy cho các nguồn hợp lệ |
| Baseline lỗi | Authorized IPv6 fresh SYN timeout; IPv4 OK |
| IPv4-N | PASS, new TCP/TLS, HTTP 200; remote IP đúng |
| IPv4-E | PASS, cùng connection C1 trước/sau change; no reset |
| IPv6-N | PASS, new TCP6/TLS, HTTP 200; matched allow rule hẹp |
| IPv6-E | PASS, same long-lived channel C3; ongoing data và drain đúng contract |
| Return path | TCP SYN-ACK/reply cùng conntrack state hai chiều; không route bất đối xứng |
| Application | Correlated request ID, business status đúng, không proxy-cache-only response |
| Negative v4 | PASS, canary identity/source bị deny theo policy |
| Negative v6 | PASS, canary v6 nguồn không được phép vẫn deny |
| TLS/mTLS | Cert SAN/SNI/trust/identity đúng; không bypass verify |
| Data integrity | Không duplicate writes/lost events; read-only probe |
| Metrics | Fresh connect errors/p99/attempts/logical call ở cả families trong SLO |
| Observation | Bao phủ khoảng rỗi/rollout tương ứng incident, capture coverage ghi đủ |
| Giới hạn | Chưa kiểm mọi ISP/OS; tập nguồn đại diện được owner phê duyệt |
| Quyết định | Release sau khi đủ gates và security signoff |
| Rollback | Rule snapshot, revert approver và post-rollback revalidation plan |

Dù một bản sửa có đủ bốn ô, nó vẫn cần kiểm **policy âm tính, data integrity, route/return path và đủ thời gian phát hiện lỗi cũ**. “PASS matrix” là điều kiện cần trong phạm vi support, không phải lời hứa mọi mạng Internet đều đạt 100% uptime.

### 48.2. Template ma trận kèm evidence refs

```text
INCIDENT_ID:
CHANGE_ID:
OWNER / SECURITY_REVIEW:
UTC_BASELINE_WINDOW:
UTC_POST_CHANGE_WINDOW:
SOURCE / VPC-VNET / NAMESPACE / VPN:
DESTINATION_FQDN:
DNS_VIEW (A, AAAA, TTL, DNS64 if relevant):
SUPPORTED_FAMILIES:
TRANSPORTS: TCP/TLS/HTTP1/H2/gRPC/QUIC/JDBC/etc.
BACKEND/PROXY_BOUNDARY:
APPLICATION_OPERATION (safe test):

MATRIX:
  IPv4-N: PASS|FAIL|N/A|UNKNOWN
    remote IP/source tuple, SYN/QUIC handshake, TLS, app outcome:
    evidence URL/trace/PCAP:
  IPv4-E: PASS|FAIL|N/A|UNKNOWN
    pre-change connection ID, continuity or reconnect contract:
    evidence:
  IPv6-N: PASS|FAIL|N/A|UNKNOWN
    v6 route/source/ICMPv6, new handshake, TLS/app:
    evidence:
  IPv6-E: PASS|FAIL|N/A|UNKNOWN
    old v6 stream/socket ID, drain/continuity:
    evidence:

SOURCE_NEGATIVE_CONTROLS:
TLS_SECURITY_VALIDATION:
NAT/CONNTRACK/RETURN_PATH:
APPLICATION_STATUS / NO_DUPLICATE_WRITE:
RETRIES_PER_LOGICAL_CALL:
P95 / P99 / ERROR_RATE:
OBSERVABILITY_COVERAGE_AND_LIMITS:
DECISION: RELEASE | ROLLBACK | HOLD
SIGNOFF / TIMESTAMP:
ROLLBACK_TRIGGER / ACTION:
```

Khi không có đủ quyền để thử IPv6-E, **không** điền PASS; điền UNKNOWN và mô tả tác động quyết định release. Có thể chấp nhận một UNKNOWN nếu owner đã đánh giá rủi ro và phạm vi rõ, nhưng không thể **đánh tráo không biết thành kết quả kiểm chứng**.

### 48.3. Câu kết luận được dữ liệu hỗ trợ

> Trong cửa sổ `03:00–04:10Z`, thay đổi `CHG-20261208-005` sửa rule IPv6 ingress cho nguồn `orders-a`. Kiểm tra từ cùng namespace/identity cho thấy **IPv4-N và IPv6-N** đều mở TCP mới, hoàn thành TLS với SNI/hostname hợp lệ và nhận business response đúng; trace ghi selected remote IP theo từng family. Hai kết nối HTTP/2 **C1 (IPv4)** và **C3 (IPv6)** được mở trước change, vẫn truyền thông điệp được phép sau thay đổi, không có reset ngoài drain policy trong cửa sổ quan sát. Canary source bị cấm vẫn bị deny trên cả IPv4/IPv6. Error rate, retries/logical request và p99 được đo trong khoảng dài hơn thời điểm lỗi trước đó và nằm trong mức phê duyệt. **Kết luận trong phạm vi thử:** remediation đã đạt các tiêu chí mạng, ứng dụng và bảo mật đã xác định, với giới hạn chưa phủ tất cả ISP/OS.

### 48.4. Câu kết luận khi mới chỉ có curl mặc định PASS

> Một lần gọi HTTPS mặc định từ laptop trả `200 OK` sau thay đổi. Chưa xác minh actual remote IP family, chưa có đo connection mới/cũ theo cùng physical socket, chưa có negative-source test và chưa theo dõi đủ khoảng thời gian sự cố. **Chưa đủ bằng chứng** để xác nhận bản sửa giải quyết lỗi IPv4, IPv6 và kết nối tồn tại. Cần chia phép thử theo bốn ô áp dụng, đo TLS/app/server outcome và security controls trước khi hoàn tất change.

### 48.5. Giao chứng cứ nhưng giữ bí mật

Bản báo cáo nên lưu **link có phân quyền đến trace/log/capture** và redacted tuple/hostname khi cần; không gửi private IP inventory, bearer tokens, credentials, DB rows, cert private keys, raw packet payload hoặc customer information lên kênh công cộng. Capture, JFR/thread dump, WAF/flow logs có thể chứa dữ liệu cá nhân. Ghi retention, người được phép đọc và policy bảo mật liên quan.

## 49. Checklist cuối bài và kết luận

- [ ] Đã xác định **business symptom**, root-cause hypothesis, source/dest, protocol, event UTC và change ID.
- [ ] Đã kiểm **supported families** theo architecture; đánh dấu N/A thay vì tự gắn PASS cho phần không hỗ trợ.
- [ ] Đã lập matrix **IPv4-N / IPv4-E / IPv6-N / IPv6-E**, phân biệt UNKNOWN với N/A.
- [ ] Đã có baseline hoặc ghi rõ baseline unavailable, có known-good đối chứng phù hợp.
- [ ] Đã kiểm DNS A/AAAA, DNS64 nếu có, TTL/view/resolver và selected remote IP của **client thật**.
- [ ] Không để Happy Eyeballs/fallback che lỗi một family khi chạy một GET mặc định.
- [ ] Đã kiểm source IPv4/IPv6 address, routing FIB, next hop, return path và VPN/proxy policy.
- [ ] Với IPv6, đã kiểm Neighbor Discovery, Router Advertisement/route, ICMPv6 Packet Too Big theo đường và policy phù hợp.
- [ ] Với IPv4, đã kiểm SYN/SYN-ACK/RST, NAT mapping, route và firewall source/return tương ứng.
- [ ] Đã ép v4/v6 bằng client test khi phù hợp, xác nhận **actual remote IP** thay vì suy từ URL.
- [ ] Không dùng `--resolve` làm bằng chứng split DNS bình thường vì nó override câu trả lời DNS của request đó.
- [ ] Không dùng `curl -k`, trust-all TLS hay bypass mTLS để làm một ô PASS.
- [ ] Đã kiểm TLS SNI/SAN/chain/client identity, HTTP Host/ALPN, proxy termination và backend route.
- [ ] Đã có thử **new physical TCP/QUIC connection**, không nhầm new HTTP request với new socket.
- [ ] Đã xác minh **existing physical connection/stream** cùng ID qua change khi contract yêu cầu.
- [ ] Đã phân biệt existing active với existing idle, biết TCP/HTTP2 keepalive có thể làm thay đổi idle timers.
- [ ] Khi đổi firewall, đã kiểm cả **NEW** và **ESTABLISHED** state path theo semantics sản phẩm thực.
- [ ] Khi đổi NAT/route, đã kiểm original/translated tuple, conntrack capacity, return symmetry và failover.
- [ ] Khi đổi LB/proxy, đã kiểm frontend và backend connections **riêng**, target health và draining.
- [ ] Khi rotate cert, đã thử fresh TLS và hiểu TLS session resumption, không chỉ nhìn HTTPS 200 từ C1.
- [ ] Khi đổi DNS, đã kiểm fresh target IP và cách drain/reconnect các connection tới old target.
- [ ] Với HTTP/2/gRPC/WebSocket, đã đo stream continuity/GOAWAY/resume và business message integrity.
- [ ] Với QUIC/HTTP3, đã phân biệt UDP connection migration với TCP handshake và protocol fallback.
- [ ] Với JDBC, đã tách borrowed pooled connection với new physical JDBC connection và SQL transaction outcome.
- [ ] Với Kubernetes/mesh, đã kiểm Pod/EndpointSlice/CNI policy/sidecar identity, target và old Pod draining.
- [ ] Không coi một tiny `/health` 200 là đủ cho lớn payload/PMTUD; kiểm workload được duyệt tương đương.
- [ ] Đã kiểm *positive* từ nguồn hợp lệ **và** *negative* từ canary/identity bị deny được phép.
- [ ] Không mở `0.0.0.0/0`/`::/0` hay tắt IPv6/TLS chỉ vì một family test fail.
- [ ] Đã đối chiếu **request ID/trace/attempt** với backend, không coi flow log ACCEPT hoặc TCP connect là business PASS.
- [ ] Đã đo p50/p95/p99, first-attempt failures, retries, RST/GOAWAY, conntrack/NAT/LB capacity và backend saturation.
- [ ] Monitoring window đã bao phủ thời gian rỗi, TTL, drain hoặc chu kỳ từng khiến incident xuất hiện.
- [ ] Đã đánh giá retry có thể tạo double-writes; operation ghi chỉ retry theo idempotency/reconciliation policy.
- [ ] Có thresholds, owner/approver, rollback có thử và kế hoạch kiểm lại runtime state sau rollback.
- [ ] Kết luận viết rõ **đã chứng minh, chưa biết, các ô N/A/UNKNOWN và giới hạn coverage**.
- [ ] Chỉ đóng incident khi **network, ứng dụng, continuity, security và SLO** đều đạt theo scope được phê duyệt.

### Ghi nhớ cuối bài

**“Đã sửa” không tương đương “một request thành công”.** Đối với dịch vụ dual-stack, phải tách **IPv4 và IPv6** để fallback không che lỗi; đối với dịch vụ có connection pooling, streaming hoặc firewall/NAT state, phải tách **kết nối mới và kết nối đang tồn tại**. Một phiên cũ có thể tiếp tục nhờ conntrack state dù SYN mới bị chặn; một SYN mới có thể đi qua NAT sau failover nhưng stream cũ mất state. Cùng hostname có thể dùng CDN, proxy, TLS termination và backend family khác nhau.

Quy trình xác minh đáng tin là **chốt kiến trúc/contract → thu baseline → lập ma trận IPv4/IPv6 × new/existing với N/A/UNKNOWN trung thực → kiểm DNS, route, TCP/QUIC, TLS và business outcome từ đúng source → ghép log/capture nhiều điểm và đường trả → kiểm negative security cases → quan sát đủ chu kỳ sự cố → quyết định release/rollback có bằng chứng**. Không thay route, firewall, NAT, retry hoặc chứng thư theo phỏng đoán để đổi một ô FAIL thành PASS trên giấy.

