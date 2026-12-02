# Khung Ethernet, địa chỉ MAC và chuyển tiếp trong mạng cục bộ

Khi một máy tính gửi dữ liệu tới máy khác trong cùng mạng cục bộ (LAN), dữ liệu IP được đóng gói trong một **khung Ethernet**. Card mạng gửi khung lên đường truyền; switch đọc địa chỉ MAC để chuyển khung tới cổng phù hợp. Cơ chế này diễn ra bên dưới các thao tác quen thuộc như mở trang web, truyền tệp hoặc gọi API.

Bài học thuộc chương **Ethernet và IP** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Kiến thức về Ethernet nối biểu diễn dữ liệu, bộ điều khiển thiết bị, hệ điều hành và mạng máy tính: NIC xử lý khung, driver quản lý hàng đợi gửi/nhận, còn hệ điều hành và giao thức IP quyết định dữ liệu cần đi đâu. Trong hệ phân tán, hiểu ranh giới giữa địa chỉ MAC, địa chỉ IP và chuyển tiếp qua switch/router giúp tìm lỗi kết nối, phân tích độ trễ và thiết kế mạng đáng tin cậy.

Sau bài này, bạn có thể:

- Mô tả cấu trúc cơ bản của khung Ethernet và vai trò của từng trường.
- Đọc địa chỉ MAC, phân biệt unicast, multicast và broadcast.
- Giải thích cách switch học bảng MAC và chuyển tiếp hoặc flood khung trong một VLAN.
- Mô tả vai trò của ARP trong IPv4 và Neighbor Discovery trong IPv6.
- Phân biệt chuyển tiếp ở lớp liên kết với định tuyến IP, đồng thời giải thích cách VLAN giới hạn miền quảng bá.
- Dùng một số công cụ quan sát trên Linux để kiểm tra giao diện, neighbor và bảng chuyển tiếp.

## 1. Ethernet trong mạng cục bộ

**Ethernet** là họ công nghệ mạng LAN có dây được chuẩn hóa chủ yếu trong IEEE 802.3. Ethernet quy định cách thiết bị tạo và nhận khung, cách nhận diện địa chỉ lớp liên kết và nhiều đặc tính của lớp vật lý như tốc độ, tín hiệu và môi trường truyền. Bài học này tập trung vào **Ethernet frame**, **địa chỉ MAC** và cách bridge/switch chuyển khung.

Trong mô hình phân lớp thường dùng:

- **Lớp liên kết dữ liệu (Data Link, lớp 2):** Ethernet đóng gói dữ liệu thành frame, dùng địa chỉ MAC để chuyển trong một liên kết hoặc miền LAN.
- **Lớp mạng (Network, lớp 3):** IP đánh địa chỉ logic và định tuyến gói giữa các mạng khác nhau.
- **Lớp vật lý (Physical, lớp 1):** truyền bit qua cáp đồng, cáp quang hoặc môi trường vật lý tương ứng.

Một **NIC** (*network interface controller/card*) là giao diện mạng của máy. NIC có địa chỉ MAC được cấu hình hoặc gán cho giao diện, nhận khung từ môi trường và chuyển dữ liệu tới hệ thống. **Switch Ethernet** là thiết bị bridge nhiều cổng: nó đọc địa chỉ MAC nguồn/đích và chuyển khung ở lớp 2. **Router** xử lý gói IP ở lớp 3 để chuyển tiếp giữa các mạng.

```text
Ứng dụng
   |
TCP / UDP
   |
IP packet                       Lớp 3
   |
Ethernet frame                  Lớp 2
   |
NIC  ---- cáp / môi trường ---- Switch
                                  |
                            NIC của máy khác
```

Sơ đồ minh họa hai máy trong cùng LAN. Trong một đường đi thực tế, switch có thể nối nhiều switch khác, access point hoặc router; mỗi liên kết Ethernet mang các frame tương ứng. Một frame Ethernet thông thường chỉ có ý nghĩa trên liên kết/miền lớp 2 nơi nó được chuyển tiếp. Router sẽ tháo khung nhận vào và tạo khung lớp liên kết mới cho chặng kế tiếp.

### 1.1. Frame, packet và segment là các đơn vị ở những lớp khác nhau

Tên gọi phụ thuộc lớp giao thức:

| Lớp | Đơn vị dữ liệu thường gọi | Ví dụ |
| --- | --- | --- |
| Ứng dụng | Message / dữ liệu ứng dụng | Yêu cầu HTTP |
| Giao vận | TCP segment hoặc UDP datagram | Dữ liệu TCP/UDP |
| Mạng | IP packet / IP datagram | Gói IPv4 hoặc IPv6 |
| Liên kết | Ethernet frame | Khung mang IP hoặc ARP |
| Vật lý | Bit / tín hiệu | Các bit được mã hóa trên đường truyền |

Một Ethernet frame có thể mang gói IPv4, IPv6, ARP hoặc giao thức khác. **Không phải mọi frame Ethernet đều chứa IP**: ARP là ví dụ phổ biến về dữ liệu lớp liên kết được mang trực tiếp trong frame Ethernet.

## 2. Cấu trúc khung Ethernet

Ethernet II là định dạng khung phổ biến trong các mạng IP hiện nay. Nếu không có thẻ VLAN, phần header Ethernet II cơ bản dài **14 byte**: địa chỉ MAC đích 6 byte, địa chỉ MAC nguồn 6 byte và trường EtherType 2 byte. Phía sau là payload và FCS.

```text
Trên đường truyền:

Preamble 7 B | SFD 1 B | Destination 6 B | Source 6 B
            | EtherType 2 B | Payload + padding | FCS 4 B

Phần Ethernet frame được tính kích thước:
Destination ... FCS
```

Preamble và SFD giúp bên nhận đồng bộ và nhận biết điểm bắt đầu khung. Chúng đứng trước phần frame được tính kích thước phổ biến trong tài liệu Ethernet. **Interpacket gap** (khoảng cách giữa hai lần truyền) tương đương 96 thời gian bit theo quy định Ethernet, cũng không phải một trường payload của frame.

### 2.1. Các trường quan trọng

| Trường | Kích thước cơ bản | Ý nghĩa |
| --- | ---: | --- |
| Preamble | 7 B | Chuỗi đồng bộ trước khung |
| Start Frame Delimiter (SFD) | 1 B | Đánh dấu điểm bắt đầu frame |
| Destination MAC | 6 B | Giao diện đích ở lớp liên kết |
| Source MAC | 6 B | Giao diện nguồn ở lớp liên kết |
| EtherType / Length | 2 B | Xác định giao thức payload hoặc độ dài theo định dạng |
| Payload + padding | Thường 46–1.500 B trong Ethernet chuẩn với MTU thông dụng | Dữ liệu lớp trên và byte đệm nếu cần |
| Frame Check Sequence (FCS) | 4 B | CRC-32 để phát hiện lỗi truyền khung |

Preamble và SFD được liệt kê để mô tả những gì xuất hiện trên đường truyền; khi nói “kích thước frame Ethernet” thông thường, phép tính bắt đầu từ Destination MAC và kết thúc ở FCS.

### 2.2. Kích thước tối thiểu và tối đa

Với Ethernet chuẩn, không tính preamble/SFD và interpacket gap:

- **Frame tối thiểu:** 64 byte, gồm header 14 byte, payload/padding tối thiểu 46 byte và FCS 4 byte.
- **Frame tối đa thông dụng:** 1.518 byte, gồm header 14 byte, payload tối đa 1.500 byte và FCS 4 byte.

Nếu payload thực tế ngắn hơn 46 byte, NIC thêm **padding** để đạt kích thước tối thiểu. Switch/receiver không coi padding là dữ liệu ứng dụng; độ dài payload thực được xác định theo giao thức bên trong.

Giá trị 1.500 byte thường gắn với **MTU Ethernet mặc định** (Maximum Transmission Unit — kích thước payload lớp liên kết tối đa mà giao diện nhận theo cấu hình phổ biến). Mạng có thể hỗ trợ **jumbo frame** lớn hơn nếu các thiết bị trên đường đi được cấu hình tương thích. Không nên giả định mọi switch, NIC và đường truyền đều hỗ trợ cùng một MTU lớn.

Nếu có một thẻ VLAN 802.1Q, frame thông dụng tăng thêm 4 byte, thường tối đa 1.522 byte theo cách tính gồm FCS. Preamble/SFD và interpacket gap vẫn không được tính vào các con số frame trên.

### 2.3. EtherType: payload là giao thức nào?

Trong Ethernet II, trường EtherType cho biết loại giao thức được mang trong payload. Một số giá trị thường gặp:

| EtherType | Giao thức |
| --- | --- |
| `0x0800` | IPv4 |
| `0x0806` | ARP |
| `0x86DD` | IPv6 |
| `0x8100` | Thẻ VLAN IEEE 802.1Q (TPID thông dụng) |

Ethernet IEEE 802.3 cũng có cách diễn giải trường 2 byte này như **Length** trong một số định dạng; dữ liệu có thể được phân loại tiếp bằng LLC/SNAP. Ethernet II dùng EtherType là dạng thường gặp khi mang IP. Trong thực tế, giá trị trường và định dạng cần được đọc theo chuẩn hoặc loại frame cụ thể.

### 2.4. FCS và phát hiện lỗi

FCS chứa kết quả **CRC-32** tính trên phần frame được quy định. Bên nhận tính lại và so sánh để phát hiện một số lỗi bit xảy ra trong quá trình truyền. Nếu FCS không hợp lệ, frame thường bị loại bỏ ở lớp liên kết.

CRC phát hiện lỗi truyền ngẫu nhiên rất hiệu quả nhưng **không phải mã xác thực hay cơ chế bảo mật**. Nó không chứng minh frame đến từ một thiết bị đáng tin cậy và không chống được việc kẻ tấn công cố ý sửa nội dung rồi tính lại CRC. Một số NIC kiểm tra và loại FCS lỗi trong phần cứng; vì thế gói bắt bằng công cụ trên máy chủ có thể không hiển thị bốn byte FCS.

## 3. Địa chỉ MAC

**MAC address** (*Media Access Control address*) là địa chỉ lớp liên kết được dùng để nhận diện giao diện trong mạng Ethernet. Địa chỉ Ethernet thông dụng dài **48 bit (6 byte)** và thường viết thành sáu cặp chữ số thập lục phân, ví dụ:

`02:1A:2B:3C:4D:5E`

Mỗi cặp biểu diễn một byte. Địa chỉ trong ví dụ có byte đầu `02`; đây là địa chỉ unicast được quản trị cục bộ (locally administered) theo các bit quy ước.

### 3.1. Cấu trúc và các bit ý nghĩa

Địa chỉ MAC 48 bit thường được mô tả theo hai phần:

- **OUI / phần định danh tổ chức:** một phần của địa chỉ được cấp theo cơ chế quản lý địa chỉ toàn cục; các cách cấp phát hiện đại có thể dùng kích thước khối khác nhau.
- **Phần còn lại:** được tổ chức cấp phát để tạo địa chỉ giao diện duy nhất trong phạm vi khối được cấp.

Hai bit thấp nhất của **octet đầu tiên** có ý nghĩa đặc biệt:

| Bit | Tên | Giá trị 0 | Giá trị 1 |
| --- | --- | --- | --- |
| Bit 0 (LSB) | I/G — Individual/Group | Địa chỉ individual (unicast) | Địa chỉ group (multicast) |
| Bit 1 | U/L — Universal/Local | Được quản lý toàn cục | Được quản lý cục bộ |

Ví dụ:

- `00:11:22:33:44:55`: octet đầu `00`, bit I/G = 0 và U/L = 0, dạng unicast quản lý toàn cục.
- `02:11:22:33:44:55`: octet đầu `02`, bit I/G = 0 và U/L = 1, dạng unicast quản lý cục bộ.
- `01:00:5E:00:00:01`: octet đầu `01`, bit I/G = 1, là địa chỉ group dùng trong ánh xạ multicast IPv4 lên Ethernet.
- `FF:FF:FF:FF:FF:FF`: địa chỉ broadcast Ethernet.

Không nên suy ra nhà sản xuất hoặc danh tính thiết bị chỉ từ một chuỗi MAC. Địa chỉ có thể được cấu hình thủ công, thay đổi theo phần mềm hoặc được ngẫu nhiên hóa (ví dụ để bảo vệ quyền riêng tư khi thiết bị Wi-Fi kết nối mạng). Bit U/L cho biết cách quản lý địa chỉ, không phải mức độ tin cậy.

### 3.2. Unicast, multicast và broadcast

**Unicast** gửi frame tới một địa chỉ MAC đích cá thể. **Multicast** gửi tới một nhóm giao diện quan tâm. **Broadcast** gửi tới mọi giao diện trong miền broadcast Ethernet/VLAN tương ứng.

| Kiểu | Ví dụ địa chỉ | Phạm vi/ý nghĩa |
| --- | --- | --- |
| Unicast | `02:1A:2B:3C:4D:5E` | Một giao diện đích |
| Multicast | `01:00:5E:...` | Nhóm giao diện; ánh xạ multicast IPv4 trong một dải |
| Broadcast | `FF:FF:FF:FF:FF:FF` | Mọi giao diện trong miền lớp 2 nhận broadcast |

Switch thường chuyển multicast dựa trên cơ chế multicast snooping hoặc cấu hình; nếu không có thông tin nhóm phù hợp, một số loại multicast có thể được flood trong VLAN. Broadcast được flood tới các cổng thích hợp trong cùng VLAN, ngoại trừ cổng nhận vào.

### 3.3. Địa chỉ MAC có phạm vi theo chặng

MAC address phục vụ chuyển frame trong mạng lớp 2 hiện tại. Khi gói IP đi qua router, router nhận frame ở liên kết vào, xử lý gói IP rồi đóng gói nó trong một frame mới cho liên kết ra. Vì vậy, **MAC nguồn và MAC đích thường thay đổi ở mỗi chặng Ethernet được định tuyến**, trong khi địa chỉ IP nguồn/đích của gói có thể được giữ nguyên từ đầu tới cuối (trừ các cơ chế như NAT hoặc proxy).

Địa chỉ MAC không phải địa chỉ IP và không thay thế định tuyến. Nó trả lời “giao diện nào nhận frame trên liên kết này?”, còn IP trả lời “đích logic ở mạng nào?”.

## 4. Switch học địa chỉ MAC và chuyển tiếp frame

Một Ethernet switch hoạt động như một **bridge nhiều cổng**. Nó duy trì bảng chuyển tiếp, thường gọi là **MAC address table**, **forwarding database (FDB)** hoặc bảng CAM. Mỗi mục thường gắn địa chỉ MAC với cổng và VLAN tương ứng.

### 4.1. Quy trình học địa chỉ (MAC learning)

Khi một frame đi vào cổng switch:

1. Switch đọc **địa chỉ MAC nguồn** và VLAN của frame.
2. Switch ghi nhận rằng địa chỉ nguồn này có thể được tiếp cận qua cổng nhận vào trong VLAN đó.
3. Nếu địa chỉ đã tồn tại ở cổng khác, switch cập nhật hoặc xử lý theo cơ chế chống dao động địa chỉ (MAC move/flapping).
4. Switch tra cứu **MAC đích** trong bảng chuyển tiếp của VLAN.
5. Tùy kết quả, switch chuyển tiếp, flood hoặc lọc frame.

Điểm quan trọng: switch học từ **MAC nguồn** của frame nhận được, chứ không cần đợi máy đích gửi dữ liệu trước. Các mục động thường hết hạn sau một khoảng thời gian không hoạt động (*aging time*) để bảng phản ánh topology hiện tại.

### 4.2. Quy tắc chuyển tiếp cơ bản

| Kết quả tra cứu MAC đích | Hành vi phổ biến |
| --- | --- |
| Đã biết, nằm trên cổng khác cổng vào | Chuyển frame ra cổng đã học, theo VLAN tương ứng |
| Đã biết, nằm ngay cổng vào | Lọc frame, không gửi ngược lại cùng cổng |
| Chưa biết (unknown unicast) | Flood ra các cổng phù hợp khác trong cùng VLAN |
| Broadcast | Flood ra các cổng phù hợp khác trong cùng VLAN |
| Multicast | Theo trạng thái nhóm/cấu hình; có thể flood nếu chưa có thông tin lọc |

Flood không có nghĩa switch phát frame ra mọi cổng vật lý của toàn bộ thiết bị. VLAN, trạng thái cổng, chính sách bảo mật và cơ chế lọc xác định tập cổng được phép nhận. Cổng vào thường không nhận lại bản sao frame vừa đi vào.

### 4.3. Ví dụ bảng MAC

Giả sử một switch có bốn cổng trong VLAN 10:

| VLAN | MAC address | Cổng |
| ---: | --- | --- |
| 10 | `02:00:00:00:00:0A` | Gi1/0/1 |
| 10 | `02:00:00:00:00:0B` | Gi1/0/2 |
| 10 | `02:00:00:00:00:0C` | Gi1/0/3 |

Máy A ở cổng 1 gửi frame unicast tới máy B ở cổng 2. Switch học MAC nguồn của A ở cổng 1, tra MAC đích của B và gửi frame ra cổng 2. Máy C ở cổng 3 không cần nhận bản sao frame này.

Nếu switch chưa biết MAC đích của B, nó flood frame trong VLAN 10 ra các cổng VLAN 10 phù hợp (ví dụ cổng 2 và 3), trừ cổng vào. Khi B trả lời, switch học MAC nguồn của B ở cổng 2; những frame sau tới B có thể được chuyển tiếp trực tiếp.

```mermaid
flowchart LR
    A["Máy A<br/>MAC A"] -->|Frame đích B| S["Switch<br/>FDB: A → cổng 1<br/>B → cổng 2"]
    S -->|Chỉ chuyển ra cổng 2| B["Máy B<br/>MAC B"]
    S -.->|Không gửi bản sao unicast đã biết| C["Máy C<br/>MAC C"]
```

Sơ đồ giả định switch đã học MAC B. Với unknown unicast, switch sẽ flood ra các cổng phù hợp khác trong VLAN.

### 4.4. Vì sao cần chống vòng lặp lớp 2?

Nếu các switch được nối thành vòng lặp mà không có cơ chế kiểm soát, frame broadcast/unknown unicast có thể quay vòng, nhân bản liên tục và làm bảng MAC dao động giữa các cổng. Ethernet frame cơ bản không có TTL giống gói IP để tự giảm số lần chuyển tiếp. Hậu quả có thể là **broadcast storm**, mất ổn định bảng MAC và nghẽn mạng.

Các mạng bridge thường dùng **Spanning Tree Protocol (STP)** hoặc biến thể như RSTP để phát hiện topology và chặn một số đường dư thừa ở trạng thái forwarding, giữ topology lớp 2 không tạo vòng lặp. Link aggregation và các kiến trúc fabric có cơ chế riêng; cấu hình phải phù hợp thiết bị và thiết kế mạng.

## 5. ARP và Neighbor Discovery: tìm MAC cho địa chỉ IP kế tiếp

Ứng dụng thường biết địa chỉ IP đích, nhưng Ethernet cần MAC đích để gửi frame. Hệ thống phải tìm địa chỉ lớp liên kết tương ứng với **next hop** (chặng kế tiếp).

### 5.1. ARP trong IPv4

**Address Resolution Protocol (ARP)** ánh xạ địa chỉ IPv4 sang địa chỉ MAC trên liên kết cục bộ. Nếu máy A muốn gửi IPv4 tới máy B trong cùng subnet mà chưa có ánh xạ, A thường:

1. Kiểm tra bảng neighbor/ARP cache để xem đã biết MAC của B chưa.
2. Nếu chưa biết, gửi ARP Request dưới dạng Ethernet broadcast tới `FF:FF:FF:FF:FF:FF`, hỏi “ai có IPv4 này?”.
3. Máy có địa chỉ IPv4 được hỏi gửi ARP Reply, thường unicast về MAC của A, cho biết địa chỉ MAC của mình.
4. A lưu ánh xạ trong cache trong một khoảng thời gian và gửi frame Ethernet unicast tới MAC của B.

```mermaid
sequenceDiagram
    participant A as Máy A
    participant S as Switch
    participant B as Máy B
    A->>S: Ethernet broadcast: ARP Request (Who has IP B?)
    S->>B: Flood trong VLAN
    B-->>S: ARP Reply: IP B is at MAC B
    S-->>A: Frame unicast tới MAC A
    A->>S: Frame IP: MAC đích B
    S->>B: Chuyển tiếp theo bảng MAC
```

ARP chỉ hoạt động trong miền liên kết phù hợp. Router không chuyển tiếp ARP broadcast như một gói IP thông thường. Nếu B ở mạng khác, A cần tìm MAC của **default gateway**, không hỏi MAC của máy B ở xa.

### 5.2. Cùng subnet và khác subnet

Giả sử:

| Thiết bị | IPv4 | MAC |
| --- | --- | --- |
| Máy A | `192.168.10.10/24` | `02:00:00:00:00:0A` |
| Máy B | `192.168.10.20/24` | `02:00:00:00:00:0B` |
| Gateway | `192.168.10.1/24` | `02:00:00:00:00:01` |

**A gửi tới B cùng subnet:** A xác định IP B nằm trong subnet cục bộ, tìm MAC B qua ARP, rồi gửi frame có MAC nguồn A và MAC đích B. Payload là gói IP có địa chỉ nguồn `192.168.10.10` và đích `192.168.10.20`.

**A gửi tới máy ở mạng khác**, ví dụ `203.0.113.25`: A so subnet, xác định đích không nằm trực tiếp trên liên kết. A tra route để chọn gateway `192.168.10.1`, tìm MAC gateway qua ARP, rồi gửi frame có MAC đích là MAC gateway. Gói IP bên trong vẫn có địa chỉ đích `203.0.113.25`.

```text
Đích IP cùng LAN:
  Ethernet: MAC A  → MAC B
  IP:       IP A   → IP B

Đích IP ở mạng xa:
  Ethernet: MAC A  → MAC Gateway
  IP:       IP A   → IP ở xa
```

Đây là một phân biệt cốt lõi: **địa chỉ MAC đích là next hop trên liên kết hiện tại**, còn địa chỉ IP đích thường là host cuối cùng mà ứng dụng muốn liên lạc.

### 5.3. IPv6 dùng Neighbor Discovery, không dùng ARP

IPv6 không dùng ARP. **Neighbor Discovery Protocol (NDP)** là một phần của ICMPv6, dùng Neighbor Solicitation và Neighbor Advertisement để tìm địa chỉ lớp liên kết của neighbor, kiểm tra khả năng tiếp cận và hỗ trợ các chức năng như Router Advertisement.

Neighbor Solicitation thường dùng địa chỉ multicast IPv6 solicited-node tương ứng và ánh xạ tới địa chỉ multicast Ethernet, thay vì phát broadcast Ethernet tới mọi thiết bị. NDP có nhiều chức năng hơn ánh xạ IPv4–MAC; không nên gọi nó là “ARP của IPv6” mà bỏ qua các vai trò khác.

### 5.4. Bảng neighbor và thời hạn cache

Hệ điều hành giữ các ánh xạ IP–MAC trong **neighbor cache**. Mục có thể chuyển qua trạng thái reachable, stale, delay, probe hoặc failed tùy ngăn xếp và hệ điều hành. Khi một mục hết hạn hoặc cần xác minh, hệ thống có thể phát yêu cầu phân giải lại.

ARP/ND giúp tránh phát broadcast/solicitation cho mọi gói tin. Tuy nhiên, thông tin cache cũ, cấu hình sai hoặc thiết bị thay MAC có thể khiến lưu lượng đi sai hướng cho tới khi neighbor được cập nhật.

## 6. VLAN: chia nhỏ miền lớp 2

**Virtual LAN (VLAN)** cho phép chia một hạ tầng switch vật lý thành nhiều miền lớp 2 logic. Các thiết bị thuộc VLAN khác nhau thường không nhận broadcast của nhau và không thể trao đổi frame lớp 2 trực tiếp nếu không có một cơ chế kết nối lớp 3 hoặc bridge được cấu hình rõ ràng.

Ví dụ:

| VLAN | Mục đích | Subnet ví dụ |
| ---: | --- | --- |
| 10 | Nhân viên | `192.168.10.0/24` |
| 20 | Máy chủ | `192.168.20.0/24` |
| 30 | Khách | `192.168.30.0/24` |

Các VLAN có thể cùng đi qua một switch vật lý nhưng có bảng chuyển tiếp và miền broadcast logic tách biệt. Để VLAN 10 liên lạc với VLAN 20, thường cần **router hoặc switch lớp 3** định tuyến giữa các subnet; chính sách firewall/ACL có thể giới hạn luồng được phép.

### 6.1. Access port và trunk port

- **Access port:** thường được cấu hình thuộc một VLAN; frame từ thiết bị đầu cuối thường được gửi/nhận không gắn thẻ 802.1Q trên cổng này.
- **Trunk port:** mang lưu lượng của nhiều VLAN giữa các switch, switch và router hoặc switch và máy chủ; frame thường mang thẻ VLAN 802.1Q để nhận diện VLAN.

Đây là cách dùng phổ biến; một số nền tảng có cấu hình native VLAN hoặc giao thức trunk riêng. Không nên mặc định mọi trunk đều mang mọi VLAN: danh sách VLAN được phép, VLAN native và chính sách tagging phụ thuộc cấu hình.

### 6.2. Thẻ 802.1Q

Thẻ IEEE 802.1Q dài **4 byte**, được chèn sau MAC nguồn và trước trường EtherType ban đầu:

```text
Destination MAC | Source MAC | 802.1Q tag | EtherType | Payload | FCS
     6 B        |    6 B     |    4 B     |   2 B     |   ...   | 4 B
```

Thẻ gồm TPID (thường `0x8100`) và TCI (Tag Control Information). TCI có các trường:

| Thành phần | Số bit | Ý nghĩa |
| --- | ---: | --- |
| PCP | 3 | Priority Code Point, hỗ trợ phân loại ưu tiên dịch vụ |
| DEI | 1 | Drop Eligible Indicator, chỉ báo khả năng bị loại khi nghẽn |
| VID | 12 | VLAN Identifier |

VLAN ID 1–4094 là các giá trị VLAN thông thường có thể gán; VID 0 được dùng cho frame chỉ mang thông tin ưu tiên (priority-tagged), còn 4095 được dành riêng. Quy tắc cấu hình và cách xử lý VLAN 1 phụ thuộc nền tảng; không nên giả định VLAN 1 luôn là VLAN native hoặc luôn an toàn.

VLAN giúp chia miền broadcast và tổ chức mạng, nhưng **không tự thay thế firewall hay xác thực**. Cấu hình trunk/access sai, native VLAN không nhất quán hoặc cho phép VLAN không cần thiết có thể tạo đường truy cập ngoài dự kiến.

## 7. Hub, switch và miền va chạm

**Hub Ethernet** là thiết bị lớp vật lý: tín hiệu nhận ở một cổng được lặp ra các cổng khác, các máy cùng chia sẻ môi trường truyền. **Switch** là bridge lớp 2: nó nhận frame, học địa chỉ MAC và chuyển tiếp theo bảng.

| Đặc điểm | Hub | Switch |
| --- | --- | --- |
| Lớp hoạt động chính | Lớp 1 | Lớp 2 (switch lớp 3 còn có chức năng định tuyến) |
| Quyết định chuyển tiếp | Lặp tín hiệu | Dựa vào MAC/VLAN và bảng chuyển tiếp |
| Collision domain | Các cổng cùng môi trường chia sẻ | Mỗi cổng Ethernet point-to-point là một collision domain riêng trong mô hình Ethernet truyền thống |
| Full duplex | Không | Phổ biến trên liên kết hiện đại |
| Hiệu năng và cách ly lưu lượng | Không lọc frame theo MAC | Chỉ gửi unicast đã biết tới cổng đích; broadcast/flood theo VLAN |

**CSMA/CD** (Carrier Sense Multiple Access with Collision Detection) là cơ chế truy nhập và phát hiện va chạm của Ethernet half-duplex dùng môi trường chia sẻ. Ethernet switched full-duplex hiện đại không dùng CSMA/CD cho truyền dữ liệu bình thường vì hai đầu có đường gửi/nhận riêng. Nếu một liên kết hiện đại bị ép sai chế độ duplex, lỗi cấu hình có thể gây hiệu năng thấp và lỗi truyền.

## 8. Theo dấu một frame trong mạng LAN

Giả sử máy A và B cùng VLAN 10, cùng subnet IPv4. A chưa biết MAC B. Một trình tự điển hình:

1. A xác định IP B thuộc subnet trực tiếp, tra neighbor cache và không tìm thấy ánh xạ.
2. A tạo ARP Request trong Ethernet broadcast. Switch nhận frame, học MAC nguồn A ở cổng vào và flood broadcast trong VLAN 10.
3. B nhận ARP Request và gửi ARP Reply unicast. Switch học MAC nguồn B và chuyển reply tới A nếu đã biết cổng A.
4. A lưu ánh xạ IP B → MAC B, tạo gói IP, đóng trong Ethernet frame có MAC đích B.
5. Switch tra bảng MAC, chuyển frame tới cổng B. NIC B nhận frame, kiểm tra FCS và chuyển payload lên ngăn xếp IP.
6. IP trên B xử lý gói và chuyển dữ liệu tới TCP/UDP hoặc giao thức phù hợp.

```mermaid
sequenceDiagram
    participant A as Host A / NIC A
    participant S as Switch VLAN 10
    participant B as Host B / NIC B
    A->>S: ARP Request, MAC đích FF:FF:FF:FF:FF:FF
    Note over S: Học MAC A tại cổng A
    S->>B: Flood broadcast trong VLAN 10
    B-->>S: ARP Reply unicast tới MAC A
    Note over S: Học MAC B tại cổng B
    S-->>A: Chuyển reply tới cổng A
    A->>S: Ethernet unicast: MAC A → MAC B
    S->>B: Chuyển theo bảng MAC
```

Nếu A gửi tới IP ngoài subnet, bước ARP sẽ tìm MAC của gateway. Sau khi router nhận frame, router tra bảng định tuyến, giảm TTL/Hop Limit theo giao thức IP, cập nhật các trường cần thiết và đóng gói gói IP vào frame của liên kết tiếp theo.

## 9. Quan sát Ethernet trên Linux

Các lệnh sau minh họa cách **quan sát trạng thái** mạng trên Linux. Tên giao diện và quyền truy cập thay đổi theo máy; một số lệnh cần gói công cụ hoặc quyền quản trị.

```bash
# Xem địa chỉ MAC, trạng thái và MTU của giao diện
ip link show

# Xem địa chỉ IP và trạng thái giao diện
ip addr show

# Xem neighbor cache (IPv4/IPv6)
ip neigh show

# Xem bảng chuyển tiếp bridge/FDB trên máy Linux có bridge
bridge fdb show

# Bắt gói và hiển thị header Ethernet
sudo tcpdump -i eth0 -e -nn
```

Giải thích:

- `ip link show` thường hiển thị MAC (`link/ether`), MTU và trạng thái link.
- `ip neigh show` hiển thị ánh xạ neighbor IP–MAC cùng trạng thái cache trên máy.
- `bridge fdb show` hiển thị forwarding database của bridge Linux; nó không phải lệnh truy vấn trực tiếp mọi switch vật lý trên mạng.
- `tcpdump -e` yêu cầu hiển thị header lớp liên kết khi giao diện/capture hỗ trợ. Thay `eth0` bằng tên giao diện thực tế.

Capture trên máy gửi/nhận có thể không giống từng bit trên dây vì NIC và kernel thực hiện offload (ví dụ checksum, segmentation hoặc VLAN). Một số card không đưa FCS tới hệ điều hành. Muốn phân tích chính xác trên đường truyền, có thể cần port mirror/SPAN hoặc network TAP và công cụ bắt gói phù hợp.

## 10. Sự cố thường gặp và cách suy luận

| Triệu chứng | Nguyên nhân có thể | Kiểm tra theo lớp |
| --- | --- | --- |
| Máy cùng subnet không liên lạc được | Sai VLAN, sai subnet/mask, ARP không phản hồi, cổng down | Kiểm tra link/MTU, IP route, `ip neigh`, VLAN và MAC table |
| Máy nhận được ARP nhưng không nhận dữ liệu unicast | Bảng MAC sai/stale, MAC move, cổng bị chặn hoặc NIC lỗi | Xem FDB, trạng thái cổng, log switch và capture hai đầu |
| Broadcast tăng đột biến | Vòng lặp lớp 2, broadcast storm, thiết bị phát bất thường | Kiểm tra STP, topology, counter broadcast và VLAN |
| Một số frame bị mất khi tải lớn | Duplex/negotiation, lỗi vật lý, buffer/queue, MTU không đồng nhất | Xem error/drop counter, tốc độ link, MTU và driver/NIC |
| Chỉ liên lạc được trong VLAN, không qua VLAN khác | Chưa có routing, route/gateway sai, ACL/firewall chặn | Kiểm tra gateway, bảng định tuyến và chính sách lớp 3/4 |
| Gateway MAC thay đổi bất thường | HA gateway, cấu hình thay đổi hoặc ARP spoofing | Đối chiếu thiết kế gateway, neighbor table và log bảo mật |

### 10.1. ARP spoofing và giới hạn tin cậy của MAC

Trong IPv4, ARP không có cơ chế xác thực nguồn gốc mạnh theo mặc định. Một thiết bị độc hại trong cùng miền lớp 2 có thể gửi ARP Reply giả, khiến máy khác lưu ánh xạ IP gateway sang MAC của kẻ tấn công. Đây là cơ sở của một số kiểu **ARP spoofing/poisoning** và tấn công trung gian.

Các biện pháp phòng vệ tùy môi trường có thể gồm:

- DHCP snooping kết hợp Dynamic ARP Inspection trên switch hỗ trợ, với cấu hình trust/untrust chính xác.
- Phân đoạn VLAN và giới hạn thiết bị được phép kết nối.
- Bảo vệ cổng truy cập, kiểm soát danh tính bằng 802.1X khi phù hợp.
- Dùng mã hóa và xác thực ở các lớp cao hơn (TLS, SSH, IPsec tùy nhu cầu); không coi MAC là cơ chế xác thực người dùng.

IPv6 NDP cũng có các rủi ro giả mạo thông điệp neighbor/router advertisement; các cơ chế như RA Guard và SEND có phạm vi áp dụng, yêu cầu triển khai riêng. Không có một cấu hình duy nhất thay thế việc thiết kế ranh giới tin cậy và giám sát mạng.

### 10.2. MTU không khớp

MTU quy định kích thước payload lớp liên kết tối đa mà giao diện chấp nhận theo cấu hình. Nếu một chặng có MTU thấp hơn các chặng khác, gói IP lớn có thể cần phân mảnh (IPv4 trong điều kiện phù hợp), bị loại và phụ thuộc Path MTU Discovery, hoặc gặp lỗi nếu ICMP cần thiết bị chặn. Jumbo frame chỉ hoạt động ổn định khi các thiết bị trên đường đi hỗ trợ kích thước tương ứng.

Ethernet frame có header và FCS ngoài payload IP. Vì thế, **MTU IP 1.500 byte không có nghĩa toàn bộ frame trên dây chỉ dài 1.500 byte**; frame Ethernet chuẩn không VLAN với payload 1.500 byte dài 1.518 byte nếu tính cả FCS.

## 11. Phân biệt MAC, IP và cổng giao vận

Ba loại định danh này thường xuất hiện cùng nhau nhưng có phạm vi và vai trò khác nhau:

| Thuộc tính | MAC address | IP address | TCP/UDP port |
| --- | --- | --- | --- |
| Lớp | Liên kết (L2) | Mạng (L3) | Giao vận (L4) |
| Định danh | Giao diện/đích trên liên kết | Host hoặc giao diện logic trong mạng IP | Endpoint ứng dụng/dịch vụ trên host |
| Phạm vi chuyển tiếp | Liên kết/VLAN hiện tại | Có thể định tuyến qua nhiều mạng | Được xử lý sau khi gói IP tới host |
| Ví dụ | `02:00:00:00:00:0A` | `192.168.10.10` | TCP `443` |
| Thay đổi khi qua router? | Header Ethernet được tạo lại theo chặng | Thường giữ nguyên đầu-cuối, ngoại trừ NAT/proxy hoặc cơ chế khác | Thường giữ nguyên đầu-cuối qua router, trừ proxy/NAT có chỉnh sửa |

Một yêu cầu HTTPS có thể dùng TCP port 443, IP đích của máy chủ và MAC đích của gateway ở chặng đầu nếu máy chủ nằm ngoài LAN. Ba thông tin trả lời ba câu hỏi khác nhau: ứng dụng/dịch vụ nào, đích IP nào, và frame cần tới giao diện next hop nào.

## 12. Những nhầm lẫn phổ biến

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Switch gửi mọi frame tới mọi cổng.” | Unicast đã biết được chuyển tới cổng đích; broadcast/unknown unicast và một số multicast được flood theo VLAN/chính sách. |
| “MAC address là danh tính cố định của máy.” | MAC có thể thay đổi hoặc ngẫu nhiên hóa; nó không phải thông tin xác thực. |
| “Router chuyển nguyên frame Ethernet qua mạng.” | Router xử lý gói lớp 3 và đóng gói lại bằng header lớp liên kết của chặng ra. |
| “ARP tìm MAC của IP bất kỳ trên Internet.” | ARP chỉ phân giải trong liên kết cục bộ; với IP ngoài subnet, host thường tìm MAC của gateway. |
| “Mọi Ethernet frame đều mang IP.” | Frame có thể mang ARP hoặc giao thức khác. |
| “FCS chống giả mạo frame.” | FCS/CRC phát hiện lỗi truyền, không xác thực nguồn gửi hay bảo vệ chống sửa đổi có chủ ý. |
| “VLAN là một subnet.” | VLAN là miền lớp 2; thiết kế thường ghép một VLAN với một subnet, nhưng hai khái niệm không đồng nhất. |
| “MTU 1.500 nghĩa là frame dài tối đa 1.500 byte.” | 1.500 byte thường là payload MTU; frame Ethernet chuẩn không VLAN có thể dài 1.518 byte khi tính FCS. |
| “Ethernet full-duplex hiện đại vẫn chạy CSMA/CD.” | CSMA/CD thuộc Ethernet half-duplex dùng môi trường chia sẻ; switched full-duplex không dùng cơ chế này. |

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Máy A gửi IP tới máy B trong cùng subnet. MAC đích trong frame là MAC của ai?

**Trả lời:** MAC của giao diện B trên liên kết cục bộ. Nếu A chưa biết ánh xạ IP B–MAC B, A dùng ARP trong IPv4 hoặc Neighbor Discovery trong IPv6 để tìm.

**Câu 2.** Máy A gửi tới một máy ở subnet khác. Frame đầu tiên có MAC đích là MAC của máy ở xa hay gateway?

**Trả lời:** Thông thường là MAC của default gateway/next hop trên LAN. Địa chỉ IP đích vẫn là địa chỉ của máy ở xa.

**Câu 3.** Switch chưa học MAC đích của một frame unicast. Nó làm gì?

**Trả lời:** Thực hiện unknown-unicast flooding tới các cổng phù hợp khác trong cùng VLAN, ngoại trừ cổng nhận vào. Khi thấy frame trả lời, switch có thể học MAC nguồn của máy đích.

**Câu 4.** Tại sao một switch cần STP hoặc cơ chế chống loop?

**Trả lời:** Frame Ethernet cơ bản không có TTL. Vòng lặp lớp 2 có thể khiến broadcast và unknown unicast quay vòng, nhân bản và gây broadcast storm, đồng thời làm bảng MAC dao động.

**Câu 5.** Frame Ethernet chuẩn mang payload 1.500 byte có kích thước bao nhiêu khi tính FCS nhưng không tính preamble/SFD?

**Trả lời:** 1.518 byte: 14 byte header + 1.500 byte payload + 4 byte FCS. Nếu có thẻ 802.1Q thì thêm 4 byte.

**Câu 6.** Có thể dùng MAC address để xác minh chắc chắn danh tính một máy không?

**Trả lời:** Không. MAC có thể được thay đổi hoặc giả mạo; cần cơ chế xác thực và bảo vệ ở lớp phù hợp.

## Ghi nhớ

Ethernet chuyển dữ liệu trong LAN bằng **frame**. Header chứa **MAC đích**, **MAC nguồn** và **EtherType/Length**; payload mang IP, ARP hoặc giao thức khác; FCS hỗ trợ phát hiện lỗi truyền. MAC là địa chỉ lớp liên kết 48 bit thông dụng, có các kiểu unicast, multicast và broadcast.

Switch học vị trí MAC nguồn theo cổng/VLAN, tra MAC đích để chuyển tiếp unicast đã biết, lọc frame không cần gửi lại cổng vào và flood broadcast/unknown unicast trong phạm vi VLAN phù hợp. ARP phân giải IPv4 sang MAC trong LAN; IPv6 dùng Neighbor Discovery. Khi đích IP nằm ngoài subnet, host gửi frame tới MAC của gateway, rồi router định tuyến gói IP sang chặng tiếp theo.

Những phân biệt này là nền tảng để học định tuyến IP, DNS, TCP/UDP, bảo mật mạng, ảo hóa mạng và hệ phân tán. Khi xử lý sự cố, hãy xác định rõ đang quan sát **frame Ethernet, gói IP hay kết nối ứng dụng**, và kiểm tra đúng lớp cùng đúng miền VLAN trước khi kết luận.
