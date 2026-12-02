# Áp lực ngược (backpressure), dung lượng bộ đệm và điều tiết bên gửi

Trong giao tiếp giữa các tiến trình, tốc độ tạo dữ liệu của bên gửi không phải lúc nào cũng bằng tốc độ xử lý của bên nhận. Một tiến trình có thể tạo hàng nghìn message mỗi giây trong khi tiến trình tiêu thụ chỉ xử lý được vài trăm message. Nếu hệ thống cứ nhận dữ liệu mà không giới hạn, hàng đợi và bộ đệm sẽ tăng dần, tiêu thụ RAM, làm tăng độ trễ và cuối cùng có thể khiến toàn bộ dịch vụ bị treo hoặc hết bộ nhớ.

**Backpressure (áp lực ngược)** là cơ chế truyền tín hiệu từ nơi đang bị quá tải về phía tạo dữ liệu, yêu cầu bên gửi giảm tốc độ, tạm dừng hoặc chỉ gửi thêm khi có dung lượng. **Buffer capacity** (dung lượng bộ đệm) xác định lượng dữ liệu có thể chờ trong hệ thống. **Sender-side rate control** (điều tiết tốc độ bên gửi) điều chỉnh tốc độ phát dữ liệu theo khả năng tiêu thụ thực tế.

Ba khái niệm này liên kết chặt chẽ: bộ đệm hấp thụ chênh lệch tốc độ trong thời gian ngắn; backpressure báo hiệu khi chênh lệch kéo dài; điều tiết bên gửi đưa tốc độ tạo dữ liệu về mức hệ thống có thể xử lý. Bài học này áp dụng các nguyên tắc đó cho pipe, socket, message queue, shared memory, event loop và hệ thống phân tán.

## 1. Bài toán producer-consumer

Mô hình cơ bản có hai vai trò:

- **Producer (bên sản xuất):** tạo dữ liệu hoặc message.
- **Consumer (bên tiêu thụ):** nhận, xử lý và giải phóng dữ liệu.

Giữa hai bên thường có một buffer hoặc queue:

~~~text
Producer ---> [ Buffer / Queue ] ---> Consumer
   |                |                    |
Tạo dữ liệu     Chờ dữ liệu          Xử lý dữ liệu
~~~

Ví dụ:

- Tiến trình log tạo sự kiện nhanh hơn tiến trình ghi log xuống đĩa.
- Web server nhận request nhanh hơn worker xử lý request.
- Một tiến trình đọc dữ liệu từ socket nhanh hơn tiến trình phân tích dữ liệu.
- Pipeline xử lý ảnh có bước giải mã nhanh nhưng bước nén chậm.
- Một service nhận message từ broker nhanh hơn khả năng ghi database.

Nếu producer luôn nhanh hơn consumer, số message chờ sẽ tăng. Backpressure giúp hệ thống điều chỉnh producer trước khi buffer cạn tài nguyên.

## 2. Tốc độ đến và tốc độ phục vụ

Gọi:

- \(\lambda\): tốc độ dữ liệu đến (arrival rate), ví dụ message/giây.
- \(\mu\): tốc độ xử lý (service rate), ví dụ message/giây.
- \(Q(t)\): số message đang chờ tại thời điểm \(t\).
- \(B\): dung lượng tối đa của buffer, tính bằng message hoặc byte.

Trong một khoảng thời gian ngắn, nếu producer tạo nhiều hơn consumer xử lý thì hàng đợi tăng:

\[
\frac{dQ}{dt}\approx \lambda-\mu
\]

Khi \(\lambda > \mu\) kéo dài, buffer sẽ đầy. Khi \(\lambda < \mu\), consumer có thể xử lý nhanh hơn lượng mới đến và hàng đợi giảm. Khi hai tốc độ gần bằng nhau, hệ thống có thể hoạt động ổn định nhưng vẫn nhạy với burst và biến động latency.

Ví dụ, producer tạo 1.000 message/giây và consumer xử lý 700 message/giây. Hàng đợi tăng trung bình 300 message/giây. Buffer chứa 6.000 message có thể đầy sau khoảng:

\[
T=\frac{6.000}{1.000-700}=20\text{ giây}
\]

Đây là ước lượng trong điều kiện tốc độ ổn định và chưa tính message bị loại bỏ hoặc các khoảng consumer tạm dừng.

## 3. Little's Law: liên hệ giữa queue, throughput và latency

Định luật Little mô tả một hệ thống ổn định:

\[
L=\lambda W
\]

Trong đó:

- \(L\): số phần tử trung bình trong hệ thống (đang chờ và đang xử lý, tùy ranh giới đo).
- \(\lambda\): throughput trung bình qua hệ thống.
- \(W\): thời gian trung bình một phần tử ở trong hệ thống.

Nếu một pipeline xử lý 500 request/giây và mỗi request ở trong hệ thống trung bình 0,2 giây, số request trung bình đang chờ hoặc được xử lý là:

\[
L=500\times0,2=100
\]

Little's Law không trực tiếp cho biết buffer tối đa cần bao nhiêu, nhưng giúp phát hiện một trade-off quan trọng: giữ nhiều dữ liệu trong queue có thể làm latency tăng. Một queue dài đôi khi che giấu consumer đang chậm thay vì cải thiện throughput.

### Queue depth và latency

Nếu throughput không đổi, queue depth tăng thường làm thời gian chờ tăng. Khi queue đã dài, request mới có thể phải chờ lâu dù consumer vẫn xử lý đều. Vì vậy, tối đa hóa số message được xếp hàng không đồng nghĩa tối đa hóa chất lượng dịch vụ.

## 4. Buffer để hấp thụ burst, không tạo thêm năng lực xử lý

Buffer có ba vai trò chính:

1. Hấp thụ burst ngắn khi producer tạm thời nhanh hơn consumer.
2. Tách thời điểm gửi và thời điểm xử lý, giúp hai bên hoạt động độc lập hơn.
3. Cho phép gom nhóm dữ liệu hoặc điều phối I/O hiệu quả.

Buffer không làm consumer xử lý nhanh hơn. Nếu tốc độ trung bình đến lớn hơn tốc độ phục vụ trong thời gian dài, buffer chỉ trì hoãn thời điểm quá tải.

Ví dụ, consumer xử lý ổn định 800 message/giây. Producer thường tạo 600 message/giây nhưng thỉnh thoảng burst lên 1.200 message/giây trong 2 giây. Buffer có thể hấp thụ phần chênh lệch 400 message/giây trong burst:

\[
\Delta Q=(1.200-800)\times2=800\text{ message}
\]

Nếu burst kết thúc và producer trở về 600 message/giây, consumer có thể xả dần 800 message đang chờ. Nhưng nếu producer duy trì 1.200 message/giây, queue vẫn tiếp tục tăng.

## 5. Ước lượng dung lượng buffer

Dung lượng cần thiết phụ thuộc vào:

- Mức burst lớn nhất cần hấp thụ.
- Thời gian consumer có thể tạm ngừng.
- Chênh lệch tốc độ đến và tốc độ phục vụ.
- Kích thước trung bình và kích thước cực đại của message.
- Giới hạn RAM và số kết nối đồng thời.
- Mục tiêu latency tối đa.

Nếu producer đến với tốc độ \(\lambda\), consumer tạm dừng trong \(T\) giây và không có message nào được xử lý, lượng buffer cần để hấp thụ khoảng:

\[
B_{\text{messages}}\geq \lambda T
\]

Nếu consumer vẫn xử lý ở tốc độ \(\mu\) trong burst, phần dung lượng tăng thêm gần đúng:

\[
B_{\text{extra}}\geq \max(0,\lambda-\mu)T
\]

Với message có kích thước biến đổi, cần tính theo byte:

\[
B_{\text{bytes}}\approx B_{\text{messages}}\times S_{\text{avg}}
\]

Để lập kế hoạch an toàn, phải tính cả message lớn, overhead object, metadata queue, allocator fragmentation và buffer ở các tầng khác. Dùng kích thước trung bình đơn thuần có thể đánh giá thấp mức RAM thực tế.

### Ví dụ tính bộ đệm

Một tiến trình nhận 2.000 message/giây. Consumer có thể tạm ngừng 1,5 giây khi storage bị chậm. Message trung bình 4 KiB:

\[
B=2.000\times1,5=3.000\text{ message}
\]

\[
B_{\text{bytes}}=3.000\times4\text{ KiB}=12\text{ MiB}
\]

12 MiB mới là payload ước lượng. Nếu mỗi message được bọc trong object, queue node hoặc metadata, dung lượng RAM thực tế sẽ cao hơn. Cần thêm headroom và giới hạn message cực đại.

## 6. Bounded queue và unbounded queue

### Bounded queue

Queue có giới hạn số phần tử hoặc tổng byte. Khi đạt giới hạn, thao tác gửi có thể:

- Block cho đến khi có chỗ.
- Trả lỗi “full” hoặc EAGAIN.
- Trả future/promise để producer chờ.
- Từ chối message.
- Áp dụng chính sách drop hoặc thay thế dữ liệu cũ.

Bounded queue tạo giới hạn tài nguyên rõ ràng và là nền tảng thuận lợi cho backpressure.

### Unbounded queue

Queue không có giới hạn logic. Khi consumer chậm, queue có thể tiếp tục tăng cho đến khi:

- Tiến trình hết RAM.
- Kernel hoặc container bị memory pressure.
- Garbage collector tốn nhiều thời gian.
- Latency trở nên không chấp nhận được.
- Hệ thống bị OOM killer dừng tiến trình.

Unbounded queue có thể hữu ích khi lượng công việc có giới hạn hoặc producer được kiểm soát ở nơi khác. Trong dịch vụ chạy lâu dài, queue không giới hạn thường che giấu overload và làm sự cố trở nên nghiêm trọng hơn.

## 7. Backpressure là gì?

Backpressure là tín hiệu hoặc hành vi cho biết downstream không thể tiếp nhận thêm dữ liệu ở tốc độ hiện tại. Tín hiệu được truyền ngược về upstream để điều chỉnh việc phát dữ liệu.

Một vòng điều khiển điển hình:

~~~text
Producer ---> Buffer ---> Consumer
    ^            |
    |            v
    +---- Backpressure signal

Consumer chậm -> Buffer tăng -> Chạm ngưỡng
              -> Báo producer giảm/tạm dừng
              -> Consumer xử lý và giải phóng buffer
              -> Cho phép producer gửi tiếp
~~~

Backpressure không nhất thiết là một message có tên “backpressure”. Nó có thể được thể hiện bằng:

- Thao tác write bị block.
- API trả về “queue full”.
- Consumer phát tín hiệu pause/resume.
- Producer chỉ được gửi khi có credit.
- Một stream yêu cầu số phần tử cụ thể.
- TCP giảm receive window khiến sender phải chờ.

Điểm chung là khả năng gửi bị ràng buộc bởi khả năng nhận hoặc xử lý.

## 8. Backpressure khác rate limiting và load shedding

Ba cơ chế này có liên quan nhưng giải quyết các vấn đề khác nhau:

| Cơ chế | Mục tiêu | Hành động điển hình |
|---|---|---|
| Backpressure | Ghép tốc độ upstream với khả năng downstream | Tạm dừng, giảm tốc hoặc chờ credit |
| Rate limiting | Giới hạn tốc độ theo chính sách | Chỉ cho phép N request/giây |
| Load shedding | Loại bỏ một phần công việc khi quá tải | Từ chối, drop hoặc giảm chất lượng |

Rate limiting có thể được áp dụng ngay cả khi hệ thống chưa quá tải, ví dụ giới hạn theo tenant. Backpressure phản ánh năng lực tiêu thụ hiện tại. Load shedding dùng khi chờ hoặc điều tiết không đủ để giữ hệ thống trong giới hạn.

Một hệ thống tốt có thể kết hợp cả ba: rate limit bảo vệ quota, backpressure điều chỉnh theo queue/consumer, load shedding xử lý overload vượt khả năng phục hồi.

## 9. Pipe và FIFO: backpressure trong IPC cục bộ

Pipe là kênh byte stream giữa các tiến trình. Trên Unix-like systems, pipe có dung lượng kernel hữu hạn. Khi pipe đầy:

- Với file descriptor blocking, write() thường chờ đến khi reader đọc bớt dữ liệu.
- Với file descriptor nonblocking, write() có thể trả EAGAIN hoặc EWOULDBLOCK khi chưa thể ghi thêm.
- Khi reader đóng mọi đầu đọc, writer có thể nhận SIGPIPE hoặc lỗi EPIPE, tùy cách xử lý signal.
- Khi writer đóng mọi đầu ghi, reader đọc hết dữ liệu còn lại rồi nhận EOF.

Như vậy, pipe cung cấp backpressure tự nhiên qua dung lượng hữu hạn và hành vi block/error của thao tác ghi.

### Dung lượng pipe không phải PIPE_BUF

Hai khái niệm cần phân biệt:

- **Pipe capacity:** tổng lượng byte có thể đang chờ trong pipe trước khi writer bị block hoặc không ghi thêm được.
- **PIPE_BUF:** ngưỡng liên quan đến tính nguyên tử của một lần ghi giữa nhiều writer; ghi không vượt ngưỡng này được bảo đảm không bị xen kẽ theo quy tắc POSIX.

PIPE_BUF không phải dung lượng pipe. Kích thước thực tế của pipe capacity phụ thuộc hệ điều hành và cấu hình; không nên hard-code một giá trị nếu ứng dụng cần chạy trên nhiều môi trường.

### Ví dụ producer bị block

~~~c
int fd[2];
pipe(fd);

// Process A: writer
close(fd[0]);
for (;;) {
    ssize_t n = write(fd[1], buffer, length);
    if (n < 0) {
        // Xử lý EINTR, EPIPE hoặc lỗi khác.
        break;
    }
    // Nếu pipe đầy, blocking write có thể chờ reader.
}

// Process B: reader
close(fd[1]);
for (;;) {
    ssize_t n = read(fd[0], buffer, sizeof buffer);
    if (n == 0) break;       // EOF
    if (n < 0) {
        // Xử lý EINTR hoặc lỗi khác.
        break;
    }
    consume(buffer, (size_t)n);
}
~~~

Đây là phác thảo luồng xử lý; chương trình thực tế cần kiểm tra partial write, EINTR, đóng descriptor đúng cách và quản lý vòng đời tiến trình. write() có thể ghi ít byte hơn yêu cầu nên writer phải tiếp tục từ phần còn lại.

## 10. Socket và TCP flow control

Socket stream có buffer gửi và nhận ở kernel. Khi ứng dụng gọi send(), dữ liệu thường được đưa vào send buffer của kernel; lời gọi thành công không có nghĩa tiến trình bên kia đã đọc hoặc xử lý dữ liệu.

Nếu receiver đọc chậm:

1. Receive buffer phía kernel tăng.
2. TCP receiver quảng bá receive window (rwnd) nhỏ dần.
3. Khi receive window về 0, sender phải ngừng gửi payload mới cho đến khi receiver quảng bá window mở lại, ngoài các probe cần thiết theo TCP.
4. Khi ứng dụng receiver đọc dữ liệu, kernel giải phóng buffer và có thể quảng bá window lớn hơn.

Đây là **TCP flow control**: ngăn sender làm tràn buffer của receiver.

### Flow control khác congestion control

TCP còn có **congestion control** để tránh làm quá tải mạng:

- Receive window (rwnd) phản ánh khả năng nhận của phía đích.
- Congestion window (cwnd) phản ánh giới hạn gửi do thuật toán kiểm soát tắc nghẽn mạng.
- Lượng dữ liệu có thể đang bay thường bị giới hạn bởi giá trị nhỏ hơn trong các giới hạn liên quan.

Flow control bảo vệ receiver; congestion control bảo vệ mạng. Chúng phối hợp nhưng không thay thế nhau.

### Ứng dụng vẫn cần backpressure

TCP chỉ điều tiết byte giữa các stack TCP. Nó không biết ứng dụng đã parse message, ghi database hay hoàn tất công việc nghiệp vụ chưa. Receiver có thể đọc nhanh socket rồi đẩy dữ liệu vào một queue không giới hạn; khi đó kernel không bị đầy nhưng RAM của ứng dụng vẫn tăng.

Do vậy, ứng dụng cần dừng đọc socket, giới hạn queue hoặc phát tín hiệu lên protocol tầng ứng dụng khi downstream không xử lý kịp.

## 11. UDP và message transport không có backpressure tự nhiên tương đương TCP

UDP không cung cấp cơ chế flow control đầu cuối tương tự receive window của TCP. Sender có thể gửi datagram nhanh hơn receiver xử lý; datagram có thể bị drop ở kernel, network hoặc ứng dụng.

Với UDP, ứng dụng cần tự thiết kế:

- Rate control hoặc pacing ở sender.
- Feedback về packet loss, queue depth hoặc năng lực receiver.
- Giới hạn số datagram outstanding.
- Retry/acknowledgement nếu nghiệp vụ cần giao nhận.
- Drop policy và giới hạn tải.

Không nên giả định gửi thành công qua sendto() nghĩa là datagram đã đến hoặc được xử lý. UDP là datagram best-effort; độ tin cậy và điều tiết cần được xây dựng ở tầng ứng dụng nếu cần.

## 12. Message queue và giới hạn dung lượng

Message queue thường lưu từng message có ranh giới rõ, khác với byte stream của pipe/socket. Hệ thống có thể giới hạn:

- Số message tối đa.
- Tổng byte tối đa.
- Kích thước tối đa của một message.
- Số message theo priority hoặc tenant.
- Thời gian message được giữ.

Khi queue đầy, API có thể block, trả lỗi, từ chối enqueue hoặc áp dụng chính sách broker. Ví dụ, POSIX message queue có thể trả EAGAIN khi dùng nonblocking mode và queue không còn chỗ; ở blocking mode, sender có thể chờ đến khi có slot.

Message broker phân tán có thể có retention theo disk, partition và consumer offset. Một queue lưu được nhiều message trên disk vẫn cần giới hạn backlog, vì storage, thời gian xử lý và độ trễ đầu cuối đều hữu hạn.

### Shared-memory ring buffer

Một số hệ thống IPC dùng vùng shared memory làm **ring buffer** (bộ đệm vòng). Buffer có số slot cố định; producer ghi vào vị trí head, consumer đọc ở vị trí tail. Khi đi đến cuối vùng nhớ, chỉ số quay về đầu.

~~~text
          head (producer)
             |
             v
+------+------+------+------+------+
| used | used | free | free | used |
+------+------+------+------+------+
                    ^
                    |
                tail (consumer)
~~~

Ring buffer có dung lượng hữu hạn. Khi không còn slot trống, producer phải chờ consumer giải phóng slot, trả trạng thái full hoặc dùng credit để biết còn bao nhiêu slot có thể ghi. Consumer chỉ trả slot sau khi đã đọc xong dữ liệu trong slot đó.

Mô hình single-producer/single-consumer (SPSC) thường đơn giản hơn vì chỉ một bên cập nhật head và một bên cập nhật tail. Multi-producer hoặc multi-consumer cần cơ chế đặt chỗ và công bố slot an toàn, chẳng hạn sequence number, atomic operation hoặc khóa phù hợp. Thứ tự memory và trạng thái slot phải được đồng bộ đúng; nếu không, consumer có thể đọc slot trước khi producer hoàn tất ghi.

Shared memory giảm sao chép dữ liệu giữa tiến trình, nhưng không tự cung cấp backpressure hay đánh thức tiến trình đang chờ. Có thể kết hợp semaphore, eventfd, futex hoặc primitive process-shared được hệ điều hành hỗ trợ để thông báo có dữ liệu/slot trống. Cơ chế đồng bộ phải phù hợp với nền tảng và vòng đời vùng nhớ.

### Queue bền vững không đồng nghĩa queue vô hạn

Ghi message xuống disk giúp chịu được restart và tăng sức chứa so với RAM, nhưng backlog quá lớn vẫn có chi phí:

- Tăng dung lượng đĩa và I/O.
- Consumer phải mất lâu mới bắt kịp.
- Message cũ có thể hết hạn nghiệp vụ.
- Retry và redelivery có thể làm tải tăng thêm.
- Khả năng phục hồi sau sự cố giảm nếu backlog tiếp tục tích tụ.

## 13. Các cách truyền backpressure

Backpressure có thể được truyền bằng nhiều kiểu giao thức:

| Cách | Cơ chế | Ví dụ |
|---|---|---|
| Blocking | Gửi chờ đến khi có chỗ | Blocking pipe write, bounded queue put |
| Try-send | Gửi thử, báo đầy nếu không thể | Nonblocking write, try_send |
| Pause/resume | Consumer yêu cầu tạm dừng rồi bật lại | Stream API, socket read loop |
| Credit-based | Consumer cấp số lượng byte/message được phép gửi | Network protocol, shared-memory ring |
| Demand-based | Consumer yêu cầu số phần tử cụ thể | Reactive Streams |
| Window-based | Receiver quảng bá cửa sổ nhận | TCP |
| Feedback-based | Receiver gửi tốc độ/queue feedback | Streaming service, media transport |

Chọn cơ chế phù hợp với latency, khả năng block, tính bất đồng bộ và phạm vi tiến trình. Nếu producer không thể block, cần có tín hiệu hoặc policy khác để xử lý khi buffer đầy.

## 14. High watermark và low watermark

Một cách phổ biến để tránh bật/tắt pause liên tục là dùng hai ngưỡng:

- **High watermark:** khi buffer đạt ngưỡng cao, yêu cầu producer dừng hoặc giảm tốc.
- **Low watermark:** khi buffer giảm xuống ngưỡng thấp, cho phép producer tiếp tục.

Ví dụ buffer có dung lượng 10 MiB:

- High watermark = 8 MiB.
- Low watermark = 4 MiB.

Khi queue đạt 8 MiB, hệ thống pause producer. Consumer tiếp tục xử lý. Khi queue giảm xuống dưới 4 MiB, producer được resume.

Khoảng cách giữa hai ngưỡng tạo **hysteresis**, tránh trạng thái pause/resume liên tục khi queue dao động quanh một ngưỡng duy nhất.

~~~mermaid
flowchart TD
    A["Producer đang gửi"] --> B{"Queue >= high watermark?"}
    B -->|Không| A
    B -->|Có| C["Pause hoặc giảm tốc producer"]
    C --> D["Consumer xử lý, queue giảm"]
    D --> E{"Queue <= low watermark?"}
    E -->|Chưa| D
    E -->|Rồi| F["Resume producer"]
    F --> A
~~~

Watermark cần được chọn theo byte hoặc số message phù hợp. Với message size biến đổi, giới hạn theo số phần tử có thể không bảo vệ được RAM; cần thêm giới hạn tổng byte và message tối đa.

## 15. Credit-based flow control

Trong credit-based flow control, receiver cấp cho sender một số credit biểu thị lượng dữ liệu được phép gửi thêm. Mỗi message hoặc byte tiêu thụ một phần credit. Khi consumer xử lý xong và giải phóng buffer, nó cấp lại credit.

Ví dụ receiver có 100 slot:

1. Ban đầu sender có 100 credit.
2. Sender gửi 30 message, còn 70 credit.
3. Receiver xử lý 20 message và trả lại 20 credit.
4. Sender có thể gửi thêm 20 message.

Credit giúp sender không vượt quá dung lượng receiver đã dành riêng. Nó đặc biệt hữu ích trong protocol bất đồng bộ, shared-memory ring buffer và hệ thống có nhiều producer.

### Credit phải gắn với tài nguyên thật

Nếu receiver cấp credit nhưng không dành buffer tương ứng, nhiều sender có thể cùng tiêu thụ một dung lượng tưởng tượng và gây overflow. Cần xác định:

- Credit tính theo message, byte hay slot.
- Credit được cấp cho từng sender hay toàn hệ thống.
- Credit có hết hạn khi sender disconnect không.
- Message bị retry có tiêu thụ credit lần nữa không.
- Credit trả lại khi message được nhận, được xử lý hay được commit bền vững.

Điểm trả credit phải phù hợp với ý nghĩa của backpressure. Nếu trả ngay khi đọc khỏi socket nhưng trước khi xử lý, downstream queue vẫn có thể tăng không giới hạn.

## 16. Điều tiết bên gửi bằng token bucket

Backpressure phản ánh trạng thái downstream. Một cách điều tiết bổ sung là giới hạn tốc độ gửi theo ngân sách.

**Token bucket** có:

- Bucket capacity \(C\): số token tối đa.
- Refill rate \(r\): tốc độ thêm token mỗi giây.
- Mỗi message/byte cần tiêu thụ token trước khi gửi.

Nếu bucket có token, sender được gửi. Nếu không, sender phải chờ, giảm tốc hoặc từ chối công việc. Bucket cho phép burst ngắn tối đa theo số token tích lũy nhưng giới hạn tốc độ trung bình theo refill rate.

Ví dụ bucket có capacity 100 request và refill 50 request/giây. Sender có thể phát burst tối đa 100 request khi bucket đầy; về lâu dài tốc độ trung bình bị giới hạn gần 50 request/giây.

Token bucket phù hợp với quota theo client/tenant hoặc giới hạn API. Để thích ứng với consumer, refill rate có thể được điều chỉnh dựa trên queue depth, latency và feedback.

## 17. Leaky bucket và pacing

**Leaky bucket** mô hình hóa một hàng đợi được phục vụ ở tốc độ gần cố định. Request đến nhanh được xếp hàng; đầu ra rời queue theo nhịp ổn định. Nếu queue đầy, request mới bị từ chối hoặc drop theo policy.

**Pacing** phân tán việc gửi theo thời gian thay vì phát một burst lớn. Nó hữu ích khi sender có nhiều dữ liệu sẵn sàng nhưng mạng hoặc receiver chỉ nên nhận một lượng đều đặn.

| Cơ chế | Đặc điểm |
|---|---|
| Token bucket | Cho phép burst trong giới hạn token, kiểm soát tốc độ trung bình |
| Leaky bucket | Làm đều tốc độ đầu ra, queue hấp thụ burst |
| Fixed window | Đếm request trong từng cửa sổ thời gian; có thể tạo burst ở ranh giới cửa sổ |
| Sliding window | Tính quota theo cửa sổ trượt, mượt hơn fixed window |
| Adaptive pacing | Điều chỉnh nhịp gửi theo feedback hoặc tải quan sát được |

Rate control không thay thế giới hạn buffer. Ngay cả sender đã được pacing vẫn cần bounded queue vì tốc độ và latency có thể thay đổi.

## 18. Chọn policy khi buffer đầy

Không có một policy đúng cho mọi loại dữ liệu. Cần dựa vào ý nghĩa nghiệp vụ:

| Policy | Hành vi | Phù hợp khi |
|---|---|---|
| Block | Chờ có chỗ | Có thể dừng producer và không giữ tài nguyên gây deadlock |
| Reject | Trả lỗi cho producer | Producer có thể retry hoặc báo lỗi upstream |
| Drop newest | Bỏ dữ liệu mới đến | Dữ liệu cũ quan trọng hơn và dữ liệu mới có thể bỏ |
| Drop oldest | Bỏ dữ liệu cũ nhất | Ưu tiên trạng thái mới, như telemetry realtime |
| Coalesce | Gộp nhiều cập nhật thành một | Chỉ cần trạng thái mới nhất của cùng key |
| Sample | Giữ một phần dữ liệu | Phân tích xu hướng, metric hoặc log có thể lấy mẫu |
| Spill to disk | Chuyển backlog sang storage | Chấp nhận thêm latency và có cơ chế giới hạn disk |
| Load shed | Từ chối một phần request | Hệ thống cần giữ phần còn lại khỏe mạnh |

Ví dụ, telemetry nhiệt độ có thể dùng drop-oldest vì giá trị mới có ích hơn giá trị cũ. Lệnh chuyển tiền không thể drop tùy tiện; cần durable queue, acknowledgement và retry có idempotency.

## 19. End-to-end backpressure trong pipeline nhiều bước

Một pipeline có thể gồm nhiều stage:

~~~text
Source -> Parse -> Validate -> Enrich -> Store
  S1       S2        S3        S4      S5
~~~

Nếu Store chậm, queue trước Store tăng. Nếu chỉ giới hạn queue cuối cùng nhưng các stage trước tiếp tục đọc và tạo output, backlog có thể chuyển sang queue khác hoặc RAM của worker.

Backpressure hiệu quả cần truyền ngược qua các stage:

1. Store chậm, queue đầu vào đạt high watermark.
2. Enrich tạm dừng lấy item mới từ Validate.
3. Queue Validate đầy, Parse tạm dừng.
4. Parse dừng đọc source hoặc yêu cầu source giảm tốc.

Nếu source là socket TCP, dừng đọc có thể làm receive window thu hẹp. Nếu source là broker, consumer có thể giảm prefetch hoặc tạm dừng partition. Nếu source không hỗ trợ pause, hệ thống phải buffer có giới hạn, drop hoặc persist dữ liệu theo policy.

## 20. Backpressure trong event loop và hệ thống bất đồng bộ

Event loop xử lý nhiều socket hoặc task trên một thread. Nếu callback nhận dữ liệu rồi đẩy vô hạn vào queue nội bộ, event loop vẫn đọc nhanh nhưng memory tăng khi downstream chậm.

Các nguyên tắc:

- Giới hạn queue theo message và byte.
- Dừng đăng ký đọc hoặc pause stream khi đạt high watermark.
- Chỉ resume khi queue giảm dưới low watermark.
- Tránh block thread event loop bằng thao tác I/O đồng bộ lâu.
- Giới hạn số task đồng thời; không tạo một task mới cho mọi message nếu task queue không bị giới hạn.
- Hủy hoặc timeout task khi client disconnect.

### Ví dụ với asyncio.Queue

~~~python
import asyncio

queue = asyncio.Queue(maxsize=500)

async def producer(source):
    async for item in source:
        # put() chờ khi queue đã đạt maxsize.
        await queue.put(item)

async def consumer():
    while True:
        item = await queue.get()
        try:
            await process(item)
        finally:
            queue.task_done()

async def process(item):
    # Thay bằng thao tác xử lý bất đồng bộ thực tế.
    await asyncio.sleep(0.01)
~~~

maxsize tạo giới hạn số phần tử; await queue.put() tạo backpressure bằng cách chờ khi queue đầy. Ví dụ này chỉ giới hạn số item, không giới hạn tổng byte. Nếu item có kích thước biến đổi lớn, cần thêm bộ đếm byte hoặc semaphore theo trọng lượng.

### StreamWriter.drain()

Trong asyncio streams, writer.write(data) có thể thêm dữ liệu vào buffer ghi của transport. await writer.drain() chờ khi buffer đã vượt high watermark cho đến khi nó giảm xuống dưới low watermark. Đây là backpressure ở buffer ghi cục bộ; nó không chứng minh peer đã đọc hoặc xử lý message.

## 21. Deadlock do backpressure

Backpressure có thể gây deadlock nếu các tiến trình giữ tài nguyên trong lúc chờ buffer:

1. Process A giữ lock L1 và chờ ghi vào pipe A-B đang đầy.
2. Process B giữ lock L2 và chờ ghi vào pipe B-A đang đầy.
3. Mỗi process chỉ đọc pipe sau khi lấy được lock do process kia giữ.
4. Cả hai chờ nhau và không ai giải phóng buffer.

Một dạng khác xuất hiện khi một thread block khi gửi nhưng thread duy nhất có thể đọc dữ liệu lại đang chờ thread gửi hoàn tất.

### Cách tránh

- Không giữ mutex quan trọng trong lúc chờ I/O hoặc queue capacity.
- Tách thread/event loop gửi và nhận khi cần.
- Đặt thứ tự lock nhất quán.
- Dùng timeout hoặc cancellation để phá trạng thái chờ vô hạn.
- Thiết kế protocol có giới hạn message và khả năng tiến triển hai chiều.
- Không dùng một queue chung cho control message và data message nếu data backlog có thể chặn control message cần để giải phóng backlog.

Backpressure phải tạo sự giảm tốc có kiểm soát, không khóa vòng các thành phần cần nhau để tiến triển.

## 22. Buffer ở nhiều tầng và nguy cơ cộng dồn

Một message có thể tồn tại đồng thời hoặc lần lượt ở nhiều buffer:

- Buffer ứng dụng của producer.
- Queue nội bộ của runtime.
- Kernel socket send buffer.
- Buffer mạng và hàng đợi thiết bị.
- Kernel receive buffer.
- Queue ứng dụng của receiver.
- Queue của worker hoặc database client.

Giới hạn từng buffer riêng lẻ chưa chắc bảo đảm tổng bộ nhớ nhỏ. Nếu có 10.000 kết nối, mỗi kết nối được phép giữ 1 MiB, tổng ngân sách có thể lên tới khoảng 10 GiB chỉ cho một tầng buffer.

Thiết kế cần tính:

\[
M_{\text{total}}\approx \sum_i N_i\times B_i
\]

Trong đó \(N_i\) là số instance/kết nối của tầng i và \(B_i\) là giới hạn buffer mỗi instance. Cần cộng thêm overhead, dữ liệu đang xử lý và các bản sao trung gian.

### Giới hạn theo kết nối và toàn hệ thống

Nên có cả:

- Giới hạn mỗi connection/client.
- Giới hạn mỗi tenant hoặc partition.
- Giới hạn toàn tiến trình.
- Giới hạn số request đang xử lý.
- Giới hạn payload tối đa.
- Giới hạn thời gian message nằm trong queue.

Giới hạn toàn cục ngăn tổng tải vượt RAM; giới hạn theo client ngăn một client chiếm hết tài nguyên của những client khác.

## 23. Batching: tăng hiệu quả nhưng phải kiểm soát latency

Gom nhiều message thành một batch có thể giảm syscall, context switch, network overhead hoặc transaction overhead. Tuy nhiên, batch lớn giữ dữ liệu lâu hơn trước khi gửi và có thể làm latency tăng.

Các điều cần cân bằng:

- Batch size tối đa theo số message hoặc byte.
- Thời gian chờ tối đa để batch đủ lớn.
- Mức tải hiện tại và queue depth.
- Kích thước message cực đại.
- Khả năng xử lý burst của receiver.

Một chiến lược phổ biến là flush batch khi đạt một trong hai điều kiện: đủ kích thước hoặc hết thời gian chờ. Khi backpressure xuất hiện, sender có thể giảm batch size hoặc dừng nhận thêm công việc.

## 24. Retry và backpressure

Retry không có giới hạn có thể khuếch đại overload:

1. Consumer chậm, queue đầy.
2. Producer nhận lỗi và retry ngay.
3. Retry tạo thêm request, tăng tải cho consumer.
4. Consumer càng chậm, lỗi càng nhiều.

Đây là retry storm. Cần kết hợp:

- Exponential backoff.
- Jitter để các client không retry cùng thời điểm.
- Giới hạn số lần retry và deadline tổng.
- Retry budget theo client/service.
- Circuit breaker khi downstream lỗi kéo dài.
- Idempotency key cho thao tác có side effect.
- Phân biệt lỗi tạm thời (có thể retry) với lỗi vĩnh viễn (không retry).

Backpressure báo rằng hệ thống cần giảm tốc; retry tức thì làm điều ngược lại. Producer cần tôn trọng tín hiệu chờ hoặc retry-after nếu protocol cung cấp.

## 25. Timeout, cancellation và vòng đời message

Message nằm trong queue quá lâu có thể không còn giá trị khi được xử lý. Ví dụ, request tìm kiếm có deadline 200 ms nhưng chờ queue 5 giây. Xử lý tiếp có thể tiêu tốn CPU mà client đã đóng kết nối.

Nên định nghĩa:

- Deadline từ lúc request bắt đầu.
- Thời gian tối đa được chờ trong queue.
- Cách hủy công việc khi client disconnect.
- Message nào được phép tiếp tục sau cancellation.
- Cách xác nhận message chỉ sau khi xử lý hoặc commit theo semantics.
- Cách giải phóng credit và buffer khi hủy.

Cancellation phải truyền đến các stage downstream khi có thể. Nếu chỉ hủy response mà công việc nặng vẫn chạy, hệ thống vẫn tiêu tốn tài nguyên cho request không còn người nhận.

## 26. Backpressure trong hệ thống phân tán

Trong hệ thống phân tán, backpressure cần đi qua mạng và nhiều service. Một service có thể:

- Giảm số message prefetch từ broker.
- Tạm pause partition hoặc consumer.
- Chỉ ACK sau khi xử lý xong.
- Giảm concurrency hoặc số request outstanding.
- Trả 429 Too Many Requests hoặc 503 Service Unavailable kèm hướng dẫn retry phù hợp.
- Công bố credit hoặc window ở protocol riêng.

### Prefetch và acknowledgement

Consumer broker thường được phép nhận trước một số message chưa ACK. Prefetch quá lớn có thể làm nhiều message dồn vào một consumer, tăng memory và thời gian chờ. Prefetch quá nhỏ có thể giảm throughput do consumer thường xuyên chờ broker.

ACK cần phản ánh đúng mức hoàn tất. Nếu ACK ngay khi message được đưa vào RAM nhưng trước khi xử lý bền vững, broker có thể không redeliver khi consumer crash và dữ liệu có thể mất theo semantics của hệ thống.

### Backpressure qua nhiều service

Nếu Service C chậm, Service B cần giảm tốc nhận việc từ A; A có thể giảm tốc nhận từ client. Nếu B chỉ đẩy backlog sang broker không giới hạn, áp lực chưa biến mất mà chỉ chuyển vị trí. Cần theo dõi tổng backlog và thời gian tồn tại của message qua toàn pipeline.

## 27. Chọn giữa chờ, từ chối và drop

Chính sách overload nên dựa trên loại công việc:

| Loại dữ liệu/công việc | Chính sách thường phù hợp | Lý do |
|---|---|---|
| Giao dịch tài chính | Chờ có giới hạn, từ chối rõ ràng, durable queue và retry idempotent | Không được mất hoặc xử lý lặp ngoài ý muốn |
| Telemetry realtime | Sample hoặc drop-oldest theo yêu cầu quan sát | Dữ liệu mới có thể hữu ích hơn backlog cũ |
| Video/live media | Drop frame cũ hoặc giảm bitrate/resolution | Độ trễ quan trọng hơn phát lại mọi frame |
| Job batch | Durable queue, giới hạn concurrency và backlog | Có thể chờ lâu nhưng cần quản lý dung lượng |
| Request tương tác | Deadline, bounded queue, reject nhanh khi quá tải | Request hết hạn không nên nằm chờ vô hạn |
| Cache invalidation/state update | Coalesce theo key nếu semantics cho phép | Nhiều cập nhật có thể gộp thành trạng thái cuối |

Không áp dụng drop hoặc coalesce nếu mỗi message là một sự kiện nghiệp vụ độc lập cần được lưu lại.

## 28. Đo lường backpressure và queue health

Các chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Queue depth | Số message đang chờ |
| Queue bytes | Tổng payload/ước lượng bộ nhớ đang chờ |
| Queue age | Tuổi của message cũ nhất hoặc thời gian chờ percentile |
| Arrival rate | Tốc độ message đến |
| Service rate | Tốc độ consumer hoàn tất xử lý |
| In-flight count | Số message đã nhận nhưng chưa hoàn tất |
| Block duration | Thời gian producer bị block/chờ credit |
| Pause/resume count | Tần suất backpressure được kích hoạt |
| Rejected/dropped count | Số message bị từ chối hoặc loại bỏ |
| Retry count | Số lần gửi lại |
| Consumer lag | Khoảng cách giữa vị trí message mới nhất và vị trí đã xử lý |
| Memory per connection | Mức buffer tiêu thụ theo kết nối |

Queue depth thấp không luôn có nghĩa hệ thống khỏe: queue có thể bị drop trước khi tăng, hoặc consumer có thể block ở một tài nguyên khác. Queue age và service rate giúp nhìn rõ hơn.

### Cảnh báo hữu ích

- Queue depth/bytes duy trì gần high watermark.
- Queue age tăng liên tục.
- Arrival rate vượt service rate trong thời gian dài.
- Producer block time hoặc reject rate tăng đột ngột.
- Consumer lag tăng trong khi CPU thấp (có thể bị I/O block).
- Memory per connection tăng theo số client.
- Retry rate tăng cùng lúc với latency.

## 29. Quy trình điều tra khi queue tăng

Khi thấy queue tăng, không nên chỉ tăng buffer. Hãy xác định nguyên nhân:

1. Đo arrival rate và service rate theo cùng đơn vị.
2. Xác định stage nào có service rate thấp nhất.
3. Kiểm tra CPU, I/O, lock contention, network và dependency downstream.
4. Xem queue age và kích thước message.
5. Xác định có một client/tenant tạo phần lớn tải không.
6. Kiểm tra retry storm hoặc redelivery.
7. Xem buffer ở tầng kernel, runtime và application.
8. Chọn hành động: tăng năng lực consumer, giảm producer rate, giới hạn concurrency, reject/drop hoặc chuyển backlog sang storage.
9. Đo lại latency, throughput, memory và tỷ lệ lỗi sau thay đổi.

Tăng buffer chỉ hợp lý nếu cần hấp thụ burst có giới hạn và RAM còn ngân sách. Nếu tải trung bình vượt năng lực xử lý, tăng buffer chỉ kéo dài thời gian trước khi quá tải.

## 30. Ví dụ thiết kế bounded producer-consumer queue

Một queue an toàn có thể dùng giới hạn số phần tử, giới hạn byte và chính sách chờ:

~~~python
import asyncio

queue = asyncio.Queue(maxsize=500)

async def producer(source):
    async for item in source:
        # put() chờ khi queue đã đạt maxsize.
        await queue.put(item)

async def consumer():
    while True:
        item = await queue.get()
        try:
            await process(item)
        finally:
            queue.task_done()

async def process(item):
    # Thay bằng thao tác xử lý bất đồng bộ thực tế.
    await asyncio.sleep(0.01)
~~~

maxsize tạo giới hạn số phần tử; await queue.put() tạo backpressure bằng cách chờ khi queue đầy. Ví dụ này chỉ giới hạn số item, không giới hạn tổng byte. Nếu item có kích thước biến đổi lớn, cần thêm bộ đếm byte hoặc semaphore theo trọng lượng.

Trong ví dụ, task_done() chỉ giảm bộ đếm công việc chưa hoàn tất của asyncio.Queue để hỗ trợ join(); nó không phải acknowledgement bền vững và vẫn chạy trong finally kể cả khi process(item) phát sinh lỗi. Nếu xử lý thất bại, ứng dụng phải tự thực hiện retry, chuyển dead-letter hoặc ghi nhận lỗi theo policy riêng; không được xem việc task_done() chạy là bằng chứng nghiệp vụ đã thành công.

Trong asyncio streams, writer.write(data) có thể thêm dữ liệu vào buffer ghi của transport. await writer.drain() chờ khi buffer đã vượt high watermark cho đến khi nó giảm xuống dưới low watermark. Đây là backpressure ở buffer ghi cục bộ; nó không chứng minh peer đã đọc hoặc xử lý message.

## 31. Những hiểu nhầm thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Tăng buffer luôn giải quyết overload | Buffer chỉ hấp thụ burst; tải trung bình vượt năng lực sẽ làm queue tiếp tục tăng |
| TCP bảo đảm ứng dụng receiver xử lý kịp | TCP flow control bảo vệ receive buffer; ứng dụng vẫn có thể tạo queue nội bộ không giới hạn |
| send() thành công nghĩa là peer đã xử lý | Thường chỉ có nghĩa dữ liệu được chấp nhận vào tầng gửi cục bộ |
| Pipe capacity bằng PIPE_BUF | Capacity là dung lượng pipe; PIPE_BUF liên quan tính nguyên tử của write giữa nhiều writer |
| Queue bền vững có thể không giới hạn | Disk cũng hữu hạn; backlog dài làm tăng latency, I/O và thời gian recovery |
| Rate limiting và backpressure giống nhau | Rate limiting áp quota; backpressure phản ánh khả năng tiêu thụ hiện tại |
| Drop message luôn sai | Với telemetry hoặc dữ liệu realtime, drop có chủ đích có thể đúng; với giao dịch thì thường không |
| ACK ngay khi nhận là an toàn | ACK cần khớp với mức xử lý/bền vững mà producer kỳ vọng |
| Retry liên tục giúp hệ thống phục hồi nhanh | Retry storm có thể khuếch đại overload |
| Chỉ cần giới hạn số item | Message size biến đổi đòi hỏi giới hạn byte và payload tối đa |

## 32. Bài tập tính dung lượng buffer

Một producer tạo 1.500 message/giây. Consumer xử lý 1.000 message/giây. Hệ thống cần hấp thụ burst tối đa 4 giây trước khi producer có thể nhận tín hiệu pause. Message trung bình 2 KiB.

Hãy tính:

1. Hàng đợi tăng bao nhiêu message trong 4 giây?
2. Payload buffer tối thiểu cần bao nhiêu KiB/MiB?
3. Nếu có 20 producer tương tự và mỗi producer có queue riêng, tổng payload buffer ước lượng là bao nhiêu?
4. Vì sao kết quả này chưa phải ngân sách RAM production?

Gợi ý:

- Chênh lệch tốc độ là 500 message/giây.
- Queue tăng khoảng 2.000 message trong 4 giây.
- Payload khoảng 4.000 KiB, tương đương gần 3,91 MiB cho một producer.
- Với 20 producer, payload khoảng 78,1 MiB; chưa gồm overhead, in-flight item, buffer kernel và headroom.

## 33. Bài tập chọn overload policy

Chọn policy phù hợp cho từng trường hợp và giải thích:

1. Một dịch vụ nhận lệnh chuyển tiền, database tạm thời chậm.
2. Một pipeline xử lý camera realtime, frame cũ không còn giá trị khi đã quá trễ.
3. Một hệ thống thu thập nhiệt độ, chỉ cần giá trị mới nhất cho mỗi sensor.
4. Một worker xử lý báo cáo batch, công việc có thể chờ nhưng không được mất.
5. Một API tương tác có deadline 300 ms, queue đang có thời gian chờ 2 giây.

Gợi ý:

- Giao dịch cần durable handling, bounded wait, reject rõ ràng và idempotent retry.
- Video realtime có thể drop frame cũ hoặc giảm chất lượng.
- Telemetry theo sensor có thể coalesce theo key nếu nghiệp vụ chỉ cần trạng thái mới nhất.
- Batch job dùng durable queue và giới hạn backlog.
- API hết deadline nên reject/load shed thay vì xếp thêm công việc chắc chắn trả kết quả muộn.

## 34. Checklist thiết kế backpressure

- [ ] Đã đo arrival rate và service rate của từng stage chưa?
- [ ] Queue có giới hạn cả số item và tổng byte không?
- [ ] Có giới hạn payload tối đa cho một message không?
- [ ] Buffer sizing có dựa trên burst và thời gian consumer tạm dừng không?
- [ ] Có tính tổng buffer trên mỗi connection và toàn tiến trình không?
- [ ] Khi queue đầy, policy block/reject/drop/spill đã rõ chưa?
- [ ] Producer có nhận tín hiệu pause, credit hoặc retry-after không?
- [ ] Có high/low watermark để tránh pause/resume liên tục không?
- [ ] Credit được trả lại đúng thời điểm tài nguyên thật sự được giải phóng chưa?
- [ ] TCP flow control có bị nhầm với xử lý ở tầng ứng dụng không?
- [ ] Event loop có tránh block và tránh tạo task vô hạn không?
- [ ] Retry có backoff, jitter, budget và idempotency không?
- [ ] Cancellation và deadline có truyền qua pipeline không?
- [ ] Có nguy cơ deadlock do giữ lock trong lúc chờ buffer không?
- [ ] Có theo dõi queue age, bytes, service rate, block time và drop/reject không?
- [ ] Đã thử overload, consumer slowdown, disconnect và burst trong môi trường kiểm thử chưa?

## 35. Kết nối với IPC, hệ điều hành và độ tin cậy

Backpressure là một cơ chế điều phối tài nguyên giữa các tiến trình. Pipe và bounded queue có thể block hoặc từ chối ghi khi đầy; TCP dùng receive window để bảo vệ buffer phía nhận; message broker dùng prefetch, acknowledgement và quota; event loop cần pause/resume hoặc demand để không tích lũy task vô hạn. Các cơ chế này khác nhau ở tầng triển khai nhưng cùng phản ánh một nguyên tắc: upstream chỉ nên tạo lượng công việc mà downstream có thể tiếp nhận.

Dung lượng buffer quyết định hệ thống hấp thụ burst trong bao lâu. Little's Law liên hệ queue depth, throughput và latency; queue dài có thể làm request chờ lâu dù không tăng năng lực xử lý. Token bucket, leaky bucket, pacing và credit-based flow control giúp điều tiết tốc độ; drop, reject và load shedding xử lý phần tải vượt khả năng.

Thiết kế IPC bền vững cần giới hạn tài nguyên ở mọi tầng, truyền áp lực ngược đến nguồn tạo dữ liệu, chọn policy phù hợp với ý nghĩa message và đo queue age cùng service rate. Khi đó, hệ thống có thể giảm tốc có kiểm soát, giữ latency và bộ nhớ trong giới hạn, đồng thời tránh biến một consumer chậm thành sự cố dây chuyền.
