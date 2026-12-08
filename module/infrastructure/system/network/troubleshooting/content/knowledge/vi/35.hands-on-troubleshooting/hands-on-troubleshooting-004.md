# Phân tích TCP bắt tay thành công nhưng ứng dụng không phản hồi

Một người dùng gọi **https://api.example.test/orders/42** và chờ 30 giây rồi nhận **read timeout**. Lệnh kiểm tra TCP/443 báo mở, packet capture cho thấy **SYN → SYN/ACK → ACK** diễn ra trong 8 ms. Người vận hành kết luận “mạng bình thường, chắc chắn ứng dụng hỏng”. Một người khác nhìn thấy một vài TCP retransmission rồi kết luận “đường truyền làm mất gói”. Cả hai kết luận đều thiếu bằng chứng: có thể **TLS handshake không hoàn tất**, **HTTP request chưa được client gửi**, **proxy chưa có upstream connection**, **server chưa accept/read socket**, **backend đang chờ database**, hoặc **response đã được tạo nhưng bị chặn ở đường về**.

Ba gói TCP mở kết nối chỉ chứng minh hai đầu đã hoàn thành quá trình **thiết lập trạng thái TCP** trên một **chặng kết nối cụ thể**. Chúng **không** chứng minh TLS được xác thực, request đã tới đúng service, application thread đã đọc bytes, business logic đã xử lý, hay response đi về được client. Trong mạng có reverse proxy, service mesh, NAT, load balancer hoặc HTTP/2, một logical request còn có thể đi qua **nhiều TCP connections khác nhau**.

Bài thuộc chương **Thực hành tổng hợp** của module **NETWORK_TROUBLESHOOTING**: rèn quy trình chẩn đoán có hệ thống từ triệu chứng và phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS, HTTP/gRPC bằng phép đo, packet capture, metrics và log; **không thay cấu hình theo phỏng đoán**. Các IP **192.0.2.10**, **198.51.100.20**, **203.0.113.80**, FQDN **api.example.test**, đường dẫn và số liệu bên dưới chỉ mang tính minh họa. Chỉ chạy phép thử trên hệ thống/lab được cấp quyền.

## 1. Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Phân biệt **TCP connected**, **TLS established**, **HTTP request received**, **handler executed** và **response delivered**.
2. Dùng **curl, ss, tcpdump/tshark, openssl s_client, PowerShell Test-NetConnection** để xác định sự kiện cuối đã chứng minh.
3. Giải thích vì sao **TCP ACK không phải HTTP 200** và **PSH/ACK không bảo đảm application read**.
4. Đọc **sequence/ACK, retransmission, RST/FIN, receive window/ZeroWindow**, tách loss, flow control và chờ xử lý ứng dụng.
5. Đối chiếu **client → proxy → backend → dependency**, phân biệt từng TCP leg, NAT mapping và request ID.
6. Đọc **DNS/connect/TLS/TTFB/total** trong curl và tránh sai lầm cộng các mốc tích lũy.
7. Tìm điểm chờ ở **proxy connection pool, HTTP/2 stream, backend accept queue/worker, GC, database pool, I/O, external dependency**.
8. Thực hiện một **lab localhost cô lập** mô phỏng handshake thành công nhưng handler chậm, đối chiếu capture/log và viết kết luận.
9. Trình bày **nhận định, bằng chứng phản bác, giới hạn quan sát, remediation có kiểm soát** và nghiệm thu.

## 2. Tư duy chẩn đoán theo trạng thái, không theo tên lỗi

~~~mermaid
flowchart LR
    A["DNS FQDN → IP thực"] --> B["Route / proxy / NAT"]
    B --> C["TCP SYN, SYN-ACK, ACK"]
    C --> D["TLS handshake nếu HTTPS"]
    D --> E["HTTP/2, HTTP/1.1 hoặc gRPC request"]
    E --> F["Proxy upstream route / queue"]
    F --> G["Backend accept + read + handler"]
    G --> H["DB/cache/remote dependency"]
    H --> I["Response từ backend"]
    I --> J["Proxy/return TCP path"]
    J --> K["Client nhận, giải mã và đọc body"]
~~~

Sơ đồ là **một cách đặt câu hỏi**, không cam kết mọi kiến trúc đi tuyến tính: DNS có thể do proxy thực hiện; TLS có thể terminate nhiều lần; HTTP/2 streams cùng tồn tại trên một connection; backend có thể trả từ cache mà không gọi DB; streaming có thể đồng thời đọc và ghi. Dù vậy, xác định **sự kiện cuối quan sát được** ở từng hop thường thu hẹp nhanh nguyên nhân.

| Mốc quan sát | Đã chứng minh | Chưa chứng minh |
| --- | --- | --- |
| DNS trả A/AAAA | Resolver cung cấp địa chỉ theo ngữ cảnh đó | App thực dùng IP ấy hay tới được |
| SYN, SYN/ACK, ACK | TCP 3-way handshake hoàn tất trên flow đó | TLS/HTTP/application phản hồi |
| TCP state ESTABLISHED | Kernel giữ TCP connection established | Server process đã accept/read request |
| TLS Finished + cert/hostname verified | TLS negotiation trên leg đó hợp lệ | HTTP request tới backend hoặc authorization tốt |
| HTTP request bytes được ACK | TCP peer kernel đã ACK phần bytes tương ứng | Application đã parse/handle request |
| Proxy báo upstream request sent | Proxy đã tạo/phát attempt theo log semantics | Backend đã nhận hoàn toàn và xử lý |
| Backend handler span bắt đầu | App đã vào handler tương ứng | Handler sẽ hoàn thành đúng deadline |
| Backend gửi HTTP headers/body | Backend có response tại điểm ghi | Client đã nhận đúng response qua downstream |
| Client nhận HTTP status | Có phản hồi application từ endpoint/proxy | Business operation thành công, body đầy đủ |

**Không “nhảy tầng”**: một TCP socket ESTABLISHED không đủ để đề xuất sửa DB, cũng như một HTTP 503 không đủ để đề xuất tăng MTU.

## 3. Bước đầu: xác định nghĩa chính xác của “không phản hồi”

| Triệu chứng người dùng | Cần phân loại |
| --- | --- |
| **Connect timed out** | TCP chưa established trên đích thực; khác bài này |
| **TLS handshake timeout** | TCP có thể established nhưng TLS thiếu peer flight |
| **Read timed out** | Có thể chờ TLS, HTTP headers, body chunk hoặc response từ proxy |
| **HTTP 504 Gateway Timeout** | Proxy/gateway trả response; upstream có thể không hoàn thành |
| **HTTP 503 Service Unavailable** | Proxy hoặc backend có phản hồi; xem response origin |
| **HTTP 200 headers, body treo** | Ứng dụng đã có headers; có thể streaming/backpressure/client read |
| **gRPC DEADLINE_EXCEEDED** | Deadline ở RPC, không tự chứng minh TCP timeout |
| **Connection reset by peer** | RST xuất hiện/stack báo reset; ai phát và tại leg nào cần kiểm |
| **Browser spinner nhưng curl tốt** | Proxy, DNS, TLS, HTTP/2, cookies/auth và request semantics khác nhau |

Ghi **exception đầy đủ và deepest cause**, API/method/path, request size, response size, thời điểm bắt đầu/timeout, configured timeout budgets và retry policy. Từ **read timeout** một mình không thể biết server chưa gửi packet hay client không đọc.

## 4. Một request qua proxy thực ra có nhiều kết nối

~~~text
Client 192.0.2.10:53120 → Ingress 203.0.113.80:443  (TCP leg A)
Ingress 10.0.1.10:43188  → Backend 10.0.2.20:8080  (TCP leg B)
Backend 10.0.2.20:44732 → Database 10.0.3.30:5432 (TCP leg C)
~~~

Leg A có thể TCP/TLS established, còn leg B chưa mở được, hoặc leg B đã gửi request và leg C đang đợi connection pool. Proxy có thể **trả 504 ngay trên leg A** mà backend không nhận request. NAT, mesh mTLS hoặc LB có thể tạo nhiều lần chuyển đổi IP/port.

**Không so TCP SEQ/ACK của leg A với leg B**: số thứ tự do hai TCP endpoints khác nhau sinh. Ghép logical request bằng **request ID/trace ID, upstream_host, proxy attempt index, timestamps**, và ghép từng leg bằng **TCP 5-tuple** ở hai điểm capture của chính leg đó.

## 5. Thu thập tối thiểu: request, flow, thời gian và đối chứng

~~~text
Incident ID: EXAMPLE-042
Client/request: GET https://api.example.test/orders/42
UTC started: 2026-12-08T10:01:00.000Z
Outcome: client read timeout at +30s
Affected: one backend version / one AZ? chưa xác minh
DNS A/AAAA actually chosen: 203.0.113.80 / none
Proxy: ingress-a, backend chosen: backend-b
TLS: client ↔ ingress; backend leg plaintext HTTP/1.1?
Request ID: R-042; retry count: 0
Baseline: same route from healthy client: 120ms p95
Capture point: source/proxy/backend + packet drop stats
~~~

Chỉ thu fields cần cho chẩn đoán. **Không ghi JWT, API tokens, cookies, password, customer body, private key** vào tài liệu sự cố. Nếu phải chụp PCAP, xin quyền, giới hạn BPF/snaplen/cửa sổ, bảo vệ raw file và ghi capture loss.

## 6. Phân biệt những loại timeout thường bị gọi chung “network timeout”

| Cơ chế timeout | Bắt đầu và chấm dứt ở đâu | Dấu hiệu |
| --- | --- | --- |
| **DNS lookup timeout** | Resolver/name service | Không có địa chỉ để mở TCP hoặc resolver retry |
| **TCP connect timeout** | Client TCP stack/socket | SYN retrans, chưa established |
| **TLS handshake timeout** | TLS client/server/proxy | TCP OK, ClientHello/ServerHello/alert chậm hoặc thiếu |
| **Connection pool acquisition timeout** | HTTP/DB client library | Có thể chưa tạo TCP socket mới |
| **HTTP request/response read timeout** | HTTP client/stream | Chờ headers/body từ peer, TCP có thể ESTAB |
| **Proxy upstream connect timeout** | Proxy tới backend | Client→proxy khỏe; leg B TCP chưa mở |
| **Proxy upstream response timeout** | Proxy chờ backend | Leg B có thể TCP established, backend chậm |
| **gRPC deadline** | RPC budget | Có thể bao gồm DNS/connect/TLS/queue/handler/retries |
| **Server handler deadline** | App/framework | App có thể hủy task dù TCP còn established |

**Timeout budget** có thể chứa nhiều pha. Đừng cộng thời gian hoặc quy lỗi theo tên exception mà chưa xác nhận **timer nào hết hạn**; một request với nhiều attempts/retries có thể dùng hết total deadline mặc dù từng TCP connect nhanh.

## 7. Dùng curl để chia thời gian, nhưng hiểu các mốc cộng dồn

Một phép thử GET nhỏ được cho phép:

~~~bash
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 15 \
  --write-out 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} code=%{http_code}\n' \
  https://api.example.test/health
~~~

Với curl, **time_namelookup, time_connect, time_appconnect, time_starttransfer, time_total** thường là **mốc tích lũy từ thời điểm bắt đầu transfer**, không phải năm duration độc lập có thể cộng. Trong đường HTTPS trực tiếp không reuse/proxy:

\[
\text{DNS khoảng} \approx t_{\rm namelookup}
\]
\[
\text{TCP connect khoảng} \approx t_{\rm connect}-t_{\rm namelookup}
\]
\[
\text{TLS khoảng} \approx t_{\rm appconnect}-t_{\rm connect}
\]
\[
\text{Chờ từ TLS xong tới first byte} \approx t_{\rm starttransfer}-t_{\rm appconnect}
\]

**Đây là xấp xỉ để đặt câu hỏi**, không phải hệ thống tracing chính xác: proxy CONNECT, connection reuse, redirect, DNS cache, HTTP/2, upload body và retries có thể làm time_appconnect=0 hoặc đổi ý nghĩa các mốc. **HTTP 200 từ /health không chứng minh /orders/42 khỏe**; giữ cùng source/route/proxy/auth/size khi đối chứng.

### Hai kết quả giả định

~~~text
Case A (TCP good, TLS issue)
dns=0.010 tcp=0.018 tls=0.000 ttfb=0.000 total=5.000 code=000

Case B (TCP + TLS fast, waiting response)
dns=0.008 tcp=0.016 tls=0.051 ttfb=8.900 total=8.900 code=200
~~~

**Case A**: giá trị 0 không tự chứng minh SSL failure; cần verbose/error trace và biết connection reuse. **Case B**: first byte chậm sau TLS; backend, proxy queue, application request send hoặc return path đều còn khả năng, phải xem data path. Kết quả **code=000** của curl thường nghĩa không có HTTP status nhận được, **không phải HTTP response code 000**.

## 8. Bổ sung curl -v: dấu mốc HTTP và TLS

~~~bash
curl --verbose --trace-time \
  --connect-timeout 3 --max-time 10 \
  https://api.example.test/health \
  --output /dev/null
~~~

Những câu đáng đọc trong output:

- **Trying IP...**: địa chỉ đích mà curl chọn theo proxy/DNS.
- **Connected to...**: TCP connect hoàn tất, chưa đủ chứng minh TLS/HTTP.
- **ALPN** và SSL connection details: TLS/HTTP protocol negotiation.
- **HTTP/1.1 GET ...** hoặc **HTTP/2 stream**: client đã cố gửi request ở protocol phù hợp.
- **Request completely sent off** (nếu có): curl đã giao request tới transport, chưa chứng minh backend parse.
- **HTTP/1.1 200/503** hoặc HTTP/2 status: response được nhận từ endpoint/proxy.
- **Operation timed out ... bytes received**: phải xem timeout trước headers hay giữa body.

**Verbose output có thể chứa URL, credentials, cookies, headers và certificate metadata**. Dùng request synthetic, không paste raw traces lên ticket công khai. Không thêm **-k/--insecure** để che TLS errors: làm vậy biến đổi điều kiện thử và làm yếu bảo mật.

## 9. Linux: xác nhận socket TCP và chiều dữ liệu

Lệnh **chỉ đọc**, thay đúng IP/port:

~~~bash
ss -tn
ss -tin
ss -tino
ss -lnt
ss -s
~~~

Tùy kernel/iproute2, **ss -tin** có thể in **rtt, rto, cwnd, ssthresh, retrans, bytes_acked, bytes_received, delivery_rate, pacing_rate, rwnd_limited, snd_wnd**. Không phải tất cả fields xuất hiện trên mọi hệ thống. Cần định vị **một TCP 5-tuple và đúng thời điểm**, không kết luận từ số liệu mọi sockets.

| Quan sát socket | Giả thuyết cần kiểm |
| --- | --- |
| ESTAB, Send-Q nhỏ, Recv-Q nhỏ | App có thể đang chờ logic/peer; chưa đủ kết luận |
| ESTAB, Send-Q tăng, retrans tăng | Data không được ACK kịp; path/receiver/ACK loss |
| ESTAB, Recv-Q lớn bên server | App server chưa đọc bytes khỏi socket đủ nhanh |
| Server LISTEN Recv-Q gần Send-Q | Accept queue pressure; kernel/app scheduling |
| CLOSE-WAIT tăng theo thời gian | App local chưa close sau FIN; kiểm socket lifecycle |
| Client Recv-Q cao | Client application có thể chưa đọc response |
| TCP rwnd 0 do server quảng bá | **Server receiver** không nhận thêm bytes; cần app read |

**ACK một TCP segment chỉ có nghĩa peer TCP stack xác nhận đã nhận bytes theo sequence space**, **không** chứng minh ứng dụng đã gọi recv/read, parse HTTP, ghi DB hoặc trả response.

## 10. Windows: TCP test không phải application test

~~~powershell
Resolve-DnsName api.example.test
Test-NetConnection api.example.test -Port 443 -InformationLevel Detailed
Get-NetTCPConnection -State Established
Get-NetTCPConnection -LocalPort 443
~~~

**Test-NetConnection -Port 443** chủ yếu kiểm khả năng mở TCP, không xác minh certificate/TLS/HTTP/backend. **Get-NetTCPConnection** chỉ thấy sockets trong host/context, cần đối chiếu **local/remote address, ports, owning process**; với HTTPS client socket local port thường là ephemeral, không phải 443. Lệnh **-LocalPort 443** thường hữu ích cho server local listener, không đại diện cho outbound HTTPS client.

Với PowerShell, **Invoke-WebRequest** kiểm tra HTTP/TLS nhưng behavior của proxy, redirect, certificate validation và versions khác curl, nên phải ghi tool/runtime version. Trên Windows có thể dùng **Wireshark/Npcap, pktmon hoặc ETW/netsh trace** theo policy; mỗi công cụ có format và chi phí riêng, không mặc định bắt packet payload mà chưa có quyền.

## 11. Xác định đúng IP đích và proxy trước khi phân tích TCP

Một hostname có thể trả nhiều **A/AAAA**, chuyển đổi theo DNS cache, TTL, CDN, split-horizon hoặc địa điểm. Browser có thể dùng **DoH** thay DNS hệ điều hành; Java hoặc container có resolver/cache riêng. Với explicit proxy, TCP socket thực mở tới **proxy IP:port**, không phải origin.

~~~text
Logical URL: https://api.example.test/orders/42
DNS answer A: 203.0.113.80
Browser uses HTTPS_PROXY=10.40.5.10:3128
Client TCP socket: 192.0.2.10:53120 → 10.40.5.10:3128
Proxy CONNECT target: api.example.test:443
~~~

Chẩn đoán route tới **203.0.113.80 trên client** chưa mô tả route tới proxy **10.40.5.10**. Ngược lại proxy có thể tự resolve origin sang một IP/backend khác. Khi so PCAP và log, ghi **actual destination TCP, proxy mode, SNI/Host và địa chỉ upstream**.

~~~bash
# Linux: kiểm tra route và DNS theo context của shell
ip route get 203.0.113.80
getent ahosts api.example.test
~~~

Không tự bỏ PAC/HTTPS_PROXY/NO_PROXY hay bypass egress inspection để “làm phép thử trực tiếp” nếu không được phép. Kết quả direct path và proxy path là **hai thí nghiệm có topology khác**.

## 12. Thu packet có kiểm soát trước khi suy nguyên nhân

Chỉ trên interface/host được cấp quyền, dùng BPF/snaplen phù hợp:

~~~bash
# Linux ví dụ: bắt 150 gói của một TCP peer rồi tự dừng
sudo tcpdump -i ens5 -nn -s 192 -c 150 \
  'tcp and host 198.51.100.20 and port 8080'

# Khi cần phân tích offline: dùng -w trong cửa sổ giới hạn
sudo tcpdump -i ens5 -nn -s 192 -c 300 \
  -w /approved/capture/one-flow.pcap \
  'tcp and host 198.51.100.20 and port 8080'
~~~

**ens5, path và IP đều giả định**. Thư mục output phải tồn tại, giới hạn quyền và có chỗ trống. BPF chỉ bắt traffic phù hợp; sai filter/NAT/namespace có thể tạo PCAP “trống” dù request xảy ra. Nếu lỗi gián đoạn, cân nhắc **bounded ring capture** được phê duyệt thay một file liên tục không giới hạn; freeze trước khi lịch sử bị overwrite.

Trong PCAP ghi rõ **interface, link type, filter, snaplen, timestamp/clock, packet drop count, offload TSO/GSO/GRO**, và vị trí capture tương ứng trước/sau proxy/NAT. Packet bị cắt ở **192 B** có thể đủ TCP flags/options nhưng không đủ toàn HTTP headers/TLS ClientHello; đừng lấy phần thiếu vì snaplen làm bằng chứng ứng dụng không gửi.

## 13. Đọc dòng thời gian TCP trên cùng một 5-tuple

Một ví dụ tốt tới HTTP plaintext backend:

~~~text
10:00:00.000000  C:53120 → S:8080   SYN      seq=1000
10:00:00.005000  S:8080  → C:53120  SYN,ACK  seq=7000 ack=1001
10:00:00.005200  C:53120 → S:8080   ACK      ack=7001
10:00:00.010000  C:53120 → S:8080   PSH,ACK  seq=1001 len=70
10:00:00.010500  S:8080  → C:53120  ACK      ack=1071
10:00:05.000000  C:53120 → S:8080   FIN,ACK  (client deadline)
~~~

Nếu capture hợp lệ và peer kernel ACK tới **ack=1071**, 70 TCP payload bytes có thể đã được nhận theo sequence space ở **TCP stack**. Nhưng **server đã parse HTTP hay chưa** vẫn cần access logs/handler traces. Từ **10:00:00.0105 tới 10:00:05** không thấy HTTP response trên leg này; câu hỏi tiếp là **server có tạo/gửi response không, hay response bị giữ ở proxy**.

**Không suy nguyên nhân chỉ từ FIN**: FIN là đóng nửa chiều kết nối TCP, không nhất thiết timeout; phải ghép client deadline log. Số seq/ack là **ví dụ giả định**, TCP có thể dùng relative sequence numbers theo Wireshark display setting, TCP Timestamp/SACK/options, segmentation và offload.

## 14. ACK/PSH chỉ là TCP semantics, không chứng minh xử lý HTTP

**ACK** là xác nhận bytes đã nhận theo TCP; **PSH** là cờ liên quan cách gửi dữ liệu tới receiver, **không** phải callback rằng application handler đã xử lý xong. Hệ điều hành có thể:

1. Nhận payload vào **socket receive buffer**.
2. Gửi ACK từ kernel.
3. Giữ bytes trong **Recv-Q** vì application thread bận.
4. Chỉ sau đó ứng dụng mới **accept/read/parse**.
5. Ứng dụng có thể còn chờ **Content-Length body** hoặc dòng kết thúc headers.
6. Handler có thể chờ DB/remote service rồi mới tạo HTTP response.

Ví dụ server **ss -tin** thấy **Recv-Q cao** và TCP đã ACK bytes trong khi app event-loop blocked: đó là bằng chứng ứng viên **application không drain socket**, không phải “mạng đã giao request cho business code”.

**Một ACK không biết gì về HTTP Host, Authorization, JSON body hay transaction outcome.** Muốn biết application parse, dùng proxy/backend access logs, tracing instrumentation hoặc app request counters đúng request ID.

## 15. TLS là chặng riêng: TCP tốt chưa đủ

Với HTTPS:

~~~mermaid
sequenceDiagram
    participant C as TLS client
    participant S as TLS server / ingress
    C->>S: TCP SYN
    S-->>C: TCP SYN-ACK
    C->>S: TCP ACK
    C->>S: TLS ClientHello (SNI, versions, ALPN)
    S-->>C: TLS ServerHello + handshake messages
    C->>C: Verify peer certificate and hostname
    C->>S: TLS Finished
    C->>S: HTTP request encrypted within TLS records
    S-->>C: HTTP response encrypted within TLS records
~~~

Sơ đồ là đơn giản hóa, đặc biệt thứ tự trong **TLS 1.2/1.3**, session resumption và mTLS có thể khác. Một **TLS ClientHello được log ở client** không bảo đảm server đã nhận bytes. TLS 1.3 mã hóa nhiều handshake messages sau ServerHello; một PCAP không giải mã không đọc được mọi certificate/HTTP nội dung.

Nếu Java ứng dụng dùng **JSSE** và lỗi trong TLS handshake, cờ chẩn đoán **-Djavax.net.debug=ssl:handshake** trên một JVM canary có thể hỗ trợ, nhưng đây **không phải** packet capture; Netty native OpenSSL/Envoy sidecar không nhất thiết ghi TLS vào JSSE. Không bật all/plaintext/data trên cả cluster và không lộ truststore/private key.

## 16. openssl s_client: tách TLS negotiation khỏi HTTP

Trong lab hoặc đích được phép:

~~~bash
openssl s_client -connect 203.0.113.80:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -brief
~~~

**-servername** gửi SNI; **-verify_hostname** yêu cầu kiểm tra tên theo khả năng/version của OpenSSL. Cần đọc **verify return code và exit behavior**, không suy **chỉ vì output có TLS cipher hoặc CONNECTED** là CA/hostname hợp lệ; tùy phiên bản, xác thực có thể báo lỗi nhưng công cụ vẫn tiếp tục kết nối. Nếu cần phép thử fail-fast, kiểm tra option **-verify_return_error** trong help của bản cài đặt và trust anchors phù hợp.

**OpenSSL của laptop không dùng chắc cùng truststore/proxy/SNI/client certificate với ứng dụng Java**. Nó là phép thử đối chứng một TLS leg, không thay thế evidence của app production. Không dùng tùy chọn bỏ qua certificate validation để xem như kết quả thành công.

## 17. Mốc TLS và mốc HTTP phải ghép với đúng peer

| Thấy trong TLS log/PCAP | Câu hỏi tiếp |
| --- | --- |
| TCP OK, không ClientHello | App chưa bắt đầu TLS, proxy CONNECT, connection reuse hoặc wrong capture |
| ClientHello sent, không ServerHello | Server/proxy policy, remote reset, transport of TLS bytes, capture gap |
| ServerHello có, alert handshake_failure | Protocol/cipher/SNI/mTLS/CA, cần log hai phía |
| PKIX path building failed | Truststore/chain/CA/constraints của client JVM |
| Hostname mismatch | SAN/SNI/endpoint identification, đúng URL/backend |
| mTLS CertificateRequest nhưng không alias | KeyManager/keystore/client identity hoặc server policy |
| TLS Finished, không HTTP headers | Client chưa gửi, HTTP pool/stream, proxy route hoặc backend |
| TLS Finished, HTTP 503/504 | Đã có HTTP response từ proxy/backend; định vị response origin |

**HTTP response có thể được trả bởi ingress mà backend không thấy request**, nên việc TLS kết nối tới ingress thành công chỉ chứng minh leg A. Nếu cần root cause ở DB, phải chứng minh request đi qua leg B đến handler trước.

## 18. HTTP/1.1: request đã gửi đủ chưa?

HTTP/1.1 có **start line, headers, blank line**, rồi body tùy method:

~~~text
POST /orders HTTP/1.1
Host: api.example.test
Content-Length: 1024
Content-Type: application/json

<1024 bytes body được gửi sau đó>
~~~

Ví dụ trên **không chứa dữ liệu giao dịch thật**. Nếu client gửi **headers có Content-Length: 1024** nhưng chỉ gửi **600 bytes**, server có thể tiếp tục đợi **424 bytes còn lại** đến timeout. TCP handshake và ACK cho 600 bytes vẫn thành công. Các nguyên nhân ứng viên:

- Client upload bị chặn do process/thread/cancel.
- TCP sender/receiver flow control hoặc path loss ở chiều request body.
- Reverse proxy buffering toàn bộ body trước khi forward.
- Application/server đang đợi **chunked body termination**.
- HTTP framing lỗi (Content-Length không khớp body) hoặc client bug.

Không tự gọi là **server business logic treo** nếu HTTP parser **chưa nhận đủ request body**. Kiểm tra **actual bytes sent**, request Content-Length/Transfer-Encoding, upload timing, proxy request buffering và application request-start milestone.

## 19. Expect: 100-continue và client-server chờ nhau

HTTP/1.1 client có thể gửi:

~~~text
POST /upload HTTP/1.1
Host: api.example.test
Expect: 100-continue
Content-Length: 1048576
~~~

Client có thể **chờ 100 Continue hoặc timeout** trước khi gửi body. Proxy/server có thể từ chối sớm bằng status cuối, tự động cho gửi tiếp hoặc behavior khác tùy stack. Một cấu hình trung gian xử lý không đúng có thể khiến headers tới server nhưng body chưa tới; hai phía trông như **đợi nhau**.

**Không bỏ 100-continue vô điều kiện** trong production. Đọc timing giữa headers, 100/417/final status, body bytes, HTTP client behavior và proxy logs; trong HTTPS không thể suy trực tiếp nội dung từ PCAP mã hóa nếu không có endpoint telemetry thích hợp.

## 20. HTTP keep-alive và reused connection: không có SYN mới là bình thường

Một HTTP/1.1 keep-alive hoặc HTTP/2 connection có thể phục vụ nhiều requests. Khi request mới timeout, PCAP không nhất thiết có SYN/SYN-ACK gần thời điểm lỗi vì **TCP connection đã established trước đó**.

~~~text
10:00:00  TCP+TLS handshake once
10:00:01  GET /health succeeds
10:02:00  GET /orders sent on reused connection
10:02:30  client read timeout, no new TCP handshake
~~~

Do đó, không tìm thấy SYN trong cửa sổ **10:02:00** không phải chứng cứ client chưa kết nối. Đọc connection reuse, TCP 5-tuple tồn tại từ trước, HTTP/2 stream ID, proxy idle timeout và gateway state. Một NAT/LB có thể xóa state của **idle connection** trong khi client pool vẫn tưởng có kết nối hợp lệ; request đầu tiên sau idle có thể reset/timeout.

**Không bật TCP keepalive/thay idle timeout theo cảm tính**: phải chứng minh connection reuse vào stale state và hiểu timeout tại client, proxy, NAT, ingress.

## 21. HTTP/2: một TCP established nhưng một stream có thể không tiến triển

HTTP/2 multiplex nhiều streams trên **một TCP/TLS connection**. **TCP ESTAB**, low RTT và thậm chí HTTP/2 PING khỏe không bảo đảm một stream nhận response đúng deadline.

Những chỗ có thể dừng:

- Client chờ **stream concurrency slot** hoặc connection-pool capacity.
- Peer gửi **SETTINGS_MAX_CONCURRENT_STREAMS** thấp hơn mức client kỳ vọng.
- **HTTP/2 stream flow-control window** bị giới hạn do bên nhận không tiêu thụ DATA.
- **Connection-level HTTP/2 window** cạn dù TCP advertised window còn mở.
- Stream bị **RST_STREAM** hoặc **GOAWAY**, không phải TCP RST.
- Proxy route chọn backend khác; một upstream connection/stream riêng đang chờ.
- Server đã gửi **headers** nhưng trì hoãn DATA hoặc trailers.

**TCP ZeroWindow ≠ HTTP/2 WINDOW_UPDATE/flow control**. TCP flow control áp cho cả TCP byte stream; HTTP/2 có thêm window theo connection/stream. Packet capture mã hóa TLS thường không thấy HTTP/2 frames, vì vậy cần HTTP client/Envoy/nghttp2/gRPC metrics được cấp quyền.

## 22. gRPC: status, trailers và deadline khác TCP reset

Một gRPC request có thể:

~~~text
TCP handshake: 8 ms
TLS+ALPN h2: 40 ms
gRPC request headers sent
Proxy upstream attempt: 28 seconds
Client deadline: 30 seconds
grpc-status: 4 DEADLINE_EXCEEDED
~~~

**grpc-status 4** nghĩa deadline exceeded trong gRPC, không chỉ rõ nguyên nhân là đường mạng. **grpc-status 14 UNAVAILABLE** có thể liên quan upstream reset/no healthy backend hoặc một lớp khác; xem status details và server logs. HTTP status **200** ở HTTP/2 cũng **không tự chứng minh gRPC thành công** vì gRPC status có thể nằm trong trailers.

Kiểm tra **deadline propagation**: client có 30 giây, proxy per-try timeout 10 giây rồi retry hai lần, backend handler hết 15 giây — cùng một business request có thể tạo nhiều attempts. Phải ghép **trace ID, RPC method, upstream attempt index, deadlines, HTTP/2 stream ID và actual backend instance**, không nhìn một TCP SYN.

## 23. Load balancer L4 và L7 có thể cho kết quả khác nhau

| Loại trung gian | TCP handshake thành công tới đâu? | Điều còn có thể lỗi |
| --- | --- | --- |
| L4 TCP pass-through | Client TCP tới VIP hoặc flow được forward | Backend mapping, pool/SNAT, TLS, app |
| L4 proxy/terminating TCP | TCP leg client→LB hoàn tất | LB→backend TCP leg chưa được tạo/đang lỗi |
| L7 reverse proxy | TCP/TLS client→proxy hoàn tất | Route, auth, upstream pool, backend read/process |
| Service mesh sidecar | App→sidecar socket hoàn tất | Sidecar→upstream mTLS, policy, endpoints |
| HTTP forward proxy | TCP client→proxy hoàn tất | CONNECT/proxy auth, origin TCP/TLS |

**TCP port open của VIP** không nói rằng backend application port đang listen trên tất cả targets. Khi proxy terminate TCP, một successful SYN/ACK chỉ xác nhận **front-end leg**, không phải backend leg.

Ghi **VIP address, proxy listener, selected upstream, source after NAT, target healthy status và failover time** trước khi đòi mở firewall tới backend.

## 24. Proxy pending queue: request có thể chưa tới backend

Một proxy nhận request, nhưng phải **chờ upstream connection/stream capacity**:

~~~text
T0: client TCP+TLS completes
T1: proxy parses HTTP request
T2: route selected
T3: upstream connection pool is full, pending begins
T4: pool slot becomes available
T5: proxy sends request to backend
T6: backend returns headers
~~~

Nếu **T3→T4 = 8 giây** và **T5→T6 = 50 ms**, server xử lý nhanh nhưng client vẫn đợi lâu. Ngược lại nếu backend DB/worker chậm khiến **upstream sockets bị giữ lâu**, proxy pending tăng có thể là **hậu quả** chứ không phải giới hạn gốc tại proxy.

Ở Envoy, metrics có thể gồm **upstream_rq_pending_active, upstream_rq_pending_overflow, upstream_cx_active, upstream_cx_connect_fail, upstream_rq_timeout, upstream_rq_retry**; tên/scope thay đổi theo version và cluster. So **per-route/cluster/backend**, không chỉ số gộp toàn ingress. NGINX có **$request_time, $upstream_connect_time, $upstream_header_time, $upstream_response_time, $upstream_addr/status** nếu access-log format đã ghi; với retries có thể có nhiều giá trị.

**Không tăng pool limit vô hạn**: có thể đẩy overload xuống backend hoặc DB. Trước hết so **proxy active/pending/overflow**, backend accepted/in-flight/queue và upstream response duration.

## 25. Phân biệt proxy 504 với backend 504

Ví dụ:

~~~text
Client: HTTP/1.1 504 Gateway Timeout
Ingress access log: response_code_details=upstream_response_timeout
Backend access log: request R-042 received, no response before deadline
DB trace: connection acquisition waited 29s
~~~

Đây là **proxy có trả HTTP response**, nên nói “ứng dụng hoàn toàn không phản hồi” cần làm rõ **ứng dụng backend** chứ không phải client không nhận byte nào. Một **504 local reply** của proxy có thể xảy ra **khi backend không hề nhận request**, ví dụ upstream connect failure hoặc pending queue deadline, nên phải xem **response origin và upstream_host/attempt**.

Các chi tiết proxy như **response_flags** và **response_code_details** có ý nghĩa theo version/config. Không coi một flag viết tắt là root cause. Ghép **request ID** của proxy và handler, thời điểm client deadline, proxy timeout và backend completion/cancellation.

## 26. Server TCP accept queue: bắt tay xong vẫn có thể chờ accept

Trên Linux, TCP handshake có thể hoàn tất ở kernel trong khi process chưa gọi **accept()** để lấy socket đã established. Nếu application accept loop bị block hoặc concurrency quá lớn, **accept queue** có thể đầy.

~~~bash
ss -lnt
ss -lnt sport = :8080
nstat -az
~~~

Trong output **ss -lnt** thông dụng của Linux, **Recv-Q** ở socket LISTEN thường phản ánh connections đang chờ accept, **Send-Q** phản ánh backlog limit; semantics theo kernel/iproute2 cần kiểm tra. Counters **TcpExtListenOverflows / TcpExtListenDrops**, nếu được export, là dấu hiệu thêm khi queue pressure, nhưng phải ghép đúng process/port/time.

**SYN backlog (half-open)** và **accept queue (completed connections chờ accept)** là hai loại hàng đợi khác nhau. Với SYN cookies, kernel có thể thay đổi behavior. Đừng tăng **somaxconn** hay chỉnh SYN cookies chỉ để làm đẹp biểu đồ, vì nếu app không drain queue, thời gian chờ vẫn tăng.

## 27. Server nhận bytes nhưng không đọc: Recv-Q và ZeroWindow

Giả sử backend đang chờ một lock trong event loop. TCP stack nhận HTTP request, ACK bytes và đưa vào **receive socket buffer**, nhưng app không gọi read:

~~~text
Client → Backend: HTTP request body chunks
Backend TCP: ACK chunks; recv buffer grows
Backend → Client: advertised receive window shrinks
Backend → Client: window=0 (ZeroWindow)
Client: persist probes / blocked sending more request body
~~~

**Bên gửi TCP advertisement window=0 là bên không còn dung lượng nhận thêm trên chiều kia**. Nếu backend quảng bá window 0, client không thể gửi thêm request body; chiều response từ backend vẫn là một hướng flow control riêng. Wireshark labels **ZeroWindow, ZeroWindowProbe, WindowUpdate** là heuristics; so **raw window vs scaling** đàm phán ở SYN và **ACK/SEQ** để tránh nhầm.

Nếu **backend Recv-Q cao** và **app event-loop lag/thread block** trùng thời điểm, nghi backend không đọc. **ZeroWindow không phải bằng chứng network congestion/loss**, dù loss trước đó có thể góp phần làm receive buffering bất thường. Không tăng WAN bandwidth để chữa ứng dụng receiver blocked.

## 28. TCP retransmission sau handshake: mất data hay mất ACK?

TCP 3-way handshake thành công không đảm bảo **mọi gói application data** sau đó đều tới đích. Ví dụ client gửi payload lớn và retransmit cùng byte range, có thể do:

- Data segment bị mất trên forward path.
- ACK segment bị mất trên return path.
- Packet reordering khiến sender retransmit sớm.
- Congestion, Wi-Fi link loss, cloud shaping hoặc qdisc drops.
- Capture duplicates/offload làm heuristic đánh dấu retrans không chính xác.

Điểm điều tra phải có **source + destination capture cùng TCP leg** nếu được phép. Nếu client capture thấy retrans và server capture thấy data được nhận/ACK, kiểm **ACK return path**; nếu server không thấy data nhưng client đã phát ở interface, xem forward path và capture gaps.

Một số lệnh bổ sung chỉ đọc:

~~~bash
ss -tin
nstat -az
ip -s link show dev ens5
tc -s qdisc show dev ens5
~~~

**TcpRetransSegs** và NIC drops là cumulative counters, phải tính **delta/rate theo cùng window**, không lấy giá trị uptime rồi tuyên bố sự cố hiện tại. **Không đổi MTU/MSS, tc queue, TCP congestion control theo phỏng đoán**.

## 29. Server có gửi response nhưng client không nhận?

Một kịch bản:

~~~text
Client capture: request sent and ACKed, no response data
Server capture: request received; response data transmitted
Proxy capture: response entered upstream interface, not sent downstream
~~~

Nếu server thật đã **write response** nhưng client không thấy, điều tra **return direction, proxy response buffering, downstream rwnd, NAT/firewall state, server send-q và capture correctness**. Một syscall **write() thành công** thường chứng minh bytes được giao cho OS buffer, **không** chứng minh chúng đã ra wire hoặc tới client.

Nếu **server PCAP thấy response outbound**, proxy không thấy, cần xét loss/ACL giữa hai điểm; nếu **proxy upstream thấy response và downstream không phát**, nghi proxy scheduling, buffering, client receive window/policy. Nếu client capture thấy response nhưng app vẫn timeout, xem **TLS decryption/HTTP framing, client read loop, body length, request ID và connection reuse**.

**Không quy hết cho backend khi response đã có ở backend wire**, và không quy ngay cho mạng khi app write log báo hoàn thành nhưng kernel send-q có thể chưa xả.

## 30. NIC queue, PPS và CPU softirq có thể nghẽn dù link chưa đầy

Nếu link 10 Gbit/s trung bình 1 Gbit/s nhưng 100.000 small packets/s dồn vào một RX queue, **per-core softirq, NAPI/ring processing** có thể giới hạn packet rate. Hệ quả: TCP RTT/retrans tăng sau handshake và một số requests bị timeout.

~~~bash
ip -s link show dev ens5
ethtool -S ens5
tc -s qdisc show dev ens5
cat /proc/softirqs
cat /proc/net/softnet_stat
~~~

**ethtool** có thể không cài; counters trong **ethtool -S** phụ thuộc driver. **/proc/net/softnet_stat** là hex theo CPU với semantics khác theo kernel; không tự suy vị trí cột nếu chưa xác minh. Đọc **per-core CPU/softirq, RX/TX PPS, drops/overruns/qdisc backlog và TCP counters theo thời gian**.

**NIC utilization thấp không chứng minh TCP application data path khỏe**. Ngược lại CPU/IRQ cao chưa chắc là nguyên nhân của một request bị chặn ở proxy queue. Phải ghép flow cụ thể và cùng cửa sổ incident.

## 31. Backend thread pool, event loop và hàng đợi xử lý

Một TCP request có thể đã đến app process nhưng handler chờ một **worker slot**:

~~~text
Backend accepted/s: 500
HTTP worker busy: 100/100
Executor queue: 2500 pending
Backend request processing p95 (sau khi worker bắt đầu): 40 ms
Client total p95: 4 seconds
~~~

**40 ms handler** không bao gồm toàn bộ **hàng đợi trước handler**, nên không phủ nhận độ trễ 4 giây. Với event-loop frameworks, **blocking filesystem/DB call trên event-loop** có thể làm cả socket receive buffer tăng và proxy upstream timeout.

Đọc **worker active/queue depth, queue wait duration, event-loop lag, admission rate, completions, thread contention**, và CPU **theo core/cgroup**, không chỉ CPU node trung bình. Nếu application có thread dumps/JFR, thu trong cửa sổ nhỏ và theo quy định bảo mật; thread dumps có thể chứa identifiers, paths, request metadata.

Không tăng thread pool gấp mười trước khi xác định dependency capacity: có thể chuyển queue từ app sang **DB pool hoặc lock contention**, làm tình hình xấu hơn.

## 32. Database pool, GC và external dependency

Một request bắt đầu handler nhưng chờ DB:

~~~text
HTTP handler starts       T+0ms
DB connection acquire    T+5ms → T+2800ms
DB query executes        T+2800ms → T+2820ms
HTTP handler completes   T+2850ms
Proxy upstream deadline  T+3000ms
~~~

DB query chỉ mất **20 ms**, nhưng **pool acquire wait gần 2,8 giây**. So **active/pending/max pool, timeouts, transaction hold time, locks/query latency**, không chỉ DB CPU. Các hệ thống như HikariCP có metrics active/pending/wait nếu được instrument; tên cụ thể phụ thuộc framework.

Một kịch bản khác: **JVM GC stop-the-world 700 ms** làm app tạm ngừng đọc socket, backend receive window có thể co lại, HTTP p99 tăng. Nhưng một GC pause 700 ms không giải thích 30 giây timeout nếu không có queue/retries phụ trợ; cần trace và time-series cho causal chain.

External dependency (cache, disk, object storage, SMTP, DNS, remote API) cũng có thể giữ handler; **mạng trên leg client→backend khỏe** không loại trừ mạng trên **leg backend→dependency**. Mỗi dependency connection phải được phân tích riêng nếu có chứng cứ.

## 33. Đã có HTTP headers nhưng body không đến: tách first byte và last byte

Ví dụ một API streaming:

~~~text
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 10485760

<first 1024 bytes>
<không có thêm dữ liệu trong 15 giây>
~~~

Đây **không phải tình huống “server không gửi response”**: status và phần body đã có. Cần tách:

- **TTFB**: lúc nhận byte đầu response.
- **Time to last byte**: lúc nhận body hoàn tất/stream đóng theo protocol.
- **Server producer**: file read/DB generation có bị chậm không?
- **Proxy buffering/downstream transfer**: upstream đã gửi đủ hay bị giữ?
- **TCP flow control**: client **receive window** có nhỏ/zero vì app chưa đọc?
- **Content-Length/chunked framing**: server có gửi đủ bytes/terminator không?
- **Client deadline/read timeout**: timeout cho *mỗi lần đọc* hay toàn operation?

Một server write() báo thành công không tự chứng minh client nhận hết body; phải ghép bytes_acked/send-q tại đúng socket và capture cả hai phía nếu có thể. **Không tăng HTTP read timeout vô hạn** để che producer chậm hoặc application deadlock.

## 34. Return path, NAT và firewall: handshake vẫn có thể còn lỗi về sau

Không phải firewall nào cũng đánh giá flow vĩnh viễn chỉ dựa trên SYN ban đầu. **Stateful NAT/session idle timeout**, asymmetric route, topology failover, firewall revalidation hoặc appliance bug có thể ảnh hưởng payload/response sau khi connection established.

Ví dụ:

~~~text
Before NAT:
client 192.0.2.10:53120 → service 198.51.100.20:443
After SNAT:
gw 203.0.113.80:62001 → service 198.51.100.20:443

Server sees 203.0.113.80:62001, not original client tuple.
~~~

**Không so filter host 192.0.2.10 tại server rồi kết luận không có flow**. Cần **NAT mapping/state, firewall logs, effective routes hai chiều, cloud SG/NACL và packet capture cùng leg trước/sau NAT**. Một TCP handshake thành công nhưng request data mất sau vài phút idle có thể gợi **state expiration**, nhưng cần xác nhận **connection reuse + firewall/NAT state**, không tự thay conntrack timeout.

**Không flush conntrack hoặc mở Any/Any** vì có thể ngắt tất cả sessions và tạo bypass security policy.

## 35. Thực hành cô lập: ba kết quả có cùng TCP handshake

Ta xây lab **chỉ bind 127.0.0.1:18080** để phân biệt ba kịch bản:

1. **/fast**: TCP established, HTTP request được đọc và response 200 xuất hiện ngay.
2. **/slow**: TCP established, request được parse nhưng handler ngủ **8 giây** trước khi trả headers; client có deadline **3 giây** sẽ timeout.
3. **/headers-first**: server gửi HTTP 200 headers trước, chờ **8 giây** rồi mới ghi body; client có thể thấy status nhưng nhận body không hoàn tất trước deadline.

Lab chỉ là **HTTP plaintext qua loopback**, không mô phỏng TLS/proxy/NAT. Điều đó là **chủ đích**: cô lập nguyên nhân **application stall sau TCP** rồi so với các kịch bản production phức tạp. Không bind 0.0.0.0, không chạy lab trên host production hoặc port phục vụ thực.

Sơ đồ:

~~~mermaid
sequenceDiagram
    participant C as curl localhost
    participant K as Kernel TCP
    participant A as Demo HTTP handler
    C->>K: TCP SYN
    K-->>C: SYN-ACK
    C->>K: TCP ACK + GET /slow
    K->>A: Socket accepted/read
    A->>A: Sleep 8 seconds (deliberate lab delay)
    C->>C: Deadline 3 seconds; timeout
    A-->>K: Tries to send HTTP 200 after deadline
    Note over C,A: TCP connection setup was successful
~~~

Không gán sleep trong lab là thực tế mọi ứng dụng: ở production vị trí chờ có thể là **DB acquire, DNS, lock, GC hoặc proxy queue**; bài lab chỉ minh họa phương pháp chứng minh.

## 36. Mã máy chủ HTTP lab dùng Python standard library

Tạo tệp **slow_http_lab.py trong thư mục lab riêng của người học**, không phải tệp của module sản xuất:

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import time

HOST = "127.0.0.1"
PORT = 18080

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        start = time.monotonic()
        self.log_message("handler start path=%s", self.path)

        if self.path == "/slow":
            time.sleep(8)
            body = b"slow done\n"
        elif self.path == "/headers-first":
            body = b"hello"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.flush()
            time.sleep(8)
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                self.log_message("client closed before body")
            return
        elif self.path == "/fast":
            body = b"fast done\n"
        else:
            self.send_error(404, "Lab path not found")
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
            self.wfile.flush()
            self.log_message(
                "handler finished in %.3f s",
                time.monotonic() - start
            )
        except (BrokenPipeError, ConnectionResetError):
            self.log_message("client closed before response")

if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Lab HTTP server listening on {HOST}:{PORT}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
~~~

**Lưu ý:** ThreadingHTTPServer chạy nhiều request trên threads riêng; kịch bản **/slow** mô phỏng handler chậm, **không** mô phỏng accept queue đầy hoặc event loop bị block. Một client timeout có thể ngắt connection trước khi server cố write, dẫn tới **BrokenPipeError** đã được xử lý trong lab. Bản demo không có TLS, auth, production logging hay security hardening; chỉ chạy loopback cô lập.

## 37. Chạy hai phép thử GET có cùng TCP connect thành công

Trong terminal lab thứ nhất:

~~~bash
python3 slow_http_lab.py
~~~

Trong terminal lab thứ hai, với proxy bypass chỉ cho loopback:

~~~bash
# Fast control: TCP + HTTP 200 bình thường
curl --noproxy '*' --http1.1 -v \
  --connect-timeout 2 --max-time 3 \
  http://127.0.0.1:18080/fast

# Slow: handler đợi 8 giây, client deadline 3 giây
curl --noproxy '*' --http1.1 -v \
  --connect-timeout 2 --max-time 3 \
  http://127.0.0.1:18080/slow
~~~

Kết quả mong đợi:

| Kịch bản | TCP connection | Server handler | Client |
| --- | --- | --- | --- |
| /fast | Established nhanh | Đọc request, trả body ngay | HTTP 200 + body |
| /slow | Established nhanh | Bắt đầu, chờ 8 giây | Timeout sau gần 3 giây, chưa có response |
| /headers-first | Established nhanh | Trả headers rồi chờ body 8 giây | Có thể thấy HTTP 200, body chưa đủ trước deadline |

Đây là **kết quả dự kiến**, thay đổi theo OS scheduler, curl version và môi trường lab. Không chạy nhiều lượt stress hoặc bật server ra mọi interfaces; một request mỗi nhánh là đủ minh họa.

## 38. Capture loopback để chứng minh request đến TCP stack

Trong terminal lab có quyền capture, bắt **lưu lượng localhost port 18080** với số gói giới hạn:

~~~bash
sudo tcpdump -i lo -nn -tttt -s 256 -c 100 \
  'tcp and host 127.0.0.1 and port 18080'
~~~

Chạy **/fast** rồi **/slow** từ terminal thứ hai. Nếu muốn lưu PCAP để phân tích offline trong lab (thư mục đã được chuẩn bị):

~~~bash
sudo tcpdump -i lo -nn -s 256 -c 120 \
  -w /approved/lab/slow-http.pcap \
  'tcp and host 127.0.0.1 and port 18080'
~~~

**lo** trên Linux là loopback; Windows/macOS dùng capture interface và công cụ khác. Một số OS có TCP offload/cooked capture làm checksum/packet sizes trong PCAP khác kỳ vọng, nên **không chốt root cause từ một checksum bad**. Nếu PCAP thiếu gói, xem **capture loss, interface/namespace, BPF, snaplen và timestamps**.

Với **-s 256**, body/header dài có thể bị cắt; lab dùng payload nhỏ và HTTP plaintext nên dễ quan sát hơn. Trên HTTPS production, payload mã hóa không được giải thích như text HTTP.

## 39. Phân tích kết quả lab và câu trả lời đúng mức

Một chuỗi quan sát phù hợp:

~~~text
t0       C → S: SYN
t0+1ms   S → C: SYN,ACK
t0+1ms   C → S: ACK
t0+2ms   C → S: HTTP GET /slow
t0+3ms   S → C: ACK request bytes
t0+3s    Client logs operation timeout
t0+8s    Handler attempts response, connection may already be closed
~~~

**Suy luận có bằng chứng:** network TCP handshake hoàn tất, request bytes được server TCP stack ACK, backend app log ghi vào handler, handler cố tình sleep 8 giây và client deadline 3 giây. **Cơ chế trực tiếp của lab là handler xử lý chậm hơn client deadline**. Đây không phải bằng chứng TCP packet loss.

Nếu không thấy app log start hoặc PCAP không thấy GET, **không** được sao chép kết luận trên; kiểm tra actual server process, BPF, app request, HTTP proxy, socket state và capture drops. Khi /headers-first trả status sớm mà body thiếu, **phân biệt thời gian nhận headers với thời gian nhận đầy đủ body**.

## 40. Lab đối chứng: thay vị trí chờ, giữ TCP handshake

Các giả thuyết có thể tái hiện **theo thiết kế trong lab được cấp quyền** bằng cách thay chỗ tạo delay:

| Vị trí delay | TCP 3-way handshake | Dấu vết phân biệt |
| --- | --- | --- |
| Trong handler trước response | Thường OK | Server handler start, TTFB cao |
| Sau khi trả headers | OK | Client nhận status, body incomplete |
| Trước khi app accept/read | Có thể handshake OK | Accept/Recv-Q tăng, handler start chưa có |
| Trong proxy upstream queue | Client→proxy OK | Proxy pending cao, backend chưa thấy request |
| Trong DB connection pool | Client→backend OK | Handler span DB acquire wait cao |
| Ở TLS handshake | TCP OK | ClientHello/ServerHello/alert/timing khác |
| Ở chiều response network | TCP ban đầu OK | Server gửi data, client không nhận/ACK hoặc retrans |

Không tự gây **packet drop, firewall reject, stop threads hoặc kill containers production** để chứng minh một giả thuyết. Dùng test environment/traffic synthetic và thay **một biến một lần**; có phép đo trước, trong, sau và tiêu chí dừng.

## 41. Dùng các phép đo khác nhau trên cùng request

Một runbook thực tế nên ghép:

| Nguồn | Ví dụ bằng chứng | Suy ra ở mức nào |
| --- | --- | --- |
| Client exception | Read timeout at 30 s, R-042 | Client không hoàn tất request đúng hạn |
| curl timing | TCP 15 ms, TLS 40 ms, TTFB 30 s | Thời gian chờ sau TLS lớn, chưa biết chặng |
| PCAP client leg | 3-way handshake + request bytes + ACK | TCP peer đã ACK bytes |
| Proxy access log | Route matched, upstream_host backend-b | Proxy đã chọn đích |
| Proxy metrics | Upstream pending 0, TTFB 29 s | Ít nghi queue ở proxy, nhưng semantics cần xác minh |
| PCAP proxy→backend | Request bytes được ACK bởi backend | Bytes tới TCP stack backend |
| Backend request trace | Handler started R-042; DB wait 28 s | Nghi dependency nằm trên critical path |
| DB pool metrics | Active=max, pending spikes | Có bottleneck resource cần kiểm |
| Server response capture | Response phát trước/ sau client deadline | Phân biệt app stall với return path |

Quan trọng là **cùng request, cùng target/backend và cùng time window**. Nếu client R-042 đi backend-b nhưng backend trace đọc từ backend-a, kết luận “backend không thấy request” có thể sai. Với packet captures ở các hosts khác nhau, phải biết clock skew/timezone, sampling và packet drops; không trừ trực tiếp timestamps để suy one-way network delay nếu NTP chưa được chứng minh.

## 42. Đặt câu hỏi bác bỏ, không tìm dữ liệu chỉ để xác nhận giả thuyết

Một giả thuyết **“nghẽn mạng giữa proxy và backend”** dự đoán có thể thấy:

- TCP RTT/retrans/ACK delays tăng ở leg proxy→backend trong time window.
- Một capture thấy data gửi, capture bên kia không có hoặc có trễ không phù hợp.
- NIC/qdisc/CNI/route/firewall có dấu hiệu drop/queue.

**Bằng chứng phản bác mạnh:** cả hai điểm capture chứng minh request và response data đi đúng hạn trên leg đó, TCP ACK bình thường, trong khi application trace cho thấy handler chờ DB 20 giây trước khi tạo response. Khi ấy **đề xuất sửa NIC hay MTU không tương xứng**.

Ngược lại giả thuyết **“backend handler chậm”** bị yếu đi nếu backend **không nhận được bytes request** và proxy báo pending pool overflow. Cần thay đổi câu hỏi điều tra, không giữ giả thuyết cũ vì đã mất nhiều công thu log.

## 43. Mẫu phân rã thời gian cùng một operation

Với một request không retry và spans nối tiếp, có thể xây bảng:

~~~text
T0  client starts HTTP operation
T1  DNS complete
T2  TCP connect complete
T3  TLS established
T4  request fully sent (client-side)
T5  proxy forwards upstream (backend leg)
T6  backend handler starts
T7  dependency completes
T8  backend response starts
T9  proxy sends downstream response
T10 client has complete body
~~~

**Không mặc định các mốc này đều có**: streaming khiến request upload/handler/response overlap; HTTP2 multiplex làm timestamps trộn; retries có nhiều T5–T9; proxy buffering thay order. Với trace thực, so **critical path** cùng operation thay vì lấy các p99 aggregate rồi trừ.

| Khoảng | Câu hỏi chẩn đoán |
| --- | --- |
| T0→T2 | DNS, route/proxy choice, TCP connect |
| T2→T3 | TLS handshake, cert/SNI/ALPN |
| T3→T4 | Client scheduling, upload body, HTTP framing |
| T4→T5 | Proxy parse/route/pending/connection pool |
| T5→T6 | Backend TCP delivery, accept/parse/worker queue |
| T6→T8 | Handler, DB/GC/lock/external dependency |
| T8→T10 | Proxy/client receive, TCP response path, body streaming |

Với mốc đo ở **khác host**, các khoảng cross-host chịu clock skew. Thời gian nội bộ **cùng host/span** thường đáng tin hơn trong tính toán duration. Ghi rõ mỗi mốc có được **quan sát trực tiếp** hay chỉ **suy diễn**.

## 44. So sánh cohort khỏe và lỗi để loại trừ nhầm cấu hình

Trong incident chỉ một số clients hoặc Pods lỗi, chọn đối chứng:

~~~text
Failing:
  Source: zone-a
  TCP: Client→Ingress established 12 ms
  TLS: Finished 52 ms
  Proxy backend: backend-v2-pod-3
  App: no response in 15 s

Healthy:
  Source: zone-a
  TCP: Client→Ingress established 13 ms
  TLS: Finished 53 ms
  Proxy backend: backend-v1-pod-2
  App: response in 120 ms
~~~

Sự khác biệt **backend version/Pod** tạo giả thuyết đúng chỗ hơn “toàn bộ WAN chậm”, nhưng **chưa chứng minh code bug**: node Pod, CNI route, DB pool hoặc backend target policy cũng có thể khác.

Đối chứng có giá trị khi cùng **method/path, request body size, auth identity loại được phép, DNS/IP family, proxy path, region và tải tương tự**. Không sử dụng request synthetic GET /health để bác bỏ lỗi POST /orders có upload lớn hoặc transaction.

## 45. Tình huống A — TCP đến HTTPS thành công, TLS PKIX thất bại

**Bối cảnh:** Java client gọi HTTPS tới ingress. Client PCAP có SYN/SYN-ACK/ACK trong 5 ms, ClientHello và ServerHello. Java ném **SSLHandshakeException: PKIX path building failed**; HTTP backend access log không thấy request.

**Phân tích:** TCP established chỉ chứng minh leg client→ingress. Lỗi xảy ra khi **client TrustManager** xác minh certificate chain, **trước khi HTTP request có thể được giao**. Không thấy HTTP handler log là hợp lý.

**Cần chứng minh:** JVM nào, TLS provider, effective truststore/CA, SNI, certificate chain/expiry, actual endpoint IP và client TLS alert. Một browser khác thành công không chứng minh JVM dùng cùng truststore hoặc proxy.

**Không làm:** mở firewall TCP/443 rộng hơn, dùng trust-all manager, thêm tùy chọn insecure hoặc import leaf cert không được PKI phê duyệt. **Đúng hướng** là sửa CA/chain/truststore hoặc binding SNI/hostname theo chủ sở hữu bảo mật.

## 46. Tình huống B — TCP connection có sẵn nhưng client chưa gửi request

**Bối cảnh:** Java HTTP client pool có established socket. Người dùng gọi /checkout, timeout trong 2 giây; PCAP client→proxy trong cửa sổ ấy không có HTTP application bytes, proxy không có request ID. Client runtime logs cho thấy request chờ **HTTP connection pool / executor scheduling**.

**Giả thuyết mạnh:** request chưa được gửi lên TCP leg; lỗi nằm ở **client-side queue/pool/concurrency**, không phải backend không phản hồi. Tuy nhiên vì TLS mã hóa/HTTP2 multiplex, không có HTTP plaintext trong PCAP không đủ chứng minh; cần client metrics/trace.

**Đối chứng:** pool active/idle/pending/acquire latency, client event loop/worker queue, request ID emission và TCP send bytes. Nếu app chưa tạo request attempt, backend không thể log request đó.

**Không làm:** tăng server read timeout hoặc tắt TLS để thử; xử lý pool leak, scheduling và max streams/connections theo capacity.

## 47. Tình huống C — POST Content-Length chưa đủ, server đợi body

**Bối cảnh:** POST /upload có Content-Length **1.048.576 bytes**. Client chỉ phát **262.144 bytes** rồi không gửi tiếp vì upload producer blocked; server TCP ACK phần đã nhận. Không có server handler completion và client báo timeout.

**Cơ chế:** HTTP parser hoặc proxy buffering **chờ phần body còn thiếu**, dù TCP handshake và partial data ACK đều tốt. App code xử lý request business có thể **chưa bắt đầu**.

**Cần xem:** content framing (Content-Length/chunked), bytes client actually sent và bytes proxy forwarded, client upload/body producer, **Expect: 100-continue**, server parse/request body read logs.

**Đừng kết luận:** server database chậm khi bytes request chưa đủ, hoặc đổi TCP window scaling trước khi kiểm sender/client upload context.

## 48. Tình huống D — Ingress upstream pool đầy, backend chưa thấy request

**Bối cảnh:** Client→ingress TCP/TLS established trong 20 ms; ingress parse GET /orders, **upstream_rq_pending_active** cao và **pending overflow** tăng. Backend service đang nhàn, không có handler log tương ứng; proxy trả HTTP 503/504.

**Cơ chế ứng viên:** request bị giữ/từ chối trong **proxy connection/stream pool hoặc circuit breaker**, chưa được gửi tới backend. Chú ý upstream pool có thể đầy vì **backend xử lý chậm làm giữ connections**; cần xác định nguyên nhân gốc.

**Đối chứng:** pending time, active connections/streams, configured limits, selected upstream_host/cluster, backend admitted/inflight/completed request counts, retries và per-try timeout.

**Không làm:** tăng pool vô hạn trước khi kiểm backend capacity/HTTP2 stream limits; có thể tạo overload thứ cấp.

## 49. Tình huống E — TCP established nhưng accept queue chờ application

**Bối cảnh:** Một HTTP server trên Linux nhận connection bursts. Nhiều client ghi TCP connect success rồi không thấy HTTP response; **LISTEN Recv-Q** gần backlog limit, **ListenOverflows/ListenDrops** tăng; app accept loop có thời điểm bị block.

**Giải thích:** kernel có thể hoàn tất handshake và queue connection **trước khi process accept()**. Một số connections/requests chờ tới khi client deadline; có thể có variations theo OS/cookie policy.

**Đối chứng:** ss -lnt đúng port/namespace, accept rate/latency, SYN rate, process thread scheduling, kernel TCP counters, request logs bắt đầu sau accept. Đừng dựa trên ESTAB snapshot một mình để khẳng định handler được gọi.

**Không làm:** chỉ tăng somaxconn/threads khi workload có tài nguyên hậu kỳ bị nghẽn; xử lý accept loop và load shedding theo owner.

## 50. Tình huống F — Receiver ZeroWindow do backend không đọc socket

**Bối cảnh:** Proxy gửi POST body qua leg proxy→backend. Backend quảng bá **TCP Window=0**, proxy sender ngừng phát payload mới và gửi window probes; backend Recv-Q tăng, Java event loop blocked bởi I/O chậm. Không có NIC drops bất thường.

**Cơ chế ứng viên:** **application receive backpressure**, không phải network congestion trên đường. TCP flow control ngăn sender vượt receive buffer, trong khi HTTP request chưa được đọc đủ.

**Bằng chứng:** ai gửi window-zero ACK, window scaling negotiated, ZeroWindowProbe/WindowUpdate, recv queue, application thread/IO spans, proxy upstream write duration và response timeout.

**Không làm:** tăng link speed hoặc ép sender bỏ TCP flow control. Xử lý blocking read/worker scheduling và kiểm client timeout sau khi backend phục hồi.

## 51. Tình huống G — TCP handshake tốt nhưng request payload bị mất

**Bối cảnh:** Client→backend TCP handshake hoàn tất. Client gửi 16 KiB request body, **retransmission cùng byte ranges** tăng, rồi HTTP read timeout. Server capture phía nhận không có một số segments, backend không nhận đủ body.

**Giả thuyết:** data loss/queue drops trên forward path **sau TCP establishment**. Nhưng server ACK có thể bị mất trên đường về, hoặc capture đã drop packets/đọc sai do offload; không được dựa một heuristic retrans của Wireshark.

**Đối chứng:** **cùng TCP leg** ở hai điểm với SEQ/ACK/SACK, source/target NIC/qdisc counters, filter và capture dropped statistics, retrans timer, cwnd/rwnd, routes/firewalls.

**Không làm:** tăng HTTP timeout như biện pháp chữa triệt để hoặc sửa DB nếu app chưa nhận đủ request.

## 52. Tình huống H — Backend gửi response nhưng return path mất

**Bối cảnh:** Server backend handler hoàn thành 30 ms; PCAP backend thấy TCP response data được phát. Client PCAP không nhận response; client timeout 5 giây. Hai capture có clock được đối chiếu và cùng leg hoặc mapping proxy/NAT đã xác nhận.

**Cơ chế ứng viên:** response loss/ACL/return route/NAT translation, hoặc proxy buffering/drop giữa hai điểm quan sát. **Backend code không phải nghi phạm chính** nếu response đã xuất hiện tại điểm egress phù hợp.

**Đối chứng:** response SEQ và client ACK, server send-q/retrans, proxy upstream receive/downstream transmit, NAT state, effective return route, firewall/SG/NACL/CNI counters và capture loss.

**Không sửa:** restart JVM hoặc tăng database connection pool chỉ vì client không thấy response; định vị chặng response trước.

## 53. Tình huống I — Backend DB pool cạn, proxy là nạn nhân

**Bối cảnh:** Proxy chờ upstream headers 3 giây rồi trả 504. Backend trace cùng request ID thấy handler bắt đầu và chờ DB connection acquire **2,9 giây**; DB pool active=max và pending tăng, query thực thi 6 ms. TCP RTT proxy→backend ổn định 7 ms.

**Cơ chế trực tiếp:** request đang **chờ tài nguyên DB pool**, khiến handler chưa có kết quả và proxy deadline hết. Proxy pending có thể tăng thứ cấp vì các upstream connections bị giữ lâu.

**Cần đo:** DB pool acquire wait/timeout, transaction connection holding time, DB active sessions/locks, backend in-flight/threads, retry rate và số client operations thực.

**Không làm:** tăng proxy timeout và retry count tùy ý, vì có thể khuếch đại tải DB. Cần điều tra transaction lifecycle/pool sizing đúng owner và kiểm nghiệm cả p99 lẫn timeouts.

## 54. Tình huống J — JVM GC hoặc event-loop lag giữ response

**Bối cảnh:** Một backend Pod có Java GC stop-the-world pauses 800 ms, hoặc event loop blocked do filesystem call; TCP established, request được ACK, nhưng backend không phát response trong một số cửa sổ. p99/504 tăng đúng thời điểm pause.

**Cơ chế ứng viên:** app không được schedule/không xử lý kịp; có thể kết hợp queue buildup/retries làm lỗi lâu hơn pause. **CPU node trung bình thấp** không loại trừ một core event loop bão hòa hay cgroup CPU throttling.

**Bằng chứng:** Java GC/safepoint events hoặc event-loop lag có quyền, per-Pod CPU/throttling, thread/worker queue, request trace spans, proxy upstream timing và TCP recv/send queue.

**Không làm:** tắt GC, tăng heap hoặc restart toàn cụm khi chưa phân biệt memory pressure, blocking code và dependency.

## 55. Tình huống K — HTTP 200 headers trước, body bị treo

**Bối cảnh:** Client nhận status HTTP 200 trong 100 ms nhưng tải response 10 MiB dừng ở byte 4096; deadline 30 giây. Backend đã gửi headers, còn storage file reader chậm, hoặc client advertised receive window nhỏ/zero.

**Đừng mô tả:** “server không phản hồi” theo nghĩa tuyệt đối; **headers và một phần body đã đến**. Phải xác định missing **time to last byte**, biết streaming/Content-Length/chunk framing.

**Đối chứng:** server file read spans và write pacing, proxy upstream/downstream bytes, client TCP advertised rwnd, NIC retrans, content body length và client read loop. Nếu server TCP sends all bytes nhưng client không ACK, chuyển điều tra return path/receiver; nếu server chưa có bytes để gửi, nghi producer/storage.

**Không làm:** tăng DNS TTL hoặc thêm route TCP vì ban đầu TCP/TLS/HTTP đã thành công.

## 56. Tình huống L — HTTP/2 stream bị nghẽn trên TCP khỏe

**Bối cảnh:** Một proxy dùng HTTP/2 tới backend: chỉ **hai TCP connections ESTAB**, TCP RTT 5 ms, không retrans; nhưng **800 active streams**, 300 pending streams, max concurrent streams giới hạn. Một stream POST không nhận WINDOW_UPDATE phù hợp, gRPC deadline hết.

**Cơ chế ứng viên:** HTTP/2 **stream concurrency/flow-control/scheduling**, không chứng minh TCP path congestion. Một connection TCP có thể mang rất nhiều streams nên metrics số sockets thấp dễ đánh lừa.

**Cần đo:** HTTP2 SETTINGS, active/pending streams, connection/stream flow control windows, RST_STREAM/GOAWAY, gRPC deadlines, proxy queue và backend read behavior.

**Không sửa:** TCP socket backlog hoặc MTU trước khi phân biệt L7 stream flow control. Đo provider HTTP/2 logs thay vì trông đợi PCAP TLS mã hóa chứa plaintext frames.

## 57. Tình huống M — gRPC retries ăn hết deadline dù TCP nhanh

**Bối cảnh:** Client RPC deadline=15 giây. Proxy per-try timeout=5 giây, retry hai lần; cả ba upstream attempts đều TCP established nhanh nhưng backend response chậm. Client cuối cùng nhận **DEADLINE_EXCEEDED**, một số backend tasks tiếp tục chạy sau khi client hủy.

**Cơ chế:** total RPC budget bị tiêu hao bởi nhiều attempts, app work và queue; không phải 15 giây TCP connect timeout. **Retry amplification** có thể tạo tải thêm, giữ các backend requests lâu hơn và gây 503/504 thứ cấp.

**Cần đo:** logical operation ID vs attempts, retry policy, per-try timeout, backend execution/cancellation, grpc-status/trailers, HTTP/2 stream resets và idempotency. TCP established trên một attempt không chứng minh các attempts khác khỏe.

**Không làm:** tăng retries cho POST/payment không có idempotency hoặc nới deadline vô hạn; sửa bottleneck gốc và ngân sách retry.

## 58. Tình huống N — Idle TCP connection bị NAT/LB xóa state

**Bối cảnh:** Client HTTP connection pool giữ một socket TCP ESTAB trong 20 phút nhưng NAT/LB idle state đã hết hạn. Request đầu tiên sau idle bị RST hoặc timeout; request thứ hai mở connection mới thì thành công.

**Cơ chế ứng viên:** **stale pooled connection sau idle**. TCP 3-way handshake **đã thành công từ 20 phút trước**, không nhất thiết xuất hiện trong PCAP của request lỗi. Cần phân biệt app pool stale state với session TTL và actual data path.

**Đối chứng:** idle duration, NAT/LB session timeout/state logs, keepalive/pool eviction settings, TCP 5-tuple trước/sau, RST source/time và success của new connection.

**Không sửa:** chỉnh system-wide TCP keepalive hoặc flush conntrack tùy tiện; phối hợp pool idle eviction và NAT/proxy policy có approval.

## 59. Tình huống O — Service mesh sidecar không kết nối được upstream

**Bối cảnh:** Java app gọi localhost sidecar HTTP/TCP và kết nối hoàn tất. Sidecar trả 503 **no healthy upstream**, trong khi Java logs chỉ thấy “server available TCP”. Backend không có request.

**Cơ chế trực tiếp:** sidecar/ingress **không có eligible upstream endpoint** hoặc route/subset mTLS policy từ chối, nên không phải lỗi TCP handshake client→sidecar. Một chặng L7 khác hỏng dù local socket tốt.

**Cần đo:** Envoy response_code_details/flags, xDS/EndpointSlice readiness, Service DNS, subset labels, selected cluster, mTLS certificates/identity/authorization, sidecar→backend upstream connection.

**Không làm:** bỏ NetworkPolicy hoặc tắt service-mesh mTLS để “test”; cần sửa endpoint discovery/policy đúng owner.

## 60. Tình huống P — Backend chỉ lỗi khi một TLS terminator được chọn

**Bối cảnh:** Cùng FQDN HTTPS có hai ingress targets. Client TCP handshake tới cả hai thành công, nhưng một target có certificate SAN/SNI binding sai hoặc không hỗ trợ ALPN h2; request lúc thành công lúc thất bại trước HTTP/2 handling.

**Cơ chế ứng viên:** **TLS termination config drift** chứ không phải TCP connectivity. Nhìn mỗi TCP SYN/ACK không phân biệt hai targets.

**Đối chứng:** backend/VIP actual IP, SNI/ALPN offers/selection, peer certificate chain/hostname verification, ingress per-target logs và rollout/cert rotation history. Với TLS 1.3, PCAP không luôn chứa certificate plaintext.

**Không làm:** disable hostname verification hoặc bật cipher yếu; sửa configuration/certificate tại target có vấn đề và nghiệm thu new TLS connections.

## 61. Tình huống Q — IPv4 và IPv6 bắt tay khác nhau

**Bối cảnh:** FQDN có A và AAAA. Với IPv4, HTTP complete; với IPv6, TCP 3-way handshake tới LB vẫn hoàn tất nhưng backend route hoặc TLS/SNI target của IPv6 không cấu hình đúng, request bị timeout.

**Giả thuyết:** dual-stack endpoint mapping/return routing/IPv6 firewall/PMTU hoặc backend selection khác. **TCP established của IPv6 trên LB không chứng minh backend đã nhận request**.

**Đối chứng:** actual family/IP chosen bởi app, IPv4/IPv6 per-leg captures, DNS cache, LB listener/route/target group, ICMPv6 Packet Too Big và HTTP status. Không chỉ đo IPv4 rồi kết luận service khỏe.

**Không làm:** tắt IPv6 toàn node, xóa AAAA hoặc thay default route để che lỗi; sửa đúng dual-stack design.

## 62. Tình huống R — Deadlock ứng dụng sau khi request bytes được ACK

**Bối cảnh:** Proxy→backend TCP established, backend ACK đầy đủ một GET nhỏ, **handler log bắt đầu** nhưng không có response. Thread dump có hai threads đang chờ locks theo vòng; app metrics cho thấy active requests tăng, CPU thấp và DB pool khỏe.

**Cơ chế ứng viên:** **application deadlock/lock contention**, không phải packet loss hay backend chưa accept. TCP stack không biết gì về lock giữa hai threads.

**Đối chứng:** thread dumps có quyền ở đúng thời gian, lock graph/blocked durations, handler request ID, proxy timeout, absence of NIC retrans, healthy control request đến Pod khác. Một snapshot thread dump có thể chỉ là chờ bình thường; tìm **thay đổi qua thời gian/consistent deadlock evidence**.

**Không làm:** mở firewall, tăng MTU hoặc reboot toàn cluster trước khi giữ chẩn đoán/được phê duyệt. Sửa lock ordering/concurrency hoặc rollback version gây lỗi, có kiểm định regression.

## 63. Cây quyết định: TCP bắt tay tốt, bước nào dừng?

~~~mermaid
flowchart TD
    A["Client timeout / không nhận response"] --> B["Ghi request ID, t0, exception, đúng IP/proxy"]
    B --> C{"TCP handshake trên leg thực đã chứng minh?"}
    C -->|Chưa| D["DNS, route, SYN/SYN-ACK, NAT, capture quality"]
    C -->|Có| E{"HTTPS: TLS hoàn tất và peer verified?"}
    E -->|Không| F["ClientHello/ServerHello, PKIX/SNI/ALPN, mTLS"]
    E -->|Có hoặc HTTP plaintext| G{"Client đã gửi request bytes đầy đủ?"}
    G -->|Không| H["Client queue/pool, upload body, Expect 100, HTTP2 streams"]
    G -->|Có| I{"Proxy có forward upstream attempt?"}
    I -->|Không| J["Proxy pending, route, no healthy backend, local reply"]
    I -->|Có| K{"Backend nhận và đọc request?"}
    K -->|Không| L["TCP data/ACK, accept queue, Recv-Q, window, CNI"]
    K -->|Có| M{"Backend handler tạo/gửi response?"}
    M -->|Không| N["Worker/event loop, DB pool, GC, lock, dependency"]
    M -->|Có| O{"Client nhận đủ response?"}
    O -->|Không| P["Reverse route, NAT, proxy buffering, response TCP rwnd"]
    O -->|Có| Q["HTTP/gRPC status, body framing, business outcome"]
    D --> R["Đối chiếu hai điểm + counters cùng time window"]
    F --> R
    H --> R
    J --> R
    L --> R
    N --> R
    P --> R
    Q --> R
    R --> S["Cơ chế đã chứng minh / gap / owner / rollback"]
~~~

Nhánh **TCP handshake OK** có thể nằm ở **front-facing load balancer**, trong khi backend leg chưa từng thiết lập TCP. Cây phải được áp cho **đúng leg**. Khi không có log từ một lớp, đó có thể là **logging gap/sampling**, không phải bằng chứng lưu lượng không tồn tại.

## 64. Runbook thực hành 24 bước, từ client tới database

1. **Ghi user-visible symptom**: timeout trước headers, chờ body, HTTP 503/504, reset, gRPC deadline hay application error.
2. **Ghi request t0/t_end và configured deadline**, method/path, request/response size, user cohort, DNS IP family và request ID.
3. **Chọn control case** gần tương đương: cùng source, FQDN/actual IP, proxy, route, auth scope và request size.
4. **Vẽ topology thực**: DNS, client, VIP/LB, proxy/sidecar, backend, DB/remote service và return path.
5. **Xác định actual client socket destination**: trực tiếp origin, HTTP proxy hay sidecar.
6. **Kiểm DNS và route** theo source namespace/host; ghi A/AAAA, cache/proxy resolver khác nếu có.
7. **Kiểm TCP connect bằng công cụ phù hợp**: ss/Test-NetConnection và PCAP với SYN/SYN-ACK/ACK nếu là new connection.
8. **Ghi connection reuse**: request này có SYN mới hay dùng HTTP/1.1 keep-alive/HTTP2?
9. **Nếu HTTPS, kiểm TLS**: ClientHello/ServerHello, SNI, certificate, ALPN, mTLS và alert.
10. **Đo curl stage timings**: DNS/connect/TLS/TTFB/total là mốc tích lũy; ghi proxy, redirect, pooling và tool version.
11. **Chứng minh client đã gửi request**: app log/HTTP tracing và TCP/TLS record timing; không coi ACK là handler execution.
12. **Với POST/streaming**, kiểm Content-Length/Transfer-Encoding, bytes sent, Expect:100-continue, per-stream flow control.
13. **Đọc proxy response origin**: local 503/504 hay backend status, selected upstream_host, route, retry attempt index.
14. **Đọc proxy pool metrics**: connection/stream concurrency, pending/overflow, upstream connect timeout, response timeout và retry budget.
15. **Chọn đúng TCP leg proxy→backend**: 5-tuple trước/sau NAT, Pod/node, CNI interface; chụp gói giới hạn nếu cần.
16. **Đọc SEQ/ACK/SACK và TCP states**: retrans/RTO, cwnd/rwnd, ZeroWindow, send-q/recv-q; xem capture drop/clock skew.
17. **Kiểm backend listener/accept**: port/listen, LISTEN Recv-Q, ListenDrops/Overflows, process CPU và accept latency.
18. **Chứng minh backend app đọc request**: handler start/request ID, HTTP parser/body completeness, queue wait và event-loop lag.
19. **Đọc backend worker limits**: threads/active, queue/inflight, CPU theo core/cgroup throttling, lock contention và GC.
20. **Đọc dependency spans**: DB acquire vs query, cache, disk IO, remote HTTP/gRPC, DNS và service discovery.
21. **Nếu backend trả response, so response tại các hops**: backend TCP egress, proxy upstream receive, proxy downstream send, client receive và body completeness.
22. **So cùng time window/cohort**: client outcomes, proxy attempts, backend completions, retries, TCP counters, latency histograms có denominator rõ.
23. **Viết kết luận có chứng cứ và phản chứng**: phân biệt trực tiếp mechanism, nguyên nhân gốc, yếu tố khuếch đại, gaps và giới hạn.
24. **Đề xuất mitigation có approval/rollback**, nghiệm thu đúng request từ source lỗi; sau đó dừng debug/capture, bảo vệ/xóa dữ liệu theo chính sách.

**Không phải bước nào cũng cần làm**: nếu chứng minh request không ra khỏi client pool, dừng nhánh network/server và điều tra client; nếu TLS PKIX failed, không cần tăng capture full payload. Một runbook tốt **tối thiểu hóa phép đo gây ảnh hưởng** đồng thời đủ chứng minh cơ chế.

## 65. Ma trận chứng cứ: đâu là vị trí chờ?

| Quan sát cùng request | Ứng viên chính | Dữ liệu phản bác cần tìm |
| --- | --- | --- |
| TCP established, TLS ClientHello rồi alert | TLS negotiation/trust/identity | TLS logs/proxy cert/SNI, không phải DB |
| Client pool pending, không new attempt | Client-side connection/stream queue | Pool acquire metrics, app logs |
| Partial POST body ACKed, còn thiếu bytes | Upload/frame/body producer/flow control | Actual body length, Expect/100, proxy buffering |
| Proxy pending cao, backend chưa thấy request | Proxy pool/route/endpoint | Backend capacity, upstream attempts, local reply |
| LISTEN accept queue cao | Server accept/scheduling | app accept loop, connection churn, SYN counters |
| Backend Recv-Q cao, rwnd zero | Server không đọc socket | Event loop/worker/IO; direction flow control |
| TCP retrans sau handshake | Loss/delay/reorder/ACK path | Hai điểm packet captures, offload, drop stats |
| Backend handler DB acquire wait cao | DB pool/transaction holding | DB active/pending, query vs acquire timing |
| GC pause trùng p99 | JVM scheduling | GC and worker traces, queue wait |
| Backend gửi response, proxy không nhận | Return path, proxy transport, capture gap | Response SEQ/ACK tại cả hai phía |
| Proxy nhận response, client body dừng | Downstream transfer/client flow control | Client rwnd, proxy buffering, body length |
| TCP bình thường, gRPC deadline | L7 RPC/stream/queue/backend | HTTP2 ALPN/stream status, RPC spans |

**Một metric không đồng nghĩa nguyên nhân**. Ví dụ proxy pending tăng có thể do pool limit nhỏ **hoặc** backend DB chậm giữ active connections; cần đo **thời điểm nào tăng trước và limit ở đâu**. Tương tự một server có NIC drop=0 vẫn có thể có CNI/policy drops ở namespace khác.

## 66. Những ngộ nhận làm chẩn đoán lệch tầng

| Kết luận vội | Điều cần phân biệt |
| --- | --- |
| “TCP port open nghĩa HTTP endpoint khỏe.” | TCP connect không xác minh TLS/HTTP/handler |
| “SYN/SYN-ACK/ACK chứng minh app accept và read.” | Kernel handshake khác application accept/read |
| “ACK request nghĩa server đã xử lý xong.” | ACK chỉ xác nhận TCP byte sequence |
| “PSH nghĩa ứng dụng phải đọc ngay.” | TCP PSH không tạo bảo đảm application callback |
| “ss ESTAB nghĩa một request mới được gửi.” | Connection pooling/HTTP2 reuse |
| “Không có SYN gần timeout nghĩa client chưa kết nối.” | Reused TCP connection có SYN trước đó |
| “Client got HTTP 504 nghĩa không ai phản hồi.” | Proxy đã trả HTTP response |
| “HTTP 200 headers nghĩa body hoàn tất.” | Body streaming/framing còn có thể stall |
| “read timeout nghĩa firewall chặn TCP connect.” | Có thể chờ TLS/headers/body sau TCP |
| “TLS ClientHello trong PCAP nghĩa server verified.” | Có thể còn ServerHello/cert/alerts |
| “Browser vào HTTPS được nên JVM chắc trust CA.” | Truststore/providers/proxy/SNI khác |
| “Lệnh curl -k thành công là chứng cứ sửa được TLS.” | Nó bỏ validation, thay test security semantics |
| “HTTP/2 có hai TCP sockets tức server nhàn.” | Nhiều streams trên một connection |
| “TCP ZeroWindow nghĩa mạng mất gói.” | Receiver app không drain socket |
| “Wireshark retransmission cho biết router nào drop.” | Annotation heuristic; cần hai captures |
| “Server write() thành công nghĩa client đã nhận.” | Bytes có thể còn trong kernel/proxy/NAT |
| “CPU node 40% nghĩa backend không nghẽn.” | Single core, cgroup throttling, thread/DB queue |
| “DB query 10 ms nghĩa DB không liên quan.” | Acquire wait/locks/transaction holding time |
| “Proxy pending cao chắc do proxy cấu hình sai.” | Backend chậm có thể giữ connections |
| “HTTP retry là TCP retrans.” | Retry request vs retrans TCP segment |
| “p99 client trừ p99 backend là network p99.” | Quantiles không cộng/trừ như cùng request |
| “Không thấy backend log là không có TCP packet.” | Request có thể dừng ở proxy, logging sampled |
| “Một PCAP im lặng chứng minh không có data.” | Filter/namespace/snaplen/capture drops/clock |
| “Với HTTPS phải thu full payload mới chẩn đoán được.” | Metadata + endpoint traces/logs thường đủ |
| “Nới timeout chắc chữa được.” | Có thể chỉ che queue và tăng resource hold time |
| “Tắt mTLS/EDR/firewall là phép thử vô hại.” | Security bypass và blast radius lớn |
| “Một GET /health 200 đủ chứng minh POST thật khỏe.” | Auth/body/dependency khác |
| “Tăng retries giúp giảm lỗi mà không có mặt trái.” | Retry amplification/duplicate side effects |

## 67. Mẫu báo cáo điều tra: phân biệt observed, inferred, unknown

~~~text
Incident ID / UTC window / analyst / approved scope:
Application, environment, method/path, request ID:
User symptom: timeout before headers / partial body / HTTP error:
Client cohort/source IP:port, app/runtime/version:
Hostname, actual DNS A/AAAA, IPv4/IPv6 and SNI:
Explicit proxy/PAC/sidecar, actual TCP destination:
TCP leg A client→proxy: 5-tuple, SYN/ACK, state:
TCP leg B proxy→backend: 5-tuple, NAT translation:
TCP leg C backend→dependency, if relevant:
Client timing DNS/connect/TLS/TTFB/total and tool version:
TLS established? Cert/hostname/ALPN/mTLS status:
HTTP framing/body size/request fully sent?
HTTP/2 stream/connection flow control and gRPC status:
Proxy listener, route, selected upstream_host, attempt:
Proxy local reply? HTTP 503/504 origin and reason:
Proxy pending/active/overflow/connect/response timings:
Backend LISTEN/accept queue/Recv-Q/Send-Q:
Backend handler-started? Matching request ID, trace ID:
Worker/event-loop/CPU per core/GC/locks:
DB connection acquire/query durations and pool occupancy:
External dependency/IO and critical path spans:
Server response write event and packet evidence:
Response path proxy→client: ACK/retrans/rwnd/reset:
Packet capture interface/filter/snaplen/clock/dropped:
Relevant firewall/NAT/route/CNI counters and state:
Healthy cohort comparison and changed variables:
What was observed directly at each hop?
What hypotheses remain inferred or unobserved?
Direct mechanism, possible root cause and amplification:
Minimal approved remediation / rollback / owner:
Post-change same-cohort request result and SLO:
Security: no trust bypass, capture/log retention and redaction:
~~~

### Mẫu kết luận chưa đủ chứng cứ

> “Client→ingress TCP 3-way handshake hoàn tất và TLS 1.3 established, nhưng client không nhận HTTP response trước deadline 10 giây. Proxy access log đã ghi upstream_host backend-b; hiện chưa có proxy→backend packet capture, backend handler trace hoặc response origin. **Chưa đủ cơ sở quy lỗi packet loss hay application deadlock**. Cần xác định proxy upstream attempt có được gửi, backend có đọc request và có tạo response trong cùng request ID.”

### Mẫu kết luận application không hoàn thành handler

> “Ở request R-042, proxy→backend TCP established, server ACK đầy đủ request bytes và backend handler start cùng request ID. Application trace cho thấy 9,1 giây chờ DB connection acquire, trong khi TCP RTT ổn định và chưa thấy retrans bất thường tại các điểm capture đã kiểm. Proxy upstream response deadline 10 giây bị vượt và proxy trả HTTP 504. **Cơ chế trực tiếp là backend DB-pool wait**, không phải TCP connect failure. Root cause của việc giữ DB connections còn cần điều tra.”

### Mẫu kết luận response bị gián đoạn sau backend

> “Backend handler hoàn thành và PCAP tại backend có response bytes outbound; proxy capture upstream không thấy các bytes đó, dù filter/clock/loss đã được kiểm tra trong phạm vi quan sát. **Bất thường được khoanh giữa backend egress và proxy upstream ingress**. Chưa thể kết luận firewall/routing chính xác ở hop nào khi thiếu intermediate counters; cần đối chiếu ACL/return route/NAT và capture bổ sung có phê duyệt.”

## 68. Khắc phục đúng tầng và nghiệm thu không chuyển nghẽn

| Cơ chế có bằng chứng | Hướng xử lý theo owner | Điều tránh |
| --- | --- | --- |
| TLS PKIX/SNI/mTLS fail | Sửa chain, truststore, certificate binding/identity | Trust-all, insecure TLS, bỏ mTLS |
| Client không gửi request | Sửa client pool/executor/queueing | Chỉ restart backend |
| HTTP body thiếu | Sửa upload producer/framing/proxy buffering | Giảm timeout để che bug |
| Proxy pending/overflow | Đánh giá pool/streams/retry/concurrency limits | Pool unlimited khi backend quá tải |
| Backend accept queue | Sửa accept loop, scheduling/connection churn, backlog sau đo | Tăng mọi TCP sysctl mù quáng |
| Server ZeroWindow | Sửa application reading/worker/IO | Mua thêm bandwidth |
| TCP data/ACK loss | Sửa path/NIC/qdisc/ACL theo capture hai phía | Kết luận từ một Wireshark heuristic |
| Return path/NAT state | Sửa exact route/ACL/state mapping | Mở Any/Any, flush conntrack |
| DB pool acquisition wait | Sửa transaction lifecycle/pool/DB limits | Tăng thread/retry để dồn tải |
| GC/event loop/locks | Profile/tối ưu code/runtime theo bằng chứng | Disable GC, restart toàn fleet |
| HTTP/2 stream flow control | Sửa stream concurrency/consumer pacing | Chỉnh TCP congestion control trước |
| gRPC deadline/retry amplification | Sửa critical path/retry budget/idempotency | Tăng retries vô giới hạn |
| Downstream body slow | Sửa streaming/backpressure/client read | Nói backend chưa từng phản hồi |
| Stale pooled connection | Sửa pool idle eviction/keepalive và NAT policy | Vô hiệu stateful firewall |
| Sidecar no healthy upstream | Sửa endpoint discovery/health/policy | Tắt NetworkPolicy/service mesh |

### Nghiệm thu sau khi sửa

1. **Đúng cohort từng lỗi** gọi lại đúng method/path, body size, auth scope, FQDN/proxy/TLS và IP family.
2. Quan sát **request bytes đã gửi/đọc, handler completed và body tới client**, không chỉ TCP SYN/ACK.
3. So **client error/timeout rate, p95/p99 latency, TTFB và total duration** với baseline đúng mẫu số.
4. Xác nhận **proxy pending/retries** không tăng lên để che lỗi, backend admission/DB pool/GC vẫn ổn.
5. Đọc **TCP RTT/retrans/window, NIC/qdisc** theo cùng window nếu đã sửa network.
6. Kiểm tra **IPv4/IPv6, backend versions, requests payload lớn, connection reuse và failover** khi liên quan.
7. Đảm bảo **TLS hostname/cert/mTLS, segmentation, firewall và audit logs** không bị bypass.
8. Có **rollback plan và owner** nếu tỷ lệ lỗi tăng hoặc bottleneck chuyển sang DB/CPU/proxy khác.
9. Dừng debug/capture synthetic, xóa hoặc hạn chế giữ PCAP/raw logs theo policy.
10. Cập nhật incident report: observed mechanism, root cause nếu được chứng minh và các giả thuyết còn UNKNOWN.

## 69. Bài tự luyện và gợi ý đáp án

### Bài 1 — TCP thành công đã đủ chưa?

Wireshark thấy SYN, SYN/ACK, ACK giữa client và ingress :443, tất cả trong 10 ms. Client vẫn đọc timeout sau 15 giây. Bạn được kết luận chắc điều gì?

**Gợi ý:** chỉ **TCP 3-way handshake trên leg client→ingress hoàn tất**. Chưa chứng minh TLS, HTTP, proxy upstream, backend hay response path. Bước kế là tìm ClientHello/TLS/HTTP request milestone.

### Bài 2 — HTTP 504 có phải không có phản hồi?

Client nhận HTTP 504 sau 10 giây. Vì sao nói “không có HTTP response” là thiếu chính xác?

**Gợi ý:** **504 chính là HTTP response** từ một gateway/proxy hoặc backend; cần xác định **response origin** và upstream timeout/cause, không đánh đồng với TCP connect failure.

### Bài 3 — ACK request payload

PCAP ghi client payload seq=1001 len=70; server ACK=1071. Điều này có chứng minh handler /orders đã hoàn tất không?

**Gợi ý:** không. TCP stack đã **ACK bytes tới sequence 1071**, app có thể chưa accept/read/parse/handle. Cần server request ID/handler logs.

### Bài 4 — curl timing là tích lũy

Một curl HTTPS direct không reuse báo dns=0.02, tcp=0.05, tls=0.15, ttfb=2.15, total=2.20 giây. Ước lượng phần chờ sau TLS đến first byte?

**Gợi ý:** **2.15 − 0.15 = 2.00 giây**. Không cộng 0.02+0.05+0.15+2.15, vì các mốc curl tích lũy và còn caveats về proxy/redirect.

### Bài 5 — Connect success vs TLS failed

Test-NetConnection :443 thành công, nhưng Java ném PKIX path building failed. Có phù hợp kết quả không?

**Gợi ý:** phù hợp. **TCP connect OK**; **TLS trust validation failed** sau đó. Đo CA chain/truststore/JDK/SNI, không mở firewall rộng hơn.

### Bài 6 — Không có SYN cho request mới

Một HTTP/2 client nhận deadline exceeded cho request lúc 10:02, nhưng PCAP không có SYN gần thời điểm ấy. Có chứng minh client không kết nối không?

**Gợi ý:** không. **HTTP/2 multiplex trên TCP/TLS connection mở từ trước**; xem connection reuse/stream ID, application request events và session timestamps.

### Bài 7 — Client vẫn chờ gửi POST body

Headers Content-Length=8192 đã được ACK nhưng chỉ 4096 body bytes thực được gửi; server không trả response. Nghi lớp nào trước?

**Gợi ý:** **HTTP request body producer/framing/Expect 100/proxy buffering/TCP flow control**. Server có thể đang chờ body đầy đủ, chưa có business handler outcome.

### Bài 8 — Expect:100-continue

Client gửi Expect: 100-continue, sau đó không có request body; proxy response/log cho thấy 417 hoặc request chờ. Nên điều tra gì?

**Gợi ý:** semantics của **100 Continue, proxy/server handling, client wait timer, final status**; không quy TCP handshake hay DB khi chưa có body.

### Bài 9 — Proxy và backend là hai TCP legs

Client:53120→ingress:443 thành công; ingress:43188→backend:8080 vẫn SYN-SENT. Bạn được phép gọi “backend application không xử lý kịp” không?

**Gợi ý:** chưa. **Upstream TCP connect chưa hoàn tất**, backend có thể chưa nhận request. Đo route/ACL/SYN/ACK/return path và proxy connect timeout.

### Bài 10 — Proxy pending và backend throughput

Ingress pending requests tăng mạnh, backend handlers chỉ mất 20 ms và CPU/DB nhàn. Có thể đã nghẽn ở đâu?

**Gợi ý:** **proxy upstream pool/concurrency/stream limit hoặc routing** là ứng viên; so pending/overflow/active/endpoint count và admission. Không tăng limit vô hạn.

### Bài 11 — Accept queue nhưng TCP OK

Server LISTEN Recv-Q gần Send-Q, ListenOverflows tăng, client TCP connect nhiều lần thành công nhưng app không log handler. Có thể nghĩ đến cơ chế gì?

**Gợi ý:** **accept queue/app accept loop** chờ hoặc tràn. Đo port, SYN rate, accept rate/latency và worker scheduling, không nhầm SYN backlog với accept queue.

### Bài 12 — TCP ZeroWindow

Backend phát ACK Window=0 trong khi Recv-Q tăng và event loop blocked; proxy không gửi tiếp POST. Nghẽn do TCP congestion trên WAN đã được chứng minh chưa?

**Gợi ý:** chưa; **receiver flow control** vì backend không drain socket là ứng viên mạnh. Xác nhận window scaling/ZeroWindowProbes, app read/worker/IO và chiều window.

### Bài 13 — TCP retrans sau handshake

Client đã kết nối, gửi request bytes và retransmit, server PCAP thấy data đầu tiên và ACK nhưng client không thấy ACK. Bạn nghi chiều nào và có thể kết luận chắc chưa?

**Gợi ý:** nghi **ACK return path hoặc capture gap**, cần hai captures cùng leg, NAT mapping, clock/capture drops và TCP seq/ack; không quy packet data mất ở forward path chỉ từ client retrans.

### Bài 14 — Backend write() thành công

Application log ghi write response thành công, client chưa nhận body. Có thể khẳng định response đã ra khỏi NIC server không?

**Gợi ý:** không. write() có thể chỉ chuyển bytes vào kernel buffer; kiểm **server send-q/bytes_acked, packet egress, proxy receive/downstream send và client rwnd/ACK**.

### Bài 15 — Database connection pool

Backend handler start đúng request ID, DB acquire wait=2,8 giây, query duration=10 ms, proxy upstream deadline=3 giây. Cơ chế trực tiếp hợp lý?

**Gợi ý:** **backend chờ DB pool** gần hết deadline, không phải query execution 2,8 giây. Đo connection holding/pending/max và cách proxy có timeout/cancellation.

### Bài 16 — GC pause và app timeout

Một JVM có GC pause 700 ms đúng khi response chậm. Có đủ kết luận GC là nguyên nhân của một 30-second read timeout không?

**Gợi ý:** chưa. Có thể **GC khởi phát queue/retry backlog**, nhưng phải đo worker queue, retries, request trace và timeline; 700 ms không trực tiếp giải thích 30 giây.

### Bài 17 — HTTP 200 nhưng body chưa hoàn tất

Response headers HTTP 200 nhận sau 80 ms, Content-Length=5 MiB, mới tải 1 KiB rồi đứng 10 giây. Nên đo hai mốc nào?

**Gợi ý:** **time to first byte** và **time to last byte/body completion**; so server producer, proxy buffering, client receive TCP window, bytes sent/ACK và disk/IO.

### Bài 18 — HTTP/2 flow control so với TCP

TCP connection healthy, TCP advertised window vẫn mở, nhưng HTTP/2 stream chờ WINDOW_UPDATE. Có thể dùng tăng TCP socket recv buffer làm giải pháp chắc chắn không?

**Gợi ý:** không. **HTTP/2 flow control** độc lập ở stream/connection; điều tra consumer read/pacing, max concurrent streams và endpoint logs.

### Bài 19 — gRPC deadline

Một RPC có total deadline 15 giây và 3 attempts mỗi attempt tối đa 5 giây. TCP connect của từng attempt 10 ms. Root cause là TCP slow connect không?

**Gợi ý:** chưa, vì total deadline bị **attempt processing/queue/retries** tiêu hao. Đo per-attempt upstream latency và backend work, grpc-status/trailers.

### Bài 20 — Stale connection sau idle

Lần request đầu sau 20 phút idle thường timeout; request thứ hai trên connection mới nhanh. TCP handshake thành công 20 phút trước đã chứng minh idle connection còn state ở NAT không?

**Gợi ý:** không. NAT/LB có thể **expire idle mapping**; xem pool idle age, TCP RST/retrans, NAT timeouts và keepalive/eviction policy.

### Bài 21 — No Healthy Upstream

Java app có TCP connection tới local sidecar; Envoy trả 503 No Healthy Upstream, backend không có request. Lớp nào cần điều tra?

**Gợi ý:** **sidecar cluster endpoint discovery/health/route/subset policy**, không phải Java TCP connect. Đọc xDS/EndpointSlice, response_code_details và upstream attempts.

### Bài 22 — TLS terminator không đồng bộ

Hai ingress IP đều TCP handshake tốt, nhưng chỉ một có certificate SAN phù hợp và ALPN h2. Lỗi intermittent nên đo gì?

**Gợi ý:** actual selected IP/terminator, TLS SNI/ALPN/certificate verification theo từng target, server logs và cert deployment; không disable validation.

### Bài 23 — IPv6 TCP vẫn OK

IPv4 HTTP tốt; IPv6 TCP handshake tới VIP OK nhưng request timeout vì backend IPv6 route khác. Có cần xem địa chỉ IP family và backend route riêng không?

**Gợi ý:** có. **VIP TCP established không chứng minh IPv6 backend leg khỏe**; so LB mapping, return route, ICMPv6 PTB và upstream target.

### Bài 24 — Thực hành /slow

Trong localhost lab, curl --max-time 3 gọi **/slow**, handler sleep 8 giây. Client read timeout dù TCP established. Viết một câu cơ chế trực tiếp.

**Gợi ý:** “TCP handshake và request delivery thành công trong lab; **handler chờ 8 giây vượt deadline 3 giây**, nên client hủy trước khi response được tạo.” Không gán nguyên nhân cho packet loss.

### Bài 25 — Thực hành /headers-first

Client thấy HTTP 200 status nhưng curl vẫn báo timeout khi tải body. Điều này bác bỏ nhận định nào?

**Gợi ý:** bác bỏ “server không trả một byte nào”. **Headers đã tới**, vấn đề là **body completion**; so Content-Length, timing và producer/read behavior.

### Bài 26 — Đối chiếu hai TCP legs

Client→proxy retrans rate 0, proxy→backend retrans rate cao, proxy 504. Bạn nên chẩn đoán mạng ở leg nào trước?

**Gợi ý:** **proxy→backend** (hoặc ACK return của leg này) là điểm nghi vấn. Hai legs có TCP seq, RTT và policies khác; cần ghép đúng 5-tuple và capture hai phía.

### Bài 27 — Không lấy hiệu số p99

Client p99=3,0 s, backend p99=2,0 s, proxy p99=2,5 s. Có thể tính p99 network=3−2−2,5 không?

**Gợi ý:** không. Percentiles có thể thuộc requests khác nhau, retries, overlap và denominator khác. Dùng **critical path cùng trace/request ID** và histograms đúng cohort.

### Bài 28 — Viết kết luận đúng mức

Client báo timeout 10 giây; PCAP front-end có TCP handshake và TLS ClientHello, server-side/backend traces chưa có; proxy metrics pending không rõ; captures chưa ghi dropped counters. Hãy viết kết luận thận trọng.

**Gợi ý:** “Đã quan sát TCP handshake front-end và ClientHello, nhưng **chưa chứng minh TLS Finished, HTTP request được forward hoặc backend handler start**. Chưa đủ căn cứ quy lỗi network loss hay app deadlock. Cần xác định ServerHello/TLS alert, proxy route/pending và upstream leg/handler evidence, đồng thời kiểm capture quality trước khi thay cấu hình.”

## 70. Ghi nhớ

**SYN → SYN/ACK → ACK là khởi đầu của TCP connection, không phải câu trả lời cho câu hỏi ứng dụng đã xử lý hay chưa.** Bắt đầu chẩn đoán từ **actual peer IP/proxy**, đánh dấu **TCP connect → TLS handshake → HTTP request sent/parsed → proxy upstream forwarded → backend accept/read/handler → dependency completed → response produced → client received full body**. Đọc mốc cuối được **quan sát trực tiếp** và xác định mốc nào còn UNKNOWN.

**ACK request bytes không chứng minh handler đã đọc**, TCP ESTAB không đồng nghĩa accept đã xong, TLS Finished không đồng nghĩa gRPC success, HTTP 200 headers không chứng minh body hoàn tất. Một logical request có thể có nhiều TCP legs, nhiều HTTP/2 streams và nhiều retries. Dùng **TCP SEQ/ACK trên cùng leg, request ID/trace ID xuyên proxy và timestamps/latency đúng semantics**, đối chiếu với **NIC/TCP counters, proxy pool, backend queue, GC, DB pool, dependencies và response return path**. Một PCAP trống có thể do BPF, snaplen, capture drops, offload hoặc điểm thu sai; một error code có thể do proxy trả.

**Thực hành phân tầng** bằng một lab localhost an toàn giúp thấy rõ cùng TCP handshake nhưng handler nhanh, chậm hoặc chỉ gửi headers. Trong production, không thay firewall, TLS trust, MTU, TCP buffers, retries, DB pool hoặc process availability theo phỏng đoán. Chỉ đề xuất **can thiệp tối thiểu, có chủ sở hữu, phê duyệt, rollback và kiểm nghiệm đúng cohort từng lỗi**, sau đó bảo vệ và xóa log/PCAP đúng chính sách. **Bước ghi tài liệu và xác minh tệp hoàn thành tại STEP_4; kiểm tra học thuật chuyên sâu dành cho STEP_6.**
