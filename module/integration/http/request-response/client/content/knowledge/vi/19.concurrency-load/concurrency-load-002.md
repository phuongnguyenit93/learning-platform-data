# Kết hợp CompletableFuture và xử lý lỗi của nhiều lời gọi

Giả sử một màn hình chi tiết sản phẩm cần lấy ba dữ liệu từ ba API: thông tin sản phẩm, giá và tồn kho. Nếu gọi lần lượt ba HTTP client đồng bộ, tổng độ trễ gần bằng thời gian của cả ba cuộc gọi cộng lại. Nếu gửi song song, độ trễ có thể giảm đáng kể; nhưng lại nảy sinh câu hỏi khó hơn: **một nhánh trả HTTP 503, hai nhánh còn lại thành công thì trả gì cho người dùng?** Có nên dừng tất cả, dùng dữ liệu một phần, thử lại nhánh lỗi hay chờ thêm? Nếu người dùng đóng màn hình, những tác vụ đang chạy được hủy thật hay chỉ `CompletableFuture` bị đánh dấu cancelled?

`CompletableFuture` trong Java giúp biểu diễn kết quả chưa có, kết hợp các tác vụ độc lập hoặc phụ thuộc và chuyển lỗi qua chuỗi xử lý. Tuy nhiên, **song song không đồng nghĩa luôn nhanh**, và việc gộp future không tự quản lý connection pool, timeout, retry, cancellation hay ý nghĩa nghiệp vụ của một POST đã được server xử lý.

Bài thuộc chương **Đồng thời và tải** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Trọng tâm là tích hợp nhiều dịch vụ HTTP tin cậy, từ URI, headers, status, body và xác thực đến timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường. Ví dụ dùng **Java 17**, JDK `HttpClient.sendAsync`, một số đoạn Spring `RestClient`/`WebClient` và JUnit 5. Các tên DTO/exception của ứng dụng được định nghĩa trong ví dụ hoặc ghi rõ là abstraction của dự án; các giá trị thời gian chỉ là minh họa, không phải cấu hình production mặc định.

## 1. Từ chuỗi tuần tự sang fan-out đồng thời

Ba lời gọi độc lập tới Catalog, Pricing và Inventory có thời gian phản hồi tương ứng 120 ms, 180 ms và 300 ms. Nếu không có chi phí phụ và không phụ thuộc nhau:

\[
T_{\text{sequential}}\approx120+180+300=600\ \mathrm{ms}
\]

\[
T_{\text{parallel}}\approx\max(120,180,300)=300\ \mathrm{ms}.
\]

Trong thực tế còn có thời gian queue, chờ pool, TLS, parse JSON, CPU scheduling và tải downstream; **song song chỉ giảm phần thời gian có thể chồng lấp**, không thể bảo đảm đúng 300 ms cho mọi request.

```mermaid
flowchart LR
    A["Request xem sản phẩm"] --> F["Fan-out coordinator"]
    F --> C["GET Catalog"]
    F --> P["GET Pricing"]
    F --> I["GET Inventory"]
    C --> J["Aggregate kết quả"]
    P --> J
    I --> J
    J --> R["ProductView hoặc lỗi/partial result"]
```

Trước khi code, phải xác định **quan hệ giữa các lời gọi**:

| Loại quan hệ | Ví dụ | Cách kết hợp phù hợp |
| --- | --- | --- |
| **Độc lập, tất cả bắt buộc** | Giá, tồn kho và sản phẩm đều cần để đặt hàng | `thenCombine` hoặc `allOf`, một lỗi làm thất bại kết quả chung |
| **Độc lập, một số tùy chọn** | Thông tin sản phẩm bắt buộc; đánh giá sao và gợi ý chỉ để hiển thị | Bọc nhánh tùy chọn bằng kiểu kết quả có success/failure rõ ràng |
| **Có phụ thuộc dữ liệu** | Lấy order, rồi dùng `customerId` để gọi Customer API | `thenCompose`, không phát Customer request trước khi biết ID |
| **Đua hai bản sao tương đương** | Hai replica phục vụ cùng dữ liệu đọc | `applyToEither` có điều kiện, cần kiểm soát loser/chi phí duplicate requests |
| **Chờ tín hiệu đầu tiên bất kể thành công/thất bại** | Một cơ chế điều phối đặc thù | `anyOf`, không dùng nhầm thành “first successful” |

Đối với POST tạo đơn, thanh toán hoặc cập nhật kho có side effect, cần thiết kế **idempotency và thứ tự commit** trước khi cho chạy song song. Không tự fan-out ba lệnh ghi mà không biết nếu một nhánh thành công, hai nhánh thất bại thì làm gì.

## 2. CompletableFuture là trạng thái kết quả, không phải một thread

`CompletableFuture<T>` có thể hoàn tất theo ba nhóm trạng thái: thành công với giá trị `T` (kể cả `null`), thất bại với exception, hoặc bị cancel. Nó cũng triển khai `CompletionStage<T>` để nối các phép biến đổi.

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> ready =
    CompletableFuture.completedFuture("READY");

CompletableFuture<String> failed =
    CompletableFuture.failedFuture(
        new IllegalStateException("Partner unavailable"));

CompletableFuture<String> pending = new CompletableFuture<>();
pending.complete("DONE");
```

**Một `CompletableFuture` không tự sở hữu thread hoặc HTTP socket.** Nó chỉ biểu diễn trạng thái của một computation. `CompletableFuture.supplyAsync(...)` mới là một cách **lên lịch chạy một supplier**; `HttpClient.sendAsync(...)` lại là một API HTTP vốn đã trả future khi I/O bất đồng bộ được tổ chức bởi transport.

### 2.1. Những method cơ bản

| API | Khi nào dùng | Lưu ý |
| --- | --- | --- |
| `thenApply(fn)` | Biến đổi một kết quả `T -> U` | Không bắt đầu HTTP request mới trừ khi hàm tự làm vậy |
| `thenApplyAsync(fn, executor)` | Chuyển bước xử lý CPU nặng sang executor | Cần executor có giới hạn và xử lý rejection |
| `thenCompose(fn)` | Bước hai trả `CompletionStage<U>` và phụ thuộc kết quả bước một | Tránh kiểu lồng `CompletableFuture<CompletableFuture<U>>` |
| `thenCombine(other, fn)` | Hai kết quả độc lập, cần cả hai | Nếu một nhánh lỗi, stage kết hợp lỗi; không tự cancel nhánh kia |
| `allOf(futures...)` | Chờ tất cả futures hoàn tất | Kết quả là `CompletableFuture<Void>`; phải lấy giá trị từ từng future |
| `anyOf(futures...)` | Hoàn tất theo **future đầu tiên bất kể outcome** | Không bảo đảm chọn kết quả thành công |
| `applyToEither(other, fn)` | Nhận một nhánh hoàn tất **bình thường** theo contract của API | Không tự hủy request thua; cần chú ý khi hai nhánh lỗi |
| `handle((value,error) -> ...)` | Ánh xạ cả kết quả thành công và thất bại | Có thể vô tình biến lỗi thành thành công |
| `exceptionally(fn)` | Cung cấp fallback khi stage thất bại | Không dùng mặc định để che `503`/TLS lỗi |
| `whenComplete((value,error) -> ...)` | Quan sát/log/cleanup khi hoàn tất | Thường giữ outcome trước đó nếu observer không ném lỗi |
| `orTimeout(timeout,unit)` | Đánh dấu **chính future** thất bại khi quá hạn | Không bảo đảm dừng I/O gốc |
| `completeOnTimeout(value,timeout,unit)` | Hoàn tất future bằng giá trị fallback khi quá hạn | Có thể che trạng thái chưa biết của downstream |

Không có “one API fits all”: chọn combinator theo hợp đồng kết quả và cách quản lý lỗi, không chỉ vì cú pháp ngắn.

### 2.2. Stage đồng bộ hay bất đồng bộ?

```java
CompletableFuture<String> decoded = rawHttpResponse
    .thenApply(response -> parseSmallBody(response));

CompletableFuture<String> decodedElsewhere = rawHttpResponse
    .thenApplyAsync(
        response -> parseLargeBody(response), cpuExecutor);
```

`rawHttpResponse`, `parseSmallBody`, `parseLargeBody` và `cpuExecutor` là thành phần minh họa của ứng dụng. `thenApply` có thể chạy trên thread hoàn tất stage trước đó, hoặc ngay trên thread đăng ký callback khi stage đã hoàn tất; **không giả định đó luôn là main thread**. Tránh đặt tác vụ CPU lâu hoặc blocking I/O vào callback nếu không kiểm soát executor.

`thenApplyAsync` không có executor tường minh thường dùng cơ chế executor mặc định của `CompletableFuture` (phổ biến là ForkJoin common pool, với những ngoại lệ theo runtime). Đối với HTTP client production, **không** nên coi common pool là nơi an toàn để chứa hàng nghìn công việc blocking; dùng executor được quản lý hoặc HTTP transport async thực sự.

## 3. `thenCombine` cho hai kết quả độc lập

Hai cuộc gọi đọc có thể được khởi động trước khi kết hợp:

```java
record Product(String sku, String title) {}
record Price(java.math.BigDecimal amount, String currency) {}
record ProductWithPrice(Product product, Price price) {}

CompletableFuture<Product> product =
    catalogApi.getProductAsync("sku-42");
CompletableFuture<Price> price =
    pricingApi.getPriceAsync("sku-42");

CompletableFuture<ProductWithPrice> combined =
    product.thenCombine(
        price, ProductWithPrice::new);
```

`catalogApi`/`pricingApi` là adapter có phương thức async của ứng dụng. Chúng phải trả futures của request đã được khởi tạo theo transport, không cần chờ nhau trong code service. `thenCombine`:

1. Chỉ chạy hàm tạo `ProductWithPrice` khi **cả hai** tương ứng hoàn tất thành công.
2. Nếu một hoặc cả hai hoàn tất lỗi, stage kết hợp hoàn tất lỗi; nó không tạo `ProductWithPrice` hợp lệ.
3. **Không tự cancel** lời gọi còn lại, dù stage kết hợp cuối cùng không thể thành công.
4. Không quyết định giữ hay bỏ kết quả một phần; việc đó thuộc chính sách nghiệp vụ.

### 3.1. Hai futures có thực sự chạy song song?

```java
// Không phải fan-out song song:
Product p = catalogApi.getProductBlocking("sku-42");
Price q = pricingApi.getPriceBlocking("sku-42");
return new ProductWithPrice(p, q);
```

Ngược lại, code khởi tạo `CompletableFuture` từ hai HTTP async calls **trước** `thenCombine` thường cho phép I/O chồng lấp. Tuy nhiên, nếu adapter tạo future bằng một supplier mà chỉ làm việc khi callback khởi chạy, hoặc executor chỉ có một thread và các HTTP calls đều blocking, mức song song thực tế có thể bằng 1. Hãy đo concurrency và connection pool, không suy ra chỉ từ kiểu trả về.

## 4. `thenCompose` cho chuỗi phụ thuộc dữ liệu

Một lời gọi có thể cần dữ liệu từ lời gọi trước:

```java
CompletableFuture<CustomerDto> customer =
    orderApi.findOrderAsync("order-42")
        .thenCompose(order ->
            customerApi.findCustomerAsync(order.customerId()));
```

`OrderDto.customerId()` và `CustomerDto` thuộc hợp đồng ứng dụng. Nếu GET Order thất bại, lambda gọi Customer **không chạy**. Nếu Order thành công nhưng Customer thất bại, future cuối nhận lỗi Customer. Sử dụng `thenApply` ở đây sẽ tạo `CompletableFuture<CompletableFuture<CustomerDto>>`, khiến caller phải xử lý hai tầng future và dễ quên lỗi của inner stage.

### 4.1. Một đồ thị vừa tuần tự vừa song song

Một workflow thực:

1. Lấy Order để biết customer ID và danh sách item IDs.
2. Khi có Order, gọi **Customer** và **Shipping** song song.
3. Ghép ba kết quả.

```java
CompletableFuture<OrderSummary> operation =
    orderApi.findOrderAsync("order-42")
        .thenCompose(order -> {
            CompletableFuture<CustomerDto> customer =
                customerApi.findCustomerAsync(order.customerId());
            CompletableFuture<ShippingDto> shipping =
                shippingApi.findShippingAsync(order.id());

            return customer.thenCombine(
                shipping,
                (c, s) -> new OrderSummary(order, c, s));
        });
```

`OrderSummary` là DTO do ứng dụng định nghĩa. Đồ thị này chỉ gọi hai API phụ **sau khi Order thành công**, nhưng gọi Customer và Shipping **không phụ thuộc nhau**. Nếu muốn load hai nhánh dù một nhánh lỗi, cần quyết định riêng cách thu thập outcome.

```mermaid
flowchart TD
    A["GET Order"] --> B{"Order thành công?"}
    B -->|Không| E["Trả lỗi Order; không gọi tiếp"]
    B -->|Có| C["GET Customer"]
    B -->|Có| D["GET Shipping"]
    C --> F["thenCombine: OrderSummary"]
    D --> F
```

## 5. `allOf` cho ba hoặc nhiều lời gọi bắt buộc

`CompletableFuture.allOf(a,b,c)` tạo một future hoàn tất khi **tất cả** các futures đầu vào hoàn tất. Nếu ít nhất một future thất bại, future gộp sẽ thất bại (nguyên nhân lỗi được bọc theo cơ chế CompletableFuture).

```java
CompletableFuture<Product> product =
    catalogApi.getProductAsync("sku-42");
CompletableFuture<Price> price =
    pricingApi.getPriceAsync("sku-42");
CompletableFuture<Stock> stock =
    inventoryApi.getStockAsync("sku-42");

CompletableFuture<ProductView> view =
    CompletableFuture.allOf(product, price, stock)
        .thenApply(ignored -> new ProductView(
            product.join(), price.join(), stock.join()));
```

`Stock` và `ProductView` là DTO của ứng dụng. Vì `thenApply` ở đây **chỉ chạy khi `allOf` thành công**, `join()` của ba futures đã hoàn tất bình thường và không cần chờ thêm. Nhưng **đừng** hiểu `allOf` là phép gom tất cả giá trị; kết quả của nó là `Void`.

### 5.1. Một lỗi có làm `allOf` fail-fast không?

**Không nên coi `allOf` là cơ chế fail-fast/cancel-all.** Theo hợp đồng `allOf` của JDK, future gộp hoàn tất khi tất cả thành viên đã hoàn tất; nếu một thành viên lỗi nhưng thành viên khác vẫn chạy, không được giả định nó sẽ ngay lập tức hủy tất cả. Các nhánh đã bắt đầu vẫn có thể tiếp tục sử dụng connection, thread, quota và có thể ghi dữ liệu.

Trong tình huống một API chậm vô hạn, một nhánh lỗi nhanh vẫn không giúp toàn bộ fan-out kết thúc nếu không có timeout/deadline phù hợp. Vì vậy:

- Đặt **timeout transport** và **deadline tổng**.
- Có cơ chế cancel request thật nếu muốn ngừng các nhánh không còn hữu ích.
- Hạn chế fan-out/concurrency, không tạo 1.000 futures cùng lúc chỉ vì `allOf` chấp nhận varargs.
- Không giữ `allOf` duy nhất làm nơi biết tất cả nguyên nhân lỗi: nếu cần báo cáo từng nhánh, phải thu thập outcome riêng.

### 5.2. Giá trị đầu vào bằng mảng động

```java
List<CompletableFuture<Stock>> futures = itemIds.stream()
    .map(inventoryApi::getStockAsync)
    .toList();

CompletableFuture<Void> all =
    CompletableFuture.allOf(
        futures.toArray(CompletableFuture[]::new));

CompletableFuture<List<Stock>> stocks =
    all.thenApply(ignored ->
        futures.stream().map(CompletableFuture::join).toList());
```

Đoạn này minh họa cú pháp `allOf`, **không phải lời khuyên** lập tức gọi API cho 10.000 item IDs. Nếu danh sách có kích thước tùy ý, phải thêm bulkhead/admission control, chia batch có giới hạn hoặc dùng giao diện batch endpoint của downstream.

## 6. `anyOf`, `applyToEither` và cuộc đua kết quả

`anyOf` hoàn tất theo **bất cứ future đầu tiên** nào hoàn tất, kể cả trường hợp đó là **exception**:

```java
CompletableFuture<String> primary = fetchReplicaA();
CompletableFuture<String> secondary = fetchReplicaB();

CompletableFuture<Object> first =
    CompletableFuture.anyOf(primary, secondary);
```

Nếu replica A lỗi kết nối trong 2 ms còn replica B sẽ trả dữ liệu hợp lệ sau 15 ms, `anyOf` có thể **thất bại ngay theo A**. Nó không có hợp đồng “đợi first successful response”.

`applyToEither` được thiết kế để áp dụng hàm khi một trong hai stage hoàn tất **bình thường**:

```java
CompletableFuture<String> winner =
    primary.applyToEither(secondary, value -> value);
```

Tuy nhiên, xử lý cả hai nhánh lỗi, thứ tự hoàn tất và cancellation vẫn cần test theo contract/version. **Không dùng `applyToEither` để mặc định hedge các POST thanh toán**, bởi hai request có thể tạo hai tác dụng phía server. Hedging chỉ có ý nghĩa với thao tác có thể lặp an toàn, có quota/duplicate-suppression và đã chứng minh lợi ích tail latency.

**Quan trọng:** future thắng **không tự hủy** request thua. Nếu cần cancel loser, giữ handle đến HTTP calls/subscriptions và hiểu cancel chỉ là nỗ lực best effort; server có thể đã xử lý. Việc tạo hai request đồng thời còn tiêu hao thêm quota và retry budget.

## 7. Khi nào `join()` và `get()` ném exception?

| Cách chờ | Kết quả bình thường | Khi stage lỗi | Khi caller bị interrupt |
| --- | --- | --- | --- |
| `future.join()` | Trả `T` | Ném `CompletionException` (hoặc `CancellationException`) | Không khai báo `InterruptedException`; không nên dùng để thay một chỗ chờ interruptible |
| `future.get()` | Trả `T` | Ném `ExecutionException`; cancelled → `CancellationException` | Có thể ném `InterruptedException` |
| `future.get(timeout,unit)` | Trả `T` nếu kịp | Như `get()`, thêm `TimeoutException` khi **caller chờ quá lâu** | Có thể ném `InterruptedException` |

**`TimeoutException` của `get(timeout)` không tự hủy HTTP request đang chạy.** Nó chỉ cho biết caller không nhận kết quả trong thời gian chờ. Tương tự, `CompletableFuture.cancel(true)` của một `supplyAsync` blocking supplier không bảo đảm supplier bị interrupt (tham số `mayInterruptIfRunning` không điều khiển interruption theo cách `FutureTask` thông thường).

### 7.1. Không nuốt cờ interrupt khi chờ future

```java
try {
    ProductView result = view.get(3, TimeUnit.SECONDS);
    deliver(result);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new OperationCancelledException(
        "Caller interrupted while waiting for product view", ex);
} catch (TimeoutException ex) {
    throw new RemoteAggregationTimeoutException(
        "Product view deadline exceeded", ex);
} catch (ExecutionException ex) {
    throw new RemoteAggregationException(
        "Product view failed", ex.getCause());
}
```

`OperationCancelledException`, `RemoteAggregationTimeoutException` và `RemoteAggregationException` là các exception do ứng dụng định nghĩa. Không gộp cả ba thành HTTP `503` giả; `InterruptedException` thể hiện tín hiệu hủy thread, `TimeoutException` là chờ quá hạn, còn `ExecutionException` là computation thất bại.

Trong ứng dụng reactive, **tránh block event-loop thread** bằng `get`/`join`. Với ứng dụng imperative, có thể chờ tại ranh giới đã được tính vào deadline, bằng worker pool đủ giới hạn.

### 7.2. Gỡ lớp bọc exception để giữ nguyên nhân

```java
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;

static Throwable rootStageCause(Throwable error) {
    Throwable current = error;
    while ((current instanceof CompletionException ||
            current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
```

Hàm trên chỉ loại bỏ **hai wrapper của CompletableFuture**; đừng bóc tất cả `getCause()` vô điều kiện vì có thể làm mất tầng context hữu ích (ví dụ HTTP adapter đã phân loại status/path/partner). Đối với report người dùng, trả exception nghiệp vụ chuẩn hóa thay vì raw cause/message từ downstream.

## 8. `handle`, `exceptionally` và `whenComplete` khác nhau

### 8.1. `handle` nhìn cả thành công và thất bại

```java
CompletableFuture<String> safeResult = httpCall
    .handle((value, error) -> {
        if (error != null) {
            return "FALLBACK";
        }
        return value;
    });
```

Code sẽ biến **mọi lỗi** thành thành công mang chuỗi `"FALLBACK"`. Điều đó chỉ phù hợp khi downstream thật sự là dữ liệu tùy chọn và caller biết giá trị này không phải dữ liệu thật. Với service thanh toán, tồn kho bắt buộc, xác thực hoặc kiểm soát quota, **đây là phản mẫu nguy hiểm**.

### 8.2. `exceptionally` phục hồi có điều kiện

```java
CompletableFuture<Recommendations> recommendations =
    recommendationApi.findForCustomerAsync(customerId)
        .exceptionally(error -> {
            Throwable cause = rootStageCause(error);
            recordOptionalPartnerFailure(cause);
            return Recommendations.empty();
        });
```

`Recommendations.empty()` chỉ là fallback được chấp nhận nếu hợp đồng nói rằng **không có gợi ý vẫn có thể hiển thị trang**. Không dùng fallback này để che mất `401` (sai token), lỗi dữ liệu nhạy cảm hoặc sự cố cần audit; có thể phải chuyển một số lỗi lên thay vì tự hồi phục.

### 8.3. `whenComplete` phù hợp quan sát

```java
CompletableFuture<OrderDto> observed = orderFuture
    .whenComplete((order, error) -> {
        if (error == null) {
            recordPartnerSuccess("order-api");
        } else {
            recordPartnerFailure("order-api", rootStageCause(error));
        }
    });
```

`whenComplete` chủ yếu dùng cho metric/tracing/cleanup, **không phải công cụ tạo fallback**. Observer nên đơn giản, không block hay ném thêm exception. Nếu observer ném exception trên đường thành công, stage kết quả có thể trở thành thất bại do chính observer. Logging/metric failure không nên làm mất kết quả nghiệp vụ nếu policy không yêu cầu.

### 8.4. Fallback cũng là một lời gọi HTTP mới

`exceptionallyCompose(...)` có thể kích hoạt một stage mới khi lỗi:

```java
CompletableFuture<PriceDto> price =
    primaryPricing.getPriceAsync(sku)
        .exceptionallyCompose(error ->
            secondaryPricing.getPriceAsync(sku));
```

Đoạn này chỉ hợp lệ khi secondary có **cùng semantics**, cùng đơn vị tiền tệ/nguồn dữ liệu được công bố, có deadline và budget riêng; nếu cả hai là replica tương đương cũng cần tránh gọi lặp không giới hạn. Fallback sang một HTTP endpoint khác vẫn làm tăng lưu lượng. **Không coi fallback là miễn phí hoặc không cần tính trong retry/fan-out budget**.

## 9. Kiểu kết quả tường minh cho từng nhánh: không biến 503 thành null

Khi cần hiển thị kết quả **một phần**, thay vì dùng `exceptionally(error -> null)` rồi đoán null là “không có dữ liệu”, hãy chuẩn hóa trạng thái thành công/thất bại cho từng lời gọi.

Một mô hình Java 17 đơn giản:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;

public record CallOutcome<T>(T value, Throwable failure) {
    public boolean successful() {
        return failure == null;
    }

    public static <T> CompletableFuture<CallOutcome<T>> capture(
            CompletableFuture<T> source) {
        return source.handle((value, error) ->
            new CallOutcome<>(
                value, error == null ? null : unwrap(error)));
    }

    private static Throwable unwrap(Throwable error) {
        Throwable cause = error;
        while ((cause instanceof CompletionException ||
                cause instanceof ExecutionException)
                && cause.getCause() != null) {
            cause = cause.getCause();
        }
        return cause;
    }
}
```

`capture(...)` biến **một branch future** thành **future hoàn tất bình thường với thông tin outcome**, kể cả khi lời gọi gốc lỗi. Sau khi có các outcomes, coordinator chủ động quyết định:

| Nhánh | Hợp đồng | Khi thất bại |
| --- | --- | --- |
| Catalog | Bắt buộc để có tên/sku | Trả lỗi aggregate hoặc not-found đúng semantics |
| Pricing | Bắt buộc để đặt hàng | Không trả giá `0` mặc định; không cho đặt hàng |
| Inventory | Bắt buộc nếu quyết định cho phép mua | Không suy ra “còn hàng” từ lỗi `503` |
| Recommendations | Tùy chọn để hiển thị | Có thể hiển thị trang không có gợi ý, kèm degradation metadata |
| Reviews | Tùy chọn nếu hiển thị thông tin | Có thể giấu khối đánh giá và ghi metric |

**Điểm quan trọng:** `CallOutcome(value=null, failure=null)` chỉ là *future thành công với giá trị null*. Nếu API cam kết HTTP `200` phải có JSON object, hãy kiểm tra **ngay trong adapter** và chuyển thành `InvalidRemoteResponseException`, không để coordinator hiểu nhầm đó là dữ liệu bình thường.

### 9.1. Gom một nhánh bắt buộc và hai nhánh tùy chọn

```java
record ProductPage(
    ProductDto product,
    CallOutcome<ReviewsDto> reviews,
    CallOutcome<RecommendationsDto> recommendations) {}

CompletableFuture<ProductDto> product =
    catalogApi.getProductAsync("sku-42");
CompletableFuture<CallOutcome<ReviewsDto>> reviews =
    CallOutcome.capture(reviewApi.findAsync("sku-42"));
CompletableFuture<CallOutcome<RecommendationsDto>> suggested =
    CallOutcome.capture(recommendationApi.findAsync("sku-42"));

CompletableFuture<ProductPage> page =
    CompletableFuture.allOf(product, reviews, suggested)
        .thenApply(ignored ->
            new ProductPage(product.join(), reviews.join(), suggested.join()));
```

`ProductDto`, `ReviewsDto`, `RecommendationsDto` và các API adapter được định nghĩa theo hợp đồng ứng dụng. Nếu product thất bại, aggregate thất bại; nếu reviews lỗi nhưng product thành công, `ProductPage` vẫn có thể được tạo và chứa outcome lỗi reviews.

Lưu ý `allOf` vẫn đợi các nhánh được cung cấp hoàn tất; với nhánh tùy chọn rất chậm, phải đặt **deadline/timeout cho từng nhánh** để không khiến trang chính chờ vô hạn. Quy định rõ lỗi nào được degrade, lỗi nào phải đưa ra người dùng hoặc cảnh báo vận hành.

## 10. Khi cả ba nhánh lỗi: giữ được lỗi nào?

Nếu `allOf(a,b,c)` thất bại, `join()` của aggregate chỉ ném **một exception** (có thể là wrapper); nó **không tự trả danh sách đầy đủ mọi lỗi theo service**. Muốn điều tra cả Catalog/Pricing/Inventory cùng lúc, cần:

1. Gắn metric/tracing cho từng HTTP attempt.
2. Dùng `CallOutcome.capture` cho các nhánh nếu cần **báo cáo lỗi từng nhánh**.
3. Chờ toàn bộ outcomes (trong deadline) rồi gom `Map<String, PartnerFailure>` an toàn hoặc kiểu report có tên nhánh.
4. Chọn lỗi chính theo quy tắc ổn định (ví dụ Catalog bắt buộc > Pricing > Inventory, hoặc theo severity/contract), không dựa vào race ngẫu nhiên.
5. Không trả raw error body, Bearer token, URI query nhạy cảm cho người dùng.

```java
record FailureSummary(String partner, String category, int status) {}

// Pseudocode về điều phối, không phải DTO cụ thể của thư viện:
// capture(product), capture(price), capture(stock)
// allOf(captured...).thenApply(...)
//   -> đọc từng outcome
//   -> chuẩn hóa lỗi theo partner/method/status thực
//   -> áp policy mandatory/optional
//   -> trả domain result hoặc một lỗi aggregate có cấu trúc
```

**Không dùng `getNow(null)` để khảo sát tất cả futures ngay sau một lỗi** rồi xem những nhánh chưa hoàn tất là thất bại. Kết quả chưa có cần được phân biệt với lỗi thật; và nếu code cần đợi tất cả, phải có deadline.

## 11. JDK HttpClient.sendAsync: fan-out không cần bọc thêm supplyAsync

JDK `java.net.http.HttpClient` hỗ trợ `sendAsync(HttpRequest, BodyHandler)`, trả về `CompletableFuture<HttpResponse<T>>`. Đây là đường bắt đầu tự nhiên cho HTTP requests async.

Không làm:

```java
// Phản mẫu: sendAsync đã trả Future; không cần dành một worker
// chỉ để tạo và chờ lại future.
CompletableFuture<HttpResponse<String>> response =
    CompletableFuture.supplyAsync(
        () -> http.sendAsync(request,
            HttpResponse.BodyHandlers.ofString()).join(),
        blockingExecutor);
```

Code trên tiêu tốn một worker để chờ future, làm giảm lợi ích async và có thể gây thread starvation khi số request lớn. Hãy **trả về và kết hợp future gốc**, chỉ offload phần CPU/blocking thực sự cần.

### 11.1. Adapter async với phân loại HTTP status và JSON

Đoạn code sau minh họa một adapter đủ cụ thể để tái sử dụng trong nhiều tổ hợp. Lưu ý JDK HTTP client **không mặc nhiên ném exception khi nhận HTTP 404/503**; response có status phải được phân loại tại adapter.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public final class JsonHttpGateway {
    private final HttpClient http;
    private final ObjectMapper mapper;

    public JsonHttpGateway(HttpClient http, ObjectMapper mapper) {
        this.http = http;
        this.mapper = mapper;
    }

    public <T> CompletableFuture<T> getJson(
            URI approvedUri, Class<T> bodyType) {
        HttpRequest request = HttpRequest.newBuilder(approvedUri)
            .timeout(Duration.ofSeconds(2))
            .header("Accept", "application/json")
            .GET()
            .build();

        return http.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8))
            .thenApply(response -> {
                int status = response.statusCode();
                if (status != 200) {
                    throw new CompletionException(
                        new RemoteHttpException(status));
                }
                String json = response.body();
                if (json == null || json.isBlank()) {
                    throw new CompletionException(
                        new InvalidRemoteResponseException(
                            "HTTP 200 without required JSON"));
                }
                try {
                    return mapper.readValue(json, bodyType);
                } catch (JsonProcessingException ex) {
                    throw new CompletionException(
                        new InvalidRemoteResponseException(
                            "Invalid JSON from partner", ex));
                }
            });
    }

    public static final class RemoteHttpException
            extends RuntimeException {
        private final int httpStatus;

        public RemoteHttpException(int httpStatus) {
            super("Remote HTTP status " + httpStatus);
            this.httpStatus = httpStatus;
        }
        public int httpStatus() { return httpStatus; }
    }

    public static final class InvalidRemoteResponseException
            extends RuntimeException {
        public InvalidRemoteResponseException(String message) {
            super(message);
        }
        public InvalidRemoteResponseException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

**Điều ví dụ chưa tự giải quyết:** URI phải được kiểm tra scheme/host trước khi gọi để chống SSRF; body handler `ofString()` có thể giữ toàn bộ response trong bộ nhớ, cần giới hạn size khi response lớn; kết nối, TLS, proxy, per-partner quota, observation, header xác thực và overall deadline phải được cấu hình ở tầng thích hợp.

### 11.2. Tạo fan-out từ ba lời gọi HTTP thật

```java
import java.math.BigDecimal;
import java.net.URI;
import java.util.concurrent.CompletableFuture;

record CatalogDto(String sku, String title) {}
record PriceDto(String sku, BigDecimal amount, String currency) {}
record InventoryDto(String sku, int available) {}
record ProductView(
    CatalogDto catalog, PriceDto price, InventoryDto inventory) {}

JsonHttpGateway gateway =
    new JsonHttpGateway(sharedHttpClient, jacksonObjectMapper);

CompletableFuture<CatalogDto> catalog = gateway.getJson(
    URI.create("https://catalog.partner.example/v1/products/sku-42"),
    CatalogDto.class);
CompletableFuture<PriceDto> price = gateway.getJson(
    URI.create("https://prices.partner.example/v1/prices/sku-42"),
    PriceDto.class);
CompletableFuture<InventoryDto> inventory = gateway.getJson(
    URI.create("https://stock.partner.example/v1/stock/sku-42"),
    InventoryDto.class);

CompletableFuture<ProductView> result =
    CompletableFuture.allOf(catalog, price, inventory)
        .thenApply(ignored ->
            new ProductView(
                catalog.join(), price.join(), inventory.join()));
```

`sharedHttpClient` và `jacksonObjectMapper` là các instance được cấu hình/tái sử dụng bởi ứng dụng. URI trong ví dụ là literal cố định để tập trung vào fan-out; khi SKU đến từ người dùng, hãy validate và encode thành path variable theo contract, **không nối input chưa kiểm tra vào raw URI hoặc thay origin tùy ý**.

Với một HTTP request trả `503`, `JsonHttpGateway` chuyển thành `RemoteHttpException`; với response `200` nhưng JSON sai, chuyển thành `InvalidRemoteResponseException`. Cả hai lỗi có thể khiến aggregate thất bại, nhưng **không được gắn nhãn như nhau** trong retry policy và metric.

## 12. RestClient blocking + supplyAsync: dùng có kiểm soát

`RestClient` của Spring là HTTP client **đồng bộ**. Nếu business API phải fan-out song song từ một hệ thống imperative, có thể đặt lời gọi vào executor hữu hạn:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;

CompletableFuture<OrderDto> order = CompletableFuture.supplyAsync(
    () -> orderRestClient.get()
        .uri("/v1/orders/{id}", "order-42")
        .retrieve()
        .body(OrderDto.class),
    partnerBlockingExecutor);

CompletableFuture<CustomerDto> customer = CompletableFuture.supplyAsync(
    () -> customerRestClient.get()
        .uri("/v1/customers/{id}", "c-7")
        .retrieve()
        .body(CustomerDto.class),
    partnerBlockingExecutor);

CompletableFuture<AggregateDto> combined =
    order.thenCombine(customer, AggregateDto::new);
```

`orderRestClient`/`customerRestClient` là các `RestClient` đã cấu hình; `partnerBlockingExecutor` là executor có giới hạn do ứng dụng quản lý. `OrderDto`, `CustomerDto` và `AggregateDto` là DTO thuộc ứng dụng.

### 12.1. Vì sao cần bounded executor?

Mỗi `RestClient.retrieve().body(...)` đang chờ mạng có thể giữ một worker thread. Nếu có 2.000 fan-out operations với 3 nhánh thì có thể xuất hiện nhu cầu rất nhiều blocking tasks; **không** tạo thread/executor mới cho từng request.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor partnerBlockingExecutor =
    new ThreadPoolExecutor(
        16, 16, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(64),
        new ThreadPoolExecutor.AbortPolicy());
```

Giới hạn 16 worker/64 queued jobs chỉ là ví dụ. Tầng caller phải xử lý `RejectedExecutionException` khi queue đầy, không chuyển nó sang một queue vô hạn khác. Kích thước pool còn phải cân bằng với HTTP connection pool, limit per route, số downstream instances, SLA và quota.

**Chú ý:** `CompletableFuture.supplyAsync` không tự chuyển `RestClient` thành non-blocking. Nó chỉ chuyển công việc blocking sang một thread khác. Nếu hệ thống cần hàng nghìn kết nối đồng thời mà ít worker, có thể cân nhắc `HttpClient.sendAsync` hoặc `WebClient` thay vì tăng executor vô hạn.

### 12.2. Lỗi từ supplier được chuyển thế nào?

`HttpStatusCodeException` hoặc `ResourceAccessException` phát ra từ `RestClient` có thể khiến future kết thúc exceptionally. `join` thường bọc trong `CompletionException`. Đừng nuốt lỗi bằng `.exceptionally(error -> null)` rồi biến `503` thành “không tìm thấy”.

Nếu một nhánh lỗi, nhánh đang chạy vẫn có thể tiếp tục trong executor. `combined.cancel(true)` **không bảo đảm interrupt** các blocking suppliers đã được lên lịch qua `supplyAsync`. Muốn hủy/giới hạn I/O, dùng timeout của transport và mechanism abort/cancel nếu client thực tế cung cấp.

## 13. WebClient reactive: khi nào nên giữ Mono thay vì đổi qua CompletableFuture?

`WebClient` dùng Reactor `Mono`/`Flux`. Khi cả call chain đã reactive, `Mono.zip(...)` thường tự nhiên hơn chuyển hết sang `CompletableFuture` rồi quay về Mono:

```java
Mono<ProductView> product = Mono.zip(
    catalogWebClient.get()
        .uri("/v1/products/{sku}", "sku-42")
        .retrieve()
        .bodyToMono(CatalogDto.class),
    priceWebClient.get()
        .uri("/v1/prices/{sku}", "sku-42")
        .retrieve()
        .bodyToMono(PriceDto.class),
    stockWebClient.get()
        .uri("/v1/stock/{sku}", "sku-42")
        .retrieve()
        .bodyToMono(InventoryDto.class),
    ProductView::new);
```

`catalogWebClient`, `priceWebClient` và `stockWebClient` là các WebClient riêng đúng origin/credential. Khi `Mono.zip` nhận lỗi, combinator có thể phát error và hủy subscription của những nhánh khác theo ngữ nghĩa Reactor; **cancel subscription vẫn không bảo đảm server chưa xử lý HTTP**. Nếu nhánh hoàn tất rỗng (ví dụ HTTP `204`), zip có thể không có dữ liệu để tạo kết quả; phải phân biệt empty hợp lệ và invalid response ở adapter.

Nếu cần giao tiếp với API nhận `CompletableFuture`, `Mono.toFuture()` có thể tạo bridge:

```java
CompletableFuture<OrderDto> future = orderWebClient.get()
    .uri("/v1/orders/{id}", "order-42")
    .retrieve()
    .bodyToMono(OrderDto.class)
    .toFuture();
```

Bridge có ngữ nghĩa subscription/cancellation riêng và cần được kiểm thử theo Reactor version. **Không coi việc future bị cancel là bằng chứng TCP socket đã đóng hay server rollback.** Không gọi `block()` trên event-loop thread để lấy kết quả sớm.

## 14. Timeout và cancellation khi có nhiều futures

Khi fan-out ba nhánh, ngoài timeout của từng HTTP request phải có **deadline chung** cho cả logical operation. Ví dụ:

- Caller cho phép tối đa 2 giây.
- Catalog dự kiến 150 ms, Pricing 200 ms, Inventory 600 ms.
- Không nhánh nào được vô hạn giữ response/body.
- Khi deadline hết, request không còn hữu ích; cần dừng phát sinh retry và nỗ lực cancel các I/O còn chạy.

```mermaid
sequenceDiagram
    participant U as Caller
    participant F as Fan-out coordinator
    participant C as Catalog
    participant P as Pricing
    participant I as Inventory
    U->>F: load product (deadline 2s)
    par Các GET độc lập
        F->>C: GET Catalog
        C-->>F: HTTP 200
    and
        F->>P: GET Pricing
        P-->>F: HTTP 200
    and
        F->>I: GET Inventory
        Note over I: Chậm / mạng bất thường
    end
    Note over F: Deadline đến: chuyển outcome<br/>thành timeout, yêu cầu cancel còn lại
    F-->>U: Timed out / degraded theo contract
    Note over I: Cancel client không chứng minh<br/>server đã dừng xử lý
```

### 14.1. `orTimeout` không dừng I/O theo mặc định

```java
CompletableFuture<ProductView> viewWithDeadline =
    result.orTimeout(2, TimeUnit.SECONDS);
```

Đây là một deadline **ở trạng thái CompletableFuture**: khi hết hạn, future sẽ hoàn tất exceptionally với `TimeoutException` nếu chưa hoàn tất. Tuy nhiên:

- `orTimeout` hoạt động trên **chính future nhận method** (không tạo một bản sao độc lập để chỉ hủy wrapper), nên các người dùng chung future đó sẽ thấy kết quả timeout.
- **Không bảo đảm** các underlying HTTP calls đã bị cancel hoặc đóng socket.
- `thenApply`/`thenCombine` có thể có callback vẫn đang chạy CPU; timeout không “giết” callback.
- Nếu muốn hủy, phải giữ handle các network requests hoặc gọi API cancellation phù hợp, với hiểu biết về race và cleanup.

`completeOnTimeout(fallback,...)` cũng không dừng I/O; nó còn có thể làm lỗi `503`/độ trễ bị che bởi fallback nếu dùng sai. Không áp fallback `Inventory(available=999)` chỉ để aggregate kịp deadline.

### 14.2. Không đặt per-attempt deadline thay cho total deadline

Nếu mỗi nhánh có 1 giây timeout và retry 3 attempts, một logical call có thể kéo dài nhiều giây cộng backoff. Với toàn bộ fan-out, phải tính **deadline xuyên các retries**, không phải cho lại đầy đủ thời gian ở mỗi tầng.

Với JDK HTTP client có `HttpRequest.Builder.timeout(...)`, đặt request timeout hữu hạn cho mỗi attempt; nếu có retry wrapper thì thời gian còn lại của **operation** phải quyết định timeout của attempt tiếp theo. HTTP `429` cùng `Retry-After` vượt remaining deadline phải khiến operation dừng retry, không gửi lại sớm hơn server yêu cầu.

### 14.3. `cancel(true)` và side effects

`CompletableFuture.cancel(true)` của computation tạo bằng `supplyAsync` thường chỉ thay trạng thái future; tham số `true` **không bảo đảm interrupt supplier** như `FutureTask`. Với JDK `HttpClient.sendAsync`, việc cancel future có thể yêu cầu hủy exchange theo behavior của JDK/transport, nhưng cần kiểm tra phiên bản và không suy ra request chưa tới server.

Nếu phải hủy từng HTTP call có handle rõ, OkHttp cung cấp `Call.cancel()`. Với WebClient, cancel subscription có thể yêu cầu connector dừng I/O. Với `RestClient` blocking, khả năng abort request tùy request factory; phải cấu hình connect/read timeout phù hợp.

**Kết luận thực dụng:** timeout kết quả, cancellation của computation và cancellation của transport là **ba cơ chế khác nhau**. Thiết kế cần cả ba khi SLA và tài nguyên đòi hỏi.

## 15. Giới hạn số lời gọi đồng thời: fan-out không có nghĩa mở vô hạn request

Fan-out giảm thời gian chờ của **một** logical request nhưng làm số HTTP calls đang chạy tăng. Nếu API nhận 200 logical requests/giây, mỗi request gọi 4 downstream endpoints và các cuộc gọi có thời gian trung bình 0,5 giây, lưu lượng ban đầu có thể khoảng **800 HTTP calls/giây** phân bố qua các đối tác; số in-flight trung bình theo xấp xỉ Little's law có thể gần **400** nếu hệ thống ở trạng thái ổn định. Khi độ trễ tăng lên 2 giây, mức in-flight tương ứng có thể lên khoảng 1.600 nếu không giới hạn.

Đây chỉ là mô hình để nghĩ về năng lực, **không** phải kết quả benchmark của một library. Với queue, retry, nhiều routes và connection pooling, phải đo thực tế.

### 15.1. Chọn giới hạn ở đúng tầng

| Giới hạn | Bảo vệ cái gì? | Không tự bảo đảm |
| --- | --- | --- |
| **Per-partner in-flight permit** | Không gửi quá nhiều logical calls tới một đối tác | Không thay max pool connections hoặc rate limit |
| **HTTP connection pool** | Giới hạn sockets/streams/connection acquisition | Không nhất thiết giới hạn tổng HTTP/2 streams hay RPS |
| **Thread pool / executor queue** | Ngăn cạn worker và queue vô hạn với blocking calls | Không thay HTTP timeout |
| **Rate limiter** | Số attempts/requests mỗi giây | Không hạn chế số in-flight khi latency tăng |
| **Bulkhead** | Cô lập một downstream lỗi khỏi đối tác khác | Không tự giải quyết idempotency |
| **Retry budget** | Lưu lượng phát sinh ngoài attempts gốc | Không thay concurrency/connection limit |
| **Circuit breaker** | Giảm gọi downstream đang có nhiều lỗi | Không chứng minh endpoint đã sẵn sàng trở lại |

Với **HTTP/2 multiplexing**, số streams đang xử lý có thể vượt số TCP connections. Vì vậy không lấy `maxConnections = 20` rồi suy ra hệ thống chỉ có tối đa 20 HTTP requests đồng thời. Hành vi phụ thuộc transport, HTTP version và giới hạn stream.

### 15.2. Một lớp giới hạn admission cho JDK async HTTP

Ví dụ tạo một `Semaphore` dùng chung theo đối tác. Nếu đã đủ `24` calls in flight, adapter **từ chối ngay** thay vì chất thêm công việc vào một queue vô hạn:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

public final class LimitedHttpGateway {
    private final HttpClient http;
    private final Semaphore inFlight = new Semaphore(24);

    public LimitedHttpGateway(HttpClient http) {
        this.http = http;
    }

    public CompletableFuture<String> get(URI approvedUri) {
        HttpRequest request = HttpRequest.newBuilder(approvedUri)
            .timeout(Duration.ofSeconds(3))
            .GET()
            .build();

        if (!inFlight.tryAcquire()) {
            return CompletableFuture.failedFuture(
                new RejectedExecutionException(
                    "Partner concurrency limit reached"));
        }

        CompletableFuture<HttpResponse<String>> network;
        try {
            network = http.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());
        } catch (RuntimeException error) {
            inFlight.release();
            return CompletableFuture.failedFuture(error);
        }

        // Gắn release với network future thực, không với một
        // dependent future mà caller có thể cancel sớm.
        network.whenComplete((response, error) ->
            inFlight.release());

        return network.thenApply(response -> {
            if (response.statusCode() != 200) {
                throw new JsonHttpGateway.RemoteHttpException(
                    response.statusCode());
            }
            return response.body();
        });
    }
}
```

**Điểm cần để ý trong ví dụ:**

- `Semaphore` sống theo **instance của adapter**, không tạo mới cho mỗi request.
- `tryAcquire()` tránh block caller/event-loop lúc không còn slot. Tầng API quyết định trả lỗi quá tải, backpressure hay một queue hữu hạn theo kiến trúc.
- Permit được trả khi **network future gốc** hoàn tất, không đợi phần parse/aggregation; điều này phù hợp để giới hạn lời gọi network đang theo dõi, nhưng **không phải** một cơ chế đo chính xác thời điểm socket vật lý đã được đóng sau cancellation.
- HTTP `503` là kết quả do server gửi; `RejectedExecutionException` là **local admission rejection**, không được giả mạo thành “đối tác trả 503” trong metric.
- Nếu `sendAsync` tiếp tục có retry hoặc connection recovery bên trong, một permit có thể bao phủ nhiều network exchanges. Phải kiểm tra transport và giới hạn attempts.
- Đoạn mã **không** ngăn một caller giữ nhiều futures của cùng partner đã tạo từ những adapter khác; muốn giới hạn thực sự phải dùng chung đúng limiter.
- Nếu callback `whenComplete` chỉ release permit như trên, hãy tránh bổ sung logic có thể ném lỗi hoặc block bên trong cleanup callback.

Khi cần giới hạn theo cụm nhiều instance, mỗi instance cấp 24 permits không bảo đảm tổng 24 requests trên cả cluster. Có thể chia quota theo instance hoặc dùng admission/rate limit phân tán, với chính sách xử lý khi chính hệ thống giới hạn bị lỗi.

### 15.3. Vì sao không nên cho worker đứng chờ semaphore hàng loạt?

```java
// Phản mẫu khi chạy trên event-loop hoặc common pool quá nhỏ:
CompletableFuture.supplyAsync(() -> {
    permits.acquireUninterruptibly();
    try {
        return blockingHttpCall();
    } finally {
        permits.release();
    }
});
```

Ở đây worker bị chặn **trước cả HTTP call**, có thể làm cạn thread, khiến các task quan trọng khác (như completion/cancellation) không được chạy. `acquireUninterruptibly()` còn bỏ qua yêu cầu hủy khi chờ permit. Nếu cần queue, hãy dùng bounded executor/async semaphore hoặc scheduler quản lý hữu hạn, có deadline và cơ chế hủy đúng.

## 16. Chính sách lỗi cho fan-out: fail toàn bộ, degrade hay đối soát?

Chỉ khi phân biệt rõ **ý nghĩa từng nhánh**, coordinator mới có thể phản ứng đúng với kết quả bất đồng bộ.

### 16.1. Mô hình quyết định

```mermaid
flowchart TD
    A["Một branch HTTP kết thúc"] --> B{"Thành công và dữ liệu hợp lệ?"}
    B -->|Có| C["Giữ kết quả của branch"]
    B -->|Không| D{"Branch bắt buộc?"}
    D -->|Không| E{"Được degrade với lỗi này?"}
    E -->|Có| F["Ghi partial outcome + metric,<br/>trả dữ liệu còn lại"]
    E -->|Không| G["Chuyển thành aggregate failure"]
    D -->|Có| H{"Có thể retry an toàn,<br/>còn budget/deadline?"}
    H -->|Có| I["Retry tại một tầng sở hữu retry"]
    H -->|Không| G
    I --> B
    C --> J["Ghép kết quả khi đủ điều kiện"]
    F --> J
```

**Chọn không degrade** khi thiếu thông tin khiến quyết định nghiệp vụ nguy hiểm. Ví dụ giá là bắt buộc cho thanh toán; tồn kho là bắt buộc để hứa giao hàng; còn block “Sản phẩm tương tự” có thể được bỏ qua.

### 16.2. Bảng phân loại lỗi từ từng branch

| Lỗi quan sát | Ý nghĩa | Xử lý gợi ý |
| --- | --- | --- |
| HTTP `200` + JSON hợp lệ | Thành công theo giao thức | Validate DTO/field theo hợp đồng |
| HTTP `204` | Thành công không có body | Chỉ chấp nhận với API có contract không body |
| HTTP `404` ở endpoint tra cứu bắt buộc | Có thể không tìm thấy tài nguyên | Map theo contract, không tự xem mọi 404 là “rỗng” |
| HTTP `401`/`403` | Xác thực/quyền | Không che mất bằng fallback thông thường; cảnh báo về credential |
| HTTP `409`/`412` | Xung đột hoặc precondition | Không tự bỏ ETag rồi retry |
| HTTP `429`/`503` | Quota/tạm thời | Retry có giới hạn nếu đúng method và còn deadline |
| HTTP `502`/`504` | Lỗi gateway/upstream | Cân nhắc retry có budget theo policy |
| DNS/TLS/connect/read timeout | Transport failure | Không bịa HTTP status; phân loại riêng |
| HTTP `200` nhưng JSON hỏng | Vi phạm response contract | Không trả một DTO mặc định giả |
| Future bị cancel | Caller/tầng điều phối không cần kết quả | Không tiếp tục retry; cleanup I/O |
| Local bulkhead rejection | Tải tại client đã vượt ngưỡng | Từ chối/điều phối tải; không ghi là HTTP 503 của đối tác |

### 16.3. Có cần đợi tất cả kết quả khi một nhánh bắt buộc lỗi?

Có hai chính sách khác nhau, đều có thể hợp lệ:

- **Wait-all:** đợi các nhánh (trong deadline), thu thập đầy đủ trạng thái và lỗi; phù hợp batch reporting, consistency checks, bảng tổng hợp nhiều nguồn.
- **Fail-fast có cancel:** kết thúc logical operation sớm khi một nhánh bắt buộc lỗi, yêu cầu hủy những HTTP calls không còn hữu ích; phù hợp latency-sensitive read nhưng phức tạp hơn.

`CompletableFuture.allOf` cung cấp **wait-all completion** chứ không tự triển khai “fail-fast có cancel”. Nếu muốn fail-fast, cần controller riêng quản lý trạng thái hoàn tất một lần và handle từng request để hủy. Việc hủy không bảo đảm server rollback; **đặc biệt không tự cancel một chuỗi các POST đã có side effect rồi xem cả workflow chưa xảy ra**.

### 16.4. Workflow có nhiều side effects cần saga hoặc compensation

Ví dụ một order workflow gọi đồng thời:

1. Trừ kho.
2. Trừ hạn mức khách hàng.
3. Đặt lịch giao hàng.

Nếu trừ kho thành công nhưng hai nhánh khác thất bại, `allOf` thất bại **không hoàn tác** việc trừ kho. Cần transaction/outbox/saga/compensation/idempotency theo hợp đồng của từng dịch vụ. HTTP futures chỉ giải quyết **điều phối kết quả và concurrency**, không thay thế distributed transaction.

## 17. Retry ở nhiều branch có thể khuếch đại tải

Một logical request fan-out 4 API. Mỗi API có max 3 attempts; controller ngoài còn retry cả aggregate 3 lần. Trong tình huống toàn bộ downstream lỗi theo điều kiện, **mỗi downstream có thể nhận tối đa 9 attempts**, tổng across four destinations là **36 network attempts** cho một ý định (bỏ qua transport recovery ẩn). Nếu caller gửi tiếp vì timeout, số này còn tăng.

```mermaid
flowchart LR
    C["Logical request"] --> O["Outer retry<br/>tối đa 3"]
    O --> F["Fan-out 4 API"]
    F --> A["API A<br/>inner max 3"]
    F --> B["API B<br/>inner max 3"]
    F --> D["API C<br/>inner max 3"]
    F --> E["API D<br/>inner max 3"]
```

Khi fan-out nhiều nhánh, cần:

1. Xác định **retry owner** cho mỗi downstream operation và loại bỏ retry application-level chồng nhau.
2. Giới hạn **tổng attempts**, phân biệt max attempts (gồm attempt đầu) với max retries (chỉ attempt bổ sung).
3. Dùng **retry budget** theo downstream hoặc nhóm đích, không tạo token bucket mới cho từng future.
4. Dùng jitter/backoff và tôn trọng `Retry-After`; nếu remaining deadline không đủ để chờ yêu cầu của server thì **không retry sớm**.
5. Không retry POST/PATCH có side effect nếu thiếu idempotency key/đối soát, kể cả khi future bị timeout.
6. Đếm network exchanges thực tế ở HTTP stub/gateway, không chỉ số futures được tạo.

### 17.1. Fallback cũng có thể là retry trá hình

```java
CompletableFuture<PriceDto> price = primaryPrice()
    .exceptionallyCompose(error -> secondaryPrice());
```

Nếu `secondaryPrice()` gọi đúng cùng endpoint qua một SDK khác, đây là **thêm một network attempt**, dù method không có chữ “retry”. Nếu fallback gọi hai endpoints giá **không đồng nhất dữ liệu**, nó còn có thể tạo kết quả mâu thuẫn. Bảo đảm contract tương đương, timestamp/currency và budget khi thực sự cho phép.

## 18. Observability khi tổng hợp nhiều HTTP calls

Một fan-out phải giữ **mối liên hệ giữa logical request và từng HTTP attempt**. Để điều tra p99 cao, cần biết nhánh nào chậm, nhánh nào timeout, connection pool nào pending, và có retry ẩn hay không.

| Metric/thuộc tính | Trọng tâm |
| --- | --- |
| `aggregate_requests_total` | Số logical fan-out operations |
| `aggregate_duration_seconds` | Tổng latency khi trả combined/partial/error result |
| `branch_requests_total{partner,operation,outcome}` | Tần suất từng nhánh và loại outcome |
| `branch_duration_seconds{partner,operation}` | Latency từng downstream call |
| `http_attempts_total{partner,method}` | Network attempts, nếu instrumentation đo được |
| `retry_attempts_total` | Attempts bổ sung; không đếm fan-out ban đầu thành retry |
| `partial_results_total` | Số aggregate trả dữ liệu một phần |
| `branch_timeout_total` / `cancel_requested_total` | Timeout và yêu cầu hủy (không phải đã đóng socket) |
| `pool_leased`, `pool_pending`, `executor_queue_depth` | Mức nghẽn tài nguyên |
| `admission_rejected_total` | Số calls bị bulkhead/queue từ chối |

### 18.1. Một trace có thể bao gồm nhiều nhánh song song

```text
trace_id=trace-abc
logical_operation=product-view
aggregate_status=degraded
aggregate_duration_ms=640

branch=catalog  method=GET route=/v1/products/{sku}
  outcome=success http_status=200 duration_ms=125 attempt=1

branch=pricing  method=GET route=/v1/prices/{sku}
  outcome=success http_status=200 duration_ms=205 attempt=1

branch=reviews  method=GET route=/v1/reviews/{sku}
  outcome=timeout http_status=absent duration_ms=600
```

Đây là **định dạng log minh họa**, không phải metric names cố định của Micrometer/Spring. Không dùng raw SKU, customer ID, Bearer token, cookies, URI query nhạy cảm hoặc JSON response làm metric label.

### 18.2. ThreadLocal/MDC không tự đi cùng CompletableFuture

Các callback `thenApply`/`whenComplete` có thể chạy trên những threads khác nhau. Nếu logging dùng SLF4J MDC/ThreadLocal, context từ thread caller **không tự động** xuất hiện ở mọi callback. Cần sử dụng context propagation/instrumentation của framework tương ứng hoặc truyền context bất biến một cách tường minh.

Không lưu “current user/token/trace” vào static mutable field để callback đọc; nhiều logical requests chạy cùng lúc sẽ ghi đè thông tin và có thể làm **rò credential giữa tenant**. Với Spring Security, propagation của security context phải được cấu hình theo mô hình execution thực; không suy ra từ kiểu `CompletableFuture`.

### 18.3. Chú ý retry và fan-out khác nhau

Ba HTTP requests đầu tới ba đối tác khác nhau trong một product view là **fan-out bình thường**, không phải amplification ratio 3. Nếu mỗi nhánh thử thêm hai lần mới thành công, mới có retry attempts. Dùng operation key và partner labels (có số lượng hữu hạn) để phân biệt.

## 19. Kiểm thử CompletableFuture không phụ thuộc may rủi scheduling

Nên chia kiểm thử thành hai lớp:

- **Unit test deterministic** với `new CompletableFuture<>()`, `complete`, `completeExceptionally` và latch: xác minh combinator/error policy/cancellation semantics mà không phụ thuộc mạng.
- **Integration test bằng HTTP stub thật**: xác minh `sendAsync`, HTTP status, số request, timeout/body và cách adapter giữ lỗi. Với TLS/proxy/reset cần thêm HTTPS stub hoặc fault injection đúng transport.

### 19.1. JUnit 5: `thenCombine` chỉ kết thúc khi cả hai có kết quả

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

class CompletableFutureCombineTest {
    @Test
    void combinesOnlyAfterBothFuturesSucceed() {
        CompletableFuture<String> product = new CompletableFuture<>();
        CompletableFuture<Integer> quantity = new CompletableFuture<>();

        CompletableFuture<String> view = product.thenCombine(
            quantity, (name, count) -> name + ":" + count);

        quantity.complete(7);
        assertFalse(view.isDone());

        product.complete("sku-42");
        assertEquals("sku-42:7", view.join());
    }
}
```

Không cần `Thread.sleep` để hy vọng một future chạy trước. Test điều khiển thứ tự hoàn tất rõ ràng bằng `complete(...)`.

### 19.2. JUnit 5: `allOf` không tự hủy sibling khi một nhánh lỗi

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import org.junit.jupiter.api.Test;

class CompletableFutureAllOfTest {
    @Test
    void waitsForOtherBranchAfterOneFails() {
        CompletableFuture<String> failed = new CompletableFuture<>();
        CompletableFuture<String> stillPending = new CompletableFuture<>();

        CompletableFuture<Void> all =
            CompletableFuture.allOf(failed, stillPending);

        failed.completeExceptionally(
            new IllegalStateException("pricing HTTP 503"));

        assertFalse(all.isDone());
        assertFalse(stillPending.isCancelled());

        stillPending.complete("catalog OK");

        assertThrows(CompletionException.class, all::join);
        assertFalse(stillPending.isCancelled());
    }
}
```

Test làm rõ điều **không có**: `allOf` không tự cancel branch còn lại. Nếu thiết kế muốn fail-fast có cancel, code điều phối phải triển khai riêng và có kiểm thử network cancellation.

### 19.3. JUnit 5: lưu kết quả lỗi riêng của nhánh tùy chọn

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

class CallOutcomeTest {
    @Test
    void capturesOptionalBranchFailureWithoutLosingItsCause() {
        CompletableFuture<String> reviews =
            CompletableFuture.failedFuture(
                new IllegalArgumentException("unexpected payload"));

        CallOutcome<String> outcome =
            CallOutcome.capture(reviews).join();

        assertFalse(outcome.successful());
        assertNull(outcome.value());
        assertInstanceOf(
            IllegalArgumentException.class, outcome.failure());
    }
}
```

Không dùng `CallOutcome` của một optional branch để trả kết quả “success” cho **mandatory** branch lỗi. Coordinator quyết định dựa trên policy đã định nghĩa, không dựa vào việc `capture(...)` khiến future bên ngoài hoàn tất bình thường.

### 19.4. HTTP stub: kiểm tra fan-out và lỗi HTTP 503 thật

Ví dụ dùng **JUnit 5 + OkHttp MockWebServer** và JDK `HttpClient.sendAsync`. Các đường dẫn trong `Dispatcher` giúp test **không phụ thuộc thứ tự request được gửi**. Test không cần Jackson; nó xác minh tầng transport/status/aggregation:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class AsyncHttpFanoutTest {
    static CompletableFuture<String> getBody(
            HttpClient http, URI uri) {
        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(2))
            .GET()
            .build();
        return http.sendAsync(
                request, HttpResponse.BodyHandlers.ofString())
            .thenApply(response -> {
                if (response.statusCode() != 200) {
                    throw new CompletionException(
                        new JsonHttpGateway.RemoteHttpException(
                            response.statusCode()));
                }
                return response.body();
            });
    }

    @Test
    void allThreeIndependentGetRequestsReachHttpServer()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                return switch (request.getPath()) {
                    case "/catalog" -> new MockResponse()
                        .setResponseCode(200).setBody("CAT");
                    case "/pricing" -> new MockResponse()
                        .setResponseCode(200).setBody("PRICE");
                    case "/stock" -> new MockResponse()
                        .setResponseCode(200).setBody("STOCK");
                    default -> new MockResponse().setResponseCode(404);
                };
            }
        });
        server.start();

        try {
            HttpClient http = HttpClient.newHttpClient();
            CompletableFuture<String> catalog =
                getBody(http, server.url("/catalog").uri());
            CompletableFuture<String> pricing =
                getBody(http, server.url("/pricing").uri());
            CompletableFuture<String> stock =
                getBody(http, server.url("/stock").uri());

            CompletableFuture<String> combined =
                CompletableFuture.allOf(catalog, pricing, stock)
                    .thenApply(ignored -> String.join(
                        "+", catalog.join(), pricing.join(), stock.join()));

            assertEquals(
                "CAT+PRICE+STOCK",
                combined.get(5, java.util.concurrent.TimeUnit.SECONDS));
            assertEquals(3, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }

    @Test
    void a503FromOneBranchDoesNotBecomeSuccessfulData()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                if ("/pricing".equals(request.getPath())) {
                    return new MockResponse().setResponseCode(503)
                        .setBody("Service Unavailable");
                }
                return new MockResponse()
                    .setResponseCode(200).setBody("OK");
            }
        });
        server.start();

        try {
            HttpClient http = HttpClient.newHttpClient();
            CompletableFuture<String> catalog =
                getBody(http, server.url("/catalog").uri());
            CompletableFuture<String> pricing =
                getBody(http, server.url("/pricing").uri());
            CompletableFuture<String> stock =
                getBody(http, server.url("/stock").uri());

            CompletableFuture<Void> all =
                CompletableFuture.allOf(catalog, pricing, stock);

            assertThrows(
                java.util.concurrent.ExecutionException.class,
                () -> all.get(
                    5, java.util.concurrent.TimeUnit.SECONDS));
            assertEquals(3, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Với HTTP stub, ba requests có thể đến server ở **bất kỳ thứ tự nào**; `Dispatcher` trả response đúng path, còn `allOf` đồng bộ kết quả. Test thứ hai chứng minh một HTTP `503` không được âm thầm parse thành body thành công; cả ba original requests vẫn đã được gửi. Đừng thêm retry vào test này trừ khi đang kiểm chứng một retry policy cụ thể.

**Lưu ý về test:** test trên giả định phiên bản MockWebServer có package `okhttp3.mockwebserver` và API `Dispatcher` tương ứng. Nếu dependency dùng package/API khác, chỉnh theo version. Nếu timeout test quá ngắn, môi trường CI chậm có thể làm test chập chờn; tách timing policy thành clock/scheduler có thể điều khiển để kiểm thử deterministic.

### 19.5. Các test timeout và cancellation bắt buộc

| Tình huống | Cần kiểm chứng |
| --- | --- |
| Một future trả ngay, hai futures chậm | `thenCombine`/`allOf` không dùng giá trị chưa hoàn tất |
| Một branch hoàn tất exceptionally | Aggregate mandatory thất bại, optional giữ `CallOutcome.failure` |
| Một branch chưa bao giờ hoàn tất | Deadline tổng kết thúc logical operation, không giữ caller vô hạn |
| `allOf` có một branch lỗi | Không tự cancel sibling, không nhầm `allOf` với fail-fast |
| `anyOf`, một branch lỗi trước | Không trả nhầm lỗi sớm như thể “first success” |
| `get(timeout)` quá hạn | Caller chờ kết thúc; HTTP I/O có thể vẫn chạy |
| `CompletableFuture.cancel(true)` trên blocking supplier | Không kỳ vọng supplier chắc chắn bị interrupt |
| Cancellation xảy ra cùng lúc response hoàn tất | State kết thúc một lần, response/stream được cleanup |
| Branch HTTP `503` | Có HTTP status thật, không gán thành TLS/timeout |
| TLS handshake, connect timeout hoặc reset | Không tự gán HTTP status khi không có response |
| `200` body rỗng hoặc JSON sai | Adapter báo invalid response khi contract yêu cầu DTO |
| Có 100 logical requests đồng thời | Bulkhead/queue có giới hạn, không tạo request vô hạn |
| Pool hết connection | Pending acquire được đo; failure được phân loại là local resource pressure |
| Một POST thành công rồi mất response | Không tự chạy lại side effect chỉ vì future timeout |
| Fallback gọi một endpoint thứ hai | Đếm request thật, tôn trọng retry/fallback budget |
| Trace đi qua nhiều callbacks | Không rò request context hay credential sang future khác |

Mock Java stage giúp test combinator; HTTP stub giúp test request thật; fault injection/proxy/HTTPS stub giúp test TLS, stale connection, socket reset, mTLS, streaming cancellation và ứng xử của transport đang dùng trong production. Không chạy fault injection trên API đối tác production nếu không được phép.

## 20. Một case study: màn hình sản phẩm tải cao

### 20.1. Yêu cầu

Một API BFF nhận 400 requests/s cho màn hình sản phẩm. Mỗi màn hình cần:

| Downstream | Bắt buộc? | Latency thường thấy (giả định) | SLA/độ tin cậy |
| --- | --- | --- | --- |
| Catalog | Có | 100 ms | Không có sản phẩm thì trang lỗi/not found |
| Pricing | Có | 170 ms | Không được dùng giá giả |
| Inventory | Có nếu cho phép mua | 240 ms | Lỗi tồn kho thì tắt nút mua hoặc báo chưa xác nhận |
| Reviews | Không | 350 ms | Có thể ẩn khối đánh giá |

Nếu gọi tuần tự, tổng latency thường thấy khoảng `860ms` chưa cộng overhead. Fan-out song song có thể giảm latency khi các nhánh thực sự độc lập, nhưng tải trước retry là **4 × 400 = 1.600 downstream calls/s** phân bố trên bốn API.

### 20.2. Thiết kế được đề xuất

1. Tạo HTTP client/connection pool tái sử dụng **theo đối tác**, credential không lẫn.
2. Khởi động Catalog/Pricing/Inventory/Reviews độc lập, mỗi request có URI/header/timeout đúng hợp đồng.
3. Catalog/Pricing là mandatory; Inventory có policy riêng: hoặc fail toàn trang, hoặc degrade bằng trạng thái **UNKNOWN/UNAVAILABLE**, **không** giả định còn hàng.
4. Reviews được bọc `CallOutcome` và có timeout ngắn hơn deadline trang; lỗi được ghi metric nhưng không cần lộ raw message.
5. Đặt overall deadline cho logical operation, không cho retry tự kéo dài quá SLA.
6. Giới hạn in-flight calls theo partner, từ chối/throttle khi bulkhead đầy.
7. Chỉ retry GET khi thật sự transient, còn retry budget và deadline; không nhân retry ở gateway lẫn adapter.
8. Giữ trace ID và branch spans, đo p95/p99 theo từng downstream.

### 20.3. Kết quả nghiệp vụ khi lỗi

| Kịch bản | Kết quả cần có |
| --- | --- |
| Cả bốn API `200` hợp lệ | Full product view |
| Reviews `503`, ba nhánh bắt buộc thành công | Product view không có reviews, có degraded metadata |
| Pricing `503` | Không trả giá 0; aggregate thất bại hoặc chuyển sang trang thông báo giá chưa khả dụng theo contract |
| Inventory timeout | Trạng thái không xác nhận tồn kho; không tự đánh dấu “available=true” |
| Catalog `404` theo hợp đồng | Not-found, không cần thử gọi các nhánh phụ nếu có thể sắp xếp workflow phù hợp |
| Tất cả chậm khi pool cạn | Admission control/load shedding, không tăng attempts vô hạn |
| Caller hủy request trước khi nhận trang | Nỗ lực hủy I/O còn chạy, không phát sinh retry mới |

### 20.4. Điều chỉnh kiến trúc khi Catalog quyết định path

Nếu không có Catalog thì Pricing/Inventory/Reviews không còn cần thiết, có thể gọi Catalog **trước**, rồi fan-out ba nhánh sau. Cách này giảm số downstream calls khi Catalog thường trả `404`, nhưng thêm một bước tuần tự và tăng latency của trang thành công.

Đây là một trade-off:

- **Parallel ngay:** nhanh hơn trên happy path, tốn thêm calls khi sản phẩm không tồn tại.
- **Catalog rồi fan-out:** tiết kiệm tài nguyên khi not found nhiều, tăng latency thành công thêm thời gian Catalog.

Quyết định phải dựa trên tỷ lệ not-found, latency, quota/downstream load và chi phí thực; không có mô hình đúng tuyệt đối.

## 21. Các lỗi thiết kế dễ gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gọi `Future.get()` giữa các lần tạo future | Các HTTP calls thành tuần tự | Khởi động các future độc lập trước, rồi combine |
| Bọc `HttpClient.sendAsync(...).join()` trong `supplyAsync` | Lãng phí worker chờ I/O | Trả stage từ `sendAsync` trực tiếp |
| `allOf` thất bại được xem là đã hủy mọi branch | Sibling vẫn tiêu thụ network/thread | Explicit cancellation policy + handle đúng request |
| `allOf` được xem như tự trả `List<T>` | Sai kiểu, mất giá trị | Dùng futures gốc sau khi `allOf` thành công |
| Dùng `anyOf` với mong muốn “first success” | Lỗi nhanh thắng kết quả thành công chậm | Chọn combinator/hedging policy đúng |
| `exceptionally(error -> null)` cho mọi HTTP call | Che `503`/auth/schema thành dữ liệu rỗng | Typed `CallOutcome`, policy mandatory/optional |
| `join()` khi đang ở event-loop | Chặn execution path, nguy cơ starvation | Mono composition hoặc async stages |
| `supplyAsync` blocking với common pool không giới hạn | Starvation/khó quản lý queue | Managed bounded executor |
| Tạo 10.000 futures cùng lúc | Bão HTTP, pool pending, OOM | Bulkhead/admission, batching có kiểm soát |
| `get(timeout)` được coi là socket đã đóng | Late HTTP call tiếp tục chạy | Timeout transport + cancel handle |
| `cancel(true)` của CompletableFuture được xem là interrupt supplier | Blocking worker có thể không dừng | Cancellation handle/timeout thực tế |
| Dùng timeout cho từng attempt mà không có overall deadline | Fan-out + retry vượt SLO | Overall deadline bao trùm mọi nhánh và retry |
| Lưu MDC/token trong static field | Context lẫn request, rò credential | Context propagation chuẩn, per-call state |
| Fan-out nhiều POST ghi dữ liệu không có compensation | Partial commit/duplicate side effects | Saga/outbox/idempotency, đối soát |
| Fallback sang endpoint khác không tính là network call | Tải tăng nhưng metrics không phản ánh | Đếm attempts/fallback/hedging |
| Khi `200` JSON thiếu field thì tạo default DTO | Che lỗi hợp đồng từ đối tác | Validate response ở adapter |
| Bắt `CompletionException` rồi log raw cause/message | Có thể lộ URL/query/token | Chuẩn hóa category/status/trace, redaction |
| Chỉ mock futures, không test HTTP stub | Không biết request headers/status/transport đúng | Kết hợp unit và integration/fault-injection tests |

## 22. Bài tập tự kiểm tra

**Câu 1.** Ba GET có latency 100 ms, 200 ms và 400 ms; chúng độc lập. So sánh gọi tuần tự và song song?

**Gợi ý:** Tuần tự khoảng 700 ms, song song lý tưởng khoảng 400 ms, chưa tính queue, pool, kết nối, parse và scheduling. Tải đồng thời tăng nên phải giới hạn.

**Câu 2.** `CompletableFuture.allOf(a,b,c)` đang chờ, `a` ném exception còn `b`, `c` chưa xong. `allOf` có tự hủy hai nhánh còn lại không?

**Đáp án:** Không. Không được dựa vào `allOf` để fail-fast/cancel-all. Muốn hủy phải giữ handle I/O, có deadline và explicit policy.

**Câu 3.** Phương thức Order trả `CompletableFuture<OrderDto>`, rồi phải gọi Customer bằng customerId trong Order. Chọn `thenApply` hay `thenCompose`?

**Đáp án:** `thenCompose` vì hàm gọi Customer trả về một future khác phụ thuộc Order. `thenApply` sẽ tạo nested future nếu trả trực tiếp một `CompletableFuture`.

**Câu 4.** Recommendations trả `503` nhưng Catalog/Pricing thành công. Có nên trả trang sản phẩm?

**Đáp án:** Có thể nếu Recommendations được công bố là **optional**, degrade có kiểm soát và metric rõ ràng. Không áp dụng nguyên tắc này cho giá thanh toán hoặc tồn kho bắt buộc.

**Câu 5.** Một `anyOf(primary, backup)`, primary lỗi ngay, backup sẽ thành công sau 20 ms. `anyOf` có chắc trả kết quả backup?

**Đáp án:** Không. `anyOf` hoàn tất theo future đầu tiên, kể cả exceptional completion. Muốn chính sách “first success” phải thiết kế/kiểm thử combinator phù hợp và kiểm soát loser.

**Câu 6.** `future.orTimeout(1, SECONDS)` ném timeout sau một giây. Có chắc JDK HTTP socket hoặc supplier `supplyAsync` đã dừng?

**Đáp án:** Không. Timeout của future có thể chỉ đổi trạng thái kết quả; cần HTTP request timeout, cancellation handle và cleanup riêng.

**Câu 7.** Một user request gọi bốn đối tác, adapter mỗi đối tác retry tối đa ba attempts và gateway retry toàn bộ aggregate ba lần. Mỗi đối tác có thể bị gọi tối đa bao nhiêu?

**Đáp án:** Tối đa `3 × 3 = 9` attempts cho **mỗi đối tác**, tổng có thể tới `36` calls qua bốn đích trong giả định mọi lỗi đều kích hoạt đủ retry. Không được bỏ qua idempotency/budget/deadline.

**Câu 8.** Một nhánh `CompletableFuture<OrderDto>` hoàn tất bình thường với `null`. Có thể suy ra đơn không tồn tại?

**Đáp án:** Không. `null` chỉ là một giá trị của stage. Cần đọc HTTP status và contract: `204` có thể hợp lệ với API không content, trong khi GET `200` bắt buộc JSON object nhưng rỗng là invalid remote response.

**Câu 9.** Spring `RestClient` là blocking. Bọc mọi request trong `CompletableFuture.supplyAsync(...)` có biến network thành non-blocking không?

**Đáp án:** Không. Worker thread vẫn bị chặn ở I/O. Đây là cách offload blocking work, cần bounded executor và timeout/pool; khi cần concurrency cao có thể dùng async HTTP transport thật.

## 23. Checklist trước khi triển khai production

### Điều phối CompletableFuture

- [ ] Đã phân biệt lời gọi **độc lập**, **phụ thuộc**, **mandatory** và **optional**.
- [ ] Dùng `thenCompose` cho stage phụ thuộc, `thenCombine`/`allOf` cho các kết quả độc lập.
- [ ] Không dùng `anyOf` thay cho “first successful result”.
- [ ] Không giả định `allOf` tự fail-fast/cancel-all hoặc tự trả các giá trị.
- [ ] Dùng typed outcome cho partial results, không che HTTP/transport errors thành `null`.
- [ ] Kiểm tra body/DTO theo hợp đồng, phân biệt `200` invalid, `204` hợp lệ và `404` theo endpoint.
- [ ] `get()/join()` chỉ dùng tại ranh giới imperative phù hợp; không block event-loop.

### Tải, timeout và an toàn

- [ ] HTTP client được tái sử dụng; origin/credential/SSL trust được cô lập theo partner.
- [ ] Có giới hạn in-flight requests, pool/acquisition, executor/queue và quota.
- [ ] Deadline tổng bao gồm tất cả nhánh, retry, backoff và chờ queue.
- [ ] `orTimeout`/`cancel` không bị nhầm thành chắc chắn đóng I/O hoặc rollback nghiệp vụ.
- [ ] Khi caller cancel/interrupted, không phát sinh retries mới; cleanup late responses.
- [ ] Không fan-out POST/PATCH có side effect mà thiếu idempotency/saga/đối soát.
- [ ] Retry owner, max attempts và budget được thống nhất với gateway/SDK/transport.
- [ ] Xác minh backoff có jitter và `Retry-After` không làm vượt deadline.

### Quan sát và kiểm thử

- [ ] Có metric logical operation, branch outcome, timeout, partial results, pool pressure, retry attempts.
- [ ] Trace/correlation đi qua callbacks async bằng propagation phù hợp; không dùng ThreadLocal giả định.
- [ ] Logs/metrics không chứa token, cookie, raw URL query, user ID hoặc JSON giao dịch nhạy cảm.
- [ ] Unit tests điều khiển futures bằng `complete`/`completeExceptionally`/latch, hạn chế sleep-based races.
- [ ] HTTP stub tests xác minh số requests, HTTP status, headers, JSON/body, lỗi `503` và timeout.
- [ ] Có fault-injection/HTTPS tests cho TLS, reset, stale connections, slow body và cancellation.
- [ ] Có load tests khi fan-out và retry cùng xuất hiện; đo p95/p99, queue, in-flight và memory.

**Ghi nhớ:** `CompletableFuture` giúp **chồng lấp các HTTP requests độc lập**, **chạy tiếp công việc có phụ thuộc** và **gom outcome từ nhiều nguồn**. Nhưng độ tin cậy không đến từ `allOf` đơn thuần: phải xác định **mandatory/optional**, bảo toàn **HTTP status và lỗi của từng nhánh**, có **deadline và cancellation đúng tầng**, **giới hạn concurrency/pool**, **retry an toàn** và **kiểm chứng số network calls thật**. Hãy thiết kế kết quả tổng hợp theo hợp đồng nghiệp vụ trước, rồi chọn combinator phù hợp.
