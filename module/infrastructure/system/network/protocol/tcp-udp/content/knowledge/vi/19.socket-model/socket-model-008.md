# File descriptor, giới hạn tiến trình và vòng đời tài nguyên

Trên hệ điều hành kiểu Unix, một socket được ứng dụng truy cập thông qua **file descriptor (FD)**: một số nguyên nhỏ đại diện cho một tham chiếu đến tài nguyên đang được kernel quản lý. Socket descriptor tham chiếu đến trạng thái socket trong kernel, bao gồm loại socket, địa chỉ/cổng, hàng đợi gửi/nhận và trạng thái giao thức. Mỗi tiến trình có bảng descriptor riêng, vì vậy hai tiến trình có thể cùng có descriptor số `5` nhưng chúng không nhất thiết tham chiếu cùng một tài nguyên.

Một tiến trình có thể mở hàng nghìn kết nối nhưng vẫn bị giới hạn bởi số descriptor mà nó được phép giữ. Khi chạm giới hạn, các thao tác như `socket()`, `accept()` hoặc `open()` có thể thất bại. Nếu chương trình không đóng socket đúng lúc, descriptor bị rò rỉ và số kết nối mới có thể giảm dần cho đến khi dịch vụ không thể nhận thêm client.

Để vận hành TCP/UDP ổn định, cần hiểu descriptor khác socket kernel object như thế nào, `accept()` tạo tài nguyên mới ra sao, `dup()`/`fork()` chia sẻ tham chiếu thế nào, `close()` khác `shutdown()` ở điểm nào và giới hạn tiến trình khác giới hạn toàn hệ thống ra sao.

Sau bài học, bạn có thể:

- Giải thích file descriptor, descriptor table, open file description và socket object trong kernel.
- Phân biệt listening socket với socket kết nối được trả về từ `accept()`.
- Mô tả tác động của `dup()`, `fork()` và close-on-exec đến vòng đời socket.
- Giải thích giới hạn `RLIMIT_NOFILE`, lỗi `EMFILE` và `ENFILE` trên Linux.
- Phân biệt descriptor exhaustion với cạn ephemeral port, backlog hoặc bộ nhớ socket.
- Phân tích `close()`, `shutdown()` và trạng thái TCP `TIME_WAIT`.
- Dùng `/proc`, `lsof`, `ss`, `ulimit`, PowerShell và Python để tìm socket/descriptor bị rò rỉ.
- Viết code socket có vòng đời tài nguyên rõ ràng và xử lý lỗi khi không còn descriptor.

## 1. File descriptor là gì?

Trong Unix/Linux, file descriptor là một số nguyên không âm được tiến trình dùng làm chỉ số để truy cập tài nguyên I/O. Descriptor có thể đại diện cho file thông thường, thư mục, pipe, terminal, socket hoặc một loại tài nguyên khác mà kernel cung cấp giao diện descriptor.

Khi chương trình gọi `socket()`, kernel tạo một socket và trả về một descriptor, ví dụ `3`. Chương trình dùng số này trong các lời gọi như `bind()`, `listen()`, `accept()`, `connect()`, `send()`, `recv()` và `close()`.

```text
Tiến trình server
+--------------------------------+
| Descriptor table               |
|                                |
| 0  -> stdin                    |
| 1  -> stdout                   |
| 2  -> stderr                   |
| 3  -> listening socket         |
| 4  -> connected socket: client A|
| 5  -> connected socket: client B|
+--------------------------------+
               |
               v
       Kernel quản lý socket,
       TCP state, buffer và queue
```

Các số `0`, `1`, `2` thường là standard input, standard output và standard error. Đây là quy ước phổ biến, không phải giới hạn của descriptor. Một tiến trình có thể mở và đóng tài nguyên khiến số FD được tái sử dụng; không nên xem FD là ID vĩnh viễn của một kết nối.

### Descriptor chỉ có ý nghĩa trong tiến trình

Giả sử tiến trình A có socket ở FD `7`. Tiến trình B cũng có thể có FD `7`, nhưng số này chỉ là chỉ số trong bảng của từng tiến trình. FD `7` của A có thể là socket TCP, trong khi FD `7` của B có thể là file log.

Khi ghi log hoặc chẩn đoán, cần gắn FD với PID và thời điểm quan sát. Chỉ ghi “socket 7 bị treo” mà không có PID có thể gây nhầm lẫn.

## 2. Descriptor table, open file description và socket object

Để hiểu việc sao chép descriptor và đóng socket, cần phân biệt ba lớp khái niệm:

1. **Descriptor table entry:** mục trong bảng của một tiến trình, chứa số FD và các cờ descriptor như close-on-exec.
2. **Open file description / file object:** đối tượng kernel được tham chiếu bởi một hoặc nhiều descriptor. Trên Unix, các descriptor được tạo bằng `dup()` hoặc thừa kế qua `fork()` có thể cùng tham chiếu một open file description.
3. **Socket object và protocol state:** trạng thái socket trong kernel, gồm địa chỉ/cổng, trạng thái TCP, buffer và hàng đợi. Open file description của socket giữ tham chiếu đến socket này.

Mô hình khái niệm:

```text
Process A descriptor table       Kernel
+------------------------+       +-----------------------+
| FD 4 ------------------|------>| open file description |
| FD 8 ------------------|---+   |       socket ref       |
+------------------------+   |   +-----------+-----------+
                             |               |
Process B descriptor table   |               v
+------------------------+   |   +-----------------------+
| FD 6 ------------------|---+-->| socket object         |
+------------------------+       | TCP/UDP state, buffers|
                                 +-----------------------+
```

Đây là cách nhìn đơn giản hóa phù hợp để hiểu vòng đời. Cấu trúc nội bộ cụ thể khác nhau giữa hệ điều hành; Windows dùng mô hình `SOCKET`/handle riêng, không nên áp nguyên xi thuật ngữ open file description của Unix sang Windows.

### Vì sao phân biệt các lớp này quan trọng?

Nếu nhiều descriptor cùng tham chiếu một socket, đóng một descriptor chưa chắc làm socket biến mất. Kernel chỉ giải phóng tài nguyên khi các tham chiếu liên quan đã được đóng và trạng thái giao thức cho phép dọn dẹp. Ngược lại, nếu ứng dụng quên đóng một descriptor ở tiến trình con, socket có thể tiếp tục tồn tại dù tiến trình cha đã gọi `close()`.

## 3. Listening socket và connected socket

Một server TCP thường tạo một socket để lắng nghe kết nối. Sau khi gọi `bind()` và `listen()`, socket này ở trạng thái listening. Khi client kết nối, server gọi `accept()`; lời gọi này trả về **một socket mới** đại diện cho kết nối cụ thể đó.

Listening socket tiếp tục lắng nghe các client khác. Socket được trả về từ `accept()` có trạng thái kết nối riêng và dùng để trao đổi dữ liệu với một client.

```text
Server
  socket() -> FD 3
  bind()
  listen()
       |
       +---------------- Listening FD 3 ----------------+
       |                                                |
    accept()                                         accept()
       |                                                |
       v                                                v
  Connected FD 4                                  Connected FD 5
  peer A                                           peer B
       |                                                |
    recv/send                                         recv/send
```

Một server có một listening FD và nhiều connected FD. Nếu server phục vụ 5.000 client TCP đồng thời, nó thường cần ít nhất khoảng 5.001 socket descriptor cho listener và các kết nối, cộng thêm descriptor cho log, file, pipe, event loop và tài nguyên khác. Số FD thực tế có thể lớn hơn tùy kiến trúc.

Với UDP, socket thường không dùng `listen()`/`accept()`. Một UDP socket có thể gửi/nhận datagram từ nhiều peer bằng `sendto()`/`recvfrom()`, hoặc được `connect()` ở mức API để cố định peer mặc định mà không tạo handshake TCP.

## 4. `accept()` tạo tài nguyên mới

`accept()` lấy một kết nối đã hoàn tất quá trình thiết lập khỏi hàng đợi chờ accept và tạo một socket descriptor mới cho kết nối đó. Listener vẫn tồn tại.

Ví dụ Python:

```python
import socket

HOST = "127.0.0.1"
PORT = 50000

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(128)

    while True:
        conn, peer = listener.accept()
        print("accepted", peer)

        # conn là socket riêng cho client này.
        # Listener vẫn tiếp tục nhận kết nối khác.
        with conn:
            data = conn.recv(4096)
            if data:
                conn.sendall(data)
```

Trong ví dụ, `listener` giữ tài nguyên listening socket. Mỗi lần `accept()` thành công, `conn` là socket riêng. Khối `with conn:` đóng socket client khi thoát khối, kể cả khi xử lý dữ liệu phát sinh exception. Khối `with listener:` đóng listener khi server dừng hoặc thoát khỏi vòng lặp.

Trong server đồng thời, mỗi accepted socket thường được chuyển cho worker thread, process hoặc event loop. Cần xác định rõ thành phần nào sở hữu socket và chịu trách nhiệm đóng nó. Nếu cả hai nơi cùng nghĩ nơi kia sẽ đóng, descriptor dễ bị rò rỉ.

## 5. `dup()` và nhiều descriptor cùng tham chiếu một socket

Trên Unix, `dup(fd)` tạo một descriptor mới tham chiếu cùng open file description với FD ban đầu. Cả hai descriptor truy cập cùng tài nguyên socket.

```text
FD 4 ----+
         +----> cùng một socket trong kernel
FD 9 ----+
```

Đóng FD 4 không tự động đóng socket nếu FD 9 vẫn mở. Socket được giải phóng khi tham chiếu cuối cùng được đóng và kernel hoàn tất việc dọn dẹp cần thiết.

Điều này có thể gây lỗi khó tìm: code gọi `close(4)` và nghĩ kết nối đã đóng, nhưng một thư viện hoặc module khác vẫn giữ FD 9. Peer có thể chưa thấy FIN vì tham chiếu socket vẫn còn mở.

Các lời gọi liên quan gồm `dup()`, `dup2()` và `dup3()` trên hệ thống hỗ trợ. Cần ghi rõ quyền sở hữu descriptor sau khi sao chép và đóng đúng mọi bản sao.

## 6. `fork()`, tiến trình con và descriptor được thừa kế

Trên Unix, sau `fork()`, tiến trình con nhận các descriptor tương ứng với descriptor của tiến trình cha. Các descriptor này tham chiếu cùng open file description/socket ở kernel. Do đó, socket có thể còn mở trong tiến trình con ngay cả khi tiến trình cha đã đóng bản sao của nó.

Ví dụ mô hình:

```text
Trước fork:
Parent FD 5 ----> socket S

Sau fork:
Parent FD 5 ----+
                +----> socket S
Child  FD 5 ----+

Parent close(5): socket S vẫn được Child tham chiếu.
Child close(5):  tham chiếu cuối được đóng; kernel tiếp tục dọn socket.
```

Trong mô hình prefork server, nhiều worker có thể thừa kế listening socket. Cần có chiến lược phân phối accept rõ ràng và đóng những descriptor không cần thiết ở từng process. Nếu worker giữ cả listener và connected socket không còn dùng, số FD và tài nguyên kernel có thể tăng.

### Close-on-exec

Nếu tiến trình gọi `exec()` để chạy chương trình khác, descriptor không được đánh dấu close-on-exec có thể tiếp tục tồn tại trong chương trình mới. Điều này đôi khi được dùng có chủ ý để truyền socket hoặc pipe sang tiến trình con, nhưng cũng có thể tạo rò rỉ tài nguyên ngoài ý muốn.

Trên Unix, `FD_CLOEXEC` hoặc cờ tạo socket như `SOCK_CLOEXEC` giúp đóng descriptor tự động khi `exec()` thành công. Python hiện đại mặc định tạo nhiều descriptor không thể thừa kế qua exec theo chính sách non-inheritable, nhưng `fork()` vẫn có semantics thừa kế riêng. Khi viết code đa tiến trình, hãy xác nhận hành vi trên phiên bản runtime đang dùng.

## 7. Giới hạn descriptor của một tiến trình

Trên Linux, giới hạn số descriptor mà một tiến trình có thể mở được điều khiển bởi resource limit `RLIMIT_NOFILE`.

Resource limit có hai giá trị:

- **Soft limit:** ngưỡng hiện tại mà tiến trình phải tuân theo.
- **Hard limit:** giới hạn trên mà tiến trình không đặc quyền thường không thể tự tăng vượt qua.

Lệnh `ulimit -n` trong shell hiển thị soft limit của shell và thường được tiến trình con thừa kế khi khởi chạy. Giá trị áp dụng cho dịch vụ đang chạy cần kiểm tra trong chính process, vì systemd, container runtime, supervisor hoặc service manager có thể đặt giới hạn khác với terminal tương tác.

Ví dụ:

```bash
ulimit -n
ulimit -Sn
ulimit -Hn
```

Để xem limit của một tiến trình đang chạy:

```bash
cat /proc/<PID>/limits
```

Tìm dòng `Max open files`. Hai cột soft/hard cho biết số descriptor tối đa theo limit của tiến trình đó.

### `RLIMIT_NOFILE` không chỉ đếm socket

Limit áp dụng cho descriptor của tiến trình nói chung, không chỉ TCP connection. File log, file cấu hình, pipe, eventfd, epoll descriptor, socket UDP và socket TCP đều tiêu thụ FD. Một server có 2.000 client nhưng mở thêm hàng nghìn file hoặc pipe cũng có thể chạm limit.

Trong Unix, giới hạn thường được diễn giải là giá trị lớn nhất của FD có thể cấp phát cộng một; nó không bảo đảm mọi số từ 0 đến limit đều đang được dùng. Descriptor có thể thưa và được tái sử dụng.

## 8. `EMFILE` và `ENFILE`: cạn descriptor ở hai phạm vi khác nhau

Hai lỗi thường gặp trên Linux/Unix:

| Lỗi | Ý nghĩa | Phạm vi |
|---|---|---|
| `EMFILE` | Too many open files | Tiến trình đã đạt giới hạn descriptor của chính nó |
| `ENFILE` | File table overflow | Tài nguyên file descriptor toàn hệ thống đã cạn hoặc đạt giới hạn hệ thống |

`socket()` hoặc `accept()` có thể thất bại với `EMFILE` nếu process đã đạt `RLIMIT_NOFILE`. Khi hệ thống cạn file handles toàn cục, thao tác có thể thất bại với `ENFILE`.

Trên Linux, một số lệnh kiểm tra:

```bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
sysctl fs.file-max
```

`file-nr` cho biết số file handles đã cấp phát, số handle không còn dùng nhưng vẫn được theo dõi theo định dạng kernel và giới hạn tối đa. `file-max` là giới hạn file handles toàn hệ thống. Không nên tăng các giá trị này một cách mù quáng; cần kiểm tra bộ nhớ, loại tài nguyên và nguyên nhân tăng FD trước.

### Triệu chứng ở server

Khi `accept()` trả `EMFILE`, listener vẫn tồn tại nhưng tiến trình không thể lấy thêm kết nối vào descriptor mới. Kết nối mới có thể nằm trong backlog, bị timeout hoặc bị từ chối tùy trạng thái và hệ điều hành. Nếu ứng dụng không ghi log lỗi accept, hiện tượng có thể bị hiểu nhầm là mạng chập chờn.

## 9. Descriptor exhaustion khác cạn port và backlog

Không phải mọi lỗi không nhận được kết nối đều do file descriptor. Một server có nhiều giới hạn độc lập:

| Tài nguyên | Điều gì bị giới hạn? | Dấu hiệu cần kiểm tra |
|---|---|---|
| Process FD limit | Số descriptor tiến trình có thể giữ | `EMFILE`, FD count gần `RLIMIT_NOFILE` |
| System file table | File/socket handles toàn hệ thống | `ENFILE`, `/proc/sys/fs/file-nr` |
| Listen backlog | Kết nối chờ ứng dụng `accept()` hoặc hàng đợi thiết lập tùy hệ điều hành | Queue listener tăng, accept chậm, SYN/accept queue overflow |
| Ephemeral port range | Cổng nguồn tạm thời cho kết nối đi | Lỗi cấp port, nhiều kết nối ở trạng thái chờ đóng, port range hẹp |
| Socket memory/buffer | Bộ nhớ kernel cho socket và packet | `ENOBUFS`, drop, receive queue/send queue tăng |
| CPU/worker capacity | Khả năng xử lý kết nối và dữ liệu | CPU cao, event loop chậm, worker queue tăng |

Một FD cho một socket không đồng nghĩa mỗi socket chiếm một cổng cục bộ duy nhất theo cách không thể tái sử dụng. Nhiều kết nối TCP được phân biệt bởi bộ 4/5 tuple gồm địa chỉ/cổng nguồn, địa chỉ/cổng đích và protocol. Cạn ephemeral port là vấn đề khác với `RLIMIT_NOFILE`.

`TIME_WAIT` cũng không đồng nghĩa FD còn mở. Kernel có thể giữ trạng thái TCP TIME_WAIT sau khi ứng dụng đã đóng socket descriptor. Vì vậy, đếm `TIME_WAIT` bằng `ss` hoặc `netstat` không giống đếm FD của process.

## 10. `close()` và `shutdown()` khác nhau như thế nào?

Hai lời gọi có mục tiêu khác nhau:

- **`shutdown()`** thay đổi hướng giao tiếp của socket. Ứng dụng có thể ngừng gửi nhưng vẫn tiếp tục nhận, hoặc ngừng cả hai chiều.
- **`close()`** đóng descriptor của tiến trình. Nếu đây là tham chiếu cuối cùng đến socket, kernel bắt đầu xử lý việc đóng socket theo trạng thái giao thức và cấu hình.

Các chế độ `shutdown()` trên Unix:

| Giá trị | Ý nghĩa |
|---|---|
| `SHUT_RD` | Không nhận thêm dữ liệu qua socket ở phía ứng dụng |
| `SHUT_WR` | Không gửi thêm dữ liệu; TCP thực hiện half-close theo chiều gửi |
| `SHUT_RDWR` | Tắt cả hướng đọc và ghi |

Ví dụ half-close:

```python
import socket

sock = socket.create_connection(("127.0.0.1", 50000))
sock.sendall(b"request body")
sock.shutdown(socket.SHUT_WR)

# Vẫn có thể nhận phản hồi từ peer sau khi đã half-close chiều gửi.
response = bytearray()
while True:
    chunk = sock.recv(4096)
    if not chunk:
        break
    response.extend(chunk)

sock.close()
```

Ở đây, `shutdown(SHUT_WR)` báo rằng client đã gửi xong dữ liệu và không gửi thêm byte nào. Client vẫn đọc phản hồi. Sau khi đọc EOF, `close()` giải phóng descriptor.

`close()` không phải lúc nào cũng đồng nghĩa peer lập tức nhận được FIN đúng tại thời điểm gọi. Kernel có thể còn dữ liệu gửi đang chờ, socket có thể được chia sẻ bởi descriptor khác, và cấu hình linger có thể ảnh hưởng hành vi đóng. Với ứng dụng cần giao thức kết thúc rõ ràng, hãy định nghĩa thông điệp kết thúc hoặc half-close phù hợp thay vì dựa vào giả định thời điểm packet.

## 11. Vòng đời socket TCP

Một client TCP thường đi qua các bước:

```text
socket()
   |
   v
connect() ---- lỗi ----> close()
   |
   v
ESTABLISHED
   |
   +---- send()/recv() ----+
   |                       |
   +-----------------------+
   |
shutdown() tùy nhu cầu
   |
close()
   |
   v
Kernel hoàn tất TCP close;
TIME_WAIT có thể tồn tại ở một endpoint
```

Server:

```text
socket() -> bind() -> listen()
                         |
                         v
                      accept()
                         |
                         v
                 connected socket
                         |
                    send()/recv()
                         |
                   shutdown()/close()

Listening socket vẫn tiếp tục accept client khác
cho đến khi chính listener được đóng.
```

Socket UDP có vòng đời API ngắn hơn vì không có TCP handshake hay trạng thái FIN/TIME_WAIT. Ứng dụng vẫn phải đóng descriptor khi hoàn tất; socket UDP có thể bind, gửi/nhận datagram, tùy chọn connect ở mức API và sau đó close.

## 12. `TIME_WAIT` không phải socket descriptor bị rò rỉ

Khi một endpoint thực hiện active close TCP, nó thường đi qua TIME_WAIT sau khi trao đổi FIN/ACK hoàn tất. Kernel giữ trạng thái này trong một khoảng thời gian để xử lý segment cũ còn trôi trên mạng và bảo đảm ACK cho FIN cuối có thể được gửi lại nếu cần.

Sau khi ứng dụng gọi `close()` và descriptor cuối cùng được giải phóng, entry TIME_WAIT vẫn có thể xuất hiện trong bảng trạng thái TCP của kernel. Điều đó không có nghĩa tiến trình còn giữ FD mở.

Phân biệt:

- **FD leak:** tiến trình vẫn giữ descriptor tham chiếu socket/file; FD count của process tăng hoặc không giảm.
- **TIME_WAIT:** trạng thái TCP do kernel duy trì sau khi ứng dụng đã đóng descriptor; thường không còn FD trong process.
- **CLOSE_WAIT:** peer đã gửi FIN và local TCP đã nhận, nhưng ứng dụng local chưa đóng socket; trạng thái này kéo dài có thể chỉ ra ứng dụng quên close.

Nếu thấy nhiều TIME_WAIT, hãy xem vai trò client/server, tốc độ tạo kết nối ngắn, NAT và thiết kế connection reuse. Nếu thấy nhiều CLOSE_WAIT, kiểm tra code có đóng socket sau khi peer kết thúc hay không. Nếu số FD process tăng liên tục, kiểm tra leak thay vì quy mọi trạng thái TCP về một nguyên nhân.

## 13. Đóng socket trong code: ownership và cleanup

Quy tắc thực hành là xác định rõ nơi sở hữu socket và bảo đảm đường thoát bình thường lẫn exception đều giải phóng tài nguyên.

### Python: dùng context manager

```python
import socket

def fetch_once(host: str, port: int) -> bytes:
    with socket.create_connection((host, port), timeout=5) as sock:
        sock.sendall(b"hello\n")
        return sock.recv(4096)
```

Khi rời khối `with`, Python gọi `close()` cho socket, kể cả khi code trong khối phát sinh exception. Timeout giúp thao tác kết nối/đọc không chờ vô hạn, nhưng ứng dụng vẫn cần quyết định xử lý timeout và dữ liệu chưa hoàn chỉnh như thế nào.

### Python server: mỗi connection có chủ sở hữu

```python
import socket

def serve_client(conn: socket.socket) -> None:
    with conn:
        while True:
            data = conn.recv(4096)
            if not data:
                return
            conn.sendall(data)


with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 50000))
    listener.listen(128)

    while True:
        conn, peer = listener.accept()
        # Trong server thật, chuyển conn cho worker có ownership rõ ràng.
        serve_client(conn)
```

Ví dụ xử lý tuần tự để minh họa ownership. Server production có thể dùng thread, process hoặc event loop; dù dùng mô hình nào, phải bảo đảm socket được đóng đúng một lần theo quyền sở hữu và không bị giữ lại vô tình.

### Những lỗi ownership thường gặp

- Tạo socket trong vòng lặp nhưng không gọi `close()` khi lỗi.
- Worker kết thúc nhưng không đóng accepted socket.
- Lưu socket vào collection toàn cục rồi quên xóa khi peer disconnect.
- Chuyển socket sang thread/process nhưng cả bên gửi và bên nhận đều không rõ ai chịu trách nhiệm đóng.
- Gọi `dup()` hoặc `fork()` rồi chỉ đóng một bản descriptor.
- Giữ listener hoặc accepted socket trong cache sau khi dịch vụ không còn cần.
- Để exception thoát khỏi code trước bước cleanup khi không dùng context manager/finally.

## 14. Quan sát descriptor trên Linux

### Đếm FD của một tiến trình

```bash
ls -1 /proc/<PID>/fd | wc -l
```

Lệnh này đếm các descriptor đang được tiến trình giữ tại thời điểm quan sát. Kết quả có thể thay đổi ngay khi tiến trình mở/đóng tài nguyên.

### Xem descriptor trỏ đến đâu

```bash
ls -l /proc/<PID>/fd
```

Các symlink có thể hiển thị file path, `socket:[inode]`, `pipe:[inode]` hoặc loại tài nguyên khác. Socket inode có thể được đối chiếu với công cụ socket diagnostics.

### Dùng `lsof`

```bash
lsof -nP -p <PID>
lsof -nP -p <PID> -a -i
```

`lsof` liệt kê file/socket mà process đang giữ. Tùy quyền và phiên bản, một số thông tin có thể không hiển thị nếu thiếu quyền đọc process khác.

### Xem kết nối TCP/UDP

```bash
ss -tanp
ss -uanp
ss -s
```

- `-t`: TCP.
- `-u`: UDP.
- `-a`: tất cả socket phù hợp, gồm cả listening.
- `-n`: không phân giải tên.
- `-p`: hiển thị process nếu có quyền.

`ss` cho biết trạng thái socket kernel; nó không thay thế việc đếm FD trong process. Một socket ở TIME_WAIT có thể không còn descriptor ứng dụng.

### Kiểm tra giới hạn và lỗi hệ thống

```bash
cat /proc/<PID>/limits
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
```

So sánh FD count của PID với soft limit `Max open files`. Nếu FD count tăng đều qua thời gian và không giảm sau khi client disconnect, tìm loại descriptor đang tăng và vị trí code tạo ra chúng.

## 15. Quan sát trên Windows

Windows Winsock dùng kiểu `SOCKET` cho socket descriptor. `SOCKET` là giá trị opaque do Winsock quản lý, không nên mặc định nó tương đương Unix file descriptor hoặc có thể đóng bằng `CloseHandle()`. Socket Winsock phải được đóng bằng `closesocket()`; trong Python, `socket.close()` gọi cleanup phù hợp.

Một số công cụ PowerShell:

```powershell
Get-Process -Id <PID> | Select-Object Id, ProcessName, HandleCount
Get-NetTCPConnection -OwningProcess <PID>
netstat -ano
```

`HandleCount` là tổng handle của process, không phải số socket riêng. `Get-NetTCPConnection` và `netstat -ano` giúp xem kết nối TCP cùng PID sở hữu nếu thông tin khả dụng. Sysinternals TCPView hoặc Process Explorer có thể giúp kiểm tra socket/handle trong giao diện đồ họa.

Winsock có lỗi riêng như `WSAEMFILE` (quá nhiều socket/descriptor theo ngữ cảnh Winsock) hoặc `WSAENOBUFS` (không đủ buffer/tài nguyên). Đừng diễn giải mọi lỗi Winsock như `EMFILE` của Linux; đọc mã lỗi và tài liệu API của nền tảng.

## 16. Theo dõi leak theo thời gian

Một snapshot FD count đơn lẻ chỉ cho biết số lượng tại một thời điểm. Để tìm leak, hãy quan sát xu hướng:

1. Ghi PID, thời gian và FD count ban đầu.
2. Tạo một lượng kết nối thử nghiệm có kiểm soát.
3. Đóng client và đợi ứng dụng hoàn tất cleanup.
4. Đếm FD lại; số lượng nên trở về mức nền hoặc dao động trong một phạm vi ổn định.
5. Lặp lại nhiều vòng. Nếu FD count tăng gần tuyến tính theo số vòng, có thể có leak.
6. So sánh danh sách `/proc/<PID>/fd` hoặc `lsof` trước/sau để tìm loại tài nguyên tăng.
7. Dùng stack trace, log accept/close hoặc tracing để xác định code path không cleanup.

Ví dụ, nếu mỗi client disconnect nhưng process vẫn tăng thêm một `socket:[inode]`, hãy tìm worker kết thúc mà không đóng accepted socket hoặc collection vẫn giữ tham chiếu. Nếu FD count ổn định nhưng `TIME_WAIT` tăng, vấn đề có thể là churn kết nối chứ không phải FD leak.

## 17. Capacity planning cho server nhiều kết nối

Trước khi nâng giới hạn FD, hãy ước lượng số descriptor cần dùng:

\[
FD_{needed} \approx N_{connections} + FD_{listeners} + FD_{logs} + FD_{files} + FD_{pipes} + FD_{runtime}
\]

Đây là ước lượng sơ bộ. Mỗi kết nối TCP thường cần một socket FD; UDP socket có thể được chia sẻ cho nhiều peer; event loop có thể dùng thêm epoll/kqueue descriptor; thư viện và runtime cũng mở file/pipe khác.

Ví dụ một server dự kiến 8.000 client đồng thời:

| Nhóm tài nguyên | Ước lượng |
|---|---:|
| Accepted TCP sockets | 8.000 |
| Listening sockets | 20 |
| Log/config/data files | 80 |
| Pipes/event descriptors | 120 |
| Runtime và dự phòng vận hành | 780 |
| Tổng mục tiêu minh họa | 9.000 |

Giá trị này chỉ để minh họa cách cộng ngân sách, không phải cấu hình mặc định. Cần đo FD thực tế ở tải mục tiêu, tính headroom cho deploy/rotation/diagnostics và đặt limit theo service manager/container phù hợp.

Nếu nâng `RLIMIT_NOFILE`, cũng cần xem xét memory cho socket buffer, CPU, worker capacity, listen backlog, ephemeral port range và giới hạn kernel khác. Tăng FD limit không tự làm ứng dụng xử lý được nhiều kết nối hơn nếu event loop hoặc bộ nhớ đã là nút thắt.

## 18. Chẩn đoán lỗi `Too many open files`

Khi server báo không mở được socket hoặc `accept()` thất bại, làm theo trình tự:

1. **Ghi lỗi chính xác:** phân biệt `EMFILE`, `ENFILE`, `ENOBUFS` hoặc lỗi Winsock tương ứng.
2. **Xác định PID:** chắc chắn đang kiểm tra đúng process và đúng instance/container.
3. **Đọc soft/hard limit:** dùng `/proc/<PID>/limits` hoặc cấu hình service manager; không chỉ xem `ulimit` trong terminal khác.
4. **Đếm FD hiện tại:** kiểm tra `/proc/<PID>/fd`, `lsof` hoặc công cụ Windows phù hợp.
5. **Phân loại descriptor:** socket, file log, pipe, event descriptor hay file khác đang tăng?
6. **Tách leak khỏi tải thật:** FD tăng theo số client đang hoạt động hay tiếp tục tăng sau khi client đóng?
7. **Kiểm tra socket state:** dùng `ss`/`netstat` để phân biệt ESTABLISHED, CLOSE_WAIT, TIME_WAIT và listener queue.
8. **Kiểm tra hệ thống:** nếu `ENFILE`, xem file table toàn cục và các process khác; nếu `EMFILE`, tập trung vào process limit/ownership.
9. **Kiểm tra code cleanup:** xem các nhánh exception, timeout, disconnect, cancellation và worker shutdown.
10. **Điều chỉnh có đo lường:** sửa leak trước; sau đó đặt limit/capacity phù hợp và theo dõi lại dưới tải.

Không nên tăng limit vô hạn để che lỗi leak. Một process có thể tiếp tục tiêu thụ bộ nhớ kernel và làm ảnh hưởng toàn host nếu tài nguyên không được quản lý.

## 19. Bài thực hành

1. **Quan sát FD:** chạy một server TCP đơn giản, xem FD của process trước và sau khi có client kết nối. Xác định listener và accepted socket.
2. **Thử cleanup:** tạo nhiều client kết nối rồi disconnect. Theo dõi FD count trước/sau; xác nhận số descriptor trở về mức nền.
3. **Tái hiện leak trong lab:** tạo một phiên bản server cố ý giữ accepted socket trong collection sau khi client đóng. Quan sát FD count tăng; sau đó sửa ownership và cleanup.
4. **Thử `dup()`:** trên Unix, duplicate một socket descriptor, đóng bản đầu rồi kiểm tra socket còn hoạt động qua bản sao. Đóng bản cuối và quan sát peer thấy quá trình đóng.
5. **Thử thừa kế qua `fork()`:** trong lab Unix, tạo socket trước fork. Đóng descriptor ở parent nhưng giữ ở child; quan sát socket chưa được giải phóng cho đến khi child đóng bản sao.
6. **Đọc giới hạn:** xem `ulimit -n`, `/proc/<PID>/limits` và `file-nr`. So sánh soft/hard limit của shell với tiến trình dịch vụ.
7. **Phân biệt TIME_WAIT và FD:** đóng kết nối TCP, xem `ss -tan` và FD count của process. Xác định TIME_WAIT có thể còn sau khi FD đã biến mất.
8. **Windows diagnostics:** dùng `Get-Process`, `Get-NetTCPConnection` và `netstat -ano` để so sánh handle count với số kết nối TCP của một process lab.

Chỉ chạy thử nghiệm tạo nhiều socket trên máy/lab bạn kiểm soát. Đặt số client thấp, có timeout và dọn tiến trình sau khi thử; không cố tình làm cạn descriptor trên máy hoặc dịch vụ sản xuất.

## 20. Những nhầm lẫn thường gặp

- **“FD chính là socket object.”** Không hoàn toàn. FD là tham chiếu trong bảng của process; kernel quản lý đối tượng socket và trạng thái giao thức phía sau.
- **“FD số 7 luôn là cùng một socket.”** Không. FD chỉ có ý nghĩa trong process và có thể được tái sử dụng sau khi đóng.
- **“`accept()` trả lại listening socket.”** Không. Nó tạo/trả một socket mới cho kết nối cụ thể; listener tiếp tục chờ client khác.
- **“Đóng một bản `dup()` sẽ luôn đóng socket.”** Không. Các descriptor khác có thể vẫn tham chiếu cùng tài nguyên.
- **“Parent close sau `fork()` là child socket cũng đóng.”** Không. Child có descriptor thừa kế và phải đóng bản của nó.
- **“`close()` và `shutdown()` giống nhau.”** Không. `shutdown()` tắt hướng đọc/ghi; `close()` giải phóng descriptor của process.
- **“TIME_WAIT chứng minh FD bị leak.”** Không. TIME_WAIT là trạng thái TCP trong kernel và thường tồn tại sau khi ứng dụng đã đóng descriptor.
- **“CLOSE_WAIT giống TIME_WAIT.”** Không. CLOSE_WAIT thường cho biết peer đã gửi FIN nhưng ứng dụng local chưa đóng socket.
- **“EMFILE và ENFILE cùng một giới hạn.”** Không. EMFILE là giới hạn process; ENFILE là tài nguyên file table toàn hệ thống.
- **“Tăng `ulimit -n` trong terminal luôn sửa limit của service.”** Không. Service manager/container có thể đặt limit riêng; cần kiểm tra process đang chạy.
- **“HandleCount trên Windows chính là số socket.”** Không. Đó là số handle tổng quát của process; cần công cụ socket riêng để xem kết nối.
- **“Nhiều TIME_WAIT nghĩa là phải tăng FD limit.”** Không. TIME_WAIT không phải descriptor đang mở; cần điều tra connection churn, vai trò endpoint và port range.

## 21. Kiểm tra mức độ nắm vững

Trước khi chuyển sang nội dung socket model tiếp theo, hãy tự trả lời:

- [ ] File descriptor là gì và vì sao FD chỉ có ý nghĩa trong một process?
- [ ] Descriptor table entry khác open file description/socket object như thế nào?
- [ ] Vì sao `accept()` tạo socket mới mà listener vẫn tồn tại?
- [ ] `dup()` và `fork()` ảnh hưởng số tham chiếu socket ra sao?
- [ ] Close-on-exec giải quyết rủi ro nào?
- [ ] `RLIMIT_NOFILE` gồm soft limit và hard limit có ý nghĩa gì?
- [ ] `EMFILE` khác `ENFILE` như thế nào?
- [ ] Vì sao cạn ephemeral port, backlog và socket memory khác cạn FD?
- [ ] `close()` khác `shutdown()` ở vòng đời TCP như thế nào?
- [ ] Vì sao TIME_WAIT có thể tồn tại dù process không còn FD?
- [ ] Dùng `/proc`, `lsof` và `ss` để tìm leak ra sao?
- [ ] Trên Windows, `SOCKET` và handle count cần được diễn giải thế nào?
- [ ] Làm thế nào ước lượng FD budget cho server nhiều kết nối?

Bạn đã nắm vững chủ đề khi có thể lần theo một socket từ lúc tạo descriptor đến lúc đóng, giải thích vì sao tài nguyên còn tồn tại sau `close()`, xác định đúng phạm vi giới hạn và dùng công cụ hệ điều hành để phân biệt FD leak với trạng thái TCP còn trong kernel.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| File descriptor (FD) | Số nguyên không âm trong process dùng để tham chiếu tài nguyên I/O của kernel |
| Descriptor table | Bảng ánh xạ FD của một tiến trình đến tài nguyên kernel |
| Open file description | Đối tượng kernel có thể được nhiều descriptor tham chiếu trên Unix |
| Socket object | Trạng thái socket kernel, gồm protocol state, địa chỉ và buffer |
| Listening socket | Socket server đã bind/listen và chờ kết nối TCP |
| Connected socket | Socket riêng cho một kết nối được trả về bởi `accept()` hoặc tạo qua `connect()` |
| `accept()` | Lấy kết nối chờ và trả socket descriptor mới cho peer đó |
| `dup()` | Tạo descriptor mới tham chiếu cùng open file description |
| `fork()` | Tạo tiến trình con; descriptor được thừa kế và tham chiếu tài nguyên chung |
| `FD_CLOEXEC` | Cờ yêu cầu đóng descriptor khi `exec()` thành công |
| `RLIMIT_NOFILE` | Giới hạn descriptor của một tiến trình trên Unix/Linux |
| `EMFILE` | Tiến trình đã đạt giới hạn file descriptor của chính nó |
| `ENFILE` | Tài nguyên file table toàn hệ thống đã cạn/đạt giới hạn |
| `shutdown()` | Tắt một hoặc cả hai hướng giao tiếp của socket |
| `close()` | Đóng descriptor của process và giảm tham chiếu đến tài nguyên |
| `TIME_WAIT` | Trạng thái TCP kernel giữ sau khi đóng để xử lý segment cũ/ACK cuối |
| `CLOSE_WAIT` | Trạng thái sau khi nhận FIN từ peer, chờ ứng dụng local đóng |
| FD leak | Descriptor không được giải phóng đúng lúc, khiến số FD tăng ngoài dự kiến |
