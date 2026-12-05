# Phân biệt Java OutOfMemoryError với OOM kill của hệ điều hành

## 1. Hai cơ chế hết bộ nhớ khác nhau

Một ứng dụng Java chạy trong container chịu sự quản lý đồng thời của JVM và hệ điều hành. Khi không thể cấp phát thêm bộ nhớ, JVM có thể ném `java.lang.OutOfMemoryError` (OOME). Khi hệ điều hành hoặc memory controller của container quyết định dừng process để bảo vệ hệ thống, process có thể bị OOM killer kết thúc bằng tín hiệu `SIGKILL`.

Hai tình huống này không giống nhau:

- **Java OutOfMemoryError:** JVM phát hiện một yêu cầu cấp phát không thể đáp ứng theo giới hạn hoặc trạng thái bộ nhớ của runtime và ném một Error vào luồng Java. Ứng dụng có thể ghi stack trace, heap dump hoặc log nếu JVM còn đủ khả năng thực hiện.
- **OS OOM kill:** kernel hoặc memory controller chọn một process/task làm nạn nhân và gửi `SIGKILL`. Process bị dừng đột ngột; Java không có cơ hội bắt tín hiệu này, chạy `finally`, shutdown hook hay tự ghi heap dump.

Một JVM có thể gặp OOME trước khi container chạm hard memory limit. Ngược lại, container có thể bị OOM kill dù Java heap vẫn còn chỗ, vì process còn dùng direct memory, thread stack, metaspace, JNI/native allocation, memory mapping hoặc page cache.

Hai cơ chế cũng có thể xuất hiện trong cùng một incident. JVM có thể ném OOME, ứng dụng tiếp tục chạy trong trạng thái thiếu memory rồi sau đó cgroup OOM kill process; hoặc log OOME có thể bị mất khi process bị kill quá nhanh. Vì vậy, hãy xem chúng là hai loại bằng chứng riêng và dựng lại thứ tự sự kiện theo timestamp.

Chẩn đoán đúng cần xem đồng thời log JVM, exit status, kernel/cgroup events và mức sử dụng memory của process/container tại cùng thời điểm.

## 2. So sánh dấu hiệu

| Dấu hiệu | Java OutOfMemoryError | OS/container OOM kill |
|---|---|---|
| Nguồn phát sinh | JVM | Kernel hoặc memory controller |
| Dạng sự kiện | Java `Error` | Tín hiệu kết thúc process, thường là `SIGKILL` |
| Stack trace Java | Thường có nếu được log và process còn hoạt động | Không có stack trace do chính OOM kill tạo ra |
| `finally`/shutdown hook | Có thể chạy nếu luồng/JVM còn tiếp tục xử lý; không nên dựa vào để phục hồi | Không chạy khi process bị `SIGKILL` |
| Heap dump | Có thể tạo với `-XX:+HeapDumpOnOutOfMemoryError`, nếu JVM còn đủ khả năng và disk cho phép | Không tự động được tạo bởi OOM killer |
| Exit status | Phụ thuộc cách ứng dụng/JVM kết thúc | `137` thường biểu thị `128 + SIGKILL(9)`, nhưng không tự chứng minh nguyên nhân là OOM |
| Bằng chứng hệ điều hành | Có thể không có cgroup OOM event | Kernel log/cgroup event thường ghi nhận OOM kill |

Không kết luận chỉ dựa vào exit code 137. Process cũng có thể nhận `SIGKILL` do operator, orchestrator, timeout shutdown hoặc một tác nhân khác. Cần tìm trạng thái `OOMKilled`, cgroup event hoặc kernel log phù hợp về thời gian và PID.

## 3. Java OutOfMemoryError phát sinh ở những vùng nào?

Tên `OutOfMemoryError` là nhóm lỗi, không chỉ có nghĩa Java heap đã đầy. Một số thông báo thường gặp:

| Thông báo | Vùng/tài nguyên liên quan | Hướng điều tra |
|---|---|---|
| `Java heap space` | Java heap không đáp ứng được allocation | Live set, object retention, heap sizing, allocation spike |
| `GC overhead limit exceeded` | JVM dành quá nhiều thời gian cho GC nhưng thu hồi được rất ít heap | Heap pressure, live object set, leak hoặc workload allocation quá cao |
| `Metaspace` | Bộ nhớ metadata/class space | Classloader retention, dynamic class generation, metaspace cap |
| `Compressed class space` | Vùng lưu metadata class nén | Class loading/unloading và giới hạn class space |
| `Direct buffer memory` | Direct buffer allocation vượt khả năng/giới hạn direct memory | Direct buffer pool, `BufferPoolMXBean`, lifecycle buffer |
| `unable to create native thread` | Không tạo thêm native thread | Thread count, stack size, PID/thread limit, native memory và OS limits |
| `Requested array size exceeds VM limit` | Array yêu cầu vượt giới hạn kích thước JVM | Kích thước input, phép tính length và thiết kế chunking |

Một số OOME liên quan đến giới hạn runtime hoặc kích thước object, không nhất thiết chứng minh có memory leak. Ví dụ array vượt giới hạn VM có thể thất bại ngay cả khi heap còn nhiều chỗ.

Không nên xem việc `catch (OutOfMemoryError)` là cơ chế phục hồi chung. Sau allocation failure, ứng dụng có thể đã ở trạng thái không đủ memory để tạo log, response hoặc cleanup object. Chỉ thực hiện cleanup best-effort tối thiểu nếu có thiết kế rõ ràng; sau đó thường nên để process được restart theo policy thay vì tiếp tục nhận tải như bình thường.

### 3.1. Java heap space

Heap chứa object và array Java. `Java heap space` có thể xuất hiện khi:

- Live object set gần bằng heap tối đa.
- Một allocation lớn không có vùng phù hợp.
- Một đợt burst tạo nhiều object trước khi GC thu hồi được.
- Object bị giữ ngoài ý muốn bởi static field, cache, listener, thread-local hoặc queue.
- Heap max quá thấp so với workload và mức đồng thời.

Heap dump và class histogram giúp tìm loại object chiếm nhiều memory, nhưng cần xem reference path để xác định ai đang giữ object. Chỉ tăng `-Xmx` có thể trì hoãn lỗi nếu nguyên nhân là leak hoặc backlog không giới hạn.

### 3.2. Metaspace và classloader

Metaspace giữ metadata class trong native memory. Ứng dụng tạo class động, proxy, script hoặc triển khai lại module có thể tạo nhiều classloader. Nếu classloader cũ vẫn được tham chiếu, class metadata không thể được unload.

Khi gặp `OutOfMemoryError: Metaspace`, kiểm tra class loading/unloading, số class, classloader và cấu hình `-XX:MaxMetaspaceSize`. Tăng giới hạn có thể giúp workload hợp lệ, nhưng không sửa classloader leak.

### 3.3. Direct buffer memory

`ByteBuffer.allocateDirect()` dùng vùng nhớ ngoài Java heap. JVM quản lý direct buffer pool và có thể ném OOME dạng `Direct buffer memory` khi không thể reserve thêm theo giới hạn/runtime state.

Kiểm tra:

- `BufferPoolMXBean` cho pool `direct` và `mapped`.
- Tổng capacity và memory used của direct buffers.
- `-XX:MaxDirectMemorySize` nếu được cấu hình.
- Buffer đang mượn, buffer idle trong pool và reference bị giữ lâu.
- `ByteBuffer` view có giữ backing allocation lớn không.

Direct buffer OOME không đồng nghĩa kernel đã OOM kill process. Đây có thể là JVM từ chối cấp phát direct memory trước khi cgroup chạm hard limit.

### 3.4. Không tạo được native thread

`OutOfMemoryError: unable to create native thread` thường chỉ ra JVM không thể tạo thêm thread ở tầng native. Nguyên nhân có thể gồm:

- Quá nhiều platform thread.
- Native memory không đủ cho thread stack/runtime overhead.
- Giới hạn PID/thread của container như `pids.max`.
- Giới hạn user/process của hệ điều hành như `ulimit -u`/`RLIMIT_NPROC`.
- Hạn chế tài nguyên của host hoặc runtime.

Đây không phải bằng chứng Java heap đầy. Kiểm tra thread dump, số thread, stack size (`-Xss`), cgroup PID controller và giới hạn OS. Tăng heap có thể làm tổng memory còn lại cho thread/native allocation ít hơn.

Một thông báo fatal như `Native memory allocation (malloc) failed` trong hs_err log cũng cần được phân biệt: JVM có thể abort sau khi native allocation thất bại, nhưng điều đó tự nó chưa chứng minh kernel đã OOM kill process. Đối chiếu fatal error log, exit status, cgroup events và kernel log để xác định process tự abort hay bị kernel gửi `SIGKILL`.

## 4. OS OOM killer hoạt động ở đâu?

Trên Linux, kernel có thể chạy OOM killer khi không thể đáp ứng nhu cầu memory và reclaim đủ bộ nhớ. Trong container, memory cgroup có thể áp dụng giới hạn riêng. Khi cgroup vượt hard limit hoặc không thể reclaim đủ memory, kernel có thể chọn process trong cgroup làm nạn nhân.

Điều này có nghĩa host vẫn có thể còn RAM nhưng một container riêng đã vượt quota của nó. Ví dụ node có 32 GiB RAM còn trống 8 GiB, nhưng container bị giới hạn 1 GiB và đang bị tính phí 1 GiB memory; process trong container vẫn có thể bị OOM kill.

OOM killer chọn victim dựa trên nhiều yếu tố kernel như mức sử dụng memory và `oom_score`; không nhất thiết process Java luôn là process bị kill nếu cgroup chứa nhiều process. Một số cấu hình cgroup có thể yêu cầu kill cả nhóm task. Vì vậy cần xác định đúng cgroup và PID bị tác động.

## 5. Cgroup v2: các file cần kiểm tra

Trong Linux cgroup v2, các file sau thường hữu ích:

| File | Ý nghĩa |
|---|---|
| `memory.current` | Memory hiện đang được tính cho cgroup |
| `memory.max` | Hard limit; giá trị `max` biểu thị không đặt limit tại cgroup đó |
| `memory.high` | Ngưỡng áp lực để kernel bắt đầu throttle/reclaim mạnh hơn; không phải hard kill limit |
| `memory.peak` | Mức memory peak nếu kernel hỗ trợ file này |
| `memory.events` | Bộ đếm sự kiện như `high`, `max`, `oom`, `oom_kill` |
| `memory.events.local` | Sự kiện phát sinh tại cgroup hiện tại, không gộp các descendant như file tổng hợp |
| `memory.stat` | Phân rã memory theo các loại như anonymous, file và kernel categories |
| `memory.oom.group` | Cấu hình xử lý OOM theo nhóm trong cgroup |
| `memory.swap.current` / `memory.swap.max` | Mức swap đang dùng và giới hạn swap riêng nếu swap controller được bật |

Ví dụ đọc nhanh trong container Linux có cgroup v2 mount tại `/sys/fs/cgroup`:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.high
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.swap.current
cat /sys/fs/cgroup/memory.swap.max
```

Đường dẫn trên là ví dụ. Container có thể được đặt trong cgroup con hoặc mount namespace khác. Hãy kiểm tra `/proc/self/cgroup` và `/proc/self/mountinfo` để xác định đúng đường dẫn cgroup mà process thuộc về; đọc root mount có thể chỉ cho thấy quota của parent hoặc không đúng container.

`memory.events` có thể cho thấy `oom`/`oom_kill` tăng sau incident. `max` tăng cho biết cgroup đã chạm giới hạn `memory.max`; `high` tăng cho thấy đã vượt ngưỡng `memory.high`. Đối chiếu counter trước/sau incident vì các counter thường tích lũy trong vòng đời cgroup.

`memory.current` là memory charge của cgroup; swap được theo dõi riêng qua `memory.swap.current`/`memory.swap.max` khi controller hỗ trợ. Khi điều tra pressure, hãy xem cả hai thay vì cộng hoặc so sánh chúng như cùng một metric. `memory.stat` giúp phân biệt anonymous, file cache và kernel categories để tìm phần tăng.

## 6. Cgroup v1: các file tương đương

Một số hệ thống cũ dùng memory controller của cgroup v1. Các file thường gặp:

| File | Ý nghĩa |
|---|---|
| `memory.usage_in_bytes` | Memory usage được tính cho cgroup |
| `memory.limit_in_bytes` | Giới hạn memory của cgroup |
| `memory.max_usage_in_bytes` | Mức peak usage |
| `memory.failcnt` | Số lần chạm giới hạn/không cấp phát theo controller |
| `memory.oom_control` | Trạng thái/thông tin OOM controller |
| `memory.stat` | Phân rã usage theo loại |
| `memory.memsw.usage_in_bytes` / `memory.memsw.limit_in_bytes` | Memory cộng swap usage/limit nếu kernel bật accounting memsw |

Đường dẫn controller v1 thường nằm dưới `/sys/fs/cgroup/memory/...`, nhưng mount layout phụ thuộc host và runtime. Không áp dụng lệnh cgroup v2 cho hệ thống v1 hoặc ngược lại; trước tiên xác định phiên bản cgroup.

## 7. Memory của container lớn hơn Java heap

Một sai lầm phổ biến là đặt `-Xmx` bằng memory limit của container. `-Xmx` chỉ giới hạn Java heap tối đa; process còn dùng nhiều vùng khác.

Mô hình ngân sách đơn giản:

\[
M_{container} \approx M_{heap} + M_{metaspace} + M_{code} + M_{threads}
+ M_{direct/native} + M_{mapped} + M_{runtime} + M_{other}
\]

Trong đó:

- `M_heap`: heap committed/resident tùy trạng thái page và GC.
- `M_metaspace`: class metadata và class space.
- `M_code`: code cache và cấu trúc JIT.
- `M_threads`: native stack và cấu trúc quản lý thread.
- `M_direct/native`: direct buffer, JNI, native library và allocator.
- `M_mapped`: file mapping và các vùng mapped được tính vào memory accounting.
- `M_runtime`: GC structures, JVM internal structures và runtime overhead.
- `M_other`: process khác trong cùng cgroup, file cache và memory kernel được tính theo controller.

Đây là mô hình khái niệm, không phải công thức đo chính xác. Một số vùng có thể được chia sẻ hoặc tính phí theo cách khác nhau tùy kernel/cgroup. Container limit cần chừa headroom cho peak allocation, native library, thread tăng đột biến và sidecar nếu chúng nằm trong cùng memory cgroup.

### 7.1. Heap max không bằng RSS

- `-Xmx` là giới hạn heap tối đa mà JVM có thể sử dụng.
- Heap committed là vùng JVM đã commit để dùng; không nhất thiết toàn bộ đang resident trong RAM.
- RSS là các trang memory resident của process tại thời điểm đo.
- Cgroup memory usage là memory được controller tính cho nhóm process; có thể gồm file cache và kernel memory theo accounting của kernel.

Vì vậy, `Xmx=1g` không có nghĩa process chỉ dùng 1 GiB và `RSS` không nhất thiết bằng heap used. Cũng không thể lấy `Xmx` trừ khỏi container limit rồi coi phần còn lại là chính xác lượng native memory khả dụng.

## 8. JVM container awareness và heap sizing

JVM hiện đại có khả năng nhận diện giới hạn container để tính ergonomics, nhưng hành vi phụ thuộc JDK/vendor/version và cấu hình. Kiểm tra runtime thực tế thay vì giả định JVM luôn nhận đúng limit.

Các công cụ/flag hữu ích:

```bash
java -XshowSettings:system -version
jcmd <pid> VM.info
jcmd <pid> VM.flags
```

Với HotSpot, có thể dùng `-XX:MaxRAMPercentage` để đặt tỷ lệ heap max dựa trên memory mà JVM nhận diện. `-Xmx`/`-XX:MaxHeapSize` đặt giới hạn cụ thể và có thể override ergonomics theo cấu hình. Không đặt heap chiếm toàn bộ container limit; cần tính phần native/off-heap, thread, GC, sidecar và headroom.

Ví dụ container limit 2 GiB không đồng nghĩa có thể đặt `-Xmx2g`. Nếu heap chạm gần 2 GiB, chỉ một lượng direct buffer, thread stack hoặc metaspace bổ sung cũng có thể làm cgroup vượt giới hạn. Heap sizing phải dựa trên load test và đo peak process/cgroup memory.

## 9. OOM kill trong Kubernetes và container runtime

Trong Kubernetes, cần phân biệt ít nhất ba tình huống:

- **Container OOMKilled:** container bị kernel kill do memory cgroup OOM; trạng thái terminated thường có `reason: OOMKilled`, exit code thường là 137.
- **Pod eviction do node pressure:** kubelet evict pod vì node thiếu memory hoặc tài nguyên khác. Pod status thường có reason `Evicted`; đây là hành động của kubelet, có thể có grace period, khác với cgroup OOM kill trực tiếp.
- **Process bị kill bởi tác nhân khác:** operator, liveness policy, runtime hoặc host có thể gửi signal; exit 137 riêng lẻ chưa đủ để kết luận OOM.

Các lệnh kiểm tra thường dùng:

```bash
kubectl describe pod <pod> -n <namespace>
kubectl get pod <pod> -n <namespace> -o yaml
kubectl logs <pod> -n <namespace> --previous
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

Với Docker, `docker inspect` có thể cho biết trạng thái OOM và exit code mà runtime ghi nhận:

```bash
docker inspect --format '{{.State.OOMKilled}} {{.State.ExitCode}}' <container>
docker stats <container>
```

Các số liệu runtime là snapshot/record của container; vẫn cần đối chiếu kernel/cgroup evidence và timestamp.

Kiểm tra container cụ thể trong Pod, vì Pod có thể chứa application container và sidecar. Xem `lastState.terminated.reason`, `exitCode`, `finishedAt`, restart count, events và log của lần chạy trước. `kubectl logs --previous` có thể không còn log nếu container đã restart nhiều lần hoặc log rotation đã xóa dữ liệu.

Trong Kubernetes, memory request ảnh hưởng scheduling/QoS và eviction decisions; memory limit được runtime triển khai bằng cgroup limit. Không xem request là hard cap. Cũng cần tính tổng memory của các container/sidecar theo scope cgroup và cấu hình Pod thực tế.

## 10. Exit code và signal

Trên Unix-like systems, process kết thúc do signal thường được shell biểu diễn bằng `128 + signal number`. `SIGKILL` là signal 9 nên exit status thường là 137. Tuy nhiên:

- Exit code 137 không chứng minh OOM killer là tác nhân.
- OOM kill có thể không để lại log ứng dụng cuối cùng.
- Container runtime có thể hiển thị trạng thái khác nhau tùy phiên bản.
- Orchestrator có thể báo `OOMKilled` dựa trên runtime termination reason.

Hãy ghép ít nhất ba nguồn: container termination state, cgroup/kernel OOM evidence và timestamp của process/log. Nếu chỉ có exit 137, kết luận chính xác là process bị `SIGKILL` hoặc runtime báo status tương đương; nguyên nhân cần thêm bằng chứng.

## 11. Kernel log và OOM evidence

Trên Linux host, kernel log có thể ghi các dòng như `Out of memory`, `oom-kill`, `Memory cgroup out of memory` hoặc `Killed process`. Ví dụ:

```bash
dmesg -T | grep -i -E 'oom|killed process|memory cgroup'
journalctl -k --since '2026-12-04 10:00:00'
```

Quyền truy cập kernel log có thể bị hạn chế trong container; lệnh `dmesg` bên trong container có thể không thấy log host. Khi đó cần node-level observability, quyền của operator hoặc log từ nền tảng quản lý cluster.

Trong log kernel, xác định:

- PID/process bị kill.
- Cgroup/memory controller liên quan.
- `constraint=CONSTRAINT_MEMCG` hay global OOM context nếu được ghi.
- Memory usage/limit và các task trong nhóm.
- Thời điểm xảy ra so với JVM log, restart và traffic spike.

Kernel log có thể bị rotate hoặc không được lưu lâu. Cần thu thập cgroup counters và orchestrator events liên tục, không đợi đến khi incident xảy ra mới tìm.

## 12. Đo process RSS và memory mapping

Các file `/proc` giúp xem trạng thái process:

```bash
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
cat /proc/<pid>/limits
```

Các trường thường quan tâm:

- `VmRSS`: resident set size theo `/proc/<pid>/status`.
- `VmHWM`: RSS high-water mark nếu kernel cung cấp.
- `Threads`: số thread của process.
- `VmSize`: virtual address space, không phải lượng RAM đang dùng.
- `Rss`, `Pss`, `Private_Clean`, `Private_Dirty` trong `smaps_rollup`: giúp phân tích shared/private mapping và resident pages.
- `Max open files` trong `/proc/<pid>/limits`: giới hạn file descriptor.

RSS của process không nhất thiết bằng memory.current của cgroup. Cgroup có thể chứa nhiều process, page cache và kernel memory được tính phí. PSS phân bổ shared pages theo tỷ lệ, hữu ích khi so sánh process dùng chung library/mapping.

## 13. Chẩn đoán từ phía JVM

Khi process còn sống hoặc có thể khởi động lại với cùng cấu hình, thu thập:

```bash
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print
jcmd <pid> VM.flags
jcmd <pid> VM.native_memory summary scale=MB
```

Ý nghĩa:

- `GC.heap_info`: heap region/usage theo collector và JVM.
- `Thread.print`: số thread, trạng thái và stack để tìm thread tăng bất thường hoặc deadlock.
- `VM.flags`: xác nhận `Xmx`, direct memory và các flag thực tế.
- `VM.native_memory summary`: thống kê native allocation mà HotSpot Native Memory Tracking theo dõi.

`jcmd` cần quyền attach và process còn hoạt động. Nếu process đã bị `SIGKILL`, không thể chạy lệnh này sau sự kiện. Hãy thu thập định kỳ hoặc dùng JMX/JFR/agent/sidecar phù hợp để có dữ liệu trước incident.

## 14. Native Memory Tracking không phải toàn bộ RSS

HotSpot Native Memory Tracking (NMT) phải được bật khi JVM khởi động:

```bash
-XX:NativeMemoryTracking=summary
```

Hoặc dùng `detail` khi cần phân tích sâu hơn và chấp nhận overhead. Sau đó có thể truy vấn:

```bash
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
```

NMT giúp phân loại các vùng native mà HotSpot theo dõi, ví dụ Java heap reservation/commit, class, thread, code, GC và internal. NMT không phải phép đo đầy đủ mọi allocation của JNI/third-party native library, kernel memory, page cache hay toàn bộ RSS. So sánh NMT với RSS/cgroup để tìm phần chênh lệch, không xem hai số phải bằng nhau.

NMT có overhead về memory/CPU; lựa chọn `summary` hay `detail` dựa trên mức quan sát cần thiết. Nếu không bật từ đầu, thường không thể bật đầy đủ cho một process đang chạy rồi khôi phục lịch sử allocation đã mất.

## 15. Heap dump và GC log

Có thể cấu hình JVM để tạo heap dump khi Java OOME:

```bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/diagnostics/heapdump
-XX:ErrorFile=/var/diagnostics/hs_err_pid%p.log
-Xlog:gc*,safepoint:file=/var/diagnostics/gc.log:time,uptime,level,tags
```

Heap dump hữu ích để tìm dominator, retained object graph, collection tăng bất thường và reference path. GC log cho biết allocation pressure, pause, promotion, old-generation occupancy và khả năng thu hồi.

`-XX:ErrorFile` chỉ định nơi ghi fatal error log khi JVM gặp lỗi nghiêm trọng cần tạo hs_err log; nó không phải file log đảm bảo xuất hiện cho mọi Java OOME. Heap dump được điều khiển riêng bởi `HeapDumpOnOutOfMemoryError`. Cần phân biệt hai artifact này khi chuẩn bị dung lượng và runbook.

Nhưng cần lưu ý:

- Heap dump có thể rất lớn, gần với dung lượng heap đang sử dụng và cần đủ disk quota.
- Tạo dump có thể gây pause dài và tăng I/O.
- Nếu process bị OS `SIGKILL`, JVM không có cơ hội chạy hook tạo dump.
- Heap dump chủ yếu phản ánh Java heap; không giải thích đầy đủ direct memory, native allocator, thread stack hoặc kernel memory.
- Dump có thể chứa dữ liệu nhạy cảm; phải bảo vệ quyền truy cập, encryption và retention.

Đặt dump path trên volume có dung lượng và quyền ghi phù hợp. Không đặt nhiều dump vào writable layer nhỏ của container nếu chưa có quota/cleanup.

## 16. BufferPoolMXBean và direct/mapped memory

Java cung cấp `BufferPoolMXBean` để quan sát buffer pools như `direct` và `mapped`:

```java
for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(
        BufferPoolMXBean.class)) {
    System.out.printf("%s count=%d capacity=%d used=%d%n",
            pool.getName(),
            pool.getCount(),
            pool.getTotalCapacity(),
            pool.getMemoryUsed());
}
```

Các số này hữu ích để phát hiện direct buffer tăng, nhưng không đại diện cho toàn bộ native memory. Pool custom hoặc allocator bên thứ ba cần expose metric riêng. `totalCapacity` và `memoryUsed` cũng có semantics khác nhau; không thay thế việc theo dõi allocator retained bytes và process RSS.

## 17. Chẩn đoán thread stack và PID limit

Mỗi platform thread thường cần native stack và cấu trúc kernel/JVM. Nhiều thread có thể làm native memory tăng dù heap gần như ổn định.

Kiểm tra:

```bash
grep -E 'Threads|VmRSS|VmHWM' /proc/<pid>/status
cat /proc/<pid>/limits
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.events
```

Với cgroup v2, `pids.current` và `pids.max` thuộc PID controller; đường dẫn có thể khác theo cgroup mount. Trong cgroup v1, tìm PID controller mount tương ứng. `pids.max` giới hạn số task trong cgroup, bao gồm thread theo cách Linux tính task, không chỉ Java `Thread` object. `pids.events` có thể cung cấp counter về việc tạo task bị chặn bởi giới hạn PID.

Nếu gặp `unable to create native thread`, kiểm tra thread dump và thread growth trước khi tăng `-Xss` hoặc PID limit. Giảm stack size có thể giảm footprint nhưng cũng làm tăng nguy cơ `StackOverflowError` với call depth lớn; thay đổi phải được test.

## 18. Một quy trình điều tra incident

Khi Java service bị restart hoặc mất kết nối đột ngột, làm theo thứ tự:

1. **Xác định kiểu kết thúc:** có Java OOME stack trace, exit 137, `OOMKilled`, `Evicted` hay signal khác?
2. **Đồng bộ thời gian:** đối chiếu timestamp giữa application log, container status, cgroup counters, kernel log và deployment events.
3. **Xác định phạm vi memory:** process RSS, cgroup memory, heap used/committed/max, direct/mapped, thread count và sidecar.
4. **Kiểm tra limit:** `memory.max`/v1 limit, Kubernetes memory limit, parent cgroup và host pressure.
5. **Tìm loại OOME:** heap, metaspace, direct buffer, native thread, array size hoặc GC overhead.
6. **Xem GC và heap:** xác định live set, allocation rate, pause và object retention.
7. **Xem native memory:** NMT, BufferPoolMXBean, RSS/PSS, thread stack và memory mapping.
8. **Kiểm tra backlog:** queue, cache, request in-flight, connection pool và payload size có tăng không?
9. **Kiểm tra thay đổi gần nhất:** deploy, traffic, JDK/flag, container limit, library, dataset hoặc concurrency.
10. **Xác minh giả thuyết:** tái hiện bằng load test/soak test với cùng container limit và quan sát các metric trước khi thay đổi cấu hình.

Không tăng heap ngay khi thấy OOM. Trước tiên xác định cạn vùng nào và ai giữ memory. Nếu nguyên nhân là direct buffer hoặc thread stack, tăng `Xmx` có thể khiến OOM kill xảy ra sớm hơn.

## 19. Ví dụ phân tích ba tình huống

### 19.1. Java heap OOME nhưng không có cgroup OOM event

Dấu hiệu:

- Log có `java.lang.OutOfMemoryError: Java heap space`.
- Heap used gần `-Xmx`.
- `memory.events` không tăng `oom_kill`.
- Process có thể vẫn chạy một phần hoặc kết thúc theo uncaught error/application policy.

Hướng điều tra: heap dump, dominator tree, GC log, cache/queue retention, object allocation và workload. Nếu live set hợp lệ nhưng lớn hơn heap, xem lại sizing; nếu object không được giải phóng do reference ngoài ý muốn, sửa lifecycle/leak.

### 19.2. Container OOM kill dù heap chưa chạm Xmx

Dấu hiệu:

- Container state báo `OOMKilled`, thường exit 137.
- Kernel/cgroup ghi `oom_kill` tăng.
- `memory.current` chạm gần `memory.max`.
- Heap used còn thấp hơn `Xmx` đáng kể.
- RSS hoặc cgroup anonymous/file memory tăng.

Hướng điều tra: direct/mapped buffers, NMT, thread stack, JNI/native libraries, allocator retention, file cache, sidecar và memory mapping. Đặt heap max thấp hơn container limit với headroom dựa trên số đo thực tế.

### 19.3. `unable to create native thread` nhưng heap còn nhiều

Dấu hiệu:

- Log có OOME về native thread.
- Thread count tăng cao hoặc cgroup PID limit đã chạm.
- Heap used còn thấp.
- Có thể có `pids.events`/resource limit liên quan hoặc lỗi OS tạo thread.

Hướng điều tra: thread dump, thread leak, executor không bounded, blocking task, `pids.max`, `RLIMIT_NPROC`, stack size và native memory. Giới hạn executor/queue và sửa vòng đời task; tăng heap không giải quyết được PID limit.

## 20. Phòng ngừa OOM trong container

### 20.1. Lập memory budget

Đặt `Xmx` dựa trên phần ngân sách còn lại sau khi trừ native/off-heap và headroom:

\[
M_{heapTarget} \le M_{containerLimit} - M_{nonHeapPeak} - M_{headroom}
\]

`M_nonHeapPeak` cần đo dưới tải thực tế và gồm metaspace, code cache, thread stacks, direct/native allocation, mapping và runtime overhead. Thêm dự phòng cho file cache/kernel/sidecar theo accounting của cgroup. Không lấy một con số trung bình thấp làm peak budget.

### 20.2. Giới hạn từng loại tài nguyên

- Heap: đặt `-Xmx` hoặc `MaxRAMPercentage` có headroom.
- Direct memory: cân nhắc `-XX:MaxDirectMemorySize`, đồng thời giới hạn buffer pool/application allocator.
- Thread: giới hạn executor, platform thread và queue; đo `pids.current`.
- Connection: giới hạn pool size, acquisition waiters và timeout.
- Cache: giới hạn count/weight, TTL và loader concurrency.
- Queue: giới hạn message count, bytes, payload size và in-flight work.
- File/socket: giới hạn open descriptors, connection lifetime và cleanup.
- Native library: theo dõi allocator/JNI và đặt quota nếu thư viện hỗ trợ.

### 20.3. Giữ headroom và kiểm thử peak

Container memory limit không nên được dùng hết trong trạng thái bình thường. Headroom cần đủ cho GC, JIT, thread burst, response serialization, native allocation và shutdown/cleanup. Chạy load test với payload lớn, concurrency cao, cache warm-up và dependency chậm để đo peak RSS/cgroup usage.

## 21. Alerting nên phân biệt JVM OOME và cgroup OOM

Không dùng một cảnh báo chung tên `memory high` cho mọi tình huống. Nên có các tín hiệu riêng:

| Nhóm | Metric/log cần có | Cảnh báo gợi ý |
|---|---|---|
| Heap | Heap used/max, old-gen occupancy, GC pause, OOME log | Heap gần max kéo dài hoặc OOME xuất hiện |
| Direct/mapped | BufferPoolMXBean count/capacity/used | Direct memory tăng bất thường |
| Native JVM | NMT categories, process RSS | RSS tăng nhanh trong khi heap ổn định |
| Container | `memory.current/max`, `memory.events` | Gần hard limit, `high`/`max`/`oom_kill` tăng |
| Thread/PID | Thread count, `pids.current/max`, executor queue | Thread/PID gần trần hoặc tăng không hồi |
| Kubernetes | `OOMKilled`, `Evicted`, restart count, events | Restart lặp lại hoặc node pressure |
| Disk dump | Free bytes, dump write failure | Không đủ disk để ghi heap dump/log |

Lưu metric theo thời gian và giữ counter trước/sau restart nếu có thể. Sau khi container bị thay thế, filesystem cục bộ và cgroup path cũ có thể biến mất; cần export telemetry ra hệ thống ngoài process.

## 22. Những sai lầm thường gặp

- **Coi mọi OOM là Java heap OOME:** OS có thể kill process khi direct/native/thread/file-cache memory làm cgroup vượt limit. Đối chiếu JVM và cgroup.
- **Coi exit 137 luôn là OOM:** đây thường là `SIGKILL`, nhưng cần kernel/cgroup/orchestrator evidence để xác định nguyên nhân.
- **Đặt `-Xmx` bằng container limit:** không còn chỗ cho metaspace, direct memory, thread stack và native overhead.
- **Dùng heap dump để chẩn đoán mọi OOM:** heap dump không thể giải thích toàn bộ native/cgroup memory và không được tạo khi process bị SIGKILL.
- **Chỉ xem heap used:** RSS/cgroup có thể tăng do direct buffer, thread, JNI hoặc file cache.
- **Nhầm `VmSize` với RAM:** virtual address space không phải resident memory.
- **Tăng heap để sửa native thread OOME:** có thể làm phần native memory còn lại nhỏ hơn.
- **Bật NMT rồi kỳ vọng nó bằng RSS:** NMT không theo dõi toàn bộ native/OS memory.
- **Đọc cgroup root mà không xác định cgroup process:** có thể xem nhầm parent hoặc sai container.
- **Coi memory request là hard limit trong Kubernetes:** limit mới là hard cgroup constraint; request chủ yếu phục vụ scheduling/QoS.
- **Chờ JVM shutdown hook ghi log khi OOM kill:** `SIGKILL` không chạy hook.
- **Không giữ kernel events:** container restart có thể làm mất bằng chứng local.
- **Tăng limit mà không tìm nguyên nhân:** chỉ trì hoãn leak, backlog hoặc unbounded concurrency.

## 23. Checklist điều tra

- Có Java `OutOfMemoryError` stack trace hay process bị signal kill?
- Container runtime/Kubernetes có báo `OOMKilled` hay `Evicted` không?
- Exit code 137 có được xác nhận bằng kernel/cgroup evidence không?
- `memory.current`, `memory.max` và `memory.events` thay đổi ra sao?
- Đang dùng cgroup v1 hay v2 và đã đọc đúng cgroup path chưa?
- Heap used/committed/max có chạm giới hạn không?
- Direct/mapped buffer và NMT có tăng không?
- Thread count, stack size, `pids.current/max` và OS process limits thế nào?
- RSS/PSS, file mapping và cgroup memory.stat chỉ ra vùng nào tăng?
- Sidecar/process khác có cùng cgroup hoặc cùng Pod memory budget không?
- Có heap dump, GC log, JFR và log JVM trước incident không?
- Disk quota có đủ để lưu dump không?
- Queue/cache/in-flight request có tăng trước sự cố không?
- `Xmx` có để lại headroom cho non-heap/native memory không?
- Đã tái hiện bằng load/soak test trong cùng container limit chưa?

## 24. Kết luận

Java `OutOfMemoryError` là lỗi do JVM phát ra khi một allocation hoặc tài nguyên runtime không thể đáp ứng theo giới hạn/trạng thái hiện tại. OS OOM kill là quyết định của kernel hoặc memory controller để dừng process khi memory pressure vượt khả năng đáp ứng. OOME thường có thể để lại stack trace/heap dump nếu JVM còn hoạt động; `SIGKILL` thì không cho Java cơ hội cleanup hay ghi dump.

Để phân biệt, kết hợp log JVM, termination reason/exit status, kernel log, cgroup `memory.events`, process RSS và JVM memory metrics. Đặc biệt, heap chỉ là một phần memory của container: metaspace, code cache, thread stack, direct/native buffer, JNI, memory mapping, file cache và process khác đều có thể góp vào quota. Đặt heap max có headroom, giới hạn từng resource pool/queue/thread, bật telemetry từ trước incident và kiểm thử peak load. Khi xác định được vùng memory thực sự tăng, mới chọn cách sửa đúng thay vì tăng `-Xmx` theo phản xạ.
