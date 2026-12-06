# Khởi động nhiều JVM trên cùng máy và cạnh tranh tài nguyên

Mỗi lần chạy lệnh `java` thông thường tạo một tiến trình JVM riêng. Mỗi tiến trình có Java heap, garbage collector, JIT compiler, code cache, metaspace, thread và cấu hình runtime riêng. Tuy nhiên, các JVM trên cùng máy hoặc cùng container vẫn chia sẻ tài nguyên của hệ điều hành: CPU, RAM, page cache, thiết bị lưu trữ, network stack, file descriptors và giới hạn cgroup.

Vì vậy, khởi động thêm một JVM không chỉ làm tăng số process. Nó có thể làm các JVM khác chậm đi do CPU oversubscription, memory pressure, GC chạy đồng thời, I/O cạnh tranh, cạn thread/PID hoặc xung đột cổng. Trong container, một điểm dễ nhầm là nhiều JVM trong cùng một cgroup thường cùng nhìn thấy một CPU quota và memory limit. Nếu mỗi JVM tự tính heap hoặc thread pool như thể nó được sở hữu toàn bộ giới hạn đó, tổng tài nguyên có thể vượt ngân sách.

Bài học này trình bày cách nhiều JVM cùng tồn tại trên một host/container, cách lập ngân sách CPU và bộ nhớ, cách khởi động từng process với cấu hình riêng, cách nhận biết tranh chấp tài nguyên và cách quan sát từng JVM cùng giới hạn cgroup.

## 1. Một JVM tương ứng với một process

### 1.1 Ranh giới process

Khi chạy:

```bash
java -jar service-a.jar
```

hệ điều hành tạo một process chạy JVM. Nếu chạy thêm:

```bash
java -jar service-b.jar
```

thì thông thường có process JVM thứ hai. Hai process có không gian địa chỉ ảo riêng và không dùng chung Java heap.

Mỗi process JVM thường sở hữu riêng:

- Java heap và các generation/region do collector quản lý.
- Metaspace và class metadata của các class đã nạp.
- JIT compiler, compiled code và code cache.
- GC workers, compiler threads, VM threads và application threads.
- Runtime state, system properties, class loaders và static fields.
- GC log, JFR recording và các cấu hình JVM riêng.

Hai JVM không chia sẻ object Java chỉ vì chúng chạy cùng máy hoặc cùng container. Muốn trao đổi dữ liệu, chúng phải dùng IPC, socket, file, shared memory có giao thức riêng, database hoặc một hệ thống messaging.

### 1.2 Những gì vẫn được chia sẻ

Các process cùng host vẫn cạnh tranh:

| Tài nguyên | Cách nhiều JVM ảnh hưởng lẫn nhau |
|---|---|
| CPU/core | Application threads, JIT và GC threads cùng được scheduler phân phối trên các CPU có sẵn. |
| RAM | Heap, native memory, thread stacks, page cache và process khác cùng tiêu thụ bộ nhớ vật lý. |
| Disk I/O | Class loading, JAR reads, logs, heap dump, JFR và application files có thể tranh thiết bị lưu trữ. |
| Network | Socket, bandwidth, connection tracking, ephemeral ports và network namespace phụ thuộc cấu hình host/container. |
| File descriptors | Mỗi process có giới hạn riêng; hệ thống cũng có giới hạn tổng thể. |
| Kernel tasks/PIDs | Platform threads và process dùng tài nguyên task của kernel; cgroup pids controller có thể giới hạn tổng số. |
| Page cache | Các file JAR, class, log và file mapping có thể cùng sử dụng cache của kernel. |
| NUMA/cache topology | CPU và memory locality có thể ảnh hưởng latency khi nhiều process chạy trên nhiều node. |

Ranh giới process cô lập trạng thái JVM, nhưng không tạo ra một máy vật lý riêng cho mỗi JVM.

### 1.3 Nhiều JVM trong một container và nhiều container

Hai mô hình triển khai thường gặp:

1. Nhiều JVM cùng chạy trong một container: các process thường cùng chịu một cgroup CPU/memory/pids limit và thường chia sẻ network namespace, filesystem view và container lifecycle.
2. Mỗi JVM chạy trong một container riêng: mỗi container có thể có cgroup và network namespace riêng, nhưng các container vẫn cạnh tranh tài nguyên host và có thể cùng bị giới hạn bởi parent cgroup hoặc quota cấp node.

Container không phải VM đầy đủ. Cgroup giới hạn/ghi nhận tài nguyên process; namespace cô lập một số góc nhìn của hệ điều hành. Các JVM trong cùng container vẫn là các process độc lập, nhưng resource limit của container thường áp dụng tổng cho tất cả.

## 2. Khởi động nhiều JVM với cấu hình riêng

### 2.1 Tách port, log và heap

Hai instance của cùng một ứng dụng cần các thông số process riêng, đặc biệt nếu chúng cùng listen trên một network namespace:

```bash
java \
  -Xms512m -Xmx2g \
  -XX:ActiveProcessorCount=2 \
  -Dserver.port=8081 \
  -Dinstance.name=service-a \
  -Xlog:gc*:file=/var/log/service-a/gc.log:time,uptime,level,tags \
  -jar service.jar
```

Process thứ hai có thể dùng:

```bash
java \
  -Xms512m -Xmx2g \
  -XX:ActiveProcessorCount=2 \
  -Dserver.port=8082 \
  -Dinstance.name=service-b \
  -Xlog:gc*:file=/var/log/service-b/gc.log:time,uptime,level,tags \
  -jar service.jar
```

Đây là cấu hình minh họa. `ActiveProcessorCount` chỉ điều chỉnh số CPU mà JVM dùng cho một số phép tính ergonomics; nó không dành riêng hai core vật lý cho process và không thay thế CPU quota/affinity của hệ điều hành.

Ngoài HTTP port, cần tách các endpoint và đường dẫn có thể xung đột:

- Management/JMX port và remote management configuration.
- Debug port nếu bật JDWP.
- Admin/metrics/health endpoint.
- PID file, lock file và thư mục tạm.
- Log file, JFR output và heap dump path.
- Socket hoặc file IPC mà ứng dụng bind độc quyền.

Nếu hai JVM ghi vào cùng một file mà không có cơ chế phối hợp, log có thể trộn, rotate sai hoặc bị ghi đè. Đặt tên file có instance ID hoặc PID.

### 2.2 Kiểm tra process và PID

Trên Linux:

```bash
pgrep -af 'java|service.jar'
ps -eo pid,ppid,nlwp,%cpu,%mem,rss,etime,args --sort=-%cpu
```

`pgrep` giúp tìm process; `ps` cho snapshot về CPU, RSS, số thread (`nlwp`) và thời gian chạy. PID có thể thay đổi sau restart, vì vậy hệ thống giám sát nên gắn PID với service/instance identity và thời điểm khởi động.

Với mỗi process, ghi lại:

- PID và command line/JVM flags.
- JDK vendor/version.
- Heap limits và CPU ergonomics.
- Container/cgroup ID.
- Listen ports và management ports.
- Thư mục log, JFR và dump riêng.

### 2.3 Không dùng cùng file output cho mọi JVM

Các JVM cần output độc lập để điều tra đúng process:

```text
/var/log/app-a/gc.log
/var/log/app-b/gc.log
/var/log/app-a/jfr/recording.jfr
/var/log/app-b/jfr/recording.jfr
/var/dumps/app-a/heap-%p.hprof
/var/dumps/app-b/heap-%p.hprof
```

Một số option hỗ trợ token PID như `%p`; kiểm tra tài liệu của đúng option/JDK. Nếu không có token, hãy dùng đường dẫn riêng cho từng instance. Đảm bảo volume có đủ dung lượng vì heap dump có thể rất lớn.

## 3. CPU: scheduler, quota và oversubscription

### 3.1 Các JVM cùng chia sẻ CPU

Giả sử host có 8 logical CPUs và chạy 4 JVM. Mỗi JVM có thể tạo application threads, GC threads, JIT compiler threads và VM service threads. Tổng số runnable threads có thể lớn hơn nhiều so với 8.

Khi nhiều thread runnable cùng tranh CPU:

- Scheduler phải context-switch thường xuyên hơn.
- Thread chờ được cấp CPU lâu hơn.
- Cache locality có thể xấu đi.
- JIT compilation và GC có thể tranh CPU với request processing.
- Tail latency tăng dù không có GC pause dài.

Số JVM không phải yếu tố duy nhất; thread count, tỷ lệ CPU-bound, mức concurrency và scheduler policy mới quyết định áp lực thực tế.

### 3.2 CPU quota khác CPU affinity

Hai cơ chế thường bị nhầm:

- **CPU quota:** giới hạn lượng CPU time một cgroup có thể tiêu thụ trong một chu kỳ. Ví dụ quota tương đương 2 CPU nghĩa là tổng các process trong cgroup chỉ được dùng khoảng hai CPU liên tục theo thời gian quota.
- **CPU affinity/cpuset:** giới hạn CPU nào process/cgroup được phép chạy trên. Một cpuset có thể cho phép CPU 2–5, nhưng quota vẫn có thể giới hạn tổng CPU time thấp hơn số CPU đó.

CPU shares/weight là trọng số phân phối tương đối khi có contention; chúng không giống hard quota. Một container có weight cao vẫn có thể bị giới hạn bởi quota hoặc parent cgroup.

### 3.3 Cgroup v2: kiểm tra CPU

Trên Linux dùng cgroup v2, các file thường gặp gồm:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
```

`cpu.max` chứa quota và period; giá trị `max` ở vị trí quota biểu thị không đặt quota ở cấp đó. `cpu.stat` có thể cho biết thời gian sử dụng và số lần throttling. `cpuset.cpus.effective` cho biết CPU thực tế được phép dùng theo cgroup hierarchy.

Đường dẫn thực tế có thể nằm sâu hơn trong cgroup tree; kiểm tra `/proc/self/cgroup` và mount cgroup trước khi đọc. Trên cgroup v1, các file và controller được mount riêng, chẳng hạn `cpu.cfs_quota_us`, `cpu.cfs_period_us` và `cpuset.cpus`.

### 3.4 JVM container awareness

HotSpot hiện đại trên Linux có thể đọc giới hạn container/cgroup để điều chỉnh một số ergonomics như heap sizing và số processor khả dụng. Container support được bật mặc định trên nhiều bản JDK hiện đại; lịch sử hỗ trợ và backport phụ thuộc phiên bản/vendor.

Kiểm tra JDK và log nhận diện container:

```bash
java -version
java -Xlog:os+container=info -version
```

Unified Logging tag `os+container` và mức log hỗ trợ phụ thuộc JDK. Trên runtime không hỗ trợ tag này, xem flags và tài liệu tương ứng.

### 3.5 Nhiều JVM trong cùng cgroup có thể cùng tính toàn bộ quota

Đây là tình huống dễ gây oversubscription. Nếu hai JVM cùng nằm trong một container có quota tương đương 4 CPU, cả hai có thể nhìn thấy quota 4 CPU. Mỗi JVM có thể chọn thread pool hoặc GC concurrency dựa trên con số đó. Tổng số thread hoạt động và runnable của cả hai process có thể lớn hơn nhiều mức CPU quota tổng.

Ví dụ, mỗi JVM dùng common ForkJoinPool có parallelism gần với số processor khả dụng. Nếu cả hai đều thấy 4 processor, mỗi process có thể tạo pool với parallelism gần 3 theo mặc định thông thường. Cộng thêm request threads, GC workers và compiler threads, tổng concurrency có thể vượt đáng kể 4 CPU.

### 3.6 Dùng ActiveProcessorCount có chủ đích

```bash
java -XX:ActiveProcessorCount=2 -jar service.jar
```

Flag này làm JVM dùng số processor chỉ định cho các quyết định ergonomics liên quan. Nó có thể giúp giới hạn các pool tự động được sizing theo processor count, nhưng:

- Không pin process vào hai core.
- Không tạo quota riêng.
- Không bảo đảm toàn bộ thư viện dùng cùng một processor count.
- Không thay thế cấu hình parallelism của executor do ứng dụng tự tạo.

Nếu có nhiều JVM trong cùng cgroup, hãy phân bổ ngân sách concurrency giữa các process và cấu hình executor/GC phù hợp với tổng quota. Khi cần isolation rõ ràng, cân nhắc đặt mỗi JVM trong cgroup/container riêng với quota riêng.

## 4. Bộ nhớ: heap không phải toàn bộ process memory

### 4.1 Các thành phần bộ nhớ của một JVM

Một JVM tiêu thụ nhiều loại bộ nhớ:

| Thành phần | Nội dung |
|---|---|
| Java heap | Object và array do GC quản lý. |
| Metaspace | Class metadata và metadata liên quan class loader. |
| Code cache | Mã máy do JIT biên dịch và metadata liên quan. |
| Thread stacks | Stack native của platform threads; virtual thread có mô hình lưu stack khác nhưng vẫn cần runtime memory. |
| Direct buffers | Bộ nhớ ngoài heap, ví dụ `ByteBuffer.allocateDirect()`. |
| GC/runtime metadata | Remembered sets, mark bitmap, region/page metadata và cấu trúc nội bộ collector. |
| JNI/native libraries | Allocation từ native code, thư viện C/C++ và runtime. |
| Memory-mapped files | JAR, file mapping và vùng mapping khác. |

`-Xmx` chỉ giới hạn Java heap tối đa. Nó không giới hạn tổng RSS của process và không bảo đảm process nằm trong container memory limit.

### 4.2 Lập ngân sách tổng cho nhiều JVM

Một mô hình ước lượng ban đầu:

```text
Container memory budget
  >= sum(per-JVM heap budget
         + per-JVM native/non-heap budget)
     + charged page cache / kernel overhead
     + safety margin
```

Ở cấp host, còn phải tính các process khác, OS services, page cache và memory của container khác. Không nên đặt tổng `-Xmx` bằng toàn bộ memory limit.

Ví dụ minh họa: container có memory limit 12 GiB. Nhóm vận hành dự trù 2 GiB cho overhead, cache và margin; phần còn lại chia cho hai JVM, mỗi JVM có ngân sách process khoảng 5 GiB. Nếu mỗi process cần khoảng 2 GiB cho native/non-heap, heap tối đa 3 GiB là một điểm bắt đầu để đo, không phải cấu hình đúng cho mọi workload.

```bash
java -Xms1g -Xmx3g -jar service-a.jar
java -Xms1g -Xmx3g -jar service-b.jar
```

Phải xác minh RSS/committed memory thực tế, vì `-Xmx` không đồng nghĩa heap luôn resident hoặc luôn được commit toàn bộ. Ngược lại, native memory có thể tăng ngoài dự kiến.

### 4.3 Cạm bẫy của MaxRAMPercentage

HotSpot hỗ trợ các phần trăm RAM để tính heap ergonomics, ví dụ `-XX:MaxRAMPercentage`. Khi một JVM chạy trong container riêng, percentage được tính dựa trên RAM mà JVM nhận diện theo runtime. Nhưng nếu nhiều JVM cùng nằm trong một cgroup, mỗi JVM có thể nhìn thấy cùng memory limit của cgroup.

Ví dụ container có 8 GiB limit và hai JVM cùng dùng `-XX:MaxRAMPercentage=70`. Mỗi JVM có thể tính heap maximum gần 70% của cùng giới hạn đó. Tổng heap maximum lý thuyết có thể vượt xa 8 GiB, chưa kể native memory.

Với nhiều JVM trong cùng cgroup, hãy phân bổ heap per-process bằng `-Xmx` hoặc chọn percentage dựa trên ngân sách đã chia rõ ràng. Không áp dụng cùng một percentage lớn cho mọi JVM rồi giả định JVM tự chia sẻ ngân sách.

### 4.4 Xms và heap commit

`-Xms` ảnh hưởng heap ban đầu và mức heap mà JVM có thể commit sớm. Nếu đặt `-Xms` lớn cho mọi JVM, nhiều process khởi động cùng lúc có thể tạo áp lực memory sớm ngay cả khi live set còn nhỏ. Tùy collector/JDK, committed heap và resident pages không nhất thiết bằng nhau.

Đặt `-Xms` theo mục tiêu warmup/latency và ngân sách container. Với nhiều instance co-located, không sao chép một cấu hình heap lớn từ máy đơn process sang tất cả process mà không tính tổng.

## 5. OOM và memory pressure khi có nhiều JVM

### 5.1 Hai kiểu lỗi khác nhau

- **Java heap OOM:** một JVM không thể cấp phát thêm object trong heap theo giới hạn/cơ chế của nó và ném `OutOfMemoryError: Java heap space` hoặc lỗi liên quan.
- **Container/host OOM kill:** kernel/cgroup OOM killer có thể kết thúc một process khi memory charge vượt giới hạn, kể cả khi Java heap chưa chạm `-Xmx`.

Nếu một process bị kill, JVM có thể không kịp ghi heap dump hoặc log Java exception. Hãy kiểm tra container runtime, kernel log và cgroup memory events.

### 5.2 Cgroup v2 memory metrics

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
```

- `memory.current`: memory charge hiện tại của cgroup.
- `memory.max`: giới hạn memory ở cgroup đó; `max` nghĩa không có giới hạn tại cấp đó.
- `memory.events`: bộ đếm sự kiện như `high`, `max`, `oom` và `oom_kill` tùy kernel.

Trong cgroup v1, tên file thường gặp là `memory.usage_in_bytes`, `memory.limit_in_bytes` và `memory.failcnt`. Đường dẫn phụ thuộc mount và hierarchy.

### 5.3 RSS, PSS và memory charge

RSS là số trang resident được ánh xạ vào process, nhưng khi cộng RSS của nhiều JVM có thể đếm trùng các trang shared library hoặc file-backed mapping. PSS phân bổ trang shared theo tỷ lệ giữa các process; cgroup memory charge là góc nhìn khác và có thể tính page cache/kernel memory theo cấu hình kernel.

Trên Linux, có thể xem:

```bash
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
```

So sánh RSS/PSS của từng process với `memory.current` của cgroup. Không cộng RSS rồi coi đó là chính xác memory charge của container.

### 5.4 Native Memory Tracking

Nếu cần phân tích native memory của HotSpot, có thể bật NMT lúc startup:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Sau đó:

```bash
jcmd <pid> VM.native_memory summary
```

NMT có overhead và không theo dõi mọi allocation native từ thư viện bên ngoài JVM. Hãy dùng nó khi cần điều tra, và kết hợp với RSS/PSS, direct buffer metrics và container memory events.

## 6. Thread, PID và stack memory

### 6.1 Mỗi JVM có nhiều nhóm thread

Một process JVM có thể tạo:

- Application/platform threads.
- GC worker threads.
- JIT compiler threads.
- VM service threads.
- ForkJoinPool/common pool và framework executor threads.
- Native library threads.

Nếu chạy nhiều JVM, tổng số thread có thể tăng nhanh. Mỗi platform thread thường gắn với OS thread và cần native stack/metadata. Số thread lớn làm tăng memory, scheduler overhead và số kernel tasks.

### 6.2 Cgroup pids limit

Cgroup pids controller có thể giới hạn số task trong cgroup. Trên cgroup v2:

```bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
```

Giới hạn này tính cả process và thread theo task của kernel. Một JVM có thể gặp lỗi tạo thread như `unable to create native thread` dù Java heap còn nhiều, nếu cạn pids limit hoặc tài nguyên native/kernel.

### 6.3 Thread stack size

`-Xss` điều khiển stack size cho platform thread theo cách JVM hỗ trợ:

```bash
java -Xss512k -jar app.jar
```

Giảm `-Xss` có thể giảm virtual address reservation/native memory trên workload nhiều platform threads, nhưng stack quá nhỏ có thể gây `StackOverflowError`. Đừng giảm chỉ dựa trên phép nhân thread count × Xss; đo thread count, stack behavior và RSS thực tế.

Virtual thread không dùng một OS thread/stack cố định cho mỗi virtual thread như platform thread. Tuy nhiên, virtual thread vẫn cần heap/runtime memory và khi mount vẫn sử dụng carrier. Không được áp dụng phép tính stack của platform thread trực tiếp cho số lượng virtual thread.

## 7. Disk, network và các tài nguyên hệ điều hành khác

### 7.1 Disk I/O

Nhiều JVM có thể cùng:

- Đọc JAR/class trong startup và class loading.
- Ghi GC log, application log và JFR recording.
- Ghi heap dump khi sự cố.
- Đọc config/certificate hoặc file dữ liệu.
- Ghi file tạm và cache.

Khởi động đồng thời nhiều JVM có thể tạo startup I/O burst. Heap dump của một process có thể làm tăng disk latency cho các process khác. Dùng volume đủ nhanh/dung lượng, tách log path và tránh dump nhiều JVM cùng lúc nếu không cần.

### 7.2 Network ports và namespace

Trong cùng network namespace, hai process không thể bind cùng một địa chỉ/port theo cùng điều kiện socket. Mỗi instance cần port riêng cho HTTP, admin, JMX, metrics và debug. Trong các container có network namespace riêng, cùng port number có thể dùng bên trong từng namespace, nhưng host port mapping vẫn cần không xung đột.

Outbound connections cũng dùng ephemeral ports và trạng thái kernel. Nhiều JVM tạo quá nhiều kết nối ngắn hạn có thể gây port pressure, connection tracking pressure hoặc cạn connection pool ở downstream.

### 7.3 File descriptors

Mỗi process có giới hạn file descriptor riêng (`ulimit -n` trên Linux), còn host có giới hạn tổng. Một JVM mở socket, file log, JAR, selector, pipe và nhiều tài nguyên khác. Nhiều JVM cùng chạy có thể làm tổng số descriptor tăng cao.

Kiểm tra:

```bash
ulimit -n
ls /proc/<pid>/fd | wc -l
cat /proc/sys/fs/file-nr
```

Nếu gặp `Too many open files`, xác định process nào giữ descriptor, kiểm tra leak và giới hạn process/system trước khi tăng limit.

## 8. Startup burst và JIT warmup

### 8.1 Nhiều JVM khởi động cùng lúc

Khi nhiều JVM start đồng thời, mỗi process có thể cùng thực hiện:

- Nạp class và đọc JAR.
- Class initialization và dependency scanning.
- Tạo thread pool và runtime service threads.
- Khởi tạo GC structures và heap pages.
- JIT compile các method nóng sau warmup.
- Kết nối database, message broker và remote service.
- Chạy migration/cache warmup hoặc health checks.

Điều này tạo CPU, memory, disk và network burst. Nếu mọi instance cùng kết nối downstream ngay khi start, database hoặc service phụ thuộc có thể bị quá tải dù JVM vẫn khỏe.

### 8.2 JIT warmup riêng cho mỗi process

Mỗi JVM có profile và code cache riêng. Một JVM đã warm không làm JVM mới tự động có cùng compiled code/profile. Khi restart hoặc scale out nhiều instance, mỗi process phải warmup lại theo workload của nó.

Nếu traffic được phân phối đều ngay lập tức cho nhiều instance mới, latency có thể tăng trong giai đoạn warmup. Cân nhắc readiness gate, gradual traffic ramp và warmup có giới hạn.

### 8.3 Khởi động có kiểm soát

- Start instance theo đợt, tránh đồng loạt nếu host có CPU/disk hạn chế.
- Dùng jitter cho reconnect/retry để tránh thundering herd.
- Chỉ nhận traffic sau readiness check thực sự.
- Giới hạn cache warmup và connection initialization concurrency.
- Theo dõi CPU, memory, GC và downstream connection count trong startup.

## 9. Thiết kế placement và isolation

### 9.1 Nhiều JVM trong một container

Mô hình này có thể hữu ích khi process phụ trợ cần cùng vòng đời hoặc môi trường triển khai. Nhưng cần lưu ý:

- CPU/memory/pids limit thường áp dụng tổng cho tất cả process trong container.
- Một process OOM hoặc tiêu thụ CPU có thể ảnh hưởng các process còn lại.
- Container restart có thể kết thúc toàn bộ JVM cùng lúc.
- Logging, health checks, signal handling và child process management phức tạp hơn.
- Mỗi JVM có thể nhìn thấy cùng quota và tự sizing quá lớn.

Nếu buộc chạy nhiều JVM trong một container, cần một process supervisor hoặc init phù hợp để quản lý signal, exit code, restart và log; không dựa vào shell background process đơn giản như một hệ thống quản lý đầy đủ.

### 9.2 Một JVM mỗi container

Một JVM mỗi container thường giúp:

- Phân bổ CPU/memory limit rõ cho từng service/instance.
- Tách network namespace và port mapping.
- Theo dõi resource usage theo container.
- Restart/scale/rollout độc lập.
- Hạn chế một JVM làm cạn toàn bộ quota của process khác.

Nhưng container vẫn cùng host, nên node-level CPU/RAM/disk/network vẫn là tài nguyên chung. Nhiều container không thay thế capacity planning ở cấp node.

### 9.3 Khi nào dùng cgroup con?

Trong một container hoặc service manager, có thể phân chia process vào cgroup con để cấp quota riêng nếu môi trường triển khai hỗ trợ và quyền quản trị cho phép. Điều này giúp giới hạn từng JVM thay vì để mọi process cạnh tranh trong một cgroup chung.

Thiết kế cgroup phải tính parent limit: tổng quota/memory của cgroup con không thể vượt ngân sách parent. Việc tạo cgroup con là trách nhiệm của container runtime/orchestrator/system manager, không phải điều JVM tự làm.

## 10. Ví dụ lập ngân sách cho hai JVM

Giả sử một container có:

| Hạng mục | Ngân sách minh họa |
|---|---:|
| Memory limit | 12 GiB |
| Margin/cache/kernel/sidecar allowance | 2 GiB |
| JVM A process budget | 5 GiB |
| JVM B process budget | 5 GiB |

Mỗi process budget 5 GiB có thể được chia thành heap tối đa 3 GiB và khoảng 2 GiB cho non-heap/native trong mô hình đơn giản. Cần đo thực tế vì thành phần native có thể thay đổi theo thread count, direct buffer, JNI và collector.

Một cấu hình khởi điểm:

```bash
java -Xms1g -Xmx3g -XX:ActiveProcessorCount=2 \
  -Dserver.port=8081 -Dinstance.name=a \
  -Xlog:gc*:file=/logs/a/gc.log:time,uptime,level,tags \
  -jar service.jar

java -Xms1g -Xmx3g -XX:ActiveProcessorCount=2 \
  -Dserver.port=8082 -Dinstance.name=b \
  -Xlog:gc*:file=/logs/b/gc.log:time,uptime,level,tags \
  -jar service.jar
```

Giả sử cgroup CPU quota tương đương 4 CPU. Đặt `ActiveProcessorCount=2` cho mỗi JVM có thể giúp một số pool tự sizing nhỏ hơn, nhưng tổng CPU vẫn là 4 CPU quota chia sẻ. Hãy đo runnable thread, throttling và throughput; nếu mỗi JVM có workload CPU-bound, có thể cần quota riêng hoặc một JVM/container riêng.

Đây là ví dụ để minh họa cách chia ngân sách, không phải công thức cấu hình phổ quát.

## 11. Quan sát từng JVM và cgroup

### 11.1 Xác định đúng PID

```bash
pgrep -af java
jcmd -l
```

Luôn chạy diagnostic command với PID đúng. Trên host có nhiều JVM, không dùng nhầm PID có thể khiến bạn đọc GC log, thread dump hoặc heap info của instance khác.

### 11.2 Heap và JVM flags

```bash
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> VM.info
```

Các lệnh này cung cấp flags và snapshot heap/runtime. Thu thập riêng cho từng PID để so sánh heap usage, collector và cấu hình.

### 11.3 Thread và CPU

```bash
jcmd <pid> Thread.print -l
ps -p <pid> -o pid,nlwp,%cpu,%mem,rss,etime,args
top -H -p <pid>
```

Thread dump cho biết stack/state; `nlwp` cho biết số thread; `top -H` giúp xem CPU theo thread. Đối chiếu với cgroup `cpu.stat` để nhận biết throttling.

### 11.4 JFR riêng cho từng process

```bash
jcmd <pid> JFR.start name=instance-a settings=profile duration=60s filename=/logs/a/a.jfr
```

Lặp lại với PID và file khác cho instance B. JFR giúp so sánh CPU samples, allocation, GC, thread states và lock contention của từng JVM.

### 11.5 Native memory

Nếu NMT được bật lúc startup:

```bash
jcmd <pid> VM.native_memory summary
```

NMT hỗ trợ phân tích các nhóm native memory của HotSpot. Kết hợp nó với `/proc/<pid>/smaps_rollup`, RSS/PSS và cgroup memory metrics để hiểu toàn bộ process/container.

### 11.6 Bảng quan sát cấp process và cấp cgroup

| Phạm vi | Metric/công cụ | Câu hỏi |
|---|---|---|
| JVM process | `GC.heap_info`, GC log | Heap và collector của process này đang ra sao? |
| JVM process | `VM.flags`, `VM.info` | Process đang chạy với cấu hình/JDK nào? |
| JVM process | Thread dump, `nlwp`, JFR | Thread nào chạy/chờ và CPU được dùng ở đâu? |
| OS process | RSS/PSS, `/proc/<pid>` | Process chiếm resident/shared memory bao nhiêu? |
| Cgroup | `cpu.stat`, `cpu.max` | Tổng cgroup có bị CPU throttling không? |
| Cgroup | `memory.current`, `memory.events` | Tổng memory charge có gần limit hoặc OOM không? |
| Cgroup | `pids.current`, `pids.max` | Tổng process/thread có gần giới hạn task không? |

## 12. Quy trình điều tra cạnh tranh tài nguyên

1. Liệt kê tất cả JVM process, PID, JDK version và container/cgroup của chúng.
2. Ghi lại `-Xms`, `-Xmx`, percentage flags, `ActiveProcessorCount`, collector và thread-related flags của từng JVM.
3. Đo CPU theo process/thread và kiểm tra cgroup quota/throttling.
4. Đo heap used/committed, RSS/PSS, native memory và container memory charge.
5. Kiểm tra số thread, stack size, pids controller và lỗi tạo thread.
6. Kiểm tra disk I/O, log volume, heap dump/JFR activity và page cache pressure.
7. Kiểm tra listen ports, ephemeral port usage, file descriptors và downstream connection pools.
8. Đối chiếu thời điểm startup/restart/GC/JIT warmup của các process.
9. Thay đổi một yếu tố mỗi lần: heap budget, CPU quota, processor count, executor concurrency hoặc placement.
10. So sánh throughput, p95/p99 latency, GC pause, GC CPU, RSS và throttling sau thay đổi.

## 13. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Nhiều JVM cùng chậm | CPU oversubscription hoặc cgroup throttling. | `ps`, `top -H`, `cpu.stat`, JFR. |
| Container OOM dù từng heap chưa đầy | Tổng heap/native/RSS vượt memory limit. | `memory.current`, `memory.events`, RSS/PSS, NMT. |
| `unable to create native thread` | Pids limit, OS thread limit, native memory hoặc stack reservation. | `pids.current/max`, `ulimit -u`, `ulimit -s`, thread count. |
| Một JVM chiếm phần lớn CPU | GC/JIT/application hot loop hoặc executor quá lớn. | JFR, CPU profile, `top -H`. |
| JIT warmup chậm sau scale out | Mỗi process phải tự load class và compile code. | Startup timeline, compilation events, CPU/disk. |
| Bind exception khi khởi động | Hai process dùng cùng port trong cùng network namespace. | `ss -ltnp`, command line và port configuration. |
| Log/JFR bị ghi đè | Nhiều process dùng cùng output path. | Kiểm tra startup config và instance-specific paths. |
| Disk latency tăng khi restart | Nhiều process đồng thời đọc JAR/ghi log/dump. | `iostat`, disk metrics và startup schedule. |
| Downstream quá tải sau scale out | Mỗi JVM tạo pool/connection riêng, tổng vượt sức chịu tải. | DB pool, remote connection, rate và queue metrics. |

## 14. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Mỗi JVM có heap riêng nên không ảnh hưởng nhau. | Heap riêng nhưng CPU, RAM vật lý, disk, network và cgroup limits vẫn được chia sẻ. |
| `-Xmx` là giới hạn memory của process. | `-Xmx` chỉ giới hạn Java heap; native/non-heap có thể làm RSS cao hơn. |
| Hai JVM trong một container tự chia CPU quota cho nhau. | Cùng cgroup thường cùng chịu một quota tổng; JVM không tự chia quota per-process. |
| `MaxRAMPercentage=70` an toàn cho mọi JVM. | Mỗi JVM có thể tính percentage trên cùng container limit, khiến tổng heap oversubscribe. |
| `ActiveProcessorCount=2` dành riêng hai core. | Nó chỉ ảnh hưởng một số ergonomics; CPU scheduler/quota vẫn do OS quản lý. |
| CPU shares là hard CPU limit. | Shares/weight là trọng số tương đối; quota và cpuset có semantics khác. |
| RSS của các JVM cộng lại bằng chính xác memory container. | Shared pages có thể bị đếm trùng; cgroup charge/PSS trả lời câu hỏi khác. |
| Virtual thread không tiêu thụ tài nguyên. | Chúng vẫn cần heap/runtime memory, carrier, CPU khi chạy và tài nguyên downstream. |
| Container riêng nghĩa là không cạnh tranh host. | Container vẫn chia sẻ CPU, RAM, disk và network của node. |
| Khởi động đồng thời nhiều JVM chỉ tốn CPU trong vài giây. | Nó còn tạo disk/network burst, connection storm, JIT warmup và memory pressure. |

## 15. Nguyên tắc vận hành nhiều JVM

- Ghi nhận ngân sách CPU, heap, native memory, thread/PID và file descriptors cho từng process.
- Đặt heap maximum theo tổng ngân sách, không theo memory limit mà mỗi JVM nhìn thấy một cách độc lập.
- Xác định cgroup placement và CPU quota thực tế; tránh để nhiều JVM cùng sizing pool theo toàn bộ quota chung.
- Dùng `ActiveProcessorCount` và executor parallelism như tín hiệu sizing, không coi chúng là isolation.
- Tách port, log, JFR, heap dump, PID file và thư mục tạm theo instance.
- Có startup staggering, readiness gating và jitter để giảm thundering herd.
- Giới hạn database/remote connections và concurrency theo năng lực downstream.
- Theo dõi process metrics song song với cgroup/host metrics.
- Dùng một JVM mỗi container khi cần resource isolation, lifecycle và scaling độc lập; nếu chạy nhiều JVM cùng container, quản lý chúng bằng supervisor/init phù hợp.
- Kiểm tra lại ngân sách sau khi tăng số instance, đổi JDK, bật agent hoặc thay đổi GC/executor configuration.

## 16. Những điểm cần ghi nhớ

- Mỗi lệnh `java` thông thường tạo một process JVM với heap, GC, JIT và runtime state riêng.
- Các JVM cùng host/container vẫn chia sẻ CPU, RAM vật lý, disk, network, kernel tasks, page cache và giới hạn hệ điều hành.
- Nhiều JVM trong cùng cgroup thường cùng nhìn thấy CPU/memory quota tổng; từng JVM có thể tự sizing quá lớn nếu không chia ngân sách.
- CPU quota, CPU shares/weight và cpuset là các cơ chế khác nhau; `ActiveProcessorCount` không dành riêng core hoặc thay thế quota.
- `-Xmx` chỉ giới hạn Java heap; cần tính metaspace, code cache, thread stacks, direct buffers, GC metadata, JNI/native memory và safety margin.
- `MaxRAMPercentage` có thể gây oversubscription khi nhiều JVM cùng tính trên một container memory limit.
- Cgroup v2 cung cấp `cpu.max`, `cpu.stat`, `memory.current`, `memory.max`, `memory.events`, `pids.current` và `pids.max` để quan sát giới hạn tổng.
- Thread count và stack/native memory có thể làm cạn pids hoặc native resources trước khi heap đầy.
- Nhiều JVM khởi động cùng lúc tạo class loading, JIT warmup, GC initialization, disk I/O và downstream connection burst.
- Dùng PID-specific GC log/JFR/dump path và port riêng để tránh xung đột, đồng thời điều tra đúng process.
- Một JVM mỗi container giúp phân bổ resource rõ hơn, nhưng các container vẫn cạnh tranh tài nguyên host.
- Điều tra phải kết hợp process-level metrics, cgroup metrics, GC/JFR/thread data và application/downstream metrics.

Khi vận hành nhiều JVM trên cùng máy, hãy lập ngân sách ở cấp host/cgroup trước rồi chia cho từng process. Sau đó cấu hình heap, CPU ergonomics, executor, port và output path riêng cho mỗi JVM. Cuối cùng, đo cả process lẫn cgroup để phát hiện trường hợp một JVM nhìn thấy toàn bộ quota nhưng nhiều JVM đang cùng tiêu thụ quota đó. Cách tiếp cận này giúp tránh oversubscription và phân biệt rõ lỗi nội bộ một JVM với tranh chấp tài nguyên ở cấp máy hoặc container.
