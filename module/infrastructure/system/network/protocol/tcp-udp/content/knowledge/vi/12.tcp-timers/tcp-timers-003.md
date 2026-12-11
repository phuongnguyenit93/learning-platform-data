# Thuật toán Karn và mẫu RTT sau truyền lại

TCP dùng thời gian khứ hồi (RTT) để ước lượng khi nào cần truyền lại dữ liệu chưa được xác nhận. Nhưng khi một segment đã được truyền lại, ACK đến sau đó có thể xác nhận bản gửi đầu tiên hoặc bản truyền lại. Nếu sender không biết ACK tương ứng với lần gửi nào, phép đo RTT sẽ mơ hồ và có thể làm bộ định thời truyền lại (RTO) sai lệch.

**Thuật toán Karn** giải quyết vấn đề bằng cách không lấy mẫu RTT từ dữ liệu đã được truyền lại. Khi RTO hết hạn, TCP tăng thời gian chờ theo exponential backoff. Sau khi có mẫu RTT hợp lệ từ một segment không bị truyền lại, sender cập nhật bộ ước lượng RTT và tính lại RTO.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, tập trung vào TCP ACK, retransmission, RTT và các bộ định thời. Nội dung giúp hiểu vì sao một ACK sau retransmission không phải lúc nào cũng dùng được để đo RTT, cách Karn tránh mẫu sai và cách đọc dấu hiệu này trong packet capture.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt RTT, RTO và thời điểm một segment được xác nhận.
- Giải thích vì sao ACK sau retransmission có thể tạo ra mẫu RTT mơ hồ.
- Áp dụng quy tắc Karn: bỏ mẫu RTT gắn với dữ liệu đã truyền lại.
- Mô tả exponential backoff khi RTO liên tiếp hết hạn.
- Giải thích quan hệ giữa thuật toán Karn và bộ ước lượng SRTT/RTTVAR.
- Nhận biết cách TCP Timestamp có thể giúp phân biệt lần truyền.
- Đọc retransmission, ACK và thời gian trong Wireshark hoặc tcpdump.
- Tránh kết luận sai về RTT chỉ từ một ACK xuất hiện sau gói truyền lại.

## 1. RTT và RTO khác nhau thế nào?

**RTT (Round-Trip Time)** là thời gian từ lúc sender gửi một segment đến lúc nhận được ACK xác nhận dữ liệu tương ứng. RTT đo phản hồi của cả đường đi và xử lý ở hai đầu; nó không chỉ là thời gian lan truyền tín hiệu trên dây.

**RTO (Retransmission Timeout)** là khoảng thời gian TCP chờ ACK trước khi xem dữ liệu chưa được xác nhận là có thể đã mất và kích hoạt truyền lại. RTO được tính dựa trên ước lượng RTT và độ biến động của RTT, có thêm quy tắc giới hạn và backoff.

| Khái niệm | Ý nghĩa | Vai trò |
|---|---|---|
| RTT sample | Một phép đo thời gian khứ hồi quan sát được | Đầu vào cho bộ ước lượng RTT |
| SRTT | RTT được làm mượt (Smoothed RTT) | Ước lượng RTT hiện tại |
| RTTVAR | Ước lượng độ biến động RTT | Thể hiện mức dao động của các mẫu |
| RTO | Thời gian chờ trước khi retransmit | Kích hoạt truyền lại khi ACK chưa đến |
| Exponential backoff | Tăng RTO theo cấp số nhân sau timeout | Tránh retransmit quá dồn dập khi mạng đang gặp sự cố |

RTT là số đo quan sát được. RTO là quyết định của TCP dựa trên các số đo và quy tắc giao thức. Không nên dùng hai thuật ngữ thay thế cho nhau.

## 2. Vì sao retransmission làm mẫu RTT mơ hồ?

Giả sử sender gửi một segment có sequence number 1000 và payload 1000 byte. Byte tiếp theo được mong đợi là 2000, vì vậy ACK tích lũy xác nhận segment này thường mang acknowledgment number 2000.

Sender không nhận được ACK trong thời hạn RTO nên truyền lại cùng dải byte:

~~~text
Sender                                      Receiver
  |                                            |
  |---- Segment Seq=1000, Len=1000 ----------->|
  |                                            |
  |       (ACK chưa đến sender)                |
  |                                            |
  |---- Retransmit Seq=1000, Len=1000 -------->|
  |                                            |
  |<--- ACK=2000 ------------------------------|
  |                                            |
~~~

ACK=2000 cho biết receiver đã nhận liên tục dữ liệu đến byte 1999. Nhưng nếu không có cách phân biệt lần gửi, sender không biết ACK này đến sau khi receiver nhận:

- Segment đầu tiên, rồi ACK của nó bị trễ trên đường về; hay
- Segment truyền lại, sau khi segment đầu tiên bị mất.

Hai trường hợp cho ra cùng acknowledgment number. Nếu sender lấy thời điểm ACK trừ thời điểm gửi lại, nó có thể tính RTT quá ngắn trong trường hợp ACK thực ra xác nhận bản gửi đầu tiên. Nếu lấy thời điểm ACK trừ lần gửi đầu, nó có thể tính RTT quá dài nếu ACK thực ra xác nhận bản truyền lại.

### Ví dụ với mốc thời gian

Giả sử:

- `t_0 = 0` ms: sender gửi segment lần đầu.
- `t_1 = 1000` ms: RTO hết hạn; sender truyền lại segment.
- `t_2 = 1100` ms: ACK xác nhận dải byte đó đến sender.

Có hai cách diễn giải:

| ACK xác nhận lần gửi nào? | RTT tính được |
|---|---:|
| Bản gửi đầu tiên | `t_2 - t_0 = 1100` ms |
| Bản truyền lại | `t_2 - t_1 = 100` ms |

Cùng một ACK nhưng có thể cho hai mẫu RTT rất khác nhau. Không có đủ thông tin để chọn đúng một trong hai, nên mẫu đó không an toàn để cập nhật RTT estimator.

Đây là vấn đề **ambiguity** (nhập nhằng) mà thuật toán Karn xử lý.

## 3. Quy tắc Karn

Quy tắc cốt lõi của Karn là:

> Không lấy mẫu RTT từ một segment đã được truyền lại.

Khi sender retransmit một segment vì timeout hoặc một cơ chế phát hiện mất gói khác, ACK xác nhận dải byte đó không được dùng để đo RTT nếu không thể xác định nó xác nhận lần truyền nào.

Sender tiếp tục lấy mẫu từ các segment mới, chưa từng bị retransmit. Khi có một mẫu hợp lệ, bộ ước lượng RTT có thể được cập nhật và RTO được tính lại.

### Ví dụ chuỗi gửi

~~~text
Thời gian     Sự kiện                         Lấy mẫu RTT?
----------------------------------------------------------------
0 ms          Gửi segment A lần đầu           Có thể đo
100 ms        Gửi segment B lần đầu           Có thể đo
...           Segment A hết RTO               Không phải mẫu
...           Retransmit segment A            Không
...           ACK xác nhận A đến              Bỏ mẫu vì nhập nhằng
...           Gửi segment C mới               Có thể đo
...           ACK xác nhận C đến              Dùng mẫu RTT hợp lệ
~~~

Một segment mới không bị truyền lại vẫn có thể cung cấp mẫu RTT hợp lệ, kể cả khi trước đó một segment khác trong cùng kết nối đã bị retransmit. Điều cần tránh là lấy mẫu từ chính dữ liệu có nhiều lần truyền mà ACK không phân biệt được.

### ACK tích lũy cần được đọc cẩn thận

TCP ACK thường tích lũy. Một ACK có thể xác nhận nhiều segment liên tiếp, trong đó có cả dữ liệu đã retransmit và dữ liệu mới. Nếu không xác định được dải byte nào tạo nên mẫu RTT và lần truyền tương ứng, không nên tự chọn một timestamp rồi coi đó là RTT chắc chắn.

Trong thực tế, TCP implementation quản lý trạng thái truyền và đo RTT theo quy tắc của ngăn xếp. Khi phân tích bằng capture, người đọc cần áp dụng cùng nguyên tắc thận trọng: ACK tiến lên không đồng nghĩa có thể đo RTT cho mọi segment trước đó.

## 4. Exponential backoff khi RTO hết hạn

Karn đi cùng quy tắc tăng thời gian chờ khi timeout lặp lại. Nếu RTO hết hạn và sender retransmit, RTO được tăng theo cấp số nhân, thường bằng cách nhân đôi giá trị hiện tại trước lần chờ tiếp theo.

Ví dụ minh họa với RTO ban đầu là 1 giây:

| Lần timeout | RTO dùng cho khoảng chờ tiếp theo |
|---|---:|
| Ban đầu | 1 giây |
| Timeout lần 1 | 2 giây |
| Timeout lần 2 | 4 giây |
| Timeout lần 3 | 8 giây |
| Timeout lần 4 | 16 giây |

Các giá trị trên minh họa cơ chế nhân đôi. RTO thực tế chịu giới hạn tối thiểu/tối đa và chính sách của hệ điều hành. Không phải mọi hệ thống đều bắt đầu ở đúng 1 giây hoặc giữ cùng một giới hạn.

### Vì sao phải backoff?

Nếu mạng đang mất gói hoặc quá tải, sender retransmit liên tục với khoảng chờ ngắn có thể làm tình trạng tệ hơn:

- Tăng tải trên đường truyền vốn đã không ổn định.
- Tạo thêm queueing và cạnh tranh tài nguyên.
- Làm tăng số bản sao của cùng dữ liệu trong mạng.
- Gây thêm áp lực xử lý cho receiver và thiết bị trung gian.

Exponential backoff làm các lần retransmission thưa dần khi chưa có phản hồi. Khi sender nhận được ACK phù hợp và có mẫu RTT mới hợp lệ, RTO có thể được tính lại từ RTT estimator theo quy tắc TCP.

### Fast retransmit không đồng nghĩa RTO timeout

Fast retransmit thường được kích hoạt khi sender nhận đủ duplicate ACK hoặc tín hiệu mất gói tương đương. Đây là cơ chế phát hiện mất gói sớm, không phải việc RTO hết hạn. Vì vậy, không nên suy luận rằng mỗi fast retransmit đều làm RTO nhân đôi. Quy tắc backoff gắn với retransmission timeout; thuật toán congestion control có thể điều chỉnh cửa sổ theo fast retransmit riêng.

## 5. Bộ ước lượng RTT: SRTT và RTTVAR

TCP không dùng một RTT sample duy nhất để đặt RTO. RTT thay đổi theo tải mạng, đường đi, hàng đợi và cách receiver gửi ACK. Một bộ ước lượng làm mượt giúp tránh thay đổi RTO quá mạnh theo một mẫu riêng lẻ.

Cách tính thường được mô tả bằng thuật toán Jacobson/Karels và được chuẩn hóa trong RFC 6298.

Ký hiệu:

- `R`: RTT sample hợp lệ mới.
- `SRTT`: ước lượng RTT đã làm mượt.
- `RTTVAR`: ước lượng độ biến động RTT.
- `G`: độ phân giải đồng hồ timer.
- `RTO`: retransmission timeout.

### Mẫu RTT hợp lệ đầu tiên

Với mẫu đầu tiên `R`:

\[
SRTT = R
\]

\[
RTTVAR = \frac{R}{2}
\]

\[
RTO = SRTT + \max(G, 4 \times RTTVAR)
\]

### Các mẫu tiếp theo

Với mẫu RTT mới `R'`, các hệ số khuyến nghị phổ biến là:

\[
\alpha = \frac{1}{8}, \qquad \beta = \frac{1}{4}
\]

Cập nhật RTTVAR bằng SRTT cũ trước:

\[
RTTVAR = (1-\beta)RTTVAR +
\beta |SRTT_{\text{old}} - R'|
\]

Sau đó cập nhật SRTT:

\[
SRTT = (1-\alpha)SRTT_{\text{old}} + \alpha R'
\]

RTO được tính:

\[
RTO = SRTT + \max(G, 4 \times RTTVAR)
\]

Thứ tự cập nhật quan trọng: RTTVAR dùng giá trị SRTT cũ, rồi mới cập nhật SRTT.

### Ví dụ số đơn giản

Giả sử RTT sample hợp lệ đầu tiên là 100 ms và timer resolution nhỏ hơn 50 ms:

\[
SRTT = 100 \text{ ms}
\]

\[
RTTVAR = 50 \text{ ms}
\]

\[
RTO = 100 + 4 \times 50 = 300 \text{ ms}
\]

Nếu mẫu tiếp theo là 120 ms:

\[
RTTVAR = 0.75 \times 50 + 0.25 \times |100-120|
= 42.5 \text{ ms}
\]

\[
SRTT = 0.875 \times 100 + 0.125 \times 120
= 102.5 \text{ ms}
\]

\[
RTO = 102.5 + 4 \times 42.5
= 272.5 \text{ ms}
\]

Đây là phép tính minh họa estimator, không phải khuyến nghị đặt RTO thực tế ở mức 272,5 ms. RFC 6298 quy định các yêu cầu về làm tròn, giá trị tối thiểu và hành vi triển khai; nhiều hệ điều hành có thể áp dụng giới hạn hoặc tối ưu riêng.

Theo RFC 6298, RTO tính được được làm tròn lên tối thiểu 1 giây; implementation có thể chọn giá trị lớn hơn. Vì vậy, kết quả số học của estimator không nhất thiết là giá trị RTO cuối cùng mà hệ điều hành sử dụng.

## 6. Karn và Jacobson/Karels bổ sung cho nhau

Hai cơ chế giải quyết hai phần khác nhau của cùng vấn đề:

| Cơ chế | Vấn đề xử lý | Cách làm |
|---|---|---|
| Karn's algorithm | RTT sample mơ hồ sau retransmission | Bỏ mẫu từ segment đã truyền lại |
| Exponential backoff | Timeout lặp khi chưa nhận ACK | Tăng RTO theo cấp số nhân |
| Jacobson/Karels estimator | RTT thay đổi theo thời gian | Làm mượt SRTT và ước lượng RTTVAR |
| RFC 6298 RTO rules | Cách kết hợp estimator và timeout trong TCP | Đưa ra quy tắc tính, khởi tạo, backoff và giới hạn RTO |

Karn không tự tính RTO. Nó quyết định mẫu nào không được đưa vào RTT estimator. Jacobson/Karels tính SRTT và RTTVAR từ các mẫu hợp lệ. Exponential backoff điều chỉnh thời gian chờ khi RTO hết hạn.

Một cách nhớ:

1. Chỉ đo RTT khi biết rõ lần truyền nào được ACK xác nhận.
2. Nếu timeout, retransmit và tăng thời gian chờ theo backoff.
3. Khi có mẫu RTT hợp lệ, cập nhật estimator và tính lại RTO.

## 7. TCP Timestamps có thể giảm nhập nhằng như thế nào?

TCP có tùy chọn **Timestamp** được thương lượng trong SYN/SYN-ACK. Segment có thể mang:

- **TSval:** timestamp do bên gửi đưa vào segment.
- **TSecr:** timestamp mà bên nhận echo lại từ segment đã nhận.

Nếu sender dùng timestamp echo để đo RTT, nó có thể nhận biết ACK đang phản ánh lần truyền nào của dữ liệu. Ví dụ, bản gửi đầu tiên và bản retransmit có TSval khác nhau; TSecr echo lại giá trị tương ứng giúp phân biệt.

~~~text
Sender                                      Receiver
  |                                            |
  |-- Seq=1000, TSval=10 --------------------->|
  |                                            |
  |-- Retransmit Seq=1000, TSval=20 ---------->|
  |                                            |
  |<-- ACK=2000, TSecr=20 ---------------------|
  |                                            |
  | Có thể gắn ACK với lần gửi TSval=20        |
~~~

Timestamp không tự động loại bỏ mọi khó khăn đo RTT. Hai đầu phải thương lượng và sử dụng tùy chọn phù hợp; capture cần thấy các trường timestamp và implementation phải áp dụng quy tắc echo đúng. Nếu không có thông tin đủ để phân biệt lần gửi, nguyên tắc an toàn của Karn vẫn là bỏ mẫu mơ hồ.

TCP Timestamp còn có mục đích khác như hỗ trợ PAWS (Protection Against Wrapped Sequences). Không nên nhầm timestamp option với việc đồng hồ hai máy đã được đồng bộ theo thời gian thực; TSval là giá trị timestamp của TCP, không phải bằng chứng hai host dùng cùng múi giờ hay cùng đồng hồ wall-clock.

## 8. Cách đọc retransmission và RTT trong Wireshark

Chọn đúng TCP stream, rồi theo dõi sequence number, acknowledgment number và timestamp theo thứ tự thời gian.

Các display filter hữu ích:

- `tcp.analysis.retransmission` — segment được Wireshark nhận diện là retransmission.
- `tcp.analysis.fast_retransmission` — segment được phân tích là fast retransmission.
- `tcp.analysis.duplicate_ack` — duplicate ACK.
- `tcp.analysis.ack_rtt` — trường thời gian ACK do Wireshark phân tích.
- `tcp.options.timestamp` — segment có TCP Timestamp option nếu phiên bản hỗ trợ trường này.
- `tcp.stream == 0` — giới hạn vào stream đã xác định.

Tên trường timestamp chi tiết có thể khác theo phiên bản Wireshark. Có thể mở TCP Options trong Packet Details để xem TSval và TSecr, hoặc dùng autocomplete của Display Filter để tìm field tương ứng.

### Quy trình phân tích

1. Xác định segment dữ liệu đầu tiên và dải sequence number của nó.
2. Xác định thời điểm segment được gửi lại và lý do Wireshark nhận diện retransmission.
3. Tìm ACK tiến lên để xác nhận dải byte đó.
4. Kiểm tra ACK có thể xác nhận bản đầu hoặc bản retransmit hay không.
5. Nếu không phân biệt được lần gửi, không dùng thời gian này làm RTT sample chắc chắn.
6. Tìm segment mới chưa bị retransmit và ACK tương ứng để quan sát mẫu RTT hợp lệ.
7. Nếu có TCP Timestamp, so sánh TSval/TSecr để xem implementation có thể phân biệt lần truyền không.

Wireshark có thể ước lượng ACK RTT từ packet capture, nhưng kết quả phụ thuộc điểm capture, gói bị thiếu, offload, thứ tự capture và cách công cụ ghép segment với ACK. Trường ACK RTT không có nghĩa mọi giá trị hiển thị đều là mẫu mà TCP stack thực sự đã dùng cho RTO.

## 9. Quan sát bằng tcpdump và công cụ hệ điều hành

Có thể lưu một TCP flow để phân tích chi tiết:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w karn-rtt.pcap 'host 192.0.2.10 and tcp'
~~~

Địa chỉ `192.0.2.10` thuộc dải dành cho tài liệu; thay bằng địa chỉ máy thử nghiệm trong môi trường được phép. Mở file capture trong Wireshark và lọc theo stream.

Trên Linux, `ss -ti` có thể hiển thị một số thống kê TCP nội bộ tùy kernel và phiên bản iproute2, chẳng hạn RTT, RTO, retransmission, congestion window và trạng thái kết nối:

~~~bash
ss -ti
~~~

Các giá trị trong `ss` phản ánh trạng thái của TCP stack tại thời điểm lấy mẫu. Chúng có thể khác với RTT được suy ra từ capture vì capture đo thời gian ở một điểm quan sát, còn TCP stack dùng các quy tắc lấy mẫu riêng.

Khi điều tra timeout lặp, nên ghi nhận:

- RTT và RTO được báo bởi hệ điều hành.
- Số lần retransmission.
- Khoảng thời gian giữa các lần timeout.
- Sequence number của segment được gửi lại.
- ACK/SACK quay về sau mỗi lần gửi.
- TCP Timestamp option có được thương lượng và sử dụng không.

## 10. Ví dụ điều tra một kết nối có RTO lặp

Một ứng dụng truyền dữ liệu đến server. Capture cho thấy một segment được gửi, sau đó retransmit, rồi lại retransmit sau một khoảng thời gian dài hơn.

Có thể diễn giải:

- Sender chưa nhận ACK xác nhận dải byte đang chờ.
- Timeout đầu tiên kích hoạt retransmission.
- RTO được backoff, nên lần chờ tiếp theo dài hơn.
- ACK đến sau retransmission có thể xác nhận bản đầu hoặc bản gửi lại; nếu không phân biệt được, mẫu RTT tương ứng bị bỏ theo Karn.
- Một ACK hợp lệ cho segment mới, chưa retransmit, có thể giúp estimator cập nhật SRTT/RTTVAR và tính lại RTO.

### Không kết luận mạng chậm chỉ từ RTO lớn

RTO lớn sau nhiều timeout có thể là hệ quả của exponential backoff, không nhất thiết là RTT thực tế đã tăng đến cùng mức đó. Cần phân biệt:

- RTT sample quan sát được.
- SRTT và RTTVAR trong TCP stack.
- RTO hiện tại sau backoff.
- Thời gian thực tế giữa các packet retransmission.

Nếu chỉ nhìn khoảng cách giữa hai retransmission rồi gọi đó là RTT, kết luận sẽ sai.

## 11. Những giới hạn khi phân tích capture

Một packet capture có thể không quan sát được mọi segment hoặc ACK. Ví dụ:

- Capture bắt đầu sau khi kết nối đã hoạt động.
- Gói bị drop ngay tại máy capture hoặc NIC.
- Capture ở một phía nên không thấy chiều ACK đầy đủ.
- TSO/GSO/GRO làm thay đổi cách packet được biểu diễn ở host.
- Packet timestamp có độ phân giải hoặc độ chính xác hạn chế.
- NAT, proxy hoặc load balancer tạo các TCP leg riêng biệt.
- TCP Timestamp option không được thương lượng hoặc bị thiết bị trung gian xử lý không như mong đợi.

Để đánh giá RTT và Karn đáng tin cậy hơn:

1. Bắt gói ở sender và receiver nếu có thể.
2. Đồng bộ thời gian capture nếu cần so sánh hai máy; lưu ý timestamp phần cứng và đồng hồ host có thể khác nhau.
3. Xác định đúng TCP stream và dải sequence number.
4. Phân biệt retransmission do timeout với fast retransmit.
5. Không lấy mẫu từ segment đã retransmit nếu ACK không phân biệt được lần gửi.
6. Đối chiếu capture với thống kê TCP stack như `ss -ti`.

## 12. Những nhầm lẫn thường gặp

- **“ACK sau retransmission luôn đo được RTT của bản gửi lại.”** Sai. ACK có thể xác nhận bản đầu tiên bị trễ; nếu không phân biệt được, mẫu RTT mơ hồ.
- **“Karn bỏ qua mọi RTT sample trong kết nối sau khi có một retransmission.”** Sai. Quy tắc bỏ mẫu áp dụng cho dữ liệu đã retransmit và ACK mơ hồ; segment mới chưa retransmit vẫn có thể cung cấp mẫu hợp lệ.
- **“Exponential backoff nghĩa RTT đã tăng gấp đôi.”** Sai. Backoff tăng RTO sau timeout; nó không phải phép đo RTT mới.
- **“Fast retransmit luôn nhân đôi RTO.”** Sai. Fast retransmit được kích hoạt bởi tín hiệu mất gói sớm, không đồng nghĩa retransmission timeout đã hết hạn.
- **“ACK number giống nhau chứng minh ACK thuộc cùng một lần gửi.”** Sai. ACK tích lũy xác nhận dải byte; cùng ACK number có thể xuất hiện sau bản gửi đầu hoặc bản retransmit.
- **“RTO và RTT là một giá trị.”** Sai. RTT là mẫu/ước lượng thời gian khứ hồi; RTO là thời hạn chờ ACK trước retransmission.
- **“TCP Timestamp là đồng hồ thời gian thực đã đồng bộ giữa hai máy.”** Sai. TSval/TSecr là giá trị timestamp của TCP dùng cho mục đích giao thức, không bảo đảm đồng bộ wall-clock.
- **“RTO càng lớn thì đường truyền càng chậm.”** Chưa đủ căn cứ. RTO có thể lớn do backoff sau các lần timeout.
- **“Wireshark hiển thị ACK RTT nghĩa là TCP stack đã dùng đúng mẫu đó.”** Sai. Wireshark suy luận từ capture; TCP stack có thể áp dụng quy tắc Karn và estimator riêng.

## 13. Tự kiểm tra

**Câu 1:** Vì sao ACK đến sau retransmission có thể tạo mẫu RTT mơ hồ?

**Trả lời:** ACK tích lũy xác nhận byte đã nhận nhưng không nhất thiết cho biết nó xác nhận bản gửi đầu tiên hay bản retransmit. Hai cách diễn giải cho thời gian RTT khác nhau.

**Câu 2:** Quy tắc chính của Karn là gì?

**Trả lời:** Không lấy mẫu RTT từ segment đã được truyền lại nếu không thể xác định ACK thuộc lần truyền nào.

**Câu 3:** Sender có thể lấy mẫu RTT từ segment mới sau khi một segment trước đó bị retransmit không?

**Trả lời:** Có. Nếu segment mới chưa từng retransmit và ACK tương ứng xác nhận nó rõ ràng, mẫu RTT đó có thể được dùng.

**Câu 4:** Exponential backoff thay đổi đại lượng nào?

**Trả lời:** Nó tăng RTO sau khi retransmission timeout hết hạn, thường nhân đôi thời gian chờ cho lần thử tiếp theo. Nó không khẳng định RTT thực đã tăng gấp đôi.

**Câu 5:** SRTT và RTTVAR được dùng để làm gì?

**Trả lời:** SRTT làm mượt ước lượng RTT; RTTVAR ước lượng độ biến động. TCP kết hợp chúng để tính RTO có khoảng dự phòng phù hợp.

**Câu 6:** TCP Timestamp giúp giảm nhập nhằng như thế nào?

**Trả lời:** Timestamp echo có thể cho sender biết lần truyền nào được receiver phản hồi, nếu tùy chọn đã được thương lượng và implementation sử dụng TSval/TSecr để đo RTT.

## Ghi nhớ

Sau retransmission, ACK có thể xác nhận bản gửi đầu tiên hoặc bản gửi lại. Nếu không thể phân biệt, thuật toán Karn yêu cầu bỏ mẫu RTT đó. Khi RTO hết hạn, TCP retransmit và tăng RTO theo exponential backoff để tránh gửi quá dồn dập. Các mẫu RTT hợp lệ được đưa vào estimator SRTT/RTTVAR để tính RTO mới. TCP Timestamp có thể giúp phân biệt lần truyền qua TSval/TSecr, nhưng chỉ khi hai đầu thương lượng và sử dụng tùy chọn phù hợp. Khi đọc capture, hãy tách RTT sample, RTO và khoảng cách giữa các lần retransmission; chúng là những đại lượng khác nhau.

