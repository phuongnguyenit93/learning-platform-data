# Vòng lặp accept và xử lý từng kết nối

Trong module `NETWORK_PROTOCOL_TCP_UDP`, ta tìm hiểu TCP truyền một luồng byte có kết nối và UDP chuyển các datagram độc lập. Với TCP, máy chủ thường tạo socket, gắn vào địa chỉ/cổng bằng `bind()`, gọi `listen()` rồi lặp `accept()` để nhận kết nối mới. Mỗi lần `accept()` thành công, hệ điều hành trả về một socket kết nối riêng để ứng dụng trao đổi dữ liệu với client đó.

Một máy chủ có thể xử lý từng kết nối tuần tự hoặc phục vụ nhiều kết nối đồng thời bằng thread, process hay event loop. Cách tổ chức vòng lặp ảnh hưởng trực tiếp đến khả năng đáp ứng, mức sử dụng tài nguyên và cách xử lý lỗi. Bài học này đi qua vòng lặp accept cơ bản, cách quản lý vòng đời socket kết nối, cách đọc luồng byte đúng cách, và các lựa chọn khi cần phục vụ nhiều client.

## 1. Listening socket và connected socket

Máy chủ TCP thường giữ một **listening socket** để chờ client. Socket này được tạo bằng `socket()`, gắn địa chỉ/cổng bằng `bind()` và chuyển sang trạng thái chờ kết nối bằng `listen()`.

Khi client kết nối, `accept()` lấy một kết nối đang chờ và trả về:

- **Connected socket:** socket mới dùng để gửi và nhận dữ liệu với client vừa được chấp nhận.
- **Peer address:** địa chỉ IP và cổng nguồn của client.

Listening socket vẫn mở và tiếp tục chờ client tiếp theo. Nó không bị biến thành connected socket và cũng không dùng để trao đổi dữ liệu thông thường với client đã được accept.

```text
                         TCP server
                 +------------------------+
Client A ------->| listening socket       |
Client B ------->| bind :8080, listen()    |
Client C ------->|          |             |
                 +----------|-------------+
                            | accept()
              +-------------+-------------+
              |             |             |
          socket A      socket B      socket C
          dữ liệu A     dữ liệu B     dữ liệu C
```

Một kết nối TCP được phân biệt bằng địa chỉ IP và cổng ở cả hai đầu cùng giao thức TCP. Vì vậy, một máy chủ có thể lắng nghe trên một cổng như TCP `8080` và đồng thời duy trì nhiều connected socket đến các client khác nhau.

## 2. Vòng lặp accept cơ bản

Vòng lặp accept điển hình có các bước:

1. Tạo socket TCP.
2. Bind vào địa chỉ IP và cổng cục bộ.
3. Gọi `listen()` để nhận kết nối đến.
4. Lặp gọi `accept()`.
5. Với mỗi connected socket, đọc yêu cầu, xử lý và gửi phản hồi.
6. Đóng connected socket khi hoàn tất client đó; giữ listening socket để nhận client tiếp theo.

Ví dụ tối giản bằng Python:

```python
import socket

HOST = "0.0.0.0"
PORT = 8080

def handle_client(conn, peer):
    print("Client connected:", peer)
    try:
        data = conn.recv(4096)
        if data:
            print("Received:", data)
            conn.sendall(b"OK: " + data)
    finally:
        conn.close()
        print("Client closed:", peer)

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(64)
    print(f"Listening on {HOST}:{PORT}")

    while True:
        conn, peer = listener.accept()
        handle_client(conn, peer)
```

`accept()` thường là lời gọi blocking: nếu chưa có kết nối sẵn sàng, luồng thực thi chờ. Khi có kết nối, nó trả về socket mới và địa chỉ peer. Sau đó chương trình gọi `handle_client()` để phục vụ client đó.

Đây là server **tuần tự**. Trong lúc `handle_client()` đang đọc hoặc xử lý một client, vòng lặp chưa gọi `accept()` lại. Client khác có thể hoàn tất TCP handshake và chờ trong hàng đợi của hệ điều hành, nhưng ứng dụng chưa lấy kết nối đó ra để xử lý. Nếu client hiện tại giữ kết nối lâu hoặc không gửi dữ liệu, các client khác có thể phải chờ.

Ví dụ trên cũng chỉ đọc một lần bằng `recv(4096)`. Với TCP, một lần `recv()` có thể trả về ít byte hơn số byte yêu cầu; ứng dụng thật cần framing và vòng lặp đọc phù hợp với giao thức của mình.

## 3. Xử lý dữ liệu của một kết nối TCP

TCP cung cấp luồng byte, không bảo toàn ranh giới giữa các lần `send()` của client. Một lần ghi có thể được chia thành nhiều segment; nhiều lần ghi có thể được gộp; một lần `recv()` có thể trả về một phần thông điệp hoặc dữ liệu của nhiều thông điệp.

Vì vậy, hàm xử lý client cần biết giao thức ứng dụng định nghĩa ranh giới thông điệp thế nào. Ví dụ sau dùng giao thức văn bản theo dòng: mỗi thông điệp kết thúc bằng byte newline (`\n`). Hàm giữ lại dữ liệu chưa đủ một dòng trong buffer và xử lý tất cả dòng hoàn chỉnh đã nhận được.

```python
import socket

MAX_LINE_SIZE = 8192

def handle_client(conn, peer):
    buffer = bytearray()
    conn.settimeout(30)
    print("Client connected:", peer)

    try:
        while True:
            chunk = conn.recv(4096)

            # recv() trả bytes rỗng trên TCP nghĩa là peer đã đóng chiều gửi.
            if not chunk:
                if buffer:
                    print("Incomplete final line from", peer)
                break

            buffer.extend(chunk)

            while True:
                newline = buffer.find(b"\n")
                if newline < 0:
                    break

                line = bytes(buffer[:newline])
                del buffer[:newline + 1]

                response = b"OK: " + line + b"\n"
                conn.sendall(response)

            if len(buffer) > MAX_LINE_SIZE:
                raise ValueError("Line exceeds protocol limit")

    except socket.timeout:
        print("Client timed out:", peer)
    except (ConnectionResetError, BrokenPipeError, OSError) as exc:
        print("Connection error from", peer, exc)
    except ValueError as exc:
        print("Protocol error from", peer, exc)
    finally:
        conn.close()
        print("Client closed:", peer)
```

`sendall()` cố gắng gửi hết buffer được cung cấp hoặc báo lỗi. Nó không bảo đảm toàn bộ phản hồi đi trong một TCP segment. Tương tự, phía nhận vẫn phải tích lũy byte và phân tích framing.

`settimeout(30)` giới hạn thời gian chờ cho từng thao tác socket blocking trong ví dụ này. Đây không phải deadline tổng thể của cả phiên; nếu cần giới hạn tổng thời gian xử lý, ứng dụng phải tự theo dõi deadline. Timeout giúp một client im lặng không giữ tài nguyên vô thời hạn.

## 4. Vì sao server tuần tự có giới hạn?

Trong server tuần tự, vòng lặp không gọi `accept()` tiếp cho đến khi xử lý xong client hiện tại. Điều này dễ viết và dễ debug, nhưng một kết nối chậm có thể chặn tất cả client khác.

Giả sử client A kết nối rồi gửi một byte mỗi phút. Nếu handler chờ đọc đủ thông điệp mà không có timeout hoặc deadline, client B và C có thể đã kết nối nhưng phải chờ lâu trước khi server xử lý chúng.

Các giới hạn thường gặp:

- **Một client chiếm luồng xử lý:** đọc dữ liệu, xử lý nghiệp vụ hoặc ghi phản hồi có thể chặn việc accept client khác.
- **Thông lượng thấp:** các kết nối được phục vụ nối tiếp, kể cả khi một số kết nối chỉ đang chờ I/O.
- **Dễ bị giữ tài nguyên:** client không gửi đủ dữ liệu hoặc không đóng kết nối có thể giữ socket và bộ nhớ.
- **Khả năng mở rộng hạn chế:** thời gian chờ tăng khi số client đồng thời tăng.

Server tuần tự vẫn phù hợp với công cụ nội bộ, dịch vụ thử nghiệm, giao thức chỉ có một client tại một thời điểm hoặc tác vụ đơn giản có thời gian xử lý ngắn. Với dịch vụ nhiều client, nên chọn mô hình đồng thời và giới hạn tài nguyên rõ ràng.

## 5. Phục vụ nhiều kết nối bằng thread

Một cách dễ hiểu là tạo một thread cho mỗi connected socket. Vòng lặp chính tiếp tục accept client mới; thread riêng xử lý dữ liệu của từng client.

```python
import socket
from threading import Thread

HOST = "0.0.0.0"
PORT = 8080

def handle_client(conn, peer):
    with conn:
        conn.settimeout(30)
        print("Client connected:", peer)
        try:
            while True:
                data = conn.recv(4096)
                if not data:
                    break
                conn.sendall(b"OK: " + data)
        except (socket.timeout, ConnectionResetError, OSError) as exc:
            print("Client error:", peer, exc)
        print("Client finished:", peer)

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(64)

    while True:
        conn, peer = listener.accept()
        worker = Thread(target=handle_client, args=(conn, peer), daemon=True)
        worker.start()
```

Ưu điểm của mô hình này là client đang chờ dữ liệu không ngăn luồng chính nhận client mới. Cấu trúc handler cũng tương tự server tuần tự nên dễ chuyển đổi.

Tuy nhiên, tạo thread không giới hạn có thể làm cạn bộ nhớ, file descriptor hoặc tài nguyên lập lịch khi có quá nhiều kết nối. `daemon=True` khiến thread không giữ tiến trình sống khi chương trình thoát; điều này tiện cho ví dụ nhưng không thay thế quy trình shutdown có trật tự. Server thực tế cần giới hạn số kết nối/thread, đặt timeout, giới hạn buffer và có chính sách từ chối hoặc trì hoãn client mới khi quá tải.

## 6. Dùng thread pool và giới hạn số kết nối đang được xử lý

Thread pool tái sử dụng một nhóm worker thay vì tạo thread mới cho từng kết nối. Có thể kết hợp semaphore để giới hạn số connected socket đã được accept nhưng chưa xử lý xong. Khi đủ slot, luồng accept chờ trước khi nhận thêm kết nối; các kết nối mới sẽ chờ trong hàng đợi của hệ điều hành theo giới hạn backlog.

Ví dụ minh họa với giới hạn 32 kết nối đang được xử lý:

```python
import socket
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore

HOST = "0.0.0.0"
PORT = 8080
MAX_CLIENTS = 32

def handle_client(conn, peer, slots):
    try:
        with conn:
            conn.settimeout(30)
            print("Client:", peer)
            while True:
                data = conn.recv(4096)
                if not data:
                    break
                conn.sendall(b"OK: " + data)
    except (socket.timeout, ConnectionResetError, OSError) as exc:
        print("Client error:", peer, exc)
    finally:
        slots.release()

slots = BoundedSemaphore(MAX_CLIENTS)

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(64)

    with ThreadPoolExecutor(max_workers=MAX_CLIENTS) as pool:
        while True:
            slots.acquire()
            try:
                conn, peer = listener.accept()
            except BaseException:
                slots.release()
                raise

            try:
                pool.submit(handle_client, conn, peer, slots)
            except BaseException:
                conn.close()
                slots.release()
                raise
```

Semaphore được lấy trước khi `accept()`, nên server không accept thêm kết nối khi đã có 32 client đang chạy hoặc chờ xử lý. Nếu `accept()` hoặc `submit()` thất bại, code trả lại slot; nếu handler kết thúc, khối `finally` trả slot. Đây là ví dụ minh họa kiểm soát số kết nối; server production còn cần cơ chế dừng accept, đóng listener, chờ worker trong thời hạn và xử lý các lỗi hệ thống theo chính sách riêng.

Một điểm cần phân biệt: `MAX_CLIENTS` trong ví dụ giới hạn số connected socket được giao cho pool; `listen(64)` đặt gợi ý backlog cho hàng đợi kết nối chờ được accept. Hai giá trị phục vụ hai mục đích khác nhau.

## 7. Event loop và I/O bất đồng bộ

Với nhiều kết nối chủ yếu chờ I/O, tạo một thread cho mỗi client có thể tốn tài nguyên. Event loop dùng socket non-blocking và cơ chế multiplexing I/O của hệ điều hành để theo dõi nhiều socket trong một hoặc một số ít luồng.

Một event loop thường:

1. Theo dõi listening socket để biết khi có kết nối mới.
2. Khi socket sẵn sàng, gọi `accept()` để lấy connected socket.
3. Đăng ký socket mới vào bộ theo dõi sự kiện đọc/ghi.
4. Khi có dữ liệu, đọc phần byte sẵn sàng và cập nhật buffer/parser của kết nối đó.
5. Khi có thể ghi, gửi phần dữ liệu còn lại; nếu send chỉ ghi được một phần, giữ phần còn lại cho lần tiếp theo.
6. Khi peer đóng hoặc có lỗi, hủy đăng ký và giải phóng socket cùng trạng thái liên quan.

Trong Python, có thể dùng `selectors` hoặc `asyncio`. Với `asyncio`, `asyncio.start_server()` quản lý listening socket và gọi coroutine xử lý cho mỗi kết nối:

```python
import asyncio

async def handle_client(reader, writer):
    peer = writer.get_extra_info("peername")
    print("Client connected:", peer)

    try:
        while True:
            # Giao thức ví dụ: mỗi thông điệp kết thúc bằng newline.
            line = await asyncio.wait_for(reader.readline(), timeout=30)
            if not line:
                break
            writer.write(b"OK: " + line)
            await writer.drain()
    except asyncio.TimeoutError:
        print("Client timed out:", peer)
    finally:
        writer.close()
        await writer.wait_closed()
        print("Client closed:", peer)

async def main():
    server = await asyncio.start_server(handle_client, "0.0.0.0", 8080)
    async with server:
        await server.serve_forever()

asyncio.run(main())
```

`reader.readline()` thực hiện framing theo dòng; `wait_for()` đặt timeout cho thao tác đọc; `writer.drain()` tạo điểm chờ khi buffer ghi cần được xả theo cơ chế flow control của asyncio. Khi dùng `asyncio`, không nên gọi hàm blocking lâu trong coroutine vì sẽ chặn event loop và làm chậm mọi kết nối đang được quản lý bởi loop đó.

Event loop không tự làm cho CPU-bound code chạy song song. Tác vụ tính toán nặng cần được đưa sang process pool, thread phù hợp hoặc hệ thống xử lý riêng để không chặn loop.

## 8. Backlog, hàng đợi accept và giới hạn tài nguyên

Tham số backlog truyền cho `listen()` gợi ý kích thước hàng đợi kết nối đang chờ ứng dụng accept. Hệ điều hành có thể áp giới hạn riêng hoặc diễn giải backlog theo cách triển khai của mình. Backlog không phải số client tối đa được phép tồn tại trong ứng dụng.

Phân biệt ba khái niệm:

| Thành phần | Vai trò |
|---|---|
| SYN queue | Theo dõi các yêu cầu kết nối đang trong quá trình handshake TCP, theo cách triển khai của hệ điều hành. |
| Accept queue/backlog | Giữ các kết nối đã hoàn tất handshake đang chờ ứng dụng gọi `accept()`. |
| Số connected socket đang xử lý | Số client mà ứng dụng đã accept và đang giữ socket để phục vụ. |

Nếu server xử lý tuần tự và một client giữ kết nối lâu, accept queue có thể đầy. Kết nối mới có thể bị trì hoãn, bị từ chối hoặc thất bại tùy hệ điều hành và cấu hình. Tăng backlog có thể hấp thụ một đợt tăng kết nối ngắn, nhưng không sửa được handler chậm hoặc thiếu worker kéo dài.

Các giới hạn tài nguyên khác cần theo dõi:

- Số file descriptor/handle socket mà tiến trình được phép mở.
- Bộ nhớ cho socket buffer, parser buffer và dữ liệu ứng dụng.
- Số thread/process và chi phí chuyển ngữ cảnh.
- Số kết nối đồng thời và thời gian mỗi kết nối giữ tài nguyên.
- CPU, database connection pool và các dịch vụ phụ trợ mà handler cần gọi.

Đặt giới hạn kích thước thông điệp, timeout đọc/ghi, thời hạn tổng thể và số kết nối đồng thời. Khi quá tải, server cần từ chối hoặc trì hoãn có kiểm soát thay vì tiếp tục nhận công việc vượt khả năng.

## 9. Xử lý lỗi trong vòng lặp accept

Lời gọi `accept()` có thể thất bại vì nhiều nguyên nhân: listener đã bị đóng, lỗi hệ thống tạm thời, tài nguyên file descriptor cạn, hoặc kết nối đang chờ bị hủy trước khi được chấp nhận. Không nên coi mọi lỗi là lý do để lặp vô hạn ngay lập tức.

Một cấu trúc xử lý lỗi cơ bản:

```python
while running:
    try:
        conn, peer = listener.accept()
    except InterruptedError:
        continue
    except OSError as exc:
        if not running:
            break
        print("accept failed:", exc)
        # Tùy loại lỗi: ghi log, backoff, giải phóng tài nguyên,
        # hoặc kết thúc server nếu lỗi không thể phục hồi.
        break

    try:
        handle_client(conn, peer)
    except Exception as exc:
        print("handler failed:", peer, exc)
        conn.close()
```

Đây là khung minh họa; trong code thực tế cần tránh đóng socket hai lần theo những đường đi không nhất quán. Dùng context manager (`with conn:`) trong handler thường giúp giải phóng socket ngay cả khi xử lý phát sinh exception.

Các lỗi thường gặp ở handler:

- `socket.timeout`: client không gửi hoặc không nhận dữ liệu trong thời gian quy định.
- `ConnectionResetError`: peer hoặc thiết bị mạng reset kết nối.
- `BrokenPipeError`: ghi dữ liệu khi peer đã đóng hoặc reset chiều nhận.
- `OSError`: lỗi socket/hệ thống khác.
- Lỗi parser: thông điệp sai định dạng, vượt giới hạn hoặc không được hỗ trợ.

Không để một client lỗi làm dừng toàn bộ server. Bắt và xử lý lỗi tại ranh giới từng kết nối, ghi log đủ thông tin peer và trạng thái, sau đó giải phóng connected socket.

## 10. Đóng kết nối và dừng server có trật tự

Khi client gửi FIN, `recv()` trên TCP cuối cùng trả về `b""` sau khi dữ liệu đã được đọc hết. Đây là EOF theo chiều gửi của peer; server có thể vẫn gửi phản hồi nếu giao thức cho phép. Khi handler kết thúc, đóng connected socket để giải phóng tài nguyên và hoàn tất quá trình đóng TCP.

Khi dừng server, quy trình thường gồm:

1. Ngừng nhận công việc mới và ngừng accept kết nối mới.
2. Đóng listening socket để giải phóng cổng và làm vòng lặp accept thoát ra.
3. Cho các handler đang chạy hoàn tất trong một thời hạn nhất định.
4. Đóng hoặc hủy các kết nối còn lại theo chính sách shutdown.
5. Chờ thread/process/event loop kết thúc và giải phóng tài nguyên dùng chung.

Nếu cần bảo đảm peer đã xử lý thông điệp cuối cùng, server phải có ACK ở tầng ứng dụng trước khi đóng. TCP ACK chỉ xác nhận byte ở tầng vận chuyển; nó không chứng minh logic nghiệp vụ phía peer đã hoàn tất.

## 11. Quan sát vòng lặp accept bằng công cụ mạng

Trên Linux, xem socket TCP đang lắng nghe và các kết nối đã thiết lập:

```bash
# Listening sockets
sudo ss -lntp

# Established TCP connections
sudo ss -ntp state established

# Theo dõi socket và trạng thái theo thời gian
watch -n 1 'ss -lntp; ss -ntp state established'
```

Trên Windows PowerShell:

```powershell
# Socket TCP đang lắng nghe
Get-NetTCPConnection -State Listen

# Kết nối TCP đã thiết lập
Get-NetTCPConnection -State Established

# Xem PID sở hữu kết nối
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
```

Trong Wireshark, các filter hữu ích:

```text
tcp.flags.syn == 1
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.stream == 0
```

Chọn một kết nối và dùng **Follow → TCP Stream** để xem luồng byte sau khi tái lắp ghép. Có thể đối chiếu thời điểm SYN/SYN-ACK/ACK với lúc ứng dụng accept và thời điểm FIN/RST với lúc handler đóng hoặc gặp lỗi. Capture mạng không cho biết trực tiếp thread nào đang xử lý; hãy kết hợp timestamp, log ứng dụng và PID/socket state.

## 12. Chẩn đoán khi client kết nối được nhưng không nhận phản hồi

Giả sử client hoàn tất TCP handshake đến server, nhưng yêu cầu không được phản hồi. Hãy lần theo từng lớp:

1. **Kiểm tra listening socket:** xác nhận server bind đúng địa chỉ/cổng và đang listen trên giao diện mà client truy cập.
2. **Kiểm tra accept loop:** xem server có gọi `accept()` và có lấy được connected socket hay không. Nếu backlog tăng hoặc client chờ lâu, handler tuần tự có thể đang giữ vòng lặp.
3. **Kiểm tra handler:** ghi log lúc nhận peer, lúc đọc dữ liệu, lúc bắt đầu xử lý và lúc gửi phản hồi. Xác định handler đang chờ `recv()`, chờ dịch vụ phụ trợ hay bị exception.
4. **Kiểm tra framing:** client có gửi đủ delimiter/length prefix không? Server có đang chờ phần còn lại của một thông điệp chưa hoàn chỉnh không?
5. **Kiểm tra ghi phản hồi:** `sendall()` có hoàn tất hay lỗi? Client có tiếp tục đọc dữ liệu và có deadline phù hợp không?
6. **Kiểm tra tài nguyên:** số socket, thread, file descriptor, buffer và kết nối đến database có chạm giới hạn không?
7. **Đối chiếu packet capture:** handshake có hoàn tất không, dữ liệu có đến server không, server có gửi dữ liệu phản hồi không, có retransmission hoặc reset không?

Một handshake thành công chỉ chứng minh TCP đã thiết lập kết nối. Nó không chứng minh ứng dụng đã accept, đọc đủ yêu cầu hoặc xử lý xong. Phải đối chiếu socket state, log handler và gói dữ liệu hai chiều để tìm điểm bị dừng.

## 13. Chọn mô hình phục vụ kết nối

| Mô hình | Điểm mạnh | Giới hạn và trường hợp phù hợp |
|---|---|---|
| Tuần tự (một accept/handler tại một thời điểm) | Đơn giản, dễ debug, ít đồng bộ hóa. | Một client chậm chặn client khác; phù hợp tải nhỏ hoặc tác vụ ngắn. |
| Thread cho mỗi kết nối | Client có thể chờ I/O độc lập; dễ chuyển từ handler tuần tự. | Thread và bộ nhớ tăng theo số client; cần giới hạn kết nối và timeout. |
| Thread/process pool | Giới hạn worker, tái sử dụng tài nguyên và kiểm soát tải tốt hơn. | Cần quản lý hàng đợi, backpressure và vòng đời worker. |
| Event loop / async I/O | Phục vụ nhiều kết nối chờ I/O với ít thread. | Code phải bất đồng bộ; một tác vụ blocking có thể chặn toàn event loop. |

Không có mô hình tốt nhất cho mọi dịch vụ. Hãy đo số kết nối đồng thời, thời gian xử lý, tỷ lệ thời gian chờ I/O, CPU và bộ nhớ. Với tải I/O-bound, thread pool hoặc async I/O thường phù hợp; với tính toán CPU-bound, cần tách công việc tính toán khỏi luồng nhận kết nối.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `accept()` trả về listening socket. | `accept()` trả về connected socket riêng; listening socket tiếp tục nhận client mới. |
| `listen(64)` nghĩa là server chỉ phục vụ tối đa 64 client. | Backlog là gợi ý cho hàng đợi kết nối chờ accept; số client đang xử lý là giới hạn khác. |
| Gọi `accept()` một lần là đủ cho server. | Server thông thường cần vòng lặp accept để tiếp tục nhận kết nối mới. |
| Một server có một cổng thì chỉ có một kết nối TCP. | Nhiều kết nối có thể dùng cùng cổng server nhưng khác địa chỉ/cổng peer. |
| Một lần `recv()` nhận đúng một thông điệp. | TCP là luồng byte; ứng dụng phải tự framing và tích lũy dữ liệu. |
| Thread cho mỗi client có thể mở vô hạn. | Thread, socket và buffer đều tiêu tốn tài nguyên; cần giới hạn đồng thời. |
| Tăng backlog sẽ giải quyết mọi vấn đề quá tải. | Backlog chỉ hấp thụ kết nối chờ trong giới hạn; nó không tăng năng lực xử lý của handler. |
| TCP handshake thành công nghĩa là ứng dụng đã xử lý yêu cầu. | Handshake chỉ thiết lập kết nối; accept, đọc, xử lý và phản hồi là các bước riêng. |

## 15. Ghi nhớ

- TCP server tạo listening socket bằng `socket()`, `bind()` và `listen()`.
- Vòng lặp `accept()` nhận từng kết nối; mỗi lần thành công trả về connected socket và địa chỉ peer.
- Listening socket tiếp tục chờ client mới; connected socket phục vụ một client cụ thể.
- Server tuần tự dễ triển khai nhưng một client chậm có thể chặn việc accept và xử lý client khác.
- Thread, thread pool hoặc event loop cho phép xử lý nhiều kết nối; cần giới hạn đồng thời và quản lý tài nguyên.
- TCP là luồng byte; handler phải dùng framing, buffer và vòng lặp đọc/ghi thay vì giả định một `recv()` tương ứng một thông điệp.
- Backlog, số worker và số kết nối đang xử lý là các giới hạn khác nhau.
- Timeout, xử lý exception, log theo peer và đóng socket trong mọi đường đi giúp server ổn định.
- Khi chẩn đoán, đối chiếu listening socket, accept loop, handler, socket state và packet capture.

Một TCP server đáng tin cậy cần giữ listening socket riêng, accept liên tục, giao mỗi connected socket cho một handler có giới hạn tài nguyên và đóng socket khi hoàn tất. Chọn mô hình tuần tự, thread pool hay event loop theo tải thực tế, đồng thời luôn xử lý TCP như một luồng byte có framing ở tầng ứng dụng.
