# Congestion Window, Receive Window và lượng dữ liệu đang bay

TCP không thể gửi dữ liệu liên tục mà bỏ qua khả năng tiếp nhận của máy nhận hoặc tình trạng của mạng. Nó dùng hai giới hạn cửa sổ độc lập: **Receive Window (rwnd)** do bên nhận quảng bá để bảo vệ bộ đệm của chính nó, và **Congestion Window (cwnd)** do bên gửi duy trì để tránh làm quá tải đường truyền. Số dữ liệu đã gửi nhưng chưa được xác nhận cũng ảnh hưởng đến lượng dữ liệu mới có thể đưa lên mạng.

Trong một kết nối TCP, lượng dữ liệu đang chờ xác nhận thường được gọi là **FlightSize** hoặc dữ liệu đang bay (bytes in flight). Ở mức khái quát, bên gửi phải tuân thủ giới hạn nhỏ hơn giữa cwnd và rwnd. Phần dung lượng còn trống sau khi trừ dữ liệu đang bay mới là lượng dữ liệu có thể gửi thêm.

Sau bài học, bạn có thể phân biệt điều khiển luồng với điều khiển tắc nghẽn, tính giới hạn gửi hiệu dụng, đọc ví dụ cwnd/rwnd/FlightSize, giải thích ACK clocking và bandwidth-delay product, đồng thời dùng công cụ mạng để nhận biết một kết nối đang bị giới hạn bởi máy nhận hay bởi đường truyền.

## 1. Ba đại lượng cần theo dõi

### Congestion Window (cwnd)

**cwnd** là giới hạn do TCP ở phía gửi duy trì đối với lượng dữ liệu chưa được xác nhận có thể tồn tại trên đường truyền. Nó thuộc trạng thái nội bộ của bên gửi; TCP không gửi một trường có tên cwnd trong header cho peer.

cwnd phản ánh đánh giá của thuật toán congestion control về lượng dữ liệu mạng có thể xử lý an toàn. Nó có thể tăng khi truyền thành công và nhận ACK, hoặc giảm khi TCP phát hiện dấu hiệu tắc nghẽn như mất gói hay ECN congestion marking.

### Receive Window (rwnd)

**rwnd** là cửa sổ nhận mà bên nhận quảng bá trong trường Window của TCP header. Nó cho biết lượng dữ liệu bổ sung mà bên nhận có thể tiếp nhận vào bộ đệm tại thời điểm quảng bá, tính tương đối với byte tiếp theo mà bên nhận mong đợi.

rwnd thay đổi theo dung lượng bộ đệm còn trống và cách ứng dụng đọc dữ liệu. Khi ứng dụng đọc nhanh, bộ đệm được giải phóng và bên nhận có thể quảng bá cửa sổ lớn hơn. Khi ứng dụng đọc chậm hoặc ngừng đọc, cửa sổ có thể thu nhỏ, thậm chí về 0.

### FlightSize (dữ liệu đang bay)

**FlightSize** là lượng dữ liệu đã gửi nhưng chưa được xác nhận tích lũy. Trong mô hình đơn giản, có thể xem nó là tổng byte TCP đang chờ ACK. Nó không phải số byte ứng dụng vừa ghi trong một lần write(), cũng không nhất thiết là số byte đang thực sự nằm giữa hai router ở đúng thời điểm quan sát.

Trong các thuật toán phục hồi có SACK, bên gửi có thể dùng thêm ước lượng như Pipe để tính dữ liệu còn được xem là đang truyền trên mạng. Vì vậy, FlightSize và Pipe có vai trò liên quan nhưng không phải lúc nào cũng là cùng một đại lượng.

| Đại lượng | Ai duy trì/quảng bá? | Mục đích |
|---|---|---|
| cwnd | Bên gửi, nội bộ TCP | Giới hạn dữ liệu đang chờ xác nhận để kiểm soát tắc nghẽn |
| rwnd | Bên nhận quảng bá qua TCP Window | Bảo vệ bộ đệm nhận, điều khiển luồng |
| FlightSize | Bên gửi ước lượng từ dữ liệu chưa được ACK | Cho biết đã sử dụng bao nhiêu dung lượng cửa sổ |

## 2. Giới hạn gửi hiệu dụng

Ở mức cơ bản, TCP giới hạn lượng dữ liệu chưa được xác nhận bởi giá trị nhỏ hơn giữa cwnd và rwnd:

~~~text
EffectiveWindow = min(cwnd, rwnd)
~~~

Lượng dữ liệu mới có thể gửi thêm được ước lượng bằng:

~~~text
SendableData = max(0, min(cwnd, rwnd) - FlightSize)
~~~

Công thức là mô hình dễ dùng để hiểu hai giới hạn cửa sổ. Trong triển khai thực tế, số byte gửi được còn phụ thuộc dữ liệu ứng dụng sẵn có, sequence number, kích thước segment, pacing, thuật toán phục hồi và các quy tắc TCP khác.

### Ví dụ 1: congestion window là giới hạn nhỏ hơn

Giả sử:

- cwnd = 48 KiB
- rwnd = 64 KiB
- FlightSize = 32 KiB

Giới hạn hiệu dụng là:

~~~text
min(48 KiB, 64 KiB) = 48 KiB
~~~

Lượng dữ liệu có thể gửi thêm:

~~~text
48 KiB - 32 KiB = 16 KiB
~~~

Máy nhận có thể nhận thêm 64 KiB, nhưng bên gửi chỉ được phép có 48 KiB chưa xác nhận theo cwnd. Vì vậy, ở thời điểm này congestion control là giới hạn chặt hơn.

### Ví dụ 2: receive window là giới hạn nhỏ hơn

Giả sử:

- cwnd = 80 KiB
- rwnd = 24 KiB
- FlightSize = 20 KiB

Giới hạn hiệu dụng là 24 KiB. Lượng dữ liệu có thể gửi thêm:

~~~text
24 KiB - 20 KiB = 4 KiB
~~~

Đường truyền có thể chịu được lượng dữ liệu lớn hơn theo cwnd, nhưng máy nhận chỉ quảng bá 24 KiB. Ở đây flow control là giới hạn chặt hơn.

### Ví dụ 3: không còn chỗ trong cửa sổ nhận

Nếu rwnd = 24 KiB và FlightSize đã là 24 KiB, bên gửi không thể đưa thêm dữ liệu mới vào cửa sổ nhận cho đến khi nhận được ACK hoặc cập nhật cửa sổ phù hợp. Điều đó không tự động có nghĩa mạng bị tắc nghẽn; máy nhận có thể chỉ chưa đọc dữ liệu khỏi bộ đệm.

## 3. Điều khiển luồng và điều khiển tắc nghẽn giải quyết hai vấn đề khác nhau

**Flow control** bảo vệ máy nhận. Nó ngăn bên gửi đưa vào quá nhiều dữ liệu khiến bộ đệm nhận bị tràn. rwnd là tín hiệu trực tiếp của cơ chế này.

**Congestion control** bảo vệ mạng trên đường đi. Nhiều luồng cùng truyền có thể làm hàng đợi router tăng, độ trễ tăng và packet bị loại bỏ. cwnd giúp bên gửi điều chỉnh lượng dữ liệu chưa được xác nhận theo tín hiệu mà TCP quan sát được.

| Câu hỏi | Flow control | Congestion control |
|---|---|---|
| Bảo vệ ai/cái gì? | Bộ đệm của máy nhận | Các liên kết và hàng đợi trên đường mạng |
| Giới hạn chính | rwnd | cwnd |
| Tín hiệu quan trọng | Window được quảng bá từ peer | ACK, mất gói, ECN và thuật toán của bên gửi |
| Ví dụ bị giới hạn | Ứng dụng nhận đọc socket quá chậm | Router bị quá tải hoặc đường truyền có mất gói do tắc nghẽn |

Hai cơ chế hoạt động đồng thời. Một kết nối có thể có rwnd rất lớn nhưng cwnd nhỏ do mạng đang có dấu hiệu tắc nghẽn. Ngược lại, cwnd có thể lớn nhưng rwnd nhỏ vì ứng dụng nhận chưa tiêu thụ dữ liệu.

Không nên kết luận “mạng chậm” chỉ từ việc bên gửi không phát thêm segment. Hãy xác định giới hạn đang chặn là rwnd, cwnd, ứng dụng không có dữ liệu để gửi, hay một yếu tố khác.

## 4. ACK giải phóng chỗ và tạo nhịp gửi

Khi bên gửi truyền dữ liệu, FlightSize tăng. Khi ACK tích lũy tiến lên, một phần dữ liệu được xác nhận và không còn chiếm chỗ trong lượng dữ liệu đang chờ ACK. Bên gửi có thể đưa thêm dữ liệu vào cửa sổ nếu cả cwnd và rwnd cho phép.

~~~text
Trước ACK:
cwnd = 40 KiB
rwnd = 64 KiB
FlightSize = 40 KiB
SendableData = 0 KiB

Sau khi ACK xác nhận 12 KiB:
FlightSize = 28 KiB
SendableData = min(40, 64) - 28 = 12 KiB
~~~

ACK vì vậy có hai vai trò liên quan:

- Xác nhận dữ liệu đã đến liên tục, giúp bên gửi cập nhật FlightSize.
- Cung cấp nhịp phản hồi để bên gửi điều chỉnh tốc độ gửi.

Ý tưởng bên gửi phát dữ liệu, nhận ACK rồi tiếp tục phát được gọi là **ACK clocking**. Nó giúp lượng dữ liệu đưa vào mạng gắn với tốc độ dữ liệu được xác nhận quay về. Pacing có thể phân bố các lần gửi đều hơn theo thời gian thay vì dồn toàn bộ dữ liệu thành một burst.

ACK clocking không có nghĩa cứ một ACK thì luôn được gửi đúng một segment. Một ACK có thể xác nhận nhiều segment; delayed ACK, SACK, pacing và thuật toán congestion control làm nhịp gửi thực tế phức tạp hơn.

## 5. cwnd thay đổi theo congestion control

cwnd không phải một hằng số. TCP điều chỉnh nó theo phản hồi của mạng. Các thuật toán khác nhau có cách tăng/giảm khác nhau; dưới đây là mô hình kinh điển để hiểu nguyên lý.

### Slow start

Khi bắt đầu kết nối hoặc sau một số sự kiện timeout, cwnd thường được đặt ở mức khởi đầu theo quy tắc của TCP implementation. Trong slow start, cwnd tăng nhanh theo số ACK xác nhận dữ liệu mới. Với mô hình cổ điển, nó có thể tăng xấp xỉ một MSS cho mỗi ACK mới, dẫn đến tăng gần gấp đôi trong một RTT khi có đủ ACK.

Slow start không có nghĩa gửi ngay ở tốc độ tối đa. cwnd vẫn giới hạn lượng dữ liệu đang chờ xác nhận và tăng theo phản hồi.

### Congestion avoidance

Khi cwnd đạt ngưỡng slow start threshold (ssthresh), thuật toán cổ điển chuyển sang congestion avoidance, tăng cwnd chậm hơn, thường xấp xỉ một MSS mỗi RTT trong mô hình AIMD của TCP Reno.

### Khi phát hiện mất gói

Mất gói có thể được phát hiện qua duplicate ACK, SACK hoặc retransmission timeout. Trong TCP Reno cổ điển:

- Fast retransmit có thể được kích hoạt sau đủ duplicate ACK.
- Fast recovery giảm cửa sổ tắc nghẽn theo quy tắc của Reno rồi tiếp tục truyền ở tốc độ thấp hơn.
- RTO thường dẫn đến phản ứng mạnh hơn, đặt lại cwnd về mức khởi đầu nhỏ và khởi động lại slow start.

Các thuật toán hiện đại như CUBIC hoặc BBR có cách điều chỉnh khác. Một số dùng mô hình tăng trưởng theo thời gian hoặc ước lượng băng thông/RTT thay vì áp dụng chính xác quy tắc Reno. Vì vậy, các con số và đường cong cwnd trong ví dụ giáo khoa không mô tả mọi hệ điều hành.

### ECN

Nếu hai đầu và thiết bị mạng hỗ trợ Explicit Congestion Notification (ECN), router có thể đánh dấu packet để báo tắc nghẽn thay vì chỉ loại bỏ packet. TCP có thể phản ứng với dấu hiệu ECN bằng cách giảm tốc độ hoặc cwnd theo thuật toán. ECN không thay thế flow control; nó cung cấp thêm tín hiệu cho congestion control.

## 6. Bandwidth-Delay Product cho biết lượng dữ liệu cần có trên đường truyền

**Bandwidth-Delay Product (BDP)** là tích giữa băng thông và thời gian khứ hồi (RTT) hoặc độ trễ được xét theo mô hình đường truyền. Với phép tính cửa sổ TCP thường dùng, ta lấy băng thông theo bit/giây nhân RTT theo giây rồi chia 8 để đổi sang byte:

~~~text
BDP (bytes) = Bandwidth (bits/s) × RTT (s) / 8
~~~

BDP ước lượng lượng dữ liệu cần đang bay để sử dụng hết dung lượng một đường truyền trong điều kiện lý tưởng.

Ví dụ, đường truyền có băng thông 100 Mbit/s và RTT 40 ms:

~~~text
BDP = 100,000,000 × 0.040 / 8
    = 500,000 bytes
    ≈ 488.3 KiB
~~~

Nếu cửa sổ hiệu dụng nhỏ hơn nhiều so với BDP, bên gửi có thể không có đủ dữ liệu đang bay để giữ đường truyền bận liên tục. Nếu cwnd và rwnd đều đủ lớn nhưng throughput vẫn thấp, cần xem thêm mất gói, pacing, ứng dụng, CPU, giới hạn máy chủ và chất lượng đường truyền.

Để tận dụng đường truyền, cửa sổ hiệu dụng thường cần đủ lớn so với BDP. Tuy nhiên, tăng cửa sổ không tự động làm throughput tăng vô hạn; nó còn phụ thuộc congestion control, khả năng nhận, mất gói và các nút thắt khác.

## 7. Window scaling và giới hạn 16 bit

Trường Window trong TCP header có độ dài 16 bit, nên giá trị thô lớn nhất là 65,535 byte. Với đường truyền có BDP lớn, cửa sổ 64 KiB có thể quá nhỏ để giữ đủ dữ liệu đang bay.

TCP Window Scale option cho phép hai đầu thương lượng hệ số mở rộng trong các segment SYN của bắt tay. Sau khi thương lượng, giá trị window trong các segment thông thường được hiểu bằng:

~~~text
Effective receive window = Window field × 2^scale
~~~

Hệ số scale được thương lượng theo từng chiều. Trường Window trong chính các segment SYN không được áp dụng scale; giá trị mở rộng được dùng sau khi bắt tay theo quy tắc của TCP.

Window scaling cho phép cửa sổ nhận lớn hơn nhiều so với 65,535 byte, phù hợp với các kết nối băng thông cao và RTT dài. Nếu một đầu không quảng bá hoặc không hỗ trợ tùy chọn này trong bắt tay, kết nối sẽ bị giới hạn theo cửa sổ không mở rộng.

Khi phân tích Wireshark, hãy phân biệt giá trị Window field thô trong header với cửa sổ đã được scale. Nhìn một giá trị thô nhỏ không đủ để kết luận rwnd thực tế nhỏ nếu Window Scale đã được thương lượng.

## 8. Zero window và persist behavior

Nếu bộ đệm nhận không còn chỗ, bên nhận có thể quảng bá **rwnd = 0**. Đây là thông báo flow control rằng bên gửi tạm thời không được đưa thêm dữ liệu thông thường vào bộ đệm nhận.

Điều này thường xảy ra khi:

- Ứng dụng nhận ngừng đọc socket.
- Ứng dụng xử lý dữ liệu chậm hơn tốc độ dữ liệu đến.
- Bộ đệm socket nhỏ hoặc có nhiều dữ liệu đang chờ được ứng dụng tiêu thụ.
- Tiến trình nhận bị treo hoặc bị quá tải.

Khi nhận zero window, bên gửi tạm dừng truyền dữ liệu mới theo cửa sổ nhận và có thể dùng **zero-window probe** theo cơ chế persist để kiểm tra khi nào cửa sổ mở lại. Persist timer giúp tránh tình trạng hai đầu mắc kẹt vĩnh viễn nếu một cập nhật cửa sổ bị mất.

Zero window khác với mất gói:

- Zero window là tín hiệu rõ ràng từ peer rằng bộ đệm nhận hiện không có chỗ.
- Mất gói là dữ liệu hoặc ACK không đến được nơi nhận; bên gửi thường phải suy luận từ ACK, retransmission hoặc timeout.
- Zero window chủ yếu phản ánh flow control; mất gói do tắc nghẽn thường tác động đến congestion control.

Khi ứng dụng nhận đọc dữ liệu và giải phóng bộ đệm, nó có thể quảng bá window update với giá trị lớn hơn 0. Bên gửi sau đó có thể tiếp tục truyền.

## 9. Ví dụ tổng hợp: xác định giới hạn nào đang chặn

Một máy khách truyền file tới máy chủ. Tại một thời điểm, số liệu ước lượng như sau:

| Đại lượng | Giá trị |
|---|---:|
| cwnd | 96 KiB |
| rwnd | 32 KiB |
| FlightSize | 28 KiB |
| EffectiveWindow | 32 KiB |
| SendableData | 4 KiB |

Máy nhận đang là giới hạn nhỏ hơn. Dù congestion window cho phép đến 96 KiB chưa xác nhận, bên gửi chỉ được phép có 32 KiB trong cửa sổ nhận. FlightSize đã chiếm 28 KiB, nên chỉ còn 4 KiB dung lượng có thể gửi thêm.

Nếu ứng dụng máy chủ đọc socket chậm, rwnd có thể giảm dần. Khi rwnd về 0, bên gửi dừng dữ liệu mới và có thể phát zero-window probe. Trong trường hợp này, tăng cwnd sẽ không giải quyết vấn đề; cần tìm lý do ứng dụng nhận không tiêu thụ dữ liệu.

Ngược lại, nếu rwnd là 128 KiB, cwnd là 24 KiB và FlightSize là 24 KiB, congestion window đang là giới hạn. Cần xem RTT, ACK, retransmission, ECN và thuật toán congestion control thay vì tập trung vào bộ đệm nhận.

## 10. Quan sát trên Linux

Lệnh ss có thể hiển thị thông tin TCP nội bộ của socket, tùy phiên bản kernel và quyền truy cập:

~~~bash
# Xem thông tin chi tiết các kết nối TCP
ss -tin

# Lọc kết nối đến một địa chỉ peer
ss -tin dst 203.0.113.20

# Xem thống kê TCP tổng thể
nstat -az
~~~

Trong đầu ra chi tiết của ss, có thể gặp các thông tin như RTT, cwnd, retransmission, delivery rate và thông tin bộ đệm. Không phải mọi phiên bản kernel/ss đều hiển thị cùng trường. Đây là góc nhìn từ máy đang chạy lệnh; muốn biết trạng thái ở peer cần quan sát tại peer hoặc qua packet capture.

## 11. Quan sát trên Windows và Wireshark

Windows có thể hiển thị endpoint và trạng thái TCP bằng PowerShell:

~~~powershell
# Xem các kết nối TCP đã thiết lập
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

# Xem thống kê TCP tổng thể
Get-NetTCPStatistics
~~~

Các lệnh này hữu ích để xác định kết nối và xem thống kê tổng thể. Chúng không cung cấp trực tiếp cwnd theo từng socket như một số công cụ Linux có thể hiển thị; dùng packet capture hoặc công cụ chẩn đoán chuyên sâu để phân tích thêm.

Trong Wireshark, các display filter hữu ích:

~~~text
# Window bằng 0
tcp.window_size_value == 0

# Wireshark nhận diện zero window
tcp.analysis.zero_window

# Cập nhật receive window
tcp.analysis.window_update

# Segment làm đầy cửa sổ theo phân tích của Wireshark
tcp.analysis.window_full

# Dữ liệu đang bay được Wireshark ước lượng
tcp.analysis.bytes_in_flight

# Retransmission được nhận diện
tcp.analysis.retransmission
~~~

Trường filter có thể thay đổi theo phiên bản Wireshark. Hãy dùng autocomplete hoặc mở TCP details để kiểm tra tên trường. Đặc biệt, bytes_in_flight do Wireshark suy ra từ trace; nó không phải phép đo trực tiếp cwnd nội bộ của sender.

## 12. Quy trình chẩn đoán khi TCP gửi chậm

Khi một luồng TCP có throughput thấp, hãy phân tích theo thứ tự:

1. **Xác định endpoint và chiều dữ liệu:** chọn đúng TCP stream, IP/cổng nguồn và đích.
2. **Xem receive window:** rwnd có nhỏ dần hoặc về 0 không? Có window update sau đó không?
3. **Xem dữ liệu đang bay:** bytes in flight có liên tục chạm một giới hạn hay không?
4. **Tìm mất gói:** có duplicate ACK, SACK, retransmission hoặc RTO không?
5. **Xem RTT và ACK clocking:** ACK có về đều không, RTT có tăng bất thường không?
6. **Đối chiếu cwnd nếu có thể:** trên Linux dùng ss -ti; nhớ cwnd là trạng thái nội bộ của sender.
7. **Kiểm tra ứng dụng nhận:** tiến trình có đọc socket đủ nhanh không, CPU hoặc bộ đệm có bị quá tải không?
8. **Đối chiếu đường truyền:** kiểm tra băng thông, RTT, ECN, hàng đợi và các thiết bị trung gian.

Một số cách diễn giải:

- rwnd về 0, có zero-window probe: tập trung vào ứng dụng nhận và bộ đệm socket.
- rwnd lớn nhưng bytes in flight nhỏ, cwnd nhỏ: có thể sender đang bị giới hạn bởi congestion control hoặc ứng dụng không cấp dữ liệu đủ nhanh.
- retransmission tăng, ACK tiến chậm: kiểm tra mất gói, tắc nghẽn và đường truyền.
- cwnd lớn, rwnd lớn nhưng throughput thấp: kiểm tra RTT/BDP, pacing, ứng dụng, CPU và giới hạn ngoài TCP.

Không kết luận nguyên nhân chỉ từ một chỉ số. Hãy đối chiếu thời điểm, cả hai chiều truyền và số liệu ở hai đầu.

## 13. Những nhầm lẫn thường gặp

- **cwnd không phải rwnd.** cwnd bảo vệ mạng; rwnd bảo vệ bộ đệm nhận.
- **cwnd không phải trường trong TCP header.** Nó là trạng thái nội bộ của sender.
- **FlightSize không phải tổng dữ liệu ứng dụng đã gửi trong suốt phiên.** Nó chỉ mô tả dữ liệu đang chờ xác nhận theo mô hình TCP.
- **Giới hạn gửi là min(cwnd, rwnd).** Chỉ tăng một cửa sổ không giúp ích nếu cửa sổ còn lại nhỏ hơn.
- **ACK tiến lên không đồng nghĩa ứng dụng đã xử lý dữ liệu.** ACK xác nhận dữ liệu đến ngăn xếp TCP ở đầu nhận.
- **Zero window không giống mất gói.** Zero window là tín hiệu flow control từ peer.
- **Window field thô có thể đã được scale.** Phải kiểm tra Window Scale option trong bắt tay.
- **BDP là công cụ ước lượng, không phải tốc độ thực tế được bảo đảm.** Mất gói, pacing, ứng dụng và congestion control vẫn ảnh hưởng throughput.

## Tự kiểm tra

1. cwnd = 64 KiB, rwnd = 48 KiB và FlightSize = 32 KiB. Theo mô hình cơ bản, bên gửi có thể đưa thêm bao nhiêu dữ liệu vào cửa sổ?
2. Một kết nối có cwnd lớn nhưng rwnd bằng 0. Vì sao bên gửi vẫn phải dừng dữ liệu mới?
3. Vì sao ACK có thể giải phóng chỗ trong FlightSize và tạo nhịp cho dữ liệu tiếp theo?
4. Đường truyền có băng thông 200 Mbit/s và RTT 20 ms. BDP xấp xỉ bao nhiêu byte?
5. Wireshark hiển thị zero window. Bạn nên kiểm tra thành phần nào trước khi giảm congestion window?

**Gợi ý trả lời:** (1) EffectiveWindow = min(64, 48) = 48 KiB; SendableData = 48 - 32 = 16 KiB. (2) rwnd do bên nhận quảng bá để bảo vệ bộ đệm; cửa sổ nhận bằng 0 không cho phép thêm dữ liệu thông thường dù cwnd lớn. (3) ACK xác nhận byte đã nhận, làm giảm dữ liệu đang chờ xác nhận; sender có thể gửi thêm nếu cwnd và rwnd còn chỗ. (4) 200,000,000 × 0.020 / 8 = 500,000 byte, xấp xỉ 488.3 KiB. (5) Kiểm tra ứng dụng nhận, tốc độ đọc socket và bộ đệm nhận; zero window là tín hiệu flow control.
