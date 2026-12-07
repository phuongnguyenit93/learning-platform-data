# Phân nhánh xử lý và đồng bộ nhiều kết quả bằng allOf

## Mục tiêu bài học

Trong **Dataflow Programming**, một bước xử lý thường cần nhiều công việc độc lập trước khi tạo ra kết quả cuối. Ví dụ, khi nhận một đơn hàng, hệ thống có thể đồng thời kiểm tra tồn kho, lấy giá hiện hành và tải hồ sơ khách hàng. Đây là mô hình **fan-out**: một input tạo nhiều nhánh xử lý. Khi các nhánh hoàn tất, hệ thống kết hợp kết quả thành một quyết định hoặc output chung; đó là **fan-in**.

Java CompletableFuture cung cấp phương thức allOf để tạo một completion barrier cho nhiều future. Barrier này hoàn tất khi tất cả future đầu vào đã hoàn tất. Nó hữu ích để đồng bộ các nhánh độc lập, nhưng không tự thu thập giá trị của từng nhánh và cũng không tự hủy các nhánh còn lại khi một nhánh lỗi.

Sau bài học, người học có thể:

- Thiết kế fan-out/fan-in từ một input thành nhiều nhánh độc lập.
- Tạo các nhánh bất đồng bộ bằng thenApplyAsync và thenComposeAsync.
- Dùng allOf để chờ nhiều CompletableFuture hoàn tất.
- Lấy kết quả từng nhánh sau completion barrier mà không block thread trước đó.
- Phân biệt allOf với anyOf và hiểu giới hạn của từng phương thức.
- Chọn fail-fast, wait-all hoặc collect-all-outcomes theo yêu cầu nghiệp vụ.
- Xử lý partial failure, exception propagation và cancellation.
- Giới hạn số nhánh đang chạy để tránh tạo quá nhiều future cùng lúc.
- Giữ thứ tự kết quả theo input khi các nhánh hoàn tất không đồng thời.
- Bảo vệ side effect bằng idempotency, transaction hoặc outbox.
- Kiểm thử fan-out/fan-in với success, failure, timeout và cancellation.

## 1. Fan-out và fan-in trong dataflow

Một graph có thể chia công việc thành nhiều nhánh sau khi nhận một record:

~~~mermaid
flowchart TD
    I["Order request"] --> F["Fan-out"]
    F --> S["Check stock"]
    F --> P["Load price"]
    F --> C["Load customer"]
    S --> A["allOf barrier"]
    P --> A
    C --> A
    A --> M["Combine results"]
    M --> O["Order decision"]
~~~

Các nhánh stock, price và customer có thể chạy độc lập vì chúng cùng đọc order request nhưng không cần chờ kết quả của nhau. Khi tất cả đã hoàn tất, bước combine mới có đủ dữ liệu để quyết định tiếp tục hay từ chối đơn hàng.

### Khi nào nên phân nhánh?

Fan-out phù hợp khi:

- Các thao tác không phụ thuộc kết quả của nhau.
- Có thể chạy đồng thời trên executor hoặc dịch vụ khác nhau.
- Kết quả của các nhánh đều cần cho một bước downstream.
- Mỗi nhánh có timeout, error policy và tài nguyên riêng.

Không nên phân nhánh chỉ để tăng số future. Nếu nhánh B cần kết quả của nhánh A, hãy nối dependency bằng thenCompose thay vì khởi chạy đồng thời rồi chờ.

### Fan-out không đồng nghĩa với parallel execution

CompletableFuture mô tả dependency và completion. Việc có chạy song song thật hay không phụ thuộc cách tạo task, executor và tài nguyên. Nếu các nhánh dùng cùng một thread hoặc gọi hàm đồng bộ tuần tự, graph có thể vẫn chạy tuần tự.

Các phương thức có hậu tố Async cho phép callback được thực thi qua executor; nếu không truyền executor, nhiều phương thức Async dùng ForkJoinPool.commonPool(). Với I/O blocking, nên cân nhắc executor riêng để không chiếm worker của common pool.

## 2. CompletableFuture và completion barrier

allOf nhận nhiều CompletableFuture và trả về một CompletableFuture<Void>:

~~~java
CompletableFuture<Void> all =
    CompletableFuture.allOf(first, second, third);
~~~

Barrier hoàn tất khi tất cả future được truyền vào đã hoàn tất. Nếu có ít nhất một future hoàn tất exceptionally, future allOf cũng hoàn tất exceptionally sau khi các future đầu vào hoàn tất.

Điểm quan trọng:

- allOf không trả về List hoặc mảng kết quả.
- allOf không biến các future thành một future chứa collection giá trị.
- allOf không tự cancel các future đầu vào khi một future lỗi.
- allOf không giới hạn số tác vụ hoặc số future được tạo ra.
- allOf với danh sách rỗng trả về một future đã hoàn tất bình thường.

### Lấy kết quả sau allOf

Giữ tham chiếu tới từng future. Khi barrier hoàn tất bình thường, lấy giá trị từ từng future:

~~~java
CompletableFuture<String> name = ...;
CompletableFuture<Integer> age = ...;

CompletableFuture<Void> barrier =
    CompletableFuture.allOf(name, age);

CompletableFuture<String> summary = barrier.thenApply(ignored ->
    name.join() + " is " + age.join()
);
~~~

join ở đây được gọi bên trong continuation chỉ sau khi barrier đã hoàn tất bình thường, nên các future đầu vào đã có kết quả. Không nên gọi join ngay sau khi tạo future nếu chưa có barrier hoặc dependency đảm bảo hoàn tất; khi đó join có thể block thread.

### allOf và anyOf

| Phương thức | Hoàn tất khi nào? | Kết quả |
|---|---|---|
| allOf | Tất cả future đầu vào đã hoàn tất | CompletableFuture<Void> |
| anyOf | Một future đầu vào hoàn tất đầu tiên | CompletableFuture<Object> |

allOf phù hợp khi cần mọi kết quả. anyOf phù hợp với cuộc đua giữa nhiều nguồn hoặc bản sao khi chỉ cần kết quả đầu tiên. anyOf không tự hủy các future thua cuộc; nếu không còn cần chúng, ứng dụng phải có cancellation policy riêng.

## 3. Tạo các nhánh bất đồng bộ

Một nhánh thường bắt đầu từ input chung rồi thực hiện một operation độc lập.

~~~java
CompletableFuture<Inventory> inventoryFuture =
    CompletableFuture.completedFuture(order)
        .thenComposeAsync(
            value -> inventoryClient.check(value.sku()),
            ioExecutor
        );
~~~

thenComposeAsync phù hợp khi callback trả về một CompletionStage khác và cần làm phẳng dependency lồng nhau. Nếu callback chỉ biến đổi giá trị đồng bộ, dùng thenApply hoặc thenApplyAsync.

### thenApply và thenCompose

~~~java
CompletableFuture<String> a =
    CompletableFuture.completedFuture("order-1");

CompletableFuture<Integer> length =
    a.thenApply(String::length);
~~~

thenApply ánh xạ T thành U. Nếu callback trả về CompletableFuture<U>, kết quả sẽ là CompletableFuture<CompletableFuture<U>>.

~~~java
CompletableFuture<Customer> customer =
    a.thenCompose(id -> customerClient.find(id));
~~~

thenCompose làm phẳng CompletionStage bên trong thành một stage phụ thuộc duy nhất.

### Chạy các nhánh từ cùng input

~~~mermaid
flowchart TD
    I["Order"] --> S["stockFuture"]
    I --> P["priceFuture"]
    I --> C["customerFuture"]
    S --> A["allOf"]
    P --> A
    C --> A
~~~

Các future có thể được tạo độc lập từ cùng input. Khi tất cả đã được tạo, dùng allOf để tạo barrier.

### Chọn executor

| Công việc | Executor thường phù hợp |
|---|---|
| Tính toán CPU-bound | Pool có số worker gần với CPU capacity |
| I/O blocking | Executor riêng có giới hạn thread/concurrency |
| I/O non-blocking | Event loop hoặc executor do client/runtime quản lý |
| Callback nhẹ | Có thể dùng continuation không Async nếu thread thực thi phù hợp |

Không dùng ForkJoinPool.commonPool() như một bể thread vô hạn. Nếu callback chặn lâu, nó có thể chiếm worker dùng chung với tác vụ khác.

## 4. Kết hợp kết quả sau allOf

allOf chỉ báo rằng các nhánh đã hoàn tất. Ứng dụng phải giữ future riêng và quyết định cách lấy giá trị.

~~~java
CompletableFuture<Quote> quote =
    CompletableFuture.allOf(stockFuture, priceFuture, customerFuture)
        .thenApply(ignored -> new Quote(
            stockFuture.join(),
            priceFuture.join(),
            customerFuture.join()
        ));
~~~

Khi barrier hoàn tất bình thường, join từng nhánh lấy kết quả đã sẵn sàng. Nếu barrier hoàn tất exceptionally, thenApply phía sau không chạy; lỗi được truyền sang quote.

### Giữ thứ tự đầu vào

Nếu có danh sách nhiều future, giữ danh sách theo thứ tự đầu vào:

~~~java
List<CompletableFuture<Result>> futures = requests.stream()
    .map(this::startAsync)
    .toList();

CompletableFuture<Void> barrier =
    CompletableFuture.allOf(futures.toArray(CompletableFuture[]::new));

CompletableFuture<List<Result>> results = barrier.thenApply(ignored ->
    futures.stream().map(CompletableFuture::join).toList()
);
~~~

List kết quả giữ thứ tự của list future ban đầu, không phụ thuộc thứ tự hoàn tất. Đoạn code trên chỉ phù hợp khi số request đủ nhỏ và có giới hạn; tạo hàng triệu future cùng lúc vẫn có thể gây áp lực memory và downstream.

### allOf không phải collector

Không thể viết:

~~~java
CompletableFuture<List<Result>> results =
    CompletableFuture.allOf(futures);
~~~

vì kiểu trả về của allOf là CompletableFuture<Void>. Phải tự ánh xạ từng future sau barrier hoặc chuyển mỗi future thành một future chứa outcome rồi thu thập chúng.

## 5. Error propagation và fail-fast

Nếu một future đầu vào hoàn tất exceptionally, allOf hoàn tất exceptionally. Các nhánh khác vẫn có thể tiếp tục chạy; allOf không tự cancel chúng.

~~~mermaid
flowchart TD
    I["Input"] --> A["Branch A: success"]
    I --> B["Branch B: failure"]
    I --> C["Branch C: still running"]
    A --> W["allOf"]
    B --> W
    C --> W
    W --> E["Exceptional completion after inputs settle"]
~~~

### Điều gì xảy ra sau failure?

- Kết quả tổng hợp không hoàn tất bình thường.
- Continuation thenApply gắn sau allOf không chạy.
- Các future nhánh còn lại không tự bị hủy.
- Các side effect đã commit ở nhánh thành công không tự rollback.
- Caller cần phân loại lỗi và quyết định retry, cancel sibling, ghi DLQ hoặc bù trừ.

### allOf là wait-all, không phải fail-fast cancellation

allOf hoàn tất khi mọi future đầu vào hoàn tất. Nếu một nhánh lỗi sớm nhưng nhánh khác chạy rất lâu, barrier vẫn đợi nhánh còn lại settle. Nếu muốn fail-fast, cần supervisor quan sát từng nhánh, phát cancellation signal tới nhánh sibling và yêu cầu operation hỗ trợ cancellation.

Ngay cả khi supervisor phát cancel, CompletableFuture.cancel(true) cũng không bảo đảm dừng computation hoặc I/O bên dưới. Cần token, timeout hoặc cancellation API của client.

### Xử lý lỗi sau barrier

~~~java
CompletableFuture<Quote> quote =
    CompletableFuture.allOf(stockFuture, priceFuture, customerFuture)
        .thenApply(ignored -> combine(
            stockFuture.join(),
            priceFuture.join(),
            customerFuture.join()
        ))
        .whenComplete((value, error) -> {
            if (error != null) {
                logFailure(unwrap(error));
            }
        });
~~~

whenComplete phù hợp để quan sát kết quả hoặc ghi log. Nó không phải recovery operator; nếu upstream thất bại, future downstream vẫn giữ failure nếu callback quan sát hoàn tất bình thường. Nếu callback itself ném lỗi, lỗi đó cũng có thể ảnh hưởng stage downstream.

### Unwrap CompletionException

join và nhiều continuation có thể bọc lỗi gốc trong CompletionException. Khi phân loại lỗi, nên đi theo cause chain:

~~~java
static Throwable unwrap(Throwable error) {
    Throwable current = error;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
~~~

Không phân loại chỉ theo CompletionException; hãy kiểm tra cause gốc và error code của dependency.

## 6. Thu thập tất cả outcome khi có partial failure

Một số graph không muốn dừng ngay khi một nhánh lỗi. Ví dụ báo cáo cần kết quả của các dịch vụ đang hoạt động và ghi nhận rõ dịch vụ nào thất bại. Khi đó, chuyển mỗi future thành một future luôn hoàn tất bình thường với một Outcome.

~~~java
sealed interface Outcome<T> permits Success, Failure {}

record Success<T>(T value) implements Outcome<T> {}

record Failure<T>(Throwable error) implements Outcome<T> {}

static <T> CompletableFuture<Outcome<T>> capture(
        CompletableFuture<T> future) {
    return future.handle((value, error) ->
        error == null
            ? new Success<T>(value)
            : new Failure<T>(unwrap(error))
    );
}
~~~

Sau đó:

~~~java
CompletableFuture<Outcome<Inventory>> inventoryOutcome =
    capture(inventoryFuture);
CompletableFuture<Outcome<Price>> priceOutcome =
    capture(priceFuture);
CompletableFuture<Outcome<Customer>> customerOutcome =
    capture(customerFuture);

CompletableFuture<Void> barrier = CompletableFuture.allOf(
    inventoryOutcome, priceOutcome, customerOutcome
);

CompletableFuture<Report> report = barrier.thenApply(ignored ->
    new Report(
        inventoryOutcome.join(),
        priceOutcome.join(),
        customerOutcome.join()
    )
);
~~~

Vì capture chuyển success/failure thành giá trị Outcome, các future outcome hoàn tất bình thường ngay cả khi nhánh gốc thất bại. allOf lúc này là barrier để chờ mọi outcome; Report có thể thể hiện partial success.

### Khi nào collect-all phù hợp?

- Báo cáo cần hiển thị kết quả và lỗi của từng dependency.
- Một số nhánh là best-effort, không quyết định tính hợp lệ của toàn bộ output.
- Cần đợi mọi nhánh settle để cleanup hoặc ghi audit đầy đủ.
- Có policy rõ ràng cho dữ liệu thiếu hoặc stale.

Không dùng collect-all để che giấu lỗi bắt buộc. Nếu stock check thất bại thì không thể coi đơn hàng là đủ điều kiện đặt hàng chỉ vì price và customer lookup thành công.

### Wait-all có thể làm tăng latency

Thời gian hoàn tất barrier thường bị quyết định bởi nhánh chậm nhất:

\[
T_{fan\text{-}in} \approx \max(T_1, T_2, \ldots, T_n)
\]

Nếu một nhánh có tail latency lớn, toàn bộ bước fan-in bị chậm. Đặt timeout/deadline cho từng nhánh và deadline tổng, nhưng phải xác định timeout được xem là failure, fallback hay partial result.

## 7. Ví dụ Java 17: kiểm tra đơn hàng theo ba nhánh

Ví dụ tạo ba nhánh độc lập: kiểm tra tồn kho, lấy giá và tải hồ sơ khách hàng. allOf đợi ba nhánh hoàn tất rồi mới tạo OrderDecision.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;

record OrderRequest(
    String orderId,
    String sku,
    int quantity,
    String customerId
) {}

record Inventory(boolean available, int availableQuantity) {}

record Price(long unitPriceCents, String currency) {}

record Customer(String id, String tier) {}

record OrderDecision(
    String orderId,
    boolean accepted,
    String customerTier,
    long totalCents,
    String reason
) {}

interface InventoryClient {
    CompletableFuture<Inventory> check(String sku, int quantity);
}

interface PricingClient {
    CompletableFuture<Price> currentPrice(String sku);
}

interface CustomerClient {
    CompletableFuture<Customer> find(String customerId);
}

public class AllOfOrderExample {
    static CompletableFuture<OrderDecision> evaluate(
            OrderRequest request,
            InventoryClient inventory,
            PricingClient pricing,
            CustomerClient customers,
            Executor ioExecutor) {

        CompletableFuture<Inventory> inventoryFuture =
            CompletableFuture.completedFuture(request)
                .thenComposeAsync(
                    value -> inventory.check(value.sku(), value.quantity()),
                    ioExecutor
                );

        CompletableFuture<Price> priceFuture =
            CompletableFuture.completedFuture(request)
                .thenComposeAsync(
                    value -> pricing.currentPrice(value.sku()),
                    ioExecutor
                );

        CompletableFuture<Customer> customerFuture =
            CompletableFuture.completedFuture(request)
                .thenComposeAsync(
                    value -> customers.find(value.customerId()),
                    ioExecutor
                );

        return CompletableFuture.allOf(
                inventoryFuture,
                priceFuture,
                customerFuture
            )
            .thenApply(ignored -> {
                // allOf đã hoàn tất bình thường: các nhánh đều có kết quả.
                Inventory stock = inventoryFuture.join();
                Price price = priceFuture.join();
                Customer customer = customerFuture.join();

                boolean accepted =
                    stock.available()
                    && stock.availableQuantity() >= request.quantity();

                long total = Math.multiplyExact(
                    price.unitPriceCents(), request.quantity()
                );

                String reason = accepted
                    ? "Stock available"
                    : "Insufficient stock";

                return new OrderDecision(
                    request.orderId(),
                    accepted,
                    customer.tier(),
                    total,
                    reason
                );
            });
    }

    static Throwable unwrap(Throwable error) {
        Throwable current = error;
        while (current instanceof CompletionException
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }
}
~~~

### Đọc graph

~~~mermaid
flowchart TD
    R["OrderRequest"] --> I["inventory.check"]
    R --> P["pricing.currentPrice"]
    R --> C["customers.find"]
    I --> A["CompletableFuture.allOf"]
    P --> A
    C --> A
    A --> J["join completed values"]
    J --> D["OrderDecision"]
~~~

Ba nhánh cùng dùng request nhưng không phụ thuộc kết quả của nhau. thenComposeAsync nối từng client call vào graph; allOf tạo barrier; thenApply kết hợp kết quả.

### Điều kiện và giới hạn

- Các client trả về CompletableFuture và phải có timeout phù hợp.
- Executor được inject để caller quản lý lifecycle và capacity.
- allOf không giới hạn concurrency nếu request được tạo cho hàng triệu order cùng lúc.
- Nếu một client future lỗi, decision future lỗi; các nhánh còn lại không tự cancel.
- Ví dụ chưa reserve stock hoặc commit order; nó chỉ minh họa bước đọc dữ liệu để ra quyết định.
- Price currency cần được kiểm tra tương thích với order currency trong hệ thống thực tế.
- Sink ghi order cần idempotency và transaction/outbox nếu có nhiều side effect.

## 8. Giới hạn số nhánh đang chạy

allOf không phải concurrency limiter. Nếu tạo một future cho mỗi record của một stream vô hạn rồi gom vào allOf, ứng dụng có thể tạo hàng triệu future và giữ hàng triệu request đang chờ.

### Vì sao unbounded fan-out nguy hiểm?

- Queue request của downstream tăng liên tục.
- Connection pool cạn.
- Heap giữ request, future và callback.
- Tail latency tăng.
- Retry làm tải tăng thêm khi dependency chậm.
- allOf chỉ hoàn tất sau nhánh cuối cùng; danh sách future lớn làm completion barrier tồn tại lâu.

### Giới hạn bằng batch

Với tập hữu hạn lớn, có thể chia thành batch:

~~~text
for each batch of at most N requests:
  start futures for this batch
  await allOf(batch)
  collect results
  release references
  continue with next batch
~~~

Batching giới hạn số future và request đồng thời. Nó có thể tạo khoảng nghỉ giữa các batch; nếu cần throughput liên tục, dùng bounded work queue và worker pool.

### Giới hạn bằng Semaphore

Semaphore có thể giới hạn số operation đang chạy:

~~~java
import java.util.concurrent.Semaphore;

Semaphore permits = new Semaphore(50);
~~~

Task lấy permit trước khi gọi dependency và trả permit trong finally. Nếu acquire blocking trên event loop hoặc thread pool quá nhỏ, có thể gây starvation; hãy chọn executor phù hợp hoặc dùng async limiter.

### Bounded executor

ThreadPoolExecutor có bounded work queue giúp giới hạn số task đang đợi. Cần định nghĩa RejectedExecutionHandler; không để rejection bị bỏ qua hoặc biến thành mất record.

### Chọn giới hạn từ capacity dependency

Nếu API chỉ cho 100 request đồng thời, fan-out không nên tạo 10.000 request in-flight. Giới hạn cần phối hợp connection pool, rate limit, deadline và retry budget.

## 9. Timeout, cancellation và partial completion

### Timeout trên aggregate future

~~~java
import java.util.concurrent.TimeUnit;

CompletableFuture<Void> barrier =
    CompletableFuture.allOf(a, b, c)
        .orTimeout(2, TimeUnit.SECONDS);
~~~

orTimeout làm future mà nó được gọi hoàn tất exceptionally nếu timeout xảy ra trước khi hoàn tất. Nó không bảo đảm các future a, b, c hoặc I/O bên dưới đã bị hủy.

Nên đặt deadline cho từng dependency và deadline tổng. Khi deadline tổng hết, supervisor có thể phát cancellation token tới các nhánh; mỗi client phải hỗ trợ timeout/cancel để dừng I/O thật sự.

### Cancellation không tự lan truyền như mong đợi

CompletableFuture.cancel(true) hoàn tất future với CancellationException. Tham số true không phải bảo đảm thread đang chạy bị interrupt. Future phụ thuộc có thể hoàn tất exceptionally, nhưng operation bên dưới cần cơ chế cancellation riêng.

Một nhánh đã commit side effect không thể được rollback chỉ bằng cancel. Dùng idempotency, transaction hoặc compensating action.

### Một nhánh thất bại, nhánh khác vẫn chạy

Chọn policy rõ ràng:

| Policy | Hành vi | Phù hợp khi |
|---|---|---|
| Wait-all | Đợi mọi nhánh settle rồi báo lỗi | Cần cleanup và diagnostic đầy đủ |
| Cancel-siblings | Khi lỗi terminal, yêu cầu nhánh khác dừng | Không cần kết quả nếu thiếu một nhánh |
| Collect outcomes | Chuyển từng nhánh thành Success/Failure | Chấp nhận partial result |
| Best-effort | Một số nhánh lỗi vẫn cho phép output | Notification/analytics phụ |
| Durable handoff | Ghi outbox rồi từng nhánh tự retry | Các sink độc lập và cần phục hồi riêng |

### Tránh partial commit không kiểm soát

Giả sử inventory reservation thành công nhưng payment authorization lỗi. Retry toàn bộ graph có thể reserve stock lần nữa. Cần idempotency key cho từng operation, transaction nếu cùng resource hỗ trợ, hoặc saga với compensating action để giải phóng reservation khi payment thất bại.

## 10. Exception handling trong graph nhiều nhánh

| Phương thức | Vai trò | Lưu ý |
|---|---|---|
| exceptionally | Chuyển lỗi thành giá trị fallback | Sau recovery, stage downstream có thể xem là success |
| handle | Xử lý cả success và failure, trả kết quả mới | Phù hợp tạo Outcome |
| whenComplete | Quan sát success/failure | Thường dùng log/metric, không phải recovery |
| exceptionallyCompose | Recovery bằng CompletionStage khác | Có từ Java 12 |
| allOf | Barrier chờ nhiều future | Không thu thập kết quả |

### Fallback có thể che lỗi

~~~java
CompletableFuture<Price> price =
    pricing.currentPrice(sku)
        .exceptionally(error -> cachedPrice(sku));
~~~

Nếu fallback là giá cache, graph có thể tiếp tục. Nhưng cần gắn metadata cho biết giá là stale/fallback và có thể cần giới hạn tuổi cache. Không nên trả về giá mặc định tùy tiện chỉ để future hoàn tất bình thường.

### handle để tạo outcome

~~~java
CompletableFuture<Outcome<Price>> outcome =
    pricing.currentPrice(sku)
        .handle((value, error) ->
            error == null
                ? new Success<Price>(value)
                : new Failure<Price>(unwrap(error))
        );
~~~

Outcome giữ nguyên sự khác biệt giữa thành công và thất bại để bước fan-in có thể quyết định. Tránh dùng null để biểu diễn lỗi vì null có thể bị hiểu nhầm là giá trị hợp lệ hoặc làm phát sinh NullPointerException sau đó.

## 11. Ordering và tính nhất quán của kết quả

Các nhánh hoàn tất không theo thứ tự khởi chạy. allOf chỉ chờ tất cả, không tạo ordering cho side effect hoặc kết quả.

### Thứ tự kết quả

Nếu futures được giữ trong list theo thứ tự request, collect bằng cách duyệt lại list sau barrier sẽ giữ thứ tự list. Không thêm kết quả vào một shared mutable list theo thời điểm callback chạy nếu muốn giữ thứ tự đầu vào.

### Thứ tự side effect

Nếu hai nhánh cùng ghi database hoặc publish message, thứ tự commit phụ thuộc thời gian và transaction. allOf không đảm bảo nhánh A commit trước nhánh B.

Nếu cần một thứ tự nghiệp vụ, hãy nối dependency bằng thenCompose hoặc dùng transaction/coordinator rõ ràng.

### Snapshot consistency

Ba nhánh đọc stock, price và customer ở ba thời điểm khác nhau. allOf không tạo một snapshot transaction chung. Nếu nghiệp vụ cần dữ liệu cùng version hoặc cùng thời điểm, dùng version token, snapshot read, transaction hoặc kiểm tra freshness trước khi combine.

### Duplicate và idempotency

Một nhánh thành công nhưng response bị mất có thể bị retry. Mỗi side effect cần idempotency key ổn định. Không dùng một idempotency key chung nếu mỗi nhánh có một loại tác động riêng; có thể tạo key từ event ID + operation name.

## 12. Java 17: thu thập mọi outcome thay vì fail toàn bộ

Ví dụ dưới đây mô tả ba lookup độc lập. Mỗi future được chuyển thành Outcome nên allOf có thể chờ tất cả mà không bị một lỗi làm mất thông tin các nhánh còn lại.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

sealed interface Outcome<T> permits Success, Failure {}

record Success<T>(T value) implements Outcome<T> {}

record Failure<T>(Throwable error) implements Outcome<T> {}

record BranchReport(
    Outcome<String> inventory,
    Outcome<String> pricing,
    Outcome<String> customer
) {}

public class CollectAllOutcomesExample {
    static Throwable unwrap(Throwable error) {
        Throwable current = error;
        while (current instanceof CompletionException
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }

    static <T> CompletableFuture<Outcome<T>> capture(
            CompletableFuture<T> source) {
        return source.handle((value, error) ->
            error == null
                ? new Success<T>(value)
                : new Failure<T>(unwrap(error))
        );
    }

    static CompletableFuture<BranchReport> collect(
            CompletableFuture<String> inventory,
            CompletableFuture<String> pricing,
            CompletableFuture<String> customer) {

        CompletableFuture<Outcome<String>> inventoryResult = capture(inventory);
        CompletableFuture<Outcome<String>> pricingResult = capture(pricing);
        CompletableFuture<Outcome<String>> customerResult = capture(customer);

        return CompletableFuture.allOf(
                inventoryResult,
                pricingResult,
                customerResult
            )
            .thenApply(ignored -> new BranchReport(
                inventoryResult.join(),
                pricingResult.join(),
                customerResult.join()
            ));
    }
}
~~~

### Diễn giải

- capture chuyển exceptional completion thành Failure.
- Mỗi outcome future do đó hoàn tất bình thường với Success hoặc Failure.
- allOf đợi mọi outcome.
- join sau barrier chỉ lấy outcome đã hoàn tất.
- BranchReport giữ thông tin thành công/thất bại của từng nhánh để policy nghiệp vụ quyết định.

Đây là collect-all, không phải fail-fast. Nếu một nhánh treo vô hạn, report cũng chờ vô hạn nếu không có timeout/deadline.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nghĩ allOf trả về danh sách kết quả | Không lấy được giá trị nhánh | Giữ future riêng và collect sau barrier |
| Gọi join ngay sau khi tạo future | Block thread ngoài ý muốn | Dùng continuation và barrier |
| Dùng allOf cho dependency tuần tự | Graph phức tạp và có thể chạy sai thứ tự | Dùng thenCompose |
| Nghĩ một nhánh lỗi sẽ cancel sibling | Nhánh khác vẫn chạy/commit | Cancellation policy và token riêng |
| Nghĩ allOf fail-fast | Barrier vẫn đợi mọi input settle | Dùng supervisor nếu cần fail-fast |
| Dùng exceptionally fallback tùy tiện | Che lỗi và tạo dữ liệu giả | Fallback có freshness/provenance |
| Tạo hàng triệu future cùng lúc | Cạn heap, connection và downstream | Bounded executor, batch hoặc semaphore |
| Dùng common pool cho I/O blocking | Starvation các tác vụ khác | Executor riêng có giới hạn |
| Thu kết quả theo completion order | Output đảo thứ tự | Giữ list input và collect theo list |
| Retry mọi nhánh sau partial commit | Side effect bị lặp | Idempotency, transaction hoặc saga |
| Nghĩ allOf tạo snapshot nhất quán | Các nhánh đọc version khác nhau | Snapshot/version contract |
| Không đặt timeout | Một nhánh treo giữ barrier mãi | Deadline cho nhánh và toàn graph |

## 14. Bài tập vận dụng

### Bài 1 — Thiết kế fan-out

Một yêu cầu thanh toán cần kiểm tra fraud, lấy tỷ giá và tải hồ sơ merchant. Hãy vẽ graph fan-out/fan-in, xác định nhánh độc lập và dữ liệu cần combine.

### Bài 2 — allOf không thu thập kết quả

Có ba future trả về String, Integer và Customer. Viết allOf barrier rồi tạo Summary chứa cả ba kết quả. Giải thích vì sao phải giữ tham chiếu từng future.

### Bài 3 — allOf và anyOf

Một dịch vụ có ba replica và chỉ cần kết quả đầu tiên thành công. anyOf có đủ không? Phân tích trường hợp future đầu tiên hoàn tất exceptionally và cách tiếp tục chờ replica khác.

### Bài 4 — Partial failure

Stock check thành công, pricing thất bại, customer lookup vẫn đang chạy. Thiết kế collect-all outcome để ghi report đầy đủ; nêu khi nào không được chấp nhận partial result.

### Bài 5 — Giới hạn fan-out

Một batch có 100.000 record, mỗi record tạo ba future gọi API. Đề xuất batch size hoặc concurrency limit, và cách phản ứng khi executor từ chối task.

### Bài 6 — Cancellation

Một nhánh lỗi terminal sau khi nhánh khác đã commit reservation. Hãy thiết kế cancellation và compensating action để tránh giữ reservation không cần thiết.

### Bài 7 — Timeout

Ba nhánh có timeout lần lượt 200 ms, 500 ms và 2 giây; deadline tổng là 1 giây. Xác định kết quả fan-in có thể hoàn tất khi nào và policy với nhánh thứ ba.

### Bài 8 — Kiểm thử

Viết test cho: mọi nhánh success, một nhánh failure, nhiều nhánh failure, một nhánh timeout, cancel aggregate, partial commit và giữ thứ tự kết quả theo input.

### Checklist trước khi dùng allOf

- Các nhánh có thực sự độc lập không?
- Future được tạo bằng executor phù hợp với CPU/I/O chưa?
- allOf được dùng như completion barrier, không nhầm là result collector chưa?
- Có giữ tham chiếu từng future để lấy kết quả sau barrier không?
- Policy là wait-all, fail-fast hay collect-all outcomes?
- Nếu một nhánh lỗi, sibling có cần cancel không và operation có hỗ trợ cancellation không?
- Mỗi nhánh và toàn graph có deadline/timeout không?
- Số future/request in-flight có bounded không?
- Kết quả có cần giữ thứ tự input hay snapshot version không?
- Side effect có idempotency hoặc transaction/outbox không?
- Partial success được biểu diễn rõ thay vì null/fallback tùy tiện không?
- Metrics có theo dõi branch latency, failure, timeout và fan-in wait time không?

allOf giúp biểu diễn fan-in trong graph CompletableFuture bằng một completion barrier chờ mọi nhánh đã khởi chạy hoàn tất. Ứng dụng vẫn phải giữ từng future để thu kết quả, quyết định cách xử lý lỗi và quản lý cancellation. Khi fan-out được giới hạn, deadline rõ ràng, side effect idempotent và policy partial failure được định nghĩa, mô hình này giúp kết hợp nhiều tác vụ bất đồng bộ mà vẫn giữ đúng contract của dataflow.
