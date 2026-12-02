# Quy trình khoanh vùng từ mạng đến ứng dụng

Một request tới Apache Tomcat đi qua nhiều thành phần trước khi chạm vào phương thức `doGet`, `doPost` hoặc controller Java: DNS, mạng TCP, TLS, reverse proxy/load balancer, Connector, Mapper, Engine/Host/Context, Filter/Realm, Servlet, JVM và các dependency như database, Redis hoặc message broker. Khi khách hàng chỉ báo “trang web chậm”, “502” hay “thỉnh thoảng mất đăng nhập”, việc thay `maxThreads` hoặc restart Tomcat ngay thường là **một phỏng đoán**, có thể xóa mất bằng chứng và kéo dài sự cố.

Một quy trình troubleshooting hiệu quả phải biến triệu chứng thành **những giả thuyết có thể kiểm chứng**, từng bước tìm **ranh giới đầu tiên nơi request không còn hoạt động đúng**. Điều này vừa xác định phạm vi sự cố nhanh, vừa tránh “sửa” nhầm thành phần.

Bài thuộc chương **Chẩn đoán sự cố** của module học kiến trúc và vận hành Apache Tomcat cho ứng dụng Java. Nội dung sử dụng mô hình Tomcat 10.1/Jakarta Servlet 6.0 để mô tả luồng HTTP, tập trung vào lệnh quan sát ít xâm lấn, dấu hiệu phân biệt network với application, cách đọc 502/503/504, session/Context/Filter, JVM/GC/JDBC, sơ đồ quyết định, bài lab có phép và runbook xử lý production.

> **Nguyên tắc:** Mỗi bước cần có **kết quả quan sát**, **giả thuyết bị loại trừ/được củng cố** và **bước kiểm tra tiếp theo**. “Ping được” không có nghĩa HTTPS hoạt động; “Tomcat process còn sống” không có nghĩa Context sẵn sàng; “HTTP 200 từ health endpoint” không chứng minh request nghiệp vụ hay database đang khỏe.

## 1. Mục tiêu khoanh vùng và các giả thuyết

Mục đích không phải chạy thật nhiều lệnh, mà là trả lời bốn câu hỏi theo thứ tự:

1. **Ảnh hưởng:** Người dùng nào, endpoint nào, vùng mạng/nền tảng nào, từ lúc nào, tỷ lệ bao nhiêu?
2. **Ranh giới:** Lỗi xuất hiện trước DNS, ở TCP/TLS, tại LB, Connector, Context, hay sau khi ứng dụng gọi dependency?
3. **Nguyên nhân có bằng chứng:** Đo đạc/log/timeline nào hỗ trợ, còn giả thuyết thay thế nào?
4. **Khôi phục an toàn:** Giảm tác động trước, giữ bằng chứng cần thiết, rồi sửa tận gốc và xác minh không tái diễn.

Một sự cố có thể có **nhiều nguyên nhân tương tác**: DB latency tăng → Servlet threads bận → LB đợi upstream quá lâu → trả 504 → client retry → tải tăng. Quan sát lỗi 504 không đủ để kết luận proxy cấu hình sai.

### 1.1. Phân biệt triệu chứng và nguyên nhân

| Triệu chứng quan sát | Chưa được kết luận |
|---|---|
| DNS lookup báo `NXDOMAIN` | Tomcat có lỗi hay không |
| `Connection refused` tại upstream | App exception hay thiếu listener |
| TLS handshake fail | Servlet mapping có đúng không |
| LB trả 502 | Tomcat chết hay response protocol sai |
| LB trả 504 | Tomcat xử lý chậm hay mạng đang drop |
| Tomcat access log ghi 404 | Context path, Servlet mapping hay request bị rewrite |
| 403 sau login | Authentication, authorization, CSRF, WAF hoặc Valve |
| 200 nhưng body sai | Cache, session, version drift, app logic hay stale data |

**Không đánh đồng HTTP status với root cause.** Status code do lớp nào phát ra là dữ kiện cần xác định trước.

## 2. Bản đồ request end-to-end

~~~mermaid
flowchart TD
    B["Browser / API client"] --> DNS["DNS / resolver"]
    DNS --> NET["Network / TCP route / firewall"]
    NET --> TLS["TLS handshake / ingress"]
    TLS --> LB["Load balancer / reverse proxy"]
    LB --> UP["Upstream network to Tomcat"]
    UP --> CON["Tomcat Connector / HTTP parser"]
    CON --> MAP["Engine / Host / Context / Mapper"]
    MAP --> FIL["Valves / Filters / Auth"]
    FIL --> APP["Servlet / controller / services"]
    APP --> DEP["DB / cache / queue / external API"]
    APP --> JVM["JVM / GC / threads / memory"]
~~~

Mỗi đoạn có thể tạo lỗi hoặc độ trễ. Một client có thể dùng HTTPS tới LB nhưng LB dùng HTTP hoặc AJP tới Tomcat; vì vậy kiểm tra certificate ở public endpoint không chứng minh mọi hop nội bộ đã đúng.

### 2.1. Đặt tên ranh giới để tránh nhầm

| Hop | Kiểm tra | Ví dụ lỗi |
|---|---|---|
| Client → DNS | Tên miền có được phân giải tới endpoint mong đợi? | NXDOMAIN, stale record |
| Client → edge TCP | Có kết nối tới đúng IP/port không? | Timeout, reset/refused |
| Client → TLS | SNI, certificate, phiên bản TLS, thời gian handshake | Cert expired, wrong virtual host |
| Edge → LB route | Rule, target group, health, path rewrite | Không có upstream healthy |
| LB → Tomcat | Listener, firewall, connect/read timeout | 502/504 theo proxy |
| Connector → Context | URI parsing, Host/Context mapping | 400, 404 |
| Container → Servlet | Valve, Filter, security, lifecycle | 401/403/500 |
| Servlet → dependency | DB pool, slow SQL, cache/network | 500/timeout |
| JVM/OS | GC, CPU, RSS, threads, FD/disk/cgroup | Stall, OOM, restart |

## 3. Những dữ liệu phải thu ngay khi có incident

Trước khi đổi cấu hình hay restart, ghi một **incident snapshot** (nếu hệ thống còn an toàn để quan sát):

~~~text
Incident ID: INC-2026-EXAMPLE
Time window: 14:10-14:25 UTC; ghi rõ timezone
Public URL / method: GET /shop/orders
Client vantage: external region A / internal runner B
Affected users / proportion: ...
Symptom: status=504, latency p99=...
Request ID (not session ID): req-...
Release / config version: build-...
LB route / target group: ...
Tomcat node / Connector: ...
Last known good: ...
Recent deploy / network / certificate / DB changes: ...
Controls applied: ...
Current hypothesis / next check: ...
~~~

### 3.1. Golden signals và blast radius

- **Traffic:** RPS, active connections, retries.
- **Errors:** tỷ lệ 4xx/5xx theo route, theo node, theo lớp tạo response.
- **Latency:** p50/p95/p99 và thời gian từng hop.
- **Saturation:** Connector threads/connections, JVM CPU/GC, DB pool waiting, disk/FD, queue backlog.

So sánh một node lỗi với node khỏe, một route lỗi với route khác, hoặc trước/sau thời điểm deploy. Luôn giữ time range nhất quán giữa hệ thống logs và metrics.

### 3.2. Bảo vệ dữ liệu điều tra

Không gửi vào chat/ticket công khai: raw `JSESSIONID`, bearer token, Authorization header, full Cookie, DB password, heap dump chứa PII, access log có query string bí mật. Dùng request ID, node ID và dữ liệu đã ẩn thông tin. Packet capture/thread dump/heap dump phải có quyền và retention rõ.

## 4. Sơ đồ quyết định: tìm lớp hỏng đầu tiên

~~~mermaid
flowchart TD
    A["Request thất bại"] --> B{"DNS trả đúng IP?"}
    B -- "Không" --> D["DNS / split-horizon / cache"]
    B -- "Có" --> C{"TCP connect thành công?"}
    C -- "Không" --> E["Route / firewall / listener / port"]
    C -- "Có" --> F{"TLS handshake đúng?"}
    F -- "Không" --> G["SNI / cert / CA / protocol / clock"]
    F -- "Có" --> H{"LB có healthy upstream?"}
    H -- "Không" --> I["Health/readiness / target group"]
    H -- "Có" --> J{"LB -> Tomcat connect/read OK?"}
    J -- "Không" --> K["Upstream network/Connector/overload"]
    J -- "Có" --> L{"Tomcat nhận đúng Context/Servlet?"}
    L -- "Không" --> M["Host / Context / rewrite / mapping"]
    L -- "Có" --> N{"App và dependency khỏe?"}
    N -- "Không" --> O["Filter/auth/threads/GC/DB/service"]
    N -- "Có" --> P["So response/cache/session/client behavior"]
~~~

Đây là **sơ đồ khởi đầu**, không phải luật mọi lỗi chỉ có đúng một lớp. Ví dụ TLS lỗi có thể xảy ra ở hop Client→LB hoặc LB→Tomcat, và một LB có thể trả lỗi nội bộ khi connection chưa từng tới Tomcat.

### 4.1. Quy tắc dừng tìm kiếm

Khi đã chứng minh:

- Client→edge hoạt động từ hai vantage points;
- LB→Tomcat không connect được tới một target;
- target còn lại hoạt động;

thì điều tra ưu tiên upstream target/network/process, **không** mất thời gian sửa public DNS. Luôn giữ khả năng giả thuyết “có hai sự cố” khi evidence mâu thuẫn.

## 5. Bước 0: tái hiện với request tối thiểu và có timeout

Ví dụ dùng health/readiness endpoint **được phép kiểm tra**, không chứa dữ liệu khách hàng:

~~~bash
curl --silent --show-error \
  --connect-timeout 3 --max-time 12 \
  --output /dev/null \
  --write-out 'http=%{http_code} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://shop-staging.example.test/shop/health/ready
~~~

Các thời gian được curl báo là mốc tính từ lúc bắt đầu request, **không phải các duration cộng độc lập**. Tính độ dài từng phase bằng hiệu hai mốc khi thích hợp. Ví dụ `time_connect` bao gồm phần DNS đã xảy ra, `time_appconnect` là mốc hoàn thành TLS.

### 5.1. Chọn request có tính đại diện

- `GET /health/live` chứng minh process trả lời, không chắc database/Context nghiệp vụ khỏe.
- `GET /health/ready` có thể bao gồm dependency checks nhưng nên tránh quá nặng.
- Một request business read-only, dùng dữ liệu thử hợp lệ, có thể chứng minh end-to-end.
- Không dùng `HEAD` thay `GET` nếu endpoint không hỗ trợ HEAD.
- Không dùng request POST thay đổi dữ liệu thật để “thử lại” trong incident mà chưa có idempotency/ủy quyền.

### 5.2. So sánh ít nhất hai vị trí quan sát

Gọi cùng URL, method, credentials giả và time window từ:

1. Client outside (đúng public domain).
2. Một máy nội bộ được phép, đi qua cùng LB.
3. Nếu có quyền, một vị trí đi trực tiếp tới upstream (bypassing LB) để phân biệt đường đi.

Nếu outside fail nhưng inside qua LB pass, ưu tiên DNS/CDN/edge/network. Nếu trực tiếp upstream fail, lỗi có khả năng gần Tomcat/ứng dụng hơn. Nhưng phải xác minh host header/context/protocol giống nhau, tránh kết quả giả do request khác.

## 6. Tầng DNS: tên miền được giải quyết thành gì?

DNS xác định IP/endpoint mà client sẽ thử kết nối. Một record cũ hoặc split-horizon có thể đưa một nhóm khách tới hạ tầng đã ngừng hoạt động.

Các lệnh quan sát (với quyền phù hợp):

~~~bash
# Linux: DNS resolution theo resolver hệ thống.
getent ahosts shop-staging.example.test

# Hỏi DNS record và trả lời từ một resolver.
dig shop-staging.example.test A
dig shop-staging.example.test AAAA
dig shop-staging.example.test CNAME

# Nếu cần kiểm tra một resolver được phép cụ thể:
dig @192.0.2.53 shop-staging.example.test A
~~~

Dùng domain/IP **lab hoặc nội bộ được phép**. `192.0.2.0/24` là dải địa chỉ ví dụ cho tài liệu, không phải DNS server thực để gọi ngoài lab.

### 6.1. Những lỗi thường gặp

- `NXDOMAIN`: resolver không tìm thấy tên theo view đang dùng.
- `SERVFAIL`: lỗi resolver hoặc upstream resolution.
- TTL/cache: client vẫn dùng record cũ.
- Split-horizon: trong VPN trả IP private, ngoài trả IP public.
- A và AAAA khác nhau: IPv6 route lỗi trong khi IPv4 khỏe.
- CNAME đến endpoint đã bị xóa.
- DNS thay đổi đúng nhưng một node app vẫn cache địa chỉ downstream.
- Container `/etc/resolv.conf` khác host DNS setup.

### 6.2. Kiểm chứng DNS khác với TCP

`dig` trả đúng IP chỉ có nghĩa tên giải được. Cần tiếp tục kiểm tra đường đến **IP:port** đó. Để so request tới một target IP nhưng giữ Host/SNI, dùng `curl --resolve` trong môi trường có quyền:

~~~bash
curl --silent --show-error --connect-timeout 3 \
  --resolve shop-staging.example.test:443:192.0.2.44 \
  https://shop-staging.example.test/shop/health/ready
~~~

`--resolve` override DNS **cho lần curl**, nhưng URL hostname vẫn được dùng cho HTTPS SNI và certificate verification. Không kết luận public service an toàn nếu IP test không thuộc deployment được quản lý. Không dùng `-k`/`--insecure` để “bỏ qua lỗi cert” trong test nghiệm thu.

## 7. Tầng TCP: đường mạng, firewall và listener

Sau DNS, kiểm tra TCP connect tới đúng IP/port.

~~~bash
# Từ client/runner được phép.
nc -vz -w 3 192.0.2.44 443

# Trên host Tomcat: socket listener và PID nếu được phép.
ss -lntp

# Tra đường đi hệ điều hành chọn tới upstream.
ip route get 10.20.0.11
~~~

`nc`/`ss`/`ip` là công cụ trên các hệ thống Linux có hỗ trợ; tên flags có thể khác theo distro. Không quét dải IP hay port của bên thứ ba; chỉ kiểm tra endpoint đã được phê duyệt.

### 7.1. Phân biệt lỗi TCP phổ biến

| Quan sát | Giả thuyết đầu tiên | Kiểm tra tiếp |
|---|---|---|
| `Connection refused` nhanh | Không listener, bind sai IP, firewall reject | `ss -lntp` và logs startup |
| Connect timeout | Firewall drop, route, ACL, target mất, packet loss | Network path/flow logs |
| Connect OK, không có HTTP response | TLS mismatch, server quá tải, app không đọc | TLS/Connector/threads |
| Connection reset | Peer/proxy đóng cưỡng bức, protocol mismatch | Hai phía logs, TCP phase |
| Chỉ IPv6 fail | AAAA/IPv6 route/NIC/firewall | So A/AAAA và curl `-4`/`-6` |
| Chỉ một node fail | Node-specific process/firewall/security group | So healthy peer vs unhealthy |

### 7.2. Listener ở sai interface

Nếu Connector bind `127.0.0.1:8080`, load balancer ở máy khác không thể kết nối trực tiếp đến IP riêng của host dù Tomcat process vẫn đang chạy.

Ngược lại bind `0.0.0.0` có thể mở quá rộng nếu firewall không chặn. Kiểm tra `Connector.address` và network policy dựa trên thiết kế; **không tự chuyển sang bind all interfaces chỉ để hết timeout**.

## 8. Tầng TLS: SNI, certificate và handshake

Nếu TCP connect OK nhưng HTTPS fail, xác minh:

- Client dùng đúng SNI hostname.
- Certificate chưa hết hạn và SAN chứa tên public.
- Certificate chain/CA trust hợp lệ.
- TLS version/ciphers/ALPN hai phía tương thích.
- Đồng hồ host hợp lý.
- Có proxy TLS termination ở hop nào.
- LB→upstream TLS có dùng hostname khác public hostname không.

Lệnh read-only minh họa:

~~~bash
openssl s_client \
  -connect shop-staging.example.test:443 \
  -servername shop-staging.example.test \
  -verify_return_error </dev/null
~~~

Lệnh sẽ hiển thị thông tin certificate/handshake; cần hạn chế chia sẻ output nếu có metadata nhạy cảm. `openssl s_client` và `curl` dùng trust store có thể khác; đối chiếu CA/client policy.

### 8.1. Không nhầm public TLS và upstream TLS

~~~mermaid
flowchart LR
    C["Client HTTPS"] --> LB["LB TLS termination"]
    LB -->|"HTTP hoặc HTTPS/AJP theo cấu hình"| T["Tomcat Connector"]
~~~

- Public TLS fail → chưa thể kết luận Tomcat servlet lỗi.
- Public TLS pass → không chứng minh upstream TLS LB→Tomcat pass.
- Nếu proxy yêu cầu SNI/certificate đến backend, kiểm tra riêng hop đó.
- Spring Boot `server.ssl.*` có thể cấu hình embedded Tomcat; external Tomcat TLS nằm ở Connector/`SSLHostConfig` hoặc edge, không tự đổi từ WAR.

### 8.2. Dấu hiệu và biện pháp

| Dấu hiệu | Cần xác minh |
|---|---|
| `certificate verify failed` | CA/chain/SAN, thời hạn, hostname |
| SNI mismatch | Hostname client, vhost, default cert |
| `wrong version number` | Gửi TLS tới port HTTP plaintext hoặc ngược lại |
| Handshake timeout | Network drop, TLS offload saturation, backend unavailable |
| Redirect loop HTTP↔HTTPS | Proxy forwarding scheme/Host và app redirect |
| Chỉ một vùng gặp lỗi | Edge POP/cert/config drift hoặc DNS khác |

Không khắc phục production bằng cách tắt certificate verification; đó chỉ che mất lỗi bảo mật.

## 9. Load balancer và reverse proxy: ai trả response?

Nếu client nhận HTTP status, vẫn cần biết status được tạo ở edge, load balancer, Tomcat hay ứng dụng.

Thông tin tối thiểu cần thu:

- Target group và danh sách upstream healthy tại thời điểm lỗi.
- Rule Host/path/priority/route đã chọn.
- LB access/error log: request ID, upstream address, connection time, response time, origin status.
- Health check: protocol, path, expected status, timeout/threshold.
- Proxy connect/read/idle timeout và retry policy.
- Lượng request, connection reuse, queue và saturation.
- Response headers/correlation ID không nhạy cảm.

### 9.1. So sánh đường qua LB với upstream trực tiếp

Ví dụ lab: public route `/shop/health/ready` tại `https://shop-staging.example.test` được reverse proxy chuyển tới Tomcat private `http://10.20.0.11:8080/shop/health/ready`.

~~~bash
# Qua ingress có TLS.
curl -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null -w 'public=%{http_code} total=%{time_total}\n' \
  https://shop-staging.example.test/shop/health/ready

# Từ một máy nội bộ được phép kết nối trực tiếp Tomcat:
curl -sS --connect-timeout 3 --max-time 10 \
  -H 'Host: shop-staging.example.test' \
  -o /dev/null -w 'upstream=%{http_code} total=%{time_total}\n' \
  http://10.20.0.11:8080/shop/health/ready
~~~

Chỉ thử trên lab/staging hoặc hệ thống được phép. **Không gửi token sản xuất qua HTTP plaintext** trong phép thử trực tiếp. Và đừng giả định URI nội bộ giống public URI nếu proxy có strip/rewrite prefix.

### 9.2. Bảng suy luận

| Qua LB | Đến upstream trực tiếp | Hướng điều tra |
|---|---|---|
| Fail | Pass, cùng request/context | LB route, health, rewrite, TLS upstream, proxy policy |
| Fail | Fail | Node/Connector/app/dependency hoặc network chung |
| Pass | Fail | Có thể đã gọi **node khác**, cache hoặc path khác |
| Chỉ một target fail | Node đó fail | Deployment/config/node health khác biệt |
| Chỉ URL public lỗi | URL internal pass | Host routing, forwarded prefix, cert, CDN/WAF |

Đây là **bằng chứng định hướng**, không đủ kết luận nếu hai request không thật sự tương đương hoặc test không cùng thời điểm.

## 10. Đọc 502, 503, 504 đúng ngữ cảnh

Theo semantics HTTP, 502/503/504 không chỉ định luôn một component duy nhất; proxy và application có thể đều tạo một số status này.

| Trạng thái | Ý nghĩa khái quát | Giả thuyết thường gặp |
|---|---|---|
| 400 | Bad Request | Request line/header parsing, invalid syntax |
| 401 | Unauthorized | Cần authentication/credential không hợp lệ |
| 403 | Forbidden | Authorization/CSRF/WAF/Valve |
| 404 | Not Found | LB rewrite, Context/Servlet mapping, application route |
| 408 | Request Timeout | Server đợi request chưa hoàn chỉnh quá lâu |
| 413 | Content Too Large | Proxy/Tomcat/app body/form/multipart limit |
| 429 | Too Many Requests | Rate limiting ở edge hoặc app |
| 500 | Internal Server Error | Servlet/filter/app exception/container error |
| 502 | Bad Gateway | Proxy nhận upstream response không hợp lệ/connection failure |
| 503 | Service Unavailable | Overload/maintenance/no healthy target hoặc app chủ động trả |
| 504 | Gateway Timeout | Proxy không nhận kịp response cần thiết từ upstream |

**Không dùng status một mình để kết luận nguồn lỗi.** Ví dụ Nginx có thể ghi `upstream timed out` tương ứng 504, trong khi Tomcat sau đó vẫn hoàn tất request và ghi 200 ở access log; client đã rời đi.

### 10.1. 499 và các mã không chuẩn

Nginx thường dùng 499 trong log để chỉ client đã đóng kết nối trước khi proxy trả response. **499 không phải HTTP status chuẩn bắt buộc mọi server sử dụng**. Không xem 499 như bằng chứng Tomcat có lỗi chính: client timeout, mạng, browser navigation hoặc app latency đều có thể dẫn tới client disconnect.

### 10.2. Tìm “first bad response”

Đối với một request ID/timestamp:

~~~text
Client saw: 504
LB generated: 504 (upstream timeout)
Tomcat access log: 200, 12.4s
Application trace: SQL took 11.8s
~~~

Ở ví dụ minh họa, lỗi 504 là response của LB, nhưng bottleneck bắt đầu ở dependency SQL. Nếu chỉ tăng proxy timeout, request có thể tiếp tục chậm và làm cạn Servlet workers; cần đánh giá root cause và SLO.

## 11. Host, forwarded headers và path rewrite

Một reverse proxy thường thay đổi public và internal request:

~~~text
Public:  https://shop.example.test/api/orders
Internal: http://10.20.0.11:8080/shop/orders
                  ^ private HTTP hop
~~~

Cần xác minh:

- `Host` header mà Tomcat thực sự nhận.
- Public path được rewrite thế nào.
- `X-Forwarded-For`, `X-Forwarded-Proto` hoặc `Forwarded` có được proxy sanitize.
- Context path `/shop` có tồn tại trên node target không.
- Redirect `Location` trả về public URL hay internal URL.
- Session cookie `Path`/`Domain`/`Secure` có phù hợp.

### 11.1. RemoteIpValve và trust boundary

Tomcat có `RemoteIpValve` giúp map client IP và scheme từ trusted proxy headers. Nhưng forwarded headers là dữ liệu HTTP có thể bị attacker tạo nếu không bị edge lọc.

- Proxy đầu tiên đáng tin phải loại bỏ/ghi đè những forwarded headers đến từ client không tin cậy.
- Cấu hình `internalProxies`/`trustedProxies` khớp đường mạng thực.
- `request.isSecure()` và `getScheme()` phải được kiểm chứng qua public HTTPS.
- Khi `RemoteIpValve` thay đổi request attributes, `AccessLogValve` cần `requestAttributesEnabled="true"` nếu muốn dùng giá trị forwarded trong access log theo Tomcat docs.

### 11.2. Fragment minh họa trên external Tomcat

~~~xml
<!-- Cần thay proxy IP policy cho topology thật.
     Đây không phải server.xml hoàn chỉnh. -->
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       internalProxies="10\.20\.0\.[0-9]{1,3}" />

<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="requests"
       suffix=".log"
       requestAttributesEnabled="true"
       pattern="%t %a %m %U %s %D" />
~~~

Chỉ dùng regex nếu các máy `10.20.0.x` thật sự là proxy được phép; không gán trust cho toàn bộ private network. Pattern `%U` (path) tránh vô tình ghi query string qua `%r`/`%q`. `%a` vẫn là personal data trong nhiều quy định, nên phải có retention/access controls.

## 12. Tomcat Connector: tiến trình còn sống nhưng HTTP không dùng được

Khi LB→Tomcat đã tới host, kiểm tra HTTP Connector:

- Tomcat process có còn và đang lắng nghe đúng `address:port`?
- `server.xml` có đúng `Service/Connector` và protocol?
- Listener bind sai IP hay port đã bị chiếm?
- JVM/app có crash/restart sau container startup?
- HTTP/1.1 ↔ HTTPS ↔ AJP bị cấu hình nhầm?
- Cổng upstream của LB có cập nhật khi rollout/scale-in không?
- Request line/header parsing có fail với specific clients?

Ví dụ `server.xml` fragment:

~~~xml
<Connector port="8080"
           address="10.20.0.11"
           protocol="HTTP/1.1"
           connectionTimeout="20000"
           keepAliveTimeout="10000"
           maxConnections="4000"
           maxThreads="200"
           acceptCount="100" />
~~~

Các con số minh họa, không phải chuẩn tuning production. Với embedded Spring Boot, Connector do Boot factory sở hữu và có thể được cấu hình bằng `server.tomcat.*`/customizer; với WAR trong external Tomcat, Connector bên ngoài không tự thay theo `application.yml` của WAR.

### 12.1. Các kiểu sai protocol

| LB gửi | Tomcat cổng đang nghe | Biểu hiện |
|---|---|---|
| HTTPS | HTTP plaintext | TLS handshake fail / wrong version |
| HTTP | HTTPS | Không nhận HTTP response hợp lệ |
| HTTP | AJP | Proxy failure hoặc phản hồi protocol không đúng |
| AJP | HTTP | Không giao tiếp được |
| HTTP đúng nhưng Context path sai | HTTP Connector | 404/redirect sai, không phải TCP error |

Với AJP, cần quản lý `secretRequired`, bind/internal exposure và proxy configuration đúng theo Tomcat version. **Không công khai AJP Connector** cho client Internet.

## 13. Phân biệt maxThreads, maxConnections và acceptCount

Ba khái niệm khác nhau:

| Thuộc tính | Định nghĩa | Nếu tới giới hạn |
|---|---|---|
| `maxThreads` | Trần request-processing threads do Connector nội bộ quản lý | Requests có thể phải đợi worker |
| `maxConnections` | Số concurrent connections được Connector quản lý | Không thể tiếp nhận/xử lý vô hạn connections |
| `acceptCount` | OS listen backlog khi Connector không nhận được thêm connections ngay | New connects có thể đợi/bị từ chối |
| `Executor.maxThreads` | Pool dùng chung khi Connector tham chiếu Executor | Thay thế limit thread nội bộ Connector |
| `connectionTimeout` | Thời hạn đợi initial request line sau accept | Không phải deadline business controller |

~~~mermaid
flowchart LR
    CL["Clients"] --> OS["OS listen backlog"]
    OS --> CON["Connector sockets / maxConnections"]
    CON --> TH["Worker pool / Executor"]
    TH --> APP["Application / DB"]
~~~

Sơ đồ mang tính khái niệm; Tomcat NIO xử lý keep-alive/async có chi tiết khác “một request = một socket = một thread”.

### 13.1. Connector dùng shared Executor

Nếu `Connector.executor` trỏ đến `<Executor>`, nhiều thuộc tính thread pool của Connector **bị bỏ qua**. Tomcat có thể báo `maxThreads=-1` qua JMX trong trường hợp này để biểu thị worker limit đến từ Executor.

**Đừng tăng `maxThreads` trên Connector rồi tuyên bố đã giải quyết saturation** khi thực tế dùng Executor chung.

### 13.2. Session, keepalive và connection không đồng nhất

Một keep-alive connection có thể phục vụ nhiều requests, một client có thể mở nhiều connections, còn một Servlet session có thể tồn tại qua nhiều TCP connections. Không dùng `activeConnections` như số người dùng hoặc số session.

## 14. Tomcat HTTP parser và request limits

Connector có thể trả lỗi **trước khi request đến Servlet**:

- Request line/method/target không hợp lệ.
- Header quá lớn hoặc số headers vượt giới hạn.
- Invalid percent-encoding hoặc path characters.
- Form parameters vượt `maxParameterCount` hoặc form-size constraint.
- Body đọc dở/connection bị abort.
- Sai encoding, HTTP method không hỗ trợ ở ứng dụng.
- Reverse proxy rewrite URL khác Tomcat parser expectations.

Nếu request không vào access log, **không tự kết luận nó chưa tới Tomcat**: AccessLogValve có thể không ghi một số trường hợp parser failure, có thể bị lọc, hoặc file nằm chỗ khác. Kiểm tra cả Connector/network logs và metrics.

### 14.1. Không nhầm connectionTimeout với controller timeout

`connectionTimeout` chủ yếu liên quan việc đọc phần đầu của request sau khi connection được accept. Một SQL query treo 30 giây sau khi Servlet được gọi **không tự bị hủy** chỉ vì `connectionTimeout="5000"`.

| Timeout | Lớp |
|---|---|
| Client total timeout | HTTP client |
| LB connect timeout | LB→backend TCP |
| LB read/upstream timeout | LB đợi backend response |
| Tomcat connectionTimeout | Phần đầu request/connection |
| Tomcat keepAliveTimeout | Request tiếp theo trên connection idle |
| Servlet async timeout | AsyncContext lifecycle |
| JDBC connect/query/socket timeout | Database driver/pool |
| Application deadline | Business logic, cancellation |

Không đặt tất cả timeouts cùng một số mà không hiểu transaction deadline. Một client timeout có thể retry và tạo side effect trùng nếu app thiếu idempotency.

## 15. Tầng Mapper: Engine, Host, Context và Servlet

Nếu HTTP được Tomcat nhận nhưng trả 404/redirect sai, ưu tiên kiểm tra path mapping:

~~~text
Connector 8080
   |
   v
Engine Catalina
   |
   v
Host shop.internal
   |
   v
Context /shop (WAR)
   |
   v
Servlet /orders/*
~~~

### 15.1. Những nguồn 404 khác nhau

- LB rewrite `/api/shop/orders` thành `/orders` nhưng app cần `/shop/orders`.
- `Host` header không khớp `<Host name>`; rơi vào defaultHost/vhost khác.
- WAR deploy thành `/shop-v2` do tên artifact, không phải `/shop`.
- Context startup thất bại nên không có webapp phục vụ.
- Servlet mapping `/orders/*` khác endpoint thực `/order/*`.
- Filter/security hoặc application cố ý che resource bằng 404.
- Static resource không có trong WAR; DefaultServlet settings.
- Parallel deployment có version khác hoặc WAR cũ vẫn đang nhận request.

### 15.2. Kiểm chứng mapping không cần sửa code

1. Gửi GET tới health endpoint **cụ thể trong Context**, không chỉ `/`.
2. Xác định target node trong LB logs.
3. Kiểm tra Tomcat Context startup logs và deployment status.
4. Kiểm tra effective Host/defaultHost/Context path.
5. So response từ public path và internal path đã chuẩn hóa.
6. Xem `Location` khi có 301/302/307/308.
7. Nếu dùng annotations/`web.xml`/SCI, xác minh WAR được scan/initialize đúng.

**Tomcat 404 và Spring MVC 404 đều có thể trông giống nhau.** Dùng response owner/log/trace để biết request đã đi tới Servlet/controller hay chưa.

## 16. Tầng Container security: Valves, Filters, Realm và Session

Nếu request qua Connector/Context nhưng gặp 401/403/login loop:

- `RemoteIpValve`, access-control Valve hoặc WAF có chặn IP không?
- Authentication có dùng Tomcat Realm, Spring Security FilterChain hay cả hai?
- Servlet `<security-constraint>` có yêu cầu role?
- CSRF token hoặc session ID có hợp lệ?
- Cookie `Path`, `Domain`, `Secure`, `SameSite` đúng public URL không?
- Load balancer sticky route có làm request sang node không có session?
- Login session ID rotation có được LB/cookie xử lý?
- Timeout/session replication/store có gây invalidation sớm?

### 16.1. Ma trận kiểm tra an toàn

| Kịch bản | Hướng suy luận |
|---|---|
| Không gửi cookie → 401 | Có thể đúng yêu cầu auth |
| User có session đúng vẫn 401 | Cookie không được gửi, session expired, node đổi, identity config |
| GET pass, POST 403 | CSRF/method constraints/security filters |
| 403 chỉ một IP/network | RemoteCIDR Valve, WAF, allowlist |
| HTTP hoạt động, HTTPS login loop | Cookie Secure, forwarded scheme, redirects |
| Chỉ sau failover user logout | Không replicate/shared-store session |
| Admin/Manager page 403 | Manager restrictions và roles, không bypass |

Không tắt authentication/CSRF hoặc mở Manager để “chẩn đoán nhanh”. Dùng test account và security event đã ẩn PII, kiểm tra cấu hình quyền tại tầng đang chặn.

## 17. Tầng Servlet/ứng dụng: truy dấu request đã vào code chưa?

Khi đã chứng minh request vượt qua Connector, Host và Filters, cần xác định:

1. Nó có tới `Servlet.service`/controller handler không?
2. Input validation hay authentication middleware có từ chối không?
3. Exception nào được ném, có handler nào map thành 4xx/5xx?
4. Có gọi DB/cache/external service không, tổng thời gian bao nhiêu?
5. Có thread bị block/lock hoặc queue ngoài Servlet workers không?
6. Response đã commit trước khi exception xảy ra chưa?
7. Retry logic có làm số downstream calls tăng không?

### 17.1. Dùng request ID thay vì session ID

Ví dụ log **đã sanitize**:

~~~text
time=2026-11-28T14:12:08Z
request_id=req-7bf2
node=tomcat-b
route=GET:/shop/orders
status=504_seen_at_edge
app_stage=fetch-order
dependency=orders-db
duration_ms=11840
error_category=db_timeout
~~~

Một request ID phải được tạo hoặc chuẩn hóa tại trust boundary; nếu client tự gửi mã tùy ý, không được dùng nó làm credential/quyền truy cập và nên sanitize trước log. Khi correlation context được truyền qua asynchronous executor, cần explicit context propagation; thread-local logging context có thể mất khi đổi thread.

### 17.2. Phân biệt lỗi do app và lỗi do container

| Log/trace | Cách diễn giải |
|---|---|
| Servlet exception với request ID | Request đã vào app hoặc filter |
| Filter trả 403 trước Servlet | Không cần debug handler business |
| Context deployment fail | Endpoint có thể 404/503 dù JVM còn |
| Application log không có request ID | Có thể chưa tới app **hoặc** chưa instrument đủ |
| AccessLogValve có status 200 nhưng client 504 | Có thể proxy timeout trước khi Tomcat hoàn tất |
| DB pool borrow wait tăng | Latency có thể xuất phát từ downstream resource contention |

Đọc cả **timestamp và node ID**, không dùng log ở một node để giải thích request thực sự được LB gửi tới node khác.

## 18. Thread dump: nhìn request đang chờ gì?

Khi Tomcat trả lời chậm nhưng CPU có thể cao hoặc thấp, thread dump giúp nhận diện:

- Servlet worker trong JDBC socket read.
- Thread chờ borrow DB connection pool.
- Blocking HTTP client call.
- `synchronized`/lock contention.
- Thread deadlock (nếu JVM phát hiện).
- Thread đang chạy CPU-bound handler.
- Tomcat acceptor/poller threads và executor worker pool.

### 18.1. Read-only diagnostics khi được phép

~~~bash
# Liệt kê JVM để chọn đúng PID và quyền sở hữu.
jcmd -l

# Một snapshot thread stack; có thể có overhead và dữ liệu nhạy cảm.
jcmd <JAVA_PID> Thread.print -l
~~~

`<JAVA_PID>` là placeholder, **không copy dấu ngoặc nhọn vào shell như một lệnh chạy thật**. Trên JDK/OS khác, cú pháp và flags có thể thay đổi.

Thu nhiều snapshots cách nhau khoảng ngắn **khi chính sách production cho phép**, so xem threads đứng ở cùng stack/lock hay đang tiến triển. Không kết luận deadlock chỉ vì một thread ở `WAITING`: nhiều thread pool workers idle bình thường.

### 18.2. Các dấu hiệu diễn giải

| Dấu hiệu | Giả thuyết | Kiểm chứng bổ sung |
|---|---|---|
| Nhiều threads ở JDBC execute/read | Slow SQL, DB/network | DB waits, query tracing |
| Pool borrow wait | Hết connections/leak/long transactions | Hikari/JDBC pool metrics |
| BLOCKED cùng một monitor | Lock contention | Lock owner và code path |
| CPU 100%, nhiều RUNNABLE ở cùng method | Hot loop/serialization/computation | CPU profiling/JFR trong phạm vi cho phép |
| Chủ yếu workers WAITING, nhưng client timeout | Có thể lỗi trước app hoặc pool khác | LB/Connector/network/async metrics |
| Threads tăng không giảm | Thread leak hoặc load/tuning | Thread count history, classloader/lifecycle |

**Thread dump có thể chứa tên lớp, query, URLs và PII trong stack/message context**. Lưu ở nơi có quyền, thời hạn retention và chỉ chia sẻ bản đã xử lý.

## 19. JVM: CPU, GC, heap, Metaspace và OOM

Một Tomcat process còn sống vẫn có thể **ngừng phục vụ hiệu quả** do GC pause, CPU starvation, memory pressure hoặc exhausted native resources.

Phân biệt các hiện tượng:

| Hiện tượng | Dấu hiệu | Phép kiểm tra tiếp |
|---|---|---|
| JVM CPU cao liên tục | p99 tăng, process CPU saturation | CPU profiling/JFR theo policy |
| GC pause dài | Latency spike đồng thời nhiều endpoints | GC logs, pause histogram |
| Heap đầy, frequent major GC | Throughput giảm, allocation pressure | Heap usage/trend, allocation profiling |
| `java.lang.OutOfMemoryError: Java heap space` | JVM có thể fail/chậm | Heap configuration, dumps được duyệt |
| `OutOfMemoryError: Metaspace` | Class metadata/classloader churn | Class count, redeploy history |
| Container `OOMKilled` | Process bị kernel/cgroup kill, restart | Orchestrator events, RSS/limits |
| Native/direct memory exhaustion | Heap bình thường nhưng RSS/alloc fail | Direct buffer metrics, NMT nếu bật |
| Thread exhaustion | Không tạo thread mới/requests kẹt | Thread count, OS process limits |

### 19.1. JVM metrics không thay OS metrics

- `-Xmx` giới hạn **Java heap** chứ không phải toàn bộ RSS của JVM.
- Metaspace, direct buffers, code cache, stacks và native memory dùng bộ nhớ ngoài heap.
- Container memory limit có thể bị vượt dù Java heap chưa chạm `-Xmx`.
- CPU throttling do cgroup có thể làm heartbeat/health checks chậm mà CPU nhìn từ một metric đơn lẻ có vẻ chưa đầy.

Đừng chỉ “tăng heap” vì thấy 503/timeout. Nếu vấn đề là JDBC pool waiting hoặc proxy routing, tăng `-Xmx` không chữa tận gốc.

### 19.2. Lệnh chẩn đoán nhẹ trước

~~~bash
# Chọn đúng JVM PID và kiểm tra được quyền thao tác.
jcmd -l

# Thông tin heap (không phải full heap dump).
jcmd <JAVA_PID> GC.heap_info

# Thông tin runtime/JVM, nếu được phép.
jcmd <JAVA_PID> VM.flags
~~~

`jcmd` có thể tạo overhead, đặc biệt với các lệnh nặng như `GC.class_histogram`, JFR và heap dump. Tránh dump heap của production chỉ vì một request chậm; heap dump có thể gây pause/lấp đầy disk và chứa credentials/PII.

### 19.3. Khi nào lấy heap dump?

Chỉ khi có giả thuyết memory leak/retained objects, đủ dung lượng an toàn, quyền và incident procedure. Đặt đường dẫn dump được bảo vệ, xác định cách chia sẻ/retention và cleanup. Nếu JVM bị **OOMKilled bởi kernel**, có thể không có Java `OutOfMemoryError` hay dump; xem cgroup/kubernetes events thay vì mặc định tìm HPROF.

## 20. Tầng dependency: DB, cache, queue và external APIs

Khi request đã tới application và thread stack cho thấy đang chờ downstream, hướng điều tra chuyển khỏi Connector.

~~~mermaid
flowchart TD
    R["HTTP request"] --> S["Servlet/service"]
    S --> POOL["JDBC connection pool"]
    POOL --> DB["Database"]
    S --> CACHE["Redis/cache"]
    S --> API["HTTP client / upstream API"]
    S --> MQ["Queue/message broker"]
    DB --> LAT["Latency / errors / pool waits"]
    CACHE --> LAT
    API --> LAT
    MQ --> LAT
~~~

### 20.1. JDBC: chờ pool khác với slow SQL

| Dấu hiệu | Giả thuyết | Evidence |
|---|---|---|
| Connection acquire timeout | Pool hết free connections | active/idle/pending, leak/long txn |
| Query mất 20s | SQL slow, lock, network DB | DB execution plan, lock waits |
| DB connect refused | DB endpoint/listener hoặc ACL | DB host/port/network diagnostics |
| Chỉ một node lỗi DB | Node DNS/route/firewall/credential mismatch | Per-node config/connection test |
| DB latency tăng sau deploy | Query regression/schema/transaction load | Tracing/query metrics |
| Pool active luôn max nhưng DB CPU thấp | App giữ connections quá lâu/leak | Thread dumps, transaction boundaries |

**Tomcat maxThreads và JDBC maximumPoolSize khác nhau.** Nếu 200 Servlet workers nhưng chỉ 20 DB connections, app có thể bị queue ở pool dù Tomcat còn nhận request.

### 20.2. Cache và session store

Redis/cache timeout có thể khiến login, cart hoặc auth bị chậm/lỗi dù MySQL vẫn khỏe. Cần kiểm tra latency, evictions, TTL, reconnect storms và serialization compatibility. Không xóa cache ở production để “test” mà chưa đánh giá user impact.

### 20.3. External HTTP calls

Client HTTP có connect timeout và read/response timeout riêng. Khi các upstream calls cùng bị chậm, phải kiểm tra DNS, TLS, circuit breaker, retries và pool connections ở **chiều Tomcat đi ra**, không chỉ đường client vào.

### 20.4. Retry storm

~~~text
DB slow -> App waits
    -> LB 504 -> Client retries
    -> App starts more DB queries
    -> DB becomes slower
    -> More 504
~~~

Mitigation có thể gồm rate limit, bounded retries với jitter, circuit breaker, load shedding và idempotency. Thay đổi production phải theo incident commander/change protocol; không thêm retry vô hạn.

## 21. OS và container limits: tiến trình khỏe “trên giấy”

Những chỉ số cần xem ngoài JVM:

- CPU quota/cgroup throttling.
- RSS, container memory limit và OOM events.
- Open file descriptors và process/thread limits.
- Socket state: ESTABLISHED, TIME_WAIT, SYN backlog.
- Disk usage/inodes và khả năng ghi logs/temp/uploads.
- Network RX/TX drops, retransmission, connection tracking.
- DNS resolver/cgroup namespace khác nhau giữa host và container.
- Node/pod rescheduling, readiness/liveness probes và termination grace period.

Ví dụ read-only trên Linux lab:

~~~bash
# Quá trình lắng nghe, không giả định PID từ tên file.
ss -lntp

# Dung lượng filesystem và inode.
df -h
df -i

# File descriptor limits của shell hiện tại,
# không nhất thiết là limits của JVM service:
ulimit -n
~~~

`ulimit -n` ở shell người vận hành **không chứng minh** limit JVM chạy bằng systemd/container giống vậy. Cần kiểm tra effective process/service limits theo policy.

### 21.1. Một kiểu lỗi khó nhận ra

Tomcat có thể tiếp tục trả `/health/live` nhưng upload requests trả 500 vì thư mục temp đầy. Hoặc access logs không ghi vì `logs/` hết quyền/dung lượng trong khi Servlet vẫn hoạt động. Không kết luận “không có request” chỉ vì log file ngừng tăng.

### 21.2. Kubernetes/container context

Lệnh quan sát (chỉ trong namespace được cấp quyền):

~~~bash
kubectl get pods -n shop-staging -o wide
kubectl describe pod shop-tomcat-0 -n shop-staging
kubectl logs shop-tomcat-0 -n shop-staging --since=15m
~~~

Đây là ví dụ cho lab/staging, không phải tên Pod có thật. Log có thể chứa PII; chỉ xem/giữ trong phạm vi được phép. Quan sát `RESTARTS`, readiness transitions, image/version, `OOMKilled` và liveness probe failures. Pod Ready không đồng nghĩa database, session replication hoặc ứng dụng nghiệp vụ luôn khỏe.

## 22. Đọc log Tomcat đúng lớp và đúng thời gian

Tomcat có nhiều nguồn log khác nhau:

| Nguồn | Ghi gì? | Giới hạn |
|---|---|---|
| `catalina`/JULI lifecycle logs | Khởi động Engine/Host/Context, warnings/errors | Không phải per-request đầy đủ |
| `localhost`/webapp-related logs | Deployment/lỗi Context theo cấu hình | Có thể không ghi request thành công |
| `AccessLogValve` | Method/path/status/duration của HTTP requests | Chỉ biết những gì Valve ghi, không đủ root cause |
| Application logs | Handler/service/business/stack traces | Có thể thiếu requests bị chặn trước app |
| Proxy/LB logs | Downstream/upstream status/latency/target | Có thể không thấy lỗi bên trong Servlet |
| JVM GC/JFR diagnostics | Pauses, CPU/alloc/threads | Không gắn request ID tự động |
| DB/cache logs/metrics | Downstream operation state | Không nhất thiết có trace ID |

### 22.1. AccessLogValve mẫu hạn chế dữ liệu nhạy cảm

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="requests"
       suffix=".log"
       pattern="%t %a %m %U %s %D" />
~~~

- `%t` thời gian.
- `%a` client address theo ngữ cảnh Valve/access-log config.
- `%m` HTTP method.
- `%U` URL path **không gồm query**.
- `%s` response status.
- `%D` elapsed request processing time (milliseconds theo docs Tomcat 10.1).

Không log `%S` (session ID), full request headers/cookies hoặc `%q` khi có thể chứa token/PII. Khi có `RemoteIpValve`, xem `requestAttributesEnabled` trong `AccessLogValve` để chọn đúng client address ở log.

### 22.2. Đọc timeline thay vì tìm một exception “đẹp”

Ví dụ:

~~~text
14:00:00 deploy build b72
14:00:15 DB connection acquisition p99 tăng
14:00:23 Servlet busy threads đạt ngưỡng
14:00:28 LB upstream read timeout bắt đầu
14:00:30 User-facing 504 tăng
14:01:10 client retries làm traffic tăng thêm
~~~

Đây là timeline minh họa. Nếu chỉ xem lỗi Tomcat cuối chuỗi, dễ sửa sai chỗ. Timestamp phải cùng timezone hoặc chuyển về UTC, đồng hồ đồng bộ và hiểu buffering của logs.

## 23. Tracing và đo thời gian từng hop

Một request có thể được chia thành:

~~~text
total_client
  ├── DNS + connect + TLS (client -> edge)
  ├── edge routing/queue
  ├── LB -> upstream connect
  ├── Tomcat request parsing/queue
  ├── Filter/auth
  ├── business code
  │     ├── DB borrow wait
  │     ├── SQL execution
  │     └── external API latency
  └── response serialization/network
~~~

Đừng cộng các metric có semantics chồng lấn (ví dụ `curl time_starttransfer` là mốc từ start, không phải riêng upstream time).

### 23.1. Span và request ID

- Dùng W3C Trace Context (traceparent) theo instrumentation đã triển khai.
- Normalize/sanitize incoming trace IDs; không dùng chúng làm authentication.
- Gắn node ID, release, route template, status và dependency call category.
- Không đưa raw user ID/token/session vào span attributes.
- Với async jobs, cần truyền context giữa threads/processes theo cách được framework hỗ trợ.

### 23.2. Phân biệt Queueing với processing

Một trace chỉ bắt đầu khi vào controller có thể bỏ qua thời gian LB queue, Tomcat backlog hoặc Filter trước handler. Nếu client thấy 12s nhưng app trace chỉ 1s, đừng vội bảo app không vấn đề: cần so edge/upstream/network and clock alignment.

## 24. Thử nghiệm phân tách ranh giới bằng phương pháp so sánh

Khi chưa có root cause, chọn ít nhất một cặp đối chứng giữ tối đa các biến còn lại:

| Đối chứng | Giữ nguyên | Khác biệt cần đo |
|---|---|---|
| Public URL vs approved direct upstream | Method/path/body/Host | LB/rewrite/TLS/upstream hop |
| Node A vs node B | Release/route | Host-specific config/network/GC |
| New release vs previous release | Traffic/test fixtures | Regression/dependency/API |
| HTTP vs HTTPS | Application route | TLS/proxy/scheme headers |
| IPv4 vs IPv6 | Hostname/endpoint | AAAA/IPv6 routing |
| Authenticated vs anonymous | Route/method | Session/CSRF/Realm/Filter |
| Read-only vs write | Dependency | DB locks/transactions/idempotency |
| Health endpoint vs business endpoint | Public path | App/dependency-specific behavior |

### 24.1. “Thay một biến” là ưu tiên, không phải quy tắc tuyệt đối

Trong production, LB tự cân bằng sang node khác, autoscaler tạo instance mới, cache thay đổi hoặc DB traffic biến động. Ghi rõ thay đổi đồng thời và độ tin cậy của phép so sánh. Tránh tạo nhiều cấu hình test khác nhau trong incident rồi không thể biết thay đổi nào giúp khôi phục.

## 25. Đọc metrics Tomcat qua JMX đúng đối tượng

Một số ObjectNames thường gặp (phụ thuộc version, Connector, service, domain và Executor):

~~~text
Catalina:type=ThreadPool,name="http-nio-8080"
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
Catalina:type=Manager,host=...,context=...
~~~

Metrics hữu ích:

- `currentThreadsBusy`, `currentThreadCount` với platform-worker pools.
- Connection count/`maxConnections` theo Connector/ProtocolHandler.
- RequestCount, ErrorCount, ProcessingTime (đọc đúng đơn vị).
- Session active count, create/expire counters.
- Servlet/Context processing errors.
- JDBC pool metrics bên framework/provider.
- GC pauses, heap/non-heap, classloading.
- OS CPU/RSS/FD và LB upstream latencies.

Nếu shared Executor hoặc virtual threads, metric Connector `maxThreads` có thể không phản ánh workers thực; cần đọc Executor/runtime thread model. JMX remote phải được bảo vệ bằng authentication, encryption và network ACL; không expose public port chỉ để debug.

### 25.1. Dashboard tối thiểu cho triage

| Biểu đồ | Câu hỏi |
|---|---|
| LB 4xx/5xx chia theo target | Lỗi ở tất cả nodes hay một node? |
| Upstream connect/read latency | Tắc trước HTTP hay khi chờ app? |
| Tomcat busy threads/connection | Connector saturated? |
| JVM GC pause/CPU/RSS | JVM đang stall hay OOM? |
| DB active/idle/waiters | Pool/SQL bottleneck? |
| Route-level p95/p99 | Endpoint nào bắt đầu chậm? |
| Deployment/config events | Lỗi trùng mốc thay đổi? |
| Session/login errors | Cookies/SSO/failover? |

## 26. Khi nào rollback, khi nào restart, khi nào tiếp tục chẩn đoán?

### 26.1. Giảm tác động trước nhưng không mù quáng

Nếu có bằng chứng rõ new release gây 5xx ngay sau rollout, rollback/canary traffic shift có thể giảm lỗi nhanh. Nếu DB primary đang hỏng, rollback app có thể không giúp. Nếu node bị `OOMKilled` lặp lại, restart không giải quyết memory leak và có thể tạo restart storm.

Trước một thay đổi lớn:

1. Xác định decision owner/incident commander theo quy trình tổ chức.
2. Lưu timeline, release/config diff/metrics cần thiết.
3. Tính blast radius và rollback risk.
4. Chọn biện pháp giảm tác động có thể đảo ngược: giảm traffic vào bad node, disable feature flag có chứng cứ, hạn chế retries, rollback release.
5. Thực hiện theo change authority được cấp; đo error/latency sau hành động.
6. Không xóa logs/dumps hoặc chặn hết monitoring chỉ vì muốn “dọn máy”.

### 26.2. Restart là mitigation, không phải diagnosis

Restart có thể:

- Làm mất sessions in-memory.
- Che mất thread deadlock/queue/leak state.
- Xóa timing evidence.
- Gây cold cache/DB connection storm.
- Làm container health flapping mạnh hơn.

Nếu cần restart để phục vụ người dùng, ghi nhận quyết định và thu snapshot ít xâm lấn khi còn an toàn, rồi điều tra root cause sau khi ổn định.

## 27. Case study 1: 502 vì upstream Connection refused

**Bối cảnh giả định:** Sau deploy, khoảng 25% requests tới `/shop/orders` nhận 502, các request còn lại 200.

~~~text
Public: GET /shop/orders -> 502
LB target set: A, B, C, D
LB error: connect() refused to 10.20.0.13:8080
Tomcat C PID: running
ss -lntp on C: 127.0.0.1:8080 LISTEN
Tomcat A/B/D: 10.20.0.x:8080 LISTEN
~~~

### 27.1. Khoanh vùng

1. DNS public và TLS pass trên cùng vantage.
2. LB target history cho thấy lỗi chủ yếu node C.
3. LB→C connect refused: chưa đủ để debug Servlet.
4. `ss` chứng minh C chỉ bind loopback nên LB ở host khác không kết nối được.
5. Đây là **Connector address/interface configuration**, không phải business exception.

### 27.2. Khôi phục và nghiệm thu

- Theo quy trình được duyệt, loại C khỏi traffic trong khi sửa cấu hình bind/firewall phù hợp.
- Không đơn giản chuyển Connector thành `0.0.0.0` nếu có nguy cơ public exposure; dùng private NIC và ACL.
- Khởi động lại/áp dụng cấu hình container theo procedure.
- Xác minh LB→C connect, HTTP Context readiness, một request business read-only.
- Đưa C trở lại pool theo canary; theo dõi 502/latency/target balance.
- Bổ sung preflight kiểm tra effective listener address sau deploy.

**Bài học:** Process đang sống và Connector đang nghe port không chứng minh interface mà LB cần có listener.

## 28. Case study 2: 504 do database pool wait

**Bối cảnh giả định:** Requests `GET /shop/orders` đột ngột có p99 lớn hơn 10 giây; LB upstream read timeout là 10 giây.

~~~text
LB: status=504 upstream_read_timeout=10s
Tomcat: busy workers increased to limit
JVM: CPU moderate, GC pauses normal
Thread dumps: many request threads waiting for JDBC pool
DB pool: active=20, pending=170
DB slow query/locks: increased since 14:04
Deploy event: new query path enabled at 14:03
~~~

### 28.1. Suy luận từng tầng

1. DNS/TCP/TLS pass.
2. LB connect tới Tomcat thành công; timeout xảy ra khi chờ response.
3. Tomcat Connector có requests in flight; không phải route 404.
4. Thread dump nhiều workers đợi pool: có thể tắc ở dependency.
5. DB metrics có slow queries/locks tương ứng thời điểm.
6. Feature/release mới trùng timing nên cần kiểm tra query regression; correlation chưa phải causation.

### 28.2. Giảm tác động

- Nếu có quyền, rollback/canary-disable query path gây regression sau khi đối chiếu.
- Giới hạn retries/concurrency để tránh storm theo incident procedure.
- Tối ưu query/transaction/lock sau khi có execution plan và DB owner review.
- Tăng `maxThreads` hay LB timeout **không thay thế sửa DB bottleneck**.
- Kiểm tra idempotency đối với requests đã timeout nhưng backend có thể vẫn hoàn tất.

### 28.3. Tiêu chí khôi phục

p99/error rates trở lại mục tiêu; JDBC pending về baseline; requests có deadline hợp lý; không có duplicate writes; query regression test được bổ sung.

## 29. Case study 3: 503 vì không có upstream healthy

**Bối cảnh giả định:** LB trả 503 sau rolling deployment. Các Tomcat processes đều có PID, nhưng readiness probe thất bại.

~~~text
LB: no healthy targets
LB probe: GET /health/ready -> 404
Tomcat Context: deployed at /shop
Working endpoint: /shop/health/ready -> 200
~~~

### 29.1. Khoanh vùng

1. Public DNS/TLS pass nên không cần thay certificate.
2. LB không chọn được target vì health check path không đúng Context.
3. Direct Tomcat `/shop/health/ready` pass, còn `/health/ready` 404.
4. Đây là **LB health routing/config** và Context path mismatch, không phải heap/memory leak.

### 29.2. Khôi phục

- Sửa health path theo đúng public/internal rewrite và ownership.
- Giữ readiness semantics đủ mạnh nhưng không biến liveness thành test mọi downstream dependency.
- Thêm deployment gate kiểm tra Context path trước rollout.
- Chỉ đưa targets trở lại pool khi ready, monitor 503 và traffic balance.

**Cẩn thận:** LB 503 còn có thể do overload/maintenance, và chính ứng dụng cũng có thể trả 503. Không quy mọi 503 về health path.

## 30. Case study 4: 404 do proxy rewrite sai Context

**Bối cảnh giả định:**

~~~text
Public request:
  GET https://shop.example.test/api/orders

LB rewrite currently:
  /api/orders -> /orders

Tomcat deployed:
  Context /shop
  Servlet mapping /orders

Expected upstream:
  /shop/orders
Actual upstream:
  /orders
~~~

### 30.1. Phép thử có đối chứng

- Public URL trả 404.
- Direct backend `GET /shop/orders` với Host thích hợp trả 200.
- Direct backend `GET /orders` trả 404.
- Tomcat logs cho thấy request vào Host nhưng không chọn `/shop` Context.

Không kết luận Servlet mapping sai khi bằng chứng cho thấy Context prefix đã bị strip.

### 30.2. Sửa an toàn

Chỉnh **một** rule rewrite ở proxy theo change control, test redirect/cookie Path/error route và regression tests cho các endpoints khác. Không sửa toàn bộ WAR Context path chỉ để phù hợp một rewrite rule nếu có nhiều clients phụ thuộc Context cũ.

## 31. Case study 5: HTTPS login loop do forwarded scheme/cookie

**Bối cảnh giả định:** `GET /shop` thành công nhưng login quay vòng 302 giữa HTTP và HTTPS sau khi đổi ingress.

~~~text
Browser public URL: https://shop.example.test/shop
LB terminates TLS
Tomcat Connector: internal HTTP
App observes scheme=http, isSecure=false
Redirect Location: http://shop.example.test/login
Session cookie: Secure/Path settings inconsistent
~~~

### 31.1. Khoanh vùng

1. Public TLS pass và chính Servlet/app phản hồi.
2. 302 redirect sai scheme xuất phát từ app/container không biết original HTTPS.
3. Xác minh trusted proxy headers: `X-Forwarded-Proto` hoặc `Forwarded`.
4. Kiểm tra `RemoteIpValve`/Spring forwarded headers và trust boundary.
5. Kiểm tra cookie `Secure`/`SameSite`/`Path` cùng authentication flow.
6. Test browser thật nếu SSO cross-site liên quan, vì `curl` không enforce SameSite như browser.

Không tin mọi forwarded headers hoặc bỏ cookie Secure để “chữa login loop”. Sửa proxy sanitization và container/framework config theo topology tin cậy.

## 32. Case study 6: chỉ một số người dùng mất session

**Bối cảnh giả định:** Giao diện hoạt động bình thường nhưng 10% users bị yêu cầu login lại khi một Tomcat node restart.

Cần xem:

- Tỷ lệ lỗi có trùng target node/zone?
- Session lưu RAM local, Tomcat Cluster hay external store?
- LB sticky route dựa `JSESSIONID.jvmRoute` hay cookie riêng?
- Session được replicate/đọc trên node mới chưa?
- Session attributes có Serializable/compatible không?
- Cookie/path/secure flags có làm browser không gửi lại?
- Replication channel, Redis/session store, auth framework health?

### 32.1. Test không tiết lộ token

Dùng test account và marker vô hại trong session trên staging, khởi tạo ở node A, chuyển sang B qua quy trình failover được duyệt, assert marker và auth state. **Không ghi raw JSESSIONID** hoặc session contents. Nếu marker không còn nhưng LB đã chuyển request đúng, đây không phải chỉ là lỗi load balancer.

### 32.2. Liên hệ khả dụng và tính nhất quán

Sticky session chỉ định tuyến bình thường về một node; session replication/store mới quyết định state tồn tại khi node đổi. Chưa thể tuyên bố RPO=0 nếu chưa kiểm thử cập nhật cuối bị mất đúng vào thời điểm A chết.

## 33. Runbook production: triage theo 10 bước

Dưới đây là mẫu quy trình có thể điều chỉnh theo quyền/incident policy của tổ chức.

### Bước 1 — Xác định mức độ khẩn cấp

- Incident severity, SLO/error budget bị ảnh hưởng, service owner.
- Pha hiện tại: mới phát hiện hay đang recovery?
- Có data loss/duplicate writes/security impact không?
- Ai có quyền thay đổi LB, Tomcat, DB và infrastructure?

### Bước 2 — Đóng băng hoặc ghi nhận thay đổi liên quan

Liệt kê deploy/config/cert/DNS/network/DB schema changes trong time window. Nếu có feature rollout đang diễn ra và gây tăng lỗi, incident owner quyết định pause/rollback theo risk review.

### Bước 3 — Tạo request tái hiện tối thiểu

Chọn endpoint được phép, method đúng, test account/fixture chuẩn bị sẵn, timeout hữu hạn. Thu public status, timing, request ID, node ID theo privacy rules.

### Bước 4 — Xác minh DNS, TCP, TLS

- DNS A/AAAA/CNAME/TTL và resolver view.
- TCP connect tới đúng IP/port và listener.
- TLS SNI/certificate/chain/expiry.
- Nếu fail, dừng sâu hơn vào Servlet cho request đó.

### Bước 5 — So LB và upstream

Xác minh target health, route/rewrite, upstream connection/read timeout, 502/503/504 generator. So request tương đương public vs approved direct node.

### Bước 6 — Kiểm tra Tomcat Connector/Context

- Listener/bind/protocol.
- Connections, busy workers/Executor, accept backlog.
- Context startup/deployment, Host/Servlet mappings.
- Access log có request không; trường nào được sanitize.

### Bước 7 — Kiểm tra Filter/Servlet/JVM

- Authentication/CSRF/cookie/session.
- Exceptions và application traces.
- JVM CPU/GC/heap/RSS.
- Thread dumps/JMX nếu phù hợp và có quyền.

### Bước 8 — Kiểm tra downstream

DB pool/waits/SQL, cache/Redis/session store, message queue, external HTTP clients, egress DNS/TLS. Xác định component đầu tiên trễ/lỗi với bằng chứng.

### Bước 9 — Mitigation có rollback và đo lại

Chọn biện pháp ít rủi ro nhất theo quyền: traffic shift, disable canary, rollback, shed load, scale có capacity, fix bad health rule. Đo user-visible error rate, p95/p99, session continuity sau hành động; không coi restart là root cause.

### Bước 10 — Lưu kết quả và hành động phòng ngừa

Viết timeline; phân biệt trigger, root cause, contributing factors, impact và detection gaps. Tạo alert, test regression, cải thiện runbook và hạn chế secret exposure trong artifacts.

## 34. Lab 1: DNS → TCP → TLS → HTTP

**Mục tiêu:** phân biệt lỗi DNS, không kết nối được TCP, TLS validation fail và HTTP response error.

**Phạm vi:** chỉ lab/staging được quản lý. Chuẩn bị một host tên `shop-staging.example.test` được ánh xạ tới hệ thống test do nhóm vận hành sở hữu, có HTTPS health endpoint hợp lệ. Các tên/IP trong bài là placeholders; không yêu cầu chạy lệnh tới chúng ngoài một lab đã provision.

### 34.1. Bước thực hiện

1. Ghi expected DNS records và upstream IP.
2. Chạy `getent ahosts` hoặc `dig`, so với expected records.
3. Chạy TCP connect probe tới target 443 trong thời hạn ngắn.
4. Chạy `openssl s_client` với `-servername` và certificate verification.
5. Chạy `curl` GET có `--connect-timeout`/`--max-time`.
6. So endpoint public với IP test bằng `--resolve` nhưng giữ URL hostname.
7. Ghi request method/path, HTTP status, connect/TLS/TTFB timing.
8. Đổi một yếu tố **trong môi trường lab** (ví dụ DNS test record sai, listener stop, certificate staging cố ý sai) và xem symptom khác nhau.
9. Khôi phục lab và xác minh health PASS.

### 34.2. Bảng kết quả mẫu

| Fault trong lab | Bằng chứng kỳ vọng | Lớp cần điều tra |
|---|---|---|
| DNS record không tồn tại | Resolver error, chưa có IP | DNS |
| Host đúng nhưng không listener | TCP refused | Listener/port |
| Network policy drop | Connect timeout | Route/ACL/network |
| Server trả cert sai SNI | TLS verification fail | TLS/SNI/certificate |
| TLS pass, HTTP 404 | Có response HTTP | Route/Context/application |
| TLS pass, HTTP 200 | Đường cơ bản tới endpoint hoạt động | Cần test chức năng thật |

**Bài học:** Không sửa Servlet để chữa một DNS NXDOMAIN hoặc certificate SAN mismatch.

## 35. Lab 2: proxy route sai và health check bị 503

Topology hai hop:

~~~text
Test client
    |
    v
Reverse proxy :443
    |
    v
Tomcat :8080, Context /shop
    |
    v
GET /shop/health/ready
~~~

### 35.1. Kịch bản A — rewrite path

1. Trong reverse proxy lab, tạo rule đưa `/api/orders` thành `/orders`.
2. Tomcat app thật chạy `/shop/orders`.
3. GET qua proxy trả 404; GET trực tiếp đúng Context trả 200.
4. Ghi evidence ở proxy access log, Tomcat AccessLogValve và Context startup logs.
5. Sửa rewrite thành `/shop/orders`, thử lại.
6. Kiểm tra thêm redirects và cookies nếu ứng dụng có authentication.

### 35.2. Kịch bản B — health path

1. LB probe nhầm `/health/ready` trong khi app ở `/shop/health/ready`.
2. Xác nhận LB đánh dấu target unhealthy.
3. Xác minh direct correct path 200 và wrong path 404.
4. Thay probe path bằng correct internal URL theo approval.
5. Đợi LB ghi nhận healthy, assert requests được route.
6. Viết regression test kiểm tra health path trong deploy contract.

### 35.3. Tiêu chí PASS

- Người học giải thích được tại sao 503 được tạo ở LB, còn 404 được thấy tại upstream probe.
- Không kết luận DB/GC lỗi khi evidence chỉ tới path mismatch.
- Không xóa Context hay disable health checks để che lỗi.

## 36. Lab 3: 504 do upstream chậm và nghẽn dependency

**Mục tiêu:** minh họa end-to-end timeout chain, không cần DB production. Dùng một mock dependency server nội bộ với bounded delay hoặc application lab đã chuẩn bị.

### 36.1. Topology

~~~text
Client timeout 5s
       |
       v
Reverse proxy timeout 7s
       |
       v
Tomcat lab app -> Fake downstream API delay 9s
~~~

Timeout values là **giả định để thực hành**, không phải SLO production.

### 36.2. Quy trình

1. Bật một endpoint test có thể tạo delay có giới hạn, không dùng token hoặc dữ liệu thật.
2. Giới hạn concurrency và tổng số requests để tránh DoS.
3. Gửi một request có client timeout 5 giây.
4. Ghi client timeout; Tomcat/app có thể vẫn tiếp tục xử lý.
5. Gửi request khác cho phép client chờ lâu hơn proxy; quan sát proxy có thể trả 504 tại 7 giây.
6. Trong app logs/tracing, ghi thời gian fake dependency và khi backend hoàn tất.
7. Thay dependency delay từ 9s xuống 100ms, đo response sau đó.
8. Thử một giới hạn concurrency nhỏ trong lab và xem queue/p99.
9. Kết thúc, tắt fault injection endpoint và dọn dữ liệu.

### 36.3. Tiêu chí PASS

- Phân biệt client timeout, proxy 504 và Tomcat `connectionTimeout`.
- Không mặc định “proxy 504” nghĩa Connector không accept được TCP.
- Biết vì sao retry không idempotent làm trầm trọng sự cố.
- Có timeline cùng timezone từ ít nhất hai lớp.
- Không tăng vô hạn `maxThreads` hoặc proxy timeout để né nguyên nhân.

## 37. Lab 4: JVM/Connector health và thread dump

**Mục tiêu:** quan sát sự khác biệt giữa workload CPU-bound, blocking dependency và idle workers bằng Tomcat lab, không tác động production.

### 37.1. Setup

- Một Tomcat test server có Context `/shop` và một endpoint tạo việc giả có giới hạn.
- Monitoring JVM CPU/GC, Connector busy threads, requests và latency.
- Quyền dùng `jcmd` trên test JVM.
- Không có workload ngoài lab.

### 37.2. Quan sát

1. Khi idle, ghi `currentThreadsBusy`, thread count, CPU và GC baseline.
2. Chạy bounded blocking fake downstream calls, ghi pending waits và thread dumps.
3. Chạy bounded CPU calculation, so CPU với latency/traces.
4. Nếu có shared Executor, xác định Executor MBean thay vì mặc định Connector `maxThreads`.
5. Kiểm tra một request với `jcmd Thread.print` trong lab, xác định stack đang chờ hay chạy.
6. Dừng workload, quan sát metrics trở về baseline.
7. Xác nhận threads/process/ports được dọn.

### 37.3. Hỏi đáp tự kiểm

- Nếu busy threads cao nhưng CPU thấp, những nguyên nhân nào có thể (DB waits, locks, network)?
- Nếu CPU cao nhưng busy threads thấp, có thể GC, background job hay task khác đang chạy không?
- Nếu memory RSS vượt container limit nhưng heap chưa đầy, còn thành phần native nào cần xem?
- Nếu JVM bị OOMKilled, tại sao có thể không xuất hiện Java OOME?
- Nếu worker pool dùng Executor hoặc virtual threads, vì sao cách diễn giải `maxThreads` thay đổi?

Không lấy heap dump trên JVM người dùng thật cho bài lab; chỉ dùng dữ liệu giả được phép.

## 38. Lab 5: session, authentication và cookie path

**Mục tiêu:** khoanh vùng login loop/403 và mất session giữa proxy/Servlet/Session Manager.

### 38.1. Kịch bản test

1. Dùng staging app có `/shop/login` và `/shop/profile`, test account vô hại.
2. Xác minh authentication response, cookie flags và redirect path qua HTTPS.
3. Kiểm tra app thấy `getScheme()`/`isSecure()` đúng sau proxy.
4. Dùng public URL và internal URL với Host/path nhất quán; **không in raw cookie**.
5. Tạo request GET/POST có CSRF test token theo framework; phân biệt 401 và 403.
6. Nếu có hai Tomcat nodes, kiểm tra sticky route/session store hoặc replication bằng session marker giả.
7. Thử planned failover trên lab, xem marker có được giữ.
8. Khôi phục cấu hình, xóa test accounts/cookies và đóng debug endpoints.

### 38.2. Kết quả cần ghi

| Chuyển đổi | Kết quả | Hướng phân tích |
|---|---|---|
| HTTP→HTTPS public | Redirect đúng public host/scheme | Proxy/RemoteIpValve |
| Login thành công | Session cookie đúng flags | Security/Servlet |
| Request tiếp theo | Cookie được browser gửi đúng Path | Cookie scope |
| POST với token invalid | 403 theo policy | CSRF |
| Node A→B | State đúng theo replication design | Session continuity |
| Logout | Session invalidated theo contract | App/security |

Nếu chỉ thử `curl`, cần ghi rõ không kiểm chứng đầy đủ browser SameSite policy. Với cross-site SSO, nên bổ sung browser automation khi có quyền.

## 39. Ma trận tra cứu nhanh: triệu chứng → phép thử tiếp theo

| Triệu chứng ban đầu | Phép thử ít xâm lấn tiếp theo | Không được kết luận vội |
|---|---|---|
| `Could not resolve host` | DNS A/AAAA/CNAME và resolver view | Tomcat sập |
| `Connection refused` | Kiểm tra listener IP:port và target group | Ứng dụng ném exception |
| Connect timeout | Network route/ACL, LB target health | Chỉ do DNS |
| TLS verify error | SNI/SAN/CA/chain/expiry | Bỏ kiểm tra chứng chỉ sẽ an toàn |
| TLS `wrong version number` | Đúng protocol với port không? | Servlet mapping sai |
| HTTP 502 | LB upstream connect/response logs | Tomcat chắc chắn đang down |
| HTTP 503 | Xác định ai tạo 503 và target healthy count | Chỉ do overload |
| HTTP 504 | So LB read timeout, Tomcat access log và DB trace | Chỉ do proxy quá ngắn |
| HTTP 404 | Host/Context/Servlet mapping và proxy rewrite | App code không tồn tại |
| HTTP 400 | Connector parsing/log và request bytes đã sanitize | Ứng dụng validation |
| HTTP 401 | Credential/session/auth chain | Network bị chặn |
| HTTP 403 | CSRF/Realm/Filter/WAF/RemoteCIDR | Mở tất cả quyền để test |
| HTTP 413 | Proxy limit, Tomcat form parsing, multipart | Một property sửa được hết |
| Login loop | Public scheme, forwarded headers, Cookie Path/SameSite | Chỉ cần tắt Secure cookie |
| 200 nhưng body sai | Cache/version/session/route-specific behavior | Sự cố đã kết thúc |
| p99 tăng, CPU thấp | Thread dump, JDBC wait, network latency | Phải tăng CPU |
| p99 tăng, CPU cao | GC logs, CPU sampling, hot code path | Phải tăng heap |
| Process restart liên tục | OOMKilled, probes, crash logs | JVM heap OOME chắc chắn |
| Có PID nhưng port không open | Connector startup/bind errors | App sẵn sàng |
| App log im lặng | LB/access log/Connector path, logging config | Request chưa tới host |
| Một pod lỗi | So version/config/port/network/CPU/GC | Phải rollback toàn hệ thống |
| Sau deploy mất session | Sticky/replication/store/cookie | Proxy route chắc chắn sai |
| Chỉ POST fail | CSRF/multipart/body limits/idempotency | TCP lỗi |
| Chỉ IPv6 fail | AAAA/IPv6 route/ACL | Tắt IPv6 tất cả nơi |
| Chỉ upload fail | Proxy size, temp disk, multipart parser | Business logic không liên quan |

Ma trận dùng để chọn **phép thử tiếp theo**, không thay incident investigation. Nếu có hai symptom xảy ra cùng thời điểm nhưng từ hai request paths, phải liên kết bằng timeline/node ID trước khi gom thành một nguyên nhân.

## 40. Checklist production trước và trong incident

### Chuẩn bị sẵn

- [ ] Sơ đồ request path từ client tới database có DNS, TLS termination, LB, Connector, Context và dependencies.
- [ ] Inventory các Host/Context/Connector/ports, app versions và owners.
- [ ] Biết health endpoints, readiness vs liveness semantics và LB threshold.
- [ ] Có correlation request ID đi qua proxy/Tomcat/app và downstream.
- [ ] Access logs chứa status, route, duration, node ID theo privacy policy.
- [ ] Có dashboard errors, latency p95/p99, traffic, saturation.
- [ ] Có metric Connector workers/connections/Executor, JVM CPU/GC/RSS.
- [ ] Có metric DB pool active/idle/pending, slow queries và cache/session store.
- [ ] Có policy bảo vệ diagnostics/heap/thread dumps và phân quyền JMX.
- [ ] Có runbook rollback/canary, health test, session drain và escalation.
- [ ] Có synthetic test cho public HTTPS, business read-only và authentication.
- [ ] Có alert khi LB unhealthy targets tăng hoặc Tomcat Context không start.

### Khi sự cố diễn ra

- [ ] Ghi time window, timezone, user impact, route, request ID, release và node.
- [ ] Không đoán root cause chỉ từ một HTTP status.
- [ ] Xác định DNS/TCP/TLS trước khi đi sâu Servlet.
- [ ] So public route và approved direct upstream với request tương đương.
- [ ] Xác định response 502/503/504 do lớp nào tạo.
- [ ] Kiểm tra Listener bind, protocol, health target và proxy rewrite.
- [ ] Kiểm tra Context/Host/Servlet mapping, Filter/Realm/session.
- [ ] So app logs với proxy/access logs theo cùng request/timestamp.
- [ ] Kiểm tra JVM threads/GC/memory chỉ khi evidence chỉ hướng đó.
- [ ] Kiểm tra dependencies và connection pools nếu threads đang chờ.
- [ ] Phân biệt client/proxy/Connector/Servlet/DB timeouts.
- [ ] Không tắt TLS verification, auth/CSRF hoặc công khai AJP/JMX để debug.
- [ ] Không in cookie, token, raw session ID hoặc confidential request body.
- [ ] Các lệnh thử nghiệm đều có timeout/phạm vi được phép và tránh production load.
- [ ] Mitigation được người có thẩm quyền quyết định và có rollback.
- [ ] Đo user-visible health và error rate sau mỗi thay đổi.

### Sau khôi phục

- [ ] Biết **trigger**, **root cause** và contributing factors với evidence.
- [ ] Có timeline “last known good → first bad → mitigation → recovered”.
- [ ] Có test regression cho routing/timeout/Servlet hoặc dependency root cause.
- [ ] Có kế hoạch bổ sung metrics/traces nếu lần này thiếu bằng chứng.
- [ ] Rà soát logs/dumps đã lưu với retention/access policy.
- [ ] Không coi restart hoặc rollback là giải thích root cause.
- [ ] Cập nhật runbook, ownership và cảnh báo theo bài học thực tế.

## 41. Mẫu postmortem và báo cáo khoanh vùng

~~~markdown
# Incident Review: INC-EXAMPLE

## Tác động
- Service / SLO:
- Thời điểm bắt đầu/kết thúc (UTC):
- Tỷ lệ requests/users bị ảnh hưởng:
- Data integrity / security impact:

## Triệu chứng quan sát
- Public status/latency:
- Affected methods/routes:
- Affected nodes/regions:

## Bằng chứng theo hop
- DNS:
- TCP and listener:
- TLS:
- LB route/health and upstream timings:
- Tomcat Connector/Context:
- Filter/Servlet/application:
- JVM/GC/threads:
- Database/cache/external services:

## Timeline
- Last known good:
- First bad:
- Deployment or configuration changes:
- Mitigation:
- Recovery verified:

## Phân tích
- Trigger:
- Root cause:
- Contributing factors:
- Hypotheses ruled out:

## Phục hồi và ngăn tái diễn
- Actions taken / owner:
- Validation / metric comparison:
- Regression tests:
- Monitoring improvements:
- Follow-ups and due dates:
~~~

Đừng điền giả số liệu cho một incident thật. Nếu một đoạn chưa có evidence, ghi **“chưa xác minh”** và mô tả phép thử cần làm, không biến giả thuyết thành sự thật.

### 41.1. Bằng chứng đủ mạnh là gì?

Một nhận định root cause đáng tin thường có:

1. Timeline phù hợp.
2. Mechanism giải thích được symptom.
3. Evidence quan sát trực tiếp ở nơi xảy ra lỗi.
4. Một đối chứng hoặc thay đổi làm symptom biến mất.
5. Không bỏ qua giả thuyết cạnh tranh quan trọng.
6. Follow-up test giúp tái hiện hoặc ngăn tái diễn.

Ví dụ “502 do Connector chỉ bind loopback” mạnh hơn “502 do Tomcat yếu”, vì `ss`, LB connect error và thay đổi bind có thể được kiểm chứng độc lập.

## 42. Kết quả cần đạt sau bài học

Người học có thể:

1. Vẽ đường request từ DNS/TCP/TLS qua LB, Tomcat Connector/Mapper/Filter/Servlet đến JVM và dependencies.
2. Tách symptom khỏi root cause và thiết lập time window, request ID, blast radius.
3. Dùng `dig`, `getent`, `ss`, `curl`, `openssl s_client` một cách ít xâm lấn trên môi trường được phép.
4. Hiểu `curl` các mốc DNS/TCP/TLS/TTFB/total không phải các duration cộng độc lập.
5. Phân biệt `Connection refused`, connect timeout, TLS handshake error và HTTP status.
6. Xác định nơi tạo 400/401/403/404/502/503/504 bằng proxy/access/app logs.
7. So public URL với approved direct upstream để tìm proxy route/rewrite/health lỗi.
8. Đọc đúng `maxThreads`, `maxConnections`, `acceptCount`, shared Executor và timeouts.
9. Tìm Context path/Host/Servlet mapping sai mà không vội sửa business code.
10. Phân tích login loop, CSRF/Realm/Filter, cookie/session/failover issues.
11. Biết khi nào lấy thread dump/JMX, cách phân biệt GC/heap/native OOM và DB pool waits.
12. Kiểm tra cgroup/container, CPU throttling, FD/disk/ports khi process vẫn sống.
13. Dùng tracing/correlation không ghi secrets và so sánh trước/sau deployment.
14. Giải thích vì sao rollback/restart là mitigation chứ không tự xác định root cause.
15. Thực hiện năm lab fault-injection cô lập và viết một runbook/postmortem có evidence.

**Kết luận:** Quy trình khoanh vùng từ mạng đến ứng dụng là một chuỗi **phép đo có định hướng**: xác định request thất bại ở đâu, chứng minh hop trước đó đã hoạt động, thu bằng chứng ở hop tiếp theo, liên kết triệu chứng với thay đổi/metrics, khôi phục theo quyền và xác nhận bằng SLO. Khi làm đúng, người vận hành tránh việc tăng `maxThreads`, bỏ TLS verification, restart JVM hay sửa code chỉ dựa vào mã 502/504 mà không có nguyên nhân.

## Tài liệu tham khảo

- [Apache Tomcat 10.1 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): `maxThreads`, `maxConnections`, `acceptCount`, `connectionTimeout`, `keepAliveTimeout`, request parsing và limits.
- [Apache Tomcat 10.1 — Valve Component](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): `AccessLogValve`, `RemoteIpValve`, access restrictions, forwarded metadata và log patterns.
- [Apache Tomcat 10.1 — Executor Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html): shared Executor, worker threads và limits.
- [Apache Tomcat 10.1 — Engine](https://tomcat.apache.org/tomcat-10.1-doc/config/engine.html): Engine/defaultHost và request routing.
- [Apache Tomcat 10.1 — Host](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): virtual host mapping và deployments.
- [Apache Tomcat 10.1 — Context](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Context path, lifecycle, deployment configuration.
- [Apache Tomcat 10.1 — SSL/TLS How-To](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html): certificate, TLS Connector và SSLHostConfig.
- [Apache Tomcat 10.1 — Monitoring and Management](https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html): JMX metrics và runtime diagnostics.
- [Apache Tomcat 10.1 — Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI, application và container logging.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): Connector exposure, trusted networks và hardening.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): Servlet dispatch, Filters, Sessions và lifecycle.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ý nghĩa các HTTP status codes.
- [curl manual](https://curl.se/docs/manpage.html): `--resolve`, `--connect-timeout`, `--max-time`, timing fields và TLS options.
- [OpenSSL s_client documentation](https://docs.openssl.org/3.0/man1/openssl-s_client/): kiểm tra TLS SNI/peer certificate.
- [JDK 21 — jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): JVM diagnostics, thread dumps, heap information và safety.
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): Pod logs, restart reasons, liveness/readiness diagnostics.

