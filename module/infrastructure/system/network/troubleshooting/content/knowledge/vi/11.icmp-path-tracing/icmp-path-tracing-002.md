# Phân biệt phản hồi Echo với khả năng sử dụng một dịch vụ TCP hoặc UDP

Một máy chủ trả lời `ping` không có nghĩa HTTPS trên cổng 443 đang hoạt động. Ngược lại, `ping` báo mất gói 100% cũng không chứng minh một ứng dụng TCP hoặc UDP không sử dụng được. Lệnh `ping` thông thường kiểm tra **ICMP Echo Request/Echo Reply**; TCP có cơ chế bắt tay kết nối và trạng thái cổng, còn UDP thường phải được kiểm tra bằng **yêu cầu và phản hồi của đúng giao thức ứng dụng**. Nếu nhầm các phép thử này thành tương đương, kỹ sư dễ chỉnh firewall, DNS hoặc restart dịch vụ theo suy đoán.

Bài học thuộc chương **ICMP và đường đi** của module `NETWORK_TROUBLESHOOTING`. Mục tiêu là xây dựng một cách chẩn đoán có thể đối chiếu giữa triệu chứng, phạm vi ảnh hưởng, IP/routing, ICMP, TCP, UDP, TLS và HTTP; sử dụng log, số liệu thời gian và packet capture để xác minh chính xác ranh giới lỗi.

Sau khi học, bạn có thể:

- Giải thích ICMP Echo chứng minh điều gì và **không** chứng minh điều gì về IP, port và ứng dụng.
- Phân biệt ICMP Echo, ICMP Destination Unreachable, ICMP Time Exceeded và Packet Too Big với phản hồi TCP/UDP.
- Chọn phép thử đúng cho dịch vụ TCP và UDP, hiểu giới hạn của `nc`, `ping`, `traceroute`, `Test-NetConnection`, `dig` và `curl`.
- Dùng bảng kết quả để phân biệt lỗi đường truyền, ACL/firewall, không có listener, TLS, DNS, server ứng dụng và proxy.
- Đọc ICMP/traceroute/packet capture đúng ngữ cảnh, tránh quy lỗi cho một hop chỉ vì thấy dấu `*`.
- Viết báo cáo bằng chứng với timestamp, nguồn/đích, giao thức, port, chiều traffic và điều chưa được chứng minh.

> **Quy ước:** Các IP `203.0.113.20` và `198.51.100.25` thuộc dải dành cho tài liệu; `10.20.4.18` và `10.20.0.53` là IP private giả định. Hostname `api.example.test` và `dns.example.test` dùng để minh họa, không phải dịch vụ được dự kiến truy cập thật. Thay chúng bằng endpoint được phép kiểm tra trong hệ thống của bạn.

## 1. Trước tiên: “đến được máy” nghĩa là gì?

Hãy hình dung một client gọi một API qua gateway:

```text
Ứng dụng trên client 10.20.4.18
    |
    |  Tra tên: api.example.test -> 203.0.113.20
    v
Hệ điều hành + routing + firewall của client
    |
    |  IP packets (giao thức có thể là ICMP / TCP / UDP)
    v
Gateway / firewall / NAT / đường truyền
    |
    v
203.0.113.20
    |-- Xử lý ICMP Echo?        -> ICMP Echo Reply hoặc im lặng
    |-- TCP/443 có listener?   -> SYN-ACK / RST / không phản hồi
    |-- UDP/53 có ứng dụng?    -> DNS response / ICMP error / im lặng
    +-- HTTPS xử lý tốt?       -> TLS rồi HTTP response hoặc lỗi
```

Các luồng này có thể chịu **chính sách khác nhau** trên cùng một IP:

- Firewall có thể cho ICMP Echo đi qua nhưng chặn TCP/443 hoặc UDP/53.
- Thiết bị có thể chặn ICMP Echo để giảm tải hay theo chính sách bảo mật trong khi vẫn phục vụ HTTPS.
- Một địa chỉ IP có thể thuộc load balancer: ICMP do chính load balancer trả lời, nhưng TCP được chuyển đến backend khác.
- Ở môi trường anycast, NAT, proxy hoặc nhiều IP, phép thử dùng tên và phép thử dùng IP có thể đi đến các điểm khác nhau.
- Trạng thái dịch vụ ứng dụng có thể lỗi dù cổng TCP vẫn mở và ICMP vẫn hoạt động.

Do đó cần tách những mệnh đề sau:

1. **Có DNS answer:** một cơ chế phân giải tên đã trả địa chỉ.
2. **Có ICMP Echo Reply:** một thực thể ở đầu đường được thăm dò đã tạo/phát câu trả lời Echo mà nguồn nhận được.
3. **Có TCP handshake:** đã thiết lập được kết nối TCP tới IP:port trong điều kiện thử.
4. **Có phản hồi UDP hợp lệ:** dịch vụ/giao thức UDP đã trả dữ liệu đúng với yêu cầu.
5. **Có TLS/HTTP hoặc giao dịch nghiệp vụ thành công:** dịch vụ ở lớp cao hơn hoạt động cho đúng request được thử.

Các mệnh đề này **không suy ra lẫn nhau** nếu chưa có phép đo tương ứng.

## 2. ICMP Echo hoạt động ra sao?

### 2.1. Echo Request và Echo Reply

Với IPv4, `ping` thường gửi **ICMP Echo Request (type 8, code 0)**; đích có thể trả **Echo Reply (type 0, code 0)**. Với IPv6, Echo Request là ICMPv6 **type 128**, Echo Reply là **type 129**. ICMP không dùng TCP/UDP port cho hai bản tin Echo.

Một chu kỳ đo:

```text
Client                                IP đích
  |-- ICMP Echo Request, id=X, seq=17 -->|
  |<-- ICMP Echo Reply, id=X, seq=17 ----|
        RTT = thời điểm nhận - thời điểm gửi
```

`ping` có thể hiển thị round-trip time (RTT), số gói gửi/nhận, tỉ lệ mất phản hồi theo mẫu và TTL/Hop Limit của gói trả về. **RTT ICMP là độ trễ của phép thử ICMP**, không phải thời gian thiết lập TCP, bắt tay TLS hoặc thời gian phản hồi HTTP.

### 2.2. ICMP Echo Reply chứng minh được gì?

Nếu bản tin phản hồi khớp với probe và đường đi không bị giả mạo, có thể khẳng định:

- Máy gửi đã phát ICMP Echo Request với đích tương ứng.
- Có thực thể trên đường IP xử lý và trả lời Echo; câu trả lời quay lại nguồn trong thời gian chờ.
- Lúc phép thử diễn ra, các quy tắc mạng đã cho phép **mẫu traffic ICMP này** hoạt động.
- Có thể ước lượng RTT/loss đối với **lượng probe đã gửi**, trong cửa sổ lấy mẫu.

**Không được khẳng định** từ Echo Reply rằng:

- Cổng TCP/443, TCP/22 hoặc UDP/53 đang mở.
- Ứng dụng đang chạy, listener đang nhận connection, hoặc database có thể phục vụ truy vấn.
- Chứng chỉ TLS đúng hạn, tên miền hợp lệ hoặc HTTP trả 200.
- Đường truyền không mất gói đối với mọi kích thước packet và mọi loại traffic.
- Kết nối IPv4 tương đương IPv6, hoặc TCP/UDP chọn cùng tuyến/cùng thiết bị trung gian.

Ngay cả khi `ping -c 10` nhận 10/10 gói, đó chỉ là mẫu nhỏ; một lỗi gián đoạn hoặc chính sách theo port vẫn có thể tồn tại.

### 2.3. Ping thất bại: không kết luận host đã chết

Khi không nhận được Echo Reply, các khả năng gồm:

- Host, thiết bị trung gian hoặc mạng đích chặn ICMP Echo theo chính sách.
- Echo Request không đến đích do route/NAT/ACL hoặc lỗi đường.
- Echo Reply không quay về do routing bất đối xứng, ACL chiều về hoặc loss.
- Thiết bị rate-limit phản hồi ICMP, ưu tiên traffic forwarding hơn control plane.
- Host tạm quá tải, sleep, cấu hình không phản hồi hoặc đích không thực sự tồn tại.
- DNS chọn IP khác với IP mà ứng dụng dùng (nếu `ping` bằng hostname).

**Kết quả đúng nên ghi:** “Không nhận Echo Reply của N probe trong khoảng T” — không ghi “máy chủ chắc chắn down” chỉ từ phép thử này.

## 3. Các loại ICMP khác: lỗi mạng được báo thế nào?

ICMP không chỉ có Echo. Nó còn chuyển một số thông tin điều khiển và thông báo lỗi IP. Các mã quan trọng:

| Loại thông báo | IPv4/IPv6 | Ý nghĩa cho chẩn đoán | Không nên suy quá mức |
|---|---|---|---|
| Echo Request/Reply | ICMPv4 8/0; ICMPv6 128/129 | Kiểm tra một mẫu ICMP request/reply tới IP | Không phản ánh trạng thái cổng dịch vụ |
| Destination Unreachable | ICMPv4 type 3 với nhiều code | Có thực thể báo không chuyển/đưa được gói trong điều kiện cụ thể | Không tự chỉ ra mọi dịch vụ hoặc mạng bị down |
| Port Unreachable | ICMPv4 type 3/code 3; ICMPv6 Destination Unreachable code 4 | Thường gặp khi datagram UDP tới cổng không có listener, nếu policy cho phép phản hồi | Không bảo đảm ứng dụng đích tạo thông báo; thiết bị giữa đường cũng có thể tạo lỗi |
| Time Exceeded | ICMPv4 type 11; ICMPv6 type 3 | Hop Limit/TTL hết trước khi tới đích hoặc tình huống khác theo code | Hop không trả lời Time Exceeded không chứng minh hop không forward |
| Fragmentation Needed / Packet Too Big | ICMPv4 type 3/code 4; ICMPv6 type 2 | Liên quan Path MTU Discovery; gói quá lớn cho đường tiếp | Không thể coi ICMP này là “chỉ tiếng ồn” và chặn tùy tiện |
| Parameter Problem | Các loại ICMP tương ứng | Gói IP có thông tin header gây lỗi xử lý | Cần xem nội dung và vị trí sinh, không quy ngay cho server |

**ICMPv6 đặc biệt quan trọng.** Ngoài Echo và lỗi đường, ICMPv6 còn phục vụ Neighbor Discovery, Router Advertisement và các cơ chế thiết yếu khác. Chặn toàn bộ ICMPv6 có thể làm IPv6 hoạt động không ổn định hoặc không hoạt động. Tương tự, chặn thông báo “Packet Too Big” có thể làm đứt Path MTU Discovery dù các ping gói nhỏ vẫn thành công.

### 3.1. Port Unreachable và Connection Refused khác nhau

- Đối với UDP, nếu không có socket nhận và thiết bị/host được phép báo lỗi, có thể nhận ICMP **Port Unreachable**.
- Đối với TCP, nếu gói SYN tới đích và không có listener, hệ thống thường phản hồi **TCP RST** (hoặc thiết bị trung gian có thể từ chối theo chính sách). Người dùng có thể thấy `Connection refused`.
- Nếu SYN hoặc phản hồi bị **drop im lặng**, phép thử TCP thường timeout.
- Các phản hồi trên cho biết những điều khác nhau. Đừng gọi mọi thất bại đều là “ICMP block”.

Một firewall có thể chọn **REJECT** để tạo RST/ICMP lỗi, hoặc **DROP** để im lặng. RST và ICMP lỗi không nhất thiết được phát từ tiến trình ứng dụng cuối cùng; cần tra log và capture ở đúng điểm.

## 4. TCP: thử cổng và kết nối thật, không lấy ping làm thay thế

### 4.1. TCP handshake có gì khác Echo?

Một kết nối TCP chủ động thông thường khởi tạo bằng ba bước:

```text
Client: 10.20.4.18:52348              Server: 203.0.113.20:443
      |-- SYN ------------------------------------->|
      |<------------------------------------- SYN-ACK|
      |-- ACK ------------------------------------->|
      |       TCP connection established            |
```

Nếu nhận RST ngay sau SYN, kết nối bị từ chối hoặc reset bởi host/thiết bị có khả năng can thiệp. Nếu chỉ thấy SYN truyền lại, chưa hoàn tất handshake; nhiều nguyên nhân có thể nằm giữa hai đầu hoặc ở đường về. Nếu đã `ESTABLISHED`, vẫn cần phép thử TLS và ứng dụng.

| Kết quả kiểm tra TCP | Kết luận gần nhất | Hướng điều tra |
|---|---|---|
| TCP connect thành công | Handshake TCP tới IP:port thực tế thành công | Tiếp tục TLS/auth/application, đo độ trễ và dữ liệu |
| Connection refused / RST | Có thực thể từ chối/reset kết nối | Listener, firewall REJECT, proxy/LB, đúng IP/port |
| Timeout (SYN retry) | Chưa hoàn tất handshake trong thời hạn | Route, packet loss, ACL/drop, NAT, server không phản hồi, chiều về |
| Network/Host unreachable | OS hoặc mạng báo không tới được theo điều kiện cụ thể | IP/prefix, route, gateway, ICMP error, interface |
| TCP connect được nhưng HTTP 503/504 | Đã tới thành phần trả HTTP status | Gateway/upstream/backend/resource, request ID và log |
| TCP connect được, TLS verify error | Lỗi xác minh TLS hoặc trao đổi TLS tại chặng quan sát | SNI, CA, hostname, cert chain/hạn, proxy/TLS termination |

### 4.2. Dùng cổng đúng và giao thức đúng

Ví dụ Linux/macOS với các công cụ có sẵn:

```bash
# Kiểm tra TCP đến IP:443 (không thử TLS)
nc -vz -w 3 203.0.113.20 443

# Đối chiếu TCP/22; trạng thái cổng này độc lập với 443
nc -vz -w 3 203.0.113.20 22

# Nhìn trạng thái socket đang tồn tại trên client Linux
ss -nt '( dport = :443 )'
```

Trên Windows PowerShell:

```powershell
# Test-NetConnection -Port kiểm tra TCP (không kiểm tra UDP)
Test-NetConnection 203.0.113.20 -Port 443 -InformationLevel Detailed
```

`TcpTestSucceeded: True` xác nhận TCP connect thành công cho lượt thử, **không có ý nghĩa HTTPS trả 200**. Nếu dùng hostname ở lệnh này, phải ghi IP đã được chọn vì DNS A/AAAA có thể dẫn đến địa chỉ khác với `ping`.

### 4.3. TCP thành công nhưng TLS hoặc HTTP vẫn lỗi

Thử đúng URL và giữ xác minh TLS:

```bash
curl -v --connect-timeout 3 --max-time 12 \
  https://api.example.test/health

# Tách thời gian TCP/TLS/HTTP theo mốc tích lũy
curl -sS -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'remote=%{remote_ip} code=%{http_code} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.test/health
```

Các biến thời gian từ `curl -w` là **mốc thời gian tích lũy từ đầu yêu cầu**, không phải từng khoảng pha độc lập. Ví dụ thời gian TLS riêng (trong điều kiện TCP mới, không proxy) có thể ước lượng từ `time_appconnect - time_connect`. `code=000` nghĩa không nhận được HTTP status hợp lệ; đọc stderr để phân biệt phân giải tên, TCP timeout, TLS error hoặc quá thời hạn.

Để kiểm tra certificate và TLS SNI với endpoint tương ứng:

```bash
openssl s_client -connect 203.0.113.20:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error -brief </dev/null
```

Khi kết nối IP nhưng tên dịch vụ nằm trên virtual host, truyền `-servername` và `-verify_hostname` đúng; trust store và phiên bản OpenSSL của máy thử ảnh hưởng xác minh. Lệnh này **không** phát HTTP request, nên TLS thành công vẫn chưa chứng minh ứng dụng trả lời.

**Tránh:** `curl -k`/`--insecure` để ép chứng chỉ hợp lệ; nó thay đổi điều kiện bảo mật và có thể che lỗi thật.

## 5. UDP: không có TCP handshake, cần kiểm tra bằng giao thức dịch vụ

### 5.1. Vì sao “UDP port open” khó chứng minh?

UDP gửi datagram đến IP:port mà không đòi hỏi bắt tay ba bước. Một tiến trình có thể gọi `connect()` trên UDP socket để đặt peer mặc định/nhận lỗi phù hợp, nhưng việc này **không tạo TCP handshake hoặc xác nhận có server đang lắng nghe**.

Giả sử client gửi datagram tới `10.20.0.53:53`:

```text
Client                              DNS server UDP/53
  |-- DNS Query (transaction ID=...) -->|
  |<-- DNS Response đúng ID/query ------|   (nếu dịch vụ xử lý và có đường về)
```

Có thể xảy ra:

1. Server nhận query và trả câu trả lời DNS hợp lệ.
2. Không có socket nhận, host gửi ICMP Port Unreachable.
3. Firewall drop datagram hoặc chặn chiều về, client không nhận phản hồi.
4. Server nhận query nhưng ứng dụng không xử lý, bỏ qua hoặc rate-limit.
5. Gói đến port nhưng sai định dạng/giao thức; server **cố ý không trả lời**.
6. Path MTU, fragment hoặc stateful firewall gây lỗi chỉ với datagram lớn.

Do vậy, “gửi UDP thành công” chỉ có nghĩa chương trình gửi được datagram theo API của nó; không có bảo đảm server nhận.

### 5.2. Cẩn thận với nc -u -z

Một số phiên bản `nc`/`netcat` hỗ trợ:

```bash
nc -vzu -w 3 10.20.0.53 53
```

Tuy nhiên hành vi `-u -z` khác nhau giữa các phiên bản; một số bản có thể báo “succeeded” khi **không nhận được ICMP lỗi**, chứ không phải đã nhận phản hồi ứng dụng. Vì vậy **không dùng thông báo “UDP port open” của `nc` làm bằng chứng cuối cùng**. Muốn chẩn đoán DNS, hãy phát một câu hỏi DNS thật. Với NTP, syslog, RADIUS, QUIC và các giao thức khác, phải dùng client/kiểm tra tương ứng với giao thức và chính sách xác thực.

### 5.3. Ví dụ dịch vụ DNS qua UDP/53

`dig` mặc định dùng UDP cho truy vấn thông thường, trừ trường hợp công cụ/chương trình chọn transport khác; lệnh dưới đây chỉ định DNS server đã được phép dùng:

```bash
# Hỏi A record qua UDP theo mặc định
dig @10.20.0.53 api.example.test A +time=2 +tries=1

# Ép DNS qua TCP/53 để tạo mẫu so sánh
dig +tcp @10.20.0.53 api.example.test A +time=2 +tries=1
```

Đọc DNS response status, answer, `SERVER` và query time. Một câu trả lời `NXDOMAIN` hoặc `SERVFAIL` vẫn là **phản hồi DNS từ server**, không giống timeout; nó chứng minh một mức độ giao tiếp UDP/53 thành công nhưng bản ghi hoặc xử lý có vấn đề theo ngữ cảnh.

Nếu UDP timeout mà TCP/53 trả lời:

- Đã có khác biệt theo protocol/transport trong hai phép thử.
- Cần xem ACL UDP/53, firewall state, DNS server UDP listener, load/rate-limit, packet size/fragmentation và đường về.
- **Chưa thể kết luận** UDP bị chặn bởi chính firewall cụ thể nào nếu chưa có log/capture phù hợp.

Nếu cả UDP và TCP/53 đều thành công nhưng ứng dụng vẫn báo “DNS failed”, cần xem resolver mà ứng dụng **thực sự dùng**, cache, hosts file, DoH/DoT, split DNS, VPN và tên/type được truy vấn.

### 5.4. Ví dụ dịch vụ UDP/443: QUIC/HTTP/3

Một dịch vụ HTTPS hiện đại có thể phục vụ HTTP/3 qua QUIC/UDP 443 đồng thời hỗ trợ HTTP/2 hoặc HTTP/1.1 qua TCP/443. Hai đường này có thể chịu ACL và chất lượng khác nhau.

Nếu `curl` được build có HTTP/3 support và dịch vụ hỗ trợ, phép thử:

```bash
# Chỉ dùng nếu phiên bản curl hỗ trợ tùy chọn và server có HTTP/3
curl --http3-only -v --connect-timeout 3 --max-time 12 \
  https://api.example.test/health

# Đối chứng qua HTTPS/TCP
curl --http1.1 -v --connect-timeout 3 --max-time 12 \
  https://api.example.test/health
```

`--http3-only` thất bại có thể do QUIC/UDP path, cấu hình server, ALPN/certificate hoặc khả năng client; không tự động suy ra “mọi UDP bị chặn”. `--http1.1` không đại diện cho giao thức thực tế nếu app đang dùng HTTP/3. Ghi rõ hai phép thử **khác protocol** và kết quả tương ứng.

### 5.5. Đo UDP throughput/loss có kiểm soát

Trong mạng kiểm thử nơi có server đo được phê duyệt, có thể dùng công cụ như `iperf3`:

```bash
# Giới hạn tải, chỉ khi server iperf3 ở IP đích được phép
iperf3 -c 198.51.100.25 -u -b 1M -t 5
```

Một phiên `iperf3` mặc định dùng kết nối điều khiển TCP đến server; nếu TCP điều khiển bị chặn, phép thử UDP có thể không bắt đầu. Kết quả báo mất datagram/jitter theo cơ chế công cụ, không thay thế kiểm tra protocol ứng dụng. Tránh gửi tải lớn hoặc quét UDP cổng trên production.

## 6. Bảng đối chiếu ICMP, TCP, UDP và ứng dụng

| Tình huống thực tế | Ping Echo | Kiểm tra TCP/443 | Kiểm tra UDP theo ứng dụng | Điều có thể kết luận |
|---|---|---|---|---|
| ICMP bị chặn theo policy, HTTPS khỏe | Timeout | TCP connect thành công | Tùy dịch vụ | ICMP Echo không trả lời **không** chứng minh HTTPS hỏng |
| Host sống, web service dừng | Echo Reply | RST/refused nếu không có listener và không bị lọc | Tùy dịch vụ | Có IP reachability cho Echo nhưng TCP/443 không mở |
| Firewall cho ICMP, drop TCP/443 | Echo Reply | Timeout/SYN retransmission | Tùy ACL | Vấn đề riêng ở đường/chính sách TCP hoặc đích, chưa chỉ định firewall nào |
| Firewall drop Echo, drop UDP/53 | Timeout | TCP/443 có thể khỏe | DNS query timeout | Hai protocol khác nhau có vấn đề; cần xem ACL/đường đi |
| Ping và TCP tốt, HTTPS certificate expired | Echo Reply | Connect thành công | Không liên quan trực tiếp | Lỗi ở TLS, không chứng minh lỗi IP |
| TCP/443 tốt, QUIC/UDP443 lỗi | Bất kỳ | Connect thành công | HTTP/3 test lỗi | Cần phân biệt QUIC/UDP với HTTPS/TCP |
| UDP/53 trả NXDOMAIN, TCP/53 cũng trả NXDOMAIN | Có thể bất kỳ | TCP/443 có thể bất kỳ | DNS có response hợp lệ nhưng tên không tồn tại trong view | Không gọi đó là “DNS server down” |
| Echo và TCP đều timeout | Timeout | Timeout | Có thể bất kỳ | Nghi path/ACL/host nhưng **chưa xác nhận** đích down |
| Echo Reply, TCP connect thành công, HTTP 504 | Thành công | Thành công | Không cần | Gateway/upstream/app sau TCP; điều tra log 504 |

Một giá trị trong bảng là **hướng điều tra**, không phải kết luận tự động. Số lần probe, kích thước gói, IP nguồn/đích, NAT, DNS và thời điểm có thể làm hai phép thử không còn tương đương.

## 7. Thực hành Linux và Windows: cùng đích, nhiều lớp

### 7.1. Linux: bộ lệnh theo thứ tự

```bash
# 1. Kiểm tra tên và IP được OS chọn; không bỏ qua DNS
getent ahosts api.example.test

# 2. Xem route dự kiến theo đúng IP và IP nguồn
ip route get 203.0.113.20

# 3. ICMP Echo qua IPv4, số lượng giới hạn, in IP dạng số
ping -4 -n -c 5 -W 2 203.0.113.20

# 4. TCP/443, timeout rõ ràng
nc -vz -w 3 203.0.113.20 443

# 5. TLS/HTTP đúng hostname, không vô hiệu hóa xác minh chứng chỉ
curl -v --connect-timeout 3 --max-time 12 \
  https://api.example.test/health
```

Trên Linux có thể dùng `ping -6` cho IPv6. Một số bản `ping`, `nc` có cú pháp khác nhau; đọc help của binary đang có, không coi tham số được mọi hệ điều hành hỗ trợ tuyệt đối. Nếu endpoint được phân giải ra nhiều địa chỉ, xác nhận `remote_ip` hoặc `Trying` trong `curl -v`.

### 7.2. Windows: không coi Test-NetConnection là test UDP

```powershell
# 1. DNS và cấu hình IP/gateway
Resolve-DnsName api.example.test -Type A
Get-NetIPConfiguration

# 2. ICMP Echo: năm probe, hostname/IP được quan sát
ping -4 -n 5 203.0.113.20

# 3. TCP connectivity (KHÔNG phải UDP)
Test-NetConnection 203.0.113.20 -Port 443 -InformationLevel Detailed

# 4. HTTPS/TLS/HTTP
curl.exe -v --connect-timeout 3 --max-time 12 https://api.example.test/health
```

`Test-NetConnection -Port` sử dụng thử TCP; cú pháp này **không xác nhận UDP service**. Trên Windows, để thử DNS có thể dùng `Resolve-DnsName` với server cụ thể và xét UDP/TCP theo công cụ/hỗ trợ phiên bản, hoặc dùng DNS client chuyên dụng. Nếu Windows/PowerShell có cmdlet khác, vẫn phải đảm bảo yêu cầu và phản hồi đúng giao thức UDP được xác minh.

### 7.3. IPv4 và IPv6 là những phép thử riêng

```bash
# Linux: thử cùng ứng dụng qua hai họ địa chỉ
ping -4 -c 3 api.example.test
ping -6 -c 3 api.example.test

curl -4 -v --connect-timeout 3 --max-time 10 \
  https://api.example.test/health

curl -6 -v --connect-timeout 3 --max-time 10 \
  https://api.example.test/health
```

Nếu `ping -4` thành công nhưng `curl -6` timeout, các phép thử **không cùng họ địa chỉ**, nên không kết luận mâu thuẫn. Cần kiểm tra DNS A/AAAA, IPv6 route, firewall ICMPv6/IPv6 TCP và khả năng server.

## 8. Traceroute: sự hiện diện của hop và dấu sao nói lên điều gì?

`traceroute`/`tracert` tìm các hop trên đường bằng cách gửi probe với TTL (IPv4) hoặc Hop Limit (IPv6) tăng dần, rồi quan sát phản hồi ICMP Time Exceeded hoặc phản hồi kết thúc từ đích theo từng phương pháp.

```text
Probe TTL=1: Router A giảm TTL về 0 -> ICMP Time Exceeded
Probe TTL=2: Router B giảm TTL về 0 -> ICMP Time Exceeded
Probe TTL=3: Router C giảm TTL về 0 -> ICMP Time Exceeded
...
Probe tới đích: tùy probe nhận Echo Reply, UDP Port Unreachable,
                TCP SYN-ACK/RST hoặc kiểu kết thúc khác
```

**Công cụ traceroute không nhất thiết dùng ICMP Echo.** Trên Linux, mặc định của một số bản `traceroute` dùng UDP probe tới port cao; `traceroute -I` thường dùng ICMP Echo, còn `traceroute -T -p 443` dùng TCP SYN tới port đích. Windows `tracert` truyền thống dùng ICMP Echo. Cú pháp tùy triển khai.

### 8.1. Lệnh minh họa

Linux:

```bash
# Cách đo ICMP Echo (nếu traceroute hỗ trợ -I)
traceroute -n -I -m 20 -w 2 203.0.113.20

# Probe TCP/443 (nếu traceroute hỗ trợ -T)
traceroute -n -T -p 443 -m 20 -w 2 203.0.113.20

# Dùng tracepath theo kiểu công cụ được cài đặt
tracepath 203.0.113.20
```

Windows:

```powershell
# ICMP Echo với output IP số và giới hạn hop
tracert -d -h 20 203.0.113.20
```

Traceroute đến **IP** và traceroute đến **hostname** có thể đi hai đích khác nếu DNS chọn IP khác. Nếu muốn so path tới dịch vụ, cố định địa chỉ đích tương ứng phiên ứng dụng và ghi protocol/port của probe.

### 8.2. Vì sao một hop trả `* * *` không chứng minh hỏng ở hop đó?

Dấu `*` chỉ nói công cụ **không nhận phản hồi tương ứng trong thời hạn**. Router có thể:

- Không gửi ICMP Time Exceeded theo policy.
- Rate-limit phản hồi tới control plane.
- Bị quá tải phần xử lý trả lời ICMP nhưng vẫn chuyển tiếp traffic transit.
- Gửi phản hồi theo tuyến khác, bị lọc ở đường về.
- Đi qua ECMP/load balancing khiến chuỗi router hiện khác nhau giữa probe.

Nếu các hop sau vẫn trả lời và đích TCP/443 vẫn kết nối thành công, không được gán hop có `*` là nơi đứt mạng. Ngay cả khi dấu sao bắt đầu tại một hop và kéo dài đến cuối, kết quả có thể do **policy phản hồi ICMP hoặc protocol probe**; cần đối chiếu flow thật và capture/log.

### 8.3. ICMP traceroute có thể khác đường TCP/UDP ứng dụng

ECMP và load balancing có thể chọn đường dựa trên IP nguồn/đích, protocol và port. Vì vậy:

- ICMP probe có thể đi đường khác TCP/443.
- UDP probe cổng cao có thể bị ACL chặn trong khi TCP/443 được phép.
- Port nguồn thay đổi theo probe có thể làm hash khác nhau, khiến traceroute xuất hiện “nhảy hop”.
- NAT/proxy/tunnel/VPN có thể làm đường nhìn thấy ở client không phải đường của upstream.

Traceroute là bằng chứng về **đường probe đã chọn và phản hồi nhận được**, không phải sơ đồ tuyến bất biến cho mọi packet.

## 9. RTT, packet loss và những mẫu số dễ gây nhầm

### 9.1. Tỷ lệ mất phản hồi Echo không phải tỷ lệ mất packet của ứng dụng

Nếu gửi 20 Echo Request, nhận 18 Echo Reply thì:

```text
Echo reply loss estimate = (20 - 18) / 20 × 100% = 10%
```

Đây là **tỷ lệ không nhận phản hồi Echo trong 20 probe**, không trực tiếp bằng tỷ lệ mất TCP segment, UDP datagram hay HTTP request. Số mẫu nhỏ, rate-limit ICMP, CPU đích và kích thước gói đều có thể ảnh hưởng.

TCP có retransmission và congestion control; một số packet loss có thể bị che khỏi ứng dụng dưới dạng latency tăng. UDP application có thể tự retry hoặc không; không thể lấy loss Ping để suy packet loss UDP chính xác khi chưa so capture/telemetry cùng flow.

### 9.2. Trễ tại router không đồng nghĩa trễ forwarding

Một traceroute có hop giữa báo RTT 300 ms nhưng hop sau và đích chỉ 20 ms không có nghĩa traffic phải “đi qua hop 300 ms” theo cùng độ trễ; router có thể trả ICMP chậm/rate-limit trong khi xử lý transit nhanh. Ưu tiên xem **RTT đến đích** và mẫu tăng trễ duy trì ở các hop sau, nhưng vẫn phải xác minh với protocol ứng dụng.

### 9.3. Gói ping nhỏ và giao thức ứng dụng lớn

Một gói Echo kích thước nhỏ có thể đi qua, trong khi TLS/HTTP response lớn hoặc UDP datagram lớn lỗi do Path MTU, fragment, PMTUD và policy thiết bị. Tương tự, VLAN, tunnel, VPN có thể làm MTU hữu hiệu khác.

Để khoanh vùng, thu thông báo ICMP Fragmentation Needed / ICMPv6 Packet Too Big và packet capture ở hai đầu, so packet size và đường đi. **Không chặn mọi ICMP** vì một số thông báo điều khiển là thiết yếu cho hoạt động IP ổn định. Các tùy chọn thử MTU (`ping -M do` trên một số Linux IPv4) có phạm vi/giới hạn OS khác nhau; chỉ dùng khi hiểu MTU và có quyền.

## 10. Mẫu ma trận phép thử theo giả thuyết

Đừng thử tất cả lệnh rồi chọn kết quả phù hợp với suy đoán. Với mỗi giả thuyết, đặt câu hỏi: **nếu giả thuyết đúng thì điểm A và B sẽ thấy gì?**

| Giả thuyết | Dự đoán có thể kiểm chứng | Điểm đo cần thu | Kết quả phản bác |
|---|---|---|---|
| H1: Firewall chặn TCP/443 nhưng cho ICMP | Echo trả lời; TCP SYN không hoàn tất hoặc bị từ chối theo rule | Client TCP trace, firewall log, server capture | TCP handshake tới đúng IP/port diễn ra ổn định |
| H2: Web server không lắng nghe 443 | Host có thể trả Echo; server không có listener; TCP có thể RST | `ss -lntp`, log service, capture SYN/RST | Có listener, TCP được chấp nhận; lỗi thuộc TLS/app |
| H3: DNS chọn IP khác giữa ping và HTTPS | Remote IP của hai lệnh khác, A/AAAA hoặc cache khác | DNS A/AAAA, `curl -v`, `ping` output | Cả hai dùng đúng cùng IP trong cửa sổ đo |
| H4: UDP/53 bị ảnh hưởng nhưng TCP/53 được phép | `dig` UDP timeout; `dig +tcp` có DNS response | Client/server capture, DNS log, ACL | UDP query/response thực sự thành công |
| H5: Reverse proxy trả HTTP 504 vì upstream | Client TCP/TLS tới proxy tốt; proxy log upstream timeout | Request ID, gateway/access logs, backend trace | Client không kết nối được đến proxy ngay từ TCP |
| H6: Host rate-limit Echo khi tải cao | Echo loss, nhưng TCP/HTTPS đúng đích và service ổn định | OS/firewall counters, server log, repeated application probes | TCP/HTTPS cũng mất ổn định cùng pattern do path |
| H7: ICMP không tới đích vì route/ACL chiều về | Echo không nhận; SYN/UDP cùng đích có thể cũng mất | Capture hai phía, NAT route, firewall policy | Echo Reply đi và về đầy đủ nhưng client báo sai/khác sample |

**Điều kiện quan trọng:** Các phép thử phải tương đương về **source IP/interface, destination IP, thời điểm, route/VPN và mức tải**. Nếu ping tới một IP, `curl` tới hostname khác, không thể đối chiếu trực tiếp.

## 11. Ca thực hành A: ping trả lời nhưng HTTPS timeout

### 11.1. Bối cảnh giả định

Một máy Linux ở mạng văn phòng báo:

```text
$ ping -n -c 4 203.0.113.20
4 packets transmitted, 4 received, 0% packet loss

$ nc -vz -w 3 203.0.113.20 443
nc: connect to 203.0.113.20 port 443 (tcp) timed out

$ curl -v --connect-timeout 3 https://api.example.test/health
* Trying 203.0.113.20:443...
* Connection timed out
```

**Nhận định ban đầu:** IP đích hoặc thực thể phản hồi ICMP đã trả lời Echo, nhưng client không hoàn tất TCP handshake tới cổng 443 trong thời gian đo. Chưa biết vấn đề nằm ở firewall, routing, server, load balancer hay đường về.

### 11.2. Phép thử phân biệt

Ở phía server/gateway có quyền:

```bash
# Linux: xác định TCP listener trên cổng 443
sudo ss -lntp '( sport = :443 )'

# Gói SYN/SYN-ACK/RST trên giao diện phù hợp, sample nhỏ
sudo tcpdump -ni any -tttt -c 40 \
  'host 10.20.4.18 and tcp port 443'
```

Tại client, trong cùng khoảng thời gian:

```bash
sudo tcpdump -ni any -tttt -c 40 \
  'host 203.0.113.20 and tcp port 443'
```

Nếu client gửi SYN, server không thấy SYN và log firewall upstream có rule DROP khớp thời gian/tuple, bằng chứng ủng hộ đoạn trước server. Nếu server nhận SYN, gửi SYN-ACK nhưng client không nhận, xem chiều về/NAT. Nếu server nhận SYN và trả RST vì không có listener, đây là tình huống khác timeout im lặng. Nếu TCP hoàn tất nhưng `curl` vẫn lỗi, chuyển sang TLS và HTTP.

### 11.3. Kết luận có phạm vi

Không ghi “server online nên firewall chắc chắn lỗi”. Ghi: **ICMP Echo thành công, TCP/443 chưa hoàn tất handshake; cần xác định vị trí mất/từ chối SYN hoặc SYN-ACK bằng dữ liệu hai phía và log chính sách.**

## 12. Ca thực hành B: ping 100% loss nhưng HTTP trả 200

### 12.1. Bối cảnh giả định

```text
$ ping -n -c 5 203.0.113.20
5 packets transmitted, 0 received, 100% packet loss

$ nc -vz -w 3 203.0.113.20 443
Connection to 203.0.113.20 443 port [tcp/https] succeeded!

$ curl -v https://api.example.test/health
* Trying 203.0.113.20:443...
* SSL certificate verify ok
< HTTP/1.1 200 OK
```

Phản hồi từ công cụ và header là **minh họa**.

### 12.2. Cách diễn giải

- Không có Echo Reply về client trong năm probe, nhưng TCP/443 và HTTPS ứng dụng đã hoạt động trong lượt thử.
- **Không thể coi máy chủ “down” hoặc “mạng bị đứt”.**
- ICMP Echo có thể bị policy/filter, host không phản hồi, hoặc phản hồi ICMP bị loss/rate-limit; không cần sửa ICMP nếu chính sách bảo mật thiết kế không cho ping.
- Nếu đội vận hành yêu cầu monitor qua ICMP, đây là vấn đề **monitoring policy/method** cần đối chiếu, không đồng nghĩa dịch vụ HTTP ngừng phục vụ.

Cách kiểm tra thêm: xem ACL cho protocol ICMP, log policy, đáp ứng HTTPS qua nhiều lượt và nguồn đối chứng; không thay chính sách firewall chỉ để biến ping thành màu xanh.

## 13. Ca thực hành C: DNS UDP/53 lỗi, TCP/53 thành công

### 13.1. Triệu chứng

Máy khách dùng resolver `10.20.0.53`. DNS query UDP không có phản hồi; ép TCP có kết quả:

```text
$ dig @10.20.0.53 api.example.test A +time=2 +tries=1
;; communications error to 10.20.0.53#53: timed out
;; no servers could be reached

$ dig +tcp @10.20.0.53 api.example.test A +time=2 +tries=1
;; ->>HEADER<<- opcode: QUERY, status: NOERROR
;; ANSWER SECTION:
api.example.test. 60 IN A 203.0.113.20
```

Đây là kịch bản giả định; output thật thay đổi theo phiên bản `dig`.

### 13.2. Tại sao ping không đủ?

Nếu `ping 10.20.0.53` có Echo Reply, điều đó **không xác nhận UDP/53**. Nếu ping timeout, điều đó cũng **không thay thế phép hỏi DNS** đã cho thấy TCP/53 có thể trả bản ghi.

Giả thuyết cần phân biệt:

- UDP/53 bị ACL/firewall drop trên đường hoặc chiều về.
- DNS daemon không bind UDP hoặc xử lý UDP có vấn đề, trong khi TCP hoạt động.
- Rate-limit / quá tải hoặc path MTU/fragmentation tác động đến UDP.
- Client gửi query đến sai interface/nguồn IP, trong khi phép TCP dùng route khác.
- Server đã nhận và trả UDP response nhưng client không thấy.

Phép thử xác minh: capture đúng client và server trên UDP/53 cùng thời gian, DNS server log, ACL hit counter và thử DNS record nhỏ đã biết. Nếu server nhận query nhưng không gửi response, tập trung resolver/process/policy; nếu server gửi nhưng client không nhận, kiểm tra chiều về/NAT/filter. Không tuyên bố “UDP port bị chặn” khi chỉ có một timeout.

## 14. Ca thực hành D: gateway trả 504 dù ping và TCP đều tốt

### 14.1. Bối cảnh

Client gọi `https://api.example.test/orders`. Kết quả:

```text
ping gateway IP:                 Echo Reply
TCP connect to gateway:443:      success
TLS handshake and verification:  success
HTTP status:                     504 Gateway Timeout
Gateway request ID:              ex-504-21
Gateway error log:               upstream connect timeout to 10.20.8.14:8080
```

### 14.2. Diễn giải ranh giới lỗi

- Client→gateway **đã** đi qua TCP và TLS; Echo không cung cấp thông tin thêm về nguyên nhân 504.
- 504 là phản hồi HTTP do gateway hoặc thành phần trung gian sinh theo hành vi cụ thể; cần tra config/log để biết timeout ở connect hay read.
- Lỗi có thể nằm gateway→backend (route, firewall, listener, backend tải cao) hoặc ở giai đoạn upstream khác.
- Chạy `ping` backend từ client **không thay thế** phép thử từ gateway tới backend bằng đúng protocol/cổng.

Phép thử tại gateway có quyền:

```bash
nc -vz -w 3 10.20.8.14 8080
curl -v --connect-timeout 3 --max-time 10 \
  http://10.20.8.14:8080/health
```

Nếu backend dùng virtual host, mTLS hoặc authentication, dùng test tương đương đã được phê duyệt; `curl` không header hoặc auth có thể trả khác request thật. Đối chiếu request ID và log application/backend trước khi sửa.

## 15. Ca thực hành E: UDP/443 (HTTP/3) lỗi, HTTPS/TCP vẫn khỏe

### 15.1. Triệu chứng

Người dùng trên một VPN báo một số trình duyệt tải web chậm. Với cùng hostname/IP và điều kiện hợp lệ:

```text
ICMP Echo:                    no reply
curl --http1.1 https://...:   HTTP 200, TLS verified
curl --http3-only https://...: QUIC handshake timeout
```

### 15.2. Hướng điều tra

- Kiểm tra browser/client có thực sự dùng HTTP/3/QUIC không, server có quảng bá hỗ trợ và curl build có HTTP/3 không.
- So UDP/443 firewall policy, NAT state/idle timeout, loss/MTU của VPN, UDP response trên hai phía.
- Kiểm tra certificate/ALPN/QUIC server và hành vi fallback của ứng dụng.
- Không mặc định “không ping được” giải thích QUIC timeout.
- Không kết luận toàn bộ UDP trên mạng bị chặn chỉ từ một UDP/443 path lỗi.

Nếu dịch vụ cần HTTP/3, tiêu chí phục hồi phải là **request HTTP/3 thật thành công**, không chỉ TCP/443; nếu fallback TCP là thiết kế chấp nhận được, cần xác nhận chất lượng dịch vụ và SLO trước khi đóng sự cố.

## 16. ICMP và Path MTU: ping gói nhỏ thành công nhưng dịch vụ treo

### 16.1. Mô hình lỗi

Một tunnel/VPN có MTU hiệu dụng nhỏ hơn đường vật lý. Echo Request nhỏ vẫn thành công, TCP connect tới 443 cũng thành công vì SYN/SYN-ACK nhỏ; nhưng khi truyền dữ liệu lớn, một chặng cần báo **Fragmentation Needed** (IPv4 với DF) hoặc **ICMPv6 Packet Too Big**, và thông báo bị chặn trên đường. Hậu quả có thể là HTTPS treo khi tải response lớn hoặc một số UDP datagram không được nhận.

```text
Ping nhỏ -------------> thành công
TCP SYN --------------> SYN-ACK
TLS/HTTP request -----> có thể thành công
Data packet lớn ------> không đi qua MTU chặng nhỏ hơn
ICMP error cần thiết -> bị lọc / không về nguồn
Ứng dụng chờ / retry   -> timeout
```

### 16.2. Phép thử có kiểm soát

- Xác định interface/tunnel/route của flow và MTU cấu hình.
- Ghi kích thước gói/flags DF, thông báo ICMP PTB/Fragmentation Needed, TCP retransmission.
- So ứng dụng với payload nhỏ và payload lớn; giữ hostname/IP, nguồn, đích và protocol tương đương.
- Bắt gói ở hai phía ranh giới nghi lỗi nếu có quyền; xét offloading (TSO/GRO/LRO) khi nhìn kích thước packet từ host.
- Không tắt chặn ICMP toàn hệ thống hoặc hạ MTU đại trà trước khi xác nhận bằng chứng và thiết kế mạng.

**Điểm quan trọng:** Echo thành công và TCP handshake thành công không đủ chứng minh đường xử lý các packet/data size mà ứng dụng thực tế sử dụng.

## 17. Hướng dẫn dùng packet capture để đối chiếu ba loại luồng

### 17.1. Chọn điểm quan sát và bộ lọc

Ví dụ Linux, giới hạn số gói và đúng IP:

```bash
# ICMPv4 Echo và lỗi khác giữa client và đích
sudo tcpdump -ni any -tttt -c 30 \
  'icmp and host 203.0.113.20'

# TCP/443: xem SYN, SYN-ACK, ACK, RST và retransmission
sudo tcpdump -ni any -tttt -c 50 \
  'host 203.0.113.20 and tcp port 443'

# DNS/53: xem UDP query/response ở point quan sát được phép
sudo tcpdump -ni any -tttt -c 50 \
  'host 10.20.0.53 and udp port 53'

# ICMPv6: bao gồm Echo, Packet Too Big và thông báo khác
sudo tcpdump -ni any -tttt -c 30 'icmp6'
```

Trên mạng production, packet capture chỉ thực hiện với quyền phù hợp, scope/IP/port/thời gian nhỏ và bảo vệ dữ liệu nhạy cảm. Filter ICMP có thể không nhận hết thông điệp lỗi liên quan khi IP bên ngoài khác đích ban đầu; cần đọc ICMP payload trích header gói gây lỗi khi điều tra sâu.

### 17.2. Phải xem được cả chiều đi và chiều về

| Capture tại nguồn | Capture tại đích | Ý nghĩa ưu tiên |
|---|---|---|
| Echo Request gửi, không Echo Reply | Không thấy Request | Nghi đường đi, NAT, ACL, sai điểm bắt hoặc thời gian/bộ lọc |
| Echo Request gửi, không Reply | Thấy Request, không Reply | Host ICMP policy, kernel/control plane hoặc capture chưa đủ |
| TCP SYN lặp lại | Không thấy SYN | Chặng đường trước đích/điểm capture hoặc NAT/ACL |
| TCP SYN lặp lại | Có SYN và SYN-ACK rời đích | Nghi chiều về, NAT, asymmetry hoặc bộ lọc |
| TCP SYN, nhận RST | Có RST từ đích | Listener không tồn tại hoặc từ chối, cần đối chiếu OS/firewall |
| UDP query gửi, không response | Server nhận và gửi UDP response | Nghi đường phản hồi, NAT/ACL hoặc capture ở client |
| UDP query gửi, không response | Server nhận query nhưng không response | Nghi listener, protocol validity, policy, server load |
| HTTP 504 từ gateway | Gateway ghi upstream timeout | Chuyển điểm đo sang gateway→upstream, không dừng ở ping |

**NAT/proxy có thể biến đổi IP/port**: hai phía không nhất thiết nhìn cùng 5-tuple. Ghép kết nối bằng timestamp, NAT/session mapping, interface, request ID hoặc log chuyển tiếp. Clock lệch có thể khiến bạn ghép sai sự kiện; luôn ghi múi giờ và kiểm tra NTP/time sync.

### 17.3. Chỉ capture một đầu không đủ “kết án” firewall nào

Nếu client không nhận SYN-ACK, nguyên nhân có thể là SYN không đến server, server không phản hồi, hoặc SYN-ACK không quay lại. Muốn xác định thiết bị/chính sách cụ thể phải có **cặp chứng cứ** trước/sau ranh giới hoặc log rule/policy khớp source, destination, protocol, port và thời gian. Không khẳng định “firewall chặn” chỉ vì một `nc` timeout.

## 18. Mẫu quy trình chẩn đoán thực tế

### Bước 1 — Mô tả đúng yêu cầu lỗi

Ví dụ:

> “Từ máy `client-17` qua VPN, 8/20 yêu cầu `GET https://api.example.test/health` timeout trong 09:10–09:15 ICT; từ máy Ethernet đối chứng cùng lúc, 20/20 thành công”.

Ghi IP nguồn, hostname/IP đích, port, giao thức ứng dụng, thời gian, mã lỗi và số lần. Nếu chỉ có “ping chậm”, chưa biết dịch vụ nào chịu ảnh hưởng.

### Bước 2 — Xác minh DNS và IP thực tế

```bash
getent ahosts api.example.test
ip route get 203.0.113.20
```

Không dùng ping hostname rồi curl hostname khác mà không ghi IP nhận từ DNS. Nếu nhiều A/AAAA, cố định IP hợp lệ khi thiết kế phép thử so sánh và vẫn giữ đúng hostname/SNI ở tầng TLS.

### Bước 3 — Đo Echo có giới hạn

```bash
ping -n -c 5 -W 2 203.0.113.20
```

Ghi số lượng gửi/nhận, RTT/loss của sample, kích thước packet, IP nguồn và thời điểm. Không coi kết quả là pass/fail của port.

### Bước 4 — Đo đúng protocol và port của dịch vụ

- Dịch vụ **TCP**: `nc`/`Test-NetConnection` để xác minh TCP connect; sau đó dùng client ứng dụng, như `curl` cho HTTPS.
- Dịch vụ **UDP**: gửi yêu cầu hợp lệ của protocol (DNS `dig`, QUIC/HTTP/3, client được phê duyệt), kiểm tra response và log.
- Nếu có proxy/LB: xác định điểm TCP/TLS termination và tiếp tục đo ở chặng upstream.

### Bước 5 — So sánh từng tầng

Ví dụ:

```text
DNS A              PASS: api.example.test -> 203.0.113.20
ICMP Echo          FAIL: 0/5 Reply
TCP 443            PASS: handshake 28 ms
TLS verification   PASS
HTTP GET /health   PASS: 200 in 74 ms
Conclusion         HTTP endpoint available despite ICMP policy/loss
```

Dòng kết luận là **lượt thử trong điều kiện đã ghi**, chưa chứng minh mọi thời điểm hoặc mọi endpoint đều khỏe.

### Bước 6 — Đặt giả thuyết riêng cho điểm thất bại

Nếu TCP timeout: xem route và capture SYN/SYN-ACK. Nếu UDP không response: xem đúng request/response và ICMP errors. Nếu TLS error: xem SNI, cert và CA. Nếu HTTP 5xx: xem gateway, backend và request ID. Mỗi giả thuyết cần dự đoán và phép thử phân biệt.

### Bước 7 — Đối chiếu đầu nhận và log

Dữ liệu hai phía: listener, firewall policies, counters, packet capture, DNS/application/server logs, route chiều về. Ghi lại phần chưa quan sát; không “điền” nguyên nhân khi bằng chứng thiếu.

### Bước 8 — Kiểm chứng phục hồi ở đúng tầng

Nếu sửa firewall cho TCP/443, phải test TCP/443 và HTTPS thật, không chỉ `ping`. Nếu xử lý UDP/53, xác minh DNS query/response và ứng dụng dùng resolver đó. Nếu xử lý PMTU, thử payload ứng dụng thật ở kích thước từng gây lỗi. Ghi lại tỷ lệ lỗi và latency qua nhiều lượt, đối chiếu nhóm khỏe.

## 19. Những lỗi tư duy thường gặp

| Suy luận dễ mắc | Vì sao chưa đúng | Cách chứng minh đúng |
|---|---|---|
| “Ping được thì cổng 443 mở” | ICMP không có TCP port, firewall/listener độc lập | TCP connect đúng IP:443 và HTTPS request |
| “Ping không được thì server down” | ICMP có thể bị block/rate-limit | TCP/UDP app test, log, đối chứng |
| “TCP connect thành công thì website khỏe” | TLS, HTTP, backend, auth còn có thể lỗi | `curl -v`, response, request ID và ứng dụng |
| “UDP send không báo lỗi thì UDP port mở” | UDP không bắt tay, có thể không nhận response | Gửi request hợp lệ và nhận response/đối chiếu capture |
| “Không thấy ICMP Port Unreachable nên UDP listener có thật” | ICMP error có thể bị filter/rate-limit | Server listener, application log, protocol response |
| “Traceroute có sao ở hop 5 nên hop 5 chặn tất cả” | Router có thể không trả Time Exceeded nhưng vẫn forward | Xem đích, probe TCP/UDP, nhiều điểm đo |
| “RTT 200 ms ở hop giữa là path luôn thêm 200 ms” | Control-plane response có thể chậm | So RTT đích và flow ứng dụng |
| “Ping 0% loss nghĩa là ứng dụng không mất gói” | Probe nhỏ/ít, transport và QoS khác | TCP retransmission, app loss/latency, capture |
| “HTTP 504 chứng minh DNS hỏng” | Đã nhận HTTP status từ gateway; upstream là nhánh cần đo | Correlate gateway/upstream log |
| “IPv4 ping tốt nên IPv6 HTTPS tốt” | Hai họ địa chỉ và route/chính sách khác | Test family/route đúng và TLS/HTTP |
| “Tắt mọi ICMP để an toàn” | ICMP error/PTB/ND rất cần cho IP/IPv6 | Xác định policy tối thiểu theo protocol/type/code |
| “Đổi nhiều rule sau một timeout là sửa nhanh” | Mất dấu nguyên nhân và gây rủi ro | Thiết kế phép thử phân biệt, thay đổi có quyền và rollback |

## 20. Nhật ký bằng chứng mẫu

```text
Incident: HTTPS reachable while ICMP Echo is blocked
Window: 2026-12-08T09:10:00+07:00 to 09:15:00+07:00
Client: client-17 | source IP: 10.20.4.18 | VPN: enabled
Target: api.example.test -> 203.0.113.20
Ping: IPv4, 5 probes, 0 Echo Replies, timeout=2s/probe
Route: source/interface/next-hop recorded from client
TCP 443: connect succeeded in 32 ms
TLS: certificate verified for api.example.test
HTTP: GET /health -> 200, total 83 ms, request ID ex-ic-102
Firewall evidence: ICMP Echo policy deny for this source/target
Assessment: ICMP Echo intentionally not answered; HTTPS usable for
            these requests during the observed window
Not proved: every API path remains healthy or all UDP protocols work
Next: choose service-aware monitoring, retain ICMP policy per design
```

Toàn bộ dữ liệu chỉ là ví dụ. Khi sự cố thật, lưu **lệnh, output, thời điểm, vị trí chạy, timeout, packet count, IP/port, protocol, trạng thái và phản hồi ứng dụng**. Log/capture có thể chứa thông tin nhận dạng hoặc nội dung nhạy cảm; chỉ thu phần cần thiết và chia sẻ theo quyền.

## 21. Bài tập tự đánh giá có đáp án

### Bài 1 — Ping thành công nhưng SSH thất bại

Máy Linux trả 10/10 Echo Reply từ `203.0.113.20`; `nc -vz -w 3 203.0.113.20 22` trả `Connection refused`.

**Câu hỏi:** Có kết luận server chết hoặc firewall chặn mọi traffic không?

**Đáp án:** Không. Echo thành công chứng minh mẫu ICMP có phản hồi; TCP/22 đã nhận dấu hiệu từ chối/reset từ host hoặc thiết bị. Kiểm tra đúng IP/port, SSH daemon có listen, host firewall/proxy, RST capture và log. Không kết luận có/không có firewall chỉ từ refused.

### Bài 2 — Ping 100% loss nhưng website chạy

`ping` không trả Echo; `curl https://api.example.test/health` hoàn tất TLS, nhận 200 trong 80 ms.

**Đáp án:** Với request đã thử, HTTPS hoạt động dù Echo không trả lời. Không sửa DNS/TCP để xử lý “ping đỏ” nếu mục tiêu monitor là HTTPS; cần kiểm tra ICMP policy riêng nếu chính sách yêu cầu ICMP.

### Bài 3 — UDP/53 và TCP/53 khác nhau

`dig @10.20.0.53 name.example.test A` timeout; `dig +tcp @10.20.0.53 name.example.test A` trả A record.

**Đáp án:** TCP/53 và DNS server có thể trả lời trong phép thử; đường UDP/53 hoặc ứng dụng UDP cần kiểm tra. Cần capture hai đầu, ACL/routing/NAT, daemon UDP listener và log. Không suy DNS hoàn toàn down.

### Bài 4 — Traceroute một hop dấu sao

`traceroute` cho hop 4 là `* * *`, hop 5 có RTT 20 ms, TCP/443 tới đích vẫn thành công.

**Đáp án:** Hop 4 có thể không phản hồi probe Time Exceeded hoặc rate-limit; vì downstream vẫn trả lời và TCP tới đích thành công, không đủ bằng chứng nó làm đứt forwarding. Chỉ xem đây là lỗ hổng quan sát trên loại probe đó.

### Bài 5 — Echo và TCP đều được nhưng upload vẫn treo

`ping` payload mặc định không loss, `nc` đến 443 thành công, nhưng upload file lớn qua HTTPS timeout, VPN đang bật.

**Đáp án:** Ưu tiên kiểm tra ứng dụng/server và giới hạn kích thước/policy, đồng thời xét MTU/PMTUD/ICMP Fragmentation Needed hoặc Packet Too Big, TCP retransmission, proxy/VPN và capture theo kích thước gói. Echo và SYN nhỏ không chứng minh truyền dữ liệu lớn thành công.

### Bài 6 — Phân biệt RST với ICMP error

Client thử TCP/8443 nhận TCP RST; gửi UDP datagram tới 8443 nhận ICMP Port Unreachable.

**Đáp án:** Hai phản hồi đến từ cơ chế protocol khác nhau. TCP RST là phản hồi TCP từ chối/reset; UDP không có handshake nên có thể được báo lỗi bằng ICMP. Cần đối chiếu listener và policy đúng protocol/port, không khẳng định cả hai đều là “ping bị chặn”.

### Bài 7 — IPv6 khác IPv4

`ping -4 api.example.test` thành công; `curl -6 https://api.example.test` timeout, trong khi `curl -4` nhận 200.

**Đáp án:** Phép thử sử dụng IPv4 và IPv6 khác nhau. Kiểm tra A/AAAA, IPv6 route, ACL, endpoint TLS/HTTP IPv6 và IP mà `curl` thật chọn; không dùng ping IPv4 để chứng minh đường IPv6.

### Bài 8 — Gateway 504

Client nhận Echo Reply của VIP, kết nối TCP/TLS đến VIP tốt nhưng HTTP trả 504; log VIP/proxy ghi upstream connect timeout.

**Đáp án:** Chặng client→VIP đã hoạt động đủ để nhận HTTP; cần đo từ gateway→upstream theo IP/port backend và so request ID/log. Ping VIP không đánh giá backend.

### Bài 9 — Không thấy UDP response

Client gửi một datagram tùy ý đến UDP/161; không nhận được phản hồi và không có ICMP error.

**Đáp án:** Chưa xác định cổng mở, đóng hay bị lọc; SNMP thường yêu cầu request có cấu trúc, community/user/quyền phù hợp, và dịch vụ có thể cố ý im lặng trước datagram sai. Dùng client hợp lệ trong phạm vi được phép, ghi response/log/capture; không dựa vào datagram tùy ý.

### Bài 10 — Tính loss của probe

Gửi 40 Echo Request, nhận 37 Echo Reply. Tính tỷ lệ không nhận được phản hồi và nêu giới hạn.

**Đáp án:** `(40 - 37) / 40 × 100% = 7,5%`. Đó là tỷ lệ Echo Reply không được quan sát trong 40 probe ở điều kiện đo, **không** phải tỷ lệ mất UDP datagram hoặc HTTP request toàn dịch vụ; cần tăng mẫu và đối chiếu cùng flow khi điều tra.

## 22. Checklist chẩn đoán đúng tầng

- [ ] Có mô tả triệu chứng dịch vụ thật, nguồn/đích, IP/port/protocol và khoảng thời gian.
- [ ] Phân biệt hostname với IP thực; xác minh A/AAAA, source IP, VPN/NAT/proxy.
- [ ] Ping ghi rõ **ICMP Echo** và số probe, timeout, RTT/loss; không gán nghĩa port status.
- [ ] TCP service được kiểm tra bằng TCP connect **đúng IP:port** rồi bằng client ứng dụng.
- [ ] UDP service được kiểm tra bằng **request/response hợp lệ** chứ không dựa riêng vào `nc -u`.
- [ ] Với HTTPS, kiểm tra TLS SNI/CA/hostname và HTTP status; không dùng `--insecure` làm kết luận.
- [ ] Nếu traceroute có dấu sao, xét rate-limit/control plane/ECMP và tiếp tục kiểm tra đến đích.
- [ ] Khi có TCP/UDP timeout, so capture/log nguồn và đích, xét đường chiều về/NAT.
- [ ] Nếu dữ liệu lớn lỗi dù ping và TCP connect tốt, xét MTU/PMTUD và thông báo ICMP phù hợp.
- [ ] Ghi rõ điều đã chứng minh và giả thuyết chưa xác nhận; tránh chỉ đích danh firewall/router từ một kết quả timeout.
- [ ] Sau khi được phép sửa, kiểm chứng lại đúng tầng bị lỗi và trải nghiệm ứng dụng qua nhiều lượt.

**Kết luận:** ICMP Echo là phép thử **một loại gói tin IP**, không phải phép kiểm tra khả năng sử dụng dịch vụ TCP hoặc UDP. Để chẩn đoán chính xác, hãy hỏi đúng câu hỏi: Echo có phản hồi không, TCP có hoàn tất handshake không, UDP application có trả response hợp lệ không, TLS và HTTP có thành công không, và tất cả các phép thử có thực sự dùng cùng nguồn/đích/thời điểm hay không. Khi ghép các bằng chứng đó với route, packet capture và log ở đúng ranh giới, ta có thể khoanh vùng nguyên nhân thay vì sửa cấu hình theo phỏng đoán.
