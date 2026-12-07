# Biến thể đồng bộ, bất đồng bộ và lựa chọn Executor

Trong **dataflow programming**, một pipeline thường gồm nhiều bước nối tiếp hoặc chạy song song. Java `CompletableFuture` cho phép biểu diễn một kết quả sẽ có trong tương lai và ghép các bước xử lý mà không cần giữ một thread chờ từng kết quả. Tuy nhiên, các method của `CompletableFuture` có nhiều biến thể: method không có hậu tố `Async`, method có `Async` và method có `Async` kèm `Executor`. Chọn sai biến thể có thể khiến tác vụ blocking chạy trên thread không phù hợp, làm nghẽn event loop hoặc dùng chung tài nguyên với những công việc khác.

Điểm quan trọng là **bất đồng bộ không đồng nghĩa với tự động chạy trên thread pool riêng**. `thenApply` có thể chạy ngay trên thread hoàn tất stage trước; `thenApplyAsync` không truyền executor thường dùng common pool; còn `thenApplyAsync(..., executor)` gửi continuation đến executor đã chọn. Mỗi cách có chi phí và ngữ nghĩa thực thi khác nhau.

Bài này giải thích quy tắc chạy của các nhóm method, cách ghép `CompletionStage`, cách chọn executor cho CPU-bound và blocking I/O, giới hạn queue/concurrency, xử lý lỗi, timeout và cancellation. Ví dụ Java 17 cuối bài in tên thread để quan sát các lựa chọn thực thi.

## 1. CompletableFuture và execution model

`CompletableFuture<T>` vừa là:

- Một `Future<T>` đại diện cho kết quả có thể chưa sẵn sàng.
- Một `CompletionStage<T>` cho phép đăng ký các bước phụ thuộc vào kết quả đó.
- Một đối tượng có thể được hoàn tất bằng kết quả, exception hoặc cancellation.

Ví dụ một tác vụ tạo kết quả bất đồng bộ:

```java
CompletableFuture<Integer> future =
        CompletableFuture.supplyAsync(() -> calculate());

future.thenApply(value -> value * 2);
```

`supplyAsync` khởi chạy một `Supplier` và trả về future. `thenApply` đăng ký phép biến đổi phụ thuộc vào kết quả. Caller có thể tiếp tục làm việc khác trong lúc future chưa hoàn tất.

### 1.1. Một stage không phải một thread

`CompletableFuture` mô hình hóa quan hệ phụ thuộc giữa các kết quả. Nó không gắn mỗi future với một thread cố định. Một stage có thể hoàn tất bởi:

- Thread chạy supplier ban đầu.
- Thread thực hiện thao tác I/O rồi gọi complete.
- Thread khác gọi `complete`, `completeExceptionally` hoặc một completion method.
- Thread thực thi continuation đã đăng ký.

Vì vậy, khi đọc code cần phân biệt:

- **Stage dependency:** bước nào phải đợi kết quả của bước nào.
- **Execution policy:** thread/executor nào có thể thực hiện callback.
- **Resource policy:** có bao nhiêu tác vụ được chạy hoặc xếp hàng cùng lúc.

Ba khái niệm này liên quan nhưng không thay thế nhau. Chọn đúng executor chưa đủ để giới hạn số request in-flight; chọn đúng dependency chưa bảo đảm queue hữu hạn.

## 2. Ba nhóm biến thể của CompletionStage

Hầu hết các nhóm method biến đổi hoặc kết hợp stage có ba dạng:

| Dạng | Ví dụ | Quy tắc thực thi |
| --- | --- | --- |
| Không có `Async` | `thenApply(fn)` | Callback có thể chạy trên thread hoàn tất stage trước hoặc thread gọi completion method |
| Có `Async` | `thenApplyAsync(fn)` | Callback được gửi đến default asynchronous execution facility, thường là `ForkJoinPool.commonPool()` |
| Có `Async` và Executor | `thenApplyAsync(fn, executor)` | Callback được gửi đến executor được truyền vào |

### 2.1. Method không có Async

Ví dụ:

```java
CompletableFuture<Integer> result =
        source.thenApply(value -> value * 2);
```

Callback không được bảo đảm chạy trên một thread cụ thể. Nó có thể chạy:

- Trên thread vừa hoàn tất `source`.
- Trên thread gọi `thenApply` nếu `source` đã hoàn tất.
- Trên một thread đang thực hiện thao tác completion liên quan.

Điều này giúp giảm chi phí dispatch khi callback nhỏ và nhanh. Nhưng nếu callback block hoặc thực hiện CPU nặng, nó có thể giữ thread đang hoàn tất stage trước đó.

**Dùng khi:** callback ngắn, không blocking, không yêu cầu thread pool riêng và việc chạy inline trên completion thread là chấp nhận được.

### 2.2. Method có Async nhưng không truyền Executor

Ví dụ:

```java
CompletableFuture<Integer> result =
        source.thenApplyAsync(value -> expensiveTransform(value));
```

Callback được gửi đến default asynchronous execution facility của `CompletableFuture`. Trong cấu hình thông thường, facility này là `ForkJoinPool.commonPool()`.

Common pool được chia sẻ trong JVM với các tác vụ khác cũng sử dụng pool này. Vì vậy:

- Một tác vụ blocking lâu có thể chiếm worker dùng chung.
- Tải từ nhiều module có thể cạnh tranh cùng pool.
- Không thể cấu hình riêng queue, thread name hoặc rejection policy cho từng pipeline.
- Thứ tự chạy và thread cụ thể không được bảo đảm.

**Dùng khi:** tác vụ ngắn, độc lập, không blocking lâu và dùng chung common pool là phù hợp.

### 2.3. Method Async có Executor tường minh

Ví dụ:

```java
CompletableFuture<Integer> result =
        source.thenApplyAsync(
                value -> callRemoteService(value),
                ioExecutor);
```

Continuation được gửi đến `ioExecutor`. Ứng dụng kiểm soát được cấu hình pool, số worker, queue và chính sách khi executor quá tải.

Executor tường minh phù hợp khi:

- Công việc có đặc tính tài nguyên khác với common pool.
- Cần cô lập CPU-bound và blocking I/O.
- Cần giới hạn concurrency đến database hoặc API.
- Cần theo dõi tải theo nhóm công việc.
- Cần quy định rõ hành vi khi queue đầy.

Executor quyết định nơi dispatch task; nó không tự bảo đảm một thread cụ thể, thứ tự hoàn tất hoặc giới hạn toàn cụm. Với pool nhiều worker, callback có thể chạy trên bất kỳ worker nào thuộc pool.

Nếu truyền một direct executor có cách triển khai gọi `Runnable.run()` ngay trong `execute()`, callback vẫn có thể chạy inline trên thread gọi. Hậu tố `Async` có nghĩa là dùng cơ chế dispatch qua executor; nó không bảo đảm luôn tạo thread mới.

## 3. Vì sao method không Async có thể chạy trên thread gọi?

Hãy xét:

```java
CompletableFuture<String> ready =
        CompletableFuture.completedFuture("ready");

ready.thenApply(value -> {
    System.out.println(Thread.currentThread().getName());
    return value.toUpperCase();
});
```

Vì `ready` đã hoàn tất, callback có thể được thực thi ngay trong lúc đăng ký continuation. Trong trường hợp thông thường, tên thread được in ra là thread đang gọi đoạn code đó.

Ngược lại:

```java
ready.thenApplyAsync(value -> {
    System.out.println(Thread.currentThread().getName());
    return value.toUpperCase();
});
```

Callback được dispatch đến default asynchronous facility. Nó không chạy inline theo cùng quy tắc của method không Async.

Không nên viết test khẳng định mọi `thenApply` luôn chạy trên thread hoàn tất stage hoặc luôn chạy trên thread gọi. Contract cho phép các cách thực thi đó; thread thực tế phụ thuộc trạng thái future và cách completion xảy ra.

### 3.1. Hệ quả với event loop

Một HTTP client hoặc framework reactive có thể gọi callback trên event-loop thread. Nếu callback dùng `thenApply` rồi thực hiện JDBC query blocking, event loop có thể bị giữ lại. Các request khác dùng chung event loop cũng bị chậm.

Khi cần blocking I/O, chuyển bước đó sang executor phù hợp:

```java
responseFuture.thenApplyAsync(
        response -> jdbcRepository.load(response.id()),
        databaseExecutor);
```

Đối với callback rất ngắn, không blocking, method không Async thường tránh được một lần scheduling không cần thiết.

## 4. Các method tạo tác vụ ban đầu

Các factory method quyết định cách tác vụ đầu tiên được chạy:

| Method | Kết quả | Cách chạy |
| --- | --- | --- |
| `completedFuture(value)` | Future đã hoàn tất | Không tạo tác vụ |
| `failedFuture(error)` | Future hoàn tất exceptional | Không tạo tác vụ |
| `supplyAsync(supplier)` | Future chứa giá trị supplier trả về | Default async facility |
| `supplyAsync(supplier, executor)` | Future chứa giá trị supplier trả về | Executor được truyền |
| `runAsync(runnable)` | Future kiểu Void | Default async facility |
| `runAsync(runnable, executor)` | Future kiểu Void | Executor được truyền |

### 4.1. supplyAsync

Dùng khi tác vụ trả về một giá trị:

```java
CompletableFuture<Customer> customerFuture =
        CompletableFuture.supplyAsync(
                () -> repository.findCustomer(customerId),
                databaseExecutor);
```

Nếu `findCustomer` là JDBC blocking, executor riêng giúp tránh đưa tác vụ vào common pool.

### 4.2. runAsync

Dùng khi tác vụ chỉ tạo side effect và không trả giá trị nghiệp vụ:

```java
CompletableFuture<Void> writeFuture =
        CompletableFuture.runAsync(
                () -> auditSink.write(event),
                fileExecutor);
```

Nếu cần trả ID hoặc metadata sau khi ghi, nên dùng `supplyAsync` hoặc để sink trả về `CompletionStage<Result>`.

### 4.3. Tác vụ đã hoàn tất và tác vụ thất bại

`completedFuture` hữu ích cho nhánh không cần I/O:

```java
CompletionStage<Discount> discount =
        hasPromotion
                ? promotionClient.fetch(order)
                : CompletableFuture.completedFuture(Discount.none());
```

`failedFuture` giúp biểu diễn lỗi mà không ném exception đồng bộ tại nơi xây graph:

```java
CompletionStage<Order> result =
        orderId == null
                ? CompletableFuture.failedFuture(
                        new IllegalArgumentException("orderId is required"))
                : repository.loadAsync(orderId);
```

## 5. Các nhóm continuation và biến thể của chúng

### 5.1. thenApply: biến đổi một kết quả

`thenApply` nhận giá trị từ stage trước và trả về giá trị mới:

```java
CompletionStage<String> name =
        customerFuture.thenApply(Customer::displayName);
```

Các dạng:

```java
thenApply(function)
thenApplyAsync(function)
thenApplyAsync(function, executor)
```

Chọn method không Async cho phép callback ngắn chạy theo completion thread. Chọn Async khi muốn tách callback khỏi thread hoàn tất stage trước.

### 5.2. thenAccept: tiêu thụ kết quả, không tạo giá trị mới

`thenAccept` nhận kết quả và trả `CompletionStage<Void>`:

```java
CompletionStage<Void> logged =
        orderFuture.thenAccept(order -> logger.info(order.toString()));
```

Các dạng:

```java
thenAccept(action)
thenAcceptAsync(action)
thenAcceptAsync(action, executor)
```

Đây là cách phù hợp cho bước ghi log hoặc gọi sink khi caller chỉ cần biết stage đã hoàn tất. Nếu action ghi dữ liệu bền vững, completion phải phản ánh đúng semantics commit của sink.

### 5.3. thenRun: chạy hành động không cần input

`thenRun` chỉ cần biết stage trước đã hoàn tất:

```java
CompletionStage<Void> finished =
        writeFuture.thenRun(() -> metrics.increment("write.completed"));
```

Các dạng:

```java
thenRun(action)
thenRunAsync(action)
thenRunAsync(action, executor)
```

`thenRun` không nhận kết quả stage trước. Nếu cần dùng kết quả, chọn `thenAccept` hoặc `thenApply`.

### 5.4. thenCompose: nối bước bất đồng bộ

Nếu callback trả về một CompletionStage khác, `thenApply` tạo cấu trúc lồng:

```java
CompletionStage<CompletionStage<Profile>> nested =
        userFuture.thenApply(user -> profileClient.fetch(user.id()));
```

`thenCompose` làm phẳng hai tầng thành một stage:

```java
CompletionStage<Profile> profile =
        userFuture.thenCompose(user -> profileClient.fetch(user.id()));
```

Các dạng:

```java
thenCompose(function)
thenComposeAsync(function)
thenComposeAsync(function, executor)
```

Dùng `thenCompose` khi bước sau phụ thuộc kết quả bước trước và chính bước sau cũng bất đồng bộ, ví dụ đọc user rồi mới gọi API lấy profile.

### 5.5. thenCombine: ghép hai nhánh độc lập

Nếu hai tác vụ không phụ thuộc nhau, có thể khởi chạy song song rồi ghép:

```java
CompletionStage<Order> orderFuture =
        orderRepository.loadAsync(orderId);

CompletionStage<Customer> customerFuture =
        customerRepository.loadAsync(customerId);

CompletionStage<OrderView> view =
        orderFuture.thenCombine(
                customerFuture,
                OrderView::new);
```

Các dạng:

```java
thenCombine(other, function)
thenCombineAsync(other, function)
thenCombineAsync(other, function, executor)
```

`thenCombine` chờ cả hai stage thành công trước khi gọi function kết hợp. Nếu một nhánh lỗi, stage kết quả sẽ hoàn tất exceptional; không có nghĩa nhánh còn lại tự động bị hủy.

### 5.6. acceptBoth và runAfterBoth

Khi hai nhánh đều cần hoàn tất:

- `thenAcceptBoth` nhận cả hai kết quả nhưng không tạo output.
- `runAfterBoth` chỉ chạy hành động sau khi cả hai hoàn tất.

Mỗi nhóm có biến thể không Async, Async mặc định và Async có Executor.

### 5.7. applyToEither, acceptEither và runAfterEither

Các method `...Either` cho phép tiếp tục khi một trong hai stage hoàn tất bình thường, phù hợp với một số chiến lược race/fallback. Chúng không tự triển khai đầy đủ chính sách hedged request: nếu nhánh còn lại vẫn chạy, ứng dụng phải quyết định có cancel hoặc bỏ kết quả của nhánh đó không.

Không dùng `applyToEither` như một cách thay thế chung cho timeout. Dùng `orTimeout` hoặc timeout của client khi mục tiêu là giới hạn thời gian.

## 6. Bảng tra cứu các biến thể

| Mục tiêu | Không Async | Async mặc định | Async + Executor |
| --- | --- | --- | --- |
| Biến đổi kết quả | `thenApply` | `thenApplyAsync` | `thenApplyAsync(fn, ex)` |
| Tiêu thụ kết quả | `thenAccept` | `thenAcceptAsync` | `thenAcceptAsync(action, ex)` |
| Hành động không input | `thenRun` | `thenRunAsync` | `thenRunAsync(action, ex)` |
| Nối stage | `thenCompose` | `thenComposeAsync` | `thenComposeAsync(fn, ex)` |
| Kết hợp hai kết quả | `thenCombine` | `thenCombineAsync` | `thenCombineAsync(other, fn, ex)` |
| Cả hai, không output | `thenAcceptBoth` | `thenAcceptBothAsync` | `thenAcceptBothAsync(other, action, ex)` |
| Sau khi cả hai xong | `runAfterBoth` | `runAfterBothAsync` | `runAfterBothAsync(other, action, ex)` |
| Một trong hai kết quả | `applyToEither` | `applyToEitherAsync` | `applyToEitherAsync(other, fn, ex)` |

Các method xử lý lỗi như `handle`, `whenComplete` và `exceptionally` cũng có biến thể Async tương ứng trong các API Java hiện đại. `exceptionallyAsync` và `exceptionallyCompose` có từ Java 12; khi dùng chúng, cần đặt version JDK tối thiểu phù hợp.

## 7. Chọn Executor theo loại công việc

Không nên dùng một executor duy nhất cho mọi stage. Hãy phân loại theo tài nguyên mà tác vụ chiếm.

### 7.1. CPU-bound

CPU-bound là công việc chủ yếu dùng CPU:

- Parse/serialize dữ liệu lớn.
- Tính toán, mã hóa hoặc nén.
- Transform dữ liệu phức tạp.
- Hashing, scoring hoặc inference CPU.

Có thể dùng pool có số worker gần với số core khả dụng, sau đó đo và điều chỉnh theo contention, GC và các tác vụ khác trên máy.

```java
int workers = Runtime.getRuntime().availableProcessors();
ExecutorService cpuExecutor = Executors.newFixedThreadPool(workers);
```

Đây là điểm bắt đầu, không phải con số tối ưu cho mọi ứng dụng. Nếu JVM chạy trong container, hãy kiểm tra số processor mà runtime nhận biết và quan sát CPU throttling.

### 7.2. Blocking I/O

Blocking I/O thường chờ database, filesystem hoặc network:

- JDBC query.
- Đọc/ghi file đồng bộ.
- HTTP client đồng bộ.
- Gọi thư viện legacy có blocking call.

Nên dùng executor riêng để worker CPU không bị giữ trong lúc chờ. Số worker cần cân bằng với:

- Connection pool và quota của dependency.
- Thời gian chờ trung bình và thời gian xử lý CPU.
- Memory mỗi request.
- Deadline và số tác vụ đang chờ.

Không nên tăng thread vô hạn để che một dependency chậm. Khi API chỉ cho 50 request đồng thời, tạo 500 worker không làm API xử lý nhanh hơn; nó chỉ tăng số thread chờ và tài nguyên bị giữ.

### 7.3. Công việc nhẹ, không blocking

Callback ngắn như đổi một field, tạo record hoặc kiểm tra điều kiện có thể dùng method không Async nếu chấp nhận callback chạy trên completion thread. Nếu callback có thể chạy trên event loop hoặc thread nhạy cảm latency, dùng executor rõ ràng.

### 7.4. Common pool

Common pool thuận tiện cho tác vụ ngắn, độc lập, không blocking lâu. Hạn chế:

- Dùng chung giữa các thành phần trong JVM.
- Không có queue/rejection policy riêng cho một pipeline.
- Blocking task có thể làm giảm worker khả dụng.
- Khó cô lập tải giữa các dependency.

Không nên thay đổi cấu hình global common pool chỉ để sửa một pipeline cục bộ nếu có thể dùng executor riêng cho stage đó.

### 7.5. Virtual threads

Virtual threads có từ Java 21, không thuộc baseline Java 17 của ví dụ trong bài. Chúng có thể giúp tổ chức blocking I/O theo mô hình thread-per-task với chi phí thread thấp hơn. Tuy nhiên, virtual threads không làm tăng quota database/API, không thay thế rate limit và không loại bỏ nhu cầu bounded admission. Khi dùng virtual threads, vẫn cần giới hạn số request đồng thời và tài nguyên downstream.

## 8. Executor không đồng nghĩa với giới hạn in-flight

Một `Executor` quyết định cách thực thi task. Nó không tự định nghĩa số logical job mà pipeline được phép nhận.

Ví dụ `Executors.newFixedThreadPool(8)` có 8 worker nhưng dùng queue không giới hạn. Nếu producer gửi 100.000 task nhanh, queue có thể giữ gần như toàn bộ số task đó. Active thread vẫn là 8, nhưng outstanding work rất lớn.

### 8.1. Bounded ThreadPoolExecutor

Có thể cấu hình pool với queue hữu hạn:

```java
ThreadPoolExecutor ioExecutor = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(64),
        namedThreadFactory("io"),
        new ThreadPoolExecutor.AbortPolicy());
```

Trong cấu hình này:

- Tối đa 8 task chạy đồng thời.
- Queue giữ tối đa 64 task chờ.
- Khi cả worker và queue đều đầy, `AbortPolicy` ném `RejectedExecutionException`.

Nếu một continuation `...Async(..., ioExecutor)` bị executor từ chối, stage phụ thuộc cũng hoàn tất exceptional. Hãy xử lý lỗi rejection như một lỗi của graph: giảm tốc, thử lại theo giới hạn hoặc đưa công việc vào đường chờ bền vững nếu nghiệp vụ yêu cầu.

### 8.2. Rejection policy

| Policy | Hành vi | Lưu ý |
| --- | --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` | Caller phải xử lý reject, retry hoặc trả lỗi |
| `CallerRunsPolicy` | Thread submit tự chạy task | Có thể tạo backpressure, nhưng nguy hiểm nếu caller là event loop |
| `DiscardPolicy` | Bỏ task mới | Chỉ dùng khi mất dữ liệu được cho phép rõ ràng |
| `DiscardOldestPolicy` | Bỏ task đầu queue rồi thử submit lại | Có thể làm mất task cũ; cần cân nhắc semantics |

Với dataflow cần giữ dữ liệu, reject nên trở thành tín hiệu có thể quan sát và xử lý. Không được âm thầm bỏ task chỉ để hệ thống có vẻ không lỗi.

### 8.3. Global và per-dependency limit

Executor local không bảo đảm giới hạn toàn cluster. Nếu 10 process đều có 8 worker, downstream có thể nhận đến 80 request đồng thời. Nếu dependency chỉ chịu 30, cần global budget hoặc chia quota sao cho tổng không vượt 30.

Một pipeline có thể cần:

- Local worker limit cho từng process.
- Bounded queue cho từng executor.
- Global concurrency limit cho dependency dùng chung.
- Rate limit cho số request trong một đơn vị thời gian.

## 9. Exception handling trong CompletionStage

Lỗi trong một stage thường làm các dependent stage hoàn tất exceptional. Cần chọn method theo mục tiêu.

### 9.1. exceptionally: khôi phục bằng fallback

```java
CompletionStage<Customer> safeCustomer =
        customerFuture.exceptionally(error -> Customer.unknown());
```

`exceptionally` chỉ được gọi khi stage trước thất bại và tạo giá trị thay thế. Fallback phải hợp lệ về nghiệp vụ; không nên biến mọi lỗi database thành một object mặc định rồi tiếp tục ghi dữ liệu như thành công.

### 9.2. handle: xử lý cả success và failure

```java
CompletionStage<Result> result =
        source.handle((value, error) -> {
            if (error != null) {
                return Result.failed(unwrap(error));
            }
            return Result.success(value);
        });
```

`handle` luôn được gọi khi stage hoàn tất, dù thành công hay thất bại, và có thể biến kết quả thành một kiểu mới.

### 9.3. whenComplete: quan sát mà giữ kết quả

```java
CompletionStage<Order> observed =
        orderFuture.whenComplete((order, error) -> {
            if (error != null) {
                metrics.increment("order.load.failure");
            } else {
                metrics.increment("order.load.success");
            }
        });
```

`whenComplete` phù hợp metrics, tracing hoặc logging. Nếu callback `whenComplete` tự ném exception, kết quả stage phụ thuộc có thể trở thành exceptional; vì vậy instrumentation callback nên an toàn và không tạo thêm lỗi ngoài ý muốn.

### 9.4. Async error handler

Khi xử lý lỗi cần blocking I/O hoặc CPU work, có thể chọn biến thể Async:

```java
source.handleAsync(
        (value, error) -> recoveryService.recover(value, error),
        recoveryExecutor);
```

Đừng mặc định error callback luôn chạy trên executor ban đầu. Hãy chọn executor cho chính bước recovery nếu cần kiểm soát thread.

### 9.5. Unwrap CompletionException

Các callback có thể bọc lỗi gốc trong `CompletionException` hoặc `ExecutionException`. Khi phân loại lỗi, thường cần đi đến cause gốc:

```java
static Throwable unwrap(Throwable error) {
    while ((error instanceof CompletionException
            || error instanceof java.util.concurrent.ExecutionException)
            && error.getCause() != null) {
        error = error.getCause();
    }
    return error;
}
```

Giữ lại cause và context của stage để log; không chỉ ghi một thông báo chung "async failed".

## 10. Timeout, cancellation và propagation

### 10.1. orTimeout

`orTimeout(timeout, unit)` hoàn tất future bằng `TimeoutException` nếu deadline hết trước khi có kết quả:

```java
CompletableFuture<Response> response =
        client.callAsync(request).toCompletableFuture()
              .orTimeout(2, TimeUnit.SECONDS);
```

### 10.2. completeOnTimeout

`completeOnTimeout(value, timeout, unit)` hoàn tất bằng giá trị dự phòng khi timeout:

```java
CompletableFuture<Config> config =
        loader.loadAsync().toCompletableFuture()
              .completeOnTimeout(Config.defaults(), 500, TimeUnit.MILLISECONDS);
```

Hai method trên có từ Java 9. Chúng thay đổi completion của chính future được gọi và không bảo đảm dừng thao tác I/O gốc.

### 10.3. Cancellation

`cancel(true)` trên `CompletableFuture` hoàn tất future theo trạng thái cancellation. Trong implementation `CompletableFuture`, tham số `mayInterruptIfRunning` không có tác dụng điều khiển computation và không dừng task đang chạy. Nếu cần hủy HTTP request, JDBC query hoặc file operation, adapter phải hỗ trợ cancellation riêng.

Cancellation của một stage cũng không tự động hủy mọi stage upstream/downstream. Cần thiết kế token hoặc handle hủy ở ranh giới adapter và truyền tín hiệu đến resource thực tế.

### 10.4. Deadline xuyên pipeline

Nếu mỗi stage tự đặt timeout 2 giây, pipeline gồm 5 stage có thể kéo dài lâu hơn 2 giây. Thường cần:

- Một deadline tổng từ lúc nhận event.
- Timeout riêng cho dependency.
- Thời gian còn lại được truyền xuống stage tiếp theo.
- Hủy hoặc bỏ công việc khi deadline đã hết.

## 11. Context propagation và logging

`CompletableFuture` có thể chuyển callback qua nhiều thread. `ThreadLocal` không tự động được truyền sang worker khác. Điều này ảnh hưởng:

- MDC/log correlation ID.
- Trace/span context.
- Security context.
- Tenant/request context.

Không nên giả định thread tiếp theo giữ nguyên context của thread gọi. Có thể chụp context trước khi submit và khôi phục trong wrapper, hoặc dùng thư viện tracing/context propagation phù hợp framework.

Ví dụ wrapper khái niệm:

```java
Executor contextualExecutor(
        Executor delegate,
        Map<String, String> capturedContext) {
    return task -> delegate.execute(() -> {
        Map<String, String> previous = captureCurrentContext();
        try {
            installContext(capturedContext);
            task.run();
        } finally {
            installContext(previous);
        }
    });
}
```

Đây là pseudo-code vì API context phụ thuộc logging/tracing framework. Điểm quan trọng là khôi phục context cũ trong `finally` để tránh rò rỉ context giữa các task dùng chung worker.

## 12. Ví dụ Java 17: quan sát ba lựa chọn thực thi

Ví dụ sau:

- Chạy một tác vụ gốc trên CPU executor.
- So sánh `thenApply`, `thenApplyAsync` và `thenApplyAsync` có executor.
- Quan sát continuation chạy trên common pool và I/O executor.
- Ghép kết quả bằng `thenCombine`.
- In thread name để thấy vị trí callback thực thi.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class CompletableFutureExecutorDemo {
    private static ThreadFactory namedFactory(String prefix) {
        AtomicInteger sequence = new AtomicInteger();
        return task -> new Thread(
                task, prefix + "-" + sequence.incrementAndGet());
    }

    private static ThreadPoolExecutor boundedPool(
            String name,
            int workers,
            int queueCapacity) {
        return new ThreadPoolExecutor(
                workers,
                workers,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(queueCapacity),
                namedFactory(name),
                new ThreadPoolExecutor.AbortPolicy());
    }

    private static void log(String label) {
        System.out.printf(
                "%-28s thread=%s%n",
                label,
                Thread.currentThread().getName());
    }

    public static void main(String[] args) {
        ExecutorService cpuExecutor = boundedPool("cpu", 2, 16);
        ExecutorService ioExecutor = boundedPool("io", 4, 32);

        try {
            CompletableFuture<Integer> source =
                    CompletableFuture.supplyAsync(() -> {
                        log("supplyAsync / CPU");
                        return 21;
                    }, cpuExecutor);

            CompletableFuture<Integer> inline =
                    source.thenApply(value -> {
                        log("thenApply / non-Async");
                        return value + 1;
                    });

            CompletableFuture<Integer> commonPool =
                    source.thenApplyAsync(value -> {
                        log("thenApplyAsync / default");
                        return value + 2;
                    });

            CompletableFuture<Integer> explicitExecutor =
                    source.thenApplyAsync(value -> {
                        log("thenApplyAsync / IO pool");
                        return value + 3;
                    }, ioExecutor);

            CompletableFuture<Void> report =
                    inline.thenCombine(commonPool, Integer::sum)
                            .thenCombine(explicitExecutor, Integer::sum)
                            .thenAcceptAsync(
                                    total -> log("combined total=" + total),
                                    ioExecutor);

            report.join();

            CompletableFuture.completedFuture("ready")
                    .thenApply(value -> {
                        log("already-completed stage");
                        return value.toUpperCase();
                    })
                    .join();

            System.out.println("PIPELINE completed");
        } finally {
            shutdown(cpuExecutor);
            shutdown(ioExecutor);
        }
    }

    private static void shutdown(ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Lưu thành `CompletableFutureExecutorDemo.java`, biên dịch và chạy trên JDK 17+:

```text
javac CompletableFutureExecutorDemo.java
java CompletableFutureExecutorDemo
```

Một lần chạy có thể cho kết quả tương tự:

```text
supplyAsync / CPU            thread=cpu-1
thenApply / non-Async        thread=cpu-1
thenApplyAsync / default     thread=ForkJoinPool.commonPool-worker-1
thenApplyAsync / IO pool     thread=io-1
combined total=69            thread=io-2
already-completed stage      thread=main
PIPELINE completed
```

Tên thread và thứ tự các dòng có thể khác giữa các lần chạy. Đặc biệt, các continuation cùng phụ thuộc `source` có thể chạy theo thứ tự bất kỳ. Điều cần quan sát là:

- `supplyAsync` chạy trên executor được truyền vào.
- `thenApply` không yêu cầu dispatch sang executor mới; nó có thể chạy ngay trên thread hoàn tất source.
- `thenApplyAsync` không có executor dùng default asynchronous facility.
- `thenApplyAsync` có executor dùng pool được chỉ định.
- Continuation của một future đã hoàn tất có thể chạy ngay trên thread gọi method không Async.

## 13. Ví dụ ghép pipeline CPU và I/O

Một pipeline thực tế có thể:

1. Đọc record từ source.
2. Validate và transform CPU.
3. Gọi database/API blocking.
4. Ghi output.

Nên chọn executor theo từng bước:

```java
CompletionStage<Output> pipeline =
        CompletableFuture.supplyAsync(
                source::readNext,
                sourceExecutor)
        .thenApplyAsync(
                this::validateAndTransform,
                cpuExecutor)
        .thenComposeAsync(
                value -> remoteClient.enrichAsync(value),
                orchestrationExecutor)
        .thenApplyAsync(
                this::toOutput,
                cpuExecutor)
        .thenCompose(
                sink::write);
```

Trong ví dụ này:

- Source read dùng executor riêng nếu API đọc là blocking.
- Validation/transform dùng CPU executor.
- `remoteClient.enrichAsync` có thể tự quản lý I/O; executor của continuation chỉ quyết định nơi gọi method đó.
- Mapping cuối dùng CPU executor.
- Sink trả CompletionStage để caller đợi semantics ghi đã quy định.

Nếu `remoteClient.enrichAsync` đã là non-blocking HTTP client, không cần bọc toàn bộ network wait trong một blocking worker. Nếu nó là wrapper đồng bộ, phải chuyển lời gọi sang I/O executor.

### 13.1. Không cần Async ở mọi cạnh

Mỗi lần dùng Async có thể thêm chi phí scheduling và queue handoff. Các phép biến đổi nhỏ, thuần và nhanh có thể nối bằng `thenApply` để giảm overhead.

Ví dụ:

```java
source
    .thenApply(this::normalize)
    .thenApply(this::validate)
    .thenApplyAsync(this::blockingLookup, databaseExecutor)
    .thenApply(this::toView);
```

Ở đây, các bước normalize/validate/toView là thao tác nhỏ; blocking lookup được chuyển sang database executor. Cách này chỉ phù hợp nếu thread hoàn tất các callback không Async có thể chạy logic đó an toàn.

## 14. Những lỗi lựa chọn Executor thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Gọi blocking I/O trong `thenApply` | Giữ thread hoàn tất stage trước | Dùng Async với I/O executor |
| Dùng common pool cho mọi tác vụ | CPU và blocking I/O cạnh tranh | Tách executor theo workload |
| Nghĩ `thenApplyAsync` luôn tạo thread mới | Hiểu sai scheduling và tốn tài nguyên | Nó dispatch qua executor; worker được tái sử dụng |
| Dùng fixed pool với queue mặc định không giới hạn | Backlog tăng vô hạn | Bounded ThreadPoolExecutor và admission control |
| Tạo cached pool cho tải không giới hạn | Thread có thể tăng rất lớn | Giới hạn worker, queue và in-flight |
| Tăng worker vượt quota dependency | 429, connection wait và latency tăng | Giới hạn theo capacity downstream |
| Dùng `CallerRunsPolicy` trên event loop | Event loop bị block | Chọn rejection/backpressure phù hợp |
| Bỏ qua RejectedExecutionException | Future có thể không được xử lý đúng | Bắt lỗi submit và route reject |
| Giả định `cancel(true)` dừng I/O | Resource vẫn chạy | Adapter hỗ trợ cancellation thực |
| Giả định ThreadLocal tự truyền | Mất trace/MDC/tenant context | Context propagation wrapper |
| Gắn Async vào mọi continuation | Scheduling overhead và queue traffic | Chỉ tách thread khi có lý do |

## 15. Kiểm thử hành vi thực thi

Không nên chỉ kiểm thử giá trị trả về. Với pipeline có nhiều executor, cần kiểm tra cả hành vi dispatch và failure.

### Unit test logic

- Input hợp lệ tạo output đúng.
- Input sai tạo exception đúng loại.
- Fallback chỉ chạy cho nhóm lỗi được phép.
- `thenCompose` không tạo nested future ngoài ý muốn.

### Test executor

- Dùng thread factory đặt tên worker.
- Xác nhận blocking stage được gửi sang executor dự kiến.
- Không khẳng định thứ tự callback nếu contract không bảo đảm.
- Test queue đầy và `RejectedExecutionException`.
- Kiểm tra executor được shutdown theo lifecycle.

### Test timeout và cancellation

- Future timeout hoàn tất exceptional hoặc fallback theo policy.
- Adapter nhận tín hiệu cancel nếu hỗ trợ.
- Resource được đóng sau success, error và cancel.
- Không commit checkpoint trước khi sink hoàn tất theo contract.

### Test tải

- Đo queue depth và active count.
- Đo p95/p99 latency theo stage.
- Xác nhận in-flight không vượt budget.
- Quan sát common pool khi ứng dụng có nhiều thành phần cùng sử dụng.

## 16. Checklist chọn biến thể và Executor

Trước khi viết continuation, hãy hỏi:

1. Callback có cần kết quả stage trước hay chỉ cần biết stage hoàn tất?
2. Callback trả một giá trị, một CompletionStage hay không trả giá trị?
3. Callback ngắn, CPU-bound hay blocking I/O?
4. Có thể chạy inline trên thread hoàn tất stage trước không?
5. Nếu dùng Async mặc định, common pool có phù hợp với workload không?
6. Có cần executor riêng cho database, API, file hoặc CPU không?
7. Executor có bounded queue và rejection policy chưa?
8. Tổng in-flight và dependency concurrency được giới hạn thế nào?
9. Lỗi/rejection có được truyền thành exceptional completion không?
10. Timeout và cancellation có tác động đến resource thật không?
11. ThreadLocal/trace context có được truyền qua executor không?
12. Test có tránh giả định thread hoặc thứ tự không được bảo đảm không?

## 17. Tổng kết

Với `CompletableFuture`, method không Async cho phép continuation chạy theo thread hoàn tất stage hoặc thread gọi completion; method Async dùng default asynchronous execution facility; method Async có Executor gửi callback đến pool do ứng dụng chọn. Ba dạng có semantics dispatch khác nhau và cần được lựa chọn theo workload.

Dùng callback không Async cho phép biến đổi nhỏ, nhanh và an toàn trên completion thread. Dùng common pool cho tác vụ ngắn, độc lập, không blocking lâu. Dùng executor riêng cho CPU-bound hoặc blocking I/O cần cô lập, đồng thời giới hạn queue và concurrency theo capacity thực của dependency.

`CompletableFuture` giúp biểu diễn dependency và ghép các bước bất đồng bộ; nó không tự quản lý toàn bộ backpressure, cancellation của I/O, persistence hay exactly-once. Một pipeline Java đáng tin cậy phải kết hợp **composition đúng, executor phù hợp, bounded execution và failure semantics rõ ràng**.
