# tcpdump: bắt theo host, port, TCP và UDP

Khi chẩn đoán mạng, cần biết packet nào thực sự đi qua máy, interface nào nhìn thấy packet đó, địa chỉ nguồn/đích là gì và packet thuộc giao thức nào. tcpdump là công cụ dòng lệnh phổ biến để bắt và xem packet bằng bộ lọc. Nó giúp thu hẹp lưu lượng theo host, port, TCP, UDP, subnet hoặc hướng truyền, rồi lưu dữ liệu vào file pcap để phân tích lại bằng Wireshark.

Một lệnh bắt packet tốt cần trả lời ba câu hỏi: **bắt ở đâu**, **bắt loại traffic nào** và **lưu kết quả như thế nào**. Bắt quá rộng có thể tạo file lớn và làm khó việc đọc; lọc quá hẹp có thể bỏ mất packet quan trọng như DNS, ICMP hoặc handshake. Vì vậy, hãy xác định giả thuyết trước, chọn interface đúng, bắt một khoảng thời gian có giới hạn và ghi lại điều kiện thử nghiệm.

Trong module NETWORK_PROTOCOL_TCP_UDP, bài học này tập trung vào cách dùng tcpdump để quan sát TCP và UDP. Sau bài học, bạn có thể liệt kê interface, chọn traffic theo host/port/protocol, kết hợp biểu thức Berkeley Packet Filter (BPF), lưu và đọc pcap, nhận diện giới hạn của capture trên host và xây dựng quy trình thu thập bằng chứng khi kết nối chậm, mất packet hoặc không có phản hồi.

## 1. tcpdump làm việc ở đâu trong quá trình mạng?

tcpdump dùng thư viện capture packet (thường là libpcap trên hệ thống Unix-like) để nhận bản sao packet từ interface hoặc điểm capture mà hệ điều hành cung cấp. Nó có thể hiển thị header và một phần payload, hoặc ghi packet ra file để phân tích sau.

~~~text
Ứng dụng
   |
   v
Socket / TCP / UDP
   |
   v
IP stack của hệ điều hành
   |
   v
Network interface / capture hook
   |
   +------> tcpdump + BPF filter ------> terminal
   |                         |
   |                         +--------> file .pcap
   |
   v
Mạng vật lý hoặc virtual network
~~~

Vị trí capture quyết định những gì tcpdump có thể nhìn thấy. Bắt trên interface vật lý thường cho thấy traffic mà host gửi/nhận qua interface đó. Bắt trên interface VPN có thể cho thấy packet bên trong tunnel trước hoặc sau decapsulation. Bắt trên loopback chỉ cho thấy traffic cục bộ qua loopback.

tcpdump không tự giải mã mọi giao thức ứng dụng. Nó cho biết header, chiều truyền, thời điểm, kích thước và dữ liệu có thể đọc được nếu không mã hóa. Với TLS hoặc VPN, payload có thể không đọc được; tuy vậy, địa chỉ, port, kích thước, cờ TCP, thời gian và một số metadata vẫn hữu ích.

## 2. Chọn interface cần bắt

Trước khi lọc host hay port, hãy xác định packet đi qua interface nào. Nếu chọn sai interface, lệnh có thể chạy bình thường nhưng không thu được traffic cần điều tra.

Trên Linux:

~~~bash
# Liệt kê interface mà libpcap có thể bắt
sudo tcpdump -D

# Xem interface, địa chỉ và trạng thái
ip address show

# Xem route đến đích để biết interface được chọn
ip route get 203.0.113.20
~~~

Trên macOS, có thể dùng tcpdump -D và ifconfig để xem interface. Trên Windows, tcpdump thường không phải công cụ mặc định; có thể dùng Wireshark/dumpcap với Npcap hoặc pktmon để thu packet. Cú pháp và tên interface phụ thuộc nền tảng.

Các interface thường gặp trên Linux:

| Interface | Ý nghĩa thường gặp |
|---|---|
| eth0, ens5, enp… | Ethernet hoặc interface mạng vật lý |
| wlan0, wlp… | Wi-Fi |
| lo | Loopback, traffic nội bộ máy |
| wg0 | Interface tunnel WireGuard nếu được cấu hình tên này |
| tun0, tap0 | Một số VPN hoặc tunnel |
| docker0, br-… | Bridge mạng container |
| any | Pseudo-interface bắt trên nhiều interface Linux |

Ví dụ:

~~~bash
# Bắt trên interface Ethernet cụ thể
sudo tcpdump -i eth0

# Bắt trên loopback
sudo tcpdump -i lo

# Bắt trên các interface được Linux gom qua any
sudo tcpdump -i any
~~~

Tùy chọn any tiện khi chưa rõ interface, nhưng có thể tạo bản ghi trùng hoặc khác cách hiển thị link-layer header so với bắt trên một interface cụ thể. Khi cần phân tích chính xác chiều vào/ra hoặc VLAN/Ethernet header, hãy ưu tiên interface xác định.

## 3. Cấu trúc lệnh cơ bản

Một lệnh tcpdump thường có dạng:

~~~bash
sudo tcpdump [options] [filter expression]
~~~

Ví dụ bắt TCP và UDP trên interface eth0:

~~~bash
sudo tcpdump -i eth0 'tcp or udp'
~~~

Filter expression là biểu thức BPF được dùng để chọn packet. Phần biểu thức thường đặt trong dấu nháy đơn để shell không diễn giải các ký tự hoặc từ khóa của filter.

Nếu không chỉ định filter, tcpdump có thể bắt mọi packet mà interface cung cấp. Điều đó hữu ích khi điều tra ban đầu trong thời gian ngắn, nhưng không nên để capture không giới hạn trên máy có lưu lượng lớn.

## 4. Lọc theo host

Từ khóa host lọc packet có địa chỉ nguồn hoặc đích khớp với host được chỉ định:

~~~bash
# Packet đi đến hoặc đi từ một host
sudo tcpdump -i eth0 'host 203.0.113.20'

# Chỉ packet có source là host đó
sudo tcpdump -i eth0 'src host 203.0.113.20'

# Chỉ packet có destination là host đó
sudo tcpdump -i eth0 'dst host 203.0.113.20'
~~~

Có thể lọc theo địa chỉ IPv4 hoặc IPv6:

~~~bash
sudo tcpdump -i eth0 'host 2001:db8::20'
~~~

Nếu đang điều tra kết nối giữa hai host, dùng toán tử and:

~~~bash
sudo tcpdump -i eth0 'host 192.0.2.10 and host 192.0.2.20'
~~~

Biểu thức trên chỉ giữ packet mà địa chỉ nguồn và đích đều thuộc hai host đã nêu. Nếu muốn thấy traffic của một trong hai host, dùng or:

~~~bash
sudo tcpdump -i eth0 'host 192.0.2.10 or host 192.0.2.20'
~~~

## 5. Lọc theo port và port range

Từ khóa port áp dụng cho port tầng transport mà BPF có thể đọc:

~~~bash
# TCP hoặc UDP có source/destination port 443
sudo tcpdump -i eth0 'port 443'

# Chỉ TCP port 443
sudo tcpdump -i eth0 'tcp port 443'

# Chỉ UDP port 53 (DNS thông thường)
sudo tcpdump -i eth0 'udp port 53'

# Source port 53000
sudo tcpdump -i eth0 'src port 53000'

# Destination port 53
sudo tcpdump -i eth0 'dst port 53'
~~~

Để lọc một dải port:

~~~bash
sudo tcpdump -i eth0 'tcp portrange 8000-8100'
~~~

Lưu ý: port chỉ có ý nghĩa khi packet chứa header transport phù hợp. Với fragment IP không chứa transport header, filter theo port có thể không khớp các fragment sau fragment đầu. Khi điều tra fragmentation, cần bắt thêm theo host/protocol hoặc filter IP fragment.

## 6. Lọc theo TCP và UDP

Từ khóa tcp và udp chọn packet theo giao thức transport:

~~~bash
# Chỉ TCP
sudo tcpdump -i eth0 'tcp'

# Chỉ UDP
sudo tcpdump -i eth0 'udp'

# Cả TCP lẫn UDP
sudo tcpdump -i eth0 'tcp or udp'

# TCP loại trừ port 22
sudo tcpdump -i eth0 'tcp and not port 22'
~~~

Có thể kết hợp protocol, host và port:

~~~bash
# TCP từ/đến một server web
sudo tcpdump -i eth0 'tcp and host 203.0.113.20 and port 443'

# UDP DNS đến hoặc đi từ một resolver
sudo tcpdump -i eth0 'udp and host 192.0.2.53 and port 53'

# TCP giữa hai máy, không giới hạn port
sudo tcpdump -i eth0 'tcp and host 192.0.2.10 and host 192.0.2.20'
~~~

Khi cần bắt thêm ICMP để xem lỗi PMTU hoặc unreachable, đừng chỉ lọc TCP/UDP:

~~~bash
sudo tcpdump -i eth0 '(tcp or udp or icmp or icmp6)'
~~~

## 7. Cú pháp BPF và cách kết hợp điều kiện

tcpdump dùng biểu thức BPF (Berkeley Packet Filter). Những từ khóa thường dùng:

| Từ khóa | Vai trò |
|---|---|
| host, src host, dst host | Lọc địa chỉ IP |
| net, src net, dst net | Lọc subnet |
| port, src port, dst port | Lọc port |
| portrange | Lọc khoảng port |
| tcp, udp, icmp, icmp6 | Lọc protocol |
| and, or, not | Kết hợp hoặc phủ định điều kiện |
| greater, less | Lọc theo độ dài packet |
| vlan | Lọc packet VLAN và điều chỉnh cách diễn giải offset phía sau |

Ví dụ lọc subnet:

~~~bash
sudo tcpdump -i eth0 'net 192.0.2.0/24 and tcp'
~~~

Ví dụ chỉ packet có kích thước lớn hơn 1200 byte:

~~~bash
sudo tcpdump -i eth0 'greater 1200'
~~~

Thứ tự ưu tiên và cách nhóm biểu thức có thể khiến filter dễ hiểu sai. Dùng ngoặc để thể hiện ý định:

~~~bash
# Host A hoặc host B, nhưng chỉ TCP port 443
sudo tcpdump -i eth0 'tcp and port 443 and (host 192.0.2.10 or host 192.0.2.20)'
~~~

Shell cũng có quy tắc riêng về dấu ngoặc và từ khóa. Đặt toàn bộ filter trong dấu nháy đơn giúp biểu thức được chuyển nguyên vẹn cho tcpdump.

## 8. Lọc các cờ TCP thường gặp

TCP header có các cờ như SYN, ACK, FIN, RST, PSH và URG. Có thể dùng các biểu thức BPF truy cập trường cờ để thu hẹp packet:

~~~bash
# TCP SYN (kể cả SYN-ACK)
sudo tcpdump -i eth0 'tcp[tcpflags] & tcp-syn != 0'

# SYN nhưng không có ACK: thường là SYN mở kết nối ban đầu
sudo tcpdump -i eth0 'tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn'

# TCP RST
sudo tcpdump -i eth0 'tcp[tcpflags] & tcp-rst != 0'

# TCP FIN
sudo tcpdump -i eth0 'tcp[tcpflags] & tcp-fin != 0'
~~~

Các filter truy cập offset TCP này phù hợp với TCP header thông thường mà BPF phân tích được. IPv4 options, IPv6 extension headers, fragment hoặc cách đóng gói đặc biệt có thể ảnh hưởng khả năng đọc trường tại offset dự kiến. Nếu filter cờ không thấy packet, hãy bắt rộng hơn theo host và TCP rồi kiểm tra lại.

Một số tình huống:

- Chỉ thấy SYN đi ra, không thấy SYN-ACK quay về: kiểm tra route, firewall, server listener và chiều về.
- Thấy SYN rồi RST: đích hoặc middlebox chủ động từ chối/reset kết nối.
- Thấy handshake hoàn tất rồi retransmission: điều tra loss, congestion, MTU hoặc endpoint.
- Thấy FIN: một phía đóng kết nối có trật tự.

Không nên suy luận nguyên nhân chỉ từ một cờ. Cần theo dõi cả hai chiều và sequence/acknowledgment number trong cùng flow.

## 9. Các tùy chọn hiển thị hữu ích

| Tùy chọn | Ý nghĩa |
|---|---|
| -i interface | Chọn interface |
| -D | Liệt kê interface capture |
| -n | Không phân giải địa chỉ IP thành hostname |
| -nn | Không phân giải cả hostname và port/service name |
| -v, -vv, -vvv | Tăng mức chi tiết hiển thị |
| -c N | Dừng sau N packet |
| -s N | Đặt snapshot length, số byte tối đa giữ từ mỗi packet |
| -s 0 | Yêu cầu giữ toàn bộ packet theo hỗ trợ của phiên bản |
| -w file.pcap | Ghi packet vào file |
| -r file.pcap | Đọc packet từ file đã lưu |
| -t | Bỏ timestamp trong output |
| -tttt | Hiển thị timestamp dễ đọc, gồm ngày giờ |
| -q | Output ngắn gọn hơn |

Ví dụ một capture có giới hạn:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -vv -c 200 'host 203.0.113.20 and (tcp or udp)'
~~~

Tùy chọn -nn đặc biệt hữu ích khi chẩn đoán vì tránh DNS/service lookup làm chậm output hoặc gây thêm traffic phân giải tên. Port sẽ được hiển thị bằng số, giúp tránh nhầm tên dịch vụ.

## 10. Lưu và đọc file pcap

Không phải lúc nào cũng nên phân tích trực tiếp trên terminal. Khi cần xem lại, chia sẻ với đồng nghiệp hoặc mở bằng Wireshark, hãy ghi file pcap:

~~~bash
# Bắt TCP/UDP giữa hai host, lưu đầy đủ packet
sudo tcpdump -i eth0 -nn -s 0 -w network-test.pcap 'host 192.0.2.10 and host 192.0.2.20 and (tcp or udp)'

# Đọc file đã lưu, không cần bắt live
tcpdump -nn -tttt -r network-test.pcap

# Đọc và chỉ hiển thị DNS qua UDP
tcpdump -nn -r network-test.pcap 'udp port 53'
~~~

File pcap có thể chứa payload nhạy cảm, token, cookie, địa chỉ nội bộ hoặc dữ liệu cá nhân. Chỉ bắt phạm vi cần thiết, lưu ở vị trí có quyền truy cập phù hợp và chia sẻ theo chính sách của tổ chức. Không gửi file capture rộng ra ngoài nhóm được phép.

### Snapshot length

Nếu snapshot length quá ngắn, tcpdump chỉ lưu phần đầu packet. Điều này giảm dung lượng nhưng có thể làm mất payload cần phân tích. Nếu đặt -s 0, tcpdump yêu cầu giữ toàn bộ packet; file có thể lớn hơn và chứa nhiều dữ liệu nhạy cảm hơn.

Để xem header và một phần đầu payload có thể dùng snapshot length vừa đủ. Để phân tích ứng dụng hoặc tái lắp stream, thường cần capture đủ packet và lưu ý rằng capture point có thể không thấy toàn bộ dữ liệu do offload hoặc filter.

## 11. Giới hạn dung lượng và xoay vòng file

Trên máy có traffic lớn, capture có thể tạo file rất nhanh. Dùng ring buffer để giới hạn dung lượng và giữ một số file gần nhất:

~~~bash
# Mỗi file tối đa khoảng 100 MB, giữ tối đa 5 file
sudo tcpdump -i eth0 -nn -s 0 -C 100 -W 5 -w /var/tmp/net-%02d.pcap 'tcp or udp'
~~~

Ý nghĩa:

- -C 100 yêu cầu chuyển sang file mới khi file hiện tại đạt khoảng 100 MB.
- -W 5 giới hạn số file trong vòng xoay; file cũ có thể bị ghi đè khi vòng xoay đầy.
- -w chỉ định tên gốc cho file capture.

Một số phiên bản hỗ trợ xoay file theo thời gian với -G. Kiểm tra man page của phiên bản tcpdump đang dùng trước khi kết hợp các tùy chọn xoay vòng, vì quy tắc đặt tên và tương tác giữa -C, -G, -W có thể khác.

Nếu cần bắt trong một khoảng ngắn, có thể dùng -c để tự dừng sau số packet xác định. Khi kết thúc capture thủ công, Ctrl+C thường khiến tcpdump in thống kê số packet captured, received by filter và dropped by kernel nếu nền tảng cung cấp.

## 12. Bắt theo hướng vào/ra

Trên một số nền tảng/libpcap, tùy chọn -Q có thể lọc hướng packet:

~~~bash
# Chỉ packet đi vào interface
sudo tcpdump -i eth0 -Q in 'tcp port 443'

# Chỉ packet đi ra interface
sudo tcpdump -i eth0 -Q out 'tcp port 443'
~~~

Hỗ trợ -Q và các giá trị in/out/inout phụ thuộc hệ điều hành, driver và libpcap. Nếu không được hỗ trợ, bắt cả hai chiều rồi dựa vào source/destination để phân loại.

Hãy phân biệt hướng packet với source/destination port. Một packet có source port 443 có thể là response từ server; packet có destination port 443 thường là request đến server. Nhưng port 443 không tự chứng minh traffic là HTTPS, vì ứng dụng có thể dùng port tùy ý.

## 13. Ví dụ thực tế: kiểm tra TCP handshake

Giả sử client 192.0.2.10 kết nối đến server 192.0.2.20 port 443:

~~~bash
sudo tcpdump -i eth0 -nn -tttt 'host 192.0.2.10 and host 192.0.2.20 and tcp port 443'
~~~

Một handshake thành công thường có:

~~~text
Client                         Server
  |                               |
  |----------- SYN -------------->|
  |<-------- SYN, ACK -------------|
  |----------- ACK -------------->|
  |                               |
  |       TCP established         |
~~~

Đọc kết quả:

- SYN: client bắt đầu mở kết nối.
- SYN, ACK: server nhận SYN và phản hồi.
- ACK: client xác nhận SYN-ACK; handshake hoàn tất.
- RST: kết nối bị reset hoặc từ chối.
- Retransmission SYN: client gửi lại vì chưa nhận phản hồi phù hợp.

Nếu chỉ thấy SYN đi ra mà không thấy SYN-ACK, capture ở client chưa đủ để kết luận server không nhận SYN. Packet có thể bị mất trên đường, firewall drop, route sai hoặc server phản hồi qua đường khác. Bắt thêm ở server hoặc firewall sẽ khoanh vùng được vị trí mất.

## 14. Ví dụ thực tế: kiểm tra UDP DNS

Để xem truy vấn DNS UDP đến resolver:

~~~bash
sudo tcpdump -i eth0 -nn -vv 'udp port 53'
~~~

Có thể thu hẹp theo resolver:

~~~bash
sudo tcpdump -i eth0 -nn 'dst host 192.0.2.53 and udp dst port 53'
~~~

Một truy vấn UDP DNS thường có request từ client đến port 53 và response từ resolver về port tạm của client. Nếu thấy request nhưng không thấy response:

- Xác nhận packet có rời interface đúng.
- Kiểm tra route và firewall.
- Bắt ở resolver để biết request có đến không.
- Kiểm tra resolver có phản hồi qua TCP, IP khác hoặc interface khác không.
- Kiểm tra packet bị truncate hoặc DNS response lớn dẫn đến fallback TCP.

DNS có thể dùng TCP port 53, vì vậy filter chỉ udp port 53 không cho thấy toàn bộ DNS traffic. Để bắt cả hai:

~~~bash
sudo tcpdump -i eth0 -nn 'port 53'
~~~

## 15. Ví dụ thực tế: chỉ bắt một UDP service

Giả sử ứng dụng telemetry dùng UDP port 9000 giữa client 192.0.2.10 và server 192.0.2.20:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -s 0 'udp and host 192.0.2.10 and host 192.0.2.20 and port 9000'
~~~

Để lưu lại một phiên thử nghiệm:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -c 500 -w telemetry.pcap 'udp and host 192.0.2.10 and host 192.0.2.20 and port 9000'
~~~

Khi phân tích, so sánh số datagram gửi và nhận ở hai đầu, kích thước UDP Length, timestamp và khoảng cách giữa các packet. UDP không có ACK mặc định, nên việc không thấy response không tự chứng minh packet bị mất; ứng dụng có thể không được thiết kế để phản hồi.

## 16. Kết hợp capture với Wireshark

tcpdump phù hợp để bắt nhanh trên server, router Linux hoặc container host. Wireshark thuận tiện để xem flow, decode protocol, theo dõi TCP stream và lọc tương tác.

Quy trình thường dùng:

1. Bắt đúng interface và đúng host/port bằng tcpdump.
2. Ghi file pcap với snapshot length đủ dùng.
3. Mở file trong Wireshark.
4. Dùng display filter để phân tích handshake, retransmission, DNS hoặc UDP flow.
5. So sánh capture hai đầu nếu cần xác định vị trí packet bị mất.

BPF capture filter và Wireshark display filter là hai ngôn ngữ khác nhau. Ví dụ:

| Mục đích | tcpdump capture filter | Wireshark display filter |
|---|---|---|
| TCP port 443 | tcp port 443 | tcp.port == 443 |
| UDP port 53 | udp port 53 | udp.port == 53 |
| Host cụ thể | host 192.0.2.10 | ip.addr == 192.0.2.10 |
| TCP retransmission | Không có cú pháp BPF tổng quát tương đương phân tích này | tcp.analysis.retransmission |

Capture filter quyết định packet nào được lưu. Display filter chỉ ẩn/hiện packet trong giao diện phân tích; nó không thay đổi file pcap đã bắt.

## 17. Bắt packet trong môi trường NAT, container và VPN

Một host có thể có nhiều điểm quan sát:

- Interface vật lý trước khi packet rời máy.
- Interface bridge hoặc veth của container.
- Interface tunnel trước encapsulation.
- Interface vật lý mang outer packet sau encapsulation.
- Interface phía sau NAT hoặc firewall.

Một packet có thể có địa chỉ hoặc port khác nhau trước và sau NAT. Nếu bắt ở phía trong NAT, thấy private source address; ở phía ngoài có thể thấy public translated address và port. Cần ghi rõ điểm capture khi so sánh hai file.

Với Docker/Kubernetes, bắt trên host bridge có thể thấy traffic container đi qua bridge, còn bắt trong network namespace chỉ thấy góc nhìn của namespace đó. Chọn đúng namespace và interface trước khi kết luận packet không tồn tại.

Với VPN, bắt trên tunnel interface để xem inner traffic và interface vật lý để xem outer encrypted traffic. Payload mã hóa không thể đọc như packet bên trong, nhưng có thể so sánh kích thước, thời gian và địa chỉ tunnel peer.

## 18. Capture drop và giới hạn khi bắt

tcpdump có thể báo packet dropped by kernel khi tốc độ packet vượt khả năng capture hoặc buffer. Một file capture thiếu packet không nhất thiết phản ánh mạng đã làm mất packet; packet có thể bị mất ngay tại điểm thu thập.

Khi capture drop:

- Thu hẹp filter theo host/port/protocol.
- Giảm thời gian capture và tránh bắt toàn bộ payload nếu không cần.
- Dùng buffer capture lớn hơn nếu nền tảng hỗ trợ.
- Ghi file trực tiếp thay vì in quá nhiều packet ra terminal.
- Bắt trên interface cụ thể thay vì any nếu phù hợp.
- Kiểm tra CPU, disk I/O và tốc độ packet.
- Dùng capture point gần nguồn hoặc thiết bị chuyên dụng nếu cần độ chính xác cao.

Ngoài ra, NIC offload có thể làm packet capture trên host trông khác packet thực sự trên dây:

- TSO/GSO có thể khiến host capture thấy một buffer TCP lớn trước khi NIC chia segment.
- GRO/LRO có thể gộp nhiều segment nhận thành một buffer lớn.
- Checksum offload có thể làm tcpdump báo checksum chưa hoàn chỉnh ở packet outbound vì NIC sẽ tính checksum sau đó.

Khi thấy packet lớn hơn MTU hoặc checksum sai trong capture trên host, đừng kết luận ngay rằng mạng đã truyền packet sai. Hãy kiểm tra offload và nếu cần so sánh với capture ở switch mirror port hoặc đầu nhận.

## 19. Quy trình chẩn đoán mạng bằng tcpdump

Một quy trình thực tế có thể đi theo thứ tự:

1. **Xác định giả thuyết:** lỗi xảy ra với TCP handshake, TCP data, UDP request/response hay packet lớn.
2. **Chọn điểm capture:** interface vật lý, loopback, tunnel, bridge hoặc hai đầu kết nối.
3. **Liệt kê interface và route:** dùng tcpdump -D, ip address và ip route get trên Linux.
4. **Bắt hẹp theo host/port:** thêm TCP/UDP và hướng nếu được hỗ trợ.
5. **Giới hạn capture:** dùng -c, -s phù hợp hoặc ring buffer.
6. **Lưu pcap:** dùng -w để có thể xem lại và chia sẻ an toàn.
7. **Đọc hai chiều:** so sánh request/response, SYN/SYN-ACK, sequence, ACK, retransmission và thời gian.
8. **Bắt ở đầu còn lại:** xác định packet đã rời nguồn nhưng có đến đích không.
9. **Kiểm tra middlebox:** so sánh địa chỉ/port trước và sau NAT, tunnel hoặc firewall.
10. **Kết luận theo bằng chứng:** phân biệt packet không được gửi, bị mất trên đường, bị drop tại capture point hay được nhận nhưng ứng dụng không xử lý.

### Checklist trước khi kết thúc capture

- Đã ghi lại interface và filter sử dụng.
- Đã ghi thời gian bắt đầu/kết thúc và thao tác tái hiện lỗi.
- Đã lưu file pcap và xác nhận file không rỗng.
- Đã kiểm tra thống kê packet dropped.
- Đã ghi địa chỉ, port, protocol và điểm capture.
- Đã lưu ý liệu offload có thể ảnh hưởng cách hiển thị.
- Đã bảo vệ file capture vì payload có thể chứa dữ liệu nhạy cảm.

## 20. Những nhầm lẫn thường gặp

- **tcpdump không tự bắt mọi traffic của máy ở mọi interface.** Phải chọn đúng interface hoặc dùng any khi phù hợp.
- **host lọc cả source và destination.** Dùng src host hoặc dst host nếu cần một chiều địa chỉ.
- **port 443 không tự chứng minh traffic là HTTPS.** Nó chỉ là số port trong header transport.
- **udp port 53 không bắt toàn bộ DNS.** DNS cũng có thể dùng TCP.
- **Capture filter khác display filter.** BPF quyết định packet được thu; Wireshark filter quyết định packet được hiển thị.
- **Không thấy packet trong capture không chứng minh packet chưa đến host.** Capture có thể ở sai interface hoặc bị drop.
- **tcpdump trên host có thể thấy packet trước/sau offload.** Kích thước và checksum có thể khác packet trên dây.
- **Một capture ở một đầu không đủ để định vị mọi packet loss.** So sánh hai đầu hoặc nhiều điểm trên đường.
- **UDP không có ACK mặc định.** Không thấy response chỉ là không quan sát thấy response trong phạm vi capture.
- **File pcap có thể chứa dữ liệu nhạy cảm.** Giới hạn phạm vi, quyền truy cập và thời gian lưu.

## Tự kiểm tra

1. Muốn bắt TCP port 443 giữa hai host cụ thể, hãy viết một filter tcpdump phù hợp.
2. Khác biệt giữa host, src host và dst host là gì?
3. Vì sao filter udp port 53 có thể bỏ sót một phần DNS traffic?
4. Tùy chọn -nn giúp ích gì khi chẩn đoán?
5. Khác biệt giữa capture filter BPF và Wireshark display filter là gì?
6. Nếu tcpdump báo dropped by kernel, điều đó có chứng minh mạng đã làm mất packet không?
7. Vì sao packet capture trên host có thể hiển thị TCP packet lớn hơn MTU hoặc checksum outbound chưa đúng?
8. Khi chẩn đoán VPN, vì sao nên bắt ở cả tunnel interface và interface vật lý?

**Gợi ý trả lời:** (1) Ví dụ: tcpdump -i eth0 -nn 'tcp and port 443 and host 192.0.2.10 and host 192.0.2.20'. (2) host khớp source hoặc destination; src host chỉ khớp địa chỉ nguồn; dst host chỉ khớp địa chỉ đích. (3) DNS có thể chuyển sang TCP port 53, chẳng hạn khi response lớn hoặc cần fallback. (4) Nó tránh phân giải hostname và service name, giúp output nhanh và port luôn là số. (5) BPF lọc packet lúc capture; display filter chỉ lọc cách hiển thị packet đã có. (6) Không; packet có thể bị drop trong capture buffer của kernel, độc lập với packet loss trên mạng. (7) TSO/GSO/GRO/LRO và checksum offload có thể làm capture ở host thấy buffer trước/sau xử lý của NIC. (8) Tunnel interface cho thấy inner packet; interface vật lý cho thấy outer packet sau encapsulation, giúp đối chiếu overhead, fragment và ICMP PMTU.
