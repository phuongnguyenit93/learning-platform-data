# Bộ lọc bắt gói và bộ lọc hiển thị

Khi phân tích lưu lượng TCP/UDP, số lượng packet có thể rất lớn. Bộ lọc giúp tập trung vào đúng traffic cần điều tra, chẳng hạn một địa chỉ IP, một cổng dịch vụ, một kết nối TCP, truy vấn DNS hoặc thông báo ICMP. Tuy nhiên, có hai loại bộ lọc phục vụ hai giai đoạn khác nhau:

- **Capture filter (bộ lọc bắt gói):** quyết định packet nào được thu thập ngay trong lúc capture. Bộ lọc này thường dùng cú pháp BPF/libpcap.
- **Display filter (bộ lọc hiển thị):** quyết định packet nào được hiển thị trong công cụ phân tích sau khi dữ liệu đã được capture. Wireshark có ngôn ngữ display filter riêng dựa trên các field đã giải mã.

Hai loại bộ lọc không dùng chung cú pháp và cũng không có cùng tác động. Capture filter loại packet khỏi dữ liệu thu thập; packet không được ghi vào file capture sẽ không thể khôi phục bằng display filter. Display filter chỉ ẩn packet khỏi chế độ xem hiện tại, còn packet vẫn nằm trong file capture để có thể hiện lại khi đổi bộ lọc.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, chương **Quan sát lưu lượng**. Nội dung hướng dẫn cách chọn đúng loại filter, viết biểu thức cho TCP/UDP và dùng filter trong quy trình chẩn đoán mạng.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt capture filter BPF/libpcap với display filter của Wireshark.
- Chọn thời điểm dùng filter để giảm tải capture hoặc thu hẹp kết quả phân tích.
- Viết biểu thức lọc theo host, subnet, port, protocol, chiều truyền và TCP flags.
- Kết hợp điều kiện bằng AND, OR, NOT và dấu ngoặc.
- Lọc các tình huống thường gặp như TCP handshake, retransmission, DNS, ICMP và UDP.
- Dùng tcpdump và tshark với đúng tùy chọn capture/display filter.
- Nhận biết nguyên nhân filter bỏ sót packet.
- Giữ lại bằng chứng capture đủ rộng để điều tra tiếp mà không thu thập dữ liệu nhạy cảm không cần thiết.

## 1. Hai giai đoạn lọc khác nhau

Một phiên phân tích thường có hai giai đoạn:

~~~text
Mạng / Interface
      |
      v
Capture filter (BPF/libpcap)
      |
      v
Packet được thu thập
      |
      v
File capture (.pcap / .pcapng)
      |
      v
Display filter (Wireshark)
      |
      v
Packet phù hợp được hiển thị
      |
      v
Phân tích flow, stream và lỗi
~~~

### Capture filter

Capture filter được áp dụng trước hoặc trong lúc packet được đưa vào capture. Công cụ dùng biểu thức để quyết định packet nào được giữ lại.

Ví dụ, nếu chỉ capture UDP port 53, các packet không khớp biểu thức sẽ không được lưu trong file capture. Điều này giúp giảm dung lượng, lượng dữ liệu cần xử lý và đôi khi giảm tải cho hệ thống capture.

Đổi lại, nếu sau này cần phân tích TCP port 443 mà lúc capture đã loại bỏ TCP, bạn không thể dùng display filter để lấy lại các packet đó.

### Display filter

Display filter được áp dụng sau khi packet đã được capture và giải mã. Wireshark có thể hiển thị riêng packet theo protocol field, TCP flag, stream index, retransmission analysis hoặc giá trị trong payload.

Ví dụ, sau khi đã capture một file gồm cả TCP và UDP, bạn có thể lần lượt xem:

- DNS: chỉ packet được Wireshark nhận diện là DNS.
- TCP handshake: SYN và SYN/ACK.
- Retransmission: packet được analyzer nhận diện là TCP retransmission.
- Một TCP stream cụ thể: packet thuộc stream index đã chọn.

Display filter thuận tiện cho việc thử nhiều giả thuyết trên cùng một file capture mà không phải capture lại.

### So sánh nhanh

| Thuộc tính | Capture filter | Display filter |
|---|---|---|
| Thời điểm áp dụng | Trong lúc capture | Sau khi capture |
| Cú pháp phổ biến | BPF/libpcap | Wireshark display filter |
| Mục tiêu | Chọn packet được thu thập | Chọn packet được hiển thị |
| Ảnh hưởng đến file | Packet không khớp thường không được lưu | Packet vẫn được giữ trong file |
| Có thể đổi sau capture? | Không thể phục hồi packet đã loại bỏ | Có thể đổi bất kỳ lúc nào |
| Ví dụ | `udp port 53` | `dns` |
| Công cụ thường gặp | tcpdump, Wireshark capture options, tshark `-f` | Wireshark, tshark `-Y` |

Một capture filter quá hẹp có thể làm mất bằng chứng cần thiết. Nếu chưa biết nguyên nhân, hãy capture phạm vi vừa đủ rộng trong thời gian ngắn, sau đó dùng display filter để thu hẹp phân tích.

## 2. Capture filter và cú pháp BPF/libpcap

Capture filter thường dùng cú pháp Berkeley Packet Filter (BPF) được triển khai qua libpcap hoặc cơ chế tương thích. Biểu thức được biên dịch thành điều kiện lọc packet ở capture path.

Cú pháp cơ bản gồm protocol, host, network, port và các qualifier chỉ chiều hoặc loại địa chỉ.

### Các primitive thường dùng

| Primitive | Ý nghĩa | Ví dụ |
|---|---|---|
| `host` | Địa chỉ IPv4 hoặc IPv6 ở nguồn hoặc đích | `host 192.0.2.10` |
| `src host` | Host nguồn | `src host 192.0.2.10` |
| `dst host` | Host đích | `dst host 192.0.2.20` |
| `net` | Subnet ở nguồn hoặc đích | `net 192.0.2.0/24` |
| `src net` | Subnet nguồn | `src net 192.0.2.0/24` |
| `dst net` | Subnet đích | `dst net 198.51.100.0/24` |
| `port` | TCP hoặc UDP port nguồn/đích | `port 443` |
| `src port` | Port nguồn | `src port 53000` |
| `dst port` | Port đích | `dst port 443` |
| `portrange` | Dải port TCP/UDP | `portrange 10000-20000` |
| `tcp` | Packet TCP | `tcp` |
| `udp` | Packet UDP | `udp` |
| `icmp` | ICMP trên IPv4 | `icmp` |
| `icmp6` | ICMPv6 | `icmp6` |
| `ip` | IPv4 packet | `ip` |
| `ip6` | IPv6 packet | `ip6` |
| `vlan` | Packet mang VLAN tag | `vlan` |

Không phải mọi primitive đều có ý nghĩa cho mọi link-layer type hoặc mọi phiên bản libpcap. Khi dùng filter phức tạp, hãy kiểm tra khả năng biên dịch trên đúng máy capture.

### Ví dụ theo host và port

Chỉ capture traffic đến hoặc đi từ một host:

~~~bash
tcpdump -ni eth0 'host 192.0.2.10'
~~~

Chỉ capture TCP đến hoặc đi qua port 443:

~~~bash
tcpdump -ni eth0 'tcp port 443'
~~~

Chỉ capture UDP port 53:

~~~bash
tcpdump -ni eth0 'udp port 53'
~~~

Chỉ capture packet có đích là một server:

~~~bash
tcpdump -ni eth0 'dst host 192.0.2.20'
~~~

Trong các ví dụ, địa chỉ thuộc dải dành cho tài liệu; thay bằng địa chỉ trong môi trường cần phân tích. Tên interface cũng cần thay bằng interface thực tế.

### Lọc theo subnet

Capture traffic giữa host và một subnet:

~~~bash
tcpdump -ni eth0 'net 192.0.2.0/24'
~~~

Chỉ capture traffic đi vào subnet đó:

~~~bash
tcpdump -ni eth0 'dst net 192.0.2.0/24'
~~~

Subnet filter hữu ích khi điều tra traffic đến một VLAN hoặc một dải địa chỉ dịch vụ. Cần kiểm tra đúng prefix length; lọc nhầm subnet có thể bỏ sót traffic hoặc thu quá nhiều packet.

## 3. Kết hợp điều kiện trong capture filter

BPF dùng các từ khóa logic:

- `and` hoặc `&&`: cả hai điều kiện phải đúng.
- `or` hoặc `||`: ít nhất một điều kiện đúng.
- `not` hoặc `!`: phủ định điều kiện.
- Dấu ngoặc: nhóm điều kiện để kiểm soát thứ tự đánh giá.

Ví dụ chỉ capture TCP port 443 từ một subnet:

~~~bash
tcpdump -ni eth0 'tcp and port 443 and src net 192.0.2.0/24'
~~~

Capture DNS qua UDP hoặc TCP:

~~~bash
tcpdump -ni eth0 'port 53 and (udp or tcp)'
~~~

Loại trừ SSH để tập trung traffic khác:

~~~bash
tcpdump -ni eth0 'not port 22'
~~~

Capture traffic từ một host đến server qua TCP hoặc UDP port 9000:

~~~bash
tcpdump -ni eth0 'host 192.0.2.10 and port 9000 and (tcp or udp)'
~~~

Dùng dấu ngoặc khi kết hợp AND và OR. Không nên dựa vào việc tự nhớ độ ưu tiên toán tử khi biểu thức dài; viết rõ nhóm điều kiện giúp người khác review và tránh lọc sai.

### Chiều truyền

Các qualifier `src` và `dst` chỉ định chiều của trường đang xét:

- `src host` kiểm tra địa chỉ nguồn.
- `dst host` kiểm tra địa chỉ đích.
- `src port` kiểm tra port nguồn.
- `dst port` kiểm tra port đích.

Nếu muốn lấy cả request và response giữa hai endpoint, thường dùng `host A and host B` hoặc `host A and port P` tùy mục tiêu. Chỉ dùng `src` hoặc `dst` khi thật sự muốn một chiều.

## 4. Lọc TCP flags bằng capture filter

TCP header có các cờ như SYN, ACK, FIN, RST, PSH và URG. Capture filter có thể kiểm tra bit trong trường TCP flags.

Chỉ capture TCP SYN:

~~~bash
tcpdump -ni eth0 'tcp[tcpflags] & tcp-syn != 0'
~~~

Chỉ capture SYN không có ACK, thường dùng để xem SYN mở kết nối:

~~~bash
tcpdump -ni eth0 'tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn'
~~~

Chỉ capture TCP RST:

~~~bash
tcpdump -ni eth0 'tcp[tcpflags] & tcp-rst != 0'
~~~

Các phép kiểm tra offset TCP như trên phù hợp với packet TCP thông thường. Với IP fragmentation, IPv6 extension headers hoặc các trường hợp header phức tạp, biểu thức offset đơn giản có thể không khớp như mong đợi. Nếu cần phân tích chính xác flags sau khi Wireshark đã giải mã packet, display filter thường dễ đọc hơn.

## 5. Display filter trong Wireshark

Display filter dùng tên field mà Wireshark dissector cung cấp. Cú pháp khác BPF và thường dùng toán tử `==`, `!=`, `>`, `&&`, `||` và `!`.

### Các field phổ biến

| Field | Ý nghĩa | Ví dụ |
|---|---|---|
| `ip.addr` | IPv4 nguồn hoặc đích | `ip.addr == 192.0.2.10` |
| `ip.src` | IPv4 nguồn | `ip.src == 192.0.2.10` |
| `ip.dst` | IPv4 đích | `ip.dst == 192.0.2.20` |
| `ipv6.addr` | IPv6 nguồn hoặc đích | `ipv6.addr == 2001:db8::10` |
| `tcp.port` | TCP source hoặc destination port | `tcp.port == 443` |
| `tcp.srcport` | TCP source port | `tcp.srcport == 53000` |
| `tcp.dstport` | TCP destination port | `tcp.dstport == 443` |
| `udp.port` | UDP source hoặc destination port | `udp.port == 53` |
| `udp.dstport` | UDP destination port | `udp.dstport == 53` |
| `dns` | Packet được giải mã là DNS | `dns` |
| `icmp` | ICMPv4 | `icmp` |
| `icmpv6` | ICMPv6 | `icmpv6` |
| `tcp.flags.syn` | TCP SYN flag | `tcp.flags.syn == 1` |
| `tcp.flags.ack` | TCP ACK flag | `tcp.flags.ack == 1` |
| `tcp.len` | Độ dài TCP payload | `tcp.len > 0` |
| `udp.length` | UDP length field | `udp.length > 1200` |
| `tcp.stream` | Chỉ số TCP stream | `tcp.stream == 0` |
| `tcp.analysis.retransmission` | Packet được analyzer nhận diện là retransmission | `tcp.analysis.retransmission` |

Field có thể thay đổi theo phiên bản Wireshark và dissector. Có thể nhập một phần tên field trong filter bar hoặc dùng Auto-completion để xem field có sẵn.

### Lọc một host hoặc service

Hiển thị packet có IPv4 nguồn hoặc đích là một host:

~~~text
ip.addr == 192.0.2.10
~~~

Chỉ packet từ client:

~~~text
ip.src == 192.0.2.10
~~~

Chỉ packet TCP hoặc UDP port 443:

~~~text
tcp.port == 443 || udp.port == 443
~~~

Chỉ DNS:

~~~text
dns
~~~

Lưu ý: lọc port 53 không đồng nghĩa mọi DNS đều xuất hiện. DNS có thể dùng TCP/UDP port 53, DoT thường dùng TCP port 853, còn DoH được truyền qua HTTPS và không thể nhận diện chỉ bằng port 53.

### Lọc TCP handshake

SYN không có ACK:

~~~text
tcp.flags.syn == 1 && tcp.flags.ack == 0
~~~

SYN/ACK:

~~~text
tcp.flags.syn == 1 && tcp.flags.ack == 1
~~~

RST:

~~~text
tcp.flags.reset == 1
~~~

FIN:

~~~text
tcp.flags.fin == 1
~~~

Các filter này giúp quan sát bắt đầu và kết thúc kết nối. Để hiểu một kết nối cụ thể, kết hợp địa chỉ/port hoặc dùng stream index.

### Lọc retransmission và packet mang dữ liệu

Packet được Wireshark nhận diện là TCP retransmission:

~~~text
tcp.analysis.retransmission
~~~

TCP segment có payload:

~~~text
tcp.len > 0
~~~

Một TCP stream cụ thể:

~~~text
tcp.stream == 0
~~~

Chỉ số stream 0 là ví dụ. Chọn packet trong danh sách rồi dùng Follow TCP Stream để xem dữ liệu đã tái lắp ráp của kết nối. Stream index được gán theo file capture hiện tại, không phải định danh cố định trên mạng.

### Kết hợp điều kiện

Một host trao đổi TCP port 443 hoặc UDP port 443:

~~~text
ip.addr == 192.0.2.10 && (tcp.port == 443 || udp.port == 443)
~~~

DNS query/response từ một host:

~~~text
ip.addr == 192.0.2.10 && dns
~~~

TCP retransmission đến một server:

~~~text
ip.dst == 192.0.2.20 && tcp.analysis.retransmission
~~~

UDP datagram lớn hơn ngưỡng:

~~~text
udp.length > 1200
~~~

ICMP hoặc ICMPv6:

~~~text
icmp || icmpv6
~~~

Display filter có thể dùng field đã được giải mã sâu hơn capture filter. Tuy nhiên, nếu packet đã bị capture filter loại bỏ thì display filter không thể hiển thị nó.

## 6. Cùng một mục tiêu, hai cú pháp

Một trong những lỗi phổ biến là nhập display filter vào ô capture filter hoặc ngược lại.

| Mục tiêu | Capture filter (BPF) | Display filter (Wireshark) |
|---|---|---|
| DNS UDP | `udp port 53` | `udp.port == 53` hoặc `dns` |
| TCP port 443 | `tcp port 443` | `tcp.port == 443` |
| Host IPv4 | `host 192.0.2.10` | `ip.addr == 192.0.2.10` |
| Host nguồn | `src host 192.0.2.10` | `ip.src == 192.0.2.10` |
| Host đích | `dst host 192.0.2.20` | `ip.dst == 192.0.2.20` |
| TCP SYN | `tcp[tcpflags] & tcp-syn != 0` | `tcp.flags.syn == 1` |
| ICMPv4 | `icmp` | `icmp` |
| TCP hoặc UDP port 9000 | `port 9000 and (tcp or udp)` | `tcp.port == 9000 || udp.port == 9000` |

Không chuyển đổi máy móc bằng cách thay `and` thành `&&`. Hai ngôn ngữ có hệ thống field, primitive và khả năng lọc khác nhau.

## 7. Dùng filter với tcpdump

tcpdump nhận capture filter ở cuối câu lệnh. Ví dụ:

Capture DNS UDP trên interface eth0:

~~~bash
sudo tcpdump -ni eth0 -nn 'udp port 53'
~~~

Capture TCP SYN đến port 443:

~~~bash
sudo tcpdump -ni eth0 -nn 'tcp dst port 443 and tcp[tcpflags] & tcp-syn != 0'
~~~

Capture một host và lưu file:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w host-traffic.pcap 'host 192.0.2.10'
~~~

Đọc file capture:

~~~bash
tcpdump -nn -r host-traffic.pcap
~~~

Một số tùy chọn thường dùng:

- `-i eth0`: chọn interface.
- `-n` hoặc `-nn`: không phân giải tên host/service, giúp output nhất quán và tránh lookup phát sinh.
- `-s 0`: capture toàn bộ packet theo giới hạn công cụ/driver thay vì snaplen nhỏ mặc định.
- `-w file.pcap`: ghi packet vào file.
- `-r file.pcap`: đọc file đã capture.
- `-c 1000`: dừng sau số packet đã chỉ định.

Tên interface và quyền truy cập phụ thuộc hệ điều hành. Trên một số hệ thống, cần quyền quản trị hoặc capability phù hợp để capture.

### Xem filter có hợp lệ không

Nếu biểu thức sai cú pháp hoặc không được hỗ trợ, tcpdump thường báo lỗi khi biên dịch filter. Hãy thử biểu thức nhỏ trước, rồi thêm từng điều kiện. Với filter dài, dùng dấu ngoặc và quote toàn bộ biểu thức để shell không diễn giải các ký tự logic.

## 8. Dùng filter với tshark

tshark là công cụ dòng lệnh của Wireshark. Hai tùy chọn quan trọng:

- `-f`: capture filter, dùng cú pháp BPF/libpcap.
- `-Y`: display filter, dùng cú pháp Wireshark.

Capture DNS bằng capture filter:

~~~bash
tshark -i eth0 -f "udp port 53"
~~~

Đọc file capture và chỉ hiển thị DNS:

~~~bash
tshark -r traffic.pcapng -Y "dns"
~~~

Capture rộng hơn nhưng chỉ hiển thị TCP retransmission:

~~~bash
tshark -i eth0 -f "tcp" -Y "tcp.analysis.retransmission"
~~~

Capture TCP/UDP trên port 443 và chỉ hiển thị packet từ một host:

~~~bash
tshark -i eth0 -f "tcp port 443 or udp port 443" -Y "ip.addr == 192.0.2.10"
~~~

Ở ví dụ cuối, `-f` giảm packet được thu thập, còn `-Y` chỉ lọc phần hiển thị. Nếu mục tiêu là giữ toàn bộ traffic TCP/UDP 443 trong file để xem lại sau, có thể bỏ `-Y`.

## 9. Quy trình chọn filter khi điều tra

### Bước 1: Xác định câu hỏi

Viết câu hỏi cụ thể trước khi tạo filter:

- Một client có kết nối được đến server không?
- Server có nhận UDP request không?
- Có TCP retransmission trong một flow không?
- DNS query có nhận response không?
- Có ICMP báo lỗi hoặc Packet Too Big không?
- Traffic có đi đúng interface và chiều mong đợi không?

Câu hỏi càng rõ thì filter càng dễ kiểm tra.

### Bước 2: Chọn interface và điểm capture

Capture trên đúng interface có traffic. Một host có thể có Ethernet, Wi-Fi, VPN, loopback, bridge và virtual NIC. Capture nhầm interface có thể tạo cảm giác rằng packet không tồn tại.

Nếu traffic đi qua NAT, load balancer hoặc tunnel, địa chỉ/port quan sát ở hai phía có thể khác nhau. Ghi lại vị trí capture để giải thích các trường header.

### Bước 3: Quyết định có dùng capture filter hay không

Dùng capture filter khi:

- Traffic quá lớn và cần giới hạn dung lượng.
- Câu hỏi đã rõ, biết host/port/protocol cần thu.
- Cần giảm số packet đi vào pipeline capture.
- Có yêu cầu giới hạn phạm vi dữ liệu được phép thu thập.

Giữ capture rộng hơn khi:

- Chưa biết nguyên nhân.
- Có thể cần xem ICMP, DNS, TCP và UDP liên quan.
- Đang điều tra timeout mà chưa rõ packet bị mất ở đâu.
- Cần đối chiếu nhiều flow hoặc phát hiện traffic bất thường.

### Bước 4: Capture với thời lượng và snaplen phù hợp

Ví dụ capture một host trong thời gian ngắn, lưu đầy đủ packet:

~~~bash
sudo tcpdump -ni eth0 -nn -s 0 -w incident.pcap 'host 192.0.2.10'
~~~

Nếu không biết host nào liên quan, có thể capture phạm vi rộng hơn trong một khoảng ngắn và dùng ring buffer hoặc giới hạn dung lượng theo chính sách vận hành.

### Bước 5: Dùng display filter để phân tích

Mở file trong Wireshark. Thử từ filter rộng đến hẹp:

1. `ip.addr == 192.0.2.10`
2. `tcp || udp`
3. `tcp.flags.syn == 1`
4. `tcp.analysis.retransmission`
5. `tcp.stream == 3`

Các biểu thức trên là ví dụ; thay địa chỉ và stream index bằng dữ liệu thực. Đổi display filter không thay đổi file gốc.

### Bước 6: Đối chiếu với log và số liệu

Packet capture cho thấy packet tại điểm capture. Nó không luôn chứng minh ứng dụng đã nhận, parse hoặc xử lý dữ liệu. Đối chiếu timestamp với:

- Application logs và request ID.
- TCP socket state.
- UDP sequence/loss metrics nếu ứng dụng có.
- Firewall/load balancer logs.
- Interface drops và NIC counters.
- RTT, retransmission, timeout và queue depth.

### Bước 7: Lưu lại filter cùng bối cảnh

Ghi lại:

- Capture filter đã dùng.
- Display filter dùng trong từng bước.
- Interface và điểm capture.
- Thời gian bắt đầu/kết thúc và timezone.
- Snaplen và trạng thái promiscuous mode nếu có.
- Phiên bản công cụ khi cần tái lập.
- Những traffic đã bị capture filter loại bỏ.

Điều này giúp người khác hiểu phạm vi bằng chứng và biết giới hạn của kết luận.

## 10. Các lỗi thường làm filter bỏ sót packet

### Capture sai interface

Traffic có thể đi qua interface VPN, bridge hoặc virtual NIC thay vì interface vật lý bạn đang xem. Hãy liệt kê interface và xác nhận packet xuất hiện trên interface dự kiến.

### Lọc sai chiều

`src host` chỉ lấy packet có host đó là nguồn. Nếu cần cả request và response, dùng `host` hoặc biểu thức OR hai chiều phù hợp.

### Bỏ quên IPv6

Filter chỉ dùng `ip` hoặc field `ip.*` sẽ không bao gồm IPv6. Nếu dịch vụ hỗ trợ IPv6, cần thêm `ip6` ở capture filter và `ipv6.*` ở display filter, hoặc dùng filter phù hợp cho cả hai stack.

### Bỏ quên TCP khi chỉ lọc UDP

DNS không chỉ dùng UDP; TCP cũng được dùng trong các trường hợp như response lớn, truncation fallback hoặc zone transfer. Nếu câu hỏi liên quan DNS tổng thể, đừng chỉ capture UDP port 53.

### Filter port không phản ánh giao thức mã hóa

DoT dùng TCP port 853 theo mặc định phổ biến, DoH thường đi qua HTTPS. Chỉ lọc port 53 sẽ không bao quát mọi DNS traffic.

### VLAN và tunnel

VLAN tag, QinQ, GRE, VXLAN, IPsec hoặc các lớp encapsulation có thể ảnh hưởng cách filter nhìn header. Một filter đơn giản có thể cần được điều chỉnh theo link-layer type và lớp packet mà công cụ đang capture.

### Snaplen quá nhỏ

Capture chỉ một phần packet có thể khiến payload hoặc field ở cuối packet không có trong file. Analyzer không thể giải mã hoặc kiểm tra dữ liệu không được lưu. Dùng snaplen phù hợp với mục tiêu; `-s 0` thường hữu ích khi cần giữ đầy đủ packet.

### Capture filter quá hẹp

Nếu chỉ capture `tcp port 443`, bạn sẽ không thấy ICMP lỗi đường truyền, DNS lookup, UDP/QUIC hoặc traffic đến port khác có liên quan. Khi chưa rõ nguyên nhân, ưu tiên capture đủ rộng trong thời gian ngắn rồi thu hẹp bằng display filter.

## 11. Promiscuous mode không phải capture filter

Promiscuous mode cho phép NIC chuyển lên host các frame mà NIC nhìn thấy trên segment nhưng không nhất thiết có địa chỉ MAC đích là NIC đó. Nó không có nghĩa host có thể nhìn thấy mọi traffic trên toàn mạng chuyển mạch.

Trên switch hiện đại, host thường chỉ thấy traffic dành cho nó hoặc broadcast/multicast phù hợp. Muốn quan sát traffic của port khác, cần SPAN/mirror port, network TAP hoặc vị trí capture thích hợp và được phép.

Capture filter quyết định packet nào được giữ sau khi capture mechanism nhận được packet. Promiscuous mode quyết định NIC có chấp nhận thêm loại frame nào ở tầng liên kết. Hai khái niệm giải quyết hai vấn đề khác nhau.

Với Wi-Fi, monitor mode là chế độ capture ở tầng 802.11, khác promiscuous mode Ethernet. Khả năng quan sát phụ thuộc adapter, driver, channel và mã hóa của mạng.

## 12. Bảo vệ dữ liệu khi capture

Packet capture có thể chứa:

- Địa chỉ IP và MAC.
- DNS query và tên miền.
- Cookie, token hoặc thông tin xác thực nếu giao thức không mã hóa.
- Nội dung ứng dụng.
- Metadata về thời điểm và hành vi người dùng.

Chỉ capture traffic cần thiết, có quyền phù hợp và trong khoảng thời gian cần thiết. Bảo vệ file pcap như dữ liệu nhạy cảm: giới hạn quyền đọc, lưu ở vị trí được kiểm soát, mã hóa khi cần và xóa theo chính sách lưu giữ.

Capture filter có thể giảm dữ liệu nhạy cảm được thu thập, nhưng nếu filter quá hẹp nó cũng có thể loại bỏ bằng chứng quan trọng. Cân bằng giữa mục tiêu chẩn đoán và phạm vi dữ liệu được phép thu.

## 13. Ví dụ chẩn đoán TCP và UDP

### Tình huống A: client không thiết lập được TCP connection

Mục tiêu: xem SYN có đến server và server có phản hồi SYN/ACK không.

Capture filter:

~~~bash
tcpdump -ni eth0 -nn 'host 192.0.2.10 and tcp port 443'
~~~

Display filter:

~~~text
ip.addr == 192.0.2.10 && tcp.port == 443
~~~

Sau đó xem SYN, SYN/ACK, ACK, retransmission và RST. Nếu sender capture thấy SYN nhưng server capture không thấy, kiểm tra đường đi/firewall. Nếu server thấy SYN nhưng không phản hồi, kiểm tra listener, backlog và policy host.

### Tình huống B: UDP request không có response

Capture filter:

~~~bash
tcpdump -ni eth0 -nn 'host 192.0.2.10 and udp port 9000'
~~~

Display filter:

~~~text
ip.addr == 192.0.2.10 && udp.port == 9000
~~~

Đối chiếu request và response theo endpoint, timestamp và request ID trong payload nếu có. UDP không có ACK vận chuyển; cần log ứng dụng hoặc sequence/request ID để biết server đã xử lý request hay chưa. Capture hai phía giúp xác định packet có rời sender và đến receiver hay không.

### Tình huống C: DNS query timeout

Capture filter:

~~~bash
tcpdump -ni eth0 -nn 'port 53'
~~~

Display filter:

~~~text
dns
~~~

Kiểm tra query có được gửi, response có quay về, response code là gì và có fallback sang TCP hay không. Nếu ứng dụng dùng DoT/DoH, cần capture đúng flow mã hóa tương ứng; display filter `dns` có thể không giải mã được nội dung.

### Tình huống D: nghi ngờ TCP retransmission

Capture filter ban đầu có thể giữ toàn bộ TCP của host:

~~~bash
tcpdump -ni eth0 -nn -s 0 -w tcp-host.pcap 'host 192.0.2.10 and tcp'
~~~

Sau đó dùng display filter:

~~~text
tcp.analysis.retransmission
~~~

Chọn packet và xem TCP stream, sequence number, ACK, RTT và thời điểm. Wireshark phân loại retransmission bằng heuristic; cần đối chiếu sequence, ACK và capture completeness trước khi kết luận có packet loss trên đường truyền.

### Tình huống E: kiểm tra ICMP báo PMTU hoặc unreachable

Capture filter:

~~~bash
tcpdump -ni eth0 -nn 'icmp or icmp6'
~~~

Display filter:

~~~text
icmp || icmpv6
~~~

Kiểm tra Destination Unreachable, Fragmentation Needed hoặc Packet Too Big và đối chiếu với flow TCP/UDP liên quan. Nếu capture filter ban đầu chỉ lấy TCP port dịch vụ, các ICMP error có thể đã bị loại bỏ.

## 14. Thực hành: từ mục tiêu đến filter

Giả sử bạn cần điều tra một ứng dụng có client 192.0.2.10 và server 192.0.2.20, dùng TCP port 8443 và UDP port 9000.

### Capture filter

Thu cả hai transport giữa hai host:

~~~bash
tcpdump -ni eth0 -nn -s 0 -w app-flow.pcap 'host 192.0.2.10 and host 192.0.2.20 and (tcp port 8443 or udp port 9000)'
~~~

### Display filter cho TCP

~~~text
ip.addr == 192.0.2.10 && ip.addr == 192.0.2.20 && tcp.port == 8443
~~~

### Display filter cho UDP

~~~text
ip.addr == 192.0.2.10 && ip.addr == 192.0.2.20 && udp.port == 9000
~~~

### Display filter cho lỗi TCP được analyzer nhận diện

~~~text
tcp.analysis.flags && tcp.port == 8443
~~~

### Display filter cho ICMP

~~~text
icmp || icmpv6
~~~

Capture filter ví dụ trên không bao gồm ICMP. Nếu cần chẩn đoán lỗi mạng hoặc PMTU, thêm ICMP/ICMPv6 ngay từ lúc capture:

~~~bash
tcpdump -ni eth0 -nn -s 0 -w app-flow-with-errors.pcap '((host 192.0.2.10 and host 192.0.2.20) and (tcp port 8443 or udp port 9000)) or icmp or icmp6'
~~~

Thực hành này cho thấy một capture filter cần phản ánh câu hỏi và các traffic phụ thuộc, còn display filter có thể thay đổi để phân tích từng lớp vấn đề.

## 15. Checklist trước khi kết luận

- [ ] Đã chọn đúng interface và đúng điểm capture.
- [ ] Đã xác định cần capture filter hay display filter.
- [ ] Đã dùng đúng cú pháp BPF hoặc Wireshark.
- [ ] Đã xem cả hai chiều request/response khi cần.
- [ ] Đã cân nhắc IPv4 và IPv6.
- [ ] Đã cân nhắc ICMP/ICMPv6, DNS và traffic phụ trợ.
- [ ] Đã kiểm tra VLAN, tunnel và encapsulation.
- [ ] Snaplen đủ để giữ dữ liệu cần phân tích.
- [ ] Không nhầm promiscuous mode với capture filter.
- [ ] Đã ghi lại filter và điểm capture để tái lập.
- [ ] Đã bảo vệ file capture và dữ liệu nhạy cảm.
- [ ] Kết luận được đối chiếu với application logs và metrics.

## 16. Những nhầm lẫn thường gặp

- **“Capture filter và display filter có cùng cú pháp.”** Sai. Capture filter thường dùng BPF/libpcap; display filter dùng field syntax của Wireshark.
- **“Display filter xóa packet không khớp khỏi file.”** Sai. Nó chỉ ẩn packet khỏi chế độ xem.
- **“Có thể dùng display filter để khôi phục packet đã bị capture filter loại bỏ.”** Sai. Packet đó không có trong file capture.
- **“Lọc port 53 là thấy toàn bộ DNS.”** Sai. DNS có thể dùng TCP/UDP 53, DoT hoặc DoH trên các flow khác.
- **“`src host` sẽ hiển thị cả request và response.”** Sai. Nó chỉ khớp packet có host đó là nguồn.
- **“Capture trên một interface là thấy toàn bộ mạng.”** Sai. Switch, VLAN, routing và vị trí capture giới hạn traffic quan sát được.
- **“Promiscuous mode cho phép xem mọi packet trên switch.”** Sai. Cần traffic được mirror hoặc một điểm capture trên đường đi.
- **“Filter TCP port dịch vụ là đủ để tìm mọi nguyên nhân timeout.”** Sai. ICMP, DNS, UDP/QUIC và traffic phụ trợ có thể quan trọng.
- **“Wireshark display filter `tcp.analysis.retransmission` chứng minh chắc chắn packet bị mất.”** Chưa đủ. Đây là phân tích heuristic dựa trên packet capture; cần kiểm tra sequence/ACK và capture completeness.
- **“Capture càng hẹp càng tốt.”** Sai. Filter quá hẹp có thể loại bỏ bằng chứng cần cho giả thuyết mới.

## 17. Tự kiểm tra

**Câu 1:** Điểm khác biệt quan trọng nhất giữa capture filter và display filter là gì?

**Trả lời:** Capture filter chọn packet được thu thập trước/trong lúc capture; display filter chọn packet được hiển thị sau khi capture. Capture filter có thể làm packet không được lưu, còn display filter chỉ ẩn packet khỏi chế độ xem.

**Câu 2:** Cú pháp nào lọc UDP port 53 trong tcpdump?

**Trả lời:** `udp port 53`. Đây là capture filter theo cú pháp BPF/libpcap.

**Câu 3:** Cú pháp Wireshark nào hiển thị UDP port 53?

**Trả lời:** `udp.port == 53`. Nếu muốn xem DNS đã được giải mã, có thể dùng `dns`.

**Câu 4:** Vì sao nên thêm ICMP/ICMPv6 khi điều tra timeout hoặc PMTU?

**Trả lời:** ICMP có thể mang thông báo Destination Unreachable, Fragmentation Needed hoặc Packet Too Big. Nếu capture filter loại bỏ ICMP, bằng chứng về lỗi đường truyền có thể bị mất.

**Câu 5:** Filter nào hiển thị TCP SYN nhưng chưa có ACK trong Wireshark?

**Trả lời:** `tcp.flags.syn == 1 && tcp.flags.ack == 0`.

**Câu 6:** Vì sao capture filter quá hẹp có thể cản trở điều tra?

**Trả lời:** Packet không khớp bị loại khỏi dữ liệu capture. Khi giả thuyết thay đổi, không thể dùng display filter để khôi phục packet đã không được lưu.

## Ghi nhớ

Capture filter BPF/libpcap quyết định packet nào được thu thập; display filter của Wireshark quyết định packet nào được hiển thị từ dữ liệu đã có. Capture filter hữu ích khi cần giới hạn traffic và dung lượng ngay từ đầu, nhưng filter quá hẹp sẽ loại bỏ bằng chứng vĩnh viễn khỏi file capture. Display filter phù hợp để thử nhiều giả thuyết, lọc theo field đã giải mã, TCP flags, stream và retransmission. Hãy chọn interface đúng, giữ cả hai chiều khi cần, cân nhắc IPv4/IPv6 cùng ICMP, VLAN và tunnel, rồi đối chiếu packet với log và metrics. Ghi lại filter, điểm capture và giới hạn của dữ liệu trước khi kết luận.

