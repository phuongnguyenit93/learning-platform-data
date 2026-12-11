# Blocking, non-blocking và mã lỗi cần xử lý

Socket API có thể hoạt động ở chế độ **blocking** hoặc **non-blocking**. Ở chế độ blocking, một lời gọi như `accept()`, `recv()` hoặc `connect()` có thể chờ cho đến khi thao tác tiến triển, hoàn tất hoặc thất bại. Ở chế độ non-blocking, lời gọi trả về ngay nếu hiện tại chưa thể tiếp tục; ứng dụng phải theo dõi readiness và thử lại khi socket có thể đọc, ghi hoặc hoàn tất kết nối.

Chọn đúng chế độ giúp ứng dụng quản lý đồng thời nhiều kết nối và tránh giữ một thread chỉ để chờ I/O. Tuy nhiên, non-blocking đòi hỏi xử lý partial read/write, trạng thái kết nối đang tiến hành và các lỗi tạm thời như `EAGAIN`/`EWOULDBLOCK`. Một chương trình đúng phải phân biệt lỗi tạm thời, lỗi kết nối và EOF theo ngữ nghĩa của TCP hoặc UDP.

## 1. Blocking socket hoạt động ra sao?

Socket thường được tạo ở chế độ blocking mặc định. Khi thao tác chưa thể hoàn tất ngay, thread gọi API sẽ chờ.

| Lời gọi | Hành vi blocking thường gặp |
| --- | --- |
| `accept()` | Chờ cho đến khi có kết nối TCP mới hoặc có lỗi |
| `connect()` trên TCP | Chờ quá trình thiết lập kết nối thành công hoặc thất bại |
| `recv()` trên TCP | Chờ đến khi có ít nhất một phần dữ liệu, peer đóng chiều gửi hoặc xảy ra lỗi |
| `send()` trên TCP | Có thể chờ buffer gửi có chỗ; vẫn có thể chỉ gửi được một phần dữ liệu |
| `recvfrom()` trên UDP | Chờ đến khi có một datagram hoặc xảy ra lỗi |
| `sendto()` trên UDP | Có thể chờ tài nguyên gửi sẵn sàng; datagram thường được gửi toàn bộ hoặc trả lỗi |

Blocking không có nghĩa mọi lời gọi đều chờ đến khi hoàn thành toàn bộ yêu cầu. Ví dụ, `recv(4096)` có thể trả về 300 byte nếu hiện tại chỉ có 300 byte sẵn sàng. `send()` cũng có thể trả về số byte nhỏ hơn kích thước buffer đầu vào. Ứng dụng phải kiểm tra giá trị trả về.

```mermaid
flowchart TD
    A[Ứng dụng gọi socket API] --> B{Thao tác có thể tiến hành ngay?}
    B -->|Có| C[Trả kết quả hoặc số byte]
    B -->|Không, blocking| D[Thread chờ]
    D --> E[Điều kiện I/O thay đổi]
    E --> C
    B -->|Không, non-blocking| F[Trả EAGAIN / EWOULDBLOCK hoặc trạng thái đang tiến hành]
    F --> G[Ứng dụng chờ readiness]
    G --> A
```

## 2. Non-blocking socket hoạt động ra sao?

Ở chế độ non-blocking, thao tác không thể tiến hành ngay sẽ trả về thay vì giữ thread chờ. Với socket API kiểu POSIX, các trường hợp thường gặp là:

- `recv()` không có dữ liệu sẵn sàng: trả `-1` và đặt `errno` thành `EAGAIN` hoặc `EWOULDBLOCK`.
- `accept()` chưa có kết nối chờ: trả `-1` với `EAGAIN`/`EWOULDBLOCK`.
- `send()` chưa thể ghi thêm byte: có thể trả số byte đã gửi một phần; nếu không ghi được byte nào thì trả `EAGAIN`/`EWOULDBLOCK`.
- TCP `connect()` đang tiến hành: thường trả `EINPROGRESS` trên POSIX; trên Windows thường gặp `WSAEWOULDBLOCK`.

`EAGAIN` và `EWOULDBLOCK` thường có cùng giá trị trên Linux, nhưng không nên giả định điều đó trên mọi nền tảng. Mã portable nên kiểm tra cả hai tên khi dùng API POSIX.

Non-blocking không tự tạo cơ chế chờ. Ứng dụng thường kết hợp socket với `select()`, `poll()`, `epoll`, `kqueue` hoặc abstraction như Python `selectors` để nhận thông báo socket có khả năng đọc/ghi.

## 3. Readiness không phải lời hứa thao tác chắc chắn thành công

Readiness notification cho biết một thao tác có khả năng tiến hành mà không phải chờ lâu tại thời điểm hệ thống kiểm tra. Nó không đảm bảo toàn bộ buffer sẽ được đọc/ghi, cũng không loại trừ race condition giữa lúc nhận thông báo và lúc gọi API.

Ví dụ:

- Socket báo readable, nhưng một thread khác đọc hết dữ liệu trước khi thread hiện tại gọi `recv()`.
- Socket báo writable, nhưng buffer chỉ còn chỗ cho một phần dữ liệu.
- Socket TCP báo writable sau non-blocking `connect()`, nhưng kết nối có thể đã thất bại; cần đọc `SO_ERROR`.
- Socket UDP báo readable, nhưng datagram có thể lớn hơn buffer nhận và bị truncation.

Vì vậy, ứng dụng vẫn phải kiểm tra kết quả của `recv()`, `send()`, `accept()` và `getsockopt(SO_ERROR)`. Nếu nhận `EAGAIN` sau readiness, hãy quay lại event loop và chờ thông báo tiếp theo.

## 4. Partial read và EOF trên TCP

TCP là byte stream. Một lần `recv(n)` trả về tối đa `n` byte hiện có; không có bảo đảm trả đúng `n` byte. Ứng dụng cần lặp đọc khi đã biết độ dài cần lấy hoặc dùng parser framing để nhận biết message hoàn chỉnh.

```python
def recv_exact(sock, size):
    chunks = []
    remaining = size

    while remaining > 0:
        chunk = sock.recv(remaining)
        if chunk == b"":
            raise EOFError("Peer closed before all expected bytes arrived")
        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)
```

Ví dụ này dành cho blocking socket. Với non-blocking socket, `recv()` có thể báo `EAGAIN` trước khi đủ dữ liệu; ứng dụng phải lưu phần đã nhận, chờ socket readable rồi tiếp tục.

Với TCP, `recv()` trả về `b""` (hoặc `0` ở API C) có nghĩa peer đã đóng chiều gửi một cách có trật tự và luồng byte đã đến EOF. Đây không phải lỗi tạm thời. Ứng dụng có thể vẫn gửi dữ liệu theo chiều ngược lại nếu kết nối đang half-closed.

## 5. UDP datagram và kết quả nhận rỗng

UDP giữ ranh giới datagram. Một lần `recvfrom()` lấy tối đa một datagram. Nếu datagram lớn hơn buffer, payload có thể bị cắt; phần còn lại không được đọc ở lần gọi sau. Với API hỗ trợ `recvmsg()`, cờ `MSG_TRUNC` có thể báo datagram bị truncation.

Datagram UDP có payload dài 0 byte là hợp lệ. Vì vậy, `recvfrom()` trả về `b""` trên UDP không có nghĩa peer đóng kết nối hoặc EOF như TCP. Ứng dụng phải xử lý nó như một datagram rỗng nếu giao thức cho phép.

```python
data, peer = udp_socket.recvfrom(2048)
if data == b"":
    # Đây có thể là một UDP datagram rỗng hợp lệ.
    handle_empty_datagram(peer)
else:
    process_datagram(data, peer)
```

## 6. Partial write và backpressure

Với TCP, `send()` có thể ghi ít byte hơn số byte được yêu cầu. Phần còn lại vẫn thuộc trách nhiệm của ứng dụng. Trong blocking mode, lời gọi có thể chờ buffer gửi có chỗ; trong non-blocking mode, ứng dụng thường cần giữ offset và tiếp tục gửi khi socket writable.

```text
offset = 0
while offset < payload_length:
    n = send(socket, payload[offset:])
    if n > 0:
        offset += n
    else if would_block:
        wait_until_writable(socket)
    else:
        handle_error()
```

Với UDP, mỗi lần gửi là một datagram. API datagram thường gửi toàn bộ datagram hoặc trả lỗi; ứng dụng không nên xử lý một kết quả partial như phần còn lại của cùng datagram có thể gửi ở lần sau. Nếu datagram quá lớn, có thể gặp `EMSGSIZE`. Nếu cần chia thông điệp lớn, hãy thiết kế fragmentation ở tầng ứng dụng với message ID, fragment index và chính sách ghép lại.

## 7. Non-blocking TCP connect và SO_ERROR

Non-blocking `connect()` có thể trả về trước khi handshake TCP hoàn tất. Trên POSIX, kết quả thường là `EINPROGRESS`; trên Windows, thường là `WSAEWOULDBLOCK`. Điều đó có nghĩa kết nối đang được thiết lập, không phải kết nối đã thành công.

Ứng dụng cần chờ socket writable hoặc có sự kiện kết nối hoàn tất. Sau đó, phải đọc `SO_ERROR`:

1. Tạo socket và bật non-blocking.
2. Gọi `connect()`.
3. Nếu trả thành công ngay, kết nối đã thiết lập.
4. Nếu trả `EINPROGRESS` (hoặc mã tương ứng), đăng ký chờ writable.
5. Khi có sự kiện, gọi `getsockopt(SOL_SOCKET, SO_ERROR)`.
6. `SO_ERROR == 0` nghĩa kết nối thành công; giá trị khác 0 là lỗi kết nối.

Socket writable chỉ cho biết quá trình kết nối đã có kết quả để kiểm tra. Không được coi writable tự nó là bằng chứng kết nối thành công.

## 8. Các mã lỗi socket thường gặp

Tên mã lỗi dưới đây là tên POSIX thường gặp. Windows dùng họ mã `WSA...`; Python thường chuyển các lỗi hệ thống thành `OSError` hoặc lớp con như `BlockingIOError`, `TimeoutError` và `ConnectionResetError`.

| Mã lỗi | Ý nghĩa thường gặp | Cách xử lý |
| --- | --- | --- |
| `EAGAIN` / `EWOULDBLOCK` | Socket non-blocking hiện chưa thể đọc/ghi/accept | Giữ trạng thái cần thiết và chờ readiness; không xem là lỗi kết nối |
| `EINTR` | System call bị signal ngắt trước khi hoàn tất | Có thể thử lại nếu thao tác chưa có side effect; tôn trọng signal/cancellation |
| `EINPROGRESS` | Non-blocking TCP connect đang tiến hành | Chờ writable rồi kiểm tra `SO_ERROR` |
| `EALREADY` | Một non-blocking connect trước đó vẫn đang tiến hành | Tiếp tục theo dõi socket hiện tại; không khởi tạo connect mới tùy tiện |
| `ECONNREFUSED` | Kết nối bị từ chối, thường do không có listener hoặc thiết bị chủ động reject | Kiểm tra địa chỉ/cổng, service và firewall policy |
| `ETIMEDOUT` | Kết nối hoặc thao tác hết thời gian chờ | Kiểm tra route, firewall, peer và timeout policy; retry có giới hạn nếu phù hợp |
| `ECONNRESET` | Peer hoặc thiết bị trung gian reset kết nối | Đánh dấu connection hỏng; xử lý request đang dở theo semantics ứng dụng |
| `EPIPE` | Ghi vào stream đã đóng ở phía bên kia | Ngừng ghi trên socket đó; xử lý lỗi và reconnect nếu phù hợp |
| `ENOTCONN` | Thao tác yêu cầu socket đã kết nối nhưng socket chưa kết nối | Kiểm tra trạng thái connect và vòng đời socket |
| `EADDRINUSE` | Địa chỉ/cổng local đang được sử dụng hoặc không thể bind theo policy | Kiểm tra listener, port allocation và socket options |
| `EADDRNOTAVAIL` | Địa chỉ local được yêu cầu không khả dụng | Kiểm tra interface, địa chỉ bind và cấu hình mạng |
| `EMSGSIZE` | Datagram/message quá lớn cho giới hạn đường truyền hoặc socket | Giảm payload, kiểm tra MTU/PMTU hoặc chia ở tầng ứng dụng |
| `ENETUNREACH` / `EHOSTUNREACH` | Không có route đến mạng/host hoặc không thể tới đích | Kiểm tra route, gateway, firewall và trạng thái peer |
| `ENOBUFS` | Thiếu tài nguyên buffer mạng cục bộ | Giảm tốc độ/burst, kiểm tra tải và giới hạn hệ thống |

Ý nghĩa cụ thể có thể phụ thuộc hệ điều hành và ngữ cảnh lời gọi. Cần đọc mã lỗi ngay sau khi API thất bại; không lấy một lỗi cũ từ lần gọi trước để giải thích thao tác hiện tại.

## 9. Phân biệt lỗi tạm thời và lỗi cần kết thúc kết nối

Không phải mọi lỗi đều cần đóng socket. Một event loop thường chia lỗi thành các nhóm:

| Nhóm | Ví dụ | Hành động điển hình |
| --- | --- | --- |
| Chưa sẵn sàng | `EAGAIN`, `EWOULDBLOCK` | Chờ readiness rồi thử lại |
| Bị ngắt bởi signal | `EINTR` | Thử lại hoặc xử lý cancellation theo thiết kế |
| Kết nối đang tiến hành | `EINPROGRESS`, `EALREADY` | Theo dõi completion và kiểm tra `SO_ERROR` |
| Kết nối đã hỏng/từ chối | `ECONNRESET`, `ECONNREFUSED`, `EPIPE`, `ENOTCONN` | Dừng I/O trên socket đó; đóng và thiết lập kết nối mới nếu phù hợp |
| Tham số/tài nguyên | `EMSGSIZE`, `EADDRINUSE`, `ENOBUFS` | Sửa kích thước/cấu hình hoặc giảm tải; không retry mù quáng |
| Lỗi đường mạng/timeout | `ETIMEDOUT`, `ENETUNREACH`, `EHOSTUNREACH` | Chẩn đoán mạng; retry theo budget và backoff nếu thao tác an toàn |

Với UDP, một số lỗi ICMP từ mạng có thể được chuyển thành lỗi bất đồng bộ trên socket, đặc biệt với UDP socket đã `connect()`. UDP `connect()` chỉ đặt peer mặc định/lọc peer theo API hệ điều hành; nó không thực hiện handshake hay chứng minh peer đang lắng nghe. Không nên diễn giải `ECONNREFUSED` trên UDP như một TCP handshake thất bại.

## 10. EINTR, EAGAIN và vòng lặp I/O

Trong mã C/POSIX, `EINTR` cho biết system call bị signal ngắt. Nếu API chưa thực hiện thao tác, ứng dụng thường có thể gọi lại. Nhưng cần tránh lặp vô hạn nếu signal được dùng để yêu cầu dừng hoặc hủy công việc. Một số runtime, bao gồm Python hiện đại, tự động thử lại một số system call bị signal ngắt theo quy tắc runtime; không nên sao chép vòng lặp retry C một cách máy móc vào mọi ngôn ngữ.

`EAGAIN`/`EWOULDBLOCK` lại có nghĩa thao tác chưa thể tiến hành ngay trên socket non-blocking. Cách xử lý thông thường là giữ dữ liệu/offset, quay về event loop và đợi readiness. Không nên busy-loop gọi `recv()` hoặc `send()` liên tục vì sẽ tiêu thụ CPU.

## 11. Ví dụ Python với selectors

Module `selectors` cung cấp abstraction trên các cơ chế readiness của hệ điều hành. Ví dụ sau minh họa server TCP non-blocking nhận kết nối và đọc dữ liệu rồi ghi log. Ứng dụng thực tế cần framing, giới hạn buffer, timeout và xử lý đóng kết nối đầy đủ.

```python
import selectors
import socket

selector = selectors.DefaultSelector()

listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
listener.bind(("127.0.0.1", 9000))
listener.listen()
listener.setblocking(False)
selector.register(listener, selectors.EVENT_READ, data=None)

try:
    while True:
        for key, mask in selector.select(timeout=1):
            if key.data is None:
                try:
                    conn, address = listener.accept()
                except BlockingIOError:
                    continue
                conn.setblocking(False)
                selector.register(conn, selectors.EVENT_READ, data=address)
                continue

            conn = key.fileobj
            try:
                data = conn.recv(4096)
            except BlockingIOError:
                # Readiness có thể thay đổi; chờ event tiếp theo.
                continue

            if data == b"":
                selector.unregister(conn)
                conn.close()
                continue

            print("Received from", key.data, len(data), "bytes")
finally:
    selector.close()
    listener.close()
```

Ví dụ tập trung vào accept/read readiness và EOF. Một event loop hoàn chỉnh phải quản lý output buffer riêng, cập nhật selector sang `EVENT_WRITE` khi còn byte chưa gửi và bỏ `EVENT_WRITE` khi buffer rỗng. Nếu luôn đăng ký writable, socket thường xuyên sẵn sàng ghi có thể làm event loop bận không cần thiết.

## 12. Mẫu quản lý partial write trong event loop

Với TCP non-blocking, hãy giữ phần dữ liệu chưa gửi trong output buffer:

```text
on_writable(socket):
    while output_buffer is not empty:
        try:
            n = send(socket, output_buffer)
        except EAGAIN or EWOULDBLOCK:
            wait for next writable event
            return
        except EINTR:
            retry according to signal policy
            continue
        except other_error:
            close or fail this connection
            return

        remove first n bytes from output_buffer

    unregister writable interest
```

Nếu `send()` trả về `n > 0`, chỉ xóa đúng `n` byte đã được socket chấp nhận. Nếu trả `EAGAIN`, giữ nguyên phần còn lại và chờ sự kiện tiếp theo. Điều này đặc biệt quan trọng khi một connection có nhiều response đang chờ gửi.

## 13. Timeout ở socket và timeout ở ứng dụng

Socket timeout là giới hạn thời gian cho một thao tác I/O theo API hoặc runtime. Application deadline là thời hạn tổng thể cho một công việc, có thể bao gồm nhiều lần đọc/ghi, retry và xử lý nghiệp vụ.

Ví dụ, mỗi `recv()` có timeout 5 giây không nhất thiết giới hạn toàn bộ message trong 5 giây: nếu peer gửi từng byte trước mỗi timeout, một vòng lặp đọc có thể kéo dài lâu hơn. Nếu cần giới hạn toàn bộ message trong 5 giây, hãy dùng deadline tuyệt đối dựa trên monotonic clock và tính thời gian còn lại trước mỗi lần chờ.

Timeout hết hạn không chứng minh peer đã chết. Nó chỉ cho biết thao tác hoặc deadline không hoàn tất đúng hạn. Ứng dụng cần quyết định có thể retry hay không, request đã được xử lý chưa và socket có còn dùng được không.

## 14. Công cụ quan sát trạng thái và lỗi

Trên Linux:

```bash
# Xem socket, trạng thái và tiến trình sở hữu
ss -tanp

# Xem thêm timer TCP
ss -tino

# Bắt packet TCP trên cổng thử nghiệm
sudo tcpdump -nn -i any 'tcp port 9000'

# Bắt packet UDP trên cổng thử nghiệm
sudo tcpdump -nn -i any 'udp port 9001'
```

Trong Wireshark, có thể lọc:

```text
tcp.port == 9000
udp.port == 9001
tcp.flags.reset == 1
tcp.analysis.retransmission
```

Packet capture cho biết sự kiện trên mạng như SYN, FIN, RST, retransmission và datagram. Nó không trực tiếp cho biết lời gọi socket trả `EAGAIN` hay `EINTR`; cần log ứng dụng hoặc tracing syscall để liên hệ mã lỗi với thời điểm packet.

## 15. Checklist xử lý lỗi socket

1. Xác định socket đang ở blocking hay non-blocking mode.
2. Ghi lại API thất bại, mã lỗi và thời điểm; đọc lỗi ngay sau lời gọi thất bại.
3. Phân loại lỗi: chưa sẵn sàng, bị signal ngắt, connect đang tiến hành, kết nối đã hỏng hay lỗi tham số/tài nguyên.
4. Với non-blocking connect, chờ readiness rồi kiểm tra `SO_ERROR`.
5. Với TCP, xử lý partial read/write, EOF, RST và dữ liệu chưa gửi hết.
6. Với UDP, giữ ranh giới datagram, kiểm tra truncation và xử lý datagram rỗng hợp lệ.
7. Tránh busy-loop khi gặp `EAGAIN`; dùng readiness notification.
8. Áp dụng timeout, deadline và retry budget; không retry vô hạn hoặc retry thao tác không idempotent một cách mù quáng.
9. Đối chiếu log ứng dụng với `ss`, packet capture và trạng thái mạng.

## 16. Những điểm cần nhớ

- Blocking call có thể chờ; non-blocking call trả về ngay khi thao tác chưa thể tiến hành.
- Readiness chỉ cho biết thao tác có khả năng tiến triển; vẫn phải xử lý partial I/O và `EAGAIN`.
- TCP `recv()` trả 0 là EOF; UDP datagram rỗng không phải EOF.
- TCP `send()` có thể ghi một phần; UDP datagram thường được gửi toàn bộ hoặc trả lỗi.
- Non-blocking TCP `connect()` thường trả `EINPROGRESS` trên POSIX; chờ writable rồi kiểm tra `SO_ERROR`.
- `EAGAIN`/`EWOULDBLOCK` là trạng thái tạm thời; `EINTR` là system call bị signal ngắt.
- `ECONNRESET`, `EPIPE`, `ECONNREFUSED` và `ETIMEDOUT` cần được xử lý theo vòng đời connection và semantics ứng dụng.
- `EMSGSIZE`, `EADDRINUSE`, `ENOBUFS` thường cần sửa kích thước/cấu hình hoặc giảm tải, không retry mù quáng.
- UDP `connect()` không thực hiện handshake và không chứng minh peer đang hoạt động.
- Kết hợp socket error, readiness, log ứng dụng và packet capture để tìm nguyên nhân thay vì suy luận từ một dấu hiệu đơn lẻ.
