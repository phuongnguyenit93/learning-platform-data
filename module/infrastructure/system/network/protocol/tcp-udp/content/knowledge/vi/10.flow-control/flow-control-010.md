# Phân biệt nghẽn bên nhận với nghẽn trên mạng

Khi một kết nối TCP truyền chậm, nguyên nhân có thể nằm ở máy nhận hoặc trên đường truyền. Nếu ứng dụng nhận đọc dữ liệu chậm, bộ đệm nhận dần đầy và TCP giảm **receive window (`rwnd`)** để bảo vệ máy nhận. Nếu mạng không đủ khả năng chuyển dữ liệu, thuật toán điều khiển tắc nghẽn của TCP điều chỉnh **congestion window (`cwnd`)** ở phía gửi. Cả hai đều có thể làm tốc độ truyền giảm, nhưng tín hiệu và cách xử lý khác nhau.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, tập trung vào khác biệt giữa TCP truyền luồng byte có kết nối và UDP chuyển datagram gọn nhẹ, cùng các đánh đổi về thứ tự, độ tin cậy và độ trễ. Nội dung này giúp đọc ACK, receive window, retransmission, ECN và packet capture để xác định điểm nghẽn trước khi thay đổi buffer hoặc cấu hình mạng.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt flow control bảo vệ máy nhận với congestion control bảo vệ mạng.
- Giải thích vai trò của `rwnd`, `cwnd`, ACK, zero window và retransmission.
- Nhận biết dấu hiệu ứng dụng nhận đọc chậm và dấu hiệu mạng bị tắc nghẽn.
- Hiểu vì sao chỉ nhìn throughput thấp hoặc một lần retransmission chưa đủ kết luận nguyên nhân.
- Dùng Wireshark và công cụ hệ điều hành để thu thập bằng chứng ở cả hai đầu.
- Phân tích tình huống receiver bottleneck, network bottleneck và hai vấn đề xuất hiện đồng thời.
- Chọn biện pháp xử lý phù hợp với nguyên nhân đã xác định.

## 1. Hai loại giới hạn làm TCP gửi chậm

TCP giới hạn lượng dữ liệu chưa được xác nhận có thể đang trên đường truyền bằng hai cửa sổ chính:

- **Receive window (`rwnd`)** do bên nhận quảng bá. Nó thể hiện khả năng tiếp nhận thêm dữ liệu của TCP phía nhận, dựa trên dung lượng bộ đệm và cách hệ điều hành quản lý bộ nhớ.
- **Congestion window (`cwnd`)** do bên gửi quản lý. Nó giới hạn lượng dữ liệu đang bay để tránh làm quá tải đường truyền và các router.

Có thể hình dung lượng dữ liệu TCP được phép gửi chưa xác nhận bị giới hạn bởi cửa sổ nhỏ hơn:

\[
\text{send allowance} \approx \min(rwnd, cwnd)
\]

Đây là mô hình khái quát. TCP còn xét dữ liệu đã gửi, byte đã ACK, giới hạn của ứng dụng, pacing, thuật toán congestion control và các điều kiện khác.

~~~text
Ứng dụng gửi
    |
    v
 TCP sender
    |
    +---- rwnd: receiver còn nhận được bao nhiêu?
    |
    +---- cwnd: mạng hiện cho phép gửi bao nhiêu?
    |
    v
 Dữ liệu được phép truyền (giới hạn bởi cửa sổ nhỏ hơn)
    |
    v
 Mạng --------------------------> TCP receiver
                                      |
                                      v
                                Receive buffer
                                      |
                                      v
                               Ứng dụng nhận
~~~

Nếu `rwnd` nhỏ hơn `cwnd`, khả năng tiếp nhận của receiver đang giới hạn lượng dữ liệu. Nếu `cwnd` nhỏ hơn `rwnd`, giới hạn chủ yếu đến từ congestion control. Trong một kết nối thật, hai giới hạn có thể cùng thay đổi và lần lượt trở thành yếu tố chi phối.

## 2. Nghẽn bên nhận: ứng dụng không tiêu thụ dữ liệu kịp

Nghẽn bên nhận (receiver-side bottleneck) xảy ra khi dữ liệu đến nhanh hơn tốc độ ứng dụng nhận đọc và xử lý. Dữ liệu tích tụ trong receive buffer của kernel. Khi dung lượng trống giảm, TCP phía nhận quảng bá `rwnd` nhỏ hơn để sender không gửi vượt khả năng tiếp nhận.

Một chuỗi sự kiện thường gặp:

1. Ứng dụng gửi truyền dữ liệu đều đặn.
2. Ứng dụng nhận xử lý chậm, bị treo, bận CPU hoặc không gọi `recv()` đủ thường xuyên.
3. Byte nhận được tích tụ trong receive buffer.
4. Receiver quảng bá receive window nhỏ dần.
5. Nếu buffer không còn chỗ, receiver có thể quảng bá zero window.
6. Sender giảm hoặc tạm dừng gửi dữ liệu mới cho đến khi receiver mở lại cửa sổ.

### Zero window

Zero window có nghĩa receiver quảng bá rằng hiện tại nó không có dung lượng cửa sổ để nhận thêm byte dữ liệu thông thường. Sender phải tuân theo thông báo này. TCP vẫn có cơ chế persist/zero-window probing để kiểm tra xem cửa sổ đã mở lại chưa, tránh tình huống một window update bị mất khiến hai đầu chờ vô hạn.

Khi ứng dụng nhận đọc dữ liệu, kernel giải phóng dung lượng và có thể gửi ACK/window update với giá trị cửa sổ dương. Sender tiếp tục truyền theo cửa sổ mới, miễn là `cwnd` và các điều kiện khác cũng cho phép.

Zero window là dấu hiệu mạnh của giới hạn ở phía nhận tại thời điểm capture. Nó không tự cho biết nguyên nhân gốc là CPU, logic ứng dụng, thread pool, hàng đợi nội bộ hay cấu hình buffer.

### Các nguyên nhân thường gặp

- Worker nhận bị chặn trong xử lý CPU hoặc chờ một dịch vụ phụ trợ.
- Ứng dụng đọc socket theo lô lớn nhưng quá thưa.
- Hàng đợi xử lý nội bộ đã đầy nên ứng dụng tạm ngừng đọc.
- Một thread bị khóa hoặc deadlock.
- Số lượng kết nối đồng thời vượt khả năng xử lý.
- Receive buffer nhỏ hoặc giới hạn bộ nhớ socket thấp.
- Ứng dụng đọc dữ liệu nhưng consumer phía sau không xử lý kịp.

Tăng `SO_RCVBUF` có thể kéo dài thời gian trước khi cửa sổ về zero, nhưng không sửa được consumer xử lý chậm. Buffer lớn hơn có thể giữ nhiều dữ liệu chờ lâu hơn và tăng mức sử dụng RAM.

## 3. Nghẽn trên mạng: đường truyền không chuyển dữ liệu kịp

Nghẽn mạng (network congestion) xảy ra khi tổng lượng dữ liệu tranh chấp tài nguyên trên đường truyền vượt khả năng phục vụ tại một hoặc nhiều điểm. Router hoặc liên kết có thể phải xếp hàng lâu, đánh dấu ECN hoặc loại bỏ gói.

TCP sender sử dụng congestion control để điều chỉnh tốc độ. `cwnd` thay đổi theo thuật toán và tín hiệu mạng, chẳng hạn mất gói hoặc thông báo ECN. Khi phát hiện dấu hiệu tắc nghẽn, sender thường giảm lượng dữ liệu đang bay rồi tăng trở lại theo quy tắc của thuật toán.

### Các dấu hiệu thường gặp

- RTT tăng hoặc biến động mạnh khi tải tăng.
- Có retransmission, duplicate ACK hoặc SACK cho thấy một số byte bị thiếu trong luồng.
- Sender hết retransmission timeout (RTO) và gửi lại segment.
- Có dấu hiệu ECN: gói IP được đánh dấu Congestion Experienced (CE), receiver phản ánh qua TCP ECE trong kết nối đã thương lượng ECN.
- Throughput giảm dù receiver vẫn quảng bá receive window đủ lớn.
- `cwnd` ở sender giảm hoặc tăng chậm theo congestion control.

Mất gói là một tín hiệu quan trọng nhưng không phải lúc nào cũng do tắc nghẽn. Gói có thể mất vì lỗi liên kết, nhiễu, thiết bị lỗi, chính sách firewall hoặc vấn đề định tuyến. Cần đối chiếu thêm RTT, ECN, vị trí mất gói và tải trên đường truyền trước khi kết luận.

### ECN báo hiệu tắc nghẽn

Nếu hai đầu TCP thương lượng ECN và các thiết bị mạng hỗ trợ ECN, một router có thể đánh dấu gói IP bằng CE khi gặp tắc nghẽn thay vì loại bỏ gói. Receiver phản ánh dấu hiệu này về sender bằng cờ ECE trong ACK. Sender điều chỉnh congestion window rồi báo đã phản ứng bằng CWR.

ECN cho phép báo hiệu tắc nghẽn mà không nhất thiết phải đợi gói bị mất. Tuy nhiên, không phải mọi đường mạng đều hỗ trợ ECN, và sự xuất hiện của ECE cần được đọc cùng quá trình thương lượng ECN và trường ECN trong IP header.

## 4. So sánh tín hiệu receiver bottleneck và network congestion

| Dấu hiệu | Nghẽn bên nhận | Nghẽn trên mạng |
|---|---|---|
| Receive window (`rwnd`) | Thường giảm rõ rệt; có thể về zero | Có thể vẫn lớn |
| Congestion window (`cwnd`) | Có thể không phải giới hạn chính | Thường bị điều chỉnh giảm hoặc tăng chậm |
| Zero window | Dấu hiệu trực tiếp receiver tạm hết chỗ nhận | Không phải dấu hiệu điển hình của tắc nghẽn mạng |
| Retransmission | Không phải dấu hiệu bắt buộc | Có thể xuất hiện do mất gói |
| Duplicate ACK/SACK | Có thể xuất hiện nếu dữ liệu đến sai thứ tự hoặc mất gói, nhưng không chứng minh receiver hết buffer | Có thể chỉ ra segment bị mất hoặc đến sai thứ tự |
| RTT | Có thể bình thường; có thể tăng do hàng đợi ứng dụng hoặc máy nhận | Thường tăng khi hàng đợi mạng bị tích tụ |
| ECN/CE/ECE | Không phải tín hiệu receiver buffer đầy | Có thể báo hiệu tắc nghẽn mạng |
| Bằng chứng phía ứng dụng | Consumer đọc chậm, queue đầy, worker bận | Có thể ứng dụng bình thường nhưng đường truyền có loss/queueing |

Không có một chỉ số đơn lẻ nào luôn phân loại đúng mọi tình huống. Ví dụ, receiver quá tải có thể làm máy xử lý ACK chậm; router nghẽn có thể làm ACK trễ; capture không đầy đủ có thể làm Wireshark suy luận retransmission không chính xác. Hãy đọc nhiều tín hiệu theo cùng một khoảng thời gian.

## 5. Phân tích bằng ví dụ cửa sổ

Giả sử sender có thể duy trì `cwnd = 128 KiB`.

**Trường hợp A: receiver giới hạn**

Receiver chỉ quảng bá `rwnd = 16 KiB`.

\[
\min(16\text{ KiB}, 128\text{ KiB}) = 16\text{ KiB}
\]

Sender bị giới hạn bởi receiver. Dù mạng có thể chuyển nhiều dữ liệu hơn, sender chỉ được phép có lượng byte chưa xác nhận trong giới hạn receive window.

**Trường hợp B: mạng giới hạn**

Receiver quảng bá `rwnd = 256 KiB`, nhưng congestion control chỉ cho phép `cwnd = 24 KiB`.

\[
\min(256\text{ KiB}, 24\text{ KiB}) = 24\text{ KiB}
\]

Sender bị giới hạn bởi congestion window. Receiver còn đủ chỗ, nhưng sender không được phép tăng lượng dữ liệu đang bay vượt giới hạn congestion control.

**Trường hợp C: cả hai cùng giới hạn**

Receiver quảng bá `rwnd = 32 KiB`, trong khi sender có `cwnd = 20 KiB`. Hiện tại `cwnd` là giới hạn nhỏ hơn. Nếu receiver ngừng đọc và hạ `rwnd` xuống 8 KiB, giới hạn chuyển sang receiver. Cùng một kết nối có thể chuyển qua lại giữa hai dạng bottleneck.

Lưu ý: `cwnd` thường là trạng thái nội bộ của sender, không được gửi trực tiếp trong TCP header. Packet capture giúp suy luận hành vi congestion control, nhưng muốn biết chính xác giá trị cần xem thống kê hoặc công cụ chẩn đoán ở máy gửi.

## 6. Tình huống thực tế: ứng dụng nhận đọc chậm

Một server nhận luồng dữ liệu từ client. Worker server phải xử lý mỗi message bằng một thao tác CPU tốn thời gian. Trong lúc worker xử lý, nó không đọc socket. Các byte mới tiếp tục đến và tích tụ trong receive buffer.

Có thể thấy:

1. Server gửi ACK với receive window nhỏ dần.
2. Khi buffer đầy, server quảng bá zero window.
3. Client tạm ngừng gửi dữ liệu mới và có thể phát zero-window probe.
4. Worker hoàn tất xử lý, đọc thêm dữ liệu từ socket.
5. Server gửi window update với receive window dương.
6. Client tiếp tục gửi nếu congestion window cho phép.

Hướng điều tra:

- Kiểm tra log thời gian xử lý message và thời gian giữa các lần gọi `recv()`.
- Xem CPU, thread pool, event loop và hàng đợi nội bộ của server.
- Quan sát receive window ở capture phía server.
- Kiểm tra `SO_RCVBUF` và socket memory để biết buffer có bị giới hạn bất thường không.
- Đánh giá việc tách đọc socket khỏi xử lý nghiệp vụ bằng queue có giới hạn và worker pool.

Một kiến trúc phổ biến là đọc dữ liệu nhanh từ socket vào hàng đợi nội bộ có giới hạn, sau đó để worker xử lý. Khi queue đạt ngưỡng, ứng dụng có thể tạm dừng đọc để backpressure lan về sender qua TCP. Queue phải có giới hạn; nếu không, ứng dụng chỉ chuyển tình trạng đầy buffer từ kernel sang heap của tiến trình.

## 7. Tình huống thực tế: congestion trên đường truyền

Một client truyền dữ liệu đến server qua một đường WAN. Server đọc dữ liệu đều đặn và receive window luôn lớn. Khi nhiều luồng cùng hoạt động, RTT tăng, một số segment bị mất và sender phải truyền lại.

Có thể quan sát:

- Receive window không giảm về zero.
- Duplicate ACK hoặc SACK chỉ ra khoảng byte bị thiếu.
- Retransmission xuất hiện sau tín hiệu mất gói hoặc RTO.
- RTT tăng theo tải.
- Sender giảm congestion window hoặc pacing rate.
- Nếu ECN được hỗ trợ, gói CE và ACK có ECE có thể xuất hiện trước khi có loss.

Hướng điều tra:

- So sánh RTT lúc nhàn rỗi và lúc tải cao.
- Đối chiếu capture ở hai đầu để xác định segment mất ở đâu.
- Kiểm tra interface drops, queue drops, lỗi vật lý và mức sử dụng liên kết.
- Xem thống kê `cwnd`, `rtt`, retransmission và pacing tại sender.
- Kiểm tra ECN có được thương lượng và các thiết bị trung gian có bảo toàn trường ECN hay không.
- Xem có nhiều luồng tranh chấp cùng bottleneck hay không.

Không nên chỉ tăng `SO_RCVBUF` để xử lý network congestion. Nếu `rwnd` đã đủ lớn và `cwnd` là giới hạn, tăng buffer nhận không làm mạng có thêm dung lượng.

## 8. Khi cả hai vấn đề xuất hiện cùng lúc

Một receiver quá tải và một đường mạng tắc nghẽn có thể cùng xuất hiện. Ví dụ, server đọc chậm làm `rwnd` giảm, trong khi các luồng khác làm RTT tăng và mất gói trên đường truyền.

Khi đó capture có thể cho thấy cả zero-window/window update lẫn retransmission/ECN. Không nên chọn một nguyên nhân duy nhất chỉ vì một dấu hiệu nổi bật.

Để tách hai vấn đề:

1. Xác định chiều nào đang bị giới hạn: xem receive window được quảng bá bởi đầu nhận dữ liệu.
2. Kiểm tra sender có bị giới hạn bởi `cwnd`, loss hoặc ECN không.
3. Quan sát hiệu năng ứng dụng nhận: tốc độ đọc socket, queue depth, CPU và thời gian xử lý.
4. So sánh capture ở hai đầu để phân biệt gói không đến với gói đã đến nhưng chưa được ứng dụng tiêu thụ.
5. Thay đổi một yếu tố trong môi trường thử nghiệm và đo lại.

Có thể dùng một bảng chẩn đoán:

| Quan sát | Giả thuyết cần kiểm tra tiếp |
|---|---|
| Zero window lặp lại, receiver đọc socket rất ít | Ứng dụng nhận hoặc worker đang là bottleneck |
| `rwnd` lớn, retransmission tăng và RTT tăng theo tải | Congestion hoặc queueing trên đường truyền |
| `rwnd` giảm, đồng thời có loss/ECN | Có thể tồn tại cả receiver bottleneck và network congestion |
| Throughput thấp nhưng không có zero window/loss rõ ràng | Kiểm tra CPU, disk, giới hạn ứng dụng, RTT, pacing và kích thước cửa sổ |
| Capture chỉ ở một đầu cho thấy thiếu ACK | Chưa đủ xác định gói mất ở đâu; cần capture hai đầu |

## 9. Dùng Wireshark để phân biệt

Chọn đúng TCP stream và xem các gói theo thời gian. Một số display filter hữu ích:

- `tcp.analysis.zero_window` — receiver quảng bá cửa sổ bằng 0.
- `tcp.analysis.window_update` — receiver cập nhật cửa sổ.
- `tcp.analysis.zero_window_probe` — probe khi cửa sổ bằng 0.
- `tcp.analysis.retransmission` — segment được Wireshark nhận diện là retransmission.
- `tcp.analysis.fast_retransmission` — retransmission được phân tích là fast retransmission.
- `tcp.analysis.duplicate_ack` — ACK trùng lặp.
- `tcp.analysis.lost_segment` — Wireshark suy luận có segment bị thiếu trong capture/stream.
- `tcp.window_size_value` — giá trị window thô trong TCP header.
- `tcp.window_size` — cửa sổ đã tính đến window scaling nếu được giải mã.
- `tcp.analysis.ack_rtt` — thời gian ACK theo phân tích của Wireshark.

Tên trường có thể thay đổi theo phiên bản. Có thể chọn trường trong Packet Details để tạo filter thay vì dựa vào tên nhớ sẵn.

Khi xem zero window, xác định đầu nào quảng bá cửa sổ và chiều dữ liệu đang bị giới hạn. Khi xem retransmission, kiểm tra sequence number, ACK/SACK và thời điểm trước/sau. Nếu có ECN, xem thêm trường ECN trong IPv4 DS field hoặc IPv6 Traffic Class, cùng ECE/CWR ở TCP.

Wireshark chỉ phân tích những gói đã capture. Nếu capture bị mất gói, bắt đầu giữa phiên hoặc đặt ở điểm không nhìn thấy cả hai chiều, các nhãn phân tích có thể không phản ánh đầy đủ tình trạng thật.

## 10. Công cụ ở máy gửi và máy nhận

### Linux

`ss -ti` hiển thị thông tin TCP chi tiết cho các socket, có thể bao gồm RTT, retransmission, congestion window, pacing và các thông tin khác tùy kernel. `ss -m` hiển thị thống kê bộ nhớ socket như lượng bộ nhớ đang dùng và giới hạn.

Ví dụ:

~~~bash
# Xem TCP sockets và thông tin TCP nội bộ
ss -ti

# Xem socket memory
ss -tm

# Xem thống kê giao thức TCP/IP
nstat
~~~

Chạy ở cả sender và receiver để so sánh. Cần quyền phù hợp để xem thông tin của mọi tiến trình. Tên và độ chi tiết của trường phụ thuộc phiên bản kernel và iproute2.

### Windows

Có thể dùng:

~~~powershell
# Xem kết nối và trạng thái socket
Get-NetTCPConnection

# Xem thống kê TCP/IP
netstat -s
~~~

Windows Performance Monitor, ETW và công cụ chẩn đoán mạng có thể cung cấp thêm dữ liệu về TCP, retransmission, interface và hiệu năng tiến trình. Tên counter và mức chi tiết tùy phiên bản Windows.

### Thu thập ở hai đầu

Để khoanh vùng chính xác, nên đồng bộ thời gian hai máy và capture cùng một luồng ở cả sender lẫn receiver. Nếu sender ghi nhận đã truyền một segment nhưng receiver không thấy segment đó, hãy điều tra đường truyền. Nếu receiver thấy segment và ACK nhưng ứng dụng đọc chậm, hãy tập trung vào socket buffer và tiến trình nhận.

Khi có NAT, proxy hoặc load balancer, một capture ở phía client và một capture ở phía server có thể quan sát hai kết nối TCP khác nhau. Hãy xác định từng TCP leg thay vì giả định mọi địa chỉ/sequence number thuộc cùng một kết nối đầu cuối.

## 11. Các biện pháp xử lý theo nguyên nhân

### Nếu receiver là bottleneck

- Tách việc đọc socket khỏi xử lý nghiệp vụ dài bằng queue có giới hạn.
- Tối ưu parser, xử lý CPU và thao tác I/O của consumer.
- Điều chỉnh concurrency hoặc số worker dựa trên năng lực thực tế.
- Kiểm tra deadlock, lock contention và thread pool starvation.
- Đo receive buffer và chỉ tăng khi có bằng chứng buffer quá nhỏ so với workload.
- Dùng backpressure ở tầng ứng dụng để giới hạn tốc độ producer.
- Theo dõi zero-window events và thời gian ứng dụng ngừng đọc.

### Nếu mạng là bottleneck

- Xác định liên kết/router có queue drops hoặc lỗi vật lý.
- Kiểm tra RTT, loss, retransmission và ECN dưới tải.
- Xem lại congestion control, pacing và chính sách QoS phù hợp.
- Giảm tải hoặc phân phối lưu lượng nếu nhiều luồng tranh chấp cùng bottleneck.
- Đảm bảo MTU/PMTUD và firewall không gây mất gói khó nhận biết.
- Không vô hiệu hóa congestion control để ép tốc độ gửi.

### Nếu chưa rõ nguyên nhân

Trước khi thay đổi buffer hoặc sysctl, thu thập baseline gồm throughput, RTT, receive window, retransmission, CPU, socket memory và queue depth. Thay đổi một biến mỗi lần, tái hiện cùng workload và so sánh số liệu. Cách này giúp tránh việc một thay đổi làm triệu chứng biến mất tạm thời nhưng khiến độ trễ hoặc mức sử dụng bộ nhớ xấu hơn.

## 12. Những nhầm lẫn thường gặp

- **“Zero window nghĩa là mạng bị nghẽn.”** Sai. Zero window là receiver báo không còn chỗ nhận dữ liệu; cần kiểm tra ứng dụng và receive buffer.
- **“Có retransmission nghĩa chắc chắn router bị quá tải.”** Sai. Loss có thể do lỗi liên kết, thiết bị, firewall, định tuyến hoặc capture không đầy đủ.
- **“rwnd và cwnd là cùng một cửa sổ.”** Sai. `rwnd` do receiver quảng bá để bảo vệ bộ đệm; `cwnd` do sender điều chỉnh để bảo vệ mạng.
- **“Tăng receive buffer luôn sửa được throughput thấp.”** Sai. Nếu `cwnd` hoặc băng thông đường truyền là giới hạn, tăng `SO_RCVBUF` không giải quyết bottleneck.
- **“Không thấy zero window nghĩa là receiver chắc chắn khỏe.”** Sai. Receiver vẫn có thể chậm vì CPU, disk, ứng dụng hoặc cửa sổ nhỏ nhưng chưa về zero.
- **“RTT tăng chứng minh congestion.”** Chưa đủ. RTT có thể tăng vì queueing trên đường truyền, xử lý ở host hoặc các yếu tố khác.
- **“ECE luôn xuất hiện khi có tắc nghẽn.”** Sai. ECN phải được thương lượng và các thiết bị trên đường truyền phải hỗ trợ/bảo toàn dấu hiệu.
- **“Chỉ cần capture một phía là xác định được nơi mất gói.”** Sai. Capture hai đầu và đồng bộ thời gian thường cần thiết để khoanh vùng.
- **“Receiver bottleneck và network congestion loại trừ lẫn nhau.”** Sai. Hai vấn đề có thể đồng thời giới hạn một kết nối.

## 13. Tự kiểm tra

**Câu 1:** Receiver quảng bá zero window. Nên kiểm tra điều gì trước?

**Trả lời:** Kiểm tra ứng dụng nhận có đọc socket đều đặn không, receive buffer có đầy không, worker/CPU/queue nội bộ có bị nghẽn không. Zero window trực tiếp chỉ ra giới hạn tiếp nhận ở phía receiver tại thời điểm đó.

**Câu 2:** Receive window luôn lớn, nhưng RTT và retransmission tăng mạnh khi tải mạng tăng. Giả thuyết nào đáng kiểm tra?

**Trả lời:** Network congestion hoặc queueing trên đường truyền. Kiểm tra RTT, loss, ECN, interface drops và congestion window ở sender.

**Câu 3:** Vì sao một lần retransmission không đủ để kết luận mạng bị nghẽn?

**Trả lời:** Segment có thể mất do lỗi liên kết, thiết bị trung gian, định tuyến hoặc capture. Cần kết hợp retransmission với RTT, duplicate ACK/SACK, ECN và thống kê hai đầu.

**Câu 4:** `rwnd = 8 KiB`, `cwnd = 64 KiB`. Giới hạn nào đang chi phối lượng dữ liệu chưa xác nhận?

**Trả lời:** Receive window. Sender bị giới hạn xấp xỉ 8 KiB vì receiver chỉ quảng bá khả năng tiếp nhận tương ứng.

**Câu 5:** `rwnd = 256 KiB`, `cwnd = 24 KiB`. Giới hạn nào đang chi phối?

**Trả lời:** Congestion window. Mạng/congestion control giới hạn lượng dữ liệu đang bay ở khoảng 24 KiB.

**Câu 6:** Có zero window và retransmission trong cùng một capture. Có thể kết luận chỉ receiver là nguyên nhân không?

**Trả lời:** Không. Receiver có thể đọc chậm, đồng thời đường truyền cũng có loss hoặc congestion. Cần tách tín hiệu `rwnd` khỏi `cwnd`/loss/ECN và kiểm tra cả hai đầu.

## Ghi nhớ

Nghẽn bên nhận và nghẽn trên mạng đều làm TCP giảm tốc độ nhưng được điều khiển bằng hai cơ chế khác nhau. `rwnd` phản ánh khả năng tiếp nhận của receiver; zero window thường dẫn đến việc sender tạm dừng dữ liệu mới. `cwnd` phản ánh giới hạn gửi do congestion control; loss, RTT tăng và ECN có thể khiến sender giảm tốc độ. Hãy kết hợp packet capture, trạng thái TCP ở sender, tốc độ đọc socket và số liệu hệ thống ở receiver. Chỉ sau khi xác định cửa sổ nào đang giới hạn kết nối mới nên thay đổi buffer, ứng dụng hoặc cấu hình mạng.

