# Phân biệt xử lý phản ứng với xử lý song song

## 1. Vì sao hai khái niệm thường bị nhầm lẫn?

Trong chương **Công cụ xử lý** của module **DATA_PROCESSING**, một pipeline thường phải đọc dữ liệu, chuẩn hóa, lọc, biến đổi, gom nhóm, join, tổng hợp và lưu kết quả. Với Java Collections và Stream API, có thể dùng `parallelStream()` để chia phép tính cho nhiều luồng. Với các luồng sự kiện hoặc I/O bất đồng bộ, có thể dùng mô hình xử lý phản ứng (*reactive processing*) nhằm phối hợp dữ liệu đến theo thời gian và tốc độ tiêu thụ.

Hai hướng giải quyết những vấn đề khác nhau:

- **Xử lý song song (parallel processing):** nhiều phần công việc được thực hiện **đồng thời** trên nhiều luồng, lõi CPU hoặc máy xử lý, chủ yếu để tăng thông lượng tính toán hoặc rút ngắn thời gian chạy.
- **Xử lý phản ứng (reactive processing):** mô tả luồng dữ liệu như một chuỗi sự kiện/tín hiệu bất đồng bộ, với cơ chế gửi–nhận và thường có **điều tiết theo nhu cầu (backpressure)** để nguồn phát không áp đảo bên tiêu thụ.

**Reactive không đồng nghĩa với chạy nhiều luồng. Parallel không tự động có backpressure.** Một pipeline reactive có thể chạy hoàn toàn trên một luồng; một phép tính song song có thể đọc tập dữ liệu hữu hạn và chặn đến khi mọi nhánh hoàn tất. Hai kỹ thuật có thể kết hợp trong cùng hệ thống khi có lý do rõ ràng.

Ví dụ:

- Tổng hợp doanh thu 10 triệu giao dịch đã nằm trong bộ nhớ: cân nhắc xử lý song song để sử dụng CPU.
- Tiêu thụ luồng sự kiện liên tục từ mạng và gửi sang dịch vụ ghi chậm hơn: cần quan tâm backpressure, giới hạn số yêu cầu đang xử lý và bảo vệ tài nguyên; reactive có thể phù hợp.
- Vừa nhận sự kiện liên tục vừa giải mã/nén dữ liệu nặng: có thể dùng pipeline reactive để điều tiết dòng vào, rồi phân công một số phép biến đổi CPU cho executor song song với mức đồng thời giới hạn.

## 2. So sánh theo mục tiêu và cơ chế

| Khía cạnh | Xử lý phản ứng (reactive) | Xử lý song song (parallel) |
| --- | --- | --- |
| Câu hỏi chính | Dữ liệu được phát, yêu cầu, tiêu thụ và xử lý lỗi thế nào theo thời gian? | Công việc được chia thành các phần để thực hiện đồng thời ra sao? |
| Đầu vào thường gặp | Luồng sự kiện hoặc dữ liệu bất đồng bộ, có thể không có điểm kết thúc tự nhiên | Tập phần tử hữu hạn hoặc công việc có thể phân chia |
| Thành phần điển hình | Publisher, Subscriber, Subscription, Processor; toán tử trên stream | Task, worker, thread pool, phân hoạch, kết hợp kết quả |
| Backpressure | Có trong giao thức Reactive Streams/`java.util.concurrent.Flow`, qua `request(n)` | Không được `parallelStream()` tự cung cấp như giao thức nhu cầu đầu cuối |
| Số luồng | Có thể một luồng, nhiều luồng, hoặc thay đổi theo scheduler | Thường sử dụng nhiều luồng/worker để tạo tính đồng thời |
| Tính bất đồng bộ | Là nét quan trọng của mô hình phát–nhận; API cụ thể có thể thực thi đồng bộ nếu không đổi scheduler | Không nhất thiết bất đồng bộ với caller; terminal operation của `parallelStream()` thường đợi kết quả |
| Thứ tự | Phụ thuộc toán tử, nguồn và mức đồng thời; có thể cần toán tử giữ thứ tự | Phụ thuộc stream có thứ tự, loại terminal operation và cách phân chia |
| Lỗi | Truyền qua tín hiệu lỗi hoặc stage bất đồng bộ; thường kết thúc subscription liên quan | Ngoại lệ từ tác vụ có thể khiến phép toán tổng thể thất bại; quản lý theo framework |
| Rủi ro nổi bật | Buffer đầy, downstream chậm, callback blocking, thiếu tiêu thụ/cancel | Chia tác vụ quá nhỏ, contention, race condition, phép gộp không kết hợp được |
| API Java tiêu biểu | `Flow.Publisher`, `Flow.Subscriber`, `SubmissionPublisher`; thư viện Reactor/RxJava | `Stream.parallel()`, `parallelStream()`, `ForkJoinPool`, `ExecutorService` |
| Điểm mạnh | Luồng I/O liên tục, composition bất đồng bộ, điều tiết sức chịu tải | Phép biến đổi/tổng hợp CPU độc lập trên tập dữ liệu đủ lớn |

Bảng mô tả **mô hình**; hiệu quả thực tế phụ thuộc ứng dụng, nguồn dữ liệu, thư viện, scheduler, cách sử dụng thread và tài nguyên hệ thống. Ví dụ, lập trình reactive không bảo đảm mọi I/O đều không chặn; nếu callback gọi JDBC đồng bộ, luồng thực thi vẫn có thể bị chặn.

## 3. Xử lý song song trong Java Stream API

### 3.1. Ý tưởng chia và gộp dữ liệu

Một phép tổng hợp song song có thể chia collection thành các phần, tính kết quả riêng và kết hợp kết quả lại:

```mermaid
flowchart LR
    A["Collection đầu vào"] --> B["Phân chia phần tử"]
    B --> C1["Worker 1: lọc, biến đổi"]
    B --> C2["Worker 2: lọc, biến đổi"]
    B --> C3["Worker 3: lọc, biến đổi"]
    C1 --> D["Collector / Reduction"]
    C2 --> D
    C3 --> D
    D --> E["Kết quả tổng hợp"]
```

Với Java Stream API, `parallelStream()` tạo một stream ở chế độ song song; các thao tác trung gian như `filter` và `map` vẫn mô tả pipeline, còn terminal operation như `collect` thực sự kích hoạt xử lý. Java có thể sử dụng nhiều worker để xử lý các phần tử, thường thông qua cơ chế fork/join.

```java
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class ParallelSalesSummary {
    record Sale(String category, long amount) {}

    public static void main(String[] args) {
        List<Sale> sales = List.of(
            new Sale(" food ", 10),
            new Sale("tech", 8),
            new Sale("FOOD", 20),
            new Sale("food", -3)
        );

        Map<String, Long> totals = sales.parallelStream()
            .filter(sale -> sale.amount() > 0)
            .map(sale -> new Sale(
                sale.category().strip().toUpperCase(Locale.ROOT),
                sale.amount()
            ))
            .collect(Collectors.groupingBy(
                Sale::category,
                Collectors.summingLong(Sale::amount)
            ));

        System.out.println(new TreeMap<>(totals));
    }
}
```

Kết quả:

```text
{FOOD=30, TECH=8}
```

Lưu ý cách ví dụ hoạt động:

1. `parallelStream()` cho phép chia tác vụ xử lý các phần tử của `sales`.
2. `filter` loại doanh thu không hợp lệ theo quy tắc minh họa `amount > 0`; `map` chuẩn hóa nhóm sản phẩm.
3. `Collectors.groupingBy(..., summingLong(...))` hỗ trợ cách tích lũy và kết hợp kết quả hợp lệ khi collect song song. Không cần tự cập nhật một `HashMap` dùng chung từ nhiều luồng.
4. `TreeMap` chỉ giúp **in kết quả ổn định theo thứ tự khóa**; `Map` từ `groupingBy` không bảo đảm thứ tự lặp như vậy.
5. `collect` trả kết quả sau khi phép xử lý hoàn tất. Đối với collection rất nhỏ như ví dụ, chạy song song thường không nhanh hơn tuần tự vì chi phí chia và phối hợp.

**Điều kiện để song song hóa an toàn:** phép xử lý phần tử nên không có trạng thái mutable dùng chung (*stateless*), không phụ thuộc thứ tự thực thi, và phép gộp/reduce phải có tính kết hợp phù hợp. Ví dụ cộng các `long` thường dễ chia–gộp; phép trừ tuần tự hoặc logic cập nhật biến trạng thái toàn cục thường không phù hợp. Cộng `long` vẫn có thể tràn số nếu miền dữ liệu quá lớn, nên nghiệp vụ cần kiểm soát kích thước và kiểu số.

### 3.2. Chống mẫu: sửa shared state trong `forEach`

```java
// KHÔNG AN TOÀN: HashMap không bảo đảm cập nhật đồng thời.
Map<String, Long> totals = new java.util.HashMap<>();

sales.parallelStream().forEach(sale ->
    totals.merge(sale.category(), sale.amount(), Long::sum)
);
```

Nhiều worker có thể sửa `HashMap` cùng lúc, dẫn tới race condition và kết quả sai. Thay bằng collector thích hợp, hoặc một cấu trúc đồng thời với chiến lược gộp đúng khi thực sự cần cập nhật chung. `synchronized` toàn bộ thân `forEach` có thể làm mất phần lớn lợi ích chạy song song.

Tương tự, các thao tác blocking I/O lâu dài trong `parallelStream` có thể chiếm worker và làm chậm những công việc khác. Xử lý song song trên Stream API phát huy hiệu quả rõ nhất khi mỗi phần có đủ khối lượng tính toán, độc lập và không phải đợi dịch vụ ngoài.

## 4. Xử lý phản ứng: dòng tín hiệu và nhu cầu tiêu thụ

### 4.1. Mô hình Publisher–Subscriber

Trong Java 9+, `java.util.concurrent.Flow` định nghĩa bốn giao diện chính:

- `Publisher<T>`: nguồn dữ liệu cho phép subscriber đăng ký.
- `Subscriber<T>`: nhận lần lượt `onSubscribe`, các lần `onNext`, và cuối cùng là `onComplete` hoặc `onError` theo giao thức hợp lệ.
- `Subscription`: quan hệ giữa publisher và subscriber; subscriber gọi `request(n)` để thông báo số phần tử muốn nhận thêm, hoặc `cancel()` để ngừng nhận.
- `Processor<T, R>`: vừa là subscriber nhận `T`, vừa là publisher phát `R`, có thể dùng để xây dựng các công đoạn biến đổi.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    S->>P: subscribe(subscriber)
    P->>S: onSubscribe(subscription)
    S->>P: request(2)
    P->>S: onNext(event 1)
    P->>S: onNext(event 2)
    S->>P: request(1)
    P->>S: onNext(event 3)
    P->>S: onComplete()
```

Số `request(n)` là **nhu cầu chưa được đáp ứng**. Subscriber yêu cầu thêm khi sẵn sàng. Publisher tuân thủ giao thức không phát `onNext` vượt quá nhu cầu đã cấp cho một subscription. Điều này giúp xây dựng các luồng điều tiết dữ liệu, nhưng việc chống quá tải thực tế còn phụ thuộc nguồn phát có thể làm chậm hay không, độ lớn buffer, chính sách khi hàng đợi đầy và các công đoạn trung gian.

**Reactive không bắt buộc chạy song song:** một publisher có thể gọi các tín hiệu tuần tự trên một luồng. Chỉ khi chọn scheduler/executor và toán tử phù hợp mới có khả năng phân phối công đoạn trên nhiều luồng.

### 4.2. Ví dụ Java 17 với `SubmissionPublisher`

Ví dụ độc lập dưới đây dùng `SubmissionPublisher` làm nguồn sự kiện, một subscriber tổng hợp những giá trị dương. Subscriber cấp **một đơn vị nhu cầu mỗi lần**, rồi xin phần tử kế tiếp sau khi xử lý xong.

```java
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class ReactiveDemandDemo {
    record Event(long id, long amount) {}

    public static void main(String[] args) throws InterruptedException {
        ExecutorService dispatcher = Executors.newFixedThreadPool(2);
        CountDownLatch finished = new CountDownLatch(1);

        try {
            try (SubmissionPublisher<Event> publisher =
                     new SubmissionPublisher<>(dispatcher, 8)) {

                publisher.subscribe(new Flow.Subscriber<Event>() {
                    private Flow.Subscription subscription;
                    private long sum;

                    @Override
                    public void onSubscribe(Flow.Subscription s) {
                        this.subscription = s;
                        s.request(1);
                    }

                    @Override
                    public void onNext(Event event) {
                        if (event.amount() > 0) {
                            sum += event.amount();
                        }
                        // Xin thêm phần tử sau khi xử lý phần tử hiện tại.
                        subscription.request(1);
                    }

                    @Override
                    public void onError(Throwable error) {
                        System.err.println("Reactive error: " + error);
                        finished.countDown();
                    }

                    @Override
                    public void onComplete() {
                        System.out.println("Total = " + sum);
                        finished.countDown();
                    }
                });

                for (Event event : List.of(
                        new Event(1, 10),
                        new Event(2, -5),
                        new Event(3, 20),
                        new Event(4, 15))) {
                    publisher.submit(event);
                }
            } // close() phát tín hiệu kết thúc nguồn.

            if (!finished.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Subscriber did not finish");
            }
        } finally {
            dispatcher.shutdown();
            if (!dispatcher.awaitTermination(5, TimeUnit.SECONDS)) {
                dispatcher.shutdownNow();
            }
        }
    }
}
```

Kết quả khi chạy thành công:

```text
Total = 45
```

Ý nghĩa của ví dụ:

- `publisher.subscribe(...)` tạo liên kết nguồn–bên tiêu thụ; `onSubscribe` nhận `Subscription`.
- `request(1)` giới hạn số tín hiệu `onNext` subscriber đã cho phép nhận trước khi cấp thêm nhu cầu. Đây là backpressure ở cấp giao thức.
- `SubmissionPublisher` có vùng đệm nội bộ. `submit` **có thể chặn luồng phát** khi buffer dành cho subscriber bị đầy, nên không được xem `submit` là I/O không blocking tuyệt đối.
- `close()` đóng nguồn và gửi tín hiệu hoàn tất đến subscriber; `CountDownLatch` giữ `main` sống đến khi subscriber nhận tín hiệu kết thúc trong ví dụ.
- `SubmissionPublisher` hữu ích để học `Flow`, nhưng bản thân nó **không cung cấp sẵn bộ toán tử `map`, `filter`, `flatMap`, `groupBy`** giống Stream API. Muốn có pipeline reactive phong phú, cần tự viết `Processor` thích hợp hoặc dùng thư viện như Project Reactor hay RxJava.

Một hệ thống thật cần thêm cơ chế phân loại lỗi từ subscriber, hủy công việc, đóng tài nguyên nguồn và đo độ đầy hàng đợi. Nếu nguồn đầu vào là broker không thể dừng ngay, chính sách buffer, retry, dead-letter và giới hạn nhận tiếp phải được thiết kế ở biên tích hợp.

## 5. Có backpressure chưa chắc đã không blocking

Dễ có ba hiểu nhầm:

1. **Dùng `Flow` hoặc `Flux` thì mọi thao tác đều non-blocking.** Sai: nếu `onNext` gọi `Thread.sleep`, JDBC đồng bộ hoặc HTTP client đồng bộ, luồng chạy callback vẫn bị chặn. Cần dùng I/O client thực sự bất đồng bộ hoặc tách blocking I/O sang executor phù hợp có giới hạn.
2. **Có `request(n)` thì bộ nhớ sẽ không bao giờ tăng.** Sai: operator có thể buffer/prefetch; nguồn có thể tạo dữ liệu nhanh hơn trước khi gửi; adapter hoặc broker có vùng đệm riêng. Phải đo hàng đợi, giới hạn số phần tử trong bộ nhớ và xác định chính sách khi quá tải.
3. **Tăng số worker sẽ tự giải quyết downstream chậm.** Sai: nếu cơ sở dữ liệu chỉ ghi được một thông lượng nhất định, thêm worker có thể làm connection bão hòa, tăng độ trễ và tỉ lệ timeout.

Phân biệt rõ ba thứ:

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Concurrency** (mức đồng thời) | Có nhiều việc đang được thực hiện hoặc chờ tiến triển | Có 16 yêu cầu HTTP đang chờ phản hồi |
| **Parallelism** (song song thực thi) | Nhiều phần công việc thực sự chạy cùng lúc | 4 lõi CPU tính tổng trên các phân vùng |
| **Backpressure** | Bên tiêu thụ báo khả năng/nhu cầu nhận tiếp để nguồn phát điều tiết | `Subscription.request(1)` rồi nhận phần tử kế tiếp |

Một chương trình có thể concurrent mà không chạy parallel, và có thể chạy parallel mà không có cơ chế backpressure đầu cuối.

## 6. Đặt hai mô hình vào cùng một pipeline dữ liệu

Giả sử cần xử lý dòng sự kiện giao dịch:

```mermaid
flowchart LR
    A["Nguồn sự kiện liên tục"] --> B["Giới hạn nhu cầu / buffer"]
    B --> C["Chuẩn hóa, kiểm tra, lọc"]
    C --> D["Join bất đồng bộ với dữ liệu tham chiếu"]
    D --> E["Tổng hợp theo cửa sổ / khóa"]
    E --> F["Ghi xuống hệ thống đích"]
    G["Nhóm CPU worker có giới hạn"] -. "Chỉ cho đoạn CPU nặng" .-> C
    H["Giới hạn số yêu cầu I/O"] -. "Bảo vệ dịch vụ đích" .-> D
```

Bước đọc và ghi phản ứng theo tốc độ nguồn và downstream; các phép biến đổi CPU có thể được thực hiện song song **nếu đủ nặng và độc lập**. Cần quy định cụ thể:

- Khi nào bắt đầu công đoạn tiếp theo: nhận phần tử, đủ điều kiện lọc, hoàn thành đọc dữ liệu tham chiếu, hay đóng cửa sổ tổng hợp.
- Mức đồng thời tối đa của join/I/O và công đoạn CPU, cùng chính sách hàng đợi.
- Đơn vị trạng thái: mỗi sự kiện, mỗi khóa, mỗi partition hay mỗi cửa sổ thời gian.
- Thứ tự bắt buộc: theo toàn dòng, theo từng khóa hay không yêu cầu thứ tự.
- Quy tắc xử lý lỗi, retry, trùng lặp và checkpoint.

Đối với xử lý batch hữu hạn, một `parallelStream` cộng các giá trị có thể là giải pháp dễ hiểu nhất. Đối với luồng streaming không có điểm kết thúc, `collectList()` toàn bộ stream thường làm tăng bộ nhớ hoặc không bao giờ hoàn thành; nên dùng cửa sổ theo số lượng/thời gian hoặc công đoạn gộp có trạng thái và giới hạn.

### 6.1. Khi có thư viện Reactive Streams

Các thư viện như Project Reactor cung cấp những toán tử diễn đạt pipeline ở mức cao. Ví dụ dưới đây **minh họa ý tưởng, không phải chương trình Java độc lập**; giả định có dependency Reactor, kiểu `Event`, `Receipt` và hàm `saveAsync(Event)` trả về `Mono<Receipt>` từ client I/O bất đồng bộ:

```java
Flux<Receipt> receipts =
    Flux.fromIterable(events)
        .filter(event -> event.amount() > 0)
        .map(this::normalize)
        .flatMap(event -> saveAsync(event), 8);
```

`flatMap(..., 8)` chỉ cho phép tối đa một số luồng xử lý nội bộ/tác vụ inner publisher đang hoạt động đồng thời theo tham số concurrency; thứ tự kết quả có thể khác thứ tự đầu vào. Các toán tử trên định nghĩa pipeline; việc thực thi bắt đầu khi có subscription.

Nếu cần giữ thứ tự xuất kết quả, cân nhắc `concatMap` hoặc các toán tử giữ thứ tự phù hợp, nhưng điều đó có thể giảm mức đồng thời. Nếu cần chạy phép chuẩn hóa **CPU nặng** trên nhiều worker, phải cấu hình scheduler/toán tử tương ứng; chỉ có `Flux` và `flatMap` không chứng minh rằng `normalize` đã được phân phối song song.

Thực tế các thư viện có thể đặt prefetch, scheduler và chiến lược tràn buffer khác nhau; cần xem hợp đồng phiên bản sử dụng thay vì suy ra từ tên “reactive”.

### 6.2. Cửa sổ và trạng thái không do parallelism tự giải quyết

Ví dụ tổng hợp số sự kiện theo `customerId` mỗi 5 phút đòi hỏi:

- quy tắc thời gian: processing time hay event time;
- định nghĩa cửa sổ, cách xử lý sự kiện đến muộn;
- key và nơi lưu trạng thái tạm;
- điểm chốt để xuất kết quả;
- retry/checkpoint để không mất hoặc tính lặp dữ liệu.

Có thể xử lý nhiều khóa song song hoặc xây dựng luồng reactive để nhận sự kiện, nhưng **cả hai đặc tính đó không tự cung cấp windowing, checkpoint, exactly-once hay quản lý trạng thái phân tán**. Những yêu cầu này cần thiết kế riêng hoặc dùng hệ thống stream processing chuyên dụng.

## 7. Chọn giải pháp theo loại công việc

| Tình huống | Khởi điểm nên cân nhắc | Lý do |
| --- | --- | --- |
| Chuẩn hóa 2 triệu bản ghi đã đọc vào bộ nhớ, mỗi bản ghi dùng nhiều CPU | Java Stream song song hoặc pool tính toán có giới hạn | Có thể chia dữ liệu hữu hạn và gộp kết quả |
| Đọc luồng sự kiện mạng liên tục, downstream xử lý thay đổi tốc độ | Mô hình reactive/backpressure, kết hợp cơ chế nhận dữ liệu của broker | Điều tiết nguồn và giới hạn buffer/tác vụ đang xử lý |
| Gọi dịch vụ HTTP bất đồng bộ cho từng bản ghi | Reactive hoặc `CompletableFuture` với giới hạn concurrency | Tránh chặn một luồng cho mỗi lời gọi nếu client thực sự bất đồng bộ |
| 1.000 bản ghi, công đoạn `map` chỉ `trim` chuỗi nhỏ | Stream tuần tự | Chi phí điều phối song song có thể lớn hơn lợi ích |
| Lưu vào DB dùng JDBC đồng bộ | Executor/worker dành cho blocking I/O, pool/connection giới hạn | Reactive wrapper đơn thuần không làm JDBC non-blocking |
| Tính toán theo nhiều partition ở nhiều máy | Hệ thống xử lý phân tán và cơ chế điều phối, kết hợp backpressure nếu cần | `parallelStream()` chỉ chạy trong JVM hiện tại |
| Cần thứ tự tuyệt đối cho mỗi tài khoản | Xử lý tuần tự theo khóa hoặc partition với đồng thời giữa các khóa | Tránh đảo thứ tự cập nhật trạng thái cùng khóa |

Không có ngưỡng kích thước đầu vào cố định nào bảo đảm song song luôn nhanh hơn. Phải đo thời gian xử lý với dữ liệu thật, số lõi CPU, kích thước collection, chi phí tạo task, contention và tải đồng thời từ các dịch vụ khác.

## 8. Điều gì xảy ra khi lỗi hoặc một nhánh xử lý chậm?

### Lỗi với `parallelStream`

Một ngoại lệ phát sinh trong phép `map` hoặc `collect` có thể khiến terminal operation thất bại. Đừng đặt tác dụng phụ không thể đảo ngược vào `forEach` rồi giả định ngoại lệ sẽ tự “rollback” những phần tử đã xử lý thành công. Với thao tác ghi dữ liệu, cần idempotency key, cơ chế giao dịch phù hợp và xử lý kết quả từng phần.

### Lỗi với reactive stream

Theo giao thức `Flow`, `onError` là tín hiệu kết thúc subscription; `onComplete` là tín hiệu kết thúc bình thường. Một luồng có `onError` thường không tiếp tục phát `onNext` trên cùng subscription. Thư viện reactive có thể cung cấp retry, fallback, skip hoặc tiếp tục ở mức toán tử, nhưng phải định nghĩa chính xác lỗi nào được bỏ qua và trạng thái nào cần khôi phục.

Một tác vụ `flatMap` bất đồng bộ đã được khởi chạy có thể có tác dụng phụ kể cả khi downstream hủy subscription. Cancellation không bảo đảm dịch vụ bên ngoài đã hoàn tác; deadline tại HTTP/JDBC client và quy tắc idempotency vẫn cần thiết.

### Downstream chậm

Khi tốc độ phát lớn hơn tốc độ tiêu thụ bền vững, phải chọn giải pháp hữu hạn:

1. Điều tiết/pause nguồn khi giao thức cho phép, hoặc giảm nhu cầu `request(n)`.
2. Giới hạn buffer và mức concurrency phù hợp; cân nhắc reject/drop/đưa vào dead-letter nếu nghiệp vụ cho phép.
3. Chuyển sang queue bền vững khi cần hấp thụ đỉnh tải, đồng thời theo dõi độ trễ tích lũy.
4. Tối ưu bottleneck thật sự như DB connection, truy vấn join, kích thước batch hoặc phép tổng hợp.

Không nên tăng buffer không giới hạn để che giấu downstream chậm; khi đó hệ thống chỉ chuyển lỗi từ nghẽn sang hết bộ nhớ.

## 9. Kiểm chứng kết quả, độ đúng và hiệu năng

Cả reactive lẫn parallel đều cần kiểm chứng **ngữ nghĩa kết quả** trước khi so sánh tốc độ:

1. **Baseline tuần tự:** với cùng dữ liệu và cùng quy tắc nghiệp vụ, kết quả lọc/nhóm/tổng hợp phải tương đương khi chuyển sang chạy song song.
2. **Giới hạn đồng thời:** đo số tác vụ I/O và CPU cùng hoạt động; xác nhận không vượt trần cấu hình khi tải tăng.
3. **Cô lập trạng thái:** kiểm tra các khóa/partition chạy xen kẽ không sửa nhầm trạng thái; không dùng `HashMap` mutable chung thiếu bảo vệ.
4. **Backpressure:** cố ý làm downstream chậm; đo độ dài buffer, tốc độ nhận, độ trễ và chính sách tràn có đúng hay không.
5. **Lỗi và cancellation:** gây timeout/lỗi ở từng stage, kiểm tra retry, số bản ghi thành công và dữ liệu trùng.
6. **Thứ tự và cửa sổ:** kiểm tra kết quả khi sự kiện đến sai thứ tự, đến muộn hoặc nằm ở ranh giới cửa sổ.
7. **Benchmark:** dùng nhiều cỡ dữ liệu và mức tải, warm-up JVM, đo throughput, p95/p99 latency, CPU, GC, số luồng và tài nguyên downstream.

Với kết quả số thực dấu phẩy động, thứ tự gộp khác nhau khi chạy song song có thể dẫn tới sai khác nhỏ do tính chất làm tròn; cần đặt sai số cho phép hoặc chọn kiểu số phù hợp nghiệp vụ. Với dữ liệu tiền tệ, cần thiết kế chính xác kiểu biểu diễn và quy tắc làm tròn trước khi song song hóa.

## 10. Bài tập vận dụng

**Bài tập A — Parallel CPU:** Tạo 100.000 giao dịch, lọc số tiền dương, chuẩn hóa danh mục và tổng hợp bằng `groupingBy(..., summingLong(...))`. So sánh stream tuần tự và `parallelStream`. Xác nhận hai bản tổng hợp bằng nhau; đo hiệu năng với dữ liệu nhỏ, trung bình và lớn.

**Bài tập B — Reactive demand:** Từ ví dụ `ReactiveDemandDemo`, tăng số lượng sự kiện và làm `onNext` xử lý chậm có kiểm soát. Quan sát việc `submit` có thể phải đợi khi buffer đầy. Giải thích vì sao `request(1)` không có nghĩa hệ thống chỉ lưu một phần tử tại mọi thời điểm.

**Bài tập C — Kết hợp:** Thiết kế một pipeline nhận sự kiện theo luồng, giới hạn 8 yêu cầu join dữ liệu tham chiếu đang chạy, sau đó chạy một phép chuẩn hóa CPU nặng trên pool chuyên dụng. Ghi lại thiết kế buffer, cách xử lý lỗi, tiêu chí giữ thứ tự, cơ chế chống ghi trùng và cách đối chiếu kết quả với bản tuần tự.

**Ghi nhớ:** Xử lý **song song** tối ưu cách phân chia và thực thi công việc. Xử lý **phản ứng** tối ưu cách phối hợp dòng tín hiệu, nhu cầu nhận và xử lý bất đồng bộ. Muốn pipeline DATA_PROCESSING bền vững, cần chọn mô hình dựa trên loại tải, thứ tự, trạng thái, điều tiết tốc độ và độ đúng của kết quả; có thể kết hợp hai mô hình với giới hạn tài nguyên rõ ràng.

