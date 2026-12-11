# Backpressure từ socket lên xử lý của ứng dụng

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Mô tả đường đi của dữ liệu từ TCP socket đến hàng đợi và worker xử lý của ứng dụng.
- Giải thích vì sao ứng dụng đọc socket chậm có thể làm Receive Window giảm và cuối cùng tạo Zero Window.
- Phân biệt backpressure ở tầng ứng dụng với flow control của TCP và congestion control của mạng.
- Thiết kế hàng đợi có giới hạn, high/low watermark và cơ chế pause/resume đọc socket.
- Nhận biết backpressure ở chiều gửi, partial write và ý nghĩa của thao tác drain.
- Chẩn đoán tình trạng nghẽn bằng socket metrics, queue depth và packet capture.

## 1. Backpressure là gì?

**Backpressure (áp lực ngược)** là cơ chế truyền tín hiệu về phía tạo dữ liệu khi một thành phần phía sau không thể tiếp nhận hoặc xử lý dữ liệu nhanh bằng tốc độ dữ liệu đến. Thành phần phía trước cần giảm tốc độ, tạm dừng hoặc từ chối thêm dữ liệu để hàng đợi không tăng vô hạn.

Trong một ứng dụng TCP server, dữ liệu có thể đi qua nhiều lớp trước khi được xử lý:

~~~mermaid
flowchart TD
    N[Mạng / TCP peer] --> K[IP và TCP trong kernel]
    K --> R[Receive buffer của socket]
    R --> A[Ứng dụng đọc socket]
    A --> Q[Hàng đợi công việc của ứng dụng]
    Q --> W[Worker xử lý]
    W --> D[Kết quả / lưu trữ / phản hồi]
    W -.->|Hàng đợi đầy: pause đọc| A
    A -.->|Không đọc thêm: buffer tăng| R
    R -.->|Receive Window giảm| K
    K -.->|Quảng bá cửa sổ nhỏ hơn| N
~~~

Backpressure hiệu quả cần được duy trì xuyên suốt chuỗi này. Nếu worker xử lý chậm nhưng ứng dụng vẫn đọc socket liên tục rồi đẩy dữ liệu vào một hàng đợi không giới hạn, TCP không nhìn thấy sự chậm trễ của worker. Kernel vẫn được giải phóng receive buffer, còn hàng đợi ứng dụng tiếp tục tăng và tiêu thụ bộ nhớ.

Mục tiêu là giữ tổng lượng dữ liệu đang chờ ở mức có thể kiểm soát. Khi thành phần tiêu thụ không theo kịp, thành phần tạo dữ liệu phải nhận được tín hiệu để giảm tốc độ trước khi hệ thống hết bộ nhớ hoặc tăng độ trễ quá mức.

## 2. Từ tốc độ xử lý ứng dụng đến Receive Window

TCP không biết ý nghĩa nghiệp vụ của dữ liệu và không biết worker của ứng dụng đang bận hay rảnh. TCP chỉ quản lý byte trong socket và quảng bá không gian nhận cho peer.

Một chuỗi backpressure ở chiều nhận thường diễn ra như sau:

1. Peer gửi dữ liệu vào kết nối TCP.
2. Kernel phía nhận xác thực sequence number và lưu byte vào receive buffer của socket.
3. Ứng dụng đọc byte bằng `recv()`, `read()` hoặc API bất đồng bộ.
4. Nếu ứng dụng xử lý chậm, hàng đợi công việc có thể đầy.
5. Ứng dụng tạm dừng đọc socket hoặc chờ hàng đợi có chỗ trống.
6. Vì ứng dụng không lấy thêm byte ra, receive buffer trong kernel dần đầy.
7. TCP quảng bá Receive Window nhỏ hơn; khi không còn chỗ nhận dữ liệu mới, nó có thể quảng bá Zero Window.
8. Peer giảm hoặc tạm dừng gửi dữ liệu mới theo cửa sổ nhận được quảng bá.

TCP receiver thông thường không được thu hẹp cạnh phải của cửa sổ đã quảng bá (advertised window right edge), vì peer có thể đã gửi dữ liệu nằm trong vùng đó. Khi ứng dụng ngừng đọc, các byte đã được cho phép vẫn có thể đang trên đường đến hoặc nằm trong buffer. Dung lượng cửa sổ còn trống có thể giảm khi dữ liệu được nhận và ACK tiến lên; khi receiver không còn vùng mới để cho phép, nó có thể quảng bá Window bằng 0. Vì vậy, backpressure không nhất thiết làm trường Window chuyển về 0 ngay tại thời điểm ứng dụng pause.

~~~mermaid
sequenceDiagram
    participant P as TCP peer
    participant T as TCP kernel
    participant A as Ứng dụng
    participant Q as Queue / worker
    P->>T: Gửi dữ liệu TCP
    T->>A: Socket readable
    A->>Q: Đưa công việc vào queue
    Note over Q: Worker xử lý chậm, queue đạt ngưỡng cao
    Q-->>A: Queue đầy, yêu cầu pause
    Note over A: Ứng dụng tạm dừng đọc socket
    Note over T: Receive buffer tăng dần
    T-->>P: ACK với Receive Window giảm dần hoặc bằng 0
    Note over P: Peer giảm hoặc tạm dừng gửi dữ liệu mới
~~~

Việc giảm Receive Window không nhất thiết xảy ra ngay khi ứng dụng ngừng đọc. Kernel vẫn có thể còn chỗ trống trong receive buffer và có thể tiếp tục nhận dữ liệu đã được cho phép trước đó. Backpressure truyền ngược qua các lớp theo thời gian, khi các buffer phía trước dần đầy.

## 3. Hàng đợi ứng dụng không giới hạn làm mất backpressure

Hãy xét hai cách xử lý cùng một luồng dữ liệu:

| Thiết kế | Hành vi | Hệ quả |
|---|---|---|
| Đọc socket rồi thêm vào queue không giới hạn | Ứng dụng tiếp tục rút dữ liệu khỏi kernel dù worker xử lý chậm | Receive Window có thể vẫn lớn; queue và bộ nhớ ứng dụng tăng dần. |
| Queue có giới hạn và dừng đọc khi đầy | Ứng dụng ngừng lấy thêm byte khỏi socket cho đến khi worker xử lý bớt | Áp lực lan về receive buffer, rồi đến TCP peer qua Receive Window. |

Ví dụ, ứng dụng nhận 20 MB/s nhưng worker chỉ xử lý được 8 MB/s. Nếu ứng dụng đọc liên tục và queue không giới hạn, backlog tăng xấp xỉ 12 MB mỗi giây. Sau một phút, lượng dữ liệu chờ có thể tăng khoảng 720 MB, chưa tính overhead của object, metadata và bản sao bộ nhớ.

Nếu queue có giới hạn, ứng dụng có thể dừng đọc khi đạt ngưỡng. Peer sẽ dần nhận thấy cửa sổ nhận nhỏ lại và bị điều tiết. Điều này không làm worker xử lý nhanh hơn; nó giữ backlog trong giới hạn và chuyển việc chờ về phía nguồn tạo dữ liệu.

Hàng đợi giới hạn cần áp dụng ở mọi lớp trung gian. Nếu socket reader chuyển dữ liệu sang một queue có giới hạn nhưng framework lại sao chép toàn bộ dữ liệu vào một buffer nội bộ không giới hạn, backpressure vẫn bị đứt đoạn.

## 4. High watermark và low watermark

Một cách phổ biến để điều khiển queue là dùng hai ngưỡng:

- **High watermark:** khi lượng dữ liệu hoặc số công việc chờ đạt ngưỡng này, tạm dừng đọc socket hoặc tạm ngừng nhận thêm công việc.
- **Low watermark:** khi backlog giảm xuống dưới ngưỡng này, cho phép đọc socket trở lại.

Hai ngưỡng tách biệt giúp tránh trạng thái bật/tắt liên tục khi queue dao động quanh một giá trị duy nhất.

~~~mermaid
flowchart TD
    A[Đang đọc socket] --> B{Queue đạt high watermark?}
    B -->|Chưa| A
    B -->|Rồi| C[Pause đọc socket]
    C --> D[Worker xử lý backlog]
    D --> E{Queue đã xuống dưới low watermark?}
    E -->|Chưa| D
    E -->|Rồi| F[Resume đọc socket]
    F --> A
~~~

Ví dụ, queue có giới hạn 1000 công việc, high watermark là 800 và low watermark là 400. Khi queue chạm 800, reader tạm dừng. Worker tiếp tục xử lý; khi queue giảm xuống 400, reader được phép tiếp tục. Các giá trị chỉ mang tính minh họa, cần chọn theo kích thước công việc, thời gian xử lý và ngân sách bộ nhớ.

Watermark có thể tính theo số item, số byte hoặc cả hai. Nếu mỗi item có kích thước rất khác nhau, chỉ giới hạn số item không đủ để bảo vệ bộ nhớ. Một queue 1000 item nhỏ có thể nhẹ, nhưng 1000 item chứa tệp lớn có thể vượt xa ngân sách.

## 5. Ví dụ với queue có giới hạn

Đoạn Python sau minh họa một reader bất đồng bộ dùng `asyncio.Queue` có giới hạn. Khi queue đầy, `await queue.put()` chờ worker lấy bớt công việc; trong thời gian đó coroutine không tiếp tục đọc socket.

~~~python
import asyncio

async def receive_loop(reader, work_queue):
    while True:
        chunk = await reader.read(16 * 1024)
        if not chunk:
            break  # EOF: peer đã kết thúc chiều gửi

        # Khi queue đầy, chờ worker xử lý bớt trước khi đọc tiếp.
        await work_queue.put(chunk)

async def process_loop(work_queue):
    while True:
        chunk = await work_queue.get()
        try:
            await process_chunk(chunk)
        finally:
            work_queue.task_done()

async def main(reader):
    # Giới hạn backlog ở 64 chunk; kích thước mỗi chunk tối đa 16 KiB.
    work_queue = asyncio.Queue(maxsize=64)
    worker = asyncio.create_task(process_loop(work_queue))
    try:
        await receive_loop(reader, work_queue)
        await work_queue.join()
    finally:
        worker.cancel()
        await asyncio.gather(worker, return_exceptions=True)
~~~

Đây là ví dụ về cơ chế queue, không phải một máy chủ hoàn chỉnh: ứng dụng cần triển khai `process_chunk`, quản lý vòng đời worker, hủy tác vụ, lỗi và đóng kết nối. Worker được chạy đồng thời với reader; `await work_queue.put()` tạo điểm chờ khi queue đầy. Trong hệ thống production, cần xác định rõ cách xử lý lỗi worker để reader không chờ mãi khi consumer đã dừng.

`reader.read(16 * 1024)` trả về một phần luồng byte, tối đa theo giới hạn yêu cầu. TCP không giữ ranh giới thông điệp ứng dụng; một lần đọc có thể nhận ít hơn số byte yêu cầu, có thể chứa một phần thông điệp hoặc nhiều thông điệp. Ứng dụng cần parser/framing riêng, chẳng hạn length-prefix hoặc delimiter, trước khi coi dữ liệu là một công việc hoàn chỉnh.

## 6. Pause và resume đọc socket

Tùy API, ứng dụng có thể tạo backpressure bằng cách không gọi `read`/`recv` thêm, tạm dừng callback nhận dữ liệu hoặc yêu cầu transport ngừng đọc từ socket.

Các mô hình thường gặp:

| Mô hình I/O | Cách áp dụng backpressure |
|---|---|
| Blocking socket | Không gọi `recv()` cho đến khi ứng dụng sẵn sàng tiếp nhận thêm. |
| Non-blocking socket với `select`/`poll`/`epoll` | Tạm bỏ đăng ký sự kiện readable khi backlog đạt ngưỡng; đăng ký lại khi backlog giảm. |
| Event loop / async transport | Dùng API pause/resume reading hoặc cơ chế stream/queue có giới hạn. |
| Reactive stream | Dùng demand hoặc tín hiệu request để downstream yêu cầu số lượng phần tử tiếp theo. |

Không phải mọi framework đều dừng đọc từ kernel khi queue ứng dụng đầy. Một số framework có buffer nội bộ và watermark riêng; cần hiểu rõ điểm pause/resume áp dụng ở đâu. Backpressure chỉ có hiệu quả khi mọi buffer giữa socket và worker đều có giới hạn hoặc có chính sách xử lý tải vượt mức.

## 7. Backpressure ở chiều gửi

Backpressure cũng xuất hiện khi ứng dụng gửi dữ liệu. Khi ứng dụng gọi `send()` hoặc `write()`, dữ liệu thường được đưa vào send buffer của kernel trước khi được truyền đi. Nếu mạng chậm hoặc peer quảng bá Receive Window nhỏ, send buffer có thể đầy.

Với socket blocking, thao tác gửi có thể chờ khi không còn chỗ phù hợp trong buffer. Với socket non-blocking, thao tác gửi có thể chỉ nhận một phần dữ liệu hoặc trả về lỗi tạm thời như `EAGAIN`/`EWOULDBLOCK` trên hệ thống POSIX. Ứng dụng phải giữ phần dữ liệu chưa gửi và chờ socket writable trước khi tiếp tục.

Trong API stream bất đồng bộ, thao tác như `drain()` thường chờ cho đến khi buffer ghi của transport giảm xuống dưới ngưỡng cho phép. Nó là tín hiệu để ứng dụng không tiếp tục đẩy dữ liệu vào bộ đệm nội bộ vô hạn.

Ví dụ Python asyncio:

~~~python
async def send_response(writer, payload):
    writer.write(payload)
    # Chờ buffer ghi được điều tiết trước khi tiếp tục tạo thêm dữ liệu.
    await writer.drain()
~~~

`drain()` không phải ACK từ peer và không chứng minh ứng dụng ở đầu kia đã xử lý payload. Nó chỉ điều phối buffer ghi ở phía cục bộ theo API transport. TCP ACK xác nhận dữ liệu đã được TCP phía nhận tiếp nhận theo luồng byte; điều đó cũng không đồng nghĩa logic nghiệp vụ của ứng dụng từ xa đã hoàn tất.

## 8. Backpressure và ba loại giới hạn

Khi điều tra một kết nối chậm, cần phân biệt ba giới hạn có thể cùng xuất hiện:

| Cơ chế | Thành phần điều khiển | Mục đích | Dấu hiệu thường thấy |
|---|---|---|---|
| Backpressure ứng dụng | Queue, worker, parser, stream framework | Giữ backlog và bộ nhớ ứng dụng trong giới hạn | Queue depth tăng, worker chậm, reader bị pause. |
| TCP flow control (`rwnd`) | TCP receiver quảng bá Window | Bảo vệ receive buffer của endpoint | Window nhỏ hoặc Zero Window, zero-window probe. |
| TCP congestion control (`cwnd`) | TCP sender điều chỉnh lượng dữ liệu đang bay | Hạn chế tải đưa vào mạng khi có dấu hiệu tắc nghẽn | Tốc độ truyền thay đổi theo loss, ECN, RTT và thuật toán TCP. |

Ba cơ chế có thể tạo thành một chuỗi. Worker chậm khiến queue đầy; ứng dụng dừng đọc; receive buffer đầy; TCP quảng bá `rwnd` nhỏ; peer bị điều tiết. Cùng lúc đó, `cwnd` vẫn có thể giới hạn tốc độ do tình trạng mạng. Không thể kết luận chỉ từ một giá trị Window hoặc một chỉ số queue.

## 9. Thiết kế chính sách khi quá tải

Backpressure điều tiết tốc độ nhưng không giải quyết mọi tình huống. Nếu nguồn gửi liên tục và ứng dụng không thể xử lý đủ nhanh trong thời gian dài, hệ thống cần một chính sách quá tải rõ ràng.

- **Chờ và điều tiết:** giữ kết nối mở, tạm dừng đọc hoặc giảm demand khi công việc chỉ chậm tạm thời.
- **Giới hạn thời gian:** nếu chờ quá lâu, hủy công việc hoặc đóng kết nối theo chính sách timeout của ứng dụng.
- **Từ chối sớm:** trả lỗi hoặc mã trạng thái quá tải nếu giao thức ứng dụng hỗ trợ.
- **Giảm tải có chủ đích:** bỏ dữ liệu best-effort hoặc giảm độ phân giải/tần suất khi ứng dụng cho phép.
- **Hàng đợi bền vững:** đưa công việc vào broker hoặc storage có giới hạn và chính sách retention khi cần tách thời gian nhận khỏi thời gian xử lý.

Không nên dùng queue không giới hạn như một cách “hấp thụ” tải đột biến. Nếu tốc độ đến trung bình vẫn cao hơn tốc độ xử lý, backlog chỉ bị trì hoãn cho đến khi cạn bộ nhớ hoặc vượt quá thời hạn nghiệp vụ.

Với giao thức request/response, cần thiết kế để server vẫn có thể đọc hoặc xử lý dữ liệu cần thiết để hoàn tất phản hồi. Nếu cả hai đầu đều ngừng đọc trong khi đang chờ bên kia gửi thêm dữ liệu, ứng dụng có thể tạo deadlock ở tầng giao thức dù TCP vẫn hoạt động. Cần xác định rõ thứ tự trao đổi, giới hạn kích thước và quy tắc half-close.

## 10. Chẩn đoán backpressure trong thực tế

Khi người dùng báo ứng dụng chậm hoặc kết nối bị treo, hãy thu thập chỉ số ở cả tầng ứng dụng và tầng TCP.

### Chỉ số ứng dụng

- Queue depth và số byte đang chờ xử lý.
- Tuổi của item cũ nhất trong queue (queue wait time).
- Tốc độ dữ liệu đến so với tốc độ worker hoàn tất.
- Thời gian xử lý mỗi item và số worker đang hoạt động.
- Số lần pause/resume reader, thời gian reader bị pause.
- Số lần từ chối, timeout, hủy hoặc drop công việc.

### Chỉ số socket và packet capture

- Receive Window theo thời gian ở chiều từ receiver đến sender.
- Zero Window, window update và zero-window probe.
- Retransmission, duplicate ACK và RTT.
- Dung lượng receive/send queue và trạng thái socket trên hệ điều hành.
- Thời điểm ứng dụng dừng đọc so với thời điểm Receive Window bắt đầu giảm.

Trên Linux, một số lệnh hữu ích:

~~~bash
ss -tin
ss -tanm
~~~

`ss -tin` hiển thị thông tin TCP nội bộ; `ss -tanm` bổ sung thông tin bộ nhớ socket trên các phiên bản iproute2 hỗ trợ. Trường và mức chi tiết phụ thuộc kernel, quyền truy cập và phiên bản công cụ.

Trong Wireshark, các display filter sau giúp bắt đầu:

| Filter | Mục đích |
|---|---|
| `tcp.analysis.zero_window` | Tìm thông báo Zero Window. |
| `tcp.analysis.zero_window_probe` | Tìm probe khi cửa sổ nhận bằng 0. |
| `tcp.analysis.window_update` | Tìm các cập nhật cửa sổ nhận. |
| `tcp.window_size_value == 0` | Tìm segment có trường Window bằng 0. |
| `tcp.analysis.retransmission` | Tìm retransmission được Wireshark nhận diện. |
| `tcp.stream == 0` | Giới hạn phân tích vào một TCP stream. |

Quy trình khoanh vùng:

1. Xác định chiều dữ liệu bị chậm và endpoint đang nhận dữ liệu đó.
2. Kiểm tra queue depth, worker latency và thời gian reader bị pause ở ứng dụng nhận.
3. Kiểm tra ứng dụng có tiếp tục đọc socket trong lúc queue tăng hay không.
4. Quan sát Receive Window từ endpoint nhận gửi về peer. Nếu Window giảm sau khi reader dừng, đó là dấu hiệu backpressure đã lan đến TCP.
5. Nếu Window vẫn lớn trong khi queue ứng dụng tăng, tìm queue hoặc buffer trung gian không có giới hạn.
6. Nếu Window nhỏ nhưng queue ứng dụng không tăng, kiểm tra receive buffer, cấu hình socket và các luồng dữ liệu khác cùng chia sẻ tài nguyên.
7. So sánh với RTT, retransmission và congestion signals để loại trừ tắc nghẽn mạng.

Một packet capture ở một điểm không cho biết chính xác worker đang xử lý gì. Hãy ghép timeline packet với metrics và log ứng dụng để xác định nơi backlog bắt đầu.

## 11. Những nhầm lẫn thường gặp

- **“TCP tự biết ứng dụng xử lý dữ liệu chậm.”** TCP chỉ quan sát việc dữ liệu được lấy khỏi receive buffer; ứng dụng cần tạo backpressure bằng cách giới hạn queue và điều tiết việc đọc.
- **“Queue có giới hạn là đủ.”** Nếu framework tiếp tục đọc socket vào buffer nội bộ không giới hạn, áp lực vẫn không truyền ngược đến TCP peer.
- **“Dừng đọc socket làm peer dừng ngay lập tức.”** Kernel có thể còn receive-buffer space và peer có thể đã có dữ liệu đang bay; cửa sổ giảm dần khi buffer được sử dụng.
- **“Zero Window có nghĩa kết nối đã chết.”** Nó báo receiver tạm thời không có chỗ nhận dữ liệu mới; persist probe giúp kiểm tra khi cửa sổ mở lại.
- **“TCP ACK nghĩa là ứng dụng từ xa đã xử lý dữ liệu.”** ACK là xác nhận ở tầng TCP, không phải xác nhận nghiệp vụ.
- **“`write()` hoặc `send()` thành công nghĩa là peer đã nhận dữ liệu.”** Thường chỉ có nghĩa dữ liệu đã được chấp nhận một phần hoặc toàn bộ vào buffer cục bộ; cần xử lý partial write và theo dõi trạng thái truyền.
- **“Backpressure và congestion control là một.”** Backpressure bắt đầu từ khả năng tiếp nhận của downstream; congestion control phản ứng với tình trạng tải trên đường mạng.

## Ghi nhớ

Backpressure hiệu quả nối tốc độ xử lý của ứng dụng với việc đọc và ghi socket. Khi worker chậm, queue phải có giới hạn; khi queue đạt high watermark, ứng dụng tạm dừng đọc và chỉ resume khi backlog xuống low watermark. Nếu ứng dụng thực sự ngừng rút dữ liệu khỏi socket, receive buffer sẽ tăng và TCP có thể quảng bá Receive Window nhỏ hoặc bằng 0 để điều tiết peer. Ở chiều gửi, ứng dụng cần tôn trọng partial write và buffer drain. Hãy theo dõi đồng thời queue depth, worker latency, socket buffer, rwnd và cwnd để tìm đúng điểm nghẽn.
