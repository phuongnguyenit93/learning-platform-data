# Pacing, ACK Clock và độ dồn của lưu lượng

TCP thường dùng ACK nhận được để điều chỉnh thời điểm gửi dữ liệu tiếp theo. Cơ chế tự đồng bộ này được gọi là **ACK clock**: khi các ACK phản hồi về sender, chúng cho biết dữ liệu trước đó đã được nhận và mở thêm khả năng gửi trong cửa sổ. Tuy nhiên, ACK có thể đến theo từng cụm do delayed ACK, hàng đợi trên đường về hoặc ACK compression. Nếu sender phát dữ liệu ngay theo các ACK đến dồn dập, lưu lượng có thể tạo thành burst.

**Pacing** giải quyết vấn đề thời điểm gửi bằng cách phân bố các segment theo thời gian, dựa trên tốc độ gửi mục tiêu. Pacing giúp làm mượt lưu lượng và giảm các đợt dồn gói ngắn, nhưng vẫn phải tuân theo congestion window, receive window và dữ liệu thực sự sẵn sàng từ ứng dụng.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, tập trung vào TCP congestion control, ACK, RTT và phân tích gói tin. Nội dung giúp phân biệt ACK clock với pacing, hiểu nguyên nhân burstiness và biết cách kiểm tra xem burst xuất hiện ở sender, trên đường truyền hay chỉ trong packet capture.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích ACK clock và cơ chế self-clocking của TCP.
- Phân biệt ACK clock, pacing và giới hạn tốc độ cố định.
- Mô tả cách ACK compression, delayed ACK và batching tạo burst.
- Giải thích pacing rate liên hệ với `cwnd`, RTT, `rwnd` và dữ liệu đang chờ gửi.
- Ước lượng khoảng cách thời gian giữa các packet khi biết kích thước packet và pacing rate.
- Nhận biết burstiness ảnh hưởng đến queueing delay, loss và độ công bằng giữa các luồng như thế nào.
- Dùng Wireshark, tcpdump và thống kê socket để điều tra pacing.
- Phân biệt burst thật trên đường truyền với hình ảnh burst do TSO/GSO/GRO hoặc vị trí capture.

## 1. ACK clock là gì?

TCP gửi dữ liệu theo luồng byte và đánh số thứ tự. Khi receiver nhận dữ liệu theo thứ tự, nó gửi ACK để xác nhận byte tiếp theo đang mong đợi. ACK thường là ACK tích lũy: một ACK có thể xác nhận nhiều byte đã nhận liên tục, không nhất thiết chỉ xác nhận một segment.

Sender dùng các ACK này để cập nhật lượng dữ liệu đã được xác nhận và lượng dữ liệu còn được phép gửi. Khi ACK đến, phần không gian trong cửa sổ gửi được giải phóng. Sender có thể đưa thêm dữ liệu vào mạng nếu còn dữ liệu chờ gửi và không vượt các giới hạn TCP.

Đây là nền tảng của **ACK clock** hay **self-clocking**: nhịp phản hồi từ mạng giúp sender điều tiết việc đưa dữ liệu mới vào mạng. Nếu các packet đi qua mạng với nhịp tương đối đều và ACK quay về với nhịp tương ứng, sender có thể gửi dữ liệu tiếp theo theo nhịp ACK.

~~~text
TCP sender                   Mạng                   TCP receiver
    |                          |                          |
    |---- Segment 1 ---------->|------------------------->|
    |---- Segment 2 ---------->|------------------------->|
    |---- Segment 3 ---------->|------------------------->|
    |                          |                          |
    |<-------------------------- ACK cho dữ liệu đã nhận --|
    |                          |                          |
    | cập nhật byte đã ACK      |                          |
    | gửi thêm dữ liệu nếu cửa sổ cho phép                |
    |---- Segment tiếp theo --->|------------------------->|
~~~

ACK clock không phải một bộ định thời độc lập trong TCP header. Đây là cách mô tả phản hồi tự nhiên giữa dữ liệu được gửi đi và ACK quay về. Nhịp ACK chịu ảnh hưởng của RTT, delayed ACK, đường truyền ngược, receiver, router và thuật toán congestion control.

### ACK không phải tín hiệu ứng dụng đã đọc dữ liệu

ACK TCP cho biết dữ liệu đã được ngăn xếp TCP phía nhận chấp nhận theo thứ tự. Nó không chứng minh tiến trình ứng dụng đã gọi `recv()` hoặc xử lý thông điệp. Khả năng tiếp nhận của receiver được thể hiện riêng qua receive window (`rwnd`).

Vì vậy, ACK clock giúp sender điều tiết dữ liệu theo phản hồi TCP, nhưng không đo trực tiếp tốc độ xử lý nghiệp vụ của ứng dụng nhận.

## 2. Cwnd, rwnd và lượng dữ liệu đang bay

Để hiểu ACK clock, cần phân biệt các giới hạn gửi:

- **Congestion window (`cwnd`):** do sender quản lý, giới hạn dữ liệu chưa được ACK đang bay để tránh gây quá tải mạng.
- **Receive window (`rwnd`):** do receiver quảng bá, giới hạn lượng dữ liệu sender được phép đưa đến mà không làm tràn khả năng nhận của peer.
- **Bytes in flight:** số byte đã gửi nhưng chưa được ACK.
- **Send queue:** dữ liệu ứng dụng đã giao cho kernel nhưng chưa được truyền xong.

Lượng dữ liệu đang bay thường không được vượt giới hạn hiệu dụng gần bằng cửa sổ nhỏ hơn giữa `cwnd` và `rwnd`:

\[
\text{flight size} \leq \min(cwnd, rwnd)
\]

Đây là mô hình khái quát. Sender còn chịu ảnh hưởng của dữ liệu ứng dụng, pacing, giới hạn socket và các quy tắc TCP khác.

~~~text
Dữ liệu ứng dụng
      |
      v
TCP sender: cwnd, rwnd, bytes in flight
      |
      v
ACK quay về ----> cập nhật dữ liệu đã được xác nhận
      |                         |
      |                         v
      |                 congestion control
      |                         |
      |                         v
      +----------------> pacing rate / lịch gửi
                                |
                                v
                       Packet được phát có nhịp
                                |
                                v
                              Mạng
~~~

Nếu receiver quảng bá zero window, sender không thể tiếp tục gửi dữ liệu thông thường chỉ vì ACK đang về. Nếu congestion control giảm `cwnd`, sender cũng phải tuân theo giới hạn mới. Pacing chỉ quyết định thời điểm phát các packet nằm trong khả năng gửi hiện tại.

## 3. Vì sao ACK clock có thể tạo burst?

Trong điều kiện lý tưởng, ACK quay về sender tương đối đều theo nhịp dữ liệu đã đi qua mạng. Nhưng thực tế, ACK có thể bị dồn hoặc bị giãn.

Một số nguyên nhân:

- **Delayed ACK:** receiver cố ý trì hoãn ACK trong một khoảng ngắn hoặc ACK sau khi nhận một nhóm segment, thay vì ACK từng segment.
- **ACK compression:** ACK bị xếp hàng hoặc trì hoãn trên đường truyền ngược rồi đến sender thành cụm.
- **ACK aggregation:** receiver hoặc thiết bị trung gian gom nhiều xác nhận thành ít ACK hơn hoặc ACK bao phủ nhiều byte hơn.
- **Đường truyền ngược không ổn định:** ACK đi qua hàng đợi, liên kết không đối xứng hoặc đường mạng có mức tải thay đổi.
- **Sender batching:** sender hoặc kernel gom nhiều segment và đưa ra giao diện mạng trong một đợt.
- **Ứng dụng ghi theo lô:** ứng dụng tạo một lượng dữ liệu lớn trong thời gian ngắn; dữ liệu sẵn sàng cùng lúc.
- **Lập lịch CPU và interrupt moderation:** sender có thể xử lý nhiều sự kiện ACK trong cùng một khoảng thời gian sau khi CPU được chạy lại.

Nếu sender chỉ dựa vào thời điểm ACK vừa đến và gửi ngay lượng dữ liệu được mở cửa sổ, một loạt ACK đến dồn dập có thể kích hoạt một burst dữ liệu mới.

### Ví dụ ACK compression

Giả sử receiver đã nhận ba nhóm dữ liệu và gửi ba ACK cách nhau tương đối đều. Trên đường về, các ACK bị xếp hàng. Sau khi hàng đợi được giải phóng, cả ba ACK đến sender gần như cùng lúc.

Sender nhìn thấy nhiều byte được xác nhận trong một khoảng rất ngắn. Nếu sender phát ngay dữ liệu thay thế cho toàn bộ phần cửa sổ vừa mở, nhiều segment có thể rời máy trong một burst. Đường truyền phía trước phải tiếp nhận lượng dữ liệu dồn này, có thể tạo queue mới.

~~~text
ACK trên đường về trước khi bị nén:
ACK 1 ---- ACK 2 ---- ACK 3 ----> Sender

ACK sau khi bị nén:
ACK 1 ACK 2 ACK 3 -------------> Sender
                                  |
                                  v
                         Sender phát burst dữ liệu
~~~

ACK compression không nhất thiết làm mất dữ liệu. Vấn đề chính là nhịp phản hồi bị méo: sender nhận thông tin xác nhận đúng nhưng thời điểm nhận không còn phản ánh nhịp dữ liệu đã đi qua mạng.

## 4. Delayed ACK và ảnh hưởng đến nhịp gửi

Delayed ACK là kỹ thuật receiver trì hoãn xác nhận trong thời gian ngắn để có thể xác nhận nhiều segment bằng một ACK hoặc kết hợp ACK với dữ liệu gửi ngược chiều. Điều này có thể giảm số lượng ACK trên mạng và chi phí xử lý.

Tuy nhiên, delayed ACK cũng làm nhịp ACK thưa hơn hoặc không đều. Nếu sender dựa nhiều vào ACK clock, nhịp phát dữ liệu có thể thay đổi theo chính sách delayed ACK của receiver.

Delayed ACK không có nghĩa receiver bỏ qua dữ liệu hoặc không xác nhận. TCP vẫn phải đảm bảo dữ liệu được xác nhận theo quy tắc giao thức; receiver không được trì hoãn ACK vô hạn.

Trong một số tình huống tương tác, delayed ACK có thể tương tác với Nagle algorithm. Nagle hạn chế gửi nhiều segment nhỏ khi còn dữ liệu chưa được ACK; delayed ACK làm ACK đến muộn hơn, khiến ứng dụng cảm nhận thêm độ trễ. Đây là một tương tác khác với pacing, nhưng cả ba có thể ảnh hưởng thời điểm packet xuất hiện trên đường truyền.

Không nên tắt delayed ACK hoặc Nagle một cách mặc định chỉ vì thấy ACK không đều. Hãy đo độ trễ ứng dụng và quan sát packet capture trước khi thay đổi tùy chọn.

## 5. Pacing là gì?

**Pacing** là kỹ thuật điều phối thời điểm gửi để phân bố packet theo một tốc độ mục tiêu, thay vì phát tất cả dữ liệu có thể gửi ngay khi cửa sổ mở ra.

Nếu sender có một lượng dữ liệu lớn được phép gửi, pacing lên lịch gửi từng segment cách nhau một khoảng phù hợp. Mục tiêu là làm mượt tốc độ đưa dữ liệu vào mạng và hạn chế burst ngắn.

Pacing rate thường được lựa chọn dựa trên trạng thái congestion control, kích thước cửa sổ, RTT và chính sách của thuật toán. Một mô hình khái quát là lấy lượng dữ liệu có thể truyền trong một RTT chia cho RTT:

\[
\text{pacing rate} \approx \frac{\text{target flight size}}{RTT}
\]

Trong đó target flight size có thể liên quan đến `cwnd`, nhưng thuật toán thực tế có thể thêm hệ số, pacing gain, startup behavior hoặc chính sách riêng. Không có một công thức duy nhất áp dụng cho mọi TCP congestion control.

### Khoảng cách giữa các packet

Nếu packet có kích thước \(L\) byte và pacing rate là \(R\) bit/giây, khoảng cách lý tưởng giữa hai packet cùng kích thước xấp xỉ:

\[
\Delta t = \frac{8L}{R}
\]

Ví dụ, packet có 1.460 byte payload và pacing rate là 10 Mbit/s:

\[
\Delta t = \frac{8 \times 1460}{10\,000\,000}
= 0.001168 \text{ giây}
\]

Tức khoảng 1,17 ms giữa các packet theo tốc độ mục tiêu này. Trên đường truyền thật, kích thước frame, header, overhead liên kết, packet scheduling và độ chính xác timer ảnh hưởng khoảng cách thực tế.

### Pacing không phải rate limit cố định

Pacing phân bố packet theo thời gian. Rate limit thường đặt một giới hạn tốc độ tối đa cho một luồng hoặc giao diện. Hai cơ chế có thể cùng tồn tại:

- Congestion control quyết định lượng dữ liệu sender có thể đưa vào mạng.
- Pacing quyết định phân bố dữ liệu đó theo thời gian.
- Rate limiter hoặc QoS có thể đặt giới hạn bổ sung ở socket, host hoặc mạng.

Pacing không làm tăng `cwnd`, không mở `rwnd` và không cho phép gửi vượt giới hạn TCP. Nó chỉ điều phối cách sử dụng cơ hội gửi hiện có.

## 6. ACK clock và pacing phối hợp ra sao?

ACK clock cung cấp phản hồi về dữ liệu đã được nhận. Congestion control sử dụng phản hồi này để cập nhật trạng thái gửi. Pacing dùng trạng thái hiện tại để lên lịch các packet tiếp theo theo nhịp mượt hơn.

Một luồng khái quát:

~~~text
Dữ liệu ứng dụng
      |
      v
TCP sender: cwnd, rwnd, bytes in flight
      |
      v
ACK quay về ----> cập nhật dữ liệu đã được xác nhận
      |                         |
      |                         v
      |                 congestion control
      |                         |
      |                         v
      +----------------> pacing rate / lịch gửi
                                |
                                v
                       Packet được phát có nhịp
                                |
                                v
                              Mạng
~~~

ACK clock vẫn hữu ích vì nó phản ánh tiến độ truyền. Pacing bổ sung một lớp điều phối thời gian để sender không nhất thiết phải phát toàn bộ dữ liệu mới ngay khi nhiều ACK cùng đến.

Một thuật toán congestion control có thể tự tính pacing rate và cung cấp thông tin này cho kernel. Hệ thống lập lịch packet ở tầng host sau đó phân bố segment theo tốc độ đó. Cách tích hợp cụ thể phụ thuộc hệ điều hành, qdisc, driver và congestion control.

## 7. Burstiness gây ra điều gì?

Burstiness là mức độ dữ liệu đến tập trung trong một khoảng thời gian ngắn, xen kẽ với khoảng thời gian ít hoặc không có dữ liệu. Hai luồng có cùng throughput trung bình vẫn có thể có đặc tính burst khác nhau.

Ví dụ:

- Luồng A gửi 10 Mbit/s tương đối đều.
- Luồng B cũng có throughput trung bình 10 Mbit/s nhưng gửi một cụm lớn mỗi 10 ms rồi im lặng.

Trung bình theo thời gian dài có thể giống nhau, nhưng luồng B tạo tải tức thời lớn hơn tại queue trên router hoặc NIC.

### Queueing delay và bufferbloat

Khi nhiều packet đến queue nhanh hơn khả năng phục vụ, queue tăng. Packet phải chờ trước khi được truyền, làm tăng queueing delay. Nếu queue quá lớn, độ trễ có thể tăng đáng kể ngay cả khi không mất gói.

Pacing có thể làm giảm đỉnh lưu lượng trong thời gian ngắn và giúp queue ổn định hơn. Tuy nhiên, pacing không thể khắc phục một bottleneck có tốc độ thấp hơn tổng tải lâu dài. Nếu offered load trung bình vượt năng lực liên kết, queue vẫn tăng hoặc packet vẫn bị drop.

### Packet loss

Burst có thể lấp đầy queue trong một khoảng ngắn, gây drop dù throughput trung bình không vượt năng lực đường truyền trong cả chu kỳ dài. Những packet bị drop có thể dẫn đến duplicate ACK, SACK, retransmission và điều chỉnh congestion window.

Pacing làm giảm khả năng nhiều packet đến queue cùng lúc, nhưng hiệu quả còn phụ thuộc pacing rate, queue ở đâu, số luồng cùng chia sẻ liên kết và burst từ các nguồn khác.

### Fairness giữa các luồng

Nếu một sender phát burst lớn trong khi sender khác gửi đều, luồng burst có thể chiếm nhiều chỗ queue trong thời gian ngắn. Điều này có thể gây tăng độ trễ hoặc drop cho các luồng khác. Pacing giúp phân bố tải và có thể cải thiện sự chia sẻ tài nguyên, nhưng fairness còn phụ thuộc congestion control, RTT, AQM, QoS và chính sách mạng.

## 8. Vì sao packet capture có thể hiển thị burst giả?

Một điểm rất quan trọng khi chẩn đoán: packet capture trên host không phải lúc nào cũng thể hiện chính xác thời điểm từng frame rời khỏi dây mạng.

Các cơ chế offload thường gặp:

- **TSO (TCP Segmentation Offload):** kernel có thể đưa một buffer lớn xuống NIC; NIC chia thành các frame TCP phù hợp MTU khi phát.
- **GSO (Generic Segmentation Offload):** kernel giữ dữ liệu ở dạng lớn và phân đoạn ở một điểm muộn hơn trong đường truyền.
- **GRO (Generic Receive Offload):** kernel có thể gom nhiều packet nhận thành một buffer lớn để xử lý hiệu quả.
- **Interrupt moderation/coalescing:** NIC gom sự kiện interrupt để giảm overhead CPU; thời điểm phần mềm nhìn thấy packet có thể khác thời điểm frame đến.

Do đó, capture ngay trên sender có thể hiển thị một packet lớn hoặc nhiều packet cùng timestamp, dù NIC đã phát các frame theo khoảng cách khác. Capture phía receiver cũng có thể hiển thị các packet được gom lại.

Khi cần xác minh pacing trên dây:

1. Ưu tiên capture bằng network TAP hoặc switch mirror phù hợp, ở điểm quan sát sau NIC sender.
2. Đồng bộ thời gian và so sánh với capture ở sender/receiver.
3. Ghi nhận TSO/GSO/GRO và interrupt moderation đang bật hay tắt.
4. Chỉ tắt offload trong môi trường thử nghiệm có kiểm soát, vì việc này có thể ảnh hưởng hiệu năng.
5. Phân biệt timestamp của packet trong kernel với timestamp phần cứng của NIC nếu có.

Một burst trong Wireshark trên máy gửi không đủ để kết luận NIC đã phát burst tương tự trên đường truyền.

## 9. Quan sát pacing và ACK clock trong Wireshark

Khi xem một TCP stream, tập trung vào thời gian và chuỗi sequence/ACK:

- Xem thời điểm các data segment rời sender.
- Xem thời điểm ACK quay về sender.
- Đối chiếu số byte được ACK trong mỗi ACK.
- Tìm các khoảng ACK đến dồn dập.
- Kiểm tra các cụm data segment phát ra ngay sau cụm ACK.
- Đo khoảng cách giữa packet thay vì chỉ nhìn số packet theo từng giây.

Một số display filter hữu ích:

- `tcp` — toàn bộ TCP.
- `tcp.analysis.duplicate_ack` — ACK trùng lặp.
- `tcp.analysis.retransmission` — segment được phân tích là truyền lại.
- `tcp.analysis.fast_retransmission` — fast retransmission.
- `tcp.analysis.ack_rtt` — thời gian ACK theo phân tích của Wireshark.
- `tcp.window_size` — receive window sau khi tính window scaling nếu có.
- `tcp.len > 0` — TCP segment có payload.

Wireshark không cung cấp một trường phổ quát có thể khẳng định pacing rate thực tế của mọi hệ điều hành. Hãy dùng packet timestamp, thông tin TCP nội bộ và capture tại điểm thích hợp để suy luận.

### Đo khoảng cách packet

Nếu có các packet timestamp \(t_1, t_2, \ldots, t_n\), khoảng cách giữa các packet liên tiếp là:

\[
\Delta t_i = t_{i+1} - t_i
\]

Không chỉ xem trung bình. Hãy quan sát phân bố khoảng cách, các cụm packet có \(\Delta t\) rất nhỏ và khoảng nghỉ dài. Một luồng pacing đều thường có khoảng cách tương đối ổn định trong cùng một giai đoạn tốc độ; bursty traffic có nhiều packet sát nhau rồi khoảng trống lớn.

Kết quả còn phụ thuộc kích thước packet. Nếu packet có kích thước khác nhau, tốc độ bit theo từng khoảng phải tính cả số byte:

\[
\text{rate}_i = \frac{8 \times \text{bytes}_i}{\Delta t_i}
\]

Cần chọn khoảng đo đủ dài để tránh kết luận từ nhiễu timestamp hoặc một vài packet nhỏ.

## 10. Kiểm tra ở sender bằng công cụ hệ điều hành

### Linux

Trên Linux, `ss -ti` có thể hiển thị các thông tin TCP nội bộ tùy kernel và phiên bản iproute2, chẳng hạn RTT, congestion window, retransmission và pacing rate.

~~~bash
# Thông tin TCP chi tiết của các socket
ss -ti

# Xem qdisc gắn với giao diện
tc qdisc show dev eth0
~~~

Một số hệ thống Linux dùng qdisc `fq` để hỗ trợ pacing cho traffic TCP. Việc có qdisc phù hợp không tự chứng minh mọi packet đã được phát theo nhịp mong muốn; cần kiểm tra pacing rate, cấu hình qdisc, driver, offload và capture trên đường truyền.

### Windows và hệ điều hành khác

Windows cung cấp các bộ đếm hiệu năng, ETW và công cụ chẩn đoán TCP để xem RTT, retransmission, throughput và hoạt động của giao diện. Mức chi tiết về pacing phụ thuộc phiên bản hệ điều hành và công cụ.

BSD/macOS có các cơ chế lập lịch và quản lý TCP riêng. Không nên suy ra cách pacing của Linux từ một capture trên macOS hoặc Windows. Hãy kiểm tra tài liệu của nền tảng và đo tại điểm phát packet.

## 11. Ví dụ thực hành: ACK đến theo cụm

Giả sử sender truyền một cửa sổ gồm 12 segment. Receiver gửi ACK nhưng đường về có hàng đợi, khiến ACK đến sender theo hai cụm thay vì đều.

**Không có pacing:** sender có thể gửi nhanh nhiều segment sau khi nhận cụm ACK đầu tiên. Queue phía trước tăng đột ngột; nếu queue đã gần đầy, có thể xuất hiện drop hoặc tăng delay.

**Có pacing:** sender vẫn cập nhật byte đã ACK, nhưng lên lịch các segment được phép gửi theo pacing rate. Các segment được phân bố trong khoảng thời gian dài hơn, làm giảm đỉnh burst.

Các bước kiểm tra:

1. Capture ở sender và receiver cùng thời gian.
2. Xác định ACK đến sender có bị dồn cụm không.
3. So sánh thời điểm data segment phát ra sau ACK.
4. Xem `cwnd`, `rwnd`, bytes in flight và pacing rate ở sender.
5. Nếu capture sender cho thấy burst nhưng capture sau NIC không có, kiểm tra TSO/GSO và vị trí capture.
6. Đo RTT, queueing delay và loss trước/sau khi pacing được bật hoặc thay đổi.

Không nên kết luận pacing thành công chỉ vì packet timestamp ở một capture trông đều hơn. Cần kiểm tra cả throughput, độ trễ, loss và fairness dưới cùng một workload.

## 12. Ví dụ tính pacing interval

Một sender phát packet có 1.200 byte payload ở pacing rate 20 Mbit/s. Khoảng cách lý tưởng giữa hai packet payload cùng kích thước:

\[
\Delta t = \frac{8 \times 1200}{20\,000\,000}
= 0.00048 \text{ giây}
\]

Tức khoảng 0,48 ms.

Nếu tốc độ tăng lên 100 Mbit/s:

\[
\Delta t = \frac{8 \times 1200}{100\,000\,000}
= 0.000096 \text{ giây}
\]

Tức khoảng 96 microsecond.

Đây là phép tính đơn giản dựa trên payload. Trên dây, packet còn có TCP/IP header, Ethernet header, preamble, inter-frame gap và các overhead khác. Packet scheduling cũng không đạt độ chính xác tuyệt đối; timer resolution, batching, qdisc và NIC ảnh hưởng thời gian phát thực tế.

## 13. Những nhầm lẫn thường gặp

- **“ACK clock nghĩa là một ACK mở đúng một packet.”** Sai. ACK TCP thường tích lũy và có thể xác nhận nhiều byte/segment.
- **“ACK đến đều thì data packet chắc chắn rời NIC đều.”** Sai. Sender có thể batch, pacing, chịu scheduling hoặc offload.
- **“ACK compression đồng nghĩa mất ACK.”** Sai. ACK có thể vẫn đầy đủ nhưng đến dồn dập do đường về hoặc xử lý trung gian.
- **“Pacing thay thế congestion control.”** Sai. Congestion control giới hạn lượng dữ liệu được phép bay; pacing phân bố dữ liệu đó theo thời gian.
- **“Pacing có thể gửi vượt cwnd/rwnd.”** Sai. Sender vẫn phải tuân thủ cửa sổ gửi hiệu dụng và trạng thái kết nối.
- **“Pacing luôn làm throughput tăng.”** Sai. Pacing chủ yếu điều phối thời điểm phát; throughput còn phụ thuộc băng thông, RTT, cửa sổ, ứng dụng và congestion control.
- **“Pacing là rate limit.”** Không hoàn toàn. Pacing dàn packet theo thời gian; rate limiter đặt giới hạn tốc độ tối đa và có thể dùng queue hoặc drop.
- **“Packet capture trên sender luôn phản ánh thời điểm packet ra dây.”** Sai. TSO/GSO/GRO và vị trí capture có thể làm timestamp hoặc kích thước packet khác với frame thực.
- **“Burstiness chỉ là vấn đề của throughput trung bình.”** Sai. Burst tạo tải tức thời, queueing delay và loss dù throughput trung bình không đổi.

## 14. Tự kiểm tra

**Câu 1:** ACK clock mô tả điều gì trong TCP?

**Trả lời:** Nhịp ACK quay về phản ánh tiến độ dữ liệu đã được nhận và mở thêm khả năng gửi. Sender dùng phản hồi này cùng `cwnd`, `rwnd` và trạng thái khác để quyết định gửi tiếp.

**Câu 2:** ACK compression có thể gây ra burst như thế nào?

**Trả lời:** ACK bị trì hoãn hoặc xếp hàng trên đường về rồi đến sender thành cụm. Sender có thể thấy nhiều dữ liệu được xác nhận trong thời gian ngắn và phát một lượng segment mới dồn dập.

**Câu 3:** Pacing khác congestion control ở điểm nào?

**Trả lời:** Congestion control quyết định giới hạn dữ liệu đang bay để bảo vệ mạng; pacing quyết định phân bố các packet được phép gửi theo thời gian.

**Câu 4:** Với packet payload 1.000 byte và pacing rate 8 Mbit/s, khoảng cách lý tưởng giữa hai packet cùng kích thước là bao nhiêu?

**Trả lời:** \(8 \times 1000 / 8\,000\,000 = 0,001\) giây, tức khoảng 1 ms, chưa tính overhead trên dây.

**Câu 5:** Vì sao capture trên sender có thể hiển thị burst không giống lưu lượng thực trên dây?

**Trả lời:** TSO/GSO có thể gom dữ liệu trước khi NIC phân đoạn; GRO có thể gom packet nhận; interrupt moderation và vị trí capture cũng ảnh hưởng timestamp. Cần capture sau NIC hoặc dùng TAP/mirror phù hợp để xác minh.

**Câu 6:** Pacing có thể sửa một đường truyền mà offered load trung bình luôn vượt băng thông không?

**Trả lời:** Không. Pacing giảm burst ngắn nhưng không làm tăng năng lực liên kết. Nếu tải trung bình vẫn vượt băng thông, queue sẽ tiếp tục tăng hoặc packet bị drop.

## Ghi nhớ

ACK clock là cơ chế self-clocking: ACK phản ánh dữ liệu đã được nhận và mở cơ hội gửi thêm. Delayed ACK, ACK compression và batching có thể làm nhịp ACK không đều, khiến sender tạo burst. Pacing phân bố các packet theo thời gian để giảm đỉnh tải và queueing delay, nhưng vẫn phải tuân theo `cwnd`, `rwnd` và congestion control. Khi chẩn đoán, hãy xem cả chuỗi ACK và data, đo khoảng cách packet, kiểm tra pacing rate ở sender và lưu ý TSO/GSO/GRO có thể làm capture trên host trông bursty hơn lưu lượng thực trên dây.

