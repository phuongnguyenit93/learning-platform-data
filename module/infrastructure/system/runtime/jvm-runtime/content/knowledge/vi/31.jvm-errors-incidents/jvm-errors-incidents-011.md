# Hành vi sau lỗi nghiêm trọng và điều kiện cần khởi động lại có kiểm soát

Một lỗi nghiêm trọng trong ứng dụng Java không phải lúc nào cũng đồng nghĩa với việc toàn bộ JVM đã hỏng. Một request có thể ném exception nhưng process vẫn khỏe; một worker thread có thể kết thúc do Error trong khi các thread khác tiếp tục chạy; OutOfMemoryError có thể làm một phần ứng dụng không thể cấp phát; và một lỗi native nghiêm trọng có thể khiến JVM crash ngay lập tức. Quyết định tiếp tục phục vụ, chuyển instance khỏi traffic hay khởi động lại phải dựa trên loại lỗi, trạng thái runtime và khả năng phục hồi của ứng dụng.

Điểm quan trọng là phân biệt **lỗi nghiệp vụ**, **lỗi ở cấp Java runtime**, **lỗi toàn tiến trình JVM** và **lỗi bên ngoài process**. Mỗi loại có dấu hiệu, mức độ tin cậy của trạng thái sau lỗi và cách xử lý khác nhau. Nếu bắt mọi Throwable rồi tiếp tục chạy, ứng dụng có thể giữ một trạng thái không còn nhất quán. Nếu tự động restart sau mọi exception, hệ thống có thể tạo restart storm và làm sự cố lan rộng.

Khởi động lại có kiểm soát là một quy trình vận hành: ngừng nhận traffic mới, drain request đang xử lý, lưu trạng thái cần thiết, đóng tài nguyên, thu thập bằng chứng, kết thúc process trong thời hạn và để supervisor khởi động instance mới theo chính sách backoff. Khi JVM đã crash hoặc không còn khả năng thực thi shutdown an toàn, quy trình chuyển sang thu thập artifact còn lại và restart theo chính sách phục hồi.

Bài học thuộc chương **Lỗi và sự cố JVM** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Phân biệt exception nghiệp vụ, Java Error, OutOfMemoryError, fatal VM crash và process bị hệ điều hành kết thúc.
- Đánh giá mức độ tin cậy của ứng dụng sau một lỗi nghiêm trọng.
- Nhận diện các dạng OutOfMemoryError và nguồn bằng chứng cần thu thập.
- Phân biệt Java heap exhaustion với native memory, direct buffer, metaspace và thread exhaustion.
- Đọc hs_err_pid log, core dump, heap dump, GC log, thread dump và JFR.
- Xác định khi nào nên tiếp tục, cô lập instance hoặc yêu cầu restart.
- Thiết kế graceful shutdown với readiness, drain, timeout và cleanup.
- Hiểu giới hạn của shutdown hook và các tín hiệu kết thúc process.
- Cấu hình restart policy, liveness/readiness/startup probe và backoff.
- Bảo đảm recovery an toàn qua idempotency, checkpoint và externalized state.
- Xây dựng checklist trước, trong và sau khi restart một JVM production.

## 1. Phân biệt lỗi ở các tầng

Trước khi quyết định restart, hãy xác định lỗi xảy ra ở tầng nào. Từ “fatal” trong log ứng dụng không nhất thiết có cùng ý nghĩa với fatal error của HotSpot.

| Tầng | Ví dụ | Process JVM còn chạy? | Hướng xử lý ban đầu |
|---|---|---|---|
| Request/ nghiệp vụ | ValidationException, timeout tới dependency | Thường còn | Xử lý request, retry có giới hạn hoặc trả lỗi |
| Application logic | IllegalStateException, AssertionError | Thường còn | Kiểm tra invariant và phạm vi ảnh hưởng |
| Java runtime/resource | OutOfMemoryError, StackOverflowError, LinkageError | Có thể còn | Cô lập workload, đánh giá khả năng phục hồi |
| JVM/native fatal error | SIGSEGV trong native code, VM guarantee failure | Thường process sẽ crash | Thu thập error log/core dump và restart |
| OS/container | OOM killer, SIGKILL, node failure | Process bị kết thúc | Kiểm tra kernel/container events và supervisor |
| External dependency | Database outage, DNS, storage failure | JVM thường còn | Degrade hoặc fail readiness theo phạm vi |

### Exception không đồng nghĩa với sự cố JVM

Một IOException trong request có thể chỉ phản ánh client đóng kết nối. Một timeout gọi database có thể chỉ ảnh hưởng một request hoặc một dependency. Không nên restart toàn JVM cho lỗi có thể xử lý ở request boundary.

### Error không đồng nghĩa mọi trường hợp phải restart

Java định nghĩa Error cho các vấn đề thường nghiêm trọng hơn exception thông thường, nhưng lớp Error bao gồm nhiều tình huống khác nhau. AssertionError có thể phản ánh assertion trong ứng dụng; NoClassDefFoundError có thể làm một chức năng không hoạt động; OutOfMemoryError có thể ảnh hưởng khả năng cấp phát rộng hơn. Cần xem loại Error và trạng thái process.

### Fatal VM error là một nhóm khác

HotSpot có thể phát hiện lỗi nội bộ hoặc lỗi native nghiêm trọng, ghi file lỗi và kết thúc process. Ví dụ SIGSEGV trong native code hoặc VM internal error. Khi đó không thể dựa vào application shutdown hook để hoàn tất cleanup.

## 2. Đánh giá trạng thái sau lỗi nghiêm trọng

Một lỗi có thể chỉ làm một task thất bại, hoặc có thể khiến toàn bộ process không còn đáng tin cậy. Hãy đánh giá theo các câu hỏi:

1. Process còn tồn tại và JVM còn phản hồi không?
2. Các thread quan trọng có tiếp tục xử lý được không?
3. Invariant dữ liệu trong bộ nhớ có còn đúng không?
4. Các request mới có thể được xử lý an toàn không?
5. Tài nguyên quan trọng còn đủ không?
6. Có thể lưu hoặc khôi phục trạng thái từ nguồn bền vững không?
7. Có bằng chứng cho thấy lỗi đang lặp lại hoặc lan rộng không?

### Phạm vi lỗi

- **Một request:** lỗi được giới hạn trong request, không làm hỏng shared state.
- **Một task/worker:** task có thể fail độc lập; executor và service vẫn khỏe.
- **Một subsystem:** một pool, cache hoặc consumer không còn hoạt động; có thể cô lập subsystem.
- **Toàn instance:** nhiều request thất bại, JVM không cấp phát được, thread pool bị cạn hoặc state không còn đáng tin.
- **Toàn process:** JVM crash hoặc process bị OS kết thúc.

Đừng suy luận rằng process còn PID nghĩa là ứng dụng vẫn khỏe. JVM có thể sống nhưng không xử lý được request do thread starvation, deadlock, native resource exhaustion hoặc GC pressure kéo dài.

### Tiếp tục chạy sau Error có thể nguy hiểm

Một số Error được ném ra trong phạm vi có thể cô lập, nhưng nhiều lỗi nghiêm trọng làm cho việc tiếp tục chạy không còn đáng tin. Ví dụ, nếu một thao tác cập nhật cấu trúc dùng chung bị dừng giữa chừng vì OutOfMemoryError, trạng thái có thể đã thay đổi một phần.

Không bắt Throwable ở tầng cao rồi bỏ qua:

~~~java
try {
    processCriticalState();
} catch (Throwable error) {
    log.error("operation failed", error);
    // Tiếp tục như chưa có gì xảy ra là không an toàn.
}
~~~

Nếu cần ghi nhận lỗi rồi truyền tiếp, hãy giữ nguyên semantics:

~~~java
try {
    processCriticalState();
} catch (RuntimeException error) {
    recordFailure(error);
    throw error;
}
~~~

Không có một catch block tổng quát nào có thể bảo đảm JVM hoặc mọi invariant ứng dụng đã được phục hồi sau mọi Error.

## 3. OutOfMemoryError không chỉ có một nguyên nhân

OutOfMemoryError (OOME) là một Error cho biết JVM không thể đáp ứng một nhu cầu cấp phát hoặc tài nguyên bộ nhớ cụ thể. Thông điệp thường chứa manh mối về vùng tài nguyên bị cạn.

| Thông điệp thường gặp | Nguồn có thể liên quan | Điều cần kiểm tra |
|---|---|---|
| Java heap space | Java heap không đủ cho allocation | Heap dump, retained objects, allocation rate, Xmx |
| GC overhead limit exceeded | GC tiêu tốn phần lớn thời gian nhưng thu hồi rất ít | GC log, live set, leak, heap sizing |
| Metaspace | Class metadata không đủ vùng hoặc đạt giới hạn | Class loading/unloading, class loader retention, MaxMetaspaceSize |
| Direct buffer memory | Direct/mapped buffer hoặc native buffer budget | Buffer pool metrics, NMT, lifecycle của buffer |
| Unable to create new native thread | OS/JVM không tạo thêm thread được | Thread count, stack memory, PID/thread limits, native memory |
| Requested array size exceeds VM limit | Kích thước array vượt giới hạn implementation | Input size, integer overflow, batching |
| Native memory allocation (malloc) failed | Cấp phát native thất bại | OS memory, address space, native libraries, container limits |

Thông điệp cụ thể và khả năng xuất hiện phụ thuộc JDK, JVM implementation và nguồn cấp phát.

### Java heap space

Heap có thể cạn vì live set thực sự lớn, allocation burst, cache không giới hạn hoặc memory leak. Tăng Xmx có thể giúp nếu heap sizing chưa phù hợp và host còn headroom, nhưng không sửa retention leak.

### GC overhead limit exceeded

HotSpot có thể phát hiện tình huống GC dành phần lớn thời gian nhưng chỉ thu hồi được rất ít heap. Đây là dấu hiệu áp lực bộ nhớ nghiêm trọng; không nên chỉ tắt giới hạn để che triệu chứng mà không điều tra live set và allocation.

### Metaspace

Metaspace giữ class metadata. Tăng số class được nạp, class loader bị giữ lại hoặc redeploy lặp lại có thể làm metadata tăng. Kiểm tra class loading/unloading và đường giữ class loader trước khi tăng giới hạn.

### Direct buffer memory

DirectByteBuffer có thể dùng native memory ngoài Java heap. Heap histogram có thể không phản ánh toàn bộ backing memory. Kiểm tra BufferPoolMXBean, direct memory limit, NMT và lifecycle của buffer.

### Unable to create new native thread

Mỗi platform thread cần tài nguyên native, thường bao gồm stack và cấu trúc OS. Thread leak, thread pool không giới hạn, PID limit hoặc giới hạn container có thể làm việc tạo thread thất bại dù Java heap còn chỗ.

### Requested array size exceeds VM limit

Đây thường là lỗi kích thước hoặc logic input hơn là bằng chứng heap đang đầy. Kiểm tra tính toán length, overflow, dữ liệu đầu vào và giới hạn của array trong JVM.

## 4. StackOverflowError và lỗi đệ quy

StackOverflowError thường xảy ra khi thread dùng hết stack do đệ quy quá sâu hoặc chuỗi lời gọi bất thường.

~~~java
int recurse(int value) {
    return recurse(value + 1);
}
~~~

Đoạn code này không có điều kiện dừng. Mỗi lời gọi tạo thêm frame cho tới khi stack không còn đủ chỗ.

### Có phải restart toàn JVM?

StackOverflowError thường được ném trên thread đang tràn stack. Trong một số trường hợp thread có thể kết thúc và process tiếp tục. Nhưng nếu lỗi xảy ra trong đường xử lý quan trọng hoặc lặp lại trên nhiều request, instance có thể không còn đáp ứng đúng.

Cần kiểm tra:

- Stack trace và vị trí đệ quy.
- Có recursion không có base case hay không.
- Input có tạo cây quá sâu không.
- Có cycle trong cấu trúc dữ liệu gây đệ quy vô hạn không.
- Lỗi xảy ra trên request thread, worker hay thread nội bộ.

### Không tăng Xss như giải pháp đầu tiên

Tăng -Xss có thể cho mỗi platform thread stack lớn hơn, nhưng cũng làm tăng native memory tiêu thụ trên mỗi thread và có thể khiến số thread tối đa giảm. Hãy sửa thuật toán hoặc giới hạn độ sâu trước; chỉ điều chỉnh stack size khi có số liệu và hiểu tác động tổng thể.

## 5. Fatal JVM crash và hs_err_pid log

Khi HotSpot gặp lỗi native hoặc lỗi nội bộ nghiêm trọng, JVM có thể ghi một file lỗi thường có tên dạng:

~~~text
hs_err_pid12345.log
~~~

Tên file và vị trí phụ thuộc process, cấu hình ErrorFile và quyền ghi.

File này thường chứa:

- Loại fatal error và signal.
- Phiên bản JVM, vendor và build.
- Thông tin thread gặp lỗi.
- Native và Java stack frames.
- Process/thread information.
- Loaded libraries và native frames.
- Heap, memory mapping và runtime flags.
- Vị trí core dump nếu có.

### Fatal error log không phải heap dump

hs_err_pid log là báo cáo crash của JVM. Nó không chứa toàn bộ object graph trên heap như HPROF heap dump.

Core dump là snapshot bộ nhớ process ở mức hệ điều hành, có thể dùng với debugger phù hợp để phân tích native crash. Heap dump là định dạng phục vụ phân tích object graph Java. Ba artifact này trả lời các câu hỏi khác nhau.

### Các vùng cần đọc trước

1. Header: loại lỗi, signal, PC và phiên bản JVM.
2. Current thread: thread gặp lỗi.
3. Native/Java frames: stack tại thời điểm crash.
4. Problematic frame: thư viện hoặc mã native liên quan nếu được xác định.
5. VM state và thread list.
6. Heap/memory information.
7. Dynamic libraries và command line.
8. Các thông tin cuối file về core dump và runtime configuration.

Không kết luận ngay rằng thư viện xuất hiện trong problematic frame chắc chắn là nguyên nhân gốc. Có thể lỗi bắt nguồn từ memory corruption trước đó hoặc một native component khác.

## 6. Process bị hệ điều hành kết thúc

Không phải mọi JVM termination đều tạo hs_err_pid log. Nếu process bị SIGKILL, bị container runtime kill hoặc máy bị tắt đột ngột, JVM có thể không có cơ hội chạy shutdown hook hay ghi error report.

### OOM killer của Linux

Nếu hệ điều hành hoặc container memory controller kết luận process vượt giới hạn, process có thể bị kill. Khi đó ứng dụng có thể biến mất mà không có Java OutOfMemoryError.

Cần kiểm tra:

- Kernel log hoặc journal.
- Container runtime events.
- Kubernetes pod/container termination reason.
- Exit code và signal.
- Memory limit và usage của cgroup.
- Host memory pressure.

### SIGTERM và SIGKILL

- SIGTERM thường yêu cầu process kết thúc; JVM trên nền tảng hỗ trợ có thể chuyển tín hiệu thành yêu cầu shutdown.
- SIGINT thường tương ứng ngắt từ terminal; hành vi shutdown phụ thuộc platform.
- SIGKILL không thể bị process bắt hoặc trì hoãn; shutdown hooks không chạy.
- Power loss hoặc node failure cũng không cho ứng dụng cơ hội cleanup.

Không dùng SIGKILL làm bước đầu nếu còn khả năng graceful shutdown. Nhưng cũng cần timeout rõ ràng để tránh một process treo mãi trong giai đoạn drain.

## 7. Khi nào nên tiếp tục, cô lập hay restart?

Quyết định restart nên dựa trên khả năng phục hồi và phạm vi ảnh hưởng, không chỉ dựa vào tên exception.

| Quan sát | Hành động thường phù hợp |
|---|---|
| Lỗi validation hoặc lỗi riêng một request | Trả lỗi request, giữ instance |
| Dependency tạm thời lỗi, circuit breaker còn hoạt động | Degrade hoặc retry có giới hạn |
| Một worker lỗi nhưng pool và shared state còn khỏe | Thay worker/task, theo dõi |
| Một subsystem bị lỗi nhưng có thể cô lập | Tắt subsystem hoặc đánh dấu feature unavailable |
| OOME lặp lại, allocation thất bại, service không còn đáp ứng | Rút instance khỏi traffic và restart có kiểm soát nếu recovery không đáng tin |
| Thread exhaustion hoặc native resource exhaustion | Ngừng nhận tải, thu thập evidence, xử lý resource leak rồi restart khi cần |
| Fatal JVM crash | Process mới phải được supervisor khởi động |
| OS/container kill do memory limit | Xác định nguyên nhân và điều chỉnh resource/workload trước khi restart lặp lại |
| Data corruption hoặc invariant dùng chung không còn đáng tin | Cô lập instance, phục hồi từ state bền vững và restart theo runbook |

### Các tín hiệu ủng hộ restart

- JVM đã crash hoặc process đã thoát.
- OOME làm các thao tác thiết yếu liên tục thất bại.
- Instance không thể đạt readiness hoặc không thể xử lý request trong thời gian vượt ngưỡng.
- Thread pool, native thread hoặc connection resource đã cạn và không có cách phục hồi tại chỗ.
- Deadlock hoặc trạng thái nội bộ không thể phục hồi đã được xác nhận.
- Có dấu hiệu state in-memory không còn nhất quán sau lỗi.
- Runtime đang ở trạng thái không thể thu thập đủ bằng chứng hoặc thực hiện shutdown an toàn.

### Các tín hiệu chưa đủ để restart

- Một request ném exception.
- Một lần young GC pause.
- Heap used cao nhưng còn headroom và latency bình thường.
- Một thread worker kết thúc nhưng executor tự thay thế.
- Một alert đơn lẻ chưa được xác nhận.
- Một lỗi dependency ngoài JVM trong khi service vẫn degrade an toàn.

Restart có chi phí: mất cache nóng, warm-up JIT, kết nối, state local và có thể gây tải dồn lên các instance còn lại. Hãy đưa chi phí này vào quyết định.

## 8. Quy trình phản ứng ban đầu khi sự cố xảy ra

Trong incident, ưu tiên bảo vệ người dùng và dữ liệu, sau đó giữ bằng chứng đủ để tìm nguyên nhân.

### Giai đoạn 1: ổn định dịch vụ

- Xác định instance/process bị ảnh hưởng.
- Nếu instance không còn đáng tin, chuyển readiness thành false để ngừng nhận traffic mới.
- Kiểm tra các instance còn lại có đủ capacity hay không.
- Tránh restart đồng loạt nếu có thể tạo overload cho dependency.
- Hạn chế retry storm từ client hoặc upstream.

### Giai đoạn 2: ghi nhận bằng chứng

Nếu JVM còn phản hồi, thu thập những thông tin phù hợp:

- JDK version, VM flags và command line.
- GC log và heap metrics.
- Thread dump.
- JFR recording hoặc dump recording hiện có.
- Class histogram hoặc heap dump nếu đủ disk và thời gian.
- Application log, request/correlation ID và deployment version.

Nếu JVM đã crash, thu thập:

- hs_err_pid log.
- Core dump nếu OS đã tạo.
- Container/pod events và exit code.
- Kernel/OOM killer log.
- GC log và JFR file được ghi trước crash.
- Startup configuration và artifact version.

### Giai đoạn 3: quyết định recovery

Xác định lỗi là transient, cô lập được hay làm mất độ tin cậy của instance. Chọn continue, degrade, drain/restart hoặc replace process theo runbook.

### Giai đoạn 4: xác nhận sau recovery

Không coi process mới có PID là đã phục hồi. Kiểm tra readiness, dependency connectivity, error rate, GC behavior, thread count, queue depth và dữ liệu nghiệp vụ.

## 9. Graceful restart là một quy trình có thứ tự

Một restart có kiểm soát cần cho ứng dụng cơ hội hoàn tất công việc đang chạy và đóng tài nguyên.

~~~text
Incident detected
       |
       v
Mark instance Not Ready
       |
       v
Stop accepting new work
       |
       v
Drain in-flight requests / tasks
       |
       v
Persist checkpoint and flush required state
       |
       v
Close pools, clients and resources
       |
       v
Exit process within shutdown deadline
       |
       v
Supervisor starts replacement instance
       |
       v
Warm up and verify readiness
       |
       v
Return instance to service
~~~

### 1. Đánh dấu Not Ready

Load balancer hoặc orchestrator ngừng gửi request mới tới instance. Đây là bước quan trọng để giảm số task mới xuất hiện trong lúc drain.

### 2. Ngừng nhận công việc mới

Đóng listener, ngừng poll message hoặc tạm dừng scheduler. Không nhận thêm task trong lúc đang kết thúc.

### 3. Drain công việc đang chạy

Chờ request và task đang thực thi hoàn tất trong một deadline. Task quá hạn có thể cần cancel theo semantics của ứng dụng.

Không chờ vô hạn. Một request bị treo có thể khiến process không bao giờ kết thúc.

### 4. Lưu trạng thái cần thiết

Persist checkpoint, offset, lease hoặc trạng thái công việc vào hệ thống bền vững. Không dựa vào shutdown hook để lưu toàn bộ state chỉ tồn tại trong heap.

### 5. Đóng tài nguyên

Đóng database pool, HTTP client, message consumer, scheduler, file và native handle theo API lifecycle.

### 6. Kết thúc process

Sau deadline, nếu process vẫn chưa kết thúc, supervisor có thể buộc kết thúc theo chính sách đã định. Force kill không chạy cleanup hook.

### 7. Warm-up và readiness

Instance mới chỉ nên nhận traffic sau khi đã nạp cấu hình, kiểm tra dependency cần thiết, khởi tạo resource và đạt ngưỡng readiness.

## 10. Shutdown hook: hữu ích nhưng có giới hạn

Java cho phép đăng ký shutdown hook:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    stopAcceptingRequests();
    closeResources();
}));
~~~

Hook được chạy trong quá trình shutdown bình thường do các nguyên nhân như System.exit() hoặc tín hiệu kết thúc được JVM xử lý theo platform.

### Những giới hạn quan trọng

- Hook không được bảo đảm chạy khi process bị SIGKILL.
- Hook không được bảo đảm chạy khi host mất điện hoặc kernel crash.
- Fatal JVM crash có thể khiến hook không chạy.
- Nhiều hook có thể chạy đồng thời; không giả định thứ tự giữa chúng.
- Hook có thể treo nếu chờ resource hoặc thread vô hạn.
- Hook không nên khởi động công việc mới hoặc chờ một service đã shutdown trước đó.
- System.exit() khởi tạo shutdown sequence; Runtime.halt() kết thúc JVM ngay và bỏ qua shutdown hooks.

### Giữ hook ngắn và có deadline

Hook nên điều phối cleanup cần thiết, có timeout rõ ràng và tránh phụ thuộc vòng tròn giữa các subsystem.

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    server.stopAccepting();
    executor.shutdown();

    try {
        if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }

    databasePool.close();
}));
~~~

Đây là ví dụ minh họa. Deadline thực tế phải nhỏ hơn termination grace period của orchestrator để hook có thời gian hoàn tất trước khi process bị force kill.

## 11. Cấu hình chẩn đoán cho OutOfMemoryError

HotSpot có các tùy chọn giúp lưu bằng chứng khi gặp OOME. Cú pháp và hỗ trợ cần xác minh trên JDK/vendor mục tiêu.

### Heap dump khi OOME

~~~bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/log/java/heap
~~~

Heap dump giúp phân tích object graph, retained heap và path to GC roots. Hãy bảo đảm:

- Thư mục tồn tại và JVM có quyền ghi.
- Volume còn đủ dung lượng.
- File không bị ghi đè ngoài ý muốn.
- Có chính sách bảo vệ dữ liệu nhạy cảm.
- Đã kiểm tra tác động pause và dung lượng artifact.

Heap dump có thể rất lớn. Nếu cùng volume với log hoặc application data, việc ghi dump có thể làm đầy disk và gây sự cố thứ cấp.

### Fatal error log

~~~bash
-XX:ErrorFile=/var/log/java/hs_err_pid%p.log
~~~

Tùy chọn này đặt vị trí file lỗi HotSpot khi xảy ra fatal error. Nếu path không ghi được, JVM có thể dùng vị trí fallback theo runtime/platform.

### Hành vi khi gặp OOME

HotSpot cung cấp các tùy chọn thường gặp:

~~~bash
-XX:+ExitOnOutOfMemoryError
-XX:+CrashOnOutOfMemoryError
~~~

ExitOnOutOfMemoryError yêu cầu JVM kết thúc khi OOME xảy ra. CrashOnOutOfMemoryError yêu cầu tạo fatal crash path khi gặp OOME. Tác động cụ thể và hỗ trợ có thể khác theo JDK; hãy kiểm tra tài liệu và thử nghiệm trên đúng runtime trước khi triển khai.

Hai tùy chọn này không sửa nguyên nhân OOME. Chúng giúp chuyển trạng thái lỗi thành termination rõ ràng để supervisor thay process, nhưng cũng làm mất khả năng tiếp tục xử lý trong process hiện tại.

### Không coi heap dump là luôn thành công

Trong tình huống thiếu memory hoặc disk, quá trình ghi dump có thể thất bại hoặc không hoàn tất. Hãy thiết kế incident response để vẫn có thể dùng GC log, JFR, OS metrics và error log làm bằng chứng bổ sung.

## 12. Thu thập bằng chứng khi JVM còn sống

Nếu JVM vẫn phản hồi, có thể thu thập snapshot trước khi restart.

### Thread dump

~~~bash
jcmd <pid> Thread.print
~~~

Thread dump giúp kiểm tra:

- Thread đang RUNNABLE, BLOCKED, WAITING hoặc TIMED_WAITING.
- Deadlock và lock contention.
- Thread pool bị cạn hoặc worker bị kẹt.
- Stack của request/worker quan trọng.
- Thread count tăng bất thường.

Có thể lấy nhiều snapshot cách nhau một khoảng thời gian ngắn để xem thread có tiến triển hay bị kẹt. Không nên tạo quá nhiều dump lớn trong một incident.

### Heap information và class histogram

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
~~~

Heap info cung cấp trạng thái heap tại thời điểm đo. Histogram cho biết class nào có nhiều instance hoặc shallow bytes lớn. Histogram có thể gây tác động đáng kể tùy JDK và tùy chọn; cân nhắc trước khi chạy trên process đang quá tải.

### JFR

~~~bash
jcmd <pid> JFR.dump name=continuous filename=/var/log/java/incident.jfr
~~~

Lệnh dump recording đang tồn tại, nếu recording tương ứng đang hoạt động. JFR có thể cung cấp allocation, GC, thread, lock và runtime event tùy recording settings.

Nếu không có recording trước incident, việc bắt đầu recording sau khi process đã suy kiệt có thể không giúp nhiều và có thể tạo thêm overhead. Cân nhắc continuous recording có giới hạn dung lượng từ trước cho production quan trọng.

## 13. Native memory và thread exhaustion

Khi heap used thấp nhưng process vẫn không thể cấp phát native resource hoặc tạo thread, đừng chỉ tăng Xmx.

### Native Memory Tracking

HotSpot có thể bật Native Memory Tracking khi JVM khởi động:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Sau đó có thể xem snapshot:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

NMT có overhead và chỉ theo dõi những nhóm native allocation mà HotSpot quản lý/ghi nhận; nó không phải bản đồ đầy đủ cho mọi allocation của thư viện native bên thứ ba hoặc toàn bộ memory của process.

### Thread exhaustion

Kiểm tra:

- Số platform thread hiện tại.
- Thread pool có queue hoặc worker không giới hạn không.
- Thread nào bị block lâu.
- OS process/thread limit.
- Container PID limit.
- Stack size và tổng native memory.
- Virtual thread count nếu ứng dụng dùng virtual threads; phân biệt số virtual thread với số carrier/platform thread.

Virtual thread nhẹ hơn platform thread về chi phí stack/thread mapping, nhưng vẫn có thể giữ object graph, task và resource. Số lượng virtual thread lớn không miễn nhiễm với heap pressure hoặc giới hạn connection pool.

### Direct memory

Dùng BufferPoolMXBean hoặc JMX metrics để theo dõi direct buffer count, memory used và capacity. Kết hợp NMT và heap dump để phân biệt wrapper object trên heap với backing memory native.

## 14. Chính sách restart của supervisor và orchestrator

JVM không nên tự quản lý toàn bộ lifecycle của chính process. Một supervisor như systemd, container runtime hoặc Kubernetes có thể theo dõi exit status và khởi động process thay thế.

### Restart policy

Chính sách cần trả lời:

- Restart khi process exit với mọi exit code hay chỉ exit code lỗi?
- Có giới hạn số lần restart trong một cửa sổ không?
- Backoff tăng dần thế nào?
- Có jitter để tránh nhiều instance restart đồng thời không?
- Khi nào chuyển sang trạng thái cần can thiệp thủ công?
- Có lưu crash count và lý do termination không?

### Backoff và restart storm

Nếu một JVM khởi động rồi crash ngay, restart liên tục có thể tạo vòng lặp:

~~~text
Start -> Crash -> Immediate restart -> Crash -> ...
~~~

Dùng exponential backoff có giới hạn và jitter để tránh đồng loạt retry. Cần alert khi crash loop vượt ngưỡng.

### Kubernetes: readiness, liveness và startup probe

- **Readiness probe:** quyết định Pod có nhận traffic hay không. Readiness failure thường loại Pod khỏi Service endpoints nhưng không tự restart container.
- **Liveness probe:** phát hiện process/container không còn sống khỏe theo định nghĩa probe; failure kéo dài có thể khiến kubelet restart container.
- **Startup probe:** dành thời gian cho ứng dụng khởi động; khi chưa thành công, liveness/readiness chưa được áp dụng theo cấu hình probe.

Không dùng liveness probe để kiểm tra mọi dependency bên ngoài. Một database tạm thời chậm có thể làm liveness fail và gây restart storm dù JVM vẫn khỏe. Readiness thường phù hợp hơn để ngừng gửi traffic khi dependency thiết yếu chưa sẵn sàng.

### Termination grace period

Khi Kubernetes gửi tín hiệu kết thúc, container có một khoảng termination grace period. Ứng dụng cần đánh dấu not-ready, ngừng nhận việc và drain trong thời gian ngắn hơn deadline này. Sau thời hạn, container có thể bị SIGKILL.

## 15. Không nhầm restart với recovery dữ liệu

Restart process chỉ tạo một JVM mới. Nó không tự khôi phục state nghiệp vụ đã mất hoặc sửa dữ liệu đã ghi một phần.

Các hệ thống bền vững cần:

- Transaction boundary rõ ràng.
- Idempotency key cho thao tác có thể retry.
- Durable queue/offset.
- Checkpoint hoặc snapshot.
- Outbox/inbox pattern khi phù hợp.
- Retry có giới hạn và backoff.
- Reconciliation sau khi service hoạt động lại.

### Ví dụ consumer xử lý message

Một consumer có thể xử lý message rồi crash trước khi commit offset. Sau restart, message có thể được gửi lại. Handler cần idempotent hoặc transactionally coordinate side effect và offset.

~~~java
void handle(Message message) {
    if (alreadyProcessed(message.id())) {
        return;
    }

    performBusinessChange(message);
    recordProcessed(message.id());
}
~~~

Ví dụ này chỉ minh họa ý tưởng; kiểm tra trùng lặp và cập nhật business state phải được bảo vệ bằng transaction hoặc cơ chế atomic phù hợp.

### Không lưu state quan trọng chỉ trong shutdown hook

Shutdown hook có thể không chạy khi process bị kill hoặc crash. State cần phục hồi phải được ghi bền vững trong quá trình hoạt động bình thường, không chờ tới giây cuối cùng của shutdown.

## 16. Rolling restart và restart toàn bộ dịch vụ

Với dịch vụ nhiều instance, rolling restart thường giảm gián đoạn so với restart toàn bộ cùng lúc.

### Rolling restart

- Rút một instance khỏi traffic.
- Drain request/task.
- Kết thúc instance.
- Khởi động phiên bản mới.
- Chờ readiness.
- Chuyển sang instance tiếp theo.

Cần giữ đủ capacity trong suốt rollout và tránh vượt giới hạn connection tới dependency.

### Khi nào cần restart toàn bộ?

Một số thay đổi runtime hoặc state shared có thể yêu cầu thay toàn bộ instance, nhưng cần kế hoạch tránh mất quorum hoặc làm cạn capacity. Với cluster, hãy tuân theo thứ tự và availability constraint của hệ thống.

### Restart không phải biện pháp sửa nguyên nhân

Nếu memory leak, bad input hoặc native crash tái diễn, restart chỉ giải phóng trạng thái process tạm thời. Cần theo dõi thời gian tới OOME/crash, heap growth slope, thread count và tỷ lệ lỗi để tìm nguyên nhân.

## 17. Kiểm tra sau khi JVM khởi động lại

Một process mới chỉ được coi là phục hồi khi các điều kiện vận hành và nghiệp vụ quan trọng được xác nhận.

Checklist sau restart:

1. Process mới chạy đúng JDK, flags và artifact version.
2. Startup log không có lỗi cấu hình hoặc class loading.
3. Readiness probe thành công.
4. Dependency connection pool và client đã khởi tạo.
5. Consumer/worker đã bắt đầu xử lý.
6. Queue depth và backlog không tiếp tục tăng bất thường.
7. Error rate và timeout trở lại mức chấp nhận được.
8. Heap used/committed và allocation rate ổn định.
9. Thread count và native memory không tăng bất thường.
10. GC pause và CPU không vượt ngưỡng.
11. Không có crash loop hoặc restart lặp lại.
12. Dữ liệu nghiệp vụ được reconciliation nếu incident có thể làm xử lý một phần.

### Theo dõi sau restart

Warm-up JIT và cache cold có thể khiến latency ban đầu khác steady state. Đừng mở traffic tối đa ngay nếu instance cần warm-up hoặc hệ thống đang hồi phục sau backlog.

Tăng traffic theo từng bước và quan sát p95/p99, CPU, GC và dependency saturation.

## 18. Các anti-pattern thường gặp

| Anti-pattern | Rủi ro | Cách làm phù hợp |
|---|---|---|
| Catch Throwable rồi tiếp tục | Bỏ qua Error và trạng thái không nhất quán | Catch loại lỗi có thể phục hồi, giữ nguyên lỗi nghiêm trọng |
| Restart sau mọi exception | Restart storm và mất cache/warm-up | Quyết định theo phạm vi và health |
| Gọi System.gc() sau OOME | Không sửa retention hoặc native exhaustion | Thu thập evidence và xác định nguồn memory |
| Chờ shutdown hook để persist toàn bộ state | Hook có thể không chạy | Persist/checkpoint trong quá trình xử lý |
| Drain vô thời hạn | Process không kết thúc | Deadline, cancellation và force termination policy |
| Liveness probe phụ thuộc database | Dependency outage gây restart toàn service | Tách readiness khỏi liveness |
| Restart đồng loạt mọi replica | Mất capacity và overload dependency | Rolling/canary restart |
| Retry ngay không backoff | Crash loop và retry storm | Exponential backoff với jitter |
| Chỉ xem heap khi OOME | Bỏ qua native/direct/thread memory | Đối chiếu heap, NMT, OS và container metrics |
| Coi PID mới là phục hồi | Process có thể chưa sẵn sàng hoặc dữ liệu chưa reconcile | Readiness và post-restart verification |

## 19. Quy trình incident mẫu: OOME trong production

Giả sử một instance liên tục ném Java heap space và latency tăng.

### Trước khi restart

1. Đánh dấu instance not-ready và ngừng nhận traffic mới.
2. Xác nhận các replica khác đủ capacity.
3. Thu thập application log, GC log, heap metrics và JFR nếu còn khả năng.
4. Nếu JVM còn phản hồi và disk đủ, tạo heap dump.
5. Lấy thread dump nếu worker hoặc request thread bị kẹt.
6. Xác định OOME có lặp lại và process còn phục vụ được không.
7. Nếu state không đáng tin hoặc allocation thiết yếu thất bại, chọn restart.

### Trong khi restart

1. Dừng consumer/poller và listener.
2. Drain request/task trong deadline.
3. Persist checkpoint hoặc để durable queue giữ công việc chưa xử lý.
4. Đóng client/pool/resource.
5. Kết thúc process; nếu không thoát trước deadline, supervisor áp dụng force termination.

### Sau restart

1. Khởi động instance thay thế với cùng artifact/config đã xác minh.
2. Chờ startup và readiness.
3. Xác nhận dependency, consumer và queue.
4. Theo dõi heap, allocation rate, GC pause và error rate.
5. So sánh heap dump với baseline để xác định retained objects.
6. Nếu heap tăng theo cùng đường sau mỗi restart, xử lý leak hoặc allocation source trước khi mở rộng traffic.

Restart giải phóng heap của process cũ nhưng không chứng minh nguyên nhân đã được sửa. Một leak sẽ tích lũy trở lại nếu đường tham chiếu vẫn còn.

## 20. Bài tập tự kiểm tra

### Bài 1: Exception hay fatal JVM error?

Một request ném IllegalArgumentException; một trường hợp khác process ghi hs_err_pid file rồi thoát.

**Câu hỏi:** Hai sự kiện khác nhau thế nào? Trường hợp nào cần supervisor khởi động process mới?

**Gợi ý:** Phân biệt request exception với fatal VM/process failure.

### Bài 2: Phân loại OutOfMemoryError

Log có ba thông điệp: Java heap space, Direct buffer memory và Unable to create new native thread.

**Câu hỏi:** Mỗi lỗi liên quan tới vùng tài nguyên nào? Nên thu thập metric hoặc artifact gì?

**Gợi ý:** Heap dump, buffer pool metrics, thread count, OS/container limits và NMT.

### Bài 3: Shutdown hook không chạy

Một container bị SIGKILL sau khi vượt termination grace period.

**Câu hỏi:** Vì sao hook không thể bảo đảm cleanup? State nào phải được persist trước shutdown?

**Gợi ý:** SIGKILL không cho process cơ hội xử lý shutdown.

### Bài 4: Chọn readiness hay liveness

Database tạm thời không kết nối được nhưng JVM vẫn phản hồi health endpoint và không có deadlock.

**Câu hỏi:** Probe nào nên thất bại để ngừng gửi traffic? Vì sao không nên restart container chỉ vì database outage?

**Gợi ý:** Readiness mô tả khả năng nhận traffic; liveness mô tả process có còn sống khỏe.

### Bài 5: Restart sau OOME

Ứng dụng gọi System.gc() rồi tiếp tục sau OutOfMemoryError.

**Câu hỏi:** Vì sao đây là recovery không đáng tin? Hãy thiết kế policy thu thập dump, đánh dấu not-ready và restart.

**Gợi ý:** OOME có thể làm allocation và invariant thất bại; GC không sửa leak.

### Bài 6: Consumer crash giữa xử lý message

Consumer ghi side effect rồi crash trước khi commit offset.

**Câu hỏi:** Sau restart message có thể được xử lý lại không? Làm thế nào idempotency hoặc transaction giúp tránh side effect trùng?

**Gợi ý:** Restart không tự rollback external system.

### Bài 7: Restart storm

Một lỗi cấu hình khiến mọi instance crash ngay sau startup; supervisor restart liên tục.

**Câu hỏi:** Cần backoff, jitter, crash-loop alert và rollback như thế nào? Vì sao restart policy không sửa cấu hình sai?

**Gợi ý:** Phân biệt process replacement với remediation của nguyên nhân.

## 21. Ghi nhớ khi quyết định restart JVM

Trước khi restart, hãy trả lời bốn câu hỏi:

1. **Lỗi ở tầng nào?** Request exception, Java Error, OOME, fatal VM crash hay OS/container termination?
2. **Instance còn đáng tin không?** JVM còn phản hồi, invariant còn đúng, tài nguyên còn đủ và request mới có thể được xử lý an toàn?
3. **Bằng chứng nào cần giữ?** hs_err_pid, heap dump, GC log, JFR, thread dump, OS/container events và runtime flags.
4. **Recovery sẽ diễn ra ra sao?** Readiness false, stop accepting, drain, checkpoint, close resource, terminate trong deadline, supervisor restart với backoff và xác nhận readiness sau warm-up.

Không restart chỉ vì một exception, và không tiếp tục chạy chỉ vì process vẫn còn PID. Khi trạng thái runtime hoặc dữ liệu in-memory không còn đáng tin, hãy cô lập instance và thực hiện restart có kiểm soát theo runbook. Persist dữ liệu quan trọng trước sự cố, dùng shutdown hook như lớp cleanup bổ sung, để supervisor quản lý process lifecycle và xác nhận recovery bằng health, metric cùng tính nhất quán nghiệp vụ.

