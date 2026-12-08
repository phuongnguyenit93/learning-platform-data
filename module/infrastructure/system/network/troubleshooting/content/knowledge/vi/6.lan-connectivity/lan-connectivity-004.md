# Kiểm tra VLAN access, trunk và việc gắn thẻ trên đường truyền

Một máy tính cắm cáp có đèn link, hệ điều hành báo card mạng **Up**, nhưng máy không lấy được địa chỉ DHCP hoặc chỉ liên lạc được với một phần hệ thống. Ở một văn phòng khác, VLAN của nhân viên hoạt động bình thường, trong khi VLAN của camera không thể đi qua đường uplink giữa hai switch. Các triệu chứng ấy có thể xuất phát từ việc **cổng access gắn vào sai VLAN**, **trunk không cho phép VLAN cần thiết**, **hai đầu trunk diễn giải lưu lượng không gắn thẻ khác nhau**, hoặc từ vấn đề hoàn toàn khác như DHCP relay, ACL hay định tuyến.

Bài học thuộc chương **Mạng cục bộ** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là dùng quan sát cấu hình, lưu lượng và log để khoanh vùng sự cố mạng từ tầng liên kết tới IP, routing, TCP, TLS và HTTP; ưu tiên kiểm chứng có hệ thống thay vì thay đổi VLAN theo phỏng đoán. Các tên thiết bị, số VLAN, địa chỉ và kết quả mô phỏng trong bài là ví dụ, không phải dữ liệu của một hạ tầng thật.

## 1. Bạn sẽ làm được gì?

Sau bài học, bạn có thể:

1. Phân biệt **access port**, **trunk port**, **VLAN ID**, **native/untagged VLAN**, **PVID** và ý nghĩa của thẻ IEEE 802.1Q.
2. Vẽ được đường đi của frame từ máy trạm qua các switch và xác định ở đâu frame có thẻ, không có thẻ hoặc bị loại.
3. Kiểm tra hai đầu đường trunk: chế độ cổng, allowed VLAN, native VLAN, trạng thái STP/LACP, bảng MAC và counter.
4. Kết hợp thông tin DHCP, ARP/NDP, IP, gateway, route, packet capture và thử nghiệm dịch vụ để phân biệt lỗi VLAN với lỗi lớp 3–7.
5. Viết báo cáo sự cố có nguồn, đích, giả thuyết, phép thử đối chứng, bằng chứng chẩn đoán và điều kiện xác nhận sau sửa.

## 2. Kiến thức nền: VLAN là gì và dùng để làm gì?

**VLAN (Virtual LAN)** là cách chia một hạ tầng chuyển mạch Ethernet thành các miền phát quảng bá (broadcast domain) logic. Hai máy cùng VLAN thường có thể trao đổi frame lớp 2 qua các switch có đường chuyển tiếp hợp lệ. Hai máy ở **hai VLAN khác nhau** muốn trao đổi IP với nhau thông thường cần thiết bị lớp 3 (router, firewall hoặc switch L3) làm **inter-VLAN routing**, và còn phụ thuộc ACL/chính sách.

Ví dụ:

| VLAN | Mục đích giả lập | Subnet IPv4 ví dụ | Gateway dự kiến |
|---|---|---|---|
| `10` | Quản trị thiết bị | `10.10.10.0/24` | `10.10.10.1` |
| `20` | Nhân viên | `10.10.20.0/24` | `10.10.20.1` |
| `30` | Camera | `10.10.30.0/24` | `10.10.30.1` |
| `999` | Native VLAN dành riêng, không dùng để cấp thiết bị đầu cuối | Không cấu hình subnet người dùng | Không bắt buộc có gateway |

Đây chỉ là quy ước thiết kế. **VLAN ID không tự động quy định subnet**; mạng có thể chọn subnet và chính sách khác. Một cặp host có IP cùng subnet nhưng thuộc hai VLAN bị cô lập cũng không tự trao đổi được ARP. Ngược lại, cùng VLAN nhưng IP sai subnet, tường lửa host hoặc NAC giới hạn vẫn có thể không giao tiếp được.

### 2.1. Access port: kết nối thiết bị đầu cuối

Một cổng switch ở chế độ **access** thường được dùng cho PC, máy in, camera hoặc thiết bị đầu cuối thông thường:

- Frame Ethernet **không có 802.1Q tag** đi vào cổng được gán cho VLAN access (hoặc PVID của cổng, tùy thuật ngữ thiết bị).
- Khi switch chuyển frame thuộc VLAN đó ra cổng access, frame thường được gửi **không kèm thẻ 802.1Q**.
- Switch vẫn ghi nhớ VLAN nội bộ của frame để học MAC, quyết định forwarding và giới hạn broadcast domain.
- Các triển khai có **voice VLAN**, thiết bị điện thoại IP, AP, hypervisor hoặc chế độ “hybrid/general” có thể nhận cả tagged/untagged; đừng suy rằng mọi cổng đang ghi “access” đều chắc chắn chỉ mang một loại frame theo mọi nhà sản xuất.

Điều quan trọng: máy Windows thông thường cắm vào cổng access sẽ **không nhất thiết nhìn thấy bất kỳ VLAN tag nào** trong Wireshark. Việc không thấy tag ở máy trạm không chứng minh switch đã cấu hình sai.

### 2.2. Trunk port: chở nhiều VLAN trên cùng liên kết

**Trunk** giữa các switch, router-on-a-stick, firewall, access point hoặc hypervisor thường dùng **802.1Q tag** để phân biệt frame của nhiều VLAN cùng đi trên một cáp/link.

Ví dụ hai switch nối qua cổng `Gi1/0/48`:

```text
 PC-A                         SW-A                          SW-B                     PC-B
10.10.20.11             Gi1/0/1 | Gi1/0/48            Gi1/0/48 | Gi1/0/2       10.10.20.12
  VLAN 20  ------------------ [Access VLAN 20] ==== [802.1Q trunk] ==== [Access VLAN 20] -----+
                                untagged in     tagged VLAN 20         untagged out
```

Đường đi của một frame từ PC-A tới PC-B trong tình huống đúng:

1. PC-A gửi Ethernet frame bình thường, **không gắn tag**.
2. SW-A nhận frame trên cổng access VLAN 20, phân loại frame vào **VLAN 20**.
3. SW-A chuyển frame qua trunk, **gắn thẻ VLAN ID 20** trên đường truyền (nếu VLAN 20 đang được gửi dưới dạng tagged).
4. SW-B đọc tag, xác định frame thuộc VLAN 20 và tìm cổng đích trong miền VLAN 20.
5. SW-B phát frame qua cổng access VLAN 20, **bỏ tag** trước khi đến PC-B.

Cùng một uplink có thể mang thêm VLAN 10 và VLAN 30, nhưng chỉ khi cấu hình và trạng thái chuyển tiếp của hai đầu hỗ trợ các VLAN đó.

### 2.3. Thẻ 802.1Q chứa những gì?

Với Ethernet 802.1Q thông dụng, thẻ dài **4 byte**, nằm giữa địa chỉ MAC nguồn và trường EtherType/Length nguyên gốc:

```text
+----------+----------+-------------+----------------+--------------------+
| MAC đích | MAC nguồn| TPID (2 B)  | TCI (2 B)      | EtherType + Payload|
+----------+----------+-------------+----------------+--------------------+
                          0x8100       PCP | DEI | VLAN ID
                                       3 b   1 b   12 b
```

- **TPID (Tag Protocol Identifier):** thường là `0x8100` với 802.1Q truyền thống.
- **PCP (Priority Code Point, 3 bit):** thông tin ưu tiên 802.1p; không quyết định VLAN.
- **DEI (Drop Eligible Indicator, 1 bit):** thông tin ưu tiên loại bỏ khi nghẽn, theo chính sách thiết bị.
- **VID (VLAN ID, 12 bit):** nhận diện VLAN; giá trị sử dụng thông thường **1–4094**. `0` biểu thị frame chỉ mang thông tin ưu tiên (priority-tagged, không chọn một VLAN 0 độc lập); `4095` được dự trữ.
- Với **Q-in-Q/802.1ad**, một frame có thể có thẻ ngoài và trong (ví dụ TPID ngoài `0x88a8`); cách vận hành phụ thuộc thiết bị, không mặc định mọi mạng trunk đều dùng thẻ đôi.

802.1Q làm tăng độ dài Ethernet frame trên dây. Khi xem MTU, jumbo frame hoặc lỗi frame lớn, cần phân biệt kích thước **IP MTU** với kích thước frame Ethernet tính cả thẻ và overhead liên quan.

## 3. Native VLAN, PVID, tagged và untagged

### 3.1. Native VLAN là gì?

Trong nhiều thiết kế trunk kiểu IEEE 802.1Q trên switch doanh nghiệp, một **native VLAN** được sử dụng để gán **frame không có thẻ** nhận ở cổng trunk vào một VLAN. Trên một số nền tảng, lưu lượng của native VLAN mặc định được phát **không gắn thẻ**; một số nền tảng cho phép bật tagging native VLAN hoặc chọn không cho lưu lượng untagged. Hãy xác nhận hành vi thực tế từ cấu hình và tài liệu thiết bị.

**PVID (Port VLAN ID)** là giá trị dùng để phân loại frame untagged/priority-tagged đến trên một cổng trong nhiều triển khai; trên một số hệ điều hành switch, PVID ở trunk tương ứng vai trò VLAN nhận lưu lượng untagged, nhưng thuật ngữ native VLAN và PVID không hoàn toàn đồng nghĩa trên mọi nhà cung cấp.

### 3.2. Hậu quả khi hai đầu trunk không thống nhất

Ví dụ SW-A quy định native VLAN 999, SW-B quy định native VLAN 10:

```text
SW-A trunk native VLAN 999   === liên kết ===   SW-B trunk native VLAN 10
          frame không tag --------------------> được SW-B phân loại vào VLAN 10
```

Nếu một frame không có tag thực sự đi qua trunk, **hai đầu có thể phân loại nó vào những VLAN khác nhau**. Tuy vậy kết quả cụ thể phụ thuộc nền tảng: switch có thể phát cảnh báo mismatch, loại frame, bắt buộc tag native hoặc chặn cổng theo chính sách. Không kết luận chắc chắn gây “rò VLAN” trong mọi hệ thống; cần quan sát counters, log và điều kiện forwarding.

Trong thiết kế vận hành, thường cần **thống nhất native VLAN và chính sách tagged/untagged trên cả hai đầu**, hạn chế sử dụng native VLAN cho traffic người dùng khi phù hợp với tiêu chuẩn của tổ chức, và giới hạn các VLAN thực sự cần trên trunk.

### 3.3. Allowed VLAN không phải danh sách VLAN đã vận hành thành công

Một trunk có thể được cấu hình:

```text
SW-A: allowed VLAN 10,20,30
SW-B: allowed VLAN 10,30
```

Khi đó VLAN 20 **không thể được chuyển tiếp bình thường theo cấu hình trunk ở SW-B**, dù cổng trunk ở cả hai đầu báo `up` và các thiết bị VLAN 10 vẫn hoạt động. Mặt khác, một VLAN nằm trong allowed list chưa bảo đảm đã có VLAN đó trên switch, STP đang forwarding, LACP đang hoạt động hoặc có MAC phù hợp.

Cần phân biệt rõ **ba trạng thái**: VLAN được cấu hình cho phép; VLAN thực sự tồn tại/đang active; VLAN đang có đường chuyển tiếp hợp lệ.

## 4. Các thành phần ảnh hưởng đến đường đi VLAN

| Thành phần | Vai trò | Tại sao phải kiểm tra |
|---|---|---|
| Access VLAN/PVID | Xác định VLAN của frame không có tag nhận tại cổng thiết bị | Sai VLAN gây cô lập L2, nhận DHCP từ miền khác hoặc mất DHCP |
| Trunk allowed VLAN | Giới hạn VLAN có thể đi qua liên kết trunk | Một VLAN thiếu ở một đầu sẽ lỗi dù các VLAN khác vẫn tốt |
| Native VLAN/untagged policy | Xác định cách phân loại và phát frame không tag trên trunk | Hai đầu bất nhất có thể drop hoặc phân loại nhầm |
| STP/RSTP/MSTP | Tránh loop bằng cách chặn/cho forwarding theo port/VLAN hoặc instance | Trunk link up nhưng traffic của VLAN có thể không được forward |
| LACP/port-channel | Gộp nhiều liên kết vật lý thành một liên kết logic | Mismatch thành viên hoặc policy port-channel gây hành vi bất thường |
| MAC address table | Học MAC nguồn theo VLAN và cổng | Không thấy MAC ở VLAN mong đợi gợi ý frame chưa tới đúng nơi |
| 802.1X/NAC/port-security | Cấp quyền, áp VLAN động, giới hạn thiết bị | Trạng thái link up nhưng lưu lượng người dùng bị hạn chế |
| Switch/router L3 SVI và ACL | Kết nối giữa các subnet/VLAN | ARP cùng VLAN tốt nhưng đi VLAN khác bị lỗi có thể do route/ACL |
| DHCP server/relay | Cấp IP từ phạm vi theo VLAN hoặc chuyển DHCP qua L3 | Link up nhưng địa chỉ `169.254.x.x` không đủ chứng minh cáp hỏng |
| Hypervisor/vSwitch/AP | Có thể thêm hoặc bỏ VLAN tag trước khi đến guest/client | Góc nhìn của máy ảo hoặc máy khách không phản ánh toàn bộ thẻ trên uplink |

Không phải thiết bị nào cũng có toàn bộ tính năng trên. Một số switch có chế độ `access`, `trunk`, `general` hoặc `hybrid`; luôn quy đổi sang **tập VLAN tagged/untagged ingress/egress thực tế**, không chỉ nhìn tên mode.

## 5. Chốt sơ đồ và phạm vi lỗi trước khi chạy lệnh

Một cách khoanh vùng hiệu quả là vẽ đường đi **theo từng cổng và VLAN**:

```text
                  VLAN 20: 10.10.20.0/24
  PC-A (VLAN20)                                 PC-B (VLAN20)
10.10.20.11                                       10.10.20.12
      |                                                 |
SW-A Gi1/0/1 access 20                         SW-B Gi1/0/2 access 20
      |                                                 |
       \---- SW-A Gi1/0/48 ==== SW-B Gi1/0/48 ---------/
              trunk 10,20,30      trunk 10,20,30
                     |
             Router/SVI VLAN 20
                 10.10.20.1
                     |
                mạng khác/VLAN 10
```

Trước khi chẩn đoán, ghi lại:

- **Điểm phát:** tên host, IP/MAC, NIC, switch và port thực tế, VLAN dự kiến.
- **Điểm nhận:** IP/MAC, subnet, cổng và VLAN dự kiến; nếu khác VLAN thì ghi địa chỉ gateway/thiết bị L3.
- **Tuyến liên kết:** access → trunk → trunk → access, có port-channel, AP, hypervisor, firewall hoặc tunnel không?
- **Triệu chứng đo được:** DHCP không cấp IP, ping gateway thất bại, ARP không có phản hồi, chỉ VLAN 20 lỗi, HTTP timeout...
- **Phạm vi/đối chứng:** VLAN 10 qua cùng trunk có tốt không? PC khác ở cùng switch và VLAN có tốt không?
- **Thời điểm:** các mốc trước/sau thay đổi trunk, bổ sung switch, cắm lại cáp, triển khai AP/VM, thay NAC policy.

Với tình huống **PC-A → PC-B cùng VLAN**, ARP giữa hai máy và kiểm tra MAC learning rất có giá trị. Với **PC-A VLAN20 → server VLAN10**, máy khách thông thường **ARP MAC của gateway VLAN20**, rồi router mới chuyển IP đến VLAN10; không đòi PC-A ARP được MAC của server khác subnet.

## 6. Quy trình kiểm tra access port

### 6.1. Xác nhận cổng vật lý và VLAN thực tế

Đừng mặc định cổng gắn nhãn trong ticket là cổng thật: dây có thể đã được chuyển, có patch panel hoặc người dùng đổi chỗ. Với quyền quản trị phù hợp, dùng thông tin MAC learned, LLDP/CDP nếu có, port description và sơ đồ cáp.

**Ví dụ lệnh đọc trên Cisco IOS-like (cú pháp phụ thuộc thiết bị và phiên bản):**

```text
show interfaces status
show interfaces GigabitEthernet1/0/1 switchport
show vlan brief
show mac address-table interface GigabitEthernet1/0/1
show interfaces GigabitEthernet1/0/1 counters errors
show logging
```

Quan sát lần lượt:

1. **Link/admin state:** cổng có `connected/up` và không `err-disabled` hay không?
2. **Operational mode:** thực sự đang access hay trunk/dynamic? Không chỉ dựa vào mode cấu hình mong muốn.
3. **Access VLAN hiện tại:** có đúng VLAN của thiết bị và đang active trên switch?
4. **MAC learned:** MAC của thiết bị xuất hiện ở đúng VLAN và interface hay không? Bảng MAC có thể rỗng do không có traffic, timeout aging hoặc policy, nên cần kích thích bằng một phép thử cho phép rồi xem lại.
5. **Policy:** 802.1X/NAC có gán VLAN động? Port-security/ACL có chặn? STP có đang forwarding?
6. **Bộ đếm:** frame RX/TX, CRC/errors, discards có tăng tương ứng theo thời gian không?

Một port báo `link up` và MAC học đúng VLAN cho thấy **một phần trao đổi frame đã diễn ra**; vẫn chưa xác nhận gateway và ứng dụng đầu cuối hoạt động.

### 6.2. Phân biệt access VLAN sai với DHCP hoặc IP sai

Giả sử PC dự kiến ở VLAN 20/`10.10.20.0/24` nhưng nhận `169.254.8.19` sau khi DHCP thất bại. Các khả năng gồm:

- Port đang ở VLAN 30 (DHCP scope 20 không có mặt trên VLAN đó).
- VLAN 20 đúng nhưng trunk uplink không mang VLAN 20.
- DHCP server hoặc relay không hoạt động.
- 802.1X chưa authorize, port đang ở guest/quarantine VLAN.
- NIC/driver, lọc DHCP hoặc DHCP server hết pool.

**Chưa được kết luận “sai VLAN” chỉ vì APIPA.** Cần xem trạng thái cổng, tagged/untagged trên uplink, DHCP Discover/Offer tại các điểm có thể bắt gói và log DHCP relay/server.

## 7. Quy trình kiểm tra trunk hai đầu

### 7.1. Đọc cấu hình và trạng thái forwarding

Ví dụ đọc-only trên switch Cisco IOS-like:

```text
show interfaces trunk
show interfaces GigabitEthernet1/0/48 switchport
show vlan brief
show interfaces GigabitEthernet1/0/48
show spanning-tree vlan 20
show mac address-table vlan 20
show etherchannel summary
show logging
```

Không phải lệnh nào cũng khả dụng trên mọi thiết bị; với Junos, Aruba, NX-OS, hệ điều hành switch khác, chọn lệnh `show` tương ứng. Nếu trunk là thành viên port-channel, kiểm tra cả **port-channel logic** và các member thay vì chỉ một interface vật lý.

Đối chiếu **SW-A và SW-B**, cùng thời điểm:

| Thuộc tính | SW-A | SW-B | Yêu cầu xác nhận |
|---|---|---|---|
| Physical interface | `Gi1/0/48` | `Gi1/0/48` | Đúng cặp kết nối vật lý |
| Admin/oper mode | trunk/trunk | trunk/trunk | Cả hai thực sự vận hành như trunk |
| Tagged VLANs | `10,20,30` | `10,20,30` | Các VLAN cần thiết được phép ở hai đầu |
| Native/untagged | `999` | `999` | Cùng cách diễn giải untagged |
| VLAN active | `10,20,30,999` | `10,20,30,999` | VLAN 20 tồn tại/active |
| STP state VLAN20 | forwarding | forwarding | Không bị chặn tại đường đang kiểm tra |
| Port-channel | none | none | Nếu có LACP, nhóm member hoạt động nhất quán |
| Errors/discards | ổn định | ổn định | Không có dấu hiệu lỗi media, queue hay policer gia tăng |

Bảng là **mẫu trạng thái mong đợi**, không phải bằng chứng từ hệ thống thật. Native VLAN 999 có thể là lựa chọn của một tổ chức; không có quy tắc mọi mạng buộc phải dùng VLAN 999.

### 7.2. “Allowed” và “forwarding” có thể khác nhau

Một switch có thể hiển thị các tập khác nhau: VLANs **allowed on trunk**, **allowed and active**, và **forwarding (not pruned)**. Nếu VLAN 20 xuất hiện trong danh sách allowed nhưng **không** xuất hiện trong tập đang forwarding, hãy kiểm tra VLAN chưa tạo, STP, VTP pruning (nếu dùng), trạng thái port-channel hoặc chính sách phần cứng. Đừng thay allowed list chỉ dựa trên một dòng.

VLAN 20 hoạt động tại SW-A nhưng không qua SW-B cũng có thể do trunk của một hop khác, port downstream sai VLAN hoặc một đường thay thế bị STP chặn. Cần vẽ **đường thực tế của luồng**, không suy từ một uplink gần nhất.

### 7.3. Ví dụ cấu hình để đọc hiểu (không phải lệnh yêu cầu áp dụng)

Ví dụ **minh họa** dưới đây dùng cú pháp kiểu Cisco IOS; chỉ giúp hiểu trạng thái dự kiến khi đối chiếu cấu hình:

```text
interface GigabitEthernet1/0/1
 description PC-A
 switchport mode access
 switchport access vlan 20

interface GigabitEthernet1/0/48
 description uplink-to-SW-B
 switchport mode trunk
 switchport trunk allowed vlan 10,20,30,999
 switchport trunk native vlan 999
```

Cấu hình thực tế có thể cần điều kiện khác (tồn tại VLAN, policy DTP, QoS, port-channel, native VLAN tagging, security). Chỉ người có trách nhiệm vận hành mới thay đổi thiết bị qua quy trình được phê duyệt; đừng sao chép cấu hình ví dụ vào môi trường sản xuất.

## 8. Kiểm tra từ máy Linux và Windows

### 8.1. Linux: IP, route, neighbor và VLAN interface

**Lệnh đọc, không chỉnh cấu hình:**

```bash
ip -br link
ip -br addr
ip route
ip route get 10.10.20.1
ip neigh show

# Giao diện VLAN nếu Linux làm router, hypervisor hoặc thiết bị trunk
ip -d link show type vlan
ip -d link show dev enp3s0.20

# Nếu hệ thống dùng Linux bridge và bridge-vlan filtering
bridge vlan show
bridge link show
```

Nếu `ip -d link show dev enp3s0.20` báo không tìm thấy interface, điều đó **không tự chứng minh trunk/VLAN 20 sai**: trên máy trạm access bình thường, không cần VLAN subinterface. Một Linux host **nhận tagged traffic từ trunk** mới cần cấu hình VLAN interface hoặc bridge phù hợp với ứng dụng của nó.

Ví dụ interface VLAN giả lập:

```text
enp3s0.20@enp3s0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500
    vlan protocol 802.1Q id 20
```

Điều này cho thấy hệ điều hành có giao diện logic `802.1Q id 20` gắn với `enp3s0`; **chưa** chứng minh switch đang cho VLAN 20 đi qua và phía đích nhận được frame.

### 8.2. Windows: thông tin NIC và VLAN có thể nằm ở driver/hypervisor

```powershell
Get-NetAdapter | Format-Table Name, InterfaceDescription, Status, LinkSpeed
Get-NetAdapterAdvancedProperty -Name "Ethernet"
Get-NetIPConfiguration -InterfaceAlias "Ethernet"
Get-NetNeighbor
Get-NetRoute
```

Một số driver Windows hiển thị `VLAN ID` ở advanced properties, một số không; NIC teaming, Hyper-V vSwitch hoặc phần mềm SDN có thể xử lý tagging **ngoài giao diện mà máy khách nhìn thấy**. Không có mục “VLAN ID” trong driver không chứng minh máy đang ở VLAN 1.

Với Hyper-V, **trên máy host có quyền quản trị và đã cài module phù hợp**, lệnh đọc sau có thể giúp xác định chế độ VLAN của NIC máy ảo:

```powershell
Get-VMNetworkAdapterVlan -VMName "Lab-VM"
```

Bên trong máy ảo guest, frame có thể đã được vSwitch loại tag; capture của guest không nhất thiết giống capture trên physical uplink.

### 8.3. Kiểm chứng dịch vụ đúng tầng

Sau khi xác nhận cấu hình VLAN và forwarding, tiếp tục xác minh IP, gateway và ứng dụng:

**Linux:**

```bash
# Xem route chọn tới gateway và server
ip route get 10.20.8.15

# Ping chỉ kiểm ICMP; có thể bị lọc
ping -c 3 -W 2 10.10.20.1

# Kiểm thử ứng dụng thực tế giữ hostname cho SNI/HTTP Host
curl -v --connect-timeout 5 --max-time 15 \
  https://app.internal.test/health
```

**Windows PowerShell:**

```powershell
ipconfig /all
Test-Connection -ComputerName 10.10.20.1 -Count 3
Test-NetConnection -ComputerName app.internal.test -Port 443 -InformationLevel Detailed
curl.exe -v --connect-timeout 5 --max-time 15 https://app.internal.test/health
```

**Đọc đúng kết quả:** ARP gateway có phản hồi nghĩa là đã trao đổi được frame ở VLAN đến gateway tại thời điểm thử, nhưng không chứng minh route ra mạng khác. TCP/443 thành công chứng minh bắt tay TCP tới endpoint trả lời, chưa chứng minh TLS hoặc HTTP. HTTP `503` nghĩa là đã nhận phản hồi ứng dụng/proxy; không nên quay lại thay VLAN khi chưa có bằng chứng lỗi lớp 2.

## 9. Quan sát gắn thẻ thực tế bằng packet capture

### 9.1. Bắt gói tại đúng vị trí mới có giá trị

| Vị trí capture | Thường quan sát được | Giới hạn quan trọng |
|---|---|---|
| NIC của PC trên access VLAN20 | Frame không tag, ARP, DHCP, IP | **Không thấy tag** là bình thường |
| Port mirror/SPAN của trunk SW-A↔SW-B | Có thể thấy tagged VLAN10/20/30 tùy cách mirror | Một số switch/driver loại tag, rewrite tag hoặc không giữ đúng overhead khi mirror |
| Host Linux nhận trunk với VLAN subinterface | Có thể thấy tag trên physical NIC hoặc luồng đã tách vào subinterface | NIC hardware VLAN offload có thể strip/insert tag trước vị trí capture |
| Hypervisor vSwitch hoặc guest | Thấy lưu lượng theo chính sách VLAN của port VM | Guest có thể chỉ thấy frame đã loại tag |
| Router SVI/firewall | Thấy IP/L3 sau khi phân loại VLAN | Không phải điểm tốt nhất để chứng minh tag Ethernet trên dây |

**Bộ lọc tcpdump ví dụ** (chỉ dùng trên luồng được phép):

```bash
# Xem địa chỉ MAC và các header Ethernet; -e giúp in link-layer header
sudo tcpdump -eni enp3s0 -c 30

# Lọc frame có VLAN ID 20 nếu tag còn được nhìn thấy tại điểm capture
sudo tcpdump -eni enp3s0 -c 30 'vlan 20'

# Xem ARP và DHCP broadcast thông dụng khi test cấp IP trong VLAN
sudo tcpdump -eni enp3s0 -c 60 'arp or (udp port 67 or udp port 68)'
```

Wireshark display filter thường dùng: `vlan`, `vlan.id == 20`, `arp`, `bootp` (hoặc `dhcp` tùy phiên bản/bộ giải mã), `icmpv6`, `eth.addr == aa:bb:cc:dd:ee:ff`.

**Quan trọng:** bộ lọc `vlan 20` không có kết quả **không chứng minh trunk không mang VLAN20**. Có thể do bắt tại access port, switch mirror không giữ tag, tag đã được NIC/hypervisor loại bởi **VLAN offload**, sai interface hoặc đơn giản không có traffic đang đi qua tại thời điểm đo.

Trên Linux, có thể đọc tính năng offload mà **không thay đổi cấu hình**:

```bash
ethtool -k enp3s0
```

Tìm các dòng liên quan `rx-vlan-offload` / `tx-vlan-offload` nếu driver cung cấp. Thay đổi offload hoặc sửa cấu hình mirror có thể ảnh hưởng môi trường; chỉ làm theo quy trình cho phép.

### 9.2. Đọc thẻ VLAN trong một frame Ethernet

Dạng minh họa khi điểm capture đã giữ tag:

```text
Ethernet II
  Destination: ff:ff:ff:ff:ff:ff
  Source:      02:11:22:33:44:55
  802.1Q Virtual LAN:
    Priority: 0
    DEI:      0
    ID:       20
  Type:       ARP
  ARP Request: Who has 10.10.20.1? Tell 10.10.20.11
```

Đọc được: đây là frame broadcast có **VLAN ID 20 tại điểm quan sát**, đang hỏi MAC của gateway. **Chưa biết** gateway đã nhận hay trả lời, và **chưa biết** frame có vượt qua mọi trunk tiếp theo không. Cần capture/neighbor/MAC table ở các điểm khác để trả lời các câu hỏi đó.

Nếu frame capture mang **VLAN ID 30** trên trunk trong khi nguồn được kỳ vọng thuộc VLAN 20, hãy xác nhận cổng access, trunk tagging và mapping của AP/hypervisor. Một điểm capture duy nhất có thể sai vị trí và không phản ánh hướng truyền bạn đang chẩn đoán.

## 10. Đọc bảng MAC và ARP/NDP để lần theo frame

Switch thường **học MAC nguồn** theo VLAN và ingress port. Bảng MAC giúp đặt câu hỏi: “frame của MAC máy nguồn có xuất hiện ở VLAN mong đợi trên switch này không?”.

Ví dụ giả lập tại SW-A:

```text
SW-A# show mac address-table vlan 20
Vlan    Mac Address       Type       Ports
----    -----------       ----       -----
 20     0211.2233.4455    DYNAMIC    Gi1/0/1
 20     02aa.bbcc.ddee    DYNAMIC    Gi1/0/48
```

MAC `02:11:22:33:44:55` nằm ở port PC-A, MAC `02:aa:bb:cc:dd:ee` nằm phía trunk. Điều này gợi ý thiết bị đã phát traffic tương ứng; **không** có nghĩa SW-B cũng học MAC đó ở đúng VLAN.

### Phép thử có thứ tự

1. Phát một lưu lượng có kiểm soát từ máy nguồn (ví dụ ARP request tới gateway cùng subnet).
2. Xem trên SW-A: MAC nguồn được học vào **VLAN 20** ở access port đúng không?
3. Xem trên SW-B: MAC nguồn đó có được học vào **VLAN 20** trên trunk từ SW-A không?
4. Nếu SW-B không học, so **allowed VLAN, native/untagged, STP, port-channel, lỗi cổng** và dùng mirror/capture khi được phép.
5. Nếu SW-B có học, kiểm cổng egress/đích và phản hồi ARP của gateway/PC-B.
6. Khi ARP thành công nhưng ứng dụng thất bại, chuyển sang **IP route, ACL, TCP/TLS/HTTP** thay vì giữ giả thuyết VLAN sai.

**Chú ý:** bảng MAC có timeout aging; không thấy MAC có thể vì host chưa gửi traffic, thiết bị dùng interface khác, MAC bị học trên nhánh thay thế, port-security hoặc capture sai thời điểm. MAC có thể di chuyển (MAC flapping) do loop, VM migration hoặc thiết kế mạng; cần log và topo để phân biệt.

Ở mạng IPv6, **Neighbor Discovery** sử dụng ICMPv6 Neighbor Solicitation/Advertisement và multicast, không phải ARP broadcast. Một cấu hình IPv4 DHCP sai VLAN có thể đi kèm biểu hiện IPv6 khác nhau; phải chốt giao thức đang bị ảnh hưởng.

## 11. Phân biệt mất kết nối trong VLAN với lỗi liên VLAN

### 11.1. Cùng VLAN nhưng không thấy nhau

Máy A và B đều là `10.10.20.0/24`, nhưng không học ARP của nhau. Ưu tiên kiểm tra: đúng access VLAN ở cả hai đầu, có đường forwarding VLAN20 qua trunk không, MAC table theo VLAN, port-isolation/private VLAN, STP, 802.1X, ACL lớp 2 hoặc guest Wi-Fi client isolation.

Việc **khác IP subnet hoặc netmask** dù cùng VLAN cũng khiến thử IP gặp lỗi logic. Nên so đồng thời subnet/mask và VLAN; **không mặc định** subnet và VLAN luôn ánh xạ một-một trong mọi mạng.

### 11.2. Cùng VLAN tốt nhưng khác VLAN không tới

PC-A `10.10.20.11` ping được PC-B `10.10.20.12`; chỉ máy `10.10.10.11` thuộc VLAN10 không truy cập được. Khi đó VLAN20 **đã có bằng chứng forwarding** trên chặng thử, còn vấn đề tiếp theo có thể là:

- SVI/gateway VLAN20 hoặc VLAN10 không hoạt động.
- Không có route hoặc route chiều về sai.
- Firewall/ACL chặn luồng VLAN20 → VLAN10.
- Đích không trả ICMP/TCP hoặc chính sách dịch vụ hạn chế.
- DNS trả IP khác với endpoint kỳ vọng.

Kiểm `ip route`/`route print` ở host, bảng định tuyến/ARP trên gateway, firewall log, TCP port và HTTP thực tế. **Không yêu cầu trunk cho phép mọi VLAN chỉ vì chưa truy cập được một server khác subnet**; có thể traffic đã đi qua gateway và bị chặn đúng chính sách.

### 11.3. DHCP thất bại nhưng ping IP tĩnh cùng VLAN hoạt động

Tình huống này làm giả thuyết **mất hoàn toàn forwarding lớp 2** yếu đi, nhưng vẫn có thể liên quan DHCP snooping/ACL, relay, server, VLAN policy riêng cho DHCP hoặc thiếu đường tới server. Đọc DHCP Discover/Offer/Request/Ack tại client, switch/relay/server theo quyền truy cập. Không dùng việc ping tĩnh thành công để tuyên bố toàn bộ hệ thống DHCP và routing hoạt động.

## 12. Tình huống A: VLAN 20 bị thiếu trong allowed list của trunk

**Bối cảnh giả lập:** PC-A ở SW-A, PC-B ở SW-B, cả hai được thiết kế ở VLAN20. VLAN10 giữa hai switch hoạt động. Cả hai cổng uplink đều `link up`; PC-A và PC-B không ARP được nhau. Dịch vụ `app.internal.test` chỉ lỗi từ PC-B.

### Bước 1 — Giữ nguyên bằng chứng ban đầu

```text
Thời điểm: 09:30 GMT+7
Nguồn: PC-A 10.10.20.11/24, access SW-A Gi1/0/1 VLAN20
Đích: PC-B 10.10.20.12/24, access SW-B Gi1/0/2 VLAN20
Trunk: SW-A Gi1/0/48 <-> SW-B Gi1/0/48
Đối chứng: VLAN10 qua cùng trunk hoạt động
Triệu chứng: ARP VLAN20 không có Reply, link cả hai đầu up
```

### Bước 2 — Kiểm tra từng chặng

Giả sử lệnh `show interfaces trunk` cho thấy:

| Thuộc tính | SW-A | SW-B |
|---|---|---|
| Mode vận hành | trunk | trunk |
| Native VLAN | 999 | 999 |
| Allowed VLAN | 10,20,30,999 | **10,30,999** |
| STP VLAN20 | forwarding | Chưa có forwarding VLAN20 trên trunk |
| MAC nguồn PC-A (VLAN20) | Học ở access port | Không học từ trunk |

**Suy luận:** khác biệt allowed VLAN20 là manh mối mạnh giải thích vì sao frame VLAN20 không được chuyển từ SW-A sang SW-B, trong khi VLAN10 vẫn hoạt động. Để chắc chắn, xác minh VLAN20 có tồn tại trên SW-B, counter/log và nếu cần capture tagged VLAN20 hai đầu uplink.

### Bước 3 — Xác nhận thay đổi đúng phạm vi

Quản trị viên đối chiếu tài liệu thiết kế và xác nhận VLAN20 **được phép mang qua trunk**, rồi cập nhật cấu hình theo quy trình đã duyệt. Không mở toàn bộ VLAN trên trunk khi chỉ cần VLAN20; hạn chế trunk là một phần kiểm soát phân đoạn mạng.

### Bước 4 — Kiểm chứng sau sửa

Yêu cầu kiểm tra:

- SW-B nhận và học MAC PC-A ở **VLAN20** trên uplink đúng.
- ARP giữa PC-A và PC-B hoàn tất; không có STP/port-security block bất thường.
- DHCP nếu có và kết nối IP cùng VLAN hoạt động.
- TCP/TLS/HTTP của ứng dụng cần dùng thành công từ cả PC-A và PC-B.
- VLAN10 và VLAN30 vẫn hoạt động theo baseline, log không báo mismatch.

**Điểm học:** trạng thái trunk `up` và một VLAN khác hoạt động **không chứng minh** VLAN20 đã được allowed/forward trên cùng liên kết.

## 13. Tình huống B: access VLAN sai khiến máy nhận địa chỉ IP không mong đợi

**Bối cảnh giả lập:** Máy `PC-C` cần ở VLAN20, gateway `10.10.20.1`. Máy mới chuyển bàn đến switch khác và nhận `10.10.30.77/24`, gateway `10.10.30.1`, trong khi link lên 1 Gbps bình thường.

**Dữ liệu đã kiểm:**

```text
Windows PC-C:
  Ethernet: Up, 1 Gbps
  IPv4: 10.10.30.77/24
  Gateway: 10.10.30.1
  DHCP server: 10.10.30.10

Switch access port:
  Operational mode: access
  Access VLAN: 30

Thiết kế được xác nhận:
  PC-C phải thuộc VLAN20, gateway 10.10.20.1
```

**Suy luận:** thiết bị đang nhận cấu hình từ VLAN30 phù hợp với port access VLAN30. Có bằng chứng cụ thể để đề xuất kiểm tra/sửa **VLAN port PC-C** theo thiết kế. Cần phân biệt trường hợp cổng được NAC cấp VLAN động hoặc host có cấu hình IP tĩnh sai; số `10.10.30.77` **một mình** chưa đủ để kết luận.

Sau khi quản trị viên thực hiện thay đổi, xác nhận DHCP/neighbor/route, domain policy và các yêu cầu HTTP/TLS trong VLAN20; không chỉ nhìn máy nhận lại IP.

## 14. Tình huống C: native VLAN mismatch hoặc tag bị xử lý khác dự kiến

**Bối cảnh giả lập:** SW-A trunk native VLAN999, SW-B trunk native VLAN10. Thiết bị giám sát thuộc một mạng quản trị chập chờn, trong khi một số VLAN tagged vẫn liên lạc được.

**Bước quan sát:** kiểm tra mode/allowed/native hai đầu, log cảnh báo native mismatch, packet capture ở trunk có bảo toàn tag, MAC learned theo VLAN và trạng thái STP. Đặt câu hỏi **có frame untagged đi qua không**, frame đó được phân loại vào VLAN nào ở mỗi đầu.

**Các khả năng cần phân biệt:**

- Nếu có frame không tag và hai đầu phân loại khác nhau, có thể chuyển lưu lượng vào miền VLAN không mong đợi.
- Nếu hai đầu đều **tag tất cả VLAN**, native VLAN mismatch ở cấu hình có thể không tạo tác động trực tiếp lên các frame tagged; xem chính sách cụ thể và log.
- Nếu nền tảng chặn frame/port do mismatch, lỗi quan sát sẽ khác trường hợp phân loại sai.
- Nếu cấu hình được sửa nhưng ứng dụng vẫn lỗi, tiếp tục xem route/NAC/firewall hoặc các hop khác.

Không tự “sửa nhanh” bằng cách chuyển native VLAN về VLAN1 trên toàn bộ trunk. Cần tuân thủ thiết kế mạng, bảo đảm hai đầu thống nhất và kiểm chứng ảnh hưởng tới các VLAN đang hoạt động.

## 15. Tình huống D: đường trunk đúng nhưng ứng dụng vẫn không kết nối

Giả sử hai switch đều cho phép VLAN20, MAC học đúng ở mỗi đầu, PC-B ARP gateway VLAN20 thành công, DHCP cấp IP và gateway đúng. Tuy nhiên `curl` tới `https://app.internal.test/health` báo timeout TCP/443.

Thay vì tiếp tục đổi VLAN, hãy chuyển sang kiểm tra:

```bash
# Trên PC-B Linux giả lập
ip route get 10.20.8.15
ping -c 3 10.10.20.1
curl -v --connect-timeout 5 --max-time 15 \
  https://app.internal.test/health
```

Vì app ở `10.20.8.15` thuộc mạng khác, cần hỏi gateway/firewall có route tới đích và route chiều về không; ACL cho phép TCP/443 từ VLAN20 không; DNS có trả đúng IP không; có SYN/SYN-ACK hay chỉ retransmission; TLS/HTTP trả mã gì.

**Điểm học:** forwarding lớp 2 trong VLAN20 đã được chứng minh cho các chặng cần thiết, nên phải mở rộng giả thuyết đúng lớp. Kết nối gateway thành công chưa chứng minh inter-VLAN routing và ứng dụng hoạt động.

## 16. Các sai lầm chẩn đoán thường gặp

| Phát biểu vội | Vấn đề | Cách kiểm chứng |
|---|---|---|
| “Cáp link up nên VLAN đúng.” | Carrier không chứa thông tin access VLAN/allowed trunk | Đọc mode, VLAN, MAC, forwarding |
| “Trunk up nghĩa là mọi VLAN qua được.” | Allowed list, VLAN active và STP có thể khác nhau theo VLAN | So trạng thái từng VLAN ở **cả hai đầu** |
| “Không thấy tag trong Wireshark trên PC nên switch không tag.” | Access port thường gửi untagged; NIC offload/VM có thể strip tag | Capture ở trunk đúng điểm, kiểm offload |
| “Không ping được gateway chắc chắn sai VLAN.” | ICMP có thể bị lọc, route và policy sai | ARP/NDP, neighbor, capture, TCP đúng dịch vụ |
| “Có MAC trong bảng là đích đã nhận.” | MAC learned phản ánh frame nguồn ở VLAN/port được nhìn thấy | So MAC ở switch kế tiếp và trả lời đích |
| “Hai VLAN cùng subnet thì liên lạc trực tiếp.” | VLAN tách broadcast domain; cấu hình IP không hợp nhất miền L2 | So VLAN, ARP, gateway/routing |
| “DHCP không cấp IP thì trunk hỏng.” | Có thể DHCP relay, pool, ACL, NAC, VLAN access | Capture DORA + log server/relay + switch |
| “Native VLAN phải luôn là VLAN1.” | Thiết kế và policy thay đổi giữa các tổ chức | So native/untagged trên hai đầu và tiêu chuẩn nội bộ |
| “Allowed VLAN20 ở SW-A là đủ.” | SW-B cũng phải cho phép và forward VLAN20 | So bảng allowed/active/STP cả hai đầu |
| “Cứ mở tất cả VLAN để thử.” | Mở rộng broadcast và phạm vi truy cập, thay đổi bằng chứng | Xác định đúng VLAN và xác nhận cấu hình được duyệt |

## 17. Bộ câu hỏi tự luyện có đáp án

**Bài 1.** PC-A và PC-B đều ở VLAN20 qua hai switch. Hai cổng access đúng VLAN20, uplink `up`, VLAN10 qua uplink hoạt động, nhưng SW-B không học MAC PC-A trong VLAN20. Bạn kiểm gì trước?

*Đáp án gợi ý:* So allowed VLAN20 hai đầu trunk, VLAN20 active, STP/port-channel, native/tagging và counters. Chạy phép thử ARP từ PC-A rồi quan sát MAC/capture ở từng điểm. Không suy “cáp đứt” chỉ từ MAC thiếu.

**Bài 2.** Capture trên PC-A kết nối access VLAN20 không hiển thị 802.1Q tag. Điều đó có bất thường không?

*Đáp án:* Thường là bình thường vì switch gửi frame ra access port không tag. Muốn kiểm thẻ trên trunk phải quan sát vị trí trunk thích hợp và lưu ý SPAN, NIC offload hoặc vSwitch có thể làm tag biến mất trong capture.

**Bài 3.** SW-A trunk native VLAN999, SW-B native VLAN10, còn VLAN20 gửi tagged đúng hai đầu. Có thể kết luận mọi traffic VLAN20 sẽ chắc chắn rơi không?

*Đáp án:* Không. Frame tagged VLAN20 có thể vẫn được chuyển tiếp; hậu quả của mismatch chủ yếu liên quan cách xử lý frame untagged và policy/STP/thiết bị. Cần log, trạng thái forwarding, capture và xác nhận thực tế thay vì suy tuyệt đối.

**Bài 4.** PC-C dự kiến VLAN20 nhưng DHCP nhận `10.10.30.77`. Có thể kết luận port access sai không?

*Đáp án:* Đây là manh mối mạnh nếu subnet đó được thiết kế cho VLAN30, nhưng vẫn cần đọc access VLAN, VLAN động từ NAC, DHCP server/relay và cấu hình IP/VM. Chỉ đề xuất sửa khi xác nhận port thực và thiết kế.

**Bài 5.** Trunk hai đầu đều allowed VLAN20, MAC học đúng, ARP gateway hoạt động, nhưng HTTP trả `403`. Bạn nên điều tra gì?

*Đáp án:* HTTP `403` là phản hồi của thành phần HTTP; kiểm tra auth/policy, reverse proxy/WAF, ứng dụng và log có request ID. Chưa có bằng chứng đáng kể để đổi VLAN chỉ vì truy cập bị từ chối.

**Bài 6.** Vì sao các máy khác VLAN cần gateway để giao tiếp IP, dù hai switch nối với nhau qua trunk mang cả hai VLAN?

*Đáp án:* Trunk vận chuyển **nhiều miền VLAN tách biệt**, không tự bridge giữa VLAN10 và VLAN20. Giao tiếp IP giữa hai subnet thường cần route trên thiết bị L3 và được policy cho phép; frame của host được gửi tới MAC gateway trên VLAN nguồn.

**Bài 7.** Tại sao switch không thấy MAC của PC trong bảng MAC VLAN20 chưa đủ chứng minh đường trunk hỏng?

*Đáp án:* Bảng MAC học **MAC nguồn khi có traffic**, có aging, có thể nằm trên cổng/hướng khác do topo, vSwitch, LACP hoặc policy. Kích thích lưu lượng đúng nguồn, so theo thời điểm và kiểm từng chặng.

## 18. Mẫu biên bản chẩn đoán VLAN

| Trường | Ví dụ điền |
|---|---|
| Sự cố / thời điểm | INC-204, 09:30 GMT+7, ngày kiểm tra (giả lập) |
| Nguồn/đích | PC-A `10.10.20.11` / PC-B `10.10.20.12` |
| VLAN, cổng nguồn/đích | VLAN20, SW-A `Gi1/0/1` / SW-B `Gi1/0/2` |
| Trunk liên quan | SW-A `Gi1/0/48` ↔ SW-B `Gi1/0/48` |
| Triệu chứng đo | Không có ARP Reply, khác VLAN10 còn hoạt động |
| Access VLAN thực đo | Cả hai access VLAN20 |
| Allowed/native trunk | SW-A 10,20,30,999 / SW-B 10,30,999; native 999 |
| STP/MAC/packet capture | SW-B không học MAC PC-A VLAN20 trong phép thử |
| Giả thuyết | VLAN20 thiếu ở allowed list phía SW-B |
| Điều chưa biết | Có còn hop nào hoặc policy khác ảnh hưởng không |
| Hành động xác minh | Đối chiếu thiết kế, log, cấu hình, rồi đề xuất đổi đúng scope |
| Sau sửa | SW-B học MAC, ARP hoạt động, dịch vụ HTTP/TLS hoàn tất |

Biên bản có giá trị khi mỗi phát biểu được kèm **thiết bị, thời điểm, câu lệnh và đầu ra**, không chỉ ảnh chụp một trạng thái tình cờ. Nếu yêu cầu dùng packet capture, chỉ thu luồng được cho phép và hạn chế chia sẻ MAC/IP nội bộ, hostname, cookie, token hoặc payload nhạy cảm.

## 19. Checklist kết thúc phiên khoanh vùng

- [ ] Xác nhận **thiết bị, cáp, port** và topo vật lý đúng với thực tế.
- [ ] Xác nhận **VLAN/subnet dự kiến**, MAC, IP, gateway, nguồn và đích.
- [ ] Đọc mode và trạng thái **access port**, VLAN hiện tại, 802.1X/NAC nếu có.
- [ ] Đọc **cả hai đầu trunk**: mode, allowed VLAN, native/PVID, tag policy, VLAN active.
- [ ] Kiểm tra STP/port-channel, MAC learning, errors, discards và trạng thái forwarding theo VLAN.
- [ ] Lưu bằng chứng từ ARP/NDP hoặc DHCP ở những vị trí thích hợp, không suy theo ping đơn lẻ.
- [ ] Nếu bắt gói để xem thẻ, đã xác định **vị trí capture** và giới hạn do offload/SPAN/VM.
- [ ] Với lưu lượng liên VLAN, đã kiểm SVI/gateway, route, ACL và đường về.
- [ ] Đã xác minh TCP/UDP, TLS, HTTP **của dịch vụ thực tế** khi sự cố liên quan ứng dụng.
- [ ] Có phép đo đối chứng, timestamp, giả thuyết còn mở và cách xác minh sau thay đổi.
- [ ] Chỉ đề xuất thay đổi **đúng VLAN/cổng/phạm vi** dựa trên thiết kế và bằng chứng; kiểm tra lại các VLAN khác sau sửa.

**Điểm cần nhớ:** VLAN không chỉ là một số được ghi trong cấu hình. Muốn biết dữ liệu có đi đúng miền mạng hay không, hãy lần theo frame từ **access ingress → VLAN nội bộ → trunk tagged/untagged → trunk ingress → access egress**, rồi kiểm tra ARP/DHCP, gateway và ứng dụng đúng tầng. Liên kết vật lý `up` và trunk đã bật chỉ là điểm bắt đầu; bằng chứng tốt nhất đến từ **hai đầu đường truyền và hành vi dữ liệu thật**.
