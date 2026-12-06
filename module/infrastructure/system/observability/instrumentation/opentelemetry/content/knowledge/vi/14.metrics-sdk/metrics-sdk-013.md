# Tránh đếm trùng khi nhiều bộ đo lường cùng quan sát một đại lượng

Một ứng dụng Java/Spring Boot có thể đồng thời dùng OpenTelemetry Java Agent, Spring Boot Actuator, Micrometer, mã instrumentation tự viết và Prometheus scraping. Mỗi thành phần đều có thể quan sát cùng một request hoặc sự kiện nghiệp vụ. Nếu hai đường cùng ghi nhận một lần xử lý, hoặc cùng một metric được gửi tới backend qua hai tuyến, dashboard có thể hiển thị số request gấp đôi, latency bị nhân bản hoặc tỷ lệ lỗi sai.

Đếm trùng không chỉ xảy ra khi hai instrument có cùng tên. Một đại lượng có thể được biểu diễn bằng hai metric name khác nhau, hai instrumentation scope khác nhau hoặc hai tuyến export khác nhau. Ngược lại, hai instrument có cùng tên chưa chắc là dữ liệu trùng nếu chúng mô tả hai nguồn độc lập. Cần xác định đúng đại lượng, nguồn ghi nhận và đường vận chuyển trước khi quyết định loại bỏ dữ liệu.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, nguyên tắc quan trọng là mỗi phép đo logic cần có chủ sở hữu và nguồn dữ liệu chuẩn rõ ràng. Các lớp instrumentation có thể bổ sung thông tin khác nhau, nhưng không nên cùng tăng một bộ đếm cho một sự kiện duy nhất.

## 1. Ba dạng đếm trùng thường gặp

| Dạng | Điều xảy ra | Ví dụ |
|---|---|---|
| Trùng measurement | Hai đoạn code ghi cùng một sự kiện | Agent ghi nhận HTTP request, mã thủ công lại tăng counter cho đúng request đó |
| Trùng đường export/ingestion | Cùng một metric stream đến cùng backend qua nhiều tuyến | Ứng dụng gửi OTLP tới Collector, đồng thời Prometheus scrape một endpoint xuất cùng dữ liệu và cả hai tuyến ghi vào cùng hệ thống |
| Trùng ý nghĩa giữa các metric | Hai metric khác tên hoặc scope cùng biểu diễn một đại lượng | `http.server.request.duration` và một histogram Micrometer tự định nghĩa cùng đo thời lượng của cùng request |

Ba dạng này cần cách xử lý khác nhau. Trùng measurement phải sửa ở nơi ghi. Trùng đường export phải sửa topology hoặc cấu hình ingestion. Trùng ý nghĩa giữa metric cần thống nhất hợp đồng metric và cập nhật dashboard/query để chỉ dùng một nguồn chuẩn.

## 2. Xác định thế nào là cùng một đại lượng

Trước khi so sánh tên metric, hãy viết rõ phép đo:

- **Sự kiện hoặc trạng thái:** request bắt đầu, request hoàn tất, đơn hàng được tạo, số request đang chạy hay thời lượng xử lý.
- **Phạm vi:** một lần gọi HTTP, một thao tác nghiệp vụ, một lần thử phụ thuộc hay toàn bộ request đầu cuối.
- **Đơn vị:** giây, byte, request, order hoặc một đơn vị phù hợp.
- **Quy tắc ghi:** ghi một lần khi nào, có tính retry hay không, có tính request bị hủy không.
- **Chiều phân tích:** route, method, outcome, provider hoặc các thuộc tính có tập giá trị nhỏ.

Ví dụ, `http.server.request.duration` và `app.checkout.duration` đều có thể dùng unit giây nhưng không nhất thiết trùng. Metric đầu đo thời lượng request HTTP ở server boundary; metric thứ hai có thể đo riêng thời gian xử lý checkout, không bao gồm authentication hoặc serialization. Chỉ coi chúng trùng khi phạm vi và quy tắc ghi thực sự giống nhau.

## 3. Metric stream có nhiều metadata hơn tên

Trong OpenTelemetry, metric stream được mô tả bởi Resource, instrumentation scope và descriptor/metadata của metric, cùng các data point attributes. Vì vậy, chỉ nhìn metric name không đủ để xác định nguồn.

| Thành phần | Cần so sánh | Câu hỏi |
|---|---|---|
| Resource | `service.name`, version, environment, instance | Hai stream đến từ cùng service hoặc cùng instance không? |
| Instrumentation scope | Scope name và version | Thư viện hoặc instrumentation nào tạo metric? |
| Metric descriptor | Name, type, unit, description, temporality | Hai metric có cùng semantics và cách tổng hợp không? |
| Data point attributes | Route, method, outcome, provider | Hai stream có cùng tập dimension không? |
| Export path | Reader, exporter, Collector, scrape target | Cùng dữ liệu có được gửi tới backend hai lần không? |

Hai instrument cùng tên nhưng khác scope có thể tạo các stream riêng. Backend có thể giữ scope thành metadata, chuyển nó thành label, hoặc bỏ qua một phần metadata khi lưu trữ. Nếu query cộng tất cả series mà không phân biệt nguồn, hai stream cùng ý nghĩa có thể bị cộng trùng.

Ngược lại, hai instrument cùng scope và cùng descriptor có thể được SDK xử lý như cùng một metric stream. Nếu hai đoạn code đều gọi `add(1)` cho cùng một sự kiện, SDK sẽ tổng hợp cả hai measurement; nó không biết đó là một request bị ghi hai lần.

## 4. Chọn một nguồn chuẩn cho mỗi phép đo

Mỗi metric quan trọng nên có một chủ sở hữu xác định. Chủ sở hữu quyết định instrument, semantics, attributes và cách export. Những thành phần khác có thể tiêu thụ dữ liệu đó hoặc bổ sung metric khác ở ranh giới khác.

Ví dụ phân công:

| Đại lượng | Nguồn chuẩn | Vai trò của thành phần khác |
|---|---|---|
| HTTP server request count/duration | HTTP server instrumentation đã chọn | Mã nghiệp vụ không tự ghi lại cùng request count/duration |
| Đơn hàng được tạo thành công | Instrument nghiệp vụ trong `OrderMetrics` | Agent chỉ ghi HTTP/DB span và metric kỹ thuật của nó |
| Số request đang xử lý | Một instrument tại request lifecycle boundary | Không đồng thời dùng Gauge khác đọc cùng counter nếu dashboard sẽ cộng hai nguồn |
| Queue depth | Một callback đọc queue hoặc một metric runtime tương đương | Không tạo thêm gauge thứ hai cho cùng queue |
| Database client duration | JDBC/R2DBC instrumentation đã chọn | Mã repository không tự ghi metric trùng cùng lần gọi |

Đối với từng đại lượng, ghi vào tài liệu thiết kế: tên metric chuẩn, instrument type, unit, scope owner, attributes, aggregation, nơi export và dashboard sử dụng nó. Khi thay đổi nguồn chuẩn, cần di trú dashboard và alert có kiểm soát.

## 5. Overlap giữa Java Agent, Micrometer và mã thủ công

Trong Spring Boot, nhiều lớp có thể quan sát cùng một hoạt động:

- OpenTelemetry Java Agent có thể tự instrument HTTP server/client, JDBC và các thư viện được hỗ trợ.
- Spring Boot Actuator/Micrometer có thể tạo metric cho HTTP, JVM, datasource và application components.
- Mã thủ công có thể tạo `Counter` hoặc `Histogram` trong OpenTelemetry API.
- Micrometer registry hoặc OpenTelemetry exporter có thể gửi metric qua những tuyến khác nhau.

Không phải mọi thành phần trên đều tự động tạo dữ liệu trùng. Trùng chỉ xảy ra khi chúng cùng đo một đại lượng với phạm vi và quy tắc ghi giống nhau, hoặc cùng một stream được đưa vào backend nhiều lần. Hãy kiểm tra metric thực tế và cấu hình instrumentation đang bật trước khi tắt bất kỳ thành phần nào.

Ví dụ: nếu HTTP server instrumentation đã phát metric request duration, việc thêm một histogram thủ công bao quanh đúng toàn bộ HTTP request có thể tạo một phép đo tương đương. Nếu histogram thủ công chỉ đo phần nghiệp vụ bên trong handler, đó có thể là một metric bổ sung hữu ích vì phạm vi khác nhau.

## 6. Phân biệt metric kỹ thuật với metric nghiệp vụ

Một cách giảm overlap là đặt ranh giới đo rõ ràng:

- Metric kỹ thuật mô tả HTTP server, HTTP client, database, JVM, thread pool hoặc queue.
- Metric nghiệp vụ mô tả đơn hàng được tạo, thanh toán được chấp nhận, tồn kho được giữ hoặc giao dịch bị từ chối.

Ví dụ:

| Metric | Phạm vi | Có thể cùng tồn tại? |
|---|---|---|
| `http.server.request.duration` | Thời gian từ nhận tới hoàn tất HTTP request | Có |
| `app.checkout.processing.duration` | Thời gian xử lý phần nghiệp vụ checkout | Có, nếu ranh giới khác rõ ràng |
| `app.orders.created` | Số đơn hàng được tạo thành công | Có, đây là sự kiện nghiệp vụ khác |
| `app.http.requests.total.manual` | Đếm lại toàn bộ HTTP request giống metric server | Thường không cần, có nguy cơ trùng |

Tên metric cần thể hiện phạm vi. Không đổi tên một phép đo trùng để che overlap; trước hết quyết định có cần cả hai phép đo hay không.

## 7. Một sự kiện nghiệp vụ chỉ được ghi một lần

Giả sử cả service và listener đều tăng counter `app.orders.created` khi một đơn hàng được lưu. Nếu cùng một đơn hàng kích hoạt cả hai đoạn code, counter sẽ tăng hai lần.

Ví dụ không nên dùng:

```java
public Order createOrder(CreateOrderCommand command) {
    Order order = repository.save(Order.from(command));
    orderMetrics.recordCreated(command.channel());
    eventPublisher.publishEvent(new OrderCreated(order.id()));
    return order;
}

@EventListener
public void onOrderCreated(OrderCreated event) {
    // Không tăng lại app.orders.created nếu service đã ghi cùng sự kiện.
    orderMetrics.recordCreated("event-listener");
}
```

Trong ví dụ, listener chỉ nên tăng counter nếu nó đại diện cho một đại lượng khác, chẳng hạn số event được xử lý, với tên và semantics riêng. Nếu mục tiêu là số đơn hàng được tạo, chọn một điểm ghi duy nhất.

Mẫu ghi một lần tại nơi xác nhận kết quả nghiệp vụ:

```java
public Order createOrder(CreateOrderCommand command) {
    Order order = repository.save(Order.from(command));
    orderMetrics.recordCreated(command.channel());
    eventPublisher.publishEvent(new OrderCreated(order.id()));
    return order;
}
```

Nếu metric cần phản ánh event được commit bền vững sau transaction, hãy ghi ở ranh giới xác nhận commit hoặc xử lý event theo semantics đã chọn. Không tăng counter trước commit rồi giữ kết quả nếu transaction rollback. Với outbox hoặc message redelivery, xác định rõ muốn đếm event được tạo, event được publish hay event được xử lý thành công; đây là ba đại lượng khác nhau.

## 8. Không nhầm retry với đếm trùng

Một request có thể thực hiện nhiều attempt tới dependency. Nếu metric đo số lần gọi dependency, mỗi attempt cần được đếm. Nếu metric đo số thao tác nghiệp vụ hoàn tất, chỉ ghi một lần cho kết quả cuối cùng.

| Metric | Quy tắc ghi khi retry 3 lần rồi thành công |
|---|---|
| `app.inventory.attempts` | Tăng 3 lần |
| `app.inventory.failures` | Tăng theo số attempt lỗi nếu mục tiêu là đếm lỗi phụ thuộc |
| `app.orders.created` | Tăng 1 lần khi đơn hàng được tạo thành công |
| `app.checkout.operations.completed` | Tăng 1 lần khi thao tác đầu cuối hoàn tất |

Nếu cùng một counter được tăng cả trong vòng retry và ở lớp nghiệp vụ, phải xem xét hai điểm ghi có đang mô tả hai đại lượng khác nhau không. Nếu cùng tên và cùng ý nghĩa, đó là double counting.

## 9. Trùng đường export: OTLP và Prometheus scrape

Một metric có thể được đưa ra khỏi ứng dụng bằng nhiều cách. Ví dụ, một ứng dụng expose metric endpoint cho Prometheus scrape, đồng thời gửi OTLP metrics tới Collector. Nếu cả hai tuyến cuối cùng ghi cùng dữ liệu vào một backend hoặc một hệ thống query hợp nhất, dữ liệu có thể bị lặp.

```mermaid
flowchart TD
    A[Spring Boot metric source] --> B[OpenTelemetry SDK]
    B --> C[OTLP exporter]
    C --> D[Collector]
    D --> E[Metrics backend]
    A --> F[Prometheus endpoint]
    F --> G[Prometheus scrape]
    G --> E
```

Hai đường export không sai nếu chúng phục vụ hai backend hoặc hai mục đích khác nhau. Vấn đề xuất hiện khi cả hai tuyến nhập cùng một đại lượng vào cùng nơi lưu trữ hoặc cùng query mà không có quy tắc phân biệt.

Hãy chọn một tuyến chính cho từng backend. Nếu cần cả OTLP và Prometheus, ghi rõ backend nào nhận tuyến nào và liệu dữ liệu có được hợp nhất hay không. Tránh scrape một endpoint đồng thời gửi OTLP rồi đưa cả hai vào cùng namespace mà không kiểm tra duplicate series.

## 10. Nhiều MeterProvider hoặc nhiều reader không tự khử trùng

`MeterProvider` quản lý việc tạo meter và metric pipeline. Nếu ứng dụng tự tạo hai provider độc lập, mỗi provider có thể tạo metric stream riêng. Nếu cùng một sự kiện được ghi vào instrument thuộc cả hai provider và cả hai cùng gửi tới một backend, backend có thể nhận hai bản đo.

Tương tự, một SDK có thể có nhiều MetricReader/exporter để gửi cùng metric tới nhiều đích. Đây là cấu hình hợp lệ khi các đích độc lập. Nếu hai reader hoặc hai tuyến Collector cùng đưa dữ liệu vào một backend, cần tránh ingest trùng.

Trong một tiến trình Spring Boot, nên quản lý provider theo một cấu hình rõ ràng và chia sẻ `OpenTelemetry`/`Meter` qua dependency injection. Không tạo provider mới trong mỗi bean hoặc request. Nếu cần nhiều backend, cấu hình fan-out có chủ đích tại Collector hoặc exporter topology, đồng thời bảo đảm mỗi backend chỉ nhận một bản của stream.

## 11. Kiểm tra nguồn metric trong OTLP/backend

Khi phát hiện số liệu cao gấp đôi, so sánh metadata thay vì chỉ nhìn chart:

1. Tìm metric name và unit ở backend.
2. So sánh Resource attributes như `service.name`, `service.instance.id`, `deployment.environment.name`.
3. So sánh instrumentation scope name/version.
4. So sánh metric type, temporality, aggregation và data point attributes.
5. Kiểm tra hai series có timestamp và giá trị giống nhau hay chỉ có semantics gần nhau.
6. Truy ngược từng series tới instrumentation source và export path.
7. Xác nhận query có đang cộng cả metric kỹ thuật và metric nghiệp vụ cùng phạm vi hay không.

Ví dụ, hai stream có cùng metric name nhưng scope khác nhau có thể cho thấy hai thư viện đang phát dữ liệu. Hai stream có Resource khác nhau có thể là hai instance hợp lệ; không được xóa chỉ vì tên metric giống nhau. Cần xác định chúng là bản sao của cùng một process hay hai nguồn thực sự.

## 12. Dùng View để loại instrument trùng ở SDK

Nếu đã xác định một instrument legacy không còn được dùng, có thể dùng View với aggregation `drop()` để ngăn stream đó được xuất. Cách này là guardrail ở SDK; nó không sửa việc mã nguồn vẫn ghi measurement hoặc việc một metric khác đang biểu diễn cùng đại lượng.

Ví dụ loại một metric legacy có tên riêng:

```java
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.View;
import io.opentelemetry.sdk.metrics.Aggregation;

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
        .registerView(
                InstrumentSelector.builder()
                        .setName("app.http.requests.total.legacy")
                        .build(),
                View.builder()
                        .setAggregation(Aggregation.drop())
                        .build())
        .registerMetricReader(metricReader)
        .build();
```

Đăng ký View trước khi build provider. Selector trong ví dụ dùng tên metric legacy; trong hệ thống có nhiều scope, hãy thu hẹp selector theo meter name/version nếu API SDK đang dùng hỗ trợ. Chỉ drop đúng stream đã xác định là dư thừa; không drop metric chuẩn chỉ vì có một stream khác cùng tên ở một nguồn hợp lệ.

## 13. Dùng Collector filter như lớp bảo vệ bổ sung

Collector có thể lọc metric theo tên hoặc thuộc tính trước khi export. Đây là biện pháp tại pipeline khi không thể thay đổi ngay ứng dụng legacy. Ví dụ cấu hình Filter Processor theo OTTL có thể loại metric legacy:

```yaml
processors:
  filter/drop_legacy_duplicate:
    error_mode: ignore
    metrics:
      metric:
        - 'name == "app.http.requests.total.legacy"'

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [filter/drop_legacy_duplicate, batch]
      exporters: [otlp]
```

Tên processor, cú pháp OTTL và khả năng lọc phụ thuộc phiên bản/distribution Collector. Kiểm tra cấu hình với binary thực tế trước khi triển khai. Nếu nhiều nguồn gửi cùng metric name nhưng chỉ một nguồn cần loại, lọc theo metric name có thể loại nhầm nguồn đúng; hãy dùng routing hoặc điều kiện theo Resource/scope/attributes nếu processor và phiên bản hỗ trợ.

Filter tại Collector nên là biện pháp bảo vệ hoặc hỗ trợ di trú. Về lâu dài, sửa nguồn phát và topology để một đại lượng chỉ có một đường chuẩn.

## 14. Không dùng query để che lỗi nguồn phát

Có thể sửa dashboard để chỉ chọn một scope hoặc một label, nhưng đây chỉ là cách xử lý ở tầng trình bày. Nếu dữ liệu vẫn bị phát hai lần, alert khác, dashboard khác hoặc hệ thống downstream vẫn có thể đếm trùng.

Query-level filtering hữu ích trong thời gian di trú khi cần giữ cả hai nguồn để so sánh. Khi kết thúc di trú, hãy loại bỏ nguồn legacy và đơn giản hóa query. Đừng dùng `sum` trên mọi series nếu các series chưa được chứng minh là những phân vùng độc lập của cùng đại lượng.

## 15. Thiết kế dashboard và truy vấn không cộng hai lần

Trước khi tổng hợp, xác định metric nào là canonical. Ví dụ, nếu `http.server.request.duration` là metric chuẩn của HTTP server, dashboard latency không nên cộng thêm một histogram custom đang đo cùng toàn bộ request. Nếu custom metric chỉ đo phần nghiệp vụ, hãy hiển thị riêng hoặc đặt tên/label thể hiện đúng phạm vi.

Với Prometheus-style query, các nguyên tắc chung:

- Chọn một metric name chuẩn cho mỗi phép đo.
- Nếu phải dùng nhiều nguồn, phân biệt bằng label ổn định như service, scope hoặc source.
- Không `sum` các series có cùng nghĩa nếu chúng là bản sao của cùng event.
- Nếu metric được shard theo instance, có thể tổng hợp qua instance sau khi xác nhận mỗi instance đo phần tải riêng.
- Khi so sánh hai nguồn trong giai đoạn di trú, vẽ chúng thành hai series riêng thay vì cộng ngay.

Ví dụ khái niệm: `sum(rate(app.orders.created[5m]))` chỉ đúng khi mọi series trong tập chọn đại diện cho các partition/instance độc lập và không có hai instrumentation cùng ghi một order. Nếu cùng event được ghi hai lần ở mỗi instance, phép tổng hợp vẫn nhân đôi kết quả.

## 16. Kiểm thử để phát hiện double counting

Tạo một bài kiểm thử có số sự kiện biết trước và xác nhận tổng measurement:

1. Khởi tạo một MeterProvider và in-memory metric reader.
2. Gọi một lần thao tác nghiệp vụ tạo đúng một order.
3. Xác nhận counter `app.orders.created` tăng đúng một đơn vị.
4. Kích hoạt event listener, retry hoặc callback như trong production và xác nhận không ghi lại cùng metric.
5. Nếu có cả Micrometer và OpenTelemetry, kiểm tra output của từng registry và xác định metric nào cùng semantics.
6. Kiểm tra OTLP output tại Collector để xác nhận chỉ một tuyến canonical đi tới backend.
7. Kiểm tra query dashboard với nhiều Resource/scope để chắc chắn không cộng bản sao.

Đối với export path, có thể gửi một metric có giá trị cố định qua OTLP và scrape endpoint trong môi trường thử nghiệm, sau đó kiểm tra backend nhận bao nhiêu series và nguồn nào tạo ra chúng. Bài test cần phản ánh đúng topology triển khai, vì duplication có thể chỉ xảy ra khi hai tuyến hội tụ ở backend.

## 17. Ma trận chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xác minh | Hướng xử lý |
|---|---|---|---|
| Counter tăng gấp đôi sau khi bật Agent | Agent và mã thủ công cùng ghi request/event | So sánh scope, metric name và call site | Chọn một nguồn ghi |
| Số liệu tăng sau khi bật Prometheus scrape | OTLP và scrape cùng ingest vào một backend | Kiểm tra scrape targets và Collector exporters | Chọn một tuyến cho backend hoặc tách namespace |
| Có hai metric name cùng đo latency | Micrometer và OTel custom metric có cùng phạm vi | So sánh unit, boundaries, scope và attributes | Chọn canonical metric, giữ metric khác chỉ khi phạm vi khác |
| Cùng tên nhưng scope khác | Hai thư viện cùng phát instrument tương tự | Xem scope name/version và nguồn code | Quy định owner; drop legacy nếu thực sự trùng |
| Count sai sau retry | Counter thao tác bị tăng theo từng attempt | Kiểm tra vị trí `add()` trong vòng retry | Tách attempt counter và operation counter |
| Count tăng sau event redelivery | Listener ghi lại cùng event nhiều lần | Kiểm tra delivery semantics và idempotency key | Định nghĩa metric theo event attempt hoặc business commit |
| Dashboard tổng cao hơn từng service | Query cộng cả metric kỹ thuật và nghiệp vụ hoặc các bản sao | Kiểm tra label/scope và phép tổng hợp | Chỉ tổng hợp các partition độc lập |

## 18. Quy trình loại bỏ nguồn đo trùng

1. Chọn một đại lượng và viết rõ semantics, phạm vi, unit và thời điểm ghi.
2. Liệt kê các instrumentation source đang phát metric đó: Agent, Micrometer, custom SDK, runtime exporter hoặc scrape.
3. Dùng Resource, scope, descriptor và export topology để xác định các stream tương ứng.
4. Chọn một metric/stream canonical và một owner chịu trách nhiệm.
5. Sửa call site hoặc tắt đúng instrumentation dư thừa; giữ các metric khác phạm vi.
6. Nếu chưa thể sửa ngay, áp dụng View drop hoặc Collector filter có selector hẹp như guardrail tạm thời.
7. Cập nhật dashboard, alert và recording rules để dùng nguồn chuẩn.
8. Chạy test một sự kiện, nhiều request, retry, rollback và event redelivery.
9. Kiểm tra backend sau khi thay đổi để xác nhận count và latency đúng.
10. Gỡ filter tạm thời khi nguồn legacy đã được loại bỏ.

Với `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, tránh đếm trùng bắt đầu từ việc xác định rõ mỗi đại lượng được đo ở đâu và bởi thành phần nào. Instrument ghi measurement một lần; SDK tạo stream; reader/exporter chuyển dữ liệu theo một tuyến có chủ đích; Collector và backend không nhập bản sao của cùng stream. Khi phân biệt đúng trùng measurement, trùng export path và metric có semantics gần nhau, dashboard phản ánh đúng lưu lượng và kết quả nghiệp vụ của ứng dụng Java/Spring Boot.
