# Phân biệt tương thích giao thức với giữ nguyên ngữ nghĩa dữ liệu

Một ứng dụng Java/Spring Boot gửi telemetry đến Collector qua OTLP gRPC hoặc OTLP/HTTP có thể kết nối thành công, nhận phản hồi thành công và vẫn gặp lỗi quan sát ở bước sau: backend không nhóm dữ liệu theo service như trước, histogram cho kết quả khác, log không còn liên kết với trace, hoặc một thuộc tính quan trọng bị đổi tên hay mất kiểu dữ liệu. Đây là khác biệt giữa **tương thích giao thức** và **bảo toàn ngữ nghĩa dữ liệu**.

Tương thích giao thức trả lời câu hỏi hai thành phần có thể trao đổi payload theo transport, encoding và contract được hỗ trợ hay không. Bảo toàn ngữ nghĩa trả lời câu hỏi dữ liệu sau khi đi qua SDK, Collector, exporter và backend còn biểu đạt cùng ý nghĩa hay không. Một pipeline có thể đạt điều kiện đầu nhưng không đạt điều kiện thứ hai.

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, chương Tương thích hệ sinh thái. Nội dung phân biệt các tầng tương thích OTLP với ngữ nghĩa của Resource, spans, metrics, logs và semantic conventions; chỉ ra nơi dữ liệu có thể bị đổi hoặc mất; và hướng dẫn kiểm chứng bằng fixture trước khi thay SDK, Collector, exporter hoặc backend.

## 1. Hai câu hỏi khác nhau

Hãy xét một ứng dụng gửi OTLP/HTTP đến Collector. Collector trả response thành công, nhưng dashboard latency sau migration giảm bất thường. Kết nối và protocol có thể hoàn toàn đúng; nguyên nhân có thể là backend mới diễn giải histogram khác, transform làm mất bucket hoặc query dùng sai temporality.

| Khía cạnh | Tương thích giao thức | Bảo toàn ngữ nghĩa |
|---|---|---|
| Câu hỏi | Payload có được nhận và giải mã? | Dữ liệu còn mang đúng ý nghĩa? |
| Phạm vi | Transport, endpoint, encoding, schema/protocol | Resource, signal fields, types, units, context, conventions |
| Bằng chứng | Kết nối, OTLP response, receiver accepted | So sánh record và query trước/sau |
| Lỗi điển hình | Sai port, TLS, content type, protocol | Sai service grouping, mất exemplar, đổi histogram |
| Kết quả | Có thể truyền dữ liệu | Có thể diễn giải và sử dụng dữ liệu đúng |

~~~mermaid
flowchart LR
    A["Java SDK / Agent"] --> B["OTLP transport"]
    B --> C["Collector receiver"]
    C --> D["Processors"]
    D --> E["Exporter"]
    E --> F["Backend"]
    G["Protocol compatibility"] -.-> B
    G -.-> C
    H["Semantic preservation"] -.-> A
    H -.-> D
    H -.-> E
    H -.-> F
~~~

Không được suy ra rằng dữ liệu đã được bảo toàn chỉ vì:
- TCP/TLS connection thành công.
- gRPC hoặc HTTP request nhận response thành công.
- Collector báo receiver accepted.
- Backend hiển thị một số record.
- Số lượng ingest gần bằng baseline.

Cần kiểm tra cả cấu trúc và ý nghĩa của dữ liệu sau từng chặng.

## 2. Các tầng tương thích cần đánh giá

Một thay đổi telemetry có thể được đánh giá theo các tầng:

1. **Transport compatibility:** DNS, port, TCP/TLS, HTTP/2, proxy và network route hoạt động.
2. **Protocol compatibility:** gRPC/HTTP, OTLP service/path, encoding, content type và message size phù hợp.
3. **Data model compatibility:** receiver giải mã đúng Resource, Scope, spans, metrics, logs, events, links và exemplars.
4. **Semantic compatibility:** tên field, kiểu, đơn vị, temporality và quy ước vẫn biểu đạt cùng ý nghĩa.
5. **Pipeline compatibility:** Collector processors/exporters không drop, flatten, rename hoặc transform ngoài dự kiến.
6. **Backend compatibility:** backend ingest, lưu, index, query và hiển thị các trường cần thiết.
7. **Operational compatibility:** sampling, retry, queue, retention, access control, alert và dashboard vẫn hoạt động theo mục tiêu.

| Tầng | Ví dụ kiểm tra | Bằng chứng cần có |
|---|---|---|
| Transport | TLS handshake đến endpoint mới | Kết nối từ runtime thực tế |
| Protocol | OTLP gRPC hoặc HTTP Protobuf | Request/response và receiver acceptance |
| Data model | ResourceSpans/ResourceMetrics/ResourceLogs | Payload hoặc normalized records |
| Semantic | Histogram unit/temporality | So sánh cùng measurement fixture |
| Pipeline | Transform/filter/attributes processors | Output trước và sau từng processor |
| Backend | Query trace/log/metric | Kết quả truy vấn tương đương |
| Operational | Alert và retention | Canary, SLO và runbook |

Một migration chỉ nên được xem là hoàn tất khi các tầng liên quan đã được xác minh.

## 3. OTLP gRPC và OTLP/HTTP có thể tương thích transport nhưng không chứng minh semantic preservation

OTLP định nghĩa cách biểu diễn telemetry và các phương thức truyền dữ liệu. Hai transport phổ biến là:
- OTLP/gRPC: Protobuf qua gRPC/HTTP/2.
- OTLP/HTTP Protobuf: Protobuf trong HTTP request, thường dùng các path theo signal.

Các endpoint mặc định thường gặp là 4317 cho gRPC và 4318 cho HTTP, nhưng cấu hình thực tế có thể khác.

Ví dụ Java agent gửi gRPC:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

Ví dụ Java agent gửi HTTP Protobuf:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
~~~

Collector có thể bật cả hai receiver:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
~~~

Nếu cả hai đường đều nhận được payload, điều đó chứng minh receiver hỗ trợ transport tương ứng. Nó chưa chứng minh exporter downstream hoặc backend giữ nguyên mọi trường và ý nghĩa.

### 3.1 Response thành công không đồng nghĩa mọi record đều được nhận

OTLP có thể trả thông tin partial success cho một số trường hợp. Cần kiểm tra response body/status và exporter logs thay vì chỉ xem HTTP 200 hoặc gRPC call hoàn tất. Một phần dữ liệu có thể bị từ chối trong khi phần còn lại được chấp nhận.

Trong test, ghi lại:
- Số records gửi.
- Số records được receiver chấp nhận.
- Số records bị từ chối và lý do.
- Số records sau processors.
- Số records backend ingest.

Không chỉ kiểm tra exit code hoặc một metric tổng hợp.

## 4. OTLP Data Model là hợp đồng dữ liệu

OTLP tổ chức telemetry theo signal và theo Resource/Instrumentation Scope. Cấu trúc khái quát:

~~~text
Traces:
  ResourceSpans
    Resource
    ScopeSpans
      InstrumentationScope
      Span[]

Metrics:
  ResourceMetrics
    Resource
    ScopeMetrics
      InstrumentationScope
      Metric[]

Logs:
  ResourceLogs
    Resource
    ScopeLogs
      InstrumentationScope
      LogRecord[]
~~~

Ba signal dùng cùng mô hình grouping:
- **Resource:** entity phát telemetry, ví dụ service/process/container.
- **Instrumentation Scope:** thư viện hoặc instrumentation component tạo telemetry.
- **Record:** span, metric data point hoặc log record cụ thể.

Nếu backend flatten hoặc chuyển đổi các nhóm này, cần kiểm tra service identity và scope metadata có còn phân biệt được không.

### 4.1 Resource và Instrumentation Scope không thể hoán đổi

Ví dụ:

~~~text
Resource:
  service.name = orders-api
  service.version = 2.3.0
  deployment.environment.name = production

Instrumentation Scope:
  name = io.opentelemetry.spring
  version = 2.1.0
~~~

Resource cho biết service đang phát telemetry. Scope cho biết instrumentation library tạo record. Nếu backend gộp scope name vào service name hoặc bỏ Resource attributes, truy vấn theo service/version có thể thay đổi.

Không sửa `service.name` để biểu diễn tên thư viện instrumentation. Không đưa version của agent vào `service.version`; nếu cần, ghi nhận riêng theo metadata đã thống nhất.

## 5. Kiểm tra ngữ nghĩa của traces

Một span có nhiều thành phần cần được bảo toàn:
- Trace ID, Span ID và Parent Span ID.
- Span name và SpanKind.
- Start/end timestamps.
- Attributes.
- Events và timestamps của events.
- Links và SpanContext được tham chiếu.
- Status và status description.
- Resource và Instrumentation Scope.

### 5.1 Trace identity và parent-child

Một backend có thể hiển thị span nhưng không giữ parent relationship. Khi đó trace vẫn có record nhưng topology bị sai.

Fixture nên tạo:
- Một root/server span.
- Một child/client span.
- Một span ở service downstream.
- Một event.
- Một link đến context khác.
- Một span status ERROR.

Sau khi đổi exporter/backend, xác nhận Trace ID, Span ID, Parent Span ID và SpanKind còn nguyên theo contract. Nếu backend tạo internal ID riêng, vẫn phải có cách truy xuất OTLP identity gốc.

### 5.2 Status và exception semantics

Span status có ý nghĩa khác với HTTP response code:
- UNSET: chưa đặt status rõ ràng.
- OK: operation được đánh dấu thành công.
- ERROR: operation được đánh dấu lỗi.

Backend có thể hiển thị status thành nhãn khác, nhưng mapping phải giữ khả năng phân biệt trạng thái. Không suy ra mọi HTTP 4xx đều là span ERROR hoặc mọi HTTP 5xx đều được tự động đánh dấu giống nhau nếu instrumentation chưa cấu hình như vậy.

Exception event cũng cần giữ exception type/message theo data policy. Nếu exporter hoặc backend bỏ event, trace có thể vẫn tồn tại nhưng mất bằng chứng lỗi.

### 5.3 Events và Links

Events ghi mốc xảy ra bên trong span; links mô tả quan hệ giữa span contexts mà không nhất thiết là parent-child. Backend chỉ lưu spans mà bỏ links vẫn có thể trông như trace hợp lệ, nhưng quan hệ batch/fan-in có thể mất.

Test event count, event names, timestamps, attributes và link Trace ID/Span ID. Đừng chỉ kiểm tra span count.

## 6. Kiểm tra ngữ nghĩa của metrics

Metrics là signal dễ bị hiểu sai khi thay backend vì data type, temporality và aggregation ảnh hưởng trực tiếp đến kết quả query.

Các dạng dữ liệu thường gặp:
- Gauge: giá trị đo tại một thời điểm.
- Sum: tổng hợp các measurements, có thể monotonic hoặc non-monotonic.
- Histogram: phân phối measurements qua buckets/count/sum.
- Exponential Histogram: biểu diễn phân phối theo cấu trúc exponential.

### 6.1 Temporality

Hai kiểu temporality quan trọng:
- **Cumulative:** data point thể hiện tổng tích lũy từ start time.
- **Delta:** data point thể hiện phần thay đổi trong một khoảng thời gian.

Một backend/exporter chuyển đổi hoặc diễn giải sai temporality có thể làm counter bị đếm lại hoặc bị mất delta. Cùng một tên metric nhưng temporality khác không nhất thiết tạo kết quả tương đương.

Test bằng chuỗi measurements có expected values rõ ràng, ví dụ counter tăng 3, sau đó tăng 2:
- Delta: các điểm lần lượt có giá trị 3 và 2.
- Cumulative: các điểm lần lượt có giá trị 3 và 5.

Đây là fixture đơn giản; cần xét start timestamp, reset và aggregation trong implementation thật.

### 6.2 Histogram buckets

Histogram cần giữ hoặc chuyển đổi có kiểm soát:
- Count.
- Sum.
- Bucket counts.
- Explicit bucket boundaries hoặc exponential scale/offset.
- Start/end timestamps.
- Temporality.
- Exemplars nếu có.

Nếu backend chỉ giữ count/sum nhưng bỏ buckets, percentile query có thể không còn khả dụng. Nếu bucket boundaries đổi, p95/p99 có thể khác dù cùng raw request latency.

Không so sánh hai percentile chỉ dựa trên metric name. So sánh aggregation, bucket boundaries và query function.

### 6.3 Units và scale

Một metric có thể được ghi bằng milliseconds hoặc seconds. Nếu unit metadata bị mất hoặc backend tự chuyển đổi không nhất quán, dashboard có thể lệch 1.000 lần.

Semantic conventions và instrument API cần thống nhất unit. Kiểm tra:
- Metric name.
- Unit.
- Value type.
- Aggregation.
- Temporality.
- Scale conversion.
- Dashboard axis/threshold.

Không sửa query để nhân/chia một hệ số nếu chưa xác định sai lệch đến từ instrument, exporter hay backend.

### 6.4 Exemplars

Exemplar có thể liên kết measurement với Trace ID/Span ID. Backend mới có thể ingest histogram nhưng không giữ exemplar hoặc UI không hiển thị link. Đây là trường hợp protocol và metric ingest hoạt động, nhưng một phần ngữ nghĩa điều tra đã mất.

Test exemplar trong OTLP output và backend query/UI. Nếu backend không hỗ trợ, ghi rõ giới hạn và phương án điều hướng thay thế.

## 7. Kiểm tra ngữ nghĩa của logs

OpenTelemetry LogRecord có các trường:
- Timestamp và ObservedTimestamp.
- SeverityNumber và SeverityText.
- Body.
- Resource và Instrumentation Scope.
- Attributes.
- Trace ID, Span ID và Trace flags.
- Event name nếu có.

Một backend có thể nhận log body nhưng làm mất Trace ID/Span ID, hoặc chuyển SeverityNumber thành text không nhất quán. Log vẫn xuất hiện trong search nhưng khả năng correlate với trace đã giảm.

### 7.1 Body và attributes

Body có thể là string hoặc cấu trúc giá trị. Exporter/backend có thể flatten structured body thành JSON string hoặc tách thành fields. Nếu query/dashboard phụ thuộc nested keys, cần kiểm tra mapping.

Attributes mô tả metadata của log record. Không nên tự động coi `trace_id` trong body/attributes tương đương với top-level Trace ID của LogRecord. Correlation cần được map đúng theo data model.

### 7.2 Timestamp và severity

Timestamp là thời điểm sự kiện xảy ra; ObservedTimestamp là thời điểm telemetry system quan sát record. Khi log đi qua queue/retry, hai giá trị có thể khác nhau đáng kể.

SeverityNumber và SeverityText có thể được map từ logging framework. Test mapping cho TRACE/DEBUG/INFO/WARN/ERROR và kiểm tra backend query không gộp các mức khác nhau ngoài ý muốn.

## 8. Semantic Conventions: giữ ý nghĩa của attribute

Semantic conventions chuẩn hóa tên và ý nghĩa attributes cho HTTP, database, RPC, messaging, runtime và các domain khác. Tương thích ngữ nghĩa không chỉ là giữ nguyên string key; cần giữ:
- Tên key.
- Kiểu dữ liệu.
- Đơn vị.
- Giá trị hợp lệ.
- Phạm vi áp dụng.
- Meaning và cardinality expectation.
- Trạng thái deprecated/replaced nếu schema thay đổi.

Ví dụ các thuộc tính HTTP có thể mô tả method, route template, status code và server/client endpoint. Nếu backend rename hoặc flatten chúng, dashboard/query phải cập nhật mapping tương ứng.

### 8.1 Attribute rename không phải luôn là mapping tương đương

Giả sử convention mới thay key cũ bằng key mới. Có thể tạo compatibility mapping trong một khoảng thời gian, nhưng phải kiểm tra:
- Hai key có cùng meaning không?
- Kiểu dữ liệu có giống không?
- Key cũ có được dùng trong query/alert không?
- Key mới có thể cùng tồn tại với key cũ không?
- Có nguy cơ double-count khi backend nhận cả hai không?

Không map hai thuộc tính khác meaning vào cùng một key chỉ vì tên gần nhau.

### 8.2 Schema URL và versioning

Instrumentation scope hoặc telemetry data có thể mang schema URL để chỉ ra schema convention áp dụng. Schema evolution cần được xem như migration dữ liệu:
- Ghi version/schema URL trước và sau.
- Xác định transform cần thiết.
- Test record cũ và mới.
- Giữ mapping cho dashboard/alert trong thời gian chuyển tiếp.
- Xóa compatibility transform khi consumer cũ đã được cập nhật.

Không giả định backend tự động hiểu mọi schema URL hoặc tự chuyển mọi attribute cũ sang mới. Xác minh behavior cụ thể của pipeline.

## 9. Kiểu dữ liệu và serialization

Một attribute có thể là string, boolean, integer, double, array hoặc key-value structure theo data model. Một backend có thể chỉ hỗ trợ một tập con hoặc flatten thành kiểu khác.

Ví dụ:
~~~text
app.retry.count = integer(3)
app.cache.hit = boolean(true)
app.tags = array(["blue", "priority"])
app.context = key-value structure
~~~

Nếu exporter/backend chuyển integer thành string, query numeric comparison có thể không hoạt động. Nếu array bị nối thành chuỗi, filter theo phần tử sẽ thay đổi. Nếu nested structure bị flatten, key collision có thể xảy ra.

Test kiểu dữ liệu, null/missing behavior và nested attributes bằng fixture. Đừng chỉ so sánh text hiển thị trên UI.

### 9.1 Unknown attributes

Một component có thể giữ unknown attributes, component khác có thể drop, rename hoặc không index chúng. Với custom attributes quan trọng, cần:
- Định nghĩa owner và purpose.
- Đặt namespace/key convention.
- Kiểm tra type.
- Kiểm tra backend storage/query support.
- Kiểm tra retention và cardinality.
- Bổ sung test khi đổi exporter/backend.

Không dựa vào một custom attribute duy nhất cho logic alert quan trọng nếu chưa có contract và test.

## 10. Collector có thể làm thay đổi semantics

Collector không chỉ là relay. Processors có thể:
- Add/upsert/delete Resource hoặc record attributes.
- Filter/drop spans, metrics hoặc logs.
- Transform body, attribute name/type.
- Tail sample traces.
- Aggregate hoặc convert signal qua connector.
- Route telemetry sang exporter khác.
- Batch và thay đổi thời điểm export.

Mỗi processor cần được xem là một bước biến đổi contract. Ghi rõ input/output mong đợi và test trước/sau processor.

~~~mermaid
flowchart TD
    A["OTLP input"] --> B["Receiver decode"]
    B --> C["Resource / attributes"]
    C --> D["Filter / transform / sampling"]
    D --> E["Batch / routing"]
    E --> F["Exporter mapping"]
    F --> G["Backend data model"]
    H["Semantic fixture"] -.-> B
    H -.-> D
    H -.-> G
~~~

### 10.1 Transform có thể giữ protocol nhưng đổi ý nghĩa

Ví dụ:
- Rename `http.route` thành custom key nhưng dashboard vẫn truy vấn key cũ.
- Convert status code integer thành string.
- Drop Resource `service.version`.
- Xóa Trace ID trong LogRecord context.
- Drop histogram exemplars.
- Filter spans theo điều kiện quá rộng.

Receiver vẫn nhận OTLP và exporter vẫn gửi request thành công. Tuy nhiên, semantic contract đã thay đổi.

### 10.2 Test từng boundary

Khi có transform, thu output ở:
1. Sau receiver.
2. Sau từng processor quan trọng.
3. Trước exporter.
4. Sau backend ingest/query.

So sánh fixture ở từng điểm để xác định nơi đầu tiên semantics thay đổi. Không cần bật debug dump toàn bộ production payload; dùng dữ liệu synthetic trong môi trường test.

## 11. Backend có thể hiển thị dữ liệu khác mà không làm thay đổi payload

Một số khác biệt đến từ cách backend lưu trữ/query:
- Resource attributes được flatten vào labels.
- Span attributes được index theo allowlist.
- Histogram được downsample hoặc chuyển bucket.
- Logs structured body được parse thành fields.
- Trace IDs được hiển thị với prefix/format riêng.
- Severity được map sang level nội bộ.
- Exemplars được lưu nhưng UI không có navigation.

Cần phân biệt:
- Payload đã thay đổi trước backend.
- Backend lưu dữ liệu khác.
- Query/visualization diễn giải khác.
- UI chỉ hiển thị subset.

Khi điều tra, lấy dữ liệu ở tầng gần ingest nhất có thể và so sánh với backend query. Không sửa instrumentation nếu nguyên nhân nằm ở dashboard mapping.

## 12. Xây dựng semantic compatibility matrix

Một matrix giúp đánh giá từng signal và field trước khi thay thành phần.

| Dữ liệu | Producer | Collector/exporter | Backend | Tiêu chí bảo toàn |
|---|---|---|---|---|
| Resource service.name | Java agent/SDK | Giữ Resource | Resource/labels | Tên service ổn định |
| Resource service.version | Runtime config | Không drop | Queryable | Phân biệt release |
| Trace/Span ID | Tracer | Giữ identity | Trace identity | ID và parent relation còn |
| Span events | Instrumentation | Không filter ngoài policy | Event storage | Name/time/attributes còn |
| Span links | Tracer | Giữ links | Link support | Context tham chiếu còn |
| Histogram | MeterProvider | Không đổi aggregation ngoài policy | Histogram storage | Count/sum/buckets tương đương |
| Temporality | MetricReader/exporter | Conversion có chủ đích | Query semantics | Delta/cumulative đúng |
| Exemplar | SDK | Giữ exemplar | Exemplar support | Trace context mở được trace |
| Log body/severity | Logging bridge | Parse/mapping đúng | Body/level | Nội dung và severity đúng |
| Log Trace ID/Span ID | Active Context | Giữ top-level fields | Correlation | Link log đến trace/span |
| Semantic attributes | Instrumentation | Transform có version | Search/query | Name/type/meaning đúng |

Điền matrix bằng trạng thái:
- **Preserved:** giữ nguyên.
- **Mapped:** đổi có chủ đích và có mapping được kiểm chứng.
- **Transformed:** có thay đổi semantics được ghi nhận.
- **Dropped:** loại theo policy.
- **Unsupported:** thành phần đích không hỗ trợ.
- **Unknown:** chưa có bằng chứng.

Không đánh dấu Preserved chỉ vì field xuất hiện với cùng tên. Phải xác nhận type, meaning và query behavior.

## 13. Thiết kế semantic fixture

Một fixture tốt chứa đủ cấu trúc để phát hiện thay đổi ngữ nghĩa:

### Traces
- Resource có service.name/version/environment.
- Scope có name/version/schema URL.
- Root/server span và child/client span.
- Status ERROR.
- Event có timestamp và attributes.
- Link đến một SpanContext khác.
- Attribute string, integer, boolean và array.

### Metrics
- Counter/Sum với chuỗi delta/cumulative xác định.
- Gauge.
- Histogram có count/sum/buckets.
- Exemplar với Trace ID/Span ID.
- Resource và scope metadata.

### Logs
- Body string và structured body.
- SeverityNumber/SeverityText.
- Timestamp và ObservedTimestamp.
- Trace ID/Span ID/Trace flags.
- Resource, scope và custom attributes.

Dùng ID tổng hợp như `compat-trace-001` trong fixture test harness (Trace ID thực cần đúng format), không chứa dữ liệu thật.

### 13.1 Expected normalized output

Định nghĩa expected output độc lập với giao diện backend:
- Trace ID/Span ID và parent relation.
- Resource key/value/type.
- Metric aggregation/temporality/bucket values.
- Log severity/body/timestamps/correlation fields.
- Event/link identity.
- Attribute types và schema version.

So sánh normalized data thay vì screenshot dashboard. UI có thể đổi theo backend version, còn data contract cần được kiểm tra trực tiếp.

## 14. Quy trình kiểm chứng trước migration

1. Ghi lại producer/SDK/agent version và cấu hình Resource.
2. Ghi protocol, endpoint, Collector distribution và pipeline.
3. Lưu fixture OTLP hoặc dữ liệu test có expected output.
4. Gửi fixture qua đường hiện tại.
5. Thu kết quả sau receiver/processors/exporter.
6. Query backend hiện tại và lưu normalized result.
7. Chuyển fixture sang đường mới.
8. So sánh từng signal, field, type, timestamp và aggregation.
9. Phân loại khác biệt Preserved/Mapped/Transformed/Dropped/Unsupported.
10. Xác nhận dashboard/alert/query consumer đã được cập nhật.
11. Chạy canary và đo SLO/cost.
12. Chỉ cutover khi mọi khác biệt có owner và được chấp nhận.

### 14.1 So sánh bằng cùng input

Nếu hai backend nhận hai traffic stream khác nhau, chênh lệch volume có thể do workload chứ không phải compatibility. Dùng cùng fixture hoặc cùng canary identity trong cửa sổ so sánh.

Nếu dùng dual-write, nhớ rằng hai bản gửi đến hai backend là expected. Không query gộp hai backend rồi coi duplicate là lỗi của exporter.

## 15. Đánh giá thay đổi semantic conventions

Khi nâng instrumentation hoặc semantic conventions:
- Kiểm tra key deprecated/replaced.
- Kiểm tra type và unit.
- Kiểm tra span name convention.
- Kiểm tra Resource attributes.
- Kiểm tra database/HTTP/messaging conventions.
- Kiểm tra query/dashboard/alert.
- Kiểm tra cardinality thay đổi.
- Kiểm tra data retention và backfill nếu có.

Ví dụ một key mới có thể thay key cũ nhưng không phải lúc nào cũng tương đương hoàn toàn. Tạo transform có version và thời gian tồn tại rõ ràng nếu cần hỗ trợ consumer cũ.

### 15.1 Mixed-version environment

Trong rolling deployment, service version cũ và mới có thể phát hai schema convention khác nhau cùng lúc. Dashboard cần:
- Query được cả hai dạng trong thời gian chuyển tiếp.
- Tránh double-count khi cả hai key cùng tồn tại.
- Phân biệt service.version và instrumentation scope version.
- Có mốc kết thúc compatibility transform.

Không giữ mapping cũ vô thời hạn mà không có owner; nó làm pipeline phức tạp và khó dọn dẹp.

## 16. Failure modes và cách nhận biết

| Triệu chứng | Tầng có thể lỗi | Kiểm tra |
|---|---|---|
| Exporter không kết nối | Transport | DNS, port, TLS, network |
| HTTP 200 nhưng record thiếu | Protocol/partial success/pipeline | Response details, receiver, processors |
| Service bị gộp thành một | Resource semantics | service.name và Resource mapping |
| Trace có spans nhưng mất parent | Trace data model | Parent Span ID, links, transform |
| Histogram p99 đổi mạnh | Metric semantics | Temporality, buckets, unit, query |
| Counter tăng gấp đôi | Temporality/aggregation | Delta/cumulative conversion |
| Log có nhưng không mở được trace | Log context mapping | Top-level Trace ID/Span ID |
| Exemplar biến mất | Metric/exporter/backend support | OTLP output và backend capability |
| Attribute không query được | Type/indexing/backend | Attribute type, allowlist, index config |
| Alert không kích hoạt | Query/semantic drift | Dashboard/alert expression |
| Ingest bytes giảm bất thường | Filter/drop/sampling | Collector pipeline counters |
| Backend hiển thị khác nhưng payload đúng | Query/UI mapping | Backend data model và query |

Mỗi triệu chứng có thể có nhiều nguyên nhân. Dùng fixture và boundary inspection để xác định chính xác chặng gây thay đổi.

## 17. Định nghĩa acceptance criteria

Một thay đổi có thể chấp nhận một số khác biệt có chủ đích, nhưng phải ghi rõ.

Ví dụ:
- Resource service identity giữ nguyên.
- Trace/Span IDs và parent-child được giữ.
- Status/events/links được bảo toàn hoặc mapping đã được phê duyệt.
- Metrics temporality và aggregation cho kết quả tương đương.
- Histogram buckets/units không đổi ngoài kế hoạch.
- Exemplars giữ được trace context nếu backend yêu cầu.
- Logs giữ body/severity/timestamps và top-level trace context.
- Attributes đổi tên có mapping/version rõ.
- Dropped fields được liệt kê và có lý do.
- Dashboard/alert/query được test.
- Ingest, storage, latency và queue nằm trong budget.

Acceptance criteria cần chỉ rõ những trường nào bắt buộc, những trường nào có thể transform/drop và ngưỡng sai khác cho phép. Không dùng một tiêu chí chung "dữ liệu vẫn lên backend".

## 18. Checklist tương thích giao thức và ngữ nghĩa

### Protocol/transport
- [ ] Protocol gRPC hoặc HTTP Protobuf được xác định.
- [ ] Port/path/content type đúng.
- [ ] TLS/auth/network/proxy được kiểm tra.
- [ ] OTLP response/partial success được quan sát.
- [ ] Receiver distribution/version hỗ trợ component.

### Data model
- [ ] Resource và Scope được giữ đúng.
- [ ] Trace/Span/Parent IDs còn nguyên.
- [ ] Events, links và status được giữ.
- [ ] Metrics type, temporality, unit và buckets đúng.
- [ ] Exemplars được giữ nếu cần.
- [ ] Logs body, severity, timestamps và trace context đúng.
- [ ] Attribute types và nested values được kiểm tra.

### Semantic preservation
- [ ] Semantic convention/schema version được ghi.
- [ ] Attribute rename/type/unit mapping được kiểm chứng.
- [ ] Collector processors có expected input/output.
- [ ] Backend query/aggregation semantics tương đương.
- [ ] Dashboard/alert được kiểm tra bằng fixture.
- [ ] Dropped/transformed fields có owner và lý do.

### Migration governance
- [ ] Baseline và fixture trước thay đổi được lưu.
- [ ] Canary/shadow so sánh cùng input.
- [ ] Acceptance criteria định lượng.
- [ ] Có rollback và compatibility window.
- [ ] Có kế hoạch retire mapping cũ.
- [ ] SLO, cost và data quality được theo dõi.

Tương thích giao thức chỉ chứng minh hai thành phần có thể trao đổi và giải mã telemetry theo contract được hỗ trợ. Bảo toàn ngữ nghĩa đòi hỏi Resource, trace topology, metric aggregation/temporality, log context, semantic attributes và cách backend query vẫn giữ đúng ý nghĩa. Khi thay SDK, Collector, exporter hoặc backend, hãy kiểm chứng theo từng tầng bằng fixture giống nhau, so sánh dữ liệu đã chuẩn hóa và ghi rõ mọi mapping/drop. Chỉ khi protocol và semantic contract đều đạt tiêu chí mới có thể coi migration telemetry là tương thích.