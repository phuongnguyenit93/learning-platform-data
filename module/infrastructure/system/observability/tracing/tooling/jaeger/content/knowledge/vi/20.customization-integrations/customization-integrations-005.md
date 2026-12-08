# Tích hợp Jaeger với Grafana và điều hướng giữa metric, log, trace

Jaeger lưu và truy vấn trace; Grafana cung cấp một không gian điều tra nơi người vận hành có thể đặt trace cạnh metrics và logs. Khi tích hợp đúng, một dấu hiệu bất thường trên biểu đồ Prometheus có thể dẫn đến trace đại diện của request, từ span có thể mở logs liên quan trong Loki hoặc Splunk, và từ một dòng log có Trace ID có thể quay lại đúng trace trong Jaeger. Những liên kết này rút ngắn quá trình chuyển đổi giữa ba tín hiệu quan sát.

Cần phân biệt vai trò của từng data source. Jaeger data source trong Grafana phục vụ truy vấn trace và service dependency; nó không thay thế data source metrics hoặc logs. Prometheus tiếp tục cung cấp time series, Loki hoặc Splunk cung cấp log events. Grafana cấu hình các liên kết giữa chúng dựa trên thuộc tính span, nhãn metric, Trace ID và cửa sổ thời gian. Vì vậy, tích hợp không chỉ là khai báo URL Jaeger: instrumentation phải ghi những định danh tương quan nhất quán, các data source phải ánh xạ đúng UID và backend phải có dữ liệu tương ứng.

Bài học này hướng dẫn kết nối Grafana với Jaeger v2 Query, provision data source bằng YAML, bật Node Graph, cấu hình trace-to-logs và trace-to-metrics, tạo liên kết logs-to-traces bằng derived fields, và metrics-to-traces bằng Prometheus exemplars. Cuối cùng, bạn sẽ dựng một luồng điều tra từ metric bất thường đến trace và log, đồng thời xử lý các lỗi thường gặp về network, UID, time range, labels, sampling và dữ liệu dependency.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả vai trò của Jaeger, Grafana, Prometheus và Loki/Splunk trong một workflow observability.
- Kết nối Jaeger data source với HTTP Query endpoint của Jaeger v2.
- Phân biệt cổng OTLP nhận trace với cổng HTTP Query phục vụ Grafana.
- Tìm trace bằng service, operation, tags, duration hoặc Trace ID trong Grafana Explore.
- Hiển thị Node Graph và dependency graph theo time range.
- Cấu hình điều hướng từ span sang logs bằng trace-to-logs.
- Cấu hình điều hướng từ span sang metrics bằng trace-to-metrics.
- Tạo liên kết từ log line về Jaeger bằng Loki derived fields.
- Tạo liên kết từ metric exemplar về Jaeger bằng Prometheus exemplar destinations.
- Provision các data source với UID ổn định và cấu hình được quản lý bằng file.
- Kiểm tra việc truyền Trace ID, service name, pod, namespace và timestamp giữa các tín hiệu.
- Chẩn đoán lỗi liên kết, quyền truy cập, time range và dữ liệu không đầy đủ.

## 1. Kiến trúc tích hợp ba tín hiệu

Một hệ thống observability thường có ba loại dữ liệu bổ sung cho nhau:

| Tín hiệu | Backend thường dùng | Câu hỏi chính |
|---|---|---|
| Metrics | Prometheus hoặc backend PromQL-compatible | Điều gì đang tăng, giảm hoặc vượt ngưỡng? |
| Logs | Loki, Splunk hoặc log backend khác | Thành phần đã ghi nhận sự kiện gì? |
| Traces | Jaeger v2 | Một request đi qua những service/span nào và mất thời gian ở đâu? |

Grafana kết nối đến từng backend bằng data source riêng. Jaeger data source truy vấn trace qua Jaeger Query; Prometheus data source truy vấn time series; Loki data source truy vấn log streams. Grafana tạo các liên kết giữa chúng bằng cấu hình correlation.

```mermaid
flowchart TB
    A["Ứng dụng instrument bằng OpenTelemetry"]
    A -->|OTLP spans| J["Jaeger v2 Collector"]
    A -->|Metrics| P["Prometheus"]
    A -->|Logs có Trace ID| L["Loki / Splunk"]
    J --> S[("Jaeger trace storage")]
    S --> Q["Jaeger Query"]
    G["Grafana"] -->|Jaeger data source| Q
    G -->|Prometheus data source| P
    G -->|Loki / Splunk data source| L
    P -. "Exemplar: metric → trace" .-> G
    L -. "Derived field: log → trace" .-> G
    Q -. "Span → logs / metrics" .-> G
```

Một luồng điều tra điển hình:

1. Dashboard Prometheus cho thấy P95 latency của service checkout tăng.
2. Người vận hành chọn exemplar hoặc mở Explore để tìm request đại diện.
3. Grafana mở Trace ID trong Jaeger.
4. Trace cho thấy span gọi payment chiếm phần lớn thời gian.
5. Từ span đó, người vận hành mở logs cùng service/pod và khoảng thời gian.
6. Log line chứa Trace ID có thể dẫn ngược về trace để kiểm tra request đầy đủ.

### Điều kiện dữ liệu phải tương quan

Để các liên kết hoạt động, cần thống nhất một số thuộc tính:

- Trace ID được truyền xuyên suốt request và được ghi vào log.
- Span có service.name ổn định.
- Resource attributes như namespace, pod, cluster và service được ghi nhất quán.
- Metrics có labels tương ứng với attributes mà trace-to-metrics sử dụng.
- Log timestamps nằm đủ gần thời gian span; nếu lệch, cần điều chỉnh time shift.
- Trace còn tồn tại trong Jaeger storage khi người dùng nhấn liên kết.

Một liên kết Grafana chỉ tạo truy vấn hoặc mở data source đích. Nó không tự tạo trace, log hay metric còn thiếu.

## 2. Phân biệt cổng OTLP và cổng Query của Jaeger

Jaeger v2 nhận trace và phục vụ truy vấn qua các thành phần/cổng khác nhau. Grafana cần địa chỉ của Query service, không phải địa chỉ OTLP receiver.

| Chức năng | Cổng thường gặp | Client |
|---|---:|---|
| OTLP gRPC receiver | 4317 | SDK/Collector gửi span |
| OTLP HTTP receiver | 4318 | SDK/Collector gửi span |
| Jaeger Query HTTP | 16686 | Grafana Jaeger data source và Jaeger UI |
| Jaeger Query gRPC | 16685 | Client dùng Query API gRPC |

Trong Grafana, URL thường là:

```text
http://jaeger-query.observability.svc.cluster.local:16686
```

Dùng hostname và port mà Grafana server có thể truy cập. Nếu Grafana chạy trong container hoặc Kubernetes, localhost là chính container/pod Grafana; nó không tự trỏ đến Jaeger container khác.

Không thêm hậu tố /api vào URL data source. Grafana tự gọi các endpoint cần thiết. Nếu Jaeger nằm sau reverse proxy với base path, cấu hình proxy và URL phải khớp đường dẫn được publish; không tự đoán endpoint.

### Access mode và đường mạng

Với access proxy, backend Grafana gửi request đến Jaeger. Do đó, cần cho phép network từ Grafana server/pod đến Jaeger Query. Trình duyệt của người dùng không nhất thiết phải truy cập trực tiếp Jaeger.

Nếu Grafana không thể phân giải service DNS hoặc bị NetworkPolicy chặn, Save & test sẽ timeout dù Jaeger vẫn hoạt động trong cluster. Kiểm tra từ chính môi trường chạy Grafana, không chỉ từ laptop quản trị.

## 3. Thêm Jaeger data source trong Grafana

Jaeger data source được Grafana hỗ trợ sẵn trong các bản Grafana OSS/Enterprise hiện hành; tùy phiên bản, plugin có thể được đóng gói cùng Grafana hoặc cập nhật độc lập. Kiểm tra trang Data sources/Plugins của bản đang chạy nếu không thấy loại Jaeger.

Các bước cấu hình qua giao diện:

1. Mở **Connections → Data sources**.
2. Chọn **Add data source**.
3. Tìm và chọn **Jaeger**.
4. Đặt tên dễ nhận diện, ví dụ Jaeger - Observability.
5. Nhập URL Query service, ví dụ http://jaeger-query.observability.svc.cluster.local:16686.
6. Chọn access mode phù hợp; thường dùng server/proxy access.
7. Cấu hình authentication, custom headers hoặc TLS nếu Jaeger Query nằm sau proxy bảo vệ.
8. Nhấn **Save & test**.
9. Xác nhận Grafana báo data source hoạt động.

Jaeger data source chủ yếu cung cấp trace queries. Grafana không dùng data source này để truy vấn metrics hoặc logs; hãy khai báo Prometheus và Loki/Splunk riêng.

### Authentication và TLS

Grafana Jaeger data source hỗ trợ các cách xác thực như Basic Auth, chuyển tiếp OAuth identity và custom HTTP headers. Có thể cấu hình TLS client certificate, CA certificate và server name trong phần Additional settings.

Nguyên tắc vận hành:

- Chỉ dùng credential có quyền đọc trace cần thiết.
- Lưu password/token trong trường bảo mật hoặc secret management, không đặt trong dashboard JSON.
- Dùng CA/certificate hợp lệ khi Jaeger Query được bảo vệ bằng TLS.
- Không bật Skip TLS verify trong production; tùy chọn này chỉ phục vụ thử nghiệm có kiểm soát.
- Nếu proxy yêu cầu header riêng, xác nhận header được Grafana gửi từ server side.

## 4. Tìm và xem trace trong Grafana Explore

Sau khi data source kết nối thành công, mở **Explore** và chọn Jaeger. Query editor hỗ trợ các kiểu truy vấn chính:

| Query type | Mục đích |
|---|---|
| Search | Tìm trace theo service, operation, tags và duration |
| TraceID | Mở một trace cụ thể bằng Trace ID |
| Dependency graph | Hiển thị quan hệ service trong khoảng thời gian |
| Import trace | Tải một file JSON trace theo định dạng Jaeger để xem |

### Search theo service và operation

Chọn Search, sau đó điền:

- Service Name: service cần điều tra.
- Operation Name: operation cụ thể hoặc All.
- Tags: điều kiện theo logfmt.
- Min Duration/Max Duration: giới hạn duration.
- Limit: số trace tối đa trả về.

Ví dụ tags:

```text
error=true http.status_code=500
```

Có thể tìm trace có database statement cụ thể:

```text
db.system.name=postgresql db.operation.name="SELECT"
```

Tên tag phải khớp dữ liệu span mà Jaeger lưu. Không dùng tên attribute theo trí nhớ nếu instrumentation đã đổi schema; hãy mở một trace mẫu để xác nhận.

### Query theo Trace ID

Chọn TraceID và nhập Trace ID hợp lệ. Đây là đường nhanh nhất khi bạn đã có ID từ log, alert annotation hoặc exemplar.

Trace ID phải là chuỗi hexadecimal hợp lệ theo định dạng dữ liệu của trace. Nếu dashboard variable được dùng, kiểm tra biến không rỗng và không chứa khoảng trắng thừa.

### Dùng template variables trong dashboard

Jaeger query editor hỗ trợ template variables trong một số trường như service, operation, Trace ID, tags và duration. Ví dụ:

```text
$service
${trace_id}
```

Một dashboard có thể cho phép người dùng chọn service, sau đó chọn operation và xem trace phù hợp với cùng time range. Đảm bảo biến cha được chọn trước biến phụ thuộc và truy vấn biến trả về giá trị thực tế từ Jaeger.

## 5. Hiển thị Node Graph và service dependency graph

Grafana có hai kiểu đồ thị liên quan đến trace cần phân biệt.

### Node Graph trong trace view

Node Graph có thể được bật trong Jaeger data source settings. Khi bật, Grafana hiển thị cấu trúc quan hệ service/span ở phía trên trace view. Đây là cách nhìn nhanh request đang đi qua các thành phần nào.

Cấu hình:

```yaml
jsonData:
  nodeGraph:
    enabled: true
```

Node Graph có thể bị tắt mặc định. Nếu trace view chỉ hiển thị timeline, kiểm tra setting này.

### Dependency graph theo time range

Jaeger query editor có kiểu Dependency graph để hiển thị quan hệ giữa các service trong một khoảng thời gian. Grafana dùng time range của dashboard để truy vấn dependency data từ Jaeger và hiển thị dưới dạng Node Graph:

- Node biểu diễn service.
- Edge biểu diễn lời gọi giữa các service.
- Edge label thể hiện số lần gọi được tổng hợp trong tập dữ liệu.

Jaeger instance phải có dependency data cho khoảng thời gian được chọn. Với distributed storage, dữ liệu này có thể cần Spark/Flink aggregation job hoặc pipeline tổng hợp riêng. Nếu graph trống, không thể kết luận hệ thống không có lời gọi liên service; hãy kiểm tra dependency processing và cửa sổ thời gian.

Endpoint /api/dependencies được Grafana Jaeger integration dùng cho dependency graph. Đây là endpoint nội bộ của Jaeger UI/API surface; không nên xây dựng tích hợp bên ngoài phụ thuộc vào endpoint nội bộ này nếu có API ổn định phù hợp hơn.

## 6. Điều hướng từ trace sang logs

Trace-to-logs cho phép người dùng chọn một span rồi mở các log entries có liên quan. Trong Jaeger data source, cấu hình này nằm trong phần Trace to logs.

Có thể dùng hai kiểu cấu hình:

- **Simple configuration:** tạo truy vấn log dựa trên các tag ánh xạ từ span/resource.
- **Custom query:** tự viết query cho data source đích và dùng template variables của trace/span.

Jaeger data source hỗ trợ chọn data source log đích như Loki hoặc Splunk theo tính năng hiện hành. Hãy xác minh loại plugin và phiên bản đang chạy trước khi triển khai.

### Ánh xạ tag và time shift

Ví dụ, span có các attributes:

```text
service.name = checkout
k8s.namespace.name = production
k8s.pod.name = checkout-7c9f6d9d5f-abc12
```

Trong log backend, các trường tương ứng có thể tên là:

```text
service_name
namespace
pod
```

Cấu hình mapping giúp Grafana dùng đúng label của log backend:

| Span/resource attribute | Log label |
|---|---|
| service.name | service_name |
| k8s.namespace.name | namespace |
| k8s.pod.name | pod |

Span start/end time shift mở rộng hoặc dịch cửa sổ log quanh thời gian span. Ví dụ:

- Start shift: -2m
- End shift: 2m

Cửa sổ này giúp tìm log có timestamp hơi lệch so với span do buffer, clock skew hoặc log pipeline. Nếu đặt quá rộng, truy vấn log có thể trả quá nhiều dữ liệu.

Bật **Filter by trace ID** khi log có trường Trace ID tương ứng. Có thể bật thêm Filter by span ID nếu log chứa Span ID và cần thu hẹp đến một span.

### Ví dụ provisioning Jaeger data source

Ví dụ sau dùng Loki data source có UID loki-ds. Thay UID và labels theo cấu hình thật:

```yaml
apiVersion: 1

datasources:
  - name: Jaeger
    type: jaeger
    uid: jaeger-ds
    url: http://jaeger-query.observability.svc.cluster.local:16686
    access: proxy
    jsonData:
      tracesToLogsV2:
        datasourceUid: loki-ds
        spanStartTimeShift: '-2m'
        spanEndTimeShift: '2m'
        tags:
          - key: service.name
            value: service_name
          - key: k8s.namespace.name
            value: namespace
          - key: k8s.pod.name
            value: pod
        filterByTraceID: true
        filterBySpanID: false
      nodeGraph:
        enabled: true
```

Đây là ví dụ cấu hình đơn giản. Nếu log backend cần cú pháp truy vấn riêng hoặc cần lọc theo field khác, có thể bật custom query và dùng biến span như `${__span.traceId}`, `${__span.spanId}`, `${__span.name}`, `${__span.tags.method}` hoặc `${__tags}`. Khi provision YAML, escape ký tự dollar theo quy tắc Grafana provisioning, ví dụ `$${__span.traceId}`.

Liên kết chỉ xuất hiện khi các biến cần thiết có giá trị và log backend có dữ liệu tương ứng. Nếu span không có service.name hoặc pod tag nhưng query yêu cầu các trường đó, link có thể không được tạo hoặc trả về rỗng.

## 7. Điều hướng từ logs về trace bằng Loki derived fields

Chiều ngược lại là log-to-trace: người vận hành đang xem log line trong Loki và muốn mở trace tương ứng. Cấu hình được thực hiện trên Loki data source bằng **Derived fields**.

Ứng dụng nên ghi Trace ID vào log có cấu trúc, ví dụ:

```text
level=error service_name=checkout trace_id=4bf92f3577b34da6a3ce929d0e0e4736 message="payment authorization timed out"
```

Có thể dùng JSON log:

```json
{
  "level": "error",
  "service_name": "checkout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "message": "payment authorization timed out"
}
```

Trong Loki data source, thêm derived field:

- Name: TraceID.
- Type: Regex in log line.
- Regex: khớp Trace ID và có đúng một capture group.
- Internal link: bật.
- Data source: Jaeger.
- Query/URL: giá trị được trích xuất từ log line.

Ví dụ provisioning:

```yaml
apiVersion: 1

datasources:
  - name: Loki
    type: loki
    uid: loki-ds
    url: http://loki.observability.svc.cluster.local:3100
    access: proxy
    jsonData:
      derivedFields:
        - datasourceUid: jaeger-ds
          matcherRegex: 'trace_id=([0-9a-fA-F]{16,32})'
          name: TraceID
          url: '$${__value.raw}'
          urlDisplayLabel: 'Open in Jaeger'
```

UID jaeger-ds phải khớp với UID của Jaeger data source. Nếu log dùng JSON, đổi regex cho đúng định dạng, ví dụ:

```text
"trace_id"\s*:\s*"([0-9a-fA-F]{16,32})"
```

Derived field chỉ trích xuất giá trị và tạo liên kết. Nó không tạo trace. Nếu Trace ID không tồn tại trong Jaeger hoặc đã hết retention, Grafana vẫn có thể mở Jaeger nhưng kết quả sẽ rỗng.

Một log line chỉ có Trace ID thường đủ để mở trace; nếu muốn tìm đúng span, ứng dụng có thể ghi thêm Span ID và cấu hình derived field riêng. Không gom nhiều capture group vào một derived field vì Grafana dùng capture group đầu tiên làm giá trị.

## 8. Điều hướng từ trace sang metrics

Trace-to-metrics cho phép người dùng chọn span rồi mở một hoặc nhiều truy vấn metrics có liên quan. Metrics vẫn được lấy từ Prometheus hoặc data source tương thích; Jaeger data source chỉ cung cấp thông tin span để tạo liên kết.

Ví dụ span có:

```text
service.name = checkout
k8s.pod.name = checkout-7c9f6d9d5f-abc12
cluster = prod-a
```

Metrics backend có labels:

```text
service
pod
cluster
```

Cấu hình mapping:

| Span attribute | Metric label |
|---|---|
| service.name | service |
| k8s.pod.name | pod |
| cluster | cluster |

Sau đó tạo linked query dùng $__tags:

```promql
sum(rate(http_server_requests_total{$__tags}[5m]))
```

Query này chỉ hoạt động nếu metrics backend có metric http_server_requests_total và các labels đã ánh xạ tồn tại. Có thể thêm query cho error rate hoặc histogram quantile tùy schema metrics.

### Cấu hình provisioning

```yaml
jsonData:
  tracesToMetrics:
    datasourceUid: prometheus-ds
    spanStartTimeShift: '-2m'
    spanEndTimeShift: '2m'
    tags:
      - key: service.name
        value: service
      - key: k8s.pod.name
        value: pod
      - key: cluster
    queries:
      - name: 'Request rate'
        query: 'sum(rate(http_server_requests_total{$$__tags}[5m]))'
      - name: '5xx rate'
        query: 'sum(rate(http_server_requests_total{status_code=~"5..",$$__tags}[5m]))'
```

UID prometheus-ds phải khớp với Prometheus data source. Dấu $$__tags được escape cho provisioning; trong truy vấn được thực thi, Grafana thay bằng các label matchers lấy từ span.

### Time shift

Span có start/end time riêng; metrics query cần cửa sổ phù hợp để so sánh với request. Dùng time shift để mở rộng khoảng truy vấn quanh span. Nếu truy vấn chỉ dùng một cửa sổ quá hẹp, metrics có thể không có đủ điểm dữ liệu để tính rate hoặc quantile.

### Trace-to-metrics không sinh metric

Liên kết này chỉ chạy truy vấn trên metrics đã được thu thập. Nó không chuyển span thành metric. Nếu muốn tạo RED metrics từ trace, cần một pipeline như OpenTelemetry SpanMetrics Connector hoặc Jaeger Service Performance Monitoring phù hợp với kiến trúc. Sau đó Prometheus mới có time series để Grafana truy vấn.

## 9. Điều hướng từ metrics về trace bằng Prometheus exemplars

Exemplar là một mẫu trace được gắn với một phép đo metric trong một khoảng thời gian. Nó cho phép người dùng nhìn biểu đồ tổng hợp rồi mở một request cụ thể đại diện cho điểm đo.

Ví dụ, histogram latency có thể lưu exemplar chứa Trace ID của một request chậm. Grafana hiển thị exemplar trên biểu đồ; người dùng chọn exemplar để mở trace trong Jaeger.

### Điều kiện cần

- Prometheus phải nhận và lưu exemplar.
- Metric exposition/client library phải phát exemplar theo định dạng được hỗ trợ.
- Exemplar phải chứa Trace ID.
- Grafana Prometheus data source phải ánh xạ trường Trace ID đến Jaeger data source UID.
- Trace tương ứng phải tồn tại trong Jaeger storage.

Trong Prometheus data source, cấu hình exemplar destination:

```yaml
jsonData:
  exemplarTraceIdDestinations:
    - datasourceUid: jaeger-ds
      name: traceID
```

Tên traceID phải khớp với label chứa Trace ID trong exemplar. Nếu instrumentation/exporter dùng tên trace_id, đặt name: trace_id tương ứng.

Sau khi cấu hình, mở Explore hoặc dashboard với Prometheus query có exemplar. Chọn dấu exemplar trên biểu đồ và dùng liên kết data source Jaeger để mở trace.

### Ví dụ luồng dữ liệu

```text
http_server_request_duration_seconds_bucket{
  service="checkout",
  le="0.5"
} 42 # {traceID="4bf92f3577b34da6a3ce929d0e0e4736"} 0.42
```

Đây là minh họa định dạng exposition có exemplar. Cú pháp và khả năng phát exemplar phụ thuộc client library, OpenMetrics/Prometheus scrape configuration và phiên bản backend. Hãy kiểm tra endpoint metrics thực tế để xác nhận Trace ID được gửi.

Không phải mọi điểm dữ liệu đều có exemplar. Exemplar là mẫu đại diện được chọn theo instrumentation/client library; không nên kỳ vọng mỗi request tạo một exemplar hoặc coi chúng là kho trace thay thế.

## 10. Provision tất cả data source bằng YAML

Provisioning giúp đồng nhất UID và liên kết giữa các data source trên nhiều môi trường. File provisioning thường được đặt trong thư mục cấu hình Grafana, ví dụ:

```text
/etc/grafana/provisioning/datasources/
```

Có thể tách file Jaeger, Loki và Prometheus hoặc gom trong một file. Điều quan trọng là UID tham chiếu phải khớp.

Ví dụ cấu hình Jaeger data source:

```yaml
apiVersion: 1

datasources:
  - name: Jaeger
    type: jaeger
    uid: jaeger-ds
    url: http://jaeger-query.observability.svc.cluster.local:16686
    access: proxy
    isDefault: false
    jsonData:
      nodeGraph:
        enabled: true
      traceIdTimeParams:
        enabled: true
      spanBar:
        type: Duration
      tracesToLogsV2:
        datasourceUid: loki-ds
        spanStartTimeShift: '-2m'
        spanEndTimeShift: '2m'
        tags:
          - key: service.name
            value: service_name
          - key: k8s.namespace.name
            value: namespace
          - key: k8s.pod.name
            value: pod
        filterByTraceID: true
        filterBySpanID: false
      tracesToMetrics:
        datasourceUid: prometheus-ds
        spanStartTimeShift: '-2m'
        spanEndTimeShift: '2m'
        tags:
          - key: service.name
            value: service
          - key: k8s.pod.name
            value: pod
          - key: cluster
        queries:
          - name: 'Request rate'
            query: 'sum(rate(http_server_requests_total{$$__tags}[5m]))'
```

File Loki cần có UID được tham chiếu:

```yaml
apiVersion: 1

datasources:
  - name: Loki
    type: loki
    uid: loki-ds
    url: http://loki.observability.svc.cluster.local:3100
    access: proxy
    jsonData:
      derivedFields:
        - datasourceUid: jaeger-ds
          matcherRegex: 'trace_id=([0-9a-fA-F]{16,32})'
          name: TraceID
          url: '$${__value.raw}'
          urlDisplayLabel: 'Open in Jaeger'
```

File Prometheus cần khai báo exemplar destination:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus
    type: prometheus
    uid: prometheus-ds
    url: http://prometheus.observability.svc.cluster.local:9090
    access: proxy
    jsonData:
      exemplarTraceIdDestinations:
        - datasourceUid: jaeger-ds
          name: traceID
```

Các URL trên chỉ là ví dụ cho Kubernetes service DNS. Thay namespace, service name, port, labels và query theo môi trường.

### Quản lý thay đổi provisioning

- Data source được provision thường ở trạng thái chỉ đọc trong UI.
- Thay đổi file provisioning rồi reload/restart Grafana theo cơ chế triển khai.
- UID là định danh ổn định; không đổi UID tùy tiện khi dashboard, derived field hoặc exemplar đang tham chiếu nó.
- Không lưu password/token dạng plain text trong Git.
- Dùng secret management hoặc cơ chế secureJsonData phù hợp.
- Kiểm tra log Grafana để phát hiện YAML sai, UID trùng hoặc data source không được nạp.

## 11. Tổ chức dashboard cho workflow điều tra

Một dashboard hữu ích nên đặt metrics và các liên kết trace ở nơi người vận hành dễ chuyển tiếp.

Ví dụ bố cục:

```text
Dashboard: Checkout Service Health

Row 1 - Golden signals
  - Request rate
  - Error rate
  - P50 / P95 / P99 latency

Row 2 - Resource context
  - CPU / memory
  - Pod restarts
  - Queue depth

Row 3 - Trace investigation
  - Jaeger search link
  - Recent exemplar traces
  - Service dependency graph

Row 4 - Logs
  - Error logs by service/pod
  - Trace ID links
```

Metrics panel nên dùng Prometheus data source. Logs panel nên dùng Loki/Splunk. Trace search hoặc TraceID panel dùng Jaeger. Không tạo panel Jaeger để query metrics/logs vì Jaeger datasource không thực hiện hai loại truy vấn đó.

### Dashboard variables

Các biến thường hữu ích:

- service: service name.
- namespace: Kubernetes namespace.
- pod: pod name.
- cluster: cluster.
- environment: môi trường.

Giữ label names nhất quán giữa metrics và logs. Nếu metric dùng service còn span dùng service.name, hãy map rõ trong trace-to-metrics; không cần đổi schema toàn bộ telemetry chỉ để làm link hoạt động.

### Chọn time range

Khi dashboard chuyển từ metrics sang trace, time range của dashboard giúp giới hạn tập trace. Khi mở logs từ span, Grafana dùng span start/end cộng time shift. Khi mở metrics từ span, time shift tạo khoảng đo rộng hơn để xem xu hướng.

Không nên dùng một time range quá rộng cho mọi bước. Trace search, logs query và PromQL có chi phí khác nhau; hãy thu hẹp service, pod và thời gian khi đã biết phạm vi điều tra.

## 12. Quy trình điều tra thực tế: metric → trace → log → metric

Giả sử dashboard cho thấy P95 latency của checkout tăng sau một lần triển khai.

**Bước 1 — Xác nhận bất thường bằng metrics.**

Mở panel request duration và kiểm tra P50/P95/P99, request rate và error rate. Chọn đúng service, namespace và time range. Xác định thời điểm bắt đầu tăng.

**Bước 2 — Chọn exemplar hoặc mở trace search.**

Nếu Prometheus có exemplar, chọn exemplar đại diện để mở Trace ID trong Jaeger. Nếu không có exemplar, mở Grafana Explore với Jaeger và tìm theo service, operation, duration hoặc error tags trong cùng cửa sổ thời gian.

**Bước 3 — Phân tích trace.**

Kiểm tra root span, critical path, span duration, error status và các downstream calls. Tìm span có duration lớn hoặc status lỗi. Xác nhận service name, pod và namespace từ resource/span attributes.

**Bước 4 — Mở logs từ span.**

Chọn Logs for this span. Grafana dùng tags đã map, Trace ID và time shift để truy vấn Loki/Splunk. Tìm timeout, retry, database error hoặc thông báo từ downstream.

**Bước 5 — Quay lại trace từ log.**

Nếu log line có Trace ID, mở field TraceID được tạo bởi derived field. Grafana chuyển đến Jaeger data source và truy vấn đúng trace. Điều này hữu ích khi log được chia sẻ trong incident channel hoặc khi bắt đầu điều tra từ Explore logs.

**Bước 6 — So sánh với metrics.**

Từ span, mở Metrics for this span. Chạy query request rate, error rate hoặc latency theo service/pod. Xác định vấn đề chỉ nằm ở một pod hay lan rộng toàn service.

**Bước 7 — Kết luận theo bằng chứng.**

Kết hợp metrics, logs và trace để xác định thành phần gây chậm. Metrics cho biết phạm vi và xu hướng; trace cho thấy đường đi của request; logs cung cấp thông điệp sự kiện cụ thể.

## 13. Kiểm tra instrumentation để correlation hoạt động

Grafana chỉ liên kết được khi telemetry có dữ liệu tương ứng. Nên chuẩn hóa resource attributes và log context từ ứng dụng.

### Trace context trong log

Ứng dụng nên ghi Trace ID và Span ID từ context hiện tại:

```json
{
  "timestamp": "2026-12-08T10:15:30.123Z",
  "severity": "ERROR",
  "service.name": "checkout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "payment authorization timed out"
}
```

Tên field phải khớp regex/derived field. Nếu một số service ghi traceId, service khác ghi trace_id, cần nhiều derived fields hoặc chuẩn hóa format.

### Resource attributes

Ưu tiên các thuộc tính ổn định:

- service.name
- service.namespace
- deployment.environment.name
- k8s.namespace.name
- k8s.pod.name
- host.name
- cloud.region

Đừng dùng request ID, user ID hoặc URL chứa ID động làm label metric có cardinality không giới hạn. Những giá trị đó có thể phù hợp trong span/log để lọc có kiểm soát, nhưng không nên tự động chuyển thành label metric.

### Đồng bộ thời gian

Trace, log và metric cần cùng chuẩn thời gian. Đồng bộ NTP trên node/container host và kiểm tra timestamp timezone. Nếu log được buffer hoặc ship chậm, time shift có thể mở rộng truy vấn; nó không sửa được clock skew lớn hoặc timestamp sai định dạng.

## 14. Bảo mật khi nối Grafana với Jaeger

Trace và log có thể chứa thông tin nhạy cảm trong attributes, events hoặc message. Cần bảo vệ cả đường truy cập lẫn nội dung telemetry:

- Chỉ cho Grafana server truy cập Query endpoint qua network policy hoặc proxy được kiểm soát.
- Bật TLS/mTLS khi traffic đi qua network không tin cậy.
- Dùng Basic Auth/OAuth/custom header theo chính sách xác thực của môi trường.
- Lưu credential trong secret store, không trong dashboard JSON hoặc repository.
- Áp dụng RBAC trong Grafana và Jaeger gateway/proxy.
- Không ghi token, password, session ID hoặc dữ liệu cá nhân vào span/log.
- Giới hạn ai có thể xem trace có payload nghiệp vụ.
- Không chia sẻ dashboard URL chứa biến hoặc query có dữ liệu nhạy cảm ra ngoài nhóm.

Nếu Grafana dùng access proxy, request đi từ Grafana backend đến Jaeger. Bảo vệ cả đường server-to-server; việc ẩn URL Jaeger khỏi trình duyệt không tự động thay thế authentication.

## 15. Chẩn đoán lỗi tích hợp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Save & test timeout hoặc connection refused | Grafana server không tới được Jaeger Query | Kiểm tra service DNS, port 16686, firewall và NetworkPolicy |
| Save & test trả 404 | URL chứa path không đúng, ví dụ thêm /api | Dùng base Query URL và để Grafana tự gọi API |
| 401/403 | Thiếu hoặc sai authentication/header | Kiểm tra Basic Auth, OAuth forwarding và custom headers |
| TLS/x509 error | CA, hostname hoặc certificate không khớp | Cấu hình CA/server name và certificate hợp lệ |
| Service/operation dropdown rỗng | Query endpoint không truy cập được hoặc time/data issue | Kiểm tra Save & test, Query logs và dữ liệu service |
| Search không có trace | Time range, service, tags hoặc duration sai | Mở rộng time range và kiểm tra tag logfmt |
| TraceID query báo rỗng | Biến chưa được resolve hoặc ID không hợp lệ | Kiểm tra Trace ID hex và dashboard variable |
| Trace-to-logs link không xuất hiện | Tag mapping thiếu hoặc span không có attribute | Mở span kiểm tra attributes/resources và mapping |
| Trace-to-logs mở logs nhưng không có dòng | Time shift quá hẹp, log label khác hoặc Trace ID không được ghi | Kiểm tra log schema, time range và filterByTraceID |
| Log line không có link Jaeger | Regex derived field không khớp hoặc UID sai | Dùng Show example log message và kiểm tra datasourceUid |
| Link log mở Jaeger nhưng trace rỗng | Trace không được ingest hoặc đã hết retention | Xác minh Trace ID trong Jaeger Query |
| Trace-to-metrics không có kết quả | Labels không khớp hoặc metric chưa tồn tại | Kiểm tra mapping và chạy query trực tiếp trong Prometheus |
| Metrics không có exemplar | Client/exporter không phát hoặc Prometheus không lưu exemplar | Kiểm tra instrumentation, exposition và exemplar settings |
| Exemplar mở sai data source | UID hoặc tên exemplar label sai | Kiểm tra datasourceUid và name |
| Dependency graph trống | Jaeger chưa có dependency data cho time range | Kiểm tra dependency aggregation và cửa sổ thời gian |
| Không sửa được setting trong UI | Data source được provision | Sửa file provisioning rồi reload Grafana |

### Quy trình khoanh vùng

1. Kiểm tra Jaeger Query endpoint từ Grafana server.
2. Chạy Save & test.
3. Mở Jaeger Explore và tìm một Trace ID đã biết.
4. Xác nhận span có các attributes dùng trong correlation.
5. Kiểm tra log line có Trace ID đúng định dạng.
6. Chạy query logs trực tiếp trong Loki/Splunk.
7. Chạy query metrics trực tiếp trong Prometheus.
8. Kiểm tra exemplar trong dữ liệu metric.
9. Kiểm tra UID của tất cả data source được tham chiếu.
10. Đối chiếu time range và time shift.
11. Kiểm tra Jaeger dependency data nếu Node Graph/dependency graph rỗng.
12. Đọc Grafana server log và Jaeger Query log để tìm HTTP status và lỗi upstream.

Không sửa regex hoặc mở rộng time range liên tục khi chưa xác định lỗi nằm ở data source, dữ liệu hay UID. Hãy kiểm tra từng lớp bằng một Trace ID mẫu đã biết.

## 16. Bài thực hành: dựng liên kết metric, log và trace

Mục tiêu: cấu hình một luồng điều tra hai chiều giữa Prometheus, Loki và Jaeger.

### Giai đoạn A — Chuẩn bị telemetry

1. Chạy Jaeger v2 Query và xác nhận HTTP endpoint truy cập được.
2. Chạy Prometheus và Loki.
3. Instrument service demo bằng OpenTelemetry.
4. Gửi trace có service name checkout-lab.
5. Ghi Trace ID vào structured logs.
6. Tạo metric request counter/histogram có labels service, pod và cluster.
7. Phát exemplar có Trace ID nếu client/exporter hỗ trợ.
8. Xác nhận trace, log và metric đều có dữ liệu.

### Giai đoạn B — Provision data source

1. Tạo Jaeger data source UID jaeger-ds.
2. Tạo Loki data source UID loki-ds.
3. Tạo Prometheus data source UID prometheus-ds.
4. Cấu hình Jaeger tracesToLogsV2 tham chiếu loki-ds.
5. Cấu hình Jaeger tracesToMetrics tham chiếu prometheus-ds.
6. Cấu hình Loki derived field tham chiếu jaeger-ds.
7. Cấu hình Prometheus exemplar destination tham chiếu jaeger-ds.
8. Reload Grafana và kiểm tra data source provisioning.

### Giai đoạn C — Xác minh từng chiều

- Mở Jaeger trace, chọn span và mở Logs for this span.
- Mở cùng trace và chạy linked metrics query.
- Mở Loki log line có trace_id và nhấn Open in Jaeger.
- Mở Prometheus panel có exemplar và nhấn liên kết Trace ID.
- Mở Dependency graph với time range có dữ liệu.

### Giai đoạn D — Tạo sự cố thử nghiệm

1. Tạo một request có latency cao trong service demo.
2. Xác nhận P95 tăng trên Prometheus.
3. Tìm exemplar hoặc query trace theo service/duration.
4. Mở trace và xác định span chậm.
5. Mở logs quanh span.
6. Xác định thông điệp lỗi hoặc downstream delay.
7. Từ log quay lại trace và đối chiếu Trace ID.
8. Mở metrics theo service/pod để xác định phạm vi ảnh hưởng.

Kết quả mong đợi: có thể chuyển từ metric đến trace, từ trace đến log/metric và từ log trở lại trace bằng các UID và trường tương quan đã cấu hình.

## 17. Checklist trước khi đưa vào sử dụng

- [ ] Jaeger data source dùng đúng Query HTTP endpoint, thường là port 16686.
- [ ] Grafana server có network access đến Jaeger Query.
- [ ] URL không chứa path /api được nối thủ công.
- [ ] Save & test thành công.
- [ ] Jaeger, Loki và Prometheus có UID ổn định.
- [ ] Jaeger tracesToLogsV2 tham chiếu đúng Loki UID.
- [ ] Jaeger tracesToMetrics tham chiếu đúng Prometheus UID.
- [ ] Loki derived field tham chiếu đúng Jaeger UID.
- [ ] Prometheus exemplar destination tham chiếu đúng Jaeger UID.
- [ ] Trace ID được ghi vào structured logs.
- [ ] Regex derived field khớp đúng log format và có một capture group.
- [ ] Span/resource attributes khớp log labels và metric labels.
- [ ] Time shift phù hợp với clock và log pipeline.
- [ ] Metrics thực sự có exemplar nếu cần metric-to-trace.
- [ ] Jaeger có dependency data nếu cần dependency graph.
- [ ] Authentication/TLS được cấu hình đúng.
- [ ] Credential không được commit vào repository.
- [ ] Data source provisioning được quản lý như cấu hình có version.
- [ ] Đã thử đầy đủ các hướng metric → trace, trace → logs, trace → metrics và logs → trace.

## Kết luận

Tích hợp Jaeger với Grafana hiệu quả khi mỗi data source giữ đúng vai trò và các liên kết dùng cùng định danh. Jaeger data source truy vấn trace; Prometheus cung cấp metrics; Loki hoặc Splunk cung cấp logs. Grafana nối chúng bằng trace-to-logs, trace-to-metrics, Loki derived fields và Prometheus exemplars. Để workflow hoạt động ổn định, cần cấu hình Query endpoint đúng, giữ UID nhất quán, chuẩn hóa Trace ID/service/pod attributes, đồng bộ time range và xác minh dữ liệu ở từng backend. Khi đã kết nối, người vận hành có thể đi từ dấu hiệu metric đến request trace, từ span đến log và quay lại trace để xác định nguyên nhân sự cố.

## Tài liệu tham khảo

- [Grafana — Jaeger Data Source](https://grafana.com/docs/grafana/latest/datasources/jaeger/)
- [Grafana — Configure the Jaeger Data Source](https://grafana.com/docs/grafana/latest/datasources/jaeger/configure/)
- [Grafana — Jaeger Query Editor](https://grafana.com/docs/grafana/latest/datasources/jaeger/query-editor/)
- [Grafana — Troubleshoot Jaeger Data Source Issues](https://grafana.com/docs/grafana/latest/datasources/jaeger/troubleshooting/)
- [Grafana — Configure the Loki Data Source and Derived Fields](https://grafana.com/docs/grafana/latest/datasources/loki/configure/)
- [Grafana — Configure the Prometheus Data Source and Exemplars](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/)
- [Grafana — Introduction to Exemplars](https://grafana.com/docs/grafana/latest/fundamentals/exemplars/)
- [Jaeger v2.23 — APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
