# ping, traceroute và giới hạn khi suy luận chất lượng TCP/UDP

`ping` và `traceroute` là các công cụ cơ bản để quan sát khả năng đi đến một địa chỉ IP và đường đi mà packet có thể đã qua. Chúng rất hữu ích khi bắt đầu điều tra mạng, nhưng kết quả của chúng không tự chứng minh một dịch vụ TCP hoặc UDP đang hoạt động tốt. `ping` thường đo phản hồi ICMP Echo; `traceroute` suy ra các hop bằng cách thay đổi TTL (IPv4) hoặc Hop Limit (IPv6). Traffic ICMP, TCP và UDP có thể bị firewall, router, QoS hoặc load balancer xử lý khác nhau.

Để đánh giá một ứng dụng, hãy dùng ping/traceroute như dữ liệu nền, sau đó kiểm tra đúng transport, port và giao thức ứng dụng. Một ping thành công không chứng minh TCP port đang mở; ping thất bại cũng không chứng minh server không thể truy cập. Tương tự, một hop không trả lời trong traceroute không nhất thiết làm packet ứng dụng bị mất.

## 1. ping đo điều gì?

`ping` thường gửi ICMP Echo Request đến địa chỉ đích và chờ ICMP Echo Reply. Công cụ đo thời gian từ lúc gửi request đến khi nhận reply, thường hiển thị dưới dạng round-trip time (RTT). Nó cũng đếm số request không nhận được reply trong thời gian chờ.

Ví dụ trên Linux:

```bash
ping -c 5 198.51.100.20
```

Một output giả định:

```text
5 packets transmitted, 5 received, 0% packet loss
rtt min/avg/max/mdev = 18.2/20.1/23.8/1.9 ms
```

Các trường thường gặp:

- **transmitted/received:** số Echo Request đã gửi và Echo Reply nhận được.
- **packet loss:** tỷ lệ request không nhận được reply trong cửa sổ timeout của công cụ.
- **min/avg/max:** RTT nhỏ nhất, trung bình và lớn nhất trong các reply nhận được.
- **mdev/stddev:** chỉ số biến động RTT theo cách tính của công cụ.

RTT là thời gian khứ hồi, không phải độ trễ một chiều. Nó bao gồm cả đường đi và đường về, cùng thời gian xử lý phản hồi ở endpoint. Không thể chia đôi RTT rồi coi kết quả là one-way latency nếu chưa biết hai chiều có độ trễ tương đương.

## 2. ICMP Echo không phải TCP handshake

ICMP là giao thức điều khiển ở tầng IP, không phải TCP hay UDP. Ping không mở TCP connection, không kiểm tra trạng thái listener của port và không gửi request theo định dạng ứng dụng.

| Kết quả ping | Điều có thể kết luận | Điều chưa thể kết luận |
| --- | --- | --- |
| Ping thành công | Có đường trao đổi ICMP Echo giữa hai endpoint tại thời điểm đo | TCP port mở, UDP service hoạt động, TLS thành công hoặc ứng dụng khỏe |
| Ping thất bại | Không nhận được Echo Reply theo timeout/cấu hình hiện tại | Host chắc chắn tắt hoặc mọi traffic TCP/UDP đều bị chặn |
| Ping có loss | ICMP Echo/Reply bị mất, bị lọc, bị giới hạn hoặc đường đi có vấn đề | Cùng tỷ lệ loss chắc chắn xảy ra với TCP/UDP ứng dụng |
| Ping RTT cao | ICMP round trip đang chậm | Request của ứng dụng có cùng latency hoặc server xử lý chậm |

Một server có thể chặn ICMP Echo nhưng vẫn phục vụ HTTPS trên TCP 443. Ngược lại, server có thể trả lời ping bình thường trong khi ứng dụng HTTPS bị dừng, port bị firewall chặn hoặc TLS handshake thất bại.

## 3. Vì sao ICMP có thể bị xử lý khác traffic ứng dụng?

Router và firewall có thể áp dụng policy riêng cho ICMP. Một số thiết bị giới hạn tốc độ ICMP message do router tự tạo, ưu tiên thấp cho traffic điều khiển hoặc chặn Echo Request ở ranh giới mạng. Điều đó có thể làm ping hoặc phản hồi traceroute bị mất trong khi packet được chuyển tiếp qua thiết bị vẫn đi bình thường.

Các nguyên nhân thường gặp:

- Firewall host hoặc network chặn ICMP Echo Request/Reply.
- Router rate-limit ICMP Time Exceeded hoặc Echo Reply.
- Control plane của router bận và xử lý phản hồi ICMP chậm hơn forwarding traffic.
- QoS phân loại ICMP khác TCP/UDP hoặc ứng dụng dùng DSCP khác.
- Đường đi/đường về của ICMP khác đường đi của traffic ứng dụng.
- Endpoint trả lời ICMP nhưng service process hoặc listener không hoạt động.

Vì vậy, ping là phép thử hữu ích về ICMP reachability, không phải phép đo thay thế cho transaction của ứng dụng.

## 4. TTL và Hop Limit hoạt động như thế nào?

Trong IPv4, trường **Time To Live (TTL)** giảm ít nhất một đơn vị khi packet được router chuyển tiếp. Trong IPv6, trường tương ứng là **Hop Limit**. Khi giá trị về 0, router loại packet và thường gửi ICMP Time Exceeded về địa chỉ nguồn, nếu policy cho phép.

TTL/Hop Limit ngăn packet quay vòng vô hạn trong mạng. Traceroute tận dụng hành vi này bằng cách gửi các probe với TTL/Hop Limit tăng dần:

1. Probe đầu tiên có TTL/Hop Limit bằng 1; router hop đầu tiên giảm về 0 và có thể trả Time Exceeded.
2. Probe tiếp theo dùng giá trị 2; hop thứ hai có thể trả lời.
3. Công cụ tiếp tục tăng giá trị để khám phá các hop kế tiếp.
4. Khi probe đến đích, phản hồi kết thúc phụ thuộc loại probe và cách endpoint xử lý.

```mermaid
sequenceDiagram
    participant C as Máy chạy traceroute
    participant R1 as Router hop 1
    participant R2 as Router hop 2
    participant D as Đích
    C->>R1: Probe TTL=1
    R1-->>C: ICMP Time Exceeded
    C->>R1: Probe TTL=2
    R1->>R2: TTL còn 1
    R2-->>C: ICMP Time Exceeded
    C->>R1: Probe TTL=3
    R1->>R2: TTL còn 2
    R2->>D: TTL còn 1
    D-->>C: Phản hồi kết thúc theo loại probe
```

Traceroute không yêu cầu router tiết lộ toàn bộ bảng định tuyến. Nó chỉ suy ra các hop từ phản hồi nhận được đối với những probe cụ thể.

## 5. Các kiểu probe của traceroute

Traceroute có nhiều chế độ. Chúng khác nhau ở giao thức probe và phản hồi được dùng để nhận diện đích:

| Kiểu probe | Cách hoạt động khái quát | Giới hạn cần nhớ |
| --- | --- | --- |
| UDP-based | Gửi UDP probe với TTL tăng dần; đích có thể trả ICMP Port Unreachable nếu port không có dịch vụ | Firewall có thể chặn UDP hoặc ICMP; port probe không đại diện cho ứng dụng UDP thật |
| ICMP-based | Gửi ICMP Echo hoặc probe ICMP với TTL tăng dần | Có thể bị policy ICMP xử lý khác traffic ứng dụng |
| TCP-based | Gửi TCP SYN probe đến port được chọn; phản hồi TCP/ICMP giúp nhận diện đích hoặc hop | Gần với đường TCP đến port đó hơn, nhưng vẫn không thay thế đầy đủ kết nối/TLS/request thực |

Trên Linux, `traceroute` thường có các tùy chọn chọn UDP, ICMP hoặc TCP tùy phiên bản/cài đặt. Đọc `traceroute --help` hoặc man page trên máy đang dùng vì cú pháp và chế độ mặc định có thể khác. Một số ví dụ phổ biến:

```bash
# Traceroute mặc định của bản cài đặt
traceroute -n 198.51.100.20

# Dùng ICMP probe
traceroute -I -n 198.51.100.20

# Dùng TCP SYN probe đến cổng HTTPS
traceroute -T -p 443 -n 198.51.100.20
```

Không phải mọi hệ điều hành đều hỗ trợ cùng tùy chọn. Trên Windows, `tracert` dùng ICMP Echo Request với TTL tăng dần; `pathping` bổ sung thống kê theo thời gian. Với IPv6, dùng `ping -6`/`ping6` và `traceroute6`/`traceroute -6` tùy nền tảng.

## 6. Đọc từng hop trong traceroute đúng cách

Mỗi dòng hop thường hiển thị số hop, địa chỉ router phản hồi và RTT của từng probe. Ví dụ minh họa:

```text
 1  192.0.2.1       1.2 ms   1.0 ms   1.1 ms
 2  198.51.100.1    8.4 ms   8.1 ms   8.6 ms
 3  *               *        *        (no reply)
 4  203.0.113.9    18.5 ms  18.1 ms  18.8 ms
 5  198.51.100.20  20.0 ms  19.7 ms  20.3 ms
```

Hop 3 không phản hồi probe, nhưng hop 4 và đích vẫn phản hồi. Điều đó thường cho thấy hop 3 không gửi hoặc không cho phép phản hồi traceroute; nó không chứng minh packet chuyển tiếp qua hop 3 bị mất. Router có thể forward traffic bình thường nhưng rate-limit hoặc filter ICMP Time Exceeded.

RTT của mỗi hop là thời gian từ nguồn đến hop đó rồi quay lại nguồn, không phải thời gian riêng để đi qua router đó. Nếu hop 2 có RTT 8 ms và hop 4 có RTT 18 ms, không thể kết luận hop 3 gây thêm đúng 10 ms. Phản hồi ICMP của từng router có thể đi về theo đường khác và chịu queueing/control-plane delay khác nhau.

Nếu một hop hiển thị RTT cao nhưng các hop sau và đích có RTT thấp ổn định, có thể router đó chỉ phản hồi ICMP chậm hoặc bị giới hạn ưu tiên. Nếu RTT tăng bắt đầu từ một điểm và duy trì ở tất cả hop sau, đó là manh mối về thay đổi đường đi hoặc queueing, nhưng vẫn cần kiểm chứng bằng traffic ứng dụng và capture.

## 7. Dấu sao `*` không đồng nghĩa packet loss

Dấu `*` thường có nghĩa probe không nhận được phản hồi trong timeout. Các nguyên nhân có thể gồm:

- Router không tạo ICMP Time Exceeded cho probe.
- Firewall lọc probe hoặc ICMP response.
- Control plane rate-limit phản hồi.
- Probe hoặc response bị mất trên đường đi/đường về.
- Router không gửi phản hồi cho loại probe đó.
- Đích không trả loại response mà traceroute mong đợi.

Nếu hop tiếp theo hoặc đích trả lời ổn định, không nên báo hop `*` là điểm mất traffic. Nếu tất cả hop từ một vị trí trở đi đều không phản hồi, có thể có filtering hoặc mất đường, nhưng traceroute một mình không xác định được chính xác thiết bị drop.

## 8. Asymmetric routing và đường về của probe

Traceroute quan sát phản hồi từ router/đích quay về nguồn. Đường phản hồi có thể khác đường probe đi đến hop. Vì vậy RTT hiển thị là kết quả của cả hai chiều và thời gian xử lý phản hồi.

Trong mạng có nhiều ISP, ECMP, VPN hoặc policy-based routing:

- Probe ICMP có thể đi tuyến khác TCP traffic đến cùng địa chỉ.
- TCP SYN probe đến port 443 có thể được hash sang một nhánh ECMP khác UDP probe.
- Phản hồi từ router có thể quay về qua một gateway khác.
- NAT hoặc firewall stateful có thể làm một chiều thành công nhưng chiều kia bị drop.
- Route có thể thay đổi giữa các lần đo do ECMP, failover hoặc thay đổi topology.

Để phân tích một ứng dụng cụ thể, hãy cố định các yếu tố có thể: địa chỉ đích, source interface/address, giao thức và port. Dùng traceroute TCP đến đúng port ứng dụng khi cần kiểm tra đường gần với TCP flow, nhưng vẫn phải xác nhận bằng kết nối thật.

## 9. ECMP và đường đi thay đổi giữa các probe

Router dùng ECMP có thể chọn next hop dựa trên hash của flow tuple. Nếu traceroute thay đổi source port hoặc các trường khác giữa probe, từng probe có thể đi theo nhánh khác nhau. Kết quả là cùng một hop number có thể hiện nhiều địa chỉ router hoặc RTT dao động.

Một số công cụ giữ các trường flow ổn định (cách tiếp cận thường gắn với Paris traceroute) để giảm việc probe bị hash sang nhiều nhánh khác nhau. Tuy nhiên, giữ tuple ổn định không đảm bảo mọi thiết bị trên đường đều dùng cùng thuật toán hash hoặc topology không đổi.

Khi thấy hop thay đổi giữa các lần chạy:

1. Kiểm tra xem công cụ có thay source port/flow identifier giữa probe không.
2. Thử chế độ giữ flow tuple ổn định nếu công cụ hỗ trợ.
3. So sánh nhiều lần đo trong cùng khoảng thời gian.
4. Kiểm tra route/ECMP trên router nếu có quyền quản trị.
5. Không vội kết luận có routing loop chỉ vì đường probe thay đổi.

## 10. Ping với kích thước packet và PMTU

Ping thường gửi payload nhỏ. Một ứng dụng có thể gửi packet lớn hơn và gặp vấn đề MTU/Path MTU Discovery dù ping mặc định thành công.

Có thể thử kích thước payload khác nhau hoặc kiểm tra không phân mảnh theo công cụ/hệ điều hành. Ví dụ trên Linux IPv4:

```bash
# Ping với payload ICMP 1200 byte
ping -s 1200 -c 3 198.51.100.20

# Thử đặt Don't Fragment (tùy phiên bản ping/kernel)
ping -M do -s 1472 -c 3 198.51.100.20
```

Kích thước `1472` chỉ là ví dụ thường dùng cho IPv4 trên MTU 1500 với header IPv4 20 byte và ICMP header 8 byte; không phải giá trị phù hợp cho mọi đường. Tunnel/VPN, IPv6, IP options hoặc extension headers làm thay đổi kích thước khả dụng. Một ICMP packet lớn thành công cũng không tự chứng minh mọi UDP/TCP payload có cùng kích thước sẽ thành công, vì policy và đường đi có thể khác.

`tracepath` trên Linux có thể hỗ trợ khám phá Path MTU bằng cách sử dụng cơ chế liên quan đến UDP và ICMP. PMTU troubleshooting cần kiểm tra cả ICMP Fragmentation Needed (IPv4) hoặc Packet Too Big (IPv6), vì chặn các thông báo này có thể gây PMTU black hole.

## 11. Kiểm tra TCP service thật

Để biết TCP port có chấp nhận kết nối hay không, hãy thử kết nối TCP đến đúng địa chỉ và port. Trên Linux/macOS, nếu có netcat:

```bash
# Kiểm tra TCP connect đến HTTPS
nc -vz -w 3 198.51.100.20 443
```

Kiểm tra TCP connect thành công chỉ xác nhận handshake TCP hoàn tất tại endpoint đang trả lời. Nó chưa chứng minh TLS certificate hợp lệ, HTTP route hoạt động hay backend xử lý đúng.

Để kiểm tra HTTPS ở tầng ứng dụng:

```bash
curl -v --connect-timeout 3 --max-time 10 https://example.com/
```

Hoặc kiểm tra TLS handshake và certificate chain bằng OpenSSL:

```bash
openssl s_client -connect example.com:443 -servername example.com
```

Trên Windows PowerShell:

```powershell
Test-NetConnection example.com -Port 443 -InformationLevel Detailed
```

`TcpTestSucceeded` cho biết TCP connection test có thành công hay không; nó không kiểm tra đầy đủ HTTP semantics hoặc xác thực ứng dụng.

## 12. Kiểm tra UDP service thật

UDP không có handshake tương đương TCP. Một lời gọi gửi datagram thành công chỉ cho biết local stack chấp nhận dữ liệu để gửi; nó không chứng minh datagram đã đến server hoặc server đã xử lý.

Để kiểm tra UDP, cần gửi một request hợp lệ theo giao thức ứng dụng và chờ response tương ứng. Ví dụ, kiểm tra DNS bằng `dig`:

```bash
dig @198.51.100.53 example.com A +time=2 +tries=1
```

Lệnh này kiểm tra một DNS transaction qua server được chỉ định; kết quả còn phụ thuộc DNS transport, policy, recursion và nội dung query. Nếu cần xác định UDP hay TCP, hãy chỉ định transport rõ theo tùy chọn của công cụ, ví dụ `+tcp` để dùng TCP.

Với dịch vụ UDP riêng, dùng client protocol-aware có timeout và request ID. Log ở server hoặc packet capture hai đầu giúp xác định datagram đã đến và response có quay về hay không. `nc -u` gửi datagram nhưng nếu không có response theo protocol thì kết quả không chứng minh delivery.

## 13. Dùng MTR/pathping để quan sát theo thời gian

`mtr` kết hợp traceroute và ping lặp lại để quan sát RTT/loss theo từng hop trong một khoảng thời gian. Trên Windows, `pathping` thực hiện phân tích tương tự theo cách riêng.

Ví dụ Linux:

```bash
# MTR dạng report
mtr -r -c 50 198.51.100.20

# MTR dùng TCP probe đến cổng 443 nếu bản cài đặt hỗ trợ
mtr -T -P 443 -r -c 50 198.51.100.20
```

Ví dụ Windows:

```powershell
pathping -n 198.51.100.20
```

MTR/pathping hữu ích để thấy biến động theo thời gian, nhưng tỷ lệ loss ở một hop trung gian có thể chỉ phản ánh router giới hạn phản hồi control-plane. Nếu các hop phía sau và đích không có loss tương ứng, không nên coi loss tại hop đó là loss forwarding.

## 14. Bảng diễn giải tình huống thường gặp

| Kết quả | Suy luận hợp lý | Bước kiểm tra tiếp theo |
| --- | --- | --- |
| Ping thất bại, TCP 443 thành công | ICMP có thể bị chặn/giới hạn trong khi TCP được phép | Kiểm tra ứng dụng HTTPS và policy ICMP |
| Ping thành công, TCP 443 thất bại | Host trả lời ICMP nhưng port/service hoặc TCP path có vấn đề | `nc -vz`, `Test-NetConnection`, firewall và server listener |
| TCP connect thành công, HTTPS thất bại | TCP path hoạt động nhưng TLS/HTTP/application có lỗi | `curl -v`, `openssl s_client`, server logs |
| UDP request timeout nhưng ping thành công | ICMP reachability không chứng minh UDP service hoạt động | Gửi request UDP hợp lệ, capture hai đầu, kiểm tra NAT/firewall |
| Traceroute có `*` ở một hop nhưng đích trả lời | Hop không trả probe/ICMP; forwarding vẫn có thể bình thường | So sánh hop sau, loại probe và policy thiết bị |
| RTT một hop cao, các hop sau thấp | Router có thể phản hồi ICMP chậm hoặc rate-limit | Đánh giá RTT đích và traffic ứng dụng thay vì hop riêng lẻ |
| Loss xuất hiện từ một hop và kéo dài đến đích | Có thể có loss trên path từ khu vực đó trở đi | Kiểm tra nhiều lần, probe cùng flow và capture tại hai đầu |
| UDP traceroute khác TCP traceroute | Policy/ECMP có thể xử lý hai loại traffic khác nhau | Kiểm tra đúng port/protocol của ứng dụng và route policy |

## 15. Quy trình chẩn đoán có hệ thống

1. Xác định chính xác triệu chứng: không reach được host, TCP connect fail, UDP request timeout, TLS fail hay application response chậm.
2. Chạy ping với số mẫu đủ để quan sát RTT/loss, ghi rõ source interface/address nếu máy có nhiều đường ra.
3. Chạy traceroute đến cùng địa chỉ; thử ICMP và TCP probe đến port ứng dụng nếu công cụ hỗ trợ.
4. Đọc `*` như “không nhận được phản hồi probe”, không mặc định là packet ứng dụng bị mất.
5. Kiểm tra đúng transport: TCP connect đến port thật; UDP dùng request hợp lệ của service và response tương ứng.
6. Nếu nghi MTU, thử payload có kiểm soát và kiểm tra PMTU/ICMP errors.
7. Nếu nghi routing bất đối xứng hoặc ECMP, capture hai đầu, giữ flow tuple ổn định và kiểm tra route cả hai chiều.
8. Đối chiếu network RTT với TLS/HTTP/DNS/application latency và log phía server.
9. Lặp lại phép đo theo thời gian và từ nhiều điểm quan sát; lưu timestamp, source, destination, protocol, port và tool options.

## 16. Những điểm cần nhớ

- Ping thường đo ICMP Echo RTT/loss, không kiểm tra TCP port hoặc UDP application transaction.
- Ping thành công không chứng minh service khỏe; ping thất bại không chứng minh host hoặc mọi transport đều unreachable.
- Traceroute dùng TTL IPv4 hoặc Hop Limit IPv6 tăng dần để suy ra các hop qua phản hồi Time Exceeded.
- Traceroute có thể dùng UDP, ICMP hoặc TCP probe; kết quả phụ thuộc loại probe và policy mạng.
- RTT của mỗi hop là round trip từ nguồn đến hop rồi quay lại, không phải latency riêng của router đó.
- Dấu `*` nghĩa probe không nhận được phản hồi; router vẫn có thể forward traffic bình thường.
- ECMP, asymmetric routing, firewall và ICMP rate limiting có thể làm kết quả traceroute khác nhau giữa các lần đo.
- Ping packet nhỏ không loại trừ vấn đề MTU/PMTU với traffic lớn.
- Kiểm tra TCP bằng connect đến đúng port; kiểm tra UDP bằng request/response đúng giao thức.
- Kết hợp ping, traceroute/MTR, packet capture, transport-specific tests và application logs để kết luận chất lượng TCP/UDP.
