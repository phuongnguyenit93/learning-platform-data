# Nhận diện khoảng trống do bắt gói bắt đầu muộn hoặc thu thiếu

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt **capture bắt đầu muộn**, **capture có nhưng bỏ sót packet**, **file bị cắt/ghi đè**, và **mất gói thực trên đường truyền**; nhận biết điểm nào đã có bằng chứng và điểm nào chỉ là giả thuyết.
- Dùng Wireshark để xác định **packet đầu tiên/cuối cùng**, thời điểm capture, giao thức, interface và TCP stream mà không kết luận sai khi không thấy SYN/SYN-ACK/FIN.
- Đọc cảnh báo `Previous segment not captured`, `ACKed unseen segment`, `TCP retransmission`, `Out-of-Order` và **sequence/acknowledgment numbers** theo đúng ngữ cảnh, biết giới hạn heuristic của Wireshark.
- Dùng `Statistics → Capture File Properties`, `Statistics → I/O Graphs`, `Statistics → Conversations`, `Analyze → Expert Information`, `Follow TCP Stream` và `Time-Sequence Graph` để tìm cửa sổ dữ liệu thiếu.
- Kiểm tra `frame.time_epoch`, `frame.time_delta`, `frame.len`, `frame.cap_len`, capture filter, snaplen, ring file và dropped-packet statistics trước khi quy trách nhiệm cho mạng.
- Đối chiếu capture ở **client, proxy/firewall và server**, gắn với 5-tuple trước/sau NAT và timestamp ứng dụng để phân biệt packet chưa từng phát, không tới điểm đo, bị capture bỏ sót hay bị drop giữa hai điểm.
- Lập biên bản ghi rõ **observed / hypothesis / not proven**, giới hạn độ tin cậy, phép đo tiếp theo và cách bảo quản chứng cứ.

Bài thuộc chương **Phân tích Wireshark** của mô-đun **NETWORK_TROUBLESHOOTING**. Mô-đun rèn quy trình xác định triệu chứng, phạm vi ảnh hưởng, kiểm tra DNS, IP, routing, TCP, TLS và HTTP dựa trên công cụ đo, phân tích gói tin và log, thay vì thay đổi cấu hình theo phỏng đoán. Đặc biệt khi một capture có “lỗ hổng”, câu hỏi trước tiên không phải “router nào làm mất gói?”, mà là **“dữ liệu này có thật sự được công cụ ghi ở đúng chỗ, đúng lúc và đủ điều kiện hay chưa?”**

> **Phạm vi minh họa:** Tên `api.example.test` và các IP thuộc `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` là dữ liệu tài liệu, không phải địa chỉ để thử trên Internet. Chỉ thu/đọc PCAP được phép, bảo vệ dữ liệu người dùng và không thay cấu hình production trước khi có bằng chứng, owner và phương án rollback.

## 1. “Khoảng trống” có nhiều nghĩa khác nhau

### 1.1. Không thấy packet không nhất thiết packet không tồn tại

Một file pcap/pcapng là **bản ghi ở một điểm quan sát có điều kiện**, không phải nhật ký toàn mạng. Hãy phân biệt:

| Loại khoảng trống | Biểu hiện | Ý nghĩa thực | Có chứng minh lỗi mạng không? |
| --- | --- | --- | --- |
| **Bắt đầu muộn** (*late-start capture*) | Packet đầu tiên đã là TCP ACK/data; không có SYN/SYN-ACK | Capture mở sau khi connection được tạo | **Không.** Handshake có thể xảy ra trước đó. |
| **Capture bỏ sót packet** (*capture loss*) | Một số sequence/data thiếu nhưng ACK về vẫn xuất hiện; counters drop có thể tăng | Packet có thể đã qua interface nhưng không được ghi do buffer/IO/hook/filter | **Không tự động.** Cần kiểm tra thu thập. |
| **Capture filter loại packet** | BPF chỉ ghi chiều gửi, bỏ ICMP hoặc source sau NAT | Packet không đủ điều kiện lưu | **Không.** Đây là giới hạn thiết kế phép đo. |
| **Sai điểm capture** | Capture client không thấy request upstream từ proxy | Request upstream là flow riêng ở interface khác | **Không.** Cần đo đúng chặng. |
| **File bị cắt/ghi đè** | Thiếu đầu/cuối khoảng thời gian, mất tệp trong ring | Dữ liệu từng có hoặc chưa được ghi đầy đủ vào tệp hiện tại | **Không.** Trước hết là giới hạn chứng cứ. |
| **Snaplen làm cụt packet** | `frame.cap_len < frame.len` | Có record nhưng không lưu đủ bytes của packet | **Không.** Không phải packet mạng bị rút ngắn. |
| **Khoảng im lặng hợp lệ** | I/O Graph có các giây 0 packet | Session có thể idle hoặc ứng dụng không gửi | **Không.** Zero traffic có thể bình thường. |
| **Mất gói trên path** | Gói được ghi đã rời điểm A nhưng không tới điểm B, kèm đối chứng đủ chặt | Có thể có drop giữa hai điểm | **Có cơ sở**, nhưng còn cần loại trừ sai interface, lệch clock và capture drop ở B. |

**Bài toán chẩn đoán là xác định loại khoảng trống trước khi gán nguyên nhân.**

### 1.2. Ba câu hỏi tương ứng ba lớp bằng chứng

1. **Thời gian:** Capture có chạy tại thời điểm lỗi và bao phủ phần bắt đầu của kết nối không?
2. **Tính đầy đủ:** Trong lúc capture chạy, packet của flow có thể bị filter, thiếu, truncate hoặc ring ghi đè không?
3. **Đường truyền:** Sau khi đã kiểm tra 1 và 2, có bằng chứng đa điểm cho thấy packet thực sự bị mất giữa các chặng không?

Ví dụ:

~~~text
Ứng dụng:
10:18:42 — HTTPS request req-728 timeout.

Capture client:
10:19:10 — packet đầu tiên của file.

Kết luận:
Capture bắt đầu SAU lỗi. Không thấy RST/ICMP lúc 10:18
không chứng minh chúng không tồn tại.
~~~

Nếu capture chỉ bắt đầu lúc 10:19:10 thì **không có cách nào dựng lại packet 10:18:42 từ riêng file đó**. Cần log cũ hoặc một capture khác đã chạy đúng thời gian.

## 2. Hiểu điểm đo, file và phạm vi quan sát

### 2.1. Một đường đi có nhiều flow và điểm capture

~~~text
Client            VPN/Firewall          Ingress/Proxy           Backend
  |                    |                     |                    |
  |---- TCP/TLS A ---->|-------------------->|                    |
  |                    |                     |---- TCP/TLS B ---->|
  |                    |                     |                    |
  C1                   C2                    C3                   C4
~~~

- **C1:** những packet client thực gửi/nhận tại interface đã chọn.
- **C2:** có thể thấy IP/port trước/sau NAT, hoặc outer tunnel thay vì inner packet.
- **C3:** proxy có thể tạo connection mới tới backend, chọn một địa chỉ nguồn khác.
- **C4:** những packet đi tới interface/namespace của backend.

Nếu C1 chỉ có TLS A, việc không thấy SYN của TLS B **là bình thường**, không phải capture thiếu hoặc proxy chưa gửi upstream. Phải đọc access/error log của proxy để biết địa chỉ upstream rồi capture C3/C4.

### 2.2. Capture ở host không nhất thiết giống trên dây

Hệ điều hành có thể dùng:

- **TSO/GSO:** phân đoạn TCP/IP được hoãn tới NIC; capture phía host có thể thấy packet logic lớn.
- **GRO/LRO:** nhận nhiều packets rồi gộp; một record ở host không đại diện chính xác từng frame trên dây.
- **Checksum offload:** capture trên host có thể đánh dấu checksum “incorrect” dù packet trên dây hợp lệ.
- **Linux `any` interface:** có thể dùng cooked capture và thấy traffic của nhiều interface/hook; link types, cách biểu diễn và packet duplication phụ thuộc nền tảng.
- **SPAN/mirror port:** có thể chỉ mirror một chiều, bị oversubscription, sampling hoặc drop khi nguồn traffic vượt capacity.
- **Container/overlay:** packet ở veth, tunnel và physical NIC có IP/tunnel headers khác nhau.

Vì thế một khoảng trống ở capture C2 chưa thể gọi là network drop nếu **không biết chính xác C2 quan sát trước hay sau offload/NAT và có thấy cả hai chiều không**.

### 2.3. 5-tuple và ngữ cảnh

Một TCP flow tại điểm đo:

~~~text
Source:      10.20.8.17:52144
Destination: 203.0.113.20:443
Protocol:    TCP
IP family:   IPv4
Interface:   ens160
Time window: 2026-12-08T10:18:00+07:00 đến 10:20:00+07:00
~~~

Cùng một logical request có thể đi qua SNAT, DNAT, LB và proxy, tạo **5-tuple mới**. Khi phân tích multi-point PCAP phải ghi tuple thực ở từng điểm, không tìm địa chỉ client nguyên thủy trong capture backend một cách máy móc.

## 3. Kiểm tra chất lượng file trước khi phân tích TCP

### 3.1. Mở thông tin capture

Trong Wireshark, mở file và kiểm tra các mục thường có ở:

- **`Statistics → Capture File Properties`:** file type, packet count, thời gian đầu/cuối, capture duration, thông tin interface và thống kê dropped packets **nếu file/công cụ có cung cấp**.
- **`Statistics → Conversations`** và **`Statistics → Endpoints`:** các IP/port/protocol đang xuất hiện trong file, giúp kiểm tra đã bắt đúng flow chưa.
- **`Statistics → I/O Graphs`:** hình dung mật độ packet/byte theo thời gian.
- **`Analyze → Expert Information`:** tổng hợp các dấu hiệu protocol/heuristics mà dissector phát hiện, **không phải bản kết luận nguyên nhân gốc**.

Tên menu/fields thay đổi theo phiên bản Wireshark và hệ điều hành; ưu tiên quan sát tính năng tương đương trong bản đang chạy.

### 3.2. Các trường nền tảng

| Trường trong Wireshark | Ý nghĩa | Cách tránh suy luận sai |
| --- | --- | --- |
| `frame.number` | Thứ tự record/packet hiển thị trong file được mở | Số frame nhảy khi có **display filter** không chứng minh capture loss. |
| `frame.time_epoch` | Timestamp packet theo epoch, hỗ trợ so log | Chịu độ chính xác clock/capture timestamp. |
| `frame.time_relative` | Thời gian tính từ packet tham chiếu bắt đầu capture | Không tự là thời điểm bắt đầu TCP connection. |
| `frame.time_delta` | Khoảng cách đến packet trước trong thứ tự capture | Có thể lớn do idle hợp lệ, không tự chứng minh lost packets. |
| `frame.time_delta_displayed` | Khoảng cách tới packet **được hiển thị trước đó** theo filter | Thay đổi khi display filter đổi. |
| `frame.len` | Độ dài frame gốc được ghi nhận | Không nhất thiết là payload TCP; có link-layer headers. |
| `frame.cap_len` | Số byte thực được lưu vào capture record | Nhỏ hơn `frame.len` nghĩa packet record bị cắt khi thu. |
| `tcp.stream` | Chỉ số TCP conversation do dissector gán trong file | Chỉ số cục bộ trong capture; không phải ID ứng dụng toàn hệ thống. |
| `tcp.seq` / `tcp.ack` | TCP sequence/ack numbers (thường hiển thị theo relative numbering) | Tham chiếu sequence base và TCP payload length, không gán gap tùy tiện. |
| `tcp.len` | Byte TCP data trong segment | ACK-only có `Len=0`; không đồng nghĩa không có packet. |
| `tcp.nxtseq` | Giá trị sequence dự kiến tiếp sau segment | Dùng cùng `tcp.seq`, SYN/FIN và data để tìm khoảng không quan sát. |

`tcp.seq` trong Wireshark thường được hiển thị dạng **relative sequence numbers** nếu tùy chọn tương ứng bật. Nếu capture bắt đầu giữa một connection, base tương đối có thể được gán theo packet đầu tiên quan sát, không phải ISN thật của handshake. **Không so số seq relative của hai file độc lập** như thể chúng có chung gốc; dùng raw sequence number hoặc chuẩn hóa bằng TCP header/handshake khi cần.

### 3.3. Phân biệt thiếu bytes với thiếu packets

Ví dụ file có:

~~~text
Frame length:    1514 bytes
Captured length: 128 bytes
~~~

Có một **record packet** nhưng chỉ giữ 128 bytes đầu. Đây là **truncation do snaplen**, không phải packet trên dây bị cắt xuống 128 bytes. Điều này có thể khiến dissector thiếu inner TCP header, DNS payload, QUIC/TLS fields hoặc ICMP quoted packet.

Nếu file không chứa record của packet B, đó là vấn đề khác: packet B có thể **không tới điểm capture**, bị filter, mất do thu thập hoặc nằm ngoài thời gian của file. Không dùng `frame.cap_len < frame.len` để kết luận tất cả packet mất trên mạng.

## 4. Nhận diện capture bắt đầu muộn

### 4.1. Dấu hiệu quan trọng nhất: không thấy handshake

Một kết nối TCP thông thường bắt đầu bằng:

~~~text
Client                                     Server
  |---------- SYN ----------------------->|
  |<--------- SYN, ACK -------------------|
  |---------- ACK ----------------------->|
  |---------- Data ---------------------->|
  |<--------- ACK / Response ------------|
~~~

Nếu file bắt đầu bằng data/ACK của connection nhưng không có SYN:

~~~text
File capture bắt đầu lúc 10:20:00

Frame 1  10:20:00.021  Client -> Server  TCP ACK, Len=0
Frame 2  10:20:00.080  Server -> Client  TCP ACK/PSH, Len=800
Frame 3  10:20:00.083  Client -> Server  TCP ACK, Len=0
~~~

Có thể connection **đã thiết lập trước 10:20:00**. Tuy nhiên cũng có thể SYN bị capture filter loại, capture chỉ thấy một chiều lúc bắt đầu, hoặc drop packets trong quá trình capture. Không thấy SYN **là chỉ dấu**, chưa phải bằng chứng duy nhất cho late-start.

### 4.2. Các bước xác nhận

1. Kiểm tra timestamp packet đầu tiên của file và so với **giờ thực bật capture**, log tiến trình capture và mốc incident.
2. Lọc flow TCP có liên quan bằng IP/port hoặc `tcp.stream`.
3. Tìm SYN và SYN-ACK trong **mọi file xoay có thể liên quan**, không chỉ file đang mở.
4. Tìm proxy/server log: socket accepted/connected lúc nào? Có record connection established trước thời điểm PCAP bắt đầu không?
5. Kiểm tra BPF filter, snaplen, interface và dropped statistics: SYN có thể đã bị bỏ, không chỉ là capture muộn.
6. Ghi kết luận với mức độ chắc chắn: “PCAP bắt đầu ở giữa connection, chưa thu handshake”, thay vì “handshake không diễn ra”.

Wireshark đôi khi báo **`Previous segment not captured`** hoặc **`ACKed unseen segment`** gần các packet đầu tiên của một midstream TCP capture. Điều này **tương thích với late-start**, không chứng minh có network packet loss.

### 4.3. Wireshark không có handshake thì thiếu những gì?

Không có SYN/SYN-ACK:

- Không thể đọc chắc **MSS option, Window Scale, SACK Permitted** của lần bắt tay từ file ấy.
- Cơ chế tính relative sequence và một số TCP analysis có thể thiếu context.
- Không biết khi nào socket được tạo, source port có từng tái sử dụng hay không nếu không có lịch sử.
- Nếu TLS handshake cũng xảy ra trước capture, có thể không thấy protocol negotiation/certificate; TLS application data vẫn mã hóa.
- Với HTTP/2, thiếu phần đầu của connection và trạng thái HPACK dynamic table có thể làm việc phân tích một số HEADERS khó hoặc không đầy đủ, kể cả khi có dữ liệu giải mã hợp lệ.

**Không tự “bổ sung handshake” vào báo cáo vì thấy flow sau đó hoạt động.** Muốn quan sát bắt tay mới, thực hiện phép thử được phép tạo connection mới, capture trước khi kết nối hoặc thu file ring cũ.

### 4.4. Chỉ số của từng file không chứng minh toàn thời gian

Một capture ring có file:

~~~text
cap_001.pcapng: 10:00:00 - 10:05:00
cap_002.pcapng: 10:05:00 - 10:10:00
cap_003.pcapng: 10:10:00 - 10:15:00
cap_004.pcapng: 10:15:00 - 10:20:00
~~~

Nếu bạn chỉ mở `cap_004`, một connection tạo lúc 10:11 có thể hiện như midstream. Hãy xem ``cap_003` hoặc file trước đó. Nếu ring đã ghi đè file 10:11, đó là **thiếu lịch sử do retention**, không nhất thiết là capture tool làm rơi packet khi đang ghi.

## 5. Đọc TCP sequence và ACK để tìm khoảng không quan sát

### 5.1. TCP sequence đánh số byte, không phải packet

Đối với TCP data, sequence number biểu thị vị trí byte đầu tiên trong byte stream. Một segment mang 200 byte từ `Seq=1000` sẽ có sequence dự kiến tiếp theo `NextSeq=1200`, nếu không tính SYN/FIN trong ví dụ. Nếu segment kế có `Seq=1400`, đã có một vùng sequence chưa nhìn thấy:

~~~text
Theo chiều Client -> Server:

Đã quan sát:
  Seq=1000, TCP Len=200  -> bytes 1000..1199

Packet kế đã quan sát:
  Seq=1400, TCP Len=100  -> bytes 1400..1499

Vùng không thấy trong capture:
  bytes 1200..1399 (200 bytes)
~~~

Cần kiểm tra **toàn bộ capture**, không chỉ các frame sau display filter. Phần 200 byte đó có thể đã:

- Được gửi qua mạng nhưng record bị mất ở điểm capture.
- Có trong file khác của vòng xoay.
- Có trên interface khác/nhánh khác.
- Được gửi nhưng mất trên mạng.
- Xuất hiện sau trong capture như **out-of-order arrival**, ví dụ segment `Seq=1200` đến trễ.

Chính Wireshark có thể phát cảnh báo `Previous segment not captured` khi thấy sequence gap, nhưng thuật toán dựa vào **những packets nó đã đọc**; không phải máy đo trên từng link.

### 5.2. ACK giúp giới hạn giả thuyết

Giả sử server trả `ACK=1500` sau khi bạn chỉ nhìn thấy hai segments từ `Seq=1000` và `Seq=1400`. Theo semantics ACK tích lũy của TCP, server thông báo đã nhận liên tục đến **byte trước 1500** trong stream đó. Điều này gợi ý dữ liệu 1200..1399 **đã tới receiver**, dù không có record ở điểm capture đang đọc.

Cần thận trọng:

- Hãy xác định ACK/SEQ thuộc **đúng direction, TCP stream, TCP sequence space**.
- TCP ACK có thể được giải mã relative; không so tùy tiện số hiển thị từ file khác.
- Packet capture còn thiếu chiều, middlebox có thể terminate/proxy TCP, hoặc công cụ offload làm record khác wire-level.
- ACK chứng tỏ receiver của **connection quan sát** đã xác nhận bytes đó, không chứng minh packet ở C1 có dạng/kích thước như suy đoán.
- SACK thông báo những vùng đã nhận **không liên tục**, không phải ACK tích lũy của toàn bộ dữ liệu; đọc riêng.

Nếu một dòng ACK được ghi mà data chưa thấy, Wireshark có thể báo **`ACKed unseen segment`**. Cách diễn giải tốt: **“TCP peer xác nhận byte không được thấy trong capture này”**, không phải “server xác nhận mất packet trên mạng”.

### 5.3. SYN và FIN cũng chiếm sequence space

Khi tính `NextSeq`, cần nhớ:

- TCP SYN tiêu thụ một vị trí sequence number.
- TCP FIN tiêu thụ một vị trí sequence number.
- ACK-only không mang data và thường không tăng sequence number theo cách data/SYN/FIN.
- TCP options có thể làm header dài hơn nhưng **không tăng TCP data length**.

Một phép tính seq gap thủ công bỏ qua SYN/FIN sẽ dễ lệch 1 byte. Dùng `tcp.nxtseq` và kiểm tra raw sequence/flags khi cần đối chứng.

### 5.4. Out-of-order không đồng nghĩa missing segment

Hai tình huống:

~~~text
Trường hợp A — Gói đến muộn nhưng có trong file:
  Seq=1000 Len=200
  Seq=1400 Len=100
  Seq=1200 Len=200  (sau đó mới thấy)

Trường hợp B — Gói không có trong file:
  Seq=1000 Len=200
  Seq=1400 Len=100
  Không thấy Seq=1200 trong toàn bộ các file liên quan
~~~

Trong A, gap tạm thời có thể phản ánh out-of-order arrival, capture hook behavior hoặc multipath. Trong B, chỉ có thể kết luận **record thiếu trong bộ chứng cứ**, chưa đủ phân biệt lỗi mạng với capture loss. Wireshark có heuristic `Out-of-Order` và `Previous segment not captured`; đọc tổng thể sequence/time graph, không chỉ một label.

## 6. Những cảnh báo Wireshark dễ bị hiểu nhầm

### 6.1. Các display filters nên biết

~~~text
tcp.analysis.lost_segment
tcp.analysis.ack_lost_segment
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.spurious_retransmission
tcp.analysis.out_of_order
tcp.flags.reset == 1
tcp.flags.syn == 1 && tcp.flags.ack == 0
~~~

Các field tương ứng:

| Dấu hiệu trong Wireshark | Điều có thể cho biết | Không được suy ra |
| --- | --- | --- |
| **Previous segment not captured** (`tcp.analysis.lost_segment`) | Có sequence gap so với những bytes đã quan sát | Không tự xác nhận router mất packet hay host kernel drop. |
| **ACKed unseen segment** (`tcp.analysis.ack_lost_segment`) | ACK xác nhận bytes chưa thấy trong stream capture | Không chứng minh receiver không nhận dữ liệu; thường ngược lại. |
| **TCP retransmission** | Wireshark nhận diện payload/SYN được gửi lại theo heuristic | Không tự biết nguyên nhân: network loss, delayed ACK, capture artifact hoặc reordering. |
| **Fast retransmission** | Mẫu retransmission theo tín hiệu ACK/SACK phù hợp heuristic | Không chứng minh chính xác điểm drop. |
| **Spurious retransmission** | Một retransmission có dấu hiệu dư thừa khi peer có vẻ đã nhận bytes | Không tự là lỗi application. |
| **Out-of-Order** | Sequence đến khác thứ tự dự kiến theo ngưỡng phân tích | Không đồng nghĩa packet đã mất vĩnh viễn. |
| **TCP RST** | Có TCP reset được quan sát | Không chứng minh backend process tự phát RST; middlebox có thể tạo. |

Tên field và logic phát hiện có thể thay đổi theo phiên bản, TCP preferences và trạng thái reassembly. Đây là **dấu hiệu của công cụ phân tích**, không phải log sự thật từ router.

### 6.2. Quy trình đúng với một frame bị cảnh báo

1. Click packet, mở **TCP section** để xem `Seq`, `Next Seq`, `Ack`, `Len` và analysis flags.
2. Right-click chọn **Follow → TCP Stream** để lấy conversation phù hợp, hoặc dùng `tcp.stream == N`.
3. Quan sát **trước và sau** trong cùng chiều, không chỉ dòng màu đen/đỏ của Expert Info.
4. Tìm packet có sequence bị cho là thiếu ở **mọi file ring và tất cả interfaces liên quan**.
5. Kiểm tra ACK/SACK của chiều đối diện, TCP timestamps nếu có và time gaps.
6. Kiểm tra capture metadata, BPF, snaplen, drop stats, đặc biệt gần file boundary.
7. Kết luận về **tính đầy đủ của dữ liệu** trước khi kết luận network path.

Một display filter chỉ cho thấy `tcp.analysis.retransmission` có thể làm **ẩn đi** các frame bình thường nằm giữa, khiến “khoảng trống” nhìn còn lớn hơn. Luôn quay lại filter trống khi so thứ tự.

## 7. Nhận diện khoảng trống thời gian trong I/O Graph

### 7.1. Dùng timeline trước khi đọc chi tiết từng packet

Trong Wireshark, **`Statistics → I/O Graphs`** cho phép quan sát packet/byte theo khoảng thời gian với filters khác nhau. Ví dụ một flow TCP:

~~~text
10:18:00  nhiều packet
10:18:01  nhiều packet
10:18:02  0 packet
10:18:03  0 packet
10:18:04  nhiều packet
~~~

Hai giây không có packet ở một biểu đồ **chưa đủ kết luận** capture mất dữ liệu:

- Ứng dụng có thể idle.
- Filter biểu đồ chỉ đếm một loại packet.
- File này không bao gồm phần thời gian đó do ring file boundary.
- Capture process có thể dừng/tạm ngừng.
- Packet có thể đi qua interface khác.
- Mạng thực có thể bị gián đoạn.

Để tăng độ tin cậy, so **biểu đồ tổng packets**, **packets của flow**, **TCP ACK/RST**, **ICMP** và **log ứng dụng** trong đúng time window.

### 7.2. `frame.time_delta` khác `frame.time_delta_displayed`

Giả sử file thật chứa:

~~~text
Frame 100: 10:18:00 TCP data flow A
Frame 101: 10:18:01 DNS packet flow B
Frame 102: 10:18:02 ICMP packet flow C
Frame 103: 10:18:03 TCP data flow A
~~~

Nếu filter chỉ hiện flow A, hai frame 101/102 bị ẩn. Trên view filtered, khoảng giữa 100 và 103 là 3 giây. Nhưng file **không có gap 3 giây ở capture tổng**, vì vẫn ghi packets B/C.

`frame.time_delta` phản ánh chênh lệch với frame ngay trước trong thứ tự capture, còn `frame.time_delta_displayed` phản ánh chênh lệch tới frame **trước được hiển thị**. Không dùng khoảng cách giữa số frame hoặc thời gian sau filter để chứng minh packet bị drop.

### 7.3. Gap thực trong file vẫn có nhiều giải thích

Một file có packet cuối 10:18:00 và packet kế 10:22:00. Nếu tool capture đang chạy liên tục và host có traffic nền dự kiến, đây là lý do để kiểm tra:

- Process capture có restart/tạm dừng?
- Bộ lọc có chỉ giữ traffic hiếm gặp?
- Có thay interface/route/VPN?
- Kernel capture drop/driver reset?
- File có bị ghép từ nhiều khoảng?
- Source có thật sự không phát packet trong 4 phút?

**Một khoảng trống thời gian không định vị được điểm mất trên mạng nếu thiếu các đối chứng trên.**

## 8. File xoay, capture bắt đầu muộn và dữ liệu bị ghi đè

### 8.1. Kiểm tra mọi file của cùng session

Capture ring thường có nhiều file:

~~~text
incident_0001.pcapng
incident_0002.pcapng
incident_0003.pcapng
incident_0004.pcapng
~~~

Sau khi ghi đè theo vòng, suffix nhỏ nhất **không chắc là file cũ nhất theo timestamp**. Một file được mở độc lập có thể bắt đầu đúng giữa TCP connection. Vì vậy phải:

1. Liệt kê **tất cả file hiện có** trong session được phép.
2. Lấy **first packet / last packet timestamps thực** cho từng file.
3. Xác định thứ tự thời gian và phần **overlap/gap**.
4. Kiểm tra file chứa SYN có ở phần trước không.
5. Xác định ring có ghi đè khoảng trước incident không.
6. Giữ bản gốc và chỉ tạo bản ghép/phân tích từ **bản sao**.

### 8.2. Tính năng command-line hỗ trợ

Với Wireshark CLI:

~~~bash
capinfos /secure/captures/incident_0003.pcapng
~~~

Tùy phiên bản, `capinfos` có thể cho format, số packets, kích thước, first/last timestamps, duration và interface metadata nếu lưu trong pcapng.

Để đọc mười packet đầu từ file được phép:

~~~bash
tshark -r /secure/captures/incident_0003.pcapng \
  -c 10 \
  -T fields -e frame.number -e frame.time_epoch \
  -e ip.src -e ip.dst -e ipv6.src -e ipv6.dst
~~~

Những lệnh này chỉ đọc file và không thay chứng cứ. Nếu parser cũ không đọc được pcapng hoặc file có lỗi, kiểm tra tool version/file integrity, không đổi đuôi tên để “sửa”.

### 8.3. Ring ghi đè không giống capture loss

Ví dụ ring giữ 8 × 50 MB. Lúc bình thường nó giữ khoảng 40 phút; trong retry storm lưu lượng tăng gấp 4 và chỉ giữ khoảng 10 phút. Incident diễn ra 10:18, người trực xem lúc 10:40, file cũ nhất có timestamp 10:30.

**Kết luận:** thiếu lịch sử 10:18 do **retention/overwrite**, không thể khẳng định kernel capture đã làm mất các packet tại 10:18. Cần ghi gap không khôi phục được từ ring và dùng log khác hoặc cải thiện thời gian bảo toàn.

### 8.4. Nếu cần ghép file để xem toàn flow

`mergecap` có thể hợp nhất các file capture theo thời gian trong phạm vi được công cụ hỗ trợ. Tuy nhiên:

- Không sửa file gốc.
- Phải kiểm tra metadata interface, link type và timestamps sau ghép.
- Có thể có overlap, duplicate records hoặc các interface ghi cùng packet ở nhiều hooks.
- Nếu clock các file khác nguồn bị lệch, thứ tự tuyệt đối sau ghép có thể sai.
- Không coi file ghép là capture liên tục khi trong input có khoảng không được thu.

Khi không chắc, **phân tích từng file với bảng timestamps** và trace timeline thủ công an toàn hơn.

## 9. Capture filter, display filter và sai hướng

### 9.1. BPF hẹp làm mất bối cảnh

Ví dụ capture được chạy với:

~~~bash
sudo tcpdump -i ens160 -nn -s 256 -w /secure/captures/https.pcap \
  'src host 10.20.8.17 and dst port 443'
~~~

Filter này có thể thu chiều **client → server** nhưng loại phần lớn chiều **server → client**. Nếu mở Wireshark rồi chỉ thấy data gửi đi, không thấy ACK, **không được kết luận server chưa ACK**.

Để nhìn hai chiều tới đúng endpoint:

~~~text
host 203.0.113.20 and tcp port 443
~~~

Nếu cần kiểm tra PMTU, thêm ICMP/ICMPv6 từ router phù hợp, ví dụ:

~~~text
(host 203.0.113.20 and tcp port 443) or icmp or icmp6
~~~

Filter ví dụ bắt mọi ICMP trên interface, có thể thu quá rộng ở hệ thống bận. Cần cân bằng dữ liệu cần thiết và quyền riêng tư. BPF capture của `tcpdump`/`dumpcap` **khác** display filter Wireshark; một packet không được BPF ghi **không thể khôi phục** bằng thay display filter sau đó.

### 9.2. Nhầm IP family

Một client dual-stack có thể nhận AAAA và chọn IPv6 khi bạn filter IPv4 `host 203.0.113.20`. Kết quả “không thấy request” là đúng theo filter nhưng **không chứng minh ứng dụng không gửi**.

Cần ghi:

- DNS A/AAAA được chọn **tại thời điểm request**, không chỉ query hiện tại.
- Remote IP/port thực từ socket/app/proxy log.
- TCP/IPv4, TCP/IPv6 hay QUIC/UDP.
- Interface/namespace/VRF/VPN đã chọn.
- Nếu có HTTP proxy, phải phân biệt flow client → proxy và proxy → origin.

### 9.3. Fragmentation và encapsulation

Với IPv4 fragmentation, các mảnh sau mảnh đầu có thể không chứa TCP/UDP port, vì vậy BPF chỉ dựa trên port có thể bỏ mảnh. Với GRE/VXLAN/IPsec, một interface thấy outer protocol còn inner application TCP/443 nằm bên trong tunnel. Khi cần điều tra các điểm này, chọn filter/interface và snaplen đúng lớp.

**Không kết luận “gói đã mất” nếu packet không thuộc loại mà thiết kế capture cho phép lưu.**

## 10. Dropped packet statistics và snaplen

### 10.1. Thống kê thu thập khác packet-loss mạng

`tcpdump` thường in lúc dừng capture:

~~~text
NNN packets captured
MMM packets received by filter
KKK packets dropped by kernel
~~~

Cách đếm có thể khác theo OS/libpcap backend; số `dropped by kernel` là sự mất **trong quá trình capture ở host tương ứng**, không phải tỷ lệ mất packet trên cả tuyến. `0 dropped` vẫn có thể thiếu packet do:

- NIC drop trước hook.
- Mirror/SPAN không chuyển mọi packet.
- Capture ở interface sai.
- Capture filter loại packets.
- Ring ghi đè lịch sử.
- Tool bắt đầu muộn.

PCAP cổ điển thường không chứa thống kê đầy đủ về kernel drops trong nội dung. PCAPNG có thể chứa **Interface Statistics Blocks** hoặc thông tin dropped packets khi công cụ có ghi; **không mặc định** một pcapng luôn có counter chính xác. Cần đọc stdout/stderr của công cụ thu, monitoring driver/NIC và ghi lại mốc thời gian.

### 10.2. Nhận diện snaplen truncation

Trong Wireshark, xem `Frame`:

~~~text
Frame Length:     1514 bytes
Capture Length:    128 bytes
~~~

Có record gói nhưng payload sau byte 128 đã bị bỏ **khi ghi file**. Ví dụ capture `-s 128` có thể lưu IPv4/TCP headers nhưng thiếu phần TLS hoặc headers nằm sâu sau GRE/VXLAN. Không kết luận ứng dụng phát packet ngắn chỉ vì Wireshark giải mã thiếu payload.

Để lọc các record có capture length khác original frame length, có thể dùng display filter tương ứng với phiên bản Wireshark, ví dụ:

~~~text
frame.cap_len < frame.len
~~~

Với parser không hỗ trợ so sánh trường–trường theo cách này, xem từng packet trong **Frame details** hoặc dùng thống kê packet lengths. Đây là **lỗ hổng về bytes được lưu**, không tự là lỗ hổng sequence TCP.

### 10.3. File hỏng hoặc đang ghi

Một file cuối có thể chưa flush khi process bị kill cưỡng bức. Dấu hiệu:

- Tool báo truncated/corrupt capture file.
- Packet count hoặc last timestamp không phù hợp log capture.
- Chỉ có header hoặc pcapng blocks chưa đầy đủ.
- Chương trình capture bị restart, disk đầy hoặc IO error.

Không xóa/sửa bản gốc để làm Wireshark mở được. Giữ bytes gốc, tính hash khi đóng file, làm bản sao nếu cần sửa định dạng và ghi lại thao tác. **Không sửa file rồi trình bày nó như bản thu nguyên thủy.**

## 11. Quy trình Wireshark GUI từng bước

### Bước 1 — Bỏ display filter và định vị file

Mở một file gốc/bản sao hợp lệ, xóa display filter, đọc `Capture File Properties`. Ghi first/last time, number of packets, interfaces, file type, dropped statistics (nếu có) và snaplen nếu công cụ/metadata cung cấp.

### Bước 2 — Xác nhận nguồn/đích

Dùng `Statistics → Conversations` và `Endpoints`, chọn giao thức/port/IP thực. Đối chiếu với request/app logs. Nếu không thấy flow, kiểm tra IP family, proxy, NAT, interface và thời gian trước khi nói “không có request”.

### Bước 3 — Xem phần bắt đầu stream

Áp filter:

~~~text
tcp.stream == 7
~~~

Số 7 chỉ minh họa, phải lấy `tcp.stream` thực trong file. Tìm SYN/SYN-ACK/ACK, packet đầu tiên của stream, sequence numbers và thời điểm. Nếu first packet là ACK/data, kiểm tra xem connection tạo trước capture hay handshake đã nằm ở file ring khác.

### Bước 4 — Xem các cảnh báo TCP

~~~text
tcp.stream == 7 &&
(tcp.analysis.lost_segment ||
 tcp.analysis.ack_lost_segment ||
 tcp.analysis.retransmission ||
 tcp.analysis.out_of_order)
~~~

Kiểm tra cả hai chiều và các packets quanh chỗ bị cảnh báo. Không xem một filtered list rồi mặc định những frames đang ẩn là packets mất.

### Bước 5 — Xem timeline

Mở `Statistics → I/O Graphs` để xem mật độ packet/bytes trong thời gian lỗi. Đối chiếu tổng traffic với flow cần điều tra. Chuyển Time Display Format sang chế độ có mốc thời gian phù hợp (UTC/epoch hoặc local được ghi rõ), phân biệt `frame.time_delta` với `frame.time_delta_displayed`.

### Bước 6 — Follow Stream và Time-Sequence Graph

Dùng `Follow → TCP Stream` để biết dữ liệu stream nào đã thu được; khi TLS mã hóa, nội dung HTTP không đọc được nếu không có cơ chế giải mã được phép. Mở `Statistics → TCP Stream Graphs → Time Sequence (Stevens)` hoặc đồ thị tương đương để xem các đoạn sequence theo thời gian. Khoảng trắng trong đồ thị có thể do capture thiếu, out-of-order hoặc idle; so ACK/SACK và trạng thái capture.

### Bước 7 — Xác minh từ file khác hoặc điểm khác

Nếu còn nghi thiếu packet:

- Đọc file trước/sau của ring.
- Kiểm tra capture filter và thống kê drop.
- So capture phía sender/receiver hoặc proxy/firewall theo 5-tuple đã chuyển đổi.
- Ghép với thời gian connection mở và log ứng dụng.
- Ghi giới hạn nếu dữ liệu không còn.

### Bước 8 — Phân loại và lập báo cáo

Chọn một trong các kết luận:

- **Late-start đã xác minh**: capture bắt đầu sau thời gian mở connection theo log/PCAP khác.
- **Capture incomplete có căn cứ**: dropped counter tăng, hoặc ACK chứng minh data đã tới peer nhưng record không có ở điểm thu cần quan sát; vẫn xác minh interface/filter.
- **Network loss có căn cứ**: điểm A thấy packet rời đi, điểm B không thấy, sau khi loại đủ sai điểm/clock/capture drops tại B.
- **Chưa phân loại**: thông tin còn thiếu, không buộc phải chọn một nguyên nhân cụ thể.

## 12. Các lệnh tshark/capinfos đọc-only hỗ trợ phân tích

### 12.1. Metadata file

~~~bash
capinfos /secure/captures/incident.pcapng
~~~

Ghi file type, packet count, file time range, capture duration và metadata interface nếu có. Một file có timestamp packet đầu lúc 10:20 không chứng minh capture process khởi động đúng 10:20; trước packet đầu có thể không có traffic khớp filter.

### 12.2. Liệt kê SYN của TCP connection

~~~bash
tshark -r /secure/captures/incident.pcapng \
  -Y 'tcp.flags.syn == 1 && tcp.flags.ack == 0' \
  -T fields \
  -e frame.time_epoch -e frame.number \
  -e ip.src -e ip.dst -e ipv6.src -e ipv6.dst \
  -e tcp.srcport -e tcp.dstport -e tcp.stream
~~~

Nếu output không có SYN thuộc stream lỗi, **không chứng minh không có TCP handshake**; kiểm tra thời gian đầu file, capture filter, ring và capture drops.

### 12.3. Liệt kê TCP analysis flags

~~~bash
tshark -r /secure/captures/incident.pcapng \
  -Y 'tcp.analysis.lost_segment || tcp.analysis.ack_lost_segment || tcp.analysis.retransmission' \
  -T fields \
  -e frame.time_epoch -e frame.number -e tcp.stream \
  -e tcp.seq -e tcp.nxtseq -e tcp.ack -e tcp.len \
  -e tcp.analysis.lost_segment -e tcp.analysis.ack_lost_segment
~~~

Giá trị field trống khi flag không được đánh dấu. Tên fields/khả năng diễn giải có thể khác theo Wireshark version; kiểm tra `tshark -G fields` nếu cần, nhưng không cần chạy bất kỳ lệnh nào để hiểu nguyên tắc của bài.

### 12.4. Xem thời gian và độ dài packet

~~~bash
tshark -r /secure/captures/incident.pcapng \
  -T fields -e frame.number -e frame.time_epoch \
  -e frame.time_delta -e frame.len -e frame.cap_len \
  -e tcp.stream -e tcp.seq -e tcp.ack -e tcp.len
~~~

Chọn các khoảng quan tâm để tránh output quá lớn. Nếu một filter `-Y` được thêm vào, cần hiểu sự khác nhau giữa packet trước trong **file** và packet trước trong **filtered display**. Không ghi output lên đường dẫn file gốc, không xóa/tái tạo PCAP để thu gọn báo cáo.

### 12.5. Quan sát tổng conversations

~~~bash
tshark -r /secure/captures/incident.pcapng -q -z conv,tcp
~~~

Thống kê conversations chỉ dựa trên packets có trong file; khi một hướng không được capture, số bytes/packets theo hướng đó không đại diện traffic mạng thực. Với UDP và IPv6, chọn protocol/fields tương ứng.

## 13. Quy trình đối chứng đa điểm để phân biệt capture loss và network loss

### 13.1. Cặp capture nguồn–đích

Giả sử:

~~~text
Client C1 ------ Firewall / VPN ------ C2 Server

C1 tại 10:18:42.001:
  TCP Seq 1200 Len 200, 10.20.8.17 -> 203.0.113.20

C2 tại cùng cửa sổ:
  Có TCP Seq 1000 Len 200.
  Có TCP Seq 1400 Len 100.
  Không thấy Seq 1200 Len 200.
~~~

Có ba hướng điều tra:

1. **Packet mất giữa C1 và C2**: C1 đã thấy, C2 chưa thấy.
2. **C2 capture thiếu**: tại C2 có BPF/driver/kernel/mirror drop, hoặc packet trên interface khác.
3. **NAT/proxy/tunnel biến đổi hoặc route khác**: TCP sequence/IP của flow C2 không tương đương trực tiếp với C1.

Chỉ sau khi đối chiếu **đúng connection, cùng hướng, clock, tất cả file, drop stats và packet đi qua đúng điểm** mới có cơ sở mạnh khoanh vùng network drop giữa C1/C2.

### 13.2. Kiểm tra chiều ACK

Nếu C2 server có ACK xác nhận bytes 1200..1399, dù data record thiếu, điều đó **nghiêng về capture thiếu hoặc góc quan sát chưa đầy đủ**, hơn là kết luận bytes đó bị mất vĩnh viễn. Nhưng phải bảo đảm ACK thuộc cùng TCP connection và sequence space.

Nếu C1 ghi retransmission của `Seq=1200`, C2 không nhận cả lần đầu lẫn retransmission và server không ACK vùng đó, giả thuyết mất gói trên path mạnh hơn, đặc biệt khi firewall log drop đúng tuple/time. Vẫn cần loại trừ mirror drops và asymmetric routing.

### 13.3. NAT và proxy

Một firewall SNAT có thể đổi:

~~~text
Trước SNAT:
  10.20.8.17:52144 -> 203.0.113.20:443

Sau SNAT:
  198.51.100.9:61042 -> 203.0.113.20:443
~~~

Khi so C1/C2, cần NAT mapping theo thời điểm; tìm `10.20.8.17` ở phía sau SNAT sẽ không thấy dù packet có đi qua. Với HTTP proxy, còn có thể thay đổi TCP connection và sequence space hoàn toàn; lúc ấy ghép bằng proxy logs/request ID, không dùng TCP seq nguyên vẹn xuyên qua proxy.

### 13.4. Offset đồng hồ và timestamp

Hai host có thể lệch đồng hồ 500 ms hoặc hơn. Gói C1 lúc 10:18:42.500 và C2 lúc 10:18:42.300 **không chứng minh C2 nhận trước khi C1 gửi**. Ghi timezone/clock sync, thiết bị đo, timestamp source (software/hardware nếu biết) và khoảng sai số.

Khi cần so trình tự, dùng sequence IDs/packet content, 5-tuple, TCP timestamps, NAT mapping và log timestamp cùng ngữ cảnh; không dùng chênh 1–2 ms giữa hai host chưa đồng bộ làm kết luận nguyên nhân.

## 14. Không áp logic TCP nguyên xi cho UDP, DNS, QUIC và TLS

### 14.1. UDP không có TCP SEQ/ACK chung

Với UDP, Wireshark không có một số thứ tự chung do transport cung cấp. Một khoảng trống giữa hai UDP datagrams **không tự chỉ ra số gói đã mất**.

Chỉ có thể suy khoảng thiếu nếu **giao thức ứng dụng có sequence/transaction semantics** được xác minh:

- DNS: query ID, question, source/dest UDP ports, query/response timestamp và cache/retry behavior.
- RTP: sequence number/timestamp có thể giúp tìm lost/out-of-order **theo stream RTP**, nhưng capture drop cũng tạo cùng biểu hiện.
- QUIC: có packet number và ACK frames theo QUIC nhưng thường được bảo vệ bởi mã hóa/header protection; khả năng giải mã/hiển thị phụ thuộc phiên bản, keys và vị trí capture.
- Custom UDP: cần protocol documentation, không gán số thứ tự từ UDP header vì UDP header không có trường sequence.

### 14.2. DNS response không có không nhất thiết là resolver mất gói

Nếu capture ở client thấy DNS query nhưng không thấy response:

- Resolver có nhận query không?
- Client có đi qua forwarder, NAT hay VPN không?
- Có TCP fallback, DoT/DoH, DNS cache hoặc đích DNS khác không?
- BPF có giữ chiều về và UDP/TCP/53 không?
- Kernel/mirror có capture drops không?
- Resolver có log quyết định `REFUSED`, `SERVFAIL` hoặc response gửi đi không?

Một packet capture chỉ ở client không đủ gán nguyên nhân cho DNS server.

### 14.3. TLS và HTTP/2 thiếu bối cảnh

Nếu capture bắt đầu **sau TLS handshake**, Wireshark có thể chỉ thấy TLS Application Data; không thể kết luận “TLS handshake không diễn ra”. Khi không có key giải mã hợp lệ, không đọc HTTP status/path từ TLS ciphertext, dù có đủ packet.

Nếu file thiếu đầu HTTP/2 connection, Wireshark có thể không có connection preface, negotiated settings hoặc HPACK table state để diễn giải một số HEADERS. Đây là **thiếu protocol context**, không nhất thiết là application không gửi HEADERS.

HTTP 502/504 do proxy tạo phải được xác minh bằng access/error logs, route và upstream capture; một TCP packet gap trên chặng client → proxy không tự xác định lỗi ở upstream.

## 15. Tình huống A — Mở Wireshark quá muộn, không thấy SYN

**Triệu chứng:** ứng dụng báo TCP reset lúc 10:18:42. Người trực bắt đầu Wireshark lúc 10:19:10, trong file chỉ thấy ACK và application data. Wireshark báo `Previous segment not captured` trên frame đầu stream.

**Chẩn đoán:**

1. `Capture File Properties` cho first packet time 10:19:10.
2. Log ứng dụng ghi connection tạo lúc 10:17:55.
3. File không có SYN/SYN-ACK vì connection có thể đã tồn tại trước khi capture bắt đầu.
4. Expert Info flag xuất hiện vì thiếu bối cảnh sequence trước 10:19:10.
5. Không có cơ sở nói router mất packet SYN hay TCP handshake thất bại.

**Kết luận:** **late-start có bằng chứng**; capture không bao phủ nguyên nhân reset 10:18:42. Phép đo tiếp theo: tạo ring có retention trước lỗi, ghép proxy/server log, không thay firewall/timeout chỉ từ file mới.

## 16. Tình huống B — ACK xác nhận data không có trong PCAP

**Bối cảnh:** PCAP receiver thiếu đoạn TCP bytes 1200–1399, nhưng có ACK=1500. Wireshark báo `ACKed unseen segment`, và kernel capture drop counter tăng mạnh trong burst.

**Diễn giải:**

- Peer của connection **đã xác nhận dữ liệu tới trước byte 1500**, trong khi file không có record của một phần dữ liệu.
- Capture drop counter tăng hỗ trợ **mất record trong pipeline thu thập**.
- Không thể nói packet này bị mất trên mạng chỉ vì data record thiếu. Có thể capture point hoặc driver đã bỏ nó.
- Cần xác minh capture filter, interface, packet offload, ring file trước đó và đối chứng sender PCAP khi cần.

**Kết luận:** ưu tiên điều tra **capture incomplete**, không tự quy lỗi transport path. Để quan sát tốt hơn có thể thay đổi capture filter/snaplen/buffer hoặc điểm đo **theo quy trình được phê duyệt**.

## 17. Tình huống C — Display filter tạo khoảng trống giả

**Bối cảnh:** một người dùng filter `tcp.stream == 7` và thấy hai packet cách nhau 4 giây, kết luận capture tool đã dừng 4 giây.

**Đối chứng:** bỏ filter thì trong 4 giây ấy có DNS và nhiều TCP flows khác. `frame.time_delta_displayed` thay đổi theo filter, còn file gốc không có khoảng trống toàn cục.

**Kết luận:** đây là **khoảng im lặng của stream được hiển thị**, không phải bằng chứng thu gói bị ngắt. TCP flow có thể idle, chờ ứng dụng hoặc bị timeout ở backend. Cần so request logs/ACK và I/O Graph tổng, không gọi “capture gap” chỉ vì display filter.

## 18. Tình huống D — Vòng xoay đã ghi đè phần đầu connection

**Bối cảnh:** ring pcapng giữ 8 tệp × 50 MB. Request thất bại lúc 10:18; retry storm tăng traffic khiến file đầu chứa sự cố bị ghi đè trước khi đội trực trích xuất lúc 10:35. File cũ nhất lúc kiểm tra bắt đầu 10:27.

**Phân tích:**

- Không còn packet vào 10:18.
- File hiện có bắt đầu bằng data/ACK của connection đang tồn tại; không thấy SYN.
- Phần thiếu do **retention**, không chứng minh kernel drop.
- Tốc độ traffic trong incident ảnh hưởng mạnh đến thời gian giữ.

**Bước tiếp:** ghi nhận giới hạn chứng cứ, dùng proxy/app logs còn lại, thiết kế ring dựa vào burst traffic và cơ chế bảo toàn sớm khi báo lỗi. Không dựng lại thời điểm 10:18 từ file chỉ có dữ liệu sau 10:27.

## 19. Tình huống E — Mirror chỉ thu một chiều

**Bối cảnh:** switch SPAN chỉ mirror traffic ingress của port server. Trong PCAP chỉ thấy client → server, không có SYN-ACK/ACK chiều ngược. Người trực khẳng định firewall đang chặn toàn bộ phản hồi.

**Phân tích:**

1. Đọc cấu hình mirror direction và port source/destination với owner.
2. Kiểm tra capture trên NIC server hoặc ở nguồn SPAN phù hợp.
3. Xem ứng dụng có nhận TCP/HTTP response không; một kết nối hoạt động được là đối chứng mạnh.
4. Nếu thay mirror setting, cần phê duyệt và đánh giá tải/capacity.

**Kết luận:** **capture một chiều** là khả năng giải thích rất mạnh. Không mở firewall rule chiều về khi chưa có PCAP ở điểm quan sát được chiều ấy.

## 20. Tình huống F — Gói được capture tại sender, server không thấy

**Bối cảnh:** capture ở C1 trên client ghi SYN từ `10.20.8.17:52144` tới `203.0.113.20:443`, nhưng C2 ở server không thấy SYN; client timeout.

**Phân tích đúng:**

- Xác minh C1/C2 là đúng flow và cùng lần thử.
- Kiểm tra C2 đang capture đúng interface, namespace, IP family và không bị filter/drop.
- So NAT mapping, route, LB/backend selection, tunnel encapsulation và clock offset.
- Thu packet/log ở firewall/VPN trung gian để xác định **điểm cuối còn thấy SYN**.
- Nếu C2 capture đầy đủ và flow thực đi qua điểm đó, absence của SYN hỗ trợ mất gói trước C2; vẫn chưa biết thiết bị cụ thể nào chặn nếu thiếu drop reason.

**Kết luận:** mất packet giữa C1 và C2 là **giả thuyết có cơ sở**, cần một điểm đo trung gian hoặc log policy. Không gán trách nhiệm cho SG/NACL/ACL cụ thể chỉ từ hai ảnh chụp thiếu context.

## 21. Bảng quyết định theo bằng chứng

| Quan sát | Nên ưu tiên kiểm tra | Không nên kết luận |
| --- | --- | --- |
| File đầu tiên sau incident | Late-start hoặc ring overwrite | Không có RST/ICMP trong lúc sự cố. |
| Flow đầu file là ACK/data, không có SYN | Capture bắt giữa connection, thiếu SYN do filter/drop | TCP handshake không xảy ra. |
| `Previous segment not captured` ở frame đầu | Thiếu context hoặc sequence gap | Router đánh rơi packet. |
| `ACKed unseen segment` | Bytes đã được ACK nhưng data record không thấy | Receiver không nhận data. |
| TCP retransmission flags tăng | Gói/ACK chậm hoặc mất, reordering, capture artifact | Chính xác thiết bị gây drop. |
| `frame.number` nhảy khi display filter bật | Những frames bị **ẩn** khỏi view | Record tương ứng bị mất khỏi file. |
| `frame.time_delta_displayed` lớn, delta file không lớn | Filter đang ẩn packets khác | Capture process đã dừng. |
| `frame.cap_len < frame.len` | Snaplen truncation | Packet trên mạng bị cắt ngắn. |
| Kernel capture drops > 0 | Tool có thể thiếu records khi quá tải | Internet có cùng tỷ lệ packet loss. |
| Dropped counter bằng 0 | Cần kiểm tra capture scope/filter/hook | Đã thu toàn bộ traffic không mất một gói. |
| Chỉ C1 thấy SYN, C2 không thấy | Route/NAT, C2 drop/filter hoặc path drop | Đích đã từ chối TCP. |
| TLS data không decode HTTP | Dữ liệu mã hóa hoặc thiếu handshake/HPACK context | Server không gửi HTTP response. |
| File ring thiếu interval nhưng file khác cùng session còn | Mở nhầm subset, order/rotation | Toàn capture không có packet. |
| I/O Graph zero bins | Idle, filter, capture pause hoặc network issue | Chắc chắn mất gói đường truyền. |

## 22. Mẫu biên bản phân tích khoảng trống capture

Mẫu chỉ chứa **dữ liệu giả định**, không phải log/PCAP từ một hệ thống thật:

~~~yaml
incident_id: NET-WS-20261208-008
lesson: "Nhận diện khoảng trống do bắt gói bắt đầu muộn hoặc thu thiếu"
status: investigating
incident:
  symptom: "HTTPS reset ngắt quãng"
  observed_at: "2026-12-08T10:18:42+07:00"
  client: "client-vpn-07"
  request_id: "req-728"
  scope: "VPN A, các mạng khác chưa xác minh"
capture:
  file_name: "incident_0003.pcapng"
  first_packet_time: "2026-12-08T10:19:10+07:00"
  last_packet_time: "2026-12-08T10:24:59+07:00"
  tool: "dumpcap / phiên bản chưa xác minh"
  interface: "ens160"
  namespace: "host namespace"
  ip_family: IPv4
  snaplen: "chưa xác minh"
  capture_filter: "host 203.0.113.20 and tcp port 443"
  interface_drops: "không có metadata đủ để kết luận"
  ring_files: "chưa thu đủ inventory toàn session"
flow:
  client_tuple: "10.20.8.17:52144 -> 203.0.113.20:443/TCP"
  proxy_tuple: "nếu có proxy, cần lấy log upstream"
  stream_id_in_file: 7
observed:
  - "File đầu tiên được xem chỉ có packet sau mốc incident"
  - "Stream đầu tiên có ACK/data, không có SYN/SYN-ACK"
  - "Một số cảnh báo Previous segment not captured"
hypotheses:
  - "Capture bắt đầu muộn hoặc file trước đã bị ring overwrite"
  - "Một phần packet có thể bị BPF/capture pipeline loại"
not_proven:
  - "Chưa xác minh không có retransmission/RST trong lúc incident"
  - "Chưa chứng minh packet mất ở router/firewall"
  - "Chưa xác minh tất cả capture files trước/sau"
next_actions:
  - "Lấy inventory files và first/last timestamps của từng file"
  - "Kiểm tra drop statistics, snaplen, capture filter và route"
  - "Đối chiếu client/proxy/backend logs và capture đa điểm"
  - "Nếu thiếu lịch sử, thiết kế ring giữ đủ phút trước incident"
evidence_handling:
  original_file_preserved: false
  sha256: "chỉ tính sau khi file đóng và có bản gốc"
  access_control: "chỉ nhóm incident được phép"
changes_made: "Không thay firewall, routing, MTU hoặc timeout"
owner: "network/SRE phối hợp proxy/backend"
~~~

Cần đính kèm PCAP và log tương ứng **theo quyền truy cập phù hợp**, timestamp ISO 8601, timezone/clock offset, điểm đo, filter, file inventory, kết quả đọc lại, SHA-256, dropped counters nếu có và giới hạn quan sát. Tách rõ kết luận *fact* và *hypothesis*.

## 23. Bài tập thực hành và đáp án định hướng

### Bài A — Không có SYN ở đầu file

**Đề:** Wireshark mở file có packet đầu lúc 10:20, chỉ thấy ACK/data. Ứng dụng log ghi kết nối tạo 10:17. Có thể nói SYN đã mất trên mạng không?

**Đáp án:** Không. Đây là **late-start** phù hợp bằng chứng: capture bắt đầu sau handshake. Kiểm tra file trước của ring hoặc làm capture trước khi tạo kết nối mới. Không quy lỗi mạng từ thiếu SYN.

### Bài B — `ACKed unseen segment`

**Đề:** File có Seq=1000 Len=200, sau đó Seq=1400 Len=100; thấy ACK=1500, không có Seq=1200 trong file. Có thể nói 200 bytes 1200–1399 bị mất vĩnh viễn không?

**Đáp án:** Không. ACK tích lũy cho thấy peer đã nhận đến trước byte 1500 trong connection ấy. File đang thiếu record/nhìn sai path hoặc sequence context, có thể do capture loss/filter/late-start/file khác. Kiểm tra cả hai hướng, offload, counter drop và PCAP đối chứng.

### Bài C — Khoảng trống do display filter

**Đề:** Filter `tcp.stream == 7` khiến chỉ thấy hai packets cách nhau 5 giây. Không filter thì hàng trăm packets khác ở giữa. Có phải capture pause không?

**Đáp án:** Không thể kết luận như thế. Khoảng trống là **theo stream/filter**, không phải toàn file. Xem `frame.time_delta`, `frame.time_delta_displayed` và I/O Graph tổng.

### Bài D — Kernel capture drop bằng 0

**Đề:** Tcpdump báo `0 packets dropped by kernel` và file thiếu một SYN-ACK. Có chứng minh SYN-ACK không hề tới host không?

**Đáp án:** Không. Còn BPF, NIC/hypervisor, mirror direction, wrong interface, namespace và thời gian capture. Cần kiểm tra đúng điểm, hướng, logs và đối chứng.

### Bài E — `frame.cap_len` nhỏ

**Đề:** Một frame có `frame.len=1514`, `frame.cap_len=96`, Wireshark không giải mã được header phía trong VXLAN. Có phải đường truyền làm mất 1418 bytes?

**Đáp án:** Không. Đây là **snaplen truncation**. Bản ghi chỉ lưu 96 bytes dù packet gốc dài hơn. Không thể phục hồi 1418 bytes từ file; cần phép capture mới có snaplen đủ, phù hợp quyền riêng tư và quota.

### Bài F — Ring ghi đè mốc lỗi

**Đề:** Lỗi lúc 10:18. File cũ nhất còn 10:28, người trực xem lúc 10:40. Có thể tìm nguyên nhân trong PCAP hiện có không?

**Đáp án:** PCAP hiện tại không bao phủ lỗi, chỉ dùng để phân tích giai đoạn sau. Cần ghi hạn chế, dùng log còn giữ, thiết kế retention từ burst traffic và giảm thời gian phản ứng bảo toàn.

### Bài G — Mirror một chiều

**Đề:** Chỉ thấy client data, không thấy server ACK. Port mirroring chỉ lấy chiều đi vào server. Có được kết luận server không trả lời?

**Đáp án:** Không. Mirror không quan sát chiều phản hồi. Cần cấu hình capture được duyệt thấy cả hai chiều hoặc capture ở peer thích hợp.

### Bài H — Hai PCAP có số seq khác nhau

**Đề:** Client PCAP ghi `tcp.seq=100`, server PCAP ghi `tcp.seq=500` cho một packet có vẻ giống nhau. Chắc chắn NAT thay TCP sequence?

**Đáp án:** Không. Wireshark có thể hiển thị **relative sequence numbers** với base khác giữa hai file, hoặc hai capture thuộc flow khác qua proxy. Kiểm tra raw sequence, tuple, TCP handshake và mapping trước khi nói có sequence translation.

### Bài I — UDP/53 không có response

**Đề:** Client capture chỉ có DNS query, không thấy reply. Có thể kết luận resolver mất packet?

**Đáp án:** Chưa. Cần so query ID, source/dest port và resolver capture/log, BPF, NAT/route, TCP fallback/DoH, packet drops và đúng timestamp.

### Bài J — `Previous segment not captured` là network loss?

**Đề:** Expert Info hiển thị 17 dòng `Previous segment not captured`. Người trực ghi “17 packet bị router làm mất”.

**Đáp án:** Sai. Wireshark phát hiện sequence gaps trong dữ liệu nó thấy, không đếm chính xác packet mất trên router. Một gap có thể dài nhiều segments, xuất hiện do out-of-order, capture loss, late-start hoặc filter. Cần phân tích SEQ/ACK và đối chứng.

### Bài K — Time gap không có packets

**Đề:** I/O Graph biểu thị 30 giây không có packet, trong khi app cũng không gửi request trong khoảng đó. Đây là sự cố capture chứ?

**Đáp án:** Không có bằng chứng. Có thể là idle hợp lệ. Kiểm tra traffic nền, capture filter, process capture và log ứng dụng; chỉ gọi capture gap nếu có dữ liệu kỳ vọng/đối chứng về traffic.

### Bài L — Server không thấy SYN

**Đề:** Client PCAP thấy SYN, server PCAP không thấy. Có đủ kết luận cloud firewall chặn không?

**Đáp án:** Chưa. Phải xác minh server capture đúng NIC/namespace, filter, drop stats, source sau NAT, LB target, route và clock. Nếu đủ và còn khoảng giữa hai điểm, thêm capture/log ở firewall/LB để khoanh vùng trước khi thay policy.

## Checklist cuối buổi điều tra

1. Đã ghi rõ **flow, source/destination IP:port, giao thức, IP family, timestamp và capture point** chưa?
2. Có biết capture chạy **trước hay sau khi TCP connection được tạo** không?
3. Có xem **mọi file trong ring** và first/last timestamps thay vì chỉ mở một file?
4. Có phân biệt `frame.number` gaps do **display filter** với packet record thiếu thật không?
5. Có so `frame.time_delta` và `frame.time_delta_displayed` trước khi nói capture bị ngắt?
6. Có dùng **`tcp.stream`, raw/relative SEQ, ACK, SACK, TCP Len** để tìm bytes không quan sát không?
7. Có hiểu `Previous segment not captured` và `ACKed unseen segment` là **heuristics**, không phải xác nhận nơi mạng drop?
8. Có rà soát out-of-order/retransmission và TCP SYN/FIN chiếm sequence space không?
9. Có kiểm tra capture filter BPF, snaplen `frame.cap_len`, interface/namespace và offload không?
10. Có ghi kernel/driver/mirror capture drops, đồng thời hiểu **0 drops không chứng minh capture toàn vẹn** không?
11. Có phân biệt NAT/proxy/tunnel 5-tuples ở các điểm khác nhau không?
12. Khi so PCAP hai host, có ghi clock offset, timezone và xác nhận cùng flow/timestamp không?
13. Với DNS/UDP/QUIC, có dùng ngữ nghĩa sequence/transaction **của giao thức**, không gán TCP flags cho UDP không?
14. Nếu TLS/HTTP2 không decode được, có phân biệt **payload mã hóa/thiếu handshake** với lỗi ứng dụng không?
15. Có ghi **observed / hypothesis / not proven**, bảo vệ bản gốc/checksum, và chỉ thay cấu hình sau khi có bằng chứng đủ không?

## Ghi nhớ

**Không thấy packet trong Wireshark không đồng nghĩa packet đã mất trên mạng.** Capture có thể bắt đầu giữa connection, file ring cũ đã bị ghi đè, BPF bỏ chiều phản hồi, snaplen cắt payload, driver/kernel bỏ record hoặc biểu đồ bị display filter tạo khoảng im lặng giả. Các cảnh báo `Previous segment not captured`, `ACKed unseen segment` và `Retransmission` chỉ mô tả dấu hiệu dựa trên dữ liệu đã ghi, không cho biết chắc **thiết bị nào gây mất gói**. Hãy kiểm tra **mốc thời gian, các file liên tiếp, SEQ/ACK, capture metadata, drop stats, filter và điểm đo**, rồi đối chiếu PCAP đa điểm cùng log ứng dụng. Khi chứng cứ thiếu, ghi rõ khoảng chưa biết thay vì đưa ra kết luận hoặc chỉnh mạng theo phỏng đoán.
