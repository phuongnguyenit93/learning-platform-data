# Đọc Time Exceeded, Destination Unreachable và thông điệp liên quan MTU

Trong **NETWORK_TROUBLESHOOTING**, không phải mọi kết quả `ping` hoặc `traceroute` bất thường đều chứng minh đường mạng hỏng. Một dấu `*` có thể chỉ là router không trả lời probe; ngược lại, một thông điệp ICMP chứa **Type/Code** và phần gói gốc được trích dẫn có thể cho biết router không có đường chuyển tiếp, một bộ lọc từ chối gói hoặc kích thước gói vượt MTU của chặng tiếp theo. Bài học thuộc chương **ICMP và đường đi** này hướng dẫn diễn giải những tín hiệu đó như bằng chứng để khoanh vùng, không dùng chúng như “lệnh phán quyết” về toàn bộ kết nối.

Chủ đề trọng tâm gồm **Time Exceeded**, **Destination Unreachable** và thông điệp báo lỗi liên quan **Maximum Transmission Unit (MTU)** trong ICMPv4/ICMPv6. Ta sẽ kết nối ý nghĩa của chúng với TTL/Hop Limit, traceroute, Path MTU Discovery (PMTUD), TCP/TLS/HTTP, log firewall và packet capture. Mục tiêu là xác định lỗi xuất hiện ở đâu, trên chiều nào và với điều kiện gì, thay vì đổi cấu hình route, firewall hoặc MTU theo phỏng đoán.

> **Về địa chỉ minh họa:** `api.demo.example` là hostname giả định; `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` thuộc các dải TEST-NET dành cho tài liệu; `2001:db8::/32` dành cho ví dụ IPv6. Không thực hiện phép đo ngoài Internet tới các địa chỉ minh họa. Chỉ dùng đích và thiết bị mà bạn được phép kiểm tra; không tạo lưu lượng probe dày đặc.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Phân biệt **ICMP Echo Reply**, **Time Exceeded**, **Destination Unreachable**, **Fragmentation Needed** (IPv4) và **Packet Too Big** (IPv6).
2. Đọc cặp **Type/Code** và dữ liệu gói gốc được trích trong ICMP để biết thông điệp liên quan luồng nào, giao thức nào và chặng nào đã phản hồi.
3. Giải thích vì sao traceroute dùng TTL/Hop Limit tăng dần, vì sao nhiều hop có thể hiển thị `*`, và tại sao hop trả lời ICMP không nhất thiết là điểm chặn lưu lượng ứng dụng.
4. Đối chiếu MTU của link/tunnel, cờ **Don't Fragment (DF)** của IPv4, ICMP báo MTU và cơ chế PMTUD; nhận biết dấu hiệu *PMTU black hole*.
5. Biết khi nào đổi loại probe từ ICMP sang UDP/TCP để **kiểm tra giả thuyết**, đồng thời ghi rõ các đường này có thể chịu chính sách và chọn tuyến khác.
6. Sử dụng Linux/Windows và Wireshark/tcpdump để thu bằng chứng, rồi kết hợp route, DNS, TCP, TLS, HTTP và log thiết bị.
7. Viết kết luận theo phạm vi bằng chứng: điều đã thấy, điều chưa biết và phép đo tiếp theo.

## 2. ICMP làm gì trong chẩn đoán mạng?

**Internet Control Message Protocol (ICMP)** truyền một số tín hiệu điều khiển hoặc báo lỗi cho IP. ICMPv4 được đóng trong IPv4 (protocol number 1); ICMPv6 được đóng trong IPv6 (next header 58). Nó **không phải** lớp vận chuyển thay thế TCP/UDP, và nhiều ứng dụng vẫn hoạt động khi một số phép Echo bị chặn.

Các nhóm thông điệp cần nhớ:

| Nhóm | Tác dụng | Tình huống thường gặp |
| --- | --- | --- |
| **Echo Request / Echo Reply** | Phép thăm dò reachability và RTT theo ICMP | `ping` |
| **Time Exceeded** | TTL/Hop Limit của gói hết trên đường đi; hoặc hết thời gian tái lắp mảnh theo loại/code | `traceroute` khám phá các chặng; routing loop |
| **Destination Unreachable** | Không thể giao gói theo một lý do cụ thể được biểu diễn bằng code | Thiếu route, bị chặn theo policy, cổng UDP không nhận |
| **Fragmentation Needed** (ICMPv4) | Router không thể gửi gói lớn qua chặng kế khi IPv4 DF ngăn chia mảnh | IPv4 PMTUD, tunnel MTU |
| **Packet Too Big** (ICMPv6) | Gói IPv6 lớn hơn MTU chặng kế; router báo để nguồn giảm kích thước | IPv6 PMTUD và đường tunnel |
| **Parameter Problem** | Có vấn đề với một trường/header IP được xử lý | Gói IP/header không hợp lệ; xem Type/Code cụ thể |

**Điểm quan trọng:** `ping` thành công chỉ chứng minh Echo cho một đường/đích ở thời điểm đó đã nhận được phản hồi. `ping` thất bại có thể do Echo Request bị lọc, Echo Reply bị lọc, timeout, đích không trả lời, mất route hoặc host đang bận. Không dùng một phép ping để khẳng định TCP/443 hoặc HTTPS đã hỏng.

### 2.1. Một ICMP error thường kèm dấu vết của gói gây lỗi

ICMP error mang thông tin lỗi và **trích lại phần đầu của gói IP ban đầu** để máy nguồn liên hệ lỗi với luồng/ứng dụng đang chạy. Trong ICMPv4, thông điệp lỗi truyền thống chứa IP header gốc và ít nhất 8 byte dữ liệu gốc; định dạng mở rộng có thể đưa thêm thông tin. ICMPv6 thường trích càng nhiều gói gây lỗi càng tốt trong giới hạn kích thước thông điệp.

Khi phân tích gói, ghi:

- **IP nguồn của thông điệp ICMP**: interface/router/host đã tạo phản hồi theo đường trở về; địa chỉ hiển thị không phải lúc nào cũng là interface nhận gói gây lỗi.
- **Type và Code**: xác định ngữ nghĩa chính xác, đặc biệt vì một Type có nhiều Code.
- **Trường MTU** nếu có: MTU chặng kế được báo (IPv4 Type 3/Code 4 hoặc IPv6 Type 2).
- **Quoted inner IP header**: source/destination, protocol, TTL/Hop Limit còn trong gói gốc và nhận dạng fragment khi phù hợp.
- **Quoted UDP/TCP ports hoặc ICMP Echo identifier/sequence** nếu phần trích dẫn đủ: liên kết thông điệp với probe cụ thể.
- **Timestamp, interface, vị trí bắt** và việc có NAT/tunnel hay không.

Nếu thiếu phần gói trích dẫn hoặc NAT đã sửa tuple, không nên nối một ICMP error với request ứng dụng chỉ vì chúng xảy ra cùng giây.

## 3. Bảng tham chiếu ICMPv4: Type và Code

Các cặp mã sau đặc biệt hữu ích khi đọc log và Wireshark:

| ICMPv4 Type | Code | Tên/diễn giải | Định hướng kiểm tra |
| ---: | ---: | --- | --- |
| **0** | 0 | Echo Reply | Phản hồi `ping` đến đúng đích/đường quan sát |
| **8** | 0 | Echo Request | Probe từ nguồn |
| **11** | **0** | Time Exceeded: TTL exceeded in transit | Router đã nhận probe có TTL hết; có thể là hop của traceroute hoặc loop |
| **11** | **1** | Time Exceeded: fragment reassembly time exceeded | Một thiết bị không tái lắp đủ fragment trong hạn; khác TTL hết |
| **3** | **0** | Destination Unreachable: network unreachable | Không có đường đến mạng theo góc nhìn nơi phát error; xem route/policy |
| **3** | **1** | Destination Unreachable: host unreachable | Không giao được đến host/next hop; có thể liên quan neighbor hoặc route |
| **3** | **2** | Destination Unreachable: protocol unreachable | Đích không hỗ trợ protocol theo thông điệp nhận được |
| **3** | **3** | Destination Unreachable: port unreachable | Thường gặp khi UDP probe đến host mà không có listener trên port |
| **3** | **4** | Destination Unreachable: fragmentation needed and DF set | Gói IPv4 lớn hơn MTU chặng kế, DF không cho router chia mảnh |
| **3** | **9/10/13** | Các mã về mạng/host bị cấm theo policy, communication administratively prohibited | Xem firewall/ACL, rule và nguồn phát ICMP |

Đây là **ý nghĩa giao thức**, không bảo đảm mỗi router/OS/firewall sẽ phát đúng một loại lỗi trong mọi tình huống. Nhiều thiết bị **drop im lặng**, hạn chế tốc độ phản hồi ICMP hoặc thay đổi cách biểu diễn log. `Host unreachable` cũng không đủ để biết chính xác switch, ARP, host firewall hay một router trước đó gây ra tình trạng.

### 3.1. Time Exceeded IPv4 Type 11/Code 0

Khi router chuyển tiếp IPv4, nó giảm TTL. Nếu TTL sẽ hết trước khi chuyển gói tiếp, router loại gói và thông thường có thể gửi **ICMPv4 Time Exceeded, Type 11/Code 0** về nguồn (nếu không bị policy/rate limit chặn). Đây là nền tảng của phép traceroute.

Ví dụ giả định:

```text
IP source of ICMP: 192.0.2.1
ICMP type=11, code=0: Time to live exceeded in transit
Quoted packet: 10.24.8.42:45001 -> 198.51.100.20:33435 UDP
```

Điều biết được: router có địa chỉ nguồn ICMP `192.0.2.1` đã phát tín hiệu TTL hết cho gói trích dẫn đó. **Không biết** từ thông điệp này rằng router đó làm mất tất cả traffic TCP/443 hoặc rằng chặng kế tiếp bị hỏng.

### 3.2. Destination Unreachable IPv4 Type 3/Code 3

Một công cụ traceroute kiểu **UDP** thường gửi probe tới những cổng UDP đích mà ứng dụng không lắng nghe. Khi gói tới host đích và không có listener ở cổng đó, host có thể trả **Port Unreachable, Type 3/Code 3**. Trong bối cảnh này, đó là một **tín hiệu đạt đích** chứ không tự là sự cố.

Trái lại, nếu đang kiểm tra dịch vụ **UDP thực sự** với cổng đã quy định, Port Unreachable gợi ý cổng không có listener hoặc có thiết bị chủ động từ chối. Cần đối chiếu IP nguồn của ICMP, gói được quote và log/ACL trước khi xác định.

### 3.3. Fragmentation Needed IPv4 Type 3/Code 4

Nếu router sắp chuyển một gói IPv4 lớn hơn MTU egress và gói mang **DF=1**, nó không được chia mảnh như trường hợp DF không đặt, nên loại gói và có thể trả **Type 3/Code 4**. Thông điệp có thể chứa **Next-Hop MTU** để nguồn giảm kích thước.

Giới hạn thực tế: một số thiết bị cũ có thể không điền MTU hữu ích hoặc ICMP bị chặn. Khi thấy Type 3/Code 4, đọc cả MTU, quoted packet, source/error interface và thời điểm; đừng kết luận “đường đã fix” chỉ vì giảm một tham số MSS tạm thời.

## 4. Bảng tham chiếu ICMPv6: khác biệt phải nhớ

ICMPv6 sử dụng **bộ số Type/Code khác ICMPv4**. Ví dụ, Type 3 trong ICMPv6 là **Time Exceeded**, không phải Destination Unreachable như ICMPv4.

| ICMPv6 Type | Code | Tên/diễn giải | Gợi ý |
| ---: | ---: | --- | --- |
| **128** | 0 | Echo Request | `ping -6` |
| **129** | 0 | Echo Reply | Đích trả lời Echo |
| **3** | **0** | Time Exceeded: Hop Limit exceeded in transit | Hop Limit hết trên đường |
| **3** | **1** | Time Exceeded: fragment reassembly time exceeded | Tái lắp IPv6 fragment không đủ trong hạn |
| **1** | **0** | Destination Unreachable: no route to destination | Thiếu route hoặc lý do định tuyến liên quan |
| **1** | **1** | Communication administratively prohibited | Bị từ chối theo chính sách ở điểm phát thông điệp |
| **1** | **2** | Beyond scope of source address | Phạm vi địa chỉ nguồn không phù hợp |
| **1** | **3** | Address unreachable | Không đưa được gói tới địa chỉ đích |
| **1** | **4** | Port unreachable | Đích UDP không nhận trên port hoặc trường hợp tương đương |
| **2** | **0** | Packet Too Big | Gói lớn hơn MTU egress; chứa giá trị MTU được báo |
| **4** | thay đổi | Parameter Problem | Có vấn đề với header/trường được chỉ ra |

**IPv6 router không chia mảnh gói đang chuyển tiếp.** Khi gói quá lớn, router gửi **Packet Too Big** (nếu có thể), còn host nguồn chịu trách nhiệm điều chỉnh kích thước và có thể dùng IPv6 Fragment header khi cần. IPv6 cũng phụ thuộc ICMPv6 cho **Neighbor Discovery** và các chức năng đường đi; chặn toàn bộ ICMPv6 có thể làm hỏng IPv6 nghiêm trọng, không chỉ ảnh hưởng ping.

### 4.1. Cùng chữ “unreachable”, Type khác hẳn

- IPv4 `Destination Unreachable: Type 3`.
- IPv6 `Destination Unreachable: Type 1`.
- IPv4 `Time Exceeded: Type 11`.
- IPv6 `Time Exceeded: Type 3`.
- IPv4 báo MTU: `Type 3/Code 4`.
- IPv6 báo MTU: `Type 2/Code 0`.

Khi viết filter Wireshark, phải kiểm tra **IPv4 hay IPv6 trước**, nếu không rất dễ đọc sai một Type hoặc lọc nhầm.

## 5. TTL/Hop Limit và cơ chế traceroute

`traceroute` không có một giao thức dữ liệu duy nhất. Ý tưởng chung là gửi loạt probe có **TTL (IPv4)** hoặc **Hop Limit (IPv6)** bắt đầu từ 1, rồi tăng dần:

1. TTL/Hop Limit = 1: router đầu tiên cần chuyển tiếp probe sẽ giảm TTL/Hop Limit và có thể trả Time Exceeded.
2. TTL/Hop Limit = 2: nếu đi qua router thứ nhất, router thứ hai có thể trả Time Exceeded.
3. Tiếp tục tăng đến khi công cụ thấy dấu hiệu **đã tới đích** hoặc hết giới hạn số hop/thời gian.
4. Mỗi dòng có thể có nhiều probe, mỗi probe có thời gian khứ hồi **RTT của phản hồi ICMP/đích**, không phải “độ trễ xử lý riêng của hop”.

```mermaid
sequenceDiagram
    participant C as Client
    participant R1 as Router R1
    participant R2 as Router R2
    participant S as Server
    C->>R1: Probe TTL=1
    R1-->>C: ICMP Time Exceeded
    C->>R1: Probe TTL=2
    R1->>R2: Forward (TTL giảm)
    R2-->>C: ICMP Time Exceeded
    C->>R1: Probe TTL=3
    R1->>R2: Forward
    R2->>S: Deliver
    S-->>C: Echo Reply / Port Unreachable / TCP reply tùy kiểu probe
```

**Traceroute thường gặp theo nền tảng:**

| Công cụ/kiểu | Probe gửi đi | Tín hiệu có thể dùng nhận biết đích |
| --- | --- | --- |
| Linux `traceroute` mặc định phổ biến | UDP tới dải cổng cao (tùy bản build) | ICMPv4 Port Unreachable hoặc tín hiệu kết thúc tương ứng |
| Linux `traceroute -I` | ICMP Echo | ICMP Echo Reply |
| Linux `traceroute -T -p 443` | TCP probe tới port 443 | TCP SYN-ACK/RST hoặc phản hồi phù hợp tùy công cụ |
| Windows `tracert` | ICMP Echo với TTL/Hop Limit tăng dần | Echo Reply |
| `tracepath` trên Linux | Thường dùng UDP và xử lý lỗi socket để dò path/PMTU | Thông điệp ICMP/error từ kernel, tùy hệ thống |

Từng kiểu probe có thể khớp **firewall rule, ECMP hash, NAT mapping và chính sách QoS khác nhau**. TCP traceroute tới port 443 gần luồng HTTPS hơn UDP traceroute mặc định, nhưng vẫn chưa tương đương một phiên TLS/HTTP hoàn chỉnh. Nếu có proxy, việc thử ứng dụng HTTP thực tế có thể đi đường khác với probe IP trực tiếp.

## 6. Đọc kết quả traceroute: mỗi hop nói gì?

Ví dụ **giả định**:

```text
traceroute to 198.51.100.20, 30 hops max
 1  10.24.8.1        1.2 ms   1.1 ms   1.3 ms
 2  192.0.2.1        4.7 ms   5.2 ms   5.0 ms
 3  *                *        *
 4  203.0.113.9     22.9 ms  23.7 ms  23.0 ms
 5  198.51.100.20   29.0 ms  29.4 ms  29.2 ms
```

**Có thể kết luận:**

- Probe theo TTL/Hop Limit đã nhận phản hồi phù hợp từ những router được liệt kê.
- Hop 3 không trả lời trong thời hạn của ba probe đó; lý do **chưa được xác định**.
- Vẫn thấy hop 4 và tín hiệu đích hop 5, nên hop 3 **không thể bị xem là đã chặn toàn bộ các probe** của lần chạy giả định.

**Không thể kết luận:**

- “Hop 3 mất gói 100% cho ứng dụng”: ICMP Time Exceeded gửi tới control plane của router thường bị lọc/hạn chế tốc độ riêng với forwarding plane.
- “Hop 4 thêm đúng 18 ms xử lý”: RTT ở hop 4 và hop 2 là hai phép đo khứ hồi độc lập, có thể đi đường trả lời khác nhau.
- “Đường đi chắc chắn cố định”: ECMP/per-packet load balancing, NAT, policy và thay đổi tuyến có thể khiến probe khác nhau qua router khác.
- “Đích trả lời ICMP nghĩa là TCP/443 khỏe”: phải thử TCP/TLS/HTTP thực tế.

### 6.1. Khi dấu `* * *` ở cuối đường

Nếu traceroute dừng tại nhiều dòng `*` và không bao giờ hiện đích, có thể gói bị chặn ở đường đi, **hoặc** đường về của ICMP bị chặn, host đích không tạo phản hồi, tunnel che hop, TTL limit chưa đủ, route bất đối xứng, MPLS hay ICMP bị rate-limit. Cần một phép thử tới **dịch vụ thật** và bằng chứng từ hai phía ranh giới nghi ngờ.

### 6.2. Khi một hop báo “unreachable”

Một dòng hiển thị dấu chú thích như `!H` (host unreachable), `!N` (network unreachable), `!X` (administratively prohibited) trong một số bản `traceroute` cung cấp tín hiệu hữu ích. **Cú pháp hiển thị không đồng nhất giữa các triển khai**: phải đọc help/manual của bản đang dùng và, nếu cần, xác nhận **ICMP Type/Code** trong pcap.

Một router phát `Network Unreachable` cho một probe cụ thể không có nghĩa mọi host hoặc mọi giao thức trên đích đều unreachable; có thể khác nguồn, policy, bảng route, VRF hoặc thời điểm.

## 7. Time Exceeded: dấu hiệu TTL hết, vòng lặp hay timeout tái lắp?

### 7.1. TTL/Hop Limit hết bình thường do traceroute

Trong traceroute, TTL/Hop Limit được đặt **cố ý thấp** để router ở chặng tương ứng phát Time Exceeded. Đây là hành vi được mong đợi. Không tạo ticket “Router R1 làm rớt gói” chỉ vì nó trả Time Exceeded cho probe TTL=1.

### 7.2. TTL/Hop Limit hết với lưu lượng ứng dụng thật

Nếu ứng dụng TCP/UDP phát gói có TTL ban đầu bình thường, nhưng router gần cuối gửi **Time Exceeded** lặp lại cho chính luồng ứng dụng, nên kiểm tra:

- **Routing loop:** hai hoặc nhiều router chuyển tiếp gói qua lại khiến TTL/Hop Limit giảm đến 0.
- **Đường đi quá dài** hoặc TTL/Hop Limit ban đầu bị cấu hình bất thường.
- **Policy-based routing, route recursion hoặc overlay/tunnel** khiến gói đi qua nhiều vòng.
- **Route flap/ECMP** tạo đường thay đổi hoặc loop gián đoạn.

Ví dụ tuyến vòng lặp:

```mermaid
flowchart LR
    C[Client C] --> R1[Router R1]
    R1 --> R2[Router R2]
    R2 --> R3[Router R3]
    R3 -. route nhầm về R2 .-> R2
    R3 --> S[Đích dự kiến]
```

Khi thấy các địa chỉ router lặp lại trong traceroute, đó là **gợi ý routing loop**. Nhưng việc lặp IP cũng có thể do cách MPLS/tunnel hiển thị, probe đi nhiều đường khác nhau hoặc interface sử dụng chung địa chỉ; cần đối chiếu route/FIB ở các hop, TTL còn lại, log định tuyến và pcap trước khi khẳng định loop.

### 7.3. Reassembly timeout khác TTL transit

`ICMPv4 Type 11/Code 1` và `ICMPv6 Type 3/Code 1` là lỗi **fragment reassembly time exceeded**. Chúng liên quan việc bên nhận/tái lắp không tập hợp đủ fragment trong hạn. Chúng **không phải** bằng chứng một router giảm TTL xuống 0.

Để tìm nguyên nhân, kiểm tra fragment ID/offset, đường đi không đồng nhất, mất fragment, firewall xử lý fragment, MTU/encapsulation và log ở bên nhận. Không tự tăng TTL để “sửa” lỗi reassembly.

## 8. Destination Unreachable: xác định loại “không thể tới”

Nghe từ “unreachable” dễ khiến người điều tra lập tức đổ lỗi cho định tuyến, nhưng **Type/Code và nguồn phát** có thể chỉ các nguyên nhân rất khác:

### Trường hợp A: network/host/address unreachable

- Router có thể thiếu route tới prefix đích hoặc next hop.
- Neighbor/ARP/ND của bước chuyển tiếp có thể thất bại.
- Policy/VRF, route blackhole/reject, interface down hoặc mạng bị phân đoạn có thể liên quan.
- Một router trung gian có route khác máy nguồn hoặc đã thay route giữa hai phép đo.

**Bước kiểm:** thu `ip route get`, bảng route/rule, neighbor table và log trên thiết bị phát ICMP; so source, destination, interface vào, VRF và timestamp. Nếu IPv6 báo `address unreachable`, xem ND và route chiều liên quan; đừng tự coi nó giống chính xác IPv4 `host unreachable` ở mọi nền tảng.

### Trường hợp B: communication administratively prohibited

Một firewall/router có thể từ chối theo ACL và phát thông điệp ICMP **administratively prohibited**. Đây là dấu hiệu của chính sách ở điểm gửi ICMP, không chứng minh chính sách đó là sai; mạng có thể chủ động ngăn luồng theo thiết kế.

**Bước kiểm:** đối chiếu rule ID/zone/source/destination/protocol/time trong log firewall. Chỉ đề xuất thay policy sau khi xác minh yêu cầu truy cập được phép và chủ sở hữu chính sách chấp thuận.

### Trường hợp C: port unreachable

Với UDP, nếu không có listener ở port đích, host thường có thể gửi ICMP port unreachable. Trong **UDP traceroute**, đó là dấu hiệu **đã tới đích**; trong kiểm tra dịch vụ DNS/QUIC/ứng dụng UDP, nó có thể báo service không lắng nghe hoặc từ chối. Với TCP, cổng đóng thường phản hồi **TCP RST** thay vì ICMP port unreachable. Cần nhìn giao thức của **gói được quote**, không gán chung tất cả “port closed” thành một loại ICMP.

### Trường hợp D: drop im lặng

Nếu firewall chặn nhưng không gửi ICMP, client chỉ thấy timeout. **Không có ICMP** không chứng minh không có firewall; cũng không chứng minh thiếu route. Trái lại, có ICMP error không tự chứng minh ứng dụng luôn lỗi vì các luồng khác có thể đi đường/policy khác.

## 9. MTU, IP packet và ý nghĩa của “quá lớn”

**MTU (Maximum Transmission Unit)** là kích thước tối đa của gói tầng mạng mà một liên kết/interface có thể truyền theo định nghĩa công nghệ đó, thường xét theo byte của **IP packet**, không phải “HTTP body tối đa”. Ethernet thông dụng có IP MTU 1500 byte, nhưng VLAN/tunnel/IPsec/VPN, PPPoE, overlay và policy vận hành có thể dẫn tới path MTU nhỏ hơn.

**Path MTU (PMTU)** cho một chiều đường truyền là giới hạn có thể vận chuyển dọc tuyến đó, phụ thuộc các chặng và encapsulation. PMTU **không nhất thiết bằng nhau giữa hai chiều** hay giữa hai cặp nguồn–đích. Khi route đổi, PMTU cũng có thể đổi.

Giả định IPv4 không có IP options, ICMP Echo dùng header ICMP 8 byte và IP header 20 byte, MTU của đường là 1500:

\[
\text{ICMP Echo payload tối đa không cần fragmentation} = 1500 - 20 - 8 = 1472\ \text{byte}.
\]

Khi dùng Linux `ping -s 1472`, tham số `-s` là số byte **payload Echo**, không phải MTU. Trên Windows `ping -l 1472` cũng là độ dài dữ liệu Echo; phải xét DF nếu muốn thử đường không chia mảnh. **Không dùng số 1472 như ngưỡng chung**: IPv6 có IP header 40 byte, tunnel có overhead, IPv4 có thể có options, và path có thể nhỏ hơn 1500.

### 9.1. IPv4: DF và fragmentation

IPv4 cho phép chia mảnh tại router trong những trường hợp gói **không đặt DF**, nhưng fragmentation có thể gây mất hiệu năng và nhạy với việc mất một fragment. Với DF=1, router không chia mảnh; khi gói vượt MTU của chặng ra, router có thể gửi **Fragmentation Needed, Type 3/Code 4** về nguồn.

Ví dụ một gói IP tổng dài 1500 byte đi vào tunnel có MTU hữu dụng 1400 byte:

```text
Client -> Router/tunnel gateway: IPv4 packet 1500 B, DF=1
Gateway -> đường ra: MTU cho inner IPv4 chỉ 1400 B
Gateway: không thể chuyển tiếp nguyên gói, không được fragment
Gateway -> Client: ICMPv4 Type 3/Code 4, Next-Hop MTU=1400 (nếu có)
Client: giảm kích thước IP packet/PMTU được sử dụng
```

ICMP error có thể **không đến được nguồn** do ACL/rate limit, NAT hoặc đường về. Khi đó luồng nhỏ vẫn hoạt động, luồng lớn lặp lại timeout: đây là dấu hiệu điển hình của **PMTU black hole**, nhưng còn cần kiểm tra pcap và các nguyên nhân khác.

### 9.2. IPv6: Packet Too Big là cơ chế bắt buộc của đường đi

Router IPv6 **không phân mảnh** gói quá lớn để chuyển tiếp. Khi chiều dài gói vượt MTU của link ra, nó gửi **ICMPv6 Type 2/Code 0 – Packet Too Big** và nêu MTU tương ứng (trong phạm vi cho phép). Host nguồn dùng thông tin này để giảm kích thước các gói tiếp theo.

**IPv6 yêu cầu đường link hỗ trợ MTU tối thiểu 1280 byte**, trừ các cơ chế thích nghi/đóng gói đặc biệt của lớp bên dưới. Đừng suy rằng “mọi IPv6 tunnel có thể gửi nguyên gói 1500 byte” chỉ vì interface Ethernet bên ngoài báo MTU 1500. Cần xét overhead IPv6, IPsec/UDP/tunnel và MTU inner/outer thực.

ICMPv6 Packet Too Big có vai trò thực tế lớn đối với PMTUD. Chặn toàn bộ ICMPv6, nhất là Type 2, có thể khiến **TCP handshake thành công nhưng TLS/HTTP payload lớn bị treo**. Firewall bảo mật nên thực hiện lọc phù hợp theo chính sách, không dùng “deny mọi ICMPv6” như giả định an toàn.

## 10. Path MTU Discovery: điều kiện để hoạt động

PMTUD cổ điển vận hành theo ý tưởng: máy nguồn gửi gói với kích thước dự kiến; nếu một hop không chuyển tiếp nổi, hop phát thông điệp cho biết giới hạn; nguồn cập nhật PMTU và gửi gói nhỏ hơn.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as VPN / Router có MTU nhỏ
    participant S as Server
    C->>R: IP packet lớn (IPv4 DF=1 hoặc IPv6)
    Note over R: MTU egress không đủ
    R-->>C: ICMPv4 Frag Needed hoặc ICMPv6 Packet Too Big
    C->>R: IP packet nhỏ hơn
    R->>S: Forward thành công nếu route/policy hợp lệ
    S-->>C: Phản hồi theo đường về
```

Trong thực tế, có các biến thể như **Packetization Layer PMTUD (PLPMTUD)**, dùng tín hiệu ở tầng vận chuyển/ứng dụng để dò kích thước gói mà không chỉ phụ thuộc vào ICMP. Ví dụ một số triển khai TCP có cơ chế dò MTU khi nghi black hole. Không xem việc không nhìn thấy ICMP là bằng chứng ứng dụng **không** đang tự điều chỉnh kích thước.

### 10.1. TCP MSS không bằng MTU

**TCP Maximum Segment Size (MSS)** là kích thước tối đa **TCP payload** được quảng bá khi bắt tay TCP. Với IPv4 không options và TCP header cơ bản 20 byte:

\[
\text{MSS lý thuyết với MTU 1500} = 1500 - 20 - 20 = 1460\ \text{byte}.
\]

Với IPv6 cơ bản, không extension headers và TCP header 20 byte:

\[
\text{MSS lý thuyết với MTU 1500} = 1500 - 40 - 20 = 1440\ \text{byte}.
\]

Trong tunnel, MSS hữu dụng có thể thấp hơn vì IPsec/UDP/encapsulation tạo overhead. **MSS clamping** trên gateway có thể giúp luồng TCP phù hợp PMTU theo thiết kế, nhưng không tự xử lý mọi traffic UDP/QUIC, và không thay thế cấu hình MTU, PMTUD hoặc xử lý route đúng. Không nhập các số 1460/1440 cố định vào mọi hệ thống mà không đo path và phiên TCP thực.

### 10.2. Triệu chứng giúp nghi MTU thay vì DNS hoặc route

| Quan sát | Nghi vấn hợp lý | Phép đo bổ sung |
| --- | --- | --- |
| DNS phân giải bình thường, TCP SYN/SYN-ACK thành công, request nhỏ trả `200` nhưng response lớn treo | PMTU black hole, loss trên gói lớn, policy giữa đường | Pcap kích thước packet/DF, ICMP Frag Needed/PTB, MSS, path MTU |
| IPv4 có ICMP Type 3/Code 4 kèm MTU thấp | Chặng báo không thể forward gói DF lớn | Quoted tuple, MTU egress, tunnel overhead và nguồn ICMP |
| IPv6 có Type 2/Code 0 | Chặng báo Packet Too Big | Quoted IPv6 packet, reported MTU, ICMPv6 firewall |
| Ping payload nhỏ tốt, payload lớn với DF thất bại | Có khả năng ngưỡng kích thước trên đường | Phân biệt thông báo lỗi tại local hay remote; đối chiếu TCP |
| Chỉ tunnel VPN bị, LAN nội bộ tốt | Tunnel overhead/PMTU hoặc policy riêng của VPN | So MTU inner/outer, SA, pcap hai phía |
| Chỉ QUIC/UDP payload lớn lỗi, TCP ổn | PMTU cho UDP hoặc policy/rate limit theo protocol | UDP/QUIC packet capture, ICMP báo MTU, logs |
| TCP retransmission tăng với payload lớn | Mất packet hoặc ack trong điều kiện hiện tại | Pcap hai phía; không quy nguyên nhân chỉ từ retransmission |

## 11. Thực hành trên Linux: traceroute, tracepath và ping DF

Chỉ chạy các phép đo dưới đây tới endpoint lab/thiết bị được phép. Một số gói công cụ (như `traceroute`, `tracepath`, `tcpdump`) có thể chưa được cài; cú pháp có thể khác tùy hệ điều hành và bản build.

### 11.1. Kiểm tra route và nguồn trước khi probe

```bash
# Xem mạng và route cục bộ; lệnh này không gửi probe
ip -br addr
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:100::20
```

`ip route get` giúp biết interface/IP nguồn dự kiến theo quyết định kernel **cục bộ**, chưa chứng minh gói tới đích, chưa kiểm tra ACL của router ngoài. Nếu client có VPN/proxy/VRF hoặc nhiều bảng route, cần xác định đúng ngữ cảnh nguồn thật.

### 11.2. So ba loại traceroute

```bash
# UDP traceroute (thường mặc định trên Linux)
traceroute -n -m 20 -w 2 198.51.100.20

# ICMP Echo traceroute
traceroute -I -n -m 20 -w 2 198.51.100.20

# TCP traceroute dùng cổng HTTPS khi công cụ/bản build hỗ trợ
traceroute -T -p 443 -n -m 20 -w 2 198.51.100.20
```

`-n` tránh reverse-DNS để không lẫn thời gian tra tên với kết quả probe. `-m 20` giới hạn số hop; `-w 2` giới hạn thời gian chờ theo cách triển khai. Dùng số lần thử và tốc độ vừa đủ; nhiều thiết bị giới hạn ICMP control plane. Các tùy chọn `-T`/`-I` có thể cần quyền hoặc không có trên một số bản `traceroute`; kiểm tra help tại máy.

Nếu UDP traceroute bị dừng nhưng TCP probe tới port được phép xuất hiện thêm hop/đích, đó là bằng chứng **các kiểu probe bị xử lý khác**, không tự chứng minh mọi UDP bị chặn hoặc mạng hỏng. Đối chiếu policy và thực hiện HTTPS thực tế.

### 11.3. Tracepath để quan sát dấu hiệu PMTU

```bash
# Khi tracepath có sẵn, tool có thể hiển thị pmtu và các thay đổi
tracepath -n 198.51.100.20
```

`tracepath` thường dùng cơ chế nhận lỗi mạng từ hệ điều hành để suy đường đi/PMTU. Các giá trị hiển thị **không chắc đã là MTU toàn bộ đường** nếu ICMP lỗi bị lọc, tunnel có đường riêng, route không đối xứng hoặc probe không tới đích. Ghi output thô và so với gói thực.

### 11.4. Thử DF với IPv4 có kiểm soát

```bash
# Các phép thử chỉ minh họa trên mạng lab có quyền
# -s: payload ICMP Echo, không phải kích thước toàn bộ IP packet
ping -4 -c 3 -M do -s 1200 198.51.100.20
ping -4 -c 3 -M do -s 1400 198.51.100.20
ping -4 -c 3 -M do -s 1472 198.51.100.20
```

Trên Linux, `-M do` yêu cầu không cho IP fragmentation cho probe IPv4 theo lựa chọn `ping`/kernel. Nếu local interface/route đã biết MTU thấp hơn gói thử, hệ điều hành **có thể trả lỗi ngay tại máy nguồn** trước khi gói được gửi; đó không phải bằng chứng router xa đã gửi ICMP. Nếu router trung gian nhận gói DF quá lớn, ICMP Type 3/Code 4 có thể quay lại; nếu ICMP bị chặn, chỉ thấy timeout.

**Không dùng “1472 thành công, 1473 thất bại” để đoán MTU chính xác nếu chưa kiểm tra** IP options, tunnel, IPv6, local error, ICMP policy và đường về. Các probe khác loại hoặc thay đổi kích thước có thể được xử lý/ECMP khác nhau.

### 11.5. Thử IPv6 riêng

```bash
ping -6 -c 3 2001:db8:100::20
traceroute -6 -n -m 20 -w 2 2001:db8:100::20

# Payload ví dụ, không dùng làm ngưỡng chung; tham số thay đổi theo ping
ping -6 -c 3 -s 1200 2001:db8:100::20
```

Đừng suy từ kết quả IPv4 sang IPv6: route, prefix, ICMPv6 security policy, ND và PMTUD riêng biệt. Khi không có IPv6 route hoặc dịch vụ không hỗ trợ IPv6, phép thử IPv6 thất bại là điều cần được diễn giải theo thiết kế, không tự chứng minh lỗi.

## 12. Windows: tracert, ping với DF, pathping

Trên Windows PowerShell hoặc Command Prompt, các lệnh chỉ mang tính minh họa tới đích được phép:

```powershell
# Xem đường đi IPv4 bằng ICMP Echo và TTL tăng dần
tracert -d -4 198.51.100.20

# Xem đường IPv6 riêng nếu cấu hình có IPv6 hoạt động
tracert -d -6 2001:db8:100::20

# Payload ICMPv4 1200/1400/1472 B và đặt DF
ping -4 -f -l 1200 198.51.100.20
ping -4 -f -l 1400 198.51.100.20
ping -4 -f -l 1472 198.51.100.20

# Tổng quan đường và phản hồi ICMP theo từng hop;
# cân nhắc thời lượng/khối lượng probe của công cụ trong môi trường thật
pathping -n 198.51.100.20
```

`tracert -d` bỏ tra cứu reverse DNS, `-4/-6` chọn họ IP. Windows `tracert` mặc định dùng ICMP Echo; nó có thể khác Linux UDP traceroute. `ping -f` (DF) là tùy chọn **IPv4**, không áp dụng tương đương cho IPv6; `-l` là kích thước **payload Echo**, không phải MTU.

`pathping` gửi nhiều ICMP probe theo thời gian để tạo thống kê; có thể gây tải không cần thiết hoặc cho kết quả sai lệch do router rate-limit phản hồi cho chính mình. Chỉ số loss ở một hop trung gian khi **các hop phía sau vẫn phản hồi tốt** không chứng minh chặng đó làm mất traffic được forward.

Để đối chiếu dịch vụ TCP/443:

```powershell
Test-NetConnection 198.51.100.20 -Port 443
curl.exe -v --connect-timeout 3 --max-time 10 https://api.demo.example/health
```

`Test-NetConnection` kiểm tra kết nối TCP tới IP/port; không xác minh TLS/HTTP. `curl.exe` sử dụng hostname trong URL, có thể phân giải đến **IP khác** `198.51.100.20`. Nếu muốn so trực tiếp, phải ghi DNS/IP peer hoặc dùng tùy chọn chọn IP có kiểm soát như `curl --resolve` cho hostname và port phù hợp.

## 13. Packet capture: nhận diện đúng Type/Code và gói bị báo lỗi

Khi text output của `traceroute` không đủ, hãy bắt ICMP tại **máy nguồn** và, nếu được phép, **hai phía router/tunnel nghi ngờ**. Bắt gói phù hợp còn giúp thấy source IP thực và gói gốc được quote trong ICMP.

### 13.1. Bắt ở Linux bằng tcpdump

```bash
# Thay eth0 bằng interface thực; -s 0 giữ đủ gói để đọc phần quoted
sudo tcpdump -i eth0 -nn -vv -s 0 -w icmp-diagnostics.pcap \
  '(icmp or icmp6)'
```

Đây là **capture filter BPF**. Nếu cần ghép ICMP error với probe TCP/443, ở cửa sổ tái hiện ngắn có thể bắt cả lưu lượng tới đích:

```bash
sudo tcpdump -i eth0 -nn -s 0 -w path-and-service.pcap \
  '(icmp or icmp6 or (host 198.51.100.20 and tcp port 443))'
```

Trong môi trường có NAT, proxy hoặc nhiều IP đích, bộ lọc trên có thể **bỏ sót** gói thực sau dịch địa chỉ; hãy xác định địa chỉ tại từng điểm đo. Khi capture ở tunnel, cần phân biệt **inner packet** và **outer encapsulation**. Đôi khi điểm bắt trên NIC chỉ thấy packet trước/sau offload nên không phản ánh nguyên vẹn trạng thái trên dây.

Gói ICMP quote có thể chứa IP nội bộ và nhận dạng phiên; pcap và verbose log có thể nhạy cảm. Chỉ bắt trên hệ thống được phép, giới hạn thời gian, lưu trữ an toàn và loại bỏ dữ liệu nhận dạng/bí mật khi chia sẻ.

### 13.2. Wireshark display filters

```text
# ICMPv4
icmp
icmp.type == 11 && icmp.code == 0
icmp.type == 11 && icmp.code == 1
icmp.type == 3
icmp.type == 3 && icmp.code == 3
icmp.type == 3 && icmp.code == 4

# ICMPv6
icmpv6
icmpv6.type == 3 && icmpv6.code == 0
icmpv6.type == 1
icmpv6.type == 2 && icmpv6.code == 0

# Khi cần so với TCP probe
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.analysis.retransmission
```

Các dòng `#` trong khối trên chỉ là **chú giải để người đọc chọn một filter**, không phải bắt buộc nhập cùng cả khối vào thanh display filter. Filter hiển thị của Wireshark khác capture filter của tcpdump. Trường có thể thay đổi theo phiên bản dissector và kiểu gói; kiểm tra trường thực mà Wireshark hiển thị.

Mở một gói ICMP error và chú ý:

1. **Outer IP source/destination**: thiết bị nào phát thông điệp tới nguồn probe?
2. **ICMP Type/Code**: TTL expired, unreachable cụ thể hay MTU?
3. **Reported MTU** (nếu có) và có hợp lý với link/tunnel thực tế không?
4. **Original/quoted IPv4 hoặc IPv6 packet**: đích cuối là ai, proto TCP/UDP/ICMP, port hoặc Echo ID?
5. **Thời gian**: error có khớp một probe đã ghi nhận trước đó không?
6. **Điểm đo**: error đã đi tới client chưa; phía router/đích có phát thông điệp không?

Nếu packet quote chỉ chứa header và một phần rất ngắn của payload, không phải lúc nào cũng đọc được toàn bộ TCP options, TLS hoặc request ứng dụng. Chỉ suy luận theo trường thực có mặt.

## 14. Đối chiếu log router/firewall với ICMP

Một ICMP được phát hiện tại client thường chỉ mô tả **góc nhìn của thiết bị đã tạo phản hồi**. Để tìm nguyên nhân, ghép các nguồn khác:

| Vị trí | Thông tin nên tìm | Giá trị chẩn đoán |
| --- | --- | --- |
| Client | Timestamp, probe type/size, TTL/Hop Limit, IP nguồn/đích, ICMP Type/Code, lỗi curl | Xác nhận triệu chứng chính xác và gói liên quan |
| Router phát ICMP | FIB/route lookup, egress interface, MTU, ICMP generation counter, log route/policy | Hiểu vì sao router trả lỗi cho probe này |
| Firewall/ACL | Rule ID, allow/deny, protocol, source/destination sau NAT, ICMP type/code policy | Phân biệt từ chối có chủ ý với thiếu route |
| VPN/tunnel gateway | MTU inner/outer, overhead, DF handling, ICMP PTB generation/forwarding, tunnel logs | Kiểm tra gói lớn và encapsulation |
| Router kế tiếp | Probe có đến không; route và MTU của chặng tiếp theo | Khoanh ranh giới khi router đầu không thấy gói |
| Server/ứng dụng | SYN/UDP request đến chưa, TLS handshake, HTTP status và request ID | Biết liệu lỗi mạng đã ảnh hưởng tới dịch vụ |

**Không chỉ nhìn một đầu.** Nếu router phát ICMP Type 3/Code 4 nhưng client không nhận, phải kiểm tra đường phản hồi hoặc firewall lọc ICMP. Nếu client nhận ICMP với source là firewall nhưng không có log, cần đảm bảo đúng rule/timezone/VRF và thiết bị có đang NAT, tunnel hoặc dùng load balancing hay không.

### 14.1. Phân biệt thông điệp đến từ máy cục bộ

Một lệnh thử gói lớn có thể dừng **ngay trên máy nguồn** khi kernel biết local route MTU không đủ, ví dụ thông báo `Message too long` hoặc `Packet needs to be fragmented but DF set` tùy nền tảng. Không phải mọi thông báo trên màn hình là một **ICMP packet từ router xa**.

Để phân biệt, quan sát bản bắt tại interface nguồn: có probe đã rời máy hay chưa? Có inbound ICMP error thật không? Nếu không có packet rời đi, kiểm tra MTU interface/route tại client trước khi yêu cầu router xa đổi cấu hình.

## 15. Tình huống A: traceroute có ba dấu sao ở một hop

**Dữ liệu giả định:** Linux UDP traceroute đến đích ứng dụng hiện:

```text
1  10.24.8.1        1.0 ms
2  192.0.2.1        4.5 ms
3  * * *
4  203.0.113.9     18.0 ms
5  198.51.100.20   28.0 ms
```

Đồng thời, `curl` tới endpoint HTTPS thật của doanh nghiệp (khác địa chỉ ví dụ) trả HTTP 200.

**Suy luận hợp lệ:** router ở vị trí TTL=3 không trả lời những probe traceroute cụ thể, nhưng có bằng chứng traceroute đã tới các hop sau và luồng HTTPS thử nghiệm thành công. Có thể router này hạn chế Time Exceeded, ẩn hop hoặc đường ECMP làm probe tới các chặng khác; **chưa có bằng chứng forwarding bị mất tại hop 3**.

**Cách làm tiếp nếu vẫn có triệu chứng ứng dụng gián đoạn:** ghi timestamp, probe type, source IP, IP thật của `curl`, so traceroute bằng TCP probe đến port dịch vụ, đối chiếu packet loss/RTT đầu cuối trong cửa sổ sự cố. Tránh yêu cầu quản trị thay router chỉ vì dấu `*`.

## 16. Tình huống B: ICMP Destination Unreachable khi ứng dụng mất kết nối

**Dữ liệu giả định:** client ở `10.24.8.42` gửi UDP tới `198.51.100.20:55001` và nhận:

```text
ICMPv4 Type=3 Code=3 (Port Unreachable)
Source of ICMP=198.51.100.20
Quoted packet=10.24.8.42:52000 -> 198.51.100.20:55001 UDP
```

**Diễn giải:** ICMP cho biết host/thiết bị mang địa chỉ phản hồi đã từ chối cổng UDP đó; với UDP traceroute, đây có thể chính là **dấu hiệu tới đích**. Nếu ứng dụng thực sự dự kiến UDP/55001 phải lắng nghe, cần so listener, host firewall, container mapping, UDP service và endpoint đích. Không suy từ đó rằng TCP/443 không hoạt động.

**Biến thể:** nếu nhận `Type=3 Code=13` (communication administratively prohibited) từ firewall biên, ưu tiên policy/log tại nguồn phát ICMP, không đi tìm lỗi ứng dụng trước khi kiểm tra yêu cầu truy cập có hợp lệ không.

**Biến thể IPv6:** cùng khái niệm “UDP port unreachable” được biểu diễn bằng **ICMPv6 Type 1/Code 4**, không dùng Type 3/Code 3 của IPv4.

## 17. Tình huống C: Type 11/Code 0 vì định tuyến vòng

**Dữ liệu giả định:** một ứng dụng TCP liên tục timeout, traceroute hiển thị các router `192.0.2.1` và `203.0.113.1` lặp nhiều lần; bản bắt ghi một số **ICMPv4 Type 11/Code 0** liên quan tới TCP SYN có TTL ban đầu bình thường.

**Giả thuyết:** route loop giữa hai router sau thay đổi static route hoặc route propagation. Bằng chứng ủng hộ: hop lặp có hệ thống, TTL giảm khi gói qua các điểm và FIB tại R1/R2 trỏ next hop qua lại cho cùng prefix.

**Chưa đủ kết luận nếu:** chỉ có một traceroute cho kết quả lặp nhưng không có route/FIB hoặc pcap tại router; MPLS, ECMP và phản hồi từ interface cùng địa chỉ có thể gây hiển thị khó diễn giải.

**Bước xác minh:** lấy route lookup trong đúng VRF/ngữ cảnh source ở hai router, log thay đổi route, policy routing, trạng thái tunnel, traceroute cùng loại probe từ nguồn đối chứng. Chỉ người quản trị được phép mới sửa static route/BGP policy, sau đó kiểm tra TCP/TLS/HTTP thật.

## 18. Tình huống D: VPN làm HTTPS nhỏ tốt, payload lớn treo

**Dữ liệu giả định:**

- Client gửi TCP/443 qua VPN; SYN, SYN-ACK và ACK đi hai chiều.
- Một request nhỏ nhận HTTP 200.
- Khi tải response lớn, TCP retransmission tăng; có lúc router VPN gửi ICMPv4 **Type 3/Code 4** với Next-Hop MTU = **1400 byte**.
- Đường truyền vật lý của hai phía báo interface Ethernet MTU 1500.

**Diễn giải có căn cứ:** VPN/tunnel overhead có thể làm **PMTU inner nhỏ hơn 1500**. ICMP báo MTU 1400 cho packet DF bị loại là bằng chứng trực tiếp về một ranh giới kích thước tại điểm phát thông điệp. TCP handshake vẫn thành công vì gói SYN nhỏ, không phủ định lỗi MTU.

**Các câu hỏi cần trả lời:**

1. ICMP được phát bởi thiết bị nào, có quote đúng luồng TCP đang treo không?
2. Client có nhận được ICMP báo MTU không, hoặc firewall đang chặn đường về?
3. MSS được thương lượng trong SYN/SYN-ACK là bao nhiêu, có cơ chế clamping theo tunnel không?
4. MTU inner/tunnel/outer, encapsulation và route có nhất quán không?
5. Nếu server→client mang payload lớn, lỗi xuất hiện trên **chiều về** hay chiều đi? PMTU từng chiều có thể khác.

**Hành động đúng:** đội mạng đối chiếu cấu hình tunnel/MTU/MSS và chính sách cho phép ICMP báo lỗi cần thiết, thực hiện điều chỉnh được phê duyệt. Sau đó thử lại **cả request nhỏ và response lớn**, ghi pcap, kích thước packet, retransmission, TLS/HTTP và throughput.

### Biến thể IPv6

Nếu đường dùng IPv6, thông điệp tương ứng là **ICMPv6 Packet Too Big, Type 2/Code 0**. IPv6 router không chia mảnh cho gói đang forward; không được đề xuất “bỏ DF” như với IPv4. Cần cho phép ICMPv6 PTB theo chính sách và xác minh PMTUD/tunnel overhead.

## 19. Tình huống E: có Time Exceeded nhưng không phải lỗi dịch vụ

**Dữ liệu giả định:** trong lúc chạy traceroute, pcap thu hàng chục ICMPv4 Type 11/Code 0 từ các router khác nhau. Người vận hành cho rằng “mạng bị TTL expiry hàng loạt”.

**Giải thích:** traceroute **cố tình tạo probe TTL nhỏ** để lấy Time Exceeded. Số lượng thông điệp cao có thể phản ánh đúng số probe đã gửi, không phải các phiên ứng dụng bình thường đang looping. So quoted packet source/destination, protocol/UDP port hoặc ICMP ID, timestamp với lần chạy traceroute; tách khỏi TCP/UDP ứng dụng thật.

Chỉ khi thông điệp quote những packet ứng dụng bình thường và cùng lúc dịch vụ lỗi, mới có lý do điều tra loop/TTL bất thường; ngay cả khi đó vẫn cần xác minh route/FIB.

## 20. Tình huống F: máy nguồn báo “Message too long” ngay khi gửi

**Dữ liệu giả định:** trên Linux, interface tunnel có MTU 1380. Người kiểm tra chạy `ping -4 -M do -s 1472` tới server lab. Lệnh báo lỗi ngay tại máy nguồn, pcap không thấy Echo Request rời interface.

**Diễn giải:** kích thước packet yêu cầu vượt MTU cục bộ cho route/tunnel hiện tại; kernel có thể từ chối trước khi gửi. Đây là **lỗi lựa chọn kích thước tại local** trong bối cảnh MTU hiện hành, chưa có bằng chứng router xa gửi ICMP Type 3/Code 4.

**Bước tiếp:** đọc `ip route get`, MTU interface/tunnel và tham số probe, thử kích thước phù hợp trong lab; nếu request thực vẫn lỗi dù dưới ngưỡng local, kiểm tra PMTU thấp hơn ở hop xa và hai chiều. Không thay MTU gateway chỉ từ một thông báo local.

## 21. Ma trận quyết định: thấy ICMP thì kiểm gì tiếp?

| Dấu hiệu đã đo | Kết luận tối thiểu | Điểm đo/lệnh tiếp theo |
| --- | --- | --- |
| ICMPv4 `11/0` cho probe traceroute TTL thấp | Hop đã phản hồi TTL hết theo thiết kế | Tăng TTL, so các probe tiếp theo và TCP/HTTP đích |
| ICMPv4 `11/0` quote TCP SYN ứng dụng với TTL bình thường | Gói ứng dụng đã hết TTL trên đường, nghi loop hoặc đường quá dài | Route/FIB mỗi hop, TTL, pcap, log routing |
| ICMPv4 `11/1` hoặc ICMPv6 `3/1` | Hết thời gian tái lắp fragment | Fragment ID/offset, loss, tunnel, firewall và đích reassembly |
| ICMPv4 `3/0` hoặc `3/1` | Thiết bị phát báo network/host unreachable | Route/ARP/next hop, đúng VRF, log router |
| ICMPv4 `3/13` hoặc ICMPv6 `1/1` | Thiết bị phát cho biết bị cấm theo chính sách | Firewall/ACL, nguồn–đích/protocol và quyền truy cập |
| ICMPv4 `3/3` với UDP traceroute | Có thể là tín hiệu probe tới đích | Kiểm source, quoted UDP port và cách tool kết thúc |
| ICMPv4 `3/4` và MTU được báo | Gói IPv4 DF bị chặn bởi MTU egress | Quoted packet, interface/tunnel MTU, PMTUD, firewall |
| ICMPv6 `2/0` | Gói IPv6 vượt MTU chặng ra | Quoted IPv6 packet, MTU, ICMPv6 policy và transport |
| `*` tại hop giữa, hop sau vẫn trả lời | Không có phản hồi với probe đó, chưa chứng minh forward mất | Loại probe khác, rate limit, path/RTT đầu cuối |
| TCP handshake xong nhưng TLS payload lớn treo | Nghi MTU/loss/middlebox hoặc TLS/app | Pcap TCP/ICMP, MSS/PMTU, TLS/server logs |
| Không thấy ICMP nào ở client | Chưa có bằng chứng ICMP tới điểm bắt | Kiểm capture filter, đường về, firewall, log router và probe khác |

## 22. Thực hành có hướng dẫn

Mọi bài tập chỉ dùng **lab riêng** hoặc mạng được cấp quyền. Không dùng traceroute với tốc độ cao, không dò các cổng/tuyến không thuộc phạm vi, không thay firewall/routing/MTU của hệ thống đang khai thác để cố tạo lỗi.

### Bài 1 — Dấu sao có đồng nghĩa mất gói?

Cho kết quả:

```text
1  10.24.8.1       1 ms
2  * * *
3  192.0.2.1       8 ms
4  198.51.100.20  19 ms
```

**Yêu cầu:** nêu một kết luận chắc chắn, ba khả năng cho hop 2 không phản hồi và phép thử xác nhận dịch vụ.

**Đáp án định hướng:** hop 2 không trả lời các probe trong thời gian chờ, **không** chứng minh nó làm mất toàn bộ packet. Khả năng gồm ICMP rate limit/filter, router ẩn hop/tunnel, và ECMP/đường hồi đáp khác. Thử TCP tới port dịch vụ/HTTPS cùng thời điểm và xem log/pkt loss đầu cuối nếu có triệu chứng.

### Bài 2 — Phân biệt Type/Code IPv4 và IPv6

**Yêu cầu:** điền tên thông điệp của `ICMPv4 11/0`, `ICMPv4 3/4`, `ICMPv4 3/3`, `ICMPv6 3/0`, `ICMPv6 2/0` và `ICMPv6 1/4`. Vì sao không thể diễn giải chỉ dựa Type=3?

**Đáp án:** lần lượt Time Exceeded (TTL transit), Fragmentation Needed/DF, Port Unreachable, Time Exceeded (Hop Limit transit), Packet Too Big, Port Unreachable. Type 3 là Destination Unreachable ở **ICMPv4** nhưng Time Exceeded ở **ICMPv6**, nên phải xác định phiên bản IP.

### Bài 3 — UDP traceroute “port unreachable”

Một UDP traceroute nhận ICMPv4 `Type 3/Code 3` từ đích; `curl` tới HTTPS vẫn nhận HTTP 200.

**Yêu cầu:** có sự cố mạng không?

**Đáp án:** chưa có bằng chứng lỗi. UDP traceroute có thể cố tình gửi tới port không có listener để nhận Port Unreachable ở đích, trong khi HTTPS là TCP/443. Chỉ khi dịch vụ UDP thật yêu cầu cổng đó hoạt động mới cần điều tra cổng ứng dụng.

### Bài 4 — Tính kích thước với MTU 1500

Giả sử IPv4 header 20 byte, ICMP Echo header 8 byte, không có options/tunnel.

**Yêu cầu:** với MTU=1500, payload Echo lớn nhất không cần chia mảnh là bao nhiêu? Với TCP IPv4 header TCP 20 byte, MSS lý thuyết là bao nhiêu?

**Đáp án:** `1500 - 20 - 8 = 1472` byte payload Echo; `1500 - 20 - 20 = 1460` byte TCP MSS. Số liệu **không áp dụng nguyên xi** khi có tunnel/IPv6/options.

### Bài 5 — PMTU black hole

Client HTTPS kết nối TCP thành công, tải phản hồi nhỏ tốt, phản hồi lớn treo. Router tunnel ghi đã phát ICMPv4 `Type 3/Code 4` với MTU=1400 nhưng client không thấy ICMP.

**Yêu cầu:** đưa ra hai vị trí kiểm tra và một hành động kiểm chứng sau khi sửa.

**Đáp án:** đối chiếu bản bắt tại router phát ICMP và máy client để xem lỗi có đi qua đường về không; xem firewall/ACL cho ICMP error, cấu hình MTU/MSS tunnel. Sau thay đổi được phép, thử lại cùng request lớn và nhỏ, xác nhận pcap, TLS/HTTP và không còn retransmission bất thường.

### Bài 6 — TTL loop hay traceroute bình thường?

Pcap có nhiều ICMPv4 `11/0`. Trong phần quote, tất cả đều là UDP probe với destination port cao do traceroute phát, TTL lần lượt nhỏ.

**Yêu cầu:** có kết luận route loop được chưa?

**Đáp án:** chưa. Đây là hành vi bình thường của traceroute. Muốn điều tra loop thật, cần Time Exceeded ứng với luồng thông thường/TTL không cố ý thấp, hop lặp có hệ thống và route/FIB giữa các router.

### Bài 7 — Không có gói lớn rời máy

Máy nguồn cấu hình tunnel MTU 1380, chạy `ping -M do -s 1472` và nhận `Message too long` ngay tại client, không thấy outbound Echo trong pcap.

**Yêu cầu:** lỗi có chắc ở firewall giữa đường không?

**Đáp án:** không. Đây có thể là từ chối do local route/interface MTU; kiểm tra kích thước tổng packet, MTU của tunnel và output kernel trước khi nói firewall chặn ICMP.

### Bài 8 — Đọc thông điệp thật thay vì tên cảnh báo

Trong Wireshark xuất hiện một error từ `192.0.2.1`, Type 3/Code 13, quoted packet `10.24.8.42 → 198.51.100.20 TCP/443`.

**Yêu cầu:** xác định IP version, ý nghĩa code, và bằng chứng cần có để xác nhận chính sách chặn.

**Đáp án:** giả định đây là **ICMPv4**, Type 3/Code 13 là communication administratively prohibited. Tìm ACL/firewall rule/log ở thiết bị phát, tuple trước/sau NAT, interface và thời điểm. Chỉ sửa rule nếu luồng được phép theo thiết kế.

### Câu hỏi tự kiểm tra nhanh

1. **Một router không trả lời TTL-exceeded, nhưng hop sau vẫn phản hồi: router đó chắc chắn drop dữ liệu?** Không; có thể lọc/rate limit ICMP control plane.
2. **ICMPv6 Packet Too Big có Type nào?** Type 2/Code 0.
3. **ICMPv4 Type 3/Code 4 chỉ vấn đề gì?** Fragmentation Needed khi DF ngăn chia mảnh gói vượt MTU egress.
4. **`ping` tới gateway thành công có xác nhận TLS của ứng dụng không?** Không; cần thử đúng dịch vụ TCP/TLS/HTTP.
5. **Port Unreachable từ đích trong UDP traceroute là lỗi mạng bắt buộc xử lý?** Không; có thể là tín hiệu traceroute tới đích.
6. **Khi đường IPv6 có tunnel, có nên chặn mọi ICMPv6 để “an toàn”?** Không; cần cho phép những thông điệp thiết yếu theo chính sách, đặc biệt PTB và Neighbor Discovery.
7. **Một ICMP error có chắc liên quan luồng HTTPS bạn đang xem?** Chỉ khi source/đích, quoted packet, port/protocol, timestamp và NAT tương ứng hỗ trợ.
8. **Thấy `time exceeded` có nghĩa TTL ứng dụng mặc định quá thấp?** Không; traceroute chủ động đặt TTL thấp, hoặc thông điệp có thể là reassembly timeout với Code 1.

## 23. Mẫu biên bản và tiêu chí hoàn thành

Một biên bản chẩn đoán có thể dùng cấu trúc:

```text
Incident ID:
Thời gian lỗi (ISO 8601 và timezone):
Nguồn và interface/VRF/VPN:
Đích IP thực, hostname, DNS A/AAAA, giao thức/cổng:
Ứng dụng và lỗi quan sát (TCP/TLS/HTTP hoặc UDP):
Probe được dùng (ICMP/UDP/TCP), payload size, TTL/Hop Limit, DF:
Lệnh và phiên bản công cụ:
ICMP outer source/destination:
ICMP version, Type, Code:
Reported Next-Hop MTU hoặc Packet Too Big MTU (nếu có):
Quoted original source/destination/protocol/port/ID:
Vị trí bắt, timestamp, giới hạn filter/NAT/tunnel:
So sánh điểm đo hoặc probe khác:
Route/FIB, firewall/ACL và log liên quan:
Đường đi/đường về và ranh giới cuối đã quan sát:
Giả thuyết được hỗ trợ và bằng chứng bác bỏ:
Điều chưa xác minh:
Thay đổi được phép, người thực hiện và rollback:
Kết quả đo lại từ điểm bị lỗi bằng đúng ứng dụng:
```

**Một lần điều tra hoàn chỉnh** cần đạt:

- Phân biệt rõ **ICMPv4 hay ICMPv6**, đọc **Type/Code**, không diễn giải theo tên thông điệp chung chung.
- Liên kết error với **gói thật** qua phần quote, timestamp và điểm capture; ghi rõ nếu không xác nhận được vì NAT hoặc log thiếu.
- Nếu liên quan Time Exceeded, phân biệt **probe TTL/Hop Limit thấp có chủ ý** với timeout tái lắp và tình huống routing loop.
- Nếu liên quan Destination Unreachable, kiểm tra route, neighbor, policy và cổng/giao thức **đúng code** thay vì mở firewall tùy tiện.
- Nếu liên quan MTU, xác định **kích thước IP packet, DF (IPv4), MTU được báo, đường đi/chiều về và ứng dụng bị ảnh hưởng**; cân nhắc tunnel overhead/PMTUD.
- Xác nhận từ chính client và đúng dịch vụ sau xử lý: DNS, TCP, TLS, HTTP hoặc UDP phù hợp, không chỉ chạy lại ping.

Một kết luận tốt có thể là: **“Gateway VPN đã phát ICMPv4 Type 3/Code 4 cho gói TCP/443 DF từ client, báo Next-Hop MTU 1400; client chưa nhận thông điệp này theo pcap hiện có. Cần kiểm tra lọc ICMP chiều về và MTU/MSS của tunnel trước khi sửa cấu hình.”** Kết luận đó hẹp nhưng có thể kiểm chứng. Đây là tinh thần của **NETWORK_TROUBLESHOOTING**: dùng ICMP như bằng chứng có ngữ cảnh, kết hợp đường đi, packet capture, log và kiểm tra ứng dụng để xác định nguyên nhân thật, tránh biến mỗi dấu sao hoặc timeout thành một phỏng đoán mới.
