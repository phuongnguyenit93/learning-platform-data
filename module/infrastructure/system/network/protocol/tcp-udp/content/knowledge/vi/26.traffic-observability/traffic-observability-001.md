# Xác định giao diện, hướng bắt và vị trí quan sát

Packet capture chỉ hữu ích khi thu được đúng lưu lượng tại đúng nơi. Một máy có thể có nhiều giao diện mạng: card Ethernet, Wi-Fi, loopback, bridge, VLAN, tunnel VPN, virtual Ethernet trong container hoặc giao diện của máy ảo. Chọn nhầm interface có thể khiến capture trống, chỉ thấy một chiều hoặc bỏ lỡ đoạn đường nơi packet bị thay đổi hay bị loại bỏ.

Ngoài interface, người phân tích phải xác định **hướng bắt** và **vị trí quan sát**. Hướng in/out thường được định nghĩa tương đối với interface đang capture, không đồng nghĩa client-to-server hay server-to-client. Vị trí capture cũng quyết định packet đang được quan sát trước hay sau NAT, firewall, load balancer, proxy hoặc tunnel.

Bài học này xây dựng một quy trình chọn interface, lọc chiều lưu lượng và đặt điểm capture để chẩn đoán TCP/UDP. Nội dung áp dụng cho tcpdump, Wireshark và các công cụ hệ điều hành, đồng thời giải thích những khác biệt thường gặp giữa capture trên host và capture ngoài đường truyền.

## 1. Ba câu hỏi trước khi bắt packet

Trước khi mở tcpdump hoặc Wireshark, hãy trả lời:

1. **Packet đi qua interface nào?** Interface vật lý, loopback, bridge, tunnel hay interface trong network namespace?
2. **Cần xem chiều nào?** Packet đi vào interface, đi ra interface hay cả hai chiều?
3. **Cần quan sát ở đoạn nào của đường đi?** Trước NAT, sau NAT, trước firewall, sau firewall, tại client, tại server hay trên một cổng mirror?

Ba câu hỏi này gắn với ba khái niệm khác nhau:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Interface | Capture trên thiết bị mạng nào? | eth0, wlan0, lo, tun0, veth |
| Direction | Packet đang đi vào hay ra khỏi interface? | in, out, inout |
| Observation point | Capture ở đâu trong topology? | Client, server, firewall, switch SPAN, TAP |

Một capture có thể đúng interface nhưng sai vị trí. Ví dụ, capture ở client thấy request đi ra, nhưng điều đó chưa chứng minh packet đã đến server. Tương tự, capture ở server thấy request đến nhưng chưa chứng minh ứng dụng đã đọc hoặc xử lý nó.

## 2. Hiểu interface trên một host

Một host có thể có nhiều interface hoạt động cùng lúc. Tên và vai trò tùy hệ điều hành, driver và cấu hình mạng.

| Nhóm interface | Ví dụ tên | Vai trò |
|---|---|---|
| Ethernet vật lý | eth0, enp3s0, Ethernet | Kết nối mạng có dây |
| Wi-Fi | wlan0, wlp2s0, Wi-Fi | Kết nối mạng không dây |
| Loopback | lo, Loopback Pseudo-Interface | Lưu lượng quay lại chính host |
| VLAN | eth0.100, vlan100 | Interface gắn thẻ VLAN |
| Bridge | br0, docker0, virbr0 | Chuyển tiếp giữa các interface ảo |
| Virtual Ethernet | vethXXXX | Kết nối giữa network namespace/container và host |
| Tunnel/VPN | tun0, tap0, wg0 | Lưu lượng qua tunnel hoặc VPN |
| Bond/team | bond0, team0 | Nhóm nhiều interface vật lý |
| Virtual machine | vEthernet, vmnet | Kết nối qua hypervisor hoặc virtual switch |

Tên interface không đảm bảo cho biết đường đi thực tế. Ví dụ, một container có thể gửi packet qua eth0 bên trong namespace, sau đó packet đi qua veth ở host, bridge và interface vật lý. Muốn xem header trước NAT hoặc sau NAT, phải chọn đúng điểm trên chuỗi này.

### Liệt kê interface trên Linux

~~~bash
ip -br link
ip -br addr
tcpdump -D
~~~

- ip -br link hiển thị tên và trạng thái link.
- ip -br addr hiển thị địa chỉ IP gắn với interface.
- tcpdump -D liệt kê các interface mà libpcap có thể dùng để capture.

Kiểm tra interface có trạng thái UP không, có địa chỉ phù hợp không và có phải interface được route sử dụng không. Interface tồn tại nhưng DOWN hoặc không nằm trên đường đi sẽ không cho kết quả như mong đợi.

### Xác định interface theo route

Trên Linux, dùng route lookup cho địa chỉ đích:

~~~bash
ip route get 198.51.100.20
~~~

Địa chỉ 198.51.100.20 thuộc dải dành cho tài liệu; thay bằng IP đích trong môi trường cần chẩn đoán. Kết quả thường cho biết route, interface egress và địa chỉ nguồn mà kernel dự định dùng.

Route lookup hữu ích để chọn interface đi ra, nhưng không trả lời mọi câu hỏi:

- Packet trả về có thể đi theo route khác do định tuyến bất đối xứng.
- Policy routing, mark, VRF hoặc network namespace có thể làm kết quả khác.
- NAT hoặc proxy có thể thay đổi endpoint ở chặng kế tiếp.
- Một interface bridge hoặc tunnel có thể nằm giữa socket và NIC vật lý.

### Trên Windows

Có thể liệt kê adapter và địa chỉ:

~~~powershell
Get-NetAdapter
Get-NetIPConfiguration
Get-NetRoute
route print
~~~

Trong Wireshark, tên adapter có thể khác tên hiển thị trong ứng dụng cấu hình Windows. Npcap cung cấp các interface capture; với loopback, thường có adapter Npcap Loopback Adapter nếu đã cài và được hỗ trợ.

### Trên macOS

~~~bash
ifconfig -l
ifconfig
route -n get 198.51.100.20
tcpdump -D
~~~

Tên interface và quyền capture tùy phiên bản macOS. Dùng route lookup để tìm interface được chọn cho địa chỉ đích, rồi xác nhận bằng capture thử ngắn.

## 3. Chọn interface vật lý hay interface ảo

Giả sử ứng dụng chạy trong container:

~~~text
Ứng dụng trong container
          |
       eth0
          |
        veth
          |
       bridge
          |
       NAT / routing
          |
     NIC vật lý host
          |
        Mạng
~~~

Capture ở mỗi vị trí có thể cho góc nhìn khác:

- **eth0 trong container:** thấy packet ở namespace của container, trước hoặc sau một số bước xử lý host tùy kiến trúc.
- **veth phía host:** thấy traffic đi qua cặp virtual Ethernet.
- **bridge:** thấy traffic được bridge chuyển tiếp; packet có thể xuất hiện trên nhiều interface liên quan.
- **NIC vật lý:** thấy traffic tại interface host kết nối mạng bên ngoài.
- **interface tunnel:** thấy lưu lượng ở phía tunnel; payload có thể là packet đã được đóng gói hoặc packet sau khi giải mã tùy điểm capture.

Nếu ứng dụng trong container không thấy kết nối, capture trên NIC vật lý có thể chứng minh packet đã đến host nhưng không cho biết packet có được chuyển đến namespace đúng hay không. Hãy capture thêm tại veth hoặc trong namespace để khoanh vùng.

### Network namespace trên Linux

Mỗi network namespace có thể có interface, địa chỉ, route và firewall riêng. Lệnh chạy trên host mặc định không nhất thiết thấy đầy đủ socket hoặc interface của namespace khác.

Liệt kê namespace:

~~~bash
ip netns list
~~~

Nếu biết PID của tiến trình trong namespace, có thể chạy lệnh mạng trong namespace đó bằng công cụ phù hợp:

~~~bash
sudo nsenter -t <PID> -n ip -br addr
sudo nsenter -t <PID> -n tcpdump -D
~~~

Thay <PID> bằng PID của tiến trình thuộc namespace cần quan sát. Cần quyền phù hợp. Không giả định mọi container đều được đăng ký tên trong ip netns list; một số runtime quản lý namespace bằng handle gắn với tiến trình.

## 4. Interface any: tiện lợi nhưng không phải lúc nào cũng tốt nhất

Trên Linux, tcpdump thường hỗ trợ interface đặc biệt any:

~~~bash
sudo tcpdump -nn -i any
~~~

any cho phép quan sát packet trên nhiều interface trong network namespace hiện tại. Nó hữu ích khi chưa biết chính xác packet đi qua interface nào hoặc cần theo dõi nhiều interface cùng lúc.

Tuy nhiên, any có các giới hạn:

- Không tương đương capture trên một NIC vật lý cụ thể.
- Có thể quan sát cùng một packet tại nhiều interface trong đường bridge/routing.
- Link-layer header có thể dùng định dạng Linux cooked capture thay vì Ethernet header thông thường.
- Không phải mọi metadata riêng của interface đều được giữ như khi capture riêng từng NIC.
- Không nhất thiết nhìn thấy traffic thuộc network namespace khác.

Khi cần phân tích Ethernet MAC, VLAN tag hoặc hướng ở một interface cụ thể, capture trực tiếp trên interface đó thường dễ diễn giải hơn.

Không cộng packet từ nhiều interface của any như thể tất cả đều là packet riêng biệt. Hãy so sánh tuple, sequence number, timestamp và interface metadata để nhận ra bản sao quan sát tại nhiều điểm.

## 5. Hướng bắt: in, out và inout

Một số công cụ cho phép giới hạn hướng packet tương đối với interface:

- **In:** packet đi vào interface từ phía mạng hoặc thiết bị kết nối.
- **Out:** packet được host gửi ra qua interface.
- **Inout:** cả hai hướng.

Trên các nền tảng/libpcap hỗ trợ, tcpdump có thể dùng:

~~~bash
sudo tcpdump -nn -i eth0 -Q in
sudo tcpdump -nn -i eth0 -Q out
sudo tcpdump -nn -i eth0 -Q inout
~~~

Tùy phiên bản tcpdump, libpcap, driver và hệ điều hành, tùy chọn -Q có thể không được hỗ trợ hoặc không hoạt động trên mọi loại interface. Nếu lệnh báo không hỗ trợ, bỏ tùy chọn này và lọc theo địa chỉ/port hoặc dùng công cụ capture của nền tảng.

### In/out không đồng nghĩa client/server

Giả sử server có IP 10.0.0.20 và client có IP 10.0.0.10:

| Packet | Tại interface của server | Tại interface của client |
|---|---|---|
| Client gửi request đến server | In | Out |
| Server gửi response đến client | Out | In |

Tại interface của firewall nằm giữa hai máy, hướng in/out lại phụ thuộc interface cụ thể mà packet đi qua. Cùng một packet có thể là out trên interface phía client-facing và in trên interface phía server-facing.

Do đó, khi viết báo cáo, ghi rõ hướng là hướng tương đối với interface nào. Tránh chỉ ghi “đã bắt chiều inbound” mà không nói inbound của máy hoặc interface nào.

### Lọc theo source và destination

Khi không dùng được capture direction, có thể lọc theo địa chỉ:

~~~bash
sudo tcpdump -nn -i eth0 'src host 10.0.0.10'
sudo tcpdump -nn -i eth0 'dst host 10.0.0.10'
sudo tcpdump -nn -i eth0 'host 10.0.0.10'
~~~

Các filter trên chọn packet có source, destination hoặc một trong hai địa chỉ tương ứng. Chúng không thay thế hướng interface: packet có source IP của client vẫn có thể được quan sát tại nhiều điểm và sau NAT source IP có thể đã đổi.

## 6. Xác định vị trí capture trên đường đi

Một luồng TCP/UDP có thể đi qua nhiều thiết bị trước khi tới ứng dụng đích:

~~~text
Client
  |
  |  (A) capture phía client
  v
Switch / Router
  |
  v
Firewall / NAT
  |
  v
Load balancer / Proxy
  |
  v
Server NIC
  |
  |  (B) capture phía server
  v
Kernel socket
  |
  v
Ứng dụng
~~~

Mỗi điểm trả lời một câu hỏi khác nhau:

| Vị trí | Có thể xác minh | Không thể tự chứng minh |
|---|---|---|
| Client egress | Host đã phát packet ra interface capture | Packet đã đến server |
| Router/firewall ingress | Packet đã đến interface thiết bị | Packet đã được forward thành công |
| Router/firewall egress | Packet rời interface đó | Packet đã đến interface kế tiếp |
| Load balancer frontend | Client-side connection hoặc request đã đến frontend | Backend đã nhận request |
| Load balancer backend | Traffic được gửi về backend | Ứng dụng backend đã xử lý |
| Server NIC ingress | Packet đã đến interface server | Process đã đọc payload |
| Server socket/application log | Socket hoặc ứng dụng đã nhận/xử lý theo mức log | Packet đã đi qua mọi chặng khác ra sao |

Nếu nghi ngờ firewall drop packet, capture ở phía vào và phía ra của firewall sẽ hữu ích hơn chỉ capture tại client. Nếu nghi ngờ server không đọc socket, kết hợp capture server NIC với socket queue và log ứng dụng.

## 7. NAT và proxy làm thay đổi góc nhìn

NAT có thể thay đổi địa chỉ IP hoặc port. Một packet được quan sát trước NAT có tuple khác packet sau NAT:

~~~text
Trước NAT:
10.1.0.15:51500 -> 203.0.113.20:443

Sau source NAT:
198.51.100.5:62001 -> 203.0.113.20:443
~~~

Các địa chỉ trong ví dụ thuộc dải dành cho tài liệu. Khi đối chiếu capture hai phía NAT, không tìm đúng nguyên tuple ở cả hai điểm. Hãy ghép theo thời gian, protocol, destination, port mapping và trạng thái NAT.

Proxy lớp ứng dụng có thể kết thúc một TCP connection rồi tạo một connection khác đến backend. Khi đó:

- Client-to-proxy và proxy-to-server là hai TCP connection độc lập.
- Sequence number, source port và congestion state khác nhau.
- TLS có thể kết thúc ở proxy rồi tạo TLS mới đến backend, hoặc chỉ mã hóa một chặng.
- Một request có thể được proxy buffer hoặc retry trước khi chuyển đến backend.

Nếu chỉ capture tại client và backend, có thể khó thấy điểm proxy từ chối hoặc trì hoãn request. Capture ở cả hai phía proxy cùng log request ID sẽ giúp xác định chặng bị chậm.

## 8. Định tuyến bất đối xứng và capture một chiều

Không phải lúc nào request và response cũng đi cùng một đường. Mạng có thể dùng:

- Nhiều default route hoặc policy routing.
- ECMP hoặc load balancing theo flow.
- Hai router biên khác nhau cho hai chiều.
- Firewall stateful đặt trên một nhánh nhưng response đi nhánh khác.
- VPN chỉ áp dụng cho một số prefix hoặc chiều.

Khi route bất đối xứng, capture tại một router có thể thấy request nhưng không thấy response. Điều này không nhất thiết có nghĩa response không tồn tại; nó có thể đi qua router/interface khác.

### Quy trình kiểm tra

1. Ghi source/destination IP và port ở hai endpoint.
2. Kiểm tra route đi từ client đến server và route về.
3. Capture đồng thời ở hai đầu nếu có thể.
4. Ghi timestamp đồng bộ để ghép packet.
5. Kiểm tra firewall state, NAT mapping và policy routing.
6. Nếu cần, đặt capture tại các router hoặc switch trên cả hai nhánh.

Không kết luận mất packet chỉ vì một capture point không thấy chiều còn lại. Trước tiên phải chứng minh packet đó dự kiến đi qua interface đang quan sát.

## 9. Capture filter và display filter

Hai loại filter thường bị nhầm:

- **Capture filter:** lọc trước khi packet được lưu vào file hoặc đưa vào bộ phân tích. tcpdump sử dụng cú pháp BPF/libpcap.
- **Display filter:** lọc các packet đã được capture để hiển thị trong Wireshark. Cú pháp riêng của Wireshark.

Capture filter hẹp giúp giảm lượng dữ liệu, CPU và dung lượng file, nhưng nếu chọn sai thì packet cần phân tích sẽ không được lưu. Display filter linh hoạt hơn vì có thể đổi sau khi capture.

### Ví dụ capture filter cho tcpdump

~~~bash
# Chỉ lấy TCP đến hoặc đi từ một host
sudo tcpdump -nn -i eth0 'host 10.0.0.20 and tcp'

# Chỉ lấy UDP port 9000
sudo tcpdump -nn -i eth0 'udp port 9000'

# Chỉ lấy traffic giữa hai subnet
sudo tcpdump -nn -i eth0 'net 10.0.0.0/24 and net 192.0.2.0/24'

# Loại bỏ SSH khỏi capture
sudo tcpdump -nn -i eth0 'not tcp port 22'
~~~

### Ví dụ display filter trong Wireshark

~~~text
ip.addr == 10.0.0.20 && tcp
udp.port == 9000
ip.src == 10.0.0.10
ip.dst == 10.0.0.20
tcp.flags.syn == 1 && tcp.flags.ack == 0
~~~

Không dùng cú pháp display filter của Wireshark làm capture filter tcpdump. Ví dụ, dấu == và tên field của Wireshark không phải cú pháp BPF tương đương.

### Cẩn thận với VLAN

Khi capture Ethernet có VLAN tag, header có thêm thông tin VLAN. Capture filter cần hiểu cấu trúc VLAN; BPF cung cấp từ khóa vlan để dịch offset khi cần. Nếu filter tự viết dựa trên offset cố định mà không tính VLAN, có thể lọc sai packet.

Ví dụ:

~~~bash
sudo tcpdump -nn -i eth0 'vlan 100 and tcp port 443'
~~~

Hãy xác nhận NIC hoặc switch có giữ VLAN tag tại điểm capture. Một số cấu hình offload hoặc capture point có thể làm tag không xuất hiện như mong đợi.

## 10. Chọn promiscuous mode và monitor mode

Hai chế độ này có ý nghĩa khác nhau:

- **Promiscuous mode:** yêu cầu interface Ethernet nhận các frame mà phần cứng chuyển đến host dù MAC đích không phải MAC của interface. Trên mạng switch hiện đại, điều này không tự cho phép nhìn thấy unicast traffic giữa hai máy khác; switch thường chỉ chuyển frame đến cổng đích.
- **Wi-Fi monitor mode:** cho phép adapter Wi-Fi quan sát frame 802.11 trên kênh radio theo khả năng của chipset/driver, thay vì chỉ traffic đã được giao cho host như station thông thường.

Để quan sát traffic của nhiều máy trên mạng switch, thường cần cấu hình SPAN/mirror port hoặc dùng network TAP phù hợp. Chỉ bật promiscuous mode trên laptop không khiến switch gửi toàn bộ traffic của VLAN đến laptop đó.

Monitor mode có thể làm interface rời trạng thái kết nối Wi-Fi thông thường hoặc giới hạn kênh/băng tần. Không phải adapter nào cũng hỗ trợ đầy đủ. Khi cần chẩn đoán ứng dụng Wi-Fi, capture trên interface station thường đủ; khi cần xem management/control/data frame 802.11, mới cân nhắc monitor mode.

## 11. Chọn điểm capture: host hay TAP/SPAN?

Capture trên host thuận tiện vì thấy packet gần socket và có thể ghép với process, nhưng nó có thể bị ảnh hưởng bởi kernel, driver và offload. Capture ngoài đường truyền qua TAP hoặc SPAN thường cho góc nhìn gần với frame trên link hơn, nhưng cần quyền truy cập switch/cabling và không tự biết ứng dụng đã xử lý dữ liệu hay chưa.

| Phương pháp | Ưu điểm | Giới hạn |
|---|---|---|
| tcpdump trên host | Dễ triển khai, ghép với socket và process | Bị ảnh hưởng bởi offload, namespace và điểm hook của OS |
| Wireshark trên endpoint | Phân tích giao thức trực quan, decode nhiều protocol | Cần chọn đúng adapter; capture có thể tốn CPU/memory |
| SPAN/mirror port | Quan sát traffic qua một hoặc nhiều switch port/VLAN được cấu hình | Có thể drop khi mirror vượt năng lực cổng đích; phụ thuộc cấu hình switch |
| Network TAP | Sao chép traffic trên link, ít phụ thuộc host endpoint | Cần thiết bị/vị trí lắp đặt và quyền truy cập vật lý |
| Capture trên firewall/router | Thấy packet trước/sau một điểm routing hoặc filtering | Phải hiểu interface, NAT, policy và hardware acceleration |

Nếu dùng SPAN, kiểm tra cấu hình source port/VLAN, direction rx/tx/both và tốc độ destination port. Nếu nhiều cổng nguồn có tổng lưu lượng lớn hơn cổng mirror, switch có thể drop packet mirror dù traffic production vẫn hoạt động.

## 12. Offload có thể làm capture trên host khác với wire

NIC và kernel có thể tối ưu việc gửi/nhận packet:

- **TSO/GSO:** cho phép stack xử lý một khối dữ liệu lớn rồi NIC hoặc tầng dưới chia thành segment phù hợp.
- **GRO/LRO:** gộp nhiều packet nhận thành khối lớn hơn để giảm chi phí xử lý.
- **Checksum offload:** NIC tính hoặc kiểm tra checksum thay cho CPU.

Vì vậy, capture trên host gửi có thể hiển thị một packet TCP lớn hơn MTU hoặc báo checksum chưa đúng trước khi NIC hoàn tất checksum. Capture trên host nhận có thể thấy packet đã được gộp. Đây có thể là hiệu ứng offload, không nhất thiết là packet sai trên dây.

Khi cần xác minh kích thước frame thực tế hoặc checksum trên link, dùng capture ở TAP/SPAN hoặc điểm quan sát phù hợp. Chỉ tắt offload trong môi trường thử nghiệm có kiểm soát, vì việc tắt có thể ảnh hưởng hiệu năng và làm thay đổi hành vi đang điều tra.

## 13. Lệnh capture thực tế với tcpdump

### Liệt kê interface rồi capture thử

~~~bash
sudo tcpdump -D
sudo tcpdump -nn -i eth0 -c 20
~~~

Thay eth0 bằng interface đã xác định. Tùy chọn -c 20 dừng sau 20 packet, phù hợp để kiểm tra interface và filter trước khi chạy capture dài.

### Capture hai chiều cho một dịch vụ

~~~bash
sudo tcpdump -nn -i eth0 -s 0 -w service.pcap 'host 10.0.0.20 and tcp port 443'
~~~

- -nn giữ IP và port dạng số, tránh DNS/service lookup làm chậm hoặc thay đổi cách hiển thị.
- -s 0 yêu cầu capture toàn bộ packet theo khả năng của công cụ/libpcap.
- -w lưu packet vào file để phân tích bằng Wireshark.
- Filter giới hạn host và port cần điều tra.

### Giới hạn hướng nếu được hỗ trợ

~~~bash
sudo tcpdump -nn -i eth0 -Q in 'tcp port 443'
sudo tcpdump -nn -i eth0 -Q out 'tcp port 443'
~~~

Nếu -Q không hỗ trợ trên interface hoặc hệ điều hành, dùng filter source/destination và xác định hướng theo topology. Đừng suy luận direction chỉ từ thứ tự dòng output.

### Capture dài có xoay file

~~~bash
sudo tcpdump -nn -i eth0 -s 0 -C 100 -W 5 -w trace.pcap 'tcp port 443'
~~~

Ví dụ này giới hạn mỗi file khoảng 100 MB và giữ tối đa 5 file theo cơ chế xoay file của tcpdump. Tham số và đơn vị cần kiểm tra theo phiên bản tcpdump. Chọn dung lượng, số file và thời gian lưu phù hợp để không lấp đầy disk.

Khi capture kết thúc, đọc thống kê tcpdump về packet captured, received by filter và dropped by kernel nếu công cụ cung cấp. Số packet bị kernel drop cho biết capture process không theo kịp toàn bộ traffic tại điểm quan sát; file không đầy đủ thì không thể dùng để kết luận chắc chắn về packet loss trên mạng.

## 14. Timestamp và đồng bộ thời gian

Khi so sánh capture từ client, firewall và server, timestamp phải đủ chính xác để ghép packet:

- Đồng bộ đồng hồ bằng NTP hoặc PTP phù hợp với độ chính xác cần thiết.
- Ghi rõ timezone và clock source.
- Ưu tiên so sánh sequence number, tuple và nội dung header cùng timestamp.
- Lưu ý timestamp ở host có thể được tạo tại các điểm khác nhau trong network stack hoặc NIC.
- Không kết luận độ trễ một chiều chính xác nếu đồng hồ hai điểm chưa đồng bộ.

RTT đo tại cùng một endpoint ít phụ thuộc đồng bộ clock giữa hai máy hơn phép đo one-way latency. Khi cần đo one-way, cần đồng hồ được đồng bộ và biết sai số của chúng.

## 15. Quy trình chọn điểm capture theo triệu chứng

| Triệu chứng | Điểm capture nên bắt đầu | Điểm đối chiếu |
|---|---|---|
| Client không kết nối được server | Client egress | Server ingress và firewall ingress/egress |
| Server không thấy request | Server NIC ingress | Client egress, router/firewall giữa đường |
| Request đến server nhưng app không xử lý | Server interface | Socket queue, process log và application trace |
| Response không đến client | Server egress | Firewall/load balancer và client ingress |
| Nghi NAT thay đổi port | Hai phía NAT | Bảng NAT/conntrack và capture ở gateway |
| Nghi proxy làm chậm | Frontend và backend của proxy | Proxy access log và request ID |
| Chỉ thấy một chiều | Interface của hai endpoint | Route bất đối xứng, policy routing và firewall |
| Wireshark báo checksum sai | Capture host gửi | TAP/SPAN hoặc capture ở đầu nhận |
| Packet mirror thiếu | Cổng SPAN destination | Counter drop của switch và capture endpoint |

### Ví dụ: request rời client nhưng server không nhận

1. Capture trên client interface egress và xác nhận packet có đúng destination IP/port.
2. Capture trên server interface ingress cùng thời điểm.
3. Nếu client thấy packet nhưng server không thấy, kiểm tra route, ACL, firewall, NAT và switch giữa hai điểm.
4. Nếu server thấy packet, kiểm tra firewall cục bộ, socket bind, network namespace và queue.
5. Nếu socket nhận dữ liệu nhưng ứng dụng không xử lý, chuyển sang log, thread dump, queue và profiling.

Mỗi điểm capture loại trừ một phần đường đi. Không nhảy thẳng từ “client gửi thành công” đến “server phải nhận được”.

## 16. Quyền truy cập, bảo mật và dữ liệu nhạy cảm

Packet capture có thể chứa:

- Địa chỉ IP nội bộ, port và tên host.
- Cookie, token hoặc header ứng dụng nếu giao thức không mã hóa.
- Payload chứa dữ liệu cá nhân hoặc bí mật kinh doanh.
- Thông tin hạ tầng, topology và service discovery.

Trước khi capture:

- Chọn filter hẹp theo host, port và thời lượng cần thiết.
- Lưu file vào vị trí có quyền truy cập hạn chế.
- Không chia sẻ capture rộng hơn nhóm cần điều tra.
- Đặt thời gian lưu và xóa theo chính sách dữ liệu của tổ chức.
- Ưu tiên metadata hoặc header khi không cần payload.
- Dùng TLS để bảo vệ nội dung trên đường truyền, nhưng vẫn nhớ metadata IP/port có thể quan sát được.

Capture cần quyền phù hợp. Trên Linux, thường cần quyền root hoặc capability tương ứng để mở packet socket. Trên Windows, Npcap và quyền truy cập adapter cũng phải được cấu hình. Không chạy công cụ với quyền cao hơn cần thiết và không capture mạng ngoài phạm vi được phép.

## 17. Checklist trước khi bắt đầu

- [ ] Xác định source/destination IP và port.
- [ ] Xác định interface thực sự nằm trên route.
- [ ] Kiểm tra interface UP và có địa chỉ phù hợp.
- [ ] Xác định capture trong host, container, VM, firewall hay switch.
- [ ] Ghi rõ hướng in/out tương đối với interface.
- [ ] Xác định NAT, proxy, tunnel hoặc load balancer nằm giữa các điểm.
- [ ] Chọn capture filter đủ hẹp nhưng không bỏ mất packet cần tìm.
- [ ] Kiểm tra snap length, buffer, file rotation và dung lượng disk.
- [ ] Đồng bộ thời gian nếu cần so sánh nhiều capture point.
- [ ] Xác định dữ liệu nhạy cảm và quyền lưu trữ capture.
- [ ] Chạy thử capture ngắn, kiểm tra packet và counter drop.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Capture trên interface có IP của máy là đủ. | Route có thể dùng interface khác; container, tunnel và bridge tạo thêm điểm quan sát. |
| Inbound luôn có nghĩa client gửi đến server. | In/out tương đối với interface đang capture. |
| Capture ở client egress chứng minh server đã nhận packet. | Chỉ chứng minh packet xuất hiện tại điểm capture phía client. |
| Promiscuous mode cho phép xem mọi traffic qua switch. | Switch thường chỉ gửi unicast đến cổng đích; cần SPAN/TAP để mirror traffic khác. |
| Interface any luôn cho trace rõ nhất. | any tiện nhưng có thể có duplicate observation và link-layer metadata hạn chế. |
| Không thấy response ở một router nghĩa response bị mất. | Route bất đối xứng có thể đưa response qua interface/router khác. |
| Tuple trước và sau NAT phải giống nhau. | NAT có thể thay source/destination address hoặc port. |
| Checksum sai trong host capture luôn là packet lỗi trên mạng. | Checksum offload có thể khiến capture trước NIC hoàn tất checksum hiển thị chưa đúng. |
| Wireshark display filter dùng được trong tcpdump. | Capture filter BPF và display filter Wireshark là hai cú pháp khác nhau. |
| SPAN capture luôn đầy đủ. | Cổng mirror có thể drop khi tổng traffic nguồn vượt năng lực destination. |

## 19. Ghi nhớ

- Chọn interface theo đường đi thực tế, không chỉ theo tên hoặc địa chỉ IP của host.
- Phân biệt interface, hướng in/out và vị trí quan sát; chúng trả lời ba câu hỏi khác nhau.
- Hướng in/out luôn tương đối với interface. Ghi rõ interface khi mô tả hướng packet.
- Linux interface any hữu ích để khảo sát nhưng có thể trùng packet và không giữ mọi chi tiết link-layer như capture riêng NIC.
- Capture trong container/network namespace có thể khác capture trên host; kiểm tra veth, bridge, tunnel và NIC vật lý.
- Capture trước và sau NAT/proxy có thể thấy tuple khác nhau; ghép bằng thời gian, mapping và request ID.
- Route bất đối xứng có thể khiến một capture point chỉ thấy một chiều.
- Promiscuous mode không thay thế SPAN/TAP trên mạng switch; Wi-Fi monitor mode là cơ chế riêng.
- Offload có thể làm host capture hiển thị packet lớn hoặc checksum chưa hoàn tất như trên wire.
- Capture filter BPF khác display filter Wireshark; filter quá hẹp có thể loại mất bằng chứng.
- Đối chiếu capture ở nhiều điểm, socket state và log ứng dụng để xác định packet dừng ở đâu.
- Giới hạn thời lượng, dung lượng, quyền truy cập và dữ liệu nhạy cảm của file capture.

### Tự kiểm tra

1. Phân biệt interface, hướng bắt và vị trí quan sát bằng một ví dụ client-server.
2. Vì sao ip route get giúp chọn interface egress nhưng không bảo đảm response quay về cùng đường?
3. Khi nào nên dùng interface any và khi nào nên capture riêng trên NIC?
4. Trên interface của server, packet client-to-server là in hay out? Vì sao hướng đó thay đổi khi capture tại firewall?
5. Một packet xuất hiện ở client egress nhưng không xuất hiện ở server ingress. Những đoạn nào của đường đi cần được kiểm tra tiếp?
6. Vì sao capture ở hai phía NAT có thể hiển thị địa chỉ hoặc port khác nhau?
7. Promiscuous mode khác Wi-Fi monitor mode và SPAN port như thế nào?
8. TSO/GRO và checksum offload có thể làm host capture khác packet trên wire ra sao?
9. Capture filter của tcpdump khác display filter của Wireshark ở thời điểm và mục đích áp dụng như thế nào?
10. Khi capture dài, cần theo dõi những yếu tố nào để tránh file thiếu packet hoặc làm đầy disk?
