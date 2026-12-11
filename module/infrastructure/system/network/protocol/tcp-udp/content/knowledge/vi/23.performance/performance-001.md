# Bandwidth–Delay Product và kích thước cửa sổ cần thiết

Một đường truyền có băng thông rất cao vẫn có thể cho tốc độ TCP thấp nếu độ trễ lớn và lượng dữ liệu được phép truyền đồng thời quá nhỏ. Nguyên nhân thường liên quan đến **Bandwidth–Delay Product (BDP)**: lượng dữ liệu có thể nằm trên đường truyền trong một vòng thời gian khứ hồi (RTT).

TCP cần giữ đủ byte đang bay (bytes in flight) để đường truyền không bị rỗng trong lúc chờ ACK quay về. Nếu cửa sổ truyền nhỏ hơn BDP, sender có thể phải chờ ACK trước khi gửi thêm dữ liệu, khiến một phần băng thông không được sử dụng. Vì vậy, khi tối ưu TCP trên mạng có RTT cao, cần xem xét kích thước cửa sổ nhận, cửa sổ tắc nghẽn, TCP window scaling và buffer của socket.

Trong module NETWORK_PROTOCOL_TCP_UDP, bài học này giải thích mối quan hệ giữa băng thông, RTT và throughput; cách tính BDP; sự khác nhau giữa receive window (rwnd) và congestion window (cwnd); và cách kiểm tra cửa sổ trong hệ điều hành cùng Wireshark. Sau bài học, bạn có thể ước lượng lượng dữ liệu cần giữ trên đường truyền, nhận biết giới hạn cửa sổ 64 KiB và chẩn đoán khi TCP chưa tận dụng được băng thông.

## 1. BDP là gì?

**Bandwidth–Delay Product** là tích của băng thông đường truyền và độ trễ trên đường đó. Trong TCP, ta thường dùng RTT (Round-Trip Time) để ước lượng lượng dữ liệu cần được phép nằm đồng thời trên đường truyền:

~~~text
BDP (bits)  = bandwidth (bits/second) × RTT (seconds)
BDP (bytes) = bandwidth (bits/second) × RTT (seconds) ÷ 8
~~~

Ví dụ, một đường truyền có băng thông 1 Gbit/s và RTT 40 ms:

~~~text
BDP = 1,000,000,000 bit/s × 0.040 s
    = 40,000,000 bits
    = 5,000,000 bytes
    = 5 MB (xấp xỉ 4.77 MiB)
~~~

Nghĩa là khoảng 5 MB dữ liệu có thể đang được truyền hoặc chờ ACK quay về trong một RTT khi đường truyền được sử dụng đầy đủ. BDP không phải kích thước một packet hay một TCP segment; nó là lượng dữ liệu đang bay cần thiết để giữ đường truyền bận liên tục.

### Ví dụ BDP theo băng thông và RTT

| Băng thông | RTT | BDP xấp xỉ |
|---:|---:|---:|
| 100 Mbit/s | 50 ms | 625 KB |
| 1 Gbit/s | 40 ms | 5 MB |
| 10 Gbit/s | 80 ms | 100 MB |

Các giá trị KB/MB trong bảng dùng đơn vị thập phân. Khi cấu hình buffer, hệ điều hành thường hiển thị byte hoặc KiB/MiB; hãy kiểm tra đơn vị để tránh nhầm.

## 2. Vì sao cửa sổ nhỏ làm giảm throughput?

TCP gửi dữ liệu theo luồng byte. Sender có thể gửi một lượng byte nhất định trước khi cần thêm ACK. Lượng byte đang được phép nằm trên đường truyền bị giới hạn bởi các cửa sổ và trạng thái truyền tải.

Nếu cửa sổ hiệu dụng chỉ cho phép 64 KiB dữ liệu đang bay, còn BDP của đường truyền là 5 MB, sender không thể lấp đầy đường truyền. Khi gửi hết 64 KiB, sender phải chờ ACK tiến lên trước khi gửi thêm.

Một ước lượng đơn giản cho throughput tối đa do giới hạn cửa sổ:

~~~text
Throughput ≈ window_bytes ÷ RTT_seconds
~~~

Với cửa sổ 65.535 byte và RTT 40 ms:

~~~text
Throughput ≈ 65,535 ÷ 0.040
           ≈ 1,638,375 bytes/s
           ≈ 13.1 Mbit/s
~~~

Đường truyền 1 Gbit/s có thể bị giới hạn quanh 13 Mbit/s trong ví dụ này nếu cửa sổ hiệu dụng không thể lớn hơn 65.535 byte. Tốc độ thực tế còn phụ thuộc congestion control, mất gói, ứng dụng và chi phí giao thức.

~~~text
BDP của đường truyền:       [-------------------------- 5 MB --------------------------]
Cửa sổ TCP 64 KiB:          [-- 64 KiB --]

Phần lớn dung lượng đường truyền chưa được lấp đầy.
~~~

Nếu cửa sổ hiệu dụng đạt ít nhất BDP, sender có thể giữ đủ dữ liệu đang bay để sử dụng đường truyền liên tục, với điều kiện congestion control và các thành phần khác cho phép.

## 3. Cửa sổ nào giới hạn lượng dữ liệu đang bay?

Hai giới hạn TCP quan trọng là:

- **Receive window (rwnd):** do bên nhận quảng bá trong TCP header. Nó cho sender biết bên nhận còn có thể tiếp nhận bao nhiêu byte mà không làm tràn receive buffer. Đây là flow control.
- **Congestion window (cwnd):** trạng thái do sender duy trì theo thuật toán congestion control. Nó giới hạn lượng dữ liệu đang bay để tránh làm mạng quá tải. Cwnd không được gửi trực tiếp trong TCP header.

Ở mức khái niệm, lượng dữ liệu sender có thể giữ outstanding thường bị giới hạn bởi giá trị nhỏ hơn giữa rwnd và cwnd:

~~~text
Effective send window ≈ min(rwnd, cwnd)
~~~

Sender cũng cần có dữ liệu từ ứng dụng, send buffer đủ dùng, pacing và các giới hạn khác. Công thức trên mô tả giới hạn cửa sổ chính, không phải mô hình đầy đủ của mọi thuật toán TCP.

| Trường hợp | Giới hạn chính | Điều cần kiểm tra |
|---|---|---|
| rwnd nhỏ, cwnd lớn | Flow control phía nhận | Ứng dụng nhận có đọc kịp không, receive buffer có đủ không |
| cwnd nhỏ, rwnd lớn | Congestion control phía gửi | Loss, RTT, ECN, thuật toán congestion control |
| Cả hai đều lớn nhưng tốc độ thấp | Có thể là giới hạn khác | CPU, disk, ứng dụng, pacing, packet loss hoặc đường truyền |
| Ứng dụng không có dữ liệu gửi liên tục | Application-limited | Tốc độ tạo dữ liệu và hàng đợi gửi của ứng dụng |

Không nên tăng receive buffer để xử lý một vấn đề thực chất do congestion window nhỏ. Ngược lại, thay congestion control sẽ không sửa được tình trạng receiver quảng bá zero window vì ứng dụng không đọc dữ liệu.

## 4. Receive window bảo vệ bên nhận như thế nào?

TCP receiver quảng bá cửa sổ nhận để báo lượng không gian buffer còn có thể sử dụng. Sender không nên gửi vượt giới hạn này. Khi ứng dụng nhận đọc dữ liệu khỏi socket, buffer được giải phóng và receiver có thể quảng bá cửa sổ lớn hơn.

~~~text
Sender                              Receiver
  |                                    |
  |------ dữ liệu TCP ---------------->|
  |                                    | buffer nhận tăng
  |<----- ACK + advertised window -----|
  |                                    |
  |------ dữ liệu trong rwnd --------->|
  |                                    | ứng dụng đọc socket
  |<----- ACK + window update ---------|
  |                                    |
~~~

Nếu ứng dụng nhận xử lý chậm, receive buffer có thể đầy. Receiver quảng bá cửa sổ nhỏ dần và cuối cùng có thể quảng bá **zero window**. Sender tạm ngừng gửi dữ liệu mới cho đến khi receiver thông báo có thêm chỗ.

TCP có cơ chế persist để sender thăm dò khi cửa sổ nhận bằng 0, tránh trường hợp window update bị mất khiến kết nối chờ vô hạn. Zero-window probe không phải retransmission do mất dữ liệu và cũng không có nghĩa congestion window bằng 0.

## 5. Congestion window bảo vệ mạng như thế nào?

Cwnd do sender điều khiển và thay đổi theo thuật toán congestion control. Khi bắt đầu gửi, sender không nhất thiết được phép đưa toàn bộ BDP lên mạng ngay lập tức. Nó tăng lượng dữ liệu đang bay theo quy tắc của thuật toán, đồng thời giảm tốc độ khi phát hiện tắc nghẽn.

Những tín hiệu có thể ảnh hưởng cwnd:

- Mất packet hoặc retransmission.
- ACK tiến triển và dữ liệu được xác nhận.
- ECN marking nếu được sử dụng và thương lượng.
- RTT và các tín hiệu tắc nghẽn mà thuật toán theo dõi.

BDP cho biết kích thước cửa sổ cần thiết để tận dụng một đường truyền với băng thông và RTT nhất định. Nó không có nghĩa sender nên ép cwnd lên BDP bất kể trạng thái mạng. Congestion control vẫn quyết định mức gửi an toàn.

Một kết nối có rwnd 16 MB nhưng cwnd chỉ 500 KB sẽ bị giới hạn bởi cwnd. Một kết nối có cwnd 16 MB nhưng rwnd 500 KB sẽ bị giới hạn bởi receiver window. Cần quan sát cả hai phía trước khi kết luận.

## 6. TCP Window field và giới hạn 65.535 byte

TCP header có trường Window dài 16 bit. Nếu không dùng Window Scale option, giá trị quảng bá lớn nhất là 65.535 byte. Trên đường truyền có BDP lớn hơn nhiều, giới hạn này làm giảm throughput tối đa có thể đạt được.

Ví dụ với 1 Gbit/s và RTT 40 ms, BDP khoảng 5 MB. Cửa sổ 65.535 byte chỉ bằng khoảng 1.3% BDP. Kết nối khó tận dụng hết băng thông dù card mạng và đường truyền đều hỗ trợ 1 Gbit/s.

### Window Scaling

TCP Window Scale option được định nghĩa để cho phép quảng bá receive window lớn hơn 65.535 byte:

- Hai đầu thương lượng Window Scale option trong các segment SYN của handshake.
- Mỗi đầu quảng bá shift count của chính mình.
- Sau khi thương lượng, trường Window 16 bit trong các segment không phải SYN được diễn giải với hệ số 2 mũ shift.
- Shift count tối đa là 14, cho phép cửa sổ quảng bá xấp xỉ 1 GiB.
- Nếu hai đầu không thương lượng Window Scale, trường Window vẫn bị giới hạn ở 65.535 byte.

Ví dụ shift count bằng 7:

~~~text
Window field = 65,535
Scale factor = 2^7 = 128
Advertised window = 65,535 × 128
                  = 8,388,480 bytes
                  ≈ 8 MiB
~~~

Window Scale không làm thay đổi kích thước một TCP segment. Nó chỉ mở rộng cách diễn giải giá trị receive window được quảng bá. Option được thương lượng riêng theo mỗi chiều kết nối.

Một chi tiết quan trọng: giá trị Window trong SYN không được scale; shift count đã thương lượng được áp dụng cho các segment tiếp theo theo quy tắc TCP. Vì vậy, khi đọc packet capture, không nhân giá trị Window trong SYN như thể scaling đã có hiệu lực.

## 7. MSS, MTU và BDP là ba khái niệm khác nhau

Các khái niệm này thường bị nhầm:

- **MTU:** giới hạn kích thước packet tầng mạng trên một liên kết.
- **MSS (Maximum Segment Size):** lượng dữ liệu TCP tối đa trong một segment, không tính TCP/IP header.
- **BDP:** tổng lượng dữ liệu cần có thể nằm trên đường truyền trong một RTT.
- **TCP window:** giới hạn lượng dữ liệu chưa được ACK có thể đang outstanding.

Ví dụ, nếu MSS là 1460 byte và BDP là 5.000.000 byte:

~~~text
Số segment tương đương cần đang bay
≈ 5,000,000 ÷ 1,460
≈ 3,425 segments
~~~

Đây chỉ là phép ước lượng. Segment thực tế có thể nhỏ hơn MSS, và số segment còn phụ thuộc ACK, loss, congestion control, pacing và cấu trúc packet.

Tăng MSS không thay thế việc tăng cửa sổ. Tăng TCP window cũng không cho phép vượt MTU của đường truyền mà không có xử lý phân mảnh phù hợp.

## 8. Tính BDP trong thực tế

Hãy dùng băng thông bottleneck có thể đạt trên đường truyền và RTT đo được giữa hai endpoint. Đổi đơn vị trước khi nhân:

1. Chuyển băng thông sang bit/second.
2. Chuyển RTT từ millisecond sang second.
3. Nhân để được bit.
4. Chia 8 để được byte.
5. Nếu cần, chia tiếp cho 1024 hoặc 1.000.000 tùy đơn vị muốn hiển thị.

### Ví dụ: kết nối 10 Gbit/s, RTT 80 ms

~~~text
Bandwidth = 10,000,000,000 bit/s
RTT       = 0.080 s

BDP       = 10,000,000,000 × 0.080
          = 800,000,000 bits
          = 100,000,000 bytes
          = 100 MB (xấp xỉ 95.4 MiB)
~~~

Để một luồng TCP có cơ hội lấp đầy đường truyền này, lượng dữ liệu outstanding phải có khả năng tiến gần 100 MB, nếu không bị giới hạn bởi congestion control hoặc thành phần khác. Điều đó có thể yêu cầu receive buffer và các giới hạn bộ nhớ đủ lớn ở hai đầu.

### Ví dụ: RTT tăng nhưng băng thông không đổi

Với đường 1 Gbit/s:

| RTT | BDP |
|---:|---:|
| 5 ms | 625 KB |
| 20 ms | 2.5 MB |
| 40 ms | 5 MB |
| 100 ms | 12.5 MB |

RTT càng cao thì cần nhiều byte outstanding hơn để giữ cùng một tốc độ. Đây là lý do truyền dữ liệu qua đường liên lục địa hoặc vệ tinh có thể cần cửa sổ lớn dù tốc độ truy cập danh nghĩa rất cao.

## 9. Cần đặt socket buffer lớn bao nhiêu?

Để tận dụng một đường truyền có BDP lớn, receive window phải có khả năng quảng bá đủ lớn và sender phải có khả năng duy trì đủ dữ liệu outstanding. Socket buffer là một trong các tài nguyên liên quan:

- Receive buffer giữ dữ liệu đã đến nhưng ứng dụng chưa đọc.
- Send buffer giữ dữ liệu ứng dụng đã ghi nhưng kernel chưa gửi hết hoặc chưa thể giải phóng.
- TCP stack có thể tự điều chỉnh buffer theo RTT, tốc độ và hành vi ứng dụng.

Một quy tắc ước lượng ban đầu là đảm bảo buffer có khả năng hỗ trợ ít nhất BDP cho một luồng bulk transfer, sau đó đo thực tế. Tuy nhiên, không phải mọi hệ điều hành cần cấu hình thủ công bằng đúng một con số BDP. Một số stack dùng autotuning và cấp phát buffer động.

Không nên đặt buffer quá lớn cho mọi socket mà không đánh giá số lượng kết nối. Nếu 10.000 kết nối đều có thể giữ hàng chục MB, tổng bộ nhớ tiềm năng sẽ rất lớn. Cần cân bằng throughput, số kết nối, memory pressure và mức dữ liệu ứng dụng thực sự tiêu thụ.

## 10. Cấu hình và autotuning trên hệ điều hành

### Linux

Linux cung cấp các tham số TCP buffer và hỗ trợ window scaling. Có thể xem cấu hình hiện tại:

~~~bash
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_wmem
sysctl net.ipv4.tcp_window_scaling
~~~

tcp_rmem và tcp_wmem mô tả các mức buffer TCP tối thiểu, mặc định và tối đa theo cấu hình kernel. Chúng tương tác với autotuning và giới hạn bộ nhớ hệ thống. Giá trị thực tế của từng socket có thể khác các giá trị mặc định này.

Không nên sao chép một bộ sysctl từ máy chủ khác mà chưa đo. Hãy kiểm tra phiên bản kernel, số kết nối đồng thời, giới hạn bộ nhớ, workload và hành vi autotuning trước khi thay đổi.

### Windows

Windows hỗ trợ TCP receive window autotuning. Có thể xem trạng thái TCP global:

~~~powershell
netsh interface tcp show global
~~~

Kết quả có thể hiển thị mức receive window auto-tuning và các tính năng TCP khác. Không nên tắt autotuning chỉ vì muốn “cố định” cửa sổ; trước tiên hãy đo throughput, RTT, advertised window và tình trạng ứng dụng.

### SO_RCVBUF và SO_SNDBUF

Ứng dụng có thể dùng setsockopt() với SO_RCVBUF và SO_SNDBUF để yêu cầu thay đổi socket buffer. Cách hệ điều hành áp dụng giá trị, giới hạn tối đa và cách hiển thị có thể khác nhau. Trên một số nền tảng, giá trị được báo lại có thể đã được điều chỉnh hoặc tính thêm overhead nội bộ.

Tăng SO_RCVBUF không trực tiếp tăng cwnd. Tăng SO_SNDBUF cũng không buộc congestion control cho phép gửi nhanh hơn. Buffer lớn chỉ gỡ một giới hạn tài nguyên nếu buffer là nút thắt thực sự.

## 11. Đo throughput và quan sát cửa sổ

### Dùng iperf3

iperf3 đo throughput TCP giữa hai đầu. Trước hết, chạy một luồng để xem hiệu năng của một TCP connection:

~~~bash
# Trên máy nhận
iperf3 -s

# Trên máy gửi: một luồng TCP trong 30 giây
iperf3 -c 192.0.2.20 -t 30 -P 1

# Đo chiều ngược lại
iperf3 -c 192.0.2.20 -t 30 -P 1 -R
~~~

Sau đó có thể thử nhiều luồng bằng -P để xem tổng throughput thay đổi thế nào. Nhiều luồng có thể che một giới hạn per-flow, nhưng không chứng minh một luồng đơn đã được tối ưu. Chúng cũng có thể làm tăng tải CPU và cạnh tranh congestion control.

Tùy chọn -w của iperf3 yêu cầu kích thước socket buffer/window cho phép thử. Đây là biến thử nghiệm; kết quả còn phụ thuộc hệ điều hành và autotuning. Không nên dùng một giá trị -w lớn làm bằng chứng rằng BDP đã được đáp ứng nếu chưa kiểm tra cửa sổ thực tế.

### Quan sát TCP trên Linux bằng ss

~~~bash
# Xem thông tin TCP chi tiết cho các socket
ss -ti

# Lọc theo địa chỉ peer (điều chỉnh địa chỉ cho môi trường)
ss -ti dst 192.0.2.20
~~~

Tùy kernel và phiên bản iproute2, ss -ti có thể hiển thị RTT, congestion window, retransmission, pacing rate, delivery rate và các thông tin TCP khác. Dùng các trường thực tế có trong phiên bản hệ thống của bạn; đừng giả định mọi bản phân phối hiển thị giống hệt.

### Wireshark

Khi bắt gói, kiểm tra:

- TCP Window field trong từng chiều.
- Window Scale option trong SYN và SYN/ACK.
- Calculated window sau khi áp dụng scale.
- Zero Window và Window Update.
- Bytes in flight.
- Retransmission, duplicate ACK và RTT.

Các display filter thường hữu ích:

~~~text
# Một TCP connection
tcp.stream eq N

# SYN để xem Window Scale option
tcp.flags.syn == 1

# Zero Window
tcp.analysis.zero_window

# Window Update
tcp.analysis.window_update

# Retransmission
tcp.analysis.retransmission
~~~

Tên trường phân tích và cách hiển thị phụ thuộc phiên bản Wireshark. Khi xem trường Window trong SYN, nhớ rằng giá trị trong SYN chưa được scale. Đối với các segment sau khi hai đầu đã thương lượng Window Scale, hãy xem calculated window hoặc áp dụng đúng shift count của chiều quảng bá.

## 12. Chẩn đoán khi throughput thấp hơn kỳ vọng

Giả sử đường truyền 1 Gbit/s, RTT 40 ms, BDP khoảng 5 MB, nhưng một luồng TCP chỉ đạt 15 Mbit/s.

Một quy trình điều tra:

1. Đo RTT trong điều kiện tải và khi không tải.
2. Tính BDP theo bottleneck bandwidth và RTT.
3. Kiểm tra Window Scale đã được thương lượng trong handshake chưa.
4. Xem advertised receive window theo chiều dữ liệu.
5. Xem cwnd và bytes in flight ở sender nếu công cụ cung cấp.
6. Kiểm tra receiver có quảng bá zero window hoặc cửa sổ nhỏ kéo dài không.
7. Kiểm tra retransmission, duplicate ACK, loss và ECN.
8. Xác nhận ứng dụng liên tục cung cấp dữ liệu cho socket.
9. Kiểm tra CPU, disk, TLS, pacing và giới hạn của máy ảo/container.
10. So sánh một luồng và nhiều luồng, chiều gửi và chiều nhận.

Các mẫu triệu chứng:

| Triệu chứng | Hướng điều tra |
|---|---|
| Throughput gần window / RTT | Có thể bị giới hạn bởi cửa sổ |
| Advertised window nhỏ hoặc zero window | Receiver buffer hoặc ứng dụng đọc chậm |
| Rwnd lớn nhưng cwnd nhỏ | Congestion control, loss hoặc RTT |
| Cwnd và rwnd lớn nhưng throughput thấp | Ứng dụng, CPU, disk, pacing hoặc bottleneck khác |
| Một luồng chậm, nhiều luồng nhanh hơn nhiều | Giới hạn per-flow, congestion control hoặc cửa sổ; cần kiểm tra thêm |
| Throughput giảm khi RTT tăng | Có thể thiếu dữ liệu outstanding so với BDP |

Đừng kết luận chỉ từ một biểu đồ tốc độ. Cần đối chiếu cửa sổ, RTT, loss, bytes in flight và khả năng tạo/tiêu thụ dữ liệu của ứng dụng.

## 13. Ví dụ: truyền dữ liệu qua đường WAN

Một máy chủ gửi backup qua WAN 2 Gbit/s với RTT 60 ms:

~~~text
BDP = 2,000,000,000 × 0.060 ÷ 8
    = 15,000,000 bytes
    = 15 MB
~~~

Nếu cửa sổ hiệu dụng chỉ 1 MB:

~~~text
Throughput giới hạn gần đúng
= 1,000,000 ÷ 0.060
= 16,666,667 bytes/s
≈ 133 Mbit/s
~~~

Để tiến gần 2 Gbit/s, cần có khả năng duy trì khoảng 15 MB dữ liệu outstanding, đồng thời congestion control phải cho phép, receiver phải đọc đủ nhanh và đường truyền không có nút thắt khác.

Trong triển khai thực tế:

- Xác nhận Window Scaling hoạt động.
- Đo receive window và congestion window.
- Kiểm tra autotuning và giới hạn socket buffer.
- Theo dõi retransmission và RTT khi truyền backup.
- Tránh tăng buffer toàn hệ thống nếu chỉ một workload cần BDP lớn.
- Thử nghiệm với một luồng trước, sau đó mới đánh giá parallel streams.

## 14. BDP và hiệu năng UDP

BDP là khái niệm của đường truyền, không chỉ dành cho TCP. Một ứng dụng UDP cũng cần giữ đủ datagram đang bay để sử dụng băng thông, nhưng UDP không có rwnd/cwnd tích hợp như TCP.

Nếu ứng dụng gửi UDP theo từng request rồi chờ response trước khi gửi request tiếp theo, tốc độ có thể bị giới hạn bởi RTT:

~~~text
Throughput ≈ message_size ÷ RTT
~~~

Để tăng throughput, ứng dụng có thể cho phép nhiều datagram outstanding cùng lúc. Tuy nhiên, nó phải tự kiểm soát tốc độ, hàng đợi và phản ứng khi mất gói hoặc tắc nghẽn. Không được coi BDP là lý do để bắn một lượng datagram lớn không giới hạn.

TCP tự điều chỉnh lượng dữ liệu outstanding bằng flow control và congestion control. UDP thuần không làm việc đó cho ứng dụng.

## 15. Những nhầm lẫn thường gặp

- **BDP không phải MTU.** MTU giới hạn kích thước packet; BDP là lượng dữ liệu cần có thể đang bay trong một RTT.
- **BDP không phải kích thước một TCP segment.** Nó có thể tương đương hàng nghìn segment đang outstanding.
- **rwnd và cwnd có vai trò khác nhau.** Rwnd bảo vệ receiver; cwnd điều khiển tải lên mạng.
- **Tăng SO_RCVBUF không tự tăng cwnd.** Buffer chỉ giải quyết giới hạn nhận nếu đó là nút thắt.
- **Window Scale không thay đổi MSS.** Nó mở rộng cách diễn giải receive window 16 bit.
- **Window Scale phải được thương lượng trong handshake.** Không thể giả định kết nối cũ hoặc peer không hỗ trợ đã dùng scaling.
- **Window field trong SYN không được scale.** Scale áp dụng cho các segment sau khi option đã được thương lượng.
- **Một cửa sổ lớn không đảm bảo throughput cao.** Loss, congestion control, CPU và ứng dụng vẫn có thể giới hạn.
- **Nhiều luồng iperf3 không chứng minh một luồng đơn đã tối ưu.** Hãy đo riêng per-flow và tổng throughput.
- **Zero window không giống congestion.** Zero window phản ánh receiver không có chỗ nhận thêm dữ liệu.

## Tự kiểm tra

1. Đường truyền có băng thông 1 Gbit/s và RTT 40 ms. BDP xấp xỉ bao nhiêu byte?
2. Với cửa sổ hiệu dụng 65.535 byte và RTT 40 ms, throughput do cửa sổ giới hạn xấp xỉ bao nhiêu Mbit/s?
3. Rwnd và cwnd khác nhau ở điểm nào?
4. TCP Window Scale shift count bằng 7. Nếu trường Window là 65.535, advertised window được scale xấp xỉ bao nhiêu byte?
5. Vì sao tăng SO_RCVBUF không giải quyết được mọi trường hợp throughput thấp?
6. Wireshark thấy receiver quảng bá zero window. Nên kiểm tra thành phần nào trước?
7. Một ứng dụng UDP muốn giữ đường truyền bận liên tục. Nó cần tự quản lý những gì mà TCP đã có sẵn?

**Gợi ý trả lời:** (1) 1.000.000.000 × 0,040 ÷ 8 = 5.000.000 byte, tức khoảng 5 MB. (2) 65.535 ÷ 0,040 ≈ 1,64 MB/s, tương đương khoảng 13,1 Mbit/s. (3) Rwnd do receiver quảng bá để bảo vệ receive buffer; cwnd do sender duy trì để kiểm soát tắc nghẽn. (4) 65.535 × 128 = 8.388.480 byte, khoảng 8 MiB. (5) Throughput có thể bị giới hạn bởi cwnd, loss, RTT, CPU, ứng dụng hoặc đường truyền; SO_RCVBUF chỉ tác động một phần của flow control. (6) Kiểm tra ứng dụng nhận có đọc socket kịp không, receive queue/buffer và thời gian xử lý. (7) Ứng dụng phải quản lý số datagram outstanding, pacing, giới hạn hàng đợi, phản ứng với loss/RTT và congestion control phù hợp.
