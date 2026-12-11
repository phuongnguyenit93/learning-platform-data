# Window Scale và kết nối có tích băng thông–độ trễ lớn

TCP dùng trường **Window** trong header để bên nhận thông báo lượng dữ liệu mà nó còn có thể tiếp nhận. Trường này có độ rộng 16 bit, nên nếu không có cơ chế mở rộng, giá trị quảng bá tối đa chỉ là 65.535 byte. Với một kết nối có RTT lớn và đường truyền tốc độ cao, 65.535 byte có thể quá nhỏ để giữ đường truyền luôn đầy dữ liệu.

TCP giải quyết giới hạn này bằng tùy chọn **Window Scale**. Hai đầu thương lượng hệ số mở rộng trong quá trình bắt tay; sau đó giá trị Window 16 bit được diễn giải theo hệ số đã thống nhất. Nhờ vậy, receiver có thể quảng bá cửa sổ lớn hơn nhiều, phù hợp với các đường truyền có **Bandwidth-Delay Product (BDP)** cao.

Trong module NETWORK_PROTOCOL_TCP_UDP, cần phân biệt cửa sổ nhận của TCP với cửa sổ tắc nghẽn do sender quản lý. Window Scale mở rộng khả năng biểu diễn receive window (rwnd); nó không tự tăng congestion window (cwnd), không tăng tốc độ đường truyền và cũng không tự cấp phát thêm bộ nhớ. Hiệu năng thực tế còn phụ thuộc RTT, buffer, ứng dụng, congestion control và năng lực của cả hai đầu.

## 1. Receive Window làm nhiệm vụ gì?

TCP là giao thức truyền luồng byte tin cậy. Receiver phải có bộ đệm để lưu dữ liệu đã nhận trước khi ứng dụng đọc. Nếu sender gửi nhanh hơn tốc độ ứng dụng đọc, bộ đệm có thể đầy. Để tránh tình trạng này, receiver quảng bá **Receive Window (rwnd)** trong TCP header.

rwnd cho sender biết receiver còn có thể tiếp nhận bao nhiêu byte trong sequence space. Khi ứng dụng đọc dữ liệu khỏi socket, bộ đệm trống thêm và receiver có thể quảng bá cửa sổ lớn hơn. Nếu bộ đệm gần đầy, receiver quảng bá cửa sổ nhỏ hơn; nếu không còn chỗ, nó có thể quảng bá cửa sổ bằng 0.

Sender phải tuân theo cả flow control và congestion control. Mô hình khái quát của giới hạn dữ liệu chưa được xác nhận đang lưu thông trên mạng là:

\[
SendLimit = \min(rwnd,\ cwnd)
\]

Trong đó:

- **rwnd** do receiver quảng bá, bảo vệ bộ đệm của máy nhận.
- **cwnd** do sender duy trì, điều tiết lượng dữ liệu trên đường mạng để hạn chế nghẽn.
- **FlightSize** là lượng dữ liệu đã gửi nhưng chưa được xác nhận; dữ liệu mới chỉ có thể gửi khi còn chỗ trong giới hạn hữu hiệu.

Nếu rwnd nhỏ hơn cwnd, flow control giới hạn tốc độ gửi. Nếu cwnd nhỏ hơn rwnd, congestion control giới hạn tốc độ gửi. Vì vậy, tăng rwnd bằng Window Scale chỉ giúp khi receive window thực sự là nút thắt.

## 2. Bandwidth-Delay Product (BDP) là gì?

**Bandwidth-Delay Product (BDP)** là tích giữa băng thông của đường truyền và thời gian khứ hồi (RTT). Nó biểu thị lượng dữ liệu cần có trên đường truyền để có thể sử dụng hết băng thông trong một chu kỳ RTT.

Khi băng thông tính bằng bit/giây và RTT tính bằng giây, kết quả là bit. Chia cho 8 để đổi sang byte:

\[
BDP\ (bytes) = \frac{Bandwidth\ (bits/s)\times RTT\ (s)}{8}
\]

Ví dụ, một đường truyền có băng thông 10 Gbit/s và RTT 80 ms:

\[
BDP = \frac{10.000.000.000 \times 0,08}{8}
     = 100.000.000\ bytes
\]

Tức khoảng 100 MB theo đơn vị thập phân. Có thể hình dung đường truyền như một ống: băng thông quyết định lượng dữ liệu có thể đi qua mỗi giây, còn RTT quyết định dữ liệu mất bao lâu để đi hết một vòng. Đường truyền càng nhanh và RTT càng lớn thì lượng dữ liệu cần nằm trên đường truyền cùng lúc càng nhiều.

~~~text
Sender                                      Receiver
  |                                            |
  |---- dữ liệu đang lưu thông trên mạng ---->|
  |                                            |
  |<---------------- ACK ----------------------|
  |                                            |
  <--------------- một RTT ------------------->

BDP = lượng dữ liệu cần đang "trên đường"
      để giữ đường truyền bận trong một RTT.
~~~

Để đạt thông lượng gần bằng băng thông đường đi, TCP thường cần có đủ dữ liệu đang bay, với cửa sổ nhận và cửa sổ tắc nghẽn đủ lớn so với BDP. Đây là điều kiện cần trong mô hình đơn giản; ứng dụng vẫn phải có dữ liệu để gửi, receiver phải đọc đủ nhanh và mạng không bị giới hạn bởi các nút thắt khác.

## 3. Vì sao cửa sổ 65.535 byte có thể quá nhỏ?

Trường Window cơ bản trong TCP header có 16 bit. Giá trị lớn nhất biểu diễn được là:

\[
2^{16}-1 = 65.535\ bytes
\]

Nếu không thương lượng Window Scale, rwnd không thể quảng bá vượt quá mức này. Với RTT 80 ms, giới hạn thông lượng lý thuyết do cửa sổ nhận có thể ước tính:

\[
Throughput \approx \frac{65.535 \times 8}{0,08}
               \approx 6,55\ Mbit/s
\]

Đây là giới hạn gần đúng trong điều kiện một RTT dữ liệu đang bay và rwnd là nút thắt; thông lượng thực tế có thể thấp hơn vì header, ACK, congestion window, ứng dụng, mất gói và các giới hạn khác.

So sánh với ví dụ đường truyền 10 Gbit/s, RTT 80 ms có BDP khoảng 100 MB. Cửa sổ 65.535 byte nhỏ hơn BDP hơn một nghìn lần. Sender sẽ phải chờ ACK giải phóng chỗ trong receive window trước khi gửi thêm dữ liệu, dù đường truyền vật lý còn rất nhiều dung lượng.

Hiện tượng này thường gặp trên đường truyền tốc độ cao, mạng WAN liên lục địa, liên kết vệ tinh hoặc các tuyến có RTT dài. Ngay cả mạng trung tâm dữ liệu cũng có thể có BDP đáng kể nếu tốc độ rất cao.

## 4. Window Scale mở rộng trường Window như thế nào?

TCP Window Scale được định nghĩa trong RFC 7323. Đây là một tùy chọn TCP được trao đổi trong các segment SYN của quá trình bắt tay. Tùy chọn gồm:

- Kind = 3.
- Length = 3 byte.
- Shift count (S) có giá trị từ 0 đến 14.

Sau khi thương lượng thành công, giá trị 16 bit trong trường Window của các segment không phải SYN được nhân với hệ số \(2^S\) để suy ra receive window thực tế:

\[
rwnd = WindowField \times 2^S
\]

Ví dụ, nếu trường Window có giá trị 50.000 và shift count là 11:

\[
rwnd = 50.000 \times 2^{11}
     = 102.400.000\ bytes
\]

Giá trị quảng bá khi đó xấp xỉ 102,4 MB, lớn hơn nhiều so với giới hạn 65.535 byte của trường cơ bản.

Shift count tối đa là 14. Do đó, giá trị Window 16 bit lớn nhất có thể biểu diễn cửa sổ tối đa về mặt định dạng là:

\[
65.535 \times 2^{14}
= 1.073.725.440\ bytes
\]

Tức gần 1 GiB. Đây là giới hạn biểu diễn lý thuyết của tùy chọn, không có nghĩa hệ điều hành tự cấp phát gần 1 GiB buffer cho mỗi kết nối.

## 5. Hai đầu phải thương lượng Window Scale

Window Scale được thương lượng trong handshake vì mỗi đầu cần thông báo cách diễn giải trường Window mà chính nó gửi cho peer.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN + Window Scale (shift C)
    S-->>C: SYN-ACK + Window Scale (shift S)
    C->>S: ACK
    Note over C,S: Nếu cả hai đầu đã gửi tùy chọn,<br/>Window Scale được dùng cho kết nối
    S-->>C: ACK + Window field được diễn giải theo shift S
    C->>S: Data + Window field được diễn giải theo shift C
~~~

Quy tắc quan trọng:

1. Mỗi đầu gửi shift count trong SYN mà nó phát ra. Shift count đó áp dụng cho các giá trị Window mà đầu đó quảng bá về sau.
2. Hai đầu phải cùng gửi tùy chọn Window Scale trong SYN tương ứng thì cơ chế scaling mới được bật cho kết nối.
3. Nếu một đầu không gửi tùy chọn, kết nối không dùng Window Scale và receive window bị giới hạn bởi trường 16 bit cơ bản.
4. Trường Window trong chính các segment SYN không được scale. Việc nhân với hệ số chỉ áp dụng cho các segment không phải SYN sau khi thương lượng.
5. Mỗi hướng có thể có shift count khác nhau vì buffer và chính sách receive window của hai đầu không nhất thiết giống nhau.

Window Scale không phải một giá trị được gửi lặp trong mọi packet. Hai đầu lưu shift count đã thương lượng và dùng nó để diễn giải trường Window ở các segment tiếp theo.

Nếu kết nối đã thiết lập mà không thương lượng Window Scale, không thể bật tùy chọn này giữa chừng cho chính kết nối đó. Muốn dùng scaling, cần thiết lập một kết nối TCP mới với tùy chọn được gửi trong handshake.

## 6. Tính shift count cần thiết từ BDP

Giả sử receiver muốn quảng bá một cửa sổ ít nhất bằng BDP. Ta cần chọn shift count S sao cho:

\[
65.535 \times 2^S \ge BDP
\]

Với BDP 100.000.000 byte:

- Shift 10 cho cửa sổ tối đa \(65.535 \times 1.024 = 67.107.840\) byte, chưa đủ.
- Shift 11 cho cửa sổ tối đa \(65.535 \times 2.048 = 134.215.680\) byte, đủ biểu diễn 100 MB.

Do đó, shift count 11 là mức nhỏ nhất có thể biểu diễn cửa sổ ít nhất bằng BDP trong ví dụ này. Receiver vẫn phải có buffer đủ lớn và thực sự quảng bá một giá trị Window tương ứng.

Một số ví dụ BDP khác:

| Băng thông | RTT | BDP gần đúng |
|---:|---:|---:|
| 100 Mbit/s | 40 ms | 0,5 MB |
| 1 Gbit/s | 80 ms | 10 MB |
| 10 Gbit/s | 80 ms | 100 MB |
| 10 Gbit/s | 150 ms | 187,5 MB |

BDP tăng tuyến tính theo băng thông và RTT. Nếu RTT tăng gấp đôi mà băng thông giữ nguyên, lượng dữ liệu cần đang bay cũng tăng gấp đôi. Nếu băng thông tăng gấp mười mà RTT không đổi, BDP tăng gấp mười.

## 7. Window Scale không tự tạo thêm bộ nhớ

Window Scale chỉ mở rộng cách biểu diễn giá trị rwnd trong TCP header. Receive window thực tế vẫn bị giới hạn bởi buffer của socket, bộ nhớ hệ điều hành và tốc độ ứng dụng đọc dữ liệu.

Ví dụ, hai đầu đã thương lượng shift count 11, nên định dạng cho phép quảng bá cửa sổ lớn. Nhưng nếu receiver chỉ có 8 MB buffer trống, nó không thể quảng bá 100 MB dữ liệu có thể nhận. Tùy hệ điều hành, buffer có thể được tự động điều chỉnh trong giới hạn cấu hình hoặc được ứng dụng đặt rõ ràng.

Nếu ứng dụng đọc socket chậm, receive buffer có thể đầy và rwnd giảm. Nếu ứng dụng ngừng đọc hoàn toàn, receiver có thể quảng bá zero window. Khi đó, sender tạm dừng gửi dữ liệu mới cho đến khi receiver gửi window update cho biết đã có chỗ.

Một cửa sổ lớn cũng tiêu thụ tài nguyên. Nếu server có hàng chục nghìn kết nối đồng thời, cho phép mỗi kết nối giữ buffer rất lớn có thể tạo áp lực bộ nhớ đáng kể. Cấu hình phải cân bằng giữa thông lượng mỗi kết nối và tổng số kết nối.

## 8. Linux: kiểm tra Window Scale và receive buffer

Trên Linux, có thể kiểm tra trạng thái hỗ trợ Window Scale:

~~~bash
sysctl net.ipv4.tcp_window_scaling
~~~

Giá trị bật cho biết kernel cho phép sử dụng Window Scale. Tùy chọn phải được bật khi kết nối bắt tay để có hiệu lực; thay đổi cấu hình không làm một kết nối đã thiết lập tự thương lượng lại.

Xem các giới hạn receive buffer TCP:

~~~bash
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_moderate_rcvbuf
~~~

Trên Linux, tcp_rmem thường hiển thị ba giá trị tương ứng mức tối thiểu, mặc định và tối đa cho receive buffer TCP. tcp_moderate_rcvbuf điều khiển cơ chế tự điều chỉnh receive buffer trong các trường hợp hỗ trợ. Cách kernel sử dụng buffer còn phụ thuộc phiên bản, memory pressure, ứng dụng và các giới hạn socket khác.

Có thể xem thông tin socket TCP:

~~~bash
ss -ti
ss -tinm
~~~

Các trường hiển thị tùy phiên bản kernel và iproute2. Thông tin như RTT, congestion window, receive space hoặc bộ nhớ socket giúp đánh giá liệu giới hạn nằm ở receive buffer, congestion control hay nơi khác.

Không nên tăng buffer lên mức tối đa một cách máy móc. Hãy đo BDP, quan sát thông lượng và RTT, rồi điều chỉnh từng bước trong môi trường đại diện. Với hệ thống có nhiều kết nối, cần đo tổng bộ nhớ sử dụng khi tải tăng.

## 9. Đo thông lượng trên kết nối có BDP lớn

iperf3 có thể tạo luồng TCP kiểm tra giữa hai máy. Chạy server ở đầu nhận:

~~~bash
iperf3 -s
~~~

Từ đầu gửi, chạy thử nghiệm:

~~~bash
iperf3 -c 198.51.100.10 -t 30
~~~

Thay địa chỉ ví dụ bằng địa chỉ máy thử nghiệm. Có thể so sánh một luồng và nhiều luồng song song:

~~~bash
iperf3 -c 198.51.100.10 -t 30 -P 4
~~~

Nếu nhiều luồng đạt tổng thông lượng cao hơn đáng kể so với một luồng, có thể một kết nối đơn chưa khai thác hết đường truyền. Nguyên nhân có thể liên quan đến cwnd, rwnd, BDP, CPU, pacing, mất gói hoặc cấu hình buffer. Nhiều luồng song song không chứng minh Window Scale đang tắt; cần kiểm tra trực tiếp handshake và cửa sổ quảng bá.

Để xem khả năng dùng socket buffer cụ thể, iperf3 hỗ trợ tùy chọn -w trên các phiên bản phù hợp:

~~~bash
iperf3 -c 198.51.100.10 -t 30 -w 16M
~~~

Tùy chọn này yêu cầu buffer socket theo cách iperf3 và hệ điều hành hỗ trợ; hệ thống vẫn có thể áp dụng giới hạn. Đừng dùng bài test trên đường truyền sản xuất nếu chưa được phép, vì nó tạo lưu lượng tải đáng kể.

## 10. Đọc Window Scale trong Wireshark

Khi bắt gói, hãy kiểm tra cả SYN của client và SYN-ACK của server. Trong phần TCP Options, tìm **Window Scale** và ghi lại shift count mỗi đầu quảng bá.

Một số display filter hữu ích:

~~~text
tcp.options.wscale.shift
tcp.window_size_value
tcp.window_size
tcp.analysis.window_full
tcp.analysis.zero_window
tcp.analysis.window_update
~~~

Trong Wireshark, tcp.window_size_value thường biểu thị giá trị thô trong trường Window; tcp.window_size là giá trị cửa sổ đã được tính theo scaling khi có thông tin thương lượng. Hãy xem chi tiết packet để xác định shift count được quảng bá bởi đúng đầu gửi ACK.

Một quy trình đọc capture:

1. Tìm SYN đầu tiên và kiểm tra có tùy chọn Window Scale hay không.
2. Tìm SYN-ACK và kiểm tra đầu kia có gửi tùy chọn Window Scale hay không.
3. Ghi lại shift count của từng phía; mỗi shift count áp dụng cho trường Window mà phía đó gửi.
4. Chọn một ACK sau handshake, đọc giá trị Window thô và giá trị đã scale.
5. Theo dõi window update, zero window và các khoảng thời gian receiver không đọc dữ liệu.
6. So sánh rwnd với cwnd và FlightSize nếu công cụ hoặc endpoint cung cấp.

Nếu capture bắt đầu sau handshake, có thể không có đủ thông tin để xác định scaling đã được thương lượng. Khi đó, cần bắt lại từ lúc thiết lập kết nối hoặc dùng thông tin socket ở endpoint.

## 11. Phân biệt giới hạn receive window với congestion window

Một kết nối có BDP lớn vẫn có thể truyền chậm dù Window Scale đã được thương lượng. Một số nguyên nhân:

- **rwnd nhỏ:** receiver buffer thấp, ứng dụng đọc chậm hoặc hệ điều hành không tăng receive buffer đủ lớn.
- **cwnd nhỏ:** congestion control chưa tăng đủ cửa sổ, hoặc vừa giảm do mất gói.
- **RTT cao:** cùng một cửa sổ dữ liệu tạo ra thông lượng thấp hơn khi RTT tăng.
- **Mất gói:** retransmission và congestion control có thể làm giảm tốc độ gửi.
- **Ứng dụng không cấp đủ dữ liệu:** sender không có dữ liệu mới để lấp đường truyền.
- **CPU hoặc NIC giới hạn:** máy gửi/nhận không xử lý được tốc độ packet cần thiết.
- **Thiết bị trung gian giới hạn:** firewall, proxy, shaping hoặc tunnel có thể giới hạn thông lượng.

Mô hình thông lượng đơn giản:

\[
Throughput \lesssim \frac{\min(cwnd,\ rwnd)}{RTT}
\]

Biểu thức này giả định dữ liệu luôn sẵn sàng gửi và bỏ qua overhead, pacing, mất gói, thời gian xử lý và các giới hạn khác. Nó giúp xác định cửa sổ hữu hiệu có đủ lớn so với BDP hay không, nhưng không thay thế phép đo thực tế.

Window Scale chỉ xử lý giới hạn biểu diễn của rwnd. Nếu cwnd vẫn nhỏ hơn BDP, tăng rwnd sẽ không tự làm thông lượng đạt băng thông đường truyền. Ngược lại, nếu cwnd đủ lớn nhưng rwnd nhỏ, receiver flow control sẽ là nút thắt.

## 12. Zero Window và Window Update

Khi receive buffer đầy, receiver có thể quảng bá Window bằng 0. Sender ngừng gửi dữ liệu mới theo luồng thông thường và chờ receiver thông báo cửa sổ mở lại. Khi ứng dụng đọc dữ liệu và giải phóng buffer, receiver gửi **Window Update** để quảng bá dung lượng mới.

Nếu receiver không gửi window update kịp thời, sender có thể phải dùng **zero-window probe** theo quy tắc TCP để kiểm tra xem cửa sổ đã mở lại chưa. Đây là cơ chế khác với retransmission do mất dữ liệu.

Window Scale cũng áp dụng cho giá trị cửa sổ được quảng bá sau khi thương lượng. Một giá trị Window field bằng 0 vẫn biểu thị cửa sổ bằng 0 sau scaling. Hệ số mở rộng không thể biến một buffer đã đầy thành buffer trống.

Trong Wireshark, các dấu hiệu như zero window, window update và zero-window probe giúp nhận diện receiver đang không tiêu thụ dữ liệu đủ nhanh. Cần xem thêm log ứng dụng, tốc độ đọc socket, bộ nhớ và CPU của receiver.

## 13. Buffer quá lớn và độ trễ

Tăng receive buffer có thể cần thiết để khai thác đường truyền BDP lớn, nhưng buffer lớn không phải lúc nào cũng tốt. Nếu ứng dụng đọc chậm và dữ liệu xếp hàng lâu trong socket hoặc các hàng đợi mạng, thời gian chờ có thể tăng. Trong mạng có hàng đợi quá sâu, hiện tượng này liên quan đến **bufferbloat**.

Một số nguyên tắc:

- Chọn buffer đủ để đáp ứng BDP mục tiêu và dao động tải hợp lý.
- Theo dõi RTT khi nhàn rỗi và khi có tải; RTT tăng mạnh dưới tải có thể là dấu hiệu hàng đợi tích tụ.
- Dùng congestion control và quản lý hàng đợi phù hợp ở mạng để hạn chế độ trễ do buffer.
- Không đặt buffer tối đa cực lớn cho mọi socket nếu số kết nối đồng thời cao.
- Kiểm tra ứng dụng có đọc socket thường xuyên và xử lý dữ liệu đúng tốc độ hay không.

Receive buffer lớn không trực tiếp buộc TCP gửi toàn bộ dung lượng đó ngay lập tức. Sender vẫn bị giới hạn bởi cwnd và dữ liệu đang có. Tuy nhiên, nó cho phép nhiều dữ liệu hơn được nhận và xếp hàng nếu sender có thể gửi; vì vậy phải quan sát cả độ trễ và thông lượng.

## 14. Những lỗi thường gặp

- **Nghĩ Window Scale làm trường Window dài hơn 16 bit:** không đúng. Trường vẫn 16 bit; giá trị được nhân với hệ số đã thương lượng.
- **Chỉ cần một đầu gửi Window Scale:** không đúng. Hai đầu phải gửi tùy chọn trong SYN tương ứng để scaling được dùng.
- **Áp dụng scaling cho Window field trong SYN:** không đúng. Giá trị Window trong SYN không được scale.
- **Nghĩ shift count là buffer được cấp phát:** không đúng. Shift count chỉ xác định hệ số diễn giải; buffer thực tế phụ thuộc hệ điều hành và ứng dụng.
- **Tăng rwnd đồng nghĩa tăng cwnd:** không đúng. rwnd là flow control, cwnd là congestion control.
- **Nghĩ BDP bằng tốc độ đường truyền:** không đúng. BDP là băng thông nhân RTT và biểu thị lượng dữ liệu cần đang bay.
- **Tăng buffer không giới hạn để tăng throughput:** có thể gây áp lực bộ nhớ và tăng độ trễ khi hàng đợi tích tụ.
- **Không thấy Window Scale trong capture giữa phiên nên kết luận không có scaling:** capture có thể bắt đầu sau handshake; cần quan sát SYN/SYN-ACK hoặc endpoint.
- **Thấy một luồng chậm và bốn luồng nhanh hơn nên kết luận do Window Scale:** nhiều yếu tố khác như cwnd, CPU, pacing, loss và ứng dụng cũng ảnh hưởng; cần kiểm tra window negotiation và số liệu socket.

## 15. Ghi nhớ

- BDP bằng băng thông nhân RTT; nó biểu thị lượng dữ liệu cần có trên đường truyền để giữ đường truyền tốc độ cao luôn bận trong một RTT.
- Trường Window TCP cơ bản có 16 bit, tối đa 65.535 byte nếu không thương lượng Window Scale.
- Window Scale dùng tùy chọn TCP trong SYN để mở rộng cách diễn giải trường Window bằng hệ số \(2^S\), với S từ 0 đến 14.
- Mỗi đầu quảng bá shift count cho cửa sổ nhận mà chính nó gửi; cả hai đầu phải thương lượng thì scaling mới hoạt động.
- Trường Window trong SYN không được scale; các segment không phải SYN sau handshake mới dùng hệ số đã thương lượng.
- Window Scale mở rộng rwnd, không tăng cwnd và không tự cấp phát buffer.
- Muốn khai thác đường truyền BDP lớn, rwnd và cwnd đều cần đủ lớn, ứng dụng phải cung cấp/tiêu thụ dữ liệu đủ nhanh.
- Buffer lớn cần được cân bằng với bộ nhớ và độ trễ; theo dõi RTT, zero window và window update để phát hiện receiver bị nghẽn.
- Khi chẩn đoán, kiểm tra Window Scale ở SYN/SYN-ACK, giá trị Window thô và đã scale, socket buffer, cwnd, RTT và thông lượng đo được.

Khi một kết nối tốc độ cao nhưng RTT dài không đạt thông lượng kỳ vọng, hãy tính BDP trước, sau đó xác định giới hạn nằm ở rwnd, cwnd hay năng lực xử lý của endpoint. Window Scale cho phép TCP biểu diễn cửa sổ nhận đủ lớn; hiệu quả thực tế chỉ xuất hiện khi buffer, ứng dụng và congestion control cũng đáp ứng được yêu cầu của đường truyền.
