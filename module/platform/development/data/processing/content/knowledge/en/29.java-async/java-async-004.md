# Ghép công đoạn phụ thuộc bằng `CompletableFuture`

## 1. Vì sao cần ghép các công đoạn phụ thuộc?

Trong một pipeline xử lý dữ liệu, nhiều thao tác chỉ có thể bắt đầu khi công đoạn trước tạo ra kết quả. Ví dụ, hệ thống nhận mã sự kiện đơn hàng rồi:

1. Đọc sự kiện theo `eventId`.
2. Chuẩn hóa dữ liệu trong sự kiện.
3. Dùng `customerId` vừa đọc được để tải thông tin khách hàng.
4. Ghép dữ liệu khách hàng vào sự kiện đã chuẩn hóa.
5. Ghi kết quả vào kho dữ liệu và trả biên nhận.

Bước 3 **phụ thuộc vào kết quả bước 1–2**; bước 5 **phụ thuộc vào kết quả bước 3–4**. Nếu dùng lời gọi đồng bộ theo chuỗi, một luồng phải chờ từng tác vụ I/O hoàn tất. `CompletableFuture` cho phép mô tả quan hệ phụ thuộc bằng các *completion stage*: công đoạn sau chỉ được kích hoạt khi kết quả cần thiết đã sẵn sàng, trong khi luồng gọi có thể tiếp tục công việc khác.

Bài này thuộc chương **Java bất đồng bộ** của module **DATA_PROCESSING**. Ta tập trung vào cách phối hợp Java Collections, Stream API và công đoạn I/O khi thiết kế pipeline chuẩn hóa, biến đổi, join, tổng hợp dữ liệu; đồng thời nhận diện các vấn đề lỗi, tải và trạng thái có thể phát sinh trong xử lý bất đồng bộ.

```mermaid
flowchart LR
    A["readEventAsync(eventId)"] --> B["thenApply: chuẩn hóa"]
    B --> C["thenCompose: tải khách hàng theo customerId"]
    C --> D["thenApply: ghép dữ liệu"]
    D --> E["thenCompose: ghi kết quả"]
    E --> F["CompletableFuture<SaveResult>"]
```

Điểm quan trọng: **bất đồng bộ không có nghĩa là mọi bước chạy song song**. Với phụ thuộc dữ liệu như sơ đồ trên, thứ tự logic vẫn được bảo đảm; lợi ích chính là không phải chặn luồng gọi để chờ kết quả từng bước.

## 2. Mô hình `CompletableFuture<T>` và các phép ghép

`CompletableFuture<T>` đại diện cho một phép tính có thể hoàn thành trong tương lai với giá trị kiểu `T`, hoặc hoàn thành lỗi. Một phương thức ghép thường **trả về một future mới**; việc gọi phương thức ghép không tự động đợi tác vụ hoàn tất.

| Phương thức | Hàm được truyền vào | Future thu được | Khi nên dùng |
| --- | --- | --- | --- |
| `thenApply(fn)` | `T -> U` | `CompletableFuture<U>` | Biến đổi giá trị đã có: chuẩn hóa, lọc, tính toán |
| `thenCompose(fn)` | `T -> CompletionStage<U>` | `CompletableFuture<U>` | Kết quả bước trước quyết định **tác vụ bất đồng bộ tiếp theo** |
| `thenAccept(consumer)` | `T -> void` | `CompletableFuture<Void>` | Thực hiện tác động phụ khi đã có giá trị |
| `thenRun(action)` | `() -> void` | `CompletableFuture<Void>` | Chạy việc tiếp theo không cần giá trị trước |
| `thenCombine(other, fn)` | `(T, U) -> R` | `CompletableFuture<R>` | Kết hợp hai nhánh độc lập đã hoàn tất |
| `whenComplete(action)` | `(T, Throwable) -> void` | `CompletableFuture<T>` | Quan sát kết quả/lỗi, ghi log hoặc metric |
| `exceptionally(fn)` | `Throwable -> T` | `CompletableFuture<T>` | Phục hồi từ lỗi bằng giá trị dự phòng |

### Phân biệt `thenApply` và `thenCompose`

Giả sử `fetchOrderAsync(orderId)` trả về `CompletableFuture<Order>`, còn `loadCustomerAsync(customerId)` trả về `CompletableFuture<Customer>`.

```java
CompletableFuture<Order> orderFuture = fetchOrderAsync(orderId);

// Sai hình dạng dữ liệu mong muốn: future nằm trong future.
CompletableFuture<CompletableFuture<Customer>> nested =
    orderFuture.thenApply(order ->
        loadCustomerAsync(order.customerId()));

// Đúng: ghép thành một chuỗi phụ thuộc phẳng.
CompletableFuture<Customer> customerFuture =
    orderFuture.thenCompose(order ->
        loadCustomerAsync(order.customerId()));
```

Trong ví dụ này, `thenApply` chỉ biến giá trị `Order` thành **một đối tượng future**; nó không tự “mở” future bên trong. `thenCompose` nhận công đoạn bất đồng bộ mới rồi **làm phẳng** quan hệ `CompletionStage<CompletionStage<T>>` thành một future đại diện cho kết quả cuối. Cách này tương tự `flatMap` trên các cấu trúc chứa giá trị.

Quy tắc dùng nhanh:

- Nếu lambda trả về **giá trị thường** `U`, dùng `thenApply`.
- Nếu lambda trả về **`CompletionStage<U>`** vì phải gọi thêm API bất đồng bộ, dùng `thenCompose`.
- Nếu hai kết quả **không phụ thuộc lẫn nhau**, cân nhắc `thenCombine` thay vì nối tuần tự.

## 3. Ví dụ hoàn chỉnh: đọc → chuẩn hóa → join → ghi

Đoạn sau chạy độc lập trên **Java 17+**. Các hàm `readEventAsync`, `loadCustomerAsync`, `saveAsync` giả lập I/O bằng `sleep` để nhìn rõ luồng xử lý; trong ứng dụng thực, chúng sẽ gọi cơ sở dữ liệu, dịch vụ HTTP hoặc broker tương ứng.

```java
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class DependentPipeline {
    record RawEvent(String eventId, String customerId, String value) {}
    record NormalizedEvent(String eventId, String customerId, String value) {}
    record Customer(String id, String group) {}
    record EnrichedEvent(String eventId, String value, String customerGroup) {}
    record SaveResult(String eventId, boolean saved) {}

    static CompletableFuture<RawEvent> readEventAsync(
            String eventId, Executor ioExecutor) {
        return CompletableFuture.supplyAsync(() -> {
            simulateIo();
            return new RawEvent(eventId, "CUS-07", "  shipped  ");
        }, ioExecutor);
    }

    static CompletableFuture<Customer> loadCustomerAsync(
            String customerId, Executor ioExecutor) {
        return CompletableFuture.supplyAsync(() -> {
            simulateIo();
            return new Customer(customerId, "VIP");
        }, ioExecutor);
    }

    static CompletableFuture<SaveResult> saveAsync(
            EnrichedEvent event, Executor ioExecutor) {
        return CompletableFuture.supplyAsync(() -> {
            simulateIo();
            System.out.println("Saved: " + event);
            return new SaveResult(event.eventId(), true);
        }, ioExecutor);
    }

    static CompletableFuture<SaveResult> process(
            String eventId, Executor ioExecutor) {
        return readEventAsync(eventId, ioExecutor)

            // T -> U: chuẩn hóa trực tiếp kết quả đã đọc.
            .thenApply(raw -> new NormalizedEvent(
                raw.eventId(),
                raw.customerId(),
                raw.value().trim().toUpperCase(Locale.ROOT)))

            // T -> CompletionStage<U>: chỉ biết customerId
            // sau khi đọc và chuẩn hóa sự kiện.
            .thenCompose(event ->
                loadCustomerAsync(event.customerId(), ioExecutor)
                    .thenApply(customer -> new EnrichedEvent(
                        event.eventId(),
                        event.value(),
                        customer.group())))

            // Ghi kết quả là một tác vụ I/O bất đồng bộ tiếp theo.
            .thenCompose(event -> saveAsync(event, ioExecutor));
    }

    static void simulateIo() {
        try {
            Thread.sleep(80);
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("I/O interrupted", error);
        }
    }

    public static void main(String[] args) {
        ExecutorService ioExecutor = Executors.newFixedThreadPool(4);
        try {
            CompletableFuture<SaveResult> pipeline =
                process("EV-101", ioExecutor);

            // Chỉ chặn tại ranh giới chương trình cần kết quả cuối.
            SaveResult result = pipeline
                .orTimeout(3, TimeUnit.SECONDS)
                .join();

            System.out.println("Result: " + result);
        } finally {
            ioExecutor.shutdown();
        }
    }
}
```

Với các hàm giả lập không lỗi, kết quả sẽ có dạng:

```text
Saved: EnrichedEvent[eventId=EV-101, value=SHIPPED, customerGroup=VIP]
Result: SaveResult[eventId=EV-101, saved=true]
```

Diễn giải từng đoạn:

1. `supplyAsync(..., ioExecutor)` đưa thao tác đọc sự kiện vào executor; hàm `process` trả về future gần như ngay lập tức.
2. `thenApply` tạo `NormalizedEvent` từ dữ liệu vừa đọc. Đây là phép biến đổi đồng bộ, nhẹ, dựa trên kết quả bước trước.
3. `thenCompose` chờ sự kiện đã chuẩn hóa rồi **khởi động** thao tác tải khách hàng bằng `customerId` của sự kiện đó.
4. `thenApply` bên trong nhánh tải khách hàng ghép thông tin khách hàng vào sự kiện; kết quả của `thenCompose` là `CompletableFuture<EnrichedEvent>`.
5. `thenCompose` cuối cùng chuyển dữ liệu đã join sang bước ghi và trả về `CompletableFuture<SaveResult>`.
6. `join()` chỉ xuất hiện ở `main`, nơi chương trình mẫu thực sự cần biên nhận cuối cùng. Trong web handler hoặc consumer bất đồng bộ, thường nên trả lại future cho tầng gọi thay vì `join`.

Nếu `readEventAsync` hoàn thành lỗi, các lambda `thenApply` và `thenCompose` kế tiếp sẽ không chạy theo luồng thành công; future cuối sẽ hoàn thành lỗi trừ khi có công đoạn phục hồi thích hợp.

## 4. Chọn luồng thực thi: `thenCompose` và `thenComposeAsync`

Các biến thể không có hậu tố `Async` như `thenApply`, `thenCompose` có thể chạy lambda trên luồng vừa hoàn thành công đoạn trước, hoặc luồng đang đăng ký công đoạn nếu kết quả đã sẵn sàng. Vì vậy **không được giả định một luồng cụ thể** khi viết callback.

Các biến thể `Async` đưa việc chạy callback qua executor:

```java
CompletableFuture<EnrichedEvent> enriched =
    readEventAsync("EV-101", ioExecutor)
        .thenApplyAsync(raw -> normalizeEvent(raw), cpuExecutor)
        .thenComposeAsync(
            event -> loadCustomerAsync(event.customerId(), ioExecutor)
                .thenApply(customer -> enrich(event, customer)),
            ioExecutor);
```

Đoạn trên chỉ minh họa cách chọn executor; các hàm `normalizeEvent` và `enrich` là phương thức nghiệp vụ do ứng dụng tự định nghĩa. `thenComposeAsync` sắp lịch **lambda tạo công đoạn phụ thuộc** trên executor đã chọn; nó không ép toàn bộ tác vụ bên trong future được trả về chạy trên cùng executor đó.

Có ba nguyên tắc thực tế:

- Phép biến đổi nhỏ, không blocking (ví dụ `trim`, gắn nhãn) thường dùng `thenApply`; không cần tạo thêm lần chuyển luồng.
- Tác vụ CPU nặng có thể dùng `thenApplyAsync(..., cpuExecutor)` với executor phù hợp để tránh chiếm luồng I/O.
- Tác vụ I/O blocking có thể được đưa vào `supplyAsync(..., ioExecutor)` với **pool giới hạn tài nguyên**. Dùng biến thể `Async` không biến lệnh JDBC hoặc `Thread.sleep` thành I/O không blocking; nó chỉ chuyển việc chờ sang một luồng khác. Nếu bỏ tham số executor, các phương thức bất đồng bộ mặc định thường dùng `ForkJoinPool.commonPool()`, vốn không phải lựa chọn mặc định tốt cho I/O blocking kéo dài.

`CompletableFuture` mô tả sự phối hợp bất đồng bộ; mức độ không blocking thực sự còn phụ thuộc vào API nền bên dưới.

## 5. Công đoạn phụ thuộc và các nhánh độc lập

Một pipeline có thể chứa cả hai dạng quan hệ:

- **Tuần tự vì phụ thuộc dữ liệu:** phải tải sự kiện mới biết `customerId` để tải khách hàng; dùng `thenCompose`.
- **Song song sau khi có dữ liệu chung:** sau khi có sự kiện, hai lời gọi lấy khách hàng và kiểm tra tồn kho không phụ thuộc nhau; khởi chạy cả hai rồi kết hợp bằng `thenCombine`.

```java
CompletableFuture<EnrichedEvent> enriched =
    readEventAsync(eventId, ioExecutor)
        .thenCompose(event -> {
            CompletableFuture<Customer> customerFuture =
                loadCustomerAsync(event.customerId(), ioExecutor);

            CompletableFuture<Inventory> inventoryFuture =
                loadInventoryAsync(event.eventId(), ioExecutor);

            return customerFuture.thenCombine(
                inventoryFuture,
                (customer, inventory) ->
                    enrich(event, customer, inventory));
        });
```

`Inventory`, `loadInventoryAsync` và `enrich` trong ví dụ này đại diện cho kiểu dữ liệu và hàm nghiệp vụ cần bổ sung. Lưu ý cả hai future được tạo **trước khi** gọi `thenCombine`, cho phép hai nhánh tiến hành đồng thời nếu executor và dịch vụ nguồn có đủ tài nguyên.

Nếu có nhiều future cùng kiểu, `CompletableFuture.allOf(f1, f2, ...)` tạo một rào chắn hoàn tất trả về `CompletableFuture<Void>`. Sau khi rào chắn hoàn thành thành công, có thể đọc kết quả từng future bằng `join()`. `allOf` **không** tự gom các giá trị thành `List<T>`; cần thực hiện phép thu thập riêng. Nếu một nhánh hoàn thành lỗi, future của `allOf` cũng hoàn thành lỗi.

Với khối lượng lớn, đừng khởi tạo hàng trăm nghìn future I/O cùng lúc chỉ vì có `allOf`. Pipeline cần giới hạn số tác vụ đang thực hiện, ví dụ theo batch có kích thước cố định hoặc semaphore, để tránh làm cạn pool, connection và bộ nhớ.

## 6. Xử lý lỗi trong chuỗi phụ thuộc

Lỗi có thể xảy ra khi đọc dữ liệu, biến đổi dữ liệu, tải khách hàng hoặc ghi kết quả. Future cuối cùng có thể hoàn thành bình thường hoặc đặc biệt (*exceptionally completed*).

### Quan sát lỗi mà vẫn giữ ý nghĩa kết quả

```java
CompletableFuture<SaveResult> observed =
    process("EV-101", ioExecutor)
        .whenComplete((result, error) -> {
            if (error != null) {
                System.err.println("Pipeline failed: " + error);
            } else {
                System.out.println("Saved " + result.eventId());
            }
        });
```

`whenComplete` phù hợp để log, ghi metric, giải phóng thông tin theo dõi. Nó **không phải** cơ chế phục hồi: nếu bước trước lỗi, future trả về cũng thường lỗi. Nếu bản thân callback của `whenComplete` ném lỗi, cách lỗi được phản ánh phụ thuộc vào trạng thái trước đó; vì thế hãy giữ callback quan sát đơn giản và an toàn.

### Phục hồi có chủ đích

```java
CompletableFuture<Customer> customer =
    loadCustomerAsync(customerId, ioExecutor)
        .exceptionally(error ->
            new Customer(customerId, "UNKNOWN"));
```

`exceptionally` chuyển lỗi thành giá trị dự phòng cùng kiểu. Chỉ dùng khi quy tắc nghiệp vụ cho phép, ví dụ chấp nhận nhãn khách hàng chưa xác định. **Không** gắn giá trị dự phòng `saved=true` vào lỗi ghi dữ liệu vì sẽ khiến hệ thống tưởng đã lưu thành công.

Để xử lý cả hai khả năng thành công/lỗi và trả về một giá trị mới, dùng `handle((value, error) -> ...)`. Nếu phục hồi phải gọi một dịch vụ bất đồng bộ khác, có thể dùng `exceptionallyCompose` (Java 12+).

Ở ranh giới đồng bộ, `join()` ném `CompletionException` khi future thất bại (hoặc `CancellationException` nếu bị hủy); `get()` có hợp đồng checked exception gồm `ExecutionException` và `InterruptedException`. Khi ghi log và phân loại lỗi, cần xem nguyên nhân bên trong thay vì chỉ dựa vào lớp wrapper.

### Timeout và retry

```java
CompletableFuture<SaveResult> bounded =
    process("EV-101", ioExecutor)
        .orTimeout(2, TimeUnit.SECONDS);
```

`orTimeout` (Java 9+) khiến **chính future được gọi** hoàn thành lỗi bằng `TimeoutException` nếu chưa xong trước thời hạn. Nó không bảo đảm tác vụ I/O đang chạy sẽ tự động dừng. `completeOnTimeout(fallback, timeout, unit)` cũng hoàn thành chính future đó nhưng bằng giá trị dự phòng; chỉ áp dụng khi fallback mang ý nghĩa nghiệp vụ đúng.

Khi retry, nên xác định lỗi nào tạm thời (mất kết nối, rate limit), giới hạn số lần thử, có backoff và theo dõi số attempt. Nếu công đoạn ghi có tác dụng phụ, hãy dùng **idempotency key** (ví dụ `eventId`) để việc gửi lại không tạo bản ghi trùng. Timeout của future không thay thế timeout tại JDBC/HTTP client.

## 7. Những lỗi thiết kế thường gặp

| Cách làm dễ gây lỗi | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| `thenApply(x -> callAsync(x))` khi muốn lấy kết quả từ `callAsync` | Tạo `CompletableFuture<CompletableFuture<T>>` | Dùng `thenCompose` để làm phẳng |
| `join()`/`get()` ngay trong lambda của một stage | Chặn luồng executor, dễ nghẽn hoặc deadlock khi pool nhỏ | Trả future từ lambda và ghép bằng `thenCompose` |
| Gọi `thenCompose` tuần tự với hai việc thực ra độc lập | Mất cơ hội chạy đồng thời | Khởi chạy hai future rồi `thenCombine`/`allOf` |
| Dùng `thenApplyAsync` cho mọi phép biến đổi nhỏ | Tăng chi phí chuyển tác vụ, giảm throughput | Chỉ tách executor khi có lý do về CPU/tài nguyên |
| Nuốt lỗi ghi dữ liệu bằng `exceptionally(x -> success)` | Báo thành công sai, khó đối soát | Phục hồi theo hợp đồng nghiệp vụ; truyền lỗi khi cần |
| Không đặt giới hạn concurrency hoặc timeout I/O | Cạn connection, queue dài, lỗi dây chuyền | Pool có giới hạn, backpressure, timeout tầng I/O |
| Tưởng `cancel(true)` luôn ngắt được I/O nền | Công việc vẫn có thể tiếp tục sau khi future bị hủy | Thiết kế hủy/timeout ở API nền, bảo đảm thao tác idempotent |

Đối với dữ liệu chia sẻ giữa các callback, nên ưu tiên record hoặc đối tượng bất biến. Không nên ghi đồng thời vào `ArrayList` hay `HashMap` dùng chung nếu chưa có đồng bộ phù hợp; `CompletableFuture` không tự làm các cấu trúc dữ liệu này thread-safe.

## 8. Kiểm chứng pipeline ở các tình huống quan trọng

Khi thử nghiệm pipeline, không chỉ kiểm tra trường hợp thành công:

1. **Đúng thứ tự phụ thuộc:** `loadCustomerAsync` chỉ được gọi sau khi đọc được `customerId`; `saveAsync` chỉ chạy khi đã ghép dữ liệu đầy đủ.
2. **Biến đổi đúng:** đầu vào `"  shipped  "` phải tạo `"SHIPPED"`, và kết quả join giữ nguyên `eventId`.
3. **Lỗi đọc:** đầu đọc hoàn thành lỗi thì không được ghi dữ liệu.
4. **Lỗi tải khách hàng:** future kết quả phải lỗi hoặc dùng fallback có chủ đích; không âm thầm mất sự kiện.
5. **Lỗi/timeout ghi:** không xuất biên nhận thành công sai; kiểm tra hành vi retry và khóa idempotency.
6. **Tải cao:** giới hạn số future cùng hoạt động, số kết nối và độ dài hàng đợi; quan sát latency, throughput, timeout rate.

Để tự luyện, hãy mở rộng `process` bằng hai nhánh độc lập: tải thông tin khách hàng và tải danh sách sản phẩm sau khi đọc đơn hàng. Dùng `thenCombine` để tạo bản ghi đã join, sau đó `thenCompose` để lưu; bổ sung kịch bản một nhánh lỗi và chứng minh bước ghi không chạy. Với xử lý theo lô, áp dụng quy tắc giới hạn các tác vụ đồng thời trước khi dùng `allOf`.

**Kết luận:** `thenApply` biến đổi một giá trị sẵn có; `thenCompose` nối một phép tính bất đồng bộ mới có đầu vào phụ thuộc công đoạn trước; `thenCombine` ghép hai nhánh có thể thực hiện độc lập. Kết hợp các phép này với kiểm soát executor, lỗi, timeout và giới hạn tải sẽ tạo thành pipeline dữ liệu dễ đọc, có thể mở rộng và kiểm chứng được.

