# TCP Tahoe, Reno và NewReno

TCP phải điều chỉnh tốc độ gửi để vừa khai thác dung lượng đường truyền, vừa tránh làm mạng quá tải. Khi mạng có dấu hiệu tắc nghẽn, chẳng hạn một segment bị mất, bên gửi cần giảm lượng dữ liệu đang đưa vào mạng rồi tăng lại thận trọng khi điều kiện ổn định. **Tahoe**, **Reno** và **NewReno** là ba thuật toán TCP kinh điển giúp giải thích quá trình này.

Ba thuật toán cùng sử dụng các khái niệm như **Congestion Window (cwnd)**, **Slow Start Threshold (ssthresh)**, **Slow Start**, **Congestion Avoidance** và **Fast Retransmit**. Khác biệt chính nằm ở cách xử lý sau khi phát hiện mất gói: Tahoe quay lại Slow Start; Reno bổ sung Fast Recovery khi nhận đủ duplicate ACK; NewReno cải thiện việc phục hồi khi có nhiều segment bị mất trong cùng một cửa sổ truyền.

Trong module NETWORK_PROTOCOL_TCP_UDP, TCP là giao thức truyền luồng byte tin cậy, có thứ tự và có điều khiển tắc nghẽn. Cần phân biệt congestion control với flow control: cwnd bảo vệ mạng, còn receive window (rwnd) bảo vệ bộ đệm bên nhận. Bài học này dùng Tahoe, Reno và NewReno để hiểu cách TCP phản ứng với mất gói, thay đổi cửa sổ và phục hồi dữ liệu.

## 1. Vì sao TCP cần điều khiển tắc nghẽn?

Một sender có thể gửi nhiều segment trước khi nhận ACK. Nếu nhiều sender cùng đưa dữ liệu vào một liên kết có dung lượng giới hạn, hàng đợi tại router hoặc thiết bị trung gian có thể tăng. Khi hàng đợi đầy, packet bị loại bỏ; RTT cũng có thể tăng do packet phải chờ lâu trong hàng đợi.

Nếu sender không điều chỉnh tốc độ, việc tiếp tục gửi có thể làm hàng đợi đầy hơn và gây thêm mất gói. TCP congestion control điều tiết lượng dữ liệu đang lưu thông để chia sẻ dung lượng mạng và giảm nguy cơ sụp đổ do tắc nghẽn.

Một nguyên tắc kinh điển là **AIMD (Additive Increase, Multiplicative Decrease)**:

- Khi chưa có dấu hiệu tắc nghẽn, tăng cwnd từ từ để thăm dò thêm dung lượng.
- Khi phát hiện mất gói, giảm cwnd theo tỷ lệ đáng kể để giảm lượng dữ liệu đang bay.

Tahoe, Reno và NewReno đều dựa trên tư duy này, dù cách xử lý các tín hiệu mất gói khác nhau.

## 2. Các biến quan trọng

| Thuật ngữ | Ý nghĩa |
|---|---|
| **cwnd** (Congestion Window) | Cửa sổ tắc nghẽn do sender duy trì; giới hạn lượng dữ liệu chưa được ACK mà sender cho phép lưu thông trên mạng. |
| **rwnd** (Receive Window) | Cửa sổ nhận do receiver quảng bá; giới hạn lượng dữ liệu mà bộ đệm bên nhận có thể tiếp nhận. |
| **ssthresh** (Slow Start Threshold) | Ngưỡng dùng để chuyển từ Slow Start sang Congestion Avoidance trong các thuật toán dựa trên ngưỡng này. |
| **FlightSize** | Lượng dữ liệu đã gửi nhưng chưa được xác nhận tại thời điểm đang xét. |
| **SMSS** (Sender Maximum Segment Size) | Số byte dữ liệu tối đa mà sender thường đưa vào một TCP segment. |
| **RTT** (Round-Trip Time) | Thời gian khứ hồi của dữ liệu và phản hồi ACK giữa hai đầu. |
| **RTO** (Retransmission Timeout) | Bộ định thời truyền lại; khi hết hạn mà dữ liệu chưa được xác nhận, sender truyền lại theo cơ chế TCP. |
| **Duplicate ACK** | ACK lặp lại cùng số ACK cộng dồn, thường cho biết receiver vẫn đang chờ một byte đầu tiên còn thiếu. |

Giới hạn gửi hữu hiệu chịu ảnh hưởng bởi cả cwnd và rwnd:

\[
SendWindow = \min(cwnd,\ rwnd)
\]

Sender còn phải tính lượng dữ liệu đang bay. Nếu FlightSize đã bằng giới hạn gửi hữu hiệu, sender phải chờ ACK hoặc window update trước khi đưa thêm dữ liệu mới vào mạng.

**Congestion control** và **flow control** giải quyết hai vấn đề khác nhau. cwnd phản ứng với trạng thái mạng; rwnd phản ánh khả năng nhận dữ liệu của máy đích. Tăng rwnd không tự tăng cwnd, và giảm cwnd không có nghĩa receiver đang thiếu bộ nhớ.

## 3. Hai cách TCP nhận biết mất gói

Tahoe, Reno và NewReno thường minh họa hai tín hiệu phục hồi chính.

### Duplicate ACK

ACK cộng dồn chỉ ra byte tiếp theo mà receiver đang chờ. Nếu receiver đang chờ byte 5000 nhưng nhận segment bắt đầu ở byte 6000, nó vẫn ACK 5000. Khi các segment phía sau tiếp tục đến, receiver có thể gửi thêm duplicate ACK cho cùng vị trí.

Trong các thuật toán cổ điển, ba duplicate ACK liên tiếp là tín hiệu để sender suy đoán segment chứa byte đầu tiên còn thiếu có thể đã mất. Sender có thể thực hiện **Fast Retransmit** mà không phải đợi RTO.

Duplicate ACK không chứng minh chắc chắn có mất gói. Segment bị thiếu có thể chỉ đến chậm hoặc các segment có thể bị đảo thứ tự. Các thuật toán hiện đại dùng thêm SACK, timestamp và thông tin thời gian để phân biệt tốt hơn.

### Retransmission Timeout

Nếu ACK phù hợp không đến trước khi RTO hết hạn, sender truyền lại dữ liệu chưa được xác nhận. Timeout có thể xảy ra khi:

- Segment bị mất và không có đủ dữ liệu phía sau để tạo duplicate ACK.
- Nhiều segment liên tiếp bị mất, khiến receiver không tạo đủ ACK lặp.
- ACK bị mất hoặc đường truyền tạm thời không phản hồi.
- RTT tăng mạnh khiến bộ định thời ban đầu không còn đủ dài.

Timeout thường là tín hiệu nghiêm trọng hơn duplicate ACK vì sender không nhận được phản hồi cần thiết trong thời gian chờ. Tahoe, Reno và NewReno đều phải giảm tốc độ đáng kể khi RTO xảy ra.

## 4. Slow Start và Congestion Avoidance

Ba thuật toán đều dùng hai pha tăng cwnd cơ bản trong mô hình TCP cổ điển.

### Slow Start

Khi bắt đầu một kết nối hoặc sau một số sự kiện timeout, cwnd được đặt ở mức nhỏ theo quy tắc của thuật toán và tăng theo ACK. Trong mô hình đơn giản, cwnd có thể tăng gần gấp đôi mỗi RTT nếu ACK đến đều và dữ liệu luôn sẵn sàng gửi.

Ví dụ minh họa với SMSS bằng 1.000 byte:

| RTT | cwnd gần đúng trong Slow Start |
|---:|---:|
| Bắt đầu | 1 SMSS |
| Sau 1 RTT | 2 SMSS |
| Sau 2 RTT | 4 SMSS |
| Sau 3 RTT | 8 SMSS |
| Sau 4 RTT | 16 SMSS |

Đây là mô hình tăng theo ACK trong điều kiện lý tưởng; delayed ACK, giới hạn receiver, ứng dụng và thuật toán thực tế có thể làm đường tăng khác đi. Slow Start không có nghĩa tăng chậm; tên gọi chỉ phản ánh việc bắt đầu từ cửa sổ nhỏ.

### Congestion Avoidance

Khi cwnd đạt hoặc vượt ssthresh, sender chuyển sang Congestion Avoidance. Trong mô hình AIMD cổ điển, cwnd tăng xấp xỉ một SMSS mỗi RTT thay vì tăng theo cấp số nhân.

Tăng thận trọng giúp TCP thăm dò dung lượng còn lại mà ít gây biến động đột ngột. Khi có tín hiệu mất gói, sender cập nhật ssthresh và cwnd theo thuật toán đang sử dụng.

~~~mermaid
flowchart TD
    A["Bắt đầu hoặc khôi phục sau timeout"] --> B["Slow Start<br/>cwnd tăng nhanh"]
    B --> C{"cwnd đạt ssthresh?"}
    C -->|Chưa| B
    C -->|Rồi| D["Congestion Avoidance<br/>cwnd tăng tuyến tính"]
    D --> E{"Phát hiện mất gói?"}
    E -->|Không| D
    E -->|Có| F["Thuật toán phục hồi<br/>giảm tốc độ và truyền lại"]
~~~

## 5. TCP Tahoe: phục hồi bằng cách quay lại Slow Start

Tahoe là thuật toán TCP cổ điển kết hợp Slow Start, Congestion Avoidance và Fast Retransmit. Điểm đặc trưng là khi phát hiện mất gói, Tahoe đặt cwnd về một SMSS và quay lại Slow Start, kể cả khi mất gói được phát hiện qua duplicate ACK.

### Khi nhận ba duplicate ACK

Tahoe thực hiện khái quát các bước:

1. Ước tính ngưỡng mới bằng khoảng một nửa FlightSize, nhưng không thấp hơn hai SMSS.
2. Truyền lại segment được cho là bị mất bằng Fast Retransmit.
3. Đặt cwnd về một SMSS.
4. Tiếp tục Slow Start cho đến khi cwnd đạt ssthresh, rồi chuyển sang Congestion Avoidance.

### Khi RTO hết hạn

Tahoe cũng giảm ssthresh dựa trên FlightSize, đặt cwnd về một SMSS và quay lại Slow Start. Dữ liệu chưa được xác nhận được truyền lại theo cơ chế timeout recovery.

### Hệ quả

Tahoe phản ứng thận trọng vì giảm cửa sổ mạnh sau mọi dấu hiệu mất gói. Điều này có thể làm giảm thông lượng đáng kể khi chỉ một segment bị mất nhưng nhiều segment phía sau đã đến receiver. Tahoe không có Fast Recovery để tận dụng các duplicate ACK đã báo rằng dữ liệu phía sau vẫn đang đi đến.

## 6. TCP Reno: bổ sung Fast Recovery

Reno giữ Slow Start, Congestion Avoidance và Fast Retransmit như Tahoe, nhưng bổ sung **Fast Recovery**. Khi sender nhận đủ ba duplicate ACK, Reno không đặt cwnd về một SMSS ngay lập tức. Nó giảm cửa sổ về khoảng một nửa FlightSize, sau đó tạm thời inflation cwnd để duy trì hoạt động gửi.

### Khi nhận ba duplicate ACK

Trong mô hình Reno cổ điển:

1. Đặt ssthresh = max(FlightSize / 2, 2 * SMSS).
2. Truyền lại segment bị nghi ngờ mất ngay bằng Fast Retransmit.
3. Đặt cwnd = ssthresh + 3 * SMSS để tính đến ba duplicate ACK đã nhận.
4. Với mỗi duplicate ACK bổ sung trong Fast Recovery, tăng cwnd tạm thời khoảng một SMSS; nếu cửa sổ cho phép, sender có thể gửi thêm dữ liệu.
5. Khi ACK mới xác nhận dữ liệu được phục hồi, giảm cwnd về ssthresh và rời Fast Recovery để tiếp tục Congestion Avoidance.

Phần tăng tạm thời được gọi là **cwnd inflation**; việc đưa cửa sổ về ngưỡng khi recovery kết thúc gọi là **deflation**. Đây là cách Reno duy trì nhịp ACK clock trong lúc chờ segment bị mất được xác nhận.

### Khi RTO hết hạn

Reno phản ứng mạnh hơn: cập nhật ssthresh, đặt cwnd về một SMSS theo mô hình cổ điển và quay lại Slow Start. Fast Recovery không thay thế RTO; nó chỉ giúp phục hồi sớm khi có đủ ACK lặp.

### Hạn chế của Reno

Reno hoạt động tốt khi một segment bị mất trong một cửa sổ truyền và các segment phía sau vẫn tạo đủ duplicate ACK. Nhưng khi có nhiều segment bị mất trong cùng một cửa sổ, Reno có thể rời Fast Recovery sau một partial ACK, dù vẫn còn segment khác bị mất. Sender có thể phải đợi thêm duplicate ACK hoặc RTO để phục hồi phần còn lại.

## 7. TCP NewReno: xử lý nhiều mất mát tốt hơn

NewReno cải thiện Fast Recovery của Reno, đặc biệt trong trường hợp nhiều segment bị mất trong cùng một cửa sổ truyền. NewReno dùng khái niệm **partial ACK** để nhận biết rằng ACK mới chỉ xác nhận một phần dữ liệu đang chờ tại thời điểm bắt đầu recovery.

Trong Reno cổ điển, partial ACK có thể khiến sender rời Fast Recovery. NewReno diễn giải partial ACK là dấu hiệu vẫn còn dữ liệu thiếu trong vùng đang phục hồi:

1. Sender vào Fast Recovery sau ba duplicate ACK và truyền lại segment bị mất đầu tiên.
2. Receiver nhận được segment đó và gửi ACK mới, nhưng ACK chưa xác nhận toàn bộ dữ liệu đang chờ tại thời điểm bắt đầu recovery.
3. Sender nhận partial ACK, truyền lại segment kế tiếp được cho là còn thiếu và tiếp tục ở trong Fast Recovery.
4. Quá trình tiếp tục cho đến khi nhận **full ACK** xác nhận toàn bộ dữ liệu outstanding tại thời điểm bắt đầu recovery.
5. Khi full ACK đến, sender đưa cwnd về ssthresh và rời Fast Recovery để tiếp tục Congestion Avoidance.

~~~mermaid
sequenceDiagram
    participant S as Sender NewReno
    participant R as Receiver
    S->>R: Segment A
    S-xR: Segment B bị mất
    S->>R: Segment C
    S->>R: Segment D
    R-->>S: Duplicate ACK cho byte đầu vùng B
    R-->>S: Duplicate ACK lặp
    R-->>S: Duplicate ACK thứ ba
    Note over S: Fast Retransmit B và vào Fast Recovery
    S->>R: Retransmit B
    R-->>S: Partial ACK (B đã nhận, C hoặc D còn thiếu)
    Note over S: Ở lại Fast Recovery, retransmit vùng thiếu tiếp theo
    S->>R: Retransmit segment tiếp theo
    R-->>S: Full ACK cho toàn bộ vùng đang recovery
    Note over S: Deflate cwnd và rời Fast Recovery
~~~

NewReno không cần SACK để xử lý partial ACK. Nó dùng thông tin ACK cộng dồn để tiếp tục phục hồi từng segment thiếu trong cửa sổ hiện tại. Vì vậy, NewReno có thể cải thiện đáng kể so với Reno khi có nhiều segment bị mất, dù trong một số trường hợp vẫn kém hiệu quả hơn SACK-based recovery.

## 8. So sánh Tahoe, Reno và NewReno

| Đặc điểm | Tahoe | Reno | NewReno |
|---|---|---|---|
| Slow Start | Có | Có | Có |
| Congestion Avoidance | Có | Có | Có |
| Fast Retransmit | Có | Có | Có |
| Fast Recovery | Không | Có | Có, cải thiện xử lý partial ACK |
| Ba duplicate ACK | Truyền lại, đặt cwnd về 1 SMSS, quay lại Slow Start | Truyền lại, giảm ssthresh, inflation cwnd trong recovery | Tương tự Reno khi vào recovery, nhưng ở lại recovery khi nhận partial ACK |
| RTO | Đặt cwnd nhỏ và Slow Start lại | Đặt cwnd nhỏ và Slow Start lại | Đặt cwnd nhỏ và Slow Start lại |
| Nhiều segment mất trong một cửa sổ | Phục hồi thận trọng, thường phải tăng lại từ Slow Start | Có thể cần thêm duplicate ACK hoặc RTO sau partial ACK | Tiếp tục phục hồi các segment thiếu bằng partial ACK |

Khác biệt cốt lõi:

- **Tahoe** ưu tiên phản ứng thận trọng: sau khi phát hiện mất gói, giảm cwnd về một SMSS.
- **Reno** tận dụng duplicate ACK để duy trì một phần cửa sổ gửi trong Fast Recovery.
- **NewReno** giữ trạng thái Fast Recovery qua các partial ACK để xử lý nhiều segment bị mất trong cùng một flight hiệu quả hơn.

## 9. Ví dụ số: cùng một sự kiện mất gói

Giả sử sender đang truyền với:

- SMSS = 1.000 byte.
- FlightSize = 20 SMSS = 20.000 byte.
- cwnd trước khi phát hiện mất lớn hơn 20 SMSS.
- Receiver gửi đủ ba duplicate ACK cho cùng một điểm ACK.

Ngưỡng mới trong mô hình cổ điển:

\[
ssthresh = \max(FlightSize/2,\ 2 \times SMSS)
\]

\[
ssthresh = \max(10.000,\ 2.000) = 10.000\ bytes
\]

Phản ứng khác nhau:

| Thuật toán | Phản ứng sau duplicate ACK thứ ba |
|---|---|
| Tahoe | Truyền lại segment; cwnd = 1.000 byte; bắt đầu Slow Start |
| Reno | Truyền lại segment; cwnd = 10.000 + 3.000 = 13.000 byte trong Fast Recovery |
| NewReno | Vào Fast Recovery tương tự Reno; nếu ACK tiếp theo là partial ACK, tiếp tục phục hồi segment thiếu và giữ trạng thái recovery |

Các giá trị trên minh họa thuật toán cổ điển. Cách tính FlightSize, ssthresh và cwnd trong triển khai thực tế phải tuân theo đặc tả và thuật toán TCP đang dùng. Không nên lấy ví dụ này làm dự đoán chính xác cho mọi kernel hiện đại.

## 10. Khi có nhiều segment mất trong cùng một cửa sổ

Giả sử sender phát bốn segment liên tiếp A, B, C, D; B và D bị mất nhưng A và C đến receiver. Receiver có thể gửi ACK cộng dồn cho A và SACK block cho C nếu SACK đã được thương lượng.

- Tahoe truyền lại dữ liệu bị thiếu theo tín hiệu nhận được, nhưng sau mất gói quay lại Slow Start.
- Reno có thể phục hồi B khi nhận đủ duplicate ACK. Khi ACK xác nhận B nhưng vẫn chưa xác nhận D, Reno cổ điển có thể rời Fast Recovery và sau đó cần thêm tín hiệu để phục hồi D.
- NewReno nhận partial ACK cho B, tiếp tục ở trong Fast Recovery và truyền lại segment thiếu tiếp theo như D.
- SACK-based recovery có thể dùng SACK scoreboard để biết C đã đến và xác định rõ vùng B, D còn thiếu, nhờ đó phục hồi nhiều mất mát hiệu quả hơn.

NewReno và SACK không phải cùng một cơ chế. NewReno cải thiện việc diễn giải ACK cộng dồn; SACK là tùy chọn TCP cho phép receiver báo các block dữ liệu đã nhận ngoài điểm ACK cộng dồn. Một triển khai có thể hỗ trợ NewReno cùng SACK-based loss recovery.

## 11. Mất gói do timeout khác với mất gói do duplicate ACK

Ba thuật toán đều cần xử lý cả duplicate ACK lẫn RTO, nhưng ý nghĩa của hai tín hiệu khác nhau:

| Tín hiệu | Thông tin sender nhận được | Phản ứng điển hình |
|---|---|---|
| Ba duplicate ACK | Receiver tiếp tục nhận dữ liệu phía sau một khoảng trống | Fast Retransmit; Reno/NewReno vào Fast Recovery, Tahoe quay lại Slow Start |
| RTO hết hạn | Không nhận được ACK cần thiết trong khoảng thời gian chờ | Truyền lại; cập nhật ssthresh và giảm cwnd mạnh, thường về một SMSS trong mô hình cổ điển |

Nếu segment bị mất ở cuối flight và không còn segment phía sau, receiver không có dữ liệu ngoài thứ tự để tạo đủ duplicate ACK. Khi đó, sender có thể phải chờ RTO hoặc dùng cơ chế phát hiện mất hiện đại như Tail Loss Probe (TLP) và RACK nếu được hỗ trợ.

## 12. Vì sao các thuật toán hiện đại không chỉ dùng Tahoe/Reno?

Tahoe, Reno và NewReno là nền tảng lịch sử quan trọng, nhưng mạng hiện đại có tốc độ cao, RTT đa dạng, multipath, wireless loss và nhiều kiểu hàng đợi. Các thuật toán congestion control mới tìm cách khai thác băng thông tốt hơn và kiểm soát độ trễ theo mô hình khác nhau.

Một số ví dụ:

- **CUBIC:** dùng hàm tăng cwnd theo thời gian kể từ lần tắc nghẽn gần nhất; phổ biến trong Linux.
- **BBR:** ước lượng băng thông nút thắt và RTT tối thiểu để điều khiển tốc độ gửi và lượng dữ liệu đang bay.
- **RACK:** là cơ chế phát hiện mất gói dựa trên thời gian ACK và thứ tự truyền, không phải một congestion control thay thế Tahoe/Reno.
- **TLP:** thăm dò ở cuối flight để tạo thêm tín hiệu ACK khi có thể mất gói ở đuôi dữ liệu.
- **SACK-based recovery:** dùng các SACK block để phục hồi nhiều vùng dữ liệu thiếu hiệu quả hơn.

Cần phân biệt **thuật toán congestion control** với **thuật toán loss recovery**. CUBIC hoặc BBR quyết định cách điều khiển tốc độ/cửa sổ; NewReno, SACK, RACK và TLP liên quan đến việc phát hiện và phục hồi mất dữ liệu. Chúng có thể được kết hợp trong một TCP stack.

## 13. Quan sát thuật toán đang dùng trên Linux

Trên Linux, có thể xem congestion control mặc định:

~~~bash
sysctl net.ipv4.tcp_congestion_control
~~~

Liệt kê các thuật toán congestion control mà kernel hiện hỗ trợ:

~~~bash
sysctl net.ipv4.tcp_available_congestion_control
~~~

Xem thông tin của các socket TCP:

~~~bash
ss -ti
~~~

Tùy kernel và iproute2, lệnh ss -ti có thể hiển thị RTT, congestion window, retransmission, pacing rate và tên congestion control. Không phải mọi trường đều có trên mọi phiên bản.

Để bắt gói:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -w /tmp/tcp-variants.pcap 'tcp'
~~~

Một số display filter Wireshark hữu ích:

~~~text
tcp.analysis.duplicate_ack
tcp.analysis.fast_retransmission
tcp.analysis.retransmission
tcp.analysis.ack_rtt
tcp.options.sack
~~~

Packet capture có thể cho thấy duplicate ACK, retransmission và SACK block, nhưng không nhất thiết cho biết chính xác trạng thái nội bộ của thuật toán. Hãy kết hợp capture với lệnh ss -ti, bộ đếm TCP của kernel và log ứng dụng. Nếu cần so sánh hai thuật toán, giữ nguyên endpoint, đường truyền, kích thước dữ liệu và điều kiện thử nghiệm; thay đổi từng yếu tố để kết quả có thể diễn giải.

## 14. Thực nghiệm so sánh trong môi trường kiểm soát

Có thể dùng iperf3 để tạo luồng TCP giữa hai máy thử nghiệm. Trên máy nhận:

~~~bash
iperf3 -s
~~~

Trên máy gửi:

~~~bash
iperf3 -c 198.51.100.10 -t 60
~~~

Địa chỉ trên là ví dụ; thay bằng máy chủ thử nghiệm được phép sử dụng. Ghi lại throughput, retransmission, RTT và thông tin cwnd. Sau đó, nếu kernel hỗ trợ nhiều thuật toán, có thể thay đổi congestion control theo chính sách quản trị của môi trường thử nghiệm rồi lặp lại bài đo.

Trên Linux, lựa chọn congestion control có thể được đặt ở mức hệ thống hoặc theo socket bằng các cơ chế được kernel hỗ trợ. Thay đổi hệ thống ảnh hưởng đến nhiều kết nối; chỉ thực hiện trong môi trường kiểm soát và ghi lại cấu hình ban đầu.

Để tạo điều kiện có mất gói trong lab, có thể dùng công cụ mô phỏng mạng như tc netem trên một giao diện thử nghiệm:

~~~bash
sudo tc qdisc add dev eth0 root netem loss 1%
~~~

Lệnh này làm rơi ngẫu nhiên khoảng 1% packet ở giao diện được chỉ định và có thể ảnh hưởng toàn bộ lưu lượng đi qua giao diện đó. Chỉ chạy trong máy/lab được phép, không áp dụng lên giao diện sản xuất. Sau thử nghiệm, xóa quy tắc:

~~~bash
sudo tc qdisc del dev eth0 root
~~~

Một phép thử có ý nghĩa cần ghi nhận:

- Thuật toán congestion control đang dùng.
- RTT cơ sở và RTT khi có tải.
- Mức mất gói được mô phỏng và số retransmission quan sát được.
- Throughput trung bình và độ dao động.
- Cwnd/ssthresh nếu có thể quan sát.
- Số lần RTO so với Fast Retransmit/Fast Recovery.

Không nên kết luận thuật toán nào tốt nhất chỉ từ một lần chạy. Kết quả thay đổi theo RTT, băng thông, số luồng cạnh tranh, loại mất gói, kích thước buffer và phiên bản kernel.

## 15. Những hiểu lầm thường gặp

- **Tahoe không có Fast Retransmit:** không đúng. Tahoe có Fast Retransmit; điểm thiếu so với Reno là Fast Recovery.
- **Reno không truyền lại khi timeout:** không đúng. RTO vẫn là cơ chế phục hồi bắt buộc; Reno chỉ có thêm Fast Recovery khi nhận đủ duplicate ACK.
- **NewReno là thuật toán congestion control hoàn toàn khác Reno:** không chính xác. NewReno chủ yếu cải thiện cách Reno xử lý partial ACK và nhiều segment mất trong cùng một cửa sổ.
- **Ba duplicate ACK chắc chắn chứng minh mạng nghẽn:** không đúng. Đảo thứ tự hoặc gói đến muộn cũng có thể tạo duplicate ACK.
- **ssthresh bằng một nửa cwnd trong mọi trường hợp:** công thức cổ điển thường dựa trên FlightSize tại thời điểm phát hiện mất, với mức tối thiểu theo SMSS; chi tiết phụ thuộc đặc tả và thuật toán.
- **Fast Recovery làm cwnd trở lại mức cũ ngay lập tức:** không đúng. Reno/NewReno giảm cửa sổ và chỉ inflation tạm thời trong giai đoạn recovery.
- **CUBIC, BBR và NewReno là các lựa chọn cùng một loại:** không đúng. CUBIC/BBR là congestion control; NewReno là cải tiến loss recovery của Reno.
- **Mọi hệ điều hành hiện đại đều chạy Tahoe, Reno hoặc NewReno:** không đúng. Nhiều hệ thống mặc định dùng thuật toán khác, dù các thuật toán kinh điển vẫn hữu ích để học nguyên lý.

## 16. Ghi nhớ

- Tahoe, Reno và NewReno đều dùng cwnd, ssthresh, Slow Start, Congestion Avoidance và Fast Retransmit trong mô hình cổ điển.
- Tahoe phản ứng với mất gói bằng cách truyền lại rồi đặt cwnd về một SMSS để quay lại Slow Start; nó không có Fast Recovery.
- Reno bổ sung Fast Recovery sau ba duplicate ACK: giảm ssthresh, truyền lại segment, inflation cwnd tạm thời và deflation khi ACK mới xác nhận dữ liệu.
- Reno có thể xử lý kém hiệu quả khi nhiều segment bị mất trong cùng một cửa sổ vì partial ACK có thể làm nó rời recovery sớm.
- NewReno tiếp tục Fast Recovery khi nhận partial ACK và truyền lại các segment thiếu tiếp theo cho đến khi nhận full ACK.
- RTO khiến cả ba thuật toán giảm cwnd mạnh và quay lại Slow Start trong mô hình cổ điển.
- rwnd là flow control; cwnd là congestion control. Cửa sổ gửi hữu hiệu chịu giới hạn của cả hai.
- SACK bổ sung thông tin block đã nhận; NewReno xử lý partial ACK mà không cần SACK. Hai cơ chế có thể được kết hợp.
- CUBIC và BBR là các thuật toán congestion control hiện đại; RACK và TLP là cơ chế phát hiện/phục hồi mất gói.
- Khi phân tích, hãy xác định thuật toán đang dùng, loại tín hiệu mất gói, thay đổi cwnd/ssthresh và số lần retransmission thay vì suy luận chỉ từ throughput.

Khi so sánh TCP Tahoe, Reno và NewReno, hãy tập trung vào điều xảy ra sau duplicate ACK và partial ACK. Tahoe quay lại Slow Start, Reno duy trì một giai đoạn Fast Recovery cho một lần mất đơn giản, còn NewReno tiếp tục phục hồi khi nhiều segment trong cùng cửa sổ bị mất. Những khác biệt này giải thích cách TCP cân bằng giữa độ tin cậy, thông lượng và phản ứng với tắc nghẽn.
