# Quản lý executor được dùng trong chuỗi CompletableFuture

Một chuỗi CompletableFuture có thể đi qua nhiều bước: đọc dữ liệu, biến đổi, gọi dịch vụ khác, ghi kết quả và xử lý lỗi. Mỗi bước có thể chạy trên thread khác nhau tùy cách nối stage. Nếu không quản lý executor rõ ràng, một tác vụ blocking có thể chiếm thread của common pool, một bước tính toán nặng có thể chạy trên thread xử lý I/O, hoặc executor bị shutdown trước khi stage tiếp theo được lên lịch.

CompletableFuture biểu diễn trạng thái và quan hệ phụ thuộc giữa các kết quả bất đồng bộ. Nó không sở hữu executor, không tự quyết định ngân sách tài nguyên cho ứng dụng và không tự quản lý vòng đời của thread pool do ứng dụng tạo. Component tạo executor phải xác định owner, phạm vi chia sẻ, giới hạn worker/queue và thời điểm shutdown. Mỗi stage cần được gán executor phù hợp với kiểu công việc hoặc chủ động chạy inline khi thao tác rất ngắn.

## 1. Quan hệ giữa CompletableFuture và Executor

CompletableFuture biểu diễn một kết quả có thể hoàn tất trong tương lai. Các phương thức như thenApply, thenCompose, thenCombine, handle và whenComplete tạo stage phụ thuộc vào kết quả trước đó.

Executor quyết định nơi thực thi các task bất đồng bộ được submit. Một chain có thể dùng nhiều executor khác nhau; bản thân CompletableFuture không giữ quyền sở hữu hay tự đóng các executor đó.

Ví dụ một pipeline:

~~~text
load data (I/O executor)
       |
       v
normalize (CPU executor)
       |
       v
call downstream (I/O executor)
       |
       v
assemble response (lightweight continuation)
~~~

Nếu mỗi bước được gán đúng nơi chạy, tác vụ blocking không chiếm worker dành cho tính toán và tác vụ CPU-bound không làm nghẽn pool phục vụ I/O. Nếu không chỉ định rõ, một số stage có thể chạy trên thread hoàn tất stage trước hoặc trên default async facility.

### 1.1. CompletableFuture không sở hữu Executor

Một CompletableFuture có thể tham chiếu đến stage khác và lưu trạng thái kết quả. Khi gọi thenApplyAsync(action, executor), executor được dùng để thực thi action đó. Future không trở thành owner của executor.

Điều này có nghĩa:
- Đóng CompletableFuture không tự shutdown executor.
- Hoàn tất một stage không đóng executor.
- Nhiều chain có thể dùng chung một executor.
- Component tạo executor phải quản lý shutdown.
- Component chỉ được inject một executor dùng chung không được tự ý đóng executor đó.

Cần tách ownership của kết quả bất đồng bộ khỏi ownership của thread pool. Đây là nền tảng để tránh shutdown nhầm tài nguyên dùng chung hoặc giữ executor sống sau khi component đã dừng.

## 2. Phân biệt stage đồng bộ và stage Async

Các method nối stage thường có hai nhóm: non-async và async.

### 2.1. Non-async continuation

Các method như thenApply, thenAccept, thenRun, handle và whenComplete không nhận Executor. Action có thể chạy trên thread hoàn tất stage trước đó hoặc một thread khác tham gia hoàn tất stage, tùy trạng thái và cách stage được hoàn tất.

Nếu stage nguồn đã hoàn tất trước khi đăng ký continuation, action có thể chạy ngay trên thread đang gọi method nối stage. Vì vậy, không được giả định non-async continuation luôn chạy trên worker của một pool cụ thể.

Non-async phù hợp với thao tác rất ngắn, không blocking và không tiêu thụ nhiều CPU. Ví dụ kiểm tra null, ánh xạ một vài field hoặc ghi nhận một metric đơn giản.

Không đặt truy vấn DB, gọi HTTP blocking, đọc file lớn hoặc xử lý CPU nặng trong continuation non-async nếu không muốn các thao tác đó chiếm thread hoàn tất stage trước.

### 2.2. Async continuation không chỉ định Executor

Các method như thenApplyAsync(action), thenComposeAsync(action), handleAsync(action) và whenCompleteAsync(action) không nhận executor. Chúng dùng default async execution facility của CompletableFuture.

Trên các JDK phổ biến, default facility là ForkJoinPool.commonPool(). Nếu common pool không hỗ trợ parallelism tối thiểu theo yêu cầu của implementation, JDK có thể dùng thread mới cho từng task async. Không nên dựa vào fallback này để thiết kế ngân sách thread.

Common pool là tài nguyên dùng chung trong JVM. Những thư viện hoặc thành phần khác cũng có thể sử dụng nó. Nếu đưa tác vụ blocking lâu vào common pool, các task không liên quan có thể phải chờ worker.

### 2.3. Async continuation chỉ định Executor

Các overload có tham số Executor cho phép chọn rõ nơi chạy:

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(this::loadData, ioExecutor)
                .thenApplyAsync(this::transform, cpuExecutor)
                .thenApplyAsync(this::format, cpuExecutor);
~~~

Trong ví dụ, loadData chạy trên ioExecutor; transform và format chạy trên cpuExecutor. Đây là cách thể hiện ý định thực thi rõ ràng và giúp theo dõi pool theo workload.

Nếu một bước trả về CompletableFuture khác, dùng thenCompose hoặc thenComposeAsync để nối kết quả phẳng. Không cần gọi join bên trong thenApply chỉ để chờ một future con.

## 3. Khi nào nên dùng common pool?

Common pool thuận tiện cho các tác vụ async ngắn, không blocking và có chi phí CPU vừa phải. Nó giúp tránh tạo nhiều pool riêng cho những công việc nhỏ.

Không nên xem common pool là nơi mặc định cho mọi tác vụ:
- Tác vụ I/O blocking có thể chiếm worker lâu.
- Một tác vụ CPU-bound quá dài có thể làm chậm các tác vụ khác.
- Queue và worker capacity không thuộc quyền kiểm soát riêng của service.
- Nhiều thư viện trong cùng JVM có thể cạnh tranh common pool.
- Shutdown service không đồng nghĩa common pool được shutdown; đây là tài nguyên dùng chung của JVM.

Nếu cần kiểm soát latency, concurrency hoặc isolation theo dependency, hãy truyền executor riêng cho stage tương ứng.

### 3.1. Không chặn common pool bằng get/join

Mẫu dễ gây nghẽn:

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(() -> {
            return loadRemoteData().join();
        });
~~~

Task trên common pool chờ một future khác. Nếu nhiều task cùng chờ, worker có thể bị giữ trong khi công việc cần hoàn tất future lại đang chờ cùng tài nguyên hoặc pool.

Hãy nối stage thay vì blocking:

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(this::loadRemoteData)
                .thenCompose(Function.identity());
~~~

Nếu loadRemoteData đã trả CompletableFuture, có thể viết trực tiếp:

~~~java
CompletableFuture<Result> result =
        loadRemoteData();
~~~

Dùng thenCompose khi cần nối một stage với một hàm trả về CompletionStage; tránh lồng future và tránh chờ đồng bộ trong worker.

## 4. Quyết định executor theo loại công việc

Một service có thể dùng nhiều executor, nhưng chỉ nên tách khi có lý do về resource isolation hoặc lifecycle.

| Loại công việc | Executor thường phù hợp | Lý do |
| --- | --- | --- |
| CPU-bound transform | Pool hữu hạn theo CPU budget | Tránh tạo quá nhiều runnable task tranh CPU |
| Blocking I/O | Pool riêng có giới hạn hoặc virtual-thread executor có admission control | Cô lập thời gian chờ và tránh chiếm common pool |
| DB query | Executor/bulkhead tương thích connection pool | Tránh nhiều worker cùng chờ connection |
| HTTP downstream | Pool hoặc bulkhead theo dependency | Một API chậm không chiếm hết capacity của API khác |
| Tác vụ rất ngắn | Non-async continuation hoặc pool dùng chung phù hợp | Tránh chi phí chuyển executor không cần thiết |
| Scheduled work | Scheduler riêng | Không để task định kỳ bị chặn bởi batch hoặc I/O dài |

### 4.1. Tách CPU và I/O

Một ví dụ:

~~~java
CompletableFuture<Response> pipeline =
        CompletableFuture.supplyAsync(this::readFromDatabase, dbExecutor)
                .thenApplyAsync(this::normalize, cpuExecutor)
                .thenComposeAsync(this::callRemoteService, httpExecutor)
                .thenApplyAsync(this::buildResponse, cpuExecutor);
~~~

Mỗi stage được đưa vào executor theo loại công việc. readFromDatabase và callRemoteService có thể chờ I/O; normalize và buildResponse tiêu thụ CPU.

Nếu một stage chỉ chuyển tiếp dữ liệu hoặc thực hiện phép biến đổi rất nhỏ, có thể dùng non-async continuation để tránh submit thêm task. Quyết định cần dựa trên thời gian thực thi, blocking behavior và thread context.

### 4.2. Tách theo dependency

Nếu DB và HTTP có giới hạn khác nhau, có thể dùng executor hoặc semaphore riêng cho từng dependency. Không nhất thiết mỗi dependency phải có một thread pool độc lập; bulkhead có thể đủ nếu việc tạo thêm pool làm tăng overhead và độ phức tạp.

Ví dụ:
- DB connection pool có 24 connection dành cho service.
- HTTP downstream A cho phép 40 request đồng thời.
- HTTP downstream B chỉ cho phép 8 request đồng thời.

Executor/permit budget phải phù hợp với giới hạn đó. Một pool có 100 worker không có nghĩa DB hoặc downstream có thể xử lý 100 operation cùng lúc.

### 4.3. Không tạo executor mới cho từng request hoặc từng stage

Tạo một thread pool mới trong mỗi request hoặc mỗi chain sẽ làm số thread, queue và scheduler tăng theo tải. Nó cũng làm lifecycle khó quản lý vì không có owner rõ ràng để shutdown tất cả pool.

Thông thường, component/service tạo executor ở lifecycle khởi tạo, chia sẻ cho các chain trong phạm vi component và shutdown khi component dừng. Không tạo một pool riêng cho mỗi lần gọi thenApplyAsync.

## 5. Thiết kế executor có giới hạn

Thread pool dùng cho CompletableFuture cần giới hạn cả số worker lẫn queue. Pool có worker hữu hạn nhưng queue không giới hạn vẫn có thể giữ rất nhiều task và payload.

### 5.1. Ví dụ ThreadPoolExecutor có bounded queue

~~~java
ExecutorService ioExecutor = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256),
        namedThreadFactory("service-io-"),
        new ThreadPoolExecutor.AbortPolicy());
~~~

Pool có 8 worker và queue tối đa 256 task. Khi không còn capacity, AbortPolicy ném RejectedExecutionException. Các con số chỉ minh họa; cần chọn theo memory/task, latency, downstream connection và CPU quota.

Executors.newFixedThreadPool(n) dùng queue không giới hạn. Nó có worker count cố định nhưng backlog vẫn có thể tăng nếu tốc độ submit vượt tốc độ hoàn tất. Với service chịu tải biến động, hãy cân nhắc ThreadPoolExecutor với bounded queue.

### 5.2. Chọn rejection policy cẩn thận

Với CompletableFuture, rejection policy ảnh hưởng trực tiếp đến khả năng hoàn tất stage.

| Policy | Hành vi | Tác động đến CompletableFuture |
| --- | --- | --- |
| AbortPolicy | Ném RejectedExecutionException | Rejection có thể làm stage async hoàn tất exceptional; caller cần xử lý |
| CallerRunsPolicy | Chạy task trên thread submit nếu executor chưa shutdown | Có thể block thread hoàn tất stage trước; lúc shutdown policy chuẩn bỏ task |
| DiscardPolicy | Bỏ task mới mà không báo lỗi | Stage có thể không bao giờ được thực thi và không hoàn tất |
| DiscardOldestPolicy | Bỏ task đầu queue rồi thử submit task mới | Stage bị bỏ có thể không hoàn tất |

Không dùng policy âm thầm bỏ task cho executor chạy CompletableFuture stage nếu không có cơ chế hoàn tất stage thay thế. Một CompletableFuture chờ mãi có thể giữ request context và các object liên quan.

CallerRunsPolicy có thể tạo backpressure, nhưng task async có thể chạy inline trên thread đang hoàn tất stage trước. Nếu thread đó là event loop, request worker hoặc thread đang giữ lock/connection, latency và tính đúng đắn có thể thay đổi. Khi executor shutdown, CallerRunsPolicy chuẩn không chạy task và không ném exception; cần handler tùy chỉnh nếu caller phải nhận tín hiệu rõ.

### 5.3. Đặt queue capacity theo memory và thời gian chờ

Queue capacity cần dựa trên:
- Số task chờ tối đa.
- Retained bytes trung bình và percentile cao của mỗi task.
- Thời gian chờ tối đa có thể chấp nhận.
- Arrival rate và completion rate.
- Deadline của request.
- Downstream capacity.

Một ước lượng đơn giản:

~~~text
queued memory ≈ queued task count × retained bytes per task
~~~

Nếu mỗi task giữ payload 512 KiB và queue chứa 500 task, payload có thể giữ khoảng 250 MiB, chưa tính object overhead và graph được capture. Với payload biến động lớn, nên giới hạn theo byte hoặc giới hạn đầu vào ngoài queue count.

### 5.4. Rejection phải được chuyển thành kết quả rõ ràng

Khi executor không nhận stage, ứng dụng cần ghi nhận và trả lỗi phù hợp. Không retry ngay lập tức vô hạn vì retry có thể làm queue càng đầy.

Có thể:
- Trả phản hồi quá tải.
- Chờ có timeout trước khi submit.
- Retry có backoff và deadline.
- Dùng durable queue có quota nếu nghiệp vụ cần xử lý sau.
- Giảm tốc producer bằng admission control.

## 6. Ownership: ai tạo và ai đóng executor?

Mỗi executor cần một owner duy nhất chịu trách nhiệm cấu hình, quan sát và shutdown. Việc chia sẻ executor không chuyển quyền sở hữu sang mọi component đang sử dụng nó.

| Loại executor | Owner | Quy tắc |
| --- | --- | --- |
| Executor do service tạo | Service/component đó | Component shutdown khi lifecycle kết thúc |
| Executor được inject từ application | Application hoặc container quản lý | Component sử dụng không tự shutdown |
| Executor dùng chung giữa nhiều service | Module cấp cao quản lý | Chỉ owner đóng sau khi các borrower đã dừng |
| ForkJoinPool.commonPool() | JVM | Không shutdown trong lifecycle của service |
| Executor do framework quản lý | Framework/container | Tuân theo lifecycle và cấu hình framework |

### 6.1. Executor do component sở hữu

Nếu component tạo executor, component phải:
- Giữ reference đến executor.
- Cấu hình worker, queue và thread factory.
- Chặn task mới khi bắt đầu shutdown.
- Chờ các chain đang dùng executor hoàn tất.
- Shutdown executor trong lifecycle stop.
- Ghi nhận task bị từ chối hoặc chưa hoàn tất.

### 6.2. Executor được inject hoặc chia sẻ

Nếu constructor nhận Executor từ application:

~~~java
final class ReportService {
    private final Executor ioExecutor;

    ReportService(Executor ioExecutor) {
        this.ioExecutor = ioExecutor;
    }

    CompletableFuture<Report> createReport() {
        return CompletableFuture.supplyAsync(this::loadReport, ioExecutor);
    }
}
~~~

ReportService chỉ mượn executor để chạy stage. Nó không nên gọi shutdown vì có thể làm hỏng các service khác đang dùng cùng pool.

Một component có thể sở hữu CompletableFuture chain nhưng không sở hữu executor. Hai ownership này phải được ghi rõ trong tài liệu và dependency injection configuration.

### 6.3. Không shutdown common pool

Common pool được chia sẻ trong JVM. Không gọi shutdown lên ForkJoinPool.commonPool() từ một service chỉ vì service đó dùng thenApplyAsync không chỉ định executor. Làm vậy có thể ảnh hưởng các thành phần khác trong cùng process.

## 7. Quản lý lifecycle của chain và executor

Executor phải còn khả dụng khi stage async được lên lịch. Shutdown quá sớm có thể làm stage tiếp theo bị reject dù stage trước đã chạy thành công.

Một lỗi thường gặp:
1. Tạo chain bất đồng bộ.
2. Gọi shutdown executor ngay sau khi trả CompletableFuture.
3. Stage đầu hoàn tất sau đó.
4. Continuation cần submit vào executor đã shutdown.
5. Chain không hoàn tất như dự kiến hoặc chuyển sang exceptional completion.

### 7.1. Không shutdown executor ngay sau submit

~~~java
CompletableFuture<Result> future =
        CompletableFuture.supplyAsync(this::load, executor)
                .thenApplyAsync(this::transform, executor);

executor.shutdown(); // Quá sớm nếu chain chưa hoàn tất.
~~~

shutdown ngăn task mới được nhận. Những task đã được queue có thể tiếp tục, nhưng một continuation chưa được submit vì stage trước còn pending sẽ cần executor sau này. Executor đã shutdown sẽ không nhận continuation đó.

Không đóng executor chỉ vì method tạo chain đã return. Hãy gắn lifecycle của executor với component sở hữu và chỉ shutdown sau khi ngừng nhận công việc mới và các chain đã hoàn tất hoặc được hủy theo policy.

### 7.2. Trình tự shutdown có kiểm soát

Một trình tự phổ biến:
1. Ngừng nhận request hoặc task mới.
2. Ngăn tạo chain mới dùng executor.
3. Chờ các chain in-flight hoàn tất trong deadline.
4. Hủy hoặc đánh dấu timeout các chain còn lại theo policy.
5. Đảm bảo callback/resource cleanup đã kết thúc.
6. Gọi shutdown executor do component sở hữu.
7. Chờ termination trong thời gian giới hạn.
8. Nếu quá hạn, gọi shutdownNow và ghi nhận task chưa bắt đầu.

Ví dụ:

~~~java
static void shutdownAndAwait(
        ExecutorService executor,
        Duration timeout) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(
                timeout.toMillis(), TimeUnit.MILLISECONDS)) {
            List<Runnable> pending = executor.shutdownNow();
            recordPendingTasks(pending.size());
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

Ví dụ chỉ áp dụng cho executor mà component sở hữu. Trước khi gọi hàm này, component phải ngừng tạo chain mới và xử lý các stage còn có thể submit continuation. shutdownNow cố gắng interrupt worker; nó không bảo đảm mọi task đang chạy dừng ngay.

### 7.3. Theo dõi chain in-flight

Đối với service nhận request liên tục, có thể theo dõi số chain đã được nhận nhưng chưa hoàn tất. Khi shutdown, ngừng admission trước rồi chờ bộ đếm về 0 trong một thời hạn.

Bộ đếm cần được tăng đúng một lần khi chain được nhận và giảm đúng một lần khi chain hoàn tất, kể cả exceptional completion hoặc cancellation. Có thể dùng whenComplete để ghi nhận kết thúc; callback nên ngắn và không được phụ thuộc vào executor đang sắp shutdown nếu không cần thiết.

## 8. Nối stage đúng cách và tránh blocking wait

CompletableFuture cung cấp thenApply, thenCompose và các biến thể async để biểu diễn dependency. Dùng đúng method giúp giảm nested future và tránh giữ worker trong lúc chờ.

### 8.1. Dùng thenCompose cho async operation

Không nên:

~~~java
CompletableFuture<CompletableFuture<User>> nested =
        loadAccountAsync().thenApply(this::loadUserAsync);
~~~

Nên:

~~~java
CompletableFuture<User> user =
        loadAccountAsync().thenCompose(this::loadUserAsync);
~~~

thenCompose nối future do function trả về vào chain. Caller nhận một future biểu diễn kết quả cuối thay vì phải xử lý future lồng nhau.

### 8.2. Tránh join/get bên trong worker

Không nên submit task vào cùng bounded executor rồi block chờ task con cần worker của pool đó. Nếu mọi worker đều chờ task con trong queue, pool có thể starvation.

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(() -> {
            return anotherFuture().join();
        }, executor);
~~~

Hãy nối:

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(this::loadInput, executor)
                .thenCompose(this::continueAsync);
~~~

join/get có thể phù hợp ở boundary đồng bộ của ứng dụng, nơi caller thật sự cần kết quả và có timeout phù hợp. Tránh dùng chúng bên trong stage để mô phỏng composition bất đồng bộ.

### 8.3. Non-async callback cần nhẹ

thenApply, whenComplete và handle có thể chạy trên thread hoàn tất stage. Nếu callback ghi log đồng bộ, serialize payload lớn hoặc gọi remote service, thread hoàn tất có thể bị giữ lâu.

Giữ callback non-async ngắn. Nếu cần công việc đáng kể, chỉ định executor rõ ràng bằng overload async.

## 9. Quản lý tài nguyên bên trong stage

Mỗi stage cần xác định tài nguyên nào được cấp phát và ai đóng nó. Không để connection, stream hoặc native buffer sống qua nhiều stage nếu không có lý do và owner rõ ràng.

### 9.1. Đóng connection trong stage sử dụng

~~~java
CompletableFuture<User> user =
        CompletableFuture.supplyAsync(() -> {
            try (Connection connection = dataSource.getConnection()) {
                return queryUser(connection);
            } catch (SQLException failure) {
                throw new CompletionException(failure);
            }
        }, dbExecutor);
~~~

Connection được đóng/trả về pool khi query hoàn tất, không được giữ trong lúc chain chuyển sang gọi HTTP hoặc CPU transform.

### 9.2. Không trả resource đã đóng cho stage tiếp theo

Không trả InputStream hoặc Connection ra khỏi stage nếu try-with-resources đã đóng chúng trước khi stage sau dùng. Hãy chuyển dữ liệu đã đọc, DTO bất biến hoặc một resource handle có ownership được chuyển giao rõ.

Nếu cần truyền resource qua nhiều stage, cần xác định:
- Stage nào sở hữu resource.
- Stage nào chỉ mượn.
- Khi nào resource được đóng.
- Điều gì xảy ra khi một stage fail hoặc bị cancel.
- Có thể có hai stage sử dụng đồng thời hay không.

### 9.3. Cleanup khi chain thất bại

Dùng try-with-resources cho tài nguyên có scope trong một stage. Với resource có scope dài hơn một stage, thiết kế owner wrapper có close idempotent và gắn cleanup vào mọi đường kết thúc: success, exceptional completion, timeout và cancellation.

whenComplete có thể dùng để ghi nhận hoặc cleanup nhẹ. Nếu cleanup cần executor riêng, executor đó phải còn sống đến khi callback được thực thi. Cleanup quan trọng không nên phụ thuộc vào một pool đã bị shutdown.

## 10. Exception và exceptional completion

Khi một stage ném exception, dependent stage bình thường thường không chạy tiếp. Chain chuyển sang exceptional completion cho đến khi có stage xử lý lỗi như exceptionally, handle hoặc whenComplete.

### 10.1. exceptionally

Dùng exceptionally khi muốn ánh xạ lỗi thành fallback cùng kiểu kết quả:

~~~java
CompletableFuture<Result> safe =
        pipeline.exceptionally(failure -> fallbackResult());
~~~

exceptionally chỉ xử lý nhánh lỗi. Không dùng fallback để che lỗi quá tải hoặc rejection mà không ghi metric và giữ nguyên khả năng chẩn đoán.

### 10.2. handle

handle nhận cả kết quả và lỗi:

~~~java
CompletableFuture<Response> response =
        pipeline.handle((value, failure) -> {
            if (failure != null) {
                return mapFailure(failure);
            }
            return toResponse(value);
        });
~~~

Nếu handle có công việc nặng, dùng handleAsync với executor phù hợp. handle non-async có thể chạy trên thread hoàn tất stage trước.

### 10.3. whenComplete

whenComplete phù hợp để ghi nhận kết quả, latency hoặc cleanup nhẹ mà không thay đổi kết quả gốc khi callback thành công:

~~~java
CompletableFuture<Result> observed =
        pipeline.whenComplete((value, failure) ->
                recordCompletion(value, failure));
~~~

Nếu callback whenComplete ném exception, stage được trả về có thể hoàn tất exceptional. Không để metrics/logging callback làm thay đổi semantics nghiệp vụ ngoài ý muốn.

### 10.4. Xử lý RejectedExecutionException

Khi executor không nhận task async, stage liên quan có thể hoàn tất exceptional. Hãy kiểm tra cause chain vì lỗi có thể được bọc trong CompletionException hoặc ExecutionException tùy cách quan sát.

Ghi riêng:
- Rejection do queue đầy.
- Rejection do executor shutdown.
- Lỗi trong chính task.
- Timeout của dependency.
- Cancellation từ caller.

Không retry tất cả exceptional completion như cùng một loại lỗi. Rejection do shutdown thường là lỗi lifecycle; retry vào executor đã shutdown không giúp ích.

## 11. Cancellation và timeout của CompletableFuture

Cancellation của CompletableFuture không đồng nghĩa task nền chắc chắn bị interrupt hoặc dừng. CompletableFuture quản lý trạng thái completion; nó không luôn có quyền kiểm soát cơ chế thực thi của task underlying.

### 11.1. cancel không bảo đảm dừng computation

~~~java
future.cancel(true);
~~~

Với CompletableFuture, tham số mayInterruptIfRunning không được dùng để điều khiển xử lý theo cách của một FutureTask thông thường; cancellation hoàn tất future theo trạng thái cancelled nhưng không bảo đảm interrupt thread đang chạy computation.

Nếu task đang thực hiện I/O, cần timeout/cancel ở HTTP client, JDBC statement hoặc API tương ứng. Nếu task tính toán, có thể truyền cancellation token và kiểm tra tại điểm an toàn. Không giải phóng permit hoặc đóng resource chỉ vì future đã được cancel nếu operation vẫn đang dùng chúng.

### 11.2. orTimeout không tự dừng task

~~~java
CompletableFuture<Result> bounded =
        pipeline.orTimeout(500, TimeUnit.MILLISECONDS);
~~~

orTimeout làm CompletableFuture hoàn tất exceptional nếu chưa hoàn tất trong thời gian chỉ định. Nó không tự bảo đảm thao tác I/O hoặc CPU bên dưới dừng. completeOnTimeout cũng chỉ hoàn tất future bằng giá trị thay thế; nó không tự hủy computation gốc.

Cần phối hợp:
- Deadline tổng của request.
- Timeout cho connection acquisition và I/O.
- Cancellation token hoặc API cancel thực tế.
- Cleanup trong finally.
- Quy tắc giữ permit đến khi operation thực sự kết thúc.

### 11.3. Cancellation không tự lan truyền toàn chain theo ý muốn

Hủy một dependent future không mặc nhiên hủy mọi upstream stage, sibling stage hoặc operation ngoài JVM. Một chain có thể đã khởi chạy nhiều tác vụ độc lập.

Nếu nghiệp vụ yêu cầu hủy toàn bộ công việc, cần thiết kế cancellation propagation rõ:
1. Tạo token hoặc scope cancellation cho request.
2. Truyền token vào các stage và API downstream hỗ trợ cancel.
3. Khi caller hủy, yêu cầu từng operation dừng.
4. Chờ hoặc xác nhận operation đã dừng trước cleanup resource.
5. Ghi nhận stage nào đã hoàn tất, đang dừng hoặc không thể hủy.

## 12. Context propagation qua executor

Khi stage chuyển sang executor khác, nó có thể chạy trên thread khác với thread nhận request. Không giả định ThreadLocal tự động được truyền giữa các executor.

Các context thường cần xem xét:
- MDC/logging correlation ID.
- SecurityContext hoặc tenant identity.
- Trace/span context.
- Locale và request metadata.
- Transaction context nếu framework có propagation riêng.

Có thể capture context trước khi submit và cài/khôi phục context trong task wrapper. Với framework, ưu tiên cơ chế context propagation chính thức. Tránh tự sao chép toàn bộ request context lớn vào mọi stage vì điều đó làm tăng retained heap.

Nếu dùng wrapper, phải khôi phục trạng thái trước đó trong finally để tránh context rò rỉ giữa các task dùng chung worker thread.

## 13. Ví dụ pipeline với executor có owner rõ ràng

Ví dụ sau minh họa một component sở hữu hai executor: một cho I/O và một cho CPU. Component sử dụng chúng cho nhiều request và đóng chúng khi lifecycle kết thúc.

~~~java
final class DataPipeline implements AutoCloseable {
    private final ExecutorService ioExecutor =
            new ThreadPoolExecutor(
                    12, 12,
                    0L, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(300),
                    namedThreadFactory("pipeline-io-"),
                    new ThreadPoolExecutor.AbortPolicy());

    private final ExecutorService cpuExecutor =
            new ThreadPoolExecutor(
                    4, 4,
                    0L, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(100),
                    namedThreadFactory("pipeline-cpu-"),
                    new ThreadPoolExecutor.AbortPolicy());

    CompletableFuture<Response> execute(Request request) {
        return CompletableFuture
                .supplyAsync(() -> load(request), ioExecutor)
                .thenApplyAsync(this::normalize, cpuExecutor)
                .thenComposeAsync(this::enrich, ioExecutor)
                .thenApplyAsync(this::toResponse, cpuExecutor);
    }

    private Data load(Request request) {
        // Blocking I/O with its own timeout and resource cleanup.
        return loadFromStore(request);
    }

    private Normalized normalize(Data data) {
        return normalizeData(data);
    }

    private CompletableFuture<Enriched> enrich(Normalized data) {
        return callRemoteAsync(data);
    }

    private Response toResponse(Enriched data) {
        return buildResponse(data);
    }

    @Override
    public void close() {
        // Stop admission and wait for in-flight chains before this point.
        shutdownAndAwait(ioExecutor, Duration.ofSeconds(30));
        shutdownAndAwait(cpuExecutor, Duration.ofSeconds(30));
    }
}
~~~

Các số worker và queue chỉ minh họa. Trong ứng dụng thật, cần tính tổng CPU budget, DB/HTTP connection capacity, payload size và số replica. close chỉ được gọi bởi owner sau khi service ngừng nhận request mới và các chain in-flight đã hoàn tất hoặc được xử lý theo deadline.

Nếu executor được inject từ application, component không nên implement close để đóng executor đó; application/container chịu trách nhiệm lifecycle.

## 14. Quan sát executor và CompletableFuture chain

Cần đo cả executor lẫn chain. Một pool có queue thấp nhưng chain vẫn chậm có thể đang chờ dependency bên ngoài; một chain có nhiều stage async có thể tạo task scheduling overhead đáng kể.

| Nhóm | Metrics nên theo dõi | Mục đích |
| --- | --- | --- |
| Executor | Pool size, active count, queue depth, completed task count | Xác định worker bão hòa và backlog |
| Rejection | Rejected task count, cause, executor state | Phân biệt overload với shutdown |
| Queue | Queue wait time, oldest task age | Xác định task chờ lâu |
| Stage | Stage duration, stage failure, executor name | Tìm stage chậm hoặc lỗi |
| Chain | End-to-end latency, in-flight chain count | Theo dõi toàn bộ request |
| Resource | DB pending, HTTP in-flight, socket, RSS | Xác định downstream hoặc memory bottleneck |
| Cancellation | Cancel requested, operation stopped, cleanup completed | Phát hiện task còn chạy sau timeout |
| Context | Missing trace/security context, context cleanup | Đảm bảo observability và isolation |

### 14.1. Đặt tên thread

Thread factory nên đặt tên có thể nhận biết pool và workload, ví dụ pipeline-io- và pipeline-cpu-. Khi đọc thread dump hoặc JFR, tên thread giúp xác định stage đang chiếm worker.

Không chỉ dựa vào thread name để xác định task; thêm trace ID, stage name và executor metric ở application level.

### 14.2. Đo thời gian từng stage

Ghi thời gian bắt đầu/kết thúc của từng stage, bao gồm:
- Thời gian chờ executor queue.
- Thời gian thực thi action.
- Thời gian chờ semaphore/connection.
- Thời gian I/O.
- Thời gian CPU transform.

Nếu chỉ đo tổng chain, khó xác định pool nào cần điều chỉnh. Tách queue wait khỏi execution time để biết cần tăng capacity, giảm tải hoặc tối ưu dependency.

## 15. Kiểm thử lifecycle và failure mode

Các test quan trọng:
- Stage async chạy đúng executor đã chỉ định.
- Non-async continuation không được giả định chạy trên một thread cố định.
- Queue đầy dẫn đến rejection được quan sát và chuyển thành lỗi phù hợp.
- Executor shutdown trước khi stage tiếp theo submit được phát hiện.
- Chain đang chạy hoàn tất trước khi owner shutdown executor.
- Component dùng executor inject không shutdown executor dùng chung.
- Exception ở từng stage đi đến handler đúng.
- Cancellation không làm release permit trước khi operation dừng.
- Timeout không bị hiểu nhầm là underlying computation đã kết thúc.
- Context/MDC được khôi phục khi stage chạy trên worker dùng chung.
- Blocking stage không chiếm common pool hoặc CPU executor ngoài dự kiến.

Test quá tải nên dùng latch/barrier để kiểm soát worker và queue thay vì phụ thuộc timing ngẫu nhiên. Test shutdown nên tạo một stage pending có kiểm soát, bắt đầu shutdown và xác nhận continuation được xử lý theo policy.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng async method không executor cho mọi stage | Công việc không kiểm soát được default facility | Chỉ định executor cho workload cần isolation |
| Chạy blocking I/O trên common pool | Starvation ảnh hưởng task khác | Dùng I/O executor hoặc virtual thread có admission limit |
| Cho CPU transform chạy trên I/O pool | Worker I/O bị chiếm bởi tính toán | Tách CPU executor |
| Tạo pool cho mỗi request/chain | Thread và queue tăng theo tải | Executor theo component lifecycle |
| Đóng executor sau khi method trả future | Continuation sau đó bị reject | Chờ chain in-flight trước shutdown |
| Component đóng executor được inject | Làm hỏng component khác | Xác định owner duy nhất |
| Dùng DiscardPolicy | Async stage có thể không bao giờ chạy/hoàn tất | Dùng rejection có tín hiệu và xử lý lỗi |
| Dùng CallerRuns trên event loop | Blocking task chiếm event loop | Rejection rõ ràng hoặc admission control |
| Gọi join/get bên trong stage | Giữ worker và có thể starvation | Dùng thenCompose/async composition |
| Nghĩ cancel(true) luôn interrupt task | Operation nền vẫn chạy và giữ resource | Cancellation token và timeout ở API thật |
| Nghĩ orTimeout dừng I/O | Request future timeout nhưng I/O tiếp tục | Đặt timeout/cancel cho client và cleanup |
| Dùng ThreadLocal mà không propagation/restore | Mất trace/security context hoặc rò rỉ context | Capture, install và restore trong finally |

## 17. Quy trình thiết kế và vận hành

1. **Liệt kê stage:** xác định từng bước CPU, blocking I/O, DB, HTTP hoặc thao tác nhẹ.
2. **Chọn execution policy:** non-async cho callback ngắn; async có executor cho công việc cần isolation.
3. **Xác định owner:** component nào tạo executor và component nào chỉ mượn?
4. **Đặt ngân sách:** worker, queue, CPU, memory/task và downstream concurrency.
5. **Chọn rejection:** bảo đảm task bị từ chối không biến mất im lặng hoặc làm caller nhạy latency bị block.
6. **Quản lý resource:** đóng connection/stream trong stage sử dụng; không giữ qua stage nếu không cần.
7. **Thiết kế lỗi:** xử lý exceptional completion, rejection, timeout và cancellation riêng biệt.
8. **Thiết kế shutdown:** ngừng admission, chờ chain in-flight, rồi mới đóng executor owner.
9. **Truyền context:** xác định trace/security/MDC qua ranh giới executor.
10. **Đo lường:** queue wait, stage duration, rejection, in-flight chain và resource utilization.
11. **Kiểm thử:** overload, shutdown race, cancellation, timeout, dependency chậm và context cleanup.
12. **Hiệu chỉnh:** benchmark theo SLO và giữ headroom cho burst/failure.

## 18. Nguyên tắc thực hành

- CompletableFuture biểu diễn completion dependency; nó không sở hữu executor.
- Non-async continuation có thể chạy trên thread hoàn tất stage trước hoặc thread gọi đăng ký khi source đã hoàn tất.
- Async stage không chỉ định executor dùng default async facility; không dựa vào common pool cho blocking I/O.
- Truyền executor rõ ràng cho stage CPU-bound, blocking I/O và dependency cần isolation.
- Tạo executor ở component/application lifecycle, không tạo một pool cho mỗi request.
- Chỉ owner shutdown executor; component dùng executor được inject chỉ mượn nó.
- Dùng worker và queue hữu hạn; rejection phải được quan sát và chuyển thành kết quả rõ.
- Tránh rejection policy âm thầm bỏ task vì stage có thể không bao giờ hoàn tất.
- Dùng thenCompose thay vì tạo future lồng nhau hoặc blocking join/get trong worker.
- Đóng resource trong stage sử dụng và xác định ownership nếu resource phải đi qua nhiều stage.
- Cancellation và timeout của future không bảo đảm underlying operation đã dừng.
- Chờ các chain có thể submit continuation hoàn tất trước khi shutdown executor.
- Capture/restore context qua executor boundary và đo từng stage cùng queue wait.
- Kiểm thử overload, rejection, cancellation, shutdown race và dependency chậm.

Một chuỗi CompletableFuture ổn định cần có executor phù hợp cho từng loại công việc và một owner duy nhất quản lý lifecycle của mỗi executor. Chỉ định executor rõ ràng giúp cô lập CPU và I/O; bounded queue và rejection policy bảo vệ tài nguyên khi quá tải; chờ chain in-flight trước shutdown ngăn continuation bị từ chối; còn timeout, cancellation và cleanup phải gắn với operation thực tế. Khi những quy tắc này được thiết kế cùng nhau, bất đồng bộ giúp tăng khả năng xử lý đồng thời mà không làm mất quyền kiểm soát thread, memory và dependency.
