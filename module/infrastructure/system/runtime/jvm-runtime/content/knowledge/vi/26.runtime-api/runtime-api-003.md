# availableProcessors() và tài nguyên mà JVM quan sát được

Một ứng dụng Java thường dùng số processor mà JVM báo cáo để quyết định mức song song của worker pool, batch job hoặc thuật toán xử lý dữ liệu. API **Runtime.availableProcessors()** cung cấp số processor mà JVM hiện xem là khả dụng cho tiến trình. Trong môi trường container, con số này có thể khác số CPU của máy host vì JVM có thể nhận biết CPU affinity, cpuset và giới hạn CPU do cgroup áp đặt.

Con số processor khả dụng là đầu vào quan trọng cho runtime, nhưng không phải cam kết rằng ứng dụng luôn được sử dụng ngần ấy lõi CPU cùng lúc. CPU quota giới hạn thời gian CPU trong một chu kỳ; cpuset giới hạn tập CPU mà tiến trình được phép chạy; CPU contention và throttling còn ảnh hưởng thông lượng thực tế. Một JVM có thể báo cáo 4 processor nhưng ứng dụng vẫn bị throttling vì quota hoặc phải chia sẻ CPU với workload khác.

Bài học thuộc chương **API runtime** của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào cách JVM quan sát tài nguyên, cách container giới hạn CPU và memory, cách các API/flags phản ánh giới hạn đó và cách chẩn đoán khi số processor báo cáo không giống kỳ vọng.

## 1. Runtime.availableProcessors() trả lời điều gì?

### 1.1 API cơ bản

Trong Java:

~~~java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println("Available processors: " + processors);
~~~

Giá trị trả về là số processor mà JVM hiện xem là khả dụng cho ứng dụng. Nó thường được dùng để:

- Chọn parallelism cho worker pool.
- Ước lượng số tác vụ CPU-bound có thể chạy đồng thời.
- Thiết lập mức song song cho thuật toán.
- Hỗ trợ các thành phần runtime quyết định số GC worker hoặc compiler thread.
- Đặt mức parallelism mặc định của một số framework/concurrency utility.

Đây là số nguyên dương, nhưng ý nghĩa của nó là **processor khả dụng theo góc nhìn runtime**, không phải số socket, số core vật lý hay số hardware thread của host trong mọi môi trường.

### 1.2 Giá trị có thể thay đổi trong vòng đời JVM

Tài liệu API cho phép số processor khả dụng thay đổi trong suốt thời gian chạy của JVM. Vì vậy, nếu ứng dụng cần giá trị cập nhật, không nên mặc định rằng kết quả lấy một lần lúc startup sẽ luôn phản ánh cấu hình tài nguyên hiện tại.

Trong thực tế, mức độ JVM phản ánh thay đổi tài nguyên động phụ thuộc phiên bản JDK, nền tảng, cơ chế container detection và cách runtime cập nhật thông tin. Một số executor hoặc framework lấy parallelism lúc khởi tạo rồi giữ cố định; gọi API lại không tự động resize các pool đã tạo.

Ví dụ:

~~~java
Runtime runtime = Runtime.getRuntime();

int atStartup = runtime.availableProcessors();
// ... ứng dụng hoạt động ...
int current = runtime.availableProcessors();

System.out.printf("startup=%d, current=%d%n", atStartup, current);
~~~

Nếu hai giá trị khác nhau, cần xem pool và thành phần runtime nào có thể điều chỉnh theo. Nếu bằng nhau, điều đó không chứng minh host/container không thay đổi giới hạn; có thể JVM/runtime chưa cập nhật hoặc môi trường không hỗ trợ cập nhật động.

### 1.3 Không phải phép đo CPU utilization

availableProcessors() không cho biết:

- CPU đang bận bao nhiêu phần trăm.
- Có bao nhiêu core đang idle.
- Ứng dụng đang bị throttling bao lâu.
- Có bao nhiêu workload khác đang cạnh tranh CPU.
- Một tác vụ sẽ nhận được bao nhiêu CPU time trong giây tiếp theo.

Để đánh giá thông lượng, phải kết hợp CPU usage, cgroup throttling metrics, run queue, application throughput và latency.

## 2. Các lớp tài nguyên CPU cần phân biệt

### 2.1 CPU topology của host

Máy vật lý hoặc VM có thể có:

- Socket/package.
- Core vật lý.
- Hardware thread/logical processor.
- NUMA node.

Hệ điều hành lập lịch thread lên logical CPU. Số logical CPU nhìn thấy trên host thường là con số mà các lệnh như lscpu hoặc hệ thống monitor hiển thị.

Tuy nhiên, tiến trình Java có thể bị giới hạn chỉ chạy trên một tập con CPU hoặc bị giới hạn tổng thời gian CPU. Vì vậy, số logical CPU của host không nhất thiết là số processor khả dụng của JVM.

### 2.2 CPU affinity và cpuset

CPU affinity là tập CPU mà một process/thread được phép chạy. Trên Linux, cpuset cgroup có thể giới hạn workload vào một tập CPU cụ thể.

Ví dụ host có 32 logical CPU nhưng container chỉ được phép chạy trên CPU 8–11. Khi đó cpuset cho phép 4 logical CPU. Tiến trình không thể chạy trên các CPU khác dù host có nhiều CPU hơn.

### 2.3 CPU quota và period

CPU quota giới hạn tổng thời gian CPU mà một cgroup được dùng trong một khoảng thời gian.

Ví dụ cấu hình quota tương đương 1.5 CPU có nghĩa workload có thể tiêu thụ tổng cộng khoảng 1.5 CPU-second trong mỗi một giây period, tùy cách kernel phân phối và scheduler. Nó không có nghĩa tiến trình luôn được ghim vào đúng một CPU rưỡi; tiến trình có thể chạy đồng thời trên nhiều CPU trong một phần của period rồi bị throttling khi dùng hết quota.

Một container có thể được phép chạy trên 8 CPU theo cpuset nhưng quota chỉ tương đương 2 CPU. Hai giới hạn này trả lời hai câu hỏi khác nhau:

- Cpuset: tiến trình được phép chạy trên CPU nào?
- Quota: tổng thời gian CPU mà cgroup được dùng là bao nhiêu?

### 2.4 CPU shares/weight

CPU shares trên cgroup v1 hoặc CPU weight trên cgroup v2 biểu diễn trọng số tương đối khi các cgroup cạnh tranh CPU. Đây không phải giới hạn cứng về số processor. Khi host nhàn rỗi, một cgroup có weight thấp vẫn có thể sử dụng nhiều CPU hơn tỷ lệ tương đối; khi cạnh tranh, scheduler phân phối thời gian theo trọng số.

Không đồng nhất CPU shares/weight với quota. Cần kiểm tra đúng controller và cấu hình cgroup của môi trường triển khai.

## 3. JVM nhìn thấy container như thế nào?

### 3.1 Container-aware JVM

Trước khi JVM có nhận thức đầy đủ về container, một tiến trình chạy trong container có thể dựa vào tài nguyên host mà kernel báo cáo. Khi đó JVM có thể thấy nhiều CPU hoặc memory hơn mức container được cấp, dẫn tới chọn GC worker, thread pool hoặc heap ergonomics quá lớn.

HotSpot bổ sung container awareness để nhận diện một số giới hạn cgroup và dùng chúng trong ergonomics. Container support được bật mặc định trên các dòng JDK hiện đại có hỗ trợ; các bản cũ hoặc vendor-specific build có thể có hành vi khác.

Không nên suy ra chỉ từ số phiên bản major. Hãy xác nhận JDK vendor, update release, cgroup version, flags và log của chính tiến trình đang chạy.

### 3.2 Những giới hạn có thể được nhận diện

Tùy JDK và nền tảng, HotSpot có thể xét:

- CPU set/cpuset.
- CPU quota và period.
- Memory limit của cgroup.
- Một số thông tin container khác mà runtime hỗ trợ.

JVM không nhất thiết phản ánh mọi giới hạn hệ điều hành hoặc mọi chính sách của orchestrator. PID limits, I/O limits, network limits và các quota khác không được biểu diễn bằng availableProcessors().

### 3.3 UseContainerSupport

HotSpot có flag liên quan:

~~~bash
-XX:+UseContainerSupport
~~~

Trên các JDK hiện đại có hỗ trợ, container support thường được bật mặc định. Flag này có thể không tồn tại hoặc có semantics khác ở JDK/vendor cũ. Kiểm tra flags thực tế thay vì sao chép cấu hình từ một runtime khác.

Có thể xem flags:

~~~bash
java -XX:+PrintFlagsFinal -version
jcmd <pid> VM.flags
~~~

Không tắt container support chỉ để làm availableProcessors() giống số CPU host. Làm vậy có thể khiến JVM sizing theo tài nguyên mà container không thực sự được phép sử dụng.

## 4. Cgroup v1 và v2: đọc CPU limits

### 4.1 Cgroup v1

Trong cgroup v1, các file CPU thường gặp gồm:

| File | Ý nghĩa |
|---|---|
| cpu.cfs_quota_us | Quota CPU theo microsecond; giá trị âm thường biểu thị không giới hạn quota. |
| cpu.cfs_period_us | Độ dài period theo microsecond. |
| cpu.shares | Trọng số tương đối khi cạnh tranh CPU. |
| cpuset.cpus | Tập CPU được phép sử dụng theo cpuset. |

Một phép tính tham khảo:

\[
CPU_{\text{quota}} =
\frac{cpu.cfs\_quota\_us}{cpu.cfs\_period\_us}
\]

Ví dụ quota 150000 microsecond và period 100000 microsecond tương đương 1.5 CPU theo ngân sách thời gian. Đây là mức quota lý thuyết, không phải cam kết ứng dụng có 1.5 core liên tục.

### 4.2 Cgroup v2

Trong cgroup v2, các file thường gặp:

| File | Ý nghĩa |
|---|---|
| cpu.max | Hai giá trị quota và period; giá trị max biểu thị không giới hạn quota. |
| cpu.weight | Trọng số tương đối khi cạnh tranh CPU. |
| cpuset.cpus | CPU được phép theo cấu hình cpuset. |
| cpuset.cpus.effective | Tập CPU hiệu lực sau khi áp dụng giới hạn của hierarchy. |

Ví dụ cpu.max:

~~~text
150000 100000
~~~

Giá trị đầu là quota, giá trị thứ hai là period, cùng đơn vị microsecond. Tỷ lệ 1.5 tương đương ngân sách thời gian CPU khoảng 1.5 CPU trong mỗi period.

Nếu cpu.max là:

~~~text
max 100000
~~~

thì cgroup không có quota cứng tại cấp đó. Vẫn có thể có giới hạn cpuset hoặc quota ở cgroup cha.

### 4.3 Hierarchy và giới hạn cha

Container thường nằm trong một hierarchy cgroup. Giới hạn có hiệu lực có thể đến từ cgroup hiện tại hoặc một ancestor. Chỉ đọc một file trong thư mục container có thể bỏ sót quota/limit ở cấp cha.

Trong Kubernetes hoặc nền tảng điều phối khác, cấu hình pod/container có thể được chuyển thành cgroup settings theo runtime và phiên bản kernel. Khi điều tra, cần xác định cgroup path thực tế của tiến trình và xem các ancestor liên quan.

### 4.4 Cpuset và quota có thể đồng thời tồn tại

Giả sử:

- cpuset cho phép CPU 2–7, tức 6 logical CPU.
- cpu.max tương đương 2 CPU.

JVM có thể nhận biết tập CPU gồm 6 CPU nhưng ngân sách thời gian chỉ tương đương 2 CPU. Cách JVM chuyển các thông tin này thành active processor count phụ thuộc thuật toán và phiên bản HotSpot. Hãy xem giá trị runtime báo cáo và log container detection thay vì tự lấy một giá trị làm kết luận.

## 5. CPU limit ảnh hưởng tới thread pool và GC

### 5.1 availableProcessors là đầu vào của runtime

Nhiều thành phần dùng số processor để chọn mức song song:

- Garbage collector chọn số worker cho các pha song song/concurrent.
- JIT compiler có thể điều chỉnh compiler thread.
- ForkJoinPool.commonPool() mặc định chọn parallelism dựa trên số processor và các quy tắc riêng của pool.
- Framework có thể tạo worker pool dựa trên availableProcessors().
- Ứng dụng tự chọn concurrency cho CPU-bound tasks.

Nếu JVM thấy 32 processor trong khi container chỉ có quota 2 CPU, một số pool có thể tạo quá nhiều worker, gây context switching, cạnh tranh CPU và tăng memory footprint.

### 5.2 Quá nhiều worker không tạo thêm CPU capacity

Giả sử ứng dụng có quota tương đương 2 CPU nhưng tạo 32 worker CPU-bound. Tối đa chỉ có khoảng 2 CPU-second mỗi giây được cấp theo quota. 32 worker phải cạnh tranh cùng ngân sách đó.

Hệ quả có thể gồm:

- Context switching tăng.
- Run queue dài.
- CPU throttling.
- Throughput không tăng tương ứng với worker count.
- Tail latency tăng do tác vụ phải chờ CPU.
- Thread stack và per-thread memory tăng.

Tăng số thread chỉ giúp khi workload có phần lớn thời gian chờ I/O hoặc khi có tài nguyên song song thực sự chưa được khai thác. Với CPU-bound work, cần dựa trên CPU budget và benchmark.

### 5.3 Quá ít worker cũng gây lãng phí

Nếu ứng dụng chỉ tạo một worker dù có thể sử dụng 8 CPU, throughput CPU-bound có thể thấp. Vì vậy không nên đặt pool size cố định theo một môi trường rồi mang nguyên sang mọi deployment.

Hãy dùng cấu hình theo môi trường, đo CPU utilization, throttling, queue depth và latency. Có thể cần khác nhau giữa local development, bare metal, VM và container.

## 6. ActiveProcessorCount

### 6.1 Override số processor mà JVM sử dụng

HotSpot cung cấp:

~~~bash
-XX:ActiveProcessorCount=2
~~~

Flag này cho phép chỉ định số processor active mà JVM dùng cho các quyết định nội bộ liên quan tới processor count. Nó hữu ích khi:

- Container detection của JDK cũ không phản ánh đúng giới hạn.
- Môi trường chạy có quota/affinity đặc biệt.
- Muốn kiểm soát parallelism của GC/runtime.
- Cần kiểm thử hành vi với các mức processor count khác nhau.

Đây là override góc nhìn của JVM, không thay đổi CPU quota hoặc cpuset của kernel. Nếu đặt ActiveProcessorCount=8 trong container chỉ có quota 2 CPU, JVM có thể tạo cấu hình dựa trên 8 processor nhưng kernel vẫn giới hạn thời gian CPU.

### 6.2 Dùng override có kiểm soát

Ví dụ:

~~~bash
java -XX:ActiveProcessorCount=2 -jar service.jar
~~~

Trước khi đặt:

1. Đo quota, cpuset và throttling thực tế.
2. Xem availableProcessors() trong tiến trình.
3. Xác định pool/GC nào dùng processor count.
4. Chọn giá trị phù hợp với CPU budget và workload.
5. Benchmark throughput, p95/p99 latency, CPU usage và thread count.
6. Ghi rõ lý do override trong deployment config.

Không dùng override để che giấu việc cấu hình container sai. Nếu orchestrator cấp quota 4 CPU nhưng JVM chỉ thấy 1, cần tìm nguyên nhân detection trước khi ép giá trị lên 4.

## 7. Những tài nguyên khác JVM có thể quan sát

availableProcessors() chỉ trả lời về CPU. JVM có thể quan sát hoặc sử dụng thêm một số giới hạn và thông tin hệ thống khác.

### 7.1 Memory limit

Container memory limit ảnh hưởng đến cách JVM chọn heap max theo ergonomics. Các flags thường gặp:

- -XX:MaxRAMPercentage
- -XX:InitialRAMPercentage
- -Xms
- -Xmx

Ví dụ:

~~~bash
java -XX:MaxRAMPercentage=65 -jar service.jar
~~~

Tỷ lệ này được áp dụng trên memory base mà JVM nhận diện theo runtime/flags. Nó không có nghĩa 65% toàn bộ container memory chắc chắn là heap usable sau khi tính mọi native memory. Metaspace, code cache, thread stacks, direct buffers, JNI allocations và OS overhead vẫn cần ngân sách.

### 7.2 PID/thread limits

Cgroup hoặc hệ điều hành có thể giới hạn số process/thread. Java platform thread thường tương ứng với OS thread; tạo quá nhiều thread có thể gặp lỗi tạo thread dù heap còn trống và availableProcessors() lớn.

Một số dấu hiệu:

~~~text
java.lang.OutOfMemoryError: unable to create native thread
pthread_create failed
Resource temporarily unavailable
~~~

Nguyên nhân có thể là PID limit, ulimit, thiếu native memory cho stack, giới hạn kernel hoặc số thread đã quá cao. availableProcessors() không báo số thread tối đa được phép tạo.

### 7.3 I/O và network

JVM có thể quan sát trạng thái I/O qua API và hệ điều hành, nhưng availableProcessors() không thể biểu diễn:

- IOPS quota.
- Disk bandwidth limit.
- Network throughput/connection limit.
- File descriptor limit.
- Storage latency.

Một ứng dụng có thể có nhiều CPU nhưng bị giới hạn bởi database, disk hoặc network. Hãy phân loại bottleneck trước khi tăng parallelism.

### 7.4 NUMA và CPU topology

Trên máy nhiều NUMA node, latency truy cập memory có thể phụ thuộc node. availableProcessors() không mô tả đầy đủ topology, locality hoặc memory bandwidth. Với workload nhạy cảm NUMA, cần công cụ OS/JVM chuyên biệt và benchmark trên cấu hình tương ứng.

## 8. Xác minh góc nhìn của JVM

### 8.1 In availableProcessors() từ chính tiến trình

Một đoạn diagnostic đơn giản:

~~~java
public final class RuntimeSnapshot {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();
        System.out.println("availableProcessors="
                + runtime.availableProcessors());
        System.out.println("maxMemory=" + runtime.maxMemory());
        System.out.println("totalMemory=" + runtime.totalMemory());
        System.out.println("freeMemory=" + runtime.freeMemory());
        System.out.println("os.name=" + System.getProperty("os.name"));
        System.out.println("os.arch=" + System.getProperty("os.arch"));
        System.out.println("java.version=" + System.getProperty("java.version"));
        System.out.println("java.vm.name=" + System.getProperty("java.vm.name"));
    }
}
~~~

Runtime.maxMemory() là ước lượng heap tối đa mà JVM có thể cố gắng sử dụng; totalMemory() là heap hiện được cấp cho JVM theo cách runtime báo cáo; freeMemory() là phần còn trống trong heap đã cấp. Các giá trị này không phải số liệu tổng RAM hoặc native memory của tiến trình.

### 8.2 jcmd

Với tiến trình đang chạy:

~~~bash
jcmd <pid> VM.info
jcmd <pid> VM.flags
jcmd <pid> VM.system_properties
~~~

VM.info có thể hiển thị thông tin VM và container trên các bản HotSpot hỗ trợ. Nội dung cụ thể thay đổi theo JDK. VM.flags cho biết flags thực tế; system_properties cho biết property runtime.

### 8.3 Container logging

Trên HotSpot có hỗ trợ unified logging, có thể bật log container detection:

~~~bash
java -Xlog:os+container=trace -version
~~~

Tag và mức log phụ thuộc JDK. Dùng:

~~~bash
java -Xlog:help
~~~

để kiểm tra tag có sẵn. Trace có thể rất chi tiết; bật khi điều tra startup hoặc container detection rồi tắt khi không cần.

### 8.4 Xem flags và system settings

~~~bash
java -XX:+PrintFlagsFinal -version
java -XshowSettings:system -version
~~~

Khả năng hiển thị system/container settings phụ thuộc JDK. So sánh output với:

- Cấu hình resource của orchestrator.
- Cgroup files thực tế.
- availableProcessors() bên trong tiến trình.
- CPU throttling metrics.

## 9. Kiểm tra cgroup và CPU throttling trên Linux

### 9.1 Cgroup v2

Trong môi trường Linux dùng cgroup v2, kiểm tra các file phù hợp trong cgroup của tiến trình:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.weight
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/cpu.stat
~~~

Đường dẫn trên là ví dụ ở root cgroup. Trong container thực tế, process có thể nằm trong subdirectory; cần tìm cgroup path từ /proc/self/cgroup và mount information trong /proc/self/mountinfo.

cpu.stat thường có các bộ đếm như usage_usec, nr_periods, nr_throttled và throttled_usec trên các kernel hỗ trợ. So sánh delta theo thời gian để xem cgroup có bị throttling hay không.

### 9.2 Cgroup v1

Các file có thể nằm dưới các mount point controller:

~~~bash
cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us
cat /sys/fs/cgroup/cpu/cpu.cfs_period_us
cat /sys/fs/cgroup/cpu/cpu.shares
cat /sys/fs/cgroup/cpuset/cpuset.cpus
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/pids/pids.max
~~~

Tên và đường dẫn thực tế tùy mount layout, systemd slice và container runtime. Không giả định mọi máy đều mount controller tại đúng các path ví dụ trên.

### 9.3 Đọc throttling

Nếu nr_throttled và throttled_usec tăng nhanh trong lúc tải cao, workload có thể đang dùng hết quota CPU. availableProcessors() vẫn có thể là một số dương hợp lý, nhưng ứng dụng không được cấp CPU liên tục.

Ví dụ chẩn đoán:

1. availableProcessors() báo 4.
2. CPU quota tương đương 2 CPU.
3. CPU usage chạm quota trong nhiều period.
4. nr_throttled tăng.
5. p99 latency tăng dù số worker không đổi.

Kết luận hợp lý là workload bị quota throttling hoặc cạnh tranh CPU; không nên kết luận JVM đã báo sai chỉ từ số 4. Cần xem JDK dùng cpuset/quota nào để tính active processor count và liệu pool parallelism có phù hợp ngân sách 2 CPU hay không.

## 10. Ví dụ: JVM báo nhiều CPU hơn quota

Một ứng dụng chạy trong container:

- Host có 16 logical CPU.
- Container cpuset cho phép CPU 0–7.
- Cgroup quota tương đương 2 CPU.
- Một runtime cũ hoặc không nhận diện quota có thể báo availableProcessors() bằng 8 dựa trên cpuset.

Điều này có thể xảy ra khi container support không có, bị tắt hoặc không nhận diện được quota trong runtime đang dùng. Một HotSpot hiện đại nhận diện cả hai controller có thể tính active processor count khác, thường xét quota cùng cpuset theo thuật toán của phiên bản đó. Dù giá trị API là 8 hay 2, quota vẫn giới hạn tổng CPU time; các worker có thể chạy trên nhiều CPU trong một phần của period rồi bị throttling.

Quy trình xử lý:

1. Xác minh JDK vendor/version và container support.
2. Đọc cpu.max hoặc quota/period v1, cpuset effective và ancestor limits.
3. Bật container trace logging để biết JVM nhận diện các controller nào.
4. Đo throttling và CPU usage trong workload thực tế.
5. Kiểm tra ForkJoinPool, GC worker và executor sizes.
6. Nếu cần, thử ActiveProcessorCount=2 trong benchmark có kiểm soát.
7. So sánh throughput, latency, CPU throttling và số thread.

Mục tiêu là chọn cấu hình phù hợp với CPU budget và workload, không nhất thiết làm số API trả về giống một con số đơn lẻ được lấy từ host.

## 11. ForkJoinPool và parallelism mặc định

### 11.1 Common pool

ForkJoinPool.commonPool() là pool dùng chung bởi nhiều API, trong đó có một số hoạt động CompletableFuture async không chỉ định executor. Parallelism mặc định thường dựa trên số processor khả dụng nhưng có quy tắc riêng và có thể bị override bằng system property:

~~~bash
-Djava.util.concurrent.ForkJoinPool.common.parallelism=4
~~~

Không giả định common pool size luôn bằng availableProcessors(). Kiểm tra runtime:

~~~java
ForkJoinPool pool = ForkJoinPool.commonPool();
System.out.println("processors="
        + Runtime.getRuntime().availableProcessors());
System.out.println("commonPoolParallelism="
        + pool.getParallelism());
~~~

### 11.2 Blocking trong ForkJoinPool

ForkJoinPool được thiết kế chủ yếu cho task có thể chia nhỏ và work-stealing. Nếu worker block lâu trên I/O hoặc lock, parallelism hiệu dụng giảm. ManagedBlocker có thể giúp pool nhận biết một số blocking operation, nhưng không phải mọi blocking API đều tự động được bù worker.

Với I/O-bound tasks, cân nhắc virtual threads hoặc executor riêng phù hợp. Đừng tăng common pool parallelism chỉ để bù một thiết kế có blocking kéo dài mà chưa đo tác động.

### 11.3 Executor riêng

Ứng dụng có thể tạo executor riêng với parallelism được cấu hình theo workload:

~~~java
int cpuBudget = Runtime.getRuntime().availableProcessors();
int workers = Math.max(1, cpuBudget);

ExecutorService cpuPool = Executors.newFixedThreadPool(workers);
~~~

Ví dụ này chỉ là baseline đơn giản. Cần cân nhắc quota, CPU contention, task duration, blocking, latency target và pool khác đang chạy trong cùng container. Nếu nhiều pool mỗi pool lấy availableProcessors() làm size, tổng số worker có thể vượt xa CPU budget.

## 12. availableProcessors và virtual threads

Virtual threads không tương đương một platform thread cho mỗi tác vụ. Scheduler dùng một số carrier platform threads để thực thi nhiều virtual threads.

Số carrier parallelism mặc định của virtual-thread scheduler có liên hệ với processor availability và các JVM settings, nhưng số virtual thread được tạo có thể lớn hơn rất nhiều. Điều đó không làm tăng CPU capacity.

Phân biệt:

- **Virtual thread count:** số tác vụ/thread logic đang tồn tại.
- **Carrier count:** số platform thread thực thi virtual threads.
- **availableProcessors():** số processor JVM xem là khả dụng.
- **CPU quota:** ngân sách thời gian CPU của cgroup.

Với workload I/O-bound, nhiều virtual threads có thể chờ mà không giữ carrier trong các blocking operation được hỗ trợ. Với CPU-bound workload, số tác vụ chạy đồng thời vẫn bị giới hạn bởi CPU budget.

## 13. Bộ nhớ và các giới hạn container khác

### 13.1 Memory limit không phải heap max

Container memory limit có thể bao gồm:

- Java heap.
- Metaspace và class metadata.
- Code cache.
- Thread stacks.
- Direct buffers và mapped pages.
- JNI/native library allocations.
- JVM internal native structures.
- Page cache hoặc memory accounting khác theo cgroup/kernel.

JVM có thể dùng container memory limit để chọn heap ergonomics, nhưng Xmx vẫn phải chừa ngân sách cho non-heap/native memory.

### 13.2 PID limit và unable to create native thread

Một process có thể chạm pids.max dù availableProcessors() lớn. Khi đó tạo platform thread mới thất bại. Kiểm tra:

- pids.current và pids.max trên cgroup v2.
- pids.current và pids.max theo controller v1.
- ulimit -u.
- Số thread trong /proc/<pid>/status hoặc công cụ OS.
- Stack size và native memory.

Giảm thread count, pool size hoặc tăng PID limit theo policy có thể cần thiết. Tăng heap không giải quyết lỗi tạo native thread.

### 13.3 I/O limits

Nếu disk I/O bị giới hạn, tăng CPU worker có thể chỉ làm queue dài hơn. Nếu network hoặc database là bottleneck, availableProcessors() không giúp xác định mức concurrency tối ưu. Phải quan sát latency downstream, queue depth, IOPS/bandwidth và connection limits.

## 14. Những sai lệch thường gặp giữa môi trường

| Môi trường | Điều có thể khác |
|---|---|
| Laptop developer | Host CPU count, power mode và background workload. |
| VM | vCPU topology, hypervisor scheduling và CPU steal time. |
| Container không giới hạn CPU | Có thể nhìn thấy nhiều CPU theo host/cpuset. |
| Container có cpuset | Chỉ được chạy trên một tập CPU cụ thể. |
| Container có quota | Bị giới hạn tổng CPU time dù có thể chạy trên nhiều CPU. |
| Kubernetes | CPU request và CPU limit có semantics khác nhau; limit thường được chuyển thành quota, request thường ảnh hưởng scheduling/weight. |
| CI runner | CPU quota, shared host và contention thay đổi theo runner type. |

CPU request không đồng nghĩa CPU limit. Một pod có request thấp nhưng không có limit có thể sử dụng nhiều CPU hơn request khi node còn capacity, tùy cấu hình cluster. Ngược lại, CPU limit tạo quota cứng theo cgroup.

## 15. Quy trình điều tra khi availableProcessors() bất thường

1. **Đo từ bên trong JVM:** log availableProcessors(), JDK version/vendor, os.name và os.arch.
2. **Xem JVM flags:** kiểm tra UseContainerSupport và ActiveProcessorCount.
3. **Xác định container/cgroup:** lấy process cgroup path và hierarchy.
4. **Đọc cpuset:** kiểm tra cpuset.cpus.effective hoặc cpuset.cpus.
5. **Đọc quota:** kiểm tra cpu.max v2 hoặc quota/period v1.
6. **Xem ancestor limits:** không chỉ đọc cgroup leaf.
7. **Đọc JVM container logs:** bật os+container logging nếu runtime hỗ trợ.
8. **Đo throttling:** so sánh cpu.stat trước/sau workload.
9. **Kiểm tra pool sizes:** common pool, executor, GC worker và compiler threads.
10. **Kiểm tra các bottleneck khác:** memory, PID, I/O, network và downstream service.
11. **Benchmark thay đổi:** thử flags hoặc pool size trong điều kiện tải tương đương.
12. **Ghi lại cấu hình:** JDK, kernel, cgroup mode, quota, cpuset, flags và metrics.

## 16. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| availableProcessors() luôn bằng số core vật lý của host. | Nó phản ánh processor count mà JVM xem là khả dụng, có thể chịu ảnh hưởng container và affinity. |
| availableProcessors() là CPU utilization. | Đây là số processor khả dụng, không phải phần trăm CPU đang bận. |
| Quota 2 CPU nghĩa là tiến trình luôn chạy trên đúng hai core. | Quota giới hạn tổng CPU time; tiến trình có thể chạy trên nhiều CPU trong một phần period rồi bị throttling. |
| Cpuset và quota là cùng một thứ. | Cpuset giới hạn CPU được phép chạy; quota giới hạn tổng thời gian CPU. |
| CPU shares/weight là quota cứng. | Shares/weight là trọng số tương đối khi cạnh tranh. |
| JVM luôn đọc mọi cgroup limit trên mọi JDK. | Hỗ trợ phụ thuộc JDK, vendor, OS và cgroup version; cần xác minh runtime. |
| Tăng ActiveProcessorCount làm container có thêm CPU. | Flag chỉ override góc nhìn JVM; kernel quota/cpuset không thay đổi. |
| availableProcessors() bằng 4 thì mọi pool nên có 4 worker. | Pool size phụ thuộc workload, blocking, quota, pool khác và mục tiêu latency. |
| Virtual threads làm CPU-bound task chạy nhanh hơn. | Virtual threads giảm chi phí thread cho nhiều tác vụ chờ; CPU vẫn bị giới hạn bởi budget. |
| Heap còn trống thì tạo platform thread luôn thành công. | PID limit, ulimit, native memory và stack budget có thể ngăn tạo thread. |
| CPU request trong Kubernetes là CPU limit. | Request phục vụ scheduling/weight; limit thường áp dụng quota cứng. |
| JVM báo ít processor hơn host chắc chắn là lỗi. | Container cpuset/quota có thể khiến con số thấp hơn một cách đúng đắn. |

## 17. Checklist vận hành

- Log availableProcessors() từ chính tiến trình và ghi JDK vendor/version.
- Kiểm tra UseContainerSupport và ActiveProcessorCount thực tế.
- Xác định cgroup v1/v2 và path của process.
- Đọc cả quota/period và cpuset effective.
- Kiểm tra quota/limit ở ancestor cgroup.
- Đo cpu.stat/throttling cùng throughput và latency.
- Không dùng availableProcessors() như CPU utilization hoặc guarantee.
- Kiểm tra tổng worker count của tất cả executor/common pool/GC/compiler.
- Phân biệt CPU-bound và I/O-bound workload trước khi chọn pool size.
- Xem memory, PID, I/O và network limits khi có lỗi tạo thread hoặc latency cao.
- Benchmark ActiveProcessorCount/pool changes dưới cùng workload.
- Lưu cấu hình cgroup và JVM flags cùng baseline production.

## 18. Những điểm cần ghi nhớ

- Runtime.availableProcessors() trả số processor JVM hiện xem là khả dụng; nó không phải số core vật lý, CPU utilization hay CPU time được bảo đảm.
- Cpuset/affinity trả lời tiến trình được chạy trên CPU nào; quota/period giới hạn tổng thời gian CPU.
- Cgroup v1 thường dùng cpu.cfs_quota_us và cpu.cfs_period_us; cgroup v2 dùng cpu.max. CPU shares/weight là trọng số tương đối, không phải quota cứng.
- Container-aware JVM có thể dùng giới hạn cgroup trong ergonomics, nhưng hỗ trợ phụ thuộc JDK/vendor/OS; xác minh bằng flags và container logs.
- ActiveProcessorCount override processor count JVM dùng cho quyết định nội bộ, không thay đổi giới hạn kernel.
- GC, ForkJoinPool, compiler và executor có thể dựa trên processor count; quá nhiều worker không tạo thêm CPU capacity.
- Virtual threads cho phép nhiều tác vụ chờ, nhưng CPU-bound work vẫn chịu giới hạn processor/quota.
- Memory, PID, file descriptor, I/O và network limits là các chiều tài nguyên khác mà availableProcessors() không biểu diễn.
- Điều tra số processor bất thường cần đối chiếu JVM output, cgroup hierarchy, cpuset, quota, throttling và pool sizes.
- Tuning phải được xác nhận bằng workload thực tế, throughput, tail latency, CPU usage và throttling metrics.
