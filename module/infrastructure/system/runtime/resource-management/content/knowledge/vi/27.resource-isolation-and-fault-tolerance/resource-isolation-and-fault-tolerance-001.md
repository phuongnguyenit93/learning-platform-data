# Bulkhead theo downstream và loại công việc

## Mục tiêu

Một service thường gọi nhiều dependency và xử lý nhiều loại công việc cùng lúc. Nếu tất cả request dùng chung thread pool, queue, connection pool hoặc giới hạn concurrency, một dependency chậm có thể chiếm hết worker và làm những dependency khỏe mạnh cũng ngừng phục vụ. Một batch job lớn có thể chiếm worker của request tương tác. Một downstream bị lỗi có thể kéo theo sự cố dây chuyền trên toàn service.

Bulkhead chia capacity thành các vùng độc lập để sự cố hoặc tải cao ở một vùng không chiếm hết tài nguyên của vùng khác. Cần thiết kế theo cả dependency và loại công việc, đồng thời đặt giới hạn cho từng vùng và cho toàn process.

Sau bài học, người học có thể:

- Giải thích nguyên tắc bulkhead và phạm vi cô lập của nó.
- Chọn semaphore bulkhead hoặc thread-pool bulkhead.
- Tách tài nguyên theo downstream và workload class.
- Thiết kế bounded queue, queue wait limit và rejection policy.
- Quản lý permit qua timeout, cancellation, exception và async completion.
- Tính capacity theo downstream quota, replica count và fan-out.
- Phân biệt bulkhead với rate limiter, timeout và circuit breaker.
- Giữ fairness giữa tenant và loại công việc.
- Tránh tạo quá nhiều pool gây phân mảnh tài nguyên.
- Theo dõi saturation, queueing, rejection và downstream latency.

Các ví dụ dùng Java concurrency API và pseudocode. Hãy kiểm tra contract của HTTP client, JDBC driver, executor và framework đang dùng; thời điểm một Future hoàn tất không phải lúc nào cũng đồng nghĩa transport đã nhả toàn bộ tài nguyên.

## 1. Sự cố dây chuyền khi dùng chung tài nguyên

Giả sử một API gọi ba dependency:

- Database để đọc trạng thái.
- Search service để tìm dữ liệu.
- Payment provider để xác nhận thanh toán.

Nếu cả ba dùng chung một thread pool 40 worker, search service chậm có thể khiến 40 worker đều chờ search. Request thanh toán và truy vấn database không còn worker để chạy, dù hai dependency đó vẫn khỏe.

Tương tự, nếu batch export và request tương tác cùng một queue, một đợt export lớn có thể lấp queue và làm request tương tác bị từ chối hoặc chờ quá lâu.

Bulkhead giới hạn vùng ảnh hưởng: worker và queue của search có cap riêng; payment có cap riêng; batch có capacity riêng. Khi search bão hòa, phần capacity còn lại vẫn có thể phục vụ công việc khác.

## 2. Nguyên tắc bulkhead

Bulkhead lấy ý tưởng từ các khoang kín trên tàu: một khoang bị ngập không làm toàn bộ tàu mất khả năng nổi. Trong service, mỗi khoang là một phần capacity được giới hạn và quản lý riêng.

~~~text
                    Incoming requests
                           |
                    Global admission
                           |
          +----------------+----------------+
          |                |                |
          v                v                v
    Payment pool      Search pool       Database pool
    cap + queue       cap + queue       cap + queue
          |                |                |
          v                v                v
    Payment API       Search API        Database
~~~

Bulkhead không làm dependency nhanh hơn. Nó giới hạn số operation được phép chiếm tài nguyên và ngăn một vùng sử dụng hết capacity của vùng khác.

## 3. Bulkhead cô lập điều gì?

Tùy implementation, bulkhead có thể giới hạn:

- Số operation đang chạy tới một dependency.
- Số worker dành cho một loại blocking I/O.
- Số task được phép chờ trong queue.
- Số connection hoặc stream đang mở.
- Số job của một workload class.
- Số byte hoặc payload đang được giữ.

Một bulkhead chỉ cô lập những tài nguyên mà nó quản lý. Thread pool riêng không tự giới hạn số connection nếu client tạo connection ngoài pool. Semaphore riêng không tự giới hạn queue nếu caller vẫn xếp công việc vào một queue khác.

## 4. Những gì bulkhead không tự cô lập

Các pool riêng vẫn chia sẻ process và host:

- CPU cores.
- Heap và garbage collector.
- Direct/native memory.
- File descriptor và socket budget.
- Network bandwidth.
- Container memory và CPU quota.
- Garbage collection pauses và safepoints.

Nếu search pool tạo nhiều object hoặc dùng CPU quá mức, nó vẫn có thể ảnh hưởng payment pool dù thread pool đã tách. Cần thêm global resource budget, request work limit và container limit.

Bulkhead là một lớp bảo vệ trong hệ thống giới hạn tải, không phải sandbox hoàn chỉnh.

## 5. Chọn ranh giới cô lập

Ranh giới tốt thường gắn với một dependency hoặc một nhóm công việc có đặc tính tài nguyên khác nhau.

| Ranh giới | Ví dụ | Mục tiêu |
| --- | --- | --- |
| Theo downstream | Payment, search, database | Dependency chậm không chiếm worker của dependency khác |
| Theo workload | Interactive, batch, background | Batch không làm request tương tác đói worker |
| Theo resource | CPU-bound, blocking I/O | Loại công việc có hành vi khác nhau không tranh cùng worker |
| Theo priority | Critical, normal, best-effort | Bảo vệ công việc quan trọng |
| Theo tenant class | Shared, premium, internal | Giảm noisy neighbor |

Không tạo một pool riêng cho từng URL hoặc từng user nếu các workload có cùng đặc tính. Quá nhiều pool làm capacity bị chia nhỏ và khó vận hành.

## 6. Semaphore bulkhead

Semaphore giới hạn số operation có thể đồng thời đi qua một boundary. Nó phù hợp khi:

- Client đã bất đồng bộ và không cần thread pool riêng.
- Cần giới hạn concurrent calls tới downstream.
- Muốn bảo vệ connection pool hoặc quota của dependency.
- Muốn từ chối sớm khi đã đủ tải.

Ví dụ:

~~~java
Semaphore searchPermits = new Semaphore(24);

SearchResult search(Query query) throws Exception {
    if (!searchPermits.tryAcquire()) {
        throw new BulkheadFullException("Search capacity is full");
    }
    try {
        return searchClient.search(query);
    } finally {
        searchPermits.release();
    }
}
~~~

Permit được lấy trước khi gọi dependency và trả trong finally sau khi operation kết thúc. Nếu lời gọi block, thread gọi sẽ bị block; semaphore không tạo worker riêng.

## 7. Chờ permit có giới hạn

Có thể cho phép chờ ngắn thay vì từ chối ngay:

~~~java
boolean acquired =
    searchPermits.tryAcquire(50, TimeUnit.MILLISECONDS);

if (!acquired) {
    throw new BulkheadFullException("Search bulkhead timed out");
}

try {
    return searchClient.search(query);
} finally {
    searchPermits.release();
}
~~~

Thời gian chờ permit phải nằm trong deadline tổng của request. Không cấp 50 ms cho mỗi tầng nếu request chỉ còn 20 ms.

Nếu request hết deadline trong khi chờ permit, ngừng chờ và không bắt đầu công việc downstream.

## 8. Semaphore fairness

Semaphore có thể được tạo với chế độ fair:

~~~java
Semaphore permits = new Semaphore(24, true);
~~~

Fair semaphore ưu tiên thread chờ lâu hơn theo thứ tự hàng đợi của semaphore. Điều này có thể giảm starvation nhưng thêm chi phí điều phối và không bảo đảm fairness giữa tenant hoặc request class.

Lưu ý: lời gọi tryAcquire() không chờ của Java Semaphore không tuân theo fairness setting; các lời gọi acquire hoặc tryAcquire có timeout mới tham gia hàng đợi công bằng. Nếu cần fairness nghiêm ngặt, không giả định mọi đường admission đều được bảo đảm FIFO.

Fairness ở mức semaphore khác với fairness ở mức scheduler. Nếu cần bảo đảm tenant A không chiếm hết permit, phải có quota hoặc scheduler theo tenant.

Chọn fair hoặc non-fair bằng benchmark và yêu cầu latency. Không mặc định fair semaphore là giải pháp đầy đủ cho noisy neighbor.

## 9. Trả permit đúng thời điểm trong async operation

Với client bất đồng bộ, không giữ thread để chờ response. Permit phải được trả khi operation thực sự hoàn tất:

~~~java
CompletableFuture<Response> sendAsync(Request request) {
    if (!permits.tryAcquire()) {
        CompletableFuture<Response> rejected = new CompletableFuture<>();
        rejected.completeExceptionally(
            new BulkheadFullException("Dependency is saturated")
        );
        return rejected;
    }

    try {
        CompletableFuture<Response> upstream =
            client.sendAsync(request);

        return upstream.whenComplete((response, failure) ->
            permits.release()
        );
    } catch (RuntimeException | Error failure) {
        permits.release();
        throw failure;
    }
}
~~~

Ví dụ giả định Future của client chỉ hoàn tất khi transport đã kết thúc operation và nhả resource mà permit đang bảo vệ. Nếu Future hoàn tất ngay khi caller cancel nhưng socket/request vẫn đang chạy, không được dùng callback đó để trả permit sớm; hãy gắn permit vào callback/lifecycle báo transport thực sự kết thúc.

Nếu client ném exception đồng bộ trước khi trả Future, catch phải trả permit. Nếu Future đã được tạo, callback completion chịu trách nhiệm trả permit. Mỗi permit chỉ được release đúng một lần.

## 10. Timeout của caller không tự giải phóng bulkhead

Một request có thể timeout trong khi downstream operation vẫn tiếp tục. Nếu permit được release khi caller ngừng chờ, service có thể khởi chạy thêm operation mới trong khi operation cũ vẫn chiếm connection hoặc downstream capacity.

Phân biệt:

- Caller timeout: caller không còn chờ kết quả.
- Cancellation requested: ứng dụng đã yêu cầu hủy operation.
- Operation terminated: operation thực sự dừng và nhả resource.

Permit đại diện cho tài nguyên đang bị chiếm nên thường phải được giữ tới operation terminated. Nếu transport hỗ trợ cancellation và xác nhận operation dừng, có thể release tại lifecycle callback đó.

## 11. Thread-pool bulkhead

Thread-pool bulkhead dùng executor riêng cho một dependency hoặc workload. Nó cô lập:

- Số worker được phép chạy.
- Queue công việc đang chờ.
- Rejection khi worker và queue đều đầy.
- Thread context và lifecycle của nhóm công việc.

Ví dụ:

~~~java
ThreadPoolExecutor searchExecutor = new ThreadPoolExecutor(
    12,
    12,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(48),
    namedThreadFactory("search-bulkhead-"),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Pool có tối đa 12 worker và queue tối đa 48 task. Khi cả worker và queue đều bận, AbortPolicy ném RejectedExecutionException để caller xử lý admission failure.

Không dùng queue vô hạn cho bulkhead. Queue vô hạn chỉ trì hoãn việc từ chối và có thể giữ nhiều request context, payload hoặc buffer trong heap.

## 12. Vì sao không dùng Executors.newFixedThreadPool mặc định?

Executors.newFixedThreadPool() dùng số thread cố định nhưng queue mặc định không giới hạn. Nếu tốc độ submit cao hơn tốc độ xử lý, queue có thể tăng liên tục.

Thread count ổn định không có nghĩa memory ổn định. Task trong queue có thể giữ:

- Request body.
- Closure và object graph.
- Trace context.
- Buffer.
- Future và callback.
- Tenant/request metadata.

Dùng ThreadPoolExecutor với queue bounded để có giới hạn rõ ràng và rejection policy có thể quan sát.

## 13. Cách ThreadPoolExecutor sử dụng core, queue và max

Với ThreadPoolExecutor:

1. Nếu số worker nhỏ hơn corePoolSize, executor tạo worker mới.
2. Khi đã đạt corePoolSize, executor thử enqueue task.
3. Nếu queue đầy, executor tạo thêm worker tới maximumPoolSize.
4. Nếu không thể tạo worker và queue đã đầy, task bị reject.

Với corePoolSize bằng maximumPoolSize, executor chạy số worker cố định và sau khi queue đầy sẽ reject task mới.

Nếu queue lớn, executor có thể tiếp tục xếp task thay vì tạo worker tới max; điều này ảnh hưởng latency. Chọn core, max và queue capacity như một bộ tham số, không điều chỉnh riêng lẻ.

## 14. Queue bounded và queue wait budget

Queue hấp thụ burst ngắn nhưng cũng làm tăng latency. Nếu task chờ lâu hơn deadline của request, việc chạy task sau đó chỉ lãng phí tài nguyên.

Đặt:

- Maximum queue size.
- Maximum queue wait.
- Request deadline.
- Task expiry behavior.
- Rejection policy.

Khi worker lấy task khỏi queue, task nên kiểm tra deadline trước khi gọi downstream. Nếu deadline đã hết, bỏ qua công việc và hoàn tất future với timeout.

~~~java
searchExecutor.execute(() -> {
    if (deadline.isExpired()) {
        result.completeExceptionally(
            new TimeoutException("Expired while queued")
        );
        return;
    }
    runSearch(result);
});
~~~

Task hết hạn vẫn có thể nằm trong queue cho tới khi worker lấy nó ra, trừ khi executor có cơ chế remove/cancel phù hợp. Với queue wait quan trọng, cần hỗ trợ loại bỏ task đã hủy hoặc dùng scheduler/queue có expiration.

## 15. Chọn rejection policy

Rejection policy quyết định hành vi khi pool không còn capacity:

| Policy | Hành vi | Rủi ro |
| --- | --- | --- |
| AbortPolicy | Ném RejectedExecutionException | Caller phải xử lý rõ |
| CallerRunsPolicy | Thread submit tự chạy task | Có thể block request/event loop |
| DiscardPolicy | Bỏ task im lặng | Mất công việc khó phát hiện |
| DiscardOldestPolicy | Bỏ task đầu queue rồi thử submit | Có thể mất task cũ và phá fairness |

AbortPolicy thường dễ quan sát và xử lý nhất cho request path. CallerRunsPolicy đôi khi tạo backpressure tự nhiên, nhưng không dùng trên event-loop thread hoặc thread cần duy trì responsiveness.

Không bỏ task im lặng với công việc nghiệp vụ quan trọng. Nếu task best-effort được phép drop, ghi metric và định nghĩa rõ semantics.

## 16. Cô lập theo downstream

Mỗi dependency có latency, quota và failure mode riêng. Có thể tạo bulkhead riêng:

| Dependency | Bulkhead | Giới hạn bổ sung |
| --- | --- | --- |
| Payment API | Semaphore hoặc executor riêng | Request rate, timeout, circuit breaker |
| Search service | Executor riêng cho blocking client | Queue cap, query cost, response size |
| Database | Connection pool và concurrency cap | Query timeout, transaction duration |
| Object storage | Async semaphore | Upload/download bytes, in-flight transfer |
| Identity provider | Small dedicated pool | Timeout, cache, retry budget |

Không nhất thiết mỗi dependency phải có cả semaphore và thread pool. Chọn đúng primitive theo execution model.

## 17. Cô lập theo loại công việc

Các workload có mục tiêu và hành vi khác nhau:

- Interactive: latency thấp, deadline ngắn.
- Batch: throughput cao, thời gian chạy dài.
- Background: có thể trì hoãn hoặc drop theo policy.
- Maintenance: cleanup, compaction, refresh và housekeeping.
- Critical: công việc thiết yếu cần capacity dự phòng.

~~~text
Incoming work
     |
     +---- Interactive pool ----> short request path
     |
     +---- Batch pool ----------> bulk processing
     |
     +---- Background pool -----> best-effort jobs
     |
     +---- Maintenance pool ----> cleanup / refresh
~~~

Tách workload giúp batch không chiếm worker tương tác. Nhưng tổng worker, queue và resource cap của tất cả pool phải nằm trong ngân sách process.

## 18. Reserved capacity và fairness

Nếu tất cả workload chia sẻ một pool, batch có thể lấp queue trước khi interactive request đến. Có thể dành capacity riêng cho interactive hoặc critical workload.

Ví dụ minh họa trên một service:

| Workload | Worker cap | Queue cap |
| --- | ---: | ---: |
| Interactive | 16 | 32 |
| Batch | 4 | 8 |
| Background | 2 | 4 |
| Maintenance | 1 | 2 |

Đây chỉ là ví dụ. Các pool có thể không chạy đủ worker mọi lúc; tổng số worker tối đa và stack memory vẫn cần tính vào ngân sách.

Reserved capacity bảo vệ công việc quan trọng nhưng có thể để worker idle trong khi workload khác bị từ chối. Work-conserving sharing phức tạp hơn và cần scheduler có policy rõ.

## 19. Tránh quá nhiều pool

Một pool cho mỗi endpoint hoặc mỗi tenant có thể tạo:

- Nhiều thread idle.
- Nhiều queue nhỏ, khó tận dụng capacity.
- Tổng thread count vượt budget.
- Thread stack memory tăng.
- Khó quan sát và điều chỉnh.
- Capacity bị phân mảnh, một pool bão hòa trong khi pool khác idle.

Nhóm workload theo đặc tính tài nguyên, deadline và failure domain. Tạo pool mới khi có lý do đo được: downstream độc lập, blocking behavior khác biệt hoặc yêu cầu fairness rõ.

## 20. Sizing bulkhead theo downstream capacity

Giới hạn concurrency phải tôn trọng capacity downstream và số caller cùng sử dụng dependency.

Nếu downstream hỗ trợ tối đa 80 operation đồng thời và có 4 replica service, chia đều có thể đặt khoảng 20 permit mỗi replica. Nếu rolling deployment cho phép 5 replica cùng hoạt động trong thời gian overlap, phải tính theo 5 replica hoặc dùng coordinator.

Nếu mỗi request tạo 3 downstream call song song, 20 request permit có thể tạo tới 60 operation downstream. Tính fan-out vào capacity.

Ví dụ nếu downstream budget là 80 concurrent calls, có tối đa 4 replica và mỗi request có thể tạo 3 call đồng thời, cap đầu vào đơn giản theo replica chỉ khoảng 6 request đồng thời. Nếu semaphore đặt trực tiếp quanh từng downstream call, có thể đặt khoảng 20 call permit mỗi replica. Hai con số bảo vệ hai loại operation khác nhau; không dùng request permit thay cho downstream-call permit khi fan-out lớn.

Một giới hạn an toàn:

\[
C_{\text{replica}} \leq
\frac{C_{\text{downstream budget}}}
{N_{\text{replicas max}} \times F}
\]

Trong đó F là số downstream operation đồng thời tối đa do một request tạo ra. Công thức là upper-bound đơn giản; cần trừ phần capacity dành cho caller khác và headroom.

## 21. Sizing theo Little's Law

Little's Law:

\[
L = \lambda \times W
\]

Nếu downstream xử lý 50 call/giây với latency trung bình 200 ms:

\[
L = 50 \times 0.2 = 10
\]

Nhu cầu concurrency trung bình khoảng 10 operation. Capacity phải có headroom cho burst và latency tail, nhưng không nên tăng cap tùy ý vì downstream có thể bão hòa khi concurrency quá cao.

Đo p95/p99 latency, error rate và saturation khi tăng concurrency. Chọn cap tại vùng throughput còn tăng mà latency chưa tăng mất kiểm soát.

## 22. CPU-bound và blocking I/O cần bulkhead khác nhau

CPU-bound task dùng CPU liên tục. Tạo quá nhiều worker không làm tăng số core; nó có thể tăng context switching và contention.

Blocking I/O task thường chờ network hoặc disk. Có thể cần nhiều worker hơn số core, nhưng số worker vẫn phải giới hạn theo connection, memory và downstream capacity.

| Workload | Cách cô lập thường dùng |
| --- | --- |
| CPU-bound transformation | Pool gần số core khả dụng, queue bounded |
| Blocking HTTP/JDBC | Dedicated bounded executor và connection cap |
| Async HTTP client | Semaphore theo dependency và in-flight cap |
| Large batch | Small batch pool, bounded queue, batch-size limit |
| Background cleanup | Low-priority executor với cap nhỏ |

Không dùng một thread pool chung cho CPU-bound và blocking I/O nếu một nhóm có thể chiếm hết worker của nhóm kia.

## 23. Event loop phải được bảo vệ

Framework reactive hoặc Netty thường dùng event loop để xử lý nhiều connection. Blocking call trên event loop có thể làm nhiều connection cùng chậm.

Không gọi JDBC, blocking HTTP hoặc file I/O trực tiếp trên event loop. Chuyển blocking operation sang dedicated executor có queue bounded và concurrency cap.

Không dùng CallerRunsPolicy cho executor được submit từ event loop nếu task có thể block; khi queue đầy, event loop sẽ tự chạy task và mất khả năng xử lý I/O khác.

Khi async client đã non-blocking, semaphore bulkhead thường phù hợp hơn tạo thêm thread pool chỉ để chờ Future.

## 24. Virtual threads không thay thế bulkhead

Virtual threads giảm chi phí tạo và chờ thread so với platform thread trong nhiều workload blocking. Tuy nhiên, chúng không làm downstream có thêm capacity.

Vẫn cần giới hạn:

- Concurrent database connections.
- HTTP requests in-flight.
- File descriptor.
- Memory cho request và response.
- Downstream quota.
- Queue hoặc số task được admission.

Không tạo hàng triệu virtual threads để chờ một dependency có capacity 50 connection. Giới hạn admission trước khi tạo công việc hoặc trước khi chiếm resource downstream.

## 25. Bulkhead kết hợp timeout và deadline

Timeout cần bao gồm thời gian chờ admission và thời gian thực thi:

~~~text
Request deadline
      |
      +-- wait for bulkhead permit
      |
      +-- wait in executor queue
      |
      +-- call downstream
      |
      +-- consume response
      |
      +-- cleanup and release
~~~

Trước mỗi bước, tính remaining deadline. Nếu hết hạn trong queue, bỏ task trước khi gọi dependency. Nếu timeout trong lúc operation đang chạy, request caller có thể kết thúc nhưng permit chỉ được trả khi operation nhả resource.

## 26. Bulkhead kết hợp circuit breaker

Bulkhead và circuit breaker giải quyết hai vấn đề khác nhau:

| Cơ chế | Vai trò |
| --- | --- |
| Bulkhead | Giới hạn số operation và resource bị chiếm |
| Circuit breaker | Tạm ngừng gọi dependency khi failure/slow-call vượt ngưỡng |
| Timeout | Giới hạn thời gian chờ một operation |
| Rate limiter | Giới hạn tốc độ admission |
| Retry budget | Giới hạn công việc phát sinh do retry |

Khi dependency lỗi, circuit breaker ngăn request mới gọi vào dependency. Bulkhead vẫn bảo vệ capacity nếu breaker đóng hoặc trong lúc phát hiện lỗi.

Không dùng circuit breaker thay semaphore. Breaker có thể chưa mở khi nhiều request đồng thời bắt đầu chờ một dependency chậm.

## 27. Retry phải dùng cùng bulkhead budget

Retry tạo thêm operation và có thể chiếm permit nhiều lần. Cần xác định:

- Mỗi attempt lấy một permit mới hay giữ một logical-operation permit?
- Permit được trả giữa các attempt hay giữ suốt backoff?
- Retry có quota riêng không?
- Retry có thể làm queue của dependency bị lấp không?

Thông thường, không giữ connection permit trong lúc backoff nếu operation đã kết thúc và resource được trả. Nhưng cần giữ logical request budget để retry không vượt concurrency hoặc retry budget tổng.

Retry phải có exponential backoff, jitter, deadline và giới hạn số attempt. Không retry rejection do bulkhead đầy ngay lập tức; việc đó chỉ tạo thêm load.

## 28. Fallback cũng cần bulkhead riêng

Fallback có thể là cache, replica khác hoặc degraded response. Nếu fallback cùng dùng executor hoặc downstream đang bão hòa, nó không tạo đường thoát.

Ví dụ:

- Search service chậm, trả cached result từ local cache.
- Payment provider lỗi, đưa giao dịch vào durable workflow thay vì gọi lặp.
- Report batch bị từ chối, chuyển sang asynchronous job queue có quota riêng.

Fallback phải có:

- Capacity riêng hoặc resource cost nhỏ.
- Timeout riêng nằm trong deadline tổng.
- Giới hạn concurrency.
- Semantics nhất quán và có thể chấp nhận dữ liệu stale nếu dùng cache.

Không để mọi request lỗi đồng loạt chạy fallback tốn CPU và làm service quá tải lần thứ hai.

## 29. Cô lập connection pool và executor cùng nhau

Executor giới hạn worker nhưng không nhất thiết giới hạn connection. Nếu 40 worker cùng gọi một HTTP client có pool 10 connection, 30 worker có thể chờ connection và chiếm thread.

Ngược lại, connection pool 10 không giới hạn số task được tạo để chờ connection.

Đặt cap nhất quán:

- Executor concurrency không vượt quá mức có ý nghĩa so với connection capacity.
- Connection acquisition timeout nằm trong deadline.
- Queue bounded trước executor.
- Downstream in-flight cap tính cả các caller khác.

Với async HTTP client, số connection/stream có thể khác nhau theo HTTP/1.1 và HTTP/2. Một HTTP/2 connection có nhiều stream; giới hạn phải dựa trên concurrent stream và downstream quota chứ không chỉ số socket.

## 30. Resource budget tổng của các bulkhead

Nếu có nhiều pool, cộng capacity tối đa:

\[
T_{\text{max}} =
\sum_i T_i
\]

Tổng thread tối đa phải nằm trong thread budget. Tương tự, tổng queue retained bytes, buffer, connection và in-flight operation phải nằm trong resource budget.

Ví dụ:

| Pool | Max workers | Queue cap |
| --- | ---: | ---: |
| Payment | 8 | 16 |
| Search | 12 | 24 |
| Database blocking | 10 | 20 |
| Batch | 4 | 8 |
| Background | 2 | 4 |
| Tổng | 36 | 72 |

Đây chưa phải tổng memory. Còn thread stack, task object graph, request payload, client buffers và connection state. Tính thêm headroom cho scheduler, framework và shutdown.

## 31. Shutdown và lifecycle của bulkhead

Executor là resource có lifecycle. Khi service shutdown:

1. Ngừng admission công việc mới.
2. Đóng hoặc drain queue theo policy.
3. Chờ operation đang chạy trong một thời hạn.
4. Hủy task còn lại nếu contract cho phép.
5. Đảm bảo resource do task sở hữu được cleanup.
6. Đóng client/connection pool sau khi operation đã dừng.

Không shutdown executor trước khi component còn phụ thuộc vào nó hoàn tất cleanup. Không giữ queue vô thời hạn khi shutdown; chọn drain, cancel hoặc persist theo semantics của workload.

## 32. Observability cho từng bulkhead

Theo dõi riêng từng vùng:

| Metric | Ý nghĩa |
| --- | --- |
| bulkhead_active | Số operation đang chạy |
| bulkhead_permits_available | Permit còn lại |
| bulkhead_queue_depth | Task đang chờ |
| bulkhead_queue_wait_seconds | Thời gian chờ queue |
| bulkhead_rejected_total | Số task bị từ chối |
| bulkhead_execution_seconds | Thời gian thực thi |
| bulkhead_timeouts_total | Số timeout |
| bulkhead_cancelled_total | Số operation bị cancel |
| downstream_in_flight | Call đang chạy tới dependency |
| downstream_latency_seconds | Latency dependency |
| downstream_errors_total | Lỗi từ dependency |

Dùng label có cardinality thấp như dependency name, workload class và outcome. Không đưa request ID hoặc raw tenant ID vào label.

## 33. Dashboard và alert

Dashboard nên thể hiện:

- Active workers so với maximum.
- Queue depth so với queue cap.
- Queue wait p50/p95/p99.
- Rejection và timeout rate.
- Downstream latency/error rate.
- Connection pool active/idle/pending.
- CPU, heap, direct memory và thread count.
- So sánh saturation giữa các bulkhead.

Alert cần phân biệt:

- Bulkhead đầy nhưng downstream latency bình thường: có thể cap quá thấp hoặc traffic tăng.
- Bulkhead đầy và downstream latency tăng: dependency có thể đang bão hòa.
- Queue tăng nhưng worker không tăng: kiểm tra core/max/queue behavior.
- Một pool đầy trong khi pool khác idle: có thể là isolation đúng hoặc capacity bị phân mảnh.
- Rejection tăng sau rollout: kiểm tra cấu hình pool, replica count và surge.

## 34. Runbook khi một downstream bão hòa

1. Xác định bulkhead nào đang chạm cap.
2. So sánh active, queue depth và queue wait.
3. Kiểm tra latency và error rate của dependency.
4. Kiểm tra connection acquisition wait và downstream quota.
5. Dừng retry không cần thiết và kiểm tra circuit breaker.
6. Giảm fan-out, batch size hoặc admission rate.
7. Giữ queue bounded và deadline.
8. Dùng fallback chỉ khi fallback có capacity riêng.
9. Kiểm tra các dependency khác vẫn được phục vụ.
10. Chỉ tăng cap sau khi xác nhận downstream có headroom.

Không tăng thread count khi bottleneck nằm ở downstream connection hoặc quota. Điều đó có thể làm số thread chờ tăng mà throughput không cải thiện.

## 35. Runbook khi một workload chiếm worker

1. Xem active worker và queue theo workload class.
2. Xác định batch/background có dùng chung executor với interactive không.
3. Kiểm tra task duration và queue wait.
4. Xác nhận queue bounded và rejection được xử lý.
5. Tạm dừng hoặc giảm admission của workload best-effort.
6. Bảo vệ reserved capacity cho critical/interactive.
7. Kiểm tra tổng thread count và CPU utilization.
8. Đánh giá lại pool sizing bằng load test.

Không chỉ tăng queue capacity để giảm rejection. Queue lớn có thể khiến request hết deadline trước khi chạy và tăng heap retention.

## 36. Kiểm thử bulkhead

Kiểm thử nên bao gồm:

- Dependency A bị block không làm dependency B mất worker.
- Batch queue đầy không làm interactive queue bị lấp.
- Semaphore không cho vượt concurrency cap.
- Permit được release khi success và exception.
- Async permit không được release khi caller timeout nhưng transport còn chạy.
- Executor reject không làm rò resource đã acquire.
- Task hết deadline trong queue không gọi downstream.
- Cancellation cleanup đúng ownership.
- Downstream connection cap và executor cap phối hợp.
- Rolling deployment không nhân tổng quota quá mức.
- Shutdown drain/cancel theo policy.
- Circuit breaker và bulkhead phối hợp khi dependency chậm.

Dùng latch/barrier để mô phỏng dependency bị block. Đo active count, queue depth và rejection để chứng minh một bulkhead bão hòa không ảnh hưởng pool khác.

## 37. Ví dụ thiết kế end-to-end

Một API tổng hợp dữ liệu có interactive request gọi search và database, đồng thời service chạy batch export:

~~~text
                        API
                         |
                  Request admission
                         |
            +------------+------------+
            |                         |
       Interactive                Batch export
       bounded pool               bounded pool
            |                         |
       +----+----+                    |
       |         |                    v
       v         v              Object storage
    Search     Database          bulkhead
    semaphore  connection cap
       |         |
       v         v
   Search API  Database
~~~

Thiết kế:

- Interactive và batch có executor/queue riêng.
- Search có semaphore theo quota của search service.
- Database có connection pool và query timeout.
- Mỗi request giữ deadline end-to-end.
- Fan-out được giới hạn.
- Batch có queue bounded và admission theo tenant.
- Fallback cache có giới hạn riêng.
- Metrics được gắn nhãn theo dependency và workload class.

Khi search chậm, search semaphore/queue chạm cap và request mới bị từ chối hoặc degrade. Database và batch vẫn có capacity riêng. Global CPU/memory budget vẫn giám sát toàn process.

## 38. Checklist bulkhead theo downstream và loại công việc

- [ ] Đã xác định failure domain và tài nguyên cần cô lập.
- [ ] Đã chọn semaphore hay thread-pool bulkhead theo execution model.
- [ ] Mỗi downstream quan trọng có concurrency cap phù hợp.
- [ ] Blocking dependency dùng executor riêng khi cần isolation.
- [ ] Queue có giới hạn số task và retained bytes.
- [ ] Queue wait nằm trong deadline tổng.
- [ ] Rejection được xử lý và quan sát, không drop im lặng.
- [ ] Permit chỉ release khi operation thực sự nhả resource.
- [ ] Timeout/cancellation không release permit quá sớm.
- [ ] Interactive, batch, background và maintenance được phân vùng hợp lý.
- [ ] Có fairness hoặc reserved capacity cho workload quan trọng.
- [ ] Tổng worker, queue, connection và memory không vượt global budget.
- [ ] Pool sizing tính downstream quota, replica surge và fan-out.
- [ ] CPU-bound và blocking I/O không tranh cùng pool không kiểm soát.
- [ ] Event loop không chạy blocking work hoặc CallerRuns task.
- [ ] Virtual threads vẫn có downstream concurrency cap.
- [ ] Bulkhead phối hợp với timeout, circuit breaker và retry budget.
- [ ] Fallback có capacity riêng và giới hạn riêng.
- [ ] Executor và client có shutdown lifecycle rõ ràng.
- [ ] Dashboard và runbook phân biệt saturation, queueing và dependency failure.
- [ ] Có concurrency test chứng minh các bulkhead độc lập.

Bulkhead theo downstream và loại công việc chia capacity thành những vùng có giới hạn để một dependency chậm hoặc một workload lớn không chiếm hết worker và queue của service. Semaphore phù hợp để giới hạn operation đồng thời, nhất là với client bất đồng bộ; thread-pool bulkhead phù hợp để cô lập blocking work và bounded queue. Queue, permit, timeout và cancellation phải có lifecycle rõ ràng: permit chỉ trả khi operation thực sự nhả resource. Sizing cần tính downstream quota, replica surge, fan-out và global thread/memory budget. Kết hợp bulkhead với deadline, circuit breaker, retry budget và fallback riêng; đo active, queue, wait, rejection và dependency latency để phát hiện sự cố trước khi nó lan sang vùng khác.
