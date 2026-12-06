# Gauge: ghi nhận giá trị tức thời khi không phù hợp cộng gộp

Trong ứng dụng Java/Spring Boot, nhiều đại lượng vận hành biểu diễn trạng thái tại một thời điểm: số tác vụ đang nằm trong hàng đợi, số kết nối database đang mở, dung lượng bộ nhớ đang sử dụng hoặc số worker hiện hoạt. Các giá trị này có thể tăng hoặc giảm. Cộng tất cả lần quan sát theo thời gian sẽ không tạo ra một tổng có ý nghĩa.

OpenTelemetry dùng **Gauge** cho phép đo không cộng gộp, thể hiện giá trị được quan sát tại một thời điểm. Trong OpenTelemetry Java, cách dùng phổ biến là `ObservableGauge`: ứng dụng đăng ký callback, SDK gọi callback khi thu thập metrics và callback ghi snapshot hiện tại. Cách này khác với Counter, nơi mã ứng dụng gọi `add` khi có sự kiện, và khác với UpDownCounter, nơi mã ứng dụng ghi các thay đổi tăng hoặc giảm.

## 1. Gauge biểu diễn trạng thái tức thời

Gauge trả lời câu hỏi “giá trị hiện tại được quan sát là bao nhiêu?” Ví dụ:

- Hàng đợi email hiện có 42 tác vụ đang chờ.
- Connection pool hiện có 8 kết nối đang hoạt động.
- JVM hiện đang sử dụng khoảng 640 MiB heap.
- Có 12 worker đang bận xử lý.

Nếu hàng đợi tăng từ 20 lên 42 rồi giảm còn 11, các điểm đo lần lượt là 20, 42 và 11. Không cộng chúng thành 73; tổng đó không mô tả trạng thái của hàng đợi ở bất kỳ thời điểm nào.

```mermaid
flowchart LR
    A[Trạng thái tại t1: 20] --> G[ObservableGauge]
    B[Trạng thái tại t2: 42] --> G
    C[Trạng thái tại t3: 11] --> G
    G --> D[Các snapshot theo thời gian]
```

Gauge có thể tăng, giảm hoặc giữ nguyên. Điều quan trọng là mỗi lần ghi nhận là một quan sát giá trị, không phải một lượng cần cộng dồn vào các lần trước.

## 2. Khi nào chọn Gauge?

Chọn instrument dựa trên ý nghĩa của đại lượng và cách ứng dụng có thể quan sát nó.

| Instrument | Cách ghi nhận | Dùng khi | Ví dụ |
|---|---|---|---|
| Counter | Cộng lượng không âm bằng `add` | Đếm tổng sự kiện hoặc lượng phát sinh | Tổng request hoàn tất, đơn hàng tạo mới |
| UpDownCounter | Ghi thay đổi tăng/giảm bằng `add` | Theo dõi đại lượng cộng gộp có thể tăng và giảm | Số request đang xử lý được tăng khi bắt đầu và giảm khi kết thúc |
| Gauge | Ghi snapshot không cộng gộp khi collection | Đọc giá trị trạng thái tại thời điểm thu thập | Độ sâu hàng đợi, heap đang dùng, kết nối hiện có |
| Histogram | Ghi từng mẫu để tổng hợp phân bố | Đo phân bố của đại lượng qua nhiều lần thực hiện | Thời gian request, kích thước payload |

### Gauge hay UpDownCounter?

Hai instrument này đều có thể biểu diễn giá trị lên xuống, nhưng cách tạo dữ liệu khác nhau:

- Dùng **UpDownCounter** khi ứng dụng biết từng thay đổi: request bắt đầu thì `add(1)`, request kết thúc thì `add(-1)`. SDK tổng hợp các thay đổi để có số lượng đang hoạt động.
- Dùng **Gauge** khi ứng dụng đọc trạng thái hiện tại từ một nguồn có sẵn: connection pool báo hiện có bao nhiêu kết nối, queue báo hiện có bao nhiêu phần tử hoặc runtime cung cấp snapshot bộ nhớ.

Ví dụ, số request đang xử lý có thể đo bằng UpDownCounter nếu mọi đường bắt đầu/kết thúc đều được instrument chính xác. Nếu lấy số lượng hiện tại trực tiếp từ executor hoặc server runtime tại mỗi lần collection, ObservableGauge thường phù hợp hơn.

Không chọn Gauge chỉ vì đại lượng có thể giảm. Hãy hỏi liệu ứng dụng đang ghi nhận các thay đổi hay đọc một snapshot. Đây là điểm phân biệt quan trọng nhất.

## 3. ObservableGauge trong OpenTelemetry Java

OpenTelemetry Java cung cấp Gauge thông qua API quan sát bất đồng bộ (asynchronous/observable). Thay vì gọi `record` ở mọi nơi trong mã nghiệp vụ, ứng dụng đăng ký callback bằng `buildWithCallback`. Metric reader của SDK gọi callback khi đến thời điểm thu thập dữ liệu.

Ví dụ một hàng đợi có phương thức `size()`:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Meter;

public final class QueueMetrics {
    public QueueMetrics(Meter meter, TaskQueue queue) {
        meter.gaugeBuilder("worker.queue.depth")
                .ofLongs()
                .setDescription("Số tác vụ hiện đang chờ trong hàng đợi")
                .setUnit("{task}")
                .buildWithCallback(measurement ->
                        measurement.record(
                                queue.size(),
                                Attributes.of(
                                        AttributeKey.stringKey("queue.name"),
                                        "email")));
    }
}
```

Callback đọc `queue.size()` tại thời điểm SDK thu thập và ghi một điểm dữ liệu. Mã nghiệp vụ không cần gọi `record` mỗi khi queue thay đổi. SDK sẽ quan sát snapshot theo chu kỳ collection do metric reader cấu hình.

### Gauge số thực

Khi giá trị có phần thập phân, dùng dạng double:

```java
meter.gaugeBuilder("jvm.memory.utilization")
        .setDescription("Tỷ lệ bộ nhớ heap đang sử dụng")
        .setUnit("1")
        .buildWithCallback(measurement -> {
            double used = runtime.totalMemory() - runtime.freeMemory();
            double max = runtime.maxMemory();
            double ratio = max > 0 ? (double) used / max : 0.0;
            measurement.record(ratio);
        });
```

Đơn vị `1` biểu thị tỷ lệ không có thứ nguyên; giá trị `0.75` tương ứng 75%. Không ghi `75` nếu tên metric và convention quy định giá trị ratio từ 0 đến 1. Với metric runtime chuẩn, ưu tiên tên và ý nghĩa theo OpenTelemetry Semantic Conventions khi có định nghĩa phù hợp.

## 4. Callback được gọi khi thu thập, không phải khi trạng thái đổi

`buildWithCallback` đăng ký một callback với instrument. Callback được SDK gọi khi reader thu thập metric, ví dụ theo chu kỳ của `PeriodicMetricReader` hoặc khi một reader yêu cầu collection. Do đó:

- Callback không chạy ngay khi constructor tạo Gauge.
- Thời điểm callback chạy do SDK/reader quản lý, không phải do mỗi lần queue thay đổi.
- Gauge phản ánh snapshot tại thời điểm callback đọc nguồn dữ liệu.
- Nếu nguồn thay đổi giữa hai lần collection, dashboard chỉ thấy các điểm đã được thu thập; trạng thái trung gian có thể không xuất hiện.
- Nếu callback không ghi observation cho một lần collection, backend có thể không nhận điểm mới cho chuỗi đó ở lần tương ứng.

Chu kỳ collection cần phù hợp với tốc độ thay đổi và yêu cầu cảnh báo. Thu thập quá thưa có thể bỏ lỡ đỉnh ngắn; thu thập quá dày làm tăng overhead và lượng dữ liệu. Không thể coi Gauge là luồng sự kiện đầy đủ của mọi thay đổi trạng thái.

## 5. Một callback có thể ghi nhiều chuỗi dữ liệu

Callback có thể ghi nhiều observation với các attributes khác nhau, ví dụ số kết nối theo trạng thái hoặc độ sâu của nhiều hàng đợi:

```java
meter.gaugeBuilder("db.pool.connections")
        .ofLongs()
        .setDescription("Số kết nối database theo trạng thái")
        .setUnit("{connection}")
        .buildWithCallback(measurement -> {
            measurement.record(pool.activeConnections(),
                    Attributes.of(
                            AttributeKey.stringKey("pool.state"), "active"));
            measurement.record(pool.idleConnections(),
                    Attributes.of(
                            AttributeKey.stringKey("pool.state"), "idle"));
        });
```

Mỗi observation có một bộ attributes để phân biệt chuỗi dữ liệu. Các giá trị như `active` và `idle` có tập giá trị nhỏ, phù hợp cho việc phân nhóm. Không đưa connection ID, request ID hoặc tên người dùng vào attributes của Gauge nếu chúng tạo cardinality cao.

Khi có nhiều instance ứng dụng, mỗi instance sẽ phát snapshot cho chính nó. Dashboard có thể hiển thị từng instance, lấy max/avg hoặc tổng hợp theo ý nghĩa nghiệp vụ. Không mặc định cộng các Gauge từ nhiều instance: tổng độ sâu queue chỉ có ý nghĩa nếu các queue là các phần độc lập của cùng một đại lượng; heap utilization dạng ratio thường cần xem theo instance hoặc dùng phép tổng hợp được thiết kế rõ ràng.

## 6. Callback phải nhanh, an toàn và không gây side effect

Callback được gọi trong quá trình collection. Nếu callback chậm hoặc bị block, quá trình thu thập metrics có thể bị trễ và ảnh hưởng các instrument khác. Vì vậy:

- Đọc từ nguồn dữ liệu cục bộ, cache hoặc snapshot thread-safe nếu có thể.
- Tránh gọi HTTP, database hoặc message broker chỉ để lấy giá trị Gauge.
- Không thực hiện công việc nặng, chờ lock lâu hoặc chờ future trong callback.
- Không thay đổi trạng thái nghiệp vụ hoặc tăng/giảm bộ đếm chỉ vì callback được gọi.
- Xử lý lỗi đọc nguồn dữ liệu theo cách có kiểm soát; không để một lỗi tùy tiện làm hỏng toàn bộ collection.
- Giữ callback ngắn và có thời gian thực thi dự đoán được.

Ví dụ không nên làm:

```java
meter.gaugeBuilder("remote.inventory.available")
        .buildWithCallback(measurement -> {
            // Không tốt: callback collection bị phụ thuộc vào mạng.
            long available = inventoryClient.fetchAvailableStock();
            measurement.record(available);
        });
```

Thay vào đó, cập nhật snapshot từ luồng đồng bộ dữ liệu riêng rồi để callback đọc giá trị đã có:

```java
AtomicLong availableStock = new AtomicLong();

// Luồng đồng bộ cập nhật snapshot khi nhận dữ liệu mới.
// Callback metrics chỉ đọc giá trị hiện có.
meter.gaugeBuilder("inventory.available")
        .ofLongs()
        .buildWithCallback(measurement ->
                measurement.record(availableStock.get()));
```

`AtomicLong` giúp việc đọc/ghi giá trị an toàn giữa các thread. Nếu snapshot gồm nhiều trường cần nhất quán với nhau, dùng một immutable snapshot được thay thế nguyên tử thay vì đọc từng trường mutable riêng lẻ.

## 7. Chọn kiểu số, đơn vị và tên Gauge

Gauge thường dùng `Long` cho số lượng nguyên như queue depth, số kết nối hoặc số worker; dùng `Double` cho ratio, phần trăm, nhiệt độ hoặc đại lượng có phần thập phân.

| Metric | Kiểu | Đơn vị gợi ý | Ý nghĩa |
|---|---|---|---|
| `worker.queue.depth` | Long | `{task}` | Số tác vụ hiện có trong queue |
| `db.pool.connections` | Long | `{connection}` | Số kết nối theo trạng thái |
| `jvm.memory.used` | Long | `By` | Dung lượng bộ nhớ đang dùng |
| `jvm.memory.utilization` | Double | `1` | Tỷ lệ sử dụng bộ nhớ từ 0 đến 1 |
| `worker.threads.active` | Long | `{thread}` | Số worker thread đang hoạt động |

Tên metric nên mô tả đại lượng, dùng chữ thường và namespace ổn định. Dùng Resource attributes như `service.name`, `service.version` và `deployment.environment.name` để nhận diện dịch vụ và môi trường thay vì nhúng chúng vào metric name.

Đơn vị phải khớp giá trị callback ghi ra. Với bộ nhớ, dùng byte (`By`); với số lượng, dùng đơn vị dạng `{task}` hoặc `{connection}`; với ratio, dùng `1`. Tên, mô tả và đơn vị cần được giữ ổn định để dashboard và alert không đổi ý nghĩa giữa các phiên bản.

## 8. Gauge không phải Counter và không có semantics cộng dồn

Counter và UpDownCounter là các phép đo cộng gộp. Gauge là phép đo không cộng gộp. Điều này ảnh hưởng cách backend xử lý nhiều điểm và nhiều instance:

- Không tính tổng các snapshot Gauge theo thời gian để suy ra tổng sự kiện.
- Không lấy chênh lệch Gauge như thể đó là số sự kiện phát sinh, trừ khi nghiệp vụ định nghĩa rõ phép tính đó.
- Không kỳ vọng Gauge có delta/cumulative temporality như Sum aggregation của Counter.
- Khi có nhiều instance, chọn phép tổng hợp theo ý nghĩa: max queue depth, average utilization, hoặc hiển thị từng instance.

Ví dụ, heap used tại thời điểm 10:00 là 600 MiB và 10:01 là 650 MiB. Không cộng thành 1.250 MiB; giá trị 650 MiB là snapshot mới hơn. Nếu cần tổng lượng cấp phát hoặc số byte đã xử lý, cần một phép đo tích lũy khác có semantics phù hợp.

## 9. Vòng đời instrument và ứng dụng Spring Boot

Instrument Gauge nên được đăng ký một lần khi khởi tạo thành phần metrics và tồn tại trong vòng đời ứng dụng. Không tạo Gauge mới mỗi lần request hoặc mỗi lần callback. Trong Spring Boot, có thể đăng ký trong bean quản lý metrics:

```java
@Component
public final class WorkerQueueMetrics {
    public WorkerQueueMetrics(OpenTelemetry openTelemetry, TaskQueue queue) {
        Meter meter = openTelemetry.getMeter("com.acme.worker", "1.0.0");

        meter.gaugeBuilder("worker.queue.depth")
                .ofLongs()
                .setDescription("Số tác vụ đang chờ")
                .setUnit("{task}")
                .buildWithCallback(measurement ->
                        measurement.record(queue.size(),
                                Attributes.of(
                                        AttributeKey.stringKey("queue.name"),
                                        "default")));
    }
}
```

Ví dụ giả định ứng dụng đã cung cấp bean `OpenTelemetry` được cấu hình và `TaskQueue` có phương thức đọc kích thước thread-safe. SDK và metric reader do ứng dụng hoặc Spring Boot integration sở hữu. Khi ứng dụng dừng, cần đóng SDK/provider theo vòng đời của integration để reader ngừng collection và exporter flush dữ liệu đang chờ.

Nếu nguồn dữ liệu không còn tồn tại, callback cần ngừng được đăng ký hoặc trả về trạng thái phù hợp theo thiết kế lifecycle. Tránh để callback giữ tham chiếu đến object đã đóng hoặc tài nguyên đã giải phóng.

## 10. Lỗi thường gặp khi dùng Gauge

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng Gauge để đếm tổng request | Snapshot không biểu diễn tổng sự kiện | Dùng Counter |
| Dùng Gauge cho số lượng có thể cộng/trừ theo sự kiện | Mất semantics cộng gộp và khó tổng hợp qua instance | Dùng UpDownCounter nếu ghi nhận thay đổi |
| Cộng các giá trị Gauge qua nhiều lần collection | Tạo tổng không có ý nghĩa | Dùng điểm mới nhất hoặc phép tổng hợp đúng nghiệp vụ |
| Callback gọi API mạng hoặc database | Collection chậm, dễ timeout và phụ thuộc dịch vụ khác | Đọc snapshot cục bộ đã được cập nhật riêng |
| Callback tạo instrument mới mỗi lần chạy | Đăng ký trùng và tăng overhead | Tạo instrument một lần khi bootstrap |
| Attributes chứa ID động | Cardinality cao | Dùng nhãn có tập giá trị nhỏ |
| Callback đọc nhiều trường mutable không nhất quán | Snapshot có thể phản ánh trạng thái không đồng bộ | Dùng immutable snapshot hoặc cơ chế đọc thread-safe |
| Giả định mọi thay đổi đều được quan sát | Có thể bỏ lỡ biến động giữa hai lần collection | Điều chỉnh interval hoặc dùng event/log nếu cần lịch sử đầy đủ |
| Cộng Gauge từ nhiều instance một cách máy móc | Kết quả tổng hợp sai ý nghĩa | Chọn max/avg/sum theo mô hình dữ liệu |

## 11. Kiểm thử Gauge

Có thể kiểm thử ObservableGauge bằng SDK và metric reader dành cho test:

1. Tạo `SdkMeterProvider` cùng reader phù hợp.
2. Đăng ký Gauge callback đọc một giá trị có thể kiểm soát trong test.
3. Gọi collection/force flush theo API của reader đang dùng.
4. Xác nhận metric name, kiểu số, đơn vị, attributes và giá trị snapshot.
5. Thay đổi giá trị nguồn rồi thu thập lần tiếp theo; xác nhận Gauge phản ánh snapshot mới thay vì cộng dồn giá trị cũ.
6. Kiểm tra callback không được giả định chạy ngay khi instrument được tạo.
7. Kiểm tra lifecycle khi SDK/provider đóng để callback không tiếp tục truy cập tài nguyên đã giải phóng.

Ở tầng tích hợp, xác minh metric reader, OTLP exporter, Collector và backend nhận được các điểm Gauge đúng chu kỳ. Nếu dashboard hiển thị giá trị sai, kiểm tra cả phép tổng hợp theo instance ở backend; dữ liệu Gauge không nên được cộng như Counter.

## Checklist sử dụng Gauge

- [ ] Đại lượng là snapshot trạng thái, không phải tổng sự kiện.
- [ ] Đã cân nhắc UpDownCounter nếu ứng dụng có thể ghi từng thay đổi tăng/giảm.
- [ ] Trong Java, dùng ObservableGauge callback để ghi snapshot tại collection.
- [ ] Callback ngắn, không blocking, không gọi dịch vụ mạng và không có side effect nghiệp vụ.
- [ ] Nguồn dữ liệu callback đọc được an toàn giữa các thread.
- [ ] Tên, kiểu số, đơn vị và attributes có ý nghĩa ổn định.
- [ ] Attributes có cardinality thấp và không chứa dữ liệu nhạy cảm.
- [ ] Không cộng các snapshot qua thời gian hoặc qua instance nếu không có lý do nghiệp vụ rõ ràng.
- [ ] Chu kỳ collection phù hợp với độ biến động và nhu cầu cảnh báo.
- [ ] Callback và instrument được quản lý theo vòng đời SDK/application.
- [ ] Kiểm thử giá trị snapshot ở nhiều lần collection và xác minh đường xuất.

Gauge phù hợp khi cần biết một đại lượng đang ở mức nào tại thời điểm thu thập, chẳng hạn queue depth, kết nối đang mở hoặc bộ nhớ đang sử dụng. Trong OpenTelemetry Java, ObservableGauge đọc snapshot qua callback do SDK gọi khi collection. Dùng Gauge cho trạng thái, UpDownCounter cho thay đổi cộng gộp và Counter cho tổng sự kiện giúp metrics phản ánh đúng bản chất dữ liệu và hỗ trợ dashboard, cảnh báo đáng tin cậy hơn.
