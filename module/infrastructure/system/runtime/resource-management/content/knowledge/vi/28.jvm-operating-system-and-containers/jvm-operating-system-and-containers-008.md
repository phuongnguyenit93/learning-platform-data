# Giới hạn file descriptor và số tiến trình hoặc thread

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU và bộ nhớ, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Trên hệ điều hành, các tài nguyên này chịu thêm giới hạn ở cấp process, user, kernel, container và service manager.

Một JVM có thể còn heap nhưng không mở được socket mới vì hết file descriptor (FD). Nó cũng có thể còn CPU nhưng không tạo được platform thread vì chạm `RLIMIT_NPROC`, cgroup `pids.max` hoặc thiếu native memory. Các giới hạn này độc lập và có thể chặn ứng dụng trước khi heap đạt `-Xmx`.

## 1. File descriptor là gì?

Trên Unix/Linux, file descriptor là một số nguyên không âm dùng làm handle trong bảng descriptor của một process. Process dùng FD để thao tác với file, directory, socket, pipe, terminal và nhiều kernel object khác.

Ba FD thường có sẵn khi process khởi động:

| FD | Tên chuẩn | Mục đích |
|---:|---|---|
| 0 | stdin | Input chuẩn |
| 1 | stdout | Output chuẩn |
| 2 | stderr | Error output chuẩn |

Các thao tác như `open()`, `socket()`, `accept()`, `pipe()`, `eventfd()` hoặc tạo một số loại selector có thể cấp thêm descriptor. Mỗi process có bảng FD riêng; cùng một số FD trong hai process không nhất thiết trỏ tới cùng resource.

### FD khác với kernel file object

FD là một entry trong bảng của process. Entry đó tham chiếu tới kernel open-file description hoặc resource tương ứng. Nhiều FD có thể tham chiếu cùng một open-file description sau `dup()` hoặc `fork()`. Vì vậy, đếm FD không luôn bằng đếm file inode hay socket peer duy nhất.

## 2. Socket và connection cũng tiêu thụ FD

Một TCP listening socket thường giữ một FD. Mỗi accepted connection thường có FD riêng. Outbound TCP connection cũng giữ FD. File log, file tạm, pipe, Unix domain socket và một số native event mechanism cũng tiêu thụ descriptor.

Ví dụ một service có thể dùng FD cho:

- Listening HTTP/HTTPS sockets.
- Inbound keep-alive connections.
- Outbound HTTP client connections.
- Database, Redis và message broker connections.
- Log files, rotated log handles và temporary files.
- Pipes dùng giữa process hoặc trong runtime.
- Selector/epoll/event descriptors và event loop support.
- JAR, configuration, keystore, truststore hoặc file đang đọc.

HTTP/2/gRPC có thể multiplex nhiều stream trên một TCP connection, nên số request đồng thời không nhất thiết bằng số socket. Ngược lại, một client có nhiều destination hoặc nhiều pool có thể giữ nhiều socket dù request rate thấp.

## 3. Giới hạn FD theo process: RLIMIT_NOFILE

Trên Linux, `RLIMIT_NOFILE` quy định số descriptor tối đa mà một process có thể mở. Nó có hai mức:

- **Soft limit:** giới hạn đang được process áp dụng; process không privileged thường không thể vượt soft limit.
- **Hard limit:** trần mà process có thể tự nâng soft limit tới; nâng hard limit thường cần quyền phù hợp.

Kiểm tra trong shell:

```bash
ulimit -Sn
ulimit -Hn
ulimit -n
```

`ulimit -n` thường hiển thị soft limit. Với process đang chạy, xem:

```bash
cat /proc/<pid>/limits
prlimit --pid <pid> --nofile
```

Giá trị `Max open files` trong `/proc/<pid>/limits` là giới hạn của chính process đó. Đừng chỉ kiểm tra `ulimit` trong terminal hiện tại rồi kết luận JVM service có cùng limit; service manager/container runtime có thể khởi chạy nó với limit khác.

## 4. EMFILE và ENFILE

Hai lỗi thường gặp khi hết FD:

| Lỗi | Ý nghĩa | Phạm vi |
|---|---|---|
| `EMFILE` | Process đã đạt giới hạn descriptor của chính nó | Per-process FD table / `RLIMIT_NOFILE` |
| `ENFILE` | Hệ thống đã cạn file handles toàn cục | Kernel-wide file table / `fs.file-max` |

Khi gặp `EMFILE`, process có thể không accept được connection mới, mở log file, tạo pipe hoặc đọc file cấu hình. Khi gặp `ENFILE`, nhiều process trên node có thể cùng bị ảnh hưởng dù từng process chưa chạm soft limit.

Không xử lý cả hai lỗi bằng cách chỉ tăng `ulimit -n`. Cần xác định giới hạn nào đã chạm và FD nào đang được giữ.

## 5. Giới hạn file handle toàn hệ thống

Linux có các kernel setting liên quan:

- `fs.file-max`: giới hạn file handles được cấp phát trên toàn hệ thống.
- `fs.nr_open`: trần kernel cho `RLIMIT_NOFILE` hard limit của một process.
- `/proc/sys/fs/file-nr`: thống kê file handles toàn hệ thống.

Kiểm tra:

```bash
cat /proc/sys/fs/file-max
cat /proc/sys/fs/nr_open
cat /proc/sys/fs/file-nr
```

`file-nr` thường hiển thị số handles đã cấp phát, số handles chưa dùng trong vùng đã cấp và giới hạn tối đa; chi tiết cột thứ hai có thể khác theo kernel version. Đây là số liệu toàn node, không thay thế việc đếm FD của từng process.

## 6. Ước lượng FD budget cho một service

Không đặt FD limit chỉ dựa trên số request/giây. Ước lượng số descriptor đồng thời theo từng nhóm:

\[
FD_{needed} = FD_{base} + FD_{inbound} + FD_{outbound} + FD_{files} + FD_{runtime} + FD_{headroom}
\]

Ví dụ minh họa:

| Nhóm | Số FD dự kiến |
|---|---:|
| stdin/stdout/stderr, logs, config | 30 |
| Listening sockets và runtime selectors | 20 |
| Inbound connections | 2.000 |
| Outbound HTTP/DB/cache connections | 800 |
| File tạm và tác vụ file đang mở | 200 |
| Headroom cho burst, rotation và vận hành | 950 |
| **Tổng budget** | **4.000** |

Đây chỉ là ví dụ capacity model. Đo thực tế trên đúng client, framework và deployment; một số runtime dùng thêm eventfd/epoll descriptors. Nếu mỗi replica được cấu hình 4.000 FD và có 20 replica, tổng FD/socket phía dependency và node có thể tăng đáng kể.

### Pool size phải nằm trong FD budget

Tổng max connections của HTTP, JDBC, Redis, broker và các client khác phải được cộng lại. Đừng cấu hình mỗi pool theo toàn bộ `RLIMIT_NOFILE`. Giữ headroom cho inbound sockets, log rotation, file I/O, diagnostics và resource phát sinh trong outage.

## 7. Đếm FD của một JVM đang chạy

Các cách phổ biến trên Linux:

```bash
ls -1 /proc/<pid>/fd | wc -l
lsof -nP -p <pid>
lsof -nP -p <pid> | wc -l
```

`/proc/<pid>/fd` chứa symbolic link cho descriptor đang mở. `lsof` giúp xem loại resource và đường dẫn/endpoint; output có header và có thể thay đổi khi process mở/đóng FD, nên dùng để chẩn đoán chứ không xem như snapshot nguyên tử.

Để nhóm theo loại, có thể xem link trong `/proc/<pid>/fd` như `socket:[...]`, `pipe:[...]` hoặc file path. Với socket, kết hợp `ss -tanp` để xem connection state và process owner khi quyền hệ thống cho phép.

## 8. FD leak thường xuất hiện như thế nào?

FD leak xảy ra khi operation kết thúc nhưng descriptor không được đóng hoặc ownership không rõ. Ví dụ:

- Không đóng `InputStream`, `OutputStream`, `FileChannel` hoặc `DirectoryStream`.
- Không đóng `Socket`, `SocketChannel` hoặc response body của HTTP client.
- Mở file trong vòng lặp nhưng chỉ đóng ở happy path.
- Exception hoặc cancellation bỏ qua cleanup.
- Tạo HTTP client/pool mới liên tục mà không đóng client cũ.
- Không drain/close response body khiến connection không được reuse hoặc release.
- Rotation log tạo file handle mới nhưng logger giữ handle cũ.
- Native library mở FD nhưng không expose lifecycle rõ ràng.

Triệu chứng thường là FD count tăng theo thời gian, `EMFILE`, lỗi accept/connect/open file hoặc số lượng socket ở trạng thái bất thường.

## 9. Đóng resource xác định trong Java

Ưu tiên try-with-resources cho resource implement `AutoCloseable`:

```java
import java.io.BufferedInputStream;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

try (InputStream input = new BufferedInputStream(
        Files.newInputStream(Path.of("data.bin")))) {
    process(input);
}
```

Scope của resource phải bao trùm đúng operation sử dụng nó. Nếu chuyển stream/socket sang async task, ownership phải được chuyển rõ ràng và task mới chịu trách nhiệm close khi hoàn tất/cancel.

Không dựa vào GC, finalizer hoặc Cleaner để đóng FD đúng thời điểm. Chúng là cơ chế fallback trong một số API, không thay thế close xác định.

## 10. Socket lifecycle và connection pool

Connection pool giúp reuse socket/TLS session nhưng cũng giữ FD trong thời gian idle. Cần cấu hình và quan sát:

- Max total connections và max connections per route/destination.
- Idle timeout và max lifetime.
- Connection acquire timeout và request deadline.
- Eviction/validation policy.
- Response body close/consume behavior.
- Graceful shutdown của client/pool.

Không tạo một client mới cho mỗi request nếu thư viện được thiết kế để dùng chung. Tạo client liên tục có thể tạo nhiều selector, event loop, socket và thread. Khi shutdown, ngừng nhận lease mới, drain operation đang chạy rồi đóng client/pool theo lifecycle owner.

## 11. FD inheritance và process lifecycle

FD có thể được kế thừa qua `fork()`; FD không được đánh dấu close-on-exec có thể tồn tại qua `exec()`. Điều này đôi khi khiến child process vô tình giữ pipe/socket và làm parent không nhận EOF hoặc không giải phóng resource.

Runtime/library hiện đại thường có API tạo descriptor close-on-exec atomically như `O_CLOEXEC` hoặc `SOCK_CLOEXEC`; khi viết native code, ưu tiên các API này để tránh race giữa mở FD và đặt cờ sau đó.

Java application thường không tự `fork()` process con, nhưng launcher, native library, subprocess hoặc sidecar tooling vẫn có thể tạo quan hệ kế thừa. Dùng `ProcessBuilder` đúng lifecycle và đóng stream của process con.

## 12. Giới hạn số process và thread là những giới hạn khác nhau

Linux biểu diễn process và thread dưới dạng task trong kernel. Mỗi process có thread group; mỗi thread có task/TID riêng. Platform thread của JVM thường tương ứng một native OS thread, do đó số thread tăng sẽ tiêu thụ kernel task slots và native memory.

Các giới hạn liên quan:

| Giới hạn | Phạm vi/ý nghĩa | Cách xem |
|---|---|---|
| `RLIMIT_NPROC` | Số process/task theo real UID; Linux tính cả thread | `ulimit -Su`, `/proc/<pid>/limits` |
| cgroup `pids.max` | Số task trong cgroup; thường là giới hạn container/pod | `pids.current`, `pids.max` |
| `kernel.threads-max` | Số thread/task tối đa toàn hệ thống | `/proc/sys/kernel/threads-max` |
| `kernel.pid_max` | Trần giá trị PID được allocator sử dụng, không phải quota riêng của JVM | `/proc/sys/kernel/pid_max` |
| systemd `TasksMax` | Giới hạn task của service/cgroup | `systemctl show <unit> -p TasksMax` |

`RLIMIT_NPROC` trên Linux được tính theo real user ID và tính cả thread, không chỉ số process. Vì vậy nhiều JVM chạy cùng UID có thể cùng tiêu thụ quota. Có ngoại lệ cho một số process có quyền đặc biệt; không nên dựa vào ngoại lệ đó để thiết kế capacity.

`kernel.pid_max` là phạm vi PID allocator, không có nghĩa mỗi process được tạo tối đa số thread bằng giá trị đó. `pids.max` và `RLIMIT_NPROC` mới là các quota thường trực tiếp chặn việc tạo task.

## 13. Kiểm tra process/thread limits trên Linux

```bash
ulimit -Su
ulimit -Hu
cat /proc/<pid>/limits
cat /proc/sys/kernel/threads-max
cat /proc/sys/kernel/pid_max
ps -eLf | wc -l
ps -o pid,nlwp,cmd -p <pid>
```

`NLWP` là số lightweight processes/threads của process trong output `ps`. `ps -eLf` liệt kê thread trên toàn hệ thống; số liệu có thể thay đổi trong lúc lấy snapshot.

Đếm thread của một JVM cụ thể cũng có thể dùng:

```bash
ls -1 /proc/<pid>/task | wc -l
```

Thư mục `/proc/<pid>/task` có một entry cho mỗi task/thread trong thread group của process.

## 14. RLIMIT_NPROC và lỗi EAGAIN

`RLIMIT_NPROC` đặt giới hạn task theo real UID. Khi process gọi `fork()` hoặc `clone()` để tạo process/thread mới mà vượt giới hạn, kernel thường trả `EAGAIN`.

Kiểm tra soft/hard limit của process đang chạy qua `/proc/<pid>/limits`. `ulimit -u` trong shell chỉ phản ánh limit của shell hiện tại và các child được tạo từ nó; service systemd hoặc container có thể có cấu hình khác.

Đừng nhầm `RLIMIT_NPROC` với `RLIMIT_NOFILE`: một giới hạn số task, một giới hạn số FD. Tăng cái này không sửa lỗi của cái kia.

## 15. Cgroup pids controller

Container có thể bị giới hạn số task bởi cgroup pids controller. Trên cgroup v2, các file thường gặp là:

```bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.events
```

`pids.current` cho biết số task hiện tại trong cgroup; `pids.max` là giới hạn hoặc `max`; `pids.events` có thể ghi nhận số lần chạm giới hạn (`max`). Path thực tế phụ thuộc cgroup mount và container runtime; trong hierarchy lồng nhau cần xác định cgroup của đúng process.

Cgroup pids limit tính task/thread chứ không chỉ process leader. Một JVM có nhiều platform threads có thể chạm pids limit dù chỉ có một process.

## 16. systemd TasksMax và LimitNOFILE

Với service do systemd quản lý, hai setting thường cần xem:

- `LimitNOFILE=` đặt soft/hard open-file limit cho service.
- `TasksMax=` giới hạn số task trong cgroup service; bao gồm thread.

Ví dụ unit override:

```ini
[Service]
LimitNOFILE=65536
TasksMax=4096
```

Đây là giá trị minh họa, không phải khuyến nghị mặc định. Sau khi đổi unit configuration, cần reload systemd và restart service để process mới nhận limit. Xác minh giá trị thực qua `/proc/<pid>/limits` và cgroup `pids.max`; đừng chỉ đọc file unit.

Kiểm tra cấu hình/runtime:

```bash
systemctl show my-service -p LimitNOFILE -p TasksMax
systemctl cat my-service
```

## 17. Docker và container runtime

Docker có thể cấu hình per-container ulimit và PID limit:

```bash
docker run --ulimit nofile=65536:65536 --pids-limit=4096 my-image
```

`--ulimit nofile=soft:hard` cấu hình RLIMIT_NOFILE được process trong container kế thừa; `--pids-limit` cấu hình pids controller cho container. Các giá trị cần phối hợp với node limit và số container chạy đồng thời.

Container không có nghĩa kernel resource hoàn toàn riêng. File handle toàn node, kernel thread capacity, ephemeral ports và một số network resources vẫn có thể là shared resource. Cgroup memory/pids và RLIMIT_NOFILE là các lớp giới hạn khác nhau.

## 18. Kubernetes: pod PID limit và nofile

Kubernetes không cung cấp một field portable trong Pod `securityContext` để đặt tùy ý `RLIMIT_NOFILE` cho container. RLIMIT_NOFILE thường được cung cấp bởi container runtime/node configuration và được process kế thừa khi start.

Kubelet có cấu hình `podPidsLimit` để đặt PID/task limit cho pod trên node; giá trị và cách cấu hình phụ thuộc phiên bản/kubelet setup. Đây là cấu hình node/kubelet, không phải field `ulimit` chuẩn trong manifest Pod.

Với workload Kubernetes:

- Kiểm tra kubelet `podPidsLimit` và cgroup pids files của đúng pod/container.
- Kiểm tra nofile limit trong `/proc/<pid>/limits` của JVM đang chạy.
- Kiểm tra systemd/container runtime node configuration.
- Tính tổng task/FD của mọi container và node, không chỉ một JVM.
- Không giả định tăng `resources.limits.memory` sẽ tăng `pids.max` hoặc `RLIMIT_NOFILE`.

## 19. JVM platform threads và native memory

Platform thread của Java thường được map tới native OS thread. Mỗi thread cần kernel task structure, native stack/address space, TLS và runtime bookkeeping. Vì vậy tạo quá nhiều platform threads có thể chạm cả pids limit lẫn memory limit.

Thread stack được cấu hình bằng `-Xss` hoặc option tương ứng. Ví dụ:

```bash
java -Xss512k -jar app.jar
```

Stack size ảnh hưởng bộ nhớ native/virtual address space cho mỗi platform thread. Không nên tính đơn giản rằng mọi byte `-Xss` đều lập tức resident trong RSS: mức commit thực tế phụ thuộc OS/JVM và stack usage. Tuy vậy, số thread nhân với stack reservation vẫn là một phần quan trọng của native memory planning.

## 20. Ước lượng thread capacity

Một mô hình sơ bộ:

\[
T_{total} = T_{JVM} + T_{request} + T_{scheduler} + T_{client} + T_{GC/JIT} + T_{native}
\]

Trong đó cần tính thread của framework, HTTP client/event loop, JDBC driver, scheduler, monitoring agent, GC/JIT và native library. Không chỉ đếm thread do code ứng dụng tạo.

Native stack reservation gần đúng có thể được xem xét theo:

\[
M_{stack,reserved} \approx T_{platform} \times Xss
\]

Đây là ước lượng address-space/stack reservation, không phải RSS chính xác. Cần cộng native overhead, guard pages, thread-local storage và memory của các subsystem khác; đo bằng Native Memory Tracking hoặc OS metrics khi cần.

## 21. OutOfMemoryError: unable to create native thread

Thông báo này không nhất thiết có nghĩa Java heap đầy. Nguyên nhân thường gồm:

- Cgroup `pids.max` hoặc systemd `TasksMax` đã chạm.
- `RLIMIT_NPROC` theo UID đã chạm.
- Kernel `threads-max` hoặc PID allocation pressure.
- Container/node memory thiếu cho native thread stack và metadata.
- Address space bị phân mảnh hoặc giới hạn address space.
- Thread leak hoặc thread pool không bounded.
- `-Xss` quá lớn so với số thread dự kiến.

Khi gặp lỗi, thu thập đồng thời thread count, `/proc/<pid>/limits`, `pids.current/max`, container memory/RSS, JVM heap và native memory. Tăng `-Xmx` có thể làm tình hình tệ hơn vì chiếm thêm memory vốn cần cho native stacks.

## 22. Thread leak và cách ngăn

Thread leak xảy ra khi thread được tạo nhưng không kết thúc dù workload đã xong:

- Tạo thread mới cho mỗi request hoặc retry.
- Executor không shutdown khi component/service dừng.
- Scheduler tạo task lặp nhưng không cancel.
- Blocking I/O không có timeout khiến worker mắc kẹt.
- Thread giữ context/classloader nên không được thu hồi.
- Client tạo event loop/executor mới qua mỗi lần khởi tạo.

Ưu tiên bounded executor, thread pool có lifecycle owner, timeout cho blocking I/O, cancellation và graceful shutdown. Không dùng cached thread pool không giới hạn cho workload có thể tăng vô hạn.

## 23. Virtual threads không loại bỏ giới hạn OS

Virtual thread không tương ứng một native OS thread riêng trong suốt vòng đời. JVM multiplex nhiều virtual threads lên một số platform carrier threads. Điều này giúp scale workload blocking I/O, nhưng không làm biến mất giới hạn của:

- File descriptors và sockets.
- Database/HTTP connection pool.
- Heap, direct memory và payload buffers.
- CPU quota và downstream concurrency.
- Native carrier threads và scheduler resources.

Virtual thread bị chặn trên I/O có thể nhường carrier theo runtime behavior. Một số native/foreign calls hoặc operation không thể unmount vẫn có thể giữ carrier trong một số phiên bản/runtime; hành vi cụ thể thay đổi theo JDK. Theo dõi cả virtual thread count và carrier/platform thread count; `ThreadMXBean` truyền thống chủ yếu quan sát platform threads.

Không tạo vô hạn virtual tasks giữ payload lớn hoặc chờ một connection pool nhỏ. Admission control, bounded queue/bytes và deadline vẫn cần thiết.

## 24. Java diagnostics cho thread

JVM có thể cung cấp số thread platform:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
System.out.println("live=" + bean.getThreadCount());
System.out.println("peak=" + bean.getPeakThreadCount());
System.out.println("daemon=" + bean.getDaemonThreadCount());
```

Để xem stack trace:

```bash
jcmd <pid> Thread.print
jstack <pid>
```

Thread dump giúp tìm thread bị block, deadlock, pool starvation và thread name theo subsystem. Lấy nhiều dump cách nhau một khoảng thời gian để phân biệt thread đang tiến triển với thread mắc kẹt.

## 25. Native Memory Tracking

Native Memory Tracking (NMT) có thể giúp phân loại native memory do JVM quản lý. Cần bật lúc JVM khởi động, ví dụ:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Sau đó:

```bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
```

NMT có overhead và không theo dõi toàn bộ native memory do mọi third-party library/kernel allocation tạo ra. Kết hợp NMT với RSS, cgroup memory, thread count và allocator/client metrics; không xem NMT là tổng memory tuyệt đối của process.

## 26. Chẩn đoán FD leak

Quy trình gợi ý:

1. Đọc `Max open files` trong `/proc/<pid>/limits`.
2. Đếm `/proc/<pid>/fd` và lấy `lsof -nP -p <pid>`.
3. Nhóm FD theo socket, pipe, file, deleted file và event descriptors.
4. Lấy snapshot lặp lại để xem nhóm nào tăng theo thời gian.
5. Đối chiếu socket với `ss -tanp`, connection pool metrics và request rate.
6. Kiểm tra file/stream/socket close path khi exception, timeout và cancellation.
7. Kiểm tra client/pool lifecycle, log rotation và subprocess.
8. Sau khi sửa, xác minh FD count ổn định dưới load test dài.

FD count cao không tự động là leak: một service có nhiều keep-alive connections có thể có count cao nhưng ổn định. Dấu hiệu đáng ngờ là count tăng liên tục mà workload/connection count không tăng tương ứng, hoặc FD không giảm sau khi workload kết thúc.

## 27. Chẩn đoán process/thread limit

1. Lấy thread count của JVM bằng `ps -o nlwp` hoặc `/proc/<pid>/task`.
2. Đọc `Max processes` trong `/proc/<pid>/limits` để xem RLIMIT_NPROC.
3. Kiểm tra `pids.current`, `pids.max` và `pids.events` của cgroup.
4. Kiểm tra `TasksMax` của systemd service nếu có.
5. Kiểm tra `kernel.threads-max` và `kernel.pid_max` ở node.
6. Xem thread dump để phân loại pool, scheduler, client, blocked và leaked threads.
7. Đo heap, RSS, native memory và `-Xss`.
8. Xác định thread growth có tương ứng request/connection load hay không.
9. Giới hạn executor, sửa thread lifecycle hoặc điều chỉnh cap sau khi capacity model được xác nhận.

Không tăng `TasksMax` hoặc `RLIMIT_NPROC` nếu thread leak chưa được giải quyết; tăng giới hạn có thể chỉ trì hoãn sự cố và làm node bị quá tải.

## 28. Bảng triệu chứng và lớp giới hạn

| Triệu chứng | Khả năng liên quan | Nơi kiểm tra đầu tiên |
|---|---|---|
| `Too many open files` | `RLIMIT_NOFILE` / `EMFILE` | `/proc/<pid>/limits`, FD count |
| `ENFILE` | System-wide file table | `file-nr`, `file-max` |
| `unable to create native thread` | pids, NPROC, native memory, thread leak | `pids.current/max`, limits, thread count, RSS |
| `fork/clone EAGAIN` | NPROC, pids cgroup, kernel task capacity | limits, `pids.events`, `threads-max` |
| Không accept connection mới | FD exhaustion, listen backlog, socket/resource pressure | FD count, `ss`, server metrics |
| CPU thấp nhưng request chờ | Connection pool, blocked thread, downstream | Thread dump, pool pending, queue age |
| Heap còn nhưng process OOMKilled | Container memory/native memory | cgroup memory, RSS, NMT, stack count |
| FD tăng sau deploy/rotation | Client/log/file lifecycle | `lsof`, deleted files, close paths |

## 29. Sizing limits không phải chọn số càng lớn càng tốt

Khi đặt limits, cân bằng:

- Peak concurrent inbound/outbound sockets.
- Tổng pool max size trên mỗi replica và toàn fleet.
- File I/O, logs, temp files và diagnostics headroom.
- Platform thread budget và native stack memory.
- Cgroup pids/memory limits và node capacity.
- Replica count, rollout surge và autoscaling maximum.
- Shared UID ảnh hưởng RLIMIT_NPROC.

Giới hạn quá thấp gây lỗi sớm; giới hạn quá cao có thể cho một process tiêu thụ hết node resource và ảnh hưởng workload khác. Mỗi limit cần owner, capacity rationale, alert threshold và load test.

### Tính theo fleet

Nếu mỗi replica có `P` connection và service có `N` replica, tổng connection có thể gần `N × P`, cộng các process khác dùng cùng dependency. Tương tự, `TasksMax`/pids cap per pod không đảm bảo node còn đủ task capacity khi nhiều pod cùng tăng thread.

Đưa rollout surge và autoscaling max vào capacity plan; không chỉ tính replica bình thường.

## 30. Thay đổi limits an toàn

Trước khi tăng giới hạn:

1. Xác định đúng lớp đang chạm: per-process, per-UID, cgroup, system-wide hay native memory.
2. Kiểm tra leak và resource lifecycle trước.
3. Tính capacity theo peak, replica count và headroom.
4. Xác minh hard cap của parent cgroup/systemd/kernel cho phép.
5. Thay đổi ở đúng owner layer: systemd, container runtime, kubelet/node hoặc kernel.
6. Restart process nếu limit chỉ được kế thừa lúc launch.
7. Đọc lại limit từ process đang chạy và cgroup thực tế.
8. Load test và theo dõi FD/thread/RSS/pool wait/error rate.

Không chỉ chạy `ulimit` trong một terminal rồi cho rằng service đang chạy đã nhận giới hạn mới. Resource limits thường được thừa kế lúc process được tạo; thay đổi shell hiện tại không cập nhật ngược vào JVM đang chạy.

## 31. Windows khác Linux ở đâu?

Windows không dùng POSIX file descriptor theo cùng mô hình. Process làm việc với kernel handles; socket handle và file handle có API/limit khác Linux. Chẩn đoán thường dùng Process Explorer, Resource Monitor, PowerShell và Windows performance counters.

Khái niệm lifecycle vẫn giống nhau: handle phải được close/dispose, thread vẫn tiêu thụ stack/native memory, socket và connection vẫn cần cap. Không áp lệnh `ulimit`, `/proc` hoặc Linux cgroup trực tiếp lên Windows.

## 32. Observability và cảnh báo

Theo dõi cả mức sử dụng và limit:

| Metric | Ý nghĩa |
|---|---|
| Open FD count / soft limit | Mức dùng descriptor của process |
| System file handles / file-max | Áp lực file handle toàn node |
| Socket count by state | Inbound/outbound connection và TIME_WAIT/ESTABLISHED |
| Connection pool active/idle/pending | Áp lực client resource |
| Live/peak platform threads | Thread usage của JVM |
| Cgroup pids current/max | Task count trong container/pod |
| RLIMIT_NPROC usage context | Quota theo UID/process context |
| Native stack / NMT categories | Memory ngoài heap liên quan threads |
| RSS / cgroup memory | Memory thực tế process/container |
| Thread creation failure | Lỗi tạo native thread |
| FD open/close rate | Resource churn hoặc leak |

Alert trước hard limit, ví dụ FD utilization, pids utilization hoặc connection pool pending tăng kéo dài. Ngưỡng cụ thể phải dựa trên burst headroom và thời gian phản ứng vận hành.

Không dùng PID, FD number, socket ID hoặc full path làm metric label có cardinality vô hạn. Dùng process/service, resource type và reason đã chuẩn hóa.

## 33. Kiểm thử giới hạn và cleanup

Test nên bao gồm:

1. Mở file/socket đến gần soft FD limit trong môi trường cô lập.
2. Xác minh hành vi khi `EMFILE` xảy ra và cleanup sau lỗi.
3. Tăng FD toàn hệ thống trong test node để hiểu `ENFILE` alert/behavior nếu môi trường cho phép.
4. Tạo platform threads có kiểm soát để xác minh pids/TasksMax và native-memory headroom.
5. Kiểm tra `OutOfMemoryError: unable to create native thread` trong môi trường test có quota giới hạn.
6. Restart/rolling deploy để xác minh client, socket và thread cũ được đóng.
7. Test timeout/cancellation trong lúc file/socket đang được dùng.
8. Test log rotation và subprocess FD inheritance.
9. Kiểm tra pool sizing khi autoscaling và rollout surge.
10. Xác minh FD/thread count trở về baseline sau workload.

Không thực hiện test exhaustion trên production node đang phục vụ traffic. Dùng container/VM cô lập và đặt hard cap cho test.

## 34. Quy trình tổng hợp khi JVM không mở được FD hoặc không tạo được thread

1. Phân loại lỗi: `EMFILE`, `ENFILE`, `EAGAIN`, native-thread OOM hay container OOMKilled.
2. Ghi nhận PID, container/pod, UID và thời điểm.
3. Đọc `/proc/<pid>/limits` và FD/thread counts.
4. Kiểm tra system-wide `file-nr/file-max`, `threads-max` khi lỗi thuộc node.
5. Kiểm tra cgroup `pids.current/max/events` và memory limits.
6. Với FD, dùng `lsof`, `/proc/<pid>/fd`, `ss` để xác định resource giữ lâu.
7. Với thread, dùng `jcmd Thread.print`, `ThreadMXBean` và NMT nếu đã bật.
8. Đối chiếu pool size, queue depth, retry, connection churn và autoscaling.
9. Sửa leak hoặc giảm concurrency/resource hold time trước khi tăng limit.
10. Điều chỉnh limit ở đúng layer, restart nếu cần và xác minh runtime value.
11. Load test lại với headroom, burst và failure scenarios.

## 35. Những điểm cần ghi nhớ

- FD là entry trong bảng descriptor của process; file, socket, pipe và nhiều native resource đều có thể tiêu thụ FD.
- `RLIMIT_NOFILE` là per-process soft/hard limit; `EMFILE` thường chỉ process chạm limit, `ENFILE` là file handle toàn hệ thống.
- `fs.file-max` và `fs.nr_open` là kernel-level settings khác với `RLIMIT_NOFILE`.
- Pool max sizes phải được cộng lại với inbound sockets, files, logs và runtime descriptors.
- Java phải close stream, channel, socket và response body theo ownership; không dựa vào GC để giải phóng FD kịp thời.
- `RLIMIT_NPROC` trên Linux tính task/thread theo real UID; `pids.max` giới hạn task trong cgroup.
- `kernel.threads-max`, `kernel.pid_max`, systemd `TasksMax` và cgroup pids là các lớp giới hạn khác nhau.
- Platform threads tiêu thụ native OS thread và stack; `-Xss` ảnh hưởng stack reservation, không phải toàn bộ RSS ngay lập tức.
- `OutOfMemoryError: unable to create native thread` có thể do pids quota, NPROC, native memory hoặc thread leak, không nhất thiết heap đầy.
- Virtual threads giảm nhu cầu một native thread cho mỗi task nhưng không tăng FD, socket, connection pool hoặc downstream capacity.
- Kiểm tra limit của process/container đang chạy, không suy ra từ terminal shell hoặc file cấu hình chưa được áp dụng.
- Tăng giới hạn chỉ sau khi loại trừ leak và xác minh node/container còn headroom.

Giới hạn file descriptor và số tiến trình hoặc thread là hàng rào ở cấp hệ điều hành mà JVM phải tuân theo. Khi hiểu rõ từng lớp limit, tính budget theo replica và resource pool, đóng resource xác định và theo dõi FD/thread/native memory, service có thể tránh lỗi cạn descriptor hoặc task slots trước khi chúng lan thành sự cố toàn container.
