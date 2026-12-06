# Heap theo tỷ lệ bộ nhớ và kiểm tra cấu hình hiệu lực

Khi chạy Java trong container, kích thước heap cần được tính dựa trên giới hạn bộ nhớ thực sự mà JVM nhìn thấy. Một host có thể có 64 GiB RAM nhưng container chỉ được cấp memory limit 2 GiB. Nếu JVM chỉ nhìn thấy RAM của host thay vì giới hạn container, heap ergonomics có thể chọn giá trị quá lớn. Ngược lại, nếu heap chiếm gần hết container limit, phần native memory, metaspace, code cache, thread stack, direct buffer và bộ nhớ của thư viện native có thể khiến container bị OOM dù heap chưa chạm Xmx.

HotSpot cung cấp các tùy chọn như `-XX:InitialRAMPercentage` và `-XX:MaxRAMPercentage` để tính initial heap và maximum heap theo tỷ lệ của lượng RAM JVM dùng cho ergonomics. `-XX:+UseContainerSupport` giúp JVM nhận diện giới hạn container trên các nền tảng được hỗ trợ. Các giá trị này chỉ là đầu vào cho quá trình tính heap; muốn biết cấu hình đang có hiệu lực phải kiểm tra đúng JVM process, đúng JDK, đúng cgroup và các tùy chọn override như `-Xms`, `-Xmx` hoặc `-XX:MaxRAM`.

Bài học này hướng dẫn cách hiểu heap theo tỷ lệ bộ nhớ, xác định memory limit mà JVM nhìn thấy, phân biệt heap với tổng memory footprint, kiểm tra flags và giá trị hiệu lực, tính ngân sách container, đọc cgroup v1/v2, xử lý khác biệt JDK và chẩn đoán khi cấu hình thực tế không giống kỳ vọng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cách JVM chọn initial heap và maximum heap theo tỷ lệ RAM.
2. Phân biệt `InitialRAMPercentage`, `MaxRAMPercentage` và `MinRAMPercentage`.
3. Hiểu vai trò của `UseContainerSupport` và `MaxRAM`.
4. Nhận diện khi `-Xms` và `-Xmx` override cơ chế sizing theo tỷ lệ.
5. Phân biệt container memory limit, memory request, host RAM và JVM-visible memory.
6. Đọc giới hạn bộ nhớ từ cgroup v1/v2 và liên hệ với container runtime.
7. Tính heap budget có chừa chỗ cho native memory và headroom.
8. Kiểm tra flags, command line và cấu hình thực tế của process đang chạy.
9. Phân biệt heap max, heap committed, heap used và RSS.
10. Nhận diện rủi ro OOM killer, cgroup OOM và Java heap OOM.
11. Xác minh hành vi theo JDK/vendor/version thay vì giả định mặc định.
12. Xây dựng cấu hình heap theo container có thể kiểm chứng và vận hành.

## 1. Vì sao heap theo tỷ lệ quan trọng trong container?

### 1.1. Container có giới hạn riêng

Container có thể chạy trên host có 64 GiB RAM nhưng được giới hạn chỉ 2 GiB. JVM cần sizing dựa trên giới hạn mà process thực sự được phép dùng, không phải toàn bộ RAM vật lý của host.

Nếu JVM không nhận diện được container limit, ergonomics có thể tính heap theo host memory. Ví dụ, heap max có thể được đặt ở mức lớn hơn nhiều so với memory limit container. Khi tải tăng, heap và native memory cộng lại có thể vượt cgroup limit, dẫn tới container bị kill.

### 1.2. Heap không phải toàn bộ memory của JVM

Bộ nhớ container sử dụng cho một Java process có nhiều thành phần:

- Java heap: object, array và dữ liệu Java được quản lý bởi GC.
- Metaspace: class metadata.
- Compressed class space: vùng metadata liên quan class khi được sử dụng.
- Code cache: mã máy do JIT compiler tạo.
- Thread stacks: stack của platform threads và một số cấu trúc liên quan thread.
- Direct buffers: vùng native memory dùng bởi NIO và thư viện.
- JNI/native allocations: memory do thư viện native hoặc runtime cấp phát.
- GC structures: remembered sets, marking bitmap, region metadata và cấu trúc collector.
- Memory-mapped files, shared libraries và các mapping khác.
- Bộ nhớ của agent, profiler, TLS/network library và native runtime.
- Một phần page cache hoặc memory accounting khác tùy cgroup/kernel.

Vì vậy, `-Xmx` bằng container memory limit là cấu hình rủi ro. JVM còn cần memory ngoài heap và container cần headroom cho biến động tải.

### 1.3. Heap percentage là tỷ lệ của memory base

`-XX:MaxRAMPercentage` quy định tỷ lệ dùng để tính maximum heap từ lượng RAM JVM dùng cho ergonomics. Trong môi trường có container support, memory base thường được điều chỉnh theo giới hạn container mà JVM nhận diện được.

Ví dụ minh họa: nếu memory base JVM nhìn thấy là 2 GiB và MaxRAMPercentage là 50%, maximum heap ergonomics có thể xấp xỉ 1 GiB, trước các giới hạn/điều chỉnh khác của JVM.

Đây không phải tỷ lệ của tổng RSS, không phải phần trăm memory còn trống tại thời điểm chạy và cũng không phải cam kết JVM sẽ dùng đúng lượng đó.

### 1.4. Tỷ lệ giúp cấu hình linh hoạt

Một cấu hình phần trăm có thể dùng cho nhiều profile container khác nhau:

- Container 1 GiB: heap max tự tính theo tỷ lệ.
- Container 2 GiB: heap max tăng theo memory base.
- Container 4 GiB: heap max tăng tương ứng.

Tuy nhiên, cùng một tỷ lệ không nhất thiết phù hợp với mọi workload. Ứng dụng dùng nhiều direct buffer hoặc nhiều thread cần heap percentage thấp hơn ứng dụng có native footprint nhỏ.

## 2. Các tùy chọn heap theo tỷ lệ

### 2.1. InitialRAMPercentage

`-XX:InitialRAMPercentage` dùng để tính initial heap size theo tỷ lệ của RAM được JVM dùng cho memory sizing.

Ví dụ:

~~~bash
-XX:InitialRAMPercentage=20.0
~~~

Nếu memory base là 2 GiB, giá trị 20% tương ứng khoảng 409.6 MiB theo phép tính đơn giản. JVM có thể làm tròn hoặc điều chỉnh theo giới hạn và alignment nội bộ.

Initial heap là kích thước ban đầu/minimum heap theo ergonomics. Nó không có nghĩa toàn bộ dung lượng đó chắc chắn đã trở thành resident physical memory ngay sau startup.

### 2.2. MaxRAMPercentage

`-XX:MaxRAMPercentage` dùng để tính maximum heap size theo tỷ lệ của RAM được JVM dùng cho memory sizing.

Ví dụ:

~~~bash
-XX:MaxRAMPercentage=60.0
~~~

Nếu memory base là 2 GiB, phép tính thô cho ra 1.2 GiB. Giá trị thực tế phải được xác minh vì JVM có thể áp dụng alignment, giới hạn tối thiểu/tối đa và quy tắc ergonomics khác.

MaxRAMPercentage là giới hạn sizing của heap theo ergonomics. Heap used có thể thấp hơn rất nhiều; heap committed có thể tăng dần tới mức cần thiết, tối đa không vượt maximum heap.

### 2.3. MinRAMPercentage

`-XX:MinRAMPercentage` thường được hiểu nhầm là minimum heap percentage. Trong HotSpot, tùy chọn này liên quan cách chọn maximum heap cho hệ thống có lượng RAM nhỏ; nó không đơn giản đặt mức heap tối thiểu.

Hành vi cụ thể và điều kiện áp dụng phụ thuộc JDK/vendor. Đọc mô tả flag từ đúng runtime và xem giá trị hiệu lực trước khi dùng. Không dùng tên flag để suy luận rằng nó thay cho InitialRAMPercentage hoặc Xms.

### 2.4. Giá trị mặc định không nên đoán

Các giá trị mặc định phổ biến trong HotSpot thường được tài liệu hóa như sau:

| Flag | Default thường gặp | Vai trò |
|---|---:|---|
| `InitialRAMPercentage` | 1.5625 | Tính initial heap theo RAM base |
| `MaxRAMPercentage` | 25.0 | Tính maximum heap theo RAM base |
| `MinRAMPercentage` | 50.0 | Điều chỉnh maximum heap trong trường hợp RAM nhỏ theo quy tắc của JVM |

Giá trị mặc định và điều kiện áp dụng có thể khác theo JDK/vendor/build. Luôn kiểm tra runtime đang chạy thay vì lấy bảng mặc định làm bằng chứng cho process cụ thể.

### 2.5. Initial và maximum phải nhất quán

Thông thường initial heap không được lớn hơn maximum heap. Nếu đặt InitialRAMPercentage quá cao so với MaxRAMPercentage, JVM có thể từ chối cấu hình hoặc điều chỉnh theo quy tắc cụ thể.

Thiết kế nên bắt đầu từ maximum heap budget, sau đó chọn initial heap phù hợp với startup, warm-up và biến động workload.

## 3. Container support và memory base

### 3.1. UseContainerSupport

HotSpot có tùy chọn:

~~~bash
-XX:+UseContainerSupport
~~~

Trên các nền tảng được hỗ trợ, tùy chọn này cho phép JVM nhận diện giới hạn tài nguyên container để dùng trong ergonomics, bao gồm memory và CPU constraints tùy JDK.

Ở các bản HotSpot hiện đại, container support thường được bật mặc định trên Linux; thời điểm hỗ trợ và mặc định phụ thuộc JDK distribution/version. Một số bản Java 8 đã backport hỗ trợ container ở các update mới hơn, nhưng không nên suy rộng cho mọi Java 8 vendor/build.

### 3.2. Tắt container support

Tùy chọn:

~~~bash
-XX:-UseContainerSupport
~~~

có thể khiến JVM không dùng container-aware sizing theo cách mong đợi. Khi đó, memory base có thể dựa trên host/physical memory hoặc quy tắc khác của runtime.

Không tắt container support chỉ để so sánh heap sizing nếu chưa đánh giá ảnh hưởng. Trong production container, việc JVM bỏ qua memory limit có thể làm heap ergonomics vượt ngân sách.

### 3.3. MaxRAM

`-XX:MaxRAM` cho phép giới hạn lượng RAM JVM xem xét khi tính các giá trị ergonomics. Đây là memory sizing input, không phải một lệnh đặt heap max trực tiếp giống `-Xmx`.

Ví dụ dạng cấu hình:

~~~bash
-XX:MaxRAM=2g
-XX:MaxRAMPercentage=50
~~~

Trong ví dụ, MaxRAM giới hạn memory base cho ergonomics ở mức 2 GiB; MaxRAMPercentage tiếp tục dùng tỷ lệ để tính maximum heap. Cách kết hợp và precedence phải được xác minh trên JDK cụ thể.

### 3.4. Container limit và MaxRAM

Nếu container support hoạt động, JVM có thể lấy container memory limit làm memory base hoặc dùng giá trị nhỏ hơn giữa giới hạn phù hợp và memory vật lý/MaxRAM theo quy tắc của bản JVM.

Không mặc định MaxRAM luôn cần đặt khi chạy container. Trước tiên xác minh JVM đã nhận đúng cgroup limit hay chưa. Chỉ dùng MaxRAM khi cần giới hạn sizing có chủ đích và hiểu precedence.

### 3.5. CPU support không phải heap sizing

`-XX:ActiveProcessorCount` có thể override số CPU mà JVM dùng cho ergonomics. Nó ảnh hưởng thread pool, GC worker và compiler thread, không trực tiếp đặt heap size.

Container CPU quota có thể ảnh hưởng hiệu năng và mức độ concurrency, nhưng không đồng nghĩa với memory limit. Phân tích CPU và memory như hai resource riêng.

## 4. Override bằng Xms và Xmx

### 4.1. Xms đặt initial/minimum heap

Ví dụ:

~~~bash
-Xms512m
~~~

`-Xms` đặt initial heap size. Khi được chỉ định rõ, nó thay thế cách tính initial heap theo InitialRAMPercentage cho mục đích sizing tương ứng.

### 4.2. Xmx đặt maximum heap

Ví dụ:

~~~bash
-Xmx1200m
~~~

`-Xmx` đặt maximum heap size. Khi được chỉ định, nó là giới hạn heap tường minh; không nên kỳ vọng MaxRAMPercentage tiếp tục quyết định Xmx.

### 4.3. Xms và Xmx cùng được đặt

~~~bash
-Xms512m -Xmx1200m
~~~

JVM bắt đầu với initial heap 512 MiB và có thể mở rộng tới maximum heap 1200 MiB theo hành vi collector/runtime. Nếu Xms bằng Xmx, heap sizing bị cố định ở cùng giới hạn ban đầu/tối đa; điều này có thể làm memory commitment lớn hơn ngay từ startup.

### 4.4. Kiểm tra xung đột cấu hình

Một deployment có thể đồng thời nhận:

- JAVA_TOOL_OPTIONS.
- JDK_JAVA_OPTIONS.
- Container entrypoint arguments.
- Script startup.
- Helm chart hoặc manifest.
- Environment variable do platform inject.
- JVM options từ service wrapper.

Nếu một nơi đặt Xmx, nơi khác đặt MaxRAMPercentage, kết quả có thể khác mong đợi. Cần xem command line thực tế của process và flags hiệu lực.

### 4.5. Xms/Xmx không nói hết memory footprint

Ngay cả khi Xmx đã rõ, container có thể OOM do native memory. Đừng dùng Xmx làm con số duy nhất trong capacity planning.

## 5. Đọc memory limit của container

### 5.1. Kubernetes request và limit

Trong Kubernetes:

- `requests.memory` là lượng tài nguyên dùng cho scheduling và một số quyết định QoS.
- `limits.memory` là giới hạn memory container được phép sử dụng.
- JVM container-aware sizing cần phản ánh giới hạn thực tế mà runtime/cgroup áp dụng.

Memory request không phải memory limit. Nếu chỉ đặt request mà không có limit, cgroup memory constraint có thể không được thiết lập theo cùng cách; hành vi phụ thuộc cấu hình cluster/runtime.

### 5.2. Ví dụ manifest

~~~yaml
resources:
  requests:
    memory: "1Gi"
  limits:
    memory: "2Gi"
~~~

Trong ví dụ, scheduler yêu cầu 1 GiB nhưng container limit là 2 GiB. Heap sizing cần được kiểm tra theo memory limit mà JVM thực sự nhìn thấy, không dùng request làm memory base nếu limit khác.

### 5.3. cgroup v2

Trên Linux dùng cgroup v2, một số file quan trọng trong memory controller gồm:

- `memory.max`: hard limit, giá trị `max` có nghĩa không đặt hard limit tại cgroup đó.
- `memory.current`: memory hiện đang được tính cho cgroup.
- `memory.high`: ngưỡng throttling/reclaim pressure nếu được cấu hình.
- `memory.events`: các counter sự kiện như high/max/oom/oom_kill tùy kernel.
- `memory.stat`: breakdown accounting.

Ví dụ kiểm tra trong cgroup path thực tế:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.high
cat /sys/fs/cgroup/memory.events
~~~

Đường dẫn có thể khác nếu cgroup được mount theo hierarchy hoặc namespace riêng. Không giả định luôn có các file ở /sys/fs/cgroup root.

### 5.4. cgroup v1

Trên cgroup v1, memory controller thường cung cấp:

- `memory.limit_in_bytes`: memory limit.
- `memory.usage_in_bytes`: usage hiện tại.
- `memory.failcnt`: số lần chạm giới hạn theo cơ chế controller.
- `memory.stat`: breakdown accounting.

Ví dụ:

~~~bash
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.failcnt
~~~

Mount path thực tế có thể khác. Một số giá trị rất lớn được dùng để biểu thị không có giới hạn thực tế; đừng coi mọi số byte lớn là một limit khả dụng.

### 5.5. Xác định cgroup path

Trong container, có thể xem:

~~~bash
cat /proc/self/cgroup
cat /proc/self/mountinfo
~~~

Các file này giúp tìm cgroup membership và mount path. Cần đối chiếu hierarchy, cgroup namespace và controller mount trước khi đọc limit. Không chỉ hardcode một path từ ví dụ trên Internet.

### 5.6. Host memory và cgroup memory

Host có thể còn nhiều RAM nhưng container cạn memory budget. Ngược lại, memory limit của container có thể không được đặt hoặc được kế thừa từ parent cgroup. Luôn xem cgroup hierarchy thực tế.

## 6. Tính heap budget trong container

### 6.1. Công thức tư duy

Một cách ước lượng ban đầu:

\[
\text{Container limit} \geq
\text{Heap budget} +
\text{Native/runtime budget} +
\text{Headroom}
\]

Do đó:

\[
\text{Heap budget} \leq
\text{Container limit} -
\text{Native/runtime budget} -
\text{Headroom}
\]

Đây là mô hình lập ngân sách, không phải công thức chính xác để dự báo RSS. Cần đo thực tế theo workload, collector, JDK và thư viện native.

### 6.2. Các thành phần ngoài heap

Dự trù riêng cho:

- Metaspace và compressed class space.
- Code cache.
- Thread stacks và số lượng thread.
- Direct byte buffers.
- JNI/native libraries.
- GC metadata/structures.
- Agent, profiler và instrumentation.
- Memory-mapped files.
- Runtime overhead và OS accounting.

### 6.3. Ví dụ tính toán

Giả sử container limit là 2 GiB. Đội vận hành ước lượng:

| Thành phần | Ngân sách minh họa |
|---|---:|
| Heap max | 1.1 GiB |
| Metaspace/code cache | 160 MiB |
| Thread stacks | 180 MiB |
| Direct/native buffers | 220 MiB |
| GC/JVM/native khác | 140 MiB |
| Headroom | 248 MiB |
| Tổng | 2 GiB |

Các số chỉ minh họa. Trong ứng dụng thực tế, direct buffer hoặc native library có thể tăng đột biến; thread stack phụ thuộc số lượng thread và stack size. Phải đo và điều chỉnh.

### 6.4. Chọn MaxRAMPercentage

Nếu memory base là 2 GiB và heap budget mục tiêu khoảng 1.1 GiB, tỷ lệ thô là:

\[
\frac{1.1}{2.0}\times 100\% = 55\%
\]

Có thể thử `-XX:MaxRAMPercentage=55` trong staging/canary, nhưng phải kiểm tra heap max thực tế và memory footprint. Nếu ứng dụng cần nhiều native memory, tỷ lệ này có thể quá cao.

### 6.5. Đừng lấy toàn bộ phần còn lại làm heap

Headroom bảo vệ hệ thống trước:

- Burst allocation.
- Native allocation tạm thời.
- Thread count tăng.
- GC metadata thay đổi.
- Log/agent/mmap.
- Page cache hoặc accounting behavior.
- Spike tải và sự khác biệt giữa các instance.

Không dùng 100% container limit làm tổng các ngân sách tĩnh; cần margin cho biến động.

## 7. Heap max, committed, used và RSS

### 7.1. Heap max

Heap max là giới hạn tối đa heap mà JVM có thể sử dụng. Giá trị này thường liên quan Xmx hoặc kết quả sizing theo MaxRAMPercentage.

### 7.2. Heap committed

Committed heap là phần heap JVM đã commit để có thể sử dụng. Nó có thể thấp hơn heap max và tăng theo nhu cầu. Collector/runtime có thể có hành vi commit/uncommit khác nhau.

### 7.3. Heap used

Heap used là lượng heap đang được object sử dụng tại thời điểm đo. Nó biến động theo allocation và GC. Heap used thấp không có nghĩa RSS thấp.

### 7.4. RSS và cgroup memory

RSS phản ánh các trang memory resident của process theo định nghĩa OS. Cgroup memory accounting có thể bao gồm thêm các loại memory khác tùy kernel/configuration. RSS không bằng heap used và cũng không luôn bằng memory.current.

Một process có thể có:
- Heap used 500 MiB.
- Heap committed 900 MiB.
- RSS 1.4 GiB.
- Cgroup memory.current 1.7 GiB.

Các con số minh họa này cho thấy native memory và accounting khác nhau có thể chiếm phần đáng kể.

### 7.5. Đo nhiều nguồn cùng lúc

Để hiểu memory pressure, đối chiếu:

- Java heap metrics/JMX.
- JVM flags và heap sizing.
- NMT nếu đã bật.
- Process RSS/PSS.
- cgroup memory.current/limit/events.
- Direct buffer pool metrics.
- Thread count.
- GC log/JFR.
- Container OOM events.

Một nguồn riêng lẻ không đủ để xác định toàn bộ footprint.

## 8. Kiểm tra cấu hình hiệu lực của JVM

### 8.1. Xem flags của một lần chạy thử

Có thể xem flag ergonomics khi khởi chạy một JVM mới:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Để xem các flag liên quan:

~~~bash
java -XX:+PrintFlagsFinal -version 2>&1 | grep -E 'InitialRAMPercentage|MaxRAMPercentage|MinRAMPercentage|MaxRAM|UseContainerSupport|InitialHeapSize|MaxHeapSize'
~~~

Đây là cấu hình của process vừa được tạo để in flags, không tự động chứng minh process production đang chạy có cùng cấu hình.

### 8.2. Xem flags của process đang chạy

Dùng `jcmd` vào đúng PID:

~~~bash
jcmd <pid> VM.flags -all
~~~

Tùy JDK, command có thể hiển thị giá trị flag, nguồn/loại giá trị và thông tin ergonomics. Tra help của target:

~~~bash
jcmd <pid> help VM.flags
~~~

Nếu attach bị disable hoặc không có quyền, cần dùng startup configuration, process metadata và telemetry khác; không giả định có thể đọc live flags bằng jcmd.

### 8.3. Xem command line thực tế

~~~bash
jcmd <pid> VM.command_line
~~~

Output có thể chứa secret nếu credential bị truyền qua argument. Không paste nguyên output vào ticket hoặc log chia sẻ khi chưa review.

Ngoài ra, xem manifest, entrypoint và service configuration để tìm nguồn của các option được inject. Command line thực tế là bằng chứng quan trọng hơn giá trị trong file cấu hình chưa chắc được áp dụng.

### 8.4. Xem thông tin VM

~~~bash
jcmd <pid> VM.info
~~~

Output có thể bao gồm thông tin runtime, heap, container hoặc hệ thống tùy phiên bản. Dùng command này để bổ sung bối cảnh, không thay thế việc đọc cgroup và flags riêng.

### 8.5. Xem container system settings

Một số JDK hỗ trợ:

~~~bash
java -XshowSettings:system -version
~~~

Lệnh này chạy một JVM mới và in system/container settings mà runtime nhận diện. Nó hữu ích để kiểm tra JDK build trong cùng image, nhưng vẫn cần xác minh process thực tế có cùng environment, cgroup và startup flags.

### 8.6. Xác nhận heap max qua MXBean

Trong ứng dụng Java có thể xem:

~~~java
long maxHeap = Runtime.getRuntime().maxMemory();
long totalHeap = Runtime.getRuntime().totalMemory();
long freeHeap = Runtime.getRuntime().freeMemory();

System.out.printf(
    "max=%d MiB, committed=%d MiB, free-in-committed=%d MiB%n",
    maxHeap / (1024 * 1024),
    totalHeap / (1024 * 1024),
    freeHeap / (1024 * 1024)
);
~~~

`maxMemory()` thường phản ánh maximum heap mà runtime cung cấp cho ứng dụng; `totalMemory()` là heap hiện được commit; `freeMemory()` là phần trống trong heap committed tại thời điểm gọi. Các giá trị có thể thay đổi ngay sau khi đọc.

### 8.7. Giá trị flag và kết quả runtime là hai bằng chứng bổ sung

Một flag percentage cho biết quy tắc sizing. `Runtime.maxMemory()` cho biết maximum heap runtime báo cho ứng dụng. Cgroup limit cho biết giới hạn bên ngoài. Cần cả ba để xác minh heap có nằm trong ngân sách container không.

## 9. Quy trình kiểm tra trong Kubernetes/container

### Bước 1 — Xác nhận resource limit

Đọc manifest/Helm values đã triển khai và kiểm tra cấu hình thực tế của pod/container. Không chỉ đọc file chart vì giá trị cuối có thể bị override bởi deployment/namespace policy.

### Bước 2 — Xác định cgroup version và path

Đọc `/proc/self/cgroup` và `/proc/self/mountinfo`; xác định memory controller path. Trên cgroup v2, kiểm tra `memory.max`; trên v1, kiểm tra `memory.limit_in_bytes`.

### Bước 3 — Xác minh JVM nhận container support

Kiểm tra JDK vendor/version, UseContainerSupport và container system settings. Đảm bảo process thực tế chạy trên nền tảng có hỗ trợ.

### Bước 4 — Xem command line và flags

Xác định có `-Xms`, `-Xmx`, `MaxRAM`, `InitialRAMPercentage` hoặc `MaxRAMPercentage` nào được truyền. Kiểm tra cả biến môi trường và entrypoint.

### Bước 5 — Đo max heap runtime

Dùng `Runtime.maxMemory()` hoặc công cụ attach được phép. So sánh với heap budget mong muốn.

### Bước 6 — Đo native/container usage

Theo dõi RSS, cgroup memory.current, direct buffer, thread count, NMT và GC metadata. Đảm bảo còn headroom.

### Bước 7 — Kiểm tra khi tải tăng

Theo dõi memory usage qua startup, warm-up, peak traffic, batch và GC cycle. Một lần đọc lúc startup không đủ để xác nhận capacity.

### Bước 8 — Ghi nhận cấu hình đã xác minh

Ghi JDK, image digest/version, container limit, cgroup version, startup flags, effective MaxHeap, RSS peak và cgroup peak.

## 10. Ví dụ cấu hình và diễn giải

### 10.1. Dùng phần trăm cho container 2 GiB

~~~bash
java \
  -XX:+UseContainerSupport \
  -XX:InitialRAMPercentage=20 \
  -XX:MaxRAMPercentage=55 \
  -jar app.jar
~~~

Nếu JVM nhận memory base 2 GiB, phép tính sơ bộ cho initial heap khoảng 410 MiB và max heap khoảng 1.1 GiB. Giá trị thực tế phải được kiểm tra sau khi JVM khởi động.

### 10.2. Xmx override MaxRAMPercentage

~~~bash
java \
  -XX:+UseContainerSupport \
  -XX:MaxRAMPercentage=70 \
  -Xmx900m \
  -jar app.jar
~~~

Trong trường hợp có Xmx tường minh, heap max được giới hạn theo Xmx; không lấy 70% container limit rồi cộng thêm 900 MiB. Hãy xem flags hiệu lực và Runtime.maxMemory để xác nhận.

### 10.3. Xms override InitialRAMPercentage

~~~bash
java \
  -XX:InitialRAMPercentage=30 \
  -Xms512m \
  -XX:MaxRAMPercentage=60 \
  -jar app.jar
~~~

Xms đặt initial/minimum heap tường minh. InitialRAMPercentage không còn là yếu tố quyết định initial heap trong trường hợp này. MaxRAMPercentage vẫn có thể quyết định max nếu không có Xmx.

### 10.4. MaxRAM làm memory base

~~~bash
java \
  -XX:MaxRAM=3g \
  -XX:InitialRAMPercentage=15 \
  -XX:MaxRAMPercentage=50 \
  -jar app.jar
~~~

Cấu hình này giới hạn memory base cho sizing theo MaxRAM ở mức 3 GiB theo semantics của JDK. Phép tính thô cho initial 450 MiB và maximum 1.5 GiB, trước các điều chỉnh runtime. Không dùng MaxRAM để che một container limit thực tế nhỏ hơn; phải bảo đảm heap và native budget nằm trong cgroup limit.

### 10.5. Heap quá lớn so với container

Giả sử container limit 1 GiB nhưng heap max hiệu lực 900 MiB. Phần còn lại chỉ khoảng 124 MiB cho metaspace, code cache, stacks, direct buffers, native libraries, GC structures và headroom. Đây là cấu hình có nguy cơ cao nếu ứng dụng có nhiều thread hoặc direct buffer.

Hướng xử lý:

1. Xác minh JVM có nhận đúng 1 GiB limit không.
2. Xem vì sao Xmx/MaxRAMPercentage tạo ra 900 MiB.
3. Ước lượng native footprint thực tế.
4. Giảm heap max hoặc tăng container limit theo nhu cầu.
5. Load test và theo dõi cgroup memory peak.

### 10.6. Heap thấp nhưng container vẫn OOM

Nếu heap used thấp mà container bị OOM:

- Kiểm tra direct buffer pool.
- Kiểm tra thread count và stack.
- Kiểm tra metaspace/code cache.
- Kiểm tra JNI/native libraries.
- Kiểm tra mmap và memory accounting.
- Xem NMT diff nếu NMT đã được bật.
- Kiểm tra cgroup memory.events và kernel/container OOM logs.

Không tăng Xmx khi chưa biết phần memory nào tăng. Tăng Xmx có thể làm tình trạng tệ hơn.

## 11. Native Memory Tracking và đối chiếu

### 11.1. NMT là gì?

Native Memory Tracking (NMT) giúp HotSpot theo dõi một số nhóm native memory do JVM quản lý. Nó có thể cung cấp category như Java Heap, Class, Thread, Code, GC và Internal tùy phiên bản.

NMT không theo dõi hoàn hảo mọi allocation native của mọi thư viện bên thứ ba, và không đồng nghĩa tổng RSS. Cần kết hợp OS/container metrics.

### 11.2. Bật NMT

NMT thường cần được bật lúc JVM khởi động:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Mức detail có thể có overhead lớn hơn:

~~~bash
-XX:NativeMemoryTracking=detail
~~~

Chỉ bật mức phù hợp với mục tiêu và đánh giá overhead. Không giả định có thể bật NMT đầy đủ sau khi process đã chạy.

### 11.3. Xem summary

Nếu attach và command được hỗ trợ:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

Đọc help trước khi dùng. Có thể xem reserved/committed theo category. Reserved không đồng nghĩa toàn bộ đã resident hoặc đã tính như RSS.

### 11.4. So sánh baseline

Một số workflow NMT hỗ trợ baseline và diff:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
~~~

Cú pháp cụ thể phải được xác minh trên target. Diff giúp thấy category nào tăng giữa hai thời điểm, nhưng không thay thế cgroup accounting.

### 11.5. Ghép NMT với cgroup

Nếu NMT category Thread tăng cùng thread count, stack/native footprint có thể là hướng điều tra. Nếu cgroup memory tăng nhưng NMT không giải thích được, xem direct native allocation ngoài HotSpot, mmap, page cache và accounting khác.

## 12. Chẩn đoán OOM và memory limit

### 12.1. Java heap space

`java.lang.OutOfMemoryError: Java heap space` nghĩa là JVM không thể cấp phát object trong heap theo điều kiện hiện tại. Heap có thể đã gần Xmx, nhưng cũng cần kiểm tra leak, allocation burst và live set.

### 12.2. Container OOM kill

Container có thể bị kernel OOM killer kết thúc khi cgroup memory vượt limit, ngay cả khi JVM chưa ném Java heap OOM. Process có thể biến mất mà không có stack trace Java.

Kiểm tra:

- cgroup `memory.events` trên v2.
- `memory.failcnt` trên v1.
- Kubernetes pod/container status và last termination reason.
- Kernel logs hoặc runtime events nếu có quyền.
- RSS/cgroup memory timeline.

### 12.3. Native memory allocation failure

Lỗi native allocation có thể xuất hiện khi process không thể cấp phát memory ngoài heap, ví dụ thread creation hoặc direct buffer. Heap còn trống không bảo đảm native allocation thành công.

### 12.4. Heap dump có thể thất bại khi container cạn memory/disk

Heap dump có thể cần thêm tài nguyên và dung lượng lưu trữ. Không khởi tạo dump trong tình trạng memory/disk đã sát giới hạn nếu chưa đánh giá tác động và có output storage phù hợp.

### 12.5. OOM do node pressure

Trong Kubernetes/Linux, container có thể bị kill do node memory pressure hoặc cgroup limit. Xem QoS, node pressure, OOM score và các workload cạnh tranh. Không quy mọi restart cho Xmx.

## 13. Các lỗi cấu hình thường gặp

### 13.1. JVM dùng host RAM thay vì container limit

Kiểm tra UseContainerSupport, JDK version/vendor, cgroup mount/namespace và runtime support. Xác minh system settings và MaxHeap thực tế.

### 13.2. Xmx override percentage

Tìm `-Xmx` trong command line, environment và entrypoint. Nếu có, điều chỉnh Xmx thay vì chỉ đổi MaxRAMPercentage.

### 13.3. Memory request bị nhầm thành limit

Đọc resource spec đã triển khai. Request và limit có mục đích khác nhau; không dùng request làm memory base nếu cgroup limit khác.

### 13.4. Container không có memory limit

Nếu cgroup báo `max` hoặc giá trị không giới hạn, JVM có thể dùng memory base rộng hơn mong muốn. Quyết định có nên đặt limit hoặc MaxRAM phải dựa trên deployment policy và capacity.

### 13.5. Dùng sai cgroup path

Cgroup namespace và mount hierarchy có thể khiến file limit không nằm ở path ví dụ. Dùng `/proc/self/cgroup` và `/proc/self/mountinfo` để xác định path thực tế.

### 13.6. JDK cũ không nhận diện cgroup v2 đúng cách

Container support phụ thuộc JDK update và vendor. Một build cũ có thể không đọc đúng cgroup v2 hoặc không hỗ trợ đầy đủ. Xác minh release notes và thử trên image thực tế; cân nhắc nâng JDK thay vì giả định flag đã giải quyết.

### 13.7. Heap max hợp lý nhưng native budget thiếu

Đo NMT, direct buffers, thread count và RSS. Giảm heap percentage hoặc điều chỉnh container limit theo workload. Không chỉ dựa vào heap metrics.

### 13.8. Flags từ nhiều nguồn xung đột

Kiểm tra `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, startup script, entrypoint và platform injection. Ghi lại command line cuối cùng.

### 13.9. Đọc flags của process mới thay vì process đích

`java -XX:+PrintFlagsFinal -version` tạo JVM mới. Để biết process đang chạy, dùng `jcmd <pid> VM.flags -all` nếu attach được hoặc một nguồn runtime telemetry đáng tin cậy.

### 13.10. Tăng MaxRAMPercentage để chữa OOM

Nếu OOM do cgroup limit hoặc native memory, tăng heap có thể làm container bị kill sớm hơn. Xác định loại OOM và memory category trước khi điều chỉnh.

## 14. Runbook xác minh heap theo container

1. Ghi service, pod/container, image digest và JDK vendor/version.
2. Đọc memory request/limit của cấu hình đã triển khai.
3. Xác định cgroup v1/v2 và path của memory controller.
4. Đọc cgroup hard limit, current usage và event counters.
5. Kiểm tra UseContainerSupport và các flags liên quan.
6. Kiểm tra command line thực tế, bao gồm Xms/Xmx/MaxRAM/percentage flags.
7. Đọc VM.flags hoặc Runtime.maxMemory từ đúng process.
8. So sánh maximum heap với native/runtime budget.
9. Đo RSS, cgroup memory, NMT và direct buffers dưới tải.
10. Kiểm tra peak memory trong startup, warm-up và peak traffic.
11. Điều chỉnh percentage/Xmx hoặc container limit dựa trên số đo.
12. Chạy load test và xác minh OOM/latency/GC sau thay đổi.
13. Lưu cấu hình đã xác minh cùng số liệu peak và margin.

## 15. Mẫu bảng xác minh

| Thuộc tính | Giá trị cần ghi |
|---|---|
| JDK vendor/version/build | Runtime thực tế |
| Container image | Tag/digest |
| Container memory request | Giá trị đã triển khai |
| Container memory limit | Giá trị cgroup thực tế |
| cgroup version/path | v1/v2 và mount path |
| UseContainerSupport | true/false và nguồn flag |
| MaxRAM | Giá trị hiệu lực |
| InitialRAMPercentage | Giá trị hiệu lực |
| MaxRAMPercentage | Giá trị hiệu lực |
| Xms/Xmx | Giá trị tường minh nếu có |
| Runtime.maxMemory | Maximum heap runtime báo |
| Heap committed/used | Số liệu theo thời điểm |
| RSS/PSS | OS process memory |
| cgroup memory.current | Memory accounting |
| NMT categories | Heap/Class/Thread/Code/GC/Other |
| Peak memory | Trong load test/production window |
| Headroom | Limit trừ peak usage |
| OOM events | Kernel/cgroup/container |
| Kết luận | Cấu hình có nằm trong budget không |

## 16. Checklist trước khi triển khai

- [ ] JDK vendor/version hỗ trợ container detection cần thiết.
- [ ] UseContainerSupport có trạng thái đúng như mong đợi.
- [ ] Container memory limit đã được xác nhận từ cgroup.
- [ ] Đã phân biệt memory request và memory limit.
- [ ] Đã kiểm tra cgroup v1/v2 và namespace/path.
- [ ] Không có Xms/Xmx override ngoài dự kiến.
- [ ] MaxRAM/percentage flags được kiểm tra trên process thực tế.
- [ ] Runtime.maxMemory phù hợp với heap budget.
- [ ] Native memory, stacks, direct buffers và metaspace có ngân sách.
- [ ] Có headroom cho peak và biến động.
- [ ] Đã đo RSS/cgroup memory dưới tải đại diện.
- [ ] Đã kiểm tra OOM events và GC behavior.
- [ ] Cấu hình đã được thử trên canary/staging.
- [ ] Có số liệu baseline và rollback plan.

## 17. Những nhầm lẫn cần tránh

1. **Cho rằng MaxRAMPercentage là phần trăm của container limit trong mọi môi trường.** Chỉ đúng khi JVM nhận đúng memory base theo container/runtime semantics.
2. **Cho rằng heap chiếm toàn bộ memory container.** JVM còn native memory, metaspace, code cache, stacks và buffers.
3. **Cho rằng MaxRAMPercentage đặt heap used.** Nó tham gia tính maximum heap, không đặt mức sử dụng thực tế.
4. **Cho rằng InitialRAMPercentage là heap max.** Nó dùng cho initial heap sizing.
5. **Cho rằng MinRAMPercentage là minimum heap.** Tên flag dễ gây hiểu nhầm; nó liên quan sizing maximum heap ở trường hợp RAM nhỏ theo quy tắc JVM.
6. **Cho rằng Xmx và MaxRAMPercentage cộng dồn.** Xmx tường minh thường quyết định maximum heap thay cho percentage sizing.
7. **Cho rằng Xms và InitialRAMPercentage cùng điều khiển initial heap.** Xms tường minh override cơ chế tính initial theo tỷ lệ.
8. **Cho rằng UseContainerSupport bật giống nhau trên mọi JDK 8.** Backport và vendor update khác nhau.
9. **Cho rằng Kubernetes request là memory limit.** Request và limit có vai trò khác nhau.
10. **Cho rằng host còn RAM nên container không thể OOM.** Cgroup limit có thể thấp hơn nhiều.
11. **Cho rằng heap used thấp nghĩa process memory thấp.** Native memory và cgroup accounting có thể chiếm phần lớn.
12. **Cho rằng RSS bằng heap committed.** Hai đại lượng có định nghĩa khác nhau.
13. **Cho rằng Java heap OOM và cgroup OOM kill là cùng một lỗi.** Một lỗi do heap allocation, lỗi kia do memory controller/OS.
14. **Cho rằng PrintFlagsFinal của JVM mới phản ánh process production.** Cần kiểm tra đúng PID.
15. **Cho rằng NMT giải thích toàn bộ RSS.** Native allocation của thư viện và OS accounting có thể nằm ngoài NMT.
16. **Cho rằng MaxRAM luôn cần đặt trong container.** Trước tiên xác minh container support và memory base.
17. **Cho rằng tăng heap percentage luôn cải thiện hiệu năng.** Nó có thể làm thiếu native headroom và tăng rủi ro OOM.
18. **Cho rằng giảm heap luôn giải quyết container OOM.** Cần xác định native/other memory growth và workload.
19. **Cho rằng một lần đo startup đủ xác nhận sizing.** Peak traffic, batch và thread growth có thể làm memory footprint tăng.
20. **Cho rằng flag đã có trong manifest thì chắc chắn có hiệu lực.** Phải xác minh command line, flags runtime và memory limit thực tế.

## Kết luận

Heap theo tỷ lệ giúp JVM thích ứng với kích thước container, nhưng chỉ khi memory base mà JVM nhận diện đúng và các override được hiểu rõ. `InitialRAMPercentage` điều khiển initial heap sizing, `MaxRAMPercentage` điều khiển maximum heap sizing theo RAM base, còn `MinRAMPercentage` có semantics riêng cho trường hợp memory nhỏ. `UseContainerSupport` cho phép HotSpot nhận diện container constraints trên nền tảng/JDK được hỗ trợ; `-Xms` và `-Xmx` có thể thay thế sizing theo tỷ lệ tương ứng.

Để xác minh cấu hình hiệu lực, phải đối chiếu JDK/version, container limit trong cgroup, startup command line, live JVM flags và `Runtime.maxMemory()`. Sau đó so sánh heap max với native/runtime budget gồm metaspace, code cache, thread stacks, direct buffers, JNI, GC structures và headroom.

Một cấu hình an toàn không chỉ tránh Java heap OOM mà còn giữ toàn bộ process trong cgroup limit khi tải tăng. Hãy đo RSS và cgroup memory dưới workload đại diện, theo dõi OOM events, kiểm tra NMT khi phù hợp và ghi lại cấu hình đã xác minh cùng peak/headroom.
