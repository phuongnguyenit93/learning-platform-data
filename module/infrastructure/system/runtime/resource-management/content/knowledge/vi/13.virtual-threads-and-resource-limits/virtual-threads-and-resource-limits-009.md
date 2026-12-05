# Tránh chuyển object pool theo thread sang số lượng thread rất lớn

Trong ứng dụng dùng platform thread pool, một mẫu tối ưu quen thuộc là giữ một object trong ThreadLocal để mỗi worker tái sử dụng object đó giữa nhiều task. Ví dụ, mỗi worker có một StringBuilder, buffer hoặc parser riêng. Vì số worker thường được giới hạn, số object được giữ lại cũng tương đối dễ dự đoán.

Virtual thread thay đổi giả định này. Ứng dụng có thể tạo một virtual thread cho mỗi task hoặc mỗi request; số virtual thread đồng thời có thể lớn hơn nhiều lần số platform thread. Nếu mỗi virtual thread giữ một object lớn trong ThreadLocal, số object được tạo và giữ lại có thể tăng theo số virtual thread đang sống. Mẫu pooling vốn tiết kiệm allocation trong pool nhỏ có thể trở thành nguồn tiêu thụ heap và retention.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, cần phân biệt chi phí của object Java với giới hạn của tài nguyên khan hiếm như database connection, socket và direct memory. Virtual thread giúp tổ chức nhiều tác vụ blocking thuận tiện hơn, nhưng không làm CPU, heap, file descriptor hoặc connection pool tăng theo. Bài này trình bày cách đánh giá và thay thế object pool theo thread khi chuyển sang virtual thread.

## 1. Vì sao ThreadLocal pooling từng hữu ích với platform thread?

Trong mô hình platform thread pool truyền thống, executor thường giữ một số worker ổn định. Một worker xử lý task này rồi quay lại queue để nhận task khác. Vì worker được tái sử dụng, object gắn với worker có thể được dùng lại qua nhiều lần thực thi.

Ví dụ, mỗi worker có một StringBuilder:

~~~java
private static final ThreadLocal<StringBuilder> BUILDERS =
        ThreadLocal.withInitial(() -> new StringBuilder(256));

String render(String value) {
    StringBuilder builder = BUILDERS.get();
    builder.setLength(0);
    builder.append("value=").append(value);
    return builder.toString();
}
~~~

Với pool có 16 platform worker, số StringBuilder được tạo theo mẫu này thường xấp xỉ số worker đã truy cập ThreadLocal, thay vì số request đã xử lý. Nếu builder có capacity vừa phải và được reset đúng cách, cách làm này có thể giảm allocation lặp lại.

Mẫu này có những giả định ngầm:

- Số worker bị giới hạn và tương đối ổn định.
- Worker sống lâu và xử lý nhiều task.
- Object có thể tái sử dụng an toàn giữa các task tuần tự trên cùng worker.
- Có thể reset đầy đủ trạng thái sau mỗi lần dùng.
- Dung lượng object giữ lại không tăng không giới hạn.

Các giả định này thường đúng với platform thread pool được cấu hình cẩn thận. Chúng không còn đúng theo cùng cách khi mỗi task có một virtual thread riêng.

## 2. Virtual thread thay đổi đơn vị tái sử dụng

Virtual thread là thread do JVM quản lý, được lập lịch trên một nhóm platform thread gọi là carrier thread. Một virtual thread có thể bị suspend khi blocking operation được hỗ trợ nhường carrier, sau đó tiếp tục trên carrier khác. Vì vậy, không nên gắn trạng thái cần thiết cho một task với giả định rằng nó sẽ luôn chạy trên cùng một carrier.

Một cách tạo virtual thread phổ biến là dùng executor tạo một virtual thread cho mỗi task:

~~~java
try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> handleRequest(request));
}
~~~

Executor này không phải pool tái sử dụng virtual thread. Mỗi task được thực thi trên một virtual thread mới; khi task hoàn tất, virtual thread kết thúc. Đây là khác biệt quan trọng với fixed platform thread pool, nơi worker tồn tại để nhận nhiều task liên tiếp.

Virtual thread có chi phí thấp hơn platform thread trong nhiều workload blocking, nên ứng dụng có thể có rất nhiều virtual thread đang sống cùng lúc. Nhưng mỗi virtual thread vẫn có trạng thái, stack, context và có thể có ThreadLocal value. Nếu mỗi thread tạo một object riêng, số object có thể tỷ lệ với số task đang hoạt động.

## 3. Vì sao object pool theo ThreadLocal có thể phình lớn?

Giả sử ứng dụng có 200 platform worker. Mỗi worker giữ một buffer 256 KiB trong ThreadLocal. Tổng bộ nhớ buffer giữ lại xấp xỉ:

~~~text
200 x 256 KiB = 50 MiB
~~~

Con số này có thể chấp nhận được nếu buffer được dùng lại liên tục và có giới hạn capacity.

Nếu chuyển nguyên mẫu đó sang virtual thread và có 20.000 virtual thread đồng thời, số buffer lý thuyết có thể là:

~~~text
20.000 x 256 KiB = 5.000 MiB
                 ~= 4,88 GiB
~~~

Đây là phép tính minh họa giả định mọi virtual thread đều truy cập ThreadLocal và mỗi buffer đều đạt 256 KiB. Nó cho thấy chi phí có thể tăng theo concurrency thay vì theo số worker platform thread.

Kể cả object chỉ được tạo khi ThreadLocal lần đầu được truy cập, mỗi virtual thread có truy cập đó vẫn có thể giữ một instance riêng. Nếu task bị block chờ network trong thời gian dài, virtual thread và ThreadLocal value của nó vẫn còn sống trong lúc chờ. Việc carrier được giải phóng để chạy virtual thread khác không làm ThreadLocal value của virtual thread đang chờ biến mất.

Điểm cần theo dõi không chỉ là số thread. Hãy tính:

~~~text
retained memory from thread-local values
  ~= concurrent virtual threads using the value
     x average retained size per value
~~~

Kích thước thực tế còn gồm object header, ThreadLocalMap, tham chiếu, buffer backing array và các object được giữ gián tiếp. Một ThreadLocal value có thể giữ cả một graph object lớn.

## 4. ThreadLocal không bị cấm với virtual thread

Không cần kết luận rằng ThreadLocal không dùng được với virtual thread. Virtual thread hỗ trợ ThreadLocal, và dữ liệu theo task có thể hữu ích khi cần giữ context trong một call stack blocking.

Vấn đề nằm ở loại giá trị và số lượng thread:

- Một request ID hoặc context nhỏ có thể phù hợp nếu vòng đời rõ ràng.
- Một StringBuilder nhỏ, chỉ dùng trong task ngắn, có thể không đáng lo nhưng cần đo.
- Một byte array lớn, parser, codec hoặc buffer có capacity lớn có thể làm heap tăng mạnh khi mỗi virtual thread giữ một bản.
- Một connection, socket hoặc resource handle không nên được giữ trong ThreadLocal như thể virtual thread là worker cố định để tái sử dụng.

ThreadLocal value gắn với vòng đời thread. Khi virtual thread kết thúc và không còn tham chiếu giữ thread, trạng thái liên quan có thể được thu hồi theo quá trình GC. Nhưng trong lúc virtual thread còn sống hoặc đang chờ, value vẫn có thể được giữ. Với hàng chục nghìn tác vụ đồng thời, thời gian giữ đó đủ dài để tạo áp lực bộ nhớ.

ThreadLocal phù hợp cho context nhỏ theo phạm vi thực thi; nó không tự trở thành một pool toàn cục có giới hạn.

## 5. Phân biệt object pool và resource pool

Hai loại pool thường bị đánh đồng nhưng mục đích khác nhau:

| Loại pool | Đối tượng quản lý | Lý do tồn tại | Cách giới hạn |
|---|---|---|---|
| Object pool | Object Java có thể tạo mới như builder, parser, DTO | Muốn giảm chi phí tạo/GC nếu đã đo thấy đáng kể | Giới hạn số object idle, kích thước và borrower |
| Resource pool | Tài nguyên khan hiếm hoặc đắt để tạo như DB connection | Bảo vệ giới hạn của hệ thống bên ngoài hoặc native resource | Giới hạn tổng resource, thời gian chờ và timeout |

Với object nhỏ và rẻ, allocation mới thường là lựa chọn đơn giản. JVM có thể cấp phát object ngắn hạn hiệu quả và GC được tối ưu cho vòng đời này.

Với database connection, việc tạo kết nối có thể cần TCP handshake, TLS, authentication và tài nguyên ở database. Pool connection có mục tiêu giới hạn tổng kết nối và tái sử dụng chúng. Virtual thread không làm database chấp nhận nhiều connection hơn, nên connection pool vẫn cần thiết.

Một nguyên tắc hữu ích: **không giữ object chỉ vì nó được tạo từ một ThreadLocal; chỉ pool resource khi có giới hạn tài nguyên hoặc phép đo chứng minh việc tái sử dụng đem lại lợi ích.**

## 6. Bắt đầu bằng allocation cục bộ

Khi bỏ ThreadLocal object pool, thử tạo object trong phạm vi task trước. Ví dụ:

~~~java
String render(String value) {
    StringBuilder builder = new StringBuilder(256);
    builder.append("value=").append(value);
    return builder.toString();
}
~~~

Object có vòng đời gắn với một lần gọi. Khi phương thức hoàn tất và không còn tham chiếu, GC có thể thu hồi object. Với object nhỏ, đường cấp phát thường rẻ và có thể được JIT tối ưu.

Không nên tự động giữ object trong pool chỉ vì profiler hiển thị nhiều allocation. Hãy xem bytes allocated per operation, allocation rate, GC CPU, pause và latency. Một lượng lớn object nhỏ nhưng sống rất ngắn có thể ít tốn kém hơn một pool giữ object lớn suốt thời gian request chờ I/O.

Nếu object thực sự đắt để khởi tạo, hãy benchmark các lựa chọn:

- Tạo mới trong mỗi task.
- Tạo một instance trong phạm vi một operation rồi tái sử dụng bên trong operation.
- Dùng pool có giới hạn và hợp đồng lease rõ ràng.
- Dùng cache bất biến hoặc cấu trúc dữ liệu chia sẻ nếu dữ liệu có thể dùng chung an toàn.

## 7. Tái sử dụng trong phạm vi task thay vì phạm vi thread

Một lựa chọn thường an toàn hơn là tạo object một lần trong task và dùng lại cho nhiều bước của task đó. Khi task hoàn tất, object không còn bị giữ bởi thread-local cache.

Ví dụ:

~~~java
Result process(Input input) {
    StringBuilder builder = new StringBuilder(512);
    Parser parser = new Parser();

    Header header = parser.readHeader(input);
    builder.append(header.name());

    Payload payload = parser.readPayload(input);
    builder.append(payload.summary());

    return new Result(builder.toString(), payload);
}
~~~

Đây là ví dụ minh họa; Parser và kiểu dữ liệu do ứng dụng định nghĩa. Nếu parser có state mutable, chỉ một task dùng instance đó. Không cần đồng bộ giữa các virtual thread và không có pool giữ parser sau khi task hoàn tất.

Nếu task xử lý nhiều record, có thể tái sử dụng builder hoặc buffer trong vòng lặp của chính task. Khi đó số object được giữ phụ thuộc số task đang hoạt động và kích thước task; vẫn cần kiểm soát concurrency và payload size.

## 8. Cẩn thận với buffer có capacity tăng theo dữ liệu lớn

Một lỗi phổ biến của object pool là reset nội dung nhưng không giảm capacity. Ví dụ StringBuilder.setLength(0) xóa nội dung logic, nhưng backing array có thể giữ capacity đã tăng sau một request lớn.

Nếu builder được giữ trong ThreadLocal, một request bất thường có thể làm worker giữ buffer lớn lâu dài. Với virtual thread, nếu nhiều request lớn chạy đồng thời, số buffer lớn có thể cùng tồn tại.

Nếu tái sử dụng buffer, cần có ngưỡng giữ lại:

~~~java
private static final int MAX_RETAINED_CAPACITY = 32 * 1024;

static String render(String value) {
    StringBuilder builder = new StringBuilder(256);
    builder.append("value=").append(value);

    String result = builder.toString();

    if (builder.capacity() > MAX_RETAINED_CAPACITY) {
        // Không đưa builder lớn vào cache tái sử dụng.
    }

    return result;
}
~~~

Ví dụ trên chỉ minh họa chính sách capacity; vì builder là biến cục bộ nên không cần cleanup hay trả về pool. Nếu dùng một pool thực sự, object vượt ngưỡng nên được loại bỏ thay vì giữ lại. Ngưỡng cần dựa trên phân phối payload và memory budget.

Với byte array hoặc ByteBuffer, hãy xem cả kích thước backing storage, direct memory và cách release. Một object wrapper nhỏ có thể giữ vùng nhớ lớn bên dưới.

## 9. Khi nào một object pool dùng chung vẫn hợp lý?

Nếu profiling cho thấy object có chi phí khởi tạo cao, dùng pool dùng chung có giới hạn có thể hợp lý. Nhưng thiết kế phải tính đến nhiều virtual thread cùng yêu cầu resource.

Một pool dùng chung cần định nghĩa:

- Tổng số object tối đa được giữ.
- Số borrower đồng thời tối đa.
- Hành vi khi pool rỗng: chờ có timeout, từ chối hoặc tạo mới có giới hạn.
- Hành vi khi trả object mà pool đã đầy.
- Reset state và xóa dữ liệu nhạy cảm.
- Xử lý exception, cancellation và shutdown.
- Metric số object idle, borrowed, created, discarded và thời gian chờ.

Không nên dùng một queue không giới hạn để giữ object trả về. Một pool có capacity idle giới hạn vẫn có thể có số borrower không giới hạn nếu code tạo object mới khi pool rỗng. Hai giới hạn này phải được thiết kế riêng.

Pool dùng chung cũng có thể tạo contention. Nếu mỗi task chỉ dùng object trong vài microsecond nhưng phải tranh lock để acquire/release, chi phí điều phối có thể lớn hơn allocation mới. Benchmark phải có concurrency tương tự production.

## 10. Giới hạn concurrency của resource thay vì giới hạn số virtual thread

Virtual thread có thể làm code blocking dễ viết hơn, nhưng resource phía sau vẫn hữu hạn. Ví dụ, database chỉ cho phép 80 connection đồng thời. Nếu 10.000 virtual thread cùng gọi database, chúng có thể tạo một lượng lớn waiter quanh connection pool.

Connection pool vẫn nên giới hạn số connection. Ngoài ra, cần kiểm soát số request/task được phép đi vào giai đoạn dùng database và đặt timeout chờ connection. Không tăng max pool chỉ vì số virtual thread tăng.

Một semaphore có thể giới hạn số operation đồng thời tới resource:

~~~java
private final Semaphore databasePermits = new Semaphore(80);

Result loadData(Key key) throws InterruptedException {
    if (!databasePermits.tryAcquire(200, TimeUnit.MILLISECONDS)) {
        throw new ServiceOverloadedException(
                "Database concurrency limit reached");
    }

    try {
        return queryDatabase(key);
    } finally {
        databasePermits.release();
    }
}
~~~

Ví dụ dùng giới hạn 80 operation và thời gian chờ 200 ms để minh họa. Giá trị thực tế phải dựa trên connection pool, database capacity, request deadline và SLO. Trong ứng dụng thực, nếu dùng DataSource connection pool thì cần thống nhất semaphore với giới hạn connection để tránh hai cơ chế lệch nhau.

Semaphore đặt bên trong task chỉ giới hạn số task đã lấy permit; nếu hàng nghìn virtual thread được tạo trước rồi chờ permit, chúng vẫn tiêu thụ bộ nhớ. Với tải lớn, hãy giới hạn admission trước khi tạo virtual thread hoặc dùng cơ chế tiếp nhận có bounded queue/deadline ở tầng server. Semaphore là giới hạn concurrency, không tự động là giới hạn tổng số request đang chờ.

## 11. Admission control trước khi tạo virtual thread

Executors.newVirtualThreadPerTaskExecutor() tạo một virtual thread cho mỗi task được submit và không dùng một queue bounded như ThreadPoolExecutor với ArrayBlockingQueue. Nếu producer không bị giới hạn, ứng dụng có thể tạo quá nhiều virtual thread đang chờ tài nguyên hoặc chờ dependency.

Một mẫu đơn giản là lấy permit tại tầng tiếp nhận trước khi submit task:

~~~java
final class RequestDispatcher implements AutoCloseable {
    private final Semaphore admitted = new Semaphore(500);
    private final ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor();

    boolean dispatch(Request request) {
        if (!admitted.tryAcquire()) {
            return false; // Caller trả trạng thái quá tải phù hợp.
        }

        try {
            executor.execute(() -> {
                try {
                    handle(request);
                } finally {
                    admitted.release();
                }
            });
            return true;
        } catch (RejectedExecutionException rejected) {
            admitted.release();
            throw rejected;
        }
    }

    @Override
    public void close() {
        executor.close();
    }
}
~~~

Ví dụ giả định Request, handle và cách phản hồi quá tải do ứng dụng định nghĩa; giới hạn 500 chỉ là con số minh họa. Ví dụ dùng API virtual thread và ExecutorService.close() có từ JDK 21. Executor được quản lý theo vòng đời dispatcher. Nếu dùng JDK cũ hơn không có close(), hãy gọi shutdown và awaitTermination theo chính sách shutdown của ứng dụng.

Điểm quan trọng là permit được lấy trước khi tạo task và được trả trong finally. Nếu executor từ chối execute, permit cũng phải được trả. Khi request bị từ chối ở bước admission, caller cần phản hồi nhanh hoặc áp dụng backpressure có deadline; không tạo một virtual thread mới chỉ để chờ được admission.

Ở hệ thống HTTP, có thể áp dụng admission control ở server, gateway hoặc application layer. Cần tính tổng concurrency qua mọi replica, không chỉ một process.

## 12. CPU-bound vẫn cần giới hạn song song

Virtual thread phù hợp với nhiều task blocking, nhưng không tạo thêm CPU core. Nếu mỗi virtual thread chạy phép tính CPU-bound dài, hàng nghìn virtual thread có thể tranh số CPU khả dụng, làm tăng runnable queue, context switching và latency.

Nên giới hạn đoạn CPU-bound bằng executor có parallelism hữu hạn hoặc semaphore. Ví dụ:

~~~java
private final Semaphore cpuPermits =
        new Semaphore(Runtime.getRuntime().availableProcessors());

Result calculate(Input input) throws InterruptedException {
    cpuPermits.acquire();
    try {
        return expensiveCalculation(input);
    } finally {
        cpuPermits.release();
    }
}
~~~

Ví dụ dùng số CPU JVM nhìn thấy làm điểm khởi đầu. Trong container, cần xác minh JVM nhận biết đúng CPU quota; benchmark để chọn mức phù hợp và có thể chừa capacity cho GC hoặc tác vụ nền.

Nếu nhiều loại CPU task cùng dùng semaphore, hãy phân bổ ngân sách rõ ràng. Một giới hạn riêng cho mỗi component có thể cộng lại vượt số CPU của tiến trình.

## 13. Context và ThreadLocal trong virtual thread

ThreadLocal vẫn có thể lưu context theo virtual thread, ví dụ request ID hoặc thông tin tracing. Vì virtual thread gắn với một task, context không bị trộn với task khác qua việc tái sử dụng worker như trong platform thread pool. Tuy nhiên, value vẫn có thể chiếm bộ nhớ trong suốt thời gian virtual thread sống.

Cần chú ý:

- Chỉ lưu dữ liệu nhỏ, bất biến hoặc có vòng đời rõ.
- Không giữ request/response payload lớn trong ThreadLocal nếu không cần.
- Không lưu connection, file handle hoặc buffer lớn như cache per-thread.
- Xóa giá trị khi scope kết thúc nếu thread có thể sống lâu hoặc code dùng chung với platform worker.
- Tránh sao chép context lớn qua InheritableThreadLocal.
- Không dùng ThreadLocal để giả định virtual thread tiếp tục chạy trên cùng carrier.

InheritableThreadLocal có thể truyền giá trị từ thread cha sang thread con theo quy tắc kế thừa. Nếu value là object mutable, việc chia sẻ tham chiếu có thể gây tương tác ngoài ý muốn; nếu value lớn, nhiều thread con có thể giữ cùng object graph lâu hơn dự kiến. Hãy chọn cơ chế context propagation có chủ đích và kiểm tra hành vi của framework.

Với context cần giới hạn phạm vi và không cần mutable state, có thể cân nhắc ScopedValue trên các JDK hỗ trợ API đó. Dù dùng cơ chế nào, không biến context propagation thành nơi giữ resource có vòng đời dài.

## 14. Không dùng virtual thread như worker được tái sử dụng

Một sai lầm khi chuyển đổi là cố tạo pool virtual thread để giữ mỗi thread sống lâu và tái sử dụng giống platform worker. Mô hình virtual thread được thiết kế quanh việc tạo thread cho từng task và kết thúc khi task hoàn tất.

Không cần pool virtual thread để tiết kiệm chi phí tạo thread. Hãy quản lý:

- Số task được admission.
- Số operation đồng thời tới mỗi dependency.
- CPU parallelism cho đoạn CPU-bound.
- Kích thước queue và thời gian chờ.
- Heap, direct memory và buffer budget.
- Timeout, cancellation và shutdown.

Nếu cần pool một resource, pool chính resource đó. Nếu cần giới hạn công việc, dùng admission control, semaphore hoặc executor phù hợp. Không cố giữ virtual thread sống chỉ để giữ một object trong ThreadLocal.

## 15. Theo dõi dấu hiệu pooling theo thread gây áp lực

Sau khi chuyển sang virtual thread, hãy theo dõi các tín hiệu sau:

| Tín hiệu | Điều cần kiểm tra |
|---|---|
| Heap live set tăng theo số virtual thread đồng thời | ThreadLocal value hoặc context giữ object lớn |
| Allocation rate tăng mạnh khi traffic tăng | Mỗi task tạo buffer/parser riêng; đánh giá kích thước và vòng đời |
| Heap ổn định nhưng direct memory tăng | DirectByteBuffer hoặc native resource được giữ lại |
| GC overhead tăng khi số request đồng thời tăng | Object graph theo task quá lớn hoặc retention kéo dài |
| Connection pool pending tăng | Virtual thread đang chờ resource hữu hạn |
| CPU runnable tăng và latency xấu đi | CPU-bound task chưa được giới hạn |
| ThreadLocalMap/value chiếm đáng kể heap dump | Cache theo thread đã nhân theo số virtual thread |
| Pool wait hoặc lock contention tăng | Pool dùng chung đang trở thành điểm nghẽn |

JFR, heap dump, allocation profiling và metric của connection pool có thể giúp xác định nguồn. Trong heap dump, xem số lượng object theo lớp, dominator tree và đường tham chiếu từ ThreadLocalMap tới value. So sánh khi tải thấp và khi concurrency cao để thấy object count tăng theo số virtual thread hay theo lượng dữ liệu nghiệp vụ.

Không suy luận memory leak chỉ từ việc heap used tăng trong burst. Hãy so sánh post-GC occupancy và live set sau khi tải hạ, đồng thời xem task còn sống và ThreadLocal value còn được giữ hay không.

## 16. Benchmark trước và sau khi bỏ pool

Không nên bỏ hoặc giữ object pool chỉ dựa trên nguyên tắc chung. Hãy đo với workload đại diện:

1. Chạy baseline với ThreadLocal pool hiện tại.
2. Chạy phương án tạo object cục bộ trong mỗi task.
3. Nếu object thật sự đắt, chạy phương án shared bounded pool.
4. Dùng cùng payload, concurrency, JDK, collector và CPU/memory quota.
5. Đo throughput, p50/p95/p99 latency, allocation rate, GC CPU/pause và live set.
6. Đo pool acquire wait, contention, số object idle/borrowed và direct memory nếu có.
7. Chạy steady-state, spike, soak và recovery.
8. Kiểm tra số object giữ lại sau khi concurrency giảm.

Với microbenchmark, dùng JMH và profiler allocation; với dịch vụ, cần thêm end-to-end load test. Một phương án có bytes/op thấp hơn chưa chắc tốt hơn nếu nó làm tăng lock wait hoặc giữ heap lâu hơn.

Cũng cần thử workload có nhiều virtual thread đang parked chờ I/O. Đây là lúc ThreadLocal value có thể được giữ lâu dù carrier thread đã được dùng cho công việc khác.

## 17. Quy trình chuyển đổi từ ThreadLocal pool

Một quy trình thực tế:

1. **Lập danh sách ThreadLocal:** tìm các ThreadLocal, InheritableThreadLocal và thư viện có cache theo thread.
2. **Phân loại value:** context nhỏ, object tạm, buffer lớn, parser, connection hoặc native resource.
3. **Đo baseline:** số virtual/platform thread, allocation, heap live set, direct memory, GC và latency.
4. **Loại bỏ cache không cần thiết:** thử allocation cục bộ cho object nhỏ và ngắn hạn.
5. **Chuyển reuse về task scope:** tái sử dụng trong một task thay vì giữ theo thread.
6. **Giữ resource pool có lý do:** connection/direct resource có giới hạn vẫn dùng pool hoặc semaphore có capacity rõ.
7. **Đặt admission control:** giới hạn số task trước khi tạo virtual thread nếu workload có thể tạo lượng chờ lớn.
8. **Đặt timeout:** cho phép chờ resource trong thời gian hữu hạn và hủy task hết deadline.
9. **Đo lại:** so sánh allocation, live set, pool wait, CPU và latency dưới cùng workload.
10. **Kiểm thử cleanup:** xác minh exception, cancellation và shutdown đều trả permit/resource đúng một lần.

Không thay đổi tất cả ThreadLocal cùng lúc nếu nhiều thành phần phụ thuộc vào chúng. Thay từng nhóm, quan sát metric và giữ khả năng rollback để biết thay đổi nào tác động đến memory hoặc latency.

## 18. Checklist review

- [ ] Đã xác định ThreadLocal nào đang giữ object pool theo worker.
- [ ] Đã tính số value có thể được tạo theo số virtual thread đồng thời.
- [ ] Không giả định virtual thread được tái sử dụng như platform worker.
- [ ] Không dùng ThreadLocal làm cache per-thread cho buffer lớn mà chưa đo.
- [ ] Object nhỏ, ngắn hạn được thử cấp phát cục bộ trước khi pooling.
- [ ] Buffer có capacity lớn được loại bỏ hoặc giới hạn khi trả về pool.
- [ ] Object pool dùng chung có giới hạn idle và borrower rõ ràng.
- [ ] Resource pool cho database/socket/direct resource vẫn giới hạn theo capacity thực.
- [ ] Admission control được áp dụng trước khi tạo quá nhiều virtual thread.
- [ ] Semaphore/permit luôn được trả trong finally và khi executor từ chối task.
- [ ] CPU-bound work có giới hạn parallelism riêng.
- [ ] ThreadLocal context nhỏ, có scope và cleanup phù hợp.
- [ ] Có metric heap live set, allocation, GC, pool wait và dependency pending.
- [ ] Đã benchmark steady-state, spike, soak và recovery.

Khi chuyển sang virtual thread, hãy chuyển tư duy tái sử dụng từ "mỗi worker giữ một object" sang "task cần object nào, trong bao lâu và resource nào thực sự khan hiếm". Object nhỏ thường có thể được tạo trong task rồi để GC thu hồi; resource đắt hoặc hữu hạn vẫn cần pool và giới hạn concurrency. Giữ hai quyết định này tách biệt giúp tận dụng virtual thread mà không nhân bộ nhớ theo số lượng thread.

