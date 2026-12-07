# Tách nhánh xử lý song song rồi kết hợp bằng CompletableFuture

## 1. Mục tiêu dự án

Trong dự án này, bạn xây dựng một pipeline xử lý yêu cầu đặt hàng. Một yêu cầu đầu vào được tách thành ba nhánh độc lập:

1. Lấy hồ sơ khách hàng và mức chiết khấu.
2. Kiểm tra số lượng tồn kho.
3. Lấy đơn giá sản phẩm.

Ba nhánh có thể chạy đồng thời vì chúng không phụ thuộc kết quả của nhau. Khi dữ liệu của cả ba nhánh đã sẵn sàng, pipeline kết hợp chúng để đưa ra quyết định chấp nhận đơn, từ chối khách hàng hoặc báo hết hàng.

Bạn sẽ thực hành:

- Biểu diễn fan-out/fan-in bằng CompletableFuture.
- Chạy tác vụ bất đồng bộ trên ExecutorService riêng.
- Kết hợp kết quả có kiểu bằng thenCombine.
- Đồng bộ nhiều nhánh bằng allOf khi cần một completion barrier.
- Xử lý exception, timeout và vòng đời executor.
- Kiểm tra rằng nhánh độc lập thực sự có thể chạy song song.

## 2. Bài toán và yêu cầu nghiệp vụ

Một hệ thống checkout nhận yêu cầu gồm order ID, customer ID, SKU và quantity. Trước khi xác nhận đơn, hệ thống cần lấy ba thông tin độc lập.

| Nhánh | Input | Output | Công việc mô phỏng |
| --- | --- | --- | --- |
| Customer | customer ID | trạng thái tài khoản, discount | Gọi customer service. |
| Inventory | SKU, quantity | số lượng còn lại | Gọi inventory service. |
| Pricing | SKU | đơn giá | Gọi pricing service. |

Quy tắc quyết định:

- Khách hàng không hoạt động: REJECTED.
- Tồn kho nhỏ hơn số lượng yêu cầu: OUT_OF_STOCK.
- Các điều kiện còn lại: ACCEPTED và tính tổng tiền sau chiết khấu.

Giả sử khách hàng mẫu được hưởng chiết khấu 10%, đơn giá là 125.000,00 và quantity bằng 2. Tổng trước chiết khấu là 250.000,00; tổng sau chiết khấu là 225.000,00.

## 3. Dataflow graph

```mermaid
flowchart LR
    R["OrderRequest"] --> F{"Fan-out"}
    F --> C["Customer service"]
    F --> I["Inventory service"]
    F --> P["Pricing service"]
    C --> J["Join results"]
    I --> J
    P --> J
    J --> D["Decision / calculate total"]
    D --> O["OrderDecision"]
```

Đây là graph fan-out/fan-in:

- Fan-out tạo ba nhánh từ cùng một OrderRequest.
- Mỗi nhánh thực hiện công việc độc lập và trả về một CompletableFuture có kiểu riêng.
- Fan-in chờ các dependency cần thiết rồi kết hợp kết quả.
- Decision node chỉ chạy khi đủ ba kết quả thành công.

Không cần chạy ba nhánh lần lượt. Nếu gọi từng service bằng lệnh đồng bộ rồi mới bắt đầu nhánh kế tiếp, tổng latency gần bằng tổng thời gian của ba nhánh. Khi chạy song song, thời gian chờ lý tưởng gần bằng nhánh chậm nhất, cộng overhead lập lịch và kết hợp.

## 4. Thiết kế dữ liệu

Các record sau biểu diễn input và kết quả của từng nhánh:

```java
record OrderRequest(
        String orderId,
        String customerId,
        String sku,
        int quantity) {}

record CustomerProfile(
        String customerId,
        boolean active,
        int discountPercent) {}

record StockLevel(
        String sku,
        int available) {}

record PriceQuote(
        String sku,
        BigDecimal unitPrice) {}

record CustomerAndStock(
        CustomerProfile customer,
        StockLevel stock) {}

record OrderDecision(
        String orderId,
        String status,
        BigDecimal total,
        String reason) {}
```

CustomerAndStock là dữ liệu trung gian để ghép hai nhánh đầu trước khi kết hợp báo giá. Các record giúp compiler kiểm tra kiểu dữ liệu ở từng cạnh của graph.

## 5. Chuẩn bị môi trường

Yêu cầu:

- JDK 17 trở lên.
- Một terminal có javac và java trong PATH.
- Không cần database, broker hoặc dịch vụ bên ngoài; các service được mô phỏng trong chương trình.

Tạo file tên ParallelOrderPipeline.java và đặt toàn bộ mã ở phần tiếp theo vào file đó. Các record và method được khai báo bên trong class để có thể biên dịch bằng một lệnh.

## 6. Triển khai pipeline hoàn chỉnh

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.function.Supplier;

public final class ParallelOrderPipeline {
    record OrderRequest(
            String orderId,
            String customerId,
            String sku,
            int quantity) {
        OrderRequest {
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                        "quantity must be positive");
            }
        }
    }

    record CustomerProfile(
            String customerId,
            boolean active,
            int discountPercent) {}

    record StockLevel(String sku, int available) {}

    record PriceQuote(String sku, BigDecimal unitPrice) {}

    record CustomerAndStock(
            CustomerProfile customer,
            StockLevel stock) {}

    record OrderDecision(
            String orderId,
            String status,
            BigDecimal total,
            String reason) {}

    public static void main(String[] args) throws Exception {
        OrderRequest request = new OrderRequest(
                "order-42",
                "premium-42",
                "SKU-42",
                2);

        ExecutorService ioExecutor =
                Executors.newFixedThreadPool(3);
        long startedAt = System.nanoTime();

        try {
            // Fan-out: submit all independent branches first.
            CompletableFuture<CustomerProfile> customerFuture =
                    CompletableFuture.supplyAsync(
                            () -> simulateIo(
                                    "customer",
                                    350,
                                    () -> fetchCustomer(request.customerId())),
                            ioExecutor);

            CompletableFuture<StockLevel> stockFuture =
                    CompletableFuture.supplyAsync(
                            () -> simulateIo(
                                    "inventory",
                                    500,
                                    () -> fetchStock(request.sku())),
                            ioExecutor);

            CompletableFuture<PriceQuote> priceFuture =
                    CompletableFuture.supplyAsync(
                            () -> simulateIo(
                                    "pricing",
                                    400,
                                    () -> fetchPrice(request.sku())),
                            ioExecutor);

            // Fan-in: combine typed results without blocking a worker.
            CompletableFuture<OrderDecision> decisionFuture =
                    combine(request,
                            customerFuture,
                            stockFuture,
                            priceFuture);

            try {
                OrderDecision decision =
                        decisionFuture.get(2, TimeUnit.SECONDS);
                long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - startedAt);
                System.out.println("Decision: " + decision);
                System.out.println(
                        "Elapsed time: " + elapsedMillis + " ms");
            } catch (TimeoutException timeout) {
                customerFuture.cancel(true);
                stockFuture.cancel(true);
                priceFuture.cancel(true);
                decisionFuture.cancel(true);
                throw new IllegalStateException(
                        "Checkout exceeded its deadline", timeout);
            } catch (ExecutionException failure) {
                throw new IllegalStateException(
                        "One or more checkout branches failed",
                        unwrap(failure.getCause()));
            }
        } finally {
            ioExecutor.shutdown();
            try {
                if (!ioExecutor.awaitTermination(2, TimeUnit.SECONDS)) {
                    ioExecutor.shutdownNow();
                }
            } catch (InterruptedException interrupted) {
                ioExecutor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }

    static CompletableFuture<OrderDecision> combine(
            OrderRequest request,
            CompletableFuture<CustomerProfile> customerFuture,
            CompletableFuture<StockLevel> stockFuture,
            CompletableFuture<PriceQuote> priceFuture) {
        return customerFuture
                .thenCombine(stockFuture, CustomerAndStock::new)
                .thenCombine(
                        priceFuture,
                        (customerAndStock, price) -> decide(
                                request,
                                customerAndStock.customer(),
                                customerAndStock.stock(),
                                price));
    }

    private static CustomerProfile fetchCustomer(String customerId) {
        boolean active = !"inactive".equalsIgnoreCase(customerId);
        int discount = customerId.startsWith("premium") ? 10 : 0;
        return new CustomerProfile(customerId, active, discount);
    }

    private static StockLevel fetchStock(String sku) {
        int available = "LOW".equalsIgnoreCase(sku) ? 1 : 8;
        return new StockLevel(sku, available);
    }

    private static PriceQuote fetchPrice(String sku) {
        if ("FAIL".equalsIgnoreCase(sku)) {
            throw new IllegalStateException(
                    "Pricing service is unavailable");
        }
        return new PriceQuote(sku, new BigDecimal("125000.00"));
    }

    private static OrderDecision decide(
            OrderRequest request,
            CustomerProfile customer,
            StockLevel stock,
            PriceQuote price) {
        if (!customer.active()) {
            return new OrderDecision(
                    request.orderId(),
                    "REJECTED",
                    BigDecimal.ZERO,
                    "Customer account is inactive");
        }

        if (stock.available() < request.quantity()) {
            return new OrderDecision(
                    request.orderId(),
                    "OUT_OF_STOCK",
                    BigDecimal.ZERO,
                    "Insufficient inventory");
        }

        BigDecimal subtotal = price.unitPrice()
                .multiply(BigDecimal.valueOf(request.quantity()));
        BigDecimal discount = subtotal
                .multiply(BigDecimal.valueOf(customer.discountPercent()))
                .divide(BigDecimal.valueOf(100), 2, RoundingMode.HALF_UP);
        BigDecimal total = subtotal.subtract(discount)
                .setScale(2, RoundingMode.HALF_UP);

        return new OrderDecision(
                request.orderId(),
                "ACCEPTED",
                total,
                "Customer eligible and stock available");
    }

    private static <T> T simulateIo(
            String branch,
            long delayMillis,
            Supplier<T> action) {
        System.out.printf(
                "[%s] started on %s%n",
                branch,
                Thread.currentThread().getName());
        try {
            // Simulates remote I/O latency for this exercise only.
            TimeUnit.MILLISECONDS.sleep(delayMillis);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new CompletionException(interrupted);
        }

        T result = action.get();
        System.out.printf("[%s] completed%n", branch);
        return result;
    }

    private static Throwable unwrap(Throwable failure) {
        Throwable current = failure;
        while ((current instanceof CompletionException
                || current instanceof ExecutionException)
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }
}
```

### 6.1. Chạy chương trình

Mở terminal tại thư mục chứa file:

```bash
javac ParallelOrderPipeline.java
java ParallelOrderPipeline
```

Kết quả quyết định mong đợi:

```text
Decision: OrderDecision[orderId=order-42, status=ACCEPTED, total=225000.00, reason=Customer eligible and stock available]
```

Các dòng log started/completed có thể xuất hiện theo thứ tự khác nhau giữa các lần chạy. Đó là hành vi bình thường của các nhánh độc lập được lập lịch song song.

## 7. Phân tích fan-out

Mỗi lần gọi supplyAsync sẽ tạo một tác vụ bất đồng bộ:

```java
CompletableFuture<CustomerProfile> customerFuture =
        CompletableFuture.supplyAsync(
                () -> fetchCustomer(request.customerId()),
                ioExecutor);
```

Tương tự, inventory và pricing được submit ngay sau đó. Vì cả ba lời gọi dùng cùng fixed thread pool có ba worker, chúng có thể chạy đồng thời.

Những điểm cần chú ý:

- supplyAsync trả về ngay một CompletableFuture đại diện cho kết quả tương lai.
- Executor chỉ định nơi chạy supplier; không phụ thuộc common pool mặc định.
- Ba future có kiểu khác nhau, phản ánh contract của từng service.
- Không gọi get/join ngay sau mỗi lần submit, vì như vậy sẽ biến fan-out thành chuỗi chờ tuần tự.

### 7.1. Vì sao dùng executor riêng?

Các nhánh trong ví dụ mô phỏng I/O. Executor riêng giúp kiểm soát số tác vụ đồng thời và tránh trộn workload này với các tác vụ khác dùng ForkJoinPool.commonPool().

Trong ứng dụng thật, chọn kích thước pool dựa trên giới hạn kết nối, concurrency của downstream, throughput và memory. Pool quá lớn có thể làm dịch vụ phụ thuộc quá tải.

### 7.2. Không chặn worker để chờ future khác

Tránh viết:

```java
CompletableFuture.supplyAsync(() -> {
    CustomerProfile customer = customerFuture.join();
    StockLevel stock = stockFuture.join();
    return buildResult(customer, stock);
}, ioExecutor);
```

Nếu các task chờ nhau trong một pool nhỏ, worker có thể bị chiếm hết bởi tác vụ đang block, làm task cần thiết không có thread để chạy. Dùng thenCombine để khai báo dependency thay vì block worker.

## 8. Phân tích fan-in bằng thenCombine

Phần kết hợp:

```java
customerFuture
        .thenCombine(stockFuture, CustomerAndStock::new)
        .thenCombine(priceFuture, (partial, price) ->
                decide(request,
                        partial.customer(),
                        partial.stock(),
                        price));
```

thenCombine nhận hai future và một hàm kết hợp. Hàm chỉ chạy khi cả hai future hoàn tất thành công. Kết quả của lần kết hợp đầu là CustomerAndStock; lần kế tiếp ghép dữ liệu đó với PriceQuote.

Ưu điểm:

- Không cần tự quản lý callback lồng nhau.
- Không block thread để chờ dependency.
- Kiểu dữ liệu đầu vào/đầu ra được compiler kiểm tra.
- Graph dependency thể hiện rõ trong code.

### 8.1. thenCombine và thenCombineAsync

thenCombine có thể chạy hàm kết hợp trên thread hoàn tất một trong các future. Nếu hàm kết hợp nặng CPU hoặc cần executor riêng, dùng thenCombineAsync với executor phù hợp.

Không nên đưa phép tính CPU nặng vào I/O worker nếu điều đó làm worker không thể nhận thêm request I/O.

### 8.2. Kết quả không có thứ tự hoàn tất cố định

Pricing có thể hoàn tất trước customer; inventory có thể hoàn tất sau cùng. thenCombine không yêu cầu một thứ tự hoàn tất cố định. Nó chỉ bảo đảm hàm kết hợp nhận đủ kết quả thành công.

## 9. Cách kết hợp khác: allOf

Khi có nhiều future, CompletableFuture.allOf tạo một completion barrier:

```java
CompletableFuture<Void> allBranches =
        CompletableFuture.allOf(
                customerFuture,
                stockFuture,
                priceFuture);

CompletableFuture<OrderDecision> decision =
        allBranches.thenApply(ignored ->
                decide(
                        request,
                        customerFuture.join(),
                        stockFuture.join(),
                        priceFuture.join()));
```

allOf trả về CompletableFuture<Void>, không tự tạo collection kết quả. Sau khi allBranches hoàn tất bình thường, các future đầu vào đã hoàn tất nên join trong continuation không phải chờ thêm.

### 9.1. Khi nào dùng allOf?

- Có nhiều nhánh độc lập và cần một barrier trước bước tiếp theo.
- Muốn xử lý một nhóm future như một đơn vị hoàn tất.
- Có thể giữ danh sách future đầu vào để đọc từng kết quả theo kiểu tương ứng.

### 9.2. Khi nào dùng thenCombine?

- Muốn biểu diễn rõ phép ghép hai kết quả có kiểu.
- Muốn tạo pipeline kết hợp theo từng bước.
- Muốn tránh đọc kết quả qua join trong continuation.

### 9.3. allOf không phải fail-fast cancellation

Nếu một nhánh lỗi, allOf hoàn tất exceptional khi các future thành phần đã hoàn tất. Nó không tự hủy mọi nhánh còn lại. Nếu cần dừng sớm, phải thiết kế cancellation và timeout ở cấp ứng dụng, đồng thời cấu hình timeout cho từng client I/O.

## 10. Xử lý lỗi của từng nhánh

Một nhánh có thể lỗi do timeout, lỗi mạng, dữ liệu không hợp lệ hoặc dịch vụ phụ thuộc không sẵn sàng.

Trong ví dụ, pricing branch ném IllegalStateException khi SKU là FAIL. Khi một future đầu vào hoàn tất exceptional, future kết hợp cũng hoàn tất exceptional và decide không chạy.

Có ba chiến lược phổ biến:

| Chiến lược | Khi phù hợp | Ví dụ |
| --- | --- | --- |
| Fail fast | Mọi nhánh đều bắt buộc. | Không thể tính đơn nếu không có giá. |
| Fallback | Có giá trị thay thế an toàn. | Dùng cấu hình cache có giới hạn tuổi. |
| Partial result | Nghiệp vụ cho phép thiếu một phần dữ liệu. | Hiển thị sản phẩm dù chưa có gợi ý. |

Không dùng fallback giả tạo cho dữ liệu bắt buộc. Ví dụ không nên coi lỗi lấy giá là đơn giá bằng 0 rồi chấp nhận đơn.

### 10.1. exceptionally

exceptionally chuyển lỗi thành một giá trị thay thế:

```java
CompletableFuture<PriceQuote> safePrice =
        priceFuture.exceptionally(error -> {
            throw new CompletionException(
                    new IllegalStateException(
                            "Price is required", unwrap(error)));
        });
```

Đoạn này giữ lỗi ở trạng thái exceptional. Nếu có fallback thật, hàm có thể trả giá trị fallback đã được nghiệp vụ phê duyệt.

### 10.2. handle

handle nhận cả kết quả và exception, thích hợp khi muốn chuyển thành một kiểu outcome:

```java
CompletableFuture<String> status =
        priceFuture.handle((quote, error) -> {
            if (error != null) {
                return "PRICE_UNAVAILABLE";
            }
            return "PRICE_READY";
        });
```

Sau handle, future hoàn tất bình thường với status. Điều này có nghĩa lỗi đã được chuyển thành dữ liệu; bước sau phải chủ động quyết định có tiếp tục hay không.

### 10.3. whenComplete

whenComplete phù hợp cho logging/metrics/audit vì quan sát kết quả mà không chủ đích chuyển lỗi thành fallback. Không ghi toàn bộ payload hoặc secret vào log.

## 11. Timeout và cancellation

Ví dụ gọi get với timeout:

```java
OrderDecision decision =
        decisionFuture.get(2, TimeUnit.SECONDS);
```

Đây là giới hạn thời gian caller chờ kết quả. Nếu hết thời gian, get ném TimeoutException. Nó không tự cấu hình connect/read timeout cho HTTP client hoặc database driver.

### 11.1. Cancellation là best effort

cancel(true) trên CompletableFuture không bảo đảm luôn ngắt được I/O đang chạy. Tác vụ thực tế cần timeout riêng tại HTTP/database client, cancellation token hoặc API hỗ trợ hủy request.

### 11.2. Chọn timeout theo dependency

Timeout tổng của pipeline cần lớn hơn hoặc bằng ngân sách hợp lý cho các nhánh và bước kết hợp. Mỗi nhánh cũng nên có deadline riêng để không giữ tài nguyên quá lâu.

### 11.3. Không retry vô hạn

Retry cần giới hạn số lần, backoff có jitter và phân loại lỗi retryable/non-retryable. Retry toàn bộ graph có thể gọi lại những nhánh đã thành công; cân nhắc retry riêng nhánh lỗi nếu tính idempotent và contract cho phép.

## 12. Quản lý executor

Executor là tài nguyên của ứng dụng và cần vòng đời rõ ràng:

- Tạo ở scope phù hợp, không tạo một pool mới cho mỗi record.
- Chọn thread count theo giới hạn downstream và workload.
- Dùng queue có giới hạn nếu cần bảo vệ memory.
- Theo dõi active thread, queue depth và rejected task.
- Gọi shutdown khi không nhận thêm task.
- Dùng shutdownNow như biện pháp dừng bổ sung, không coi nó là bảo đảm mọi I/O đã dừng.

Trong service chạy lâu dài, executor thường được quản lý bởi application lifecycle hoặc dependency injection container thay vì tạo và đóng trong mỗi request.

## 13. Kiểm tra kết quả và các tình huống

Thay đổi input trong main hoặc tạo test cho các trường hợp:

| Trường hợp | Input gợi ý | Kết quả mong đợi |
| --- | --- | --- |
| Thành công | premium-42, SKU-42, quantity 2 | ACCEPTED, total 225000.00. |
| Không có chiết khấu | customer thường | ACCEPTED, total 250000.00. |
| Khách không hoạt động | customerId = inactive | REJECTED. |
| Thiếu hàng | SKU = LOW, quantity 2 | OUT_OF_STOCK. |
| Nhánh giá lỗi | SKU = FAIL | Pipeline exceptional. |
| Timeout | Tăng delay nhánh vượt 2 giây | TimeoutException. |
| Quantity không hợp lệ | quantity = 0 | IllegalArgumentException ngay khi tạo request. |

Các nhánh có thể log theo thứ tự bất kỳ. Test không nên assert một nhánh luôn hoàn tất trước nhánh khác nếu contract không yêu cầu.

## 14. Kiểm thử fan-in với future đã hoàn tất

Có thể kiểm tra logic kết hợp mà không cần network hoặc thời gian chờ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.math.BigDecimal;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import org.junit.jupiter.api.Test;

class ParallelOrderPipelineTest {
    @Test
    void combinesThreeSuccessfulBranches() {
        var request = new ParallelOrderPipeline.OrderRequest(
                "order-test", "premium-test", "SKU-42", 2);
        var customer = CompletableFuture.completedFuture(
                new ParallelOrderPipeline.CustomerProfile(
                        "premium-test", true, 10));
        var stock = CompletableFuture.completedFuture(
                new ParallelOrderPipeline.StockLevel("SKU-42", 8));
        var price = CompletableFuture.completedFuture(
                new ParallelOrderPipeline.PriceQuote(
                        "SKU-42", new BigDecimal("125000.00")));

        var result = ParallelOrderPipeline.combine(
                request, customer, stock, price).join();

        assertEquals("ACCEPTED", result.status());
        assertEquals(new BigDecimal("225000.00"), result.total());
    }

    @Test
    void propagatesRequiredBranchFailure() {
        var request = new ParallelOrderPipeline.OrderRequest(
                "order-test", "premium-test", "SKU-42", 2);
        var customer = CompletableFuture.completedFuture(
                new ParallelOrderPipeline.CustomerProfile(
                        "premium-test", true, 10));
        var stock = CompletableFuture.completedFuture(
                new ParallelOrderPipeline.StockLevel("SKU-42", 8));
        var price = CompletableFuture
                .<ParallelOrderPipeline.PriceQuote>failedFuture(
                        new IllegalStateException("pricing unavailable"));

        var result = ParallelOrderPipeline.combine(
                request, customer, stock, price);

        assertThrows(CompletionException.class, result::join);
    }
}
```

Đây là test logic fan-in. Để kiểm tra scheduler, executor, timeout và client integration, cần thêm test riêng với executor và dependency giả lập có thể điều khiển.

## 15. Bài tập mở rộng

### Bài 1 — Thêm nhánh kiểm tra rủi ro

Thêm RiskAssessmentFuture trả về risk score. Chỉ chấp nhận đơn khi risk score dưới ngưỡng.

Yêu cầu:

- Nhánh risk chạy song song với customer, inventory và pricing.
- Kết quả chỉ được tạo khi cả bốn nhánh bắt buộc hoàn tất.
- Thêm test cho risk score vượt ngưỡng.

### Bài 2 — Tách executor I/O và CPU

Tạo một executor cho I/O và một executor cho phép tính CPU nặng. Dùng thenCombineAsync hoặc thenApplyAsync với CPU executor cho bước tính toán.

Đo queue depth và thời gian hoàn tất để so sánh.

### Bài 3 — Thêm fallback có kiểm soát

Cho phép dùng cached price khi pricing service lỗi, nhưng chỉ khi cache entry còn trong TTL. Kết quả phải ghi rõ source của giá là LIVE hay CACHE.

Không dùng giá cache hết hạn để tự động chấp nhận đơn.

### Bài 4 — Deadline theo nhánh

Đặt timeout riêng cho customer, inventory và pricing. Khi một nhánh hết hạn, trả lỗi có tên dependency để vận hành biết nhánh nào gặp vấn đề.

### Bài 5 — Partial result

Tạo endpoint chỉ hiển thị thông tin sản phẩm và tồn kho. Nếu customer service lỗi, kết quả vẫn có thể trả về ở chế độ preview; không cho phép tạo đơn cuối.

## 16. Tiêu chí nghiệm thu

- [ ] Một OrderRequest được fan-out thành ba future độc lập.
- [ ] Cả ba nhánh được submit trước khi chờ kết quả.
- [ ] Các nhánh chạy trên executor được chỉ định.
- [ ] Kết quả được kết hợp bằng thenCombine hoặc allOf.
- [ ] Không gọi get/join để block giữa các nhánh trước fan-in.
- [ ] Quy tắc customer, stock và price cho kết quả đúng.
- [ ] Lỗi ở nhánh bắt buộc được truyền tới future kết hợp.
- [ ] Caller có timeout tổng và có xử lý timeout.
- [ ] Executor được shutdown đúng vòng đời.
- [ ] Test không phụ thuộc thứ tự hoàn tất tình cờ.
- [ ] Người đọc có thể biên dịch và chạy ví dụ bằng JDK 17.

## 17. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Gọi get ngay sau mỗi supplyAsync | Các nhánh bị chạy tuần tự. | Submit tất cả trước, kết hợp sau. |
| Dùng common pool cho I/O blocking | Có thể làm cạn worker dùng chung. | Dùng executor phù hợp và có giới hạn. |
| Dùng join bên trong worker để chờ nhánh khác | Có thể gây thread starvation. | Dùng thenCombine/thenCompose. |
| Nhầm thenApply với thenCompose | Tạo future lồng nhau. | Dùng thenCompose khi callback trả về CompletableFuture. |
| Nghĩ allOf tự thu thập kết quả | Không có collection kết quả. | Giữ từng future và đọc sau barrier. |
| Nghĩ allOf tự hủy nhánh lỗi | Các nhánh khác vẫn có thể chạy. | Thiết kế cancellation/timeout riêng. |
| Nuốt exception bằng fallback tùy tiện | Tạo quyết định nghiệp vụ sai. | Chỉ fallback theo policy được duyệt. |
| Không đặt timeout cho I/O thật | Task có thể treo và chiếm worker. | Cấu hình timeout tại client. |
| Tạo executor cho từng record | Tốn thread và khó quản lý. | Quản lý pool theo application lifecycle. |
| Đóng executor quá sớm | Task chưa chạy bị từ chối. | Đóng sau khi pipeline hoàn tất hoặc khi service shutdown. |

## 18. Tổng kết dự án

Dự án đã mô hình hóa một dataflow fan-out/fan-in bằng CompletableFuture. Ba nhánh độc lập được submit đồng thời, mỗi nhánh trả về kiểu dữ liệu riêng và bước quyết định chỉ chạy khi các dependency bắt buộc hoàn tất.

thenCombine phù hợp khi muốn ghép các kết quả có kiểu mà không block thread. allOf hữu ích như completion barrier cho nhiều future, nhưng không tự thu thập kết quả hoặc hủy các nhánh. Executor, timeout, exception propagation và cancellation cần được thiết kế như một phần của pipeline.

Khi áp dụng vào hệ thống thật, thay phần mô phỏng I/O bằng HTTP/database client có timeout riêng, dùng executor được quản lý theo vòng đời ứng dụng và kiểm thử các nhánh lỗi/timeout/fallback. Đừng dựa vào thứ tự log để kết luận thứ tự hoàn tất cố định.
