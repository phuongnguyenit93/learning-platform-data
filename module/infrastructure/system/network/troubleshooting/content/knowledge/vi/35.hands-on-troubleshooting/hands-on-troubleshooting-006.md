# Đọc pcap để phân biệt truyền lại TCP với lỗi thu thập gói

Bạn mở một file `incident.pcapng` trong Wireshark, thấy hàng trăm dòng `[TCP Retransmission]`, biểu đồ I/O Graph xuất hiện đỉnh gói tin và một số dòng `[TCP Previous segment not captured]`. Kết luận đầu tiên thường là “đường truyền mất gói rất nhiều”. Nhưng cùng hình ảnh đó cũng có thể xuất hiện khi **SPAN/mirror port bị quá tải**, **kernel/capture process bỏ sót gói**, **bắt gói ở nhiều interface khiến một frame xuất hiện hai lần**, hoặc **TSO/GSO/GRO làm packet hiển thị khác wire**. Ngay cả khi TCP thực sự phát lại một đoạn dữ liệu, điều đó cũng **chưa tự chứng minh dữ liệu gốc bị mất trên đường**: ACK có thể bị mất, packet đến chậm/đảo thứ tự hoặc thuật toán phát lại sớm có thể tạo retransmission không cần thiết.

Bài thuộc chương **Thực hành tổng hợp**, module `NETWORK_TROUBLESHOOTING`. Mục tiêu chung là khoanh vùng vấn đề DNS, IP, routing, TCP, TLS và HTTP bằng đo đạc, gói tin, log và đối chiếu chéo — không thay cấu hình theo phỏng đoán. Bài tập trung vào việc **đọc pcap có kỷ luật**: làm rõ ai quan sát ở đâu, TCP sequence/ACK/SACK nói gì, dấu hiệu nào thuộc đường mạng và dấu hiệu nào có thể do hệ thống thu thập. Các traces, IP và outputs mô phỏng trong bài là **dữ liệu dạy học**, không phải capture từ một hệ thống thật.

> **Nguyên tắc cốt lõi:** Nhãn phân tích `tcp.analysis.retransmission` của Wireshark là **heuristic dựa trên những packet đã được ghi**, không phải chứng nhận rằng “network thật sự làm rơi packet”. Khi chưa biết capture point, packet drops, offloads và ACK evidence, kết luận đúng có thể chỉ là **“nghi có retransmission trong bản bắt tại điểm A; chưa xác định loss trên đường”**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích sự khác nhau giữa **TCP segment**, **packet trên wire**, **record trong pcap** và **sự kiện ứng dụng**; một thứ không luôn tương ứng 1:1 với thứ khác.
- Đọc các trường **SEQ, ACK, TCP payload length, flags, window, SACK blocks, TCP timestamps, IP ID, time delta** và sử dụng đúng quan hệ thứ tự.
- Phân biệt **TCP retransmission thực sự đã phát**, **packet loss trên đường**, **reordering**, **spurious retransmission**, **capture packet loss**, **duplicate capture** và **offload artifact**.
- Hiểu các nhãn Wireshark `Retransmission`, `Fast Retransmission`, `Spurious Retransmission`, `Out-Of-Order`, `Previous segment not captured`, `Dup ACK` và giới hạn thuật toán của chúng.
- Dùng Wireshark Statistics/Expert Information, Follow TCP Stream, Time–Sequence Graph, I/O Graphs và các display filters với chú thích giới hạn.
- Dùng `tcpdump` và `tshark` để thu thập có giới hạn/đọc lại pcap, hiểu `captured`/`received by filter`/`dropped by kernel`, snaplen và NIC counters.
- So sánh **pcap phía sender, receiver và mirror** sau khi xét NAT/LB/proxy, đồng hồ và connection identity.
- Diễn giải retransmissions trong bối cảnh RTO, fast recovery, SACK/RACK/TLP, handshake/FIN, zero-window và traffic sau TLS.
- Viết **incident finding có confidence và counter-evidence**, không quy lỗi packet loss nếu chỉ có một ảnh đỏ trong Wireshark.
- Hoàn thành các ca lab có số SEQ/ACK và câu hỏi tính toán bằng chứng, rồi đưa ra phép đo an toàn tiếp theo.

## 2. Sơ đồ: bốn nơi một segment có thể biến mất hoặc nhân đôi

~~~mermaid
flowchart LR
    A["Ứng dụng gửi bytes"] --> B["TCP sender stack<br/>SEQ/ACK, RTO, retrans queue"]
    B --> C["NIC / offloads<br/>TSO/GSO, checksum"]
    C --> D["Đường mạng<br/>switch, tunnel, firewall"]
    D --> E["Receiver NIC / GRO<br/>kernel TCP receive"]
    E --> F["Ứng dụng nhận bytes"]
    B -. "Capture hook S1" .-> P1["PCAP sender"]
    C -. "Wire/SPAN hook M" .-> PM["PCAP mirror"]
    E -. "Capture hook R1" .-> P2["PCAP receiver"]
~~~

Ba file capture có thể **cùng mô tả một flow nhưng khác số records/packet sizes**. Capture sender trước TSO có thể nhìn thấy một skb rất lớn thay vì nhiều wire segments; capture receiver sau GRO có thể thấy payload đã gộp. SPAN có thể bỏ gói khi oversubscribe hoặc nhân đôi nếu mirror hai chiều ingress/egress/trunk. Sender PCAP thiếu ACK do hướng capture/filter, còn ứng dụng vẫn gửi thành công. Phải ghi **capture hook** cụ thể, không chỉ hostname máy bắt.

### 2.1. Câu hỏi phân định cho mỗi điểm capture

| Điểm quan sát | Có thể chứng minh | Không tự chứng minh |
| --- | --- | --- |
| Sender host, trước NIC | TCP stack đã tạo/đưa segment vào đường phát ở một hook | Mỗi byte đã thực sự được NIC đưa lên wire |
| Tap/wire gần sender | Segment đã đi qua tap tại thời điểm đo | Nó đã tới receiver |
| SPAN/mirror port | Switch mirror đã giao bản sao tới collector | Mirror không drop/duplicate và packets phản ánh wire đầy đủ |
| Receiver host, ở kernel capture hook | Packet/skb được quan sát tại hook bên nhận | TCP ứng dụng đã nhận đúng byte hoặc dữ liệu không mất trước hook |
| Server app log | Request/bytes ở tầng ứng dụng đã được ghi | Toàn bộ thứ tự TCP packets hay NIC retransmission |
| Flow logs/cloud telemetry | Một flow/policy verdict đã được ghi theo sản phẩm | Mọi TCP segment, nhất là khi aggregated/sampled |

**Dữ liệu vắng mặt** chỉ có ý nghĩa trong **phạm vi điểm quan sát đã chứng minh đủ coverage**. “Receiver PCAP không thấy packet X” không đồng nghĩa “packet X không đến receiver” nếu interface, filter, drops hoặc timestamp window chưa rõ.

## 3. Sáu hiện tượng khác nhau thường được gọi chung là “mất gói”

| Hiện tượng | Điều xảy ra thật | Dấu hiệu có thể thấy | Điều cần kiểm thêm |
| --- | --- | --- | --- |
| **Network loss** | Một packet được phát nhưng không tới điểm downstream mong đợi | Sender phát X, downstream không thấy; SACK/ACK gap và retrans có thể xuất hiện | Two-vantage capture/counters, return path, clock/filter coverage |
| **True TCP retransmission** | TCP sender thực sự đưa lại sequence range đã gửi vào một lần phát khác | Cùng TCP byte range xuất hiện 2 lần ở wire/sender | Có thực là hai lần phát hay mirror duplicate? |
| **Spurious retransmission** | Sender retransmit dù dữ liệu gốc đã đến receiver | Receiver thấy dữ liệu gốc và duplicate; DSACK có thể hỗ trợ | ACK loss/reordering/timeout jitter, SACK/DSACK |
| **Out-of-order delivery** | Các packets tới theo thứ tự khác thứ tự SEQ | Receiver thấy SEQ cao trước thấp; dup ACK/SACK | Sender-side order, multi-path/reordering |
| **Capture loss / gap** | Packet tồn tại ở hook/path nhưng collector không lưu | TCP `Previous segment not captured`, missing SEQ; drop counter | NIC/kernel/capture stats, điểm capture khác |
| **Duplicate capture** | Một packet được ghi nhiều lần dù wire chỉ có một lần | Records gần như giống hệt timestamp/headers/TSval/IP ID | Interface IDs, SPAN direction, bridge/veth, checksum/offload |

**Một dòng Wireshark chỉ là dấu hiệu, không phải chẩn đoán cuối cùng.** Ngay cả khi đúng là **true retransmission**, nguyên nhân không chỉ có loss của data packet: **mất ACK**, reordering, receiver/window behavior và RTO/RACK/TLP vẫn phải được phân loại.

### 3.1. “TCP retransmission” không đồng nghĩa “100% packet loss”

Giả sử sender truyền một đoạn 1000 bytes có `SEQ=1001`, receiver nhận đủ nhưng ACK tương ứng bị mất. Sender có thể gửi lại đoạn đó vì chưa nhận xác nhận. Receiver nhìn thấy hai bản sao và gửi cumulative ACK hoặc DSACK. Ở đây **dữ liệu gốc đã đến**, nhưng sender vẫn có một **lần phát lại thật trên wire**. Muốn nói “loss ở chiều dữ liệu”, phải có bằng chứng packet gốc **không tới receiver** hoặc mất ở một hop phù hợp, không chỉ dựa vào retransmission count.

## 4. Các trường phải đọc trong pcap trước khi kết luận

| Trường Wireshark/TCP | Tác dụng khi phân tích | Bẫy |
| --- | --- | --- |
| `frame.number` | Chỉ ra record trong **file capture đang mở** | Không phải số packet trên mạng; đổi khi lọc/export/reorder file |
| `frame.time_epoch` / `frame.time_delta` | Thời điểm/thời gian giữa các records | Clock skew, clock resolution, capture reorder/buffering |
| `frame.len` / `frame.cap_len` | Kích thước wire-reported vs captured bytes | Snaplen, offload, link-layer encapsulation |
| `ip.src/ip.dst`, `ipv6.src/ipv6.dst` | Đầu IP trong điểm capture | NAT, tunnel, load balancer đổi tuple |
| `tcp.srcport/tcp.dstport` | Xác định conversation cùng IP/protocol | Source port reuse qua thời gian |
| `tcp.stream` | Nhóm conversation trong **một file** | Chỉ số do Wireshark tính, không ổn định giữa PCAPs |
| `tcp.seq` / `tcp.nxtseq` | TCP byte đầu tiên và byte tiếp theo | Relative vs absolute numbering, wraparound, SYN/FIN chiếm 1 SEQ |
| `tcp.ack` | Next byte phía kia đang mong đợi | Cumulative ACK, không xác nhận mọi byte đã đến app |
| `tcp.len` | TCP application payload length | GRO/TSO làm record có payload > MSS, offload |
| `tcp.flags` | SYN/ACK/FIN/RST/PSH... | ACK-only không phải retransmit payload, PSH không xác định message |
| `tcp.window_size` / scaling | Receiver flow-control window | Window size thô vs calculated scaling, zero window không = loss |
| `tcp.options.sack` / SACK blocks | Receiver mô tả những byte ranges ngoài lỗ đã nhận | SACK negotiation, option decoder, DSACK phải diễn giải đúng |
| TCP timestamp `TSval/TSecr` | Hỗ trợ so packet instance và RTT | Không phải globally unique ID, có thể giữ giá trị qua retrans |
| IPv4 `ip.id` | Một dấu hiệu so IP datagram | Có thể zero/reused/DF behavior, IPv6 không có header ID cơ bản |
| `tcp.checksum.status` | Checksum interpretation trên capture hook | Outgoing partial checksum offload bị báo bad không phải wire corrupt |

### 4.1. Xác định TCP conversation trước khi nhìn màu đỏ

Một 5-tuple TCP (thực tế là protocol, source IP:port, destination IP:port; chiều ngược dùng tuple đảo) cùng một **connection epoch** là đơn vị phân tích. Nếu proxy terminate TCP, client→proxy và proxy→backend **không cùng một conversation**. Nếu NAT đổi IP/port, phải có mapping. Khi port được tái dùng sau close/restart, dùng **timestamp + TCP handshake/ISN** để phân biệt; `tcp.stream` được đánh số trong file không thay bằng tracking cross-file.

## 5. SEQ và ACK: đếm **byte**, không đếm gói

TCP là **byte stream**. `SEQ` của segment dữ liệu là vị trí byte đầu tiên; `ACK=N` nghĩa phía nhận xác nhận **mọi byte liên tiếp đến trước N** đã được nhận vào TCP receive state, và đang đợi byte N. ACK không đảm bảo ứng dụng đọc/xử lý/commit những bytes đó.

### 5.1. Tính toán một chiều

~~~text
TCP handshake (Wireshark relative sequence numbering):
  C→S  SYN              SEQ=0, LEN=0
  S→C  SYN,ACK          SEQ=0, ACK=1
  C→S  ACK              SEQ=1, ACK=1

Client sends:
  Frame #4  C→S SEQ=1,    tcp.len=1000   (bytes [1,1001))
  Frame #5  C→S SEQ=1001, tcp.len=1000   (bytes [1001,2001))
  Frame #6  C→S SEQ=2001, tcp.len=500    (bytes [2001,2501))

Server cumulative ACK:
  S→C ACK=2501          (đã nhận bytes liên tiếp đến 2500)
~~~

Ký hiệu toán học `[1,1001)` là khoảng **bao gồm 1, không bao gồm 1001**. Hai segments `SEQ=1,len=1000` và `SEQ=1001,len=1000` **không overlap**, vì packet thứ nhất chứa bytes 1..1000. ACK=1001 không phải “đã nhận packet số 1001”; là next byte expected.

### 5.2. SYN và FIN chiếm sequence space

- `SYN` và `FIN` chiếm **một** số thứ tự TCP mặc dù `tcp.len=0`; ACK của SYN relative `SEQ=0` là 1.
- Pure `ACK` không mang payload, thường **không tiêu thụ SEQ**. Hai pure ACK có cùng SEQ không có nghĩa retransmitted data.
- `RST` không phải “TCP retransmission” chỉ vì lặp SEQ; đây là tín hiệu abort/connection state.
- Header options/MSS khác nhau không tự thay TCP data sequence range. Khi so data retransmit, tập trung **SEQ range + payload length + connection identity**.

### 5.3. Relative vs absolute sequence numbering

Wireshark mặc định có thể hiển thị **relative sequence numbers** để dễ đọc. Tùy chọn `Edit → Preferences → Protocols → TCP → Relative sequence numbers` ảnh hưởng cách trình bày. Khi so hai PCAP, nếu các capture bắt giữa phiên hoặc handshake không có, **relative bases có thể khác**. Muốn đối chiếu byte range chính xác, dùng absolute SEQ hoặc ghi rõ base/ISN, kết hợp 5-tuple, packet timestamp và mapping.

## 6. Ba dấu hiệu TCP thường mở đầu một cuộc điều tra retransmission

### 6.1. ACK trùng lặp (duplicate ACK)

Nếu receiver đang đợi `SEQ=1001` nhưng nhận segment `SEQ=2001`, nó có thể tiếp tục gửi `ACK=1001`, kèm SACK cho dữ liệu ở trên lỗ nếu SACK đã được thương lượng. **Lặp ACK không nhất thiết là loss**, bởi:

- Segment bị reorder, đến muộn.
- Sender phát dữ liệu không theo thứ tự vì scheduling/offload/path.
- Một pure ACK bị capture hai lần.
- Receiver/window update hoặc keepalive có hành vi trông giống ACK lặp.
- Wireshark không thấy một số packets liên quan do capture gap.

Wireshark đánh nhãn `Dup ACK` theo các điều kiện/heuristics nhất định; không đồng nghĩa mỗi ACK trùng là một retransmission hoặc một data packet bị rơi.

### 6.2. SACK — receiver biết được các byte ranges ngoài lỗ

Khi hai đầu thương lượng SACK Permitted trong SYN, receiver có thể báo các đoạn **đã nhận ngoài thứ tự**:

~~~text
Sender sends:
  SEQ=1     LEN=1000   -> receiver received
  SEQ=1001  LEN=1000   -> missing at receiver for now
  SEQ=2001  LEN=1000   -> receiver received

Receiver:
  ACK=1001
  SACK block [2001,3001)

Ý nghĩa:
  Receiver đã nhận liên tiếp trước 1001,
  đã có bytes 2001..3000,
  hiện chưa có đủ byte range [1001,2001) để tăng cumulative ACK.
~~~

Nếu trong một capture có `ACK=1001,SACK=[2001,3001)`, đó là bằng chứng receiver biết **một lỗ trong byte stream ở thời điểm ACK**. **Không chứng minh vĩnh viễn đã mất gói**: segment còn thiếu có thể đang trên đường/đảo thứ tự, và SACK chỉ phản ánh trạng thái lúc ACK được tạo.

### 6.3. DSACK — thông báo dữ liệu nhận trùng

**Duplicate SACK (DSACK)** là cách receiver có thể thông báo một byte range đã nhận trùng qua SACK option theo quy tắc giao thức. Nó giúp đánh giá retransmission có **khả năng spurious** (original bytes đã tới receiver trước bản gửi lại). Tuy vậy, DSACK không bảo đảm xác định nguyên nhân: duplicate có thể do sender retransmit hợp lệ, reordering, hoặc khác biệt điểm capture. Khi phân tích DSACK phải kiểm ACK/SACK block syntax, sequence progression và correlation với sender retransmit; không lấy một nhãn `DSACK` làm bằng chứng mọi packet loss là giả.

## 7. TCP phát lại vì đâu? RTO, fast recovery, RACK/TLP

| Cơ chế | Điều có thể kích hoạt | Mẫu trên PCAP | Bẫy |
| --- | --- | --- | --- |
| **Retransmission Timeout (RTO)** | Không có tiến triển ACK đủ hạn theo TCP timer | Gap tương đối dài rồi gửi lại unacked range | Timer phụ thuộc RTT/RTO; không có ngưỡng ms áp dụng mọi flow |
| **Fast retransmit/recovery** | SACK/duplicate ACK signals cho thấy lỗ | SACK gap, một range được gửi lại trước RTO cổ điển | `3 duplicate ACKs` là mô hình dạy học, không phải điều kiện mọi TCP stack hiện đại |
| **RACK loss detection** | Dựa trên thời gian/gói mới delivered, phát hiện suspect lost packets | Retx theo loss detection time, SACK/ACK progression | Không thể chứng minh RACK đang chạy chỉ từ Wireshark label |
| **Tail Loss Probe (TLP)** | Sender probe mất ở đuôi khi đang chờ ACK | Segment tail/probe xuất hiện sớm hơn timeout dài | Có thể new data/probe; cần sender TCP stack telemetry |
| **Spurious retransmission** | ACK bị mất/đến trễ, packet reordered, timer quá sớm | Original đã tới rồi retrans bị lặp; DSACK có thể xuất hiện | Có retx thật nhưng data gốc không bị mất |
| **SYN retransmission** | Chưa nhận SYN/ACK trong handshake | Nhiều SYN cùng connection epoch | Khác data retransmission; firewall reject thường RST, DROP thường retry |

Các cơ chế còn phụ thuộc OS/kernel version, transport offloads, congestion control, TCP options và timing; **không gán RACK/TLP cho một PCAP chỉ vì khoảng cách giữa hai frames giống ví dụ**. Dùng sender diagnostics `ss -ti`/kernel counters/traces nếu đã có quyền và log phù hợp.

### 7.1. Retransmission và congestion là quan hệ, không phải đồng nghĩa

Retransmission làm tốn băng thông, tăng RTT/latency/throughput jitter, có thể kéo theo congestion window reduction; tuy nhiên **không phải mỗi retrans do congestion**. Wireless interference, PMTUD, policy drop, receiver reordering, ACK loss hoặc app/server pauses gây biểu hiện khác nhau. Một server `Read timed out` sau 3s có thể do DB queue, không phải TCP loss; ghép HTTP/server timings trước khi sửa MTU/firewall.

## 8. Các nhãn TCP Analysis của Wireshark: chính xác chúng nói gì?

Wireshark/TShark sử dụng cơ chế phân tích trạng thái conversation để gán các trường `tcp.analysis.*`. Thuật toán và ngưỡng có thể **thay đổi giữa phiên bản**, phụ thuộc việc bộ phân tích TCP có được bật và những packets đã thấy theo thứ tự file. Khi xem capture **thiếu handshake, thiếu một chiều hoặc có duplicate records**, những nhãn này có thể sai lệch. Không suy từ một nhãn ra nguyên nhân vật lý.

| Nhãn/field | Gợi ý của bộ phân tích | Phải kiểm trước khi kết luận |
| --- | --- | --- |
| `tcp.analysis.retransmission` | Một TCP sequence range đã quan sát được gửi lại, theo heuristic | Actual SEQ/len/5-tuple, frame order, duplicate capture/offloads |
| `tcp.analysis.fast_retransmission` | Dạng retransmission được suy là fast retransmit | Duplicate ACK/SACK evidence, timing, kernel implementation |
| `tcp.analysis.spurious_retransmission` | Segment có thể gửi lại khi receiver đã ACK phần liên quan | ACK đã được thấy ở capture? Clock/reordering/duplicate? |
| `tcp.analysis.out_of_order` | Packet xuất hiện sau trong file nhưng SEQ nhỏ hơn kỳ vọng, giống reorder | Sender-side order, capture reordering, flow identity |
| `tcp.analysis.previous_segment_not_captured` | Xuất hiện khoảng trống sequence trong data quan sát | Segment thật mất, bị capture drop/filter, hoặc reordered |
| `tcp.analysis.duplicate_ack` | ACK lặp theo Wireshark heuristic | Pure ACK vs window changes/SACK/capture duplicate |
| `tcp.analysis.lost_segment` | Tên/field phụ thuộc phiên bản/dissector | Không dựa vào nhãn nếu chưa xác minh field hỗ trợ |
| `tcp.analysis.zero_window` | Receiver công bố window=0 | Flow-control backpressure, không tự là packet loss |
| `tcp.analysis.zero_window_probe` | Sender thăm dò sau zero window | Probe khác retrans do congestion/drop |
| `tcp.analysis.ack_lost_segment` | ACK nhảy qua segment mà dissector chưa thấy | Packet bị thiếu trong capture **có thể** là nguyên nhân |

**Không phải tất cả field trong bảng có trên mọi Wireshark build hoặc mọi trace.** Với các field đang nghi ngờ, dùng `Analyze → Display Filter Expression` hoặc kiểm phiên bản Wireshark/TShark để xác nhận. Trường `tcp.analysis.retransmission` và `tcp.analysis.fast_retransmission` là các trường phổ biến; cách đánh nhãn có thể khác khi `Analyze TCP sequence numbers` bị tắt.

### 8.1. Thứ tự ưu tiên khi diễn giải

1. Đầu tiên xem **raw TCP fields**: 5-tuple, SYN/FIN, SEQ, ACK, `tcp.len`, SACK, timestamp.
2. Sau đó xem **capture metadata**: điểm đặt, filter, packet drops, snaplen, offloads, file ordering.
3. Sau đó xem **Wireshark labels** như một giả thuyết hỗ trợ.
4. Cuối cùng đối chiếu **log ứng dụng, kernel stats và PCAP điểm khác** trước khi kết luận loss ở hop.

### 8.2. “Previous segment not captured” là tên dễ gây ngộ nhận

Ví dụ trong file đầu tiên bạn thấy:

~~~text
Frame #100  C→S SEQ=1001 LEN=1000
Frame #101  C→S SEQ=3001 LEN=1000 [TCP Previous segment not captured]
~~~

Bộ phân tích thiếu khoảng `[2001,3001)` trong **file đang đọc**, nhưng có ít nhất ba khả năng:

- Segment `SEQ=2001` đã gửi và bị mất thật trên đường.
- Segment đó **đã đi qua capture point** nhưng collector không giữ record.
- Segment `SEQ=2001` đến **sau** record `SEQ=3001` do reordering hoặc capture scheduling.

Nếu receiver sau đó ACK=4001 và **capture không hề thấy `SEQ=2001`**, điều này thậm chí gợi ý **capture gap** rõ hơn (nếu đó là ACK đáng tin của chính receiver, không phải proxy), vì TCP đã xác nhận byte liên tiếp. Không gán label “previous segment not captured” thành packet loss ngay.

## 9. Nhận diện **true retransmission** từ sequence range và hai lần phát

Một data retransmission sử dụng lại ít nhất một phần TCP byte range của cùng connection. Nhưng **overlap** cũng có thể xảy ra vì packetization/TSO/GSO, SYN/FIN retransmissions, capture duplicates hoặc mis-decoded conversations.

### 9.1. Bài toán hai records có vẻ trùng

~~~text
Frame  Time(s)  Src→Dst  SEQ   TCP LEN  ACK    TSval
  10   0.000    C→S      1001  1000     501   70100
  12   0.254    C→S      1001  1000     501   70352
~~~

Cùng `SEQ=1001,LEN=1000`, cùng 5-tuple và khác TCP timestamp values có thể là **hai TCP transmissions thực**. Nếu receiver capture đã thấy lần đầu và lần sau, với wall-clock có quan hệ hợp lý, có bằng chứng mạnh sender thực sự phát lần hai; **chưa chứng minh lần đầu mất**. Nếu chỉ có sender host capture, có thể TCP stack phát lại, nhưng còn cần kiểm hook/NIC offload để khẳng định hai wire emissions.

### 9.2. Những đặc điểm hỗ trợ phân biệt record mới và record bị nhân đôi

| Dấu hiệu | Nghiêng về hai lần phát riêng | Nghiêng về duplicate capture |
| --- | --- | --- |
| `tcp.seq` và `tcp.len` | Cùng range ở hai thời điểm, phù hợp RTO/fast event | Cùng range cũng xuất hiện khi một packet bị copy |
| `TSval` | Có thể tăng theo sender clock | Giống hệt thường gặp với duplicated record |
| IPv4 `ip.id` | Có thể khác trên lần IP datagram mới | Giống hệt thường gặp với mirror duplicate |
| Frame bytes/payload | Same TCP data, headers có thể thay (TSval/IPID/checksum) | Toàn bộ serialized frame gần như byte-for-byte giống |
| Packet timestamps | Cách nhau phù hợp ACK/RTO; thấy progress | Cách nhau vài microseconds do hai mirror paths |
| Capture interface ID | Hai hook/directions hoặc SPAN có thể trùng | Same packet được ghi ở hai interfaces |
| Receiver ACK/SACK progression | Có ACK gap/loss response hoặc DSACK | Không có dấu hiệu sender cần retrans, nhưng không tuyệt đối |

**Không áp dụng quy tắc tuyệt đối** “TSval khác = retransmission thật”, hoặc “TSval giống = duplicate capture”. TCP timestamp clock có độ phân giải hữu hạn và TSval của retransmission có thể giống nếu phát nhanh; một middlebox có thể viết lại headers. IPv4 `ip.id` có thể zero, random, reuse, hoặc phụ thuộc DF/OS; IPv6 không dùng IPv4 IP ID. Luôn dựa vào **tổ hợp evidence**.

### 9.3. Segment retransmitted có thể đổi kích thước

~~~text
First send:
  SEQ=1001 LEN=2000  -> byte range [1001,3001)

Second send after resegmentation:
  SEQ=1001 LEN=1000  -> byte range [1001,2001)
  SEQ=2001 LEN=1000  -> byte range [2001,3001)
~~~

Việc thiếu hai records 1000 bytes trong sender capture không đủ để nói chỉ có một retransmission 2000 bytes. Offload hoặc MSS/path changes có thể tạo **resegmentation** giữa lần phát. Khi phân tích, so **byte ranges và captured TCP payload**, không đơn giản đếm frame numbers. `tcp.len` > MSS cũng không mặc nhiên là wire packet không hợp lệ nếu capture trước segmentation offload.

### 9.4. Kiểm fingerprint của packet

Nếu được phép và payload không nhạy cảm, có thể so bytes/headers của bản gốc và lần nghi lặp. Khi có TLS, **không cần giải mã**: SEQ, len, timestamps, packet timing và encrypted byte-range position thường đủ để định vị overlap. Không xuất TLS keys, HTTP Authorization hoặc PII vào báo cáo chỉ để phân biệt retransmission. Nếu cần payload hash, lưu fingerprint trong phạm vi được phép, nêu rõ đó là hash của captured bytes/snaplen subset, không chứng minh full payload bằng nhau.

## 10. Capture loss: tại sao PCAP có thể thiếu gói dù đường mạng khỏe?

Một packet đi qua máy không nhất thiết xuất hiện trong file:

~~~mermaid
flowchart LR
  W["Wire / NIC RX"] --> N["NIC queue/driver"]
  N --> K["Kernel capture hook"]
  K --> B["Capture ring / socket buffer"]
  B --> U["tcpdump/dumpcap process"]
  U --> D["Disk / pcapng output"]
  N -. "hardware queue/driver drops" .-> X["Khả năng không tới hook"]
  B -. "ring overflow" .-> Y["Dropped by kernel"]
  U -. "user-space/backpressure" .-> Z["Output loss / gaps"]
~~~

Nguyên nhân có thể gồm RX queue overflow, CPU IRQ saturation, driver drops, kernel ring buffer quá nhỏ, high packet-rate, capture process bị scheduling delays, disk writes chậm, capture filter hoặc permission, mirrored stream vượt link capacity, packet broker lossy, checkpoint/replay artifacts. **Mỗi counter đo một chặng riêng**, không cộng dồn tùy tiện.

### 10.1. Các bộ đếm cần hiểu chính xác

| Bộ đếm/nguồn | Ý nghĩa thường gặp | Không được suy |
| --- | --- | --- |
| `tcpdump: packets captured` | Records được capture process nhận/ghi theo semantics tool | Tổng số packets trên wire |
| `packets received by filter` | Packet count tại capture interface/filter theo OS/tool | Tất cả packets có thể ghi ra file |
| `packets dropped by kernel` | Drops được capture subsystem/kernel báo | Tổng network drops hoặc NIC RX drops |
| `ip -s link` RX dropped/errors | Interface/device counters hệ thống | Chỉ TCP flow đang điều tra |
| `ethtool -S eth0` | Driver/NIC counters (tên tùy vendor) | Counter nào cũng luôn là packet loss thật trên wire |
| SPAN/mirror port counters | Mirror/output congestion/drop tại switch/broker | Traffic production forward path bị mất |
| Wireshark `Previous segment not captured` | Byte range bị thiếu trong file/analysis state | Kernel drop counter đã tăng |

**`tcpdump` ba số liệu phụ thuộc OS/filter/backend và thời điểm**, ví dụ `received by filter` đôi khi khác ý nghĩa giữa platforms; đọc help/version và ghi cụ thể output. Một `dropped by kernel: 0` **không loại trừ** drops ở NIC, SPAN, capture filter, trước hook, user-space hoặc trên network. Một `RX dropped` tăng cũng **không tự chứng minh** TCP segment của flow đang xem bị mất.

### 10.2. Phân biệt “không bắt được” và “không phát”

Nếu sender PCAP có:

~~~text
F1   C→S SEQ=1001 LEN=1000
F2   C→S SEQ=3001 LEN=1000
F3   S→C ACK=4001
~~~

Không thấy segment `SEQ=2001,LEN=1000` trong sender PCAP, nhưng ACK=4001 từ đúng peer (không có middlebox termination) cho thấy receiver **đã nhận liên tiếp** tới 4000, hoặc ít nhất TCP peer đang xác nhận như vậy. Segment có thể đã được phát và **capture bỏ sót**. Nếu F2 được gắn “previous segment not captured”, không kết luận “network lost [2001,3001)” chỉ từ đó. Cũng xem possibility **TCP segmentation offload** và capture khác hooks.

## 11. Duplicate capture: một packet đi hai nhánh mirror thành hai records

Một switch SPAN có thể mirror ingress và egress vào một collector; nếu cùng packet đi qua cả hai monitored ports hoặc VLANs, có thể có **hai bản sao**. Host chạy Linux bridge/veth/bond/tunnel cũng có thể ghi cùng một logical packet ở nhiều capture hooks. File gộp nhiều PCAP từ các điểm khác nhau có thể sinh trùng.

### 11.1. Dấu hiệu mirror duplicate điển hình

~~~text
Frame   Time(s)       InterfaceID  SEQ   LEN  IPID   TSval
  420   1.000001      0            1001  1000  4012   70010
  421   1.000004      1            1001  1000  4012   70010

Diff = 3 microseconds; headers giống nhau,
interface IDs khác, không có ACK/retrans trigger giữa hai records.
~~~

Điều này **gợi ý rất mạnh** cùng packet được ghi ở hai điểm, nhưng không bảo đảm 100%. Kiểm pcapng Interface Description Blocks, SPAN configuration, directions, VLAN tags, frame bytes và physical port topology. Nếu hai records thực ra đi qua hai branches khác nhau của path, đó vẫn có thể là hai quan sát của **một lần phát**.

### 11.2. Vì sao “xóa duplicate rồi tính lại loss” cần cẩn trọng?

Một số tools có chức năng deduplicate packets theo hash/headers/time window. Nếu window quá lớn hoặc fingerprint quá đơn giản, bạn có thể **xóa mất retransmission thật** (cùng TCP payload/SEQ nhưng là lần phát thứ hai). Nên:

1. Giữ **raw PCAP bất biến** và hash.
2. Ghi rõ dedup rule/window/fields và phiên bản công cụ.
3. Tạo **derived PCAP/counted view** riêng nếu được phép.
4. Đối chiếu flow cụ thể với ACK/SACK/timestamps và hai capture points.
5. Công bố counts **trước và sau dedup**, không thay raw để làm dashboard đẹp.

## 12. Reordering trong mạng khác reordering trong capture

**Network reordering:** receiver thật sự thấy SEQ cao trước SEQ thấp. **Capture reordering:** packets ở nguồn có thể tới capture buffers/CPU queues/hardware timestamp pipelines theo thứ tự khác hoặc các file merge theo clock lệch. Trong pcap chúng có hình dạng giống nhau nếu chỉ nhìn `frame.number`.

### 12.1. Sơ đồ hai chiều với packet bị đảo trên đường

~~~mermaid
sequenceDiagram
  participant C as Sender C
  participant N as Mạng nhiều đường
  participant S as Receiver S
  C->>N: SEQ=1001 LEN=1000 (P1)
  C->>N: SEQ=2001 LEN=1000 (P2)
  Note over N: P1 đi chậm, P2 đi trước
  N->>S: P2 [2001,3001) đến trước
  S-->>C: ACK=1001, SACK [2001,3001)
  N->>S: P1 [1001,2001) đến sau
  S-->>C: ACK=3001
~~~

Trong ví dụ, **không có packet loss** và không nhất thiết có retransmission, nhưng Wireshark có thể hiển thị `Out-Of-Order`, duplicate ACK hoặc `Previous segment not captured` tại thời điểm P2 xuất hiện. Nếu sender đã retransmit P1 trước khi P1 đến muộn, đó mới có thể là **spurious retransmission thật**.

### 12.2. Cách phân định capture-order artifact

- Kiểm packet timestamps **monotonic** hay có đảo, phân giải đồng hồ và ordering của capture backend.
- Nếu merge nhiều files, ghi **UTC offset và uncertainty** của từng nguồn; không dùng frame order sau merge làm thứ tự wire.
- So seq progression tại sender và receiver **cùng interface một chiều** trước khi quy mạng reorder.
- Kiểm `tcp.analysis.out_of_order` **cùng SACK/ACK**: bộ phân tích chỉ nhìn records, không trực tiếp nhìn wire.
- Nếu packet đến sau khoảng rất ngắn, có thể reorder thật hoặc capture scheduling; nếu cả hai PCAP có cùng timestamp resolution thấp, khó khẳng định.

## 13. TSO/GSO/GRO/LRO: byte stream giống nhau, packet records khác nhau

Offloads giảm CPU:

- **TSO (TCP Segmentation Offload):** TCP/IP stack có thể đưa một packet/skb lớn xuống NIC, NIC cắt thành nhiều wire-sized TCP segments.
- **GSO (Generic Segmentation Offload):** phân đoạn được trì hoãn trong kernel/network stack, có thể trên nhiều paths/virtual devices.
- **GRO (Generic Receive Offload):** gộp nhiều received packets thành một skb trước khi các tầng trên xử lý/capture hook tương ứng.
- **LRO (Large Receive Offload):** receive aggregation ở NIC/driver; có thể ảnh hưởng forwarding/mirroring và diễn giải gói.
- **Checksum offload:** checksum TCP/IP có thể được NIC hoàn tất **sau** khi host capture hook lấy bản sao, khiến Wireshark báo `bad checksum` trên outgoing packets dù wire checksum đúng.

### 13.1. Ví dụ một skb lớn và các wire packets

~~~text
Sender host PCAP trước TSO:
  C→S SEQ=1001 LEN=6000   (1 record trong host capture)

Wire TAP (MSS=1460, chia payload 6000 bytes):
  C→S SEQ=1001 LEN=1460
  C→S SEQ=2461 LEN=1460
  C→S SEQ=3921 LEN=1460
  C→S SEQ=5381 LEN=1460
  C→S SEQ=6841 LEN=160

Receiver host PCAP sau GRO (tùy hook):
  Có thể thấy một skb lớn hơn MSS thay vì đủ 5 records.
~~~

Tính toán: `1460 × 4 = 5840`, còn `6000 − 5840 = 160` bytes. Một host PCAP có `tcp.len=6000` trên Ethernet MTU 1500 **không chứng minh wire phát jumbo frame**. Chỉ khi capture đúng wire/tap hoặc thiết bị cung cấp counters/timestamps phù hợp mới suy được segmentation trên đường.

### 13.2. Offload không tự sinh “packet loss”

Nếu Wireshark ở sender host báo “TCP Previous segment not captured” khi stream đi qua offload, có thể do cách kernel capture tạo records/coalescing/segmentation, không phải thật sự rơi trên switch. Tương tự, checksum partial trên outgoing packets không tự chứng minh receiver discard packets. **Đừng tắt TSO/GSO/GRO/checksum offload trên production chỉ để pcap dễ đọc**: đó là thay đổi hiệu năng/đường xử lý có blast radius, cần approval/rollback riêng.

### 13.3. Đọc trạng thái offload và counter — chỉ đọc

~~~bash
# Linux host NIC, nếu được phép và đã có ethtool:
ethtool -k eth0
ethtool -S eth0
ip -s link show dev eth0

# Chỉ quan sát; KHÔNG chạy ethtool -K trên production.
~~~

Trên Pod/veth, offload features và NIC counters có thể khác physical NIC; `ethtool -S` trả driver-specific keys, không thống nhất giữa vendors. Ghi **interface, netns, timestamp, tool version và field meanings**. Một offload enabled flag không chứng minh mọi flow chắc chắn được offload trong cửa sổ đang xét.

## 14. Snaplen, truncated records và checksum: “thiếu bytes” không giống “mất packet”

**Snaplen** là giới hạn số bytes được copy mỗi packet vào capture. Ví dụ `tcpdump -s 96` có thể đủ để xem Ethernet/IP/TCP header trong tình huống đơn giản nhưng **không đủ cho mọi IPv6 extension headers, VLAN tags, TCP options, encapsulated traffic hoặc payload**. Trên pcap, so:

~~~text
frame.len     = 1514     (độ dài frame mà capture báo)
frame.cap_len = 96       (bytes thực có trong file)

Result:
  Packet record bị truncated bởi snaplen,
  KHÔNG có nghĩa trên wire chỉ có 96 bytes.
~~~

Nếu TCP header/options cũng bị cắt, Wireshark có thể **không phân tích được SEQ/ACK/SACK đúng** hoặc gắn “malformed/truncated”. Nếu chỉ phần payload bị cắt, `tcp.len`/`frame.len` có thể vẫn báo kích thước gốc từ metadata, nhưng nội dung payload không có đầy đủ để so hash. Cần ghi `snaplen` và tỷ lệ `cap_len < len`, không dùng thiếu payload bytes làm chứng cứ mạng bị mất data.

### 14.1. Checksum incorrect tại sender host

~~~text
Outgoing host capture:
  tcp.checksum.status = bad/partial (do checksum offload)
  Driver/NIC hoàn tất checksum sau capture hook.

Receiver-side capture:
  Có thể thấy checksum hợp lệ trên wire-delivered packet.
~~~

Nếu Wireshark báo invalid checksum trong sender-host capture, **đừng kết luận switch/router corrupt packet** trước khi xác minh offload, capture point và receiver-side evidence. Trên mirror/tap gần wire, checksum errors có thể có ý nghĩa khác, nhưng capture truncated/malformed frames cũng cần kiểm.

### 14.2. Kiểm hiển thị checksum và TCP dissector

- `Edit → Preferences → Protocols → TCP`: xem các tùy chọn sequence analysis, relative sequence, checksum validation và stream reassembly phù hợp phiên bản.
- Bật/tắt checksum validation **chỉ để phân tích** và ghi setting khi báo cáo; thay setting không sửa pcap raw.
- Nếu Wireshark loại một số packet khỏi reassembly do checksum, kết quả `retransmission`/`missing segment` có thể đổi.
- Không “sửa checksum” rồi ghi đè raw file để ép Wireshark báo không lỗi. Giữ derived copy và transformation log khi cần.

## 15. Clock, thứ tự packet record và thời điểm phát thực

Timestamp trong pcap có thể là **host software timestamp**, **NIC hardware timestamp**, **switch timestamp** hoặc timestamp sinh từ log export; độ phân giải và độ chính xác khác nhau. Pcapng có thể chứa nhiều interfaces với timestamp precision/offset khác. Một record trễ hơn không tự chứng minh packet được phát trên wire trễ hơn nếu đường capture buffering khác.

### 15.1. Các mốc cần tách

~~~text
T1: TCP stack quyết định retransmission.
T2: NIC thực phát wire segment.
T3: Tap/SPAN nhận bản sao.
T4: Collector timestamp packet.
T5: Capture program ghi pcap vào disk.

T1/T2/T3/T4/T5 có thể cách nhau khác nhau,
và thứ tự arrival đến collector có thể khác wire order.
~~~

**Duration** như `T4(second) - T4(first)` phản ánh khoảng cách trong **file/hook**. Nếu muốn so sender và receiver captures, cần **NTP/PTP offset và uncertainty**, xác định capture timestamp sources và NAT path; không dùng chênh lệch hai clocks chưa đồng bộ làm RTT.

### 15.2. Bẫy khi dùng thời gian của Wireshark

| Thiết lập/cột | Tác dụng | Cần ghi khi tái kiểm |
| --- | --- | --- |
| `Time of Day` | Giờ hiển thị theo timezone | UTC/offset, source clock |
| `Seconds Since Beginning of Capture` | Trục tương đối bắt đầu file | Không có nghĩa flow start đúng 0 |
| `Seconds Since Previous Captured Packet` | Delta giữa records liên tiếp | Có thể thuộc flow khác; capture ordering |
| `Seconds Since Previous Displayed Packet` | Delta sau **display filter** | Khác delta raw khi filter loại packets |
| `tcp.time_relative` | Thời gian theo TCP conversation do dissector | Cần TCP stream mapping và handshake coverage |
| `frame.time_epoch` | Timestamp dạng Unix epoch | Precision/clock quality không tự được giải quyết |

Nếu đồ thị I/O có spike, cần xác định **bin interval** và packet timestamps; một retransmission thấy ở bin 3 chưa chắc phát sinh tại thời điểm application timeout trong bin 3 nếu clocks/ingest khác nhau.

## 16. Mô hình mất gói ở network và mất record ở capture

### 16.1. Mất data packet thật, receiver phát hiện lỗ

~~~mermaid
sequenceDiagram
  participant C as Client sender
  participant X as Network drop point
  participant S as Server receiver
  C->>S: SEQ=1 LEN=1000 (P1) đến
  S-->>C: ACK=1001
  C->>X: SEQ=1001 LEN=1000 (P2)
  Note over X: P2 bị drop trước receiver
  C->>S: SEQ=2001 LEN=1000 (P3) đến
  S-->>C: ACK=1001, SACK [2001,3001)
  Note over C: Sender loss detection
  C->>S: SEQ=1001 LEN=1000 (P2 retrans)
  S-->>C: ACK=3001
~~~

Nếu sender/wire capture có P2 original và retrans, receiver capture **chỉ thấy P2 retrans** (capture đủ coverage), ACK/SACK gap phù hợp, đây là **bằng chứng mạnh dữ liệu bị mất/trễ trước receiver**. Tuy nhiên chính xác **hop nào** vẫn chưa biết; cần capture gần hai phía của thiết bị nghi ngờ, counters/flow logs và clock correction.

### 16.2. Data được nhận, nhưng sender capture bỏ record

~~~text
Sender PCAP:
  F10  C→S SEQ=1    LEN=1000
  F11  C→S SEQ=2001 LEN=1000   [Previous segment not captured]
  F12  S→C ACK=3001

Receiver PCAP đáng tin:
  R10  C→S SEQ=1    LEN=1000
  R11  C→S SEQ=1001 LEN=1000
  R12  C→S SEQ=2001 LEN=1000
  R13  S→C ACK=3001

Interpretation:
  Data range [1001,2001) đã đến receiver.
  Sender PCAP thiếu record, không có data packet loss tại receiver
  đối với range này. Cần tìm capture gap/filter/offload tại sender.
~~~

**Khả năng khác:** sender PCAP lấy trước TSO, receiver PCAP lấy sau GRO hoặc ngược lại; cần so byte ranges chứ không ép frame count bằng nhau. Nếu sender file chỉ bắt hướng egress nhưng receiver bản copy ở mirror nhiều interface, phải xét duplicate và filtering.

### 16.3. Data original đến receiver, ACK bị mất và retrans thật phát sinh

~~~text
Sender:
  t=0.000  C→S SEQ=1001 LEN=1000
  t=0.230  C→S SEQ=1001 LEN=1000 (retransmission)

Receiver:
  t=0.020  C→S SEQ=1001 LEN=1000 (original)
  t=0.250  C→S SEQ=1001 LEN=1000 (duplicate)

ACK path:
  ACK=2001 from receiver at t=0.021
  ACK not observed at sender until retrans-triggered response.
  DSACK có thể xuất hiện nhưng không phải bắt buộc.

Interpretation:
  Sender thực phát retrans, nhưng original data không bị drop.
  Nghi ACK path loss/late ACK, timeout/reorder hoặc capture gap ở ACK.
~~~

**Độ chắc chắn:** Nếu cả hai captures đồng bộ và đủ coverage cùng connection epoch, case này chứng minh dữ liệu gốc đã được receiver thấy trước bản gửi lại. Nếu không thấy ACK ở sender, có thể ACK thất lạc trên đường hoặc **sender capture thiếu record ACK**, nên đừng khẳng định “mất ACK” nếu thiếu bằng chứng điểm thứ hai.

## 17. SPAN/mirror oversubscription: mất gói trong cổng quan sát

Ví dụ switch có hai cổng full duplex 1 Gbit/s mà muốn mirror cả hai chiều của cả hai cổng vào **một** collector 1 Gbit/s. Traffic production có thể được forward đầy đủ trong switching fabric nhưng lượng traffic mirror vượt collector capacity và bị drop. Một PCAP từ mirror có **TCP seq gaps** và `previous segment not captured`, dù server nhận đủ bytes.

### 17.1. Bài toán công suất đơn giản

~~~text
Mirrored source traffic:
  Port A ingress 0.6 Gb/s + egress 0.4 Gb/s
  Port B ingress 0.5 Gb/s + egress 0.3 Gb/s
  Aggregate mirror requested = 1.8 Gb/s

Mirror destination:
  1 Gb/s physical line (chưa tính framing/overheads)

Oversubscription:
  Requested > available. Mirror loss likely under load,
  mặc dù production forwarding path có thể không loss.
~~~

Tổng `0.6+0.4+0.5+0.3=1.8` Gb/s. Đây là **mô hình upper-bound**; nếu cùng packet xuất hiện nhiều lần trong các source mirror, lượng copy có thể bị đếm trùng theo cấu hình. Không suy drop chính xác `0.8 Gb/s` nếu chưa biết burst, buffers, frame overhead và switch scheduling.

### 17.2. Dấu hiệu nghi mirror là bottleneck

- PCAP chỉ từ SPAN báo gaps, còn **receiver host** có full ACK progression/app goodput bình thường.
- Mirror port counters ghi drops/overruns trong cửa sổ incident.
- PCAP record timestamps bursty, có packet duplicates do mirror nhiều directions/ports.
- Các flows khác nhau đồng loạt mất records trong cùng spike collector load.
- Một TAP chuyên dụng, nếu có, hoặc capture khác điểm lại thấy segments đã “mất”.

**Hướng an toàn:** Kiểm cấu hình mirror/port rates/counters từ quyền read-only, thu mẫu hẹp hơn hoặc dùng broker/tap đủ capacity theo phê duyệt. Không sửa production forwarding rules để chữa **monitoring loss**.

## 18. Kiểm tra dữ liệu capture trước khi mở Expert Information

Một quy trình nhập file tốt:

1. Ghi **hash SHA-256 của raw PCAP/PCAPNG** và giữ bản gốc read-only.
2. Xác định **format, interfaces, timestamp precision, snaplen, capture filter, length và packet count**.
3. Thu phiên bản **Wireshark/TShark, OS, NIC/driver, capture tool** khi sẵn có.
4. Xác định dữ liệu lấy từ **sender, receiver, SPAN, tap, overlay node, Pod veth, VPN gateway**.
5. Kiểm **drops ở NIC/kernel/capture** và mirror oversubscription, ghi **NOT_REPORTED** nếu không có counters.
6. Kiểm **full-duplex directions**, IPv4/IPv6, TCP/UDP, capture filter có bỏ ACK/handshake/ICMP không.
7. Kiểm **TLS/HTTP proxy, NAT/LB**, vì hai sides có thể không cùng TCP conversation.
8. Kiểm **time source/offset** khi so với logs hoặc PCAP thứ hai.
9. Chỉ sau đó chọn **một TCP stream và một cửa sổ sự cố cụ thể** để phân tích.

### 18.1. Ví dụ evidence header

~~~yaml
evidence_id: E-PCAP-014
capture_file: sender-zone-b.pcapng
origin: checkout-pod-uid-placeholder
capture_hook: "Pod netns eth0, egress+ingress"
source_clock: "UTC, NTP offset +12ms, uncertainty ±10ms"
window_utc: "2026-12-08T09:14:18Z/2026-12-08T09:14:33Z"
capture_filter: "host 10.42.7.12 and tcp port 443"
snaplen: 160
tool_version: "tcpdump version documented separately"
interface_rx_drops: "NOT_REPORTED"
kernel_capture_drops: "reported 0; NIC/mirror unknown"
raw_sha256: "<64-hex-digest-placeholder>"
limitations: "host capture, offloads enabled; no receiver capture"
~~~

Đây là **manifest mô phỏng**, không phải file cần tạo trong module. Digest placeholder phải thay bằng digest thật ở hồ sơ sản xuất. Capture `-s 160` vẫn có thể thiếu encapsulated inner headers hoặc full TLS payload; không viết “full packet captured” chỉ dựa snaplen 160.

## 19. Wireshark GUI: quy trình đọc từng flow

### Bước A — Chọn đúng conversation

Mở bản copy raw PCAP, xác nhận thời gian/capture interface. Dùng `Statistics → Conversations → TCP` hoặc `Statistics → Endpoints` để định vị nguồn/đích; chọn conversation trùng **actual source/destination IP:port và incident time**, không chỉ chọn flow có `Packets` lớn nhất. Nếu pcap merge nhiều interfaces, tách phân tích per-interface khi cần.

### Bước B — Lọc và xem TCP header fields

~~~text
# Giới hạn flow (ví dụ):
ip.addr == 10.42.7.12 && tcp.port == 443

# Sau khi xác định stream index trong file:
tcp.stream == 12

# Bắt đầu bằng toàn stream, không chỉ retransmissions:
tcp.stream == 12 && tcp.len > 0

# Hiển thị riêng các ACKs của stream:
tcp.stream == 12 && tcp.len == 0 && tcp.flags.ack == 1
~~~

Chọn TCP packet, mở `Transmission Control Protocol` và đọc **Sequence Number, Next Sequence Number, Acknowledgment Number, TCP Segment Len, Flags, Window, Options, SACK**; thêm các fields thành columns nếu giúp đối chiếu. Xem `Packet Details` và `Packet Bytes` chỉ trong phạm vi cho phép vì payload có thể chứa secrets.

### Bước C — Xem flags/nhãn có điều kiện

~~~text
# Repeated TCP ranges được Wireshark suy ra:
tcp.analysis.retransmission

# Fast retransmission:
tcp.analysis.fast_retransmission

# Có thể là spurious retransmission:
tcp.analysis.spurious_retransmission

# Out of order:
tcp.analysis.out_of_order

# Sequence gap đã thấy trong file:
tcp.analysis.previous_segment_not_captured

# Duplicate ACK analysis:
tcp.analysis.duplicate_ack

# TCP RST:
tcp.flags.reset == 1
~~~

Khi dùng filter, nhớ `frame.time_delta_displayed` là khoảng cách giữa **hai displayed packets**, không nhất thiết giữa hai captured packets hoặc hai transmissions. Xem cả **mỗi packet gốc, ACK/SACK lân cận và thời điểm trước/sau**; không chỉ xuất danh sách đỏ `retransmission` rồi cộng số.

### Bước D — Expert Information và graphs

- `Analyze → Expert Information`: tổng hợp các nhãn/anomalies; ghi tool version, filter, tổng số packets và warning categories. Expert count **không phải % network packet loss**.
- `Statistics → TCP Stream Graphs → Time-Sequence (Stevens hoặc tcptrace tùy phiên bản)`: xem sequence progression, retransmitted ranges, ACK/SACK. Giao diện menu có thể thay theo phiên bản.
- `Statistics → I/O Graphs`: so packet rate và bytes per interval, dùng filters riêng (all TCP vs retrans vs RST); lưu interval và unit, đừng gộp packets với bytes.
- `Statistics → Conversations`: xem bytes per direction và duration; phải biết conversation có thể bị capture thiếu/chứa duplicates hoặc offload.

**Lỗi phổ biến:** Khi tô graph đỏ theo `tcp.analysis.retransmission`, một spike có thể là **Wireshark-labeled repeated sequence events**, không chứng minh chỉ số “loss rate” hoặc “goodput loss” tương ứng. Tổng số retransmission frames / tổng TCP frames **không bằng xác suất mất gói**, vì ACK-only, segmentation differences, SPAN duplicates và window/flow dynamics làm mẫu số không cùng loại.

## 20. TShark/tcpdump: phân tích PCAP offline theo hướng có thể tái kiểm

Trước tiên, với một PCAP **đã được cấp quyền truy cập**, dùng commands **chỉ đọc** để xác định metadata và trích xuất fields; không cần chạy traffic mới.

### 20.1. Đọc thông tin file và xác minh hash

~~~bash
# Chạy trên bản PCAP/PCAPNG trong lab/vault được phép:
capinfos incident.pcapng
sha256sum incident.pcapng
tshark --version

# macOS nếu không có sha256sum:
shasum -a 256 incident.pcapng
~~~

`capinfos` có thể cho thời gian đầu/cuối, packet count, file/packet size, encapsulation, interface metadata tùy loại file và version; **không tự suy kernel drop counters bằng 0** nếu file không lưu. Nếu output có `strict time order: false` hoặc packets trên nhiều interfaces, kiểm timestamp ordering trước khi kết luận network reordering.

~~~powershell
# Trên Windows: chỉ đọc file và lấy SHA-256.
Get-FileHash -LiteralPath 'C:\Evidence\incident.pcapng' -Algorithm SHA256
~~~

### 20.2. Trích TCP SEQ/ACK/len và TCP analysis flags

~~~bash
# Đọc file; dữ liệu xuất ra stdout, không ghi đè raw pcap.
tshark -r incident.pcapng \
  -Y 'tcp.stream == 12' \
  -T fields -E header=y -E separator=, \
  -e frame.number \
  -e frame.time_epoch \
  -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport \
  -e tcp.seq -e tcp.ack \
  -e tcp.len -e tcp.flags \
  -e tcp.analysis.retransmission \
  -e tcp.analysis.fast_retransmission \
  -e tcp.analysis.out_of_order \
  -e tcp.analysis.previous_segment_not_captured
~~~

**Lưu ý:** các `-e` field names khả dụng tùy TShark version; nếu tool báo unknown field, kiểm field list trên chính bản cài đặt và ghi cách điều chỉnh. Với IPv6 dùng `ipv6.src/ipv6.dst`; trường `ip.src/ip.dst` chỉ dành cho IPv4. `tcp.seq/tcp.ack` có thể được xuất ở **relative numbering** do dissector preference; nếu cần cross-file byte comparison, kiểm absolute SEQ và handshake.

### 20.3. Đếm các sự kiện theo một stream — không gọi là tỷ lệ mất gói

~~~bash
# Count frame records được Wireshark/TShark gắn nhãn retx
# trong stream index 12 của một file.
tshark -r incident.pcapng \
  -Y 'tcp.stream == 12 && tcp.analysis.retransmission' \
  -T fields -e frame.number

# Xem data-bearing records, không chỉ nhãn.
tshark -r incident.pcapng \
  -Y 'tcp.stream == 12 && tcp.len > 0' \
  -T fields -e frame.number -e tcp.seq -e tcp.len

# Xem SACK/ACK related events trong stream.
tshark -r incident.pcapng \
  -Y 'tcp.stream == 12 && tcp.flags.ack == 1' \
  -T fields -e frame.number -e tcp.ack -e tcp.options.sack
~~~

Nếu `tcp.options.sack` không có trên version hiện tại, kiểm dissector field help và dùng Packet Details trong Wireshark. Không suy `0 lines` tức **network có 0 retransmissions**, vì capture có thể bị filter thiếu data, Wireshark analysis disabled, traffic resegmented/offloaded hoặc stream index sai.

### 20.4. Tổng quan conversation và I/O stat

~~~bash
# Thống kê conversation, có thể khác UI theo phiên bản.
tshark -q -r incident.pcapng -z conv,tcp

# I/O stat theo mỗi giây, đơn vị/phương pháp phải đọc output.
tshark -q -r incident.pcapng -z io,stat,1
~~~

**Không dùng số bytes trong conversation như TCP application goodput mặc định**: nó có thể gồm retransmitted bytes, TCP/IP overhead, duplicated records hoặc offload-aggregated records. Nếu muốn báo unique application bytes, cần xác định tập unique sequence ranges và hiểu capture completeness, plus TLS/HTTP multiplexing/proxy if applicable.

### 20.5. tcpdump đọc offline với timestamps đầy đủ

~~~bash
# Chỉ đọc PCAP, -nn không reverse-DNS/resolve service names.
tcpdump -nn -tttt -r incident.pcapng 'tcp'

# Lọc IP/port đúng flow (chỉ nếu tcpdump hỗ trợ capture format):
tcpdump -nn -tttt -r incident.pcapng \
  'host 10.42.7.12 and tcp port 443'
~~~

Một số bản `tcpdump/libpcap` không hỗ trợ mọi metadata của pcapng hoặc advanced link types; nếu không đọc được, dùng Wireshark/TShark tương thích. Khi so với Wireshark, ghi **chính xác tool version và filter**. tcpdump BPF filter khác Wireshark display filter; không copy `tcp.analysis.retransmission` vào tcpdump BPF.

## 21. Capture mới: an toàn, đủ cả hai chiều và giới hạn chi phí

**Bật packet capture là một hành động ghi/quan sát có chi phí**, không hoàn toàn read-only: có thể cần quyền cao, ghi dữ liệu nhạy cảm, tạo I/O và làm thay đổi tải. Chỉ chạy sau khi có authorization với interface, source/destination, thời lượng, kích thước và retention rõ.

### 21.1. Mẫu live capture có giới hạn

~~~bash
# Ví dụ Linux trong lab/host được cấp quyền:
sudo tcpdump -i eth0 -nn -s 160 -c 300 \
  -w incident-zone-b.pcap \
  'host 10.42.7.12 and tcp port 443'

# Chỉ khi được phép, xét cả DNS/ICMP liên quan:
sudo tcpdump -i eth0 -nn -s 160 -c 300 \
  -w incident-path.pcap \
  '(host 10.42.7.12 and tcp port 443) or (port 53) or icmp or icmp6'
~~~

**Giới hạn thực tế:**

- `-c 300` ngừng sau một số captured packets; không bảo đảm chứa nguyên cả handshake, window lỗi hoặc bao phủ mọi flows. Có thể dùng giới hạn **thời gian/rotation/size** qua phương tiện được phê duyệt.
- `-s 160` giới hạn snaplen, **có thể không đủ cho traffic encapsulated**, nhưng giảm dữ liệu nhạy cảm. Không tăng lên `-s 0` để thu payload đầy đủ trên production nếu chưa có chính sách.
- BPF filter `host IP and tcp port 443` thường bắt **cả hai chiều TCP** cho IP/port ấy, nhưng chỉ khi actual IP/port không bị NAT/sidecar thay trước capture point. Không thể dùng filter này để thấy inner flow trong VXLAN nếu điểm capture chỉ thấy outer header.
- Khi dừng tcpdump, ghi ba counters nếu có; `packets dropped by kernel: 0` không chứng minh mirror/NIC drops = 0.
- Phải ghi TCP connection epoch, interface/netns, OS/JVM/host role, UTC timestamp/clock quality và filter. Đừng chỉ nộp file không metadata.

### 21.2. Nếu cần cả hai PCAP

~~~text
Capture S (sender):
  S1: gần sender TCP stack / host or TAP
  Flow C→S, cổng/namespace ghi chính xác

Capture R (receiver):
  R1: gần destination receive path / host or TAP
  Cùng connection epoch nhưng NAT/proxy có thể đổi tuple

Required metadata:
  Clock offset ±uncertainty, synchronized window
  Interface and direction, snaplen/drop counters
  Capture filters and whether original/derived
  Actual NAT/mesh/proxy mapping
~~~

Nếu sender-side capture nằm **trước offload**, receiver capture nằm **sau GRO**, không áp `packet count S == packet count R` làm tiêu chí không mất gói. So **unique TCP sequence ranges, ACK/SACK progression** và packet positions/relative time. Với proxy terminate TCP, hai flows không thể so SEQ trực tiếp; phải dùng proxy connection IDs và request/trace logs để ghép causal chain.

## 22. Cách so hai điểm đo có thể bác bỏ giả thuyết

### 22.1. Ma trận dự đoán

| Sender capture | Receiver capture | ACK/SACK | Kết luận hẹp có thể đưa ra |
| --- | --- | --- | --- |
| Original X + retrans X | Không original X, có retrans X | Gap/SACK rồi ACK advance | **Phù hợp data loss/delay trước R** nếu captures đủ coverage và clock/tuple đúng |
| Original X + retrans X | Original X + retrans X | ACK advance trước retrans; có thể DSACK | **Spurious/ACK-side issue** là giả thuyết mạnh |
| Thiếu X | X xuất hiện | ACK advance bình thường | **Sender capture gap/offload/filter** có khả năng |
| X xuất hiện | Thiếu X | Receiver không ACK đủ range | **Network loss hoặc receiver capture gap**, chưa phân định |
| SPAN ghi X hai lần cùng headers | Host sender+receiver mỗi nơi thấy X một lần | ACK bình thường | **Duplicate mirror/collector records** phù hợp |
| Host sender ghi một skb lớn | Wire TAP ghi nhiều MSS segments | ACK byte range bình thường | **TSO/GSO segmentation**, không phải retrans |
| Receiver ghi một record lớn | Wire TAP ghi nhiều nhỏ | ACK bình thường | **GRO/LRO coalescing**, không phải packet loss |
| Receiver nhận SEQ cao trước thấp | Sender gửi thấp trước cao | SACK gap rồi ACK advance | **Network reordering** phù hợp nếu clocks/coverage tốt |

Một bảng phù hợp pattern không đủ xác định **vị trí hop**. Cần phân biệt tính chắc chắn:

- `OBSERVED_AT_SOURCE`: đúng records/fields trong file sender.
- `OBSERVED_AT_RECEIVER`: đúng records/fields trong file receiver.
- `CORRELATED`: mapping/clock đủ để đối chiếu cùng flow epoch.
- `SUPPORTED_CAUSE`: có evidence loại một số nguyên nhân khác.
- `UNVERIFIED_HOP`: chưa biết chặng vật lý cụ thể rơi packet.

### 22.2. Điều kiện hai PCAP có thể ghép tin cậy

1. **Cùng TCP session/epoch**: khớp ISN/handshake hoặc 5-tuple/time và socket logging.
2. **Khớp NAT/translation**: IPv4/IPv6, source port, VIP/backend, overlay inner vs outer.
3. **Không có full TCP proxy terminate** giữa hai điểm hoặc đã có bridge mapping; nếu có proxy, sequence spaces khác nhau.
4. **Window và clock quality**: offsets, time uncertainty, capture start/end overlap, timezone.
5. **Capture completeness**: BPF, snaplen đủ TCP header, drop counters, offload context, interface/direction.
6. **Dữ liệu đối chứng**: ACK progression, SACK/DSACK, TCP logs, retransmission counters ở sender nếu có.

### 22.3. Vì sao hai file cùng một flow vẫn có thể khác SEQ?

Một Layer 4 NAT thường **không** thay TCP sequence numbers thông thường, nhưng một TCP proxy/termination gateway sẽ dùng **connection khác và ISN khác**; một thiết bị hỗ trợ TCP sequence number translation hoặc ALG có thể rewrite sequence/ACK. Vì vậy nếu `SEQ=1001` trong client PCAP nhưng không tìm ở backend PCAP, trước tiên kiểm **proxy/NAT/encapsulation** thay vì tuyên bố packet mất.

## 23. Tính toán: phân biệt retransmission bytes, unique bytes và application throughput

Ví dụ sender PCAP theo một chiều:

~~~text
Frame 1: SEQ=1     LEN=1000   [1,1001)
Frame 2: SEQ=1001  LEN=1000   [1001,2001)
Frame 3: SEQ=2001  LEN=1000   [2001,3001)
Frame 4: SEQ=1001  LEN=1000   [1001,2001)  # retrans
Frame 5: SEQ=3001  LEN=500    [3001,3501)
~~~

Tổng `tcp.len` records = `1000+1000+1000+1000+500 = 4500` bytes; unique TCP byte-range coverage = `[1,3501) = 3500` bytes; overlapping repeated range = `1000` bytes. Các con số này **chỉ đúng nếu stream đúng epoch**, không bị offload/coalescing/duplicate mirror và mọi records phản ánh các lần phát. Chúng **không bằng** application goodput hoặc bytes của HTTP payload vì TLS framing/headers, missing records, retransmission và kernel/application boundaries.

### 23.1. Có thể báo chỉ số gì?

| Chỉ số | Định nghĩa gợi ý | Giới hạn cần ghi |
| --- | --- | --- |
| Observed data-bearing records | Số pcap records `tcp.len>0` trong filter | Offloads/capture duplication ảnh hưởng |
| Wireshark-labeled retx records | Records có `tcp.analysis.retransmission` | Heuristic, không bằng actual loss events |
| Overlapped TCP byte ranges | Bytes trong SEQ intervals xuất hiện nhiều lần | Phải xử lý sequence wrap/handshake/resegmentation |
| Estimated TCP retransmitted bytes | Bytes của emissions đã chứng minh là retrans | Capture completeness/offload cần chắc |
| Unique TCP bytes seen | Hợp của các SEQ ranges | Có thể missing ranges/partial snaplen |
| ACKed byte progression | Max cumulative ACK advance theo time | ACK có thể qua proxy, capture missing, delayed ACK |
| Application goodput | Bytes ứng dụng **nhận có ích** / elapsed | Cần app metrics, TLS/HTTP framing, retries |

### 23.2. Tỷ lệ retransmission được diễn giải đúng

Nếu giả định 100% capture đầy đủ trên wire và 1000 data segments original, có 50 retransmissions thật:

~~~text
Original data segments:     1000
Retransmitted segments:       50
All observed transmissions: 1050
Retx share of transmissions = 50 / 1050 ≈ 4.76%

Không thể trực tiếp kết luận:
  packet loss probability = 4.76%
  hoặc 50 original data packets đã mất.
~~~

ACK loss, spurious retransmission, multiple retransmits of same range, data segment sizes khác nhau và capture coverage sẽ làm **retx share ≠ network packet loss probability**. Nếu báo “retransmission ratio”, bắt buộc ghi **numerator/denominator/filters/direction, algorithm/assumptions**.

### 23.3. Ví dụ throughput và capture gap

Nếu receiver ứng dụng nhận 8 MiB trong 10 giây thì application goodput ≈ `8 × 2^20 × 8 / 10 = 6,710,886.4 bit/s ≈ 6.71 Mb/s` (decimal megabit/s). Tổng `frame.len` trên pcap có thể nhiều hơn do Ethernet/IP/TCP/TLS overhead, TCP retransmissions, duplicate mirror records. Nếu file thiếu 5% frames do capture, **không lấy total pcap bytes / 10s làm goodput thật**.

## 24. TCP exceptions cần tách khỏi packet capture artifacts

| Kết quả client/app | Một số TCP/packet evidence | Không được suy |
| --- | --- | --- |
| `ConnectException: Connection refused` | SYN→RST/ACK ở connect attempt | Data retransmissions của một HTTP session đã established |
| `Connect timed out` | SYN retrans, không SYN/ACK đến client | Server đang xử lý HTTP chậm |
| `Read timed out` | TCP established, không nhận response bytes trong deadline | Mọi data packet bị drop; server chưa xử lý |
| `Connection reset` | RST ở một flow đã established | RST luôn từ chính backend, không phải proxy |
| HTTP 504 | Gateway/proxy đã gửi HTTP response | Java connect timeout trực tiếp |
| HTTP/2 `RST_STREAM` | Reset một stream tại L7 | TCP `tcp.flags.reset=1` bắt buộc |
| TLS handshake error | TCP established, TLS alert/reset/cert fail | SYN loss |

**Tính đúng nguyên nhân theo lớp** là mục tiêu module: nếu pcap cho thấy TCP healthy nhưng server xử lý DB chậm, sửa MTU hay tăng firewall allowance không phù hợp. Nếu pcap bị capture loss và app vẫn đạt SLO, việc “tối ưu TCP retransmissions” bằng cách thay kernel tuning có thể tạo outage không cần thiết.

## 25. SYN, FIN, RST, zero window và keepalive: đừng gộp mọi repeated SEQ

### 25.1. SYN retransmission trong TCP handshake

~~~text
09:00:00.000  C:52000 → S:443  SYN SEQ=0
09:00:01.000  C:52000 → S:443  SYN SEQ=0  (retrans)
09:00:03.000  C:52000 → S:443  SYN SEQ=0  (retrans)
09:00:03.020  C reports connect timed out
~~~

Nếu sender host capture thấy nhiều SYN chưa có SYN/ACK, TCP connect chưa hoàn tất ở client. Nguyên nhân có thể là drop SYN, mất SYN/ACK trên return path, DNS chọn IP không reachable, routing/firewall/VPN/CNI hoặc server listener/backlog. **SYN retrans không phải “HTTP data loss”** vì chưa có HTTP connection. Khi server trả `RST/ACK` ngay cho SYN, symptom thường là `Connection refused` chứ không phải SYN blackhole.

### 25.2. FIN retransmissions và socket close

`FIN` tiêu thụ một TCP sequence number và có thể được phát lại nếu ACK của FIN bị mất/chưa tới. Một `FIN` lặp không tương đương “request data đã bị retransmit”. ACK của FIN phản ánh TCP close state, còn `EOF` trong ứng dụng khác `SocketException: Connection reset` do RST. Để phân biệt, xem TCP flags, SEQ/ACK, payload length và trạng thái socket.

### 25.3. Pure ACKs không tiêu thụ sequence space

~~~text
Server sends:
  ACK=1001, LEN=0, SEQ=5001
  ACK=1001, LEN=0, SEQ=5001
  ACK=1001, LEN=0, SEQ=5001

Đây có thể là duplicate ACK signaling, nhưng không phải
3 data retransmissions. tcp.len == 0 trong cả ba records.
~~~

Nếu pcap mirror cùng pure ACK ba lần, số lượng dup ACK trong capture cũng có thể bị phóng đại. Trước khi suy fast retransmit, kiểm đúng **ACK direction, data segments đã nhận và SACK options**.

### 25.4. Zero window/persist không phải packet loss

Receiver có thể công bố **advertised receive window = 0**, khiến sender tạm dừng truyền data và gửi zero-window probes khi cần. Một số probes xuất hiện cùng sequence hoặc kích thước rất nhỏ, gây hiểu nhầm “retransmission”. Kiểm `tcp.analysis.zero_window`/`zero_window_probe`, `tcp.window_size_value`, window scaling (được thương lượng trong handshake) và receiver application read rate. Một JVM server chậm đọc socket do thread pool/GC/DB có thể gây receive-buffer pressure mà không có network packet loss.

### 25.5. TCP keepalive không chứng minh network loss

TCP keepalive có thể gửi probes với SEQ liên quan tới byte trước `SND.NXT`; nếu không thấy ACK trong **capture hướng một chiều**, có thể là BPF/mirror thiếu return traffic. Không coi repeated keepalive/probe frames như retransmissions của payload. Với VPN/NAT/LB idle timeouts, cần phân biệt **keepalive**, **HTTP/2 PING**, **application heartbeat** và transport ACK.

### 25.6. Phân mảnh IP và tunneling

IP fragmentation, overlay encapsulation và MTU/MSS có thể khiến capture nhìn không đầy đủ TCP header ở **fragment thứ hai trở đi**, hoặc chỉ có outer IP trong tunnel. Thiếu TCP data field ở một fragment **không phải thiếu TCP segment**. Khi phân tích IPv4 fragments, đối chiếu `ip.flags.mf`, fragment offset, reassembly status; IPv6 fragmentation dùng extension header, nhưng IPv6 routers **không tự fragment transit packets**. Không sửa MTU/MSS nếu chưa chứng minh PMTUD/packet size/loss mechanism.

## 26. Khi TLS/HTTP2/QUIC xuất hiện trong cùng bản bắt

### 26.1. TCP retrans vẫn nhìn thấy dù TLS payload mã hóa

TLS trên TCP không che TCP `SEQ/ACK/len`; không cần giải mã `HTTPS` để xác định byte ranges phát lại. Tuy nhiên **TLS record boundaries không đồng nghĩa TCP segment boundaries**: một TLS record có thể trải nhiều TCP segments; một segment có thể chứa nhiều TLS records; TSO/GRO có thể đổi packetization trong capture.

Nếu Wireshark thấy TLS record `Application Data` xuất hiện ở hai TCP packets có overlapping SEQ, đó có thể là TCP retransmission hoặc duplicate capture. **Đừng lấy số TLS Application Data records làm số TCP retransmissions**.

### 26.2. HTTP/2 RST_STREAM khác TCP RST

HTTP/2 có frame `RST_STREAM` để hủy một stream trong một TCP connection vẫn có thể phục vụ các streams khác. TCP `RST` có cờ `tcp.flags.reset=1` và hủy toàn bộ TCP connection. Khi server/proxy logs ghi `stream reset`, hãy kiểm **HTTP/2 frame/error code**, không tự tìm một TCP RST. Một burst `tcp.analysis.retransmission` ở HTTP/2 multiplexed connection có thể tác động nhiều streams ứng dụng nhưng không xác định stream nào gây loss chỉ bằng TCP byte ranges.

### 26.3. QUIC/HTTP/3 chạy UDP — không áp nhãn TCP retransmission

QUIC triển khai reliable delivery/loss detection ở transport **trên UDP** và dùng packet numbers, ACK frames, CRYPTO/STREAM frames, không dùng TCP `SEQ` hay `tcp.analysis.retransmission`. Nếu browser dùng HTTP/3 qua UDP/443, lọc `tcp.port==443` có thể **bỏ toàn bộ traffic chính**. Phải xác định ALPN/protocol, flow UDP/443 và khả năng giải mã QUIC metadata theo chính sách. Không gọi QUIC retransmission là TCP retransmission.

### 26.4. Nên theo TCP hay application request trước?

- Lỗi `ConnectException`: tìm SYN/SYN-ACK/RST, route/DNS target IP.
- Lỗi `Read timed out`: xác định TCP established và response bytes, rồi đối chiếu server/gateway timings; không mặc định loss.
- Lỗi HTTP 504: đã có **HTTP response** từ gateway; tìm upstream request/timeout, không tự quy về TCP connect.
- Lỗi TLS handshake: xem certificate/SNI/mTLS/alerts và TCP abort nếu có; repeated TCP records chỉ là một phần.
- Lỗi application checksum/content: TCP reassembly có thể giúp nhưng không chứng minh byte corruption khi capture checksum offload/truncation đang hoạt động.

## 27. Mười hai tình huống thực địa có chẩn đoán mẫu

### Tình huống A — Wireshark báo retransmit, receiver không thiếu data

**Triệu chứng:** Sender capture thấy `SEQ=1001,LEN=1000` hai lần cách 220 ms, Wireshark gắn `TCP Retransmission`. Ứng dụng receiver đã ghi success.

**Bằng chứng:** Receiver PCAP xác minh original segment đến ở 20 ms, sau đó thấy bản duplicate ở 240 ms; ACK do receiver tạo ở 21 ms không có mặt trong sender-side capture. DSACK nếu có thể giúp củng cố.

**Kết luận:** Có bằng chứng sender thực sự phát lại **spurious retransmission** (original data không mất ở receiver). **ACK path loss hoặc sender capture gap** còn phải phân định; không gọi là data-path packet loss chỉ vì label.

### Tình huống B — Sender PCAP thiếu một segment, ACK nhảy qua

**Triệu chứng:** Sender PCAP có `SEQ=1` rồi `SEQ=2001`, Wireshark báo `Previous segment not captured`; ngay sau đó thấy ACK=3001.

**Bằng chứng:** Receiver PCAP đầy đủ chứa `SEQ=1001,LEN=1000` và các segments khác; application goodput bình thường. Sender capture stats ghi kernel capture drop tăng trong window.

**Kết luận:** **Sender capture loss** phù hợp rất mạnh; không có evidence data range ấy mất trên network. Root cause của capture loss có thể buffer/CPU/filtered hook, cần thu driver stats trước khi quy chính xác.

### Tình huống C — Mirror SPAN 1G thu lưu lượng cần 1.8G

**Triệu chứng:** PCAP từ SPAN có TCP holes ở hàng trăm flows vào cùng thời điểm throughput cao, nhưng application SLO ổn và host receiver PCAP đầy đủ.

**Bằng chứng:** Mirror port oversubscribed; switch mirror drops và collector interface counters tăng, trong khi receiver TCP ACK progression bình thường.

**Kết luận:** **Monitoring/SPAN loss**, không có căn cứ nói production forwarding path làm mất lượng packet tương đương. Cần giảm scope capture/broker capacity theo approval, không sửa firewall hoặc TCP retry timers.

### Tình huống D — Hai records giống hệt nhau cách 4 microseconds

**Triệu chứng:** Wireshark có hai `SEQ=4001,LEN=1460` liên tiếp, hai records cùng IP ID và TSval, interface IDs 0 và 1; chưa có ACK giữa chúng.

**Bằng chứng:** Host capture ở `any`/bridge hoặc SPAN cả ingress/egress; wire TAP khác chỉ thấy một transmission. Packet bytes/headers trùng.

**Kết luận:** **Duplicate capture** rất phù hợp. Dedup view có thể dùng để phân tích nhưng giữ raw/filters và không xóa mọi repeated SEQ, vì retrans thật khác phải được bảo toàn.

### Tình huống E — Sender host thấy TCP LEN=64000, wire thấy MSS packets

**Triệu chứng:** Host pcap có một record 64 KB lớn hơn Ethernet MTU; analyst cho rằng jumbo packet gây fragmentation/loss.

**Bằng chứng:** `ethtool -k` cho thấy TSO/GSO enabled; wire TAP thấy TCP segments theo MSS, receiver ACK bytes bình thường.

**Kết luận:** **Segmentation offload**; một skb lớn không có nghĩa wire jumbo frame. Không giảm MTU hoặc tắt TSO production chỉ dựa capture.

### Tình huống F — Checksum “bad” chỉ ở egress host

**Triệu chứng:** Wireshark tô đỏ bad TCP checksum ở outbound; receiver ứng dụng đọc request ổn, network latency bình thường.

**Bằng chứng:** Sender NIC checksum offload enabled; receiver-side/tap capture có checksum hợp lệ, host capture hook trước offload.

**Kết luận:** **Checksum offload artifact**. Nếu receiver thực sự discard packets kèm checksum errors ở wire TAP/NIC counters mới điều tra corruption/driver/path; không coi host status bad là bằng chứng ấy.

### Tình huống G — ACK/SACK gap và receiver thiếu original

**Triệu chứng:** Sender gửi P1, P2, P3; receiver nhận P1, P3, ACK lặp với SACK P3, rồi nhận P2 retransmitted.

**Bằng chứng:** Sender-side wire capture có P2 original, receiver-side capture **không có original**, receiver SACK gap và counters/capture completeness đạt yêu cầu; retrans P2 mới làm ACK tiến lên.

**Kết luận:** **Data loss hoặc delay lớn trước receiver** có bằng chứng mạnh trong window này, nhưng hop cụ thể chưa rõ. Thu capture tại hai phía firewall/VPN/switch theo quyền và kiểm drop counters.

### Tình huống H — Network reordering chứ không phải loss

**Triệu chứng:** Receiver thấy P3 trước P2, gửi ACK lặp/SACK rồi P2 đến rất nhanh; ACK cumulative tiến lên mà sender chưa retransmit.

**Bằng chứng:** Sender phát P2 trước P3, receiver ACK trước/sau phù hợp; không có overlapping sender wire emission.

**Kết luận:** **Reordering trên đường** phù hợp, không phải TCP retransmission. Nếu cũng có captured-order artifact, cần xem timestamps/capture backend để bảo đảm thứ tự receiver thật.

### Tình huống I — Bad pcapng merge làm frame time đi ngược

**Triệu chứng:** TShark/Wireshark hiển thị out-of-order và rất nhiều “retrans” sau khi gộp hai files, có packets timestamps giảm 500 ms.

**Bằng chứng:** Hai nguồn capture clock lệch ~500 ms và có cùng packet được thấy ở hai interfaces; merge không hiệu chỉnh UTC offsets.

**Kết luận:** **Capture merge/time-order artifact**. Giữ raw hai nguồn, hiệu chỉnh clock, dedup có kiểm soát; không lấy sequence labels trên merged file làm bằng chứng network loss.

### Tình huống J — Timeout HTTP không có TCP retransmission

**Triệu chứng:** Java `SocketTimeoutException: Read timed out` sau 3 giây, TCP không có retrans gắn nhãn.

**Bằng chứng:** TCP/TLS established, request đã đến backend; server trace cho thấy DB pool chờ 4 giây, response gửi sau client deadline.

**Kết luận:** **Backend/application latency**, không có evidence network packet loss. Không “tăng MTU” vì pcap TCP không báo retrans và cũng không chỉ “tăng read timeout” không điều tra DB.

### Tình huống K — Large HTTPS upload qua VPN hay retrans/timeout

**Triệu chứng:** TLS handshake và GET nhỏ PASS, upload lớn qua IPsec tunnel có TCP retrans và read timeout. SYN MSS=1460 dù tunnel thêm overhead; ICMP PMTUD/Packet Too Big bị policy chặn.

**Bằng chứng:** Large packets/tunnel overhead và retransmissions tương quan; ICMPv6 PTB/IPv4 Fragmentation Needed bị drop; small vs large path control khác nhau, capture có nhiều điểm với đủ completeness.

**Kết luận:** **PMTUD black hole/MTU mismatch** là giả thuyết được hỗ trợ mạnh. Trước khi sửa MSS/MTU/ICMP firewall, phải xác minh actual encapsulation, IPv4/IPv6 và path, có approval/change rollback; không điều chỉnh theo một giá trị mẫu.

### Tình huống L — NIC RX drops gây data loss thực, capture cũng thiếu

**Triệu chứng:** Receiver NIC `rx_missed_errors`/driver-specific drops tăng khi packet rate cao; sender records original và retrans; receiver CPU/IRQ saturation.

**Bằng chứng:** Hardware/driver counters tăng đúng window, ACK/SACK gap từ receiver, downstream app throughput giảm; capture hook phía receiver **không thấy** original vì packet bị discard trước capture.

**Kết luận:** Có thể là **packet loss tại receiving host/NIC** chứ không phải SPAN-only capture drop; cần driver/NIC queue, IRQ, RPS/RSS, ring/saturation telemetry và owner. Nhưng counter name/semantics phụ thuộc driver; chứng minh **flow đang xét** bị ảnh hưởng cần correlation, không dùng một counter toàn NIC làm proof từng packet.

## 28. Cây quyết định: gói bị truyền lại hay bị thiếu trong capture?

~~~mermaid
flowchart TD
  A["PCAP có nhãn retransmission / sequence gap"] --> B["Khoanh đúng TCP flow epoch, hướng,<br/>SEQ range, ACK/SACK và timestamp"]
  B --> C{"Raw capture có đầy đủ<br/>interface/filter/clock/drop/offload info?"}
  C -->|"Không"| Q["Mark CAPTURE_LIMITED; thu metadata/điểm đo bổ sung"]
  C -->|"Có"| D{"Cùng byte range thấy nhiều<br/>records ở một capture?"}
  D -->|"Không"| E{"ACK vượt range bị thiếu<br/>hoặc receiver PCAP có range ấy?"}
  E -->|"Có"| F["Nghi capture gap/offload/record ordering"]
  E -->|"Không/Chưa biết"| G["Không đủ chứng cứ: missing range<br/>có thể loss, filter hoặc reorder"]
  D -->|"Có"| H{"Records gần giống hệt,<br/>time rất sát, multi-interface/SPAN?"}
  H -->|"Có"| I["Nghi duplicate capture; kiểm tap/host và interface IDs"]
  H -->|"Không"| J{"Có evidence two distinct<br/>sender transmissions?"}
  J -->|"Không"| K["Label heuristic; cần sender/receiver/tap hoặc ACK/SACK"]
  J -->|"Có"| L{"Receiver đã nhận original<br/>trước retrans?"}
  L -->|"Có"| M["True retrans, có thể SPURIOUS;<br/>kiểm ACK loss/delay/DSACK"]
  L -->|"Không, receiver gap được chứng minh"| N["Data loss/delay trước receiver<br/>khả dĩ; chưa định vị hop"]
  L -->|"Không có receiver evidence"| O["True retrans observed;<br/>cause of first send UNKNOWN"]
  F --> P["Bổ sung counter/ACK/2nd vantage"]
  G --> P
  I --> P
  K --> P
  M --> P
  N --> P
  O --> P
  P --> R["Kết luận với confidence và limits;<br/>không sửa cấu hình theo nhãn"]
~~~

### 28.1. Bộ quy tắc GO/HOLD trong điều tra

| Trạng thái | Đủ để làm gì? | Chưa đủ để làm gì? |
| --- | --- | --- |
| **Observed label only** | Ghi một anomaly cần kiểm | Khẳng định packet loss rate/hop |
| **Two SEQ ranges overlap** | Nghi data retrans/capture duplicate | Kết luận hai wire emissions |
| **Sender true retrans observed** | Xác định sender đã phát lại | Chỉ ra original data mất |
| **Receiver SACK gap** | Chứng minh receiver có lỗ ở thời điểm ACK | Khẳng định original đã bị drop, không chỉ reorder |
| **Receiver original + later retrans** | Hỗ trợ spurious retransmission | Khẳng định vì ACK loss nếu thiếu sender ACK evidence |
| **Sender+receiver matched captures, good coverage** | Phân định nhiều giả thuyết theo range/window | Định vị từng hop chưa có điểm đo giữa |
| **Mirror drop counters + hosts healthy** | Chẩn đoán capture/mirror quality | Sửa TCP stack/route production |

**Nguyên tắc sửa lỗi:** nếu chỉ chứng minh collector drop packets thì sửa **pipeline quan sát** chứ không chỉnh TCP retransmission settings. Nếu chứng minh TCP data loss/ACK loss trên đường, tiếp tục khoanh vùng bằng capture/counters/flow logs; một vấn đề ở DNS/TLS/HTTP có thể vẫn là nguyên nhân chính của application timeout, cần so toàn request.

## 29. Bài lab giấy: tám traces với SEQ/ACK đã cho và lời giải

Các trace dưới đây là **mô phỏng** với relative TCP SEQ/ACK. Không có file PCAP đính kèm; chúng là tập records để luyện cách diễn giải. Ghi rõ assumption cho mỗi trace thay vì suy luận từ nhãn đơn độc.

### Lab 1 — ACK lặp, rồi retransmission

~~~text
Client→Server              Server→Client
t=0.00  SEQ=1 LEN=1000
t=0.01  SEQ=1001 LEN=1000
t=0.02  SEQ=2001 LEN=1000
                              t=0.03  ACK=1001 SACK=[2001,3001)
                              t=0.04  ACK=1001 SACK=[2001,3001)
t=0.05  SEQ=1001 LEN=1000
                              t=0.06  ACK=3001
~~~

**Câu hỏi:** (a) Lỗ ở thời điểm t=0.03 là range nào? (b) Bản gửi t=0.05 là gì? (c) Có thể khẳng định network packet loss không?

**Lời giải:** (a) `[1001,2001)`; receiver đã có `[2001,3001)` và đang chờ từ 1001. (b) `SEQ=1001,LEN=1000` lặp lại cùng byte range, **phù hợp true TCP retransmission**, cần xác minh không phải duplicate capture. (c) Nếu chỉ có một phía và không biết receiver capture, **chưa chắc** original bị drop, có thể reorder. Nếu receiver thật không nhận original trước t=0.05 và captures đáng tin, loss/delay trước receiver được hỗ trợ mạnh.

### Lab 2 — Cumulative ACK nhảy qua một range file không có

~~~text
Sender PCAP:
  #10  C→S SEQ=1     LEN=1000
  #11  C→S SEQ=2001  LEN=1000  [Previous segment not captured]
  #12  S→C ACK=3001

Receiver capture:
  #a   C→S SEQ=1     LEN=1000
  #b   C→S SEQ=1001  LEN=1000
  #c   C→S SEQ=2001  LEN=1000
~~~

**Câu hỏi:** Có bằng chứng receiver thiếu data `[1001,2001)` không?

**Lời giải:** Không; receiver **đã thấy** range đó và ACK=3001 phù hợp. Sender capture bị thiếu record hoặc packetization khác do offloads/filter. Với sender capture drop counter tăng, **capture gap** là kết luận mạnh. Một label `previous_segment_not_captured` không phải loss trên đường.

### Lab 3 — Hai records giống nhau ở multi-interface capture

~~~text
Record   Interface  Time            SEQ   LEN   IPv4 ID   TSval
  51        0        2.000001        5001  1000   7810      30140
  52        1        2.000004        5001  1000   7810      30140

Sender-side TAP xác minh chỉ có một wire emission.
~~~

**Câu hỏi:** Đây là retransmission thật hay duplicate capture?

**Lời giải:** Với TAP có coverage tốt thấy **một** emission, multi-interface records gần như giống hệt nhau cách 3 μs, **duplicate capture** là kết luận phù hợp. Giữ raw; khi thống kê retrans count dùng view đã dedup có kiểm soát, không làm mất retrans thật ở các ranges khác.

### Lab 4 — Offload tạo một record lớn

~~~text
Sender host: SEQ=1001 LEN=6000
Wire TAP:    SEQ=1001 LEN=1460
             SEQ=2461 LEN=1460
             SEQ=3921 LEN=1460
             SEQ=5381 LEN=1460
             SEQ=6841 LEN=160
Receiver ACK=7001
~~~

**Câu hỏi:** Có packet loss? Vì sao host record vượt MSS?

**Lời giải:** Byte range `[1001,7001)` được chia thành 5 wire segments, receiver ACK=7001 phù hợp nhận liên tiếp. Không có bằng chứng loss. Một skb lớn trước TSO/GSO có thể tạo host record `tcp.len=6000`. **Không suy network gửi jumbo frame** nếu wire capture hiển thị segmentation đúng.

### Lab 5 — Spurious retransmission do original đã đến

~~~text
Sender capture:
  C→S SEQ=1001 LEN=1000 at t=0.000
  C→S SEQ=1001 LEN=1000 at t=0.250

Receiver capture:
  Original arrives t=0.020
  Duplicate arrives t=0.270
  Receiver ACK=2001 generated at t=0.021
~~~

**Câu hỏi:** (a) Data gốc có bị mất ở receiver không? (b) Có true retransmission không? (c) Có chứng minh ACK bị mất?

**Lời giải:** (a) Không, receiver thấy original. (b) Có nếu đã xác định sender thực phát hai lần, bản thứ hai là **spurious về mặt data delivery**. (c) Không, ACK có thể bị drop/delay hoặc sender capture thiếu ACK, thậm chí retrans do heuristic timer; cần evidence ở đường ACK/sender state.

### Lab 6 — Sender ghi lại nhưng receiver chỉ thấy một lần

~~~text
Wire TAP near sender:
  t=0.000  C→S SEQ=1 LEN=1000
  t=0.300  C→S SEQ=1 LEN=1000 (second transmission)

Receiver capture:
  t=0.320  C→S SEQ=1 LEN=1000 (one observed copy)
  t=0.322  S→C ACK=1001
~~~

**Câu hỏi:** Có đủ khẳng định original bị mất trên network?

**Lời giải:** Có **bằng chứng mạnh** original không đến receiver capture trong cửa sổ được đo **nếu** receiver capture đủ coverage/không offload/filter/drop và đồng hồ đã hiệu chỉnh. Tuy nhiên cũng có thể original đến nhưng receiver capture bị mất record. Cần counters/second receiver point để tăng confidence; chưa định vị hop.

### Lab 7 — Mất ACK khiến sender phát lại

~~~text
Receiver:
  t=0.100 original [1001,2001) arrives, ACK=2001 sent.
  t=0.400 retrans [1001,2001) arrives, DSACK may appear.

Sender:
  t=0.080 original sent.
  no ACK observed by sender by deadline.
  t=0.380 retrans same bytes.

Network tap near receiver sees ACK depart receiver,
tap near sender does not see that ACK arriving.
~~~

**Câu hỏi:** Loss ở chiều data hay ACK? Có cần chứng minh capture integrity?

**Lời giải:** Original data đã đến receiver. Dữ kiện tương quan hai TAP hỗ trợ **ACK path loss/delay**, không phải data loss. Phải xác minh hai TAP cùng ACK packet/connection identity, time, drops/filter; nếu chỉ có hai PCAP không xác minh completeness, ghi hạn chế.

### Lab 8 — Reordering không có retrans

~~~text
Sender emits:
  t=0.00 P1: SEQ=1    LEN=1000
  t=0.01 P2: SEQ=1001 LEN=1000
  t=0.02 P3: SEQ=2001 LEN=1000

Receiver sees:
  t=0.03 P1
  t=0.04 P3  => ACK=1001 SACK [2001,3001)
  t=0.05 P2  => ACK=3001

Sender emits NO copy of P2 after t=0.01.
~~~

**Câu hỏi:** Receiver có thể hiện `Out-Of-Order` và `Dup ACK` không? Đây có phải retransmission?

**Lời giải:** Có, vì P3 đến trước P2 và ACK không tiến lên cho đến khi lỗ được lấp. **Không có true retransmission** vì sender không phát lại P2. Nếu chỉ có receiver capture, vẫn cần loại khả năng capture records bị reorder; sender emission order là chứng cứ bổ sung.

### 29.1. Chấm bài lab theo tiêu chí nào?

Một lời giải đầy đủ nên có bốn phần:

1. **Dữ kiện nhìn thấy:** SEQ ranges, ACK/SACK, timestamps, location, frame/capture completeness.
2. **Kết luận được phép:** true retrans, gap, capture duplicate, reorder hoặc unknown — có confidence.
3. **Điều chưa thể biết:** network hop, ACK loss vs capture loss, offload/policy hoặc application impact.
4. **Phép đo tiếp theo ít tác động:** second-vantage PCAP đã được phép, drop counters, source TCP telemetry, server logs/request ID.

Điểm mục tiêu là **giảm kết luận quá mức**, không phải luôn trả lời “network lỗi” hoặc luôn trả lời “Wireshark sai”.

## 30. Câu hỏi tự kiểm tra có đáp án: 32 tình huống ngắn

### 30.1. SEQ, ACK và TCP retransmission

**Câu 1.** Segment `SEQ=3001, tcp.len=1460` chứa byte range nào? Next SEQ?

*Đáp án:* `[3001,4461)`, tức bytes 3001..4460; next SEQ=4461. Không cộng 1 vì đây là data payload không có SYN/FIN.

**Câu 2.** Client đã gửi `SEQ=1001,LEN=1000`, server trả `ACK=2001`. Có chứng minh ứng dụng đã ghi dữ liệu xuống database?

*Đáp án:* Không. ACK xác nhận **TCP receiver nhận liên tiếp** đến byte 2000, không đảm bảo application đọc, xử lý hoặc commit.

**Câu 3.** Wireshark hiển thị cùng `SEQ=1001` ở hai pure ACK `tcp.len=0`. Có được đếm là hai data retransmissions không?

*Đáp án:* Không. Pure ACK không mang payload/không tiêu thụ SEQ; xét duplicate ACK/flow control, capture duplicate và flags.

**Câu 4.** Khi SYN có `SEQ=0,LEN=0`, vì sao peer ACK=1?

*Đáp án:* TCP `SYN` tiêu thụ một sequence number dù không có application payload. `FIN` cũng tiêu thụ 1; pure ACK thì không.

**Câu 5.** Receiver gửi `ACK=1001,SACK=[2001,3001)`. Đoạn nào đang thiếu để ACK tiến lên?

*Đáp án:* Range `[1001,2001)`. Receiver đã có bytes 2001..3000 nhưng chưa có data liên tiếp qua gap; data có thể mất hoặc đến trễ.

**Câu 6.** Có hai data records `SEQ=1001,LEN=1000` cách nhau 200 ms trong sender host PCAP. Có thể khẳng định cả hai lên wire?

*Đáp án:* Chưa chắc; host capture hook trước NIC/offload, có thể duplicate capture. Cần TAP/receiver/ACK evidence và interface metadata. Nếu có proof distinct emissions, đó là true retransmission, không nhất thiết data loss.

**Câu 7.** Receiver thấy original rồi duplicate sau đó, có thể gọi retransmission là spurious không?

*Đáp án:* Có nếu xác nhận sender đã phát lại thật và original đã đến trước retrans; **spurious về nhu cầu khôi phục data**. Nguyên nhân ACK loss, timer hoặc reordering còn cần evidence.

**Câu 8.** SYN retransmissions liên tiếp và không SYN/ACK trong sender PCAP có chứng minh HTTP server xử lý quá lâu?

*Đáp án:* Không. TCP handshake chưa established. Kiểm DNS chosen IP, route, firewall DROP/return path, listener, capture completeness; chưa tới HTTP layer.

### 30.2. Lỗi capture và offload

**Câu 9.** Wireshark ghi `Previous segment not captured`. Có đúng nếu nói “switch đã drop gói”?

*Đáp án:* Không. Đó là gap trong **capture/analysis state**; network loss, capture loss, filter hoặc reordering đều có thể tạo dấu hiệu.

**Câu 10.** `tcpdump` báo `packets dropped by kernel: 0`. Có kết luận pcap hoàn chỉnh không?

*Đáp án:* Không. Drops NIC/driver/mirror, capture filter, user-space gaps, offload hoặc hook khác vẫn có thể xảy ra. Ghi counter semantics theo OS/tool.

**Câu 11.** Receiver NIC counter `rx_missed_errors` tăng trong lúc TCP ACK/SACK gap. Đây chỉ là loss của capture?

*Đáp án:* Không nhất thiết. NIC có thể đã bỏ packet **trước capture hook**, gây data-path loss thật. Cần driver counter meaning, flow correlation, sender/receiver evidence.

**Câu 12.** Hai PCAP records giống byte-for-byte cách 2 μs ở hai interface IDs, có chắc là TCP retransmission?

*Đáp án:* Không. Rất có thể **cùng packet bị ghi hai lần**, nhất là SPAN/veth/bridge. Kiểm wire TAP/port mirroring và time/headers; không xóa raw.

**Câu 13.** TSO enabled và sender capture có `tcp.len=6000` trên MTU 1500. Có thể kết luận IP fragmentation trên wire?

*Đáp án:* Không. Sender host có thể thấy một skb lớn trước TSO; wire NIC chia thành MSS-sized TCP segments, không phải tự động IP fragments.

**Câu 14.** GRO làm receiver pcap có ít records hơn sender. Đây có phải packet loss không?

*Đáp án:* Không tự động. GRO/LRO coalesce received packets; so **TCP byte ranges, ACK progression** và điểm capture thay vì frame counts.

**Câu 15.** Sender host PCAP báo TCP checksum bad, receiver TCP vẫn ACK đúng. Chẩn đoán ưu tiên?

*Đáp án:* Kiểm checksum offload. Egress host capture trước NIC checksum completion có thể cho partial checksum; không suy packet corrupt trên wire.

**Câu 16.** `frame.len=1514`, `frame.cap_len=96` cho thấy điều gì?

*Đáp án:* Packet record bị **snaplen truncate** xuống 96 bytes, không phải network packet chỉ 96 bytes. TCP options/payload có thể thiếu, ảnh hưởng dissector.

### 30.3. Clock, capture points và correlation

**Câu 17.** Hai captures ghép chung pcap nhưng timestamps một nguồn chậm 300 ms. Thấy nhiều out-of-order. Có đủ chứng minh network reorder không?

*Đáp án:* Không. Cần clock correction/time uncertainty và xem từng nguồn nguyên bản trước khi kết luận. Merge artifact có thể đổi record order.

**Câu 18.** Một SPAN 1Gbps nhận 1.8Gbps traffic cần mirror. Có thể thấy seq gaps trong PCAP dù production không loss?

*Đáp án:* Có. Mirror port bị oversubscribed có thể drop bản sao, không đồng nghĩa switch dataplane bỏ packets production. Kiểm mirror drops và receiver host.

**Câu 19.** Receiver file không thấy `SEQ=1001` còn sender file có. Có chắc packet rơi trên mạng?

*Đáp án:* Không nếu không biết receiver drops/filter/offloads/interface/clock. Khi receiver capture đủ coverage và SACK/ACK gap phù hợp, network loss/delay được hỗ trợ mạnh hơn.

**Câu 20.** So hai PCAP qua một HTTP CONNECT proxy, tại sao TCP SEQ client không bằng TCP SEQ backend?

*Đáp án:* Proxy terminate TCP và tạo **connection/ISN riêng** tới backend; dùng proxy request/connection IDs, trace correlation, không ép so SEQ cross-hop.

**Câu 21.** NAT đổi source IP/port. Có phải IP:port khác nghĩa hai pcap không thể so?

*Đáp án:* Chưa chắc. Với L3/L4 NAT có mapping, có thể correlate cùng TCP flow, thường sequence range giữ nguyên. Cần NAT translation evidence; tránh dùng chỉ time hoặc IP suffix.

**Câu 22.** Wireshark `tcp.stream=12` ở sender PCAP có chắc là `tcp.stream=12` ở receiver PCAP không?

*Đáp án:* Không. `tcp.stream` được đánh số riêng **theo file/capture**, không có định danh toàn cục. Dùng tuple/time/ISN và mapping.

**Câu 23.** Wireshark `frame.time_delta_displayed` lớn sau khi lọc `tcp.analysis.retransmission`. Có chứng minh RTO bằng delta đó?

*Đáp án:* Không. Delta displayed bỏ qua hidden packets, có thể so hai flows khác nhau; cần exact same flow, original vs retrans events, capture timestamp quality và sender timer evidence.

**Câu 24.** Receiver có `ACK=3001` nhưng sender PCAP thiếu record `[1001,2001)`. Điều gì không hợp lý nếu viết “receiver mất 1000 bytes”?

*Đáp án:* Cumulative ACK=3001 cho biết receiver đã nhận bytes liên tiếp trước 3001 (giả định ACK đáng tin từ đúng peer), nên thiếu record ở **capture của sender** không chứng minh receiver loss.

### 30.4. App, security và kết luận

**Câu 25.** Client `Read timed out`, backend logs cho thấy DB pool wait 4s, TCP connect/TLS PASS. Có nên tăng TCP retransmission timeout?

*Đáp án:* Không có cơ sở. Backend latency vượt read deadline, không chứng minh network loss. Xem SLO/DB pool/queue và idempotent retry policy.

**Câu 26.** HTTP/2 `RST_STREAM` là TCP RST phải không?

*Đáp án:* Không. HTTP/2 stream frame ở lớp application trên TCP, không phải `tcp.flags.reset==1`. Cần đọc stream errors, proxy logs và TCP status riêng.

**Câu 27.** HTTP/3 QUIC qua UDP/443 có thể tìm bằng `tcp.analysis.retransmission` không?

*Đáp án:* Không. QUIC dùng packet number/ACK/loss recovery riêng trên UDP; phải xác định protocol và dùng QUIC dissector/telemetry.

**Câu 28.** Wireshark báo 50 retrans trong 1050 TCP segments. Có được kết luận network loss 4,76% không?

*Đáp án:* Không. `50/1050≈4,76%` chỉ là **share các records được coi retransmissions theo định nghĩa đang dùng**; spurious retx, duplicates, ACK-only, offload và missing packets làm nó khác physical packet loss.

**Câu 29.** Vì sao không nên tắt GRO/TSO trên production để “pcap đẹp hơn”?

*Đáp án:* Đó là thay đổi performance/CPU/offload path có thể ảnh hưởng throughput/latency và blast radius; cần approval, baseline, rollback. Ưu tiên wire/tap hoặc giải thích offload metadata trong báo cáo.

**Câu 30.** Chỉ có PCAP từ một nguồn và không có drop counters, nên ghi confidence nào?

*Đáp án:* Có thể ghi `OBSERVED_IN_CAPTURE` đối với fields/nhãn đã thấy; về network loss chỉ `PLAUSIBLE/UNVERIFIED`. Nêu thiếu receiver capture/clock/filter/offload và next test an toàn.

**Câu 31.** Với spurious retransmission, DSACK có thể xuất hiện không? Có bắt buộc?

*Đáp án:* Có thể, nếu SACK/DSACK supported và receiver báo duplicate range. Không bắt buộc vì negotiation/implementation/capture/ACK path; không có DSACK không loại trừ spurious.

**Câu 32.** Reviewer nhận một PCAP cùng kết luận “switch làm mất 20% packets” nhưng không có capture point, filter, packet counts, time window. Nên làm gì?

*Đáp án:* Yêu cầu evidence registry/hash, 5-tuple, original/retrans SEQ ranges, source/receiver/tap, capture drops and clocks, formula numerator/denominator và counter-evidence. Chưa đủ để chấp nhận “switch làm mất 20%”; không sửa switch theo cáo buộc đó.

## 31. Runbook 20 bước: từ file PCAP đến kết luận nguyên nhân

### Pha A — Chốt triệu chứng và chất lượng chứng cứ

1. **Ghi case và symptom:** incident ID, request/trace ID, app/process, client/server role, source/destination IP:port, protocol, UTC window, `Connect timed out`/`Read timed out`/HTTP status/retry count.
2. **Xác định câu hỏi cụ thể:** “sender đã thực retransmission?”, “data original có đến receiver?”, “PCAP missing record?”, “hop nào có thể drop?” — không gộp thành “mạng mất gói”.
3. **Bảo toàn raw PCAP/PCAPNG:** lưu read-only/reference, hash SHA-256, file version và data retention; không overwrite bằng filtered/dedup copy.
4. **Kiểm điểm capture:** sender/receiver/mirror/tap, NIC/virtual interface, Pod netns, SPAN directions, tunnel inner/outer, cloud LB/proxy termination.
5. **Kiểm filter và tính đầy đủ:** original capture BPF, snaplen, full-duplex ACK coverage, packet counts/drops, NIC/driver/mirror/collector counters, timestamp ordering.
6. **Kiểm clock:** UTC, offset/uncertainty, capture backend timestamp source và sync với app/proxy/server logs; ghi nếu không đủ để so arrival times cross-host.

### Pha B — Phân tích từng TCP connection epoch

7. **Khoanh đúng TCP flow:** 5-tuple + start/handshake epoch, IPv4/IPv6, NAT/Proxy mapping và capture stream ID chỉ trong file.
8. **Xác nhận TCP lifecycle:** SYN, SYN/ACK, ACK, TLS/HTTP, FIN/RST; không nhầm SYN retrans với retrans data.
9. **Tạo bảng data ranges:** frame number, time, direction, absolute/relative SEQ, `tcp.len`, end sequence, TCP flags, TSval/IPID, interface ID.
10. **Đối chiếu ACK/SACK/DSACK:** next expected bytes, holes, receiver duplicate evidence, delayed ACK, SACK permitted negotiation và ACK return path.
11. **Liệt kê labels Wireshark:** retransmission/fast/spurious/out-of-order/previous segment not captured, nhưng không dùng label làm kết luận độc lập.
12. **Chọn original và suspected repeated record:** kiểm byte range overlap, timestamps, header fingerprints, source points và nguy cơ duplicate capture.
13. **Loại offload/snaplen artifacts:** TSO/GSO/GRO/LRO, checksum partial, truncated packets, IP fragments và pcap reassembly behavior.
14. **Phân loại sơ bộ:** `TRUE_RETRANSMISSION_OBSERVED`, `POSSIBLE_CAPTURE_DUPLICATE`, `CAPTURE_GAP`, `NETWORK_REORDERING_SUSPECTED` hoặc `UNDETERMINED`, kèm giới hạn rõ.

### Pha C — Khoanh vùng nguyên nhân và giao việc

15. **So điểm đo thứ hai nếu có:** sender TAP/receiver capture, time offset, NAT/connection IDs; so SEQ ranges và ACK progress, không ép frame counts.
16. **Kiểm counters đúng chặng:** mirror oversubscription, NIC RX/TX drops, driver counters, kernel capture drops, TCP retrans/RTO stats, CNI/firewall counters nếu được phép.
17. **Liên kết lỗi ứng dụng:** TCP handshake/read outcome, TLS cert, HTTP status, proxy buffering, backend DB queue; một app timeout không tự là packet loss.
18. **Đặt counter-hypotheses:** ACK loss, reordering, offload, SPAN duplicate/drop, receiver NIC drop, PMTUD, capture clocks và missing packets; nêu phép đo có thể bác bỏ từng giả thuyết.
19. **Viết kết luận có chứng cứ và confidence:** raw file ID/hash, frame numbers, SEQ ranges, ACK/SACK/time, measurement limits; phân biệt network loss **tại đâu đã chứng minh** và hop chưa biết.
20. **Bàn giao hành động an toàn:** cần thêm capture/counters hay change plan? Nếu đề xuất sửa route/firewall/MTU/NIC/pool, có owner, approval, baseline, rollback, positive + negative tests; không tự thay cấu hình từ một label.

### 31.1. Bảng quyết định thao tác kế tiếp

| Kết quả vừa quan sát | Bước có giá trị phân định cao | Tránh làm |
| --- | --- | --- |
| Sender `Previous segment not captured` nhưng receiver ACK vượt gap | Kiểm sender kernel/NIC capture drops, offloads, sender filter | Kết luận switch làm mất gói |
| Original+retrans ở sender, receiver thấy original | Kiểm ACK path, DSACK, RTO/fast logic, capture integrity | Tăng TCP retrans count = data loss |
| Sender phát original, receiver thiếu, SACK gap | Thu multi-vantage/counters để khoanh đoạn đường | Quy chính xác hop không có evidence |
| SPAN duplicate IDs/headers | Kiểm mirror directions/veth, derived dedup có log | Xóa raw duplicates |
| Host packet > MSS | Kiểm TSO/GSO/GRO, wire TAP, seq ranges | Kết luận jumbo packet trên đường |
| Bad checksum chỉ outbound host | Kiểm checksum offload, receiver-side capture | Disable checksum validation production |
| App read timeout, TCP healthy | Ghép request ID/proxy/server/DB timings | Sửa MTU/RTO trước khi biết lớp lỗi |
| HTTP/3 QUIC traffic | Chuyển phân tích UDP/QUIC thay TCP | Tìm `tcp.analysis.retransmission` làm đại diện |

### 31.2. Điều kiện STOP/HOLD khi bằng chứng chưa đủ

~~~text
STOP causal attribution:
  - Capture point hoặc BPF filter không rõ.
  - Dữ liệu chỉ một chiều, không có ACKs.
  - PCAP có packet drops lớn/unknown, clock không tin cậy.
  - Flow đi qua proxy terminate nhưng chưa có mapping.
  - Kết luận yêu cầu wire emission, nhưng chỉ có host pre-TSO capture.

HOLD remediation:
  - Chưa chứng minh gói data mất thật hay chỉ capture gap.
  - Chưa phân biệt ACK loss/reorder/receiver pressure.
  - Không có change approval/rollback/safety tests.

GO re-analysis:
  - Read-only trên raw PCAP đã được phép sử dụng.
  - Cross-check packet ranges, capture stats, sender/receiver logs.
  - Ghi confidence và missing evidence để người khác tiếp tục.
~~~

## 32. Mẫu báo cáo có thể tái kiểm tra cho một nghi vấn TCP retransmission

~~~text
INCIDENT: INC-248
Symptom:
  2026-12-08 09:14-09:17 UTC; Java client GET /ready có
  một số connect/read timeouts từ checkout Pod zone-b.

PCAP EVIDENCE:
  E-014 sender-host capture, sha256=<real digest>
  E-015 receiver-host capture, sha256=<real digest>
  Source identities / exact 5-tuples / NAT mapping: ...
  Interface+netns: sender eth0 / receiver eth0
  Capture filter, snaplen, tool version, dropped counters: ...
  Clock quality / offset / uncertainty: ...

FLOW ANALYZED:
  Connection epoch: SYN/ISN and 5-tuple identified
  Original: E-014 frame 110 SEQ=1001 LEN=1000 at t=...
  Retrans: E-014 frame 141 SEQ=1001 LEN=1000 at t=...
  Receiver original: E-015 frame 83 SEQ=1001 LEN=1000 at t=...
  Receiver duplicate: E-015 frame 99 SEQ=1001 LEN=1000 at t=...
  ACK/SACK: E-015 frame 84 ACK=2001, DSACK? ...

OBSERVATION:
  Sender-side records and receiver-side correlated records show
  repeated data byte range [1001,2001).
  Receiver observed original before later copy.

INFERENCE:
  Retransmission likely spurious for data delivery.
  Initial data packet was not lost before receiver capture point.
  ACK path loss/delay or sender capture gaps remain hypotheses.

NOT PROVEN:
  Which hop lost/delayed ACK, if any.
  Whether all flows/time windows have same pattern.
  Whether application timeout was caused by this retransmission.

NEXT SAFE TEST:
  Read-only ACK-direction capture/counters at sender and gateway;
  correlate Java request ID + proxy/backend response times.

MITIGATION POLICY:
  No RTO/MSS/firewall tuning until root cause supported,
  owner/approval/rollback and security negative tests ready.
~~~

**Định nghĩa độ chắc chắn:** `OBSERVED` cho đúng packet records tại điểm capture, `CORRELATED` khi hai phía trùng session/range/time đủ tốt, `SUPPORTED` cho suy luận có nhiều evidence và ít counter-evidence, `PLAUSIBLE` cho giả thuyết đang chờ kiểm, `UNVERIFIED` khi thiếu data. Cần **diễn đạt scope hẹp** theo flow/time/source, không dùng “tất cả mạng đều tốt/xấu”.

### 32.1. Registry artifact mẫu

| ID | Loại | Nguồn và điểm đo | Trích xuất | Giới hạn |
| --- | --- | --- | --- | --- |
| E-014 | PCAP | Sender Pod netns eth0 | `frame 110/141, tcp.stream=12` | Pre-TSO; kernel drops chưa đo |
| E-015 | PCAP | Receiver NIC eth0 | `frame 83/99, ACK=2001` | GRO; clock ±15ms |
| E-016 | LOG | Java client | `request_id, connect/read elapsed` | JVM DNS cache khác OS |
| E-017 | METRIC | Sender TCP telemetry | retrans/RTO counters | Counters theo host, không per-flow |
| E-018 | NIC | `ethtool -S` | RX queue/drop counts | Driver-specific, window aggregate |
| E-019 | NETWORK | Gateway/flow logs | NAT/firewall decisions | Aggregation/sampling khác PCAP |

Một file `pcapng` có thể chứa metadata nhiều interfaces, nhưng **manifest vẫn phải chỉ rõ interface ID/role** cho các frame được viện dẫn. Hash placeholder trong bài không phải hash hợp lệ; hồ sơ thật phải lưu SHA-256 của raw artifact. Không chứa payload/token/PII trong ticket rộng; dùng restricted vault và bản derived đã redact.

### 32.2. Recipe tái kiểm tra ví dụ

~~~text
Recipe ID: RV-248-03
Inputs:
  raw E-014, E-015; verify SHA-256 and read-only access.
  Wireshark/TShark version documented.

1. In E-014, identify stream by 5-tuple + SYN epoch.
2. Filter tcp.stream == 12; locate frames 110 and 141.
3. Compare absolute SEQ, LEN, flags, TSval, IPID, timestamps.
4. In E-015, identify equivalent connection (not same stream index).
5. Locate original/repeated byte range [1001,2001), compare times
   with clock offset correction and uncertainty.
6. Inspect cumulative ACK/SACK/DSACK and source/server logs.
7. Compare offload/capture drops; no assumption of zero loss.

Expected observation:
  Receiver saw original first; retrans later.

Failure criteria:
  If session mapping, clock, original or repeated record mismatch,
  mark claim UNVERIFIED/REVISED. Do not change raw files to force match.
~~~

## 33. Nghiệm thu một hành động khắc phục sau khi đã xác định nguyên nhân

**Bài này không yêu cầu sửa config**, nhưng kỹ năng đọc pcap chỉ hữu ích khi giúp điều tra đến hành động đúng lớp. Ví dụ:

### 33.1. Nếu nguyên nhân là mirror/capture loss

Hướng xử lý theo owner: tăng monitoring capacity, giảm mirror scope/packet rate, điều chỉnh capture buffer/rotation có giới hạn, chọn TAP hoặc phân vùng thu thập khi được phép. Tiêu chí thành công:

- Mirror/NIC/kernel capture drop counters giảm trong cùng traffic class, không làm mất dữ liệu nhạy cảm.
- Receiver/sender PCAP **khớp byte ranges** hơn theo nguồn và window kiểm soát.
- Không cần thay TCP retransmission timers, application timeouts hoặc firewall để “làm đẹp graph”.
- Thu data có đủ retention/privacy và không ảnh hưởng production SLO.

### 33.2. Nếu nguyên nhân là data-path loss thật

Hướng xử lý **phụ thuộc hop đã khoanh**: congestion/buffer/queue, physical interface errors, faulty transceiver, CNI/VPN policy, PMTUD/MTU, firewall state/counters hoặc return path. Không chốt biện pháp khi chưa xác định layer/hop đủ chắc. Tiêu chí thành công:

- Original segments tới receiver đủ theo path, ACK/SACK gap và sender retrans giảm **trong cùng cohort/traffic**.
- TCP connect/read error rate và application SLO cải thiện, không chỉ Wireshark label count.
- No regression ở unrelated flows/IP family, no security bypass; kiểm negative firewall/TLS tests được phê duyệt.
- Sau rollback (nếu cần), effective state và new/existing connections được xác minh; không ngầm giả sử controller sync = dataplane converged.

### 33.3. Nếu retransmission spurious do ACK loss/reorder

Kiểm return path/ACK behavior, asymmetry, packet reordering, queueing, tunnel, NIC/capture. Không tăng RTO/congestion-control knobs bừa bãi: TCP stack hiện đại có các cơ chế loss detection khác nhau; tuning có thể làm latency/outage xấu hơn. Nếu phải chỉnh, change owner xác định baseline, blast radius, canary, rollback, metrics trước/sau và SLO/negative tests.

### 33.4. Nếu TCP healthy nhưng ứng dụng timeout

Đọc gateway/HTTP status, TLS verification, backend queue/DB pool/GC/thread metrics cùng request ID. Một `SocketTimeoutException: Read timed out` có thể xảy ra khi TCP receive vẫn bình thường nhưng backend không gửi response trong deadline; việc làm đẹp PCAP **không giải quyết** root cause ứng dụng.

## 34. Bảng ngộ nhận: vì sao đọc pcap dễ kết luận sai?

| Ngộ nhận | Vì sao sai hoặc thiếu | Cách nói/đo đúng |
| --- | --- | --- |
| “Wireshark ghi Retransmission = network drop” | Nhãn là heuristic; có thể spurious/duplicate/capture gap | So SEQ ranges, sender/receiver, ACK/SACK, capture metadata |
| “Một retransmission = một packet data gốc bị mất” | ACK loss/reordering/spurious retrans vẫn có thể phát lại | Receiver original presence + ACK path evidence |
| “Previous segment not captured = previous segment lost on wire” | Chỉ là gap trong trạng thái phân tích | Kiểm capture drops/filter/ACK advance |
| “Wireshark retrans count / all frames = physical loss %” | ACK-only, offloads, duplicates và denominator sai | Định nghĩa retransmitted emissions/bytes và limitation |
| “Không thấy packet trong pcap nghĩa nó không xảy ra” | NIC/kernel/mirror/filter/snaplen/clock gaps | Chỉ kết luận trong phạm vi điểm capture đáng tin |
| “Dropped by kernel 0 nghĩa không loss ở đâu” | Chỉ một counter của capture path | Kiểm NIC/driver/SPAN/network path counters |
| “RX dropped trên NIC = drop của flow này” | Counter thường aggregate toàn interface | Correlate source flow/time/queue với packets |
| “Hai records cùng SEQ chắc là retrans” | SPAN/bridge/veth có thể nhân đôi một packet | Fingerprint/interface/time/TAP/ACK |
| “TSval giống nhau chắc duplicate capture” | Retrans nhanh có thể giữ timestamp value | Kết hợp nhiều fields/points/ACK, tránh quy tắc đơn |
| “IPv4 IP ID đổi chắc chắn là retrans” | IPID không luôn ổn định/duy nhất và có middlebox rewrite | Xem connection/ranges/time/packet path |
| “Tất cả segments phải dài đúng MSS” | TSO/GSO/GRO và resegmentation làm record khác wire | So unique bytes, wire/TAP khi cần |
| “Checksum bad ở sender PCAP = wire corrupt” | NIC checksum offload có thể chưa hoàn tất | So receive/tap và offload flags |
| “cap_len 96 nghĩa gói chỉ 96 bytes” | Snaplen cắt record, frame.len có thể lớn hơn | So cap_len/len và filter/headers |
| “ACK=3001 nghĩa app đã xử lý 3000 bytes” | TCP ACK là receive transport state | App logs/operation IDs và backend response |
| “Duplicate ACK chứng minh fast retrans xảy ra” | Có thể reordering hoặc duplicate capture; TCP recovery khác nhau | Kiểm sender retrans, SACK, timer/stack version |
| “SACK gap chắc segment bị drop” | Đo trạng thái lỗ tại một thời điểm, có thể reorder | ACK/SACK progression và receiver capture |
| “DSACK không có nên retrans không thể spurious” | DSACK có thể không negotiated/observed | So original arrival vs retrans tại receiver |
| “Các PCAP có tcp.stream=12 là cùng flow” | Stream index riêng cho từng file | 5-tuple/ISN/time/NAT mapping |
| “Sender-host packet 64 KB là jumbo wire packet” | Offload lớn trước NIC | Wire TAP/TSO/GSO verification |
| “Packet timestamps trong merged PCAP là thứ tự mạng” | Clock skew và reorder trong collector | Phân tích raw từng nguồn/offset/uncertainty |
| “HTTP/2 stream reset là TCP RST” | Hai tầng giao thức khác nhau | HTTP/2 RST_STREAM frame vs TCP flags |
| “HTTP/3 dùng TCP retransmission filter” | QUIC chạy UDP, loss recovery riêng | Dùng QUIC/UDP metadata |
| “Mất packet ở SPAN nghĩa khách hàng cũng mất packet” | SPAN copy path có thể quá tải riêng | Mirror port counters và receiver evidence |
| “Đã biết packet mất thì biết router nào làm mất” | Cần điểm đo trước/sau chặng nghi vấn | Multi-vantage capture + matched counters |
| “Một source capture đủ định vị ACK loss” | Có thể sender capture thiếu ACK | Two-vantage ACK direction + clocks |
| “Không có retrans nghĩa mạng không loss” | Có thể traffic không có data, capture gap, UDP/QUIC hoặc app timeout | Kiểm protocol, capture coverage và app/server metrics |
| “Cứ bật `-s 0`, capture toàn traffic là tốt” | Thu dữ liệu nhạy cảm, I/O/buffer pressure | Scope nhỏ, snaplen đủ mục tiêu, approval/retention |
| “Tắt offload để Wireshark xanh” | Có thể gây regression CPU/throughput/latency | Đọc offload context, thay đổi chỉ khi được duyệt |
| “Đã tìm thấy retrans thì tăng RTO/đổi MSS ngay” | RTO/MSS không chữa capture artifacts/ACK loss mọi lúc | Evidence-led isolation, change/rollback plan |
| “Chỉ cần một biểu đồ đỏ cho postmortem” | Thiếu raw provenance, thời gian, filter, counter-hypothesis | Evidence registry, reproducible recipe và confidence |

### 34.1. Một phát biểu đạt chuẩn và một phát biểu không đạt

**Không đạt:**

> Wireshark tô đỏ 120 packets nên mạng làm mất 120 gói TCP ở firewall. Cần tắt offload và mở firewall để khắc phục.

**Đạt mức có giới hạn:**

> Trên sender-host PCAP `E-014` trong 09:14:20–09:14:30 UTC, Wireshark 4.x gắn nhãn `tcp.analysis.retransmission` cho 120 records thuộc 5 TCP conversations. Với flow `10.20.2.15:52144→10.42.7.12:443`, bản có `SEQ=[1001,2001)` xuất hiện hai lần trong capture. PCAP này thu tại Pod veth trước offload, packet drops phía NIC chưa được báo và chưa có receiver capture; vì vậy có dấu hiệu repeated sequence ranges **trong file** nhưng chưa đủ chứng minh 120 wire retransmissions hoặc một firewall drop. Bước tiếp theo là đối chiếu receiver capture/ACK/SACK cùng connection epoch, kernel/NIC counters và firewall verdict theo flow/time sau khi được phê duyệt.

Sự khác biệt không nằm ở “dùng nhiều từ ngữ dè dặt”, mà ở **mỗi câu chỉ khẳng định điều bằng chứng thực sự chứng minh** và chỉ ra một phép đo có thể bác bỏ giả thuyết.

## 35. Ghi nhớ

**TCP retransmission là việc sender gửi lại một byte range; network packet loss là một nguyên nhân có thể dẫn đến việc ấy; capture loss là việc hệ thống quan sát bỏ sót record; duplicate capture là cùng một emission bị ghi nhiều lần.** Chúng khác nhau về **điểm phát sinh, dấu hiệu và phương án xử lý**. Một bản pcap không có thông tin interface/filter/clock/offload/drop counters có thể bị hiểu sai dù đầy đủ hàng nghìn packet.

Trong mỗi nghi vấn `[TCP Retransmission]`, hãy **xác định TCP connection epoch và hướng → tính SEQ ranges và ACK/SACK/DSACK → đọc TCP flags và time progression → xem nhãn Wireshark với giới hạn heuristic → kiểm capture drops/duplicate SPAN/TSO-GSO-GRO/checksum/snaplen → đối chiếu sender–receiver/TAP và NAT/proxy mapping → ghép logs ứng dụng/HTTP/TLS và counters → viết claim với evidence/confidence/giới hạn**. Nếu chỉ thấy khoảng trống trong file, kết luận đúng có thể là **“PCAP thiếu record”** chứ không phải “switch làm mất gói”.

Chỉ khi đã có **bằng chứng đúng lớp và phạm vi** mới đề xuất sửa: tăng chất lượng pipeline capture cho monitoring artifacts; khoanh hop nếu data loss thật; kiểm ACK return path nếu spurious retransmission; kiểm server/DB nếu TCP khỏe mà ứng dụng timeout. Tránh thay MTU, TCP kernel parameters, firewall hay offload trên production từ một heuristic label. Một hồ sơ có raw digest, frame numbers, SEQ/ACK timeline, counter-evidence và recipe tái kiểm sẽ giúp người trực ca kế tiếp **tự xác minh được kết luận mà không phải tái tạo một sự cố nguy hiểm**.
