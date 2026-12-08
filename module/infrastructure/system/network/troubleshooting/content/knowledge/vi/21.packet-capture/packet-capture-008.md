# Đánh giá tác động của checksum offload, TSO, GSO và GRO lên bản bắt gói

Khi bắt gói bằng `tcpdump` trên một máy chủ Linux, bạn thấy hàng trăm TCP packet chiều gửi báo `cksum incorrect` và một số packet có độ dài hơn 60 KiB dù interface chỉ có MTU 1500. Liệu switch đang truyền jumbo frame trái cấu hình, card mạng bị lỗi hay TCP packet bị sửa trên đường? **Chưa thể kết luận.** Packet capture thực hiện ở host thường quan sát dữ liệu **trước hoặc sau một số bước tối ưu của kernel/NIC**. Ở chiều gửi, checksum có thể chưa được card mạng tính; TCP Segmentation Offload (TSO) hay Generic Segmentation Offload (GSO) có thể để lại bản ghi của một **gói logic lớn** trước khi nó được chia thành nhiều packet trên dây. Ở chiều nhận, Generic Receive Offload (GRO) có thể gộp nhiều packet trước khi điểm bắt gói quan sát chúng.

Bài thuộc chương **Bắt gói tin** của module `NETWORK_TROUBLESHOOTING`. Mục tiêu là phân biệt **sự thật trên đường truyền** với **biểu diễn packet tại điểm capture**, rồi đối chiếu DNS, IP, route, TCP, TLS, HTTP, UDP/QUIC, counter NIC và log để chẩn đoán nguyên nhân. Không tắt offload hoặc đổi MTU để làm đẹp màn hình Wireshark khi chưa có bằng chứng và quyền thay đổi.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích **checksum offload**, **TSO**, **GSO** và **GRO**, xác định chúng tác động ở chiều **transmit (TX)** hay **receive (RX)**.
- Phân biệt **TCP segmentation**, **IP fragmentation**, **jumbo Ethernet frame** và **GSO/GRO super-packet** trong trace.
- Đọc TCP/UDP checksum, độ dài IP, TCP payload, MSS trong SYN và số TCP sequence; không nhầm cảnh báo checksum giả với gói thực sự bị hỏng trên dây.
- Chọn điểm capture tại host, veth, bridge, tunnel, physical NIC, switch SPAN/TAP hoặc peer và giải thích tại sao các trace khác nhau.
- Dùng các lệnh **chỉ đọc** `ethtool -k`, `ethtool -S`, `ip`, `ss`, `tcpdump` và tính năng phân tích Wireshark để thu bằng chứng mà không thay cấu hình production.
- Xây dựng phép so sánh hai điểm capture có cùng flow/4-tuple và timestamp, xét NAT, proxy, TLS, IPv4/IPv6 và UDP/QUIC.
- Báo cáo kết luận có mức độ chắc chắn; biết khi nào thật sự phải điều tra NIC checksum errors, packet loss, PMTU, TCP retransmission hoặc chính ứng dụng.

## 2. Bản bắt gói không nhất thiết là ảnh chụp từng frame trên dây

Người phân tích thường tưởng rằng packet trong `tcpdump` tương ứng **một-một** với frame đã chạy trên cáp. Điều này **chỉ đúng trong một số điểm capture và cách triển khai**. Trên host Linux, packet có thể được phần mềm quan sát ở giai đoạn **trước khi NIC hoàn thiện checksum hoặc phân đoạn**, hoặc sau bước gộp packet ở chiều nhận.

~~~mermaid
flowchart LR
    A["Ứng dụng<br/>send()/write()"] --> B["TCP/UDP stack<br/>buffer, MSS/PMTU"]
    B --> C["Đối tượng gói TX<br/>skb/GSO metadata"]
    C --> D["Điểm capture host<br/>có thể trước TX offload"]
    D --> E["qdisc/driver/NIC<br/>TSO, checksum TX"]
    E --> F["Frame/packet trên dây"]
    F --> G["NIC/driver RX<br/>checksum RX"]
    G --> H["GRO/coalescing<br/>tùy kernel/điểm móc"]
    H --> I["Điểm capture RX<br/>tùy implementation"]
    I --> J["TCP/UDP stack nhận<br/>ứng dụng"]
~~~

Sơ đồ chỉ để hình dung **các vị trí có thể tồn tại**. Thứ tự chính xác giữa packet tap, hooks, driver, offload, bridge, veth, XDP, netfilter, tunnel và GRO **khác nhau theo kernel, NIC, công cụ bắt gói và vị trí interface**. Không được áp quy tắc “tcpdump TX luôn trước TSO, RX luôn sau GRO” cho mọi hệ thống. Hãy xem **đúng point of capture** và so bằng chứng từ một điểm độc lập.

### 2.1. Các dạng điểm bắt gói

| Điểm capture | Có thể nhìn thấy gì? | Giới hạn phải ghi |
| --- | --- | --- |
| **Host TX** trên interface logic/physical | Gói chuẩn bị gửi, có thể còn **checksum partial** và **GSO/TSO super-packet** | Chưa khẳng định checksum hoặc packet length thực trên wire |
| **Host RX** | Gói vừa nhận hoặc packet đã được stack xử lý/gộp tại điểm bắt | Có thể chịu GRO, RX checksum metadata, driver drops |
| **veth/container/pod** | Gói theo network namespace và ảo hóa của một phía veth | Không nhất thiết bằng gói sau NAT, tunnel hoặc physical NIC |
| **Bridge/overlay/tunnel** | Inner hoặc outer IP packet, có thể xuất hiện cả hai bản ghi của một flow | Encapsulation, offload và duplicate capture gây nhầm độ dài |
| **NIC physical / driver hook** | Gói sát interface vật lý hơn | Vẫn có thể bắt trước phần việc do NIC thực hiện |
| **Switch SPAN/mirror** | Bản sao của lưu lượng đi qua port được mirror | Mirror port có thể oversubscribe/drop; SPAN không phải bằng chứng tuyệt đối mọi frame đã qua |
| **TAP/hardware sensor độc lập** | Quan sát sát wire hơn, ít chịu host TX offload của endpoint | Vẫn phụ thuộc giới hạn thiết bị, timestamp, độ đầy buffer, link speed |
| **Peer/server capture** | Bản ghi khi flow tới đầu kia | Peer có thể sử dụng RX offload, NAT/proxy và clock khác |

**Câu hỏi bắt buộc trước khi đọc trace:** “Packet này được ghi ở **điểm nào**, trước/sau **bước biến đổi nào**, và tôi đang mô tả **đối tượng kernel**, **IP packet trên mạng**, hay **Ethernet frame thực**?”

### 2.2. Cùng một flow, hai cách biểu diễn

~~~text
Host TX capture (ví dụ có GSO/TSO):
  1 bản ghi logic: TCP payload khoảng 43.800 byte
  TCP checksum có thể hiển thị "incorrect" vì chưa hoàn tất

Capture độc lập trên wire / peer trước RX GRO:
  30 TCP segments, mỗi segment mang tối đa khoảng 1.460 byte data
  TCP sequence tăng theo từng segment
  Checksum mỗi segment được hoàn thiện và hợp lệ nếu không có hỏng thực

Host RX có GRO:
  Có thể thấy ít bản ghi gộp hơn 30 packet wire ban đầu
~~~

Đây là **mô hình minh họa**, không phải cam kết một gói 43.800 byte luôn tạo đúng 30 frame: TCP options làm thay đổi độ dài payload trong packet, PMTU, segmentation size, congestion control và các tính năng NIC cũng ảnh hưởng. **Đếm gói tại host** không đồng nghĩa **đếm frame trên wire**.

## 3. Checksum: giá trị trong header và tình trạng offload

### 3.1. Checksum bảo vệ cái gì?

Với IPv4/TCP/UDP:

- **IPv4 header checksum**: kiểm tra **phần IPv4 header**, không bao phủ TCP payload. IPv6 **không có IP header checksum** tương đương.
- **TCP checksum**: kiểm tra TCP header và dữ liệu cùng **IP pseudo-header** chứa các trường địa chỉ/độ dài/protocol liên quan.
- **UDP checksum**: kiểm tra UDP header và dữ liệu cùng pseudo-header IP, theo quy tắc từng phiên bản IP và giao thức.
- **Ethernet FCS/CRC**: thuộc layer 2 trên frame, **không phải TCP checksum**; nhiều điểm capture host không cung cấp FCS trong PCAP.

| Loại | IPv4 | IPv6 | Hiểu lầm thường gặp |
| --- | --- | --- | --- |
| IP header checksum | Có | **Không có** | “IPv6 header checksum bad” không phải kiểm tra giống IPv4 |
| TCP checksum | Có, sử dụng pseudo-header IPv4 | Có, sử dụng pseudo-header IPv6 | Một giá trị chưa hoàn thiện ở TX host không chứng minh lỗi trên wire |
| UDP checksum | Thông thường có; **0** có thể biểu thị không tính checksum trong IPv4 UDP | Thông thường **bắt buộc**; zero-checksum ngoại lệ chỉ trong ngữ cảnh tunnel/protocol đặc biệt theo chuẩn | Không mặc định UDP checksum zero là bình thường cho mọi IPv6 flow |
| L2 FCS/CRC | Phụ thuộc Ethernet/link | Phụ thuộc Ethernet/link | Capture IP/TCP không tự kiểm chứng được FCS trên dây |

Checksum không phải chứng minh toàn bộ dữ liệu ứng dụng hợp lệ hay đã được peer xử lý. Một TCP checksum đúng không bảo đảm HTTP 200; TLS có kiểm tra toàn vẹn/bảo mật riêng nhưng lỗi TLS certificate/handshake không nên quy cho checksum offload nếu thiếu bằng chứng.

### 3.2. Checksum offload TX hoạt động như thế nào?

Khi TX checksum offload bật, kernel có thể để NIC tính/phần hoàn thiện checksum cho TCP/UDP **sau** thời điểm một bản capture đã đọc header. Trong bộ nhớ host, trường checksum có thể là:

- Một giá trị trung gian/`CHECKSUM_PARTIAL` phục vụ phần cứng hoàn thiện.
- Giá trị bằng 0 hoặc không giống checksum cuối trên wire tùy protocol/driver.
- Một trường mà công cụ phân tích theo cách giả định packet đã hoàn tất sẽ gắn nhãn **`bad` / `incorrect`**.

~~~mermaid
sequenceDiagram
    participant APP as TCP application / kernel
    participant CAP as Host TX capture
    participant NIC as NIC TX checksum offload
    participant PEER as Remote receiver
    APP->>CAP: Header + payload; checksum có thể partial
    Note over CAP: Tính lại theo bytes đang thấy → có thể báo incorrect
    CAP->>NIC: Packet logic + offload metadata
    NIC->>PEER: Packet wire với checksum đã hoàn tất
    Note over PEER: Peer xác minh checksum wire theo protocol
~~~

**Ý nghĩa:** cảnh báo checksum ở **TX host** là một **dấu hiệu cần xem xét offload trước**, không phải bằng chứng phần cứng hỏng. Trái lại, nếu **một capture độc lập sau TX offload** nhiều lần thấy checksum thật sự sai **và peer/NIC ghi input errors**, cần điều tra thực tế, không được đổ tất cả cho offload.

### 3.3. RX checksum offload khác với TX checksum offload

Ở chiều nhận, NIC có thể kiểm tra checksum và báo kết quả qua metadata cho kernel, tránh CPU tính lại. Một số gói lỗi có thể bị lọc/drop trước khi xuất hiện tại hook capture nhất định; một số capture có thể thấy biểu diễn packet được đánh dấu từ kernel/driver. Vì vậy:

- **RX offload không có nghĩa NIC thay TCP checksum trên wire bằng checksum mới.**
- Capture **không có** packet bad không chứng minh mạng chưa từng chuyển packet bị lỗi — nó có thể bị drop trước điểm bắt.
- Capture **thấy** packet bad trên host không tự cho biết wire hay metadata khiến nhãn đó; phải đọc vị trí và đối chiếu.
- NIC `rx_errors`, driver `rx_crc_errors`, `rx_csum_errors` (nếu tồn tại) có thể có giá trị hỗ trợ, nhưng tên/cách tăng phụ thuộc driver, protocol và phần cứng.

## 4. Trường hợp điển hình: tcpdump báo checksum incorrect ở phía gửi

Ví dụ **giả định**:

~~~text
10:00:00.100001 IP 10.20.1.15.52346 > 10.60.2.30.443:
  Flags [P.], seq 1001:2461, ack 5001, length 1460,
  cksum 0x1a2b (incorrect -> 0x7f8e)
~~~

Một dòng kiểu này xuất hiện khi bắt ở **chính máy đang gửi** với TX checksum offload. Việc ghi `incorrect -> ...` thể hiện công cụ đã **tính lại** và thấy không khớp với bytes đang có trong capture; nó **không biết chắc** những bước phần cứng sẽ diễn ra tiếp theo.

### Quy trình xác minh

1. Xác nhận capture lấy ở **host TX**, interface nào, namespace nào, đúng direction chưa.
2. Chạy **chỉ đọc** `ethtool -k <interface>` để xem `tx-checksumming` và các feature liên quan có được bật không.
3. Ghi packet identity: IPv4/IPv6, TCP/UDP, source/destination IP:port, TCP seq/ack hoặc payload ID.
4. So **capture từ peer hoặc TAP/SPAN** ở phía sau phần hoàn thiện checksum TX, nếu có quyền.
5. Đọc **retransmissions, ACK, tcpdump peer, error counters** và kết quả ứng dụng. Nếu peer nhận gói bình thường, ACK tăng và không có checksum input errors, giả thuyết “cảnh báo giả do TX offload” mạnh hơn.
6. Nếu peer thật sự không nhận/thiết bị báo checksum errors, kiểm tra capture độc lập đúng vị trí và các yếu tố khác: lỗi NIC/driver, corruption, tunnel/fragmentation, nhầm flow/clock.

**Không có quyền capture ở peer** thì có thể ghi kết luận: “Checksum trên bản bắt TX host *có khả năng chưa hoàn thiện do offload*; chưa đủ bằng chứng packet trên dây sai.” Đây là kết luận đúng hơn việc khẳng định chắc chắn không có lỗi.

### Đừng dùng tùy chọn của tcpdump làm cách “sửa lỗi”

Ở một số bản `tcpdump`, tùy chọn `-K` yêu cầu **không tự xác minh TCP/IP/UDP checksums** trong quá trình hiển thị. Đây chỉ là **tùy chọn trình bày/phân tích**, không thay bytes packet, không bảo đảm checksum đã đúng trên wire và không sửa NIC. Nếu tắt việc xác minh để bớt cảnh báo, hãy ghi rõ điều đó trong báo cáo thay vì nói “đã fix checksum”.

## 5. TSO — TCP Segmentation Offload (chiều gửi)

**TSO** cho phép TCP stack/driver gửi một đối tượng dữ liệu lớn đến NIC, để phần cứng chia thành các TCP segments phù hợp kích thước cấu hình/MTU/MSS và hoàn thiện các trường header/checksum cần thiết trên packet phát ra. Mục tiêu là **giảm CPU overhead** của công việc phân đoạn ở host.

~~~mermaid
flowchart TB
    S["Host TX: một TCP GSO/TSO skb<br/>data 43.800 B (ví dụ)"] --> N["NIC TSO segmentation<br/>theo mss/PMTU/header"]
    N --> P1["Packet 1<br/>TCP seq 1000..."]
    N --> P2["Packet 2<br/>TCP seq tăng"]
    N --> P3["Packet 3 ... N<br/>TCP seq tăng liên tục"]
    P1 --> W["Wire/TAP/peer"]
    P2 --> W
    P3 --> W
~~~

### 5.1. Tác động thường thấy trong PCAP

- `tcpdump` ở TX host có thể hiển thị TCP data `length 16384`, `32768` hay hơn `60000` ngay cả khi interface MTU 1500.
- Số “packet” trong TX host capture có thể **ít hơn** số packet/frames thật trên dây.
- TCP seq trong bản ghi logic có thể bao phủ **một vùng byte dài**, trong khi remote capture nhìn thấy nhiều segment nhỏ với seq tăng.
- Checksum hiển thị có thể chưa hoàn thiện, vì NIC cần tính checksum cho **từng segment sau TSO**.
- TSO **không nói** rằng end-to-end PMTU là 64 KiB hay link được cấu hình jumbo frames.

**Nhớ:** TCP gửi **byte stream**, không giữ biên giới `write()` của ứng dụng thành “packet” 1:1. Một ứng dụng ghi 50 KiB có thể được kernel chia/gộp theo buffering, congestion, Nagle, MSS, TSO/GSO và thời điểm scheduler; không suy “một packet TLS 50 KiB” là một IP datagram chạy trên dây.

### 5.2. Ví dụ MSS và packet length

Với IPv4 không có IP options, TCP header không có options, MTU 1500, TCP MSS lý thuyết thường:

\[
\mathrm{MSS} = 1500-20_{\mathrm{IPv4}}-20_{\mathrm{TCP}}=1460\ \mathrm{byte}.
\]

Một payload TCP tổng 43.800 byte về mặt toán học có thể chia thành `43800/1460=30` phần 1460 byte. Nhưng **trong thực tế** TCP options trên data segments, PMTU, GSO size, FIN/PSH, khả năng NIC và các điều kiện giao thức làm việc phân đoạn cụ thể khác đi. Không lấy phép tính đơn giản này thay cho wire capture.

Ở IPv6 không extension headers, IP base header 40 byte, TCP header tối thiểu 20 byte nên với PMTU 1500, TCP data tối đa theo phép tính cơ bản là `1500−40−20=1440`. **Đọc MSS trong SYN** và các header của packet dữ liệu theo từng chiều; đừng áp MSS IPv4 cho IPv6.

### 5.3. TSO không giống IP fragmentation

| Hiện tượng | Đơn vị bị chia | Bên thực hiện | Dấu vết cần tìm |
| --- | --- | --- | --- |
| **TCP segmentation** | Byte stream thành **TCP segments** | TCP stack/NIC | Các segments có TCP sequence ranges riêng |
| **TSO** | TCP super-packet TX thành TCP segments ở NIC | NIC/driver với offload | TX host ít bản ghi lớn, wire nhiều segments nhỏ |
| **IPv4 fragmentation** | **Một IP datagram** thành nhiều IP fragments | Sender hoặc IPv4 router khi được phép | IP ID, fragment offset/MF; fragment không đầu có thể thiếu TCP header |
| **IPv6 fragmentation** | Một IPv6 packet thành fragments tại **nguồn** (nếu cơ chế được dùng) | IPv6 source, **không phải router** | IPv6 Fragment extension header |
| **Ethernet jumbo frame** | Frame thực có payload IP lớn hơn MTU Ethernet chuẩn 1500 nếu link cấu hình hỗ trợ | Thiết bị ở tầng liên kết | Wire/TAP/switch MTU và frame counters xác thực |

TSO tạo ra **nhiều TCP packets/segments riêng** trên dây, không phải nhiều fragment của cùng một IP datagram. Một trace TX với `ip.len` lớn hơn MTU **không đủ chứng minh** IP fragmentation, cũng không đủ chứng minh jumbo Ethernet frames.

## 6. GSO — Generic Segmentation Offload (chiều gửi)

**GSO** là cơ chế biểu diễn/segmentation tổng quát của kernel, giúp trì hoãn việc chia một đối tượng gói lớn cho tới bước thích hợp. Nếu phần cứng hỗ trợ offload tương ứng, công việc có thể được chuyển sang NIC; nếu không, kernel có thể thực hiện **software segmentation** trước khi gửi. TSO có thể xem là khả năng phân đoạn TCP bằng phần cứng thường phối hợp với pipeline GSO.

### 6.1. Vì sao GSO khác TSO?

- **TSO** nhấn mạnh **phần cứng NIC chia TCP segments**.
- **GSO** là cơ chế **tổng quát ở tầng kernel**, có thể áp dụng cho nhiều trường hợp hơn TCP thuần và có thể kết thúc bằng segmentation phần mềm.
- Trong một số hệ thống, GSO còn liên quan **UDP segmentation/encapsulation** khi kernel, driver, socket và NIC hỗ trợ; không mặc định mọi UDP/QUIC app đều dùng GSO.
- Khi nhìn pcap, **một gói lớn ở host TX không đủ để phân biệt** đó là TCP TSO phần cứng hay GSO phần mềm — cần feature state, điểm capture và dữ kiện phần mềm/driver.

### 6.2. Ví dụ cùng một flow

~~~text
Đầu vào từ TCP stack:
  TCP data logic = 29.200 byte
  segmentation size (ví dụ) = 1.460 byte

Khả năng 1 — NIC có TSO:
  Kernel/driver chuyển super-packet và metadata cho NIC
  NIC phát nhiều TCP segments trên dây

Khả năng 2 — thiết bị không hỗ trợ offload cho packet này:
  Kernel GSO chia thành các segments phù hợp trước khi NIC gửi
  NIC phát các packet đã được chia

Kết quả trên dây có thể tương tự.
Capture trước bước segmentation có thể tương tự.
~~~

**Mấu chốt chẩn đoán:** Để biết packet lớn thực sự ra wire hay chỉ là biểu diễn nội bộ, phải quan sát **sau phân đoạn** hoặc có telemetry hỗ trợ. Một trace host trước GSO/TSO **không đo trực tiếp frame count hay kích thước trên dây**.

## 7. GRO — Generic Receive Offload (chiều nhận)

**GRO** là cơ chế của stack nhận giúp **gộp các packet tương thích** trước khi phần xử lý tiếp theo tiêu tốn CPU, thường tối ưu việc xử lý TCP data. Tùy phiên bản/kernel/protocol, còn có cơ chế gộp tương tự liên quan UDP và tunnel. **GRO không sửa lịch sử đường truyền**; trên wire ban đầu vẫn có thể là nhiều packet nhỏ.

~~~mermaid
flowchart LR
    P1["Wire packet 1<br/>seq 1000..2459"] --> RX["NIC/driver RX"]
    P2["Wire packet 2<br/>seq 2460..3919"] --> RX
    P3["Wire packet 3<br/>seq 3920..5379"] --> RX
    RX --> GRO["GRO: có thể gộp<br/>payload liên tục"]
    GRO --> CAP["Host RX capture ở một số hook<br/>1 bản ghi coalesced"]
    GRO --> APP["TCP stack / ứng dụng"]
~~~

### 7.1. GRO làm sai lệch phép suy luận nào?

| Điều thấy trên RX host capture | Cách hiểu thận trọng |
| --- | --- |
| TCP data length lớn hơn MTU | Có thể là nhiều wire packets đã **được gộp**, chưa chứng minh mạng dùng jumbo frames |
| Số packet thấp hơn TX hoặc TAP | Có thể do GRO, capture loss, NAT/proxy hoặc điểm bắt khác |
| Ít timestamp giữa các segments | Gộp làm giảm khả năng quan sát **timing từng packet ban đầu** |
| Ít bản ghi ACK/data riêng | Có thể do packet aggregation/ACK behavior/capture hook; không suy wire ACK rate trực tiếp |
| Packet từ peer có seq range dài | Có thể là GRO coalescing ở RX, không phải sender phát một frame khổng lồ |

GRO **không phải** “tự ACK dữ liệu bị mất” hoặc bảo đảm một kết nối không có retransmission. Một receiver có thể nhận TCP data bị mất/trật tự, báo duplicate ACK/SACK và thực hiện gộp các packet phù hợp khác. Việc các packet được gộp hay không phụ thuộc header, sequence, checksum status và logic stack; không giả định GRO gộp tùy ý mọi packet.

### 7.2. GRO và LRO

**LRO (Large Receive Offload)** cũng liên quan việc gộp packet phía nhận nhưng là một cơ chế khác, thường gắn với NIC/driver. LRO có thể có các giới hạn tương thích forwarding/bridge, nên một số môi trường tránh dùng trên router. **Đừng gọi mọi packet RX lớn là GRO** mà không xem feature state và điểm capture; cũng đừng đổi LRO/GRO trên gateway sản xuất chỉ để pcap “đẹp hơn”.

## 8. Bảng tổng hợp bốn cơ chế

| Cơ chế | Hướng chủ yếu | Công việc | Dấu hiệu có thể thấy trong host capture | Điều **không chứng minh** |
| --- | --- | --- | --- | --- |
| **TX checksum offload** | Gửi | Hoàn thiện TCP/UDP checksum ở NIC/driver | Checksum `incorrect`/partial trước NIC | Wire checksum sai |
| **RX checksum offload** | Nhận | Kiểm tra checksum trên phần cứng, trao metadata | Packet bad có thể bị loại trước capture; status phụ thuộc hook | Mọi packet trên wire có checksum tốt |
| **TSO** | Gửi TCP | NIC chia gói logic lớn thành segments | TX host có TCP payload/length rất lớn | MTU trên wire là jumbo |
| **GSO** | Gửi | Kernel trì hoãn/điều phối segmentation (có thể phần mềm hoặc phần cứng) | TX host có gói logic lớn trước segmentation | TSO hardware chắc chắn được dùng |
| **GRO** | Nhận | Gộp các packet RX phù hợp để giảm overhead | RX host có ít bản ghi hơn, payload logic lớn | Sender thật đã phát một IP packet lớn |

**Không đánh đồng tính năng “được bật” với “được dùng cho mọi packet”.** Hệ điều hành có thể chọn software fallback, protocol/driver có thể không offload packet đặc biệt, và các lớp ảo hóa/tunnel thay đổi đường xử lý. Một kết quả `ethtool -k` là **cấu hình/capability của interface**, cần ghép với trace và counters.

## 9. Điều tra với ethtool: đọc cấu hình và counter, không thay đổi

Trên Linux, đọc features của **interface thật được quan sát**:

~~~bash
# Xem MTU, interface và IP để biết đúng đường
ip -br link
ip -br address
ip route get 10.60.2.30

# Đọc feature state của interface (nếu ethtool được cài)
ethtool -k eth0

# Đọc thống kê NIC/driver, tên counter khác nhau theo driver
ethtool -S eth0

# Bộ đếm tổng quát của link, thường cần so nhiều thời điểm
ip -s link show dev eth0

# Trạng thái socket TCP/RTT/retrans/MSS nếu được kernel hỗ trợ
ss -tinp
~~~

`eth0` và `10.60.2.30` chỉ là ví dụ; dùng interface và IP thực, đúng namespace/VRF. Nếu traffic đi qua `veth0`, `br0`, `tun0` hoặc tunnel khác, **feature của `eth0` không nhất thiết phản ánh packet tại hook của interface ảo**.

### 9.1. Những dòng thường gặp trong ethtool -k

Một output giả định có thể chứa:

~~~text
rx-checksumming: on
tx-checksumming: on
        tx-checksum-ipv4: on
        tx-checksum-ipv6: on
tcp-segmentation-offload: on
        tx-tcp-segmentation: on
        tx-tcp6-segmentation: on
generic-segmentation-offload: on
generic-receive-offload: on
large-receive-offload: off [fixed]
~~~

**Đây là output minh họa**, tên feature/indentation và trạng thái `[fixed]` có thể khác theo driver, kernel và phiên bản ethtool.

- `on`: feature được bật theo trạng thái báo cáo, **không** khẳng định mọi packet sử dụng.
- `off`: feature đang tắt; một chức năng khác có thể đảm nhiệm công việc tương tự.
- `[fixed]`: driver/kernel không cho đổi trạng thái feature đó qua cơ chế tương ứng, không phải “bị lỗi”.
- Đối với **bridge/veth/container**, feature có thể phản ánh offload ảo hóa chứ không phải NIC vật lý.

### 9.2. Counter nào giúp phân biệt lỗi thật?

| Quan sát | Bằng chứng bổ trợ | Không được kết luận vội |
| --- | --- | --- |
| TX host pcap báo hàng nghìn TCP checksum incorrect | `tx-checksumming: on`; peer ACK dữ liệu; không có remote checksum errors | NIC bị hỏng |
| Peer hoặc TAP báo checksum bad lặp lại | NIC RX checksum errors, switch/physical errors, drop/retrans tăng trong cùng cửa sổ | Chắc do một cấu hình offload mà không kiểm tra wire path |
| Host capture thấy super-packet > MTU | GSO/TSO on; capture ngoài NIC thấy segments nhỏ | Jumbo frames trên dây |
| Host RX packet count thấp | GRO on; TAP thấy nhiều packets; throughput bình thường | Packet loss |
| `rx_crc_errors`/`rx_errors` tăng | Điều tra cable/optic/link, driver, PHY/NIC, counters tương ứng | Chắc là TCP checksum lỗi; FCS và TCP checksum ở các lớp khác nhau |
| TCP retransmit tăng | `ss -ti`, TCP ACK/SACK, capture hai đầu, NIC drops | Tự động quy cho MTU hoặc checksum |

**Các counter có thể là tổng cộng từ lúc boot**, theo port hoặc theo queue; có thể bị reset sau restart/driver reload. Cần đo **delta counters** cùng một time window và xem định nghĩa chính xác của driver. Không dùng một ảnh chụp `rx_errors=500` để khẳng định 500 request HTTP vừa lỗi.

### 9.3. Vì sao không chạy ethtool -K trong pha quan sát?

`ethtool -K` là lệnh **thay đổi offload features**. Tắt `tso`, `gso`, `gro`, `tx` hay `rx` có thể:

- Tăng CPU và thay đổi throughput, latency, jitter hoặc packet rate.
- Làm biến mất hiện tượng trong host capture vì **thay vị trí/tính chất xử lý**, không nhất thiết sửa lỗi trên mạng.
- Ảnh hưởng mọi flow trên interface, gồm các dịch vụ không liên quan.
- Tạo khác biệt giữa **trước/sau test** khiến việc suy luận nguyên nhân ban đầu sai.

Trên hệ thống sản xuất, **không tắt offload để “thử cho sạch checksum”** khi chưa có phê duyệt, baseline performance và rollback. Nếu thật cần một test đối chứng, thực hiện trong lab hoặc thay đổi có kiểm soát, ghi trạng thái cũ/mới, phạm vi, thời gian và đánh giá impact.

## 10. tcpdump: chọn đúng bộ lọc và lưu đúng metadata

### 10.1. Bắt TCP/443 có giới hạn ở đúng nguồn

~~~bash
# Trên client Linux được phép, 150 gói, chỉ header đầu, có timestamp
sudo tcpdump -i eth0 -nn -tttt -vvv -S -s 160 -c 150 \
  'tcp and host 10.60.2.30 and port 443'

# Riêng SYN/SYN-ACK để xem MSS advertised trong TCP options
sudo tcpdump -i eth0 -nn -tttt -vvv -c 80 \
  'tcp and host 10.60.2.30 and port 443 and (tcp[tcpflags] & tcp-syn != 0)'

# Gói TCP data từ đúng client tới đúng server (filter chỉ minh họa)
sudo tcpdump -i eth0 -nn -tttt -vvv -c 100 \
  'src host 10.20.1.15 and dst host 10.60.2.30 and tcp port 443'
~~~

Các IP là địa chỉ nội bộ **minh họa**, không phải host phải scan/đo. Cần biết **đúng interface, hướng, IP nguồn thật sau NAT, proxy và cổng client**. `-S` hiển thị TCP sequence tuyệt đối thay vì relative ở tcpdump, có ích khi so hai capture, nhưng sequence ở hai đầu phải được ghép đúng flow. `-s 160` giới hạn số byte thu trên mỗi packet nhằm giảm dữ liệu payload; nếu packet options/encapsulation phức tạp, snap length đó có thể không chứa đủ header cần phân tích.

### 10.2. Bắt IPv4 và IPv6 đúng họ

~~~bash
# Gói IPv4 TCP tới IP ví dụ
sudo tcpdump -i eth0 -nn -tttt -vvv -c 100 \
  'ip and tcp and host 10.60.2.30 and port 443'

# IPv6 TCP tới địa chỉ tài liệu (thay IPv6 thật)
sudo tcpdump -i eth0 -nn -tttt -vvv -c 100 \
  'ip6 and tcp and host 2001:db8:100::20 and port 443'

# Đọc ICMPv4/v6 để phân biệt PMTUD hoặc unreachable
sudo tcpdump -i eth0 -nn -tttt -vvv -c 80 'icmp or icmp6'
~~~

`2001:db8::/32` thuộc dải IPv6 **cho tài liệu**, không phải server Internet để chạy thử. ICMP PTB có thể được **router trung gian** phát, nên bộ lọc chỉ theo IP server đôi khi bỏ sót thông báo quan trọng; phân tích quoted packet để ghép flow.

### 10.3. Lưu một PCAP ngắn trong lab để so sánh

Ví dụ chỉ trong **môi trường lab được phép** (không phải thao tác worker đang thực hiện với repository):

~~~bash
# Trong thư mục lab riêng có quyền ghi, giới hạn 100 packet
sudo tcpdump -i eth0 -nn -s 192 -c 100 \
  -w /tmp/tx-capture-lab.pcap \
  'tcp and host 10.60.2.30 and port 443'

# Đọc bản PCAP đã tạo; không gửi traffic mới
tcpdump -nn -tttt -vvv -S -r /tmp/tx-capture-lab.pcap
~~~

Lệnh `-w` ghi bytes capture, **không “sửa” checksum trong packet**. Cần lưu thông tin **interface, vị trí, offload state, kernel/driver, timestamp, time source, snaplen, capture filter, total packets received/dropped do libpcap nếu có**. Không gửi PCAP thô chứa địa chỉ/payload/metadata nhạy cảm ra ngoài mà chưa được phê duyệt.

### 10.4. Snaplen, checksum, packet length

Đừng nhầm ba con số:

| Trường | Ý nghĩa | Bẫy |
| --- | --- | --- |
| `captured length` / `frame.cap_len` | Số byte **đã lưu trong pcap** | Có thể bị cắt bởi snaplen |
| `frame length` / `frame.len` | Độ dài frame/packet **điểm capture báo** | Ở host offload, có thể là độ dài đối tượng logic, không phải wire frame |
| `ip.len` (IPv4) / thông tin payload length IPv6 | Độ dài được biểu diễn trong IP header khi phân tích | Ở super-packet có thể không phản ánh một packet wire độc lập |
| `tcp.len` | Số byte TCP payload được phân tích cho bản ghi | Có thể là payload của **GSO/GRO coalesced object** |
| TCP `MSS` trong SYN | Giới hạn TCP data mà **bên gửi SYN sẵn sàng nhận** | Không phải độ dài một gói data trên wire |

**Nếu snaplen quá ngắn**, Wireshark có thể báo không thể kiểm tra checksum hoặc missing bytes. Đó không phải xác nhận packet nguồn đã bị cắt trên dây. Với trace phục vụ điều tra checksum thật, cần thu đủ bytes để tính lại checksum **và** chọn đúng điểm capture, trong giới hạn bảo vệ dữ liệu.

## 11. Phân tích bằng Wireshark mà không tự tạo kết luận giả

Trong Wireshark, xác định:

1. **Capture source/interface** và thời gian. PCAP từ host TX có thể chứa dữ liệu chưa qua offload.
2. **Packet details:** IPv4 total length, IPv6 payload length, TCP segment data length, MSS trong SYN, TCP sequence/ACK, checksum/status.
3. **Expert Info:** các cảnh báo checksum, out-of-order, retransmission, zero window; xem **điều kiện/cách phân tích** trước khi diễn giải.
4. **Conversations/Follow Stream:** ghép đúng 4-tuple, tính thay đổi do NAT/proxy ở từng điểm.
5. **Display filters** chỉ để tập trung đúng flow, không thay đổi dữ liệu gốc.

Một số display filters hữu dụng (cú pháp có thể khác theo phiên bản Wireshark):

~~~text
tcp && tcp.port == 443
ip.addr == 10.60.2.30 && tcp.port == 443
ipv6.addr == 2001:db8:100::20 && tcp.port == 443
tcp.flags.syn == 1
tcp.len > 1460
tcp.analysis.retransmission
tcp.checksum.status
udp.checksum.status
~~~

Các trường `tcp.checksum.status`, `udp.checksum.status` thể hiện **trạng thái đánh giá checksum của dissector**, có thể phụ thuộc preference, snaplen và offload. Chúng **không tự xác định wire checksum error**. Các heuristic `tcp.analysis.retransmission` dựa trên những packet Wireshark thấy được, nên **capture bị mất packet, offload super-packet và timestamp/sequence khó hiểu có thể làm phân tích sai**.

### 11.1. Có nên tắt checksum validation trong Wireshark?

Một số phiên bản cho phép thay đổi preference xác minh TCP/UDP checksum. Tắt validation có thể **giảm cảnh báo giả** trên host capture và làm một số chức năng phân tích stream hành xử khác đi. Tuy nhiên:

- Đó là **thay đổi cách diễn giải/hiển thị**, không thay đổi packet và không sửa mạng.
- Nếu đang điều tra lỗi checksum thực, không nên giấu hoàn toàn trạng thái; giữ lại **raw PCAP** và ghi preference.
- Nếu cần kết luận về checksum trên wire, phải so capture ở nơi packet **đã qua TX offload** và quan sát RX errors/ACK/retransmission.

### 11.2. TCP sequence giúp ghép GSO với wire packets

Giả sử một bản ghi TX super-packet có `seq 1000:5380` (4380 byte TCP data). Ở capture peer sau segmentation, có thể thấy:

~~~text
TX host logical record:
  TCP seq=1000..5379, tcp.len=4380

Peer/wire records (giả định mỗi data segment 1460 byte):
  TCP seq=1000..2459, tcp.len=1460
  TCP seq=2460..3919, tcp.len=1460
  TCP seq=3920..5379, tcp.len=1460

Receiver ACK sau đó:
  ack=5380 (đã nhận byte đến 5379, nếu không có gap)
~~~

Tổng payload `1460 × 3 = 4380` khớp vùng sequence của đối tượng logic. Đây là **bằng chứng rất phù hợp với segmentation**, không phải ba fragment của một IP datagram. Trong thực tế có thể có SACK/retransmission, TCP timestamps/options và NAT/LB làm vị trí hoặc cách ghép phức tạp hơn; đừng ghép packet giữa hai trace chỉ từ thời gian.

## 12. Chiều gửi và chiều nhận: ma trận xác định offload nào gây biểu hiện

| Quan sát | TX checksum offload | TSO/GSO | GRO RX | Giả thuyết khác |
| --- | --- | --- | --- | --- |
| TX host báo bad TCP checksum, peer vẫn ACK dữ liệu | **Rất phù hợp** | Có thể cùng tồn tại | Không phải nguyên nhân chính ở TX | Sai checksum thật cần remote corroboration |
| TX host thấy `tcp.len` > MTU, peer thấy segments nhỏ | Có thể đồng thời partial checksum | **Rất phù hợp** | Không cần để giải thích TX | MTU path/tunnel, offload khác |
| Peer/wire nhiều packets, RX host chỉ thấy một data record lớn | Không chính | Không phải giải thích RX ở host nhận | **Rất phù hợp** | LRO/driver/capture loss |
| TAP trước server thấy checksum bad, server drops/retrans tăng | Ít phù hợp nếu TAP thật sự sau TX checksum | Không phải lời giải tự động | Không được bỏ qua lỗi thật | NIC/driver/corruption/physical errors |
| Chỉ một hướng bị mất data sau VPN, có ICMP PTB bị drop | Không đủ | Có thể làm trace khó đọc | Có thể che packet count | **PMTU black hole/ACL** đáng kiểm tra |
| RX host không thấy gói trong lúc peer bảo đã gửi | Chưa rõ | Chưa rõ | Không phải mặc định | Route, filter, NIC drop, capture hook, buffer loss |

**Không có một “mẫu hình offload” áp dụng cho mọi card mạng**. Thêm số liệu từ NIC feature state, capture độc lập, điểm capture, dòng TCP sequence và kết quả ứng dụng làm tăng độ tin cậy.

## 13. Đừng nhầm TCP retransmission với việc super-packet được tách ra

Một trace tại TX host có một bản ghi dữ liệu lớn và remote capture có mười bản ghi nhỏ **không có nghĩa sender retransmit mười lần**. Đó có thể là **segmentation bình thường**. Để xác định retransmission thật:

1. Ghép đúng TCP 4-tuple, kể cả thay đổi do NAT/LB/proxy.
2. Xem **TCP sequence ranges** bị gửi lặp lại ở cùng hướng, không chỉ đếm packet.
3. Đối chiếu ACK/SACK, thời điểm phát và bản ghi socket/stack nếu có.
4. Phân biệt **một vùng byte gốc được chia thành nhiều segments** với **một vùng byte đã gửi trước bị gửi lại**.
5. Kiểm tra capture drop counters: nếu mất packet trong pcap, Wireshark có thể gắn nhãn out-of-order/retransmission sai.

~~~text
Segmentation bình thường:
  seq 1000:2460
  seq 2460:3920
  seq 3920:5380
  (không lặp vùng byte)

Retransmission (ví dụ):
  seq 1000:2460 được gửi
  ...
  seq 1000:2460 lại được gửi
  (vùng byte lặp; cần ngữ cảnh ACK/SACK/timestamp)
~~~

**Lưu ý offload:** ở TX host, một bản ghi logic có thể bao phủ nhiều sequence bytes; ở peer, mỗi segment wire có sequence riêng. Một số Wireshark TCP analysis có thể báo “previous segment not captured”, “out of order” hoặc “ACKed unseen segment” khi **trace không đầy đủ hoặc có GRO/GSO**. Không lấy nhãn phân tích làm bằng chứng độc lập rằng đường truyền mất gói.

## 14. TCP MSS, MTU và ảnh hưởng trên TLS/HTTP

MSS được quảng bá trong gói **SYN**:

- Client SYN `MSS=1460` trên IPv4/MTU1500 thường cho biết **client muốn nhận** TCP data tối đa 1460 byte/segment.
- Server SYN/ACK `MSS=1460` cho biết **server muốn nhận** tối đa tương ứng.
- Sender còn phải tôn trọng **PMTU chiều gửi**, TCP/IP options và các giới hạn implementation.
- Một gateway có thể **MSS clamp** trong SYN/SYN-ACK; so MSS trước/sau gateway mới biết chính sách có làm việc.

**TSO/GSO không làm thay đổi giao kèo MSS của peer.** Chúng thay đổi **nơi và lúc phân đoạn** trong hệ thống; packet cuối cùng được phát ra vẫn phải tuân ràng buộc protocol/PMTU theo thiết kế.

### Một lỗi chẩn đoán thực tế

Triệu chứng: TCP SYN/SYN-ACK đi được, TLS handshake hoặc HTTP response lớn timeout. Host capture có `tcp.len=32768`, engineer suy “gói 32 KiB vượt MTU 1500 nên router drop” và hạ MTU server.

Điều cần làm thay thế:

1. Xác nhận `tcp.len=32768` có phải **super-packet TX/GSO** ở host không; so wire/peer capture.
2. Xem **các packet thật sau segmentation** có vượt **inner/outer PMTU** hay không.
3. Quan sát **IPv4 Fragmentation Needed (Type 3 Code 4)** hoặc **ICMPv6 Packet Too Big (Type 2 Code 0)** nếu MTU là giả thuyết.
4. Kiểm tra sender có nhận PTB, có giảm packet size, TCP retransmissions thực và receiver ACK/SACK không.
5. Đối chiếu TLS verify error, HTTP status/upstream logs để phân biệt certificate/backend lỗi với data-path loss.

**TCP/IP wire packet lớn hơn MTU** và **offload super-packet host lớn hơn MTU** là hai hiện tượng khác. Giảm MTU toàn mạng dựa chỉ trên capture host có thể làm hiệu năng xấu đi mà không sửa được lỗi ứng dụng.

## 15. UDP, QUIC và checksum/offload

Không phải offload chỉ liên quan TCP:

- NIC có thể hỗ trợ **UDP checksum offload** TX/RX.
- Một số kernel/NIC hỗ trợ **UDP segmentation offload (UDP GSO/USO)** và **UDP GRO** trong điều kiện cụ thể.
- QUIC chạy trên UDP và **không có TCP MSS**. Ứng dụng QUIC tự quản lý datagram size, packetization, ACK và PMTU probing theo implementation/giao thức.
- Một UDP datagram lớn có thể liên quan IPv4 fragmentation hoặc IPv6 source fragmentation, nhưng không được nhầm với **UDP GSO** khi kernel đang tạo nhiều UDP datagrams nhỏ trên wire.

### 15.1. Checksum trong IPv4 và IPv6 UDP

| Trường hợp | Cách hiểu |
| --- | --- |
| UDP IPv4 checksum `0x0000` | Trong UDP/IPv4 truyền thống, checksum bằng 0 có thể báo checksum không được sử dụng; cần xét packet/protocol và policy |
| UDP IPv6 checksum `0x0000` | Thông thường **không hợp lệ**, trừ các ngoại lệ zero-checksum được chuẩn hóa cho một số tunnel/ứng dụng đặc biệt và cấu hình tương ứng |
| Host TX UDP checksum incorrect | Có thể là partial checksum chờ NIC, tương tự TCP TX; không tự quy packet wire hỏng |
| Host RX UDP packet lớn > MTU | Có thể do UDP GRO/coalescing hoặc cách capture/tunnel, **không** mặc định jumbo frame |
| QUIC connection treo sau im lặng | Có thể do NAT/conntrack timeout, QUIC idle, packet loss hoặc PMTU; checksum offload không phải mặc định nguyên nhân |

**Quan trọng:** nếu phân tích một UDP/QUIC flow, **không tìm MSS trong TCP SYN** của một giao thức khác rồi suy ra giới hạn UDP. Hãy ghi UDP datagram length, IPv4/IPv6 packet size, PMTU và QUIC/application logs. Bản chụp trước UDP GSO có thể là **một biểu diễn nội bộ của nhiều datagram**; cần capture wire hoặc phân tích metadata được hỗ trợ để kết luận.

### 15.2. Khi nào nghi UDP checksum lỗi thật?

Một phương pháp có căn cứ:

1. Ghi flow thật `src IP:port → dst IP:port`, family và datagram ID/ứng dụng.
2. So host TX capture với capture **sau TX offload**, ưu tiên peer hoặc TAP.
3. Kiểm tra packet trên wire có checksum được tính đúng theo UDP/IP pseudo-header không (đúng snaplen và không bị fragment analysis thiếu bytes).
4. Đọc UDP receive errors và NIC driver counters đúng khoảng thời gian; so ứng dụng có nhận datagram không.
5. Loại trừ NAT/UDP state, firewall, ICMP PTB/PMTU, UDP socket buffer overflow, packet loss và app timeout.

Nếu chỉ host TX pcap cảnh báo bad nhưng peer đang nhận phản hồi hợp lệ, không kết luận ngay “UDP bị corruption”.

## 16. Container, veth, virtual switch và tunnel làm gì với trace?

Một flow trong Kubernetes/VM có thể được ghi ở **nhiều lớp**:

~~~mermaid
flowchart LR
    P["Pod/app<br/>veth nội bộ"] --> H["Host bridge/vSwitch<br/>veth peer"]
    H --> T["Tunnel/VXLAN<br/>inner + outer packet"]
    T --> N["Physical NIC<br/>TSO/GSO/checksum"]
    N --> W["Wire / switch / remote"]
    W --> R["Remote NIC<br/>RX checksum/GRO"]
    R --> Q["Remote host/pod"]
~~~

**Bốn bẫy thường gặp:**

1. **Hai capture cùng host trên veth và physical NIC không phải hai bản ghi của cùng một packet không đổi:** packet có thể được NAT/SNAT/DNAT, encapsulate, rewrite TTL/hop-limit, thay checksum hoặc phân đoạn.
2. **Độ dài inner/outer khác nhau:** VPN/VXLAN/Geneve/IPsec tăng overhead; capture ở tunnel có thể thấy inner TCP payload dài, còn underlay nhìn UDP outer packets. Không coi mọi UDP outer packet là QUIC.
3. **GSO/GRO trên veth và bridge:** interface ảo có thể trao đổi **GSO skb lớn** mà không đi qua một Ethernet physical MTU tương đương ngay tại điểm đó.
4. **Bắt ở `-i any`:** trên Linux có thể dùng cooked capture, link-layer representation khác và có thể thấy cùng một packet ở nhiều interface/hook tùy môi trường. Đừng đếm raw capture lines làm wire packet count.

Một load balancer/reverse proxy có thể **terminate TCP/TLS** và mở **một kết nối TCP thứ hai** tới backend. Nếu thấy seq/ACK, MSS và số packet hoàn toàn khác ở hai phía proxy, đó có thể là **hai TCP flows độc lập**, không phải TSO/GRO làm đổi sequence number của một kết nối xuyên suốt.

### NAT và checksum

Khi NAT thay đổi IP/port, checksum IP/TCP/UDP cần được điều chỉnh hoặc tính lại theo pseudo-header. Các công cụ có thể capture **trước/sau NAT** ở các hook khác nhau; checksum trong gói đang được xử lý có thể chưa có giá trị cuối. Vì vậy:

- Ghép **original/reply tuple** và mapping private→public khi so hai đầu.
- Đừng so trực tiếp checksum raw ở hai phía NAT như thể header y hệt.
- Nếu TCP/IP wire checksum ở **sau NAT** sai thật trên capture độc lập, cần điều tra NAT/driver/encapsulation thay vì chỉ nhìn TX host trước NAT.

## 17. Chẩn đoán theo thứ tự: bad checksum, giant packet hay mất gói thật?

~~~mermaid
flowchart TD
    A["PCAP báo bad checksum / packet lớn / retransmission"] --> B["Xác nhận interface, điểm capture, hướng, thời gian, flow"]
    B --> C{"Dấu hiệu chủ đạo?"}
    C -->|"Bad checksum ở TX host"| D["Đọc TX checksum offload, peer/wire capture"]
    C -->|"tcp.len vượt MTU ở TX"| E["Đọc TSO/GSO, wire segmentation, MSS/PMTU"]
    C -->|"Gói lớn ở RX host"| F["Đọc GRO/LRO, peer TX và TAP"]
    C -->|"Packet mất hoặc retrans"| G["Ghép TCP seq/ACK/SACK, capture hai phía, counters"]
    D --> H{"Peer/wire nhận checksum tốt?"}
    H -->|"Có"| I["Khả năng cảnh báo TX partial checksum"]
    H -->|"Không / chưa rõ"| J["Điều tra NIC/driver/corruption, filter/snaplen"]
    E --> K{"Wire packets phù hợp MTU?"}
    K -->|"Có"| L["GSO/TSO biểu diễn logic; không phải jumbo wire"]
    K -->|"Không / chưa rõ"| M["Điều tra MTU/tunnel/fragmentation/offload path"]
    F --> N["So RX count và sequence với peer capture"]
    G --> O["Xem packet loss thật, ICMP PTB, route, NIC errors, app"]
    I --> P["Ghi bằng chứng và mức chắc chắn"]
    J --> P
    L --> P
    M --> P
    N --> P
    O --> P
~~~

### 17.1. Checklist nhanh trước khi kết luận

1. **Flow:** nguồn/đích IP:port, protocol, IP family, NAT/proxy, route/VRF/namespace, request ID.
2. **Điểm capture:** TX hay RX, host/veth/bridge/tunnel/NIC/TAP, trước/sau NAT và segmentation.
3. **Offload state:** `ethtool -k` trên **đúng interface**, phiên bản kernel/driver/NIC/VM.
4. **Độ dài:** frame length/captured length, `ip.len`/IPv6 length, `tcp.len`, MSS trong SYN và PMTU.
5. **Checksum:** TCP/UDP/IP header? TX partial? Peer/wire validation? `-K` hoặc preference Wireshark có bị đổi?
6. **Sequence:** cùng byte range bị gửi lại thật hay chỉ là nhiều segments của một super-packet?
7. **Counters:** NIC errors, drops, qdisc, TCP retransmits và capture dropped packets **theo delta thời gian**.
8. **Ứng dụng:** DNS/TCP/TLS/HTTP/QUIC error thực; TCP ACK hay HTTP 200 không thay thế cho mỗi phép kiểm khác.
9. **Kết luận:** nói rõ điều đã thấy, điều chưa đo và test xác nhận tiếp; chưa thay offload/MTU trên production.

## 18. Lab quan sát không thay cấu hình sản xuất

### 18.1. Điều kiện lab

Thực hiện trên **hai VM/máy thử nghiệm do bạn quản lý**, với dịch vụ TCP/HTTPS test có quyền truy cập. Không cần mở cổng trái policy, không cần tắt offload:

| Thành phần | Ví dụ lab | Cần ghi |
| --- | --- | --- |
| Client TX | `10.20.1.15`, NIC `eth0` | Kernel/driver, `ethtool -k`, MTU, source port |
| Server RX | `10.60.2.30`, NIC `eth0` | Offload RX/GRO, kết quả request/ACK |
| Điểm wire độc lập (tùy chọn) | TAP/SPAN hoặc capture trên thiết bị được phép | Vị trí/khả năng SPAN loss, thời gian, snaplen |
| Ứng dụng thử | HTTPS health/body test được cho phép | Dung lượng nhỏ, không sinh tải quá mức, TLS verify bật |
| Đồng hồ | UTC, NTP/chrony/status hai đầu | Clock offset/uncertainty khi so timestamp |

### 18.2. Thu baseline chỉ đọc

~~~bash
# Trên client/server tương ứng
date -u '+%Y-%m-%dT%H:%M:%S%z'
ip -br link
ethtool -k eth0
ethtool -S eth0
ip -s link show dev eth0

# Nếu dịch vụ TCP đang có kết nối, xem MSS/PMTU/retrans ở host đó
ss -tinp
~~~

Ghi nguyên output khi chưa xảy ra sự cố, rồi **lặp sau phép thử** để tính delta counters. Đừng coi `tx-checksumming=on` hoặc `generic-receive-offload=on` là nguyên nhân; chỉ là bối cảnh phân tích trace.

### 18.3. Capture ở client và server

~~~bash
# Client: ghi ngắn trên interface TX, đúng server IP
sudo tcpdump -i eth0 -nn -tttt -vvv -S -s 160 -c 200 \
  'tcp and host 10.60.2.30 and port 443'

# Server: từ terminal/máy riêng, bắt cùng flow ở phía nhận
sudo tcpdump -i eth0 -nn -tttt -vvv -S -s 160 -c 200 \
  'tcp and host 10.20.1.15 and port 443'
~~~

Chỉ gửi 1–vài request lab được phép. Nếu TLS endpoint ở `10.60.2.30` có certificate cho hostname `api.internal.example.test`, client gọi bằng hostname với SNI và CA trust đúng:

~~~bash
# Chỉ trong lab có endpoint/certificate hợp lệ, không dùng --insecure
curl --connect-timeout 5 --max-time 15 -v \
  --resolve api.internal.example.test:443:10.60.2.30 \
  https://api.internal.example.test/health
~~~

**Health response nhỏ chưa đủ tạo một data super-packet**, nên nếu không thấy TSO/GSO biểu hiện cũng không có nghĩa feature tắt. Trong lab có endpoint tải dữ liệu lớn được phê duyệt, có thể dùng một response vừa phải để quan sát; **không tự chạy traffic generator khối lượng lớn lên production**.

### 18.4. Ghi kết quả không phỏng đoán

| Quan sát | TX host | Wire/peer | Kết luận phù hợp |
| --- | --- | --- | --- |
| TCP checksum incorrect | Có | Peer nhận checksum hợp lệ/ACK | **Phù hợp TX checksum offload**; không chứng minh packet hỏng |
| TCP data record 29.200 B | Có | Nhiều segments nhỏ có seq liên tục | **Phù hợp TSO/GSO**; không chứng minh jumbo |
| RX host record lớn, peer wire có nhiều packets | — | RX đã coalesce packet | **Phù hợp GRO/LRO**, cần xem feature state |
| Receiver checksum errors tăng, packet không được nhận | Có/không | Wire capture độc lập cũng thấy lỗi | Nghi **checksum corruption thực**, điều tra NIC/driver/path |
| TCP retransmit sau ICMP PTB bị chặn | TX host có nhiều repeated seq | Router/PTB counters khớp | Ưu tiên **PMTU/ACL**, không gọi mặc định là offload bug |

## 19. Bài tập đọc traces mô phỏng

Giả sử một flow TCP IPv4, MSS cơ bản 1460 byte, TCP sequence tính theo byte, NAT/proxy không làm đổi flow trong phép thử. Các số liệu **được dựng để luyện phân tích**, không phải capture của một hệ thống thật.

~~~text
NIC client eth0: MTU 1500
ethtool -k: tx-checksumming on, tso on, gso on
NIC server: rx-checksumming on, gro on

CLIENT HOST TX CAPTURE
  T=10.000  TCP seq 1000:5380, tcp.len=4380, checksum incorrect

TAP/WIRE CAPTURE
  T=10.001  TCP seq 1000:2460, tcp.len=1460, checksum valid
  T=10.002  TCP seq 2460:3920, tcp.len=1460, checksum valid
  T=10.003  TCP seq 3920:5380, tcp.len=1460, checksum valid

SERVER HOST RX CAPTURE
  T=10.004  TCP seq 1000:5380, tcp.len=4380 (coalesced)
  T=10.005  TCP ACK 5380

Application: data received, HTTP response success
NIC counters: no increase in checksum/CRC errors during window
~~~

### Câu hỏi và gợi ý đáp án

**Câu 1.** TX capture thấy `tcp.len=4380` trên Ethernet MTU 1500. Có chứng minh frame jumbo chạy trên dây không?

*Đáp án:* Không. TAP cho thấy **ba segments 1460 byte** trên wire, phù hợp TSO/GSO. Host TX thấy biểu diễn logic trước segmentation.

**Câu 2.** Vì sao TX host báo checksum incorrect nhưng TAP báo checksum valid?

*Đáp án:* Có thể vì TX checksum offload hoàn thiện checksum sau điểm capture host. TAP quan sát packet sau hoàn thiện; peer nhận và ACK bình thường củng cố nhận định.

**Câu 3.** Receiver thấy một bản ghi 4380 byte. Vì sao không nhất thiết server nhận một IP packet dài 4380 trên dây?

*Đáp án:* GRO/LRO có thể gộp nhiều packet tương thích trước điểm RX capture; TAP chứng minh ba packets wire nhỏ.

**Câu 4.** Tổng payload thực được xác nhận qua sequence ranges là bao nhiêu?

*Đáp án:* `5380−1000=4380` byte; `1460×3=4380` byte. Các ranges không chồng nhau nên đây là segmentation liên tiếp, chưa phải retransmission.

**Câu 5.** Nếu Wireshark đếm một bản ghi TX và ba bản ghi TAP, có thể báo mạng “nhân ba packet” không?

*Đáp án:* Không. Do TSO/GSO chia một super-packet thành nhiều wire segments; phải xác định đơn vị đo và điểm capture.

**Câu 6.** Nếu một lần khác TAP ghi checksum sai thật ở nhiều packet, server tăng `rx_csum_errors` và TCP không ACK, có nên bỏ qua vì TX offload đang bật?

*Đáp án:* Không. Bằng chứng ở điểm độc lập **sau TX offload** cùng receiver errors gợi ý lỗi thật; cần kiểm tra NIC/driver/physical path, snaplen, quoted fields và điều kiện thay đổi.

**Câu 7.** Trong trace peer chỉ có packet 1 và 3, không thấy packet 2. Có thể kết luận packet 2 bị mất trên mạng không?

*Đáp án:* Chưa. Packet 2 có thể mất vì capture buffer/filter/SPAN oversubscription; cần kiểm tra capture drops, ACK/SACK và dữ liệu ở đầu gửi/nhận.

**Câu 8.** Khác biệt chính giữa TSO và GRO trong ví dụ?

*Đáp án:* TSO xử lý **segmentation ở TX**; GRO xử lý **aggregation ở RX**. Chúng đều làm bản ghi host khác wire packet count nhưng theo hai hướng khác nhau.

**Câu 9.** Tắt checksum validation trong Wireshark sẽ làm packet không còn hỏng trên mạng chứ?

*Đáp án:* Không. Đó chỉ là tùy chọn phân tích/hiển thị, không thay NIC, kernel hoặc nội dung wire.

**Câu 10.** TLS certificate verify fail sau khi TCP established có được giải thích mặc định bằng TSO/GRO không?

*Đáp án:* Không. Cần đọc SAN/SNI/chain/CA/clock/ứng dụng. Offload có thể tác động biểu diễn packet, nhưng lỗi kiểm tra danh tính TLS có nguyên nhân riêng nếu client đã nhận chứng thư.

**Câu 11.** UDP/QUIC datagram ở host TX có vẻ lớn hơn MTU: nên đọc MSS từ TCP SYN ở đâu?

*Đáp án:* **Không có TCP MSS trên QUIC**. Đọc UDP datagram size, UDP GSO metadata nếu có, IPv4/IPv6 PMTU, checksum và capture wire/peer; kiểm tra QUIC logs và NAT/timeout.

**Câu 12.** Một trường checksum `bad` trên capture host TX và một dòng kernel `rx_crc_errors` tăng ở **peer khác** có đủ để ghép cùng sự cố không?

*Đáp án:* Chưa. CRC thuộc Ethernet FCS/link và có thể ở interface/flow/thời điểm khác; phải so đồng hồ, interface, counters delta, 4-tuple và packet ở wire/peer. TCP checksum và L2 CRC là hai loại lỗi khác.

## 20. Sáu tình huống chẩn đoán thực tế

### A. “Mọi packet TLS đều bad checksum” trên chính client gửi

**Triệu chứng:** TX capture từ app gọi HTTPS hiển thị hàng nghìn `TCP checksum incorrect`. Web/API vẫn trả response bình thường, không tăng retransmission.

**Bằng chứng:** `ethtool -k` có TX checksum offload bật, pcap tại server thấy checksum valid/ACK, NIC errors không tăng.

**Kết luận tạm:** rất phù hợp **checksum chưa hoàn thiện tại TX capture**, không có bằng chứng wire corruption. Không nên tắt TX offload sản xuất chỉ để xóa cảnh báo Wireshark.

### B. Host hiển thị packet 64 KiB, switch MTU 1500

**Triệu chứng:** Người phân tích thấy `tcp.len` rất lớn ở host, cho rằng MTU network sai.

**Bằng chứng:** TSO/GSO bật, capture TAP sau NIC cho thấy nhiều packet nhỏ phù hợp MTU; không có oversize frame/error counter.

**Kết luận:** host capture đang nhìn **super-packet trước segmentation**. Nếu ứng dụng vẫn lỗi, tiếp tục điều tra nơi gói thật bị drop (ACL, PMTU, loss) thay vì hạ MTU mọi interface.

### C. RX capture gộp dữ liệu, timing trông bất thường

**Triệu chứng:** Server capture có một packet TCP data `32 KiB` mỗi vài mili giây, còn phía client phát hàng chục packets liên tiếp; throughput vẫn bình thường.

**Bằng chứng:** GRO hoặc LRO bật ở RX, sequence ranges tương thích; TAP hoặc capture trước GRO nhìn nhiều packets.

**Kết luận tạm:** **receive aggregation** có thể làm mất độ chi tiết timing ở host capture. Không dùng số packet RX host làm wire packets/sec hoặc suy jitter microsecond mà chưa kiểm tra điểm đo.

### D. Receiver báo checksum errors và mất packet thật

**Triệu chứng:** Server tăng receiver checksum errors và application timeout, retransmission tăng; capture độc lập có thể xác nhận một số packets checksum sai.

**Bằng chứng cần thu:** driver counters theo delta, link CRC/FCS errors, TAP/wire capture có đủ snaplen, peer capture, NIC firmware/driver change, ảnh hưởng theo port/source.

**Kết luận:** Không được quy mặc định cho TX capture false positive. Cần điều tra khả năng **lỗi thực** ở NIC/driver/physical path/encapsulation, đồng thời xác nhận capture và counter đúng flow.

### E. Packet lớn mất sau VPN: offload hay PMTU?

**Triệu chứng:** TCP handshake qua VPN tốt, upload lớn treo. Host TX thấy GSO super-packet 32 KiB.

**Phân tích đúng:** Capture sau segmentation tại tunnel ingress và router cho thấy IPv4 DF packet 1500 gặp outer/inner path MTU 1450; router phát ICMP Fragmentation Needed nhưng firewall chặn nó. Retransmission lặp lại.

**Kết luận tạm:** bằng chứng mạnh nghiêng về **PMTUD black hole**, không phải bản thân super-packet 32 KiB “chạy trên dây”. TSO/GSO chỉ làm host capture khó đọc; cần khôi phục PMTUD/tunnel MTU và kiểm tra TCP MSS đúng phạm vi.

### F. Hai trace trước/sau proxy có sequence và checksum khác

**Triệu chứng:** Client→LB có SYN MSS 1460 và checksum TX incorrect; LB→backend có SYN MSS 1380, seq khác và remote packet count khác.

**Giả thuyết:** Proxy/LB **terminate TCP/TLS và mở connection mới**, hoặc có NAT/MSS clamping; ngoài ra offload trên hai host khác nhau.

**Phép thử:** đọc proxy connection logs/upstream tuple, capture SYN hai chặng và cấu hình TLS termination; không cố ghép seq bytes của **hai TCP connections độc lập** như một flow để tính loss.

## 21. Quy trình xử lý và mẫu biên bản

~~~mermaid
flowchart TD
    A["Ứng dụng có lỗi hoặc trace có checksum/length bất thường"] --> B["Chốt src/dst/proto, DNS/IP, route, TLS/HTTP symptoms"]
    B --> C["Ghi điểm capture TX/RX, host/veth/tunnel/NIC/TAP"]
    C --> D["Đọc MTU/MSS, offload features và counters tại điểm"]
    D --> E["So checksum/len/seq/ACK trong 2 capture và timestamps"]
    E --> F{"Sai khác do pipeline offload có bằng chứng?"}
    F -->|"Có"| G["Ghi false artifact, không đổi config chỉ vì PCAP"]
    F -->|"Chưa rõ"| H["Thử capture wire/peer, phân biệt packet loss/PMTU/driver"]
    G --> I["Đối chiếu app result và giám sát"]
    H --> I
    I --> J["Báo điều đã xác minh, giả thuyết khác, next step"]
~~~

### 21.1. Checklist trước khi đề xuất thay đổi

1. **Mô tả lỗi thực:** timeout TCP/UDP, TLS verify, HTTP status, rate, timestamp UTC và phạm vi host/site.
2. **Flow thật:** source/destination IP:port trước/sau NAT, IPv4/IPv6, protocol, route/VRF/netns, proxy/LB/tunnel.
3. **Point of capture:** TX/RX, tên interface, vật lý/ảo, trước/sau segmentation và NAT, snaplen, số packet bị drop bởi capture.
4. **Offload state:** checksum TX/RX, TSO, GSO, GRO, LRO trên đúng interface; driver/kernel/firmware/VM environment.
5. **Checksum:** TCP/UDP/IP header, source pseudo-header, preference/validation mode, TX partial hay lỗi wire có peer corroboration.
6. **Kích thước:** IP total length, TCP payload, SYN MSS, PMTU và overhead tunnel, đặc biệt nếu packet host > MTU.
7. **Thứ tự dữ liệu:** TCP seq/ACK/SACK, retransmission thật hay các segments của một object, app byte count.
8. **Counters:** NIC RX/TX/CRC/checksum, qdisc drops, retransmissions và capture loss theo thời gian, không lấy totals không timestamp.
9. **Loại trừ nguyên nhân khác:** DNS, firewall/NAT state, PMTUD, network congestion, TLS/HTTP/backend/QUIC.
10. **Khắc phục có kiểm soát:** chỉ thay offload/MTU/driver hoặc policy khi cần, có change approval, A/B và rollback; xác minh end-to-end sau xử lý.

### 21.2. Mẫu thu bằng chứng

~~~text
Incident ID, thời gian UTC, timezone/offset của các nguồn:
Ứng dụng / giao thức: TCP/TLS/HTTP/UDP/QUIC:
Client và server hostname, IPv4/IPv6, src/dst IP:port:
Route, VRF, namespace, proxy/LB, NAT mapping, VPN/tunnel:
Triệu chứng thật và baseline: error, loss, latency, throughput:
Vị trí capture A/B/C (TX/RX, host/bridge/NIC/TAP, interface):
Kiểu file PCAP, snaplen, filter, drops tại điểm capture:
Kernel, NIC model/driver/firmware, VM/veth/overlay:
ethtool -k checksum TX/RX, TSO/GSO/GRO/LRO ở từng interface:
MTU interface/tunnel, PMTU, TCP MSS trong SYN từng chiều:
Gói nghi vấn: frame.len, frame.cap_len, ip.len, tcp.len:
TCP seq/ACK/SACK và số byte ứng dụng đã nhận:
Checksum header raw/validation status ở capture TX và wire/peer:
Tương quan TX super-packet → từng wire segments → RX GRO:
NIC/qdisc/capture drop/CRC/checksum counters trước/sau:
ICMP Frag Needed/ICMPv6 PTB nếu có, đường về và flow quoted:
Log TLS/HTTP/app, request ID, packet loss và connection timeout:
Giả thuyết có chứng cứ và giả thuyết còn mở:
Điểm cuối thấy packet, điểm đầu không thấy, giới hạn quan sát:
Thay đổi được phê duyệt, hiệu năng/rollback, xác minh sau xử lý:
Kết luận với mức chắc chắn và người xác nhận:
~~~

### 21.3. Ví dụ kết luận bảo vệ được trước đối chiếu hai trace

> **Quan sát:** Trên client TX, một bản ghi có `tcp.len=4380` và `checksum incorrect`, trong khi NIC MTU 1500. `ethtool -k` cho thấy TSO/GSO và TX checksum offload bật. Capture độc lập phía sau NIC ghi ba TCP segments `tcp.len=1460` có sequence ranges liên tục và checksum hợp lệ; server xác nhận nhận đủ dữ liệu và ACK tới byte kế tiếp.
>
> **Kết luận:** Bằng chứng phù hợp mạnh với **GSO/TSO làm bản ghi TX host lớn hơn wire segments**, đồng thời **checksum TX chưa được hoàn thiện tại thời điểm capture**. Không có bằng chứng từ mẫu này rằng jumbo frame trái MTU hoặc packet checksum sai đã chạy trên dây.
>
> **Giới hạn:** Chứng minh chỉ cho flow và time window được đo; không tự loại trừ lỗi ở các flow khác, trên interface khác hoặc sự cố xảy ra thời điểm khác.
>
> **Bước tiếp:** Giữ nguyên offload nếu chưa có lý do hiệu năng/kỹ thuật để thay; tiếp tục chẩn đoán app lỗi (nếu còn) bằng sequence/ACK, NIC counters, PMTU/ICMP, TLS/HTTP logs ở đúng nơi. Chỉ thực hiện thay đổi có kiểm soát sau khi khoanh vùng được nguyên nhân.

## 22. Ghi nhớ

**Packet capture tại host là ảnh chụp của một điểm trong pipeline xử lý, không mặc nhiên là bản sao từng frame trên dây.** TX checksum offload có thể khiến checksum trong host PCAP có vẻ sai dù NIC gửi checksum hợp lệ. **TSO/GSO** có thể làm bản ghi TX mang data vượt MTU trước segmentation; **GRO** có thể làm RX host thấy một bản ghi lớn thay cho nhiều wire packets. Các hiệu ứng này **không giống IP fragmentation, không chứng minh jumbo frames và không đủ để suy packet loss**.

Thứ tự chẩn đoán nên nhớ: **xác định flow thật và điểm capture → đọc offload features/MTU/MSS → phân biệt TCP sequence ranges, checksum và packet length ở TX/RX → so wire/peer capture và counters → tách lỗi thật ở NIC, PMTU, firewall/NAT, TCP/TLS/HTTP/QUIC → kết luận có giới hạn → chỉ thay cấu hình khi đã có bằng chứng và phê duyệt**. Bằng cách đó, ta tránh “sửa” một cảnh báo giả do offload trong khi bỏ sót nguyên nhân mạng thực sự.
