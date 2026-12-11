# Fast Recovery và quan hệ với cửa sổ tắc nghẽn

TCP cần phản ứng khi phát hiện dữ liệu có thể đã bị mất trên đường truyền. Nếu chờ đến khi bộ định thời truyền lại hết hạn, kết nối có thể phải dừng gửi trong một khoảng thời gian đáng kể. **Fast Retransmit** cho phép bên gửi truyền lại segment bị nghi ngờ mất khi nhận đủ ACK lặp. Ngay sau đó, **Fast Recovery** điều chỉnh tốc độ gửi và cửa sổ tắc nghẽn để kết nối tiếp tục sử dụng đường truyền trong lúc phục hồi.

Fast Recovery gắn trực tiếp với **Congestion Window (cwnd)**, biến trạng thái do bên gửi TCP duy trì để giới hạn lượng dữ liệu chưa được xác nhận đang lưu thông trên mạng. Trong thuật toán TCP Reno cổ điển, khi phát hiện mất gói qua ba duplicate ACK, bên gửi giảm ngưỡng tắc nghẽn, truyền lại dữ liệu thiếu và tạm thời điều chỉnh cwnd. Khi ACK xác nhận dữ liệu mới đến, cwnd được đưa về mức phù hợp để tiếp tục congestion avoidance.

Trong module NETWORK_PROTOCOL_TCP_UDP, TCP cung cấp luồng byte tin cậy và điều khiển tắc nghẽn để tránh làm quá tải mạng. Bài học này giải thích Fast Retransmit, Fast Recovery và cách cwnd thay đổi khi mất gói. Các thuật toán TCP hiện đại có thể dùng cơ chế phát hiện và phục hồi khác nhau; ví dụ Reno giúp xây dựng nền tảng để hiểu nguyên lý, không phải mô tả duy nhất cho mọi hệ điều hành.

## 1. Vì sao TCP cần Fast Recovery?

Khi truyền dữ liệu, TCP có thể gửi nhiều segment trước khi nhận ACK. Lượng dữ liệu đã gửi nhưng chưa được xác nhận gọi là **FlightSize** hoặc dữ liệu đang bay. Cửa sổ tắc nghẽn cwnd giới hạn lượng dữ liệu mà bên gửi được phép đưa vào mạng; cửa sổ nhận rwnd giới hạn lượng dữ liệu mà bên nhận có thể tiếp nhận.

Giới hạn gửi thực tế chịu ảnh hưởng bởi cả hai cửa sổ:

\[
SendWindow \approx \min(cwnd,\ rwnd)
\]

Lượng dữ liệu mới có thể gửi thêm còn phụ thuộc vào FlightSize:

\[
Available \approx \max(0,\ \min(cwnd,\ rwnd)-FlightSize)
\]

Các biểu thức trên là mô hình khái quát. Việc gửi thực tế còn phụ thuộc dữ liệu ứng dụng đang chờ, pacing, quy tắc ACK và thuật toán TCP đang chạy.

Nếu một segment bị mất nhưng các segment phía sau vẫn đến, bên nhận tiếp tục gửi ACK cho byte đầu tiên còn thiếu. Nhiều ACK lặp lại cùng một giá trị có thể cho bên gửi biết rằng dữ liệu phía sau đang đến nhưng có một khoảng trống trong luồng.

Fast Retransmit tận dụng tín hiệu đó để gửi lại phần dữ liệu bị nghi ngờ mất mà không phải đợi RTO. Fast Recovery điều chỉnh cwnd để TCP không phải quay về trạng thái gửi tối thiểu trong mọi trường hợp có mất gói. Nó giúp duy trì một phần dữ liệu đang bay và tiếp tục tận dụng ACK đến từ phía nhận.

## 2. Phân biệt cwnd, rwnd, ssthresh và FlightSize

Các khái niệm này thường xuất hiện cùng nhau trong phân tích TCP nhưng có vai trò khác nhau:

| Biến | Ai quyết định? | Vai trò |
|---|---|---|
| **cwnd** (Congestion Window) | Bên gửi TCP, theo thuật toán điều khiển tắc nghẽn | Giới hạn lượng dữ liệu chưa ACK mà bên gửi được phép duy trì trên mạng |
| **rwnd** (Receive Window) | Bên nhận quảng bá trong TCP header | Giới hạn lượng dữ liệu bên nhận có thể tiếp nhận mà không làm tràn bộ đệm |
| **ssthresh** (Slow Start Threshold) | Bên gửi cập nhật khi thay đổi pha điều khiển tắc nghẽn | Ngưỡng phân biệt vùng Slow Start và Congestion Avoidance trong các thuật toán dùng ngưỡng này |
| **FlightSize** | Bên gửi tính từ dữ liệu đã gửi nhưng chưa được xác nhận | Lượng dữ liệu thực tế đang chờ ACK |
| **SMSS** (Sender Maximum Segment Size) | Từ MSS và cấu hình gửi của bên gửi | Kích thước dữ liệu tối đa mà bên gửi thường đưa vào một segment |

**Flow control** và **congestion control** không phải cùng một cơ chế. rwnd bảo vệ bộ đệm của máy nhận; cwnd giúp điều tiết lượng dữ liệu trên đường mạng để hạn chế nghẽn. Nếu rwnd nhỏ hơn cwnd, bên gửi bị giới hạn bởi khả năng nhận. Nếu cwnd nhỏ hơn rwnd, bên gửi bị giới hạn bởi thuật toán điều khiển tắc nghẽn.

ssthresh cũng không phải cửa sổ gửi hiện tại. Nó là ngưỡng dùng trong một số thuật toán để chuyển từ Slow Start sang Congestion Avoidance. Trong Fast Recovery cổ điển, ssthresh thường được cập nhật khi phát hiện mất gói và cwnd được điều chỉnh quanh ngưỡng này.

## 3. Từ duplicate ACK đến Fast Retransmit

ACK cộng dồn của TCP cho biết byte tiếp theo mà bên nhận đang chờ. Giả sử bên nhận đã nhận liên tục đến byte 4999, nên gửi ACK bằng 5000. Nếu segment bắt đầu ở byte 6000 đến trước, bên nhận vẫn thiếu byte 5000 đến 5999. Nó có thể gửi lại ACK 5000 để báo khoảng trống.

Nếu nhiều segment phía sau tiếp tục đến, bên nhận có thể tạo thêm duplicate ACK:

~~~text
Bên gửi phát:
  Seq=4000, Len=1000
  Seq=5000, Len=1000   <- segment này bị mất
  Seq=6000, Len=1000
  Seq=7000, Len=1000
  Seq=8000, Len=1000

Bên nhận quan sát:
  Nhận [4000,5000)       -> ACK=5000
  Nhận [6000,7000)       -> ACK=5000 (duplicate ACK)
  Nhận [7000,8000)       -> ACK=5000 (duplicate ACK)
  Nhận [8000,9000)       -> ACK=5000 (duplicate ACK)
~~~

Trong TCP Reno truyền thống, khi bên gửi nhận ba duplicate ACK phù hợp cho cùng điểm ACK, nó thực hiện **Fast Retransmit**: truyền lại segment được cho là chứa byte đầu tiên còn thiếu. Bên gửi không phải chờ retransmission timeout.

Ba duplicate ACK là ngưỡng quen thuộc của thuật toán cổ điển, không phải quy tắc duy nhất của mọi triển khai TCP. Các thuật toán hiện đại có thể kết hợp SACK, timestamp, thời gian đến của ACK và bộ định thời để nhận diện mất gói theo cách khác.

Duplicate ACK cũng không chứng minh tuyệt đối segment đã mất. Một segment có thể chỉ bị chậm hoặc bị đảo thứ tự. Nếu segment gốc đến ngay sau khi bên gửi đã truyền lại, bên nhận có thể thấy dữ liệu trùng. TCP dùng Sequence Number để không giao cùng byte hai lần cho ứng dụng.

## 4. Fast Recovery trong TCP Reno cổ điển

Trong Reno cổ điển, Fast Recovery thường bắt đầu ngay sau khi Fast Retransmit được kích hoạt. Mục tiêu là phản ứng với dấu hiệu tắc nghẽn bằng cách giảm cwnd đáng kể, nhưng vẫn duy trì đường truyền có dữ liệu đang lưu thông.

Khi nhận duplicate ACK thứ ba, bên gửi thực hiện các bước khái quát:

1. Tính ngưỡng mới: đặt ssthresh xấp xỉ một nửa FlightSize, nhưng không thấp hơn 2 * SMSS.
2. Truyền lại segment được nghi ngờ mất.
3. Đặt cwnd = ssthresh + 3 * SMSS trong thuật toán Reno cổ điển để tính đến ba duplicate ACK đã báo rằng các segment phía sau đã rời mạng và được nhận ngoài thứ tự.
4. Với mỗi duplicate ACK bổ sung trong Fast Recovery, tăng cwnd thêm khoảng một SMSS; nếu giới hạn gửi cho phép, bên gửi có thể gửi thêm dữ liệu.
5. Khi ACK xác nhận dữ liệu mới bao gồm vùng đã truyền lại, giảm cwnd về ssthresh và rời Fast Recovery để tiếp tục Congestion Avoidance.

Đây là mô tả Fast Recovery kiểu Reno theo mô hình cổ điển. Các biến thể như NewReno và SACK-based recovery xử lý ACK một phần và nhiều segment bị mất theo cách khác. Các thuật toán điều khiển tắc nghẽn hiện đại cũng có thể tính ngưỡng và cwnd theo quy tắc riêng.

### Vì sao cwnd được cộng thêm 3 SMSS?

Khi bên gửi nhận ba duplicate ACK, điều đó cho thấy bên nhận đã nhận được ít nhất một lượng dữ liệu phía sau khoảng trống. Các segment đó không còn nằm trên đường truyền theo nghĩa đang chờ đến lần đầu; chúng đã đến và được giữ ở phía nhận ngoài thứ tự. Reno tăng cwnd tạm thời để phản ánh dữ liệu đã rời mạng và giúp duy trì nhịp gửi trong lúc phục hồi.

Phần cộng thêm này là **cwnd inflation** trong Fast Recovery. Nó không có nghĩa mạng đột nhiên ít nghẽn hơn hoặc bên nhận có thêm bộ đệm. Khi ACK xác nhận dữ liệu mới đến, cwnd được deflate về ngưỡng phù hợp.

## 5. Ví dụ tính cwnd và ssthresh

Giả sử một kết nối TCP Reno có:

- SMSS = 1000 byte.
- FlightSize = 20 SMSS = 20.000 byte tại thời điểm phát hiện mất.
- cwnd trước khi mất lớn hơn 20 SMSS.
- Bên gửi nhận đủ ba duplicate ACK.

Theo công thức Reno cổ điển:

\[
ssthresh = \max(FlightSize/2,\ 2 \times SMSS)
\]

Thay số:

\[
ssthresh = \max(10.000,\ 2.000) = 10.000\ byte
\]

Khi vào Fast Recovery:

\[
cwnd = ssthresh + 3 \times SMSS
\]

\[
cwnd = 10.000 + 3.000 = 13.000\ byte
\]

Nếu nhận thêm một duplicate ACK phù hợp, cwnd có thể tăng tạm thời thêm một SMSS theo Reno. Khi ACK xác nhận dữ liệu mới đến và phục hồi hoàn tất, cwnd được giảm về khoảng 10.000 byte để tiếp tục Congestion Avoidance.

| Thời điểm | ssthresh | cwnd theo Reno cổ điển | Diễn giải |
|---|---:|---:|---|
| Trước khi phát hiện mất | Chưa đổi | Ví dụ 20.000 byte | Đang có 20 SMSS dữ liệu đang bay |
| Nhận duplicate ACK thứ ba | 10.000 byte | 13.000 byte | Truyền lại segment, vào Fast Recovery |
| Nhận thêm duplicate ACK | 10.000 byte | Có thể 14.000 byte | Cwnd inflation tạm thời |
| ACK mới xác nhận dữ liệu được phục hồi | 10.000 byte | 10.000 byte | Deflate cwnd, rời Fast Recovery |

Các giá trị này minh họa Reno cổ điển. FlightSize phải được tính tại thời điểm phản ứng theo quy tắc của thuật toán; trong các triển khai khác, giá trị ssthresh hoặc cách tính cwnd có thể khác.

## 6. Cwnd thay đổi như thế nào trong các pha TCP?

Trong mô hình TCP dùng Slow Start Threshold, cwnd thường thay đổi theo các pha:

- **Slow Start:** cwnd tăng nhanh theo ACK nhận được, thường gần gấp đôi mỗi RTT khi cửa sổ còn nhỏ và ACK đến đều.
- **Congestion Avoidance:** cwnd tăng thận trọng hơn, xấp xỉ một SMSS mỗi RTT trong mô hình AIMD cổ điển.
- **Fast Recovery:** sau dấu hiệu mất gói qua duplicate ACK, cwnd giảm về vùng quanh ssthresh nhưng được inflation tạm thời để duy trì hoạt động gửi.
- **Timeout recovery:** nếu RTO hết hạn, TCP phản ứng mạnh hơn; trong mô hình Reno cổ điển, cwnd thường được đặt về một SMSS và TCP quay lại Slow Start.

~~~mermaid
flowchart TD
    A["Slow Start<br/>cwnd tăng nhanh"] --> B["Đạt ssthresh"]
    B --> C["Congestion Avoidance<br/>cwnd tăng thận trọng"]
    C --> D{"Phát hiện mất gói?"}
    D -->|Ba duplicate ACK| E["Fast Retransmit"]
    E --> F["Fast Recovery<br/>giảm cwnd, inflation tạm thời"]
    F --> G["ACK mới xác nhận dữ liệu phục hồi"]
    G --> C
    D -->|RTO hết hạn| H["Timeout recovery<br/>cwnd giảm mạnh"]
    H --> A
~~~

Đồ thị cwnd thường có dạng tăng, giảm khi có dấu hiệu nghẽn, rồi tăng lại. Fast Recovery giúp tránh phải quay về cwnd tối thiểu chỉ vì một sự kiện mất gói có đủ duplicate ACK. Timeout thường cho thấy bên gửi không nhận đủ phản hồi để phục hồi nhanh và dẫn đến phản ứng thận trọng hơn.

Không phải mọi thuật toán hiện đại đều dùng chính xác các pha và công thức Reno. Ví dụ, CUBIC dùng hàm tăng cửa sổ riêng; BBR ước lượng băng thông và RTT để điều khiển tốc độ gửi. Tuy vậy, các thuật toán vẫn cần phản ứng với mất gói và có thể sử dụng các cơ chế phục hồi dữ liệu như retransmission, SACK hoặc RACK.

## 7. Fast Recovery khi có nhiều segment bị mất

Một lần mất gói có thể chỉ ảnh hưởng một segment, nhưng cũng có thể có nhiều segment bị mất trong cùng một cửa sổ truyền. Cách xử lý ACK một phần (partial ACK) là điểm khác nhau quan trọng giữa Reno và NewReno.

### Reno

Trong Reno cổ điển, ACK xác nhận một phần dữ liệu đang chờ có thể khiến bên gửi rời Fast Recovery sớm. Nếu vẫn còn một segment khác bị mất trong cùng cửa sổ, sender có thể phải chờ thêm duplicate ACK hoặc thậm chí RTO để phát hiện và phục hồi phần tiếp theo.

### NewReno

NewReno cải thiện việc phục hồi nhiều segment bị mất trong một cửa sổ. Khi nhận partial ACK trong Fast Recovery, sender hiểu rằng vẫn còn dữ liệu chưa được xác nhận từ vùng đang phục hồi. Nó có thể truyền lại segment kế tiếp đang thiếu và tiếp tục ở trong Fast Recovery cho đến khi ACK xác nhận toàn bộ dữ liệu đang chờ tại thời điểm bắt đầu recovery.

### SACK-based recovery

Khi hai đầu đã thương lượng SACK, bên nhận có thể báo những block byte đã nhận ngoài khoảng ACK cộng dồn. Sender xây dựng **SACK scoreboard** để biết vùng nào đã đến và vùng nào còn thiếu. Các thuật toán phục hồi dùng scoreboard và ước lượng dữ liệu còn đang bay (Pipe) để quyết định nên truyền lại dữ liệu nào và có thể gửi thêm bao nhiêu.

| Cơ chế | Cách xử lý nhiều lần mất trong một cửa sổ |
|---|---|
| Reno | Có thể rời recovery sau partial ACK và bỏ sót các mất mát khác cho đến khi có thêm tín hiệu |
| NewReno | Dùng partial ACK để tiếp tục phục hồi segment thiếu kế tiếp trong cùng giai đoạn recovery |
| SACK-based recovery | Dùng các SACK block và scoreboard để xác định nhiều vùng đã nhận và vùng còn thiếu |

SACK không tự thay đổi ý nghĩa ACK cộng dồn; nó bổ sung thông tin để sender phục hồi hiệu quả hơn. SACK-based recovery cũng cần xử lý dữ liệu đã truyền lại, SACK block thay đổi và giới hạn cửa sổ gửi theo thuật toán.

## 8. Fast Recovery và retransmission timeout khác nhau ra sao?

Fast Recovery thường được kích hoạt khi bên gửi nhận đủ ACK lặp để suy ra có khoảng trống. RTO được kích hoạt khi bộ định thời truyền lại hết hạn mà không có ACK phù hợp.

| Khía cạnh | Fast Retransmit / Fast Recovery | Retransmission Timeout |
|---|---|---|
| Tín hiệu | Nhiều duplicate ACK hoặc tín hiệu phát hiện mất tương đương | Hết thời gian chờ ACK |
| Điều kiện thường gặp | Các segment phía sau vẫn đến và tạo ACK lặp | Không có đủ ACK phản hồi, có thể do mất nhiều gói hoặc đường truyền ngừng phản hồi |
| Phục hồi | Truyền lại sớm, điều chỉnh cwnd quanh ssthresh | Truyền lại khi timer hết hạn; phản ứng congestion control thường mạnh hơn |
| Cửa sổ gửi | Reno giữ cwnd đã giảm và inflation tạm thời trong recovery | Reno cổ điển thường đặt cwnd rất nhỏ rồi Slow Start lại |
| Tác động | Có thể duy trì nhịp truyền tốt hơn | Thường gây khoảng dừng và độ trễ lớn hơn |

Fast Recovery không loại bỏ RTO. Nếu không đủ duplicate ACK, nếu tất cả segment sau điểm mất cũng bị mất, hoặc nếu đường truyền ngừng phản hồi, RTO vẫn là cơ chế quan trọng để phát hiện và phục hồi.

## 9. Vì sao giảm cwnd khi mất gói?

TCP coi mất gói là một tín hiệu có thể cho thấy mạng đang nghẽn. Khi hàng đợi trên router hoặc thiết bị trung gian đầy, packet có thể bị loại bỏ. Nếu bên gửi tiếp tục bơm dữ liệu ở tốc độ cũ, hàng đợi có thể càng đầy và nhiều packet tiếp tục mất.

Điều khiển tắc nghẽn TCP thường theo nguyên tắc **Additive Increase, Multiplicative Decrease (AIMD)**:

- Khi mạng hoạt động ổn định, cwnd tăng dần để thăm dò thêm dung lượng.
- Khi có tín hiệu tắc nghẽn, cwnd giảm theo một tỷ lệ để giảm lượng dữ liệu đang lưu thông.

Trong Reno cổ điển, ssthresh thường được đặt xấp xỉ một nửa FlightSize khi phát hiện mất qua duplicate ACK. Cách giảm này phản ánh việc TCP nhường bớt dung lượng mạng và sau đó tăng lại từ từ.

Mất gói không phải lúc nào cũng do nghẽn. Wi-Fi nhiễu, lỗi cáp, lỗi NIC hoặc policing có thể làm rơi packet. Tuy nhiên, nhiều thuật toán TCP truyền thống vẫn xem mất gói là tín hiệu tắc nghẽn vì TCP không thể luôn biết nguyên nhân chính xác. Một số thuật toán mới sử dụng thêm thông tin thời gian, RTT và mô hình đường truyền để phân biệt tốt hơn.

## 10. Quan hệ giữa ACK clocking và cửa sổ tắc nghẽn

ACK không chỉ xác nhận dữ liệu đã đến. Nhịp ACK đến còn giúp bên gửi điều chỉnh nhịp gửi tiếp theo. Cơ chế này thường được gọi là **ACK clocking**.

Khi ACK xác nhận dữ liệu, phần dữ liệu tương ứng không còn nằm trong FlightSize. Nếu cwnd và rwnd vẫn cho phép, sender có thể gửi thêm dữ liệu. Vì vậy, ACK đến đều đặn giúp duy trì dòng dữ liệu trên mạng.

Trong Fast Recovery, duplicate ACK cho biết một số dữ liệu phía sau khoảng trống đã đến receiver. Reno tăng cwnd tạm thời theo số duplicate ACK để duy trì nhịp gửi, nhưng vẫn giữ ssthresh thấp hơn trước mất gói. Khi ACK mới xác nhận phần dữ liệu được phục hồi, cwnd được đưa về ngưỡng và tiếp tục tăng theo Congestion Avoidance.

Nếu receiver quảng bá rwnd bằng 0 hoặc rất nhỏ, cwnd lớn cũng không giúp sender gửi thêm dữ liệu ứng dụng. Ngược lại, rwnd lớn không cho phép sender vượt cwnd khi congestion control đang giới hạn. Cả hai cửa sổ cùng quyết định mức gửi thực tế.

## 11. Các thuật toán phát hiện mất gói hiện đại

Ngưỡng ba duplicate ACK của Reno dễ hiểu nhưng có giới hạn. Nếu segment bị mất gần cuối cửa sổ và không còn dữ liệu phía sau để tạo ACK lặp, sender có thể phải đợi RTO. Nếu mạng đảo thứ tự nhiều, duplicate ACK có thể đến dù segment chưa mất.

Một số cơ chế hiện đại bổ sung cách phát hiện mất gói:

- **SACK-based loss recovery:** dùng các block SACK để biết vùng byte nào đã đến và xác định khoảng thiếu.
- **RACK (Recent ACK):** dùng thời gian ACK và thứ tự truyền để phát hiện segment cũ hơn chưa được xác nhận trong khi dữ liệu mới hơn đã được ACK.
- **TLP (Tail Loss Probe):** gửi probe khi có khả năng mất dữ liệu ở cuối flight, giúp tạo thêm tín hiệu ACK thay vì chỉ chờ RTO.
- **NewReno:** dùng partial ACK để tiếp tục phục hồi nhiều segment bị mất trong cùng cửa sổ.

Các cơ chế này có thể được kết hợp với congestion control cụ thể của hệ điều hành. Tên gọi Fast Recovery thường mô tả một giai đoạn điều khiển cửa sổ trong thuật toán cổ điển; khi phân tích một hệ thống hiện đại, cần xác định thuật toán TCP và cấu hình thực tế thay vì mặc định mọi kết nối chạy Reno.

## 12. Quan sát cwnd và Fast Recovery trên Linux

Trên Linux, lệnh ss -ti có thể hiển thị thông tin TCP cho các socket, gồm RTT, retransmission, congestion window và một số trường nội bộ tùy phiên bản kernel/iproute2:

~~~bash
ss -ti
~~~

Để xem thống kê TCP tổng quan:

~~~bash
nstat -az
~~~

Các bộ đếm liên quan đến retransmission có thể giúp phát hiện xu hướng mất gói. Tên bộ đếm và khả năng hiển thị thay đổi theo phiên bản hệ điều hành. Nên ghi lại giá trị theo thời gian và so sánh mức tăng, thay vì kết luận từ một số đếm tích lũy duy nhất.

Có thể bắt gói bằng tcpdump:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -w /tmp/tcp-recovery.pcap 'tcp'
~~~

Trong Wireshark, một số display filter hữu ích:

~~~text
tcp.analysis.duplicate_ack
tcp.analysis.fast_retransmission
tcp.analysis.retransmission
tcp.options.sack
~~~

Khi xem một luồng, hãy theo dõi:

1. Sequence Number và payload length của segment bị nghi ngờ mất.
2. ACK lặp và các SACK block từ receiver.
3. Thời điểm sender retransmit segment.
4. ACK mới xác nhận vùng đã phục hồi.
5. Thay đổi cwnd, ssthresh và FlightSize nếu công cụ hoặc hệ điều hành cung cấp.

Packet capture cho thấy segment và ACK trên đường truyền tại điểm bắt gói, nhưng không phải lúc nào cũng cho thấy chính xác giá trị cwnd nội bộ. Cần kết hợp ss -ti, bộ đếm kernel và log ứng dụng. Offload như TSO, GSO hoặc GRO cũng có thể làm hình dạng packet trong capture khác với packet thực tế trên dây.

## 13. Tình huống thực tế

### Một segment mất nhưng các segment phía sau vẫn đến

Sender phát nhiều segment. Segment ở giữa bị mất, các segment sau đến receiver và tạo duplicate ACK. Sau duplicate ACK thứ ba, Reno truyền lại segment bị thiếu, giảm ssthresh và vào Fast Recovery. Khi ACK mới xác nhận dữ liệu phục hồi, cwnd được deflate về ssthresh và tiếp tục Congestion Avoidance. Ứng dụng nhận luồng byte đầy đủ theo đúng thứ tự.

### Nhiều segment trong cùng cửa sổ bị mất

Reno có thể rời Fast Recovery khi nhận partial ACK và cần thêm tín hiệu để phát hiện mất mát tiếp theo. NewReno dùng partial ACK để tiếp tục truyền lại segment thiếu kế tiếp. Nếu SACK được thương lượng, scoreboard giúp sender biết nhiều vùng đã đến và chọn vùng cần truyền lại hiệu quả hơn.

### Mất gói ở cuối flight

Sender phát một nhóm segment nhưng segment cuối bị mất. Không có segment phía sau để receiver tạo duplicate ACK, nên Fast Retransmit có thể không được kích hoạt. Sender có thể phải chờ RTO, hoặc cơ chế TLP/RACK có thể tạo tín hiệu phát hiện sớm hơn tùy triển khai.

### Wi-Fi có đảo thứ tự và retransmission

Capture cho thấy duplicate ACK và segment retransmission trên một kết nối qua Wi-Fi. Nguyên nhân có thể là frame bị truyền lại ở tầng liên kết, mất gói thực sự hoặc thay đổi độ trễ giữa các đường đi. Cần so sánh capture ở hai đầu, số liệu retransmission của NIC và RTT trước khi kết luận congestion control giảm cwnd vì nghẽn mạng.

## 14. Những hiểu lầm thường gặp

- **Fast Recovery là gửi lại toàn bộ cửa sổ:** không đúng. TCP tập trung phục hồi dữ liệu bị thiếu; SACK và các thuật toán hiện đại giúp xác định vùng cần truyền lại.
- **Ba duplicate ACK luôn chứng minh có mất gói:** không đúng. Segment có thể chỉ bị đảo thứ tự hoặc đến muộn.
- **cwnd bằng rwnd:** không đúng. cwnd do sender điều khiển tắc nghẽn; rwnd do receiver quảng bá để bảo vệ bộ đệm.
- **ssthresh là cửa sổ gửi hiện tại:** không đúng. Đây là ngưỡng chuyển pha trong các thuật toán sử dụng Slow Start Threshold.
- **Fast Recovery làm cwnd tăng trở lại ngay như trước khi mất:** không đúng. Cwnd bị giảm theo phản ứng tắc nghẽn; phần inflation trong Reno chỉ tạm thời để duy trì ACK clock.
- **RTO và Fast Recovery giống nhau:** không đúng. Fast Recovery thường dựa trên duplicate ACK hoặc tín hiệu mất tương đương; RTO xảy ra khi bộ định thời hết hạn.
- **Mọi hệ điều hành đều dùng Reno với công thức cwnd giống nhau:** không đúng. CUBIC, BBR và các thuật toán khác có quy tắc điều khiển riêng; NewReno, SACK, RACK và TLP cũng thay đổi cách phát hiện/phục hồi.
- **Mất gói luôn có nghĩa mạng nghẽn:** không đúng. Lỗi đường truyền, Wi-Fi hoặc chính sách policing cũng có thể gây mất; TCP truyền thống vẫn thường xem mất gói là dấu hiệu tắc nghẽn.

## 15. Ghi nhớ

- Fast Retransmit dùng duplicate ACK để truyền lại segment bị nghi ngờ mất trước khi RTO hết hạn.
- Fast Recovery điều chỉnh cwnd sau khi phát hiện mất gói để giảm tải mạng nhưng vẫn duy trì hoạt động truyền.
- Trong Reno cổ điển, ssthresh thường được đặt xấp xỉ một nửa FlightSize, tối thiểu 2 * SMSS; cwnd được inflation tạm thời trong recovery.
- Khi ACK mới xác nhận dữ liệu phục hồi, Reno deflate cwnd về ssthresh và tiếp tục Congestion Avoidance.
- FlightSize là dữ liệu đã gửi nhưng chưa ACK; cwnd và rwnd cùng giới hạn lượng dữ liệu có thể đang lưu thông.
- NewReno và SACK-based recovery xử lý nhiều segment mất trong một cửa sổ tốt hơn Reno cơ bản.
- RTO vẫn cần thiết khi không có đủ duplicate ACK hoặc đường truyền không phản hồi.
- Các thuật toán hiện đại như CUBIC, BBR, RACK và TLP có thể thay đổi cách điều khiển cửa sổ và phát hiện mất gói.
- Khi chẩn đoán, hãy kết hợp ACK, SACK, retransmission, cwnd, RTT, FlightSize và capture ở hai đầu; không kết luận nguyên nhân chỉ từ một duplicate ACK.

Khi quan sát TCP phục hồi sau mất gói, hãy xác định tín hiệu phát hiện mất, thuật toán congestion control đang dùng và cách cwnd thay đổi qua Fast Recovery. Phân biệt đúng cwnd với rwnd và FlightSize giúp giải thích vì sao TCP giảm tốc độ, khi nào sender được gửi thêm dữ liệu và vì sao kết nối có thể tiếp tục truyền mà không phải quay lại từ đầu sau mọi lần mất gói.
