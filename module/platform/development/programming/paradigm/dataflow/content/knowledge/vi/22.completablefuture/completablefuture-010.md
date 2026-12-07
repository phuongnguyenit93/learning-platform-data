# Thời hạn chờ với orTimeout và completeOnTimeout

Trong một dataflow bất đồng bộ, một tác vụ có thể chờ database, HTTP service, message broker hoặc một `CompletableFuture` phụ thuộc khác. Nếu dependency phản hồi quá chậm, các stage phía sau cũng phải chờ, request giữ tài nguyên lâu hơn và độ trễ toàn pipeline tăng. Một timeout đặt ra giới hạn thời gian chờ để hệ thống có thể chuyển sang trạng thái lỗi hoặc dùng một giá trị thay thế đã được định nghĩa.

Java cung cấp hai method tiện ích từ Java 9 trên `CompletableFuture`:

- `orTimeout(timeout, unit)`: nếu future chưa hoàn tất trong thời hạn, nó được hoàn tất exceptional bằng `TimeoutException`.
- `completeOnTimeout(value, timeout, unit)`: nếu future chưa hoàn tất trong thời hạn, nó được hoàn tất bình thường bằng giá trị `value`.

Hai method có vẻ giống nhau vì đều đặt bộ đếm thời gian, nhưng hợp đồng kết quả rất khác. `orTimeout` báo rằng computation không đáp ứng deadline; `completeOnTimeout` biến quá hạn thành một kết quả fallback. Chọn sai có thể khiến lỗi dependency bị che giấu như dữ liệu hợp lệ hoặc khiến pipeline thất bại dù một giá trị dự phòng đã được chấp nhận.

Bài này thuộc chương **CompletableFuture** của module `DATAFLOW_PROGRAMMING`. Chúng ta sẽ tìm hiểu semantics của hai API, race giữa completion thật và timeout, ảnh hưởng lên future dùng chung, khác biệt giữa timeout và cancellation, deadline theo từng stage/toàn request, xử lý exception, kiểm thử và cách chọn fallback an toàn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cách `orTimeout` và `completeOnTimeout` hoàn tất một future.
2. Phân biệt exceptional completion với normal completion bằng fallback.
3. Hiểu hai method trả về chính future được gọi và ảnh hưởng tới các dependent stage dùng chung.
4. Xử lý race giữa kết quả thật và timeout.
5. Phân biệt timeout của future với việc hủy tác vụ hoặc dừng I/O thực tế.
6. Thiết kế timeout cho từng dependency và deadline end-to-end.
7. Xử lý `TimeoutException` qua `get`, `join`, `exceptionally`, `handle` và `whenComplete`.
8. Kiểm thử timeout mà không phụ thuộc vào thời gian chờ dài hoặc flaky test.

## 1. Vì sao dataflow cần timeout?

Một graph có thể có nhiều dependency nối tiếp:

```mermaid
flowchart LR
    A["Receive request"] --> B["Load order"]
    B --> C["Call inventory"]
    C --> D["Calculate shipping"]
    D --> E["Write response"]
```

Nếu `Call inventory` không bao giờ hoàn tất, các bước tính shipping và ghi response không thể tiến triển. Request có thể giữ connection, memory, permit hoặc slot của worker trong thời gian dài. Khi nhiều request cùng bị treo, hệ thống có thể cạn tài nguyên dù CPU không bận.

Timeout đặt giới hạn cho thời gian chờ một future. Khi hết hạn, pipeline có thể:

- Trả lỗi timeout cho caller để caller retry hoặc hiển thị thông báo phù hợp.
- Chuyển sang nguồn dự phòng nếu fallback có ý nghĩa nghiệp vụ.
- Bỏ qua một phần dữ liệu tùy chọn và tiếp tục với kết quả suy giảm có đánh dấu.
- Hủy/đóng dependency request nếu API hỗ trợ cancellation thực sự.

Timeout là một phần của hợp đồng observable behavior: caller cần biết kết quả là thành công thật, fallback, timeout hay cancellation.

### Timeout không làm tác vụ chạy nhanh hơn

Timeout chỉ giới hạn thời gian chờ của một future. Nó không tự giảm latency của dependency, không giải phóng connection nếu client không có cơ chế đóng request, và không bảo đảm computation nền đã dừng. Vì vậy cần phân biệt completion state của `CompletableFuture` với lifecycle của tác vụ hoặc I/O mà future đại diện.

## 2. Hai API timeout từ Java 9

Các method có chữ ký:

```java
CompletableFuture<T> orTimeout(long timeout, TimeUnit unit)

CompletableFuture<T> completeOnTimeout(T value, long timeout, TimeUnit unit)
```

Chúng được bổ sung từ Java 9. Tham số `timeout` là số lượng đơn vị thời gian được chỉ định bởi `TimeUnit`, ví dụ `TimeUnit.MILLISECONDS` hoặc `TimeUnit.SECONDS`.

Lời gọi hai method này không block thread gọi để chờ hết thời gian; nó đăng ký hành động timeout và trả về future ngay. Timer có thể được thực thi trễ nếu runtime hoặc máy đang quá tải, vì vậy timeout là giới hạn completion theo scheduler chứ không phải cam kết callback chạy chính xác tại từng millisecond.

Hai method thuộc `CompletableFuture`, không phải method của interface `CompletionStage`. Nếu API trả về `CompletionStage<T>`, có thể gọi `toCompletableFuture()` để lấy view `CompletableFuture` rồi áp timeout; cần hiểu semantics của implementation stage nguồn và tránh giả định mọi implementation có cùng ownership/cancellation behavior.

### orTimeout: quá hạn thì exceptional completion

```java
CompletableFuture<String> response = fetchFromRemote();

response.orTimeout(500, TimeUnit.MILLISECONDS);
```

Nếu `response` chưa hoàn tất sau 500 ms kể từ lúc gọi `orTimeout`, future sẽ được hoàn tất exceptional với `TimeoutException`. Các dependent stage phía sau quan sát lỗi này và đi theo error path, trừ khi có handler chuyển lỗi thành kết quả khác.

Nếu kết quả thật hoàn tất trước timeout, timeout không thay đổi kết quả đã có. Nếu future đã hoàn tất trước khi gọi method, timeout cũng không thay đổi completion đó.

### completeOnTimeout: quá hạn thì trả fallback

```java
CompletableFuture<Inventory> inventory = loadInventory(productId)
        .completeOnTimeout(Inventory.unknown(), 300, TimeUnit.MILLISECONDS);
```

Nếu future chưa hoàn tất trong thời hạn, nó được hoàn tất bình thường với `Inventory.unknown()`. Downstream nhận giá trị fallback như một normal completion. Do đó downstream không tự biết giá trị đến từ service thật hay timeout; nếu nguồn gốc có ý nghĩa, fallback cần mang metadata như `source=FALLBACK` hoặc `stale=true`.

### So sánh nhanh

| Thuộc tính | `orTimeout` | `completeOnTimeout` |
| --- | --- | --- |
| Kết quả khi quá hạn | Exceptional completion | Normal completion với giá trị fallback |
| Error handler có chạy? | Có, nếu lỗi không được xử lý trước đó | Không, vì future hoàn tất bình thường |
| Dùng khi | Quá hạn là lỗi của operation | Có fallback hợp lệ và được chấp nhận |
| Giá trị trả về khi thành công | Kết quả thật | Kết quả thật |
| Giá trị trả về khi quá hạn | Không có normal value | `value` được truyền vào |

Không nên dùng `completeOnTimeout(null, ...)` như một cách mặc định để tránh exception. Null làm downstream khó phân biệt fallback với dữ liệu thiếu và có thể tạo `NullPointerException` ở stage kế tiếp.

## 3. Hai method thay đổi chính future được gọi

Một điểm quan trọng của API là cả `orTimeout` và `completeOnTimeout` trả về **chính instance `CompletableFuture` được gọi**, không tạo một future timeout độc lập như `thenApply` tạo dependent stage mới.

```java
CompletableFuture<String> original = fetch();
CompletableFuture<String> timed = original.orTimeout(1, TimeUnit.SECONDS);

System.out.println(original == timed); // true
```

Điều này có hệ quả nếu nhiều component dùng chung một future. Đặt timeout trên future đó sẽ thay đổi completion state mà tất cả consumer cùng quan sát. Một consumer cần deadline ngắn có thể làm future dùng chung hoàn tất exceptional đối với consumer khác vốn chấp nhận chờ lâu hơn.

### Ví dụ về future dùng chung

```java
CompletableFuture<Profile> shared = profileService.load(userId);

CompletableFuture<Profile> forHttpRequest =
        shared.orTimeout(200, TimeUnit.MILLISECONDS);

CompletableFuture<Profile> forBackgroundJob = shared;
```

Nếu timeout của HTTP request thắng race, `shared` cũng exceptional. Background job cũng nhìn thấy timeout dù deadline riêng của nó dài hơn. Đây thường là hành vi ngoài ý muốn khi một future được chia sẻ qua nhiều nhánh.

### Tạo timeout riêng cho một consumer

Nếu cần deadline riêng, tạo một future độc lập đại diện cho view của consumer, ví dụ dùng `copy()` trên Java 9+ rồi đặt timeout lên bản copy:

```java
CompletableFuture<Profile> shared = profileService.load(userId);

CompletableFuture<Profile> httpView = shared.copy()
        .orTimeout(200, TimeUnit.MILLISECONDS);

CompletableFuture<Profile> backgroundView = shared.copy()
        .orTimeout(5, TimeUnit.SECONDS);
```

Timeout trên `httpView` không trực tiếp hoàn tất exceptional `shared` hay `backgroundView`. Tuy nhiên, nó cũng không hủy computation nguồn; bản copy chỉ tạo completion view riêng. Nếu nguồn tự hoàn tất sau khi view timeout, view đã hoàn tất không đổi trạng thái.

`copy()` trả về `CompletableFuture` được hoàn tất theo kết quả của future nguồn, nhưng caller không thể dùng nó để hoàn tất ngược future nguồn. Đây là lựa chọn hữu ích khi cần giới hạn ảnh hưởng của consumer. Với Java cũ hơn hoặc abstraction khác, có thể tạo dependent stage riêng bằng `thenApply(Function.identity())`, rồi áp timeout lên stage đó.

```java
CompletableFuture<Profile> httpView = shared
        .thenApply(Function.identity())
        .orTimeout(200, TimeUnit.MILLISECONDS);
```

## 4. Race giữa kết quả thật và timeout

Timeout không có nghĩa đúng thời điểm hết hạn thì kết quả thật chắc chắn bị loại. Completion thật và timeout cạnh tranh để hoàn tất cùng một future. `CompletableFuture` chỉ cho phép một completion thắng; completion đến sau không ghi đè trạng thái đã hoàn tất.

```mermaid
sequenceDiagram
    participant C as Caller
    participant F as CompletableFuture
    participant R as Remote service
    participant T as Timeout trigger
    C->>F: Start operation and timeout
    par Competing completions
        R->>F: Complete with result
        T->>F: Complete with TimeoutException
    end
    Note over F: First successful completion wins
    F-->>C: Result or timeout
```

Ví dụ:

- Remote service hoàn tất trước timeout: future chứa kết quả remote.
- Timeout hoàn tất future trước: future chứa `TimeoutException`; kết quả remote đến muộn không thể thay thế trạng thái đó.
- Hai sự kiện xảy ra gần nhau: sự kiện nào thắng completion race sẽ quyết định kết quả quan sát được.

Không nên viết logic dựa vào giả định timeout luôn thắng nếu clock vừa chạm mốc. Nếu nghiệp vụ cần một deadline tuyệt đối, cần xác định deadline và kiểm tra thời gian tại boundary trước khi chấp nhận/commit kết quả, thay vì chỉ dựa vào thứ tự callback của timer.

### Timeout duration bắt đầu khi nào?

Thời gian đếm bắt đầu khi gọi `orTimeout` hoặc `completeOnTimeout`, không tự động bắt đầu từ lúc một request nghiệp vụ được tạo ở nơi khác. Nếu tạo future, thực hiện một số bước xử lý rồi mới gọi timeout, khoảng thời gian trước lúc gọi không được tính vào timeout đó.

Vì vậy, hãy đặt timeout tại thời điểm bắt đầu chờ dependency hoặc truyền một absolute deadline từ entry point để các stage sau tính phần ngân sách còn lại.

## 5. Timeout và cancellation là hai khái niệm khác nhau
Khi `orTimeout` thắng race, future chuyển sang exceptional completion. Điều đó **không đồng nghĩa tác vụ nền đã dừng**. Nếu supplier đang chạy, HTTP request đã gửi hoặc database query đang thực thi, computation đó có thể tiếp tục cho tới khi dependency tự hoàn tất hoặc API riêng của nó được hủy.

`CompletableFuture.cancel(true)` cũng chủ yếu thay đổi trạng thái completion của future bằng `CancellationException`; tham số `mayInterruptIfRunning` không bảo đảm interrupt computation nền vì `CompletableFuture` không nhất thiết sở hữu thread hoặc task thực thi. Cần dùng cancellation API của executor, HTTP client, database driver hoặc thư viện I/O để dừng công việc thật.

| Hành động | Điều gì thay đổi? | Có bảo đảm dừng I/O/tác vụ nền? |
| --- | --- | --- |
| `orTimeout` | Future hoàn tất exceptional với timeout | Không. |
| `completeOnTimeout` | Future hoàn tất bình thường bằng fallback | Không. |
| `cancel(true)` | Future hoàn tất exceptional với cancellation | Không bảo đảm; phụ thuộc task/executor/API. |
| Dependency-specific cancel/close | Yêu cầu hủy request hoặc giải phóng resource | Phụ thuộc hợp đồng của dependency. |

### Hệ quả của công việc tiếp tục chạy sau timeout

Nếu mỗi request timeout nhưng HTTP/database request nền vẫn tiếp tục, hệ thống có thể tạo ra nhiều request mồ côi. Caller đã nhận timeout nhưng dependency vẫn tiêu thụ connection, CPU, memory hoặc quota. Khi tải tăng, các request mồ côi này làm tình trạng quá tải nặng hơn.
Một thiết kế production cần phối hợp timeout với:

- Client-level request timeout nếu thư viện hỗ trợ.
- Cancellation propagation khi caller không còn quan tâm kết quả.
- Giới hạn concurrency/in-flight request và connection pool.
- Idempotency nếu operation có thể đã tạo side effect trước khi timeout.
- Metrics cho timeout, cancellation và request hoàn tất muộn.

### Ví dụ với HTTP client

`HttpRequest.Builder.timeout(Duration)` của Java HTTP Client là timeout ở cấp request. Đây là một lớp bảo vệ khác với timeout trên một future tổng hợp:

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofMillis(400))
        .GET()
        .build();

CompletableFuture<HttpResponse<String>> response =
        httpClient.sendAsync(request, HttpResponse.BodyHandlers.ofString());
```

Request-level timeout cho phép HTTP client áp dụng semantics timeout của chính exchange. Nếu thêm `orTimeout` lên `response`, đó là deadline bổ sung ở completion stage; không nên giả định nó tự gọi cancellation của HTTP exchange.

## 6. Timeout cho từng stage và deadline end-to-end

Một pipeline thường có nhiều bước bất đồng bộ. Cần phân biệt **stage timeout** (giới hạn một dependency) và **end-to-end deadline** (ngân sách tổng của request).

### Timeout riêng cho từng dependency

```java
CompletableFuture<Order> order = loadOrder(orderId)
        .orTimeout(300, TimeUnit.MILLISECONDS);

CompletableFuture<Inventory> inventory = order
        .thenCompose(value -> loadInventory(value.productId()))
        .orTimeout(250, TimeUnit.MILLISECONDS);

CompletableFuture<Quote> quote = inventory
        .thenCompose(value -> calculateQuote(value))
        .orTimeout(200, TimeUnit.MILLISECONDS);
```

Mỗi timeout bảo vệ một phần graph. Nhưng thời gian tổng có thể gần bằng tổng các timeout, cộng overhead và thời gian xử lý. Nếu SLA toàn request là 500 ms, cấu hình 300 + 250 + 200 ms không đáp ứng SLA đó.

### Deadline end-to-end

Có thể đặt timeout lên future cuối cùng sau khi xây dựng chain:

```java
CompletableFuture<Quote> result = loadOrder(orderId)
        .thenCompose(order -> loadInventory(order.productId()))
        .thenCompose(inventory -> calculateQuote(inventory));

result.orTimeout(500, TimeUnit.MILLISECONDS);
```

Timeout ở future cuối giới hạn thời gian caller chờ toàn chuỗi kể từ lúc gắn timeout. Các stage upstream vẫn có thể tiếp tục chạy nếu không có cancellation propagation.

### Truyền absolute deadline

Trong graph sâu hoặc có nhiều nhánh, nên truyền một deadline chung thay vì mỗi stage tự đặt lại một khoảng timeout đầy đủ. Dùng `System.nanoTime()` để đo elapsed time vì đây là clock monotonic, phù hợp tính thời lượng và không bị thay đổi bởi đồng bộ giờ hệ thống.

```java
static long remainingNanos(long deadlineNanos) {
    return deadlineNanos - System.nanoTime();
}

static <T> CompletableFuture<T> applyDeadline(
        CompletableFuture<T> source, long deadlineNanos) {
    long remaining = remainingNanos(deadlineNanos);
    if (remaining <= 0) {
        return CompletableFuture.failedFuture(
                new TimeoutException("request deadline exceeded"));
    }
    return source.copy().orTimeout(remaining, TimeUnit.NANOSECONDS);
}
```

Khi bắt đầu request, tạo `deadlineNanos = System.nanoTime() + budgetNanos`; mỗi stage gọi `applyDeadline` với cùng deadline đó. Helper trả về copy để timeout cục bộ không hoàn tất exceptional future nguồn dùng chung. Trong production code cần kiểm tra duration dương và tránh overflow khi tính deadline từ input không tin cậy.

Stage timeout và end-to-end timeout có thể cùng tồn tại. Stage timeout giúp xác định dependency nào chậm; end-to-end timeout bảo vệ SLA tổng. Nên gắn `stageName`/deadline metadata vào lỗi để log và metric không chỉ ghi một `TimeoutException` chung.

## 7. Xử lý timeout qua CompletionStage

Sau khi `orTimeout` hoàn tất future exceptional, lỗi lan qua dependent stage theo quy tắc completion của `CompletableFuture`. Có thể xử lý lỗi bằng `exceptionally`, `handle` hoặc quan sát bằng `whenComplete`.

### exceptionally

`exceptionally` nhận lỗi và trả về một giá trị thay thế cùng kiểu với kết quả future:

```java
CompletableFuture<Inventory> result = loadInventory(productId)
        .orTimeout(300, TimeUnit.MILLISECONDS)
        .exceptionally(error -> {
            Throwable cause = unwrap(error);
            if (cause instanceof TimeoutException) {
                return Inventory.unavailable("inventory timeout");
            }
            throw new CompletionException(cause);
        });
```

Ví dụ này chỉ fallback cho timeout; lỗi khác tiếp tục exceptional. Nếu mọi exception đều được đổi thành một inventory rỗng, lỗi authentication, schema hoặc bug lập trình có thể bị che giấu.

### handle

`handle` nhận cả value và error, rồi luôn tạo kết quả mới. Nó phù hợp khi muốn chuyển cả success và failure sang một kiểu result thống nhất:

```java
CompletableFuture<CallResult<Inventory>> result = loadInventory(productId)
        .orTimeout(300, TimeUnit.MILLISECONDS)
        .handle((value, error) -> {
            if (error == null) return CallResult.success(value);
            return CallResult.failure(unwrap(error));
        });
```

Sau `handle`, future trên hoàn tất bình thường nếu callback trả `CallResult`, kể cả khi dependency timeout. Consumer phải kiểm tra trạng thái của `CallResult` thay vì giả định mọi normal completion là business success.

### whenComplete

`whenComplete` thích hợp để ghi metric/log hoặc trace. Nó quan sát value/error mà không tự chuyển exceptional completion thành success. Nếu callback của `whenComplete` ném exception, dependent stage có thể thất bại theo exception đó.

```java
CompletableFuture<Inventory> observed = loadInventory(productId)
        .orTimeout(300, TimeUnit.MILLISECONDS)
        .whenComplete((value, error) -> {
            if (error != null) metrics.timeoutOrFailure("inventory", unwrap(error));
        });
```

### Unwrap CompletionException và ExecutionException

Lỗi từ `join()` thường được bọc trong `CompletionException`; lỗi từ `get()` thường nằm trong `ExecutionException`. Handler có thể nhận wrapper tùy đường đi của completion. Khi phân loại, nên unwrap cause lặp lại một cách có kiểm soát:

```java
static Throwable unwrap(Throwable error) {
    Throwable current = error;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
```

Không unwrap mọi loại exception tùy tiện; giữ nguyên cause chain để chẩn đoán và phân loại lỗi chính xác.

## 8. orTimeout khác Future.get(timeout, unit) như thế nào?

Hai cách đều có thể khiến caller nhận được thông tin timeout, nhưng chúng đặt timeout ở hai lớp khác nhau:

| Cách | Timeout tác động lên | Trạng thái future sau khi hết thời gian |
| --- | --- | --- |
| `future.orTimeout(t, unit)` | Completion state của `CompletableFuture` | Future được hoàn tất exceptional với `TimeoutException`. |
| `future.completeOnTimeout(v, t, unit)` | Completion state của `CompletableFuture` | Future được hoàn tất bình thường bằng `v`. |
| `future.get(t, unit)` | Lần gọi blocking `get` của thread hiện tại | `get` ném `TimeoutException`; future vẫn có thể tiếp tục pending và hoàn tất sau đó. |

Ví dụ:

```java
CompletableFuture<String> future = slowOperation();

try {
    String value = future.get(200, TimeUnit.MILLISECONDS);
} catch (TimeoutException timeout) {
    // Chỉ lần chờ get này hết hạn; future chưa bị hoàn tất bởi get().
}

// future vẫn có thể hoàn tất sau đó.
```

`get(timeout, unit)` là thao tác chờ đồng bộ và chặn thread gọi. `orTimeout` là timeout không chặn thread gọi để đợi kết quả; nó sắp xếp một completion timeout cho future. Nếu đang xây dựng dataflow bất đồng bộ, thường nên giữ chain bất đồng bộ và tránh chuyển sang `get()` ở giữa pipeline.

### get() và join()

- `get()` chặn thread và khai báo `InterruptedException`, `ExecutionException`.
- `join()` cũng chặn thread nhưng ném `CompletionException` khi completion exceptional.
- `get(timeout, unit)` có thêm `TimeoutException` riêng cho lần chờ.
- `orTimeout` làm future exceptional; khi đọc kết quả sau đó, `get`/`join` sẽ quan sát lỗi theo wrapper tương ứng.

Không gọi `get()` hoặc `join()` trên event-loop/worker thread mà pipeline cần để hoàn tất chính future đang chờ; điều đó có thể gây thread starvation hoặc deadlock.

## 9. Thiết kế fallback an toàn với completeOnTimeout

`completeOnTimeout` chỉ phù hợp khi có một giá trị thay thế hợp lệ theo hợp đồng nghiệp vụ. Fallback không nên là một object mặc định tùy tiện chỉ để future hoàn tất bình thường.

### Fallback cần thể hiện nguồn gốc

Thay vì trả một `Inventory` trông giống dữ liệu thật, có thể bọc kết quả cùng metadata:

```java
record InventoryView(
        Inventory value,
        boolean fallback,
        String source) {}

CompletableFuture<InventoryView> inventory = loadInventory(productId)
        .thenApply(value -> new InventoryView(value, false, "remote"))
        .completeOnTimeout(
                new InventoryView(Inventory.unknown(), true, "fallback"),
                250,
                TimeUnit.MILLISECONDS);
```

Downstream có thể phân biệt dữ liệu thật và fallback, áp dụng quy tắc riêng hoặc không dùng fallback cho quyết định quan trọng. Nếu cần ghi thời điểm fallback thực sự được chọn, hãy tạo timestamp trong handler/branch được kích hoạt khi timeout; đối số `value` truyền cho `completeOnTimeout` được tạo ngay khi gọi method, không phải lúc timer hết hạn.

### Các câu hỏi cần trả lời trước khi dùng fallback

- Giá trị fallback có ý nghĩa nghiệp vụ hay chỉ là giá trị kỹ thuật?
- Consumer có thể nhận biết fallback hay không?
- Fallback có được cache hoặc ghi vào database không?
- Dữ liệu stale tối đa bao lâu thì không còn chấp nhận được?
- Khi remote service hồi phục, có cần refresh/reconcile kết quả không?
- Fallback có làm mất tín hiệu cảnh báo dependency đang lỗi không?

### Fallback từ cache

Một pattern thường gặp là ưu tiên remote result nhưng dùng cache nếu quá hạn:

```java
CompletableFuture<Product> product = remoteProduct(productId)
        .completeOnTimeout(cache.get(productId), 200, TimeUnit.MILLISECONDS);
```

Đoạn ngắn này chỉ phù hợp nếu `cache.get` nhanh, không blocking và giá trị cache được phép dùng. Nếu cache lookup blocking hoặc có thể lỗi, hãy biểu diễn nó thành stage riêng và đặt deadline phù hợp. Cũng cần đánh dấu tuổi dữ liệu; cache value cũ có thể không an toàn cho inventory, price hoặc authorization.

Lưu ý `cache.get(productId)` được gọi ngay khi biểu thức `completeOnTimeout` được đánh giá; method không nhận `Supplier` để chỉ lấy fallback khi timer thực sự hết hạn. Nếu cần lazy fallback hoặc cache lookup bất đồng bộ, hãy xây dựng nhánh fallback riêng rồi kết hợp bằng `applyToEither`, `handle` hoặc một coordinator có semantics rõ ràng.

### Không dùng fallback để biến lỗi thành thành công giả

`completeOnTimeout` chỉ xử lý trường hợp timer thắng khi future còn pending. Nếu operation hoàn tất exceptional trước timeout, lỗi vẫn là lỗi. Nếu cần fallback cho cả timeout lẫn một số lỗi dependency, hãy xử lý tường minh bằng `exceptionally`/`handle` và chỉ fallback cho nhóm lỗi được cho phép.

## 10. Kiểm thử orTimeout và completeOnTimeout

Timeout test dễ flaky nếu khẳng định một operation phải kết thúc đúng một số millisecond tuyệt đối. Scheduler, CPU load và CI environment đều có thể làm callback chạy trễ. Hãy kiểm tra trạng thái/kết quả theo một khoảng rộng, không assert chính xác thời điểm timer được kích hoạt.

### Test orTimeout

```java
CompletableFuture<String> pending = new CompletableFuture<>();
CompletableFuture<String> timed = pending.copy()
        .orTimeout(50, TimeUnit.MILLISECONDS);

ExecutionException error = assertThrows(
        ExecutionException.class,
        () -> timed.get(2, TimeUnit.SECONDS));

assertInstanceOf(TimeoutException.class, unwrap(error));
```

Test này chờ tối đa 2 giây để nhận completion; timeout nghiệp vụ được đặt ở 50 ms. Khoảng chờ test dài hơn giúp test không nhầm scheduler chậm với lỗi test harness.

### Test completeOnTimeout

```java
CompletableFuture<String> pending = new CompletableFuture<>();
String value = pending.copy()
        .completeOnTimeout("cached-value", 50, TimeUnit.MILLISECONDS)
        .get(2, TimeUnit.SECONDS);

assertEquals("cached-value", value);
```

### Test completion thật thắng timeout

```java
CompletableFuture<String> pending = new CompletableFuture<>();
CompletableFuture<String> timed = pending.copy()
        .orTimeout(2, TimeUnit.SECONDS);

pending.complete("remote-value");

assertEquals("remote-value", timed.get(1, TimeUnit.SECONDS));
```

### Test timeout view không làm hỏng source

```java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<String> view = source.copy()
        .orTimeout(50, TimeUnit.MILLISECONDS);

assertThrows(ExecutionException.class, () -> view.get(2, TimeUnit.SECONDS));
assertFalse(source.isDone());

source.complete("late-but-valid-source-result");
assertEquals("late-but-valid-source-result", source.join());
```

Test trên xác nhận timeout của copy không tự hoàn tất source. Source vẫn có thể hoàn tất sau đó; điều này cũng nhắc rằng computation nguồn có thể còn chạy sau khi một consumer timeout.

### Nguyên tắc test

- Dùng `CompletableFuture` thủ công để kiểm soát completion thắng race.
- Dùng timeout test ngắn nhưng giới hạn thời gian chờ assertion đủ rộng.
- Không dùng `Thread.sleep` để giả định callback đã chạy đúng lúc.
- Kiểm tra cả success, timeout, fallback, exceptional completion và late completion.
- Kiểm tra timeout trên copy nếu production code cần bảo vệ future nguồn dùng chung.
- Với logic deadline phức tạp, trừu tượng hóa clock/timer để có thể điều khiển trong test.

## 11. Quan sát timeout trong vận hành

Timeout cần được đo riêng theo dependency và stage. Nếu chỉ đếm exception tổng, khó phân biệt service chậm, queue quá tải, deadline quá ngắn hay timer bị trễ.

| Metric | Ý nghĩa |
| --- | --- |
| `future_timeouts_total{stage}` | Số future timeout theo stage/dependency. |
| `future_fallbacks_total{stage}` | Số lần `completeOnTimeout` chọn fallback. |
| `dependency_latency_seconds{dependency}` | Latency thực tế của dependency. |
| `late_completions_total{stage}` | Kết quả nguồn hoàn tất sau khi consumer đã timeout. |
| `request_deadline_exceeded_total{route}` | Số request vượt deadline end-to-end. |
| `in_flight_requests{dependency}` | Số request đang chờ dependency. |
| `dependency_cancellations_total{dependency}` | Số request thực sự gửi cancellation tới dependency. |

Đừng gắn user ID, request ID hoặc product ID làm metric label vì cardinality tăng không giới hạn. Đưa correlation ID vào log/trace; metric chỉ dùng stage, dependency, route hoặc outcome có tập giá trị hữu hạn.

### Phân biệt timeout với latency cao

Timeout count cao có thể do deadline quá chặt, dependency chậm, connection pool cạn, executor starvation hoặc request bị xếp hàng trước khi tới dependency. Theo dõi latency distribution, queue wait, active connection, executor queue và late completion để xác định nguyên nhân.

### Fallback không được làm mất tín hiệu lỗi

Nếu `completeOnTimeout` được dùng cho cache hoặc dữ liệu stale, hãy có metric riêng cho fallback và cảnh báo khi tỷ lệ vượt ngưỡng. Future hoàn tất bình thường không có nghĩa dependency đang khỏe mạnh.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `completeOnTimeout` cho operation bắt buộc phải thành công | Fallback bị hiểu nhầm là kết quả nghiệp vụ thật | Dùng `orTimeout` hoặc kiểu result có trạng thái fallback rõ ràng. |
| Gọi `orTimeout` trên future dùng chung | Một consumer làm các consumer khác nhận timeout ngoài ý muốn | Tạo `copy()`/dependent future riêng trước khi đặt deadline. |
| Nghĩ timeout tự hủy HTTP/database call | Request mồ côi tiếp tục tiêu thụ resource | Dùng timeout/cancellation API của client và giới hạn in-flight work. |
| Đặt lại full timeout ở mọi stage | Tổng latency vượt SLA end-to-end | Truyền absolute deadline và tính remaining budget. |
| Dùng `get(timeout, unit)` giữa pipeline bất đồng bộ | Block worker và có thể gây starvation | Giữ chain bằng `thenApply`/`thenCompose` và đặt timeout lên future. |
| Bắt mọi exception rồi trả fallback | Bug, auth failure hoặc schema error bị che giấu | Chỉ fallback cho nhóm lỗi được cho phép; giữ cause. |
| Dùng null làm fallback | Downstream NPE hoặc không phân biệt thiếu dữ liệu | Dùng kiểu result rõ ràng, Optional hoặc sentinel có semantics. |
| Không đo late completion | Không thấy dependency tiếp tục chạy sau khi caller timeout | Đếm late completion và cancellation thực tế. |
| Test bằng sleep chính xác | Test flaky trên CI hoặc máy tải cao | Điều khiển future và dùng timeout assertion có khoảng rộng. |

## 13. Quy trình chọn timeout policy

1. **Xác định SLA:** caller cần kết quả trong bao lâu và timeout tính từ thời điểm nào?
2. **Xác định phạm vi:** timeout một dependency, một stage hay toàn request?
3. **Chọn semantics:** quá hạn là lỗi (`orTimeout`) hay có fallback hợp lệ (`completeOnTimeout`)?
4. **Kiểm tra ownership:** future có được nhiều consumer chia sẻ không; nếu có, đặt timeout trên view riêng.
5. **Kiểm tra cancellation:** dependency có API timeout/cancel riêng không; computation nền có thể tiếp tục không?
6. **Truyền deadline:** các stage dùng chung absolute deadline và tính remaining budget.
7. **Thiết kế error path:** phân loại timeout, cancellation, lỗi dependency và fallback; giữ cause/context.
8. **Bảo vệ tài nguyên:** giới hạn in-flight request, connection pool, executor queue và retry.
9. **Kiểm thử race:** completion thật thắng, timeout thắng, fallback và late completion.
10. **Quan sát production:** timeout rate, fallback rate, dependency latency, late completion và end-to-end deadline.

### Bảng quyết định

| Tình huống | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Bắt buộc lấy giá trị chính xác từ payment/authorization service | `orTimeout` | Không được biến thiếu response thành success giả. |
| Dữ liệu mô tả không bắt buộc, có default nghiệp vụ | `completeOnTimeout` | Có thể tiếp tục với fallback đã định nghĩa. |
| Một shared future có consumer deadline khác nhau | `copy()` rồi đặt timeout riêng | Mỗi consumer có completion view độc lập. |
| Caller cần block có giới hạn trong code đồng bộ | `get(timeout, unit)` | Chỉ giới hạn lần chờ của thread đó. |
| HTTP request có timeout native | Request-level timeout và deadline tổng nếu cần | Client có thể quản lý timeout của exchange. |
| Nhiều stage phải tuân SLA tổng | Absolute deadline + timeout future cuối | Không cộng lại ngân sách đầy đủ ở từng stage. |

## 14. Bài tập tự kiểm tra

**Câu 1.** `orTimeout(500, MILLISECONDS)` làm gì khi future chưa hoàn tất sau 500 ms?

**Đáp án:** Hoàn tất exceptional future bằng `TimeoutException`; dependent stage quan sát error path nếu chưa có handler xử lý.

**Câu 2.** `completeOnTimeout(defaultValue, 500, MILLISECONDS)` khác gì?

**Đáp án:** Hoàn tất bình thường bằng `defaultValue`. Downstream không tự biết đó là fallback nếu giá trị không mang metadata nguồn gốc.

**Câu 3.** Hai method timeout trả về future mới hay chính future được gọi?

**Đáp án:** Trả về chính instance được gọi. Chúng thay đổi completion state của future đó.

**Câu 4.** Vì sao không nên đặt timeout trên một future dùng chung cho nhiều consumer có deadline khác nhau?

**Đáp án:** Timeout làm thay đổi future dùng chung; consumer có deadline ngắn có thể làm mọi consumer khác nhận cùng exceptional completion. Dùng `copy()` hoặc dependent stage riêng.

**Câu 5.** `orTimeout` có tự dừng HTTP request hoặc task đang chạy không?

**Đáp án:** Không. Nó hoàn tất future; muốn dừng công việc thật cần timeout/cancellation API của dependency hoặc executor.

**Câu 6.** `get(200, MILLISECONDS)` timeout có làm future hoàn tất exceptional không?

**Đáp án:** Không. Nó chỉ ném `TimeoutException` cho lần gọi `get`; future vẫn có thể hoàn tất sau đó.

**Câu 7.** Một pipeline có ba dependency nối tiếp, mỗi dependency được timeout 1 giây. Có thể cam kết end-to-end dưới 1 giây không?

**Đáp án:** Không. Các timeout riêng có thể cộng dồn. Cần deadline tổng và truyền remaining budget qua từng stage.

**Câu 8.** Khi dùng `completeOnTimeout` cho cache fallback, cần quan sát điều gì?

**Đáp án:** Fallback rate, tuổi dữ liệu, nguồn gốc fallback, late completion và tình trạng dependency; normal completion không chứng minh remote service khỏe.

**Câu 9.** Vì sao cần kiểm thử trường hợp source hoàn tất sau khi timeout view đã hoàn tất?

**Đáp án:** Để xác nhận timeout view không ghi đè source/shared future ngoài ý muốn và nhận diện computation nền có thể tiếp tục sau timeout.

## Ghi nhớ

- **`orTimeout`** hoàn tất future exceptional với `TimeoutException` khi quá hạn.
- **`completeOnTimeout`** hoàn tất future bình thường bằng fallback khi quá hạn.
- Cả hai method trả về và thay đổi **chính future được gọi**; dùng `copy()`/dependent future nếu cần deadline riêng cho consumer.
- Completion thật và timer cạnh tranh; completion thành công đầu tiên quyết định trạng thái cuối.
- Timeout của future không tự dừng task, HTTP request hoặc database query đang chạy.
- `get(timeout, unit)` chỉ giới hạn lần chờ blocking; nó không hoàn tất future khi timeout.
- Stage timeout và end-to-end deadline giải quyết hai phạm vi khác nhau; truyền absolute deadline để tránh cộng dồn ngân sách.
- Fallback phải có ý nghĩa nghiệp vụ và nên mang metadata để downstream phân biệt với dữ liệu thật.
- Kiểm thử cả timeout, fallback, completion thắng race, late completion và future dùng chung; theo dõi timeout/fallback bằng metric riêng.

Khi đặt timeout cho một dataflow, hãy trả lời rõ **future nào bị hoàn tất, caller nhận lỗi hay fallback, deadline bắt đầu ở đâu và computation nền được xử lý thế nào sau khi caller hết chờ**. Bốn quyết định này giúp timeout bảo vệ SLA mà không che giấu lỗi hoặc tạo thêm công việc mồ côi.
