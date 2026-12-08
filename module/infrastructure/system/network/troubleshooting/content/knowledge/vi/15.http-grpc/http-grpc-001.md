# Tách thời gian DNS, TCP, TLS, chờ byte đầu và tải nội dung

## 1. HTTP chậm 2 giây: có thực sự do mạng?

Người dùng báo một yêu cầu đến `https://api.example.test/orders` mất gần 2 giây. Một kỹ thuật viên chạy `ping` thấy RTT chỉ 12 ms rồi kết luận “backend chậm”. Người khác thấy DNS trả lời 200 ms nên kết luận “DNS là nguyên nhân”. Cả hai kết luận đều chưa đủ bằng chứng: **thời gian hoàn tất một yêu cầu HTTP(S) gồm nhiều giai đoạn, có thể độc lập hoặc chồng lấp**.

Trong module **NETWORK_TROUBLESHOOTING**, mục tiêu là chẩn đoán từ triệu chứng, phạm vi đến DNS, IP/routing, TCP, TLS, HTTP và gRPC, dựa trên số đo, log, packet capture thay vì sửa cấu hình theo phỏng đoán. Bài thuộc chương **HTTP và gRPC** này tập trung vào sáu câu hỏi:

1. **DNS** đã phân giải hostname thành địa chỉ trong bao lâu?
2. **TCP** thiết lập kết nối mới tới đúng endpoint mất bao lâu?
3. **TLS** hoàn tất handshake và thương lượng bảo mật mất bao lâu?
4. Client đã **sẵn sàng gửi yêu cầu** sau các bước chuẩn bị vào lúc nào?
5. Sau đó client **chờ byte phản hồi đầu tiên** bao lâu, vì mạng, proxy hay server?
6. Khi byte đầu đã đến, **phần nội dung còn lại** mất bao lâu để tải xong?

### Mục tiêu học tập

Sau bài, bạn có thể đọc các mốc `time_namelookup`, `time_connect`, `time_appconnect`, `time_pretransfer`, `time_starttransfer` và `time_total` của curl; tính thời gian theo từng khoảng; giải thích TTFB, throughput và sự khác biệt giữa HTTP/2, HTTP/3, gRPC unary/streaming; xác định phép thử phân biệt và ghi báo cáo có thể bàn giao.

> **Quy ước:** các tên `api.example.test`, `grpc.example.test` và IP trong dải `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` chỉ là minh họa. Thay bằng hệ thống có quyền kiểm thử. Chọn GET/health check không gây thay đổi dữ liệu khi phù hợp, không tạo tải thử quá mức trên production.

## 2. Timeline của một HTTPS/TCP transfer mới

Một yêu cầu HTTPS trên **TCP kết nối mới, không redirect và không proxy phức tạp** thường trải qua các bước:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant R as DNS resolver
    participant E as HTTPS endpoint
    participant B as Backend
    C->>R: DNS A/AAAA (nếu cần)
    R-->>C: Địa chỉ IP
    C->>E: TCP SYN
    E-->>C: TCP SYN-ACK
    C->>E: TCP ACK
    C->>E: TLS ClientHello
    E-->>C: TLS handshake
    C->>E: Hoàn tất TLS
    C->>E: HTTP request headers/body
    E->>B: Xử lý hoặc truy cập dependency
    B-->>E: Kết quả
    E-->>C: Byte response đầu tiên
    E-->>C: Các byte response tiếp theo
~~~

**Quan trọng:** công cụ curl cung cấp chủ yếu các **mốc thời gian tích lũy tính từ đầu transfer**, không phải sáu số đo thời gian riêng lẻ. Muốn tách thời gian, phải lấy **hiệu của hai mốc liên tiếp**.

### 2.1. Sáu mốc tích lũy và ý nghĩa

| Mốc curl | Nó đo từ đâu tới đâu? | Chú ý |
| --- | --- | --- |
| `time_namelookup` | Từ đầu cho tới khi phân giải tên hoàn tất | Có thể dùng cache, DNS/hosts, DNS riêng của thư viện |
| `time_connect` | Từ đầu tới khi kết nối thiết lập thành công ở tầng connection | Với HTTPS/TCP mới, gần mốc TCP connect; với proxy/QUIC phải đọc khác |
| `time_appconnect` | Từ đầu tới khi handshake TLS/SSL hoặc giao thức bảo mật liên quan hoàn tất | Không đồng nghĩa thời gian TLS riêng; có thể 0 khi không áp dụng/reuse |
| `time_pretransfer` | Từ đầu tới lúc client chuẩn bị sẵn sàng bắt đầu truyền | Có thể có bước chuẩn bị sau TLS; không tự là một tầng mạng |
| `time_starttransfer` | Từ đầu tới ngay trước khi nhận byte response đầu tiên | Gần với **TTFB tích lũy**, bao gồm DNS/connect/TLS |
| `time_total` | Từ đầu tới lúc transfer kết thúc theo công cụ | Bao gồm nội dung tải về và các hoạt động liên quan |

Mọi trường `time_*` có đơn vị **giây** và thường là số thập phân. `0.200` nghĩa là 200 ms. Không được cộng trực tiếp các trường này vì sẽ đếm trùng thời gian.

### 2.2. Công thức tính theo từng giai đoạn

Với **một kết nối HTTPS/TCP mới có đủ mốc hợp lệ**, ký hiệu:

- `D` = `time_namelookup`
- `C` = `time_connect`
- `S` = `time_appconnect`
- `P` = `time_pretransfer`
- `F` = `time_starttransfer`
- `T` = `time_total`

Các khoảng ước tính:

\[
\begin{aligned}
\mathrm{DNS} &= D,\\
\mathrm{TCP} &= C-D,\\
\mathrm{TLS} &= S-C,\\
\mathrm{Prep} &= P-S,\\
\mathrm{WaitFirst} &= F-P,\\
\mathrm{AfterFirst} &\approx T-F.
\end{aligned}
\]

**Prep** có thể gồm chuẩn bị giao thức/tunnel/transfer. **WaitFirst** không phải “thời gian xử lý CPU của server”: nó bao gồm thời gian upload request, truyền request, proxy queue, chờ backend và gói response quay về. **AfterFirst** không nhất thiết chỉ là download trên dây: còn server pacing, streaming, buffer, client IO hoặc flow control.

### 2.3. Ví dụ tính hoàn chỉnh

Giả sử đầu ra curl cho một GET HTTPS/TCP mới:

~~~text
time_namelookup     = 0.018 s
time_connect        = 0.063 s
time_appconnect     = 0.142 s
time_pretransfer    = 0.151 s
time_starttransfer  = 0.591 s
time_total          = 0.958 s
~~~

| Pha | Phép trừ | Kết quả |
| --- | --- | ---: |
| DNS | `0.018` | **18 ms** |
| TCP | `0.063 - 0.018` | **45 ms** |
| TLS | `0.142 - 0.063` | **79 ms** |
| Prep | `0.151 - 0.142` | **9 ms** |
| Chờ byte đầu sau khi sẵn sàng | `0.591 - 0.151` | **440 ms** |
| Sau byte đầu đến cuối | `0.958 - 0.591` | **367 ms** |
| **Tổng** | `18 + 45 + 79 + 9 + 440 + 367` | **958 ms** |

~~~mermaid
flowchart LR
    A["Bắt đầu: 0 ms"] --> B["DNS: 18"]
    B --> C["TCP: 63"]
    C --> D["TLS: 142"]
    D --> E["Ready: 151"]
    E --> F["Byte đầu: 591"]
    F --> G["Hoàn tất: 958"]
~~~

Chiều dài mũi tên không theo tỷ lệ. Số liệu cho thấy **chờ byte đầu 440 ms** và **phần sau byte đầu 367 ms** chiếm phần lớn; điều tra DNS 18 ms trước sẽ kém hiệu quả nếu không có triệu chứng khác.

## 3. Dùng curl lấy đúng bộ số đo

### 3.1. Linux/macOS: một GET, không đi theo redirect

~~~bash
curl --noproxy '*' --connect-timeout 5 --max-time 20 \
  -sS -o /dev/null \
  -w 'remote=%{remote_ip} status=%{response_code} http=%{http_version}\nDNS=%{time_namelookup}s TCP_end=%{time_connect}s TLS_end=%{time_appconnect}s Ready=%{time_pretransfer}s First=%{time_starttransfer}s Total=%{time_total}s\nbytes=%{size_download} speed=%{speed_download}B/s redirects=%{num_redirects}\n' \
  https://api.example.test/health
~~~

Giải thích:

- `-sS` ẩn progress nhưng còn lỗi; `-o /dev/null` bỏ **hiển thị** response body, nhưng **vẫn tải** body qua mạng.
- `-w` in thống kê sau transfer. Ghi thêm exit code/stderr khi request không thành công, vì status `000` có thể do nhiều lỗi.
- `--connect-timeout 5` giới hạn giai đoạn kết nối theo ngữ nghĩa curl, **không phải chỉ riêng SYN timeout**.
- `--max-time 20` giới hạn toàn bộ phép thử; nếu hit timeout, các mốc về sau có thể **chưa xảy ra**.
- `--noproxy '*'` **cố ý bỏ HTTP proxy**. Khi trải nghiệm thực dùng proxy, phải đo thêm đường proxy; không được coi phép thử bypass là đại diện người dùng.
- Không thêm `-L` trong phép thử cơ bản: giữ một exchange để không trộn các redirect.

Có thể dùng `http_code` thay `response_code` trên những bản curl khác nhau; kiểm tra `curl --version` nếu công cụ không nhận field. Không mặc định endpoint `/health` kiểm tra đủ mọi chức năng ứng dụng.

### 3.2. Windows: gọi curl.exe, không nhầm cmdlet

Có thể chạy trên PowerShell bằng **một dòng**, không cần ký tự nối dòng:

~~~powershell
curl.exe --noproxy "*" --connect-timeout 5 --max-time 20 -sS -o NUL -w "remote=%{remote_ip} status=%{response_code} http=%{http_version} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ready=%{time_pretransfer}s first=%{time_starttransfer}s total=%{time_total}s" https://api.example.test/health
~~~

`NUL` thay `/dev/null`. Trên Windows PowerShell cũ, `curl` có thể là alias cho cmdlet khác; `curl.exe` gọi đúng executable. Chú ý cú pháp phần trăm `%{...}` và dấu nháy; trong một số shell hoặc file batch, cần quy tắc escape khác.

### 3.3. Ghi trace để thấy connect/TLS/status thực sự

~~~bash
curl --noproxy '*' --trace-time -v \
  --connect-timeout 5 --max-time 20 \
  -o /dev/null https://api.example.test/health
~~~

Đầu ra verbose có thể cho biết IP được chọn, kết nối TCP, TLS, ALPN, status, redirect và headers. **Không đẩy log đầy đủ có cookie, Authorization hoặc token vào báo cáo không được kiểm soát**; che dữ liệu nhạy cảm trước khi lưu.

### 3.4. Khi kết nối lỗi, cần xem exit status

| Hiện tượng | Điều cần kiểm tra | Kết luận chưa được phép |
| --- | --- | --- |
| Could not resolve host | DNS client/resolver/hosts/cache/proxy | Không mặc định DNS server authoritative hỏng |
| Connection refused | Không có listener phù hợp hoặc mạng/firewall chủ động reject | Chưa chắc sai DNS |
| Connection timed out | SYN/reply không hoàn tất, ACL/route/NAT/drop | Chưa tự biết hop nào gây lỗi |
| TLS certificate/handshake error | SNI, trust, mTLS, TLS policy, mạng handshake | Không gọi đây là lỗi HTTP backend |
| HTTP 503 | Đã có thành phần trả HTTP, xem proxy/backend | Không nói TCP chưa kết nối |
| `--max-time` hết hạn | Một số mốc phía sau không tồn tại hoặc incomplete | Không gán thời gian giai đoạn chưa xảy ra bằng 0 |

Đối với kết quả `response_code=000`, phải giữ nguyên **exit code, stderr và mốc thời gian**. Không trộn các request lỗi với request thành công trong một giá trị latency trung bình mà không nêu rõ cách tính.

## 4. DNS: khi giai đoạn đầu tiên chiếm nhiều thời gian

### 4.1. time_namelookup không đồng nhất với dig query time

`time_namelookup` đo thời gian để curl có địa chỉ dùng cho transfer. Nó chịu ảnh hưởng resolver/hosts/cache và lựa chọn A/AAAA theo build và hệ điều hành. `dig @server` đo **một câu hỏi DNS cụ thể** từ chính công cụ dig, có thể không đi cùng đường như curl.

Ví dụ kiểm tra:

~~~bash
dig @192.0.2.53 api.example.test. A
dig @192.0.2.53 api.example.test. AAAA

# Linux với glibc/NSS
getent ahosts api.example.test

# Quan sát URL thực và IP đã kết nối
curl --noproxy '*' -v -o /dev/null https://api.example.test/health
~~~

Nếu curl báo 900 ms DNS còn `dig` chỉ 8 ms, hỏi: có cùng DNS server, cùng FQDN, A/AAAA, search suffix và nguồn không? Có VPN, DNS-over-HTTPS, cache, timeout/retry hoặc IPv6 không? Không thay DNS ngay.

### 4.2. Cache và tên miền nhiều địa chỉ

Một transfer kết nối tới IP literal có thể không cần DNS lookup. Một ứng dụng có cache DNS hoặc tái sử dụng connection cũng không nhất thiết hỏi DNS mỗi lần. **DNS 0 ms không có nghĩa resolver nhanh tuyệt đối**.

DNS CDN có nhiều A/AAAA. Khi so hai phép thử, ghi `remote_ip` và `http_version`: nếu lần A đi IPv4 edge 1 còn lần B đi IPv6 edge 2, thời gian TCP/TTFB khác có thể do **khác endpoint** chứ không phải DNS đơn thuần.

### 4.3. Khi nào ưu tiên DNS?

Một kết quả kiểu:

~~~text
DNS 0.950 s
TCP riêng 0.045 s
TLS riêng 0.055 s
WaitFirst 0.070 s
AfterFirst 0.015 s
~~~

cho thấy DNS chiếm đa số. Ưu tiên điều tra resolver thực, cache miss/timeout, split VPN và A/AAAA. Không bắt đầu bằng tăng thời gian chờ HTTP handler.

## 5. TCP connect: tách handshake khỏi các giai đoạn sau

Với HTTPS trên TCP mới, `time_connect - time_namelookup` ước tính khoảng thiết lập kết nối sau phân giải. Một TCP handshake thông thường:

~~~mermaid
sequenceDiagram
    participant C as TCP client
    participant S as TCP endpoint
    C->>S: SYN
    S-->>C: SYN,ACK
    C->>S: ACK
    Note over C,S: TCP connection established
~~~

Nếu khoảng TCP tăng mạnh, kiểm tra:

1. Đích thực: IP/họ IPv4 hoặc IPv6, cổng và source interface.
2. SYN có rời client không? Server/LB nhận chưa? SYN-ACK có quay lại không?
3. Firewall, NAT, VPN/route, port ACL, TCP listener/backlog và ECMP.
4. TCP retransmission, packet loss và state ở hai đầu.

`ping` thành công không chứng minh TCP/443 tốt vì ICMP và TCP có thể chịu policy, đường hoặc endpoint khác nhau.

### 5.1. Ví dụ TCP chiếm nhiều thời gian

~~~text
time_namelookup: 0.015 s
time_connect:    1.115 s
time_appconnect: 1.190 s
time_starttransfer: 1.250 s
~~~

TCP riêng **1.100 s**, TLS riêng **75 ms**. Việc gọi toàn bộ 1.190 s là “TLS chậm” là sai vì TLS time tích lũy gồm cả thời gian TCP. Capture SYN/retry và firewall logs có giá trị hơn việc tăng tài nguyên backend ở bước này.

### 5.2. TCP endpoint có thể là proxy

Qua HTTP proxy hoặc load balancer, client có thể tạo TCP connection tới **proxy/edge**, không tới origin. Với CONNECT tunnel có thêm bước thiết lập tunnel. Khi phân tích `time_connect` hãy xác định TCP peer thực tế qua verbose trace, `remote_ip` và kiến trúc termination. Không diễn giải “TCP tới backend 50 ms” khi chỉ mới đo client → proxy.

## 6. TLS: phân biệt handshake, xác thực và phiên tái sử dụng

Với HTTPS/TCP **mới**, `time_appconnect - time_connect` xấp xỉ phần bắt tay TLS. Chi phí phụ thuộc số round trips, TLS version, session resumption, client/server crypto, xác thực certificate, mTLS và điều kiện mất gói.

| Dấu hiệu | Hướng kiểm tra có căn cứ |
| --- | --- |
| TCP nhanh, TLS bắt tay chậm | TLS endpoint, RTT, handshake packet loss, mTLS/chain verification |
| TCP kết nối được nhưng TLS fail | SNI, hostname/certificate, trust store, ALPN, TLS policy |
| TLS lần thứ hai nhanh hơn | Có thể session resumption hoặc đường/edge khác |
| `time_appconnect=0` | Có thể handshake không áp dụng, không thực hiện, kết nối reuse hoặc phép thử lỗi; phải xem trace |

**SNI** là tên server trong cơ chế TLS, **ALPN** hỗ trợ thương lượng h2/http1.1 khi áp dụng. Dùng IP literal thay hostname để đo có thể đổi SNI, certificate và virtual host; do đó so TLS phải giữ hostname và endpoint.

### 6.1. Không coi TLS 300 ms là 300 ms CPU server

TLS time quan sát từ client gồm thời gian gói đi/về, scheduling và khả năng trung gian inspection. Để phân biệt server load với mất gói/RTT, dùng trace TLS terminator, capture TLS handshake, backend metrics và đối chứng từ một mạng nguồn khác trong cùng cửa sổ.

### 6.2. TLS resumption và 0-RTT

Một số kết nối TLS 1.3 có thể resume session; điều kiện early data (0-RTT) có thể tồn tại với một số ứng dụng. Hai lần kết nối không nhất thiết có cùng handshake. Khi đo “full TLS” với “warm TLS”, ghi session state và bảo mật; không vô hiệu TLS resumption ở production chỉ để làm phép đo.

## 7. Chờ byte đầu: TTFB không phải thời gian xử lý server

`time_starttransfer` là mốc gần **TTFB từ lúc bắt đầu curl transfer**, gồm DNS, TCP, TLS và các hoạt động trước phản hồi. Một đại lượng phù hợp hơn để xem độ trễ **sau khi client sẵn sàng gửi request** là:

\[
T_{\mathrm{wait\ first}} =
\text{time_starttransfer} - \text{time_pretransfer}
\]

Giá trị này **vẫn không bằng thời gian CPU server**. Nó có thể chứa request upload, truyền qua mạng chiều đi, chờ proxy queue, backend xử lý, DB, caching, buffering và mạng chiều về.

~~~mermaid
flowchart LR
    C["Client gửi request"] --> U["Upload request / chiều đi"]
    U --> P["Proxy / LB / cache / queue"]
    P --> A["Backend handler"]
    A --> D["Database / service"]
    D --> R["Response headers / byte đầu"]
    R --> C2["Client nhận byte đầu"]
~~~

### 7.1. So client timing với proxy và backend logs

Giả sử:

~~~text
Client:
  ready=0.140 s
  first=1.340 s
  wait-first=1.200 s

Proxy, cùng request ID:
  upstream_header_time≈1.120 s

Backend trace, cùng request ID:
  db_wait≈0.900 s
~~~

Các bằng chứng này làm **chờ upstream/backend/DB** trở thành giả thuyết mạnh. Cần xác minh định nghĩa field proxy và trace: `upstream_header_time` có thể tính cả queue/network khác nhau theo nền tảng. Không cộng những span chồng lấp.

### 7.2. Header Server-Timing và giới hạn

Một HTTP response có thể mang:

~~~http
HTTP/2 200
server-timing: app;dur=180, db;dur=75, cache;desc="MISS"
content-type: application/json
~~~

Những số `dur` là do thành phần phát header công bố, không tự được trình duyệt chứng nhận. Hãy hỏi span bắt đầu/kết thúc ở đâu, `app` có bao gồm `db` không, header do edge hay backend viết, và có gắn đúng request không.

### 7.3. HTTP 503 có thể trả cực nhanh

Nếu edge trả 503 sau 20 ms, TTFB ngắn **không có nghĩa ứng dụng khỏe**. Nếu HTTP 200 nhưng body sai hoặc thiếu, tổng timing tốt cũng không chứng minh nghiệp vụ đúng. Mỗi phép đo phải đi cùng **response_code, request ID, endpoint, payload expectation**.

## 8. Tải nội dung: sau byte đầu đến hết transfer

Với response hữu hạn, lấy:

\[
T_{\mathrm{after\ first}} \approx
\text{time_total} - \text{time_starttransfer}
\]

Khoảng này có thể bao gồm dữ liệu được server phát ra theo nhiều chunk, truyền qua mạng, TCP retransmission, flow control, client xử lý/ghi dữ liệu và một số overhead transfer. **Không có phép trừ nào tự chứng minh “download chậm do mạng”.**

### 8.1. Đo kích thước và tốc độ

~~~bash
curl --noproxy '*' --max-time 30 -sS -o /dev/null \
  -w 'status=%{response_code} ip=%{remote_ip} bytes=%{size_download} speed=%{speed_download}B/s first=%{time_starttransfer}s total=%{time_total}s\n' \
  https://api.example.test/download-test
~~~

`size_download` và `speed_download` là thống kê theo libcurl, **không nhất thiết là số byte thực trên Ethernet/TLS wire**. Compression, HTTP/2 framing, headers, cache, chunking và nội dung được giải mã có thể làm khác cách đo. Khi cần phân tích chính xác băng thông, thu thêm pcap/interface counters theo quyền.

### 8.2. Cùng total cao nhưng ý nghĩa khác nhau

| Mẫu | Byte body | First | Total | Sau byte đầu |
| --- | ---: | ---: | ---: | ---: |
| A | 1 KiB | 1.200 s | 1.220 s | **20 ms** |
| B | 80 MiB | 0.150 s | 5.650 s | **5.500 s** |
| C | 1 KiB | 0.080 s | 2.400 s | **2.320 s** |
| D | HTTP 304, 0 byte | 0.040 s | 0.040 s | gần 0 |

- **A:** trước byte đầu chậm; ưu tiên queue/proxy/backend.
- **B:** body lớn, cần so throughput/kích thước, không thể kết luận network lỗi chỉ từ 5.5 s.
- **C:** body rất nhỏ nhưng transfer kéo dài sau byte đầu; kiểm tra server streaming/pacing, buffering, flow control, client và mạng.
- **D:** response không có body, không so như download file đầy đủ.

### 8.3. Cơ chế làm phần sau byte đầu kéo dài

- Tốc độ server tạo dữ liệu; database cursor, object storage, stream producer;
- Link bandwidth, shaping, queue congestion, packet loss/TCP retransmission;
- Receive window, HTTP/2 flow control, nhiều stream dùng chung connection;
- Proxy/CDN buffering và cache behavior;
- Client đọc dữ liệu quá chậm, giải nén, ghi đĩa hoặc callback bị chặn.

Để tách “server gửi chậm” khỏi “mạng vận chuyển chậm”, so **bytes theo thời điểm** từ server/edge/client và TCP metrics, không chỉ lấy `time_total`.

### 8.4. Streaming không có total cố định

SSE, HTTP streaming và gRPC server-streaming có thể giữ connection lâu. `time_total` chỉ kết thúc khi stream hoàn tất hoặc client dừng; một stream mở 30 phút không tự là “30 phút latency”. Các chỉ số có ích là **time-to-headers, time-to-first-message, inter-message gap, time-to-completion nếu được định nghĩa, messages/sec và stalling**.

## 9. Khi nào không được áp mô hình sáu pha một cách máy móc?

### 9.1. TCP/TLS connection reuse

Kết nối HTTP persistent có thể phục vụ nhiều request. Các request sau không cần DNS/TCP/TLS handshake mới. Curl trong một ứng dụng giữ connection pool có thể báo các mốc connect/TLS bằng 0 hoặc không tương đương phép thử cold.

**Không suy “TCP RTT bằng 0” từ `time_connect=0` trên reused connection.** Hãy ghi connection ID, warm/cold, `num_connects` khi công cụ hỗ trợ, logs của pool và thực hiện đối chứng có kiểm soát.

### 9.2. HTTP/2 multiplexing

Nhiều request stream cùng chia sẻ một TCP/TLS connection. Một request có thể không có DNS/TCP/TLS mới nhưng vẫn chờ **stream limit, queue, HTTP/2 flow control hoặc server scheduling**. Một lần chạy curl riêng không mô phỏng toàn bộ browser tải 40 resources đồng thời.

### 9.3. Redirects

Nếu dùng `-L`, curl có thể follow nhiều redirect qua hostname khác. `time_total` phản ánh hành trình transfer và có thể gồm nhiều lần DNS/TCP/TLS. Không coi toàn chuỗi redirect là một request đơn giản.

~~~bash
curl --noproxy '*' -L --max-redirs 5 -sS -o /dev/null \
  -w 'redirects=%{num_redirects} redirect_time=%{time_redirect}s final=%{url_effective} first=%{time_starttransfer}s total=%{time_total}s\n' \
  https://api.example.test/legacy
~~~

`time_redirect` là thời gian dành cho các bước redirect trước transaction cuối theo ngữ nghĩa curl. Hãy đo **từng hop/Location** khi cần tìm redirect chậm, không chỉ trừ các mốc tổng.

### 9.4. Proxy/CDN/load balancer

Đường đi có thể là:

~~~text
Client -> Corporate proxy -> CDN edge -> Ingress -> Backend -> Database
~~~

DNS/connect/TLS mà curl thấy có thể dừng ở **proxy hoặc edge**, không phải backend. Response đầu có thể được CDN trả từ cache; một mã 502 có thể do gateway tự tạo. Muốn so direct với proxy, đo cả hai có ghi **source, destination, VIP, termination, remote_ip và request ID**.

### 9.5. HTTP/3/QUIC không có TCP handshake

HTTP/3 dùng QUIC trên UDP; **không có TCP SYN/SYN-ACK/ACK**. Mốc `time_connect`/`time_appconnect` của curl với h3 tùy libcurl/QUIC backend và không thể gọi `time_connect - time_namelookup` là “TCP connect”.

~~~bash
# Chỉ khả dụng nếu bản curl được build có HTTP/3
curl --version
curl --http3-only --noproxy '*' --max-time 20 -sS -o /dev/null \
  -w 'proto=%{http_version} ip=%{remote_ip} ready=%{time_pretransfer}s first=%{time_starttransfer}s total=%{time_total}s\n' \
  https://api.example.test/health
~~~

Nếu công cụ không có HTTP/3, đó là **giới hạn công cụ**, không phải bằng chứng UDP bị chặn. Khi so h3 với HTTP/2, ghi IP/họ địa chỉ, edge, cache, backend và protocol thực được thương lượng; dùng log QUIC handshake/transport nếu muốn tách phần tương đương TLS/connection.

### 9.6. Caching, HTTP compression, request body và timeout

- Cache hit/304 thường tải ít dữ liệu và có timing khác cache miss.
- Response bị nén có kích thước wire khác kích thước tài liệu đã giải nén.
- POST/upload lớn có thể kéo dài **trước byte đầu**; `WaitFirst` không tự là backend time.
- `--max-time` hoặc deadline ngắt giữa stream khiến `time_total` là thời gian tới lúc lỗi, không phải thời gian hoàn tất thành công.
- Retry và backoff của ứng dụng có thể nằm **ngoài một transfer curl** hoặc bên trong logic ứng dụng; cần đo attempt riêng và tổng user-visible latency.

## 10. gRPC: đừng nhầm HTTP/2 status với kết quả RPC

gRPC thường dùng HTTP/2, có thể đặt trên TLS/TCP. Nhưng request gRPC còn gồm **channel resolution, LB/subchannel, HTTP/2 stream, metadata, serialized messages, application handler, trailers và deadline**. Một gRPC client không nhất thiết trả lại chi phí TCP/TLS cho mỗi RPC khi channel đã warm.

### 10.1. Unary RPC và grpc-status

Một unary RPC gửi một request message và thường nhận một response message khi thành công. gRPC lỗi có thể xuất hiện trong trailers, ví dụ:

~~~text
HTTP/2 :status = 200
content-type = application/grpc
grpc-status = 14
grpc-message = upstream unavailable
~~~

Trong ví dụ, `:status=200` **không có nghĩa RPC thành công**; `grpc-status=14` là trạng thái gRPC `UNAVAILABLE`. Cần log cả HTTP/2 status, grpc-status, deadline và request/trace ID. Một số lỗi bị hạ tầng chặn trước gRPC framing có thể trả HTTP status khác; diễn giải theo client library.

### 10.2. Timeline một RPC unary

~~~mermaid
sequenceDiagram
    participant C as gRPC client
    participant P as L7 proxy
    participant S as gRPC service
    participant D as DB
    Note over C,S: Channel có thể đã có TCP/TLS connection
    C->>P: Headers + request message
    P->>S: Forward
    S->>D: Query
    D-->>S: Data
    S-->>P: Headers + response message
    P-->>C: First metadata/message
    S-->>P: Trailers grpc-status
    P-->>C: Trailers, RPC hoàn thành
~~~

Tách các pha theo nguồn bằng chứng:

| Pha gRPC | Cách quan sát phù hợp |
| --- | --- |
| Resolver, chọn endpoint | Client resolver/channel/LB logs |
| TCP/TLS mới | Transport logs, pcap, span connect |
| Client queue/chờ channel READY | Client instrumentation/interceptor |
| Request message upload | Message size, send timestamp, stream flow control |
| Server handler/dependency | Server interceptor, distributed tracing |
| Initial metadata và first message | Timestamp từ client observer |
| Trailers/completion/deadline | `grpc-status`, completion callback, cancellation logs |

### 10.3. gRPC streaming phải đo message đầu và khoảng giữa message

Với server-streaming/bidirectional streaming:

- **Time to initial metadata/headers** chưa chắc là time-to-first-message.
- Message đầu có thể được gửi sau nhiều giây dù headers trả sớm.
- Inter-message latency, tốc độ stream và completion mới thể hiện kỳ vọng nghiệp vụ.
- Stream mở lâu có thể **đúng thiết kế**, không phải “download timeout”.

Một số server đợi có dữ liệu mới phát headers; số đo TTFB cần được hiểu theo implementation. Với gRPC, ưu tiên metrics client/server có gắn request/stream ID thay vì dùng một lệnh HTTP curl để suy first protobuf message.

### 10.4. Deadline, retry và queue

`DEADLINE_EXCEEDED` có thể xuất hiện dù TCP/TLS ổn. Request mất thời gian chờ channel, retry/backoff, server queue hoặc dependency. Ghi deadline được tính từ đâu, số attempt, thời gian chờ và tác động của cancellation. Không tự tăng deadline lên vài phút để che một lỗi 1 giây chưa giải thích được.

### 10.5. Dùng grpcurl đúng phạm vi

Nếu hệ thống **cho phép server reflection** và triển khai chuẩn gRPC Health Checking Protocol:

~~~bash
grpcurl -vv -d '{"service": ""}' grpc.example.test:443 \
  grpc.health.v1.Health/Check
~~~

Nếu không bật reflection, cần đúng proto/protoset, chứng thực và công cụ được phép. `-vv` hữu ích để xem dữ liệu RPC/metadata, nhưng **không tự cung cấp timeline DNS/TCP/TLS/first-message đầy đủ**; cần interceptor/traces khi muốn tách sâu. Không dùng `-plaintext` để thử một server thiết kế bắt buộc TLS.

## 11. Quy trình khoanh vùng theo giai đoạn

~~~mermaid
flowchart TD
    A["Ghi URL/RPC, nguồn, đích, thời điểm, kết quả người dùng"] --> B["Chuẩn hóa IP, VPN/proxy, protocol, cache và connection state"]
    B --> C["Đo DNS/connect/TLS/pretransfer/first/total và status/size"]
    C --> D{"HTTPS/TCP mới, một transfer, mốc đủ hợp lệ?"}
    D -->|Có| E["Lấy hiệu các mốc liên tiếp"]
    D -->|Không| F["Điều chỉnh cho reuse, redirect, proxy, h2/h3 và gRPC"]
    E --> G{"Khoảng bất thường?"}
    F --> G
    G -->|DNS| H["Resolver/cache/A/AAAA/VPN"]
    G -->|TCP/TLS| I["Handshake, route/ACL, TLS log, packet capture"]
    G -->|Chờ byte đầu| J["Proxy queue, backend/dependency trace, upload"]
    G -->|Body/stream| K["Bytes, throughput, flow control, server pacing"]
    H --> L["Đối chứng cùng điều kiện, cùng thời gian"]
    I --> L
    J --> L
    K --> L
    L --> M["Xác minh nguyên nhân, đo lại sau thay đổi được phép"]
~~~

### Bước 1 — Phân nhóm triệu chứng

Ghi: nguồn/VPN, URL/method/path, status, timestamp có múi giờ, response size, HTTP version, proxy, CDN/edge, authentication, connection reuse/cold. Với gRPC thêm service/method, unary/streaming, grpc-status, deadline và số attempt.

### Bước 2 — Đo một endpoint đúng nghiệp vụ

`/health` tốt chỉ chứng minh endpoint đó. Nếu người dùng lỗi `/orders`, hãy thử **GET hoặc thao tác không gây side effect đã được cho phép** tương đương, có quyền truy cập và giữ cùng cache/auth khi có thể. Ghi IP remote thực và exit status.

### Bước 3 — Tách hai giai đoạn lớn trước

Nếu **DNS/TCP/TLS** chiếm đa số, ưu tiên hướng network/handshake. Nếu **WaitFirst** cao, ưu tiên proxy/backend/queue/dependency và request upload. Nếu **AfterFirst** cao, kiểm tra kích thước, producer throughput, flow control, loss/congestion. Không áp bảng này máy móc khi đã reuse, streaming hoặc proxy nhiều lớp.

### Bước 4 — Kiểm tra bằng ít nhất một nguồn độc lập

- Client curl + proxy ingress log cùng request ID;
- Client TCP capture + firewall flow + server accept log;
- Client first-byte + backend tracing/span;
- Download bytes timeline + server send counters và TCP retransmission;
- gRPC client completion + server interceptor/trailers.

Nếu không có log ở một phía, ghi rõ **chưa quan sát được** chứ không suy luận từ im lặng.

### Bước 5 — Lấy số mẫu có kiểm soát

Một phép thử đơn không tạo percentile tin cậy. Có thể thu vài mẫu nhẹ, tránh tăng tải:

~~~bash
# Mỗi lần là process curl riêng: KHÔNG mô phỏng connection reuse trong app pool
for i in 1 2 3 4 5; do
  curl --noproxy '*' --max-time 20 -sS -o /dev/null \
    -w 'status=%{response_code} ip=%{remote_ip} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first=%{time_starttransfer} total=%{time_total}\n' \
    https://api.example.test/health
  sleep 1
done
~~~

Ghi bao nhiêu lần **thành công/lỗi**, không bỏ các mẫu timeout khi báo cáo tỷ lệ lỗi; ghi method, body size và cùng cửa sổ. Nếu làm trên sản xuất, chỉ chạy thử trong ngưỡng được phép.

## 12. Sáu tình huống chẩn đoán thực tế

### Tình huống A — DNS chậm chỉ qua VPN

**Triệu chứng:** máy qua VPN mở ứng dụng chậm khoảng 1.5 s, máy LAN bình thường.

**Đo giả định:** client VPN có DNS 1.100 s; các pha TCP 45 ms, TLS 70 ms, WaitFirst 180 ms, AfterFirst 20 ms. Resolver VPN có timeout/retry không đều; LAN DNS 20 ms.

**Suy luận:** DNS/VPN là miền điều tra mạnh. Kiểm tra resolver theo policy, A/AAAA, cache, gói hỏi/đáp và DNS server thực. Không tăng tài nguyên backend chỉ vì user thấy web chậm.

### Tình huống B — TCP SYN retry trước khi request tới server

**Đo:** DNS 10 ms, TCP riêng 1.050 s, TLS 70 ms, WaitFirst 60 ms. Capture client thấy SYN đầu không được trả lời, retransmission mới nhận SYN-ACK; firewall counter có drop trùng thời điểm.

**Suy luận:** vấn đề ở **TCP connect / đường đi**, không phải “backend xử lý 1.19 s”. So capture hai đầu, NAT, route, firewall và đường về để tìm ranh giới.

### Tình huống C — TLS/mTLS là phần lớn thời gian

**Đo:** TCP riêng 45 ms, TLS riêng 450 ms, WaitFirst 40 ms. Log TLS terminator cho thấy xác minh chứng chỉ client và handshake full chiếm phần lớn; resumed session nhanh hơn.

**Suy luận:** điều tra TLS/mTLS, trust, RTT, cipher, xác minh client certificate và endpoint load. Không từ một con số kết luận CPU server là nguyên nhân nếu chưa so pcap/log.

### Tình huống D — TTFB cao do DB wait

**Đo:** DNS 15 ms, TCP 45 ms, TLS 65 ms, wait-first 1.250 s, after-first 12 ms. Proxy log cùng request ID thấy upstream header 1.210 s; backend trace 1.050 s DB wait.

**Suy luận:** ưu tiên backend DB/queue. TCP/TLS đã hoàn tất nhanh; không có bằng chứng cần sửa DNS hay route.

### Tình huống E — Body lớn, download lâu

**Đo:** first 150 ms, total 9.150 s, response 120 MiB. Packet capture có TCP retransmission khi tải lớn; server phát dữ liệu liên tục.

**Suy luận:** tìm throughput, congestion, receiver window, packet loss và giới hạn server/client. 9 giây với 120 MiB phải so với băng thông kỳ vọng; không đủ dữ liệu để gọi đường mạng hỏng.

### Tình huống F — gRPC HTTP/2 200 nhưng RPC deadline exceeded

**Triệu chứng:** dashboard log HTTP 200 và “connection reused” nên báo xanh, nhưng client bị `DEADLINE_EXCEEDED`.

**Đo:** initial metadata nhận nhanh, không nhận response message trước deadline 2 s; `grpc-status=4`; trace backend cho thấy chờ dependency. Channel đã warm và không phát sinh DNS/TCP/TLS mới cho RPC.

**Suy luận:** cần đo **message/completion và gRPC status**, không chỉ HTTP code/TTFB. Kiểm tra deadline, trace, queue và dependency, không tăng TCP timeout trước.

## 13. Những nhầm lẫn cần tránh

| Kết luận vội | Vì sao không đúng | Kiểm chứng |
| --- | --- | --- |
| Cộng mọi `time_*` thành total | Các trường là mốc tích lũy | Lấy hiệu mốc liên tiếp |
| `time_starttransfer` = CPU server | Gồm DNS/TCP/TLS/queue/mạng | Trừ pretransfer, so trace |
| `time_total - first` chỉ là băng thông mạng | Có producer/chunking/client IO | So size, bytes theo thời gian, server send |
| DNS 0 ms nghĩa DNS rất tốt | Cache/reuse/IP literal có thể không hỏi DNS | Ghi resolver/connection state |
| TCP connect 0 ms nghĩa RTT 0 | Connection có thể reuse | Phân biệt cold/warm |
| TLS 0 ms nghĩa TLS miễn phí | Không có handshake mới hoặc metric không áp dụng | Xem socket/trace |
| `--http2` đảm bảo server dùng h2 | Có thể fallback h1 | Đọc `http_version` và ALPN |
| HTTP/3 có TCP handshake | HTTP/3 chạy QUIC/UDP | Dùng QUIC metrics |
| HTTP 200 nghĩa gRPC OK | `grpc-status` có thể nonzero | Đọc trailers/RPC completion |
| gRPC headers nhanh = message đầu nhanh | Headers và first message khác | Timestamp ở client interceptor |
| `-L` vẫn là một exchange | Nhiều redirects/hosts | Ghi chain và đo từng hop |
| Một GET đủ để suy p95/p99 | Số mẫu quá ít | Đo nhiều mẫu, nêu thống kê |
| Proxy không quan trọng nếu cùng URL | Endpoint TLS/DNS có thể đổi | Vẽ từng điểm termination |
| Timeout dài hơn là sửa lỗi | Che triệu chứng, tăng tail latency | Tìm pha chậm và root cause |

## 14. Bài tập có đáp án định hướng

### Bài tập 1 — Tính đủ sáu khoảng

Cho một HTTPS/TCP connection mới:

~~~text
time_namelookup      0.030 s
time_connect         0.090 s
time_appconnect      0.230 s
time_pretransfer     0.250 s
time_starttransfer   1.050 s
time_total           1.450 s
HTTP 200, response hữu hạn
~~~

**Đáp án:** DNS 30 ms; TCP 60 ms; TLS 140 ms; Prep 20 ms; WaitFirst 800 ms; AfterFirst 400 ms. Tổng 1.450 ms. Pha chờ đầu lớn nhất, nhưng chưa thể quy 800 ms toàn bộ cho backend.

### Bài tập 2 — TCP hay TLS?

Hai mẫu tới cùng IP:

~~~text
A: DNS 0.015, connect 1.015, TLS mốc 1.090, first 1.160
B: DNS 0.012, connect 0.052, TLS mốc 0.520, first 0.580
~~~

**Đáp án định hướng:** A có TCP riêng 1.000 s, xem SYN/retransmission/route/firewall. B có TCP riêng 40 ms và TLS riêng 468 ms, xem TLS/handshake logs. Không gọi TLS A = 1.090 s vì đây là mốc tích lũy.

### Bài tập 3 — HTTP/2 connection reuse

Một gRPC request đi trên channel đã warm: DNS/TCP/TLS metrics ở mức request là 0, RPC completion 900 ms và `grpc-status=4`.

**Hỏi:** có thể kết luận network 0 ms và RPC chậm do app không?

**Gợi ý:** không; request này không phát sinh kết nối mới, song mạng vẫn truyền frames. Cần client/server spans, queue, first message, deadline, flow control và dependency; code 4 là deadline exceeded.

### Bài tập 4 — TTFB hay download?

| Endpoint | First | Total | Body |
| --- | ---: | ---: | ---: |
| `/small` | 1.200 s | 1.220 s | 1 KiB |
| `/export` | 0.150 s | 5.650 s | 80 MiB |

**Gợi ý:** `/small` phần chờ đầu chiếm ưu thế; `/export` phần sau byte đầu 5.5 s nhưng body lớn, cần đo throughput và cách server tạo data. Không đủ dữ liệu để tuyên bố một cái “CPU chậm”, cái kia “mạng chậm”.

### Bài tập 5 — Redirect

`curl -L` tổng 1.8 s, `time_redirect` 1.2 s, URL cuối nhanh. Có nên tăng CPU ở backend URL cuối?

**Gợi ý:** chưa. Cần xem redirect chain, Location, host/IP và thời gian từng hop. Không áp công thức một request lên một chuỗi request.

### Bài tập 6 — gRPC streaming

Client nhận initial metadata sau 80 ms, message đầu sau 2.4 s, message cuối sau 8 s, `grpc-status=0`.

**Gợi ý:** headers sớm không chứng minh message đầu nhanh. Stream có thể đúng thiết kế hoặc server đợi data; xem producer spans, time-to-first-message, inter-message gaps và SLA. `grpc-status=0` chỉ nói RPC kết thúc thành công theo gRPC, không có nghĩa latency đạt yêu cầu.

### Bài tập 7 — So HTTP/3 với HTTP/2

`curl --http3-only` tới cùng URL thành công trong 250 ms, `curl --http2` thành công trong 180 ms; cả hai chỉ có total.

**Gợi ý:** không được nói “TCP nhanh hơn QUIC handshake 70 ms”. Đây là chênh lệch **tổng transfer**, có thể khác handshake, backend, cache, IP, congestion, state. H3 không có TCP handshake; cần QUIC/HTTP metrics và cùng đích/protocol thật.

### Bài tập 8 — Lập kế hoạch cho người dùng qua VPN

Một API chỉ chậm qua VPN; hiện chỉ có total 2.5 s.

**Hướng giải:** ghi hostname/IP/URL/method/size/source/VPN/proxy, đo sáu mốc từ VPN với exit/status, chạy phép đối chứng LAN cùng IP/họ/edge và thời điểm, chọn pha chậm để kiểm tra resolver/SYN/TLS/proxy/trace, thu log và packet evidence, nêu giả thuyết cạnh tranh. Không đổi DNS hay timeout trước khi có kết quả.

## 15. Mẫu báo cáo có thể bàn giao

~~~text
Mã sự cố, triệu chứng, tác động người dùng:
Mốc thời gian, múi giờ, số mẫu, success/failure:
Source IP, mạng/VLAN/VPN, proxy, DNS resolver:
URL, method, endpoint, payload size, cache status:
Hostname, IP remote, IPv4/IPv6, CDN/edge/backend ID:
Protocol được chọn: HTTP/1.1 / HTTP/2 / HTTP/3 / gRPC:
Connection cold/warm, TLS full/resume, redirects:
curl version/build, flags và exit code:
time_namelookup:
time_connect:
time_appconnect:
time_pretransfer:
time_starttransfer:
time_total:
Các hiệu mốc: DNS/TCP/TLS/Prep/WaitFirst/AfterFirst:
HTTP status, response bytes, download speed:
gRPC service/method, unary/streaming, grpc-status, deadline:
gRPC time to headers, first message, completion:
Request ID, trace ID, proxy upstream timing, backend spans:
Capture point: SYN/TLS, retransmission, flow/drop và thời điểm:
Đối chứng cùng nguồn/đích/method/body hoặc thay một biến:
Quan sát đã xác minh, giả thuyết và bằng chứng:
Điều chưa biết và phép thử phân biệt tiếp theo:
Thay đổi được phê duyệt, rollback, đo lại:
~~~

Nếu một trường có giá trị 0, hãy giải thích: **có bị reuse không, có phép đo mới không, công cụ có hỗ trợ không, request có fail trước pha đó không**. Không ghi “TLS 0 ms nên TLS không liên quan” từ một transfer duy nhất.

## 16. Ghi nhớ để áp dụng khi trực sự cố

- **DNS → TCP → TLS → ready → first byte → completion** là mô hình hữu ích với một HTTPS/TCP connection mới. Các `time_*` curl là **mốc tích lũy**: muốn biết thời lượng giai đoạn phải lấy hiệu liên tiếp.
- **TTFB tổng** thường gắn với `time_starttransfer`, còn khoảng chờ sau khi sẵn sàng gửi request gần với `time_starttransfer − time_pretransfer`. Cả hai **không đồng nghĩa CPU server**.
- **Download time** gần với `time_total − time_starttransfer` đối với response hữu hạn; phải xem body size, tốc độ tạo dữ liệu, throughput và flow control.
- **Reuse, HTTP/2 multiplex, redirect, proxy/CDN, TLS resumption và HTTP/3/QUIC** làm các mốc khác ý nghĩa của một kết nối TCP mới.
- **gRPC** cần đo first metadata, first message, completion, deadline và `grpc-status`. **HTTP/2 200 không chứng minh RPC thành công**.
- Lấy **log/trace/capture đúng ranh giới và cùng request ID**, giữ phép thử đối chứng cùng source/hostname/IP/endpoint và thời gian; chỉ đề xuất thay đổi khi có nguyên nhân được củng cố.

**Nguyên tắc chẩn đoán:** đừng trả lời “web chậm” bằng một con số `time_total` hoặc một phép ping. Hãy **tách thời gian, nhận diện giai đoạn thực sự chiếm ưu thế, kiểm chứng bằng số liệu độc lập và đo lại sau xử lý**.
