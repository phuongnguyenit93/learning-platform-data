# Code cache đầy và ảnh hưởng đến khả năng tiếp tục biên dịch

HotSpot JIT compiler chuyển các method Java đủ nóng thành machine code để CPU thực thi trực tiếp. Machine code được lưu trong vùng nhớ native gọi là **code cache**. Khi code cache gần hết chỗ hoặc một code heap segment bị đầy, JVM có thể phải thu hồi compiled code cũ, giảm tốc độ biên dịch hoặc vô hiệu hóa compiler nếu không còn vùng phù hợp để ghi code mới.

Một dấu hiệu thường gặp trong log HotSpot là thông báo code cache đã đầy và compiler bị disabled. Khi điều đó xảy ra, các method đã có compiled code thường vẫn có thể tiếp tục chạy; vấn đề chính là JVM khó hoặc không thể tạo thêm compiled code. Các method mới trở nên hot có thể tiếp tục chạy ở interpreter hoặc mức biên dịch thấp hơn, khiến warm-up chậm, throughput giảm và CPU time tăng.

Code cache là bộ nhớ native của JVM, không phải Java heap. Vì vậy, tăng Xmx hoặc đổi GC collector không trực tiếp giải quyết code cache exhaustion. Cần kiểm tra mức sử dụng code cache, trạng thái sweeping/flushing, compiler queue, class loading và lượng code được sinh động.

Bài học thuộc chương **Lỗi và sự cố JVM** của module RUNTIME_JVM_RUNTIME. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; bài này tập trung vào code cache, khả năng tiếp tục biên dịch và cách điều tra khi vùng lưu machine code bị cạn.

Sau bài học, bạn có thể:

- Giải thích code cache lưu những thành phần nào và vai trò của nó trong JIT.
- Phân biệt code cache với Java heap, Metaspace và các vùng native memory khác.
- Hiểu code cache capacity, used, free, committed và reserved ở mức vận hành.
- Nhận biết tác động khi compiler không còn chỗ để lưu compiled methods.
- Phân biệt code cache đầy với compiler queue backlog, Metaspace exhaustion và heap OOM.
- Kiểm tra code cache bằng jcmd, JVM flags, unified logging và JFR khi runtime hỗ trợ.
- Giải thích code cache sweeping, flushing và segmented code cache.
- Tìm nguyên nhân như workload nhiều method hot, dynamic class generation, instrumentation và classloader lifecycle.
- Chọn biện pháp xử lý phù hợp: sizing, flushing, giảm code generation không cần thiết hoặc sửa classloader lifecycle.
- Xác nhận sau thay đổi rằng compiler tiếp tục hoạt động và latency/throughput phục hồi.

## 1. Code cache là gì?

Trong HotSpot, JIT compiler tạo machine code từ bytecode Java. Các code blobs được lưu trong code cache để JVM có thể chuyển execution sang compiled code. Code cache cũng chứa một số đoạn code do VM sinh ra như stubs, adapters và runtime-generated code.

Code cache là vùng native memory được JVM quản lý. Nó có giới hạn riêng và không được tính như vùng object allocation của Java heap. Một process có thể còn nhiều Java heap nhưng code cache vẫn có thể đầy.

### 1.1. Bytecode và machine code

Khi class được nạp, method có thể bắt đầu chạy bằng interpreter. JVM thu thập thông tin thực thi như invocation counts, branch behavior và type profiles. Khi method đủ hot, JIT compiler có thể biên dịch method thành machine code.

Mô hình đơn giản:

~~~mermaid
flowchart TD
    A[Class được nạp] --> B[Bytecode method]
    B --> C[Interpreter thực thi và thu thập profile]
    C --> D{Method đủ hot?}
    D -->|Chưa| C
    D -->|Rồi| E[JIT compiler biên dịch]
    E --> F[Machine code trong code cache]
    F --> G[CPU thực thi compiled code]
    H[Code cache thiếu chỗ] --> I[Flushing/sweeping hoặc compiler bị hạn chế]
    I --> J[Method mới có thể tiếp tục interpreted hoặc compile chậm]
~~~

Code cache giữ code đã biên dịch để JVM gọi lại nhiều lần. Nếu không còn chỗ cho code mới và JVM không thu hồi được đủ vùng nhớ, hoạt động biên dịch có thể bị giảm hoặc dừng.

### 1.2. Những gì có thể nằm trong code cache

Tùy JDK và cấu hình HotSpot, code cache có thể chứa:

- Compiled methods (nmethods) từ các mức JIT.
- Method entry points và code liên quan đến compiled methods.
- Runtime stubs và interpreter/compiler adapters.
- Một số đoạn code được sinh bởi JVM hoặc runtime subsystem.

Không phải toàn bộ compiler implementation được lưu trong code cache. Compiler có dữ liệu và cấu trúc native memory riêng; code cache chủ yếu là nơi lưu code blobs mà JVM sẽ thực thi.

### 1.3. Code cache không phải Java heap

| Vùng nhớ | Nội dung chính | Dấu hiệu vấn đề |
|---|---|---|
| Java heap | Objects, arrays và object graph. | OutOfMemoryError: Java heap space, GC pressure. |
| Metaspace | Class metadata và metadata liên quan class loading. | OutOfMemoryError: Metaspace. |
| Code cache | JIT-compiled methods và VM code blobs. | Code cache full, compiler bị disabled hoặc compilation bị hạn chế. |
| Thread stacks | Stack frames cho platform threads. | Không tạo được thread, native memory pressure. |
| Native/direct memory | Buffers, JNI allocations và các vùng native khác. | Native allocation failure hoặc process/container memory pressure. |

Một ứng dụng có thể đồng thời gặp nhiều loại pressure. Nhưng mỗi vùng cần metric và cách xử lý riêng.

## 2. JIT compilation và code cache liên hệ thế nào?

HotSpot có thể biên dịch method qua nhiều mức. Với tiered compilation, method có thể được thực thi ở interpreter, sau đó được biên dịch bởi C1 và có thể tiếp tục được biên dịch tối ưu hơn bởi C2 tùy profile và chính sách runtime.

Compiled method thường được gọi là nmethod. Khi compiler tạo nmethod, JVM cần vùng nhớ phù hợp trong code cache để lưu code và metadata liên quan. Nếu vùng nhớ không đủ, JVM phải tìm cách thu hồi code cũ hoặc từ chối biên dịch thêm.

### 2.1. Compilation không diễn ra một lần duy nhất

JIT có thể biên dịch method, deoptimize khi assumptions không còn đúng, rồi biên dịch lại khi method đủ hot và profile mới phù hợp. Các phiên bản code cũ có thể được đánh dấu không còn được dùng cho lời gọi mới và được thu hồi sau khi an toàn.

Điều này có nghĩa code cache là vùng tài nguyên có vòng đời, không chỉ là nơi lưu một bản machine code duy nhất cho mỗi method.

### 2.2. Code cache full ảnh hưởng method nào?

Khi compiler bị vô hiệu hóa vì code cache đầy:

- Compiled methods đã được cài đặt thường vẫn tiếp tục chạy.
- Method chưa được biên dịch có thể tiếp tục chạy ở interpreter.
- Một số method có thể chỉ có compiled code ở mức tối ưu thấp hơn.
- Method cần biên dịch lại sau deoptimization có thể không được compile kịp.
- JIT warm-up và khả năng đạt steady-state performance có thể suy giảm.

Không phải mọi method đang chạy đều lập tức chuyển về interpreter khi code cache đầy. Ảnh hưởng phụ thuộc code hiện có, compilation tier, flushing và hành vi của phiên bản JVM.

### 2.3. Code cache đầy không đồng nghĩa JVM dừng

Code cache exhaustion thường không tự động làm process thoát. Ứng dụng có thể vẫn xử lý request bằng interpreter và compiled code hiện có. Tuy nhiên, hiệu năng có thể giảm đáng kể và biến động theo workload.

Nếu application phụ thuộc vào JIT để đạt throughput mục tiêu, compiler bị disabled có thể tạo incident dù không có OutOfMemoryError và heap vẫn ổn định.

## 3. Dấu hiệu code cache đầy

### 3.1. Log của HotSpot

Một thông báo thường gặp có dạng:

~~~text
CodeCache is full. Compiler has been disabled.
Try increasing the code cache size using -XX:ReservedCodeCacheSize=
~~~

Thông điệp chính xác, cách ghi stats và hành vi sau đó phụ thuộc JDK/vendor. Hãy lưu toàn bộ log xung quanh thời điểm cảnh báo, không chỉ trích một dòng.

Một số log có thể cho biết:

- Code cache size/capacity.
- Used bytes và free bytes.
- Maximum used/high-water mark.
- Compiler bị disabled hay compilation bị từ chối.
- Trạng thái code cache flushing/sweeping.

### 3.2. Triệu chứng hiệu năng

Các triệu chứng có thể xuất hiện:

- Throughput giảm sau một thời gian chạy hoặc sau khi tải tăng.
- CPU usage tăng dù request rate không tăng tương ứng.
- Warm-up kéo dài hoặc không đạt steady-state throughput.
- Compilation activity giảm mạnh hoặc dừng.
- Một số method hot tiếp tục chạy interpreted lâu hơn.
- Latency tăng sau khi code cache đạt ngưỡng cao.
- Deoptimization/recompilation có thể làm performance dao động.

Đây là các dấu hiệu gợi ý. Xác nhận bằng code cache stats và compiler activity; không kết luận từ latency/CPU đơn lẻ.

### 3.3. Cảnh báo sớm

Không đợi tới khi compiler disabled. Theo dõi:

- Code cache used bytes và capacity.
- Tỷ lệ sử dụng theo từng code heap segment nếu segmented code cache đang bật.
- Free bytes và xu hướng tăng theo thời gian.
- Compilation rate và compiler queue.
- Số method/class được sinh động.
- Class loading/unloading và agent instrumentation.
- Throughput, CPU và latency cùng timestamp.

Một ngưỡng cảnh báo có thể đặt theo tỷ lệ capacity, nhưng phải hiệu chỉnh theo workload và khả năng flushing. Tỷ lệ 80% không phải ngưỡng đúng cho mọi JVM.

## 4. Reserved, committed, used và free

Khi đọc memory stats, cần phân biệt các khái niệm:

| Thuật ngữ | Ý nghĩa khái quát |
|---|---|
| Reserved | Không gian địa chỉ ảo JVM dành trước cho code cache. |
| Committed | Phần vùng nhớ đã được JVM commit để sử dụng theo cơ chế OS/JVM. |
| Used | Byte hiện đang được code cache quản lý như đã sử dụng. |
| Free | Vùng còn có thể cấp phát trong code heap hiện tại theo cách báo cáo của JVM. |
| Max used | Mức used cao nhất đã quan sát trong vòng đời hoặc khoảng báo cáo. |

Chi tiết các trường stats và đơn vị có thể khác theo JDK. Trong segmented code cache, từng heap có capacity/used/free riêng; tổng free lớn không đảm bảo segment cần cấp phát vẫn còn chỗ.

### 4.1. Reserved không bằng resident memory

JVM có thể reserve một vùng địa chỉ ảo lớn nhưng chỉ commit một phần theo nhu cầu. Vì vậy, ReservedCodeCacheSize không nhất thiết đồng nghĩa toàn bộ dung lượng đó đã trở thành resident physical memory.

Tuy nhiên, khi code cache tăng committed usage, nó góp vào native memory footprint của process/container. Khi tăng giới hạn, cần xem memory budget tổng thể chứ không chỉ nhìn Java heap.

### 4.2. Tổng free có thể che giấu segment đã đầy

Với segmented code cache, HotSpot chia code cache thành các heaps có mục đích khác nhau. Ví dụ:

- **Non-nmethod heap:** stubs/adapters và một số VM code không thuộc nmethod.
- **Profiled nmethod heap:** một số compiled methods có profiling.
- **Non-profiled nmethod heap:** một số compiled methods khác, thường gắn với mức tối ưu cao hơn.

Phân chia cụ thể và cách sử dụng phụ thuộc JDK/flags. Nếu một segment đầy, các segment khác còn free không nhất thiết có thể dùng thay cho nó. Hãy đọc stats theo từng heap khi runtime cung cấp.

## 5. Segmented code cache

HotSpot hiện đại có thể sử dụng segmented code cache để phân loại code blobs và cải thiện quản lý/sweeping. Cấu trúc này được giới thiệu trong các JDK hiện đại; hành vi và mặc định phụ thuộc phiên bản và cấu hình.

### 5.1. Lý do phân đoạn

Các nhóm code có vòng đời và đặc điểm khác nhau. Tách chúng giúp:

- Quản lý các loại nmethods và non-nmethod code riêng.
- Hạn chế một loại code chiếm toàn bộ vùng dành cho loại khác.
- Hỗ trợ sweeping/flush theo từng code heap.
- Cung cấp stats chi tiết hơn để chẩn đoán.

### 5.2. Một segment đầy không có nghĩa toàn code cache đã đầy

Ví dụ minh họa:

| Segment | Capacity | Used | Free |
|---|---:|---:|---:|
| Non-nmethod | 12 MiB | 11 MiB | 1 MiB |
| Profiled | 80 MiB | 78 MiB | 2 MiB |
| Non-profiled | 120 MiB | 45 MiB | 75 MiB |

Trong ví dụ, tổng free vẫn lớn nhưng profiled heap gần đầy. Nếu loại code mới cần vùng trong profiled heap, capacity ở segment khác không nhất thiết giải quyết được. Đây là số minh họa, không phải default hoặc khuyến nghị sizing.

### 5.3. Flags cho segment

Một số HotSpot builds cung cấp flags như:

- NonNMethodCodeHeapSize
- ProfiledCodeHeapSize
- NonProfiledCodeHeapSize
- SegmentedCodeCache

Tên flag, khả năng hỗ trợ và default phụ thuộc JDK/vendor. Kiểm tra bằng PrintFlagsFinal hoặc jcmd VM.flags -all. Không chỉnh segment sizes nếu chưa có per-heap stats chứng minh segment cụ thể là bottleneck.

## 6. Code cache sweeping và flushing

HotSpot có cơ chế quản lý vòng đời compiled code. Sweeper kiểm tra code cache và có thể thu hồi các nmethods không còn phù hợp để sử dụng. Một method được đánh dấu not-entrant không được chọn cho lời gọi mới; các stack frame đang chạy code đó cần kết thúc hoặc đạt điều kiện an toàn trước khi vùng code có thể được reclaim.

### 6.1. Sweeping

Sweeper giúp phát hiện và xử lý compiled code có thể thu hồi. Việc reclaim không nhất thiết xảy ra ngay khi method được đánh dấu not-entrant. JVM phải bảo đảm code không còn được thực thi ở những nơi không an toàn trước khi tái sử dụng vùng nhớ.

Nếu sweeping không thu hồi đủ code nhanh như tốc độ tạo code mới, code cache vẫn có thể tiến tới trạng thái đầy.

### 6.2. Code cache flushing

Một số HotSpot versions có flag UseCodeCacheFlushing để điều khiển hành vi flushing khi code cache gặp áp lực. Khi flushing được bật và cơ chế có thể hoạt động, JVM có thể làm cho compiled code cũ không còn entrant để thu hồi dung lượng.

Flushing có thể ảnh hưởng performance vì method bị loại khỏi compiled state có thể phải chạy interpreter hoặc được compile lại sau này. Nó là cơ chế quản lý dung lượng, không phải giải pháp miễn phí.

Không giả định default giống nhau trên mọi JDK. Kiểm tra giá trị flag trong runtime đang chạy và tài liệu đúng vendor/version.

### 6.3. Vì sao flushing có thể không đủ?

- Không có đủ nmethods có thể thu hồi.
- Code đang được sử dụng và chưa thể reclaim.
- Code cache tiếp tục nhận code mới với tốc độ cao.
- Segment cần cấp phát đã đầy.
- Flushing bị tắt hoặc hành vi runtime khác với giả định.
- Class unloading hoặc lifecycle của generated classes không cho phép thu hồi code liên quan.

Hãy kiểm tra stats và log thay vì chỉ bật một flag rồi cho rằng sự cố đã được xử lý.

## 7. Nguyên nhân thường gặp

### 7.1. Code cache capacity quá nhỏ

JVM có thể được cấu hình ReservedCodeCacheSize thấp hơn nhu cầu thực tế. Workload nhiều method hot hoặc ứng dụng lớn có thể dùng hết capacity.

Kiểm tra cấu hình thực tế, JDK version, tiered compilation và stats trước khi tăng. Đừng dùng một giá trị size chung cho mọi service.

### 7.2. Nhiều method hot và ứng dụng lớn

Một ứng dụng có nhiều module, framework, endpoint và code paths có thể tạo ra nhiều compiled methods. Khi workload chạm nhiều code paths, số method được biên dịch và giữ trong code cache có thể tăng.

Đặc biệt chú ý:

- Nhiều method được gọi thường xuyên.
- Method có nhiều phiên bản/compilation levels.
- Workload thay đổi liên tục làm profile và compilation thay đổi.
- Ứng dụng có nhiều plugin hoặc rule engines.

### 7.3. Dynamic class generation

Các framework và runtime có thể sinh class trong lúc chạy:

- Proxy và bytecode enhancement.
- ORM entity proxies.
- Serialization/deserialization code generation.
- Scripting engines.
- Expression/rule engines.
- Template compilers.
- Runtime instrumentation và mocking/proxy infrastructure.

Nếu class hoặc method được sinh liên tục, JVM có thể phải nạp nhiều class và biên dịch nhiều method mới. Cần kiểm tra generated class count, classloader lifecycle và cache của framework.

### 7.4. Instrumentation agents và class redefinition

APM, profiler, coverage, security và debugging agents có thể instrument bytecode. Khi class được redefine/retransform, compiled code liên quan có thể bị invalidated hoặc đánh dấu không còn entrant và cần biên dịch lại.

Agent không mặc nhiên gây code cache leak. Nhưng quá nhiều instrumentation, transform lặp lại hoặc agent không tương thích có thể làm tăng code generation/compilation churn. Kiểm tra từng agent và so sánh khi tắt/bật trong môi trường staging.

### 7.5. Classloader churn hoặc classloader leak

Plugin reload hoặc redeploy nội bộ có thể tạo nhiều classloaders. Khi classloader không còn reachable, JVM có thể unload classes khi điều kiện phù hợp; compiled code liên quan cũng có cơ hội được thu hồi.

Nếu application giữ reference tới classloader cũ, classes không được unload. Điều này có thể giữ lại metadata và compiled code liên quan, làm tăng pressure. Tuy nhiên, code cache đầy không tự chứng minh có classloader leak; cần class unloading stats và heap/classloader evidence.

### 7.6. JDK/vendor behavior và runtime configuration

Code cache management thay đổi qua các JDK releases và vendor builds. Một issue đã được sửa trong JDK update mới hơn có thể biểu hiện như code cache growth hoặc flushing behavior bất thường.

Ghi nhận đầy đủ:

- Vendor và version/build number.
- OS/architecture.
- JVM flags.
- GC/compilation mode.
- Agents và native libraries.
- Container limits.

## 8. Phân biệt code cache full với các lỗi khác

| Dấu hiệu | Vùng hoặc subsystem | Cách xác minh |
|---|---|---|
| CodeCache is full, compiler disabled | JIT code cache | Code cache stats, compiler logs, flags. |
| OutOfMemoryError: Java heap space | Java heap | Heap usage, GC logs, heap dump. |
| OutOfMemoryError: Metaspace | Class metadata | Metaspace stats, class loading/unloading, classloader retention. |
| Native allocation failure | Native memory/process limit | NMT, OS/container memory, native library diagnostics. |
| Compiler queue tăng nhưng code cache còn capacity | JIT compiler throughput/backlog | Compiler queue, compilation events, CPU contention. |
| Compilation bị disabled do command/flag | JIT configuration | JVM flags, startup args và vendor docs. |

### 8.1. Code cache full và Metaspace full

Metaspace lưu class metadata; code cache lưu compiled code. Dynamic class generation có thể làm cả hai tăng, nhưng hai vùng có capacity và diagnostics riêng.

Nếu Metaspace đầy, JVM có thể không nạp thêm class và ném OutOfMemoryError: Metaspace. Nếu code cache đầy, JIT có thể không tiếp tục biên dịch. Một sự cố có thể chứa cả hai triệu chứng nhưng không được coi là cùng một lỗi.

### 8.2. Code cache full và compiler queue backlog

Compiler queue có thể tăng vì compiler threads thiếu CPU, compilation quá tốn thời gian hoặc workload tạo nhiều method hot. Code cache có thể vẫn còn capacity.

Ngược lại, code cache có thể gần đầy dù compiler queue không cao. Hãy đọc cả queue và code cache stats.

### 8.3. Code cache full và CPU throttling

Container CPU throttling có thể làm compiler threads tiến triển chậm, kéo dài queue và thay đổi tốc độ sweeping. Nhưng throttling không đồng nghĩa code cache đã đầy. Kiểm tra cgroup counters cùng compiler/code cache metrics.

## 9. Chẩn đoán bằng jcmd và JVM flags

Các lệnh dưới đây là ví dụ cho HotSpot. Tên command và output có thể khác giữa JDK versions/vendor builds. Trước khi chạy, kiểm tra command được hỗ trợ trên JVM mục tiêu.

### 9.1. Xác định JVM

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
~~~

Ghi nhận JDK build, startup arguments và các flags liên quan code cache/JIT.

### 9.2. Kiểm tra command có sẵn

~~~bash
jcmd <pid> help
~~~

Nếu runtime liệt kê Compiler.codecache, có thể dùng:

~~~bash
jcmd <pid> Compiler.codecache
~~~

Command này có thể báo capacity/used/free và per-heap statistics tùy runtime. Nếu không được hỗ trợ, dùng diagnostics tương đương của vendor/JDK.

### 9.3. Kiểm tra compiler queue

Nếu Compiler.queue có trong danh sách commands:

~~~bash
jcmd <pid> Compiler.queue
~~~

Dùng kết quả để xác định backlog compilation. Queue cao cùng CPU throttling có thể chỉ ra compiler không đủ CPU; queue thấp cùng code cache full có thể cho thấy compiler đã bị disabled hoặc không thể cài code mới.

### 9.4. Kiểm tra flags liên quan

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Hoặc với process đang chạy:

~~~bash
jcmd <pid> VM.flags -all
~~~

Tìm các flag được runtime hỗ trợ như:

- ReservedCodeCacheSize
- InitialCodeCacheSize
- UseCodeCacheFlushing
- SegmentedCodeCache
- NonNMethodCodeHeapSize
- ProfiledCodeHeapSize
- NonProfiledCodeHeapSize
- TieredCompilation
- CompileThreshold hoặc các policy flags liên quan theo JDK

Không phải flag nào cũng có ở mọi JDK hoặc vendor. Một số flags là diagnostic/experimental và có thể cần unlock option; chỉ dùng khi tài liệu runtime cho phép.

### 9.5. Native Memory Tracking

NMT có thể cung cấp thông tin một số nhóm native memory của HotSpot. Cần bật lúc JVM khởi động:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Sau đó:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

NMT có thể hiển thị nhóm Code và Compiler tùy runtime. NMT không thay thế Compiler.codecache cho thống kê code heap chi tiết và không theo dõi mọi allocation từ native libraries.

Không thể bật NMT đầy đủ hồi tố cho process đã chạy nếu nó không được khởi động với flag tương ứng. Lập kế hoạch cho lần restart/deploy tiếp theo.

## 10. Unified logging và JFR

### 10.1. Unified logging

HotSpot JDK 9+ có unified logging. Các tag cụ thể thay đổi theo JDK; kiểm tra:

~~~bash
java -Xlog:help
~~~

Nếu runtime hỗ trợ tag codecache và compilation, có thể thử trong môi trường test:

~~~bash
java -Xlog:codecache=info,compilation=info -jar app.jar
~~~

Khi cần chi tiết hơn, tăng level/tag theo tài liệu JDK mục tiêu. Không bật log quá verbose lâu dài trong production nếu chưa đánh giá overhead và dung lượng log.

JDK 8 dùng logging flags khác; không sao chép cú pháp unified logging sang runtime không hỗ trợ.

### 10.2. JFR recording

JFR có thể giúp ghép compilation activity, deoptimization, class loading và runtime behavior:

~~~bash
jcmd <pid> JFR.start name=codecache settings=profile duration=120s filename=codecache.jfr
jfr summary codecache.jfr
jfr metadata codecache.jfr
~~~

Event availability và field phụ thuộc JDK/profile. Xem metadata để xác định các event compilation, deoptimization, class loading/unloading hoặc code cache statistics mà recording thực sự có.

Nếu event phù hợp tồn tại, có thể in một nhóm event cụ thể:

~~~bash
jfr print --events jdk.Compilation,jdk.Deoptimization codecache.jfr
~~~

Nếu một event không có trong JDK đó, bỏ nó khỏi filter và dùng metadata để tìm tên event tương ứng. Không suy ra compilation đã dừng chỉ vì recording profile không ghi event mong muốn.

### 10.3. JFR cần được đối chiếu với code cache stats

JFR compilation events giúp xem compilation rate và method nào được biên dịch. Chúng không tự thay thế per-heap used/free stats. Kết hợp:

- Code cache capacity/used/free.
- Compilation events và compile duration.
- Compiler queue.
- Deoptimization events.
- Class loading/unloading.
- CPU usage/throttling.
- Application latency và throughput.

## 11. Đọc một tình huống code cache full

Giả sử log có:

~~~text
CodeCache is full. Compiler has been disabled.
CodeCache: size=... used=... max_used=... free=...
~~~

Các số trong ví dụ được lược bỏ. Khi gặp sự cố, không chỉ tăng ReservedCodeCacheSize ngay. Trước tiên xác định:

1. Code cache tổng hay segment nào đã đầy?
2. Flushing/sweeping có được bật và có hoạt động không?
3. Compiler đã disabled hay chỉ compilation queue đang tăng?
4. Tốc độ tạo compiled methods có tăng đột biến không?
5. Có dynamic class generation hoặc agent instrumentation không?
6. Classloaders có được unload như mong đợi không?
7. JVM có đang bị CPU throttling hoặc native memory pressure không?

### 11.1. Ví dụ chuỗi nguyên nhân

~~~mermaid
flowchart TD
    A[Workload kích hoạt nhiều code paths] --> B[Nhiều methods trở thành hot]
    B --> C[JIT tạo thêm nmethods]
    C --> D[Code cache used tăng]
    D --> E{Sweeping/flushing thu hồi đủ?}
    E -->|Có| F[Code cache tiếp tục có capacity]
    E -->|Không| G[Code cache gần đầy hoặc đầy]
    G --> H[Compiler bị hạn chế hoặc disabled]
    H --> I[Methods mới tiếp tục interpreted hoặc compile chậm]
    I --> J[Warm-up/throughput/latency suy giảm]
~~~

Chuỗi này là mô hình khả dĩ. Cần log và metrics chứng minh từng bước; code cache full có thể do capacity thấp hoặc segment imbalance mà không cần dynamic class generation.

## 12. Khắc phục và phòng ngừa

### 12.1. Xác nhận flushing/sweeping

Kiểm tra UseCodeCacheFlushing và các log/diagnostics của sweeper. Nếu flushing bị tắt ngoài ý muốn, đánh giá việc bật lại theo tài liệu JDK/vendor. Nếu flushing đã bật nhưng không thu hồi đủ, tìm nguyên nhân code cache growth, segment pressure hoặc nmethods không thể reclaim.

Đừng thay flag trong production chỉ dựa trên tên. Xác nhận default, semantics và tác động trên đúng build JVM.

### 12.2. Tăng ReservedCodeCacheSize khi có bằng chứng

Nếu code cache sử dụng ổn định gần hết capacity, flushing hoạt động nhưng workload hợp lệ vẫn cần nhiều code hơn, tăng ReservedCodeCacheSize có thể phù hợp.

Ví dụ cấu hình minh họa:

~~~bash
java -XX:ReservedCodeCacheSize=256m -jar app.jar
~~~

256m chỉ là giá trị ví dụ, không phải khuyến nghị chung. Chọn size dựa trên stats, workload, JDK và memory budget. Flag này thường cần đặt lúc JVM khởi động; thay đổi yêu cầu restart/redeploy.

Khi tăng code cache, xem tổng process/container memory:

- Java heap Xmx.
- Code cache committed usage.
- Metaspace.
- Thread stacks.
- Direct/native buffers.
- JNI/native libraries.
- GC/compiler/internal native memory.
- Container memory limit và headroom.

Không tăng code cache đến mức làm process bị container OOMKilled.

### 12.3. Điều chỉnh segment sizes khi có per-heap evidence

Nếu một segment bị đầy trong khi segment khác còn dư nhiều, xem flags điều chỉnh segment sizes mà JDK hỗ trợ. Tổng dung lượng các segments phải nhất quán với tổng code cache reservation và quy tắc runtime.

Đây là tuning chuyên biệt. Không đặt giá trị segment theo ví dụ trên mạng mà không đọc per-heap stats và flags của đúng JDK.

### 12.4. Giảm dynamic code generation không cần thiết

Nếu framework tạo class/method lặp lại:

- Cache generated classes hoặc compiled expressions khi hợp lý.
- Tránh tạo classloader mới cho mỗi request.
- Giới hạn số rule/template/script variants.
- Tái sử dụng metadata/compiled artifacts nếu framework hỗ trợ.
- Loại bỏ proxy/enhancement generation không cần thiết.
- Kiểm tra agent instrumentation và transform chains.

Đảm bảo cache có eviction/lifecycle hợp lý; cache không giới hạn có thể biến code cache issue thành classloader/Metaspace retention issue.

### 12.5. Sửa classloader lifecycle

Nếu classloader cũ vẫn reachable:

- Tìm static references, thread context classloader và thread locals giữ classloader.
- Dừng threads/executors thuộc plugin trước khi unload.
- Hủy listeners, timers và callbacks.
- Giải phóng references từ registries/caches.
- Kiểm tra class unloading logs hoặc classloader statistics.

Không ép System.gc() như giải pháp production. Class unloading phụ thuộc reachability, GC cycle và runtime policy.

### 12.6. Rà soát agents và instrumentation

Trong staging, thử nghiệm từng agent để xác định tác động:

- APM agent.
- Coverage agent.
- Profiler.
- Security/monitoring instrumentation.
- Hot-reload/redefinition tooling.

Giữ agent cần thiết, cập nhật bản tương thích JDK và tránh transform lặp lại không cần thiết. Không tắt monitoring/security agent trong production nếu chưa đánh giá tác động và chính sách vận hành.

### 12.7. Không tắt JIT để “sửa” code cache

Xint buộc interpreter mode và thường làm throughput giảm đáng kể. Nó có thể dùng làm thử nghiệm đối chứng trong môi trường test để xác định JIT involvement, nhưng không phải remediation cho code cache full.

Tương tự, thay tiered compilation hoặc compile thresholds có thể làm thay đổi số lượng và chất lượng compiled code nhưng cũng thay đổi performance. Chỉ tuning sau khi đã có baseline và mục tiêu rõ ràng.

## 13. Quy trình điều tra incident

1. **Ghi nhận runtime:** JDK vendor/version/build, OS/architecture, container limits và startup command.
2. **Xác nhận triệu chứng:** tìm code cache full warning hoặc compiler disabled message.
3. **Lấy code cache stats:** tổng capacity/used/free và từng segment nếu có.
4. **Kiểm tra flags:** ReservedCodeCacheSize, flushing, segmentation và tiered compilation.
5. **Kiểm tra compiler:** queue depth, compilation rate và compile failures.
6. **Ghép hiệu năng:** throughput, p95/p99 latency, CPU usage và warm-up state.
7. **Kiểm tra dynamic generation:** generated classes, proxies, scripts, templates và instrumentation agents.
8. **Kiểm tra classloader lifecycle:** class loading/unloading và references giữ loader cũ.
9. **Kiểm tra native memory:** NMT nếu đã bật, container memory và direct/native usage.
10. **Xác định causal chain:** capacity thiếu, segment imbalance, flushing không hiệu quả hay code churn.
11. **Chọn một thay đổi:** sizing, flushing, agent/framework update hoặc lifecycle fix.
12. **Restart/canary khi cần:** nhiều code cache flags cần được đặt khi khởi động JVM.
13. **Xác nhận:** compiler tiếp tục compile, code cache ổn định, latency/throughput phục hồi và native memory còn headroom.

## 14. Ví dụ chẩn đoán

### 14.1. Ứng dụng lớn, code cache capacity nhỏ

Quan sát:

- Code cache used tăng đều sau startup.
- Nhiều methods được compile.
- Không có generated class explosion.
- Flushing đang bật.
- Sau một thời gian, log báo compiler disabled.

Hướng xử lý:

1. Kiểm tra capacity thực tế và per-segment usage.
2. So sánh với workload production/peak.
3. Đánh giá memory headroom.
4. Thử tăng ReservedCodeCacheSize trong staging.
5. Load test dài hơn warm-up để xác nhận used/free ổn định.

Nếu chỉ tăng capacity và incident biến mất, vẫn cần theo dõi growth rate để biết workload có tiếp tục vượt giới hạn mới hay không.

### 14.2. Dynamic rule engine tạo nhiều class

Quan sát:

- Số generated classes tăng theo số rule versions.
- Nhiều classloaders được tạo trong quá trình reload.
- Code cache và Metaspace cùng tăng.
- Class unloading ít hơn kỳ vọng.

Hướng xử lý:

1. Kiểm tra rule compilation cache và keying.
2. Tránh tạo classloader mới khi không cần.
3. Xác định threads/caches giữ classloader cũ.
4. Thiết kế unload lifecycle cho rule version.
5. Theo dõi class count, Metaspace và code cache sau reload.

Không mặc định tăng code cache là đủ; generated class retention có thể tiếp tục làm cả Metaspace và code cache tăng.

### 14.3. Compiler queue tăng nhưng code cache còn trống

Quan sát:

- Compiler queue dài.
- Code cache còn capacity đáng kể.
- CPU container chạm quota.
- Compilation events có duration cao hoặc tiến triển chậm.

Hướng xử lý:

- Điều tra CPU throttling và host contention.
- Xem số compiler threads và workload.
- Kiểm tra compilation có quá nhiều do dynamic code paths không.
- Không tăng code cache vì vùng nhớ chưa phải bottleneck.

### 14.4. Một segment đầy

Quan sát:

- Profiled heap gần hết.
- Non-profiled heap còn nhiều free bytes.
- Tổng code cache chưa chạm capacity.

Hướng xử lý:

- Xác nhận segmented code cache đang bật và stats chính xác.
- Xem segment size flags và workload compilation tiers.
- Điều chỉnh segment sizing chỉ khi có bằng chứng và tài liệu phù hợp.
- Kiểm tra thay đổi qua canary và theo dõi tất cả heaps.

## 15. Monitoring và alerting

Nên có dashboard theo dõi:

| Nhóm | Metric/Signal |
|---|---|
| Code cache | used, capacity, free, utilization và per-segment usage. |
| Compiler | compilation count/rate, compile duration, queue depth, compiler disabled state. |
| Sweeper | sweeping activity, reclaimed code nếu runtime cung cấp. |
| Class loading | loaded/unloaded class count, classloader count. |
| Runtime | JIT warm-up, deoptimization, CPU usage. |
| Application | throughput, p95/p99 latency, error rate. |
| Process/container | native memory, RSS, memory limit/headroom, CPU throttling. |

### 15.1. Alert theo xu hướng

Một alert tốt có thể kết hợp:

- Code cache utilization cao và tiếp tục tăng.
- Free bytes giảm liên tục.
- Compiler disabled/full warning xuất hiện.
- Compilation rate giảm bất thường so với workload.
- Throughput hoặc latency regression.

Không alert chỉ dựa trên một ngưỡng utilization nếu flushing thường xuyên giữ usage dao động bình thường. Hiệu chỉnh threshold theo runtime và workload.

### 15.2. Ghi nhận theo từng segment

Với segmented code cache, dashboard tổng có thể che giấu một heap đầy. Thu thập từng segment khi JDK cung cấp. Nếu chỉ có tổng stats, ghi rõ giới hạn quan sát.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Code cache đầy nghĩa Java heap hết chỗ. | Code cache là vùng native memory riêng. |
| Tăng Xmx giải quyết code cache full. | Xmx chỉ đặt giới hạn Java heap. |
| Compiler disabled nghĩa ứng dụng dừng ngay. | Code đã compile vẫn có thể chạy; method chưa compile có thể chạy interpreter. |
| Mọi method lập tức deoptimize khi code cache đầy. | Existing compiled code thường tiếp tục chạy; hành vi phụ thuộc runtime. |
| Tổng code cache còn free thì không thể có code heap full. | Một segment có thể đầy trong khi segment khác còn dư. |
| Flushing luôn thu hồi đủ code. | Code đang dùng hoặc không đủ candidate có thể không reclaim được. |
| Tăng ReservedCodeCacheSize không ảnh hưởng memory budget. | Committed code cache góp vào native memory/process footprint. |
| Code cache full chứng minh classloader leak. | Cần class loading/unloading và reachability evidence. |
| Compiler queue dài luôn do code cache đầy. | Có thể do CPU throttling, compiler throughput hoặc workload. |
| NMT thay thế code cache diagnostics. | NMT là góc nhìn native memory tổng quát; code heap stats vẫn cần thiết. |
| Xint là cách khắc phục production. | Nó tắt JIT và thường giảm performance; chỉ hữu ích như thử nghiệm đối chứng. |
| Một lần restart chứng minh lỗi đã hết. | Cần chạy đủ workload/warm-up và theo dõi growth trend. |

## 17. Checklist chẩn đoán code cache

- JDK vendor/version/build chính xác là gì?
- Có log CodeCache is full hoặc compiler disabled không?
- Code cache tổng used/free/capacity ra sao?
- Segment nào đang đầy nếu segmented code cache bật?
- ReservedCodeCacheSize hiện tại là bao nhiêu?
- UseCodeCacheFlushing đang có giá trị nào?
- Sweeper có hoạt động và reclaim code không?
- Compiler queue có backlog không?
- CPU usage/throttling có làm compiler threads chậm không?
- Dynamic class/proxy/rule/template generation có tăng không?
- Agent instrumentation hoặc class redefinition có churn cao không?
- Classloaders cũ có được unload không?
- Metaspace và native memory có tăng cùng code cache không?
- Có đủ container memory headroom nếu tăng capacity không?
- Thay đổi được kiểm tra bằng long-running workload/canary chưa?
- Compiler activity, throughput và p95/p99 đã phục hồi chưa?

## 18. Bài thực hành: mô phỏng và xác nhận code cache pressure

Mục tiêu là biết cách quan sát code cache và xác nhận mối liên hệ giữa compiler activity với performance. Không cố làm đầy code cache trên production.

### 18.1. Chuẩn bị môi trường test

Chọn một HotSpot JDK có hỗ trợ các diagnostics cần dùng. Ghi lại:

- JDK vendor/version.
- OS/architecture.
- Heap size.
- Code cache flags.
- GC collector.
- CPU/memory limits.
- Agents đang bật.

Kiểm tra commands:

~~~bash
jcmd <pid> help
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
~~~

### 18.2. Ghi baseline

Nếu Compiler.codecache được hỗ trợ:

~~~bash
jcmd <pid> Compiler.codecache
~~~

Ghi lại capacity, used, free và từng segment nếu output cung cấp. Đồng thời lấy compilation queue nếu runtime hỗ trợ:

~~~bash
jcmd <pid> Compiler.queue
~~~

### 18.3. Ghi JFR

~~~bash
jcmd <pid> JFR.start name=codecache-lab settings=profile duration=180s filename=codecache-lab.jfr
jfr summary codecache-lab.jfr
jfr metadata codecache-lab.jfr
~~~

Kiểm tra event compilation/deoptimization/class loading có mặt không. Không giả định profile mặc định bật mọi event.

### 18.4. Chạy workload có kiểm soát

Chạy một workload đại diện có nhiều method hot hoặc dynamic code generation được giới hạn rõ ràng. Không tạo vô hạn classes hoặc làm cạn native memory của máy test. Theo dõi:

- Code cache used/free.
- Per-segment usage.
- Compilation rate/queue.
- Class loading/unloading.
- CPU và memory.
- Throughput và latency.

### 18.5. Thử nghiệm capacity trong staging

Nếu baseline chứng minh code cache capacity là bottleneck, chạy một cấu hình canary với ReservedCodeCacheSize lớn hơn. Giữ JDK, workload, heap, GC và CPU tương đương.

So sánh:

| Chỉ số | Baseline | Candidate |
|---|---|---|
| Code cache capacity | Ghi thực tế | Ghi thực tế |
| Peak used/free | Ghi thực tế | Ghi thực tế |
| Compiler disabled | Có/không | Có/không |
| Compilation rate | Ghi thực tế | Ghi thực tế |
| Throughput | Ghi thực tế | Ghi thực tế |
| p95/p99 latency | Ghi thực tế | Ghi thực tế |
| Process/container memory | Ghi thực tế | Ghi thực tế |

Không chỉ so sánh peak code cache. Candidate phải tiếp tục compile và không làm process vượt memory budget.

### 18.6. Viết kết luận

Ghi:

- Symptom ban đầu.
- Bằng chứng code cache/segment full.
- Compiler queue và JFR findings.
- Nguyên nhân khả dĩ.
- Thay đổi được thử.
- Tác động tới native memory.
- Kết quả throughput/latency.
- Điều kiện cần theo dõi sau deploy.

## 19. Tự kiểm tra

**Tình huống 1:** JVM báo code cache full nhưng heap còn nhiều. Có mâu thuẫn không?

**Gợi ý:** Không. Code cache là vùng native memory riêng, không phải Java heap.

**Tình huống 2:** Compiler bị disabled. Các method đã compile có dừng chạy không?

**Gợi ý:** Thường vẫn tiếp tục chạy; method chưa có compiled code có thể ở interpreter hoặc không được compile tiếp. Kiểm tra hành vi cụ thể của JDK.

**Tình huống 3:** Tổng code cache còn 30 MiB free nhưng profiled heap đã đầy. Có thể còn lỗi không?

**Gợi ý:** Có. Segment cần cấp phát có thể hết chỗ dù segment khác còn free.

**Tình huống 4:** Compiler queue tăng, code cache còn nhiều capacity, CPU container chạm quota. Nên điều tra gì?

**Gợi ý:** Compiler threads có thể thiếu CPU; kiểm tra cgroup throttling và compilation throughput trước khi tăng code cache.

**Tình huống 5:** Code cache và Metaspace cùng tăng khi rule engine reload. Điều gì cần xem?

**Gợi ý:** Generated class count, classloader lifecycle, class unloading và references giữ loader cũ.

**Tình huống 6:** Bật flushing nhưng code cache vẫn đầy. Vì sao?

**Gợi ý:** Không có đủ code có thể reclaim, segment bị đầy, code đang active hoặc code generation vượt khả năng thu hồi.

**Tình huống 7:** Có nên tăng ReservedCodeCacheSize lên rất lớn ngay lập tức?

**Gợi ý:** Không. Đọc stats, xác nhận memory headroom và thử một giá trị có cơ sở trong staging/canary.

**Tình huống 8:** NMT báo nhóm Code lớn. Có đủ để biết segment nào đầy không?

**Gợi ý:** Không. NMT cung cấp góc nhìn native memory; dùng code cache-specific diagnostics để xem per-heap usage.

## Kết luận

Code cache là vùng native memory của HotSpot dùng để lưu compiled methods và các code blobs do VM sinh ra. Khi code cache hoặc một segment của nó cạn dung lượng, JVM có thể không tiếp tục biên dịch method mới; code đã biên dịch thường vẫn chạy, còn method mới có thể tiếp tục ở interpreter hoặc mức tối ưu thấp hơn, làm warm-up, throughput và latency suy giảm. Chẩn đoán cần phân biệt code cache với Java heap, Metaspace và compiler queue; đọc Compiler.codecache, flags, sweeping/flushing, JFR compilation events và class loading/unloading. Nguyên nhân có thể là capacity thấp, segment imbalance, dynamic class generation, instrumentation churn hoặc classloader lifecycle. Chỉ tăng ReservedCodeCacheSize khi số liệu chứng minh cần thêm capacity và process còn native memory headroom; đồng thời sửa nguồn code generation không cần thiết nếu có. Xác nhận bằng workload dài hạn rằng compiler tiếp tục hoạt động, code cache ổn định và hiệu năng ứng dụng phục hồi.
