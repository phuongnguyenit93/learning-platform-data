# Chọn thenApply, thenCompose hoặc thenCombine theo quan hệ dữ liệu

Trong **DATA_PROCESSING**, một pipeline có thể đọc dữ liệu từ file, database hoặc API, kiểm tra bản ghi, chuẩn hóa, join với bảng tham chiếu và tổng hợp kết quả. Nhiều bước chỉ là phép biến đổi trên dữ liệu đã có; một số bước phải **chờ I/O bất đồng bộ phụ thuộc kết quả trước**; một số đầu vào khác có thể **tải độc lập rồi kết hợp**. Java `CompletableFuture` cung cấp ba cách nối các bước này:

- **`thenApply`**: đã có một kết quả, áp dụng một **hàm biến đổi thông thường** để tạo giá trị tiếp theo.
- **`thenCompose`**: đã có một kết quả, dùng nó **khởi tạo/chọn một thao tác bất đồng bộ kế tiếp**, rồi nối (*flatten*) kết quả Future đó vào chuỗi.
- **`thenCombine`**: có **hai CompletionStage độc lập về dữ liệu**, chờ cả hai thành công và kết hợp **hai giá trị** thành một kết quả.

Bài thuộc chương **Java bất đồng bộ** tập trung vào **chọn phép toán theo quan hệ dữ liệu**, không chọn theo sở thích cú pháp hay tên phương thức. Nội dung đặt trong module **DATA_PROCESSING**: chuẩn hóa, lọc, biến đổi, gom nhóm, join, xử lý theo lô và stream sự kiện, trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả. Ví dụ dùng **Java 17**, kết hợp `CompletableFuture`, Collections, Stream API, `ExecutorService` và các phép tổng hợp có kiểm soát.

**Quy tắc ngắn gọn:** Hỏi “Bước sau cần giá trị trước để **tính một giá trị** (thenApply), để **gọi bất đồng bộ** (thenCompose), hay có **một nguồn độc lập khác** phải đợi để **join** (thenCombine)?”. Một dependency graph đúng quan trọng hơn việc đổi mọi phép toán sang phiên bản có chữ `Async`.

## 1. Ba quan hệ dữ liệu, ba kiểu nối

Giả sử xử lý đơn hàng O42:

~~~text
(A) Biến đổi đồng bộ trên kết quả
    loadOrderAsync(O42) ---> normalizeOrder(Order)
                           thenApply(Order -> NormalizedOrder)

(B) Tác vụ bất đồng bộ phụ thuộc giá trị trước
    loadOrderAsync(O42) ---> fetchCustomerAsync(order.customerId())
                           thenCompose(Order -> CompletionStage<Customer>)

(C) Hai nguồn dữ liệu độc lập rồi join
    loadOrderAsync(O42) ---------------------+
                                             +--> enrich(Order, ExchangeRates)
    loadExchangeRatesAsync(snapshotId) -----+
                                            thenCombine
~~~

Bảng quyết định:

| Câu hỏi | Chọn | Hàm đưa vào | Kết quả |
|---|---|---|---|
| Có **một Future** và chỉ cần biến đổi giá trị nó tạo ra? | `thenApply` | `Function<T,U>` | `CompletableFuture<U>` (với receiver là CompletableFuture) |
| Có **một Future**; để làm bước sau phải dùng T để gọi một service trả về Future/Stage? | `thenCompose` | `Function<T,? extends CompletionStage<U>>` | Future của **U**, không lồng Future |
| Có **hai CompletionStage** đã xác định và **không cần kết quả của nhau để khởi tạo**? | `thenCombine` | `BiFunction<T,U,V>` | Future của kết quả **V** sau khi cả hai thành công |
| Muốn đợi **nhiều Future** rồi lấy các giá trị? | `allOf` hoặc tổ hợp `thenCombine` | Tùy chiến lược | `allOf` trả `CompletableFuture<Void>`; cần lấy kết quả từng nhánh |
| Chỉ quan tâm một nhánh hoàn tất thành công trước? | `applyToEither` và họ related, nếu contract phù hợp | Hàm một giá trị | Không tương đương join tất cả dữ liệu bắt buộc |

**“Độc lập” là độc lập về điều kiện khởi tạo dữ liệu**, không nhất thiết độc lập về tài nguyên: hai nguồn có thể cùng dùng database pool, network và quota; `thenCombine` không tự giải quyết quá tải.

## 2. Nắm đúng kiểu dữ liệu: `T`, `U` và `CompletionStage<U>`

Trong ví dụ dưới đây, các phương thức `loadOrderAsync`, `fetchCustomerAsync` và `loadRatesAsync` là API giả định, được định nghĩa đầy đủ ở chương trình thực hành sau. Kiểu `Order` và `Customer` là record dữ liệu; `NormalizedOrder` là giá trị sau chuẩn hóa.

~~~java
CompletableFuture<Order> orderFuture =
        loadOrderAsync("O42");

// 1 -> 1 giá trị: Order -> NormalizedOrder
CompletableFuture<NormalizedOrder> normalized =
        orderFuture.thenApply(this::normalizeOrder);

// 1 -> 1 stage: Order -> CompletionStage<Customer>
CompletableFuture<Customer> customer =
        orderFuture.thenCompose(
                order -> fetchCustomerAsync(order.customerId()));

// 2 stages độc lập -> 1 value:
CompletableFuture<ExchangeRates> rates =
        loadRatesAsync("rates-S42");

CompletableFuture<EnrichedOrder> enriched =
        orderFuture.thenCombine(
                rates,
                (order, table) -> enrich(order, table));
~~~

Đây là sự khác nhau giữa **hàm tạo giá trị** và **hàm tạo một phép tính bất đồng bộ**:

~~~text
thenApply:
  CompletableFuture<T> + (T -> U)
         -> CompletableFuture<U>

thenCompose:
  CompletableFuture<T> + (T -> CompletionStage<U>)
         -> CompletableFuture<U>

thenCombine:
  CompletableFuture<T> + CompletionStage<U> + ((T,U) -> V)
         -> CompletableFuture<V>
~~~

Khi receiver là `CompletableFuture<T>`, Java API trả `CompletableFuture<U>` trong các lời gọi nêu trên. Khi lập trình theo interface `CompletionStage<T>`, kiểu trả từ những phương thức tương đương là `CompletionStage<U>`; chỉ dùng `toCompletableFuture()` khi cần thao tác đặc thù và implementation hỗ trợ thích hợp.

### Không dùng quan hệ “sau khi xong” để suy độc lập

Giả sử cần gọi API customer từ `customerId` **trong Order**. Không thể gọi `fetchCustomerAsync` đúng trước khi đọc Order, nên đó là **quan hệ phụ thuộc** → `thenCompose`.

Ngược lại, giá tỷ giá chung cho ngày đã biết từ `reportSnapshotId` **trước** khi đọc Order, nên có thể tải song song với Order rồi `thenCombine`. Nếu mã tiền tệ hoặc mốc thời gian hiệu lực chỉ biết **sau khi đọc Order**, việc tải tỷ giá đúng phiên bản lại là một thao tác phụ thuộc, nên dùng `thenCompose` (có thể kèm `thenApply` sau khi trả về).

## 3. `thenApply`: xử lý một giá trị đã hoàn tất

Hình dung:

~~~text
CompletionStage<RawOrder>
     |
     +-- thenApply(validateAndNormalize)
     |
CompletionStage<NormalizedOrder>
~~~

Code:

~~~java
CompletableFuture<List<String>> raw =
        CompletableFuture.completedFuture(
                List.of(" VN ", " SG ", "VN "));

CompletableFuture<List<String>> normalized =
        raw.thenApply(values -> values.stream()
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .toList());

System.out.println(normalized.join());
// [VN, SG, VN]
~~~

Ở đây `thenApply` **không tạo một tác vụ I/O mới**. Nó nhận một List và tạo một List khác bằng Java Stream API. Dùng `thenApply` là tự nhiên với những biến đổi ngắn, thuần, cần xảy ra sau khi dữ liệu có sẵn.

### Nếu hàm biến đổi trả Future thì sao?

~~~java
CompletableFuture<Order> order = loadOrderAsync("O42");

// Sai kiểu mong muốn: Future lồng Future.
CompletableFuture<CompletableFuture<Customer>> nested =
        order.thenApply(
                o -> fetchCustomerAsync(o.customerId()));
~~~

`thenApply` chỉ lấy **giá trị trả về của lambda** làm kết quả. Nếu lambda trả `CompletableFuture<Customer>`, kiểu tổng trở thành `CompletableFuture<CompletableFuture<Customer>>`. Nó **không tự đợi Future bên trong**, và xử lý lỗi/timeout ở tầng ngoài trở nên rối rắm.

Đúng hơn:

~~~java
CompletableFuture<Customer> customer =
        order.thenCompose(
                o -> fetchCustomerAsync(o.customerId()));
~~~

**Không bao giờ chọn `thenCompose` chỉ vì muốn “trông async hơn”.** Nếu callback trả `Customer` trực tiếp thì `thenApply` đúng; `thenCompose` yêu cầu callback trả một `CompletionStage<Customer>`.

### Không dùng `thenApply` để thực hiện I/O chặn lâu

~~~java
CompletableFuture<Order> stage =
        orderFuture.thenApply(order -> {
            // SAI nếu đây là lời gọi blocking lâu:
            return blockingHttpClient.getCustomer(order.customerId());
        });
~~~

Code có thể biên dịch, nhưng callback là công việc **blocking** và có thể chiếm thread dùng để hoàn tất stage trước đó. `thenApplyAsync(..., executor)` có thể dời công việc blocking sang pool được cấp riêng, nhưng **không biến một lời gọi I/O blocking thành non-blocking**. Khi có API thật sự trả Future, ưu tiên `thenCompose` để nối nó.

## 4. `thenCompose`: bước sau phải dùng kết quả trước để mở một stage khác

Ví dụ load đơn rồi load customer bằng ID tìm được từ đơn:

~~~java
CompletableFuture<Customer> customer =
        loadOrderAsync("O42")
                .thenCompose(order ->
                        fetchCustomerAsync(order.customerId()));
~~~

Dòng chảy:

~~~text
loadOrderAsync("O42")
           |
           v
       Order O42
           |
           v
fetchCustomerAsync(O42.customerId)
           |
           v
        Customer
~~~

Stage thứ hai **không thể khởi tạo đúng** trước khi có `Order.customerId`. `thenCompose` thực hiện nối stage thứ hai vào kết quả tổng, không tạo nested future.

### Ví dụ chuỗi hai lần phụ thuộc

~~~java
CompletableFuture<Invoice> invoice =
        loadOrderAsync("O42")
                .thenCompose(order ->
                        loadCustomerAsync(order.customerId())
                                .thenCompose(customer ->
                                        createInvoiceAsync(order, customer)));
~~~

Có hai dependency:

1. Load customer cần `order.customerId`.
2. Tạo invoice cần **cả order lẫn customer**, khi cả hai đã có.

Các data dependencies không cần biến thành các lệnh `join` nằm trong callback. Gọi `join` trong một continuation để đợi một Future khác có thể **chặn thread** và gây deadlock/thread starvation nếu pool nhỏ hoặc các tasks phụ thuộc vòng nhau.

### Dùng `thenCompose` cho conditional async workflow

~~~java
CompletableFuture<RoutingResult> routed =
        validateAsync(raw)
                .thenCompose(validation -> {
                    if (validation.isValid()) {
                        return writeAcceptedAsync(validation.value());
                    }
                    return writeQuarantineAsync(validation.reason());
                });
~~~

Hai nhánh trả cùng loại `CompletionStage<RoutingResult>`. Một trong hai được chọn **sau khi validation hoàn tất**; đây là quan hệ **phụ thuộc và điều kiện**, không phải hai Futures độc lập nên dùng `thenCombine`.

**Lưu ý nghiệp vụ:** `thenCompose` giúp mô tả thứ tự kích hoạt; nó **không tự bảo đảm** sink write đã được transaction hóa, idempotent hoặc đã hoàn tất theo một checkpoint chung. API `writeAcceptedAsync` phải trả Future hoàn tất theo đúng nghĩa *commit receipt* mà hệ thống định nghĩa.

## 5. `thenCombine`: hai nguồn độc lập rồi join

Nếu đã biết:

- `orderId = O42`;
- `ratesSnapshotId = rate-S42`;
- Order và bảng tỷ giá có thể được đọc **không phụ thuộc kết quả của nhau**;

ta có thể khởi tạo cả hai Futures ngay:

~~~java
CompletableFuture<Order> orderFuture =
        loadOrderAsync("O42");

CompletableFuture<Rates> ratesFuture =
        loadRatesAsync("rate-S42");

CompletableFuture<EnrichedOrder> enriched =
        orderFuture.thenCombine(
                ratesFuture,
                (order, rates) -> enrich(order, rates));
~~~

Sơ đồ:

~~~text
Time --->
loadOrderAsync ------- Order -----------+
                                         +-- enrich() -> EnrichedOrder
loadRatesAsync --- Rates ---------------+
~~~

Continuation `enrich` được kích hoạt khi **cả hai stage hoàn tất bình thường**. Hai lời gọi load có thể overlap nếu source/executor cho phép và chúng thực sự được khởi tạo trước khi kết hợp.

### `thenCombine` không khởi chạy Futures thay bạn

Nếu viết:

~~~java
CompletableFuture<Order> a = loadOrderAsync("O42");
CompletableFuture<Rates> b = loadRatesAsync("rate-S42");
return a.thenCombine(b, this::enrich);
~~~

`a` và `b` đã được tạo/khởi động bởi các phương thức `load...Async` tùy implementation; `thenCombine` **chỉ đăng ký quan hệ phụ thuộc và phép join**. Nếu một Future không bao giờ được hoàn tất, stage kết hợp cũng có thể chờ mãi khi không có timeout/cancellation policy.

### `thenCombine` không thay join semantics

Một join về dữ liệu vẫn phải xác định:

- Cùng tenant/namespace hay không?
- Snapshot/version của bảng tỷ giá?
- Có sử dụng **as-of event time** hay latest rate?
- Key missing/duplicate được xử lý thế nào?
- Có biến động reference giữa hai lần fetch không?
- Có bảo đảm cardinality của kết quả hoặc điều kiện lấy rate không?

Hai Futures hoàn tất thành công chỉ chứng minh **hai thao tác tải trả kết quả** theo contract của chúng; không tự chứng minh dữ liệu đã **nhất quán theo cùng snapshot**.

## 6. Khi bảng tham chiếu phụ thuộc Order, dùng Compose chứ không Combine trực tiếp

Giả sử `Rates` phải tra theo `currency` và `eventTime` nằm trong Order, vốn chưa biết trước khi load:

~~~java
CompletableFuture<EnrichedOrder> enriched =
        loadOrderAsync("O42")
                .thenCompose(order ->
                        loadRateAsync(
                                order.currency(),
                                order.eventTime())
                                .thenApply(rate ->
                                        enrich(order, rate)));
~~~

Dòng chảy:

~~~text
Order ID
   -> loadOrderAsync
   -> Order(currency, eventTime)
   -> loadRateAsync(currency, eventTime)
   -> Rate
   -> enrich(Order, Rate)
~~~

Ở đây:

- `thenCompose` dùng để **chờ một async lookup phụ thuộc Order**.
- `thenApply` dùng để **biến đổi Order + Rate đã có thành EnrichedOrder**.
- Không thể khởi tạo đúng `loadRateAsync(currency,eventTime)` ngay từ đầu nếu input chưa có currency/eventTime.

### Nhưng vẫn có thể `thenCombine` bên trong một `thenCompose`

Nếu sau khi đọc Order, ta có **hai lookup độc lập với nhau**, nhưng đều cần Order để chọn key:

~~~java
CompletableFuture<EnrichedOrder> enriched =
        loadOrderAsync("O42")
                .thenCompose(order -> {
                    CompletableFuture<Rate> rateFuture =
                            loadRateAsync(order.currency(), order.eventTime());
                    CompletableFuture<Customer> customerFuture =
                            loadCustomerAsync(order.customerId());

                    return rateFuture.thenCombine(
                            customerFuture,
                            (rate, customer) ->
                                    enrich(order, rate, customer));
                });
~~~

**Đồ thị quan hệ**:

~~~text
loadOrder
   |
   +---- loadRate(order.currency,time) -------+
   |                                          +--> enrich
   +---- loadCustomer(order.customerId) ------+
~~~

Cách kết hợp **`thenCompose` bao ngoài + `thenCombine` bên trong** làm rõ: hai lookup **phụ thuộc Order** nhưng **độc lập với nhau** sau khi biết Order. Không cần ép cả pipeline dùng một loại operator.

## 7. Chọn theo đồ thị phụ thuộc (DAG), không theo độ dài mã

Xét ba bước nguồn và hai bước biến đổi:

~~~mermaid
flowchart TD
  A["loadOrderAsync(orderId)"] --> B["normalizeOrder(order)"]
  B --> C["loadPriceAsync(order.sku, order.time)"]
  A --> D["loadCustomerAsync(order.customerId)"]
  C --> E["computeRevenue(order, price)"]
  D --> F["buildOutput(revenue, customer)"]
  E --> F
~~~

Cách diễn đạt bằng `CompletableFuture` có thể:

~~~java
CompletableFuture<Order> order = loadOrderAsync(orderId);

CompletableFuture<Order> normalized =
        order.thenApply(this::normalizeOrder);

CompletableFuture<Price> price =
        normalized.thenCompose(o ->
                loadPriceAsync(o.sku(), o.eventTime()));

CompletableFuture<Customer> customer =
        normalized.thenCompose(o ->
                loadCustomerAsync(o.customerId()));

CompletableFuture<Output> output =
        price.thenCombine(
                customer,
                (p, c) -> makeOutput(p, c));
~~~

Nhưng đoạn `makeOutput(p,c)` **đã mất tham chiếu đến Order** nếu Output cần Order; cần mang theo context hoặc tổ chức nested stage thích hợp:

~~~java
CompletableFuture<Output> output =
        normalized.thenCompose(o -> {
            CompletableFuture<Price> p =
                    loadPriceAsync(o.sku(), o.eventTime());
            CompletableFuture<Customer> c =
                    loadCustomerAsync(o.customerId());

            return p.thenCombine(c,
                    (priceValue, customerValue) ->
                            makeOutput(o, priceValue, customerValue));
        });
~~~

**Thiết kế theo dữ liệu trả về**: mỗi bước cần có mọi giá trị để tính đúng, không chỉ chờ đúng số Futures. Nếu cần nhiều context fields qua pipeline, định nghĩa records trung gian như `OrderContext`, `PricedOrder` hoặc `EnrichedOrder` thay vì biến mutable bên ngoài callback.

## 8. `thenApply` khác `thenApplyAsync`; tương tự với Compose/Combine

Các overload đáng chú ý:

~~~java
future.thenApply(fn);
future.thenApplyAsync(fn);
future.thenApplyAsync(fn, executor);

future.thenCompose(fn);
future.thenComposeAsync(fn);
future.thenComposeAsync(fn, executor);

future.thenCombine(other, fn);
future.thenCombineAsync(other, fn);
future.thenCombineAsync(other, fn, executor);
~~~

Hai câu hỏi **khác nhau**:

1. **Quan hệ dữ liệu gì?** → Apply, Compose hay Combine.
2. **Continuation chạy ở đâu và theo chính sách thực thi nào?** → Non-Async, Async mặc định hay Async với `Executor`.

| Dạng | Scheduling continuation | Ghi chú |
|---|---|---|
| `thenApply(fn)` | Có thể chạy trong thread hoàn tất stage trước hoặc thread gọi/thi hành completion phù hợp | Không cam kết một tên thread cố định |
| `thenApplyAsync(fn, ex)` | Submit callback sang `ex` | Cần executor có capacity/lifecycle rõ |
| `thenCompose(fn)` | Callback tạo stage tiếp theo khi stage trước hoàn tất; không chỉ định executor riêng | Stage trả về quyết định nơi I/O/công việc thực sự chạy |
| `thenComposeAsync(fn, ex)` | Callback tạo stage sau được schedule lên executor | Không khiến I/O bên trong trở thành non-blocking nếu API vốn blocking |
| `thenCombine(other, fn)` | Callback sau khi hai input hoàn tất bình thường, không chỉ định executor | Có thể chạy ở thread liên quan completion |
| `thenCombineAsync(other, fn, ex)` | Callback gộp được schedule lên executor | Hữu ích khi phép gộp CPU-bound hoặc cần cô lập thread |

Các overload `...Async(fn)` **không truyền executor** dùng default asynchronous execution facility của `CompletableFuture`; thông thường là `ForkJoinPool.commonPool()` (có trường hợp runtime dùng cơ chế khác theo đặc tả và cấu hình). Không phụ thuộc tên thread cụ thể.

### “Async” không bảo đảm luôn nhanh hơn

Đối với phép biến đổi `String::trim` hoặc lấy một field, việc submit callback sang thread pool có thể tăng scheduling overhead. Ngược lại, đặt một phép CPU nặng hoặc blocking I/O trên thread completion của source có thể cản trở các stage khác. Cần đo và cấp tài nguyên theo đặc tính thực tế.

### Không chặn trong callback trên cùng pool nhỏ

Nếu một pool chỉ có một worker, callback lại gọi `join` để chờ một task khác **cũng được submit vào đúng pool đó**, hệ có thể rơi vào **thread starvation/deadlock**:

~~~java
future.thenApply(value -> {
    CompletableFuture<Result> next =
            CompletableFuture.supplyAsync(
                    () -> slowWork(value), singleThreadExecutor);
    return next.join(); // Có nguy cơ chặn worker đang cần chạy next.
});
~~~

Ưu tiên `thenCompose(value -> CompletableFuture.supplyAsync(..., executor))` để mô tả **phụ thuộc bất đồng bộ mà không chặn thread bằng join**. `thenCompose` không chữa được **chu trình phụ thuộc logic** hay executor đã nghẽn; phải kiểm tra toàn bộ DAG và capacity.

## 9. Một Future có thể được dùng làm nguồn cho nhiều nhánh

Một `CompletableFuture<T>` khác `Stream<T>`:

- `Stream` là pipeline **one-shot**, thường không được thực thi hai terminal.
- `CompletableFuture` đại diện một **kết quả sẽ có**; nhiều dependent stages có thể cùng đăng ký callback lên cùng Future, mỗi callback nhận kết quả tương ứng khi hoàn tất.

Ví dụ hợp lệ:

~~~java
CompletableFuture<Order> orderFuture = loadOrderAsync("O42");

CompletableFuture<String> idFuture =
        orderFuture.thenApply(Order::id);

CompletableFuture<String> regionFuture =
        orderFuture.thenApply(Order::region);

CompletableFuture<Summary> combined =
        idFuture.thenCombine(regionFuture, Summary::new);
~~~

Không có lỗi “CompletableFuture đã tiêu thụ một lần” như Stream API. Tuy nhiên, **các callbacks có thể chạy đồng thời** và nếu cùng sửa một object mutable được giữ trong kết quả Future thì có race. Dùng **immutable records** hoặc synchronization/ownership phù hợp.

### Kết quả chia sẻ có thể mutable

Nếu `CompletableFuture<List<Order>>` hoàn tất với một `ArrayList` mutable, hai dependent callbacks có thể cùng nhận **tham chiếu cùng List**, chứ không được tự động deep-copy. Đừng để callback A xóa phần tử trong khi callback B tổng hợp trên danh sách.

Nếu cần snapshot:

~~~java
CompletableFuture<List<Order>> immutableSnapshot =
        rawFuture.thenApply(List::copyOf);
~~~

`List.copyOf` tạo collection không chỉnh sửa được theo tham chiếu đó, **không deep-copy** các `Order` mutable. Nên dùng immutable model / pinned source manifest cho logic cần tái hiện.


## 10. Java 17: chương trình độc lập dùng cả ba phép nối đúng chỗ

Ví dụ này mô phỏng một pipeline lấy Order và snapshot tỷ giá độc lập, chuẩn hóa Order (biến đổi đồng bộ), rồi gọi customer lookup cần `customerId` từ Order. Sau khi các dữ liệu sẵn sàng, tính doanh thu USD và tạo dòng báo cáo. Các lời gọi tải dữ liệu được mô phỏng bằng `CompletableFuture.supplyAsync` trên executor; **không gọi network/DB thật**.

Lưu toàn bộ vào `AsyncRelationDemo.java`:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class AsyncRelationDemo {

    record Order(
            String id,
            String customerId,
            String region,
            String currency,
            BigDecimal amount) {}

    record Customer(String id, String tier) {}

    record Rates(
            String snapshotId,
            Map<String, BigDecimal> toUsd) {}

    record ReportRow(
            String orderId,
            String region,
            String customerTier,
            BigDecimal usdAmount) {}

    static CompletableFuture<Order> loadOrderAsync(
            String orderId, ExecutorService io) {
        return CompletableFuture.supplyAsync(() -> {
            if (!"O42".equals(orderId)) {
                throw new IllegalArgumentException("Unknown order");
            }
            return new Order(
                    "O42", "C7", " sg ", "sgd",
                    new BigDecimal("200.00"));
        }, io);
    }

    static CompletableFuture<Rates> loadRatesAsync(
            String snapshotId, ExecutorService io) {
        return CompletableFuture.supplyAsync(
                () -> new Rates(
                        snapshotId,
                        Map.of(
                                "SGD", new BigDecimal("0.75"),
                                "USD", BigDecimal.ONE)),
                io);
    }

    static CompletableFuture<Customer> loadCustomerAsync(
            String customerId, ExecutorService io) {
        return CompletableFuture.supplyAsync(() -> {
            if (!"C7".equals(customerId)) {
                throw new IllegalArgumentException(
                        "Unknown customer");
            }
            return new Customer("C7", "GOLD");
        }, io);
    }

    static CompletableFuture<BigDecimal> loadSpotRateAsync(
            String currency, ExecutorService io) {
        return CompletableFuture.supplyAsync(() -> {
            if (!"SGD".equals(currency)) {
                throw new IllegalArgumentException(
                        "Unknown currency");
            }
            return new BigDecimal("0.75");
        }, io);
    }

    static Order normalize(Order order) {
        Objects.requireNonNull(order, "order");
        return new Order(
                order.id().trim(),
                order.customerId().trim(),
                order.region().trim().toUpperCase(Locale.ROOT),
                order.currency().trim().toUpperCase(Locale.ROOT),
                order.amount());
    }

    static ReportRow build(
            Order order, Rates rates, Customer customer) {
        BigDecimal rate = rates.toUsd().get(order.currency());
        if (rate == null) {
            throw new IllegalArgumentException(
                    "Rate missing: " + order.currency());
        }

        BigDecimal usd = order.amount()
                .multiply(rate)
                .setScale(2, RoundingMode.HALF_EVEN);

        return new ReportRow(
                order.id(), order.region(),
                customer.tier(), usd);
    }

    public static void main(String[] args) {
        ExecutorService io = Executors.newFixedThreadPool(3);
        try {
            // Hai nguồn độc lập: Order và Rates.
            CompletableFuture<Order> normalized =
                    loadOrderAsync("O42", io)
                            .thenApply(AsyncRelationDemo::normalize);

            CompletableFuture<Rates> rates =
                    loadRatesAsync("FX-S42", io);

            // Customer phụ thuộc vào id của Order (compose).
            // Rates và Customer có thể được join (combine).
            CompletableFuture<ReportRow> row =
                    normalized.thenCompose(order -> {
                        CompletableFuture<Customer> customer =
                                loadCustomerAsync(
                                        order.customerId(), io);

                        return rates.thenCombine(
                                customer,
                                (rateSnapshot, c) ->
                                        build(order, rateSnapshot, c));
                    });

            // Trường hợp rate lookup thực sự cần currency
            // lấy từ Order -> compose, không thể start sớm.
            CompletableFuture<BigDecimal> dependentRate =
                    normalized.thenCompose(order ->
                            loadSpotRateAsync(order.currency(), io));

            System.out.println("ROW=" + row.join());
            System.out.println(
                    "DEPENDENT_RATE=" + dependentRate.join());
            System.out.println(
                    "RATE_SNAPSHOT=" + rates.join().snapshotId());
        } finally {
            io.shutdown();
        }
    }
}
~~~

Chạy với Java 17:

~~~text
javac --release 17 AsyncRelationDemo.java
java AsyncRelationDemo
~~~

Kết quả cuối **deterministic** trong ví dụ (không phụ thuộc thread chạy trước):

~~~text
ROW=ReportRow[orderId=O42, region=SG, customerTier=GOLD, usdAmount=150.00]
DEPENDENT_RATE=0.75
RATE_SNAPSHOT=FX-S42
~~~

### Vì sao ví dụ này chọn như vậy?

1. `loadOrderAsync` và `loadRatesAsync` được **khởi tạo riêng** vì nguồn Order và rates snapshot độc lập khi đã biết hai IDs.
2. `thenApply(AsyncRelationDemo::normalize)` biến Order thành Order đã chuẩn hóa, **không mở một Future mới**.
3. `normalized.thenCompose(...)` cần `customerId` của Order để gọi `loadCustomerAsync`.
4. Bên trong callback, `rates.thenCombine(customer, ...)` lấy **hai kết quả độc lập với nhau sau khi đã có Order**, rồi gọi `build(order, rates, customer)`.
5. `dependentRate` minh họa trường hợp rate **không thể tải trước** vì currency chỉ có sau Order; dùng `thenCompose` là đúng.
6. Một `CompletableFuture<Order> normalized` có thể có **hai dependent stages** (`row` và `dependentRate`); nó không one-shot như Java Stream.
7. `BigDecimal` được dùng để tính tiền với scale và rounding rõ, không dùng `double` cho số tiền.
8. `io.shutdown()` được gọi sau khi `join` của các nhánh trong ví dụ. Với chương trình thực tế, cần deadline/shutdown policy và quản lý mọi Future có thể còn chạy sau timeout.
9. Kết quả được **in** ra, không commit database hay broker; không được gọi đây là exactly-once pipeline hoặc checkpointed job.

## 11. Những lựa chọn sai vẫn có thể biên dịch

### Sai 1 — `thenApply` tạo Future lồng Future

~~~java
CompletableFuture<CompletableFuture<Customer>> nested =
        loadOrderAsync("O42")
                .thenApply(order ->
                        loadCustomerAsync(order.customerId()));
~~~

Nếu người viết mong `CompletableFuture<Customer>` nhưng code trả `CompletableFuture<CompletableFuture<Customer>>`, phải đổi `thenApply` thành `thenCompose`. Dùng hai lần `join` để “vá” nested Future thường làm flow khó hiểu, không cần thiết và có thể chặn thread.

### Sai 2 — `thenCompose` để thực hiện tính toán thông thường

~~~java
// Callback trả BigDecimal, không phải CompletionStage<BigDecimal>:
future.thenCompose(order ->
        order.amount().multiply(rate)); // sai kiểu
~~~

Dùng `thenApply(order -> order.amount().multiply(rate))` là đúng. Không bọc giá trị bình thường vào `CompletableFuture.completedFuture(value)` chỉ để mọi bước trông giống `thenCompose` nếu không có nhu cầu stage hóa hoặc chọn một Future thật.

### Sai 3 — `thenCombine` khi stage thứ hai cần kết quả của stage thứ nhất

~~~java
CompletableFuture<Order> order = loadOrderAsync("O42");

// Không thể lấy customerId đúng trước khi có Order.
// Điều này KHÔNG phải hai nguồn độc lập sẵn sàng join.
CompletableFuture<Customer> customer =
        loadCustomerAsync("UNKNOWN");
~~~

Không thay bằng `thenCombine` chỉ vì có hai lời gọi tên `load...Async`. Phải dùng `order.thenCompose(o -> loadCustomerAsync(o.customerId()))` hoặc tổ hợp một cách tương đương giữ dependency đúng.

### Sai 4 — Khởi tạo Future “song song” nhưng lại chờ tuần tự

~~~java
Order o = loadOrderAsync("O42").join();
Rates r = loadRatesAsync("FX-S42").join();
return enrich(o, r);
~~~

Hai lời gọi được **khởi tạo sau nhau** vì lời gọi thứ hai chỉ xảy ra khi `join` thứ nhất hoàn tất. Nếu chúng thật sự độc lập, khởi tạo cả hai trước:

~~~java
CompletableFuture<Order> o = loadOrderAsync("O42");
CompletableFuture<Rates> r = loadRatesAsync("FX-S42");
return o.thenCombine(r, this::enrich);
~~~

Ngay cả khi khởi tạo sớm, mức chồng lấp thực tế phụ thuộc nguồn và executor. `thenCombine` không ép API blocking tự trở thành non-blocking.

### Sai 5 — Giấu side effects trong `thenApply`

~~~java
CompletableFuture<Void> saved = orderFuture.thenApply(order -> {
    database.save(order);  // có thể blocking hoặc commit không rõ
    return null;
});
~~~

Code có thể chạy, nhưng loại `Void` không chứng minh `save` đã có durable receipt nếu API chỉ enqueue bất đồng bộ. Nếu `saveAsync` trả `CompletionStage<CommitReceipt>`, dùng `thenCompose` để Future cuối phản ánh đúng kết quả commit.

## 12. Bảng lựa chọn theo số lượng input và quan hệ giữa chúng

| Tình huống trong pipeline | Quan hệ dữ liệu | Giải pháp |
|---|---|---|
| Parse JSON raw bytes thành DTO | Có RawBytes → DTO | `thenApply(parse)` |
| Trim, normalize ID, validate cục bộ | Có Order → NormalizedOrder | `thenApply(normalize)` |
| Dùng customerId đọc customer qua async API | Customer lookup phụ thuộc Order | `thenCompose` |
| Dùng eventTime tra bản giá theo as-of qua async API | Lookup phụ thuộc record | `thenCompose` |
| Bản rule/config đã biết từ run manifest | Config tải độc lập với Orders | `thenCombine` |
| Tải snapshot Orders và reference cùng lúc | Hai nguồn độc lập với nhau, nếu snapshot keys đã biết | `thenCombine` |
| Sau khi đọc Order, gọi rate và customer cùng lúc | Cả hai phụ thuộc Order, độc lập với nhau | `thenCompose` bao ngoài + `thenCombine` bên trong |
| Validate trả `CompletableFuture<Decision>` | Async stage | `thenCompose` |
| Validate trả `Decision` đồng bộ | Pure computation | `thenApply` |
| Hai Futures có thể trả thành công riêng, cần cả hai | AND-join | `thenCombine` |
| Một Future lỗi, muốn tự động query fallback async | Error-dependent async workflow | `exceptionallyCompose` (Java 12+) hoặc `handle` + compose |
| Cần đợi 10 phân vùng | Nhiều Futures bắt buộc | `allOf` + lấy kết quả, có hạn mức in-flight |
| Chỉ muốn log khi xong | Observation, không transform | `whenComplete`, không phục hồi lỗi |
| Muốn biến lỗi thành kết quả hợp lệ có reason | Success/failure as data | `handle` hoặc `exceptionally` theo contract |

## 13. Lỗi lan qua các phép nối như thế nào?

### `thenApply`: lỗi ở upstream hoặc trong mapper

~~~java
CompletableFuture<Integer> failed =
        CompletableFuture.<String>failedFuture(
                new IllegalArgumentException("INVALID_INPUT"))
                .thenApply(String::length);
~~~

Mapper không được gọi vì upstream đã hoàn tất **exceptionally**. Future `failed` tiếp tục mang kết quả lỗi.

Nếu mapper ném exception, dependent Future cũng hoàn tất exceptionally:

~~~java
CompletableFuture<Integer> parsed =
        CompletableFuture.completedFuture("oops")
                .thenApply(Integer::parseInt);
// parsed hoàn tất exceptionally với NumberFormatException.
~~~

### `thenCompose`: lỗi của stage thứ nhất hoặc stage thứ hai

~~~java
CompletableFuture<Customer> customer =
        loadOrderAsync("O42")
                .thenCompose(order ->
                        loadCustomerAsync(order.customerId()));
~~~

- Nếu `loadOrderAsync` lỗi, callback `thenCompose` không được gọi.
- Nếu callback tạo Future nhưng Future đó lỗi, Future kết quả của `thenCompose` mang lỗi.
- Nếu callback tự ném exception hoặc trả `null` thay vì một stage hợp lệ, phép nối không cho kết quả thành công bình thường.

### `thenCombine`: thiếu một nhánh bắt buộc

~~~java
CompletableFuture<Output> combined =
        left.thenCombine(right, this::join);
~~~

- Hàm `join` chỉ có thể chạy khi **cả hai** đầu vào hoàn tất bình thường.
- Nếu một nhánh thất bại, stage kết hợp không thể cho ra kết quả join bình thường.
- **Không mặc định kỳ vọng fail-fast ngay khi nhánh đầu thất bại** nếu nhánh kia còn pending: cách thức/thời điểm hoàn tất exceptional của dependent stage và propagation cụ thể không nên được dùng thay cho timeout tổng thể.
- `thenCombine` không tự hủy truy vấn còn lại, không rollback output đã ghi, không “quarantine” nhánh hỏng.

### Phân biệt phương thức xử lý exception

| Phương thức | Nhận gì? | Có thể làm gì? |
|---|---|---|
| `exceptionally(ex -> fallback)` | Exception (khi upstream lỗi) | Phục hồi bằng **giá trị T** |
| `handle((value, ex) -> result)` | Value hoặc exception | Biến cả success/failure thành kết quả |
| `whenComplete((value, ex) -> sideEffect)` | Value hoặc exception | Quan sát/kết thúc phụ, **không thay thế** failure mặc định |
| `exceptionallyCompose(ex -> fallbackStage)` | Exception | Phục hồi bằng **CompletionStage<T>** |
| `thenApply/thenCompose` | Giá trị khi thành công | Không tự xử lý upstream exceptional completion |

**Đừng dùng `exceptionally(ex -> null)` bừa bãi** chỉ để pipeline tiếp tục: giá trị `null` có thể che lỗi dữ liệu nghiêm trọng. Trong DATA_PROCESSING, cần tách transient retry, validation error, missing reference, permanent poison record và sink unknown-outcome.

## 14. Xử lý lỗi như dữ liệu: không giấu record thất bại

Ví dụ chuyển thành một kiểu kết quả tường minh:

~~~java
record Outcome<T>(T value, String errorCode) {
    static <T> Outcome<T> ok(T value) {
        return new Outcome<>(value, null);
    }

    static <T> Outcome<T> failed(String errorCode) {
        return new Outcome<>(null, errorCode);
    }

    boolean success() {
        return errorCode == null;
    }
}

CompletableFuture<Outcome<ReportRow>> inspected =
        rowFuture.handle((row, error) -> {
            if (error == null) {
                return Outcome.ok(row);
            }
            // Trong production cần phân loại và lưu cause/correlation.
            return Outcome.failed("ENRICHMENT_FAILED");
        });
~~~

Kết quả `Outcome.failed` là **một outcome của xử lý**, không phải tự động một DLQ record bền vững. Nếu source đã được ACK mà output lỗi chỉ còn trong heap, crash có thể làm mất bản ghi. Cần error envelope/source identity, retry budget, durable side output/quarantine và checkpoint policy.

### Chọn fallback theo ngữ nghĩa, không chỉ theo khả năng biên dịch

Một tỷ giá không tải được **không nên** tự động thay bằng `BigDecimal.ONE` rồi công bố doanh thu sai. Fallback hợp lệ có thể là **verified cached snapshot** với version và hạn dùng, hoặc chuyển record sang trạng thái `WAITING_REFERENCE`.

Một trường email hiển thị thiếu có thể có fallback “unknown” nếu hợp đồng cho phép. Hai trường hợp khác nhau vì ảnh hưởng nghiệp vụ khác nhau. `exceptionally`/`handle` chỉ là cơ chế; **ngữ nghĩa dữ liệu do ứng dụng quyết định**.

## 15. Timeout không đồng nghĩa công việc bên dưới đã dừng

`CompletableFuture` có:

~~~java
CompletableFuture<Result> query =
        fetchAsync()
                .orTimeout(3, TimeUnit.SECONDS);
~~~

Khi quá thời hạn, `orTimeout` có thể hoàn tất Future exceptionally bằng `TimeoutException`. Nhưng:

- `orTimeout` **tác động lên chính CompletableFuture receiver**; nếu nhiều dependent stages đang chia sẻ Future đó, cần hiểu rõ phạm vi ảnh hưởng.
- Timeout của Future **không bảo đảm hủy được HTTP/DB task thật sự**. Công việc nền vẫn có thể tiếp tục, sử dụng tài nguyên hoặc tạo side effect.
- Với query có giá trị business, phải phân biệt **deadline của tác vụ**, **deadline toàn pipeline** và **deadline commit**.
- Nếu cần timeout riêng cho một người sử dụng mà không làm thay đổi shared Future, có thể dùng `source.copy().orTimeout(...)` (Java 9+) rồi xử lý derivative Future; điều này cũng không hủy nguồn đang chạy.
- `completeOnTimeout(fallback, timeout, unit)` hoàn tất bình thường với fallback khi hết hạn; chỉ dùng khi fallback **được nghiệp vụ chấp thuận**.

### Ví dụ snapshot tỷ giá dùng chung

~~~java
CompletableFuture<Rates> ratesShared =
        loadRatesAsync("FX-S42");

// Chỉ nhánh báo cáo này hết hạn sau 2 giây,
// không buộc nhánh khác thấy ratesShared bị timeout.
CompletableFuture<Rates> ratesForReport =
        ratesShared.copy()
                .orTimeout(2, TimeUnit.SECONDS);
~~~

Không dùng fallback sang rate latest nếu báo cáo cần snapshot `FX-S42`. Một timeout của lookup chỉ cho biết **chưa có kết quả trong thời hạn**, không chứng minh bản tỷ giá không tồn tại.

## 16. Cancellation và retry không tự được điều phối bởi các phép nối

`CompletableFuture.cancel(boolean)` làm Future đi vào trạng thái cancelled nếu thành công, nhưng không bảo đảm tác vụ I/O gốc, remote transaction hay worker thực sự dừng. Đặc biệt, `CompletableFuture` không sử dụng tham số `mayInterruptIfRunning` để điều khiển interrupt khi xử lý, không giống một số `FutureTask`.

~~~java
CompletableFuture<Result> running = startAsyncWork();
boolean markedCancelled = running.cancel(true);
// Không được suy remote DB đã rollback hoặc HTTP đã dừng.
~~~

Muốn hủy thực sự, client/transport cần cancellation API và quản lý **unknown outcome** của những lần ghi có thể đã hoàn thành ở server.

### Retry phải phân loại lỗi

- **Transient:** mất kết nối, 503, pool cạn tạm thời — retry có giới hạn, backoff/jitter.
- **Permanent input error:** schema sai, amount không parse được — sửa nguồn hoặc quarantine có reason.
- **Reference missing:** cần đúng phiên bản dữ liệu tham chiếu, không mặc định dùng latest.
- **Sink timeout sau write:** có thể đã commit — truy vấn commit receipt/idempotency key trước retry.
- **Business conflict:** cùng eventId nhưng payload/revision khác — xử lý conflict/correction, không ghi đè âm thầm.

Java 17 có `exceptionallyCompose` để trả một fallback asynchronous stage:

~~~java
CompletableFuture<Customer> recovered =
        loadCustomerAsync(customerId)
                .exceptionallyCompose(error ->
                        loadCustomerFromVerifiedCacheAsync(customerId));
~~~

Chỉ hợp lệ nếu fallback cache có version, freshness và quyền sử dụng phù hợp. Đừng viết `exceptionally(error -> null)` để mọi pipeline báo “thành công” khi thật ra output bị thiếu.

## 17. CompletableFuture không tự điều tiết tải hoặc cấp backpressure

Một lỗi khi xử lý hàng triệu record:

~~~java
List<CompletableFuture<Enriched>> tasks =
        millionOrders.stream()
                .map(o -> loadCustomerAsync(o.customerId())
                        .thenApply(c -> enrich(o, c)))
                .toList();
~~~

Code có thể tạo số lượng lớn Future, callback, network requests và pending outputs cùng lúc. **`thenCompose` giải quyết dependency, không giới hạn in-flight**. **`thenCombine` nối hai kết quả, không hạn chế số Futures được tạo**.

Các giới hạn quan trọng:

- Số record/byte đang in-flight, kể cả raw payload và kết quả decode.
- HTTP/DB requests, connections, rate limit theo tenant/key và source partition.
- Executor worker count **và queue capacity**. `Executors.newFixedThreadPool` có queue không giới hạn theo thiết kế thông dụng.
- Retry attempts, backoff scheduling, deadline, task timeout và hủy thật ở transport.
- Kích thước result staging/response buffer và số gap source offsets đang chờ commit.
- DLQ capacity và retention khi xử lý lỗi không thể hoàn tất.

### Với batch hữu hạn, chia waves là một cách dễ giải thích

~~~text
Input N records, maxInFlight=B

Wave 1: 0..B-1       -> start B pipelines -> wait/validate
Wave 2: B..2B-1      -> start B pipelines -> wait/validate
Wave 3: ...          -> start at most B -> wait/validate
~~~

Wave giúp giữ số pipelines được **khởi tạo đồng thời** có giới hạn, nhưng có thể gặp **head-of-line blocking** nếu một record trong wave chậm. Với event streaming lâu dài, cần demand/admission, bounded queues, per-key state và commit-frontier theo partition; không nên đọc vô hạn input vào List rồi mới tạo waves.

## 18. Java 17: chương trình batch bất đồng bộ có giới hạn số pipelines

Ví dụ sau tạo tối đa hai pipelines trước khi đợi một wave. Mỗi pipeline thực hiện `fetchFactAsync`, rồi dựa vào currency của Fact để khởi tạo `fetchRateAsync` (**thenCompose**), sau đó tạo `PricedFact` (**thenApply**). Không gọi network thật.

Lưu thành `BoundedAsyncBatchDemo.java`:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class BoundedAsyncBatchDemo {
    record Fact(String id, String currency, BigDecimal amount) {}
    record PricedFact(String id, BigDecimal usdAmount) {}

    static CompletableFuture<Fact> fetchFactAsync(
            Fact fact, ExecutorService io) {
        return CompletableFuture.supplyAsync(() -> fact, io);
    }

    static CompletableFuture<BigDecimal> fetchRateAsync(
            String currency, ExecutorService io) {
        return CompletableFuture.supplyAsync(() -> {
            return switch (currency) {
                case "USD" -> BigDecimal.ONE;
                case "SGD" -> new BigDecimal("0.75");
                default -> throw new IllegalArgumentException(
                        "Unknown currency: " + currency);
            };
        }, io);
    }

    static CompletableFuture<PricedFact> process(
            Fact fact, ExecutorService io) {
        return fetchFactAsync(fact, io)
                .thenCompose(read ->
                        fetchRateAsync(read.currency(), io)
                                .thenApply(rate ->
                                        new PricedFact(
                                                read.id(),
                                                read.amount()
                                                        .multiply(rate)
                                                        .setScale(2,
                                                                RoundingMode.HALF_EVEN))));
    }

    static List<PricedFact> runWaves(
            List<Fact> input, int maxInFlight,
            ExecutorService io) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight <= 0");
        }
        List<PricedFact> result = new ArrayList<>();

        for (int from = 0; from < input.size();
                from += maxInFlight) {
            int to = Math.min(input.size(),
                    from + maxInFlight);

            List<CompletableFuture<PricedFact>> wave =
                    input.subList(from, to).stream()
                            .map(fact -> process(fact, io))
                            .toList();

            CompletableFuture<?>[] all =
                    wave.toArray(new CompletableFuture<?>[0]);

            CompletableFuture.allOf(all).join();

            for (CompletableFuture<PricedFact> task : wave) {
                result.add(task.join());
            }
        }
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        List<Fact> input = List.of(
                new Fact("E1", "USD", new BigDecimal("100.00")),
                new Fact("E2", "SGD", new BigDecimal("200.00")),
                new Fact("E3", "USD", new BigDecimal("50.00")),
                new Fact("E4", "SGD", new BigDecimal("80.00")),
                new Fact("E5", "USD", new BigDecimal("20.00")));

        ExecutorService io = Executors.newFixedThreadPool(3);
        try {
            List<PricedFact> priced = runWaves(input, 2, io);

            BigDecimal total = priced.stream()
                    .map(PricedFact::usdAmount)
                    .reduce(BigDecimal.ZERO, BigDecimal::add)
                    .setScale(2, RoundingMode.HALF_EVEN);

            System.out.println("OUTPUT=" + priced);
            System.out.println("TOTAL_USD=" + total);
            System.out.println("OUTPUT_COUNT=" + priced.size());
        } finally {
            io.shutdown();
        }
    }
}
~~~

Đối với Java 17:

~~~text
javac --release 17 BoundedAsyncBatchDemo.java
java BoundedAsyncBatchDemo
~~~

Output:

~~~text
OUTPUT=[PricedFact[id=E1, usdAmount=100.00], PricedFact[id=E2, usdAmount=150.00], PricedFact[id=E3, usdAmount=50.00], PricedFact[id=E4, usdAmount=60.00], PricedFact[id=E5, usdAmount=20.00]]
TOTAL_USD=380.00
OUTPUT_COUNT=5
~~~

**Đọc giới hạn đúng:** Mỗi wave khởi tạo tối đa hai pipelines; `allOf` kết thúc bình thường khi mọi pipeline trong wave thành công. `join` chỉ nằm ở **batch driver**, không chặn một callback đang giữ worker dùng để chạy các tác vụ còn lại. Khi một wave lỗi, method ném exception và không trả result hoàn chỉnh; ví dụ không có quarantine/sink transaction. Toàn bộ input vẫn nằm trong RAM. Nếu nhiều caller cùng gọi `runWaves`, việc mỗi caller giới hạn hai pipeline **không** có nghĩa toàn ứng dụng giới hạn hai request. Production phải có admission chung, durable result/side outputs và checkpoint/commit riêng.

## 19. `thenCombine` và `allOf` khác nhau khi fan-in nhiều nguồn

### Hai kết quả có kiểu

~~~java
CompletableFuture<Enriched> joined =
        ordersFuture.thenCombine(
                ratesFuture, this::enrich);
~~~

`thenCombine` đưa trực tiếp **hai giá trị đã hoàn tất bình thường** vào `BiFunction<T,U,V>`, phù hợp join hai nhánh dữ liệu.

### Ba nguồn hoặc nhiều hơn

~~~java
CompletableFuture<A> a = fetchAAsync();
CompletableFuture<B> b = fetchBAsync();
CompletableFuture<C> c = fetchCAsync();

CompletableFuture<Report> result =
        CompletableFuture.allOf(a, b, c)
                .thenApply(ignored ->
                        buildReport(a.join(), b.join(), c.join()));
~~~

`allOf` nhận một tập Futures và trả `CompletableFuture<Void>`. Nó **không tự mang danh sách kết quả**; trong callback chỉ chạy sau `allOf` hoàn tất bình thường, `a/b/c` đã hoàn tất thành công nên lấy bằng `join()` tại đó không phải chờ thêm. Khi có lỗi, stage `allOf` sẽ không chạy callback `thenApply` trên đường thành công; muốn biết **mọi lỗi**, phải kiểm tra outcomes từng nhánh thay vì chỉ ghi một `CompletionException` chung.

`allOf` không điều tiết tải. Với mười nghìn Futures, cần giới hạn admission thay vì tạo tất cả rồi mới `allOf`.

### Kết hợp Compose và Combine theo graph lớn hơn

~~~java
CompletableFuture<Report> report =
        fetchOrderAsync(orderId)
                .thenCompose(order -> {
                    CompletableFuture<Price> price =
                            fetchPriceAsync(order.sku(), order.eventTime());
                    CompletableFuture<Customer> customer =
                            fetchCustomerAsync(order.customerId());

                    return price.thenCombine(customer,
                            (p, c) -> buildReport(order, p, c));
                });
~~~

Ở đây cả hai lookup **phụ thuộc Order** nhưng **độc lập với nhau**. Nếu một snapshot reference đã biết từ run manifest trước Order, khởi động lookup đó **trước** `fetchOrderAsync` hoặc ngoài `thenCompose` có thể giảm đường tới hạn, miễn snapshot contract vẫn đúng.

## 20. Phân biệt data dependency với control dependency

Một bước cần dữ liệu từ bước trước:

~~~text
Parse raw -> Order.customerId -> Customer lookup
~~~

Đây là **data dependency**. `thenCompose` thể hiện rõ vì phải tạo Future dựa trên Order.

Một bước chỉ cần chắc chắn việc trước đã hoàn tất nhưng **không cần giá trị**:

~~~text
Write audit record -> then publish signal
~~~

Đây là **control dependency**; có thể vẫn dùng `thenCompose(receipt -> publishAsync(...))` khi bước sau là async, hoặc `thenRun`/`thenAccept` khi callback không trả dữ liệu và hợp đồng đã đủ. Không dùng `thenCombine` để ép publish chạy cùng lúc với audit nếu cần publish **sau commit**.

### Tác vụ có điều kiện: chỉ chọn một nhánh

~~~java
CompletableFuture<RouteReceipt> routed =
        validateAsync(raw)
                .thenCompose(validation -> {
                    if (validation.valid()) {
                        return writeAcceptedAsync(validation.value());
                    }
                    return writeQuarantineAsync(validation.reason());
                });
~~~

Dùng `thenCompose` vì phải dựa vào kết quả validation để **chọn stage**. Nếu khởi động cả `writeAcceptedAsync` và `writeQuarantineAsync` rồi dùng `thenCombine`, cả hai side effects có thể chạy, trái hợp đồng routing.

### Không thể dùng các phép nối để “sửa” chu trình phụ thuộc

Nếu A cần output B và B cần output A, đó là DAG **có chu trình**, không có nguồn thông tin khởi đầu. `thenCompose` không tự phá vòng chờ; `thenCombine` có thể đợi vô hạn. Phải chỉnh mô hình state, cơ chế bootstrap hoặc phân rã dependency trước.

## 21. Thứ tự Future completion khác thứ tự source offset và business version

Một nguồn P0 có ba events:

~~~text
P0 offset 10: lookup chậm -> done sau 900 ms
P0 offset 11: lookup nhanh -> done sau 50 ms
P0 offset 12: lookup nhanh -> done sau 70 ms
~~~

Các chain `thenApply/thenCompose` của mỗi event có thể hoàn tất **không theo offset order**. `thenCombine` chỉ bảo đảm quan hệ join **trong một phép xử lý**, không ép event offset 10 phải hoàn tất trước offset 11.

### Commit frontier của nguồn

Giả sử sink:

~~~text
offset 10 -> PENDING
offset 11 -> COMMITTED
offset 12 -> COMMITTED
~~~

Nếu checkpoint lưu `nextOffset` cho partition, không được lưu 13 khi offset 10 chưa có **durable main result hoặc durable routed failure record** theo policy. Frontier an toàn là 10, giả sử những offset trước 10 đã được xử lý an toàn.

**Số Futures đã complete không bằng số records có thể ACK**, và completed Future chỉ là bằng chứng commit nếu API **định nghĩa completion theo durable receipt**.

### State update theo key/version

Một tài khoản A có delta:

~~~text
A version 10: balance += 100
A version 11: balance -= 20
A version 12: balance += 50
~~~

Nếu v12 hoàn tất lookup trước v11, không được apply vào keyed state trước khi xử lý v11 khi hợp đồng đòi version liên tục. Có thể tạo dependency chain:

~~~java
CompletableFuture<State> afterV11 =
        afterV10.thenCompose(state ->
                applyVersionAsync(state, eventV11));

CompletableFuture<State> afterV12 =
        afterV11.thenCompose(state ->
                applyVersionAsync(state, eventV12));
~~~

Chain thể hiện thứ tự **theo key** nhưng không chứng minh exactly-once sink effect hoặc tự phát hiện version bị trùng/gap. Cần sequence checks, conditional state revision, snapshot/checkpoint, per-key backpressure và handling khi một stage lỗi.

**Không tuần tự hóa toàn cluster một cách không cần thiết.** Các keys độc lập có thể chạy song song, nhưng cross-key business invariant vẫn cần transaction/protocol phù hợp.

## 22. Streaming: ghép tương lai kết quả không tự tạo event-time window

Trong một micro-batch:

~~~text
Event E1: eventTime=10:03, arrival=10:04
Event E2: eventTime=10:01, arrival=10:06
Event E3: eventTime=10:02, arrival=11:00  (late)
~~~

Có thể dùng `thenCompose` để tra reference theo thời gian sự kiện, rồi `thenCombine` với một config snapshot đã tải độc lập. Tuy nhiên không có phép nào tự:

- gán event vào tumbling/session window;
- phát watermark hoặc quyết định allowed lateness;
- quản lý keyed/window state giữa các batches;
- đóng cửa sổ khi đủ dữ liệu;
- tạo retraction/correction khi event muộn đến sau bản tạm;
- hỗ trợ checkpoint/restore sau crash.

### Source record và reference phải nhất quán theo thời gian

Nếu E1 cần bản giá có hiệu lực tại 10:03, `fetchPriceAsync` phải nhận `sku, eventTime, referenceSnapshot/version` đúng. Lấy rate “latest tại lúc callback hoàn tất” có thể cho kết quả khác khi replay. Sự khác biệt là **time/reference contract**, không phải lỗi của `thenCombine`.

### Async lookup hoàn tất muộn không được tự đổi event time

E3 được xử lý lúc 11:00 nhưng `eventTime=10:02` vẫn thuộc window `[10:00,10:05)` theo policy. Đừng gán processing timestamp mới chỉ vì lookup Future trả kết quả muộn.

## 23. Batch và phân tán: Future join không phải global data join

Ví dụ có ba workers:

~~~text
Worker A: VN partial=120
Worker B: VN partial=80
Worker C: SG partial=90
~~~

Mỗi worker có thể sử dụng Java Stream và CompletableFuture để lấy dữ liệu, join reference và tính partial. Nhưng `thenCombine` giữa hai Futures trong **một JVM** không tự chuyển VN partial của A và B về cùng global reducer.

Kết quả đúng cần bước phân tán:

~~~text
A VN=120 ----+
             +--> shuffle/merge by region --> VN=200
B VN=80 -----+

C SG=90 -------------------------------> SG=90
~~~

Một global report cần:

1. Source/chunk/partition manifest bất biến hoặc offset ranges rõ.
2. Stable chunk ID và attempt identity để retry không tạo duplicate partial.
3. Key partitioning/shuffle hoặc merge ở coordinator theo business grain.
4. Phép gộp associative và identity phù hợp (sum, count, min/max), policy distinct/average riêng.
5. Đối soát mọi chunk bắt buộc đã commit, rồi atomic publish output version.

### Aggregate dễ sai khi ghép results

Nếu mỗi worker trả average rồi coordinator trung bình các averages, kết quả sai khi số phần tử mỗi worker khác nhau. Phải gộp `sum + count` hoặc weighted statistics. Nếu mỗi worker trả distinct SKU count, cộng counts có thể đếm trùng SKU xuất hiện trên nhiều workers.

**Khởi tạo Futures đồng thời không quyết định kết quả đúng của phép merge.** Quan hệ dữ liệu của thuật toán tổng hợp quan trọng hơn scheduling.

## 24. Side effects và output publication phải nằm sau commit receipt

Đây là pattern nguy hiểm:

~~~java
CompletableFuture<Void> saved =
        dataFuture.thenApply(data -> {
            sink.writeAsync(data); // BỎ QUA Future của write!
            return null;
        });
~~~

`saved` có thể thành công ngay sau khi **gửi yêu cầu** mà write thật chưa hoàn tất. Nếu caller commit source offset khi `saved` xong, crash có thể gây mất dữ liệu.

Đúng hơn:

~~~java
CompletableFuture<CommitReceipt> saved =
        dataFuture.thenCompose(
                data -> sink.writeAsync(data));
~~~

Khi đó Future kết quả phản ánh completion của `writeAsync`. Nhưng vẫn phải hỏi: API viết trả complete khi **đã queue**, **đã nhận ACK**, hay **đã commit durable**? Chỉ loại `CommitReceipt` và contract tương ứng mới giải thích được độ bền.

### Publication barrier

Một batch có thể:

~~~text
Input snapshot
  -> asynchronous fetch/normalize/join
  -> collect complete results
  -> write staging objects with checksums
  -> all required sink commits acknowledged
  -> validate counts/aggregates/side outputs
  -> atomic publish result manifest
~~~

Không dùng `allOf` của những Futures chỉ đại diện “đã enqueue write” để tuyên bố công bố hoàn tất. Nếu một side effect đã xảy ra nhưng Future báo timeout, cần kiểm tra receipt/idempotency trước khi replay.

## 25. Bài tập nhận diện quan hệ dữ liệu: chọn phép nối trong tình huống cụ thể

Không chỉ nhớ tên phương thức; hãy phân tích những thông tin **đã có lúc bắt đầu** và kết quả **hàm callback sẽ trả**.

| Yêu cầu | Đầu vào đã sẵn | Đầu vào còn phụ thuộc | Chọn và lý do |
|---|---|---|---|
| Chuẩn hóa mã vùng từ Order | Order | Không | `thenApply`: Order → Order |
| Parse JSON thành một DTO | Raw JSON | Không | `thenApply`: String → DTO |
| Lấy số lượng phần tử của List từ Future | List | Không | `thenApply`: List → int |
| Tải customer theo customerId nằm trong Order | Future<Order> | customerId sau Order | `thenCompose` |
| Tải rate theo currency/event time nằm trong Order | Future<Order> | key của rate sau Order | `thenCompose` |
| Tải Order O42 và rates snapshot S42 | Biết cả O42 và S42 | Không | Khởi tạo hai Futures, `thenCombine` |
| Tải profile và feature flags đã biết tenant | Biết profile key và tenant | Không | `thenCombine` khi cả hai kết quả cần thiết |
| Sau Order, tải price và customer theo hai key khác nhau | Biết key sau Order | Hai lookup độc lập lẫn nhau | `thenCompose` bên ngoài, `thenCombine` bên trong |
| Sau validation, ghi accepted hoặc quarantine | Validation result | Route được xác định sau | `thenCompose` chọn **một** Future |
| Format ReportRow thành JSON | ReportRow | Không | `thenApply` |
| Ghi JSON async và lấy receipt | JSON | Sink write phụ thuộc JSON | `thenCompose` |
| Cần cả config và schema cùng phiên bản đã biết | Hai source IDs đã biết | Không | `thenCombine` hoặc `allOf` |
| Một nhánh lookup lỗi, dùng cache versioned async | Kết quả lỗi | Fallback phát sinh khi lỗi | `exceptionallyCompose`, không dùng `thenCombine` |
| Biến lỗi thành `Outcome<T>` | Completion result hoặc exception | Không | `handle` |
| Log khi stage hoàn tất | Completion signal | Không cần đổi value | `whenComplete`, không thay recovery |
| Đợi 20 partition reports | 20 Futures (đã có) | Không | `allOf` có bounded admission và checks |
| Chỉ cần một response nhanh nhất | Hai nguồn thay thế thực sự | Không cần join cả hai | Họ `applyToEither` khi semantics cho phép |
| Cập nhật cùng account theo version 10→11 | State version trước | Version sau phụ thuộc commit trước | `thenCompose` trong per-key chain |

### Một câu hỏi tự kiểm tra

Giả sử đã có:

~~~java
CompletableFuture<Order> order = fetchOrderAsync(id);
CompletableFuture<Rules> rules = fetchRulesAsync(ruleSnapshotId);
~~~

Muốn tạo một `PricedOrder` cần `Order`, `Rules` và một `Rate` được tra bằng `Order.currency`.

Một đồ thị đúng:

~~~text
orderId -> fetchOrder -> Order --------+---- fetchRate(Order.currency) -> Rate
                                      |                                  |
ruleSnapshotId -> fetchRules ---------+----------------------------------+--> price
~~~

Một cách diễn đạt:

~~~java
CompletableFuture<PricedOrder> priced =
        order.thenCompose(o -> {
            CompletableFuture<Rate> rate =
                    fetchRateAsync(o.currency(), o.eventTime());

            CompletableFuture<OrderRules> joined =
                    rules.thenApply(r -> r.forOrder(o));

            return rate.thenCombine(
                    joined,
                    (rateValue, rulesValue) ->
                            calculate(o, rateValue, rulesValue));
        });
~~~

Ở đây `rules` có thể khởi tạo sớm, còn `rate` phải chờ Order. `r.forOrder(o)` là một phép biến đổi giá trị nên dùng `thenApply`. Các tên API/kiểu `OrderRules` và `calculate` chỉ là **pseudo-code dùng để luyện đọc quan hệ**, không phải chương trình độc lập.

## 26. Ma trận kiểm thử `thenApply`, `thenCompose` và `thenCombine`

| Ca thử | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Apply biến đổi thuần | Future thành công với `Order` | Nhận `NormalizedOrder` |
| Apply trả nested stage | Lambda trả `CompletableFuture<T>` | Kiểu là Future của Future; nhận ra cần Compose |
| Apply callback ném lỗi | Parse dữ liệu sai | Dependent Future exceptional |
| Apply upstream lỗi | Raw Future exceptional | Mapper không được gọi |
| Apply Async executor | Callback rõ executor | Chạy theo scheduling executor được cấp, không dựa tên thread |
| Compose lookup phụ thuộc | CustomerId chỉ biết sau Order | Không fetch customer trước Order |
| Compose flatten | Callback trả `CompletionStage<Customer>` | Future cuối là Customer, không nested |
| Compose stage bên trong lỗi | Customer lookup 404/error | Dependent Future exceptional |
| Compose callback ném lỗi | Không có currency hợp lệ | Dependent Future exceptional |
| Compose callback trả null | Stage không hợp lệ | Không thành công bình thường |
| Compose conditional route | Validation PASS/FAIL | Chỉ route tương ứng được chạy |
| Combine hai input thành công | Order và Rates | Join nhận cả hai giá trị |
| Combine input chậm | Rates chậm hơn Order | Callback chỉ chạy khi cả hai success |
| Combine một input fail | Rate error | Không gọi success-combiner |
| Combine nhánh còn pending | Một Future fail, một Future chưa xong | Timeout/cancellation policy tránh chờ vô hạn |
| Combine đã complete sẵn | Hai completed Futures | Kết quả đúng dù callback có thể chạy sớm |
| Hai Futures khởi tạo tuần tự với `join` | B chỉ fetch sau A join | Không kỳ vọng overlap |
| Hai Futures khởi tạo trước Combine | A/B độc lập | Cho phép overlap, đo thực tế |
| Shared Future nhiều dependents | Cùng Order chia hai nhánh | Hợp lệ, không one-shot |
| Shared mutable result | Hai callbacks cùng mutate List | Phát hiện race/aliasing |
| `allOf` ba Futures | A/B/C success | Build report với cả ba |
| `allOf` một Future error | B error | Không chạy callback success, xử lý lỗi |
| Timeout `orTimeout` | Lookup không trả | Nhánh hết hạn, underlying I/O không mặc nhiên hủy |
| Shared Future bị `orTimeout` | Nhiều dependents | Hiểu rõ tác động tới receiver/shared |
| Timeout trên `copy()` | Nhánh riêng chậm | Không biến shared source thành timeout do thao tác trên copy |
| `completeOnTimeout` | Rate API chậm | Không dùng fallback sai nghiệp vụ |
| Cancel đang có I/O | Hủy Future | Không giả remote transaction đã rollback |
| Single-thread executor + blocking join | Task chờ task cùng pool | Test phát hiện deadlock/starvation |
| Fixed pool + overload | Nhiều callers | Bounded admission/queue thực tế |
| Wave size 2 | 5 Facts | Không tạo quá 2 pipelines trong wave |
| Wave results | E1..E5 | 5 outputs, sum 380.00 |
| Wave một task fail | Unsupported currency | Không công bố result một phần |
| Data snapshot sai | Rates snapshot khác run manifest | Preflight mismatch, không join bừa |
| Temporal join | EventTime 10:03 | Rate as-of đúng, không lấy latest do callback muộn |
| Keyed state order | A v11 chậm, v12 nhanh | Không commit v12 trước v11 theo contract |
| Offset gap | P0 offset10 pending, 11/12 done | Checkpoint không vượt record chưa safe |
| Sink enqueue vs committed | API trả Future hoàn tất khi enqueue | Không coi như durable receipt |
| Unknown sink outcome | Timeout sau DB commit | Idempotency key/lookup receipt trước retry |
| Parallel branch fail | One API fail, another still running | Cleanup/retry budget không phụ thuộc auto-cancel |
| Empty batch | `List.of()` | Output rỗng hợp lệ, không tạo records |
| Duplicate event | Replay cùng `eventId` | Idempotent sink không double count |
| Collector numeric | BigDecimal 2 decimals | Đối soát đúng scale/rounding |
| Main Java demo | O42 + FX-S42 + C7 | USD=150.00, tier GOLD |
| Bounded demo | 5 Facts, wave 2 | Total 380.00 và count 5 |

### Cách kiểm thử tránh phụ thuộc vào scheduler

Không viết test “A phải chạy trước B vì trên máy tôi `thenApply` luôn chạy cùng thread”. Thay vào đó, dùng **CompletableFuture chưa hoàn tất** được hoàn tất chủ động trong test, assertion trên:

- callback đã/chưa được gọi trước khi dependencies hoàn tất;
- kết quả cuối đúng;
- lỗi được lan truyền và phân loại đúng;
- không phát side effects ở nhánh không được chọn;
- không công bố khi còn một input bắt buộc unresolved.

Ví dụ dùng manual completion:

~~~java
CompletableFuture<Integer> left = new CompletableFuture<>();
CompletableFuture<Integer> right = new CompletableFuture<>();
CompletableFuture<Integer> sum =
        left.thenCombine(right, Integer::sum);

left.complete(20);
assert !sum.isDone();
right.complete(22);
assert sum.join() == 42;
~~~

Đoạn test này không dựa vào thread nào chạy callback; nó kiểm tra **quan hệ AND giữa hai đầu vào**. Trong sản phẩm, dùng assertion framework rõ thay vì chỉ `assert` vì Java `assert` mặc định có thể bị vô hiệu nếu không bật `-ea`.

## 27. Quan sát vận hành: đo phụ thuộc dữ liệu và kết quả bền vững

| Metric | Câu hỏi |
|---|---|
| `async_pipeline_created_total` | Có bao nhiêu pipeline/records được nhận? |
| `async_pipeline_in_flight` | Bao nhiêu pipelines còn chưa complete? |
| `async_input_bytes_in_flight` | Dung lượng raw/decoded đang giữ bao nhiêu? |
| `async_executor_queue_depth` | Queue của executor có sắp quá giới hạn? |
| `async_executor_active_threads` | Worker pool có bão hòa? |
| `async_stage_duration_seconds{stage}` | Stage parse, lookup, combine, write mất bao lâu? |
| `async_stage_failures_total{type}` | Validation, reference, timeout, sink lỗi loại nào? |
| `async_stage_timeout_total` | Tác vụ nào vượt deadline? |
| `async_dependency_wait_seconds` | Chờ dữ liệu bắt buộc chiếm bao nhiêu thời gian? |
| `async_lookup_cache_hit_ratio` | Có giảm được API dependency và tải không? |
| `async_retries_total{category}` | Retry transient hay retry vĩnh viễn? |
| `async_sink_unknown_outcomes_total` | Có bao nhiêu lần timeout chưa rõ commit? |
| `async_sink_commits_total` | Số result durable đã ghi, không chỉ enqueue |
| `async_source_checkpoint_gaps` | Có offset bị pending nhưng offsets sau đã xong? |
| `async_key_version_conflicts_total` | Có state theo key bị version gap/duplicate? |
| `async_result_reconciliation_mismatch_total` | Group/window totals sau merge có đúng? |
| `async_deadline_exceeded_total` | End-to-end SLA bị vi phạm bao nhiêu? |
| `async_live_slo_violations_total` | Backfill/retry có làm ảnh hưởng traffic live? |

Đặt scope nhãn có cardinality kiểm soát được (stage type, outcome, source type). Tránh đưa `customerId`, `eventId` hoặc raw request ID vào metric labels. Dùng tracing/log/audit có phân quyền cho từng record.

### Phân biệt thời gian chờ và thời gian thực thi

Một pipeline cuối có latency cao có thể vì:

- Chờ A hoàn tất mới biết key để khởi tạo B (**dependency wait**).
- Bị executor queue chặn (**queue wait**).
- Rate API chậm (**remote I/O**).
- Chờ nhánh còn lại ở `thenCombine` (**join wait**).
- Sink đã xếp hàng nhưng commit chậm (**durability wait**).

Tối ưu đúng chỗ: prefetch những nguồn thật sự độc lập, tăng capacity với quota hợp lệ, cache versioned reference, hoặc thay thuật toán. **Không đổi hết `thenApply` thành `thenApplyAsync`** khi bottleneck nằm ở DB.

## 28. Những lỗi phổ biến cần tránh

1. **Chọn `thenCompose` cho mọi bước vì nghe có vẻ bất đồng bộ.** Nếu callback trả U thông thường, dùng `thenApply`.
2. **Dùng `thenApply` với callback trả Future.** Tạo nested Future, lỗi/timeout khó quản lý.
3. **Dùng `thenCombine` khi key của Future B chỉ có từ kết quả A.** B không thực sự độc lập.
4. **Chặn bằng `join` trong callback trên executor nhỏ.** Có thể starvation/deadlock.
5. **Bỏ qua việc tạo hai Futures trước Combine.** Nếu tạo B sau khi A join, không có overlap.
6. **Cho rằng `thenCombine` tự chạy hai API.** Nó chỉ đăng ký quan hệ kết quả.
7. **Cho rằng `thenCombine` tự làm relational join đúng.** Cần key/cardinality/reference snapshot.
8. **Cho rằng `thenCompose` tự giao dịch hóa hai bước I/O.** Nó chỉ nối dependent stages.
9. **Cho rằng `thenApplyAsync` tự làm blocking I/O non-blocking.** Nó chỉ dời callback sang executor.
10. **Không cấp executor riêng cho task blocking/CPU nặng.** Có thể chiếm thread hoàn tất stage khác.
11. **Quên đóng executor/service lifecycle.** Threads/queue và tài nguyên có thể rò rỉ.
12. **Truyền mutable List/Map qua nhiều dependents không bảo vệ.** Có race, không deep-copy.
13. **Bỏ mọi exception bằng fallback null/zero.** Dữ liệu sai nhưng pipeline báo success.
14. **Retry write sau timeout không kiểm tra receipt.** Có thể double effect.
15. **Nghĩ `cancel(true)` chắc chắn dừng HTTP/DB.** Future cancellation không tương đương remote cancellation.
16. **Coi `orTimeout` chỉ tác động nhánh riêng.** Nó mutate receiver, có thể ảnh hưởng shared Future.
17. **Cho rằng `allOf` tự trả List kết quả.** Nó trả Void và không giới hạn số Future.
18. **Tạo một Future cho mọi record của input vô hạn.** Dễ hết RAM/connection pool.
19. **Dùng fixed pool nhưng không giới hạn queue/clients.** Fixed threads không đồng nghĩa bounded workload.
20. **Không định nghĩa deadline tổng pipeline và retry budget.** Một nhánh pending có thể giữ join vô hạn.
21. **Không tách commit receipt khỏi “request queued”.** Source ACK sai thời điểm.
22. **Không theo dõi contiguous offset frontier.** Event sau hoàn tất trước event trước làm checkpoint sai.
23. **Để state delta v12 ghi trước v11.** Logic bị phá dù cả hai Future success.
24. **Gán event time bằng callback completion time.** Sai cửa sổ khi lookup chậm/late event.
25. **Lấy reference latest khi cần as-of snapshot.** Replay có thể tạo kết quả khác.
26. **Coi Java CompletableFuture là streaming engine phân tán.** Nó không tự có shuffle, watermark và checkpoint.
27. **Cộng distinct counts của các worker như sum.** Global distinct sai khi keys trùng.
28. **Công bố kết quả sau `toList` hoặc `allOf` trong RAM.** Chưa có durable output.
29. **Đánh đồng Future completed exceptionally với lỗi nguồn không thể retry.** Cần phân loại và lưu provenance.
30. **Chỉ kiểm thử thứ tự log threads.** Quan hệ dữ liệu mới là đặc tính đúng cần test.

## 29. Runbook thiết kế và triển khai một DAG bất đồng bộ

### Giai đoạn A — Mô hình hóa

1. Ghi rõ **grain** của source và output: Order, LineItem, Customer, price snapshot, window, aggregate.
2. Vẽ DAG và đánh dấu từng cạnh: **value transform**, **dependent async call**, hay **independent input join**.
3. Pin source/rule/reference snapshot và event-time semantics cần tái hiện.
4. Định nghĩa type cho từng stage bằng immutable records, không dùng context mutable không bảo vệ.
5. Chọn `thenApply`, `thenCompose`, `thenCombine` theo **kiểu callback và dependency**, không theo performance đoán trước.

### Giai đoạn B — Điều phối

6. Khởi tạo các nguồn thật sự độc lập sớm, tránh blocking join trong callback.
7. Chỉ định executor phù hợp cho CPU-bound/blocking callbacks; quản lý pool queue/lifecycle.
8. Giới hạn records/bytes/in-flight và per-tenant/key quotas.
9. Định nghĩa timeout, retry budget, transient/permanent error policy và cancellation ở transport.
10. Dùng `handle`/`exceptionallyCompose` có kiểm soát; không che invalid data bằng mặc định thiếu nghĩa.

### Giai đoạn C — Commit và vận hành

11. Thiết kế sink write Future hoàn tất theo **durable commit receipt** nếu dùng cho checkpoint.
12. Thêm idempotency/result revision, xử lý unknown outcome.
13. Với nguồn có offset, theo dõi contiguous committed frontier; với state, kiểm tra per-key version.
14. Với streaming, quản lý watermark/window/late data bên ngoài `CompletableFuture`.
15. Với batch/distributed, merge đúng chunk attempts, đối soát count/sum và publish immutable result version.
16. Thêm metrics cho dependency wait, executor queue, remote I/O, in-flight và sink commits.

### Giai đoạn D — Kiểm chứng

17. Unit-test các quan hệ bằng manually completed Futures, không dựa scheduler.
18. Failure-injection: stage fail, rate missing, timeout, cancellation, sink unknown outcome, retry sau crash.
19. Load-test số tasks đồng thời, hot key, queue saturation, latency p95/p99 và backpressure.
20. Đối soát output theo logical events và reference implementation.
21. Kiểm tra security: không log secrets/raw PII, giữ ACL/retention của intermediate result và failure store.
22. Chỉ công bố kết quả và ACK nguồn khi đạt acceptance criteria, không khi vừa “tạo xong DAG”.

## 30. Checklist cuối và quy tắc nhớ nhanh

- [ ] Đã xác định đâu là **giá trị đã có**, đâu là **stage cần mở sau**, đâu là **nguồn độc lập**.
- [ ] Lambda trả **U thông thường** → chọn `thenApply`.
- [ ] Lambda trả **CompletionStage<U>` phụ thuộc T → chọn `thenCompose`.
- [ ] Hai stages có thể khởi tạo độc lập, cần cả T và U → chọn `thenCombine`.
- [ ] Khi nhiều stages, dùng `allOf`/tổ hợp có kiểu và giới hạn in-flight.
- [ ] Nếu lookup B cần key từ A, không giả vờ B độc lập.
- [ ] Nếu sau A có hai lookup độc lập với nhau, dùng `thenCompose` ngoài + `thenCombine` trong.
- [ ] Không dùng `join` blocking bên trong callback đang giữ worker pool cần phục vụ phần còn lại.
- [ ] Chọn `thenApplyAsync/thenComposeAsync/thenCombineAsync` theo scheduling thực sự, không đổi data semantics.
- [ ] Executor có lifecycle rõ, queue/admission không vô hạn, backpressure phù hợp.
- [ ] Dữ liệu chia sẻ qua nhiều Future branches là immutable hoặc có ownership/synchronization.
- [ ] Có phân loại lỗi: invalid input, missing reference, timeout, transient 503, sink conflict.
- [ ] `exceptionally`/`handle` không che lỗi bắt buộc phải quarantine hoặc retry.
- [ ] `orTimeout` và `completeOnTimeout` được dùng đúng phạm vi; hiểu chúng có thể thay receiver.
- [ ] Cancellation không được xem là remote rollback; unknown sink commit outcome có chính sách.
- [ ] Source/rule/reference versions được pin khi cần replay và so sánh kết quả.
- [ ] `thenCombine` không được coi là bằng chứng join đúng key/cardinality/time.
- [ ] Có giới hạn in-flight theo record/byte/API key và per-tenant/partition.
- [ ] Với batch, result chỉ công bố sau mọi input/chunk/side output bắt buộc hoàn thành.
- [ ] Với streaming, offset frontier dựa trên durable results, không dựa vào Future completion thuần túy.
- [ ] Với stateful processing, giữ per-key version, duplicate/gap/late policy.
- [ ] Với event time, callback completion không được ghi đè mốc sự kiện.
- [ ] Với distributed processing, có shuffle/merge, stable chunk IDs và idempotent output.
- [ ] Có test cho cả ba phép nối, lỗi/timeout, Future lồng, race và kết quả rỗng.
- [ ] Có đối soát count/sum/dedup theo grain và metric latency/in-flight/sink commits.

**Ghi nhớ:** Trong Java 17, `thenApply` là lựa chọn khi bước sau **tính một giá trị từ một giá trị**; `thenCompose` khi bước sau **phải dùng giá trị trước để khởi tạo một Future phụ thuộc**; `thenCombine` khi **hai Future độc lập về điều kiện khởi tạo** cung cấp hai giá trị cần được kết hợp. Các phép nối mô tả **quan hệ dữ liệu và thứ tự kích hoạt**, không tự tạo transaction, backpressure, checkpoint hay đảm bảo kết quả nghiệp vụ đúng. Với **DATA_PROCESSING**, hãy vẽ DAG trước, chọn operator theo kiểu callback, bảo vệ snapshot/version, giới hạn tải, dùng durable commit receipts và đối soát kết quả trước khi công bố.



