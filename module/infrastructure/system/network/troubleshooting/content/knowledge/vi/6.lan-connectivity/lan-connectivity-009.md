# Phân biệt cổng có link với cổng được phép chuyển tiếp dữ liệu

## 1. Vì sao đèn link sáng mà người dùng vẫn mất mạng?

Một máy tính cắm dây Ethernet, đèn ở NIC và switch đều sáng, hệ điều hành báo **Connected – 1.0 Gbps**, nhưng máy không nhận DHCP, không liên lạc được với gateway hoặc chỉ truy cập được mạng khách. Quan sát đó **không mâu thuẫn**: cổng có thể đã thiết lập liên kết vật lý, trong khi dữ liệu người dùng chưa được phép chuyển tiếp qua cổng, qua VLAN hoặc qua cả đường đi.

Trong module **NETWORK_TROUBLESHOOTING**, mục tiêu là khoanh vùng sự cố bằng bằng chứng từ máy khách, switch, log và gói tin; sau đó mới kiểm tra DNS, IP/routing, TCP, TLS và HTTP. Bài học thuộc chương **Mạng cục bộ** này tập trung vào ranh giới rất dễ nhầm:

- **Link up:** PHY hai đầu có thể thiết lập liên kết với tốc độ/chế độ phù hợp; ở một số nền tảng trạng thái operational còn phản ánh điều kiện logic riêng.
- **Được phép chuyển tiếp dữ liệu:** frame/gói thuộc **VLAN, hướng, giao thức và phiên kết nối cụ thể** thỏa các điều kiện của STP, xác thực, chính sách cổng, VLAN/trunk, LAG, ACL và thiết bị tiếp theo.
- **Ứng dụng hoạt động:** sau khi LAN chuyển tiếp được dữ liệu, IP/routing, DNS, TCP, TLS, HTTP và backend vẫn còn có thể gây lỗi.

**Mục tiêu sau bài:** đọc và diễn giải chính xác trạng thái link/admin/STP/authentication; nhận biết trường hợp “cổng lên nhưng dữ liệu bị chặn”; kiểm chứng bằng phép thử cùng nguồn, VLAN, hướng và thời điểm; viết kết luận chỉ đến mức bằng chứng xác nhận.

> Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` dùng trong ví dụ là địa chỉ dành cho tài liệu. Các lệnh chỉ minh họa cách đo; thay bằng thiết bị và đích mà bạn được phép kiểm thử.

## 2. Bốn trạng thái cần tách riêng

Đừng đọc một trường `up` hoặc một đèn xanh như câu trả lời cho toàn bộ vấn đề. Ít nhất phải biết **bốn nhóm trạng thái** sau.

| Nhóm trạng thái | Ý nghĩa | Ví dụ giá trị | Điều chưa được chứng minh |
| --- | --- | --- | --- |
| **Administrative** | Cổng được quản trị cho hoạt động hay bị tắt | `admin up`, `administratively down` | Admin up không chứng minh có dây, không chứng minh được phép chuyển tiếp |
| **Physical/operational link** | Liên kết đã thiết lập hay mất tín hiệu; có thể cho biết speed/duplex | `connected`, `link up`, `1 Gbit/s full-duplex` | Link up không chứng minh VLAN đúng hay STP cho forwarding |
| **Control-plane/port eligibility** | STP, 802.1X/NAC, LACP, port security và các chính sách có cho luồng cụ thể đi tiếp? | `forwarding`, `discarding`, `authorized`, `unauthorized`, `selected` | Một trạng thái forwarding/authorized riêng lẻ không chứng minh mọi lưu lượng được phép |
| **Data-plane reachability** | Frame/gói thực sự đi từ nguồn đến đích và nhận phản hồi ở phạm vi thử | ARP exchange, MAC learned, DHCP ACK, TCP connected | Một phép thử thành công không chứng minh mọi VLAN, ứng dụng, thời điểm hay hướng đều hoạt động |

Một cổng Ethernet có thể ở trạng thái **link up, speed 1000 Mb/s**, đồng thời:

- STP đặt cổng vào **discarding** cho một VLAN/instance để tránh vòng lặp;
- phiên xác thực **802.1X chưa authorized**, nên lưu lượng thông thường bị hạn chế;
- access port được gán sai **VLAN**, hoặc uplink trunk không cho VLAN đó đi qua;
- cổng thuộc EtherChannel/LAG nhưng member **không được đưa vào luồng dữ liệu**;
- chính sách **port security**, ACL, storm control, DHCP snooping, Dynamic ARP Inspection hoặc IP Source Guard chặn một nhóm frame;
- cổng vẫn forwarding ở LAN nhưng thiếu route, DNS, TCP listener, chứng chỉ TLS hoặc ứng dụng lỗi.

Ngược lại, cổng báo **down** có thể do admin shutdown, port bị err-disable, mất tín hiệu hoặc thiết bị không thương lượng được liên kết; điều này thuộc bước điều tra khác. Một số nền tảng hiển thị cổng bị chính sách vô hiệu thành oper down, nên **không mặc định mọi sự cố port security đều là “link up nhưng bị chặn”**.

### 2.1. Hình dung theo hai mặt phẳng điều khiển và dữ liệu

~~~mermaid
flowchart LR
    H["Host NIC<br/>Link: UP"] --> A["Switch access port<br/>Admin/oper: UP"]
    A --> B{"STP có forwarding<br/>cho VLAN này?"}
    B -->|Không| X["Không chuyển tiếp frame người dùng"]
    B -->|Có| C{"802.1X / policy<br/>cho phiên này?"}
    C -->|Không| Y["Chỉ lưu lượng được cho phép theo policy"]
    C -->|Có| D{"VLAN, trunk, LAG,<br/>ACL và bảo vệ hợp lệ?"}
    D -->|Không| Z["Bị loại hoặc không đi đúng mạng"]
    D -->|Có| E["Chuyển frame đến hop kế"]
    E --> F["Cần tiếp tục kiểm tra<br/>IP / DNS / TCP / TLS / HTTP"]
~~~

Sơ đồ là mô hình tư duy, không phải thứ tự xử lý bắt buộc của mọi ASIC/switch. Một chính sách có thể tác động trước hoặc sau bước học MAC, theo ingress/egress hoặc tùy VLAN. Một số frame điều khiển như **BPDU, EAPOL, LACP, LLDP** vẫn có thể được xử lý trong những trạng thái mà frame dữ liệu người dùng bị ngăn; việc thấy một số frame điều khiển **không đồng nghĩa** cổng đang chuyển tiếp lưu lượng ứng dụng.

## 3. STP: link up nhưng trạng thái forwarding phụ thuộc VLAN hoặc instance

### 3.1. Vì sao STP có thể chặn dữ liệu?

Switch lớp 2 thường có các liên kết dự phòng. Nếu mọi đường cùng chuyển frame trong một miền quảng bá không có cơ chế kiểm soát, vòng lặp có thể gây broadcast storm và MAC flapping. **Spanning Tree Protocol (STP)** chọn các đường được phép chuyển tiếp và chặn đường dự phòng để giữ topology không có vòng lặp logic.

Với RSTP/MSTP, các trạng thái phổ biến là:

| Trạng thái | Nhận/xử lý control frame? | Học địa chỉ MAC từ frame dữ liệu? | Chuyển tiếp frame dữ liệu người dùng? |
| --- | --- | --- | --- |
| **Discarding** | Có thể nhận/xử lý BPDU theo vai trò cổng | Không, theo hoạt động STP thông thường | **Không** |
| **Learning** | Có | **Có** | **Chưa** |
| **Forwarding** | Có | **Có** | **Có**, nếu các chính sách khác cũng cho phép |

Các cách triển khai STP cũ còn dùng tên **blocking, listening, learning, forwarding, disabled**. Đừng lấy tên trạng thái giữa các chuẩn/thiết bị rồi suy chúng hoàn toàn tương đương trong mọi trường hợp.

Đặc biệt, **forwarding có thể là theo VLAN hoặc STP instance**:

- Với PVST+/Rapid-PVST+, một cổng trunk có thể forwarding VLAN 10 và blocking/discarding VLAN 20.
- Với MSTP, các VLAN được ánh xạ vào instance; cần kiểm tra **VLAN nào thuộc instance nào** và trạng thái cổng ở instance đó.
- Với thiết bị hoặc bridge không dùng per-VLAN STP, cần dùng đúng cách trình bày topology của nền tảng đó.

**Ví dụ:** trunk SW-A ↔ SW-B có link up; VLAN 10 vẫn truy cập được ứng dụng, VLAN 20 không đi được trên nhánh này. Chỉ nhìn `show interfaces status` thấy connected sẽ không phát hiện nguyên nhân; phải xem STP và VLAN 20 trên đúng cổng/đúng instance. Nếu STP chặn một nhánh, lưu lượng VLAN 20 **có thể** đi theo một nhánh forwarding khác; không tự suy rằng cả VLAN 20 mất mạng.

### 3.2. Edge port và BPDU Guard

Port nối máy người dùng thường được cấu hình như **edge/PortFast** theo thiết kế, giúp nhanh vào forwarding khi an toàn. Nếu edge port nhận BPDU và có **BPDU Guard**, nhiều nền tảng sẽ đưa cổng vào trạng thái err-disabled hoặc vô hiệu theo chính sách. Khi đó có thể quan sát cổng down chứ không phải link up liên tục.

Đừng “sửa” bằng cách vô hiệu BPDU Guard hay ép forwarding khi chưa hiểu topology. Một thiết bị cắm nhầm switch mini dưới bàn có thể tạo vòng lặp thực sự; chính sách bảo vệ đang làm đúng nhiệm vụ.

### 3.3. Đọc trạng thái STP cần ghi những gì?

Ghi **cổng, VLAN/instance, role, state, thời điểm và thay đổi topology gần nhất**. Câu “STP forwarding” chỉ hữu ích khi biết forwarding **cho VLAN nào**. Đồng thời xem log topology changes, đường dự phòng khác và thông tin link flap; STP thay trạng thái sau thay đổi topology là hành vi có thể bình thường trong khoảng hội tụ, nhưng mất mạng kéo dài cần xem nguyên nhân gốc.

## 4. Xác thực và kiểm soát truy cập: 802.1X, NAC, MAB, port security

### 4.1. 802.1X: PHY vẫn sáng khi người dùng chưa được cấp quyền

Trong mô hình 802.1X, **supplicant** trên máy khách trao đổi với **authenticator** (thường là switch), còn máy chủ xác thực như RADIUS quyết định quyền truy cập. Trước khi được authorized, switch có thể cho phép các frame phục vụ xác thực (chẳng hạn EAPOL) nhưng chặn dữ liệu mạng thông thường theo chính sách.

Triệu chứng điển hình:

- NIC hiển thị connected, switch báo link up.
- Máy không nhận được DHCP hoặc chỉ vào mạng guest/quarantine.
- Phiên 802.1X báo `unauthorized`, `authentication failed`, `no response` hoặc được gán VLAN/chính sách khác mong đợi.
- Máy khác trên cùng cổng **có thể** có kết quả khác do danh tính, chứng chỉ, MAC, nhóm chính sách hoặc trạng thái phiên.

**MAB (MAC Authentication Bypass)** có thể cho phép đánh giá thiết bị bằng MAC khi không chạy 802.1X; mức quyền phụ thuộc cấu hình chính sách. MAC đã được nhận diện không tự chứng minh phiên có quyền truy cập mọi dịch vụ.

Các trạng thái `authenticated` và `authorized` cần đọc theo ý nghĩa của chính nền tảng: một phiên có thể xác thực danh tính thành công nhưng chỉ được gán **VLAN hạn chế, ACL động hoặc Security Group**. Khi đó link up và có địa chỉ IP vẫn không đủ cho nghiệp vụ mong muốn.

### 4.2. Port security có thể hạn chế, loại frame hoặc vô hiệu cổng

Tùy cấu hình, port security thường giới hạn MAC được học/truy cập và chọn hành động khi vi phạm:

| Dạng hành động minh họa | Biểu hiện có thể thấy |
| --- | --- |
| **Protect** | Frame từ nguồn MAC vi phạm bị loại, có thể ít hoặc không có log tùy nền tảng |
| **Restrict** | Loại frame vi phạm đồng thời tăng counter/log/trap tùy thiết bị |
| **Shutdown/err-disable** | Vô hiệu cổng hoặc trạng thái chuyển tiếp; trạng thái link/oper có thể xuống |

Tên chế độ và hành vi cụ thể phụ thuộc switch/phiên bản. Cần kiểm tra **điều kiện vi phạm và counter** trước khi quyết định cổng hỏng. Các trường hợp thường gặp là thay laptop, kết nối dock/điện thoại IP, chạy hypervisor/VM bridge hoặc cắm thêm switch làm xuất hiện nhiều MAC.

Không tắt port security hoặc đổi giới hạn MAC để thử trên hệ thống sản xuất nếu chưa được phép; việc đó có thể phá chính sách kiểm soát truy cập.

## 5. VLAN và trunk: cổng forwarding nhưng frame đi sai nơi hoặc bị cắt ở uplink

Một cổng có thể forwarding theo STP nhưng vẫn không có đường đến gateway dự kiến vì VLAN hoặc trunk.

### 5.1. Access port, trunk và gắn thẻ VLAN

- **Access port:** thường nhận frame không gắn thẻ của host vào một VLAN được cấu hình. Một số thiết bị đồng thời có cơ chế voice VLAN cho điện thoại IP; không coi mọi access port chỉ mang đúng một loại lưu lượng.
- **Trunk:** mang nhiều VLAN qua 802.1Q, theo danh sách VLAN được cho phép, trạng thái active, pruning và STP forwarding. Native VLAN/untagged behavior phải phù hợp hai đầu.
- **VLAN được phép trên port chưa đủ:** VLAN còn phải tồn tại ở switch liên quan, được chuyển tiếp trên toàn đường, có đích/gateway đúng và không bị chính sách khác chặn.

Ví dụ đường đi:

~~~mermaid
flowchart LR
    H["PC<br/>VLAN 20"] --> A["SW-A<br/>Gi1/0/12 ACCESS VLAN 20"]
    A --> T["SW-A trunk<br/>VLAN 10,20"]
    T --> U["SW-B trunk<br/>chỉ VLAN 10"]
    U --> G["Gateway VLAN 20"]
~~~

Trong tình huống minh họa, đèn link trên host access port, trunk hai đầu đều có thể sáng. Nhưng VLAN 20 bị loại khỏi danh sách được phép ở một phía trunk, nên frame VLAN 20 không đi qua đúng đoạn. Sự cố có thể khiến **ARP tới gateway VLAN 20 không nhận reply**, trong khi VLAN 10 vẫn hoạt động bình thường.

Không kết luận từ một `show interfaces trunk` trên một đầu: cần đối chiếu **hai đầu và cả đường**, gồm VLAN allowed/active/STP state. Trên access port, việc không xuất hiện trong danh sách trunk là bình thường.

### 5.2. Native VLAN, tagged/untagged và VLAN động

Nếu hai đầu trunk có native VLAN khác nhau, frame không gắn thẻ có thể bị ánh xạ vào VLAN không mong muốn, gây rò rỉ/gián đoạn lưu lượng và cảnh báo tùy nền tảng. Chỉ đánh giá bằng kiểm chứng cấu hình và frame khi được phép; **không thử đổi native VLAN trên trunk sản xuất để dò lỗi**.

Với 802.1X/NAC, VLAN có thể được gán động sau xác thực. Khi đó “trên running config là access VLAN 20” có thể chưa phản ánh toàn bộ VLAN áp cho phiên thiết bị. Cần xem cả **session authorization result** và forwarding thực tế.

### 5.3. MAC learning không đồng nghĩa end-to-end reachability

Switch thường học địa chỉ MAC nguồn từ các frame đủ điều kiện nhận vào VLAN và port. Khi kiểm tra bảng MAC:

- **Không thấy MAC:** có thể host chưa gửi frame gần đây, entry đã aging, control policy chặn, cổng STP discarding, VLAN sai hoặc kiểm tra sai switch/VLAN.
- **Thấy MAC đúng port/VLAN:** có bằng chứng switch đã học MAC nguồn từ đường đó; **chưa chứng minh** frame đích được chuyển tới gateway hoặc ứng dụng.
- **MAC di chuyển liên tục giữa cổng:** có thể do mobility, loop, LAG/MLAG thiết kế không đúng hoặc thiết bị được chuyển cổng; cần xem log và topology thay vì kết luận ngay “loop”.

Nếu host gửi qua VLAN 20 mà switch học MAC ở VLAN 30, đây là dấu hiệu có giá trị để kiểm tra phân loại ingress, session NAC hoặc tagging.

## 6. LAG/LACP, bảo vệ và chính sách tầng 2

### 6.1. Link từng thành viên LAG có thể up nhưng chưa chuyển tiếp

Trong **Link Aggregation Group (LAG/EtherChannel)**, nhiều đường vật lý được gom thành một liên kết logic. LACP quyết định thành viên nào tham gia gom nhóm; tùy triển khai, một member có thể link up nhưng **standby, individual, suspended, unselected** hoặc không được phép chuyển dữ liệu của port-channel.

Kiểm tra đồng thời:

- Trạng thái **member link** và trạng thái **port-channel logic**;
- LACP partner/system ID, key và khả năng tương thích thành viên;
- VLAN/trunk/STP/policy trên port-channel theo thiết kế;
- Các counters phân bố lưu lượng trên thành viên.

Không thử chuyển từng dây của uplink/port-channel khi chưa hiểu thiết kế HA; thay đổi member có thể làm gián đoạn nhiều VLAN. Ngoài ra, không mặc định mỗi flow sẽ được chia đều cho mọi member: LAG thường phân bổ theo hash, nên một phép thử với một flow có thể chỉ đi qua một member.

### 6.2. Những chính sách lọc dữ liệu khác

| Cơ chế | Điều có thể xảy ra dù link up | Dấu hiệu nên xem |
| --- | --- | --- |
| **PACL/VACL/ACL, chính sách lớp 2–3** | Chặn một địa chỉ, giao thức, hướng hoặc VLAN, trong khi lưu lượng khác vẫn đi | Rule/counters, thứ tự chính sách, ingress/egress, đích và thời điểm |
| **Storm control** | Giới hạn broadcast/multicast/unknown unicast quá ngưỡng; trên một số nền tảng có thể shutdown port | Counter drops, threshold, log, lưu lượng khi tải |
| **DHCP snooping** | Loại DHCP server message từ untrusted port hoặc gói DHCP vi phạm quy tắc | Trust state, binding table, violation counters, log DHCP |
| **Dynamic ARP Inspection (DAI)** | Loại ARP không hợp lệ theo binding/chính sách | ARP inspection counters, DHCP snooping bindings, VLAN áp dụng |
| **IP Source Guard** | Chặn IP từ nguồn không khớp binding cho phép | Binding, applied policy và counter bị loại |
| **Port isolation/private VLAN** | Chặn lưu lượng giữa các host trong cùng phân đoạn theo thiết kế | Loại port, community/isolation và đích được phép |
| **MACsec hoặc bảo vệ link chuyên biệt** | Link vật lý hoạt động nhưng data plane chưa xác thực/mã hóa phù hợp | Session state, counters encrypt/decrypt, policy hai đầu |

**Các cơ chế này khác nhau về lớp, hướng và phạm vi tác động.** Ví dụ DAI có thể loại ARP khiến máy không học được MAC gateway, dẫn đến không gửi được IP tới gateway; đây là hiện tượng tầng 2 có biểu hiện như lỗi IP. DHCP snooping có thể khiến máy không nhận IP, nhưng đổi DHCP server sẽ không chữa được chính sách trust sai nếu không có bằng chứng phù hợp.

Một link up không nói điều gì về tình trạng các **hàng đợi egress**: drops do tắc nghẽn hoặc chính sách QoS có thể làm mất frame khi lưu lượng cao, dù STP và VLAN đều cho forwarding.

## 7. Đọc trạng thái từ máy khách: liên kết và khả năng truyền thật

### 7.1. Windows: xác định adapter, IP, gateway và neighbor

Ví dụ PowerShell đọc trạng thái:

~~~powershell
# Tìm đúng adapter; có thể có VPN, NIC ảo hoặc nhiều Ethernet
Get-NetAdapter |
    Format-Table Name, InterfaceDescription, Status, LinkSpeed -AutoSize

# Kiểm tra IP/gateway/DNS trên interface thực tế
Get-NetIPConfiguration -InterfaceAlias "Ethernet"

# Số lượng frame/gói và lỗi mà driver công bố
Get-NetAdapterStatistics -Name "Ethernet" | Format-List *

# Neighbor table (IPv4/IPv6): đọc theo đúng InterfaceIndex nếu có nhiều card
Get-NetNeighbor |
    Select-Object InterfaceIndex, IPAddress, LinkLayerAddress, State
~~~

Các lệnh này **không chứng minh** switch cho forwarding. Ví dụ `Status=Up` và `LinkSpeed=1 Gbps` chỉ hỗ trợ nhận định link đang hoạt động theo báo cáo của NIC; thông tin địa chỉ/gateway/neighbor mới giúp xác định tầng kế tiếp.

Kiểm tra dịch vụ bằng các phép thử đích cụ thể:

~~~powershell
# Địa chỉ gateway minh họa; ping có thể bị giới hạn hoặc chặn ICMP
ping -n 10 192.0.2.1

# Thử TCP tới dịch vụ thật, sau khi đã xác minh hostname/đường đi
Test-NetConnection -ComputerName app.example.com -Port 443
~~~

**Không nhận phản hồi ping không đủ chứng minh cổng switch chặn frame:** gateway có thể chặn ICMP, host dùng IP/subnet sai, ARP chưa hoàn tất, hoặc route đi qua interface khác. Cần đối chiếu bảng neighbor và lưu lượng thực tế cùng thời gian.

### 7.2. Linux: quan sát link, địa chỉ, neighbor và gói

~~~bash
# Xác định interface, admin/oper state, địa chỉ
ip -br link
ip -br addr

# Kiểm tra chi tiết link và counter trên đúng adapter
ip -s -s link show dev enp3s0
sudo ethtool enp3s0

# Route được chọn tới gateway và dịch vụ
ip route get 192.0.2.1
ip route get 198.51.100.20

# Bảng neighbor theo interface
ip neigh show dev enp3s0

# Kiểm tra phản hồi từ gateway (nếu được phép dùng ICMP)
ping -c 10 192.0.2.1
~~~

Nếu host có nhiều VLAN subinterface, bridge, bond hoặc namespace, cần xác định **interface thực sự phát frame**. Ví dụ `enp3s0.20` có thể là subinterface gắn thẻ VLAN 20, còn `enp3s0` là NIC vật lý; kết luận về tagging cần đặt probe đúng nơi và biết offload đang hoạt động.

**Không đọc một bản ghi neighbor ở trạng thái STALE như “lỗi mạng”:** nó có thể là thông tin còn cache chờ xác minh. Việc có bản ghi REACHABLE cũng không chứng minh giao tiếp ở mọi thời điểm hay mọi giao thức; hãy gắn với phép thử hiện tại.

### 7.3. ARP/DHCP là phép thử phân biệt hữu ích

Khi máy không có IP hoặc không tới gateway, hãy hỏi:

1. Máy có gửi **DHCP Discover/Request** và nhận Offer/Ack không (trên cùng VLAN theo đường thiết kế)?
2. Nếu có IP hợp lệ, máy có gửi **ARP request** cho gateway và nhận ARP reply không?
3. Switch có học MAC nguồn đúng VLAN/port, thấy counters ingress tăng và có forwarding egress phù hợp không?

Một capture **được cấp quyền** trên máy Linux có thể dùng:

~~~bash
# Chỉ bắt ARP và DHCP trên interface đã xác minh; dừng sau khoảng đo cần thiết
sudo tcpdump -ni enp3s0 -e -vv \
  'arp or (udp and (port 67 or port 68))'
~~~

Với IPv6, quan sát **Neighbor Discovery (ICMPv6 NS/NA)** tương đương về vai trò phân giải địa chỉ link; không dùng việc vắng ARP để kết luận IPv6 bị lỗi, và không chặn ICMPv6 một cách tùy tiện vì NDP phụ thuộc nó.

**Giới hạn capture:** bắt tại host chứng minh host/capture point đã quan sát gì; chưa chứng minh frame đã đi qua switch hoặc bị rơi ở hop nào. Bắt tại switch bằng SPAN/mirror cần được quản trị cho phép, hiểu đường ingress/egress và giới hạn mirror; VLAN tag có thể bị hardware offload hoặc NIC strip nên không luôn hiển thị. Chỉ thu dữ liệu cần thiết vì gói DHCP, ARP và traffic khác có thể chứa thông tin thiết bị/người dùng.

## 8. Đọc trạng thái từ switch: liên kết, VLAN, STP và quyền chuyển tiếp

Ví dụ dưới đây dùng **cú pháp đọc trạng thái theo kiểu Cisco IOS/Catalyst**; lệnh thực tế, tên trạng thái và khả năng hiển thị khác nhau theo phiên bản/platform. Đổi tên `GigabitEthernet1/0/12` và VLAN `20` đúng hạ tầng; chỉ dùng lệnh có quyền hợp lệ.

### 8.1. Xem link và cấu hình port

~~~text
show interfaces status
show interfaces GigabitEthernet1/0/12
show interfaces GigabitEthernet1/0/12 switchport
show running-config interface GigabitEthernet1/0/12
show logging
~~~

Cần ghi:

- **Admin/oper status**, tốc độ, duplex và các lần link flap;
- Access VLAN hay trunk, native VLAN và mode thực tế;
- Giới hạn VLAN được phép và policy gắn port;
- Error, discard, ingress/egress counters cùng thời điểm lỗi.

Không suy “mode access = VLAN đúng” nếu có dynamic authorization hoặc policy từ NAC. Cũng đừng đọc chỉ `show running-config`: cần **operational state** vì cơ chế điều khiển có thể thay đổi phiên, trạng thái STP hoặc quyền forwarding.

### 8.2. Kiểm tra VLAN/trunk và STP

~~~text
show vlan brief
show interfaces trunk
show spanning-tree interface GigabitEthernet1/0/12 detail
show spanning-tree vlan 20
show mac address-table interface GigabitEthernet1/0/12
~~~

Một số nền tảng hỗ trợ biến thể `show spanning-tree vlan 20 interface ... detail`, nhưng không phải mọi switch dùng cú pháp giống nhau. Xác minh **VLAN 20 đang forwarding trên port/instance liên quan**, chứ không chỉ thấy forwarding của VLAN 1 hoặc một instance khác.

`show interfaces trunk` có thể chỉ liệt kê port đang hoạt động ở trunk mode; **access port không có trong bảng trunk là bình thường**. Kiểm tra allowed/active/forwarding theo VLAN trên mọi uplink cần thiết. `show mac address-table` có thể không có MAC nếu máy chưa phát traffic hoặc mục bị aging; đừng coi ngay là port bị khóa.

### 8.3. Kiểm tra xác thực, security, LAG và policy

~~~text
show port-security interface GigabitEthernet1/0/12
show etherchannel summary
show ip dhcp snooping binding
show ip arp inspection statistics
show logging
~~~

Tùy phiên bản switch, trạng thái 802.1X/NAC có thể được đọc bằng lệnh dạng:

~~~text
show authentication sessions interface GigabitEthernet1/0/12 details
show access-session interface GigabitEthernet1/0/12 details
~~~

Có nền tảng chỉ hỗ trợ **một trong hai** hoặc dùng tên hoàn toàn khác. Khi đọc phiên NAC, ghi `method` (dot1x/MAB), `authorization status`, VLAN/dACL/SGT được áp dụng, lý do fail, thời điểm phiên và RADIUS logs. Khi đọc LAG, phân biệt **port-channel logic up** với từng member có đang `bundled/selected` hay bị `suspended`. Khi đọc DHCP snooping/DAI, kiểm tra counters **theo VLAN và interface** và xem chúng có tăng đúng lúc thử không.

**Một counter drop tổng tích lũy** nhiều ngày không đủ để xác định lỗi hiện tại. Chụp giá trị ở `t1`, `t2` và tính chênh lệch; đối chiếu lưu lượng trong cùng khoảng. Không xóa counters hoặc reset session trước khi ghi bằng chứng.

## 9. Quy trình khoanh vùng từ link tới frame được chuyển tiếp

~~~mermaid
flowchart TD
    A["Ghi nguồn/đích, thời gian, VLAN dự kiến, host và switch port"] --> B{"Admin/oper link up trên đúng hai đầu?"}
    B -->|Không| C["Khoanh vùng vật lý/port shutdown/err-disable/link flap"]
    B -->|Có| D{"STP forwarding cho VLAN/instance?"}
    D -->|Không| E["Xác minh topology và đường forwarding thay thế"]
    D -->|Có| F{"802.1X/NAC, port security, LAG member được phép?"}
    F -->|Không| G["Đối chiếu phiên, policy, counter và log"]
    F -->|Có| H{"VLAN/trunk hai đầu và filter/guard hợp lệ?"}
    H -->|Không| I["Đối chiếu allowed VLAN, ACL, snooping, DAI, IPSG"]
    H -->|Có| J["Đo ARP/DHCP/ND và lưu lượng tới gateway"]
    J --> K{"Có bằng chứng đi tới đích và phản hồi?"}
    K -->|Không| L["Đo tại ranh giới kế tiếp: host, access switch, uplink, gateway"]
    K -->|Có| M["Tiếp tục IP/routing, DNS, TCP, TLS, HTTP nếu ứng dụng vẫn lỗi"]
    C --> N["Ghi giả thuyết và phép thử phân biệt"]
    E --> N
    G --> N
    I --> N
    L --> N
    M --> N
~~~

### Bước 1 — Xác minh đúng cổng, đúng VLAN và đúng hướng

Từ ticket “máy PC-07 không có mạng”, trước tiên xác định NIC đang dùng, MAC, cổng switch và đường patch panel (nếu có). Không áp dụng kết luận từ một cổng cũ khi người dùng vừa chuyển chỗ. Ghi **VLAN dự kiến** theo thiết kế và VLAN thực tế của access/trunk/NAC; nếu có điện thoại IP/dock/VM, xác định nguồn frame thực.

### Bước 2 — Tách link lỗi khỏi chính sách forwarding

Nếu link down, kiểm tra admin state, err-disable, dây/PHY, log link và tốc độ; chưa cần chạy hàng loạt DNS/TLS test. Nếu link up, kiểm tra lần lượt những điều kiện có khả năng **loại trừ nhiều giả thuyết**:

- STP state **trên VLAN/instance liên quan**;
- 802.1X/NAC/port security và VLAN/dACL được gán;
- LAG member và port-channel nếu có;
- allowed VLAN/active VLAN/STP trên trunk toàn tuyến;
- counters drops của ACL, storm control, DHCP snooping, DAI và IP Source Guard.

Thứ tự có thể thay đổi theo bằng chứng. Nếu có log 802.1X failure đúng thời điểm và switch ghi unauthorized, hãy tập trung phiên truy cập trước khi kiểm tra toàn bộ STP. Nếu mọi máy VLAN 20 ở cùng access switch đồng loạt lỗi nhưng VLAN 10 vẫn tốt, hãy kiểm tra uplink VLAN/trunk/STP cho VLAN 20 trước.

### Bước 3 — Dùng frame cụ thể để kiểm chứng

Chọn một frame hoặc phép thử ứng dụng cần đi qua ranh giới:

- **DHCP:** có Discover từ host? switch thấy ingress? server có gửi Offer? relay/gateway nhận được không? Nếu Offer không về, xem trust/policy/return path.
- **ARP IPv4:** request cho gateway có ra khỏi host? switch học nguồn đúng VLAN? request có tới gateway? reply có quay lại?
- **NDP IPv6:** NS/NA có được xử lý; IPv6 VLAN/RA/policy có cho phép như thiết kế?
- **TCP đến endpoint thật:** nếu ARP/gateway hoạt động nhưng TCP/443 không, đo route/ACL ở các lớp tiếp theo; link forwarding tại LAN có thể đã đủ cho phạm vi đó.

Mỗi phép thử phải nêu **nguồn, đích, VLAN, giao thức, cổng, hướng, thời điểm**. Thử ping một IP công cộng ngoài đường đi ứng dụng có thể tạo đối chứng, nhưng không chứng minh toàn bộ VLAN tới ứng dụng hoạt động.

### Bước 4 — Chia đường đi thành các ranh giới quan sát

~~~text
Host -> Access port -> Access switch forwarding -> Uplink trunk
     -> Distribution switch -> Gateway/SVI -> Route/Firewall -> Dịch vụ
~~~

Đặt các câu hỏi phân biệt tại ranh giới:

1. Host gửi frame chưa? (capture/NIC counters)
2. Access switch nhận và học MAC đúng VLAN chưa? (MAC table, ingress counter, security log)
3. Uplink có cho VLAN này chuyển tiếp chưa? (trunk allowed/active/STP)
4. Gateway có thấy ARP/ND/IP không? (neighbor table, capture/counters theo quyền)
5. Gateway có gửi trả lời, và chiều về qua đúng đường chưa? (route, ACL, reverse path)

Nếu host capture thấy ARP request nhưng gateway capture không thấy, vùng lỗi nằm trên **một hoặc nhiều đoạn giữa hai điểm đo**, chưa đủ xác định ngay thiết bị nào. Nếu cả hai capture đều thấy request và reply nhưng host không thấy reply, xem đường về và vị trí capture. Với overlay/EVPN/MLAG, thêm miền tương ứng và kiểm tra ánh xạ VLAN/VNI, trạng thái control plane theo thiết kế; không áp cùng một topology đơn giản cho mọi mạng.

### Bước 5 — Ghi kết luận ở đúng mức

Ví dụ ghi nhận chuẩn:

> 14:10–14:18 (UTC+7), PC-07 link 1 Gbit/s full-duplex lên SW-A Gi1/0/12. Switch báo access VLAN 20, STP forwarding cho VLAN 20, nhưng 802.1X session unauthorized và nhận VLAN cách ly theo policy. DHCP Discover từ host xuất hiện; không nhận Offer trong cửa sổ đo. So máy PC-08 đã authorized và nhận DHCP thành công. Hướng điều tra: trạng thái NAC/RADIUS và policy áp phiên PC-07. Chưa kết luận cáp hoặc switch PHY hỏng.

Câu “switch cổng xanh nhưng không có mạng, chắc do switch” không cho phép phân biệt cơ chế và dễ dẫn đến thay đổi sai.

## 10. Các tình huống thực tế

### Tình huống A — STP chặn nhánh dự phòng, một VLAN vẫn đi đường khác

**Triệu chứng:** kỹ thuật viên thấy uplink Gi1/0/48 link up nhưng một phép thử VLAN 20 trên nhánh ấy không chuyển tiếp; VLAN 10 qua cùng uplink vẫn bình thường.

**Bằng chứng giả định:** `show interfaces` báo connected; `show spanning-tree vlan 20` cho biết Gi1/0/48 ở trạng thái discarding cho VLAN 20, trong khi VLAN 10 forwarding. Bảng topology cho thấy VLAN 20 có nhánh forwarding khác.

**Diễn giải:** link vật lý hoạt động, STP chủ động không forwarding frame người dùng VLAN 20 trên nhánh này. Điều đó **có thể là hành vi đúng thiết kế**, không nhất thiết là sự cố. Nếu toàn VLAN 20 mất kết nối, cần kiểm tra nhánh forwarding thay thế có thực sự hoạt động và nhất quán VLAN/instance không.

**Phép thử tiếp:** xem root bridge, role/state VLAN 20 trên các uplink liên quan và topology changes cùng thời gian, không dùng lệnh ép forwarding để “thử”.

### Tình huống B — 802.1X chưa authorized dù link sáng

**Triệu chứng:** máy laptop mới cắm vào Gi1/0/12, link 1 Gbit/s nhưng không vào được app nội bộ.

**Bằng chứng giả định:** switch báo session `unauthorized`, log RADIUS ghi chứng chỉ client chưa hợp lệ. PC đối chứng cùng VLAN, dùng credential/certificate hợp lệ, được authorized và vào app. Port không có FCS lỗi.

**Diễn giải:** ưu tiên lỗi xác thực/chính sách NAC ở phiên laptop. Sự tồn tại của link và việc PC khác dùng cùng cổng hoạt động **không chứng minh** lỗi cáp hay driver của laptop; cũng không nên cấp quyền ngoại lệ khi chưa có quy trình.

**Phép thử tiếp:** kiểm tra chứng chỉ, thời gian hệ thống, cấu hình supplicant, RADIUS và trạng thái policy theo đúng phiên, rồi xác minh lại quyền sau khi sửa có kiểm soát.

### Tình huống C — Access port đúng nhưng trunk không mang VLAN

**Triệu chứng:** 20 máy VLAN 30 tại tầng 4 không có DHCP; VLAN 10 ở cùng tầng bình thường.

**Bằng chứng giả định:** access port của các máy link up, STP forwarding VLAN 30 và MAC học đúng VLAN 30. Trunk từ SW-Access-04 đến SW-Dist-01 báo link up; allowed VLAN thực tế ở đầu distribution **không có VLAN 30**. DHCP relay/gateway VLAN 30 không thấy Discover từ nhóm máy này.

**Diễn giải:** lỗi được khoanh về đường chuyển tiếp VLAN 30 trên trunk/miền liên quan. Không cần thay NIC hay đổi DNS; DHCP fail là hậu quả của VLAN không đến đúng gateway.

**Phép thử tiếp:** đối chiếu allowed/active/STP hai đầu trunk và thay đổi cấu hình gần nhất; sau khi đội mạng xử lý theo quy trình, kiểm tra DHCP, ARP gateway và dịch vụ thật.

### Tình huống D — Port security loại frame của dock/VM

**Triệu chứng:** một máy qua dock Ethernet có link nhưng VM không truy cập được, host vẫn kết nối được một số dịch vụ.

**Bằng chứng giả định:** port security giới hạn một MAC; switch counter `security violations` tăng khi VM phát frame từ MAC thứ hai. Sau khi ngừng bài thử VM, counter không tăng; host vẫn hoạt động theo chính sách hiện tại.

**Diễn giải:** giới hạn MAC là giả thuyết mạnh đối với traffic VM; hành vi cụ thể còn phụ thuộc chế độ protect/restrict/shutdown. Không kết luận thiết bị switch hỏng và không tăng giới hạn MAC trên sản xuất khi chưa được phép.

**Phép thử tiếp:** xác nhận thiết kế cho hypervisor/dock/voice VLAN, các MAC hợp lệ và hình thức chính sách bảo mật trước khi đề xuất thay đổi.

### Tình huống E — DHCP snooping/DAI khiến DHCP hoặc ARP thất bại

**Triệu chứng:** máy có link và đúng VLAN, nhưng chỉ một số thiết bị dùng địa chỉ tĩnh không ping được gateway.

**Bằng chứng giả định:** DHCP snooping được bật, DAI đang kiểm tra ARP theo binding; máy dùng IP tĩnh không có binding phù hợp. Counter ARP inspection drops tăng đúng lúc host gửi ARP request; máy dùng DHCP hợp lệ có binding và giao tiếp với gateway bình thường.

**Diễn giải:** DAI/policy binding cần được kiểm tra, nhưng vẫn phải xác minh **đúng frame bị loại, VLAN và interface** trước khi kết luận. Với IP tĩnh, có thể cần cấu hình binding/ARP ACL theo thiết kế; không tắt DAI toàn VLAN như một biện pháp thử bừa bãi.

**Phép thử tiếp:** đối chiếu trust ports, static bindings/policy, log và capture được phép; chỉ chỉnh chính sách theo thiết kế và xác nhận ARP/gateway sau thay đổi.

### Tình huống F — LACP member up nhưng không nằm trong nhóm đang chuyển tiếp

**Triệu chứng:** uplink có hai đường vật lý; một member báo connected, nhưng khi tải tăng toàn bộ traffic đi qua member còn lại.

**Bằng chứng giả định:** `show etherchannel summary` cho thấy một member `suspended` vì cấu hình không nhất quán; port-channel logic vẫn up nhờ member còn lại. Counters member suspended không mang data traffic.

**Diễn giải:** link của member còn đó, nhưng member chưa đủ điều kiện tham gia LAG. Nếu tổng capacity thấp, điều này có thể liên quan hiệu năng; không mặc định mất toàn bộ kết nối vì port-channel còn member forwarding.

**Phép thử tiếp:** kiểm tra LACP state, partner, key và cấu hình trunk/MTU/speed được yêu cầu theo model; lên kế hoạch sửa nhất quán và đo lại cả lưu lượng lẫn trạng thái member.

## 11. Các bẫy chẩn đoán cần tránh

| Kết luận vội | Vì sao sai hoặc chưa đủ | Kiểm chứng có giá trị hơn |
| --- | --- | --- |
| “Đèn cổng xanh nghĩa là VLAN đã thông.” | Đèn thường phản ánh PHY/link, không phải STP/NAC/VLAN | Xem STP state theo VLAN, 802.1X status, VLAN và data plane |
| “Admin up là đang forwarding.” | Cổng có thể oper down, err-disable hoặc STP discarding | Xem admin, oper và role/state liên quan |
| “Trunk up là mọi VLAN đi được.” | Allowed/active VLAN/STP khác nhau theo VLAN và hai đầu | Đối chiếu trunk hai đầu, trạng thái forwarding VLAN cụ thể |
| “Không thấy MAC trong table thì chắc cổng chặn.” | Host có thể chưa phát frame, MAC aging hoặc kiểm tra sai VLAN | Tạo lưu lượng có kiểm soát, đọc MAC table, counters và capture |
| “Có MAC trong table nên TCP/443 sẽ thành công.” | MAC learning chỉ chứng minh một phần xử lý ingress | Thử ARP/ND, gateway và TCP đến đúng đích |
| “DHCP không trả lời nghĩa là DHCP server chết.” | VLAN, relay, snooping, ACL hoặc NAC có thể chặn | Theo dấu Discover/Offer tại ranh giới và xem policy drops |
| “Ping gateway timeout nghĩa là STP blocking.” | ICMP có thể bị chặn, IP sai, ARP lỗi hoặc chính sách L3 | So ARP/neighbor, STP state, flow và dịch vụ TCP |
| “Link up trên LAG member thì chắc member gánh traffic.” | Member có thể standby/suspended/unselected | Xem member selected/bundled và counters |
| “Cổng bị err-disable là NIC vật lý hỏng.” | BPDU guard/port-security/storm control có thể vô hiệu vì chính sách | Xem log nguyên nhân, policy và sự kiện gần đó |
| “Đổi VLAN, tắt ACL rồi thử ngay.” | Làm mất bằng chứng và có thể gây rủi ro truy cập | Thu log/counters/capture trước; chỉ sửa theo quy trình kiểm soát |

## 12. Thực hành: phân biệt trạng thái link và quyền forwarding

### Bài tập 1 — Đọc ma trận trạng thái

Bốn cổng có trạng thái giả định:

| Cổng | Link | STP VLAN 20 | 802.1X | VLAN và policy |
| --- | --- | --- | --- | --- |
| P1 | Up | Forwarding | Authorized | Access VLAN 20 đúng |
| P2 | Up | Discarding | Không áp dụng | Trunk cho VLAN 20 |
| P3 | Up | Forwarding | Unauthorized | Chỉ EAPOL/traffic do policy cho phép |
| P4 | Down | Không forwarding | Authorized phiên cũ | Không có kết nối vật lý |

**Câu hỏi:** cổng nào đã có đủ điều kiện sơ bộ để chuyển dữ liệu VLAN 20? Có thể khẳng định người dùng ở P1 vào được web không?

**Đáp án định hướng:** P1 đáp ứng các điều kiện được nêu **trong bảng** để chuyển frame VLAN 20 tại cổng này; vẫn cần kiểm tra uplink, gateway, ACL/guard khác và dịch vụ. P2 bị STP chặn VLAN 20 trên cổng đó; P3 chưa được phép theo auth policy; P4 không có link. Không thể từ P1 suy HTTP thành công.

### Bài tập 2 — Định vị VLAN bị loại trên đường

Hệ thống: PC VLAN 20 → SW-A access port → SW-A trunk → SW-B trunk → gateway VLAN 20. PC link up, SW-A học MAC PC ở VLAN 20, ARP request phát từ PC. Gateway không thấy ARP; SW-A cho VLAN 20 trên trunk, SW-B lại chỉ cho VLAN 10.

**Câu hỏi:** giả thuyết nào mạnh nhất? Phép thử nào giúp xác nhận ở ranh giới mà không sửa cấu hình?

**Gợi ý:** VLAN 20 không được phép qua trunk phía SW-B theo dữ liệu; xác minh lại trạng thái VLAN allowed/active/STP **hai đầu**, counters hoặc capture được cho phép gần ingress/egress uplink và gateway. Chỉ sau khi xác nhận mới đề xuất đồng bộ allowed VLAN theo thiết kế.

### Bài tập 3 — Nhận biết lỗi NAC thay vì lỗi vật lý

PC-A có NIC link up, không nhận DHCP; switch cổng access có `802.1X unauthorized`, log RADIUS trả lỗi chứng chỉ. PC-B dùng cổng/đường tương đương với chứng chỉ hợp lệ thì nhận IP và vào ứng dụng.

**Câu hỏi:** có nên đổi cáp, ép speed/duplex hoặc tắt 802.1X để “thử nhanh”? Hãy đưa ra hai phép đo tiếp.

**Gợi ý:** chưa có lý do ưu tiên thao tác vật lý. Kiểm tra supplicant/certificate/trust/time và trạng thái authorization/RADIUS cho PC-A; so session VLAN/dACL của PC-B; xác minh DHCP và TCP sau khi trạng thái xác thực được xử lý có kiểm soát.

### Bài tập 4 — Phân biệt ACL, DAI và dịch vụ

Máy có IP hợp lệ và thấy ARP reply từ gateway, nhưng TCP/443 tới ứng dụng timeout. Switch access port link up, VLAN đúng, STP forwarding, session authorized. Không có counter DAI drop tăng; firewall log cho thấy deny TCP/443 từ subnet máy.

**Câu hỏi:** cổng đã “cho chuyển tiếp dữ liệu” chưa? Có thể kết luận toàn mạng LAN khỏe chưa?

**Gợi ý:** các phép đo ủng hộ rằng frame cần thiết để giao tiếp với gateway đã được chuyển tiếp **trong phạm vi thử**, trong khi chính sách firewall chặn lưu lượng TCP/443 tới ứng dụng. Không thể nói “toàn LAN khỏe”, cũng không nên quy cho cổng switch. Cần ghi flow deny cụ thể, nguồn/đích/cổng/thời gian và xác minh rule theo yêu cầu nghiệp vụ.

### Bài tập 5 — Viết phiếu chẩn đoán có thể bàn giao

Dùng mẫu sau cho một bài thực hành được phép trên mạng thử nghiệm:

~~~text
Mã sự cố, triệu chứng người dùng:
Thời điểm bắt đầu/kết thúc, múi giờ:
Host, NIC/interface, IP/prefix, MAC (theo quyền ghi nhận):
Switch, cổng, patch panel, media, uplink liên quan:
VLAN dự kiến và VLAN thực tế (kể cả VLAN động/NAC):
Admin state / oper state / link speed-duplex:
STP instance/VLAN, port role/state:
802.1X/MAB/NAC session, VLAN/dACL áp dụng:
Port security/LAG/member state:
Trunk allowed/active/STP forwarding hai đầu:
ACL, snooping, DAI, IPSG, storm-control: counter trước/sau:
MAC learning, ARP/ND, DHCP: kết quả và thời điểm:
Ranh giới quan sát: host -> access -> uplink -> gateway:
Đối chứng và khác biệt đã kiểm soát:
Giả thuyết ưu tiên và bằng chứng hỗ trợ:
Điều chưa thể kết luận / nguy cơ suy luận sai:
Phép thử phân biệt kế tiếp:
Người xử lý và cách đo xác nhận sau thay đổi:
~~~

**Tiêu chí đạt:** từ phiếu này, người khác biết rõ **cổng nào đang up**, **VLAN/phiên nào được forwarding**, **frame cụ thể có tới gateway hay không**, và kết luận được đặt trong phạm vi phép đo thay vì dùng câu chung chung “switch có mạng”.

## 13. Ghi nhớ để dùng khi trực sự cố

**Link up là một điều kiện cần trên kết nối Ethernet vật lý, nhưng không phải bằng chứng đủ để dữ liệu người dùng được chuyển tiếp thành công.** Cần phân biệt admin state, PHY/oper state, STP forwarding theo VLAN/instance, quyền 802.1X/NAC, VLAN/trunk, LAG, ACL và các chính sách bảo vệ. Bằng chứng cuối cùng đến từ việc kiểm tra **frame/giao dịch cụ thể** trên từng ranh giới, với log/counters và đối chứng đúng thời điểm.

Khi ARP, DHCP hoặc NDP không đi qua, tìm điểm cuối cùng còn quan sát được lưu lượng. Khi đã chứng minh được giao tiếp với gateway nhưng ứng dụng vẫn lỗi, tiếp tục điều tra IP/routing, DNS, TCP, TLS, HTTP và log máy chủ. Không thay cấu hình theo phỏng đoán: **mỗi phép thử phải trả lời một câu hỏi về miền lỗi và tạo bằng chứng có thể kiểm chứng lại**.
