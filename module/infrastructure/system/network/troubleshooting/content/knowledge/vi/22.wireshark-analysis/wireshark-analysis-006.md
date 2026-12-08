# Phân biệt zero window do bên nhận với nghẽn hoặc mất gói trên đường

Một ứng dụng tải tệp lớn qua HTTPS bị treo vài chục giây. Wireshark tại máy chủ hiển thị **TCP ZeroWindow** và **ZeroWindowProbe**, nhưng biểu đồ giám sát router cũng ghi nhận TCP retransmissions tăng. Một kỹ sư đề nghị nâng băng thông đường WAN; người khác muốn tăng receive buffer trên máy khách. Cả hai đều đang chọn giải pháp khi chưa biết **cửa sổ của đầu nhận**, **cửa sổ chống nghẽn của đầu gửi** và **gói thực sự mất trên đường** có vai trò gì trong lần lỗi.

Bài thuộc chương **Phân tích Wireshark** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là đọc TCP receive window, TCP window scaling, Zero Window, Window Update, Zero Window Probe, sequence/ACK và những dấu hiệu retransmission; đối chiếu packet capture với socket metrics, log và điểm đo hai đầu để phân biệt **receiver-side flow control**, **sender-side congestion control** và **network packet loss**. Quy trình gắn với DNS, IP, routing, TCP, TLS và HTTP/gRPC, ưu tiên đo đạc thay vì đổi cấu hình theo phỏng đoán.

Tất cả địa chỉ trong bài như **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, hostname **api.example.test**, timestamp và kết quả đều là ví dụ minh họa. Chỉ thu gói, xem log và thử kết nối trên các hệ thống được cấp quyền.

## 1. Ba giới hạn khác nhau có thể khiến TCP ngừng tiến triển

| Cơ chế | Ai hoặc điều gì giới hạn? | Dấu hiệu chính cần tìm | Không được kết luận chỉ từ một dấu hiệu |
| --- | --- | --- | --- |
| **Receive-window flow control** | Bên nhận quảng bá dung lượng còn sẵn qua TCP window | Window Advertisement giảm về 0, Zero Window Probe, Window Update | Nguyên nhân gốc chắc chắn là ứng dụng đọc chậm |
| **Congestion control** | Bên gửi điều chỉnh mức dữ liệu chưa được ACK dựa trên tín hiệu mạng | Throughput giảm, RTT/RTO/SACK/ACK behavior, sender cwnd metrics nếu có | Thấy retransmission nghĩa là đường WAN chắc chắn nghẽn |
| **Packet loss / reordering** | Gói bị mất/đến lệch thứ tự trên đường hoặc bị policy chặn | Thiếu TCP byte ranges tại đầu nhận, SACK holes, retransmission, interface drops | Mọi packet vắng trong một PCAP đều bị mạng làm mất |

**rwnd** (*receive window*) là tín hiệu do **bên nhận** quảng bá nhằm giới hạn dữ liệu chưa được ứng dụng/TCP stack tiêu thụ hoặc chưa được ACK phù hợp. **cwnd** (*congestion window*) là giới hạn **nội bộ bên gửi** do thuật toán congestion control quản lý. Về trực giác, lượng dữ liệu có thể giữ chưa ACK bị ràng buộc bởi cả hai:

\[
\text{Dữ liệu TCP in-flight} \lesssim \min(\text{rwnd},\text{cwnd})
\]

Đây là mô hình khái niệm, không phải phép tính chính xác cho mọi TCP stack: pacing, SACK, receiver autotuning, offload và trạng thái sender còn ảnh hưởng. **TCP packet không chứa một trường quảng bá cwnd cho peer**; Wireshark thụ động không đọc được cwnd chính xác chỉ từ header. Cần TCP stack telemetry của sender nếu muốn xác minh cwnd.

## 2. Ai là “bên nhận” trong một phiên hai chiều?

TCP cho phép gửi dữ liệu **hai chiều độc lập** trên cùng connection. Trong từng chiều, sender là máy phát dữ liệu, receiver là máy nhận dữ liệu ấy.

~~~mermaid
sequenceDiagram
    participant C as Client C
    participant S as Server S
    C->>S: TCP data - yêu cầu upload
    S-->>C: ACK + Window=0 (S không nhận thêm data từ C)
    Note over C,S: C phải tôn trọng giới hạn nhận data của S
    S->>C: TCP data - dữ liệu response nếu có
    Note over C,S: Window=0 của S KHÔNG tự cấm S gửi data chiều S→C
~~~

Khi **server S gửi ACK Window=0 về client C**, **S là bên nhận của chiều C→S** đang thông báo không còn cửa sổ nhận thêm. Không được nói “server không thể gửi response vì server quảng bá zero window”: zero window đó giới hạn **client gửi data tới server**, không trực tiếp hạn chế server gửi chiều ngược.

Ngược lại, khi **client C quảng bá Window=0 về server S**, **client là bên nhận** đang đóng cửa sổ đối với **data S→C**. Một HTTP download có thể treo do client app, proxy hay receive buffer tại client chưa tiêu thụ kịp dữ liệu, trong khi server vẫn sẵn sàng gửi.

| Tác vụ | Bên thường phát phần data lớn | Ai quảng bá Window=0 sẽ trực tiếp chặn chiều data lớn? |
| --- | --- | --- |
| HTTP download | Server → Client | Client |
| HTTP upload | Client → Server | Server |
| gRPC client streaming | Client → Server | Server |
| gRPC server streaming | Server → Client | Client |
| Proxy upload tới backend | Proxy → Backend trong session upstream | Backend, theo TCP session upstream |
| TCP full-duplex | Cả hai chiều | Xác định riêng người gửi Window=0 ở từng chiều |

**Ứng dụng người dùng nói “download chậm” không đủ xác định nơi lỗi.** Có thể HTTP request chưa gửi hết, proxy buffering, backend chưa phát response hoặc cửa sổ client đã đóng. Phải nhận diện đúng chiều qua 5-tuple và byte ranges.

## 3. Trường Window trong TCP header nói điều gì?

TCP header chứa trường **Window Size Value dài 16 bit**. Đây là cửa sổ nhận do bên **phát packet hiện tại** quảng bá cho peer trong hướng truyền dữ liệu ngược lại.

Ví dụ, từ server đến client:

~~~text
203.0.113.80:443 → 192.0.2.10:51520
TCP ACK=10001, Window Size Value=0
~~~

Nếu 203.0.113.80 là server **nhận upload từ client**, cửa sổ 0 có nghĩa server **không quảng bá thêm dung lượng nhận** cho data C→S tại thời điểm gói được tạo. Nó không cho biết:

- Toàn bộ RAM hệ thống đã hết.
- Tất cả socket trên server đều có receive buffer bằng 0.
- Server không thể phát TCP data S→C.
- Kết nối chắc chắn đã chết hoặc packet nào đó đã mất.
- Người dùng phải tăng giới hạn buffer ngay.

**Zero window là biểu hiện của cơ chế flow control hợp lệ.** TCP có thể chậm/tạm dừng mà không có bất kỳ packet loss nào. Nguyên nhân làm receiver không quảng bá chỗ nhận có thể nằm ở app đọc chậm, receive queue tăng, lịch CPU, disk I/O, throttling, proxy backpressure hoặc cấu hình stack.

## 4. Window Scaling: cần thấy SYN và SYN-ACK để đọc đúng giá trị

Giá trị Window Size Value trong header chỉ có tối đa **65.535**. TCP Window Scale option (RFC 7323) cho phép quảng bá cửa sổ lớn hơn bằng một hệ số \(2^s\). Hai đầu thương lượng khả năng scaling trong **SYN và SYN-ACK**, và **mỗi chiều có shift riêng**:

\[
\text{Calculated Receive Window} \approx \text{Window Size Value}\times 2^{s}
\]

Trong đó **s là shift do đầu đang quảng bá cửa sổ đã công bố trong SYN của chính nó**, khi scaling được thương lượng hợp lệ. Ví dụ:

~~~text
Client SYN:       WS=7
Server SYN-ACK:   WS=8

Server ACK: Window Size Value=256
Calculated window do SERVER quảng bá ≈ 256 × 2^8 = 65536 bytes

Client ACK: Window Size Value=512
Calculated window do CLIENT quảng bá ≈ 512 × 2^7 = 65536 bytes
~~~

**Chi tiết quan trọng:**

- Không lấy WS của client áp vào gói do server quảng bá.
- Với **SYN và SYN-ACK**, Window field của chính packet SYN **không được dịch theo scaling** theo quy tắc RFC; scaling áp cho Window field của các segment tiếp theo sau bắt tay.
- Nếu trace bắt giữa phiên, thiếu SYN/SYN-ACK, Wireshark có thể **không xác định chắc window scale**. Cần capture lại handshake hoặc biết stack setting; không tùy tiện giả định 1, 8 hay 256.
- Một Window Size Value=0 vẫn là **0** dù nhân hệ số nào. Tuy nhiên để diễn giải toàn bộ biến động từ 65.535 xuống còn 1.024 hay 0, phải biết scaling.
- Wireshark có thể hiển thị các trường **Window Size Value**, **Calculated Window Size**, **Window Scale** với cách trình bày phụ thuộc phiên bản/preferences.

### Các trường nên xem trong Wireshark

| Thuộc tính | Ví dụ display field | Dùng để làm gì? |
| --- | --- | --- |
| Raw window | tcp.window_size_value | Window field thực, trước scaling |
| Calculated window | tcp.window_size | Giá trị phân tích sau scaling khi xác định được |
| Scaling factor | tcp.window_size_scalefactor | Kiểm tra trình phân tích có biết scale không |
| TCP sequence | tcp.seq và tcp.seq_raw (nếu hỗ trợ) | Ghép byte ranges |
| TCP ACK | tcp.ack và tcp.ack_raw (nếu hỗ trợ) | Xem nhận liên tục tới đâu |
| Payload length | tcp.len | Data bytes của TCP segment |
| Source/destination port | tcp.srcport, tcp.dstport | Định hướng bên phát window |

Tên field và cách hiển thị có thể khác theo bản Wireshark; kiểm tra **Display Filter Expression** và phần TCP details của bản cài thay vì đoán khi field không được nhận diện.

## 5. Zero Window, Window Update và Zero Window Probe

Các sự kiện thường gặp trong một đợt receiver backpressure:

~~~mermaid
sequenceDiagram
    participant C as Sender C
    participant S as Receiver S
    C->>S: DATA seq=1001 len=1000
    S-->>C: ACK=2001, Window=0
    Note over C: Tạm ngừng gửi dữ liệu mới vượt cửa sổ
    C->>S: Zero Window Probe (kiểm tra cửa sổ)
    S-->>C: Zero Window Probe ACK, Window=0
    Note over S: Ứng dụng đọc bớt buffer
    S-->>C: Window Update, Window>0
    C->>S: Gửi tiếp DATA trong cửa sổ được quảng bá
~~~

**Zero Window**: receiver quảng bá Window=0. **Zero Window Probe**: sender của chiều data bị đóng cửa sổ thỉnh thoảng thăm dò để biết cửa sổ đã mở lại chưa, thay vì chờ vô hạn khi một Window Update có thể bị mất. **Zero Window Probe ACK**: đầu nhận phản hồi probe trong ngữ cảnh persist. **Window Update**: receiver quảng bá cửa sổ tăng sau khi có thêm chỗ.

Lưu ý:

- Probe thường rất nhỏ; không nên dựa vào giả định **mọi probe luôn đúng một byte** ở mọi TCP stack hoặc góc nhìn capture.
- Khoảng cách probe có thể tăng theo persist timer; **không đồng nhất** với RTO do mất dữ liệu.
- ACK với Window=0 có thể đến nhiều lần; không có nghĩa nhiều lần độc lập hết RAM.
- Một Window Update có thể bị mất, gây thêm probe dù receiver đã mở cửa sổ.
- Cửa sổ có thể tăng giảm do receiver auto-tuning hoặc workload, không chỉ do read() của ứng dụng theo một tỷ lệ 1:1.

## 6. Display filters Wireshark cần dùng đúng mục đích

Các display filters thường hữu ích:

~~~text
tcp.analysis.zero_window
tcp.analysis.zero_window_probe
tcp.analysis.zero_window_probe_ack
tcp.analysis.window_update
tcp.analysis.window_full
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.analysis.lost_segment
~~~

Ghép với TCP stream khi đã định danh được:

~~~text
tcp.stream == 7 && tcp.analysis.zero_window
tcp.stream == 7 && tcp.analysis.zero_window_probe
tcp.stream == 7 && tcp.analysis.window_update
tcp.stream == 7 && tcp.analysis.retransmission
~~~

**tcp.stream là chỉ số do Wireshark gán trong bản capture đang mở**, không phải TCP field nằm trên dây. Một số stream khác hoặc file tại đầu kia có thể cũng mang stream=7 mà không hề cùng connection. Định danh bằng 5-tuple/NAT mapping và SYN/SEQ/ACK.

**Display filter khác capture filter**: tcp.analysis.zero_window không phải cú pháp hợp lệ để đưa trực tiếp vào tcpdump BPF capture filter. Vì đó là **phân tích sau khi đã thấy ngữ cảnh luồng**, nên hãy bắt gói theo IP/port/protocol rồi lọc bằng Wireshark.

Các flags tcp.analysis do **Wireshark suy luận theo trạng thái và packet đã nhìn thấy**, không phải bit thật trong TCP header. Một capture bắt giữa phiên, thiếu SYN hoặc mất packets có thể làm nhãn sai/khuyết. Cần đọc **raw Window Size Value, TCP options, raw SEQ/ACK và chiều của packet** để kiểm chứng.

## 7. “TCP Window Full” khác “TCP ZeroWindow”

**Window Full** thường là suy luận rằng sender đang có lượng data đã phát nhưng chưa ACK đủ để chạm giới hạn receive window mà Wireshark biết. Nó **không nhất thiết** đồng nghĩa receiver vừa quảng bá Window=0. Một sender có thể tạm dừng gửi thêm vì đã dùng hết cửa sổ còn mở, trong khi receiver sau đó phát ACK và Window Update bình thường.

| Quan sát | Diễn giải | Cần đối chứng |
| --- | --- | --- |
| Receiver phát Window=0 | Receiver quảng bá không nhận thêm data mới cho hướng ngược | Raw window và hướng gói |
| Receiver phát Window nhỏ nhưng >0 | Bên nhận còn ít cửa sổ; có thể đang bị backpressure | Window scale, ACK/data progression |
| Wireshark đánh dấu Window Full | Data in-flight theo nhận định analyzer chạm cửa sổ đã biết | Capture đủ SYN, scaling, retrans, offload |
| Sender không gửi thêm, không có zero window | Có thể bị cwnd/pacing/app throttling hoặc window nhỏ | Sender TCP telemetry và logs |
| Window=0 rồi có Window Update >0 | Receiver mở lại cửa sổ | Data sau update, app read và socket queue |

**Điểm cốt lõi:** Window Full là kết quả đối chiếu **mức dữ liệu sender phát** với một cửa sổ được biết; Zero Window là **quảng bá trực tiếp Window Size Value=0 của receiver** trong packet. Không dùng hai nhãn thay thế cho nhau.

## 8. Congestion window: tại sao không đọc trực tiếp từ PCAP?

Khi mạng nghẽn hoặc mất packet, sender có thể giảm congestion window, thay pacing và điều chỉnh tốc độ phát theo thuật toán TCP đang chạy. Tuy nhiên **cwnd không phải thông tin sender quảng bá cho peer trong TCP header**.

Vì thế:

- Wireshark có thể thấy **throughput, spacing giữa data packets, RTT, duplicate ACK, SACK, retransmission**.
- Các dấu hiệu này **gợi ý** sender gặp congestion/loss nhưng chưa cho biết cwnd chính xác; app-limited hoặc receiver-limited cũng có thể tạo nhịp gửi thưa.
- Để biết cwnd/rto/rtt/retrans theo một socket, cần telemetry của **sender** như Linux ss/TCP_INFO, hoặc metric tương đương của OS.
- Network counters về drops, queue, interface errors và firewall policy giúp xác minh packet có mất trên đường và ở đâu.
- Có thể vừa gặp receiver Window=0 **vừa** bị network loss; phải phân tích theo khoảng thời gian và chiều tương ứng.

### Ví dụ hai đường cong cùng throughput thấp

~~~text
Case A: Receiver S liên tục quảng bá Window=0
Sender C ngừng data lớn, chỉ có Zero Window Probe
Khi S Window Update >0, C gửi tiếp và ACK tiến lên.

Case B: Receiver S quảng bá Window=65535 ổn định
Sender C xuất hiện SACK gaps/retransmission, RTT tăng
Sender cwnd telemetry giảm, router drop counters tăng.
~~~

Hai case đều làm người dùng thấy tải chậm, nhưng **bằng chứng nguyên nhân trực tiếp và hướng xử lý khác nhau**.

## 9. Retransmission không tự chứng minh đường truyền mất packet

Một TCP byte range có thể được retransmit vì sender chưa nhận ACK đúng thời gian. Điều đó **không tự chứng minh data gốc mất**, vì:

1. Data gốc có thể **đã đến** receiver nhưng ACK thất lạc ở chiều về.
2. Packet có thể đến **out-of-order**, SACK/cumulative ACK chưa tiến đến byte range mong đợi.
3. Capture tại sender hoặc receiver **bỏ sót gói**, làm Wireshark gắn nhãn sai.
4. TSO/GSO/GRO và capture location khiến packetization quan sát khác packet trên dây.
5. Middlebox, asymmetric routing hoặc proxy có thể thay đổi góc nhìn.
6. Sender có thể xuất hiện retransmission trước khi receiver Window=0, hoặc sau khi Window Update; cần nhìn timeline, không gộp cả phiên.

**Không kết luận “zero window gây retransmission” chỉ vì hai nhãn gần nhau.** Hãy xác định flow, chiều, packet sequence, thời điểm zero window và nguyên nhân thiếu ACK cho từng retransmission.

## 10. Bốn mốc đọc trong một flow để phân biệt cơ chế

| Mốc | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Trước khi chậm | Window quảng bá bao nhiêu, ACK tiến đều không? | SYN/scale, Window Value, TCP data/ACK |
| Bắt đầu chậm | Window thu nhỏ/đóng hay RTT/SACK gaps tăng trước? | Time-Sequence, ZeroWindow flag, retrans |
| Trong lúc treo | Sender phát probes hay data retransmissions? Receiver có ACK không? | SEQ/ACK, Window=0, ZeroWindowProbe, SACK |
| Khi hồi phục | Có Window Update trước data tiếp tục, hay ACK/retrans hồi phục sau loss? | Window Update, cwnd/RTT nếu có, data throughput |

Nếu flow bị **zero window** trước khi throughput sụt và chỉ có probes trong lúc treo, đó là bằng chứng mạnh của **receiver-side backpressure trực tiếp** trong khoảng ấy. Nếu window vẫn dương và mất byte ranges ở receiver, SACK/retrans phát sinh, cần điều tra **loss, congestion, policy, return path**. Nếu cả hai cùng xuất hiện, nêu **hai cơ chế và quan hệ thời gian**, không ép một nhãn duy nhất.

## 11. Tìm đúng TCP stream trong Wireshark

Quy trình đề xuất:

1. Mở PCAP được phép phân tích; đọc **Statistics → Conversations** để xác định cặp địa chỉ/port và khối lượng traffic.
2. Kiểm tra client IP, server IP, port, NAT mapping, proxy và khoảng thời gian lỗi. Đừng mặc định port 443 là TLS session của đích đang điều tra.
3. Chọn một packet thuộc TCP connection, dùng **Follow → TCP Stream** để định danh stream trong file; TLS có thể không đọc được nội dung ứng dụng.
4. Quay về danh sách packet, áp filter theo **tcp.stream** và các tcp.analysis flags liên quan.
5. Đọc SYN/SYN-ACK để xác định **Window Scale hai chiều**. Nếu thiếu handshake, ghi hạn chế.
6. Chọn packet **ZeroWindow** và mở phần TCP header để xem **source/destination, Window Size Value, calculated window, ACK, sequence**.
7. Xem các packet **trước và sau**, tìm Window Update, Zero Window Probe, TCP retransmission và việc ACK có tiếp tục tiến không.
8. Dùng đồ thị TCP Stream Graphs/Time-Sequence và statistics nếu phiên bản hỗ trợ, nhưng kiểm tra đơn vị, relative sequence và giới hạn capture.
9. Đối chiếu cùng flow ở điểm nhận/gửi, server/app logs và socket metrics trước khi đưa ra kết luận.

**Không chỉ đếm số dòng màu đỏ/đen hoặc nhìn Expert Info một lần.** Màu packet và lời cảnh báo phụ thuộc profile phân tích, không phải bằng chứng nguyên nhân gốc.

## 12. Một timeline zero window có thể phân tích được

Giả sử client C upload 20 MB tới server S. Hai bên đã thương lượng scaling, trace đủ handshake:

~~~text
Time (s)   Source → Dest      TCP data/ACK       Window quảng bá   Wireshark
0.000      C → S              SYN               64240            SYN
0.012      S → C              SYN-ACK           65535            SYN-ACK
0.020      C → S              ACK               65000            ACK
1.000      C → S              DATA len=1448     —                Data
1.008      S → C              ACK=...           8192             Window nhỏ
1.020      S → C              ACK=...           0                ZeroWindow
1.620      C → S              probe              —                ZeroWindowProbe
1.624      S → C              ACK=...           0                Probe ACK
3.500      S → C              ACK=...           32768            WindowUpdate
3.505      C → S              DATA len=1448     —                Data tiếp tục
~~~

**Các giá trị window trên là giá trị đã diễn giải cho ví dụ**, không mặc định là raw Window Size Value. Dấu gạch ở packet DATA là giá trị ta không dùng trong bảng; trên dây **mọi TCP packet đều có Window field**, nhưng nó phản ánh khả năng **C nhận data chiều S→C**, không phải cửa sổ S đang cấp cho upload.

Từ timeline này có thể kết luận: trong khoảng khoảng **1,020–3,500 giây**, S quảng bá không còn chỗ nhận data C→S, và C có hành vi persist/probe, rồi tiếp tục data sau update. **Chưa kết luận root cause** S chậm: có thể app không read, CPU bị chiếm, disk chậm, receive buffer policy, hoặc proxy/backend bị backpressure.

## 13. Chẩn đoán chiều ngược: download treo tại client

Nếu người dùng tải tệp từ server về máy C:

~~~text
Server S → Client C: DATA lớn theo TCP
Client C → Server S: ACK, Window=0
Server S → Client C: Zero Window Probe
Client C → Server S: Probe ACK, Window=0
... sau khi client đọc bớt ...
Client C → Server S: Window Update >0
Server S → Client C: DATA tiếp tục
~~~

**Bên cần kiểm tra receive queue/application read là client C**, không phải S, dù người dùng báo “server không gửi”. Nếu có reverse proxy, client có thể là proxy, CDN node hoặc thiết bị trung gian đang **nhận TCP data từ upstream**. Cần xác định **bên quảng bá Window=0 trên từng TCP session**.

Các nguồn backpressure phổ biến phía client: ứng dụng bị block khi ghi file, disk I/O, CPU scheduling, thread không đọc socket, proxy quá tải, hệ điều hành quản lý receive buffer hoặc hệ thống chạy trong container bị hạn chế tài nguyên. **Window=0 không tự phân biệt các nguyên nhân này**; cần socket-level và application evidence.

## 14. Dùng đồ thị TCP nhưng hiểu giới hạn

Trong Wireshark, các đồ thị thuộc nhóm **Statistics → TCP Stream Graphs** (tên và tùy chọn tùy phiên bản) có thể hỗ trợ:

- **Time-Sequence:** byte ranges đã được phát, ACK progression, retransmission và khoảng thời gian đình trệ.
- **Throughput:** tốc độ data theo khoảng thời gian; cần phân biệt bandwidth thực với application-limited.
- **RTT:** thời gian suy từ ACK cho các segment khi đủ dữ liệu; ACK delay, timestamp source và sampling ảnh hưởng.
- **Window/receive window trend:** khi bản Wireshark hỗ trợ cách biểu diễn này, quan sát cửa sổ quảng bá theo thời gian.

**Không lấy đồ thị throughput xuống 0 làm bằng chứng congestion.** Zero window hợp lệ cũng khiến sender ngừng data. **Không lấy RTT tăng làm root cause** nếu ACK delay, capture loss hoặc công cụ phân tích chưa được xem xét. Hãy ghép đồ thị với raw TCP Window, SEQ/ACK, zero-window probes và hệ điều hành của sender/receiver.

## 15. Kiểm tra tại Linux receiver: socket queue và ứng dụng

Để xác minh receiver thật sự không tiêu thụ data kịp, cần quan sát **chính host đã quảng bá Window=0**, trong đúng network namespace và thời điểm xảy ra lỗi.

Trên Linux, các lệnh dưới đây chỉ đọc:

~~~bash
date -Is
ss -s
ss -tinm state established '( sport = :443 )'
cat /proc/net/sockstat
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_wmem
~~~

Lệnh có filter port 443 chỉ là ví dụ **server HTTPS là đầu nhận upload**; nếu client mới là receiver, hãy lọc theo socket source/destination của client. **ss -tinm** có thể cho thông tin rtt, rto, cwnd, retrans, receive/send buffer và skmem theo tùy chọn/kernel; không phải mọi bản cung cấp đầy đủ hoặc cùng nhãn. **Recv-Q** của established TCP socket thường gợi ý lượng data đang chờ ứng dụng đọc, nhưng cần biết OS và ngữ cảnh; không tự biến Recv-Q thành receive window trên dây theo công thức cố định.

Các trường cần đối chiếu:

| Đầu đo | Metric hoặc log | Câu hỏi |
| --- | --- | --- |
| Receiver host | Socket Recv-Q, memory/skmem, receive buffer state | Ứng dụng có đang đọc data kịp không? |
| Receiver process | Thread state, event loop latency, blocking reads, CPU và memory pressure | App có bị ngừng đọc tạm thời không? |
| Receiver storage | Disk I/O, fsync, upload buffering | Đọc socket có bị backpressure do chỗ ghi không? |
| Sender host | TCP cwnd, rtt, rto, retrans, bytes-in-flight nếu cung cấp | Sender bị rwnd hay congestion giới hạn? |
| Network | Interface drops/errors, queue, firewall/session logs | Có packet loss/ACL ở đường nào? |

**Không dùng sysctl để tăng tcp_rmem/tcp_wmem ngay khi thấy zero window.** Những tham số này không phải nhận định nguyên nhân; application buffering, cgroup memory limit, process scheduling và backend dependency có thể mới là nút thắt. Chỉnh buffer không thay thế xử lý ứng dụng đọc socket chậm; buffer lớn hơn đôi khi chỉ kéo dài thời gian đến khi bị nghẽn.

### Trong container và Kubernetes

Nếu server chạy pod, cần xác định TCP termination/receive buffer nằm ở **process pod**, sidecar proxy hay host NAT. Host Recv-Q của một kết nối khác không phản ánh stream thật; một pod và một Envoy sidecar có thể tạo hai TCP sessions. Dùng đúng namespace, pod, PID/port và request ID theo quyền được cấp; không restart/delete pod chỉ để làm mất zero-window events.

## 16. Linux sender: quan sát cwnd, RTT và retransmission

Tại máy **đang gửi phần data bị chậm**:

~~~bash
date -Is
ss -tinm state established '( dport = :443 )'
nstat -az
ip -s link show
~~~

Filter trên là ví dụ client đang gửi upload tới TCP/443; với download thì sender là server và thường cần filter local source port 443. **nstat -az** phản ánh counters ở host tổng hợp; không tự quy một counter retransmission cho connection đang xem. Chụp mốc trước/sau cửa sổ lỗi, so theo flow nếu có telemetry ứng dụng/TCP_INFO.

Đặc biệt:

- **cwnd** từ ss/TCP_INFO là trạng thái **sender-side** tại thời điểm đo và có thể dùng segment units tùy output. Không coi nó là giá trị Wireshark nhận được từ TCP header.
- **rtt và rto** giúp tìm thay đổi delay/timer; RTO cao không luôn chứng minh network congestion.
- **retrans** cần tách retransmission phát sinh khi rwnd đã mở, khi zero-window persist, và trong các giai đoạn khác.
- Nếu rwnd trên dây dương, cwnd sender giảm, ACK/SACK gaps xuất hiện và router drop counters tăng, **congestion/loss** là ứng viên hợp lý hơn.
- Nếu rwnd bằng 0, sender tạm dừng data và chỉ thăm dò, còn ACK chưa thể tiến do receiver chưa cho cửa sổ, ưu tiên **flow control** trong khoảng ấy.

**Không áp công thức min(cwnd,rwnd) để suy chính xác throughput từ một snapshot.** TCP còn chịu RTT, pacing, flow application, receiver window updates, congestion algorithm, link-layer shaping và proxy.

## 17. Windows: kiểm tra socket, adapter và TCP settings

Trên Windows PowerShell:

~~~powershell
Get-Date -Format o
Get-NetTCPConnection -State Established |
  Where-Object { $_.LocalPort -eq 443 } |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess,State
Get-NetAdapterStatistics
Get-NetTCPSetting
netsh interface tcp show global
netstat -s -p tcp
~~~

Những lệnh này mang tính **quan sát**, một số cần quyền phù hợp, và có thể có output rất dài hoặc khác theo bản Windows. **Get-NetTCPConnection không cho biết đầy đủ receive queue/cwnd theo từng socket như công cụ chuyên dụng**; cần telemetry ứng dụng, ETW/Windows networking diagnostics được tổ chức cho phép, hoặc perf counters có bộ đếm phù hợp.

**Receive Window Auto-Tuning** là cơ chế quản lý cửa sổ của Windows; trạng thái auto-tuning không tự xác định tại sao một socket quảng bá zero window. Kiểm tra process load, event loop, disk, memory, network driver và bảo đảm đúng flow. Không tắt autotuning toàn hệ thống như một phép thử tùy tiện.

Nếu client Windows gọi API qua proxy doanh nghiệp, connection TCP tới proxy mới là nơi phân tích ZeroWindow; packet ở backend có thể thuộc một session khác. Luôn ghi **OwningProcess**, remote IP/port, proxy và timestamp.

## 18. Capture và tshark: dữ liệu cần lưu để kiểm chứng Wireshark

Một phép bắt TCP giới hạn ở Linux client:

~~~bash
sudo tcpdump -i eth0 -nn -s 128 -c 600 \
  -w /secure/incident/zero-window-client.pcap \
  'tcp and host 203.0.113.80 and port 443'
~~~

Nếu có quyền ở server, bắt cùng flow qua đúng interface:

~~~bash
sudo tcpdump -i ens192 -nn -s 128 -c 600 \
  -w /secure/incident/zero-window-server.pcap \
  'tcp and host 192.0.2.10 and port 443'
~~~

Địa chỉ và đường file chỉ minh họa. Nếu có NAT, **server filter phải khớp IP sau SNAT**. Nếu reverse proxy terminate TCP, phải thu đúng các sessions hoặc có request logs để nối chúng. **-s 128** có thể cắt headers/options khi packet có extension/tunnel hoặc thông tin cần thiết; chọn snaplen theo phép phân tích và quyền truy cập. Capture packet payload đầy đủ có thể chứa bí mật; chỉ dùng khi cần và được phép.

### Đọc sự kiện đã phân tích từ PCAP

~~~bash
tshark -r /secure/incident/zero-window-server.pcap \
  -Y 'tcp.analysis.zero_window or tcp.analysis.zero_window_probe or tcp.analysis.window_update' \
  -T fields \
  -e frame.time_epoch \
  -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport \
  -e tcp.seq_raw -e tcp.ack_raw \
  -e tcp.window_size_value -e tcp.window_size
~~~

Lệnh này **chỉ đọc PCAP**. Các trường và nhãn có thể thay đổi theo Wireshark/tshark version, đặc biệt khi thiếu SYN/handshake để biết scaling. Nếu cần lọc retransmission:

~~~bash
tshark -r /secure/incident/zero-window-server.pcap \
  -Y 'tcp.analysis.retransmission or tcp.analysis.fast_retransmission or tcp.analysis.duplicate_ack' \
  -T fields \
  -e frame.time_epoch -e ip.src -e ip.dst \
  -e tcp.seq_raw -e tcp.ack_raw -e tcp.len
~~~

Trong báo cáo, lưu **display filter, time zone/epoch convention, Wireshark version, capture loss counters, window scaling evidence và tên stream**. Không đưa riêng kết quả tshark vào kết luận nếu phần lớn traffic trước khi bắt bị thiếu.

## 19. Đối chiếu capture tại hai đầu với cùng TCP sequence

~~~text
Client C (192.0.2.10:51520)
    |
    | C1: gửi TCP DATA seq=5001 len=1448
    |
  Firewall / WAN / NAT
    |
    | C2: server có nhận seq=5001 len=1448 hay không?
    |
Server S (203.0.113.80:443)
    |
    | C2: ACK + Window=0 hay ACK + Window>0?
    |
    | C1: có nhận đúng ACK/Window Update không?
~~~

Các trường cần ghép: original 5-tuple, translated tuple nếu NAT, TCP SYN ISN, raw SEQ/ACK, TCP options, segment lengths và timestamp có độ bất định ghi rõ. Nếu C1 thấy data nhưng C2 không thấy, phải loại trừ **capture drops, filter sai, TSO/GRO, asymmetric route** rồi đo tiếp ở firewall/WAN. Nếu C2 nhận data, phát ACK/Window=0, C1 nhận đúng ACK, thì đó là tín hiệu receiver đóng window trong phiên ấy, **không phải packet data vừa bị mất**.

### Cẩn trọng với đồng hồ

Hai PCAP không tự đồng bộ UTC. Nếu chỉ cần biết data có tới không, **raw SEQ/ACK và cửa sổ** có thể mạnh hơn chênh timestamp một chiều. Nếu muốn đo thời gian từ gói rời C1 đến C2, cần NTP/PTP offset/uncertainty cùng source timestamp, hoặc diễn giải theo sai số. **Không tự trừ timestamp rồi kết luận router gây 2 ms delay khi clock lệch ±10 ms.**

## 20. Zero window có thể là hệ quả thứ cấp của mất gói

Một lỗi mạng thật có thể xuất hiện **trước** khi receiver phát Window=0. Ví dụ một data segment bị mất khiến receiver chỉ nhận các byte ranges đến sau (out-of-order). Các byte không liền mạch có thể chiếm receive buffer; application chưa nhận đủ contiguous data để đọc/tiến triển, làm áp lực receive queue tăng. Khi đó receiver có thể quảng bá cửa sổ nhỏ/0.

~~~text
T0: C gửi seq 1001 len 1000 → bị mất trước S
T1: C gửi seq 2001 len 1000 → S nhận out-of-order, gửi SACK
T2: Thêm nhiều data out-of-order đến, receive buffer chịu áp lực
T3: S quảng bá Window nhỏ rồi Window=0
T4: C retransmit mất data, S nhận đủ và có thể mở window
~~~

**Hậu quả:** thấy Zero Window trong Wireshark **không tự chứng minh root cause là app chậm**. Nếu dấu hiệu **loss/SACK gap** xuất hiện trước, packet loss có thể là tác nhân dẫn đến receiver buffer pressure. Nếu không có loss, application không đọc/chậm xử lý vẫn là ứng viên.

Để phân biệt, cần timeline đầy đủ từ **trước khi Window giảm**, không chỉ bắt lúc đang treo:

- Có missing byte range/SACK gaps trước zero window không?
- Server đã ACK đầy đủ các byte trước thời điểm đóng cửa sổ chưa?
- Receive queue/app logs cho thấy process không đọc data hay TCP buffer chứa out-of-order segments?
- Sender retransmission và Window Update xảy ra theo thứ tự nào?
- Có lỗi drop/queue tăng ở network hops trong khoảng tương ứng không?

**Có thể có nhiều cơ chế đồng thời.** Báo cáo tốt tách “cơ chế làm sender ngừng gửi trong 3 giây” khỏi “nguyên nhân gốc khiến receive buffer đầy hoặc TCP không nhận đủ bytes”.

## 21. Những yếu tố làm Wireshark phân tích sai hoặc thiếu bối cảnh

| Nguồn nhiễu | Triệu chứng giả dễ thấy | Cách kiểm tra |
| --- | --- | --- |
| Bắt giữa phiên, thiếu SYN/WS | Calculated Window không rõ | Thu đủ handshake, đánh dấu unknown scale |
| TSO/GSO bên gửi | Packet/segment khổng lồ trong host PCAP | Capture trên dây, NIC offload counters, SEQ |
| GRO/LRO bên nhận | Gói gộp, packet count không khớp hai đầu | So byte ranges thay vì đếm frame |
| Capture drops | Lost Segment/Out-of-Order flags giả | tcpdump drops, buffer/SPAN, filter |
| NAT mapping thiếu | Server không thấy đúng tuple | Đọc translation logs và IP/port sau NAT |
| L7 proxy termination | Sequence numbers không khớp | Ghép hai TCP sessions bằng request ID |
| Checksum offload | “Bad checksum” tại host capture | Kiểm tra offload, capture gần dây |
| Time skew giữa C1/C2 | Latency âm hoặc thứ tự trái ngược | UTC offset/uncertainty, raw sequence |
| TCP ACK chỉ mang control | Không có payload nhưng window update quan trọng | Không lọc riêng tcp.len > 0 |
| Filter chỉ một chiều | Chỉ thấy DATA, thiếu ACK/Window=0 | Capture cả source và destination port |
| IPv6/HTTP3 | TCP filter trống dù ứng dụng hoạt động | Kiểm tra AAAA, UDP/QUIC/proxy |

**Đặc biệt:** trong một capture chỉ giữ packet có **tcp.len > 0**, bạn có thể bỏ sót **ACK-only Window=0** và **Window Update**, khiến flow control hoàn toàn không được quan sát. Khi thu hoặc phân tích zero window, phải giữ các packet ACK/control liên quan, không chỉ payload data.

## 22. Tình huống A — Upload treo vì server không đọc socket

**Bối cảnh giả định:** client C gửi POST lớn đến server S; TCP established nhanh, nhưng upload dừng 4 giây.

~~~text
S → C: ACK, calculated receive window giảm 65536 → 8192 → 0
C → S: ngừng data mới, gửi ZeroWindowProbe
S → C: Probe ACK, Window=0
S process: Recv-Q tăng, thread đọc socket bị block trên disk I/O
S → C: WindowUpdate >0 sau khi disk ghi được
C → S: data tiếp tục
~~~

**Cơ chế trực tiếp:** receive window của S đã đóng cho chiều C→S, sender tạm dừng theo TCP flow control. **Nguyên nhân gốc cần xác minh:** disk I/O, thread scheduling và app buffer/backpressure thông qua process logs/metrics đúng thời gian. Không quy router congestion chỉ từ throughput xuống 0 khi không có loss/queue evidence.

**Khắc phục theo thiết kế:** xử lý đường đọc/ghi và concurrency của ứng dụng, theo dõi Recv-Q; chỉ xét buffer tuning sau khi có profiling, phê duyệt và rollback.

## 23. Tình huống B — Download treo vì client không tiêu thụ

**Bối cảnh giả định:** server S trả file lớn. Client C tải bằng ứng dụng có tác vụ ghi file chậm.

~~~text
C → S: ACK + Window=0
S → C: ZeroWindowProbe
C → S: Probe ACK Window=0
C app: disk writer bị block, receive queue tăng
C → S: WindowUpdate >0
S → C: data tiếp tục
~~~

**Cơ chế trực tiếp:** client C là **receiver quảng bá zero window** trong chiều download S→C, không phải server S “không có send buffer”. Nếu curl ở client khác vẫn tải bình thường, đối chứng gợi ý khác biệt client/app/disk. Vẫn cần kiểm tra TCP session thực, không suy từ một client quá tải sang mọi người dùng.

## 24. Tình huống C — Network loss nhưng receive window vẫn mở

**Bối cảnh giả định:** server S liên tục quảng bá Window=65535 (calculated), sender C gặp SACK gaps và retransmission; đường WAN có queue drops tăng, sender TCP_INFO cho thấy cwnd giảm.

**Bằng chứng:**

~~~text
S receive window: luôn > 0 trong cửa sổ lỗi
S: missing data seq=...; SACK báo đã nhận các đoạn sau
C: fast retransmit/RTO và cwnd giảm
WAN: interface drop counters tăng đúng cửa sổ, traffic tới S bị ảnh hưởng
~~~

**Ứng viên nguyên nhân:** network loss/congestion, không phải Zero Window tại S. Tuy nhiên một queue drop counter tổng hợp vẫn cần ghép interface/destination/time và so hai đầu trước khi kết luận hop cụ thể. Window>0 cũng không chứng minh sender có thể gửi vô hạn: **cwnd vẫn có thể giới hạn**.

## 25. Tình huống D — ACK mất khiến client retransmit dù server đã nhận

**Bối cảnh:** C gửi DATA seq=1001 len=1000, S nhận đủ và ACK=2001, nhưng ACK không tới C; sau timeout C phát lại seq=1001.

**Diễn giải:** Wireshark tại C thấy retransmission; PCAP S cho thấy data gốc đã đến. Đường **ACK chiều S→C** hoặc capture ở C là ứng viên, không phải data C→S mất. Nếu lúc khác S cũng quảng bá Window=0, hãy tách timeline; **ACK loss và zero window** có thể cùng tồn tại nhưng không được xem là một cơ chế.

## 26. Tình huống E — Mất một segment trước khi zero window xuất hiện

**Bối cảnh:** WAN làm rơi data seq=1001; S nhận các segment seq=2001, 3001 và đưa thông tin SACK, receive buffer bị chiếm bởi out-of-order data; sau đó Window giảm về 0.

**Cách kết luận:** trong lúc Window=0, S đang hạn chế data mới; **nhưng không được gọi nguyên nhân gốc “ứng dụng S đọc chậm”** nếu packet loss/SACK gap đã xuất hiện trước và có counters xác nhận. Điều tra cả đường C→S và receive buffer, rồi xác định cơ chế đầu tiên gây chuỗi sự kiện.

## 27. Tình huống F — Window Full không phải Zero Window

**Bối cảnh:** Wireshark đánh dấu Window Full ở packet C→S. S tiếp tục ACK và quảng bá Window=16384, sau đó Window Update=65536; không có gói Window=0.

**Kết luận:** sender có thể đã dùng hết cửa sổ đang được quảng bá tại một thời điểm, nhưng **không có chứng cứ receiver đã đóng rwnd về 0**. Nếu throughput chỉ chậm theo RTT, kiểm tra window size, ACK clock, receiver autotuning, app-limited hoặc congestion. Không đổi MTU hay tăng buffer chỉ vì nhãn Window Full.

## 28. Tình huống G — Proxy tạo backpressure với hai TCP sessions

**Bối cảnh:** client upload qua ingress proxy. Client↔proxy có Window=0 do proxy nhận data nhưng chưa đẩy lên backend; proxy↔backend có retransmissions do WAN hoặc backend chậm.

**Chẩn đoán:** phải lấy **hai TCP captures/sessions riêng** và logs về upstream request, backend ID, queue, buffer. Window=0 từ proxy tới client có thể là **hậu quả** upstream connection bị nghẽn/lỗi. Tăng receive buffer ở client không sửa được proxy backpressure; ngược lại, không đủ bằng chứng để quy lỗi backend khi chưa xem upstream flow.

## 29. Tình huống H — QUIC/HTTP3 bị chẩn đoán nhầm bằng TCP

**Bối cảnh:** ứng dụng báo HTTP/3 download treo, Wireshark filter tcp.analysis.zero_window không trả packet nào.

**Kết luận:** QUIC hoạt động trên **UDP**, không dùng TCP receive window, Zero Window Probe hoặc tcp.analysis flags. Cần kiểm tra UDP/QUIC, connection IDs, flow-control của QUIC, loss/PMTUD và endpoint logs. Không áp TCP window scaling của Wireshark vào QUIC.

## 30. Quy trình quyết định trước khi đổi cấu hình

~~~mermaid
flowchart TD
  A["TCP chậm / treo"] --> B["Xác định đúng TCP session và chiều data"]
  B --> C["Đọc SYN scaling, raw Window Value, SEQ/ACK timeline"]
  C --> D{"Receiver có quảng bá Window=0?"}
  D -->|Có| E["Đọc ZeroWindowProbe và WindowUpdate"]
  D -->|Không| F["Xem SACK/retrans/RTT, sender cwnd, path drops"]
  E --> G{"ZeroWindow xuất hiện trước hay sau loss/SACK gaps?"}
  G -->|Trước| H["Ưu tiên receiver app/Recv-Q/backpressure"]
  G -->|Sau| I["Kiểm tra network loss rồi receiver buffering"]
  F --> J["Kiểm tra congestion/loss, app-limited, proxy"]
  H --> K["Đối chiếu capture hai đầu và socket metrics"]
  I --> K
  J --> K
  K --> L["Kết luận cơ chế với sai số và chứng cứ"]
  L --> M["Biện pháp đúng điểm, phê duyệt, rollback, nghiệm thu"]
~~~

**Checklist áp dụng:**

1. **Xác định lỗi người dùng:** upload/download, request ID, thời điểm, DNS A/AAAA, IP/port, TCP vs QUIC.
2. **Xác định TCP termination:** client/server, NAT, L7 proxy, TLS termination và các sessions thực.
3. **Thu đủ handshake:** SYN/SYN-ACK và Window Scale **mỗi chiều**; ghi unknown nếu trace thiếu.
4. **Đọc người quảng bá Window=0:** source IP/port, chiều data đang bị giới hạn và Window Size Value.
5. **Đặt timeline:** Window giảm, ZeroWindowProbe/ACK, WindowUpdate và lúc TCP data tiếp tục.
6. **Đọc seq/ACK/SACK:** có missing byte ranges hoặc ACK mất trước ZeroWindow không?
7. **Kiểm tra host receiver:** Recv-Q, memory, application read rate, CPU/disk/worker pool.
8. **Kiểm tra host sender:** cwnd, RTT, RTO, retrans và application pacing nếu telemetry có.
9. **So capture hai đầu:** 5-tuple/NAT mapping, capture loss, NIC offload, đồng hồ và return path.
10. **Đọc network evidence:** firewall ACL/session logs, interface drops, congestion/QoS, MTU/PTB.
11. **Phân biệt tầng:** TLS error, HTTP 413/503/429, HTTP/2 flow control hoặc gRPC status khác TCP rwnd.
12. **Khắc phục có phê duyệt:** sửa đúng root cause, ghi snapshot, rollback, đo lại dưới điều kiện tương đương.

## 31. Phân biệt TCP window với HTTP/2 và gRPC flow control

Một HTTP/2 connection có **flow control ở tầng HTTP/2** cho connection và từng stream. gRPC truyền trên HTTP/2 nên có thể bị backpressure **dù TCP receiver window vẫn dương**. Ngược lại, TCP Window=0 làm mọi stream chạy trên connection TCP đó thiếu khả năng gửi thêm data của chiều tương ứng, kể cả khi HTTP/2 còn window.

| Dấu hiệu | Tầng kiểm soát | Cách xác minh |
| --- | --- | --- |
| TCP Window Size Value=0 | TCP receive-window flow control | PCAP raw TCP, socket Recv-Q |
| TCP sender cwnd giảm | TCP congestion control | Sender telemetry và path evidence |
| HTTP/2 WINDOW_UPDATE | HTTP/2 connection/stream flow control | HTTP/2 logs/frames nếu có quyền xem |
| gRPC status DEADLINE_EXCEEDED | RPC deadline đã hết | gRPC logs, trace, TCP/TLS timeline |
| HTTP 413 / body size limit | Reverse proxy/app HTTP policy | HTTP status và server logs |

**Đừng nhầm HTTP/2 WINDOW_UPDATE với Wireshark TCP Window Update.** Hai cơ chế khác tầng, khác phạm vi và không tương đương một-một. Trong TLS 1.3, HTTP/2 frames được mã hóa trên dây; cần endpoint/proxy telemetry được cấp quyền để kiểm tra stream-level flow control.

## 32. Phương án khắc phục theo bằng chứng

| Bằng chứng mạnh | Hướng xử lý có thể xem xét | Rủi ro nếu sửa theo phỏng đoán |
| --- | --- | --- |
| Receive Window=0 kéo dài, app receiver không đọc kịp | Cải thiện reader/worker, giảm blocking I/O, backpressure app | Tăng TCP buffer chỉ che hiện tượng |
| Receive buffer policy không phù hợp sau khi đã profile | Điều chỉnh buffer/autotuning có kiểm soát | Tốn RAM, ảnh hưởng nhiều sockets và latency |
| Sender cwnd giảm, path queue drops và SACK gaps cùng lúc | Tìm congestion, shaping/QoS, capacity, route | Tăng receive buffer không sửa path loss |
| ACK loss trong return path | Sửa route/firewall/MTU/drop theo đúng chặng | Quy lỗi sai chiều truyền data |
| ZeroWindow sau out-of-order/loss | Xử lý loss trước, theo dõi receiver buffer | Chỉ tuning app che nguyên nhân ở WAN |
| Proxy nhận data không đẩy upstream | Điều tra proxy upstream pool, queue, backend capacity | Sửa client không tác động proxy |
| HTTP/2 stream window bị nghẽn, TCP rwnd dương | Xem HTTP/2/gRPC flow-control và code tiêu thụ stream | Đổi sysctl TCP không giải quyết tầng HTTP/2 |

Không chạy **sysctl -w**, tắt TCP autotuning, sửa congestion control, flush connection state, restart proxy hay thay firewall chỉ để “thử hết zero window”. Những thao tác này có thể làm mất chứng cứ, ngắt session hoặc tạo rủi ro cho workload khác. Với mitigation khẩn cấp, lưu snapshot, change ID, owner, rollback và tác động dự kiến.

### Tiêu chí nghiệm thu sau xử lý

- Request thật từng lỗi **hoàn thành** dưới tải và nguồn tương đương.
- Window=0 duration/tần suất giảm đúng kỳ vọng **nếu đây là cơ chế cần sửa**, không chỉ mất nhãn do đổi capture filter.
- TCP throughput, RTT, SACK/retransmission và receiver queue tiến triển hợp lý.
- Với network loss, interface/queue drops giảm trên đúng đường; không đánh giá bằng tổng counters sai scope.
- HTTP/TLS/gRPC status, response latency, error rate và SLO của người dùng được cải thiện.
- Có phép thử với upload/download, client/proxy/backend và nhánh topology từng bị ảnh hưởng.

## 33. Biên bản phân tích Zero Window và congestion

~~~text
Incident ID / timestamp ISO 8601, timezone:
Ứng dụng, thao tác, upload/download, tỷ lệ lỗi:
DNS A/AAAA, actual IP:port, TCP/UDP/QUIC, route:
NAT/proxy/tunnel, số TCP sessions và điểm capture:
Wireshark version, capture interface, filter, snaplen:
PCAP start/stop, capture drops, TSO/GRO, clock sync:
TCP stream ID trong từng file và 5-tuple thực:
SYN/SYN-ACK: Window Scale của C và S:
Đầu quảng bá Window=0, raw Window Size Value:
Calculated window, ACK/SEQ, TCP payload length:
Thời điểm Window giảm, ZeroWindowProbe, Probe ACK:
Thời điểm WindowUpdate, data/ACK tiếp tục:
SACK gaps/retransmission trước hay sau ZeroWindow:
Sender cwnd/RTT/RTO/retrans telemetry nếu có:
Receiver Recv-Q/buffer, app read/CPU/disk metrics:
Capture ở cả hai đầu và return path, NAT mapping:
Firewall/route/MTU/interface queue-drop counters:
TLS/HTTP/HTTP2/gRPC timeline và request ID:
Nhóm đối chứng, chiều data và time window:
Giả thuyết, bằng chứng bác bỏ và mức chắc chắn:
Cơ chế trực tiếp và root cause nếu xác minh được:
Mitigation có phê duyệt, rollback, kết quả sau sửa:
Chủ sở hữu, tiêu chí hoàn tất và giám sát phòng ngừa:
~~~

**Mẫu nhận định chưa đủ:**

> “Wireshark ghi TCP ZeroWindow trong phiên HTTP upload và retransmissions trên cùng stream. Chưa xác định thứ tự đầy đủ các dấu hiệu hoặc ứng dụng nào đang nhận TCP data. Cần xác minh Window Scale, source của packet Window=0, SACK/ACK trước sự kiện và socket Recv-Q tại receiver.”

**Mẫu cơ chế trực tiếp đã được xác minh:**

> “Trong phiên TCP C→S tại 10:15, S phát ACK Window=0 sau khi receive queue tăng. C tạm dừng data mới và gửi ZeroWindowProbes; S gửi WindowUpdate sau khi tiến trình đọc buffer, rồi C tiếp tục truyền. Trong khoảng ngừng gửi không thấy missing data bytes ở capture hai đầu và không có WAN drop counter phù hợp. Cơ chế trực tiếp là receiver-side TCP flow control tại S. Root cause app reader bị block cần xác minh thêm qua thread/disk logs.”

## 34. Bài tự luyện và gợi ý đáp án

### Bài 1 — Bên nào đang hết cửa sổ?

Trong luồng upload C→S, packet S→C có ACK Window=0. Bên nào là receiver gây giới hạn chiều upload?

**Gợi ý:** server S. Window field của packet do S phát quảng bá khả năng S nhận data từ C, không phải khả năng S gửi data.

### Bài 2 — Window Scale hai chiều

Client SYN WS=7, server SYN-ACK WS=8; sau handshake server gửi Window Size Value=256. Cửa sổ do server quảng bá xấp xỉ bao nhiêu?

**Gợi ý:** 256 × 2^8 = **65.536 byte**. Không dùng WS=7 của client cho window do server quảng bá.

### Bài 3 — Thiếu SYN trong PCAP

Capture bắt giữa phiên, Wireshark báo Window Size Value=1024 nhưng scale factor không biết. Có thể kết luận calculated window=1024 không?

**Gợi ý:** chưa. Cần SYN/SYN-ACK hoặc bằng chứng scale; riêng Window Size Value=0 vẫn là 0.

### Bài 4 — Window Full có nghĩa Zero Window?

Wireshark ghi Window Full ở packet data, receiver đang quảng bá Window=16384 và sau đó update=65535. Có Zero Window chắc chắn không?

**Gợi ý:** không. Window Full là suy luận mức data in-flight chạm cửa sổ đã biết; cần packet do receiver quảng bá raw Window=0 mới xác nhận Zero Window.

### Bài 5 — Probe là gói mất?

Sender gửi vài Zero Window Probes khi receiver Window=0. Có nên đếm mỗi probe thành một TCP retransmission do congestion không?

**Gợi ý:** không. Probe thuộc cơ chế persist kiểm tra cửa sổ đã mở chưa; phải tách với retransmission của data vì loss/RTO.

### Bài 6 — Download treo

Server S đang gửi file; client C gửi ACK Window=0. Bạn điều tra host nào có receive queue/app read chậm trước?

**Gợi ý:** client C, receiver của chiều S→C. Đồng thời xác định proxy nếu C thực chất là một gateway trung gian.

### Bài 7 — Congestion window lấy từ đâu?

Wireshark thấy RTT tăng, retransmissions nhiều, receiver Window vẫn >0. Có thể đọc cwnd chính xác từ TCP header không?

**Gợi ý:** không. Cần telemetry của sender như ss/TCP_INFO; kết hợp path drops, SACK và RTT để đánh giá congestion/loss.

### Bài 8 — Loss trước Zero Window

SACK gap xuất hiện trước khi receiver Window giảm về 0, server buffer chứa nhiều out-of-order segments. Có thể khẳng định app đọc chậm là root cause không?

**Gợi ý:** không. Packet loss có thể gây buffer pressure rồi zero window; phải điều tra mất gói trước, cùng application read behavior.

### Bài 9 — Retransmission do ACK mất

Sender retransmit seq=1001, nhưng receiver PCAP đã nhận data gốc và gửi ACK=2001. Hướng cần khoanh vùng?

**Gợi ý:** ACK chiều về hoặc capture miss; không suy data đầu bị mất.

### Bài 10 — Capture chỉ payload

Bạn dùng display filter tcp.len > 0 và không thấy Window Update. Có thể kết luận receiver không cập nhật cửa sổ không?

**Gợi ý:** không. Window Update/ZeroWindow thường ở ACK không mang payload; filter đang che các packet quan trọng.

### Bài 11 — Linux Recv-Q

Server phát Window=0, Recv-Q tăng, thread app bị block ghi disk. Hãy tách cơ chế trực tiếp và giả thuyết root cause.

**Gợi ý:** cơ chế trực tiếp là TCP receiver flow control; root cause ứng viên là app chưa đọc socket do disk/worker blocking, cần logs/metrics xác minh.

### Bài 12 — Proxy khác TCP session

Client↔proxy có Window=0, proxy↔backend có TCP retransmission. Vì sao không so raw SEQ trực tiếp giữa hai PCAP để kết luận?

**Gợi ý:** proxy terminate TCP và mở upstream session độc lập. Nối bằng request ID/proxy logs, ghép từng session riêng.

### Bài 13 — HTTP/2 WINDOW_UPDATE

Application log ghi HTTP/2 WINDOW_UPDATE nhưng Wireshark không thấy TCP Window Update. Có mâu thuẫn không?

**Gợi ý:** không. HTTP/2 flow control ở stream/connection khác TCP receive-window; hai cơ chế không buộc cùng thời điểm hoặc giá trị.

### Bài 14 — QUIC

Ứng dụng thực dùng HTTP/3 QUIC. tcp.analysis.zero_window trả kết quả rỗng. Có thể kết luận không có flow control/backpressure không?

**Gợi ý:** không. QUIC dùng UDP và có cơ chế flow control riêng; kiểm tra UDP/QUIC logs, không dùng TCP Zero Window flags.

### Bài 15 — “Zero Window gây packet loss”

Người vận hành thấy Window=0 và router drop counters tăng ở một giờ cao điểm rồi viết “zero window làm mạng rớt packet”. Hãy viết lại có trách nhiệm.

**Gợi ý:** ghi các quan sát riêng, thiếu mối quan hệ nhân quả. Cần timeline, chiều traffic, counters đúng interface/flow, PCAP hai đầu và socket/app logs để xác nhận loss xảy ra trước hay sau backpressure.

### Bài 16 — Nghiệm thu đúng

Sau khi tăng receive buffer ở server, Wireshark không còn hiện Zero Window, nhưng HTTP POST vẫn timeout và RTT/retransmissions tăng. Có hoàn tất sự cố chưa?

**Gợi ý:** chưa. Phải đo user action, status/latency/SLO, sender cwnd, ACK progression, WAN counters và log. Việc mất nhãn Zero Window chưa chứng minh root cause được sửa.

## Ghi nhớ

**TCP Zero Window là tín hiệu do bên nhận quảng bá để giới hạn chiều dữ liệu đi vào nó; đó không đồng nghĩa congestion window của sender hay bằng chứng packet loss.** Xác định **ai phát Window=0**, kiểm tra Window Scale từ SYN/SYN-ACK, Window Update và Zero Window Probes, rồi đọc timeline **raw SEQ/ACK, SACK, retransmission**. Nếu có data loss trước Zero Window, zero window có thể là **hệ quả** của out-of-order/buffer pressure; nếu receiver Window luôn dương mà sender cwnd giảm và mạng drop, ưu tiên congestion/loss. Phải đối chiếu Wireshark với socket Recv-Q, app/backend logs, sender cwnd/RTT và packet capture hai phía, tính tới NAT/proxy, offload và capture loss. Chỉ thay buffer, TCP policy hoặc thiết bị mạng sau khi xác minh cơ chế, được phê duyệt, có rollback và nghiệm thu bằng tác vụ người dùng thực.
