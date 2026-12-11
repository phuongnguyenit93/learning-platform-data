# CLOSE-WAIT tăng kéo dài và kiểm tra vòng đời tài nguyên

`CLOSE-WAIT` là trạng thái TCP ở một endpoint sau khi nó nhận FIN từ peer và đã xác nhận FIN đó bằng ACK. FIN cho biết peer đã đóng chiều gửi của nó; TCP stack local đã nhận biết EOF ở chiều dữ liệu đi vào. Kết nối vẫn có thể gửi dữ liệu theo chiều ngược lại, nhưng ứng dụng local cần hoàn tất công việc rồi đóng socket của mình. Khi ứng dụng không đóng socket, kết nối ở lại `CLOSE-WAIT` và tiếp tục giữ file descriptor, bộ nhớ socket cùng các tài nguyên liên quan.

Một vài socket `CLOSE-WAIT` tồn tại ngắn hạn có thể hoàn toàn bình thường. Điều đáng điều tra là số lượng tăng liên tục, tuổi socket kéo dài hoặc không giảm sau khi ứng dụng đã xử lý xong request. Đây thường là dấu hiệu vòng đời connection ở ứng dụng bị bỏ sót: không xử lý EOF, cleanup không chạy sau exception/cancellation, giữ reference đến socket hoặc worker bị kẹt trước bước close.

## 1. CLOSE-WAIT hình thành như thế nào?

TCP là giao thức full-duplex: hai đầu có thể gửi dữ liệu độc lập theo hai chiều. Đóng một chiều gửi không tự động đóng chiều còn lại. Khi endpoint A gọi `close()` hoặc `shutdown(SHUT_WR)`, TCP có thể gửi FIN để báo rằng A sẽ không gửi thêm byte nào. Endpoint B nhận FIN, gửi ACK và chuyển sang `CLOSE-WAIT`.

```mermaid
sequenceDiagram
    participant A as Peer A
    participant B as Local endpoint B
    A->>B: FIN
    B-->>A: ACK
    Note over B: TCP state = CLOSE-WAIT
    Note over B: Ứng dụng B đọc đến EOF và hoàn tất công việc
    B->>A: FIN
    A-->>B: ACK
    Note over B: LAST-ACK rồi CLOSED
```

Ở phía B, TCP stack đã ACK FIN ngay khi xử lý segment. Nhưng ứng dụng B vẫn chịu trách nhiệm quyết định khi nào đóng chiều gửi của mình và giải phóng socket. Vì vậy, `CLOSE-WAIT` thường chỉ ra khoảng thời gian giữa việc TCP nhận FIN và việc ứng dụng gọi thao tác đóng phù hợp.

## 2. FIN có nghĩa là peer đã ngừng gửi, không nhất thiết toàn bộ kết nối đã chết

Khi TCP nhận FIN, nó đảm bảo các byte trước FIN trong cùng luồng đã được giao theo thứ tự. Sau khi ứng dụng đọc hết dữ liệu đó, lời gọi đọc sẽ báo EOF:

- C/POSIX: `recv()` hoặc `read()` trả `0`.
- Python socket: `recv()` trả `b""`.
- Java: `InputStream.read()` trả `-1`.
- Go: `Read()` trả `io.EOF`.

EOF ở đây chỉ cho biết peer không gửi thêm byte ở chiều đó. Local endpoint vẫn có thể gửi response. Đây là TCP half-close.

Một ví dụ hợp lệ là client gửi xong request, gọi `shutdown(SHUT_WR)` để báo không còn byte request, rồi chờ server gửi response. Server đọc đến EOF, xử lý request và vẫn gửi response về client trước khi đóng chiều gửi của server.

Vì thế, ứng dụng không nên đóng ngay mọi socket chỉ vì nhận FIN nếu protocol yêu cầu hoàn tất response hoặc trao đổi cuối cùng. Nhưng sau khi công việc kết thúc, ứng dụng phải đóng socket để TCP rời `CLOSE-WAIT`.

## 3. Vòng đời trạng thái khi đóng TCP

Các trạng thái liên quan thường được nhìn thấy ở hai endpoint khác nhau:

| Trạng thái | Ý nghĩa khái quát |
| --- | --- |
| `ESTABLISHED` | Kết nối đã thiết lập, hai chiều có thể trao đổi dữ liệu |
| `FIN-WAIT-1` | Local đã gửi FIN và đang chờ ACK hoặc FIN từ peer |
| `FIN-WAIT-2` | FIN của local đã được ACK; local chờ peer gửi FIN |
| `CLOSE-WAIT` | Local đã nhận FIN từ peer và chờ ứng dụng local đóng |
| `LAST-ACK` | Local đã gửi FIN sau khi nhận FIN của peer và đang chờ ACK cuối |
| `TIME-WAIT` | Endpoint active-close giữ trạng thái một khoảng thời gian để xử lý segment trễ và bảo vệ kết nối mới |
| `CLOSED` | Không còn TCP connection ở endpoint |

Một đóng kết nối hai chiều có thứ tự thường đi qua các trạng thái khác nhau ở mỗi đầu. `CLOSE-WAIT` ở B có thể đồng thời với `FIN-WAIT-2` ở A: A đã gửi FIN và chờ B đóng chiều gửi còn lại, trong khi B đang chờ ứng dụng của chính nó cleanup.

## 4. Phân biệt CLOSE-WAIT với TIME-WAIT

Hai trạng thái thường bị nhầm nhưng phản ánh hai việc khác nhau:

| Tiêu chí | `CLOSE-WAIT` | `TIME-WAIT` |
| --- | --- | --- |
| Vì sao xuất hiện? | Local nhận FIN từ peer | Local thường là endpoint active-close đã hoàn tất trao đổi FIN/ACK |
| Ai cần thực hiện bước tiếp theo? | Ứng dụng local cần đóng socket | TCP stack tự giữ trạng thái theo timer |
| Kéo dài bất thường thường gợi ý | Ứng dụng không cleanup socket hoặc còn xử lý half-close quá lâu | Nhiều kết nối ngắn, active close hoặc churn kết nối |
| File descriptor ứng dụng | Thường vẫn còn socket được ứng dụng giữ mở | Socket thường đã được ứng dụng đóng; TCP stack giữ trạng thái TIME-WAIT |
| Cách điều tra chính | Code path EOF, close, exception, cancellation và ownership | Connection churn, reuse và phân bố active/passive close |

`TIME-WAIT` không thường đồng nghĩa ứng dụng đang giữ một socket mở. `CLOSE-WAIT` thì thường có file descriptor/socket object còn tồn tại vì ứng dụng chưa hoàn tất close. Do đó, tăng `CLOSE-WAIT` kéo dài cần xem xét vòng đời tài nguyên của process.

## 5. Dấu hiệu CLOSE-WAIT tích lũy

Một số chỉ báo đáng chú ý:

- Số socket `CLOSE-WAIT` tăng dần theo thời gian.
- Socket ở `CLOSE-WAIT` tồn tại lâu hơn thời gian xử lý request dự kiến.
- Số file descriptor của process tăng cùng số `CLOSE-WAIT`.
- RSS hoặc kernel socket memory tăng theo số connection chưa đóng.
- Worker/thread hoặc task gắn với connection vẫn còn nhưng không tiến triển.
- Client/peer đã đóng chiều gửi, nhưng server không phát FIN chiều còn lại.
- Process dần gặp `EMFILE` khi `accept()` hoặc mở file/socket mới.

Không chỉ đếm tổng socket trên máy. Cần nhóm theo PID, local/remote address, port, tuổi connection và service instance. Một process khác có thể tạo ra phần lớn `CLOSE-WAIT`, trong khi process đang bị báo lỗi không phải thủ phạm.

## 6. Nguyên nhân thường gặp trong ứng dụng

| Nguyên nhân | Cách dẫn đến CLOSE-WAIT kéo dài | Dấu hiệu trong ứng dụng |
| --- | --- | --- |
| Không xử lý EOF | Read loop dừng hoặc bỏ qua `recv() == 0` mà không đóng socket | Connection object vẫn còn trong map/pool |
| Thiếu `finally`/defer/try-with-resources | Exception thoát khỏi handler trước khi close | CLOSE-WAIT tăng khi có lỗi hoặc timeout |
| Cancellation không cleanup | Task bị hủy nhưng socket không được đóng | Task cancelled nhưng FD vẫn mở |
| Worker bị block | Ứng dụng đã nhận EOF nhưng chờ database, queue hoặc lock vô hạn | Stack trace nằm trong dependency hoặc lock |
| Giữ reference ngoài ý muốn | Socket còn nằm trong collection, callback hoặc timer | Heap/reference graph còn giữ connection |
| Duplicate file descriptor | Một descriptor đã close nhưng bản `dup()`/descriptor kế thừa vẫn giữ socket | Số FD giảm ít hơn dự kiến; process/fork giữ handle khác |
| Connection pool sai vòng đời | Socket half-closed vẫn được trả về pool như connection có thể tái sử dụng | Lỗi ghi trên socket đã EOF hoặc entry pool không bị loại |
| Lỗi xử lý TLS/protocol | EOF/close alert không được chuyển đúng lên lifecycle handler | TLS session hoặc wrapper còn giữ underlying socket |

Một lỗi thường gặp là vòng lặp chỉ xử lý khi có dữ liệu nhưng không có nhánh cho EOF. Khi `recv()` trả `b""`, code thoát khỏi vòng lặp nhưng không gọi `close()` hoặc không xóa connection khỏi cấu trúc quản lý.

## 7. Kiểm tra socket và process trên Linux

Đếm socket `CLOSE-WAIT`:

```bash
ss -tan state close-wait
ss -tan state close-wait | wc -l
```

Xem process sở hữu socket:

```bash
sudo ss -tanp state close-wait
```

Xem trạng thái và queue tổng quan:

```bash
ss -s
ss -tanp
```

Đếm file descriptor của process (thay `PID` bằng process ID thực):

```bash
ls /proc/PID/fd | wc -l
```

Xem giới hạn FD của process:

```bash
cat /proc/PID/limits | grep -i 'open files'
```

`ss -p` có thể cần quyền phù hợp để hiện process/PID. Nếu không thấy process, chạy với quyền quản trị hoặc kiểm tra trong đúng network namespace/container nơi socket tồn tại.

## 8. Xem chi tiết descriptor bằng lsof

`lsof` giúp liên hệ socket với process và file descriptor:

```bash
# Liệt kê TCP socket ở CLOSE_WAIT
sudo lsof -nP -iTCP -sTCP:CLOSE_WAIT

# Xem tất cả FD của một process
sudo lsof -nP -p PID
```

Đối chiếu local/remote tuple trong `lsof` với `ss` để tìm connection cụ thể. Nếu một process có nhiều FD cùng remote endpoint, hãy kiểm tra code path tạo connection và cách pool tái sử dụng socket.

Trong container, PID hiển thị từ host và PID bên trong namespace có thể khác nhau. Hãy xác định đúng process/container và network namespace trước khi kết luận.

## 9. Theo dõi FIN, ACK và thời điểm ứng dụng đọc EOF

Packet capture giúp xác nhận peer đã gửi FIN và local TCP stack đã ACK hay chưa. Ví dụ:

```bash
sudo tcpdump -nn -i any 'host 198.51.100.20 and tcp port 9000' -w close-wait.pcap
```

Trong Wireshark, lọc theo flow hoặc cờ FIN:

```text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.stream eq 0
```

Đọc trình tự packet:

1. Peer gửi FIN.
2. Local trả ACK cho FIN.
3. Local tiếp tục có thể gửi dữ liệu nếu ứng dụng còn response.
4. Khi ứng dụng local đóng chiều gửi, local phát FIN.
5. Peer ACK FIN và hai phía hoàn tất đóng theo state machine.

Nếu thấy FIN từ peer và ACK từ local nhưng không có FIN chiều ngược lại trong thời gian dài, điều đó phù hợp với `CLOSE-WAIT`. Tuy nhiên packet capture không thể tự xác định code path nào quên close; cần liên hệ timestamp với log, stack trace và FD owner.

## 10. Kiểm tra giới hạn FD và lỗi EMFILE

Mỗi socket được process giữ thường tiêu thụ một file descriptor. Nếu CLOSE-WAIT tích lũy, process có thể dần chạm `RLIMIT_NOFILE`. Khi hết FD, thao tác như `accept()`, `socket()`, `open()` có thể thất bại với `EMFILE`.

Kiểm tra:

```bash
# Giới hạn mềm của shell hiện tại
ulimit -n

# Giới hạn của process đang chạy
cat /proc/PID/limits | grep -i 'open files'

# Số descriptor đang mở
find /proc/PID/fd -maxdepth 1 -type l | wc -l
```

Không nên chỉ tăng `ulimit -n` để che triệu chứng. Nếu code không đóng socket, tăng giới hạn chỉ kéo dài thời gian trước khi cạn tài nguyên và có thể làm process giữ thêm nhiều kernel memory. Sửa lifecycle trước, sau đó đặt FD limit theo tải hợp lệ và ngân sách hệ thống.

## 11. Dùng strace để tìm đường code thiếu close

`strace` có thể quan sát system call của process, ví dụ `recvfrom`, `read`, `shutdown`, `close`, `accept` và `epoll_wait`:

```bash
sudo strace -ff -tt -p PID \
  -e trace=accept,accept4,recvfrom,recvmsg,read,shutdown,close,epoll_wait
```

Khi điều tra, tìm các dấu hiệu:

- `recv()`/`read()` trả `0` nhưng không có `close()` tương ứng.
- Handler nhận EOF rồi bị block ở một syscall khác.
- Descriptor được nhân bản bằng `dup()` hoặc kế thừa qua process khác.
- `close()` chỉ xảy ra sau thời gian dài hoặc không xảy ra trên một nhánh lỗi.

Attach tracing vào production có overhead và có thể tạo lượng log lớn. Dùng thời gian ngắn, lọc PID/thread khi phù hợp và tuân theo quy trình vận hành. Với service tải cao, eBPF hoặc tracing framework có thể cung cấp quan sát ít xâm lấn hơn tùy môi trường.

## 12. Viết cleanup an toàn khi nhận EOF

Với một kết nối TCP xử lý một request rồi đóng, có thể tổ chức code để socket luôn được đóng trong `finally`:

```python
def handle_connection(conn):
    try:
        chunks = []
        while True:
            data = conn.recv(65536)
            if data == b"":
                # Peer đã đóng chiều gửi; dữ liệu trước FIN đã được đọc hết.
                break
            chunks.append(data)

        request = b"".join(chunks)
        response = process_request(request)
        conn.sendall(response)
    finally:
        conn.close()
```

Ví dụ này giả định EOF là ranh giới kết thúc request và mỗi connection chỉ xử lý một request. Với HTTP keep-alive hoặc protocol có nhiều message trên cùng TCP stream, cần dùng framing (length prefix, delimiter hoặc quy tắc protocol) thay vì đợi EOF để xác định message boundary. Nếu peer half-close sau request và server cần gửi response, server có thể đọc đến EOF, gửi response rồi mới close như trong ví dụ.

Với Python, `with conn:` cũng có thể quản lý close khi thoát khỏi block:

```python
def handle_connection(conn):
    with conn:
        request = read_request_until_protocol_boundary(conn)
        response = process_request(request)
        conn.sendall(response)
```

Hàm `read_request_until_protocol_boundary()` phải tuân theo framing của ứng dụng và xử lý EOF/timeout rõ ràng. Context manager bảo đảm close khi block kết thúc, kể cả khi exception thoát ra.

## 13. Cleanup trong async/event-driven application

Trong ứng dụng async, nhận EOF thường được biểu diễn bằng kết quả đọc rỗng hoặc exception tùy framework. Cleanup phải chạy trong nhánh thành công, lỗi và cancellation.

Ví dụ với Python `asyncio`:

```python
async def handle_client(reader, writer):
    try:
        request = await reader.read()  # Trả b"" khi peer đóng chiều gửi
        if request:
            response = process_request(request)
            writer.write(response)
            await writer.drain()
    finally:
        writer.close()
        await writer.wait_closed()
```

Đây là ví dụ đơn giản với protocol kết thúc request bằng EOF. Với protocol có framing, nên đọc theo length/delimiter và áp dụng giới hạn kích thước/timeouts. `finally` là nơi phù hợp để bắt đầu cleanup, nhưng hệ thống thực tế cũng cần đảm bảo cancellation không làm bỏ qua việc chờ đóng writer; có thể dùng helper cleanup được framework hỗ trợ.

Trong event loop, hãy xử lý sự kiện EOF/half-close của channel và gỡ connection khỏi registry/pool sau khi response cuối cùng được gửi hoặc khi policy quyết định đóng. Đừng chỉ dừng read interest rồi quên giải phóng object.

## 14. close() và shutdown() khác nhau thế nào?

Hai API có mục đích liên quan nhưng không đồng nhất:

| API | Ý nghĩa |
| --- | --- |
| `shutdown(SHUT_WR)` | Ngừng gửi dữ liệu ở chiều local; TCP gửi FIN khi phù hợp, nhưng socket vẫn có thể đọc dữ liệu từ peer |
| `shutdown(SHUT_RD)` | Ngừng nhận ở chiều local theo semantics hệ điều hành; không phải cách thông thường để hoàn tất đóng TCP |
| `shutdown(SHUT_RDWR)` | Tắt cả hai hướng I/O ở socket |
| `close()` | Đóng file descriptor hiện tại; khi reference cuối cùng đến socket được đóng, kernel thực hiện quy trình TCP close theo trạng thái và options |

`shutdown(SHUT_WR)` hữu ích cho half-close khi ứng dụng đã gửi hết request nhưng còn chờ response. `close()` giải phóng descriptor hiện tại, nhưng nếu socket có descriptor khác do `dup()`, `fork()` hoặc wrapper sở hữu, underlying socket có thể vẫn còn reference. Vì vậy, cần kiểm tra ownership và mọi bản sao descriptor khi socket vẫn tồn tại sau một lệnh close.

## 15. Connection pool và socket đã half-close

Connection pool không nên trả socket đã nhận EOF hoặc đã ở trạng thái half-closed về danh sách connection sẵn sàng tái sử dụng. Một socket TCP có thể còn gửi được sau khi peer đã đóng chiều gửi, nhưng khả năng đó chỉ phù hợp nếu protocol và pool được thiết kế rõ cho half-close.

Các nguyên tắc:

- Đánh dấu connection không còn khả năng nhận request mới khi đọc EOF.
- Không cấp connection đó cho request mới chỉ vì write path còn hoạt động.
- Hoàn tất response đang dở nếu protocol yêu cầu, rồi đóng và loại khỏi pool.
- Xóa entry khỏi map/registry và hủy timer/callback giữ reference.
- Khi pool health-check thất bại hoặc nhận EOF, đóng và thay connection theo policy.
- Không retry request có side effect một cách mù quáng chỉ vì socket đóng; cần semantics idempotency hoặc request ID.

## 16. Quy trình chẩn đoán CLOSE-WAIT tăng kéo dài

1. **Xác định phạm vi:** đếm `CLOSE-WAIT` theo PID, local port, remote endpoint và network namespace.
2. **Đo xu hướng:** ghi số lượng và tuổi socket theo chu kỳ; xác định connection mới có tiếp tục vào `CLOSE-WAIT` hay socket cũ không được đóng.
3. **Đối chiếu FD:** so số `CLOSE-WAIT` với FD count, `RLIMIT_NOFILE`, RSS và kernel socket memory.
4. **Xem packet:** xác nhận peer gửi FIN và local ACK; kiểm tra có FIN chiều ngược lại hay không.
5. **Tìm owner:** dùng `ss -p`, `lsof` và PID/thread để xác định process sở hữu socket.
6. **Kiểm tra code path:** tìm nơi xử lý `recv() == 0`/EOF, exception, timeout, cancellation và cleanup.
7. **Kiểm tra blocking:** lấy stack trace hoặc syscall trace để xem worker đang chờ lock, database, queue hay I/O khác.
8. **Kiểm tra descriptor ownership:** rà soát `dup()`, fork, wrapper, pool, callback và reference còn giữ socket.
9. **Sửa và xác minh:** đảm bảo mọi nhánh kết thúc đều close, chạy tải thử và theo dõi `CLOSE-WAIT`/FD trở về baseline.

## 17. Các dấu hiệu và hướng xử lý

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `CLOSE-WAIT` tăng đều ở một PID | Handler không close sau EOF hoặc giữ reference | Kiểm tra read loop, `finally`, registry và pool |
| CLOSE-WAIT chỉ tăng khi có exception | Nhánh lỗi bỏ qua cleanup | Đưa cleanup vào `finally`/defer/RAII và kiểm tra cancellation |
| CLOSE-WAIT tăng cùng FD count | Socket descriptor chưa được giải phóng | Dùng `lsof`, `/proc/PID/fd`, `ss -p` tìm owner |
| FD count tăng nhưng CLOSE-WAIT không tăng | Có thể leak file, pipe, socket state khác hoặc descriptor duplicate | Phân loại FD bằng `lsof` và kiểm tra lifecycle tổng thể |
| Peer gửi FIN, local ACK nhưng không có FIN local | Ứng dụng chưa đóng chiều gửi | Tìm task/worker đang giữ connection và xử lý half-close |
| Process có nhiều thread bị block | Worker không đến được cleanup | Lấy stack trace, kiểm tra lock/dependency timeout |
| Socket vẫn tồn tại sau `close()` ở một code path | Descriptor khác/reference khác còn giữ socket | Rà soát `dup`, fork, wrapper và ownership |
| Số CLOSE-WAIT giảm sau restart | Resource được giải phóng cùng process | Xem restart là biện pháp khôi phục tạm thời; tìm và sửa leak gốc |

## 18. Những điểm cần nhớ

- `CLOSE-WAIT` xuất hiện khi local nhận FIN từ peer, ACK FIN và chờ ứng dụng local đóng socket.
- FIN chỉ đóng chiều gửi của peer; local vẫn có thể gửi response trong một TCP half-close.
- `recv()` trả `0` (hoặc `b""` trong Python) là EOF sau khi dữ liệu trước FIN đã được đọc hết.
- Một số CLOSE-WAIT ngắn hạn là bình thường; số lượng/tuổi tăng kéo dài thường gợi ý lifecycle hoặc cleanup issue.
- `CLOSE-WAIT` khác `TIME-WAIT`: ứng dụng thường vẫn giữ socket/FD trong CLOSE-WAIT, còn TIME-WAIT do TCP stack duy trì sau khi đóng.
- Kiểm tra `ss -tanp state close-wait`, `lsof`, `/proc/PID/fd`, process limits và packet FIN/ACK.
- Mọi nhánh thành công, exception, timeout và cancellation đều cần cleanup đúng cách.
- Connection pool phải loại socket đã EOF/half-closed khỏi tập connection sẵn sàng tái sử dụng.
- `shutdown(SHUT_WR)` hỗ trợ half-close; `close()` giải phóng descriptor hiện tại, nhưng duplicate references có thể giữ socket sống.
- Sửa nguyên nhân gốc trong ownership/cleanup; restart hoặc tăng FD limit chỉ có thể che triệu chứng tạm thời.
