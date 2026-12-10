# OutOfMemoryError và hành vi của tiến trình sau lỗi

## Mục tiêu bài học

OutOfMemoryError (OOME) là một lỗi của JVM cho biết một yêu cầu cấp phát bộ nhớ không thể được đáp ứng theo điều kiện hiện tại. Lỗi có thể xuất hiện khi heap đầy, metaspace cạn, không tạo được native thread, direct buffer hết giới hạn hoặc JVM không thể lấy thêm bộ nhớ native. Mỗi nguyên nhân có biểu hiện và tác động khác nhau.

Việc một thread nhận OOME không tự động chứng minh toàn bộ JVM đã dừng. Một thread có thể kết thúc trong khi các thread khác vẫn chạy; process có thể còn sống nhưng không còn đủ khả năng phục vụ request an toàn. Trong một số tình huống, JVM hoặc môi trường chạy có thể kết thúc process, chẳng hạn khi bật chính sách thoát khi gặp OOME hoặc khi xảy ra lỗi cấp phát native nghiêm trọng.

Kiểm thử độ tin cậy cần xác minh cả trạng thái của thread, process và nghiệp vụ sau lỗi. Cần biết request nào đã commit, request nào chưa rõ kết quả, pool có thay worker được không, readiness có phản ánh đúng trạng thái không, bằng chứng chẩn đoán có được ghi và recovery có đưa dịch vụ về trạng thái an toàn hay không.

Sau bài học, bạn có thể:

- Phân biệt các loại OutOfMemoryError và vùng bộ nhớ liên quan.
- Giải thích vì sao OOME có thể kết thúc một thread, làm process thoát hoặc để process sống trong trạng thái suy giảm.
- Kiểm tra hành vi của uncaught exception handler, thread pool và shutdown hook.
- Phân tích nguy cơ side effect một phần khi OOME xảy ra giữa operation.
- Thiết kế fault injection có giới hạn trong JVM test riêng.
- Thu thập heap dump, GC log, JFR, error log và native memory evidence.
- Định nghĩa readiness, restart policy, RTO và tiêu chí phục hồi sau OOME.

## 1. OutOfMemoryError là gì?

OutOfMemoryError là một lớp con của java.lang.Error. JVM ném lỗi này khi không thể đáp ứng một yêu cầu cấp phát hoặc tài nguyên bộ nhớ liên quan. Đây không phải ngoại lệ nghiệp vụ thông thường.

Một số nguyên nhân:

- Heap không còn đủ vùng trống để cấp phát object.
- Garbage collector đã cố thu hồi bộ nhớ nhưng không thể giải phóng đủ dung lượng.
- Metaspace hoặc compressed class space đạt giới hạn.
- Direct byte buffer vượt giới hạn bộ nhớ direct.
- JVM không tạo thêm native thread do giới hạn hệ điều hành hoặc tài nguyên.
- Một yêu cầu array quá lớn vượt giới hạn triển khai.
- Native allocation hoặc thao tác nội bộ của VM thất bại.

OOME là triệu chứng của một giới hạn tài nguyên. Nó không tự xác định nguyên nhân gốc. Cần ghép thông báo lỗi với heap usage, GC behavior, native memory, thread count, container limit và workload.

### 1.1. Phân biệt heap và native memory

Heap là vùng bộ nhớ nơi phần lớn object Java được cấp phát và được garbage collector quản lý. JVM còn cần native memory cho nhiều hoạt động khác:

- Metaspace lưu metadata của class.
- Thread stack cho từng thread.
- Direct buffer và một số vùng off-heap.
- JIT compiler, code cache và cấu trúc nội bộ của VM.
- JNI hoặc thư viện native.
- GC data structure và các vùng quản lý runtime.

Vì vậy, heap còn trống không chứng minh process còn đủ bộ nhớ. Một process có thể bị OOME khi tạo thread hoặc direct buffer dù heap chưa chạm -Xmx.

### 1.2. Heap limit và container limit là hai giới hạn khác nhau

Tham số -Xmx giới hạn kích thước heap tối đa theo cấu hình JVM. Container hoặc hệ điều hành lại giới hạn tổng memory mà process có thể sử dụng, bao gồm heap, native memory, thread stack, mapped file và thư viện.

Nếu tổng memory vượt cgroup/container limit, hệ điều hành có thể kill process mà không có Java OutOfMemoryError hoặc heap dump. Vì thế, test cần phân biệt:

- JVM ném OOME và ghi được evidence.
- Process bị OS/container OOM killer kết thúc.
- JVM không cấp phát được native memory và báo lỗi.

Đây là các failure mode khác nhau và có thể cần cơ chế giám sát khác nhau.

## 2. Các loại OutOfMemoryError thường gặp

Thông điệp OOME thường gợi ý vùng tài nguyên bị cạn. Nội dung cụ thể phụ thuộc JDK, collector và implementation.

| Thông báo thường gặp | Vùng/tài nguyên liên quan | Hướng điều tra |
|---|---|---|
| Java heap space | Java heap | Heap histogram, dominator tree, retained size, allocation và GC |
| GC overhead limit exceeded | GC tiêu tốn phần lớn thời gian nhưng thu hồi rất ít | GC log, allocation rate, live set và leak |
| Metaspace | Class metadata | Classloader retention, dynamic class generation, metaspace limit |
| Compressed class space | Class metadata trong vùng compressed class space | Class loading/unloading và giới hạn vùng class space |
| Direct buffer memory | Direct/off-heap buffer | Buffer pool usage, release lifecycle và direct memory limit |
| Unable to create new native thread | Native thread/resource limit | Thread count, stack size, process limit, container PID limit |
| Requested array size exceeds VM limit | Kích thước array vượt giới hạn VM | Input size, integer overflow, allocation request |
| Native memory allocation (malloc) failed | Native allocation | Native Memory Tracking, RSS, cgroup và thư viện native |

Không phân loại nguyên nhân chỉ bằng cách tìm chuỗi thông báo. Một OOME có thể được ném ở vị trí không mong đợi nếu allocation failure xảy ra trong code xử lý lỗi hoặc trong một thư viện.

### 2.1. Java heap space

Object sống lâu có thể làm heap tăng đến giới hạn. Các nguyên nhân phổ biến:

- Collection hoặc cache không có eviction.
- Queue tích lũy khi consumer chậm.
- Giữ reference ngoài vòng đời dự kiến.
- Tải toàn bộ file hoặc response lớn vào memory.
- Buffering dữ liệu không giới hạn.
- Request concurrency quá cao.
- Object graph bị giữ bởi static field, listener hoặc thread local.

Heap dump giúp tìm object giữ nhiều memory và đường reference giữ chúng sống. Heap dump là snapshot tại một thời điểm; cần so sánh với workload, GC log và các lần dump khác khi điều tra leak.

### 2.2. GC overhead limit exceeded

Thông báo này thường xuất hiện khi JVM dành phần lớn thời gian cho garbage collection nhưng thu hồi được rất ít heap. Đây là dấu hiệu live set gần giới hạn hoặc allocation pressure rất cao.

Không phải mọi collector hay cấu hình đều dùng cùng một ngưỡng hoặc phát sinh thông báo này. Khi test, ghi lại JDK version, collector và JVM flags.

### 2.3. Metaspace

Metaspace chứa class metadata và thường nằm trong native memory. Classloader không được giải phóng có thể giữ metadata lâu hơn dự kiến. Dynamic proxy, plugin, hot reload hoặc tạo class liên tục có thể làm metaspace tăng.

Điều tra class loading/unloading, classloader retention và giới hạn MaxMetaspaceSize. Tăng giới hạn chỉ trì hoãn lỗi nếu nguyên nhân là classloader leak.

### 2.4. Direct buffer memory

DirectByteBuffer sử dụng memory ngoài heap. Ứng dụng mạng hoặc thư viện I/O có thể dùng direct buffer để giảm copy. Buffer cần được giải phóng theo vòng đời phù hợp; giữ reference hoặc pool không giới hạn có thể làm direct memory cạn.

Theo dõi direct buffer pool count, memory used, capacity và giới hạn cấu hình. Heap dump có thể cho thấy wrapper object nhưng không nhất thiết mô tả đầy đủ mọi native allocation.

### 2.5. Unable to create new native thread

JVM cần tài nguyên hệ điều hành để tạo thread. Lỗi có thể do:

- Quá nhiều thread hoặc thread leak.
- PID/thread limit của container.
- Process/user limit của hệ điều hành.
- Native memory không đủ cho thread stack.
- Stack size cấu hình quá lớn so với số thread.

Heap có thể còn nhiều chỗ trống khi lỗi này xảy ra. Kiểm tra số thread, trạng thái thread, stack size, process limit và cgroup PID limit.

### 2.6. Native memory allocation failure

Thư viện JNI, JVM hoặc runtime có thể cần cấp phát native memory. Lỗi native có thể đi kèm thông tin về allocation size và lý do. Một số lỗi nghiêm trọng có thể làm VM không thể tiếp tục an toàn.

Native Memory Tracking (NMT), nếu được bật và hỗ trợ ở JDK đang dùng, có thể giúp phân loại vùng native memory do JVM quản lý. NMT không quan sát mọi allocation của thư viện bên ngoài JVM.

## 3. Điều gì xảy ra với thread khi OOME được ném?

OOME là Error được ném tại điểm allocation thất bại. Nếu không được bắt, nó đi theo cơ chế uncaught exception của thread đó.

### 3.1. Thread kết thúc không đồng nghĩa process kết thúc

Trong Java, uncaught exception trên một thread thường kết thúc thread đó sau khi uncaught exception handler được gọi. JVM process có thể tiếp tục nếu còn thread khác đang hoạt động và không có điều kiện kết thúc process.

Ví dụ:

- OOME trong một worker thread có thể làm worker đó kết thúc.
- OOME trong main thread có thể kết thúc main thread, nhưng các non-daemon thread khác vẫn có thể giữ JVM sống.
- OOME trong thread quản lý hoặc thread thiết yếu có thể làm service mất khả năng xử lý dù process vẫn tồn tại.
- OOME nghiêm trọng hoặc cấu hình exit-on-OOME có thể khiến toàn bộ process kết thúc.

Không suy luận trạng thái process chỉ từ log có dòng OutOfMemoryError. Phải quan sát PID, process exit code, thread list và readiness.

### 3.2. Thread pool có thể tạo worker thay thế

Một số executor có thể phát hiện worker kết thúc bất thường và tạo worker thay thế để duy trì số lượng thread mục tiêu. Tuy nhiên, việc tạo thread mới cũng cần native memory và tài nguyên hệ điều hành. Sau OOME, việc thay worker có thể tiếp tục thất bại.

Kiểm thử cần xác minh:

- Worker nào đã kết thúc.
- Executor có tạo worker mới hay không.
- Worker mới có thực hiện được task không.
- Queue task có tăng hoặc bị giữ lại không.
- Pool có tiếp tục báo active dù throughput bằng không không.

Không mặc định thread pool tự phục hồi chỉ vì cấu hình corePoolSize hoặc maximumPoolSize.

### 3.3. UncaughtExceptionHandler

UncaughtExceptionHandler có thể ghi log, metric hoặc thông tin chẩn đoán khi thread kết thúc do lỗi không được bắt. Handler phải tối giản vì chính nó cũng có thể cần cấp phát memory, format string hoặc gọi logging pipeline đang thiếu tài nguyên.

Handler không phải cơ chế phục hồi. Nó không thể bảo đảm ứng dụng tiếp tục an toàn sau OOME.

### 3.4. Shutdown hook

Shutdown hook chạy khi JVM bắt đầu quá trình shutdown bình thường theo cơ chế hỗ trợ. Nó không được bảo đảm chạy khi process bị kill cưỡng bức, container bị OOM killer kết thúc hoặc máy bị mất điện.

Không đặt toàn bộ bằng chứng quan trọng chỉ trong shutdown hook. Heap dump, GC log và error file cần được cấu hình trước khi lỗi xảy ra.

## 4. JVM có tiếp tục chạy an toàn sau OOME không?

Không có một câu trả lời duy nhất cho mọi OOME. Kết quả phụ thuộc vị trí lỗi, loại tài nguyên, JDK, cấu hình, trạng thái heap và cách ứng dụng xử lý.

### 4.1. Bắt OutOfMemoryError không bảo đảm phục hồi

Về mặt ngôn ngữ, code có thể bắt Error, kể cả OutOfMemoryError. Nhưng sau OOME:

- Ứng dụng có thể không cấp phát được object mới.
- Error có thể xảy ra trong lúc xử lý một operation chưa hoàn tất.
- Cleanup có thể cần cấp phát hoặc ghi log và tiếp tục thất bại.
- Thread pool hoặc queue có thể đã mất worker hoặc tích lũy backlog.
- Một số trạng thái nghiệp vụ có thể đã thay đổi một phần.
- Native memory hoặc tài nguyên hệ điều hành có thể vẫn cạn.

Không nên bắt OOME ở mọi tầng rồi tiếp tục trả success. Chỉ xử lý ở boundary có chủ đích, với hành động tối thiểu, được kiểm thử và có chính sách fail-fast/restart rõ ràng.

### 4.2. Operation có thể ở trạng thái không xác định

Ví dụ một request:

1. Nhận payload.
2. Ghi transaction vào database.
3. Cập nhật cache.
4. Tạo response object.
5. Trả response cho client.

Nếu OOME xảy ra sau bước 2, transaction có thể đã commit nhưng client không nhận response. Client có thể retry và tạo duplicate nếu operation không idempotent.

Nếu lỗi xảy ra trước commit, transaction có thể rollback hoặc connection có thể bị đóng; cần xác minh bằng database state. Không suy ra rollback chỉ vì thread nhận OOME.

### 4.3. Process sống nhưng service không còn ready

Process có thể còn PID và trả liveness probe, nhưng:

- Worker pool thiếu thread.
- Heap gần đầy và GC pause kéo dài.
- Request queue tăng liên tục.
- Critical operation không đạt goodput.
- Một dependency hoặc connection pool không thể phục hồi.

Readiness cần phản ánh khả năng phục vụ an toàn. Một process alive không nhất thiết nên tiếp tục nhận traffic.

### 4.4. Khi nào cần restart?

Restart có thể là chiến lược phục hồi hợp lý nếu process không còn đáng tin cậy hoặc không thể tái lập capacity. Tuy nhiên, restart không sửa nguyên nhân gốc. Nếu memory leak hoặc workload vượt giới hạn vẫn tồn tại, process mới có thể OOME lần nữa.

Restart policy cần kết hợp:

- Giới hạn số lần restart và backoff.
- Readiness gate trước khi nhận traffic.
- Capacity đủ cho instance mới.
- Idempotency và reconciliation cho request đang dở.
- Bảo toàn heap dump, logs và crash evidence.
- Điều tra nguyên nhân trước khi tăng tải lại.

## 5. Các chính sách JVM liên quan đến OOME

JVM cung cấp một số tùy chọn giúp thu thập bằng chứng hoặc quyết định process behavior. Tên flag, hỗ trợ và hành vi chi tiết có thể khác theo JDK vendor/version. Luôn kiểm tra tài liệu của runtime thực tế và thử trong môi trường test.

### 5.1. Heap dump khi OOME

Các tùy chọn thường dùng:

~~~bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/log/my-service/heapdump.hprof
~~~

Heap dump giúp điều tra object graph, retained size và reference chain. Cần chuẩn bị:

- Dung lượng đĩa đủ lớn.
- Quyền ghi của process.
- Volume bền vững nếu container có thể bị thay thế.
- Quyền truy cập hạn chế vì dump có thể chứa dữ liệu nhạy cảm.
- Quy trình lưu trữ, retention và xóa an toàn.

Heap dump có thể làm tăng thời gian dừng hoặc không ghi được nếu disk đầy, filesystem lỗi hoặc process bị kill đột ngột. Không xem việc bật flag là bằng chứng dump chắc chắn tồn tại.

### 5.2. ExitOnOutOfMemoryError và CrashOnOutOfMemoryError

Một số JDK hỗ trợ:

~~~bash
-XX:+ExitOnOutOfMemoryError
-XX:+CrashOnOutOfMemoryError
~~~

Các tùy chọn này thể hiện chính sách kết thúc process khi gặp OOME theo hành vi của runtime. Chúng có thể giúp orchestrator khởi động instance mới thay vì để một process suy giảm tiếp tục nhận traffic.

Trước khi dùng:

- Xác minh flag được hỗ trợ trong JDK/vendor/version.
- Hiểu khác biệt giữa exit và crash trong môi trường vận hành.
- Kiểm tra heap dump và error log có được ghi trước khi process kết thúc theo thứ tự mong muốn.
- Xác minh restart loop không làm tăng outage.
- Kiểm tra đủ capacity để instance mới khởi động và warm-up.

Không bật flag chỉ để che giấu memory leak hoặc thay thế readiness/reconciliation.

### 5.3. OnOutOfMemoryError

Một số runtime hỗ trợ hook command khi OOME. Command phải rất nhỏ, timeout rõ và không phụ thuộc vào memory của process đang lỗi. Một hook phức tạp có thể không chạy được hoặc làm chậm quá trình kết thúc.

Không đặt secret vào command line, không gửi dump ra nơi không được kiểm soát và không để hook gọi một chuỗi service có thể tạo thêm tải.

### 5.4. Error file của JVM

Với lỗi VM nghiêm trọng, tùy chọn error file có thể lưu báo cáo sự cố:

~~~bash
-XX:ErrorFile=/var/log/my-service/hs_err_pid%p.log
~~~

File này hữu ích cho VM crash hoặc native failure được JVM ghi nhận. Nó khác heap dump và GC log. Cần kiểm tra quyền ghi, dung lượng và cách thu thập từ container.

### 5.5. GC logging

Trên các JDK hiện đại, cú pháp unified logging thường được dùng để ghi GC log, ví dụ:

~~~bash
-Xlog:gc*,safepoint:file=/var/log/my-service/gc.log:time,uptime,level,tags
~~~

Cú pháp logging có thể khác ở JDK cũ. GC log giúp xác định allocation pressure, pause time, heap occupancy và khả năng thu hồi trước lỗi.

## 6. Chẩn đoán nguyên nhân gốc

Không kết luận memory leak chỉ vì heap tăng. Cần phân biệt live set lớn do workload, leak do giữ reference, allocation burst, native memory growth và giới hạn container.

### 6.1. Heap dump

Trong heap dump, xem:

- Histogram theo class.
- Dominator tree.
- Retained heap size.
- Reference chain tới GC root.
- Collection/cache/queue tăng bất thường.
- ThreadLocal, static field, listener hoặc classloader giữ object.

So sánh dump ở các thời điểm khác nhau sau full GC nếu phương pháp thu thập phù hợp. Một dump đơn lẻ không phải lúc nào cũng phân biệt được cache hợp lệ với leak.

### 6.2. GC log và allocation rate

Quan sát:

- Heap before/after GC.
- Old generation occupancy.
- Allocation rate.
- Promotion rate.
- Pause duration và frequency.
- Concurrent cycle và failure.
- Full GC lặp lại.

Nếu heap sau GC liên tục tăng qua các chu kỳ tương đương, cần điều tra retained object. Nếu heap giảm tốt nhưng allocation rate quá cao, workload hoặc object churn có thể là nguyên nhân.

### 6.3. Java Flight Recorder

JFR có thể giúp xem allocation, GC, thread, lock, socket và runtime event tùy cấu hình. JFR thường nhẹ hơn một số cách profiling khác, nhưng overhead và event retention vẫn cần đo trong môi trường mục tiêu.

Ghi rõ thời điểm bắt đầu recording và cấu hình event. JFR không thay thế heap dump khi cần phân tích object graph.

### 6.4. Native Memory Tracking

Nếu bật NMT khi khởi động và JDK hỗ trợ, có thể dùng thông tin native memory summary/detail để xem các nhóm memory JVM quản lý. NMT không bao phủ mọi thư viện native và có overhead, nên cần quyết định bật theo mục tiêu quan sát.

### 6.5. OS và container evidence

Thu thập:

- RSS và virtual memory.
- Cgroup memory current/limit và OOM event.
- PID/thread count và limit.
- Container restart count và exit reason.
- Disk free space cho heap dump/log.
- Native library allocation nếu có công cụ phù hợp.

Nếu container bị OOM killer, JVM có thể không có cơ hội ghi OOME hoặc heap dump. Evidence từ orchestrator và kernel trở nên quan trọng.

## 7. Ảnh hưởng đến request và transaction

OOME là lỗi ở runtime, nhưng hậu quả thường thể hiện ở business operation.

### 7.1. OOME trước khi side effect bắt đầu

Nếu lỗi xảy ra trước khi ghi dữ liệu hoặc gọi downstream, operation có thể chưa tạo side effect. Tuy nhiên, cần xác minh bằng transaction log hoặc query theo operation ID.

### 7.2. OOME trong lúc xử lý

Nếu lỗi xảy ra sau khi một phần dữ liệu đã được ghi hoặc external API đã được gọi, trạng thái có thể không rõ. Transaction boundary quyết định phần nào được rollback.

### 7.3. OOME sau commit nhưng trước response

Database có thể đã commit nhưng caller không nhận được response. Retry không có idempotency có thể tạo duplicate.

Thiết kế nên có:

- Operation ID hoặc idempotency key.
- Durable transaction record.
- Status lookup.
- Outbox cho side effect bất đồng bộ.
- Reconciliation sau process restart.

### 7.4. OOME trong logging hoặc cleanup

Logging, metric label construction và cleanup code có thể cần allocation. Nếu OOME đã xảy ra, các thao tác này có thể cũng thất bại.

Giữ emergency path đơn giản. Ưu tiên bằng chứng đã cấu hình sẵn như GC log, heap dump và process exit event thay vì trông chờ code xử lý lỗi phức tạp.

## 8. Thread pool, queue và trạng thái process sau OOME

### 8.1. Worker mất đi

Nếu một worker kết thúc, executor có thể giảm active thread hoặc tạo worker mới tùy loại executor và trạng thái pool. Test cần quan sát actual pool size và completed task count thay vì chỉ xem cấu hình.

### 8.2. Queue tiếp tục nhận task

Nếu ingress vẫn mở trong khi worker pool thiếu capacity, queue có thể tăng. Queue không giới hạn có thể làm heap tiếp tục cạn. Readiness và admission control phải ngăn tải mới vượt khả năng xử lý.

### 8.3. Thread starvation

Một số worker có thể còn sống nhưng bị kẹt trong blocking call hoặc cleanup. Process có PID và thread count cao nhưng goodput bằng không. Thread dump và JFR giúp phân tích trạng thái.

### 8.4. Process sống nhưng không an toàn

Service nên được đánh dấu not-ready khi không thể đảm bảo critical operation. Liveness không nên buộc restart chỉ vì một dependency tạm thời lỗi, nhưng OOME ở critical path có thể là tín hiệu cần fail-fast theo policy.

### 8.5. Process thoát

Nếu JVM exit hoặc container bị kill, orchestrator có thể restart. Cần xác minh:

- Restart delay và restart limit.
- Instance mới có đủ memory headroom.
- Readiness chỉ chuyển healthy sau warm-up và dependency check.
- In-flight request được retry an toàn.
- Queue và transaction được phục hồi.
- Heap dump/log trước đó được giữ lại.

## 9. Thiết kế fault injection OOME an toàn

Không thử làm cạn memory trên production hoặc host dùng chung. OOME có thể ảnh hưởng JVM, container, node và các workload khác.

### 9.1. Môi trường thử nghiệm

- Dùng JVM test riêng hoặc container disposable.
- Đặt memory limit rõ và đủ tách biệt với host.
- Dùng dataset tổng hợp.
- Giới hạn thời gian chạy và số lần restart.
- Chuẩn bị kill switch từ bên ngoài JVM.
- Giữ volume evidence có dung lượng và quota.
- Không dùng credential production.

### 9.2. Các phương pháp injection

Có thể chọn một trong các cách:

1. Chạy JVM test với heap nhỏ và workload allocation có kiểm soát.
2. Dùng test hook chỉ trong build/test profile để ném OOME tại một boundary xác định.
3. Tạo direct buffer hoặc class loading pressure trong process test có giới hạn.
4. Tạo nhiều thread trong container có PID limit riêng để kiểm tra native thread exhaustion.
5. Dùng cgroup/container memory limit để kiểm tra OS-level OOM kill riêng biệt.

Các phương pháp trên tạo failure mode khác nhau. Một test hook ném OOME mô phỏng đường exception, nhưng không tái hiện đầy đủ trạng thái heap/native memory thực sự bị cạn.

### 9.3. Không dùng một test thay cho mọi loại OOME

Heap exhaustion không chứng minh direct memory handling đúng. Direct buffer exhaustion không chứng minh thread limit được xử lý. Container OOM kill không chứng minh heap dump on OOME hoạt động.

Lập test riêng theo loại tài nguyên cần kiểm tra.

### 9.4. Chọn điểm fault

Để hiểu tác động nghiệp vụ, đặt failpoint tại các boundary:

- Trước khi xử lý request.
- Trong lúc parse hoặc build object graph.
- Trước transaction commit.
- Sau commit nhưng trước response.
- Trong worker của background queue.
- Trong cache refresh hoặc batch.

Chỉ inject tại boundary mà test harness có thể xác nhận đã đạt. Ghi run ID và operation ID trước khi gây lỗi.

## 10. Quy trình kiểm thử OutOfMemoryError

### 10.1. Chuẩn bị baseline

1. Ghi JDK/vendor/version và JVM flags.
2. Ghi -Xms/-Xmx, collector và container memory/PID limit.
3. Ghi heap, native memory, RSS, thread count và GC baseline.
4. Chạy critical và optional workload đại diện.
5. Ghi goodput, latency, queue depth và data invariant.
6. Xác minh heap dump path, GC log, error file và disk capacity.

### 10.2. Gây lỗi có kiểm soát

1. Chọn đúng OOME type và injection mechanism.
2. Bật fault trong JVM/container test riêng.
3. Ghi marker trước khi tạo áp lực hoặc ném lỗi.
4. Chạy operation có correlation ID.
5. Quan sát thread, process, executor và readiness.
6. Dừng test nếu fault lan ra ngoài scope.

### 10.3. Xác minh ngay sau lỗi

- OOME message và stack trace có được ghi không?
- Thread nhận lỗi còn sống hay đã kết thúc?
- Thread khác có tiếp tục chạy không?
- JVM PID còn tồn tại không?
- Executor có worker thay thế không?
- Readiness và liveness có phản ánh đúng không?
- Queue/backlog có tăng không?
- Critical operation có còn goodput không?
- Heap dump/GC log/JFR/error file có được lưu không?

### 10.4. Xác minh nghiệp vụ

Tra cứu operation ID để xác định:

- Transaction đã commit hay rollback.
- Side effect external đã xảy ra chưa.
- Client có nhận response không.
- Retry có tạo duplicate không.
- Outbox/queue có giữ công việc chưa hoàn tất không.
- Invariant dữ liệu có được giữ không.

### 10.5. Recovery

1. Đưa instance lỗi ra khỏi traffic nếu không còn safe.
2. Restart hoặc replace process theo policy.
3. Chờ readiness gates và warm-up.
4. Khôi phục worker/consumer concurrency theo bậc.
5. Replay hoặc reconcile operation chưa rõ.
6. Đối soát dữ liệu và backlog.
7. Xác minh goodput và latency trở về SLO.

## 11. Readiness, liveness và restart policy

### 11.1. Liveness

Liveness cho biết process còn hoạt động đủ để không cần restart ngay. Không gắn liveness trực tiếp với mọi dependency bên ngoài; nếu dependency chậm, restart hàng loạt có thể làm tình hình tệ hơn.

### 11.2. Readiness

Readiness quyết định instance có được nhận traffic hay không. Có thể fail readiness khi:

- Critical worker pool mất capacity.
- Heap pressure hoặc GC pause vượt ngưỡng an toàn kéo dài.
- Process đang xử lý recovery.
- Critical dependency không đáp ứng contract.
- Data state chưa được reconcile.

Không dùng một ngưỡng heap đơn lẻ nếu nó gây flapping. Kết hợp metric và trạng thái ứng dụng.

### 11.3. Restart policy

Restart policy cần cân bằng giữa loại bỏ process suy giảm và tránh restart loop:

- Có backoff giữa các lần restart.
- Giới hạn restart liên tục.
- Giữ crash evidence trước khi container bị thay.
- Không nhận traffic trước khi readiness pass.
- Tính đến capacity còn lại của cluster.
- Có circuit breaker/load shedding ở ingress khi nhiều instance cùng restart.

### 11.4. Fail-fast có chủ đích

Với một số ứng dụng, kết thúc process khi OOME có thể an toàn hơn tiếp tục chạy trong trạng thái không xác định. Nhưng quyết định đó cần được kiểm thử cùng orchestrator, transaction semantics và recovery procedure.

## 12. SLI/SLO cho OOME và phục hồi

Đừng chỉ đếm số lần OOME. Cần đo ảnh hưởng đến logical operation và thời gian phục hồi.

| SLI | Ý nghĩa |
|---|---|
| OOME count by type | Tần suất lỗi theo vùng tài nguyên |
| Process restart count | Số lần process bị thay hoặc khởi động lại |
| Worker pool size | Capacity thực tế sau lỗi |
| Critical goodput | Logical operation quan trọng hoàn tất hợp lệ |
| Request error/timeout rate | Ảnh hưởng tới caller |
| p95/p99 latency | Độ trễ trong áp lực memory/GC |
| GC pause and overhead | Tác động của collector |
| Heap after GC | Live set sau thu hồi |
| Native memory/RSS | Áp lực ngoài heap |
| Queue depth and age | Công việc đang tích lũy |
| Recovery time | Thời gian tới khi readiness và SLO phục hồi |
| Data integrity | Duplicate, missing operation hoặc partial side effect |

### 12.1. Goodput

Goodput chỉ tính logical operation hoàn tất đúng theo contract. Tổng request response có thể tính cả retry, lỗi hoặc operation duplicate. Khi OOME xảy ra, một process vẫn có thể trả health endpoint nhưng goodput nghiệp vụ bằng không.

### 12.2. Recovery objective

Đặt mục tiêu riêng:

- Thời gian phát hiện OOME.
- Thời gian đưa instance không an toàn ra khỏi traffic.
- Thời gian restart và warm-up.
- Thời gian phục hồi critical goodput.
- Thời gian drain queue và reconcile operation.
- Mức mất dữ liệu tối đa theo RPO nếu có.

RTO cần đo từ mốc fault được định nghĩa đến khi service đáp ứng tiêu chí phục hồi, không chỉ đến lúc process mới có PID.

## 13. Bằng chứng cần thu thập

### 13.1. Runtime identity

- Run ID, operation ID và correlation ID.
- JDK vendor/version.
- JVM command line/flags đã được phép lưu.
- Collector và memory limits.
- Application build/config revision.
- Container ID, pod/instance ID và restart count.

### 13.2. JVM artifacts

- OOME message và stack trace.
- Heap dump nếu ghi thành công.
- GC log trước và sau lỗi.
- JFR recording nếu được bật.
- Thread dump trước/sau nếu có thể lấy an toàn.
- hs_err file nếu VM crash.
- NMT summary/detail nếu đã bật và phù hợp.

### 13.3. Host/container artifacts

- RSS, cgroup memory current/limit.
- OOM event và exit reason.
- PID/thread count và limit.
- Disk capacity và dump write result.
- Container restart timeline.

### 13.4. Business evidence

- Operation ID và trạng thái transaction.
- Commit/rollback reference.
- Client response/timeout timeline.
- Retry attempt và idempotency key.
- Outbox/queue state.
- Duplicate/missing side effect count.
- Reconciliation result.

Heap dump có thể chứa payload, token, thông tin cá nhân hoặc dữ liệu nhạy cảm trong object graph. Giới hạn quyền truy cập, mã hóa khi lưu trữ và áp dụng retention phù hợp.

## 14. Ví dụ cấu hình test JVM

Một JVM riêng cho test có thể chạy với heap nhỏ, dump path và GC log:

~~~bash
java \
  -Xms128m \
  -Xmx256m \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/artifacts/heapdump.hprof \
  -Xlog:gc*:file=/artifacts/gc.log:time,uptime,level,tags \
  -jar reliability-test-app.jar
~~~

Đây là cấu hình minh họa cho JDK hỗ trợ cú pháp unified logging. Cần kiểm tra version và flags thực tế. Container memory limit phải lớn hơn heap max đủ để chứa native memory, thread stack, metaspace và overhead; nếu không, OS có thể kill process trước khi JVM ghi heap dump.

Không dùng heap size minh họa cho production. Chọn giới hạn theo workload, headroom và tài nguyên môi trường test.

## 15. Ví dụ kiểm tra operation sau OOME

Giả sử một worker xử lý lệnh tạo reservation:

1. Worker nhận message có operation ID.
2. Ghi reservation vào database.
3. Cập nhật cache.
4. ACK message.

Inject OOME sau database commit nhưng trước ACK:

- Worker có thể kết thúc.
- Broker có thể giao lại message.
- Database đã có reservation.
- Nếu không có idempotency, retry có thể tạo reservation thứ hai.

Assertions:

- Một logical reservation cho operation ID.
- Inbox/dedup record và business write có transaction boundary đúng.
- Message được ACK sau khi kết quả đã được xác minh.
- Thread pool phục hồi hoặc process được restart theo policy.
- Critical goodput trở lại mục tiêu.
- Queue backlog giảm sau khi consumer hoạt động lại.

Nếu OOME xảy ra trước commit, xác minh transaction rollback hoặc không có durable write rồi mới chấp nhận replay. Không suy đoán dựa trên vị trí stack trace đơn thuần.

## 16. Ma trận kịch bản kiểm thử

| ID | Fault | Hành vi cần quan sát | Assertion nghiệp vụ |
|---|---|---|---|
| JVM-OOM-01 | Heap pressure trong worker | OOME type, worker termination/replacement | Không mất hoặc nhân đôi operation |
| JVM-OOM-02 | Heap pressure trong request thread | Readiness và process state | Request đã commit được tra cứu an toàn |
| JVM-OOM-03 | OOME trước transaction commit | Rollback/worker state | Replay tạo đúng một kết quả |
| JVM-OOM-04 | OOME sau commit trước response | Caller timeout/retry | Idempotency ngăn duplicate |
| JVM-OOM-05 | Direct buffer limit | Direct pool và native memory | Service không cạn resource ngoài heap |
| JVM-OOM-06 | Metaspace limit | Class loading/unloading | Service không nhận class load lỗi kéo dài |
| JVM-OOM-07 | Native thread limit | Thread count, PID limit, pool replacement | Critical path giữ capacity hoặc fail readiness |
| JVM-OOM-08 | Container memory limit | OS OOM event và process exit | Restart, readiness và evidence collection đúng |
| JVM-OOM-09 | ExitOnOutOfMemoryError | Process termination/restart | In-flight operation được reconcile |
| JVM-OOM-10 | OOME trong background worker | Queue backlog và executor state | User-facing critical path không bị chiếm pool |

## 17. Ví dụ test plan YAML

~~~yaml
experiment:
  id: JVM-OOME-003
  environment: disposable-jvm-test
  service: order-worker
  jdk_version: pinned-test-runtime
  memory:
    heap_max: 256m
    container_limit: 768Mi
    native_memory_tracking: summary
fault:
  type: heap_exhaustion
  target: worker_thread
  failpoint: after_database_commit_before_ack
  duration_limit_seconds: 60
operation:
  operation_id: test-reservation-0003
  idempotency_key: reservation-0003
expected:
  process_behavior: policy_defined
  readiness: not_ready_if_capacity_unsafe
  duplicate_business_effects: 0
  operation_reconcilable: true
  recovery_within_objective: true
evidence:
  - oome_stack_trace
  - heap_dump_if_written
  - gc_log
  - process_and_thread_timeline
  - container_memory_and_exit_events
  - database_operation_status
  - queue_and_goodput_metrics
~~~

Giá trị là ví dụ, không phải sizing khuyến nghị. Test harness phải xác nhận failpoint đã đạt trước khi tạo OOME và tự dừng khi vượt scope.

## 18. Những sai lầm thường gặp

- **Cho rằng mọi OOME đều làm JVM thoát:** thread có thể kết thúc trong khi process vẫn sống.
- **Cho rằng process còn PID nghĩa là service khỏe:** worker pool hoặc critical path có thể đã mất capacity.
- **Bắt OOME rồi tiếp tục như bình thường:** trạng thái memory và nghiệp vụ có thể không còn đáng tin cậy.
- **Chỉ nhìn heap:** native memory, direct buffer, thread stack và container limit cũng có thể cạn.
- **Tăng -Xmx ngay khi thấy OOME:** có thể đẩy process vượt container limit và làm OS kill.
- **Bật heap dump nhưng không kiểm tra disk:** dump có thể không được ghi.
- **Chỉ dùng heap dump để tìm mọi nguyên nhân:** native thread hoặc cgroup OOM cần evidence khác.
- **Dựa vào shutdown hook:** hook không chạy trong mọi kiểu process termination.
- **Restart liên tục không backoff:** tạo restart storm và làm cluster mất capacity.
- **Không kiểm tra transaction boundary:** OOME sau commit có thể dẫn đến retry duplicate.
- **Không kiểm tra thread pool replacement:** executor có thể không tạo được worker mới.
- **Coi test hook ném OOME là tương đương heap exhaustion:** hai test chứng minh các hành vi khác nhau.
- **Không bảo vệ heap dump:** artifact có thể chứa dữ liệu nhạy cảm.

## 19. Checklist hoàn thành

- [ ] Đã phân biệt heap, metaspace, direct memory, native thread và container memory.
- [ ] Đã xác định OOME type và JDK/runtime version.
- [ ] Đã kiểm tra thread termination, uncaught handler và process survival.
- [ ] Đã xác minh executor worker replacement và queue behavior.
- [ ] Đã phân biệt liveness với readiness.
- [ ] Đã xác định operation có thể commit trước khi OOME xảy ra.
- [ ] Idempotency và reconciliation bảo vệ operation chưa rõ kết quả.
- [ ] Heap dump, GC log, JFR hoặc error file có đường lưu trữ và quyền truy cập phù hợp.
- [ ] Fault injection chạy trong JVM/container test cô lập có kill switch.
- [ ] Đã test riêng heap, direct memory, metaspace, native thread hoặc OS-level OOM theo phạm vi.
- [ ] Restart policy có backoff, readiness gate và capacity headroom.
- [ ] Critical goodput, queue age, data integrity và recovery time đạt mục tiêu.
- [ ] Evidence liên kết run ID, operation ID, process và transaction.

OutOfMemoryError có thể chỉ kết thúc một thread, làm process suy giảm hoặc khiến JVM/container thoát. Kiểm thử phải xác định chính xác failure mode, quan sát trạng thái thread và process, đồng thời đối soát operation đã commit hoặc chưa rõ kết quả. Kết hợp fault injection cô lập, readiness gate, restart có kiểm soát và bằng chứng JVM/OS giúp chứng minh dịch vụ phục hồi an toàn thay vì chỉ khởi động lại thành công.
