# Đối chiếu lỗi IPv6 với cơ chế chuyển sang IPv4 của máy khách

Một dịch vụ `https://api.lab.example/health` trả về hai bản ghi DNS: `A = 198.51.100.25` và `AAAA = 2001:db8:42::25`. Từ cùng một Pod, `curl -4` trả HTTP 200 sau khoảng 80 ms; `curl -6` báo `Network is unreachable` hoặc timeout; còn `curl` thông thường đôi lúc trả HTTP 200 nhưng chậm 300–1000 ms. Người vận hành thấy “HTTP vẫn 200” nên đánh dấu mạng khỏe. Người khác nhìn log AAAA rồi kết luận “ứng dụng đã dùng IPv6”. Cả hai kết luận đều có thể sai: HTTP client có thể **thử IPv6 rồi chuyển sang IPv4**, trong khi một ứng dụng khác chỉ thử IPv6 hoặc đợi timeout lâu hơn, gây lỗi thật cho một nhóm người dùng.

Chính xác cần trả lời: *Tên máy trả những địa chỉ nào? Client đã thực sự thử địa chỉ nào theo thứ tự/timing nào? IPv6 thất bại ở DNS, route, TCP, TLS hay HTTP? IPv4 được bắt đầu lúc nào và có thành công không? Client có bắt buộc dùng proxy, connection pool, HTTP/3 hoặc cơ chế chọn địa chỉ riêng không?* Một phép `curl -4` PASS chứng minh **đường IPv4 trong phép thử đó** hoạt động, không chứng minh IPv6 khỏe; một request cuối HTTP 200 cũng không xóa lỗi attempt IPv6 ban đầu.

Bài học thuộc chương **Thực hành tổng hợp**, module `NETWORK_TROUBLESHOOTING`. Module này rèn cách phân tích triệu chứng và phạm vi ảnh hưởng rồi kiểm tra DNS, IP, routing, TCP, TLS và HTTP bằng lệnh đo, packet capture và log để cô lập nguyên nhân thay vì đổi cấu hình theo phỏng đoán. Bài này kết nối các lớp đó trong **một ca thực hành dual-stack thực tế**, với mô hình *Happy Eyeballs* (thử kết nối có phối hợp giữa IPv6/IPv4), fallback khác nhau theo client và các hạn chế bảo mật khi cố định address family.

> **An toàn và phạm vi:** Tất cả IP `198.51.100.0/24`, `203.0.113.0/24` và IPv6 `2001:db8::/32` là địa chỉ tài liệu; hostname `api.lab.example` dùng trong bài là giả định. Không dùng các giá trị này để kết luận một dịch vụ thật đang hoạt động. Chỉ chạy probes với đích, tài khoản, nguồn mạng, số lượng request và khung thời gian được phép. Không bypass corporate proxy, tắt TLS certificate verification (`-k`/`--insecure`), mở firewall đại trà, vô hiệu IPv6 toàn node/fleet, thay DNS, route/NetworkPolicy, bật full-payload capture hoặc làm failover production để thử. Logs/captures có thể lộ topology, credentials, tokens hoặc dữ liệu người dùng; dùng read-only metadata, giới hạn packet/time và redaction. Những thay đổi cấu hình phải có owner, change plan, rollback và hậu kiểm.

---

## 1. Mục tiêu sau bài học

Hoàn thành bài này, người học có thể:

1. Phân biệt **có AAAA record**, **máy có IPv6 interface**, **có route IPv6**, **TCP IPv6 kết nối được** và **HTTPS qua IPv6 thành công**.
2. Giải thích khác biệt giữa sắp xếp địa chỉ DNS/OS (gợi ý RFC 6724), chiến lược kết nối client (Happy Eyeballs và các biến thể) và hành vi retry ứng dụng.
3. Phân biệt fallback tuần tự IPv6→IPv4 với hai kết nối cạnh tranh có độ trễ khởi chạy (*connection racing*), không giả định mọi clients dùng một thuật toán.
4. Đối chiếu A/AAAA, source address selection, routing table, firewall/NetworkPolicy và actual TCP SYN/SYN-ACK của từng address family.
5. Giải thích HTTP 200 sau fallback không chứng minh IPv6 khỏe và một timeout IPv6 chưa chắc làm request cuối thất bại.
6. Hiểu vì sao `curl -4/-6`, trình duyệt, Java, Go, Node.js, Python, gRPC và các thư viện HTTP khác nhau có thể cho kết quả khác.
7. Tách tác động của HTTP forward proxy, SOCKS, service mesh, VPN, NAT64/DNS64, tunnel và IPv6/IPv4 edge khác nhau.
8. Xác minh TLS SNI, hostname/certificate SAN, truststore và HTTP Host vẫn đúng khi ghim một IP để kiểm thử.
9. Nhận diện lỗi IPv6 route absent, firewall drop, TCP RST, TLS cert khác, HTTP upstream lỗi, PMTU/ICMPv6 Packet Too Big và QUIC fallback.
10. Đọc packet capture và event timestamps để ghép attempt IPv6, attempt IPv4 và response cuối mà không nhầm một retry với một request mới.
11. Xây ma trận phép thử nguồn/đích/giao thức, lập giả thuyết có khả năng bác bỏ, giữ nguyên security boundary và khả năng rollback.
12. Đưa ra kết luận có giới hạn bằng chứng, đề xuất hậu kiểm và regression detector theo cả hai họ địa chỉ.

## 2. Tình huống thực hành chuẩn và sơ đồ mạng

Giả sử kiến trúc được cho phép có các thành phần:

```text
                 DNS resolver
                     |
                     |  api.lab.example
                     |  A    = 198.51.100.25
                     |  AAAA = 2001:db8:42::25
                     v
      Client Pod in zone-west (dual-stack name)
              10.42.1.27 / maybe IPv6
                   |
                   | OS route selection / egress policy
          +--------+-------------------------+
          |                                  |
       IPv4 TCP                             IPv6 TCP
  src 10.42.1.27:ephem                src [v6-client]:ephem
  dst 198.51.100.25:443              dst [2001:db8:42::25]:443
          |                                  |
     IPv4 gateway / NAT                  IPv6 gateway / ACL
          |                                  |
       Edge A                             Edge B
          +----------------+-----------------+
                           |
                    TLS (SNI, SAN)
                           |
                       HTTP /health
```

Đây là sơ đồ *logic*, không bảo đảm mọi Pod có global IPv6 hoặc hai IP dẫn tới hai edge khác nhau. Một Pod có DNS AAAA vẫn có thể chỉ có IPv4 egress. Một forward proxy có thể khiến hai nhánh ở **máy khách** đều đi tới proxy, còn proxy mới quyết định IPv4/IPv6 tới origin. Cần vẽ topology **quan sát được** trước khi suy luận.

### 2.1. Dữ liệu đầu bài (giả định)

| Nguồn | Kết quả | Tín hiệu |
|---|---|---|
| DNS A | `198.51.100.25` | Có ứng viên IPv4 |
| DNS AAAA | `2001:db8:42::25` | Có ứng viên IPv6 |
| `curl -4`, cùng Pod, direct được phép | HTTP 200, ~80 ms | Đường IPv4 end-to-end hoạt động |
| `curl -6`, cùng Pod, direct được phép | Connect timeout hoặc network unreachable | Đường IPv6 chưa hoạt động, cần xác định tầng |
| Curl không ép family | Có lần HTTP 200 ~350 ms | Có thể IPv6 thất bại rồi IPv4 thành công, hoặc nguyên nhân khác |
| Java application | Một số request ~3 s hoặc timeout | Client behavior/connection pool khác; chưa biết |
| Client→proxy | Chưa rõ | Không được bỏ qua proxy decision |

Không khẳng định cơ chế fallback từ bảng đơn giản này. Chỉ kết luận sau khi có actual connection attempts, timing và remote IP:port.

## 3. Năm tầng cần phân biệt khi nói “IPv6 lỗi”

| Tầng | Chứng cứ tối thiểu | Kết luận được | Chưa chứng minh |
|---|---|---|---|
| DNS | AAAA returned / DNS error | Resolver thấy/không thấy địa chỉ | IPv6 có route hoặc app đã chọn |
| Local interface/route | IPv6 local addr, route lookup | Kernel có đường ứng viên | Firewall, return route hay dịch vụ sống |
| TCP/UDP transport | SYN/SYN-ACK/RST hoặc QUIC transport telemetry | Một flow tới IP:port cụ thể | TLS trust và HTTP |
| TLS/identity | SNI, cert chain, handshake outcome | Một peer TLS được xác minh | Business HTTP handler |
| HTTP/application | Status, body/contract, request ID | Endpoint/app đáp ứng theo contract | Những family/path khác hoạt động |

Ví dụ: DNS AAAA đúng, IPv6 TCP connect PASS, nhưng leaf certificate trên IPv6 edge thiếu `api.lab.example` trong SAN → lỗi **TLS configuration ở IPv6 endpoint**, không phải IPv6 route. Cùng lúc IPv4 full HTTPS PASS. Điều tra cần giữ đúng tầng và một failure signature cụ thể.

## 4. Thuật ngữ chính xác: address selection, fallback, Happy Eyeballs

- **Dual-stack name:** FQDN có cả A và AAAA, không bảo đảm từng client có IPv4/IPv6 connectivity.
- **Address-family selection:** logic chọn thứ tự/ưu tiên địa chỉ IPv4 và IPv6 trước hoặc trong lúc connect.
- **Fallback tuần tự:** client thử địa chỉ thứ nhất, chờ lỗi/timeout rồi thử địa chỉ kế tiếp. Tổng thời gian có thể lớn nếu timeout thứ nhất dài.
- **Happy Eyeballs:** họ thuật toán kết nối giúp giảm độ trễ khi một family/địa chỉ hoạt động kém bằng cách thử các candidates theo lịch có phối hợp hoặc cạnh tranh; RFC 6555 là tiền thân, RFC 8305 mô tả bản v2. **Triển khai/tham số thực tế khác nhau theo client/version**.
- **Connection racing:** các attempts có thể chồng lấn; một TCP connection thành công được chọn, attempt còn lại bị hủy hoặc bỏ qua.
- **Application retry:** một request logical có thể thử lại sau khi HTTP/TLS/connect fail, có thể trên IP/proxy khác; không đồng nhất với TCP family racing trong cùng connect.
- **Connection reuse/pool:** HTTP requests sau có thể dùng socket/TLS connection cũ, **không thực hiện DNS, TCP SYN hay family selection mới**.
- **Degraded IPv6 masked by fallback:** cuối cùng HTTP PASS nhờ IPv4, nhưng IPv6 route/TCP/TLS vẫn lỗi và một client khác có thể fail.
- **Address candidate ≠ socket attempt:** DNS và `getaddrinfo` có thể trả danh sách dài, nhưng client không nhất thiết thử tất cả.

### 4.1. Không có “công tắc Happy Eyeballs” dùng chung mọi ứng dụng

Trình duyệt, curl/libcurl, Java APIs, Netty, Node.js, Go dialer, OS networking frameworks và gRPC transport có thuật toán, timeout, cache và fallback khác nhau. Có client chạy IPv4 trước; có client IPv6 trước; có client thử song song; có client yêu cầu explicit IPv6 only và không fallback. Xác định **process/client library/version/config** của request đang lỗi thay vì suy từ một `curl` trên cùng host.

## 5. DNS A/AAAA là dữ liệu đầu vào, không phải kết quả kết nối

Ví dụ:

```bash
# Read-only DNS queries. Thay hostname bằng endpoint được phép.
dig +time=2 +tries=1 A api.lab.example
dig +time=2 +tries=1 AAAA api.lab.example

# Lấy địa chỉ theo OS resolver stack tại nơi chạy nếu có lệnh.
getent ahostsv4 api.lab.example
getent ahostsv6 api.lab.example
```

Các câu hỏi phải trả lời:

1. Response từ resolver nào? Cùng namespace/source với app không?
2. Search domain, split-horizon/private DNS, DNS64 và cache có làm câu trả lời khác?
3. TTL và thời điểm lấy mẫu nào? Có negative caching/records stale không?
4. Trả một hay nhiều A và AAAA? Thứ tự có thay theo truy vấn/load balancing?
5. Có DNSSEC/validation error, SERVFAIL, timeout, NXDOMAIN hay chỉ không có AAAA?
6. Có forward proxy hoặc SOCKS remote DNS khiến app không trực tiếp resolve hostname origin?
7. App có connection pool/custom DNS resolver hoặc hardcoded IP không?

**Lưu ý:** `dig` thường truy vấn DNS theo thiết kế riêng; `getent` tham chiếu OS NSS/`getaddrinfo`, có thể lọc theo AI_ADDRCONFIG và môi trường IPv6 interface. `InetAddress` của Java hoặc client native transport lại có cache/behavior khác. Do đó `dig AAAA` trả record không chứng minh JVM đã nhận/ưu tiên nó.

### 5.1. AAAA hiện diện không có nghĩa IPv6 sẵn sàng

Kể cả khi tên máy trả AAAA, máy nguồn có thể không có IPv6 global/ULA source phù hợp, không có route, neighbor discovery sai, firewall chặn ICMPv6/443, dịch vụ ở IPv6 edge không listen, hoặc TLS hostname mismatch. Hãy phân tầng theo bước 3 trước khi sửa DNS record hoặc toàn bộ IPv6 configuration.

## 6. RFC 6724 và chính sách sắp xếp địa chỉ

RFC 6724 đưa ra quy tắc lựa chọn source/destination IPv6/IPv4 qua policy table, scope, label, precedence, địa chỉ nguồn phù hợp và các điều kiện khác. Trên một số OS, `getaddrinfo` có thể sắp xếp kết quả theo chính sách này hoặc biến thể tương ứng; trên hệ thống khác client library có resolver/sorting độc lập.

**Ba loại quyết định không được trộn:**

1. **DNS answer order**: resolver trả RRsets có thứ tự được hiển thị.
2. **Address candidate order**: OS/client sau sắp xếp cho các ứng viên kết nối.
3. **Actual connection selection**: HTTP client thử TCP/UDP tới địa chỉ nào, trong lịch nào, và chọn socket nào khi thành công.

Một AAAA xuất hiện đầu ở `dig` không chứng minh TCP SYN IPv6 được gửi đầu, hoặc rằng request cuối dùng IPv6. Source address selection cũng quan trọng: route lookup có thể có next hop nhưng không có source IPv6 phù hợp theo policy.

### 6.1. Không sửa policy table ở production để “chứng minh giả thuyết”

Các hệ thống có cơ chế cấu hình ưu tiên IPv4/IPv6 (ví dụ OS address-selection policies hoặc JVM flags), nhưng thay đổi có thể tác động DNS, DB, service mesh, VPN và mọi ứng dụng trên host. Trước khi đề xuất, ghi OS/JDK/client version, policy hiện hành, actual socket trace, rollback và regression trên cả hai family. Không dùng thay policy toàn fleet như biện pháp xử lý mặc định cho một endpoint hỏng.

## 7. Happy Eyeballs không đơn thuần “IPv6 timeout rồi IPv4”

Một mô hình giản lược của cơ chế connection racing:

```text
t=0 ms       Resolve candidates: AAAA v6, A v4
t=10 ms      Start IPv6 TCP connect attempt [2001:db8:42::25]:443
t=260 ms     IPv6 not yet connected; start IPv4 attempt 198.51.100.25:443
t=300 ms     IPv4 SYN/SYN-ACK complete; choose IPv4 connection
t=302 ms     Cancel/ignore losing IPv6 candidate according to client
t=360 ms     TLS verified; HTTP request begins
t=390 ms     HTTP 200 received
```

Các mốc **chỉ để giảng dạy**, không phải delay mặc định bắt buộc của RFC/client. Một số triển khai Happy Eyeballs dùng lịch candidate, connection attempt delay, DNS resolution delays, race window hoặc policy khác. Một client khác có thể nối IPv4 ngay sau khi IPv6 trả lỗi nhanh; có client chờ vài giây; có client không dùng Happy Eyeballs.

### 7.1. Connection timeout và family delay là hai tham số khác nhau

- **Fallback/racing delay:** khoảng trước khi khởi chạy attempt khác family trong một số thuật toán.
- **Per-attempt TCP connect timeout:** một attempt riêng đợi SYN/SYN-ACK hoặc lỗi bao lâu.
- **Overall client connect/request deadline:** thời gian cho toàn quá trình (DNS, attempts, TLS, HTTP) theo thư viện.
- **App retry backoff:** khoảng đợi trước request attempt mới sau khi kết nối/response lỗi.

Một connect timeout 5 giây **không** đồng nghĩa client phải đợi 5 giây mới thử IPv4; Happy Eyeballs có thể cho IPv4 bắt đầu khi IPv6 còn pending. Ngược lại, client tuần tự có thể đợi hết timeout IPv6 rồi mới thử IPv4.

## 8. Ba timeline có cùng kết quả HTTP 200 nhưng ý nghĩa khác

**Kịch bản A — chỉ có IPv4 được thử:**

```text
t=0    DNS client has v4 candidate, chooses IPv4
t=40   IPv4 TCP connected
t=90   HTTPS response 200
No evidence of IPv6 attempt in request.
```

**Kịch bản B — IPv6 lỗi nhanh, IPv4 fallback:**

```text
t=0    IPv6 connect attempted
t=4    OS returns ENETUNREACH for v6
t=6    IPv4 connect attempted
t=50   IPv4 established
t=105  HTTPS response 200
IPv6 broken, but small user impact in this attempt.
```

**Kịch bản C — IPv6 blackhole, IPv4 started later:**

```text
t=0    IPv6 SYN sent; no SYN-ACK
t=250  IPv4 connect started while v6 pending
t=290  IPv4 established
t=350  HTTPS response 200
IPv6 broken with visible ~250 ms selection penalty.
```

**Lời giải:** Cả ba trả HTTP 200, nhưng chỉ B/C có bằng chứng attempted IPv6, và C cho thấy chi phí chọn family. Nếu một client chỉ log overall HTTP 200 hoặc `time_total`, không thể tự phân biệt ba kịch bản. Phải có per-connect attempts, selected remote IP và timestamps/packet events.

## 9. Khi nào có thể gọi đó là “fallback thành công”?

Một kết luận đúng cần ít nhất:

1. Cùng một logical operation (request ID/attempt ID) có cả candidate IPv6 và IPv4.
2. Có bằng chứng **client đã thực sự bắt đầu** attempt IPv6 (connect event/TCP SYN hoặc lỗi connect).
3. Attempt IPv6 không thành công trong điều kiện đã đo; biết loại lỗi.
4. Client bắt đầu IPv4 và socket cuối đã chọn/được dùng là IPv4.
5. TLS/HTTP trên IPv4 hoàn tất theo contract, không phải chỉ TCP ACK.
6. Chênh thời gian được đo trên một clock monotonic/đúng timestamps, không trừ hai hosts chưa sync.
7. Proxy/retry/connection reuse không làm lệch vai trò v4/v6 hoặc identity của request.

Nếu chỉ có `curl -6 FAIL` và `curl -4 PASS` trong **hai lệnh độc lập**, được phép nói “IPv6 path fail, IPv4 path pass trong hai phép thử”; chưa chứng minh **client production tự fallback**.

## 10. Chuẩn bị sổ quan sát trước khi chạy lệnh

Mẫu ghi cho mỗi phép đo:

| Trường | Ví dụ |
|---|---|
| UTC time, timezone/clock source | `2026-12-08T03:00:00Z`, client wall UTC |
| Environment/source | `cluster-demo` / Pod UID / container / AZ |
| Process/client library | `curl 8.x / Java HTTP client version được quan sát` |
| Target logical | `https://api.lab.example/health` |
| Resolver | OS DNS server, records A/AAAA, TTL |
| Proxy | DIRECT / HTTP proxy / SOCKS / sidecar / UNKNOWN |
| Source socket | IP:ephemeral port, IPv4/IPv6 |
| Attempt destination | Actual remote IP:port, family, timestamp |
| Failure | ENETUNREACH / timeout / refused / TLS alert / HTTP status |
| Selected connection | IPv4/IPv6 socket được client dùng |
| TLS+HTTP | SNI, verify status, result/body contract |
| Correlation | request ID, trace ID, connection ID / 5-tuple |
| Coverage | packet drops, offload, retries, sample count |
| Constraints | Permission, rate limit, secrets excluded |

Phân biệt **request-level duration** với **connect attempt duration**. Một logical request có thể tạo nhiều TCP attempts hoặc một retry sau HTTP lỗi; không cộng trùng số attempt thành số user failures.

## 11. Chuẩn xác định “cùng môi trường”

Một đối chứng chỉ có giá trị nếu những khác biệt ngoài yếu tố cần test được kiểm soát:

- Cùng Pod/network namespace, source subnet/egress identity và node/AZ nếu có thể.
- Cùng proxy configuration và security policy; không chuyển từ proxy sang direct tùy tiện.
- Cùng hostname/SNI, port, HTTP method và authentication/test tenant.
- Cùng resolver view và thời gian đủ gần để cache/route không đổi ngoài ý muốn.
- Cùng IPv4/IPv6 candidate set, client version/config và timeout budget.
- Cùng release/backend/edge selection hoặc ghi rõ khi khác.
- Cùng connection reuse state: new TCP/TLS vs warm connection.
- Cùng output classification: DNS, route, connect, TLS, HTTP và overall.
- Số lần thử và rate limit vừa đủ; không gây quá tải dịch vụ.

Nếu chạy `curl` trên node host còn Java app trong Pod với NetworkPolicy riêng, hai phép thử **không tương đương**. Nếu áp `-4` làm curl qua proxy IPv4 còn Java origin direct IPv6, càng không thể gọi đó là phép đối chứng cùng path.

## 12. Đọc địa chỉ local, source và route riêng từng họ

Các lệnh Linux quan sát, trên **đúng namespace**:

```bash
# Interface addresses: loopback/link-local/ULA/global.
ip -br addr
ip -4 addr show
ip -6 addr show

# IPv4 and IPv6 route tables/rules.
ip -4 route show
ip -6 route show
ip -4 rule show
ip -6 rule show

# Route lookup tới IP mục tiêu tài liệu trong môi trường lab.
ip -4 route get 198.51.100.25
ip -6 route get 2001:db8:42::25
```

**Cách đọc:**

- Không có `ip -6 route` phù hợp, `ip -6 route get` trả lỗi → có thể thất bại cục bộ trước khi gửi SYN.
- Có IPv6 link-local `fe80::/10` không chứng minh đi được tới global IPv6 destination; link-local còn cần interface scope.
- Có default route v6 không chứng minh firewall, neighbor discovery hoặc destination reachable; cần TCP/packet evidence.
- Có nhiều source addresses, route policy/VRF có thể chọn source không phù hợp hoặc path bất đối xứng.
- Kernel route snapshot sau incident không phục dựng chính xác path lịch sử.
- Lệnh trong network namespace khác app có thể trả route khác.

Không chỉnh `sysctl`, router advertisement, `ip -6 route add` hoặc disable IPv6 trên production khi chưa có owner/change approval.

## 13. TCP, TLS và HTTP: ba phép đo tách biệt

### 13.1. TCP connect IPv6 không là HTTPS pass

```bash
# TCP probe tới endpoint v6 được phép; cú pháp nc tùy implementation.
nc -6 -vz -w 3 2001:db8:42::25 443

# IPv4 counterpart.
nc -4 -vz -w 3 198.51.100.25 443
```

`nc -6` hoặc `nc -4` có thể không được hỗ trợ trên mọi bản nc; xác nhận version/help. TCP PASS chỉ nói listener/route tới IP:port có kết nối; chưa kiểm tra certificate/SNI hay business HTTP.

### 13.2. HTTPS với hostname, cùng TLS security policy

```bash
# Hai phép thử tạo HTTPS traffic; chỉ chạy endpoint được phê duyệt.
curl -4 --verbose --connect-timeout 5 --max-time 15 \
  'https://api.lab.example/health'

curl -6 --verbose --connect-timeout 5 --max-time 15 \
  'https://api.lab.example/health'
```

Lệnh `-4/-6` kiểm soát family của địa chỉ **curl kết nối** theo khả năng tool. Với **explicit HTTP proxy**, đó có thể là family của proxy hostname, không phải origin: cần đọc remote socket/CONNECT/proxy logs. Không dùng `--noproxy '*'` để bypass proxy bắt buộc hoặc tắt TLS validation nhằm có PASS.

### 13.3. HTTP result phải định nghĩa contract

Một TCP connection và TLS verify thành công vẫn có thể nhận HTTP 401/403/502/503, redirect hoặc body không đúng. Chọn endpoint GET/HEAD **theo hợp đồng của service**, không tự dùng HEAD cho endpoint chỉ hỗ trợ GET hoặc gọi business write API có side effect. Khi cần xác minh nguyên nhân, ghi response source (proxy/CDN/backend) và request ID, không chỉ status cuối.

## 14. Curl time measurements: đọc các mốc tích lũy

Ví dụ cho endpoint được phép:

```bash
curl --silent --show-error --output /dev/null \
  --connect-timeout 5 --max-time 15 \
  --write-out 'ip=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first=%{time_starttransfer} total=%{time_total} code=%{http_code}\n' \
  'https://api.lab.example/health'
```

Các thời gian `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, `time_total` trong curl thường là **mốc tương đối/tích lũy** từ start của transfer, không phải các duration độc lập để cộng. Để tách pha trong trường hợp connection mới trực tiếp đơn giản, lấy chênh các mốc liên tiếp và ghi giả định.

Ví dụ:

```text
ip=198.51.100.25
dns=0.010 tcp=0.315 tls=0.365 first=0.420 total=0.455 code=200

DNS approx:            10 ms
Until TCP connect:    315 ms from transfer start
TCP phase gross:      315-10=305 ms (may include family racing)
TLS incremental:      365-315=50 ms
TLS ready->first:     420-365=55 ms
Body drain:           455-420=35 ms
```

Không coi toàn bộ 305 ms là IPv6 loss penalty nếu chưa chứng minh IPv6 attempt/timing. Proxy, DNS cache, connection reuse và client connection policy có thể đổi phép phân rã.

## 15. Quan sát thứ tự connect attempts của curl mà không suy từ HTTP status

Trong môi trường lab hoặc endpoint đã cấp quyền, có thể dùng log thời điểm của curl để so DNS/trying/connect events:

```bash
# Tránh verbose khi URL, headers, cookies hoặc proxy auth có bí mật.
# Chỉ dùng với endpoint health không cần authorization.
curl --verbose --trace-time \
  --connect-timeout 5 --max-time 15 \
  --output /dev/null \
  'https://api.lab.example/health'
```

Cần đọc những dòng tương đương `Trying [2001:db8:42::25]:443...`, `Trying 198.51.100.25:443...`, `Connected to...` và HTTP result, tùy curl/libcurl version. Nhiều phiên bản sẽ ghi thời điểm attempts khác nhau; không dựa vào câu chữ cố định của một bản. Với TLS, `--verbose` có thể in thông tin cấu trúc kết nối và request headers; tránh dùng khi app gửi bearer token/cookie. Không bật `--trace` toàn bộ trên production để lấy payload.

### 15.1. Đọc thứ tự tương đối, không tưởng tượng gói đã ra dây

Dòng `Trying IPv6` thường phản ánh client bắt đầu thử connection tới candidate; không phải timestamp chắc chắn NIC đã phát SYN. Nếu kernel trả `ENETUNREACH` cục bộ, sẽ không có TCP SYN trên wire. Kết hợp client connect event với capture ở đúng interface hoặc OS socket trace, và ghi latency/timestamp source.

### 15.2. Một thành công IPv4 có thể không chứa thất bại IPv6

Ví dụ curl client thấy hai DNS candidates nhưng chọn IPv4 trước vì RFC 6724/source address policy, rồi kết nối thành công và không cần thử IPv6. Khi đó nói “IPv4 fallback đã sửa IPv6 timeout” là sai: **không có IPv6 attempt trong flow**. Đừng suy từ bản ghi AAAA hay hỗ trợ Happy Eyeballs của client.

## 16. Ghim IP mà vẫn giữ HTTPS hostname, SNI và Host

Muốn so hai destination IP của **cùng hostname** mà không vô hiệu TLS validation:

```bash
# Ví dụ IPv4 edge, direct path chỉ khi được cho phép.
curl --resolve 'api.lab.example:443:198.51.100.25' \
  --connect-timeout 5 --max-time 15 \
  'https://api.lab.example/health'

# Ví dụ IPv6 edge; cú pháp địa chỉ bracketed tùy phiên bản curl.
curl --resolve 'api.lab.example:443:[2001:db8:42::25]' \
  --connect-timeout 5 --max-time 15 \
  'https://api.lab.example/health'
```

Với direct HTTPS, URL hostname vẫn chi phối SNI, Host và hostname verification; `--resolve` định nghĩa mapping địa chỉ ở curl cho host:port. Với explicit HTTP forward proxy, **proxy có thể tự DNS/CONNECT tới origin**, nên mapping ở máy khách có thể không ép origin edge. Kiểm tra actual socket và proxy logs; không dùng `--noproxy` để vi phạm policy.

### 16.1. Không thử hostname bằng URL IP rồi bỏ verify

`https://[2001:db8:42::25]/health` dùng IPv6 literal trong URI. Certificate thường cấp cho hostname `api.lab.example`, không có IP literal trong SAN, dẫn đến verify fail dù server đúng. Dùng URL hostname cùng cơ chế ghi đè địa chỉ đã được hỗ trợ, hoặc kiểm tra TLS với `-servername` và hostname verification; **không** dùng `curl -k` để làm sai khác family biến mất.

## 17. Tác động của lựa chọn tham số Happy Eyeballs ở curl

Một số phiên bản libcurl hỗ trợ tùy chọn như `--happy-eyeballs-timeout-ms` để điều chỉnh độ trễ khởi chạy kết nối khác family trong đường resolver/connection hỗ trợ:

```bash
# Ví dụ staging đã được phê duyệt; xác minh trước phiên bản curl.
curl --help all | grep -i happy
curl --happy-eyeballs-timeout-ms 250 \
  --connect-timeout 5 --max-time 15 \
  'https://api.lab.example/health'
```

**Không** mặc định mọi phiên bản có cùng default, semantics hoặc cách áp dụng khi có proxy/QUIC; đọc `curl --version` và tài liệu phiên bản triển khai trước khi giải thích. Đổi delay có thể che lỗi IPv6 bằng cách ưu tiên IPv4 sớm hơn nhưng không sửa IPv6 route, listener hay TLS. Chỉ thử trên staging/experiment được phê duyệt, giữ baseline/duration, không tăng/giảm cờ trên toàn production để “chẩn đoán”.

### 17.1. Một công cụ có thể kiểm soát family nhưng không kiểm soát thuật toán trong app khác

`curl -4`, `curl -6` và `--happy-eyeballs-timeout-ms` kiểm soát behavior của **curl**, không thay cách Java `HttpClient`, Apache HttpClient, OkHttp, Chromium, Go `net.Dialer` hoặc gRPC tạo socket. Các kết quả là phép thử đối chứng, không phải trực tiếp số đo production app.

## 18. Explicit HTTP proxy thay đổi nơi client kết nối

Khi HTTPS bắt buộc dùng forward proxy:

```text
Logical URL: https://api.lab.example:443/health

Client -> proxy.corp.example:3128   (TCP v4 or v6 to PROXY)
          |
          | HTTP CONNECT api.lab.example:443
          v
Proxy -> 198.51.100.25:443 OR [2001:db8:42::25]:443
         origin DNS/address selection may happen at proxy
          |
          v
      Origin TLS (SNI api.lab.example) -> HTTP
```

Một `curl -6` PASS có thể chỉ nói “client nối IPv6 tới **proxy**”, còn proxy nối origin bằng IPv4. `curl -4` FAIL có thể vì proxy chỉ có AAAA, dù origin IPv4 khỏe. Ghi **hai legs** riêng.

| Điểm cần đo | Leg client→proxy | Leg proxy→origin |
|---|---|---|
| DNS | Proxy FQDN A/AAAA tại client | Origin resolution theo proxy policy |
| Family | Actual TCP socket tới proxy | Actual TCP socket tới origin |
| TCP | Proxy port reachability | Origin TCP/edge reachability |
| TLS | Có thể TLS tới proxy trong HTTPS proxy deployments | Origin TLS bên trong CONNECT, hoặc TLS terminate theo thiết kế |
| HTTP status | CONNECT response (407/403/200) | Origin HTTP status sau tunnel |
| Logs | Client/proxy access | Proxy egress/upstream/edge |

`CONNECT 200` không phải origin HTTP 200. Một `407 Proxy Authentication Required` thường xảy ra trước origin; không suy TLS cert origin lỗi từ proxy 407. Không bỏ proxy bắt buộc hoặc in `Proxy-Authorization` trong nhật ký khi kiểm tra.

### 18.1. Transparent proxy/service mesh cũng có thể đổi đường

Với Envoy sidecar, iptables/eBPF redirection, service mesh hoặc cloud egress gateway, ứng dụng tưởng dùng remote origin IP nhưng OS actual path có thể đi local listener/proxy trước. Ghi namespace, socket IP/port, proxy downstream/upstream logs, source-after-NAT và selected family tại từng leg. Nếu app callback trả HTTP 200 nhờ proxy fallback IPv4, không khẳng định ứng dụng gốc đã triển khai Happy Eyeballs.

## 19. SOCKS, remote DNS và IPv4/IPv6 semantics

SOCKS4/5 khác HTTP CONNECT. Client có thể gửi hostname để proxy resolve (*remote DNS*) hoặc tự resolve IP rồi yêu cầu proxy kết nối. Behavior phụ thuộc SOCKS version/API/client config.

- Client DNS AAAA không xuất hiện có thể vì proxy resolve origin.
- Một `UnknownHostException` xảy ra trước SOCKS handshake nếu thư viện resolve local.
- Client socket family có thể là IPv4 tới SOCKS proxy, nhưng proxy→origin là IPv6.
- Trường hợp proxy có IPv6 route hỏng và client có v6 route tốt cần kiểm tra đúng nơi lỗi.
- Một SOCKS connection established chưa chứng minh TLS/HTTP origin đã PASS.

Không đồng nhất SOCKS proxy, forward HTTP proxy, transparent egress mesh và application retries.

## 20. TCP IPv6 thành công nhưng HTTPS IPv6 thất bại

Giả sử:

```text
Client -> [2001:db8:42::25]:443
IPv6 SYN, SYN-ACK, ACK = PASS
TLS ClientHello with SNI api.lab.example sent
Peer certificate SAN = api-v6.lab.example only
TLS hostname verification = FAIL
IPv4 endpoint 198.51.100.25:443 cert SAN includes api.lab.example
IPv4 HTTPS = PASS
```

Root cause thuộc **TLS configuration của IPv6-facing edge**, không phải IPv6 routing. Happy Eyeballs ở lớp TCP có thể đã chọn IPv6 thành công; một số HTTP clients **không tự thử lại IPv4 sau TLS certificate validation error** vì đây là lỗi bảo mật/ngữ nghĩa, không phải kết nối TCP bất khả dụng. Không giả định “có Happy Eyeballs thì mọi lỗi TLS v6 tự fallback v4”.

### 20.1. SNI, SAN và CA là một tập điều kiện

Nếu kiểm thử qua IP literal không gửi SNI đúng, edge có thể trình default cert, tạo false diagnosis. Kiểm tra bằng:

```bash
# TLS handshake mới tới đúng IPv6 endpoint với SNI và hostname verify.
openssl s_client \
  -connect '[2001:db8:42::25]:443' \
  -servername api.lab.example \
  -verify_hostname api.lab.example \
  -verify_return_error </dev/null
```

Cú pháp `s_client -connect` cho IPv6 bracketed có thể khác theo OpenSSL build/version; nếu tool không hỗ trợ, dùng hostname address binding/other approved tool. OpenSSL truststore trên máy test có thể khác JVM/browser; không kết luận mọi clients sẽ pass/fail giống OpenSSL.

## 21. HTTP/2/gRPC connection reuse có thể che IPv6 hiện đang lỗi

Một gRPC channel đã mở TCP/TLS qua IPv4 từ 09:00 có thể xử lý hàng nghìn streams đến 10:00 mà không lookup DNS mới; HTTP request at 10:02 vẫn PASS, dù IPv6 route vừa hỏng. Ngược lại, fresh connection từ pod mới sẽ thực hiện DNS/IPv6 attempt và gặp delay.

```text
09:00  Pod A creates HTTPS/H2 connection via IPv4 -> PASS
09:30  IPv6 route to edge B breaks
10:00  Pod A reuses IPv4 connection -> HTTP/gRPC PASS
10:01  Pod B opens new connection -> tries IPv6 -> stalls -> IPv4 PASS
10:02  Client C is IPv6-only -> FAIL
```

**Phép thử:** so fresh vs pooled connections, connection age/remote IP, clients/Pod revisions, callback/attempt timings; không kill pools hoặc rollout restart production để tạo mẫu. Một `ss -tnp` snapshot của connection đang mở không tự chỉ ra từng HTTP/2 stream hoặc logical RPC, cần trace/gRPC request IDs.

### 21.1. gRPC status và TCP success không tương đương

HTTP/2 transport HTTP 200 có thể kèm `grpc-status` lỗi trong trailers; stream có thể fail deadline/UNAVAILABLE sau TCP connected. Cần xem per-RPC status, retries, channel resolution/balancer policy và endpoint. Không dùng TCP connect PASS để chứng nhận gRPC health.

## 22. HTTP/3/QUIC và address-family switching

QUIC thường chạy UDP/443, TLS 1.3 được tích hợp ở transport, có connection IDs và logic path validation/migration tùy client/server. Một browser có thể thử HTTP/3 trên IPv6 rồi fallback HTTP/2/TCP trên IPv4, hoặc chuyển giữa IPv4/IPv6 trong quá trình kết nối. Đây có thể là **protocol fallback + family switching**, không thuần TCP Happy Eyeballs.

Các điểm phải tách:

- DNS A/AAAA và HTTPS/SVCB/Alt-Svc hints có thể ảnh hưởng lựa chọn protocol/endpoint theo client.
- UDP connectivity tới IPv6 origin/edge khác TCP/443 và không có SYN/SYN-ACK.
- Một HTTP 200 trên TCP không chứng minh QUIC/UDP 443 khỏe.
- UDP socket `connect()` không có handshake bảo đảm remote service trả lời.
- QUIC encrypted payload/packet numbers làm passive capture khó ghép HTTP stream; dùng endpoint transport metrics/logs có quyền.
- Một lần browser fallback từ H3 sang H2 có thể che degraded UDP/IPv6 service dù người dùng vẫn nhận trang.

Không dùng lệnh filter chỉ TCP để kết luận “không có traffic” khi client đang sử dụng QUIC/UDP. Không tự tắt QUIC/IPv6 trên toàn fleet nếu thiếu evidence và change approval.

## 23. ICMPv6 Packet Too Big và IPv6 Path MTU

**Không phải mọi lỗi IPv6 đều xảy ra lúc TCP connect.** Đường có thể bắt tay TCP và TLS ClientHello thành công nhưng treo khi payload lớn đi qua VPN/overlay với MTU nhỏ. IPv6 routers không phân mảnh transit packets như IPv4; nút nguồn cần nhận thông tin Path MTU (ví dụ ICMPv6 *Packet Too Big*) để giảm kích thước gửi.

Một sơ đồ:

```text
Client sends IPv6 TCP segments / large TLS records
      |
      +-- Tunnel/edge with smaller effective MTU
               |
               +-- ICMPv6 Packet Too Big should inform source
               +-- If filtered/lost: retransmissions/stall on larger data
      |
IPv4 path with different PMTU behavior may continue working
```

Triệu chứng:
- `curl -6` tới endpoint trả ít byte PASS, nhưng download/upload body lớn treo.
- TCP SYN/SYN-ACK PASS; gói có data lớn retransmit.
- IPv4 payload lớn PASS vì route/MTU/encapsulation khác, không phải vì HTTP app code khác.
- VPN encapsulation làm IPv6 effective MTU khác trực tiếp.
- Một số ICMPv6 errors cần cho Neighbor Discovery/PMTU; firewall chặn toàn bộ ICMPv6 là chính sách nguy hiểm.

### 23.1. Kiểm tra có giới hạn

```bash
# Read-only interface MTU and IPv6 route. Không thay MTU lúc chẩn đoán.
ip -br link
ip -6 route get 2001:db8:42::25

# Nếu được phép, bounded capture metadata TCP+ICMPv6.
sudo tcpdump -ni eth0 -s 128 -c 120 \
  'icmp6 or (ip6 and tcp port 443)'
```

Nếu nhìn thấy ICMPv6 Packet Too Big và retransmissions liên quan, cần xem PMTU/MSS clamp/tunnel path, not path metrics. Captures có thể không thấy ICMPv6 vì sai interface/tunnel hook, firewall hoặc packet loss; không thấy PTB không đủ để khẳng định firewall chặn. **Không** tự đặt MTU 1280 trên node, chặn ICMPv6, hoặc bật/tắt offload production để tìm đáp án.

## 24. Neighbor Discovery, Router Advertisement và IPv6 reachability

Một host có IPv6 interface chưa chắc router advertisements, neighbor discovery, prefix/route lifetime và security policy đã hoạt động phù hợp:

- IPv6 source address chỉ link-local `fe80::` không route global Internet như ULA/global.
- Router Advertisement (RA) có thể cung cấp default router/prefix theo policy; VM/Pod/CNI có thể dùng static control plane thay RA.
- Neighbor Solicitation/Advertisement (NS/NA) làm address resolution trên link; firewall/ND issues có thể gây unreachable.
- DAD (Duplicate Address Detection), preferred/valid address lifetime và deprecated source address ảnh hưởng lựa chọn source.
- IPv6 hop limit/ICMPv6 errors cần được hiểu đúng, không xem ping6 fail là mọi TCP fail.
- Container/overlay có thể không trực tiếp thấy RA/ND của node vì CNI abstractions.

**Quan sát:** `ip -6 addr`, `ip -6 route`, neighbor table và node/CNI logs theo quyền. Dù local ND khỏe, vẫn cần kiểm tra return path/firewall/remote listener.

### 24.1. Một phép ping6 không thay HTTPS

ICMP Echo có thể bị policy/rate-limit, trong khi TCP/443 được phép; hoặc ngược lại. Ping6 RTT không đo TLS validation, HTTP status hay proxy CONNECT. Nếu dùng `ping -6` trong lab, ghi đúng hostname/IP family, source interface và endpoint authorization; không lấy kết quả PASS/FAIL thay cho app transport test.

## 25. Firewall, NetworkPolicy và IPv4/IPv6 phải kiểm riêng

Một policy tưởng “allow TCP/443” có thể chỉ áp IPv4 CIDR trong khi IPv6 source/destination nằm ngoài rules; hoặc cloud SG/NACL hỗ trợ hai families nhưng team mới cấu hình IPv4. Khi Pod dual-stack, CNI plugin và NetworkPolicy implementation có thể có support/semantics khác nhau.

| Quan sát | Khả năng | Cách bác bỏ |
|---|---|---|
| IPv6 SYN ra A, không tới B | IPv6 egress ACL, route, tunnel | Capture/counters tại hops, correct v6 address |
| IPv6 SYN tới B, không có SYN-ACK | LB listener/firewall, B kernel | B listener/capture, ICMPv6 |
| B gửi SYN-ACK, A không nhận | Return route/stateful firewall, NAT | B TX, transit drop, A RX |
| TCP IPv6 established, TLS fail | SNI/chain/CA/ALPN/mTLS | TLS peer cert/alerts |
| TLS PASS, HTTP 503 | Backend/route selection/app | Proxy upstream target and request ID |
| IPv4 PASS, IPv6 FAIL | Khác family/path/edge/policy | Cùng source/proxy, per-family traces |

**An toàn:** Không mở `::/0` cho mọi ports, tắt NetworkPolicy hay tắt IPv6 bảo vệ toàn hệ thống để có HTTP 200. Owner phải sửa least-privilege rule có source/dest/protocol/port cụ thể, với regression security check và rollback.

## 26. NAT64/DNS64 và môi trường chỉ có IPv6

Trong mạng IPv6-only, DNS64 có thể tạo AAAA tổng hợp từ A của đích IPv4-only, và NAT64 translator chuyển lưu lượng giữa IPv6 và IPv4. Ngược lại, một client IPv4-only có thể dùng proxy/translator theo kiến trúc khác. Vì vậy:

- AAAA trong DNS của một source **có thể là AAAA synthetic** do DNS64, không phải AAAA do authoritative server khai báo.
- IPv6 connect thành công có thể đi qua NAT64 tới **IPv4 origin**.
- IPv6-only client không có IPv4 socket direct để “fallback” dù origin có A.
- DNS64 và app sử dụng DNSSEC/DoH/custom resolver khác nhau có thể tạo hành vi bất thường.
- 464XLAT trên môi trường được hỗ trợ dùng một cơ chế chuyển đổi IP đặc biệt; không được suy mọi mobile network dùng cùng stack.
- Proxy/egress gateway có thể làm address-family transition ở hop khác.

Nếu thấy AAAA dạng synthetic, phải ghi resolver view, NAT64 prefix/translator theo owner và actual source/destination ở hai sides; không kết luận là “IPv6 edge origin” từ một AAAA duy nhất.

## 27. Fallback phụ thuộc runtime/client HTTP stack, không phụ thuộc riêng OS

| Runtime/client | Thứ cần tìm trong cấu hình/telemetry | Điều không được mặc định |
|---|---|---|
| Curl/libcurl | Version, `-4/-6`, proxy, Happy Eyeballs behavior, remote IP | Bất cứ curl nào cũng có cùng delay |
| Browser | DNS resolver/DoH, connection racing, H3/H2 fallback, cache | Browser HTTP 200 chứng minh IPv6 |
| Java `HttpURLConnection` | JVM properties, resolver, socket attempts, proxy | Dùng đúng thuật toán của curl |
| Java `HttpClient` (JDK 11+) | Client instance, proxy, HTTP2 pool, connect timeout | Luôn tự chuyển IPv4 sau TLS cert fail |
| Apache HttpClient/OkHttp | DNS/address iterator, route planner, connection pool | Theo mọi JVM `-D` proxy/family flags |
| Netty/Reactor/gRPC | Native resolver/transport, address policy, event loop, channel | RFC 8305 được hỗ trợ mặc định mọi version |
| Go `net.Dialer` | Dual-stack config, address list, fallback/race behavior theo Go release | Mọi custom dialer giống net/http defaults |
| Node.js | Node version, DNS lookup order, family autoselection options | Tất cả Node releases thử hai họ như nhau |
| Python `socket`/`asyncio` | `getaddrinfo`, socket family, async connection options | Raw socket tự động Happy Eyeballs |
| SOCKS/HTTP proxy clients | Client→proxy vs proxy→origin selection | `-4/-6` luôn kiểm tra origin |

**Cách kết luận:** chỉ nêu “client đã fallback” khi có per-attempt logs/captures, hoặc runtime behavior được xác minh bằng phép thử có kiểm soát. Một thư viện custom dialer có thể vô hiệu fallback mà bản runtime chính hỗ trợ.

## 28. Java: cấu hình JVM IPv4/IPv6 và xác minh candidate

Một số JVM networking properties liên quan:
- `java.net.preferIPv4Stack`: trong nhiều JDK/platform, dùng IPv4-only Java socket stack khi được bật; ảnh hưởng rộng.
- `java.net.preferIPv6Addresses`: có thể thay ưu tiên địa chỉ IPv6 trong resolver theo JDK/platform; **không** tự thêm route IPv6.
- DNS cache positive/negative TTL, custom resolver và proxy client có thể làm Java khác `dig`/`curl`.
- `-Dhttps.proxyHost`, client ProxySelector hoặc transport-specific proxy quyết định **socket remote tới proxy hay origin**.
- `java.net.http.HttpClient` / Netty / Apache có cách chọn address/connection pool khác nhau; không mặc định Java triển khai đầy đủ RFC 8305 trong mọi API/version.

Mẫu in candidates **không tạo TCP connection**, dùng trong lab hoặc diagnostics được duyệt:

```java
import java.net.InetAddress;
import java.net.UnknownHostException;

public final class AddressCandidates {
    public static void main(String[] args) throws UnknownHostException {
        String hostname = "api.lab.example";
        for (InetAddress address : InetAddress.getAllByName(hostname)) {
            System.out.printf("%s %s%n",
                address.getClass().getSimpleName(),
                address.getHostAddress());
        }
    }
}
```

Nó có thể tạo **DNS query**, không phải hoàn toàn không có network traffic. Chạy class trong JVM khác có properties, cache, network namespace và Java vendor/version khác production; chỉ phản ánh *candidate lookup của JVM đó*, không chứng minh socket final của production. Không in full `System.getenv()` hoặc `System.getProperties()` trong runbook vì có thể chứa secrets.

### 28.1. Các biến cờ JVM không phải một bản sửa IPv6 không tốn rủi ro

Nếu ép `-Djava.net.preferIPv4Stack=true`, một dịch vụ phải tới IPv6-only backend có thể hỏng, và IPv6 path lỗi vẫn còn. Nếu đổi `java.net.preferIPv6Addresses`, listener/client/network dependencies khác trong cùng process có thể bị ảnh hưởng. Chỉ owner được áp theo kiểm thử staging, phạm vi và rollback; ưu tiên sửa route, firewall, listener hoặc TLS identity thực sự gây lỗi.

## 29. Node.js, Go, Python: các phép đối chứng cần gắn version

- **Node.js:** DNS result ordering và family auto-selection capabilities/options thay theo Node version và HTTP client adapter. Một `dns.lookup` in AAAA không bảo đảm TLS socket chọn IPv6; đọc real connectionAttempt events khi runtime hỗ trợ, `socket.remoteFamily` và `remoteAddress`.
- **Go:** `net.Dialer` và `net/http.Transport` có khả năng xử lý dual-stack/fallback nhưng có thể bị custom dialer, proxy, deadline hoặc DNS resolver policy thay đổi; ghi Go release, `RemoteAddr`, transport proxy và per-address connect attempts nếu instrumented.
- **Python:** raw `socket.socket(AF_INET6)` là IPv6 socket được yêu cầu rõ; không tự fallback v4. `asyncio` có options hỗ trợ connection attempts kiểu Happy Eyeballs ở API/version được hỗ trợ, nhưng mọi HTTP libraries không mặc định dùng options ấy. Ghi `socket.getaddrinfo` candidates, client implementation và actual peer.
- **Browser:** DoH/DNS cache, speculative connections, HTTP/3/QUIC và Happy Eyeballs có thể làm lệnh CLI và browser khác nhau; dùng browser net-export/diagnostics có quyền và redaction, không đăng raw session tokens.

**Lưu ý:** Không dùng một code snippet riêng rồi tuyên bố behavior áp dụng cho tất cả versions; ngoài API public, còn OS, network namespace, proxy và thư viện HTTP quyết định.

## 30. Windows và macOS: kiểm thử đúng họ địa chỉ

Trên Windows PowerShell, có thể đọc thông tin IPv4/IPv6:

```powershell
# Không thay DNS/routing.
Get-NetIPAddress
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6

# Một DNS query theo family, không chứng minh app đã chọn địa chỉ đó.
Resolve-DnsName api.lab.example -Type A
Resolve-DnsName api.lab.example -Type AAAA

# Nếu đã có curl.exe của curl thực, thay hostname bằng đích được phép.
curl.exe -4 --connect-timeout 5 --max-time 15 https://api.lab.example/health
curl.exe -6 --connect-timeout 5 --max-time 15 https://api.lab.example/health
```

`Test-NetConnection` tới một IP/port có thể giúp đo TCP reachability, nhưng không thay HTTPS/TLS và không tự mô phỏng client dual-stack. Trên các bản PowerShell khác nhau, `curl` có thể là alias tới web request cmdlet; dùng `curl.exe` nếu muốn đo semantics của curl bản thực. Đừng thay hệ thống IPv6 preference hoặc disable adapter toàn máy để “kiểm chứng”.

Trên macOS, có thể xem network interface/route theo lệnh OS phù hợp và dùng curl `-4/-6`. Chính sách socket, VPN/network extension, browser/proxy settings có thể khác Linux; kết quả ở laptop ngoài VPN không đại diện Pod production.

### 30.1. Đảm bảo đồng hồ và timezone đúng khi so host

Khi so client và server captures, ghi UTC/timezone, clock offset và timestamp source; không trừ trực tiếp timestamp hai hosts chưa đồng bộ rồi gọi one-way delay. Để đo request duration trong **cùng process**, dùng monotonic elapsed time; event correlation liên máy dùng wall UTC cùng uncertainty.

## 31. Kubernetes Pod/Service dual-stack: điểm đo có thể lừa người vận hành

Kubernetes hỗ trợ IPv4/IPv6 dual-stack tùy cluster/CNI và Service policy. Không suy một cluster hỗ trợ dual-stack từ việc `kube-dns` trả AAAA cho external FQDN. Đọc đúng:

- Pod IPs: IPv4/IPv6 mà runtime thực gán.
- Service IP families, clusterIPs và EndpointSlice addressType.
- CNI route cho Pod→node→egress, NetworkPolicy implementation cho hai families.
- Node cloud SG/NACL, egress gateway/proxy, NAT64 nếu có.
- Pod/sidecar network namespace, actual source and remote socket.
- DNS cache của app, CoreDNS, node-local DNS cache hoặc proxy remote resolver.
- IPv6 return path, neighbor/RA implementation tại node/CNI.
- Backend listener có bind đúng IPv6/v4 address không.

Lệnh chỉ đọc trên cluster được phép:

```bash
kubectl config current-context
kubectl get pod client-pod -n demo -o wide
kubectl get pod client-pod -n demo -o yaml

kubectl get service api -n demo -o yaml
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=api -o yaml
kubectl get networkpolicy -n demo
```

Một Pod status `Running/Ready` không chứng minh IPv6 global egress, TLS/HTTP hoặc readiness của **IPv6-facing endpoint**. Kết quả `kubectl exec` vào sidecar có thể khác process client (environment, resolver, HTTP library), dù cùng network namespace. Không dùng debug Pod ở namespace khác làm phép đối chứng trực tiếp nếu NetworkPolicy/identity khác.

### 31.1. Service cluster IP và external DNS là hai bài test khác

Một API trong cluster có dual-stack ClusterIP nhưng external hostname dùng ingress v4/v6 khác. Nếu cùng FQDN route ra public edge, DNS/cert/network policy khác hẳn ClusterIP. Xác định request thực dùng Service DNS hay external DNS, port nào, LB/proxy nào, rồi mới chọn capture source.

## 32. Load balancer, CDN và route theo family

Một service có thể gắn IPv4 vào Edge A và IPv6 vào Edge B, hoặc cùng anycast VIP được route đến các PoPs theo ISP/AZ. IPv6 có thể reach **một endpoint khác** dù application URL giống:

- Edge B lắng nghe IPv6/443 chưa bật.
- Certificate/CA bundle tại B khác A.
- WAF policy hoặc rate-limit v6 khác v4.
- Origin pool cho B trỏ backend revision mới, gây HTTP 503.
- IPv6 source address không được allowlist dù IPv4 NAT egress đã được duyệt.
- CDN IPv6 edge cache/config chưa propagate.
- Proxy egress chỉ có v4 origin path nhưng client connects v6 to proxy.
- Geo-routing/anycast làm DNS và selected edge phụ thuộc source ISP.

Không gộp mọi `curl -6 FAIL` thành “IPv6 Internet hỏng”. Điều tra endpoint/edge/boundary cụ thể và so **control cohort** (same hostname/path/identity/source nhưng khác family) mà không bỏ TLS validation.

### 32.1. BGP/anycast có thể thay edge dù VIP không đổi

Với anycast, cùng một địa chỉ IPv6 VIP có thể được nhiều PoPs quảng bá qua BGP. Nếu route selection/convergence đổi, hai requests cùng `AAAA=2001:db8:42::25` có thể đi đến **hai edge vật lý khác nhau**, có listener, certificate, WAF và backend config khác. DNS record **không đổi** không bác bỏ giả thuyết route change; ngược lại, BGP neighbor `Established` không bảo đảm flow IPv6 đến đúng PoP hoặc return path khỏe. Cần đối chiếu source ASN/zone, selected route/FIB, provider edge identity có thể kiểm chứng, TCP/TLS peer và request IDs; không tự reset BGP/tunnel trong production để tạo lại lỗi.

## 33. Bounded packet capture để xác minh family và timing

Trong lab hoặc host/netns được cấp quyền:

```bash
# Chỉ metadata đầu packet, tối đa 150 packets.
sudo tcpdump -ni eth0 -tttt -s 128 -c 150 \
  '(ip or ip6) and (tcp port 443 or udp port 443 or icmp6)'

# Một flow IPv6 TCP cụ thể:
sudo tcpdump -ni eth0 -tttt -s 128 -c 80 \
  'ip6 and host 2001:db8:42::25 and tcp port 443'

# Một flow IPv4 TCP cụ thể:
sudo tcpdump -ni eth0 -tttt -s 128 -c 80 \
  'ip and host 198.51.100.25 and tcp port 443'
```

**Giới hạn quan trọng:** `-c 150` giới hạn packet count, không tự giới hạn wall-clock duration nếu traffic ít; áp thời hạn theo runbook khi thu thật. Snaplen `-s 128` có thể vẫn chứa SNI/headers/tokens ở một số packets; chỉ chạy theo privacy/security approval. `-tttt` hiển thị local timezone của máy đo; không phải bằng chứng clock giữa hosts cùng chuẩn. Capture có thể drop packets, bị offload, thiếu overlay outer/inner traffic hoặc sai interface.

### 33.1. Các trường cần ghép

Với TCP:
- 5-tuple: source/destination IP/port + protocol, family.
- TCP flags (SYN/SYN-ACK/ACK/RST/FIN), seq/ack, payload length.
- Timestamp và loại clock/capture interface.
- Source egress/NAT translation, proxy downstream/upstream legs.
- TCP retransmits, SYN retry count, expected/different return direction.
- TLS ClientHello/handshake events ở client/proxy nếu có log.
- Request ID/connection ID của app/HTTP client.
- IP family được **selected** vào request cuối.

Một `tcpdump` output ghi TCP SYN IPv6 và TCP SYN IPv4 gần nhau **chưa chắc** chúng thuộc cùng request: nhiều apps/processes có thể tạo traffic. Cần PID/socket/correlation/time/port. Nếu client dùng proxy, bắt gói tới origin có thể không thấy ở Pod, vì gói tới proxy.

### 33.2. Nếu không thấy IPv6 SYN, vẫn có nhiều khả năng

| Quan sát | Giả thuyết ưu tiên | Kiểm tra |
|---|---|---|
| Resolver không trả AAAA | Name/IP family, DNS view | Correct resolver/QTYPE/TTL |
| Client chọn IPv4 ngay | Candidate policy/sorting | Connection attempt events |
| IPv6 connect trả ENETUNREACH | Local routing/source unavailable | `ip -6 route get`, no wire SYN |
| Proxy intercepts path | Socket tới proxy thay origin | Proxy/sidecar logs |
| Capture sai interface/netns | Packet nằm tunnel/other iface | Route, device, capture source |
| Capture bắt đầu sau attempt | Traffic đã qua window | App timestamp/request ID |
| TCP packet bị offload/drop | Capture coverage không đầy đủ | Capture loss stats/NIC counters |
| QUIC đang dùng UDP | Filter chỉ TCP sai | UDP/443 và QUIC telemetry |

**Không** suy “IPv6 không được thử” nếu chỉ vì BPF `ip and tcp port 443` rỗng hoặc không có permissions.

## 34. Diễn giải timeline connect và khoảng mất thời gian

Giả sử client per-connect logs:

```text
UTC event time (one host)
03:00:00.100  resolver returns [AAAA=2001:db8:42::25,A=198.51.100.25]
03:00:00.102  attempt-v6 starts (family=IPv6, port=443)
03:00:00.106  v6 SYN leaves software TX capture
03:00:00.352  attempt-v4 starts while v6 pending
03:00:00.358  v4 SYN leaves software TX capture
03:00:00.378  v4 SYN-ACK received
03:00:00.379  selected socket IPv4=198.51.100.25:443
03:00:00.380  v6 attempt canceled by client
03:00:00.431  TLS established (SNI api.lab.example, verified)
03:00:00.456  HTTP 200 /health complete
```

Tính được:
- Khoảng từ v6 attempt start đến v4 attempt start = `250 ms`.
- v4 connect gần `27 ms` (03:00:00.352→03:00:00.379), nhưng capture points khác nếu dùng timestamps khác instrumentation.
- Overall từ resolver response tới complete ≈ `356 ms`.
- Client chọn IPv4, IPv6 attempt chưa kết nối trước khi bị hủy.
- Không được kết luận “IPv6 hoàn toàn unreachable” chỉ từ attempt bị hủy sau 250 ms; cần `curl -6`/route/peer capture có đối chứng để biết vì sao chưa established.

### 34.1. Hai mốc trên hai máy cần hiệu chỉnh clock

Nếu client TX IPv6 SYN tại 03:00:00.106 và server RX tại 03:00:00.104, raw one-way = −2 ms **không thể là thời gian vật lý**. Cần đo clock offset, timezone, software/hardware timestamp bias và đúng packet occurrence. Trong trường hợp thiếu uncertainty, tập trung same-host v6 SYN→SYN-ACK RTT và app monotonic connect duration thay vì công bố one-way latency sai.

## 35. Bảng lỗi hệ điều hành và ứng dụng: nơi fallback có thể dừng

| Triệu chứng | Tầng/nguyên nhân có thể | Fallback behavior cần kiểm |
|---|---|---|
| DNS NXDOMAIN | Hostname không tồn tại theo resolver | Không có A/AAAA để thử |
| DNS chỉ có A | Không có AAAA ứng viên theo view đó | IPv4 direct, không gọi là fallback từ v6 |
| DNS AAAA có, `ENETUNREACH` | Kernel không có route/capability v6 | Một số clients thử IPv4 ngay |
| IPv6 `EHOSTUNREACH` hoặc ICMPv6 unreachable | Neighbor/route/firewall path | Client có retry address khác không? |
| IPv6 SYN timeout | Drop, return path, LB unresponsive | Racing v4 hay chờ full timeout? |
| IPv6 RST/refused | Remote listener/firewall reject | Address iterator có thử A? |
| IPv6 TCP connected, TLS SAN fail | TLS identity, SNI, CA/trust | Nhiều clients dừng vì security, không fallback v4 |
| IPv6 TLS PASS, HTTP 503 | Backend/edge routing/app | Retry có thay IP/family không? |
| Large IPv6 HTTPS stalls | PMTU/ICMPv6 PTB/flow control | v4 may work, but TCP connect v6 PASS |
| gRPC `UNAVAILABLE` | Transport/proxy/backend, multi-cause | Gắn status với connection/attempt |
| QUIC UDP timeout/fallback TCP | UDP/IPv6 policy or QUIC path | Protocol + family switching phải tách |
| Java `ConnectException` | TCP/route/refused, nested cause | Không giả định Java dùng Happy Eyeballs |
| HTTP overall timeout | Pool/DNS/TCP/TLS/HTTP/retry | Trace từng phase, không gán hết cho v6 |

**Quy tắc:** Exception lớp nào xác định ranh giới nghi vấn lớp đó, nhưng exceptions có thể bị wrap. Xem nested cause, remote IP/family và packet/log events trước khi đề xuất fix.

## 36. Ma trận giả thuyết và dữ liệu bác bỏ

| Giả thuyết | Dự đoán nếu đúng | Bằng chứng phản chứng |
|---|---|---|
| DNS không trả AAAA cho app | App resolver chỉ thấy A | App logs có AAAA candidate |
| OS không có v6 route | `ip -6 route get` fail, connect ENETUNREACH, không SYN | V6 SYN tới peer và SYN-ACK về |
| V6 firewall drop | V6 SYN ra, không có inbound response, counters/log drops | V6 TCP established trong cùng cohort |
| V6 server không listen | V6 SYN tới peer, peer RST hoặc không trả SYN-ACK | Listener v6 và TCP established |
| V6 TLS cert sai | V6 TCP connected, TLS verify/SAN fail | Peer TLS verified, HTTP 503 |
| V6 PMTU blackhole | Small transfers PASS, large TLS/body stalls | Large transfers PASS cùng path |
| Client sequential fallback | IPv4 start sau v6 fail/timeout | Overlapping v4/v6 SYN attempts |
| Client Happy Eyeballs racing | V4 starts while v6 still pending | Only one address attempt after timeout |
| Client không thử IPv6 | Chỉ có v4 socket | V6 connect event/TCP SYN của cùng request |
| Proxy tự dùng IPv4 origin | Client socket tới proxy, proxy→origin v4 | Direct v6 origin socket quan sát tại app |
| Java và curl khác DNS/cache/policy | Remote socket/attempts khác | Same client path/config/actual selected address |
| 200 cuối che IPv6 loss | v6 attempt fail, v4 selected, HTTP 200 | V6 selected and TLS/HTTP verified |
| IPv6-only client có fallback IPv4 | Phải có IPv4 interface/translator/path | No v4 socket or translator available |
| Đổi AAAA là root cause | Lỗi đi theo record/edge mới ở đúng client | Actual socket vẫn tới IP cũ, không dùng AAAA |

Một hypothesis có thể đồng thời đúng với giả thuyết khác (ví dụ IPv6 firewall drop và client fallback v4); runbook phải tách **failure mechanism** và **masking mechanism** thay vì chỉ chọn một.

## 37. Bài lab có thể thực hành an toàn: mô hình và điều kiện

Mục tiêu lab là tái hiện *một server/service có IPv4 hoạt động, IPv6 có chủ ý không đáp ứng*, rồi ghi cách từng client xử lý và hậu kiểm sau khi network owner khắc phục. Không yêu cầu tắt IPv6 hoặc thay route production.

**Điều kiện tối thiểu:**

- Một môi trường staging/lab riêng có hostname/test certificate trusted phù hợp.
- DNS A/AAAA do lab owner quản lý; không dùng các địa chỉ tài liệu làm endpoint thật.
- Quyền đọc network namespace, route và packet metadata tại prober.
- Một application health endpoint GET không có side effects; timeout và request rate đã giới hạn.
- Có IPv4 path/port hoạt động và một IPv6 fault scenario **được lab owner cấu hình sẵn** (route absent, mock TCP drop, endpoint listener off hoặc TLS SAN error), không tự tạo fault trên hạ tầng dùng chung.
- Chọn proxy policy: direct được phép hay corporate proxy bắt buộc. Nếu dùng proxy, có quyền đọc logs hai legs.
- Ghi client library/version: curl, Java, một HTTP client ứng dụng thực.
- Tất cả thời gian/địa chỉ giả được thay bằng inventory hợp lệ trước khi chạy.

### 37.1. Chuẩn bị phiếu thông số

```text
Lab name: dual-stack-fallback-staging
FQDN: api.<approved-lab-domain>
A: <approved-v4>
AAAA: <approved-v6>
Source: <client-pod-uid / node / namespace / source-zone>
Proxy: DIRECT_ALLOWED or MANDATORY_PROXY
Security: TLS hostname verification ON; test identity only
IPv6 fault: preconfigured, recorded, lab-only
IPv4 behavior: expected PASS
Request: GET /health (idempotent)
Threshold: max 1 request per run per family, bounded timeout
Owner: <network-lab-owner>
Stop: unexpected production target, auth required, unapproved route
Capture: metadata only, packet/time cap and retention policy
```

**Không** thay `<approved-...>` bằng một địa chỉ bất kỳ của khách hàng; lab owner phải cấp endpoint và quyền. Các lệnh dưới là mẫu đọc/test sau khi chuẩn hóa.

## 38. Quy trình lab theo 14 bước có checkpoints

1. **Xác minh quyền:** staging namespace, app identity, approved proxy and destination.
2. **Ghi clock/version:** client runtime/version, UTC timestamp, source netns/Pod UID, TLS trust.
3. **Đọc DNS:** A, AAAA, TTL và resolver client; chưa kết luận client chọn gì.
4. **Đọc IPv4/IPv6 interfaces/routes:** IP nguồn, scope, policy rules, next hops.
5. **Kiểm tra socket/proxy:** process connects direct hay qua proxy; actual remote IP.
6. **Chạy IPv4 only control:** one bounded `curl -4` or equivalent app client, ghi TCP/TLS/HTTP.
7. **Chạy IPv6 only control:** one bounded `curl -6` (chú ý proxy leg), ghi exact failure stage.
8. **Chạy unforced dual-stack client:** cùng runtime mục tiêu, ghi per-address attempts và selected family.
9. **Bắt gói metadata:** giới hạn BPF/packet count, bắt đầu trước probe, theo đúng interface.
10. **Ghép event log/capture:** v6 vs v4 TCP SYN/response, timestamp, connection ID/request ID.
11. **Kiểm tra TLS/HTTP:** SNI/SAN, verify result, app contract; không chỉ TCP success.
12. **Đánh giá khác client:** app Java/Go/Node/gRPC có policy khác curl không?
13. **Viết kết luận với phản chứng:** failure mechanism IPv6 và fallback behavior tách biệt.
14. **Hậu kiểm sau lab-owner fix:** v6-only PASS, v4-only vẫn PASS, default client behavior và security regression PASS.

### 38.1. Mẫu bảng điền kết quả

| Check | Family / next hop | Expected | Observed | Verdict |
|---|---|---|---|---|
| DNS A/AAAA | Resolver của client | Hai candidates | Chưa chạy | UNKNOWN |
| IPv4 route | Source→IPv4 endpoint | Có route hợp lệ | Chưa chạy | UNKNOWN |
| IPv6 route | Source→IPv6 endpoint | Theo lab fault design | Chưa chạy | UNKNOWN |
| IPv4 TCP/TLS/HTTP | IPv4 actual socket | HTTP 200 | Chưa chạy | UNKNOWN |
| IPv6 TCP/TLS/HTTP | IPv6 actual socket | Phân loại lỗi | Chưa chạy | UNKNOWN |
| Dual-stack client | Connect attempts | Ghi v6/v4 timings | Chưa chạy | UNKNOWN |
| Proxied test (nếu có) | Client→proxy, proxy→origin | Hai legs riêng | Chưa chạy | UNKNOWN |
| Post-fix v6 | IPv6 TLS+HTTP | PASS | Chưa chạy | UNKNOWN |
| Post-fix v4 | IPv4 TLS+HTTP | PASS | Chưa chạy | UNKNOWN |

Không biến `UNKNOWN` thành `PASS` khi chưa chạy lab. Nếu proxy bị cấm quan sát hoặc một endpoint không tồn tại, ghi blocker có chủ; không tự chỉnh infrastructure để đi tiếp.

## 39. Ca thực hành A — Có AAAA nhưng host không có default IPv6 route

**Triệu chứng:** `dig AAAA api.lab.example` trả `2001:db8:42::25`, `curl -6` lập tức báo `Network is unreachable`. `curl -4` trả HTTP 200. Một trình duyệt bình thường vẫn tải trang nhanh.

**Bằng chứng:** `ip -6 route get 2001:db8:42::25` không tìm được route; packet capture trên source không thấy TCP SYN IPv6. Trình duyệt/client log cho thấy IPv6 attempt lỗi cục bộ nhanh, sau đó (hoặc theo policy) IPv4 được chọn.

**Phân tích:** DNS AAAA chỉ cung cấp candidate, không thêm IPv6 route. Có thể đây là client IPv4-only theo thiết kế, hoặc thiếu IPv6 egress khi production đòi dual stack. Không coi HTTP 200 cuối là bằng chứng IPv6 khỏe.

**Phép thử phản chứng:** Quan sát cùng request có TCP SYN IPv6 đến remote và SYN-ACK về thì “không có route” không giải thích request đó. Đối chiếu đúng netns/client policy trước khi báo.

**Hành động an toàn:** Platform/network owner xác định IPv6 capability của source theo kiến trúc; không tự thêm default route hoặc disable AAAA.

## 40. Ca thực hành B — IPv6 firewall silently drops SYN, IPv4 race thắng

**Triệu chứng:** Browser hoặc curl HTTP 200 nhưng connect phase dài khoảng 300 ms; IPv4-only thử nghiệm 50 ms; IPv6-only connect timeout.

**Dữ liệu:**

```text
t=0    DNS A + AAAA
t=8    IPv6 SYN -> edge-B
t=258  IPv4 SYN -> edge-A while IPv6 pending
t=281  IPv4 SYN-ACK
t=330  TLS verified / HTTP 200
t=331  Client cancels IPv6 attempt
```

**Phân tích:** Bằng chứng ủng hộ connection racing và lựa chọn IPv4. IPv6 SYN không có phản hồi có thể do firewall, route hoặc listener; chưa đủ để chỉ tên firewall nếu thiếu peer/transit capture.

**Phép thử phản chứng:** IPv6 SYN-ACK thực tới host nhưng client bỏ qua do process policy khác; cần socket/capture tương quan. Network owner kiểm tra rules IPv6/return path và counters, không mở `::/0` đại trà.

## 41. Ca thực hành C — IPv6 RST tức thì, IPv4 hoạt động

**Triệu chứng:** IPv6-only nhận connection refused, IPv4-only PASS, default client PASS không có delay đáng kể.

**Bằng chứng:** IPv6 SYN tới edge B và nhận RST/ACK; `ss -ltnp` hoặc LB listener config ở B cho thấy chưa có listener IPv6/443, hoặc firewall REJECT có RST.

**Phân tích:** RST có thể phát từ kernel listener hoặc middlebox, không tự chỉ server code. Client có thể thử IPv4 ngay khi v6 refused; người dùng không nhận thấy delay nhưng IPv6 acceptance không đạt.

**Phản chứng:** TCP IPv6 established và TLS ClientHello xuất hiện → không phải refused ở cùng flow. Kiểm tra log nơi phát RST và sửa listener/policy theo chủ dịch vụ.

## 42. Ca thực hành D — IPv6 TCP khỏe nhưng cert SAN sai

**Triệu chứng:** `nc -6 -vz` PASS; `curl -6 https://api.lab.example/health` báo certificate hostname mismatch; `curl -4` trả HTTP 200.

**Bằng chứng:** IPv6 SYN/SYN-ACK/ACK hoàn tất, TLS handshake peer presents cert thiếu SAN `api.lab.example`; IPv4 edge có cert hợp lệ.

**Phân tích:** Đây là lỗi TLS identity ở endpoint IPv6, không phải vấn đề IPv6 transport. Một HTTP client Happy Eyeballs có thể đã chọn IPv6 vì TCP khỏe, và **không fallback IPv4 sau security verification failure**, nên user-facing request FAIL.

**Phản chứng:** Với đúng SNI/client trust, certificate IPv6 hợp lệ và HTTP 503 xuất hiện sau TLS; phải điều tra backend. **Không dùng `-k`** để ép PASS.

## 43. Ca thực hành E — IPv6 small payload PASS, large body stalls do PMTU

**Triệu chứng:** IPv6-only GET `/health` (~100 B) HTTP 200, nhưng tải về file 8 MiB qua cùng path treo; IPv4 large transfer PASS.

**Bằng chứng:** IPv6 TCP connect và TLS PASS, larger TCP data retransmits; tunnel MTU nhỏ, dấu hiệu ICMPv6 Packet Too Big bị drop/không tới source hoặc PMTU cache không cập nhật.

**Phân tích:** Đây có thể là IPv6 PMTU black hole, nhưng cũng có thể application/proxy buffering hoặc receive window. Cần đối chiếu data sizes, packet seq/ACK, tunnel path, MTU/ICMPv6 counters, không chỉ một thời gian total.

**Phản chứng:** Large IPv6 path thực nhận và ACK toàn payload, nhưng app callback treo do decode; PMTU không giải thích. Owner bảo đảm ICMPv6 cần thiết đi qua theo policy, không tắt IPv6.

## 44. Ca thực hành F — IPv4-v6 so sai vì HTTPS forward proxy

**Triệu chứng:** `curl -6` HTTP 200, network operator kết luận origin IPv6 đang khỏe. Thực tế biến môi trường proxy có hiệu lực; TCP remote ở client là IPv6 proxy `[2001:db8:feed::10]:3128`, proxy→origin qua IPv4 `198.51.100.25:443`.

**Phân tích:** `-6` kiểm soát client→proxy family, không chứng minh proxy→origin IPv6. Muốn biết origin path, xem proxy DNS/upstream socket metrics/logs, tuân allowlist/identity; không dùng `--noproxy '*'` để vượt policy.

**Phản chứng:** Approved direct client socket tới IPv6 origin (không có forward proxy) và TLS/HTTP PASS trên đường đó; khi đó đã có bằng chứng IPv6 origin từ source tương ứng, không từ proxy test.

## 45. Ca thực hành G — Java chậm nhưng curl nhanh, cùng hostname

**Triệu chứng:** Trong cùng Pod, curl dual-stack kết nối IPv4 sau ~250 ms, Java `HttpURLConnection` timeout 3 s hoặc có độ trễ nhiều giây. DNS A/AAAA giống nhau.

**Giả thuyết:** Java client stack/version, proxy settings, IPv4/IPv6 preference, DNS cache hoặc connection pool khác curl. Không mặc định Java có cùng Happy Eyeballs delay.

**Phép thử:** Đọc đúng Java process, runtime flags, HTTP library/client instance, DNS candidates, actual remote socket và per-connect attempts/exception causes; so cùng netns/proxy/URL/identity. Có thể một Java client dùng HTTP proxy khác hoặc chỉ thử IPv6.

**Phản chứng:** Java đã connect IPv4 nhanh và delay nằm ở TLS/HTTP/backend; khi đó “Java đợi IPv6 timeout” sai. Không bật toàn fleet `-Djava.net.preferIPv4Stack=true` làm quick fix.

## 46. Ca thực hành H — IPv6 TLS PASS nhưng HTTP 503 chỉ ở một edge

**Triệu chứng:** `curl -6` TLS handshake/hostname verification PASS, nhưng `/checkout` trả HTTP 503; `curl -4` trả 200. HTTP health trên IPv6 có thể vẫn 200.

**Bằng chứng:** IPv6 edge-B route upstream tới một Pod revision chưa ready hoặc backend target pool trống; HTTP 503 do proxy/app, không phải TCP family failure.

**Phân tích:** “IPv6 fails” là mô tả user-visible, nhưng nguyên nhân trực tiếp có thể là **backend selection theo edge/family**. Happy Eyeballs ở TCP có thể không cứu HTTP 503 vì TCP/TLS IPv6 đã thành công; retry HTTP sang IPv4 phụ thuộc application policy.

**Phản chứng:** IPv6 connect không hoàn tất hoặc TLS alert trước HTTP → phải phân loại lại. Platform/app owner sửa upstream target/config, không đổi IPv6 DNS theo phỏng đoán.

## 47. Ca thực hành I — A/AAAA có nhưng client chỉ thử IPv4

**Dữ liệu:** `dig` thấy cả hai records; curl verbose chỉ ghi attempt IPv4 và remote IPv4; không có IPv6 connect event trong client instrumentation.

**Phân tích:** Có thể OS RFC 6724 policy/source scope, AI_ADDRCONFIG, client config, proxy hoặc DNS cache làm IPv6 không được chọn. **Không gọi đây là IPv6→IPv4 fallback**, vì thiếu bằng chứng attempted IPv6.

**Phép thử:** So `getent ahostsv6`, OS IPv6 route/source, client address list vs socket attempts, proxies, runtime `-4` settings. Nếu app thực có v6 attempt nhưng capture sai interface, cần điều chỉnh đo trước khi kết luận “không thử”.

## 48. Ca thực hành J — Kết nối HTTP/2 cũ che lỗi IPv6 mới

**Triệu chứng:** Một Pod Java chạy cả ngày luôn HTTP 200, Pod mới sau rollout gặp connect delay. Logs của Pod cũ không có DNS lookup/TCP SYN gần thời điểm.

**Bằng chứng:** Pod cũ reuse TCP/TLS HTTP/2 connection IPv4 lập từ trước; Pod mới resolver thấy AAAA, thử IPv6 rồi fallback; probe `curl -6` của Pod mới fail.

**Phân tích:** App request-level success của old Pod không chứng minh IPv6 hoạt động. Phân biệt request start với new connection attempt; so connection IDs, age, remote address, DNS cache và TLS sessions.

**Phản chứng:** Pod mới và cũ đều kết nối mới trên cùng family và delay xảy ra trong app handler sau HTTP headers; network fallback không giải thích. Không rollout restart mọi Pods để kích hoạt lỗi trên production.

## 49. Ca thực hành K — IPv6-only client không có IPv4 để fallback

**Triệu chứng:** Điện thoại/Pod trong mạng IPv6-only thấy AAAA origin thất bại; IPv4-only laptop ở mạng khác HTTP 200. Operator đề nghị “client sẽ chuyển sang IPv4”.

**Phân tích:** IPv6-only source **không có native IPv4 direct connectivity**; fallback v4 có thể bất khả thi, trừ kiến trúc translator/proxy/464XLAT cụ thể. Nếu DNS64/NAT64 hoạt động, một client dùng synthetic AAAA có thể tới IPv4 origin qua translator, không phải TCP v4 ở client.

**Phép thử:** Ghi source IP families, route, DNS64 synthesized AAAA, NAT64 path, client protocol, original target. Không gọi chính sách fallback mặc định khi không có v4 endpoint mà client dùng được.

## 50. Ca thực hành L — DNS64 tạo AAAA, người trực tưởng origin có IPv6 native

**Bối cảnh:** Authoritative zone chỉ xuất A, resolver trong IPv6-only cluster synthesize AAAA. `dig AAAA` trong cluster có record, nhưng DNS từ ngoài cluster không thấy.

**Phân tích:** Hai DNS views khác nhau theo design; client IPv6 kết nối tới NAT64 prefix và translator chuyển sang IPv4 origin. Khi NAT64 translator overload/fail, IPv6 endpoint có thể timeout dù IPv4 external clients ổn.

**Phản chứng:** AAAA cũng tồn tại authoritative với prefix của service và client TCP thật tới IPv6-native origin; DNS64 giả thuyết phải xem lại. Cần network owner xem DNS64/NAT64 mappings/counters, không sửa zone public theo một truy vấn internal.

## 51. Ca thực hành M — QUIC IPv6 lỗi, browser chuyển HTTP/2 IPv4

**Triệu chứng:** Web page cuối vẫn tải được, nhưng latency tăng, HTTP/3 usage giảm. Packet capture trên client có UDP/443 v6 attempts timeout rồi TCP SYN IPv4/H2 PASS.

**Phân tích:** Đây là **protocol fallback** (QUIC→TCP) kết hợp family selection; không phải thuần RFC 8305 cho TCP. Nếu monitoring chỉ ghi HTTP 200, bỏ sót UDP/IPv6 degradation.

**Phép thử:** ALPN/protocol negotiated, QUIC transport timers, UDP/443 policy, v6 route/edge, HTTP/2 connection telemetry. Đừng tắt HTTP/3 toàn fleet hoặc mở UDP 443 không giới hạn khi thiếu security review.

## 52. Ca thực hành N — IPv6 source address chọn sai đường về

**Bối cảnh:** Client có nhiều IPv6 addresses/prefixes. Route lookup mặc định có next hop, TCP SYN rời interface với source address chưa được upstream return route/ACL cho phép. Đích B thấy SYN nhưng reply không quay về client.

**Phân tích:** Có route đi không đủ chứng minh route về; source address selection và policy rules cũng quan trọng. Đọc actual source/dest 5-tuple, `ip -6 route get` trong đúng netns, packet captures A/B và firewall rules.

**Phản chứng:** SYN-ACK tới client, TCP established, TLS cert fail; then return path hypothesis không giải thích lỗi. Chủ network sửa prefix/route/ACL least privilege, không tắt IPv6 trên node.

## 53. Ca thực hành O — Firewall IPv4 đã mở nhưng IPv6 CIDR chưa có rule

**Bối cảnh:** Security group egress TCP 443 tới `198.51.100.25/32` đã allow. Destination hostname có AAAA `2001:db8:42::25`, nhưng IPv6 egress bị deny do thiếu policy tương ứng.

**Phân tích:** Hai address families có rule sets/return behavior riêng theo provider. Default browser fallback v4 PASS, IPv6-only probe FAIL. Không dùng IPv4 SG PASS làm bằng chứng v6 reachable.

**Phép thử:** Source/destination IPv6 actual, effective SG/NACL/CNI/NetworkPolicy implementation, logs matched v6 attempts. Network/security owner phê duyệt IPv6-specific allow đúng CIDR/port nếu architecture yêu cầu; không thêm `::/0` unrestricted.

## 54. Ca thực hành P — Happy Eyeballs có race nhưng IPv6 bị hủy trước khi trả lời

**Dữ liệu:**

```text
v6 SYN at 03:00:00.008, no SYN-ACK before 03:00:00.260
v4 SYN at 03:00:00.260
v4 SYN-ACK at 03:00:00.279
v4 chosen at 03:00:00.280, v6 candidate canceled
v6 packet may have reached peer with delayed response later
```

**Phân tích:** Được nói “client thử IPv6, chọn IPv4 do IPv4 hoàn tất trước”. **Chưa được nói “IPv6 unreachable”**: candidate v6 có thể kết nối nếu được chờ lâu hơn. Cần v6-only bounded test, peer capture/RTT, route/loss counters để phân biệt v6 rất chậm với v6 blackhole.

**Hậu kiểm:** Đo time-to-connect distribution theo cả hai family, không nhìn selected-family histogram một mình; một tỷ lệ 0% v6 selection có thể do v6 quá chậm chứ không tuyệt đối unreachable.

## 55. Ca thực hành Q — A/AAAA thay đổi nhưng application vẫn gọi IP cũ

**Triệu chứng:** DNS hiện tại chỉ ra IPv4 mới và IPv6 mới; shell probes tới new IP PASS. Java app vẫn timeout tới IPv6 cũ trong khi pool/cached resolver chưa refresh.

**Phân tích:** DNS TTL/cache và connection pooling khác nhau; một `dig` tại thời điểm sự cố sau đó không tái dựng candidate list lịch sử. Cần request timestamp, DNS response/cache events, socket remote IP và retry target.

**Phản chứng:** App socket đã tới IP mới nhưng response HTTP 503; cache hypothesis không giải thích. Không restart toàn fleet hoặc giảm TTL bừa để “xóa” bằng chứng.

## 56. Ca thực hành R — Một nguồn mạng IPv4 PASS, nguồn khác IPv6-only FAIL

**Bối cảnh:** Office laptop v4+v6 qua VPN sử dụng proxy bắt buộc và HTTP 200; production Pod trong IPv6-only subnet không có route/translator đúng tới service. Team kết luận “service khỏe” vì laptop PASS.

**Phân tích:** Các sources khác family, proxy, routes, identity và DNS views; test không đại diện. Cần phép thử từ **đúng subnet/namespace** với approved identity, kiểm tra DNS64/route/NAT64 hoặc native v6 endpoint, TCP/TLS/HTTP.

**Bài học:** Không có kết luận “toàn service healthy” khi chỉ một source/capability được kiểm chứng. Báo phạm vi: `IPv4 from office PASS; IPv6-only production source FAIL at connect; root cause pending route/translator evidence`.

## 57. Bài tập tự luyện có lời giải

### Bài 1 — AAAA tồn tại có chứng minh client đã kết nối IPv6?

**Đáp án:** Không. AAAA là DNS address candidate; OS/app có thể không có IPv6 route/source, sắp xếp IPv4 trước theo policy, chọn proxy, reuse connection cũ hoặc không thử địa chỉ đó. Cần actual IPv6 connect attempt/TCP SYN và selected remote socket IP/family.

### Bài 2 — Hai lệnh `curl -4` PASS, `curl -6` FAIL có chứng minh curl mặc định fallback IPv4?

**Đáp án:** Không. Đó là hai phép thử family-specific độc lập; chỉ chứng minh hai paths có outcome khác nhau. Muốn biết unforced curl làm gì, cần verbose/connect timestamps và packet capture của **cùng một request**, cùng proxy/source và correct client version.

### Bài 3 — IPv6 `Network is unreachable` thường xảy ra trước hay sau TLS?

**Đáp án:** Thường ở mức route/socket connect, có thể xảy ra cục bộ khi OS không có route/source capability, trước TLS. Kiểm tra `ip -6 route get`, address/netns, actual SYN. Nếu TLS ClientHello tới peer rồi mới lỗi cert thì không phải ENETUNREACH trong cùng attempt.

### Bài 4 — Vì sao IPv6 SYN timeout và IPv6 TCP refused không giống nhau?

**Đáp án:** Timeout thường do SYN không nhận SYN-ACK/RST trong budget, có thể drop/return path; refused thường có RST hoặc OS immediate reject, gợi ý listener/policy. Hai lỗi có fallback timing khác; cần packet/peer logs để xác định chứ không tự gọi firewall.

### Bài 5 — Client v6 attempt lúc 0 ms, v4 attempt lúc 250 ms, v4 connect xong 278 ms: có phải phải chờ v6 timeout 250 ms?

**Đáp án:** Không. v4 được khởi chạy khi v6 **đang pending** (racing). Có 250 ms giữa hai lần bắt đầu, nhưng v6 attempt có thể chưa timeout; không kết luận nó unreachable nếu chưa có v6-only hoặc peer evidence.

### Bài 6 — IPv4-only mất 65 ms, default dual-stack mất 315 ms: penalty IPv6 chắc là 250 ms?

**Đáp án:** Chênh hai request là 250 ms, nhưng khác sample/time/connection reuse/proxy/load có thể ảnh hưởng. Để quy cho fallback delay phải lấy **per-attempt timestamps** của cùng client/version/cohort và lặp đủ mẫu; không đơn thuần trừ hai HTTP totals rồi gọi root cause.

### Bài 7 — Một request log ghi HTTP 200 có thể đi qua IPv6 thất bại không?

**Đáp án:** Có. Client có thể thử v6 TCP không thành công, khởi chạy v4 rồi TLS/HTTP PASS. Ghi attempts với family, selected socket IP và final HTTP status; ứng dụng khác có thể timeout thay vì fallback.

### Bài 8 — `dig AAAA` trả record nhưng `getent ahostsv6` rỗng: kết luận gì?

**Đáp án:** DNS server có thể trả AAAA nhưng OS NSS/getaddrinfo flags như AI_ADDRCONFIG, local IPv6 capability, resolver view/cache khác làm danh sách của getent khác. Cần xác định source/host, OS resolver policy và app resolver; không tuyên bố DNS record sai chỉ từ khác biệt.

### Bài 9 — RFC 6724 và Happy Eyeballs khác nhau ra sao?

**Đáp án:** RFC 6724 hướng đến chọn/sắp xếp địa chỉ nguồn/đích theo policy/scope/label/precedence; Happy Eyeballs hướng đến lịch tạo connection attempts và giảm delay khi một family hoạt động kém. DNS answer order, candidate order và actual chosen socket là ba lớp khác nhau.

### Bài 10 — Vì sao `curl -6` qua HTTP proxy PASS không chứng minh origin IPv6?

**Đáp án:** `-6` có thể chỉ áp vào TCP socket client→proxy; proxy có thể kết nối origin IPv4. Cần proxy DNS/remote origin socket logs, hoặc approved direct v6 test nếu policy cho phép. Không bypass corporate proxy trong incident.

### Bài 11 — TCP IPv6 established, TLS SAN mismatch; liệu Happy Eyeballs TCP luôn chuyển sang v4?

**Đáp án:** Không. Nếu TCP v6 thành công, Happy Eyeballs connect stage có thể coi đã hoàn tất. TLS hostname verification fail là lỗi bảo mật ở phase sau; nhiều clients không fallback family để vượt lỗi. Phải sửa certificate/SNI mapping tại edge, giữ TLS validation.

### Bài 12 — `curl https://[IPv6-literal]/` báo mismatch, có chắc IPv6 cert lỗi?

**Đáp án:** Không. URL IP literal dùng identity IP; server cert có thể chỉ cấp cho hostname. Test bằng URL hostname với `--resolve` hoặc TLS `-servername` và hostname verification, giữ SNI/SAN đúng. Không thêm `-k`.

### Bài 13 — IPv6 small GET PASS nhưng large body treo: cần kiểm tra gì?

**Đáp án:** TCP/TLS initial success loại trừ một số lỗi route tuyệt đối; xem PMTU/ICMPv6 PTB, VPN encapsulation, retransmits, TCP window/flow control, proxy buffering và server large-transfer behavior. Không gọi mọi large-data stall là PMTU mà không có packet/counters.

### Bài 14 — Vì sao chặn toàn bộ ICMPv6 có thể làm hỏng HTTPS qua IPv6?

**Đáp án:** ICMPv6 chứa thông điệp quan trọng cho Path MTU Discovery, neighbor discovery và routing errors theo môi trường. Chặn Packet Too Big có thể gây blackhole lớn dù TCP SYN hoạt động. Firewall policy cần cho phép các loại ICMPv6 thiết yếu theo architecture/security review.

### Bài 15 — Một host có `fe80::` và default IPv4 route: có chứng minh external IPv6 healthy không?

**Đáp án:** Không. Link-local IPv6 chỉ có phạm vi link, không tự có global/default IPv6 route. Cần nguồn IPv6 phù hợp, route/policy, neighbor/routing và TCP/TLS/HTTP trên đúng IPv6 destination.

### Bài 16 — HTTP/2 Pod cũ PASS, Pod mới chậm: có thể do connection reuse?

**Đáp án:** Có. Pod cũ giữ TCP/TLS IPv4 đã mở trước khi IPv6 route hỏng, không thực hiện new DNS/address selection; Pod mới phải connect mới và có thể thử IPv6. Ghép connection ID/age, remote IP, attempt timings và request IDs.

### Bài 17 — QUIC/HTTP3 UDP timeout rồi browser HTTP/2 IPv4 PASS: gọi đây là Happy Eyeballs TCP thôi có đúng không?

**Đáp án:** Không. Đây có thể là **protocol fallback** QUIC→H2/TCP cộng family switching. Cần ALPN/QUIC transport telemetry, UDP and TCP captures, actual selected IP family; TCP SYN không chứng minh QUIC được thử hay không.

### Bài 18 — IPv6-only Pod có thể fallback sang IPv4 native bằng cách nào?

**Đáp án:** Nếu thật sự IPv6-only và không có IPv4 direct socket capability/path, không thể native fallback v4. Có thể dùng NAT64/DNS64, proxy hoặc 464XLAT theo kiến trúc được hỗ trợ; khi đó “v4 origin reachable qua translator” không đồng nghĩa client phát IPv4 packet.

### Bài 19 — DNS64 tạo AAAA synthetic: phải đo ở đâu để biết origin chỉ IPv4?

**Đáp án:** So authoritative DNS A/AAAA với resolver view trong IPv6-only client, NAT64 prefix/translator do owner cung cấp và connection mapping bên translator. Không suy origin IPv6-native chỉ từ AAAA trong DNS64 resolver.

### Bài 20 — IPv6 SYN đến server, server SYN-ACK rời server, client không thấy: kiểm tra gì?

**Đáp án:** Return route, source address selection, firewall/NetworkPolicy stateful policy, tunnel/VRF/ECMP, middlebox/NAT session và capture drops ở client. Có outbound route chưa bảo đảm reply về đúng. Không sửa certificate vì TCP chưa hoàn tất.

### Bài 21 — Vì sao IPv4 SG rule không áp dụng tự động cho IPv6?

**Đáp án:** IP families có CIDRs và semantics cấu hình riêng theo provider/CNI. Một IPv4 allowlist `198.51.100.25/32` không khớp `2001:db8:42::25`. Cần kiểm tra policy IPv6 dành cho source/dest/port; không mở `::/0` vô điều kiện.

### Bài 22 — Nếu IPv6 candidate bị hủy sau khi IPv4 thắng, có thể nói IPv6 unreachable không?

**Đáp án:** Không. Có bằng chứng v6 đã được thử nhưng **chưa connected trước khi hủy**. Có thể v6 chậm hơn hoặc packet response đến trễ. Muốn biết reachable cần v6-only bounded test/peer capture với correct timeout và clock, không tự gán blackhole.

### Bài 23 — Tính tỷ lệ lỗi request logical khác attempt failure như thế nào?

**Đáp án:** Ví dụ 100 logical requests tạo 130 connection attempts; 20 IPv6 attempts timeout, 19 trong số đó được IPv4 cứu, cuối cùng chỉ 1 logical request fail. Attempt IPv6 timeout count = 20, logical request failures = 1/100 = 1%. Không dùng 20/100 làm user-facing failure rate hay 20/130 làm v6 failure rate nếu không biết tổng v6 attempts.

### Bài 24 — Vì sao packet capture v4 rỗng không chứng minh client chưa gửi?

**Đáp án:** Client có thể gửi IPv6/QUIC UDP, đi proxy/sidecar, route vào interface khác, capture sai namespace, BPF filter sai hoặc gói diễn ra trước cửa sổ đo. Cần actual socket/protocol/family, capture đúng path và loss counters.

### Bài 25 — Bằng chứng tối thiểu cho kết luận “IPv6 bị chặn nhưng client chuyển sang IPv4 thành công” là gì?

**Đáp án:** Có DNS candidate/source context, client address selection attempts và timestamps chứng minh IPv6 connect được khởi chạy, IPv6 không hoàn tất với error/capture/counters tại tầng được xác định, IPv4 attempt trong cùng logical operation được khởi chạy, selected socket IPv4, TLS/HTTP hoàn tất đúng contract, và traffic đi theo đúng proxy/security policy. Với tuyên bố **“bị chặn”**, phải có matched firewall/ACL/drop log hoặc cross-point packet evidence; nếu thiếu chỉ được ghi “IPv6 connect timeout, nguyên nhân chưa xác minh”. Hậu kiểm hai family và ghi client/version, retries, clock, limitations.

## 58. Mẫu báo cáo, runbook và checklist kết thúc

### 58.1. Biên bản sự cố dual-stack có khả năng đối chiếu

```text
Incident ID: INC-DUALSTACK-EXAMPLE
Time window: 2026-12-08T03:00:00Z to 03:20:00Z
Service: https://api.lab.example/health (teaching example)
Source:
  cluster=staging, namespace=demo, Pod UID=<approved-pod>
  container=<app>, node/AZ=<source-zone>
  client library/version=<observed>, OS/JDK/version=<observed>
  source interface, IPv4/IPv6 addresses, network namespace recorded
Security/route:
  approved proxy mode=DIRECT_ALLOWED or MANDATORY_PROXY
  TLS hostname verification=true; mTLS/test identity if required
  direct-origin probing prohibited when proxy mandatory

DNS:
  client resolver=<resolver identity>
  A=198.51.100.25, TTL=<observed>
  AAAA=2001:db8:42::25, TTL=<observed>
  client candidate order and DNS cache information=<observed/UNKNOWN>

IPv6:
  route lookup=<observed route or ENETUNREACH>
  source IPv6 address=<actual or UNKNOWN>
  attempt ID=c1-v6; remote=[2001:db8:42::25]:443
  attempted=YES; start=03:00:00.102Z
  TCP SYN observed at source TX=03:00:00.106Z (software capture)
  SYN-ACK at source RX=not observed in bounded window
  attempt result=canceled while pending / timeout (specify one)
  firewall/transit drop evidence=UNKNOWN (do not guess)

IPv4:
  attempt ID=c1-v4; remote=198.51.100.25:443
  attempted=YES; start=03:00:00.352Z
  TCP SYN at source=03:00:00.358Z
  TCP SYN-ACK at source=03:00:00.378Z
  selected socket=IPv4, 198.51.100.25:443
  TLS SNI api.lab.example, hostname verification=PASS
  HTTP response=/health 200 and expected contract at 03:00:00.456Z

Connection strategy:
  v6-to-v4 attempt start gap=250ms
  overlapping attempts observed=YES
  client canceled v6 after IPv4 connected=YES
  algorithm/version=record actual; avoid assuming universal default
  selected IP family=IPv4
  logical request ID=demo-req-01
  retries=0 at application request level (if observed)

Capture/correlation:
  source interface=eth0, snaplen=128, packet count bounded
  packet matching=5-tuple, flags, timing, process/socket ID
  capture drops and NIC offloads=<observed/UNKNOWN>
  timestamp source=kernel software, not physical wire timestamp
  log event-time vs ingestion-time recorded; clock offset stated

Assessment:
  Confirmed: client attempted IPv6, IPv4 connection chosen and HTTPS PASS.
  Observed: no v6 SYN-ACK within capture interval.
  Not confirmed: which middlebox/edge caused v6 non-completion.
  Alternative causes: route, firewall, return path, listener, loss,
    slow v6 candidate, wrong capture interface, client cancellation.
  Hypothesis falsifier: v6 TCP established with same source/path
    and HTTPS PASS in a bounded IPv6-only authorized test.
  Impact: degraded connection setup delay; other clients may FAIL.
  Risk: fallback masks IPv6 regression in HTTP success metrics.

Owner/action:
  Network owner -> inspect v6 route/policy/return path and evidence.
  Platform/app owner -> verify real HTTP client address policy.
  PKI/edge owner -> if TCP v6 PASS but TLS validation differs.
  No unapproved route/firewall/JVM/TLS/proxy modifications.
  Change ID, rollback trigger and regression validation defined.

Post-fix acceptance:
  IPv6-only from original source verifies TCP, TLS and HTTP contract.
  IPv4-only from same source still verifies TCP, TLS and HTTP.
  Default client request/attempt telemetry no longer shows v6 stalls.
  If proxy mandatory, both legs and intended origin family are validated.
  HTTP/2 pooled and fresh connections covered as appropriate.
  QUIC/H3 path covered if required; no silent protocol degradation.
  Security negatives (invalid cert, forbidden egress) still DENY.
  Monitoring alerts can identify v6 failure even when v4 fallback PASS.
```

**Nguyên tắc ghi biên bản:** Những trường gắn nhãn `UNKNOWN` là thông tin trung thực khi chưa thu bằng chứng. Không tự điền `IPv6 firewall DROP` chỉ vì không thấy SYN-ACK; không gán một TCP SYN IPv4 cho cùng request nếu chưa có client request/connection correlation. Để báo one-way delay giữa hai hosts phải hiệu chỉnh clock offsets/capture biases; ở đây chỉ đo các khoảng trên nguồn hoặc từ client monotonic events.

### 58.2. Quy trình quyết định khi phát hiện “IPv6 chậm nhưng HTTP 200”

```text
START: user sees HTTPS slow/occasionally FAIL; DNS has A+AAAA
   |
   +-- Validate source/identity/proxy and client library first
   |
   +-- Does the real client attempt an IPv6 socket?
   |      |
   |      +-- NO  -> candidate sorting / OS policy / cache / proxy
   |      |          Not proof of failed IPv6 fallback
   |      |
   |      +-- YES -> Is IPv6 route/source available?
   |                  |
   |                  +-- NO -> local route/capability / ENETUNREACH
   |                  |
   |                  +-- YES -> Does IPv6 SYN complete TCP?
   |                               |
   |                               +-- NO -> route/firewall/return/
   |                               |          listener/drop/capture
   |                               |
   |                               +-- YES -> TLS verified with
   |                                            correct SNI/SAN/trust?
   |                                            |
   |                                            +-- NO -> TLS/CA/mTLS/
   |                                            |          IPv6 edge
   |                                            |
   |                                            +-- YES -> HTTP contract?
   |                                                        |
   |                                                        +-- FAIL ->
   |                                                        |  proxy/app
   |                                                        |
   |                                                        +-- PASS ->
   |                                                           test large
   |                                                           payload/PMTU
   |
   +-- Is there a confirmed IPv4 attempt in same logical operation?
           |
           +-- NO -> no proven v4 fallback (even if -4 probe passes)
           |
           +-- YES -> Did IPv4 win and complete TLS+HTTP?
                        |
                        +-- YES -> IPv6 issue may be masked by v4.
                        |          Record delay and impact/cohort.
                        |
                        +-- NO -> dual-stack service may be unavailable.
                                   Escalate by observed failure stage.
```

### 58.3. Tiêu chí chẩn đoán “v6 error + v4 fallback” đáng tin

| Câu hỏi | Bằng chứng được chấp nhận | Điều không đủ |
|---|---|---|
| IPv6 có trong DNS? | AAAA từ đúng resolver/client view | Chỉ public resolver từ laptop |
| Client đã thử v6? | Per-connect event/IPv6 SYN gắn client | Có AAAA trong DNS |
| IPv6 lỗi tại đâu? | ENETUNREACH, TCP packets, peer/proxy logs, TLS/HTTP phase | Chỉ `curl -6 FAIL` |
| Client đã thử v4? | Same-operation attempt/socket, timestamp | `curl -4` chạy riêng PASS |
| IPv4 thực đã được chọn? | Actual selected remote IP và connection ID | HTTP 200 không có remote metadata |
| Fallback gây delay bao nhiêu? | Same-process monotonic events, repeated samples | Trừ hai curl totals ở thời điểm khác |
| Origin v6 có được kiểm thử? | Direct được phép hoặc proxy→origin logs | `-6` kết nối tới proxy |
| Có bảo toàn security? | TLS verify, proxy/mTLS policy và negative control | Dùng `-k` hoặc bypass |
| Fix đã hiệu lực? | V6-only + V4-only + default client + app semantics PASS | DNS AAAA còn đó |

### 58.4. Regression detector theo từng họ địa chỉ

Một detector chỉ gọi URL bình thường có thể luôn HTTP 200 nhờ IPv4 fallback, che một IPv6 blackhole. Thiết kế tối thiểu:

1. **DNS check:** xác minh A/AAAA expected theo client/source DNS view (không áp khi endpoint cố ý single-stack).
2. **IPv6-only TCP/TLS/HTTP synthetic:** từ zone/netns/proxy policy đại diện, bounded GET/health với TLS certificate validation, rõ family ở leg nào.
3. **IPv4-only control:** cùng hostname/SNI/contract/identity, không thay proxy một cách vô ý.
4. **Default dual-stack client metrics:** per-address connection attempts, chosen family, connect latency, failure types và request-level outcomes.
5. **Proxy/translation path:** nếu HTTP proxy/DNS64/NAT64, giám sát cả client→proxy và proxy→origin/translator.
6. **Application real-user SLI:** request error/latency theo cohort, không bỏ qua failed attempts bị retries che.
7. **No-data detector:** prober không chạy hoặc DNS target list stale phải được gắn trạng thái UNKNOWN, không báo xanh.
8. **Security regression:** cert invalid vẫn bị reject, mTLS/egress policy không bị bypass.
9. **Change correlation:** route/DNS/edge releases và canary rollout trong alert context.
10. **Owner/runbook:** trường failure_class và nguồn test cụ thể, liên kết triage procedure.

Một HTTP 200 không thể được dùng làm **IPv6 availability SLI** nếu client được phép fallback IPv4 và probe không ghi selected family. Cần nhãn/outcome riêng cho từng family với denominator rõ, và test fail path an toàn ở lab/staging; không force IPv6 route outage production để xem detector đỏ.

### 58.5. Checklist trước khi đóng bài lab

- [ ] Đúng source Pod/VM, network namespace, proxy identity, runtime/version.
- [ ] Hostname/port, SNI, HTTP method và test tenant khớp service contract.
- [ ] DNS A/AAAA được đọc từ đúng resolver view cùng TTL/cache context.
- [ ] Không coi AAAA tồn tại là bằng chứng đã kết nối IPv6.
- [ ] Đã đọc IPv4/v6 interfaces, source address, policy rule, next-hop routes.
- [ ] Link-local `fe80::` không được xem là global v6 route.
- [ ] Biết client sắp xếp address candidates và actual connect attempts thế nào.
- [ ] Đã phân biệt RFC 6724 sorting và Happy Eyeballs/racing/fallback.
- [ ] Không gán một default delay cho mọi browsers/curl/JVM versions.
- [ ] Đã ghi connection start, socket remote, family và chosen winner.
- [ ] Không dùng `curl -4 PASS` riêng để chứng minh client mặc định fallback.
- [ ] Đã phân biệt local ENETUNREACH, SYN timeout, RST, TLS và HTTP.
- [ ] Với IPv6 SYN timeout, đã tìm return path/firewall/peer evidence trước khi chỉ nguyên nhân.
- [ ] TCP IPv6 PASS chưa được xem như TLS/HTTP PASS.
- [ ] Đã giữ URL hostname/SNI/SAN và full TLS trust verification.
- [ ] Không dùng `curl -k` hoặc trust-all để tạo green test.
- [ ] Khi có forward proxy/SOCKS, đã ghi family client→proxy và proxy→origin riêng.
- [ ] Không bypass corporate proxy/egress NetworkPolicy khi test.
- [ ] Với DNS64/NAT64, đã xác định translator path thay vì gọi origin IPv6-native.
- [ ] Với HTTP/2/gRPC, đã xét old pooled connection và per-RPC status.
- [ ] Với QUIC/H3, đã phân biệt UDP/443 và TCP/H2 fallback.
- [ ] Với large-body stall, đã xét IPv6 PMTU/ICMPv6 Packet Too Big cùng proxy/flow control.
- [ ] Packet capture có BPF đúng family, 5-tuple, interface, cap và privacy safeguards.
- [ ] Có packet/connection correlation, không ghép hai requests theo timestamp gần nhất.
- [ ] Clock/timestamp source và capture loss được ghi; không dùng cross-host delta không sync.
- [ ] Có failure mechanism hypothesis và ít nhất một phép thử có thể bác bỏ.
- [ ] Báo cáo phân biệt observation, interpretation, unknown và owner.
- [ ] Không đổi IPv4/IPv6 policy/JVM flags/route/SG/CNI khi chưa có change plan.
- [ ] Hậu kiểm IPv6-only, IPv4-only, client default và full TLS/HTTP contract.
- [ ] Có detector phát hiện IPv6 FAIL **ngay cả khi fallback IPv4 cứu request**.
- [ ] Có rollback condition, negative security controls và cảnh báo monitoring no-data.

### 58.6. Kết luận thực hành tổng hợp

Sự khác nhau giữa một client HTTP 200 và một client timeout không thể giải thích chỉ bằng việc hostname có cả A và AAAA. Ta phải kiểm tra **DNS view → source/address selection → actual IPv6/IPv4 connection attempts → route và TCP/UDP → TLS identity → HTTP/gRPC result**, đồng thời xác định proxy, NAT64, connection pooling và chiến lược fallback của client. Happy Eyeballs có thể giúp IPv4 cứu một kết nối IPv6 chậm hoặc không thể thiết lập, nhưng **không bảo đảm** mọi ứng dụng cùng thuật toán, cùng timeout, hoặc tự fallback sau lỗi TLS/application. Một IPv4 result xanh không phủ nhận IPv6 path lỗi, cũng như IPv6 candidate chưa được chọn không chứng minh IPv6 bị hỏng.

Chẩn đoán tốt phải gắn từng connect attempt với đúng process, source, timestamp, remote IP và protocol; phân biệt trạng thái “IPv6 failed”, “IPv6 chưa hoàn tất trước khi bị hủy”, “IPv6 không được thử” và “IPv6 TCP đã thành công nhưng TLS/HTTP fail”. Sau khi chủ hạ tầng khắc phục, hậu kiểm cả IPv6 và IPv4 qua đúng đường được phép, giữ TLS/mTLS và egress security, bổ sung detector per-family và ứng dụng thật để lần sau không bị HTTP 200 che mất regression. Đây là cách **đối chiếu lỗi IPv6 với cơ chế chuyển sang IPv4 của máy khách** dựa trên phép thử, gói tin và log theo đúng tinh thần module `NETWORK_TROUBLESHOOTING`.






