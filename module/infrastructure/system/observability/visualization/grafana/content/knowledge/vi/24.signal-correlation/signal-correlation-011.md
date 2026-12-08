# Đối chiếu khả năng hỗ trợ correlation theo nguồn và phiên bản

> **Chương:** Liên kết tín hiệu  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning. Bài học đối chiếu capability của Grafana core, datasource plugins, backend, instrumentation và OpenTelemetry pipeline.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt vai trò của Grafana core, datasource plugin, backend lưu trữ, instrumentation SDK/agent và OpenTelemetry Collector.
2. Giải thích vì sao một tính năng có trong giao diện Grafana vẫn có thể không hoạt động nếu backend chưa lưu dữ liệu hoặc ứng dụng không phát context cần thiết.
3. Đọc ma trận capability theo các mức: hỗ trợ trực tiếp, cần cấu hình, phụ thuộc phiên bản/plugin và không có liên kết trực tiếp.
4. Đối chiếu các đường metrics → traces, metrics → logs, logs → traces, traces → logs, traces → metrics và traces → profiles.
5. Xác định điều kiện cần cho exemplars, Loki derived fields, Tempo trace-to-logs, correlations, data links, service graphs và profile integrations.
6. Thu thập phiên bản thực tế của Grafana, plugins, Prometheus, Loki, Tempo, Pyroscope và OpenTelemetry components.
7. Xây dựng ma trận tương thích có ghi phiên bản, cấu hình, schema, quyền và kết quả kiểm thử thay vì dựa vào tên tính năng.
8. Nhận diện giới hạn do sampling, retention, clock skew, tenant isolation, label mismatch và datasource permissions.
9. Thiết kế fallback khi một đường correlation không được hỗ trợ trong stack hiện tại.
10. Hoàn thành bài lab kiểm thử capability end-to-end và ghi bằng chứng PASS/FAIL/BLOCKED/NOT APPLICABLE.

**Câu hỏi trung tâm:** “Với đúng các phiên bản đang chạy, thành phần nào tạo, lưu, truy vấn và hiển thị từng mối liên kết giữa metrics, logs, traces và profiles?”

## 2. Correlation là khả năng của cả chuỗi, không phải một nút bấm

Một hành trình correlation cần nhiều thành phần phối hợp:

~~~mermaid
flowchart LR
    A["Application / SDK"] --> B["Context propagation"]
    A --> C["Metrics + exemplars"]
    A --> D["Structured logs"]
    A --> E["Traces / spans"]
    A --> F["Profiles"]
    B --> E
    C --> G["Prometheus / metrics backend"]
    D --> H["Loki / log backend"]
    E --> I["Tempo / trace backend"]
    F --> J["Pyroscope / profile backend"]
    G --> K["Grafana core + datasource plugins"]
    H --> K
    I --> K
    J --> K
    K --> L["Data links / correlations / Explore"]
~~~

Grafana có thể cung cấp giao diện và cơ chế điều hướng, nhưng không thể tự tạo trace ID trong log, tự truyền context qua message queue hoặc phục hồi exemplar mà Prometheus chưa lưu.

### 2.1. Năm lớp cần phân biệt

| Lớp | Trách nhiệm | Ví dụ thành phần | Câu hỏi kiểm tra |
|---|---|---|---|
| Ứng dụng/instrumentation | Tạo metrics, logs, spans, profiles; inject/extract context | OpenTelemetry SDK, agent, profiler | Có trace ID và service attributes không? |
| Pipeline/collector | Nhận, xử lý, chuẩn hóa, lọc và export telemetry | OpenTelemetry Collector, Alloy hoặc pipeline tương thích | Attributes có bị drop/rename không? |
| Backend | Lưu và truy vấn từng loại tín hiệu | Prometheus, Loki, Tempo, Pyroscope | Backend có nhận và giữ trường cần liên kết không? |
| Datasource plugin | Chuyển query và kết quả giữa Grafana với backend | Prometheus, Loki, Tempo, Pyroscope plugins | Plugin có hỗ trợ tính năng và version hiện tại không? |
| Grafana core/UI | Hiển thị panels, Explore, links, correlations và context | Grafana dashboard/Explore | UI có hiển thị đúng và giữ ngữ cảnh không? |

Một đường correlation chỉ hoạt động khi các lớp liên quan đều tương thích. Nếu một lớp thiếu, hãy xác định đúng lớp gây thiếu thay vì nâng cấp tất cả thành phần theo cảm tính.

## 3. Các mức hỗ trợ trong ma trận capability

Bài học dùng bốn trạng thái:

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| Native / có sẵn | Thành phần có cơ chế hỗ trợ cơ bản trong phạm vi chức năng của nó | Prometheus query metrics; Loki query logs |
| Configuration required | Có chức năng nhưng cần khai báo datasource, field mapping, feature flag hoặc quyền | Loki derived field trỏ tới Tempo |
| Version/plugin dependent | Có thể có hoặc khác hành vi theo Grafana core, plugin, backend hoặc edition | Correlations UI, trace-to-logs options |
| No direct correlation | Thành phần không tự tạo liên kết này; cần một lớp trung gian hoặc dữ liệu bổ sung | Metrics không tự xác định log của một request nếu không có trace ID/time/service context |

**Không dùng trạng thái “được hỗ trợ” để khẳng định đã bật hoặc đã kiểm thử.** Capability có trong phiên bản không có nghĩa cấu hình triển khai đã bật, dữ liệu đã được instrument hoặc tài khoản có quyền.

### 3.1. Bốn câu hỏi cho mọi capability

1. Có chức năng không? Phiên bản core/plugin/backend có triển khai cơ chế đó?
2. Có dữ liệu không? Instrumentation và pipeline có phát/lưu trường cần thiết?
3. Có cấu hình không? Datasource, mappings, feature flags, links và tenant đã đúng?
4. Có quyền và kiểm thử không? Vai trò người dùng thực tế mở được dữ liệu đích và kết quả có khớp?

Nếu một câu trả lời là “không”, đường correlation chưa sẵn sàng cho vận hành.

## 4. Bản đồ vai trò theo nguồn

| Thành phần | Loại dữ liệu chính | Khả năng correlation thường gặp | Không tự đảm nhiệm |
|---|---|---|---|
| Grafana core | Giao diện, dashboard, Explore, links | Data links, correlations, context navigation, exemplar visualization tùy version | Không tự instrument ứng dụng hay lưu toàn bộ telemetry |
| Prometheus | Metrics time series | Lưu/query exemplars nếu cấu hình và phiên bản hỗ trợ; labels phục vụ filter/group | Không phải log hoặc trace store |
| Loki | Logs | Query stream/log fields; derived fields và link sang trace nếu datasource/Grafana hỗ trợ | Không tự tạo trace context trong ứng dụng |
| Tempo | Distributed traces | Trace search; trace-to-logs; service graph/metrics integration tùy cấu hình | Không tự tạo logs hoặc profile samples |
| Pyroscope | Continuous profiles | Query profile theo service/labels/time; liên kết profile/trace khi tích hợp hỗ trợ | Không thay thế trace request path |
| OpenTelemetry SDK/agent | Instrumentation và context | Tạo spans, context propagation, metrics/log correlation fields theo cấu hình | Không phải backend lưu trữ |
| OpenTelemetry Collector | Pipeline telemetry | Transform/normalize attributes, route/export signals | Không tự bảo đảm backend giữ mọi field |

Các khả năng cụ thể thay đổi theo version và plugin. Hãy xem phần kiểm tra phiên bản và ma trận theo từng hành trình trước khi kết luận stack hỗ trợ.

## 5. Ma trận capability theo đường liên kết

Bảng dưới là ma trận định hướng để kiểm tra. “Có điều kiện” nghĩa là cần xác nhận version, cấu hình và dữ liệu thực.

| Hành trình | Nguồn → đích | Thành phần quyết định chính | Mức hỗ trợ khái quát | Điều kiện then chốt |
|---|---|---|---|---|
| Metrics → traces bằng exemplar | Prometheus → Tempo | Instrumentation, Prometheus, Grafana Prometheus/Tempo plugins | Có điều kiện | Exemplar trace ID được phát, lưu, trả và mở được trong Tempo |
| Metrics → logs theo service/time | Prometheus → Loki | Grafana data links/correlations, hai datasource | Cấu hình required | Service/environment/region mapping và time range |
| Logs → traces bằng trace ID | Loki → Tempo | Structured logs, Loki derived fields, Grafana, Tempo datasource | Cấu hình/version dependent | Log có trace ID parse được; đích Tempo đúng |
| Traces → logs theo span | Tempo → Loki | Tempo datasource trace-to-logs config, Loki datasource | Cấu hình/version dependent | Span/resource attributes ánh xạ đúng log labels/fields |
| Traces → metrics | Tempo → Prometheus | Tempo datasource, Prometheus datasource, metric attributes | Cấu hình/version dependent | Metric query/filter mapping và dimensions tương ứng |
| Traces → service graph | Tempo → metrics backend/Grafana | Tempo metrics generator hoặc pipeline tương thích | Cấu hình required | Span metrics/service graph processor và backend metrics |
| Traces → profiles | Tempo → Pyroscope | Grafana integrations, profile labels/context, instrumentation | Version/plugin dependent | Profile có service/time/context tương thích |
| Profiles → traces | Pyroscope → Tempo | Profile UI/integration và trace context nếu có | Version/plugin dependent | Profile có liên kết trace/span hoặc đường điều tra thay thế |
| Logs → metrics | Loki → metrics backend | Log-derived metrics hoặc query/recording rules | Cần thiết kế riêng | Định nghĩa metric, labels và semantics được kiểm soát |

Ma trận này không phải tuyên bố rằng mọi bản cài đặt đều hỗ trợ giống nhau. Nó giúp xác định thành phần phải kiểm tra và bằng chứng cần thu thập.

## 6. Grafana core và datasource plugins

### 6.1. Grafana core cung cấp lớp trải nghiệm

Grafana core thường chịu trách nhiệm:

- Dashboard và panel layout;
- Explore;
- data links và dashboard links;
- variables và time range;
- correlations khi capability tương ứng có trong version;
- hiển thị exemplar markers khi datasource/plugin cung cấp;
- chuyển ngữ cảnh giữa datasource hoặc dashboard.

Grafana core không thay thế API/query engine của backend. Một link có thể mở đúng trang Explore nhưng query đích vẫn lỗi vì plugin, tenant, datasource hoặc quyền.

### 6.2. Datasource plugin có vòng đời riêng

Một Grafana instance có thể dùng plugin Prometheus, Loki, Tempo và Pyroscope với các phiên bản khác nhau. Plugin có thể được:

- đóng gói cùng Grafana;
- cập nhật độc lập;
- cung cấp qua plugin catalog;
- tùy biến bởi nhà cung cấp;
- giới hạn bởi edition hoặc môi trường triển khai.

Không suy ra plugin version từ Grafana version. Hãy kiểm tra trang plugin trong Grafana Administration/Plugins hoặc metadata triển khai.

### 6.3. Tính năng cùng tên có thể có khác biệt

Ví dụ, giao diện trace-to-logs có thể thay đổi cách chọn service attribute, tags, filter fields hoặc time shift. Derived fields có thể đặt trong datasource config với các tùy chọn khác nhau. Correlations có thể có UI quản lý riêng hoặc phụ thuộc plugin.

Khi tài liệu hướng dẫn một nút bấm, phải ghi rõ phiên bản đã kiểm thử. Nếu không có version cụ thể, mô tả mục tiêu cấu hình và cách xác minh, không khẳng định đường dẫn menu bất biến.

## 7. Prometheus: metrics và exemplars

### 7.1. Metrics labels là cơ sở filter/group

Prometheus labels thường dùng cho:

- service;
- environment;
- region;
- cluster;
- namespace;
- version;
- route template.

Labels phải có cardinality kiểm soát. Không thêm trace ID/request ID thành label thông thường cho mỗi request.

### 7.2. Exemplars là cầu nối tùy điều kiện

Exemplar gắn metadata, thường gồm trace ID, với một metric observation. Để metrics → trace hoạt động, cần:

1. Instrumentation có tạo exemplar.
2. Exporter/client và Prometheus/backend hỗ trợ nhận exemplar.
3. Exemplar storage/feature configuration đã bật theo yêu cầu version.
4. Datasource plugin Grafana truy vấn được exemplar.
5. Panel hiển thị marker.
6. Tempo datasource được cấu hình làm đích.
7. Trace tồn tại, còn retention và người dùng có quyền xem.

Không giả định một histogram metric tự động có exemplars. Một panel không có marker có thể do instrumentation, backend storage, plugin, time range hoặc dữ liệu sampling.

### 7.3. Query metric không phải query trace

PromQL có thể tổng hợp p95, error rate và RPS. Prometheus không tự trả toàn bộ spans. Exemplar chỉ là metadata liên kết tới trace mẫu; người dùng vẫn cần trace backend như Tempo hoặc nguồn tương thích.

### 7.4. Kiểm tra capability

- Xác nhận Prometheus build/version.
- Kiểm tra cách cấu hình exemplar storage của đúng phiên bản.
- Xác minh metric sample có exemplar trong backend/API hoặc Grafana Explore.
- Kiểm tra datasource plugin và panel hỗ trợ hiển thị marker.
- Bấm marker với Viewer và xác minh Tempo trace ID.

## 8. Loki: logs, parsed fields và derived fields

### 8.1. Logs có thể mang trace context

Structured logs nên có các field như:

~~~json
{
  "timestamp": "2026-12-08T10:15:30.120Z",
  "level": "error",
  "service_name": "checkout",
  "environment": "prod",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "payment dependency timeout"
}
~~~

Ví dụ không phải schema bắt buộc. Cần kiểm tra field thực tế, chữ hoa/thường và parser.

### 8.2. Derived fields tạo đường đi tới trace

Loki datasource trong Grafana có thể cấu hình derived field để trích trace ID từ log line hoặc parsed field rồi tạo link tới Tempo. Điều kiện:

- Loki datasource/plugin version hỗ trợ tính năng cần dùng;
- log field/regex bắt đúng trace ID;
- Tempo datasource đã khai báo;
- mapping tới trace ID/query/URL phù hợp;
- quyền truy cập datasource đích;
- trace còn tồn tại trong retention.

Derived field không tự tạo trace. Nếu log không chứa trace ID hoặc context không được truyền, không có giá trị chính xác để liên kết.

### 8.3. Trace ID nên là field, không phải stream label

Trace ID thay đổi theo từng request. Dùng nó làm Loki stream label sẽ tạo cardinality rất cao. Thường giữ trong log body/parsed field hoặc structured metadata theo khả năng pipeline/version, sau đó dùng derived field.

### 8.4. Kiểm tra query

~~~logql
{service_name="checkout", environment="prod"}
| json
| level="error"
~~~

Nếu environment là structured metadata hoặc JSON field chứ không phải stream label, selector ban đầu phải đổi. Query phải phản ánh đúng nơi field được lưu.

## 9. Tempo: traces, trace-to-logs và service graph

### 9.1. Trace storage và search

Tempo lưu distributed traces và hỗ trợ truy vấn/search theo khả năng backend, version và cấu hình. Trace query cần các thuộc tính đã được instrument và export; Grafana không thể tìm một span nếu nó chưa được gửi hoặc đã hết retention.

### 9.2. Trace-to-logs

Tempo datasource có thể cấu hình trace-to-logs để mở Loki với các thuộc tính từ span/resource:

- service name;
- namespace;
- pod/instance;
- environment;
- trace ID nếu logs chứa field tương ứng;
- time shift/time range phù hợp.

Các field mapping và cách mở logs phụ thuộc datasource plugin/version. Hãy thử một trace đã biết và so query Loki được tạo ra.

### 9.3. Service graph không tự xuất hiện chỉ vì có Tempo

Service graph thường cần span data đủ thuộc tính và một pipeline tạo metrics/service graph, chẳng hạn processor hoặc metrics generator được hỗ trợ bởi stack. Metrics được xuất sang backend tương thích, sau đó Grafana mới có thể hiển thị visualization tương ứng.

Kiểm tra:

1. Spans có service/resource attributes.
2. Quan hệ client/server hoặc dependency spans có thể nhận diện.
3. Tempo metrics generator hoặc processor cần thiết được bật.
4. Metrics được gửi tới Prometheus/compatible backend.
5. Dashboard/plugin có panel và query đúng.
6. Labels/service mapping nhất quán.

Không dùng một service graph trống làm bằng chứng không có dependency; có thể pipeline metrics generator chưa bật hoặc spans thiếu attributes.

### 9.4. Trace-to-metrics

Một số tích hợp cho phép từ trace mở metrics theo service hoặc span attributes. Cần có mapping giữa span/resource attributes và Prometheus labels, query templates hợp lệ và datasource UID. Nếu service trong trace là checkout còn metric label là app, phải khai báo mapping rõ.

## 10. Pyroscope và continuous profiling

### 10.1. Profiles có schema riêng

Profile data thường được gắn với labels như service, environment, region, version, runtime và profile type. Các labels này giúp chọn workload/time window, nhưng không nhất thiết chứa trace ID.

### 10.2. Profile correlation phụ thuộc tích hợp

Liên kết từ trace/span tới profile có thể cần:

- Grafana core/plugin có hỗ trợ profile view hoặc correlation tương ứng;
- Pyroscope datasource/plugin tương thích;
- profile labels trùng với service/environment/version;
- profile window bao phủ thời điểm span;
- instrumentation/profiler cung cấp span/trace context nếu yêu cầu liên kết ở cấp request;
- quyền truy cập profile datasource.

Nếu profile chỉ tổng hợp theo service/time, đó là liên kết theo phạm vi, không phải profile chính xác của request.

### 10.3. Profile type ảnh hưởng cách diễn giải

CPU, allocation, in-use heap, goroutine, mutex và block profiles trả lời các câu hỏi khác nhau. Không mở CPU profile rồi kết luận không có vấn đề memory hoặc lock contention.

### 10.4. Kiểm tra khả năng hỗ trợ

- Xác định Pyroscope backend và plugin version.
- Xác nhận loại profile được thu.
- Kiểm tra labels/service identity.
- Mở profile trong cùng time range với trace.
- Nếu có span-level profile integration, thử một span đã biết.
- Ghi rõ kết quả là profile service-level hay request/span-level.

## 11. OpenTelemetry: instrumentation và pipeline

OpenTelemetry không phải một backend Grafana cụ thể. Nó cung cấp API, SDK, instrumentation, propagators và Collector để phát/định tuyến telemetry.

### 11.1. SDK và propagator

Ứng dụng có thể:

- tạo spans;
- inject/extract trace context;
- phát metrics;
- thêm trace ID/span ID vào logs nếu logging integration hỗ trợ;
- gắn resource attributes như service.name, service.version và deployment.environment.

Phải kiểm tra ngôn ngữ/runtime, SDK version, auto-instrumentation agent và exporter.

### 11.2. Collector processors

Collector có thể nhận, transform, enrich, filter, batch và export telemetry. Một processor hoặc transform rule có thể:

- đổi tên attribute;
- thêm environment;
- loại bỏ field nhạy cảm;
- chuẩn hóa service attributes;
- route signals tới nhiều backends.

Nếu metrics dùng một tên label còn traces dùng một tên resource attribute khác, kiểm tra pipeline trước khi viết thêm nhiều data links để bù.

### 11.3. Context propagation qua HTTP và messaging

W3C Trace Context thường dùng traceparent/tracestate cho HTTP. Message queues cần inject/extract context qua message headers/metadata hoặc cơ chế tương đương. Kiểm tra từng ranh giới, đặc biệt async consumers và scheduled jobs.

### 11.4. Version compatibility ở tầng instrumentation

SDK, auto-instrumentation agent, Collector và backend có thể phát triển độc lập. Cần kiểm tra:

- semantic conventions version;
- propagator configuration;
- exporter protocol (OTLP/gRPC hoặc HTTP);
- attribute mapping;
- receiver/processor/exporter support;
- backend ingestion support.

Một backend chấp nhận OTLP không có nghĩa nó giữ mọi attribute hoặc hỗ trợ mọi signal/profile type.

## 12. Ma trận theo từng hành trình và điểm hỏng thường gặp

| Hành trình | Dữ liệu bắt buộc | Cấu hình chính | Điểm hỏng thường gặp |
|---|---|---|---|
| Metrics → trace exemplar | Metric sample + exemplar trace ID | Exemplar storage, datasource, marker, Tempo link | Không phát/lưu exemplar; trace hết retention |
| Metrics → logs | Service/time/region | Data link hoặc correlation mapping | Service label không khớp; time range quá rộng |
| Logs → trace | Trace ID trong log | Loki parser/derived field, Tempo datasource | Regex sai; field không được parse |
| Trace → logs | Span/resource attributes và log fields | Tempo trace-to-logs mapping | Attribute name khác; Viewer thiếu quyền Loki |
| Trace → metrics | Span attributes và metric labels | Trace-to-metrics mapping/query | Không có labels tương ứng; datasource UID sai |
| Trace → profile | Service/time hoặc span context | Pyroscope integration/plugin | Chỉ có profile aggregate; không có span correlation |
| Service graph | Dependency spans và generated metrics | Tempo metrics generator/processor + metrics backend | Thiếu client/server spans hoặc generator |
| Logs → metrics | Log events có schema ổn định | Log-derived metrics/recording rules | Đếm log thay cho request; label cardinality |

## 13. Thu thập phiên bản của toàn bộ stack

### 13.1. Lập inventory trước khi so capability

Không chỉ ghi “Grafana 11” hoặc “Prometheus 2.x”. Ghi đủ:

| Thành phần | Phiên bản cần ghi | Nguồn kiểm tra gợi ý |
|---|---|---|
| Grafana server | Full version/build/edition | About/Server information hoặc health/build API |
| Prometheus datasource plugin | Plugin ID và version | Grafana Plugins/Administration |
| Loki datasource plugin | Plugin ID và version | Grafana Plugins/Administration |
| Tempo datasource plugin | Plugin ID và version | Grafana Plugins/Administration |
| Pyroscope datasource plugin | Plugin ID và version | Grafana Plugins/Administration |
| Prometheus backend | Version/build | Status/build info endpoint hoặc deployment image |
| Loki backend | Version/build | Build info endpoint hoặc deployment image |
| Tempo backend | Version/build | Build info endpoint hoặc deployment image |
| Pyroscope backend | Version/build | Deployment image/release metadata |
| OTel SDK/agent | Library/agent version | Dependency lockfile, runtime startup metadata |
| OTel Collector | Distribution/version | Binary version hoặc deployment image |
| Instrumentation | Language/runtime/agent | Build manifest và deployment metadata |

Đường dẫn UI/API có thể thay đổi theo edition, plugin và version. Ưu tiên thông tin build đang chạy thực tế, không dựa vào tag latest hoặc tài liệu của một môi trường khác.

### 13.2. Phân biệt server version và plugin version

Một Grafana server có thể chạy plugin đã cập nhật độc lập. Nếu issue nằm ở plugin Tempo, nâng Grafana core không nhất thiết giải quyết. Ngược lại, plugin mới có thể yêu cầu Grafana core/API mới hơn.

Ghi riêng cả hai version và kiểm tra compatibility requirement của plugin.

### 13.3. Pin image tags và dependency

Trong triển khai bằng containers/Helm, ghi image tag hoặc digest cho backend và Collector. Trong ứng dụng, ghi SDK/agent dependency version. Tránh dùng tag latest làm căn cứ tái hiện sự cố vì tag có thể trỏ sang build khác sau này.

### 13.4. Mẫu inventory để điền

~~~yaml
environment: lab
grafana:
  server_version: "<actual version>"
  edition: "<actual edition>"
  plugins:
    prometheus: "<plugin version>"
    loki: "<plugin version>"
    tempo: "<plugin version>"
    pyroscope: "<plugin version>"
backends:
  prometheus: "<actual version>"
  loki: "<actual version>"
  tempo: "<actual version>"
  pyroscope: "<actual version>"
instrumentation:
  otel_sdk: "<language and version>"
  otel_collector: "<distribution and version>"
  propagator: "<configured format>"
tested_at: "<date/time>"
~~~

Đây là mẫu ghi chép, không phải file cấu hình provisioning dùng để triển khai trực tiếp. Không đưa secrets, tokens hoặc tenant credentials vào inventory.

## 14. Cách đọc compatibility matrix theo version

Một ma trận có ích cần trả lời ít nhất sáu trường:

| Trường | Ví dụ nội dung |
|---|---|
| Capability | Loki log-to-trace derived field |
| Grafana core | Version/build đã thử |
| Datasource plugin | Loki plugin version và Tempo plugin version |
| Backend | Loki/Tempo version |
| Prerequisites | Trace ID trong log; Tempo datasource UID; permissions |
| Result/evidence | PASS, FAIL, BLOCKED, link test ID hoặc ảnh đã redact |

### 14.1. Không gán một minimum version nếu chưa kiểm chứng

Tài liệu sản phẩm có thể thay đổi tính năng theo minor/patch release, plugin build, feature flag hoặc edition. Khi không có phiên bản stack cụ thể, hãy ghi version-dependent và nêu cách kiểm tra. Không tự suy ra một minimum version từ bài blog cũ hoặc tên menu.

### 14.2. Kiểm tra compatibility theo cặp

Không chỉ kiểm tra Grafana core với Prometheus. Một số đường cần cả cặp plugin nguồn/đích:

- Prometheus datasource + Tempo datasource cho exemplars;
- Loki datasource + Tempo datasource cho derived fields;
- Tempo datasource + Loki datasource cho trace-to-logs;
- Tempo datasource + Pyroscope datasource cho trace/profile;
- Tempo metrics generator + Prometheus backend + Grafana panel cho service graph.

### 14.3. Kiểm tra cấu hình và dữ liệu sau upgrade

Sau khi nâng cấp một thành phần:

1. Ghi version cũ/mới.
2. Đọc release notes/migration notes của đúng component.
3. Kiểm tra plugin compatibility.
4. Kiểm tra config fields có đổi tên/default không.
5. Kiểm tra schema/attribute mapping.
6. Chạy smoke tests cho từng hành trình.
7. Kiểm tra Viewer permissions.
8. Lưu kết quả và rollback path theo quy trình.

Không coi việc trang Grafana mở thành công là bằng chứng mọi correlation đã hoạt động.

## 15. Fallback khi một capability chưa có

Nếu một đường correlation chưa được hỗ trợ hoặc chưa thể bật, vẫn có thể cung cấp đường điều tra thay thế với độ chính xác được ghi rõ.

| Capability thiếu | Fallback | Độ chính xác/giới hạn |
|---|---|---|
| Không có exemplar | Data link từ metrics tới Loki/Tempo theo service/time | Theo phạm vi, không định danh request cụ thể |
| Logs không có trace ID | Search logs theo service, instance, timestamp, request correlation ID nếu có | Có thể lẫn nhiều requests |
| Không có trace-to-logs integration | Mở Explore Loki với query và time range được điền sẵn | Người dùng phải xác nhận filter |
| Không có trace-to-profile | Mở Pyroscope theo service/time/profile type | Profile aggregate, không phải span chính xác |
| Không có service graph | Query span metrics hoặc dựng dashboard dependency từ dữ liệu đã chuẩn hóa | Cần pipeline/aggregation riêng |
| Viewer không có quyền đích | Hiển thị trạng thái/đường dẫn hỗ trợ được phép | Không mở rộng quyền chỉ để link chạy |
| Backend hết retention | Dùng metrics dài hạn và incident records còn lưu | Không thể phục hồi trace đã xóa |

### 15.1. Gắn nhãn mức độ tương quan

Trong dashboard hoặc runbook, có thể ghi:

- Request-level: có trace ID/exemplar và đích mở đúng trace.
- Service/time-level: filter theo service và khoảng thời gian.
- Resource-level: liên kết theo pod, instance, cluster hoặc region.
- Statistical profile-level: profile tổng hợp trong một cửa sổ.
- Unavailable: không có dữ liệu hoặc quyền cần thiết.

Cách phân loại này giúp người trực hiểu độ chắc chắn của liên kết.

## 16. Kiểm thử capability end-to-end

### 16.1. Chuẩn bị một fixture đã biết

Tạo hoặc chọn một request lab đi qua hai services. Ghi:

- service name;
- environment;
- timestamp UTC;
- trace ID;
- span ID;
- log record;
- metric observation/exemplar nếu có;
- profile time window nếu có.

Không dùng dữ liệu khách hàng hoặc token production.

### 16.2. Kiểm tra từng tầng độc lập

1. Ứng dụng: trace được tạo và context được truyền?
2. Collector: attributes có được giữ/chuẩn hóa?
3. Backend: metrics/logs/traces/profile có được ingest?
4. Datasource: query trực tiếp trả đúng dữ liệu?
5. Grafana: link/correlation có chuyển đúng ngữ cảnh?
6. Viewer: vai trò mục tiêu có truy cập được?

Tách kiểm tra từng tầng giúp xác định lỗi nhanh hơn việc chỉ bấm link cuối.

### 16.3. Ma trận test tối thiểu

| ID | Hành trình | Thao tác | PASS khi |
|---|---|---|---|
| C-01 | Metrics → Explore | Query metric theo service/time | Kết quả đúng scope |
| C-02 | Metrics → exemplar → trace | Chọn exemplar marker | Mở đúng trace ID |
| C-03 | Metrics → logs | Mở data link | Loki đúng service/time |
| C-04 | Logs → trace | Chọn derived field | Tempo đúng trace |
| C-05 | Trace → logs | Mở trace-to-logs | Loki filter đúng attributes |
| C-06 | Trace → metrics | Mở query liên quan | Metric scope tương ứng span |
| C-07 | Trace → profile | Mở profile link nếu có | Service/time/profile type đúng |
| C-08 | Service graph | Xem dependency graph | Có dữ liệu từ pipeline đã bật |
| C-09 | Viewer access | Lặp lại C-02 đến C-07 bằng Viewer | Đúng quyền, không cần Admin |
| C-10 | No data/retention | Thử ID không tồn tại hoặc cũ | Hiện trạng thái rõ, không giả Healthy |

### 16.4. Ghi bằng chứng có thể tái hiện

Mỗi test ghi:

- Grafana server version;
- plugin versions;
- backend versions;
- dashboard UID/revision;
- datasource UIDs (không ghi secrets);
- tenant/role;
- query/time range;
- test trace ID đã được phép lưu;
- kết quả và timestamp.

Redact thông tin nhạy cảm trước khi lưu screenshot hoặc issue.

## 17. Troubleshooting theo lớp

| Triệu chứng | Lớp cần kiểm tra đầu tiên | Bằng chứng cần tìm |
|---|---|---|
| Không có exemplar marker | Instrumentation/backend metrics | Exemplar được phát và lưu? |
| Marker có nhưng trace không mở | Datasource plugin/Tempo | ID, UID, tenant, retention, permissions |
| Log không có trace ID | Application/Collector | Context injection và structured logging |
| Derived field không tạo link | Loki plugin/config | Regex/parsed field và target datasource |
| Trace-to-logs sai service | Tempo plugin/mapping | Resource attributes và log labels |
| Trace bị tách | Instrumentation/propagator | Headers/message metadata ở từng hop |
| Profile không mở từ trace | Pyroscope integration | Profile labels, time window, span context |
| Service graph trống | Tempo metrics generator | Processor, exporter, metrics backend |
| Link chỉ chạy với Admin | RBAC/datasource | Viewer datasource and folder permissions |
| Lab chạy, prod lỗi | Provisioning/environment | UID, tenant, base path, labels, version |
| Sau upgrade link hỏng | Version/config migration | Release notes, plugin compatibility, config diff |
| Query đích quá rộng | Data link/context | Filter values, All selection, time range |

### 17.1. Chẩn đoán có thứ tự

Khi một hành trình thất bại:

1. Xác minh dữ liệu nguồn có tồn tại.
2. Xác minh field/attribute cần liên kết có giá trị.
3. Chạy query đích thủ công trong Explore.
4. Kiểm tra datasource plugin và backend version.
5. Kiểm tra cấu hình link/correlation.
6. Kiểm tra time range, timezone, tenant và retention.
7. Lặp lại bằng Viewer.
8. Kiểm tra provisioning có ghi đè UI config hay không.

Không nâng cấp đồng loạt trước khi biết thành phần nào thiếu capability hoặc có regression.

## 18. Case study: nâng cấp Grafana nhưng log-to-trace ngừng hoạt động

### 18.1. Hiện tượng

Sau một lần nâng cấp Grafana và Loki datasource plugin, người trực vẫn xem được logs trong Explore nhưng field Trace ID không còn hiển thị link sang Tempo.

### 18.2. Những giả thuyết cần phân biệt

- Plugin mới thay đổi cách parse/hiển thị derived fields.
- Datasource UID Tempo thay đổi khi provisioning.
- Log pipeline đổi field từ traceID sang trace_id.
- Regex không còn khớp log format mới.
- Viewer thiếu quyền Tempo.
- Tempo retention đã hết với trace test cũ.
- URL/base path hoặc tenant context sai.

### 18.3. Cách điều tra

1. Ghi Grafana server version trước/sau.
2. Ghi Loki và Tempo datasource plugin versions.
3. Mở log line và xác minh field trace ID có thực.
4. Test regex/field extraction với log mới.
5. Chạy truy vấn Tempo trực tiếp bằng trace ID.
6. Kiểm tra datasource UID và mapping đích.
7. Thử Admin và Viewer để phân biệt permission.
8. Kiểm tra provisioning source và release notes.

### 18.4. Kết luận và rollback

Nếu query Tempo trực tiếp vẫn tìm thấy trace, lỗi nhiều khả năng nằm ở extraction/link/plugin/config. Có thể khôi phục plugin/config version đã kiểm thử theo quy trình change management, rồi sửa mapping trong môi trường lab trước khi rollout lại.

Không kết luận backend mất trace chỉ từ việc link biến mất.

## 19. Lab: lập compatibility matrix cho một Grafana stack

### 19.1. Điều kiện

Có quyền đọc thông tin version và cấu hình datasource trong môi trường lab. Nếu không có một backend (ví dụ Pyroscope), ghi NOT APPLICABLE thay vì tự cài thêm thành phần.

### 19.2. Bước A — Thu thập inventory

Điền mẫu ở mục 13 cho Grafana, plugins, backends và instrumentation. Chụp/ghi bằng chứng version từ đúng môi trường.

### 19.3. Bước B — Đối chiếu capability

Dùng bảng sau và điền trạng thái:

| Capability | Grafana core/plugin | Backend | Instrumentation | Trạng thái |
|---|---|---|---|---|
| Prometheus exemplar display | Version đã ghi | Prometheus version/config | Exemplar emitted? | PASS/FAIL/BLOCKED |
| Loki derived field → Tempo | Loki/Tempo plugins | Loki/Tempo versions | Trace ID in logs? | PASS/FAIL/BLOCKED |
| Tempo trace-to-logs | Tempo plugin/config | Loki/Tempo versions | Service attributes? | PASS/FAIL/BLOCKED |
| Trace-to-metrics | Tempo plugin/config | Prometheus version | Matching labels? | PASS/FAIL/BLOCKED |
| Trace/profile correlation | Profile plugin/config | Pyroscope version | Profile context/labels? | PASS/FAIL/BLOCKED |
| Service graph | Dashboard/plugin | Tempo generator + metrics backend | Dependency spans? | PASS/FAIL/BLOCKED |

### 19.4. Bước C — Chọn một trace test

Tạo request lab qua gateway → checkout → payment. Xác minh:

- một trace có các spans dự kiến;
- trace ID có trong log checkout/payment nếu logging context được cấu hình;
- service/resource attributes khớp;
- metric có exemplar nếu stack hỗ trợ.

### 19.5. Bước D — Chạy test từng hành trình

Thực hiện C-01 đến C-10 ở mục 16. Không đánh dấu PASS nếu chỉ mở được trang mà không xác minh ID/scope.

### 19.6. Bước E — Thử một tình huống thiếu capability

Ví dụ tắt hoặc không cấu hình exemplar trong lab, rồi kiểm tra fallback metrics → logs theo service/time. Ghi rõ độ chính xác giảm từ request-level sang service/time-level.

Không tắt telemetry production để tạo tình huống thử.

### 19.7. Bước F — Viết kết luận

Kết luận phải nêu:

- các capability đã PASS;
- capability FAIL/BLOCKED/NOT APPLICABLE;
- version/plugin/backend combination;
- cấu hình cần thay đổi;
- fallback hiện tại;
- rủi ro khi nâng cấp;
- test cần lặp lại sau thay đổi.

## 20. Checklist trước khi công bố ma trận correlation

- [ ] Đã ghi full version/build của Grafana server.
- [ ] Đã ghi riêng version từng datasource plugin.
- [ ] Đã ghi version/build của Prometheus, Loki, Tempo và Pyroscope nếu có.
- [ ] Đã ghi version OpenTelemetry SDK/agent/Collector và propagator.
- [ ] Đã phân biệt capability của UI, plugin, backend và instrumentation.
- [ ] Đã xác minh exemplars được phát, lưu, truy vấn và mở tới trace.
- [ ] Đã xác minh Loki trace ID field và derived field mapping.
- [ ] Đã xác minh Tempo trace-to-logs và attributes tương ứng.
- [ ] Đã xác minh trace-to-metrics mapping và datasource UID.
- [ ] Đã xác minh service graph có pipeline metrics generator/processor.
- [ ] Đã xác minh profile type, labels, time range và trace/profile integration.
- [ ] Đã thử context propagation qua HTTP/gRPC và message queue cần thiết.
- [ ] Đã kiểm tra schema service/environment/region/version giữa các nguồn.
- [ ] Đã kiểm tra time range, timezone, clock skew và ingestion delay.
- [ ] Đã ghi giới hạn sampling và retention.
- [ ] Đã kiểm thử bằng Viewer và đúng tenant.
- [ ] Không có secrets hoặc dữ liệu nhạy cảm trong URLs/screenshots.
- [ ] Có fallback khi một capability chưa được hỗ trợ.
- [ ] Mỗi PASS có bằng chứng và thời điểm kiểm thử.
- [ ] Có test regression sau upgrade.
- [ ] Không suy ra minimum version khi chưa kiểm chứng release/plugin requirement.
- [ ] Provisioning và datasource mappings được quản lý/review.
- [ ] Không nhầm correlation thành quan hệ nhân quả.

## 21. Ghi nhớ

**Khả năng correlation là giao điểm của Grafana core, datasource plugin, backend, instrumentation, cấu hình, dữ liệu và quyền.** Grafana có thể cung cấp links và trải nghiệm Explore; Prometheus có thể lưu exemplars; Loki có thể cung cấp parsed fields và derived fields; Tempo có thể nối traces với logs/metrics; Pyroscope cung cấp profiles; OpenTelemetry giúp tạo và truyền context. Không thành phần nào tự bảo đảm toàn bộ hành trình.

Hãy ghi version từng lớp, đối chiếu từng đường liên kết, xác minh field/schema/time range và kiểm thử bằng một request lab có trace ID đã biết. Khi capability chưa có, dùng fallback và ghi rõ mức tương quan giảm xuống. Một ma trận tốt không chỉ nói “có hỗ trợ”, mà chỉ ra **phiên bản nào đã thử, cần cấu hình gì, dữ liệu nào phải tồn tại, ai có quyền xem và bằng chứng nào xác nhận liên kết thực sự hoạt động**.
