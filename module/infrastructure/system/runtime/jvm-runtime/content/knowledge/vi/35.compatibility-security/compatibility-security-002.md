# Đối chiếu cờ JVM, collector và các giá trị mặc định giữa phiên bản

## 1. Vì sao cần so sánh mặc định JVM khi đổi JDK?

Một ứng dụng có thể chạy cùng một bộ JVM flags trên hai JDK nhưng nhận được hành vi khác. JDK mới có thể thay đổi giá trị mặc định, cách JVM tự chọn cấu hình theo CPU/heap, collector mặc định, số worker thread, heap sizing hoặc cách diễn giải một flag. Một số flag bị deprecated, đổi tên, trở thành obsolete hoặc bị xóa.

Vì vậy, khi nâng JDK, cần so sánh **cấu hình thực tế mà JVM sử dụng**, không chỉ so sánh danh sách flags trong script khởi động. Các mục tiêu gồm:

- Xác định flag nào do ứng dụng chủ động đặt và flag nào do JVM chọn bằng ergonomics.
- Phát hiện thay đổi default giữa JDK/vendor/build.
- Xác minh collector đang chạy và các tham số GC liên quan.
- Kiểm tra heap, native memory, CPU count và thread pool trong đúng container limits.
- Phân loại flag cũ thành giữ lại, thay thế, bỏ hoặc kiểm thử thêm.
- Đo startup, GC pause, throughput, CPU và memory để xác nhận tác động.

Trong phạm vi RUNTIME_JVM_RUNTIME, đây là một phần của việc giải thích hành vi runtime: cùng bytecode có thể có startup, GC và JIT behavior khác khi môi trường JVM thay đổi.

## 2. Ba loại giá trị cần phân biệt

Không phải con số xuất hiện trong output JVM nào cũng là “default” theo cùng nghĩa.

### 2.1. Giá trị mặc định của flag

Đây là giá trị nền được định nghĩa bởi implementation/build khi người vận hành không truyền override. Giá trị có thể khác theo JDK release, vendor, OS, architecture hoặc build configuration.

### 2.2. Giá trị do ergonomics chọn

HotSpot có thể tính giá trị dựa trên tài nguyên và mục tiêu runtime:

- Số CPU mà JVM nhìn thấy.
- Memory vật lý hoặc memory limit của container.
- Kích thước heap tối đa.
- Loại máy/server-class configuration.
- Collector được chọn.
- Số compiler/GC worker thread.

Ví dụ, `ParallelGCThreads` có thể được JVM tính từ số CPU khả dụng. Giá trị này không nhất thiết là hằng số giống nhau trên mọi máy.

### 2.3. Giá trị được người vận hành override

Command line, environment variables hoặc launcher có thể ghi đè mặc định:

- `-Xms`, `-Xmx`.
- `-XX:+UseG1GC`.
- `-XX:MaxRAMPercentage=...`.
- `-XX:ActiveProcessorCount=...`.
- `-Dproperty=value`.

Khi so sánh hai môi trường, phải biết flag đến từ command line, environment, launcher, container platform hay ergonomics. Nếu không, rất dễ quy nhầm thay đổi cấu hình cho JDK.

## 3. Phân loại JVM options

| Nhóm | Ví dụ | Mục đích |
|---|---|---|
| Standard launcher options | `-cp`, `-jar`, `-m`, `-version` | Chọn cách khởi chạy và class/module path |
| `-X` options | `-Xms`, `-Xmx`, `-Xss`, `-Xint` | Tùy chọn launcher/VM thường dùng |
| `-XX` options | `-XX:+UseG1GC`, `-XX:MaxRAMPercentage=70` | Điều khiển implementation của VM |
| System properties | `-Dfile.encoding=UTF-8` | Cấp property cho Java application |
| Environment variables | `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS` | Cấp options từ môi trường/launcher |
| Diagnostic options | `-XX:+UnlockDiagnosticVMOptions` và flags chẩn đoán | Hỗ trợ quan sát/điều tra |
| Experimental options | Một số flags thử nghiệm của VM | Tính năng cần bật theo chính sách của JDK |

Các nhóm không có cùng cam kết tương thích. Standard options có contract công khai rõ hơn; nhiều `-XX` flags là implementation-specific và có thể đổi giữa release/vendor.

### 3.1. Cú pháp boolean và numeric

Flag boolean thường có dạng:

~~~bash
-XX:+UseG1GC
-XX:-UseG1GC
~~~

Dấu `+` bật, dấu `-` tắt. Flag numeric hoặc string thường có dạng:

~~~bash
-XX:MaxRAMPercentage=70
-XX:MaxGCPauseMillis=200
-XX:HeapDumpPath=/var/dumps
~~~

Tên và đơn vị cần được kiểm tra bằng tài liệu của đúng JDK. Một flag có thể nhận đơn vị byte, millisecond, phần trăm hoặc giá trị enum.

### 3.2. Product, diagnostic và experimental

HotSpot phân loại flags theo mức hỗ trợ. Một số flags có sẵn trong cấu hình thường; một số diagnostic hoặc experimental cần bật quyền truy cập trước.

Ví dụ:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintFlagsFinal -version
~~~

Không thêm `UnlockDiagnosticVMOptions` hoặc `UnlockExperimentalVMOptions` chỉ để làm mọi flag cũ được chấp nhận. Trước tiên xác định flag đó có cần thiết không và có hỗ trợ trong JDK mục tiêu không.

## 4. Đọc giá trị flag thực tế

HotSpot cung cấp một số cách xem cấu hình của JVM.

### 4.1. `-XX:+PrintFlagsFinal`

Lệnh:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

In ra danh sách flags và giá trị cuối cùng sau khi JVM xử lý các thiết lập. Output có thể cho biết kiểu flag, giá trị và nguồn/nhãn liên quan tùy JDK.

Lọc các flags quan trọng trên Linux:

~~~bash
java -XX:+PrintFlagsFinal -version 2>&1 \
  | grep -E 'Use.*GC|MaxHeapSize|InitialHeapSize|MaxRAMPercentage|ParallelGCThreads|ConcGCThreads|ActiveProcessorCount'
~~~

Trên PowerShell:

~~~powershell
java -XX:+PrintFlagsFinal -version 2>&1 |
  Select-String 'Use.*GC|MaxHeapSize|InitialHeapSize|MaxRAMPercentage|ParallelGCThreads|ConcGCThreads|ActiveProcessorCount'
~~~

Chạy cùng lệnh trên từng JDK binary. Lưu output nguyên gốc cùng `java -version`, OS, architecture và container limits.

### 4.2. `jcmd` với process đang chạy

Để kiểm tra JVM đang phục vụ traffic, dùng PID của process:

~~~bash
jcmd 18420 VM.version
jcmd 18420 VM.command_line
jcmd 18420 VM.flags -all
jcmd 18420 VM.info
~~~

Các lệnh giúp xác định:

- JDK/runtime version của process.
- Command line và arguments đã nhận.
- Giá trị flags hiện tại.
- Thông tin VM, heap, collector và môi trường mà VM báo cáo.

Thay `18420` bằng PID thực tế. Quyền attach, user, PID namespace và container boundary có thể ảnh hưởng khả năng chạy `jcmd`.

### 4.3. `-XX:+PrintCommandLineFlags`

~~~bash
java -XX:+PrintCommandLineFlags -version
~~~

Tùy chọn này in các flags liên quan đến command line và lựa chọn ergonomics mà JVM báo cáo trong quá trình khởi động. Nó hữu ích để xem JVM đã tự chọn những tham số nào, nhưng không thay thế danh sách đầy đủ từ `PrintFlagsFinal` hoặc `jcmd VM.flags -all`.

### 4.4. Đọc nguồn của flag

Khi so sánh, ghi rõ flag đến từ đâu:

| Nguồn | Ý nghĩa |
|---|---|
| Default/build | Giá trị nền của JDK build |
| Ergonomic | JVM tính từ tài nguyên và policy |
| Command line | Được truyền trực tiếp khi khởi động |
| Environment/launcher | Được inject từ script hoặc biến môi trường |
| Management/diagnostic change | Được thay đổi trong runtime nếu flag hỗ trợ |

Đừng kết luận JDK đã đổi default nếu giá trị mới thực ra đến từ `JAVA_TOOL_OPTIONS` hoặc deployment manifest.

## 5. So sánh JDK trong điều kiện tương đương

Một bảng so sánh có ý nghĩa cần cố định các biến môi trường:

- Cùng JDK vendor nếu mục tiêu là đo thay đổi theo release.
- Ghi chính xác feature version, update, build number và runtime image.
- Cùng OS distribution, kernel và CPU architecture.
- Cùng container CPU/memory requests và limits.
- Cùng application artifact, dependency và classpath/module path.
- Cùng environment variables và JVM arguments.
- Cùng workload, warm-up, traffic mix và data set.

Nếu thay đồng thời JDK vendor, OS image, CPU architecture và collector, sẽ khó xác định yếu tố gây ra khác biệt.

### 5.1. Ma trận baseline

| Thuộc tính | JDK hiện tại | JDK mục tiêu |
|---|---|---|
| Vendor/build | Ghi chính xác | Ghi chính xác |
| Java version | Ghi output `java -version` | Ghi output `java -version` |
| OS/architecture | Cố định | Cố định |
| Container CPU/memory | Cố định | Cố định |
| Collector thực tế | Đo bằng flags/log | Đo bằng flags/log |
| Heap initial/max | Đo giá trị cuối | Đo giá trị cuối |
| GC worker threads | Đo giá trị cuối | Đo giá trị cuối |
| JVM flags origin | Default/ergonomic/override | Default/ergonomic/override |
| Startup/GC/throughput | Baseline | Kết quả so sánh |

Lưu cả raw output lẫn bản diff đã chuẩn hóa. Không chỉ copy vài flag mà cho là toàn bộ cấu hình.

## 6. Collector mặc định và các thay đổi giữa JDK

Collector quyết định cách JVM thu hồi heap, phối hợp thread ứng dụng và GC thread, cũng như trade-off giữa throughput, pause time và memory overhead.

### 6.1. Default collector không phải quy tắc bất biến

Trong HotSpot, lựa chọn collector mặc định phụ thuộc release và ergonomics. Một mốc lịch sử quan trọng: với cấu hình server-class, Parallel GC là lựa chọn phổ biến ở các JDK cũ; từ JDK 9, G1 trở thành collector mặc định cho server-class configurations trong HotSpot.

Điều này không có nghĩa mọi JVM của mọi vendor, OS và loại máy đều luôn chọn G1. Máy nhỏ, cấu hình đặc biệt, flags người dùng hoặc vendor build có thể làm lựa chọn khác đi.

Hãy xác minh bằng flags thực tế và GC startup log, thay vì dựa vào kiến thức “mặc định của Java” không gắn với phiên bản/build cụ thể.

### 6.2. Các collector phổ biến

| Collector | Flag HotSpot thường dùng | Đặc điểm chính |
|---|---|---|
| Serial | `-XX:+UseSerialGC` | GC đơn luồng; phù hợp ứng dụng nhỏ hoặc môi trường ít CPU |
| Parallel | `-XX:+UseParallelGC` | Ưu tiên throughput; pause có thể dài hơn |
| G1 | `-XX:+UseG1GC` | Chia heap thành region, cân bằng throughput và pause mục tiêu |
| ZGC | `-XX:+UseZGC` | Collector concurrent, hướng tới pause ngắn; cần xét CPU/memory overhead |
| Shenandoah | `-XX:+UseShenandoahGC` | Concurrent compaction/evacuation với pause ngắn; availability phụ thuộc vendor/build |
| Epsilon | `-XX:+UseEpsilonGC` | No-op collector cho workload/test đặc biệt; không thu hồi object đã chết |

Không phải mọi collector đều có trong mọi JDK build. Kiểm tra `java -XX:+PrintFlagsFinal -version`, `java -XX:+PrintCommandLineFlags -version` và tài liệu vendor. Epsilon không phù hợp service thông thường vì heap sẽ tăng cho tới khi hết dung lượng.

### 6.3. Chọn collector theo workload

- Batch tính toán nặng có thể ưu tiên throughput và chấp nhận pause dài hơn.
- API cần tail latency thấp có thể cần đánh giá G1, ZGC hoặc Shenandoah.
- Ứng dụng nhỏ với một vài CPU có thể phù hợp Serial.
- Workload có allocation rate cao cần đo concurrent GC CPU và memory headroom.

Không chọn collector chỉ vì tên gọi hoặc một benchmark tổng hợp. Đo pause distribution, p95/p99 latency, throughput, CPU và peak memory với workload thực.

## 7. G1, ZGC và các tham số collector

### 7.1. G1

G1 chia heap thành các region và ưu tiên thu gom các region mang lại nhiều reclaimed space. Nó hướng tới pause-time goal nhưng không bảo đảm mọi pause đều thấp hơn con số yêu cầu.

Các flags thường được xem xét:

- `-XX:MaxGCPauseMillis`: mục tiêu pause để collector dùng trong heuristic.
- `-XX:InitiatingHeapOccupancyPercent`: ngưỡng liên quan khởi động concurrent cycle trong cấu hình tương ứng.
- `-XX:G1ReservePercent`: phần reserve để hỗ trợ evacuation.
- `-XX:ParallelGCThreads`: số worker cho một số pha GC song song.
- `-XX:ConcGCThreads`: số worker cho pha concurrent theo cấu hình.

Ý nghĩa chi tiết, default và khả năng tự điều chỉnh phụ thuộc JDK. Đừng đặt `MaxGCPauseMillis` bằng SLO rồi giả định JVM sẽ luôn đạt; đây là mục tiêu điều khiển, không phải deadline cứng.

### 7.2. ZGC

ZGC thực hiện phần lớn công việc nặng đồng thời với ứng dụng để giảm pause. Đổi lại, nó cần CPU cho concurrent work và có thể cần headroom heap để xử lý allocation trong lúc GC chạy.

Giữa các JDK, ZGC có thể thay đổi implementation mode, generation support, flags và default. Ví dụ, cơ chế generational ZGC được phát triển qua các release và trở thành hướng mặc định trong các JDK mới hơn; không nên sao chép flags generational từ một JDK cũ mà không kiểm tra chúng còn được hỗ trợ hay đã trở thành mặc định.

Kiểm tra flags và tài liệu của đúng release trước khi sử dụng các tùy chọn liên quan generation.

### 7.3. Shenandoah và vendor availability

Shenandoah có trong một số JDK distribution nhưng không phải mọi vendor/build đều cung cấp. Cần kiểm tra ma trận hỗ trợ, backport và policy hỗ trợ của nhà cung cấp.

Khi đổi vendor, một flag collector hợp lệ ở build trước có thể không tồn tại ở build mới.

### 7.4. Đọc collector startup log

Unified logging của JDK 9+:

~~~bash
java -Xlog:gc=info,gc+init=info -version
~~~

Với ứng dụng:

~~~bash
java -Xlog:gc*,gc+heap=info,safepoint=info:file=gc.log:time,uptime,level,tags \
     -jar app.jar
~~~

Log khởi động có thể cho biết collector và cấu hình GC được khởi tạo. Log runtime cho thấy pause, concurrent phases, heap occupancy và safepoint.

Trên JDK 8, dùng các tùy chọn logging cũ như `-Xloggc`, `-XX:+PrintGCDetails` và `-XX:+PrintGCDateStamps`. Không trộn cú pháp unified logging của JDK 9+ vào command line JDK 8.

## 8. Heap sizing và container ergonomics

### 8.1. `-Xms` và `-Xmx`

- `-Xms` đặt initial heap size.
- `-Xmx` đặt maximum heap size.

Nếu không chỉ định, JVM có thể tính heap dựa trên memory khả dụng và policy của runtime. Giá trị cuối còn phụ thuộc container awareness và các percentage flags.

Không so sánh `MaxHeapSize` giữa hai JDK nếu container memory limit khác nhau.

### 8.2. RAM percentage flags

HotSpot có các flags như:

- `-XX:InitialRAMPercentage`.
- `-XX:MinRAMPercentage`.
- `-XX:MaxRAMPercentage`.
- `-XX:MaxRAM`.

Chúng ảnh hưởng cách JVM suy ra heap từ memory khả dụng. Ý nghĩa chính xác và giá trị mặc định cần đối chiếu theo JDK build; không dùng một con số mặc định trên blog làm chuẩn cho mọi vendor.

### 8.3. Container awareness

Trên Linux, các JDK HotSpot hiện đại có khả năng nhận diện giới hạn container/cgroup. Hỗ trợ và default được backport khác nhau giữa các update/vendor, đặc biệt với những bản JDK cũ.

Nếu JVM chỉ nhìn thấy RAM của host thay vì memory limit của container, nó có thể chọn heap quá lớn và bị container OOM kill. CPU count sai cũng có thể làm JVM tạo quá nhiều GC/compiler worker.

Kiểm tra:

~~~bash
java -XshowSettings:system -version
java -XX:+PrintFlagsFinal -version
~~~

Với process đang chạy:

~~~bash
jcmd 18420 VM.info
jcmd 18420 VM.flags -all
~~~

`-XshowSettings:system` có ở các JDK hỗ trợ; nếu không có, dùng `jcmd VM.info` và thông tin cgroup của container host.

### 8.4. CPU count và worker threads

`Runtime.availableProcessors()` và các quyết định ergonomic của JVM có thể phụ thuộc CPU quota/cpuset. `-XX:ActiveProcessorCount=N` cho phép override số processor mà JVM dùng cho một số quyết định runtime trên JDK hỗ trợ.

Không đặt flag này tùy tiện. Nếu khai báo quá cao, GC/JIT có thể cạnh tranh CPU; quá thấp có thể giảm parallelism và throughput. So sánh CPU throttling cùng GC worker count.

## 9. Các default khác cần kiểm tra

| Nhóm | Flags/ví dụ | Tác động |
|---|---|---|
| Heap | `InitialHeapSize`, `MaxHeapSize`, `MaxRAMPercentage` | Heap capacity và memory pressure |
| GC threads | `ParallelGCThreads`, `ConcGCThreads` | CPU dùng cho GC |
| Thread stack | `ThreadStackSize`, `-Xss` | Native memory và số thread có thể tạo |
| Metaspace | `MetaspaceSize`, `MaxMetaspaceSize` | Class metadata capacity |
| Direct memory | `MaxDirectMemorySize` | Native memory dùng bởi direct buffers |
| Code cache | `ReservedCodeCacheSize` | Bộ nhớ cho compiled code |
| Compressed references | `UseCompressedOops`, `UseCompressedClassPointers` | Object layout và memory footprint |
| JIT | `TieredCompilation`, `CICompilerCount` | Warm-up, compilation CPU và steady-state |
| Container | `UseContainerSupport`, `ActiveProcessorCount` | Nhận diện CPU/memory limit |
| Encoding/locale | System properties và runtime data | Tương thích file/protocol và format |

Không cần cố định mọi flag. Mục tiêu là nhận diện những default ảnh hưởng trực tiếp đến SLO hoặc tính đúng đắn, sau đó chỉ pin những giá trị cần kiểm soát.

### 9.1. Thread stack

`-Xss` đặt stack size cho Java thread theo cú pháp và đơn vị của launcher. Stack quá lớn làm native memory tăng theo số thread; quá nhỏ có thể gây `StackOverflowError` trong call depth lớn.

Virtual threads có mô hình stack khác platform threads; không suy ra chi phí memory của virtual thread từ `-Xss` theo cùng cách. Khi nâng JDK, kiểm tra loại thread ứng dụng thực sự dùng.

### 9.2. Metaspace và class loading

Metaspace chứa class metadata. Workload dùng nhiều class loader, proxy hoặc class generation có thể làm Metaspace tăng. `MaxMetaspaceSize` giới hạn phần này nhưng đặt quá thấp có thể gây `OutOfMemoryError: Metaspace`.

Default sizing và GC interaction có thể đổi giữa JDK. Theo dõi Metaspace used/committed và class unloading thay vì chỉ xem heap.

### 9.3. Direct memory và native memory

Direct buffers, JNI libraries, thread stacks, code cache và GC structures sử dụng native memory. `-Xmx` không phải giới hạn tổng memory của process.

Khi đổi JDK hoặc collector, native memory overhead có thể thay đổi. Đo RSS/PSS, Native Memory Tracking khi phù hợp, direct buffer pool và container memory pressure.

## 10. Flag deprecated, obsolete và removed

Một flag có thể trải qua vòng đời:

1. Được hỗ trợ bình thường.
2. Deprecated và có cảnh báo.
3. Obsolete/ignored hoặc không còn tác dụng trong một số cấu hình.
4. Bị xóa khỏi JDK.

Ví dụ nổi bật: CMS GC bị deprecated từ JDK 9 và bị loại bỏ khỏi HotSpot trong JDK 14. Flag `-XX:+UseConcMarkSweepGC` vì vậy không phải lựa chọn hợp lệ trên các HotSpot JDK mới đã loại CMS.

Khi thấy lỗi:

~~~text
Unrecognized VM option '...'
~~~

hoặc cảnh báo flag deprecated/obsolete:

- Xác định JDK nào phát ra thông báo.
- Kiểm tra flag trong tài liệu release notes và VM options của vendor.
- Tìm mục đích ban đầu của flag.
- Chọn flag thay thế chỉ khi có tương đương được hỗ trợ.
- Nếu default mới đã đáp ứng nhu cầu, bỏ flag cũ.
- Chạy benchmark và functional test sau thay đổi.

Không dùng `-XX:+IgnoreUnrecognizedVMOptions` để che giấu lỗi cấu hình trong production. Nó có thể khiến JVM khởi động với một phần tuning không được áp dụng, tạo khác biệt khó phát hiện.

### 10.1. Phân biệt deprecated và removed

Deprecated nghĩa là nhà cung cấp cảnh báo không nên tiếp tục dựa vào option/API; nó vẫn có thể hoạt động ở release hiện tại. Removed nghĩa là option/API không còn tồn tại. Không suy ra thời điểm bị xóa chỉ từ cảnh báo; tra cứu release notes đúng JDK.

### 10.2. Flag không được hỗ trợ giữa vendor

Các vendor có thể thêm collector, flag hoặc backport khác nhau. Flag có trong một distribution không nhất thiết có trong distribution khác cùng major version.

Lưu vendor/build trong baseline và test command line với đúng binary production. Không lấy danh sách flags từ một máy developer làm contract cho mọi môi trường.

## 11. Quy trình diff flags giữa hai JDK

### Bước 1: thu thập metadata

~~~bash
java -version
java -XX:+PrintCommandLineFlags -version
java -XX:+PrintFlagsFinal -version > flags-final.txt 2>&1
~~~

Thực hiện riêng bằng JDK cũ và JDK mới. Ghi lại OS, architecture, container CPU/memory limits và environment variables.

### Bước 2: thu thập từ process thực

~~~bash
jcmd 18420 VM.command_line
jcmd 18420 VM.flags -all
jcmd 18420 VM.info
~~~

Chạy trên từng process sau khi ứng dụng đã khởi động. Điều này giúp phát hiện flags được inject bởi launcher, environment hoặc orchestration.

### Bước 3: chuẩn hóa và diff

Tạo bảng với các cột:

| Flag | JDK cũ | JDK mới | Nguồn | Thay đổi | Quyết định |
|---|---|---|---|---|---|
| UseG1GC | Giá trị đo | Giá trị đo | Ergonomic/default | Có/không | Giữ/đo thêm |
| MaxHeapSize | Giá trị byte | Giá trị byte | Ergonomic/override | Delta | Xác minh |
| ParallelGCThreads | Giá trị đo | Giá trị đo | Ergonomic | Delta | Xác minh |
| MaxRAMPercentage | Giá trị đo | Giá trị đo | Default/override | Delta | Giữ/bỏ |
| ThreadStackSize | Giá trị đo | Giá trị đo | Default/override | Delta | Đánh giá memory |

Không diff văn bản thô rồi xem mọi khác biệt là vấn đề. Có flags nội bộ hoặc diagnostic không ảnh hưởng ứng dụng. Ưu tiên flags liên quan collector, heap, CPU/thread, JIT, class loading, native memory và security.

### Bước 4: phân loại từng thay đổi

- **Giữ:** flag vẫn được hỗ trợ và giá trị chủ động đặt là cần thiết.
- **Bỏ:** flag cũ trùng default hoặc không còn mục đích.
- **Thay thế:** flag đã deprecated/removed và có option thay thế chính thức.
- **Điều tra:** default thay đổi có thể ảnh hưởng SLO hoặc behavior.
- **Không dùng:** flag experimental/diagnostic không có nhu cầu vận hành.

### Bước 5: chạy cùng workload

So sánh startup, readiness, GC pause distribution, allocation rate, CPU, memory, throughput và p95/p99. Dùng cùng dataset, traffic profile, container limits và thời gian warm-up.

## 12. Ví dụ: so sánh JDK 8 và JDK 17/21

Giả sử service trước đây chạy HotSpot JDK 8 với flags:

~~~bash
java -Xms2g -Xmx2g \
     -XX:+UseParallelGC \
     -XX:ParallelGCThreads=8 \
     -XX:+PrintGCDetails \
     -XX:+PrintGCDateStamps \
     -Xloggc:/var/log/app/gc.log \
     -jar app.jar
~~~

Khi chuyển sang JDK 17 hoặc 21, không nên copy nguyên command line. Thực hiện:

1. Kiểm tra các flags còn tồn tại và semantics có đổi không.
2. Xác nhận collector mục tiêu: giữ Parallel nếu throughput là mục tiêu và benchmark chứng minh phù hợp, hoặc đánh giá G1/ZGC theo SLO.
3. Thay GC logging cũ bằng unified logging trên JDK 9+:

~~~bash
java -Xms2g -Xmx2g \
     -XX:+UseParallelGC \
     -Xlog:gc*,safepoint=info:file=/var/log/app/gc.log:time,uptime,level,tags \
     -jar app.jar
~~~

4. Kiểm tra heap 2 GiB có phù hợp container memory limit và native memory headroom không.
5. Đo số GC worker thực tế; bỏ `ParallelGCThreads=8` nếu ergonomics đã chọn giá trị phù hợp và không cần pin.
6. So sánh pause, CPU, throughput và tail latency.

JDK 8 và JDK 17/21 có thể khác default collector và logging mechanism. Ví dụ này minh họa phương pháp migration, không khẳng định cùng flags là tối ưu cho mọi service.

## 13. GC logging và JFR để xác nhận thay đổi

### 13.1. Unified GC logging

Trên JDK 9+:

~~~bash
java -Xlog:gc*,gc+heap=info,gc+ergo=debug,safepoint=info:file=gc.log:time,uptime,level,tags \
     -jar app.jar
~~~

Các tag và level có thể khác theo JDK. Bắt đầu bằng mức info; chỉ tăng debug khi điều tra một câu hỏi cụ thể vì log chi tiết có thể tăng overhead và dung lượng.

Trên JDK 8, cấu hình GC logging theo cú pháp cũ và giữ file log riêng để so sánh. Không dùng cùng một logging command line cho cả JDK 8 và JDK 17/21.

### 13.2. JFR

JFR giúp kiểm tra tác động ngoài GC:

- CPU execution samples.
- JIT compilation và compiler activity.
- Allocation và object lifetime.
- Thread scheduling/park/monitor contention.
- Class loading.
- File/network I/O.

Ví dụ khởi động recording trên JDK hỗ trợ:

~~~bash
java -XX:StartFlightRecording=name=jdk-compare,settings=profile,duration=180s,filename=run.jfr \
     -jar app.jar
~~~

Tạo summary:

~~~bash
jfr summary run.jfr
~~~

Dùng cùng recording settings khi so sánh. JFR event set và semantics có thể thay đổi theo JDK; ghi rõ JDK build và settings.

## 14. Tác động tới thread và JIT

Collector và ergonomic defaults ảnh hưởng số thread nền:

- GC worker threads.
- Concurrent GC threads.
- JIT compiler threads.
- Service/VM threads.
- Application platform threads.

Container CPU quota thay đổi có thể làm số thread do JVM tự chọn khác nhau. Nếu CPU throttling tăng, pause hoặc compilation time có thể xấu đi dù application code không đổi.

Các flags JIT như `TieredCompilation`, `TieredStopAtLevel` và `CICompilerCount` cũng có thể thay đổi theo JDK hoặc ergonomics. Không pin số compiler thread nếu chưa đo compiler queue, warm-up và CPU contention.

Với virtual threads, số virtual thread có thể lớn nhưng chúng được multiplex lên carrier platform threads. Cần phân biệt số logical thread với số OS thread và GC/JIT worker. Không dùng `-Xss` để suy ra toàn bộ footprint của virtual threads.

## 15. Checklist trước khi nâng JDK

### Metadata và cấu hình

- [ ] Ghi vendor, feature version, update/build, OS và architecture.
- [ ] Ghi CPU/memory limits của container.
- [ ] Thu `PrintFlagsFinal`, `PrintCommandLineFlags` và `jcmd VM.flags -all`.
- [ ] Thu command line và environment variables.
- [ ] Xác định collector đang thực sự chạy.

### Flags và runtime

- [ ] So sánh heap initial/max và RAM percentage flags.
- [ ] So sánh GC worker/concurrent thread counts.
- [ ] Kiểm tra thread stack, Metaspace, direct memory và code cache.
- [ ] Kiểm tra JIT/tiered compilation và CPU count.
- [ ] Rà soát flags deprecated, obsolete, removed hoặc vendor-specific.
- [ ] Xác minh container awareness và cgroup detection.

### Đo lường và rollout

- [ ] Thu GC log và JFR với settings có thể so sánh.
- [ ] Chạy cùng workload, data set và warm-up.
- [ ] So sánh startup, pause, throughput, p95/p99, CPU và memory.
- [ ] Canary trên production-like limits.
- [ ] Có ngưỡng rollback và command line đã được xác minh.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Một default áp dụng cho mọi JDK/vendor | Default phụ thuộc release, build, OS, architecture và ergonomics |
| Giá trị `PrintFlagsFinal` luôn là giá trị mặc định gốc | Nó phản ánh giá trị cuối; cần xem nguồn và override |
| Collector mặc định không bao giờ đổi | HotSpot đã có thay đổi default theo release và machine ergonomics |
| G1 đảm bảo mọi pause dưới `MaxGCPauseMillis` | Đây là pause-time goal, không phải hard guarantee |
| `-Xmx` là giới hạn tổng memory process | Native memory, thread stacks, Metaspace và direct buffers nằm ngoài heap |
| Container CPU/memory không ảnh hưởng JVM defaults | Container awareness có thể làm thay đổi heap và worker count |
| Flag cũ được JVM chấp nhận thì vẫn có tác dụng | Một số flags có thể deprecated, ignored hoặc obsolete |
| `IgnoreUnrecognizedVMOptions` giúp nâng JDK an toàn | Nó có thể che giấu việc tuning không được áp dụng |
| Cùng major JDK từ hai vendor có flags giống nhau | Vendor có thể khác collector/flags/backports |
| Chỉ cần diff flags là biết hiệu năng | Cần chạy workload và đo GC/JIT/CPU/memory/latency |

## 17. Tự kiểm tra kiến thức

1. Phân biệt default, ergonomic value và command-line override.
2. `PrintFlagsFinal`, `PrintCommandLineFlags` và `jcmd VM.flags -all` khác nhau ở mục đích nào?
3. Vì sao cần cố định CPU/memory limits khi so sánh hai JDK?
4. HotSpot thay đổi default collector cho server-class configurations ở mốc JDK nào?
5. Serial, Parallel, G1, ZGC và Shenandoah có trade-off gì?
6. Vì sao `MaxGCPauseMillis` không phải cam kết pause tối đa?
7. Container awareness ảnh hưởng heap và GC thread counts ra sao?
8. Những nhóm flags nào ảnh hưởng native memory ngoài heap?
9. Phân biệt deprecated, obsolete và removed flags.
10. Vì sao không nên dùng `IgnoreUnrecognizedVMOptions` để che lỗi migration?
11. Thiết kế quy trình diff flags và phân loại giữ/bỏ/thay thế/điều tra như thế nào?
12. Dùng GC log và JFR để chứng minh một thay đổi collector có lợi ra sao?

## 18. Ghi nhớ

Giá trị JVM thực tế là kết quả của JDK default, ergonomics và các override từ command line/environment. Khi đổi JDK, hãy ghi vendor/build, OS/architecture, container CPU/memory limits; thu `PrintFlagsFinal`, `PrintCommandLineFlags`, `jcmd VM.flags -all` và GC startup logs. Đối chiếu collector, heap sizing, GC/compiler threads, stack, Metaspace, direct memory và JIT. Rà soát flag deprecated/obsolete/removed thay vì bỏ qua cảnh báo. So sánh cùng workload bằng GC log, JFR, startup, pause distribution, throughput, p95/p99, CPU và memory. Chỉ giữ hoặc thay tuning khi có lý do đo được và có đường rollback.
