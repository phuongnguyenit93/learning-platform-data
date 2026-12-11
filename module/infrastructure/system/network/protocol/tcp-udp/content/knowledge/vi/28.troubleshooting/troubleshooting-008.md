# Zero Window, ứng dụng đọc chậm và hàng đợi tăng

TCP có cơ chế flow control để receiver báo cho sender biết còn bao nhiêu chỗ trong receive buffer. Thông tin này được truyền qua trường Window trong TCP header. Khi receiver không còn chỗ nhận dữ liệu, nó có thể quảng bá cửa sổ bằng 0 (Zero Window). Sender khi đó phải dừng việc gửi thêm dữ liệu thông thường vượt quá lượng byte được phép, dù kết nối TCP vẫn có thể ở trạng thái ESTABLISHED.

Một nguyên nhân phổ biến là ứng dụng phía nhận đọc socket chậm hơn tốc độ dữ liệu đến. Dữ liệu tích tụ trong receive buffer; khi buffer cạn chỗ, receiver quảng bá Zero Window. Sender có thể bị block khi ghi, tích tụ dữ liệu trong send queue hoặc chờ cơ chế persist để kiểm tra khi nào cửa sổ mở lại. Đây là flow control ở TCP, không đồng nghĩa với packet loss hoặc congestion.

Bài học này giải thích cách nhận diện Zero Window, phân biệt receive queue của kernel với hàng đợi ứng dụng, tìm nguyên nhân ứng dụng đọc chậm, quan sát window update và chọn cách xử lý mà không che giấu nút thắt bằng các buffer quá lớn.

## 1. TCP flow control và receive window

TCP là luồng byte có thứ tự. Receiver cần có bộ nhớ để giữ byte đã nhận nhưng ứng dụng chưa đọc. Để tránh sender làm tràn bộ nhớ này, TCP dùng receive window (rwnd): receiver quảng bá lượng dữ liệu tiếp theo mà nó sẵn sàng nhận.

Trong TCP header, trường Window biểu diễn cửa sổ nhận được quảng bá. Khi hai đầu thương lượng TCP Window Scale option trong handshake, giá trị cửa sổ hiệu dụng được tính với hệ số scale đã thương lượng. Nếu trường Window là 0, cửa sổ hiệu dụng vẫn bằng 0.

~~~text
Sender                                      Receiver
  |                                            |
  |------ dữ liệu trong receive window ------->|
  |                                            |
  |<------------- ACK + Window ----------------|
  |            receiver còn chỗ                |
  |                                            |
  |------ tiếp tục gửi trong giới hạn -------->|
  |                                            |
~~~

Receiver cập nhật cửa sổ theo dung lượng buffer có thể tiếp nhận. Khi ứng dụng đọc dữ liệu khỏi socket, chỗ trống được giải phóng. TCP stack có thể quảng bá window update để sender biết có thể gửi tiếp.

### Zero Window xảy ra khi nào?

Nếu ứng dụng không đọc dữ liệu trong một khoảng đủ lâu, receive buffer có thể đầy. Receiver quảng bá Window bằng 0 để sender ngừng gửi thêm dữ liệu thông thường.

~~~text
Sender                                      Receiver
  |                                            |
  |------ dữ liệu ---------------------------->|
  |------ dữ liệu ---------------------------->|
  |                                            | Ứng dụng đọc chậm
  |                                            | Receive buffer đầy
  |<------------- ACK, Window=0 ---------------|
  |                                            |
  |      Tạm dừng gửi dữ liệu mới              |
  |                                            |
  |                         Ứng dụng đọc dữ liệu
  |                         Buffer có chỗ trống
  |<------------- Window Update ---------------|
  |                                            |
  |------ tiếp tục gửi ----------------------->|
~~~

Zero Window là tín hiệu flow control hợp lệ. Nó không tự chứng minh kết nối bị lỗi, server bị crash hoặc mạng bị nghẽn. Một cửa sổ bằng 0 trong thời gian ngắn có thể xuất hiện khi ứng dụng xử lý burst hoặc tạm dừng đọc.

## 2. Flow control khác congestion control

Hai cơ chế cùng giới hạn lượng dữ liệu TCP có thể đưa lên đường truyền, nhưng bảo vệ những tài nguyên khác nhau:

- Flow control bảo vệ receiver khỏi bị gửi nhanh hơn khả năng tiếp nhận. Receiver quảng bá receive window (rwnd).
- Congestion control bảo vệ mạng khỏi quá tải. Sender điều chỉnh congestion window (cwnd) dựa trên tín hiệu tắc nghẽn và thuật toán congestion control.

Lượng dữ liệu sender có thể giữ đang bay thường bị giới hạn bởi giá trị nhỏ hơn giữa rwnd và cwnd, cùng các giới hạn giao thức khác.

| Dấu hiệu | Flow control | Congestion control |
|---|---|---|
| Ai cung cấp tín hiệu chính? | Receiver quảng bá rwnd | Sender ước lượng trạng thái mạng và điều chỉnh cwnd |
| Tài nguyên được bảo vệ | Receive buffer của peer | Năng lực mạng và hàng đợi trên đường truyền |
| Dấu hiệu thường thấy | Window quảng bá về 0 hoặc rất nhỏ | Loss, ECN (nếu dùng), RTT tăng và cwnd thay đổi |
| Zero Window có phải dấu hiệu chính? | Có | Không |

Nếu Wireshark báo Zero Window, hãy xem endpoint nào quảng bá cửa sổ bằng 0 và kiểm tra ứng dụng ở endpoint đó. Đừng vội thay congestion control algorithm hoặc kết luận đường truyền bị mất gói.

## 3. Ứng dụng đọc chậm làm receive buffer đầy như thế nào?

Một TCP socket có receive buffer ở kernel. Dữ liệu được TCP stack nhận và sắp xếp trước khi ứng dụng gọi read/recv để lấy byte ra. Nếu ứng dụng đọc chậm, byte chờ trong buffer tăng lên.

Một chuỗi nguyên nhân thường gặp:

1. Sender gửi dữ liệu đều hoặc theo burst.
2. Receiver nhận dữ liệu vào socket buffer.
3. Ứng dụng đọc không đủ nhanh hoặc ngừng đọc.
4. Receive queue tăng.
5. Buffer đạt giới hạn có thể sử dụng.
6. Receiver quảng bá Zero Window.
7. Sender bị flow control giới hạn và thao tác ghi có thể chậm hoặc block.

### Vì sao ứng dụng đọc chậm?

Các nguyên nhân phổ biến:

- Thread đọc socket đồng thời thực hiện truy vấn database hoặc gọi dịch vụ khác.
- Event loop bị block bởi xử lý CPU, I/O đồng bộ hoặc lock contention.
- Thread pool xử lý dữ liệu bị hết worker.
- Garbage collection hoặc pause của runtime làm ứng dụng tạm ngừng đọc.
- Parser xử lý từng byte hoặc copy dữ liệu quá nhiều.
- Ứng dụng đọc theo batch lớn nhưng khoảng cách giữa các lần đọc quá dài.
- Một hàng đợi nội bộ đầy khiến reader dừng nhận dữ liệu.
- Client/server đang chờ một thao tác nghiệp vụ khác trước khi tiếp tục đọc stream.

Zero Window là biểu hiện ở tầng TCP; nguyên nhân gốc có thể nằm ở logic ứng dụng, scheduling, bộ nhớ hoặc dependency chậm.

## 4. Phân biệt receive queue của socket và hàng đợi ứng dụng

Một server có thể có nhiều lớp queue:

~~~text
NIC receive ring
       |
       v
Kernel network processing
       |
       v
TCP socket receive buffer
       |
       v
Ứng dụng read()/recv()
       |
       v
Application work queue
       |
       v
Worker / business logic
       |
       v
Response queue và socket send buffer
~~~

Hai trường hợp khác nhau cần được phân biệt:

**Trường hợp A — socket receive queue tăng:** ứng dụng chưa đọc byte khỏi socket đủ nhanh. Khi receive buffer gần đầy, TCP có thể quảng bá Zero Window.

**Trường hợp B — application work queue tăng:** reader vẫn lấy byte khỏi socket nhanh, vì vậy TCP receive window có thể còn mở. Nhưng ứng dụng đưa dữ liệu vào hàng đợi xử lý nhanh hơn worker tiêu thụ. Bộ nhớ user-space tăng dù không thấy Zero Window.

Nếu reader liên tục lấy dữ liệu khỏi socket rồi đưa vào một queue không giới hạn, TCP có thể không bao giờ quảng bá Zero Window nhưng tiến trình vẫn có thể hết RAM. Vì vậy, cần theo dõi cả queue kernel và queue ứng dụng.

### Queue nào đang tăng?

| Quan sát | Khả năng cần kiểm tra |
|---|---|
| Socket Recv-Q tăng, ứng dụng đọc ít | Reader bị block, thiếu worker đọc hoặc xử lý đang chiếm thread |
| Recv-Q thấp nhưng application queue tăng | Worker xử lý chậm hơn reader; cần bounded queue và backpressure |
| Socket Send-Q tăng ở phía gửi | Dữ liệu đã được gửi nhưng chưa được ACK; kiểm tra peer, mạng và window |
| Queue NIC/kernel tăng hoặc có drop | Kiểm tra driver, interrupt/softirq, CPU và năng lực xử lý packet |
| Queue tăng rồi giảm theo burst ngắn | Có thể là hành vi bình thường; đánh giá thời gian tồn tại và tail latency |

Không dùng một chỉ số queue đơn lẻ để kết luận. Cần đối chiếu hai đầu, packet capture và metric ứng dụng.

## 5. Zero Window Probe và persist timer

Nếu receiver quảng bá Window=0, sender không thể biết chắc khi nào receiver đã có chỗ trống. Một window update có thể bị mất. TCP dùng cơ chế persist để tránh hai phía chờ vô hạn chỉ vì thông tin mở cửa sổ không đến được sender.

Sender có thể gửi Zero Window Probe theo cơ chế persist. Probe giúp kiểm tra xem receiver đã mở cửa sổ hay chưa. Receiver phản hồi theo trạng thái cửa sổ hiện tại:

- Nếu vẫn không có chỗ, receiver tiếp tục quảng bá Window=0.
- Nếu ứng dụng đã đọc và buffer có chỗ, receiver có thể quảng bá cửa sổ lớn hơn 0.

~~~text
Sender                                      Receiver
  |                                            |
  |<------------- ACK, Window=0 ---------------|
  |                                            |
  |     persist timer / zero-window probe      |
  |---------------- probe ------------------->|
  |<------------- ACK, Window=0 ---------------|
  |                                            |
  |     (receiver tiếp tục chưa đọc)           |
  |                                            |
  |     ứng dụng đọc, buffer được giải phóng   |
  |                                            |
  |<------------- Window Update ---------------|
  |                                            |
  |---------- gửi dữ liệu tiếp -------------->|
~~~

Zero Window Probe không giống retransmission do mất một segment dữ liệu. Persist giải quyết tình huống cửa sổ nhận bằng 0 và tránh deadlock nếu window update bị mất. Khi phân tích capture, hãy phân biệt probe với retransmission thông thường.

Zero Window Probe có thể xuất hiện trong một kết nối vẫn hợp lệ. Nếu probe kéo dài, hãy tìm lý do receiver không đọc hoặc không quảng bá cửa sổ mở lại.

## 6. Dấu hiệu ở phía sender

Khi peer quảng bá Zero Window:

- Sender có thể tiếp tục giữ dữ liệu chưa gửi trong send buffer.
- Lời gọi write/send blocking có thể chờ khi buffer cạn chỗ.
- Với non-blocking socket, write/send có thể trả về EAGAIN/EWOULDBLOCK hoặc chỉ nhận một phần dữ liệu tùy API.
- Application outbound queue có thể tăng nếu ứng dụng tiếp tục tạo dữ liệu.
- Throughput của stream giảm hoặc tạm dừng dù RTT và packet loss không có dấu hiệu bất thường.

Ứng dụng phía gửi cần xử lý backpressure. Không nên tiếp tục thêm dữ liệu vô hạn vào queue user-space khi socket không thể tiến triển.

### Partial write và non-blocking I/O

Một lần write không nhất thiết gửi hết buffer ứng dụng. Với non-blocking socket, có thể chỉ một phần byte được chấp nhận hoặc không byte nào được chấp nhận vì socket hiện chưa sẵn sàng. Ứng dụng cần giữ phần còn lại và đăng ký chờ writable theo cơ chế event loop.

~~~text
outbound_queue có dữ liệu
          |
          v
thử write(socket, data)
          |
     +----+----------------+
     |                     |
đã ghi một phần        EAGAIN / không tiến triển
     |                     |
     v                     v
cập nhật offset        giữ phần còn lại
     |                 chờ writable
     +---------+-----------+
               |
               v
        tiếp tục khi sẵn sàng
~~~

Không xóa dữ liệu khỏi outbound queue chỉ vì đã gọi write. Chỉ loại bỏ số byte mà API xác nhận đã chấp nhận; phần còn lại phải được giữ lại hoặc xử lý theo chính sách hủy.

## 7. Quan sát Zero Window bằng Wireshark

Wireshark có các display filter hữu ích:

~~~text
tcp.analysis.zero_window
tcp.analysis.zero_window_probe
tcp.analysis.window_update
tcp.stream eq 5
~~~

tcp.stream eq 5 chỉ là ví dụ; thay bằng số stream trong capture. Có thể dùng filter giá trị cửa sổ bằng 0:

~~~text
tcp.window_size_value == 0
~~~

Trong packet details, kiểm tra:

- Endpoint nào gửi segment có Window=0?
- Segment đó có phải ACK không?
- Thời điểm Zero Window bắt đầu và kéo dài bao lâu?
- Sender có gửi Zero Window Probe không?
- Receiver có gửi Window Update sau đó không?
- Sau Window Update, sender có tiếp tục gửi dữ liệu không?
- Có retransmission, duplicate ACK hoặc RTT tăng đồng thời không?

Wireshark có thể dùng relative sequence number và hiển thị cả raw/scaled window. Hãy phân biệt giá trị trường Window trong header với cửa sổ hiệu dụng sau Window Scale. Trường Window bằng 0 vẫn có nghĩa cửa sổ hiệu dụng bằng 0.

### Hướng đọc một trace

~~~text
1. Server -> Client: ACK, Window > 0
2. Client -> Server: Data
3. Server -> Client: ACK, Window=0
4. Client -> Server: Zero Window Probe
5. Server -> Client: ACK, Window=0
6. Server application đọc thêm dữ liệu
7. Server -> Client: Window Update, Window > 0
8. Client -> Server: Data tiếp tục
~~~

Nếu Window Update không xuất hiện, kiểm tra ứng dụng server có tiếp tục đọc socket không, socket còn hoạt động không và capture có quan sát đúng chiều traffic không.

## 8. Kiểm tra queue và trạng thái socket trên Linux

ss giúp xem socket và một số thông tin queue:

~~~bash
ss -tinm
ss -tn state established
~~~

Với kết nối TCP ESTABLISHED trên Linux, Recv-Q thường biểu thị số byte đã nhận nhưng chưa được tiến trình đọc; Send-Q thường biểu thị số byte đã gửi nhưng chưa được peer xác nhận. Cách hiển thị chi tiết và trường mở rộng phụ thuộc phiên bản kernel/iproute2.

Ví dụ đầu ra rút gọn:

~~~text
State      Recv-Q  Send-Q  Local Address:Port  Peer Address:Port
ESTAB      65536   0       10.0.0.2:8443       10.0.0.8:51000
~~~

Recv-Q tăng cao ở phía receiver là dấu hiệu cần kiểm tra ứng dụng đọc socket. Nó chưa đủ để chứng minh Zero Window; đối chiếu trường Window trong packet capture và giới hạn receive buffer.

Xem thêm bộ nhớ socket bằng ss -m. Nếu có nhiều socket cùng lúc, xác định đúng PID, peer và connection tuple để tránh nhầm queue của kết nối khác.

### Windows

Trên Windows có thể xem kết nối và endpoint:

~~~powershell
Get-NetTCPConnection
netstat -ano
~~~

Để chẩn đoán sâu, kết hợp Performance Monitor counters, ETW/network trace và log của ứng dụng. Tên counter và khả năng quan sát queue thay đổi theo phiên bản Windows.

## 9. Đo ứng dụng đọc socket chậm

Packet capture cho biết receiver quảng bá Zero Window; metric ứng dụng giúp xác định vì sao reader không lấy dữ liệu kịp.

Theo dõi:

- Bytes read mỗi giây trên từng connection.
- Thời gian giữa hai lần read liên tiếp.
- Số lần read bị block và thời gian block.
- Thời gian xử lý mỗi message hoặc batch.
- Event-loop lag hoặc thời gian callback bị block.
- Thread pool: active worker, pending task và queue depth.
- CPU, context switch, GC pause và memory.
- Số connection có Recv-Q cao hoặc Zero Window kéo dài.

### Phân biệt reader chậm với worker chậm

Một thiết kế phổ biến là reader nhận byte rồi đưa message vào queue cho worker xử lý. Có hai kiểu nghẽn:

**Reader chậm:** worker hoặc event loop trực tiếp xử lý việc nặng trước khi đọc tiếp. Socket receive buffer tăng và có thể quảng bá Zero Window.

**Worker chậm:** reader vẫn đọc đều nhưng worker không xử lý kịp. Application queue tăng; socket Recv-Q có thể vẫn thấp. Nếu queue không giới hạn, bộ nhớ tiến trình có thể tăng liên tục.

Một metric duy nhất như CPU tổng không đủ phân biệt hai trường hợp. Hãy đo riêng tốc độ đọc, độ sâu queue và tốc độ hoàn tất của worker.

## 10. Cách xử lý khi ứng dụng đọc chậm

Ưu tiên sửa nơi dữ liệu bị giữ lại:

1. **Tách I/O khỏi xử lý nghiệp vụ nặng:** reader đọc socket nhanh, parser tối thiểu rồi chuyển message sang worker phù hợp.
2. **Giảm thời gian block:** tránh database call, HTTP call hoặc thao tác file đồng bộ trên event loop.
3. **Tối ưu xử lý:** giảm copy, parse hiệu quả, batch phù hợp và tránh lock contention.
4. **Điều chỉnh concurrency có giới hạn:** thêm worker chỉ khi CPU, memory và downstream còn năng lực.
5. **Dùng bounded queue:** giới hạn số message/byte; khi đầy, áp dụng backpressure có chủ đích thay vì tích lũy vô hạn.
6. **Đặt deadline:** công việc quá hạn cần được hủy hoặc xử lý theo chính sách, tránh chiếm buffer và worker mãi.
7. **Đọc stream liên tục:** với TCP, tiếp tục đọc byte để giải phóng receive buffer; xử lý message có thể diễn ra bất đồng bộ nhưng phải giữ framing và thứ tự nếu giao thức yêu cầu.

### Reader nhanh và queue có giới hạn

~~~text
TCP socket
    |
    v
Reader loop (đọc byte, parse frame)
    |
    v
Bounded application queue
    |
    +----> Worker A
    +----> Worker B
    +----> Worker C
~~~

Nếu queue đầy, ứng dụng phải chọn một chính sách rõ:

- Tạm dừng đọc socket để TCP flow control tạo backpressure.
- Giảm tốc độ producer nếu giao thức ứng dụng hỗ trợ.
- Từ chối request mới hoặc đóng phiên quá tải theo giao thức.
- Bỏ dữ liệu chỉ khi semantics cho phép, ví dụ telemetry trạng thái mới thay thế trạng thái cũ.

Không bỏ byte tùy ý khỏi TCP stream. TCP là luồng byte; bỏ một phần byte có thể làm hỏng framing và khiến toàn bộ stream không thể parse.

## 11. Có nên tăng receive buffer?

Tăng receive buffer có thể giúp hấp thụ burst ngắn khi ứng dụng sắp đọc được dữ liệu nhưng tốc độ đến tạm thời cao hơn. Nó không làm ứng dụng đọc nhanh hơn và không giải quyết tình trạng xử lý chậm kéo dài.

Trước khi tăng, kiểm tra:

- Zero Window xuất hiện trong bao lâu và bao nhiêu lần?
- Receive buffer có thường xuyên đầy hay chỉ trong burst?
- Ứng dụng có khoảng dừng đọc dài không?
- Memory per socket và số connection đồng thời là bao nhiêu?
- Tăng buffer có làm p95/p99 tăng do queueing không?
- Hệ điều hành có TCP receive autotuning không và giá trị thực tế ra sao?

Nếu tăng buffer, hãy thử trên phạm vi nhỏ, ghi giá trị cũ, đo lại và có rollback. Buffer lớn hơn có thể cho phép nhiều byte chờ hơn, tăng bộ nhớ và làm ứng dụng xử lý dữ liệu cũ muộn hơn.

### Buffer không thay thế backpressure

Nếu producer liên tục tạo dữ liệu nhanh hơn consumer xử lý, queue sẽ tăng cho đến khi một tài nguyên bị cạn. Tăng receive buffer hoặc application queue chỉ kéo dài thời gian trước khi vấn đề xuất hiện. Cần điều tiết tốc độ, giới hạn queue hoặc tăng năng lực xử lý thực tế.

## 12. Zero Window và UDP: khác biệt khi receiver quá tải

UDP không có receive window và không gửi Window=0 để yêu cầu sender dừng. Nếu ứng dụng nhận UDP không đọc socket đủ nhanh, kernel có thể bỏ datagram khi queue đầy. Sender có thể không biết datagram bị mất trừ khi giao thức ứng dụng có ACK hoặc feedback.

| Tình huống | TCP | UDP |
|---|---|---|
| Receiver hết chỗ | Quảng bá Zero Window | Không có tín hiệu flow control chuẩn ở transport |
| Sender phản ứng | Giảm/ngừng gửi dữ liệu mới theo rwnd; có thể dùng persist probe | Thường vẫn gửi trừ khi ứng dụng có rate control |
| Dữ liệu đến quá nhanh | Tích tụ trong buffer, sender bị backpressure | Datagrams có thể bị drop |
| Cách khắc phục | Đọc socket nhanh hơn, backpressure, queue có giới hạn | Điều tiết tốc độ ở ứng dụng, tăng năng lực nhận hoặc chấp nhận mất có kiểm soát |

Nếu dùng UDP cho dữ liệu thời gian thực, receiver có thể bỏ datagram cũ và ưu tiên trạng thái mới. Với dữ liệu cần đầy đủ, ứng dụng cần ACK, retry, sequence number và cơ chế điều khiển tốc độ phù hợp.

## 13. Ví dụ điều tra một kết nối Zero Window kéo dài

Giả sử client gửi dữ liệu đến server TCP trên port 8443. Client báo write chậm; Wireshark cho thấy server liên tục quảng bá Window=0.

Quy trình:

1. Lọc đúng TCP stream và xác định server là endpoint gửi Window=0.
2. Xem thời điểm Zero Window bắt đầu, thời lượng và các Window Update tiếp theo.
3. Trên server, kiểm tra socket Recv-Q, socket memory và PID đang giữ connection.
4. Đo tốc độ read của ứng dụng, event-loop lag và thời gian handler.
5. Kiểm tra worker pool và queue ứng dụng để xác định reader hay worker là nút thắt.
6. Đối chiếu CPU, GC pause, lock contention và các dependency mà handler gọi.
7. Kiểm tra sender có outbound queue tăng hoặc write bị block/EAGAIN không.
8. Thử một thay đổi nhỏ, chẳng hạn tách đọc socket khỏi xử lý nghiệp vụ, rồi lặp lại workload.
9. So sánh thời lượng Zero Window, throughput, p99, queue depth và memory.
10. Chỉ tăng buffer nếu bằng chứng cho thấy cần hấp thụ burst ngắn và tài nguyên còn đủ.

### Ví dụ diễn giải kết quả

| Quan sát | Diễn giải có khả năng |
|---|---|
| Recv-Q tăng đều, read rate giảm về gần 0 | Reader không được schedule hoặc đang block |
| Recv-Q tăng theo chu kỳ, sau đó giảm | Ứng dụng đọc theo batch hoặc có pause định kỳ |
| Recv-Q thấp, application queue tăng liên tục | Worker chậm; reader vẫn lấy dữ liệu khỏi socket |
| Window=0 kéo dài, CPU thấp và thread đang chờ lock | Có thể là deadlock hoặc lock contention |
| Window=0 xuất hiện cùng GC pause dài | Runtime tạm dừng reader; kiểm tra heap và allocation |
| Window mở lại ngay sau khi worker hoàn tất một tác vụ | Reader có thể đang phụ thuộc xử lý đồng bộ |

Đây là các dấu hiệu định hướng, không phải kết luận chắc chắn. Xác nhận bằng thread dump, profiling, log thời gian và capture ở cả hai đầu.

## 14. Các công cụ và filter hữu ích

### Wireshark

~~~text
tcp.analysis.zero_window
tcp.analysis.zero_window_probe
tcp.analysis.window_update
tcp.stream eq 5
~~~

Dùng packet details để xem Window field, Window Scale, sequence/ACK, thời điểm và hướng truyền.

### tcpdump

~~~bash
sudo tcpdump -nn -s 0 -i any 'tcp port 8443'
~~~

Lưu capture để phân tích sau:

~~~bash
sudo tcpdump -nn -s 0 -w zero-window.pcap 'tcp port 8443'
~~~

### Linux socket và protocol counters

~~~bash
ss -tinm
ss -tn state established
nstat -az
~~~

Chụp counter trước và sau một lần thử để xem delta. Counter hệ thống có thể gồm traffic của tiến trình khác, nên cần lọc theo socket hoặc cô lập workload nếu cần kết luận chính xác.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Zero Window nghĩa là TCP connection đã đóng. | Connection có thể vẫn ESTABLISHED; receiver chỉ đang báo chưa có chỗ nhận thêm dữ liệu. |
| Zero Window đồng nghĩa packet loss hoặc congestion. | Đây là flow control từ receiver; congestion control là cơ chế khác. |
| Tăng receive buffer luôn sửa được Zero Window. | Nó có thể hấp thụ burst, nhưng không làm ứng dụng đọc nhanh hơn. |
| Recv-Q thấp chứng minh ứng dụng xử lý nhanh. | Reader có thể đã chuyển dữ liệu vào application queue đang tăng. |
| Application queue không giới hạn giúp tránh Zero Window. | Nó có thể che giấu backpressure và làm tiến trình hết RAM. |
| Zero Window Probe là retransmission của dữ liệu bị mất. | Probe thuộc persist mechanism để kiểm tra cửa sổ đã mở lại chưa. |
| TCP_NODELAY giải quyết Zero Window. | TCP_NODELAY liên quan Nagle và dữ liệu nhỏ; không giải quyết receive buffer đầy. |
| UDP cũng quảng bá Zero Window khi receiver quá tải. | UDP không có receive window transport; datagram có thể bị drop nếu receiver không theo kịp. |

## 16. Quy trình xử lý sự cố

1. **Xác định chiều bị nghẽn:** tìm endpoint nào quảng bá Window=0; đó thường là receiver đang hết chỗ nhận.
2. **Xác nhận trạng thái TCP:** kiểm tra connection tuple, thời điểm Zero Window, probe và window update.
3. **Đo socket queue:** kiểm tra Recv-Q, socket memory và trạng thái socket ở receiver.
4. **Đo ứng dụng:** tốc độ read, thời gian giữa các lần read, event-loop lag, worker pool và queue depth.
5. **Tìm nguyên nhân gốc:** database call, blocking I/O, lock, GC, CPU saturation hoặc downstream chậm.
6. **Kiểm tra sender:** outbound queue, partial write, block/EAGAIN và request deadline.
7. **Sửa đúng tầng:** tách I/O, tối ưu handler, bounded queue, backpressure hoặc concurrency có giới hạn.
8. **Thử buffer có kiểm soát:** chỉ khi cần hấp thụ burst; đo memory và tail latency, chuẩn bị rollback.
9. **Kiểm thử lại:** lặp workload và so sánh thời lượng Zero Window, throughput, p95/p99, queue và memory.
10. **Ghi nhận:** lưu capture, metric, nguyên nhân xác nhận và thay đổi đã thực hiện.

## 17. Ghi nhớ

- TCP receive window (rwnd) là flow control do receiver quảng bá để bảo vệ receive buffer.
- Zero Window nghĩa receiver hiện không có chỗ nhận thêm dữ liệu; connection vẫn có thể hoạt động.
- Ứng dụng đọc chậm khiến socket receive queue tăng và có thể làm receiver quảng bá Window=0.
- Flow control khác congestion control: rwnd bảo vệ receiver; cwnd phản ánh giới hạn do sender điều chỉnh để bảo vệ mạng.
- Persist timer và Zero Window Probe giúp sender phát hiện khi receiver mở cửa sổ lại; probe không phải retransmission thông thường.
- Phải phân biệt kernel socket Recv-Q với application work queue. Reader nhanh nhưng worker chậm vẫn có thể làm queue user-space tăng.
- Bounded queue và backpressure giúp kiểm soát bộ nhớ; queue không giới hạn chỉ che giấu vấn đề.
- Tăng receive buffer có thể hấp thụ burst nhưng không sửa reader bị block hoặc consumer chậm kéo dài.
- UDP không có receive window chuẩn; receiver quá tải có thể drop datagram và cần rate control ở tầng ứng dụng.
- Dùng Wireshark, ss, nstat và metric ứng dụng để xác định đúng endpoint và đúng tầng bị nghẽn.

### Tự kiểm tra

1. Zero Window được quảng bá bởi endpoint nào và nó nói gì về receive buffer?
2. Phân biệt rwnd với cwnd. Vì sao Zero Window không tự chứng minh mạng đang congestion?
3. Ứng dụng ngừng đọc socket thì receive queue thay đổi như thế nào?
4. Zero Window Probe giải quyết tình huống nào và khác retransmission ra sao?
5. Vì sao Recv-Q thấp nhưng application queue tăng vẫn có thể là một sự cố nghiêm trọng?
6. Một TCP server có event loop thực hiện truy vấn database đồng bộ trước mỗi lần đọc tiếp. Điều này có thể dẫn đến Zero Window như thế nào?
7. Vì sao tăng SO_RCVBUF có thể giảm Zero Window ngắn hạn nhưng làm tăng memory và latency?
8. UDP receiver bị quá tải khác TCP receiver bị Zero Window ở điểm nào?
9. Khi Wireshark cho thấy Zero Window, hãy nêu thứ tự kiểm tra từ packet capture đến socket queue và ứng dụng.
10. Thiết kế bounded queue nên phản ứng thế nào khi worker không theo kịp tốc độ reader?
