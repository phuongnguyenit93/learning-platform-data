# Nối tác vụ bất đồng bộ bằng thenCompose

## 1. Vì sao cần thenCompose?

Trong **Dataflow Programming**, một tác vụ thường tạo ra dữ liệu đầu vào cho tác vụ tiếp theo. Với xử lý bất đồng bộ, tác vụ đầu tiên có thể trả về kết quả trong tương lai thay vì trả ngay lập tức. Tác vụ kế tiếp chỉ có thể bắt đầu khi kết quả đó sẵn sàng.

Ví dụ một luồng xử lý đơn hàng:

1. Tìm khách hàng theo ID.
2. Dùng thông tin khách hàng để tải danh sách đơn hàng.
3. Dùng danh sách đơn hàng để tải chi tiết từng đơn.
4. Tính tổng doanh thu và trả kết quả.

Nếu mỗi thao tác trả về CompletableFuture, ta cần nối các tác vụ theo dependency mà không chặn thread để chờ kết quả.

**thenCompose** dùng để nối một tác vụ bất đồng bộ vào tác vụ trước đó và làm phẳng kết quả future lồng nhau. Nó giúp biểu diễn dependency chain thành một pipeline rõ ràng.

```mermaid
flowchart LR
    A["findCustomer(id)"] -->|"Customer"| B["loadOrders(customer)"]
    B -->|"List<Order>"| C["loadDetails(orders)"]
    C -->|"Details"| D["calculateSummary(details)"]
```

Mỗi bước chỉ bắt đầu khi dữ liệu của bước trước đã có. Các bước độc lập có thể chạy song song; các bước phụ thuộc cần được nối bằng thenCompose.

## 2. thenApply và thenCompose khác nhau thế nào?

Hai method đều tạo stage tiếp theo khi stage hiện tại hoàn tất, nhưng kiểu kết quả khác nhau:

| Method | Hàm callback | Kiểu kết quả |
| --- | --- | --- |
| thenApply | T -> U | CompletableFuture<U> |
| thenCompose | T -> CompletionStage<U> | CompletableFuture<U> |

thenApply phù hợp khi callback tính ra một giá trị đồng bộ. thenCompose phù hợp khi callback khởi chạy hoặc trả về một tác vụ bất đồng bộ khác.

### 2.1. thenApply với kết quả đồng bộ

```java
CompletableFuture<String> nameFuture = loadUserAsync(42)
        .thenApply(User::name);
```

loadUserAsync trả CompletableFuture<User>. Khi User sẵn sàng, thenApply gọi User::name và tạo một CompletableFuture<String>.

### 2.2. thenApply tạo future lồng nhau

Giả sử loadOrdersAsync nhận Customer và trả CompletableFuture<List<Order>>:

```java
CompletableFuture<CompletableFuture<List<Order>>> nested =
        loadCustomerAsync(42)
                .thenApply(customer -> loadOrdersAsync(customer));
```

Kiểu kết quả là future chứa một future. Future ngoài hoàn tất khi callback đã trả về future trong; nó không tự chờ kết quả danh sách đơn hàng của future trong.

### 2.3. thenCompose làm phẳng future

```java
CompletableFuture<List<Order>> orders =
        loadCustomerAsync(42)
                .thenCompose(customer -> loadOrdersAsync(customer));
```

thenCompose nối stage được callback trả về vào pipeline hiện tại. Kết quả là một CompletableFuture<List<Order>>, đại diện cho cả chuỗi công việc.

```mermaid
flowchart TB
    A["CompletableFuture<Customer>"] --> B["thenApply"]
    B --> C["CompletableFuture<CompletableFuture<List<Order>>>" ]
    A --> D["thenCompose"]
    D --> E["CompletableFuture<List<Order>>"]
```

Hãy nhớ:

- thenApply: biến đổi giá trị T thành U.
- thenCompose: biến đổi giá trị T thành một stage U khác và nối stage đó vào chuỗi.

## 3. Chữ ký và cách hoạt động

Về ý nghĩa, thenCompose nhận một hàm:

```java
Function<? super T, ? extends CompletionStage<U>>
```

Và trả về một CompletableFuture<U> khi gọi trên CompletableFuture. Callback nhận kết quả T của stage trước và trả về CompletionStage<U> tiếp theo.

Có thể hình dung:

```text
source: CompletableFuture<T>
function: T -> CompletionStage<U>

result = source.thenCompose(function)

result completes when:
  - source completed successfully,
  - function produced the next stage,
  - the next stage completed.
```

Nếu source hoàn tất bình thường, callback được gọi. Nếu callback trả về stage hợp lệ, stage kết quả sẽ theo dõi completion của stage đó.

Nếu source hoàn tất exceptionally, callback không được gọi; lỗi được truyền sang stage kết quả. Nếu callback ném exception hoặc trả về null, stage kết quả hoàn tất exceptionally.

## 4. Nối chuỗi nhiều tác vụ phụ thuộc

Ví dụ:

```java
CompletableFuture<Receipt> receiptFuture =
        findCustomerAsync(customerId)
                .thenCompose(customer ->
                        loadCartAsync(customer.id()))
                .thenCompose(cart ->
                        calculatePriceAsync(cart))
                .thenCompose(price ->
                        createReceiptAsync(price));
```

Luồng dependency:

1. findCustomerAsync trả Customer.
2. loadCartAsync cần customer.id().
3. calculatePriceAsync cần Cart.
4. createReceiptAsync cần Price.

Mỗi callback trả về một CompletionStage. thenCompose làm phẳng các stage để kết quả cuối cùng chỉ còn CompletableFuture<Receipt>.

### 4.1. Không cần gọi get() hoặc join() giữa các bước

Một cách viết dễ gây blocking:

```java
Receipt receipt = createReceiptAsync(
        calculatePriceAsync(
                loadCartAsync(
                        findCustomerAsync(customerId).join()
                ).join()
        ).join()
).join();
```

Code này chặn thread ở mỗi join và làm mất lợi ích của pipeline bất đồng bộ. Nó cũng có thể gây starvation nếu được chạy trên executor có ít thread và các tác vụ cần chính executor đó để hoàn tất.

Dùng thenCompose để nối dependency mà không chặn:

```java
CompletableFuture<Receipt> receiptFuture =
        findCustomerAsync(customerId)
                .thenCompose(customer -> loadCartAsync(customer.id()))
                .thenCompose(this::calculatePriceAsync)
                .thenCompose(this::createReceiptAsync);
```

Chỉ gọi get()/join() ở ranh giới thật sự cần kết quả đồng bộ, chẳng hạn trong main của ứng dụng nhỏ hoặc trong test có kiểm soát.

## 5. Phân biệt dependency chain và tác vụ độc lập

thenCompose biểu diễn bước sau phụ thuộc kết quả bước trước. Nếu hai tác vụ không phụ thuộc nhau, không nên nối chúng tuần tự chỉ để chờ.

Ví dụ cần tải hồ sơ khách hàng và danh mục sản phẩm độc lập:

```java
CompletableFuture<Customer> customerFuture =
        loadCustomerAsync(customerId);
CompletableFuture<Catalog> catalogFuture =
        loadCatalogAsync();

CompletableFuture<PageData> pageFuture =
        customerFuture.thenCombine(
                catalogFuture,
                PageData::new
        );
```

Hai tác vụ bắt đầu độc lập. thenCombine đợi cả hai thành công rồi kết hợp hai kết quả.

| Tình huống | Method phù hợp |
| --- | --- |
| Bước B cần kết quả của A và B là async | thenCompose |
| Bước B tính giá trị đồng bộ từ kết quả A | thenApply |
| A và B độc lập, cần ghép hai kết quả | thenCombine |
| Chỉ cần chạy hành động khi A hoàn tất | thenAccept hoặc thenRun |
| Chờ nhiều future hoàn tất | allOf |

### 5.1. thenCompose không tự tạo song song

Chuỗi A -> B -> C vẫn tuần tự theo dependency. thenCompose không tự tạo thêm thread hay tăng parallelism; nó chỉ nối stage tiếp theo khi stage trước có kết quả.

Muốn chạy nhánh độc lập song song, hãy khởi tạo các future riêng trước rồi ghép bằng thenCombine/allOf.

## 6. Nối một tác vụ có điều kiện

Một kết quả có thể quyết định tác vụ bất đồng bộ tiếp theo:

```java
CompletableFuture<AccountStatus> statusFuture =
        loadAccountAsync(accountId)
                .thenCompose(account -> {
                    if (account.isActive()) {
                        return verifyAccountAsync(account);
                    }
                    return CompletableFuture.completedFuture(
                            AccountStatus.INACTIVE
                    );
                });
```

Cả hai nhánh đều trả CompletionStage<AccountStatus>, vì vậy thenCompose có thể nối chúng thành một kết quả thống nhất.

### 6.1. completedFuture cho kết quả có sẵn

Khi một nhánh đã có kết quả đồng bộ, dùng completedFuture để giữ cùng kiểu:

```java
return CompletableFuture.completedFuture(AccountStatus.INACTIVE);
```

Không cần tạo executor hay task mới chỉ để bọc một giá trị đã có.

### 6.2. failedFuture cho nhánh lỗi có chủ đích

Java 9+ cung cấp failedFuture:

```java
return CompletableFuture.failedFuture(
        new IllegalStateException("Account is blocked")
);
```

Nhánh này trả một future đã hoàn tất exceptionally. Lỗi sẽ đi theo pipeline và có thể được xử lý ở stage sau.

## 7. thenCompose và thenComposeAsync

CompletableFuture có các biến thể:

- thenCompose
- thenComposeAsync
- thenComposeAsync với Executor tường minh

### 7.1. thenCompose

Callback không có yêu cầu async scheduling riêng. Nó có thể chạy trên thread hoàn tất stage trước hoặc thread gọi method nếu stage đã hoàn tất tại thời điểm đăng ký continuation.

Vì vậy, không nên giả định callback luôn chạy trên một thread cố định.

### 7.2. thenComposeAsync

Callback được submit để chạy bất đồng bộ, thường qua default asynchronous execution facility của CompletableFuture, phổ biến là ForkJoinPool.commonPool().

```java
CompletableFuture<Order> orderFuture =
        customerFuture.thenComposeAsync(
                customer -> loadOrderAsync(customer.id())
        );
```

### 7.3. thenComposeAsync với Executor riêng

Có thể chỉ định executor:

```java
CompletableFuture<Report> reportFuture =
        sourceFuture.thenComposeAsync(
                this::buildReportAsync,
                ioExecutor
        );
```

Điều này hữu ích khi muốn tách workload I/O, CPU hoặc tác vụ blocking. Ví dụ:

| Executor | Công việc phù hợp |
| --- | --- |
| CPU pool | Parse, transform, tính toán CPU-bound. |
| I/O pool | Adapter gọi service/database bất đồng bộ hoặc wrapper blocking có giới hạn. |
| Scheduler riêng | Timer, deadline hoặc công việc định kỳ. |
| Event loop | Callback ngắn, không blocking trong reactive runtime. |

Đừng đưa tác vụ blocking dài vào event loop hoặc common pool một cách tùy tiện.

### 7.4. thenComposeAsync không bảo đảm toàn bộ tác vụ con chạy trên executor đó

Executor chỉ quyết định nơi callback được submit. Nếu callback gọi một client async trả về future do client quản lý, phần I/O và completion có thể diễn ra trên thread khác. Cần phân biệt thread chạy callback với thread hoàn tất stage được trả về.

## 8. Error propagation qua thenCompose

Lỗi có thể xuất hiện ở nhiều vị trí:

1. Source future hoàn tất exceptionally.
2. Callback trong thenCompose ném exception.
3. Callback trả về một stage hoàn tất exceptionally.
4. Tác vụ downstream thất bại sau một số bước.

Các lỗi này đều làm stage kết quả hoàn tất exceptionally, trừ khi có bước xử lý lỗi và khôi phục.

```mermaid
flowchart TB
    A["Source future"] --> D{"Completed normally?"}
    D -->|"No"| E["Propagate failure"]
    D -->|"Yes"| F["Invoke thenCompose callback"]
    F --> G{"Callback returned stage?"}
    G -->|"Throws / null"| E
    G -->|"Valid stage"| H["Wait for returned stage"]
    H --> I{"Stage success?"}
    I -->|"No"| E
    I -->|"Yes"| O["Complete composed future"]
```

### 8.1. Source lỗi thì callback không chạy

```java
CompletableFuture<Result> result =
        failedSource()
                .thenCompose(value -> nextAsync(value));
```

Nếu failedSource đã lỗi, nextAsync không được gọi. result mang exceptional completion từ source.

### 8.2. Callback ném exception

```java
CompletableFuture<Result> result =
        source.thenCompose(value -> {
            if (value == null) {
                throw new IllegalArgumentException("value is null");
            }
            return nextAsync(value);
        });
```

Exception được bắt bởi cơ chế completion và làm result hoàn tất exceptionally. Không cần tự bọc callback trong try/catch nếu chỉ muốn truyền lỗi ra ngoài.

### 8.3. Future được trả về thất bại

```java
CompletableFuture<Result> result =
        source.thenCompose(value ->
                CompletableFuture.failedFuture(
                        new IllegalStateException("Downstream failed")
                )
        );
```

Lỗi của stage con truyền qua stage được compose.

## 9. Xử lý lỗi: exceptionally, handle và whenComplete

Ba method có mục đích khác nhau:

| Method | Vai trò | Kết quả |
| --- | --- | --- |
| exceptionally | Khôi phục bằng giá trị thay thế khi lỗi. | Giá trị bình thường nếu handler thành công. |
| handle | Xử lý cả kết quả thành công và lỗi. | Tạo giá trị mới. |
| whenComplete | Quan sát kết quả/lỗi, thường để log hoặc metric. | Giữ nguyên kết quả/lỗi nếu observer không ném lỗi. |

### 9.1. exceptionally

```java
CompletableFuture<Profile> profile =
        loadProfileAsync(userId)
                .exceptionally(error -> Profile.unavailable());
```

Nếu loadProfileAsync lỗi, exceptionally trả fallback Profile. Vì lỗi đã được khôi phục, các stage sau có thể tiếp tục như thành công.

### 9.2. handle

```java
CompletableFuture<ApiResult> result =
        loadDataAsync()
                .handle((data, error) -> {
                    if (error != null) {
                        return ApiResult.failure(unwrap(error));
                    }
                    return ApiResult.success(data);
                });
```

handle được gọi với kết quả hoặc lỗi. Nó hữu ích khi cần chuyển cả hai trạng thái thành một kiểu kết quả nghiệp vụ.

### 9.3. whenComplete

```java
CompletableFuture<Data> observed =
        loadDataAsync()
                .whenComplete((data, error) -> {
                    if (error != null) {
                        logFailure(error);
                    } else {
                        recordSuccess(data);
                    }
                });
```

whenComplete phù hợp cho observability. Nếu callback whenComplete tự ném exception, stage trả về có thể hoàn tất exceptionally. Observer nên ngắn, không blocking và tránh tạo thêm lỗi ngoài ý muốn.

### 9.4. Chọn đúng vị trí xử lý lỗi

Nếu lỗi cần chặn toàn bộ pipeline, đừng khôi phục quá sớm bằng fallback. Nếu chỉ một nhánh phụ có thể suy giảm, có thể đặt exceptionally ngay sau nhánh đó để các nhánh chính tiếp tục.

## 10. Kết hợp thenCompose với thenCombine và allOf

Một dataflow thực tế thường vừa có dependency chain vừa có các nhánh độc lập:

```mermaid
flowchart TB
    S["Load customer"] --> A["Load orders"]
    S --> B["Load preferences"]
    A --> C["Calculate order summary"]
    C --> D["thenCombine"]
    B --> D
    D --> O["Build customer dashboard"]
```

Ví dụ:

```java
CompletableFuture<Dashboard> dashboard =
        loadCustomerAsync(id)
                .thenCompose(customer -> {
                    CompletableFuture<OrderSummary> summary =
                            loadOrdersAsync(customer.id())
                                    .thenApply(this::summarize);
                    CompletableFuture<Preferences> preferences =
                            loadPreferencesAsync(customer.id());

                    return summary.thenCombine(
                            preferences,
                            (s, p) -> new Dashboard(customer, s, p)
                    );
                });
```

Customer là dependency chung. Sau khi có Customer, hai nhánh orders và preferences có thể chạy độc lập; thenCombine ghép kết quả.

### 10.1. allOf chờ nhiều future

allOf trả CompletableFuture<Void>. Nó không tự thu thập giá trị của từng future:

```java
CompletableFuture<User> user = loadUserAsync(id);
CompletableFuture<List<Order>> orders = loadOrdersAsync(id);
CompletableFuture<Settings> settings = loadSettingsAsync(id);

CompletableFuture<Dashboard> dashboard =
        CompletableFuture.allOf(user, orders, settings)
                .thenApply(ignored -> new Dashboard(
                        user.join(),
                        orders.join(),
                        settings.join()
                ));
```

join ở đây được gọi sau khi allOf hoàn tất; các future đầu vào đã hoàn tất nên không phải chờ blocking thêm. Dù vậy, với hai nhánh nên dùng thenCombine thường gọn hơn. Với danh sách future động, allOf hữu ích để chờ toàn bộ rồi mới thu thập.

### 10.2. Một future lỗi trong allOf

Nếu một future thành phần lỗi, allOf hoàn tất exceptionally. Khi đó thenApply phía sau không chạy. Nếu cần giữ kết quả thành công của các nhánh còn lại, hãy chuyển từng nhánh thành kiểu kết quả chứa success/failure trước khi gọi allOf.

## 11. Nối tác vụ theo từng phần tử trong một danh sách

Giả sử có danh sách ID và cần gọi async service cho từng ID:

```java
List<CompletableFuture<Profile>> futures = ids.stream()
        .map(this::loadProfileAsync)
        .toList();

CompletableFuture<List<Profile>> profiles =
        CompletableFuture.allOf(
                futures.toArray(CompletableFuture[]::new)
        ).thenApply(ignored ->
                futures.stream()
                        .map(CompletableFuture::join)
                        .toList()
        );
```

Mỗi profile được tải độc lập. allOf đợi tất cả hoàn tất; sau đó join lấy các giá trị đã sẵn sàng.

### 11.1. Giới hạn concurrency

Ví dụ trên khởi chạy tất cả request cùng lúc. Nếu danh sách có hàng trăm nghìn phần tử, số request in-flight có thể quá lớn, gây quá tải service, socket hoặc memory.

CompletableFuture không tự cung cấp backpressure cho một nguồn vô hạn. Cần giới hạn concurrency bằng semaphore, bounded executor, batching hoặc dùng Reactive Streams khi cần demand-based flow control.

### 11.2. Không tạo một future cho mọi phần tử nếu không cần

Với input lớn, hãy xử lý theo batch hoặc giới hạn số tác vụ đang hoạt động. Cần cân bằng throughput, latency và giới hạn của downstream dependency.

## 12. Timeout và deadline

Một stage có thể không hoàn tất vì remote service chậm hoặc bị treo. Java 9+ cung cấp:

- orTimeout: hoàn tất future exceptionally bằng TimeoutException nếu quá hạn.
- completeOnTimeout: hoàn tất future bằng giá trị mặc định nếu quá hạn.

```java
CompletableFuture<Profile> profile =
        loadProfileAsync(userId)
                .orTimeout(2, TimeUnit.SECONDS);

CompletableFuture<Profile> fallbackProfile =
        loadProfileAsync(userId)
                .completeOnTimeout(
                        Profile.unavailable(),
                        2,
                        TimeUnit.SECONDS
                );
```

Hai method này thay đổi trạng thái của CompletableFuture mà chúng được gọi trên. Nếu cùng một future được chia sẻ cho nhiều consumer, việc đặt timeout ở một consumer có thể ảnh hưởng consumer khác. Có thể tạo dependent/copy stage riêng trước khi áp dụng timeout cho một nhánh.

### 12.1. Deadline xuyên suốt pipeline

Nếu mỗi bước đặt timeout 2 giây, chuỗi 5 bước có thể kéo dài gần 10 giây. Với deadline tổng thể, truyền thời điểm hết hạn hoặc remaining budget qua các bước và tính timeout còn lại.

### 12.2. Timeout không nhất thiết dừng I/O bên dưới

CompletableFuture được hoàn tất timeout không đồng nghĩa socket request hoặc database query đã bị hủy. Cần API cancellation của client, request timeout ở tầng transport hoặc cancellation token riêng.

## 13. Cancellation và vòng đời tác vụ con

CompletableFuture hỗ trợ cancel, nhưng cancellation của stage không tự động bảo đảm dừng mọi công việc upstream/downstream.

```java
CompletableFuture<Report> report =
        loadInputAsync()
                .thenCompose(this::generateReportAsync);

report.cancel(true);
```

Lệnh trên đánh dấu report bị hủy. Nó không bảo đảm tác vụ I/O bên trong generateReportAsync hoặc source đã dừng. Tác vụ con phải hỗ trợ cancellation qua client API hoặc cơ chế riêng.

Khi thiết kế adapter, hãy xác định:

- Ai sở hữu future nguồn và future con?
- Hủy stage nào thì có cần hủy request nào?
- Nếu stage đã commit side effect, cancellation có thể đảo ngược không?
- Tài nguyên nào cần đóng?
- Có cần truyền cancellation token qua toàn pipeline không?

Cancellation là một phần của execution contract, không chỉ là một cờ boolean.

## 14. Retry một tác vụ bất đồng bộ

Retry có thể được biểu diễn bằng hàm trả về future mới:

```java
CompletableFuture<Response> callWithRetry(int attempt) {
    return callRemoteAsync()
            .exceptionallyCompose(error -> {
                if (attempt >= 3 || !isTransient(error)) {
                    return CompletableFuture.failedFuture(error);
                }
                return delayAsync(backoff(attempt))
                        .thenCompose(ignored ->
                                callWithRetry(attempt + 1));
            });
}
```

exceptionallyCompose có từ Java 12, cho phép recovery bằng một CompletionStage khác. Nếu dùng Java 9 hoặc 11, có thể triển khai tương đương bằng handle/thenCompose hoặc helper riêng.

### 14.1. Retry chỉ dành cho lỗi phù hợp

Không retry vô hạn với lỗi validation, authorization hoặc payload sai. Chỉ retry lỗi transient như timeout, connection reset hoặc rate limit theo policy.

### 14.2. Backoff và jitter

Khoảng chờ có thể tăng theo exponential backoff và thêm jitter để tránh nhiều client retry cùng lúc. Cần giới hạn số lần retry, tổng thời gian và tôn trọng Retry-After nếu remote API cung cấp.

### 14.3. Idempotency khi retry

Nếu remote call tạo thanh toán, đơn hàng hoặc notification, retry có thể tạo side effect trùng. Dùng idempotency key ổn định qua mọi lần thử hoặc cơ chế dedup ở server.

## 15. Thread execution và tránh blocking

CompletableFuture tách dependency completion khỏi thread cụ thể, nhưng callback vẫn chạy trên một thread nào đó. Chọn executor sai có thể làm nghẽn pipeline.

Nguyên tắc:

- Callback không async nên ngắn và không blocking.
- CPU-bound work dùng executor CPU có giới hạn phù hợp.
- Blocking I/O cần executor riêng có giới hạn hoặc API I/O bất đồng bộ thật.
- Không dùng common pool làm nơi chứa mọi loại workload.
- Không gọi join/get trong callback nếu stage đó phụ thuộc vào công việc cần cùng executor.

### 15.1. Tránh deadlock/starvation

Giả sử executor chỉ có một thread. Callback chạy trên thread đó, gọi join() để chờ future khác; future kia cũng cần chính executor đó để chạy. Thread duy nhất đang bị chặn, nên future không thể hoàn tất.

Thay join bằng thenCompose/thenCombine để runtime tiếp tục pipeline khi dependency hoàn tất mà không giữ thread chờ.

### 15.2. Đặt executor ở đúng ranh giới

Không cần thêm thenComposeAsync ở mọi bước. Mỗi lần submit async có overhead và có thể làm mất locality. Dùng async variant khi cần đổi execution context hoặc tránh callback nặng chạy trên completion thread.

## 16. Truyền context qua async boundary

Trong ứng dụng server, một request thường có:

- Trace ID.
- Correlation ID.
- Tenant ID.
- Security/authentication context.
- Logging MDC.

Thread-local context không tự động được truyền qua mọi async boundary. Nếu callback chạy trên thread khác, MDC hoặc security context có thể biến mất hoặc mang nhầm giá trị.

Giải pháp:

- Đưa context cần thiết thành dữ liệu tường minh trong request object.
- Dùng executor wrapper để capture/restore context.
- Dùng tracing instrumentation tương thích với CompletableFuture.
- Dọn ThreadLocal sau callback để tránh rò rỉ giữa các request.

Không dựa vào giả định callback sẽ chạy trên cùng thread với caller.

## 17. thenCompose trong dataflow graph

Một graph logic có thể biểu diễn dependency chain:

```mermaid
flowchart TB
    A["Load customer"] --> B["Load orders"]
    B --> C["Enrich order data"]
    C --> D["Calculate total"]
    D --> E["Write result"]
```

Trong Java, mỗi operator async có thể trả CompletionStage. Adapter dùng thenCompose để nối output stage của node trước vào input stage của node sau.

Với graph có nhánh:

```mermaid
flowchart TB
    A["Load customer"] --> B["Load orders"]
    A --> C["Load preferences"]
    B --> D["Combine"]
    C --> D
    D --> E["Build dashboard"]
```

Adapter dùng thenCompose cho dependency sau customer và thenCombine cho hai nhánh độc lập. Đây là cách ánh xạ logical dependency thành CompletionStage pipeline.

### 17.1. thenCompose không thay thế scheduler của dataflow engine

thenCompose giúp nối stage trong một JVM. Nó không tự quản lý partition, distributed exchange, checkpoint, keyed state hoặc backpressure cho stream vô hạn. Những khả năng đó cần runtime/engine riêng.

## 18. Ví dụ Java 17: xử lý đơn hàng qua nhiều async service

Ví dụ sau thể hiện ba dependency bất đồng bộ: tải khách hàng, tải đơn hàng và lấy chính sách giá. Sau đó tính tổng và tạo báo cáo.

Mã **Java 17+**, lưu thành **ThenComposePipelineDemo.java**:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

public final class ThenComposePipelineDemo {
    record Customer(String id, String tier) {}
    record Order(String id, long amountCents) {}
    record PricePolicy(int discountPercent) {}
    record Report(String customerId, long totalCents) {}
    record OrderContext(List<Order> orders, PricePolicy policy) {}

    interface CustomerService {
        CompletionStage<Customer> find(String customerId);
    }

    interface OrderService {
        CompletionStage<List<Order>> findByCustomer(String customerId);
    }

    interface PolicyService {
        CompletionStage<PricePolicy> findForTier(String tier);
    }

    private final CustomerService customers;
    private final OrderService orders;
    private final PolicyService policies;
    private final Executor cpuExecutor;

    public ThenComposePipelineDemo(
            CustomerService customers,
            OrderService orders,
            PolicyService policies,
            Executor cpuExecutor) {
        this.customers = customers;
        this.orders = orders;
        this.policies = policies;
        this.cpuExecutor = cpuExecutor;
    }

    public CompletableFuture<Report> buildReport(String customerId) {
        return customers.find(customerId)
                .thenCompose(customer ->
                        orders.findByCustomer(customer.id())
                                .thenCombine(
                                        policies.findForTier(customer.tier()),
                                        OrderContext::new
                                )
                )
                .thenApplyAsync(context -> {
                    long gross = context.orders().stream()
                            .mapToLong(Order::amountCents)
                            .sum();
                    long net = gross
                            * (100L - context.policy().discountPercent()) / 100L;
                    return new Report(customerId, net);
                }, cpuExecutor)
                .toCompletableFuture();
    }
}
```

Luồng xử lý:

1. Tìm Customer bằng customerId.
2. Khi Customer sẵn sàng, tải orders và policy theo tier.
3. Hai tác vụ tải orders/policy độc lập nên được ghép bằng thenCombine.
4. Khi cả hai hoàn tất, tính gross/net trên cpuExecutor.
5. Trả CompletableFuture<Report>.

### 18.1. Dùng record trung gian để giữ kiểu an toàn

Ví dụ trên dùng record OrderContext để ghép hai nhánh. Cấu trúc này giữ kiểu dữ liệu an toàn ở compile time, thay vì dùng Object[] rồi ép kiểu:

```java
record OrderContext(List<Order> orders, PricePolicy policy) {}

CompletionStage<OrderContext> context =
        orders.findByCustomer(customer.id())
                .thenCombine(
                        policies.findForTier(customer.tier()),
                        OrderContext::new
                );
```

Trong code production, kiểu trung gian có tên giúp compiler kiểm tra kiểu và làm pipeline dễ đọc hơn.

### 18.2. Nối tiếp tác vụ phụ thuộc bằng thenCompose

Nếu bước tạo invoice cần Report:

```java
CompletableFuture<Invoice> invoice =
        buildReport(customerId)
                .thenCompose(report -> invoiceService.createAsync(report));
```

Kết quả là CompletableFuture<Invoice>, không phải CompletableFuture<CompletableFuture<Invoice>>.

## 19. Kiểm thử pipeline thenCompose

Không nên chỉ test happy path. Cần kiểm tra:

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Source hoàn tất thành công | Callback được gọi và stage con được nối. |
| Source lỗi | Callback downstream không chạy; lỗi được truyền. |
| Callback ném exception | Result stage hoàn tất exceptionally. |
| Stage con lỗi | Lỗi đi tới stage cuối. |
| Stage con hoàn tất ngay | Pipeline vẫn trả kết quả đúng. |
| Stage con hoàn tất trễ | Stage cuối chỉ hoàn tất sau dependency. |
| Cancellation | Hành vi hủy đúng contract của ứng dụng. |
| Timeout | Deadline được áp dụng đúng phạm vi. |
| Nhiều nhánh | thenCombine/allOf ghép đúng và xử lý lỗi rõ ràng. |

### 19.1. Test không cần sleep tùy tiện

Dùng CompletableFuture được điều khiển trong test:

```java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<Integer> result =
        source.thenCompose(value -> asyncLength(value));

source.complete("dataflow");

assertEquals(8, result.join());
```

Với kiểm thử thứ tự, có thể dùng hai future thủ công để quyết định thời điểm hoàn tất. Tránh Thread.sleep vì test dễ flaky và chạy chậm.

### 19.2. Test exceptional completion

Tạo source bằng failedFuture hoặc gọi completeExceptionally rồi xác minh stage cuối lỗi đúng kiểu. Khi kiểm tra exception qua join, chú ý lỗi thường được bọc trong CompletionException; có thể cần kiểm tra cause.

## 20. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng thenApply cho callback trả future | Tạo CompletableFuture lồng nhau. | Dùng thenCompose để flatten. |
| Gọi join/get giữa các bước | Chặn thread và phá pipeline async. | Nối bằng thenCompose/thenCombine. |
| Dùng thenCompose cho hai tác vụ độc lập | Chạy tuần tự không cần thiết. | Khởi chạy riêng rồi thenCombine/allOf. |
| Nghĩ thenCompose tự tạo thread | Hiểu sai scheduling. | Chọn async variant/executor khi cần. |
| Callback blocking trên event loop | Làm nghẽn các callback khác. | Dùng API async hoặc executor blocking riêng. |
| Dùng common pool cho mọi workload | CPU/I/O cạnh tranh và starvation. | Tách executor theo loại công việc. |
| Không xử lý lỗi stage con | Pipeline cuối thất bại ngoài dự kiến. | Đặt exceptionally/handle đúng ranh giới. |
| Khôi phục lỗi quá sớm | Lỗi bị che thành fallback và downstream tiếp tục sai. | Chỉ fallback khi nghiệp vụ chấp nhận. |
| Giả định cancel dừng I/O | Request bên dưới vẫn chạy. | Dùng cancellation API của client. |
| Đặt timeout trên future chia sẻ | Consumer khác cũng bị ảnh hưởng. | Tạo dependent/copy stage riêng. |
| Tạo quá nhiều future cùng lúc | Quá tải service và memory. | Giới hạn concurrency/batch/backpressure. |
| Không truyền tracing/security context | Mất trace hoặc sai context. | Capture/propagate context qua executor. |

## 21. Quy trình thiết kế chuỗi tác vụ bất đồng bộ

### Bước 1 — Vẽ dependency graph

Xác định tác vụ nào cần output của tác vụ nào. Phân biệt chuỗi phụ thuộc và các nhánh độc lập.

### Bước 2 — Chuẩn hóa kiểu trả về

Cho các API bất đồng bộ trả CompletionStage<T> hoặc CompletableFuture<T> nhất quán. Tránh trộn API blocking và async mà không có adapter rõ ràng.

### Bước 3 — Dùng thenCompose cho dependency async

Nếu callback nhận T và trả CompletionStage<U>, dùng thenCompose để tạo stage phẳng.

### Bước 4 — Dùng thenApply cho transform đồng bộ

Nếu callback nhận T và trả U ngay, dùng thenApply. Đừng bọc giá trị đồng bộ trong future nếu không cần.

### Bước 5 — Ghép nhánh độc lập

Khởi chạy các tác vụ độc lập và dùng thenCombine/allOf để ghép. Kiểm soát số request in-flight.

### Bước 6 — Chọn execution context

Dùng thenComposeAsync với executor tường minh khi callback cần CPU pool hoặc blocking I/O pool. Giữ callback non-async ngắn.

### Bước 7 — Định nghĩa lỗi và timeout

Quy định lỗi nào fail toàn pipeline, lỗi nào có fallback, timeout tổng thể và retry policy.

### Bước 8 — Định nghĩa cancellation và idempotency

Xác định tác vụ con có thể hủy ra sao và side effect có an toàn khi retry không.

### Bước 9 — Truyền context và quan sát

Giữ trace/correlation ID, đo latency từng stage, lỗi, timeout, retry và số future in-flight.

### Bước 10 — Kiểm thử completion order

Test source success/failure, stage con hoàn tất trễ, cancellation, timeout và nhiều cách hoàn tất nhánh độc lập.

## 22. Bài tập tự đánh giá

**Bài A — thenApply hay thenCompose?** Một callback nhận User và gọi loadOrdersAsync trả CompletableFuture<List<Order>>. Nên dùng method nào?

**Gợi ý:** thenCompose, vì callback trả về một CompletionStage khác cần được nối vào pipeline.

**Bài B — Kiểu kết quả.** Nếu source là CompletableFuture<User>, callback trả CompletableFuture<List<Order>>. thenApply tạo kiểu gì?

**Gợi ý:** CompletableFuture<CompletableFuture<List<Order>>>.

**Bài C — Flattening.** thenCompose trả kiểu nào trong ví dụ trên?

**Gợi ý:** CompletableFuture<List<Order>>.

**Bài D — Dependency.** Tải đơn hàng cần Customer; tải preferences cũng cần Customer nhưng hai request độc lập. Nên phối hợp thế nào?

**Gợi ý:** thenCompose sau bước tải Customer, khởi chạy cả hai future rồi thenCombine kết quả.

**Bài E — Executor.** Vì sao callback blocking không nên chạy trên event loop?

**Gợi ý:** Nó giữ thread event loop và ngăn callback khác được xử lý, làm tăng latency hoặc gây nghẽn.

**Bài F — Error propagation.** Nếu future trả về từ callback thenCompose hoàn tất exceptionally thì kết quả cuối thế nào?

**Gợi ý:** Exceptional completion được truyền tới composed future trừ khi có stage xử lý/khôi phục lỗi.

**Bài G — Cancellation.** Hủy future kết quả có chắc chắn hủy HTTP request đang chạy không?

**Gợi ý:** Không. Phải tích hợp cancellation với HTTP client hoặc cơ chế quản lý request riêng.

**Bài H — Fan-out.** Cần gọi 10.000 service request độc lập. Vì sao tạo ngay 10.000 future có thể nguy hiểm?

**Gợi ý:** Có thể vượt giới hạn kết nối, memory và rate limit. Cần batching hoặc giới hạn concurrency/backpressure.

## 23. Ghi nhớ

**thenCompose nối một tác vụ bất đồng bộ trả về CompletionStage vào pipeline hiện tại và làm phẳng future lồng nhau.** Dùng thenApply khi callback trả giá trị đồng bộ; dùng thenCompose khi callback trả stage khác; dùng thenCombine/allOf khi cần ghép các nhánh độc lập.

thenCompose không tự tạo thread, không thay scheduler và không cung cấp backpressure cho stream vô hạn. Hãy chọn executor rõ ràng cho callback nặng/blocking, xử lý lỗi và timeout ở đúng ranh giới, tích hợp cancellation với tác vụ con, giới hạn số request in-flight và kiểm thử nhiều completion order. Như vậy, dependency graph bất đồng bộ vẫn rõ ràng mà không cần chặn thread giữa các bước.
