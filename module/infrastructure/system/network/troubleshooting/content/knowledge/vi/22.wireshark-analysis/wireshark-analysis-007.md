# Đọc thống kê cuộc hội thoại, đồ thị thời gian và tốc độ dữ liệu

Một nhóm vận hành nhận được báo cáo “mạng chậm lúc 10:20”. Trong Wireshark, một TCP conversation có hơn 8 MB dữ liệu, biểu đồ I/O có một đỉnh lớn, và vài packet được gắn nhãn `TCP Retransmission`. Có thể kết luận đường truyền bị nghẽn hay mất gói? **Chưa thể.** Thống kê conversation cho biết **những packet mà điểm bắt gói đã quan sát**; đồ thị thời gian cho biết **cách chúng phân bố theo các khoảng đo**; còn băng thông/throughput/goodput là những đại lượng **có mẫu số, chiều và tầng giao thức khác nhau**. Một đỉnh dữ liệu có thể là tải bình thường, một lần bulk transfer, burst do application batching hoặc tác động capture/offload. Một nhãn retransmission có thể chịu ảnh hưởng của gói bị mất **ngay tại bộ bắt**, không nhất thiết mất trên mạng.

Bài thuộc chương **Phân tích Wireshark** của module `NETWORK_TROUBLESHOOTING`. Trong quy trình chẩn đoán DNS, IP, routing, TCP, TLS và HTTP, chúng ta cần chuyển từ “nhìn ảnh pcap” sang **đọc thống kê có ngữ cảnh**: ai nói chuyện với ai, lưu lượng đi hướng nào, bắt đầu và kéo dài bao lâu, mức tải thay đổi khi nào, có thực sự tồn tại lỗi transport hay application, và bằng chứng nào còn thiếu. Cách làm phải dựa vào phép đo và log chứ không thay đổi cấu hình mạng theo phỏng đoán.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

- Sử dụng các bảng **Statistics → Protocol Hierarchy**, **Endpoints**, **Conversations** để tìm flow liên quan và phân biệt endpoint, conversation, TCP stream, request/response.
- Đọc **Packets**, **Bytes**, hai chiều **A → B/B → A**, **Start**, **Duration** và các cột rate nếu phiên bản Wireshark hiển thị; xác định giới hạn do capture filter, display filter, snaplen và capture drops.
- Dựng và diễn giải **Statistics → I/O Graphs** theo cửa sổ 100 ms, 1 s, 10 s; phân biệt packet rate, byte rate, bit rate và đỉnh/bình quân.
- Dùng **TCP Stream Graphs** như Time-Sequence, Throughput và RTT để liên hệ data, ACK, SACK, retransmission, receive window và hành vi ứng dụng.
- Tính throughput từ bytes và duration, phân biệt **link capacity, captured throughput, TCP goodput và application useful throughput**, không cộng nhầm nhiều tầng hoặc đếm retransmitted bytes như dữ liệu hữu ích.
- Ghép timeline Wireshark với log DNS/TCP/TLS/HTTP bằng IP:port, `tcp.stream`, request/trace ID, UTC/offset và capture direction.
- Nhận diện các bẫy **TSO/GSO/GRO, checksum offload, NAT/proxy, IPv4/IPv6, ECMP, capture loss** trước khi kết luận có bottleneck.
- Lập biên bản sự cố có con số, đơn vị, mốc thời gian, phương pháp đo và độ tin cậy.

## 2. Bốn tầng câu hỏi khi mở một capture

Trước khi xem đồ thị, hãy xác nhận:

| Tầng câu hỏi | Cần trả lời | Công cụ/chế độ phù hợp |
| --- | --- | --- |
| **Phạm vi** | PCAP lấy ở đâu, trong khoảng nào, có mất packet, có filter gì? | Capture metadata, interfaces, file properties, capture options |
| **Ai nói chuyện?** | IP/port nào, TCP hay UDP, endpoint nào chiếm lưu lượng? | Protocol Hierarchy, Endpoints, Conversations |
| **Khi nào?** | Flow nào bắt đầu trước, đỉnh rate tại giây nào, có khoảng im lặng? | Time display, I/O Graphs, Time-Sequence graph |
| **Tại sao ứng dụng chậm?** | DNS, SYN/SYN-ACK, TLS, TTFB, TCP retransmissions, ACK/window hay backend? | Packet details, TCP Stream Graphs, Follow Stream, app/proxy logs |

**Đọc theo thứ tự**: metadata → tổng quan protocol → conversation/stream cụ thể → đồ thị theo thời gian → packet và log theo mốc. Đi thẳng vào một packet màu đỏ có thể tạo thiên kiến rằng màu đỏ là “nguyên nhân lỗi”; màu sắc/Expert Info chỉ là **tín hiệu phân tích cần kiểm chứng**.

### 2.1. Workflow ngắn

~~~mermaid
flowchart TD
    A["Nhận PCAP + mô tả sự cố"] --> B["Kiểm tra điểm capture, clock, thời lượng, filter và drops"]
    B --> C["Protocol Hierarchy / Endpoints"]
    C --> D["Conversations → chọn đúng 4-tuple và chiều"]
    D --> E["Apply display filter / tcp.stream"]
    E --> F["I/O Graphs theo nhiều interval"]
    F --> G["TCP Stream Graphs + TCP seq/ACK + packet timing"]
    G --> H["Ghép request ID, NAT/proxy, TLS/HTTP logs"]
    H --> I["Kết luận quan sát, giả thuyết, giới hạn, phép thử tiếp"]
~~~

## 3. Hiểu nguồn dữ liệu trước khi tin bất cứ con số nào

### 3.1. Capture filter khác display filter

| Loại bộ lọc | Áp ở đâu? | Hậu quả với thống kê |
| --- | --- | --- |
| **Capture filter** (BPF, ví dụ `tcp port 443`) | Khi ghi gói từ interface | Gói không khớp **không nằm trong file**, không khôi phục được bằng display filter |
| **Display filter** (Wireshark, ví dụ `tcp.port == 443`) | Khi xem một file đã bắt | Gói vẫn có trong file; một số cửa sổ thống kê/đồ thị có thể tính theo **displayed packets** hoặc dùng filter riêng |
| **Graph filter** trong I/O Graphs | Ở từng dòng graph/timeseries | Chỉ các packet match filter của dòng đó được tính theo cách graph định nghĩa |
| **Selection/Apply as Filter** từ Conversations | Thường tạo biểu thức lọc cho cặp endpoint/port | Cần xem biểu thức tạo ra có đúng IP family, direction và port hay không |

Ví dụ một PCAP ban đầu chỉ bắt TCP/443: Protocol Hierarchy có thể **không hiển thị DNS query**, không phải vì client không dùng DNS mà vì capture filter đã loại UDP/TCP/53 hoặc DoH diễn ra chỗ khác.

**Lưu ý phiên bản:** trong Wireshark, tùy phiên bản và mục thống kê, một tùy chọn như **Limit to display filter** có thể có hoặc không; I/O Graphs thường có **display filter theo từng graph**. Khi chụp kết quả, hãy ghi rõ **bảng/graph hiện có giới hạn theo display filter hay không**. Không suy rằng filter ở packet list mặc nhiên áp cho tất cả dialog.

### 3.2. File có thể thiếu packet

Một capture không đầy đủ có thể do:

- Bắt đầu **giữa** TCP connection hoặc dừng trước FIN/RST/response.
- NIC/driver/kernel capture ring bị quá tải; `tcpdump` hoặc Wireshark báo **dropped by kernel**.
- `snaplen` nhỏ khiến một packet chỉ lưu một phần header/payload.
- Switch SPAN/TAP bị oversubscribe, chỉ mirror một chiều, packet mất vì sensor hoặc link.
- Bắt sai interface/network namespace/VRF hoặc bỏ qua đường NAT/proxy.
- TSO/GSO/GRO làm **một bản ghi trong host PCAP không tương ứng một frame wire**.

Vì vậy các số **Packets** và **Bytes** trong Conversations thường là **lượng đã được ghi/diễn giải từ file**, không phải xác nhận tuyệt đối mọi byte đã phát trên dây. Nếu capture chỉ có một chiều, chỉ số hai chiều sẽ lệch; nếu capture dừng sớm, `Duration` và rate bình quân bị méo.

### 3.3. Timestamp và độ phân giải

Phải phân biệt:

- **Capture timestamp:** thời điểm packet được timestamp ở sensor/host; có thể là kernel/software hoặc hardware và có sai số.
- **Wall clock UTC/local time:** cách hiển thị ngày giờ, offset múi giờ.
- **Relative time:** số giây từ gói đầu trong file hoặc mốc tham chiếu của Wireshark.
- **Delta time:** chênh giữa hai packet theo cách Wireshark tính; khi chỉ lấy displayed packets, delta giữa hai packet được hiển thị có thể khác delta giữa hai packet liên tiếp **trong file**.
- **Log event time** và **log ingestion time:** hai mốc khác nhau ở ứng dụng/proxy/collector.

Trong một PCAP, việc lấy hai timestamp để tính duration không phụ thuộc timezone hiển thị nếu chúng cùng trục. Khi ghép **hai PCAP từ hai host**, phải biết clock offset và uncertainty; một chênh 2 ms giữa hai trace **không chứng minh** gói đi mất 2 ms nếu hai clock lệch ±50 ms.

## 4. Statistics → Protocol Hierarchy: trước khi chọn conversation

Protocol Hierarchy cho biết những protocol lớp trên/lớp dưới mà bộ giải mã (dissector) nhận diện được và các thống kê liên quan. Số liệu có thể là **gói/byte được quy cho từng protocol hoặc cấp trong cây**, không được cộng bừa các dòng cha và con như các protocol độc lập.

Một ví dụ minh họa:

~~~text
Frame
  Ethernet
    Internet Protocol Version 4
      TCP
        TLS
    Internet Protocol Version 6
      TCP
        TLS
      UDP
        QUIC
    ARP
~~~

**Đọc đúng:** Nếu TCP, TLS nằm trên cùng packet thì cộng `TCP bytes + TLS bytes` thành tổng đường truyền sẽ **đếm lại dữ liệu nhiều lớp**. Cũng có thể cùng một TCP flow được decode là TLS, HTTP/2 hoặc `Data` tùy cổng, ALPN, keys và Wireshark version; “không nhìn thấy HTTP” không chứng minh không có HTTP trên đường truyền đã mã hóa.

### 4.1. Câu hỏi có thể trả lời

1. Capture này chủ yếu TCP hay UDP? Có IPv4 lẫn IPv6?
2. Có DNS, ARP, ICMPv6 ND, ICMP PTB hoặc ICMP Destination Unreachable trong file không?
3. Có VLAN, tunneling, QUIC, TLS, HTTP/2 được decode không?
4. Tỷ lệ protocol trong **capture được lọc** có đại diện traffic toàn mạng không?

**Giới hạn:** Protocol Hierarchy không cho biết ngay flow nào bị loss/timeout. Dùng nó để tìm phạm vi, sau đó xuống Endpoints/Conversations và packet/time.

## 5. Endpoints khác Conversations

### 5.1. Endpoints: những đầu mút xuất hiện

Trong **Statistics → Endpoints**, Wireshark nhóm lưu lượng theo đầu mút ở lớp tương ứng: Ethernet MAC, IPv4 address, IPv6 address, TCP/UDP endpoint IP:port, tùy tab và bản Wireshark.

Các cột có thể nêu địa chỉ, packet, byte và đôi khi lượng TX/RX theo endpoint. **Một IP của load balancer xuất hiện nhiều không đồng nghĩa một application user gây tải**. Một endpoint có thể đại diện hàng nghìn client sau NAT, hoặc một proxy có hàng nghìn upstream connection.

### 5.2. Conversations: quan hệ giữa hai đầu mút

Trong **Statistics → Conversations**, một dòng thường biểu diễn lưu lượng giữa **A và B** ở một protocol tab, với chiều A→B và B→A, packet/byte count, start/duration, đôi khi rate. Ở tab TCP/UDP, endpoint có IP và port.

Ví dụ giả định:

~~~text
TCP conversation:
  Address A = 10.20.1.25:54010
  Address B = 10.60.2.30:443
  A → B: 1.200 packets, 2.400.000 frame bytes
  B → A: 4.310 packets, 5.400.000 frame bytes
  Total: 5.510 packets, 7.800.000 frame bytes
  Relative start: 12,000 s
  Duration observed: 40,000 s
~~~

**A không nhất thiết là client**, nhất là khi capture bắt đầu giữa phiên, qua NAT hoặc Wireshark chọn thứ tự địa chỉ theo logic bảng. Xác định **ai chủ động gửi SYN**, request, DNS name, TLS SNI và địa chỉ/port thực trước khi gán nhãn chiều “upload/download”. Tên/cột và cách sắp A/B có thể khác theo phiên bản.

### 5.3. Cẩn trọng với “conversation = phiên ứng dụng”

- Một **TCP connection** có thể mang nhiều HTTP/1.1 requests (keep-alive), HTTP/2 multiplexed streams hoặc WebSocket lâu dài.
- Một **HTTP request** có thể retry qua nhiều TCP connections hoặc nhiều upstream/backend.
- UDP không có TCP handshake; một UDP conversation chỉ là quan hệ endpoint/protocol trong tập packet, không chứng minh session application vẫn sống.
- Nếu cặp IP:port được **tái sử dụng theo thời gian**, grouping có thể cần thêm `tcp.stream` hoặc timestamp/SYN để tránh gộp nhầm hai kết nối.
- Một **reverse proxy** tạo ít nhất hai conversation riêng: client↔proxy và proxy↔backend. Đừng cộng bytes hai chặng rồi gọi đó là dữ liệu người dùng nhận: packet có thể là bản sao/tầng chuyển tiếp của một payload.

## 6. Đọc từng cột trong Conversations có ngữ cảnh

| Cột/nhóm giá trị | Ý nghĩa thực dụng | Bẫy phân tích |
| --- | --- | --- |
| `Address A / Address B` | Cặp endpoint của conversation | NAT, LB, IPv6 temporary address; A không chắc là người khởi tạo |
| `Port A / Port B` hoặc IP:port | TCP/UDP endpoint theo tab | Không dùng source port để kết luận bên đó gửi request |
| `Packets A→B / B→A` | Số packet capture/giải mã gán cho mỗi chiều | Capture drops, capture filter, GRO/TSO làm count khác wire |
| `Bytes A→B / B→A` | Byte count theo cách thống kê file/phiên bản | Không mặc định là TCP app payload hoặc wire bit count |
| `Start` | Thời điểm packet đầu tiên của conversation trong capture | Nếu bắt giữa phiên, không phải thời điểm SYN/khởi tạo thật |
| `Duration` | Thời gian giữa packet sớm nhất và muộn nhất đã quan sát ở conversation | Không tự bằng thời gian TLS handshake, HTTP request hoặc TCP connection lifetime thật |
| `Bits/s / Bytes/s` nếu có | Rate tính theo byte/time trong phạm vi thống kê | Mẫu số, lọc và đơn vị cần kiểm tra; đỉnh burst bị bình quân hóa |

**Về byte count:** nhiều bảng thống kê conversation sử dụng kích thước frame/packet từ capture chứ không phải **TCP payload duy nhất**. Có thể có Ethernet header, encapsulation, retransmission, ACK-only và TLS overhead. Đọc chi tiết cột và cách tính trong phiên bản phần mềm đang dùng; khi cần throughput theo TCP payload, phải tính trên `tcp.len`/sequence với phương pháp phù hợp.

### 6.1. Dựng bảng điều tra riêng

| Trường nên ghi | Ví dụ minh họa |
| --- | --- |
| Flow identifier | `tcp.stream == 7`, `10.20.1.25:54010 ↔ 10.60.2.30:443` |
| Source point | `client-eth0 TX`, trước NAT và trước NIC offload |
| Capture window | `2026-12-08T03:20:00Z–03:21:00Z` |
| Observed flow window | `03:20:12Z–03:20:52Z`; 40 s |
| Direction | A→B client upload, B→A server response **đã xác nhận bằng SYN/request** |
| Bytes theo table | 2.400.000 B và 5.400.000 B |
| Rate bình quân | A→B 0,48 Mb/s; B→A 1,08 Mb/s, **trên 40 s** |
| Kết luận bước đầu | B→A chiếm nhiều captured bytes hơn, **không đủ chứng minh nghẽn** |

## 7. Chọn đúng conversation rồi lọc packet

Một quy trình Wireshark thường dùng:

1. Mở đúng PCAP/PCAPNG, xem metadata và chiều packet đã có.
2. Vào **Statistics → Conversations**, chọn **TCP** hoặc **UDP** theo vấn đề.
3. Sắp theo **Bytes** để tìm nhóm nhiều dữ liệu; sắp theo **Packets** nếu nghi packet-rate storm; theo **Duration/Start** nếu cần timeline.
4. Chọn đúng cặp IP:port theo app/log, sử dụng **Apply as Filter → Selected** hoặc thao tác tương đương ở phiên bản đang dùng.
5. Xác nhận **display filter được tạo**; thêm `tcp.stream == N` sau khi chọn packet của TCP connection cần nghiên cứu.
6. Xem SYN/SYN-ACK, TLS handshake, HTTP (nếu có thể decode) và gói kết thúc để kiểm tra đó là đúng session.
7. Sau đó mới mở **I/O Graphs** hoặc **TCP Stream Graphs** cho flow đã xác định.

Ví dụ display filters:

~~~text
# Chọn toàn bộ một TCP stream theo index Wireshark gán trong file:
tcp.stream == 7

# Cặp endpoint IPv4, không phụ thuộc chiều:
ip.addr == 10.20.1.25 && ip.addr == 10.60.2.30 && tcp.port == 443

# Chiều client → server (cần đúng port thật):
ip.src == 10.20.1.25 && ip.dst == 10.60.2.30 &&
tcp.srcport == 54010 && tcp.dstport == 443

# Chọn UDP stream nếu dissector/phân loại cung cấp field:
udp.stream == 4
~~~

**Các dòng có `#` trên là chú giải**, không phải một filter nhiều dòng dán nguyên xi vào ô Display Filter. Trong giao diện, dùng **một biểu thức hợp lệ** tại một thời điểm. `tcp.stream` là index theo **file và kết quả TCP dissector**, không phải TCP connection ID toàn cục giữa hai PCAP khác nhau. Không dùng `tcp.stream == 7` từ file client để mặc định tìm đúng stream số 7 ở file server.

### 7.1. IPv6, NAT và proxy

Với IPv6, dùng `ipv6.addr`, `ipv6.src`, `ipv6.dst` (các field theo phiên bản) và kiểm tra prefix/scope. Khi capture trước/sau NAT, tuple có thể biến đổi:

~~~text
Client LAN:
  10.20.1.25:54010      → 198.51.100.20:443

Gateway WAN sau SNAT:
  203.0.113.10:61001   → 198.51.100.20:443

Server:
  203.0.113.10:61001   → 198.51.100.20:443
~~~

Hai IP `198.51.100.20` và `203.0.113.10` nằm trong **dải tài liệu TEST-NET**, không phải mục tiêu Internet thực để thử. Muốn liên kết hai conversation ở LAN/WAN phải có **NAT mapping**, packet timing, TCP sequence và log. Nếu LB/proxy terminate TCP, upstream là **stream khác có sequence/ACK khác**; liên kết bằng request/trace ID, proxy logs và khoảng thời gian, không ghép tùy tiện sequence ở hai TCP connections.

## 8. Đo throughput đúng công thức, đơn vị và mẫu số

**Throughput** trong ngữ cảnh chung là lượng dữ liệu quan sát được mỗi đơn vị thời gian. **Bandwidth/link capacity** là khả năng danh định/thiết kế của đường, không được suy bằng một average throughput thấp. **TCP goodput** gần nghĩa lượng **dữ liệu TCP hữu ích, không đếm lặp retransmission**, được nhận trong một khoảng thời gian; **application goodput** còn loại TLS/framing/HTTP overhead và chỉ tính payload có ích của ứng dụng.

### 8.1. Công thức cơ bản

Với byte count `B` trong cửa sổ `Δt` tính theo giây:

\[
\mathrm{Bytes/s}=\frac{B}{\Delta t},
\qquad
\mathrm{bits/s}=\frac{8B}{\Delta t}.
\]

Nếu muốn **Mb/s hệ thập phân**:

\[
\mathrm{Mb/s}=\frac{8B}{\Delta t \times 10^6}.
\]

Ví dụ 5.400.000 byte trong 40 giây:

\[
\frac{5\,400\,000\times8}{40\times10^6}=1{,}08\ \mathrm{Mb/s}.
\]

**1 MB** có thể được dùng cho 1.000.000 byte trong một số đồ thị, còn **1 MiB = 1.048.576 byte**. Khi công bố throughput, **định rõ** dùng MB hay MiB, bit/s hay byte/s và cửa sổ bao nhiêu giây.

### 8.2. Conversation rate là bình quân trong cửa sổ được quan sát

Với ví dụ ở mục 5:

- A→B: `2.400.000 × 8 / 40 = 480.000 bit/s = 0,48 Mb/s`.
- B→A: `5.400.000 × 8 / 40 = 1.080.000 bit/s = 1,08 Mb/s`.
- Cả hai chiều cộng: `7.800.000 × 8 / 40 = 1.560.000 bit/s = 1,56 Mb/s`.

Những phép tính chỉ minh họa **rate từ byte count trong bảng**; không tự là TCP goodput. Nếu capture file kéo dài 60 giây mà flow chỉ xuất hiện trong 40 giây, chia `5.400.000` byte cho **60 s** cho kết quả **0,72 Mb/s** của cả file/cửa sổ, khác **1,08 Mb/s** của conversation trong 40 s. **Cả hai con số có thể đúng**, nhưng trả lời **hai câu hỏi khác nhau**.

### 8.3. Tại sao tổng byte không đủ chứng minh nhanh hay chậm?

Hai flow đều truyền 5,4 MB:

- Flow X truyền đều trong 40 s → **1,08 Mb/s** bình quân.
- Flow Y truyền 5,4 MB trong 2 s, rồi không có dữ liệu trong 38 s → **21,6 Mb/s trong pha truyền** nhưng cũng **1,08 Mb/s nếu lấy cửa sổ 40 s**.

Không thể suy **peak throughput** từ total bytes và tổng Duration mà không đọc **phân bố theo thời gian**. Vì vậy ta chuyển sang **I/O Graphs**.

## 9. Statistics → I/O Graphs: biến thống kê thành chuỗi thời gian

I/O Graphs chia thời gian thành các **bins/intervals** và tính số liệu theo packet khớp filter. Các phiên bản Wireshark khác nhau có giao diện và tên tùy chọn khác nhau, nhưng nguyên tắc chung:

- Trục X: thời gian (thường relative seconds, có thể chọn cách hiển thị khác).
- Trục Y: **Packets/Tick**, **Bytes/Tick**, **Bits/Tick** hoặc thống kê nâng cao/field calculation nếu phiên bản hỗ trợ.
- **Interval/Tick:** độ rộng mỗi khoảng đo, ví dụ 100 ms, 1 s, 10 s.
- **Filter từng graph:** chỉ packet phù hợp mới đóng góp vào dòng đó.
- Style: line, impulse, bar, dots… phục vụ hình thức đọc, không thay phép tính.

### 9.1. Đỉnh data-rate phụ thuộc interval

Xét dữ liệu chiều server→client trong 40 giây. **Các bin dưới đây được căn theo mốc đầu của flow (t=0 là packet đầu tiên của flow)** để luyện tính toán. I/O Graphs có thể dùng mốc đầu **toàn capture** và chia bin theo trục thời gian đó; nếu flow bắt đầu ở giây thứ 12 của file, các bin 10 giây mặc định của capture không nhất thiết trùng các khoảng 0–10, 10–20… của flow. Cần quy đổi mốc thời gian và kiểm tra cách căn bin trước khi so peak:

| Khoảng giây | Captured bytes B→A | Packets quan sát | Rate bình quân trong khoảng |
| --- | ---: | ---: | ---: |
| `[0,10)` | 100.000 B | 80 | **0,08 Mb/s** |
| `[10,20)` | 100.000 B | 80 | **0,08 Mb/s** |
| `[20,30)` | 4.000.000 B | 3.200 | **3,20 Mb/s** |
| `[30,40)` | 1.200.000 B | 950 | **0,96 Mb/s** |
| **Cộng** | **5.400.000 B** | **4.310** | **1,08 Mb/s trên 40 s** |

~~~mermaid
xychart-beta
    x-axis ["0-10s", "10-20s", "20-30s", "30-40s"]
    y-axis "Mb/s trung bình theo bin 10s" 0 --> 3.5
    bar [0.08, 0.08, 3.2, 0.96]
~~~

Đây là **số liệu mô phỏng, không phải capture thực**. Nếu chọn tick **10 s**, đỉnh đang thấy là **3,20 Mb/s**. Nếu đổi tick thành **1 s**, có thể có một giây chứa 780.000 B → **6,24 Mb/s**. Nếu đổi tick thành 100 ms, đỉnh tức thời có thể cao hơn nữa. **Không so trực tiếp “peak 10 s” với “peak 100 ms”** như cùng một chỉ số.

### 9.2. Packets/tick không tự là packet rate

Giả sử 250 packets trong tick 0,5 s:

\[
\mathrm{packets/s} = \frac{250}{0{,}5}=500\ \mathrm{pps}.
\]

Như vậy đồ thị hiển thị **250 packets/tick** với interval 0,5 s **không có nghĩa 250 pps**. Với Bytes/Tick cũng tương tự: nếu 100.000 byte trong bin 0,5 s thì `100.000 × 8 / 0,5 = 1,6 Mb/s`, không phải 0,8 Mb/s.

Tùy phiên bản, trục Y có thể đã là **rate per second** hoặc là **per tick**. Đọc nhãn và tooltip/cấu hình Y axis trước khi chuyển đổi đơn vị; nếu trục Y đã hiển thị bit/s, **không chia thêm cho interval lần nữa**.

### 9.3. Kích thước interval làm biến dạng cách đọc

| Interval | Lợi ích | Rủi ro |
| --- | --- | --- |
| 100 ms | Thấy burst ngắn, microburst, ACK/data pacing ở mức thô | Nhiều điểm rỗng/nhiễu, timestamp/capture loss ảnh hưởng |
| 1 s | Dễ đọc spike theo giây và tương quan log app | Có thể che burst rất ngắn |
| 10 s | Nhìn xu thế tải trong vài phút | Làm phẳng những đỉnh một vài trăm ms |
| 60 s | So với monitoring theo phút hoặc giờ | Không phù hợp khẳng định độ trễ một request 200 ms |

**Không có interval mặc định đúng cho mọi incident.** Chọn theo thời gian đặc trưng: TCP timeout vài giây nên xem 100 ms–1 s; batch job vài phút có thể xem 1–10 s; trend dài có thể dùng 60 s nhưng cần quay lại interval ngắn khi thấy spike.

## 10. Lập nhiều graph để tách hướng và hiện tượng

Một cấu hình I/O Graphs mang tính minh họa:

| Đường | Filter khái niệm | Y axis gợi ý | Trả lời |
| --- | --- | --- | --- |
| **Toàn capture** | Không filter hoặc `frame` | Packets/Tick | Có spike traffic tổng không? |
| **Một TCP stream** | `tcp.stream == 7` | Bytes/Tick | Flow này chiếm bao nhiêu và lúc nào? |
| **Client→Server** | `tcp.stream == 7 && ip.src == 10.20.1.25` | Bytes/Tick | Upload/TCP request bùng vào lúc nào? |
| **Server→Client** | `tcp.stream == 7 && ip.src == 10.60.2.30` | Bytes/Tick | Download/response có bị ngắt quãng? |
| **TCP retransmissions** | `tcp.stream == 7 && tcp.analysis.retransmission` | Packets/Tick | Heuristic retransmission tăng vào cửa sổ nào? |
| **ICMP errors** | `icmp || icmpv6` | Packets/Tick | Có PTB/unreachable tương quan không? |

**Các graph chỉ mang tính chỉ dẫn.** Field availability và tên ở Wireshark phụ thuộc phiên bản/dissector; `icmpv6` là tên protocol display filter thường gặp cho ICMPv6, trong vài công cụ/syntax có thể viết khác. Với IPv6 phải dùng `ipv6.src` thay `ip.src`. TCP stream của chặng sau proxy khác chặng trước proxy.

### 10.1. “Đường đỏ” không đồng nghĩa bất thường

Một quy trình dùng đồ thị:

1. Bật/đặt tên từng series và **ghi filter đầy đủ**.
2. Xem thời gian của đỉnh và event log theo UTC; nhớ I/O Graphs thường dùng relative time.
3. So **baseline cùng flow/khung giờ/tải** và các site khỏe; spike 5 Mb/s có thể là rất nhỏ so với capacity.
4. Đối chiếu packet ở đỉnh: TLS application data, SYN flood, ACK-only, retrans, UDP probe, backup job?
5. Kiểm tra có **gói bị mất trong capture** đúng lúc peak không; một đồ thị rỗng giữa spike có thể do capture ring drop.
6. Chỉ kết luận bottleneck khi có **bằng chứng hiệu năng**: queue/drop counters, RTT/retransmission, throughput plateau dưới nhu cầu, server/client resource và ứng dụng.

### 10.2. Tốc độ link và throughput

Một interface 1 Gb/s có thể chỉ đang truyền 3 Mb/s; **không có cơ sở gọi nó bão hòa** chỉ từ pcap. Ngược lại, một lưu lượng 3 Mb/s có thể làm quá tải một **VPN tunnel với shaping 2 Mb/s** hoặc một thiết bị xử lý rất yếu. Muốn nói nghẽn cần biết **capacity thực của đoạn nghi ngờ**, các luồng khác, bursts, queue/packet drop, tài nguyên gateway và hướng truyền. Một pcap chỉ bắt đúng một flow **không hiển thị tất cả traffic chiếm đường**.

## 11. TCP Stream Graphs: đồ thị thời gian của một kết nối cụ thể

Với một packet của TCP connection đã chọn, Wireshark thường có nhóm **Statistics → TCP Stream Graphs** hoặc đường dẫn tương đương ở menu/context (tên và vị trí thay đổi theo phiên bản), gồm một số đồ thị như:

- **Time-Sequence Graph (Stevens)**: các TCP sequence numbers theo thời gian, thường nhấn mạnh dữ liệu từ một hướng.
- **Time-Sequence Graph (tcptrace)**: biểu diễn tiến triển sequence/data, ACK/window theo khả năng của phiên bản.
- **Throughput Graph**: biểu diễn lưu lượng theo thời gian cho TCP stream; cần đọc công thức/đơn vị của Wireshark phiên bản đang dùng.
- **Round Trip Time (RTT) Graph**: các mẫu RTT mà Wireshark suy được từ packet/ACK đã capture.
- Các graph khác như **Window Scaling** hoặc đồ thị cụ thể có thể xuất hiện tùy bản, nhưng không phải luôn có.

**Không nhầm TCP Stream Throughput Graph với I/O Graphs:** chúng có thể dùng **định nghĩa Y axis, cách tính, tập packet và cửa sổ khác nhau**. Không lấy một đường có nhãn “throughput” làm application goodput nếu chưa xác định dữ liệu và cách thống kê.

### 11.1. TCP Time-Sequence Graph

Một mô tả khái niệm:

~~~text
TCP byte sequence (Y)
 ^
 |                         _________
 |                    ____/
 |               ____/
 |          ____/
 |_________/
 +--------------------------------------> Time (X)
~~~

- **Đường tiến đều:** sender tiếp tục chuyển byte theo thời gian; độ dốc biểu thị tốc độ tiến triển sequence theo đơn vị byte/s ở cách trình bày tương ứng.
- **Đoạn gần ngang:** không thấy sequence mới trong khoảng đó; có thể do sender chưa có dữ liệu, congestion window, receiver window, chờ ứng dụng, idle, loss hoặc thiếu packet capture.
- **Các đoạn/gói chồng sequence:** có thể là retransmission hoặc reordering/segmentation artifact; xem TCP ACK/SACK và packet.
- **Bước nhảy đột ngột:** burst sender/app, capture miss hoặc cách graph vẽ; không tự chứng minh link có burst trên wire.

**TCP sequence không phải tổng bytes thành công ở application.** Sequence tăng khi dữ liệu **được gửi**, chưa bảo đảm bên nhận ứng dụng đã xử lý. Nếu muốn ước lượng lượng dữ liệu **được ACK**, cần đọc cumulative ACK và SACK/sequence, cùng caveats khi capture thiếu.

### 11.2. RTT Graph

TCP RTT trong Wireshark thường được ước lượng từ các **packet data/SYN và ACK tương ứng mà capture quan sát được**, theo thuật toán dissector. Một số trường phân tích như `tcp.analysis.ack_rtt` có thể dùng để xem sample.

Đừng diễn giải nó thành:

- “Độ trễ ứng dụng = TCP RTT”: HTTP TTFB còn có server processing, proxy/backend queue và nhiều pha khác.
- “Mỗi packet đều có RTT chính xác”: delayed ACK, cumulative ACK, retransmission và việc thiếu một chiều làm hạn chế sample hợp lệ.
- “RTT giữa hai host từ hai PCAP có cùng giá trị”: vị trí capture nằm khác nhau và clock khác.

Một RTT Graph tăng từ 20 ms lên 150 ms **có thể** phù hợp congestion/queueing hoặc route thay đổi, nhưng phải so timestamp, retransmissions, ACK/window, queue counters và các kết nối khác. Một spike RTT đơn độc không chứng minh firewall đang drop.

### 11.3. Throughput Graph

TCP Stream Throughput Graph có thể giúp thấy **các pha truyền dữ liệu** và khoảng chững. Trước khi diễn giải, xác nhận:

1. Hướng đang vẽ là client→server hay server→client? Có chọn đúng stream?
2. Trục Y là **byte/s, bit/s, dữ liệu trong sliding window hay đại lượng khác** ở phiên bản đó?
3. Biểu diễn dựa trên **data sent**, **bytes ACKed** hay cách thống kê của dissector?
4. Một TCP stream có thể chứa nhiều request; throughput theo stream không tự là throughput của một request.
5. Trên PCAP host có TSO/GRO, packet count và timestamps có thể bị gộp.

## 12. Đọc TCP data, ACK và receiver window trên cùng timeline

Muốn biết **vì sao** throughput giảm, kết hợp nhiều tín hiệu:

| Quan sát | Có thể phù hợp | Cần kiểm tra thêm |
| --- | --- | --- |
| Data sequence tiến rồi ngừng, không có retransmission | Sender không có dữ liệu, app chờ, congestion/flow control | App logs, TCP send queue, window, server processing |
| Data retransmissions tăng; ACK/SACK báo gap | Loss/reordering hoặc capture artifact | Capture hai phía, TCP seq ranges, NIC/qdisc drops |
| Advertised receive window giảm tới 0 | Receiver không theo kịp xử lý/đọc socket | `tcp.analysis.zero_window`, receiver CPU/app, buffer |
| RTT/ACK delay tăng cùng queue counters | Congestion/queueing có thể xảy ra | Link utilization, queue drops, đường về ACK |
| Chỉ một chiều có data, chiều kia chủ yếu ACK | Tính chất transfer không đối xứng thường gặp | Phân biệt HTTP upload/download, test đúng chiều |
| TCP hoàn tất nhưng HTTP TTFB lớn | App/proxy/backend xử lý chậm hoặc network data phase | HTTP request ID, upstream timing, TLS/proxy logs |

### 12.1. TCP ACK là tiến triển nhận byte, không phải application completion

Trong TCP, **cumulative ACK=N** thường có nghĩa bên nhận đã nhận tất cả byte trước N theo logic TCP (trong phạm vi seq space). Nó **không chứng minh** ứng dụng đã xử lý payload hay database transaction thành công. Ví dụ một server có thể ACK toàn bộ request body trước khi application trả HTTP 503.

**SACK** cung cấp thông tin về các khoảng dữ liệu đã nhận ngoài thứ tự, nếu hỗ trợ/được thương lượng. Đọc SACK để phân biệt reordering và mất gói khi có đầy đủ data/ACK; khi capture chỉ một chiều hoặc bắt giữa phiên, Wireshark có thể không suy chính xác.

### 12.2. Receive window và throughput

Một TCP receiver window nhỏ/zero có thể hạn chế tốc độ sender **dù link còn dư băng thông**. Tại Wireshark:

- Giá trị window raw trong TCP header có thể phải xét **window scaling option** thương lượng ở SYN/SYN-ACK.
- Nếu capture bắt đầu giữa phiên, dissector có thể không biết window scale; **không mặc định** window size hiển thị là kích thước thật đã scale.
- Cảnh báo `TCP ZeroWindow` hay `Window Full` là tín hiệu quan sát, không tự xác nhận ứng dụng nhận chậm là nguyên nhân gốc.

**Không quy tất cả throughput thấp cho network congestion.** TCP flow control do receiver, congestion control do sender, application pacing, CPU/TLS encryption, proxy buffering, disk IO hoặc bandwidth shaping đều có thể gây plateau.

## 13. Retransmission, duplicate ACK và Expert Info: xem như giả thuyết

Wireshark có các field phân tích như:

~~~text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.spurious_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.lost_segment
tcp.analysis.out_of_order
tcp.analysis.zero_window
tcp.analysis.ack_rtt
~~~

Các field/heuristic và độ khả dụng tùy phiên bản. Một packet có thể được Wireshark gắn **retransmission** nếu một vùng TCP sequence xuất hiện lại theo logic nhìn thấy, nhưng:

- Capture có thể **bỏ lỡ packet gốc hoặc ACK**, dẫn đến nhãn sai hoặc không đủ ngữ cảnh.
- **TCP reordering** khác retransmission; hai hiện tượng đều có thể sinh duplicate ACK và SACK.
- **TSO/GSO/GRO** thay đổi bản ghi host trước segmentation/sau aggregation, gây khó so packet count và timestamp.
- Capture ở hai phía **proxy** có TCP streams khác sequence, không phải retransmission xuyên qua proxy.
- Packet mang `RST`/`FIN` chưa chứng minh “firewall chặn”; cần định vị ai phát và packet có tới nơi không.

### 13.1. Công thức retransmission rate cần nói rõ mẫu số

Ví dụ trong **một chiều** của TCP stream, Wireshark đánh dấu 20 packets retransmission trên 2.000 **data packets được quan sát** trong một cửa sổ:

\[
\frac{20}{2000}\times100\%=1\%.
\]

Đây là **tỷ lệ packet bị gắn nhãn retransmission theo mẫu và filter đã nêu**. Không tự gọi đó là **packet loss rate của đường 1%** vì một packet loss có thể kích hoạt nhiều lần retransmission; một retransmission có thể do timeout giả, reordering, capture artifact và các chiều/phân đoạn khác nhau. Nếu tính trên toàn bộ TCP packets gồm ACK-only, tỷ lệ còn khác.

### 13.2. So dữ liệu với ACK để tìm tiến triển thật

~~~text
TX gốc:       seq 1000:2460
TX kế:        seq 2460:3920
TX kế:        seq 3920:5380
RX ACK:       ack 2460, sau đó ack 5380

Sự kiện khác:
TX gửi lại:   seq 2460:3920
SACK/cum ACK: phải xem trước/sau để hiểu có gap/loss/reordering
~~~

Nếu dữ liệu đã được ACK rồi sender vẫn gửi lại một vùng seq vì rối loạn đường/timeout, có thể là **spurious retransmission**; cần packet timing, ACK path và đối chiếu capture hai đầu. Một đoạn sequence đi chậm không phải bằng chứng đơn lẻ của lỗi route.

## 14. Offload ảnh hưởng thống kê packet và đồ thị

Với packet capture trên host hiện đại:

- **TSO/GSO phía TX:** một bản ghi lớn ở host có thể trở thành **nhiều TCP packets** trên wire; `frame.len`/`tcp.len` có thể lớn hơn MTU thực. Byte count thường không chênh theo cùng tỷ lệ packet count, nhưng chi tiết overhead sẽ khác.
- **GRO/LRO phía RX:** nhiều packet wire có thể được **gộp** thành một bản ghi logical, làm số packets/tick giảm và time granularity thô hơn.
- **TX checksum offload:** bản host TX báo checksum incorrect vì checksum chưa được NIC hoàn thiện; không tự là wire corruption.
- **RX checksum offload:** có thể làm packet lỗi bị xử lý/loại trước điểm capture hoặc cung cấp metadata trạng thái; phải đọc driver counters và capture point.
- **Capture -i any/veth/bridge/tunnel:** một packet có thể xuất hiện nhiều lần, qua encapsulation hoặc được quan sát ở nhiều hook; raw packets/s có thể bị đếm hai lần.

### 14.1. Ví dụ thống kê sai nếu dùng một host capture

~~~text
TX host capture (TSO on):
  1 TCP logical record, tcp.len = 4.380 byte

TAP / peer trước RX GRO:
  3 TCP wire segments, tcp.len = 1.460 byte mỗi gói

RX host capture (GRO on):
  1 TCP coalesced record, tcp.len = 4.380 byte
~~~

Nếu tính **packets/s** từ ba trace, kết quả có thể là **1, 3 và 1 packets** trong một khoảng tương ứng, dù payload logic như nhau. Nếu tính **frame bytes**, overhead headers theo từng segment trên wire khác overhead của super-packet host. **Không ghép các bảng thống kê từ các điểm capture khác nhau mà không chuẩn hóa đơn vị và ghi offload state.**

### 14.2. Một đồ thị có peak packet rate thấp không chứng minh không có microburst

Khi TX GSO chia packet sau điểm capture, một burst **30 wire packets trong vài trăm microsecond** có thể xuất hiện như **một record logical** trong pcap host; I/O Graph 1 s có thể càng che đỉnh. Để nghiên cứu microburst trên link, dùng telemetry NIC/switch queue hoặc TAP/hardware timestamps đủ độ phân giải, không suy chỉ từ Wireshark graph host.

## 15. NAT, LB và HTTP/2: conversation có thể che cấu trúc ứng dụng

### 15.1. Một TCP conversation có thể mang nhiều yêu cầu

HTTP/1.1 keep-alive có thể gửi nhiều requests tuần tự; HTTP/2 có thể multiplex nhiều streams đồng thời trong một TCP connection. Nếu TLS mã hóa, Wireshark có thể chỉ nhận diện TLS application data mà **không thấy URL/status/TTFB request** nếu không có cơ chế giải mã hợp lệ được cấp quyền.

Do đó:

- **Conversation Duration 60 s** không có nghĩa một HTTP request mất 60 s.
- **1 MB TCP bytes** không có nghĩa 1 MB HTTP response body; có TLS record, HTTP framing/headers, ACK/retransmission và các request khác.
- **Graph B→A nhiều bytes** có thể do nhiều HTTP/2 streams của nhiều nghiệp vụ, không chỉ request lỗi.
- **Follow TCP Stream** ở TLS mã hóa không tự tiết lộ HTTP payload plaintext; tránh yêu cầu tắt TLS chỉ để phân tích.

### 15.2. Proxy/TLS terminator: hai cuộc hội thoại

~~~mermaid
flowchart LR
    C["Client 10.20.1.25"] -->|"TCP 1 + TLS + HTTP"| P["Proxy/LB<br/>terminates TCP/TLS"]
    P -->|"TCP 2 / TLS hoặc HTTP"| B["Backend 10.60.2.30"]
    C -. "Request ID / trace ID" .-> B
~~~

Nếu client→proxy có throughput 10 Mb/s còn proxy→backend chỉ 2 Mb/s, **không được kết luận proxy mất 8 Mb/s**. Chúng có thể khác payload, cache hit, compression, rate limiting, connection reuse, protocol, sample windows và số requests. Phải ghép request/trace ID, upstream address, byte counters và time window trước khi gán bottleneck.

### 15.3. Dual-stack IPv4/IPv6

Cùng hostname có A/AAAA và nhiều VIP. Một lần browser/`curl` thông thường có thể chọn/fallback khác nhau; chẩn đoán phải ghi remote IP và family. Trong Wireshark, dùng `ip.addr` cho IPv4, `ipv6.addr` cho IPv6, đúng SNI/port, và tránh gộp kết quả hai đường có RTT/MTU/firewall khác nhau.

## 16. Tính throughput, goodput và retransmitted bytes trên một ví dụ

Giả sử cửa sổ 10 s của một hướng TCP có:

| Đại lượng theo trace | Giá trị giả định | Ý nghĩa |
| --- | ---: | --- |
| Captured frame bytes | **1.500.000 B** | Gồm nhiều header/ACK/retransmission tùy filter |
| Tổng `tcp.len` của data packets | **1.200.000 B** | Tổng TCP payload xuất hiện trong trace, **có thể đếm lặp** khi retransmit |
| TCP data bytes độc nhất theo sequence, được ACK | **1.000.000 B** | Ước lượng TCP goodput theo byte data đã được xác nhận |
| TLS/HTTP/framing overhead trong data đã ACK | **100.000 B** | Giả định đã đo/biết trong lab, không tự lấy được từ TLS ciphertext |
| Application useful bytes | **900.000 B** | Payload nghiệp vụ thực nhận/đã xác minh trong lab |

Các phép tính **trong 10 s**:

\[
\mathrm{Captured\ frame\ rate}
=\frac{1\,500\,000\times8}{10}=1{,}20\ \mathrm{Mb/s}.
\]

\[
\mathrm{TCP\ payload\ rate\ (counting\ retransmitted\ bytes)}
=\frac{1\,200\,000\times8}{10}=0{,}96\ \mathrm{Mb/s}.
\]

\[
\mathrm{TCP\ goodput}
=\frac{1\,000\,000\times8}{10}=0{,}80\ \mathrm{Mb/s}.
\]

\[
\mathrm{Application\ useful\ throughput}
=\frac{900\,000\times8}{10}=0{,}72\ \mathrm{Mb/s}.
\]

**Các giá trị này có tính sư phạm và giả định rõ cách đo**, không phải pipeline tính được bằng cách “nhìn một cột Conversations”. Đặc biệt, Wireshark không tự xác nhận bao nhiêu **HTTP payload nghiệp vụ** được xử lý khi TLS ciphertext chưa được giải mã. TCP goodput dựa trên unique bytes/ACK còn cần capture hai chiều đầy đủ, xử lý retransmission, sequence wrap/SACK và các trường hợp TCP đặc biệt.

### 16.1. “Throughput thấp” có thể là điều gì?

Nếu link quảng cáo 1 Gb/s nhưng application chỉ nhận 0,72 Mb/s:

- Ứng dụng có thể **chỉ gửi 900 KB trong 10 s** do rate limit hoặc truy vấn database.
- Receiver TCP window có thể nhỏ hoặc server CPU/disk bận.
- Có thể có packet loss/RTT cao thật hoặc shaping 1 Mb/s trên tunnel.
- Flow có thể chỉ hoạt động một phần của cửa sổ 10 s; chia toàn 10 s làm rate thấp.
- Capture chỉ một chiều hoặc mất packet làm số liệu sai.

**Không được xác định nguyên nhân chỉ từ tỉ số application goodput/link speed.** Phải kiểm tra demand, thời gian hoạt động, server/receiver, retrans/RTT/queue và cấu hình path.

## 17. Thực hành Wireshark: thao tác từ overview tới kết luận

### 17.1. Bài lab trên PCAP do tổ chức cấp quyền

Không cần tạo traffic production. Dùng PCAP/PCAPNG đã có trong lab hoặc capture ngắn từ chính endpoint test được phép. Nếu phải capture:

~~~bash
# Ví dụ lab: bắt tối đa 300 packet, giới hạn kích thước thu,
# đúng giao diện/IP dịch vụ do bạn quản lý; thay eth0 và đích thật
sudo tcpdump -i eth0 -nn -s 192 -c 300 \
  -w /tmp/wireshark-conversations-lab.pcap \
  'tcp and host 10.60.2.30 and port 443'

# Chỉ đọc file lab đã có, xem packet/time/length:
tcpdump -nn -tttt -r /tmp/wireshark-conversations-lab.pcap
~~~

`-s 192` giữ tối đa 192 byte mỗi packet, có thể **thiếu payload** hoặc một số encapsulation dài. `-c 300` dừng sau 300 packet được bắt, **không phải** thiết lập sampling ngẫu nhiên; số bytes tính từ 300 packet không đại diện toàn bộ conversation nếu kết nối còn chạy. File PCAP chứa IP/port/metadata nhạy cảm; lưu và chia sẻ theo chính sách tổ chức, không upload dịch vụ công cộng.

### 17.2. Các bước thực hành

1. Mở PCAP trong Wireshark, ghi thời gian bắt đầu/kết thúc và có report **packets dropped** hay không.
2. Kiểm tra Protocol Hierarchy: TCP/UDP, DNS, TLS, IPv4/IPv6 và các protocol bất thường.
3. Mở Endpoints: tìm IP có nhiều packets/bytes, đối chiếu danh sách host thực.
4. Mở Conversations (TCP): tìm cặp `10.20.1.25:54010 ↔ 10.60.2.30:443` hoặc flow do giáo viên đưa, ghi A/B, counts, bytes, start, duration.
5. Chọn conversation đúng, Apply as Filter; mở một packet và lấy `tcp.stream` để khoanh một connection.
6. Tạo I/O Graph cho stream và từng hướng, tick 1 s và 10 s; nếu phiên bản hỗ trợ, chọn Bytes/Tick hoặc Bits/Tick, ghi cách tính rate.
7. Đối chiếu peak với packet timestamps: SYN, data, ACK, retransmission, window và FIN/RST.
8. Mở TCP Stream Graphs: Time-Sequence, Throughput, RTT nếu có; ghi điểm đứt quãng và khả năng giải thích.
9. Kiểm tra offload/capture context và so app logs/trace ID để biết request có thực sự chậm/lỗi.
10. Viết nhận định **quan sát → số liệu → diễn giải có giới hạn → phép đo tiếp**.

## 18. TShark: tái tạo thống kê từ cùng một PCAP

Khi giao diện khó so sánh lặp lại, **TShark** (công cụ dòng lệnh đi kèm hệ sinh thái Wireshark khi được cài) có thể đọc PCAP mà không phát traffic. Cú pháp cụ thể tùy phiên bản, nên luôn kiểm tra `tshark -v` và `tshark -h` trên máy lab.

~~~bash
# Tổng quan Protocol Hierarchy
tshark -r /tmp/wireshark-conversations-lab.pcap -q -z io,phs

# TCP conversation statistics trên toàn file; output theo phiên bản
tshark -r /tmp/wireshark-conversations-lab.pcap -q -z conv,tcp

# IP endpoints (IPv4); IPv6 endpoints cần mode tương ứng của bản cài
tshark -r /tmp/wireshark-conversations-lab.pcap -q -z endpoints,ip

# Tổng I/O statistics theo khoảng 1 giây
tshark -r /tmp/wireshark-conversations-lab.pcap -q -z io,stat,1

# Liệt kê các packet của đúng TCP stream 7 trong file này
tshark -r /tmp/wireshark-conversations-lab.pcap \
  -Y 'tcp.stream == 7' -T fields \
  -e frame.time_relative -e ip.src -e ip.dst \
  -e tcp.srcport -e tcp.dstport -e frame.len -e tcp.len \
  -e tcp.seq -e tcp.ack -e tcp.analysis.ack_rtt
~~~

**Những điểm cần giữ nguyên ý nghĩa khi tự động hóa:**

- `-r` đọc file có sẵn; `-q -z conv,tcp` lấy conversation stat; không có capture network mới.
- `-Y` là **display filter**, `-z io,stat,1` yêu cầu thống kê theo interval 1 s. **Không mặc định** thêm `-Y` vào lệnh sẽ thay phạm vi mọi loại `-z` theo ý muốn; sử dụng filter trực tiếp trong chức năng thống kê nếu bản cài hỗ trợ, hoặc xác minh output.
- `tcp.stream == 7` chỉ đúng cho stream id **trong file đó**.
- `frame.time_relative` thường lấy mốc từ packet đầu capture; nếu cần ghép hai file/log UTC, dùng `frame.time_epoch` kèm thông tin source clock/offset.
- `frame.len` và `tcp.len` khác tầng; đừng lấy tổng cả hai như cùng một loại data.
- `tcp.analysis.ack_rtt` chỉ có giá trị trên packet/ACK mà dissector đánh giá được; trường trống **không đồng nghĩa RTT bằng 0**.
- `tshark -T fields` có thể xuất nhiều dòng nếu có TCP options/đường tunnel; cần xử lý packet có nhiều layer/protocol xuất hiện và record bị cắt bởi snaplen.

### 18.1. Tại sao export CSV cần metadata?

Một CSV có các cột `time,frame.len,tcp.len` nhưng **không ghi capture point, interface, filter, Wireshark version và clock offset** có thể làm người khác tính throughput sai. Tối thiểu đi kèm: tên file/source, timestamp UTC, timezone, network path, capture filter, display filter, interval, snaplen, offload status, lost packets reported, checksum preference.

## 19. Thực hành tính toán từ dữ liệu mô phỏng

Giả sử capture được ghi trong **60 s**, một TCP stream hoạt động **40 s** từ relative time 12 tới 52 s:

~~~text
TCP stream 7:
  A = 10.20.1.25:54010 (đã xác nhận client theo SYN)
  B = 10.60.2.30:443 (server)
  A→B packets=1200, captured frame bytes=2,400,000
  B→A packets=4310, captured frame bytes=5,400,000
  Stream observed duration=40 s

Các bin B→A dài 10 s, được căn thủ công theo thời gian tương đối của stream
(t=0 tại giây 12 của capture; biểu đồ I/O Graph mặc định có thể căn bin khác):
  0–10 s:  100,000 B,   80 packets
 10–20 s:  100,000 B,   80 packets
 20–30 s: 4,000,000 B, 3200 packets
 30–40 s: 1,200,000 B,  950 packets

TCP analysis:
  15 TCP data packets bị Wireshark gắn retransmission trong B→A
  Không có receiver NIC queue/error counters từ bên server
  PCAP lấy ở client RX với GRO đang bật
~~~

### Câu hỏi tự kiểm tra kèm đáp án

**Câu 1.** Tổng packets và captured frame bytes của conversation là bao nhiêu?

*Đáp án:* `1200+4310=5510 packets`; `2.400.000+5.400.000=7.800.000 byte`. Đây là **captured frame bytes**, không phải HTTP body.

**Câu 2.** Throughput bình quân captured frame bytes của B→A trên 40 s là bao nhiêu?

*Đáp án:* `5.400.000 × 8 / 40 = 1.080.000 bit/s = 1,08 Mb/s`.

**Câu 3.** Nếu chia B→A byte count cho 60 s là bao nhiêu? Tại sao không bằng câu 2?

*Đáp án:* `5.400.000 × 8 / 60 = 720.000 bit/s = 0,72 Mb/s`. 60 s là **cửa sổ capture**, còn 40 s là **cửa sổ observed stream**.

**Câu 4.** Rate lớn nhất theo bins 10 s là bao nhiêu và nằm ở đâu?

*Đáp án:* Trong `20–30 s` có 4.000.000 B: `4.000.000×8/10=3,2 Mb/s`. Không có dữ liệu để khẳng định đó là đỉnh theo 1 s hay 100 ms.

**Câu 5.** 3.200 packets trong 10 s là bao nhiêu pps?

*Đáp án:* `3200/10=320 pps`. Nếu Graph Y axis hiển thị packets/tick, **3200 packets/tick 10 s** không phải 3200 pps.

**Câu 6.** Có thể kết luận link 1 Gb/s đang bão hòa vì flow có peak 3,2 Mb/s không?

*Đáp án:* Không. Mức đó thấp hơn nhiều link rate 1 Gb/s nhưng có thể còn traffic khác hoặc bottleneck tunnel 2 Mb/s. Cần biết **capacity thực của đoạn**, nhiều flow, queue/drop và baseline.

**Câu 7.** Chỉ thấy 15 packet gắn `tcp.analysis.retransmission` có đủ kết luận đường mất 15 packet không?

*Đáp án:* Chưa. Cần denominator theo data packets, ACK/SACK, seq ranges, điểm capture, GRO, dropped by capture và capture ở peer/đầu gửi để phân biệt loss, reordering, retransmission heuristics.

**Câu 8.** Vì sao GRO trên client RX ảnh hưởng cách đọc throughput graph?

*Đáp án:* Có thể gộp nhiều wire packets thành một record, làm giảm packet count và thay đổi timestamp/tick granularity. Byte tổng có thể gần nhau nhưng **headers/aggregation và cách tính rate** vẫn cần xác minh.

**Câu 9.** A→B có 2,4 MB còn B→A 5,4 MB. Có thể khẳng định client chỉ upload 2,4 MB dữ liệu nghiệp vụ không?

*Đáp án:* Không. A→B captured frame bytes có thể gồm TCP ACK, request headers, TLS, retransmissions và nhiều requests; application payload cần đo riêng từ app hoặc giải mã hợp lệ/sequence.

**Câu 10.** Nếu capture bắt giữa connection, giá trị Start/Duration trong Conversations mang nghĩa gì?

*Đáp án:* Start là **packet đầu tiên đã thấy** trong file của conversation, Duration là khoảng giữa packet đầu/cuối được quan sát. Không phải thời điểm TCP SYN hoặc tuổi thật của connection.

**Câu 11.** Một pcap trước NAT thấy `10.20.1.25:54010`, sau NAT thấy `203.0.113.10:61001`. Có thể tìm cùng stream bằng `tcp.stream == 7` trên cả hai file không?

*Đáp án:* Không mặc định. Cần NAT mapping, time window, TCP seq/ACK và nhận diện stream id riêng từng file.

**Câu 12.** Có thể lấy `tcp.len` của tất cả packet data cộng lại rồi gọi là TCP goodput không?

*Đáp án:* Không. Retransmission có thể đếm lặp; capture có thể thiếu packet/GRO. Muốn goodput cần **unique bytes được ACK/nhận** theo phương pháp được xác minh.

**Câu 13.** Vì sao RTT graph tăng nhưng HTTP 200 vẫn nhanh ở client khác?

*Đáp án:* Có thể hai client/route/flow khác nhau, RTT sample từ capture riêng, queue spike ngắn hoặc application request không trùng thời điểm. Phải ghép source/đích, app request ID và thời gian.

**Câu 14.** Nếu Wireshark không thấy HTTP trong TLS stream, có thể kết luận không có HTTP request không?

*Đáp án:* Không. TLS mã hóa nội dung, HTTP/2 có thể multiplex, Wireshark thiếu key/ALPN decoding. Cần application/proxy logs hoặc giải mã theo quyền và quy trình, không tắt TLS để quan sát.

## 20. Năm tình huống phân tích sự cố bằng Wireshark

### Tình huống A — “Top conversation dùng nhiều bytes nên gây nghẽn”

**Triệu chứng:** Server API chậm trong 3 phút; Conversations có một TCP flow backup 800 MB, lớn nhất file.

**Quan sát cần bổ sung:** I/O Graph 1 s và 10 s của **toàn interface**, top talkers cùng time window, rate của backup so capacity/shaping thực, TCP RTT/queue drops và request latency của API. Backup 800 MB trải trong 30 phút có average khác 800 MB trong 30 giây.

**Kết luận tạm đúng:** backup là **đối tượng có captured bytes lớn**. Nó **chưa được chứng minh** gây congestion trừ khi có tương quan về thời gian và dấu hiệu queue/drop/throughput cạnh tranh.

### Tình huống B — TCP graph “phẳng” nhưng không có packet loss

**Triệu chứng:** Time-Sequence Graph có khoảng ngang 10 s, người vận hành cho rằng mạng drop hết gói.

**Bằng chứng:** Client không có data pending theo app log; server xử lý database request 10 s, rồi mới phát response; không có TCP retrans/SACK gap trong khoảng chờ.

**Kết luận:** đoạn ngang có thể là **application think time**, không phải mất gói. So HTTP TTFB và backend query duration; không thay routing/firewall khi không có evidence.

### Tình huống C — Retransmission tăng cùng đỉnh I/O Graph

**Triệu chứng:** Mỗi đợt truyền 5 s có retransmission heuristics tăng; TCP RTT tăng, client chậm.

**Bằng chứng cần:** data sequence ranges bị gửi lại, receiver ACK/SACK, capture hai phía, switch/NIC queue drops và các flow khác. Xem packet capture dropped-by-kernel trước khi gọi loss thật.

**Kết luận tạm:** phù hợp network congestion/loss hoặc sender/receiver behavior **nhưng còn giả thuyết reordering/capture artifact**. Chỉ khi thấy gói bị mất ở ranh giới cụ thể và counter khớp mới kết luận nơi lỗi.

### Tình huống D — Qua VPN có throughput thấp, gói lớn báo lạ

**Triệu chứng:** Host PCAP có `tcp.len=32768` dù MTU 1500, application upload lớn timeout.

**Bằng chứng cần:** TSO/GSO state, capture sau segmentation, inner/outer tunnel MTU, ICMPv4 Frag Needed/ICMPv6 PTB, MSS SYN/SYN-ACK, packet TCP retrans thực.

**Kết luận:** super-packet lớn tại TX host **không chứng minh** jumbo frame trên wire. Nếu router phát PTB nhưng source không nhận và data packets thật bị drop, hãy điều tra **PMTUD black hole**, không chỉ đổi Wireshark preferences.

### Tình huống E — IPv4 nhanh, IPv6 chậm nhưng tổng I/O Graph “đẹp”

**Triệu chứng:** Browser dual-stack API ít lỗi, nhưng hệ thống chạy IPv6-only timeout, graph tổng không có spike.

**Bằng chứng:** Connections IPv4 và IPv6 đến IP/node khác; `curl -4` PASS, `curl -6` FAIL; IPv6 SYN/ACK hoặc PTB bị chặn ở một firewall zone.

**Kết luận:** đồ thị tổng gộp IPv4/IPv6 **che nhánh lỗi**; tách Conversations/tab/filter từng family, xem route/neighbor/ICMPv6/PTB rồi mới sửa đúng policy.

## 21. Mẫu báo cáo phân tích conversation và đồ thị

### 21.1. Checklist trước khi viết nguyên nhân

1. **Bằng chứng đầu vào:** file nguồn, checksum/size nếu cần, điểm capture, interface, TX/RX, snaplen, capture filter và dropped packets.
2. **Cửa sổ thời gian:** start/end UTC, relative time origin, time source/offset khi so hai máy.
3. **Phạm vi flow:** hostname/IP thật, family, source IP:port, dest IP:port, protocol, NAT/proxy và `tcp.stream` tại file cụ thể.
4. **Conversation thống kê:** A/B đã xác nhận chiều, packets/bytes từng hướng, Start/Duration, cột nào là frame bytes hay payload.
5. **I/O Graph:** filters cho từng dòng, interval, đơn vị Y axis, average/peak và event timestamp.
6. **TCP analysis:** seq/ACK/SACK, RTT, receive window, retransmissions, actual TCP payload, effects of offload.
7. **Ứng dụng:** DNS/route/TCP/TLS/HTTP/QUIC, request/trace ID, upstream processing và error code.
8. **Đối chứng:** cùng flow/path/time từ peer/TAP, baseline khỏe, NIC/switch counters và capture loss.
9. **Kết luận:** sự kiện quan sát được, suy luận có giới hạn, các giả thuyết cạnh tranh và phép thử tiếp.

### 21.2. Mẫu biên bản có thể tái sử dụng

~~~text
Incident ID, chủ sở hữu, thời gian UTC:
Triệu chứng app và phạm vi client/site/service:
File PCAP/PCAPNG, điểm capture, interface, TX/RX, timezone:
Capture filter, display filter, snaplen, dropped packets:
Phiên bản Wireshark/TShark, NIC offload, network namespace:
Ứng dụng/hostname, DNS A/AAAA, IP thực, TCP/UDP port:
NAT/proxy mapping và các stream IDs theo từng file:
Conversation A/B, ai chủ động gửi SYN/request:
Packets/Bytes A→B và B→A, Start, Duration:
Window dùng tính rate và định nghĩa byte/bit/tick:
Average throughput mỗi chiều, peak theo interval 100ms/1s/10s:
Baseline cùng route/time/workload và link capacity thực:
TCP stream graph time-seq, throughput, RTT: mốc bất thường:
ACK/SACK/retransmission/zero-window và uncertainty:
Data payload TCP, unique bytes ACKed, ứng dụng hữu ích (nếu đo được):
TLS/HTTP status/TTFB/upstream errors/request ID:
ICMP PTB/MTU, NIC/qdisc/switch counters trong time window:
Flow nào tăng tải, packet nào bị mất đầu tiên ở đâu:
Giới hạn: capture loss/offload/asymmetric path/ciphertext:
Giả thuyết được ủng hộ và khả năng cạnh tranh:
Phép kiểm thêm, người phụ trách, thay đổi có phê duyệt:
Xác nhận sau khắc phục và rollback nếu cần:
~~~

### 21.3. Ví dụ kết luận đúng mức

> **Quan sát:** Trong 60 s capture, TCP stream `7` được quan sát hoạt động 40 s, có 2,4 MB captured frame bytes client→server và 5,4 MB server→client. Rate B→A bình quân theo thời gian stream là **1,08 Mb/s**, trong khi cửa sổ 10 s thứ ba đạt **3,20 Mb/s**. Tổng capture cho flow không cho biết mức peak 100 ms.
>
> **Dấu hiệu bổ sung:** Wireshark đánh dấu 15 retransmission packets ở chiều B→A; capture được thu tại client RX có GRO, chưa có packet drops report đáng tin cậy hoặc trace độc lập ở server. Chưa biết link/tunnel capacity thực và server receive/send queue.
>
> **Kết luận tạm:** Lưu lượng response B→A tập trung mạnh trong khoảng 20–30 s, **chưa đủ chứng minh congestion hoặc packet loss thật**. Cần so TCP sequence/ACK/SACK, NIC/switch queue counters, capture peer và HTTP request/upstream timing trước khi thay route/firewall/MTU.
>
> **Phép thử tiếp:** Tách đúng từng request bằng request/trace ID, lấy trace ở gateway/server cho cùng time window và kiểm tra baseline theo giờ/tải; nếu có bằng chứng mất data ở chặng cụ thể thì điều tra chặng đó, đồng thời kiểm tra ứng dụng khi TCP đã chuyển byte bình thường.

## 22. Những lỗi phân tích thường gặp

| Kết luận vội | Vì sao chưa đúng | Cách xác minh |
| --- | --- | --- |
| “Top conversation gây nghẽn” | Bytes lớn không đồng nghĩa tốc độ cao hay bottleneck | I/O Graph theo thời gian, rate so capacity, counters/drop |
| “Duration 40 s = một HTTP request mất 40 s” | TCP keep-alive/HTTP2 nhiều requests | Request/trace ID, app/proxy logs, decode hợp lệ |
| “A luôn là client” | Thứ tự A/B do bảng/phần mềm và capture | SYN, TLS SNI, request, log |
| “Một graph 10 s cho thấy peak cao nhất của mạng” | Interval làm phẳng microbursts | So 100 ms/1 s và thiết bị đo đủ độ phân giải |
| “Bytes/Tick = Bytes/s” | Chỉ đúng nếu tick 1 s hoặc trục đã chuẩn hóa | Đọc nhãn Y và chia đúng interval |
| “Captured bytes chính là HTTP body size” | Có header, ACK, retrans, TLS, nhiều requests | TCP unique bytes và app logs |
| “Cộng TCP bytes và TLS bytes trong Protocol Hierarchy” | Cùng packet được quy cho nhiều tầng | Không cộng dữ liệu cha/con trùng nhau |
| “RTT tăng = database chậm” | TCP RTT khác application processing | TCP graph và HTTP TTFB/upstream logs |
| “Retransmission label = loss chắc chắn” | Heuristics chịu capture loss/reordering/offload | Seq/ACK/SACK, peer capture, NIC counters |
| “PCAP không có DNS nên app không dùng DNS” | Capture filter/cache/DoH/different resolver | Kiểm tra filter, source resolver, logs |
| “TCP packet host 32 KiB = wire jumbo” | TSO/GSO/GRO coalescing | Peer/TAP capture, ethtool features |
| “Một tcp.stream id dùng được ở mọi file” | Index được gán theo dissector trong từng capture | Ghép 4-tuple/NAT mapping/timestamps/seq |
| “Đồ thị total tốt nghĩa IPv6 cũng tốt” | Dual-stack/region có thể bị gộp | Tách IPv4/IPv6, từng server IP/zone |
| “Capture không thấy packet = packet không được gửi” | Có thể sai interface/filter, SPAN/capture drops | Capture hai phía và telemetry nguồn |
| “Throughput 2 Mb/s trên link 1 Gb/s là lỗi link” | App có thể không có demand; bottleneck khác | Workload, flow control, queue, proxy/server |
| “Graph thấp nên phải tăng MTU / mở firewall” | Không có bằng chứng packet bị chặn/PMTU | PCAP, ICMP PTB, firewall counters và runbook |

## 23. Ghi nhớ

**Conversations trả lời “ai trao đổi với ai, theo chiều nào và bao nhiêu dữ liệu đã được capture”; I/O Graphs trả lời “dữ liệu đến vào lúc nào và rate thay đổi ra sao”; TCP Stream Graphs giúp quan sát “sequence, ACK, RTT, window và pha truyền diễn biến thế nào”.** Không công cụ nào trong số đó tự chứng minh một packet bị drop bởi firewall, một link đã bão hòa hoặc một HTTP request bị chậm vì backend.

Quy trình thực hành: **xác nhận nguồn/đích và điểm bắt → đọc Protocol Hierarchy/Endpoints → chọn Conversations đúng cặp IP:port → lọc đúng stream và chiều → đặt I/O Graph với interval/đơn vị rõ ràng → đối chiếu TCP Time-Sequence/Throughput/RTT với ACK/SACK/retransmission → kiểm tra offload/capture loss/NAT/proxy → ghép log DNS/TCP/TLS/HTTP và baseline → kết luận dựa trên bằng chứng, nêu phần chưa chắc và chỉ thay đổi cấu hình khi đã khoanh vùng nguyên nhân**.
