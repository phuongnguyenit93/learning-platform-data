# Đo độ trễ toàn luồng và thời gian từng công đoạn

## 1. Tại sao phải đo cả toàn luồng lẫn từng công đoạn?

Trong module **DATA_PROCESSING**, pipeline có thể đọc dữ liệu từ tệp, cơ sở dữ liệu hoặc broker; chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections, Stream API hoặc hệ thống xử lý phân tán. Một pipeline trả kết quả đúng nhưng quá chậm vẫn có thể vi phạm cam kết phục vụ dữ liệu. Ngược lại, chỉ nhìn tổng thời gian chạy không cho biết chậm ở bước nào để tối ưu.

Ví dụ, cùng một batch mất 12 giây: bước `join` có thể chiếm 9 giây vì thiếu chỉ mục, hoặc riêng thời gian chờ dữ liệu từ một nguồn khác đã chiếm 9 giây. Cách khắc phục hoàn toàn khác nhau. Với streaming, bản ghi có thể mất 5 ms để biến đổi nhưng chờ 4 giây trong hàng đợi do backpressure. Chỉ đo thời gian chạy hàm biến đổi sẽ che giấu sự chậm trễ mà người tiêu thụ dữ liệu thực sự nhìn thấy.

Sau bài này, người học có thể xác định ranh giới đo, dùng đồng hồ phù hợp, thêm công cụ đo vào từng bước Java, phân tích phân bố độ trễ, liên hệ độ trễ với throughput và backlog, rồi kiểm chứng kết quả trên batch, streaming và luồng phân tán.

## 2. Định nghĩa độ trễ theo ranh giới rõ ràng

### 2.1. Các mốc thời gian

Xét một bản ghi đầu vào và kết quả đầu ra tương ứng:

```mermaid
flowchart LR
    A["Nguồn phát sự kiện<br/>t0"] --> B["Broker / input queue<br/>t1"]
    B --> C["Đọc vào pipeline<br/>t2"]
    C --> D["Chuẩn hóa, lọc<br/>t3"]
    D --> E["Biến đổi, join<br/>t4"]
    E --> F["Gom nhóm, tổng hợp<br/>t5"]
    F --> G["Output queue / sink<br/>t6"]
    G --> H["Kết quả có thể đọc<br/>t7"]
```

Tùy sản phẩm, có ít nhất ba chỉ số quan trọng:

| Chỉ số | Ranh giới đề xuất | Dùng để trả lời |
| --- | --- | --- |
| **Độ trễ từ nguồn tới kết quả** (*source-to-visible*) | `t7 - t0` | Sự kiện được phát sinh đến khi kết quả có thể sử dụng mất bao lâu? |
| **Độ trễ xử lý nội bộ** (*pipeline end-to-end*) | `t6 - t2` hoặc `t7 - t2` | Sau khi pipeline nhận việc, mất bao lâu đến khi xuất/commit kết quả? |
| **Thời gian thực thi một công đoạn** (*stage service time*) | Thời gian thực sự xử lý trong một stage | Chuẩn hóa, lọc, join, aggregate hoặc ghi sink tốn bao nhiêu thời gian? |
| **Thời gian chờ hàng đợi** (*queue wait*) | Lúc dequeue trừ lúc enqueue | Bản ghi bị kẹt bao lâu trước khi có worker xử lý? |
| **Thời gian hoàn thành batch** (*job duration*) | Job bắt đầu đến lúc tất cả đầu ra/commit hoàn thành | Một đợt xử lý dữ liệu mất bao lâu? |

**Phải thống nhất điểm kết thúc:** lời gọi gửi dữ liệu vào sink trả về chưa chắc đồng nghĩa dữ liệu đã durable, commit hoặc nhìn thấy từ phía người đọc. Nếu SLA yêu cầu “dữ liệu tra cứu được”, kết thúc đo phải gắn với điều kiện đó. Nếu một bản ghi bị filter hợp lệ và không tạo output, cần định nghĩa kết quả “đã xử lý/đã loại theo chính sách” thay vì ép nó có mốc `t7` không tồn tại.

Với batch, mỗi job có một `job duration`; thời gian chờ trong lịch chạy và độ trễ tới từng bản ghi phải được tính riêng nếu nghiệp vụ quan tâm. Với streaming, một sự kiện có nhiều lần cập nhật output khi window còn mở; xác định đo lần cập nhật đầu, kết quả cuối đã đóng window, hay cả hai.

### 2.2. Đơn vị và ví dụ

Giả sử một bản ghi có thời gian:

- Chờ input queue: 120 ms.
- Chuẩn hóa: 15 ms; lọc: 5 ms.
- Join: 80 ms; gom nhóm/tổng hợp: 30 ms.
- Chờ output queue: 50 ms; ghi và xác nhận sink: 100 ms.

Nếu chuỗi thao tác **tuần tự và không có khoảng thời gian khác**, tổng từ lúc enqueue vào input queue đến khi sink xác nhận là:

```text
120 + 15 + 5 + 80 + 30 + 50 + 100 = 400 ms
```

Trong khi tổng thời gian CPU/đồng hồ mà các hàm xử lý được instrument chỉ là `15 + 5 + 80 + 30 = 130 ms`. Tối ưu hàm `filter` từ 5 ms xuống 2 ms không giúp nhiều nếu queue và sink đang chiếm phần lớn đường đi.

Đây là ví dụ cho **một bản ghi, một đường đi tuần tự**; không được lấy số trên để suy ra percentile của cả hệ thống.

## 3. Phân biệt latency, throughput, lag và độ mới dữ liệu

| Khái niệm | Ý nghĩa | Đơn vị phổ biến |
| --- | --- | --- |
| Latency | Thời gian hoàn thành một lần xử lý/bản ghi theo ranh giới đã chọn | ms, s |
| Throughput | Khối lượng xử lý thành công trên mỗi đơn vị thời gian | records/s, MB/s |
| Queue depth/backlog | Số bản ghi đang chờ xử lý tại thời điểm đo | records |
| Consumer lag | Mức consumer chưa theo kịp nguồn; tùy hệ thống có thể tính bằng số offset/bản ghi hoặc thời gian | records, s |
| Data freshness/age | Tuổi dữ liệu so với thời điểm hiện tại hoặc thời điểm khả dụng của kết quả | s, phút |
| Job completion time | Thời gian từ bắt đầu đến kết thúc batch | s, phút |

Thông lượng cao không bảo đảm độ trễ thấp. Một batch gom 100.000 bản ghi có throughput tốt nhưng bản ghi đầu phải đợi cả batch hoàn thành. Ngược lại, xử lý từng bản ghi giúp giảm chờ nhưng có thể giảm throughput do overhead của I/O.

Theo **định luật Little**, trong hệ thống ổn định, `L = λ × W`, với `L` là số công việc trung bình trong hệ thống, `λ` là tốc độ đến trung bình và `W` là thời gian ở trong hệ thống trung bình. Quan hệ này hữu ích để phát hiện dấu hiệu queue tăng khi tốc độ đến lớn hơn khả năng xử lý, nhưng phải dùng cùng ranh giới và đơn vị; không áp cho một đợt tải tăng đột ngột, hệ thống không ổn định hoặc thay `W` bằng p95/p99.

## 4. Chọn đồng hồ đúng cho từng loại đo

### 4.1. Đo khoảng thời gian trong một JVM: `System.nanoTime()`

Trong Java, cách phổ biến để đo **elapsed time** của một đoạn code trong cùng process là:

```java
long start = System.nanoTime();
try {
    doWork();
} finally {
    long elapsedNanos = System.nanoTime() - start;
    // Ghi lại thời gian, kể cả khi doWork() ném exception.
}
```

`System.nanoTime()` cung cấp mốc đồng hồ đơn điệu phù hợp để lấy **hiệu** thời gian; giá trị tuyệt đối không phải thời điểm trên lịch và không dùng để so timestamp giữa hai máy/process khác nhau. Đơn vị nano-giây là **độ phân giải biểu diễn**, không khẳng định độ chính xác đến 1 ns.

Không dùng `System.currentTimeMillis()` để benchmark một đoạn xử lý ngắn vì đồng hồ ngày giờ có thể được hiệu chỉnh và độ phân giải không phù hợp. Ngược lại, để ghi “sự kiện xảy ra khi nào”, dùng `Instant.now()` hoặc timestamp có nguồn xác định.

### 4.2. Thời gian đi qua nhiều dịch vụ: `Instant` và đồng bộ đồng hồ

Khi event được tạo ở máy A và kết quả ở máy B, hiệu hai wall-clock timestamp chỉ đáng tin khi đồng hồ hai máy được đồng bộ tốt. Độ lệch clock, timezone, thời gian gán timestamp tại producer và độ trễ mạng có thể khiến tuổi sự kiện âm hoặc quá lớn.

Các quy tắc cần giữ:

1. Mang `eventTime`/timestamp nguồn cùng dữ liệu hoặc trace context nếu đo từ nguồn.
2. Ghi `ingestTime` tại ranh giới đầu vào; tài liệu hóa ai cấp thời gian này.
3. Dùng đồng hồ đơn điệu cho các duration **trong cùng process**.
4. Có giám sát độ lệch đồng hồ (clock skew) khi tính source-to-visible trên nhiều host.
5. Không dùng `eventTime` như mốc bắt đầu của “thời gian CPU xử lý”; nó có thể đại diện một giao dịch lịch sử được backfill nhiều ngày trước.

Trong event-time window, “tuổi sự kiện”, “sự kiện đến muộn” và “thời gian xử lý” là ba điều khác nhau. Sự kiện cũ 10 phút có thể được xử lý chỉ trong 3 ms; ngược lại, một sự kiện mới phát có thể chờ queue 10 giây.

## 5. Thiết kế sơ đồ đo từng công đoạn

Một pipeline có các bước chuẩn hóa, lọc, biến đổi, join, group và tổng hợp nên tách:

```mermaid
flowchart LR
    I["Source / read"] --> Q1["Queue wait"]
    Q1 --> N["Normalize"]
    N --> F["Filter"]
    F --> T["Transform"]
    T --> J["Join"]
    J --> A["Group & aggregate"]
    A --> Q2["Output wait"]
    Q2 --> O["Write / commit"]
    O --> V["Visible result"]
```

Mỗi ranh giới cần xác định:

- **Tên stage ổn định**: `read`, `normalize`, `filter`, `transform`, `join`, `aggregate`, `sink`, `queue_wait`.
- **Bắt đầu và kết thúc**: trước/ sau toàn bộ thao tác vật lý nào; có tính serialization, network, retry, blocking I/O hay không.
- **Khối lượng**: số bản ghi vào/ra, bytes, số khóa, partition, kích thước lô, số dòng join nở ra, bản ghi bị loại.
- **Kết quả**: success, error, timeout, canceled, retry; không chỉ đo các lần chạy thành công.
- **Dấu vết**: `jobId`, `traceId` hoặc `batchId` để nối các mốc khi điều tra một trường hợp cụ thể.

Đừng bỏ qua queue, backpressure, checkpoint, chờ lock và commit sink. Với tác vụ async, thời gian đăng ký callback rất ngắn trong khi công việc thực tế chạy lâu hơn; phải đặt timer **bên trong công việc được thực thi** hoặc dùng span có thời điểm hoàn tất chính xác.

## 6. Ví dụ Java 17: đo từng bước bằng Collections và Stream API

Ví dụ dưới đây mô phỏng batch nhỏ: chuẩn hóa đơn hàng, lọc giá trị âm, join thông tin vùng khách hàng và gom tổng doanh thu theo vùng. Mỗi bước được **materialize** thành một collection hoặc map riêng để dễ đo; toàn pipeline cũng có timer bao quanh.

Tạo file minh họa `LatencyPipelineDemo.java` trong dự án thực hành nếu cần chạy:

```java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.HashMap;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;
import java.util.stream.Collectors;

public class LatencyPipelineDemo {
    record Order(String id, String customerId, long amountCents) {}
    record Enriched(String id, String region, long amountCents) {}

    // Đo toàn bộ công việc bên trong Supplier, cả khi có exception.
    static <T> T timed(
            String stage,
            Supplier<T> work,
            Map<String, Long> stageNanos) {
        long start = System.nanoTime();
        try {
            return work.get();
        } finally {
            long duration = System.nanoTime() - start;
            stageNanos.merge(stage, duration, Long::sum);
        }
    }

    public static void main(String[] args) {
        List<Order> input = List.of(
                new Order("O1", " C1 ", 1500),
                new Order("O2", "C2", 2400),
                new Order("O3", "C1", -100),
                new Order("O4", "C3", 600));

        Map<String, String> customerRegion = Map.of(
                "C1", "NORTH",
                "C2", "SOUTH",
                "C3", "NORTH");

        Map<String, Long> stageNanos = new HashMap<>();
        long pipelineStart = System.nanoTime();

        List<Order> normalized = timed("normalize", () ->
                input.stream()
                    .map(o -> new Order(
                            o.id().strip(),
                            o.customerId().strip(),
                            o.amountCents()))
                    .toList(), stageNanos);

        List<Order> filtered = timed("filter", () ->
                normalized.stream()
                    .filter(o -> o.amountCents() >= 0)
                    .toList(), stageNanos);

        List<Enriched> enriched = timed("join", () ->
                filtered.stream()
                    .map(o -> new Enriched(
                            o.id(),
                            customerRegion.getOrDefault(o.customerId(), "UNKNOWN"),
                            o.amountCents()))
                    .toList(), stageNanos);

        Map<String, Long> totals = timed("aggregate", () ->
                enriched.stream()
                    .collect(Collectors.groupingBy(
                            Enriched::region,
                            TreeMap::new,
                            Collectors.summingLong(Enriched::amountCents))),
                stageNanos);

        long pipelineNanos = System.nanoTime() - pipelineStart;

        System.out.println("Output: " + totals);
        System.out.printf("Pipeline: %.3f ms%n",
                pipelineNanos / 1_000_000.0);
        stageNanos.entrySet().stream()
                .sorted(Map.Entry.comparingByKey())
                .forEach(entry -> System.out.printf("%s: %.3f ms%n",
                        entry.getKey(),
                        entry.getValue() / 1_000_000.0));
    }
}
```

Kết quả dữ liệu kỳ vọng là `{NORTH=2100, SOUTH=2400}` (đơn vị cent), vì đơn hàng âm bị loại. **Thời gian cụ thể không cố định**: phụ thuộc JVM, JIT, CPU, GC, hệ điều hành và tải. Đối chiếu đúng output trước khi phân tích hiệu năng; một pipeline bỏ bớt bản ghi để chạy nhanh hơn không phải tối ưu đúng.

### Điều gì được đo trong ví dụ?

- `normalize`: tạo danh sách mới có khóa được `strip()`.
- `filter`: tạo danh sách mới của các bản ghi hợp lệ.
- `join`: tra cứu `Map` rồi tạo `Enriched`.
- `aggregate`: gom nhóm và cộng tiền.
- `pipelineNanos`: từ trước `normalize` đến sau `aggregate`; bao gồm cả overhead gọi hàm, cấp phát và ghi nhận timer.

Dữ liệu `input` đã có trong RAM, nên **không** gồm đọc file, kết nối JDBC/broker, xếp hàng, ghi output, lưu trữ bền vững hoặc hiển thị kết quả. Một benchmark E2E thực tế phải thêm những ranh giới cần đo theo SLA.

Đo ở đây là **một mẫu thời gian cho mỗi stage của mỗi lần chạy batch**, không phải một mẫu cho từng record. Vì `Stream` thực thi lười (*lazy*), nếu chỉ đo thời gian tạo `stream.map(...)` mà chưa chạy terminal operation thì ta đo việc dựng pipeline, không đo phép biến đổi. `toList()` và `collect(...)` trong ví dụ buộc xử lý thật sự diễn ra.

Materialize sau mỗi stage giúp hiểu bài nhưng tạo thêm collection và chi phí bộ nhớ; khi tối ưu code production có thể gộp các phép biến đổi trong một stream. Lúc đó thời gian per-stage nên được đo trong từng hàm xử lý phần tử, hoặc bằng tracing/profiling phù hợp, đồng thời cân nhắc overhead và khả năng xử lý song song.

## 7. Đo thời gian chờ và thực thi ở pipeline bất đồng bộ

Đối với worker có hàng đợi, **service time** là từ khi worker bắt đầu xử lý đến khi xong; **queue wait** là từ khi đưa vào queue đến khi worker lấy ra. Hai khoảng này phải được đo tách biệt. Một cách với queue nội bộ **trong cùng JVM**:

```java
record Envelope<T>(T payload, long enqueuedAtNanos) {}

// Producer: lưu mốc trước khi đưa vào queue.
Envelope<String> item = new Envelope<>("payload", System.nanoTime());
queue.put(item); // queue là BlockingQueue<Envelope<String>>

// Consumer: khi đã lấy ra item.
Envelope<String> next = queue.take();
long queueWaitNanos = System.nanoTime() - next.enqueuedAtNanos();
long processStart = System.nanoTime();
try {
    process(next.payload());
} finally {
    long processNanos = System.nanoTime() - processStart;
    recordQueueWait(queueWaitNanos);
    recordProcessing(processNanos);
}
```

Các biến `queue`, `process` và hàm `record...` là thành phần ứng dụng giả định; đoạn này minh họa vị trí đặt timer, không phải chương trình độc lập. `queue.put` có thể **chờ vì queue đầy**; thời gian producer bị chặn đó cần đo riêng nếu nằm trong E2E. Nếu muốn phân biệt “đã enqueue thành công” và “đợi trong queue”, ghi timestamp tại thời điểm thực sự enqueue, không chỉ ngay trước lời gọi có thể bị block.

Không gửi giá trị `System.nanoTime()` qua Kafka, database hay từ process khác rồi lấy hiệu để tính duration: hai process không chia sẻ mốc monotonic. Để đo queue wait xuyên service, dùng timestamp thời gian thực từ producer/consumer cùng giả định đồng bộ đồng hồ hoặc tracing có điều chỉnh sai lệch.

Với `CompletableFuture`, hãy đặt timer **trong** callback và ghi thời điểm future hoàn thành:

```java
long registeredAt = System.nanoTime();
CompletableFuture<Result> result = CompletableFuture.supplyAsync(() -> {
    long workStart = System.nanoTime();
    try {
        return performProcessing();
    } finally {
        recordStage(System.nanoTime() - workStart);
    }
}, executor);

result.whenComplete((value, error) ->
        recordAsyncTotal(System.nanoTime() - registeredAt));
```

`Result`, `performProcessing`, `recordStage`, `recordAsyncTotal` và `executor` biểu diễn API của ứng dụng. Thời gian `registeredAt` đến completion gồm xếp hàng executor và xử lý; `workStart` đến khi kết thúc phần chạy của supplier mới là service time. Trong pipeline có retry, test cả thời gian đợi giữa các lần retry.

## 8. Thống kê phân bố: trung bình là chưa đủ

Dữ liệu xử lý thường có đuôi dài: đa số bản ghi nhanh nhưng một số bị chờ lock, đọc đĩa, GC hoặc remote join chậm. Cần giữ **histogram hoặc sketch** để quan sát phân bố thời gian theo cửa sổ xác định.

| Thống kê | Ý nghĩa | Khi hữu ích |
| --- | --- | --- |
| Count | Số lần đo hợp lệ | Đánh giá độ tin cậy của mẫu và mức tải. |
| Mean | Tổng thời gian / số mẫu | Dự toán tài nguyên, tính toán tổng chi phí xử lý. |
| p50 | Khoảng 50% mẫu có latency nhỏ hơn hoặc bằng giá trị này | Trải nghiệm thông thường. |
| p90/p95 | Khoảng 90%/95% mẫu nằm dưới ngưỡng tương ứng | Theo dõi chậm phổ biến và mục tiêu SLO. |
| p99 | Khoảng 99% mẫu nằm dưới ngưỡng tương ứng | Phát hiện đuôi dài; nhạy với spike và số mẫu. |
| Max | Lần đo lớn nhất trong cửa sổ | Điều tra trường hợp bất thường; dễ nhiễu. |
| Error/timeout count | Số xử lý không thành công | Tránh biểu đồ “đẹp” do chỉ tính ca thành công. |

Ví dụ 100 bản ghi, 99 bản mất 10 ms và một bản mất 2.000 ms. Trung bình là `(99 × 10 + 2000) / 100 = 29,9 ms`, nhưng người nhận bản chậm phải chờ 2 giây. Nên xem cả histogram, p95/p99 và số lượng timeout.

**Cần nói rõ cách tính percentile:** Với tập 100 phần tử được sắp tăng và quy tắc nearest-rank, p99 là phần tử thứ 99, tức 10 ms trong ví dụ; phần tử chậm nhất chỉ thể hiện ở max/p100. Các thư viện khác có thể nội suy khác. Vì vậy, luôn đi kèm kích thước mẫu và định nghĩa histogram/quantile.

Lưu ý:

- Không cộng các p95 của từng stage rồi coi là p95 E2E; từng stage có thể chậm trên các record khác nhau.
- Không lấy p95 E2E trừ p95 của `join` để suy ra p95 của các công đoạn còn lại.
- Không tính p99 từ vài mẫu hoặc thay đổi cấu hình histogram mà không ghi nhận.
- Thống kê phải phân biệt những ranh giới khác nhau như `enqueue-to-commit` và `process-only`.
- Nếu chỉ ghi nhận ca thành công, latency có thể giảm giả tạo khi nhiều ca chậm bị timeout hoặc hủy.

Hệ thống có Prometheus, Micrometer, OpenTelemetry Metrics, HdrHistogram hoặc cơ chế tương đương có thể ghi histogram để tổng hợp theo thời gian. Cần chọn đơn vị và bucket/range phù hợp SLO; sử dụng định dạng và phiên bản thư viện thực tế khi triển khai.

## 9. Tên metric, nhãn và chi phí quan sát

Một bộ metric tối thiểu hữu ích cho pipeline:

| Metric gợi ý | Loại | Nhãn có giới hạn số giá trị |
| --- | --- | --- |
| `pipeline_e2e_duration_seconds` | Histogram | pipeline, environment, result |
| `pipeline_stage_duration_seconds` | Histogram | pipeline, stage, result |
| `pipeline_queue_wait_seconds` | Histogram | pipeline, queue |
| `pipeline_records_total` | Counter | pipeline, stage, outcome |
| `pipeline_inflight_records` | Gauge | pipeline, stage |
| `pipeline_queue_depth` | Gauge | queue, consumer_group |
| `pipeline_batch_duration_seconds` | Histogram | pipeline, result |
| `pipeline_checkpoint_failures_total` | Counter | pipeline, job |

Đây là **tên minh họa**, phải căn chỉnh conventions và đơn vị của hệ thống metric hiện có. Kết hợp latency với `input_count`, `output_count`, error, queue depth, consumer lag và bytes để biết stage chậm vì khối lượng, I/O hay tắc nghẽn.

Không dùng `eventId`, `orderId`, `userId`, timestamp chính xác hoặc trace ID làm **label của metric** vì tạo số chuỗi thời gian cực lớn; đặt chúng vào log/trace có giới hạn và chính sách bảo vệ dữ liệu. `stage` và `outcome` nên là tập giá trị hữu hạn. Nếu cần phân tích chi tiết một event, dùng trace có correlation ID và sampling thay vì bùng nổ nhãn histogram.

Việc ghi từng phần tử ở mức nano-giây có thể tự gây overhead, cấp phát và contention; nhiều worker ghi chung một bộ đếm có thể tạo cổ chai mới. Với khối lượng lớn, ghi mẫu có kiểm soát, histogram hiệu quả, phân tách theo stage thật sự có giá trị và luôn đo **overhead của phép đo**.

## 10. Span, trace và critical path ở pipeline phân tán

Trong pipeline phân tán, một kết quả có thể phụ thuộc nhiều worker, database, RPC và sink. Có thể liên kết các sự kiện qua `traceId`/span context và dùng trace để biết đường đi thực tế.

```mermaid
flowchart TB
    P["Trace: ingest → kết quả khả dụng"]
    P --> A["Read event"]
    P --> B["Join lookup"]
    P --> C["Aggregate"]
    P --> D["Sink commit"]
    B --> B1["DB read A"]
    B --> B2["DB read B"]
    C --> C1["Worker partition 1"]
    C --> C2["Worker partition 2"]
```

Nếu hai truy vấn join A và B chạy đồng thời, stage join thường chờ kết quả **chậm nhất**. Nếu worker partition 1 và 2 xử lý song song, thời gian chờ hoàn thành toàn bộ aggregation bị chi phối bởi worker chậm hoặc bước đồng bộ cuối. **Tổng thời gian của tất cả span không bằng elapsed E2E**: các span lồng nhau và song song có thể chồng lấp.

Vì vậy:

1. Dùng parent/child span theo quan hệ nhân quả; mang context qua thread pool, message và RPC nơi framework cho phép.
2. Đo thời gian các đoạn **chờ**, bao gồm queue, network, barrier, checkpoint, lock và retries.
3. Phân biệt thời gian *inclusive* (gồm phần tử con) và *exclusive* (phần chỉ của stage); tránh đếm hai lần.
4. Xác định **critical path**: chuỗi chờ và công việc quyết định mốc hoàn thành E2E, đặc biệt khi có fan-out/fan-in.
5. Có chính sách tracing và sampling để không làm hệ thống chậm thêm và vẫn giữ các trace lỗi/chậm hữu ích.

Trong các service khác host, duration nội bộ của mỗi span có thể đúng hơn hiệu timestamp giữa hai hệ thống bị lệch clock. Trace viewer có thể hỗ trợ hiệu chỉnh, nhưng không nên suy ra thứ tự chính xác từ wall clock chưa đồng bộ.

## 11. Thiết lập latency budget có thể hành động

Giả sử mục tiêu sản phẩm đặt ra là **95% sự kiện có kết quả sẵn dùng trong tối đa 800 ms**, tính từ lúc producer phát sự kiện đến khi consumer có thể đọc kết quả. Đây là một **SLO giả định** dùng để học cách thiết kế budget.

Để điều tra, tách các thành phần trên đường tuần tự của một bản ghi mẫu:

| Thành phần | Thời gian quan sát của bản ghi mẫu |
| --- | ---: |
| Input queue | 120 ms |
| Normalize + filter | 30 ms |
| Transform + join | 110 ms |
| Aggregate | 70 ms |
| Output queue | 80 ms |
| Sink và commit | 160 ms |
| Network/overhead khác | 60 ms |
| **E2E bản ghi mẫu** | **630 ms** |

Trong mẫu đó còn 170 ms so với ngưỡng 800 ms. Nhưng **630 ms không phải p95** và tổng các p95 stage không tạo ra p95 E2E. Để đánh giá SLO, lấy **phân bố E2E thực tế** của các bản ghi theo ranh giới SLA, trong cùng khoảng thời gian và có lượng mẫu đủ lớn.

Một stage budget riêng có thể dùng để định tuyến cảnh báo và giao người phụ trách, nhưng cần kiểm tra lại ảnh hưởng của stage đó trên critical path, phân bố tải và các công đoạn chạy song song. Khi p95 E2E vi phạm, mở trace của các ca chậm, so queue wait, thời gian DB/sink, load, retry rồi mới chọn tối ưu.

## 12. Đo riêng batch: thời gian job và độ trễ từng bản ghi

Batch thường có các mốc:

```text
scheduled → job_started → read_done → transform_done
          → join_done → aggregate_done → commit_done
```

Thời gian `job_started → commit_done` là job duration. Nếu job được lên lịch lúc 01:00 nhưng thực tế 01:10 mới chạy, scheduler wait 10 phút cần đo riêng. Nếu một record đến hệ thống lúc 00:05 nhưng batch 01:00 mới xử lý, tuổi dữ liệu khi khả dụng lớn hơn job duration đáng kể.

Các phép đo quan trọng:

- Tổng thời gian mỗi job, stage và thời gian chờ slot/worker.
- Số record/byte đọc, bị filter, join ra và ghi thành công.
- Throughput theo stage, ví dụ records/s và MB/s, kèm kích thước dữ liệu.
- Thời gian spill ra disk, đọc/ghi từ storage, sort/shuffle nếu dùng engine phân tán.
- Phân bố độ trễ theo batch size và partition, không so trực tiếp job 1.000 record với job 100 triệu record.

Để benchmark hợp lý, dùng cùng input, cùng schema, cùng ranh giới đo và cấu hình môi trường; báo cáo cả độ lớn output. Một bước join có vẻ nhanh hơn chỉ vì mất khóa hoặc bỏ bản ghi phải bị phát hiện qua kiểm thử correctness.

## 13. Đo riêng streaming: queue, lag, window và backpressure

Streaming cần quan sát ba dòng thời gian khác nhau: thời điểm sự kiện ở nguồn, thời điểm pipeline tiếp nhận và thời điểm kết quả có thể dùng được.

**Các trường hợp cần thử:**

- **Tải ổn định**: đo p50/p95/p99 E2E và queue wait trên nhiều partition.
- **Burst**: tăng đột ngột input rate, quan sát queue depth, in-flight, consumer lag và thời gian hồi phục.
- **Backpressure**: sink chậm hoặc down khiến upstream phải chờ; xác định stage phát sinh thời gian chờ.
- **Late event**: bản ghi có event time cũ đến sau watermark; xác định nó bị bỏ, side output hay cập nhật lại cửa sổ.
- **Restart/checkpoint**: đo thời gian dừng, restore state, replay và bắt kịp backlog; tránh chỉ đo các bản ghi thành công trước crash.
- **Skew**: một partition hoặc khóa nóng chậm hơn phần còn lại; percentile tổng thể có thể che khuất nhóm dữ liệu quan trọng.

Nếu aggregation theo cửa sổ chờ watermark trước khi phát **kết quả cuối**, độ trễ tới kết quả cuối có thể lớn hơn rất nhiều thời gian CPU của mỗi sự kiện. Cần phân biệt `first-result latency` với `final-window latency`, đặc biệt khi một window cho phép late updates.

Nếu áp dụng sampling, chọn cách sao cho các bản ghi bị queue lâu, lỗi và timeout không biến mất khỏi phép đo. Có thể tính additional metric **freshness** cho latest successful output theo nghiệp vụ, không đánh đồng freshness với consumer lag dạng offset.

## 14. Thu thập số liệu trong điều kiện có thể so sánh

Một phép đo có ý nghĩa cần kiểm soát cả dữ liệu và môi trường:

| Yếu tố | Điều cần ghi lại |
| --- | --- |
| Dataset | Số record, bytes, tỷ lệ filter, độ dài chuỗi, số key, phân bố skew, cardinality join, tỷ lệ null |
| Runtime | JDK, vendor, heap, GC, CPU, RAM, số thread và giới hạn container |
| Build | Commit, cấu hình benchmark, version framework/connector, build tối ưu |
| I/O | Local/remote storage, DB pool, latency network, cache warm/cold, batch size |
| Tải | Input rate, đồng thời, số partition, kích cỡ queue, thời gian chạy |
| Kết quả | Throughput, latency distribution, error/timeout, CPU, GC, allocation, bytes, backlog |
| Quy trình | Thời gian warm-up, số lượt thử, cách reset dữ liệu và điều kiện chấp nhận |

Java có JIT compilation, class loading và GC. Lần chạy đầu thường khác sau warm-up; chạy một vòng rồi chốt “mất 2 ms” dễ gây kết luận sai. Với microbenchmark thuần Java nên dùng công cụ chuyên dụng như JMH nếu phù hợp; đo end-to-end vẫn cần kiểm thử trên pipeline và hạ tầng gần môi trường thực.

Phân biệt phép đo với **profiling**: timer cho biết stage nào lâu; CPU profiler, allocation profiler, GC log, thread dump, network/database tracing giúp biết *vì sao*. Tối ưu sau khi có giả thuyết và phép đo lặp lại được.

## 15. Chẩn đoán các tình huống chậm điển hình

| Quan sát | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| E2E tăng, service time từng stage ổn định | Queue/backpressure hoặc chờ external dependency | Xem queue wait, backlog, sink commit và input rate. |
| `join` tăng khi key cardinality tăng | Lookup tốn kém, thiếu index, cache miss, join fan-out | Theo dõi lượt lookup, số hàng join, DB query và cache hit. |
| p50 ổn định, p99 tăng mạnh | GC pause, lock contention, I/O chậm, partition skew | Đối chiếu trace ca chậm với GC, thread/DB/partition metrics. |
| Batch duration giảm nhưng output count cũng giảm | Filter sai, mất record, lỗi parse bị bỏ qua | Chạy kiểm thử dữ liệu vàng và đối soát input/output. |
| Throughput tăng nhưng freshness xấu | Tăng batch size hoặc window chờ lâu | Đo source-to-visible thay vì chỉ service time. |
| CPU thấp nhưng latency cao | Chờ queue, lock, I/O, network hoặc external RPC | Đo blocked time và critical path. |
| Tổng thời gian các stage lớn hơn E2E | Stage chồng lấp, async/song song, parent-child bị đếm lặp | Dùng trace timeline, xác định inclusive/exclusive duration. |
| Metric latency tốt hơn khi error rate tăng | Đo thiếu timeout/cancel hoặc loại bỏ ca chậm | Thống kê cả success, failure, timeout và số input. |

Không thay đổi một lúc JDK, framework, số worker và schema rồi dùng một biểu đồ duy nhất để kết luận nguyên nhân. Ghi baseline, đổi có kiểm soát, đo lại trong cùng điều kiện, kiểm tra độ đúng dữ liệu và chỉ triển khai thay đổi đã được xác minh.

## 16. Bài thực hành: tìm stage gây trễ

Một pipeline đọc đơn hàng, chuẩn hóa, lọc, join khách hàng, aggregate theo khu vực và ghi vào database. Dữ liệu theo cửa sổ tải 5 phút:

| Thành phần | p95 đo được |
| --- | ---: |
| E2E từ enqueue input đến commit sink | 1.800 ms |
| Service time normalize | 12 ms |
| Service time filter | 3 ms |
| Service time join | 150 ms |
| Service time aggregate | 35 ms |
| Service time sink | 200 ms |
| Input queue wait | 1.100 ms |
| Output queue wait | 90 ms |

Các câu hỏi cần giải:

1. Có thể kết luận `join` là nút thắt vì 150 ms lớn hơn normalize 12 ms không? Nêu thêm metric cần kiểm tra.
2. Vì sao không cộng các p95 của từng stage để chứng minh p95 E2E bằng tổng đó?
3. Nếu tăng worker giúp queue wait p95 giảm nhưng sink p99 tăng, cần đo thêm gì để quyết định có giữ thay đổi?
4. Nếu `eventTime` của dữ liệu là ba giờ trước do backfill, có được coi đó là ba giờ “thời gian xử lý” không?
5. Khi một record bị filter đúng nghiệp vụ, nên ghi nhận completion thế nào để không làm méo metric E2E?

**Hướng giải:** Input queue wait 1.100 ms là tín hiệu đáng chú ý, nhưng chưa đủ kết luận: cần quan sát input rate, worker utilization, queue depth, partition skew và tốc độ sink theo thời gian. p95 của các stage không nhất thiết thuộc cùng một record, nên không thể cộng để tạo E2E p95. Tăng worker có thể đẩy tải sang sink và làm đuôi độ trễ xấu đi; cần nhìn trace, histogram E2E, error và throughput. Backfill phải phân biệt dữ liệu cũ với processing latency. Record bị filter cần có trạng thái đã xử lý theo policy và mốc kết thúc tương ứng.

## 17. Checklist đo và báo cáo hiệu năng

Trước khi công bố “pipeline đạt mục tiêu”, cần xác nhận:

1. **Ranh giới E2E** được mô tả rõ cho từng loại outcome: success, filtered, error, timeout, retry, window update.
2. **Clock** phù hợp: monotonic trong process, wall clock giữa dịch vụ có đánh giá sai lệch.
3. **Stage** có tên và ranh giới nhất quán; queue, I/O, checkpoint và commit được đo khi thuộc đường đi.
4. **Phân bố latency** có count, p50, p95, p99, histogram và cửa sổ tính; đồng thời ghi error/timeout.
5. **Hiệu năng kèm tính đúng**: số record, key, tổng hợp và invariants được đối soát với dữ liệu vàng.
6. **Môi trường và workload** đủ thông tin để tái lập; có warm-up và phép thử đủ dài.
7. **Mức tải thực** được kiểm chứng: burst, skew, backpressure, retries, restart và phục hồi.
8. **Overhead của instrumentation** được đánh giá; nhãn metric có cardinality giới hạn.
9. **Critical path** và điều kiện hoàn tất được xác định khi có async, song song hoặc phân tán.
10. **SLO** được đánh giá bằng phân bố E2E thực tế trên đúng đối tượng, không suy luận từ tổng percentile stage.

## 18. Ghi nhớ

Đo hiệu năng pipeline của **DATA_PROCESSING** cần hai góc nhìn bổ trợ: độ trễ **toàn luồng** cho biết người tiêu thụ dữ liệu phải chờ bao lâu; thời gian **từng công đoạn và hàng đợi** cho biết chỗ nào đang tiêu tốn hoặc chặn thời gian. Trong Java, dùng `System.nanoTime()` để đo duration trong cùng JVM, buộc Stream API thực thi thật trước khi kết luận, ghi histogram thay vì chỉ trung bình và đọc trace theo critical path khi có xử lý song song/phân tán. Bất kỳ cải thiện hiệu năng nào cũng phải đi cùng kiểm chứng kết quả dữ liệu và điều kiện đo có thể lặp lại.
