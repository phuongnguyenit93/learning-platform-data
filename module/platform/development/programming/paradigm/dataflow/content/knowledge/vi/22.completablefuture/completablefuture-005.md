# Kết hợp hai nhánh độc lập bằng thenCombine

Trong một dataflow graph, nhiều phép tính có thể chạy độc lập sau khi input cần thiết đã sẵn sàng. Một bước downstream chỉ cần chạy khi nhận đủ kết quả từ các nhánh đó. Đây là mẫu **fan-out rồi fan-in**: một workflow tách thành nhiều computation song song, sau đó hợp nhất các kết quả.

Trong Java, CompletableFuture biểu diễn một kết quả sẽ có trong tương lai. Phương thức \`thenCombine\` kết hợp hai CompletableFuture đã có: khi cả hai hoàn tất bình thường, một hàm nhận hai giá trị sẽ tạo kết quả mới. Phương thức \`thenCombineAsync\` có cùng semantics dữ liệu nhưng đưa hàm kết hợp vào cơ chế thực thi bất đồng bộ; overload nhận Executor cho phép chọn nơi chạy bước kết hợp.

Ví dụ điển hình là tạo báo giá: dịch vụ khách hàng trả về hạng thành viên, dịch vụ danh mục trả về giá sản phẩm. Hai lời gọi độc lập có thể chạy đồng thời. Khi cả hai kết quả sẵn sàng, bước tính chiết khấu và tổng tiền mới thực hiện.

Bài học thuộc chương **CompletableFuture** của module DATAFLOW_PROGRAMMING. Trọng tâm là hiểu dependency của hai nhánh, cách \`thenCombine\` chờ đủ kết quả, lựa chọn giữa biến thể đồng bộ và bất đồng bộ, xử lý lỗi và thiết kế ví dụ có thể kiểm thử.

## 1. Bài toán fan-out và fan-in

Giả sử một dịch vụ cần tạo báo giá cho khách hàng. Để tính giá cuối, nó cần hai dữ liệu:

- Thông tin khách hàng, gồm mã khách và hạng thành viên.
- Giá niêm yết của sản phẩm, gồm SKU và số tiền.

Hai nguồn này độc lập. Không cần chờ kết quả khách hàng mới bắt đầu đọc giá, và cũng không cần chờ giá mới bắt đầu đọc khách hàng. Tuy nhiên, phép tính chiết khấu cần cả hai.

~~~mermaid
flowchart TD
    R["Quote request"] --> C["Load customer"]
    R --> P["Load product price"]
    C --> J["Calculate quote"]
    P --> J
    J --> O["Quote result"]
~~~

Đây là graph có hai nhánh độc lập và một điểm hợp nhất. Nếu thực hiện tuần tự, thời gian chờ có thể gần bằng tổng thời gian hai lời gọi. Nếu thực hiện đồng thời, thời gian hoàn tất gần với nhánh chậm hơn cộng chi phí kết hợp, giả sử tài nguyên đủ và không có contention đáng kể.

\`thenCombine\` thể hiện đúng dependency của bước Calculate quote: nó nhận hai future và tạo future mới cho kết quả hợp nhất.

## 2. CompletableFuture biểu diễn một kết quả bất đồng bộ

Một \`CompletableFuture<T>\` đại diện cho một computation có thể hoàn tất trong tương lai với một giá trị kiểu T hoặc hoàn tất exceptional. Nó cho phép đăng ký các stage phụ thuộc trước khi kết quả có mặt.

Ví dụ tạo future từ một tác vụ:

~~~java
CompletableFuture<Customer> customerFuture =
        CompletableFuture.supplyAsync(
                () -> customerService.load("C-42"),
                ioExecutor
        );
~~~

\`supplyAsync\` lên lịch Supplier để tính giá trị. Future được trả về ngay; tác vụ có thể vẫn đang chạy. Khi hoàn tất, các dependent stage đã đăng ký có thể được kích hoạt.

Một future có thể có nhiều dependent stage. Vì vậy, một kết quả upstream có thể cấp dữ liệu cho nhiều nhánh trong một graph. Điều này thể hiện fan-out ở mức dependency. Cách các stage được thực thi vẫn phụ thuộc vào việc dùng biến thể async nào và executor nào.

## 3. Hai nhánh độc lập phải được khởi chạy riêng

\`thenCombine\` không tự tạo hoặc khởi chạy hai nhánh. Nó chỉ kết hợp hai CompletableFuture đã tồn tại.

~~~java
CompletableFuture<Customer> customerFuture =
        CompletableFuture.supplyAsync(
                () -> customerService.load("C-42"),
                ioExecutor
        );

CompletableFuture<CatalogPrice> priceFuture =
        CompletableFuture.supplyAsync(
                () -> catalogService.loadPrice("SKU-7"),
                ioExecutor
        );

CompletableFuture<Quote> quoteFuture =
        customerFuture.thenCombine(
                priceFuture,
                (customer, price) -> calculateQuote(customer, price)
        );
~~~

Hai lệnh \`supplyAsync\` gửi hai tác vụ độc lập tới executor. Lệnh thenCombine đăng ký dependency kết hợp. Khi cả hai future hoàn tất bình thường, hàm calculateQuote được gọi với đúng hai giá trị.

Nếu tạo nhánh thứ hai bên trong \`thenApply\` của nhánh thứ nhất, ta đã tạo dependency tuần tự thay vì hai nhánh độc lập. Hãy phân biệt rõ hai dạng graph:

~~~mermaid
flowchart LR
    subgraph Parallel branches
      A["Start customer lookup"]
      B["Start price lookup"]
      A --> C["thenCombine"]
      B --> C
    end
~~~

Trong trường hợp cả hai nhánh cần một kết quả chung upstream, ta có thể fan-out từ future gốc:

~~~java
CompletableFuture<Order> orderFuture = loadOrderAsync();

CompletableFuture<BigDecimal> subtotalFuture =
        orderFuture.thenApplyAsync(Order::subtotal, computeExecutor);

CompletableFuture<BigDecimal> taxFuture =
        orderFuture.thenApplyAsync(this::calculateTax, computeExecutor);

CompletableFuture<Invoice> invoiceFuture =
        subtotalFuture.thenCombine(
                taxFuture,
                Invoice::new
        );
~~~

Hai nhánh ở đây độc lập sau khi Order đã có. Chúng không chạy trước khi orderFuture hoàn tất, nhưng không phụ thuộc kết quả của nhau.

## 4. Chữ ký và kiểu dữ liệu của thenCombine

Chữ ký khái quát:

~~~java
<U, V> CompletableFuture<V> thenCombine(
        CompletionStage<? extends U> other,
        BiFunction<? super T, ? super U, ? extends V> fn
)
~~~

Trong đó:
- Future hiện tại cung cấp giá trị kiểu T.
- Future other cung cấp giá trị kiểu U.
- BiFunction nhận hai giá trị theo thứ tự: giá trị của future hiện tại trước, giá trị của other sau.
- Hàm trả về kiểu V.
- Kết quả là một CompletableFuture<V> mới.

Ví dụ:

~~~java
CompletableFuture<Integer> quantity = ...;
CompletableFuture<BigDecimal> unitPrice = ...;

CompletableFuture<BigDecimal> amount =
        quantity.thenCombine(
                unitPrice,
                (count, price) ->
                        price.multiply(BigDecimal.valueOf(count))
        );
~~~

Hai kiểu đầu vào có thể khác nhau. Kết quả không cần cùng kiểu với một trong hai input. Đây là lý do thenCombine phù hợp để kết hợp các dữ liệu độc lập như Customer và CatalogPrice thành Quote.

## 5. thenCombine chờ cả hai nhánh hoàn tất bình thường

Hàm kết hợp chỉ được gọi khi cả hai input stage đã hoàn tất bình thường. Hoàn tất của một nhánh không đủ để tạo kết quả.

Ví dụ:
- customerFuture hoàn tất trước: quoteFuture vẫn chờ priceFuture.
- priceFuture hoàn tất trước: quoteFuture vẫn chờ customerFuture.
- Cả hai hoàn tất: hàm BiFunction được gọi và kết quả được đưa vào quoteFuture.

~~~mermaid
sequenceDiagram
    participant C as Customer future
    participant P as Price future
    participant J as thenCombine
    C->>J: complete(Customer)
    Note over J: Vẫn chờ Price
    P->>J: complete(CatalogPrice)
    J->>J: invoke BiFunction
    J-->>J: complete(Quote)
~~~

Thứ tự hoàn tất không làm đảo thứ tự đối số của BiFunction. Đối số thứ nhất luôn đến từ future hiện tại, đối số thứ hai đến từ future truyền vào thenCombine.

Nếu một nhánh không bao giờ hoàn tất và không có timeout hay cancellation làm nó kết thúc, future kết hợp cũng không thể tạo kết quả bình thường.

## 6. thenCombine không đồng nghĩa với thực thi song song

thenCombine mô tả điểm hợp nhất và dependency giữa hai kết quả. Bản thân nó không đảm bảo hai computation upstream đã chạy song song.

Nếu hai future được tạo bằng hai tác vụ bất đồng bộ trên executor có đủ worker, chúng có thể chạy đồng thời. Nếu hai future được hoàn tất thủ công tuần tự, hoặc các nhánh được đăng ký bằng stage đồng bộ trên cùng thread, việc tính toán có thể diễn ra tuần tự.

Ví dụ:

~~~java
CompletableFuture<Integer> first =
        CompletableFuture.completedFuture(10);

CompletableFuture<Integer> second =
        CompletableFuture.completedFuture(20);

CompletableFuture<Integer> sum =
        first.thenCombine(second, Integer::sum);
~~~

Hai input đã hoàn tất trước khi đăng ký. thenCombine có thể thực hiện hàm kết hợp ngay trong quá trình đăng ký dependent stage. Không có tác vụ nền nào được tạo chỉ vì gọi thenCombine.

Hãy tách hai câu hỏi:
1. **Dependency:** khi nào bước kết hợp được phép chạy?
2. **Scheduling:** thread/executor nào thực hiện bước kết hợp?

thenCombine trả lời câu hỏi dependency. Các biến thể async và executor trả lời phần scheduling.

## 7. thenCombine và thenCombineAsync

CompletableFuture cung cấp ba biến thể chính cho thao tác kết hợp:

| Phương thức | Cách chạy hàm kết hợp |
|---|---|
| thenCombine | Biến thể không async; dependent action có thể chạy trong thread hoàn tất một input hoặc thread gọi completion khi stage đã hoàn tất |
| thenCombineAsync(other, fn) | Đưa hàm kết hợp vào cơ chế async mặc định của CompletableFuture |
| thenCombineAsync(other, fn, executor) | Đưa hàm kết hợp vào Executor được chỉ định |

Với biến thể không async, không nên giả định callback luôn chạy trên main thread hoặc luôn chạy trên một worker cụ thể. Nếu một input chưa hoàn tất, thread làm cho input còn lại hoàn tất có thể thực hiện dependent action. Nếu cả hai input đã hoàn tất trước khi đăng ký, thread gọi thenCombine có thể thực hiện action ngay.

Nếu hàm kết hợp nặng CPU, cần tách khỏi thread hoàn tất upstream để không kéo dài đường xử lý của nhánh đó. Nếu hàm kết hợp thực hiện blocking I/O, nên dùng executor dành cho I/O có giới hạn phù hợp thay vì vô tình chặn thread dùng chung.

~~~java
CompletableFuture<Quote> quoteFuture =
        customerFuture.thenCombineAsync(
                priceFuture,
                this::calculateQuote,
                computeExecutor
        );
~~~

Dùng overload có Executor làm ý định scheduling rõ ràng và dễ kiểm soát hơn. Nó vẫn không tự tạo thread mới cho mỗi stage; executor quyết định cách tiếp nhận và thực thi task.

## 8. Khi nào dùng biến thể không async?

thenCombine phù hợp khi hàm kết hợp rất ngắn, không blocking và có thể chạy an toàn trên thread hoàn tất input. Ví dụ tạo một record nhỏ từ hai giá trị đã có:

~~~java
CompletableFuture<String> display =
        firstNameFuture.thenCombine(
                lastNameFuture,
                (first, last) -> first + " " + last
        );
~~~

Không nên đặt database query, HTTP call, file I/O hoặc computation kéo dài vào một callback không async nếu thread hoàn tất upstream cần quay lại xử lý công việc khác.

Nếu callback làm chậm thread hoàn tất một nhánh, các dependent stage khác trên cùng completion path cũng có thể bị trì hoãn. Với hệ thống có latency budget rõ ràng, hãy chủ động chọn executor và tách workload theo loại tài nguyên.

## 9. Chọn Executor cho thenCombineAsync

Có thể dùng một Executor chung cho nhiều stage, nhưng các workload khác nhau thường nên được cô lập:

- I/O executor cho database hoặc HTTP request.
- Compute executor cho phép tính CPU-bound.
- Executor riêng cho tác vụ có quota hoặc SLA khác.
- Executor bounded để giới hạn số task và tránh queue tăng vô hạn.

Ví dụ:

~~~java
ExecutorService ioExecutor =
        Executors.newFixedThreadPool(12);

ExecutorService computeExecutor =
        Executors.newFixedThreadPool(
                Runtime.getRuntime().availableProcessors()
        );

CompletableFuture<Customer> customerFuture =
        CompletableFuture.supplyAsync(
                () -> customerService.load(customerId),
                ioExecutor
        );

CompletableFuture<CatalogPrice> priceFuture =
        CompletableFuture.supplyAsync(
                () -> catalogService.loadPrice(sku),
                ioExecutor
        );

CompletableFuture<Quote> quoteFuture =
        customerFuture.thenCombineAsync(
                priceFuture,
                this::calculateQuote,
                computeExecutor
        );
~~~

Trong production, số worker phải dựa trên đặc tính tải, giới hạn kết nối và benchmark. Fixed thread pool dùng hàng đợi không giới hạn theo implementation tiêu chuẩn của Executors; nếu cần bảo vệ hệ thống trước lượng request tăng đột biến, hãy tạo ThreadPoolExecutor với queue bounded và rejection policy phù hợp.

Không dùng một pool nhỏ rồi chặn mọi worker bằng join/get để chờ task khác cũng cần chính pool đó. Thread starvation có thể khiến dependency không bao giờ có worker để chạy.

## 10. Kết hợp hai nhánh có chung upstream

Một graph thường có một bước tải dữ liệu gốc rồi tách thành các phép tính độc lập. Ví dụ từ Order, hệ thống tính subtotal và tax:

~~~mermaid
flowchart TD
    O["Order future"] --> S["Subtotal future"]
    O --> T["Tax future"]
    S --> C["thenCombine"]
    T --> C
    C --> I["Invoice future"]
~~~

Code:

~~~java
CompletableFuture<Order> orderFuture =
        CompletableFuture.supplyAsync(
                () -> orderRepository.load(orderId),
                ioExecutor
        );

CompletableFuture<BigDecimal> subtotalFuture =
        orderFuture.thenApplyAsync(
                Order::subtotal,
                computeExecutor
        );

CompletableFuture<BigDecimal> taxFuture =
        orderFuture.thenApplyAsync(
                this::calculateTax,
                computeExecutor
        );

CompletableFuture<Invoice> invoiceFuture =
        subtotalFuture.thenCombineAsync(
                taxFuture,
                Invoice::new,
                computeExecutor
        );
~~~

Cả hai nhánh đều phụ thuộc orderFuture. Chúng không thể chạy trước khi order được tải, nhưng sau đó có thể được scheduler thực thi độc lập. Nếu các nhánh cần thay đổi dữ liệu dùng chung, phải bảo đảm chúng chỉ đọc immutable state hoặc có cơ chế đồng bộ phù hợp.

## 11. Kết quả kết hợp nên bất biến

BiFunction nhận hai giá trị đầu vào. Nếu hai nhánh trả về object mutable và cả hai tiếp tục thay đổi object sau khi hoàn tất, hàm kết hợp có thể quan sát trạng thái không nhất quán.

Nên ưu tiên:
- Record hoặc immutable value object cho kết quả của mỗi nhánh.
- Không chia sẻ accumulator mutable giữa hai nhánh.
- Tạo object kết quả mới trong hàm kết hợp.
- Không giữ reference tới collection đang bị thay đổi ở nơi khác.
- Đưa version/snapshot vào giá trị nếu hai nhánh phải cùng đại diện một thời điểm dữ liệu.

Ví dụ:

~~~java
record CustomerSnapshot(String id, MembershipTier tier) {}
record PriceSnapshot(String sku, BigDecimal amount, String catalogVersion) {}
record Quote(String customerId, String sku, BigDecimal total) {}
~~~

Nếu hai snapshot không tương thích, hàm kết hợp nên phát hiện và từ chối tạo kết quả. Không nên âm thầm ghép dữ liệu từ hai version khác nhau nếu nghiệp vụ yêu cầu consistency.

## 12. Thứ tự đối số và ý nghĩa của hàm kết hợp

Với:

~~~java
customerFuture.thenCombine(
        priceFuture,
        (customer, price) -> calculate(customer, price)
);
~~~

đối số thứ nhất là kết quả của customerFuture, đối số thứ hai là kết quả của priceFuture. Chúng không được sắp xếp theo thời điểm hoàn tất.

Điều này quan trọng khi dùng hàm có thứ tự tham số rõ ràng, ví dụ:

~~~java
BigDecimal calculateDiscount(
        Customer customer,
        CatalogPrice price
) {
    // discount depends on membership and listed price
}
~~~

Đừng viết lambda với tên biến mơ hồ như (a, b) trong graph có nhiều kiểu tương tự. Tên tham số thể hiện nguồn dependency giúp code review dễ hơn và tránh tráo đầu vào.

## 13. thenCombine khác thenCompose như thế nào?

Hai phương thức này đều tạo stage phụ thuộc nhưng dùng cho cấu trúc khác nhau.

- thenCombine nhận hai stage độc lập và kết hợp hai giá trị.
- thenCompose nhận một giá trị rồi gọi hàm trả về một CompletionStage khác; nó làm phẳng stage lồng nhau.

Ví dụ thenCombine:

~~~java
CompletableFuture<Quote> quote =
        customerFuture.thenCombine(
                priceFuture,
                this::calculateQuote
        );
~~~

Ví dụ thenCompose:

~~~java
CompletableFuture<Invoice> invoice =
        quoteFuture.thenCompose(
                quote -> invoiceService.createAsync(quote)
        );
~~~

Nếu dùng thenApply với hàm trả về CompletableFuture, kiểu kết quả sẽ lồng nhau:

~~~java
CompletableFuture<CompletableFuture<Invoice>> nested =
        quoteFuture.thenApply(
                quote -> invoiceService.createAsync(quote)
        );
~~~

thenCompose tránh kiểu lồng này và nối tiếp dependency bất đồng bộ. Nó không phải phép hợp nhất hai nhánh.

## 14. thenCombine khác allOf như thế nào?

\`CompletableFuture.allOf(f1, f2, ...)\` tạo một CompletableFuture<Void> hoàn tất khi tất cả future đầu vào hoàn tất. Nó hữu ích khi cần một barrier cho nhiều tác vụ nhưng không tự trả về danh sách giá trị có kiểu.

~~~java
CompletableFuture<Void> all =
        CompletableFuture.allOf(customerFuture, priceFuture);

CompletableFuture<Quote> quote =
        all.thenApply(ignored ->
                calculateQuote(
                        customerFuture.join(),
                        priceFuture.join()
                )
        );
~~~

Đoạn này dùng allOf để đợi cả hai rồi đọc kết quả từ từng future. Vì all đã hoàn tất bình thường, các join đó không phải chờ thêm. Tuy nhiên, kiểu code này dài hơn và phải tự giữ các reference để lấy kết quả.

thenCombine diễn đạt trực tiếp hơn khi chỉ có hai kết quả và cần biến chúng thành một giá trị:

~~~java
CompletableFuture<Quote> quote =
        customerFuture.thenCombine(
                priceFuture,
                this::calculateQuote
        );
~~~

Có thể dùng allOf cho số lượng future động hoặc nhiều stage chỉ cần barrier. Với nhiều kết quả cùng kiểu, hãy tạo một bước thu thập có kiểu rõ ràng sau barrier; đừng coi allOf là một typed tuple.

## 15. Điều gì xảy ra khi một nhánh lỗi?

Nếu một trong hai input stage hoàn tất exceptional, future kết hợp cũng hoàn tất exceptional và hàm BiFunction không được gọi để tạo kết quả bình thường.

Nguồn lỗi có thể là:
- Supplier ném exception.
- HTTP/database call hoàn tất lỗi.
- Một upstream stage ném exception.
- Future bị cancel.
- Timeout làm future hoàn tất exceptional.

~~~mermaid
flowchart TD
    A["Customer future"] --> J["thenCombine"]
    B["Price future"] --> J
    J --> Q{"Both completed normally?"}
    Q -->|Yes| OK["Run BiFunction"]
    Q -->|No| ERR["Combined future exceptional"]
~~~

Không nên giả định thenCombine tự retry nhánh lỗi. CompletableFuture chỉ truyền trạng thái hoàn tất theo dependency. Retry, fallback và logging là chính sách ứng dụng cần thiết kế riêng.

## 16. Xử lý lỗi ở từng nhánh hay sau khi kết hợp?

Có hai vị trí phổ biến để xử lý lỗi.

**Xử lý riêng từng nhánh trước khi combine:** dùng khi có fallback hợp lệ cho một dependency. Ví dụ không lấy được thông tin điểm thưởng thì dùng mức mặc định, nhưng chỉ khi nghiệp vụ cho phép.

~~~java
CompletableFuture<Customer> customerWithFallback =
        customerFuture.exceptionally(error -> defaultCustomer(customerId));

CompletableFuture<Quote> quoteFuture =
        customerWithFallback.thenCombine(
                priceFuture,
                this::calculateQuote
        );
~~~

**Xử lý sau khi combine:** dùng khi muốn chuyển toàn bộ kết quả workflow sang trạng thái fallback hoặc lỗi nghiệp vụ chung.

~~~java
CompletableFuture<Quote> safeQuote =
        customerFuture.thenCombine(
                priceFuture,
                this::calculateQuote
        ).exceptionally(error -> unavailableQuote(sku));
~~~

Hai cách không tương đương. Fallback trước combine cho phép nhánh còn lại tiếp tục và hàm kết hợp chạy với giá trị thay thế. Fallback sau combine xử lý lỗi của cả workflow và có thể che mất nguyên nhân cụ thể nếu không ghi nhận đúng.

Không nên dùng giá trị mặc định tùy tiện cho dữ liệu bắt buộc. Một giá sản phẩm không tải được không đồng nghĩa giá bằng 0; một customer không tải được không đồng nghĩa khách hàng ở hạng thấp nhất. Fallback phải được nghiệp vụ phê duyệt và có thể quan sát trong kết quả.

## 17. handle và whenComplete trong workflow

**handle** nhận cả kết quả và exception, sau đó tạo một kết quả mới. Nó phù hợp khi cần chuyển thành một kiểu kết quả thống nhất, ví dụ QuoteResult có thể biểu diễn thành công hoặc thất bại.

~~~java
CompletableFuture<QuoteResult> resultFuture =
        quoteFuture.handle((quote, error) -> {
            if (error != null) {
                return QuoteResult.failed(unwrap(error));
            }
            return QuoteResult.success(quote);
        });
~~~

**whenComplete** phù hợp cho quan sát hoặc ghi nhận trạng thái hoàn tất mà không chủ định thay đổi giá trị:

~~~java
CompletableFuture<Quote> observed =
        quoteFuture.whenComplete((quote, error) -> {
            if (error != null) {
                metrics.incrementQuoteFailure();
            } else {
                metrics.incrementQuoteSuccess();
            }
        });
~~~

Nếu callback whenComplete tự ném exception, stage phụ thuộc có thể hoàn tất exceptional. Vì vậy callback logging/metrics cần được viết an toàn, không làm thay đổi workflow ngoài ý muốn.

Khi xử lý lỗi, cần phân biệt exception gốc, CompletionException wrapper và CancellationException. Dùng helper unwrap nguyên nhân theo chính sách của ứng dụng, không chỉ log chuỗi "CompletionException" rồi bỏ mất lỗi nguồn.

## 18. Timeout cho nhánh chậm

Nếu một dependency không hoàn tất, thenCombine phải tiếp tục chờ. Một workflow có SLA cần đặt timeout phù hợp cho từng nhánh hoặc cho toàn thao tác.

Từ Java 9, CompletableFuture có:
- **orTimeout(timeout, unit):** hoàn tất future exceptional nếu quá thời gian.
- **completeOnTimeout(value, timeout, unit):** hoàn tất future bằng giá trị fallback nếu quá thời gian.

~~~java
CompletableFuture<CatalogPrice> boundedPriceFuture =
        priceFuture.orTimeout(800, TimeUnit.MILLISECONDS);

CompletableFuture<Quote> quoteFuture =
        customerFuture.thenCombine(
                boundedPriceFuture,
                this::calculateQuote
        );
~~~

Lưu ý hai phương thức timeout này tác động lên CompletableFuture được gọi. Nếu cùng future đang được nhiều workflow chia sẻ, việc đặt timeout trực tiếp có thể ảnh hưởng tất cả dependent stage của nó. Khi cần timeout riêng cho một consumer, hãy tạo stage/copy riêng và xác định rõ semantics của timeout.

Timeout không bảo đảm dừng được HTTP request hoặc database query đang chạy. Cần cấu hình timeout ở client I/O và cancellation protocol của resource bên dưới.

## 19. Cancellation không tự động hủy cả hai nhánh

Future kết hợp phụ thuộc vào hai input nhưng cancellation của future kết hợp không phải là một transaction hủy toàn graph. Gọi cancel trên combined future không bảo đảm hai future upstream và các tác vụ I/O tương ứng đều bị hủy.

Tương tự, hủy một input có thể làm combined future hoàn tất exceptional, nhưng nhánh còn lại có thể vẫn chạy đến khi hoàn tất hoặc tự được hủy theo logic riêng.

Nếu muốn cancellation lan truyền, ứng dụng cần giữ reference tới các future upstream và triển khai chính sách:
- Khi request bị hủy, có hủy cả hai nhánh không?
- Nếu một nhánh đã hoàn tất, có cần giữ kết quả cho consumer khác?
- Nếu nhánh được chia sẻ bởi nhiều workflow, ai sở hữu quyền hủy?
- Có thể cancel tác vụ thực tế hay chỉ đánh dấu CompletableFuture cancelled?
- Resource ngoài như HTTP request, socket hoặc database statement có hỗ trợ cancellation không?

Không nên tự động hủy một future dùng chung khi một consumer không còn cần nó nếu consumer khác vẫn phụ thuộc vào kết quả.

## 20. Consistency giữa hai nhánh

Kết hợp hai future thành công về mặt kỹ thuật chưa chắc tạo ra dữ liệu nhất quán về nghiệp vụ. Ví dụ customerFuture đọc hồ sơ ở thời điểm T1, còn priceFuture đọc bảng giá đã cập nhật ở T2. Kết quả có thể ghép hai snapshot mà nghiệp vụ không cho phép.

Cách xử lý:
- Đưa version/snapshot token vào request của cả hai nhánh.
- Nếu có thể, đọc từ cùng transaction hoặc snapshot.
- Kiểm tra version trước khi tính kết quả.
- Từ chối combine khi dữ liệu không tương thích.
- Gắn thời điểm đọc và source version vào kết quả để audit.

Ví dụ:

~~~java
record CustomerSnapshot(
        String customerId,
        String tier,
        String snapshotId
) {}

record PriceSnapshot(
        String sku,
        BigDecimal amount,
        String snapshotId
) {}

Quote combine(CustomerSnapshot customer, PriceSnapshot price) {
    if (!customer.snapshotId().equals(price.snapshotId())) {
        throw new IllegalStateException("Snapshot mismatch");
    }
    return calculateQuote(customer, price);
}
~~~

Nếu hai hệ thống không hỗ trợ cùng snapshot ID, có thể dùng version theo domain, effective timestamp hoặc một consistency policy được định nghĩa rõ. thenCombine chỉ bảo đảm nhận hai giá trị; nó không tự bảo đảm chúng thuộc cùng một transaction snapshot.

## 21. Thread safety và hàm BiFunction

BiFunction được gọi một lần cho kết quả kết hợp bình thường của cặp input đó. Tuy nhiên, các nhánh upstream có thể chạy đồng thời. Những object mà chúng chia sẻ vẫn phải tuân theo quy tắc thread safety.

Nên:
- Dùng immutable input snapshot.
- Không để hai nhánh cùng ghi vào một HashMap hoặc ArrayList không đồng bộ.
- Không mutate cùng một Order object từ hai nhánh.
- Tránh gọi blocking API trong hàm combine.
- Giữ hàm combine càng thuần càng tốt để dễ test và retry.

Nếu combine cần side effect như ghi invoice, tách bước đó thành stage sau:

~~~java
CompletableFuture<Quote> quoteFuture =
        customerFuture.thenCombineAsync(
                priceFuture,
                this::calculateQuote,
                computeExecutor
        );

CompletableFuture<Void> saveFuture =
        quoteFuture.thenAcceptAsync(
                invoiceRepository::save,
                ioExecutor
        );
~~~

Cách tách này giúp phân biệt computation tạo giá trị và side effect lưu dữ liệu. Nếu save được retry, hãy dùng idempotency key hoặc transaction để tránh ghi lặp.

## 22. Không block bên trong các nhánh

Tránh dùng get() hoặc join() bên trong một async stage chỉ để đợi future khác. Việc chặn worker có thể làm cạn executor, nhất là khi các future đang được chờ cũng cần worker của cùng pool.

Không nên viết:

~~~java
CompletableFuture<Quote> quote =
        customerFuture.thenApplyAsync(customer -> {
            CatalogPrice price = priceFuture.join();
            return calculateQuote(customer, price);
        }, smallExecutor);
~~~

Cách viết này giấu dependency bên trong callback và chiếm thread trong lúc chờ. Viết trực tiếp bằng thenCombine để runtime biết cả hai dependency:

~~~java
CompletableFuture<Quote> quote =
        customerFuture.thenCombineAsync(
                priceFuture,
                this::calculateQuote,
                computeExecutor
        );
~~~

Dùng join/get tại ranh giới cần trả kết quả đồng bộ, chẳng hạn main method hoặc test. Bên trong graph, ưu tiên nối stage bằng composition.

## 23. Kiểm thử thenCombine theo completion order

Một bài kiểm thử tốt không phụ thuộc vào tốc độ thật của network hoặc thread scheduler. Có thể tạo hai CompletableFuture chưa hoàn tất, đăng ký thenCombine rồi chủ động hoàn tất chúng theo thứ tự.

~~~java
CompletableFuture<String> customer = new CompletableFuture<>();
CompletableFuture<Integer> points = new CompletableFuture<>();

CompletableFuture<String> label =
        customer.thenCombine(
                points,
                (name, score) -> name + ":" + score
        );

customer.complete("C-42");
// label vẫn chưa hoàn tất vì points chưa xong.

points.complete(85);

assert label.join().equals("C-42:85");
~~~

Các trường hợp cần kiểm thử:
1. Nhánh A hoàn tất trước nhánh B.
2. Nhánh B hoàn tất trước nhánh A.
3. Cả hai đã hoàn tất trước khi đăng ký thenCombine.
4. Một nhánh exceptional.
5. Cả hai nhánh exceptional.
6. Một nhánh bị cancel.
7. Một nhánh không hoàn tất cho tới khi timeout.
8. BiFunction ném exception.
9. Hàm combine chỉ được gọi khi cả hai nhánh thành công.
10. Kết quả vẫn giữ đúng thứ tự tham số dù completion order đảo ngược.

Dùng latches hoặc future được điều khiển trong test để kiểm soát thứ tự. Tránh dùng Thread.sleep để đoán scheduler đã chạy tới đâu.

## 24. Metrics và quan sát fan-in

Một graph có fan-in thường chậm bằng nhánh chậm nhất cộng thời gian kết hợp. Theo dõi từng nhánh giúp phân biệt latency của dependency và thời gian chờ tại điểm hợp nhất.

Các metric hữu ích:
- Thời gian hoàn tất của từng nhánh.
- Thời gian từ lúc nhánh đầu tiên hoàn tất tới lúc nhánh còn lại hoàn tất.
- Thời gian chạy BiFunction.
- Số workflow thất bại theo dependency.
- Số timeout/cancellation theo nhánh.
- Executor queue wait và active thread count.
- Số workflow đang chờ đủ dependency.
- Tỷ lệ fallback và version mismatch.

Không chỉ đo thời gian toàn request. Nếu customer lookup thường nhanh nhưng price lookup chậm, tối ưu BiFunction không cải thiện latency tổng thể. Hãy tập trung vào critical path và giới hạn tài nguyên của nhánh chậm.
## 25. Ví dụ Java 17 hoàn chỉnh: tạo báo giá từ hai nhánh

Ví dụ này mô phỏng hai lời gọi độc lập. Một nhánh tải hồ sơ khách hàng và hạng thành viên; nhánh còn lại tải SKU và giá niêm yết. Hai tác vụ được gửi tới I/O executor. Khi cả hai hoàn tất, thenCombineAsync chạy hàm tính giá trên compute executor. Một stage sau đó ghi nhận kết quả.

~~~mermaid
flowchart TD
    R["Request C-42 / SKU-7"] --> C["Load customer on I/O pool"]
    R --> P["Load price on I/O pool"]
    C --> J["thenCombineAsync on compute pool"]
    P --> J
    J --> S["Save quote on I/O pool"]
~~~

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ThenCombineQuoteDemo {
    record Customer(String id, String tier) {}
    record CatalogPrice(String sku, BigDecimal amount) {}
    record Quote(
            String customerId,
            String sku,
            BigDecimal listedPrice,
            BigDecimal discount,
            BigDecimal payable
    ) {}

    static Customer loadCustomer(String customerId) {
        return new Customer(customerId, "GOLD");
    }

    static CatalogPrice loadPrice(String sku) {
        return new CatalogPrice(sku, new BigDecimal("120.00"));
    }

    static Quote calculateQuote(Customer customer, CatalogPrice price) {
        BigDecimal discountRate =
                "GOLD".equals(customer.tier())
                        ? new BigDecimal("0.10")
                        : BigDecimal.ZERO;

        BigDecimal discount = price.amount()
                .multiply(discountRate)
                .setScale(2, RoundingMode.HALF_UP);

        BigDecimal payable = price.amount()
                .subtract(discount)
                .setScale(2, RoundingMode.HALF_UP);

        return new Quote(
                customer.id(),
                price.sku(),
                price.amount(),
                discount,
                payable
        );
    }

    static void saveQuote(Quote quote) {
        System.out.printf(
                "quote customer=%s sku=%s listed=%s discount=%s payable=%s%n",
                quote.customerId(),
                quote.sku(),
                quote.listedPrice(),
                quote.discount(),
                quote.payable()
        );
    }

    public static void main(String[] args) {
        ExecutorService ioExecutor = Executors.newFixedThreadPool(4);
        ExecutorService computeExecutor = Executors.newFixedThreadPool(2);

        try {
            CompletableFuture<Customer> customerFuture =
                    CompletableFuture.supplyAsync(
                            () -> loadCustomer("C-42"),
                            ioExecutor
                    );

            CompletableFuture<CatalogPrice> priceFuture =
                    CompletableFuture.supplyAsync(
                            () -> loadPrice("SKU-7"),
                            ioExecutor
                    );

            CompletableFuture<Quote> quoteFuture =
                    customerFuture.thenCombineAsync(
                            priceFuture,
                            ThenCombineQuoteDemo::calculateQuote,
                            computeExecutor
                    );

            CompletableFuture<Void> saveFuture =
                    quoteFuture.thenAcceptAsync(
                            ThenCombineQuoteDemo::saveQuote,
                            ioExecutor
                    );

            saveFuture.join();
        } catch (CompletionException error) {
            Throwable cause = error.getCause();
            System.err.println("Quote workflow failed: " + cause);
        } finally {
            ioExecutor.shutdown();
            computeExecutor.shutdown();
        }
    }
}
~~~

Lưu thành **ThenCombineQuoteDemo.java**, biên dịch bằng **javac ThenCombineQuoteDemo.java** và chạy bằng **java ThenCombineQuoteDemo** với Java 17 trở lên.

Với dữ liệu mẫu, output:

~~~text
quote customer=C-42 sku=SKU-7 listed=120.00 discount=12.00 payable=108.00
~~~

Cách đọc:
1. Hai lệnh supplyAsync được gửi độc lập tới ioExecutor.
2. customerFuture và priceFuture là hai dependency của quoteFuture.
3. thenCombineAsync đợi cả hai hoàn tất bình thường rồi gọi calculateQuote trên computeExecutor.
4. saveFuture chỉ chạy sau khi Quote được tạo.
5. join ở main là điểm chờ kết quả để chương trình ví dụ không thoát trước khi hoàn tất.

Trong hệ thống thật, loadCustomer và loadPrice thường gọi HTTP/database client. Hãy cấu hình timeout và connection pool ở client, giới hạn concurrency, ghi nhận latency từng nhánh và dùng idempotency key cho bước ghi nếu có retry. Executor cần được quản lý theo vòng đời service; ví dụ shutdown trong main chỉ phù hợp với chương trình minh họa chạy một lần.
## 26. Biến thể dùng thenCombine không async

Nếu hàm kết hợp chỉ tạo một value object nhỏ và không blocking, có thể bỏ executor ở bước combine:

~~~java
CompletableFuture<Quote> quoteFuture =
        customerFuture.thenCombine(
                priceFuture,
                ThenCombineQuoteDemo::calculateQuote
        );
~~~

Đây là lựa chọn ngắn gọn. Nhưng thread thực hiện calculateQuote phụ thuộc vào cách và thời điểm hai future hoàn tất. Nếu hàm tính toán tăng chi phí hoặc có thể block, chuyển sang thenCombineAsync với executor phù hợp.

Không chọn async chỉ vì nghĩ async luôn nhanh hơn. Một task rất nhỏ có thể tốn thêm chi phí scheduling. Hãy chọn theo latency, workload, isolation và benchmark.

## 27. Quy trình thiết kế một fan-in bằng thenCombine

Khi xây workflow, thực hiện theo trình tự:

1. **Xác định output:** giá trị cuối cần được tạo là gì?
2. **Liệt kê dependency:** output cần những dữ liệu nào?
3. **Kiểm tra tính độc lập:** các nguồn có thể được gọi đồng thời hay có dependency tuần tự?
4. **Khởi chạy nhánh:** tạo một CompletableFuture riêng cho mỗi computation độc lập.
5. **Chọn executor:** phân biệt I/O-bound và CPU-bound.
6. **Xác định combine semantics:** hàm kết hợp nhận kiểu nào, trả kiểu nào, có thể ném lỗi gì?
7. **Kiểm tra consistency:** hai kết quả có cùng version/snapshot hoặc tương thích nghiệp vụ không?
8. **Thiết kế lỗi:** nhánh nào bắt buộc, nhánh nào có fallback hợp lệ?
9. **Đặt timeout:** mỗi dependency và toàn workflow có giới hạn thời gian nào?
10. **Thiết kế cancellation:** ai sở hữu các nhánh và khi nào có thể hủy?
11. **Tách side effect:** lưu/publish sau khi tạo kết quả; xác định idempotency.
12. **Kiểm thử completion order:** hoàn tất A trước B và B trước A, đồng thời kiểm thử failure.
13. **Quan sát critical path:** đo nhánh chậm, thời gian chờ fan-in và thời gian combine.

Điều quan trọng là mô tả dependency bằng các stage thay vì chặn một thread để tự đợi từng kết quả.
## 28. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nghĩ thenCombine tự khởi chạy hai nhánh | Future có thể chỉ là hai stage chưa được kích hoạt bởi tác vụ | Tạo/khởi chạy từng future trước |
| Tạo nhánh thứ hai bên trong thenApply của nhánh đầu | Hai công việc trở thành dependency tuần tự | Khởi chạy hai nhánh độc lập rồi combine |
| Dùng join bên trong callback để đợi nhánh kia | Block worker, che dependency, có nguy cơ starvation | Dùng thenCombine |
| Nghĩ thenCombine bảo đảm chạy song song | Chỉ dependency được bảo đảm; scheduling phụ thuộc upstream/executor | Chọn async stage và executor rõ ràng |
| Dùng thenCombineAsync mặc định cho mọi workload | Callback có thể vào common pool, thiếu isolation | Truyền Executor phù hợp |
| Đưa blocking I/O vào hàm combine | Chiếm thread của nhánh hoàn tất | Tách I/O thành stage riêng |
| Tráo thứ tự tham số | Kết hợp sai dữ liệu | Đặt tên lambda theo kiểu và nguồn |
| Dùng mutable object chung giữa hai nhánh | Race condition hoặc snapshot không nhất quán | Dùng immutable value object |
| Coi lỗi một nhánh là tự retry | Workflow hoàn tất exceptional | Thiết kế retry/fallback tường minh |
| Coi cancel combined future là hủy toàn graph | Upstream request có thể vẫn chạy | Thiết kế cancellation propagation và resource protocol |
| Bỏ qua snapshot/version | Ghép dữ liệu không cùng thời điểm | Đưa version vào request và validate |
| Chờ một nhánh vô hạn | Fan-in không bao giờ tạo output | Timeout, deadline và fallback hợp lệ |
| Ghi side effect trong BiFunction | Retry/exception khó phân biệt tính toán với ghi dữ liệu | Tách bước save sau combine |

## 29. Bài tập vận dụng

Một trang checkout cần tạo kết quả xác nhận đơn hàng. Hai dịch vụ độc lập cung cấp:
- CustomerProfileFuture: thông tin khách hàng và hạng thành viên.
- ShippingOptionFuture: phương thức vận chuyển và phí giao hàng.

Khi cả hai có kết quả, hệ thống tính discount, shipping fee và grand total. Sau đó hệ thống lưu đơn hàng.

Yêu cầu bổ sung:
- Tra cứu customer và shipping có thể chạy đồng thời.
- Hàm tính tổng là CPU-bound nhưng nhẹ.
- Nếu shipping service lỗi, checkout phải báo lỗi; không được tự chọn phí giao hàng bằng 0.
- Nếu customer service lỗi, chỉ được dùng cache hợp lệ cùng version.
- Nếu người dùng hủy checkout, request I/O cần được hủy nếu client hỗ trợ.
- Lệnh lưu đơn hàng có thể được retry sau timeout.

**Câu hỏi:**

1. Hai future nào là dependency trực tiếp của bước tính checkout?
2. Nên dùng thenCombine hay thenCompose để tạo CheckoutSummary?
3. Nên dùng thenCombine hay thenCombineAsync nếu muốn chỉ định computeExecutor?
4. Nếu shippingFuture hoàn tất trước customerFuture, thứ tự tham số trong BiFunction có thay đổi không?
5. Nếu shippingFuture hoàn tất exceptional, BiFunction có chạy không?
6. Fallback cache cho customer nên đặt trước hay sau bước combine? Vì sao?
7. Cancel combined future có bảo đảm hủy cả hai request không?
8. Làm sao tránh ghi đơn hàng hai lần khi save timeout và được retry?
9. Nếu cả hai nhánh cần cùng một pricing/configuration version, nên truyền và kiểm tra thông tin nào?
10. Metric nào giúp phát hiện nhánh shipping đang kéo dài critical path?

**Đáp án gợi ý:**

1. CustomerProfileFuture và ShippingOptionFuture.
2. thenCombine vì cần kết hợp hai giá trị từ hai stage độc lập.
3. thenCombineAsync với computeExecutor.
4. Không. Tham số thứ nhất vẫn đến từ future hiện tại, tham số thứ hai từ future truyền vào thenCombine.
5. Không. Combined future hoàn tất exceptional; BiFunction không tạo CheckoutSummary bình thường.
6. Trước combine, nếu cache được xác thực là fallback hợp lệ cho riêng customer dependency.
7. Không. Phải thiết kế cancellation propagation tới hai future và HTTP client/resource.
8. Dùng idempotency key ổn định theo checkout/order và sink có dedup/upsert hoặc transaction phù hợp.
9. Đưa version vào request/result của mỗi nhánh, kiểm tra chúng tương thích trước khi tính tổng.
10. Đo thời gian customer lookup, shipping lookup, khoảng chờ từ nhánh đầu tới nhánh cuối, timeout rate và executor queue wait.

### Ghi nhớ

**thenCombine kết hợp hai CompletionStage độc lập thành một kết quả mới khi cả hai hoàn tất bình thường.** Nó biểu diễn điểm fan-in của graph; việc khởi chạy nhánh, chọn executor, xử lý lỗi, timeout, cancellation, consistency và side effect vẫn cần được thiết kế rõ. Dùng thenCombine cho callback nhỏ, thenCombineAsync với Executor khi cần kiểm soát nơi chạy hàm kết hợp. Dùng thenCompose cho dependency bất đồng bộ nối tiếp và allOf khi cần barrier nhiều future. Luôn kiểm thử cả hai thứ tự hoàn tất và failure của từng nhánh.
