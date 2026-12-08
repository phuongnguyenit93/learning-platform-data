# Khoanh vùng lỗi 502 hoặc 504 qua proxy và backend

Một API trả `502 Bad Gateway` khi người dùng đăng nhập, còn cùng URL đôi lúc trả `504 Gateway Timeout` sau khoảng 30 giây. Nhóm mạng nhìn thấy TCP/443 đến proxy vẫn hoạt động nên đề nghị tăng timeout. Nhóm ứng dụng lại thấy backend trả HTTP 200 trong một lần kiểm tra riêng nên cho rằng proxy sai. Cả hai quan sát **có thể đều đúng nhưng chưa đủ**: client kết nối được **proxy frontend** không chứng minh proxy kết nối được **backend upstream**; backend trả 200 cho một request khác không chứng minh request lỗi đã đến và hoàn tất đúng thời hạn.

Bài này thuộc chương **Thực hành tổng hợp** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là thực hành quy trình chẩn đoán **triệu chứng → phạm vi ảnh hưởng → DNS/IP/routing → TCP → TLS → HTTP → proxy/upstream/ứng dụng**, đối chiếu log và gói tin tại nhiều điểm để xác định nguyên nhân thay vì thay cấu hình theo phỏng đoán. Chúng ta sẽ phân biệt rõ **502, 504 và các lỗi dễ nhầm**, dựng một lab khép kín, giải các tình huống nhiều tầng proxy, xây runbook, 15 ca phân tích và bài tập có lời giải.

> **An toàn và giả định:** Tên `api.lab.test`, `backend.lab.test`, `proxy.lab.test`, địa chỉ `198.51.100.20`, `203.0.113.10`, `2001:db8::10` và dữ liệu log bên dưới là **giả lập dành cho học tập**, không phải endpoint tồn tại ngoài Internet. Chỉ thử trên dịch vụ/namespace/thiết bị được phép. Các phép HTTP probe vẫn tạo traffic; khi cần packet capture, xem logs nội bộ, bật debug, triển khai lab hoặc thay timeout phải có quyền và bảo vệ secrets/PII. Không cố tình tạo HTTP lỗi, kill connections, bắn tải hay đổi firewall trên hệ thống production nếu chưa có phê duyệt.

## 1. Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **HTTP 502** với **HTTP 504**, và tránh suy rằng mã lỗi duy nhất cho biết proxy, mạng hay backend là root cause.
2. Vẽ chính xác **client → DNS → CDN/WAF/LB → proxy/ingress → service mesh → backend → DB/upstream tiếp theo**, gồm frontend và upstream connections riêng.
3. Xác định **ai thực sự tạo HTTP status** bằng access log, request ID, upstream status, response details và server-side evidence.
4. Đọc **DNS lookup, route, TCP SYN/SYN-ACK/RST, TLS handshake/mTLS, HTTP headers/TTFB, response body** cùng request/time window.
5. Sử dụng một bộ công cụ **curl, getent/dig, ip route, ss, tcpdump, openssl s_client, log/metrics proxy** trong phạm vi an toàn và hiểu giới hạn của từng phép đo.
6. Diễn giải NGINX `upstream_connect_time`, `upstream_header_time`, `upstream_response_time`; Envoy response flags; các trường status của LB/cloud mà **không coi tên trường là bằng chứng kết luận**.
7. Phân biệt **connect timeout**, **TLS timeout**, **send/read/response timeout**, **overall request deadline**, **client cancellation** và **pool wait**.
8. Tái hiện **502 do upstream đóng socket/sai giao thức** và **504 do phản hồi quá thời hạn** trong môi trường lab cô lập, không thay đổi production.
9. Phát hiện khi lỗi do **DNS target sai, IPv6-only path, port/listener, proxy mTLS, backend queue/DB, retries, stale connections, draining hoặc NAT/return route**.
10. Thiết kế **positive/negative test**, rollback, canary, ngưỡng thành công và báo cáo kết luận có chứng cứ, giới hạn và owner.

## 2. Đọc nhanh 502 và 504: mã lỗi là quan sát ở tầng HTTP

### 2.1. Ý nghĩa chính

| HTTP status | Ý nghĩa khái quát | Những cơ chế có thể dẫn tới |
|---|---|---|
| **502 Bad Gateway** | Gateway/proxy đóng vai trò upstream client nhận **phản hồi không hợp lệ** từ upstream; một số sản phẩm ánh xạ lỗi transport/protocol thành 502 | Upstream TCP reset/EOF, invalid HTTP headers, mismatch HTTP↔HTTPS, upstream TLS handshake failure, proxy không đọc được response |
| **504 Gateway Timeout** | Gateway/proxy không nhận được response kịp thời từ upstream để hoàn tất vai trò gateway | Upstream connect timeout, response header/read timeout, backend queue/lock/slow DB, route/drop, upstream deadline hết |
| **503 Service Unavailable** | Dịch vụ/gateway hiện không thể phục vụ | No healthy upstream, overloaded backend, rate/maintenance policy; tùy implementation |
| **408 Request Timeout** | Server timeout khi đợi client gửi request | Client gửi quá chậm, request-body timeout, policy |
| **429 Too Many Requests** | Rate-limit/quota response | Quá số request, cần xem `Retry-After` nếu có |
| **499** (mã NGINX không chuẩn) | Trong NGINX access log thường biểu thị client đóng kết nối trước khi server gửi response | Client deadline/cancellation, mạng client, không nhất thiết proxy upstream đã timeout |
| **Client `SocketTimeoutException`** | Exception của client, **không phải HTTP status** | Read/socket timeout, response stall, cần đọc cause chain |

**Không có quy tắc “502 = lỗi backend, 504 = lỗi mạng”**. Cả hai có thể xuất phát từ backend, proxy, đường TCP/TLS hay cấu hình, và đôi khi **status 502/504 được backend tự trả** rồi proxy chỉ chuyển tiếp. Muốn định vị phải hỏi **thành phần nào phát status**.

### 2.2. Thành phần phát lỗi khác root cause

```text
Client GET /orders
     |
     v
Proxy returns HTTP 504
     |
     +--> Reason A: upstream TCP SYN không được trả lời
     +--> Reason B: upstream HTTP request tới backend, DB lock 40s
     +--> Reason C: proxy chọn backend không khỏe / timeout policy ngắn
     +--> Reason D: upstream proxy #2 timeout, proxy #1 forward 504
```

Trong cả bốn trường hợp, **client nhận cùng 504**. Mã lỗi không cho biết packet đã tới backend chưa; chỉ ghép client request ID với log từng hop mới tách được.

### 2.3. Đừng coi 502 là chứng cứ proxy “bị hỏng”

Một proxy hoạt động đúng có thể trả 502 vì upstream gửi response HTTP malformed, đóng giữa headers hoặc bị lỗi TLS authentication. Ngược lại một upstream khỏe vẫn có thể gặp 502 do proxy **dùng sai scheme/port/SNI**, dùng connection cũ đã stale hoặc thiếu truststore. Hãy kiểm **giao thức hai đầu, selected upstream endpoint và lỗi cụ thể trong proxy log**.

## 3. Bản đồ đường đi: phải tách frontend và upstream

```text
Client browser / mobile / Java HTTP
   |
   | DNS A/AAAA; route; TCP/TLS to public edge
   v
CDN / WAF / external LB
   |
   | HTTP response may be generated here
   v
Ingress / reverse proxy NGINX or Envoy
   |  frontend conn C1 ends HERE
   |
   |  upstream conn C2: may be HTTP/1.1, HTTP/2 or HTTPS+mTLS
   v
Service mesh sidecar / gateway (optional)
   |  upstream conn C3 (possibly reused)
   v
Backend application: Java/Node/Go etc.
   |
   |  connection pool -> DB / cache / another API
   v
Database or downstream dependency
```

Một request có thể qua **nhiều proxy**. HTTP `504` nhìn thấy ở browser có thể là proxy ngoài **chuyển tiếp** response từ proxy trong; thậm chí `502` ở outer edge có thể là lỗi **outer→inner TCP**, khi inner proxy chưa hề nhận request. Vì vậy cần phân tách:

- **Frontend path:** client → proxy; TCP/TLS established? proxy có log request không?
- **Upstream path:** proxy → selected backend IP:port; TCP/TLS established? backend có log/capture không?
- **Backend dependencies:** request đã tới handler nhưng server đang chờ DB, service khác, thread pool hay rate limiter?
- **Response return:** backend đã gửi headers/body tới proxy? proxy đã gửi response tới client trước deadline/cancel?
- **Retry/hedging:** một logical request có thể tạo nhiều upstream attempts đến các backends khác nhau; ghi rõ từng attempt.

### 3.1. “Đích đúng” có thể thay đổi theo mỗi tầng

| Tầng | Host/IP thật được dùng | Cần chứng minh |
|---|---|---|
| Client | DNS `api.lab.test` → VIP/CDN edge | IP family/route/proxy setting |
| Edge | Ingress private address hoặc LB target group | Chọn origin đúng, cache hit/miss |
| Ingress | Kubernetes Service/Endpoint hoặc IP instance | Route rule/Host/path/upstream health |
| Service mesh | Backend Pod/IP:port, workload identity | Cluster/route, mTLS policy, health |
| Backend | DB/API/cache endpoint | Pool, connect, SQL/application latency |

Nếu chỉ kiểm `curl` trên node quản trị nhưng Java Pod bị NetworkPolicy khác, kết quả chỉ là **đối chứng**, không thay thế source-app probe.

## 4. Khoanh phạm vi bằng 12 câu hỏi trước khi mở tcpdump

1. **Ai báo lỗi?** Browser HTTP status, mobile SDK, Java exception, gateway access log hay monitoring synthetic?
2. **Đúng URL/method nào?** Host, path, HTTP method, request size và nghiệp vụ; một `/health` có thể tốt khi `POST /orders` lỗi.
3. **Từ nguồn nào?** User region, branch VPN, Pod/namespace, IPv4/IPv6, source proxy và identity.
4. **Có bao nhiêu lỗi?** 100% hay 1%? Theo một backend/zone/IP family hay mọi nguồn?
5. **Bắt đầu khi nào?** Chính xác UTC, đã có rollout, cert rotation, DNS TTL, route/firewall/LB config change không?
6. **Mất bao lâu trước khi lỗi?** 502 ngay, 504 ở mốc ổn định, hay response sau nhiều retries?
7. **Response đến từ ai?** Edge/proxy/backend? Có `X-Request-ID`, `traceparent`, access log correlation?
8. **Upstream nào được chọn?** DNS resolution, LB target, Pod IP:port và retries/failover.
9. **Request có tới backend không?** Handler log/trace, socket capture, server metric với request ID.
10. **Backend có tới dependency không?** DB pool, HTTP/gRPC client, lock/queue, overload.
11. **Lỗi chỉ xảy ra khi idle/new connection/burst?** Reuse stale, pending pool, cold start, connection max age?
12. **Tiêu chí “đã sửa” là gì?** Status, payload, p99, no duplicate writes, negative security tests, multiple sources và monitoring window.

**Bắt đầu bằng một request cụ thể, một time window và một request ID**, thay vì lập tức tăng `proxy_read_timeout` hoặc restart cả hệ thống.

## 5. Quy tắc vàng về quan sát, giả thuyết và kết luận

| Mức | Ví dụ |
|---|---|
| **Quan sát** | “Client nhận HTTP 504 sau 30.02s; proxy ghi upstream IP `10.30.2.25:8080`.” |
| **Giả thuyết** | “Backend xử lý chậm hoặc proxy không nhận response header trong timeout window.” |
| **Dữ kiện phân biệt** | “Backend access log có request ID ở t=0.05s; DB trace bị lock 45s; proxy ngắt ở t=30s.” |
| **Kết luận có phạm vi** | “Đối với request này, 504 do proxy timeout khi chờ backend đang bị DB lock; TCP connect đã thành công.” |
| **Không được kết luận** | “Tất cả 504 đều do DB” hoặc “nên tăng timeout 30→120s” khi chưa xét SLO/tải. |

Ghi rõ **các điểm chưa có log** (proxy sampling, backend trace disabled, clock skew) và không biến absence of log thành bằng chứng chắc packet không tới backend.



## 6. Thu bằng chứng client một cách tái lập

### 6.1. Dùng curl không vô tình đổi bài toán

```bash
# Tất cả lệnh dưới dùng endpoint LAB giả định; thay bằng đích có phép.
# Một request GET read-only có giới hạn thời gian.
curl -sS -v --connect-timeout 3 --max-time 40 \
  -o /dev/null \
  -w 'code=%{http_code} remote=%{remote_ip} local=%{local_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.lab.test/health
```

Nên ghi **UTC, source host/namespace, proxy configuration, URL method, response status, remote IP và request ID**, sau đó so với proxy access log. `-v` có thể hiển thị headers như cookies/tokens khi người dùng tự cung cấp; không đưa output nguyên bản vào ticket công cộng. Không thêm `-k`/`--insecure` để “chữa” lỗi cert.

Các biến `time_connect`, `time_appconnect` và `time_starttransfer` là **các mốc cộng dồn từ bắt đầu transfer**, không cộng chúng lại. Một request có `tcp=0.020`, `tls=0.080`, `first_byte=30.10` nghi **chặng chờ upstream/app** hơn là TCP connect, nhưng cần ghép proxy/backend timelines. Khi đi proxy, mốc TCP/TLS có thể liên quan **proxy và tunnel**, không chỉ origin.

### 6.2. Biết HTTP status thực và lỗi client-side

```bash
# Cũng chỉ trong lab/scope được phép; in headers, không tải body lớn.
curl -sS -D - -o /dev/null \
  --connect-timeout 2 --max-time 10 \
  https://api.lab.test/health

# Nếu cần thấy response body giả lập nhỏ (không PII):
curl -sS --connect-timeout 2 --max-time 10 \
  https://api.lab.test/health
```

Nếu curl báo `Operation timed out` và `http_code=000`, đó thường là **curl chưa nhận được response HTTP status hợp lệ**, không phải mã HTTP 000. Nếu curl nhận `HTTP/1.1 504` hoặc `HTTP/2 504` thì có **HTTP responder**. Đừng suy 504 do backend tạo chỉ từ dòng status; có thể gateway là responder.

### 6.3. Không tự tạo traffic có side effects

Để đối chứng, ưu tiên `GET /health`, `GET /version` hoặc endpoint read-only có hợp đồng rõ. Một GET có thể bị cache ở edge và **không tới backend**, do đó cần thêm endpoint có request ID đi xuyên tầng theo thiết kế, vẫn read-only. Tránh POST thanh toán, chạy SQL UPDATE, replay production payload hay truy cập URL admin khi không được phép.

### 6.4. Chốt một correlation ID được ứng dụng chấp nhận

Nếu hệ thống hỗ trợ chuẩn trace headers, có thể dùng W3C `traceparent` hoặc `X-Request-ID` do gateway/app đã định nghĩa và cho phép. **Không tự nhét tracing header vào production request** nếu có thể gây xung đột định tuyến/identity/caching; dùng cơ chế request ID chuẩn của hệ thống. Ví dụ cú pháp trong lab:

```bash
curl -sS -i --connect-timeout 2 --max-time 10 \
  -H 'X-Request-ID: lab-502504-0007' \
  https://api.lab.test/health
```

Proxy có thể **tạo lại, ghi đè hoặc không truyền** header này; truy dấu ID qua proxy bằng log fields/correlation rule thực, không khẳng định cùng chuỗi bắt buộc xuất hiện ở mọi hop. Với nhiều upstream attempts, log `attempt index/upstream host` riêng để không ghép nhầm.

## 7. DNS, IPv4/IPv6 và proxy settings trước khi đọc 502/504

### 7.1. Một URL có nhiều đích

```text
api.lab.test
  A     -> 198.51.100.20 (edge v4)
  AAAA  -> 2001:db8:100::20 (edge v6)

Client may:
  use v6 first; fallback to v4;
  use corporate proxy;
  choose another A address;
  reuse an old connection (no fresh DNS).
```

Nếu `curl` mặc định thành công nhưng `curl -6` lỗi, thành công có thể đến từ **IPv4 fallback**. Nếu 504 chỉ ở một zone/IP family, cần ghi actual remote address mỗi attempt. IPv6 có route/firewall/ICMPv6 PMTUD riêng; một backend HTTP status 504 có thể phản ánh chờ backend trên một đường family cụ thể.

### 7.2. Các lệnh đối chứng DNS và route ở Linux

```bash
date -u +'%Y-%m-%dT%H:%M:%SZ'
getent ahosts api.lab.test
getent ahostsv4 api.lab.test
getent ahostsv6 api.lab.test
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:100::20

# Chỉ thực hiện DNS queries khi có quyền:
# dig api.lab.test A
# dig api.lab.test AAAA
```

Lệnh trên đọc resolver/route ở **process namespace đang chạy shell**, không nhất thiết cùng container, proxy hoặc JVM custom DNS cache. Với private DNS, lookup ngoài VPN không đại diện app Pod trong cloud. Ghi source chosen, route interface và resolver view thật; không suy từ `dig` một chỗ mà kết luận DNS toàn hệ thống.

### 7.3. Ép IPv4/IPv6 mà vẫn giữ TLS hostname

```bash
curl -4 -sS -v --connect-timeout 3 --max-time 10 \
  https://api.lab.test/health

curl -6 -sS -v --connect-timeout 3 --max-time 10 \
  https://api.lab.test/health

# Force một IP lab nhưng giữ URL, SNI và Host:
curl -4 -v --connect-timeout 3 --max-time 10 \
  --resolve 'api.lab.test:443:198.51.100.20' \
  https://api.lab.test/health

curl -6 -v --connect-timeout 3 --max-time 10 \
  --resolve 'api.lab.test:443:[2001:db8:100::20]' \
  https://api.lab.test/health
```

`--resolve` **bỏ qua DNS lookup bình thường cho mapping cụ thể**, chỉ dùng làm phép phân biệt endpoint sau khi đã kiểm DNS riêng. Khi curl qua HTTP proxy, options này có thể không ép được upstream target như mong đợi; cần log proxy và actual remote IP. Không gọi `https://198.51.100.20` để so với hostname nếu certificate chỉ có DNS SAN: lỗi TLS hostname phát sinh sẽ che vấn đề thật.

### 7.4. Proxy environment và bypass có chủ đích

Những biến `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` hoặc `ALL_PROXY` có thể ảnh hưởng curl tùy môi trường; Java/Go SDK có behavior khác. Một lần thử direct bypass proxy trong production có thể **vi phạm egress policy**. Trước khi dùng `--noproxy` hoặc biến môi trường để so, xác minh phép thử được cho phép và route/policy theo thiết kế. Một `curl 200` direct trong khi production app đi ingress+mesh vẫn nhận 504 chỉ chứng minh hai **đường khác nhau**, không phải fix.

## 8. Đọc TCP packet trước khi quy lỗi cho backend

### 8.1. Kết nối proxy→backend là một TCP flow riêng

```text
Client:52344         Proxy:443
    SYN  -------------->
         <-------------- SYN,ACK
    ACK  -------------->
    TLS + HTTP request   -> Proxy receives request

Proxy:51002         Backend:8080
    SYN  -------------->
         <-------------- SYN,ACK
    ACK  -------------->
    HTTP upstream request -> Backend receives request
```

Đừng dùng packet capture client→proxy để khẳng định proxy→backend đã kết nối. Với proxy TLS termination, TCP/TLS giữa hai bên có thể thuộc **hai networks, ports, network namespaces và source identities khác nhau**.

### 8.2. Bảng diễn giải hiện tượng transport

| Capture proxy→backend | Cách đọc thận trọng | Bước tiếp |
|---|---|---|
| Không có SYN mới | Proxy reuse socket, chờ pool, lỗi trước connect, hoặc capture sai điểm | Proxy events/upstream pool/filters |
| SYN nhiều lần, không SYN-ACK | Route, firewall drop, backend unreachable, return path, SYN backlog | Route + captures hai đầu |
| SYN nhận RST nhanh | No listener/wrong port, active REJECT, backend process down | `ss -ltn`, targetPort, server logs |
| Handshake TCP OK, TLS alert | Upstream TLS scheme/SNI/CA/mTLS/ALPN | Proxy transport failure reason + TLS logs |
| Backend ACK request, không gửi headers | Handler/DB slow, app queue hoặc proxy misread | Backend trace + response timer |
| Backend gửi valid headers/body, proxy vẫn 502 | Protocol framing/parser mismatch, header limits, stream/proxy issues | Raw response metadata + proxy error |
| Response header đến trước timeout, body đứng | Idle read/streaming timeout, flow control, client/backpressure | Per-read timestamps, buffer metrics |
| RST/FIN sau idle trên reused socket | Stale upstream connection/drain, timing race | Connection age, close initiator, retries |

**Không kết luận “RST chắc từ backend” chỉ vì IP source trên frame là backend**; LB/firewall/NAT có thể inject hoặc relay. Cần đối chiếu capture ở hai điểm và log thiết bị giữa đường.

### 8.3. Capture có giới hạn và bảo mật

```bash
# Chỉ khi đã được cấp quyền, interface và IP là ví dụ.
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and host 198.51.100.20 and port 443'

# Proxy-side, nếu backend dùng port 8080:
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and host 10.30.2.25 and port 8080'

# Với IPv6 routes và PTB có quyền:
sudo tcpdump -ni eth0 -tttt -c 80 'icmp6'
```

PCAP chứa địa chỉ, SNI và có thể body không mã hóa giữa proxy/backend. Giới hạn capture duration/filter/số gói và retention; không chia sẻ raw captures công khai. TCP offload/GRO/TSO, loopback vs host overlay, container namespace và dropped packets có thể khiến gói xuất hiện khác nhau tại từng điểm. **Encrypted TLS traffic không tự bộc lộ HTTP headers/status trong PCAP**; cần access logs/traces cho nội dung HTTP.

## 9. TLS/mTLS và HTTP protocol mismatch gây 502

### 9.1. Ba lỗi phải tách

- **Upstream scheme sai:** proxy gửi HTTP plaintext tới port kỳ vọng TLS, backend có thể reset hoặc trả response không hợp lệ; proxy có thể báo 502.
- **SNI/hostname sai:** proxy dùng HTTPS nhưng gọi upstream bằng IP hoặc wrong SNI, backend TLS virtual host/certificate không khớp, handshake fail hoặc route nhầm service.
- **mTLS identity/trust:** backend yêu cầu client certificate hoặc CA bundle phù hợp, proxy thiếu identity, certificate expired/revoked; upstream TLS không established.

Trong cả ba trường hợp TCP connect có thể **thành công trong vài mili giây** nhưng HTTP upstream **chưa bắt đầu**. Tăng `proxy_read_timeout` sẽ không sửa trust chain hay ALPN mismatch.

### 9.2. Dùng TLS probe đọc chain, không bỏ verification

```bash
# Ví dụ cho endpoint được cấp phép, từ đúng proxy-side source
# -servername gửi SNI; -verify_hostname kiểm hostname ở OpenSSL hỗ trợ.
openssl s_client \
  -connect backend.lab.test:443 \
  -servername backend.lab.test \
  -verify_hostname backend.lab.test \
  </dev/null
```

`s_client` exit/verify behavior thay theo OpenSSL version và flags; phải đọc `Verify return code`, certificate chain, subject/SAN, negotiated TLS version/ALPN và trust store. Lệnh này không chứng minh proxy có **client certificate** thích hợp để thực hiện mTLS, vì phép probe trên shell có identity khác. Không dùng `-verify 0` hoặc curl `-k` để tuyên bố remediation thành công.

### 9.3. TLS ở đâu: client→proxy khác proxy→backend

```text
Client ----- TLS #1 -----> Edge/Ingress
                                |
                           HTTP plaintext?
                                |
                           TLS #2 (mTLS?)
                                v
                            Backend
```

Cert rotation ở edge chỉ tác động TLS #1; backend TLS policy có thể là #2. Nếu proxy tự phát 502 vì TLS #2 fail, browser vẫn có certificate hợp lệ cho TLS #1. Phải kiểm đúng **TLS hop**, mTLS client identity và SNI host, không sửa public cert trong khi lỗi ở mesh-to-app mTLS.

## 10. HTTP request đến rồi: phân biệt TTFB, body và response framing

Nếu TCP/TLS đều OK và backend thực đã nhận request, phân tích **time-to-first-byte/headers**, backend processing, response body streaming và proxy parser.

```text
t=0.000  proxy receives client request
t=0.010  proxy connects to backend
t=0.030  backend receives HTTP request
t=0.040  backend enqueues task
t=4.000  backend starts application handler
t=10.000 backend queries DB / acquires pool
t=30.000 proxy upstream response timer expires -> HTTP 504
t=35.000 backend finally generates HTTP 200 (too late for this call)
```

Một server log “HTTP 200” lúc t=35s không phủ nhận proxy đã trả 504 lúc t=30s. Phải biết server **đã hoàn tất send response tới proxy chưa**, và proxy **còn connection nhận response không**. Khi client/proxy đã cancel, backend có thể tiếp tục xử lý, giữ DB connection, làm tăng tải.

### 10.1. “Invalid response” dẫn đến 502

Khi upstream gửi bytes không phải HTTP response hợp lệ theo protocol mà proxy kỳ vọng, đóng connection trước khi gửi status/headers, gửi response header quá lớn hoặc protocol mismatch, một proxy có thể tạo 502. Cần **error log chi tiết và upstream status**, không đoán từ HTTP code. Ví dụ NGINX `upstream sent too big header` (nếu sản phẩm/version/log match), Envoy protocol error/reset detail hoặc HTTP/2 framing error.

### 10.2. Body streaming và idle read timeout

Một backend có thể gửi response headers 200 nhanh nhưng **không gửi body thêm trong một khoảng quá lâu**. Proxy read timeout có thể đo *khoảng trống giữa các lần đọc*, không phải “giới hạn thời gian tổng response” theo đơn giản. Nếu headers đã được proxy gửi tới client, proxy **không phải lúc nào còn có thể đổi HTTP status thành 504**; client có thể thấy truncated stream/reset và status 200 ở đầu. Vì vậy cần log *status đã gửi, bytes sent, upstream response time và client completion*, không chỉ xem HTTP code trong một dashboard.



## 11. NGINX: đọc access log cùng error log, không chỉ status code

### 11.1. Các trường hữu ích trong bài điều tra

| Trường NGINX thường dùng | Ý nghĩa | Lưu ý |
|---|---|---|
| `$status` | HTTP status NGINX gửi cho client | Có thể là generated hoặc proxied status |
| `$request_time` | Thời gian xử lý request ở NGINX | Bao gồm nhiều chặng, không bằng upstream time thuần |
| `$upstream_addr` | IP:port upstream được chọn | Có thể nhiều entries khi retry/redirect group |
| `$upstream_status` | Status của upstream attempts khi có; đôi lúc chứa status đại diện cho lỗi | Không mặc định chỉ có một giá trị |
| `$upstream_connect_time` | Thời gian kết nối tới upstream (giây) theo NGINX | Với TLS upstream và version/transport, diễn giải theo docs |
| `$upstream_header_time` | Thời gian đến response header upstream | `-` khi không có dữ liệu đo hợp lệ |
| `$upstream_response_time` | Thời gian nhận response upstream theo attempt | Streaming/retry có semantics cụ thể |
| `$request_id` | ID NGINX cho request | Truyền xuống app cần config rõ |
| `$host` / `$request_method` / `$uri` | Route candidate và method | Không ghi query/token/PII nếu nhạy cảm |

Một mẫu log format **để hiểu cách thiết kế**, không phải lệnh thay production:

```nginx
# Chỉ ví dụ cấu hình; không áp trực tiếp lên production.
log_format upstream_diag
    'ts=$time_iso8601 reqid=$request_id '
    'method=$request_method host=$host uri=$uri '
    'status=$status req_time=$request_time '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'conn_time=$upstream_connect_time '
    'header_time=$upstream_header_time '
    'up_time=$upstream_response_time';
```

Muốn ghi log format này vào hệ thống thật cần change/approval và đánh giá volume/PII. Để chẩn đoán hiện tại, **ưu tiên log đã có**; không làm reload NGINX chỉ để thêm một field khi chưa đánh giá impact.

### 11.2. Log ví dụ 504 do backend response quá chậm

```text
ts=2026-12-08T03:10:30+00:00 reqid=lab-0007
method=GET host=api.lab.test uri=/orders
status=504 req_time=30.005
upstream=10.30.2.25:8080 upstream_status=504
conn_time=0.003 header_time=-
up_time=30.001
```

*Diễn giải có giới hạn:* connect upstream rất nhanh, request kéo ~30s, NGINX **không đo được response header** trong cửa sổ, dẫn tới 504 do một timeout tương ứng. Không kết luận DB chậm chỉ từ log này; cần backend request ID/trace, proxy error log `upstream timed out while reading response header` (nếu có) và timeout effective.

### 11.3. Log ví dụ 502 do upstream reset

```text
ts=2026-12-08T03:20:15+00:00 reqid=lab-0008
method=GET host=api.lab.test uri=/health
status=502 req_time=0.021
upstream=10.30.2.25:8080 upstream_status=502
conn_time=0.002 header_time=-
up_time=0.019

error log:
upstream prematurely closed connection while reading
response header from upstream, upstream: http://10.30.2.25:8080/health
```

*Diễn giải:* NGINX không có valid response headers từ upstream; backend/proxy có thể đóng socket, process crash, lỗi protocol hay rolling drain. Cần backend logs và PCAP để xác định **ai đóng và tại sao**. NGINX có thể biểu diễn `$upstream_status` khác tùy path/version; ví dụ minh họa không phải schema cố định.

### 11.4. Nhiều upstream attempts trong một log line

```text
reqid=lab-0009 status=200
upstream=10.30.2.25:8080, 10.30.2.26:8080
upstream_status=502, 200
up_time=0.005, 0.140
```

Một HTTP 200 cuối cùng **không chứng minh mọi attempt thành công**; NGINX/other proxy có thể failover sau 502. Danh sách các giá trị upstream có thể được phân tách bằng dấu phẩy và/hoặc dấu hai chấm theo các nhóm, tùy cơ chế internal redirects. Phải xem đúng version/docs và log format. Đừng tính một request ID = một backend operation khi có retries.

### 11.5. NGINX error log phản ánh giai đoạn lỗi

| Mẫu câu error log (diễn giải) | Nhánh điều tra |
|---|---|
| `connect() failed (111: Connection refused) while connecting to upstream` | New TCP connect nhận RST/no listener/port sai; kiểm backend socket |
| `upstream timed out ... while connecting to upstream` | Connect/SYN/return path, firewall |
| `upstream timed out ... while reading response header from upstream` | TCP đã có thể hoàn tất, backend không gửi headers kịp |
| `upstream prematurely closed connection while reading response header` | EOF/RST/crash/drain/protocol mismatch |
| `SSL_do_handshake() failed ... upstream` | TLS/mTLS/SNI/trust/protocol trên proxy→backend |
| `upstream sent too big header` | Header size/buffer config/cookies/backend response; có thể 502 |
| `no live upstreams` | Upstream server selection/health, không là DNS client error mặc định |

Các mẫu là **điểm bắt đầu để phân loại**, không phải luật “mỗi câu ứng với một root cause”. Xem thời điểm và request/upstream ID, source network, packet data.

## 12. NGINX timeout: không có một “proxy timeout” duy nhất

### 12.1. Các đồng hồ điển hình

| NGINX directive (HTTP proxy module) | Pha liên quan | Lưu ý thực hành |
|---|---|---|
| `proxy_connect_timeout` | Kết nối tới upstream | TCP connect; upstream selection/DNS nằm trong flow riêng tùy config |
| `proxy_send_timeout` | Gửi request tới upstream | Thường giới hạn **khoảng giữa các lần ghi**, không nhất thiết tổng upload |
| `proxy_read_timeout` | Đọc response từ upstream | Thường giới hạn **khoảng giữa hai lần đọc liên tiếp**, không tự là toàn bộ wall-clock response |
| `send_timeout` | Gửi response tới client | Chậm phía client, không đồng nghĩa backend slow |
| `client_header_timeout` / `client_body_timeout` | Đọc request từ client | Có thể trả 408, khác 504 upstream |
| `keepalive_timeout` | Idle keep-alive của client connection | Không phải request processing timeout |
| `proxy_next_upstream` và liên quan | Failover/retry tới upstream khác | Có thể đổi attempts và status cuối, phải xem idempotency |

Các chỉ thị có inheritance theo `http/server/location`; một `proxy_read_timeout 60s` ở `http` có thể bị **override** trong location gắn route `/orders`. Đừng chỉ đọc file config được commit; cần **effective loaded config** trong phạm vi được phép, kèm release/version và route rule thực. Không chạy reload/restart ở bước đọc.

### 12.2. Ví dụ không nên tự sửa theo phép đo duy nhất

```nginx
# Configuration excerpt giả lập trong lab, không áp production tùy tiện.
location /api/ {
    proxy_pass http://backend:8080;
    proxy_connect_timeout 2s;
    proxy_send_timeout 5s;
    proxy_read_timeout 30s;
}
```

Nếu backend trả header sau 45s, tăng `proxy_read_timeout` lên 120s có thể làm client/người dùng **vẫn timeout ở 20s**, đồng thời giữ nhiều upstream sockets/workers lâu hơn. Trước khi tăng timeout phải kiểm **client/edge budget, backend capacity, queue/DB lock, cancellation và SLO**.

## 13. Envoy/service mesh: response flags và response code details

### 13.1. Các trường hữu ích

Envoy access logs có thể được cấu hình để ghi `%RESPONSE_CODE%`, `%RESPONSE_FLAGS%`, `%RESPONSE_CODE_DETAILS%`, `%UPSTREAM_HOST%`, `%UPSTREAM_CLUSTER%`, `%UPSTREAM_TRANSPORT_FAILURE_REASON%`, `%DURATION%` và thông tin request ID/trace. **Tên formatter, flags và ý nghĩa có thể thay theo bản Envoy/Istio/mesh**. Dữ liệu cần có:
- **Code gửi downstream**: 502/503/504 hoặc reset stream.
- **Response flags/details**: gợi ý route/connection/timeout issue.
- **Upstream cluster/host**: target nào thật đã được chọn.
- **Transport failure reason**: TCP reset, TLS verify, mTLS, cert, protocol nếu ghi được.
- **Attempt count**: sidecar/retry policy có thể làm nhiều attempts.
- **Response duration và upstream timings**: đọc theo event timeline.

### 13.2. Flags thường gặp (chỉ dẫn chẩn đoán)

| Flag / detail thường thấy | Gợi ý, không phải chứng cứ tuyệt đối |
|---|---|
| `UF` (upstream connection failure) | TCP/TLS establishment upstream thất bại |
| `UH` (no healthy upstream) | Load balancer không có target đủ khỏe |
| `UT` (upstream request timeout) | Hết timeout trong tương tác upstream |
| `NR` (no route) | Route config/virtual host/path match không có |
| `UC` (upstream connection termination) | Upstream connection bị cắt |
| `UPE` hoặc protocol detail tương ứng | Upstream protocol error/HTTP framing |
| `DC` | Downstream connection termination/cancellation tùy direction/semantics |
| `response_code_details` có `upstream_reset_before_response_started` | Request có thể đã kết nối upstream rồi reset trước khi nhận headers |

**Không suy “Envoy trả 502 vì service B down” từ flag `UF` một mình**. Cần upstream selected IP, transport failure reason, TLS policy và backend listen logs. Một `NR` có thể là route rule mismatch ở proxy và không hề có packet upstream.

### 13.3. Proxy sidecar che nguồn 504

```text
Client ------ HTTP2/TLS ------> Ingress
                                  |
                                  | gRPC/HTTP upstream
                                  v
                                Envoy sidecar
                                  |
                                  | TCP/mTLS to backend
                                  v
                                Java Pod
```

Một request client nhận 504 từ ingress có thể do **inner sidecar** đã timeout và trả 504, hoặc ingress chờ inner Envoy quá lâu. Ghép cùng request ID **theo đúng timeline**: ingress logs `upstream status` và inner Envoy `response_code_details`; nếu inner Envoy không có request record, quay lại outer→inner transport. Cần biết proxy có retries riêng và status translation.

## 14. Managed load balancer/CDN: tách LB-generated và backend-generated mã lỗi

### 14.1. Ví dụ trường log/metrics kiểu AWS ALB

Ở những ALB access logs hỗ trợ, các trường điển hình gồm `elb_status_code`, `target_status_code`, `request_processing_time`, `target_processing_time` và `response_processing_time`. Tên chính xác/giá trị `-1`/`-` hoặc missing data tùy schema và sản phẩm. Phân tích:

- **LB status**: mã trả client ở LB layer.
- **Target status**: mã HTTP target thực trả khi LB có nhận response hợp lệ.
- **Request/target/response processing durations**: phân đoạn timeline để biết request đã tới target và target đáp lúc nào.
- **Target health/connection error metrics**: no healthy targets, TCP/TLS connect errors, target reset, backend processing delay.
- **Request trace ID**: correlate với app/ingress logs.

Nếu `elb_status_code=502` và `target_status_code=-`, có cơ sở nghi LB tạo 502 trước khi nhận valid target HTTP status; **chưa biết nguyên nhân** nếu không có LB error reason/target logs. Nếu cả LB và target status=502, target có thể là **một proxy khác** trả 502; cần đi sâu thêm. Cloud vendors Azure/GCP/Cloudflare và ALB/NLB/API Gateway có semantics/log fields **khác nhau**; không sao chép công thức một sản phẩm sang sản phẩm khác.

### 14.2. Response header không đủ để định danh lỗi

Header `Server: nginx`, `Via` hoặc request ID có thể bị edge rewrite, hide hoặc cache. Không dùng tên header làm chứng cứ duy nhất “NGINX phát 502”. Đối chiếu access logs và nếu cần HTTP response code details ở component thực.

### 14.3. Target health chuyển trạng thái

Một LB chọn target mới ngay trước khi readiness/listener/TLS được chuẩn bị có thể gây first-connection 502; một target đã khỏe nhưng app chờ DB làm 504. Kiểm **target health history, deployment/pod readiness, port/protocol, server accept logs và change timeline**. “LB healthy” không chứng minh **tất cả routes/methods/dependencies** healthy.

## 15. 502 do invalid/malformed upstream HTTP không phải TCP connect failure

### 15.1. Khi server TCP mở nhưng nói sai giao thức

```text
Proxy expects: HTTP/1.1 response on backend:8080
Backend actually: speaks TLS on :8080
Proxy sends: GET /health HTTP/1.1 (plaintext)
Backend: closes or emits TLS/protocol error
Proxy: receives no valid HTTP headers -> may return 502
```

Đường TCP vẫn có `SYN/SYN-ACK/ACK`, nhưng backend không trả đúng HTTP status line/headers. Một biểu hiện tương tự khi `proxy_pass https://...` tới backend HTTP plaintext, wrong `Host`/virtual host, HTTP/2 vs HTTP/1.1 mismatch hoặc LB forwarding to wrong port.

### 15.2. Header quá lớn hoặc invalid framing

Backend có thể gửi `Set-Cookie` cực lớn, header không hợp lệ, sai `Content-Length`/chunked transfer encoding, đóng stream trước headers hoặc gửi HTTP/2 frames không hợp lệ. Một proxy có thể ghi `upstream sent too big header`, `invalid header` hoặc `protocol error` và trả 502; **response đã bắt đầu gửi client** thì có thể không sửa được status. Kiểm proxy error log, request headers/body sizes, route-specific buffer limits, backend response metadata; không tăng buffer toàn hệ thống khi chưa hiểu vì sao headers phình ra.

### 15.3. Reverse proxy có thể tự phát 502 vì DNS resolver issue

Nếu upstream target bằng hostname và proxy tự resolve, DNS lookup lỗi/stale address có thể khiến upstream connect thất bại và gateway trả 502/503/504 tùy implementation. **DNS của client** có thể hoàn toàn đúng: client chỉ resolve VIP của proxy, proxy resolve một hostname khác cho backend. Thu **DNS from proxy namespace** và target IP được chọn. Không đổi public A/AAAA vì một upstream private FQDN bị sai.

## 16. 504 do backend xử lý chậm: phải nhìn sâu tới DB và resource pools

### 16.1. Nguyên nhân backend thường gặp

- DB query wait lock/slow plan/connection saturation.
- Hikari/JDBC pool pending, thread/executor queue, synchronous HTTP call tới downstream thứ ba.
- GC pauses, CPU throttling, memory pressure, event-loop blocking.
- Backend autoscaling/cold start hoặc readiness quá sớm; pod chưa sẵn session DB.
- Proxy upstream connection pool wait, service mesh retry/backoff kéo dài.
- HTTP response body streaming bị backpressure hoặc upstream không gửi headers đúng deadline.

### 16.2. Backend log “received” khác “processed”

```text
t=00.000  Ingress receives request id=lab-0010
t=00.020  Backend listener accepts request
t=00.030  Application enqueues task
t=25.000  Handler starts after thread pool wait
t=28.000  Hikari borrow blocks on DB pool
t=30.000  Ingress timeout, sends HTTP 504
t=45.000  Backend SQL finishes, application logs "success"
```

Trong trường hợp này TCP/TLS upstream có thể rất nhanh. Lỗi user-facing 504 nằm ở **ngân sách chờ proxy và backend queue/DB**. Thay `proxy_connect_timeout` chẳng tác động. Nếu tăng `proxy_read_timeout` 30→120s, có thể giữ **nhiều connections/requests hơn** trong lúc backend thiếu capacity; kiểm SLO, concurrency và cancellation.

### 16.3. Phép đối chứng có quyền

So **cùng method, path, payload class**, source zone và thời điểm giữa backend tốt và lỗi; đo:
- HTTP/gRPC server span latency, time to handler, DB acquire/query duration;
- Hikari `active/idle/pending/max` và server DB locks;
- proxy `upstream_header_time`, retry count, target host;
- backend `5xx` và request/response bytes, cancellation;
- host metrics CPU/GC/event-loop queue.

Một `curl` trực tiếp từ máy quản trị tới backend port (nếu được phép) chỉ là **đối chứng**, không hoàn toàn cùng đường DNS/AuthZ/mTLS/NetworkPolicy/Host header như proxy. Không bypass private service access controls để tạo đối chứng.



## 17. Chuỗi timeout: đồng hồ nào hết trước?

### 17.1. Một request đi qua nhiều giới hạn độc lập

```text
Browser/client overall timeout:   20 seconds
CDN/edge upstream response:       25 seconds
Ingress NGINX read timeout:       30 seconds
Service mesh per-try timeout:     15 seconds
Backend HTTP client timeout:      40 seconds
DB statement timeout:             60 seconds
```

Những giá trị **giả lập** này không được coi là cấu hình khuyến nghị. Nếu mesh per-try timer 15 giây hết trước, ingress có thể **nhận HTTP 504/503 từ mesh** rồi chuyển tiếp, thay vì tự chờ 30 giây. Nếu client timeout 20 giây và edge chưa có response, client nhận **client-side exception**, chứ không chắc thấy 504. Nếu backend query vẫn chạy sau khi caller cancel, hệ thống có thể tiếp tục làm việc “mồ côi”, chiếm pool và tăng tỷ lệ lỗi.

### 17.2. Phân biệt timeout trong một request

| Timer | Pha | Biểu hiện |
|---|---|---|
| Client connect timeout | Client→proxy TCP mới | Client exception trước HTTP response |
| Edge origin connect | Edge→ingress TCP/TLS | 502/503/504 tùy implementation |
| NGINX `proxy_connect_timeout` | Ingress→backend TCP connect | NGINX thường ghi `while connecting to upstream` |
| NGINX `proxy_read_timeout` | Chờ reads từ backend | `while reading response header` hoặc body, tùy pha |
| Envoy per-try/request timeout | Một attempt/route trong mesh | `UT`/response details theo version |
| Backend DB pool borrow | Chờ connection từ Hikari | SQLTransientConnectionException/pool metrics |
| JDBC statement/query timeout | Query SQL quá lâu | SQLSTATE/driver cancellation |
| Client overall deadline | Toàn logical call | Client `TimeoutException`/gRPC `DEADLINE_EXCEEDED` |
| LB/NGINX idle keep-alive | Giữa requests/frames | FIN/RST/stale pool, first-after-idle failure |

Không đồng nhất `timeout=30s` ở client, proxy và DB thành một clock. Một số read timers đo **khoảng trống giữa các lần đọc**, request deadline khác đo tổng elapsed. Khi có retries, backoff, DNS fallback và queue, tổng thời gian có thể lớn hơn per-attempt timeout.

### 17.3. Thiết kế budget dựa vào SLO

Giả sử SLO external request là 2 giây. Một phân bổ minh họa:

```text
Client deadline                2000ms
Edge/ingress budget            1850ms
Backend processing budget      1500ms
Optional downstream attempt    <= remaining budget
Cleanup / response transport   ~150-350ms reserve
```

Đây không phải con số chuẩn cho mọi dịch vụ. Nguyên tắc là **inner operation phải có cơ hội fail có cấu trúc và release resources trước khi outer caller bỏ cuộc**, nhưng không đặt mọi timeout độc lập ở 2 giây rồi nhân với retry. Cần đo p95/p99 thực, cold start, network RTT, payload size, idempotency và resource capacity trước khi thiết kế.

### 17.4. Cảnh báo: tăng timeout có thể biến 504 thành overload nặng hơn

Nếu backend throughput chỉ 100 RPS và nhận 300 RPS, tăng read timeout 30→120 giây có thể kéo dài queue/leased DB connections, làm chậm cả callers vốn hoạt động. Một dashboard ít lỗi 504 hơn **không đủ** nếu latency p99 tăng, clients cancel sớm hơn, pool pending tăng hoặc duplicate writes xuất hiện. Remediation có thể là sửa query/lock, giới hạn concurrency, cache thiết kế đúng hoặc scale target đã chứng minh, không phải tăng timer.

## 18. Retry và idempotency: 502/504 không cho biết request đã được xử lý hay chưa

### 18.1. Hai tình huống có cùng 502 nhưng rủi ro khác nhau

```text
Scenario A: 502 before request reached backend
  Proxy tries TCP to upstream -> connect refused
  Backend never received POST.

Scenario B: 502 after backend committed operation
  Proxy sent POST body.
  Backend committed payment.
  Backend socket closed before valid response headers arrived.
  Proxy returns 502.
```

Ở B, client retry có thể **tạo giao dịch kép**. Ở A, có thể an toàn hơn nhưng cần chứng minh: proxy route/transport may have multiple attempts, read/write phases and side effects. **Không suy server chưa commit chỉ vì proxy trả 502/504 hoặc client timeout.**

### 18.2. Checklist policy retry

- Method/operation có thật **idempotent** không? GET/HEAD thường đọc; nhưng implementation có thể tạo side effects, cần contract.
- POST/PUT có idempotency key và server enforce **đúng phạm vi business** không?
- Retry ở tầng nào: browser SDK, Java HTTP client, ingress NGINX, Envoy, service mesh, backend client hoặc LB?
- Giới hạn **total attempts** (bao gồm attempt đầu) và backoff exponential + jitter?
- Có **global deadline** và dừng khi remaining budget không đủ?
- Có giảm tải khi upstream báo 429/503 và tôn trọng `Retry-After` khi áp dụng?
- Có audit trace để ghép request ID/attempt ID/transaction outcome và ngắt abandoned work không?

### 18.3. Retry storm qua nhiều proxy

```text
1 client logical request
  client retries up to 3 attempts
    ingress may retry 2 attempts each
      mesh may retry 2 attempts each

Maximum theoretical upstream attempts:
  3 * 2 * 2 = 12 for one logical request
```

Con số là upper bound minh họa; connection errors, budgets, circuit breakers và retry eligibility có thể giảm. Khi backend đang 504 vì DB pool cạn, **12 attempts** có thể gây sức ép lớn hơn. Chọn một tầng retry owner khi có thể, đo attempts per logical request, không bật mọi retry để “tăng availability”.

### 18.4. NGINX `proxy_next_upstream` và gRPC/Envoy retries có scope riêng

NGINX có thể thử upstream khác khi gặp các lỗi được cấu hình, nhưng behavior phụ thuộc **HTTP method, request body đã gửi hay chưa, response headers đã gửi downstream chưa và cấu hình `proxy_next_upstream`**. Service mesh retries có thể áp per-route status/transport và deadline, không đồng nhất với NGINX. Với gRPC, `UNAVAILABLE` có thể là transport error còn `DEADLINE_EXCEEDED` là deadline RPC; cả hai không tự xác nhận business commit status.

## 19. Client cancellation, proxy 499 và “server đã log 200”

### 19.1. Timeline gây hiểu nhầm

```text
t=0     Browser sends GET; NGINX forwards to backend
t=10    Browser timeout / user closes tab
t=10    NGINX sees downstream client closed
t=10    NGINX access log may record 499 (NGINX-specific)
t=40    Backend finishes and logs 200
```

Không có mâu thuẫn: **backend đã xử lý xong muộn**, còn caller bỏ cuộc trước. Backend 200 không chứng minh client nhận response. Một proxy có thể tiếp tục upstream work hoặc cancel/close upstream tùy config/protocol; kiểm cancellation propagation. Trong các trường hợp khác, proxy tự timeout trước rồi có log 504, backend vẫn kết thúc sau.

### 19.2. Vì sao tăng client timeout không đủ

Nếu backend 40s do lock và SLO 2s, tăng client timeout 10→60s làm user chờ dài và hệ thống giữ resources; không xử lý bottleneck. Nếu request là write, client cancel không có nghĩa server tự rollback; cần idempotency/reconciliation.

### 19.3. Các phép đo ghép

| Client side | Proxy | Backend | Kết luận có thể |
|---|---|---|---|
| Client timeout 10s | 499, upstream still waiting | Completes 40s | Caller abandoned; backend slow |
| HTTP 504 at 30s | `upstream timed out while reading header` | Request accepted, no header by 30s | Upstream response late |
| HTTP 502 at 0.02s | upstream reset/EOF | No request received | Transport/protocol/before app |
| HTTP 502 at 0.02s | upstream reset | Request received and transaction committed | Response-loss/ambiguous outcome |
| HTTP 200 | upstream attempts 502,200 | Two request IDs/attempts | Hidden retry; final success hides first failure |

## 20. Kubernetes ingress, Service, EndpointSlice và readiness

### 20.1. Service VIP không đồng nghĩa backend process đã listen

```text
Client -> Ingress -> Service ClusterIP:80 -> PodIP:8080
                                  |
                                  +-- Pod A Ready
                                  +-- Pod B Terminating
                                  +-- Pod C newly Starting
```

Một ingress có thể có route đúng nhưng backend Pod chưa listen `:8080`, targetPort sai, EndpointSlice không có ready endpoints hoặc proxy upstream cluster chưa cập nhật. Kết quả có thể là 502/503/504 theo implementation và trạng thái TCP.

### 20.2. Read-only Kubernetes diagnostics theo quyền

```bash
# Thay namespace, service và pod names bằng tài nguyên có phép.
kubectl get pods -n shop -o wide
kubectl get svc -n shop
kubectl get endpointslices -n shop
kubectl describe svc orders -n shop
kubectl describe pod orders-abc -n shop
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
kubectl logs -n shop orders-abc --since=15m
```

Những lệnh đọc có thể chứa internal IP/tenant metadata; chỉ dùng RBAC và namespace được cấp phép, giới hạn log/time window. Để kết luận request đã tới backend, phải có **request ID/target pod IP** trong logs/traces, không chỉ thấy Pod Ready.

### 20.3. Trạng thái rollout và draining

Một Pod chuyển Terminating có thể ngừng nhận new connections nhưng còn in-flight streams. Nếu proxy vẫn gửi new request tới Pod đang đóng, TCP RST/EOF tạo 502; nếu gRPC streaming bị cắt, client có thể thấy `UNAVAILABLE`. Cần xem readiness transition, preStop/termination grace, max connection age/GOAWAY, proxy cluster updates. Không vội tăng liveness probe timeout để sửa một upstream port mismatch.

### 20.4. NetworkPolicy/CNI ở đúng nguồn

`curl` từ một privileged debug Pod khác namespace/service account có thể PASS trong khi ingress-controller Pod bị NetworkPolicy chặn egress tới backend. Đối chứng phải giữ **source identity, network namespace, service labels, sidecar và route path**; nếu không thể thử tại source thật, ghi giới hạn.

## 21. Backend Java/JDBC/gRPC: 504 có thể bắt nguồn từ pool và deadline

### 21.1. Ví dụ chuỗi gọi

```text
NGINX upstream timeout 30s
  -> Java Spring controller
       -> HikariCP wait for pooled DB connection 20s
       -> SQL query/lock 15s
       -> HTTP response generated after ~35s
  -> NGINX already returned 504 at 30s
```

Hikari `connectionTimeout` là **pool acquisition timeout**, không phải JDBC driver TCP connect; `connectTimeout` của PostgreSQL/MySQL khác nhau về units/semantics. Spring WebClient Reactor Netty `responseTimeout`, `Mono.timeout`, JDK HttpClient `HttpRequest.timeout`, OkHttp `callTimeout` và gRPC `withDeadlineAfter` lại ở các tầng khác nhau. Cần xác minh **library/version/runtime config thật**, không dùng tên timeout để suy.

### 21.2. gRPC qua HTTP/2 proxy

gRPC response code không là HTTP status 502/504 một-một. Một Envoy/ingress có thể chuyển upstream gRPC transport error thành HTTP 503/504 hoặc gRPC `UNAVAILABLE`/`DEADLINE_EXCEEDED` tùy protocol mediation, retries và trailer handling. Khi HTTP/2 stream bị reset sau khi headers đã gửi, client có thể không nhìn thấy HTTP 504 theo cách curl GET nhìn thấy. Dùng gRPC client health/probe có quyền **với đúng service/method/metadata**, ghi deadline và status trailers; curl HTTP/1.1 không chứng minh gRPC route.

### 21.3. So sánh bên proxy và bên app

| Proxy metric | Backend evidence | Hướng xử lý |
|---|---|---|
| Upstream connect time cao | No server accept | TCP/LB/route/ACL/return path |
| Upstream connect nhanh, header time 30s | Handler log chờ Hikari | Pool/DB transaction/queue |
| Upstream TLS error ngay | Java server no handler | Cert trust/mTLS/SNI/ALPN |
| Upstream 502/503 from inner gateway | Backend no request ID | Inner gateway logs/target health |
| Upstream 200 nhưng outer 504/499 | Server finished late or client cancelled | Timeout budget/streaming/downstream |
| HTTP 200 sau retries | More attempts than logical operations | Retry owner/idempotency/resource load |

## 22. Khung chẩn đoán gắn với thời gian

### 22.1. Tạo bảng sự kiện cho một request ID

```text
UTC/time     Component   Event
03:10:00.000 Client      GET /orders reqid=lab-0015
03:10:00.010 Edge        Accepts client TCP/TLS + HTTP request
03:10:00.018 Ingress     Select upstream 10.30.2.25:8080
03:10:00.021 Backend     TCP accepts request
03:10:00.030 Backend     Handler starts; DB pool wait
03:10:30.018 Ingress     Upstream response timeout -> 504
03:10:30.021 Edge        Forwards 504
03:10:45.040 Backend     DB query ends; attempts HTTP 200 too late
```

Cần dùng **UTC** để ghép logs; giữa hosts có thể clock skew. **Duration nên tính từ monotonic clock trong từng process**, không so timestamp absolute lệch clock rồi nói RTT âm. Log ingestion time có thể trễ sau event; flow logs cloud được aggregation theo window, không luôn cho thời điểm một gói SYN.

### 22.2. Không dùng một “time ~30s” làm toàn bộ chứng cứ

Một response 504 ở khoảng 30s có thể từ edge timeout, ingress timeout, proxy upstream per-try timeout + retries hoặc app request deadline được inner gateway map sang 504. Chỉ khi có **error log/response details matched request ID + effective timer** mới kết luận đồng hồ nào hết.



## 23. Lab cô lập: tự tái hiện 502 và 504 qua NGINX

### 23.1. Mục tiêu và điều kiện thực hành

Lab này chạy **trên máy/dev VM riêng có Docker Compose**, không dùng cluster production. Nó có hai containers trên một bridge network nội bộ:
- `proxy`: NGINX lắng nghe HTTP trên port 80 trong container, host chỉ publish `127.0.0.1:18080`. Timeout đọc upstream là 2 giây.
- `backend`: Python HTTP server trong lab, không publish ra host; `/ok` trả 200 ngay, `/slow` ngủ 5 giây trước headers, `/abort` đóng TCP trước HTTP headers.

**Không có authentication và không có TLS**, vì đây chỉ là minh họa **NGINX→backend HTTP transport**, không phải mô hình kiến trúc/bảo mật production. Chỉ dùng localhost, không chạy trên host chia sẻ network nếu chưa chắc Docker port binding/host firewall; kiểm app container engine đang dùng có enforce localhost binding đúng và không expose 8080 ra ngoài. Nội dung lab là minh họa để người học **tự tạo file trong sandbox riêng**, Worker không tạo bất kỳ file lab nào ngoài Markdown được giao.

### 23.2. File `compose.yaml` trong thư mục lab riêng

```yaml
services:
  proxy:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
    depends_on:
      - backend
    networks:
      - internal_diag

  backend:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/server.py"]
    volumes:
      - ./server.py:/app/server.py:ro
    expose:
      - "8080"
    networks:
      - internal_diag

networks:
  internal_diag:
    driver: bridge
```

Ảnh `stable` không pin digest, chỉ phù hợp lab tạm thời; trong hệ thống có yêu cầu supply-chain reproducibility phải pin image digest từ registry được duyệt. `depends_on` chỉ quản thứ tự startup, **không bảo đảm backend đã Ready**; nếu lần gọi đầu 502 ngay khi backend chưa listen, hãy xác minh logs rồi thử lại, không coi là 502 do endpoint `/abort`.

### 23.3. File `nginx.conf`

```nginx
log_format lab_upstream
  'time=$time_iso8601 reqid=$request_id '
  'method=$request_method uri=$uri '
  'status=$status request_time=$request_time '
  'upstream=$upstream_addr upstream_status=$upstream_status '
  'connect=$upstream_connect_time '
  'header=$upstream_header_time response=$upstream_response_time';

server {
    listen 80;
    access_log /dev/stdout lab_upstream;
    error_log /dev/stderr info;

    location / {
        proxy_pass http://backend:8080;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 2s;
        proxy_send_timeout 2s;
        proxy_read_timeout 2s;
    }
}
```

`proxy_read_timeout 2s` là ngưỡng để lab dễ quan sát, **không phải config production khuyến nghị**. `proxy_http_version 1.1` để minh họa HTTP/1.1 upstream. Lab không cấu hình HTTPS/mTLS; các phần TLS thực tế phải kiểm bằng bài khác với endpoint có quyền.

### 23.4. File `server.py`

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import sleep
import socket

class DemoHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        req_id = self.headers.get("X-Request-ID", "none")
        print(f"backend received path={path} req_id={req_id}", flush=True)

        if path == "/abort":
            # Lab ONLY: đóng socket trước khi gửi HTTP status line.
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.connection.close()
            return

        if path == "/slow":
            # Lab ONLY: chậm hơn proxy_read_timeout=2s.
            sleep(5)

        if path not in ("/ok", "/slow"):
            body = b"not found\n"
            status = 404
        else:
            body = b"backend response ok\n"
            status = 200

        try:
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, OSError):
            # Proxy đã timeout/đóng socket trước khi backend trả lời.
            print(f"client/proxy disconnected path={path}", flush=True)

    def log_message(self, fmt, *args):
        print("backend access: " + (fmt % args), flush=True)

ThreadingHTTPServer(("0.0.0.0", 8080), DemoHandler).serve_forever()
```

Đây là backend **cố ý sai** để dạy chẩn đoán; không deploy image/service này lên mạng chung, không dùng để đo năng lực server thật. Nó không có auth, rate-limit, TLS và không chịu tải. Đường `/abort` không thực hiện business write, nên thử lại không phát sinh side effects.

### 23.5. Chạy ở thư mục lab được cấp phép

```bash
# Trong thư mục RIÊNG chỉ chứa ba file lab ở trên:
docker compose up -d

# Xác nhận containers đã chạy và đọc log
docker compose ps
docker compose logs --tail 30 proxy backend

# Ba request đơn lẻ, không load test:
curl -sS -i --max-time 10 http://127.0.0.1:18080/ok
curl -sS -i --max-time 10 http://127.0.0.1:18080/slow
curl -sS -i --max-time 10 http://127.0.0.1:18080/abort

# Xem các dòng log mới cùng thời điểm:
docker compose logs --tail 80 proxy backend

# Sau khi ghi lại bằng chứng và xong lab:
docker compose down
```

**Không chạy `docker compose down` trong thư mục production hoặc dự án dùng chung**: nó dừng stack Compose tại đó. Xác nhận directory/project name trước khi chạy; chỉ cleanup lab cô lập do người học tạo. Không thêm `--volumes` hoặc prune toàn host theo thói quen vì có thể xóa dữ liệu ngoài lab.

### 23.6. Kết quả kỳ vọng theo cơ chế, không “bảo đảm từng dòng”

| Endpoint | Backend behavior | Dấu hiệu tại NGINX |
|---|---|---|
| `/ok` | HTTP 200 headers/body ngay | Client HTTP 200; `upstream_header_time` nhỏ |
| `/slow` | Chưa gửi response headers trong 5s | NGINX có thể trả HTTP 504 sau ~2s, error log `upstream timed out while reading response header` |
| `/abort` | TCP đóng trước valid HTTP response | NGINX có thể trả HTTP 502, error log `upstream prematurely closed connection` |

Kết quả cụ thể có thể khác nếu backend chưa Ready, proxy retry policy, container image version hoặc test timeout. Khi `/slow` tới t=5s rồi backend cố gửi bytes, nó có thể log disconnected/broken pipe: **backend “success” sau timeout không đảo ngược 504 mà client đã nhận**. Với `/abort`, client tiếp xúc HTTP 502 từ NGINX nhưng backend **không gửi status 502**; đây là minh chứng generated vs forwarded status.

### 23.7. Bài thí nghiệm trong lab

Ghi bảng:

```text
Request path:
Client HTTP status:
Client total elapsed:
NGINX $status:
NGINX $upstream_status:
NGINX $upstream_connect_time:
NGINX $upstream_header_time:
NGINX $upstream_response_time:
NGINX error log line:
Backend "received path=" timestamp:
Backend HTTP response status (if any):
Hypothesis supported:
What evidence is still missing:
```

**Bài hỏi:** Nếu `/slow` tạo 504, TCP connect NGINX→backend có thành công không? *Đáp án:* Trong setup này có, nếu log/capture xác nhận backend đã nhận request và upstream connect nhanh; lỗi ở **response header wait**. Nếu `/abort` tạo 502, backend có gửi HTTP 502 không? *Đáp án:* Không; backend đóng socket **trước** HTTP status, NGINX tự phát 502. Cần ghi actual logs thay vì chỉ dùng kỳ vọng.

## 24. Sơ đồ quyết định cho tình huống production có quyền quan sát

```mermaid
flowchart TD
  A["Client sees HTTP 502/504 or timeout"] --> B["Record source, UTC, method/URL, request ID, HTTP status"]
  B --> C{"Was valid HTTP response received?"}
  C -->|"No: client exception"| D["Client DNS, connect, TLS, deadline and proxy path"]
  C -->|"Yes: 502/504"| E["Identify responder edge/ingress/mesh/backend with logs"]
  E --> F{"Did selected proxy receive request?"}
  F -->|"No"| G["DNS/route/firewall/TLS to this proxy, wrong layer"]
  F -->|"Yes"| H{"Was upstream selected and connected?"}
  H -->|"No"| I["No route/healthy target, DNS, SYN/RST, mTLS, connect timeout"]
  H -->|"Yes"| J{"Did backend receive request ID?"}
  J -->|"No"| K["Proxy->backend TCP/TLS/HTTP framing and capture point"]
  J -->|"Yes"| L{"Did backend generate valid response before proxy deadline?"}
  L -->|"No"| M["Backend queue, DB pool/locks, app deadline, streaming"]
  L -->|"Yes"| N["Return path, proxy parsing, response-size/stream and caller cancel"]
  D --> O["Cross-check client/proxy/backend event timeline"]
  G --> O
  I --> O
  K --> O
  M --> O
  N --> O
  O --> P{"Retry-safe and budget left?"}
  P -->|"No or unknown"| Q["Do not replay writes, reconcile business outcome"]
  P -->|"Yes"| R["Bounded retry with jitter and one owner; record attempts"]
  Q --> S["Controlled remediation, positive/negative tests, p99 and rollback"]
  R --> S
```

Sơ đồ chỉ là **thứ tự thu bằng chứng**: nếu proxy access log không có request, chưa chắc request không đến proxy (log sampling, mismatched route, log ingestion delay). Cần kiểm coverage/clock trước khi kết luận.

## 25. Runbook 12 bước: xử lý 502/504 mà không đổi cấu hình theo phỏng đoán

1. **Chốt một flow:** request ID, URL/method, source/identity, UTC, HTTP/2 hay HTTP/1.1, IPv4/IPv6, timeout nào và response body/header redacted.
2. **Phân biệt HTTP status với exception:** client có thực nhận 502/504 không, hay chỉ `SocketTimeoutException`/`DEADLINE_EXCEEDED`?
3. **Xác định responder:** access logs ở edge/ingress/inner proxy, `status` và `upstream_status` theo từng hop, request correlation.
4. **Đo baseline:** p50/p95/p99, error rate, selected upstream targets, timing fields, retries/logical request, affected zones và time window.
5. **Kiểm DNS/IP family:** source resolver A/AAAA, selected remote IP, proxy settings, gateway route; không để Happy Eyeballs che IPv6.
6. **Kiểm route/TCP:** proxy→upstream actual IP:port, SYN/SYN-ACK/RST/retransmission và return path; phân biệt new/reused socket.
7. **Kiểm TLS:** scheme, SNI/SAN, mTLS/truststore, ALPN và identity đúng proxy-side; không bỏ verify.
8. **Kiểm HTTP framing/headers:** đúng Host/path, protocol HTTP/1.1↔H2, invalid headers, response too big và body streaming.
9. **Kiểm backend:** request ID tới handler chưa, backend queue, DB pool/lock, GC/CPU và downstream calls; outcome trước/sau caller cancel.
10. **Tính timeout/retry budgets:** client/edge/ingress/mesh/app/DB, per-try/total, attempts, idempotency và overload amplification.
11. **Kiểm giả thuyết với đối chứng an toàn:** một read-only request ở nguồn thật, một backend tốt/lỗi tương đương, multi-point capture/log; một biến mỗi lần.
12. **Chốt remediation:** owner/approval/change ID, rollback; hậu kiểm status **và** payload, target, p99, retries, source bị cấm vẫn deny, không double writes và đủ observation window.

Không dùng việc “restart proxy/backend rồi thấy hết lỗi” làm root cause. Restart có thể làm sạch stale pool, DNS cache, conntrack/NAT và GC state cùng lúc; kết quả tốt sau restart **không định vị được cơ chế**.



## 26. Case study A — 502 ngay sau deploy vì upstream port sai

**Bối cảnh giả lập:** Ingress NGINX route `/orders` tới `10.30.2.25:8080`; backend sau deploy thực listen `:9090`. Client HTTPS tới ingress và nhận 502 trong 15 ms.

```text
Client:
  TCP/TLS to ingress :443 OK
  GET /orders -> HTTP 502 in 0.015s

NGINX error:
  connect() failed (111: Connection refused)
  while connecting to upstream 10.30.2.25:8080

Backend:
  process listens on 0.0.0.0:9090
  no listener on :8080
  no request /orders received
```

**Kết luận trong flow đã đo:** proxy **chọn sai port/targetPort hoặc backend không listen port đã cấu hình**; TCP proxy→backend bị RST, chưa có HTTP request/SQL. Không tăng `proxy_read_timeout` hoặc sửa TLS public edge. Cần đối chiếu Service targetPort, containerPort chỉ mang tính mô tả, actual socket listening và proxy selected endpoint. Một `Connection refused` cũng có thể do active firewall REJECT, nên xác minh backend socket/host firewall trước khi kết luận port mapping.

**Hậu kiểm:** correct upstream endpoint theo change có owner, new TCP connect và request ID tới handler, HTTP business 200, không mở port khác ra Internet; IPv4/IPv6 nếu được hỗ trợ và negative-source policy vẫn đúng.

## 27. Case study B — 504 ở 30 giây do backend chờ DB lock

**Bối cảnh:** Người dùng đọc trang báo cáo, edge→ingress→Java backend. NGINX `proxy_read_timeout` 30s; backend query đợi row lock 45s.

| Điểm đo | Quan sát |
|---|---|
| Client | HTTP 504 sau 30.04s |
| Ingress | Connect upstream 3ms, `upstream_header_time=-`, timeout while reading response header |
| Java backend | Request ID vào handler sau 20ms |
| Hikari | 20/20 connections active, nhiều callers pending |
| DB | Long-running transaction/blocking lock 45s |
| Backend final log | HTTP 200 sau 46s, khi proxy đã cancel/đóng |

**Kết luận:** **502/504 không là lỗi route trong case này**: TCP/TLS và request tới handler đã có, nguyên nhân kinh nghiệm là DB lock/pool wait khiến header tới trễ hơn proxy budget. Phải phân tích blocker/query/transaction theo DBA/app owner; một `200` hậu kỳ của backend không chứng minh user đã nhận 200.

**Hậu kiểm:** query/lock latency, pool pending và p99 giảm, proxy 504 giảm, client cancellation cleanup, không tự tăng timeout 30→120s khi hệ thống quá tải.

## 28. Case study C — 502 do upstream mTLS sau cert rotation

**Bối cảnh:** Browser thấy certificate public edge hợp lệ, nhưng ingress Envoy gọi Java backend qua mTLS với client certificate đã hết hạn hoặc CA trust mismatched. Sau rotate cert service mesh, 502 tăng ngay.

```text
Browser -> Edge:
  TLS handshake OK, HTTPS request accepted

Envoy -> Backend:
  TCP handshake OK
  TLS client/server auth fails, transport failure reason records TLS
  Backend HTTP handler never receives request

Browser:
  HTTP 502 generated by gateway
```

**Kết luận:** thất bại ở **proxy→backend TLS/mTLS**, không phải public certificate của client→edge. Cần proxy upstream transport failure reason, SPIFFE/workload identity nếu có, SNI/trust root, backend TLS handshake logs và cert validity. Không tắt mTLS/truststore hoặc trust-all để “cho hết 502”.

**Hậu kiểm:** mTLS identity được phép pass, identity không được phép fail, HTTP app đúng, client TLS #1 vẫn hợp lệ và old/new connections theo contract.

## 29. Case study D — 504 chỉ từ IPv6 do route/return path sai

**Bối cảnh:** Ingress dual-stack chọn upstream IPv6 `2001:db8:30::25:8080` theo AAAA; IPv4 `10.30.2.25:8080` tốt. Route IPv6 ở proxy không có next hop phù hợp hoặc reply bị firewall v6 drop.

```text
curl -4 -> HTTP 200, selected edge/upstream IPv4
curl -6 -> HTTP 504 after upstream connect timeout
Proxy upstream target: [2001:db8:30::25]:8080
Proxy TCP6: SYN retransmissions, no SYN-ACK in source capture
Backend IPv6 capture: no matching SYN (if coverage verified)
```

**Kết luận:** lỗi có thể nằm ở **proxy→IPv6 upstream TCP/routing/ACL/return path**. Không mặc định do DNS client vì proxy đã chọn target IPv6; cần kiểm v6 source IP, FIB, firewall, ND/RA và captures hai đầu. Một `curl -6` tại **client frontend** không luôn ép proxy upstream v6 nếu proxy có own selection policy; phải xác minh upstream IP thật.

**Hậu kiểm:** proxy-selected IPv6 upstream path hoạt động nếu được thiết kế, IPv4 không regression, ICMPv6 ND/Packet Too Big đúng policy, không xóa AAAA âm thầm.

## 30. Case study E — Outer CDN trả 502, inner ingress không hề nhận request

**Bối cảnh:** Người dùng nhận 502 qua CDN, nhìn log backend không thấy request ID. Một kỹ sư kết luận backend down; thực tế CDN origin TLS/port config vừa đổi sai.

| Điểm | Quan sát |
|---|---|
| Client | HTTPS tới CDN edge OK, HTTP 502 |
| CDN/edge logs | Origin connect/SSL error với origin ingress |
| Ingress access log | Không có request ID trong cửa sổ (đã kiểm coverage) |
| Ingress TCP/TLS logs | Failed TLS handshake/SNI mismatch từ CDN origin |
| Backend | Healthy từ đường private có phép khác |

**Kết luận:** 502 do **CDN→origin** boundary, trước inner ingress HTTP routing; backend handler chưa phải nhánh ưu tiên. Backend healthy qua private test **không tự chứng minh CDN path tốt**. Cần origin hostname, TLS SNI, CA/cert, target port/protocol, edge logs; không tắt TLS verify trên CDN.

**Hậu kiểm:** CDN origin HTTPS verifies, request ID đi xuyên tới ingress/backend, cache hit/miss theo thiết kế, allowed origin source policy và client 200; không mở origin direct public vượt WAF.

## 31. Case study F — Browser timeout trước khi ingress có thể trả 504

**Bối cảnh:** Browser SDK đặt request timeout 10s, ingress NGINX read timeout 30s. Backend mất 40s vì DB. Browser ghi “network error after 10s”; NGINX log có thể xuất hiện `499` thay vì 504, backend log 200 lúc 40s.

```text
Client:
  t=0 sends GET
  t=10 aborts call due to its own deadline

Ingress:
  receives request at t=0
  sees client connection closed around t=10
  may log 499 depending NGINX behavior/config

Backend:
  continues processing and logs success at t=40
```

**Kết luận:** Không có bằng chứng browser thực nhận 504. Cần phân biệt **client exception/499** với **proxy-generated 504**, dù nguyên nhân sâu là backend slow. Nếu gateway xử lý khác sau client cancel, log status cũng có thể khác, nên xem request ID và timeline thay vì dựa vào một mã.

**Hậu kiểm:** backend latency và cancellation, proper overall budget, no orphaned DB work, client app actual response; không chỉ tăng client timeout 10→60s.

## 32. Case study G — 502 vì upstream HTTP response headers vượt giới hạn

**Bối cảnh:** Endpoint login tạo nhiều cookies/lượng metadata lớn sau thay đổi. Backend HTTP status 200, headers rất lớn; NGINX error log ghi `upstream sent too big header while reading response header`, client nhận 502.

```text
Backend:
  HTTP/1.1 200 OK
  Set-Cookie: ... huge repeated cookies ...
  Header block size exceeds proxy buffer policy

Proxy:
  upstream sent too big header
  returns HTTP 502

Client:
  502 quickly, even though TCP/TLS upstream works
```

**Kết luận:** **response header size/framing** tại boundary, không phải backend TCP connect timeout. Kiểm cookie duplication, auth/session design, header limits/NGINX proxy buffers và backend metadata. Không chỉ tăng mọi buffer không giới hạn; sửa header bloat khi có thể, thay buffer hẹp theo owner nếu hợp lý.

**Hậu kiểm:** login session vẫn secure, headers hợp lệ, client/browser limits và p99, không lộ tokens trong log khi debug.

## 33. Case study H — 502 chỉ lần đầu sau idle vì reused upstream socket stale

**Bối cảnh:** Proxy upstream pool giữ TCP C1 idle 20 phút; backend/LB idle-close sau 10 phút. Request mới trên C1 bị EOF/RST; lần retry qua C2 thành công. Client thấy 502 hoặc 200 với tail latency tăng tùy retry policy.

```text
t0 backend request 200 on upstream TCP C1
t0+10m backend/LB closes C1 (when verified)
t0+12m proxy reuses old C1
  -> EOF/RST before valid response header
  -> NGINX/Envoy may generate 502
next attempt:
  C2 fresh TCP+HTTP -> 200
```

**Kết luận:** nếu connection IDs, close logs, capture old/new C1/C2 và idle timer match, đây là **stale connection reuse**. Không đoán từ “12 phút” một mình; DB/pool backend cold start hoặc DNS cũng có thể gây lỗi đầu. Kiểm proxy idle eviction/validation, server idle policy và safe retry behavior.

**Hậu kiểm:** test old-connection idle vượt threshold, fresh C2, p99 và attempts/logical call, không retry POST/payment khi không idempotent.



## 34. Case study I — 504 khi backend scale-to-zero và request đầu phải chờ Pod Ready

**Bối cảnh:** Dịch vụ ít traffic được phép scale về zero. Ingress chờ upstream 10s, nhưng cần 15s để scheduler tạo Pod, ứng dụng khởi tạo class/JIT/DB pool và EndpointSlice có target ready. Request đầu sau idle nhận 504; request tiếp theo 200 trong 50ms.

| Timeline giả lập | Sự kiện |
|---|---|
| t=0s | Ingress nhận request, trigger scale-up |
| t=4s | Container start; listener chưa phục vụ |
| t=8s | App đang khởi tạo DB connection |
| t=10s | Ingress timeout và trả 504 |
| t=15s | Pod Ready, target healthy |
| t=16s | Request tiếp theo 200 |

**Kết luận:** có bằng chứng **backend cold start/readiness vượt ingress budget**, không tự là TCP firewall lỗi. Một gateway có thể trả 503 do chưa có target healthy thay vì 504; mã cụ thể phụ thuộc proxy config, cần logs. Kiểm autoscaler events, pending target, Pod startup/readiness, proxy queue, request ID.

**Hậu kiểm:** SLO vs chi phí giữ warm replicas/prewarm, readiness đúng, không gửi traffic trước khi sẵn sàng; không bật synthetic traffic vô hạn che scale-to-zero.

## 35. Case study J — 502 trong rollout khi upstream target đang terminate

**Bối cảnh:** Deployment Java roll Pod A→B; ingress vẫn có pooled HTTP connection tới Pod A. Pod A ngừng process hoặc đóng socket trước khi ingress drain upstream, gây 502 cho một tỷ lệ nhỏ requests dù Pod B healthy.

```text
t=00 Pod A Ready, ingress C1 -> Pod A
t=01 Pod A Terminating, process closes upstream C1
t=02 ingress reuses C1 for new GET
t=02 upstream reset before response header -> HTTP 502
t=03 new connection to Pod B -> HTTP 200
```

**Kết luận:** **draining/race trong lifecycle** nếu matching connection ID và readiness/termination logs xác nhận. Không suy mọi Pod A termination đều là lỗi; phải đối chiếu in-flight contract và retry ownership. Với gRPC/WebSocket, long-lived streams có thể bị cắt dù short GET new connection tốt.

**Hậu kiểm:** endpoint removal/termination grace/preStop/drain, proxy stale-connection handling, request p99 và streaming continuity; không thay liveness probes bừa để “ngăn deploy”.

## 36. Case study K — Retry 502/504 khuếch đại quá tải backend

**Bối cảnh:** Backend đang chậm vì DB pool max=20. Client tự retry 3 attempts, ingress retry 2 attempts, service mesh retry 2 attempts. Logical 200 RPS có thể sinh quá nhiều upstream attempts khi mọi response timeout.

```text
Logical arrivals: 200 requests/s
Client attempts: 3
Ingress attempts per client attempt: 2
Mesh attempts per ingress attempt: 2

Potential attempt multiplier: 3 * 2 * 2 = 12
Theoretical max upstream pressure: up to 2,400 attempts/s
```

**Kết luận:** retries có thể là **hệ số khuếch đại** khiến 504 kéo dài; con số trên chỉ là upper bound giả lập vì deadline, throttling/circuit breaker và short-circuit làm giảm. Thu attempts per logical request, upstream clusters, server load, pool active/pending, backoff và error origins.

**Khắc phục:** một retry owner có kiểm soát, bounded attempts+jitter/global deadline, backpressure/circuit breaker, xử lý bottleneck DB; không bật thêm retries hay tăng mọi timeout. Hậu kiểm throughput, latency, capacity và no duplicate transactions.

## 37. Case study L — Backend tự phát HTTP 502, proxy chỉ chuyển tiếp

**Bối cảnh:** Backend là một API gateway thứ hai. Nó gọi dependency thanh toán và nhận invalid response, tự trả HTTP 502. NGINX ngoài không lỗi transport, nhận valid HTTP/1.1 502 và chuyển tiếp client.

```text
Client -> NGINX:
  HTTP 502

NGINX:
  upstream=inner-gateway:8080
  upstream_status=502
  upstream_header_time=0.035s
  no TCP/TLS error

Inner gateway:
  generates HTTP 502
  root cause: dependency protocol error

Actual application server:
  dependency may not have valid response
```

**Kết luận:** NGINX ngoài **không phát lỗi do connection failure**; nó chỉ forward HTTP response từ inner gateway. Phải đi thêm hop, đọc inner-gateway trace/request ID và downstream captures. Không sửa NGINX read timeout vì proxy ngoài có header 502 hợp lệ ngay.

**Hậu kiểm:** inner gateway nói đúng protocol với dependency, HTTP 200 business path, no retries double write, correct WAF/auth. Nên ghi **proxy nào tạo status** thay vì “nginx 502” chung chung.

## 38. Case study M — 504 do outbound NAT/return path của proxy→backend

**Bối cảnh:** Ingress proxy chạy trong private subnet, backend nằm ở network khác qua transit/NAT. DNS chọn đúng backend IP, route outbound SYN tới gateway nhưng return SYN-ACK đi theo route B không giữ NAT state. NGINX ghi `upstream timed out while connecting`, client nhận 504 (theo config/product).

| Vị trí | Quan sát |
|---|---|
| Proxy | SYN retransmissions tới backend port |
| NAT/transit A | Thấy original→translated SYN |
| Backend | Nhận SYN, gửi SYN-ACK về translated source |
| Return route | SYN-ACK tới NAT B không có mapping |
| Proxy | Không nhận SYN-ACK, connect timeout |
| Backend HTTP logs | Không có request, vì TCP chưa established |

**Kết luận:** **asymmetric return/NAT state** là ứng viên mạnh nếu captures/counters cả hai chiều khớp; backend `ss -ltn` healthy nhưng flow không hoàn thành. Không tăng read timeout hoặc đổi auth header. Sửa route symmetry/NAT configuration theo owner, không mở `0.0.0.0/0`.

**Hậu kiểm:** verified SYN/SYN-ACK/ACK và HTTPS app, both paths, IPv4/IPv6 khi áp dụng, security negative source deny và resilience khi failover.

## 39. Case study N — 504 chỉ khi payload lớn do PMTUD/HTTP streaming

**Bối cảnh:** IPv6 backend trả `/health` nhỏ 200; response report lớn bị treo qua tunnel có MTU thấp. TCP handshake và TLS nhỏ OK. Proxy đang chờ response body hoặc upstream packet transfer và có thể timeout/reset theo giai đoạn đã gửi headers.

```text
Small response:
  TCP6 + TLS + HTTP response 200

Large response:
  Headers may already have been sent
  Large packets retransmit / path MTU exceeded
  ICMPv6 Packet Too Big possibly filtered
  Proxy read/streaming timer expires
  Client sees timeout, truncated 200 or reset;
  HTTP 504 may be emitted only if response status not yet committed.
```

**Kết luận:** size-dependent failures gợi **PMTUD/ICMPv6 Packet Too Big, TCP MSS, tunnel overhead hoặc app streaming/backpressure**; không đủ để kết luận chỉ từ payload lớn. Kiểm capture, ICMPv6, path MTU, proxy buffer/body timing và backend send queue. **Nếu đã gửi HTTP headers 200 tới client, proxy thường không thể đổi thành 504 sau đó**: quan sát truncated stream/reset khác với 504 thực.

**Hậu kiểm:** payload nhỏ/vừa/lớn trong rate limit được duyệt, TCP retransmission và HTTP body integrity, không chặn ICMPv6 cần thiết, không giảm MTU toàn mạng theo phỏng đoán.

## 40. Case study O — Security regression: 502 hết nhưng nguồn trái phép truy cập được

**Bối cảnh:** Sau sự cố 502 do ingress→backend egress policy sai, nhóm mở rule `0.0.0.0/0` hoặc `::/0` cho backend port để test. HTTP 200 trở lại, nhưng đồng thời guest network/unauthorized Pods truy cập được endpoint private.

| Test | Kết quả sau thay đổi | Kết luận |
|---|---|---|
| Authorized application Pod | HTTP 200 | Positive path PASS |
| IPv4 denied canary source | HTTP 200 | **Security FAIL** |
| IPv6 denied canary source | HTTP 200 | **Security FAIL** |
| Backend app logs | Request đến từ nhiều source hơn | Cần audit identity/policy |
| TLS certificate | Có thể valid | Không thay thế network AuthZ |

**Kết luận:** remediation **FAIL** mặc dù mã 502/504 không còn, vì mở rộng trust boundary. Owner phải xác định **đúng source CIDR/service account/identity, port, route và policy precedence** để sửa hẹp; nếu security gate vi phạm thì rollback theo quy trình.

**Hậu kiểm:** positive legitimate sources PASS, negative tests từ **canaries được ủy quyền** vẫn bị deny, TLS/mTLS/HTTP AuthZ còn nguyên; không port scan hoặc thử vào dịch vụ không được cấp quyền.



## 41. Ba mươi ngộ nhận thường gây chẩn đoán 502/504 sai

1. **“HTTP 502 chắc chắn do backend trả 502.”** Proxy có thể tự tạo 502 khi upstream reset hoặc gửi invalid response.
2. **“HTTP 504 chắc chắn do mạng bị rớt packet.”** Backend queue/DB lock cũng làm proxy hết response deadline.
3. **“Một lỗi 502 thì phải tăng proxy timeout.”** Lỗi TLS/protocol/connection refused sẽ không thành công chỉ vì đợi lâu hơn.
4. **“504 là lỗi người dùng không kết nối được tới proxy.”** 504 là HTTP response; client có thể đã TCP/TLS tới proxy tốt.
5. **“Browser báo timeout 30s nghĩa nó nhận HTTP 504.”** Có thể là client-side exception với `http_code=000`.
6. **“NGINX log 499 là chuẩn HTTP 499 backend gửi.”** 499 là convention trong log NGINX, thường client closed request.
7. **“Cùng status code nghĩa cùng root cause.”** 502 do TCP RST khác 502 do TLS trust hoặc malformed header.
8. **“`Server: nginx` chứng minh NGINX phát sinh status.”** Headers có thể bị forward/rewrite/cached; cần log từng hop.
9. **“Edge HTTP 200 chứng minh backend đang tốt.”** Có thể response cached/health local không tới backend.
10. **“Proxy access log không có request nghĩa gói chưa tới proxy.”** Log sampling, route scope, clock skew và ingestion lag có thể khiến thiếu.
11. **“TCP connect tới edge thành công nghĩa edge→backend đã connect.”** Hai physical connections khác nhau.
12. **“Backend ping tốt nghĩa TCP:8080 đã listen.”** ICMP echo không kiểm HTTP listener/port.
13. **“Backend `ss -ltn` có port 8080 nghĩa proxy route không bị chặn.”** Còn source policy/NAT/return route.
14. **“SYN/RST có IP backend chắc do backend process phát.”** Middlebox có thể inject/rewrite RST.
15. **“TCP SYN/SYN-ACK/ACK đủ chứng minh HTTPS thành công.”** TLS SNI/CA/mTLS và HTTP Host/path còn độc lập.
16. **“TLS public cert tốt nghĩa upstream mTLS tốt.”** Client→edge và proxy→backend có trust/identities riêng.
17. **“SSL cert error có thể chữa bằng `curl -k` để cho pass.”** Bỏ verify che lỗi bảo mật, không phải remediation.
18. **“NGINX `proxy_read_timeout` là giới hạn tổng request.”** Thường là khoảng chờ giữa các reads, không luôn tổng wall clock.
19. **“`upstream_connect_time` nhỏ nghĩa backend đã gửi response.”** Chỉ connect, chưa headers/body.
20. **“`upstream_response_time` một giá trị nghĩa một attempt.”** Retry/internal redirects có thể tạo nhiều upstream entries; cần format.
21. **“HTTP 504 lúc 30s chắc chính NGINX read_timeout 30s.”** Edge/mesh/inner proxy có timer khác, phải match log.
22. **“Backend log 200 sau 45s nghĩa user không thể đã nhận 504 lúc 30s.”** Có thể proxy đã hết deadline trước.
23. **“Khi đã gửi HTTP headers 200, proxy vẫn luôn đổi được thành 504.”** HTTP status đã committed thường không đổi; stream có thể truncate/reset.
24. **“Bật retry mọi 502/504 là vô hại.”** POST có thể đã commit trước response loss; retries có thể duplicate.
25. **“Retry ở client và mesh không nhân tải.”** Attempts có thể tăng theo tích số tầng.
26. **“Cùng request ID chắc chắn chỉ có một backend operation.”** Retries/fan-out có thể nhiều attempts.
27. **“IPv4 200 nghĩa IPv6 cũng OK vì cùng hostname.”** Happy Eyeballs fallback che lỗi v6.
28. **“Kubernetes Service Ready nghĩa mọi Pod route/method healthy.”** Readiness/target selection/DB dependencies có thể khác.
29. **“Restart backend thấy hết 502 chứng minh backend code lỗi.”** Restart cũng làm mới socket pools/DNS/NAT/deployment state.
30. **“Cho `0.0.0.0/0`, `::/0` vào firewall để hết 504 là remediation PASS.”** Positive traffic có thể tốt nhưng security gate FAIL.

**Tư duy đúng:** status là **triệu chứng**, error detail + connection/request timeline + backend outcome mới tạo bằng chứng. Phải luôn biết **HTTP responder và upstream attempt** ở từng hop.

## 42. Hai mươi lăm bài luyện tập kèm đáp án

**Bài 1.** Client nhận `HTTP/1.1 502 Bad Gateway` sau 20 ms. Có đủ khẳng định backend server trả status 502 không?

*Đáp án:* Không. Proxy/edge có thể tạo 502 do upstream reset/TLS/protocol. Cần matched access/error logs, upstream status/target và backend response record.

**Bài 2.** Một NGINX log `status=504`, `conn_time=0.003`, `header_time=-`, `up_time=30.001`. Nên ưu tiên kiểm đâu?

*Đáp án:* Upstream response header không tới trước deadline hoặc bị nghẽn; xem NGINX error log `while reading response header`, backend arrival/processing/DB/queue và timeout config. Connect 3ms giảm ưu tiên TCP connect failure cho flow đó.

**Bài 3.** Backend nhận HTTP request, SQL chờ lock 45 giây, NGINX read timeout 30 giây. Backend log “200” ở giây 46. Client có thể đã nhận 504 ở giây 30 không?

*Đáp án:* Có. Backend xử lý xong quá muộn, connection upstream/caller có thể đã bị proxy đóng. Cần correlate cùng request ID và response/commit timestamps.

**Bài 4.** NGINX log `connect() failed (111: Connection refused) while connecting to upstream :8080`. Có nên tăng `proxy_read_timeout`?

*Đáp án:* Không. Lỗi khi TCP connect, chưa đọc HTTP. Kiểm selected backend IP:port, listener/Service targetPort, server firewall REJECT hoặc active reset.

**Bài 5.** Proxy HTTPS frontend certificate đúng nhưng proxy→backend mTLS fail. Browser sẽ luôn thấy `SSLHandshakeException` trực tiếp hay có thể thấy 502?

*Đáp án:* Có thể thấy 502 từ proxy, vì browser TLS #1 vẫn tốt còn TLS #2 giữa proxy/backend fail. Kiểm upstream transport failure reason/SNI/cert identity.

**Bài 6.** `curl` trả `http_code=000` và client timeout, có phải HTTP status 000 do backend tạo không?

*Đáp án:* Không. 000 thường là placeholder của curl khi chưa nhận HTTP response status hợp lệ. Kiểm DNS/TCP/TLS/deadline, không gọi HTTP 000 là mã chuẩn.

**Bài 7.** Edge trả `502`, ingress access logs không có request, backend TCP port healthy. Kết luận chắc chắn backend code lỗi?

*Đáp án:* Chưa. Có thể edge→ingress DNS/TLS/port/path, nhưng cũng phải xác minh log coverage/ingestion/sampling trước khi kết luận request chưa đến.

**Bài 8.** `curl -4` tới URL trả 200; `curl -6` timeout. Default curl trả 200. Đã đủ nói dual-stack khỏe không?

*Đáp án:* Không. Default có thể fallback IPv4; phải kiểm v6 selected IP, source route, ND, firewall/return path, listener và proxy upstream family.

**Bài 9.** `curl --resolve 'api.lab.test:443:198.51.100.20'` trả 200. Có chứng minh normal DNS A record đã được sửa không?

*Đáp án:* Không. `--resolve` override resolution cho mapping đó; kiểm DNS riêng từ source thật. Lệnh vẫn giữ hostname/SNI để xác minh TLS ở target.

**Bài 10.** NGINX `upstream_status=502, 200` nhưng `status=200` cho client. Có bao nhiêu attempts?

*Đáp án:* Ít nhất đã ghi nhiều upstream statuses/tries tương ứng trong log format; cần đọc `upstream_addr`, request ID, proxy retry config và version. Final HTTP 200 có thể che thất bại attempt đầu.

**Bài 11.** HTTP backend gửi headers 200, sau đó body stream dừng 40s. Proxy read timeout 30s; client sẽ luôn thấy HTTP 504?

*Đáp án:* Không. Nếu response headers 200 đã gửi downstream, proxy thường không thể đổi status thành 504; client có thể thấy truncated body/reset/timeout. Xem bytes/status committed và stream logs.

**Bài 12.** Envoy log `UF` cho proxy→backend, client nhận 502. Có đủ nói backend machine down?

*Đáp án:* Chưa. `UF` gợi upstream connection failure: sai port, route/firewall, TLS, no listener, network policy. Kiểm actual host/transport failure reason/capture.

**Bài 13.** Hikari `connectionTimeout=30000ms` trong Java backend, NGINX cũng trả 504 sau 30s. Điều nào cần làm trước?

*Đáp án:* Xác nhận Hikari error là **pool acquisition** và thời gian có trùng request ID hay không, pool active/pending, DB lock/connection creation. Không suy driver TCP connect timeout 30s hoặc tăng cả hai timers mù.




**Bài 14.** Ingress service mesh có `per-try timeout=5s`, thử 3 lần, outer client deadline 10s. Có đảm bảo client chờ 15s không?

*Đáp án:* Không. Global deadline 10s và các giới hạn khác có thể cắt sớm, retries/backoff tiêu ngân sách. Cần event timeline theo từng attempt và parent deadline.

**Bài 15.** NGINX ghi `499` cho request, backend log 200 sau 40s. Vì sao?

*Đáp án:* Trong NGINX, 499 thường là client đóng/cancel trước khi proxy trả response; backend có thể vẫn xử lý và log success muộn. Kiểm client deadline, cancellation propagation và request ID.

**Bài 16.** `curl -w` có `time_connect=0.05`, `time_appconnect=0.18`, `time_starttransfer=30.1` và `time_total=30.2`. Có thể cộng thành 60.53 giây không?

*Đáp án:* Không. Các mốc là cumulative; total ~30.2 giây. Chênh giữa TLS và first byte gần 29.92s ở direct HTTPS path đơn giản, gợi upstream/app wait nhưng chưa chỉ rõ hop.

**Bài 17.** Backend NGINX port :8080 trả TLS handshake khi ingress gửi HTTP plaintext. Root cause gần nhất?

*Đáp án:* Upstream **scheme/port/protocol mismatch**; TCP connect có thể tốt nhưng response HTTP không hợp lệ. Sửa proxy_pass scheme/port theo kiến trúc, không tắt TLS.

**Bài 18.** Ingress chọn Pod A `10.30.2.25` mới Terminating, Pod B Ready. Request đầu 502, retry tới B 200. Điều gì cần hậu kiểm?

*Đáp án:* Upstream endpoint health/drain, readiness transitions, connection reuse/GOAWAY, in-flight streams, retry/attempt ratio và business continuity. Không chỉ health của Pod B.

**Bài 19.** Client POST thanh toán nhận proxy 502 sau khi backend commit nhưng trước response. Có được tự retry POST?

*Đáp án:* Không khi chưa có idempotency key/reconciliation. Status 502 không chứng minh server chưa commit; cần unique business operation ID và outcome confirmation.

**Bài 20.** Proxy nhận SYN-ACK từ backend nhưng không nhận HTTP headers trước 30s. Nên ưu tiên kiểm những gì?

*Đáp án:* Proxy TLS/HTTP request sent? backend request ID, handler queue/DB lock, header generation, mTLS/protocol mismatch, timeout per phase. TCP connect thành công không tự chứng minh application nhận request.

**Bài 21.** Chỉ GET `/health` tới CDN edge trả 200, nhưng `/orders` qua backend trả 504. Có chứng minh backend healthy hoàn toàn không?

*Đáp án:* Không. `/health` có thể được edge cache hoặc trả local; cần endpoint read-only đi xuyên vào đúng backend dependency, request ID và trace.

**Bài 22.** AWS ALB-like log có LB `502` và target status không có. Có đủ kết luận target code bug không?

*Đáp án:* Chưa. LB có thể phát 502 trước valid target HTTP status. Xem target connection errors, TLS/port, logs/captures và schema sản phẩm, không suy target trả 502.

**Bài 23.** HTTP/3 request qua UDP/443 lỗi, HTTP/2 TCP/443 tốt. TCP `tcpdump port 443` đã kiểm được QUIC chưa?

*Đáp án:* Nếu filter `tcp` thì chưa. Cần UDP/443/QUIC logs, negotiated protocol, NAT UDP mapping và fallback. Không tìm TCP SYN cho QUIC.

**Bài 24.** Sau khi mở ingress rule từ `0.0.0.0/0`, 502 biến mất. Có thể report remediation PASS?

*Đáp án:* Không; mở quá rộng có thể làm nguồn không được phép truy cập. Positive/negative tests từ canary được ủy quyền, AuthZ/TLS và least privilege phải PASS.

**Bài 25.** Sự cố xảy ra sau 12 phút idle khi proxy reuse upstream C1. Một curl mới tức thì trả 200. Đã chứng minh lỗi hết chưa?

*Đáp án:* Không. Curl mới thường thử C2, không kiểm old pooled socket C1. Cần thí nghiệm reuse sau >12 phút idle, proxy/backend connection IDs, FIN/RST/idle timer và error/latency sau canary change.

### 42.1. Bài tập tổng hợp: đọc cùng một request qua ba hops

```text
Client:
  03:10:00 GET /orders reqid=R123
  03:10:30 HTTP 504

Edge:
  R123 upstream=ingress, status=504
  upstream_status=504, total=30.020s

Ingress NGINX:
  R123 upstream=backend:8080
  status=504
  connect=0.002
  header_time=-
  response_time=30.000

Backend:
  03:10:00.030 received R123
  03:10:01.000 waits DB lock
  03:10:44.000 query finishes
  03:10:45.000 handler logs 200
```

*Hỏi:* Proxy nào tạo 504? TCP proxy→backend có bị chặn không? Có nên tăng client connect timeout?

*Đáp án:* Trong bằng chứng giả lập, **ingress** có upstream response timeout (nếu error log xác nhận), edge **forward** 504 từ ingress. Upstream TCP connect nhanh, backend nhận R123; ưu tiên DB lock/app processing 45s, không phải TCP connect failure. Tăng client connect timeout không sửa. Remediation nên xử lý DB/blocking và cancellation/timeout budget theo owner, kiểm p99, retry ratio và business outcome.

### 42.2. Bài tập tổng hợp: 502 xuất hiện trước khi request vào Java

```text
Client:
  POST /checkout returns HTTP 502 at 0.025s

Ingress Envoy:
  upstream cluster=checkout
  upstream host=10.30.2.26:8443
  response flag=UF
  transport failure reason=TLS certificate verify failed

Java backend:
  TLS listener on 8443
  No HTTP handler request ID
  Newly rotated intermediate certificate
```

*Hỏi:* Có phải backend SQL code gây 502? Tăng `proxy_read_timeout` hữu ích không? Có nên tắt verify?

*Đáp án:* Không có bằng chứng Java HTTP handler hay SQL được gọi; lỗi ở **upstream TLS verification** giữa Envoy và backend. Timeout đọc HTTP không giải quyết trust. Owner kiểm CA/intermediate chain, SNI/SAN, mTLS identity và cert rollout; **không tắt verification**. Hậu kiểm allowed identity pass, denied identity fail và status/trace đúng.

### 42.3. Bài tổng hợp: retry khiến một HTTP 502 thành business disaster

Một payment request qua proxy nhận 502 vì upstream connection đóng **sau khi backend commit**. Java client retry ba lần không có idempotency key, logs có hai payment IDs khác nhau cho cùng logical operation.

*Đáp án:* Đây là **outcome ambiguity và duplicate side effect**. Cần dừng replay không kiểm soát, reconcile bằng stable business operation ID, áp idempotency key/unique constraint hoặc outbox đúng transaction boundary, đo attempts per logical request, và xác nhận proxy/client retries không tạo thêm writes. Việc đổi idle timeout có thể giảm trigger nhưng **không thay thế bảo vệ nghiệp vụ**.


## 43. Mẫu biên bản sự cố 502/504 dựa trên chứng cứ

Các dữ liệu sau đều **giả lập** để minh họa cách báo cáo. Không dùng các timestamp, IP và kết luận này để mô tả mạng thật. Biên bản nên đủ để kỹ sư khác **truy lại cùng request/attempt** và kiểm tra từng giả thuyết.

### 43.1. Ví dụ: 504 do database lock phía backend

| Trường | Ví dụ giả lập |
|---|---|
| Incident ID | `INC-502504-008` |
| Severity & impact | Checkout GET /orders p99 xấu, ~18% HTTP 504 trong một zone |
| Bắt đầu và kết thúc UTC | `2026-12-08T03:10:00Z` – `03:45:00Z` |
| Source | Ingress NGINX Pod `ingress-a` / namespace `shop` |
| Client group | Authorized users qua edge IPv4; IPv6 kiểm riêng |
| URL/method | `GET https://api.lab.test/orders` (read-only test representative) |
| Client status | HTTP 504, latency ~30.04s |
| Request ID | `lab-R123` xuyên edge→ingress→backend |
| Edge log | `status=504, upstream_status=504`, ingress selected |
| Ingress log | `status=504, upstream=10.30.2.25:8080` |
| NGINX timing | Connect 3ms, header_time missing, upstream time 30s |
| NGINX error log | `upstream timed out while reading response header` |
| DNS & route | Upstream IP selected đúng, TCP handshake established |
| Proxy→backend PCAP | HTTP request bytes đến backend, backend ACK |
| Backend app log | Request ID vào handler ở t+20ms |
| DB/pool | 20/20 connections active, lock wait 45s |
| Backend final outcome | App log 200 lúc t+46s sau proxy 504 |
| Giả thuyết loại bớt | DNS/connect/TLS upstream failure cho flow đã đo |
| Root cause trong scope | Backend lock/pool wait vượt proxy response budget |
| Điều chưa biết | Chưa đo mọi zones/IPv6/HTTP2 streams, SQL transaction cancel semantics |
| Remediation owner | App/DBA + ingress/network coordination |
| Biện pháp đề xuất | Fix blocker/query/transaction, giới hạn concurrency và cancellation theo change |
| Không làm | Tăng `proxy_read_timeout` 30→120s khi chưa có SLO/capacity |
| Hậu kiểm | p99, 504, pool pending, DB lock, per-attempt traces, no duplicate writes |
| Security controls | Denied sources still blocked; TLS verification unchanged |
| Rollback | Change ID, threshold stop/rollback, monitor post-rollback state |

**Kết luận vừa mức bằng chứng:**

> Với request `lab-R123`, edge nhận và chuyển tiếp 504 do ingress phát. NGINX ingress lập TCP upstream trong khoảng 3 ms, request đã tới handler Java, nhưng response header không tới trước ngưỡng 30 giây. Java/DB telemetry của cùng request cho thấy chờ khóa trong khoảng 45 giây và handler chỉ hoàn tất sau thời điểm proxy đã timeout. **Trong flow này, nguyên nhân 504 là phản hồi backend đến muộn do database contention**, không phải TCP connect failure. Cần xác minh remediation bằng end-to-end latency, proxy 504 rate, DB lock metrics và retry/cancellation behavior thay vì chỉ tăng timeout.

### 43.2. Một báo cáo không đủ bằng chứng phải viết thế nào?

> Quan sát ban đầu: người dùng nhận HTTP 502 ở URL `/checkout` sau rollout. Chưa có proxy upstream target, request ID, error details, selected IP family hoặc backend arrival log; chưa xác định status do edge, ingress hay backend tạo. **Giả thuyết mở** gồm wrong target port, upstream TLS/mTLS, stale pool socket và backend/protocol error. Cần thu client UTC/status, access+error logs tại từng proxy, route/DNS/TCP/TLS, backend request ID; **chưa đủ cơ sở** để chỉnh `proxy_connect_timeout`/`proxy_read_timeout` hay firewall.

Viết “chưa đủ bằng chứng” khi telemetry thiếu là **đúng chuyên môn**, thay vì gán root cause giả. Nếu không thể lấy logs vì giới hạn quyền, chuyển ticket cho owner có quyền và nêu phép đo cần thực hiện.

### 43.3. Template điền cho mỗi request và mỗi upstream attempt

```text
INCIDENT_ID / OWNER:
CHANGE_ID / LAST_KNOWN_GOOD:
EVENT_WINDOW_UTC / CLOCK_SYNC:
CLIENT_SOURCE / IDENTITY / NETWORK_NAMESPACE:
REQUEST_METHOD_PATH (REDACTED):
REQUEST_ID / TRACE_ID:
HTTP_VERSION / PROTOCOL / IP_FAMILY:
CLIENT_REMOTE_IP / PROXY_USED:
CLIENT_STATUS_OR_EXCEPTION:
CLIENT_DNS_CONNECT_TLS_TTFB_TOTAL:
EDGE_RESPONDER / STATUS / UPSTREAM_STATUS:
INGRESS_PROXY_RESPONDER / STATUS / RESPONSE_DETAILS:
PROXY_SELECTED_UPSTREAM_IP_PORT:
PROXY_CONNECT_HEADER_RESPONSE_TIMES:
PROXY_ERROR_LOG_MATCH:
UPSTREAM_ATTEMPT_COUNT / HOSTS:
TCP_SYN_SYNACK_RST_FIN_CAPTURES:
PROXY_TO_BACKEND_TLS_SNI_CERT_MTLS:
BACKEND_REQUEST_ARRIVAL / HANDLER_SPAN:
BACKEND_DEPENDENCY_DB_POOL_LOCK_TRACE:
BACKEND_RESPONSE_GENERATED_AND_DELIVERED:
BUSINESS_OUTCOME / IDEMPOTENCY:
OBSERVED_FACTS:
HYPOTHESES_SUPPORTED:
HYPOTHESES_NOT_YET_TESTED:
REMEDIATION_PROPOSAL / OWNER / APPROVAL:
ROLLBACK_TRIGGER_AND_PLAN:
POST_CHANGE_POSITIVE_NEGATIVE_TESTS:
POST_CHANGE_P95_P99_RETRY_RATIO:
LIMITATIONS_AND_SECURITY_REDACTION:
```

Chỉ lưu **tham chiếu log/capture có quyền**; không sao chép Authorization/Cookie/JWT, DB URL có password, nội dung payment, SQL chứa dữ liệu khách hàng hoặc private keys vào ticket. Header/cert metadata và client IP có thể vẫn nhạy cảm. Giới hạn retention và đối tượng truy cập theo policy.

## 44. Ma trận xác minh sau khắc phục: status chưa đủ để đóng incident

### 44.1. Positive tests theo từng boundary

| Nhánh thử | Dữ kiện cần đo | Kỳ vọng |
|---|---|---|
| Client→edge DNS/TCP/TLS | Resolved A/AAAA, selected IP, SYN/TLS, cert trust | Đúng family, TLS policy và route |
| Edge→ingress | Real selected origin, TCP/TLS, response details | Không origin connect/SSL error |
| Ingress→backend | Upstream IP/port, TCP/TLS/mTLS, HTTP request ID | Backend thực nhận request |
| Backend→DB/dependency | Handler latency, pool usage, SQL/HTTP/gRPC status | Hoàn tất trong budget, không queue bất thường |
| Response return | Backend writes, proxy reads, edge forwards, client receives | Valid status/body, không reset/truncate |
| HTTP 502/504 rates | Per proxy, target, route, zone, family | Trở về baseline/SLO, không ẩn qua retry |
| Idempotent retries | Attempts/logical call, backoff/deadline | Bounded, no storm |
| Non-idempotent operations | Stable business key và transaction outcome | Không duplicate write/charge |
| Long-lived connections | WebSocket/gRPC streams, idle-reuse, draining | Continuity/reconnect đúng contract |
| Bulk response | Payload nhỏ/vừa/lớn theo quyền | Không PMTUD/stream stall, giữ checksum/length |

Không yêu cầu tất cả hệ thống có IPv6, QUIC hay gRPC. Các phép ngoài architecture contract đánh dấu **N/A có lý do**; không tự gắn PASS. Nếu chưa có monitoring hoặc request ID, đánh dấu **UNKNOWN** và nêu rủi ro release thay vì tô xanh.

### 44.2. Negative tests để chắc không phá bảo mật

| Kiểm tra được ủy quyền | Mong đợi |
|---|---|
| Denied source subnet/canary identity | Không truy cập được service private |
| Không có mTLS client identity hợp lệ | TLS/mTLS fail đúng policy |
| AuthZ của endpoint admin | 403/401 theo contract, không bypass qua edge |
| Invalid Host/SNI trong lab | Không route nhầm tenant/backend |
| IPv6 exposure không chủ đích | Không được public reachability chỉ vì sửa `::/0` |
| Direct backend path không được phép | Không bypass edge/WAF/egress proxy |
| Quota/rate-limit đã định | Không bị vô hiệu hóa do “để hết 502” |

Negative test **không** là lời cho phép scan hay brute-force: chỉ dùng authorized canary source/identity, một số requests hẹp theo owner. Nếu không có quyền kiểm, ghi UNKNOWN và dựa trên review effective policy trong quyền hợp lệ, không mở rộng hoạt động tự ý.

### 44.3. Observation window phải phủ triệu chứng gốc

Nếu 502 chỉ xuất hiện **ở request đầu sau 12 phút idle**, một GET thành công ở t+30s không đủ; cần kiểm retained upstream C1 sau khoảng rỗi có điều khiển và fresh C2. Nếu 504 xảy ra khi burst 200 RPS, một GET một lần không đo tải/queue nhưng **không được tạo burst production trái phép**; dùng existing metrics, synthetic load trong test environment và canary có rate limits.

### 44.4. Rollback không chỉ đổi config

Một rollback route/NAT/LB/cert có thể để lại **DNS cache, pooled TCP sessions, conntrack translations, in-flight retries, TLS sessions và proxy draining**. Khi rollback, phải đo lại traffic cũ/mới, error rate, security policy và business outcome, không khẳng định “rollback done = user fixed”.

## 45. Khi nào chuyển cho nhóm nào? Handoff ngắn mà có bằng chứng

| Nhóm chịu trách nhiệm gần nhất | Bằng chứng cần gửi |
|---|---|
| DNS/network | Resolved A/AAAA từ source, selected IP, FIB, SYN/return path, flow log ID |
| Firewall/security | Matched rule/source identity, drop/reject counters, positive & negative tests |
| Cloud/LB/ingress | Origin/target selection, LB-generated vs target status, timeout/connection logs |
| Service mesh | Upstream cluster/host, response flags/details, mTLS transport failure reason |
| Backend app | Request ID arrival, handler spans, queue/GC, response header/body timestamps |
| DBA/platform | Hikari active/pending, DB locks/slow query, statement/transaction timeout |
| Client SDK | Actual library/version, retry attempts, connect/read/total timeout, socket reuse |
| SRE/change owner | Baseline/SLO/error budget, approved change, canary, rollback, security signoff |

Một handoff hiệu quả không chỉ nói “network issue” hoặc “backend issue”; nó nói **điểm cuối cùng có bằng chứng PASS** và **boundary tiếp theo chưa có bằng chứng**. Ví dụ:

> Proxy→backend TCP đã established, backend handler ghi request ID và đang chờ Hikari pool 25s; NGINX trả 504 ở 30s. Nhờ app/DBA xem pool/lock và cancellation, nhóm ingress theo dõi upstream time và client budget. Chưa có dấu hiệu upstream TCP route bị drop trong flow này.

Nếu không có bằng chứng phân biệt, giữ nhiều giả thuyết và yêu cầu **phép đo cụ thể**, không chuyển ticket lòng vòng giữa network/app.



## 46. Checklist cuối bài và tổng kết

### 46.1. Checklist có thể dùng trong buổi xử lý incident

- [ ] Đã ghi source, URL/method, UTC, impact, protocol, actual remote IP/family và client timeout/status.
- [ ] Đã xác nhận client **nhận HTTP 502/504** hay chỉ có exception, không gọi `http_code=000` là HTTP status.
- [ ] Đã định danh **responder tạo status** ở CDN/edge, ingress, Envoy/mesh, backend proxy hay backend app.
- [ ] Đã có request ID/trace ID xuyên từng hop, ghi retries/attempts riêng và xác nhận log coverage.
- [ ] Đã so trạng thái **client→proxy frontend** và **proxy→upstream/backend** như hai kết nối khác nhau.
- [ ] Đã ghi selected upstream target IP:port, source interface, source identity và proxy settings thực.
- [ ] Đã phân biệt DNS client và DNS proxy upstream, A/AAAA/IPv4/IPv6, proxy bypass và FQDN/SNI.
- [ ] Khi cần ép IP bằng `--resolve`, đã ghi DNS bị override và kiểm hostname/cert vẫn đúng.
- [ ] Đã so TCP SYN/SYN-ACK/RST/retransmission và return path tại **đúng boundary**, không suy drop từ một pcap.
- [ ] Đã xem TLS/mTLS ở frontend và upstream **riêng**, SNI/SAN/ALPN/truststore/workload identity.
- [ ] Không dùng `curl -k`, trust-all hoặc tắt mTLS để làm một phép thử PASS.
- [ ] Với NGINX, đã đọc `$status`, `$upstream_status`, `$upstream_addr`, connect/header/response timings và error log.
- [ ] Đã xét multi-upstream entries và retry nên một HTTP 200 cuối có thể che attempt 502 ban đầu.
- [ ] Với Envoy, đã đọc upstream cluster/host, response flags/details và transport failure reason theo version.
- [ ] Với managed LB, đã tách LB-generated và target-generated status, hiểu log sampling/aggregation.
- [ ] Đã phân loại connect timeout, upstream read/header timeout, client deadline, body stream và proxy idle timers.
- [ ] Không coi `proxy_read_timeout` là tổng request deadline, không coi 504 ở 30s là chắc timer NGINX.
- [ ] Đã kiểm backend có thực nhận request ID trước khi suy app chậm; backend log 200 muộn không phủ nhận proxy 504.
- [ ] Đã đọc application queue, Hikari/JDBC pool, SQL lock, GC, CPU và downstream HTTP/gRPC calls khi request tới handler.
- [ ] Khi 502 do HTTP invalid headers/scheme, đã xem Host/port/HTTP version/response framing/buffer policy.
- [ ] Khi 502 chỉ sau idle, đã kiểm reused C1 vs fresh C2, FIN/RST/NAT/LB idle state và server close.
- [ ] Khi lỗi xuất hiện sau rollout, đã kiểm Pod/EndpointSlice/readiness, upstream target health và drain/GOAWAY.
- [ ] Nếu HTTP/2/gRPC/WebSocket/QUIC được dùng, đã kiểm protocol/stream-specific behavior, không giả định GET HTTP/1.1 đại diện.
- [ ] Với 504 chỉ payload lớn, đã xét PMTUD/MSS/ICMPv6 và streaming/body timeout, không quy DNS chỉ từ kích thước.
- [ ] Với nhiều proxy, đã biết **proxy nào generate vs forward HTTP status**, không dùng `Server` header làm bằng chứng duy nhất.
- [ ] Đã đo timing bằng monotonic elapsed, không cộng trùng curl cumulative metrics, ghi UTC để ghép log.
- [ ] Đã kiểm client và proxy retries, backoff/jitter, global budget, cancellation và attempts per logical operation.
- [ ] Không retry POST/COMMIT hay gRPC write không idempotent chỉ vì thấy 502/504; phải reconcile business outcome.
- [ ] Đã có một **positive test** được phép ở source/route thật và **negative security controls** được owner duyệt.
- [ ] Không mở `0.0.0.0/0`/`::/0`, port public, bypass WAF/NetworkPolicy/AuthZ hoặc tắt TLS để xóa mã lỗi.
- [ ] Nếu dùng lab Docker Compose, chỉ tạo/chạy trong sandbox riêng, port bind loopback, cleanup đúng project.
- [ ] Không restart/flush conntrack/clear VPN SA, ép large load hoặc scan production theo phỏng đoán.
- [ ] Sau change, đã theo dõi p95/p99, 502/504 tại từng hop, retransmission/RST, pool/DB load, retries và security.
- [ ] Observation window phủ **thời điểm/chu kỳ gốc** (idle, burst, cert rotation, deploy/drain), không chỉ một GET ngay sau sửa.
- [ ] Có change owner/approval, rollback threshold và kiểm lại runtime state sau rollback.
- [ ] Báo cáo viết rõ **bằng chứng, kết luận có giới hạn, dữ liệu chưa có, hành động tiếp theo và điều kiện đóng incident**.

### 46.2. Bảng ghi nhớ một trang

| Bạn thấy | Chưa đủ để kết luận | Bằng chứng tiếp theo |
|---|---|---|
| HTTP 502 | Backend tự trả 502 | Định danh responder, upstream status/error reason |
| HTTP 504 sau 30s | Firewall drop hoặc NGINX read timeout | Effective timer từng hop, upstream header/response timeline |
| Proxy TCP/443 healthy | Backend reachable | Proxy→backend SYN/TLS/HTTP/correct target |
| Backend logs 200 | Client nhận 200 | Proxy deadline, send/receive timestamps, client status |
| NGINX status=502, upstream_status=502 | Target app là nguồn 502 | Upstream protocol/capture và inner proxy logs |
| NGINX connect 2ms, header absent | TCP failed | Backend arrival, DB/queue, response header wait |
| Envoy UF | Host chết | Transport failure reason, target IP, listener/route/TLS |
| Client timeout không HTTP response | Gateway tạo 504 | Client/proxy logs, cancellation, response committed? |
| Default HTTPS 200 | IPv4 và IPv6 đều tốt | Force family, actual IP, no fallback masking |
| Retry thành công | First attempt healthy | Attempt-level metrics/connection ID, business outcome |
| Mở firewall rộng trả 200 | Remediation đạt | Negative controls và least-privilege policy review |

### 46.3. Kết luận

**502 và 504 là kết quả của một chuỗi tương tác, không phải vị trí lỗi.** `502` thường buộc ta kiểm **upstream connection, TLS, protocol/framing, reset/EOF và responder thực**; `504` thường buộc ta kiểm **đồng hồ đã hết ở chặng nào, request đã tới backend chưa và backend đang làm gì**. Nhưng không có ánh xạ cứng giữa status với nguyên nhân: một edge có thể forward 504 của ingress, một ingress có thể forward 502 của gateway bên trong, và một backend có thể hoàn tất công việc **sau khi client đã nhận lỗi**.

Quy trình đáng tin là **chốt một request ID và source/time window → xác định proxy phát/forward status → phân lớp DNS, IP/routing, TCP, TLS, HTTP → đối chiếu frontend và upstream connections → ghép NGINX/Envoy/LB logs, packet captures và backend/DB traces → tính timeout/retry budget và business outcome → chỉ sửa thành phần có bằng chứng → xác minh latency, status, dữ liệu và an ninh trong đủ thời gian**. Không tăng timeout, mở firewall hoặc bật retry chỉ vì thấy mã 502/504.

