# UDP gửi thành công nhưng bên nhận không thấy dữ liệu

Một ứng dụng gọi send() hoặc sendto() trên UDP socket và nhận về số byte đã gửi, nhưng ứng dụng đích lại không thấy datagram. Tình huống này không mâu thuẫn: kết quả thành công của lời gọi gửi thường chỉ cho biết hệ điều hành local đã chấp nhận datagram để xử lý hoặc chuyển xuống đường truyền. UDP không có ACK vận chuyển, không retransmit và không bảo đảm datagram đến đích, đến đúng thứ tự hay được ứng dụng nhận.

Muốn tìm nguyên nhân, cần lần theo từng chặng: ứng dụng sender, socket và routing của máy gửi, NIC và mạng trung gian, firewall/NAT, NIC và UDP stack của máy nhận, receive queue, rồi đến lời gọi recvfrom()/recvmsg() và parser của ứng dụng. Capture ở sender và receiver giúp xác định packet biến mất ở chặng nào; socket counters và log ứng dụng giúp phân biệt packet đã đến host với packet đã được xử lý.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, chương **Xử lý sự cố**. Nội dung tập trung vào quy trình chẩn đoán khi UDP send thành công nhưng bên nhận không thấy dữ liệu, từ kiểm tra địa chỉ/port và route đến MTU, firewall, socket buffer và logic ứng dụng.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích chính xác send()/sendto() thành công xác nhận điều gì và không xác nhận điều gì.
- Phân biệt datagram đã rời ứng dụng, đã xuất hiện trên interface, đã đến host nhận và đã được ứng dụng xử lý.
- Kiểm tra destination IP, port, address family, bind address và routing.
- Nhận diện các nguyên nhân thường gặp ở firewall, NAT, security group và network namespace.
- Điều tra packet lớn, PMTU, fragmentation và ICMP Packet Too Big.
- Kiểm tra UDP socket receive queue, buffer drops và lỗi ứng dụng.
- Dùng tcpdump, Wireshark, ss, netstat, iproute2 và công cụ Windows để thu thập bằng chứng.
- Thiết kế phép thử sender/receiver có request ID và application-level acknowledgment khi cần xác nhận giao hàng.

## 1. Send thành công không có nghĩa ứng dụng đích đã nhận

UDP là giao thức datagram không kết nối. Một lần gọi sendto() thường chuyển một datagram cho kernel local cùng địa chỉ đích. Nếu lời gọi trả về thành công, điều đó không chứng minh datagram đã đến máy đích.

Tùy thời điểm và nền tảng, lời gọi thành công có thể cho biết:

- Socket hợp lệ và tham số được chấp nhận.
- Datagram không vượt giới hạn mà API/kernel có thể xử lý.
- Kernel local đã nhận dữ liệu vào đường gửi.
- Lỗi local tức thời như địa chỉ không hợp lệ hoặc message quá lớn chưa được phát hiện tại thời điểm đó.

Nó không chứng minh:

- NIC đã phát frame thành công trên dây.
- Router hoặc firewall đã chuyển tiếp packet.
- NAT có mapping phù hợp.
- NIC máy nhận đã nhận frame.
- UDP stack máy nhận đã chuyển datagram vào socket mong muốn.
- Ứng dụng receiver đã gọi recvfrom()/recvmsg() và đọc dữ liệu.
- Parser hoặc logic nghiệp vụ đã chấp nhận payload.

UDP không có ACK ở tầng vận chuyển. Nếu ứng dụng cần biết dữ liệu đã đến hoặc đã được xử lý, nó phải định nghĩa phản hồi ở tầng ứng dụng, có request ID, timeout, retry và cơ chế chống xử lý trùng.

### Phân biệt bốn mốc quan sát

| Mốc | Bằng chứng phù hợp | Kết luận có thể đưa ra |
|---|---|---|
| Sender API trả về thành công | Giá trị trả về send()/sendto() | Local API đã chấp nhận số byte được báo |
| Packet xuất hiện ở capture sender | tcpdump/Wireshark trên sender | Packet có mặt tại điểm capture đó |
| Packet xuất hiện ở capture receiver | Capture trên interface máy nhận | Packet đã đến điểm capture của host nhận |
| Receiver application ghi nhận request ID | Log/metric sau recv và parse | Ứng dụng đã nhận và xử lý đến mốc được log |

Capture trên host có thể nằm trước hoặc sau một số thao tác offload và không phải lúc nào cũng giống frame trên dây. Khi cần kết luận chính xác, ghi rõ điểm capture và đối chiếu nhiều nguồn bằng chứng.

## 2. Lần theo đường đi của một UDP datagram

Một UDP datagram đi qua nhiều thành phần. Lỗi ở bất kỳ chặng nào cũng có thể khiến receiver không thấy dữ liệu.

~~~text
Sender application
      |
      v
sendto(payload, destination)
      |
      v
Local UDP/IP stack
      |
      +---- route, source address, policy routing
      |
      v
qdisc / driver / NIC
      |
      v
LAN, router, Internet, tunnel
      |
      +---- ACL / firewall / NAT / security group
      |
      v
Receiver NIC
      |
      v
Receiver IP/UDP stack
      |
      +---- checksum, reassembly, socket lookup
      |
      v
UDP receive queue
      |
      v
recvfrom() / recvmsg()
      |
      v
Application parser and business logic
~~~

Một quy trình tốt không giả định packet mất ở mạng chỉ vì ứng dụng không thấy dữ liệu. Trước hết hãy xác định packet có đến interface máy nhận không. Nếu có, tiếp tục kiểm tra socket và ứng dụng.

### Chọn điểm capture để khoanh vùng

- Capture trên sender: xác nhận packet có xuất hiện ở điểm capture outbound.
- Capture trên receiver: xác nhận packet có đến điểm capture inbound.
- Capture trên firewall/router/TAP/SPAN: giúp xác định packet có đi qua thiết bị trung gian và bị drop ở đâu.
- Log receiver: xác nhận ứng dụng có đọc và xử lý datagram hay không.

Nếu sender capture thấy packet nhưng receiver capture không thấy, tập trung vào route, VLAN, ACL, firewall, NAT, tunnel, MTU và đường truyền. Nếu receiver capture thấy packet nhưng ứng dụng không thấy, tập trung vào socket bind, namespace, receive queue, buffer và parser.

## 3. Xác minh địa chỉ đích và port ở sender

Lỗi cấu hình đơn giản có thể khiến datagram đi đến một endpoint khác với endpoint mà người vận hành đang quan sát.

Kiểm tra các trường:

- Destination IP có đúng máy nhận không?
- Destination port có đúng port mà receiver bind không?
- Ứng dụng đang dùng IPv4 hay IPv6?
- Tên DNS có resolve sang địa chỉ khác do split-horizon, cache hoặc nhiều bản ghi không?
- Địa chỉ có bị nhầm giữa loopback, địa chỉ LAN, địa chỉ public hoặc địa chỉ container không?
- Có truyền đúng byte order cho port trong code C hay không?
- Với IPv6 link-local, scope ID/interface index có đúng không?

### IPv4 và IPv6

Một server có thể chỉ bind IPv4, trong khi sender gửi đến IPv6, hoặc ngược lại. Một socket dual-stack có thể nhận IPv4-mapped traffic tùy cấu hình và hệ điều hành; đừng mặc định mọi socket IPv6 đều nhận IPv4.

Trong log sender, ghi rõ:

- Address family.
- Địa chỉ IP sau khi resolve.
- Destination port.
- Interface hoặc source address nếu được chỉ định.
- Số byte và request ID.

Không chỉ log hostname ban đầu vì DNS có thể trả nhiều địa chỉ và địa chỉ thực tế được chọn có thể khác.

### Kiểm tra destination trong code

Ví dụ Python:

~~~python
import socket

host = "192.0.2.20"
port = 9000
payload = b"probe-001"

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sent = sock.sendto(payload, (host, port))
print("sent_bytes=", sent, "destination=", (host, port))
sock.close()
~~~

Địa chỉ 192.0.2.20 thuộc dải dành cho tài liệu. Thay bằng endpoint trong môi trường được phép kiểm tra.

Nếu sent_bytes bằng độ dài payload, Python đã báo kernel local chấp nhận toàn bộ datagram. Nó chưa xác nhận receiver đã nhận.

## 4. Kiểm tra socket bind ở receiver

Một UDP server phải bind vào địa chỉ và port phù hợp. Nếu bind vào loopback, nó chỉ nhận traffic local; packet gửi từ máy khác đến địa chỉ LAN có thể không được chuyển đến socket đó.

Ví dụ:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 9000))

while True:
    data, peer = sock.recvfrom(65535)
    print("received", len(data), "bytes from", peer, data[:80])
~~~

Các dạng bind thường gặp:

| Bind address | Phạm vi thường thấy |
|---|---|
| 127.0.0.1 | Loopback IPv4, chỉ local host |
| 0.0.0.0 | Wildcard IPv4, các địa chỉ IPv4 local phù hợp |
| Địa chỉ LAN cụ thể | Chỉ interface/address đó |
| ::1 | Loopback IPv6 |
| :: | Wildcard IPv6; dual-stack tùy cấu hình |

### Kiểm tra port và process

Trên Linux:

~~~bash
sudo ss -lunp
sudo ss -lunp 'sport = :9000'
~~~

Lệnh đầu liệt kê UDP socket; lệnh sau lọc local source port theo cú pháp ss. Cú pháp lọc chi tiết có thể khác đôi chút giữa phiên bản iproute2.

Dùng lsof để ánh xạ port với process:

~~~bash
sudo lsof -nP -iUDP:9000
~~~

Trên Windows:

~~~powershell
Get-NetUDPEndpoint -LocalPort 9000 |
  Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Sau đó tra PID:

~~~powershell
Get-Process -Id 1234
~~~

Thay port và PID ví dụ bằng giá trị thực tế. Kiểm tra đúng process, address family và bind address trước khi kết luận receiver đã sẵn sàng.

## 5. Kiểm tra route và địa chỉ nguồn ở sender

Kernel chọn route và source address cho datagram. Một máy có nhiều NIC, VPN, VLAN hoặc policy routing có thể gửi packet qua interface không mong đợi.

Trên Linux, xem route được chọn đến destination:

~~~bash
ip route get 198.51.100.20
~~~

Output thường cho biết route, interface, gateway và source address được chọn. Nếu ứng dụng bind source address cụ thể hoặc dùng socket option chọn interface, kết quả có thể khác với route lookup mặc định.

Kiểm tra bảng route:

~~~bash
ip route
ip -6 route
~~~

Kiểm tra neighbor/ARP hoặc IPv6 Neighbor Discovery:

~~~bash
ip neigh show
ip -6 neigh show
~~~

Nếu next hop nằm trên Ethernet segment nhưng không phân giải được MAC, packet có thể không được gửi như mong đợi. Quan sát neighbor state như INCOMPLETE hoặc FAILED và đối chiếu ARP/ICMPv6 Neighbor Solicitation.

### Nhiều interface và VPN

Các nguyên nhân hay gặp:

- Default route trỏ qua VPN.
- Route đến subnet receiver đi qua gateway khác.
- Source IP không nằm trong subnet mà receiver mong đợi.
- Policy routing chọn table khác theo source hoặc mark.
- Container có route riêng.
- Traffic đi ra interface Wi-Fi thay vì Ethernet.

Capture trên tất cả interface phù hợp có thể giúp tìm đường thực tế. Trên Linux, tcpdump hỗ trợ interface any trên nhiều hệ thống:

~~~bash
sudo tcpdump -ni any 'udp and host 198.51.100.20 and port 9000'
~~~

Không phải mọi loại link-layer metadata đều giống nhau khi capture trên any. Nếu cần xem Ethernet header chính xác, capture trên interface vật lý cụ thể.

## 6. Firewall, ACL, security group và NAT

UDP packet có thể bị drop mà sender không nhận được lỗi tức thời. Nhiều firewall áp dụng policy drop im lặng cho traffic không được phép.

Kiểm tra theo từng lớp:

- Host firewall ở sender có chặn egress UDP không?
- Firewall ở receiver có cho phép inbound UDP đúng port không?
- Network ACL hoặc security group có cho phép protocol UDP và port đích không?
- Router có ACL, policy route hoặc anti-spoofing rule không?
- NAT có mapping đúng cho UDP traffic không?
- Container runtime có publish UDP port hay chỉ publish TCP port?
- VPN hoặc tunnel có policy riêng cho UDP không?

### NAT và port mapping

UDP không tạo kết nối vận chuyển như TCP, nhưng NAT vẫn có thể tạo mapping dựa trên địa chỉ/port và timeout. Mapping có thể hết hạn nếu không có traffic phù hợp. Với traffic đi vào từ Internet, cần cấu hình port forwarding hoặc cơ chế mapping thích hợp nếu thiết kế yêu cầu.

Một container có thể nghe UDP port 9000 bên trong nhưng host chưa publish port UDP đó. Publish TCP 9000 không tự động publish UDP 9000; protocol phải được khai báo đúng.

### Quan sát counter firewall

Nếu có quyền quản trị, xem rule và counter tại firewall/host. Tránh chỉ thêm một rule allow-any như cách thử đầu tiên. Tạo rule hẹp theo source, destination, protocol và port, kiểm thử, rồi ghi lại chính sách cuối cùng.

Nếu packet xuất hiện trên receiver interface nhưng socket không nhận, host firewall hoặc UDP socket lookup vẫn có thể là nguyên nhân. Capture ở interface không chứng minh packet đã vượt qua mọi hook firewall trong kernel.

## 7. MTU, PMTU và fragmentation

Một datagram nhỏ có thể truyền bình thường trong khi datagram lớn bị mất. Đây là dấu hiệu cần kiểm tra MTU và Path MTU Discovery (PMTUD).

UDP không chia message thành các segment nhỏ như TCP stream. IP có thể phân mảnh datagram theo quy tắc của IP version, nhưng fragmentation làm tăng rủi ro mất toàn bộ datagram nếu một fragment bị mất.

### IPv4

IPv4 có thể phân mảnh packet nếu DF (Don't Fragment) không được đặt và đường đi cần fragment. Nếu DF được đặt, router có thể gửi ICMP Fragmentation Needed khi packet vượt MTU. Nếu ICMP bị chặn, PMTUD có thể bị black hole: sender tiếp tục gửi packet lớn nhưng không nhận được thông báo cần giảm kích thước.

### IPv6

Router IPv6 không phân mảnh packet trên đường đi. Nếu packet quá lớn so với MTU của next hop, router gửi ICMPv6 Packet Too Big. Nguồn có thể điều chỉnh kích thước hoặc thực hiện fragmentation theo quy tắc IPv6 nếu phù hợp.

### Dấu hiệu gợi ý MTU/fragmentation

- Datagram nhỏ đến được, datagram lớn biến mất.
- Packet capture có IPv4 fragments hoặc IPv6 Fragment header.
- Có ICMP Fragmentation Needed hoặc ICMPv6 Packet Too Big.
- Chỉ đường đi qua VPN/tunnel bị lỗi vì encapsulation làm giảm MTU hiệu dụng.
- Ứng dụng gửi response lớn nhưng request nhỏ vẫn hoạt động.

### Giảm rủi ro

- Ưu tiên datagram nhỏ hơn PMTU.
- Không giả định Ethernet MTU 1500 luôn là PMTU end-to-end.
- Cho phép ICMP cần thiết để PMTUD hoạt động.
- Dùng PLPMTUD hoặc cơ chế dò MTU ở tầng transport/application khi giao thức hỗ trợ.
- Chia message ở tầng ứng dụng thành các phần có sequence/message ID nếu payload lớn là yêu cầu bắt buộc.
- Nếu tự phân mảnh ở tầng ứng dụng, giới hạn số fragment, thời gian reassembly và tổng bộ nhớ; xác thực message trước khi cấp phát lớn.

Không đặt một ngưỡng payload duy nhất cho mọi mạng. VPN, overlay, PPPoE, mạng di động và tunnel có thể làm MTU thấp hơn.

## 8. Checksum và lỗi ở đường nhận

UDP checksum giúp phát hiện một số lỗi dữ liệu. Nó không xác thực người gửi. Với IPv4, UDP checksum bằng 0 có thể biểu thị sender không cung cấp checksum; với IPv6, UDP checksum thông thường là bắt buộc, trừ các ngoại lệ hẹp được tiêu chuẩn hóa.

Nếu checksum không hợp lệ, UDP stack có thể loại bỏ datagram. Ứng dụng thường không nhận được một thông báo trực tiếp cho từng datagram bị loại.

Các yếu tố cần kiểm tra:

- Capture có bị cắt cụt không?
- Capture có được lấy trước TX checksum offload hoàn tất không?
- Receiver có báo checksum errors hoặc packet drops không?
- Có NAT/ALG hoặc tunnel làm thay đổi header/payload không?
- Driver/NIC counters có báo lỗi không?

Cảnh báo checksum sai trên capture outbound ở sender có thể là artifact do TX checksum offload. Để kết luận packet thực sự sai trên dây, so sánh với capture ở receiver hoặc TAP/SPAN.

## 9. Receiver queue đầy hoặc ứng dụng đọc quá chậm

Packet có thể đến host nhưng bị drop trước khi ứng dụng đọc. UDP không có flow control ở tầng vận chuyển để yêu cầu sender giảm tốc độ theo receive queue của ứng dụng.

Các nguyên nhân:

- Ứng dụng không gọi recvfrom() đủ nhanh.
- Receive buffer nhỏ so với burst.
- Worker xử lý payload chậm.
- CPU bị quá tải.
- Socket receive queue đầy.
- Kernel drop datagram trước khi chuyển vào user space.
- Nhiều socket/process tranh chấp CPU hoặc queue.

### Kiểm tra socket và memory

Trên Linux:

~~~bash
sudo ss -u -a -n -m
~~~

Tùy phiên bản ss, thông tin memory có thể hiển thị receive queue và giới hạn buffer. Tìm socket đúng local address/port và quan sát queue khi traffic đang chạy.

Xem thống kê UDP:

~~~bash
netstat -su
~~~

Hoặc:

~~~bash
nstat -az
~~~

Tìm các counter UDP như InDatagrams, NoPorts, InErrors và RcvbufErrors. Tên counter có thể khác theo kernel. RcvbufErrors tăng là dấu hiệu đáng chú ý rằng receive buffer/queue không theo kịp traffic; NoPorts tăng có thể cho thấy datagram đến host nhưng không có socket phù hợp.

Kiểm tra NIC counters:

~~~bash
sudo ethtool -S eth0
~~~

Tên counter phụ thuộc driver. Xem cả interface drops, RX missed/errors và queue counters nếu được cung cấp.

### Tăng buffer không phải lúc nào cũng giải quyết gốc rễ

Có thể tăng SO_RCVBUF hoặc hệ thống receive buffer limits, nhưng buffer lớn chỉ hấp thụ burst lâu hơn. Nếu ứng dụng luôn xử lý chậm hơn tốc độ đến, queue sẽ đầy trở lại và latency tăng.

Biện pháp bền vững:

- Tăng tốc độ đọc socket hoặc tối ưu parse.
- Dùng worker pool có giới hạn và queue nội bộ bounded.
- Giảm tần suất hoặc kích thước message ở sender.
- Batch xử lý khi phù hợp.
- Thêm load shedding có chủ đích.
- Dùng sequence number để đo loss.
- Áp dụng congestion control hoặc feedback ở tầng ứng dụng nếu gửi qua mạng rộng.

## 10. Socket bind đúng nhưng ứng dụng vẫn không thấy dữ liệu

Nếu capture receiver thấy UDP packet, hãy kiểm tra tiếp socket lookup và ứng dụng.

### Địa chỉ bind không khớp

Socket có thể bind vào một địa chỉ cụ thể khác với địa chỉ packet đến. Ví dụ service chỉ bind 127.0.0.1 nhưng packet đến địa chỉ LAN. Kiểm tra local address trong ss/lsof và cấu hình bind.

### Port hoặc address family khác

Ứng dụng có thể nghe port 9001 thay vì 9000, hoặc nghe IPv6 trong khi sender gửi IPv4. Xác minh bằng socket table và log lúc bind.

### Network namespace/container

Socket trong container có thể nằm trong network namespace riêng. Capture trên host interface thấy packet nhưng packet không được route vào namespace hoặc port publish chưa đúng. Kiểm tra mapping host/container và protocol UDP cụ thể.

### Nhiều socket cùng bind

SO_REUSEADDR và SO_REUSEPORT có semantics khác nhau theo hệ điều hành. Nhiều process có thể cùng bind một port trong các điều kiện nhất định; datagram có thể được phân phối theo quy tắc kernel thay vì broadcast cho mọi process. Nếu receiver có nhiều instance, kiểm tra chính xác socket option và cơ chế phân phối.

### Buffer nhận quá nhỏ

Với UDP, mỗi datagram là một message. Nếu buffer truyền vào recvfrom() nhỏ hơn datagram, phần dư có thể bị cắt bỏ và mất; API cụ thể có thể cung cấp cờ truncation qua recvmsg()/MSG_TRUNC. Không nên coi một payload bị cắt là toàn bộ message hợp lệ.

### Parser hoặc xác thực từ chối payload

Ứng dụng có thể đọc datagram nhưng không log hoặc không xử lý vì:

- Version không hỗ trợ.
- Length field sai.
- Message ID trùng hoặc đã hết hạn.
- MAC/AEAD authentication thất bại.
- Schema hoặc encoding không hợp lệ.
- Request đến sai tenant/session.
- Rate limit hoặc authorization từ chối.
- Payload được nhận nhưng handler ném exception.

Thêm metric theo từng giai đoạn: datagrams_received, bytes_received, parse_errors, auth_failures, duplicates, rate_limited và messages_processed. Không log payload nhạy cảm để chẩn đoán.

## 11. Capture bằng tcpdump và Wireshark

Capture ở cả sender và receiver là cách trực tiếp để xác định packet biến mất trước hay sau interface nhận.

### Capture trên sender

~~~bash
sudo tcpdump -ni eth0 -s 0 -nn -vv -w sender-udp.pcap 'udp and host 198.51.100.20 and port 9000'
~~~

### Capture trên receiver

~~~bash
sudo tcpdump -ni eth0 -s 0 -nn -vv -w receiver-udp.pcap 'udp and host 192.0.2.10 and port 9000'
~~~

Thay địa chỉ, port và interface bằng môi trường thực tế. Nếu chưa biết packet dùng interface nào, có thể bắt đầu với interface any trên Linux:

~~~bash
sudo tcpdump -ni any -s 0 'udp and port 9000'
~~~

### Đọc nhanh mà không ghi file

~~~bash
sudo tcpdump -ni eth0 -nn -vv 'udp and port 9000'
~~~

Các thông tin nên so sánh:

- Timestamp.
- Source/destination IP.
- Source/destination port.
- UDP length.
- IP total length.
- Fragment flags/offset.
- Checksum status khi analyzer có thể xác minh.
- Số packet và tần suất.
- ICMP error tương ứng.

### Wireshark display filter

Tất cả UDP:

~~~text
udp
~~~

UDP port 9000:

~~~text
udp.port == 9000
~~~

Packet đến một địa chỉ:

~~~text
ip.dst == 198.51.100.20 && udp.dstport == 9000
~~~

IPv6 UDP port 9000:

~~~text
ipv6 && udp.port == 9000
~~~

ICMP/ICMPv6 liên quan đường truyền:

~~~text
icmp || icmpv6
~~~

Fragment:

~~~text
ip.flags.mf == 1 || ip.frag_offset > 0 || ipv6.fraghdr
~~~

Field cụ thể có thể thay đổi theo phiên bản Wireshark và dissector. Dùng filter bar autocomplete để xác minh tên field trên phiên bản đang chạy.

### Capture ở hai đầu nói lên điều gì?

| Sender capture | Receiver capture | Diễn giải ban đầu |
|---|---|---|
| Không thấy packet | Không thấy packet | Kiểm tra ứng dụng, socket, filter/interface hoặc sender chưa gọi đúng API |
| Có packet | Không thấy packet | Điều tra route, NIC, firewall, NAT, VLAN, tunnel, MTU và đường truyền |
| Có packet | Có packet | Kiểm tra socket bind, firewall hook, queue, buffer và ứng dụng |
| Có packet nhưng địa chỉ/port khác dự kiến | Có hoặc không | Kiểm tra DNS, address family, NAT, port mapping và cấu hình sender |

Capture trên sender có thể diễn ra trước TX offload; capture receiver có thể chịu ảnh hưởng của RX offload hoặc capture hook. Với bằng chứng quan trọng, đối chiếu thêm TAP/SPAN hoặc counter thiết bị mạng.

## 12. Phép thử tối giản với Python

Một phép thử đơn giản giúp loại bỏ parser và logic nghiệp vụ phức tạp. Chạy receiver trước, sau đó chạy sender trên cùng host bằng loopback; khi thành công, lặp lại với địa chỉ LAN và qua từng chặng mạng.

### Receiver

~~~python
import socket

HOST = "0.0.0.0"
PORT = 9000

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((HOST, PORT))
print(f"listening on {HOST}:{PORT}")

while True:
    data, peer = sock.recvfrom(65535)
    print(f"received {len(data)} bytes from {peer}: {data!r}")
~~~

### Sender

~~~python
import socket
import time
import uuid

HOST = "192.0.2.20"
PORT = 9000

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
for sequence in range(5):
    request_id = uuid.uuid4().hex[:12]
    payload = f"probe={request_id};seq={sequence}".encode()
    sent = sock.sendto(payload, (HOST, PORT))
    print(f"accepted locally: {sent} bytes, id={request_id}")
    time.sleep(1)

sock.close()
~~~

Địa chỉ 192.0.2.20 chỉ là ví dụ tài liệu. Khi thử từ máy khác, receiver phải bind vào địa chỉ phù hợp và firewall phải cho phép UDP port 9000.

### Diễn giải kết quả

- Nếu loopback không hoạt động, kiểm tra code, socket bind, port và parser trước.
- Nếu loopback hoạt động nhưng LAN không hoạt động, kiểm tra bind address, host firewall và route.
- Nếu sender capture có packet nhưng receiver capture không có, kiểm tra đường truyền và thiết bị trung gian.
- Nếu receiver capture có packet nhưng script không in, kiểm tra socket ownership, namespace, queue, buffer và process thực tế đang chạy.
- Nếu script in datagram nhưng ứng dụng chính không xử lý, tập trung vào parser, authentication, schema và business logic.

Không dùng phép thử này trên hệ thống không thuộc quyền kiểm soát. Dùng payload ngắn, tốc độ thấp và port thử nghiệm được phép.

## 13. Application-level acknowledgment và retry

Nếu sender phải biết receiver đã nhận hoặc xử lý message, hãy định nghĩa ACK ở tầng ứng dụng. UDP tự nó không cung cấp ACK.

Một protocol request/ack đơn giản có thể gồm:

- Message ID duy nhất.
- Sequence number hoặc nonce.
- Timestamp/expiry.
- Payload hoặc payload reference.
- Authentication tag nếu cần chống giả mạo/sửa đổi.
- ACK chứa Message ID và trạng thái xử lý được định nghĩa.

~~~text
Sender                         Receiver
  |                                |
  |---- DATA id=abc123 ----------->|
  |                                |
  |                 validate, parse, process
  |                                |
  |<--- ACK id=abc123 -------------|
  |                                |
  | mark request acknowledged      |
~~~

Cần phân biệt ACK cho “đã nhận vào socket”, “đã parse hợp lệ”, “đã ghi bền vững” hoặc “đã hoàn tất nghiệp vụ”. Định nghĩa ACK mơ hồ sẽ khiến sender hiểu sai mức đảm bảo.

### Retry có kiểm soát

- Đặt timeout dựa trên latency và yêu cầu dịch vụ.
- Dùng exponential backoff và jitter.
- Giới hạn số lần retry và deadline tổng.
- Dùng Message ID/idempotency key để receiver phát hiện duplicate.
- Lưu trạng thái kết quả nếu thao tác có side effect.
- Giới hạn số request đang chờ ACK.
- Không retry dữ liệu đã hết hạn hoặc dữ liệu mới đã thay thế dữ liệu cũ.

Nếu receiver đã xử lý message nhưng ACK bị mất, sender có thể gửi lại. Receiver phải xử lý duplicate theo thiết kế; nếu không, một thao tác có thể chạy nhiều lần.

### Congestion control

Ứng dụng UDP gửi unicast qua mạng rộng cần điều chỉnh tốc độ theo tình trạng mạng. Rate limit chỉ giới hạn lượng công việc theo policy; congestion control phản ứng với loss, RTT hoặc feedback để tránh gây nghẽn. Không gửi liên tục ở tốc độ cố định cao chỉ vì sendto() vẫn trả về thành công.

## 14. Windows: kiểm tra socket và capture

Trên Windows, kiểm tra UDP endpoint:

~~~powershell
Get-NetUDPEndpoint -LocalPort 9000 |
  Format-Table LocalAddress, LocalPort, OwningProcess
~~~

Tra process:

~~~powershell
Get-Process -Id 1234
~~~

Kiểm tra route:

~~~powershell
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
~~~

Kiểm tra neighbor:

~~~powershell
Get-NetNeighbor
~~~

Xem thống kê adapter:

~~~powershell
Get-NetAdapterStatistics
~~~

Có thể dùng Wireshark/Npcap để capture interface phù hợp. Windows Packet Monitor (pktmon) và netsh trace cũng hỗ trợ thu thập packet/trace; cú pháp và khả năng xuất file phụ thuộc phiên bản Windows. Kiểm tra trợ giúp trên máy trước khi chạy, và capture trong thời gian ngắn với filter port/protocol phù hợp.

Kiểm tra Windows Defender Firewall inbound/outbound rules, profile mạng và rule áp dụng cho UDP port cụ thể. Đừng tắt toàn bộ firewall như bước chẩn đoán mặc định; dùng rule hẹp trong môi trường được phép và khôi phục cấu hình sau thử nghiệm.

## 15. Cây quyết định chẩn đoán

~~~text
sendto() trả về thành công
          |
          v
Capture sender có thấy UDP packet?
       /              \
     Không              Có
      |                 |
Kiểm tra app, socket,   Capture receiver có thấy?
API, route local           /          \
                         Không          Có
                           |             |
                Kiểm tra route, NIC,    Receiver socket
                firewall, NAT, MTU,    có bind đúng?
                VLAN, tunnel                 /     \
                                            Không   Có
                                              |     |
                                      Sửa bind/    Queue và app
                                      namespace    có nhận không?
                                                     /       \
                                                   Không      Có
                                                     |         |
                                           Kiểm tra drops,    Parser,
                                           buffer, firewall   auth, schema,
                                           và socket lookup   business logic
~~~

Cây quyết định này là thứ tự khoanh vùng, không thay thế bằng chứng. Một packet có thể bị drop ở nhiều lớp; hãy giữ timestamp và request ID để ghép log với capture.

## 16. Bảng triệu chứng và hướng kiểm tra

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần tìm |
|---|---|---|
| Không thấy packet ở sender capture | App chưa gọi đúng API, sai interface/filter, lỗi local | App log, syscall result, route |
| Sender thấy, receiver không thấy | Firewall, route, NAT, VLAN, MTU, tunnel | Capture hai đầu, ACL counters, ICMP |
| Chỉ packet lớn bị mất | PMTU black hole, fragmentation, receive truncation | UDP length, fragments, ICMP Packet Too Big |
| Receiver capture thấy nhưng socket không nhận | Bind sai, namespace, firewall hook, no-port | ss/lsof, NoPorts, firewall counters |
| UDP receive errors tăng | Buffer/queue đầy hoặc lỗi IP/UDP | RcvbufErrors, InErrors, NIC counters |
| Socket nhận nhưng ứng dụng bỏ qua | Parser, auth, version, rate limit | Application metrics và structured logs |
| Chỉ lỗi sau thời gian idle | NAT mapping timeout, firewall idle policy | Timeout config, packet timeline |
| Chỉ lỗi qua VPN/container | MTU, route, namespace, published port | Route, interface capture, mapping |
| Sender báo gửi đủ byte nhưng không có ACK | UDP không có ACK vận chuyển; app ACK bị mất/không hỗ trợ | Receiver capture và app ACK log |

## 17. Những nhầm lẫn thường gặp

- **“sendto() trả về số byte nghĩa là receiver đã nhận.”** Sai. Nó chỉ xác nhận local API đã chấp nhận datagram.
- **“UDP có ACK và retransmission tự động.”** Sai. Nếu cần xác nhận hoặc retry, ứng dụng phải thiết kế ở tầng của mình.
- **“Không có lỗi ở sender thì firewall không chặn.”** Sai. Firewall thường drop im lặng và sender không nhận lỗi tức thời.
- **“Receiver capture thấy packet nghĩa là ứng dụng đã đọc.”** Sai. Packet có thể bị drop sau capture hook, không khớp socket, queue đầy hoặc bị parser từ chối.
- **“UDP socket phải ở trạng thái LISTEN.”** Sai. UDP socket bind port nhưng không có TCP LISTEN state.
- **“Bind 127.0.0.1 là nhận được packet từ máy khác.”** Sai. Loopback chỉ dành cho local host.
- **“MTU 1500 nghĩa mọi UDP payload 1472 byte đều đi được.”** Sai. Tunnel và overhead làm PMTU thấp hơn; IPv6 và header mở rộng cũng thay đổi giới hạn.
- **“UDP checksum hợp lệ chứng minh sender đáng tin.”** Sai. Checksum không phải authentication.
- **“Tăng SO_RCVBUF sẽ giải quyết mọi packet loss.”** Sai. Buffer lớn chỉ hấp thụ burst; ứng dụng chậm vẫn có thể làm queue đầy.
- **“UDP connect() thực hiện handshake.”** Sai. connect() trên UDP đặt peer mặc định và không tạo handshake vận chuyển.
- **“Chỉ cần capture ở sender.”** Sai. Muốn biết packet có đến host đích hay không, cần capture receiver hoặc điểm trung gian.
- **“Retry ngay khi không có ACK.”** Sai. Retry đồng bộ có thể tạo burst và duplicate; cần backoff, jitter, deadline và idempotency.

## 18. Tự kiểm tra

**Câu 1:** sendto() trả về thành công xác nhận điều gì?

**Trả lời:** Local socket API đã chấp nhận số byte được báo để xử lý gửi. Nó không xác nhận packet đã đến NIC, máy đích, socket receiver hay ứng dụng.

**Câu 2:** Sender capture có packet nhưng receiver capture không có. Nên điều tra lớp nào?

**Trả lời:** Route, source/interface selection, NIC, VLAN, router, firewall/ACL, NAT, tunnel, MTU và đường truyền giữa hai điểm.

**Câu 3:** Receiver capture thấy packet nhưng ứng dụng không đọc được. Những nguyên nhân nào cần kiểm tra?

**Trả lời:** Bind address/port/family, network namespace, host firewall, socket lookup, receive queue/buffer, datagram truncation và parser/authentication của ứng dụng.

**Câu 4:** Vì sao datagram lớn có thể mất trong khi datagram nhỏ đến được?

**Trả lời:** PMTU thấp, fragmentation, ICMP bị chặn, tunnel overhead hoặc receive buffer nhỏ có thể làm datagram lớn bị drop/truncate.

**Câu 5:** Làm thế nào để sender biết receiver đã xử lý message?

**Trả lời:** Định nghĩa application-level ACK có Message ID và trạng thái rõ ràng. ACK phải được gửi sau mốc xử lý mà protocol cam kết, không chỉ dựa vào sendto().

**Câu 6:** Vì sao retry UDP cần idempotency?

**Trả lời:** ACK có thể bị mất dù receiver đã xử lý message. Sender retry có thể tạo duplicate; Message ID/idempotency giúp receiver tránh thực hiện side effect nhiều lần.

## Ghi nhớ

UDP send thành công chỉ cho biết local API đã chấp nhận datagram; UDP không bảo đảm giao hàng và không có ACK/retransmission ở tầng vận chuyển. Hãy capture ở sender và receiver để xác định packet biến mất trước hay sau interface đích. Nếu receiver không thấy packet, kiểm tra địa chỉ/port, route, NIC, firewall, NAT, VLAN, tunnel, PMTU và fragmentation. Nếu receiver capture thấy packet, kiểm tra bind address/family, network namespace, socket queue, buffer, truncation và parser. Dùng ss/lsof, UDP counters, tcpdump/Wireshark và log có request ID để ghép bằng chứng. Khi cần xác nhận giao hàng hoặc xử lý, định nghĩa application-level ACK, retry có backoff/jitter và idempotency; không suy luận từ giá trị trả về sendto().

