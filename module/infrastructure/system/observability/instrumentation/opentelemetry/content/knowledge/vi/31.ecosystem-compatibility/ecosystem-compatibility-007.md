# Khả năng hỗ trợ thuộc tính, histogram và exemplar của từng đích

OpenTelemetry có thể xuất telemetry đến nhiều loại đích: backend nhận OTLP trực tiếp, Prometheus hoặc hệ thống tương thích Prometheus, nền tảng nhận Prometheus Remote Write và dịch vụ observability do nhà cung cấp quản lý. Các đích này không nhất thiết giữ nguyên dữ liệu theo cùng một cách. Một backend có thể nhận được spans nhưng giới hạn số attributes; một hệ thống metrics có thể lưu histogram nhưng không giữ exemplar; một exporter có thể chuyển Resource attributes thành labels và làm tăng cardinality.

Vì vậy, lựa chọn đích không chỉ dựa trên việc endpoint có nhận OTLP hay Prometheus. Cần kiểm tra end-to-end ba khả năng: **attributes** có được giữ đúng semantics và kiểu dữ liệu không; **histograms** có giữ được buckets, unit và aggregation cần thiết không; **exemplars** có đi xuyên suốt đến nơi người vận hành có thể mở trace liên quan không. Khả năng thực tế phụ thuộc đồng thời SDK, Collector exporter/receiver, protocol, backend version, cấu hình và giao diện truy vấn.

## 1. Bắt đầu từ data model của OpenTelemetry

OpenTelemetry phân biệt ba nhóm dữ liệu quan trọng:

- **Attributes** là các cặp key-value mô tả span, log, metric data point hoặc Resource. Chúng có thể mang kiểu dữ liệu scalar và một số kiểu mảng được data model hỗ trợ.
- **Histogram** là metric aggregation phân phối các giá trị đo, thường dùng cho request duration, payload size hoặc thời gian xử lý. Histogram lưu count/sum và phân bố theo buckets thay vì chỉ một giá trị trung bình.
- **Exemplar** là một mẫu đo được gắn thêm ngữ cảnh, thường gồm giá trị đo, timestamp, filtered attributes và trace/span context nếu có. Exemplar giúp chuyển từ một điểm metric bất thường sang trace đại diện.

Ba nhóm này có thể bị biến đổi khi chuyển qua protocol hoặc backend khác. Ví dụ, OTLP Resource attributes được biểu diễn riêng trong data model; Prometheus chủ yếu lưu metric labels. Một exporter có thể chuyển Resource attributes thành labels, nhưng đó là phép ánh xạ có chủ đích và cần kiểm soát cardinality.

## 2. Phân loại đích nhận telemetry

| Loại đích | Đường truyền thường gặp | Điểm cần kiểm tra |
|---|---|---|
| OTLP-native observability backend | OTLP/gRPC hoặc OTLP/HTTP từ Collector | Có giữ Resource, Scope, typed attributes, histogram aggregation và exemplar không? |
| Prometheus server | Collector Prometheus exporter được Prometheus scrape, hoặc Prometheus receiver scrape ứng dụng | Attribute thành labels thế nào; histogram được chuyển thành classic/native ra sao; exemplar có được scrape và lưu không? |
| Prometheus-compatible backend | Prometheus scrape hoặc Remote Write | Hỗ trợ Remote Write version nào; native histogram và exemplar có được nhận, lưu và truy vấn không? |
| Vendor-managed telemetry service | OTLP exporter, vendor exporter hoặc Remote Write | Có giới hạn attribute/cardinality nào; metric naming/unit mapping ra sao; exemplar có link tới trace trong cùng tenant không? |
| Multi-backend pipeline | Collector fan-out hoặc routing đến nhiều exporter | Mỗi nhánh có giữ cùng semantics không; có drop/rename khác nhau hoặc ingest trùng không? |

Không có một ma trận chung đúng cho mọi phiên bản nhà cung cấp. Khi đánh giá một đích cụ thể, ghi lại tên sản phẩm, version/plan, protocol, exporter/receiver version và cấu hình đang dùng. Tài liệu “hỗ trợ OTLP” không tự chứng minh rằng mọi trường OTLP hoặc mọi loại histogram/exemplar đều được lưu và hiển thị.

## 3. Attributes: giữ semantics, kiểu dữ liệu và nguồn gốc

### 3.1 Span, Resource và data point attributes khác nhau

Các attribute cùng tên có thể nằm ở những cấp khác nhau:

| Cấp | Ví dụ | Mục đích |
|---|---|---|
| Span attributes | `http.request.method`, `http.response.status_code` | Mô tả một thao tác cụ thể |
| Resource attributes | `service.name`, `service.version`, `deployment.environment.name` | Nhận diện nguồn phát telemetry |
| Metric data point attributes | `http.route`, `http.request.method`, `status` | Phân nhóm số đo thành time series |
| Log record attributes | `event.name`, `order.id`, `error.type` | Bổ sung ngữ cảnh cho một log event |

Một backend có thể hỗ trợ span attributes nhưng không tự động đưa chúng thành metric labels. Tương tự, Resource attributes có thể được lưu trong một cấu trúc riêng, được chuyển thành labels hoặc bị loại khỏi một định dạng đích. Hãy kiểm tra từng cấp thay vì chỉ xác nhận “backend có hỗ trợ attributes”.

### 3.2 Kiểu dữ liệu có thể bị đơn giản hóa

OTLP có data model typed. Prometheus labels là chuỗi; khi chuyển OTel attributes thành labels, giá trị có thể được stringify. Một backend khác có thể chỉ hỗ trợ một tập kiểu scalar hoặc giới hạn độ dài/value size.

Kiểm tra các trường hợp:

- String, boolean, integer và double có được chuyển đúng không.
- Array attributes có được giữ, stringify, flatten hay bỏ qua không.
- Key có ký tự đặc biệt được escape hoặc đổi tên ra sao.
- Attribute value quá dài bị truncate hay reject.
- Empty/missing được phân biệt như thế nào; `null` không phải kiểu giá trị attribute chuẩn trong OTel và thường phải được bỏ qua hoặc biểu diễn theo schema ứng dụng.
- Attribute custom có trùng tên với field do backend tự sinh không.

Nếu query phụ thuộc vào kiểu số, việc chuyển số thành chuỗi có thể làm filter hoặc phép tính không hoạt động. Nếu hai key sau translation đụng nhau, một giá trị có thể ghi đè giá trị còn lại. Cần kiểm tra schema ở cả đầu vào OTLP và dữ liệu thực tế đã lưu.

### 3.3 Resource attributes và cardinality

Prometheus dùng label set để định danh time series. Nếu chuyển mọi Resource attribute thành label, các giá trị như `service.instance.id`, pod UID hoặc container ID có thể tạo nhiều series. Điều này có thể cần thiết để phân biệt instance, nhưng làm tăng chi phí lưu trữ và truy vấn.

Không tự động promote mọi Resource attribute. Chọn những field có giá trị vận hành rõ ràng như service name, environment hoặc cluster; đánh giá riêng các field có cardinality cao. Đối với metrics, tránh đưa Trace ID, Span ID, request ID, order ID hoặc user ID thành labels.

Ví dụ Collector Prometheus exporter:

```yaml
exporters:
  prometheus:
    endpoint: 0.0.0.0:9464
    resource_to_telemetry_conversion:
      enabled: false

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
```

Ví dụ không promote toàn bộ Resource attributes thành labels trên từng metric. Tùy exporter/version, một phần Resource metadata có thể được biểu diễn riêng (ví dụ qua series metadata/`target_info`) hoặc không được xuất theo dạng mà backend truy vấn trực tiếp như OTLP Resource. Nếu bật `resource_to_telemetry_conversion`, các Resource attributes được chuyển thành metric labels theo hành vi của exporter. Chỉ bật sau khi chọn allowlist và đánh giá cardinality; cú pháp/behavior cần xác minh theo Collector distribution/version.

### 3.4 Tên metric và label translation

Prometheus có quy tắc tên metric và labels riêng. Khi chuyển OTLP metrics sang Prometheus exposition, exporter có thể:

- Đổi dấu chấm hoặc ký tự không phù hợp trong metric name thành dấu gạch dưới.
- Thêm suffix theo unit hoặc loại metric.
- Chuyển OTel attributes thành labels.
- Đưa instrumentation scope thành metadata/labels tùy exporter option.
- Chuyển histogram data thành dạng Prometheus tương ứng.

Do đó, tên metric hiển thị ở Prometheus có thể khác tên OTLP gốc. Query cần dựa trên tên thực tế ở đích, không dựa vào giả định rằng metric name được giữ nguyên từng ký tự. Pin translation strategy và exporter version nếu dashboard phụ thuộc naming convention.

## 4. Histogram: hiểu các dạng dữ liệu trước khi chọn backend

Histogram đo phân phối các giá trị quan sát. Với HTTP request duration, histogram cho biết số request trong các khoảng latency; từ đó có thể tính percentile gần đúng theo buckets và tổng hợp giữa các instance.

### 4.1 Explicit-bucket Histogram

OTel Histogram thông thường dùng các explicit bucket boundaries do instrumentation hoặc SDK cấu hình. Ví dụ boundaries có thể là 5 ms, 10 ms, 25 ms, 50 ms, 100 ms và 250 ms. Data point có count/sum và số lượng observation trong các bucket.

Ưu điểm là bucket boundaries dễ dự đoán và phù hợp khi đã biết SLO thresholds. Nhược điểm là nếu boundaries không bao phủ vùng cần phân tích, percentile sẽ kém chính xác; đổi boundaries giữa các service cũng làm việc tổng hợp khó hơn.

### 4.2 Exponential Histogram

OTel Exponential Histogram dùng cấu trúc bucket theo scale và positive/negative ranges, giúp biểu diễn dải giá trị rộng với số bucket tương đối gọn. Nó hữu ích khi không muốn định nghĩa trước mọi bucket boundary.

Không phải mọi backend hoặc protocol bridge đều hỗ trợ Exponential Histogram nguyên bản. Khi chuyển sang một đích chỉ hiểu classic histogram, exporter có thể cần chuyển đổi, giảm độ chính xác hoặc không hỗ trợ loại dữ liệu đó. Phải xác minh behavior thực tế của phiên bản.

### 4.3 Prometheus classic histogram và native histogram

Classic histogram thường được biểu diễn bằng các series bucket tích lũy như `_bucket`, cùng `_sum` và `_count`. Native histogram là kiểu dữ liệu histogram giàu hơn được hỗ trợ bởi một số phiên bản Prometheus và hệ thống tương thích.

Classic histogram tương thích rộng nhưng có thể tạo nhiều series theo bucket và labels. Native histogram có thể lưu phân phối hiệu quả hơn, nhưng yêu cầu tương thích từ client/exporter, protocol ingestion, server storage và query engine. Không giả định backend hỗ trợ native histogram chỉ vì nó nhận Prometheus metrics.

### 4.4 Histogram không giống Summary

Summary có thể xuất quantiles tính ở phía client. Các quantiles đó thường không thể cộng/gộp chính xác giữa nhiều instance. Histogram buckets có thể được tổng hợp trước khi tính percentile nếu các nguồn dùng cùng boundaries/semantics. Nếu SLO cần p95/p99 toàn fleet, xác minh metric type và aggregation thay vì chỉ nhìn tên metric.

## 5. Kiểm tra unit, temporality và bucket boundaries

Histogram tương thích không chỉ là “có nhận được metric”. Cần xác minh:

- Unit có nhất quán, ví dụ seconds hay milliseconds.
- Bucket boundaries có cùng ý nghĩa và đơn vị giữa các service.
- Count và sum có được giữ chính xác.
- Temporality là cumulative hay delta và exporter/backend xử lý đúng.
- Explicit Histogram hay Exponential Histogram được gửi.
- Backend có chuyển đổi sang classic/native histogram hay một kiểu khác không.
- Aggregation có bảo toàn phân phối hay chỉ giữ summary/quantile.

Nếu một service ghi latency bằng milliseconds còn service khác ghi seconds nhưng cùng metric family/label set, kết quả tổng hợp có thể sai nghiêm trọng. Nếu boundaries khác nhau, cần xác định cách quy đổi trước khi cộng histogram. Không đổi tên metric để che khác biệt unit.

## 6. Exemplar: liên kết điểm metric với trace

Exemplar là một mẫu observation được gắn thêm metadata, thường gồm giá trị đo, timestamp, một số filtered attributes và trace/span context. Với request latency, exemplar có thể cho phép người vận hành chọn một điểm đo bất thường trên histogram rồi mở trace đã tạo ra observation đó.

Để liên kết hoạt động end-to-end, cần đủ các điều kiện:

1. Ứng dụng ghi metric khi một span hợp lệ đang active hoặc SDK có context cần thiết.
2. SDK exemplar reservoir/sampling giữ lại exemplar phù hợp.
3. Metric exporter và protocol giữ exemplar khi serialize.
4. Collector receiver/processor/exporter không loại exemplar.
5. Backend nhận và lưu exemplar cho metric type đó.
6. Trace backend có trace tương ứng và UI có thể tạo liên kết.

Nếu thiếu một bước, metric vẫn có thể tồn tại nhưng không có link đến trace. Exemplar không phải một trace mới và cũng không đảm bảo trace được giữ lại bởi trace sampling.

### 6.1 Trace sampling ảnh hưởng exemplar

Exemplar có thể giữ trace ID/span ID từ context, nhưng trace đó có thể không được export hoặc đã hết retention. Nếu head sampling loại trace trước khi ghi nhận, SDK có thể không có sampled context phù hợp cho exemplar tùy sampler/reservoir. Nếu trace được ghi nhưng metric exporter/backend loại exemplar, liên kết vẫn không hiển thị.

Khi test, dùng một request được chủ động giữ trace (ví dụ sampler always-on trong môi trường test), tạo một metric observation trong span, rồi xác nhận trace ID của exemplar tồn tại ở trace backend. Không dùng dữ liệu production nhạy cảm làm exemplar test.

### 6.2 Exemplar và metric labels khác nhau

Trace ID trong exemplar không nên được chuyển thành metric label thông thường. Labels tạo time series mới; exemplar giữ context cho một mẫu mà không yêu cầu mỗi trace tạo một series riêng. Đây là lý do exemplar hữu ích cho điều tra latency mà không làm cardinality tăng theo request.

## 7. Ma trận khả năng theo loại đích

Bảng sau là khung đánh giá theo đặc tính phổ biến, không phải cam kết cho mọi sản phẩm hoặc version:

| Khả năng | OTLP-native backend | Prometheus scrape/server | Prometheus-compatible Remote Write | Vendor-managed backend |
|---|---|---|---|---|
| Typed attributes | Có thể giữ phong phú nếu backend hỗ trợ OTLP data model | Thường chuyển thành label string; cần kiểm tra flatten/escape | Theo khả năng của remote-write receiver và exporter | Phụ thuộc ingest API và schema của vendor |
| Resource attributes | Có thể giữ riêng như Resource | Thường cần chuyển thành labels hoặc metadata | Phụ thuộc exporter mapping và receiver | Có thể giữ riêng hoặc map thành dimensions |
| High-cardinality attributes | Có thể bị giới hạn bởi quota/index policy | Tạo nhiều series/labels và chi phí cao | Có thể bị reject/drop hoặc làm tăng series | Thường có cardinality limits/charge policy riêng |
| Explicit Histogram | Thường hỗ trợ nếu backend triển khai OTLP Histogram | Có thể map sang classic histogram | Phụ thuộc remote-write version/receiver | Phụ thuộc metric API và aggregation model |
| Exponential Histogram | Phải xác minh native support | Không nên giả định được giữ nguyên; có thể cần chuyển đổi | Phụ thuộc exporter, protocol và receiver | Phụ thuộc vendor/version |
| Prometheus native histogram | Không phải data type OTLP giống hệt; cần mapping | Có nếu server/version/config hỗ trợ | Phụ thuộc Remote Write protocol/version | Phụ thuộc tương thích Prometheus ingestion |
| Exemplars | Có thể giữ OTel exemplar nếu ingest path hỗ trợ | Cần hỗ trợ scrape/storage và exemplar query/UI | Phải xác minh exporter/receiver có truyền exemplar | Cần hỗ trợ ingest, retention và trace linking |
| Trace-to-metric linking | Cần trace ID/span ID exemplar và trace backend liên kết | Cần exemplar UI và trace datasource được cấu hình | Phụ thuộc receiver/storage/UI | Thường cần cấu hình trace/metric datasource và tenant mapping |

Hãy điền bảng này cho từng đích thực tế sau khi thử nghiệm. Dùng trạng thái `PASS`, `PARTIAL`, `DROP/UNSUPPORTED` và ghi version/protocol để không nhầm khả năng chung của chuẩn với khả năng của sản phẩm.

## 8. Đích OTLP-native: những gì cần xác minh

OTLP giữ được nhiều cấu trúc của OTel data model hơn các format đơn giản hóa, nhưng backend vẫn có thể áp quota hoặc chỉ hỗ trợ một phần signal/aggregation.

Kiểm tra:

- OTLP/gRPC hay OTLP/HTTP; phiên bản và content type được hỗ trợ.
- Resource attributes có được giữ riêng và query được không.
- Instrumentation Scope name/version/schema URL có được giữ không.
- Attribute types, arrays và maximum value length.
- Explicit Histogram và Exponential Histogram có được ingest không.
- Cumulative/delta temporality có được hỗ trợ hoặc chuyển đổi không.
- Exemplar có được giữ và truy vấn không.
- Attribute/metric cardinality, retention và payload size limits.

Ví dụ Collector OTLP exporter:

```yaml
exporters:
  otlp:
    endpoint: otel-backend.example:4317
    tls:
      insecure: false

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
```

Endpoint và TLS credentials cần được cấu hình theo backend. Thành công ở bước OTLP export chỉ chứng minh đích chấp nhận request; cần query lại dữ liệu để kiểm tra attributes, histogram và exemplars đã được lưu.

## 9. Đích Prometheus scrape

Với Prometheus exporter của Collector, Collector mở một endpoint metrics exposition để Prometheus scrape. Trong đường này, cần kiểm tra mapping từ OTLP data model sang Prometheus:

- Metric name translation và unit suffix.
- Attribute-to-label mapping, escaping và label collision.
- Resource attributes có được promote thành labels không.
- Histogram classic/native mapping.
- Exemplar có xuất hiện trong exposition và được Prometheus lưu không.
- Scrape interval có làm mất các mẫu hoặc làm tăng staleness không.

Ví dụ luồng:

```mermaid
flowchart LR
    A[Spring Boot OTel SDK] -->|OTLP| B[Collector]
    B -->|Prometheus exposition| C[Prometheus scrape]
    C --> D[Prometheus TSDB]
    D --> E[Dashboard / alert]
```

Nếu dùng Prometheus scrape trực tiếp `/actuator/prometheus` đồng thời nhận cùng metric qua OTLP, có thể tạo hai nguồn đo. Chọn một ingest path cho từng metric family hoặc phân biệt chúng rõ ràng để query không double count.

## 10. Đích Prometheus Remote Write

Prometheus Remote Write là giao thức đẩy samples từ sender đến receiver. Khi Collector dùng `prometheusremotewrite` exporter, cần xác minh cả mapping của exporter lẫn khả năng của receiver. Hỗ trợ Remote Write không đồng nghĩa với hỗ trợ mọi extension hoặc feature mới của protocol.

Kiểm tra:

- Remote Write protocol version mà exporter và receiver cùng hỗ trợ.
- Exemplars có được serialize, nhận, lưu và trả về qua query/UI không.
- Native histograms có được truyền và giữ không.
- Label names/values có được giới hạn hoặc chuẩn hóa không.
- Out-of-order samples, retries và duplicate ingestion được xử lý ra sao.
- Authentication, tenant headers, TLS và quotas.

Ví dụ cấu hình tối giản (các tùy chọn thực tế phụ thuộc phiên bản exporter):

```yaml
exporters:
  prometheusremotewrite:
    endpoint: https://metrics.example/api/v1/write

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheusremotewrite]
```

Không kết luận exemplar hoặc native histogram được hỗ trợ chỉ vì Remote Write endpoint trả thành công. Gửi fixture có exemplar/histogram cụ thể rồi đọc lại ở receiver/backend.

## 11. Đánh giá vendor-managed destinations

Với dịch vụ observability do nhà cung cấp quản lý, đọc capability matrix và giới hạn của đúng plan/region/version. Đặc biệt kiểm tra:

- Attribute allowlist/denylist và maximum indexed attributes.
- Resource mapping và service identity rules.
- Metric name translation, unit normalization và reserved labels.
- Histogram type nào được nhận, lưu và dùng để tính percentile.
- Exemplar ingestion, retention và UI trace linking.
- Trace backend có cùng tenant/project với metrics backend không.
- Cardinality quotas, ingestion limits, retention và pricing dimensions.
- Có hỗ trợ OTLP Logs/Traces/Metrics đồng nhất hay phải dùng nhiều endpoint.

Một vendor có thể nhận exemplar nhưng không tạo link nếu trace datasource nằm ở project khác hoặc trace ID không có quyền truy cập. Tương tự, backend có thể ingest histogram nhưng UI chỉ hiển thị một số aggregation. Kiểm tra cả API/query layer và UI mà người vận hành sẽ dùng.

## 12. Kiểm thử attributes bằng fixture có chủ đích

Tạo một span/metric/log test với một bộ field đại diện:

```text
service.name = checkout-api
deployment.environment.name = staging
http.request.method = POST
http.response.status_code = 201
app.feature = checkout-v2
```

Sau khi gửi qua Collector đến từng đích, kiểm tra:

1. `service.name` có thể filter/group được.
2. `deployment.environment.name` không bị mất hoặc nhầm với span attribute.
3. `http.response.status_code` giữ kiểu và giá trị đúng.
4. Custom attribute `app.feature` được giữ, escape hoặc loại bỏ theo policy đã biết.
5. Không có collision khi chuyển key thành label.
6. Attribute nhạy cảm đã bị redact trước khi export.

Thử thêm một attribute có giá trị dài, một array và một key chứa dấu chấm để phát hiện giới hạn/translation. Dùng dữ liệu giả lập và xác nhận kết quả ở backend, không chỉ xem Collector debug output.

## 13. Kiểm thử histogram end-to-end

Tạo một histogram test với các observation đã biết, ví dụ request duration: 0.01 s, 0.03 s, 0.08 s, 0.15 s và 0.4 s. Cấu hình explicit boundaries phù hợp, phát từ SDK và kiểm tra ở đích:

- Count phải bằng số observation đã ghi.
- Sum phải tương ứng tổng giá trị theo unit.
- Với OTel explicit Histogram, tổng `bucket_counts` phải khớp `count` (các bucket là số đếm theo từng khoảng, không mặc định là cumulative). Nếu đích chuyển sang Prometheus classic histogram, các `_bucket` counts được biểu diễn tích lũy và phải không giảm theo `le`.
- Unit phải giữ đúng là seconds hoặc được chuyển đổi có chủ đích.
- Query percentile phải dựa trên histogram buckets/aggregation đúng.
- Nếu test Exponential Histogram, xác minh scale, positive/negative buckets và cách đích chuyển đổi.

Khi so sánh hai đích, quy về cùng unit và aggregation. Không so sánh trực tiếp classic histogram với exponential/native histogram nếu chưa hiểu phép chuyển đổi và độ chính xác.

Ví dụ query percentile cho classic Prometheus histogram (tên metric/labels chỉ minh họa):

```promql
histogram_quantile(
  0.95,
  sum by (le, service_name, http_route) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
```

Nếu metric được exporter đặt tên khác hoặc labels dùng tên khác, cập nhật query theo exposition thực tế. Kiểm tra bucket label `le` và đơn vị trước khi đưa vào SLO.

## 14. Kiểm thử exemplar và trace linking

Một test exemplar cần tạo observation khi span đang active. Ví dụ logic:

```java
Span span = tracer.spanBuilder("checkout.calculate-total").startSpan();
try (Scope scope = span.makeCurrent()) {
    requestDuration.record(0.125, Attributes.of(
            AttributeKey.stringKey("http.route"), "/checkout"));
} finally {
    span.end();
}
```

Trong môi trường test, cấu hình sampler giữ trace và metric reader/exemplar reservoir phù hợp. API cụ thể để cấu hình exemplar filter/reservoir phụ thuộc OpenTelemetry Java SDK version; không giả định default reservoir giữ mọi observation.

Xác minh theo chuỗi:

1. Span có Trace ID/Span ID hợp lệ và được export.
2. Metric data point có exemplar tương ứng.
3. Exemplar chứa Trace ID/Span ID đúng của span active.
4. Collector exporter/receiver không loại exemplar.
5. Backend lưu exemplar và query trả lại nó.
6. UI có thể mở trace tương ứng trong đúng datasource/tenant.

Nếu bước 1 pass nhưng bước 2 fail, kiểm tra SDK exemplar filter/reservoir và active context. Nếu bước 2 pass nhưng backend không có exemplar, kiểm tra exporter/protocol/receiver. Nếu backend có exemplar nhưng link không mở, kiểm tra trace retention, datasource mapping và quyền truy cập.

## 15. Ma trận kiểm thử cho từng đích

| Test | OTLP-native | Prometheus scrape | Remote Write | Vendor-managed |
|---|---|---|---|---|
| Resource attributes | Query được riêng | Kiểm tra conversion thành labels/metadata | Kiểm tra exporter/receiver mapping | Kiểm tra resource mapping |
| Scalar attributes | Giữ đúng kiểu/giá trị | Kiểm tra label string và escaping | Kiểm tra label translation | Kiểm tra indexed/custom attributes |
| Array/long values | Kiểm tra support/limits | Kiểm tra stringify/drop/truncate | Kiểm tra receiver limits | Kiểm tra payload/index limits |
| Explicit Histogram | Count/sum/buckets/unit | Classic/native mapping | Protocol/receiver mapping | Native metric API và query |
| Exponential Histogram | Native support hoặc conversion | Xác minh conversion/loss | Xác minh protocol support | Xác minh vendor/version |
| Exemplar | Lưu và query exemplar | Scrape/storage/query/UI | Remote Write round-trip | Ingest/retention/trace link |
| Trace link | Trace tồn tại và link đúng | Datasource trace được cấu hình | UI/receiver hỗ trợ exemplar | Cùng project/tenant và permission |
| Cardinality | Quota/index limits | Active series/label limits | Receiver quota | Vendor quota/pricing |

Kết quả cần ghi rõ `PASS`, `PARTIAL` hoặc `UNSUPPORTED`, kèm version và evidence query. Không dùng một kết quả từ staging version để suy ra khả năng của production plan/version khác.

## 16. Những nguyên nhân làm exemplar không xuất hiện

- Không có active span khi metric được ghi.
- Trace context không được propagate qua async boundary.
- Sampler loại trace hoặc SDK exemplar filter không chọn observation.
- Metric reader/exporter không hỗ trợ exemplar trong cấu hình đang dùng.
- Collector component hoặc protocol bridge làm mất exemplar.
- Prometheus scrape/Remote Write receiver không lưu exemplar.
- Backend lưu nhưng query API/UI không hiển thị.
- Trace đã hết retention hoặc nằm ở datasource/tenant khác.
- Trace ID/Span ID bị loại khỏi exemplar vì policy bảo mật.

Không khắc phục bằng cách thêm Trace ID vào metric labels; điều đó tạo cardinality cao và không tương đương exemplar.

## 17. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ kiểm tra endpoint OTLP trả thành công | Không biết attributes/histograms/exemplars có được lưu không | Query lại dữ liệu ở backend |
| Promote mọi Resource attributes thành Prometheus labels | Cardinality và chi phí tăng | Chọn allowlist Resource attributes |
| Giả định mọi typed attributes giữ nguyên qua Prometheus | Query số có thể không hoạt động khi thành string label | Kiểm tra type mapping và label translation |
| Đổi unit nhưng giữ dashboard query cũ | Latency/SLO sai | Quy đổi unit và bucket boundaries |
| Gộp histogram có boundaries khác nhau | Percentile không chính xác | Chuẩn hóa boundaries hoặc tách aggregation |
| Nhầm Summary quantiles với Histogram | Không thể aggregate quantiles đúng giữa replicas | Dùng histogram phù hợp cho fleet-wide percentile |
| Giả định Exponential Histogram luôn thành native histogram | Dữ liệu có thể bị convert hoặc drop | Test exporter/receiver/backend version cụ thể |
| Bật exemplar nhưng trace không tồn tại | Link metric mở trace rỗng | Kiểm tra sampling, retention và trace datasource |
| Dùng Trace ID làm metric label | Tạo series theo từng request | Dùng exemplar |
| Fan-out đến nhiều đích mà không so sánh mapping | Mỗi backend có semantics khác nhau | Chạy cùng fixture và so sánh kết quả từng đích |

## Checklist đánh giá destination

- [ ] Ghi rõ backend, plan/version, protocol và Collector exporter/receiver version.
- [ ] Kiểm tra Resource attributes, span attributes và metric data point attributes riêng biệt.
- [ ] Kiểm tra scalar/array types, key escaping, value length và collision.
- [ ] Đánh giá Resource-to-label conversion và cardinality budget.
- [ ] Xác nhận metric name translation, unit suffix và label names ở đích.
- [ ] Kiểm tra Explicit Histogram, Exponential Histogram và Prometheus native histogram mapping.
- [ ] Xác nhận count, sum, buckets, unit, temporality và aggregation.
- [ ] Kiểm thử exemplar từ SDK qua Collector đến backend/UI.
- [ ] Xác nhận trace ID/span ID của exemplar trỏ đến trace còn tồn tại.
- [ ] Kiểm tra Remote Write protocol version và exemplar/native histogram support nếu dùng.
- [ ] Chạy cùng fixture trên mọi đích và ghi PASS/PARTIAL/UNSUPPORTED.
- [ ] Kiểm tra cardinality, quotas, retention, authentication và tenant mapping.

Khả năng tương thích phải được xác minh ở toàn bộ đường đi, từ Java SDK qua Collector và protocol đến backend/query UI. OTLP-native thường giữ được cấu trúc OTel phong phú hơn, còn Prometheus và Remote Write cần ánh xạ attributes thành labels và histogram sang dạng mà đích hỗ trợ. Exemplar chỉ hữu ích khi SDK chọn mẫu, exporter giữ context, backend lưu và trace tương ứng còn truy cập được. Dùng fixture có chủ đích, kiểm tra lại dữ liệu tại từng đích và ghi rõ giới hạn theo version sẽ giúp lựa chọn backend mà không mất semantics hoặc tạo cardinality ngoài dự kiến.
