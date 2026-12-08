# Phân biệt MTU giao diện, Path MTU và MSS của TCP

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích rõ sự khác nhau giữa **MTU của giao diện mạng**, **Path MTU (PMTU)** và **Maximum Segment Size (MSS)** của TCP, xác định chúng áp dụng ở lớp nào và theo hướng nào.
- Tính kích thước IPv4/IPv6 packet và TCP payload trong các trường hợp cơ bản; biết khi nào phép tính `1500 - 20 - 20 = 1460` có giá trị và giới hạn của nó.
- Mô tả cơ chế **Path MTU Discovery (PMTUD)**, vai trò của IPv4 `Fragmentation Needed` và IPv6 `Packet Too Big`, hiện tượng **PMTU black hole** khi thông điệp phản hồi bị chặn.
- Đọc TCP SYN/SYN-ACK MSS option, phân biệt **MSS được quảng bá** với **kích thước TCP segment thực**; hiểu MSS clamping không thay đổi MTU của tất cả traffic.
- Dùng lệnh Linux/Windows, packet capture, kiểm tra DF và phép thử ứng dụng để khoanh vùng mất gói do kích thước trên Ethernet, VPN, PPPoE, overlay hoặc đường cloud.
- Tránh kết luận vội vàng từ ping, traceroute, capture trước NIC offload hoặc một HTTP timeout; lập biên bản bằng chứng và chỉ thay đổi cấu hình được phê duyệt.

Bài thuộc chương **MTU và phân mảnh** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu chung là chẩn đoán từ triệu chứng và phạm vi ảnh hưởng, qua DNS, IP, routing, TCP, TLS và HTTP bằng công cụ đo đạc, gói tin và log. Đối với MTU/PMTU/MSS, một lỗi rất hay gặp là **TCP bắt tay thành công nhưng ứng dụng treo khi trao đổi dữ liệu lớn**. Cần xác định kích thước gói tại từng đoạn đường, không mặc định mọi timeout đều do firewall hoặc tự hạ MTU toàn hệ thống.

> **Phạm vi ví dụ:** Tên `api.example.test`, `server.example.test`, địa chỉ thuộc `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, timestamp và log là dữ liệu minh họa, không phải máy chủ công khai. Chỉ áp dụng phép đo tới tài nguyên được phép kiểm tra, từ đúng mạng nguồn bị lỗi.

## 1. Ba đại lượng: cùng nói về kích thước nhưng không tương đương

### 1.1. Bảng so sánh nhanh

| Đại lượng | Lớp/ngữ cảnh | Ý nghĩa chính | Điểm dễ nhầm |
| --- | --- | --- | --- |
| **Interface MTU** | Giao diện mạng ở lớp IP, thường biểu thị giới hạn kích thước IP packet truyền trên giao diện | Kích thước IP datagram/packet tối đa mà giao diện logic được cấu hình xử lý theo đường truyền đó | MTU ở NIC nguồn bằng 1500 **không đảm bảo** mọi hop trên đường đều nhận gói 1500. |
| **Path MTU (PMTU)** | Đường đi IP từ một nguồn đến một đích, tại thời điểm và ngữ cảnh định tuyến cụ thể | Kích thước IP packet tối đa có thể đi qua toàn bộ path **mà không cần phân mảnh dọc đường** | PMTU có thể thấp hơn MTU nguồn; hướng đi và hướng về có thể khác nhau. |
| **TCP MSS** | TCP, được quảng bá trong SYN bằng TCP MSS option | Giới hạn số byte **TCP data payload** mà một đầu sẵn sàng nhận trong mỗi TCP segment | MSS **không gồm** header IP/TCP, không phải MTU, và hai chiều có thể có MSS khác nhau. |

Các phép tính trong bài chủ yếu xét **MTU lớp IP**. Ví dụ Ethernet thường cho phép IP packet 1500 byte; giá trị này **không cộng** Ethernet header, FCS và các chi tiết đóng khung ở lớp 2. VLAN tag, đường vật lý và yêu cầu switch hỗ trợ kích thước frame có thể quan trọng, nhưng không được cộng bừa 14 hoặc 18 byte vào phép tính MSS của TCP. Một giao diện tunnel, PPPoE hay overlay có thể đặt MTU IP khác NIC vật lý.

### 1.2. Hình dung bằng một đường đi

```text
Client                                        Server
  |
  | NIC eth0: MTU 1500
  v
Router A: IP MTU 1500
  |
  v
VPN/tunnel: inner IP MTU hữu dụng 1440  <-- "nút thắt" ví dụ
  |
  v
Router B: IP MTU 1500
  |
  v
Server NIC: MTU 1500

Path MTU theo chiều Client -> Server: có thể 1440 byte
Client/Server TCP MSS: quảng bá khi handshake, tính theo điều kiện mỗi phía
```

Nếu tất cả hop thật có thể chuyển tối đa 1440 byte IP packet không phân mảnh, thì PMTU theo chiều ấy là **1440** dù hai NIC đầu cuối đều hiển thị `mtu 1500`. Nếu đường phản hồi qua tunnel khác, **PMTU Server → Client có thể khác**. Con số 1440 ở đây chỉ minh họa tunnel overhead giả định; overhead thực phụ thuộc IP version, VPN mode, GRE/IPsec/VXLAN/UDP encapsulation, VLAN và tùy chọn.

### 1.3. Câu hỏi phù hợp cho từng chỉ số

- **Interface MTU:** “Giao diện `tun0`, `eth0`, `ens5` hoặc `veth...` đang cấu hình giới hạn bao nhiêu? Nếu gói quá lớn, điểm gửi xử lý thế nào?”
- **PMTU:** “Từ source IP/VRF/namespace này đến IP đích này, gói IP tối đa bao nhiêu có thể tới nơi mà không cần IP fragmentation?”
- **TCP MSS:** “Trong hướng TCP data này, đầu nhận đã quảng bá MSS bao nhiêu trong SYN/SYN-ACK? Đầu gửi thực phát payload bao nhiêu, và còn chịu giới hạn PMTU/đường đi nào?”

Không thể suy ra chính xác toàn bộ PMTU chỉ bằng `ip link show`, và không thể suy ra đúng cấu hình interface MTU bằng cách nhìn một MSS value duy nhất.

## 2. Tính kích thước: IP packet, TCP segment và header

### 2.1. Ví dụ IPv4 Ethernet MTU 1500

Với IPv4 **không có IP options**, header IPv4 có kích thước tối thiểu **20 byte**. Header TCP cơ bản không có options là **20 byte**.

```text
IPv4 packet / L3 MTU  = 1500 byte
IPv4 header           =   20 byte
TCP header            =   20 byte
----------------------------------
TCP data payload      = 1460 byte
```

Công thức cho **trường hợp cơ bản**:

```text
TCP payload limit on this packet
  = IP MTU - actual IP header length - actual TCP header length

1500 - 20 - 20 = 1460 byte (IPv4, không IP/TCP options)
```

Đây là nguồn của con số **MSS 1460** thường thấy trên kết nối TCP/IPv4 ở giao diện 1500. Nhưng MSS option trong SYN biểu thị mức **TCP data** bên nhận chấp nhận; gói SYN còn có options như MSS, SACK permitted, Window Scale, Timestamps. Những options trong các TCP segments mang dữ liệu sau đó cũng có thể làm TCP header dài hơn 20 byte.

Ví dụ nếu một data segment thực có TCP header 32 byte do options, để tổng IP packet không vượt MTU 1500, payload thực tối đa trong packet đó (giả sử IPv4 header 20 byte) là **1448 byte**:

```text
1500 - 20 (IPv4) - 32 (TCP header thực) = 1448
```

Vì vậy **SYN quảng bá MSS 1460 không có nghĩa mọi packet data đều mang đúng 1460 byte**. Sender cần đáp ứng cả MSS của peer, PMTU, header thực và cơ chế congestion/flow control.

### 2.2. IPv6 MTU 1500

IPv6 có header cơ bản **40 byte** (khi không có extension headers), TCP header cơ bản 20 byte:

```text
IPv6 packet / L3 MTU  = 1500 byte
IPv6 base header      =   40 byte
TCP header            =   20 byte
----------------------------------
TCP data payload      = 1440 byte
```

Ở cùng MTU 1500, **TCP MSS cơ bản trên IPv6 thường là 1440**, thấp hơn IPv4 20 byte vì base IPv6 header dài hơn. IPv6 extension headers và TCP options làm giới hạn payload thực của packet giảm thêm; số trên là **giá trị tính toán cơ bản**, không phải mức cố định cho mọi gói.

### 2.3. Bảng phép tính hay gặp

Giả sử không có IPv4 options, IPv6 extension headers hoặc TCP options trong data packet:

| L3 MTU dùng để tính | IPv4 TCP payload tối đa cơ bản | IPv6 TCP payload tối đa cơ bản | Ngữ cảnh minh họa |
| ---: | ---: | ---: | --- |
| 1500 | 1460 | 1440 | Ethernet IP MTU thường gặp. |
| 1492 | 1452 | 1432 | PPPoE IP MTU thường gặp; cần xác minh cấu hình thực. |
| 1440 | 1400 | 1380 | Giới hạn IP packet bên trong tunnel giả định. |
| 1400 | 1360 | 1340 | Một đường overlay hoặc tunnel cấu hình nhỏ hơn. |
| 1280 | 1240 | 1220 | Trường hợp IP packet MTU 1280; với IPv6 là ngưỡng MTU tối thiểu cần hỗ trợ. |

**Không suy ngược tự động rằng MSS 1400 thì tunnel overhead chắc chắn 60 byte**: MSS có thể bị clamp vì chính sách, sender có thể quảng bá nhỏ hơn điều kiện vật lý, hoặc TCP/IP headers/options và route khác nhau. Bảng chỉ là công thức cơ bản dùng để **đặt giả thuyết và kiểm chứng**.

### 2.4. IP fragmentation khác TCP segmentation

- **TCP segmentation:** TCP chia byte stream thành những segments có kích thước payload phù hợp với MSS, PMTU và giới hạn gửi. Mỗi segment có TCP header; đây là công việc bình thường của TCP.
- **IP fragmentation:** Một **IP datagram** được chia thành nhiều IP fragments để phù hợp giới hạn đường truyền (trong IPv4 khi được phép, hoặc IPv6 tại source bằng cơ chế IPv6 Fragment Header). Các mảnh thuộc cùng datagram phải được tái lắp để bên nhận xử lý nội dung ban đầu.
- **NIC segmentation offload (TSO/GSO):** OS có thể đưa buffer/packet logic lớn xuống NIC, NIC chia để phát. Capture tại host trước offload có thể hiện `IP length` lớn hơn MTU dù **trên dây** packet đã được chia phù hợp.

Do đó thấy “TCP data 64 KiB” trong `tcpdump` ở host với TSO/GSO **không lập tức chứng minh IP fragmentation hoặc jumbo frame sai**. Phải kiểm tra điểm capture, offload, packet trên dây/ở peer và các flag fragmentation thực.

## 3. TCP MSS được quảng bá thế nào và áp dụng theo hướng nào?

### 3.1. MSS xuất hiện trong SYN và SYN-ACK

Một bắt tay minh họa:

```text
Client                                        Server
   |------- SYN, MSS=1460 ------------------->|
   |<------ SYN-ACK, MSS=1400 ----------------|
   |------- ACK ----------------------------->|

Client quảng bá MSS=1460:
  "Tôi (client) muốn nhận tối đa 1460 byte TCP data trong segment."

Server quảng bá MSS=1400:
  "Tôi (server) muốn nhận tối đa 1400 byte TCP data trong segment."
```

MSS là **thông tin đầu nhận quảng bá cho đầu gửi đối diện**, không phải “hai bên chốt một MSS duy nhất” giống một tham số đối xứng. Vì vậy:

- Khi **Client → Server** gửi dữ liệu, client phải tôn trọng **MSS server quảng bá** và PMTU/khả năng đường gửi của chính client.
- Khi **Server → Client** gửi dữ liệu, server phải tôn trọng **MSS client quảng bá** và PMTU/khả năng đường gửi của server.
- MSS còn chịu tác động của các cơ chế TCP khác như congestion window, receiver window, TSO/GSO, TCP options và packetization; **một giá trị MSS không buộc sender phải gửi những segment có payload chính xác bằng nó**.

Trong ví dụ, server quảng bá 1400 có thể do interface MTU nhỏ, socket configuration hoặc **MSS clamping** trên thiết bị trung gian. Không được suy chỉ từ MSS rằng đó là PMTU do đo đạc được.

### 3.2. Sender thực sự chọn payload theo nhiều giới hạn

Cách tư duy gần đúng:

```text
Kích thước TCP payload của một IP packet gửi đi
  <= min(
       MSS đầu nhận quảng bá,
       PMTU hiện hành - IPv4/IPv6 header thực - TCP header thực,
       giới hạn gửi phù hợp với TCP state tại thời điểm đó
     )
```

Chính xác hơn, sender phải **đồng thời** thỏa tất cả giới hạn, không nhất thiết tuân một bất đẳng thức tuyến tính giữa MSS và PMTU nếu header/options thay đổi. Giá trị `advmss` trong route/socket là một tham số hệ thống có thể ảnh hưởng việc **quảng bá MSS**; nó không phải phép đo PMTU trực tiếp.

### 3.3. MSS clamping trên router/VPN gateway

**MSS clamping** là cơ chế một thiết bị trung gian sửa **TCP MSS option trong SYN/SYN-ACK** đi ngang qua để các endpoint quảng bá giới hạn phù hợp với đường tunnel/encapsulation. Ví dụ:

```text
Client SYN MSS=1460
        |
        v
VPN gateway biết inner packet path hữu dụng khoảng 1440
        |
        +----> chuyển SYN với MSS được clamp tối đa 1400 (IPv4 cơ bản)
        |
        v
Server nhận SYN MSS=1400
        |
        +----> khi gửi TCP data về client, không gửi TCP payload
               vượt MSS mà server quan sát trong SYN
```

**Chiều nào được tác động rất quan trọng**. Nếu gateway sửa MSS của client trong SYN, nó chủ yếu làm thay đổi kích thước TCP data mà **server gửi về client**. Nếu cần kiểm soát cả hướng Client → Server, phải xem giá trị MSS trong SYN-ACK mà client nhận và cách gateway xử lý hai chiều. Các thiết bị có thể tự tính clamp theo route PMTU hoặc dùng mức cố định; phải biết policy thực và diễn biến NAT/tunnel.

MSS clamping **không thay interface MTU**, không “nâng” PMTU, không giải quyết tự động các gói UDP/QUIC, DNS UDP, ICMP hoặc mọi gói IP khác. Nó có thể là biện pháp giảm rủi ro cho TCP khi PMTUD bị ảnh hưởng, nhưng **không thay thế** xử lý ICMP Packet Too Big/Fragmentation Needed và nguyên nhân MTU path không nhất quán.

## 4. Path MTU: vì sao khác MTU trên máy nguồn?

### 4.1. Định nghĩa theo tuyến và chiều

Về thực hành, **Path MTU** là giới hạn kích thước IP packet không phân mảnh trên **các hop của một đường đi cụ thể**. Trên đường ổn định, nó bị giới hạn bởi link có MTU hữu dụng thấp nhất. Nhưng “thấp nhất” cần hiểu đúng phạm vi:

- Source IP, đích IPv4/IPv6, interface, VRF, policy routing, network namespace và VPN được chọn.
- Các tunnel overlays hoặc encapsulation áp overhead.
- ECMP/load balancing có thể chọn path theo flow và thay đổi khi hash/route khác.
- Đường **Client → Server** và **Server → Client** có thể khác về MTU, firewall và route.
- Tuyến/MTU thay đổi khi VPN failover, đổi ISP, thay backend hoặc tái cấu hình.

**Interface MTU của client không mô tả toàn path.** Một máy `eth0 mtu 1500` có thể gửi qua `tun0 mtu 1400`; một ứng dụng chạy trong pod có veth MTU khác node NIC; một L2 jumbo MTU 9000 chỉ có ích khi **toàn bộ path cần thiết** hỗ trợ. Cloud virtual NIC hỗ trợ jumbo không chứng minh VPN/Internet path hỗ trợ jumbo.

### 4.2. Mô hình bottleneck qua tunnel

Giả sử outer IP path có giới hạn **1500 byte**. Tunnel đóng gói thêm **60 byte overhead tổng** cho một inner IP packet. Khi đó ước lượng:

```text
Outer PMTU hữu dụng = 1500 byte
Encapsulation       =   60 byte (giả định, phải đo)
-----------------------------------------------
Inner IP PMTU       = 1440 byte

MSS IPv4 cơ bản     = 1440 - 20 - 20 = 1400 byte
MSS IPv6 cơ bản     = 1440 - 40 - 20 = 1380 byte
```

Overhead ở đây là **một giả thiết để tính**, không phải thông số cố định của IPsec/WireGuard/GRE/VXLAN. Header/tags, loại outer IP, padding, bảo mật, tùy chọn và mode ảnh hưởng kích thước. Khi đường VPN có fragmentation ở outer layer, cách tính effective inner PMTU phải dựa vào tunnel implementation và số liệu thực, không chỉ trừ một hằng số theo kinh nghiệm.

**Sai lầm phổ biến:** đặt `eth0 mtu 1500`, thấy kết nối TCP/443 bắt tay tốt, rồi kết luận path không có vấn đề MTU. Gói SYN nhỏ có thể đi qua tunnel 1440 bình thường; packet chứa dữ liệu lớn có thể vướng nút thắt.

## 5. PMTUD: đường đi báo gói quá lớn như thế nào?

### 5.1. IPv4 Path MTU Discovery

Trong phương pháp PMTUD truyền thống trên IPv4, sender gửi IP datagram có cờ **DF (Don't Fragment)** khi cần tránh phân mảnh ở router. Nếu router ở một hop không thể chuyển packet vì vượt MTU outgoing interface, router có thể drop packet và gửi về nguồn:

- **ICMPv4 Destination Unreachable**
- **Type 3, Code 4: Fragmentation Needed (and DF set)**
- Có thể kèm thông tin **Next-Hop MTU** theo định dạng được hỗ trợ.

```text
Client IPv4                            Router tunnel              Server
   |----- IPv4 length=1500, DF=1 --------->|
   |                                      |  inner path MTU=1440
   |<---- ICMP Type 3 Code 4, MTU=1440 ---|
   |
   +--> Sender cập nhật PMTU estimate, giảm kích thước gói gửi tiếp
   |
   |----- IPv4 length <=1440, DF=1 ---------------------->|
```

Nhận ICMP phù hợp **chưa đủ** nếu source không chấp nhận hoặc xử lý do policy/validation. Không gửi lại gói quá lớn bằng cách “bỏ DF cho xong” làm giải pháp mặc định: IPv4 fragmentation tăng rủi ro mất mảnh, hạn chế bảo mật, tái lắp và hiệu năng, nhất là với VPN hoặc firewall.

**Không phải mọi ICMP Destination Unreachable đều là lỗi MTU.** Cần đọc đúng Type/Code và các trường trích dẫn packet gốc để ghép với flow, không chỉ thấy từ “unreachable”.

### 5.2. IPv6 PMTUD và Packet Too Big

**Router IPv6 không phân mảnh gói trên đường đi.** Khi một IPv6 packet quá lớn để chuyển, router trả:

- **ICMPv6 Packet Too Big, Type 2**
- Thông tin MTU của next hop liên quan, giúp nguồn điều chỉnh.

```text
Client IPv6                           Router MTU thấp
   |------ IPv6 packet quá lớn ---------->|
   |<----- ICMPv6 Packet Too Big ---------|
   |----- IPv6 packet nhỏ hơn ------------------> Server
```

IPv6 nguồn có thể dùng cơ chế Fragment Header khi cần, nhưng **router trung gian không thực hiện IPv6 fragmentation**. Các liên kết IPv6 phải hỗ trợ MTU tối thiểu **1280 byte** theo quy tắc giao thức; một đường vật lý không hỗ trợ đủ kích thước phải có xử lý thích hợp ở lớp bên dưới. Không nên đặt `MTU 576` cho kết nối IPv6 chỉ để thử né lỗi.

**Chặn toàn bộ ICMPv6 thường làm hỏng các tính năng nền tảng**, bao gồm PMTUD. Cho phép ICMPv6 Packet Too Big hợp lệ theo chính sách bảo mật và ghi log phù hợp; không đồng nghĩa mở tất cả ICMP từ mọi nguồn không kiểm soát.

### 5.3. PMTU black hole

“PMTU black hole” thường chỉ trường hợp gói vượt PMTU bị drop **nhưng thông tin báo phải giảm kích thước không tới hoặc không được xử lý**. Kết quả:

```text
SYN, SYN-ACK, ACK: nhỏ  ------------------------------> qua được
HTTP request nhỏ / TLS ClientHello nhỏ  --------------> có thể qua
Dữ liệu lớn (TCP segment/IP packet lớn) ----X---------> bị drop
ICMP Fragmentation Needed / Packet Too Big --X------> nguồn không nhận
TCP retransmission lại gói quá lớn --------X---------> vẫn bị drop
Ứng dụng chờ -> timeout, stall, đôi khi reset từ tầng khác
```

Những vị trí có thể chặn thông báo: host firewall, cloud security policy, router ACL, VPN/NAT, ICMP rate-limit hoặc source không chấp nhận ICMP không khớp flow. Cũng có thể không có ICMP vì thiết bị không gửi, tunnel xử lý khác hoặc thiếu telemetry. **Không thấy ICMP trong một capture không chứng minh chắc một firewall đã chặn ICMP**.

Các cơ chế như **Packetization Layer PMTUD (PLPMTUD)** có thể thử điều chỉnh kích thước bằng phản hồi ở lớp transport/application thay vì phụ thuộc hoàn toàn vào ICMP truyền thống. TCP stack hoặc giao thức UDP hiện đại (ví dụ QUIC) có thể dùng cơ chế khám phá kích thước riêng tùy triển khai; không giả định mọi OS hoặc ứng dụng đều có chế độ probing giống nhau.

### 5.4. PMTU thay đổi và cache

Hệ điều hành có thể lưu thông tin PMTU theo route/destination/flow trong một khoảng thời gian. Vì thế:

- Sau một sự cố VPN hoặc route failover, kết quả mới có thể khác trước.
- Một process/socket cũ đã giữ thông tin path khác với kết nối mới.
- Restart app có thể làm triệu chứng thay đổi nhưng **không chứng minh nguyên nhân là app**.
- Thời điểm probe, route, chính sách ICMP, địa chỉ source/đích và IP family phải được lưu cùng kết quả.
- Không xóa toàn bộ route/PMTU caches trong lúc đang lấy chứng cứ, trừ khi có phép thử thay đổi có kiểm soát.

## 6. Triệu chứng thường gặp khi giới hạn MTU bị vi phạm

| Triệu chứng | Vì sao nghi PMTU/MSS | Còn những nguyên nhân khác phải loại trừ |
| --- | --- | --- |
| TCP SYN/SYN-ACK thành công, HTTPS tải trang nhỏ được nhưng tải file lớn treo. | Small packets qua được, data packets lớn có thể bị drop. | Server xử lý chậm, TCP flow/congestion, disk, proxy buffer, ứng dụng, HTTP timeout. |
| SSH login được nhưng copy dữ liệu lớn qua SSH/SFTP bị dừng. | Session setup và interactive traffic nhỏ hơn bulk transfer. | Storage, window/flow control, CPU, encryption load, firewall idle timeout. |
| Chỉ client qua VPN lỗi; cùng API qua LAN hoạt động. | Encapsulation giảm inner PMTU; path/ICMP policy khác nhau. | DNS split view, VPN ACL/NAT, MTU là một trong các giả thuyết. |
| IPv4 ổn, IPv6 có lúc treo khi response lớn. | PMTU IPv6 và ICMPv6 PTB xử lý khác IPv4. | IPv6 routing, security policy, DNS AAAA, listener, NAT64/proxy. |
| QUIC/UDP/443 kém, TCP HTTPS vẫn tốt. | UDP datagram lớn và path MTU/PMTUD khác; **TCP MSS clamping không áp cho QUIC**. | UDP firewall, QUIC listener, version, NAT state, load balancing, protocol fallback. |
| DNS UDP hỏi A được, bản ghi DNSSEC lớn gặp timeout/TC. | Size UDP/EDNS, fragmentation/PMTU/TCP fallback. | DNSSEC chain, resolver policy, authoritative/upstream, TCP/53 ACL. |
| Một backend IP tốt, IP khác lỗi mặc dù cùng hostname. | Path/overlay/MTU/cấu hình node khác nhau. | Backend process, TLS certificate, route, firewall, load balancer. |
| Capture host thấy packet 64 KiB trong khi NIC MTU 1500. | Có thể do GSO/TSO/GRO/LRO/offload. | Chưa có bằng chứng gói 64 KiB thực đi trên dây. |

**Chỉ dấu mạnh hơn** là tương quan định lượng giữa **kích thước packet**, giai đoạn lỗi, ICMP PTB/Frag Needed, TCP retransmission, path qua tunnel và thành công/thất bại ở các kích thước kiểm thử được phép. Không khẳng định PMTU là nguyên nhân chỉ vì “gói lớn chậm”.

## 7. Quy trình kiểm tra trên Linux

### 7.1. Bước 1 — Xác định đường và interface trong đúng ngữ cảnh

Tại client đang lỗi, xác định IP đích thực, thời gian và interface:

```bash
date --iso-8601=seconds
ip -br addr
ip -d link show
ip -4 route get 203.0.113.20
ip rule show
```

Nếu kết nối là IPv6, phải dùng `ip -6 route get <IPv6 đích thực>`. Nếu ứng dụng trong container, network namespace, VRF hoặc VPN, thực hiện lệnh tại đúng ngữ cảnh (ví dụ trong pod/container được phép) hoặc ghi rõ kết quả trên host chỉ là phép đo tham chiếu.

Đọc output `ip -d link show` để biết **MTU của các interface có liên quan** (NIC vật lý, VLAN, `tun`/`wg`/`vxlan`, `veth`, bridge). `ip route get` xác định quyết định tuyến/source **dự kiến**, không đo PMTU hoàn chỉnh và không tự chứng minh packet đi qua tunnel nào ở datapath thực.

Đọc counter mạng trước khi thử:

```bash
ip -s link show dev eth0
```

Counter RX/TX drops/errors tại NIC hỗ trợ tìm lỗi đường, nhưng thường **không phân loại nguyên nhân PMTU**. Tương tự MTU in ra từ `ip link` không có nghĩa router kế tiếp hỗ trợ đúng giá trị đó.

### 7.2. Bước 2 — Dùng `tracepath` như một phép dò

Trên nhiều hệ Linux có `tracepath`:

```bash
tracepath -n 203.0.113.20
```

`tracepath` có thể báo ước lượng `pmtu` tại các đoạn dựa trên cơ chế của nó. Tuy nhiên công cụ có thể dùng UDP và phụ thuộc phản hồi ICMP/ICMPv6, định tuyến và bộ lọc. Hạn chế:

- **Không có kết quả không đồng nghĩa không tồn tại PMTU.**
- PMTU được quan sát cho probes của `tracepath`, không bảo đảm cùng ECMP route với TCP/443 của ứng dụng.
- VPN, proxy, NAT, ICMP filtering hoặc router không trả Time Exceeded khiến output thiếu.
- Khi server chỉ trả lời một protocol cụ thể, kết quả probe UDP không thay thế kiểm tra request ứng dụng.

Ghi lệnh, nguồn, timestamp, output đầy đủ và cả các hop không phản hồi. Không tạo nhiều đợt probe dày đặc khi chưa được phép.

### 7.3. Bước 3 — Dùng IPv4 ping DF để kiểm tra kích thước

Trên Linux, `ping` có tùy chọn PMTU discovery `-M do` (cần xác minh phiên bản/OS). Với IPv4 và giả định IP header 20 byte, ICMP Echo header 8 byte:

```text
IPv4 total length = 20 (IPv4) + 8 (ICMP Echo) + ping -s payload
                   = 28 + payload bytes
```

Ví dụ thử tối đa một gói IPv4 1500 byte từ nguồn được phép:

```bash
ping -4 -M do -c 2 -W 2 -s 1472 203.0.113.20
```

Vì `1472 + 28 = 1500`. Để thử giới hạn IP packet 1440:

```bash
ping -4 -M do -c 2 -W 2 -s 1412 203.0.113.20
```

Vì `1412 + 28 = 1440`. So các phép thử **tăng/giảm từng bước ít gói**, ghi mốc kích thước lớn nhất có **Echo Reply hợp lệ** và các thông báo `Frag needed and DF set` hoặc `local error: message too long` khi có.

**Giới hạn quan trọng:**

- `ping` thành công ở payload 1412 chứng minh **ICMP Echo round trip** ở kích thước ấy trong lần thử; không chứng minh TCP/443 hoặc mọi hop/flow có PMTU đúng 1440.
- `ping` thất bại có thể do chính sách ICMP Echo/reply, rate limit, return path, route hoặc host không trả ping. **Không tự quy thất bại cho MTU**.
- `Message too long` do local stack có thể phản ánh MTU/PMTU đã biết ở sender, chứ không nhất thiết có ICMP được trả từ router tại lần thử.
- Điểm cần kiểm tra có thể chỉ gặp lỗi **chiều Server → Client** khi server gửi dữ liệu lớn, trong khi ping từ client lại không mô phỏng cùng đường và loại payload.
- Nếu mạng hạn chế ICMP Echo, dùng traffic ứng dụng được phép và log/PCAP đúng chặng thay vì liên tục tăng ping.

**Không yêu cầu** mọi hệ thống phải gửi ping DF 1500 qua đường có MTU nhỏ; phép thử có thể trả lỗi ngay và đó là thông tin hữu ích, nhưng cần giới hạn số lần và tốc độ.

### 7.4. Bước 4 — IPv6 probes

Trên IPv6, base header tối thiểu 40 byte và ICMPv6 Echo header 8 byte:

```text
IPv6 packet size cơ bản = 40 + 8 + ICMPv6 Echo payload
Ví dụ: 40 + 8 + 1452 = 1500 byte
```

Một phép thử nếu hệ thống hỗ trợ:

```bash
ping -6 -c 2 -W 2 -s 1452 <IPv6_dich_duoc_phep_thu>
```

Ghi rõ địa chỉ IPv6 trong thực tế và tránh hiểu placeholder là literal shell. Trên một số bản Linux `ping` hỗ trợ các tùy chọn PMTU discovery khác cho IPv6; phải xác minh `ping --help` hoặc manual của hệ chạy. **Đừng suy rằng IPv6 router phân mảnh gói quá lớn như IPv4**. Khi gặp ICMPv6 `Packet Too Big`, đối chiếu MTU được báo và source thực.

Để kiểm tra path bị ngưỡng 1280, ví dụ ICMPv6 Echo payload cho IP packet 1280 không extension headers là **1232 byte** (`1280 - 40 - 8`). Tuy nhiên, thất bại trên ping IPv6 cũng có thể là ICMP policy chứ không phải PMTU.

### 7.5. Bước 5 — Đối chiếu TCP socket và MSS

Sau khi xác định có TCP kết nối:

```bash
ss -tin
```

Tùy kernel, socket state và phiên bản `ss`, output có thể hiển thị các trường như `mss`, `pmtu`, `advmss`, `rcvmss`, `rtt`, `retrans`, `cwnd`. **Không mặc định mọi trường luôn có** và **đừng coi `advmss` là giá trị PMTU đã đo**. Cần lọc/đối chiếu đúng socket theo source/destination:port, đặc biệt nếu host có nhiều kết nối đồng thời.

Để quan sát MSS quảng bá trong handshake, phải bắt **SYN và SYN-ACK** của kết nối mới. Một capture bắt đầu sau handshake thường không có TCP MSS option. Lưu ý MSS option có thể bị chỉnh bởi firewall/router ở giữa; để biết ai chỉnh, so giá trị ở **hai phía thiết bị nghi vấn**, không chỉ đọc một PCAP ở client.

## 8. Kiểm tra trên Windows

### 8.1. Đọc MTU và interface

PowerShell đọc-only:

```powershell
Get-Date -Format o
Get-NetIPInterface |
  Select-Object InterfaceAlias, AddressFamily, NlMtuBytes, ConnectionState

Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
```

`NlMtuBytes` mô tả MTU được cấu hình cho ngữ cảnh IP interface; không phải đo PMTU hoàn chỉnh. Một máy có VPN adapter, Hyper-V vSwitch hoặc nhiều interface cần xác định **tuyến thực và interface nguồn** của ứng dụng.

Một lệnh legacy tương ứng có thể hữu ích:

```cmd
netsh interface ipv4 show subinterfaces
```

Tên interface và MTU đọc được phải đối chiếu với route/source. Không dùng `netsh interface ... set subinterface ... mtu=...` như phép chẩn đoán đầu tiên vì nó **thay đổi cấu hình** và ảnh hưởng nhiều ứng dụng.

### 8.2. Ping IPv4 với DF trên Windows

Windows `ping` cung cấp các tùy chọn IPv4:

```cmd
ping -4 -f -l 1472 -n 2 203.0.113.20
ping -4 -f -l 1412 -n 2 203.0.113.20
```

Trong đó `-f` đặt DF cho IPv4, `-l` là số byte payload và `-n` là số lần gửi. Giả sử IPv4 header 20 + ICMP 8, các mức trên lần lượt ứng với IP packet 1500 và 1440 byte.

Kết quả kiểu **“Packet needs to be fragmented but DF set”** là manh mối về giới hạn MTU/PMTU tại đường đo; nhưng Windows ping có thể báo timeout do ICMP bị chặn. Không coi số liệu ping là kết luận cuối về TCP MSS hoặc chiều truyền dữ liệu của server.

### 8.3. Bắt SYN/MSS và ICMP trên Windows

Tùy quyền và chính sách tổ chức, sử dụng capture được phê duyệt (Windows packet monitor, Network Monitor/Wireshark tương ứng, ETW hoặc công cụ của đội network). Mục tiêu cần nhìn:

- TCP SYN và SYN-ACK với MSS option, IP nguồn/đích và cổng.
- Nếu có IPv4 DF, IP length và ICMP Destination Unreachable/Fragmentation Needed.
- Nếu IPv6, ICMPv6 Packet Too Big.
- Retransmission của gói lớn và sự khác nhau trước/sau VPN hoặc LB.

Một kết quả `Test-NetConnection -Port 443` thành công **chỉ cho thấy TCP connect**, không xác nhận đường đủ MTU cho response TLS/HTTP lớn. Nếu TCP connect thành công nhưng `curl.exe`/browser tải dữ liệu treo, tiếp tục khoanh vùng đúng giai đoạn và kích thước gói.

## 9. Packet capture: bằng chứng cần xem

### 9.1. Bắt gói có chọn lọc

Linux, đối với IP ví dụ `203.0.113.20` và TCP/443:

```bash
date --iso-8601=seconds
sudo tcpdump -i eth0 -nn -tttt -vv -s 0 -c 100 \
  'host 203.0.113.20 and (tcp port 443 or icmp)'
```

`-s 0` có thể thu toàn bộ payload (kể cả dữ liệu nhạy cảm chưa mã hóa); chỉ dùng khi được phép, giới hạn thời gian/số gói, lọc và redact trước khi chia sẻ. Với IPv6 phải bổ sung capture/filters phù hợp cho **ICMPv6**, không chỉ `icmp` của IPv4.

Để xem thông điệp liên quan cả ICMPv4 và ICMPv6 nếu nền tảng/filter hỗ trợ:

```bash
sudo tcpdump -i eth0 -nn -tttt -vv -c 100 \
  'icmp or icmp6 or (host 203.0.113.20 and tcp port 443)'
```

Cần xác minh interface và network namespace **đúng của ứng dụng**. Bắt nhầm interface hoặc chỉ lọc IP origin khi traffic thực đi qua HTTP proxy có thể dẫn đến kết luận sai “không có gói”.

### 9.2. Những trường có giá trị

| Lớp | Trường | Mục đích |
| --- | --- | --- |
| Ethernet/overlay | Interface, VLAN/tunnel, encapsulation | Biết packet đang ở **inner** hay **outer** path. |
| IPv4 | `Total Length`, `DF`, `MF`, fragment offset | Nhận biết packet size và IPv4 fragmentation. |
| IPv6 | Payload Length, Next Header/extension headers | Đo kích thước và xác định có Fragment Header không. |
| ICMPv4 | Type 3 Code 4, reported next-hop MTU | Phát hiện IPv4 PMTUD feedback. |
| ICMPv6 | Type 2 Packet Too Big, MTU | Phát hiện IPv6 PMTUD feedback. |
| TCP SYN | MSS option | Giá trị đầu nhận quảng bá trong từng chiều. |
| TCP data | Payload size, retransmissions, ACK/SACK, window | Xem có gói lớn lặp lại và thiếu xác nhận hay không. |
| NAT/Firewall | 5-tuple trước/sau NAT, drop/state log | Chứng minh gói dừng tại **đúng điểm** hay không. |
| Ứng dụng | DNS/TCP/TLS/HTTP/gRPC phase, request ID, timeout | Liên kết packet symptom với lỗi người dùng thực. |

### 9.3. Cách đọc bằng chứng PMTUD thành công

Minh họa text PCAP giả định:

```text
10:15:00.001 Client -> Server IPv4 total length 1500, DF
10:15:00.004 Router -> Client ICMP destination unreachable:
                         fragmentation needed, next-hop MTU 1440
10:15:00.010 Client -> Server IPv4 total length 1440, DF
10:15:00.040 Server -> Client ACK / tiếp tục truyền
```

Phát hiện ở đây là source đã nhận thông tin MTU hữu ích và **giảm kích thước gửi** cho flow hoặc path có liên quan. Cần ghép ICMP nội dung trích dẫn tới gói gốc, source hợp lệ, route/thời gian và kiểm tra các gói tiếp theo. Đừng chỉ thấy một ICMP MTU=1440 rồi gán cho mọi ứng dụng trên máy.

### 9.4. Cách đọc PMTU black hole

```text
10:15:00.001 TCP handshake thành công
10:15:00.100 TCP packet (IP length gần 1500, DF) đi ra client
10:15:01.100 Gói dữ liệu tương tự được retransmit
10:15:03.100 Retransmit tiếp, không có ACK cho dữ liệu đó
            Không quan sát ICMP Frag Needed tại điểm đo client
10:15:05.000 Ứng dụng báo timeout
```

Đây là **dấu hiệu nghi ngờ**, chưa chứng minh nguyên nhân. Có thể server quá tải, mất gói ngẫu nhiên, firewall drop theo state/policy, receiver window hoặc vấn đề khác. Muốn xác nhận MTU, cần so **kích thước có/không lỗi**, capture phía hop giới hạn, log/drop reason, ICMP feedback và đo với đường đối chứng.

### 9.5. Phân mảnh IPv4 không phải cứ có là “đã sửa”

Trong IPv4 khi DF=0, router có thể fragment IP datagram nếu cần và được policy cho phép. Receiver tái lắp toàn bộ IP datagram trước khi xử lý TCP/UDP. Các mảnh thiếu có thể làm cả datagram bị mất; firewall, NAT và load balancer không nhất thiết xử lý fragmented traffic như packet không fragment. Có thể thấy fragment offset >0 mà **không có TCP/UDP header trong mảnh**; filter theo `tcp port`/ `udp port` có thể không bắt đủ mảnh.

Với IPv6, router không chia mảnh; chỉ nguồn có thể tạo IPv6 Fragment Header. Dựa vào khả năng fragmentation để xử lý cố định cho tất cả tunnel thường không phải hướng thiết kế tối ưu; ưu tiên PMTU/packetization đúng và policy ICMP hợp lệ.

### 9.6. Offload khiến capture sai lệch về kích thước

Những cơ chế thường gặp:

- **TSO** (TCP Segmentation Offload) và **GSO** cho phép kernel/NIC hoãn việc chia packets.
- **GRO/LRO** có thể gộp các packets ở đường nhận trước khi ứng dụng/capture nhìn thấy.
- **Checksum offload** có thể làm capture tại host hiển thị checksum “incorrect” dù gói trên dây hợp lệ.
- Tunnel offload hoặc virtual switches có thể trình bày **inner packet** khác outer packet.

Khi `tcpdump` trên host cho thấy `IP length > interface MTU`, cần kiểm tra offload và capture tại điểm sau segmentation hoặc phía nhận, **không bật/tắt offload production bừa bãi**. Nếu phải thay offload để đối chứng, cần được phê duyệt, baseline và rollback.

## 10. Quy trình khoanh vùng theo từng bước

### Bước 1 — Phát biểu triệu chứng theo ứng dụng

Ví dụ:

> “Từ VPN A, `GET /health` trả 200, nhưng `GET /reports/export` có response lớn thường treo sau TLS handshake; cùng endpoint qua LAN ổn. Cần xác minh có packet-size threshold trên tunnel và thiếu PMTUD feedback hay không.”

Phải xác định **chính client, đích và chiều dữ liệu** đang lỗi. Với HTTPS, HTTP response lớn đi **Server → Client**; dùng chỉ probe Client → Server có thể không mô phỏng đúng chiều.

### Bước 2 — Xác định IP thật, route và tất cả interface/tunnel liên quan

Lấy FQDN, IP được chọn từ DNS/ứng dụng, IPv4/IPv6, source IP, VPN/namespace, route/FIB, các interface MTU và sơ đồ overlay. Nếu có NAT, lấy mapping trước/sau; nếu HTTP proxy hoặc load balancer, chia thành các **kết nối TCP riêng**, mỗi kết nối có source, PMTU và MSS khác nhau.

### Bước 3 — Chọn phép thử nhỏ, hợp lệ và có đối chứng

- Dùng ứng dụng thực hoặc request **read-only** đã được phép.
- So response nhỏ và response lớn nếu **cùng endpoint/route/auth**; không dùng hai dịch vụ khác nhau để kết luận.
- Dùng `ping` DF/tracepath như probe hỗ trợ với số lần thấp, không thay đo TCP/UDP thực.
- So qua VPN và LAN trong điều kiện source và route được ghi rõ; hai đường khác nhau có thể có policy khác, không chỉ MTU.

### Bước 4 — Đối chiếu SYN MSS theo hai chiều

Tạo một TCP connection mới có capture SYN/SYN-ACK ở client và gateway/tunnel nếu có quyền. Ghi **MSS mà client quảng bá**, **MSS server quảng bá**, có mss clamping trung gian không và **size thực** của data packet. Một MSS option 1460 trong SYN không chứng minh PMTU 1500 theo chiều đó.

### Bước 5 — Thu kích thước và phản hồi PTB/Fragmentation Needed

Ở nguồn phát gói lớn và điểm tunnel/router nghi vấn, lấy capture/log đồng thời:

- Gói lớn có rời sender, đến trước tunnel, ra sau tunnel và tới receiver không?
- Packet bị drop vì length vượt MTU tại điểm nào, có ICMP đúng Type/Code được sinh không?
- ICMP có quay về nguồn và được source chấp nhận không?
- Sender có giảm packet size hoặc probe lại không?
- TCP retransmission có lặp lại cùng kiểu gói quá lớn không?

Chỉ một phía “không thấy phản hồi” không đủ chứng minh chỗ mất. Phải kiểm tra đường đi **và đường trở về của ICMP/ACK**.

### Bước 6 — Phân biệt PMTU với các lỗi khác

Nếu packet-size threshold không rõ ràng, xem:

- TCP retransmission do congestion/packet loss tổng quát.
- Socket receive window, congestion window và ứng dụng đọc dữ liệu chậm.
- TLS SNI/chứng thư, HTTP proxy buffering, backend file IO, timeout.
- Firewall rule theo protocol/port/state, rate limiting, WAF.
- QUIC/UDP listener và policy nếu có HTTP/3 fallback.
- DNS/IPv6 path selection hoặc backend IP thay đổi giữa lần thử.

### Bước 7 — Thử một thay đổi có kiểm soát khi đã được phê duyệt

Chỉ sau khi có bằng chứng:

- Sửa route/tunnel MTU hoặc thông báo ICMP PMTUD nếu chính sách cho phép và owner chấp thuận.
- Cân nhắc MSS clamping **chỉ cho TCP flows qua tunnel** theo hai chiều cần thiết; không dùng clamp làm cách giải quyết toàn bộ UDP.
- Thử trên một subset nguồn/route hoặc canary; lưu baseline, mô tả rollback.
- Đo lại đúng request lỗi, data size, retransmissions, PMTU feedback, p95/p99 và các protocol khác.

**Không** đặt MTU thấp tùy ý cho tất cả NIC/VM hoặc chặn hết ICMP vì lo bảo mật mà không phân tích tác động. Một cấu hình “chạy được HTTPS” nhưng làm hỏng IPv6, QUIC, DNS UDP hoặc ứng dụng khác không phải khắc phục thành công.

## 11. Tình huống A — VPN làm HTTPS chỉ treo khi tải nội dung lớn

### 11.1. Dữ liệu ban đầu

Giả sử:

- Client `10.20.8.17` nối VPN A; NIC vật lý `eth0 MTU 1500`.
- Outer path VPN giới hạn khoảng 1500, encapsulation overhead giả định 60 byte, nên inner PMTU hiệu dụng có thể khoảng **1440**.
- Truy cập `https://api.example.test/health` thành công, nhưng tải response lớn từ `/reports/export` treo.
- Từ văn phòng không qua VPN, cùng IP/backend và request đọc hoạt động bình thường.
- Capture tại một phía cho thấy gói lớn bị retransmit và không thấy PTB trong cửa sổ đã bắt.

**Giả thuyết:** PMTU inner nhỏ hơn payload/packet mà sender đang thử phát, ICMP feedback có thể không đến được source hoặc TCP không điều chỉnh. **Chưa kết luận** vì phải phân biệt chiều Server → Client, tunnel outer/inner packet và trạng thái ứng dụng.

### 11.2. Đo kích thước có kiểm soát

Trên client Linux, phép thử IPv4 DF minh họa:

```bash
ping -4 -M do -c 2 -W 2 -s 1472 203.0.113.20
ping -4 -M do -c 2 -W 2 -s 1412 203.0.113.20
```

Nếu thử packet 1500 không thành công với thông báo Fragmentation Needed/MTU 1440 nhưng packet 1440 có reply, điều đó **hỗ trợ** một ngưỡng 1440 cho ICMP probe theo path đó. Tuy nhiên, nếu cả hai chỉ timeout do Echo filtering, vẫn **chưa xác minh PMTU**. Không quy lỗi chỉ từ một cặp ping.

Đồng thời trên **server/gateway**, capture hướng gửi **response lớn** để xem data packet có bị drop ở đoạn tunnel hoặc route chiều về. Ở tunnel endpoint có quyền, ghi inner/outer lengths, counters và ICMP PTB. So TCP MSS SYN/SYN-ACK mà server/client nhìn thấy để biết có clamp hay không.

### 11.3. Cách kết luận và sửa

Nếu xác nhận:

1. Outer path không thể chuyển inner packet lớn hơn 1440 sau encapsulation.
2. Sender vẫn phát datagram vượt giới hạn đó.
3. PTB/Frag Needed cần thiết bị chặn hoặc không tới source.
4. Giảm kích thước TCP packet **trong thử nghiệm có kiểm soát** làm request lớn hoàn tất.

Khi ấy có cơ sở đề xuất điều chỉnh tunnel MTU/PMTUD policy hoặc MSS clamping phù hợp với owner. **Không coi MSS 1400 là mức “chuẩn” của mọi VPN**: số thực phải dựa tunnel overhead, IP version, headers và flow thực. Sau sửa xác minh cả download/upload, IPv4/IPv6, TCP/UDP theo phạm vi phục vụ, đồng thời giữ certificate verification và policy bảo mật bình thường.

## 12. Tình huống B — IPv6 Packet Too Big bị chặn

**Bối cảnh giả định:** Client IPv6 truy cập được endpoint qua TCP SYN/SYN-ACK. Request nhỏ hoàn thành, response lớn treo. Tại router có link MTU thấp, log cho thấy sinh **ICMPv6 Packet Too Big**, nhưng host gửi không thấy thông điệp này ở điểm capture phù hợp.

**Phân tích:**

- IPv6 router **không fragment** datagram quá lớn. Đầu gửi cần thông tin MTU hợp lệ hoặc sử dụng cơ chế packetization phù hợp.
- Chính sách lọc ICMPv6 quá rộng có thể gây black hole. Kiểm tra rule cho **Packet Too Big Type 2**, source/return route và cách firewall/NAT/overlay xử lý.
- Nếu client chỉ nhìn thấy gói TCP nhỏ, cần quan sát **server → client**, bởi đó có thể là chiều phát data lớn.
- Dùng thử nghiệm có kiểm soát và PMTU logs; không hạ MTU IPv6 dưới mức tối thiểu theo suy đoán.

**Kết luận chỉ hợp lệ sau khi** đối chiếu gói quá lớn bị drop tại router, phản hồi ICMPv6 và việc sender có/không giảm packet size. Nếu không có bằng chứng đó, cần giữ giả thuyết về app/TLS/route/ACL.

## 13. Tình huống C — TCP MSS clamp giúp TCP nhưng QUIC còn lỗi

**Bối cảnh giả định:** VPN gateway triển khai MSS clamping được duyệt, TCP HTTPS tải file lớn hoạt động. Tuy nhiên ứng dụng sử dụng HTTP/3/QUIC UDP/443 vẫn có timeout với datagram lớn.

**Phân tích:**

- MSS option chỉ tồn tại ở **TCP SYN/SYN-ACK**; QUIC chạy trên **UDP** không có TCP MSS.
- QUIC dùng cơ chế packetization/PMTU discovery riêng theo giao thức và stack.
- Kiểm tra HTTP/3 có thật được thương lượng, UDP/443 path/firewall/NAT, kích thước datagram và QUIC handshake/logs.
- Cần kiểm tra tunnel MTU và ICMP PTB phù hợp cho UDP; không lặp lại thay đổi TCP MSS rồi coi là đã xử lý QUIC.
- So HTTP/2 qua TCP/443 với HTTP/3 qua UDP/443 là phép **đối chứng hai đường protocol**, không tự chứng minh một lỗi MTU duy nhất.

**Bài học:** MSS clamping có thể che triệu chứng PMTU trên TCP nhưng không sửa điểm nghẽn mạng đối với mọi giao thức.

## 14. Tình huống D — Jumbo MTU 9000 ở một NIC, path chỉ 1500

**Bối cảnh giả định:** VM nguồn đặt `MTU 9000` trong môi trường LAN/cloud hỗ trợ jumbo ở một phần đường. Dữ liệu sang một subnet/VM khác qua virtual appliance có L3 MTU 1500, TCP lớn gặp lỗi/giảm hiệu năng, còn truy cập trong cùng subnet nhanh.

**Phân tích:**

- `MTU 9000` trên NIC nguồn **không làm toàn path có PMTU 9000**.
- Xác minh route qua appliance, interface MTU của từng hop, encapsulation và PMTUD feedback.
- Khi cần, xem TCP MSS/PMTU estimate, socket metrics và retransmission; kiểm tra liệu sender có phân đoạn đúng giới hạn path hay không.
- Không áp `9000` lên toàn bộ devices hoặc hạ MTU cả cụm khi chưa xác định segment cần thiết.

**Bài học:** jumbo frames chỉ giúp nếu **đường liên quan** hỗ trợ đầy đủ. PMTUD cần tiếp tục hoạt động khi traffic rời vùng jumbo.

## 15. Bảng quyết định nhanh theo bằng chứng

| Bằng chứng được quan sát | Ưu tiên điều tra | Tránh kết luận |
| --- | --- | --- |
| Interface `eth0 MTU 1500`, tunnel `tun0 MTU 1400`. | Đường route/namespace có đi qua tunnel không; MTU inner/outer. | “PMTU chắc chắn 1400 cho mọi lưu lượng.” |
| TCP SYN MSS 1460, data lớn timeout trên VPN. | MSS clamp, PMTUD, data packet thực, chiều phát dữ liệu. | “MSS 1460 luôn sai.” |
| Router drop IPv4 DF length 1500 và trả ICMP Type 3 Code 4 MTU 1440. | Sender có nhận và giảm packet size không. | “Router chặn ứng dụng theo ACL.” |
| IPv6 router gửi ICMPv6 Type 2, sender không thấy. | ICMPv6 return path/firewall, PMTUD state. | “Phải bật IPv6 fragmentation trên router.” |
| Ping DF 1440 thành công, 1500 timeout không có ICMP. | Size threshold đáng điều tra; đo capture/log đa điểm. | “Chắc chắn path MTU=1440.” |
| SYN/ACK thành công, chỉ file download lớn treo. | Chiều Server → Client, TLS/HTTP data packet lengths, VPN. | “DNS hoặc TCP port 443 hỏng.” |
| TCP MSS clamp 1400 sửa HTTPS, QUIC vẫn lỗi. | UDP PMTU/QUIC path/MTU, packet size, ICMP. | “Clamping giải quyết mọi protocol.” |
| Host PCAP ghi TCP packet > MTU. | TSO/GSO/GRO, điểm đo và packet trên dây. | “Máy thật phát IP packet quá MTU.” |
| Server thấy response đi ra nhưng client timeout. | Return route, MTU/ngưỡng data size, NAT/ACL và capture client. | “Server chưa trả lời.” |
| TCP connect tốt nhưng SSL/TLS verify failed ngay khi cert tới. | Chain/SNI/trust store và TLS logs, có thể không phải PMTU. | “Mọi lỗi TLS đều do packet lớn.” |
| Chỉ một IP backend lỗi dưới cùng hostname. | Path, MTU, firewall/route và app trên đúng backend. | “Toàn bộ domain có MTU sai.” |

## 16. Mẫu biên bản sự cố MTU/PMTU/MSS

Mẫu YAML dưới đây là **dữ liệu giả định** giúp tách quan sát với giả thuyết. Trong tình huống thật, thay bằng log/capture từ hệ thống được phép.

```yaml
incident_id: NET-MTU-20261208-001
title: "VPN A tải HTTPS lớn treo; nghi Path MTU black hole"
status: "investigating"
scope:
  affected_clients: "VPN A"
  unaffected_comparison: "LAN văn phòng, cần xác minh cùng endpoint/IP"
  symptom: "HTTP /health ổn; /reports/export treo khi response lớn"
time_window:
  start: "2026-12-08T10:15:00+07:00"
  end: "2026-12-08T10:22:00+07:00"
  clocks_synchronized: "chưa xác minh mọi điểm capture"
flow:
  client_ip: "10.20.8.17"
  fqdn: "api.example.test"
  destination_ip: "203.0.113.20"
  port: 443
  protocol: "TCP"
  ip_family: "IPv4"
  data_direction_of_failure: "nghi Server -> Client; đang đo"
interfaces:
  client_physical_mtu: 1500
  vpn_inner_mtu: "chưa xác minh trên interface thật"
  tunnel_outer_path_mtu: "ước tính 1500; chưa xác minh"
  assumed_encapsulation_overhead: "60 byte chỉ để dựng giả thuyết"
estimated_path_mtu:
  client_to_server: "chưa xác minh"
  server_to_client: "chưa xác minh"
tcp_mss:
  client_syn_advertised: "chưa thu từ SYN"
  server_synack_advertised: "chưa thu từ SYN-ACK"
  clamp_at_vpn: "chưa xác minh"
tests:
  - method: "IPv4 ICMP Echo DF, payload 1472 (IP 1500)"
    result: "chưa có dữ liệu thực"
  - method: "IPv4 ICMP Echo DF, payload 1412 (IP 1440)"
    result: "chưa có dữ liệu thực"
  - method: "HTTPS read-only download"
    result: "request lớn treo trong ca giả định"
captures:
  client: "cần thu TCP retransmissions, MSS và ICMP"
  vpn_gateway_inner: "chưa thu"
  vpn_gateway_outer: "chưa thu"
  server: "chưa thu chiều dữ liệu lớn"
icmp_pmtud:
  ipv4_fragmentation_needed: "chưa xác minh có sinh và tới sender"
  ipv6_packet_too_big: "không áp dụng cho flow IPv4 này"
observed:
  - "Kết nối TCP/TLS ban đầu thành công trong ca giả định"
  - "Ứng dụng có dấu hiệu phụ thuộc kích thước response"
hypotheses:
  - "VPN encapsulation làm PMTU thấp hơn sender dự đoán"
  - "ICMP PMTUD feedback có thể bị drop trên đường"
not_proven:
  - "Chưa chứng minh PMTU bằng 1440"
  - "Chưa xác định thiết bị hay chiều drop"
  - "Chưa loại trừ backend/proxy response timeout"
next_actions:
  - "Đối chiếu MSS SYN/SYN-ACK và packet lengths hai chiều"
  - "Thu ICMP PTB/Frag Needed, inner/outer tunnel và NAT/route"
  - "So ứng dụng request nhỏ/lớn trong cùng endpoint và cửa sổ"
changes_made: "Không chỉnh MTU, MSS clamp hoặc firewall"
owner: "đội network/VPN phối hợp backend và SRE"
```

Đính kèm tài liệu thật gồm **timestamp ISO 8601 có offset**, source/destination và cổng, điểm capture/interface, đoạn log lỗi nguyên văn, dữ liệu SYN MSS, báo cáo PMTU/ICMP và kết quả request ứng dụng. Hạn chế PCAP thô chứa dữ liệu nhạy cảm; không lưu token, cookie hoặc payload người dùng trong báo cáo không được phân quyền.

## 17. Bài tập và đáp án định hướng

### Bài A — Phân biệt MTU interface, PMTU và MSS

**Đề bài:** Máy khách và máy chủ đều có interface MTU 1500. Đường giữa có tunnel hữu dụng chỉ 1440. TCP SYN từ client quảng bá MSS 1460. Hãy cho biết ba giá trị có mâu thuẫn không và giới hạn nào cần được kiểm tra.

**Đáp án định hướng:** Không có mâu thuẫn tự động. Interface hai đầu 1500 vẫn có thể qua path PMTU 1440. Client quảng bá MSS 1460 nói về kích thước TCP data **mà client nhận**, có thể vượt giới hạn packet đi qua tunnel nếu không có PMTU/packetization hoặc clamp phù hợp. Cần kiểm tra chiều dữ liệu, MSS server quảng bá, kích thước IP packet thực và feedback PMTUD.

### Bài B — Tính MSS cơ bản

**Đề bài:** Với L3 MTU 1500, không IP extension/options và TCP header cơ bản 20 byte, hãy tính TCP payload tối đa cho IPv4 và IPv6.

**Đáp án:** IPv4: `1500 - 20 - 20 = 1460` byte. IPv6: `1500 - 40 - 20 = 1440` byte. Đây là phép tính cơ bản; header TCP options hoặc IPv6 extension headers có thể làm payload của packet thực nhỏ hơn.

### Bài C — Linux ping DF

**Đề bài:** `ping -4 -M do -s 1472` tạo IPv4 packet cỡ bao nhiêu khi không có IP options? Nếu muốn thử tổng 1440 byte thì `-s` bao nhiêu?

**Đáp án:** `1472 + 8 + 20 = 1500` byte. Thử tổng 1440 dùng `-s 1412`. Không thể kết luận đường chắc chắn PMTU 1440 chỉ vì ping kích thước này thành công và kích thước kia không trả lời; cần phân biệt Echo filtering, feedback và đường probe.

### Bài D — MSS quảng bá hai hướng

**Đề bài:** Client SYN quảng bá MSS 1460, server SYN-ACK quảng bá MSS 1400. Ai phải xem xét giới hạn 1400 khi gửi TCP data về phía nào?

**Đáp án:** **Client → Server** phải tôn trọng MSS **1400 do server quảng bá**, cùng các giới hạn PMTU/header/flow khác. **Server → Client** có giới hạn quảng bá từ client là **1460**, nhưng sender vẫn phải tuân PMTU thực và các giới hạn khác. MSS không phải một “thỏa thuận 1400 chung cho mọi chiều”.

### Bài E — IPv6 router gặp packet quá lớn

**Đề bài:** Router IPv6 có outgoing link không thể chuyển packet kích thước hiện tại. Có nên để router phân mảnh như IPv4?

**Đáp án:** Không. Router IPv6 **không thực hiện fragmentation dọc đường**; cần gửi ICMPv6 **Packet Too Big (Type 2)** phù hợp để nguồn giảm kích thước hoặc dùng cơ chế packetization của source. Kiểm tra đường trả ICMPv6 và xử lý PMTUD; không chặn toàn bộ ICMPv6.

### Bài F — HTTPS nhỏ thành công, tải lớn treo

**Đề bài:** Cùng endpoint HTTPS, TLS handshake và health check thành công nhưng download lớn qua VPN treo. Có thể kết luận chính xác đó là PMTU black hole không?

**Đáp án:** Chưa. Đây là dấu hiệu đáng điều tra. Thu size threshold, route/tunnel MTU, MSS SYN/SYN-ACK, TCP retransmission, ICMP Frag Needed/PTB, capture hai đầu và log backend/proxy. Nếu gói lớn bị drop và feedback không tới source, mới có cơ sở khẳng định black hole; còn cần loại trừ app/timeout và congestion.

### Bài G — PCAP nhìn thấy gói lớn hơn MTU

**Đề bài:** `tcpdump` ở host Linux hiển thị một TCP packet chiều gửi có `IP length=32000` trong khi NIC MTU 1500. Có chắc card mạng phát một frame vượt MTU?

**Đáp án:** Không. TSO/GSO có thể tạo hình ảnh packet lớn trước phân đoạn, trong khi NIC phát nhiều frames hợp lệ. Kiểm tra offload/điểm capture và capture phía peer hoặc sau segmentation, không thay MTU hoặc tắt offload production theo suy đoán.

### Bài H — MSS clamping sửa TCP, UDP vẫn timeout

**Đề bài:** Sau khi gateway clamp TCP MSS, HTTPS qua TCP/443 ổn nhưng QUIC/UDP/443 vẫn có vấn đề với datagram lớn. Vì sao?

**Đáp án:** UDP/QUIC không dùng TCP MSS option. Cần kiểm tra PMTU và UDP/QUIC packetization, tunnel MTU, ICMP PTB, UDP firewall/NAT, QUIC handshake và server support. Không tiếp tục tăng/giảm TCP MSS để xử lý UDP.

### Bài I — Jumbo MTU trong nội bộ

**Đề bài:** VM có MTU 9000 giao tiếp tốt với một VM cùng subnet, nhưng tới subnet khác qua firewall chỉ 1500 thì data lớn bị lỗi. Có nên cấu hình MTU 9000 trên tất cả VM khác?

**Đáp án:** Không. PMTU phụ thuộc đường đi và PEP có MTU nhỏ nhất; phải xem route/firewall interface, PMTUD feedback, TCP payload thực và điều kiện jumbo end-to-end. Sửa tại đường liên quan theo owner/approval, không mở rộng cấu hình bừa bãi.

### Bài J — Không thấy ICMP PTB trong capture client

**Đề bài:** Capture client có TCP retransmissions của gói lớn nhưng không thấy ICMP Packet Too Big/Fragmentation Needed. Người trực tuyên bố “cloud firewall chắc chắn đã chặn ICMP”.

**Đáp án:** Chưa đủ. ICMP có thể không được router tạo, bị lọc ở chặng khác, không khớp capture filter/interface, bị rate limit hoặc source/route khác. Cần capture và log tại router/tunnel, NAT/return path, đối chiếu packet kích thước lớn thực và feedback. Không mở rule rộng chỉ từ việc thiếu một thông điệp trong một PCAP.

## Checklist điều tra MTU/PMTU/MSS

1. Đã biết **ứng dụng nào lỗi, ở bước DNS/TCP/TLS/HTTP nào và chiều data nào** đang bị ảnh hưởng chưa?
2. Có xác định remote IP thực, IPv4/IPv6, source interface/namespace/VRF, VPN/proxy và thời điểm không?
3. Có phân biệt **interface MTU**, **PMTU theo hướng**, **TCP MSS quảng bá** và **payload thực** không?
4. Đã xem MTU các interface logic liên quan, đặc biệt **tunnel/veth/overlay** thay vì chỉ NIC vật lý chưa?
5. Nếu dùng phép tính MSS, đã xét IP header IPv4/IPv6, extension/options và TCP header thực chưa?
6. Có capture SYN/SYN-ACK để đọc MSS hai chiều, biết MSS clamping đang bật hay không?
7. Có đo packet-size threshold bằng test **hợp lệ, ít gói, read-only** và ghi giới hạn của ICMP probes không?
8. Với IPv4, đã kiểm tra DF và ICMP **Type 3 Code 4 Fragmentation Needed** nếu có chưa?
9. Với IPv6, đã kiểm tra **ICMPv6 Type 2 Packet Too Big** và không kỳ vọng router fragment chưa?
10. Nếu thấy retransmission, có phân biệt PMTU black hole với congestion, policy drop, app/proxy timeout không?
11. Có capture/log từ **hai phía điểm nghi vấn**, so inner/outer tunnel, NAT và chiều về của ICMP/ACK không?
12. Có chú ý NIC **TSO/GSO/GRO/checksum offload** khi đọc các packet có length lạ không?
13. Với QUIC/UDP hoặc DNS UDP, có nhớ **TCP MSS clamping không áp dụng** và cần protocol-valid probes không?
14. Trước thay MTU/MSS/firewall, đã có owner, change approval, baseline, phạm vi, rollback và chỉ số kiểm chứng chưa?
15. Sau thay đổi, đã thử lại **đúng client/request bị lỗi**, kiểm tra tải nhỏ/lớn, IPv4/IPv6, TCP/UDP có liên quan và tác động phụ chưa?

## Ghi nhớ

**Interface MTU là giới hạn tại giao diện; Path MTU là giới hạn của đường đi IP cụ thể; TCP MSS là giới hạn TCP data mà mỗi đầu quảng bá trong handshake.** Ví dụ interface MTU 1500 có thể quảng bá MSS cơ bản 1460 cho IPv4 hoặc 1440 cho IPv6, nhưng đi qua VPN có thể chỉ còn PMTU hữu dụng 1440. Cơ chế PMTUD cần IPv4 Fragmentation Needed hoặc IPv6 Packet Too Big đi về đúng nguồn; nếu feedback bị mất, gói nhỏ có thể qua còn gói lớn bị drop, tạo **PMTU black hole**. Khi chẩn đoán, đo đúng source, route, kích thước, MSS hai chiều và điểm capture; chỉ thay MTU, MSS clamping hoặc chính sách ICMP sau khi có bằng chứng và phương án kiểm chứng/rollback.
