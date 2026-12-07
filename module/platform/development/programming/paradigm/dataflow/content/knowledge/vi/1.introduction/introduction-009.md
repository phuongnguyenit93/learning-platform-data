# Lộ trình học từ mô hình tính toán đến chương trình thực tế

## 1. Đích đến của lộ trình

**Dataflow Programming** (lập trình theo luồng dữ liệu) mô tả chương trình bằng **các phép tính** và **quan hệ phụ thuộc dữ liệu** giữa chúng. Một phép tính có thể thực thi khi các đầu vào cần thiết đã sẵn sàng; các phép tính độc lập có cơ hội chạy đồng thời. Nhờ đó, ta có thể đi từ mô hình toán học dạng đồ thị đến pipeline xử lý bất đồng bộ, luồng dữ liệu liên tục và hệ thống phân tán.

Đây là lộ trình nhập môn cho người đã biết biến, hàm, kiểu dữ liệu và cách viết một chương trình tuần tự. Mục tiêu không phải học thuộc một thư viện, mà là biết **biến yêu cầu nghiệp vụ thành đồ thị phụ thuộc có thể thực thi, kiểm chứng và vận hành**. Trong phạm vi module này, người học sẽ lần lượt thiết kế pipeline, ghép nhánh, lập lịch, điều tiết tốc độ bằng backpressure, tổ chức xử lý phân tán và hiện thực bằng Java `CompletableFuture` hoặc giao thức Reactive Streams.

Sau bài này, bạn cần trả lời được:

1. Dữ liệu nào kích hoạt một tác vụ và tác vụ nào đang chờ tác vụ khác?
2. Nhánh nào có thể chạy song song, nhánh nào cần đồng bộ kết quả?
3. Khi tải tăng, hệ thống giới hạn số việc đang thực thi và dữ liệu đang chờ ra sao?
4. Khi một nhánh lỗi, chậm, bị hủy hoặc được chạy lại, kết quả cuối có còn đúng không?
5. Cần quan sát và kiểm thử điều gì trước khi xem pipeline đủ tin cậy để triển khai?

## 2. Bắt đầu từ một bài toán thống nhất

Giả sử dịch vụ báo giá nhận yêu cầu mua hàng, cần xác thực dữ liệu, lấy hạng khách hàng, giá sản phẩm và tồn kho; sau đó tính tiền và lưu báo giá.

Một cách viết tuần tự dễ hiểu nhưng có thể lãng phí thời gian chờ I/O:

```text
validate(request)
customer = loadCustomer(request.customerId)
price    = loadPrice(request.sku)
stock    = loadStock(request.sku)
quote    = calculate(request, customer, price, stock)
receipt  = saveQuote(quote)
```

Sau `validate`, ba lời gọi `loadCustomer`, `loadPrice`, `loadStock` không phụ thuộc lẫn nhau. Mô hình dataflow biểu diễn sự thật đó một cách tường minh:

```mermaid
flowchart TD
    A[Request] --> B[Validate]
    B --> C[Load customer]
    B --> D[Load price]
    B --> E[Load stock]
    C --> F[Join / Calculate quote]
    D --> F
    E --> F
    F --> G[Persist quote]
    G --> H[Receipt]
```

Trong đồ thị này, `Validate` là cổng kiểm tra đầu vào; ba nhánh đọc dữ liệu có thể chạy đồng thời; `Join / Calculate quote` chỉ thực hiện khi đã có **đủ** dữ liệu cần thiết; `Persist quote` phải đợi kết quả tính toán. Nếu tồn kho không đủ, nhánh tính báo giá thất bại và không được chuyển sang bước lưu. Đó là **ràng buộc đúng đắn** do cạnh phụ thuộc thể hiện, không đơn thuần là một mẹo tăng tốc.

Ta dùng xuyên suốt lộ trình hai dạng bài toán:

| Bài toán | Đặc điểm | Công cụ tư duy thích hợp |
|---|---|---|
| Xử lý một yêu cầu báo giá | Có điểm bắt đầu/kết thúc; dữ liệu hữu hạn cho mỗi lần chạy | Đồ thị phụ thuộc, DAG, `CompletableFuture` |
| Nhận và xử lý dòng sự kiện đơn hàng | Nguồn có thể phát liên tục; tốc độ phát và xử lý khác nhau | Publisher–Subscriber, backpressure, state/window, xử lý phân tán |

**Lưu ý:** không phải mọi chương trình dataflow đều là DAG. Một lần tính toán không có vòng phản hồi thường được mô tả bằng **đồ thị có hướng không chu trình** (DAG). Hệ thống luồng dài hạn có thể chứa trạng thái, vòng phản hồi và phép lặp; khi đó phải mô hình hóa rõ điều kiện kích hoạt, giới hạn bộ đệm và điều kiện kết thúc.

## 3. Tầng 1 — Hiểu mô hình tính toán trước khi chọn API

### 3.1. Nút, cạnh, dữ liệu và điều kiện sẵn sàng

Ký hiệu một đồ thị là `G = (V, E)`, trong đó:

- `V`: tập các nút xử lý, chẳng hạn `Load price` hoặc `Calculate quote`.
- `E`: tập cạnh mang dữ liệu hoặc biểu diễn phụ thuộc từ nút trước đến nút sau.
- `Dep(v)`: tập những đầu vào bắt buộc để nút `v` được kích hoạt.

Với một tác vụ kiểu *all-of*, nút `v` chỉ được kích hoạt khi **tất cả** đầu vào thuộc `Dep(v)` đã sẵn sàng. Một tác vụ kiểu *any-of* hoặc phép chọn nhánh có quy tắc khác; không thể tự suy rằng mọi nút đợi tất cả cạnh đi vào. Khi gặp đồ thị có nhiều nhánh, hãy hỏi: "Nút này cần tất cả kết quả, kết quả đầu tiên, hay chỉ kết quả thỏa điều kiện?"

Điều quan trọng cần phân biệt:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Data dependency | Tác vụ cần giá trị nào để tính đúng? | `calculate` cần `price` và `stock` |
| Control dependency | Nhánh nào được phép chạy sau điều kiện nào? | Không gọi lưu báo giá nếu xác thực thất bại |
| Resource constraint | Có bao nhiêu tác vụ được thực thi đồng thời? | Chỉ 16 lời gọi tới dịch vụ giá |
| Ordering constraint | Có thao tác nào phải hoàn thành theo thứ tự? | Ghi bản ghi giao dịch trước khi phát sự kiện tham chiếu tới bản ghi đó |

**Đường phụ thuộc không đồng nghĩa với luồng byte trên mạng.** Một cạnh có thể được triển khai bằng một giá trị trong bộ nhớ, một `Future`, một hàng đợi thông điệp hoặc dữ liệu lưu trữ. Đồ thị mô tả **điều gì phải xảy ra trước điều gì**; runtime quyết định **ở đâu và khi nào** công việc thực sự chạy.

### 3.2. Ba phép ghép đồ thị nền tảng

```text
Nối tiếp (chain):        A ──> B ──> C
Tách nhánh (fan-out):         ┌──> B
                        A ──┤
                             └──> C
Hợp nhánh (fan-in):     B ──┐
                            ├──> D
                       C ──┘
```

- **Chain** khi B phải dùng kết quả A; nếu B lại trả về một tác vụ bất đồng bộ, phải làm phẳng quan hệ này để quản lý lỗi và kết thúc chính xác.
- **Fan-out** khi cùng một kết quả đầu vào phục vụ nhiều phép tính độc lập; phải cân nhắc việc chia sẻ dữ liệu bất biến, sao chép và giới hạn số nhánh.
- **Fan-in** khi cần kết hợp nhiều kết quả; phải định nghĩa điều kiện chờ, cách xử lý nhánh lỗi và cách trả kết quả nếu một nhánh không bao giờ kết thúc.

**Bài tập đầu tiên:** vẽ lại pipeline báo giá bằng giấy hoặc Mermaid. Ghi rõ kiểu dữ liệu trên mỗi cạnh, chọn một nhánh độc lập và chỉ ra điểm hợp nhánh. Sau đó giả lập `Load stock` trả lỗi và cho biết những bước nào không được phép chạy tiếp.

## 4. Tầng 2 — Biến đồ thị thành pipeline bất đồng bộ

Trong Java, `CompletableFuture<T>` biểu diễn một phép tính sẽ hoàn tất với giá trị `T` hoặc lỗi. Nó phù hợp để minh họa đồ thị hữu hạn cho **một lần xử lý yêu cầu**. Các toán tử quan trọng:

| API | Quan hệ dataflow | Ví dụ dùng |
|---|---|---|
| `thenApply(fn)` | Biến đổi đồng bộ sau khi có một kết quả | Chuẩn hóa request, tính toán nhanh |
| `thenCompose(fn)` | Nối tiếp khi `fn` trả về `CompletionStage` khác | Sau khi có báo giá mới gọi API lưu |
| `thenCombine(other, fn)` | Hợp hai nhánh thành một kết quả | Ghép khách hàng và giá |
| `allOf(a, b, ...)` | Đợi mọi nhánh hoàn tất | Tổng hợp kết quả nhiều lời gọi |
| `anyOf(a, b, ...)` | Hoàn tất theo nhánh đầu tiên hoàn tất (cả thành công/lỗi) | Đua kết quả, có quy tắc xử lý rõ ràng |
| `exceptionally` / `handle` | Chuyển lỗi thành giá trị dự phòng hoặc nhánh kết quả mới | Trả báo giá thay thế khi chính sách cho phép |
| `whenComplete` | Quan sát kết quả/lỗi mà không đổi kết quả thành công | Ghi log, số liệu đo lường |

`thenApply` không tự tạo luồng mới. Phép tính tiếp nối có thể chạy ngay trên luồng hoàn thành tác vụ trước; các biến thể `*Async` dùng executor được chỉ định hoặc executor mặc định. Vì vậy, với I/O chặn luồng, hãy quản lý **executor và tài nguyên chờ**; với phép biến đổi rất nhẹ, không cần đẩy mọi nút sang một thread riêng.

### 4.1. Chương trình Java hoàn chỉnh: một đồ thị báo giá

Ví dụ dưới đây dùng Java 17 trở lên (do sử dụng `record`), chỉ phụ thuộc JDK. Các hàm truy xuất dữ liệu đang là *fake service* trả kết quả cố định để tập trung vào quan hệ phụ thuộc; khi dùng thực tế, thay chúng bằng client có timeout và giới hạn số kết nối.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class DataflowQuoteDemo {
    record Request(String orderId, String customerId, String sku, int quantity) {}
    record Customer(String id, int discountPercent) {}
    record PricedOrder(Request request, Customer customer, long unitPrice) {}
    record Quote(String orderId, long total) {}
    record Receipt(String orderId, long chargedAmount) {}

    static Request validate(Request request) {
        if (request.quantity() <= 0 || request.orderId().isBlank()
                || request.customerId().isBlank() || request.sku().isBlank()) {
            throw new IllegalArgumentException("Invalid request");
        }
        return request;
    }

    static Customer loadCustomer(String customerId) {
        return new Customer(customerId, 10);
    }

    static long loadPrice(String sku) {
        return 120_000L;
    }

    static int loadStock(String sku) {
        return 5;
    }

    static Quote calculate(PricedOrder order, int available) {
        int quantity = order.request().quantity();
        if (quantity > available) {
            throw new IllegalStateException("Insufficient stock");
        }
        long gross = Math.multiplyExact(order.unitPrice(), quantity);
        long net = gross * (100 - order.customer().discountPercent()) / 100;
        return new Quote(order.request().orderId(), net);
    }

    static Receipt save(Quote quote) {
        // Demo: thay bằng thao tác lưu có idempotency key trong hệ thống thật.
        return new Receipt(quote.orderId(), quote.total());
    }

    public static void main(String[] args) {
        ExecutorService ioPool = Executors.newFixedThreadPool(4);
        try {
            Request input = new Request("ORDER-42", "CUST-7", "SKU-9", 2);

            CompletableFuture<Receipt> pipeline =
                CompletableFuture.completedFuture(input)
                    .thenApply(DataflowQuoteDemo::validate)
                    .thenCompose(request -> {
                        // Fan-out: ba nhánh chỉ phụ thuộc request đã validate.
                        CompletableFuture<Customer> customer =
                            CompletableFuture.supplyAsync(
                                () -> loadCustomer(request.customerId()), ioPool);
                        CompletableFuture<Long> price =
                            CompletableFuture.supplyAsync(
                                () -> loadPrice(request.sku()), ioPool);
                        CompletableFuture<Integer> stock =
                            CompletableFuture.supplyAsync(
                                () -> loadStock(request.sku()), ioPool);

                        // Fan-in: tính quote chỉ sau khi đủ ba kết quả.
                        return customer
                            .thenCombine(price,
                                (c, p) -> new PricedOrder(request, c, p))
                            .thenCombine(stock, DataflowQuoteDemo::calculate);
                    })
                    // Chain: lưu chỉ sau khi tính quote thành công.
                    .thenCompose(quote -> CompletableFuture.supplyAsync(
                        () -> save(quote), ioPool))
                    .orTimeout(5, TimeUnit.SECONDS);

            Receipt result = pipeline.join();
            System.out.println(result);
            // Receipt[orderId=ORDER-42, chargedAmount=216000]
        } finally {
            ioPool.shutdown();
        }
    }
}
```

Đặt tên file `DataflowQuoteDemo.java`, chạy `javac DataflowQuoteDemo.java` rồi `java DataflowQuoteDemo`. Luồng dữ liệu là:

```text
Request(validated)
       ├─ CompletableFuture<Customer> ─┐
       ├─ CompletableFuture<Long> ──────┼─> Quote ─> Receipt
       └─ CompletableFuture<Integer> ──┘
```

**Đọc code theo cạnh phụ thuộc, không theo dòng lệnh:** ba lời gọi `supplyAsync` được tạo trong cùng một callback và có thể tiến hành đồng thời; `thenCombine` đợi giá trị để hợp nhánh; `thenCompose` biểu thị bước tiếp theo cũng bất đồng bộ. `join()` chỉ xuất hiện ở **ranh giới gọi** trong `main`; nếu chèn `join()` giữa các nhánh, ta có thể vô tình làm pipeline tuần tự hoặc chặn thread xử lý.

Ví dụ trên cố tình đơn giản. `orTimeout` hoàn tất future với lỗi timeout nhưng **không đảm bảo dừng** các tác vụ I/O đang chạy; quản lý timeout ở HTTP/database client, đóng tài nguyên, cơ chế hủy và deadline xuyên suốt yêu cầu vẫn là việc phải làm khi lên production. Ngoài ra, `save` là thao tác có side effect: nếu hệ thống thật tự động retry, phải bảo đảm tính **idempotent** theo mã yêu cầu để tránh ghi trùng.

### 4.2. Bài thực hành nâng cấp

1. Thay `loadStock` trả `1` để quan sát `IllegalStateException` lan đến `pipeline.join()`. Chứng minh `save` chưa chạy.
2. Thêm đo thời gian từng nhánh (`System.nanoTime()`) và gắn `orderId` vào log; thử làm chậm một nhánh bằng môi trường giả lập để quan sát đường găng.
3. Tách ba hàm tải dữ liệu thành interface để test bằng giá trị và lỗi giả lập, không phụ thuộc mạng.
4. Thêm chính sách fallback **chỉ** cho dữ liệu được phép thiếu; không biến lỗi tồn kho thành một báo giá hợp lệ giả.
5. Di chuyển `join()` vào nhánh `customer` rồi so sánh sơ đồ thực thi; giải thích vì sao đó là thiết kế xấu cho tổ hợp bất đồng bộ.

## 5. Tầng 3 — Học lập lịch, song song và giới hạn tài nguyên

Một DAG cho biết **những tác vụ nào có thể chạy**, còn scheduler và executor quyết định **bao nhiêu tác vụ thực sự chạy cùng lúc**. Cần tách ba loại số lượng: tác vụ sẵn sàng (*ready*), tác vụ đang chạy (*running*) và tác vụ chờ trong hàng đợi (*queued*).

- **Concurrency**: nhiều tác vụ đang ở trạng thái tiến triển xen kẽ; không nhất thiết đang sử dụng CPU cùng lúc.
- **Parallelism**: nhiều tác vụ thực thi đồng thời trên các lõi/worker khác nhau.
- **Asynchrony**: bên gọi không cần chặn trong lúc chờ kết quả; một API bất đồng bộ vẫn có thể dùng thread chặn I/O ở tầng dưới.

Với một đồ thị, gọi `W` là tổng thời gian thực thi các tác vụ, `S` là tổng thời gian trên **đường phụ thuộc dài nhất** (*critical path/span*), và `P` là số worker lý tưởng. Thời gian hoàn thành có giới hạn dưới xấp xỉ:

\[
T_P \geq \max(W/P,\; S)
\]

Đây là mô hình tư duy, không phải cam kết tốc độ: độ trễ mạng, tranh chấp khóa, chi phí truyền dữ liệu, độ lệch tải và giới hạn hệ thống phía sau có thể khiến thời gian thực tế lớn hơn nhiều. Tăng worker sẽ không giúp nếu mọi nhánh đều phải đợi cùng một database chậm.

Khi thiết kế scheduler, hãy cân nhắc:

| Câu hỏi | Rủi ro nếu bỏ qua | Hướng xử lý |
|---|---|---|
| Bao nhiêu I/O cùng chạy? | Quá tải connection pool hoặc API đích | Giới hạn concurrency theo tài nguyên phụ thuộc |
| Hàng đợi tối đa bao nhiêu? | Tăng RAM và độ trễ, có thể OOM | Bounded queue, từ chối hoặc điều tiết nguồn |
| Một nhánh bị chặn lâu? | Giữ worker, làm nghẽn các việc còn lại | Timeout, thread pool phù hợp, API bất đồng bộ thật |
| Có tác vụ ưu tiên? | Tác vụ dài chiếm hết worker | Tách pool, quota hoặc chính sách scheduling rõ ràng |
| Fan-out có giới hạn? | Một request tạo hàng nghìn việc cùng lúc | Batching, semaphore, giới hạn số nhánh |

**Cột mốc đạt:** khi nhìn vào một pipeline, bạn chỉ ra được đường găng, nơi có thể tăng song song và nơi cần giới hạn concurrency. Đây là bước nối từ sơ đồ logic tới vận hành thực tế.

## 6. Tầng 4 — Từ một lần tính toán sang luồng dữ liệu liên tục

Một `CompletableFuture` thường biểu diễn **một kết quả cuối cùng**; một luồng sự kiện có thể phát sinh vô hạn nhiều phần tử. Khi producer tạo 10.000 phần tử/giây nhưng consumer chỉ xử lý được 1.000 phần tử/giây, số phần tử chờ sẽ tăng nếu không có cơ chế điều tiết. Vì thế, phần tiếp theo của lộ trình là **Reactive Streams và backpressure**.

Trong mô hình Publisher–Subscriber:

```mermaid
flowchart LR
    A[Publisher] -- onSubscribe --> B[Subscriber]
    B -- request(n) --> A
    A -- onNext(item), tối đa nhu cầu đã yêu cầu --> B
    A -- onComplete / onError --> B
```

Ở đây `request(n)` là **tín hiệu nhu cầu** (*demand*) của subscriber. Publisher phải tôn trọng số phần tử đã được yêu cầu theo hợp đồng Reactive Streams; khi nhu cầu bằng 0, publisher tương thích giao thức không được tiếp tục phát `onNext` cho subscriber đó. Cần phân biệt **backpressure ở giao diện subscriber** với việc nguồn dữ liệu đầu vào có thực sự chậm lại được hay không: dữ liệu từ socket/hàng đợi/dịch vụ bên ngoài có thể vẫn tiếp tục tới, đòi hỏi buffer hữu hạn hoặc chính sách xử lý quá tải.

Java cung cấp các interface tương thích mô hình này trong `java.util.concurrent.Flow`: `Publisher`, `Subscriber`, `Subscription`, `Processor`. Ví dụ tự chứa sau minh họa subscriber yêu cầu từng phần tử:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;

public class DemandDemo {
    public static void main(String[] args) throws InterruptedException {
        CountDownLatch finished = new CountDownLatch(1);

        try (SubmissionPublisher<Integer> publisher = new SubmissionPublisher<>()) {
            publisher.subscribe(new Flow.Subscriber<>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    subscription = s;
                    s.request(1); // Chỉ yêu cầu một phần tử ban đầu.
                }

                @Override
                public void onNext(Integer item) {
                    System.out.println("Received: " + item);
                    subscription.request(1); // Xử lý xong mới yêu cầu tiếp.
                }

                @Override
                public void onError(Throwable error) {
                    error.printStackTrace();
                    finished.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println("Completed");
                    finished.countDown();
                }
            });

            for (int i = 1; i <= 5; i++) {
                publisher.submit(i);
            }
        } // close() phát tín hiệu kết thúc sau các phần tử đã gửi.

        finished.await(); // Đợi subscriber nhận tín hiệu kết thúc.
    }
}
```

`SubmissionPublisher` là công cụ minh họa trong JDK: nó có bộ đệm, giao việc cho executor, và `submit` có thể chặn khi bộ đệm không còn chỗ. Đoạn mã thể hiện **demand của subscriber**, không chứng minh rằng toàn bộ ứng dụng đã điều tiết được nguồn bên ngoài. Trong ứng dụng thực, cần quyết định kích thước buffer, giới hạn số publisher/subscriber và điều gì xảy ra khi downstream chậm kéo dài.

### 6.1. Các lựa chọn khi tốc độ không cân bằng

| Chiến lược | Phù hợp khi | Đánh đổi |
|---|---|---|
| Điều tiết nguồn / propagate demand | Nguồn có thể giảm tốc | Có thể ảnh hưởng độ trễ và throughput đầu vào |
| Buffer hữu hạn | Tải tăng đột biến ngắn hạn | Chỉ hấp thụ đỉnh tải trong giới hạn bộ nhớ |
| Batch hoặc giới hạn concurrency | Chi phí mỗi phần tử cao | Thêm độ trễ ghép lô hoặc độ trễ chờ |
| Drop / latest / sampling | Bỏ bớt dữ liệu được nghiệp vụ cho phép, như telemetry không quan trọng | Mất thông tin; không phù hợp giao dịch tài chính |
| Retry có backoff | Lỗi tạm thời, nguồn và đích chịu được retry | Tăng lưu lượng và phải chống xử lý trùng |

Khi thiết kế luồng, cần định nghĩa luôn **thứ tự** (theo nguồn, theo khóa, hay không đảm bảo), **số lần xử lý** (*at-most-once*, *at-least-once*...), quy tắc kết thúc và cách báo lỗi. Backpressure quản lý tốc độ; nó không tự giải quyết mất dữ liệu, trùng dữ liệu hay tính toàn vẹn giao dịch.

## 7. Tầng 5 — Xử lý lỗi, hủy, retry và trạng thái

Đồ thị đẹp nhưng thiếu đường xử lý lỗi vẫn chưa phải chương trình hoàn chỉnh. Mỗi cạnh phụ thuộc nên có hợp đồng rõ ràng về **giá trị**, **lỗi**, **deadline** và **khả năng hủy**.

| Tình huống | Quyết định cần thiết | Ví dụ báo giá |
|---|---|---|
| Validate thất bại | Dừng nhánh sau, trả lỗi đầu vào | Số lượng mua không hợp lệ |
| Nhánh dữ liệu cần thiết lỗi | Fail fast hay trả fallback được phê duyệt | Không đọc được tồn kho: không lưu báo giá |
| Một nhánh chậm quá deadline | Timeout ở từng lời gọi và deadline chung | API giá chậm hơn giới hạn dịch vụ |
| Người dùng hủy request | Cố gắng giải phóng công việc, không tạo side effect mới | Không tiếp tục lưu nếu chưa bắt đầu ghi |
| Retry sau lỗi mạng | Backoff, jitter, phân loại lỗi, giới hạn số lần | Đọc giá có thể thử lại; ghi cần idempotency |
| Đã ghi dữ liệu nhưng mất response | Xác nhận bằng idempotency key / trạng thái bền vững | Tránh ghi báo giá hai lần |

Một số nguyên tắc thực hành:

- **Không nuốt lỗi** bằng cách gán giá trị mặc định vô nghĩa. Ví dụ, `stock = 0` có thể dẫn đến quyết định nghiệp vụ sai nếu thực tế là "không đọc được tồn kho".
- **Không retry vô hạn**. Retry đồng thời ở nhiều tầng có thể khuếch đại tải lên dịch vụ đang gặp sự cố.
- **Hủy không luôn ngắt được I/O**. Cần hợp đồng hủy ở từng client hoặc cơ chế đóng resource, không chỉ đặt trạng thái một `Future`.
- **Tách phép tính thuần và side effect**. Phép tính thuần có thể chạy lại dễ hơn; ghi database, gửi email hay phát sự kiện cần khóa idempotency, transaction hoặc outbox tùy yêu cầu.
- **Trạng thái của stream** (ví dụ tổng số đơn hàng trong 5 phút) cần xác định khóa, cửa sổ thời gian, thời điểm loại bỏ trạng thái và hành vi với sự kiện đến muộn.

**Bài tập:** mở rộng pipeline thành `QuoteResult` mang trạng thái `SUCCESS`, `VALIDATION_FAILED`, `STOCK_UNAVAILABLE`, `TIMEOUT`, `DEPENDENCY_FAILED`. Đặt quy tắc mapping rõ giữa lỗi kỹ thuật và lỗi nghiệp vụ; viết test chứng minh không có nhánh lỗi nào vẫn thực hiện `save`.

## 8. Tầng 6 — Từ một tiến trình đến dataflow phân tán

Khi tác vụ chạy trên nhiều tiến trình hoặc máy, cạnh dataflow có thể trở thành thông điệp qua mạng. Ta phải bổ sung những thứ mô hình trong bộ nhớ thường che khuất: serialization, trễ mạng, mất kết nối, duplicate, partition, state bền vững và phân bố tải.

```mermaid
flowchart LR
    A[Event source] --> B[Partition by orderId]
    B --> C[Worker group]
    C --> D[(State / Store)]
    C --> E[Result topic]
    C --> F[Dead-letter / Retry policy]
```

Một tiến trình học phân tán có thể đi theo các câu hỏi sau:

1. **Phân vùng theo khóa nào?** `orderId` giúp gom sự kiện cùng đơn vào một luồng xử lý; cần xử lý khóa nóng (*hot key*) và trường hợp thay đổi số partition.
2. **Ai giữ trạng thái?** Worker giữ trong RAM, lưu vào state store hay cập nhật database? Khi worker chết, khôi phục từ đâu?
3. **Khi nào xác nhận đã xử lý?** Nếu xác nhận trước khi ghi xong, dữ liệu có thể mất; xác nhận sau khi ghi xong, xử lý lại có thể gây trùng. Phải thiết kế idempotency hoặc transactional mechanism phù hợp.
4. **Cửa sổ thời gian nghĩa là gì?** Sự kiện có thời gian phát sinh (*event time*) khác thời gian đến hệ thống (*processing time*); dữ liệu đến muộn có thể thay đổi kết quả thống kê.
5. **Nghẽn ở một worker lan ra sao?** Tìm nơi có queue, buffer, điểm backpressure, giới hạn consumer và khả năng cân bằng lại tải.

Đừng đồng nhất "exactly once" với việc không thể có duplicate ở mọi hệ thống liên quan. Khả năng xử lý đúng một lần chỉ có ý nghĩa trong **phạm vi cơ chế bảo đảm cụ thể** (ví dụ state và output được commit theo cùng giao dịch). Side effect bên ngoài thường vẫn đòi hỏi idempotency và xác nhận kết quả.

Với ứng dụng báo giá, bước chuyển hợp lý là tách `Calculate quote` thành worker nhận request từ queue, tạo kết quả theo `orderId`, ghi trạng thái bền vững và công bố sự kiện `QuoteCreated`. Mỗi message phải có correlation ID, thời hạn xử lý, quy tắc retry và nơi xử lý lỗi vĩnh viễn.

## 9. Tầng 7 — Kiểm thử và quan sát pipeline

Kiểm thử dataflow không chỉ xác nhận giá trị trả về. Cần chứng minh **đúng phụ thuộc**, **đúng giới hạn tài nguyên** và **ổn định khi lỗi**.

| Lớp kiểm thử | Kịch bản | Điều kiện đạt |
|---|---|---|
| Unit cho từng nút | Validate, tính khuyến mãi, tồn kho | Kết quả đúng cho biên và dữ liệu xấu |
| Kiểm thử đồ thị | Làm chậm từng nhánh, lỗi từng dependency | Chỉ chạy nút khi đã đủ input; `save` không chạy khi lỗi |
| Kiểm thử concurrency | Nhiều request đồng thời | Không vượt giới hạn call tới dependency; không race trên state dùng chung |
| Kiểm thử backpressure | Producer nhanh hơn consumer | Buffer được khống chế; drop/reject theo chính sách đã định |
| Kiểm thử lỗi phân tán | Timeout, duplicate, worker restart | Không làm sai trạng thái nghiệp vụ; retry/hồi phục có giới hạn |
| Kiểm thử tải | Tăng dần số request hoặc tốc độ sự kiện | Đo throughput, p95/p99 latency, bộ nhớ, độ dài queue, tỉ lệ lỗi |

Khi vận hành, hãy gắn **correlation ID** xuyên các nút và thu thập số liệu ít nhất ở bốn điểm: số việc đang chạy, số việc chờ, độ trễ từng stage, số lỗi/timeout/retry. Với stream còn cần *consumer lag* hoặc độ trễ giữa thời điểm phát và thời điểm xử lý. Có biểu đồ tổng latency mà không thấy từng stage thì rất khó xác định nút nghẽn thực sự.

Một hệ thống chạy nhanh trong thử nghiệm 10 request chưa chứng minh nó đủ bền ở tốc độ 10.000 request/giây. Thử tải cần quan sát cả **hành vi khi quá giới hạn**: hệ thống chậm có kiểm soát, từ chối minh bạch hay tích lũy vô hạn trong bộ nhớ?

## 10. Lộ trình thực hành theo cột mốc

Không cần cố định số ngày học; chỉ chuyển giai đoạn khi làm được sản phẩm và giải thích được lựa chọn của mình.

| Chặng | Nội dung trọng tâm | Sản phẩm có thể kiểm tra | Tiêu chí qua chặng |
|---|---|---|---|
| 1. Mô hình | Nút, cạnh, dependency, token/readiness, DAG | Đồ thị cho một quy trình nghiệp vụ | Phân biệt được chain, fan-out, fan-in, điều kiện kích hoạt |
| 2. Thành phần | Hàm thuần, dữ liệu bất biến, hợp đồng từng nút | Pipeline tuần tự có test | Mỗi bước độc lập và kiểm thử được |
| 3. Bất đồng bộ | `CompletableFuture`, executor, join/composition | Pipeline báo giá chạy được | Nhánh độc lập chạy đồng thời; lỗi lan đúng |
| 4. Tài nguyên | Scheduler, bounded concurrency, critical path | Benchmark I/O giả lập | Có giới hạn concurrency và số đo latency |
| 5. Dòng liên tục | `Flow`, demand, buffer, backpressure | Producer–subscriber có nguồn nhanh/chậm | Không để backlog tăng không kiểm soát |
| 6. Độ tin cậy | Timeout, retry, cancellation, idempotency | Bộ fault-injection tests | Không ghi trùng và không nuốt lỗi quan trọng |
| 7. Phân tán | Partition, messaging, state, delivery semantics | Worker tiêu thụ sự kiện có state | Có chiến lược restart, duplicate, poison message |
| 8. Vận hành | Metrics, tracing, load test, capacity | Dashboard và báo cáo tải | Chứng minh được giới hạn hoạt động và cách xử lý quá tải |

### Dự án cuối: pipeline xử lý đơn hàng có thể mở rộng

**Yêu cầu:** nhận sự kiện `OrderRequested`, xác thực, đọc giá và tồn kho, tính báo giá, lưu kết quả, phát `QuoteCreated`. Hỗ trợ nhiều yêu cầu đồng thời, cấu hình số tác vụ đang chạy và mô phỏng dependency chậm/hỏng.

**Các lần triển khai tăng dần:**

1. **Bản đơn tiến trình:** dựng graph bằng `CompletableFuture`, phân biệt pure stages và side-effect stage. Đầu vào có `orderId` cố định để dễ kiểm chứng.
2. **Bản giới hạn tài nguyên:** cấu hình executor, bounded queue hoặc semaphore; đo số tác vụ đang chạy và độ trễ từng stage.
3. **Bản event stream:** xây dựng publisher/subscriber theo `Flow`; cho consumer chủ động `request(n)` và mô phỏng tình huống producer nhanh hơn consumer.
4. **Bản có sự cố:** tiêm lỗi ở `Load price`, `Load stock`, `Persist`; thêm deadline, chính sách retry có giới hạn và idempotency key.
5. **Bản phân tán (mô phỏng hoặc thật):** đưa request/result qua message broker, phân vùng theo `orderId`, lưu trạng thái và thử restart worker khi đang xử lý.

**Bộ tiêu chí nghiệm thu đề xuất:**

- Cùng một request hợp lệ trả báo giá nhất quán; request sai hoặc thiếu tồn kho không tạo bản ghi thành công.
- Có bằng chứng ba nhánh đọc dữ liệu không bị nối tiếp một cách vô ý.
- Concurrency và backlog có giới hạn xác định; khi chạm giới hạn, hành vi chờ/từ chối/điều tiết được ghi rõ.
- Lỗi/timeout được trả về có cấu trúc; không tự động ghi trùng khi retry hoặc nhận duplicate.
- Có test chứng minh graph đúng khi dependency lỗi; có số liệu p95 latency, throughput, queue depth và error rate cho ít nhất hai kịch bản tải.
- Tài liệu mô tả rõ semantic của xử lý sự kiện: thứ tự, retry, thời điểm xác nhận và phạm vi bảo đảm xử lý.

## 11. Những ngộ nhận cần tránh trong suốt lộ trình

**"Dataflow là vẽ nhiều hộp và mũi tên."** Sơ đồ chỉ có ích khi mỗi cạnh mang hợp đồng dữ liệu/phụ thuộc rõ ràng và mô hình được chuyển thành hành vi thực thi có thể kiểm chứng.

**"Bất đồng bộ nghĩa là nhanh hơn."** Nếu chỉ có một dependency chậm hoặc CPU đã bão hòa, thêm task/executor có thể làm ứng dụng chậm hơn vì overhead và tranh chấp tài nguyên.

**"Có `CompletableFuture` là có backpressure."** Future đơn lẻ không tự quản lý nhu cầu theo từng phần tử của một stream. Cần cơ chế quản lý in-flight work/queue hoặc giao thức demand như Reactive Streams.

**"`request(1)` nghĩa là nguồn bên ngoài sẽ dừng ngay."** Đây là giới hạn phát tín hiệu xuống subscriber. Nguồn upstream thực tế có thể không hỗ trợ điều tiết; hệ thống phải có chính sách buffer/reject/drop tương ứng.

**"Thêm retry làm hệ thống an toàn."** Retry có thể tạo duplicate và làm quá tải một dependency đang hỏng. Cần phân loại lỗi, giới hạn số lần, backoff, idempotency và số đo rõ ràng.

**"Đồ thị hợp lệ thì kết quả luôn đúng."** Đồ thị chỉ biểu diễn cấu trúc phụ thuộc. Kết quả còn phụ thuộc vào tính đúng của từng nút, state, thứ tự, dữ liệu đến muộn, giao dịch và hành vi khi lỗi.

## 12. Tự đánh giá trước khi chuyển sang bài tiếp theo

Hãy tự thực hiện một lần từ đầu đến cuối với một quy trình khác, chẳng hạn xử lý ảnh (decode → resize/thumbnail độc lập → upload → publish) hoặc kiểm tra dữ liệu (parse → validate nhiều luật → aggregate → persist). Bạn đã sẵn sàng đi sâu vào các chủ đề dataflow tiếp theo khi có thể:

- Vẽ một đồ thị và giải thích đầu vào/đầu ra, điều kiện kích hoạt, điểm fan-in/fan-out của từng nút.
- Chuyển đồ thị thành một pipeline bất đồng bộ nhỏ mà không gọi `join()` ở giữa các nhánh.
- Chứng minh bằng test rằng lỗi từ nhánh bắt buộc ngăn các side effect phía sau.
- Giải thích tại sao bounded concurrency và backpressure cần thiết khi nguồn nhanh hơn đích.
- Chọn cách đo throughput, latency và queue depth, đồng thời mô tả được hành vi khi hệ thống quá tải.
- Nêu khác biệt giữa một DAG hữu hạn trong bộ nhớ và luồng có state chạy qua nhiều worker.

**Trật tự học cốt lõi:** mô hình phụ thuộc → các phép ghép pipeline → thực thi bất đồng bộ → lập lịch và giới hạn tài nguyên → backpressure → xử lý lỗi/state → phân tán → kiểm thử và quan sát. Khi giữ trật tự này, mỗi thư viện mới chỉ là một cách hiện thực cùng một mô hình tư duy, thay vì một tập API rời rạc cần học thuộc.
