# Event Loop và I/O không chặn

Trong module `NETWORK_PROTOCOL_TCP_UDP`, ta tìm hiểu TCP truyền một luồng byte có kết nối và UDP chuyển các datagram độc lập. Một máy chủ mạng thường phải giữ nhiều socket đang chờ dữ liệu, chờ kết nối mới hoặc chờ ghi phản hồi. Nếu mỗi thao tác I/O đều chặn một luồng riêng, số lượng thread có thể tăng nhanh theo số client. **Event loop** kết hợp socket **non-blocking** và cơ chế theo dõi trạng thái sẵn sàng I/O để một luồng điều phối nhiều socket.

Mô hình này đặc biệt hữu ích với dịch vụ có nhiều kết nối đồng thời nhưng phần lớn thời gian dành cho việc chờ mạng. Event loop không làm cho dữ liệu tự đến nhanh hơn; nó giảm số luồng phải chờ I/O và cho phép ứng dụng chuyển sang xử lý socket khác trong lúc socket hiện tại chưa sẵn sàng. Để dùng đúng, cần hiểu readiness, thao tác đọc/ghi từng phần, buffer, backpressure, framing TCP và cách xử lý datagram UDP.

## 1. I/O blocking và non-blocking

Với socket blocking, một lời gọi như `accept()`, `recv()` hoặc `send()` có thể giữ luồng hiện tại chờ cho đến khi thao tác có thể tiến hành, hoàn tất một phần hoặc gặp lỗi. Cách này đơn giản khi mỗi kết nối có thread riêng, nhưng một thread bị giữ trong lúc chờ không thể xử lý công việc khác.

Với socket non-blocking, lời gọi I/O trả về ngay nếu hiện tại không thể tiến hành mà không chờ. Trên Python, tình huống đó thường được biểu diễn bằng `BlockingIOError`:

```python
sock.setblocking(False)

try:
    data = sock.recv(4096)
except BlockingIOError:
    # Hiện chưa có dữ liệu đọc được; quay lại sau khi socket sẵn sàng.
    pass
```

Non-blocking không có nghĩa là mọi thao tác luôn thành công ngay. Một lần `recv()` có thể trả về ít byte hơn yêu cầu; `send()` có thể chỉ ghi được một phần; `accept()` có thể chưa có kết nối chờ. Ứng dụng cần lưu trạng thái còn dang dở và tiếp tục khi hệ điều hành báo socket sẵn sàng.

| Thuộc tính | Blocking I/O | Non-blocking I/O |
|---|---|---|
| Khi chưa sẵn sàng | Luồng thường chờ trong lời gọi I/O. | Lời gọi trả về ngay, thường với `BlockingIOError`/`EWOULDBLOCK`. |
| Cách điều phối nhiều socket | Thường dùng thread/process riêng hoặc một cơ chế multiplexing. | Có thể dùng một event loop theo dõi nhiều socket. |
| Quản lý trạng thái | Luồng thực thi giữ trạng thái qua call stack. | Ứng dụng cần lưu buffer, trạng thái giao thức và thao tác còn lại. |
| Độ phức tạp | Dễ viết hơn cho ví dụ nhỏ. | Cần xử lý partial read/write, readiness và backpressure cẩn thận. |

## 2. Event loop là gì?

Event loop là vòng lặp liên tục chờ các sự kiện, phân phối sự kiện cho handler tương ứng rồi quay lại chờ. Với mạng, sự kiện thường gồm:

- Listening socket sẵn sàng nhận kết nối mới.
- Socket TCP sẵn sàng đọc dữ liệu.
- Socket có thể ghi thêm dữ liệu mà không chặn.
- Socket đóng, lỗi hoặc có điều kiện đặc biệt cần xử lý.
- Timer hoặc deadline của một tác vụ đã đến hạn.

Một vòng lặp đơn giản:

```text
              +-------------------------+
              |       Event loop        |
              +------------+------------+
                           |
                  chờ sự kiện I/O
                           |
              +------------v------------+
              | Hệ điều hành báo socket  |
              | hoặc timer sẵn sàng     |
              +------------+------------+
                           |
              +------------v------------+
              | Chọn handler theo socket |
              | và loại sự kiện          |
              +------------+------------+
                           |
              +------------v------------+
              | Đọc/ghi phần có thể làm  |
              | cập nhật buffer/trạng thái|
              +------------+------------+
                           |
                           +------> chờ sự kiện tiếp theo
```

Event loop thường chạy trong một luồng. Khi socket A chưa có dữ liệu, loop có thể xử lý socket B, C hoặc timer. Khi A sẵn sàng, loop quay lại handler của A. Nhờ vậy, nhiều kết nối I/O-bound có thể được phục vụ mà không cần một thread cho mỗi kết nối.

Handler cần chạy ngắn và không gọi thao tác blocking lâu. Nếu một handler đọc file lớn theo cách blocking, chờ truy vấn cơ sở dữ liệu đồng bộ hoặc thực hiện phép tính CPU nặng, toàn bộ event loop có thể bị giữ lại và các socket khác phải chờ.

## 3. Readiness: socket sẵn sàng không có nghĩa là đã xong

Các API như `select()`, `poll()`, `epoll`, `kqueue` và Python `selectors` chủ yếu cung cấp mô hình **readiness**. Hệ điều hành báo rằng một thao tác trên socket có khả năng tiến hành mà không phải chờ lâu:

- **Readable:** có dữ liệu để đọc, peer đã đóng chiều gửi hoặc có điều kiện lỗi cần nhận biết.
- **Writable:** socket có khả năng nhận thêm dữ liệu ghi vào buffer gửi của hệ điều hành.
- **Acceptable:** listening socket có kết nối đang chờ được accept.

Readiness không cam kết một lần đọc sẽ trả đủ một thông điệp. Nó cũng không cam kết một lần ghi sẽ gửi hết buffer. Ứng dụng vẫn phải gọi `recv()`/`send()` và xử lý kết quả thực tế.

Ví dụ, khi socket báo writable, `send(data)` có thể chỉ ghi 1200 byte trong buffer 5000 byte. Phần còn lại phải được giữ trong hàng đợi của ứng dụng và gửi ở sự kiện writable tiếp theo. Tương tự, khi socket readable, `recv(4096)` có thể chỉ trả về 300 byte.

### Readiness khác completion

Readiness báo rằng thao tác có thể được thử mà không chặn; completion-based I/O báo rằng một thao tác I/O đã được hệ điều hành hoàn tất. `select`/`poll`/`epoll`/`kqueue` thường thuộc nhóm readiness. Windows I/O Completion Ports (IOCP) là ví dụ nổi bật của mô hình completion. Một số runtime như `asyncio` che giấu khác biệt nền tảng bằng API coroutine, nhưng cách triển khai bên dưới có thể khác nhau.

Không nên gọi mọi cơ chế I/O bất đồng bộ là cùng một loại. Khi chọn thư viện hoặc thiết kế hệ thống, cần biết API đang báo readiness hay completion để quản lý buffer và vòng đời thao tác đúng cách.

## 4. Multiplexing bằng `selectors` trong Python

Module chuẩn `selectors` cung cấp một API thống nhất để theo dõi nhiều socket. `DefaultSelector` chọn backend phù hợp với nền tảng, ví dụ epoll trên Linux hoặc kqueue trên một số hệ thống BSD/macOS; backend cụ thể phụ thuộc môi trường.

Các thành phần chính:

- `selector.register(fileobj, events, data)`: đăng ký socket và những sự kiện cần theo dõi.
- `selector.modify(fileobj, events, data)`: đổi sự kiện quan tâm hoặc trạng thái gắn với socket.
- `selector.unregister(fileobj)`: ngừng theo dõi socket.
- `selector.select(timeout)`: chờ đến khi có sự kiện hoặc timeout.
- `selectors.EVENT_READ` và `selectors.EVENT_WRITE`: các loại readiness thường dùng.

Chỉ nên đăng ký `EVENT_WRITE` khi ứng dụng thực sự còn dữ liệu cần gửi. Socket TCP thường luôn writable khi buffer gửi còn chỗ; nếu theo dõi writable liên tục, event loop có thể nhận sự kiện liên tiếp và tiêu tốn CPU dù không có việc cần làm.

## 5. TCP non-blocking: accept, đọc và ghi từng phần

Ví dụ sau là một TCP echo server dùng `selectors`. Listening socket và các connected socket đều được đặt non-blocking. Mỗi client có một buffer gửi riêng. Khi buffer có dữ liệu, server đăng ký writable; khi buffer vượt ngưỡng cao, server tạm dừng đọc để tránh tích lũy vô hạn.

```python
import selectors
import socket

HOST = "0.0.0.0"
PORT = 8080
HIGH_WATER = 256 * 1024
LOW_WATER = 64 * 1024
READ_SIZE = 64 * 1024

selector = selectors.DefaultSelector()

def close_client(conn):
    try:
        selector.unregister(conn)
    except (KeyError, ValueError):
        pass
    conn.close()

def update_interest(conn, state):
    # Peer đã đóng chiều gửi và server đã gửi hết dữ liệu đang đợi.
    if state["peer_eof"] and not state["out"]:
        close_client(conn)
        return

    events = 0
    if state["read_enabled"] and not state["peer_eof"]:
        events |= selectors.EVENT_READ
    if state["out"]:
        events |= selectors.EVENT_WRITE

    if events:
        selector.modify(conn, events, state)
    else:
        close_client(conn)

def accept_ready(listener):
    # Có thể có nhiều kết nối đang chờ; accept đến khi socket hết sẵn sàng.
    while True:
        try:
            conn, peer = listener.accept()
        except BlockingIOError:
            break

        conn.setblocking(False)
        state = {
            "peer": peer,
            "out": bytearray(),
            "peer_eof": False,
            "read_enabled": True,
        }
        selector.register(conn, selectors.EVENT_READ, state)
        print("accepted:", peer)

def service_client(conn, mask, state):
    if mask & selectors.EVENT_READ:
        try:
            chunk = conn.recv(READ_SIZE)
        except BlockingIOError:
            chunk = None
        except OSError as exc:
            print("read error:", state["peer"], exc)
            close_client(conn)
            return

        if chunk == b"":
            # EOF ở chiều gửi của peer; vẫn có thể còn dữ liệu phải trả về.
            state["peer_eof"] = True
            state["read_enabled"] = False
        elif chunk:
            state["out"].extend(chunk)
            if len(state["out"]) >= HIGH_WATER:
                state["read_enabled"] = False

    if mask & selectors.EVENT_WRITE and state["out"]:
        try:
            sent = conn.send(state["out"])
        except BlockingIOError:
            sent = None
        except OSError as exc:
            print("write error:", state["peer"], exc)
            close_client(conn)
            return

        if sent == 0:
            close_client(conn)
            return
        if sent:
            del state["out"][:sent]

    # Bật đọc lại khi hàng đợi giảm đủ thấp để tạo backpressure.
    if (not state["peer_eof"] and not state["read_enabled"]
            and len(state["out"]) <= LOW_WATER):
        state["read_enabled"] = True

    update_interest(conn, state)

try:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((HOST, PORT))
        listener.listen()
        listener.setblocking(False)
        selector.register(listener, selectors.EVENT_READ, None)
        print(f"Listening on {HOST}:{PORT}")

        while True:
            for key, mask in selector.select(timeout=1):
                if key.data is None:
                    accept_ready(key.fileobj)
                else:
                    service_client(key.fileobj, mask, key.data)
except KeyboardInterrupt:
    print("Stopping server")
finally:
    for key in list(selector.get_map().values()):
        try:
            selector.unregister(key.fileobj)
        except (KeyError, ValueError):
            pass
        key.fileobj.close()
    selector.close()
```

Đây là echo server minh họa cơ chế I/O, không phải một giao thức ứng dụng hoàn chỉnh. Nó trả lại byte nhận được và không phân tích thông điệp. Dịch vụ thật cần thêm framing, giới hạn thông điệp, xác thực, deadline và chính sách xử lý lỗi.

### Vì sao code phải lưu buffer gửi?

Giả sử handler cần gửi 5000 byte nhưng `send()` chỉ chấp nhận 1800 byte. Nếu bỏ phần còn lại, ứng dụng làm mất dữ liệu. Ví dụ trên giữ các byte chưa gửi trong `state["out"]`; khi socket writable lần tiếp theo, handler tiếp tục gửi từ đầu buffer.

Sau khi buffer rỗng, `update_interest()` bỏ `EVENT_WRITE`. Điều này tránh event loop liên tục nhận sự kiện writable khi không có dữ liệu. Nếu peer đã gửi EOF, server chờ gửi hết buffer rồi mới đóng connected socket.

### Vì sao cần backpressure?

Nếu client gửi nhanh hơn khả năng server ghi phản hồi hoặc xử lý dữ liệu, buffer có thể tăng không giới hạn và làm cạn bộ nhớ. Backpressure là cách giới hạn lượng dữ liệu đang chờ xử lý:

- Khi hàng đợi đạt `HIGH_WATER`, tạm dừng đăng ký `EVENT_READ` cho socket đó.
- Tiếp tục ghi dữ liệu khi socket writable.
- Khi hàng đợi giảm xuống dưới `LOW_WATER`, bật đọc trở lại.
- Giới hạn kích thước thông điệp và số kết nối để kiểm soát tổng bộ nhớ.

Hai ngưỡng khác nhau tạo hysteresis, tránh bật/tắt đọc liên tục khi buffer dao động quanh một giá trị. Backpressure ở ứng dụng cũng phối hợp với TCP flow control: khi ứng dụng không đọc, receive buffer của hệ điều hành có thể đầy và TCP điều chỉnh cửa sổ nhận để giảm tốc độ phía gửi.

## 6. TCP stream vẫn cần framing

Event loop chỉ cho biết socket có thể đọc hoặc ghi; nó không khôi phục ranh giới thông điệp ứng dụng. TCP vẫn là luồng byte:

- Một sự kiện readable có thể dẫn đến một phần thông điệp.
- Một lần `recv()` có thể trả về nhiều thông điệp.
- Một lần ghi ở client có thể được chia thành nhiều segment.
- Một lần ghi phản hồi có thể được gửi qua nhiều lần `send()`.

Vì vậy, mỗi kết nối TCP thường cần parser và buffer đầu vào riêng. Ví dụ, với giao thức length-prefix, state của client có thể chứa byte đầu vào, độ dài thông điệp đang chờ, buffer gửi và trạng thái đóng. Parser chỉ giao thông điệp cho ứng dụng khi đã có đủ số byte theo header độ dài.

Không nên chờ một sự kiện PSH, một segment hoặc một lần gọi `recv()` để xác định thông điệp hoàn chỉnh. Ranh giới phải đến từ giao thức ứng dụng như độ dài cố định, delimiter hoặc length prefix.

## 7. UDP non-blocking trong event loop

UDP không có `accept()` hoặc connected socket riêng cho từng client theo mô hình TCP. Một UDP socket có thể bind vào cổng, nhận datagram từ nhiều peer bằng `recvfrom()` và trả lời bằng `sendto()`. Event loop đăng ký socket UDP với `EVENT_READ`; khi có datagram, handler đọc một đơn vị datagram cùng địa chỉ nguồn.

Ví dụ tối giản:

```python
import selectors
import socket

selector = selectors.DefaultSelector()
udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
udp.bind(("0.0.0.0", 9000))
udp.setblocking(False)
selector.register(udp, selectors.EVENT_READ)

try:
    while True:
        for key, mask in selector.select(timeout=1):
            if mask & selectors.EVENT_READ:
                # Mỗi lần recvfrom lấy một datagram.
                while True:
                    try:
                        data, peer = udp.recvfrom(4096)
                    except BlockingIOError:
                        break

                    print("datagram from", peer, data)
                    udp.sendto(b"ACK", peer)
finally:
    selector.unregister(udp)
    udp.close()
    selector.close()
```

Với UDP, mỗi `recvfrom()` nhận một datagram; nếu buffer quá nhỏ, payload có thể bị cắt và phần còn lại của datagram không được trả tiếp trong lần đọc sau. Ứng dụng phải chọn buffer phù hợp và kiểm tra truncation nếu giao thức yêu cầu.

Ví dụ gửi phản hồi ngay để minh họa. Trong server chịu tải lớn, `sendto()` trên socket non-blocking cũng có thể báo `BlockingIOError` khi tài nguyên gửi tạm thời không sẵn sàng. Khi đó, ứng dụng cần quyết định có xếp hàng datagram để thử gửi sau, giới hạn queue hay bỏ datagram theo chính sách. Không nên để một hàng đợi UDP tăng không giới hạn.

UDP không có ACK, retransmission, thứ tự hoặc congestion control tích hợp. Event loop không bổ sung các chức năng đó. Nếu ứng dụng cần độ tin cậy, nó phải thiết kế message ID, ACK/NACK, timeout, chống trùng và điều khiển tốc độ ở tầng ứng dụng.

## 8. `asyncio`: event loop ở mức API ứng dụng

Python `asyncio` cung cấp event loop và coroutine để viết I/O bất đồng bộ. Thay vì tự đăng ký socket với selector, ứng dụng có thể dùng stream API như `asyncio.start_server()`, `StreamReader` và `StreamWriter`.

```python
import asyncio

async def handle_client(reader, writer):
    peer = writer.get_extra_info("peername")
    print("connected:", peer)

    try:
        while True:
            # Ví dụ framing theo dòng; readline có thể chờ dữ liệu bất đồng bộ.
            line = await asyncio.wait_for(reader.readline(), timeout=30)
            if not line:  # EOF
                break

            writer.write(b"OK: " + line)
            await writer.drain()
    except asyncio.TimeoutError:
        print("timeout:", peer)
    except (ConnectionError, OSError) as exc:
        print("connection error:", peer, exc)
    finally:
        writer.close()
        await writer.wait_closed()
        print("closed:", peer)

async def main():
    server = await asyncio.start_server(
        handle_client,
        host="0.0.0.0",
        port=8080,
        limit=64 * 1024,
    )
    async with server:
        await server.serve_forever()

asyncio.run(main())
```

Trong coroutine, `await` nhường quyền điều khiển cho event loop khi thao tác chưa hoàn tất. Loop có thể chạy coroutine khác trong lúc chờ socket. `writer.drain()` tạo điểm backpressure cho buffer ghi: coroutine có thể tạm dừng nếu buffer vượt ngưỡng cao cho đến khi dữ liệu được xả đủ.

`reader.readline()` là framing theo newline. Nếu giao thức dùng length-prefix hoặc binary frame, cần viết parser tương ứng và giới hạn độ dài trước khi cấp phát buffer. Tham số `limit` của stream reader cũng giúp giới hạn buffer nội bộ, nhưng ứng dụng vẫn phải thiết kế giới hạn cho từng thông điệp và tổng trạng thái kết nối.

### `await` không làm mọi hàm trở thành bất đồng bộ

Một hàm đồng bộ blocking được gọi bên trong coroutine vẫn chặn event loop. Ví dụ, gọi `time.sleep(5)`, truy vấn database đồng bộ hoặc đọc file lớn đồng bộ sẽ ngăn các coroutine khác chạy trong khoảng thời gian đó.

Với thao tác blocking cần giữ lại, có thể đưa chúng sang thread executor hoặc dùng thư viện bất đồng bộ tương ứng. Với tác vụ CPU-bound nặng, thường cần process pool hoặc worker riêng. Không nên dùng `await` như một cách trang trí cho hàm đồng bộ.

## 9. Concurrency không đồng nghĩa với parallelism

Event loop cho phép nhiều tác vụ cùng tiến triển bằng cách luân phiên xử lý khi tác vụ chờ I/O. Đây là concurrency. Nếu event loop chạy trên một thread, các đoạn code Python thông thường trong loop vẫn thực thi lần lượt trên thread đó.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Concurrency | Nhiều tác vụ có tiến triển trong cùng khoảng thời gian; CPU chuyển giữa chúng khi một tác vụ chờ. | Một event loop điều phối hàng nghìn socket I/O-bound. |
| Parallelism | Nhiều tác vụ thực sự chạy đồng thời trên các lõi CPU hoặc worker khác nhau. | Nhiều process xử lý ảnh trên các lõi CPU khác nhau. |
| Asynchronous I/O | API cho phép chờ I/O mà không giữ luồng điều phối ở trạng thái blocking. | `await reader.read()` hoặc socket non-blocking + selector. |

Event loop phù hợp với tải I/O-bound như kết nối mạng, proxy, chat hoặc API server có nhiều thời gian chờ. Với mã hóa ảnh, nén dữ liệu hoặc tính toán CPU kéo dài, hãy tách công việc sang worker để không làm loop mất khả năng phản hồi.

## 10. Fairness và tránh một kết nối chiếm event loop

Một socket có thể luôn readable khi peer gửi dữ liệu liên tục. Nếu handler xử lý vô hạn dữ liệu của socket đó trước khi quay lại selector, các socket khác có thể bị đói (starvation).

Một số cách giữ fairness:

- Mỗi lần xử lý chỉ đọc/ghi một lượng byte giới hạn rồi quay lại event loop.
- Giới hạn số thông điệp hoặc thời gian CPU cho mỗi lượt handler.
- Dùng queue hữu hạn và backpressure để không nhận nhiều dữ liệu hơn khả năng xử lý.
- Đưa tác vụ CPU-bound hoặc blocking ra khỏi loop.
- Đặt deadline cho kết nối và yêu cầu, không chỉ timeout cho từng lần đọc.

Ví dụ TCP selector ở trên xử lý một lần `recv()` và một lần `send()` cho mỗi sự kiện, sau đó trả lại quyền điều phối cho loop. Listening socket được accept lặp cho đến khi `BlockingIOError` để lấy hết kết nối đang chờ. Với backend edge-triggered, cần đọc/accept đến khi gặp `EAGAIN`/`EWOULDBLOCK`; nếu chỉ xử lý một lần mà không drain, ứng dụng có thể không nhận được edge mới cho dữ liệu còn lại.

## 11. Timer, timeout và deadline

Event loop thường quản lý timer cùng sự kiện socket. Timer có thể dùng để:

- Đóng kết nối idle sau một khoảng không hoạt động.
- Giới hạn thời gian hoàn thành một request.
- Gửi heartbeat ở tầng ứng dụng.
- Hủy tác vụ đã vượt deadline.
- Thực hiện retry theo chính sách của ứng dụng.

Cần phân biệt timeout của một thao tác với deadline tổng thể. Nếu mỗi lần đọc có timeout 30 giây, client có thể gửi một byte sau mỗi 29 giây và giữ kết nối lâu hơn nhiều so với 30 giây. Nếu yêu cầu phải hoàn tất trong tối đa 60 giây, ứng dụng cần lưu thời điểm bắt đầu/deadline và kiểm tra ở từng bước.

Timer callback cũng cần chạy ngắn. Một callback tính toán lâu sẽ chặn việc xử lý socket khác. Với `asyncio`, có thể dùng `asyncio.timeout()` hoặc `asyncio.wait_for()` để đặt giới hạn cho một thao tác/coroutine; cần chọn phạm vi timeout phù hợp với giao thức.

## 12. Backpressure ở các tầng

Backpressure là tín hiệu hoặc cơ chế làm chậm nguồn gửi khi phía nhận không thể xử lý nhanh bằng tốc độ dữ liệu đến. Có thể có backpressure ở nhiều tầng:

| Tầng | Cơ chế | Tác dụng |
|---|---|---|
| TCP | Receive window / flow control | Giới hạn lượng byte người gửi có thể truyền mà chưa được ứng dụng nhận tiêu thụ. |
| TCP | Congestion control | Điều chỉnh tốc độ gửi theo tín hiệu tắc nghẽn của mạng. |
| Socket/API | Kernel send/receive buffer | Đệm dữ liệu trong giới hạn của hệ điều hành. |
| Event loop | Tắt tạm `EVENT_READ`, giới hạn queue và buffer | Không nhận thêm dữ liệu khi ứng dụng đã có quá nhiều dữ liệu chờ xử lý. |
| Ứng dụng | Queue hữu hạn, quota, phản hồi quá tải | Điều tiết công việc và bảo vệ dịch vụ phụ trợ. |

Các cơ chế này bổ sung cho nhau. TCP flow control không thay thế giới hạn queue ở ứng dụng; một peer vẫn có thể gửi dữ liệu hợp lệ đủ nhanh để ứng dụng tích lũy nhiều công việc. Ngược lại, chỉ tắt đọc ở ứng dụng không giải quyết tắc nghẽn mạng do gửi quá mức.

Với UDP, không có receive window hoặc congestion control tích hợp tương đương TCP. Ứng dụng cần giới hạn tốc độ nhận/xử lý, kích thước queue và phản ứng với loss/RTT nếu giao thức chạy trên mạng dùng chung.

## 13. Chọn mô hình I/O phù hợp

| Mô hình | Phù hợp khi | Điểm cần cân nhắc |
|---|---|---|
| Blocking socket + thread cho mỗi kết nối | Số kết nối vừa phải, code đơn giản, mỗi handler dễ viết tuần tự. | Thread và stack memory tăng theo kết nối; phải đặt timeout và giới hạn số thread. |
| Thread pool | Muốn giới hạn worker và tái sử dụng thread. | Cần queue hữu hạn; tác vụ chờ lâu có thể chiếm hết worker. |
| Non-blocking socket + selector | Muốn tự kiểm soát readiness, buffer và trạng thái nhiều socket. | Code phức tạp hơn; phải xử lý partial I/O và vòng đời đăng ký. |
| Asyncio hoặc runtime async tương tự | Ứng dụng có nhiều I/O-bound task và thư viện async phù hợp. | Một hàm blocking có thể chặn loop; cần quản lý cancellation và backpressure. |
| Completion-based I/O | Hệ thống cần tận dụng API hoàn tất I/O ở nền tảng tương ứng. | Mô hình lập trình và vòng đời buffer khác readiness; cần thư viện/runtime phù hợp. |

Không có một ngưỡng số kết nối cố định để quyết định phải dùng event loop. Hãy đo số socket đồng thời, thời gian chờ I/O, CPU, bộ nhớ, latency p95/p99 và mức độ phức tạp mà nhóm có thể vận hành. Với ứng dụng nhỏ, blocking socket có thể dễ bảo trì hơn; với nhiều kết nối chờ I/O, event loop có thể giảm chi phí thread.

## 14. Quan sát event loop và socket readiness

Trên Linux, có thể kiểm tra listening socket, kết nối và hàng đợi socket bằng `ss`:

```bash
# Listening TCP sockets
sudo ss -lntp

# Các kết nối TCP đã thiết lập
sudo ss -ntp state established

# Thống kê socket tổng quan
ss -s
```

Để xem lưu lượng của một kết nối, dùng Wireshark hoặc tcpdump:

```bash
sudo tcpdump -ni any 'tcp port 8080'
```

Wireshark filter:

```text
tcp.port == 8080
tcp.flags.syn == 1
tcp.analysis.retransmission
```

Packet capture cho biết gói tin đã xuất hiện trên giao diện capture; nó không cho biết event loop đã xử lý callback lúc nào. Hãy kết hợp timestamp trong log, độ dài queue, thời gian xử lý handler và trạng thái socket để xác định loop có bị chặn hay không.

Các chỉ số ứng dụng nên theo dõi:

- Số kết nối đang mở và số kết nối đang chờ xử lý.
- Số byte trong buffer đọc/ghi và độ dài các queue.
- Thời gian chờ trong selector và thời gian xử lý mỗi handler.
- Số lần `BlockingIOError`, lỗi socket, timeout và kết nối bị đóng.
- Latency p50/p95/p99, throughput và tỷ lệ lỗi.
- CPU event loop và thời gian callback dài nhất.

## 15. Chẩn đoán khi event loop bị chậm hoặc kết nối treo

Giả sử nhiều client kết nối được nhưng phản hồi chậm, hãy kiểm tra theo thứ tự:

1. **Tìm callback blocking:** rà soát handler xem có gọi `time.sleep()`, thao tác file/database đồng bộ hoặc thư viện blocking không.
2. **Đo thời gian handler:** ghi thời điểm bắt đầu/kết thúc callback và xác định callback nào chạy lâu bất thường.
3. **Kiểm tra queue:** xem buffer ghi, queue tác vụ và số kết nối đang chờ có tăng liên tục không.
4. **Kiểm tra interest mask:** socket có bị đăng ký `EVENT_WRITE` liên tục dù không có dữ liệu chờ không? Socket có bị quên bật lại `EVENT_READ` sau backpressure không?
5. **Kiểm tra partial I/O:** ứng dụng có giữ lại byte chưa gửi và tiếp tục gửi khi writable không? Có xử lý `BlockingIOError` như trạng thái tạm thời không?
6. **Kiểm tra framing:** handler có chờ một thông điệp hoàn chỉnh mà peer chưa gửi đủ không? Có giới hạn kích thước và deadline không?
7. **Kiểm tra fairness:** một socket có gửi dữ liệu liên tục và chiếm phần lớn thời gian loop không? Có quota xử lý cho mỗi lượt không?
8. **Đối chiếu mạng:** kiểm tra retransmission, RTT, loss và cửa sổ TCP để phân biệt loop chậm với đường truyền chậm.

Nếu mọi socket đều phản hồi chậm cùng lúc, một callback blocking hoặc tác vụ CPU nặng có thể đang giữ event loop. Nếu chỉ một kết nối bị chậm, kiểm tra trạng thái buffer, peer, framing và chất lượng đường truyền của kết nối đó.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Non-blocking nghĩa là thao tác đọc/ghi luôn hoàn tất ngay. | Lời gọi có thể trả `BlockingIOError`, đọc ít byte hoặc ghi một phần; cần thử lại khi socket sẵn sàng. |
| Readable nghĩa là đã nhận đủ một thông điệp. | Readable chỉ báo có thể đọc; TCP vẫn là luồng byte và cần framing. |
| Writable nghĩa là có thể gửi hết mọi dữ liệu. | `send()` có thể ghi một phần; giữ phần còn lại trong output buffer. |
| Event loop tự chạy nhiều tác vụ CPU song song. | Một loop trên một thread chủ yếu tạo concurrency; CPU-bound work cần worker riêng. |
| Chỉ cần đăng ký EVENT_WRITE một lần cho mọi socket. | Socket thường luôn writable khi buffer còn chỗ; chỉ đăng ký khi có dữ liệu đang chờ gửi. |
| Async function không thể chặn event loop. | Gọi hàm đồng bộ blocking bên trong coroutine vẫn chặn loop. |
| TCP event loop không cần buffer riêng cho mỗi client. | Mỗi kết nối cần trạng thái parser và buffer đọc/ghi riêng. |
| UDP trong event loop tự có ACK và retransmission. | UDP vẫn không có reliability tích hợp; event loop chỉ điều phối I/O. |
| Tăng số event loop luôn làm server nhanh hơn. | Cần đo bottleneck; nhiều loop có thể tăng chi phí đồng bộ và chuyển dữ liệu. |

## 17. Ghi nhớ

- Socket blocking có thể giữ luồng chờ I/O; socket non-blocking trả về ngay khi chưa thể tiến hành.
- Event loop chờ readiness hoặc completion tùy API, rồi phân phối công việc cho handler.
- Readiness không có nghĩa là đã đọc/ghi xong; partial read/write và `BlockingIOError` là tình huống bình thường.
- TCP cần buffer và framing riêng cho mỗi kết nối; một lần `recv()` không tương ứng một thông điệp.
- Chỉ theo dõi `EVENT_WRITE` khi còn dữ liệu cần gửi; giữ output buffer cho đến khi gửi hết.
- Backpressure, high/low watermarks và queue hữu hạn giúp tránh cạn bộ nhớ.
- UDP event loop nhận từng datagram bằng `recvfrom()`; UDP không tự thêm ACK, thứ tự hay retransmission.
- Event loop phù hợp với nhiều tác vụ I/O-bound; công việc blocking và CPU-bound cần được đưa ra worker phù hợp.
- Theo dõi fairness, timer, deadline, queue, callback duration và socket state để chẩn đoán loop chậm.

Event Loop và I/O không chặn giúp một luồng điều phối nhiều socket bằng cách chỉ làm việc khi thao tác có khả năng tiến hành. Muốn hệ thống ổn định, ứng dụng phải quản lý partial I/O, buffer, framing, backpressure và deadline; đồng thời giữ handler ngắn để một kết nối không làm chậm tất cả kết nối còn lại.
