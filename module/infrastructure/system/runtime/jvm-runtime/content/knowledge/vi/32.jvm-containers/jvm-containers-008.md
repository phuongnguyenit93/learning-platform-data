# Phân biệt memory limit, working set, RSS và số liệu JVM

Khi chạy Java trong container, một câu hỏi tưởng như đơn giản thường gây nhầm lẫn: vì sao heap chỉ dùng vài gigabyte nhưng container lại gần chạm memory limit? Hoặc vì sao Kubernetes báo working set thấp hơn memory usage, trong khi process RSS lại cao hơn số liệu JVM?

Các con số này đo những phạm vi khác nhau:

- **Memory limit** là giới hạn bộ nhớ mà cgroup/container được phép sử dụng. Đây là ranh giới có thể kích hoạt reclaim, throttling hoặc OOM kill.
- **Working set** là chỉ số ước lượng phần memory đang hoạt động. Trong Kubernetes/cAdvisor, nó thường được tính từ cgroup usage trừ inactive file cache. Trên Windows, thuật ngữ working set lại có nghĩa khác: các trang của process đang resident trong RAM.
- **RSS (Resident Set Size)** là lượng trang bộ nhớ hiện đang resident và được ánh xạ vào một process. RSS không tương đương tổng memory của cgroup và có thể tính trùng shared pages giữa nhiều process.
- **Số liệu JVM** như heap used, heap committed, Metaspace, direct buffer pool và Native Memory Tracking chỉ mô tả các vùng mà từng API/công cụ theo dõi. Không có một metric JVM đơn lẻ nào đại diện toàn bộ memory của container.

Muốn chẩn đoán chính xác, phải đặt các số liệu lên cùng một phạm vi và cùng thời điểm: cgroup accounting cho container, RSS/PSS cho process, JVM metrics cho heap và các vùng runtime, cùng với file cache, kernel memory và process khác nếu chúng cùng cgroup.

Bài học này giải thích định nghĩa và giới hạn của từng metric, cách đọc cgroup v1/v2, Kubernetes và Linux process metrics, cách lấy số liệu JVM bằng JMX/jcmd/NMT, cách lập memory budget và quy trình điều tra khi container gần chạm limit.

## 1. Bốn khái niệm không thể thay thế cho nhau

| Khái niệm | Phạm vi đo | Trả lời câu hỏi |
|---|---|---|
| Memory limit | Cgroup/container | Container được phép dùng tối đa bao nhiêu memory? |
| Working set | Một phép ước lượng theo nền tảng | Phần memory nào được xem là đang hoạt động hoặc khó reclaim? |
| RSS | Một process | Bao nhiêu trang của process đang resident trong RAM? |
| JVM memory metrics | Heap, memory pools hoặc các nhóm JVM được theo dõi | JVM đang dùng/commit bao nhiêu trong từng vùng? |

Ví dụ, JVM có heap used 2 GiB, heap committed 3 GiB, process RSS 4.5 GiB, cgroup working set 5 GiB và memory limit 6 GiB. Những con số này không mâu thuẫn: process còn có Metaspace, code cache, thread stacks, direct buffers, native libraries và mapped pages; cgroup còn có thể tính file cache, kernel memory và process khác.

### 1.1. Phạm vi quan trọng hơn tên metric

Một số liệu chỉ có ý nghĩa khi biết:
- Nó đo process hay toàn cgroup?
- Nó đo virtual address space hay resident physical pages?
- Nó gồm file cache hay không?
- Nó gồm shared memory hay không?
- Nó được lấy ở thời điểm nào?
- Nó là current, peak, limit hay maximum?
- Nó có thể double-count memory với metric khác không?

Không cộng RSS của mọi process để suy ra chính xác cgroup usage vì shared pages có thể được tính trong RSS của nhiều process. Không cộng JVM heap used với RSS vì heap resident pages đã nằm trong RSS. Không cộng working set với RSS vì hai số có thể mô tả phần lớn cùng một vùng memory.

## 2. Memory limit của container và cgroup

Container không có một vùng RAM vật lý riêng. Trên Linux, container runtime thường dùng cgroups để nhóm process và áp dụng resource controls. Memory limit là giới hạn accounting của cgroup, không phải giới hạn Java heap.

### 2.1. Cgroup v2: memory.max

Trong cgroup v2, file memory.max biểu thị hard limit của memory controller. Ví dụ:

~~~shell
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.peak
~~~

Ý nghĩa:
- memory.max: hard memory limit của cgroup; giá trị max nghĩa là không đặt hard limit tại cgroup đó.
- memory.current: memory hiện được tính cho cgroup.
- memory.peak: peak usage được ghi nhận nếu kernel hỗ trợ file này.

Nếu cgroup có nested hierarchy, đường dẫn thực tế có thể không phải root /sys/fs/cgroup. Cần xác định cgroup của process và đọc đúng directory.

### 2.2. Memory limit không đồng nghĩa allocation limit của Java heap

Giả sử container có memory.max là 6 GiB và JVM đặt Xmx là 4 GiB. JVM vẫn cần memory ngoài heap. Nếu tổng memory cgroup vượt 6 GiB, kernel có thể reclaim hoặc OOM kill process dù heap chưa chạm 4 GiB.

Ngược lại, JVM có thể ném Java heap space khi heap chạm Xmx dù cgroup còn nhiều memory. Đây là hai giới hạn khác nhau:
- Xmx: giới hạn heap của JVM.
- memory.max: giới hạn memory accounting của cgroup.

### 2.3. memory.high và memory.max

Cgroup v2 còn có memory.high:
- memory.high là ngưỡng pressure/throttling. Khi vượt, kernel cố reclaim và có thể làm allocation chậm đáng kể.
- memory.max là hard limit. Khi vượt và reclaim không đủ, cgroup có thể đi vào OOM condition.

Chạm memory.high có thể làm latency tăng trước khi container bị OOM kill. Vì vậy, memory.current thấp hơn memory.max không bảo đảm ứng dụng đang khỏe nếu cgroup liên tục bị reclaim hoặc throttling.

Kiểm tra:

~~~shell
cat /sys/fs/cgroup/memory.high
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
~~~

Giá trị max có nghĩa không đặt ngưỡng tương ứng tại cgroup đó.

### 2.5. Cgroup v1

Trên hệ thống cũ dùng cgroup v1, memory controller có tên file khác:

~~~shell
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.stat
cat /sys/fs/cgroup/memory/memory.failcnt
cat /sys/fs/cgroup/memory/memory.oom_control
~~~

Đường dẫn phụ thuộc mount layout và container runtime. memory.usage_in_bytes là usage được memory controller tính; memory.limit_in_bytes là giới hạn; memory.failcnt đếm số lần charge chạm giới hạn. Các file này không có semantics hoàn toàn giống cgroup v2. Xác định cgroup version và đọc tài liệu kernel tương ứng trước khi so sánh hoặc viết dashboard.

### 2.4. memory.stat và các thành phần accounting

Cgroup v2 memory.stat cung cấp breakdown theo nhiều trường. Một số field thường gặp:
- anon: anonymous memory, thường gồm heap và nhiều native allocations.
- file: page cache và file-backed memory.
- kernel: kernel memory được tính theo accounting của phiên bản.
- slab: một số allocations của kernel slab.
- sock: memory cho network sockets nếu được accounting.
- inactive_file / active_file: các nhóm file-backed pages theo trạng thái hoạt động.
- inactive_anon / active_anon: các nhóm anonymous pages.

Danh sách field phụ thuộc kernel. Không giả định mọi kernel có cùng tập field hoặc semantics chi tiết giống hệt.

~~~shell
cat /sys/fs/cgroup/memory.stat
~~~

Memory.stat giúp giải thích vì sao cgroup usage lớn hơn process RSS. Ví dụ, file cache hoặc kernel memory có thể chiếm một phần đáng kể. Đọc field cùng memory.current và kernel documentation của phiên bản đang chạy.

## 3. Working set: cùng tên nhưng khác cách định nghĩa

Working set là thuật ngữ dễ gây hiểu nhầm vì nhiều nền tảng dùng nó theo nghĩa khác nhau.

### 3.1. Kubernetes/cAdvisor working set

Trong metrics của Kubernetes, working set của container thường được tính theo cách gần với:

~~~text
working set = cgroup memory usage - inactive file cache
~~~

Đây là một phép ước lượng. Inactive file cache được xem là phần có thể reclaim tương đối dễ hơn, nên bị trừ khỏi usage để tạo chỉ số working set.

Tuy nhiên:
- Working set không phải phép đo chính xác lượng memory không thể reclaim.
- File cache có thể trở nên active hoặc cần thiết trở lại.
- Cách tính và field có thể thay đổi theo kubelet, cAdvisor, runtime và phiên bản.
- Working set không nhất thiết bằng RSS của process Java.
- Working set không phải Java heap used.

Khi dùng kubectl top, thường đang xem memory working set theo metrics pipeline của cluster. Hãy kiểm tra metrics source nếu cần đối chiếu chính xác với cgroup files.

### 3.2. Windows process working set

Trên Windows, process working set thường là các trang memory của process hiện đang resident trong physical RAM. Nó không có cùng công thức cgroup/cAdvisor working set.

Do đó, không so sánh trực tiếp:
- Windows process Working Set.
- Kubernetes container working_set_bytes.
- Linux process RSS.

Tên giống nhau nhưng phạm vi và cách tính khác nhau.

### 3.3. Working set không phải memory limit

Working set là usage estimate; memory limit là configured boundary. Working set thấp hơn limit có thể cho thấy headroom, nhưng cần xem memory.current, memory.events, memory.high, peak usage và xu hướng pressure.

Một container có working set 4 GiB và limit 6 GiB vẫn có thể có memory.current cao hơn đáng kể do inactive file cache. Kernel có thể reclaim cache, nhưng reclaim có chi phí và có thể ảnh hưởng I/O latency.

## 4. RSS, VSZ và PSS của process

### 4.1. RSS

RSS là tổng số trang resident được ánh xạ vào address space của process. Trên Linux, có thể xem qua:

~~~shell
grep -E 'VmRSS|VmHWM|VmSize|VmPeak' /proc/<pid>/status
~~~

Các trường thường gặp:
- VmRSS: resident set hiện tại.
- VmHWM: peak resident set.
- VmSize: virtual memory size.
- VmPeak: peak virtual memory size.

RSS thường được hiển thị theo KiB trong proc status. Nó có thể bao gồm anonymous pages, file-backed mappings và shared pages đang resident.

RSS không cho biết process sở hữu độc quyền toàn bộ những trang đó. Shared library pages hoặc shared mappings có thể xuất hiện trong RSS của nhiều process.

### 4.2. VSZ / VmSize

Virtual size là tổng vùng địa chỉ ảo được process map hoặc reserve. Nó có thể lớn hơn nhiều so với memory đang resident.

Ví dụ:
- JVM reserve một vùng heap address space lớn.
- Metaspace reserve address space.
- Memory-mapped files được map nhưng chưa chạm tới mọi page.
- Thread stacks hoặc code cache có vùng reserve lớn hơn phần đã resident.

Vì vậy, VmSize cao không tự động có nghĩa process đang dùng nhiều physical RAM.

### 4.3. PSS

Proportional Set Size phân bổ shared pages theo tỷ lệ giữa các process đang dùng chúng. PSS thường hữu ích hơn RSS khi muốn ước lượng phần resident memory thuộc về process.

Có thể đọc:

~~~shell
cat /proc/<pid>/smaps_rollup
~~~

Một số trường quan trọng:
- Rss: resident pages.
- Pss: resident pages được chia tỷ lệ.
- Shared_Clean / Shared_Dirty.
- Private_Clean / Private_Dirty.
- Swap nếu kernel cung cấp.

PSS vẫn là phép đo theo mapping và accounting của kernel; nó không thay thế cgroup usage. Cgroup có thể tính page cache hoặc kernel memory không gắn trực tiếp với một process theo cách RSS/PSS thể hiện.

### 4.4. Vì sao tổng RSS có thể lớn hơn cgroup usage?

Nếu hai process map cùng một shared library page, mỗi process có thể tính page đó trong RSS của mình. Cgroup chỉ tính physical page theo accounting của cgroup, không nhân đôi theo số process.

Vì vậy, tổng RSS của các process có thể vượt cgroup memory.current. PSS phân bổ shared pages để giảm double-counting, nhưng vẫn cần đối chiếu với cgroup.

## 5. Số liệu heap và non-heap của JVM

JVM cung cấp nhiều metric qua JMX và Management APIs. Chúng hữu ích nhưng không phải bản kê đầy đủ process memory.

### 5.1. Heap used, committed và max

MemoryMXBean cung cấp MemoryUsage cho heap:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

MemoryUsage heap =
    ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

System.out.println("used=" + heap.getUsed());
System.out.println("committed=" + heap.getCommitted());
System.out.println("max=" + heap.getMax());
~~~

Ý nghĩa:
- used: lượng heap đang được sử dụng theo accounting của JVM.
- committed: lượng heap JVM đã commit và sẵn sàng sử dụng.
- max: giới hạn heap tối đa mà JVM có thể sử dụng theo cấu hình/runtime; có thể là -1 nếu không xác định.

Committed thường lớn hơn hoặc bằng used và nhỏ hơn hoặc bằng max khi max xác định. Heap committed không đồng nghĩa toàn bộ trang đã resident trong RSS.

### 5.2. Heap used không phải live set chính xác

Heap used là lượng memory đang được sử dụng tại thời điểm đo, bao gồm object có thể trở thành unreachable nhưng chưa được GC thu hồi. Sau GC, used thường giảm nhưng không nhất thiết bằng live set chính xác do thời điểm và collector behavior.

Muốn đánh giá live set, cần xem occupancy sau các pha GC phù hợp, GC logs hoặc heap dump. Không so sánh heap used tại hai thời điểm khác nhau mà bỏ qua việc một thời điểm nằm trước GC, thời điểm kia nằm sau GC.

### 5.3. Non-heap memory

MemoryMXBean cũng cung cấp non-heap usage. Nó có thể bao gồm các memory pools như:
- Metaspace.
- Compressed class space.
- Code cache.
- Một số vùng runtime khác theo JVM implementation.

Non-heap không có nghĩa là toàn bộ native memory. Direct buffers, thread stacks, JNI allocations và native libraries không nhất thiết xuất hiện trong non-heap usage.

### 5.4. MemoryPoolMXBean

MemoryPoolMXBean cho phép xem từng memory pool:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;

for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    var usage = pool.getUsage();
    System.out.println(
        pool.getName() + " used=" +
        (usage == null ? -1 : usage.getUsed()) +
        " committed=" +
        (usage == null ? -1 : usage.getCommitted())
    );
}
~~~

Tên pool thay đổi theo collector và JDK. Không hard-code tên như G1 Old Gen hoặc ZHeap nếu ứng dụng chạy nhiều collector.

## 6. Direct buffers và mapped buffers

NIO direct buffers thường cấp phát memory ngoài Java heap. Chúng được theo dõi một phần qua BufferPoolMXBean.

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.println(
        pool.getName() +
        " count=" + pool.getCount() +
        " capacity=" + pool.getTotalCapacity() +
        " used=" + pool.getMemoryUsed()
    );
}
~~~

Các pool thường có tên direct và mapped:
- count: số buffer được tính trong pool.
- totalCapacity: tổng capacity của buffers.
- memoryUsed: memory mà pool báo đang dùng.

Không đồng nhất totalCapacity với memoryUsed. Một số alignment hoặc allocation overhead có thể khiến chúng khác nhau.

BufferPoolMXBean không đại diện mọi native allocation. FFM Arena, JNI malloc, native library allocator hoặc một số memory mapping khác không nhất thiết được tính vào direct buffer pool.

### 6.1. MaxDirectMemorySize

Cờ MaxDirectMemorySize giới hạn direct buffer memory theo cơ chế của JDK/HotSpot. Nó không phải hard limit cho tất cả native memory.

Một ứng dụng có thể:
- Heap còn nhiều chỗ.
- Direct buffer pool chạm MaxDirectMemorySize và ném OOME.
- Hoặc ngược lại, direct pool còn thấp nhưng JNI/native library làm RSS tăng.

Hãy đối chiếu BufferPoolMXBean với NMT, RSS và cgroup metrics.

## 7. Native Memory Tracking

Native Memory Tracking (NMT) là công cụ HotSpot để theo dõi một số nhóm native memory do JVM quản lý. NMT phải được bật khi JVM khởi động.

### 7.1. Bật NMT

Mức summary:

~~~shell
java -XX:NativeMemoryTracking=summary -jar service.jar
~~~

Mức detail cung cấp thêm thông tin allocation/call-site tùy runtime nhưng có overhead cao hơn:

~~~shell
java -XX:NativeMemoryTracking=detail -jar service.jar
~~~

Không thể bật NMT đầy đủ hồi tố sau khi JVM đã chạy. Chọn mức theo nhu cầu điều tra và đo overhead trong môi trường phù hợp.

### 7.2. Đọc NMT summary

~~~shell
jcmd <pid> VM.native_memory summary scale=MB
~~~

Một số category thường gặp:
- Java Heap.
- Class.
- Thread.
- Code.
- GC.
- Compiler.
- Internal.
- Symbol.
- Arena Chunk.
- Module và các nhóm khác tùy JDK.

NMT thường hiển thị reserved và committed. Đây là accounting của HotSpot, không phải RSS thực tế.

### 7.3. Baseline và diff

Đặt baseline:

~~~shell
jcmd <pid> VM.native_memory baseline
~~~

Sau khi workload chạy hoặc sau deploy:

~~~shell
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Diff giúp xác định category nào tăng theo thời gian. Ví dụ:
- Thread committed tăng cùng số platform threads.
- Class tăng cùng dynamic class loading.
- Code tăng khi JIT compile nhiều method.
- Java Heap committed tăng do heap expansion.

### 7.4. Giới hạn của NMT

NMT không theo dõi đầy đủ mọi allocation từ:
- Native library bên thứ ba.
- JNI code tự gọi malloc/new.
- Một số allocator hoặc driver bên ngoài HotSpot.
- Memory do kernel hoặc filesystem cache tính cho cgroup.

Do đó, NMT thấp không chứng minh process không có native memory growth. Nếu RSS tăng nhưng NMT không giải thích được, xem smaps_rollup, mappings, native library instrumentation và cgroup memory.stat.

## 8. Memory budget của Java trong container

Một container Java thường sử dụng nhiều vùng memory:

~~~text
Container memory limit
|
+-- Java heap
+-- Metaspace / compressed class space
+-- JIT code cache
+-- Direct and mapped buffers
+-- Platform thread stacks
+-- GC and JVM native structures
+-- JNI / FFM / native libraries
+-- Memory-mapped files and file cache
+-- Kernel/socket memory
+-- Sidecars or other processes in the same cgroup
+-- Headroom for bursts and runtime overhead
~~~

Không cộng cơ học tất cả metrics vì chúng có thể overlap. Mục tiêu là lập ngân sách cho các nhóm memory theo accounting thực tế của cgroup và process.

### 8.1. Xmx không nên bằng container limit

Ví dụ minh họa: container limit là 6 GiB. Nếu đặt Xmx=6g, heap có thể tiêu thụ gần hết ngân sách khi workload tăng, chưa tính Metaspace, code cache, direct buffers, thread stacks, native libraries và kernel/file cache.

Một cách tiếp cận an toàn hơn:
1. Đo peak RSS và cgroup usage của workload đại diện.
2. Đo heap committed/used và post-GC live set.
3. Đo Metaspace, code cache, direct/mapped buffers.
4. Đo thread count và stack memory.
5. Đo NMT categories.
6. Xác định phần memory ngoài JVM không được NMT giải thích.
7. Dành headroom cho burst, GC, deployment overlap và file cache.
8. Chọn Xmx trong ngân sách còn lại rồi benchmark.

Không có một tỷ lệ Xmx/container cố định phù hợp cho mọi ứng dụng. Tỷ lệ phụ thuộc workload, collector, thread count, direct I/O, framework và native libraries.

### 8.2. Committed heap không đồng nghĩa RSS heap

JVM có thể reserve và commit vùng heap lớn hơn số trang đã chạm tới. RSS tăng khi các trang được fault vào RAM. Vì vậy:
- Heap max là giới hạn.
- Heap committed là vùng JVM đã commit.
- Heap used là lượng object đang được tính là sử dụng.
- RSS là resident pages của toàn process.

Đừng kỳ vọng heap committed tăng 1 GiB thì RSS luôn tăng đúng 1 GiB ngay tại cùng thời điểm. Page touching, zeroing, OS accounting và collector behavior ảnh hưởng kết quả.

### 8.3. Container awareness và heap ergonomics

Các JDK hiện đại có hỗ trợ nhận biết container limits để chọn heap sizing ergonomics. Trên HotSpot, MaxRAMPercentage và InitialRAMPercentage có thể ảnh hưởng heap sizing.

Tuy nhiên, ergonomics không tự đảm bảo tổng process memory luôn dưới cgroup limit. JVM không thể biết chính xác mọi native allocation của thư viện bên ngoài hoặc mọi sidecar cùng cgroup.

Kiểm tra runtime:

~~~shell
java -XshowSettings:system -version
jcmd <pid> VM.flags -all
java -Xlog:os+container=info -version
~~~

Cú pháp và output phụ thuộc JDK. Xác minh container support, memory limit mà JVM nhìn thấy và các flags override trong đúng runtime build.

## 9. Đọc Kubernetes memory metrics

### 9.1. kubectl top

Lệnh:

~~~shell
kubectl top pod <pod> -n <namespace>
kubectl top pod <pod> -n <namespace> --containers
~~~

thường hiển thị CPU và memory working set qua Metrics API. Đây là số liệu tiện để theo dõi nhanh, không thay thế cgroup files hoặc process-level diagnostics.

Nếu pod có nhiều container, dùng --containers để phân biệt application container với sidecars.

### 9.2. requests và limits

Trong Kubernetes:
- memory request phục vụ scheduling và QoS/resource decisions.
- memory limit thường được runtime áp dụng bằng cgroup.
- Working set từ metrics pipeline không phải limit.
- Container có thể bị OOMKilled khi memory accounting vượt limit dù heap used thấp.

Xem cấu hình thực tế:

~~~shell
kubectl describe pod <pod> -n <namespace>
kubectl get pod <pod> -n <namespace> -o yaml
~~~

Kiểm tra container resource requests/limits và trạng thái termination. Manifest khai báo không phải lúc nào cũng là toàn bộ cấu hình sau admission policy hoặc mutation; xem pod đã được tạo.

### 9.3. Metrics Server, kubelet và cAdvisor

kubectl top đọc từ Metrics API, thường được cung cấp bởi Metrics Server. Nguồn dữ liệu node/container có thể đi qua kubelet và cAdvisor hoặc runtime metrics.

Khác biệt phiên bản có thể ảnh hưởng:
- Công thức working set.
- Tần suất scrape.
- Độ trễ dữ liệu.
- Cách xử lý inactive file cache.
- Cách hiển thị container/pod aggregates.

Khi điều tra OOM sát limit, lấy cgroup metrics trực tiếp hoặc telemetry chi tiết từ node thay vì chỉ dựa vào một điểm kubectl top.

## 10. Docker và container runtime metrics

Docker stats cung cấp snapshot resource:

~~~shell
docker stats <container>
~~~

Output memory có thể trình bày usage và limit, nhưng cách hiển thị cache và công thức phụ thuộc Docker version, platform và cgroup mode.

Dùng inspect để xem giới hạn đã cấu hình:

~~~shell
docker inspect <container>
~~~

Xem State, HostConfig memory settings và runtime state. Đối chiếu với cgroup files bên trong container hoặc trên host nếu cần độ chính xác.

Không giả định Docker stats, kubectl top và memory.current phải bằng nhau. Chúng có thể khác do:
- Working-set calculation.
- Cache subtraction.
- Sampling interval.
- Container/pod aggregation.
- Shared pages và process scope.
- Runtime/cgroup version.

## 11. Linux process và cgroup: lấy các số liệu cạnh nhau

Một bộ snapshot điều tra nên thu các nhóm sau gần như cùng thời điểm.

### 11.1. Process metrics

~~~shell
grep -E 'VmRSS|VmHWM|VmSize|VmPeak|Threads' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
~~~

Đọc:
- RSS hiện tại và peak.
- Virtual size.
- PSS và private/shared pages.
- Thread count.

### 11.2. Cgroup v2 metrics

~~~shell
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
~~~

Nếu process ở nested cgroup, xác định path từ /proc/<pid>/cgroup và mount information. Đừng đọc root cgroup khi process thực tế nằm ở child cgroup.

### 11.3. JVM metrics

~~~shell
jcmd <pid> VM.flags -all
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary scale=MB
~~~

NMT command chỉ hoạt động nếu NMT đã bật lúc startup. Có thể bổ sung JMX metrics cho:
- Heap used/committed/max.
- Non-heap memory.
- Memory pool.
- Direct/mapped buffer pools.
- Class loading.
- Thread counts.

### 11.4. So sánh snapshot

| Metric | Giá trị giả định | Phạm vi |
|---|---:|---|
| cgroup memory.current | 5.4 GiB | Toàn cgroup |
| cgroup memory.max | 6.0 GiB | Hard limit |
| Kubernetes working set | 4.9 GiB | Ước lượng active working set |
| Java heap used | 2.2 GiB | Heap objects đang được tính used |
| Java heap committed | 3.0 GiB | Heap đã commit |
| Process RSS | 4.6 GiB | Resident pages của JVM process |
| Process PSS | 4.1 GiB | RSS phân bổ theo shared pages |
| Direct buffer memoryUsed | 0.5 GiB | Direct buffer pool |
| NMT Thread committed | 0.3 GiB | Một nhóm native memory của HotSpot |

Các giá trị chỉ minh họa và không thể cộng thành tổng. Heap resident pages đã nằm trong RSS; direct buffer pages có thể nằm trong RSS; NMT category có thể overlap với process resident pages; cgroup còn có file cache/kernel memory.

## 12. Ví dụ: heap thấp nhưng container gần OOM

Giả sử:
- memory.max: 6 GiB.
- memory.current: 5.8 GiB.
- Kubernetes working set: 5.3 GiB.
- Java heap used: 2.0 GiB.
- Process RSS: 4.9 GiB.
- Direct buffer pool memoryUsed: 0.8 GiB.
- NMT Class/Thread/Code/GC và native categories tăng.
- memory.stat cho thấy file cache và kernel memory cũng có phần đáng kể.

Không thể kết luận JVM đang dùng 2 GiB chỉ vì heap used là 2 GiB. Phần ngoài heap và cgroup accounting đang chiếm phần còn lại.

Quy trình:
1. Lấy smaps_rollup để xem RSS/PSS/private/shared.
2. Đọc memory.stat để xem anon/file/kernel.
3. Đọc BufferPoolMXBean và direct buffer limit.
4. Đọc NMT diff để xem Thread, Class, Code, GC hoặc Internal tăng.
5. Kiểm tra thread count và stack size.
6. Kiểm tra native libraries, JNI/FFM và memory mappings.
7. Xác định process khác/sidecar có cùng cgroup không.
8. Điều chỉnh Xmx hoặc native allocation sau khi tìm được thành phần tăng.

### 12.1. Ví dụ: kubectl top thấp hơn memory.current

Nếu kubectl top báo 4.7 GiB nhưng memory.current là 5.5 GiB:
- Working set có thể đã trừ inactive file cache.
- Metrics Server có thể lấy sample ở thời điểm khác.
- Pod aggregate và cgroup path có thể khác.
- Runtime có thể tính cache khác.

Kiểm tra memory.stat, timestamp scrape và metrics source. Không coi chênh lệch tự động là lỗi JVM.

### 12.2. Ví dụ: RSS lớn hơn heap committed

Nếu RSS là 5 GiB nhưng heap committed là 3 GiB:
- RSS còn chứa resident Metaspace, code cache, stacks, direct buffers và native mappings.
- Shared library pages cũng có thể nằm trong RSS.
- Mapped files và native allocations có thể đóng góp.

Đây là điều bình thường với JVM. Dùng NMT, BufferPoolMXBean và smaps_rollup để phân rã.

## 13. Memory pressure, reclaim và OOM kill

Container có thể chịu memory pressure trước khi OOM kill:
- Kernel reclaim file cache.
- Cgroup vượt memory.high và bị throttling.
- Allocation latency tăng.
- Process bị chậm hoặc health check timeout.
- Nếu reclaim không đủ khi chạm memory.max, cgroup OOM condition có thể xuất hiện.

Cgroup v2 events:

~~~shell
cat /sys/fs/cgroup/memory.events
~~~

Theo dõi các counter:
- high: số lần vượt memory.high.
- max: số lần thử charge chạm memory.max.
- oom: số lần cgroup đi vào trạng thái OOM.
- oom_kill: số process bị OOM killer kết thúc.

Counter có thể là cumulative và hierarchical. Lấy baseline trước workload rồi so sánh diff. Chỉ nhìn giá trị tuyệt đối sau nhiều ngày có thể gây hiểu nhầm.

### 13.1. File cache có thể reclaim nhưng vẫn có chi phí

Một phần file cache được kernel reclaim khi cần memory. Tuy nhiên, reclaim có thể làm tăng disk I/O hoặc latency khi dữ liệu phải được đọc lại. Vì vậy, working set trừ inactive file không phải lúc nào cũng đại diện chính xác chi phí hiệu năng.

Một ứng dụng đọc JAR, classpath, memory-mapped data hoặc file lớn có thể ảnh hưởng file cache. Khi container gần limit, xem memory.stat và I/O metrics thay vì chỉ nhìn heap.

### 13.2. Shared memory và sidecar

Trong pod, các container thường có cgroup riêng và có thể có cấp pod-level accounting tùy runtime/metrics. Sidecar logging, proxy hoặc agent có thể tiêu thụ memory đáng kể.

Xem theo container và theo pod:
- Application container.
- Sidecar proxy.
- Logging/monitoring agent.
- Init container đã hoàn tất (thường không còn dùng memory sau khi exit).
- Process phụ trong cùng container.

Đừng quy mọi memory của pod cho JVM process.

## 14. Các lỗi diễn giải thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Memory limit chính là Xmx | Limit thuộc cgroup; Xmx chỉ giới hạn Java heap |
| Working set bằng RSS | Kubernetes working set thường trừ inactive file cache; RSS là resident pages của process |
| Windows working set bằng Kubernetes working set | Hai thuật ngữ có semantics khác nhau |
| RSS là memory riêng của process | RSS có thể tính shared pages trong nhiều process |
| Tổng RSS bằng cgroup memory.current | Shared pages, file cache, kernel memory và scope làm hai số khác nhau |
| VmSize cao nghĩa RAM đã dùng nhiều | VmSize là virtual address space, không phải resident memory |
| Heap used là toàn bộ JVM memory | Heap chỉ là một vùng; còn Metaspace, stacks, buffers và native |
| Non-heap bằng toàn bộ native memory | Non-heap MXBean không bao gồm mọi native allocation |
| NMT bằng RSS | NMT theo dõi HotSpot categories, không phải resident pages |
| BufferPoolMXBean theo dõi mọi native buffer | Nó theo dõi các NIO buffer pools được expose, không phải mọi FFM/JNI allocation |
| Heap committed phải bằng RSS của heap | Committed và resident là accounting khác nhau |
| kubectl top phải bằng memory.current | Metrics có thể dùng working-set formula và sampling khác nhau |
| memory.current cao luôn là Java leak | Có thể do cache, kernel, sidecar, mapped pages hoặc native library |
| Working set thấp hơn limit nghĩa không có pressure | memory.high, reclaim và peak có thể vẫn ảnh hưởng latency |
| Tăng Xmx sẽ dùng hết memory hiệu quả | Xmx lớn hơn có thể làm cgroup OOM do thiếu native headroom |

## 15. Quy trình chẩn đoán container memory

Khi container Java gần chạm memory limit:

1. **Xác nhận phạm vi:** container cgroup, pod, process hay toàn node.
2. **Xác định cgroup version/path:** đọc /proc/<pid>/cgroup và mount info.
3. **Lấy cgroup snapshot:** memory.current, memory.max/high/peak, memory.stat và memory.events.
4. **Lấy process snapshot:** VmRSS, VmHWM, VmSize, smaps_rollup và thread count.
5. **Lấy JVM snapshot:** heap used/committed/max, memory pools, BufferPoolMXBean và runtime flags.
6. **Lấy NMT:** summary và diff nếu đã bật từ startup.
7. **Đồng bộ thời gian:** lấy metrics gần cùng thời điểm và ghi timestamp/instance ID.
8. **Phân rã chênh lệch:** heap, direct buffers, Metaspace, stacks, code cache, native libraries, file cache, kernel và sidecars.
9. **Kiểm tra pressure:** memory.high, reclaim, max/oom/oom_kill counters và cgroup peak.
10. **Kiểm tra workload:** allocation rate, request concurrency, buffer sizes, thread count và mapped files.
11. **Tìm xu hướng:** baseline sau startup, peak trong traffic, sau GC và sau deploy.
12. **Đặt giả thuyết:** heap retention, direct-buffer leak, thread growth, class loader leak, native allocation hoặc cgroup cache.
13. **Thay đổi một yếu tố:** Xmx, pool size, concurrency, lifecycle hoặc container limit.
14. **Benchmark lại:** cùng workload, JDK, CPU quota và memory limit.
15. **Xác minh headroom:** peak memory vẫn dưới limit với khoảng an toàn trong burst và deploy.
16. **Lưu bằng chứng:** cgroup files, process metrics, JMX/NMT, GC/JFR và cấu hình runtime.

## 16. Thiết kế dashboard có thể đọc được

Dashboard nên tách các panel theo phạm vi thay vì đặt tất cả trên một trục rồi gọi chung là memory.

### 16.1. Container/cgroup panel

- memory.current.
- memory.max và memory.high.
- memory.peak.
- Working set từ metrics pipeline.
- memory.events: high, max, oom, oom_kill.
- memory.stat anon/file/kernel.

### 16.2. Process panel

- RSS và peak RSS.
- PSS.
- VmSize nếu cần chẩn đoán address space.
- Thread count.
- Process start time và restart count.

### 16.3. JVM panel

- Heap used/committed/max.
- Old/young pool usage theo collector.
- Metaspace và compressed class space.
- Code cache.
- Direct/mapped buffer pool.
- Class loading/unloading.
- Thread counts và GC metrics.
- NMT category diff nếu được thu thập.

### 16.4. Workload panel

- Request rate.
- In-flight requests.
- Queue depth/wait.
- Payload size.
- Connection pool usage.
- p95/p99 latency.
- Error/timeout/retry rate.

Dùng cùng time range và annotate deploy, traffic spike, batch, GC pause và container restart. Tránh đặt metric cgroup bytes và JVM heap bytes thành một stacked chart nếu chúng overlap.

## 17. Ghi nhớ

- Memory limit là ranh giới cgroup/container; Xmx chỉ giới hạn Java heap.
- Kubernetes working set thường là cgroup usage trừ inactive file cache, nhưng là phép ước lượng phụ thuộc metrics pipeline.
- Windows process working set có nghĩa khác với Kubernetes working set.
- RSS là resident pages của process; có thể tính shared pages và không bằng cgroup memory.
- PSS phân bổ shared pages theo tỷ lệ, hữu ích khi phân tích process memory.
- VmSize/VmPeak là virtual address space, không phải RAM resident.
- Heap used, committed và max là ba số liệu khác nhau; heap metrics không đại diện toàn JVM process.
- Non-heap MXBean không phải toàn bộ native memory.
- BufferPoolMXBean theo dõi direct/mapped NIO pools được expose, không phải mọi FFM/JNI allocation.
- NMT đo một số HotSpot native categories; không bao gồm đầy đủ native libraries hoặc kernel/file cache.
- Cgroup v2: memory.current, memory.max, memory.high, memory.peak, memory.stat và memory.events là nguồn dữ liệu quan trọng.
- memory.high có thể tạo reclaim/throttling trước khi OOM; memory.max là hard limit.
- kubectl top thường hiển thị working set, không phải một bản sao trực tiếp của memory.current.
- Docker stats, RSS, PSS, NMT và JVM metrics không thể cộng cơ học vì scope và overlap khác nhau.
- Lập memory budget cho heap, Metaspace, code cache, direct buffers, stacks, native libraries, file cache, kernel và sidecars.
- Điều tra theo cùng timestamp và đúng process/container instance; xác minh bằng workload đại diện và peak memory.

Khi số liệu không khớp, hãy hỏi mỗi metric đo phạm vi nào và tính những trang memory nào. Cgroup cho biết container đang tiến gần limit ra sao; working set giúp ước lượng memory đang hoạt động; RSS/PSS cho biết resident pages của process; JVM metrics phân rã các vùng heap và runtime được expose. Kết hợp chúng với memory.stat, NMT và workload metrics sẽ giúp tìm đúng nguồn memory growth và đặt Xmx/limit với headroom phù hợp.

## Tài liệu tham khảo

- Linux cgroup v2 memory controller: https://docs.kernel.org/admin-guide/cgroup-v2.html
- Linux proc process status: https://man7.org/linux/man-pages/man5/proc_pid_status.5.html
- Linux proc smaps: https://man7.org/linux/man-pages/man5/proc_pid_smaps.5.html
- Kubernetes resource metrics and kubectl top: https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/
- Kubernetes resource management for Pods and containers: https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/
- Java Management Extensions MemoryMXBean: https://docs.oracle.com/en/java/javase/24/docs/api/java.management/java/lang/management/MemoryMXBean.html
- BufferPoolMXBean: https://docs.oracle.com/en/java/javase/24/docs/api/java.management/java/lang/management/BufferPoolMXBean.html
- Native Memory Tracking: https://docs.oracle.com/en/java/javase/24/vm/native-memory-tracking.html
- jcmd command reference: https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html

