# Biến đổi kết quả bằng thenApply

## 1. thenApply giải quyết việc gì?

Trong một chương trình bất đồng bộ, một tác vụ có thể trả về kết quả sau một khoảng thời gian. Khi kết quả đã sẵn sàng, chương trình thường cần biến đổi nó: kiểm tra dữ liệu, chuẩn hóa field, tính toán giá trị dẫn xuất, tạo DTO hoặc định dạng nội dung để chuyển sang bước tiếp theo.

CompletableFuture cung cấp phương thức **thenApply** để mô tả bước biến đổi phụ thuộc vào kết quả của một stage trước đó. Thay vì chờ kết quả rồi gọi hàm một cách tuần tự, ta đăng ký một continuation. Khi stage trước hoàn tất bình thường, continuation nhận giá trị đó, tạo giá trị mới và hoàn tất future kế tiếp.

Ví dụ ngắn:

```java
CompletableFuture<String> nameFuture =
    CompletableFuture.supplyAsync(() -> "  dataflow  ");

CompletableFuture<Integer> lengthFuture =
    nameFuture
        .thenApply(String::trim)
        .thenApply(String::length);

System.out.println(lengthFuture.join());
```

Pipeline có thể đọc như một chuỗi phụ thuộc:

1. Tác vụ đầu tiên tạo chuỗi.
2. thenApply thứ nhất loại khoảng trắng ở hai đầu.
3. thenApply thứ hai tính độ dài.
4. join lấy kết quả cuối tại điểm chương trình cần chờ.

Mỗi thenApply biến đổi kiểu dữ liệu từ một kiểu đầu vào sang một kiểu đầu ra. Nó không yêu cầu gọi get hoặc join ở giữa các bước.

Bài này thuộc chương **CompletableFuture** của module **DATAFLOW_PROGRAMMING**. Ta sẽ tìm hiểu chữ ký và semantics của thenApply, cách nối các stage thành dependency graph, cách chọn giữa thenApply và thenApplyAsync, xử lý lỗi, kết hợp kết quả và tránh các lỗi thường gặp trong pipeline bất đồng bộ.

Sau bài học, bạn có thể:

1. Giải thích thenApply nhận kết quả của stage trước và tạo một stage mới.
2. Đọc kiểu generic T thành U trong chữ ký của thenApply.
3. Nối nhiều phép biến đổi mà không block giữa các stage.
4. Phân biệt thenApply, thenApplyAsync và thenCompose.
5. Hiểu thread nào có thể thực thi continuation của thenApply.
6. Kết hợp các nhánh độc lập bằng thenCombine.
7. Xử lý exception trong chuỗi CompletionStage.
8. Thiết kế phép biến đổi ngắn, xác định và an toàn khi chạy đồng thời.
9. Nhận biết giới hạn của CompletableFuture về backpressure, retry và recovery bền vững.

## 2. CompletableFuture là một kết quả sẽ hoàn tất trong tương lai

CompletableFuture<T> biểu diễn một kết quả kiểu T có thể chưa sẵn sàng tại thời điểm hiện tại. Nó có thể hoàn tất bình thường với một giá trị, hoàn tất bất thường với exception hoặc bị hủy.

Một số cách tạo future thường gặp:

| Cách tạo | Ý nghĩa |
|---|---|
| completedFuture(value) | Tạo future đã hoàn tất với giá trị |
| supplyAsync(supplier) | Chạy tác vụ trả về giá trị bất đồng bộ |
| runAsync(runnable) | Chạy tác vụ không trả về giá trị |
| new CompletableFuture() | Tạo future để một thành phần khác hoàn tất thủ công |
| failedFuture(error) | Tạo future đã hoàn tất bất thường |

Ví dụ:

```java
CompletableFuture<Integer> ready =
    CompletableFuture.completedFuture(42);

CompletableFuture<String> pending =
    CompletableFuture.supplyAsync(() -> loadName());
```

Future thứ nhất đã có kết quả. Future thứ hai phụ thuộc vào lúc supplier hoàn thành. Cả hai đều có thể được nối với thenApply.

### 2.1. CompletableFuture và CompletionStage

CompletableFuture triển khai CompletionStage. CompletionStage mô tả các phép nối tiếp, kết hợp và xử lý khi một stage hoàn tất. Nhiều phương thức của CompletableFuture trả về một CompletableFuture mới đại diện cho stage phụ thuộc.

Điểm cần nhớ: future là abstraction về một kết quả hoàn tất một lần. Nó không phải Collection chứa nhiều kết quả và cũng không phải stream event vô hạn.

## 3. Chữ ký của thenApply

Chữ ký tổng quát của phương thức là:

```java
<U> CompletableFuture<U> thenApply(
    Function<? super T, ? extends U> fn
)
```

Trong đó:

- T là kiểu kết quả của future hiện tại.
- U là kiểu kết quả do function tạo ra.
- fn là hàm nhận một giá trị T và trả về một giá trị U.
- Phương thức trả về CompletableFuture<U>, đại diện cho bước biến đổi mới.

Ví dụ:

```java
CompletableFuture<Integer> quantity =
    CompletableFuture.completedFuture(5);

CompletableFuture<BigDecimal> subtotal =
    quantity.thenApply(count ->
        new BigDecimal("12.50").multiply(BigDecimal.valueOf(count))
    );
```

Kiểu dữ liệu thay đổi từ Integer sang BigDecimal. Future kết quả chỉ hoàn tất bình thường sau khi future quantity đã hoàn tất và hàm biến đổi trả về thành công.

### 3.1. thenApply là phép biến đổi một giá trị

Có thể hình dung:

\[
T \xrightarrow{f(T)} U
\]

Với future:

\[
CompletableFuture<T>
\xrightarrow{thenApply(f)}
CompletableFuture<U>
\]

Đây là cách biểu diễn một phép map trên kết quả bất đồng bộ. Hàm f chỉ nhận giá trị T; nó không nhận chính CompletableFuture<T>.

### 3.2. Giá trị null

Nếu function trả về null, future mới vẫn có thể hoàn tất bình thường với kết quả null. Tuy vậy, null làm các stage sau khó reasoning hơn. Nên dùng một kiểu kết quả rõ ràng, Optional hoặc một kiểu domain biểu diễn trường hợp thiếu dữ liệu.

## 4. thenApply không block để lấy kết quả

thenApply đăng ký một phép biến đổi phụ thuộc vào stage trước. Lời gọi này không tương đương với get hoặc join.

```java
CompletableFuture<Order> orderFuture = fetchOrderAsync(1001);

CompletableFuture<String> summaryFuture =
    orderFuture.thenApply(order ->
        order.id() + " / " + order.accountId()
    );

// Có thể tiếp tục cấu hình các stage khác ở đây.
```

Nếu orderFuture chưa hoàn tất, summaryFuture sẽ chờ dependency theo cơ chế completion, không block thread gọi thenApply để chờ order.

### 4.1. Tránh get hoặc join ở giữa pipeline

Cách dễ làm mất lợi ích bất đồng bộ:

```java
Order order = fetchOrderAsync(1001).join();
String summary = format(order);
Receipt receipt = saveSummary(summary).join();
```

Cách biểu diễn dependency bằng stage:

```java
CompletableFuture<Receipt> receiptFuture =
    fetchOrderAsync(1001)
        .thenApply(YourService::format)
        .thenCompose(YourService::saveSummary);
```

Trong ví dụ thứ hai, các bước được nối bằng dependency. Chỉ chờ ở ranh giới mà caller thực sự cần giá trị, chẳng hạn tại tầng giao diện hoặc trong main của một chương trình demo.

### 4.2. join vẫn có thể hợp lý ở boundary

join hữu ích khi một tầng đồng bộ cần kết quả hoặc khi test/demo cần chờ pipeline hoàn tất. Điều cần tránh là gọi join bên trong mỗi lambda để chờ một future khác; cách đó biến dependency bất đồng bộ thành blocking và dễ gây cạn worker.

## 5. Đăng ký continuation và thời điểm function chạy

Khi gọi thenApply, function được đăng ký làm continuation của future hiện tại. Nó không nhất thiết chạy ngay tại dòng lệnh đó. Đây không phải lazy evaluation giống Java Stream: nếu source được tạo bằng supplyAsync, supplier đã được lên lịch khi supplyAsync được gọi; thenApply chỉ gắn bước phụ thuộc vào kết quả của source.

- Nếu future trước chưa hoàn tất, function sẽ được kích hoạt khi future đó hoàn tất bình thường.
- Nếu future đã hoàn tất, function có thể được thực thi ngay trong lúc đăng ký continuation.
- Với phương thức không có hậu tố Async, function có thể chạy trên thread hoàn tất future trước hoặc thread khác gọi phương thức completion liên quan.
- Vì vậy, không nên dựa vào tên thread hoặc giả định thenApply luôn chạy trên một executor riêng.

Ví dụ quan sát:

```java
CompletableFuture<Integer> source =
    CompletableFuture.supplyAsync(() -> {
        System.out.println("source: " + Thread.currentThread().getName());
        return 10;
    });

CompletableFuture<Integer> mapped = source.thenApply(value -> {
    System.out.println("thenApply: " + Thread.currentThread().getName());
    return value * 2;
});

System.out.println(mapped.join());
```

Tên thread có thể khác nhau giữa các lần chạy hoặc môi trường. Hãy dùng ví dụ để quan sát, không dùng output thread name làm contract của ứng dụng.

## 6. Nối nhiều phép biến đổi bằng thenApply

Các phép biến đổi đồng bộ có thể được nối thành chuỗi. Kiểu kết quả của stage này trở thành kiểu đầu vào của stage tiếp theo.

```java
CompletableFuture<String> displayName =
    fetchUserAsync(42)
        .thenApply(User::fullName)
        .thenApply(String::trim)
        .thenApply(String::toUpperCase);
```

Luồng kiểu dữ liệu:

```text
CompletableFuture<User>
    -> CompletableFuture<String>  // fullName
    -> CompletableFuture<String>  // trim
    -> CompletableFuture<String>  // uppercase
```

### 6.1. Một stage nên có một ý nghĩa rõ

Có thể nối nhiều thenApply, nhưng mỗi lambda nên thể hiện một phép biến đổi có tên hoặc dễ hiểu. Nếu một lambda chứa nhiều nhánh nghiệp vụ, truy cập nhiều service hoặc sửa nhiều trạng thái, hãy tách thành hàm riêng để dễ test và quan sát.

### 6.2. Tái sử dụng hàm biến đổi

Một Function thuần có thể dùng lại:

```java
Function<Order, OrderSummary> toSummary = order ->
    new OrderSummary(order.id(), order.accountId(), order.total());

CompletableFuture<OrderSummary> first =
    firstOrderFuture.thenApply(toSummary);

CompletableFuture<OrderSummary> second =
    secondOrderFuture.thenApply(toSummary);
```

Hàm biến đổi nên tránh phụ thuộc vào mutable state dùng chung. Khi cùng function được gọi từ nhiều completion thread, shared mutable state có thể tạo race condition.

## 7. thenApply, thenApplyAsync và lựa chọn executor

Hai dạng phổ biến:

```java
future.thenApply(value -> transform(value));

future.thenApplyAsync(value -> transform(value));

future.thenApplyAsync(value -> transform(value), executor);
```

| Phương thức | Cách thực thi |
|---|---|
| thenApply | Continuation không yêu cầu chuyển sang executor async riêng |
| thenApplyAsync | Lên lịch continuation bằng default async facility |
| thenApplyAsync(fn, executor) | Lên lịch continuation trên executor chỉ định |

Các phương thức Async không có executor tường minh thường dùng default asynchronous execution facility của CompletableFuture, thông thường là ForkJoinPool.commonPool(). Cấu hình runtime có thể ảnh hưởng chi tiết này.

### 7.1. Khi nào dùng thenApply?

Dùng thenApply cho phép biến đổi ngắn, ít CPU, không block và có thể chạy an toàn trên thread hoàn tất stage trước. Ví dụ:
- Kiểm tra field.
- Chuẩn hóa chuỗi.
- Tính giá trị dẫn xuất.
- Chuyển domain object sang DTO.
- Tạo summary nhỏ.

### 7.2. Khi nào dùng thenApplyAsync?

Dùng thenApplyAsync khi muốn continuation được lập lịch bất đồng bộ hoặc tách nó khỏi thread hoàn tất stage trước. Nếu phép biến đổi tốn CPU, có thể chỉ định executor phù hợp.

```java
ExecutorService cpuExecutor = Executors.newFixedThreadPool(4);

try {
    CompletableFuture<Report> reportFuture =
        fetchOrdersAsync()
            .thenApplyAsync(
                OrderAnalytics::buildReport,
                cpuExecutor
            );

    Report report = reportFuture.join();
    System.out.println(report);
} finally {
    cpuExecutor.shutdown();
}
```

Ví dụ gọi join ở boundary trước khi shutdown executor. Trong ứng dụng server, executor thường có lifecycle do dependency injection hoặc application container quản lý; không tạo rồi shutdown một pool cho từng request.

### 7.3. Đừng chuyển mọi thenApply thành thenApplyAsync

Mỗi lần chuyển executor có thể tạo scheduling overhead và queue. Một chuỗi phép biến đổi nhỏ thường không cần đổi thread ở mọi bước. Chỉ tạo boundary khi có lý do về CPU, blocking, isolation hoặc scheduling.

## 8. thenApply và thenCompose khác nhau

Đây là khác biệt rất quan trọng khi xây dựng dependency graph.

- thenApply nhận T và trả U.
- thenCompose nhận T và trả một CompletionStage<U>, sau đó làm phẳng kết quả thành CompletionStage<U>.

### 8.1. Dùng thenApply khi hàm trả về giá trị trực tiếp

```java
CompletableFuture<Order> orderFuture = fetchOrderAsync(1001);

CompletableFuture<String> idFuture =
    orderFuture.thenApply(order -> Long.toString(order.id()));
```

Kết quả là một future chứa String.

### 8.2. Dùng thenCompose khi hàm trả về future khác

```java
CompletableFuture<OrderView> viewFuture =
    fetchOrderAsync(1001)
        .thenCompose(order ->
            fetchCustomerAsync(order.accountId())
                .thenApply(customer ->
                    new OrderView(order.id(), customer.name())
                )
        );
```

fetchCustomerAsync trả về một future. thenCompose nối future đó vào chuỗi thay vì giữ nó như một giá trị lồng nhau.

### 8.3. Điều gì xảy ra nếu dùng thenApply?

```java
CompletableFuture<CompletableFuture<Customer>> nested =
    fetchOrderAsync(1001)
        .thenApply(order ->
            fetchCustomerAsync(order.accountId())
        );
```

Kiểu kết quả là future lồng nhau. Caller phải xử lý hai tầng completion. Nếu mục tiêu là chờ tác vụ async bên trong và tiếp tục với Customer, thenCompose diễn đạt đúng dependency hơn.

### 8.4. Quy tắc chọn nhanh

| Hàm biến đổi | Chọn |
|---|---|
| T -> U | thenApply |
| T -> CompletionStage<U> | thenCompose |
| T -> U nhưng muốn đổi executor | thenApplyAsync |
| T -> CompletionStage<U> và muốn đổi executor | thenComposeAsync |

## 9. Biểu diễn dependency graph

Một chuỗi thenApply biểu diễn các stage phụ thuộc tuần tự. Nhiều future có thể tạo thành các nhánh độc lập rồi được kết hợp.

```mermaid
flowchart TD
    A["fetchOrder()"] --> B["thenApply: validate"]
    B --> C["thenApply: normalize"]
    C --> D["thenApply: calculate"]
    D --> E["thenApply: toReceipt"]
    E --> F["CompletableFuture<Receipt>"]
```

Mỗi stage chỉ chạy sau khi dependency của nó hoàn tất bình thường. Chuỗi này mô tả thứ tự dữ liệu cần có, không bắt buộc mọi stage dùng một thread.

### 9.1. Hai nhánh độc lập

Giả sử cần tải thông tin order và thông tin khuyến mãi độc lập:

```java
CompletableFuture<Order> orderFuture = fetchOrderAsync(id);
CompletableFuture<Promotion> promotionFuture = fetchPromotionAsync(id);

CompletableFuture<Checkout> checkoutFuture =
    orderFuture.thenCombine(
        promotionFuture,
        Checkout::new
    );
```

Hai source future có thể tiến hành đồng thời. thenCombine đợi cả hai hoàn tất bình thường rồi gọi hàm kết hợp.

### 9.2. thenApply sau điểm hội tụ

Sau khi combine, ta có thể tiếp tục biến đổi kết quả:

```java
CompletableFuture<Receipt> receiptFuture =
    checkoutFuture
        .thenApply(Checkout::calculateTotal)
        .thenApply(Receipt::from);
```

Đồ thị phụ thuộc giúp xác định bước nào có thể chạy độc lập và bước nào cần kết quả của bước trước.

## 10. Thiết kế function truyền vào thenApply

Function nên tập trung vào việc biến đổi dữ liệu đầu vào thành kết quả đầu ra.

Một function tốt thường:
- Có đầu vào và đầu ra rõ ràng.
- Không chờ network hoặc database.
- Không sửa mutable state dùng chung.
- Có kết quả xác định với cùng input và cấu hình.
- Kiểm tra invariant và báo lỗi rõ.
- Không phụ thuộc thứ tự thực thi giữa các thread.

### 10.1. Biến đổi thuần

```java
CompletableFuture<BigDecimal> totalFuture =
    orderFuture.thenApply(order ->
        order.lines().stream()
            .map(line -> line.unitPrice()
                .multiply(BigDecimal.valueOf(line.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add)
    );
```

Phép tính chỉ dựa trên order nhận được và trả về tổng tiền. Không cần thay đổi trạng thái bên ngoài.

### 10.2. Tách validation và transformation

```java
static Order validate(Order order) {
    if (order.total().signum() < 0) {
        throw new IllegalArgumentException("Order total cannot be negative");
    }
    return order;
}

static OrderSummary summarize(Order order) {
    return new OrderSummary(order.id(), order.accountId(), order.total());
}

CompletableFuture<OrderSummary> summaryFuture =
    orderFuture
        .thenApply(MyService::validate)
        .thenApply(MyService::summarize);
```

Validation ném exception nếu dữ liệu không hợp lệ. Stage sau sẽ không chạy nếu validation thất bại.

### 10.3. Tránh blocking trong thenApply

Không nên gọi HTTP client đồng bộ, đọc file chậm hoặc chờ lock lâu trong thenApply. Continuation có thể chạy trên thread hoàn tất stage trước; nếu block thread đó, các công việc khác phụ thuộc cùng executor có thể bị trì hoãn.

Hãy dùng API bất đồng bộ và thenCompose để nối future trả về; hoặc dùng thenApplyAsync với executor chuyên dụng nếu một phép tính đồng bộ thực sự tốn thời gian.

## 11. Xử lý exception trong chuỗi thenApply

Nếu future trước hoàn tất bất thường, function của thenApply sẽ không được gọi. Future mới cũng hoàn tất bất thường theo dependency đó.

Nếu function của thenApply ném exception, future mới hoàn tất bất thường. Khi caller gọi join, exception thường được quan sát qua CompletionException; nguyên nhân gốc có thể lấy từ getCause().

```java
CompletableFuture<Integer> result =
    CompletableFuture.completedFuture("not-a-number")
        .thenApply(Integer::parseInt)
        .thenApply(value -> value * 2);

try {
    System.out.println(result.join());
} catch (CompletionException error) {
    System.err.println("Pipeline failed: " + error.getCause());
}
```

### 11.1. exceptionally

exceptionally chuyển lỗi thành một giá trị thay thế:

```java
CompletableFuture<String> safeName =
    fetchNameAsync()
        .thenApply(String::trim)
        .exceptionally(error -> "UNKNOWN");
```

Sau exceptionally, future có thể hoàn tất bình thường với fallback nếu handler trả về giá trị.

Không nên dùng fallback để che lỗi không thể khôi phục như lỗi dữ liệu hoặc vi phạm invariant. Phải phân loại lỗi có thể retry, lỗi nghiệp vụ và lỗi hệ thống.

### 11.2. handle

handle nhận cả kết quả và exception, rồi tạo giá trị mới:

```java
CompletableFuture<String> outcome =
    fetchNameAsync()
        .thenApply(String::trim)
        .handle((name, error) -> {
            if (error != null) {
                return "Unavailable";
            }
            return name;
        });
```

### 11.3. whenComplete

whenComplete quan sát kết quả hoặc lỗi để logging/metrics. Nó không được dùng như phép biến đổi chính. Nếu callback quan sát ném exception, stage phụ thuộc có thể hoàn tất bất thường; vì vậy callback nên ngắn và an toàn.

```java
CompletableFuture<Order> observed =
    fetchOrderAsync(1001)
        .whenComplete((order, error) -> {
            if (error != null) {
                logFailure(error);
            } else {
                recordSuccess(order.id());
            }
        });
```

### 11.4. Chọn handler phù hợp

| Operation | Vai trò |
|---|---|
| thenApply | Biến đổi khi thành công |
| exceptionally | Khôi phục từ lỗi bằng giá trị thay thế |
| handle | Biến đổi cả success và failure |
| whenComplete | Quan sát kết quả/lỗi, giữ kết quả gốc nếu callback không lỗi |

## 12. Kết hợp thenApply với timeout và cancellation

Một future có thể không hoàn tất đúng thời hạn do service chậm hoặc dependency bị treo.

Java 9 trở lên cung cấp:
- orTimeout: hoàn tất future bất thường bằng TimeoutException nếu quá thời hạn.
- completeOnTimeout: hoàn tất future bằng giá trị thay thế nếu quá thời hạn.

```java
CompletableFuture<String> name =
    fetchNameAsync()
        .orTimeout(2, TimeUnit.SECONDS)
        .thenApply(String::trim);
```

Nếu timeout xảy ra, thenApply không chạy vì stage trước không hoàn tất bình thường.

### 12.1. Cancellation

Có thể gọi cancel trên CompletableFuture, nhưng cancellation của CompletableFuture không tự đảm bảo underlying I/O hoặc tác vụ bên ngoài bị dừng. Nếu cần hủy HTTP request hoặc truy vấn database thực sự, phải tích hợp với cancellation API của client/executor tương ứng.

### 12.2. Timeout ở đúng boundary

Đặt timeout cho từng dependency hoặc cho toàn bộ workflow tùy mục tiêu. Timeout quá ngắn gây retry không cần thiết; timeout quá dài giữ tài nguyên và kéo dài tail latency.

## 13. thenApply trong một pipeline nghiệp vụ

Xét quy trình xử lý đơn hàng:

1. Tải order từ repository.
2. Kiểm tra order.
3. Chuẩn hóa amount và currency.
4. Tính phí.
5. Tạo summary.
6. Chuyển summary cho bước ghi hoặc gửi thông báo.

Các bước 2 đến 5 là phép biến đổi đồng bộ trên dữ liệu đã có, nên có thể biểu diễn bằng thenApply. Nếu bước tải customer hoặc ghi database trả về future, dùng thenCompose hoặc kết hợp nhánh tương ứng.

```mermaid
flowchart TD
    A["fetchOrderAsync"] --> B["thenApply: validate"]
    B --> C["thenApply: normalize"]
    C --> D["thenApply: calculateFee"]
    D --> E["thenApply: buildSummary"]
    E --> F["thenCompose: saveAsync"]
    F --> G["CompletableFuture<Receipt>"]
```

Sơ đồ phân biệt phép biến đổi cục bộ với thao tác bất đồng bộ trả về một future khác.

## 14. Ví dụ Java 17: Order pipeline với thenApply

Ví dụ hoàn chỉnh sau mô phỏng tải đơn hàng bất đồng bộ, sau đó kiểm tra và biến đổi kết quả thành receipt.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public class ThenApplyOrderDemo {
    record Order(
        long id,
        String accountId,
        BigDecimal subtotal,
        String currency
    ) {}

    record Receipt(
        long orderId,
        String accountId,
        BigDecimal total,
        String currency,
        String status
    ) {}

    static CompletableFuture<Order> fetchOrderAsync(long id) {
        return CompletableFuture.supplyAsync(() ->
            new Order(
                id,
                "ACC-42",
                new BigDecimal("125.50"),
                "USD"
            )
        );
    }

    static Order validate(Order order) {
        if (order.subtotal().signum() < 0) {
            throw new IllegalArgumentException("Subtotal cannot be negative");
        }
        if (order.accountId() == null || order.accountId().isBlank()) {
            throw new IllegalArgumentException("Account is required");
        }
        return order;
    }

    static Order normalize(Order order) {
        BigDecimal normalized = order.subtotal()
            .setScale(2, RoundingMode.HALF_UP);

        return new Order(
            order.id(),
            order.accountId().trim(),
            normalized,
            order.currency().toUpperCase(Locale.ROOT)
        );
    }

    static Receipt createReceipt(Order order) {
        BigDecimal fee = order.subtotal()
            .multiply(new BigDecimal("0.02"))
            .setScale(2, RoundingMode.HALF_UP);

        BigDecimal total = order.subtotal().add(fee);

        return new Receipt(
            order.id(),
            order.accountId(),
            total,
            order.currency(),
            "READY"
        );
    }

    public static void main(String[] args) {
        CompletableFuture<Receipt> receiptFuture =
            fetchOrderAsync(1001)
                .thenApply(ThenApplyOrderDemo::validate)
                .thenApply(ThenApplyOrderDemo::normalize)
                .thenApply(ThenApplyOrderDemo::createReceipt);

        try {
            Receipt receipt = receiptFuture.join();
            System.out.println(receipt);
        } catch (CompletionException error) {
            System.err.println("Could not create receipt: " + error.getCause());
        }
    }
}
```

Lưu thành **ThenApplyOrderDemo.java**, biên dịch bằng **javac ThenApplyOrderDemo.java** và chạy **java ThenApplyOrderDemo** với JDK 17 trở lên.

### 14.1. Đọc luồng dữ liệu

- fetchOrderAsync tạo CompletableFuture<Order>.
- validate nhận Order và trả Order đã qua kiểm tra.
- normalize nhận Order và trả Order có account/currency đã chuẩn hóa.
- createReceipt nhận Order và trả Receipt.
- Mỗi thenApply tạo CompletableFuture cho kiểu đầu ra của function.
- join chỉ được gọi ở main để chờ kết quả cuối của ví dụ.

### 14.2. Vì sao các function trả object mới?

Order là record bất biến. normalize tạo Order mới thay vì sửa object dùng chung. Cách này giảm rủi ro khi cùng một kết quả được nhiều nhánh đọc hoặc khi continuation chạy trên thread khác.

## 15. Kết hợp hai nguồn dữ liệu rồi biến đổi

Một pipeline thường cần dữ liệu từ nhiều dependency. Nếu hai tác vụ độc lập, khởi chạy chúng riêng rồi kết hợp bằng thenCombine.

```java
CompletableFuture<Order> orderFuture = fetchOrderAsync(1001);
CompletableFuture<Customer> customerFuture = fetchCustomerAsync("ACC-42");

CompletableFuture<OrderView> viewFuture =
    orderFuture.thenCombine(
        customerFuture,
        (order, customer) ->
            new OrderView(
                order.id(),
                customer.displayName(),
                order.subtotal()
            )
    )
    .thenApply(OrderView::withFormattedTotal);
```

thenCombine chờ hai future hoàn tất bình thường và gọi hàm kết hợp. thenApply tiếp tục biến đổi OrderView sau điểm hội tụ.

Nếu một dependency lỗi, stage kết hợp sẽ hoàn tất bất thường. Nếu hai nguồn không độc lập và nguồn thứ hai cần dữ liệu từ nguồn thứ nhất, dùng thenCompose thay vì khởi chạy cả hai song song.

## 16. Kiểm thử function và kiểm thử dependency

Tách function biến đổi khỏi thao tác I/O giúp kiểm thử dễ dàng.

### 16.1. Unit test function

Kiểm thử validate, normalize và createReceipt bằng input cụ thể. Đây là function đồng bộ nên không cần tạo CompletableFuture để kiểm thử logic thuần.

### 16.2. Test pipeline thành công

Tạo future đã hoàn tất bằng completedFuture hoặc dùng executor test có kiểm soát. Xác minh:
- Kết quả cuối đúng kiểu và giá trị.
- Stage sau nhận output của stage trước.
- Không có join/get giữa các bước.
- Không có side effect không mong muốn.

### 16.3. Test pipeline lỗi

Tạo future thất bại bằng failedFuture hoặc cho function ném exception. Xác minh:
- thenApply tiếp theo không được gọi sau failure.
- Exception đến đúng handler.
- Fallback chỉ áp dụng cho lỗi đã phân loại.
- Caller quan sát được lỗi cuối cùng.

### 16.4. Test thứ tự và concurrency

Không kiểm thử bằng cách giả định thenApply luôn chạy trên một thread cụ thể. Nếu logic cần executor cụ thể, truyền executor tường minh và kiểm thử contract đó.

## 17. Các lỗi thường gặp khi dùng thenApply

**Gọi join trong từng stage.** Điều này block thread và phá vỡ lợi ích nối dependency bất đồng bộ.

**Dùng thenApply cho function trả về future.** Kết quả thành CompletableFuture lồng nhau; dùng thenCompose nếu muốn flatten.

**Cho rằng thenApply luôn chạy trên thread riêng.** Non-async continuation có thể chạy trên thread hoàn tất stage trước hoặc thread đăng ký khi source đã hoàn tất.

**Cho rằng thenApplyAsync luôn dùng thread pool riêng.** Overload không có executor dùng default async facility; truyền executor nếu cần kiểm soát.

**Đặt blocking I/O trong thenApply.** Có thể giữ thread completion và làm chậm các công việc khác.

**Tạo quá nhiều thenApplyAsync.** Mỗi boundary scheduling có overhead và có thể làm queue executor tăng.

**Dùng mutable state chung trong lambda.** Nhiều continuation có thể chạy đồng thời và tạo race condition.

**Nuốt exception bằng fallback chung.** Có thể biến lỗi dữ liệu hoặc lỗi hệ thống thành kết quả có vẻ hợp lệ.

**Nhầm whenComplete với thenApply.** whenComplete chủ yếu quan sát kết quả, không phải phép biến đổi giá trị.

**Nhầm CompletableFuture với stream event.** Một future biểu diễn một completion; nó không tự cung cấp demand/backpressure cho chuỗi phần tử vô hạn.

**Không quản lý executor.** Thread pool tạo thủ công cần lifecycle, giới hạn queue và shutdown phù hợp.

## 18. Quy trình thiết kế một chuỗi thenApply

### Bước 1 — Xác định kết quả đầu vào

Xác định stage nguồn trả kiểu gì và có thể hoàn tất bình thường hoặc bất thường ra sao.

### Bước 2 — Liệt kê phép biến đổi đồng bộ

Tách validation, normalization, calculation và mapping thành function có đầu vào/đầu ra rõ.

### Bước 3 — Xác định dependency bất đồng bộ

Nếu một bước cần gọi service trả về CompletableFuture, dùng thenCompose hoặc kết hợp các nhánh bằng thenCombine.

### Bước 4 — Chọn execution policy

Dùng thenApply cho phép biến đổi ngắn, không block. Dùng thenApplyAsync với executor phù hợp khi cần tách CPU work hoặc isolation.

### Bước 5 — Thiết kế lỗi

Quy định lỗi nào được propagate, lỗi nào retry ở tầng gọi service, lỗi nào có fallback và lỗi nào cần fail toàn workflow.

### Bước 6 — Giữ transformation an toàn

Ưu tiên object bất biến, tránh shared mutable state và side effect không idempotent.

### Bước 7 — Quan sát pipeline

Ghi latency theo stage, executor queue, exception type, timeout và kết quả cuối. Không dựa vào thread name để suy luận dependency.

### Bước 8 — Kiểm tra giới hạn tải

Nếu tạo nhiều future từ một danh sách lớn, kiểm soát concurrency bằng executor giới hạn hoặc cơ chế admission control. thenApply không tự tạo backpressure.

### Bước 9 — Kiểm thử failure path

Kiểm thử source failure, transformation failure, timeout, cancellation và dependency chậm. Xác minh lỗi không bị che và tài nguyên được giải phóng.

## 19. thenApply và giới hạn của dataflow bất đồng bộ

thenApply giúp tạo dependency graph của các kết quả đơn lẻ. Nó không tự cung cấp tất cả cơ chế của một dataflow engine hoặc reactive runtime.

| Năng lực | CompletableFuture + thenApply |
|---|---|
| Biến đổi một kết quả T thành U | Có |
| Nối các stage phụ thuộc | Có |
| Kết hợp các future độc lập | Có, qua thenCombine và operation liên quan |
| Chạy continuation async | Có, qua các phương thức Async |
| Backpressure theo từng phần tử | Không tự có |
| Window và event-time | Không tự có |
| Checkpoint state bền vững | Không tự có |
| Replay từ source offset | Không tự có |
| Distributed shuffle/partition | Không tự có |
| Quản lý retry bền vững | Phải xây dựng ở tầng khác |

### 19.1. Khi nào cần Reactive Streams?

Khi xử lý nhiều phần tử liên tục và cần subscriber phát demand để giới hạn số phần tử đang được gửi, Reactive Streams hoặc Flow phù hợp hơn. CompletableFuture có thể đại diện cho kết quả của một tác vụ async, nhưng không phải protocol điều tiết một chuỗi event.

### 19.2. Khi nào cần dataflow engine?

Khi cần graph phân tán, partition, stateful window, watermark, checkpoint, replay và recovery qua worker/node, cần runtime chuyên dụng. Có thể dùng CompletableFuture bên trong một operator hoặc service, nhưng không nên xem nó là thay thế cho coordinator và state management của engine.

## 20. Checklist trước khi đưa thenApply vào production

1. **Input/output:** kiểu T và U của mỗi stage có rõ ràng?
2. **Dependency:** bước này cần giá trị trực tiếp hay một future khác?
3. **Composition:** đã chọn thenApply hay thenCompose đúng semantics?
4. **Blocking:** function có chờ I/O, lock hoặc join future khác không?
5. **Executor:** có cần thenApplyAsync và executor riêng không?
6. **Threading:** có giả định sai về thread chạy non-async continuation?
7. **Purity:** transformation có sửa shared mutable state không?
8. **Immutability:** có tạo kết quả mới và giữ object an toàn giữa các stage?
9. **Exceptions:** source/function failure được propagate và phân loại?
10. **Fallback:** exceptionally/handle có che lỗi không phù hợp?
11. **Observation:** whenComplete có ngắn và không gây thêm failure?
12. **Timeout:** dependency có timeout phù hợp?
13. **Cancellation:** underlying I/O có hỗ trợ hủy thực sự?
14. **Concurrency:** số future đang chạy có giới hạn?
15. **Backpressure:** có cần admission control hoặc reactive demand?
16. **Lifecycle:** executor được tạo, giám sát và shutdown đúng?
17. **Testing:** success, exception, timeout, cancellation và concurrency đã được kiểm thử?

thenApply là phép biến đổi một kết quả bất đồng bộ từ kiểu T sang kiểu U. Nó giúp nối validation, normalization, calculation và mapping thành các stage có dependency rõ ràng mà không cần block giữa các bước. thenApply phù hợp với function ngắn, không blocking; thenApplyAsync cho phép điều phối continuation qua executor; thenCompose dùng khi function trả về một future khác. Khi thiết kế pipeline, hãy xác định đúng dependency, execution thread, exception và giới hạn concurrency. CompletableFuture tạo được dependency graph của tác vụ, nhưng backpressure theo phần tử, checkpoint và recovery phân tán cần những cơ chế khác.
