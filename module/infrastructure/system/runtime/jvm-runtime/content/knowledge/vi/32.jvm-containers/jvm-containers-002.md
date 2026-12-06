# Container awareness và khác biệt theo JDK, hệ điều hành

Một JVM chạy trong container cần biết giới hạn tài nguyên thực tế mà container được cấp. Nếu JVM chỉ nhìn thấy tài nguyên của host, nó có thể tạo heap quá lớn, khởi tạo quá nhiều GC/JIT threads hoặc tính toán concurrency dựa trên số CPU không thể sử dụng. Ngược lại, nếu JVM nhận diện giới hạn quá thấp hoặc sai, ứng dụng có thể dùng thiếu tài nguyên, khởi động chậm và giảm throughput.

**Container awareness** là khả năng JVM nhận biết các giới hạn và tài nguyên của môi trường container, sau đó dùng chúng trong các quyết định runtime như heap ergonomics, số processor khả dụng và cấu hình một số thread nội bộ. Khả năng này phụ thuộc vào JDK build, vendor, hệ điều hành, phiên bản kernel, cgroup version, container runtime và cách workload được cấu hình.

Cần phân biệt ba lớp:

- **Host resources:** CPU và memory của máy hoặc node vật lý/ảo.
- **Container limits:** quota, cpuset và memory limit được áp dụng qua cơ chế của nền tảng.
- **JVM-visible resources:** số processor và giới hạn memory mà JVM thực sự phát hiện, dùng để chọn ergonomics.

Ba lớp có thể khác nhau. Một node có 32 CPU và 128 GiB RAM có thể chạy container chỉ được cấp 2 CPU và 4 GiB memory. Nếu JVM dùng thông tin host thay vì container limit, cấu hình heap và thread có thể vượt khả năng thực tế của container.

Bài học này giải thích cách HotSpot nhận diện container, khác biệt cgroup v1/v2, thay đổi theo JDK và hệ điều hành, các flags ảnh hưởng ergonomics, cách xác minh JVM đang nhìn thấy gì và quy trình xử lý khi số liệu JVM không khớp với giới hạn của container.

## 1. Container awareness là gì?

Container không phải một máy ảo có kernel riêng. Trên Linux, container thường là một nhóm process chạy chung kernel với host, được cô lập bằng namespaces và giới hạn tài nguyên bằng cgroups.

JVM cần biết môi trường đó để tránh sử dụng các giả định của host. Container awareness giúp JVM nhận diện một số thông tin như:
- Số CPU được phép sử dụng theo cpuset hoặc quota.
- Giới hạn memory áp dụng cho cgroup.
- Các giới hạn tài nguyên liên quan khác tùy JDK và nền tảng.

HotSpot sử dụng thông tin container trong các quyết định ergonomics. Ví dụ:
- Heap max mặc định có thể được tính dựa trên memory mà JVM nhìn thấy.
- Runtime.availableProcessors() có thể phản ánh số processor hiệu dụng của container.
- GC và JIT có thể chọn số thread nội bộ dựa trên processor count.
- Một số thư viện Java dùng availableProcessors() để chọn parallelism hoặc pool size.

Container awareness không có nghĩa JVM kiểm soát container hoặc có thể vượt qua giới hạn của kernel. Nó chỉ giúp JVM đưa ra quyết định phù hợp hơn với tài nguyên được nhìn thấy.

### 1.1. Ba con số CPU cần phân biệt

| Giá trị | Ý nghĩa |
|---|---|
| Host CPU count | Số CPU logic mà host hoặc node có |
| Container CPU limit | CPU quota/cpuset mà container được cấp |
| JVM available processors | Số processor mà JVM báo cho Java code và dùng trong một số ergonomics |

Ví dụ: host có 32 CPU logic, container được giới hạn quota tương đương 2 CPU, JVM có thể báo 2 processor khả dụng. Nếu JVM cũ không nhận diện container hoặc bị cấu hình override, nó có thể báo 32.

Số processor khả dụng không phải cam kết container luôn nhận được đúng từng đó CPU. CPU quota có thể bị throttling, node có thể tranh chấp tài nguyên và CPU shares/weight chỉ là trọng số tương đối.

### 1.2. Ba con số memory cần phân biệt

| Giá trị | Ý nghĩa |
|---|---|
| Host memory | RAM hoặc memory capacity của node |
| Container memory limit | Giới hạn memory accounting của cgroup/container |
| JVM heap max | Giới hạn Java heap mà JVM có thể sử dụng |

Heap max không phải memory limit của container. Process còn cần Metaspace, code cache, direct buffers, thread stacks, GC/JIT native structures, JNI/native libraries và các vùng memory khác. Container còn có thể tính file cache, kernel memory hoặc process khác trong cùng cgroup.

### 1.3. Container awareness không phải autoscaling

JVM có thể nhận biết container limit nhưng không tự tăng memory limit, CPU quota hoặc số replica. Các hành động đó thuộc container runtime và orchestrator.

JVM cũng không tự biết ứng dụng cần bao nhiêu replica. Nó chỉ có thể điều chỉnh một số runtime decisions dựa trên tài nguyên mà nó nhìn thấy.

## 2. Lịch sử hỗ trợ theo JDK

Container awareness được phát triển qua nhiều release. Không nên giả định mọi JDK có cùng khả năng chỉ vì cùng major version hoặc cùng vendor name.

### 2.1. Trước JDK 10

Các HotSpot build cũ thường dựa nhiều hơn vào thông tin host trên Linux. Trong container, điều đó có thể dẫn đến:
- availableProcessors() phản ánh host CPU count.
- Heap ergonomics không tính đúng container memory limit.
- GC/JIT tạo nhiều thread hơn mức CPU quota có thể phục vụ.
- Framework tự chọn pool size quá lớn.

Một số bản JDK 8 của vendor đã backport container support hoặc cung cấp flags riêng. Vì vậy, không thể kết luận mọi JDK 8 đều không có container awareness; cần kiểm tra đúng update/build và vendor.

### 2.2. JDK 10 và container support trên Linux

JDK 10 đưa container awareness vào HotSpot trên Linux qua công việc được mô tả trong JEP 8182070. Từ đây, JVM có thể sử dụng thông tin cgroup để nhận diện một số giới hạn CPU và memory.

Các flags thường liên quan:
- UseContainerSupport.
- ActiveProcessorCount.
- MaxRAMPercentage và các heap sizing percentages.

Khả năng và giá trị mặc định cần được xác minh trên build thực tế. Không chỉ dựa vào số phiên bản hiển thị dạng 10 hoặc 11.

### 2.3. JDK 8 update releases

Một số bản JDK 8 update đã backport container support. Ví dụ, nhiều distribution có hỗ trợ từ các update thuộc giai đoạn 8u191 trở đi, nhưng mức độ hỗ trợ và flags có thể khác nhau theo vendor.

Với JDK 8:
- Kiểm tra release notes của vendor.
- Dùng PrintFlagsFinal để xem flags có tồn tại và giá trị hiện tại.
- Kiểm tra JVM-visible processor count.
- Đo heap ergonomics trong container giới hạn.
- Không copy flags từ một JDK 8 vendor sang vendor khác nếu chưa xác minh.

### 2.4. Cgroup v1 và cgroup v2

Cgroup v1 và v2 có cấu trúc file và semantics khác nhau. HotSpot ban đầu hỗ trợ cgroup v1; hỗ trợ cgroup v2 được bổ sung trong các JDK upstream mới hơn, bắt đầu từ JDK 15. Một số vendor có thể backport hỗ trợ này về các release cũ hơn.

Với cgroup v2:
- Kiểm tra cpu.max, cpuset.cpus.effective, memory.max và memory.current.
- Kiểm tra hierarchy và giới hạn ở parent cgroup.
- Không giả định JDK cũ đọc được unified hierarchy.

Với cgroup v1:
- CPU quota thường nằm trong cpu.cfs_quota_us và cpu.cfs_period_us.
- CPU set thường nằm trong cpuset.cpus.
- Memory limit thường nằm trong memory.limit_in_bytes.

### 2.5. JDK 17, 21 và các bản LTS mới hơn

Các bản LTS hiện đại thường có container support trưởng thành hơn, nhưng vẫn cần xác minh:
- JDK vendor và patch/build.
- Cgroup version mà kernel/runtime sử dụng.
- Có backport hoặc thay đổi implementation nào không.
- UseContainerSupport có bị tắt không.
- ActiveProcessorCount có override không.
- JVM nhìn thấy memory/CPU limit nào.

Không nên chỉ ghi “đang dùng Java 21” trong incident report. Hãy ghi vendor, full runtime version, build number và flags liên quan.

### 2.6. Bảng định hướng phiên bản

| Nhóm runtime | Điều cần kiểm tra |
|---|---|
| JDK 8 cũ | Có backport container support không; flags và behavior theo vendor |
| JDK 8 update mới | Container support và cgroup version có được hỗ trợ trên build cụ thể không |
| JDK 9 | Unified logging đã có, nhưng container support của HotSpot chưa tương đương JDK 10+ |
| JDK 10–14 | Container awareness trên Linux; xác minh cgroup v1 và giới hạn thực tế |
| JDK 15+ | Hỗ trợ upstream cho cgroup v2; kiểm tra vendor backports và build |
| JDK 17/21/25 | Runtime hiện đại nhưng vẫn phải xác minh OS, cgroup, flags và container path |

Bảng này là định hướng để chọn bước kiểm tra, không phải ma trận cam kết của mọi vendor. Release notes và output của chính runtime là nguồn quyết định.

## 3. Linux cgroups: nguồn dữ liệu của container awareness

Trên Linux, cgroups là cơ chế chính để giới hạn và accounting CPU/memory cho process trong container.

### 3.1. Cgroup v1

Cgroup v1 có nhiều controller và mount point riêng. Các file thường gặp:

| Controller | File | Ý nghĩa |
|---|---|---|
| CPU | cpu.cfs_quota_us | Quota CPU trong một period |
| CPU | cpu.cfs_period_us | Độ dài period |
| CPU | cpu.shares | Trọng số tương đối khi tranh chấp CPU |
| CPU set | cpuset.cpus | CPU được phép chạy |
| Memory | memory.limit_in_bytes | Giới hạn memory |
| Memory | memory.usage_in_bytes | Memory usage |
| Memory | memory.stat | Breakdown accounting |

Ví dụ đọc thông tin:

~~~shell
cat /proc/self/cgroup
cat /proc/self/mountinfo
cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us
cat /sys/fs/cgroup/cpu/cpu.cfs_period_us
cat /sys/fs/cgroup/cpuset/cpuset.cpus
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
~~~

Đường dẫn trong ví dụ có thể khác do mount layout, systemd hierarchy, container runtime và cgroup namespace. Xác định path từ /proc/self/cgroup và mount information thay vì hard-code.

### 3.2. Cgroup v2

Cgroup v2 dùng unified hierarchy. Một số file quan trọng:

| File | Ý nghĩa |
|---|---|
| cpu.max | CPU quota và period |
| cpu.weight | Trọng số tương đối khi tranh chấp CPU |
| cpuset.cpus.effective | CPU thực sự có hiệu lực trong hierarchy |
| memory.max | Hard memory limit |
| memory.high | Ngưỡng pressure/reclaim |
| memory.current | Memory hiện được tính |
| memory.peak | Peak usage trên kernel hỗ trợ |
| memory.stat | Breakdown memory accounting |
| memory.events | Counter pressure và OOM events |

Ví dụ:

~~~shell
cat /proc/self/cgroup
cat /proc/self/mountinfo
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
~~~

Trong cgroup v2, cpu.max có hai giá trị: quota và period. Giá trị max ở vị trí quota nghĩa là không đặt quota cứng tại cgroup đó. CPU set và giới hạn parent vẫn có thể hạn chế CPU khả dụng.

### 3.3. Hierarchy và effective limits

Container có thể nằm trong cgroup con của nhiều cấp hierarchy. Một giới hạn ở parent cgroup vẫn có thể áp dụng cho child dù child không đặt limit riêng.

Do đó:
- Không chỉ đọc cgroup directory hiện tại.
- Kiểm tra parent limits.
- Xác định path đúng của process.
- Phân biệt limit không đặt với limit không đọc được.
- Xem mount namespace và cgroup namespace.

JVM có thể nhận diện một giới hạn khác với con số bạn thấy khi đọc nhầm root cgroup hoặc một directory không thuộc process.

### 3.4. CPU quota không giống CPU shares/weight

Quota giới hạn tổng thời gian CPU trong một period. Shares/weight là trọng số tương đối khi nhiều cgroup tranh chấp CPU.

Ví dụ:
- cpu.max có quota tương đương 2 CPU tạo một giới hạn CPU cứng theo period.
- cpu.weight cao hơn giúp cgroup có trọng số lớn hơn khi tranh chấp, nhưng không bảo đảm số CPU cố định.
- cpuset giới hạn tập CPU mà process có thể chạy.

Không diễn giải cpu.weight hoặc cpu.shares như một hard CPU limit. Khi phân tích JVM availableProcessors, hãy xem cả quota, cpuset, hierarchy và cách JDK cụ thể diễn giải chúng.

## 4. JVM nhận diện CPU như thế nào?

CPU availability ảnh hưởng nhiều thành phần trong JVM và ứng dụng.

### 4.1. Runtime.availableProcessors()

Java API:

~~~java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println("availableProcessors=" + processors);
~~~

Giá trị này là số processor mà JVM báo cho ứng dụng. Trong runtime có container awareness, nó có thể dựa trên CPU constraints mà JVM phát hiện.

Giá trị này thường ảnh hưởng:
- Số GC worker.
- Số JIT compiler threads.
- ForkJoinPool.commonPool parallelism.
- Parallel streams.
- Một số framework/executor defaults.
- Các thư viện tự chọn concurrency.

Không phải mọi framework đều dùng trực tiếp giá trị này. Một số dùng cấu hình riêng, environment variables hoặc số thread cố định.

### 4.2. CPU quota và cpuset

Nếu container có cpuset gồm CPU 2 và CPU 3, process chỉ được chạy trên hai CPU đó. Nếu quota tương đương 1 CPU, quota có thể là giới hạn chặt hơn.

Trong cgroup v1:
- Quota = cpu.cfs_quota_us.
- Period = cpu.cfs_period_us.
- Tỷ lệ quota/period cho biết mức CPU tương đương theo thời gian khi quota dương.

Trong cgroup v2:
- cpu.max có dạng quota period.
- cpuset.cpus.effective cho biết tập CPU hiệu lực.

JVM implementation cần kết hợp các giới hạn theo semantics của release. Hãy xác minh availableProcessors() thay vì tự tính một con số rồi giả định JVM sẽ dùng đúng con số đó.

### 4.3. ActiveProcessorCount

HotSpot có flag:

~~~shell
-XX:ActiveProcessorCount=2
~~~

Flag này ép JVM sử dụng một số processor nhất định cho các quyết định runtime liên quan. Nó hữu ích khi:
- Container runtime hoặc JDK không nhận diện đúng CPU constraints.
- Cần giới hạn parallelism nội bộ.
- Benchmark muốn giữ số processor JVM-visible cố định.

Flag này không thay đổi CPU quota, cpuset hoặc tài nguyên mà kernel cấp. Nếu ép 4 processor trong container chỉ có quota 1 CPU, JVM vẫn bị throttling khi chạy nhiều thread.

### 4.4. CPU quota và throttling

Một container có thể thấy 2 processor khả dụng nhưng không sử dụng CPU liên tục nếu quota bị giới hạn theo period. Khi cgroup tiêu hết quota trong period, process có thể bị throttling đến period tiếp theo.

Dấu hiệu:
- CPU throttled time tăng.
- CFS throttled periods tăng.
- JIT compilation chậm.
- GC concurrent work kéo dài.
- Health endpoint và request latency tăng.
- Throughput không tăng dù tăng thread count.

Không tăng số thread chỉ vì CPU utilization trung bình thấp. Kiểm tra quota, throttling, run queue và workload blocking trước.

## 5. JVM nhận diện memory như thế nào?

Container memory limit có thể được dùng trong heap ergonomics, nhưng heap không phải toàn bộ process memory.

### 5.1. Memory limit và heap max

HotSpot có thể chọn heap max dựa trên memory mà JVM nhìn thấy và các flags heap sizing. Một số flag quan trọng:
- MaxRAMPercentage.
- InitialRAMPercentage.
- MinRAMPercentage.
- Xms.
- Xmx.
- UseContainerSupport.

Ví dụ:

~~~shell
-XX:MaxRAMPercentage=60
-XX:InitialRAMPercentage=20
~~~

Phần trăm này áp dụng cho cơ sở memory mà JVM sử dụng trong ergonomics; không có nghĩa toàn bộ container memory được dành cho heap. Giá trị mặc định có thể thay đổi theo JDK, vendor và loại runtime. Kiểm tra flags cuối cùng của process.

### 5.2. Xmx không phải container limit

Giả sử:
- Container memory limit: 4 GiB.
- Xmx: 3 GiB.
- Metaspace, code cache, direct buffers, thread stacks, GC/JIT native structures và JNI cần thêm 1.2 GiB.

Tổng nhu cầu có thể vượt 4 GiB dù heap chưa chạm Xmx. Kernel có thể OOM kill process trước khi JVM ném Java heap space.

Ngược lại, nếu Xmx là 1 GiB và heap chạm max, JVM có thể ném Java heap space trong khi cgroup còn nhiều memory.

### 5.3. Các nhóm memory ngoài heap

Memory budget nên tính:
- Java heap.
- Metaspace và compressed class space.
- JIT code cache.
- Direct/mapped buffers.
- Platform thread stacks.
- GC/JIT/JVM native structures.
- JNI, FFM và native libraries.
- Memory-mapped files.
- File cache và kernel accounting.
- Sidecar/process khác nếu cùng cgroup.
- Headroom cho burst và runtime overhead.

Không cộng cơ học RSS, heap used, NMT và direct buffer metrics vì các vùng có thể overlap. Dùng từng metric để giải thích một phần accounting.

### 5.4. MaxRAMPercentage và Xmx

Nếu đặt Xmx tường minh, heap max thường bị giới hạn theo giá trị đó thay vì chỉ dựa trên percentage ergonomics. Nếu dùng MaxRAMPercentage, JVM tính heap max theo memory base mà nó nhận diện.

Quyết định cần dựa trên:
1. Container memory limit thực tế.
2. Live set và allocation rate.
3. Native memory peak.
4. Direct buffer usage.
5. Thread count và stack size.
6. RSS/cgroup peak.
7. Memory headroom cho rollout và traffic burst.

Không sao chép một tỷ lệ MaxRAMPercentage từ service khác nếu workload và native footprint khác nhau.

## 6. Flags container-related thường gặp

| Flag | Vai trò | Lưu ý |
|---|---|---|
| UseContainerSupport | Bật/tắt container support trong HotSpot trên các nền tảng được hỗ trợ | Kiểm tra availability và default theo JDK/vendor |
| ActiveProcessorCount | Override số processor JVM sử dụng | Không thay đổi quota/cpuset thật |
| MaxRAMPercentage | Tỷ lệ dùng để tính heap max theo memory base | Không phải tỷ lệ tổng process memory |
| InitialRAMPercentage | Tỷ lệ tính initial heap theo memory base | Ảnh hưởng heap ban đầu |
| MinRAMPercentage | Quy tắc heap percentage trong một số cấu hình memory nhỏ | Xác minh semantics theo JDK |
| Xms | Heap initial/minimum được cấu hình | Có thể làm footprint khởi đầu lớn hơn |
| Xmx | Heap maximum được cấu hình | Phải để native headroom |
| ParallelGCThreads | Số GC worker cho một số collector | Tuning thủ công cần benchmark |
| ConcGCThreads | Số concurrent GC threads với collector hỗ trợ | Quá nhiều thread có thể tranh CPU |
| CICompilerCount | Số compiler threads theo HotSpot | Đừng giảm/tăng nếu chưa đo JIT bottleneck |

### 6.1. Kiểm tra flag có tồn tại

Không phải mọi flag có mặt trong mọi JDK hoặc vendor build. Dùng:

~~~shell
java -XX:+PrintFlagsFinal -version
~~~

Với process đang chạy:

~~~shell
jcmd <pid> VM.flags -all
~~~

Tìm:
- UseContainerSupport.
- ActiveProcessorCount.
- MaxRAMPercentage.
- InitialRAMPercentage.
- MinRAMPercentage.
- Xms/Xmx tương ứng.
- GC/JIT thread settings.

Nếu flag không tồn tại, không cố ép dùng bằng cách copy command từ runtime khác. Đọc release notes và tài liệu của đúng vendor/build.

### 6.2. Tắt container support

HotSpot có flag tắt container support trên build hỗ trợ:

~~~shell
-XX:-UseContainerSupport
~~~

Khi tắt, JVM có thể dựa trên host-visible resources thay vì container constraints. Điều này có thể gây heap hoặc thread sizing không phù hợp trong container.

Chỉ dùng để so sánh hoặc điều tra có kiểm soát. Không tắt trong production mà chưa xác minh tác động tới heap, CPU parallelism và memory limit.

### 6.3. Override CPU count

Ví dụ:

~~~shell
-XX:ActiveProcessorCount=2
~~~

Override có thể ổn định behavior khi JDK không nhận diện đúng quota hoặc khi muốn giới hạn internal parallelism. Tuy nhiên, giá trị phải được cập nhật nếu container resources thay đổi. Một override tĩnh có thể trở nên sai khi cùng image được triển khai ở nhiều size khác nhau.

## 7. Khác biệt theo hệ điều hành

Container awareness không đồng nhất trên mọi OS vì cơ chế giới hạn tài nguyên khác nhau.

### 7.1. Linux containers

Linux là môi trường có cơ chế cgroup được HotSpot container support sử dụng rõ ràng nhất.

Cần kiểm tra:
- Kernel version.
- Cgroup v1 hay v2.
- Container runtime.
- Cgroup namespace và mount layout.
- Parent hierarchy.
- CPU quota và cpuset.
- Memory limit.
- JDK vendor/build.

Một container Linux dùng kernel host nhưng userland có thể là Debian, Ubuntu, Alpine hoặc distroless. JVM đọc cgroup từ kernel, trong khi native library compatibility lại phụ thuộc userland và libc.

### 7.2. Windows containers

Windows container dùng cơ chế cô lập và quản lý tài nguyên của Windows, không dùng Linux cgroup files. Resource constraints có thể liên quan tới Job Objects và container runtime.

Khi chạy JVM trên Windows container:
- Không tìm /sys/fs/cgroup.
- Xác định Windows host/container version và isolation mode.
- Kiểm tra CPU/memory constraints thực tế của container runtime.
- Kiểm tra Runtime.availableProcessors().
- Dùng JVM diagnostics để xác nhận system metrics mà JDK nhìn thấy.
- Kiểm tra tài liệu của JDK vendor cho đúng Windows release.

Không suy ra behavior của Windows JVM từ kết quả Linux HotSpot. Khả năng nhận diện resource limits và cách expose metrics phụ thuộc JDK/vendor/version.

### 7.3. macOS và Docker Desktop

Docker Desktop trên macOS chạy Linux containers bên trong một Linux VM. JVM trong container nhìn thấy Linux guest kernel và cgroups mà Docker Desktop thiết lập, không trực tiếp đọc memory/CPU của macOS host theo cùng cách process native macOS.

Cần phân biệt:
- CPU/memory cấp cho Docker Desktop VM.
- CPU/memory limit của container.
- CPU/memory JVM nhìn thấy bên trong container.
- Resource của macOS host.

Nếu Docker Desktop VM được cấp 4 CPU nhưng container chỉ được cấp 2 CPU, JVM trong container nên được kiểm tra theo limit 2 CPU. Tăng resource của macOS host không tự động tăng container quota.

### 7.4. WSL2

WSL2 sử dụng một Linux VM. Docker engine có thể chạy trong WSL distribution hoặc Docker Desktop integration. Container resource visibility phụ thuộc VM, cgroup và runtime configuration.

Khi kết quả khác giữa native Linux và WSL2:
- Kiểm tra cgroup version.
- Kiểm tra VM memory/CPU limits.
- Kiểm tra Docker runtime configuration.
- Kiểm tra kernel và JDK build.
- Đo availableProcessors và heap max trong process.

### 7.5. Host OS và container userland

Trên Linux, container không mang kernel riêng. Host kernel version và cgroup implementation vẫn quan trọng. Userland distribution lại ảnh hưởng native libraries, libc và loader.

Do đó, “container chạy Ubuntu” chưa mô tả đầy đủ:
- Host kernel có thể khác.
- Cgroup version có thể khác.
- Runtime có thể là containerd, CRI-O hoặc Docker.
- CPU architecture có thể khác.
- JVM image có thể dùng glibc hoặc musl.

## 8. Khác biệt giữa JDK vendor và build

Cùng major JDK version nhưng vendor có thể khác:
- Patch level.
- Backported fixes.
- Container detection implementation.
- Flags được hỗ trợ.
- Defaults và ergonomics.
- Logging và diagnostic output.
- Supported OS/architecture combinations.

Khi điều tra, lưu:
- java.vendor.
- java.runtime.version.
- java.vm.name.
- java.vm.version.
- java -version output.
- Image digest.
- JVM command line.
- Container runtime và cgroup version.

Không chỉ lưu “OpenJDK 17” hoặc “Java 21”. Một build cũ có thể thiếu fix đã có trong build mới hoặc vendor khác.

### 8.1. Runtime image và native dependencies

JDK image cũng ảnh hưởng container:
- Debian/Ubuntu thường dùng glibc.
- Alpine thường dùng musl.
- Distroless giảm công cụ shell và packages.
- JRE-only image có thể không có jcmd hoặc compiler tools.
- Native agents có thể cần system libraries bổ sung.

Container awareness là một vấn đề; native library compatibility là vấn đề khác. JVM nhận diện đúng memory limit không giúp một JNI library sai architecture load được.

### 8.2. JDK tools có thể không nằm trong production image

Một image runtime tối giản có thể không chứa:
- jcmd.
- jstack.
- jmap.
- jfr tool.
- shell utilities như cat, grep, readlink.

Có thể dùng diagnostic container/ephemeral container, attach từ host theo policy hoặc cung cấp tooling trong debug image. Không cài thêm package tùy tiện trong production container khi có thể dùng image debug tương thích.

## 9. Xác minh JVM đang nhìn thấy gì

Đừng chỉ nhìn cấu hình manifest. Hãy kiểm tra từ chính runtime process.

### 9.1. Kiểm tra JVM version và system settings

~~~shell
java -version
java -XshowSettings:system -version
~~~

Trên JDK hỗ trợ, -XshowSettings:system có thể hiển thị system/container metrics. Output phụ thuộc JDK và OS. Nếu option không được hỗ trợ, dùng flags và OS/cgroup inspection.

### 9.2. Unified logging cho container detection

Trên các JDK có Unified Logging và container tags phù hợp:

~~~shell
java -Xlog:os+container=info -version
~~~

Có thể tăng chi tiết khi điều tra:

~~~shell
java -Xlog:os+container=trace -version
~~~

Kiểm tra tag/level được hỗ trợ:

~~~shell
java -Xlog:help -version
~~~

Không giả định cú pháp này chạy trên mọi JDK 8 hoặc mọi vendor build. Unified Logging bắt đầu từ JDK 9; container logging tags phụ thuộc container support của runtime.

### 9.3. Kiểm tra process đang chạy

~~~shell
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
jcmd <pid> VM.info
~~~

Một số diagnostic command có thể khác theo JDK. Nếu attach bị từ chối, kiểm tra user, PID namespace, container permissions và attach mechanism. Không xem attach failure là bằng chứng JVM không có container support.

### 9.4. Kiểm tra từ Java code

~~~java
public final class ContainerView {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();

        System.out.println(
            "availableProcessors=" + runtime.availableProcessors()
        );
        System.out.println(
            "maxHeap=" + runtime.maxMemory()
        );
        System.out.println(
            "totalHeap=" + runtime.totalMemory()
        );
        System.out.println(
            "freeHeap=" + runtime.freeMemory()
        );

        System.out.println("os.name=" + System.getProperty("os.name"));
        System.out.println("os.version=" + System.getProperty("os.version"));
        System.out.println("os.arch=" + System.getProperty("os.arch"));
        System.out.println("java.runtime.version=" +
            System.getProperty("java.runtime.version"));
        System.out.println("java.vendor=" +
            System.getProperty("java.vendor"));
    }
}
~~~

maxMemory() gần với heap max JVM sử dụng; nó không phải container memory limit. availableProcessors() là số processor JVM expose cho Java code; nó không phải phép đo CPU usage hiện tại.

### 9.5. So sánh với cgroup

Trên Linux, đọc cgroup path và files của đúng process:

~~~shell
cat /proc/<pid>/cgroup
cat /proc/<pid>/mountinfo
~~~

Sau đó đọc memory/CPU files ở cgroup directory tương ứng. Nếu JVM nằm trong nested cgroup, kiểm tra cả parent limits.

Không so java -XshowSettings:system của một shell process với cgroup path của process Java nếu chúng nằm trong namespace hoặc cgroup khác nhau.

## 10. Chẩn đoán các tình huống thường gặp

### 10.1. JVM báo 32 CPU trong container chỉ có quota 2 CPU

Khả năng:
- JDK build cũ hoặc không có container support.
- UseContainerSupport bị tắt.
- Cgroup path/mount không được JVM nhận diện.
- ActiveProcessorCount override.
- Runtime không đọc được quota hoặc cpuset.
- Container limit được đặt ở parent cgroup.

Quy trình:
1. Ghi full java -version và vendor.
2. Kiểm tra UseContainerSupport.
3. Kiểm tra ActiveProcessorCount.
4. Đọc /proc/self/cgroup và mountinfo.
5. Đọc cpu.max hoặc v1 quota/period ở đúng hierarchy.
6. So sánh Runtime.availableProcessors().
7. Thử build JDK có hỗ trợ phù hợp hoặc override có kiểm soát.
8. Benchmark GC/JIT/pool behavior sau thay đổi.

### 10.2. Heap max lớn hơn container memory limit

Khả năng:
- Container support không hoạt động.
- JDK không đọc được cgroup memory limit.
- UseContainerSupport bị tắt.
- Xmx tường minh vượt limit.
- MaxRAMPercentage hoặc MaxRAM override không phù hợp.
- Container limit nằm ở parent cgroup.
- Process chạy trong environment khác với nơi kiểm tra.

Kiểm tra:
- Runtime.maxMemory().
- VM.flags -all.
- memory.max hoặc memory.limit_in_bytes.
- memory.current/peak.
- NMT và direct buffers.
- Image/JDK build.

Giải pháp có thể là dùng JDK build phù hợp, sửa flags hoặc giảm Xmx để dành native headroom. Không chỉ giảm heap mà bỏ qua nguồn native memory.

### 10.3. JVM thấy 2 CPU nhưng service bị CPU throttling

availableProcessors() không phản ánh quota đã bị tiêu hết trong period. JVM có thể thấy 2 CPU nhưng cgroup throttling vẫn khiến thread không được chạy liên tục.

Kiểm tra:
- CPU quota và period.
- Throttled periods/time.
- CPU usage.
- Node contention.
- JIT compiler activity.
- GC worker count.
- Request concurrency.

Không tăng thread pool nếu bottleneck là quota. Có thể cần điều chỉnh CPU limit, concurrency hoặc thuật toán.

### 10.4. Heap còn thấp nhưng container bị OOMKilled

Đây thường là dấu hiệu memory ngoài heap hoặc accounting cgroup:
- Direct buffers.
- Metaspace.
- Thread stacks.
- JNI/native libraries.
- Mapped files.
- File cache/kernel memory.
- Sidecar/process khác.

Đọc RSS/PSS, cgroup memory.stat, NMT, BufferPoolMXBean và container metrics. Heap metrics không đại diện toàn bộ memory.

### 10.5. Chạy local được nhưng container không khởi động

Có thể do:
- Container userland thiếu native dependency.
- Permission hoặc read-only filesystem.
- Native library sai architecture.
- JVM nhận diện memory thấp hơn và startup OOM.
- CPU quota quá thấp khiến startup probe timeout.
- JDK vendor/build khác môi trường local.

Ghi image digest, JDK build, OS/userland, cgroup và full startup exception chain.

## 11. Container awareness và các thành phần JVM

### 11.1. Garbage Collector

Số CPU mà JVM nhìn thấy có thể ảnh hưởng số GC workers và concurrent threads. Nếu JVM nghĩ có nhiều CPU hơn thực tế:
- GC parallel work có thể tranh CPU.
- Concurrent marking có thể bị throttling.
- Pause và cycle duration có thể tăng.
- Request threads và GC workers tranh cùng quota.

Nếu JVM thấy quá ít CPU:
- GC parallelism có thể thấp.
- Throughput có thể giảm.
- Pause có thể dài hơn với workload cần parallel work.

Không đặt ParallelGCThreads hoặc ConcGCThreads tùy tiện. Trước tiên xác minh availableProcessors, collector, CPU quota và GC logs.

### 11.2. JIT compiler

JIT compiler dùng CPU để profile và compile method. CPU quota thấp có thể làm:
- Compilation queue tăng.
- Warm-up kéo dài.
- Startup-to-steady-state chậm.
- Compiler threads tranh CPU với application threads.

Một service chạy lâu có thể amortize chi phí JIT; một job ngắn có thể kết thúc trước khi tối ưu hóa đem lại lợi ích. Container CPU limits cần được tính trong benchmark.

### 11.3. ForkJoinPool và framework defaults

Một số API dùng availableProcessors() để tính parallelism. Nếu JVM báo host CPU count trong container nhỏ:
- Parallel streams có thể tạo quá nhiều worker.
- ForkJoinPool.commonPool có parallelism không phù hợp.
- Framework tự chọn event loop/worker count quá lớn.
- CPU contention và context switching tăng.

Kiểm tra cấu hình pool thực tế. Không giả định mọi executor tự động theo container limits hoặc ActiveProcessorCount.

### 11.4. Thread stacks và PID limits

Container có thể bị giới hạn PID/thread count. JVM có thể ném unable to create native thread dù heap còn nhiều memory.

Kiểm tra:
- pids.current và pids.max trên cgroup v2.
- Thread count của JVM.
- Xss.
- Executor pool sizes.
- Native stack memory.
- Process limits và runtime policy.

Container awareness về CPU/memory không tự giải quyết PID limit hoặc thread leak.

## 12. Kubernetes resource requests và limits

Kubernetes khai báo CPU/memory requests và limits, sau đó container runtime/node áp dụng theo cơ chế nền tảng.

### 12.1. CPU request và CPU limit

- CPU request phục vụ scheduling và ảnh hưởng phân bổ tương đối/QoS.
- CPU limit thường được runtime áp dụng bằng quota.
- CPU request không đồng nghĩa CPU quota.
- Nếu không đặt CPU limit, container có thể không bị giới hạn quota cứng, nhưng vẫn tranh chấp CPU node.

Ví dụ:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "1Gi"
  limits:
    cpu: "2"
    memory: "3Gi"
~~~

JVM cần được kiểm tra xem nó nhìn thấy CPU limit, cpuset hay host CPU như thế nào. Không suy ra availableProcessors chỉ từ request.

### 12.2. Memory request và memory limit

- Memory request phục vụ scheduling và QoS.
- Memory limit thường là cgroup hard limit.
- Request không phải hard cap.
- Memory limit không phải Xmx.

Nếu Xmx gần bằng memory limit, native memory có thể làm process bị OOMKilled. Cần để lại headroom theo peak usage thực tế.

### 12.3. CPU throttling và probe failures

CPU limit thấp có thể làm startup hoặc health endpoint chậm. Nếu liveness probe quá chặt, kubelet có thể restart container trong lúc JVM bị throttling hoặc GC/JIT work.

Đối chiếu:
- Probe timeout/period/failureThreshold.
- CPU throttled time.
- GC pause.
- Startup duration.
- Request latency.
- CPU requests/limits.

Không tăng probe threshold chỉ để che một CPU limit không phù hợp; cũng không tăng CPU limit nếu bottleneck thực sự là deadlock hoặc dependency outage.

## 13. Quy trình xác minh container awareness

Dùng quy trình sau khi chuyển ứng dụng sang container hoặc nâng JDK.

1. **Ghi runtime identity:** JDK vendor, full version/build, OS, architecture và image digest.
2. **Xác định platform:** Linux, Windows container, Docker Desktop, WSL2 hoặc môi trường khác.
3. **Xác định cgroup:** v1/v2, process path, mount layout và parent hierarchy nếu là Linux.
4. **Đọc CPU limits:** quota/period, cpuset và weight/shares.
5. **Đọc memory limits:** hard limit, high threshold, current usage và parent limits.
6. **Kiểm tra JVM flags:** UseContainerSupport, ActiveProcessorCount, MaxRAMPercentage, Xms/Xmx.
7. **Đọc JVM-visible values:** Runtime.availableProcessors() và Runtime.maxMemory().
8. **So sánh nguồn:** cgroup, OS tools, JVM settings và Kubernetes/container configuration.
9. **Kiểm tra internal parallelism:** GC threads, compiler threads, ForkJoinPool và framework pools.
10. **Kiểm tra memory budget:** heap, Metaspace, code cache, direct buffers, stacks, native libraries và cgroup accounting.
11. **Benchmark:** startup, warm-up, throughput, latency, GC, CPU throttling và peak memory.
12. **Thay đổi một yếu tố:** JDK build, flags, CPU/memory limits hoặc pool sizes.
13. **Xác minh lại:** cùng workload, cùng image, cùng resource constraints và cùng node conditions.
14. **Ghi cấu hình được hỗ trợ:** JDK/OS/cgroup combinations và flags đã xác minh.

## 14. Ví dụ thực tế

### 14.1. JDK cũ nhìn thấy host CPU

Môi trường:
- Node có 32 CPU logic.
- Container CPU quota tương đương 2 CPU.
- JVM trả availableProcessors() là 32.
- Framework tạo pool lớn theo số processor.

Tác động:
- Nhiều runnable threads.
- CPU throttling tăng.
- Context switching và queueing tăng.
- Latency p99 xấu dù CPU quota không tăng.

Điều tra:
1. Xác nhận JDK build và container support.
2. Đọc cgroup CPU quota và cpuset.
3. Kiểm tra UseContainerSupport và ActiveProcessorCount.
4. Nâng lên build hỗ trợ hoặc dùng override có chủ đích.
5. Đo lại pool size, GC/JIT threads và p99.

### 14.2. Heap ergonomics vượt container memory

Môi trường:
- Container memory limit 2 GiB.
- JVM heap max được chọn gần bằng host memory base.
- Process còn cần direct buffers, Metaspace và thread stacks.

Tác động:
- Cgroup memory tăng tới limit.
- Kernel reclaim hoặc OOM kill.
- Application log có thể không có Java heap space.

Điều tra:
1. Kiểm tra JVM max heap.
2. Xác minh cgroup memory limit.
3. Kiểm tra UseContainerSupport.
4. Xem Xmx/MaxRAMPercentage overrides.
5. Tính native headroom.
6. Chọn heap max thấp hơn và benchmark.

### 14.3. Docker Desktop khác Linux production

Môi trường:
- Developer dùng macOS và Docker Desktop.
- Production dùng Linux node với cgroup v2.
- Container image giống nhau nhưng JVM-visible CPU/memory khác.

Tác động:
- Startup time và heap ergonomics khác.
- CPU throttling khác.
- Local benchmark không dự đoán production chính xác.

Điều tra:
1. Ghi Docker Desktop VM resource limits.
2. Đọc cgroup files trong container local.
3. Ghi JDK build và availableProcessors().
4. Lấy cgroup metrics trên production.
5. Benchmark với cùng quota/limit và architecture khi có thể.

### 14.4. Container chạy trên ARM64

Môi trường:
- Image manifest có linux/arm64 và linux/amd64.
- Java bytecode giống nhau.
- JNI library chỉ đóng gói binary amd64.

Tác động:
- JVM khởi động nhưng native dependency không load trên ARM64.
- UnsatisfiedLinkError hoặc loader architecture error.

Điều tra:
1. Xác nhận image architecture.
2. Kiểm tra native library bằng file/readelf.
3. Kiểm tra JAR có variant ARM64 không.
4. Build/publish native artifact đúng architecture.
5. Chạy functional tests trong image ARM64 thật.

Container awareness không sửa native binary sai architecture. Đây là một chiều compatibility riêng cần kiểm tra.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| JVM luôn thấy CPU và RAM của container | Phụ thuộc JDK/build, OS, cgroup và flags |
| Cùng Java major version có behavior giống hệt | Vendor patches và backports có thể khác |
| JDK 8 luôn không có container support | Một số update/vendor đã backport |
| Cgroup v1 và v2 dùng cùng file | File layout và semantics khác |
| CPU shares/weight là hard CPU quota | Shares/weight là trọng số tương đối |
| availableProcessors là CPU usage hiện tại | Đây là số processor JVM expose, không phải utilization |
| ActiveProcessorCount thay đổi quota thật | Nó chỉ override số processor JVM sử dụng |
| MaxRAMPercentage là phần trăm container dành cho toàn process | Nó ảnh hưởng heap ergonomics, native memory vẫn cần headroom |
| Xmx bằng memory limit là an toàn | Có thể OOM kill do native memory và cgroup accounting |
| Host free memory cho biết container còn bao nhiêu | Cần đọc cgroup limit/current và hierarchy |
| Windows container dùng Linux cgroup files | Windows dùng cơ chế quản lý tài nguyên khác |
| Docker Desktop trên macOS giống native macOS process | Linux container chạy trong Linux VM |
| JDK mới luôn đọc đúng mọi cgroup | Cần xác minh kernel, hierarchy, vendor và runtime |
| Container awareness tự điều chỉnh autoscaling | Autoscaling thuộc orchestrator, không phải JVM |
| JVM thấy 2 CPU nghĩa là luôn có 2 CPU | Quota, throttling và node contention vẫn ảnh hưởng |
| Heap metrics đại diện toàn bộ container memory | Native, direct, stacks, file cache và sidecar cũng được tính ở các phạm vi khác |

## 16. Ghi nhớ

- Container awareness giúp JVM dùng thông tin CPU/memory của container trong một số runtime ergonomics.
- Host resources, container limits và JVM-visible resources là ba phạm vi khác nhau.
- HotSpot container support trên Linux được đưa vào JDK 10; một số JDK 8 update/vendor đã backport.
- Cgroup v1 và v2 có file layout khác; upstream HotSpot hỗ trợ cgroup v2 từ các JDK mới hơn, bắt đầu ở JDK 15, nhưng vendor có thể backport.
- Luôn ghi full JDK vendor/version/build, OS, kernel, cgroup version và JVM flags.
- Cgroup v1 thường dùng cpu.cfs_quota_us, cpu.cfs_period_us, cpuset.cpus và memory.limit_in_bytes.
- Cgroup v2 thường dùng cpu.max, cpuset.cpus.effective, memory.max, memory.current và memory.events.
- Parent cgroup limits và nested hierarchy có thể ảnh hưởng effective resources.
- CPU quota là giới hạn theo thời gian; CPU shares/weight là trọng số tương đối.
- Runtime.availableProcessors() cho biết processor count JVM expose, không phải CPU usage.
- ActiveProcessorCount override JVM-visible processor count nhưng không thay quota/cpuset.
- MaxRAMPercentage và Xmx điều khiển heap sizing, không phải tổng process/container memory.
- Windows containers, Docker Desktop và WSL2 có resource visibility khác Linux cgroup native; xác minh trên runtime thực tế.
- CPU count ảnh hưởng GC/JIT và một số framework pools; tuning phải dựa trên throttling và benchmark.
- Heap còn thấp không loại trừ container OOM do direct buffers, Metaspace, stacks, native libraries hoặc cgroup accounting.
- Kiểm tra bằng JVM flags/settings, availableProcessors(), Runtime.maxMemory(), cgroup files và platform metrics.
- Không dùng một flag hoặc một số liệu đơn lẻ để kết luận container awareness hoạt động đúng.
- Benchmark với đúng JDK, OS, architecture, cgroup version, CPU quota, memory limit và workload production-like.

Khi triển khai JVM trong container, hãy xác minh tài nguyên từ chính process và đối chiếu với cgroup hoặc cơ chế giới hạn của hệ điều hành. Chỉ sau khi biết JVM đang nhìn thấy bao nhiêu CPU và memory, bạn mới có thể chọn heap, thread pools và GC settings phù hợp. Lặp lại phép xác minh khi nâng JDK, đổi base image, đổi cgroup version hoặc chuyển giữa Linux, Windows, Docker Desktop và WSL2.

## Tài liệu tham khảo

- JEP 8182070 — Container Awareness: https://openjdk.org/jeps/8182070
- Java launcher and JVM options: https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- HotSpot VM options: https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- Linux cgroup v2 documentation: https://docs.kernel.org/admin-guide/cgroup-v2.html
- Linux cgroup v1 documentation: https://docs.kernel.org/admin-guide/cgroup-v1/
- Kubernetes resource management for Pods and containers: https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/
- Docker resource constraints: https://docs.docker.com/engine/containers/resource_constraints/
- Docker Desktop resource settings: https://docs.docker.com/desktop/settings-and-maintenance/settings/
- OpenJDK JDK 15 release notes: https://jdk.java.net/15/release-notes

