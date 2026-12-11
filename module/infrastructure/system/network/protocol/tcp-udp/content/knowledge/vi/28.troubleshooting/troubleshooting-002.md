# Connect timeout, SYN không có phản hồi và đường đi bị lọc

Một TCP client gọi connect() nhưng chờ lâu rồi timeout thường có nghĩa là handshake TCP chưa hoàn tất trong thời hạn mà hệ điều hành hoặc ứng dụng cho phép. Một nguyên nhân thường gặp là client gửi SYN nhưng không nhận được SYN-ACK hoặc RST. Tuy nhiên, chỉ nhìn thấy “connect timeout” chưa đủ để kết luận server tắt, port đóng hay firewall đang chặn: packet có thể bị mất ở chiều đi, chiều về, bị lọc im lặng, đi sai route, bị NAT làm mất state hoặc server không đủ tài nguyên để phản hồi.

Chẩn đoán cần xác định chính xác TCP handshake đang dừng ở đâu. Bắt packet ở client và server, kiểm tra route theo đúng địa chỉ nguồn/đích, xem trạng thái socket và đối chiếu firewall/NAT giúp phân biệt các trường hợp. Kết quả ping hoặc traceroute chỉ là manh mối; phép thử quyết định vẫn là kết nối TCP đến đúng địa chỉ, port và đường mạng của ứng dụng.

## 1. TCP connect diễn ra như thế nào?

TCP thiết lập kết nối bằng three-way handshake:

~~~text
Client                                      Server
  |                                           |
  |--------------- SYN --------------------->|
  |                                           |
  |<-------------- SYN-ACK ------------------|
  |                                           |
  |--------------- ACK --------------------->|
  |                                           |
  |          Connection established           |
~~~

- **SYN:** client yêu cầu bắt đầu kết nối và gửi initial sequence number.
- **SYN-ACK:** server chấp nhận yêu cầu ở tầng TCP và phản hồi sequence number của mình cùng ACK cho SYN.
- **ACK:** client xác nhận SYN-ACK; handshake hoàn tất.

Sau handshake, hai đầu có thể trao đổi dữ liệu. Nếu ứng dụng dùng TLS, TLS handshake và xác thực certificate diễn ra sau khi TCP đã kết nối, nên TCP connect thành công chưa chứng minh TLS hoặc HTTP hoạt động.

Khi client không nhận được phản hồi phù hợp, kernel có thể retransmit SYN theo lịch backoff. Nếu hết số lần thử hoặc deadline, connect() trả lỗi. Thời gian timeout phụ thuộc hệ điều hành, cấu hình TCP và deadline do ứng dụng đặt.

## 2. Phân biệt timeout, connection refused và unreachable

Các lỗi kết nối thường có ý nghĩa khác nhau:

| Kết quả | Biểu hiện thường gặp | Diễn giải ban đầu |
|---|---|---|
| Connect timeout | SYN được gửi lại nhưng không có phản hồi hoàn tất handshake trước deadline | Packet hoặc phản hồi có thể bị drop, lọc, mất route hoặc endpoint không phản hồi |
| Connection refused | Nhận TCP RST hoặc lỗi tương đương | Endpoint/middlebox chủ động từ chối; thường không có listener hoặc firewall dùng REJECT |
| Network unreachable | Lỗi route/network unreachable, đôi khi nhận ICMP unreachable | Host hoặc router không có đường đi phù hợp, hoặc có policy từ chối |
| Host unreachable | Lỗi host unreachable hoặc ICMP báo không đến được host | Neighbor resolution, route hoặc mạng tới host có vấn đề |
| Permission denied | Lỗi quyền cục bộ hoặc policy | Socket/ứng dụng bị policy trên máy ngăn tạo kết nối |
| TLS/HTTP error sau connect | TCP handshake đã hoàn tất | Điều tra TLS, proxy hoặc ứng dụng thay vì SYN path |

**RST khác với timeout.** Khi port không có listener và hệ điều hành nhận SYN, nó thường trả RST để từ chối nhanh. Nếu firewall dùng DROP, packet bị loại im lặng và client thường tiếp tục retransmit SYN cho đến timeout. Firewall có thể dùng REJECT để trả RST hoặc ICMP error, vì vậy RST không nhất thiết do server process tạo ra.

Không nên ánh xạ mọi lỗi về một thông báo chung “server down”. Giữ lại mã lỗi hệ điều hành, địa chỉ IP đã chọn, port và thời gian xảy ra sẽ giúp khoanh vùng nhanh hơn.

## 3. SYN không có phản hồi có thể có nhiều nguyên nhân

Nếu client gửi SYN nhưng không thấy SYN-ACK hoặc RST, các khả năng chính gồm:

1. SYN không rời client vì route, policy hoặc lỗi local.
2. SYN rời client nhưng bị drop trên đường đi.
3. SYN đến server nhưng firewall host hoặc security policy drop.
4. Server nhận SYN nhưng TCP stack không thể xử lý hoặc phản hồi đúng hạn.
5. Server gửi SYN-ACK nhưng packet bị drop trên đường về.
6. SYN-ACK đến client nhưng client không chấp nhận do tuple, state hoặc policy không khớp.
7. NAT/load balancer không có mapping/state hợp lệ hoặc chọn backend không khỏe.

Một SYN không có reply là dấu hiệu cho biết handshake chưa tiến triển, không tự chỉ ra thiết bị nào gây ra vấn đề.

~~~mermaid
flowchart TD
    A["Client gọi connect()"] --> B["Client gửi SYN"]
    B --> C{"Server/đích có nhận SYN?"}
    C -->|Không| D["Kiểm tra route, ACL, firewall, NAT và đường đi"]
    C -->|Có| E{"Server có gửi SYN-ACK hoặc RST?"}
    E -->|Không| F["Kiểm tra listener, host firewall, backlog, tải server"]
    E -->|Có SYN-ACK| G{"Client có nhận SYN-ACK?"}
    E -->|Có RST| H["Kết nối bị từ chối: listener hoặc REJECT"]
    G -->|Không| I["Kiểm tra route chiều về, NAT state và ACL"]
    G -->|Có| J["Kiểm tra ACK cuối và trạng thái socket"]
    J --> K["TCP established; điều tra TLS/ứng dụng nếu vẫn lỗi"]
~~~

## 4. Bắt packet ở client: SYN có thật sự được gửi không?

Trên Linux, bắt gói đến đúng địa chỉ và port:

~~~bash
sudo tcpdump -ni any -nn -tttt -vv 'tcp and host 203.0.113.20 and port 443'
~~~

Thay địa chỉ và port bằng endpoint đang điều tra. Interface any bắt trên các interface phù hợp của Linux; trên hệ điều hành khác, chọn interface cụ thể.

Chỉ lọc SYN đầu tiên (SYN bật, ACK chưa bật):

~~~bash
sudo tcpdump -ni any -nn 'tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn'
~~~

Kết quả có thể cho thấy:

- Không có SYN: ứng dụng có thể chưa gọi connect, DNS chưa phân giải xong, route/interface khác được chọn hoặc capture sai interface.
- Có SYN lặp lại cùng tuple: client đang retransmit vì chưa nhận phản hồi phù hợp.
- Có RST quay về: kết nối bị từ chối chủ động.
- Có SYN-ACK quay về nhưng không có ACK: kiểm tra client stack, firewall cục bộ, packet tuple và capture.
- Có đủ SYN, SYN-ACK, ACK: TCP connect đã thành công; lỗi nằm ở bước sau hoặc ở một kết nối khác.

Packet capture trên client chỉ cho biết những gì quan sát được tại điểm capture đó. Offload, virtual interface, container network namespace và vị trí capture có thể làm packet hiển thị khác với điểm trên dây.

## 5. Bắt packet ở server để tìm điểm mất

Nếu có quyền trên server, bắt cùng tuple ở interface nhận:

~~~bash
sudo tcpdump -ni any -nn -tttt -vv 'tcp and host 198.51.100.10 and port 443'
~~~

Trong ví dụ, 198.51.100.10 là địa chỉ client hoặc địa chỉ NAT mà server thực sự nhìn thấy. Nếu có proxy/NAT, địa chỉ nguồn ở server có thể không giống địa chỉ trên client.

Đối chiếu capture hai đầu:

| Capture client | Capture server | Hướng điều tra |
|---|---|---|
| Không thấy SYN rời | Không thấy SYN | Ứng dụng, DNS, route local, firewall OUTPUT hoặc capture sai |
| Thấy SYN rời | Không thấy SYN đến | Mạng chiều đi, ACL/security group, NAT, route hoặc thiết bị trung gian |
| Thấy SYN rời | Server thấy SYN nhưng không trả lời | Host firewall, listener, SYN backlog, TCP stack hoặc tải server |
| Thấy SYN rời và SYN-ACK về phía server | Client không thấy SYN-ACK | Route chiều về, firewall/NAT state, asymmetric routing |
| Client thấy SYN-ACK nhưng không ACK | Server thấy SYN-ACK được gửi | Client stack/policy hoặc packet không khớp connection state |
| Client thấy đủ handshake | Server thấy đủ handshake | TCP đã thiết lập; kiểm tra TLS, proxy, protocol hoặc app |

Khi có thể, đồng bộ thời gian hai máy (NTP/chrony) và ghi timestamp. Nếu không đồng bộ, vẫn có thể đối chiếu tuple, sequence/acknowledgment number và thứ tự packet, nhưng không nên so sánh trực tiếp thời điểm tuyệt đối.

## 6. Kiểm tra server có thật sự lắng nghe port không

Trên Linux, dùng ss:

~~~bash
# Liệt kê TCP listener và process nếu có quyền
sudo ss -lntp

# Chỉ kiểm tra port 443
sudo ss -lntp 'sport = :443'
~~~

Kiểm tra:

- Có socket LISTEN trên đúng port không?
- Listener bind vào 0.0.0.0, địa chỉ interface cụ thể hay chỉ 127.0.0.1?
- Listener có bind IPv6 :: và hệ thống xử lý dual-stack như thế nào?
- Process có đang chạy đúng network namespace/container không?
- Port thực tế có khác port mà client đang gọi không?

Một service chỉ bind 127.0.0.1:443 có thể nhận kết nối local nhưng không nhận kết nối từ interface mạng. Một service bind vào địa chỉ interface cũ có thể không nhận packet đến địa chỉ mới sau khi cấu hình mạng thay đổi.

Nếu port không có listener, host thường trả RST cho SYN, trừ khi firewall/policy drop trước đó. Nếu listener tồn tại nhưng SYN không tới được host, kiểm tra network path trước khi thay đổi service.

## 7. Kiểm tra trạng thái SYN-SENT và SYN-RECV

Trên Linux:

~~~bash
# Socket client đang chờ SYN-ACK
ss -tn state syn-sent

# Socket server đang ở trạng thái chờ ACK cuối
ss -tn state syn-recv

# Tóm tắt TCP socket
ss -s
~~~

- SYN-SENT ở client cho biết connect đang chờ phản hồi handshake.
- SYN-RECV ở server cho biết server đã xử lý SYN và đang chờ ACK cuối.
- Nhiều socket SYN-RECV có thể xuất hiện trong tải cao hoặc khi có nhiều kết nối mới; cần so sánh với baseline và backlog.

Nếu client còn SYN-SENT nhưng server không thấy SYN, vấn đề nhiều khả năng nằm trước server. Nếu server có SYN-RECV kéo dài nhưng ACK cuối không đến, điều tra đường về hoặc client-side path. Nếu server không có SYN-RECV và capture cũng không thấy SYN, kiểm tra ingress path/firewall.

## 8. Kiểm tra route và source address trên client

Một máy có thể có nhiều interface, VPN, policy routing hoặc default gateway. Route đến server có thể đi qua interface khác với dự kiến.

Trên Linux:

~~~bash
ip route get 203.0.113.20
ip rule show
ip route show table all
~~~

ip route get cho biết route mà kernel dự kiến dùng cho đích cụ thể, bao gồm interface và source address được chọn trong điều kiện hiện tại. Nếu ứng dụng bind source address hoặc dùng socket mark, kết quả route có thể khác; cần kiểm tra cùng ngữ cảnh.

Nếu client có nhiều đường ra:

- Xác định interface và source IP thật sự được chọn.
- Kiểm tra VPN hoặc policy routing có ưu tiên route khác không.
- Kiểm tra source address còn gắn với interface không.
- Kiểm tra route trả về có tương thích không.
- Kiểm tra network namespace/container của ứng dụng thay vì chỉ kiểm tra host namespace.

Trên Windows:

~~~powershell
route print
Get-NetRoute -AddressFamily IPv4
Test-NetConnection 203.0.113.20 -Port 443 -InformationLevel Detailed
~~~

Test-NetConnection có thể cho biết source address, interface và kết quả TCP connect theo khả năng của phiên bản Windows.

## 9. Firewall DROP, REJECT và security group

Firewall có thể xử lý SYN theo nhiều cách:

| Policy | Hành vi | Biểu hiện phía client |
|---|---|---|
| ACCEPT/ALLOW | Cho packet đi tiếp | Có thể nhận SYN-ACK nếu dịch vụ phản hồi |
| DROP | Loại packet im lặng | Thường retransmit rồi timeout |
| REJECT với TCP reset | Trả RST | Thường connection refused nhanh |
| REJECT với ICMP | Trả ICMP unreachable/admin prohibited | Có thể nhận lỗi unreachable ngay |

Các lớp lọc cần kiểm tra:

- Firewall trên client (OUTPUT).
- Firewall trên server (INPUT).
- Firewall giữa hai mạng.
- Cloud security group hoặc network ACL.
- Router ACL và policy-based routing.
- Firewall/NAT trên VPN hoặc site-to-site tunnel.
- Kubernetes NetworkPolicy, CNI policy hoặc host firewall trong node.
- Load balancer listener, target group và health check.

Một rule có thể chỉ áp dụng cho một subnet, source IP, port, protocol, interface hoặc security zone. Hãy kiểm tra đúng tuple mà packet capture cho thấy, không chỉ nhìn tên dịch vụ.

Trên Linux, tùy hệ thống dùng nftables, iptables hoặc firewalld:

~~~bash
sudo nft list ruleset
sudo iptables -nvL
sudo firewall-cmd --list-all
~~~

Không phải hệ thống nào cũng dùng cả ba. iptables có thể là frontend tương thích cho nftables. Đọc công cụ đang quản lý firewall trên máy đó và kiểm tra counter/log của rule liên quan.

Không tắt toàn bộ firewall để “thử cho nhanh”. Nếu cần thử rule, giới hạn theo source, destination, protocol và port cụ thể, có thời hạn và kế hoạch hoàn tác.

## 10. Kiểm tra đường đi bằng traceroute TCP

Traceroute thông thường có thể dùng UDP hoặc ICMP. Nếu ứng dụng bị timeout khi kết nối TCP đến port cụ thể, TCP traceroute có thể cho manh mối gần với flow hơn:

~~~bash
traceroute -T -p 443 -n 203.0.113.20
~~~

Tùy công cụ, có thể dùng:

~~~bash
mtr -T -P 443 -r -c 30 203.0.113.20
~~~

Trên Windows, tracert chủ yếu dùng ICMP; Test-NetConnection -TraceRoute có thể cung cấp đường đi theo khả năng hệ điều hành.

Traceroute chỉ suy ra hop từ các phản hồi probe. Một hop * có nghĩa probe không nhận được phản hồi trong timeout; router đó vẫn có thể chuyển tiếp SYN bình thường. TCP traceroute cũng không thay thế một connect thật đến đúng service, vì load balancer/firewall có thể phân loại probe và flow ứng dụng khác nhau.

## 11. NAT, conntrack và state của middlebox

NAT có thể thay đổi source/destination IP hoặc port và lưu mapping để packet phản hồi quay lại đúng host. Stateful firewall cũng lưu connection tracking state. Nếu state không được tạo, hết hạn hoặc bảng conntrack đầy, packet có thể bị drop dù route cơ bản đúng.

Các tình huống thường gặp:

- SNAT source port thay đổi; server nhìn thấy địa chỉ NAT thay vì client.
- DNAT chuyển public IP/port đến backend khác.
- Load balancer nhận SYN nhưng không có healthy backend.
- Conntrack state hết hạn hoặc bị xóa khi connection còn được ứng dụng sử dụng.
- Bảng conntrack đạt giới hạn và không tạo được entry mới.
- Hai chiều đi qua các firewall/NAT khác nhau, stateful device không thấy đủ hai chiều.

Trên Linux có conntrack tools:

~~~bash
sudo conntrack -S
sudo conntrack -L -p tcp
~~~

Các lệnh cần quyền phù hợp và gói conntrack-tools. Kiểm tra counter insert-failed/drop hoặc trạng thái entry liên quan; cú pháp và tên counter phụ thuộc phiên bản.

Với load balancer, kiểm tra riêng listener, frontend, backend pool, health check, source preservation/SNAT mode và timeout. Một kết nối đến VIP không nhất thiết đi thẳng đến host backend mà bạn đang capture.

## 12. SYN backlog, accept queue và tải server

Server có thể nhận SYN nhưng không hoàn tất hoặc không accept kết nối kịp nếu bị quá tải. Cần phân biệt:

- **SYN backlog:** nơi quản lý các kết nối đang chờ hoàn tất handshake.
- **Accept queue:** các kết nối đã established đang chờ ứng dụng gọi accept().
- **Application worker queue:** request đã vào ứng dụng nhưng chờ worker xử lý.

Nếu server nhận SYN nhưng không phản hồi SYN-ACK, kiểm tra host firewall, TCP stack, tài nguyên và SYN backlog. Nếu handshake hoàn tất nhưng ứng dụng không accept kịp, client có thể thấy connect thành công nhưng request sau đó bị chậm hoặc timeout.

Trên Linux, một số chỉ số liên quan:

~~~bash
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog
ss -lnt
ss -s
nstat -az | grep -E 'Listen|Syncookies|Retrans'
~~~

Trong ss -lnt, với listener, Recv-Q thường phản ánh số kết nối đang chờ accept và Send-Q là giới hạn backlog hiện tại được hiển thị. Diễn giải cụ thể phụ thuộc kernel và phiên bản iproute2.

SYN cookies có thể giúp server xử lý một số tình huống SYN backlog pressure mà không phải giữ state cho mọi SYN ngay lập tức. Đây không phải giải pháp thay thế cho capacity planning, rate limiting hoặc bảo vệ DDoS.

Không tăng somaxconn hoặc tcp_max_syn_backlog một cách mù quáng. Trước tiên xác định backlog có thực sự đầy không, ứng dụng có gọi accept() đủ nhanh không và giới hạn nào đang được áp dụng.

## 13. Kiểm tra cổng và service bằng công cụ phù hợp

### Linux/macOS: netcat

~~~bash
nc -vz -w 3 203.0.113.20 443
~~~

Lệnh này thử TCP connect với timeout 3 giây. Nó kiểm tra handshake TCP, không kiểm tra TLS certificate hay nội dung HTTP.

### Kiểm tra TLS sau khi TCP connect

~~~bash
openssl s_client -connect 203.0.113.20:443 -servername api.example.test
~~~

Dùng -servername để gửi SNI khi server chọn certificate theo hostname. Một TCP connect thành công nhưng TLS thất bại là vấn đề ở giai đoạn TLS hoặc cấu hình endpoint.

### Kiểm tra HTTP

~~~bash
curl -v --connect-timeout 3 --max-time 10 https://api.example.test/
~~~

--connect-timeout giới hạn thời gian thiết lập kết nối; --max-time giới hạn tổng thời gian thao tác. Đọc output để biết lỗi xảy ra ở resolve, connect, TLS hay HTTP.

### Windows PowerShell

~~~powershell
Test-NetConnection api.example.test -Port 443 -InformationLevel Detailed
~~~

Kiểm tra TcpTestSucceeded, RemoteAddress, SourceAddress và interface được chọn. Nếu hostname có cả A và AAAA, thử kiểm tra IPv4 và IPv6 riêng bằng công cụ phù hợp để phát hiện một họ địa chỉ bị lỗi.

## 14. DNS và nhiều địa chỉ đích

Một hostname có thể phân giải thành nhiều địa chỉ IPv4 (A) và IPv6 (AAAA). Ứng dụng có thể thử một địa chỉ trước, chuyển sang địa chỉ khác hoặc dùng Happy Eyeballs. Vì vậy, một lần timeout có thể chỉ xảy ra với một địa chỉ hoặc một họ IP.

Trên Linux:

~~~bash
getent ahosts api.example.test
dig api.example.test A
dig api.example.test AAAA
~~~

Trên Windows:

~~~powershell
Resolve-DnsName api.example.test
~~~

Sau đó thử từng địa chỉ cụ thể, đồng thời giữ hostname/SNI khi kiểm tra TLS. Kết nối trực tiếp tới IP mà không gửi SNI có thể dẫn đến certificate hoặc virtual host khác và tạo ra một lỗi khác với vấn đề ban đầu.

Nếu IPv4 hoạt động nhưng IPv6 timeout, kiểm tra IPv6 route, firewall, listener trên địa chỉ IPv6, gateway và đường về. Đừng kết luận service hoàn toàn lỗi chỉ từ một họ địa chỉ.

## 15. Source port, ephemeral port và bind lỗi

Client thường dùng ephemeral source port do kernel chọn. Nếu ứng dụng bind một source port cố định hoặc bind nhầm source address, có thể gặp lỗi local trước khi SYN được gửi.

Các lỗi local đáng chú ý:

- EADDRNOTAVAIL: source address không còn hợp lệ hoặc không được gán trên host.
- EADDRINUSE: địa chỉ/port local đã được dùng hoặc bind conflict.
- EMFILE / ENFILE: hết file descriptor ở process hoặc hệ thống.
- ENOBUFS / ENOMEM: thiếu buffer hoặc bộ nhớ để tạo socket/packet.
- EACCES / EPERM: policy hoặc quyền cục bộ ngăn thao tác.

Nếu có quá nhiều kết nối outbound ngắn hạn, kiểm tra ephemeral port range và số connection ở các trạng thái đang giữ tuple. Trên Linux:

~~~bash
sysctl net.ipv4.ip_local_port_range
ss -tan
~~~

Port exhaustion thường tạo lỗi cấp phát/bind local hoặc khiến ứng dụng không mở được connection mới; nó khác với trường hợp SYN được gửi ra nhưng không có SYN-ACK. Hãy đọc mã lỗi và packet capture để phân biệt.

## 16. Timeout ở ứng dụng khác với TCP retransmission timeout

Có nhiều deadline cùng tồn tại:

1. DNS resolution timeout.
2. TCP connect timeout do ứng dụng đặt.
3. Lịch SYN retransmission của kernel.
4. Proxy/load balancer connect timeout.
5. TLS handshake timeout.
6. HTTP request/response timeout.
7. Tổng deadline của thao tác.

Ứng dụng có thể hủy connect() trước khi kernel hoàn tất toàn bộ lần retransmission. Một proxy có thể timeout upstream nhanh hơn client timeout. Một service mesh sidecar có thể tạo thêm kết nối riêng và có deadline riêng.

Log nên phân biệt dns_duration, connect_duration, tls_duration, time_to_first_byte và total_duration. Một trường request_timeout duy nhất không đủ để biết giai đoạn nào bị treo.

Nếu ứng dụng dùng non-blocking connect, trạng thái ban đầu thường là EINPROGRESS; sau khi socket writable, phải đọc SO_ERROR để biết connect thành công hay thất bại. Writable event không tự nó có nghĩa kết nối đã thành công.

## 17. Khi handshake thành công nhưng ứng dụng vẫn timeout

Nếu capture thấy SYN, SYN-ACK và ACK, TCP đã established ở endpoint quan sát. Lúc đó hãy chuyển điều tra sang:

- TLS handshake, certificate chain, SNI, ALPN hoặc mTLS.
- Proxy đã nhận connection nhưng upstream connect bị timeout.
- Server accept connection nhưng worker pool bị cạn.
- Ứng dụng chờ request framing đủ byte hoặc chờ message delimiter.
- Client và server không thống nhất protocol/version.
- MTU/PMTU black hole khiến dữ liệu lớn sau handshake không đi qua.
- Backend xử lý chậm hoặc dependency phía sau không phản hồi.

Một connect timeout trong log cấp ứng dụng có thể thực ra là timeout của một connection upstream do proxy tạo ra, không phải TCP leg client-facing. Dùng connection ID và log theo từng leg để xác định đúng socket bị timeout.

## 18. Packet capture: các mẫu cần nhận diện

### SYN retransmission, không có phản hồi

~~~text
Client -> Server: SYN
Client -> Server: SYN retransmission
Client -> Server: SYN retransmission
...
Client: connect timeout
~~~

Điều tra drop im lặng, route, ACL, server overload hoặc chiều về. Capture ở server cho biết SYN có đến không.

### Server từ chối nhanh

~~~text
Client -> Server: SYN
Server -> Client: RST, ACK
Client: connection refused
~~~

Kiểm tra listener, port, bind address và firewall REJECT.

### Handshake hoàn tất

~~~text
Client -> Server: SYN
Server -> Client: SYN, ACK
Client -> Server: ACK
Client -> Server: TLS ClientHello hoặc application data
~~~

Nếu lỗi xảy ra sau đó, không tiếp tục điều tra như SYN timeout. Chuyển sang TLS/protocol/application.

### SYN-ACK chỉ thấy ở server

~~~text
Client -> Server: SYN
Server -> Client: SYN, ACK
Client: không thấy SYN, ACK
~~~

Kiểm tra route chiều về, firewall egress/ingress, NAT/conntrack, asymmetric path và source/destination tuple sau NAT.

## 19. Checklist điều tra theo thứ tự

1. Ghi hostname, IP đích đã chọn, port, protocol, source address, timestamp và mã lỗi chính xác.
2. Xác minh DNS A/AAAA và thử đúng từng địa chỉ nếu có nhiều kết quả.
3. Kiểm tra route/source interface trên đúng host hoặc network namespace của ứng dụng.
4. Thử TCP connect đến đúng port bằng nc, Test-NetConnection hoặc công cụ tương đương.
5. Bắt packet tại client để xác định SYN có rời host, có retransmit và có phản hồi nào về không.
6. Bắt packet tại server để xác định SYN có đến và server có phát SYN-ACK/RST không.
7. Kiểm tra listener, bind address, SYN-SENT, SYN-RECV, accept queue và tải server.
8. Kiểm tra firewall, security group, ACL, NAT, conntrack và load balancer trên cả hai chiều.
9. Dùng TCP traceroute/MTR như manh mối về đường đi, không coi hop * là bằng chứng drop traffic ứng dụng.
10. Nếu TCP handshake hoàn tất, kiểm tra TLS, proxy upstream, framing và application logs.
11. Đối chiếu thời gian timeout ở client, kernel, proxy và server; xác định deadline nào hết trước.
12. Sau thay đổi policy, lặp lại cùng phép thử và xác nhận packet path đã thay đổi như dự kiến.

## 20. Ma trận suy luận nhanh

| Bằng chứng | Kết luận có cơ sở | Việc tiếp theo |
|---|---|---|
| Không có SYN ở client capture | Chưa chứng minh client đã phát SYN | Kiểm tra DNS, code path, route, bind và capture interface |
| Client gửi SYN, server không thấy | Mất/lọc trước điểm capture server hoặc đi đường khác | Kiểm tra route, ACL, security group, NAT và capture ở các hop kiểm soát được |
| Server thấy SYN, không có SYN-ACK/RST | Server-side path/stack không phản hồi | Kiểm tra firewall INPUT, listener, backlog, CPU và counters |
| Server gửi SYN-ACK, client không nhận | Chiều về có vấn đề hoặc tuple/state không khớp | Kiểm tra route ngược, NAT/conntrack, firewall và capture trung gian |
| Client nhận RST | Có phản hồi từ chối chủ động | Kiểm tra listener và rule REJECT |
| Handshake đủ ba bước | TCP connect đã hoàn tất | Kiểm tra TLS, proxy, protocol và ứng dụng |
| Chỉ IPv6 timeout | Vấn đề có thể giới hạn ở IPv6 path/listener | Kiểm tra AAAA, IPv6 route, firewall và bind |
| Connect timeout chỉ khi tải cao | Có thể cạn backlog, connection table, port hoặc tài nguyên | Đo queue, conntrack, ephemeral ports, CPU và FD |

## 21. Những hiểu lầm thường gặp

- **SYN không có reply nghĩa server tắt:** không đúng. Packet có thể bị lọc hoặc mất ở bất kỳ đoạn nào của đường đi.
- **Port đóng luôn gây timeout:** thường port không có listener sẽ trả RST; DROP firewall mới thường tạo timeout.
- **Ping thành công chứng minh TCP port mở:** không đúng. ICMP và TCP có thể chịu policy khác nhau.
- **Traceroute có * chứng minh router drop traffic:** không đúng. Router có thể chỉ không phản hồi probe.
- **Client thấy SYN-ACK nghĩa ứng dụng server đã sẵn sàng:** không đúng. Nó chỉ cho biết TCP endpoint đã phản hồi; ứng dụng có thể chưa accept hoặc chưa xử lý request.
- **Server không thấy SYN trong capture nghĩa packet chắc chắn không tới server:** chỉ đúng tại điểm capture và thời điểm đó; kiểm tra đúng interface, namespace, VLAN, NAT và vị trí bắt gói.
- **Tăng timeout luôn sửa connect timeout:** không đúng. Nó có thể chỉ làm ứng dụng chờ lâu hơn khi route hoặc policy vẫn drop.
- **Tắt firewall là cách chẩn đoán mặc định:** không an toàn và có thể che mất nguyên nhân; kiểm tra counter/rule cụ thể và thử thay đổi có phạm vi.
- **TCP connect thành công nghĩa TLS/HTTP cũng thành công:** không đúng. TLS và application protocol là các giai đoạn sau handshake.
- **Một route chiều đi đúng bảo đảm chiều về đúng:** không đúng. Routing có thể bất đối xứng và firewall stateful cần thấy traffic phù hợp.

## 22. Ghi nhớ

- TCP handshake gồm SYN, SYN-ACK và ACK; connect timeout thường xảy ra khi handshake không hoàn tất trước deadline.
- SYN retransmission không có phản hồi có thể do drop chiều đi, drop chiều về, firewall, NAT, route hoặc server overload.
- RST thường cho biết từ chối chủ động; DROP im lặng thường dẫn đến retransmission và timeout.
- Bắt packet đồng thời ở client và server là cách nhanh nhất để xác định SYN hoặc SYN-ACK biến mất ở đoạn nào.
- ss -lntp, ss -tn state syn-sent, ss -tn state syn-recv giúp kiểm tra listener và trạng thái TCP trên Linux.
- ip route get, ip rule, firewall rules và source address giúp kiểm tra đường đi thực tế.
- Kiểm tra cả host firewall, network ACL/security group, NAT/conntrack, load balancer và route chiều về.
- SYN backlog và accept queue là hai hàng đợi khác nhau; handshake thành công không bảo đảm ứng dụng accept/xử lý kịp.
- DNS có thể trả nhiều địa chỉ; kiểm tra IPv4 và IPv6 riêng khi kết quả không nhất quán.
- Phân biệt connect timeout với TLS, request timeout và timeout upstream của proxy.
- Ping/traceroute chỉ cung cấp manh mối; kiểm tra đúng TCP port và protocol ứng dụng trước khi kết luận.
- Không tắt firewall hoặc tăng timeout một cách mù quáng; thay đổi có phạm vi và xác minh bằng packet capture.

Khi gặp connect timeout, hãy theo dõi SYN từ client đến server rồi theo dõi SYN-ACK trên đường về. Xác định packet cuối cùng xuất hiện ở mỗi điểm capture, sau đó kiểm tra route, firewall, NAT, listener và backlog theo đúng chiều. Chỉ khi handshake đã hoàn tất mới chuyển trọng tâm sang TLS và ứng dụng. Cách phân đoạn này giúp tránh nhầm lỗi kết nối TCP với lỗi dịch vụ ở các tầng phía trên.
