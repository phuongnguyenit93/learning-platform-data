# Một luồng cho mỗi kết nối và giới hạn tài nguyên

Mô hình **một luồng cho mỗi kết nối (thread-per-connection)** tạo một thread riêng để xử lý từng TCP connection sau khi server gọi `accept()` thành công. Thread đó thường dùng blocking I/O để đọc request, xử lý dữ liệu và gửi response cho client. Cách tổ chức này dễ lập trình vì luồng xử lý của mỗi client gần giống một chương trình tuần tự độc lập.

Đổi lại, mỗi kết nối đang hoạt động giữ một thread cùng socket, buffer và trạng thái ứng dụng. Khi số kết nối tăng, số thread, bộ nhớ, file descriptor, chi phí lập lịch và khả năng tranh chấp tài nguyên cũng tăng. Một server có thể hết tài nguyên dù CPU chưa bận, đặc biệt khi nhiều client giữ kết nối nhàn rỗi hoặc gửi dữ liệu rất chậm. Vì vậy, thread-per-connection cần giới hạn số kết nối đồng thời, timeout, backpressure và cơ chế từ chối tải vượt khả năng.

## 1. Thread-per-connection hoạt động như thế nào?

Server TCP bắt đầu với một listening socket. Khi `accept()` trả về connected socket, server tạo một thread và giao socket đó cho thread. Thread xử lý kết nối trong suốt vòng đời của nó; listener quay lại chờ client tiếp theo.

```mermaid
flowchart TD
    A[Listening socket] --> B[accept()]
    B --> C[Connected socket mới]
    C --> D[Tạo thread cho connection]
    D --> E[Thread đọc dữ liệu bằng blocking I/O]
    E --> F[Xử lý request và gửi response]
    F --> G{Client tiếp tục?}
    G -->|Có| E
    G -->|Không hoặc lỗi| H[Đóng connected socket]
    H --> I[Thread kết thúc và giải phóng tài nguyên]
    B --> J[Listener tiếp tục accept client khác]
```

Mỗi thread có stack và trạng thái thực thi riêng. Các thread có thể chạy song song trên nhiều core hoặc luân phiên khi một thread chờ I/O. Khi thread đang block trong `recv()`, hệ điều hành thường cho thread khác có cơ hội chạy. Điều này giúp mô hình phù hợp với ứng dụng có nhiều kết nối I/O-bound và số kết nối ở mức vừa phải.

Thread không nhất thiết tương ứng với một core. Tạo 500 thread không có nghĩa server có 500 CPU core; các thread runnable phải được scheduler phân chia thời gian CPU. Thread đang block không tiêu thụ CPU liên tục, nhưng vẫn giữ stack, kernel scheduling state, socket và các tài nguyên liên quan.

## 2. Vòng đời của một connection thread

Một vòng đời điển hình:

1. Listener gọi `accept()` và nhận một connected socket.
2. Server kiểm tra giới hạn kết nối và tài nguyên hiện có.
3. Server tạo thread, truyền socket và thông tin peer cho thread.
4. Thread đặt timeout phù hợp, đọc byte stream và phân tích framing của giao thức ứng dụng.
5. Thread xử lý request, có thể gọi database hoặc dịch vụ khác, rồi gửi response.
6. Khi client đóng, timeout xảy ra hoặc có lỗi, thread dừng vòng lặp.
7. Thread đóng socket, giải phóng trạng thái riêng và kết thúc.

Listener không bị đóng khi một connection thread kết thúc. Mỗi connected socket có vòng đời riêng; lỗi ở một client không nên làm dừng listener hoặc ảnh hưởng các client khác.

```mermaid
sequenceDiagram
    participant L as Listener thread
    participant K as TCP stack
    participant W as Connection thread
    participant C as Client
    C->>K: TCP handshake
    K-->>L: accept() có connection chờ
    L->>W: Giao connected socket
    W->>C: recv() / đọc request
    C-->>W: Byte stream
    W->>W: Parse framing và xử lý
    W->>C: send() / response
    C-->>K: FIN hoặc đóng kết nối
    W->>K: close(socket)
    Note over W: Thread kết thúc
    Note over L: Listener vẫn tiếp tục accept()
```

Một thread có thể phục vụ nhiều request tuần tự trên cùng connection nếu giao thức cho phép keep-alive. Vì vậy, thread-per-connection không đồng nghĩa một thread cho mỗi request. Với HTTP keep-alive, một connection thread có thể tồn tại qua nhiều request; nếu client giữ socket mở nhưng không gửi gì, thread vẫn có thể bị giữ lại.

## 3. Ví dụ Python có giới hạn số connection thread

Ví dụ sau dùng `threading.BoundedSemaphore` để giới hạn số connection đang được phục vụ. Khi đạt giới hạn, server đóng kết nối mới thay vì tạo thread vô hạn.

```python
import socket
import threading

HOST = "0.0.0.0"
PORT = 8080
MAX_CONNECTIONS = 200

slots = threading.BoundedSemaphore(MAX_CONNECTIONS)

def handle_client(conn, peer):
    try:
        with conn:
            conn.settimeout(30)  # timeout cho mỗi lần thao tác I/O
            print("connected:", peer)

            while True:
                data = conn.recv(4096)
                if not data:
                    break

                # TCP là byte stream: data chỉ là một chunk,
                # ứng dụng thật cần parse framing trước khi xử lý message.
                conn.sendall(data)
    except (TimeoutError, OSError) as exc:
        print("connection error:", peer, exc)
    finally:
        slots.release()

listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
listener.bind((HOST, PORT))
listener.listen(128)

while True:
    conn, peer = listener.accept()

    if not slots.acquire(blocking=False):
        conn.close()
        continue

    worker = threading.Thread(
        target=handle_client,
        args=(conn, peer),
        daemon=False,
    )
    try:
        worker.start()
    except RuntimeError:
        slots.release()
        conn.close()
```

Semaphore giới hạn số handler đang giữ connection; nó không phải giới hạn tổng số request đã xử lý. Trong ví dụ, `slots.release()` nằm trong `finally` để trả slot khi handler kết thúc. Nếu tạo thread thất bại, server trả slot và đóng socket.

Ví dụ này minh họa mô hình, chưa phải server production hoàn chỉnh. Cần bổ sung shutdown có trật tự, logging có cấu trúc, xác thực, giới hạn request, xử lý framing, chính sách khi overload và phản hồi lỗi phù hợp. `conn.settimeout(30)` đặt timeout cho thao tác socket; nó không tự tạo một absolute deadline cho toàn bộ request. Muốn giới hạn tổng thời gian xử lý, ứng dụng cần theo dõi deadline riêng.

## 4. Vì sao mỗi thread tiêu tốn tài nguyên?

Khi một kết nối được chấp nhận, server thường giữ nhiều loại tài nguyên:

| Tài nguyên | Phát sinh từ đâu | Khi tăng số kết nối |
|---|---|---|
| Thread và stack | Mỗi connection thread có execution context và stack | Số thread và phần bộ nhớ dành cho stack tăng |
| File descriptor/handle | Mỗi connected socket cần một descriptor hoặc handle | Có thể chạm giới hạn của process hoặc hệ điều hành |
| TCP state trong kernel | Sequence/ACK state, timers, socket metadata | Kernel phải quản lý thêm connection state |
| Send/receive buffers | Buffer socket và dữ liệu đang chờ gửi/nhận | Bộ nhớ kernel có thể tăng đáng kể khi nhiều socket hoạt động |
| Application state | Session, parser, request context, authentication và cache | Heap và bộ nhớ ứng dụng tăng theo connection |
| CPU/scheduler | Thread runnable, context switch, xử lý request | Scheduling và tranh chấp lock có thể tăng |

### Stack memory

Mỗi thread có stack riêng. Kích thước stack được cấu hình bởi runtime hoặc hệ điều hành. Một số hệ thống reserve vùng địa chỉ ảo lớn hơn lượng RAM thực sự đã commit hoặc chạm đến; vì vậy không thể nhân đơn giản stack size với số thread rồi coi đó là RSS chắc chắn. Tuy nhiên, hàng nghìn thread vẫn tạo áp lực lên không gian địa chỉ, metadata, bộ nhớ đã commit và chi phí quản lý.

### Socket và kernel buffers

Mỗi TCP connection giữ trạng thái trong kernel. Send/receive buffer có thể được cấp phát hoặc điều chỉnh theo tải và cấu hình; không phải lúc nào toàn bộ mức tối đa cấu hình cũng được cấp ngay cho mọi socket. Khi nhiều client gửi dữ liệu nhưng ứng dụng đọc chậm, receive queue có thể tăng. Khi ứng dụng gửi nhanh nhưng peer đọc chậm, send queue có thể giữ dữ liệu chờ truyền.

### File descriptor và handle

Trên Unix-like systems, connected socket thường chiếm một file descriptor. Process còn cần descriptor cho listener, file, log, database connection và pipe. Một server có giới hạn 1.024 descriptor không thể dùng tất cả 1.024 cho client socket.

Trên Windows, socket được quản lý qua socket handle; các giới hạn process và hệ điều hành khác với POSIX. Dù nền tảng nào, số connection tối đa vẫn bị giới hạn bởi tài nguyên tổng hợp chứ không chỉ bởi số port server đang listen.

## 5. Capacity planning: ước lượng trước khi tăng tải

Một mô hình ước lượng đơn giản cho thread-per-connection:

```text
Active connections <= min(
    thread budget,
    socket/handle budget,
    memory budget,
    application capacity,
    kernel/network capacity
)
```

Đây không phải công thức tính chính xác; nó nhắc rằng giới hạn thực tế là giới hạn nhỏ nhất trong nhiều ngân sách.

Khi ước lượng bộ nhớ, có thể phân rã:

```text
Total connection memory ≈
    thread stacks and runtime metadata
  + per-connection application state
  + kernel TCP state
  + active socket buffers
  + queued request/response data
```

Ví dụ, nếu server dự kiến có 2.000 kết nối đồng thời, cần đo bộ nhớ thực tế ở các trạng thái khác nhau: kết nối idle, client gửi chậm, request đang xử lý và response lớn đang chờ gửi. Đo RSS/committed memory, thread count, open descriptors, socket memory và queue depth dưới tải đại diện. Không dùng một con số stack mặc định để kết luận server chịu được bao nhiêu connection.

CPU capacity cũng cần đo riêng. Nếu mỗi request cần nhiều CPU, số thread lớn không làm tăng throughput khi CPU đã bão hòa; nó có thể làm tăng context switching và queueing. Nếu đa số thread chờ I/O, số thread có thể lớn hơn số core, nhưng vẫn bị giới hạn bởi bộ nhớ và handles.

## 6. Các giới hạn hệ điều hành thường gặp

### Linux và Unix-like systems

- `RLIMIT_NOFILE` giới hạn số file descriptor mà process có thể mở.
- Giới hạn thread/process của user, cgroup `pids.max`, bộ nhớ và cấu hình kernel có thể ngăn tạo thêm thread.
- `somaxconn` và backlog ảnh hưởng hàng đợi kết nối chờ accept, không phải số connection thread đang chạy.
- Giới hạn bộ nhớ socket và áp lực memory của kernel có thể làm server không nhận hoặc không xử lý thêm connection.

Một số lệnh kiểm tra:

```bash
ulimit -n
ulimit -u
cat /proc/sys/net/core/somaxconn
ps -o pid,nlwp,comm -p <PID>
ls /proc/<PID>/fd | wc -l
```

`ulimit` hiển thị giới hạn của shell hiện tại và có thể khác service do systemd/container cấu hình. `nlwp` cho biết số lightweight process/thread của process trên Linux. Các lệnh trên là điểm bắt đầu; cần kiểm tra cgroup và service manager nếu process chạy trong container hoặc systemd.

### Windows

Windows quản lý thread và socket handle theo cơ chế riêng. Có thể xem số thread và handle của process bằng Task Manager, Process Explorer hoặc PowerShell:

```powershell
Get-Process -Id <PID> |
  Select-Object Id, ProcessName, Threads, Handles, WorkingSet64
```

Giá trị `Threads` và `Handles` giúp theo dõi xu hướng; chúng không tự cho biết giới hạn tối đa có thể đạt. Cần xem thêm memory commit, socket state, CPU và log lỗi tạo thread/socket.

## 7. Overload và slow clients

Thread-per-connection dễ bị ảnh hưởng khi client giữ kết nối nhưng không trao đổi dữ liệu:

- Client mở TCP connection rồi gửi request rất chậm.
- Client gửi request xong nhưng đọc response rất chậm.
- Client giữ keep-alive hoặc idle connection quá lâu.
- Backend database hoặc dịch vụ downstream chậm khiến connection thread bị block.
- Một lượng lớn client mở kết nối cùng lúc, vượt khả năng tạo thread hoặc cấp socket.

Một thread đang block không nhất thiết tiêu thụ CPU cao, nhưng nó vẫn giữ thread stack, socket, state và slot concurrency. Nếu số client idle tăng vô hạn, server có thể hết bộ nhớ hoặc thread/handle trước khi CPU đạt 100%.

Slow-client attack như Slowloris khai thác việc server giữ connection trong thời gian dài trong khi client gửi dữ liệu rất chậm. Ngay cả không có tấn công, mạng di động yếu hoặc client lỗi cũng có thể tạo hành vi tương tự.

Các biện pháp thường dùng:

- Đặt idle timeout và read/write timeout hợp lý.
- Đặt absolute deadline cho việc nhận header, body và hoàn thành request.
- Giới hạn kích thước header, body và số request đang chờ trên mỗi connection.
- Giới hạn số kết nối toàn cục và theo client/tenant khi phù hợp.
- Dùng backpressure: ngừng đọc thêm khi hàng đợi xử lý đầy, hoặc từ chối request mới có kiểm soát.
- Đặt giới hạn thời gian cho truy vấn database và lời gọi downstream.
- Đóng connection không hoạt động theo chính sách keep-alive.
- Theo dõi queue depth, số thread bị block, thời gian accept và p95/p99 latency.

TCP keepalive và application idle timeout có mục đích khác nhau. TCP keepalive thăm dò peer còn phản hồi ở tầng TCP sau một khoảng idle; nó không thay thế deadline của request hoặc chính sách đóng kết nối nhàn rỗi ở tầng ứng dụng.

## 8. Admission control và backpressure

**Admission control** quyết định có nhận thêm công việc hay không trước khi tiêu thụ tài nguyên. Với thread-per-connection, server có thể đặt giới hạn connection đang hoạt động. Khi hết slot, server có thể đóng connection mới, trì hoãn nhận nếu thiết kế phù hợp hoặc trả tín hiệu quá tải sau khi đọc được đủ request để phản hồi an toàn.

Không nên tạo thread trước rồi mới kiểm tra giới hạn. Việc kiểm tra và chiếm slot phải có tính nguyên tử để hai accept handler không cùng vượt quá capacity.

**Backpressure** truyền tín hiệu ngược khi một phần hệ thống không theo kịp. Ví dụ, nếu worker pool xử lý request đầy, connection handler có thể tạm ngừng đọc request mới, giới hạn buffer hoặc trả trạng thái retryable. Nếu tiếp tục đọc và xếp request vào một queue không giới hạn, server chỉ chuyển overload từ thread sang heap.

Các hàng đợi nên có giới hạn và chính sách khi đầy:

| Hàng đợi | Rủi ro nếu không giới hạn | Chính sách có thể dùng |
|---|---|---|
| Accept queue | Connection chờ quá nhiều trước khi ứng dụng accept | Chọn backlog, theo dõi accept rate và xử lý burst |
| Connection slots | Quá nhiều thread/socket đang sống | Giới hạn active connection, từ chối có kiểm soát |
| Request queue | Request chờ tăng vô hạn | Bounded queue, reject hoặc shed load |
| Outbound buffer | Client đọc chậm làm response tích tụ | Giới hạn bytes, write timeout, đóng slow consumer |
| Downstream pool | Connection thread chờ DB/API quá lâu | Giới hạn concurrency, timeout và bulkhead |

## 9. Thread-per-connection so với thread pool và event loop

Thread-per-connection không phải lựa chọn duy nhất. Mỗi mô hình phù hợp với workload khác nhau.

| Mô hình | Cách hoạt động | Ưu điểm | Giới hạn |
|---|---|---|---|
| Thread-per-connection | Một thread giữ mỗi connected socket | Code tuần tự, blocking I/O dễ hiểu, cô lập state theo connection | Thread và bộ nhớ tăng theo số connection |
| Thread-per-request / worker pool | Nhiều request được xử lý bởi số worker hữu hạn | Kiểm soát concurrency CPU và công việc ngắn | Worker có thể bị chiếm nếu request block lâu; queue cần giới hạn |
| Event loop / async I/O | Một hoặc vài thread theo dõi nhiều socket non-blocking | Phục vụ nhiều kết nối idle với ít thread | Code bất đồng bộ phức tạp hơn; blocking call có thể làm nghẽn event loop |
| Hybrid | Event loop quản lý I/O, worker pool xử lý tác vụ blocking/CPU | Tách I/O và công việc nặng | Cần quản lý queue, chuyển giao state và backpressure |

### Thread pool không tự động giải quyết mọi vấn đề

Một pool cố định 100 thread giúp giới hạn số tác vụ chạy đồng thời. Nhưng nếu 100 worker đều block chờ một downstream chậm, request mới sẽ xếp hàng. Nếu queue không giới hạn, bộ nhớ vẫn có thể tăng đến mức nguy hiểm. Nếu pool được dùng để giữ 10.000 connection lâu dài, 100 worker không thể đồng thời block trong `recv()` cho cả 10.000 socket.

Vì vậy, cần phân biệt **thread-per-connection** với **thread-per-request**. Một server có thể dùng event loop để giữ nhiều socket và worker pool để chạy request, hoặc dùng một thread cho mỗi connection ở mức tải phù hợp.

### Virtual threads và runtime hiện đại

Một số runtime cung cấp virtual thread hoặc lightweight task để giảm chi phí tạo một execution context cho mỗi connection. Chúng có thể làm mô hình blocking-style dễ mở rộng hơn, nhưng không xóa giới hạn socket, file descriptor/handle, kernel buffers, memory, downstream concurrency hoặc CPU. Cần kiểm tra runtime và thư viện có hỗ trợ blocking/non-blocking tương thích hay không.

Trong CPython thông thường, thread phù hợp với nhiều tác vụ I/O-bound vì thread có thể nhường khi chờ socket; GIL hạn chế thực thi bytecode Python song song cho CPU-bound work trong một process. Điều này không có nghĩa thread không hữu ích cho network I/O, nhưng workload CPU-bound có thể cần process pool, native code hoặc runtime khác.

## 10. Quản lý trạng thái dùng chung giữa các thread

Mỗi connection thread có state riêng, nhưng các thread thường chia sẻ dữ liệu như cache, bộ đếm, bảng session, connection pool hoặc cấu hình. Truy cập đồng thời có thể tạo race condition:

- Hai thread cùng cập nhật một bộ đếm và làm mất một lần tăng.
- Một thread xóa session khi thread khác đang dùng.
- Hai request cập nhật cùng một tài nguyên theo thứ tự không mong muốn.
- Giữ lock trong lúc chờ network hoặc database khiến các thread khác bị chặn.

Biện pháp:

- Giữ state theo connection ở phạm vi thread khi có thể.
- Dùng lock hoặc primitive đồng bộ đúng mục đích cho state chia sẻ.
- Giữ critical section ngắn; không gọi network/database khi đang giữ global lock.
- Dùng queue/message passing để chuyển công việc giữa các thread.
- Đặt timeout cho lock và theo dõi lock contention nếu có.
- Đảm bảo cleanup chạy khi exception, timeout hoặc client disconnect.

Một thread cho mỗi connection không tự làm dữ liệu chia sẻ an toàn. Nó chỉ tách luồng thực thi; trạng thái toàn cục vẫn cần đồng bộ.

## 11. Đọc và ghi TCP đúng cách trong connection thread

TCP là byte stream. Một lần `recv()` có thể trả về ít byte hơn ứng dụng mong đợi; một lần `send()` cũng có thể gửi ít byte hơn buffer đầu vào. Không nên giả định một lần gọi tương ứng một message.

Thread handler cần:

1. Đọc đủ phần header framing theo giao thức ứng dụng.
2. Kiểm tra length trước khi cấp phát buffer.
3. Đọc đủ payload hoặc xử lý EOF/error.
4. Áp dụng giới hạn kích thước và deadline.
5. Gửi response bằng vòng lặp hoặc API bảo đảm gửi đủ như `sendall()` trong Python.

Nếu handler block vô thời hạn trong khi chờ một phần message, một client chậm có thể giữ thread. Vì vậy, framing phải kết hợp timeout và giới hạn byte.

## 12. Chẩn đoán khi server chạm giới hạn

Khi server không nhận thêm client hoặc latency tăng, hãy kiểm tra đồng thời:

| Dấu hiệu | Khả năng | Công cụ/điểm kiểm tra |
|---|---|---|
| Thread count tăng liên tục | Connection không đóng, idle client hoặc leak thread | `ps -L`, `top -H`, Process Explorer |
| `pthread_create` thất bại hoặc runtime không tạo được thread | Hết memory/thread quota hoặc giới hạn process | Log lỗi, cgroup `pids.max`, memory commit |
| `EMFILE` hoặc Too many open files | Process hết file descriptor | `ulimit -n`, `/proc/<PID>/fd`, `lsof` |
| `ENFILE` | Hết file table toàn hệ thống | Kernel logs và system-wide file table limits |
| Accept queue tăng hoặc connect timeout | Ứng dụng accept chậm, burst kết nối hoặc backlog đầy | `ss -ltn`, TCP counters, packet capture |
| CPU cao và context switching tăng | Quá nhiều runnable threads, lock contention hoặc request CPU-bound | `top`, `pidstat`, profiler |
| RSS/commit tăng | Thread stack, connection state, queue hoặc buffer tăng | `ps`, process memory tools, runtime metrics |
| Nhiều socket ESTABLISHED nhưng ít request | Idle keep-alive hoặc client giữ kết nối | `ss -tn`, connection age và application metrics |

Trên Linux, một số lệnh hữu ích:

```bash
ss -ltn
ss -tn state established
ps -o pid,nlwp,comm -p <PID>
lsof -p <PID>
```

Trên Windows:

```powershell
Get-Process -Id <PID> |
  Select-Object Id, ProcessName, Threads, Handles, WorkingSet64
Get-NetTCPConnection -State Established
```

Đừng chỉ nhìn CPU. Server có thể bị giới hạn bởi file descriptor, memory commit, socket buffers, downstream pool hoặc thread quota trong khi CPU còn nhàn. Cần liên hệ thread count và connection count với log của từng connection, thời gian sống, trạng thái socket và queue depth.

## 13. Kiểm thử capacity có kiểm soát

Trước khi triển khai thread-per-connection, kiểm thử với các nhóm client khác nhau:

- Nhiều connection mở nhưng idle.
- Connection gửi request nhỏ đều đặn.
- Client gửi header/body chậm.
- Client không đọc response hoặc đọc rất chậm.
- Request có xử lý CPU-bound.
- Request chờ database hoặc dịch vụ ngoài.
- Burst mở kết nối đồng thời.
- Client disconnect đột ngột hoặc giữ keep-alive lâu.

Theo dõi:

- Active connections và số thread đang sống.
- Số descriptor/handle đang mở.
- RSS, memory commit và socket memory.
- CPU utilization, context switches và lock wait.
- Accept rate, request queue depth và downstream pool usage.
- p50/p95/p99 latency, timeout, reset và lỗi từ chối connection.

Tăng tải từng bước và xác định điểm mà latency hoặc error rate tăng nhanh. Giữ headroom cho burst, tác vụ quản trị, log, health check và kết nối downstream. Không đặt giới hạn active connection đúng bằng giới hạn file descriptor của process vì server còn cần tài nguyên cho các mục đích khác.

## 14. Khi nào nên dùng thread-per-connection?

Mô hình này thường phù hợp khi:

- Số kết nối đồng thời vừa phải và có giới hạn rõ ràng.
- Handler có nhiều bước blocking I/O và code tuần tự giúp đơn giản hóa logic.
- Mỗi connection có state riêng và thời gian sống có thể dự đoán.
- Runtime tạo/quản lý thread hiệu quả trên nền tảng triển khai.
- Có timeout, admission control, giới hạn memory và observability đầy đủ.

Nên cân nhắc worker pool, async I/O hoặc hybrid khi:

- Số kết nối idle rất lớn.
- Client giữ connection lâu nhưng ít truyền dữ liệu.
- Thread stack/handle trở thành giới hạn trước CPU.
- Server cần kiểm soát chặt số tác vụ CPU-bound.
- Downstream có giới hạn concurrency thấp và cần bulkhead rõ ràng.

Không có ngưỡng kết nối cố định đúng cho mọi ứng dụng. Một server xử lý 100 connection nặng có thể cần nhiều tài nguyên hơn server giữ 5.000 connection idle. Quyết định phải dựa trên đo đạc với workload thật.

## 15. Những hiểu lầm cần tránh

**“Thread đang block không dùng tài nguyên.”** Không đúng. Nó có thể không tiêu thụ CPU liên tục nhưng vẫn giữ stack, socket, kernel state và application state.

**“Số thread bằng số core là giới hạn kết nối.”** Không đúng. Thread có thể chờ I/O; số core ảnh hưởng khả năng chạy CPU song song, còn số kết nối bị giới hạn bởi nhiều tài nguyên khác.

**“Tăng backlog sẽ cho phép server phục vụ thêm nhiều client.”** Không đúng. Backlog chứa kết nối đang chờ accept; nó không tăng số thread, descriptor hoặc capacity xử lý đã có.

**“Thread pool giải quyết được mọi overload.”** Không đúng. Pool giới hạn worker nhưng queue không giới hạn vẫn có thể làm bộ nhớ tăng; worker bị block cũng làm throughput giảm.

**“Một thread cho mỗi connection nghĩa là một thread cho mỗi request.”** Không đúng. Một connection keep-alive có thể phục vụ nhiều request tuần tự trên cùng thread.

**“Virtual thread loại bỏ giới hạn tài nguyên.”** Không đúng. Nó giảm chi phí execution context nhưng socket, kernel buffer, memory, CPU và downstream vẫn có giới hạn.

## 16. Checklist triển khai

Trước khi đưa server thread-per-connection vào production:

1. Đặt giới hạn số connection/thread đang hoạt động.
2. Xử lý trường hợp hết slot trước khi tạo thread.
3. Đặt idle timeout, read/write timeout và absolute request deadline.
4. Giới hạn kích thước request, buffer và số request đang chờ.
5. Đóng socket và giải phóng slot trong mọi đường lỗi.
6. Dùng bounded queue và backpressure cho công việc downstream.
7. Đồng bộ state dùng chung; không giữ global lock khi chờ I/O.
8. Đo thread, FD/handle, memory, socket queue, CPU và tail latency.
9. Kiểm thử slow clients, idle connections, burst và downstream outage.
10. Xác định ngưỡng overload và hành vi từ chối/retry rõ ràng.

Thread-per-connection giúp viết TCP server theo luồng xử lý dễ theo dõi: mỗi client có một thread và một connected socket riêng. Mô hình chỉ bền vững khi số thread và connection được giới hạn theo ngân sách bộ nhớ, descriptor, kernel và khả năng xử lý. Khi tải vượt mức phù hợp, bounded worker pool, event loop hoặc kiến trúc hybrid thường giúp kiểm soát tài nguyên tốt hơn.
