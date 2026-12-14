# Timeout, hết bộ nhớ và phân tích bị bỏ qua một phần

Một lần chạy phân tích tĩnh Java có thể kết thúc trước khi hoàn thành vì timeout, hết bộ nhớ hoặc một phần module/task bị bỏ qua. Những tình huống này thường xuất hiện khi dự án lớn dần, thêm dependency, tăng số rule liên thủ tục hoặc chuyển pipeline sang runner có giới hạn tài nguyên. Nếu chỉ nhìn thấy job đỏ hoặc một report rỗng, nhóm rất dễ chẩn đoán sai nguyên nhân và kết luận nhầm rằng code đã được quét sạch.

Cần phân biệt ba câu hỏi: **tiến trình có chạy được không, analyzer đã kiểm tra phần nào, và kết quả có được lưu đầy đủ không**. Timeout không tự chứng minh analyzer có lỗi; tăng heap không giải quyết mọi loại OOM; task bị skip không phải scan thành công; report một phần không đại diện cho toàn repository.

Bài học **“Timeout, hết bộ nhớ và phân tích bị bỏ qua một phần”** thuộc chương **Khắc phục sự cố** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Module giúp hiểu nguyên lý phân tích tĩnh mã nguồn và bytecode Java, luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, quy tắc phát hiện lỗi và nguy cơ bảo mật; đồng thời học đọc cảnh báo và tích hợp analyzer vào IDE, build, CI.

Sau bài học, bạn có thể:

- Phân loại timeout, Java heap OOM, metaspace, native-memory/thread failure, crash và cancellation.
- Xác định tiến trình JVM nào thực sự hết tài nguyên: Gradle daemon, Maven, worker, compiler, test JVM hay analyzer process.
- Đọc log, exit code, GC log, heap dump và scan manifest để tìm nguyên nhân.
- Điều chỉnh heap, worker concurrency, fork count, scope và timeout có căn cứ.
- Phân biệt task failed, skipped, up-to-date, partial và completed.
- Bảo toàn report/log đã tạo khi job thất bại.
- Tránh đánh dấu finding cũ là resolved khi module chưa được quét.
- Xây dựng quy trình tái hiện, xử lý và xác minh sau khi khắc phục.

## 1. Nhận diện đúng vấn đề trước khi thay cấu hình

Một build Java thường gồm nhiều tiến trình và nhiều bước:

```mermaid
flowchart TD
    A["CI runner / container"] --> B["Gradle hoặc Maven"]
    B --> C["Compile / annotation processors"]
    B --> D["Analyzer plugin hoặc task"]
    D --> E["Analyzer worker JVM"]
    C --> F["Class files / classpath"]
    F --> E
    E --> G["Control-flow / call graph / data-flow"]
    G --> H["Rule evaluation"]
    H --> I["Report serialization"]
    I --> J["Artifact upload"]
```

Không phải dự án nào cũng tạo worker JVM riêng. Một số analyzer chạy ngay trong Gradle/Maven daemon; số khác fork process hoặc dùng worker API. Điều này quan trọng vì **đặt heap cho Maven/Gradle không nhất thiết đặt heap cho analyzer JVM được fork riêng**.

Một lần chạy có thể gặp sự cố ở bất kỳ bước nào:

- Dependency resolution chậm hoặc không hoàn tất.
- Compile hoặc annotation processing tốn nhiều bộ nhớ.
- Analyzer dựng call graph quá lâu.
- Một rule tạo quá nhiều path hoặc trạng thái.
- JVM hết heap hoặc metaspace.
- Container bị hệ điều hành giới hạn/kết thúc.
- Report serializer không ghi được file.
- Upload artifact timeout sau khi scan đã xong.
- Task bị skip vì dependency thất bại hoặc cấu hình điều kiện.

**Không nên tăng mọi giới hạn cùng lúc.** Trước tiên cần xác định bước dừng, tiến trình liên quan, loại tài nguyên và phạm vi đã được xử lý.

## 2. Phân biệt các kiểu thất bại

| Hiện tượng | Dấu hiệu thường gặp | Ý nghĩa ban đầu |
| --- | --- | --- |
| **Task/job timeout** | CI báo timeout, task bị interrupt hoặc process bị dừng | Vượt giới hạn thời gian của job/task hoặc analyzer |
| **Java heap OOM** | `OutOfMemoryError: Java heap space` | Heap của một JVM không đủ cho object đang sống |
| **GC overhead** | `OutOfMemoryError: GC overhead limit exceeded` | JVM dành phần lớn thời gian cho GC nhưng thu hồi được rất ít heap |
| **Metaspace OOM** | `OutOfMemoryError: Metaspace` | Không gian metadata class của JVM không đủ |
| **Direct buffer OOM** | `OutOfMemoryError: Direct buffer memory` | Bộ nhớ direct buffer ngoài Java heap không đủ |
| **Native thread failure** | `unable to create native thread` | Hệ điều hành/container không cấp thêm thread hoặc tài nguyên liên quan |
| **Stack overflow** | `StackOverflowError` | Stack thread bị cạn, thường do đệ quy hoặc call cycle không được kiểm soát |
| **Process killed** | Runner mất process, đôi khi exit code như 137 trên Linux | Có thể do OOM killer/container hoặc tín hiệu kết thúc; cần log runner để xác nhận |
| **Analyzer crash** | Exception/stack trace trong engine, không nhất thiết là OOM | Lỗi nội bộ, input bất thường, plugin incompatibility hoặc bug |
| **Partial analysis** | Một số module/rule hoàn tất, phần khác timeout/skip | Kết quả chỉ bao phủ một phần scope |
| **Report/upload failure** | Scan đã xong nhưng file không được lưu bền vững | Lỗi ở bước persistence, không nhất thiết là lỗi phân tích |

Các thông báo trên là dấu hiệu để điều tra, không phải kết luận cuối cùng. Ví dụ exit code 137 thường liên quan process nhận SIGKILL trên Linux, nhưng không tự chứng minh nguyên nhân là OOM; cần xem memory events, runner logs và container diagnostics. Trên hệ điều hành hoặc CI khác, cách biểu diễn có thể khác.

## 3. Xác định đúng JVM bị thiếu tài nguyên

Trong build Java có thể có nhiều JVM độc lập:

| Tiến trình | Công việc | Cấu hình cần kiểm tra |
| --- | --- | --- |
| **Gradle daemon** | Điều phối build, load plugin và thực thi task trong daemon | `org.gradle.jvmargs` |
| **Gradle worker/forked process** | Chạy compiler, analyzer hoặc plugin được fork | Worker/plugin-specific JVM options |
| **Maven JVM** | Chạy Maven core và plugin trong cùng process | `MAVEN_OPTS` hoặc cấu hình JVM Maven |
| **Surefire/Failsafe fork** | Chạy test trong JVM riêng | `argLine`, `forkCount`, cấu hình plugin |
| **Compiler/annotation processor fork** | Compile hoặc xử lý source trong process riêng | Cấu hình compiler/plugin tương ứng |
| **Analyzer server/CLI** | Chạy engine độc lập | JVM options của sản phẩm/analyzer |
| **CI container/runner** | Giới hạn tổng memory, CPU, process và thời gian | Runner/container resource limits |

Ví dụ: log Maven báo OOM có thể xuất phát từ Maven JVM, nhưng cũng có thể từ test JVM fork. Thêm heap vào `MAVEN_OPTS` chỉ tăng heap cho Maven process; nếu process con của Surefire mới là nơi hết heap, phải điều chỉnh cấu hình fork tương ứng.

### Cách xác định process

- Đọc stack trace và tên process trong log.
- Xem command line của JVM nếu runner cho phép.
- Kiểm tra Gradle daemon log hoặc Maven debug log.
- Xem plugin có `fork`, worker process hoặc external CLI không.
- Đối chiếu timestamp giữa task bắt đầu, OOM, daemon termination và job failure.
- Nếu có nhiều process, ghi PID/role và memory limit riêng.

Không gộp mọi sự cố thành “build cần thêm RAM”. **Heap của một JVM và memory limit của container là hai giới hạn khác nhau.**

## 4. Timeout: tìm giai đoạn chậm thay vì chỉ tăng thời gian

Timeout có thể phát sinh ở nhiều lớp:

1. **CI job timeout:** toàn bộ job vượt giới hạn nền tảng.
2. **Step/command timeout:** một lệnh hoặc wrapper bị dừng.
3. **Build-tool task timeout:** task/plugin có timeout riêng.
4. **Analyzer internal timeout:** engine dừng một phase hoặc module theo budget.
5. **Dependency/network timeout:** tải artifact hoặc gọi service không hoàn tất.
6. **Report upload timeout:** scan xong nhưng artifact service phản hồi chậm.

### Chia thời gian theo phase

Ghi lại thời lượng của:

- Checkout và khởi tạo JDK.
- Dependency resolution.
- Compile main/test và annotation processing.
- Indexing/source parsing.
- Classpath/type resolution.
- Control-flow và call-graph construction.
- Data-flow/taint/path exploration.
- Rule evaluation.
- Report serialization.
- Artifact upload.

Nếu compile chiếm phần lớn thời gian, tối ưu analyzer sẽ không giải quyết nguyên nhân. Nếu thời gian tăng đột biến ở call graph hoặc một rule cụ thể, hãy điều tra module, entrypoint, framework model và rule đó.

### So sánh trên cùng điều kiện

Để nhận ra regression hiệu năng, ghi:

- Commit SHA.
- JDK, build tool, analyzer và ruleset version.
- Runner image, CPU, memory limit.
- Module/source set và số lượng class.
- Cache cold/warm.
- Số worker và mức parallelism.
- Timeout cấu hình và thời điểm timeout thực tế.

So sánh hai lần chạy trên runner khác nhau hoặc cache khác nhau có thể gây kết luận sai.

### Khi nào tăng timeout?

Tăng timeout có thể hợp lý khi:
- Phân tích đã tiến triển đều và chỉ vượt budget một chút.
- Runner có đủ CPU/memory.
- Scope lớn hơn dự kiến nhưng hợp lệ.
- Một bước mạng có độ trễ biến động và đã có retry phù hợp.

Không nên chỉ tăng timeout khi:
- Task đứng yên ở cùng phase.
- Memory tăng liên tục tới giới hạn.
- Một rule tạo path explosion.
- Dependency bị treo hoặc retry vô hạn.
- Analyzer lặp lại cùng một module mà không tiến triển.
- CI đang dùng runner quá nhỏ hoặc concurrency quá cao.

**Timeout dài hơn chỉ giúp nếu công việc có khả năng hoàn tất.** Nếu nguyên nhân là path explosion hoặc deadlock, thời gian dài hơn có thể chỉ làm lãng phí tài nguyên.

## 5. Đọc dấu hiệu Java OutOfMemoryError

Không phải mọi `OutOfMemoryError` đều là Java heap.

### Java heap space

Ví dụ:

```text
java.lang.OutOfMemoryError: Java heap space
```

JVM không thể cấp thêm object trên heap. Nguyên nhân có thể gồm:

- Project lớn, nhiều AST/IR/node được giữ đồng thời.
- Call graph hoặc data-flow state quá lớn.
- Rule tạo nhiều path/traces.
- Plugin giữ report/finding trong bộ nhớ tới cuối task.
- Nhiều module hoặc task chạy song song.
- Cache hoặc object bị giữ tham chiếu quá lâu.
- Một vòng lặp làm tích lũy object ngoài dự kiến.

Tăng `-Xmx` có thể giúp nếu process có memory headroom và object graph hợp lệ. Nếu container chỉ có 4 GB nhưng tăng heap lên 6 GB, process có thể bị hệ điều hành kill trước khi JVM báo heap OOM.

### GC overhead limit exceeded

Thông báo này cho thấy JVM gần như không còn tiến triển hữu ích vì GC liên tục chạy mà không thu hồi đủ bộ nhớ. Hãy xem GC log và heap dump để biết loại object giữ heap. Tắt GC overhead limit không phải cách sửa gốc; nó có thể chỉ kéo dài thời gian trước khi heap cạn hoàn toàn.

### Metaspace

```text
java.lang.OutOfMemoryError: Metaspace
```

Metaspace lưu metadata của class. Có thể liên quan tới:
- Quá nhiều class được load.
- Classloader/plugin được tạo lặp lại.
- Framework hoặc analyzer load nhiều implementation.
- Giới hạn metaspace quá thấp.

Tăng `MaxMetaspaceSize` chỉ khi có headroom và dữ liệu cho thấy metadata thực sự cần nhiều hơn. Nếu classloader leak hoặc plugin load class không kiểm soát, tăng giới hạn chỉ trì hoãn sự cố.

### Direct buffer memory

Direct buffer dùng vùng memory ngoài heap. Analyzer hoặc thư viện có thể dùng NIO/mapped buffer. Tăng `-Xmx` không trực tiếp giải quyết giới hạn direct memory. Cần xem stack trace, library và cấu hình direct memory nếu JVM/tool hỗ trợ.

### Unable to create native thread

Nguyên nhân có thể là:
- Số worker/thread quá cao.
- Nhiều build chạy đồng thời trên cùng runner.
- Process/thread limit của container hoặc OS.
- Stack mỗi thread quá lớn so với memory budget.
- Native memory đã cạn.

Giảm worker concurrency hoặc fork count thường đáng thử trước khi tăng heap. Đây là lỗi tài nguyên native/process; không nên mặc định tăng `-Xmx`.

### StackOverflowError

StackOverflow thường xuất hiện khi recursion sâu hoặc vòng gọi đệ quy. Trong analyzer, có thể liên quan plugin/rule hoặc input gây recursion bất thường. Tăng `-Xss` đôi khi thay đổi ngưỡng nhưng không thay thế việc xác định recursion. Hãy lấy stack trace và tìm chuỗi method lặp lại.

## 6. Tính memory budget cho cả runner

Một container chạy build không chỉ chứa heap của một JVM.

Có thể ước lượng tổng sử dụng:

```text
Runner memory
  >= Gradle/Maven JVM heap + metaspace + native
   + analyzer worker JVM(s)
   + compiler/test JVM(s)
   + OS/container overhead
   + file cache and other processes
```

Đây là mô hình lập ngân sách, không phải công thức cấp phát chính xác. Mức tiêu thụ phụ thuộc workload, GC, class metadata, thread stack, direct buffers, native library và runner.

### Ví dụ

Runner có giới hạn 8 GiB. Gradle daemon được cấp heap 3 GiB, hai analyzer worker mỗi process có thể dùng tới 2 GiB, còn compiler/test và OS cần thêm memory. Tổng giới hạn danh nghĩa đã vượt ngân sách trước khi tính metaspace/native. Dù từng JVM có vẻ hợp lý, toàn container vẫn có thể bị kill.

Cách xử lý:
- Giảm số analyzer worker chạy song song.
- Tách test và static analysis thành job riêng nếu phù hợp.
- Cấp runner có memory lớn hơn khi workload thực sự cần.
- Đặt heap theo từng process.
- Để lại headroom cho native memory và OS.
- Tránh chạy nhiều matrix job trên runner tự host có tài nguyên dùng chung mà không giới hạn concurrency.

## 7. Thu thập bằng chứng trước khi thay heap

Khi nghi ngờ OOM, thu thập:

- Full stack trace và timestamp.
- JVM command line/flags.
- Heap dump nếu có.
- GC log.
- Memory limit của container/runner.
- Process list và peak RSS nếu nền tảng cung cấp.
- Gradle/Maven/analyzer logs.
- Số module/class và task chạy song song.
- Report/manifest cho biết scope đã hoàn tất.

### Bật heap dump và GC log

Với JDK hiện đại, có thể dùng các JVM options minh họa sau:

```text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/path/to/diagnostics
-Xlog:gc*:file=/path/to/diagnostics/gc.log:time,uptime,level,tags
```

- `HeapDumpOnOutOfMemoryError` yêu cầu JVM tạo heap dump khi xảy ra OOM mà JVM xử lý được.
- `HeapDumpPath` chỉ nơi ghi dump; thư mục phải tồn tại và có đủ dung lượng/quyền.
- `-Xlog:gc*` ghi GC log trên JDK 9 trở lên; cú pháp có thể khác theo phiên bản JDK.

Heap dump có thể chứa source-derived data, tên class, chuỗi, dữ liệu test hoặc thông tin nhạy cảm. Giới hạn quyền truy cập và retention; không upload công khai. Heap dump cũng có thể rất lớn và việc ghi dump cần dung lượng đĩa cùng thời gian.

## 8. Gradle: heap, worker và daemon

Gradle daemon có JVM options riêng, thường đặt trong `gradle.properties`:

```properties
org.gradle.jvmargs=-Xmx3g -XX:MaxMetaspaceSize=768m -XX:+HeapDumpOnOutOfMemoryError -Dfile.encoding=UTF-8
org.gradle.workers.max=2
```

Đây là cấu hình minh họa, không phải giá trị mặc định hay mức khuyến nghị cho mọi runner. Điều chỉnh theo memory limit, số JVM fork và kết quả đo. Không copy `-Xmx3g` vào runner nhỏ mà không tính tổng memory.

Một số lựa chọn chẩn đoán:

```bash
./gradlew --version
./gradlew --status
./gradlew --no-daemon --max-workers=1 --console=plain check
```

- `--version` cho biết Gradle/JVM đang dùng.
- `--status` hiển thị daemon của phiên bản Gradle tương ứng.
- `--max-workers=1` giúp kiểm tra xem lỗi có liên quan parallelism hay không.
- `--no-daemon` có thể hữu ích cho một lần tái hiện cô lập, nhưng Gradle vẫn có thể tạo single-use daemon để áp dụng JVM settings.

### Giảm parallelism có mục tiêu

Nếu `unable to create native thread` hoặc container OOM xuất hiện khi nhiều task đồng thời, thử giảm `org.gradle.workers.max` hoặc `--max-workers`. Có thể tạm tắt parallel project execution để xác định quan hệ. Khi đã biết nguyên nhân, đặt mức song song phù hợp với runner thay vì giữ cấu hình chậm không cần thiết.

### Dùng --continue đúng mục đích

```bash
./gradlew --no-daemon --continue check --console=plain
```

`--continue` giúp Gradle cố chạy các task độc lập sau khi task khác thất bại. Nó không làm analyzer đang timeout hoàn tất, không phục hồi JVM đã chết và không biến task bị skip thành pass. Nếu analyzer bị OOM, những task không phụ thuộc vẫn có thể chạy; kết quả tổng thể vẫn phải ghi analysis incomplete/failed.

## 9. Maven: MAVEN_OPTS không phải cấu hình cho mọi JVM con

`MAVEN_OPTS` truyền JVM options cho Maven process. Ví dụ:

```bash
export MAVEN_OPTS="-Xmx3g -XX:MaxMetaspaceSize=768m -XX:+HeapDumpOnOutOfMemoryError"
mvn -B -e -Dstyle.color=never verify
```

Ví dụ trên dùng shell kiểu Unix; trên Windows cần cú pháp đặt environment variable tương ứng. Các giá trị heap chỉ mang tính minh họa.

Nếu Surefire/Failsafe fork JVM để chạy test, cấu hình `argLine`, `forkCount` và plugin version có thể ảnh hưởng process con. Analyzer plugin cũng có thể fork riêng. Cần xem log để biết OOM xảy ra ở Maven core, test fork hay analyzer process.

### Giảm concurrency khi điều tra

Với multi-module reactor, Maven có thể chạy song song nếu dùng `-T`. Để chẩn đoán, chạy tuần tự:

```bash
mvn -B -e -T 1 verify
```

Nếu lỗi chỉ xuất hiện khi tăng `-T`, kiểm tra tổng số JVM/worker và memory của runner. Khi khắc phục, có thể tăng concurrency dần và đo lại.

### --fail-at-end không phải cách chữa timeout

`--fail-at-end` cho phép Maven tiếp tục các project reactor độc lập phù hợp sau lỗi, rồi vẫn báo build failure. Nó không làm phase sau trong module đã thất bại tự chạy, không kéo dài timeout và không phục hồi analyzer process đã chết.

## 10. Điều tra analyzer chậm do scope hoặc path explosion

Một analyzer có thể tiêu thụ thời gian/memory tăng nhanh khi:
- Call graph quá lớn hoặc entrypoint không được giới hạn hợp lý.
- Reflection/dynamic dispatch làm số target tăng mạnh.
- Một rule tạo quá nhiều path qua nhiều nhánh điều kiện.
- Taint propagation đi qua nhiều wrapper/collection.
- Framework model quá rộng hoặc thiếu summary khiến phân tích phải mở rộng nhiều.
- Một module chứa generated source rất lớn.
- Dependency/classpath có nhiều phiên bản hoặc resolution không ổn định.

### Cách khoanh vùng

1. So thời gian theo module và task.
2. Xem analyzer có log phase/progress hoặc per-rule timing không.
3. Chạy cùng commit với một module nhỏ hơn để xác định scale.
4. Kiểm tra rule nào làm tăng runtime hoặc finding/path count.
5. Xác minh entrypoints, exclusions và framework models.
6. Kiểm tra classpath, duplicate classes và generated source.
7. Thử cấu hình parallelism thấp hơn để tách vấn đề memory contention.
8. Nếu tool hỗ trợ, bật profiling/diagnostic mode trong một lần chạy có giới hạn.

### Không loại rule bảo mật chỉ để job xanh

Có thể giảm scope tạm thời để khoanh vùng, nhưng phải ghi rõ rule/module nào bị loại và kết quả là partial. Trước khi bỏ một rule khỏi CI, đánh giá impact, owner, thời hạn và phương án kiểm tra thay thế. Không gọi một scan thiếu rule quan trọng là scan đầy đủ.

## 11. Phân tích bị bỏ qua một phần: đọc trạng thái task

Một build có thể hoàn tất nhưng không phải mọi analyzer đều chạy.

| Task outcome | Ý nghĩa | Có thể kết luận scan sạch không? |
| --- | --- | --- |
| `SUCCESS` / `COMPLETED` | Task thực thi và hoàn thành | Chỉ trong scope/rule đã xác minh |
| `SUCCESS_NO_FINDINGS` | Analyzer hoàn tất và report hợp lệ, không có finding | Có thể kết luận không có finding trong scope đã quét |
| `FAILED` | Task đã chạy nhưng thất bại | Không |
| `SKIPPED` | Build tool không thực thi task | Không |
| `UP_TO_DATE` | Build tool xác định output không cần tạo lại | Chỉ chấp nhận nếu input/output/cache identity hợp lệ và chính sách cho phép |
| `NO_SOURCE` | Task không có source phù hợp theo cấu hình | Không suy ra source set khác đã được quét |
| `PARTIAL` | Chỉ một phần module/rule/path hoàn tất | Không |
| `TIMED_OUT` | Vượt budget thời gian | Không |
| `CANCELLED` | Bị hủy bởi người dùng/CI | Không |
| `REPORT_INVALID` | Có file nhưng parse/validate thất bại | Không |
| `UPLOAD_FAILED` | Report local có thể đã tạo nhưng chưa lưu bền vững | Không thể khẳng định artifact đã được lưu |

`UP_TO_DATE` có thể là kết quả hợp lệ của incremental build nếu build system xác minh input/output và cache. Tuy nhiên, nếu output cache đến từ commit hoặc cấu hình khác, hoặc task bị cấu hình sai, không được xem đó là bằng chứng cho revision hiện tại. Hãy ghi rõ policy về cache và tính tái lập.

### Các nguyên nhân task bị skipped

- Task phụ thuộc vào compile/test đã thất bại.
- Condition như `onlyIf` hoặc profile không được bật.
- Plugin không được apply cho module đó.
- Source set không tồn tại hoặc không khớp pattern.
- Analyzer task không được gắn vào lifecycle `check`/`verify`.
- CI matrix chỉ chạy một số module.
- Job bị cancel hoặc timeout trước khi tới task.
- Build cache/incremental state làm task up-to-date.
- Module bị exclude trong settings hoặc reactor.

Đọc task graph và build log để xác định nguyên nhân. Đừng chỉ nhìn summary cuối cùng.

## 12. Dùng scan manifest để biểu diễn phần đã và chưa quét

Với dự án multi-module, report finding cần đi cùng manifest cho biết scope.

Ví dụ:

```yaml
run:
  commit: "REPLACE_WITH_COMMIT"
  analyzer: "ExampleAnalyzer 5.2.1"
  expected_modules: 4
  analysis_status: "PARTIAL"
  modules:
    api:
      compile: "COMPLETED"
      analysis: "COMPLETED"
      report: "STORED"
    service:
      compile: "COMPLETED"
      analysis: "COMPLETED_WITH_FINDINGS"
      report: "STORED"
    worker:
      compile: "FAILED"
      analysis: "NOT_RUN"
      report: "NOT_PRODUCED"
      reason: "BYTECODE_UNAVAILABLE"
    integration:
      compile: "COMPLETED"
      analysis: "TIMED_OUT"
      report: "PARTIAL"
      reason: "ANALYSIS_BUDGET_EXCEEDED"
```

Đây là schema minh họa, không phải định dạng bắt buộc của tool. Ý nghĩa:

- `api` được quét và report lưu.
- `service` hoàn tất phân tích, có finding và report được lưu.
- `worker` không có bytecode hợp lệ nên analyzer không chạy.
- `integration` chỉ có kết quả một phần do timeout.

Overall status phải là `PARTIAL` hoặc `INCOMPLETE`. Không dùng report của hai module đã hoàn tất để kết luận cả bốn module sạch.

## 13. Vì sao không có report không có nghĩa là không có finding?

Một report không tồn tại hoặc rỗng có thể do:

- Analyzer chưa chạy.
- Task bị skip.
- Analyzer crash trước khi serialize.
- Timeout trước khi ghi report.
- Report được ghi ở path khác.
- Report format bị tắt.
- File bị xóa bởi `clean` hoặc cleanup.
- Upload glob không khớp.
- Report parse/convert thất bại.
- Analyzer hoàn tất thật sự nhưng không có finding.

Chỉ trường hợp cuối mới có thể kết luận không có finding trong scope đã xác minh. Vì vậy, cần kết hợp **task outcome, report validity, scan scope và upload status**.

### Report partial vẫn có giá trị nếu được gắn nhãn đúng

Nếu analyzer đã hoàn tất ba trong năm module và tạo report cho ba module, hãy lưu report đó với trạng thái partial. Nó có thể giúp triage các finding đã thấy. Nhưng không được dùng để:
- Đánh dấu hai module còn lại sạch.
- Cập nhật baseline như thể full scan.
- Tính recall toàn dự án.
- Cho quality gate pass nếu policy yêu cầu full coverage.

## 14. Giữ report khi timeout hoặc OOM

Một pipeline nên thu thập bằng chứng sau khi bước kiểm tra thất bại:

- Console/build log.
- Analyzer log.
- Test report nếu test đã chạy.
- Static-analysis report đã tạo.
- Heap dump/GC log nếu được phép.
- Scan manifest và task outcomes.
- CI metadata: commit, run ID, runner, timeout và retry.
- Upload status.

### GitHub Actions: thu thập sau failure

Ví dụ khái niệm:

```yaml
- name: Run static analysis
  id: analysis
  continue-on-error: true
  run: |
    mkdir -p ci-reports/logs
    set -o pipefail
    ./gradlew --no-daemon --continue check --console=plain 2>&1 \
      | tee ci-reports/logs/gradle-check.log

- name: Upload diagnostics
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: static-analysis-diagnostics
    path: |
      ci-reports/**
      **/build/reports/**
      **/build/test-results/**
      **/build/diagnostics/**
    if-no-files-found: warn
    retention-days: 14

- name: Restore analysis failure
  if: always() && steps.analysis.outcome == 'failure'
  run: exit 1
```

Ví dụ dùng các action version minh họa; tổ chức nên pin action theo chính sách supply-chain. `continue-on-error` cho phép bước upload chạy sau failure; `outcome` vẫn cho biết bước gốc thất bại; bước cuối khôi phục failure để upload thành công không biến kiểm tra thành pass. `pipefail` giữ exit code lỗi khi output đi qua `tee`.

### Giới hạn khi runner bị kill

Nếu container hoặc runner bị terminate đột ngột, bước upload `always()` có thể không chạy. Không có cơ chế trong cùng process bảo đảm upload khi máy đã mất. Với pipeline quan trọng, cân nhắc log streaming hoặc lưu diagnostics theo cơ chế nền tảng trước khi job kết thúc. Ghi rõ artifact nào chưa được lưu.

### Bảo vệ heap dump và log

Heap dump có thể chứa dữ liệu nhạy cảm. Không upload rộng toàn bộ workspace. Hạn chế quyền đọc, retention và tải xuống; chỉ giữ file cần thiết cho điều tra. Nếu dung lượng lớn, kiểm tra quota và disk space trước khi bật dump trên mọi job.

## 15. Retry: khi nào nên chạy lại?

Retry hữu ích cho lỗi hạ tầng tạm thời, nhưng không phải giải pháp cho lỗi lặp lại có nguyên nhân xác định.

| Sự cố | Retry có thể hữu ích? | Việc cần làm |
| --- | --- | --- |
| Runner/network transient | Có | Retry có giới hạn, lưu attempt riêng |
| Dependency repository chập chờn | Có thể | Kiểm tra cache, repository status và checksum |
| Timeout do runner bận | Có thể | Chọn runner phù hợp, ghi tài nguyên và thời gian |
| Heap OOM lặp lại cùng phase | Thường không nếu giữ cấu hình | Thu dump/log, điều chỉnh memory/scope/parallelism |
| Analyzer bug tái hiện trên cùng input | Không nên lặp vô hạn | Lưu minimal reproducer, version và stack trace |
| Ruleset gây path explosion | Không nếu không thay điều kiện | Khoanh rule/model, sửa cấu hình có review |
| Module compile thất bại | Không tự khắc phục | Sửa build/source/dependency trước |
| Report upload transient | Có thể | Retry upload artifact riêng nếu file còn tồn tại |

Mỗi retry cần `attempt_id` riêng. Không trộn report partial của attempt 1 với report complete của attempt 2 nếu chưa ghi rõ nguồn gốc.

## 16. Tối ưu theo thứ tự ít rủi ro

Khi analyzer chậm hoặc thiếu tài nguyên, xử lý theo thứ tự:

1. **Xác minh scope:** có quét nhầm generated/vendor/test code không? Có module trùng hoặc source root thừa không?
2. **Xác minh build graph:** task có chạy lặp, compile lặp hoặc resolve dependency không cần thiết không?
3. **Giảm concurrency để chẩn đoán:** xem OOM/native thread có giảm khi worker ít hơn không.
4. **Đo phase và rule:** tìm bottleneck thật.
5. **Điều chỉnh JVM đúng process:** heap/metaspace/native phù hợp với memory budget.
6. **Chia workload:** module hoặc job lớn có thể tách nếu tool hỗ trợ và vẫn giữ coverage.
7. **Tinh chỉnh rule/model:** chỉ sau khi hiểu tác động tới detection coverage.
8. **Điều chỉnh timeout/runner:** dựa trên thời gian thực đo.
9. **Chạy lại full scope:** xác nhận kết quả cuối cùng đầy đủ và report được lưu.

Không bỏ bước xác minh scan completeness sau khi tối ưu. Một lần chạy nhanh hơn vì bỏ mất một nửa module không phải cải thiện.

## 17. Phân tích incremental và cache

Incremental analysis có thể tiết kiệm thời gian bằng cách chỉ xử lý phần thay đổi hoặc tái sử dụng kết quả đã có. Nhưng cache chỉ an toàn khi key phản ánh đầy đủ input liên quan.

Cần kiểm tra:
- Commit/source revision.
- Analyzer và plugin version.
- Ruleset/config hash.
- JDK/compiler flags.
- Dependency/classpath.
- Module/source set.
- Generated source inputs.
- Analyzer cache schema/version.

Nếu các yếu tố trên thay đổi mà cache key không phản ánh, kết quả cũ có thể bị tái sử dụng sai.

### Khi nào nên thử clean analysis?

Một lần full/clean analysis hữu ích khi:
- Nâng analyzer/ruleset.
- Nghi ngờ cache stale hoặc corrupted.
- Report không khớp source hiện tại.
- Finding biến mất bất thường.
- Module/task bị đánh dấu up-to-date dù input thay đổi.
- Cần tạo baseline mới có thể audit.

Dọn cache có thể làm build chậm hơn và tải lại dependency. Không xóa cache của mọi runner để xử lý một lỗi chưa được xác minh; trước tiên hãy thử một workspace cô lập hoặc job sạch.

## 18. Chẩn đoán khi một module luôn timeout

Nếu chỉ một module gặp timeout, so sánh:

- Số class/source file và generated code.
- Dependency count và classpath size.
- Số entrypoint và framework integration.
- Các rule áp dụng riêng module.
- Số path/finding/traces.
- Cấu hình analyzer module-level.
- Thời gian compile và analysis riêng.
- Memory peak của task/worker.

Một module có nhiều generated code hoặc framework callback có thể tạo call graph lớn. Có thể tách module hoặc cấu hình entrypoint/model rõ hơn nếu tool hỗ trợ. Trước khi loại module khỏi CI, ghi exception có owner, thời hạn và phương án scan thay thế.

### Minimal reproducer

Nếu nghi ngờ bug analyzer:
1. Giữ source/bytecode và dependency tối thiểu có thể tái hiện.
2. Giữ analyzer/plugin/ruleset version.
3. Ghi JVM options và resource limit.
4. Chạy lại với một module hoặc fixture nhỏ.
5. Lưu stack trace, heap/GC evidence và phase cuối.
6. Xác nhận lỗi có lặp lại hay chỉ xảy ra trên runner cụ thể.

Một reproducer nhỏ giúp phân biệt lỗi tool với vấn đề quy mô hoặc cấu hình dự án.

## 19. Bảng quyết định nhanh

| Dấu hiệu | Kiểm tra đầu tiên | Hướng xử lý thường phù hợp |
| --- | --- | --- |
| `Java heap space` | Process/JVM nào OOM? Heap dump/GC log? | Điều chỉnh heap đúng process, giảm parallelism, tìm object/path growth |
| `Metaspace` | Class loading/classloader, giới hạn metaspace | Kiểm tra plugin/class loading, tăng limit có headroom |
| `Direct buffer memory` | Stack trace và native/direct allocation | Kiểm tra thư viện, direct-memory limit và container headroom |
| `unable to create native thread` | Worker count, OS/container thread/process limits | Giảm concurrency/fork count, kiểm tra runner limit |
| `StackOverflowError` | Stack trace lặp method | Điều tra recursion/cycle; không chỉ tăng `-Xss` |
| CI timeout | Phase nào chiếm thời gian? | Profile phase, giảm bottleneck hoặc tăng budget có căn cứ |
| Analyzer internal timeout | Module/rule/path count | Khoanh vùng rule/model/scope, tối ưu có kiểm chứng |
| Task `SKIPPED` | Dependency graph, condition, plugin/lifecycle | Sửa wiring hoặc ghi `NOT_RUN` |
| Task `UP_TO_DATE` bất thường | Input/output/cache identity | Kiểm tra incremental/cache và thử clean run |
| Report rỗng/không có file | Task outcome, report path, serialization | Không kết luận clean; tìm lý do report không được tạo |
| Module partial | Manifest và module status | Giữ `PARTIAL`, chạy lại phần thiếu |
| Upload failed | Local file, glob, quota, permission | Retry upload hoặc báo persistence failure |
| Exit 137 | Runner/container memory events, process logs | Xác minh SIGKILL/OOM killer trước khi tăng heap |

## 20. Ví dụ điều tra end-to-end

Một dự án Gradle có ba module. CI báo job thất bại sau 18 phút. Log cuối có `OutOfMemoryError: Java heap space`. Report Checkstyle của `api` và `service` đã được tạo; SpotBugs ở `worker` không có report.

Không nên kết luận `worker` không có finding. Quy trình điều tra:

1. Xác định OOM thuộc Gradle daemon hay worker JVM từ stack trace/process log.
2. Kiểm tra `org.gradle.jvmargs`, worker count và memory limit của runner.
3. Đọc scan manifest: `api` và `service` completed; `worker` timed out/OOM hoặc chưa chạy.
4. Kiểm tra SpotBugs có phụ thuộc bytecode mới của `worker` hay không.
5. Lưu các report đã tạo, log, heap dump/GC log nếu có.
6. Chạy lại với worker concurrency thấp để xác định memory contention.
7. Nếu `worker` vẫn OOM khi chạy riêng, phân tích classpath, generated source, rule và heap dump.
8. Điều chỉnh JVM của đúng process hoặc chia workload theo hướng tool hỗ trợ.
9. Chạy full scope trên cùng commit và xác minh cả ba module completed.
10. Chỉ khi report hợp lệ và scan manifest đầy đủ mới đánh giá quality gate/baseline.

Kết quả lần đầu phải được ghi `PARTIAL` hoặc `FAILED`; kết quả lần chạy lại có thể `COMPLETED` nếu mọi điều kiện đã đạt. Hai lần chạy cần artifact/run ID riêng.

## 21. Những anti-pattern cần tránh

| Anti-pattern | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Tăng `-Xmx` cho mọi JVM | Có thể làm container vượt memory limit | Xác định process gây lỗi và lập memory budget |
| Tắt GC overhead limit | Kéo dài tình trạng gần cạn heap | Phân tích GC/heap dump và object retention |
| Tăng timeout vô hạn | Runner bị chiếm dụng mà không có tiến triển | Profile phase và đặt budget có căn cứ |
| Giảm rule bảo mật để scan nhanh | Bỏ coverage quan trọng | Khoanh rule, review impact và ghi partial nếu thay đổi scope |
| Coi task skipped là pass | Module không được kiểm tra nhưng vẫn xanh | Gate theo completeness |
| Coi report rỗng là zero findings | False negative trong dashboard | Kiểm tra task outcome và report validity |
| Chạy bytecode analyzer trên class cũ | Finding không gắn với commit hiện tại | Xác minh compile artifact freshness |
| Retry vô hạn | Lặp lại lỗi cấu hình hoặc OOM | Retry giới hạn, phân loại transient/permanent |
| Gộp artifact của nhiều attempt | Report cũ và mới bị trộn | Đặt tên theo run/attempt ID riêng |
| Upload toàn workspace | Lộ dữ liệu và tốn quota | Chỉ upload diagnostics cần thiết |
| Tăng worker count khi OOM | Tăng số process/thread và peak memory | Giảm concurrency để khoanh vùng |
| Cập nhật baseline từ partial scan | Finding ở module thiếu bị xem như resolved | Chỉ cập nhật baseline từ scan đủ điều kiện |
| Bỏ qua module timeout lâu dài | Nợ phân tích bị che giấu | Owner, hạn xử lý và phương án thay thế |
| Xóa cache ngay khi có lỗi | Mất bằng chứng và làm chậm mọi build | Thử workspace sạch có kiểm soát |

## 22. Bài tập thực hành

### Bài 1 — Heap hay container?

Gradle daemon được cấp `-Xmx4g`, runner có giới hạn 4 GiB và còn chạy hai worker analyzer. Vì sao runner có thể bị kill dù heap chưa chạm 4 GiB?

### Bài 2 — OOM ở process con

Maven log cho thấy Surefire fork bị `Java heap space`, còn Maven JVM vẫn sống. Chỉ tăng `MAVEN_OPTS` có chắc giải quyết được không? Cần kiểm tra cấu hình nào?

### Bài 3 — Native thread

Analyzer báo `unable to create native thread`. Có nên tăng `-Xmx` trước tiên không? Nêu ba yếu tố cần kiểm tra.

### Bài 4 — Timeout theo phase

Build mất 4 phút, call graph mất 2 phút nhưng taint analysis tăng từ 3 lên 40 phút sau khi bật một rule mới. Nên điều tra gì trước khi tăng CI timeout?

### Bài 5 — Exit code 137

Job Linux kết thúc với exit code 137. Có thể kết luận chắc chắn OOM killer đã dừng process không? Cần bằng chứng nào?

### Bài 6 — Module bị skip

`compileJava` của module `worker` thất bại, SpotBugs bị skipped, hai module khác có report hợp lệ. Overall analysis status nên là gì?

### Bài 7 — Report rỗng

Một task trả exit code 0 nhưng report không tồn tại. Có thể kết luận không có finding không? Nêu các khả năng cần xác minh.

### Bài 8 — Metaspace

JVM báo `OutOfMemoryError: Metaspace`. Vì sao tăng heap `-Xmx` có thể không giải quyết? Cần xem dữ liệu nào?

### Bài 9 — Stack overflow

Một analyzer plugin tạo stack trace có cùng nhóm method lặp lại nhiều lần. Nên kiểm tra điều gì trước khi tăng `-Xss`?

### Bài 10 — Partial report

Analyzer hoàn thành 7/10 module rồi timeout. Có nên upload report 7 module không? Cần gắn trạng thái và giới hạn nào?

### Bài 11 — Gradle --continue

Task analyzer OOM, test task độc lập vẫn chạy thành công nhờ `--continue`. Overall job có được pass không? Vì sao?

### Bài 12 — Retry

Một task timeout ba lần liên tiếp ở cùng module và cùng phase. Khi nào nên dừng retry và chuyển sang điều tra sâu?

### Bài 13 — Cache

Sau khi nâng ruleset, task được đánh dấu `UP_TO_DATE` và không tạo report mới. Cần xác minh gì trước khi tin output?

### Bài 14 — Giảm scope

Nhóm tắt rule taint liên thủ tục để CI chạy nhanh hơn. Điều gì phải được ghi trong manifest và quality gate?

### Gợi ý đáp án

1. `-Xmx4g` chỉ giới hạn heap của một JVM. Runner còn phải cấp metaspace, native memory, thread stack, direct buffers, OS và hai worker; tổng RSS có thể vượt 4 GiB trước khi heap đầy.
2. Không. `MAVEN_OPTS` cấu hình Maven JVM. Kiểm tra `argLine`, `forkCount`, cấu hình Surefire/Failsafe và JVM options của process con.
3. Kiểm tra worker/thread count, process/thread limit của OS/container, và memory/native headroom hoặc stack mỗi thread. Giảm concurrency để xác định tương quan.
4. Xem rule mới tạo path explosion hay thay đổi model/scope; bật per-rule timing/profiling nếu có; so path count, module và entrypoint. Chỉ tăng timeout khi tiến trình có thể hoàn tất trong budget hợp lý.
5. Không. 137 thường tương ứng 128+SIGKILL trên Linux nhưng cần runner/container memory events, kernel/OOM logs và process diagnostics để xác nhận lý do bị kill.
6. `PARTIAL` hoặc `INCOMPLETE`. Hai module có kết quả hữu ích; `worker` là `NOT_RUN`/`SKIPPED`, không phải pass.
7. Task có thể không tạo report do output format tắt, path khác, no source, serializer không chạy, report upload/cleanup sai hoặc analyzer thực sự không có finding. Kiểm tra task outcome, log, path và report configuration.
8. Heap và metaspace là vùng khác nhau. Xem class loading, classloader lifecycle, plugin/framework load, `MaxMetaspaceSize`, GC/class unloading và process identity.
9. Xem method cycle/recursion trong stack trace, plugin/rule code và input gây lặp. Tăng `-Xss` chỉ thay đổi ngưỡng, không sửa vòng lặp.
10. Có. Upload để phục vụ triage nhưng ghi `PARTIAL`, danh sách 7 module completed và 3 module chưa hoàn tất; không dùng làm full-scan pass hoặc baseline đầy đủ.
11. Không. `--continue` chỉ giúp task độc lập tiếp tục; analyzer đã thất bại nên analysis scope không đầy đủ và job/gate phải giữ failure hoặc incomplete theo policy.
12. Khi cùng lỗi tái hiện với cùng phase/input và không có thay đổi điều kiện; dừng retry tự động, thu logs/dumps và tạo reproducer. Retry chỉ dành cho lỗi transient có giới hạn.
13. Kiểm tra input/output snapshots, cache key, commit, ruleset hash, analyzer/plugin version, source set và report freshness. Chạy clean analysis cô lập nếu có nghi ngờ.
14. Ghi rule bị tắt, module/source set, lý do, người phê duyệt, thời hạn, risk impact và phương án scan thay thế. Overall status phải thể hiện scope thay đổi/partial; không tuyên bố full coverage.

## 23. Checklist khi điều tra timeout, OOM hoặc partial analysis

- [ ] Ghi commit, JDK, build tool, analyzer, plugin và ruleset version.
- [ ] Xác định phase cuối cùng hoàn tất và phase nơi lỗi xuất hiện.
- [ ] Xác định đúng JVM/process bị timeout hoặc OOM.
- [ ] Ghi exit code, stack trace và runner/container event.
- [ ] Kiểm tra heap, metaspace, native memory, thread và container limit phù hợp.
- [ ] Thu GC log/heap dump khi an toàn và được phép.
- [ ] Kiểm tra worker count, fork count và mức parallelism.
- [ ] Đo thời gian theo module/rule/phase.
- [ ] Xác minh classpath, generated source, entrypoint và scope.
- [ ] Ghi task `FAILED`, `SKIPPED`, `UP_TO_DATE`, `PARTIAL` hoặc `NOT_RUN` chính xác.
- [ ] Lưu report/log đã tạo cùng run/attempt ID.
- [ ] Xác minh report hợp lệ và upload thành công.
- [ ] Không coi report thiếu/rỗng hoặc task skipped là zero findings.
- [ ] Không cập nhật baseline từ scan incomplete.
- [ ] Retry có giới hạn và có lý do.
- [ ] Sau điều chỉnh, chạy lại full scope và xác nhận completeness.
- [ ] Chỉ chuyển quality gate sang pass khi điều kiện scan và policy đều đạt.

**Ghi nhớ:** Timeout, OOM và partial analysis là ba vấn đề có thể liên quan nhưng không đồng nghĩa. Hãy tìm đúng phase và JVM gây lỗi; phân biệt heap với metaspace, native memory và giới hạn container; điều chỉnh concurrency, scope, JVM options và timeout theo bằng chứng. Luôn ghi rõ task nào completed, failed, skipped hoặc partial, lưu report/log đã tạo và giữ nguyên trạng thái incomplete khi module chưa được quét. **Một pipeline chỉ được coi là đã phân tích đầy đủ khi scope dự kiến hoàn tất, report hợp lệ và bằng chứng được lưu**; job xanh hoặc report rỗng tự nó không chứng minh điều đó.
