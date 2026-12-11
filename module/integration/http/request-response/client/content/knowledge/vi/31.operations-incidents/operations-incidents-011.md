# Dùng curl, log có kiểm soát và số đo mạng để khoanh vùng giai đoạn lỗi

Khi HTTP client trả timeout, câu hỏi `Upstream có chậm không?` quá rộng để xử lý sự cố hiệu quả. Request có thể chưa resolve được DNS, đã kết nối đến proxy nhưng chưa tạo được TLS tunnel, bị giữ trong connection pool, đợi server gửi byte đầu tiên, hoặc đã nhận HTTP 200 nhưng body còn đang truyền. Mỗi giai đoạn đòi hỏi dữ kiện và biện pháp khắc phục khác nhau.

Một lệnh `curl -v` chạy một lần có thể giúp định hướng, nhưng **không thay thế được log có cấu trúc, metrics của chính Java client, dữ liệu network và việc đối chiếu cùng thời điểm/đường đi**. Mục tiêu của bài là xây một quy trình chẩn đoán có chứng cứ, không lấy một con số latency đơn lẻ để kết luận DNS, TLS hay upstream sai.

Bài thuộc chương **Vận hành và sự cố** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Nội dung áp dụng cho ứng dụng tích hợp dịch vụ dùng JDK HttpClient, Spring RestClient/WebClient, Apache HttpClient 5 hoặc Reactor Netty; kết hợp URI, header, xác thực, timeout, retry và connection management. Ví dụ chủ yếu dùng Bash trên Linux/macOS; trên Windows PowerShell 5.1, hãy gọi `curl.exe` thay vì phụ thuộc alias `curl`, đổi `/dev/null` thành `NUL` hoặc đường dẫn file tạm phù hợp, và kiểm tra cách shell xử lý dấu nháy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Dựng timeline một lời gọi HTTP từ DNS đến giải phóng response body.
2. Dùng `curl --write-out` để lấy thời gian DNS, TCP connect, TLS handshake, TTFB và tổng transfer.
3. Hiểu các giá trị timing là **mốc cộng dồn**, không phải mọi đại lượng độc lập.
4. Phân biệt HTTP status lỗi với lỗi chưa nhận được HTTP response.
5. Kiểm tra protocol, proxy, DNS, IP family, TLS/SNI, redirect và connection reuse.
6. Thiết kế log có cấu trúc, có correlation nhưng không làm lộ credential hoặc dữ liệu cá nhân.
7. Đối chiếu curl với Java client metrics, pool wait, retry attempts, body decode và cancellation.
8. Đọc số liệu socket/TCP/DNS có kiểm soát trên Linux/Windows và tránh kết luận sai từ một snapshot.
9. Xử lý các tình huống timeout, reset, EOF sớm, HTTP/2 stream error và TLS trust failure.
10. Hoàn thiện runbook incident với giả thuyết, bằng chứng, giới hạn kết luận, mitigation và kiểm thử phục hồi.

## 2. Mô hình giai đoạn lỗi: đừng gom mọi thứ thành “timeout”

~~~text
T0 caller bắt đầu operation
 |
 +-- DNS resolve ----------------- NXDOMAIN / slow resolver
 |
 +-- Pool acquire ---------------- pending queue / acquire timeout
 |
 +-- TCP connect ----------------- refused / unreachable / SYN timeout
 |
 +-- Proxy CONNECT (nếu HTTPS qua proxy)
 |                                407 / tunnel timeout
 |
 +-- TLS + ALPN ------------------- CA / SAN / client cert / handshake
 |
 +-- HTTP request send ----------- write stall / broken pipe
 |
 +-- HTTP response headers ------- slow TTFB / HTTP 429 / 503
 |
 +-- Response body --------------- slow stream / truncated body / reset
 |
 +-- Decode + validate ----------- JSON/schema/size/checksum
 |
 +-- Release resources ----------- InputStream / DataBuffer / pool
 |
 +-- Retry/backoff/fallback ------ tổng operation deadline
 |
 T_end domain result
~~~

**Hai loại đồng hồ khác nhau:** thời gian từ curl thường đo **một transfer**, trong khi một application operation có thể mất thêm thời gian ở queue, encode request, chờ pool, retry, backoff, xử lý body hoặc gọi dependency khác. Không đối chiếu trực tiếp một giá trị `curl time_total` với `end_to_end_operation_ms` rồi kết luận không nhất quán.

### Bảng chẩn đoán ban đầu

| Quan sát đầu tiên | Giai đoạn nghi ngờ | Bằng chứng xác minh |
| --- | --- | --- |
| Lỗi không resolve host | DNS | Resolver, DNS records, `curl` exit 6, app resolver |
| “Connection refused” rất nhanh | TCP | Host/port/listener, reset, curl exit 7 |
| Connect kéo dài rồi timeout | TCP/connect path | curl connect timeout, SYN retransmits, firewall |
| TLS xác thực thất bại | TLS | CA/truststore, hostname SAN, chain, mTLS |
| Proxy yêu cầu 407 | Proxy | Proxy routing, CONNECT, proxy auth |
| Connect nhanh nhưng byte đầu chậm | Server/gateway | TTFB, server request queue và trace |
| TTFB nhanh nhưng tổng rất dài | Body/network | Body bytes, bandwidth, stalls, flow control |
| HTTP 429/503 | Có response từ server/proxy | Status, `Retry-After`, access logs |
| Headers 200 nhưng body lỗi | Receive/framing/integrity | Partial file, Content-Length, checksum |
| Chỉ Java app chậm, curl nhanh | App/client-specific | Pool wait, DNS cache, TLS, retry, decoder |
| 1% requests cực chậm | Tail latency | p95/p99, queue, GC, retransmissions, retry |

## 3. Nguyên tắc an toàn trước khi chạy lệnh trong incident

**Chỉ chẩn đoán endpoint được cấp quyền.** Dùng read-only health/status route hoặc một GET an toàn; không thử POST thanh toán, xóa dữ liệu, gửi token production hay cố tạo load lớn chỉ để đo timeout. Nếu hệ thống dùng data residency/PII policy, ưu tiên staging hoặc synthetic identity.

Cần làm trước khi đo:

- Chọn một **operation cụ thể**, URI template, method và dependency; không gửi raw production URL chứa ID/token vào ticket.
- Xác định thời điểm sự cố bằng UTC và đồng bộ đồng hồ giữa các host.
- Chạy từ **cùng network namespace/Pod/VM/proxy route** với ứng dụng khi có quyền; curl trên laptop qua VPN khác có thể cho kết quả khác.
- Ghi phiên bản Java, curl, TLS backend, protocol, proxy presence và target region; tránh in secrets.
- Giới hạn mỗi transfer bằng `--connect-timeout` và `--max-time` để lệnh không treo vô hạn.
- Mặc định không theo redirects, không retry, không gửi body vào terminal và không ghi verbose trace.
- Chỉ bật capture chi tiết với phê duyệt, vùng lưu trữ bảo vệ, thời gian tự hủy và bước redaction.

**Không dùng `-k/--insecure` làm cách sửa lỗi TLS.** Bỏ xác minh chứng chỉ có thể che lỗi thực và mở nguy cơ trung gian giả mạo. Khi cần thử nghiệm trong lab, phải tách rõ khỏi traffic/credentials thật và không đưa flag này thành cấu hình ứng dụng.

## 4. Lệnh curl baseline: đo đủ mốc, không lộ body

Các lệnh dưới đây dùng URL ví dụ `https://api.example.test/health` làm **placeholder**; thay bằng endpoint kiểm thử mà bạn được phép truy cập. Tên miền `example.test` dành cho ví dụ, không phải server thật có sẵn.

~~~bash
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 3 \
  --max-time 10 \
  --write-out 'code=%{response_code} ver=%{http_version} ip=%{remote_ip} port=%{remote_port} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ready=%{time_pretransfer} first=%{time_starttransfer} total=%{time_total} bytes=%{size_download} new_conn=%{num_connects}\n' \
  'https://api.example.test/health'
~~~

Điểm đáng lưu ý:

- `--silent --show-error` ẩn progress meter nhưng vẫn báo lỗi curl; status HTTP vẫn phải đọc từ `response_code`.
- `--output /dev/null` không in response body, **không có nghĩa bỏ qua download**; curl vẫn thực hiện transfer, vì vậy `time_total` bao gồm thời gian tải body.
- `--connect-timeout 3` giới hạn **connection phase**; với curl, giai đoạn này thường bao gồm DNS, TCP và TLS/QUIC handshake tùy protocol.
- `--max-time 10` giới hạn **một transfer**; nếu tự bật `--retry`, bộ đếm có thể bắt đầu lại ở mỗi attempt, nên không coi đó là overall retry budget.
- `response_code` có thể bằng 000 khi chưa có HTTP response hoàn chỉnh; **000 không phải một HTTP status code**.
- `remote_ip` có thể là proxy, load balancer hoặc đích cuối tùy topology.
- `new_conn` là số connections mới cho transfer theo libcurl, không phải tổng sockets của Java client.
- Không thêm `url_effective`, `url`, query string hay request headers vào output dùng chung nếu URL có secret/PII.

### Lưu cả curl process exit code

Bash:

~~~bash
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 3 --max-time 10 \
  --write-out 'http=%{response_code} total=%{time_total}\n' \
  'https://api.example.test/health'
rc=$?
printf 'curl_exit=%s\n' "$rc"
~~~

Một HTTP 404/500 **không tự làm curl trả exit code khác 0** nếu không bật `--fail` hoặc `--fail-with-body`. Phân biệt hai chiều: **transport outcome** (curl exit) và **HTTP outcome** (status). Khi cần pipeline fail theo 4xx/5xx, dùng `--fail` với ý thức rằng response body sẽ không được phát ra; `--fail-with-body` có thể làm lộ error body nếu không giới hạn output.

## 5. Giải nghĩa chính xác các biến --write-out

| Biến | Mốc tính từ bắt đầu transfer | Cách dùng |
| --- | --- | --- |
| `time_namelookup` | Hoàn tất name lookup | Phát hiện DNS chậm trong transfer |
| `time_connect` | Hoàn tất TCP connection tới server/proxy | Phân tích connect latency |
| `time_appconnect` | Hoàn tất SSL/TLS hoặc handshake tương đương | Phân tích TLS setup |
| `time_pretransfer` | Sẵn sàng bắt đầu transfer ở tầng protocol | Bao gồm các bước chuẩn bị trước HTTP transfer |
| `time_starttransfer` | Có byte đầu phản hồi/TTFB | Kết hợp server processing + request send + network |
| `time_total` | Transfer kết thúc hoặc thất bại | Tổng thời gian transfer |
| `time_redirect` | Thời gian tiêu tốn vào redirects trước transaction cuối | Loại trừ khi phân tích redirect chain |
| `num_redirects` | Số redirects được thực hiện | Kiểm tra redirect bất thường |
| `num_connects` | Số kết nối mới cho transfer | Dấu hiệu connection reuse |
| `http_version` | Phiên bản HTTP được dùng | Xác nhận H1/H2 fallback |
| `remote_ip`, `remote_port` | Peer endpoint của connection | Đối chiếu proxy/LB/network |
| `size_download` | Bytes body tải về theo libcurl semantics | So kích thước transfer |
| `speed_download` | Tốc độ download trung bình | Slow body/bandwidth |
| `ssl_verify_result` | Kết quả kiểm chứng peer cert | Chẩn đoán TLS; 0 thường là xác minh hợp lệ |

Các mốc timing thường **cộng dồn từ đầu transfer**, không phải 6 thời lượng cộng lại. Nếu tất cả mốc gần bằng nhau, đó có thể là request quá nhanh hoặc connection đã reuse.

### Cách lấy khoảng thời gian xấp xỉ

Giả sử một request HTTPS **mới, không redirect và không proxy** cho kết quả:

~~~text
dns=0.020
tcp=0.065
tls=0.125
ready=0.130
first=0.410
total=0.570
~~~

Ước lượng:

| Khoảng | Phép trừ | Thời gian |
| --- | --- | ---: |
| Lookup | `time_namelookup` | 20 ms |
| TCP sau lookup | `time_connect - time_namelookup` | 45 ms |
| TLS sau TCP | `time_appconnect - time_connect` | 60 ms |
| Protocol setup thêm | `time_pretransfer - time_appconnect` | 5 ms |
| Trước byte phản hồi đầu tiên | `time_starttransfer - time_pretransfer` | 280 ms |
| Body transfer sau byte đầu | `time_total - time_starttransfer` | 160 ms |

Đây là **ước tính**, không phải phân rã chính xác tuyệt đối thành DNS/TCP/TLS/server CPU. TTFB còn gồm upload, proxy, request travel time, server queue và response network. TCP/TLS timings cũng thay đổi theo proxy, DNS cache, HTTP/2 reuse, redirects, connection coalescing và happy-eyeballs.

### Đừng trừ các mốc vô điều kiện

- Nếu connection đã reuse, `time_connect`/`time_appconnect` có thể bằng 0 hoặc không mang ý nghĩa một handshake mới.
- Với HTTP không TLS, `time_appconnect=0` thường không phải lỗi TLS.
- Với redirect chain, mỗi mốc có thể mô tả transfer cuối trong khi `time_redirect` chứa các bước trước đó; cần xem curl manual.
- Với proxy HTTP CONNECT, tunnel/auth có thể nằm trong khoảng khác một request direct TLS.
- Nếu transfer fail trước một mốc, giá trị 0 không có nghĩa giai đoạn đó nhanh vô hạn; có thể **chưa từng đạt mốc**.
- `time_total` tính tới khi transfer chấm dứt, kể cả khi kết thúc bằng timeout; không chứng minh response hoàn chỉnh.

## 6. Ví dụ đọc timing theo giả thuyết

| Mẫu timing | Giả thuyết ưu tiên | Cần kiểm tra thêm |
| --- | --- | --- |
| `dns` cao, những mốc sau không có | Resolver/DNS path | Resolver logs, cache, NXDOMAIN, DNS query |
| `tcp-dns` cao | Mạng đến peer, SYN retries, firewall | SYN retransmits, route, LB, remote port |
| `tls-tcp` cao | TLS handshake, proxy tunnel hoặc chứng chỉ | TLS backend, SNI, ALPN, proxy, server TLS CPU |
| `first-ready` cao | Server queue/processing, request upload hoặc gateway | Server trace, queue, DB, upload bytes |
| `total-first` cao | Body lớn/chậm, network, streaming consumer | Download bytes, throughput, TCP loss |
| Mốc nhanh nhưng curl exit != 0 | Protocol/framing/certificate/transport lỗi | Error code, stderr đã lọc, peer logs |
| Curl nhanh, app chậm | Pool wait, retry, body decode hoặc đường đi khác | Java metrics, pod namespace, timeouts |
| HTTP 429/503 nhanh | Upstream/gateway đã xử lý và trả lỗi | Status, Retry-After, rate limiter |
| HTTP 200, body bị cắt | Transfer integrity | Exit 18/56, expected bytes, hash |

**Quy tắc:** mỗi mẫu tạo **giả thuyết**, không phải kết luận. Để khoanh vùng, cần ít nhất một bằng chứng độc lập: log tại server/proxy, metrics pool, TCP retransmits, trace span hoặc kết quả so sánh cùng thời điểm.

## 7. HTTP status và curl exit code phải đọc cùng nhau

| curl exit code thường gặp | Diễn giải sơ bộ | Điều không nên kết luận ngay |
| --- | --- | --- |
| 0 | Transfer theo curl thành công | Business result chắc chắn thành công |
| 5 | Không resolve được proxy | DNS origin chắc chắn lỗi |
| 6 | Không resolve được host | DNS record mất; có thể resolver/network/cache |
| 7 | Không kết nối tới peer | Không đồng nghĩa connect timeout |
| 18 | Transfer nhận ít bytes hơn expected theo framing | Không nhất thiết upstream cố ý ngắt |
| 22 | HTTP status bị coi là lỗi khi dùng fail flag | Không phải lỗi TCP |
| 28 | Operation/connection timeout | Chưa biết ở pha nào nếu thiếu timings |
| 35 | SSL/TLS connection problem | Chưa biết cert vs protocol vs peer |
| 47 | Quá nhiều redirects | DNS hay TCP không phải trọng tâm |
| 52 | Server không trả reply hợp lệ | Có thể app/proxy/close sớm |
| 56 | Lỗi nhận dữ liệu | Có thể reset, EOF hoặc transport |
| 60 | Không xác minh được peer certificate | Cần kiểm tra CA, chain, hostname |
| 92 | HTTP/2 stream/framing layer error | Không phải HTTP status 92 |

**Exit code không phải Java exception taxonomy.** Cùng lỗi có thể được JDK HttpClient, RestClient, WebClient hoặc Apache HttpClient 5 bọc thành các exception khác nhau. Map chúng thành internal error category có kiểm soát: `DNS_FAILURE`, `CONNECT_REFUSED`, `CONNECT_TIMEOUT`, `TLS_VALIDATION`, `RESPONSE_TIMEOUT`, `INCOMPLETE_BODY`, `HTTP_5XX`, `CANCELLED`.

## 8. DNS: xác định có thật sự resolve chậm?

Trước hết, xem hostname đang resolve tới địa chỉ nào và qua resolver nào; chú ý một hostname có nhiều A/AAAA records, CNAME chain hoặc split-horizon DNS.

~~~bash
# Thay bằng hostname đã được phép kiểm tra.
dig api.example.test A
dig api.example.test AAAA
dig api.example.test CNAME

# Các công cụ này có thể không có sẵn trên mọi image.
getent ahosts api.example.test
nslookup api.example.test
~~~

Dữ liệu cần đối chiếu:

- DNS record/TTL, authoritative DNS vs caching resolver.
- Pod/container dùng resolver nào, có DNS search suffix hoặc `ndots` gây truy vấn bổ sung không.
- A/AAAA và thứ tự IPv4/IPv6; happy-eyeballs có thể chọn một trong hai.
- DNS cache của JVM và libcurl khác nhau; việc curl resolve nhanh không chứng minh Java DNS cache khỏe.
- Một service có thể dùng proxy; lúc đó DNS origin có thể do proxy thực hiện, không phải curl client.
- Có connection cũ trong pool không cần DNS lại, nên benchmark một request chưa chắc đi qua DNS.

### Phân biệt IPv4 với IPv6 (chỉ để thử giả thuyết)

~~~bash
curl --ipv4 --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 8 \
  --write-out 'v4 code=%{response_code} ip=%{remote_ip} total=%{time_total}\n' \
  'https://api.example.test/health'

curl --ipv6 --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 8 \
  --write-out 'v6 code=%{response_code} ip=%{remote_ip} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

Nếu IPv6 lỗi còn IPv4 thành công, kiểm tra AAAA route/firewall và network policy trước khi xóa AAAA record hoặc ép IPv4 toàn ứng dụng. Việc forced IP family chỉ là một experiment, không mặc định giải pháp lâu dài.

## 9. TCP connect: refused, timeout, unreachable và reuse

~~~text
Refused:
Client ------ SYN ------> Peer :443 (không listener)
Client <----- RST -------- Peer
Result: fail nhanh

Timeout:
Client ------ SYN ------> [packet drop]
Client ------ SYN ------> [retry]
            ...
Result: connect deadline

Unreachable:
Client ------ route lookup --> no route / network unreachable
Result: lỗi route, có thể fail rất nhanh
~~~

Trên Linux, có thể kiểm tra số sockets và TCP retransmissions **khi được cấp quyền**:

~~~bash
ss -s
ss -tan state established
ss -tan state syn-sent
ss -tan state time-wait

# TCP global counters, phụ thuộc distro/package:
nstat -az | grep -E 'TcpRetransSegs|TcpExtTCPSynRetrans|TcpExtTCPTimeouts'
~~~

Cách hiểu:

- `SYN-SENT` tăng có thể chỉ ra TCP chưa establish; cần xem target IP, network path và thời gian.
- `TIME-WAIT` tăng có thể là dấu hiệu nhiều short-lived connections; **không tự chứng minh lỗi**.
- `ESTABLISHED` cao có thể do legitimate keep-alive hoặc pool sizing.
- Retransmission counter của node là dữ liệu **toàn node**, không mặc định gắn được cho một request hoặc Pod cụ thể.
- Một `ss` snapshot có thể bỏ qua lỗi ngắn; phải đo series theo thời gian và gắn với traffic volume.

Với Windows, `Get-NetTCPConnection` và `Test-NetConnection` có thể giúp xem connection state và TCP reachability; nhưng `Test-NetConnection` báo TCP kết nối được **không xác nhận** HTTP, TLS certificate hay body hợp lệ.

## 10. TLS: tách handshake, trust chain, hostname và mTLS

Khi `curl` báo TLS error, ghi lại:

1. Hostname dùng trong URL, SNI được gửi và cert Subject Alternative Names.
2. Trust roots/CA bundle của curl và truststore JVM (có thể khác).
3. Proxy TLS interception/CONNECT có được áp dụng hay không.
4. TLS version/ciphers/ALPN theo client và server.
5. Server có yêu cầu client certificate mTLS không.
6. Thời điểm rotate chứng chỉ, certificate expiry và clock skew.

Ví dụ kiểm tra metadata TLS cho endpoint **được phép kiểm tra**:

~~~bash
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -alpn h2,http/1.1 \
  -verify_return_error \
  -verify_hostname api.example.test \
  </dev/null
~~~

Không dán toàn bộ output vào ticket nếu nó chứa thông tin nhạy cảm về hạ tầng; chỉ ghi bằng chứng cần thiết như protocol, trust verification result, issuer fingerprint đã phê duyệt và error category. `openssl s_client` có thể không dùng cùng CA/truststore với Java; kết quả tốt trên OpenSSL **không chứng minh** Java truststore đúng.

### Vì sao không dùng --insecure như một “fix”?

`curl --insecure` có thể làm request “thành công” khi verification hỏng, nhưng điều đó chỉ giúp hình thành giả thuyết rằng vấn đề nằm ở trust/hostname/chain. Trong môi trường production, tuyệt đối không tắt TLS validation để giữ availability. Kiểm tra truststore, SAN, SNI, mTLS và khả năng có proxy interception; sửa nguyên nhân.

## 11. Proxy, gateway và redirect: đường đi không phải lúc nào cũng trực tiếp

~~~text
Java app / curl
      |
      v
Corporate HTTP proxy
      |
  CONNECT tunnel
      |
      v
TLS gateway / ingress
      |
      v
Upstream service
~~~

HTTP proxy có thể trả `407 Proxy Authentication Required` trước khi tới origin. Gateway có thể trả `502/503/504` dù upstream application chưa nhận request. DNS của origin có thể do proxy xử lý. Khi dùng HTTPS proxy tunnel, `time_connect` đo TCP tới proxy; `time_appconnect` có thể gồm tunnel/TLS negotiation tùy libcurl và topology.

### Kiểm tra sự hiện diện của proxy, không in password

- Xác định app/client đang dùng system proxy, JVM proxy selector hay explicit proxy.
- Xem có `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` hoặc `ALL_PROXY` **được đặt hay không**; đừng in nguyên giá trị vì nó có thể chứa credential.
- Trên curl, `-v` có thể làm lộ proxy auth và request headers; chỉ bật khi đã chuẩn bị redaction.
- Nếu cần so “qua proxy” với “đi trực tiếp”, phải có phê duyệt vì bypass proxy có thể vi phạm egress policy.
- So sánh IP/port và proxy access logs ở cùng timestamp/trace ID.

### Redirect thay đổi phép đo

Một lệnh mặc định có thể **không tự theo redirect**; `--location`/`-L` có thể làm phát thêm request tới host khác. Với authorization/signed URL, không tự bật redirects để chẩn đoán nếu chưa hiểu credential forwarding và egress policy.

~~~bash
# Xem status 3xx trước, không tự follow:
curl --silent --show-error --output /dev/null \
  --max-time 10 \
  --write-out 'code=%{response_code} redirects=%{num_redirects} redirect_time=%{time_redirect} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

Nếu muốn xem Location, thực hiện trong môi trường bảo vệ và redact query/token trước khi chia sẻ. Dòng `Location` có thể chứa signed URL, session ID hoặc thông tin nội bộ.

## 12. So sánh HTTP/1.1 và HTTP/2 trong quá trình khoanh vùng

Nếu upstream, proxy và client hỗ trợ, cùng một endpoint có thể được gọi với hai giao thức để kiểm tra giả thuyết về multiplexing, stream reset hoặc gateway protocol handling.

~~~bash
curl --version  # Xem Features: HTTP2 và TLS backend có hỗ trợ không.

curl --http1.1 --silent --show-error \
  --output /dev/null --connect-timeout 3 --max-time 10 \
  --write-out 'h1 negotiated=%{http_version} code=%{response_code} total=%{time_total}\n' \
  'https://api.example.test/health'

curl --http2 --silent --show-error \
  --output /dev/null --connect-timeout 3 --max-time 10 \
  --write-out 'h2 negotiated=%{http_version} code=%{response_code} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

**Đọc `http_version` từ kết quả thực**, không suy luận rằng `--http2` luôn có nghĩa HTTP/2 đã được dùng. Với TLS, ALPN và proxy quyết định khả năng thương lượng; HTTP/2 có thể fallback sang HTTP/1.1 khi server hoặc đường đi không hỗ trợ. Dùng cùng target, method, header, body và network path khi so sánh.

Các giả thuyết đặc trưng HTTP/2:

- Server quảng bá `SETTINGS_MAX_CONCURRENT_STREAMS` thấp, client queue nhiều streams.
- Stream bị reset nhưng connection khác vẫn sống; log RST_STREAM/GOAWAY theo khả năng observability.
- Connection-level/stream-level flow control làm download chậm.
- Một TCP connection bị packet loss có thể ảnh hưởng nhiều streams cùng chia sẻ.
- Proxy terminate HTTP/2 từ client rồi kết nối HTTP/1.1 tới origin.
- Client pool có một connection HTTP/2, nhiều stream; socket count thấp **không chứng minh** requests không bị backlog.

Một lệnh curl đơn lẻ khó chứng minh stream concurrency. Cần metrics tại Java client (active/pending streams nếu transport hỗ trợ), server HTTP/2 settings, request queue và tải đồng thời có kiểm soát. **Không bật HTTP/2 debug logs toàn hệ thống** chỉ để xem stream IDs vì có thể làm tăng log volume và lộ headers.

## 13. So IP đích bằng --resolve mà vẫn giữ hostname TLS

Khi nghi DNS trả endpoint sai hoặc một backend/IP bất thường, curl có tùy chọn `--resolve` để định tuyến một hostname:port tới IP đã xác minh. Nó giúp loại DNS resolution cho tên đó khỏi phép thử, trong khi URL vẫn giữ hostname được dùng cho Host/SNI/certificate verification.

~~~bash
# 203.0.113.50 là IP tài liệu ví dụ; thay bằng IP được cấp quyền.
curl --resolve 'api.example.test:443:203.0.113.50' \
  --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 10 \
  --write-out 'code=%{response_code} ip=%{remote_ip} connect=%{time_connect} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

**Cảnh báo diễn giải:** `--resolve` tạo entry DNS cho curl, nhưng **không bảo đảm** bạn đã bypass proxy nếu request thực đi qua HTTP proxy; cũng không nhất thiết test đúng route load balancer hoặc service mesh. Một IP origin bất kỳ có thể không cho phép truy cập trực tiếp hoặc chứng chỉ không đúng; không tắt TLS verification để ép thành công.

So sánh:

| Kết quả | Giả thuyết |
| --- | --- |
| DNS thường fail, `--resolve` thành công | Resolver/DNS record hoặc routing dựa trên DNS có vấn đề |
| Cả hai fail cùng TLS validation | Chain/SAN/truststore, mTLS, SNI hoặc interception |
| IP A tốt, IP B chậm | Backend/zone/LB path cần đối chiếu logs |
| Chỉ curl ngoài Pod tốt | Network namespace/proxy/egress/app policy khác |

Đây là công cụ chẩn đoán, không phải cấu hình hard-code IP cho ứng dụng. Nếu backend có autoscaling, service discovery và IP rotation, ghi đè IP lâu dài có thể gây outage kế tiếp.

## 14. Body và framing: nhận HTTP 200 vẫn chưa xong

Một phép đo chỉ đến response headers dễ bỏ sót các lỗi:

- Body truyền rất chậm sau TTFB ngắn.
- HTTP/1.1 `Content-Length` lớn hơn số bytes thực nhận.
- Chunked body thiếu kết thúc hợp lệ.
- Gzip stream bị cắt hoặc corrupt.
- JSON chứa dữ liệu không hợp đồng, hoặc file sai checksum.
- Caller cancel trước khi tiêu thụ hết body.
- HTTP/2 stream bị reset giữa body.

Với `curl --output /dev/null`, curl vẫn đọc body, có thể phát hiện thiếu bytes theo HTTP framing. Nhưng nếu server trả đủ số bytes sai nội dung, **curl không biết** application checksum/schema contract trừ khi bạn kiểm tra ở tầng ứng dụng.

### Tách TTFB với thời gian tải body

~~~bash
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 3 --max-time 30 \
  --write-out 'first=%{time_starttransfer} total=%{time_total} downloaded=%{size_download} speed=%{speed_download} exit_http=%{response_code}\n' \
  'https://api.example.test/authorized-small-download'
~~~

Nếu `time_starttransfer=0.12s` nhưng `time_total=18s`, nghi ngờ body download/network/consumer path. Nhưng `--output /dev/null` loại tốc độ ghi file thật và decode của Java application khỏi benchmark; nếu ứng dụng vừa stream vừa ghi disk, cần đo cả disk write và bytes hoàn tất.

### Thử phát hiện link quá chậm

~~~bash
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 3 --max-time 20 \
  --speed-limit 1024 --speed-time 5 \
  --write-out 'code=%{response_code} bytes=%{size_download} total=%{time_total}\n' \
  'https://api.example.test/authorized-small-download'
~~~

`--speed-limit`/`--speed-time` cho phép abort khi tốc độ transfer quá thấp trong một khoảng thời gian; không đồng nghĩa server read timeout hay overall deadline của Java client. **Dùng payload phù hợp:** body chỉ 100 bytes có thể làm kết quả thử speed-limit không có ý nghĩa như file lớn. Luôn có `--max-time` để tránh chờ kéo dài.

### File integrity

Nếu cần xác minh file, tải vào đường dẫn tạm an toàn do incident responder sở hữu, giới hạn size và kiểm tra SHA-256 với **trusted manifest**. Không log signed download URL, không công bố file trước khi hash khớp, và xóa temp artifact theo policy. Nếu không có expected hash/size, một clean EOF có thể chỉ cho biết HTTP transfer hoàn tất theo framing, **không chứng minh toàn bộ dữ liệu nghiệp vụ đã đúng**.

## 15. Connection reuse: curl và Java không dùng chung pool

Mỗi lần chạy `curl` ở một process mới thường có connection cache **riêng cho process đó**. Một Java application có thể reuse JDK HttpClient, Apache connection manager hoặc Reactor Netty ConnectionProvider trong thời gian dài. Do đó:

- Curl trả 120 ms nhưng Java mất 900 ms có thể vì Java đang đợi pool slot hoặc retry.
- Một curl process có thể mở connection mới; Java dùng connection cũ đã stale hoặc HTTP/2 stream slot đầy.
- Một request curl qua shell proxy khác Java app.
- JVM DNS cache/SSLContext/connection TTL khác libcurl.
- BodyHandler/codec/data decoding của Java thêm latency sau HTTP headers.

### So cold và warm connection

Với curl, nhiều URL trong **cùng một tiến trình** có thể tận dụng connection reuse theo host/protocol/policy, nhưng nhiều lần gọi độc lập từ shell thường không. Trong Java, test cold/warm qua client/transport lifecycle và logs/metrics tương ứng, đừng tạo `new HttpClient()` mỗi request để mô phỏng production.

Metric `num_connects` trong một transfer giúp hiểu connection được tạo mới cho transfer đó, nhưng không trả lời “Java pool có bao nhiêu active connections”. Cần đọc chính connector/connection manager metrics của application.

## 16. Log có kiểm soát: đủ chẩn đoán mà không lộ dữ liệu

Một bản ghi tốt nên trả lời: **Ai gọi? Đến dependency nào? Qua operation nào? Trải qua giai đoạn nào? Kết quả là gì? Bao lâu? Có retry không?**

Ví dụ log cấu trúc được khuyến nghị:

~~~json
{
  "timestamp": "2026-12-11T03:00:00Z",
  "severity": "WARN",
  "event": "outbound_http_attempt_failed",
  "service": "checkout-service",
  "dependency": "catalog-partner",
  "operation": "catalog.product.lookup",
  "uriTemplate": "/v1/products/{productId}",
  "method": "GET",
  "attempt": 2,
  "httpStatus": null,
  "errorCategory": "RESPONSE_TIMEOUT",
  "elapsedMs": 812,
  "retryable": true,
  "traceId": "trace-synthetic-example",
  "spanId": "span-synthetic-example"
}
~~~

Các ID ví dụ là giả lập. Khi dùng tracing thực, format trace/span IDs theo chuẩn hệ thống. **Không** gắn `traceId` hoặc `spanId` thành metric labels.

### Trường nào nên xuất hiện?

| Trường | Ví dụ an toàn | Mục đích |
| --- | --- | --- |
| `service`, `environment` | checkout, prod | Phạm vi incident |
| `dependency`, `operation` | catalog, product.lookup | Nhóm gọi |
| `uriTemplate` | `/v1/products/{id}` | Phân tích route hữu hạn |
| `method` | GET | Idempotency/timeout policy |
| `httpStatus` | 429, 503 hoặc null | Có HTTP response hay chưa |
| `errorCategory` | DNS_FAILURE, TLS_VALIDATION | Giai đoạn lỗi |
| `attempt`, `maxAttempts` | 1/3 | Retry amplification |
| `elapsedMs` | 812 | Timing của attempt |
| `overallElapsedMs` | 1240 | Timing gồm retry/backoff |
| `poolAcquireMs` | 480 | Phân biệt queue với network |
| `protocol` | HTTP_1_1, HTTP_2 | H1/H2 |
| `bytesReceived` | 1024 | Body completion/truncation |
| `traceId`, `spanId` | Định danh trace | Correlation, chỉ ở log/trace |
| `peerGroup` | gateway-eu | Lộ trình network được phân nhóm |

**Không ghi mặc định**: full URL/query, Authorization/Proxy-Authorization, Cookie/Set-Cookie, JWT, API key, signed query, request/response body, exception message nguyên văn, email, tenant ID, user ID, payment payload, client certificate private key. Ngay cả hostname riêng theo tenant cũng có thể là dữ liệu không nên chia sẻ trong ticket.

### Thông báo lỗi nên dùng category thay vì message

~~~text
Nên:
dependency=catalog operation=product.lookup
errorCategory=CONNECT_TIMEOUT attempt=1 elapsedMs=1001

Tránh:
GET https://user:pass@host/private/2734?token=secret failed;
Authorization: Bearer eyJhbG...;
responseBody={"email":"..."}
~~~

Khi cần nguyên nhân exception, log **class name và safe error code**; một `exception.getMessage()` của network library có thể chứa hostname, URL hoặc nội dung nhạy cảm. Nếu log full stack trace được phê duyệt, lưu trong kênh kiểm soát và scrub token/PII trước khi chia sẻ.

## 17. Correlation giữa curl, logs, metrics và trace

Để so sánh đúng, phải thống nhất **mốc thời gian, dependency và request path**. Không gửi random request ID vào metrics để “liên kết”; thay vào đó dùng trace/span ID trong log/tracing.

~~~text
Synthetic caller
   |
   | X-Correlation-ID (mã thử nghiệm được phê duyệt)
   v
Gateway / ingress
   |
   | traceparent / trace context
   v
Java HTTP client
   |
   +--- HTTP attempt spans
   |
   +--- Local pool metrics
   |
   +--- Structured logs
   |
   v
Upstream access log / service trace
~~~

**Không tự tin tưởng header correlation đến từ Internet:** phải validate format/length, tránh newline injection và không dùng nó làm authorization. Khi điều tra một request cụ thể, dùng synthetic correlation ID không chứa PII. Có thể gắn request ID vào HTTP header nếu API cho phép và không xung đột với tracing policy.

### Dùng log để trả lời câu hỏi gì?

1. App bắt đầu request lúc nào, có đợi queue không?
2. Request đã được gửi tới network chưa?
3. Retry attempt #2/#3 xảy ra lúc nào, do lỗi gì?
4. Response headers có status code không?
5. Body đã đọc hoàn tất hay bị cancel/reset?
6. Một DNS/connection/TLS exception có cause chain gì?
7. Kết quả ứng dụng có fallback hoặc timeout **trước** khi upstream trả về?
8. Trace từ gateway có khớp với upstream access log không?

**Cẩn thận với sampling:** một request không xuất hiện trong traces không có nghĩa nó chưa từng chạy; tracing sampling, load balancer logs, clock skew hoặc telemetry loss có thể làm thiếu bằng chứng. Ưu tiên thêm independent evidence trước khi kết luận.

## 18. Phân biệt lỗi trước và sau khi upstream đã xử lý

Với request chỉ đọc, retry sau lỗi transport có thể hợp lý nếu operation an toàn và còn deadline. Với mutation như `POST /payments`, mất kết nối sau khi gửi request **không chứng minh upstream chưa commit**.

~~~text
Caller                  Payment server
  |-- POST /payments ------>|
  |                         | commit transaction
  |<----- TCP reset --------|
  |
  +-- Caller chỉ biết "response unknown"
~~~

Vận hành phải:

- Tách `NETWORK_FAILED_BEFORE_SEND` nếu có bằng chứng chắc chắn và `OUTCOME_UNKNOWN_AFTER_SEND` khi không chắc.
- Không hướng dẫn operator “gửi lại POST bằng curl” chỉ vì timeout.
- Dùng idempotency key và endpoint đối soát nếu contract hỗ trợ.
- Tra trace/access log của upstream, transaction ID theo kênh được kiểm soát.
- Giữ toàn bộ retries trong một deadline và tránh nhiều tầng retry cộng dồn.
- Kiểm tra `Retry-After` trên 429/503 nhưng không chờ quá thời hạn caller.

Đối với GET download, mất kết nối giữa body cần verify size/digest/ETag; không publish dữ liệu một phần. Dù đã nhận HTTP 200 headers, operation vẫn có thể thất bại ở body stage.

## 19. Đối chiếu curl với các Java clients

| Câu hỏi | Curl | JDK HttpClient | RestClient/WebClient |
| --- | --- | --- | --- |
| Protocol thực tế | `%{http_version}` | `HttpResponse.version()` | Connector/server logs theo version |
| DNS | `time_namelookup` | JVM resolver/cache, diagnostics | DNS của underlying connector |
| TCP connect | `time_connect` | connect timeout, JFR/OS | Transport TCP metrics |
| TLS | `time_appconnect` | SSLHandshakeException/JFR | TLS/SSL bundle/connector |
| Pool wait | Không phản ánh Java pool | JDK public API hạn chế pool stats | Apache/Netty pool metrics |
| Header TTFB | `time_starttransfer` | Custom timing/trace | Observation/transport metrics |
| Body completion | `time_total` | BodyHandler/stream lifecycle | bodyToMono/Flux, response consumption |
| Retry | curl retry options nếu bật | Application policy | Spring/Resilience4j/Reactor policy |
| Overall operation | Một transfer hoặc chuỗi retry | App-level stopwatch | App observation/span |
| Cancellation | Curl process/timeout | Future cancel, close stream | Reactive subscription cancel |

**JDK HttpClient public API không có bộ API quản lý pool thống nhất** tương đương Reactor Netty ConnectionProvider. Vì vậy không suy luận "không thấy pool metric" là "không có pool"; dùng JFR/OS telemetry, in-flight counters và test benchmark có kiểm soát.

### Lựa chọn JDK HttpClient BodyHandler cũng thay đổi số đo

`BodyHandlers.ofString()` thường hoàn tất body trước khi trả response; `BodyHandlers.ofInputStream()` có thể trả sau headers, và phần tải body diễn ra khi caller đọc InputStream. Do đó latency đo quanh `send` **không đồng nhất** full-body latency nếu dùng streaming handler.

## 20. Ví dụ instrumentation Java an toàn cho HTTP call

Ví dụ dưới minh họa một method adapter chạy JDK HttpClient với response nhỏ và log **operation template** thay vì URL thật:

~~~java
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class CatalogHttpAdapter {
    private static final Logger log =
            LoggerFactory.getLogger(CatalogHttpAdapter.class);

    private final HttpClient client;

    public CatalogHttpAdapter(HttpClient client) {
        this.client = client;
    }

    public String getProduct(HttpRequest request)
            throws IOException, InterruptedException {

        // URI thật nằm trong HttpRequest, không được log trực tiếp.
        final String operation = "catalog.product.lookup";
        final String uriTemplate = "/v1/products/{productId}";
        long start = System.nanoTime();

        try {
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            long elapsed = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - start);

            log.info(
                    "event=outbound_http_complete operation={} "
                    + "uriTemplate={} method=GET status={} "
                    + "protocol={} elapsedMs={}",
                    operation, uriTemplate, response.statusCode(),
                    response.version(), elapsed);

            if (response.statusCode() / 100 != 2) {
                throw new IllegalStateException(
                        "Partner HTTP status " + response.statusCode());
            }
            return response.body();

        } catch (IOException e) {
            log.warn(
                    "event=outbound_http_failed operation={} "
                    + "uriTemplate={} category=IO_FAILURE "
                    + "exceptionClass={} elapsedMs={}",
                    operation, uriTemplate,
                    e.getClass().getSimpleName(),
                    TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - start));
            throw e;
        }
    }
}
~~~

Đây là ví dụ logging tối giản; ở production nên dùng structured JSON encoder, observation/tracing integration và error taxonomy chi tiết hơn. `IOException` ở đây chưa đủ phân biệt DNS/TLS/connect/receive. Vì `ofString()` buffer body vào memory, đặt **size bound** hoặc dùng streaming handler cho payload lớn. Với `InterruptedException`, caller phải giữ interruption/cancellation semantics; ví dụ method truyền exception lên tầng caller.

**Không lấy URI template từ input người dùng.** Nếu adapter phục vụ nhiều endpoints, tạo operation enum/catalog hữu hạn. Trong metrics, sử dụng `operation`/`uriTemplate` làm low-cardinality tags; không thêm `request.getURI().toString()` hay trace ID.

## 21. Quan sát connection pool khi curl nhanh nhưng Java chậm

Nếu app dùng Reactor Netty/Apache HttpClient 5, đối chiếu:

- Active/idle/total connections.
- Pending acquire count/time, acquire timeout/rejections.
- Max connections per remote/route.
- HTTP/2 active/pending streams nếu có.
- Connection lifetime, stale connection, idle eviction.
- Thread pool/event-loop utilization.
- Number of retries/fallback calls per application operation.
- Backpressure/slow downstream consumer.

Ví dụ:

~~~text
App overall p95:       1,200 ms
Curl time_total p95:      180 ms   (cùng origin, GET, no auth)
App pool acquire p95:    750 ms
App HTTP attempt p95:    210 ms
App mapping p95:          15 ms
~~~

Số trên minh họa. Nếu pool acquire chiếm đa số, nghi ngờ pool sizing, body leak, high concurrency hoặc overload protection, **không** tăng read timeout hay kết luận TLS chậm. Nếu curl và app khác proxy/auth/payload hoặc endpoint, so sánh chưa đủ công bằng; phải giữ giả thuyết mở.

### Connection và stream khác nhau

Với HTTP/2, nhiều streams có thể dùng một connection, nhưng `SETTINGS_MAX_CONCURRENT_STREAMS` và flow control tạo queue riêng. Một connection healthy với nhiều pending streams vẫn có thể làm app chậm. Nếu chỉ nhìn active connections thấp, dễ bỏ sót stream bottleneck.

## 22. Số đo mạng và JVM cần đọc theo cùng khoảng thời gian

| Tầng | Chỉ số | Cần lưu ý |
| --- | --- | --- |
| DNS | Query latency, NXDOMAIN/SERVFAIL, cache hit/miss | Không phải mọi request thực hiện lookup |
| TCP | SYN retransmits, retransmission rate, RTT, resets | Counter toàn node phải chuẩn hóa theo traffic |
| TLS | Handshake errors, time, cert validation | Curl và JVM có truststore khác |
| HTTP gateway | 4xx/5xx, queue, backend connect time | Gateway 504 chưa chứng minh origin trả 504 |
| Java pool | Active/idle/pending, acquire time | Pool metrics tùy connector |
| HTTP/2 | Streams, GOAWAY/RST_STREAM, flow control | Có thể thiếu trong public client API |
| JVM | GC pauses, CPU, thread states, direct memory | GC pause có thể trông giống network jitter |
| Application | In-flight requests, retries, deadlines | Một operation có thể gồm nhiều attempts |
| Server | Request queue, DB pool, CPU, upstream latency | TTFB cao có thể do server queue |
| File/storage | Download bytes, disk write time, checksum | Body transfer xong chưa chắc publish xong |

Một request bị chậm 900 ms trong đúng lúc JVM stop-the-world GC pause 700 ms có thể khiến application-level timeout mà network bình thường. Cần đối chiếu JVM GC/JFR, thread dumps và timestamps, không quy lỗi cho DNS chỉ vì caller thấy timeout.

### Linux network commands tham khảo

~~~bash
# Xem TCP socket state và retransmission summary tại thời điểm đo:
ss -s
ss -tin state established

# Xem route tới một IP đã xác minh:
ip route get 203.0.113.50

# Theo dõi OS counters (có thể cần package sysstat):
sar -n TCP,ETCP 1 5
~~~

Các lệnh này hiển thị số liệu ở host/namespace đang chạy; trong Kubernetes Pod, network namespace và host metrics có thể khác nhau. Trên Windows sử dụng `Get-NetTCPConnection`, `Get-NetRoute`, Resource Monitor hoặc PerfMon tùy quyền. **Không tự động capture full packets/payload**: packet captures có thể chứa credential, thông tin cá nhân và dữ liệu nội bộ.

## 23. Khi cần packet capture: tối thiểu, có phê duyệt, không lộ payload

Packet capture/TCP dump là bước nâng cao khi curl, app logs, pool metrics và server logs chưa giải thích được lỗi. Cần:

1. Phê duyệt từ nhóm vận hành/bảo mật và tuân thủ phạm vi dữ liệu được phép.
2. Chọn host/interface và time window ngắn, BPF filter hạn chế IP/port.
3. Giới hạn số bytes/size/retention; ưu tiên metadata network thay full payload.
4. Mã hóa file capture, đặt ACL, không đẩy nguyên bản lên ticket hoặc chat.
5. Khi phân tích TLS, chỉ kiểm tra handshake timing, SNI/ALPN/cert metadata được phép; không tìm cách giải mã nội dung nhạy cảm nếu không được ủy quyền.
6. Gỡ capture và xóa/retain theo quy trình incident.
7. Không suy luận toàn bộ ứng dụng từ một packet trace nếu có retry, pooling, NAT, TLS termination hoặc connection coalescing.

**Mặc định không cần pcap cho sự cố HTTP timeout phổ thông.** Nhiều lỗi được khoanh vùng bằng timings, server access logs, pool metrics và controlled experiments.

## 24. Cây quyết định chẩn đoán theo bằng chứng

~~~text
Có HTTP status hợp lệ?
  |
  +-- KHÔNG
  |    |
  |    +-- DNS không resolve? -------> Kiểm tra resolver, A/AAAA, proxy DNS
  |    |
  |    +-- TCP connect fail nhanh? --> Refused, route, firewall, target port
  |    |
  |    +-- Connect timeout? -------> SYN path, proxy, LB, network policy
  |    |
  |    +-- TLS verification? ------> CA, SAN, SNI, mTLS, TLS proxy
  |    |
  |    +-- Đã gửi request? --------> Gateway/server access log,
  |                                  outcome unknown cho mutation
  |
  +-- CÓ
       |
       +-- Status 3xx? ------------> Redirect chain, auth forwarding
       |
       +-- Status 4xx? ------------> Contract/auth/rate limit,
       |                              429 + Retry-After
       |
       +-- Status 5xx? ------------> Gateway hay origin? Server queue,
       |                              dependency, timeout budget
       |
       +-- Status 2xx?
            |
            +-- Body hoàn chỉnh? --> Content-Length, chunk framing,
            |                      checksum, schema, stream close
            |
            +-- Body chậm? -------> Bytes, bandwidth, idle/total timeout,
            |                      HTTP/2 flow control, consumer
            |
            +-- Decode lỗi? ------> Content-Type, charset, JSON contract

Sau mọi nhánh:
  So sánh cùng network path -> log/trace -> pool/OS metrics
  -> chọn mitigation có rollback -> xác minh phục hồi
~~~

Cây trên là một **quy trình khoanh vùng**, không phải công thức thay thế khả năng phân tích. Một request có thể gặp nhiều lỗi liên tiếp: attempt 1 connect timeout, attempt 2 HTTP 503, attempt 3 timeout body. Hãy ghi theo **attempt** và **overall operation**, không mất lịch sử khi chỉ log lỗi cuối.

## 25. Tình huống A: curl trả nhanh, Java WebClient mất 2 giây

**Triệu chứng**: người dùng báo API chậm, trong khi một lệnh curl từ Pod đo `time_total` khoảng 100–180 ms. Dashboard ứng dụng cho thấy p95 outbound operation 2 giây.

Bằng chứng giả định:

~~~text
curl, GET /v1/items/{id}:
  dns=0.005 tcp=0.020 tls=0.044 first=0.110 total=0.155
  http=200 exit=0

WebClient:
  operation p95=2000ms
  pool pending acquire p95=1370ms
  HTTP attempt response p95=170ms
  active connections=maxConnections
  pending queue > 0
~~~

### Phân tích

- Một curl transfer không dùng pool của WebClient, nên không phản ánh pool wait.
- App có pending acquire cao; network HTTP attempt tương đối giống curl khi đã có connection.
- Khả năng cao bottleneck là **connection capacity, body chưa release hoặc concurrency tăng**, không phải DNS/TLS/server latency.
- Nếu HTTP/2 đang bật, cần kiểm tra active/pending streams; connections thấp có thể là bình thường nhưng stream slots bị giới hạn.

### Hành động hợp lý

1. Kiểm tra active/idle/pending, timeouts và in-flight request count.
2. Xem body consumption/cancellation; tìm stream chưa close hoặc reactive handler giữ DataBuffer.
3. Xác nhận server concurrency capacity trước khi tăng pool connections.
4. Đặt bounded pending queue và deadline, giảm concurrency/bulkhead nếu quá tải.
5. Sau mitigation, so lại p95 pool acquire và overall operation, không chỉ TTFB.

**Không nên**: tăng `responseTimeout` từ 2 lên 30 giây mà không giải quyết queue hoặc leak.

## 26. Tình huống B: TLS handshake fail sau certificate rotation

**Triệu chứng**: Java JDK HttpClient bắt đầu báo SSLHandshakeException; curl trên máy operator vẫn thành công.

Đo mẫu:

~~~text
curl:
  exit=0 http=200 tls=0.090 total=0.230

Java:
  SSLHandshakeException
  status=null
  tls_validation=FAILED
  first_byte_received=false
~~~

### Vì sao kết quả có thể khác?

- Curl dùng hệ thống CA bundle khác truststore JVM.
- App đang dùng mTLS client certificate cũ hoặc secret chưa reload.
- Một Pod hoặc proxy có chain/cert khác theo region.
- Java DNS cache định tuyến tới một IP khác.
- TLS SNI/hostname sai, cert SAN không bao gồm host.
- Các connection cũ trong pool tiếp tục dùng TLS session hiện có; lỗi chỉ xuất hiện ở connection mới.

### Runbook

1. Xác định host/SNI, issuer, expiry, SAN và server chain bằng công cụ TLS phù hợp.
2. So truststore của app container với curl host; không copy private trust material vào ticket.
3. Kiểm tra deployment/secret reload và thời điểm rotate.
4. Thử trên đúng network namespace, IP family và proxy path.
5. Nếu cần thay client/SSLContext, chuyển request mới qua pool mới và drain pool cũ theo ownership.
6. Dùng canary và error rate để xác nhận trước khi mở rộng rollout.

**Không nên**: thêm `--insecure`/disable hostname verification vào client production. Điều đó thay đổi bảo mật, không sửa certificate rotation.

## 27. Tình huống C: HTTP 200 nhưng file tải về bị cắt

**Triệu chứng**: report download có status 200, TTFB 80 ms nhưng file hash không đúng; thỉnh thoảng có IOException khi đọc body.

Dữ liệu mẫu:

~~~text
HTTP response headers:
  HTTP/1.1 200 OK
  Content-Length: 10485760

Client:
  headers_received=true
  status=200
  bytes_received=655360
  expected_bytes=10485760
  checksum_verified=false
  final_file_published=false
~~~

### Phân tích

HTTP status 200 chứng tỏ headers đã tới, **không** chứng tỏ transfer/body/semantic validation hoàn tất. Lỗi có thể nằm ở server streaming, gateway idle timeout, TCP reset, receiver cancellation, disk write hoặc checksum mismatch.

Kiểm tra:

- Curl `time_starttransfer` so với `time_total` và `size_download`.
- Curl process exit code có báo partial transfer/receive failure không.
- Server log có hoàn tất send body không, bytesWritten bao nhiêu.
- Network có retransmit/reset hoặc proxy idle close không.
- Java InputStream đã đọc tới EOF và close chưa; byte counter/hash có khớp expected manifest không.
- Có retry/resume bằng Range + ETag được server hỗ trợ và kiểm soát integrity không.

**Mitigation đúng:** ghi file tạm; xác minh actual length/digest; publish atomically khi hợp lệ. Nếu thiếu checksum tin cậy, cần domain-level contract để biết dữ liệu đã hoàn chỉnh. Đừng đổi HTTP status 200 thành business success quá sớm.

## 28. Tình huống D: 504 đến từ gateway hay từ origin?

**Triệu chứng**: API trả HTTP 504 sau 30 giây, trong khi application server upstream đôi khi không có access log.

~~~text
Caller ----> Ingress/Gateway ----> Origin API
             ^          |
             |          +--- origin connection / request queue
             |
             +--- timeout response 504
~~~

Khả năng:

- Gateway chưa kết nối được origin.
- Origin đã nhận request nhưng vượt gateway timeout.
- Origin xử lý xong sau khi gateway đã đóng downstream connection.
- Gateway route hoặc DNS đến backend sai.
- Service mesh/proxy đang retry ở tầng khác, khiến tổng attempts tăng.

Cần đối chiếu:

1. Thời gian chính xác, request correlation ID, gateway error reason.
2. Gateway upstream connect/response timings; access log origin (có thể sampled).
3. Trace từ gateway tới origin, xác nhận origin span có tồn tại không.
4. Metrics pending queue/CPU/DB pool origin.
5. HTTP client total deadline, proxy timeout, server timeout và retry policy.
6. Kiểm tra status/headers cho biết source của lỗi nếu gateway cung cấp trường tin cậy; không dựa vào mỗi 504.

**Không kết luận “origin trả 504” chỉ vì caller thấy 504.** Một gateway có thể tự phát status đó khi backend không đáp ứng kịp.

## 29. Tình huống E: chỉ HTTP/2 requests lỗi theo đợt

**Triệu chứng**: sau đổi cấu hình load balancer, một phần requests JDK HttpClient/Netty báo lỗi HTTP/2 stream; HTTP/1.1 thử nghiệm có vẻ ổn.

Bằng chứng cần thu:

- Protocol negotiation H1/H2 của từng request (hoặc tỉ lệ theo sample).
- HTTP/2 SETTINGS/GOAWAY/RST_STREAM errors theo mức observability được cấp phép.
- Active streams và stream concurrency limit.
- Số requests đồng thời, body size, flow-control backpressure.
- TCP resets, retransmission rate, idle connection lifetime.
- Proxy termination và backend protocol.

Thử có kiểm soát bằng `curl --http1.1` và `curl --http2` (nếu build có H2), nhưng **một request lẻ không chứng minh stream concurrency**. Để tái hiện lỗi, dùng staging fixture hoặc canary load trong giới hạn đã được phê duyệt, không stress toàn production.

Nếu chỉ H2 lỗi, hướng điều tra là ALPN/gateway H2 config, SETTINGS limits, stream reset lifecycle và library version mismatch. Không mặc định tắt H2 vĩnh viễn; có thể chọn H1 rollback tạm thời nếu chứng minh cải thiện và đáp ứng SLO, rồi điều tra gốc.

## 30. Mẫu runbook incident có thể áp dụng

~~~text
INCIDENT:
  Incident ID:
  UTC start/end:
  Environment / region / node / Pod:
  Dependency + operation + URI template:
  User impact / affected rate / SLO:

SCOPE:
  Client library + version:
  JDK + curl versions, curl TLS/HTTP2 features:
  Proxy / LB / mesh path:
  Negotiated protocol:
  Effective connect/read/response/overall timeouts:
  Retry max attempts, backoff and deadline:

EVIDENCE:
  Curl exit code and HTTP status:
  Curl DNS/TCP/TLS/TTFB/total/bytes:
  App attempt/error category and total operation time:
  Pool active/idle/pending and acquire latency:
  Server/proxy access log at same UTC time:
  DNS status / TCP counters / GC/CPU:
  Correlation/trace reference (no raw secret):
  Data integrity/response body completion:

HYPOTHESIS:
  Likely failure phase:
  Supporting evidence:
  Contradicting evidence:
  Unknowns / sampling limitations:

ACTION:
  Mitigation:
  Owner:
  Rollback criteria:
  Changes deployed:
  Verification window + observations:

FOLLOW-UP:
  Root cause:
  Detection gap:
  Test to prevent regression:
  Documentation/alert to update:
~~~

Mục tiêu là làm một incident report đủ dữ kiện để người khác **tái hiện lập luận**, không chỉ thấy câu “Network chậm”. Không đưa raw URL/query/token vào runbook; nếu cần forensic evidence chứa dữ liệu nhạy cảm, lưu ở hệ thống bảo vệ và đặt reference có quyền hạn.

### Điều kiện chứng minh mitigation hiệu quả

- Error rate và timeout rate giảm theo đúng dependency/operation.
- p95/p99 operation/pool wait/TTFB/body completion cải thiện.
- Retransmits/resets hoặc TLS errors giảm nếu đó là giả thuyết ban đầu.
- Không tăng duplicate side effects, retries và upstream load.
- Resource usage và queue trở lại mức an toàn.
- Quan sát đủ lâu sau canary để tránh tình cờ do traffic giảm.

## 31. Logging policy và privacy trong sự cố kéo dài

Khi hệ thống đang lỗi, nhóm vận hành thường muốn “bật tất cả logs”. Cách đó nguy hiểm:

- HTTP trace/verbose có thể in Authorization, Cookie, Proxy-Authorization hoặc body chứa PII.
- Signed URL chứa query token dễ bị copy qua ticket/chat.
- Connection/stream IDs là high-cardinality data; không làm metric labels.
- Debug logs ở tải lớn có thể làm tình trạng CPU/disk/network nặng hơn.
- Access logs có thể chứa full path, user ID hoặc IP cá nhân.
- Exception messages của các HTTP client có thể chứa URL hoặc hostname riêng.

**Chính sách đề xuất:**

1. Bắt đầu bằng low-cardinality structured logs và metrics.
2. Chỉ tăng log level cho dependency/operation được phê duyệt, với sampling và thời gian hiệu lực.
3. Dùng allowlist fields thay vì redact sau khi đã ghi mọi dữ liệu.
4. Nếu buộc phải capture request/response, kiểm tra legal/privacy/security approval và storage encryption.
5. Không ghi request body cho auth/payment/PII APIs trừ quy trình điều tra được ủy quyền đặc biệt.
6. Tự động tắt debug sau incident; xác minh volume logs giảm.
7. Audit ai đã truy cập/lưu/xóa sensitive diagnostic data.

### Metric tags phải ổn định

Nên: `dependency=catalog`, `operation=product.lookup`, `uri=/v1/products/{productId}`, `errorCategory=CONNECT_TIMEOUT`.

Không nên: `uri=/v1/products/791124`, `traceId=...`, `tenantId=...`, `exceptionMessage=...`, `url_effective=...`. Metrics cardinality explosion không giúp debug nhanh hơn mà có thể làm chính hệ thống observability suy giảm giữa incident.

## 32. Những sai lầm phổ biến trong điều tra HTTP client

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `curl -I` để kết luận GET chậm | HEAD có thể khác GET, không tải body | Dùng GET an toàn và đo body |
| Dùng `curl -v` rồi đăng toàn bộ lên ticket | Rò header, cookies, URL/token | Ưu tiên `--write-out`, redact tại nguồn |
| Chỉ nhìn `time_total` | Không biết pha lỗi | Ghi DNS/connect/TLS/first/total |
| Cộng tất cả `time_*` | Đếm trùng mốc cộng dồn | Chỉ trừ mốc tương thích |
| Thấy `time_appconnect=0` kết luận TLS hỏng | HTTP/reuse không handshake TLS mới | Xem protocol và reuse |
| Thấy `response_code=000` cho rằng HTTP 000 | Không có status | Đọc exit code/error phase |
| Thấy curl exit 0 coi business success | HTTP 4xx/5xx có thể exit 0 | Đọc status riêng |
| Dùng `--insecure` làm mitigation | Rủi ro MITM | Sửa truststore/SAN/SNI/mTLS |
| Curl từ laptop khác Pod, kết luận hạ tầng khỏe | Path khác | Test ở cùng namespace/egress |
| Ép IP bằng `--resolve` rồi kết luận DNS hỏng | Có thể khác proxy/LB route | Đối chiếu network path |
| Gộp 504 thành lỗi origin | Gateway có thể tự trả 504 | Đọc gateway/origin logs |
| Chỉ log lỗi attempt cuối | Mất lịch sử retries | Log attempts + overall |
| Tăng read timeout khi pool pending cao | Không chữa queue/leak | Đo acquire wait, fix ownership |
| Bỏ qua body sau HTTP 200 | Lưu dữ liệu cắt cụt | Consume, verify length/hash |
| Retry POST sau reset | Duplicate side effects | Idempotency/reconciliation |
| Chỉ nhìn `ss` một lần | Snapshot bỏ qua lỗi ngắn | Đo rates/time series |
| Dùng TCP retransmits toàn node để kết luận từng Pod | Sai phạm vi attribution | Kết hợp per-workload/network data |
| In nguyên proxy env var | Có thể lộ credential | Chỉ ghi trạng thái/nhóm cấu hình |
| Gắn trace ID làm metric tag | Nổ cardinality | Trace ID trong logs/traces |
| Mở packet capture toàn traffic | Rủi ro bảo mật và tăng disk | Scope, ACL, time limit, approval |
| Nhầm curl retry budget với app deadline | Thời gian thực tăng nhiều lần | Ghi retries và max tổng |
| Không kiểm tra clock skew/sampling | Correlation sai | Chuẩn hóa UTC, note sampling |
| Thay nhiều config cùng lúc | Không biết thay đổi nào hiệu quả | Một hypothesis/experiment |
| Tắt HTTP/2 vì một request lỗi | Bỏ qua root cause | H1/H2 controlled test + rollback |

## 33. Ma trận xác minh theo giai đoạn

| ID | Giai đoạn | Fault giả lập | Dữ kiện bắt buộc |
| --- | --- | --- | --- |
| D01 | DNS | Resolver timeout | curl DNS, resolver metrics |
| D02 | DNS | NXDOMAIN | Exit code, A/AAAA và cache |
| C01 | TCP | Refused port | Exit 7, listener/route |
| C02 | TCP | SYN drop | Connect timeout, SYN retransmits |
| C03 | TCP | IPv6 path broken | So `--ipv4`/`--ipv6` |
| P01 | Proxy | 407 CONNECT | Proxy logs/config, không lộ auth |
| T01 | TLS | Invalid trust chain | Exit 60, JVM SSL exception |
| T02 | TLS | Missing SNI/SAN | Host, cert SAN, ALPN |
| T03 | TLS | Client cert rotated | Connection reuse và secret reload |
| H01 | Headers | Server accept rồi im lặng | TTFB, server queue |
| H02 | HTTP | 429 Retry-After | Status, retry budget |
| H03 | HTTP | Gateway 504 | Gateway/upstream timing |
| H04 | HTTP | Redirect loop | `num_redirects`, egress/security |
| B01 | Body | Slow trickle | `time_total` vs TTFB |
| B02 | Body | Content-Length thiếu byte | Curl exit/framing, actual bytes |
| B03 | Body | Hash mismatch | Không publish; integrity logs |
| B04 | Body | Cancel giữa stream | Body cleanup/pool release |
| R01 | Retry | 503 rồi 200 | Attempts và total deadline |
| R02 | Mutation | POST commit rồi reset | Không replay mù quáng |
| L01 | Pool | maxConnections đạt ngưỡng | Pending acquire vs curl timings |
| L02 | HTTP/2 | MAX_CONCURRENT_STREAMS nhỏ | Active/pending streams và settings |
| O01 | JVM | GC pause trùng timeout | JFR/GC/CPU và operation timing |

Dùng WireMock/MockWebServer, local TLS server, raw TCP fixture hoặc fault proxy trong **test environment được ủy quyền**, không chạy load/fault injection vào production bất ngờ. Không cố mô phỏng connect timeout bằng một địa chỉ IP ngẫu nhiên “không tồn tại” vì route/firewall/VPN khiến kết quả không ổn định.

## 34. Checklist trực sự cố trong 15 phút đầu

- [ ] Xác định mức độ ảnh hưởng, dependency, operation và time window UTC.
- [ ] Kiểm tra có nguy cơ duplicate mutation/payment hoặc dữ liệu body bị cắt không.
- [ ] Ghi status HTTP riêng với transport exception/exit code.
- [ ] Chọn GET/health endpoint **được phép**; không tạo side effect.
- [ ] Đo curl với timeout, output không body, write-out fields hữu hạn.
- [ ] Ghi protocol negotiated, IP family và proxy presence.
- [ ] Phân tích DNS, connect, TLS, TTFB và total theo mốc cộng dồn.
- [ ] So sánh từ cùng Pod/namespace/host hoặc ghi rõ khác biệt path.
- [ ] Đọc app attempt logs, overall operation time, retries và fallback.
- [ ] Đọc pool active/idle/pending, stream limits và cancellation metrics.
- [ ] Xem gateway/origin logs, không suy source lỗi chỉ từ status 504.
- [ ] Kiểm tra JVM GC/CPU và network retransmission rate đúng khoảng thời gian.
- [ ] Với body incomplete, không publish artifact; xác minh size/checksum.
- [ ] Không để token, Cookie, signed URL, PII hoặc full body lọt vào ticket/log.
- [ ] Chọn mitigation reversible; có người sở hữu và rollback criteria.
- [ ] Sau mitigation, xác nhận metrics phục hồi trong traffic thực/canary.
- [ ] Tắt debug/capture khi hoàn tất và lưu forensic evidence theo policy.

## 35. Bài tập thực hành

**Tình huống:** Dịch vụ tổng hợp đơn hàng dùng Spring WebClient gọi Inventory API. Trong 20 phút, p99 tăng từ 300 ms lên 4 giây và 3% requests timeout. Một operator chạy curl từ laptop được `time_total=0.15s, HTTP 200`. Trong Pod ứng dụng:

~~~text
curl:
  http=200 dns=0.009 connect=0.040 tls=0.085
  first=0.170 total=0.190

WebClient:
  request overall p99=4,050ms
  pool pending acquire p99=1,700ms
  HTTP attempts avg=1.6
  503 response rate=2.1%
  active connections near pool max
  occasional RESPONSE_INCOMPLETE
~~~

**Yêu cầu:**

1. Giải thích vì sao curl laptop chưa loại trừ lỗi network/proxy/Pod.
2. Chỉ ra ít nhất ba giai đoạn lỗi đang có dấu hiệu.
3. Giải thích khác nhau giữa app overall p99 và curl time_total.
4. Thiết kế lệnh curl an toàn từ Pod, không xuất response body/Authorization.
5. Đặt ba giả thuyết ưu tiên và bằng chứng xác minh từng giả thuyết.
6. Đề xuất thay đổi có thể rollback mà không làm upstream quá tải.
7. Viết mẫu structured log có dependency/operation/status/errorCategory/attempt/elapsedMs.
8. Phân biệt 503 của upstream với timeout của pool và incomplete body.
9. Đề xuất cách kiểm thử trước khi thay config production.
10. Đề xuất điều kiện xác minh phục hồi theo SLO.

**Hướng giải:** Curl từ laptop khác proxy/network namespace nên không đại diện cho Pod. Kết quả Pod cho thấy network/TLS nhanh ở một transfer, nhưng pool acquire đang chậm; retry attempts >1 làm overall latency tăng, 503 là status lỗi thật và RESPONSE_INCOMPLETE xuất hiện sau headers. Cần xem concurrency, pool active/idle/pending, body release, client timeout budget, upstream capacity và gateway logs. Mitigation có thể gồm giảm in-flight concurrency, giới hạn retries, xử lý leak hoặc sửa pool sizing sau khi đo; không mặc định tăng maxConnections nếu server đang quá tải. Verify bằng p95/p99, queue, error rate, server load và integrity, không chỉ một lệnh curl tốt.

## 36. Câu hỏi tự kiểm tra

1. Vì sao một “HTTP timeout” chưa nói rõ lỗi ở giai đoạn nào?
2. curl `time_namelookup`, `time_connect` và `time_starttransfer` là mốc hay khoảng riêng biệt?
3. Vì sao không cộng tất cả biến `time_*` để có `time_total`?
4. `response_code=000` có phải HTTP status hợp lệ không?
5. curl exit 0 có chứng minh HTTP response là 2xx không?
6. `--connect-timeout` khác `--max-time` ở điểm nào?
7. `--max-time 10` có luôn chặn tất cả retries trong 10 giây không?
8. Vì sao `time_appconnect=0` không mặc định là TLS failed?
9. `--resolve` kiểm tra giả thuyết nào, và vì sao không thay thế giải pháp DNS lâu dài?
10. Vì sao một curl request đơn lẻ không chứng minh tình trạng HTTP/2 active streams?
11. Cần ghi những trường nào trong outbound HTTP structured log?
12. Vì sao không ghi full URL, query, Authorization và raw exception message?
13. curl nhanh còn Java chậm, bước nào giúp xác định pool wait?
14. Vì sao nhận HTTP 200 không chứng minh file đã hoàn chỉnh?
15. Nếu gateway trả 504, có thể kết luận origin application trả 504 không?
16. Vì sao JVM và curl có thể cho kết quả TLS khác nhau?
17. `SYN-SENT`/retransmits tăng có tự chứng minh đúng một API bị lỗi không?
18. Vì sao phải so cùng UTC window và network namespace?
19. Khi POST bị mất response sau commit, retry có rủi ro gì?
20. Vì sao `curl -v`/`--trace-ascii` cần quyền hạn và redaction?
21. Khi nào dùng packet capture thay vì curl/metrics?
22. Điều gì chứng minh mitigation đã hiệu quả?

**Đáp án gợi ý:** (1) Nó có thể xảy ra ở DNS, TCP, TLS, pool, headers, body hoặc overall operation. (2) Mốc cộng dồn. (3) Sẽ đếm trùng thời gian. (4) Không; chưa có status. (5) Không; HTTP 4xx/5xx thường vẫn có curl exit 0 khi không dùng fail flags. (6) Connect phase vs một transfer tổng. (7) Không; retry có thể reset transfer timer, cần retry budget. (8) HTTP không TLS hoặc reused connection/chưa tới pha TLS. (9) Thử một IP cụ thể bỏ qua DNS cho hostname, không giải quyết service discovery lâu dài. (10) Một transfer không tạo stream concurrency. (11) Dependency, operation, URI template, attempt, status hoặc null, error category, elapsed/overall, trace correlation. (12) Privacy, security và cardinality. (13) Pool active/pending/acquire metrics từ chính connector. (14) Body có thể bị cắt, sai length/hash hoặc parser lỗi. (15) Không; gateway có thể tự phát. (16) CA/truststore, SNI, proxy, mTLS, TLS backend. (17) Không; cần time series/per-destination evidence. (18) Tránh so các đường đi/times khác nhau. (19) Duplicate side effects. (20) Có thể lộ headers/body/credentials. (21) Khi không đủ bằng chứng và được phê duyệt, scope hẹp. (22) Error rate/tail latency/queue/integrity phục hồi trên traffic/canary phù hợp.

## Tài liệu tham khảo

- [curl — Everything curl: available --write-out variables](https://everything.curl.dev/usingcurl/verbose/all-variables.html): ý nghĩa các mốc timing, protocol, response code và connection count.
- [curl — Command-line manual](https://curl.se/docs/manpage.html): `--connect-timeout`, `--max-time`, `--write-out`, `--resolve`, `--http2`, `--verbose` và redaction warnings.
- [curl — FAQ](https://curl.se/docs/faq.html): HTTP 4xx/5xx không mặc định tạo curl error; `--fail` và timeout semantics.
- [curl — Exit Codes](https://everything.curl.dev/cmdline/exitcode.html): mapping curl exit codes khi xử lý transport errors.
- [curl — Timeouts](https://everything.curl.dev/usingcurl/timeouts.html): connection, transfer và low-speed timeouts.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP status, request methods, idempotency và message semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing, Content-Length và chunked transfer coding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): multiplexing, stream reset, GOAWAY và flow control.
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): client observation, URI template, low/high-cardinality key-values.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): Spring RestClient/WebClient integration.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection pool, timeouts, HTTP/2 và transport metrics.
- [Oracle Java — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): JDK HTTP client, protocol và response handling.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/): telemetry cho HTTP client/server, traces và metrics.

**Ghi nhớ:** `curl` cho biết một HTTP transfer trải qua các mốc DNS, TCP, TLS, chờ byte đầu và body như thế nào; **logs có cấu trúc** cho biết application đã làm gì, gồm pool wait/retry/decode; **network/JVM/server metrics** xác nhận điều gì thực sự xảy ra trên đường đi. Khoanh vùng theo *giai đoạn và bằng chứng*, không theo một error string. Mọi phép đo phải giữ nguyên TLS verification, hạn chế credentials/PII, và được đối chiếu đúng thời gian, network path, protocol cùng tải thực tế.




