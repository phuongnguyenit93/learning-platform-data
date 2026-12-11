# Readiness khác với completion

Trong mô hình I/O hướng sự kiện, ứng dụng thường không chờ từng thao tác socket hoàn tất theo cách đồng bộ. Thay vào đó, ứng dụng đăng ký sự quan tâm tới các sự kiện như socket có thể đọc hoặc có thể ghi, rồi xử lý khi hệ điều hành thông báo trạng thái đó. Cách làm này gọi là **readiness (sẵn sàng)**.

Readiness không đồng nghĩa với **completion (hoàn tất)**. Sự kiện readable cho biết thao tác đọc có khả năng tiến triển mà không phải chờ vô hạn; nó không nói rằng toàn bộ thông điệp đã tới. Sự kiện writable cho biết socket có khả năng nhận thêm dữ liệu từ ứng dụng; nó không chứng minh dữ liệu đã được truyền tới máy bên kia. Với TCP, ứng dụng vẫn phải xử lý đọc/ghi từng phần và theo dõi trạng thái luồng. Với UDP, mỗi lần nhận thường lấy một datagram riêng, nhưng readiness cũng không xác nhận datagram đã được ứng dụng từ xa xử lý.

Bài học này giải thích ý nghĩa của readiness và completion, cách dùng select, poll, epoll và event loop, cùng những khác biệt cần chú ý khi làm việc với TCP và UDP socket.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt thông báo socket readable/writable với kết quả hoàn tất một thao tác I/O.
- Giải thích vì sao readiness chỉ là tín hiệu cho biết I/O có thể tiến triển.
- Xử lý partial read, partial write, EAGAIN/EWOULDBLOCK và EOF trên TCP.
- Hiểu readiness của UDP socket và cách nhận một datagram hoàn chỉnh.
- Mô tả level-triggered và edge-triggered event notification.
- Thiết kế event loop không chặn bằng selectors trong Python.
- Phân biệt completion của I/O cục bộ với xác nhận xử lý ở ứng dụng từ xa.

## 1. Readiness là gì?

Một socket ở chế độ non-blocking cho phép lời gọi I/O trả về ngay cả khi hiện tại chưa thể hoàn tất thao tác. Thay vì chờ trong recv() hoặc send(), ứng dụng có thể đăng ký với hệ điều hành rằng nó muốn được thông báo khi socket có thể đọc hoặc ghi.

Hai trạng thái phổ biến:

- **Readable:** một thao tác đọc có thể trả về dữ liệu, EOF hoặc lỗi mà không phải chờ dữ liệu mới vô hạn.
- **Writable:** một thao tác ghi có khả năng chấp nhận ít nhất một lượng dữ liệu mà không phải chờ bộ đệm gửi giải phóng.

Từ “sẵn sàng” nói về khả năng tiến triển của một lời gọi I/O tại thời điểm được kiểm tra. Nó không phải lời hứa rằng thao tác sẽ hoàn tất toàn bộ yêu cầu. Trạng thái có thể thay đổi giữa lúc hệ điều hành phát sự kiện và lúc ứng dụng gọi recv() hoặc send().

Ví dụ, một TCP socket báo readable vì có 200 byte trong bộ đệm nhận. Ứng dụng yêu cầu đọc 4.096 byte. recv() có thể chỉ trả về 200 byte; ứng dụng phải tiếp tục chờ sự kiện khác để đọc phần tiếp theo.

Tương tự, socket báo writable nhưng bộ đệm gửi chỉ còn chỗ cho một phần dữ liệu. send() có thể ghi một phần số byte yêu cầu. Ứng dụng phải giữ lại phần chưa gửi và thử tiếp khi socket sẵn sàng lần nữa.

## 2. Readiness khác completion như thế nào?

Readiness và completion phục vụ hai kiểu mô hình bất đồng bộ khác nhau.

| Đặc điểm | Readiness notification | Completion notification |
|---|---|---|
| Điều hệ điều hành thông báo | Socket có khả năng thực hiện một loại I/O. | Một thao tác I/O đã được submit trước đó đã hoàn tất theo API. |
| Thời điểm ứng dụng thực hiện I/O | Thường sau khi nhận sự kiện. | Thường trước đó; ứng dụng submit thao tác rồi đợi kết quả. |
| Kết quả cần xử lý | recv()/send() có thể tiến triển một phần, trả EAGAIN hoặc báo lỗi. | Kết quả cho biết số byte, trạng thái hoặc lỗi của thao tác đã submit. |
| Ví dụ API | select(), poll(), epoll, kqueue, selectors | Windows I/O Completion Ports (IOCP), overlapped I/O, io_uring completion queue |
| Ứng dụng cần làm gì | Thực hiện I/O non-blocking và cập nhật trạng thái đăng ký. | Thu nhận completion, kiểm tra kết quả rồi submit thao tác tiếp theo nếu cần. |

Trong readiness model, hệ điều hành báo “socket có thể đọc”; ứng dụng tự gọi recv(). Trong completion model, ứng dụng gửi một yêu cầu đọc bất đồng bộ; sau đó hệ điều hành báo “yêu cầu đọc này đã hoàn tất” cùng kết quả.

Completion của một thao tác socket vẫn chỉ mô tả I/O ở phía máy cục bộ theo hợp đồng của API. Ví dụ, completion của thao tác gửi không phải xác nhận nghiệp vụ từ máy chủ từ xa. Nếu ứng dụng cần biết máy chủ đã xử lý yêu cầu, nó cần phản hồi ở tầng ứng dụng.

## 3. Readable và writable trên TCP

TCP là luồng byte. Ranh giới giữa các lần send() ở bên gửi không được giữ nguyên ở bên nhận. Một sự kiện readiness vì vậy không tương ứng với một thông điệp ứng dụng hoàn chỉnh.

### TCP readable

Một TCP socket có thể báo readable khi:

- Có ít nhất một phần dữ liệu đã tới và có thể đọc.
- Peer đã đóng luồng gửi; recv() trả về 0 byte để báo EOF sau khi dữ liệu còn lại đã được đọc hết.
- Có lỗi pending khiến thao tác đọc có thể trả lỗi.

Ví dụ, bên gửi gọi send() ba lần với các byte ABC, DEF, GHI. Bên nhận có thể đọc được AB, rồi CDEFG, rồi HI, hoặc một cách phân chia khác. Ứng dụng cần framing ở tầng giao thức, chẳng hạn trường độ dài, delimiter hoặc khung có header, để xác định ranh giới thông điệp.

Không nên giả định một sự kiện readable tương ứng với toàn bộ một request. Sau khi đọc một phần, ứng dụng cần giữ lại dữ liệu chưa đủ thành khung và chờ các byte tiếp theo.

### TCP writable

Socket TCP thường báo writable khi bộ đệm gửi có đủ chỗ để nhận ít nhất một phần dữ liệu. Nó không có nghĩa toàn bộ buffer của ứng dụng sẽ được gửi trong một lần.

Ví dụ, ứng dụng muốn gửi 10.000 byte nhưng socket chỉ chấp nhận 2.048 byte. send() trả về 2.048. Ứng dụng phải giữ lại 7.952 byte còn lại và đăng ký quan tâm tới writable để tiếp tục gửi.

Chỉ nên đăng ký writable khi thực sự còn dữ liệu cần gửi. Một socket thường xuyên writable có thể tạo ra sự kiện liên tục; nếu event loop luôn theo dõi writable dù hàng đợi gửi trống, CPU có thể bị tiêu tốn để xử lý các sự kiện không hữu ích.

### Ví dụ head-of-line ở tầng ứng dụng

Giả sử giao thức ứng dụng dùng header 4 byte chứa độ dài payload. TCP readable có thể xảy ra khi mới nhận được 2 byte header. Ứng dụng chưa biết độ dài đầy đủ, nên lưu 2 byte đó vào buffer và chờ tiếp. Khi nhận đủ header, ứng dụng đọc độ dài, rồi tiếp tục chờ đến khi có đủ payload. Readiness chỉ cho biết có thể đọc thêm; parser của ứng dụng quyết định khi nào một frame hoàn chỉnh.

## 4. Readable và writable trên UDP

UDP giữ ranh giới datagram. Khi UDP socket báo readable, ứng dụng có thể gọi recvfrom() hoặc recvmsg() để nhận một datagram đang chờ. Một lần nhận thông thường lấy một datagram; nó không ghép byte từ nhiều datagram thành một luồng như TCP.

Những điểm cần lưu ý:

- Nếu bộ đệm nhận nhỏ hơn datagram, phần dữ liệu vượt quá có thể bị cắt bỏ. Dùng buffer phù hợp hoặc API có thể báo cờ truncation khi cần phát hiện.
- Một datagram UDP có payload dài 0 byte vẫn hợp lệ. Với UDP, recvfrom() trả payload rỗng có thể có nghĩa đã nhận datagram rỗng, không phải EOF như TCP.
- Nhiều datagram có thể đang chờ. Event loop có thể nhận nhiều datagram trong một lượt xử lý để giảm chi phí chuyển ngữ cảnh, nhưng cần giới hạn công việc để không bỏ đói socket khác.
- Readable không đảm bảo datagram đến từ peer mong muốn; ứng dụng cần kiểm tra địa chỉ nguồn và xác thực thông điệp theo yêu cầu bảo mật.

UDP socket báo writable khi hệ điều hành có thể chấp nhận datagram gửi đi. Điều này không bảo đảm datagram tới đích. Một lần sendto() có thể thất bại do bộ đệm gửi đầy, kích thước datagram vượt giới hạn hoặc lỗi cục bộ khác. Với UDP thông thường, datagram là đơn vị gửi; không xử lý một kết quả partial send như cách tiếp tục gửi phần byte còn lại của TCP stream.

## 5. Non-blocking I/O và EAGAIN

Readiness API thường được dùng cùng socket non-blocking. Trong chế độ này, lời gọi I/O không chờ cho đến khi có dữ liệu hoặc bộ đệm sẵn sàng.

Trên Unix-like systems, nếu socket chưa thể đọc hoặc ghi mà không chặn, lời gọi có thể trả EAGAIN hoặc EWOULDBLOCK. Điều này không nhất thiết là lỗi kết nối. Nó có nghĩa hiện tại không thể tiến triển; ứng dụng nên quay lại event loop và chờ readiness tiếp theo.

Một trình xử lý sự kiện cần phân biệt:

| Kết quả | Cách xử lý |
|---|---|
| recv() trả về số byte lớn hơn 0 | Lưu hoặc xử lý các byte vừa đọc. |
| recv() trả về 0 trên TCP stream | EOF: peer đã đóng hướng gửi sau khi dữ liệu còn lại được đọc hết. |
| recv() trả về EAGAIN/EWOULDBLOCK | Hiện không còn dữ liệu đọc; chờ sự kiện tiếp theo. |
| send() trả về số byte dương nhỏ hơn số byte yêu cầu | Ghi nhận phần đã gửi; giữ phần còn lại trong hàng đợi. |
| send() trả về EAGAIN/EWOULDBLOCK | Bộ đệm chưa thể nhận thêm; chờ writable. |
| Lời gọi trả lỗi khác | Xử lý theo loại lỗi; có thể cần đóng socket hoặc báo lỗi cho ứng dụng. |

Một sự kiện readiness có thể trở nên lỗi thời trước khi ứng dụng xử lý nó. Ví dụ, một callback khác đã đọc hết dữ liệu trước đó, hoặc một thao tác khác đã lấp đầy bộ đệm gửi. Vì vậy, ngay cả sau khi nhận readiness, lời gọi non-blocking vẫn phải xử lý EAGAIN.

Không nên dùng thao tác blocking trong callback của event loop. Một socket blocking có thể làm toàn bộ event loop đứng chờ một socket chậm, khiến các kết nối khác không được phục vụ.

## 6. Level-triggered và edge-triggered

Một số readiness API cung cấp hai cách thông báo chính.

**Level-triggered (LT):** hệ điều hành tiếp tục báo sự kiện khi điều kiện readiness vẫn còn đúng. Ví dụ, nếu socket vẫn có dữ liệu chưa đọc, lần chờ tiếp theo tiếp tục báo readable. Đây là cách hoạt động mặc định phổ biến của select(), poll() và epoll nếu không bật edge-triggered.

**Edge-triggered (ET):** hệ điều hành báo khi trạng thái chuyển từ chưa sẵn sàng sang sẵn sàng. Với epoll, có thể bật bằng EPOLLET. Ứng dụng phải đọc hoặc ghi cho đến khi thao tác trả EAGAIN/EWOULDBLOCK; nếu chỉ đọc một phần rồi quay lại chờ, dữ liệu còn lại có thể không tạo ra một cạnh mới và ứng dụng có thể bị kẹt.

So sánh:

| Đặc điểm | Level-triggered | Edge-triggered |
|---|---|---|
| Thời điểm báo | Khi điều kiện readiness đang tồn tại. | Khi có chuyển đổi trạng thái sang readiness. |
| Nếu chỉ đọc một phần dữ liệu | Lần chờ sau thường tiếp tục báo readable. | Có thể không có cạnh mới; cần đọc đến EAGAIN. |
| Độ phức tạp | Dễ triển khai và kiểm tra hơn. | Cần quản lý việc drain socket cẩn thận. |
| Sử dụng | Phù hợp với nhiều ứng dụng event-driven thông thường. | Có thể giảm số lần thông báo trong tải lớn khi được triển khai đúng. |

Với edge-triggered, quy tắc thực hành là:

~~~text
on_readable(socket):
    while true:
        data = recv_nonblocking(socket)

        if data:
            append_to_protocol_buffer(data)
            continue

        if result == EAGAIN:
            break

        if result == EOF:
            close_or_finish_read_side()
            break

        handle_error()
~~~

Không được coi một event ET là một lần đọc duy nhất. Cần tiếp tục đọc cho đến khi kernel báo hiện tại không còn dữ liệu có thể đọc.

## 7. Các readiness API thường gặp

| API | Đặc điểm |
|---|---|
| select() | Chờ trên tập descriptor đọc, ghi và ngoại lệ; có giới hạn kích thước tập descriptor trên một số nền tảng. |
| poll() | Nhận danh sách descriptor và sự kiện quan tâm; không dùng bitset cố định như select. |
| epoll | API Linux cho nhiều descriptor, hỗ trợ LT và ET. |
| kqueue | Cơ chế event notification trên BSD và macOS, theo dõi socket và nhiều loại sự kiện khác. |
| selectors | Module Python cung cấp giao diện thống nhất, chọn backend phù hợp với nền tảng. |

Ứng dụng nên chọn API phù hợp với môi trường triển khai. select() dễ hiểu nhưng có thể không phù hợp khi số lượng socket lớn. epoll và kqueue được thiết kế để quản lý nhiều sự kiện hiệu quả hơn trên nền tảng tương ứng. Python selectors giúp mã ứng dụng tránh phụ thuộc trực tiếp vào một backend cụ thể.

## 8. Ví dụ event loop TCP không chặn bằng Python

Ví dụ dưới đây là một TCP echo server đơn giản. Server dùng selectors để nhận thông báo readable/writable, giữ hàng đợi byte cần gửi và chỉ đăng ký writable khi có dữ liệu đang chờ.

~~~python
import selectors
import socket

selector = selectors.DefaultSelector()

listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
listener.bind(("127.0.0.1", 9000))
listener.listen()
listener.setblocking(False)

selector.register(listener, selectors.EVENT_READ, data=None)

def accept_clients(server_socket):
    while True:
        try:
            conn, address = server_socket.accept()
        except BlockingIOError:
            break

        conn.setblocking(False)
        state = {
            "address": address,
            "outgoing": bytearray()
        }
        selector.register(conn, selectors.EVENT_READ, data=state)

def close_client(conn):
    try:
        selector.unregister(conn)
    except Exception:
        pass
    conn.close()

def service_client(conn, state, mask):
    if mask & selectors.EVENT_READ:
        try:
            data = conn.recv(4096)
        except BlockingIOError:
            data = None
        except ConnectionResetError:
            close_client(conn)
            return

        if data == b"":
            close_client(conn)
            return

        if data:
            state["outgoing"].extend(data)

    if mask & selectors.EVENT_WRITE and state["outgoing"]:
        try:
            sent = conn.send(state["outgoing"])
        except BlockingIOError:
            sent = 0
        except ConnectionResetError:
            close_client(conn)
            return

        if sent:
            del state["outgoing"][:sent]

    events = selectors.EVENT_READ
    if state["outgoing"]:
        events |= selectors.EVENT_WRITE

    selector.modify(conn, events, data=state)

try:
    while True:
        for key, mask in selector.select(timeout=None):
            if key.data is None:
                accept_clients(key.fileobj)
            else:
                service_client(key.fileobj, key.data, mask)
finally:
    selector.close()
    listener.close()
~~~

Trong ví dụ:

- Listener non-blocking báo readable khi có kết nối đang chờ trong hàng đợi accept.
- accept() được gọi lặp cho đến khi không còn kết nối chờ và trả BlockingIOError.
- Mỗi client có buffer outgoing để giữ dữ liệu echo chưa gửi hết.
- send() có thể gửi ít byte hơn số byte trong buffer; phần đã gửi được xóa, phần còn lại giữ lại.
- Socket chỉ theo dõi EVENT_WRITE khi buffer gửi còn dữ liệu.
- recv() trả b"" trên TCP stream báo EOF; server đóng socket sau khi xử lý trạng thái kết thúc đọc.

Đây là ví dụ nền tảng cho một kết nối đơn giản. Ứng dụng sản xuất cần thêm giới hạn kích thước buffer, xử lý lỗi đăng ký selector, thời gian chờ, shutdown hai chiều và chính sách backpressure. Nếu client gửi dữ liệu nhanh hơn tốc độ server có thể gửi lại, buffer outgoing có thể tăng không giới hạn; cần giới hạn và tạm ngừng đọc khi đạt ngưỡng.

## 9. Non-blocking connect() và writable

Khi gọi connect() trên TCP socket non-blocking, kết nối thường chưa hoàn tất ngay. Trên Unix-like systems, lời gọi có thể trả EINPROGRESS. Ứng dụng chờ socket báo writable hoặc có lỗi, rồi kiểm tra kết quả bằng getsockopt(SOL_SOCKET, SO_ERROR).

Writable trong tình huống này báo rằng quá trình kết nối đã có kết quả để kiểm tra. Nó không tự khẳng định kết nối thành công. Nếu SO_ERROR bằng 0, kết nối đã thành công; nếu khác 0, đó là lỗi kết nối cần xử lý.

Luồng khái niệm:

~~~text
socket non-blocking
       |
       | connect()
       v
EINPROGRESS
       |
       | chờ writable / error
       v
getsockopt(SO_ERROR)
       |
       +---- 0 ------> kết nối thành công
       |
       +---- khác 0 -> xử lý lỗi kết nối
~~~

Cần kiểm tra lỗi theo API và hệ điều hành cụ thể. Không nên chỉ thấy writable rồi lập tức gửi dữ liệu mà bỏ qua bước kiểm tra SO_ERROR.

## 10. Completion API: ứng dụng submit trước, nhận kết quả sau

Trong completion model, ứng dụng submit một thao tác I/O bất đồng bộ, ví dụ yêu cầu đọc một buffer hoặc gửi một vùng dữ liệu. Sau đó, ứng dụng tiếp tục làm việc khác. Khi thao tác hoàn tất, hệ điều hành đưa một completion event vào completion queue hoặc gọi callback.

Ví dụ về các cơ chế:

- Windows overlapped I/O kết hợp I/O Completion Ports (IOCP).
- Linux io_uring, trong đó ứng dụng submit submission queue entry và đọc kết quả từ completion queue entry.
- Một số API bất đồng bộ cấp cao có callback hoặc future đại diện cho kết quả I/O.

Completion thường cung cấp số byte đã xử lý hoặc mã lỗi. Với TCP, thao tác đọc có thể hoàn tất với ít byte hơn buffer yêu cầu; ứng dụng vẫn phải gọi tiếp nếu cần đủ frame. Với thao tác gửi, completion cho biết kết quả I/O cục bộ theo API, không phải peer đã xử lý thông điệp.

Đối với UDP, completion của một thao tác gửi/nhận tương ứng với một datagram operation theo API. Ứng dụng vẫn cần kiểm tra kích thước, địa chỉ peer và lỗi; completion không phải ACK UDP từ xa.

## 11. Những nhầm lẫn thường gặp

- **Readable nghĩa là đã có cả thông điệp hoàn chỉnh.** Sai; TCP có thể chỉ có một phần header hoặc payload.
- **Writable nghĩa là toàn bộ buffer gửi sẽ được chấp nhận.** Sai; send() có thể ghi một phần.
- **Writable nghĩa là dữ liệu đã tới máy nhận.** Sai; nó chỉ mô tả khả năng ghi cục bộ.
- **Readiness event là completion event.** Sai; readiness cho phép ứng dụng thử I/O, completion báo một thao tác đã submit hoàn tất.
- **Sau một sự kiện readable chỉ cần gọi recv() đúng một lần.** Không đúng trong mọi mô hình; với edge-triggered cần drain tới EAGAIN.
- **EAGAIN là lỗi kết nối.** Sai; trên socket non-blocking, nó thường chỉ báo hiện tại chưa thể tiến triển.
- **recv() trả 0 luôn là EOF.** Sai; trên UDP, đó có thể là datagram payload rỗng.
- **TCP connect non-blocking báo writable nghĩa là kết nối thành công.** Chưa đủ; phải kiểm tra SO_ERROR.
- **Completion của send chứng minh server đã xử lý yêu cầu.** Sai; cần xác nhận ở tầng ứng dụng.

## Kết luận

Readiness báo rằng socket có khả năng tiến triển cho một loại I/O; completion báo kết quả của một thao tác I/O đã được submit. Với TCP, ứng dụng phải xử lý partial read/write, framing, EOF và EAGAIN. Với UDP, readiness thường cho biết có datagram để nhận hoặc socket có thể chấp nhận datagram gửi đi; ranh giới datagram vẫn được giữ và không có xác nhận giao hàng tự động. Hiểu đúng hai mô hình giúp xây dựng event loop không chặn, tránh bỏ sót dữ liệu và không nhầm khả năng I/O cục bộ với việc thông điệp đã được xử lý ở đầu bên kia.
