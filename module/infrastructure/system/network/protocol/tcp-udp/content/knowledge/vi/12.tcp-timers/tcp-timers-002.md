# Tính RTO và lý do RTO khác RTT

TCP cần biết nên chờ bao lâu trước khi truyền lại dữ liệu chưa được xác nhận. Nếu chờ quá ngắn, TCP có thể truyền lại một segment vốn chỉ đang đi chậm; nếu chờ quá lâu, kết nối phục hồi mất packet chậm hơn. TCP giải quyết bài toán này bằng **Retransmission Timeout (RTO)**, được tính từ các phép đo **Round-Trip Time (RTT)** và độ biến thiên của chúng.

RTT là thời gian khứ hồi quan sát được cho một lần truyền và phản hồi. RTO là ngưỡng thời gian TCP dùng để quyết định khi nào một dữ liệu chưa được ACK cần truyền lại. RTO thường lớn hơn ước lượng RTT vì nó cộng thêm biên an toàn cho độ biến thiên và độ phân giải timer, đồng thời chịu các giới hạn tối thiểu/tối đa và cơ chế backoff.

## 1. Phân biệt RTT, SRTT, RTTVAR và RTO

| Thuật ngữ | Ý nghĩa | Vai trò |
| --- | --- | --- |
| RTT sample (`R`) | Thời gian từ lúc sender gửi một segment đủ điều kiện đo đến khi nhận ACK tương ứng | Một quan sát của đường truyền tại thời điểm đó |
| SRTT | Smoothed Round-Trip Time, RTT đã được làm mượt qua nhiều mẫu | Ước lượng độ trễ khứ hồi điển hình |
| RTTVAR | RTT Variation, ước lượng mức biến thiên của các mẫu quanh SRTT | Đo độ không ổn định của RTT |
| RTO | Retransmission Timeout | Khoảng chờ trước khi TCP truyền lại dữ liệu chưa được xác nhận |

RTT sample có thể thay đổi từ lần này sang lần khác do:

- Độ dài đường truyền và thời gian xử lý ở các router.
- Hàng đợi mạng tăng hoặc giảm khi tải thay đổi.
- Đường đi hai chiều không đối xứng.
- Receiver trì hoãn ACK hoặc gom ACK cho nhiều segment.
- Scheduling, tải CPU và thời điểm packet được xử lý tại hai endpoint.

Vì vậy, một RTT sample không phải một hằng số cố định của kết nối. SRTT làm mượt nhiều mẫu để tránh phản ứng quá mạnh với một phép đo đơn lẻ; RTTVAR giúp RTO thích ứng khi độ trễ dao động.

## 2. RTT được đo như thế nào?

Ở mức khái niệm, sender ghi lại thời điểm gửi một segment và đo khoảng thời gian đến khi nhận ACK xác nhận dữ liệu đó. Nếu segment được gửi lúc `10:00:00.000` và ACK tương ứng đến lúc `10:00:00.120`, RTT sample là `120 ms`.

```text
TCP sender                                TCP receiver
    |                                          |
    |--- DATA, Seq=1001 ---------------------->|
    |                                          |
    |<------------------------- ACK=1501 ------|
    |                                          |
    |  RTT sample = thời điểm ACK - thời điểm gửi
```

RTT bao gồm thời gian đi từ sender đến receiver, thời gian xử lý/đợi ACK ở receiver và thời gian ACK quay về sender. Đây là thời gian khứ hồi của một giao dịch TCP; nó không phải độ trễ một chiều thuần túy của đường đi.

Không phải ACK nào cũng tạo ra một RTT sample hợp lệ. ACK tích lũy có thể xác nhận nhiều segment cùng lúc, ACK có thể bị trì hoãn, và khi segment đã retransmit thì sender không dễ biết ACK đang xác nhận bản gửi nào. TCP cần quy tắc chọn mẫu để tránh làm sai lệch SRTT và RTO.

## 3. Công thức tính SRTT, RTTVAR và RTO

Thuật toán ước lượng RTO được mô tả trong RFC 6298. Khi có RTT sample đầu tiên `R`, khởi tạo:

\[
SRTT = R
\]

\[
RTTVAR = R/2
\]

\[
RTO = SRTT + \max(G, 4 \times RTTVAR)
\]

Trong đó `G` là độ phân giải của đồng hồ dùng cho timer. Thành phần `4 × RTTVAR` tạo biên an toàn lớn hơn khi RTT biến động; `max(G, ...)` tránh phần dự phòng nhỏ hơn độ phân giải timer.

Với RTT sample tiếp theo `R'`, cập nhật theo thứ tự:

\[
RTTVAR_{new} = (1-\beta)RTTVAR_{old} + \beta|SRTT_{old}-R'|
\]

\[
SRTT_{new} = (1-\alpha)SRTT_{old} + \alpha R'
\]

Sau đó tính lại:

\[
RTO = SRTT_{new} + \max(G, 4 \times RTTVAR_{new})
\]

Các hệ số thường dùng trong thuật toán RFC 6298 là:

- `alpha = 1/8` cho cập nhật SRTT.
- `beta = 1/4` cho cập nhật RTTVAR.

**Thứ tự cập nhật rất quan trọng:** RTTVAR phải dùng SRTT cũ trước khi SRTT được cập nhật bằng mẫu mới. Nếu dùng nhầm SRTT mới trong phép tính RTTVAR, kết quả sẽ khác thuật toán chuẩn.

## 4. Ví dụ tính RTO từng bước

Giả sử sender đã có các ước lượng:

- `SRTT_old = 100 ms`
- `RTTVAR_old = 20 ms`
- RTT sample mới `R' = 140 ms`
- Độ phân giải timer `G = 1 ms`

**Bước 1: cập nhật RTTVAR bằng SRTT cũ.**

\[
RTTVAR_{new} = (3/4)\times20 + (1/4)\times|100-140|
\]

\[
= 15 + 10 = 25\text{ ms}
\]

**Bước 2: cập nhật SRTT.**

\[
SRTT_{new} = (7/8)\times100 + (1/8)\times140
\]

\[
= 87.5 + 17.5 = 105\text{ ms}
\]

**Bước 3: tính RTO thô từ ước lượng mới.**

\[
RTO = 105 + \max(1,4\times25) = 205\text{ ms}
\]

Kết quả `205 ms` là giá trị tính từ công thức trước khi áp dụng giới hạn của thuật toán. RFC 6298 quy định RTO tối thiểu 1 giây cho thuật toán chuẩn; do đó, theo mức sàn này, RTO được dùng sẽ không nhỏ hơn 1 giây. Một số hệ thống có thể dùng chính sách timer riêng hoặc tối ưu khác; khi phân tích máy thực tế, cần xem hành vi và cấu hình của ngăn xếp TCP.

Ví dụ cho thấy RTO không đơn giản bằng RTT. Dù SRTT là `105 ms`, RTO thô là `205 ms` do có thêm biên dự phòng cho biến thiên RTT; mức sàn tiêu chuẩn còn có thể làm RTO thực tế lớn hơn nữa.

## 5. Vì sao RTO không bằng RTT?

RTT trả lời câu hỏi: **một lần gửi và nhận ACK vừa mất bao lâu?** RTO trả lời câu hỏi: **sender nên chờ bao lâu trước khi coi dữ liệu chưa được ACK là cần truyền lại?** Hai giá trị phục vụ hai mục đích khác nhau.

| Lý do | Ảnh hưởng đến RTO |
| --- | --- |
| RTT thay đổi theo thời gian | SRTT chỉ là ước lượng làm mượt, không dự đoán chính xác mọi lần ACK tiếp theo |
| Có biến thiên RTT | RTTVAR cộng biên dự phòng để tránh retransmit quá sớm |
| Timer có độ phân giải hữu hạn | `G` tạo mức dự phòng tối thiểu cho đồng hồ timer |
| Quy định mức sàn | RTO không được thấp hơn giới hạn tối thiểu của thuật toán được triển khai |
| Timeout liên tiếp | Exponential backoff làm thời gian chờ tăng sau mỗi lần hết hạn |

Nếu RTO đặt đúng bằng RTT đo gần nhất, chỉ một chút jitter, queueing hoặc delayed ACK cũng có thể khiến sender truyền lại dù segment đầu tiên vẫn đang trên đường đến. Retransmission thừa làm tăng tải mạng và có thể khiến congestion control giảm tốc độ gửi không cần thiết.

Ngược lại, RTO quá lớn khiến sender mất nhiều thời gian mới phát hiện dữ liệu thực sự bị mất. Việc làm mượt RTT, theo dõi biến thiên và áp dụng biên an toàn là cách cân bằng giữa hai rủi ro này.

## 6. RTO ban đầu, mức sàn và giới hạn timer

Khi chưa có RTT sample, sender chưa thể ước lượng SRTT và RTTVAR từ kết nối đó. RFC 6298 khuyến nghị dùng RTO ban đầu là `1 giây`. Sau khi có mẫu RTT hợp lệ, sender tính các ước lượng theo công thức và áp dụng giới hạn tối thiểu.

Các điểm quan trọng:

- RFC 6298 quy định RTO tối thiểu 1 giây cho thuật toán được mô tả; một số ngăn xếp có thể triển khai timer khác hoặc tối ưu riêng.
- RTO có thể bị giới hạn trên để tránh thời gian chờ tăng vô hạn.
- Độ phân giải timer `G` phụ thuộc cách hệ điều hành và kernel triển khai đồng hồ.
- RTO là timeout của TCP sender; nó không phải timeout ứng dụng, timeout firewall hay thời gian sống của kết nối.

Vì thế, không nên suy ra RTO thực tế chỉ từ một giá trị RTT hiển thị trong Wireshark. RTT là một phép đo quan sát được; RTO còn phụ thuộc lịch sử RTT, RTTVAR, mức sàn, timer resolution và trạng thái backoff.

## 7. Karn's algorithm: không lấy mẫu RTT mơ hồ

Khi sender retransmit một segment, ACK đến sau đó có thể xác nhận bản gửi đầu tiên hoặc bản gửi lại. Nếu không biết ACK thuộc lần gửi nào, phép đo RTT sẽ không chính xác.

Karn's algorithm tránh lấy RTT sample từ segment đã retransmit. Ví dụ:

1. Sender gửi segment ở `t=0`.
2. Không nhận ACK trong khoảng chờ, nên retransmit ở `t=1.0 s`.
3. ACK đến ở `t=1.2 s`.

ACK có thể phản hồi bản đầu tiên với RTT `1.2 s`, hoặc phản hồi bản retransmission với RTT `0.2 s`. Sender không thể phân biệt chắc chắn chỉ từ ACK thông thường, nên bỏ qua mẫu này khi cập nhật RTT theo Karn's algorithm.

TCP timestamps có thể giúp phân biệt các lần gửi trong những triển khai hỗ trợ đo RTT bằng timestamp. Dù vậy, không nên mặc định mọi capture hoặc mọi kết nối đều có đủ thông tin để suy ra RTT chính xác từ segment đã retransmit.

## 8. Điều gì xảy ra khi RTO hết hạn?

Nếu dữ liệu cũ nhất chưa được xác nhận vẫn outstanding khi RTO hết hạn, TCP retransmit dữ liệu đó. Sau timeout, RTO được tăng theo **exponential backoff** để tránh gửi lại quá dồn dập khi đường truyền đang gặp vấn đề.

Mô hình minh họa:

\[
RTO_{n+1}=2\times RTO_n
\]

Nếu RTO trước timeout đầu là 1 giây, các lần chờ kế tiếp có thể tăng theo chuỗi `2`, `4`, `8`, `16` giây, trước khi áp dụng giới hạn tối đa và retry policy của hệ thống. Đây là minh họa cho backoff; giá trị thực tế phụ thuộc ngăn xếp TCP.

```mermaid
flowchart TD
    A[Có dữ liệu chưa được ACK] --> B[Theo dõi RTO]
    B --> C{ACK tiến lên trước timeout?}
    C -->|Có| D[Cập nhật RTT nếu mẫu hợp lệ]
    D --> E[Cập nhật SRTT, RTTVAR và RTO]
    E --> F{Còn dữ liệu outstanding?}
    F -->|Có| B
    F -->|Không| G[Dừng timer]
    C -->|Không| H[RTO hết hạn]
    H --> I[Retransmit dữ liệu chưa xác nhận]
    I --> J[Backoff RTO]
    J --> B
```

Timeout retransmission khác fast retransmit. Fast retransmit có thể được kích hoạt bởi duplicate ACK trước khi RTO hết hạn; RTO là cơ chế dự phòng khi ACK không tiến lên trong khoảng thời gian chờ. Cả hai đều báo mất dữ liệu theo cách khác nhau và có thể dẫn đến điều chỉnh congestion control.

## 9. Quan sát RTT và RTO trong packet capture

Wireshark có thể ước lượng RTT từ thời điểm gửi segment đến ACK tương ứng. Giá trị này thường được trình bày trong TCP analysis hoặc các cột/field liên quan, nhưng không nhất thiết là RTO nội bộ của kernel.

Display filter hữu ích:

```text
# Một TCP stream cụ thể
tcp.stream eq 0

# Các lần truyền lại được Wireshark nhận diện
tcp.analysis.retransmission

# Fast retransmission
tcp.analysis.fast_retransmission

# Duplicate ACK
tcp.analysis.duplicate_ack
```

Khi phân tích:

1. Chọn đúng TCP stream và xác định chiều sender/receiver.
2. Chọn segment có payload và ACK tương ứng để đo RTT sample.
3. Không dùng mẫu từ segment đã retransmit nếu không thể xác định ACK thuộc lần gửi nào.
4. Tìm khoảng thời gian từ lần gửi ban đầu đến retransmission; đây là dấu hiệu về timeout thực tế, nhưng có thể bị ảnh hưởng bởi capture thiếu packet hoặc scheduling.
5. Quan sát các lần retransmission liên tiếp để nhận biết exponential backoff.
6. Phân biệt RTT sample nhìn thấy trong capture với RTO được kernel dùng nội bộ.

Trên Linux, có thể xem thông tin timer TCP khi kernel cung cấp:

```bash
# Xem kết nối TCP và timer
ss -tino

# Bắt lưu lượng của cổng cần phân tích
sudo tcpdump -nn -i any 'tcp port 443' -w rto-analysis.pcap
```

Capture tại một endpoint chỉ thể hiện packet đi qua điểm bắt gói đó. Nếu cần xác định packet dữ liệu hay ACK bị mất ở chiều nào, hãy capture ở cả hai đầu hoặc tại các điểm mạng trung gian.

## 10. Các dấu hiệu chẩn đoán thường gặp

| Quan sát | Diễn giải có thể có | Hướng kiểm tra |
| --- | --- | --- |
| RTT tăng nhưng chưa có retransmission | Queueing hoặc tải mạng làm phản hồi chậm | Theo dõi RTT theo thời gian, tải interface và hàng đợi |
| Retransmission xuất hiện ngay sau khoảng chờ ngắn | RTO có thể thấp so với độ trễ thực tế, hoặc capture thiếu packet | Đối chiếu timer kernel, RTT history và capture hai đầu |
| Nhiều retransmission với khoảng chờ tăng dần | RTO backoff khi ACK không quay về | Kiểm tra route, firewall, link loss và trạng thái peer |
| Wireshark thấy ACK đến sau retransmission | Có thể là spurious retransmission do ACK trễ hoặc packet reordering | Đối chiếu capture hai đầu, timestamp và DSACK nếu có |
| RTT sample ổn định nhưng RTO lớn | Mức sàn RTO hoặc backoff có thể đang áp dụng | Kiểm tra chính sách hệ điều hành và trạng thái retransmission trước đó |
| Ứng dụng timeout trước khi TCP retransmit xong | Deadline ứng dụng ngắn hơn thời gian phục hồi TCP | So sánh timeout ứng dụng, RTO và log socket |

Một quy trình khoanh vùng:

1. Xác định đúng luồng bằng địa chỉ IP, cổng và TCP stream.
2. Đo một số RTT sample hợp lệ, ghi rõ mẫu nào có retransmission hoặc delayed ACK.
3. Quan sát SRTT/RTTVAR/RTO nếu hệ điều hành cung cấp thông tin.
4. So sánh thời gian chờ trước retransmission với RTT và mức backoff dự kiến.
5. Capture hai chiều để xác định segment hay ACK bị mất, đến trễ hoặc bị lọc.
6. Đối chiếu với timeout ứng dụng và congestion control để xác định tác động tới người dùng.

## 11. Những điểm cần nhớ

- RTT là thời gian khứ hồi đo được; RTO là ngưỡng TCP chờ trước khi truyền lại dữ liệu chưa được ACK.
- SRTT là RTT đã làm mượt; RTTVAR biểu thị độ biến thiên của các mẫu RTT.
- RTO được tính từ SRTT cộng biên dự phòng dựa trên RTTVAR và độ phân giải timer.
- Khi cập nhật mẫu mới, phải tính RTTVAR bằng SRTT cũ trước khi cập nhật SRTT.
- RTO không bằng RTT vì mạng có jitter, delayed ACK, timer resolution, mức sàn và backoff.
- Karn's algorithm tránh dùng RTT sample mơ hồ từ segment đã retransmit.
- Khi RTO hết hạn, TCP truyền lại dữ liệu chưa được xác nhận và tăng thời gian chờ theo exponential backoff.
- Wireshark có thể giúp đo RTT và nhận diện retransmission; RTO nội bộ nên được đối chiếu với thông tin timer của hệ điều hành.
