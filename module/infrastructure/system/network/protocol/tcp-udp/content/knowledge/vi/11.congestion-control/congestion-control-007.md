# CUBIC và tăng cửa sổ theo thời gian

TCP cần điều chỉnh tốc độ gửi để không làm mạng bị quá tải. Sender duy trì **congestion window (cwnd)**, giới hạn lượng dữ liệu đã gửi nhưng chưa được xác nhận có thể tồn tại trên đường truyền. Khi mạng có dấu hiệu tắc nghẽn, TCP giảm cwnd; khi mạng hoạt động ổn định, TCP tăng cwnd để tận dụng dung lượng còn trống.

**CUBIC** là một thuật toán congestion control cho TCP, được thiết kế để khai thác tốt các đường truyền có băng thông lớn và RTT cao. Thay vì tăng cửa sổ theo kiểu tuyến tính đơn giản như Reno trong toàn bộ giai đoạn congestion avoidance, CUBIC dùng một hàm bậc ba theo thời gian kể từ sự kiện tắc nghẽn gần nhất. Cửa sổ tăng nhanh sau khi giảm, chậm dần khi tiến gần mức cửa sổ trước lần tắc nghẽn, rồi tăng nhanh hơn khi vượt qua mức đó.

Sau bài học, bạn có thể:

- Giải thích cwnd, ssthresh và vai trò của congestion avoidance.
- Mô tả cách CUBIC dùng thời gian để điều chỉnh cwnd.
- Đọc và tính toán các giá trị cơ bản của hàm CUBIC.
- Giải thích vai trò của `W_max`, `K`, hệ số `C` và hệ số giảm `beta`.
- Phân biệt CUBIC với TCP Reno và với flow control.
- Quan sát congestion window, RTT, retransmission và tốc độ truyền bằng công cụ hệ điều hành và packet capture.

## 1. Vì sao TCP cần congestion control?

### 1.1. Congestion window giới hạn dữ liệu đang bay

TCP có thể gửi nhiều segment trước khi nhận ACK. Lượng dữ liệu đã gửi nhưng chưa được xác nhận thường được gọi là **FlightSize**. Congestion window giới hạn lượng dữ liệu sender được phép đưa vào mạng để tránh làm hàng đợi router, switch hoặc thiết bị trung gian tăng quá mức.

Ở mức khái quát, lượng dữ liệu đang bay chịu giới hạn bởi cả congestion window và receive window:

\[
FlightSize \leq \min(cwnd, rwnd)
\]

Trong đó:

- `cwnd` là cửa sổ tắc nghẽn do sender điều chỉnh.
- `rwnd` là receive window do receiver quảng bá để bảo vệ bộ đệm nhận.
- `FlightSize` là lượng dữ liệu đã gửi nhưng chưa được ACK xác nhận.

Nếu `rwnd` nhỏ hơn `cwnd`, receiver đang là giới hạn. Nếu `cwnd` nhỏ hơn `rwnd`, congestion control đang giới hạn lượng dữ liệu có thể bay trên đường truyền.

### 1.2. Tắc nghẽn xuất hiện như thế nào?

Khi nhiều luồng cùng gửi qua một liên kết, tổng tốc độ đến có thể vượt khả năng chuyển tiếp của liên kết. Packet phải chờ trong hàng đợi; khi hàng đợi đầy, packet có thể bị loại bỏ. Hàng đợi lớn làm RTT tăng, còn packet loss có thể khiến TCP suy luận rằng mạng đang tắc nghẽn.

Nếu mọi sender cứ tiếp tục tăng tốc độ khi mạng đã quá tải, hàng đợi và mất gói có thể tăng thêm. Congestion control điều chỉnh cwnd để sender phản ứng với tình trạng mạng và chia sẻ tài nguyên hợp lý hơn.

### 1.3. Tín hiệu tắc nghẽn

TCP có thể nhận biết tắc nghẽn qua nhiều tín hiệu:

- **Packet loss:** sender phát hiện dữ liệu cần truyền lại qua duplicate ACK, SACK, RACK hoặc RTO.
- **ECN (Explicit Congestion Notification):** nếu hai đầu và mạng hỗ trợ, router có thể đánh dấu packet để báo tắc nghẽn mà không cần loại bỏ packet.
- **RTT tăng:** có thể phản ánh hàng đợi tăng, nhưng RTT tăng riêng lẻ không phải lúc nào cũng kích hoạt phản ứng congestion control giống nhau ở mọi thuật toán.

CUBIC là thuật toán congestion control ở phía sender. Cơ chế phát hiện loss như RACK hoặc duplicate ACK có thể cung cấp tín hiệu cho recovery; chúng không phải chính hàm tăng cửa sổ CUBIC.

## 2. CUBIC ở mức tổng quan

### 2.1. Từ cửa sổ trước tắc nghẽn đến cửa sổ mới

Khi TCP phát hiện một sự kiện tắc nghẽn, CUBIC ghi nhận kích thước cửa sổ trước sự kiện đó. Giá trị này gọi là **`W_max`**. Sender giảm cwnd theo hệ số nhân để giảm tải mạng, rồi bắt đầu một epoch tăng cửa sổ mới.

Trong congestion avoidance, CUBIC tính một mục tiêu cửa sổ dựa trên thời gian đã trôi qua kể từ khi epoch bắt đầu. Hàm này có hình dạng chữ S quanh `W_max`:

- Sau khi giảm, cwnd tăng tương đối nhanh để quay lại vùng đã hoạt động trước đó.
- Khi gần `W_max`, tốc độ tăng chậm lại để thăm dò vùng cửa sổ từng gây tắc nghẽn.
- Khi vượt qua `W_max`, tốc độ tăng dần nhanh hơn để tìm thêm dung lượng chưa được sử dụng.

### 2.2. Tại sao tên là CUBIC?

CUBIC dùng hàm bậc ba theo thời gian, nên mức tăng phụ thuộc vào lập phương của khoảng cách thời gian đến một mốc `K`. Cách tăng này giúp thuật toán điều chỉnh cửa sổ theo thời gian thay vì chỉ tăng một lượng cố định mỗi RTT.

Điều này hữu ích trên đường truyền có **Bandwidth-Delay Product (BDP)** lớn. Với băng thông cao và RTT lớn, cần một lượng dữ liệu lớn đang bay trên đường truyền để tận dụng hết dung lượng. Một thuật toán chỉ tăng tuyến tính theo từng RTT có thể mất nhiều thời gian để khôi phục cửa sổ lớn sau mất gói.

### 2.3. CUBIC không phải thuật toán phát hiện mất gói

Cần tách ba nhiệm vụ:

1. **Loss detection:** xác định packet hoặc vùng byte có thể đã mất, ví dụ bằng duplicate ACK, SACK hoặc RACK.
2. **Loss recovery:** truyền lại dữ liệu còn thiếu và xử lý ACK trong giai đoạn phục hồi.
3. **Congestion control:** điều chỉnh cwnd và tốc độ gửi để phản ứng với tín hiệu tắc nghẽn.

CUBIC chủ yếu xác định cách cwnd tăng và giảm trong congestion control. Nó dựa vào tín hiệu tắc nghẽn do TCP stack phát hiện; nó không thay thế sequence number, ACK, retransmission hay RACK.

## 3. Hàm tăng cửa sổ của CUBIC

### 3.1. Công thức cơ bản

Hàm cửa sổ CUBIC thường được biểu diễn như sau:

\[
W_{cubic}(t) = C(t-K)^3 + W_{max}
\]

Trong đó:

- `W_cubic(t)` là cửa sổ mục tiêu theo hàm CUBIC tại thời điểm `t`.
- `t` là thời gian tính từ khi bắt đầu epoch hiện tại, thường tính bằng giây.
- `W_max` là cwnd ngay trước sự kiện tắc nghẽn gần nhất.
- `C` là hằng số điều khiển độ cong của hàm.
- `K` là thời gian từ đầu epoch đến điểm hàm đạt `W_max`.

Trong cấu hình CUBIC phổ biến theo đặc tả, `C` thường là `0.4` và hệ số giảm `beta_cubic` thường là `0.7`. Giá trị thực tế có thể phụ thuộc triển khai và cấu hình TCP stack.

### 3.2. Tính K

`K` được chọn sao cho hàm CUBIC bắt đầu ở cửa sổ đã giảm sau sự kiện tắc nghẽn và đạt lại `W_max` tại `t = K`:

\[
K = \sqrt[3]{\frac{W_{max}(1-\beta_{cubic})}{C}}
\]

Với `beta_cubic = 0.7`, cửa sổ sau khi giảm xấp xỉ `0.7 × W_max`, tức giảm 30% so với trước sự kiện tắc nghẽn. Khi `t = 0`:

\[
W_{cubic}(0) = W_{max} - C K^3 = \beta_{cubic} W_{max}
\]

Khi `t = K`:

\[
W_{cubic}(K) = W_{max}
\]

Như vậy, `K` là mốc thời gian mà đường cong quay lại mức cửa sổ trước sự kiện tắc nghẽn.

### 3.3. Ý nghĩa của hệ số beta

`beta_cubic` là hệ số nhân áp dụng cho cwnd sau khi phát hiện tắc nghẽn. Với giá trị điển hình `0.7`:

\[
cwnd_{after} = 0.7 \times cwnd_{before}
\]

Ví dụ, nếu cwnd trước loss là 1.000 MSS-sized segments thì cửa sổ sau giảm xấp xỉ 700 segments. Mức giảm này tạo khoảng trống để mạng thoát khỏi tình trạng quá tải.

`beta_cubic` không phải tỷ lệ packet loss và cũng không phải tỷ lệ dữ liệu được truyền lại. Nó là hệ số giảm cửa sổ tắc nghẽn trong phản ứng congestion control.

### 3.4. Đơn vị của các biến

Trong cách tính minh họa, `W_max` và `W_cubic` được biểu diễn bằng số packet/segment tương đương MSS; `t` tính bằng giây; `C` được chọn tương thích với đơn vị đó. Một triển khai có thể biểu diễn cwnd nội bộ bằng byte hoặc đơn vị khác rồi quy đổi.

Khi tính tay, cần dùng cùng quy ước đơn vị xuyên suốt. Không lấy `W_max` tính bằng byte rồi áp dụng công thức như thể nó là số segment mà không quy đổi.

## 4. Hình dạng đường cong và cách đọc theo thời gian

### 4.1. Trước khi đạt W_max

Trong khoảng `0 < t < K`, hàm CUBIC tăng từ cửa sổ đã giảm lên gần `W_max`. Độ dốc giảm dần khi `t` tiến đến `K`. Điều đó có nghĩa sender tăng cửa sổ nhanh hơn ở giai đoạn đầu, rồi thận trọng hơn khi gần đạt lại mức đã gây tắc nghẽn trước đó.

Đây là vùng thăm dò mức tải cũ. Nếu mạng vẫn hoạt động ổn định, sender tiến gần `W_max` mà không tăng quá nhanh quanh điểm đó.

### 4.2. Tại W_max

Ở `t = K`, hàm đạt `W_max`. Đạo hàm của phần cubic bằng 0 tại điểm này, nên đường cong phẳng quanh mức cửa sổ trước sự kiện tắc nghẽn.

Điểm phẳng cho phép CUBIC thăm dò khu vực từng gây congestion với mức tăng nhỏ hơn, giảm khả năng vượt quá nhanh qua ngưỡng cũ.

### 4.3. Sau W_max

Khi `t > K`, hàm tiếp tục tăng và độ dốc lớn dần. Sender thăm dò thêm dung lượng của đường truyền vì điều kiện mạng có thể đã thay đổi kể từ sự kiện tắc nghẽn trước đó.

Nếu có tín hiệu congestion mới, CUBIC lại ghi nhận `W_max` mới, giảm cwnd và bắt đầu epoch khác.

### 4.4. Bảng minh họa

Giả sử `W_max = 1.000` segment, `beta_cubic = 0.7`, `C = 0.4`. Khi đó:

\[
K = \sqrt[3]{\frac{1000 \times 0.3}{0.4}} \approx 9.09\ seconds
\]

Một vài điểm trên đường cong:

| Thời điểm `t` | Tính toán | `W_cubic(t)` xấp xỉ |
|---:|---|---:|
| 0 s | `1000 + 0.4(0 - 9.09)^3` | 700 segments |
| 5 s | `1000 + 0.4(5 - 9.09)^3` | 973 segments |
| 9.09 s | `1000 + 0.4(9.09 - 9.09)^3` | 1.000 segments |
| 11.09 s | `1000 + 0.4(11.09 - 9.09)^3` | 1.003 segments |
| 14.09 s | `1000 + 0.4(14.09 - 9.09)^3` | 1.050 segments |

Các kết quả đã được làm tròn. Đây là giá trị mục tiêu từ công thức cơ bản, không phải cam kết rằng cwnd quan sát trong một TCP stack sẽ khớp từng điểm. CUBIC còn áp dụng quy tắc TCP-friendly, làm tròn cửa sổ, xử lý ACK, slow start và các điều kiện triển khai khác.

## 5. Epoch và phản ứng khi có congestion

### 5.1. Epoch bắt đầu sau sự kiện congestion

Một **epoch** là giai đoạn CUBIC tính mục tiêu cửa sổ từ một mốc thời gian sau sự kiện congestion. Ở đầu epoch, thuật toán lưu `W_max`, áp dụng mức giảm cwnd và tính `K`. Sau đó `t` tăng theo thời gian và hàm cubic tạo mục tiêu mới.

Nếu có congestion event mới, epoch hiện tại kết thúc và thuật toán cập nhật thông tin cho epoch tiếp theo. Vì vậy, đường cong không phải một lịch tăng cửa sổ cố định kéo dài mãi; nó được khởi tạo lại khi có sự kiện congestion.

### 5.2. Multiplicative decrease

Khi nhận tín hiệu congestion, CUBIC giảm cwnd theo hệ số nhân. Với `beta_cubic = 0.7`, mức giảm điển hình là khoảng 30%:

```text
Trước congestion:  cwnd = 1000 segments
Sau congestion:    cwnd ≈ 700 segments
W_max:             1000 segments
```

Sau khi giảm, CUBIC tăng trở lại theo hàm thời gian. Việc giảm nhanh giúp giảm lượng dữ liệu mới đưa vào mạng; quá trình tăng trở lại giúp tìm dung lượng khả dụng.

### 5.3. Fast convergence

Một số triển khai CUBIC dùng **fast convergence** để tránh nhiều luồng CUBIC cùng hội tụ quanh một mức `W_max` cũ khi liên tục có congestion. Nếu một sự kiện congestion mới xảy ra ở mức cửa sổ thấp hơn `W_max` trước đó, thuật toán có thể điều chỉnh mốc lịch sử xuống để hội tụ nhanh hơn với mức tải mới.

Fast convergence là một phần tinh chỉnh của thuật toán, không phải thao tác truyền lại packet. Cách áp dụng cụ thể phụ thuộc phiên bản CUBIC và TCP stack.

## 6. CUBIC, TCP Reno và TCP-friendly behavior

### 6.1. Reno tăng tuyến tính theo RTT

Trong congestion avoidance của TCP Reno cổ điển, cwnd thường tăng xấp xỉ một MSS mỗi RTT khi không có congestion. Do mức tăng gắn với RTT, luồng có RTT nhỏ có thể tăng cửa sổ nhanh hơn luồng có RTT lớn khi cùng chia sẻ một nút thắt.

CUBIC dùng thời gian từ sự kiện congestion để xác định mục tiêu tăng cửa sổ. Vì thế, tốc độ tăng không bị ràng buộc trực tiếp theo cách tuyến tính mỗi RTT như Reno, giúp hoạt động tốt hơn trên đường truyền có BDP lớn.

### 6.2. TCP-friendly region

CUBIC vẫn cần chia sẻ mạng với các TCP flow dùng thuật toán Reno hoặc thuật toán khác. Thuật toán duy trì một ước lượng tăng trưởng thân thiện với Reno, thường gọi là `W_est`, và kết hợp nó với mục tiêu cubic. Ở mức khái quát, cwnd không chỉ được quyết định bởi một điểm trên đường cong cubic; TCP-friendly behavior có thể chi phối khi nó cho tốc độ tăng phù hợp hơn.

Điều này giúp CUBIC tránh chiếm quá nhiều dung lượng khi cạnh tranh với luồng TCP Reno trong một số điều kiện. Tuy nhiên, công bằng thực tế còn phụ thuộc RTT, số luồng, chính sách hàng đợi, loss, ECN và thuật toán của các bên tham gia.

### 6.3. Không phải mọi TCP đều dùng CUBIC

CUBIC được dùng rộng rãi, chẳng hạn trong nhiều cấu hình Linux, nhưng không phải mặc định của mọi hệ điều hành, thiết bị hoặc ứng dụng. Một TCP stack có thể dùng Reno, BBR hoặc thuật toán khác; người quản trị cũng có thể thay đổi lựa chọn nếu nền tảng hỗ trợ.

Khi phân tích hiệu năng, cần xác định thuật toán congestion control thực sự đang được dùng trên sender. Không nên nhìn thấy một đường cong tăng cửa sổ rồi mặc định đó là CUBIC nếu chưa kiểm tra cấu hình hoặc số liệu của TCP stack.

## 7. CUBIC trên đường truyền có BDP lớn

### 7.1. Bandwidth-Delay Product

BDP ước lượng lượng dữ liệu cần có trên đường truyền để lấp đầy một liên kết ở tốc độ nhất định trong một RTT:

\[
BDP = Bandwidth \times RTT
\]

Ví dụ, đường truyền 1 Gb/s với RTT 80 ms có:

\[
1.000.000.000 \times 0.08 = 80.000.000\ bits
\]

Tương đương khoảng 10 MB dữ liệu đang bay trên đường truyền theo đơn vị thập phân. Nếu cửa sổ TCP nhỏ hơn nhiều mức này, sender có thể không tận dụng hết băng thông dù liên kết còn khả năng truyền.

### 7.2. Vì sao CUBIC hữu ích?

Sau một sự kiện loss, một kết nối có BDP lớn có thể cần khôi phục cwnd lên hàng nghìn hoặc hàng chục nghìn segment. CUBIC dùng hàm tăng theo thời gian và có thể tăng nhanh hơn khi vượt qua `W_max`, giúp tìm lại dung lượng lớn hiệu quả hơn so với tăng tuyến tính chậm trong nhiều trường hợp.

Tuy nhiên, CUBIC không xóa bỏ giới hạn do RTT, mất gói, receive window, CPU, pacing, NIC hoặc máy chủ. Nếu receiver quảng bá `rwnd` nhỏ, tăng cwnd cũng không làm sender vượt qua giới hạn flow control.

### 7.3. Đánh đổi

- Tăng cửa sổ nhanh giúp tận dụng dung lượng nhưng có thể làm hàng đợi tăng nếu mạng không còn chỗ trống.
- Giảm cửa sổ khi có congestion giúp ổn định mạng nhưng làm thông lượng tạm thời giảm.
- Cửa sổ tăng theo thời gian giúp ít phụ thuộc trực tiếp vào RTT hơn Reno cổ điển, nhưng vẫn cần ACK và feedback từ mạng.
- Nhiều flow cùng chạy có thể tạo tương tác phức tạp; một flow đơn lẻ không đại diện cho hành vi công bằng của toàn mạng.

## 8. Đọc số liệu CUBIC trong thực tế

### 8.1. Linux: xác định thuật toán congestion control

Trên Linux, có thể xem thuật toán đang được chọn và các thuật toán có sẵn:

```bash
sysctl net.ipv4.tcp_congestion_control
sysctl net.ipv4.tcp_available_congestion_control
```

Lệnh đầu hiển thị lựa chọn congestion control mặc định cho kết nối TCP mới theo cấu hình hệ thống. Lệnh thứ hai liệt kê thuật toán kernel hiện hỗ trợ. Một kết nối đã được thiết lập có thể có lựa chọn riêng tùy socket và ứng dụng.

### 8.2. Quan sát socket bằng `ss`

Có thể xem thông tin TCP chi tiết:

```bash
ss -tin
```

Tùy kernel và iproute2, đầu ra có thể hiển thị một số trường như:

- `cubic`: tên congestion control của socket.
- `cwnd`: congestion window, thường biểu diễn bằng số segment.
- `ssthresh`: ngưỡng giữa slow start và congestion avoidance.
- `rtt` và `rttvar`: RTT ước lượng và độ biến thiên.
- `retrans`: thông tin retransmission.
- `pacing_rate` hoặc `delivery_rate`: tốc độ gửi được pacing hoặc tốc độ giao nhận ước lượng.

Tên trường và mức chi tiết tùy phiên bản. `ss -ti` là ảnh chụp tại một thời điểm; muốn hiểu đường cong cwnd, cần lấy mẫu theo thời gian và đối chiếu với sự kiện ACK/loss.

### 8.3. Đo thông lượng bằng `iperf3`

Có thể dùng `iperf3` giữa hai máy kiểm thử để quan sát throughput TCP:

Trên máy chủ:

```bash
iperf3 -s
```

Trên máy khách:

```bash
iperf3 -c 192.0.2.40 -t 30
```

Đo theo chiều ngược lại:

```bash
iperf3 -c 192.0.2.40 -R -t 30
```

Thay địa chỉ bằng máy chủ kiểm thử bạn có quyền sử dụng. Kết quả throughput không tự cho biết CUBIC đã dùng cwnd bao nhiêu; hãy kết hợp `ss -ti`, thống kê retransmission và packet capture. Không chạy tải lớn trên mạng sản xuất nếu chưa được phép.

### 8.4. Wireshark và tcpdump

Wireshark giúp xem ACK, sequence number, retransmission, duplicate ACK, SACK và ECN nếu có. Một số display filter hữu ích:

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.flags.ece == 1
tcp.flags.cwr == 1
```

Có thể thu capture bằng:

```bash
sudo tcpdump -ni eth0 -s 0 -w cubic-test.pcap 'tcp and host 192.0.2.40'
```

Packet capture không trực tiếp hiển thị toàn bộ biến nội bộ của CUBIC như `W_max`, `K` hoặc `cwnd` ở từng thời điểm. Dùng capture để xác định tín hiệu trên dây, sau đó đối chiếu số liệu socket và kernel để hiểu phản ứng của thuật toán.

## 9. Quy trình điều tra throughput TCP biến động

Khi throughput tăng rồi giảm theo chu kỳ hoặc không đạt kỳ vọng, hãy kiểm tra theo thứ tự:

1. Xác định congestion control đang dùng trên sender; không mặc định đó là CUBIC.
2. Đo RTT, RTT variation, throughput và mất gói trong cùng khoảng thời gian.
3. Quan sát `cwnd`, `ssthresh`, retransmission và delivery rate bằng công cụ hệ điều hành nếu có.
4. Đối chiếu packet capture để tìm duplicate ACK, SACK, retransmission, ECN hoặc out-of-order.
5. Xác định sự kiện congestion nào khiến cwnd giảm và thời điểm epoch mới bắt đầu.
6. Nếu dùng CUBIC, theo dõi `cwnd` sau sự kiện loss: mức giảm, thời gian quay lại gần `W_max` và hành vi khi vượt qua mốc đó.
7. Kiểm tra `rwnd` để loại trừ giới hạn do receiver; Zero Window là vấn đề flow control, không phải CUBIC tự giảm cwnd.
8. Kiểm tra BDP, MSS, pacing, CPU, NIC, máy chủ và các flow cạnh tranh trên cùng liên kết.
9. Lặp lại phép đo với tải và chiều truyền đại diện, tránh kết luận từ một lần speed test.

Một cwnd giảm trùng thời điểm retransmission là dấu hiệu cần điều tra, nhưng packet capture đơn lẻ không luôn xác định được thuật toán nội bộ đã phản ứng ra sao. Hãy kết hợp telemetry của sender và quan sát trên đường truyền.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| CUBIC tăng cwnd một MSS mỗi RTT | Đó là mô hình tuyến tính của Reno cổ điển; CUBIC dùng hàm bậc ba theo thời gian và có TCP-friendly behavior. |
| `W_max` là kích thước cửa sổ sau khi giảm | `W_max` là cửa sổ trước sự kiện congestion gần nhất; cwnd sau giảm xấp xỉ `beta_cubic × W_max`. |
| `beta=0.7` nghĩa là giảm 70% | Với hệ số nhân 0.7, cửa sổ còn khoảng 70%, tức giảm khoảng 30%. |
| `K` là RTT | `K` là thời gian từ đầu epoch đến điểm hàm cubic đạt `W_max`; nó không phải RTT. |
| CUBIC thay thế ACK và retransmission | CUBIC điều chỉnh cwnd; TCP vẫn dùng sequence number, ACK và loss recovery. |
| CUBIC kiểm soát bộ đệm receiver | Receive window/rwnd làm việc đó; CUBIC điều khiển congestion window/cwnd. |
| CUBIC bảo đảm throughput cao nhất | Hiệu năng còn phụ thuộc RTT, loss, BDP, rwnd, pacing, máy đầu cuối và các flow cạnh tranh. |
| Wireshark hiển thị trực tiếp toàn bộ đường cong CUBIC | Capture cho thấy packet và tín hiệu; cần telemetry TCP stack để quan sát cwnd và trạng thái nội bộ. |

## 11. Tự kiểm tra

**Tình huống 1:** Cwnd trước sự kiện congestion là 800 segment. Với `beta_cubic = 0.7`, cửa sổ sau giảm xấp xỉ bao nhiêu?

**Gợi ý:** `0.7 × 800 = 560 segment`. Cửa sổ giảm khoảng 30%.

**Tình huống 2:** `W_max = 1.000`, `C = 0.4`, `beta_cubic = 0.7`. Công thức tính `K` là gì và giá trị xấp xỉ bao nhiêu?

**Gợi ý:** `K = cuberoot(W_max × (1 - beta_cubic) / C) = cuberoot(750)`, xấp xỉ 9,09 giây theo quy ước đơn vị của ví dụ.

**Tình huống 3:** Khi `t = K`, `W_cubic(t)` bằng bao nhiêu?

**Gợi ý:** Thành phần `C(t-K)^3` bằng 0, nên `W_cubic(K) = W_max`.

**Tình huống 4:** Một kết nối có `cwnd` lớn nhưng receiver quảng bá `rwnd` nhỏ. Sender có thể gửi vượt rwnd vì CUBIC tăng nhanh không?

**Gợi ý:** Không. Lượng dữ liệu đang bay bị giới hạn bởi giá trị nhỏ hơn giữa cwnd và rwnd, cùng các quy tắc TCP khác.

**Tình huống 5:** Throughput giảm và Wireshark báo retransmission. Có thể kết luận ngay CUBIC đang được dùng không?

**Gợi ý:** Không. Retransmission là tín hiệu loss recovery; cần kiểm tra cấu hình congestion control hoặc thông tin socket để xác định thuật toán thực tế.

## Kết luận

CUBIC điều chỉnh congestion window theo thời gian kể từ sự kiện congestion gần nhất. Hàm bậc ba đưa cwnd từ mức đã giảm trở lại `W_max`, tăng chậm quanh mốc đó rồi tăng nhanh hơn khi thăm dò dung lượng mới. `beta_cubic` xác định mức giảm nhân, `K` xác định thời điểm hàm đạt lại `W_max`, còn `C` điều khiển độ cong. CUBIC hữu ích trên các đường truyền có BDP lớn và vẫn cần phối hợp với ACK, SACK, loss recovery, TCP-friendly behavior và receive window. Khi chẩn đoán, hãy kết hợp throughput, RTT, cwnd, retransmission, rwnd và packet capture để xác định giới hạn nằm ở mạng hay ở endpoint.
