# Khoanh vùng QUIC hoặc HTTP/3 khi UDP bị chặn hoặc giới hạn

Một trang web vẫn mở được bằng HTTPS nhưng tải chậm khi ở mạng văn phòng hoặc VPN. Trình duyệt thử HTTP/3, chờ quá lâu rồi chuyển sang HTTP/2; ở mạng di động thì HTTP/3 hoạt động ngay. Có thể **UDP bị chặn**, một firewall hoặc NAT **hết trạng thái theo thời gian**, đường truyền **giới hạn lưu lượng UDP**, hoặc gói QUIC lớn bị ảnh hưởng bởi **MTU/Path MTU Discovery**. Tuy nhiên cũng có thể server không hỗ trợ HTTP/3, TLS/ALPN thất bại, client không tương thích, DNS chọn IP khác, hay ứng dụng thực ra chưa hề thử QUIC.

Bài thuộc chương **UDP và QUIC** của module `NETWORK_TROUBLESHOOTING`. Ta đi từ triệu chứng, phạm vi ảnh hưởng và phép thử có kiểm soát đến thu packet, counter, log và số liệu ứng dụng. Mục tiêu là chứng minh **QUIC/HTTP/3 lỗi tại ranh giới nào và theo cơ chế nào**, không đổi firewall, tắt HTTP/3 hoặc tăng timeout theo phỏng đoán.

## Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt UDP, QUIC, TLS 1.3 trên QUIC, HTTP/3 và HTTPS qua HTTP/2/TCP.
2. Nhận biết khi nào HTTP/3 thật sự được thử, được chọn, bị fallback hoặc bị vô hiệu hóa; không đồng nhất “URL HTTPS” với “TCP/443”.
3. Kiểm tra có đối chứng các đường **UDP/443/QUIC**, **TCP/443/HTTPS**, IPv4/IPv6, VPN và mạng khác.
4. Đọc được dấu vết QUIC Initial, Handshake, Retry, Version Negotiation, short-header packets, connection ID, packet loss/timeout với giới hạn của packet capture mã hóa.
5. Phân biệt **DROP/REJECT**, mất đường phản hồi, NAT idle timeout, rate limiting/policing, congestion, Path MTU, server không hỗ trợ và lỗi HTTP/3 ứng dụng.
6. Sử dụng `curl` có HTTP/3, `tcpdump`/Wireshark, `ss`, log gateway và telemetry QUIC để thu bằng chứng.
7. Lập biên bản nguyên nhân và xác minh bằng tỷ lệ thành công, thời gian kết nối, fallback, retransmission và chất lượng request thật.

> **Phạm vi an toàn:** IP `203.0.113.20`, `198.51.100.25`, `192.0.2.53` và hostname `api.example.test` là ví dụ. Chỉ chạy lệnh trên mạng/dịch vụ được phép, giới hạn thời gian và lưu lượng thử. Không chủ động gửi UDP flood, quét port hàng loạt, vô hiệu hóa firewall doanh nghiệp hay giải mã traffic người dùng khi chưa được phê duyệt.

## 1. QUIC và HTTP/3 nằm ở tầng nào?

Sơ đồ hai cách truy cập cùng một origin HTTPS:

```text
                    https://api.example.test/health
                                  |
             +--------------------+--------------------+
             |                                         |
       HTTP/3 (nếu hỗ trợ)                      HTTP/2 hoặc HTTP/1.1
             |                                         |
       QUIC streams / QUIC transport                    TCP streams
             |                                         |
       TLS 1.3 tích hợp trong QUIC                 TLS trên TCP
             |                                         |
          UDP (thường :443)                       TCP (thường :443)
             |                                         |
                       IP / Routing / Firewall / NAT
                                  |
                              Server / CDN
```

**UDP** là giao thức datagram, không có TCP three-way handshake, không tự quản lý delivery, ordering hoặc retransmission. **QUIC** chạy trên UDP nhưng tự cung cấp cơ chế thiết lập phiên bảo mật, đánh số packet, ACK, phát hiện mất packet, kiểm soát nghẽn, stream multiplexing và quản lý kết nối. **HTTP/3** là ánh xạ ngữ nghĩa HTTP lên QUIC streams, không phải “HTTP/2 chạy trên UDP”.

Các hệ quả:

- UDP socket có thể gửi packet nhưng **không có phản hồi** từ server: việc send thành công không chứng minh QUIC handshake hoàn tất.
- QUIC có ACK và retransmission **ở tầng QUIC**; đừng tìm TCP SYN/SYN-ACK hoặc TCP retransmission trong một HTTP/3 connection.
- TLS 1.3 handshake được QUIC mang qua các CRYPTO frames, không phải các TLS records truyền qua TCP như HTTPS thông thường.
- Nhiều HTTP request có thể chia một QUIC connection qua các streams riêng. QUIC giảm head-of-line blocking **giữa các stream** do mất packet ở lớp transport so với TCP connection multiplexed, nhưng ứng dụng vẫn chịu RTT, loss, CPU và congestion.
- QUIC hỗ trợ connection ID để duy trì logic kết nối khi địa chỉ/port có thể thay đổi theo quy tắc migration và path validation; điều này **không bảo đảm** mọi NAT/VPN/firewall đều hỗ trợ thay đổi đường đi.
- HTTP/3 dùng port UDP do endpoint/Alt-Svc chỉ ra; **UDP/443 là thông dụng, không phải bắt buộc trong mọi triển khai**.

### 1.1. Vì sao TCP/443 thành công không chứng minh UDP/443 khỏe?

Firewall thường đánh giá §protocol=TCP§ và §protocol=UDP§ theo các state/policy khác nhau. Một proxy có thể chặn UDP nhưng cho phép HTTPS/TCP. Trên một đường có ECMP/load balancing, UDP flow và TCP flow có thể được hash đến nhánh khác.

Bởi vậy, kết quả:

```text
ping VIP                  success
TCP connect to VIP:443    success
HTTPS over HTTP/2         200 OK
HTTP/3 over QUIC/UDP443   timeout
```

**không mâu thuẫn**. Nó cho thấy đường HTTP/3 cần điều tra riêng, **chưa xác định nguyên nhân** là firewall, QUIC server, DNS hay TLS.

### 1.2. UDP “mở cổng” nghĩa gì?

Không có TCP SYN/SYN-ACK cho UDP. Lệnh kiểm tra UDP bằng `nc -u -z` có thể chỉ biết không có ICMP lỗi tức thời; nhiều biến thể netcat báo “succeeded” dù không nhận một response QUIC hợp lệ. Vì vậy để chứng minh QUIC/HTTP/3 hoạt động, **phải gửi request HTTP/3 thực và xác minh kết quả**, không dùng UDP port checker làm kết luận.

## 2. HTTP/3 được phát hiện và lựa chọn như thế nào?

Client có thể biết HTTP/3 khả dụng bằng cơ chế như:

1. **Alt-Svc:** response HTTPS qua HTTP/1.1/HTTP/2 quảng bá endpoint thay thế, ví dụ `Alt-Svc: h3=":443"; ma=3600`.
2. **DNS HTTPS/SVCB record:** có thể cung cấp thông tin ALPN và endpoint theo khả năng client.
3. **Thông tin cấu hình/kết nối trước đó:** cache Alt-Svc hoặc chính sách của ứng dụng, hoặc test buộc HTTP/3.
4. **Hỗ trợ của client/server:** build HTTP library, TLS/QUIC stack, ALPN tương ứng, certificate và khả năng mạng.

Việc response chứa `Alt-Svc: h3=":443"` chỉ nói origin **quảng bá** khả năng HTTP/3; không chứng minh browser đã lập QUIC connection thành công. Ngược lại, browser có thể sử dụng thông tin đã cache và thử QUIC dù response hiện tại bạn vừa xem không có header đó.

### 2.1. Phân biệt thử, chọn và fallback

| Hiện tượng | Bằng chứng cần có | Kết luận thận trọng |
|---|---|---|
| Server quảng bá `h3` qua Alt-Svc | HTTP response header | Có quảng bá, chưa chứng minh dùng HTTP/3 |
| Client bắt đầu QUIC Initial | Packet/log client có UDP datagram QUIC phù hợp | Client đã thử thiết lập QUIC, chưa chứng minh hoàn tất |
| QUIC handshake hoàn tất | Client QUIC log, packet tiến trình, kết quả ứng dụng | Transport đã thiết lập theo góc nhìn client |
| Response qua HTTP/3 | Client báo phiên bản HTTP/3 và nhận HTTP response hợp lệ | HTTP/3 hoạt động cho lượt test này |
| Client fallback sang TCP | Log cho thấy QUIC attempt và một phiên TCP thay thế | Có fallback; phải tìm nguyên nhân QUIC attempt thất bại |
| HTTP/2 hoạt động nhưng không có QUIC attempt | Không thấy QUIC và cấu hình client cho phép HTTP/2 | Có thể client không hỗ trợ/không được quảng bá/chưa thử QUIC |

**Quan trọng:** một lần tải trang thành công trên browser **không đủ chứng minh HTTP/3 đang chạy**; trình duyệt có thể im lặng fallback. Muốn kết luận phải quan sát protocol được chọn.

### 2.2. Tránh nhầm ALPN

HTTP/3 sử dụng token ALPN như `h3` trong QUIC/TLS; HTTP/2 qua TLS/TCP thường sử dụng `h2`. Lỗi ALPN/cipher/TLS/certificate có thể khiến QUIC không thành công **dù UDP datagram vẫn đi đến server**. Do đó cần xem log HTTP/3/QUIC stack chứ không chỉ bộ đếm firewall.

## 3. Bước đầu quan trọng nhất: thiết kế phép thử cùng đích, khác transport

Chọn **một hostname và một endpoint** đang có lỗi, ghi IP được sử dụng và đường proxy/VPN. Tách hai phép thử:

- **Đối chứng HTTPS/TCP:** gửi cùng URL bằng HTTP/1.1 hoặc HTTP/2 trên TCP; xác minh HTTP status và thời gian.
- **HTTP/3 bắt buộc:** dùng client có khả năng HTTP/3, không cho phép fallback; xác minh đúng HTTP version và request response.

Nếu DNS trả nhiều IP hoặc CDN phân phối khác nhau, hai lượt test không cùng endpoint là biến gây nhiễu. Với quyền truy cập và môi trường phù hợp, có thể dùng `--resolve` để buộc cùng IP cho phép thử **kết nối trực tiếp**, vẫn giữ hostname để xác minh TLS/SNI.

### 3.1. Xác định curl có hỗ trợ HTTP/3

```bash
# Chỉ đọc thông tin công cụ, không tạo traffic mạng
curl -V
```

Tìm tính năng hỗ trợ HTTP/3 trong phần `Features` và/hoặc thông tin build tương ứng; tên/tính năng phụ thuộc phiên bản. **Nếu không có HTTP/3 support, lỗi `curl --http3-only` có thể do client không hỗ trợ**, không phải UDP trên đường bị chặn. Nên ghi cả version của curl và thư viện QUIC/TLS nếu công cụ công bố.

### 3.2. Phép thử bắt buộc HTTP/3

```bash
# Trên hệ có curl hỗ trợ HTTP/3; endpoint minh họa
curl --http3-only -v \
  --connect-timeout 5 --max-time 20 \
  -o /dev/null \
  -w 'remote=%{remote_ip} http_version=%{http_version} code=%{http_code} connect=%{time_connect} total=%{time_total}\n' \
  https://api.example.test/health
```

`--http3-only` yêu cầu HTTP/3 và **không fallback sang HTTP/2/TCP** cho request đó. Vì vậy kết quả thất bại là dấu hiệu hữu ích để điều tra QUIC, nhưng có thể do server/client/TLS/protocol chứ chưa đủ nói “UDP bị chặn”.

`http_version` trong output giúp kiểm tra protocol thực sự được chọn; cùng với verbose log, HTTP status và remote IP. Các thời gian do `curl -w` công bố được định nghĩa theo cột mốc của từng giao thức; **không suy máy móc** `time_connect` của QUIC tương đương TCP SYN-to-SYN-ACK hoặc lấy `time_appconnect` làm TLS-over-TCP trên QUIC.

### 3.3. Đối chứng HTTPS/TCP bằng cùng URL

```bash
# Buộc HTTP/1.1 dùng TLS qua TCP; giữ URL và timeout tương đương
curl --http1.1 -v \
  --connect-timeout 5 --max-time 20 \
  -o /dev/null \
  -w 'remote=%{remote_ip} http_version=%{http_version} code=%{http_code} connect=%{time_connect} total=%{time_total}\n' \
  https://api.example.test/health

# Nếu muốn thử HTTP/2/TCP và build có hỗ trợ, phải kiểm chứng
# http_version trong output: --http2 có thể fallback về HTTP/1.1 theo ALPN/server.
curl --http2 -sS -o /dev/null --connect-timeout 5 --max-time 20 \
  -w 'remote=%{remote_ip} http_version=%{http_version} code=%{http_code} total=%{time_total}\n' \
  https://api.example.test/health
```

Cũng như mọi phép thử HTTPS, **không** dùng `-k`/`--insecure` để cố vượt lỗi chứng chỉ. Nếu server yêu cầu cookie/token, quyền hoặc header đặc biệt, cả hai phép thử phải dùng điều kiện tương đương được phép và tránh đưa secret lên log.

### 3.4. Giữ cùng IP khi cần phân biệt nhiều backend

```bash
# Chỉ áp dụng khi KHÔNG dùng forward proxy và IP được xác minh thuộc dịch vụ
curl --http3-only \
  --resolve api.example.test:443:203.0.113.20 \
  --connect-timeout 5 --max-time 20 -v \
  https://api.example.test/health

curl --http1.1 \
  --resolve api.example.test:443:203.0.113.20 \
  --connect-timeout 5 --max-time 20 -v \
  https://api.example.test/health
```

`--resolve` gắn hostname:port với IP trong phép thử của `curl`, **không thay authoritative DNS** hay hosts file toàn máy. Khi dùng forward proxy, proxy có thể tự phân giải origin; không mặc định `--resolve` buộc được IP mà proxy dùng.

**Lưu ý:** việc cùng IP giữa TCP và UDP không luôn tương ứng cùng backend nội bộ nếu load balancer thực hiện xử lý protocol khác nhau. Phải xác minh kiến trúc VIP/CDN và log protocol tương ứng.

## 4. Nắm trạng thái bình thường của QUIC trước khi tìm lỗi

### 4.1. QUIC packet không giống TCP SYN

Một lần thiết lập QUIC điển hình có thể chứa các packet trong những không gian số packet khác nhau:

```text
Client                                              Server
  |--- QUIC Initial (UDP, đủ kích thước tối thiểu) ---->|
  |<-- Initial / Handshake / có thể Retry --------------|
  |--- Initial / Handshake tiếp theo ------------------>|
  |<-- Handshake progress / handshake confirmation -----|
  |--- 1-RTT encrypted application data -------------->|
  |<-- 1-RTT encrypted application data ---------------|
                 HTTP/3 request/response
```

Sơ đồ chỉ minh họa: QUIC có thể gộp nhiều packet trong một UDP datagram và kết quả thực khác nhau theo version, Retry, address validation, 0-RTT và server. Không mặc định luôn có một packet riêng cho mỗi mũi tên.

Những dấu vết:

- **Initial:** packet header dài với thông tin như version và Connection ID; handshake khởi đầu. Client Initial datagram thường phải có **UDP payload ít nhất 1200 byte** theo yêu cầu QUIC v1, có padding khi cần.
- **Handshake:** tiến trình xác lập khóa; một số thông tin được mã hóa, không đọc được như plaintext HTTP.
- **1-RTT/short header:** traffic ứng dụng sau thiết lập; phần lớn thông tin nội dung được mã hóa.
- **Retry:** server có thể yêu cầu client chứng minh khả năng nhận packet tại địa chỉ đang dùng; không tự coi Retry là lỗi.
- **Version Negotiation:** server thông báo version phù hợp trong một số trường hợp; chỉ là dấu hiệu quá trình thương lượng, chưa phải “UDP bị chặn”.
- **CONNECTION_CLOSE:** QUIC frame thể hiện kết thúc theo transport hoặc application; không phải TCP RST.
- **Stateless reset:** cơ chế có thể được dùng khi endpoint mất state tương ứng; cần log/giải mã phù hợp để xác minh, không mặc định mọi UDP packet lạ là stateless reset.

### 4.2. Connection ID và NAT

QUIC sử dụng Connection ID (CID) để giúp nhận diện connection khi tuple mạng thay đổi. Tuy nhiên:

- CID **không được dùng như định danh người dùng** hoặc bằng chứng cố định cho mọi packet; endpoint có thể thay CID.
- NAT rebinding hoặc client đổi mạng có thể làm **source IP/port** thay đổi. QUIC có thể tiếp tục connection nếu path validation và chính sách cho phép.
- Một middlebox khóa connection vào 5-tuple cũ có thể chặn traffic sau khi tuple thay đổi.
- Một đường được bắt trước NAT và sau NAT có thể nhìn khác 5-tuple; cần log mapping và timeline.

Vì vậy khi chẩn đoán “mạng chuyển Wi-Fi→LTE thì HTTP/3 đứt”, hãy ghi CID/trạng thái connection, đường trước/sau, địa chỉ nguồn, log PATH_CHALLENGE/PATH_RESPONSE nếu stack công bố, chứ không chỉ kiểm tra ping.

### 4.3. Không có TCP SYN/ACK ở QUIC

Một lỗi phổ biến là chạy:

```bash
ss -tn '( dport = :443 )'
```

rồi không thấy TCP socket và kết luận “HTTP/3 chưa kết nối”. **HTTP/3 dùng UDP** nên không có TCP state ESTABLISHED. Trên Linux có thể xem UDP socket và process ở mức OS:

```bash
sudo ss -uanp
```

Nhưng UDP socket tồn tại **không đủ chứng minh QUIC handshake/HTTP request thành công**, vì trạng thái QUIC nằm ở user-space/library/application.

## 5. Các kiểu thất bại QUIC cần phân biệt

| Quan sát ban đầu | Giả thuyết | Phép thử ưu tiên | Không được suy ra |
|---|---|---|---|
| Client gửi QUIC Initial; không thấy UDP response; HTTPS/TCP khỏe | UDP bị drop, đường về lỗi, server không lắng nghe hoặc packet không được xử lý | Capture client/server hoặc trước/sau firewall, log ACL và QUIC listener | “Chắc chắn firewall chặn” khi chỉ có capture client |
| Initial đến server; server gửi response nhưng client không nhận | NAT/ACL/routing chiều về, mất packet, state UDP | Capture hai đầu cùng thời gian, NAT session mapping | Server không hỗ trợ QUIC |
| Initial đến server; server không gửi response | QUIC listener, anti-amplification, policy, server load/config, packet không hợp lệ | Server QUIC logs, packet size, TLS/ALPN, Retry | Tất cả UDP từ client bị chặn |
| Có UDP response, Retry/Handshake nhưng không hoàn tất | Handshake/config/version/TLS, MTU, loss, timeout | QUIC connection logs, pcap hai phía, TLS/cert config | Chỉ vì có response nên HTTP/3 hoạt động |
| HTTP/3 bắt đầu nhưng upload lớn timeout | Congestion/policing, PMTU, idle timeout, server/app | So size/load, ICMP PTB, retry/loss/RTT và gateway logs | DNS là nguyên nhân duy nhất |
| Chỉ nhiều connections đồng thời lỗi | UDP rate limit, NAT port/state pressure, server capacity | Per-second counters, connection rate và log quota | Cổng UDP hoàn toàn đóng |
| Sau idle 30–60 giây request đầu tiên lỗi | NAT/UDP state expiry, QUIC idle timeout hoặc stale connection pool | Timeline idle, CID/path, NAT/firewall log, reconnect | Mọi lần QUIC đều lỗi |
| Chỉ IPv6 lỗi, IPv4 QUIC khỏe | Route/ACL/PMTU IPv6 hoặc endpoint IPv6 | `curl -4/-6 --http3-only`, A/AAAA, route | Toàn bộ UDP/443 lỗi |
| Có HTTP/3 response 4xx/5xx | QUIC transport đã mang response ứng dụng | HTTP status/body/log request ID | Lỗi chặn UDP |
| Browser không thử HTTP/3 | Không quảng bá, không hỗ trợ hoặc policy disable | Browser netlog/Alt-Svc/HTTPS RR/client feature | Đường UDP đã được kiểm thử |

Một kết quả lỗi giống nhau (*timeout*) có thể có nhiều nguyên nhân. **Chỉ bằng chứng về packet và log ở ranh giới mới giúp định vị.**

## 6. UDP bị chặn khác UDP bị giới hạn

### 6.1. Chặn hẳn (DROP/REJECT)

Với **DROP**, firewall im lặng loại datagram: client có thể gửi QUIC Initial nhiều lần, không nhận phản hồi và hết timeout. Với **REJECT**, một thiết bị có thể phát ICMP Destination/Port Unreachable hoặc thông báo tương ứng. Không phải lúc nào client QUIC cũng hiển thị ICMP lỗi rõ trong log ứng dụng.

Một số thiết bị cho TCP/443 đi qua nhưng chặn UDP/443; browser có thể chờ hoặc chuyển sang HTTP/2. Nhiều mạng doanh nghiệp **cố ý** áp chính sách này khi cần kiểm tra lưu lượng qua HTTPS proxy; đó có thể là chính sách được chấp thuận, không phải bug cấu hình.

**Cần ghi rõ:** phía nào chặn (outbound từ client, inbound server, chiều phản hồi), đúng src/dst IP:port, protocol UDP, rule ID, counter và timestamp.

### 6.2. Giới hạn tốc độ (rate limiting, policing)

Đường UDP có thể không bị chặn hoàn toàn:

- Một QUIC handshake với ít gói thành công; lưu lượng lớn sau đó mất nhiều packet.
- Nhiều kết nối đồng thời gây vượt **packets per second** hoặc **bits per second** của policer.
- Thiết bị bảo mật giới hạn lượng packet UDP chưa được xác thực, hoặc trạng thái NAT.
- Ưu tiên xử lý/QoS khác nhau khiến UDP dễ bị drop khi đường bận.
- Dấu hiệu có thể chỉ xuất hiện trong giờ cao điểm hoặc sau khi đạt ngưỡng.

**Giới hạn không tự động là “UDP luôn chậm”.** QUIC có congestion control và phản ứng với loss; cần số liệu throughput, RTT, QUIC packet loss/retransmission, bandwidth, queue, drops và traffic load để xác định mức ảnh hưởng.

### 6.3. Server chống khuếch đại (anti-amplification) không phải policer của firewall

Trong QUIC, trước khi xác thực địa chỉ của client, server bị ràng buộc mức dữ liệu có thể phát tương quan với số byte nhận được (thường gọi **3× anti-amplification limit** trong QUIC v1). Nếu client Initial/Retry/Handshake bị mất hoặc kích thước trao đổi không phù hợp, server có thể chưa gửi thêm dữ liệu như client chờ.

Không nhầm tình huống này với mạng đặt UDP rate limit. Cần xem server QUIC state, chứng thực địa chỉ/Retry và byte received/sent; đối chiếu với capture, không chỉ đo một chiều.

### 6.4. Công cụ nc -u không đủ nhận diện policing

Gửi UDP datagram “thành công” ở API chỉ phản ánh việc kernel chấp nhận datagram cục bộ; không chứng minh datagram được chuyển tới ứng dụng QUIC. Không dùng `nc -u -z` hay công cụ UDP port-scan để quyết định tăng/giảm firewall rule. Hãy dùng HTTP/3 request thật và bằng chứng bộ đếm thiết bị.

## 7. Path MTU và gói QUIC Initial: triệu chứng đặc biệt

### 7.1. Vì sao Initial cần kích thước đủ lớn?

QUIC v1 yêu cầu client gửi UDP datagram chứa Initial ở kích thước **tối thiểu 1200 byte UDP payload** (có padding khi cần). Con số này không bao gồm IP/UDP header, và không nói mọi QUIC packet về sau đều phải 1200 byte.

Tình huống thường gặp:

- Mạng có tunnel/VPN làm MTU hữu hiệu nhỏ.
- Gói nhỏ (ICMP Echo hoặc TCP SYN) đi được nhưng gói QUIC Initial kích thước lớn hơn bị chặn/loss.
- Thiết bị chặn ICMPv4 Fragmentation Needed hoặc ICMPv6 Packet Too Big, cản trở phát hiện Path MTU.
- Thiết bị/NAT/firewall xử lý UDP fragmentation hoặc packet lớn khác với TCP.

**Đừng kết luận** một đường MTU quá nhỏ chỉ từ lỗi HTTP/3; còn có thể server không bật QUIC hoặc firewall chặn UDP.

### 7.2. Dấu vết phân biệt

| Kiểm tra | Nếu liên quan MTU | Nếu là UDP bị drop toàn bộ |
|---|---|---|
| Capture client | QUIC Initial rời host; có thể có retransmission và packet lớn | Initial vẫn có thể rời host |
| Capture trên chặng sau VPN | Packet lớn mất tại một ranh giới; packet nhỏ có thể qua | Hầu hết UDP/443 bị loại không phụ thuộc size |
| ICMP PTB/Frag Needed | Có thể xuất hiện ở điểm thích hợp, hoặc bị filter | Có thể không liên quan |
| QUIC data kích thước khác nhau | Một số kích thước qua, một số thất bại | Không có QUIC response hữu ích với mọi kích thước |
| Thay đổi tunnel/đường có kiểm soát | Hành vi thay đổi theo MTU thiết kế | Vẫn có thể lỗi nếu chính sách UDP khác |

Không lấy frame size trên capture host làm kích thước “trên dây” một cách tuyệt đối: offload, segmentation, tunnel encapsulation và capture point ảnh hưởng dữ liệu hiển thị. Cần dùng packet capture trên interface/điểm đo thực và xét MTU từng lớp.

### 7.3. Chặn tất cả ICMP là một sai lầm

Path MTU Discovery cần thông báo điều khiển phù hợp, đặc biệt ICMPv6 Packet Too Big trong IPv6. Bỏ toàn bộ ICMP để “bảo mật” có thể làm mất kết nối ứng dụng khi packet lớn. Cấu hình firewall phải phân biệt loại/code ICMP và chính sách mạng, không mở/đóng tất cả chỉ dựa vào ping.

## 8. NAT, conntrack và timeout UDP

### 8.1. NAT theo phiên và UDP idle timeout

Đối với UDP, firewall/NAT thường duy trì mapping theo thời gian hoặc state tracking, dù UDP không có TCP handshake. Mapping có thể hết hạn nhanh hơn mức ứng dụng cho phép nếu không có traffic trong một khoảng.

Ví dụ giả định:

```text
12:00:00 Client 10.20.4.18:53001 -> QUIC VIP:443
         NAT map 198.51.100.25:41007 -> VIP:443
         QUIC connection established
12:00:30 Không có lưu lượng ứng dụng
12:00:45 NAT mapping hết hạn theo policy
12:00:50 Client gửi 1-RTT QUIC packet
         NAT chọn mapping mới: 198.51.100.25:43009 -> VIP:443
         Server cần xử lý path change / validate hoặc không hỗ trợ
12:00:55 Client request timeout hoặc mở connection mới
```

Quan sát packet cho thấy client vẫn đang gửi UDP, nhưng server có thể nhận với source port mới. QUIC connection ID và path validation có thể giúp di chuyển; song middlebox hoặc application không nhất thiết duy trì được phiên.

### 8.2. UDP session pressure và mất port mapping

Với nhiều client sau một NAT lớn (CGNAT hoặc firewall doanh nghiệp), giới hạn state/port allocation có thể gây lỗi chỉ lúc tải cao. Những điều cần thu:

- Số UDP sessions/conntrack entries, occupancy so với capacity, drop/eviction counters.
- Idle timeout thực tế, mapping source/destination IP:port trước/sau.
- Tỷ lệ QUIC connection creation, timeout, Retry và path validation failure.
- Phân bố lỗi theo thời gian, subnet, client identity, thiết bị NAT.

Không tự giảm state timeout hoặc tăng session limit khi chưa có dữ liệu thiết bị và người sở hữu policy. Thay đổi có thể ảnh hưởng bảo mật và tài nguyên.

### 8.3. QUIC Connection ID không giải quyết mọi thay đổi

Connection ID hỗ trợ tiếp tục nhận diện kết nối khi tuple thay đổi, nhưng:

- Server có thể dùng CID mới, không phải một CID duy nhất xuyên suốt.
- Path migration phụ thuộc logic client/server, chính sách, validation và khả năng mạng.
- Một số đường không cho client nhận phản hồi tại tuple mới.
- Nếu connection state server đã hết hạn, client có thể phải thiết lập lại.

Vì thế “đang có CID nên QUIC phải tự hồi phục” là suy luận quá mức.

## 9. Quan sát gói tin QUIC: bắt ở đâu và đọc thế nào?

### 9.1. Capture có phạm vi trên Linux

Thay đúng interface (ví dụ `enp1s0`) và IP đã xác minh:

```bash
# Quan sát UDP/443 và thông báo ICMP cho đích minh họa.
# Giới hạn 100 packet; dùng -s 160 nếu chỉ cần header/sàng lọc.
sudo tcpdump -ni enp1s0 -tttt -vv -s 160 -c 100 \
  'host 203.0.113.20 and (udp port 443 or icmp or icmp6)'

# Quan sát độ dài UDP và hướng IP:port với packet đầy đủ nếu được duyệt
sudo tcpdump -ni enp1s0 -tttt -vv -c 80 \
  'host 203.0.113.20 and udp port 443'

# Xem UDP sockets/process, không suy QUIC connection state chỉ từ output
sudo ss -uanp
```

Vì QUIC thường mã hóa payload, `tcpdump` dạng text **không thể đọc HTTP request như plaintext**. Với UDP datagram chứa nhiều QUIC packets hoặc connection được mã hóa, Wireshark/QUIC decoder giúp nhận diện header, nhưng vẫn có giới hạn.

Nếu dùng VPN/tunnel, bắt gói tại **tunnel interface** và interface ngoài khi có quyền để xem QUIC đi vào tunnel, gói encapsulated, điểm mất. Capture trên Wi-Fi interface vật lý có thể chỉ thấy UDP/VPN outer traffic, không thấy QUIC inner packets.

### 9.2. Ma trận hai đầu: bằng chứng mạnh hơn một đầu

| Capture client | Capture server/gateway | Cách diễn giải |
|---|---|---|
| Client Initial gửi, không response | Server không thấy Initial | Nghi đường đi, firewall, NAT, sai IP hoặc capture point |
| Client Initial gửi, không response | Server thấy Initial, không gửi packet | Nghi QUIC listener, config, validation, CPU/quota hoặc packet bị từ chối |
| Client Initial gửi, không response | Server có gửi packet trở lại | Nghi chiều về/NAT/ACL/loss; kiểm tra packet có tới ranh giới không |
| Client thấy Retry, phát Initial mới, không hoàn tất | Server log token/validation thất bại | Cần xem Retry/cookie, source address, NAT/path và policy |
| Hai bên thấy gói UDP, HTTP/3 vẫn lỗi | Có QUIC errors trong logs | Không coi “UDP thông” = “HTTP/3 khỏe”; kiểm tra TLS/ALPN/HTTP |
| HTTP/3 dữ liệu qua được ở tải thấp, lỗi khi tải cao | Policer/drop counters tăng trong đúng cửa sổ | Hướng policing/congestion có cơ sở, nhưng vẫn cần kiểm tra server quota |
| Chỉ sau idle mới lỗi | Mapping/tuple đổi hoặc state bị loại | Điều tra NAT timeout và path migration/connection timeout |

Cần đảm bảo clock đồng bộ hoặc ghi độ lệch. Ở hai đầu NAT/LB, IP:port có thể khác; sử dụng mapping, timestamp và QUIC CID **khi phù hợp** để ghép packet. Không suy root cause chỉ vì một capture thiếu một packet khi công cụ báo packet capture drop.

### 9.3. Những gì Wireshark có thể và không thể thấy

Wireshark có thể nhận diện nhiều loại QUIC header/packet, version, Connection ID, packet length, hướng và thời gian; mức giải mã phụ thuộc QUIC version, thư viện, bí mật phiên và cấu hình. Nhiều phần của QUIC Handshake/1-RTT được mã hóa.

Khi người vận hành có **quyền trên chính client/server test**, có thể bật logging của QUIC stack như qlog, hoặc thu TLS key material bằng cơ chế được hỗ trợ để giải mã hợp lệ trong môi trường thử. **Không thu keylog/TLS secrets trên phiên người dùng hoặc production khi chưa có quy trình an toàn**. Các secret này có thể cho phép đọc nội dung nhạy cảm trong capture; cần lưu trữ/truy cập và xóa theo chính sách.

Các chỉ số đặc biệt hữu ích từ endpoint telemetry/qlog:

- Handshake start/completion/failed stage, TLS/ALPN/error code.
- QUIC packets sent/received/lost, RTT, PTO (Probe Timeout), ACK events, congestion window.
- Retry, Version Negotiation, transport errors, idle timeout.
- CID/path change, NAT rebinding, path validation success/failure.
- HTTP/3 stream creation, response status, request ID và thời gian hoàn tất.

Lưu ý: QUIC **retransmits information in new packets**, không phát lại cùng số packet cũ theo nghĩa TCP segment retransmission. Vì vậy đọc “QUIC packet loss” nên dựa trên QUIC ACK/loss detection của endpoint, không chỉ dò duplicate UDP payload.

## 10. Tracing và phép thử UDP tổng quát: những giới hạn

### 10.1. Traceroute tới UDP/443 không phải QUIC handshake

Một số công cụ hỗ trợ probe UDP với TTL/Hop Limit tăng dần. Tuy nhiên packet traceroute **không nhất thiết là QUIC Initial hợp lệ**. Nó có thể đi qua cùng UDP destination port mà bị firewall/DPI xử lý khác với QUIC thực hoặc được hash đường khác.

Nếu trace chỉ ra hop có `* * *`, điều đó chỉ nói không nhận phản hồi Time Exceeded trong cửa sổ. Router có thể rate-limit control plane nhưng vẫn forward QUIC bình thường. Không tuyên bố lỗi ở một hop dựa trên dấu sao đơn lẻ.

### 10.2. Test-NetConnection -Port trên Windows là TCP

```powershell
Test-NetConnection 203.0.113.20 -Port 443 -InformationLevel Detailed
```

Công cụ này kiểm tra **TCP**, không chứng minh UDP/443/QUIC được phép. Trên Windows, kiểm tra HTTP/3 bằng curl build có hỗ trợ hoặc browser diagnostics/QUIC client hợp lệ và ghi đúng protocol. `Get-NetUDPEndpoint` (nếu có) cho biết local UDP endpoints, không chứng minh server QUIC đã nhận request.

### 10.3. Lệnh ping cũng không thay được kiểm tra QUIC

ICMP Echo có thể thành công trong khi UDP/443 bị chặn; cũng có thể bị chặn trong khi QUIC khỏe. Một số gói ping nhỏ vẫn đi qua trong khi QUIC Initial 1200 byte hoặc datagram lớn gặp vấn đề MTU. Ping là một phép đo bổ sung về đường IP/RTT, không phải bằng chứng về ứng dụng HTTP/3.

### 10.4. Không dùng gói UDP tùy ý để “chứng minh port mở”

`nc -vzu`, gửi datagram rỗng hoặc traceroute UDP không tạo handshake QUIC hợp lệ. Một QUIC server có thể không đáp ứng datagram không hợp lệ theo thiết kế và firewall cũng có thể chỉ xử lý UDP theo rule/inspection đặc thù. Kết luận phải dựa vào **client QUIC hợp lệ và server/packet/log tương ứng**.

## 11. Quy trình chẩn đoán tám bước

### Bước 1 — Chốt triệu chứng và phạm vi ảnh hưởng

Ghi rõ:

- URL/hostname, IP đích, protocol HTTP/3 hay HTTP/2, status/error code và thời gian.
- Client/OS/browser/curl version, interface, VPN/proxy, IPv4/IPv6, mạng Wi-Fi/Ethernet.
- Tỷ lệ lỗi trong N lượt, timeout, percentile latency, tải cùng thời điểm.
- Có vấn đề trên mọi client, chỉ một mạng, một subnet, một edge/CDN, hoặc sau thời gian idle không?
- Có thay đổi firewall, gateway, CDN, DNS, TLS/QUIC version, deployment gần đây không?

**Triệu chứng chuẩn:** “Từ VPN văn phòng lúc 10:10–10:15, 18/20 lần `curl --http3-only` tới IP `203.0.113.20` timeout, còn 20/20 lần `curl --http1.1` tới cùng IP/URL nhận 200. Trên mạng đối chứng, 20/20 lần HTTP/3 thành công”. Câu này tốt hơn “Internet chậm”.

### Bước 2 — Xác minh có HTTP/3 attempt thật

Kiểm tra client hỗ trợ HTTP/3, Alt-Svc/HTTPS DNS record, browser policy và verbose output/netlog; ghi version thực sự được chọn. Một client tự fallback mà không log QUIC attempt **không chứng minh UDP đã thất bại**.

### Bước 3 — Chuẩn hóa phép thử

Sử dụng đúng cùng hostname, IP, cổng, họ địa chỉ, request và thời gian khi có thể. Ghi proxy/VPN. Test bắt buộc HTTP/3 và đối chứng HTTP/1.1/TCP, giới hạn timeout và số lượt; tránh dùng một lần thành công để kết luận hệ thống luôn ổn.

### Bước 4 — Quan sát trên client

Ghi QUIC Initial có rời máy không, local UDP source port, IP đích, response có về không; so route và firewall endpoint. Nếu client không phát Initial, kiểm tra chính client, policy, DNS, proxy và QUIC library trước khi đổ lỗi cho firewall giữa đường.

### Bước 5 — Quan sát tại đích và thiết bị trung gian

Đối chiếu packet client→server và server→client; xác định NAT mapping; tìm ACL log, policer counters, security inspection, drops, state table/idle timeout. So timestamp và 5-tuple/CID.

### Bước 6 — Phân biệt giai đoạn lỗi

- **Không đến server:** đường đi/firewall/NAT.
- **Đến server, không phản hồi:** server listener/policy/validation.
- **Có Retry/Handshake, không hoàn tất:** TLS/ALPN/version, packet loss/MTU, QUIC timeout.
- **Handshake xong, HTTP lỗi:** HTTP/3 stream, authentication, gateway/backend.
- **Lỗi khi tải lớn/giờ cao điểm:** congestion/policing/PMTU/capacity.
- **Lỗi sau idle/đổi mạng:** NAT timeout, CID/path migration, stale connection.

### Bước 7 — Lập giả thuyết có dự đoán và đối chứng

Ví dụ H1 “firewall drop UDP/443”: dự đoán rule counter tăng, Initial rời client nhưng không tới server; nếu server nhận đầy đủ mà gửi response thì H1 sai hoặc không đủ. H2 “server không bật QUIC”: dự đoán UDP packet đến đúng host nhưng listener/log không xử lý, và những client ở mạng khác cũng lỗi trên cùng endpoint. H3 “UDP policer”: dự đoán lỗi tương quan tốc độ packet hoặc tải, drop counter vượt ngưỡng.

### Bước 8 — Xác minh sau xử lý tại đúng tầng

Sau khi đội sở hữu phê duyệt sửa policy/config/timeout/MTU, lặp lại **HTTP/3 bắt buộc**, đối chứng TCP, response body/status, retry/latency/p99, packet loss, tỷ lệ fallback và các nhóm client. Không coi “ping được” hay “HTTP/2 vẫn 200” là xác nhận sửa xong HTTP/3.

## 12. Ca thực hành A: UDP/443 bị chặn theo policy, HTTPS/TCP khỏe

### 12.1. Mô tả và quan sát

Một tổ chức có firewall outbound cho phép HTTPS qua TCP/443, nhưng chủ động chặn UDP/443. Người dùng báo browser vào trang chậm vài giây, sau đó tải thành công. Trên client test có HTTP/3:

```text
10:00:00 curl --http3-only https://api.example.test/health
         -> QUIC connection timeout
10:00:20 curl --http1.1 https://api.example.test/health
         -> 200 OK, TLS verified, total 0.18 s

Client capture:
  QUIC Initial UDP/443 sent several times, no UDP response

Firewall:
  Rule OUT-UDP443-DROP; hit counter increased
  Source 10.20.4.18, destination 203.0.113.20, UDP/443
  Matching timestamps with client attempts

Server-side capture:
  no matching QUIC Initial
```

### 12.2. Kết luận từng mức

- **Có bằng chứng:** UDP/443 bị firewall drop tại đường thử; TCP/443 vẫn có HTTPS hoạt động.
- **Không có bằng chứng:** server QUIC bị lỗi hoặc tất cả người dùng bị ảnh hưởng cùng mức.
- **Ảnh hưởng ứng dụng:** HTTP/3 bắt buộc thất bại; browser có thể fallback sang TCP/HTTP/2, nhưng thời gian chờ và hành vi thay đổi theo browser/config.
- **Hành động:** xác minh policy tổ chức có cho phép QUIC không. Nếu chặn có chủ đích, tối ưu policy client/monitoring và đánh giá tác động fallback; không mở UDP/443 khi chưa có quyền và yêu cầu bảo mật.

### 12.3. Đối chứng quan trọng

Dùng cùng client và origin qua một đường mạng được phép có UDP/443. Nếu HTTP/3 thành công ở đường đối chứng, giả thuyết về sự khác biệt chính sách/đường mạng được củng cố. Tuy nhiên CDN có thể phân phối endpoint khác; phải ghi remote IP và thời điểm.

## 13. Ca thực hành B: QUIC Initial đến server nhưng handshake không hoàn tất

### 13.1. Dữ liệu giả định

```text
Client:
  UDP Initial -> 203.0.113.20:443 (payload >= 1200 B)
  Received server Initial / Handshake packets
  Received Retry at one attempt
  QUIC handshake deadline exceeded, no HTTP/3 response

Server:
  QUIC listener running
  Received Initial, emitted Retry/Handshake
  Logs: TLS ALPN mismatch or transport handshake error
Firewall:
  no UDP drop counters in observed window
```

### 13.2. Phân tích

Gói Initial và phản hồi đã qua được đường UDP trong các lượt quan sát, vì vậy **không phù hợp** với giả thuyết “UDP/443 bị chặn hoàn toàn”. Cần điều tra chi tiết handshake: QUIC version, ALPN h3, TLS certificate/SNI, client policy, Retry/address validation và log server. Một phản hồi Retry là hành vi hợp lệ của QUIC và chưa phải lỗi; lỗi xảy ra khi tiến trình sau đó không hoàn tất.

Nếu log server ghi ALPN mismatch thì nguyên nhân có thể thuộc **cấu hình client/server**, không nằm ở ACL UDP. Nhưng phải xác minh log tương ứng đúng connection/CID/source IP và thời điểm. Đừng tắt chứng chỉ TLS để làm kết nối “thành công”.

## 14. Ca thực hành C: HTTP/3 thành công khi ít tải, lỗi giờ cao điểm

### 14.1. Bối cảnh

Mạng tổ chức chỉ chậm vào khoảng 14:00–15:00. Cùng URL, IP và client:

| Khung giờ | HTTP/3 success | HTTP/1.1 success | UDP policer drops | QUIC loss/RTT |
|---|---:|---:|---:|---|
| 09:00–09:10 | 100/100 | 100/100 | 0 delta | Thấp và ổn định |
| 14:10–14:20 | 61/100 | 99/100 | +18.400 packet | QUIC loss/PTO và RTT tăng |
| 18:00–18:10 | 100/100 | 100/100 | 0 delta | Về baseline |

*Số liệu đều giả định.* Một counter tăng nhanh **và** HTTP/3 loss tăng cùng thời gian củng cố giả thuyết UDP bị giới hạn, nhưng còn cần xác minh policer áp đúng luồng.

### 14.2. Phép thử phân biệt

1. Đọc rule ID, class QoS và drop counters theo nguồn/đích/UDP port; so với thời gian tải.
2. Ghi số QUIC connections/packets per second và throughput tổng; xem ngưỡng policer là bps hay pps.
3. So tải trên link, queue congestion và CPU firewall/server; không tự quy mọi UDP drop cho rate-limit policy.
4. Quan sát một nhóm client đối chứng ngoài policer trong điều kiện được phép, cùng endpoint/IP.
5. Nếu điều chỉnh chính sách được phê duyệt, xác minh SLO, security impact và traffic fairness, không chỉ “nâng băng thông” theo cảm giác.

**Kết luận có giới hạn:** mức lỗi HTTP/3 tương quan với UDP drops do policer được quan sát, phù hợp với giả thuyết giới hạn lưu lượng. Cần đối chiếu chính xác rule/flow và loại trừ server overload hoặc congestion chung trước khi chốt root cause.

## 15. Ca thực hành D: VPN làm giảm MTU, TCP/HTTPS vẫn tương đối tốt

### 15.1. Bối cảnh

Laptop dùng VPN overlay. HTTP/3 qua mạng ngoài VPN nhanh; bật VPN, QUIC Initial bắt đầu nhưng request lớn thất bại. HTTP/1.1/TCP có thể vẫn chạy do TCP MSS negotiation và PMTU handling khác trong đường thử.

Dấu vết minh họa:

```text
Underlay interface MTU: 1500
VPN tunnel effective MTU: 1280 (example)
Client QUIC Initial UDP payload: >=1200 bytes
Additional tunnel/outer headers reduce available path size
At gateway: ICMPv4 Fragmentation Needed generated for some packets
At upstream ACL: relevant ICMP error blocked
HTTP/3: retries/timeouts for larger datagrams
```

Không kết luận từ con số §1280§ đơn lẻ rằng Initial chắc chắn quá lớn: phải xét **đúng IP family, UDP/IP/tunnel headers, nơi encapsulate và MTU từng chặng**, và chiều traffic. UDP payload 1200 byte cộng IP/UDP header có kích thước khác nhau giữa IPv4/IPv6.

### 15.2. Quy trình cô lập

- Thu chiều client→VPN và sau VPN, so datagram size, source/dest, packet rơi ở ranh giới nào.
- Ghi ICMP PTB/Frag Needed ở đúng điểm và đường phản hồi đến nguồn.
- Thử tải phù hợp với kích thước, không dùng UDP flood hoặc thay MTU trên production tùy tiện.
- Đối chiếu QUIC packet loss/PTO, HTTP/3 failure, TCP MSS và sự khác biệt khi bỏ VPN **chỉ trong điều kiện được phép**.
- Nếu xác nhận PMTU bị che, đề xuất policy ICMP cho đúng type/code hoặc điều chỉnh tunnel/MTU theo thiết kế; xác minh lại từ end-to-end.

**Kết luận:** lỗi có thể phát sinh từ sự không tương thích kích thước datagram/path MTU và thông báo ICMP không đi về, không phải “UDP luôn bị chặn”. Để chốt, cần bằng chứng size-dependent loss và ranh giới.

## 16. Ca thực hành E: lỗi khi tái sử dụng QUIC connection sau idle

### 16.1. Bối cảnh giả định

Một ứng dụng giữ connection HTTP/3 rỗi 90 giây; firewall NAT UDP state idle timeout 45 giây. Request đầu tiên sau idle thỉnh thoảng timeout, request retry trên connection mới thành công.

Timeline:

```text
11:00:00 QUIC handshake hoàn tất, HTTP/3 response 200
11:00:45 NAT UDP mapping bị xóa do idle policy
11:01:20 Client gửi data trên connection cũ
         NAT tạo source port mới hoặc drop theo policy
11:01:21 Server quan sát source tuple thay đổi hoặc không nhận packet
11:01:25 Client timeout; mở QUIC connection mới
11:01:26 Request thử lại nhận 200
```

**Lưu ý:** QUIC có hỗ trợ connection IDs/path migration, nhưng không tự đảm bảo hồi phục trong mọi NAT/server setup. Không giả định server bắt buộc giữ connection đến 90 giây.

### 16.2. Phép thử phân biệt

1. So idle duration của các phiên khỏe/lỗi: 10, 30, 60, 90 giây trong **môi trường test được phép**.
2. Xem QUIC server/client idle timeout và keepalive/heartbeat policy nếu có.
3. So NAT mapping source IP/port ở trước/sau 45 giây; quan sát CID, path validation event.
4. Kiểm tra server có nhận datagram sau idle không, có trả response hay xử lý stateless reset không.
5. Tách lỗi stale connection pool khỏi lỗi HTTP/3 server bằng cách thử **connection mới** sau idle.

**Kết luận có giới hạn:** NAT UDP state timeout và vòng đời QUIC connection không khớp là giả thuyết được hỗ trợ nếu timeline/counters khớp. Không tùy tiện kéo dài mọi firewall timeout; cần cân bằng capacity/bảo mật và kiểm chứng đường mới.

## 17. Ca thực hành F: IPv6 QUIC lỗi còn IPv4 QUIC chạy

### 17.1. Bối cảnh

Hostname có bản ghi:

```text
api.example.test. IN A     203.0.113.20
api.example.test. IN AAAA  2001:db8:20::20
```

Client có IPv4/IPv6. Browser có lúc ưu tiên IPv6 và QUIC lỗi, còn thử IPv4 thành công.

### 17.2. Phép thử

```bash
# Xác minh A/AAAA từ cùng resolver có trách nhiệm
dig api.example.test A +time=2 +tries=1
dig api.example.test AAAA +time=2 +tries=1

# Ghi route theo địa chỉ thực
ip -4 route get 203.0.113.20
ip -6 route get 2001:db8:20::20

# Test HTTP/3 từng họ địa chỉ; cùng URL và timeout
curl -4 --http3-only -v --connect-timeout 5 --max-time 20 \
  https://api.example.test/health

curl -6 --http3-only -v --connect-timeout 5 --max-time 20 \
  https://api.example.test/health
```

Nếu IPv4 HTTP/3 thành công, IPv6 HTTP/3 timeout và server/edge IPv6 không nhận Initial, điều tra IPv6 route/ACL/PMTU/endpoint. Nếu cả hai đến server nhưng riêng IPv6 lỗi TLS/QUIC, điều tra config theo listener/virtual host.

**Không nói** “UDP/443 bị chặn trên toàn mạng” khi vấn đề chỉ ở IPv6 hoặc một địa chỉ CDN cụ thể.

## 18. Ca thực hành G: HTTP/3 không được quảng bá hoặc server-side QUIC tắt

### 18.1. Dấu hiệu

- Browser tải trang bằng HTTP/2/TCP.
- Không có QUIC attempt trong log client.
- Server không có HTTP/3 listener hoặc cấu hình HTTP/3 chưa được áp lên một edge.
- Response qua TCP không quảng bá `h3` (hoặc policy client không dùng HTTPS RR có ALPN phù hợp).

**Phân tích:** Việc browser dùng HTTP/2 **không có nghĩa UDP bị block**. Client có thể không biết HTTP/3 khả dụng hoặc chủ động không dùng. Ngay cả khi `curl --http3-only` thất bại, cần xem nó thất bại ở client/build, server UDP listener hay đường mạng.

Phép thử phân biệt: `curl -V`, endpoint config/log, Alt-Svc/HTTPS RR, client/browser policy; bắt gói nếu có QUIC attempt. Trên server có quyền, xem listener UDP/port, process và log QUIC:

```bash
# Ví dụ Linux trên endpoint server được phép; socket không chứng minh
# mọi virtual host đã bật h3
sudo ss -uanp | grep ':443'
```

Nếu không có listener trên đúng host/namespace, phải kiểm tra kiến trúc edge/LB trước khi kết luận; UDP/443 có thể được terminate tại một node khác. Sau khi cấu hình được phê duyệt, xác nhận response **thực dùng HTTP/3** từ nhiều client và edge, không chỉ thấy cổng đang bind.

## 19. Các sai lầm phổ biến khi khoanh vùng QUIC

| Suy luận vội | Vấn đề | Cách kiểm chứng |
|---|---|---|
| “HTTPS hoạt động nên UDP/443 chắc mở” | HTTP/1.1 và HTTP/2 thường chạy TCP/443 | Buộc `--http3-only`, kiểm tra protocol/IP |
| “Ping thành công nên QUIC thông” | ICMP không phải QUIC/UDP | Dùng HTTP/3 request hợp lệ và capture |
| “`nc -u -z` báo success tức QUIC server khỏe” | UDP không handshake; không có response ứng dụng | Kiểm tra QUIC handshake và HTTP/3 status |
| “Không có QUIC packet từ browser nghĩa là UDP bị chặn” | Client có thể không thử do Alt-Svc/DoH/feature/policy | Xem browser netlog, server advertisement và client capability |
| “Nhận Retry tức QUIC lỗi” | Retry có thể là bước hợp lệ chống spoofing | Xem tiến trình Initial mới và handshake result |
| “UDP/443 có gói hai chiều nên HTTP/3 sẽ thành công” | TLS/ALPN/transport/HTTP3 stream vẫn có thể lỗi | QUIC/qlog, TLS logs và HTTP response |
| “TCP/443 và UDP/443 chắc cùng route” | ECMP/NAT/firewall policy có thể khác theo protocol | Route/log/capture từng flow |
| “UDP bị giới hạn = UDP bị chặn hoàn toàn” | Policer có thể chỉ rơi ở tải cao/pps threshold | Counter delta và test theo tải/thời gian |
| “Initial 1200 byte nên mọi UDP datagram QUIC >=1200” | Chỉ có ràng buộc với Initial theo QUIC version | Xem packet type/kích thước thực |
| “CID giữ nguyên khi roaming” | CID có thể đổi; migration có điều kiện | Đối chiếu CID/path events và NAT mapping |
| “Browser tải thành công tức đã sử dụng h3” | Có thể fallback HTTP/2/TCP | Xác nhận negotiated HTTP version |
| “Không thấy UDP response ở client chứng minh server không gửi” | Có thể mất ở chiều về, NAT, capture sai | Capture phía server và trước/sau middlebox |
| “UDP packet loss là TCP retransmission” | QUIC có ACK/loss detection riêng | Đọc qlog/QUIC metrics, không tìm SYN/ACK |
| “Mở UDP/443 ngay là fix chuẩn” | Có thể vi phạm security policy, còn lỗi TLS/MTU/server | Xác nhận nguyên nhân, owner và yêu cầu vận hành |

## 20. Biên bản sự cố mẫu

```text
Incident: HTTP/3 unavailable on corporate VPN
Window: 2026-12-08T10:10:00+07:00 - 10:15:00+07:00
Client: laptop-17 | source 10.20.4.18 | VPN enabled
Target URL: https://api.example.test/health
Resolved endpoint: 203.0.113.20 (IPv4)
Proxy: none for these direct tests (validated)
Client HTTP/3 support: curl -V showed HTTP3 feature
Strict HTTP/3 test: 18/20 timed out, no valid HTTP response
HTTP/1.1/TCP control: 20/20 HTTP 200, TLS verified
Client capture: QUIC Initial UDP to 203.0.113.20:443 observed
Firewall log: UDP/443 DROP rule hit for matching source/dest/time
Server capture: no corresponding Initial in same window
Observation: QUIC Initial did not reach server at recorded interface
Confirmed: UDP/443 was dropped by matching firewall policy in this path
Not proven: every user/edge fails, or backend application is unhealthy
Owner/next action: network security reviews intended QUIC policy;
                   if approved, adjust at source and retest strict HTTP/3
Post-change checks: HTTP version=3, response body/status, p95 latency,
                    error rate, VPN and non-VPN controls over multiple runs
```

Đây là dữ liệu **giả định**. Với sự cố thật, phải lưu nguồn các chỉ số, phiên bản công cụ, số lượng phép thử, packet count, các bộ lọc capture, IP:port/NAT mapping, độ lệch đồng hồ, kết quả DNS/route và request ID. Khi ghi “rule chặn” cần có **log/counter khớp đúng flow**, không gán nguyên nhân từ một timeout.

## 21. Bài tập áp dụng có đáp án

### Bài 1 — HTTPS 200 nhưng QUIC thất bại

`curl --http1.1` trả 200; `curl --http3-only` timeout. ICMP Echo có trả lời.

**Hỏi:** Đã chứng minh firewall chặn UDP chưa?

**Đáp án:** Chưa. Chứng minh được HTTP qua TCP hoạt động, HTTP/3 strict thất bại trong phép thử. Cần xác minh client hỗ trợ HTTP/3, server endpoint/port, QUIC Initial có rời máy và tới server không, firewall logs, TLS/ALPN và network path.

### Bài 2 — Client curl không hỗ trợ HTTP/3

`curl -V` không hiển thị HTTP3; chạy `--http3-only` báo unsupported option/feature.

**Đáp án:** Đây là giới hạn client/tool, **không** phải phép đo UDP path. Dùng bản build hỗ trợ HTTP/3 hoặc client chuyên dụng được phép, xác minh protocol được chọn.

### Bài 3 — UDP/443 có initial nhưng không có phản hồi

Client capture thấy 5 lần gửi Initial. Server capture tại đúng interface/cửa sổ không thấy gói, và firewall counter cho cùng flow tăng.

**Đáp án:** Có bằng chứng mạnh rằng gói bị loại trên đường trước server; nếu log firewall cho biết rule DROP đúng tuple/time, có cơ sở quy cho policy đó. Vẫn xác minh capture loss, NAT mapping và đồng hồ.

### Bài 4 — Server nhận QUIC Initial nhưng trả Retry

Server trả Retry, client gửi Initial mới rồi handshake thành công, HTTP/3 trả 200.

**Đáp án:** Retry là một bước hợp lệ, không phải lỗi; kết nối HTTP/3 đã thành công. Không điều chỉnh firewall vì thấy gói Retry.

### Bài 5 — Rate limit hoặc block?

Ở tải thấp HTTP/3 thành công; giờ cao điểm tỷ lệ timeout tăng, UDP policer drop counter tăng theo từng giây. TCP/443 vẫn chạy.

**Đáp án:** Giới hạn lưu lượng/UDP policy là giả thuyết được hỗ trợ, không phải chặn toàn bộ. Cần gắn counter đúng class/flow, so pps/bps, load thiết bị, QUIC loss/PTO và client đối chứng trước khi thay rule.

### Bài 6 — IPv4 QUIC khỏe, IPv6 QUIC lỗi

`curl -4 --http3-only` trả 200; `curl -6 --http3-only` timeout, AAAA có địa chỉ.

**Đáp án:** Khoanh vào IPv6 route/ACL/MTU/endpoint hoặc QUIC listener IPv6; không nói UDP/443 của mọi IP bị chặn. Dùng `ip -6 route get` và capture IPv6 hai phía.

### Bài 7 — Packet 1200 byte

Một QUIC Initial UDP payload khoảng 1200 byte không qua tunnel, ping nhỏ vẫn thành công.

**Đáp án:** Cần xem MTU hữu hiệu, overhead VPN, fragmentation/ICMP PTB, vị trí mất packet và cả chính sách UDP. Không kết luận do MTU chỉ từ ping nhỏ và một Initial timeout; cũng không nhầm 1200 byte UDP payload với IP packet toàn phần.

### Bài 8 — Lỗi sau 60 giây idle

HTTP/3 lần đầu tốt, giữ idle 60 giây thì request tiếp theo lỗi; NAT UDP timeout 40 giây.

**Đáp án:** Có giả thuyết NAT state expiry / QUIC migration / idle policy mismatch. Ghi tuple/CID trước/sau, NAT mapping, path validation, connection idle timeout và so request trên connection mới với reused connection.

### Bài 9 — Có HTTP/3 trả HTTP 503

`curl --http3-only` hiển thị HTTP version 3 và status 503 kèm request ID.

**Đáp án:** HTTP/3/QUIC đã hoạt động đủ để mang HTTP response; cần điều tra gateway/upstream/ứng dụng và request ID, không quy 503 cho UDP bị chặn hoàn toàn. Có thể còn lỗi transport gián đoạn ở các request khác, nhưng chưa có bằng chứng trong lượt này.

### Bài 10 — Traceroute UDP có nhiều dấu sao

UDP traceroute đến port 443 in nhiều `* * *` ở các hop, nhưng `curl --http3-only` nhận HTTP 200.

**Đáp án:** Probe traceroute không nhất thiết là QUIC, router có thể rate-limit Time Exceeded. HTTP/3 thành công chứng minh đường QUIC hoạt động cho lượt thử; không xem dấu sao là nơi đứt kết nối.

### Bài 11 — DNS khác IP trong hai phép thử

`curl --http3-only` chọn một IP CDN khác `curl --http1.1`; chỉ HTTP/3 lỗi.

**Đáp án:** Chưa so tương đương transport; có thể là edge khác. Ghi resolved/remote IP, DNS A/AAAA/HTTPS, region và CDN, rồi thử cùng IP với `--resolve` trong đường direct nếu được phép và certificate phù hợp.

### Bài 12 — Có UDP đến server nhưng HTTPS/TCP tốt

Server capture thấy Initial và Handshake packets; server log ghi TLS/ALPN error, HTTP/3 không hình thành.

**Đáp án:** UDP path ít nhất có traffic hai chiều ở giai đoạn đó, nên “UDP drop hoàn toàn” không phù hợp. Điều tra QUIC/TLS configuration, SNI, ALPN, version, cert/trust và exact connection logs; không mở firewall mù quáng.

## 22. Checklist khoanh vùng QUIC/HTTP/3

- [ ] Có triệu chứng đo được: URL, source/dest IP, UDP/TCP port, thời gian, số lần, timeout và ảnh hưởng người dùng.
- [ ] Đã xác minh client và server hỗ trợ HTTP/3; browser/curl **có thử QUIC thật** chứ không chỉ quảng bá h3.
- [ ] Có đối chứng HTTPS qua TCP và thử **HTTP/3 bắt buộc**, cùng URL/IP khi phù hợp.
- [ ] Biết DNS A/AAAA/HTTPS/Alt-Svc, proxy, VPN và remote IP thực được chọn.
- [ ] Đã phân biệt IPv4/IPv6, interface, NAT/ECMP và các đường network khác.
- [ ] Có QUIC Initial ở client, biết server có nhận hay không; ghi phản hồi Retry/Handshake nếu có.
- [ ] Không dùng `nc -u`, ping hoặc traceroute như bằng chứng HTTP/3 hoạt động.
- [ ] Khi nghi chặn UDP, có log/counter/capture **tại đúng ranh giới** và kiểm tra chiều về.
- [ ] Khi nghi giới hạn, có metric pps/bps, queue/drop, QUIC loss/PTO và so theo tải/thời gian.
- [ ] Khi nghi MTU, đã xét datagram size, tunnel overhead, ICMP PTB và offloading/capture location.
- [ ] Khi nghi idle/NAT, có thời gian rỗi, state mapping, source port/CID/path validation và kết quả kết nối mới.
- [ ] Nếu đã có QUIC handshake nhưng HTTP lỗi, có TLS/ALPN, HTTP status, stream/request ID và log backend.
- [ ] Chỉ thu packet/keylog/qlog đúng quyền; không ghi secret hoặc tải người dùng nhạy cảm vào báo cáo mở.
- [ ] Sau thay đổi có phê duyệt, đo lại HTTP/3 thật, HTTPS/TCP control, tỷ lệ fallback, chất lượng và SLO.

**Kết luận:** Một kết nối HTTPS thành công không chứng minh QUIC/HTTP/3 đang chạy; một UDP packet được gửi cũng không chứng minh QUIC handshake thành công. Muốn phân biệt UDP bị **chặn** với UDP bị **giới hạn**, MTU, NAT timeout hay lỗi QUIC/TLS/server, cần **buộc đúng giao thức thử nghiệm, giữ điều kiện so sánh, xem packet hai đầu, đối chiếu counter/log và kiểm tra response ứng dụng**. Phương pháp này giúp sửa đúng ranh giới gây lỗi thay vì thay cấu hình theo phỏng đoán.
