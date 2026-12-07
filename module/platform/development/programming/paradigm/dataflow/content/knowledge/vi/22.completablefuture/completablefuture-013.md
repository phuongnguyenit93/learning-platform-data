# Quản lý tài nguyên của đồ thị có nhiều nhánh

Một graph được ghép từ nhiều `CompletableFuture` có thể chạy nhiều nhánh đồng thời. Mỗi nhánh có thể sử dụng thread, connection, response body, buffer, file handle, timer hoặc một permit giới hạn concurrency. Khi số nhánh tăng, tổng mức tiêu thụ tài nguyên cũng tăng; khi một nhánh lỗi hoặc timeout, các nhánh còn lại có thể vẫn đang chạy và tiếp tục giữ tài nguyên.

Vì vậy, thiết kế graph không chỉ cần mô tả dữ liệu phụ thuộc vào nhau như thế nào. Nó còn phải mô tả **ai sở hữu tài nguyên, tài nguyên sống trong bao lâu, được chia sẻ giữa những nhánh nào và được giải phóng ở điểm nào**. Nếu đóng tài nguyên quá sớm, nhánh khác có thể đọc một response hoặc stream đã đóng. Nếu giải phóng quá muộn hoặc quên giải phóng, pool, queue và bộ nhớ sẽ cạn dần.

Bài thuộc chương **CompletableFuture** của module **DATAFLOW_PROGRAMMING**. Nội dung tập trung vào resource ownership và lifetime, executor lifecycle, connection pool, tài nguyên cục bộ của từng nhánh, fan-out và resource budget, bounded queue, cleanup khi nhiều nhánh hoàn tất hoặc lỗi, cancellation/timeout, semaphore và admission control. Ví dụ Java 17 giới hạn số đơn hàng đang xử lý, chạy hai nhánh độc lập và chỉ trả permit sau khi cả hai nhánh thực sự kết thúc.

## 1. Tài nguyên trong một completion graph

Tài nguyên là bất kỳ thứ gì có giới hạn, cần quản lý vòng đời hoặc phải được giải phóng sau khi dùng.

| Nhóm tài nguyên | Ví dụ | Rủi ro khi graph có nhiều nhánh |
| --- | --- | --- |
| Thread/executor | I/O pool, CPU pool, scheduler | Cạn worker, queue tăng, starvation |
| Connection | JDBC connection, HTTP connection | Pool exhausted, request phải chờ |
| Response/resource handle | HTTP response body, ResultSet, cursor | Rò rỉ socket hoặc đọc sau khi đóng |
| Memory/buffer | Batch, byte array, queue, aggregation state | Heap tăng, GC pressure, OOM |
| File/storage | File handle, temp file, spill file | File descriptor leak, disk đầy |
| Permit/quota | Semaphore, rate-limit token | Permit leak hoặc vượt concurrency limit |
| Timer/task | Scheduled timeout, retry task | Timer tồn tại lâu hơn operation |
| Transaction/state | DB transaction, lock, state handle | Lock bị giữ lâu, transaction timeout |

Một nhánh không chỉ giữ tài nguyên mà nó trực tiếp mở. Nó còn có thể giữ tài nguyên gián tiếp thông qua object, callback hoặc future chưa hoàn tất. Ví dụ một callback đóng trên response body có thể giữ cả response và connection cho tới khi callback chạy xong.

### 1.1. Future không tự quản lý tài nguyên

`CompletableFuture` quản lý trạng thái hoàn tất và quan hệ phụ thuộc. Nó không tự biết:
- Ai tạo connection pool.
- Khi nào response body cần đóng.
- Một stream có thể được nhiều nhánh đọc đồng thời không.
- Một timeout có nên hủy socket hay chỉ kết thúc future.
- Executor thuộc graph hay thuộc toàn ứng dụng.
- Một permit phải được trả khi future hoàn tất hay khi I/O thật sự dừng.

Các trách nhiệm đó phải được thiết kế trong component sở hữu tài nguyên hoặc trong một resource scope có vòng đời rõ ràng.

## 2. Resource ownership và lifetime scope

Trước khi tạo graph, hãy xác định scope của từng tài nguyên.

| Scope | Ví dụ | Ai thường sở hữu |
| --- | --- | --- |
| Application | HTTP client pool, database pool, shared scheduler | Application/container |
| Graph/job | Executor riêng của job, graph-level cache | Graph runtime hoặc job manager |
| Request/flow | Semaphore permit, request context, deadline | Request coordinator |
| Branch/stage | Response body, ResultSet, temporary buffer | Nhánh tạo và sử dụng |
| Operation | File handle, transaction, lock | Hàm thực hiện operation |

Nguyên tắc quan trọng là **component tạo tài nguyên hoặc được giao ownership phải xác định ai đóng nó**. Component chỉ mượn tài nguyên không nên tự ý đóng tài nguyên dùng chung.

Ví dụ:
- Application tạo HTTP client dùng connection pool chung. Mỗi nhánh mượn client để gửi request; nhánh không đóng client sau mỗi lần gọi.
- Một request tạo response body riêng. Nhánh đọc body phải đóng body khi đã materialize dữ liệu.
- Graph runtime tạo executor riêng. Runtime đóng executor khi graph dừng.
- Nếu executor được inject từ application, graph chỉ sử dụng và không được shutdown nó.

### 2.1. Ownership phải được thể hiện trong API

Một constructor nhận `Executor` thường có nghĩa component được cấp quyền submit task, không mặc nhiên có quyền shutdown executor. Tương tự, một method nhận shared client không mặc nhiên sở hữu client.

Có thể làm rõ ownership bằng:
- Tên factory như `createOwnedExecutor()` và `useSharedExecutor()`.
- Interface riêng cho owner và borrower.
- `AutoCloseable` cho scope thực sự sở hữu resource.
- Tài liệu constructor nói rõ ai gọi `close()`.
- Dependency injection container quản lý singleton và lifecycle.

Không dùng một boolean mơ hồ như `closeOnShutdown` nếu ownership có thể được mô hình hóa rõ hơn.

## 3. Lifetime của tài nguyên phải bao phủ mọi consumer

Trong graph nhiều nhánh, lifetime của resource phải dài ít nhất tới khi consumer cuối cùng hoàn tất việc sử dụng nó.

~~~mermaid
flowchart TD
    A["Acquire shared response"] --> B["Create immutable snapshot"]
    B --> C["Branch A"]
    B --> D["Branch B"]
    C --> E["All consumers finished"]
    D --> E
    E --> F["Release response"]
~~~

Có hai cách thường gặp:

1. **Tạo snapshot độc lập:** đọc resource trong một scope ngắn, chuyển dữ liệu cần thiết thành immutable value rồi đóng resource. Các nhánh dùng snapshot mà không phụ thuộc vào handle đã đóng.
2. **Giữ resource qua nhiều nhánh:** tạo một owner/coordinator biết chính xác tất cả consumer; chỉ đóng resource khi mọi consumer đã kết thúc, kể cả khi một nhánh lỗi.

Cách thứ nhất thường đơn giản và an toàn hơn nếu dữ liệu có thể materialize trong bộ nhớ. Cách thứ hai phù hợp với stream lớn hoặc resource không thể sao chép, nhưng cần quản lý reference/lifetime cẩn thận.

### 3.1. Lỗi đóng sớm

Ví dụ sai:

~~~java
InputStream stream = openResponse();
try (stream) {
    return CompletableFuture.supplyAsync(() -> parse(stream), ioExecutor);
}
~~~

Method đóng stream ngay khi trả future. Supplier có thể chỉ bắt đầu sau đó, lúc này stream đã đóng.

Một cách đúng là đặt resource scope bên trong supplier:

~~~java
CompletableFuture<Document> document =
    CompletableFuture.supplyAsync(() -> {
        try (InputStream stream = openResponse()) {
            return parseAndMaterialize(stream);
        } catch (IOException error) {
            throw new CompletionException(error);
        }
    }, ioExecutor);
~~~

Future chỉ hoàn tất sau khi supplier đã parse dữ liệu và đóng stream. Nhánh downstream nhận `Document` độc lập với stream.

### 3.2. Không trả handle đã đóng

Tránh đọc response trong try-with-resources rồi trả `InputStream`, `ResultSet`, `Stream<T>` hoặc cursor ra ngoài scope. Nếu cần trả dữ liệu bất đồng bộ, hãy:
- Materialize thành value object/batch.
- Trả một abstraction có ownership rõ ràng, ví dụ `AsyncCloseableResource`.
- Hoặc giữ resource mở tới khi consumer cuối cùng hoàn tất và đóng tại coordinator.

## 4. Fan-out làm tăng mức tiêu thụ tài nguyên

Một request có thể tạo nhiều nhánh độc lập. Nếu mỗi request tạo `b` nhánh và có `n` request đồng thời, số operation có thể lên tới:

\[
inFlightOperations \approx n \times b
\]

Nếu mỗi nhánh còn gọi thêm `k` operation song song, số tác vụ có thể tăng tiếp. Một graph có fan-out 4, 100 request đồng thời và mỗi nhánh mở 2 request phụ có thể tạo tới 800 operation đang chờ hoặc chạy.

Đây là lý do giới hạn concurrency ở từng nhánh riêng lẻ chưa chắc đủ. Cần có budget ở cấp request/graph và ở cấp dependency.

### 4.1. Resource budget

Một budget có thể quy định:

| Tài nguyên | Budget ví dụ | Phạm vi áp dụng |
| --- | --- | --- |
| Đơn hàng in-flight | 64 | Toàn pipeline |
| HTTP request đồng thời | 32 | Một downstream service |
| JDBC connection | Theo pool size | Toàn application |
| I/O task queue | 256 task | I/O executor |
| CPU worker | Gần số core | CPU executor |
| Buffer mỗi request | 1 MiB | Request scope |
| Retry | Tối đa 3 lần | Một logical operation |

Các con số cần dựa trên load test, latency và capacity của dependency. Không sao chép các giá trị ví dụ vào production mà không đo.

### 4.2. Fan-out và tail latency

Nếu một kết quả cần tất cả nhánh hoàn tất, thời gian hoàn tất bị chi phối bởi nhánh chậm nhất. Khi số nhánh tăng, xác suất có ít nhất một nhánh chậm cũng tăng. Vì vậy, fan-out làm tăng cả resource usage lẫn tail latency.

Cần xem xét:
- Có thực sự cần gọi mọi nhánh không?
- Có thể lọc hoặc cache trước khi fan-out không?
- Có thể gộp request theo batch không?
- Có thể đặt deadline chung cho các nhánh không?
- Một nhánh optional có thể dùng fallback không?
- Có cần giới hạn số request theo tenant hoặc key không?

## 5. Executor lifecycle và quyền sở hữu

Executor là tài nguyên sống lâu. Không nên tạo một thread pool mới cho mỗi record hoặc mỗi callback.

### 5.1. Executor dùng chung và executor do graph sở hữu

**Executor dùng chung của application**
- Được tạo khi application khởi động.
- Có thể được nhiều graph sử dụng.
- Graph không được shutdown executor khi hoàn tất.
- Application/container chịu trách nhiệm shutdown khi dừng.

**Executor riêng của graph**
- Được tạo trong graph runtime.
- Không chia sẻ ngoài graph nếu không có contract.
- Graph runtime đóng executor khi dừng.
- Cần drain hoặc cancel task đang chạy theo shutdown policy.

Không shutdown `ForkJoinPool.commonPool()` vì đó là tài nguyên dùng chung của process/runtime.

### 5.2. Shutdown theo thứ tự

Khi dừng graph:
1. Ngừng nhận request/input mới.
2. Ngừng tạo nhánh mới và retry mới.
3. Cho operation đang chạy hoàn tất trong một grace period.
4. Cancel operation còn lại nếu deadline shutdown hết.
5. Đóng resource scope, client và scheduler do graph sở hữu.
6. Shutdown executor do graph sở hữu.
7. Chờ termination và ghi nhận task không dừng được.

Không đóng HTTP/database client trước khi các operation đang dùng client đó đã dừng hoặc được cancel theo API của client.

### 5.3. Ví dụ shutdown executor

~~~java
static void shutdownExecutor(ExecutorService executor) {
    executor.shutdown();

    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();

            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException error) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

`shutdownNow()` chỉ yêu cầu dừng và thường gửi interrupt tới worker đang chạy. Nó không bảo đảm một JDBC driver, HTTP client hoặc code bỏ qua interrupt sẽ dừng ngay. Mỗi dependency vẫn cần timeout và cancellation mechanism riêng.

## 6. Bounded executor và admission control

Một fixed thread pool được tạo bằng `Executors.newFixedThreadPool()` dùng queue không giới hạn. Nếu producer submit nhanh hơn tốc độ xử lý, queue có thể tăng liên tục dù số worker cố định.

Với workload cần giới hạn, dùng `ThreadPoolExecutor` có queue hữu hạn:

~~~java
ExecutorService ioExecutor = new ThreadPoolExecutor(
    8,
    16,
    30,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(256),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Khi queue đầy, `AbortPolicy` từ chối task bằng `RejectedExecutionException`. Completion graph cần biến rejection thành failure quan sát được và để caller retry hoặc trả overload response theo policy.

### 6.1. Không dùng queue vô hạn để che overload

Queue lớn chỉ trì hoãn thời điểm quá tải. Nó không tăng throughput của dependency. Queue càng dài, thời gian chờ và số object giữ trong memory càng lớn.

Nên đo:
- Queue depth.
- Queue wait time.
- Active worker.
- Rejected task count.
- In-flight operation.
- Completion latency.

### 6.2. Bulkhead theo dependency

Nếu customer service chậm, nó không nên chiếm toàn bộ tài nguyên khiến inventory và payment không thể chạy. Có thể dùng executor hoặc semaphore riêng cho từng dependency.

Bulkhead giúp cô lập sự cố:
- Customer calls có quota riêng.
- Inventory calls có quota riêng.
- Payment calls có quota riêng.
- Mỗi pool có timeout, queue và metric riêng.

Tuy nhiên, tạo quá nhiều pool nhỏ làm tăng số thread và phức tạp vận hành. Chỉ tách khi cần isolation hoặc capacity policy khác nhau.

## 7. Quản lý connection pool và client dùng chung

HTTP client và database pool thường được thiết kế để dùng lâu dài và chia sẻ. Tạo client mới trong mỗi nhánh có thể tạo quá nhiều connection, TLS handshake và thread quản lý.

Khuyến nghị:
- Tạo client/pool ở application scope.
- Cấu hình max connections và per-route limits.
- Cấu hình connection timeout, response timeout và idle eviction.
- Giới hạn concurrent request theo capacity downstream.
- Đóng response body/statement/result set trong đúng branch scope.
- Chỉ đóng client khi owner của client dừng.

### 7.1. Connection lease và response body

Một response body có thể giữ connection đang được lease khỏi pool cho tới khi body được đọc hết hoặc đóng. Nếu chỉ đọc status rồi bỏ body, pool có thể cạn connection dù request đã trả response.

Nhánh nên đọc hoặc đóng response body trong cùng scope:

~~~java
Customer loadCustomer(String customerId) throws IOException {
    HttpResponse<InputStream> response = httpClient.send(
        buildRequest(customerId),
        HttpResponse.BodyHandlers.ofInputStream()
    );
    try (InputStream body = response.body()) {
        if (response.statusCode() != 200) {
            throw new IOException("Customer lookup failed");
        }
        return decodeCustomer(body);
    }
}
~~~

Ví dụ minh họa ownership của response. Implementation cụ thể phải bảo đảm body stream được đóng trong mọi đường đi, kể cả status lỗi hoặc decode ném exception.

### 7.2. Database transaction và connection

Không giữ transaction mở trong khi chờ nhiều service bên ngoài. Transaction dài có thể giữ connection, lock và snapshot lâu, gây contention.

Một pattern thường an toàn hơn:
1. Đọc dữ liệu cần thiết trong transaction ngắn.
2. Commit/close transaction.
3. Gọi các service độc lập.
4. Mở transaction mới để ghi kết quả nếu cần.
5. Dùng optimistic version, idempotency hoặc outbox để xử lý race giữa hai giai đoạn.

Không truyền `Connection`, `ResultSet` hoặc lazy ORM entity gắn với session đã đóng sang nhánh khác.

## 8. Resource scope của từng nhánh

Mỗi branch nên tự chịu trách nhiệm với resource chỉ phục vụ branch đó:
- Mở file/response/cursor.
- Đọc và chuyển dữ liệu thành value độc lập.
- Đóng resource trong finally hoặc try-with-resources.
- Hoàn tất future sau khi cleanup xong.

Nếu một resource phải được chia sẻ, hãy chia sẻ dữ liệu đã materialize hoặc tạo owner quản lý lifetime chung.

Một callback `thenApply` không phải resource scope tự động. Nếu callback mở file hoặc response, nó vẫn cần đóng tài nguyên dù callback thành công hay ném lỗi.

### 8.1. Cleanup trong completion callback

Có thể dùng `whenComplete` để giải phóng một resource gắn với future:

~~~java
CompletableFuture<Result> observed =
    operation.whenComplete((value, error) -> releasePermit());
~~~

Cleanup callback nên ngắn, không blocking và không ném exception. Nếu callback `whenComplete` ném lỗi, dependent stage có thể trở thành exceptional dù operation trước đó thành công. Với cleanup phức tạp, ghi nhận lỗi cleanup riêng và bảo toàn lỗi chính, chẳng hạn thêm cleanup exception dưới dạng suppressed exception.

### 8.2. Không đóng tài nguyên ở nhánh không sở hữu nó

Nếu hai nhánh cùng đọc một immutable snapshot, không nhánh nào nên đóng snapshot nếu nhánh kia vẫn dùng. Nếu hai nhánh dùng chung một resource handle, cần reference counting hoặc coordinator. Tránh để nhiều nhánh cùng gọi close trên một handle nếu contract không bảo đảm close idempotent/thread-safe.

## 9. allOf như completion barrier cho cleanup

Khi một graph có nhiều nhánh, `CompletableFuture.allOf()` có thể làm barrier để biết tất cả branch future đã hoàn tất. Điều này hữu ích khi một resource scope hoặc permit chỉ được giải phóng sau khi mọi branch đã kết thúc.

~~~java
CompletableFuture<Void> branchesFinished =
    CompletableFuture.allOf(customerFuture, inventoryFuture);

branchesFinished.whenComplete((ignored, error) -> releaseRequestResources());
~~~

`allOf` không trả kết quả các nhánh. Nó hoàn tất sau khi tất cả future đầu vào hoàn tất; nếu có nhánh exceptional, barrier cũng hoàn tất exceptional. Có thể dùng `whenComplete` để cleanup bất kể barrier thành công hay thất bại.

### 9.1. Barrier không tự hủy nhánh còn lại

Nếu customer branch thất bại, inventory branch không tự động bị cancel. `allOf` vẫn cần các future đầu vào kết thúc trước khi barrier hoàn tất. Điều này có lợi cho cleanup vì coordinator không đóng resource trong khi branch khác còn chạy, nhưng có nghĩa một branch bị treo có thể giữ permit và resource lâu.

Cần kết hợp:
- Deadline ở từng dependency.
- Timeout tổng của request.
- Cancellation tới operation thật.
- Giới hạn in-flight.
- Metric cho branch còn chạy sau khi request đã timeout.

### 9.2. Cleanup phải chạy cả khi graph thất bại

Không chỉ gắn cleanup vào `thenApply` của đường thành công. Dùng `whenComplete`, `handle` hoặc `try/finally` ở owner để cleanup khi:
- Tất cả nhánh thành công.
- Một hoặc nhiều nhánh lỗi.
- Caller hủy graph sau khi cancellation được truyền tới các operation liên quan.
- Deadline hết hạn.
- Executor từ chối task.

Cleanup một lần duy nhất bằng ownership rõ ràng; tránh hai nhánh cùng giải phóng một permit.

## 10. Failure, fail-fast và cleanup

Khi một nhánh lỗi, graph có thể:
- Fail-fast và yêu cầu các nhánh còn lại dừng.
- Chờ tất cả nhánh để thu thập lỗi và cleanup.
- Dùng fallback cho nhánh optional.
- Phát kết quả partial nếu contract cho phép.

Không có một policy phù hợp cho mọi graph. Ví dụ kiểm tra tồn kho có thể là bắt buộc; recommendation có thể optional.

### 10.1. Fail-fast không đồng nghĩa mọi operation đã dừng

Một dependent future có thể hoàn tất exceptional sớm, nhưng HTTP request hoặc JDBC call bên dưới vẫn đang chạy. Nếu caller thấy lỗi rồi đóng client hoặc trả permit ngay, operation còn lại có thể tiếp tục sử dụng resource đã bị đóng hoặc vượt concurrency budget.

Tách hai khái niệm:
- **Result completion:** caller đã có kết quả hoặc lỗi.
- **Resource quiescence:** mọi operation thực tế đã dừng và resource có thể giải phóng.

Hai thời điểm này có thể khác nhau. Coordinator cần theo dõi resource quiescence nếu muốn đóng pool hoặc trả permit an toàn.

### 10.2. Thu thập nhiều lỗi

Khi cần chẩn đoán tất cả branch failures, có thể chuyển từng branch thành một kết quả chứa success/error rồi chờ allOf. Điều đó tránh mất thông tin lỗi của nhánh thứ hai chỉ vì nhánh đầu tiên thất bại.

Không biến mọi lỗi thành success giả. Giữ error category, branch name và correlation ID trong kết quả tổng hợp.

## 11. Cancellation và timeout gắn với resource thật

`CompletableFuture.cancel()` làm future chuyển sang trạng thái cancelled nhưng không bảo đảm mọi operation bên ngoài dừng. Một request HTTP có thể vẫn chạy trên socket; một JDBC query có thể tiếp tục trong driver; một supplier có thể không kiểm tra interrupt.

Để cancellation có hiệu lực:
- Giữ handle của request hoặc statement.
- Dùng API cancel/abort của client.
- Cấu hình connect/read/query timeout.
- Truyền cancellation token qua các tầng.
- Khi operation kết thúc, đóng body/statement và trả connection.
- Chỉ trả permit khi operation đã dừng thật sự.

### 11.1. Timeout theo từng dependency và deadline tổng

Một request có thể có deadline 2 giây. Không nên để mỗi nhánh độc lập có timeout 2 giây rồi còn tiếp tục chạy sau khi tổng deadline đã hết.

Truyền một deadline chung:
- Customer còn bao nhiêu thời gian?
- Inventory còn bao nhiêu thời gian?
- Combine và validation còn bao nhiêu?
- Payment có được bắt đầu nếu chỉ còn 50 ms không?

Timeout của stage điều khiển thời điểm future hoàn tất. Timeout của client điều khiển thời gian giữ socket/connection. Cần cả hai khi dùng I/O thật.

## 12. Semaphore và permit lifetime

Semaphore thường dùng để giới hạn số request/operation đồng thời. Mỗi lần `acquire()` phải có đúng một lần `release()`.

Các lỗi thường gặp:
- Release trong success path nhưng quên failure path.
- Release ngay khi outer future timeout trong khi I/O thật sự chưa dừng.
- Release hai lần do cả branch và coordinator cùng sở hữu permit.
- Không release nếu submit task bị executor reject.
- Giữ permit trong lúc chờ một operation không còn cần thiết.

### 12.1. Chọn scope cho permit

Nếu permit giới hạn một logical request gồm hai nhánh, giữ permit tới khi cả hai nhánh thực sự kết thúc. Nếu permit giới hạn một HTTP call, acquire/release bên trong adapter HTTP cho đúng call đó.

Không dùng một semaphore request-level để thay cho giới hạn connection pool; hai loại resource có scope khác nhau.

### 12.2. tryAcquire và overload policy

`tryAcquire()` có thể từ chối ngay khi hết quota, giúp hệ thống phản hồi overload thay vì xếp hàng không giới hạn. Caller có thể:
- Trả lỗi overload/retry-after.
- Đưa request vào queue bounded.
- Retry với exponential backoff ở upstream.
- Giảm fan-out hoặc chuyển sang degraded mode.

Không retry ngay lập tức khi semaphore hết permit; điều đó làm overload nặng hơn.

## 13. Scheduler, timer và temporary resource

Ngoài executor xử lý business callback, graph có thể tạo:
- Timeout timer.
- Retry timer.
- Periodic refresh.
- Delayed retry.
- Temporary file hoặc spill file.
- Metrics/tracing span.

Mỗi timer nên được hủy khi operation kết thúc nếu không còn cần. Một retry timer giữ closure có thể giữ luôn request payload và object graph lớn trong memory.

Temporary file cần:
- Owner rõ ràng.
- Tên/namespace duy nhất.
- Cleanup khi success, failure, cancel và shutdown.
- TTL/quota để dọn file mồ côi sau crash.
- Không xóa file trước khi nhánh cuối cùng đọc xong.

Không giả định callback `whenComplete` luôn chạy nếu process bị kill hoặc máy mất điện. Resource ngoài process như temp file cần cơ chế startup cleanup hoặc TTL.

## 14. Resource graph và dependency graph

Data dependency cho biết giá trị nào cần trước khi tính bước tiếp theo. Resource dependency cho biết ai đang giữ tài nguyên và khi nào có thể giải phóng.

~~~mermaid
flowchart LR
    subgraph Data["Data dependency"]
      A["Customer future"] --> C["Combine"]
      B["Inventory future"] --> C
    end
    subgraph Resources["Resource lifetime"]
      P["Shared I/O pool"] --> A
      P --> B
      Q["Request permit"] --> A
      Q --> B
      A --> R["All branches complete"]
      B --> R
      R --> X["Release permit"]
    end
~~~

Một graph có thể có hai nhánh dữ liệu độc lập nhưng chúng cùng tiêu thụ một pool. Nếu một nhánh giữ connection quá lâu, nhánh kia có thể bị chặn dù dependency graph không có cạnh giữa chúng.

Do đó, cần review song song hai bản đồ:
- Graph dữ liệu: node, edge, completion dependency.
- Graph tài nguyên: owner, consumer, quota, acquisition và release point.

## 15. Java 17: giới hạn tài nguyên của graph hai nhánh

Ví dụ sau giới hạn số order đang xử lý bằng semaphore. Customer và inventory được tải song song rồi ghép trên CPU executor. Mỗi client adapter có trách nhiệm đóng response/cursor của riêng nó trước khi trả value độc lập. Permit chỉ được trả khi cả hai branch và bước combine hoàn tất, kể cả khi có branch thất bại.

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

public final class ResourceManagedGraph {
    public record Item(String sku, int quantity) {}

    public record Order(
        String orderId,
        String customerId,
        List<Item> items
    ) {
        public Order {
            items = List.copyOf(items);
        }
    }

    public record Customer(String id, boolean active) {}
    public record Inventory(boolean available) {}

    public record OrderContext(
        Order order,
        Customer customer,
        Inventory inventory
    ) {}

    public interface CustomerGateway {
        // Trả về value đã materialize; implementation phải đóng response body.
        Customer load(String customerId);
    }

    public interface InventoryGateway {
        // Trả về value đã materialize; implementation phải đóng cursor/response.
        Inventory check(List<Item> items);
    }

    public static final class Pipeline {
        private final CustomerGateway customers;
        private final InventoryGateway inventory;
        private final Executor ioExecutor;
        private final Executor cpuExecutor;
        private final Semaphore inFlightOrders;
        private final Duration resultTimeout;

        public Pipeline(
                CustomerGateway customers,
                InventoryGateway inventory,
                Executor ioExecutor,
                Executor cpuExecutor,
                int maximumInFlightOrders,
                Duration resultTimeout) {
            this.customers = Objects.requireNonNull(customers);
            this.inventory = Objects.requireNonNull(inventory);
            this.ioExecutor = Objects.requireNonNull(ioExecutor);
            this.cpuExecutor = Objects.requireNonNull(cpuExecutor);
            this.resultTimeout = Objects.requireNonNull(resultTimeout);

            if (maximumInFlightOrders < 1 || resultTimeout.isNegative()
                    || resultTimeout.isZero() || resultTimeout.toMillis() < 1) {
                throw new IllegalArgumentException("Invalid resource limits");
            }

            this.inFlightOrders = new Semaphore(maximumInFlightOrders);
        }

        public CompletableFuture<OrderContext> process(Order order) {
            Objects.requireNonNull(order);

            if (!inFlightOrders.tryAcquire()) {
                return CompletableFuture.failedFuture(
                    new RejectedExecutionException(
                        "Order processing capacity is full"
                    )
                );
            }

            CompletableFuture<Customer> customer = submit(
                () -> customers.load(order.customerId()),
                ioExecutor
            );

            CompletableFuture<Inventory> stock = submit(
                () -> inventory.check(order.items()),
                ioExecutor
            );

            CompletableFuture<OrderContext> combined = customer.thenCombineAsync(
                stock,
                (customerValue, inventoryValue) ->
                    new OrderContext(order, customerValue, inventoryValue),
                cpuExecutor
            );

            // Wait for both I/O branches and the CPU combine stage before releasing.
            CompletableFuture.allOf(customer, stock, combined)
                .whenComplete((ignored, error) -> inFlightOrders.release());

            // Apply the caller deadline to a copy so timeout does not release the permit early.
            return combined.copy()
                .orTimeout(resultTimeout.toMillis(), TimeUnit.MILLISECONDS);
        }

        private static <T> CompletableFuture<T> submit(
                Supplier<T> operation,
                Executor executor) {
            try {
                return CompletableFuture.supplyAsync(operation, executor);
            } catch (RejectedExecutionException rejected) {
                return CompletableFuture.failedFuture(rejected);
            }
        }
    }

    public static ExecutorService newBoundedIoExecutor() {
        return new ThreadPoolExecutor(
            8,
            16,
            30,
            TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(256),
            new ThreadPoolExecutor.AbortPolicy()
        );
    }

    public static void main(String[] args) {
        ExecutorService ioPool = newBoundedIoExecutor();
        ExecutorService cpuPool = new ThreadPoolExecutor(
            Runtime.getRuntime().availableProcessors(),
            Runtime.getRuntime().availableProcessors(),
            0,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(128),
            new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            CustomerGateway customers =
                customerId -> new Customer(customerId, true);

            InventoryGateway inventory =
                items -> new Inventory(true);

            Pipeline pipeline = new Pipeline(
                customers,
                inventory,
                ioPool,
                cpuPool,
                64,
                Duration.ofSeconds(2)
            );

            Order order = new Order(
                "order-42",
                "customer-7",
                List.of(new Item("sku-9", 2))
            );

            OrderContext context = pipeline.process(order).join();
            System.out.println(context);
        } finally {
            shutdown(ioPool);
            shutdown(cpuPool);
        }
    }

    private static void shutdown(ExecutorService executor) {
        executor.shutdown();

        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                executor.awaitTermination(10, TimeUnit.SECONDS);
            }
        } catch (InterruptedException error) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

### 15.1. Vì sao permit được trả ở allOf?

Một order tạo hai branch operation và một CPU combine stage. Permit được giữ tới khi cả hai I/O branch và combine stage hoàn tất. Nếu chỉ gắn `release()` vào future mà caller quan sát, outer result có thể timeout trước khi branch I/O thật sự dừng. Nếu trả permit ngay khi timeout, pipeline có thể nhận thêm order trong khi các request cũ vẫn chiếm connection và worker.

`allOf(customer, stock, combined)` làm barrier theo vòng đời hai branch và bước ghép kết quả. `orTimeout` được áp dụng lên `combined.copy()`; do đó caller có thể nhận timeout trong khi future gốc và operation bên dưới tiếp tục chạy, còn permit vẫn được giữ cho tới khi mọi stage liên quan hoàn tất. Nếu một branch thất bại sớm nhưng branch kia còn chạy, barrier vẫn chờ branch còn lại.

### 15.2. Vì sao submit bắt RejectedExecutionException?

Bounded executor có thể từ chối task khi queue đầy hoặc đã shutdown. Helper chuyển lỗi submit thành failed future để graph vẫn có một completion path. `allOf` sau đó vẫn quan sát được trạng thái hoàn tất của cả hai branch và trả permit.

Nếu executor từ chối ngay cả hai nhánh, hai failed future hoàn tất và permit được trả. Nếu một nhánh đã chạy còn nhánh kia bị reject, barrier chờ nhánh đang chạy xong.

### 15.3. Giới hạn của ví dụ

- `CustomerGateway` và `InventoryGateway` phải đóng response/cursor nội bộ trước khi trả value.
- Executor được tạo trong `main` nên `main` sở hữu và shutdown chúng. Nếu inject executor dùng chung từ application, pipeline không được shutdown.
- Timeout áp dụng cho combined future; nó không tự hủy operation đang chạy.
- Nếu branch bị treo vô hạn, `allOf` chưa hoàn tất và permit vẫn bị giữ. Client-level timeout/cancellation là bắt buộc trong implementation thật.
- Semaphore giới hạn số order, không thay thế giới hạn connection, queue hoặc request theo từng dependency.
- Nếu thêm payment branch, permit/resource scope phải được mở rộng để bao phủ payment operation hoặc có budget riêng.

## 16. Kiểm thử vòng đời và cleanup

Resource management cần được kiểm thử qua success, failure, timeout và cancellation.

| Kịch bản | Điều cần xác nhận |
| --- | --- |
| Hai nhánh thành công | Permit trả đúng một lần sau khi cả hai hoàn tất |
| Nhánh A lỗi, nhánh B đang chạy | Permit chưa trả trước khi B kết thúc |
| Executor reject một nhánh | Failure được truyền và permit cuối cùng được trả |
| Combined future timeout | Kết quả timeout; branch vẫn được theo dõi tới khi dừng |
| Caller cancel result | Kiểm tra operation thật có nhận cancellation không |
| Response decode lỗi | Response body vẫn được đóng |
| DB query lỗi | ResultSet, statement và connection được giải phóng |
| Shutdown graph | Không nhận input mới; task đang chạy được drain/cancel |
| Shutdown application | Shared clients/executors đóng sau graph sử dụng chúng |
| Temp file khi crash | Startup cleanup hoặc TTL dọn file mồ côi |
| Cleanup callback ném lỗi | Lỗi cleanup được ghi nhận mà không che lỗi chính |
| Queue đầy | Rejection/overload được quan sát và xử lý |

### 16.1. Kiểm tra permit leak

Có thể kiểm tra số permit còn lại trước và sau một batch test. Sau khi mọi branch đã hoàn tất, số permit phải trở về mức ban đầu. Test nên ép cả supplier throw, executor reject và timeout; không chỉ chạy đường success.

### 16.2. Fault injection

Cố ý tạo các tình huống:
- Delay một branch để branch còn lại kết thúc trước.
- Ném exception sau khi đã acquire resource.
- Ngắt network khi response body chưa đọc hết.
- Hết connection pool.
- Đầy executor queue.
- Cancel request khi query đang chạy.
- Shutdown runtime khi nhiều branch còn in-flight.

Xác nhận resource count và permit count trở về trạng thái mong đợi sau khi operation thật sự dừng.

## 17. Quan sát resource pressure

Các metric nên được gắn với graph, branch và dependency:

| Metric | Ý nghĩa |
| --- | --- |
| `executor_active_threads` | Số worker đang chạy |
| `executor_queue_depth` | Số task chờ |
| `executor_rejected_total` | Task bị từ chối |
| `in_flight_graphs` | Số graph/request đang hoạt động |
| `branch_in_flight` | Operation đang chạy theo branch |
| `semaphore_available_permits` | Capacity còn lại |
| `http_pool_leased` | Connection đang được sử dụng |
| `http_pool_pending` | Request chờ connection |
| `db_pool_active` | Connection DB đang dùng |
| `db_pool_pending` | Request chờ DB connection |
| `buffer_bytes` | Memory buffer đang giữ |
| `open_file_handles` | File handle đang mở |
| `cleanup_failures_total` | Lỗi khi giải phóng resource |
| `cancelled_but_running` | Operation vẫn chạy sau cancellation/timeout |

Theo dõi thêm thời gian từ result timeout tới khi mọi branch kết thúc. Khoảng cách lớn cho thấy cancellation chưa được truyền tới dependency hoặc operation giữ resource lâu.

Không dùng `eventId`, `orderId` hoặc branch instance ID làm metric label có cardinality cao. Dùng structured log và trace để truy vết từng request.

## 18. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tạo executor mới cho mỗi request | Thread tăng không giới hạn | Dùng executor có owner và lifecycle rõ |
| Shutdown executor được inject từ application | Làm hỏng graph khác | Chỉ owner mới shutdown |
| Dùng queue không giới hạn | Heap và latency tăng | Bounded queue và admission control |
| Đóng stream ngay sau khi trả future | Callback đọc resource đã đóng | Đặt try-with-resources bên trong supplier |
| Trả ResultSet/lazy stream qua branch boundary | Resource sống ngoài scope | Materialize value hoặc transfer ownership rõ |
| Đóng shared client ở mỗi nhánh | Nhánh khác bị lỗi | Application sở hữu shared client |
| Release permit khi outer future timeout | Operation vẫn chạy và vượt quota | Release khi operation thật sự dừng |
| Chỉ cleanup ở thenApply success | Resource leak khi exceptional | Cleanup trong finally/whenComplete |
| Dùng allOf như cancellation manager | Nhánh còn lại vẫn chạy | Coordinator gọi cancellation API thật |
| Giữ transaction khi chờ HTTP call | Lock và connection bị giữ lâu | Transaction ngắn theo từng giai đoạn |
| Không giới hạn fan-out | Số request tăng theo cấp số nhân | Budget ở request và dependency scope |
| Retry ngay khi pool đầy | Quá tải nặng hơn | Reject/backoff theo policy |
| Bỏ qua lỗi close/cleanup | Rò rỉ khó phát hiện | Metric/log và suppressed exception |
| Coi cancel(true) là dừng I/O chắc chắn | Socket/query vẫn chạy | Client timeout và cancellation handle |

## 19. Bài tập tự luyện

**Bài 1 — Ownership.**

Application inject cùng một HTTP client vào ba graph. Graph nào được đóng client khi một request hoàn tất?

*Gợi ý:* Application/container sở hữu client dùng chung; graph chỉ mượn và không đóng client theo request.

**Bài 2 — Resource lifetime.**

Một method mở `InputStream`, tạo `supplyAsync(() -> parse(stream))` rồi thoát try-with-resources. Vì sao có lỗi?

*Gợi ý:* Stream có thể bị đóng trước khi supplier bắt đầu hoặc trước khi parse xong. Đưa việc mở/đọc/đóng vào trong supplier.

**Bài 3 — Fan-out budget.**

Một request tạo 5 nhánh, mỗi nhánh gọi 3 API phụ. Có 40 request đồng thời. Số API operation tối đa theo mô hình fan-out là bao nhiêu nếu tất cả được submit đồng thời?

*Gợi ý:* 40 × 5 × 3 = 600 operation; cần budget/admission control.

**Bài 4 — allOf và cleanup.**

Customer branch lỗi ngay, inventory branch vẫn đang query DB. Có thể trả semaphore permit ngay khi result future exceptional không?

*Gợi ý:* Không nếu permit giới hạn toàn bộ logical request/branch work. Chờ operation còn lại kết thúc hoặc được cancel thật sự rồi mới trả.

**Bài 5 — Timeout.**

`orTimeout` đã hoàn tất future bằng TimeoutException. Điều đó có nghĩa HTTP request đã dừng không?

*Gợi ý:* Không. Timeout future và timeout/cancellation của HTTP client là hai cơ chế khác nhau.

**Bài 6 — Executor rejection.**

Bounded queue đầy và executor từ chối một branch. Graph cần làm gì?

*Gợi ý:* Biến rejection thành failed future, giữ cleanup path, trả permit đúng một lần và áp dụng overload/retry policy ở caller.

**Bài 7 — Shared transaction.**

Hai branch cùng dùng một JDBC Connection và một transaction. Có thể chạy song song trên cùng connection không?

*Gợi ý:* Không nên giả định JDBC Connection/transaction an toàn cho concurrent use. Dùng connection riêng hoặc tuần tự hóa trong một transaction owner.

**Bài 8 — Shutdown.**

Graph đang có 20 request in-flight nhưng application bắt đầu shutdown. Trình tự nào giảm nguy cơ resource bị đóng khi còn được sử dụng?

*Gợi ý:* Ngừng nhận request mới, drain trong grace period, cancel operation còn lại, chờ branch dừng, rồi đóng client/pool/executor theo ownership.

## Kết luận

Graph nhiều nhánh làm tăng concurrency và mức tiêu thụ thread, connection, buffer, file handle, timer và các resource khác. Muốn quản lý an toàn, cần xác định owner và lifetime cho từng resource, đặt resource ngắn hạn bên trong branch scope, chia sẻ client/pool ở application scope và giới hạn fan-out bằng bounded executor, semaphore hoặc admission control.

Khi nhiều nhánh cùng tồn tại, cleanup phải chờ mọi operation liên quan thực sự kết thúc. `allOf` có thể làm completion barrier, nhưng không tự hủy nhánh còn chạy; `orTimeout` và `cancel` cũng không tự giải phóng socket, connection hoặc query bên ngoài. Kết hợp deadline ở client, cancellation thực tế, cleanup trên mọi đường success/failure và metric resource pressure để graph có thể phục hồi mà không rò rỉ hoặc vượt capacity.
