# Giá trị tương lai và quan hệ phụ thuộc giữa tác vụ

Trong một chương trình dataflow, tác vụ có thể bắt đầu khi dữ liệu cần thiết đã sẵn sàng. Một tác vụ đọc hồ sơ khách hàng và một tác vụ kiểm tra tồn kho có thể chạy độc lập; bước tính quyết định đơn hàng chỉ được chạy sau khi cả hai hoàn tất. Ta cần biểu diễn cả kết quả chưa có lẫn quan hệ phụ thuộc giữa các bước.

Trong Java, `Future` biểu diễn một kết quả sẽ có trong tương lai. `CompletableFuture` mở rộng ý tưởng đó bằng khả năng hoàn tất thủ công, đăng ký callback và ghép nhiều bước bất đồng bộ thành một chuỗi phụ thuộc. `CompletionStage` cung cấp giao diện để mô tả các phép tính tiếp nối mà không buộc caller phụ thuộc vào cách một future được hoàn tất.

Bài thuộc chương **CompletableFuture** của module **DATAFLOW_PROGRAMMING**. Nội dung giải thích trạng thái hoàn tất, cách xây dựng đồ thị phụ thuộc, sự khác nhau giữa `thenApply`, `thenCompose`, `thenCombine`, `allOf` và `anyOf`, cách chọn executor, xử lý exception/cancellation/timeout, quy tắc thread và memory visibility, cũng như giới hạn backpressure. Ví dụ Java 17 xây một pipeline xử lý đơn hàng với hai nhánh độc lập, một bước ghép kết quả và một bước bất đồng bộ tiếp theo.

## 1. Từ Future đến CompletableFuture

Một thao tác bất đồng bộ thường trả về trước khi kết quả cuối cùng sẵn sàng. Caller cần một đối tượng đại diện cho kết quả đó để có thể:
- Kiểm tra tác vụ đã hoàn tất chưa.
- Lấy kết quả khi sẵn sàng.
- Chờ trong một khoảng thời gian.
- Nhận lỗi nếu tác vụ thất bại.
- Đăng ký bước xử lý tiếp theo mà không phải chặn thread hiện tại.

`Future<T>` cung cấp mô hình cơ bản này. Tuy nhiên, nếu chỉ có Future, caller thường phải gọi `get()` để chờ và tự tổ chức nhiều bước tiếp theo. Điều đó dễ dẫn tới code blocking và khó thể hiện một graph gồm nhiều nhánh.

`CompletableFuture<T>` vừa là Future có kết quả kiểu T, vừa là một stage có thể được hoàn tất và nối với các stage khác. Một stage có thể:
- Nhận kết quả trước đó và biến đổi nó.
- Chờ một stage khác rồi ghép kết quả.
- Chạy một tác vụ độc lập.
- Chuyển sang một stage bất đồng bộ khác.
- Chuyển lỗi thành giá trị thay thế hoặc tiếp tục truyền lỗi.

### 1.1. Future và CompletionStage

| API | Vai trò |
| --- | --- |
| `Future<T>` | Đại diện kết quả tương lai; hỗ trợ get, timeout, cancel và kiểm tra trạng thái |
| `CompletionStage<T>` | Mô tả phép tính tiếp nối sau khi một stage hoàn tất |
| `CompletableFuture<T>` | Triển khai cả Future và CompletionStage; có thể hoàn tất thủ công và ghép callback |

Khi thiết kế API thư viện, trả về `CompletionStage<T>` có thể giúp giới hạn quyền điều khiển của caller. Khi cần hoàn tất thủ công, kết hợp với executor hoặc tạo pipeline nội bộ, dùng `CompletableFuture<T>`.

### 1.2. Giá trị chưa sẵn sàng không phải null

Một future chưa hoàn tất là một trạng thái riêng. Nó không có nghĩa kết quả là null. Khi future hoàn tất bình thường, kết quả có thể là null nếu kiểu và contract cho phép; khi chưa hoàn tất, chưa có kết quả để đọc.

Phân biệt:
- Chưa hoàn tất: computation đang chạy hoặc đang chờ dependency.
- Hoàn tất với giá trị: kết quả đã sẵn sàng.
- Hoàn tất với null: computation thành công và giá trị là null.
- Hoàn tất exceptional: computation kết thúc bằng lỗi.
- Cancelled: future được hoàn tất theo trạng thái hủy.

## 2. CompletableFuture như một node trong đồ thị dataflow

Mỗi future đại diện một giá trị hoặc kết quả bất đồng bộ. Một callback tạo quan hệ phụ thuộc từ stage trước sang stage sau.

~~~mermaid
flowchart TD
    O["Order"]
    C["Load customer"]
    I["Check inventory"]
    E["Combine customer + inventory"]
    V["Validate order"]
    P["Authorize payment"]
    R["Build result"]

    O --> C
    O --> I
    C --> E
    I --> E
    E --> V
    V --> P
    P --> R
~~~

Nhánh customer và inventory độc lập nên có thể chạy song song. Node combine cần cả hai kết quả. Node payment phụ thuộc vào kết quả validate. Đây là graph phụ thuộc dữ liệu, không phải một chuỗi lệnh tuần tự.

### 2.1. Quan hệ phụ thuộc quyết định thời điểm chạy

Một stage chỉ có thể chạy khi các dependency cần thiết đã hoàn tất:
- Stage unary chờ một upstream stage.
- Stage binary chờ hai upstream stage.
- Barrier như allOf chờ toàn bộ các stage được cung cấp.
- Race như anyOf hoàn tất khi một stage bất kỳ hoàn tất.

Runtime có quyền chọn thread thực thi callback theo quy tắc của API và executor. Không nên suy luận thứ tự hoàn tất chỉ từ thứ tự đăng ký callback.

### 2.2. Data dependency và control dependency

Data dependency xảy ra khi callback cần giá trị của stage trước. Control dependency chỉ yêu cầu một stage hoàn tất trước khi chạy bước sau, không nhất thiết dùng kết quả của nó.

Ví dụ:
- `thenApply(order -> order.total())` dùng dữ liệu upstream.
- `thenRun(() -> audit())` chỉ cần upstream hoàn tất.
- `thenAccept(result -> publish(result))` dùng giá trị nhưng không tạo kết quả hữu ích mới.

Chọn đúng kiểu callback giúp graph thể hiện rõ dữ liệu nào được truyền qua cạnh.

## 3. Trạng thái và cách hoàn tất

Một CompletableFuture có thể được hoàn tất theo một trong các cách:
- Hoàn tất bình thường bằng `complete(value)`.
- Hoàn tất exceptional bằng `completeExceptionally(error)`.
- Bị hủy bằng `cancel(mayInterruptIfRunning)`.
- Hoàn tất bởi tác vụ được submit qua `supplyAsync` hoặc `runAsync`.
- Hoàn tất bởi stage phụ thuộc sau khi upstream hoàn tất.

Chỉ lần hoàn tất đầu tiên thành công mới quyết định kết quả. Nếu một thread gọi `complete(value)` trong khi thread khác gọi `completeExceptionally(error)`, chỉ một bên thắng; phương thức trả boolean để báo kết quả có được chấp nhận hay không.

~~~mermaid
stateDiagram-v2
    [*] --> Incomplete
    Incomplete --> Completed: complete(value)
    Incomplete --> Failed: completeExceptionally(error)
    Incomplete --> Cancelled: cancel()
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

### 3.1. Tạo future

`completedFuture(value)` tạo một future đã hoàn tất bình thường. `failedFuture(error)` tạo một future đã hoàn tất exceptional. `supplyAsync(supplier)` chạy supplier và hoàn tất với giá trị supplier trả về. `runAsync(runnable)` chạy tác vụ không trả kết quả và hoàn tất với Void.

~~~java
CompletableFuture<String> ready =
    CompletableFuture.completedFuture("ready");

CompletableFuture<Integer> calculated =
    CompletableFuture.supplyAsync(() -> 20 + 22);

CompletableFuture<Void> logged =
    CompletableFuture.runAsync(() -> System.out.println("started"));
~~~

Nếu supplier hoặc runnable ném exception, future tương ứng hoàn tất exceptional. Exception không được ném trực tiếp ra caller tại thời điểm gọi `supplyAsync`.

### 3.2. Hoàn tất thủ công

Có thể tạo một future rồi trao cho callback bên ngoài quyền hoàn tất:

~~~java
CompletableFuture<String> result = new CompletableFuture<>();

externalClient.fetch(value -> {
    if (value != null) {
        result.complete(value);
    } else {
        result.completeExceptionally(
            new IllegalStateException("Empty response")
        );
    }
});
~~~

Đây là cách bridge callback API cũ sang CompletionStage. Cần bảo đảm mọi đường đi đều hoàn tất future, kể cả callback lỗi, timeout hoặc cancellation. Nếu một đường đi không gọi complete, consumer có thể chờ vô hạn.

### 3.3. Complete, completeExceptionally và obtrude

`complete` và `completeExceptionally` chỉ có hiệu lực nếu future chưa hoàn tất. `obtrudeValue` và `obtrudeException` có thể ghi đè kết quả quan sát được ngay cả khi future đã hoàn tất; chúng dễ làm các dependent stage thấy kết quả không nhất quán. Chỉ dùng các phương thức obtrude trong tình huống phục hồi đặc biệt, không dùng như cách sửa lỗi thông thường.

## 4. thenApply: biến đổi một giá trị

`thenApply` nhận giá trị từ stage trước và trả về một giá trị mới:

~~~java
CompletableFuture<String> name =
    CompletableFuture.supplyAsync(() -> "  dataflow  ");

CompletableFuture<Integer> length =
    name.thenApply(String::trim)
        .thenApply(String::length);
~~~

Quan hệ kiểu:

\[
CompletionStage<T> \xrightarrow{T \to U} CompletionStage<U>
\]

Dùng `thenApply` khi callback là phép biến đổi đồng bộ, nhanh và không trả về một future khác.

Ví dụ:
- Parse JSON thành record.
- Chuẩn hóa tên.
- Tính tổng tiền từ order.
- Chọn một field từ response.
- Map entity sang DTO.

Nếu callback trả về `CompletableFuture<U>`, thenApply tạo future lồng nhau kiểu `CompletableFuture<CompletableFuture<U>>`. Trường hợp đó thường cần `thenCompose`.

## 5. thenCompose: nối một tác vụ bất đồng bộ tiếp theo

`thenCompose` dùng khi bước tiếp theo tự trả về một CompletionStage. Nó nối hai stage thành một chuỗi phụ thuộc và làm phẳng future lồng nhau.

~~~java
CompletableFuture<Customer> customer =
    CompletableFuture.supplyAsync(() -> customerRepository.find("c-42"));

CompletableFuture<List<Order>> orders =
    customer.thenCompose(c ->
        orderRepository.findByCustomerAsync(c.id())
    );
~~~

Quan hệ kiểu:

\[
CompletionStage<T> \xrightarrow{T \to CompletionStage<U>}
CompletionStage<U>
\]

Dùng `thenCompose` cho:
- Gọi service tiếp theo dựa trên ID vừa nhận.
- Đọc database sau khi xác định partition/key.
- Gọi API thanh toán sau bước validate.
- Chạy một graph con bất đồng bộ sau khi dữ liệu đầu vào sẵn sàng.

Không dùng thenApply rồi trả future lồng nhau nếu caller cần kết quả cuối cùng. Một chuỗi thenCompose thể hiện rõ dependency và giúp exception của stage con đi tiếp trong cùng graph.

## 6. thenCombine: ghép hai nhánh độc lập

`thenCombine` chờ cả hai stage hoàn tất bình thường rồi gọi hàm kết hợp hai giá trị.

~~~java
CompletableFuture<Customer> customer =
    loadCustomerAsync("customer-7");

CompletableFuture<Inventory> inventory =
    checkInventoryAsync("sku-9");

CompletableFuture<OrderContext> context =
    customer.thenCombine(
        inventory,
        OrderContext::new
    );
~~~

Hai nhánh có thể được khởi chạy độc lập trước khi combine. Nếu tạo nhánh thứ hai bên trong thenApply của nhánh thứ nhất, ta vô tình biến chúng thành tuần tự.

Dùng thenCombine khi:
- Cần customer và inventory trước khi quyết định.
- Cần profile và configuration trước khi render.
- Cần kết quả từ hai service độc lập.
- Cần ghép metadata và payload đã tải riêng.

`thenAcceptBoth` nhận cả hai giá trị nhưng không tạo kết quả mới. `runAfterBoth` chỉ chạy hành động sau khi cả hai hoàn tất, không nhận giá trị.

## 7. allOf và anyOf

### 7.1. allOf: chờ tất cả

`CompletableFuture.allOf(f1, f2, ...)` trả về một future kiểu `CompletableFuture<Void>` hoàn tất khi tất cả future đầu vào hoàn tất. Nếu một future exceptional, allOf cũng hoàn tất exceptional khi barrier hoàn tất theo semantics của nó.

allOf không tự thu thập các giá trị. Sau khi barrier hoàn tất bình thường, đọc từng future đã hoàn tất để lấy kết quả.

~~~java
List<CompletableFuture<String>> futures = ids.stream()
    .map(this::loadNameAsync)
    .toList();

CompletableFuture<List<String>> allNames =
    CompletableFuture.allOf(
        futures.toArray(CompletableFuture<?>[]::new)
    ).thenApply(ignored ->
        futures.stream()
            .map(CompletableFuture::join)
            .toList()
    );
~~~

Dùng allOf khi cần tất cả kết quả trước khi đi tiếp. Với danh sách lớn, cần giới hạn số tác vụ được tạo đồng thời; allOf tự nó không giới hạn concurrency.

### 7.2. anyOf: chờ một stage bất kỳ

`anyOf` hoàn tất khi một trong các future hoàn tất, trả về `CompletableFuture<Object>` vì các future có thể có kiểu khác nhau.

~~~java
CompletableFuture<Object> first =
    CompletableFuture.anyOf(primary, replica);
~~~

anyOf là race theo completion, không phải “first successful result”. Nếu future đầu tiên hoàn tất exceptional, anyOf có thể hoàn tất exceptional dù một future khác sau đó thành công. Nếu cần first-success semantics, phải xây logic riêng để bỏ qua lỗi và hoàn tất khi có kết quả thành công đầu tiên.

Không được mặc định các future còn lại sẽ bị hủy sau khi anyOf hoàn tất. Nếu cần dừng công việc thừa, phải quản lý cancellation và resource riêng.

## 8. Chọn callback có hoặc không có kết quả

| Phương thức | Nhận giá trị upstream | Trả giá trị mới | Mục đích |
| --- | --- | --- | --- |
| thenApply | Có | Có | Transform |
| thenAccept | Có | Void | Consume |
| thenRun | Không | Void | Chỉ chạy sau completion |
| thenCompose | Có | Stage U | Nối async stage |
| thenCombine | Hai giá trị | Có | Ghép hai nhánh |
| thenAcceptBoth | Hai giá trị | Void | Consume hai nhánh |
| runAfterBoth | Không | Void | Control dependency của hai nhánh |
| applyToEither | Một giá trị | Có | Dùng kết quả stage hoàn tất trước theo semantics |
| acceptEither | Một giá trị | Void | Consume stage thắng |
| runAfterEither | Không | Void | Chạy sau một trong hai stage |

Các phương thức Either không nên được dùng như cơ chế retry hoặc first-success nếu không xử lý rõ exceptional completion.

## 9. Synchronous và Async variants

Nhiều nhóm phương thức có hai dạng:
- `thenApply`, `thenCompose`, `thenCombine`.
- `thenApplyAsync`, `thenComposeAsync`, `thenCombineAsync`.

Với phương thức không có hậu tố Async, callback có thể chạy trên thread hoàn tất stage upstream hoặc thread đăng ký callback nếu upstream đã hoàn tất. Không dựa vào một thread cụ thể hoặc một thứ tự scheduling cụ thể.

Với Async variant:
- Không truyền executor: thường dùng default asynchronous execution facility, thường là ForkJoinPool.commonPool().
- Có truyền executor: callback được submit cho executor đó.

~~~java
ExecutorService cpuPool = Executors.newFixedThreadPool(4);

CompletableFuture<Result> result =
    loadAsync()
        .thenApplyAsync(this::parse, cpuPool)
        .thenApplyAsync(this::calculate, cpuPool);
~~~

### 9.1. Khi nào dùng Async?

Dùng Async khi:
- Callback tốn CPU và cần tách khỏi thread I/O completion.
- Callback có thể block và cần executor được quản lý riêng.
- Cần giới hạn tài nguyên bằng executor có bounded queue.
- Cần tách workload để tránh callback nặng làm chậm thread hoàn tất upstream.

Không cần thêm Async cho mọi callback. Mỗi lần submit thêm task có overhead và có thể làm graph khó quan sát. Phép map nhỏ, nhanh có thể dùng thenApply nếu thread thực thi hiện tại phù hợp.

### 9.2. Chọn executor theo loại công việc

| Công việc | Executor thường phù hợp | Lưu ý |
| --- | --- | --- |
| Blocking I/O | Dedicated I/O pool | Giới hạn số thread và connection |
| CPU-bound | Fixed pool gần số core | Tránh oversubscription |
| Callback ngắn | Inline continuation có kiểm soát | Không block completion thread |
| Workload cần isolation | Executor riêng theo dependency | Đo queue và rejection |
| Scheduled timeout | Scheduler/runtime timeout facility | Không dùng làm nơi chạy business work |

`ForkJoinPool.commonPool()` là tài nguyên dùng chung trong process. Blocking I/O hoặc callback dài có thể làm cạn worker và ảnh hưởng các tác vụ không liên quan. Với blocking I/O, nên dùng executor riêng hoặc cơ chế I/O phù hợp.

### 9.3. Executor rejection

Nếu executor đã shutdown hoặc queue đầy, submit task có thể bị reject. Với async stage, lỗi submit thường khiến dependent stage hoàn tất exceptional. Hãy xác định ai sở hữu executor, khi nào shutdown và xử lý rejection như một failure có thể quan sát.

## 10. Exception trong completion graph

Nếu một supplier hoặc callback ném exception, stage tương ứng hoàn tất exceptional. Các stage phụ thuộc bình thường không chạy callback xử lý giá trị; lỗi được truyền xuống cho tới khi có stage xử lý nó.

Ba phương thức quan trọng:

### 10.1. exceptionally

`exceptionally` nhận lỗi và trả giá trị thay thế:

~~~java
CompletableFuture<User> safeUser =
    loadUserAsync(id)
        .exceptionally(error -> User.guest());
~~~

Dùng khi có fallback hợp lệ. Không nên biến mọi lỗi thành giá trị mặc định nếu điều đó che giấu lỗi dữ liệu hoặc lỗi hệ thống.

### 10.2. handle

`handle` được gọi khi upstream thành công hoặc thất bại và có thể chuyển cả hai trường hợp thành một kết quả:

~~~java
CompletableFuture<Result> result =
    loadAsync().handle((value, error) -> {
        if (error != null) {
            return Result.failed(error.getMessage());
        }
        return Result.success(value);
    });
~~~

Đây là phép biến đổi tổng quát từ cặp (value, error) sang một kết quả mới. Nếu callback handle ném exception, stage mới cũng exceptional.

### 10.3. whenComplete

`whenComplete` quan sát kết quả để log/metric/cleanup nhưng giữ nguyên kết quả upstream nếu callback không ném lỗi:

~~~java
CompletableFuture<Response> observed =
    requestAsync()
        .whenComplete((value, error) ->
            metrics.record(value, error)
        );
~~~

Nếu callback whenComplete tự ném lỗi, dependent stage có thể hoàn tất exceptional. Callback quan sát nên ngắn, an toàn và không làm hỏng đường hoàn tất chính.

### 10.4. Bọc exception

Khi dùng `get()`, lỗi thường được bọc trong `ExecutionException`. Khi dùng `join()`, lỗi thường được bọc trong `CompletionException`. Nên unwrap cause khi log hoặc ánh xạ lỗi, nhưng giữ nguyên loại lỗi gốc để phân biệt timeout, cancellation, validation và infrastructure failure.

## 11. Cancellation và timeout

### 11.1. Cancellation

`cancel(true)` trên CompletableFuture làm future hoàn tất exceptional với CancellationException. Tham số mayInterruptIfRunning không bảo đảm interrupt computation đang chạy theo cách của một FutureTask thông thường. CompletableFuture không sở hữu trực tiếp mọi tác vụ hoặc I/O resource đứng sau nó.

Cancellation không tự động hủy mọi upstream/downstream operation. Một stage con có thể vẫn đang chạy hoặc một HTTP request có thể vẫn đang được provider xử lý. Nếu cần cancellation end-to-end:
- Giữ handle tới request/task thực tế.
- Truyền cancellation token hoặc API cancel của client.
- Khi caller hủy graph, gọi cancel cho các operation liên quan.
- Đóng resource và giải phóng permit.
- Xác định kết quả của side effect có thể đã được commit hay chưa.

### 11.2. orTimeout

`orTimeout(timeout, unit)` làm future hoàn tất exceptional bằng TimeoutException nếu không hoàn tất kịp. Phương thức trả về chính future đó, do đó timeout tác động lên đối tượng được gọi.

### 11.3. completeOnTimeout

`completeOnTimeout(value, timeout, unit)` hoàn tất future bình thường bằng giá trị fallback nếu timeout. Chỉ dùng khi fallback có nghĩa nghiệp vụ rõ. Không biến timeout thành dữ liệu thành công giả tạo.

~~~java
CompletableFuture<Profile> profile =
    loadProfileAsync(userId)
        .completeOnTimeout(Profile.unknown(), 500, TimeUnit.MILLISECONDS);
~~~

Timeout không chứng minh thao tác bên ngoài chưa xảy ra. Nếu payment provider đã xử lý nhưng response bị trễ, retry có thể lặp side effect. Dùng idempotency key và trạng thái operation để xử lý kết quả mơ hồ.

## 12. Blocking, join và deadlock/starvation

`get()` và `join()` chặn thread gọi cho tới khi future hoàn tất. Chúng hữu ích tại ranh giới đồng bộ như main method hoặc test, nhưng nếu dùng giữa các callback có thể làm mất lợi ích bất đồng bộ.

Tránh:
~~~java
CompletableFuture<Result> result =
    loadAsync().thenApply(value -> {
        Other other = loadOtherAsync(value.id()).join();
        return combine(value, other);
    });
~~~

Cách này chặn thread đang chạy callback để đợi một tác vụ khác. Nếu callback đang chạy trên pool nhỏ và mọi worker đều chờ tác vụ cần chính pool đó, hệ thống có thể starvation hoặc deadlock.

Nên dùng:
~~~java
CompletableFuture<Result> result =
    loadAsync().thenCompose(value ->
        loadOtherAsync(value.id())
            .thenApply(other -> combine(value, other))
    );
~~~

Một số quy tắc:
- Không block trong common pool nếu có thể tránh.
- Không giữ lock trong khi chờ future.
- Không gọi join/get bên trong callback chỉ để nối stage.
- Tách blocking I/O khỏi CPU executor.
- Theo dõi queue length, active threads, rejection và completion latency.
- Chỉ block ở boundary mà caller thực sự cần kết quả đồng bộ.

## 13. Memory visibility và thread safety

CompletionStage đảm bảo kết quả của stage được công bố cho dependent action theo memory-consistency rules của API. Khi một future hoàn tất, callback phụ thuộc có thể quan sát dữ liệu được ghi trước khi hoàn tất thông qua quan hệ đồng bộ tương ứng.

Tuy vậy, CompletableFuture không làm cho object mutable trở nên thread-safe. Nếu nhiều nhánh cùng sửa một ArrayList hoặc object dùng chung, vẫn có race condition.

Ưu tiên:
- Dùng immutable record/value object.
- Mỗi nhánh tạo kết quả riêng.
- Ghép dữ liệu ở thenCombine.
- Không chia sẻ mutable accumulator giữa callback song song nếu không có synchronization.
- Dùng concurrent collection/atomic primitive khi thật sự cần shared state.
- Không sửa object sau khi đã phát nó sang nhiều nhánh.

Ví dụ hai nhánh cùng nhận một mutable OrderContext rồi thay đổi field khác nhau có thể tạo kết quả không nhất quán. Thay vào đó, mỗi nhánh trả về Customer và Inventory riêng, sau đó tạo OrderContext mới tại node combine.

## 14. CompletableFuture không tự cung cấp backpressure

CompletableFuture biểu diễn một kết quả đơn lẻ. Nó không phải stream protocol và không có khái niệm demand theo số phần tử như Reactive Streams.

Nếu tạo một triệu future cùng lúc:
- Một triệu tác vụ có thể được submit.
- Queue có thể tăng rất lớn.
- Memory giữ closure, future và input.
- Downstream có thể không xử lý kịp.
- Executor có thể reject hoặc hệ thống bị OOM.

Các cách kiểm soát:
- Dùng bounded ThreadPoolExecutor với queue hữu hạn.
- Giới hạn số operation in-flight bằng Semaphore.
- Chia input thành batch/window.
- Chỉ tạo batch tiếp theo sau khi batch hiện tại hoàn tất.
- Dùng nguồn hỗ trợ pause/resume hoặc demand.
- Chuyển sang Flow/Reactive Streams khi cần stream vô hạn và backpressure end-to-end.

### 14.1. Giới hạn concurrency bằng Semaphore

Semaphore có thể giới hạn số operation đồng thời, nhưng cần giải phóng permit trong cả success và failure path. Cần tránh giữ permit khi future bị timeout nhưng I/O thực tế vẫn đang chạy; cancellation và resource lifecycle phải phối hợp để không làm leak permit hoặc vượt giới hạn thực.

### 14.2. allOf không phải backpressure

allOf chỉ chờ các future đã được tạo. Nó không điều khiển tốc độ tạo future và không làm giảm số operation in-flight. Hãy giới hạn công việc trước khi submit, không đợi đến lúc gom tất cả mới xử lý quá tải.

## 15. Context propagation và observability

Một callback có thể chạy trên thread khác với thread nhận request ban đầu. ThreadLocal chứa trace ID, security context hoặc tenant context không tự động được truyền qua mọi executor.

Nên:
- Truyền context như một tham số rõ ràng khi phù hợp.
- Dùng executor decorator để capture/restore context.
- Propagate trace/span context theo tracing library.
- Không giữ security context trong static mutable field.
- Xóa context sau callback để tránh rò rỉ giữa request.

Mỗi stage quan trọng nên có metric:
- Started/completed/failed/cancelled count.
- Queue wait và execution duration.
- In-flight count.
- Timeout/rejection count.
- Dependency latency.
- Failure category.
- Trace ID và correlation ID.

Đừng gắn ID duy nhất của từng event vào metric label có cardinality cao; dùng log/trace cho định danh chi tiết.

## 16. Java 17: pipeline xử lý đơn hàng với các nhánh phụ thuộc

Ví dụ sau minh họa:
1. Đọc customer và inventory độc lập trên I/O executor.
2. Ghép hai kết quả bằng thenCombineAsync.
3. Validate trên CPU executor.
4. Gọi payment API bất đồng bộ bằng thenComposeAsync.
5. Áp timeout và chuyển lỗi thành kết quả có cấu trúc.

~~~java
import java.util.List;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class CompletableFutureOrderPipeline {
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

    public record EnrichedOrder(
        Order order,
        Customer customer,
        Inventory inventory
    ) {}

    public record Payment(String paymentId, boolean authorized) {}

    public record Result(
        String orderId,
        String paymentId,
        boolean successful,
        String detail
    ) {}

    public interface CustomerClient {
        Customer find(String customerId);
    }

    public interface InventoryClient {
        Inventory check(List<Item> items);
    }

    public interface PaymentClient {
        CompletableFuture<Payment> authorize(EnrichedOrder order);
    }

    public static final class Pipeline {
        private final CustomerClient customerClient;
        private final InventoryClient inventoryClient;
        private final PaymentClient paymentClient;
        private final Executor ioExecutor;
        private final Executor cpuExecutor;

        public Pipeline(
                CustomerClient customerClient,
                InventoryClient inventoryClient,
                PaymentClient paymentClient,
                Executor ioExecutor,
                Executor cpuExecutor) {
            this.customerClient = Objects.requireNonNull(customerClient);
            this.inventoryClient = Objects.requireNonNull(inventoryClient);
            this.paymentClient = Objects.requireNonNull(paymentClient);
            this.ioExecutor = Objects.requireNonNull(ioExecutor);
            this.cpuExecutor = Objects.requireNonNull(cpuExecutor);
        }

        public CompletableFuture<Result> process(Order order) {
            CompletableFuture<Customer> customer =
                CompletableFuture.supplyAsync(
                    () -> customerClient.find(order.customerId()),
                    ioExecutor
                );

            CompletableFuture<Inventory> inventory =
                CompletableFuture.supplyAsync(
                    () -> inventoryClient.check(order.items()),
                    ioExecutor
                );

            CompletableFuture<EnrichedOrder> enriched =
                customer.thenCombineAsync(
                    inventory,
                    (c, i) -> new EnrichedOrder(order, c, i),
                    cpuExecutor
                );

            CompletableFuture<EnrichedOrder> validated =
                enriched.thenApplyAsync(this::validate, cpuExecutor);

            CompletableFuture<Result> result =
                validated.thenComposeAsync(
                    paymentClient::authorize,
                    ioExecutor
                ).thenApplyAsync(payment ->
                    new Result(
                        order.orderId(),
                        payment.paymentId(),
                        payment.authorized(),
                        payment.authorized() ? "authorized" : "declined"
                    ),
                    cpuExecutor
                );

            return result
                .orTimeout(3, TimeUnit.SECONDS)
                .exceptionally(error ->
                    new Result(
                        order.orderId(),
                        null,
                        false,
                        describeFailure(error)
                    )
                );
        }

        private EnrichedOrder validate(EnrichedOrder value) {
            if (!value.customer().active()) {
                throw new IllegalArgumentException("Customer is inactive");
            }
            if (!value.inventory().available()) {
                throw new IllegalStateException("Inventory unavailable");
            }
            return value;
        }
    }

    private static String describeFailure(Throwable error) {
        Throwable cause = error;
        while (cause.getCause() != null
                && (cause instanceof java.util.concurrent.CompletionException
                    || cause instanceof java.util.concurrent.ExecutionException)) {
            cause = cause.getCause();
        }
        return cause.getClass().getSimpleName() + ": " + cause.getMessage();
    }

    public static void main(String[] args) {
        ExecutorService ioPool = Executors.newFixedThreadPool(8);
        ExecutorService cpuPool = Executors.newFixedThreadPool(
            Math.max(2, Runtime.getRuntime().availableProcessors())
        );

        try {
            CustomerClient customers =
                customerId -> new Customer(customerId, true);

            InventoryClient inventory =
                items -> new Inventory(true);

            PaymentClient payments =
                order -> CompletableFuture.completedFuture(
                    new Payment("payment-42", true)
                );

            Pipeline pipeline = new Pipeline(
                customers,
                inventory,
                payments,
                ioPool,
                cpuPool
            );

            Order order = new Order(
                "order-42",
                "customer-7",
                List.of(new Item("sku-9", 2))
            );

            Result result = pipeline.process(order).join();
            System.out.println(result);
        } finally {
            ioPool.shutdown();
            cpuPool.shutdown();
        }
    }
}
~~~

### 16.1. Đọc đồ thị phụ thuộc

`customer` và `inventory` được submit độc lập. Không có dependency giữa hai nhánh nên runtime có thể thực hiện chúng song song.

`thenCombineAsync` chỉ chạy sau khi cả hai kết quả sẵn sàng. Nó tạo một `EnrichedOrder` mới thay vì để hai nhánh cùng sửa một object mutable.

`thenApplyAsync` kiểm tra điều kiện nghiệp vụ. Nếu validate ném exception, stage payment không được gọi và lỗi đi xuống result stage.

`thenComposeAsync` gọi PaymentClient và làm phẳng CompletionStage trả về. Executor điều khiển callback gọi authorize; executor không nhất thiết điều khiển thread mà payment client dùng để hoàn tất future nội bộ.

`orTimeout` đặt deadline cho result stage. `exceptionally` chuyển lỗi thành Result thất bại để caller nhận một kiểu kết quả thống nhất. Nếu nghiệp vụ cần phân biệt lỗi với kết quả declined, nên dùng Result có error code/category thay vì chỉ một chuỗi detail.

### 16.2. Giới hạn của ví dụ

- CustomerClient và InventoryClient là lời gọi đồng bộ giả lập được chạy trên I/O pool; implementation thật cần timeout và connection limit.
- PaymentClient trả về future; client phải có timeout, cancellation và idempotency policy riêng.
- Timeout của result stage không bảo đảm dừng HTTP/database request đang chạy.
- Ví dụ minh họa một đơn hàng; xử lý hàng triệu order cần bounded admission/concurrency.
- Executor được tạo ở main và đóng ở main; trong ứng dụng server, container hoặc component sở hữu pool phải quản lý lifecycle.
- `join()` chỉ dùng tại main để minh họa điểm lấy kết quả đồng bộ.

## 17. Kiểm thử completion graph

Nên kiểm tra cả kết quả và thứ tự phụ thuộc:

| Kịch bản | Kỳ vọng |
| --- | --- |
| Một supplier thành công | Dependent stage nhận đúng giá trị |
| Supplier ném exception | Lỗi truyền tới dependent stage |
| thenCompose trả future thất bại | Stage nối hoàn tất exceptional |
| Một nhánh thenCombine thất bại | Combine không tạo kết quả bình thường |
| allOf có một stage lỗi | Barrier hoàn tất exceptional |
| anyOf có stage lỗi hoàn tất trước | Race có thể thất bại dù nhánh khác thành công sau |
| Callback Async | Chạy qua executor được chỉ định |
| Executor shutdown/reject | Dependent stage phản ánh lỗi submit |
| Timeout | Future mục tiêu hoàn tất TimeoutException |
| Cancellation | Caller thấy trạng thái cancelled; operation bên ngoài cần kiểm tra riêng |
| Callback ném lỗi | Dependent stage hoàn tất exceptional |
| Callback whenComplete ném lỗi | Stage quan sát có thể trở thành exceptional |

Dùng executor controllable hoặc CompletableFuture được hoàn tất thủ công để kiểm thử thứ tự mà không dựa vào sleep. Test không nên giả định một callback không Async luôn chạy trên một thread cụ thể.

## 18. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng thenApply khi callback trả future | Tạo future lồng nhau | Dùng thenCompose |
| Khởi chạy nhánh thứ hai bên trong nhánh thứ nhất | Mất tính song song | Khởi chạy độc lập rồi thenCombine |
| Gọi join/get trong callback | Block pool, có thể starvation | Nối bằng thenCompose/thenCombine |
| Dùng common pool cho blocking I/O | Cạn worker dùng chung | Inject I/O executor riêng |
| Thêm Async cho mọi callback | Tăng scheduling overhead | Chỉ tách executor khi cần |
| Cho rằng allOf thu thập kết quả | Không có list output | Giữ danh sách future và đọc sau barrier |
| Cho rằng anyOf chọn first success | Nhánh lỗi có thể thắng | Tự cài first-success policy |
| Coi timeout là request đã dừng | Side effect vẫn có thể hoàn tất | Cancellation thực tế và idempotency |
| Cho rằng cancel(true) luôn interrupt task | I/O hoặc supplier vẫn chạy | Dùng API cancellation/token của operation |
| Coi CompletableFuture là stream có backpressure | Submit quá nhiều task | Bounded executor, semaphore hoặc Reactive Streams |
| Dùng mutable object chung giữa nhánh | Race condition | Immutable values và combine |
| Không đóng executor | Thread/resource leak | Xác định owner và shutdown lifecycle |
| Nuốt mọi lỗi bằng exceptionally | Che giấu lỗi hệ thống | Phân loại lỗi và fallback có chủ đích |

## 19. Bài tập tự luyện

**Bài 1 — Chọn phép nối.**

Một bước nhận Customer rồi gọi `loadOrdersAsync(customer.id())`. Nên dùng thenApply hay thenCompose?

*Gợi ý:* thenCompose vì callback trả về một CompletionStage.

**Bài 2 — Hai nhánh độc lập.**

Đọc profile và đọc configuration không phụ thuộc nhau. Làm thế nào để chờ cả hai rồi tạo Context?

*Gợi ý:* Khởi chạy hai future độc lập và dùng thenCombine.

**Bài 3 — allOf.**

Vì sao `allOf(f1, f2)` không trả về `List<T>`?

*Gợi ý:* API chỉ là barrier trả Void; giữ các future đầu vào và đọc kết quả sau khi barrier hoàn tất.

**Bài 4 — anyOf.**

Future A hoàn tất exceptional trước future B thành công. anyOf cho kết quả gì?

*Gợi ý:* anyOf có thể hoàn tất exceptional theo A; nó không mặc định tìm first successful result.

**Bài 5 — Executor.**

Một callback thực hiện JDBC blocking query. Có nên chạy nó trên common pool?

*Gợi ý:* Nên dùng I/O executor riêng, giới hạn concurrency và cấu hình query timeout.

**Bài 6 — Cancellation.**

Caller cancel future của pipeline nhưng HTTP request vẫn chạy. Vì sao?

*Gợi ý:* CompletableFuture không tự sở hữu/cancel mọi operation bên ngoài; cần truyền cancellation tới HTTP client và giải phóng resource.

**Bài 7 — Backpressure.**

Một source tạo 100.000 future trong một vòng lặp. allOf có ngăn queue tăng không?

*Gợi ý:* Không. allOf chỉ chờ các future đã được tạo; phải giới hạn submit bằng bounded executor, semaphore hoặc batching.

**Bài 8 — Replay và side effect.**

Một callback gửi thanh toán rồi timeout. Vì sao retry không nên tạo payment request mới với key mới?

*Gợi ý:* Provider có thể đã xử lý request đầu. Giữ idempotency key ổn định để lần retry tra lại cùng logical operation.

## Kết luận

`CompletableFuture` biểu diễn một giá trị có thể hoàn tất trong tương lai và cho phép xây dựng đồ thị phụ thuộc giữa các tác vụ. `thenApply` biến đổi một kết quả; `thenCompose` nối một stage bất đồng bộ khác; `thenCombine` ghép các nhánh độc lập; `allOf` tạo barrier chờ tất cả và `anyOf` tạo race theo lần hoàn tất đầu tiên.

Để graph vận hành ổn định, cần chọn executor theo loại công việc, tránh blocking trong callback, xử lý exception/cancellation/timeout có chủ đích, quản lý lifecycle và không chia sẻ mutable state thiếu kiểm soát. `CompletableFuture` phù hợp với các computation bất đồng bộ có kết quả hữu hạn; khi cần điều tiết một luồng dữ liệu liên tục theo demand, phải bổ sung cơ chế giới hạn concurrency hoặc dùng Reactive Streams có backpressure.
