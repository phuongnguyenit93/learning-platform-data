# Phát hiện trùng địa chỉ IP, ánh xạ MAC sai và ARP không nhất quán

## Mục tiêu học tập

Một máy trạm có thể có địa chỉ IPv4 hợp lệ, ping gateway thành công, nhưng truy cập máy in hoặc máy chủ cùng VLAN lúc được lúc không. Một tình huống khác: mọi máy mất kết nối đến gateway trong vài giây rồi tự hồi phục, trong khi DNS và ứng dụng vẫn hoạt động từ các mạng khác. Nguyên nhân có thể liên quan **địa chỉ IPv4 bị dùng trùng**, **cache ARP không trỏ tới thiết bị đang sở hữu IP** hoặc **đường chuyển tiếp lớp 2 thay đổi**, nhưng cũng có nhiều hiện tượng hợp lệ tạo dấu hiệu tương tự.

Bài học thuộc chương **Mạng cục bộ** của mô-đun **NETWORK_TROUBLESHOOTING**. Trọng tâm là điều tra có bằng chứng từ host, switch, DHCP/IPAM và gói ARP để khoanh vùng lỗi LAN trước khi chuyển sang chẩn đoán IP routing, TCP, TLS, HTTP hoặc dịch vụ ứng dụng.

Sau bài, bạn có thể:

- Giải thích ARP dùng để ánh xạ địa chỉ **IPv4 của nút cùng miền liên kết** sang địa chỉ MAC và phân biệt với bảng MAC forwarding của switch.
- Nhận diện dấu hiệu nghi trùng IPv4, cache neighbor lỗi thời, ARP phản hồi không nhất quán và MAC flapping.
- Dùng công cụ Windows/Linux, bản ghi DHCP, bảng ARP và bảng MAC của switch để truy nguyên **IP → MAC → VLAN → cổng/thiết bị**.
- Đọc đúng chiều của bản tin ARP request/reply, thông báo gratuitous ARP và trạng thái neighbor; tránh coi một thay đổi MAC là bằng chứng chắc chắn về tấn công hoặc xung đột.
- Thiết kế phép thử đối chứng ít gây tác động và báo cáo mức độ chắc chắn của kết luận.

> **Nguyên tắc:** Không sửa ARP tĩnh, xóa cache hàng loạt, đổi địa chỉ IP hoặc tắt tính năng bảo vệ ARP khi mới thấy một dòng ARP “lạ”. Trước tiên cần xác nhận IP đang thuộc về ai, cổng nào, VLAN nào và từ khi nào.

## 1. Ba loại ánh xạ cần phân biệt

Giả sử máy **A** có IP `192.0.2.21/24`, máy chủ **B** dự kiến có IP `192.0.2.50` và cả hai ở VLAN 20. Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` dùng trong bài chỉ là địa chỉ **dành cho tài liệu minh họa**. MAC `02:00:00:00:50:01` và `02:00:00:00:50:02` cũng là ví dụ giả định.

~~~text
                        VLAN 20 (cùng miền broadcast)

    Máy A                        Switch S                    Máy B
  192.0.2.21                  bảng MAC/FDB                 192.0.2.50
  02:00:00:00:21:01         (VLAN, MAC) → port           02:00:00:00:50:01
       │                           │                            │
       └────── port Gi1/0/10 ──────┼────── port Gi1/0/24 ───────┘
                                   │
                             Gateway .1

  A cần gửi đến B:
  [1] A xác định B là địa chỉ cùng subnet qua bảng route
  [2] A hỏi ARP: "Ai có 192.0.2.50?"
  [3] B trả lời: "192.0.2.50 ở MAC 02:00:00:00:50:01"
  [4] A lưu IP .50 → MAC ...:50:01 vào neighbor cache
  [5] Switch học MAC nguồn và chuyển frame theo bảng MAC/VLAN
~~~

| Bảng/thông tin | Ánh xạ | Ai thường giữ? | Dùng trả lời câu hỏi |
| --- | --- | --- | --- |
| **Bảng route** | Destination prefix → interface/next hop | Host/router | Gói IP sẽ đi trực tiếp tới đích cùng mạng hay gửi qua gateway? |
| **ARP / IPv4 neighbor cache** | IPv4 next hop → MAC cùng liên kết | Host/router | Frame Ethernet phải có MAC đích nào để đi tới next hop? |
| **Bảng MAC/FDB/CAM** | VLAN + MAC → cổng chuyển tiếp | Switch/bridge | Frame mang MAC đích này sẽ ra port nào? |
| **DHCP lease/IPAM** | IP → client ID/MAC/host owner và thời hạn | DHCP server/hệ thống quản lý | Thiết bị nào *được cấp/đăng ký* IP? Có cấp trùng hoặc đè địa chỉ tĩnh? |

**Ba bảng không đồng nghĩa nhau.** DHCP xác định ai *được phép hoặc dự kiến* dùng địa chỉ, ARP cho thấy **thiết bị đã trả lời gì** và switch cho biết nó **học MAC qua port nào** tại thời điểm quan sát. Thông tin DHCP không tự xác nhận địa chỉ đang thực tế được sử dụng đúng; bảng MAC cũng không biết IP thuộc về MAC nào nếu chỉ nhìn ở mức lớp 2.

### Khi đích nằm ngoài subnet thì sao?

Ví dụ A gửi tới `198.51.100.60`: nếu tuyến ra qua gateway `192.0.2.1`, A thường **ARP cho gateway .1**, không ARP trực tiếp địa chỉ `198.51.100.60`. Vì vậy:

- Với sự cố tới **máy cùng VLAN**, kiểm tra neighbor entry của IP máy đích.
- Với sự cố tới **Internet hoặc VLAN khác**, kiểm tra neighbor entry của **next hop do route chọn**; tiếp tục kiểm tra route và các thiết bị lớp 3.
- Nếu có **proxy ARP** hoặc cấu hình route/on-link đặc biệt, thiết bị trung gian có thể trả lời ARP thay cho một IP khác. Không coi mọi trả lời proxy ARP là trùng IP.

ARP chủ yếu dùng cho **IPv4 trên Ethernet/các liên kết tương thích**. IPv6 sử dụng **Neighbor Discovery Protocol (NDP)** với ICMPv6, gồm Duplicate Address Detection của IPv6; không tìm bản tin ARP khi điều tra xung đột IPv6.

## 2. Vì sao trùng IP hoặc ARP sai gây lỗi gián đoạn?

### 2.1. Hai thiết bị sử dụng một IPv4

Giả sử B đúng là chủ sở hữu `192.0.2.50`, MAC `02:00:00:00:50:01`. Một thiết bị C vô tình được cấu hình tĩnh cùng `192.0.2.50`, MAC `02:00:00:00:50:02`.

Trong cùng VLAN, cả B và C có thể trả lời câu hỏi “Ai có .50?”, hoặc phát ARP thông báo địa chỉ của mình. Tùy thời điểm và hệ điều hành, bảng ARP của máy A có thể nhận MAC B trong một khoảng thời gian rồi đổi sang MAC C. Khi đó cùng một URL/IP có thể tới hai thiết bị khác nhau, tạo timeout, kết quả trả về sai, TCP reset hoặc phiên đăng nhập thất bại.

**Không phải mọi máy trùng IP đều phản hồi theo cùng một kiểu.** Một số hệ điều hành hoặc tính năng phát hiện xung đột địa chỉ sẽ ngăn sử dụng IP, báo lỗi và không trả lời như máy chủ bình thường. Triệu chứng còn phụ thuộc firewall, chính sách ARP và thời điểm neighbor cache hết hạn.

### 2.2. Neighbor cache cũ hoặc ánh xạ không đúng kỳ vọng

Ví dụ B đã thay NIC hoặc chuyển máy, MAC thực thay đổi; các host khác còn cache MAC cũ. Có thể phải chờ timeout, nhận ARP cập nhật hoặc thực hiện cơ chế refresh. Cache cũ dẫn tới kết nối thất bại tới khi cập nhật, **không nhất thiết có hai thiết bị đang dùng trùng IP**.

Trạng thái `STALE` trong bảng neighbor Linux chỉ có nghĩa “entry chưa được xác minh mới gần đây”; kernel vẫn có thể dùng entry rồi xác minh theo cơ chế Neighbor Unreachability Detection. **STALE không phải bằng chứng lỗi**. Ngược lại, `INCOMPLETE` kéo dài hoặc `FAILED` khi đang tái hiện lỗi cho thấy quá trình phân giải neighbor chưa thành công trong điều kiện đo, nhưng cần kiểm tra VLAN, route, ARP filter, ACL hoặc thiết bị đích.

### 2.3. MAC flapping trong bảng switch

Switch học địa chỉ MAC nguồn trên cổng vào theo từng VLAN. Nếu cùng MAC xuất hiện luân phiên trên hai port, switch có thể ghi log **MAC move/flap**. Nguyên nhân có thể là vòng lặp lớp 2, cấu hình LAG/vSwitch chưa đúng, thiết bị di chuyển, liên kết dự phòng, thiết bị ảo di trú hoặc hành vi giả mạo MAC.

**MAC flapping khác trùng IP:** Một trường hợp liên quan **cùng MAC trên nhiều port**, trường hợp kia liên quan **cùng IPv4 được nhiều thiết bị khai nhận**, có thể có **hai MAC khác nhau**. Cần dùng **cả ARP và bảng MAC** để xác định điều gì đang thay đổi.

## 3. Nhận diện dấu hiệu ban đầu và câu hỏi phân biệt

| Triệu chứng | Giả thuyết cần phân biệt | Bằng chứng ưu tiên |
| --- | --- | --- |
| Chỉ một IP trong cùng VLAN truy cập lúc được lúc không | Trùng IP, cache ARP đổi MAC, ứng dụng chạy trên hai đích, port lỗi | Neighbor entry theo thời gian, capture ARP, chủ sở hữu DHCP/IPAM, port theo MAC |
| Máy báo “IP address conflict” / “duplicate address” | Hai host dùng cùng IP, DHCP reservation/lease sai, IP tĩnh đè dải DHCP | Log host, lease, ARP reply và thông tin thiết bị đang cấu hình IP |
| Nhiều máy cùng lúc mất gateway | Mapping gateway thay đổi, FHRP failover, vấn đề cổng/uplink/VLAN, ARP bảo vệ | Gateway MAC dự kiến, ARP trên nhiều host, log router/VRRP/HSRP, switch |
| Ping cùng subnet thất bại, entry `INCOMPLETE` | Không có ARP reply, VLAN sai, host offline, lọc ARP | Route/source interface, capture ARP, switch MAC/VLAN, trạng thái đích |
| Switch báo MAC move giữa hai cổng | Loop, LAG/vSwitch, endpoint roaming/migration hoặc spoofing | MAC table với VLAN/port/timestamp, topology và log STP/LAG |
| ARP đổi MAC sau khi hệ thống HA chuyển vai | Gratuitous ARP hợp lệ, VIP/virtual MAC, hoặc xung đột | Thời điểm failover, cấu hình VIP, MAC ảo, log cluster và cả hai node |
| DHCP cấp IP hợp lệ nhưng host nhận ARP từ MAC khác | IP tĩnh trùng dải, lease cũ, proxy ARP, NAT/thiết bị trung gian | Lease + cấu hình thực tế endpoint + capture |
| ARP không được học ngay sau thay cấu hình bảo vệ | Dynamic ARP Inspection (DAI) chặn theo binding sai, VLAN/port không trusted | Log DAI, DHCP snooping binding, ARP ACL cho IP tĩnh, capture hai phía |

**Không suy luận từ một triệu chứng đơn lẻ.** “Ping không được” có thể do ICMP bị chặn, thiết bị offline hoặc thiếu route; “ARP table thấy MAC lạ” có thể là thay NIC, thiết bị HA, proxy ARP hoặc một cấu hình hợp lệ. Để kết luận cần quan sát đúng *địa chỉ, VLAN, thời điểm và thiết bị trả lời*.

## 4. Đo trên máy trạm Linux

Giả sử lỗi liên quan máy B `192.0.2.50` trên LAN. Thay `enp1s0` bằng interface thực và các địa chỉ minh họa bằng giá trị được phép kiểm tra.

~~~bash
# 1. Xem địa chỉ, prefix và trạng thái interface
ip -br link
ip -4 addr show dev enp1s0

# 2. Xem route: kernel sẽ gửi tới .50 qua interface/next hop nào?
ip -4 route get 192.0.2.50

# 3. Xem ánh xạ IPv4 neighbor cache trên interface liên quan
ip -4 neigh show dev enp1s0
ip -4 neigh show to 192.0.2.50 dev enp1s0

# 4. Theo dõi thay đổi entry khi sự cố tái hiện
ip monitor neigh dev enp1s0
~~~

Lệnh `ip monitor neigh` chạy liên tục cho tới khi dừng; chỉ theo dõi trong khoảng cần thiết và ghi mốc thời gian riêng. Nếu host sử dụng bridge, bond, VLAN subinterface hoặc VM, chọn **interface mà route thực tế sử dụng**, đồng thời xác định thiết bị vật lý bên dưới khi cần xem switch.

Một số trạng thái thường gặp:

| Trạng thái neighbor Linux | Ý nghĩa thường gặp | Cách đọc |
| --- | --- | --- |
| `REACHABLE` | Có xác nhận gần đây rằng neighbor còn có thể liên lạc | Là tín hiệu tốt, không xác nhận dịch vụ TCP/TLS/HTTP |
| `STALE` | Entry tồn tại nhưng chưa xác minh lại gần đây | Bình thường trong nhiều trường hợp; chưa phải lỗi |
| `DELAY` / `PROBE` | Đang chờ/đang thực hiện xác minh reachability | Xem entry có trở lại REACHABLE hay tiến đến FAILED khi lỗi xảy ra |
| `INCOMPLETE` | Chưa phân giải được MAC cho neighbor | Quan sát ARP request/reply và kiểm tra VLAN/đích |
| `FAILED` | Thử phân giải/xác minh neighbor thất bại | So với capture và thời điểm, không tự gán lỗi cho host đích |
| `PERMANENT` / `NOARP` | Entry hoặc cơ chế không dùng cập nhật ARP động thông thường | Kiểm tra cấu hình; có thể là thiết lập chủ động |

### Quan sát gói ARP thực tế

~~~bash
# Bắt ARP trên interface được phép quan sát, có MAC nguồn/đích,
# số gói giới hạn, không lấy nội dung ứng dụng.
sudo tcpdump -eni enp1s0 -tttt -c 100 'arp'

# Nếu chỉ quan tâm IP đang điều tra, giới hạn thêm bộ lọc ARP:
sudo tcpdump -eni enp1s0 -tttt -c 60 'arp and host 192.0.2.50'
~~~

Một ARP request Ethernet thường được broadcast tới `ff:ff:ff:ff:ff:ff`, ARP reply thông thường là unicast, nhưng thông báo ARP tự phát có thể sử dụng broadcast. Để đánh giá chính xác, xem **sender protocol address (SPA), sender hardware address (SHA), target IP, op request/reply, interface và VLAN**. Trong môi trường có VLAN trunk, cần chắc chắn điểm bắt gói và filter nhìn thấy đúng VLAN; một host access port thường chỉ thấy traffic VLAN của chính nó.

Ví dụ dữ liệu **giả định** minh họa sự thay đổi phản hồi:

~~~text
10:03:21  ARP, Request who-has 192.0.2.50 tell 192.0.2.21
10:03:21  ARP, Reply 192.0.2.50 is-at 02:00:00:00:50:01
10:03:26  ARP, Request who-has 192.0.2.50 tell 192.0.2.21
10:03:26  ARP, Reply 192.0.2.50 is-at 02:00:00:00:50:02
~~~

Đây là **dấu hiệu hai ánh xạ khác nhau cho cùng IP**, chưa đủ kết luận chắc chắn hai endpoint trực tiếp trùng IP. Một proxy ARP, thiết bị HA hoặc thành phần chuyển tiếp có thể trả lời có chủ đích. Bước tiếp theo là kiểm tra owner IP, chức năng của hai MAC, port switch và thời điểm đổi vai của hệ thống.

### Có nên dùng `arping`?

`arping` có thể phát ARP probe để kiểm tra phản hồi từ một IPv4 trên liên kết cục bộ; cách dùng và ý nghĩa mã thoát khác nhau theo bản cài đặt. Ví dụ với **iputils arping** trên Linux:

~~~bash
# Chỉ thực hiện trong VLAN, giao diện và phạm vi được cho phép.
arping -I enp1s0 -c 3 192.0.2.50

# Với iputils hỗ trợ -D: kiểm tra xung đột trước khi gán IP mới.
# Không lấy kết quả một lần làm kết luận chắc chắn địa chỉ đang rảnh.
arping -D -I enp1s0 -c 3 192.0.2.60
~~~

Không gán `192.0.2.60` lên máy khi còn nghi có host khác dùng địa chỉ đó; chỉ khảo sát theo quy trình cấp IP. Thiết bị có thể không trả lời ARP vì ACL, nguồn lưu lượng hay tình trạng ngủ, và một số mạng áp dụng cơ chế bảo vệ chặn probe. Hãy kiểm tra tài liệu bản `arping` đang dùng và bổ sung dữ liệu DHCP/IPAM, switch và log; **không coi không có reply là bằng chứng địa chỉ còn trống**.

## 5. Đo trên Windows và xác định network adapter đúng

Windows cung cấp các công cụ đọc bảng địa chỉ, route và ARP/neighbor:

~~~powershell
# Địa chỉ IPv4, interface và default gateway
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4

# Đối chiếu adapter và các trạng thái kết nối
Get-NetAdapter | Format-Table Name, Status, LinkSpeed, InterfaceDescription

# IPv4 neighbor cache theo interface
Get-NetNeighbor -AddressFamily IPv4
Get-NetNeighbor -InterfaceAlias "Ethernet" -AddressFamily IPv4

# Lệnh truyền thống: ARP cache theo interface
arp -a

# Chỉ kiểm tra ICMP, không mặc định kết quả ping xác nhận ứng dụng
ping -4 192.0.2.50
~~~

Lấy `InterfaceAlias` đúng từ máy thực tế, ví dụ `Ethernet 2` hoặc interface Wi-Fi; không nhầm Wi-Fi với VPN adapter khi route đã chọn một đường khác. Trong trường hợp sự cố tới một IP ngoài subnet, xem `Get-NetRoute` để xác định gateway cần ARP, thay vì tìm entry của địa chỉ remote.

Nếu Windows phát hiện xung đột IPv4, ghi lại nguyên văn thông báo và sự kiện trong log hệ điều hành, kèm IP, MAC, interface và mốc thời gian. Tên/ID event có thể khác giữa các phiên bản Windows, driver và cơ chế phát hiện conflict; tránh kết luận theo một Event ID chung nếu chưa xác minh sự kiện thực tế.

**Giới hạn:** `Get-NetNeighbor`/`arp -a` cho thấy ánh xạ được lưu trên **máy đang đo**, không xác nhận đó là chủ sở hữu hợp lệ. Ping có thể kích hoạt quá trình phân giải ARP nhưng ICMP Echo bị chặn; cần quan sát ARP và thông tin đích độc lập để kiểm chứng. Nếu cần bắt gói trên Windows, có thể dùng Wireshark hoặc công cụ thu thập được tổ chức phê duyệt.

## 6. Đối chiếu switch: từ MAC tới cổng và VLAN

Để tìm thiết bị nào thực sự phát frame mang một MAC, cần xem bảng MAC/FDB của switch **trên đúng VLAN**.

Ví dụ câu lệnh trên **một số hệ Cisco IOS/IOS XE** (cú pháp và khả năng hỗ trợ phụ thuộc thiết bị):

~~~text
show mac address-table vlan 20
show mac address-table address 0200.0000.5001
show interfaces status
show interfaces GigabitEthernet1/0/24
show logging
~~~

Switch khác có cú pháp tương đương hoặc có giao diện giám sát tập trung. Bảng MAC là dữ liệu **có tuổi thọ và được cập nhật khi học frame nguồn**, vì vậy một MAC không có trong bảng lúc truy vấn chưa chứng minh thiết bị đã rời mạng: nó có thể im lặng, entry đã aging, hoặc đường đi qua switch khác.

### Cách lần dấu theo chuỗi có kiểm chứng

1. **Xác định IP và VLAN** nơi host đang gặp lỗi; đừng dựa duy nhất vào subnet chữ viết nếu có overlay, proxy ARP hoặc routing đặc biệt.
2. **Đọc ARP/neighbor tại host bị lỗi**, ghi MAC đang được dùng cho IP đích hoặc default gateway.
3. **Xác thực MAC kỳ vọng** bằng hệ thống quản lý tài sản, lease DHCP, chính thiết bị sở hữu địa chỉ hoặc log HA.
4. **Tìm MAC trên switch** trong VLAN tương ứng; nếu hiện ở uplink/trunk, tiếp tục lần theo switch bên kia tới cổng access hoặc endpoint/virtualization host.
5. **Đối chiếu timestamp**, log MAC move, STP/LAG/port security, trạng thái link và thay đổi địa chỉ IP gần đây.
6. **Tái hiện có kiểm soát** khi có thể, ghi lại ARP reply và bảng MAC ở hai thời điểm trước/sau hiện tượng.

Đừng dùng OUI của địa chỉ MAC để quy chắc nhà sản xuất hoặc thiết bị. MAC có thể được gán cục bộ, thay đổi để bảo vệ riêng tư, được ảo hóa hoặc bị spoof; nó chỉ là **đầu mối** truy nguyên, chưa phải bằng chứng định danh người hoặc máy.

| Dữ liệu đối chiếu | Điều chứng minh trực tiếp | Điều còn thiếu |
| --- | --- | --- |
| Host A lưu `192.0.2.50 → ...:50:02` | A đang dùng mapping đó trong neighbor cache | ...:50:02 có phải chủ sở hữu hợp lệ? |
| ARP reply trên dây có `.50 is-at ...:50:02` | Đã có node/thiết bị trung gian phát thông điệp khai nhận mapping | Nó là host thật, proxy hay thiết bị HA? |
| Switch học `...:50:02` trên Gi1/0/18 VLAN 20 | Frame nguồn MAC đó được học từ Gi1/0/18 lúc đo | Port dẫn thẳng tới endpoint hay còn switch/vSwitch? |
| DHCP lease dành `.50` cho `...:50:01` | DHCP đã/đang cấp theo bản ghi đó | Có IP tĩnh, lease cũ, client ID khác hay triển khai sai ngoài DHCP không? |
| Host B cấu hình `.50` trên NIC `...:50:01` | B tự cấu hình địa chỉ đó | Có thiết bị thứ hai đang sử dụng? Và host khác học MAC nào? |

### DHCP, IPAM và các địa chỉ tĩnh

Trùng IP thường xuất hiện khi IP tĩnh đặt trong phạm vi pool DHCP, dải DHCP chồng giữa hai server, reservation sai, máy ảo clone cùng cấu hình hoặc một thiết bị cũ quay lại sau khi địa chỉ đã được cấp lại.

Kiểm tra ít nhất:

- Lease hiện hành và lịch sử lease của **DHCP server đúng scope/VLAN**; đối chiếu client identifier, MAC, thời điểm cấp/hết hạn.
- Reservation, exclusion, pool và bản ghi IPAM/CMDB; lưu ý địa chỉ tĩnh có thể không nằm trong lease.
- DHCP relay/VLAN và các DHCP server đang hoạt động; một DHCP rogue có thể cấp sai địa chỉ, gateway hoặc DNS, nhưng không mặc định mọi xung đột là do rogue DHCP.
- Cấu hình thực tế trên hai thiết bị nghi vấn và thời điểm chúng khởi động/đổi mạng.

Nếu dùng Windows DHCP Server, các cmdlet quản trị DHCP (nếu module và quyền truy cập được cài đúng) có thể truy vấn lease và scope, nhưng không bắt buộc phải dùng từ máy trạm. Khi chưa có quyền, nhờ đội quản lý DHCP cung cấp bản ghi với thời gian và scope tương ứng.

## 7. Những trường hợp hợp lệ dễ bị kết luận nhầm

### 7.1. Gateway dự phòng VRRP/HSRP và địa chỉ IP ảo

Hệ thống dự phòng gateway có thể dùng **virtual IP (VIP)** và **virtual MAC**. Khi thiết bị active chuyển vai, có thể phát gratuitous ARP để cập nhật neighbor cache và bảng chuyển tiếp lớp 2. Tùy giao thức/cấu hình, MAC ảo có thể giữ nguyên hoặc MAC được quảng bá thay đổi.

Nếu nhiều máy đồng thời quan sát MAC gateway thay đổi, hãy kiểm tra log FHRP, HA, trạng thái active/standby, thời điểm failover và MAC/IP VIP được phê duyệt trước khi gọi đó là xung đột. Chuyển vai hợp lệ có thể tạo gián đoạn ngắn; lỗi cần chẩn đoán có thể nằm ở việc không cập nhật kịp hoặc cấu hình HA không nhất quán.

### 7.2. Gratuitous ARP không tự động là giả mạo

Gratuitous ARP/ARP announcement thường được dùng để phát hiện xung đột, công bố địa chỉ mới sử dụng hoặc cập nhật ánh xạ sau chuyển vai. Một thông điệp “`192.0.2.50 is-at 02:...`” không đi kèm ARP request ngay trước đó **không đủ** chứng minh hành vi độc hại.

Điều quan trọng là: **ai gửi**, **trong VLAN nào**, **khi nào**, **MAC/IP đó có thuộc cấu hình hợp lệ** và **host nào bị ảnh hưởng**. Nếu nguồn không xác định liên tục công bố IP gateway, cần điều tra như một sự cố bảo mật tiềm năng phối hợp đội an ninh; không tự thao tác ARP spoofing để “thử”.

### 7.3. Proxy ARP, thiết bị cân bằng tải, overlay hoặc NAT

Router có thể trả lời ARP thay cho IP ngoài phân đoạn trong cấu hình proxy ARP. Load balancer hoặc hệ thống cluster có thể phục vụ một VIP trên nhiều node; một số thiết kế anycast và môi trường ảo hóa có cơ chế ánh xạ đặc thù. Switch không nhất thiết hiển thị MAC thật của workload: nó có thể học MAC của hypervisor, uplink tunnel hoặc gateway.

Vì vậy hãy lấy sơ đồ mạng, bản ghi VIP/HA, thông tin bridge/vSwitch và cấu hình chính thức trước khi tuyên bố “MAC khác asset inventory = giả mạo”.

### 7.4. Dynamic ARP Inspection (DAI) và DHCP snooping

DAI trên switch có thể kiểm tra ARP dựa trên binding DHCP snooping hoặc ARP ACL tùy cấu hình. Nếu thiết bị dùng IP tĩnh không có binding hợp lệ, ARP có thể bị chặn dù host, dây và port đang tốt. Triệu chứng giống neighbor không phân giải được; log DAI có thể cho biết cổng/VLAN/gói bị từ chối.

Việc khắc phục phải dựa trên chính sách cấp IP và cấu hình tin cậy của tổ chức, chẳng hạn tạo binding/ACL đúng hoặc sửa cấu hình IP. **Không tắt DAI đại trà, chuyển tất cả port sang trusted, hay bỏ qua policy** chỉ vì ARP không đi qua switch.

### 7.5. MAC randomization, thay NIC và máy ảo di trú

Thiết bị Wi-Fi có thể dùng MAC ngẫu nhiên theo SSID; máy ảo có thể chuyển host hoặc đổi vNIC; việc thay card mạng tạo MAC mới. ARP cache và DHCP record có thể khác nhau theo thời điểm mà không có hai thiết bị cùng dùng một IP. Phải nối các mốc theo sự kiện thay đổi và trạng thái endpoint thực tế.

## 8. Từ ARP tới chẩn đoán IP, TCP và dịch vụ

Giả sử người dùng không truy cập được `https://app.example.com`. Cách chọn phép đo tùy vị trí đích:

| Quan sát | Bước kiểm chứng tiếp theo | Giới hạn kết luận |
| --- | --- | --- |
| Không có route phù hợp/nhầm interface | `ip route get` hoặc `Get-NetRoute`, VLAN/VPN | Lỗi có thể ở cấu hình IP/routing, chưa cần quy cho ARP |
| Cùng VLAN, ARP cho IP đích ở `INCOMPLETE/FAILED` | Capture ARP, link/VLAN, switch MAC table, trạng thái đích | ARP không hoàn tất chưa chứng minh đích offline |
| ARP đổi liên tục giữa hai MAC không được thiết kế HA/proxy | Xác minh MAC, chủ sở hữu IP, DHCP/IPAM, port và log | Gợi ý trùng IP hoặc phản hồi ARP bất thường; cần chứng minh |
| ARP của gateway ổn định, route đúng, TCP SYN không được trả | Capture nguồn/đích, ACL/NAT/firewall/đường đi | ARP tốt chỉ xác nhận khả năng gửi frame tới next hop |
| TCP kết nối và TLS hoàn tất, HTTP 503 | Kiểm tra ingress, backend, request ID | Đừng coi bảng ARP sạch là chứng cứ dịch vụ khỏe |
| DNS lỗi nhưng truy cập với hostname và IP ép đúng TLS/HTTP lại tốt | Resolver/cơ chế phân giải tên, split DNS, proxy | Đường ARP tới gateway có thể tốt; nghi vấn ở DNS |

Nếu đích là dịch vụ ở VLAN khác hoặc Internet, ARP cache chỉ xác minh **next hop cục bộ**. Nó không bảo đảm mọi hop tiếp theo có route hoặc policy phù hợp. Lỗi ARP và lỗi DNS đều có thể khiến người dùng nói “không tìm được server”, nhưng các phép thử cần phân biệt rõ:

- **DNS**: tên miền có trả IP đúng ngữ cảnh không?
- **ARP**: IP next hop cục bộ có được ánh xạ sang MAC và chuyển frame được không?
- **TCP**: phiên tới IP:cổng đích có bắt tay thành công không?
- **TLS/HTTP**: hostname, chứng chỉ, request và chức năng ứng dụng có hoạt động không?

Không dùng truy cập trực tiếp `https://IP` làm đối chứng tương đương `https://hostname`: thay IP trong URL có thể làm đổi TLS SNI, tên xác minh chứng chỉ và HTTP Host. Nếu cần tách DNS khỏi kết nối, dùng phép thử giữ hostname như `curl --resolve`, với IP đã xác minh thuộc dịch vụ và lưu ý proxy có thể thực hiện kết nối đích thay client.

## 9. Quy trình điều tra theo bằng chứng

### Bước 1 — Chốt phạm vi và cách tái hiện

Ghi IP đích/gateway, hostname và thao tác, VLAN, interface, mạng, thiết bị bị lỗi, khoảng thời gian, tần suất và điểm đối chứng thành công. Hỏi xem những người cùng VLAN có gặp lỗi giống nhau hay chỉ một máy/thiết bị.

### Bước 2 — Xác định IP cần ARP

Đọc route trên host. Với đích cùng subnet/on-link, IP đích thường là neighbor cần tra; với đích qua router, neighbor là IP của next hop. Ghi interface/nguồn IPv4 thực đang sử dụng.

### Bước 3 — Ghi dữ liệu neighbor trước và trong lỗi

Lấy hai hoặc nhiều ảnh chụp neighbor cache với timestamp; so IP → MAC và trạng thái `REACHABLE/STALE/FAILED`. Nếu nghi có thay đổi nhanh, mở capture ARP hạn chế thời gian để xem **các phản hồi thực tế**, không chỉ trạng thái cuối trong cache.

### Bước 4 — Xác nhận MAC và owner qua nguồn độc lập

Đối chiếu DHCP/IPAM, cấu hình host dự kiến, VIP/HA, MAC table của switch và port/VLAN thực. Tìm xem hai MAC là hai host riêng, một cặp HA, proxy ARP hoặc cùng một thiết bị đã thay NIC.

### Bước 5 — So mức ảnh hưởng và thời điểm

So thời gian thay đổi MAC/ARP reply với TCP timeout, phiên ứng dụng rớt, log DHCP/DAI, MAC move, sự kiện HA và thay đổi cấu hình. Nếu sự cố không tái hiện được, ghi rõ điều chưa thấy; một bản ghi ARP cũ không đủ khẳng định nguyên nhân hiện tại.

### Bước 6 — Đặt giả thuyết rồi chọn phép thử phân biệt

Ví dụ “B và C trùng `192.0.2.50`” sẽ dự đoán có **hai endpoint thực tế đang cấu hình** địa chỉ ấy hoặc có bằng chứng ARP khác nhau không thuộc HA/proxy. “Neighbor cache cũ” dự đoán chỉ có một endpoint hợp lệ và sự khác biệt được giải thích bằng thay MAC/migration/aging. Chọn phép kiểm tra ít gây tác động nhất để phân biệt hai giả thuyết.

### Bước 7 — Xử lý theo quy trình và đo lại

Chỉ sau khi xác minh owner IP mới phối hợp đội quản trị sửa cấu hình tĩnh, reservation, pool, VLAN hoặc chính sách ARP tương ứng. Trong môi trường sản xuất, đổi IP, vô hiệu hóa card, clear ARP hàng loạt, sửa static neighbor hoặc tắt DAI có thể cắt kết nối của thiết bị khác. Xác nhận sau xử lý bằng **cùng phép thử, cùng điểm đo, cùng phạm vi**, kết hợp log và theo dõi qua nhiều chu kỳ cache.

## 10. Tình huống thực hành có lời giải

### Tình huống A: Máy in trùng IP với máy giám sát

**Bối cảnh giả định:** IP máy in tại kho là `192.0.2.50`, MAC đúng `02:00:00:00:50:01`, theo IPAM là IP tĩnh. Sau khi cài một thiết bị giám sát mới, người dùng báo in lúc được lúc không.

| Nguồn quan sát | Bằng chứng cùng cửa sổ 10:03–10:08 |
| --- | --- |
| Host A trong VLAN 20 | Neighbor entry của `.50` luân phiên giữa `...:50:01` và `...:50:02` |
| Capture ARP trên A | ARP reply cho `192.0.2.50` đến từ cả hai MAC trong VLAN 20 |
| DHCP/IPAM | `.50` đã được đăng ký cho máy in; không có lease DHCP cho `.50` |
| Switch | `...:50:01` học từ port máy in, `...:50:02` học từ cổng nối thiết bị giám sát mới |
| Cấu hình thiết bị giám sát | Ghi nhận đã được cấu hình tĩnh `192.0.2.50` |
| HA/proxy ARP | Không có thiết kế VIP/proxy liên quan địa chỉ này |

**Kết luận:** Có bằng chứng mạnh về **hai thiết bị vật lý cùng được cấu hình một IPv4**. Điều này phù hợp với kết nối tới máy in bị chuyển hướng gián đoạn. Cần phối hợp chủ sở hữu thiết bị giám sát sửa sang địa chỉ được cấp hợp lệ, kiểm tra lại ARP trên A và xác nhận việc in ổn định. Không chọn cách ép MAC tĩnh trên mọi máy trạm vì sẽ che xung đột gốc.

### Tình huống B: Đổi MAC gateway sau failover

**Bối cảnh giả định:** Nhiều host báo gateway `192.0.2.1` đổi MAC trong vài giây, đồng thời có một phiên TCP ngắt. Log HA ghi nhận router active vừa chuyển vai theo kế hoạch.

**Điều cần kiểm tra:** Đó có phải VIP của HSRP/VRRP không? MAC mới có phù hợp thiết kế không? Có gratuitous ARP từ đúng router/VLAN vào đúng thời điểm không? Failover dự kiến gây gián đoạn bao lâu?

**Kết luận có giới hạn:** Việc thay MAC được giải thích **có thể** là hoạt động HA hợp lệ. Nếu phiên TCP gián đoạn lâu hơn mục tiêu hoặc neighbor không được cập nhật ở một số host, cần phân tích quá trình hội tụ và cache tại các điểm đó; không mặc nhiên gọi đó là tấn công ARP hoặc hai gateway cùng gán sai IP.

### Tình huống C: Máy tĩnh bị chặn bởi DAI

**Bối cảnh giả định:** Một thiết bị điều khiển dùng IP tĩnh mới thay port; link up, địa chỉ và route trên máy đúng, nhưng host cùng VLAN không học được ARP của thiết bị. Switch ghi log DAI deny ở port mới và không có DHCP snooping binding hợp lệ cho IP tĩnh.

**Nhận định:** Nghi vấn ARP bị chặn bởi chính sách **DAI/binding**, chưa có bằng chứng trùng IP. Phối hợp đội mạng cập nhật chính sách/binding phù hợp quy trình IP tĩnh và xác minh sau thay đổi. Không tắt toàn bộ bảo vệ ARP trên VLAN để “thử cho nhanh”.

### Tình huống D: MAC flapping không đi kèm trùng IP

**Bối cảnh giả định:** Switch thông báo một MAC di chuyển luân phiên giữa hai port uplink, nhưng không có bằng chứng hai máy khai nhận cùng IP. Hệ thống vừa thay cấu hình LAG giữa hai switch.

**Nhận định:** Hướng điều tra ưu tiên là topology, LAG/STP, đường học MAC và khả năng loop hoặc cấu hình switch sai. Chỉ khi có capture và xác minh cấu hình IP mới được thêm giả thuyết “trùng IP”. Điều này minh họa vì sao **MAC move và duplicate IPv4 không thể đồng nhất**.

## 11. Mẫu báo cáo và quy tắc bàn giao

~~~text
Sự cố / thao tác bị lỗi: ...
Thời điểm và múi giờ: ...
Máy nguồn / IP nguồn / interface / VLAN: ...
IP đích hoặc gateway next hop cần ARP: ...
Route đã kiểm tra: ...
Neighbor entry lúc t1: IP -> MAC, trạng thái ...
Neighbor entry lúc t2: IP -> MAC, trạng thái ...
Capture ARP: sender IP, sender MAC, target IP, op, timestamp, VLAN ...
DHCP lease / IPAM owner / IP tĩnh: ...
Switch MAC table: VLAN, MAC, port/uplink, timestamp ...
Log liên quan: MAC move, DAI, DHCP, HA, thay đổi thiết bị ...
Điểm tốt đối chứng: ...
Đánh giá: trùng IP / stale ARP / HA / proxy ARP / MAC move / chưa rõ
Bằng chứng hỗ trợ và các ngoại lệ: ...
Ảnh hưởng nghiệp vụ và bước kiểm chứng tiếp theo: ...
Chủ sở hữu xử lý / cập nhật kế tiếp: ...
~~~

Không đưa vào ticket nội dung packet capture hoặc log có dữ liệu khách hàng không cần thiết, mật khẩu, token hay định danh người dùng. Chỉ thu thập trên interface/VLAN được phép quan sát; hạn chế thời gian và số lượng gói. Báo cáo nên tách **quan sát trực tiếp** (ARP reply, MAC table, lease, cấu hình host) khỏi **suy luận** (thiết bị nào gây ra xung đột).

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Từ máy `192.0.2.21/24` truy cập server `198.51.100.60` qua default gateway `192.0.2.1`. Nên tìm địa chỉ nào trong ARP cache của máy trạm trước?

**Đáp án:** `192.0.2.1`, vì frame Ethernet đi tới next hop gateway. Không kỳ vọng máy trạm ARP trực tiếp cho server ở subnet khác trong cấu hình routing thông thường.

**Câu 2.** Linux báo neighbor `192.0.2.50` là `STALE`. Điều đó có nghĩa mapping sai?

**Đáp án:** Không. STALE thường chỉ là entry chưa được xác minh gần đây. Cần xem quá trình refresh, lưu lượng thực và ARP reply khi tái hiện lỗi.

**Câu 3.** Capture cho thấy cùng IPv4 được hai MAC khác nhau khai nhận. Đã đủ kết luận hai máy vật lý trùng IP chưa?

**Đáp án:** Chưa. Phải loại trừ proxy ARP, VIP/HA, chuyển đổi hợp lệ và xác minh cấu hình IP thực tế trên các thiết bị tương ứng.

**Câu 4.** Switch báo cùng MAC học lúc ở port 10, lúc ở port 24. Có chứng minh xung đột IP không?

**Đáp án:** Không. Đây là MAC move/flap ở lớp 2; kiểm tra LAG, STP, loop, VM migration, uplink và topology. Trùng IP là giả thuyết riêng cần dữ liệu IP→MAC.

**Câu 5.** Máy IP tĩnh không được host khác ARP tới; log switch ghi DAI deny vì không có DHCP binding. Nên làm gì?

**Đáp án:** Xác minh thiết kế DAI/DHCP snooping và cấu hình IP tĩnh, phối hợp cập nhật binding/ARP ACL theo chính sách, đo lại. Không tắt DAI hàng loạt hoặc gán tĩnh MAC khắp mạng.

**Câu 6.** Sau chuyển đổi HA, nhiều host thấy gateway đổi MAC và nhận gratuitous ARP. Đây luôn là ARP spoofing?

**Đáp án:** Không. Đối chiếu VIP, virtual MAC, log active/standby và thời điểm failover; gratuitous ARP có vai trò hợp lệ trong cập nhật ánh xạ. Chỉ điều tra giả mạo nếu nguồn hoặc hành vi không phù hợp thiết kế.

**Bài thực hành kết thúc:** Trong một VLAN thử nghiệm được phép, chọn host nguồn A và một IP đích/gateway hợp lệ. Ghi route, neighbor entry, một cửa sổ capture ARP ngắn, nguồn sở hữu IP từ DHCP/IPAM và port MAC từ switch (hoặc dữ liệu mô phỏng nếu không có quyền switch). Đưa ra **hai giả thuyết cạnh tranh**, chọn một phép đo giúp phân biệt chúng, rồi viết kết luận có **bằng chứng, giới hạn và bước kiểm chứng tiếp theo**. Chỉ tuyên bố “trùng IPv4” sau khi đã xác minh có nhiều thiết bị cùng sử dụng địa chỉ và loại trừ các cơ chế hợp lệ như proxy ARP và HA.
