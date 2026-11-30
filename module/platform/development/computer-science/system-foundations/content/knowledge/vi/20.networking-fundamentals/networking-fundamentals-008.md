# MTU, phân mảnh và giới hạn kích thước trên đường truyền

Mỗi liên kết mạng chỉ có thể mang một đơn vị dữ liệu tối đa theo giới hạn của công nghệ và cấu hình. Giới hạn này thường được gọi là **Maximum Transmission Unit (MTU)**. Khi một IP packet lớn hơn MTU của một liên kết trên đường đi, packet cần được xử lý phù hợp: IPv4 có thể phân mảnh nếu chính sách cho phép, IPv6 yêu cầu router không phân mảnh packet transit và nguồn phải điều chỉnh kích thước, hoặc tầng vận chuyển/ứng dụng phải gửi dữ liệu thành các đơn vị nhỏ hơn.

MTU không chỉ ảnh hưởng đến throughput. Nếu một packet quá lớn và thông báo lỗi ICMP bị chặn, kết nối có thể rơi vào tình trạng **PMTU black hole**: bắt tay TCP thành công nhưng truyền dữ liệu lớn bị treo hoặc mất. Hiểu MTU, Path MTU Discovery, IPv4/IPv6 fragmentation và TCP MSS giúp chẩn đoán loại lỗi này.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt MTU của liên kết với Path MTU của một đường đi IP.
- Phân biệt kích thước Ethernet frame, IP packet, TCP segment và UDP datagram.
- Tính Path MTU từ các MTU trên từng hop.
- Giải thích cách IPv4 phân mảnh và cách ghép lại tại đích.
- Đọc các trường Identification, DF, MF và Fragment Offset trong IPv4.
- Giải thích vì sao router IPv6 không phân mảnh packet transit.
- Phân biệt ICMP Fragmentation Needed và ICMPv6 Packet Too Big.
- Mô tả PMTUD, PLPMTUD và DPLPMTUD.
- Tính TCP MSS điển hình từ MTU và phân biệt MSS với MTU.
- Phân tích ảnh hưởng của VLAN, PPPoE, VPN và tunnel overhead.
- Dùng ping, tracepath, tcpdump và Wireshark để kiểm tra MTU.
- Nhận diện PMTU black hole và đề xuất cách khắc phục an toàn.

## 1. MTU là gì?

**MTU (Maximum Transmission Unit)** là kích thước tối đa của đơn vị dữ liệu mà một giao thức/liên kết có thể mang trong một lần truyền theo định nghĩa của lớp tương ứng. Trong mạng IP, khi nói “interface MTU 1500”, thông thường ta đang nói IP packet có tổng chiều dài tối đa 1500 byte được đưa qua interface đó.

MTU là giới hạn kích thước, không phải tốc độ truyền. MTU lớn hơn có thể giảm số packet cần thiết cho cùng lượng dữ liệu và giảm một phần overhead theo packet, nhưng cũng làm packet lớn hơn và có thể tăng chi phí khi phải retransmit hoặc xử lý lỗi.

### MTU khác kích thước frame như thế nào?

Trên Ethernet thông thường:

- Ethernet payload có thể mang một IP packet tối đa 1500 byte khi MTU được cấu hình 1500.
- Ethernet header cơ bản dài 14 byte.
- Frame Check Sequence (FCS) dài 4 byte ở cuối frame.
- Preamble và Start Frame Delimiter được truyền ở lớp vật lý, không được tính vào MTU IP.

Vì vậy, Ethernet frame cơ bản mang IP packet 1500 byte có tổng kích thước 1518 byte tính cả header và FCS, chưa tính preamble/inter-frame gap. Một VLAN tag 802.1Q thêm 4 byte vào frame. Thiết bị mạng thường hỗ trợ frame có tag tương ứng, nhưng giới hạn frame tối đa vẫn phải được kiểm tra trên các thiết bị liên quan.

MTU 1500 không có nghĩa Ethernet frame chỉ dài 1500 byte. Nó thường có nghĩa phần payload lớp 3 được mang trong Ethernet frame tối đa 1500 byte.

## 2. Các đơn vị dữ liệu không được nhầm lẫn

Một ứng dụng gửi dữ liệu qua nhiều lớp. Mỗi lớp thêm header riêng:

```text
Ứng dụng:       Application data
Tầng vận chuyển: TCP header + TCP data
Tầng IP:         IP header + TCP segment
Tầng liên kết:   Ethernet header + IP packet + FCS
```

| Thuật ngữ | Lớp | Nội dung |
|---|---|---|
| Ethernet frame | Liên kết dữ liệu | Header Ethernet, payload và FCS |
| IP packet/datagram | Mạng | IP header và payload của IP |
| TCP segment | Vận chuyển | TCP header và dữ liệu TCP |
| UDP datagram | Vận chuyển | UDP header và dữ liệu UDP |
| Application message | Ứng dụng | Đơn vị dữ liệu do giao thức/ứng dụng định nghĩa |

Khi một interface có MTU IP 1500, toàn bộ IP packet (header IP cộng payload) phải nằm trong 1500 byte. TCP header, UDP header và dữ liệu ứng dụng đều nằm bên trong payload của IP packet.

## 3. Link MTU và Path MTU

**Link MTU** là MTU của một liên kết cụ thể. **Path MTU (PMTU)** là MTU nhỏ nhất trên toàn bộ đường đi IP giữa nguồn và đích theo hướng đang xét.

Nếu đường đi có ba liên kết với MTU lần lượt là 1500, 1492 và 9000 byte, thì:

\[
PMTU = \min(1500,1492,9000)=1492\ bytes
\]

Nguồn phải bảo đảm IP packet không vượt quá 1492 byte nếu muốn tránh phân mảnh hoặc packet-too-big trên đường đi đó.

```mermaid
flowchart LR
    S[Host A] -->|MTU 1500| R1[Router 1]
    R1 -->|MTU 1492| R2[Router 2]
    R2 -->|MTU 9000| D[Server B]
    P[Path MTU = 1492] -.-> R2
```

Path MTU có thể khác nhau theo hướng. Đường từ A đến B có thể đi qua liên kết khác đường từ B về A, nên PMTU hai chiều không nhất thiết bằng nhau. PMTU cũng có thể thay đổi khi routing thay đổi hoặc tunnel được bật/tắt.

### Vì sao một packet hợp lệ ở mạng nguồn vẫn có thể quá lớn?

Host có thể gắn vào LAN Ethernet MTU 1500 và tạo packet 1500 byte. Nhưng nếu một router phía sau gửi qua PPPoE MTU 1492 hoặc tunnel có overhead làm giảm MTU hiệu dụng, packet đó có thể không vừa liên kết kế tiếp.

Không thể chỉ kiểm tra MTU của card mạng trên máy nguồn rồi kết luận packet sẽ đi được đến đích.

## 4. MTU của Ethernet, VLAN, PPPoE và jumbo frame

### Ethernet chuẩn

MTU IP Ethernet phổ biến là 1500 byte. Đây là giá trị thường thấy trên LAN và nhiều mạng IP doanh nghiệp.

### VLAN 802.1Q

VLAN tag thêm 4 byte vào Ethernet frame. Nhiều switch/NIC hỗ trợ frame lớn hơn tương ứng để vẫn mang IP packet 1500 byte cộng VLAN tag. Tuy nhiên, không phải mọi thiết bị hoặc đường truyền đều chấp nhận cùng kích thước frame; cần kiểm tra giới hạn frame của toàn bộ đường đi lớp 2.

VLAN tag không tự động có nghĩa phải giảm IP MTU đi 4 byte. Điều quan trọng là thiết bị trung gian có chấp nhận frame mang thêm tag hay không.

### PPPoE

PPPoE và PPP thêm tổng cộng 8 byte overhead so với Ethernet payload thông thường. Nếu Ethernet payload tối đa là 1500 byte và không hỗ trợ frame lớn hơn, IP MTU thường còn 1492 byte:

\[
1500 - 8 = 1492\ bytes
\]

Một số nhà cung cấp hoặc thiết bị hỗ trợ frame lớn hơn (“baby jumbo”) để giữ IP MTU 1500 qua PPPoE. Vì vậy cần kiểm tra cấu hình thực tế thay vì mặc định mọi kết nối PPPoE đều có cùng MTU.

### Jumbo frames

Jumbo frame là frame Ethernet lớn hơn kích thước chuẩn, thường gặp giá trị MTU khoảng 9000 byte trong data center hoặc storage network. “Jumbo 9000” là cấu hình phổ biến chứ không phải một giá trị bắt buộc duy nhất của mọi Ethernet.

Để jumbo hoạt động ổn định, NIC, switch, virtual switch, router và các tunnel trên đường đi phải hỗ trợ kích thước tương ứng. Nếu một hop không hỗ trợ, packet lớn có thể bị drop hoặc phải được xử lý theo cơ chế khác.

## 5. Tunnel làm giảm MTU hiệu dụng

Tunnel đóng gói một packet bên trong packet khác. Header ngoài làm tăng kích thước truyền trên underlay, nên kích thước packet bên trong phải giảm nếu muốn tránh vượt MTU.

Ví dụ VXLAN chạy trên underlay có IP MTU 1500, bỏ qua các extension/option và phần overhead khác:

- Outer IPv4 header: 20 byte.
- UDP header: 8 byte.
- VXLAN header: 8 byte.
- Tổng overhead đóng gói ở lớp IP ngoài: 36 byte.

Do đó inner packet có thể tối đa:

\[
1500 - 20 - 8 - 8 = 1464\ bytes
\]

Nếu outer IPv6 header dài 40 byte:

\[
1500 - 40 - 8 - 8 = 1444\ bytes
\]

Đây là phép tính minh họa cho VXLAN cơ bản; VLAN ngoài, Geneve options, IPsec, GRE, extension header hoặc encapsulation khác có thể tăng overhead. Tunnel MTU phải được tính theo toàn bộ header thực tế.

### Ví dụ IPsec

IPsec có thể thêm ESP header, sequence number, initialization vector/nonce, padding, authentication tag và outer IP header nếu dùng tunnel mode. Overhead phụ thuộc thuật toán, chế độ, NAT traversal và cấu hình. Không nên dùng một số overhead cố định cho mọi IPsec tunnel; hãy lấy thông số thực tế để tính inner MTU.

## 6. Điều gì xảy ra khi packet lớn hơn MTU?

Khi IP packet vượt MTU của link kế tiếp, có một số khả năng:

- IPv4 router có thể phân mảnh packet nếu bit DF không được đặt và chính sách cho phép.
- IPv4 router phải loại packet nếu DF được đặt và gửi ICMP báo cần phân mảnh, nếu có thể gửi thông báo.
- IPv6 router không phân mảnh packet transit; nó loại packet quá lớn và gửi ICMPv6 Packet Too Big.
- Nguồn có thể giảm kích thước packet, phân mảnh IPv6 ở nguồn khi cần, hoặc tầng vận chuyển/ứng dụng chia dữ liệu thành đơn vị nhỏ hơn.
- Nếu thông báo ICMP bị chặn và nguồn không tự điều chỉnh, kết nối có thể gặp PMTU black hole.

Phân mảnh là cách chia một IP packet thành các mảnh nhỏ hơn để đi qua liên kết có MTU thấp hơn. Với TCP, thông thường nên điều chỉnh kích thước segment ngay từ đầu thay vì dựa vào IP fragmentation.

## 7. IPv4 fragmentation

IPv4 có cơ chế fragmentation. Nguồn hoặc router trung gian có thể chia một IP packet thành nhiều fragment nếu cần và nếu bit DF không cấm.

### Các trường IPv4 liên quan

- **Identification:** các fragment của cùng một datagram mang cùng giá trị Identification để đích ghép lại.
- **DF (Don't Fragment):** nếu bằng 1, router không được phân mảnh packet đó.
- **MF (More Fragments):** bằng 1 nếu còn fragment theo sau; fragment cuối có MF = 0.
- **Fragment Offset:** vị trí dữ liệu fragment trong payload ban đầu, tính theo đơn vị 8 byte.
- **Total Length:** tổng chiều dài fragment hiện tại, gồm IPv4 header và dữ liệu fragment.

Mỗi fragment có IPv4 header riêng. Header checksum được tính lại cho header của từng fragment. Các fragment có thể đến đích không theo thứ tự; IP destination host giữ buffer để ghép chúng.

### Ví dụ phân mảnh IPv4

Giả sử một IPv4 datagram có:

- Header IPv4: 20 byte, không có option.
- Payload: 4000 byte.
- Total Length: 4020 byte.
- MTU của link kế tiếp: 1500 byte.

Mỗi fragment cần header 20 byte, nên dữ liệu tối đa trong fragment là 1480 byte. Vì offset tính theo đơn vị 8 byte, dữ liệu của fragment không phải cuối cùng phải là bội số của 8. 1480 đã chia hết cho 8.

| Fragment | Payload byte | Total Length | Fragment Offset | MF |
|---|---:|---:|---:|---:|
| 1 | 1480 | 1500 | 0 | 1 |
| 2 | 1480 | 1500 | 185 | 1 |
| 3 | 1040 | 1060 | 370 | 0 |

Offset của fragment 2 là `1480 / 8 = 185`; fragment 3 bắt đầu ở byte `2960`, nên offset là `2960 / 8 = 370`. Tất cả fragment có cùng Identification và địa chỉ nguồn/đích/protocol tương ứng.

```mermaid
flowchart TD
    ORIG[IPv4 packet: 4020 bytes] --> FRAG[Router phân mảnh theo MTU 1500]
    FRAG --> F1[Fragment 1<br/>1500 bytes<br/>offset 0, MF=1]
    FRAG --> F2[Fragment 2<br/>1500 bytes<br/>offset 185, MF=1]
    FRAG --> F3[Fragment 3<br/>1060 bytes<br/>offset 370, MF=0]
    F1 --> DEST[Đích nhận và reassemble]
    F2 --> DEST
    F3 --> DEST
```

### Ghép fragment tại đích

Router trung gian không ghép lại các fragment. Đích IP cuối cùng thu thập các fragment cùng datagram, sắp theo Fragment Offset và ghép khi đã có đủ dữ liệu. Nếu thiếu một fragment, datagram không thể được tái tạo hoàn chỉnh; buffer reassembly có thể bị loại sau timeout.

Điều này có nghĩa mất một fragment có thể khiến toàn bộ datagram bị loại, dù các fragment còn lại đã đến. Nếu datagram mang TCP segment, TCP có thể phải truyền lại dữ liệu; nếu là UDP, ứng dụng có thể không nhận được datagram hoàn chỉnh.

### DF và ICMP Fragmentation Needed

Nếu IPv4 packet có DF = 1 và router gặp link MTU nhỏ hơn packet, router không được phân mảnh. Router loại packet và thường gửi ICMP Destination Unreachable, Type 3 Code 4 (*Fragmentation Needed and Don't Fragment was Set*). Thông báo có thể mang Next-Hop MTU để nguồn điều chỉnh kích thước.

DF thường được dùng trong Path MTU Discovery cổ điển. Nếu ICMP này bị firewall chặn, nguồn có thể tiếp tục gửi packet quá lớn và không biết phải giảm kích thước.

## 8. IPv6 fragmentation

IPv6 có cách xử lý khác IPv4:

- Router IPv6 **không phân mảnh packet transit**.
- Nếu packet lớn hơn MTU của link ra, router loại packet và gửi ICMPv6 Packet Too Big về nguồn.
- Nguồn có thể giảm kích thước packet hoặc tự tạo các fragment bằng Fragment extension header.
- Đích mới là nơi ghép các fragment IPv6.

IPv6 không có bit DF như IPv4 vì router vốn không được phép fragment packet transit. Fragmentation được thực hiện ở nguồn khi cần.

### Fragment extension header

IPv6 sử dụng Fragment extension header để mô tả fragment:

- Identification: nhận diện các fragment thuộc cùng datagram.
- Fragment Offset: vị trí dữ liệu fragment, theo đơn vị 8 byte.
- M flag: cho biết còn fragment tiếp theo hay không.

Các fragment của một datagram có cùng Identification và được đích ghép lại. Không phải mọi IPv6 packet đều có Fragment header; chỉ packet bị nguồn phân mảnh mới mang header này.

### IPv6 minimum link MTU

IPv6 yêu cầu link có khả năng mang IPv6 packet tối thiểu 1280 byte. Nếu một công nghệ link không thể truyền trực tiếp packet 1280 byte, lớp liên kết phải cung cấp cơ chế fragmentation/reassembly hoặc adaptation phù hợp để IPv6 vẫn thấy MTU link tối thiểu 1280 byte.

MTU 1280 là mức tối thiểu của link IPv6, không có nghĩa mọi Path MTU Internet đều bằng 1280. PMTU thực tế có thể lớn hơn.

### ICMPv6 Packet Too Big

Khi router không thể chuyển packet vì packet lớn hơn link MTU, nó gửi ICMPv6 Type 2 Code 0 (*Packet Too Big*) đến nguồn, kèm MTU của next hop. Nguồn dùng thông tin này để giảm packet size hoặc phân mảnh ở nguồn.

Không nên chặn ICMPv6 Packet Too Big trong firewall. Nếu chặn, IPv6 PMTUD có thể thất bại và gây black hole.

## 9. So sánh IPv4 và IPv6 fragmentation

| Thuộc tính | IPv4 | IPv6 |
|---|---|---|
| Router transit có thể fragment? | Có, nếu DF=0 và chính sách cho phép | Không |
| Nguồn có thể fragment? | Có | Có, bằng Fragment extension header |
| Cấm fragment | DF flag | Router không fragment theo thiết kế IPv6 |
| Thông báo packet quá lớn | ICMP Type 3 Code 4 | ICMPv6 Type 2 Code 0 |
| Offset | Fragment Offset theo đơn vị 8 byte | Fragment Offset theo đơn vị 8 byte |
| Ghép fragment | Đích cuối cùng | Đích cuối cùng |
| MTU link tối thiểu | Không có mức tối thiểu chung tương tự IPv6 | 1280 byte |

IPv6 chuyển trách nhiệm điều chỉnh kích thước về nguồn. Điều này tránh router phải thực hiện fragmentation trên đường transit và khuyến khích PMTUD hoạt động đúng.

## 10. Path MTU Discovery (PMTUD)

**Path MTU Discovery** giúp nguồn tìm kích thước packet tối đa có thể đi qua đường đến đích mà không cần fragmentation ở router.

### PMTUD cổ điển cho IPv4

1. Nguồn gửi packet với DF = 1.
2. Nếu packet vượt MTU của một hop, router loại packet.
3. Router gửi ICMP Fragmentation Needed, có thể kèm MTU của link kế tiếp.
4. Nguồn cập nhật PMTU cho đường đi/đích và gửi packet nhỏ hơn.
5. Quá trình lặp đến khi packet vừa với mọi link.

### PMTUD cho IPv6

1. Nguồn gửi packet theo kích thước đang dùng.
2. Router có link MTU nhỏ hơn loại packet và gửi ICMPv6 Packet Too Big.
3. Nguồn cập nhật PMTU và giảm packet size hoặc phân mảnh ở nguồn.
4. Packet nhỏ hơn tiếp tục đi qua đường.

```mermaid
sequenceDiagram
    participant S as Source
    participant R as Router có MTU nhỏ
    participant D as Destination
    S->>R: Packet lớn hơn next-hop MTU
    R--xD: Không forward packet quá lớn
    R-->>S: ICMP Fragmentation Needed / Packet Too Big
    S->>S: Cập nhật PMTU
    S->>R: Gửi packet nhỏ hơn
    R->>D: Forward thành công
```

PMTU thường được cache theo destination hoặc route/socket. Khi route thay đổi, cache cũ có thể không còn phản ánh đường đi mới; implementation có thể cần cập nhật hoặc hết hạn cache.

## 11. PMTU black hole

**PMTU black hole** xảy ra khi packet lớn bị drop do vượt MTU, nhưng thông báo ICMP Fragmentation Needed hoặc Packet Too Big không đến được nguồn. Nguồn không giảm kích thước và tiếp tục gửi packet quá lớn.

Triệu chứng thường gặp:

- Ping nhỏ thành công nhưng ping lớn thất bại.
- TCP handshake hoàn tất, nhưng truyền file hoặc tải trang có nội dung lớn bị treo.
- Một số ứng dụng hoạt động, một số ứng dụng khác timeout.
- Kết nối qua VPN/PPPoE lỗi trong khi truy cập cùng dịch vụ qua LAN lại bình thường.
- Một chiều truyền hoạt động còn chiều kia gặp lỗi do PMTU bất đối xứng.

### Nguyên nhân phổ biến

- Firewall chặn ICMP Fragmentation Needed hoặc ICMPv6 Packet Too Big.
- Router gửi ICMP nhưng đường quay về nguồn bị lỗi.
- Tunnel overhead làm inner MTU lớn hơn khả năng underlay.
- Interface MTU không đồng nhất giữa host, virtual switch và router.
- Thiết bị trung gian xử lý ICMP hoặc fragment không đúng.

### Cách khắc phục

- Cho phép ICMP cần thiết cho PMTUD qua firewall theo chính sách phù hợp.
- Cấu hình MTU đúng trên tunnel và các interface liên quan.
- Dùng TCP MSS clamping khi cần tương thích với đường hầm hoặc thiết bị không xử lý PMTUD tốt.
- Dùng PLPMTUD/DPLPMTUD ở giao thức hỗ trợ để không phụ thuộc hoàn toàn vào ICMP.
- Kiểm tra packet capture ở hai phía của hop nghi ngờ để tìm điểm packet bị drop.

Không nên chặn toàn bộ ICMP như một biện pháp bảo mật mặc định. Một số loại ICMP cần thiết cho hoạt động bình thường của IP, trong đó có thông báo về MTU.

## 12. Packetization Layer PMTUD (PLPMTUD và DPLPMTUD)

PMTUD cổ điển dựa vào ICMP từ router. Nếu ICMP bị lọc, nguồn có thể không nhận được thông báo cần thiết. **Packetization Layer PMTUD (PLPMTUD)** bổ sung cách dò kích thước packet ở tầng vận chuyển/packetization bằng các probe và phản hồi xác nhận.

Khái quát:

1. Gửi packet/probe có kích thước được chọn.
2. Quan sát xác nhận ở tầng packetization hoặc ứng dụng.
3. Nếu probe được xác nhận, có thể tăng giới hạn kích thước.
4. Nếu probe thất bại, thử lại hoặc giảm kích thước theo thuật toán.
5. Giữ một kích thước an toàn đã xác minh trong khi tiếp tục dò.

**DPLPMTUD** (*Datagram Packetization Layer PMTUD*) áp dụng nguyên lý cho giao thức datagram, chẳng hạn UDP-based transport. Nó hữu ích khi ứng dụng/giao thức có thể nhận biết probe và xác nhận ở tầng của mình.

PLPMTUD không có nghĩa gửi packet lớn tùy ý. Thuật toán cần timeout, probe phân biệt được với mất gói thông thường và giới hạn an toàn. Khi có ICMP Packet Too Big hợp lệ, implementation vẫn có thể dùng thông tin đó như tín hiệu hỗ trợ.

## 13. TCP MSS và quan hệ với MTU

**Maximum Segment Size (MSS)** là lượng dữ liệu TCP tối đa mà một đầu TCP quảng bá có thể nhận trong một segment, không bao gồm TCP header và IP header.

MSS thường được tính từ MTU trừ header IP và TCP cơ bản:

\[
MSS = MTU - IP\ header - TCP\ header
\]

Với MTU 1500 và header cơ bản:

- IPv4: `1500 - 20 - 20 = 1460` byte.
- IPv6: `1500 - 40 - 20 = 1440` byte.

Các con số này giả định không có IP options hoặc TCP options làm giảm chỗ dành cho dữ liệu trong packet cụ thể. TCP timestamps, SACK và các option khác làm TCP header dài hơn; payload thực tế trong một packet có thể nhỏ hơn MSS đã quảng bá.

### MSS được trao đổi khi nào?

MSS option thường được gửi trong TCP SYN. Mỗi đầu quảng bá MSS mà nó có thể nhận. MSS của hai chiều có thể khác nhau. TCP sender sử dụng MSS do peer quảng bá, đồng thời phải tôn trọng PMTU và các giới hạn khác để tạo segment phù hợp.

### MSS clamping

Router/firewall có thể sửa MSS trong TCP SYN để giới hạn kích thước segment, ví dụ giảm MSS khi lưu lượng đi qua PPPoE hoặc VPN. Cách này thường gọi là **MSS clamping**.

MSS clamping có thể giảm lỗi TCP do PMTU, nhưng:

- Chỉ áp dụng cho TCP handshake/segment phù hợp.
- Không sửa kích thước UDP datagram hoặc giao thức không dùng TCP MSS.
- Không thay thế việc cấu hình MTU và cho phép ICMP đúng.
- Có thể làm giảm throughput nếu đặt MSS thấp hơn cần thiết.

## 14. UDP và kích thước datagram

UDP không có cơ chế MSS tương đương TCP. Ứng dụng quyết định kích thước UDP datagram; IP có thể phân mảnh theo quy tắc của phiên bản IP, hoặc packet bị loại nếu vượt MTU và không có cơ chế phù hợp.

Một UDP datagram gồm UDP header 8 byte và payload. Tổng IP packet còn có IP header và có thể có extension header/options.

Ứng dụng UDP nên cân nhắc kích thước datagram phù hợp với PMTU để tránh fragmentation. Nếu một datagram bị phân mảnh và mất một fragment, toàn bộ datagram không thể được ghép lại. Một số giao thức trên UDP như QUIC có cơ chế dò PMTU/packet size riêng và retransmit ở tầng giao thức khi cần.

Không nên giả định mọi UDP application sẽ tự chia một message lớn thành nhiều datagram nhỏ. Việc phân đoạn ở tầng ứng dụng phải được thiết kế và đánh số/ghép lại rõ ràng nếu giao thức cần.

## 15. Tính kích thước packet trong các tình huống phổ biến

### Ví dụ A: TCP trên Ethernet MTU 1500

Với IPv4 không options và TCP header cơ bản:

\[
1500 - 20 - 20 = 1460\ bytes\ TCP\ data
\]

Với IPv6 không extension header và TCP header cơ bản:

\[
1500 - 40 - 20 = 1440\ bytes\ TCP\ data
\]

### Ví dụ B: PPPoE MTU 1492

Với IPv4/TCP cơ bản:

\[
1492 - 20 - 20 = 1452\ bytes\ MSS
\]

Nếu host vẫn gửi segment theo MSS 1460 mà đường đi chỉ mang IP packet tối đa 1492, packet có thể vượt MTU. PMTUD hoặc MSS clamping giúp điều chỉnh.

### Ví dụ C: VXLAN qua underlay IPv4 MTU 1500

Overhead cơ bản là 20 byte outer IPv4 + 8 byte UDP + 8 byte VXLAN = 36 byte. Inner packet tối đa để outer IP packet vừa 1500 byte là:

\[
1500 - 36 = 1464\ bytes
\]

Nếu inner packet là IPv4/TCP cơ bản, MSS inner có thể tối đa khoảng:

\[
1464 - 20 - 20 = 1424\ bytes
\]

Đây là phép tính minh họa; phải cộng mọi header thực tế và kiểm tra outer path MTU.

### Ví dụ D: ICMP ping để kiểm tra MTU 1500

Với IPv4, packet ICMP Echo thường có 20 byte IP header và 8 byte ICMP header. Payload tối đa cho tổng IP packet 1500 byte là:

\[
1500 - 20 - 8 = 1472\ bytes
\]

Với IPv6 không extension header:

\[
1500 - 40 - 8 = 1452\ bytes
\]

Các phép tính cần điều chỉnh nếu có IP options, IPv6 extension headers hoặc encapsulation.

## 16. Ảnh hưởng hiệu năng của fragmentation

Fragmentation giúp một packet đi qua link có MTU nhỏ hơn trong một số trường hợp, nhưng có chi phí:

- Mỗi fragment cần thêm IP header.
- Đích phải giữ buffer và ghép đủ fragment trước khi giao datagram lên tầng trên.
- Mất một fragment làm cả datagram không thể hoàn chỉnh.
- Fragment có thể đến không theo thứ tự và gây tiêu thụ buffer reassembly.
- Firewall/NAT/load balancer có thể xử lý fragment phức tạp hơn vì fragment không đầu có thể không chứa TCP/UDP port.
- Một số thiết bị mạng xử lý fragment chậm hơn fast path hoặc áp chính sách khác nhau.

Với TCP, giảm MSS/segment size phù hợp thường hiệu quả hơn để router phải fragment IP packet. Với UDP, ứng dụng nên chọn datagram size phù hợp PMTU hoặc tự phân đoạn ở tầng ứng dụng.

## 17. Bảo mật và xử lý fragment

Fragmentation có thể tạo thêm bề mặt tấn công:

- Fragment overlap hoặc fragment bất thường có thể bị các hệ điều hành xử lý khác nhau.
- Attacker có thể tạo nhiều fragment chưa đủ để reassemble nhằm tiêu thụ bộ nhớ.
- Fragment không đầu thiếu thông tin transport header, làm firewall khó phân loại.
- Fragment nhỏ có thể né một số bộ lọc đơn giản nếu thiết bị không reassemble hoặc kiểm tra nhất quán.

Hệ thống hiện đại thường xác thực tính hợp lệ của fragment, giới hạn bộ nhớ/time reassembly và áp chính sách rõ ràng. Không nên tùy tiện drop mọi fragment vì có thể phá ứng dụng hợp lệ; chính sách phải dựa trên kiến trúc và yêu cầu giao thức.

## 18. Chẩn đoán MTU trên Linux và Windows

### Xem MTU interface

Linux:

```bash
ip link show dev eth0
ip -br link
```

Windows PowerShell:

```powershell
Get-NetIPInterface | Format-Table InterfaceAlias,AddressFamily,NlMtu,ConnectionState
```

Kiểm tra cả interface vật lý, bridge, VLAN, veth, tunnel và virtual NIC liên quan đến đường đi.

### Kiểm tra Path MTU bằng ping không phân mảnh

Linux IPv4:

```bash
ping -4 -M do -s 1472 203.0.113.10
```

Với IPv4 header 20 byte và ICMP header 8 byte, payload 1472 tạo IP packet 1500 byte. Nếu cần tìm giới hạn thấp hơn, giảm payload hoặc tìm kiếm nhị phân.

Windows IPv4:

```powershell
ping -f -l 1472 203.0.113.10
```

Linux có thể dùng `tracepath` để quan sát PMTU:

```bash
tracepath -4 -n 203.0.113.10
tracepath -6 -n 2001:db8::10
```

Với IPv6 MTU 1500 và header IPv6 cơ bản 40 byte cộng ICMPv6 8 byte, payload Echo tối đa tính theo phép trừ đơn giản là 1452 byte. Có thể thử `ping -6 -s 1452 <destination>` trên hệ hỗ trợ cấu hình PMTU phù hợp; `tracepath -6` hoặc packet capture giúp xác minh thêm.

Ping thất bại không nhất thiết chứng minh MTU quá lớn: đích hoặc firewall có thể chặn Echo Request/Reply. Hãy đối chiếu với tracepath, ICMP Packet Too Big/Fragmentation Needed và capture ở các điểm trên đường.

### Bắt ICMP báo MTU

```bash
sudo tcpdump -ni eth0 'icmp or icmp6'
```

Tìm:

- IPv4 ICMP Destination Unreachable, Type 3 Code 4.
- ICMPv6 Packet Too Big, Type 2 Code 0.

### Quan sát fragment

```bash
sudo tcpdump -ni eth0 'ip'
```

Wireshark có thể hiển thị IPv4 `More Fragments` và `Fragment Offset`, hoặc IPv6 Fragment extension header. Filter ví dụ:

```text
ip.flags.mf == 1 || ip.frag_offset > 0
ipv6.fraghdr
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
```

### Kiểm tra TCP MSS và PMTU

```bash
ss -ti
```

Trên Linux, output TCP info có thể hiển thị thông tin như MSS, retransmission và PMTU tùy kernel/socket. Packet capture tại SYN giúp xem MSS option mà hai đầu quảng bá. Nếu MSS lớn hơn mức phù hợp với tunnel/path, cần kiểm tra cấu hình PMTUD và MSS clamping.

## 19. Quy trình điều tra PMTU black hole

1. Xác nhận lỗi có phụ thuộc kích thước: dữ liệu nhỏ đi được nhưng dữ liệu lớn thất bại.
2. Xem MTU trên host và mọi interface trung gian do mình quản lý.
3. Xác định đường đi thực tế bằng route lookup/traceroute/tracepath.
4. Thử ping với DF cho IPv4 và kích thước tăng dần; với IPv6 kiểm tra Packet Too Big và PMTU.
5. Capture ICMP ở host nguồn và các điểm router/firewall có thể quan sát.
6. Kiểm tra tunnel overhead, PPPoE, VLAN, virtual switch và encapsulation.
7. Kiểm tra firewall có cho phép ICMP Fragmentation Needed và ICMPv6 Packet Too Big hay không.
8. Kiểm tra MSS option trong TCP SYN và xác định MSS clamping có cần thiết không.
9. Xác nhận bằng truyền dữ liệu thực tế ở cả hai chiều.
10. Sau khi sửa, kiểm tra lại throughput, retransmission và ứng dụng UDP/IPv6 liên quan.

Không giảm MTU hàng loạt một cách tùy tiện. MTU quá thấp làm tăng số packet, overhead và tải CPU. Hãy tìm bottleneck cụ thể rồi chọn giá trị phù hợp cho tunnel/interface.

## 20. Các lỗi thường gặp

**Nhầm MTU 1500 với Ethernet frame dài 1500 byte.** MTU IP thường tính packet lớp 3; Ethernet header và FCS nằm ngoài phần payload đó.

**Cho rằng Path MTU bằng MTU của card mạng nguồn.** PMTU là giá trị nhỏ nhất trên toàn đường đi.

**Cho rằng router IPv6 có thể fragment như IPv4.** Router IPv6 không fragment packet transit; nó gửi Packet Too Big.

**Cho rằng mọi IPv4 packet đều được phân mảnh khi quá lớn.** DF=1 cấm router fragment; packet bị drop và nguồn cần nhận ICMP.

**Chặn toàn bộ ICMP.** Điều này có thể phá PMTUD và gây kết nối treo với packet lớn.

**Đồng nhất MSS với MTU.** MSS chỉ là TCP data size, còn MTU là kích thước IP packet/link payload theo ngữ cảnh.

**Cho rằng MSS clamping sửa được UDP.** MSS chỉ áp dụng cho TCP; UDP cần PMTU hoặc packetization logic riêng.

**Cho rằng VLAN tag luôn làm giảm IP MTU 4 byte.** Tag tăng frame overhead; khả năng mang IP MTU 1500 phụ thuộc frame size hỗ trợ của thiết bị.

**Quên tunnel overhead.** Inner packet 1500 byte cộng outer headers có thể vượt underlay MTU 1500.

**Kết luận ping lớn thất bại chắc chắn là MTU.** ICMP Echo có thể bị chặn; cần đối chiếu tracepath và capture.

## 21. Checklist thiết kế và vận hành

- Ghi rõ MTU IP của từng interface và loại frame mà thiết bị hỗ trợ.
- Tính overhead của VLAN, PPPoE, VXLAN, GRE, IPsec và tunnel lồng nhau.
- Xác định PMTU theo từng hướng và theo từng loại traffic/tunnel.
- Cho phép ICMP Fragmentation Needed và ICMPv6 Packet Too Big đi đến nguồn.
- Ưu tiên tránh IPv4 fragmentation cho traffic TCP bằng PMTUD hoạt động đúng.
- Dùng TCP MSS clamping khi cần tương thích, với giá trị tính từ inner/path MTU thực tế.
- Với UDP, giới hạn datagram theo PMTU hoặc dùng packetization/discovery của giao thức.
- Kiểm tra jumbo frame end-to-end trước khi bật trong production.
- Theo dõi fragment, reassembly failure, ICMP PTB, TCP retransmission và interface drop.
- Kiểm thử cả IPv4/IPv6, cả hai chiều và đường có/không có VPN.

## Câu hỏi tự kiểm tra

1. MTU khác Path MTU ở điểm nào?
2. Vì sao Ethernet MTU 1500 không có nghĩa frame chỉ dài 1500 byte?
3. Nếu ba link có MTU 1500, 1492 và 9000, PMTU là bao nhiêu?
4. IPv4 dùng những trường nào để nhận diện và ghép fragment?
5. Vì sao Fragment Offset phải tính theo đơn vị 8 byte?
6. Với IPv4 payload 4000 byte, header 20 byte và MTU 1500, cần bao nhiêu fragment và offset là bao nhiêu?
7. Router IPv6 xử lý packet lớn hơn link MTU như thế nào?
8. ICMP nào báo nguồn cần giảm packet size cho IPv4 và IPv6?
9. Vì sao chặn ICMP có thể tạo PMTU black hole?
10. MSS IPv4/TCP cơ bản trên MTU 1500 là bao nhiêu?
11. Vì sao MSS clamping không giải quyết datagram UDP?
12. VXLAN IPv4 cơ bản có overhead outer IP + UDP + VXLAN bao nhiêu byte?

### Gợi ý trả lời

- Link MTU là giới hạn một liên kết; PMTU là MTU nhỏ nhất trên đường IP theo hướng đang xét.
- Ethernet MTU thường tính IP payload; Ethernet header và FCS nằm ngoài 1500 byte đó.
- PMTU là 1492 byte.
- Identification, DF, MF và Fragment Offset.
- Offset biểu diễn vị trí theo đơn vị 8 byte để trường 13-bit biểu diễn được phạm vi lớn hơn.
- Ba fragment: payload 1480, 1480, 1040 byte; offset 0, 185, 370; MF lần lượt 1, 1, 0.
- Router IPv6 drop packet quá lớn và gửi ICMPv6 Packet Too Big; nguồn điều chỉnh hoặc fragment.
- IPv4 ICMP Type 3 Code 4; IPv6 ICMPv6 Type 2 Code 0.
- Nguồn không nhận được thông tin MTU nên tiếp tục gửi packet quá lớn bị drop.
- `1500 - 20 - 20 = 1460` byte.
- UDP không dùng TCP MSS option; ứng dụng/giao thức phải điều chỉnh datagram riêng.
- 20 + 8 + 8 = 36 byte, chưa tính header/option bổ sung.

## Ghi nhớ

MTU là giới hạn kích thước của một liên kết; Path MTU là giá trị nhỏ nhất trên toàn đường đi. Ethernet IP MTU 1500 không bao gồm Ethernet header và FCS. Tunnel, PPPoE và một số encapsulation làm giảm MTU hiệu dụng; VLAN tag tăng frame overhead nhưng không tự động buộc giảm IP MTU nếu thiết bị hỗ trợ frame phù hợp. IPv4 có thể fragment khi DF=0; các fragment mang cùng Identification, MF và Fragment Offset, rồi được ghép tại đích. IPv6 router không fragment packet transit mà gửi ICMPv6 Packet Too Big; nguồn tự giảm kích thước hoặc fragment. PMTUD cần ICMP Fragmentation Needed/Packet Too Big đi đến nguồn; chặn chúng có thể gây PMTU black hole. TCP MSS là kích thước dữ liệu TCP tối đa được quảng bá, không phải MTU; MSS clamping chỉ tác động TCP. Khi chẩn đoán, hãy đo PMTU theo từng hướng, tính overhead tunnel, capture ICMP và kiểm tra kích thước packet thực tế trước khi thay đổi MTU.
