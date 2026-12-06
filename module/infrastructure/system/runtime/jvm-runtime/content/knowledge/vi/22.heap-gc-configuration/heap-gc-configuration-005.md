# GC ergonomics và các tham số nên để JVM tự điều chỉnh

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích GC ergonomics là cách JVM chọn cấu hình ban đầu và điều chỉnh một số tham số theo tài nguyên, workload và collector.
- Phân biệt giá trị mặc định, giá trị ergonomic được JVM tính toán và giá trị bị người vận hành ghi đè.
- Hiểu cách JVM xem xét memory limit, CPU availability, heap size và loại collector.
- Nhận diện những tham số thường nên để JVM tự điều chỉnh như số GC worker, kích thước region, young-generation sizing và các ngưỡng adaptive.
- Xác định khi nào cần đặt giới hạn rõ ràng cho heap, pause target hoặc CPU count.
- Tránh cấu hình heap vượt ngân sách bộ nhớ tiến trình khi còn Metaspace, thread stack, direct buffer, code cache và native memory.
- Kiểm tra cấu hình thực tế bằng `VM.flags`, `GC.heap_info`, GC log, safepoint log và JFR.
- Xây dựng quy trình tuning dựa trên mục tiêu latency/throughput và số liệu trước/sau thay vì sao chép một bộ flags.

## 1. GC ergonomics là gì?

GC ergonomics là tập hợp chính sách của JVM dùng để chọn và điều chỉnh cấu hình runtime dựa trên thông tin môi trường. Thay vì bắt người vận hành tự đặt mọi thông số, JVM có thể ước lượng:

- Heap tối đa và heap khởi tạo phù hợp với memory mà tiến trình được phép sử dụng.
- Collector mặc định phù hợp với loại runtime và mục tiêu chung.
- Số lượng GC worker dựa trên số CPU mà JVM nhìn thấy.
- Kích thước region, young-generation sizing và các ngưỡng nội bộ của collector.
- Thời điểm bắt đầu một số chu kỳ GC và cách phân bổ công việc giữa các pha.

Các giá trị này có thể thay đổi theo JDK version, vendor build, hệ điều hành, kiến trúc, container limit, command-line flags và trạng thái runtime. Vì vậy, không có một bộ giá trị mặc định duy nhất đúng cho mọi ứng dụng Java.

**Ergonomic value** là giá trị JVM tính toán hoặc lựa chọn tự động. **Explicit value** là giá trị người vận hành đặt bằng command-line flag hoặc cơ chế cấu hình tương ứng. Khi đặt một flag cụ thể, bạn có thể vô hiệu hóa một phần khả năng adaptive mà JVM vốn có.

Mục tiêu của bài học là biết phần nào nên giao cho JVM, phần nào cần ràng buộc theo ngân sách vận hành và cách xác minh JVM thực sự đang dùng giá trị nào.

## 2. JVM chọn cấu hình dựa trên điều gì?

### 2.1. Nền tảng và loại runtime

Khi khởi động, JVM thu thập thông tin về:

- OS, CPU architecture và các tính năng phần cứng.
- Số processor có thể sử dụng.
- Memory vật lý hoặc memory limit mà JVM nhận diện được.
- Phiên bản JDK, vendor build và các tùy chọn được truyền vào.
- Runtime mode, ví dụ server-class machine detection hoặc cấu hình container.

Các thông tin này ảnh hưởng đến lựa chọn collector mặc định, heap sizing và số lượng worker. Cùng một ứng dụng có thể nhận cấu hình ergonomic khác nhau khi chạy trên laptop, máy chủ lớn hoặc container có quota nhỏ.

### 2.2. Workload và trạng thái runtime

Một số chính sách không chỉ được tính lúc startup. G1 có thể điều chỉnh ngưỡng khởi động concurrent marking theo dữ liệu runtime; collector có thể thay đổi young-generation sizing hoặc worker activity dựa trên pause, allocation và heap occupancy.

Vì vậy cần phân biệt:

- **Startup ergonomics:** quyết định được đưa ra khi JVM khởi động.
- **Adaptive ergonomics:** chính sách tiếp tục thay đổi trong khi ứng dụng chạy.
- **Explicit override:** giá trị bị cố định hoặc giới hạn bởi flag người vận hành.

Một flag được đặt không nhất thiết làm toàn bộ collector mất tính adaptive. Có flag chỉ đặt mục tiêu mềm; có flag khóa một thông số; có flag thay đổi hoàn toàn thuật toán. Hãy đọc semantics của từng flag trên JDK đang chạy.

## 3. Heap sizing và ngân sách bộ nhớ tiến trình

### 3.1. Heap không phải toàn bộ memory của JVM

`-Xmx` đặt giới hạn Java heap tối đa, nhưng tiến trình JVM còn dùng native memory cho:

- Metaspace và class metadata.
- Thread stack của platform thread.
- Direct byte buffers và các vùng off-heap.
- JIT code cache.
- GC structures, compiler, symbol tables và runtime data.
- JNI/native libraries, allocator và các cấu trúc của OS thread.

Do đó, đặt `-Xmx` bằng memory limit của container là rủi ro. Tiến trình có thể bị OOM killer/container runtime kết thúc dù Java heap chưa chạm `Xmx`, vì native memory và các thành phần khác cần chỗ riêng.

### 3.2. Lập ngân sách trước khi chọn `-Xmx`

Ví dụ minh họa: một container có giới hạn 4 GiB. Ứng dụng cần dành ngân sách cho heap, native memory, thread stacks, direct buffers, Metaspace, code cache và một phần headroom để tránh chạm cgroup limit.

```text
Container memory limit
  = Java heap budget
  + Metaspace / code cache
  + thread stacks
  + direct / off-heap buffers
  + JNI / native libraries / GC structures
  + process and container headroom
```

Giả sử quan sát cho thấy các thành phần ngoài heap cần khoảng 1,1 GiB và vận hành muốn giữ thêm 0,5 GiB headroom. Heap max có thể được cân nhắc quanh 2,4 GiB trong ví dụ này. Đây chỉ là phép tính ngân sách giả định; số thực phải lấy từ profiling và tải đại diện, không áp dụng thành tỷ lệ chung.

### 3.3. `-Xms` và `-Xmx`

- `-Xms` đặt kích thước heap ban đầu.
- `-Xmx` đặt kích thước heap tối đa.

Ví dụ:

```bash
java -Xms512m -Xmx2g -jar application.jar
```

JVM có thể tăng heap từ mức ban đầu đến giới hạn tối đa theo nhu cầu. Đặt `-Xms` bằng `-Xmx` có thể làm dung lượng heap ổn định hơn và giảm thay đổi kích thước heap trong một số môi trường, nhưng cũng có thể làm tăng lượng memory được commit/giữ sớm hơn tùy collector, OS và các tùy chọn khác.

Không nên đặt `-Xms = -Xmx` chỉ theo thói quen. Hãy cân nhắc startup time, container memory, page commitment, memory pressure và nhu cầu scale số instance.

### 3.4. Container-aware memory ergonomics

Các JDK hiện đại của HotSpot có khả năng nhận biết container memory limit trên những nền tảng được hỗ trợ. Điều này giúp JVM tính heap và các giới hạn dựa trên memory mà container được phép dùng, thay vì luôn dùng toàn bộ RAM của host.

Các tùy chọn liên quan gồm:

| Tùy chọn | Vai trò khái quát |
|---|---|
| `-XX:+UseContainerSupport` | Bật hỗ trợ nhận diện giới hạn container trên nền tảng/JDK hỗ trợ; nhiều bản hiện đại bật mặc định |
| `-XX:MaxRAM` | Giới hạn lượng RAM mà JVM dùng làm cơ sở tính ergonomic memory |
| `-XX:MaxRAMPercentage` | Tỷ lệ memory cơ sở dành cho heap max theo ergonomics |
| `-XX:InitialRAMPercentage` | Tỷ lệ memory cơ sở dùng để tính heap ban đầu |
| `-XX:MinRAMPercentage` | Tham số liên quan heap sizing trong môi trường có memory rất nhỏ; semantics cụ thể cần kiểm tra theo JDK |

Tên, mặc định và cách tính chính xác có thể thay đổi theo JDK/vendor. Không nên dựa vào một phần trăm mặc định nhớ từ phiên bản khác. Hãy kiểm tra flags thực tế và đối chiếu với memory limit mà container runtime báo.

## 4. CPU ergonomics và số lượng GC worker

### 4.1. JVM cần biết CPU có thể sử dụng

GC worker cạnh tranh CPU với application thread. JVM thường chọn số worker dựa trên số processor mà runtime nhận diện được và chính sách của collector.

Trong container, số CPU nhìn thấy từ host có thể khác CPU quota/cpuset được cấp. Các JDK hiện đại có hỗ trợ container-aware CPU detection, nhưng môi trường, phiên bản và cấu hình có thể ảnh hưởng kết quả.

### 4.2. `-XX:ActiveProcessorCount`

Nếu JVM nhận diện số CPU không đúng với quota vận hành, `-XX:ActiveProcessorCount=N` có thể giới hạn số processor mà JVM dùng cho các quyết định ergonomic.

Ví dụ:

```bash
java -XX:ActiveProcessorCount=2 -jar application.jar
```

Chỉ đặt flag này khi đã xác minh JVM nhìn thấy CPU count không phù hợp với giới hạn thực tế. Nếu đặt quá thấp, GC và application thread pool có thể không tận dụng được CPU; nếu đặt quá cao, số worker có thể cạnh tranh CPU và làm tăng throttling.

### 4.3. Các worker flags thường nên để JVM chọn

Một số flag có thể ảnh hưởng số worker:

- `-XX:ParallelGCThreads`: số worker cho các pha GC parallel.
- `-XX:ConcGCThreads`: số worker cho một số pha GC concurrent.
- Các tùy chọn collector-specific khác điều khiển worker hoặc refinement thread.

JVM có thể tính các giá trị này theo CPU count, collector và cấu hình. Không nên đặt cứng chỉ vì một máy test có số core khác production. Khi container CPU quota thay đổi theo deployment, giá trị auto thường thích ứng tốt hơn nếu JVM nhận diện đúng quota.

## 5. Chọn collector: nên bắt đầu từ mặc định

Collector mặc định là quyết định ergonomic quan trọng, nhưng nó phụ thuộc JDK, vendor, OS, architecture và runtime mode. Trong nhiều bản HotSpot server hiện đại, G1 là lựa chọn mặc định phổ biến; tuy nhiên, cần xác minh thay vì giả định mọi JDK đều giống nhau.

| Collector | Mục tiêu khái quát | Khi nào đáng đánh giá |
|---|---|---|
| Serial GC | Đơn giản, ít worker, footprint thấp | Heap nhỏ, ít CPU hoặc môi trường đơn giản |
| Parallel GC | Throughput cao, dùng nhiều worker trong các pha STW | Batch/job ưu tiên tổng lượng công việc hoàn thành |
| G1 | Cân bằng throughput và pause time | Workload server tổng quát, heap vừa/lớn |
| ZGC | Hướng tới pause thấp với nhiều công việc concurrent | Ứng dụng nhạy latency và có yêu cầu memory/CPU phù hợp |
| Shenandoah | Concurrent evacuation/compaction, hướng tới pause thấp | Khi JDK/vendor hỗ trợ và workload cần latency thấp |

Không nên đổi collector chỉ vì một pause đơn lẻ. Hãy đo pause distribution, throughput, CPU, allocation rate, live set và memory headroom trên workload đại diện.

## 6. Tham số nào thường nên để JVM tự điều chỉnh?

Các tham số dưới đây thường có chính sách adaptive hoặc ergonomic. Mặc định nên để JVM chọn, trừ khi số liệu cho thấy một giới hạn cụ thể cần điều chỉnh.

### 6.1. Số GC worker

Để JVM chọn `ParallelGCThreads`, `ConcGCThreads` và các worker tương tự giúp thích ứng với CPU count. Chỉ override khi:

- JVM không nhận diện đúng container quota.
- GC worker chiếm quá nhiều CPU so với ngân sách ứng dụng.
- Concurrent phase không theo kịp do worker thiếu CPU, và phép đo xác nhận điều đó.
- Có benchmark/production evidence cho thấy giá trị cụ thể cải thiện mục tiêu vận hành.

### 6.2. Young generation và survivor sizing

Các flag như `-XX:NewRatio`, `-XX:SurvivorRatio`, `-XX:MaxTenuringThreshold` và `-XX:TargetSurvivorRatio` có thể ảnh hưởng cách phân bổ young generation, survivor spaces và promotion.

Với collector hiện đại, JVM thường điều chỉnh sizing theo allocation rate, object survival, pause target và heap pressure. Đặt cứng các tỷ lệ từ một workload cũ có thể khiến collector mất khả năng thích ứng khi request mix thay đổi.

Chỉ điều chỉnh khi GC log cho thấy một vấn đề cụ thể như promotion pressure, survivor overflow hoặc pause pattern bất thường, và cần xác minh flag còn được hỗ trợ/áp dụng cho collector hiện tại.

### 6.3. G1 region size và adaptive IHOP

G1 có thể tự chọn region size theo heap và điều chỉnh ngưỡng khởi động concurrent marking bằng adaptive IHOP.

Các flag liên quan:

- `-XX:G1HeapRegionSize`: kích thước region.
- `-XX:InitiatingHeapOccupancyPercent`: ngưỡng occupancy liên quan việc khởi động marking; adaptive IHOP có thể điều chỉnh runtime threshold.
- `-XX:G1MixedGCCountTarget`, `-XX:G1HeapWastePercent` và các mixed collection flags: ảnh hưởng chính sách lựa chọn/chuỗi mixed pauses.

Thông thường hãy để G1 tự chọn region size và adaptive IHOP. Đặt cứng các giá trị này khi đã phân tích log, hiểu trade-off và có lý do rõ ràng.

### 6.4. GC worker/collector internal thresholds

Các flag có tên `G1*`, `Z*`, `Shenandoah*` hoặc `Use*` có thể là policy controls, diagnostic flags hoặc experimental flags. Không nên sao chép một danh sách flags dài từ blog hoặc một cluster khác. Một flag có thể đã đổi semantics, bị deprecated hoặc không tồn tại trên JDK hiện tại.

## 7. Những tham số có thể cần đặt rõ ràng

Để JVM tự điều chỉnh không có nghĩa không bao giờ đặt flag. Một số giới hạn là contract vận hành mà ứng dụng cần khai báo.

| Tham số | Khi nào cần đặt | Cách tiếp cận |
|---|---|---|
| `-Xmx` hoặc `MaxRAMPercentage` | Cần bảo đảm heap không vượt memory budget của container/host | Tính ngân sách toàn tiến trình rồi đặt giới hạn có headroom |
| `-Xms` | Cần kiểm soát heap khởi tạo/startup hoặc giảm thay đổi heap size | Chọn dựa trên startup profile và memory commitment |
| Collector flag như `UseG1GC`/`UseZGC` | Có yêu cầu latency/throughput đã đo và cần pin collector | Chỉ chọn sau khi benchmark trên JDK production |
| `MaxGCPauseMillis` | Cần truyền mục tiêu pause mềm cho G1 | Đặt mục tiêu thực tế; không coi là hard SLA |
| `ActiveProcessorCount` | CPU quota/cpuset không được JVM nhận diện đúng | Đặt theo CPU thực sự được cấp và xác minh worker count |
| `-Xss` | Có bằng chứng stack overflow hoặc native thread memory budget cần kiểm soát | Đo call depth và số platform thread trước khi thay đổi |

Mục tiêu là đặt **giới hạn có ý nghĩa với vận hành**, còn để collector tự chọn các chi tiết nội bộ trong giới hạn đó.

## 8. Pause target và throughput goal là mục tiêu, không phải bảo đảm

### 8.1. `-XX:MaxGCPauseMillis`

Với G1, `-XX:MaxGCPauseMillis` cung cấp mục tiêu pause time mềm để collector dùng khi dự đoán và chọn collection set. Ví dụ:

```bash
java -XX:MaxGCPauseMillis=200 -jar application.jar
```

Con số 200 ms là mục tiêu cấu hình minh họa. Nó không bảo đảm mọi pause luôn nhỏ hơn hoặc bằng 200 ms. Khi heap pressure, live data, remembered set hoặc CPU scheduling không thuận lợi, pause vẫn có thể vượt mục tiêu.

Đặt mục tiêu quá thấp có thể làm G1 chọn ít công việc hơn mỗi pause, dẫn đến nhiều pause hơn hoặc mixed collection kéo dài. Đặt mục tiêu quá cao có thể cho phép CSet lớn hơn và pause dài hơn. Cần đo phân bố pause và throughput.

### 8.2. Throughput goal

Một số collector/policy có tham số liên quan tỷ lệ thời gian GC so với thời gian ứng dụng, ví dụ `-XX:GCTimeRatio` trong các cấu hình Parallel GC. Đây là mục tiêu/policy đầu vào cho ergonomics, không phải cam kết rằng ứng dụng luôn đạt một throughput cố định.

Khi giảm thời gian GC bằng cách dùng ít GC hơn, heap có thể cần lớn hơn; khi tăng worker, GC có thể dùng nhiều CPU hơn trong collection. Hãy cân nhắc memory budget và latency cùng với throughput.

## 9. Cách xem giá trị JVM thực sự đang dùng

Không dựa vào trí nhớ về default. Hãy kiểm tra runtime thực tế.

### 9.1. `PrintFlagsFinal`

```bash
java -XX:+PrintFlagsFinal -version
```

Output liệt kê nhiều JVM flags, giá trị và thông tin nguồn giá trị tùy JDK. Có thể lọc các flag liên quan bằng PowerShell hoặc shell phù hợp:

```powershell
java -XX:+PrintFlagsFinal -version 2>&1 | Select-String 'UseG1GC|UseParallelGC|MaxHeapSize|InitialHeapSize|MaxRAMPercentage|ParallelGCThreads|ConcGCThreads|MaxGCPauseMillis'
```

`PrintFlagsFinal` hữu ích để xem giá trị cuối cùng sau khi JVM xử lý defaults và overrides. Đối với tiến trình đang chạy, nên truy vấn chính tiến trình đó vì command line của lần chạy kiểm tra có thể khác.

### 9.2. `jcmd` trên tiến trình đang chạy

```bash
jcmd <pid> VM.flags
jcmd <pid> VM.info
jcmd <pid> GC.heap_info
```

- `VM.flags` cho biết các flags của tiến trình.
- `VM.info` cung cấp thông tin runtime/build và môi trường mà JVM báo cáo.
- `GC.heap_info` cho biết heap state tại thời điểm truy vấn.

Lệnh và mức chi tiết có thể thay đổi theo JDK. Dùng `jcmd <pid> help` để xem lệnh được runtime hỗ trợ.

### 9.3. Ghi nhận collector và heap startup

Unified GC logging:

```bash
java -Xlog:gc*,gc+ergo=debug,gc+heap=info:file=gc-ergonomics.log:time,uptime,level,tags -jar application.jar
```

Log có thể cho thấy heap capacity, region size, lý do chọn collection, adaptive policy và phase details tùy collector/JDK. Bật mức debug có thể tạo lượng log lớn; dùng trong khoảng thời gian có mục tiêu và kiểm soát dung lượng.

### 9.4. Container diagnostics

Trên các JDK hỗ trợ container logging, có thể xem thông tin phát hiện container bằng unified logging tag tương ứng, ví dụ:

```bash
java -Xlog:os+container=trace -version
```

Tên tag và khả năng hỗ trợ tùy JDK/build. Đối chiếu giá trị JVM báo với cgroup memory/CPU limit và cấu hình orchestrator. Nếu JVM nhìn thấy toàn bộ host CPU nhưng pod chỉ được cấp một quota nhỏ, hãy xem xét `ActiveProcessorCount` hoặc cập nhật JDK phù hợp.

## 10. GC ergonomics và các collector

### 10.1. G1

G1 tự điều chỉnh region sizing, young-generation sizing, adaptive IHOP và collection set dựa trên pause target, heap occupancy và lịch sử workload. Nên để các chính sách này hoạt động trước khi can thiệp.

Chỉ override khi GC log cho thấy một vấn đề cụ thể và bạn hiểu tác động đến pause, concurrent cycle, free-region reserve và promotion.

### 10.2. Parallel GC

Parallel GC thường ưu tiên throughput. JVM có thể chọn số parallel worker theo CPU count và điều chỉnh một số generation sizing theo policy. Hãy để worker count và generation sizing ở trạng thái ergonomic ban đầu.

Nếu workload có mục tiêu throughput rõ, đánh giá `GCTimeRatio` và heap sizing cùng nhau. Tăng worker không tự động làm throughput ứng dụng tăng nếu CPU quota hoặc memory bandwidth đã bão hòa.

### 10.3. ZGC và Shenandoah

ZGC và Shenandoah dùng nhiều pha concurrent và cơ chế barrier riêng để hướng tới pause thấp. Chúng vẫn cần CPU và memory headroom cho concurrent work. Không nên đặt các internal worker/phase flags nếu không có bằng chứng từ JFR, GC log và tài liệu đúng JDK.

Các tính năng, chế độ generational và trạng thái hỗ trợ của ZGC/Shenandoah thay đổi theo JDK và vendor. Xác minh đúng phiên bản trước khi dùng flag hoặc so sánh số liệu.

## 11. Những trường hợp JVM ergonomics cần được kiểm tra kỹ

### 11.1. Container memory limit nhỏ

Nếu container có memory limit nhỏ, heap percentage mặc định có thể để lại hoặc không để lại đủ headroom tùy workload native. Kiểm tra RSS/working set, heap occupancy, Metaspace, thread count, direct buffers và native memory.

Nếu heap thường thấp nhưng process bị OOM kill, vấn đề có thể nằm ngoài heap. Tăng `-Xmx` thường làm tình hình tệ hơn.

### 11.2. CPU quota thấp hoặc throttling

Concurrent GC cần CPU trong khi application chạy. Nếu container bị throttle, marking cycle có thể kéo dài và GC không theo kịp allocation. Số worker tự tính theo CPU không hữu ích nếu JVM không nhìn đúng quota.

Đối chiếu `ActiveProcessorCount`, worker count, CPU throttling metrics và JFR thread CPU load.

### 11.3. Workload thay đổi mạnh

Một service có thể chuyển từ request nhỏ sang batch lớn, hoặc tỷ lệ cache hit/miss thay đổi. Giá trị ergonomic/adaptive có thể cần thời gian để phản ứng; một bộ flags cố định được tuning theo workload cũ có thể không còn phù hợp.

Tái đo theo workload hiện tại trước khi khóa các tỷ lệ generation, worker hoặc pause settings.

### 11.4. Heap lớn nhưng live set cũng lớn

Tăng `-Xmx` có thể giảm tần suất GC khi heap headroom thiếu, nhưng không sửa memory leak hoặc retained object graph không cần thiết. Heap dump và MAT giúp xác định live set/retained size; JFR allocation profile giúp xác định allocation churn.

## 12. Một cấu hình khởi đầu có kiểm soát

Ví dụ một service chạy trong container có memory limit đã biết, muốn dùng G1 mặc định của runtime và đặt giới hạn heap để giữ native headroom:

```bash
java \
  -Xms512m \
  -Xmx2g \
  -XX:MaxGCPauseMillis=200 \
  -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags \
  -jar application.jar
```

Đây là ví dụ minh họa cú pháp, không phải cấu hình khuyến nghị phổ quát. `-Xms`, `-Xmx` và pause target phải được tính theo container budget, latency SLO, live set và workload. Nếu không cần pin collector, hãy để collector mặc định của JDK đang triển khai.

Không thêm ngay `ParallelGCThreads`, `ConcGCThreads`, `NewRatio`, `SurvivorRatio`, `G1HeapRegionSize` hoặc hàng loạt collector-specific flags. Trước hết hãy đo cách JVM tự chọn và xem nó có thực sự gây vấn đề hay không.

## 13. Quy trình tuning GC ergonomics

1. **Ghi lại runtime:** JDK vendor/version, OS, architecture, collector, container limits và command line.
2. **Xác minh CPU/memory detection:** so sánh JVM-reported values với cgroup/orchestrator limits.
3. **Đặt mục tiêu:** latency p95/p99, throughput, memory ceiling và mức CPU có thể dành cho GC.
4. **Lấy baseline:** GC log, safepoint log, JFR, heap occupancy, allocation rate, live set và process RSS.
5. **Đọc flags hiệu lực:** `VM.flags`, `PrintFlagsFinal`, `VM.info` và heap information.
6. **Giữ ergonomic defaults:** xác định những tham số JVM đang tự điều chỉnh và không override nếu chưa có bằng chứng.
7. **Tìm vấn đề cụ thể:** pause dài, GC CPU cao, marking không theo kịp, heap/native memory pressure hay allocation churn.
8. **Đưa ra một giả thuyết:** ví dụ CPU count bị nhận diện sai, heap max quá sát container limit hoặc pause target không phù hợp.
9. **Thay một yếu tố:** chỉ đổi một flag hoặc một giới hạn tại một lần thử.
10. **Đo lại:** chạy cùng workload, so sánh latency, throughput, GC pause, concurrent CPU, live set và RSS.
11. **Ghi lại kết quả:** giữ flag chỉ khi lợi ích được chứng minh và trade-off nằm trong ngân sách.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tiếp cận tốt hơn |
|---|---|---|
| Đặt `-Xmx` bằng container memory limit | Không còn chỗ cho native memory và headroom | Lập ngân sách toàn tiến trình trước |
| Sao chép flags từ máy khác | CPU, memory, JDK và workload khác nhau | Xác minh runtime và đo trên môi trường đích |
| Cố định mọi worker count | Mất khả năng thích ứng khi CPU quota thay đổi | Để JVM tự chọn nếu CPU detection đúng |
| Đặt cứng `NewRatio`/`SurvivorRatio` sớm | Can thiệp adaptive sizing và promotion behavior | Đọc GC log trước khi override |
| Coi `MaxGCPauseMillis` là hard SLA | Pause thực tế vẫn có thể vượt mục tiêu | Đánh giá phân bố pause và tail latency |
| Tăng worker khi GC chậm mà không xem CPU quota | Tăng contention/throttling | Đo CPU, worker utilization và quota |
| Tắt adaptive IHOP hoặc đặt ngưỡng cố định ngay | Marking có thể bắt đầu quá sớm hoặc quá muộn khi workload đổi | Giữ adaptive policy cho đến khi có bằng chứng |
| Chỉ nhìn heap usage | Bỏ qua native memory và retained object graph | Kết hợp heap, NMT, RSS, thread và direct buffers |
| Dùng heap lớn để che memory leak | Giữ nhiều object không cần thiết lâu hơn | Phân tích heap dump/GC roots/retained size |
| Bật nhiều diagnostic flags vĩnh viễn | Tăng log volume hoặc overhead | Bật theo mục tiêu và thời gian đo có kiểm soát |

## 15. Tự kiểm tra sau bài học

1. GC ergonomics là gì? Phân biệt startup ergonomics, adaptive ergonomics và explicit override.
2. Vì sao `-Xmx` không thể bằng toàn bộ memory limit của container trong mọi trường hợp?
3. `MaxRAMPercentage` và `InitialRAMPercentage` ảnh hưởng đến quyết định nào?
4. Vì sao JVM cần nhận diện đúng CPU quota trước khi chọn số GC worker?
5. Khi nào `ActiveProcessorCount` có thể hữu ích và rủi ro khi đặt quá thấp là gì?
6. Vì sao nên để `ParallelGCThreads` và `ConcGCThreads` ở trạng thái ergonomic ban đầu?
7. `MaxGCPauseMillis` có phải hard upper bound không? Giải thích trade-off khi đặt quá thấp.
8. Vì sao nên để G1 tự điều chỉnh region size và adaptive IHOP trong cấu hình khởi đầu?
9. Dùng `VM.flags`, `VM.info` và `GC.heap_info` để xác minh cấu hình thực tế như thế nào?
10. Khi process bị OOM kill dù heap chưa đầy, cần kiểm tra những vùng memory nào?
11. Một concurrent marking cycle kéo dài trong container CPU-throttled cần được phân tích ra sao?
12. Vì sao mỗi lần tuning chỉ nên thay đổi một yếu tố và đo lại trên workload tương đương?

## Ghi nhớ

GC ergonomics giúp JVM tự chọn heap sizing, collector, worker count, region size và nhiều chính sách adaptive dựa trên JDK, OS, CPU, memory limit và workload. Hãy bắt đầu với defaults của JDK đang triển khai và chỉ đặt rõ những giới hạn vận hành như heap budget, CPU visibility hoặc mục tiêu pause mềm khi có lý do. `-Xmx` không phải toàn bộ process memory; cần dành chỗ cho Metaspace, thread stack, direct buffer, code cache, JNI/native memory và headroom. Các tham số như GC worker count, generation ratios, G1 region size và adaptive IHOP thường nên để JVM tự điều chỉnh cho đến khi GC log/JFR chứng minh có vấn đề cụ thể. Xác minh giá trị hiệu lực bằng `VM.flags`, `VM.info`, `GC.heap_info` và log; thay từng yếu tố, chạy cùng workload và so sánh latency, throughput, pause, CPU, live set cùng RSS trước khi giữ cấu hình mới.
