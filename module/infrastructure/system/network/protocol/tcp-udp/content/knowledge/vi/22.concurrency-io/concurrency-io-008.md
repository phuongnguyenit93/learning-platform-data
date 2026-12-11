# An toàn dữ liệu khi nhiều tác vụ dùng cùng socket

Một socket có thể được nhiều thread, task hoặc callback cùng tham chiếu, nhưng điều đó không có nghĩa mọi cách truy cập đồng thời đều an toàn ở cấp ứng dụng. Kernel quản lý hàng đợi gửi và nhận của socket; ứng dụng vẫn phải quản lý thứ tự message, quyền sở hữu buffer, trạng thái kết nối và thời điểm đóng socket.

Với TCP, nhiều tác vụ cùng đọc một stream có thể chia nhau byte theo cách khó dự đoán; nhiều tác vụ cùng ghi có thể làm dữ liệu ứng dụng xen kẽ nếu không có cơ chế tuần tự hóa. Với UDP, mỗi lần gửi tạo một datagram riêng, nhưng nhiều reader vẫn cạnh tranh lấy datagram từ cùng hàng đợi và thứ tự xử lý của các worker có thể khác thứ tự nhận. Cách thiết kế dễ kiểm soát thường là một nơi sở hữu I/O cho mỗi socket, sau đó chuyển message qua queue có giới hạn đến các worker xử lý.

Sau bài học, bạn có thể:

- Phân biệt an toàn của lời gọi socket ở kernel với an toàn của giao thức ứng dụng.
- Giải thích rủi ro khi nhiều tác vụ cùng gọi `recv()` hoặc `send()` trên một TCP socket.
- So sánh cách nhiều reader/writer tác động đến TCP stream và UDP datagram.
- Dùng mutex, queue, actor hoặc event loop để tuần tự hóa quyền truy cập socket.
- Quản lý buffer và vòng đời socket khi có tác vụ đồng thời.
- Thiết kế backpressure, timeout, cancellation và correlation ID cho ứng dụng mạng.
- Chẩn đoán race condition và lỗi thứ tự bằng log, packet capture và công cụ hệ điều hành.

## 1. Socket có thể được chia sẻ, nhưng dữ liệu ứng dụng cần quy tắc sở hữu

### 1.1. Kernel quản lý socket; ứng dụng quản lý ý nghĩa message

Socket là endpoint giao tiếp được hệ điều hành quản lý. Nhiều thread có thể giữ tham chiếu đến cùng socket handle hoặc file descriptor. Kernel điều phối các thao tác gửi và nhận theo quy tắc của hệ điều hành và giao thức.

Tuy nhiên, kernel không biết cấu trúc message của ứng dụng. Nó không biết một frame bắt đầu ở đâu, một request thuộc task nào, hay hai đoạn dữ liệu có được phép ghép với nhau hay không. Những quy tắc đó thuộc tầng ứng dụng.

Ví dụ, một server gửi hai response trên cùng TCP connection:

```text
Task A muốn gửi: [HEADER A][BODY A]
Task B muốn gửi: [HEADER B][BODY B]
```

Nếu hai task ghi độc lập mà không phối hợp, byte stream có thể chứa dữ liệu xen kẽ theo lịch chạy và các lần ghi thực tế. Client có thể không còn parse được frame như dự kiến.

### 1.2. Ba lớp an toàn cần phân biệt

| Lớp | Câu hỏi cần trả lời | Ví dụ biện pháp |
|---|---|---|
| Socket/API | Các lời gọi đồng thời có được hệ điều hành hỗ trợ và xử lý thế nào? | Tuân thủ tài liệu API, tránh race với `close()`, xử lý lỗi và cancellation. |
| Byte/message | Dữ liệu có giữ đúng ranh giới và thứ tự mà giao thức yêu cầu không? | Một reader, một writer hoặc mutex bao quanh toàn bộ frame. |
| Trạng thái ứng dụng | Response có được giao đúng request và buffer có còn hợp lệ không? | Correlation ID, queue, immutable message và quyền sở hữu buffer rõ ràng. |

Một thao tác có thể hợp lệ ở lớp socket nhưng vẫn sai ở lớp message. Ví dụ, hai lần `send()` đều thành công nhưng dữ liệu của hai frame TCP bị xen kẽ theo cách parser không chấp nhận.

## 2. Nhiều reader trên một TCP socket

### 2.1. TCP cung cấp một luồng byte chung

TCP là byte stream có thứ tự. Mọi byte được nhận trên một connection thuộc cùng một luồng. Nếu hai thread cùng gọi `recv()` trên cùng socket, mỗi lời gọi có thể lấy một phần dữ liệu đang chờ. Một thread có thể lấy phần đầu của frame, thread kia lấy phần còn lại.

Ví dụ server nhận một frame:

```text
Frame: [4-byte length][payload]

Thread A: recv(4)       -> lấy 2 byte đầu header
Thread B: recv(4096)    -> lấy 2 byte còn lại và một phần payload
Thread A: recv(...)     -> lấy phần payload tiếp theo
```

Đây là cách phân phối byte theo thời điểm các lời gọi được phục vụ; TCP không hiểu rằng header và payload phải thuộc cùng một parser. Nếu mỗi thread tự duy trì parser riêng, trạng thái frame có thể bị chia cắt và hỏng.

### 2.2. Dùng một reader cho mỗi connection

Thiết kế phổ biến là chỉ một thread hoặc một event loop đọc từ mỗi TCP socket. Reader đó:

1. Nhận byte vào một input buffer chung do nó sở hữu.
2. Phân tích framing để tìm các message hoàn chỉnh.
3. Tạo đối tượng message độc lập hoặc bản sao dữ liệu cần thiết.
4. Đưa message vào queue cho worker xử lý.

Nhờ đó, parser nhìn thấy byte theo một thứ tự duy nhất. Worker không trực tiếp cạnh tranh gọi `recv()` trên socket.

### 2.3. Worker xử lý song song vẫn có thể hoàn tất sai thứ tự

Một reader duy nhất giữ thứ tự nhận và phân tách frame, nhưng nếu nó đưa message cho nhiều worker thì thời điểm hoàn tất xử lý có thể khác thứ tự.

Ví dụ:

```text
Reader nhận: Message 1 -> Message 2 -> Message 3
Worker A xử lý Message 1 (mất 80 ms)
Worker B xử lý Message 2 (mất 10 ms)
Worker C xử lý Message 3 (mất 20 ms)

Thứ tự hoàn tất: Message 2 -> Message 3 -> Message 1
```

Nếu nghiệp vụ yêu cầu xử lý theo thứ tự, cần một worker tuần tự, partition theo khóa, hoặc cơ chế sequence/reorder ở tầng ứng dụng. Thứ tự byte của TCP không tự bảo đảm thứ tự hoàn tất của các tác vụ sau khi ứng dụng phân phối message.

## 3. Nhiều writer trên một TCP socket

### 3.1. TCP không giữ ranh giới của `send()`

TCP chuyển byte stream; một lần `send()` không tương đương một message. Một lời gọi có thể chấp nhận ít byte hơn buffer, và các lần ghi của nhiều task không có ranh giới frame được TCP bảo toàn.

Giả sử hai task gửi đồng thời:

```text
Task A: send(header_A + body_A)
Task B: send(header_B + body_B)
```

Nếu ứng dụng không tuần tự hóa toàn bộ frame, byte được đưa vào stream có thể xen kẽ theo thứ tự thực tế của các lần ghi. Kết quả có thể làm header chỉ tới nhầm payload hoặc khiến parser mất đồng bộ.

### 3.2. Khóa phải bao quanh toàn bộ frame

Nếu dùng nhiều writer, mutex cần bảo vệ cả chuỗi gửi của một frame, không chỉ một lần gọi `send()`:

```python
import threading

send_lock = threading.Lock()

def send_frame(sock, frame):
    with send_lock:
        sock.sendall(frame)
```

Mỗi task gọi `send_frame()` với frame hoàn chỉnh. Khóa giữ cho hai lần `sendall()` của các task không chạy xen kẽ ở cấp ứng dụng.

Nếu tự viết vòng lặp `send()` để xử lý partial write, toàn bộ vòng lặp phải nằm trong cùng vùng khóa. Nếu nhả khóa sau mỗi partial write, task khác có thể chèn byte vào giữa frame.

### 3.3. Một writer và queue thường dễ quản lý hơn

Một cách thiết kế khác là mỗi connection có một output queue và một writer duy nhất:

```text
Task A ---- message A ----+
Task B ---- message B ----+--> bounded output queue --> socket writer --> TCP
Task C ---- message C ----+
```

Writer lấy từng message, mã hóa framing rồi gửi hết message trước khi lấy message kế tiếp. Cách này tập trung việc xử lý partial write, thứ tự, timeout và lỗi vào một nơi.

Queue nên có giới hạn. Nếu producer tạo dữ liệu nhanh hơn writer có thể gửi, queue không giới hạn sẽ làm bộ nhớ tăng liên tục. Khi queue đầy, ứng dụng cần chính sách rõ ràng: chờ, từ chối message, drop loại dữ liệu có thể bỏ, hoặc áp dụng backpressure đến producer.

### 3.4. Không retry toàn bộ frame sau lỗi không rõ tiến độ

Nếu `sendall()` hoặc vòng lặp gửi gặp lỗi sau khi một phần byte đã được kernel chấp nhận, ứng dụng có thể không biết peer đã nhận bao nhiêu byte. Gửi lại toàn bộ frame trên cùng stream có thể tạo dữ liệu trùng hoặc làm parser mất đồng bộ.

Khi một connection TCP gặp lỗi gửi không thể phục hồi, thông thường cần coi connection đó là lỗi và thiết lập lại theo quy trình ứng dụng. Nếu nghiệp vụ cần retry request, hãy dùng message ID/correlation ID và quy tắc idempotency ở tầng ứng dụng; không suy luận rằng lỗi `send()` nghĩa là peer chắc chắn chưa nhận gì.

## 4. Nhiều reader trên một UDP socket

### 4.1. Mỗi datagram được giao cho một lần nhận

Khác TCP, UDP giữ ranh giới datagram. Nếu nhiều thread cùng gọi `recvfrom()` trên một socket, mỗi datagram được lấy bởi một thao tác nhận. Các thread cạnh tranh trên cùng hàng đợi; một datagram không được chia thành các phần cho nhiều reader như byte stream TCP.

Tuy vậy, ứng dụng không nên dựa vào một thứ tự phân phối worker cụ thể. Thread nào nhận datagram nào phụ thuộc lịch chạy và cách hệ điều hành đánh thức các waiter. Nếu cần thứ tự xử lý theo nguồn hoặc theo message ID, cần điều phối ở tầng ứng dụng.

### 4.2. Một reader và nhiều worker

Một reader UDP duy nhất có thể:

1. Gọi `recvmsg()` hoặc `recvfrom()` để nhận một datagram.
2. Kiểm tra truncation, kích thước và địa chỉ peer.
3. Xác thực header và lấy khóa phân vùng như client ID hoặc flow ID.
4. Đưa datagram vào queue có giới hạn tương ứng.

Worker xử lý các datagram từ queue. Nếu cần giữ thứ tự theo client, đưa mọi datagram cùng client ID vào cùng một hàng đợi tuần tự. Các client khác nhau vẫn có thể được xử lý song song.

### 4.3. Nhiều reader có thể hữu ích khi tải cao

Một số hệ thống dùng nhiều worker đọc UDP để tận dụng nhiều CPU hoặc cơ chế như `SO_REUSEPORT` trên nền tảng hỗ trợ. Đây là thiết kế có chủ đích, cần hiểu cách hệ điều hành phân phối datagram và cách duy trì trạng thái theo flow.

Không nên chỉ tạo nhiều thread cùng đọc một socket rồi giả định tải sẽ được chia đều hoặc thứ tự được giữ. Hãy đo throughput, queue drops, CPU, độ trễ và phân bố datagram theo worker trên hệ điều hành triển khai.

## 5. Nhiều writer trên một UDP socket

### 5.1. Mỗi lần gửi là một datagram riêng

Với UDP, một lần gửi thành công thường gửi một datagram như một đơn vị. Nếu hai task gọi `sendto()` đồng thời, datagram của từng lần gửi vẫn giữ ranh giới riêng; dữ liệu của hai lần gửi không được ghép thành một datagram chung ở tầng UDP.

Tuy nhiên, thứ tự datagram đến peer không được bảo đảm. Lịch chạy, đường truyền, định tuyến và hàng đợi có thể khiến datagram đến theo thứ tự khác thứ tự task tạo chúng. UDP cũng không bảo đảm datagram sẽ đến nơi.

### 5.2. Dữ liệu ứng dụng vẫn cần correlation

Nếu nhiều task gửi datagram đến cùng peer, receiver cần biết datagram thuộc message hoặc request nào. Có thể đưa vào payload các trường:

- Message ID hoặc request ID.
- Client/session ID nếu giao thức có phiên logic.
- Sequence number của ứng dụng nếu cần phát hiện mất hoặc đảo thứ tự.
- Timestamp hoặc deadline nếu message có thời hạn.
- Phiên bản và độ dài header để parse tương thích.

UDP không cung cấp ACK, sequence number hay retransmission ở tầng transport. Nếu ứng dụng cần các chức năng đó, nó phải thiết kế chúng hoặc dùng giao thức phù hợp hơn.

### 5.3. Tránh chia một message UDP thành nhiều lần gửi ngoài ý muốn

Nếu một message ứng dụng phải là một datagram duy nhất, hãy mã hóa toàn bộ message vào một buffer rồi gọi một lần `sendto()`/`send()`. Không chia header và body thành hai lần gửi với kỳ vọng receiver sẽ tự ghép chúng; hai lần gửi tạo hai datagram độc lập.

Nếu message lớn cần chia thành nhiều datagram, hãy thiết kế chunk ID, thứ tự chunk, tổng độ dài và chính sách timeout/ghép lại. Mỗi chunk phải tự mô tả đủ để receiver xác định nó thuộc message nào.

## 6. Đồng bộ buffer và quyền sở hữu dữ liệu

### 6.1. Không sửa buffer khi I/O còn sử dụng nó

Trong một số API bất đồng bộ, ứng dụng đưa buffer vào thao tác gửi và callback hoàn tất sau đó. Buffer phải còn tồn tại và không bị sửa cho đến khi API xác nhận thao tác đã hoàn tất hoặc đã sao chép dữ liệu theo hợp đồng của API.

Ví dụ lỗi:

```text
Task A: submit async send(buffer_A)
Task B: reuse buffer_A for a new message before completion
Kernel/runtime: still reading bytes from buffer_A
```

Peer có thể nhận dữ liệu bị thay đổi giữa chừng hoặc runtime có hành vi không xác định theo API. Giải pháp là cấp buffer riêng cho từng thao tác, chuyển quyền sở hữu buffer đến callback hoàn tất, hoặc sao chép payload trước khi submit.

### 6.2. Immutable message và ownership transfer

Một mô hình dễ hiểu là sau khi tạo message, producer không sửa nội dung nữa. Producer chuyển quyền sở hữu message vào queue; consumer lấy message và giải phóng sau khi xử lý/gửi xong.

```text
Producer tạo immutable message
          |
          v
bounded queue (queue sở hữu message)
          |
          v
socket writer lấy message
          |
          v
send hoàn tất -> giải phóng buffer
```

Nếu dùng buffer pool để giảm cấp phát, cần quy tắc trả buffer về pool sau khi thao tác I/O hoàn tất. Không trả buffer về pool ngay sau khi submit một thao tác bất đồng bộ.

### 6.3. Data race trong cấu trúc dữ liệu dùng chung

Ngoài socket, nhiều task có thể cùng cập nhật parser state, sequence counter, map request đang chờ hoặc thống kê. Nếu không có đồng bộ phù hợp, ứng dụng có thể gặp data race, mất cập nhật hoặc đọc trạng thái nửa chừng.

Chọn một cách rõ ràng cho từng cấu trúc:

- Một owner duy nhất cập nhật state.
- Mutex/read-write lock bảo vệ vùng truy cập chung.
- Queue truyền message giữa các owner.
- Atomic cho counter đơn giản khi ngữ nghĩa phù hợp.

Không dùng atomic thay mutex cho một cấu trúc gồm nhiều field cần cập nhật nhất quán.

## 7. Quản lý vòng đời socket và cancellation

### 7.1. Đóng socket khi tác vụ khác còn đang dùng

Nếu một thread gọi `close()` trong khi thread khác đang chờ `recv()` hoặc đang gửi, kết quả phụ thuộc API và hệ điều hành. Thao tác đang chờ có thể thức dậy với lỗi, bị hủy hoặc có hành vi khác theo mô hình handle/file descriptor. Việc tái sử dụng file descriptor sau khi đóng còn có thể tạo lỗi nghiêm trọng nếu code khác vô tình thao tác lên descriptor mới có cùng số.

Ứng dụng cần một quy trình shutdown rõ ràng:

1. Đánh dấu connection đang dừng để không nhận thêm công việc mới.
2. Ngừng producer hoặc từ chối message mới.
3. Hủy/đánh thức I/O đang chờ bằng cơ chế cancellation phù hợp với nền tảng.
4. Chờ reader/writer và callback hoàn tất hoặc thoát có kiểm soát.
5. Đóng socket đúng một lần khi không còn owner đang sử dụng.
6. Giải phóng buffer và trạng thái liên quan sau khi các thao tác bất đồng bộ đã kết thúc.

### 7.2. TCP half-close

TCP hỗ trợ đóng riêng một chiều bằng `shutdown()` (ví dụ `SHUT_WR` trên POSIX). Một đầu có thể ngừng gửi nhưng vẫn tiếp tục nhận dữ liệu. Điều này khác với đóng hoàn toàn socket.

Nếu nhiều task chia sẻ connection, cần có owner quyết định khi nào được half-close. Một task không nên tự shutdown chiều gửi chỉ vì công việc riêng của nó kết thúc nếu các task khác vẫn cần gửi response.

### 7.3. Cancellation trong async I/O

Trong event loop hoặc runtime async, cancellation của task cần phối hợp với trạng thái socket. Hủy một coroutine đang chờ đọc không nhất thiết đồng nghĩa đóng toàn bộ socket; nhưng hủy writer giữa frame có thể để lại frame chưa hoàn chỉnh trong TCP stream nếu connection tiếp tục dùng.

Một lựa chọn an toàn là writer sở hữu toàn bộ quá trình ghi frame và chỉ nhận yêu cầu hủy ở ranh giới message. Nếu lỗi khiến không thể biết frame đã gửi đến đâu, đánh dấu connection lỗi và không tiếp tục gửi frame mới trên stream đó.

## 8. Các mô hình tổ chức I/O

### 8.1. Một reader và một writer cho mỗi TCP connection

Đây là mô hình đơn giản, dễ kiểm tra:

```text
                +--------------------+
Network <-----> | TCP socket          |
                +---------+----------+
                          |
                 +--------+--------+
                 |                 |
             reader             writer
                 |                 ^
                 v                 |
          input/parser       output queue
                 |                 ^
                 v                 |
             worker tasks ----------+
```

Reader duy nhất giữ parser state và tạo message hoàn chỉnh. Worker xử lý nghiệp vụ. Writer duy nhất tuần tự hóa frame, quản lý partial write và gửi. Mô hình này giảm nhu cầu khóa trực tiếp quanh socket.

### 8.2. Actor sở hữu socket

Có thể xem mỗi connection là một actor hoặc một đối tượng có mailbox. Các task gửi command vào mailbox; actor duy nhất đọc, ghi và cập nhật state socket.

Ưu điểm:

- Một nơi quản lý vòng đời socket.
- Không có nhiều parser cùng đọc một stream.
- Thứ tự command có thể được kiểm soát trong mailbox.
- Timeout, retry, close và telemetry có một điểm thực thi.

Nhược điểm là actor cần xử lý backpressure và tránh để một message xử lý lâu chặn toàn bộ connection. Tác vụ nặng nên chuyển sang worker rồi gửi kết quả về actor.

### 8.3. Event loop và non-blocking I/O

Một event loop có thể quản lý nhiều socket trên một thread bằng readiness notification hoặc completion mechanism. Mỗi socket vẫn nên có trạng thái rõ ràng: input buffer, output queue, parser state và trạng thái đóng.

Event loop tránh việc nhiều thread cạnh tranh đọc/ghi cùng socket, nhưng không tự làm logic ứng dụng an toàn nếu callback chia sẻ state hoặc buffer mà không có ownership rõ ràng. Một callback không nên giữ event loop quá lâu; xử lý CPU-bound cần được đưa sang worker.

### 8.4. Khi nào cần nhiều reader hoặc writer?

Có thể dùng nhiều reader/writer khi nền tảng và giao thức hỗ trợ, workload đã được đo đạc và ứng dụng có quy tắc phân phối rõ ràng. Ví dụ, UDP server dùng `SO_REUSEPORT` với nhiều socket nhận độc lập hoặc một kiến trúc worker theo flow.

Đối với một TCP stream đơn lẻ, nhiều reader thường làm parser và thứ tự byte phức tạp hơn. Nhiều writer cần một cơ chế serialize frame. Trước khi tăng số tác vụ I/O, hãy xác định nút thắt là CPU xử lý message, tốc độ mạng, lock contention hay socket I/O.

## 9. Backpressure và giới hạn queue

### 9.1. Queue không giới hạn gây tăng bộ nhớ

Nếu reader nhận dữ liệu nhanh hơn worker xử lý, queue input sẽ tăng. Nếu producer tạo message nhanh hơn writer gửi, queue output sẽ tăng. Queue không giới hạn có thể làm bộ nhớ tăng đến khi tiến trình bị ảnh hưởng.

Queue có giới hạn giúp hệ thống biểu lộ áp lực:

- Producer chờ đến khi có chỗ trống.
- Producer nhận lỗi `queue full` và quyết định thử lại hoặc từ chối.
- Message có thể drop nếu là dữ liệu cập nhật mới thay thế được dữ liệu cũ.
- Connection có thể bị đóng nếu peer vượt giới hạn giao thức hoặc gửi dữ liệu quá nhanh.

Chọn chính sách theo ý nghĩa dữ liệu. Không nên drop tùy tiện các message giao dịch cần độ tin cậy.

### 9.2. Tách backpressure ứng dụng khỏi flow control TCP

TCP flow control dùng receive window để bảo vệ buffer của receiver; congestion control giới hạn tải trên mạng. Queue nội bộ của ứng dụng là một tầng khác.

Nếu ứng dụng nhận TCP nhanh nhưng worker xử lý chậm, kernel receive buffer có thể được giải phóng nhanh vì reader vẫn đọc đều, trong khi queue ứng dụng tăng. TCP có thể không quảng bá Zero Window vì socket reader vẫn tiêu thụ dữ liệu. Vì vậy, cần giới hạn queue và truyền backpressure đến reader/producer khi phù hợp.

Với UDP, không có receive window hoặc retransmission tích hợp. Nếu queue ứng dụng đầy hoặc kernel queue overflow, datagram có thể bị drop; ứng dụng phải đo và quyết định chính sách xử lý.

## 10. Request/response đồng thời trên một connection

### 10.1. Correlation ID

Một TCP connection có thể mang nhiều request đang chờ nếu giao thức ứng dụng hỗ trợ multiplexing. Mỗi request cần ID riêng để response được ghép với đúng caller.

Ví dụ header ứng dụng:

```text
+------------+------------+--------------+----------------+
| Length (4) | Request ID | Message type | Payload        |
+------------+------------+--------------+----------------+
```

Reader parse frame và lấy Request ID. Một map `pending_requests` ánh xạ ID đến future/promise đang chờ. Khi response đến, reader tìm ID và hoàn tất đúng future.

### 10.2. Không dựa vào thứ tự hoàn tất

Server có thể xử lý request sau nhanh hơn request trước. Nếu giao thức cho phép response out-of-order, correlation ID giúp client ghép đúng kết quả. Nếu giao thức yêu cầu response theo thứ tự, server phải có hàng đợi phát response hoặc cơ chế tuần tự hóa phù hợp.

### 10.3. Tránh race trong pending map

Khi nhiều task thêm, xóa hoặc timeout request đồng thời, map pending cần được bảo vệ bằng mutex hoặc chỉ được quản lý bởi một event loop/actor. Khi response đến đúng lúc timeout xảy ra, cần quy tắc để chỉ một bên hoàn tất future và giải phóng trạng thái.

Một quy trình phổ biến:

1. Tạo Request ID duy nhất.
2. Đăng ký future vào pending map trước khi gửi request.
3. Đưa frame vào output queue.
4. Reader nhận response, parse ID và lấy future tương ứng.
5. Timeout/cancellation xóa entry một cách đồng bộ.
6. Response đến muộn với ID không còn trong map được xử lý theo chính sách, thường là bỏ hoặc ghi log.

## 11. Ví dụ Python: một reader, nhiều worker, một writer

Đoạn mã dưới đây minh họa cấu trúc. Nó giả định TCP frame dùng header độ dài 4 byte, socket blocking và các worker xử lý độc lập. Một chương trình production cần thêm giới hạn timeout, shutdown coordination, xử lý lỗi và giới hạn kích thước message.

```python
import queue
import socket
import struct
import threading

MAX_FRAME = 1_000_000
STOP = object()

def recv_exact(sock, size):
    chunks = []
    remaining = size
    while remaining:
        chunk = sock.recv(remaining)
        if not chunk:
            raise EOFError("peer closed during frame")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)

def reader_loop(sock, input_queue):
    while True:
        header = recv_exact(sock, 4)
        (length,) = struct.unpack("!I", header)
        if length > MAX_FRAME:
            raise ValueError("frame too large")
        payload = recv_exact(sock, length)
        input_queue.put(payload)  # bounded queue applies backpressure

def worker_loop(input_queue, output_queue):
    while True:
        message = input_queue.get()
        try:
            if message is STOP:
                return
            response = handle_message(message)
            output_queue.put(response)
        finally:
            input_queue.task_done()

def writer_loop(sock, output_queue):
    while True:
        payload = output_queue.get()
        try:
            if payload is STOP:
                return
            frame = struct.pack("!I", len(payload)) + payload
            sock.sendall(frame)
        finally:
            output_queue.task_done()

input_queue = queue.Queue(maxsize=256)
output_queue = queue.Queue(maxsize=256)
```

Trong ví dụ, chỉ `reader_loop` gọi `recv()` và chỉ `writer_loop` gọi `sendall()` trên connection. Queue có giới hạn để tránh tăng bộ nhớ vô hạn. Hàm `handle_message()` là phần nghiệp vụ cần được định nghĩa; nếu thứ tự xử lý phải được giữ, dùng một worker hoặc partition message theo khóa.

Lưu ý: khi reader gặp EOF/lỗi, hệ thống cần báo dừng cho worker và writer theo một quy trình điều phối. Không nên chỉ gửi sentinel rồi đóng socket ngay nếu vẫn còn response cần flush. Shutdown cần phối hợp giữa các queue, thread và socket owner.

## 12. Chẩn đoán race condition và lỗi thứ tự

### 12.1. Log cần có ID và thứ tự

Để điều tra, log nên chứa:

- Connection ID hoặc tuple local/remote address.
- Task/thread/worker ID.
- Message ID, request ID hoặc sequence number ứng dụng.
- Thời điểm nhận, enqueue, bắt đầu xử lý, hoàn tất và gửi response.
- Số byte đọc/ghi, offset và trạng thái partial I/O.
- Sự kiện timeout, cancellation, shutdown và socket error.
- Độ sâu queue và số message bị drop/reject.

Các trường này giúp phân biệt dữ liệu đến sai thứ tự với xử lý hoàn tất sai thứ tự.

### 12.2. Wireshark và tcpdump

Với TCP, Wireshark có thể hiển thị byte sequence, ACK, payload length, retransmission, FIN/RST và TCP stream. Một số filter hữu ích:

```text
tcp.stream eq 0
tcp.len > 0
tcp.analysis.retransmission
tcp.flags.fin == 1
tcp.flags.reset == 1
```

Với UDP:

```text
udp
udp.length > 0
```

Packet capture cho biết packet và byte xuất hiện trên điểm quan sát. Nó không hiển thị trực tiếp task nào đã gọi `recv()` hoặc `send()`, hay worker nào đã xử lý message. Hãy đối chiếu timestamp và message ID trong log ứng dụng.

### 12.3. Công cụ hệ điều hành

Linux:

```bash
ss -tin
ss -u -a -m
```

Windows:

```powershell
Get-NetTCPConnection
netstat -ano
```

Các lệnh giúp xem kết nối, trạng thái socket và một số thông tin bộ nhớ/thống kê tùy nền tảng. Chúng không thay thế log ownership và queue của ứng dụng.

### 12.4. Checklist điều tra

1. Xác định có bao nhiêu task đang đọc và ghi cùng socket.
2. Kiểm tra parser state có một owner duy nhất hay bị chia sẻ.
3. Xác minh các frame TCP được serialize trọn vẹn, kể cả khi `send()` ghi thiếu.
4. Với UDP, xác định mỗi datagram được giao cho worker nào và có yêu cầu thứ tự xử lý không.
5. Kiểm tra buffer có bị tái sử dụng trước khi I/O hoàn tất không.
6. Kiểm tra race giữa `close()`, `shutdown()`, cancellation và thao tác đang chờ.
7. Đo độ sâu queue, thời gian chờ, số drop và độ trễ xử lý.
8. Đối chiếu log message ID với packet capture để phân biệt thứ tự mạng và thứ tự xử lý.
9. Tạo tải đồng thời có kiểm soát, rồi kiểm tra tính đúng đắn trước khi tăng worker hoặc thay đổi kiến trúc.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Nhiều thread dùng một socket thì dữ liệu ứng dụng tự an toàn | Kernel quản lý I/O; ứng dụng vẫn phải bảo vệ framing, thứ tự, state và buffer. |
| Hai `recv()` trên TCP mỗi cái nhận một message | TCP là byte stream; mỗi lời gọi có thể lấy một phần tùy ý của stream. |
| Hai `send()` TCP không bao giờ xen kẽ | TCP không bảo toàn ranh giới `send()`; cần serialize toàn bộ frame ở ứng dụng. |
| Mutex quanh từng lần `send()` là đủ | Nếu frame cần nhiều lần ghi, phải giữ khóa qua toàn bộ frame hoặc dùng một writer. |
| Nhiều reader UDP chia một datagram cho nhau | Mỗi thao tác nhận lấy một datagram; các reader cạnh tranh lấy những datagram khác nhau. |
| UDP giữ thứ tự xử lý của worker | Datagram có thể được phân phối/hoàn tất xử lý theo thứ tự khác; cần sequence/correlation nếu cần. |
| Một reader bảo đảm worker hoàn tất đúng thứ tự | Worker song song có thể hoàn tất không theo thứ tự nhận. |
| Có thể sửa buffer ngay sau khi submit async send | Chỉ được tái sử dụng khi API xác nhận không còn dùng buffer. |
| Đóng socket từ bất kỳ task nào đều an toàn | Cần một owner và quy trình shutdown/cancellation rõ ràng. |
| Queue lớn vô hạn giúp tránh mất dữ liệu | Queue vô hạn có thể làm cạn bộ nhớ; dùng queue có giới hạn và backpressure. |

## 14. Tự kiểm tra

**Tình huống 1:** Hai thread cùng gọi `recv()` trên một TCP socket có thể nhận hai message hoàn chỉnh riêng biệt không?

**Gợi ý:** Không có bảo đảm đó. Mỗi lời gọi lấy một phần byte stream đang chờ; ranh giới message không được TCP giữ lại. Dùng một reader và parser chung.

**Tình huống 2:** Hai task cùng gửi frame TCP gồm header và body bằng nhiều lần `send()`. Cần khóa ở đâu?

**Gợi ý:** Giữ mutex trong toàn bộ quá trình gửi frame, bao gồm mọi partial write; hoặc đưa frame vào output queue do một writer duy nhất xử lý.

**Tình huống 3:** Hai worker nhận datagram từ cùng UDP socket. Một datagram có bị chia cho cả hai worker không?

**Gợi ý:** Không. Một thao tác nhận lấy một datagram; các worker cạnh tranh lấy datagram từ hàng đợi. Thứ tự worker xử lý vẫn cần được quản lý nếu nghiệp vụ yêu cầu.

**Tình huống 4:** Một async send đang chạy nhưng producer sửa buffer trước callback hoàn tất. Rủi ro là gì?

**Gợi ý:** Runtime/kernel có thể vẫn đang dùng buffer; peer có thể nhận byte đã bị thay đổi. Giữ ownership đến khi thao tác hoàn tất hoặc sao chép buffer.

**Tình huống 5:** Reader TCP duy nhất đưa message cho ba worker; response hoàn tất theo thứ tự 2, 3, 1. Đây có phải TCP đảo byte không?

**Gợi ý:** Không nhất thiết. TCP có thể đã giao byte đúng thứ tự; các worker hoàn tất xử lý khác thời điểm. Dùng correlation ID hoặc tuần tự hóa nếu cần thứ tự response.

## Kết luận

Chia sẻ socket giữa nhiều tác vụ đòi hỏi quy tắc rõ ràng về reader, writer, message, buffer và vòng đời kết nối. Với TCP, một reader giúp parser nhìn thấy byte stream theo một thứ tự duy nhất; một writer hoặc mutex bao quanh toàn frame giúp tránh byte của nhiều message xen kẽ. Với UDP, mỗi lần gửi/nhận giữ ranh giới datagram, nhưng nhiều reader vẫn cạnh tranh hàng đợi và thứ tự xử lý không được bảo đảm. Queue có giới hạn, ownership transfer, correlation ID và quy trình shutdown giúp kiểm soát concurrency. Khi cần song song hóa, hãy phân phối message sau khi một thành phần sở hữu socket đã nhận và xác định ranh giới message, rồi đo backpressure và thứ tự xử lý bằng telemetry.
