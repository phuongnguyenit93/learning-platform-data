# Kiểm tra kết nối cùng subnet trước khi đi qua router

## Mục tiêu học tập

Trong chương **Mạng cục bộ** của mô-đun **NETWORK_TROUBLESHOOTING**, bước đầu tiên khi hai máy trong cùng LAN không liên lạc được là xác định **chúng có thật sự nằm trên cùng đường truyền IP trực tiếp (on-link)** hay không. Nhiều trường hợp được báo “router bị lỗi” thực chất bắt nguồn từ subnet mask/prefix sai, VLAN khác nhau, cổng switch bị cô lập, cơ chế ARP/Neighbor Discovery thất bại hoặc firewall trên máy đích. Nếu chưa kiểm tra đoạn mạng cục bộ, việc thay default gateway, DNS hoặc routing ở hệ thống lõi dễ làm sai thêm cấu hình mà không giải quyết triệu chứng.

Bài học này rèn quy trình chẩn đoán dựa trên **quan sát, đo đạc, gói tin và log**, theo đúng mục tiêu của mô-đun: xác định triệu chứng và phạm vi, kiểm tra từ liên kết vật lý đến IP, routing, TCP, TLS và HTTP, rồi đưa ra kết luận có bằng chứng thay vì thay đổi theo phỏng đoán.

Sau bài này, bạn có thể:

- Giải thích thế nào là **cùng subnet**, **cùng broadcast domain/VLAN**, và vì sao hai khái niệm đó không tự động đồng nghĩa.
- Từ IP/prefix và bảng route ở **mỗi đầu**, xác định hệ điều hành sẽ gửi gói trực tiếp đến peer hay đến next hop.
- Dùng ARP trên IPv4 và Neighbor Discovery (ND) trên IPv6 để quan sát việc tìm địa chỉ lớp 2.
- Phân biệt lỗi liên kết vật lý, VLAN, ARP/ND, subnet mask, host firewall, ICMP và dịch vụ TCP.
- Chọn phép thử an toàn, thu bằng chứng trước khi thay cáp, đổi VLAN, xóa neighbor cache hoặc sửa gateway.
- Dựng báo cáo sự cố thể hiện rõ điều đã đo, giả thuyết còn lại và phép thử tiếp theo.

## 1. Cùng subnet có ý nghĩa gì?

Với IPv4, subnet được xác định bởi **địa chỉ IP và subnet mask/prefix** trên giao diện của từng máy. Chẳng hạn:

~~~text
Host A: 192.168.10.25/24
Host B: 192.168.10.80/24
Router: 192.168.10.1/24

192.168.10.0/24: dải 192.168.10.0 đến 192.168.10.255
Mạng: 192.168.10.0 ; broadcast: 192.168.10.255
~~~

Hai host A và B đều cho rằng địa chỉ của nhau nằm trong mạng `192.168.10.0/24`. Nếu **không có route đặc biệt, policy routing, proxy hoặc overlay làm thay đổi hành vi**, hệ điều hành sẽ chọn đường `on-link`: A cần biết MAC của B rồi gửi frame Ethernet trực tiếp đến MAC đó qua switch. **Default gateway thường không tham gia chuyển tiếp gói A → B** trong tình huống này.

~~~text
                Cùng VLAN 10, cùng IP subnet
+-------------------+                  +-------------------+
| Host A            |                  | Host B            |
| 192.168.10.25/24  |                  | 192.168.10.80/24  |
| MAC AA:...        |                  | MAC BB:...        |
+---------+---------+                  +---------+---------+
          |                                      |
          +----------- Switch VLAN 10 -----------+
                           |
                    +------+------+
                    |  Gateway    |
                    | .10.1/24    |
                    +-------------+

A → B: ARP tìm MAC của B; Ethernet frame đến B
A → Internet/off-subnet: Ethernet frame đến MAC của gateway
~~~

**Cùng subnet theo phép tính IP chưa chắc cùng miền lớp 2.** Nếu A và B ở hai VLAN cô lập nhưng bị gán cùng `192.168.10.0/24`, A vẫn cố ARP cho B trên VLAN của mình; broadcast ARP thông thường không vượt qua router giữa hai VLAN. Kết quả là kết nối có thể thất bại dù địa chỉ “cùng /24”.

Ngược lại, **cùng switch vật lý** không có nghĩa cùng VLAN; và cùng VLAN không đảm bảo cấu hình IP/prefix ở hai đầu đúng hoặc không có port isolation/ACL. Vì vậy, luôn kiểm tra **hai mặt**: quyết định lớp 3 của host và khả năng giao tiếp lớp 2.

### 1.1. “Cùng subnet” phải kiểm tra từ hai phía

Ví dụ có cấu hình không đối xứng:

| Thiết bị | IP/prefix | Cách thiết bị nhìn peer |
| --- | --- | --- |
| A | `192.168.10.25/24` | Thấy `192.168.10.200` là on-link |
| B | `192.168.10.200/25` | Thấy `192.168.10.25` nằm ngoài `192.168.10.128/25` |

A có thể ARP trực tiếp cho B, nhưng B sẽ tìm tuyến trả lời qua gateway hoặc route khác. Nếu gateway không hỗ trợ cách bố trí này, lưu lượng có thể thất bại hoặc đi đường vòng. **Phải xem cả tuyến đi và tuyến về**, không kết luận hai bên cùng subnet chỉ dựa vào một địa chỉ và một mask.

Tương tự, host có **nhiều NIC**, host route `/32`, VPN, VRF, network namespace hoặc policy routing có thể chọn cổng ra khác với cổng mà người xử lý đang quan sát. Mệnh đề “cùng prefix nên chắc chắn đi trực tiếp” chỉ đúng sau khi xem **route thực tế được chọn**.

## 2. Trình tự chẩn đoán ưu tiên lớp cục bộ

Sử dụng chuỗi sau cho một yêu cầu cụ thể từ A tới B:

~~~text
Ghi lỗi gốc và xác định A, B, thời gian, cổng/dịch vụ
                       |
                       v
         A/B có link vật lý hoạt động?
            | Không → cáp, NIC, switch,
            |          admin/oper state
            v Có
       IP/prefix/interface hai đầu đúng?
            | Chưa → đọc cấu hình,
            |         không tự sửa
            v Có
       Route A→B và route B→A là on-link?
            | Không → kiểm tra prefix,
            |         host route, gateway, VPN/VRF
            v Có
       ARP/ND có tìm được MAC của peer?
            | Không → kiểm tra VLAN, isolation,
            |         switch port, neighbor, endpoint
            v Có
       ICMP/TCP tới B trên đúng giao diện?
            | Lỗi → host firewall, policy,
            |        dịch vụ, packet capture
            v Thành công
        Tiếp tục DNS/TLS/HTTP/ứng dụng nếu cần
~~~

Đây là **thứ tự thu thập bằng chứng**, không phải khẳng định rằng mọi thất bại được phân loại tuyệt đối theo một cây. ICMP có thể bị chặn trong khi TCP hoạt động; bảng neighbor có thể chứa mục cũ; proxy ARP có thể khiến A thấy MAC của router thay vì MAC B; một overlay có thể che phần lớp 2 thật.

Nếu ứng dụng thực sự dùng DNS hostname, hãy lưu hostname, nhưng **kiểm tra cùng subnet bằng địa chỉ IP đã xác minh** để tách lỗi LAN khỏi lỗi tên miền. Sau khi lớp cục bộ rõ ràng mới quay lại DNS và tầng ứng dụng.

## 3. Bước 1 — Xác nhận đúng hai đầu và trạng thái liên kết

Trước khi chạy ping, ghi:

- Client A, đích B, địa chỉ IP, hostname (nếu dùng), interface, switch port, VLAN và môi trường.
- Lỗi người dùng thấy, thời gian UTC, phạm vi ảnh hưởng: một máy, một VLAN, cả tòa nhà hay nhiều subnet.
- Trạng thái link **admin/oper**, tốc độ, duplex, cổng switch, số lần link flap và các bộ đếm CRC/FCS có tăng hay không.
- Phương thức kết nối: Ethernet có dây, Wi-Fi, VM/bridge, container, VLAN tag, VPN, gateway, overlay hay thiết bị trung gian.
- Firewall/ACL đang được áp dụng và gần đây có thay đổi DNS, subnet, VLAN, route hoặc chính sách không.

Trên Linux, đọc trạng thái link mà không bật/tắt interface:

~~~bash
ip -br link
ip -s link show dev enp3s0
# Nếu có ethtool và interface là Ethernet:
ethtool enp3s0
~~~

Trên Windows PowerShell:

~~~powershell
Get-NetAdapter | Select-Object Name, Status, LinkSpeed, InterfaceDescription
Get-NetIPConfiguration
~~~

**Quan sát “link up” chỉ chứng minh PHY/adapter đang hoạt động theo cách nền tảng báo.** Nó không chứng minh VLAN đúng, forwarding không bị chặn, địa chỉ IP đúng hoặc ứng dụng hoạt động. Nếu link down, ghi log và trạng thái hai đầu trước khi thay cáp hoặc restart; nếu link up, tiếp tục đọc IP và route.

## 4. Bước 2 — Đọc địa chỉ, subnet mask và route thực tế

### 4.1. Linux

~~~bash
# Thay enp3s0 bằng đúng giao diện đã xác nhận.
ip -4 addr show dev enp3s0
ip -4 route
ip -4 route get 192.168.10.80

# Khi điều tra IPv6:
ip -6 addr show dev enp3s0
ip -6 route
ip -6 route get 2001:db8:10::80
~~~

Ví dụ kết quả minh họa của A:

~~~text
192.168.10.80 dev enp3s0 src 192.168.10.25 uid 1000
    cache
~~~

**Cách đọc:** với lần tra cứu này, route được chọn là `dev enp3s0` không có next-hop `via`, phù hợp với đường on-link. Nếu kết quả có `via 192.168.10.1`, gói được gửi qua next hop theo route đã chọn, ngay cả khi bạn tưởng đích “cùng LAN”. Trong môi trường policy routing/VRF/nhiều địa chỉ nguồn, phải kiểm tra theo đúng source/interface/namespace của ứng dụng; một lệnh `route get` mặc định không đại diện mọi lưu lượng.

### 4.2. Windows PowerShell

~~~powershell
Get-NetIPAddress -AddressFamily IPv4 |
  Select-Object InterfaceAlias, IPAddress, PrefixLength

Get-NetRoute -AddressFamily IPv4 |
  Select-Object InterfaceAlias, DestinationPrefix, NextHop, RouteMetric

route print -4

# Nếu cần thử IPv6, đọc tương tự:
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6
~~~

Trong bảng route IPv4, đường on-link thường có `NextHop=0.0.0.0` trong PowerShell hoặc nhãn `On-link` khi xem `route print`. Điều này mô tả **cách host định tuyến**, không chứng minh switch đang chuyển frame đến B.

### 4.3. Đối chiếu địa chỉ và route từ phía B

Không chỉ kiểm tra A. Đích B cần có địa chỉ IP đúng trên interface hoạt động và một route trả về phù hợp đến A. Nếu B có hai NIC cùng/chéo subnet, trả lời có thể đi qua cổng khác hoặc gặp cơ chế lọc reverse path (trên hệ thống áp dụng). Nếu A và B dùng hai prefix khác nhau, hãy ghi rõ trước khi sửa cấu hình.

Một số dấu hiệu cấu hình bất thường:

| Quan sát | Khả năng cần xem | Phép kiểm tra tiếp |
| --- | --- | --- |
| A có `169.254.x.x/16` (IPv4 link-local), B dùng `192.168.10.x/24` | DHCP không cấp IPv4 mong đợi hoặc client tự cấu hình link-local | Đọc DHCP lease/log, VLAN và DHCP relay; không giả định gateway lỗi |
| Hai máy đều `192.168.10.x` nhưng prefix khác nhau | Cách xác định on-link không nhất quán | So route thực tế A→B và B→A |
| Route A→B có `via gateway` | Có route đặc biệt, prefix khác hoặc chính sách routing | Kiểm tra route/VRF/VPN và ý nghĩa next hop |
| Hai máy có cùng IP | Trùng địa chỉ IP, ARP/ND bất ổn, kết nối chập chờn | Đối chiếu IP/MAC, DHCP lease, log duplicate-address |
| A và B cùng prefix nhưng ở VLAN khác | Broadcast ARP/ND không tiếp cận đích theo thiết kế thông thường | Đọc VLAN của cổng access/trunk, bridge/SSID và isolation |

**Không được** tự đặt lại mask từ `/25` thành `/24` hay đổi gateway chỉ để “thử kết nối”. Thay cấu hình IP có thể phá vỡ phân vùng mạng hoặc tạo route sai; phải xác minh thiết kế rồi thay đổi theo quy trình.

## 5. Bước 3 — Hiểu đường ARP trên IPv4

IPv4 Ethernet sử dụng **ARP (Address Resolution Protocol)** để tìm địa chỉ MAC của next hop trên liên kết. Khi A coi B là on-link và chưa có neighbor entry sử dụng được, hành vi điển hình là:

1. A phát Ethernet broadcast **ARP Request**: “Ai có `192.168.10.80`? Hãy trả lời `192.168.10.25`”.
2. Switch truyền broadcast trong VLAN/broadcast domain phù hợp, trừ khi có chính sách đặc biệt.
3. B, nếu nhận request và sở hữu IP đó trên giao diện phù hợp, trả **ARP Reply** chứa MAC của B.
4. A học IP → MAC trong neighbor cache, sau đó gửi frame unicast đến MAC được học.
5. Switch forwarding dựa vào MAC/VLAN; việc chuyển giữa các cổng cùng VLAN thông thường không cần router.

~~~text
A (.10.25)                     Switch VLAN 10                    B (.10.80)
    | ---- ARP who-has .10.80? ------ broadcast --------------------> |
    | <--- ARP reply .10.80 is-at BB:BB:... ------------------------ |
    | ---- Ethernet dst MAC BB:BB, IP dst .10.80 ------------------> |
    | <------------------- ICMP/TCP/UDP reply nếu được phép -------- |
~~~

### 5.1. Đọc neighbor cache đúng cách

Linux:

~~~bash
ip -4 neigh show
ip -4 neigh show to 192.168.10.80 dev enp3s0
~~~

Windows PowerShell:

~~~powershell
Get-NetNeighbor -AddressFamily IPv4 |
  Select-Object InterfaceAlias, IPAddress, LinkLayerAddress, State

Get-NetNeighbor -IPAddress "192.168.10.80"
arp -a
~~~

Các trạng thái Linux như `REACHABLE`, `STALE`, `DELAY`, `PROBE`, `INCOMPLETE` hoặc `FAILED` giúp nhận ra việc khám phá neighbor đang diễn ra thế nào; cách hiển thị Windows khác nhau. **Có entry ARP không chứng minh peer đang hoạt động ở thời điểm hiện tại.** Mục cache có thể cũ, là bản ghi tĩnh hoặc MAC của proxy ARP, và trạng thái có thể đổi giữa hai lần đọc.

Nếu entry thất bại hoặc `INCOMPLETE` lặp lại trong lúc kiểm tra, giả thuyết đáng thử là ARP Request không đến B, B không trả lời hoặc Reply không về A. Không quy ngay là cáp hỏng vì VLAN, security policy, đầu xa tắt, IP sai hoặc địa chỉ trùng cũng tạo triệu chứng tương tự.

### 5.2. Proxy ARP và các ngoại lệ

Nếu gateway trả lời ARP thay cho B (**proxy ARP**), A có thể học **MAC của gateway**, dù IP của B được cho là on-link. Trong một số thiết kế, thiết bị L3 hoặc fabric overlay chủ động trả lời ARP/ND thay endpoint. Vì vậy, khi cần chứng minh “A gửi trực tiếp tới B”, phải đối chiếu MAC neighbor với topology, chính sách proxy ARP/ARP suppression và log switch. Chỉ thấy ARP Reply không đủ chứng minh frame tới đúng máy B.

**Không nên xóa toàn bộ ARP/neighbor cache ngay khi bắt đầu.** Cache hiện tại có giá trị chẩn đoán. Ghi snapshot trước; nếu phải tạo truy vấn mới, dùng một phép thử có giới hạn và biết rằng cache có thể khiến ARP Request không xuất hiện trong lần capture.

## 6. Bước 4 — IPv6 dùng Neighbor Discovery thay cho ARP

IPv6 không dùng ARP. Máy dùng **Neighbor Discovery (ND)** dựa trên ICMPv6, với các bản tin như **Neighbor Solicitation (NS)** và **Neighbor Advertisement (NA)**. Việc xác định địa chỉ **on-link** phụ thuộc prefix và thông tin route/RA, không được đơn giản lấy hai địa chỉ cùng nhóm chữ số để kết luận có thể gửi trực tiếp.

Ví dụ hai host trong mạng thử nghiệm:

~~~text
A: 2001:db8:10::25/64
B: 2001:db8:10::80/64
Link-local A: fe80::...%enp3s0 (chỉ có ý nghĩa trên interface)
~~~

Các lệnh Linux:

~~~bash
ip -6 addr show dev enp3s0
ip -6 route get 2001:db8:10::80
ip -6 neigh show dev enp3s0
ping -6 -c 2 2001:db8:10::80
~~~

Các lệnh Windows:

~~~powershell
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6
Get-NetNeighbor -AddressFamily IPv6
ping -6 2001:db8:10::80
~~~

Với địa chỉ `fe80::/10` (link-local), cần chỉ rõ **zone/interface** khi hệ thống yêu cầu, ví dụ `fe80::1234%enp3s0` trên Linux. Không dùng địa chỉ link-local để suy ra đích nằm ở đâu ngoài một liên kết cụ thể.

**Đặc điểm quan trọng:** ICMPv6 bao gồm các bản tin thiết yếu cho ND và Path MTU Discovery. Chặn toàn bộ ICMPv6 có thể làm IPv6 hoạt động sai, kể cả khi ứng dụng TCP được “cho phép” trên firewall. Chỉ kiểm tra chính sách lọc và packet capture có phạm vi; không tắt kiểm tra an ninh hay vô hiệu hóa IPv6 để làm lỗi “biến mất”.

## 7. Bước 5 — Dùng ICMP và TCP đúng phạm vi

### 7.1. ICMP Echo: phép thử tiện nhưng không phải chân lý

Từ A, sau khi ghi timestamp và route:

~~~bash
# Linux: thử hai echo request với thời gian chờ hữu hạn.
ping -c 2 -W 1 192.168.10.80
~~~

~~~powershell
# Windows PowerShell / CMD: 2 gói, timeout 1000 ms mỗi gói.
ping -n 2 -w 1000 192.168.10.80
~~~

**Nếu có Echo Reply:** tại thời điểm đo, gói Echo và Reply đã đi qua đường đủ để trao đổi; vẫn không chứng minh HTTP/TLS hoặc mọi port hoạt động, và không loại trừ loss gián đoạn.

**Nếu không có Echo Reply:** có nhiều khả năng như host firewall chặn Echo, ACL, sai route hồi đáp, ARP/ND không thành công, B tắt, VLAN isolation hoặc packet loss. Không được kết luận “router chết” hoặc “LAN đứt” từ một lần ping thất bại. Xem neighbor state, packet capture và thử dịch vụ thật.

### 7.2. TCP: kiểm tra đúng port của dịch vụ

Nếu B có dịch vụ TCP được phép, thử **đúng IP và port** mà người dùng gặp lỗi:

~~~powershell
Test-NetConnection -ComputerName "192.168.10.80" -Port 443 -InformationLevel Detailed
~~~

~~~bash
# Linux/macOS nếu có netcat/nc; ví dụ chỉ một lần kết nối có timeout.
nc -vz -w 3 192.168.10.80 443
~~~

Kết quả TCP thành công chứng minh đã hoàn thành bước kết nối tới endpoint của phép thử; **chưa chứng minh TLS hợp lệ hay HTTP 200**. Kết quả TCP bị từ chối nhanh có thể nghĩa là host/thiết bị gửi RST do port không được lắng nghe hoặc policy chủ động từ chối; timeout có thể do mất gói hoặc lọc. Phân biệt bằng log và packet capture ở hai đầu khi cần.

Nếu truy cập qua **HTTP proxy** hoặc service mesh, kết quả phép thử TCP trực tiếp từ máy A có thể không trùng đường thực tế của ứng dụng. Ghi rõ đường đi ứng dụng, rồi kiểm tra tiếp ở đúng lớp.

### 7.3. Không nhầm gateway ping thành phép thử host-to-host

Hai máy A và B đều ping được `192.168.10.1` **không chứng minh chúng ping được nhau**. Gateway là một endpoint khác, có thể nằm trên nhiều VLAN, dùng proxy ARP hoặc áp chính sách khác. Trong Wi-Fi có **client isolation** hoặc switch **private VLAN/port isolation**, cả A và B vẫn có thể liên lạc gateway nhưng bị chặn truy cập trực tiếp với nhau theo thiết kế.

## 8. Bước 6 — Kiểm tra VLAN, port, bridge và switch forwarding

Nếu route hai đầu đều on-link nhưng ARP/ND thất bại, tập trung kiểm tra phạm vi lớp 2:

| Điểm kiểm tra | Phép đo/nguồn | Vì sao cần |
| --- | --- | --- |
| VLAN của cổng A và B | Running config switch, access/trunk VLAN, allowed VLAN, native VLAN | Broadcast và unicast không đi qua VLAN tùy tiện |
| Đường uplink/trunk | Trạng thái trunk, tagged/untagged, forwarding VLAN | Cùng VLAN ID tại hai switch vẫn cần VLAN được mang qua uplink |
| STP | Port forwarding/blocking và event topology change | Link vật lý up nhưng cổng có thể không forwarding |
| MAC table/CAM | MAC được học trên VLAN/port nào, tuổi entry | Phân biệt switch đã thấy frame từ host nào và ở đâu |
| LACP/bond/teaming | Member active/standby, hashing, port state | Một nhánh aggregation lỗi có thể gây lỗi theo luồng |
| Security/segmentation | Port security, DHCP snooping/IP source guard, Dynamic ARP Inspection, private VLAN, Wi-Fi client isolation | Có thể lọc ARP/traffic dù dây vẫn hoạt động |
| Virtualization | vSwitch/bridge, VLAN tag của VM/container, network policy | Gói có thể bị chặn trước khi đến switch vật lý |

Ví dụ các lệnh **chỉ đọc** trên thiết bị có cú pháp kiểu Cisco IOS (tham số tùy model):

~~~text
show interfaces status
show interfaces gigabitEthernet1/0/12
show interfaces gigabitEthernet1/0/12 switchport
show vlan brief
show interfaces trunk
show mac address-table vlan 10
show spanning-tree vlan 10
show logging
~~~

**Giới hạn:** một MAC xuất hiện trong bảng switch chứng minh switch từng học địa chỉ đó trên VLAN/port cho đến khi entry hết hạn hoặc bị thay; không chứng minh ứng dụng đang trả lời, cũng không tự chỉ ra có ARP Reply tới host A. Nếu MAC xuất hiện ở port bất ngờ, cần kiểm tra sơ đồ patch, máy ảo, Wi-Fi, MAC move hoặc dây cắm nhầm.

Các chính sách như Dynamic ARP Inspection có thể chặn ARP do binding DHCP snooping không hợp lệ. Không nên tắt các cơ chế đó như một phép “thử” tùy tiện; cần thu log reason và đối chiếu binding.

## 9. Phân tích gói tin ARP/ICMP/ND có giới hạn

Khi lệnh trạng thái chưa phân biệt được vị trí lỗi, một capture ngắn ở **A và nếu có thể ở B** sẽ cho biết gói đã rời host và có đến peer không. Việc capture cần quyền phù hợp, giới hạn thời gian/số gói, đúng interface và xử lý dữ liệu nhạy cảm theo quy trình.

Ví dụ trên Linux, sau khi xác nhận `enp3s0` là giao diện của A:

~~~bash
# Chụp tối đa 60 gói liên quan ARP, ICMPv4, ICMPv6.
# Lệnh có thể cần sudo và sẽ đợi đến đủ số gói nếu chưa tự dừng;
# chỉ chạy có giám sát, hoặc dùng timeout 10 giây như mẫu.
sudo timeout 10 tcpdump -ni enp3s0 -c 60 'arp or icmp or icmp6'
~~~

Sau đó, từ cửa sổ terminal khác, thực hiện **một** phép thử ICMP hoặc TCP đã được phép. Đừng dùng vòng lặp gửi request không giới hạn để “tạo bằng chứng”.

### 9.1. Cách đọc mẫu gói ARP

~~~text
10:00:00.000  A → broadcast  ARP who-has 192.168.10.80 tell 192.168.10.25
10:00:00.002  B → A          ARP 192.168.10.80 is-at 02:00:00:00:00:80
10:00:00.004  A → B          ICMP echo request
10:00:00.006  B → A          ICMP echo reply
~~~

Khi capture cho thấy bốn bước tương ứng, bạn có bằng chứng cho **lần thử đó** về khám phá neighbor và trao đổi ICMP. Nhưng những điều cần thận trọng:

- **A thấy ARP Request, không thấy Reply:** có thể request không tới B, B không trả lời, reply bị lọc, B tắt hoặc capture không bắt đúng luồng; cần capture ở B và kiểm tra VLAN/port.
- **B thấy Request, đã gửi Reply, A không thấy:** nghi vấn đường trả lớp 2, filtering, sai cổng/VLAN hoặc sai vị trí capture; chưa đủ chứng minh hỏng một switch cụ thể.
- **Không thấy ARP Request trong lần thử:** entry cache có thể đang sử dụng được, route đi qua gateway, proxy/overlay thực hiện suppression hoặc capture sai interface. Không suy ra ARP “không chạy”.
- **ARP Reply có, ICMP không trả:** xem firewall trên B, ICMP policy, đường trả, host stack và các chính sách mạng; không lập tức thay dây.
- **ICMP Reply có nhưng TCP/443 timeout:** lớp ICMP của lần thử làm việc, còn port/dịch vụ TCP/ACL hoặc một chiều lưu lượng TCP cần phân tích riêng.
- **IPv6:** tìm NS/NA và ICMPv6; xác nhận solicited-node multicast, neighbor entry, route và ND policy theo đúng công nghệ đang dùng.

Nếu cần lưu `.pcap`, dùng filter theo host/port, giới hạn kích thước/thời hạn, không capture trên toàn VLAN chỉ vì một máy lỗi. Gói tin có thể chứa IP, MAC và payload nhạy cảm; phân quyền, thời hạn lưu và che thông tin trước khi chia sẻ.

### 9.2. Mục đích của capture hai đầu

Capture A trả lời “A đã gửi gì và có nhận lại gì?”. Capture B trả lời “B đã nhìn thấy gói đó và trả lời ra sao?”. Nếu chỉ có capture từ A, một ARP Reply vắng mặt không thể phân biệt hoàn toàn giữa “request không đến B” và “reply không về A”. Nếu capture từ A có Request nhưng B không có, cần kiểm tra đúng interface capture và đường switch/VLAN/ảo hóa giữa chúng; không suy đoán ngay một thiết bị cụ thể.

## 10. Ba tình huống thực hành

### Tình huống A — Cùng /24 nhưng ở hai VLAN khác nhau

**Thông số:**

~~~text
Host A: 192.168.10.25/24, switch port VLAN 10
Host B: 192.168.10.80/24, switch port VLAN 20
Gateway A: 192.168.10.1 (VLAN 10)
~~~

**Quan sát minh họa:**

- Cả A và B đều có link up.
- `ip route get 192.168.10.80` trên A chọn interface trực tiếp, không chọn gateway.
- Capture tại A thấy nhiều ARP Request `who-has 192.168.10.80`, không thấy ARP Reply.
- Cấu hình switch xác nhận A và B ở hai VLAN riêng biệt, không có cơ chế bắc cầu/suppression đặc biệt.

**Diễn giải:** cấu hình IP khiến A tìm B trực tiếp ở VLAN 10, trong khi B thuộc VLAN 20. Broadcast ARP không đi từ VLAN 10 sang VLAN 20 trong mô hình VLAN thông thường.

**Kết luận có giới hạn:** có mâu thuẫn giữa cách gán subnet và phân chia VLAN; chưa đủ căn cứ tự quyết định nên chuyển B sang VLAN 10 hay cấp subnet khác cho VLAN 20. Đối chiếu thiết kế phân đoạn, người sở hữu IP/VLAN và chính sách bảo mật rồi mới sửa. Không biến hai VLAN thành một chỉ vì ping thất bại.

### Tình huống B — Hai máy ping được gateway nhưng không ping được nhau

**Thông số:** A và B có `192.168.20.11/24` và `192.168.20.12/24`; cùng SSID của mạng không dây. Cả hai ping `192.168.20.1` thành công, nhưng kết nối A→B thất bại.

**Giả thuyết cạnh tranh:**

1. Wi-Fi **client isolation** hoặc chính sách NAC/ACL chặn lưu lượng peer-to-peer.
2. Firewall trên B chặn ICMP hoặc TCP mà A đang thử.
3. A/B có route đặc biệt, interface hoặc VPN khác.
4. AP/controller và network policy có vấn đề trong đường chuyển giữa hai client.

**Thứ tự đo:** đọc cấu hình IP/route cả hai; kiểm tra neighbor/ND; quan sát request/reply ở hai đầu; đọc trạng thái client isolation và security log ở controller/AP. Nếu TCP/443 được cho phép trên B mà thành công, ICMP có thể chỉ bị chặn; nếu cả neighbor discovery bị chặn, phải xem đường lớp 2 và chính sách. **Ping gateway thành công không bác bỏ cơ chế cô lập client**.

### Tình huống C — Subnet mask sai tạo đường đi bất đối xứng

~~~text
A: 192.168.30.20/24, gateway 192.168.30.1
B: 192.168.30.200/25, gateway 192.168.30.129
~~~

A coi B on-link vì nằm trong `192.168.30.0/24`; B coi A ngoài `192.168.30.128/25` và chọn gateway/route khác nếu có. Triệu chứng có thể là mất kết nối hoặc đi đường vòng tùy topology.

**Quan sát cần thu:** IP/prefix thật ở hai đầu, `route get` A→B và B→A, neighbor table của A dành cho B và của B dành cho next hop, packet capture nếu cần. **Kết luận đúng mức:** hướng đi và hướng về có lựa chọn định tuyến khác nhau; chưa thể chỉ ra “router hỏng” hay chọn mask nào cần sửa trước khi xem thiết kế địa chỉ.

### Tình huống D — ARP thành công nhưng HTTP thất bại

A và B cùng VLAN, route hai phía on-link, A có neighbor entry MAC B hợp lệ; `ping` có trả lời nhưng `curl https://192.168.10.80/` không thành công.

**Điểm cần nhớ:** đã có bằng chứng IP/ICMP ở một lần thử; thất bại HTTPS có thể do TCP port không được lắng nghe, firewall, chứng chỉ TLS (hostname không trùng khi gọi bằng IP), reverse proxy, HTTP service hoặc host routing khác theo tiến trình. Dùng hostname có cấu hình DNS/Host/SNI chính xác để kiểm tra TLS/HTTP, không gọi HTTPS bằng IP rồi kết luận “mạng LAN lỗi” khi chứng chỉ chỉ hợp lệ cho tên miền.

## 11. Báo cáo mẫu: từ quan sát đến kết luận có căn cứ

~~~text
Mã sự cố: INC-LAN-EXAMPLE
Thời điểm (UTC): 2026-12-08 03:00:00
Yêu cầu/triệu chứng: A không kết nối TCP/443 đến B; người dùng báo "LAN lỗi"
Đầu A: IP/prefix, interface, VLAN/SSID, switch port, route tới B
Đầu B: IP/prefix, interface, VLAN/SSID, switch port, route trả về A
Trạng thái link admin/oper, lỗi/CRC/flap hai đầu:
Proxy/VPN/namespace/VRF/overlay nếu có:
Lỗi gốc và mã lỗi công cụ:
Quan sát E1: A route tới B không có via, src=...
Quan sát E2: A ARP Request cho B, không có Reply trong capture có kiểm soát
Quan sát E3: B ở VLAN 20 trong khi A ở VLAN 10 (show config)
Quan sát E4: Cấu hình thiết kế VLAN/IP mong đợi từ nguồn được phê duyệt
Giả thuyết: VLAN/subnet mismatch ngăn neighbor discovery thông thường
Điều chưa biết: cơ chế proxy ARP/overlay/ACL có được thiết kế hay không
Kiểm tra tiếp: đối chiếu network design và ACL, quyết định cấu hình đúng
Thay đổi đã làm: chưa có (hoặc ghi rõ nếu có)
Phép đo sau thay đổi và rollback nếu cần:
Người thu bằng chứng và liên kết log/pcap đã bảo vệ:
~~~

Khi bàn giao, tách **quan sát có nguồn** khỏi **giả thuyết**. Đừng dùng một kết quả ping thành công để tuyên bố LAN hoàn toàn khỏe, cũng đừng dùng một ping thất bại để xác nhận router đang hỏng. Chỉ thay đổi VLAN/subnet/router sau khi xác minh thiết kế mạng và phạm vi tác động.

## 12. Bài tập tự đánh giá

### Bài 1 — Có thật đi qua default gateway?

A: `192.168.50.10/24`; B: `192.168.50.99/24`; gateway: `192.168.50.1`. Không có route/policy đặc biệt. A gửi TCP tới B: thông thường A gửi frame đến MAC của ai?

**Đáp án:** đến **MAC của B** sau khi tìm bằng ARP (hoặc dùng neighbor entry còn hợp lệ), không gửi đến MAC gateway. B phải cùng miền lớp 2 có thể giao tiếp hoặc có cơ chế proxy/overlay khác để request đi được.

### Bài 2 — Cùng IP prefix nhưng ARP thất bại

A và B cùng `192.168.60.0/24`; A bắt được ARP Request mà không có Reply, nhưng cả hai vẫn ping được gateway. Có đủ kết luận cáp nối B hỏng không?

**Đáp án:** không. B có thể ở VLAN khác, bị port/client isolation, firewall hoặc cơ chế DAI lọc ARP, thiết bị không sở hữu IP đó, gateway phản hồi riêng hoặc capture sai. Kiểm tra ở B, switch VLAN và log policy trước khi thay cáp.

### Bài 3 — Hai chiều khác route

A `192.168.70.25/24`; B `192.168.70.200/25`. A coi B cùng subnet, B coi A ngoài subnet. Vì sao cần xem route ở B?

**Đáp án:** vì phản hồi có thể đi tới gateway khác, bị rơi hoặc bị lọc; thành công ở chiều gửi đi không bảo đảm chiều trả về. Một cặp IP không đủ khẳng định tuyến đối xứng.

### Bài 4 — ARP có MAC nhưng ping timeout

Neighbor cache của A có mục B ở trạng thái `STALE`; ping hai lần timeout. Có thể khẳng định B đang trực tuyến không?

**Đáp án:** không. `STALE` cho biết thông tin MAC từng được biết nhưng cần xác minh khi sử dụng lại; chưa chứng minh thời điểm hiện tại. Kiểm tra route, log/traffic lúc thử và kết nối TCP dịch vụ được phép; ICMP có thể bị chặn.

### Bài 5 — Chọn lệnh ít tác động

Ứng dụng trên A mất kết nối đến B cùng /24. Đồng nghiệp đề xuất: (A) đổi default gateway, (B) xóa mọi ARP cache, (C) đọc IP/prefix, route, neighbor state hai phía và VLAN switch, (D) restart router.

**Đáp án:** ưu tiên **C**. Lưu trạng thái hiện có trước khi thay đổi; A/B theo thiết kế on-link có thể không cần router để giao tiếp trực tiếp. Các bước A/B/D thay trạng thái và có thể che dấu nguyên nhân.

### Bài 6 — TCP được nhưng HTTPS không được

`Test-NetConnection B -Port 443` báo `TcpTestSucceeded: True`, nhưng trình duyệt hiện lỗi tên chứng chỉ TLS khi gọi bằng IP. Bạn sẽ kết luận gì?

**Đáp án:** TCP/443 đã kết nối được trong phép thử, nhưng TLS xác thực hostname không thành công trong luồng trình duyệt. Cần dùng hostname/SNI đúng và kiểm tra chứng chỉ/chuỗi tin cậy; không quy trực tiếp thành lỗi LAN lớp 2 hoặc mở firewall thêm.

## 13. Danh sách kiểm cuối bài

- [ ] Đã ghi **hai đầu A/B**, thời điểm UTC, link/interface, VLAN và phạm vi ảnh hưởng.
- [ ] Đã kiểm tra **IP/prefix và route được chọn ở cả A→B và B→A**, không suy luận từ IP của một phía.
- [ ] Đã phân biệt cùng subnet IP, cùng VLAN và đường forwarding thực sự; không tự mặc định tất cả là một.
- [ ] Với IPv4, đã xem ARP/neighbor state; với IPv6, đã xem ND và route/zone interface.
- [ ] Khi ARP/ND thất bại, đã xét VLAN/trunk, STP, port/client isolation, policy, proxy/suppression và đầu xa.
- [ ] Đã hiểu ping thất bại không chứng minh TCP/HTTP thất bại, ping gateway thành công không chứng minh peer-to-peer thành công.
- [ ] Nếu cần capture, đã giới hạn giao diện, gói, thời gian và bảo vệ dữ liệu nhạy cảm.
- [ ] Đã giữ lỗi gốc, lệnh, code, route, neighbor, counter, log và request ID có thể đối chiếu.
- [ ] Chưa xóa cache, sửa mask/default gateway, đổi VLAN hoặc restart thiết bị trước khi có bằng chứng và kế hoạch kiểm chứng.
- [ ] Kết luận tách biệt **điều đã quan sát**, **nguyên nhân đang giả định** và **hành động tiếp theo**.

**Thông điệp cốt lõi:** trước khi điều tra router hoặc Internet, hãy chứng minh hai thiết bị có thực sự cùng đường mạng trực tiếp theo **cấu hình định tuyến của cả hai phía** và có khám phá được neighbor ở lớp 2 hay không. Bước này giúp khoanh vùng nhanh lỗi LAN, giảm thay đổi cấu hình không cần thiết và chuyển tiếp sang IP routing, TCP, TLS hoặc HTTP khi bằng chứng cho thấy tầng cục bộ đã hoạt động.

