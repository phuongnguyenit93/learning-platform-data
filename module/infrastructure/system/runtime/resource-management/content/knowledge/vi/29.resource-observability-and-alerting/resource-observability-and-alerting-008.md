# Đo open file descriptor, socket và trạng thái kết nối

## 1. Vì sao phải quan sát file descriptor và socket?

Trên Linux, process sử dụng file descriptor (FD) để truy cập file, socket, pipe, terminal, event descriptor và nhiều loại kernel object khác. Mỗi FD là một số nguyên nhỏ trong bảng descriptor của process; nó tham chiếu tới một open file description hoặc kernel object tương ứng.

Một Java service có thể mở FD khi đọc file, nhận kết nối TCP, gọi HTTP, mở JDBC connection, tạo pipe cho process con hoặc đăng ký epoll/eventfd. Nếu FD bị giữ lâu hơn lifecycle dự kiến, process có thể gặp `Too many open files`, không accept được kết nối mới, không mở được log/temp file hoặc không tạo được socket.

Quan sát cần trả lời được bốn câu hỏi:

1. Process đang giữ bao nhiêu FD so với giới hạn thực tế?
2. FD thuộc loại nào: regular file, socket, pipe, eventfd, epoll hay loại khác?
3. Socket đang ở trạng thái TCP/Unix nào và có xu hướng tăng bất thường không?
4. Connection pool có đang giữ nhiều kết nối active/idle hoặc nhiều caller chờ hơn thiết kế không?

Không nên gộp các số này thành một metric duy nhất. FD count, socket state, connection pool active và request in-flight đo các lớp khác nhau của lifecycle.

## 2. File descriptor là gì?

Trong Unix/Linux, FD là một chỉ số trong bảng descriptor của một process. Các API như `open()`, `socket()`, `accept()`, `pipe()` hoặc `eventfd()` có thể trả về FD mới. Khi ứng dụng gọi `close()`, descriptor được giải phóng khỏi bảng process; kernel object bên dưới có thể tiếp tục tồn tại nếu còn reference khác hoặc protocol state cần duy trì.

Một process Java thường có FD cho:

- File cấu hình, log, file tạm, file upload/download.
- Socket TCP cho HTTP, JDBC, message broker hoặc service-to-service.
- Unix domain socket dùng cho IPC.
- Pipe giữa process cha/con và các stream của `Process`.
- `epoll`, `eventfd`, `timerfd`, `inotify` hoặc descriptor do native library tạo.
- JAR/ZIP file, `FileChannel`, `WatchService` và resource của thư viện.

FD count không bằng số request. Một HTTP/1.1 connection keep-alive có thể phục vụ nhiều request tuần tự; HTTP/2 có thể multiplex nhiều stream trên một socket; một request cũng có thể mở nhiều file/socket trong lúc xử lý.

## 3. Giới hạn FD ở process và toàn hệ thống

Trên Linux có nhiều lớp giới hạn:

| Giới hạn | Phạm vi | Cách kiểm tra |
|---|---|---|
| `RLIMIT_NOFILE` soft/hard | Mỗi process | `/proc/<pid>/limits`, `prlimit`, `ulimit -n` trong đúng shell/session |
| `fs.nr_open` | Trần kernel cho giới hạn FD của một process | `/proc/sys/fs/nr_open` |
| `fs.file-max` | Tổng số file handles được kernel cho phép toàn hệ thống | `/proc/sys/fs/file-max` |
| File handles đang dùng | Toàn hệ thống | `/proc/sys/fs/file-nr` |

`ulimit -n` chỉ cho biết giới hạn của shell đang chạy lệnh. Nó không nhất thiết phản ánh process Java đã được systemd, container runtime hoặc orchestrator khởi chạy với giới hạn nào. Khi điều tra production, ưu tiên `/proc/<pid>/limits` hoặc `prlimit --pid <pid>`.

Có thể xem giới hạn và trạng thái toàn hệ thống bằng:

```bash
cat /proc/sys/fs/nr_open
cat /proc/sys/fs/file-max
cat /proc/sys/fs/file-nr
prlimit --pid 12345 --nofile
```

Trên Linux, `file-nr` thường hiển thị ba số: file handles đã cấp phát, số handle chưa dùng trong phần đã cấp phát và giới hạn tối đa. Cách diễn giải trường thứ hai có khác biệt theo kernel; trên nhiều kernel hiện đại giá trị này luôn bằng 0. Dùng số thứ nhất so với giới hạn thứ ba để theo dõi áp lực file handle toàn host, đồng thời nhớ rằng đây không phải open FD count riêng của JVM.

Lỗi thường gặp:

- `EMFILE`: process đã chạm giới hạn FD riêng của nó.
- `ENFILE`: giới hạn file handles toàn hệ thống đã bị chạm.
- `EADDRNOTAVAIL`: có thể không còn địa chỉ/ephemeral port phù hợp cho bind/connect; không phải lỗi FD thuần túy.
- `ENOBUFS`/`ENOMEM`: kernel không cấp được buffer/resource mạng; cần xem socket memory và memory pressure.

Tăng `nofile` có thể xử lý giới hạn cấu hình quá thấp, nhưng không sửa FD leak. Giới hạn cao hơn cũng làm process có thể giữ nhiều socket/file hơn và tăng áp lực lên host.

## 4. Đếm FD của process trên Linux

Kernel hiển thị descriptor của process trong `/proc/<pid>/fd`. Mỗi entry là một symbolic link tới file hoặc kernel object.

```bash
PID=12345

# Liệt kê FD và đích symbolic link
ls -l /proc/$PID/fd

# Đếm số descriptor đang mở
find /proc/$PID/fd -mindepth 1 -maxdepth 1 -type l | wc -l

# Xem giới hạn open files của đúng process
grep -i 'open files' /proc/$PID/limits
```

Các đích thường thấy:

- `/var/log/app.log`: regular file.
- `socket:[123456]`: socket inode.
- `pipe:[123456]`: pipe.
- `anon_inode:[eventpoll]`: epoll descriptor.
- `anon_inode:[eventfd]`: eventfd.
- `/path/to/file (deleted)`: file đã bị unlink nhưng process vẫn giữ FD.

Quyền đọc `/proc/<pid>/fd` có thể bị hạn chế bởi user, ptrace access checks, container PID namespace hoặc security policy. Nếu không đọc được từ container, thu thập từ host/agent có quyền phù hợp.

## 5. Dùng lsof để phân loại FD

`lsof` liệt kê các file/object mà process đang mở. Các lệnh thường dùng:

```bash
# Toàn bộ FD của process
lsof -nP -p 12345

# Chỉ các network endpoint của process
lsof -nP -a -p 12345 -i

# Socket TCP/UDP trên host
lsof -nP -i

# File đã bị xóa khỏi directory nhưng vẫn đang được mở
lsof -nP +L1 -p 12345
```

Ý nghĩa option:

- `-n`: không phân giải hostname.
- `-P`: không phân giải port thành service name.
- `-p`: giới hạn theo PID.
- `-i`: lọc network files.
- `+L1`: tìm file có link count nhỏ hơn 1, thường là deleted-but-open.

Khi output dài, nhóm theo `TYPE`, `NAME`, socket endpoint hoặc inode để biết loại FD nào tăng. `lsof` có thể tốn thời gian với process có hàng chục nghìn FD; trong incident lớn, bắt đầu bằng `/proc/<pid>/fd` count và `ss -s`, sau đó drill down có mục tiêu.

File bị xóa nhưng vẫn mở là một trường hợp quan trọng: directory entry đã mất nhưng disk blocks chưa được giải phóng cho tới khi FD cuối cùng đóng. Điều này có thể làm disk usage vẫn cao dù file không còn xuất hiện trong `ls`.

## 6. Xem chi tiết một FD qua fdinfo

`/proc/<pid>/fdinfo/<fd>` cung cấp metadata của descriptor, tùy loại FD:

```bash
cat /proc/12345/fdinfo/17
```

Có thể thấy các trường như `pos`, `flags`, `mnt_id`, `ino`; với một số descriptor đặc biệt có thêm metadata riêng. Đây là dữ liệu hỗ trợ xác định file/descriptor và trạng thái open flags, không phải API portable cho mọi loại FD.

Nếu một process giữ nhiều FD trỏ cùng một file path hoặc socket inode, hãy kiểm tra xem đó là thiết kế hợp lệ (nhiều worker/channel) hay mỗi lần xử lý lại mở thêm mà không đóng.

## 7. Đếm socket và xem trạng thái bằng ss

Trên Linux, `ss` là công cụ chính để quan sát socket. Các lệnh hữu ích:

```bash
# Tổng quan socket trên host
ss -s

# Tất cả TCP socket, không phân giải tên, kèm process nếu có quyền
ss -tanp

# Kết nối TCP đang established
ss -tan state established

# Socket đang listen
ss -ltnp

# UDP socket
ss -uanp

# Unix domain socket
ss -xap
```

Option phổ biến:

- `-t`: TCP.
- `-u`: UDP.
- `-x`: Unix domain socket.
- `-a`: tất cả trạng thái được hiển thị, không chỉ connected/listening mặc định.
- `-l`: listening sockets.
- `-n`: numeric address/port.
- `-p`: process sử dụng socket nếu quyền cho phép.
- `-i`: thông tin TCP nội bộ như RTT/retransmission/congestion details tùy kernel.
- `-m`: socket memory accounting.
- `-o`: timer thông tin của socket.

Để điều tra một process, có thể lọc theo PID với `ss -tanp` rồi đối chiếu endpoint/PID. `ss` quan sát socket trong network namespace hiện tại; chạy trong container có thể chỉ thấy namespace của container. Muốn thấy toàn host hoặc container khác, cần chạy ở namespace/host phù hợp.

## 8. Các trạng thái TCP cần hiểu

TCP có state machine. Một số trạng thái thường gặp trong output `ss`:

| State | Ý nghĩa khái quát | Điều cần kiểm tra |
|---|---|---|
| `LISTEN` | Socket server chờ kết nối mới | Số listener, backlog và accept rate |
| `SYN-SENT` | Client đã gửi SYN và đang chờ SYN-ACK | Connect timeout, route/firewall, server reachability |
| `SYN-RECV` | Server nhận SYN và chờ hoàn tất handshake | Connection burst, backlog, SYN flood/proxy/load balancer |
| `ESTAB` | Kết nối đã thiết lập | Active/idle pool, request multiplexing, connection lifetime |
| `FIN-WAIT-1` | Local endpoint đã bắt đầu đóng và chờ ACK/FIN | Peer chậm đóng hoặc network issue |
| `FIN-WAIT-2` | Đã nhận ACK cho FIN, chờ peer đóng | Half-close kéo dài, peer lifecycle |
| `CLOSE-WAIT` | Peer đã đóng; local application chưa đóng socket | Thường cần kiểm tra app có bỏ quên close hay không |
| `LAST-ACK` | Local đang chờ ACK cuối sau khi gửi FIN | Close handshake chưa hoàn tất |
| `TIME-WAIT` | Kernel giữ state sau khi đóng để xử lý segment trễ và bảo vệ sequence reuse | Connection churn, ephemeral port pressure |
| `CLOSING` | Hai bên gửi FIN gần như đồng thời | Đóng đồng thời; thường cần xem cùng FIN state khác |

Tên state trong `ss` thường được viết dạng `ESTAB`, `SYN-SENT`, `CLOSE-WAIT`, `TIME-WAIT`.

## 9. CLOSE_WAIT và TIME_WAIT không giống nhau

Hai trạng thái thường bị nhầm:

- **CLOSE_WAIT:** peer đã gửi FIN và local TCP stack đã nhận. Ứng dụng local cần đóng socket để hoàn tất quá trình close. Nếu số `CLOSE_WAIT` tăng liên tục và giữ lâu, thường cần kiểm tra code path không close response body, socket hoặc connection.
- **TIME_WAIT:** local endpoint đã hoàn tất close theo TCP và kernel giữ lại state một thời gian. Socket FD của process thường đã được đóng; vì vậy nhiều `TIME_WAIT` không tự động có nghĩa process đang giữ nhiều FD mở.

`TIME_WAIT` cao có thể phản ánh connection churn: tạo/đóng quá nhiều kết nối ngắn hạn. Điều này có thể gây áp lực ephemeral port, NAT/conntrack table hoặc kernel networking state. Hướng xử lý thường là connection reuse/keep-alive, pool sizing hợp lý và kiểm tra connection lifecycle, không phải chỉ tăng FD limit.

`CLOSE_WAIT` cao kéo dài thường đáng nghi hơn về FD/socket leak ở application, nhưng vẫn cần xác nhận process sở hữu socket và lifecycle thực tế. Một số giao thức/ứng dụng có chủ đích giữ half-close; phải so với expected behavior.

## 10. Listener, accepted socket và backlog

Một TCP server thường có ít nhất một listening socket và nhiều accepted sockets. Listener FD không tăng theo từng client; mỗi kết nối accepted thường có socket FD riêng.

Quan sát:

```bash
# TCP listener và process sở hữu
ss -ltnp

# Tổng quan socket queue và state
ss -tanp
```

Trong output `ss -ltn`, cột `Recv-Q`/`Send-Q` có ý nghĩa khác nhau theo socket state. Với listener, queue có thể phản ánh số connection đang chờ accept và backlog cấu hình/được hỗ trợ; với established socket, các cột thể hiện dữ liệu đang chờ nhận/gửi. Đọc đúng loại socket trước khi diễn giải queue.

Nếu listener có backlog đầy hoặc accept rate thấp, vấn đề có thể là worker/accept loop không theo kịp, không phải FD leak. Cần theo dõi accepted connection rate, active handler, executor queue và latency cùng socket metrics.

## 11. Socket count không bằng connection count ở tầng ứng dụng

Một socket TCP có thể được dùng bởi nhiều logical request:

- HTTP/1.1 keep-alive tái sử dụng một connection cho nhiều request tuần tự.
- HTTP/2 multiplex nhiều stream đồng thời trên một TCP connection.
- JDBC pool giữ physical connection idle để dùng lại.
- Proxy/load balancer có thể tạo hai socket cho một logical client request.
- Một application connection pool có thể quản lý logical lease trên physical socket.

Vì vậy, số socket `ESTAB` không bằng số request in-flight, số HTTP stream hay số connection lease trong pool. Cần đo cả OS socket và application-level pool/stream metrics.

## 12. Quan sát connection pool

Với JDBC pool, theo dõi tối thiểu:

- `active`: connection đang được borrower sử dụng.
- `idle`: physical connection sẵn sàng cho borrower.
- `total`: tổng connection do pool quản lý.
- `pending`/waiters: số thread đang chờ connection.
- Acquire latency và acquire timeout count.
- Connection usage duration và leak detection events.
- Connection creation/validation failure và eviction count.

Ví dụ với HikariCP, `HikariPoolMXBean` cung cấp các số liệu như active, idle, total connections và threads awaiting connection; metric integration có thể expose chúng qua Micrometer/JMX tùy cấu hình.

Với HTTP client pool, tìm metric tương đương: leased/available/pending connections, route/host pool size, connection creation, reuse, idle eviction, max-per-route và total max. Tên metric/API phụ thuộc client library.

Không chỉ nhìn `total connections`. Pool có thể giữ nhiều idle socket một cách hợp lệ; dấu hiệu nghẽn thường là active gần max kéo dài, pending tăng, acquire latency cao và timeout. Ngược lại, OS FD tăng nhưng pool metrics ổn định có thể chỉ ra FD khác như file, pipe, direct native library hoặc socket ngoài pool.

## 13. Đo FD trực tiếp từ JVM bằng JMX

Trên các JVM hỗ trợ Unix management extension, có thể lấy open FD count và max FD count qua `com.sun.management.UnixOperatingSystemMXBean`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.OperatingSystemMXBean;
import com.sun.management.UnixOperatingSystemMXBean;

public final class FileDescriptorMetrics {
    public static void report() {
        OperatingSystemMXBean bean = ManagementFactory.getOperatingSystemMXBean();
        if (bean instanceof UnixOperatingSystemMXBean unix) {
            long open = unix.getOpenFileDescriptorCount();
            long max = unix.getMaxFileDescriptorCount();
            double ratio = max > 0 ? (double) open / max : Double.NaN;
            System.out.printf("fd_open=%d fd_max=%d fd_ratio=%.3f%n",
                    open, max, ratio);
        }
    }
}
```

Đây là extension của JDK management trên Unix-like systems, không phải API Java SE portable cho mọi OS/JVM. Cần kiểm tra JDK/vendor và module `jdk.management` trong runtime image. Không nên giả định Windows có cùng interface/semantics.

Số liệu JMX là process-level snapshot. Nó không phân loại FD theo file/socket; kết hợp `/proc`, `lsof` và `ss` để drill down. Khi export metric, dùng gauge `process_open_fds`, `process_max_fds` và ratio; không ghi path hoặc FD number thành label vì cardinality cao.

## 14. Đo socket memory và TCP pressure

Số lượng socket không nói hết chi phí mạng. Mỗi socket có thể giữ send/receive buffer, TCP control state và kernel memory. Dùng:

```bash
# Socket summary
ss -s

# Socket memory details
ss -tanm

# TCP internal details
ss -tani
```

`ss -m` có thể hiển thị các giá trị như receive allocation, send allocation, forward allocation, backlog và socket memory tùy kernel. Đây là số liệu kernel socket accounting, không phải toàn bộ heap/native memory của Java process.

Khi socket count ổn định nhưng memory/network pressure tăng, kiểm tra buffer size, throughput, retransmission, receive queue, send queue và application có đọc/ghi kịp không. Một peer chậm có thể làm send queue/buffer giữ dữ liệu lâu hơn.

## 15. Phân biệt FD leak, socket leak và connection pool saturation

| Dấu hiệu | Giả thuyết | Cần xác minh |
|---|---|---|
| FD count tăng đều theo request, không giảm sau khi traffic hạ | FD leak | `/proc/<pid>/fd`, lsof theo type/path, ownership/close path |
| `CLOSE_WAIT` tăng và giữ lâu | Local app chưa close socket | PID/FD mapping, HTTP body/stream/connection close |
| `TIME_WAIT` cao nhưng FD process không cao | Connection churn | Client connect rate, keep-alive/pool reuse, ephemeral ports |
| Pool active gần max, pending tăng, FD count ổn định | Pool saturation | Borrow duration, slow query, leaked lease, downstream latency |
| FD gần RLIMIT_NOFILE, socket count thấp | File/pipe/event FD leak hoặc workload file-heavy | lsof type, `/proc/<pid>/fd`, deleted-open files |
| FD count thấp nhưng `EMFILE` xảy ra ở child process | Child có RLIMIT khác hoặc FD inheritance | `/proc/<child>/limits`, process launch configuration |
| `ENFILE` hoặc system-wide file handles cao | Host-wide file handle pressure | `/proc/sys/fs/file-nr`, host processes và kernel limit |
| `EADDRNOTAVAIL` và nhiều `TIME_WAIT` | Ephemeral port exhaustion/churn | Local address/port range, NAT/conntrack, connect rate |

Các dấu hiệu là gợi ý, không phải kết luận. Một service có workload hợp lệ cũng có thể có FD count cao và pool active gần max trong peak; hãy so với baseline, capacity và thời gian giữ resource.

## 16. Quy trình điều tra FD tăng bất thường

1. **Xác định process và namespace:** lấy PID host/container, user và network namespace.
2. **Đọc limit:** kiểm tra `/proc/<pid>/limits` và giới hạn system-wide.
3. **Lấy baseline:** open FD count, socket count, pool active/idle/pending và traffic.
4. **Phân loại FD:** `/proc/<pid>/fd`, `lsof -p`, group theo TYPE/NAME/inode.
5. **Phân loại socket:** `ss -tanp`, `ss -uanp`, `ss -xap`; xem TCP state và endpoint.
6. **Tìm growth pattern:** so sánh theo thời gian, sau khi traffic giảm và sau khi workload kết thúc.
7. **Đối chiếu owner:** map FD/socket tới component, connection pool, stream hoặc library tạo nó.
8. **Kiểm tra close path:** success, exception, timeout, cancel, retry và shutdown.
9. **Xác minh bằng test:** lặp workload và xem FD count có plateau/return về baseline không.
10. **Sửa root cause:** ownership/cleanup, pool config, keep-alive, concurrency hoặc OS limit phù hợp.

Không chỉ chụp một snapshot rồi kết luận leak. Pool và keep-alive có thể giữ resource idle có chủ đích; leak thường thể hiện qua xu hướng tăng không giới hạn hoặc không trở về mức ổn định sau workload.

## 17. Ví dụ phân tích CLOSE_WAIT

Giả sử `ss -tanp state close-wait` cho thấy hàng trăm socket `CLOSE-WAIT` thuộc PID Java. Quy trình:

1. Xác định local/peer address và port để biết dependency/route.
2. Dùng `lsof -nP -p <pid> -i` hoặc `/proc/<pid>/fd` để tìm socket FD/inode tương ứng.
3. Kiểm tra client code có đóng `InputStream`, response body, `Socket`, channel hoặc JDBC proxy connection không.
4. Kiểm tra exception/cancel path; đường thành công có thể close nhưng timeout path bị bỏ sót.
5. So sánh số `CLOSE_WAIT` theo thời gian và connection pool active/idle/pending.
6. Viết test lặp response body/error/cancel và xác minh FD count không tăng dần.

Với HTTP client, một response body chưa được consume hoặc close có thể khiến connection không được tái sử dụng và socket bị giữ. Với JDBC, không trả connection proxy về pool có thể làm pool active tăng dù OS socket vẫn `ESTAB`.

## 18. Ví dụ phân tích TIME_WAIT và ephemeral port

Nếu `ss -tan state time-wait` cho thấy số lượng lớn nhưng `/proc/<pid>/fd` không tăng tương ứng, có thể service tạo nhiều kết nối ngắn hạn rồi đóng. Kernel giữ `TIME_WAIT` sau khi FD đã đóng.

Kiểm tra:

- Client có dùng HTTP keep-alive/connection pooling không?
- Mỗi request có tạo mới `HttpClient`, JDBC pool hoặc socket không?
- Pool có bị đóng/recreate theo request không?
- Local ephemeral port range và số connect/close mỗi giây.
- NAT/conntrack table nếu traffic đi qua proxy/container network.
- Connect timeout và retry có tạo connection storm không?

Ưu tiên reuse connection, giới hạn connection creation rate và điều chỉnh pool lifecycle. Không tùy tiện giảm TCP `TIME_WAIT` hoặc bật reuse flag mà chưa hiểu tác động tới TCP correctness và network topology.

## 19. Resource ownership trong Java

Mỗi API mở FD cần owner đóng nó đúng lúc. Các resource thường cần xem lại:

| Java API/resource | Cleanup |
|---|---|
| `FileInputStream`, `FileOutputStream` | try-with-resources/close |
| `FileChannel` | close sau khi I/O và borrower hoàn tất |
| `Socket`, `ServerSocket` | close khi connection/listener kết thúc |
| `SocketChannel`, `ServerSocketChannel` | close và deregister khỏi selector |
| `Selector` | close khi event loop kết thúc |
| `WatchService` | close và dừng watcher thread |
| `Process` streams | đóng stdin/stdout/stderr và reap process |
| `JarFile`, `ZipFile` | close sau khi đọc resource |
| HTTP response body stream | consume hoặc close theo client contract |
| JDBC `Connection`, `Statement`, `ResultSet` | try-with-resources; trả proxy connection về pool |

Ví dụ:

```java
try (InputStream body = response.body();
     OutputStream file = Files.newOutputStream(target)) {
    body.transferTo(file);
}
```

Đối với API async, method return không có nghĩa body đã được tiêu thụ. Chuyển ownership tới callback/stream consumer và đóng khi hoàn tất hoặc bị cancel. Nếu task bị reject trước khi bắt đầu, caller vẫn phải cleanup resource đã mở trước submit.

## 20. Pooling và FD lifecycle

Connection pool giữ physical connection để giảm chi phí connect. Một connection idle trong pool vẫn thường giữ socket FD mở. Vì vậy, số FD không về 0 khi không có request là hành vi bình thường nếu pool duy trì idle minimum hoặc keep-alive.

Pool cần có:

- Maximum physical connections.
- Minimum idle hoặc idle target phù hợp.
- Acquire timeout và giới hạn waiter.
- Idle timeout, max lifetime và keep-alive policy.
- Validation/eviction cho connection hỏng.
- Leak detection hoặc usage duration telemetry.
- Shutdown/close khi application context dừng.

Không đặt pool max quá cao chỉ để tránh acquire timeout; điều đó có thể làm database/server hết connection. Pool sizing phải tính tổng replica: `replica_count × max_pool_size` và các client khác cùng dùng dependency.

## 21. Metrics nên thu thập

Theo dõi process, OS socket và application pool cùng nhau:

| Metric | Ý nghĩa |
|---|---|
| `process_open_fds` | Số FD hiện mở của process |
| `process_max_fds` | RLIMIT_NOFILE max của process nếu expose được |
| `process_fd_utilization` | Tỷ lệ open/max |
| `process_fd_growth_rate` | Tốc độ FD tăng theo thời gian |
| `process_sockets` | Số socket thuộc process nếu đo được |
| `tcp_established` | Số TCP connection established trong scope đo |
| `tcp_close_wait` | Số socket CLOSE_WAIT |
| `tcp_time_wait` | Số socket TIME_WAIT |
| `tcp_syn_sent` / `tcp_syn_recv` | Kết nối đang handshake |
| `tcp_listen_queue` | Queue của listener theo metric/kernel exporter |
| `socket_memory` | Kernel socket memory nếu exporter hỗ trợ |
| `connection_pool_active` | Connection đang được borrow |
| `connection_pool_idle` | Connection idle trong pool |
| `connection_pool_pending` | Caller đang chờ connection |
| `connection_pool_acquire_duration` | Thời gian lấy connection |
| `connection_pool_timeout_total` | Số lần acquire timeout |
| `connection_usage_duration` | Thời gian giữ connection |
| `open_deleted_files` | File deleted-but-open nếu có collector |

Metric theo process/container cần gắn label có cardinality hữu hạn như service, instance, pool name và protocol. Không gắn FD number, inode, full path, remote ephemeral port hoặc connection ID làm label metric.

## 22. Alerting và ngưỡng cảnh báo

Không dùng một ngưỡng FD tuyệt đối cho mọi process. Dùng tỷ lệ open/max, tốc độ tăng, baseline và headroom của workload:

- Warning khi FD utilization duy trì ở vùng cao đã xác định qua load test (ví dụ bắt đầu điều tra từ khoảng 70–80%).
- Critical khi gần hard limit hoặc xuất hiện `EMFILE`/`ENFILE`/accept failure.
- Cảnh báo growth rate nếu FD tăng liên tục dù traffic ổn định hoặc đã giảm.
- Cảnh báo `CLOSE_WAIT` tăng kéo dài theo process/endpoint.
- Cảnh báo `TIME_WAIT` cao cùng connect rate/ephemeral port pressure, không chỉ dựa vào count đơn lẻ.
- Cảnh báo pool pending/acquire timeout và active gần max kéo dài.
- Cảnh báo deleted-open file lớn nếu disk space vẫn bị giữ.

Ngưỡng 70–80% chỉ là điểm khởi đầu để điều tra, không phải chuẩn chung. Tính headroom cho log rotation, deploy overlap, connection burst, health check và temporary file. Một process có FD max 1.024 và một process có FD max 1.000.000 cần policy khác nhau.

## 23. Kiểm thử FD/socket lifecycle

Một bộ kiểm thử nên gồm:

1. Mở/đóng file lặp lại và xác minh FD count trở về baseline.
2. HTTP response thành công, lỗi, timeout và cancel đều consume/close body.
3. JDBC acquire/use/exception/rollback/close trả connection về pool.
4. Socket client/server đóng graceful và không tích lũy `CLOSE_WAIT`.
5. Load test keep-alive để xác minh FD plateau theo pool size.
6. Connection churn test để quan sát `TIME_WAIT` và ephemeral port.
7. Executor rejection/cancel-before-start vẫn đóng resource đã mở.
8. Shutdown đóng listener, client, selector và pool đúng thứ tự.
9. Deleted-but-open file test xác minh FD giữ disk block cho đến close.
10. FD gần limit tạo lỗi có kiểm soát và alert xuất hiện trước khi process cạn FD.
11. Soak test theo dõi FD, socket state, pool metrics và thread qua nhiều chu kỳ traffic.

So sánh count trước/sau workload, nhưng không yêu cầu count trở về 0 nếu connection pool/keep-alive được thiết kế để giữ idle resource. Điều quan trọng là count plateau ở mức dự kiến và giảm khi pool được close/evict.

## 24. Những sai lầm thường gặp

- **Coi mỗi request là một FD:** keep-alive và HTTP/2 multiplex nhiều request/stream trên socket; đo từng tầng.
- **Dùng `ulimit -n` của shell làm limit của JVM:** đọc `/proc/<pid>/limits`.
- **Coi `TIME_WAIT` là FD leak:** process thường đã đóng FD; kiểm tra connection churn/ephemeral port.
- **Bỏ qua `CLOSE_WAIT`:** peer đã đóng nhưng app chưa close local socket; tìm ownership/close path.
- **Đếm socket rồi suy ra pool active:** idle connection cũng là socket; HTTP/2 stream không phải socket riêng.
- **Chỉ xem pool total:** cần active, idle, pending, acquire latency và usage duration.
- **Tăng FD limit để che leak:** leak vẫn tăng và có thể gây áp lực kernel/system-wide.
- **Chỉ dùng một snapshot:** pool có thể giữ idle connection hợp lệ; theo dõi trend và plateau.
- **Quên response body/stream trong async path:** method return trước khi resource được đóng.
- **Đóng resource dùng chung khi một borrower kết thúc:** phải xác định owner và lease.
- **Bỏ qua deleted-but-open file:** file không còn tên nhưng disk blocks vẫn bị giữ.
- **Đọc socket từ sai namespace:** container network namespace có thể khác host.
- **Dùng remote endpoint/FD/inode làm metric label:** tạo cardinality cao và khó vận hành.

## 25. Checklist điều tra và vận hành

- Đã đo open FD count và đúng soft/hard limit của process chưa?
- Có so sánh với `fs.file-max`, `fs.nr_open` và system-wide file handles không?
- Đã phân loại FD theo file/socket/pipe/eventfd/epoll chưa?
- Có deleted-but-open file giữ disk space không?
- Đã xem socket trong đúng network namespace chưa?
- Có phân biệt `ESTAB`, `CLOSE_WAIT`, `TIME_WAIT`, `SYN-SENT` và listener backlog không?
- `TIME_WAIT` cao có đi cùng connection churn hoặc ephemeral port pressure không?
- `CLOSE_WAIT` có tăng theo thời gian và map được tới owner nào không?
- Pool active/idle/total/pending và acquire latency có phù hợp capacity không?
- HTTP response body, JDBC connection, file/channel và socket có close trên mọi path không?
- Async cancellation/rejection có cleanup resource trước khi task nhận ownership không?
- Shutdown có đóng listener, client, selector và pool theo đúng thứ tự không?
- Metrics có FD utilization/growth, socket state và pool pending/timeout không?
- Alert có đủ headroom trước khi chạm `EMFILE`/`ENFILE` không?
- Đã chạy load/soak test để xác minh FD/socket count plateau chưa?

## 26. Kết luận

FD, socket và connection pool là ba góc nhìn liên quan nhưng không thể thay thế nhau. FD cho biết process đang giữ bao nhiêu kernel descriptor; `ss` cho biết trạng thái socket trong network namespace; connection pool cho biết logical connection đang active, idle hoặc có caller chờ. `CLOSE_WAIT` kéo dài thường gợi ý local application chưa đóng socket, trong khi `TIME_WAIT` cao thường phản ánh connection churn dù FD process đã đóng.

Hãy bắt đầu từ `/proc/<pid>/limits` và `/proc/<pid>/fd`, dùng `lsof` để phân loại descriptor, `ss` để xem TCP/Unix socket state, JMX để theo dõi open/max FD trong JVM và pool metrics để hiểu borrower lifecycle. Đối chiếu trend theo thời gian, traffic và pool capacity; chỉ tăng giới hạn sau khi xác nhận workload hợp lệ và host còn headroom. Mỗi file, stream, socket, channel và connection cần owner đóng đúng lúc trên cả success, exception, timeout, cancellation và shutdown path.
