# Đối chiếu bảng MAC với cổng vật lý và vị trí thiết bị

## Mục tiêu học tập

Hoàn thành bài học, bạn có thể:

- Giải thích cách switch Ethernet **học địa chỉ MAC nguồn**, lưu bảng chuyển tiếp MAC (MAC address table/FDB) theo VLAN và vì sao một mục có thể thay đổi hoặc hết hạn.
- Đối chiếu **IP → MAC → VLAN → cổng switch → thiết bị nối tiếp → cổng access → ổ mạng/vị trí thực** bằng bằng chứng có timestamp.
- Phân biệt **cổng nối trực tiếp endpoint** với uplink, port-channel, trunk, điểm truy cập Wi-Fi, IP phone, hypervisor hoặc đường hầm mạng ảo.
- Dùng công cụ trên endpoint và switch để xác nhận IP/MAC, bảng ARP/IPv6 Neighbor Discovery, MAC table, LLDP, trạng thái cổng và sơ đồ cáp.
- Xử lý trường hợp **không tìm thấy MAC, MAC xuất hiện trên nhiều cổng, MAC move/flap** hoặc thông tin asset không khớp mà chưa vội sửa VLAN, rút cáp hay xóa bảng MAC.
- Viết biên bản có thể tái hiện và bàn giao cho đội LAN/endpoint khi cần kiểm tra trực tiếp cổng hoặc vị trí thiết bị.

Bài thuộc chương **Mạng cục bộ** của mô-đun **NETWORK_TROUBLESHOOTING**. Trong một quy trình chẩn đoán từ triệu chứng và phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS và HTTP, truy dấu MAC là cách khoanh vùng **thiết bị hoặc đoạn LAN đang chuyển tiếp frame**, không tự chứng minh nguyên nhân cuối cùng của một TCP timeout hoặc lỗi HTTP. Dùng bảng MAC, log và phép đo để xác định nơi cần kiểm tra kế tiếp thay vì thay cấu hình theo phỏng đoán.

## 1. Bảng MAC cho biết điều gì?

Switch Ethernet học từ **địa chỉ MAC nguồn** của frame đi vào một cổng thuộc một VLAN/bridge domain. Mục được học thường chứa:

- **VLAN/bridge domain** mà frame thuộc về.
- **MAC address** đã quan sát ở phía nguồn.
- **Cổng logic/physical interface** nơi switch học MAC, ví dụ `Gi1/0/18`, `Te1/1/1` hoặc `Po12`.
- **Kiểu mục**: dynamic, static, secure hoặc remote tùy hệ thống; một số thiết bị có thêm tuổi (age), EVPN/VTEP hay flags.

Ví dụ bảng học tại một switch access:

```text
VLAN    MAC address      Type       Port
120     0211.2233.4455   DYNAMIC    Gi1/0/18
120     02aa.bbcc.ddee   DYNAMIC    Gi1/0/24
210     0211.2233.4455   DYNAMIC    Po1
```

Trong ví dụ trên, `02:11:22:33:44:55` là MAC mẫu; cách viết `0211.2233.4455` của một số switch, `02:11:22:33:44:55` của Linux và `02-11-22-33-44-55` của Windows biểu diễn cùng 48 bit. Cần **chuẩn hóa cách viết nhưng giữ nguyên giá trị** trước khi so sánh. Đừng bỏ qua VLAN: cùng một MAC có thể có mục ở nhiều VLAN tùy thiết kế và hành vi hệ thống.

Bảng MAC trả lời câu hỏi: **“Để gửi frame trong VLAN này đến MAC này, switch đang dùng cổng nào?”** Nó **không trực tiếp** trả lời “người dùng đang ngồi ở phòng nào” hoặc “IP này có thuộc MAC đó hay không”.

### 1.1. Học và hết hạn MAC

- Frame từ thiết bị đi vào switch với **source MAC** sẽ cập nhật vị trí học của MAC đó trong VLAN tương ứng.
- Với mục *dynamic*, switch có thể loại bỏ khi không thấy traffic nguồn trong thời gian aging được cấu hình.
- Mục *static*, *secure* hoặc mục được tạo bởi cơ chế control-plane/EVPN có quy tắc khác dynamic thông thường; đọc type/flags trước khi diễn giải.
- Khi MAC chưa được học, switch có thể **flood unknown unicast** trong phạm vi VLAN theo cấu hình và chính sách. Vì vậy “không có mục MAC” không luôn có nghĩa endpoint đã tắt hay không tồn tại.
- Khi endpoint di chuyển, thay port, đổi AP hoặc topology thay đổi, cùng MAC có thể được học lại ở cổng mới. Sự kiện *MAC move* bất thường cần đối chiếu thời gian, số lần và đường đi.

Ví dụ, một máy chỉ nhận frame mà chưa phát frame có source MAC trong khoảng đang đo có thể chưa xuất hiện trong bảng của switch đó. Lưu ý nhiều switch có giới hạn học, kiểm soát port-security, storm control hoặc chính sách L2 ảnh hưởng hành vi quan sát.

### 1.2. Phân biệt MAC table với ARP và IPv6 Neighbor Discovery

Ba nguồn dữ liệu dễ bị nhầm là:

| Dữ liệu | Ánh xạ chính | Thuộc thiết bị | Lưu ý |
| --- | --- | --- | --- |
| **FDB/MAC address table** | `(VLAN, MAC) → port` hoặc remote next hop | Switch/bridge L2 | Học MAC từ frame; biết hướng L2, chưa biết IP hoặc vị trí phòng. |
| **ARP table** (IPv4) | `IPv4 → MAC` của neighbor trên liên kết L2 | Host/router/SVI | Có thể stale, incomplete, thay đổi theo ARP/VRRP/anycast hoặc proxy ARP. |
| **Neighbor Discovery cache** (IPv6) | `IPv6 → link-layer address` khi áp dụng | Host/router/SVI | Có trạng thái REACHABLE, STALE, INCOMPLETE; không phải bản đồ vị trí thiết bị. |

Nếu máy cần truy cập **IP ở mạng khác**, neighbor cache của máy thường chứa **MAC của default gateway**, không phải MAC của máy đích ở subnet xa. Tại mỗi hop định tuyến, Ethernet source/destination MAC thay đổi theo liên kết. Vì vậy không thể tra một MAC endpoint xuyên qua các VLAN/router như thể đây là một frame Layer 2 liên tục.

Một MAC trong ARP cũng có thể đại diện cho gateway ảo (VRRP/HSRP), proxy ARP hoặc thiết bị trung gian. Phải xác nhận đích là endpoint thật trước khi lần theo.

### 1.3. Cổng trong FDB chưa chắc là cổng có thiết bị cuối

```text
Laptop
  |
Jack 3F-A-024 -- patch panel -- Gi1/0/18 [SW-ACCESS-03]
                                      |
                                  Po1 / trunk
                                      |
                                  Po12 [SW-DIST-01]
                                      |
                                      +---- VLAN 120 gateway / router
```

Nếu tra MAC laptop trên `SW-DIST-01` và thấy `Po12`, điều đó thường nghĩa là **MAC nằm phía sau port-channel Po12**. Tiếp tục xác định peer trên Po12, sang switch access và tra lại MAC theo đúng VLAN. Chỉ khi bảng tại switch gần endpoint chỉ ra cổng access trực tiếp, và thông tin topology/cáp xác nhận, ta mới có thể gắn với vị trí ổ mạng.

Đối với AP Wi-Fi, IP phone có PC pass-through, hub/switch không quản lý hoặc hypervisor, ngay cả port access cũng có thể chứa nhiều thiết bị phía sau. Một dòng FDB không đủ xác định ai là người đang dùng máy đó.

## 2. Chuẩn bị thông tin trước khi lần dấu

Tối thiểu cần có **mốc thời gian**, **định danh thiết bị mục tiêu** và **điểm quan sát**. Mẫu ghi nhận:

| Trường | Ví dụ | Cách xác minh |
| --- | --- | --- |
| Triệu chứng và phạm vi | Một laptop không truy cập được API nội bộ; thiết bị khác cùng VLAN hoạt động. | Ticket, người dùng, phép thử đối chứng. |
| Thời gian | `2026-12-08T14:18:20+07:00`. | Đồng hồ endpoint/switch, kiểm tra lệch thời gian. |
| IP của endpoint | `192.0.2.45/24`. | Đọc cấu hình IP tại endpoint hoặc lease được xác minh. |
| MAC của NIC cần tìm | `02:11:22:33:44:55`. | Đọc trực tiếp từ đúng NIC/VLAN/adapter, đối chiếu ARP/ND/DHCP. |
| VLAN/bridge domain | VLAN `120`. | Switchport/SVI, bảng học, thông tin mạng đã xác minh. |
| Switch gần nhất đã biết | `SW-DIST-01`, IP quản trị trong inventory. | Sơ đồ/tài sản mạng, discovery có quyền. |
| Đường cáp/vị trí kỳ vọng | `SW-ACCESS-03 Gi1/0/18` → jack `3F-A-024`. | Patch panel records, LLDP, nhãn cáp, xác nhận tại hiện trường. |
| Cần trả lời | MAC xuất hiện ở đâu và có thực là endpoint này? | Ghép kết quả nhiều nguồn, không đoán từ IP. |

Các IP `192.0.2.0/24` và MAC bắt đầu `02:` trong bài chỉ phục vụ ví dụ. Trên môi trường thật, dùng địa chỉ và tên thiết bị được phép truy cập; đừng ghi bí mật, thông tin cá nhân hoặc dữ liệu ngoài phạm vi incident.

### 2.1. Xác nhận đúng NIC và đúng MAC của endpoint

**Linux:**

```bash
date --iso-8601=seconds
ip -br addr
ip -br link
ip -d link show
```

`ip -br link` hiển thị các interface và địa chỉ MAC (nếu loại interface có); `ip -d link show` giúp nhận diện VLAN subinterface, bond, bridge hoặc interface ảo. Với Wi-Fi, có thể có MAC riêng theo SSID. Nếu máy có nhiều adapter hoặc VPN, ghi **NIC gửi traffic trên LAN cần điều tra**, không lấy MAC đầu tiên trong danh sách.

**Windows PowerShell:**

```powershell
Get-Date -Format o
Get-NetAdapter | Format-Table Name, Status, MacAddress, LinkSpeed -AutoSize
Get-NetIPConfiguration
```

Hãy so `InterfaceAlias/InterfaceIndex`, IP và MAC của adapter đang kết nối. Wi-Fi adapter hoặc máy dùng MAC ngẫu nhiên có thể hiển thị địa chỉ khác MAC nhà sản xuất trên nhãn. Một địa chỉ được suy ra từ DHCP lease cũng cần kiểm tra xem lease còn hiệu lực hay đã cấp lại.

### 2.2. Nếu chỉ biết IP, xác minh ánh xạ IP–MAC

Trên Linux, từ host/router **có kết nối L2 phù hợp** tới VLAN/segment chứa endpoint:

```bash
ip neigh show
ip -4 neigh show to 192.0.2.45
```

Trên Windows:

```powershell
Get-NetNeighbor -AddressFamily IPv4
Get-NetNeighbor -IPAddress 192.0.2.45
```

Hoặc `arp -a` nếu cần góc nhìn truyền thống. Cần phân biệt entry mới và entry stale/incomplete. Nếu truy vấn từ máy nằm **khác subnet**, bạn có thể chỉ thu được MAC gateway hoặc không có neighbor entry trực tiếp. Khi đó hãy tra ARP/ND trên SVI/router phục vụ VLAN đích hoặc từ một host hợp lệ trong cùng LAN.

Với IPv6, ghi đủ địa chỉ scope/interface; ví dụ link-local `fe80::/10` có thể lặp theo nhiều interface và cần chỉ rõ link. Dùng `ip -6 neigh show` trên Linux hoặc `Get-NetNeighbor -AddressFamily IPv6` trên Windows. Không đồng nhất địa chỉ IPv6 với MAC từ phần đuôi IPv6: địa chỉ riêng tư/ổn định và nhiều phương pháp sinh IID hiện đại không chứa MAC.

**Kiểm chứng ánh xạ:** đối chiếu endpoint trực tiếp, DHCP lease còn hạn, ARP/ND trên gateway/SVI và thông tin quản lý tài sản khi có. Dữ liệu này có thể không đồng nhất tức thời do cache, di chuyển hoặc thay NIC; ghi thời điểm từng quan sát.

## 3. Quy trình lần theo MAC từ switch phân phối tới cổng access

### Bước 1 — Xác định VLAN hoặc bridge domain phù hợp

Trước khi tra FDB, cần biết frame của endpoint thuộc VLAN nào tại **switch đang xem**. Trunk có thể mang nhiều VLAN; cùng MAC trên VLAN khác không nhất thiết là cùng thiết bị. Kiểm tra cấu hình access/native/tagged VLAN, QinQ hoặc bridge domain khi thiết kế có dùng.

Ghi vị trí điểm đo: `SW-DIST-01`, hệ điều hành/phiên bản thiết bị nếu liên quan, timestamp, VLAN 120. Không tự suy VLAN chỉ từ octet IP; subnet và VLAN là hai khái niệm riêng.

### Bước 2 — Tra MAC table trên switch đang có quyền xem

Trên **một số thiết bị Cisco IOS/IOS XE**, lệnh tham khảo:

```text
show mac address-table address 0211.2233.4455
show mac address-table vlan 120
show interfaces status
```

Cú pháp và kiểu MAC có thể khác theo hãng, OS, phiên bản và thiết bị L2/L3. Trên môi trường khác, dùng lệnh “show bridge/FDB/ethernet-switching table” tương đương. Không tự sao chép lệnh thay cấu hình sang môi trường chưa hiểu rõ.

Ví dụ tại `SW-DIST-01`:

```text
Switch: SW-DIST-01
VLAN    MAC address      Type       Port
120     0211.2233.4455   DYNAMIC    Po12
```

Kết luận **hiện tại**: switch phân phối học MAC trong VLAN 120 qua port-channel `Po12`. Đây có thể là uplink dẫn về switch access; **chưa phải vị trí vật lý của laptop**. Ghi MAC, VLAN, type, interface và timestamp của lần tra.

Nếu port là `Po12`, xem member interfaces, neighbor và peer ở phía đối diện. Không tự chọn một member vật lý trong port-channel làm đường đi duy nhất: lưu lượng có thể được phân bố theo thuật toán hash và bảng FDB chỉ hiển thị interface logic.

### Bước 3 — Dò peer bằng LLDP/CDP và thông tin topology

Lệnh tham khảo trên switch hỗ trợ LLDP:

```text
show lldp neighbors
show lldp neighbors detail
show interfaces port-channel 12
```

LLDP có thể cho biết tên thiết bị peer, cổng gửi thông tin, địa chỉ quản trị và capabilities; CDP là lựa chọn riêng của một số hệ sinh thái. **Không thấy LLDP/CDP không có nghĩa không có cáp/neighbor**: giao thức có thể bị vô hiệu, bị lọc hoặc peer không hỗ trợ.

Đối chiếu output với sơ đồ rack/patch panel, mapping port-channel, log thay đổi và inventory. Trong ví dụ, `Po12` phía distribution nối tới `Po1` trên `SW-ACCESS-03`.

### Bước 4 — Tra lại MAC cùng VLAN ở switch access

Trên `SW-ACCESS-03`:

```text
show mac address-table address 0211.2233.4455
show mac address-table interface GigabitEthernet1/0/18
show interfaces GigabitEthernet1/0/18 status
show interfaces GigabitEthernet1/0/18 switchport
```

Lệnh có thể khác theo nền tảng; đọc trong chế độ **show/read-only** trước. Ví dụ:

```text
Switch: SW-ACCESS-03
VLAN    MAC address      Type       Port
120     0211.2233.4455   DYNAMIC    Gi1/0/18
```

Tiếp tục xác định:

- `Gi1/0/18` là access, trunk/hybrid hay thành viên port-channel?
- Cổng có up, đúng VLAN/PVID không? Có port-security, 802.1X/MAB, voice VLAN, ACL hoặc err-disable?
- Cổng đang học bao nhiêu MAC? Một MAC có thể là endpoint, nhưng nhiều MAC có thể là IP phone có PC pass-through, AP, mini-switch hoặc VM host.
- Có link flap, CRC/FCS, input drops hoặc sự kiện MAC move tại thời điểm lỗi không?

Đây là **đầu mối cổng vật lý trên switch**, chưa bảo đảm địa điểm người dùng. Nếu cổng nối sang thiết bị khác, hãy tiếp tục theo topology.

### Bước 5 — Ánh xạ cổng switch tới vị trí thiết bị

Tìm chuỗi hồ sơ có thể kiểm tra:

```text
SW-ACCESS-03 / Gi1/0/18
        ↓ nhãn patch cord
Patch panel PP-03 / P18
        ↓ đường cáp cố định
Ổ mạng 3F-A-024 / tầng 3, khu A
        ↓ đối chiếu tại chỗ
Laptop/tài sản được quản lý
```

Nguồn chứng cứ gồm sơ đồ port-to-jack, asset inventory, LLDP/CDP (nếu peer hỗ trợ), biên bản đấu nối và xác nhận của người quản lý khu vực. **Mô tả interface** trên switch (ví dụ `description 3F-A-024`) chỉ là nhãn có thể cũ; nên đối chiếu ít nhất một nguồn độc lập trước khi xác nhận vị trí.

Không rút/cắm dây hoặc shutdown port để “xem ai mất mạng” nếu chưa được phép và chưa biết các thiết bị sau cổng. Cổng có thể phục vụ nhiều người dùng, điện thoại IP, camera, AP hoặc thiết bị sản xuất. Nếu cần xác minh cáp vật lý, phối hợp với người có quyền trong cửa sổ phù hợp.

### Bước 6 — Kiểm tra ngược và xác nhận tính nhất quán

Đến đây nên có ba bằng chứng liên kết:

1. Endpoint/IP hoặc nguồn quản lý xác nhận MAC cần tìm tại thời điểm T.
2. FDB VLAN 120 trên switch liên quan chỉ MAC qua chuỗi port distribution → access, phù hợp topology.
3. Hồ sơ cáp/vị trí hoặc xác nhận tại hiện trường gắn switch access port với thiết bị hoặc ổ mạng.

Nếu một bằng chứng mâu thuẫn, ghi **“chưa xác minh vị trí cuối”** và kiểm tra lại cache, source, VLAN hoặc thay đổi gần đây. Đối chiếu thêm lần thử từ endpoint được phép, chẳng hạn frame ARP/ICMP nhẹ gửi tới default gateway, để làm mới việc học MAC khi có cơ sở; ghi thời điểm và tránh tạo lưu lượng lớn.

## 4. Công cụ bổ sung trên Linux bridge và môi trường ảo

Switch vật lý không phải thiết bị duy nhất có FDB. Linux bridge và vSwitch cũng có bảng forwarding riêng.

Trên host Linux chạy bridge, nếu bạn có quyền quản trị:

```bash
date --iso-8601=seconds
ip -br link
bridge link show
bridge vlan show
bridge fdb show
```

Các lệnh `bridge` cho thấy port trong Linux bridge, thành viên VLAN và FDB. Không nhầm địa chỉ `self`/`permanent` thuộc bridge hoặc NIC với MAC dynamic của máy khách. Với VLAN-aware bridge, tra VLAN đi cùng MAC và port; output tùy kernel/iproute2.

Trong hypervisor/vSwitch, có thể thấy nhiều MAC máy ảo qua một uplink vật lý; phải lần tiếp vào port group/vNIC/VM bằng công cụ của hypervisor có thẩm quyền. Nếu MAC nằm ở remote VTEP của EVPN/VXLAN, bảng có thể chỉ đường tới **tunnel endpoint**, không phải cổng switch access trực tiếp. Truy dấu tiếp theo phải dựa trên VNI/bridge domain, MAC route và VTEP; không suy cổng vật lý cuối từ remote next hop.

Trên Wi-Fi, Ethernet switch thường học MAC của AP/thiết bị bridge tại uplink; kiến trúc controller/tunnel có thể thay đổi MAC mà switch thấy. Để xác định laptop không dây đang kết nối AP nào, ưu tiên bảng association ở AP/controller theo **client MAC đang dùng cho SSID đó**, timestamp, BSSID, AP và port uplink. MAC randomization trên thiết bị đầu cuối có thể làm MAC thay đổi theo SSID hoặc cấu hình.

## 5. Phân tích trường hợp thực tế giả định: truy dấu một máy không truy cập được dịch vụ

### 5.1. Triệu chứng

Lúc `2026-12-08T14:18:20+07:00`, người dùng ở tầng 3 báo laptop `client-3f-17` có IP `192.0.2.45/24` không truy cập được API nội bộ. Một máy khác trong VLAN 120 vẫn truy cập được. Endpoint xác nhận NIC Ethernet đang dùng MAC `02:11:22:33:44:55`.

Mục tiêu phép điều tra LAN là **xác định đúng cổng và nơi kết nối** để so trạng thái VLAN, link, event và counters. Chưa có chứng cứ để kết luận firewall, DNS hay ứng dụng sai.

### 5.2. Thu bằng chứng theo chuỗi

| Bước | Nguồn | Bằng chứng | Diễn giải |
| --- | --- | --- | --- |
| 1 | Endpoint / IPAM hoặc DHCP lease hợp lệ | `192.0.2.45` dùng `02:11:22:33:44:55`, NIC `Ethernet`. | Xác nhận danh tính mạng tạm thời; phải kiểm tra độ mới và đúng NIC. |
| 2 | SVI/router VLAN 120 | ARP `192.0.2.45 → 0211.2233.4455`. | Ánh xạ IPv4/MAC nhìn từ gateway; có thể chịu ảnh hưởng cache. |
| 3 | `SW-DIST-01` | FDB VLAN 120, MAC `0211.2233.4455` qua `Po12`. | Thiết bị ở phía sau uplink/port-channel, chưa chỉ ra cổng access. |
| 4 | LLDP/topology | `Po12` tới `SW-ACCESS-03 Po1`. | Chuyển điểm quan sát sang đúng switch peer. |
| 5 | `SW-ACCESS-03` | FDB VLAN 120, MAC qua `Gi1/0/18`. | MAC được học trên cổng access này tại thời điểm tra. |
| 6 | Cổng và hồ sơ cáp | `Gi1/0/18 → PP-03/P18 → jack 3F-A-024`. | Nơi có khả năng kết nối; cần xác nhận nhãn/đấu nối và endpoint. |
| 7 | Interface logs/counters | Link flap 2 lần lúc 14:17–14:19, RX FCS tăng ở port. | Gợi ý nhánh vật lý cần kiểm tra, chưa xác định dây hay PHY hỏng. |

Sau khi truy dấu, nhóm mạng có thể kiểm tra **đúng cổng `Gi1/0/18`** và đoạn cáp liên quan. Nếu counter tăng đồng thời với triệu chứng, đo tại hai đầu trong một cửa sổ rõ ràng; chỉ thay một yếu tố trong phép thử có kiểm soát (ví dụ patch cord đã được xác minh) khi được phép. Nếu link/counter bình thường, tiếp tục thu DNS, IP routing, TCP, TLS và HTTP từ nguồn gây lỗi.

### 5.3. Minh họa các lệnh read-only

```text
# Tại SW-DIST-01:
show mac address-table address 0211.2233.4455
show lldp neighbors detail

# Tại SW-ACCESS-03:
show mac address-table address 0211.2233.4455
show mac address-table interface GigabitEthernet1/0/18
show interfaces GigabitEthernet1/0/18 status
show interfaces GigabitEthernet1/0/18
```

Đây là cú pháp minh họa cho một số dòng switch; dùng lệnh tương đương ở nền tảng thực. Lưu **output thực cùng thời gian và thiết bị đã chạy**, không biến bản mẫu thành bằng chứng thật.

## 6. Khi dữ liệu MAC không như mong đợi

### 6.1. Không tìm thấy MAC

Các khả năng thường gặp:

- Endpoint chưa phát frame nguồn gần đây; mục dynamic đã aging out.
- Tra nhầm VLAN, bridge domain, switch hoặc hệ thống/VRF nơi frame không đi qua.
- IP–MAC ban đầu đã cũ; thiết bị đổi NIC, bật Wi-Fi, dùng MAC randomization hoặc DHCP lease đổi.
- Endpoint đang ở phía sau router, NAT, proxy, controller hoặc tunnel; switch hiện tại chỉ học MAC của next hop.
- Port bị down, VLAN bị chặn, policy/port-security giới hạn học MAC hoặc host không kết nối thật.
- MAC tồn tại dưới dạng static, secure hoặc EVPN remote thay vì dynamic mà câu lệnh đang lọc.

**Phép đo tiếp:** xác nhận lại MAC trực tiếp trên đúng endpoint, VLAN, điểm quan sát và thời điểm; quan sát frame nguồn có quyền hoặc đối chiếu log SVI/switch. Không xóa toàn bộ bảng MAC chỉ để “làm mới”; thao tác đó có thể tạo flooding và làm mất bằng chứng hiện tại.

### 6.2. Một cổng có nhiều MAC

Đây có thể là hành vi bình thường của:

- Port trunk hoặc uplink switch.
- IP phone nối PC qua cổng pass-through, đôi khi khác voice/data VLAN.
- Wi-Fi AP, switch không quản lý hoặc thiết bị IoT gateway.
- Hypervisor nhiều VM, Docker bridge hoặc thiết bị có bridge nội bộ.

Hãy kiểm tra mode cổng, số lượng MAC, VLAN đi kèm, LLDP neighbor và loại thiết bị phía sau. **Nhiều MAC không tự động chứng minh có loop hay thiết bị lạ**, nhưng có thể cần đánh giá rủi ro theo chính sách port-security/802.1X nếu trái thiết kế.

### 6.3. Cùng MAC xuất hiện/di chuyển giữa hai cổng

Phân biệt:

| Hiện tượng | Giả thuyết | Dữ liệu bổ sung |
| --- | --- | --- |
| MAC move đúng lúc laptop được cắm sang ổ mạng khác. | Di chuyển hợp lệ. | Link-down/up, ticket thay chỗ, LLDP/cổng mới, timestamps. |
| MAC đổi qua hai switch uplink liên tục. | Layer 2 loop, thiết kế multi-chassis, EVPN mobility, cấu hình LAG hoặc MAC duplicate. | STP events, MAC move log, topology, LACP/MLAG, bridge domain. |
| Hai endpoint báo cùng MAC. | MAC spoof/clone, vNIC cấu hình trùng hoặc thiết bị thay thế. | Asset inventory, endpoint logs, 802.1X/MAB, DHCP/ARP bindings. |
| MAC Wi-Fi chuyển AP theo vị trí người dùng. | Roaming bình thường hoặc client dùng MAC riêng. | Controller association history, AP/BSSID, timestamp. |

MAC flapping có thể gây gián đoạn forwarding nhưng **không có nghĩa chắc chắn bị loop**. Trước khi shutdown uplink hoặc cấu hình STP, đối chiếu topology, bằng chứng sự kiện và phạm vi ảnh hưởng; dùng quy trình sự cố nếu có nguy cơ gián đoạn nhiều người dùng.

### 6.4. FDB nói một cổng, asset inventory nói cổng khác

Đừng tự chọn nguồn dữ liệu thuận tiện. Bảng MAC thể hiện trạng thái học **tại thời điểm đo**; inventory mô tả vị trí **được ghi nhận**, có thể chưa cập nhật. Kiểm tra thời gian, VLAN, MAC thực của endpoint, peer, patch panel và nhãn cổng; xem gần đây có chuyển chỗ, thay switch/port hoặc tái đấu nối hay không.

Nếu cần người tại hiện trường xác minh, cung cấp **chuỗi cổng và bằng chứng** để họ kiểm tra có kiểm soát. Không dò bằng cách ngắt hàng loạt cổng.

### 6.5. Có thể truy ngược MAC từ IP mọi lúc không?

Không. ARP/ND cần đúng L2 context và còn dữ liệu hợp lệ. Trong mạng có L3 segmentation, overlay, proxy ARP, NAT, DHCP relay hoặc Wi-Fi tunnel, MAC mà một điểm thấy có thể chỉ là MAC của next hop hoặc thiết bị trung gian. **Đường đi xác định được tới đâu phải dừng kết luận tới đó.** Chuyển sang bảng L3, VTEP, controller hoặc nguồn dữ liệu quản lý thích hợp khi frame đã qua ranh giới L2.

## 7. Những phép đo nên kết hợp để xác minh cổng

| Nhóm bằng chứng | Giúp trả lời | Giới hạn |
| --- | --- | --- |
| FDB/MAC table `VLAN, MAC, port, type` | Switch đang học/forward MAC theo hướng nào? | Động, có aging/move; port có thể là uplink hoặc tunnel. |
| ARP/IPv6 ND hoặc DHCP lease | IP đích đang được ánh xạ tới MAC nào? | Cache/lease có thể cũ hoặc là địa chỉ gateway/proxy. |
| LLDP/CDP, sơ đồ mạng | Port đang nối với peer nào? | Có thể tắt hoặc dữ liệu chưa cập nhật; không phải định danh endpoint. |
| Switch interface status/counters | Cổng có carrier, lỗi FCS, drops, link flap không? | Counter tăng chưa đủ quy một nguyên nhân; phải so delta theo thời gian. |
| 802.1X/MAB, port-security logs | Identity hoặc cơ chế cấp quyền trên port có ghi nhận gì? | Định danh có thể là thiết bị trung gian; yêu cầu quyền truy cập theo tổ chức. |
| Wi-Fi controller/client association | Client MAC gắn SSID, AP và BSSID nào? | Roaming và MAC randomization có thể thay đổi theo thời gian. |
| Hypervisor/vSwitch/EVPN | MAC đang ở vNIC, port group, VTEP hoặc segment nào? | Không thể suy ra switchport vật lý cuối chỉ từ remote MAC entry. |
| CMDB/patch-panel mapping/field check | Cổng switch ứng với ổ mạng và khu vực nào? | Hồ sơ có thể cũ; cần đối chứng với hiện trường. |

## 8. Mẫu biên bản truy dấu MAC tới cổng và vị trí

Ví dụ YAML dưới đây mô tả **dữ liệu giả định** để cấu trúc hóa cuộc điều tra; không phải bằng chứng một sự cố đang diễn ra:

```yaml
incident_id: NET-20261208-031
topic: "Đối chiếu MAC với switchport và vị trí thiết bị"
reported_symptom: "Laptop không truy cập được một dịch vụ nội bộ"
impact: "Một máy; các máy khác trong VLAN 120 chưa thấy lỗi"
observation_time: "2026-12-08T14:18:20+07:00"
clock_sync: "chưa xác minh"
endpoint:
  asset: "client-3f-17"
  interface: "Ethernet"
  ipv4: "192.0.2.45/24"
  mac_normalized: "02:11:22:33:44:55"
  identity_confirmed_by:
    - "đọc MAC trên NIC"
    - "đối chiếu ARP tại gateway VLAN 120"
segment:
  vlan: 120
  bridge_domain: "LAN tầng 3 khu A"
traces:
  - device: "SW-DIST-01"
    mac_type: "dynamic"
    learned_port: "Po12"
    next_hop_verified_by: "LLDP và sơ đồ uplink"
    peer: "SW-ACCESS-03/Po1"
  - device: "SW-ACCESS-03"
    mac_type: "dynamic"
    learned_port: "Gi1/0/18"
    switchport_mode: "access"
    interface_vlan: 120
physical_mapping:
  switch_port: "SW-ACCESS-03 Gi1/0/18"
  patch_panel: "PP-03/P18"
  wall_jack: "3F-A-024"
  physical_device_verified: "chưa xác minh tại chỗ"
observations:
  - "MAC xuất hiện trong VLAN 120 ở hai điểm đo"
  - "Cổng access có link transitions gần cửa sổ lỗi"
  - "Chưa so delta FCS/counter của hai đầu"
uncertainty:
  - "Chưa xác minh cáp ở jack 3F-A-024 đang nối đúng asset"
  - "Chưa xác định lỗi tầng vật lý hay DNS/TCP/ứng dụng"
changes_made: "không thay đổi cấu hình"
next_action: >-
  Đối chiếu log/counters ở Gi1/0/18 với thời điểm lỗi,
  xác nhận mapping patch panel tại hiện trường,
  sau đó thử từ laptop và kiểm tra DNS/TCP/TLS/HTTP nếu link ổn định.
handoff_owner: "đội LAN/endpoint"
```

Trong biên bản thật, kèm tên người thu thập, lệnh và output, mã log/ảnh chụp đã lọc, timezone, khoảng đo, quyền xem dữ liệu và trạng thái phản hồi của nhóm tiếp nhận. Nếu MAC do thiết bị người dùng tự thay đổi, tránh dùng MAC làm chứng cứ định danh con người. Chỉ lưu dữ liệu cần thiết theo quy định nội bộ.

## 9. Checklist điều tra tại hiện trường

1. **Xác nhận mục tiêu:** lấy IP, MAC của đúng interface và thời điểm từ endpoint hoặc nguồn quản lý đáng tin; ghi IPv4/IPv6 và VLAN.
2. **Xác định điểm đo:** router/SVI, switch distribution hay access; đừng tra MAC endpoint xuyên một ranh giới định tuyến.
3. **Tra đúng cặp MAC + VLAN:** đọc FDB, kiểu mục, port và timestamp; không nhầm static/remote với dynamic.
4. **Theo topology:** nếu thấy uplink, trunk, port-channel hoặc tunnel, tìm peer và tiếp tục ở thiết bị phù hợp.
5. **Xác nhận port access:** mode, VLAN, link, số lượng MAC, LLDP, identity và các thiết bị nằm phía sau cổng.
6. **Đối chiếu vật lý:** sơ đồ patch panel, nhãn cáp, ổ mạng, vị trí, hồ sơ asset và xác nhận có thẩm quyền.
7. **Ghép dấu hiệu lỗi:** link transitions, FCS/CRC, drops, security event, MAC move trong đúng cửa sổ thời gian; chỉ số lịch sử không đủ xác định sự cố hiện tại.
8. **Kiểm chứng giả thuyết:** khi cần thử, chỉ đổi một yếu tố có kiểm soát, ghi trước/sau và chuẩn bị rollback nếu can thiệp.
9. **Bàn giao:** cung cấp chuỗi IP/MAC/VLAN/switchport/jack, bằng chứng và điều chưa rõ, người nhận và bước đo kế tiếp.
10. **Quay lại dịch vụ:** nếu LAN đã xác minh, đo tiếp DNS, routing, TCP, TLS và HTTP từ nguồn bị lỗi trước khi kết luận sửa xong.

## 10. Bài tập thực hành và đáp án định hướng

### Bài A — MAC đang ở uplink

**Đề bài:** Gateway VLAN 120 thấy `192.0.2.45 → 02:11:22:33:44:55`. Trên `SW-DIST-01`, FDB VLAN 120 báo MAC trên `Po12`. Một đồng nghiệp nói: “Po12 là vị trí laptop”.

**Câu hỏi:** Kết luận nào hợp lệ và bước tiếp theo là gì?

**Đáp án định hướng:** Kết luận hợp lệ là switch phân phối đang học MAC qua port-channel `Po12` tại thời điểm tra. Đây thường là đường tới thiết bị mạng phía sau, không phải vị trí laptop. Dùng topology/LLDP để xác định peer, tra FDB đúng VLAN trên switch tiếp theo, tiếp tục tới cổng gần endpoint rồi đối chiếu patch panel.

### Bài B — Không có MAC trong bảng

**Đề bài:** MAC không thấy trên switch access, mặc dù endpoint báo vẫn có IP. Bạn định xóa toàn bộ MAC address table và reboot switch.

**Câu hỏi:** Nêu ít nhất bốn kiểm tra ít tác động hơn.

**Đáp án định hướng:** Xác nhận IP/MAC đúng interface và còn hiện tại; kiểm tra VLAN và switch đang xem; xác định host còn phát frame trên liên kết không; xem FDB dynamic/static/remote, aging và port status; đối chiếu ARP/ND tại đúng gateway, LLDP/topology và port-security. Nếu được phép, phát một lượng rất nhỏ lưu lượng từ endpoint để quan sát MAC được học lại. Không xóa bảng hoặc reboot chỉ để thử.

### Bài C — Một port có nhiều MAC

**Đề bài:** `SW-ACCESS-03 Gi1/0/18` học bốn MAC trong VLAN 120, trong đó có MAC laptop. Có phải ba máy lạ đang dùng cổng trái phép?

**Đáp án định hướng:** Chưa thể kết luận. Kiểm tra cổng là uplink, phone pass-through, AP, mini-switch hay hypervisor; tra LLDP, port mode, thông tin tài sản và chính sách xác thực. Nếu bất thường theo thiết kế, chuyển đội quản trị LAN/security kèm bằng chứng thay vì tự shutdown port.

### Bài D — Hai switch báo MAC move liên tục

**Đề bài:** Một MAC chuyển giữa hai uplink nhiều lần mỗi phút, đồng thời LAN có hiện tượng mất gói. Có phải đã chắc chắn xảy ra loop L2?

**Đáp án định hướng:** Đây là dấu hiệu đáng điều tra nhưng chưa phải chứng minh loop. Thu MAC move log có VLAN, thời điểm, peer port, trạng thái STP/LACP/MLAG và topology; kiểm tra sự kiện di chuyển client, EVPN mobility hoặc duplicate MAC. Nếu ảnh hưởng LAN lan rộng, kích hoạt điều phối sự cố và kiểm soát thay đổi theo quy trình.

### Bài E — IP và MAC trong ARP không giống nhãn laptop

**Đề bài:** Laptop có nhãn NIC factory MAC `00:aa:bb:cc:dd:ee`, nhưng controller Wi-Fi ghi client MAC `02:11:22:33:44:55`. Bạn có thể khẳng định controller thấy thiết bị khác không?

**Đáp án định hướng:** Chưa. Wi-Fi client có thể dùng private/randomized MAC theo SSID. Xác minh MAC hiện hoạt trên Wi-Fi interface, SSID/BSSID, controller association và thời điểm; không lấy MAC in trên nhãn làm định danh duy nhất của phiên kết nối.

## Ghi nhớ

**Bảng MAC chỉ cho biết switch học một MAC theo VLAN ở cổng nào, tại thời điểm nào.** Để tìm vị trí thật, cần ghép đúng IP/MAC, lần theo đường L2 qua uplink/peer, xác nhận cổng gần endpoint rồi đối chiếu hồ sơ cáp và thiết bị thực. MAC không phải bằng chứng duy nhất về danh tính, và cổng trong FDB không tự động là ổ mạng của người dùng. Khi dữ liệu chưa khớp, ghi rõ phần đã xác minh và tiếp tục đo ở điểm thích hợp thay vì sửa VLAN, reset bảng MAC hoặc ngắt cổng theo phỏng đoán.
