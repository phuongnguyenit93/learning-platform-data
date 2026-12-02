# Phân tích log và trace để tìm lỗi chỉ xuất hiện ở phiên bản mới

Sau một lần phát hành, có thể chỉ một phần request bắt đầu lỗi: một API trả 500 với một kiểu payload hiếm, một tenant gặp timeout, worker mới không xử lý được message cũ, hoặc một nhánh code chỉ chạy khi feature flag bật. Dashboard tổng thể đôi khi vẫn xanh vì phiên bản cũ tiếp tục phục vụ phần lớn traffic. Muốn tìm đúng nguyên nhân, cần nối dữ liệu quan sát với **phiên bản ứng dụng, lần phát hành, instance, request và các dependency trong cùng một trace**.

Log cho biết sự kiện đã xảy ra và ngữ cảnh tại thời điểm đó. Trace cho thấy đường đi của một request qua nhiều service và thời gian tiêu tốn ở từng bước. Metrics cho thấy xu hướng và phạm vi ảnh hưởng trên toàn hệ thống. Kết hợp ba nguồn này giúp so sánh Stable với phiên bản mới, xác định lỗi bắt đầu ở đâu, phân biệt lỗi ứng dụng với lỗi dependency và kiểm chứng hiệu quả của rollback.

Trong module triển khai, kỹ năng này hỗ trợ Recreate, Rolling Update, Blue-Green và Canary: mỗi chiến lược tạo ra một giai đoạn các phiên bản hoặc môi trường có thể cùng tồn tại. Nếu telemetry không ghi nhận version rõ ràng, log và trace có thể cho thấy một lỗi nhưng không trả lời được lỗi thuộc bản phát hành nào.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Gắn log, trace, metric và deployment metadata với đúng phiên bản đang chạy.
2. Dùng trace ID/span ID để nối log với trace và theo dõi request qua nhiều service.
3. So sánh lỗi, latency và dependency behavior giữa Stable và phiên bản mới.
4. Phân tích trace để xác định span đầu tiên có dấu hiệu bất thường và root cause khả dĩ.
5. Tách lỗi do code mới khỏi lỗi do traffic mix, client version, tenant, dependency hoặc hạ tầng.
6. Dùng OpenTelemetry và Kubernetes metadata để tạo telemetry có thể truy vấn.
7. Chọn sampling, cardinality và retention phù hợp để không mất bằng chứng hoặc làm hệ thống quan sát quá tải.
8. Lập quy trình điều tra, containment, rollback và xác minh sau rollback.

## 1. Ba tín hiệu bổ trợ nhau

### 1.1. Logs: sự kiện và ngữ cảnh

Log ghi lại sự kiện tại một thời điểm: request bị từ chối, truy vấn database timeout, retry được thực hiện, feature flag được đánh giá hoặc worker checkpoint thất bại. Log có cấu trúc giúp lọc theo service, version, trace ID, route và error code.

Một log tốt trả lời được:

- Sự kiện gì đã xảy ra?
- Nó xảy ra ở service, instance và version nào?
- Request/task nào liên quan?
- Thành phần nào đang được gọi?
- Kết quả, error type và thời gian xử lý là gì?
- Có release, flag hoặc change ID nào liên quan?

Log không tự mô tả đầy đủ thứ tự và quan hệ nhân quả giữa các service. Nếu chỉ có message dạng văn bản như `request failed`, rất khó phân biệt lỗi ở phiên bản mới hay một dependency chung.

### 1.2. Traces: đường đi của một request

Distributed trace mô tả một operation xuyên qua nhiều service bằng các span có quan hệ cha/con. Một trace có thể gồm gateway, API, cache, database, queue producer và worker consumer. Mỗi span có thời gian bắt đầu/kết thúc, status, attributes và events.

Trace giúp trả lời:

- Request đi qua service nào và theo thứ tự nào?
- Span nào chiếm phần lớn latency?
- Lỗi xuất hiện ở service mới hay dependency downstream?
- Có retry, timeout hoặc fan-out bất thường không?
- Request lỗi có cùng một đường đi hoặc điều kiện đầu vào không?

Trace chỉ phản ánh các thành phần đã được instrument và có truyền context đúng. Một đoạn trace bị đứt có thể do service chưa instrument, context propagation bị mất, sampling hoặc queue boundary không mang trace context.

### 1.3. Metrics: phạm vi và xu hướng

Metrics tổng hợp số lượng và phân bố theo thời gian: request rate, error rate, p50/p95/p99 latency, saturation, queue lag, restart count và số Pod theo version. Metrics giúp nhận ra thời điểm bắt đầu regression và xác định mức độ ảnh hưởng.

Một metric không giải thích đầy đủ nguyên nhân. Ví dụ p99 latency tăng ở phiên bản mới có thể do code mới, nhưng cũng có thể do phiên bản mới nhận nhiều request nặng hơn. Trace và log cung cấp chi tiết để kiểm tra giả thuyết.

### 1.4. Ghép ba tín hiệu

| Tín hiệu | Vai trò chính | Ví dụ khi phát hành |
| --- | --- | --- |
| Metrics | Phát hiện xu hướng, phạm vi, mức độ | Error rate của v2 tăng sau khi Canary lên 10% |
| Traces | Tìm đường đi và span gây lỗi/chậm | Span `inventory.reserve` của v2 timeout |
| Logs | Xác nhận sự kiện, error code và ngữ cảnh | Log cho thấy v2 gửi giá trị enum mới mà downstream chưa hỗ trợ |

Một quy trình điều tra hiệu quả thường bắt đầu từ metric hoặc alert, khoanh vùng version/route, mở trace đại diện, rồi dùng trace ID để tìm log liên quan. Sau khi có giả thuyết, kiểm tra thêm các trace thành công và Stable để tránh kết luận từ một mẫu đơn lẻ.

```mermaid
flowchart TD
    A[Alert: error rate hoặc latency tăng] --> B[Khoanh vùng service, route và thời gian]
    B --> C[Phân đoạn theo version và release ID]
    C --> D[So sánh Stable với Candidate]
    D --> E[Chọn trace lỗi và trace đối chứng]
    E --> F[Tìm span bất thường / dependency]
    F --> G[Tra log bằng trace ID và span ID]
    G --> H[Kiểm tra config, flag, client và traffic mix]
    H --> I[Containment hoặc rollback nếu cần]
    I --> J[Đo lại metrics và xác minh phục hồi]
```

## 2. Gắn đúng version và release metadata

### 2.1. Những thuộc tính nên có

Mỗi telemetry record cần đủ metadata để phân biệt service, version và instance. Với OpenTelemetry, các resource attributes thường dùng gồm:

| Attribute | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `service.name` | Tên logical service | `orders-api` |
| `service.version` | Phiên bản ứng dụng | `2.8.1` hoặc release version |
| `service.instance.id` | Định danh instance | Pod UID hoặc instance ID |
| `deployment.environment.name` | Môi trường triển khai | `production`, `staging` |
| `k8s.namespace.name` | Kubernetes namespace | `production` |
| `k8s.pod.name` | Tên Pod | `orders-api-7d9...-abcde` |
| `k8s.deployment.name` | Kubernetes Deployment | `orders-api` |
| `container.image.name` | Image repository/name | `registry.example.com/orders-api` |
| `container.image.tag` | Image tag nếu có | `2.8.1` |

Các semantic convention của OpenTelemetry có thể thay đổi theo phiên bản SDK/spec; kiểm tra schema đang dùng. Ngoài các attribute chuẩn, tổ chức có thể thêm `deployment.id`, `release.id`, `git.commit.sha`, `rollout.revision` hoặc `feature.flag.key` làm custom attribute. Dùng tên nhất quán giữa logs, traces, metrics và deployment events.

### 2.2. Phân biệt application version, image tag và rollout revision

Ba giá trị này không đồng nghĩa:

- **Application version** mô tả code/build được phát hành.
- **Image digest** xác định chính xác artifact container đã chạy; tag có thể bị ghi đè nếu registry không khóa tag.
- **Rollout revision** là revision của workload controller, ví dụ Deployment revision trong Kubernetes.

Một image có thể được redeploy nhiều lần với cùng tag nhưng config khác nhau. Một Deployment revision có thể thay đổi vì env/config/probe dù application version không đổi. Để điều tra chính xác, ghi application version, image digest và release/deployment ID nếu có.

### 2.3. Không chỉ gắn version vào log

Version nên là resource-level metadata được exporter/collector đính kèm cho toàn bộ log, span và metric. Nếu chỉ thêm `version` vào một số log message, các trace/metric sẽ không thể lọc nhất quán. Nếu collector bổ sung Kubernetes metadata, cần bảo đảm mapping Pod UID/container identity chính xác, tránh gắn nhầm log cũ sang Pod mới khi tên Pod được tái sử dụng.

### 2.4. Ví dụ cấu hình resource OpenTelemetry

Ví dụ biến môi trường cho SDK/auto-instrumentation:

```yaml
env:
  - name: OTEL_SERVICE_NAME
    value: "orders-api"
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: "service.version=2.8.1,deployment.environment.name=production,service.namespace=commerce"
```

Ví dụ này giả định SDK hỗ trợ các biến môi trường OpenTelemetry tương ứng. Nên inject version và release ID từ build/deployment pipeline thay vì gõ tay trong manifest để tránh sai khác giữa artifact thực tế và telemetry. Không đưa secret, token hoặc dữ liệu cá nhân vào resource attributes.

### 2.5. Gắn deployment event vào timeline

Ghi lại các mốc:

- Bắt đầu rollout và version/image digest mới.
- Thay đổi tỷ lệ Canary hoặc traffic weight.
- Bật/tắt feature flag.
- Migration bắt đầu/kết thúc.
- Rollback hoặc failback.
- Thay đổi config, HPA hoặc routing policy.

Khi dashboard có deployment annotation, người điều tra có thể so sánh thời điểm error rate tăng với thời điểm version mới nhận traffic. Tương quan thời gian là gợi ý, chưa phải bằng chứng nhân quả; cần tiếp tục kiểm tra traffic mix và dependency.

## 3. Structured logging và trace correlation

### 3.1. Log dạng cấu trúc

Thay vì ghi chuỗi tự do:

```text
Failed to reserve inventory for order
```

Ghi JSON có field ổn định:

```json
{
  "timestamp": "2026-11-30T10:15:22.451Z",
  "severity": "ERROR",
  "service.name": "orders-api",
  "service.version": "2.8.1",
  "deployment.environment.name": "production",
  "event.name": "inventory.reserve.failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "route": "/v1/orders",
  "error.type": "DependencyTimeout",
  "dependency.name": "inventory-service",
  "duration_ms": 1200,
  "release.id": "rel-2026-11-30-04"
}
```

Đây là schema minh họa. Tên field phải thống nhất với hệ thống log và OpenTelemetry collector đang dùng. Không log raw request body, authorization header, cookie, payment data hoặc PII chỉ để tiện điều tra. Ưu tiên error code, loại dữ liệu, kích thước, trạng thái validation và ID đã được bảo vệ.

### 3.2. Trace ID và span ID

- `trace_id` định danh một distributed trace.
- `span_id` định danh một span trong trace.
- `parent_span_id` hoặc quan hệ parent-child nối các span trong cùng trace.

Log trong một request nên ghi `trace_id` và `span_id` hiện tại. Khi mở trace từ log, người vận hành có thể xem toàn bộ call tree. Khi mở log từ trace, có thể đọc chi tiết exception hoặc business event tương ứng.

### 3.3. Context propagation

W3C Trace Context thường truyền trace context qua header `traceparent`; `tracestate` có thể mang thông tin vendor-specific. OpenTelemetry SDK/instrumentation thường xử lý propagation nếu được cấu hình đúng. Với message queue, context cần được inject vào message metadata/headers và extract ở consumer.

Ví dụ đường đi:

```text
Client
  -> API Gateway
      -> orders-api (trace 4bf9...)
          -> inventory-service
          -> payment-service
          -> publish OrderCreated message
              -> order-worker (consumer span)
```

Nếu context bị mất ở gateway hoặc queue, trace có thể tách thành nhiều trace không liên kết. Hãy kiểm tra cả HTTP propagation và messaging instrumentation. Không tự tạo trace ID mới ở mỗi service khi đã có context hợp lệ từ upstream.

### 3.4. Baggage không phải nơi chứa dữ liệu tùy ý

Baggage có thể truyền metadata xuyên service, nhưng không nên dùng để gửi email, user ID thô, token, dữ liệu thanh toán hoặc payload lớn. Baggage có thể được forward tới nhiều dependency và hệ thống log. Chỉ truyền thuộc tính ít nhạy cảm, kích thước nhỏ, có allowlist và kiểm soát propagation.

### 3.5. Đồng bộ thời gian

Trace dựa trên timestamp của các process khác nhau. Clock skew có thể khiến span con có vẻ bắt đầu trước span cha hoặc thời lượng tính toán sai. Đồng bộ clock trên node/container host bằng cơ chế thời gian của hạ tầng; ưu tiên quan hệ span và duration do SDK đo bằng clock phù hợp. Không suy luận thứ tự nhân quả chỉ từ timestamp log nếu clock giữa máy không đáng tin.

## 4. Instrumentation với OpenTelemetry

### 4.1. Instrument các ranh giới quan trọng

Ít nhất nên có span cho:

- HTTP server request và client call.
- Database query/transaction ở mức operation phù hợp.
- Cache get/set và hit/miss nếu có ích.
- Queue publish, receive, process và ack.
- External API call.
- Các bước nghiệp vụ dài hoặc có thể lỗi độc lập.

Không tạo span cho mọi hàm nhỏ hoặc mỗi vòng lặp. Instrument quá chi tiết làm trace lớn, tăng chi phí export và khiến người xem khó tìm span quan trọng. Bắt đầu từ service boundary, dependency và business operation có ý nghĩa.

### 4.2. Span attributes có ích

Attributes giúp lọc trace theo:

- `service.version`, `deployment.environment.name`.
- HTTP method, route template, status code.
- Database system/operation, không ghi raw query có dữ liệu nhạy cảm.
- Messaging system, destination/topic và operation.
- Error type, retry count, feature variant hoặc release ID khi cần.
- Region, availability zone hoặc cluster theo mức cardinality cho phép.

Không gắn order ID, email, user ID, session ID hoặc trace ID làm label metric có cardinality cao. Những giá trị định danh từng request phù hợp hơn với log/trace có kiểm soát.

### 4.3. Ghi exception đúng cách

Khi operation thất bại:

- Đánh dấu span status là error theo semantics của instrumentation.
- Ghi exception type và message đã được làm sạch.
- Ghi error code và dependency liên quan.
- Ghi retry/timeout nếu đó là một phần quan trọng của hành vi.
- Giữ nguyên trace context để nối với upstream/downstream.

Không bắt exception rồi bỏ qua chỉ để trả span thành công. Ngược lại, không đánh dấu mọi HTTP 4xx là lỗi hệ thống; một số 4xx là kết quả nghiệp vụ bình thường. Phân loại theo service contract và instrumentation policy.

### 4.4. Ví dụ tạo span thủ công

Pseudocode Python minh họa ý tưởng:

```python
from opentelemetry import trace

tracer = trace.get_tracer("orders-api")

def reserve_inventory(order):
    with tracer.start_as_current_span("inventory.reserve") as span:
        span.set_attribute("order.item_count", len(order.items))
        try:
            result = inventory_client.reserve(order.items)
            span.set_attribute("inventory.result", "success")
            return result
        except TimeoutError as exc:
            span.set_attribute("error.type", "DependencyTimeout")
            span.record_exception(exc)
            span.set_status(trace.Status(trace.StatusCode.ERROR))
            raise
```

Đây là ví dụ minh họa; import/API có thể khác theo phiên bản OpenTelemetry Python. Không đưa order ID, customer data hoặc payload vào span attribute nếu không có nhu cầu và chính sách bảo vệ phù hợp. Auto-instrumentation nên được ưu tiên cho HTTP/database phổ biến; manual span dùng cho bước nghiệp vụ mà auto-instrumentation không nhìn thấy.

## 5. Phân tích lỗi chỉ xuất hiện ở phiên bản mới

### 5.1. Bắt đầu từ một dấu hiệu có thể đo

Các dấu hiệu thường gặp:

- Error rate của version mới cao hơn Stable.
- p95/p99 latency tăng sau khi rollout.
- Một loại exception chỉ xuất hiện trong image mới.
- Queue redelivery/dead-letter tăng ở worker version mới.
- Một route hoặc tenant cụ thể có tỷ lệ lỗi cao.
- Dependency call từ version mới có timeout/retry nhiều hơn.
- Pod mới restart hoặc readiness thất bại trong cùng thời điểm.

Chọn một dấu hiệu, khoảng thời gian và phạm vi rõ. Tránh tìm kiếm chung chung toàn bộ log production vì kết quả quá rộng và dễ nhiễu.

### 5.2. Xác định phiên bản thực sự xử lý request

Đừng chỉ lọc theo tên Deployment hoặc image tag được mong đợi. Kiểm tra telemetry của chính request/span và đối chiếu với Pod UID, image digest, rollout revision. Có thể có:

- Pod cũ vẫn nhận traffic do endpoint chưa được cập nhật.
- Pod mới chạy image cũ vì tag bị tái sử dụng.
- Một số Pod nhận config/feature flag khác.
- Worker xử lý message được tạo bởi producer version khác.
- Sidecar/gateway có version độc lập với application container.

Version trong telemetry phải được inject từ artifact/build metadata hoặc runtime environment đáng tin cậy. Đối chiếu với trạng thái cluster để tránh gắn nhầm lỗi cho release.

### 5.3. So sánh Stable và Candidate trên cùng điều kiện

Khi có thể, so sánh cùng:

- Route và HTTP method.
- Client version và request type.
- Region/zone và time window.
- Tenant tier hoặc cohort đã được phép phân tích.
- Payload size, số item và dependency mix.
- Feature flag state và experiment variant.

Nếu v2 nhận nhiều request phức tạp hơn v1, error rate thô có thể cao hơn dù code không có regression. Dùng phân đoạn và trace để kiểm tra traffic mix. Với Canary, ghi cả backend version và feature variant vì chúng là hai chiều độc lập.

### 5.4. Xác định thời điểm regression bắt đầu

Đặt deployment event trên timeline của error rate, latency, restart và dependency health. So sánh:

1. Trước rollout: baseline Stable.
2. Sau khi Pod mới Ready nhưng chưa nhận traffic.
3. Sau khi mở traffic/Canary.
4. Sau mỗi lần tăng weight hoặc bật feature flag.
5. Sau rollback hoặc giảm traffic.

Nếu lỗi bắt đầu trước khi version mới nhận traffic, cần kiểm tra config, migration hoặc dependency thay đổi cùng đợt. Nếu lỗi chỉ xuất hiện khi mở feature flag, nghi ngờ behavior path hơn là binary version đơn thuần.

## 6. Phân tích trace từng bước

### 6.1. Đọc trace waterfall

Một trace thường hiển thị span theo timeline. Khi điều tra:

1. Tìm root span của request lỗi hoặc chậm.
2. Xem status, duration và attributes của từng span con.
3. Xác định span đầu tiên có error hoặc thời lượng bất thường.
4. Mở span cha để hiểu caller và span con để xem dependency.
5. So sánh với trace thành công cùng route/payload class ở Stable.
6. Nối trace ID sang log để xem exception, retry và business event.

Span dài nhất chưa chắc là root cause. Ví dụ span HTTP tới inventory mất 2 giây vì service inventory đang chờ database; cần mở trace downstream hoặc log của inventory để tìm bước thực sự chậm.

### 6.2. Parent-child và thời gian chồng lấp

Các span con có thể chạy song song. Không cộng tất cả duration của span con để suy ra request latency vì chúng có thể overlap. Xem critical path: chuỗi span phụ thuộc lẫn nhau quyết định thời gian hoàn tất. Một span có duration ngắn nhưng lỗi sớm có thể khiến toàn bộ request fail; một span dài có thể chạy nền không nằm trên critical path.

### 6.3. Phân biệt lỗi gốc và lỗi lan truyền

Ví dụ trace:

```text
POST /orders                         1,450 ms  ERROR
  orders-api.validate                 12 ms    OK
  orders-api.reserve-inventory      1,210 ms  ERROR
    inventory-service POST /reserve 1,180 ms  ERROR
      inventory-db SELECT            1,160 ms  ERROR
  orders-api.publish-event            15 ms    SKIPPED
```

Ở đây, lỗi thấy tại `orders-api` có thể là hậu quả của truy vấn database trong inventory-service. Cần kiểm tra database error code, lock wait, query plan và phiên bản inventory-service. Đừng chỉ sửa caller để tăng timeout nếu nguyên nhân là query regression ở downstream.

### 6.4. Retry có thể che giấu hoặc khuếch đại lỗi

Trace có thể cho thấy một request thành công sau ba lần retry. Nếu chỉ nhìn status cuối, error rate có vẻ bình thường nhưng latency và tải downstream đã tăng. Ghi retry count, attempt span và outcome từng attempt. Nếu version mới retry nhiều hơn, kiểm tra timeout, retry policy, idempotency và lỗi gốc.

### 6.5. Async boundary và queue

Trace qua queue thường kết thúc ở producer và bắt đầu ở consumer. Để nối hai phần:

- Inject trace context vào message headers/metadata.
- Extract context khi consumer nhận message.
- Ghi message/task ID ở log, không nhất thiết làm metric label.
- Ghi producer version và consumer version riêng.
- Theo dõi queue age, retry, dead-letter và processing duration.

Một message do producer v2 tạo có thể được worker v1 xử lý. Khi lỗi chỉ xuất hiện ở worker mới, cần biết payload được tạo bởi version nào; khi lỗi do schema mới, cần phân tích cả hai phía.

## 7. Truy vấn logs, traces và metrics

### 7.1. Tìm log lỗi của version mới

Truy vấn dưới đây là pseudocode, cú pháp thực tế phụ thuộc Loki, Elasticsearch, OpenSearch, Splunk, Datadog hoặc hệ thống log khác:

```text
service.name = "orders-api"
AND service.version = "2.8.1"
AND severity >= ERROR
AND timestamp BETWEEN rollout_start AND now()
```

Sau đó nhóm theo `error.type`, `event.name`, `route`, `dependency.name` và `release.id`. Xem mẫu log đại diện, không chỉ đếm message. Kiểm tra cả log warning/retry ngay trước lỗi cuối cùng.

### 7.2. Tìm log theo trace ID

```text
trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
ORDER BY timestamp ASC
```

Đối chiếu span ID để xác định log nào thuộc span gây lỗi. Nếu log không có trace ID, kiểm tra instrumentation hoặc context propagation ở service đó.

### 7.3. So sánh error rate theo version

Ví dụ PromQL minh họa với metric HTTP server request có label `service_version` và `http_route`:

```promql
sum by (service_version) (
  rate(http_server_requests_total{service_name="orders-api",status=~"5.."}[5m])
)
/
sum by (service_version) (
  rate(http_server_requests_total{service_name="orders-api"}[5m])
)
```

Metric name/label thực tế phụ thuộc instrumentation và exporter. Nếu dùng OpenTelemetry Prometheus exporter, tên metric có thể được chuyển đổi. Đừng sao chép truy vấn mà chưa xác minh schema metric.

### 7.4. So sánh latency phân vị

Với histogram Prometheus có bucket `http_server_duration_seconds_bucket`, có thể tính p95 theo version:

```promql
histogram_quantile(
  0.95,
  sum by (le, service_version) (
    rate(http_server_duration_seconds_bucket{service_name="orders-api"}[5m])
  )
)
```

Đảm bảo histogram có đủ bucket và phân bố theo version. p95/p99 từ mẫu quá ít có thể dao động mạnh; hiển thị request count cùng percentile để tránh đọc sai.

### 7.5. Tránh cardinality explosion

Version, service, environment, route template và region thường là chiều phân đoạn hữu ích. Các giá trị gần như duy nhất cho mỗi request như trace ID, user ID, order ID, raw URL có ID động hoặc exception message không nên làm metric label. Cardinality cao làm tăng memory, storage, query cost và có thể khiến metrics pipeline mất ổn định.

Đối với route, dùng template `/orders/{order_id}` thay vì URL thực `/orders/123456`. Với tenant, chỉ dùng tier/segment hữu hạn đã được duyệt thay vì tenant ID tùy ý làm label.

## 8. Sampling và giữ lại bằng chứng lỗi

### 8.1. Head sampling

Head sampling quyết định lấy trace ở đầu request, trước khi biết kết quả cuối. Cách này tiết kiệm tài nguyên và phân phối đều, nhưng có thể bỏ mất trace lỗi hiếm nếu sampling rate thấp.

### 8.2. Tail sampling

Tail sampling quyết định sau khi đã quan sát trace hoặc một phần trace, có thể ưu tiên giữ:

- Trace có span status error.
- Trace vượt latency threshold.
- Trace có thuộc tính version mới hoặc route quan trọng.
- Trace chứa sự kiện retry/timeout cần điều tra.

Tail sampling cần buffer và năng lực xử lý tập trung; nếu collector thiếu tài nguyên hoặc trace không đến đủ trong thời gian chờ, vẫn có thể mất trace. Cấu hình cần cân nhắc memory, latency, routing và failure mode của collector.

### 8.3. Sampling theo version trong đợt phát hành

Trong rollout có rủi ro cao, có thể tăng sampling tạm thời cho candidate version hoặc route mới, trong khi Stable giữ tỷ lệ bình thường. Ghi lại sampling policy và thời điểm thay đổi để khi so sánh không hiểu nhầm số trace được giữ là tỷ lệ request thật.

Không dùng số lượng trace đã lưu làm mẫu số của error rate nếu sampling khác nhau giữa các version. Error rate nên tính từ metrics/request counter không sample; trace dùng để điều tra chi tiết.

### 8.4. Bảo vệ dữ liệu và chi phí

Trace/log có thể chứa URL, query parameter, exception message hoặc attribute nhạy cảm. Áp dụng redaction, allowlist attribute, quyền truy cập, retention và encryption. Chỉ tăng sampling trong phạm vi cần thiết và có thời hạn; không bật capture toàn bộ payload production chỉ để debug nếu không có kiểm soát dữ liệu phù hợp.

## 9. Correlate telemetry với Kubernetes rollout

### 9.1. Xác minh Pod và image đang chạy

Các lệnh tham khảo:

```bash
kubectl -n production get pods -l app=orders-api \
  -o custom-columns=NAME:.metadata.name,READY:.status.containerStatuses[0].ready,IMAGE:.spec.containers[0].image

kubectl -n production rollout history deployment/orders-api
kubectl -n production rollout status deployment/orders-api
kubectl -n production get rs -l app=orders-api
```

Các lệnh giúp xem Pod, image, ReplicaSet và revision. Để xác minh artifact chính xác, xem image digest trong `status.containerStatuses[].imageID`; image tag không đủ nếu registry cho phép ghi đè tag.

### 9.2. Đối chiếu log với Pod lifecycle

Kiểm tra:

- Pod creation time và deletion time.
- Container restart count và last termination reason.
- Readiness/liveness/startup probe events.
- Image ID, node, namespace và labels.
- ConfigMap/Secret revision hoặc checksum được inject vào Pod metadata nếu policy cho phép.
- Deployment revision và rollout event.

Không ghi secret value vào annotation hoặc log. Nếu cần xác định config, dùng version/checksum không chứa nội dung bí mật.

### 9.3. Correlate theo rollout stage

Với Canary, lưu traffic weight và version nhận request. Với Blue-Green, ghi slot `blue`/`green` cùng backend version. Với Rolling Update, theo dõi tỷ lệ request đi tới từng ReplicaSet. Với Recreate, đánh dấu khoảng thời gian không có Pod Ready và thời điểm phiên bản mới bắt đầu nhận traffic.

Một deployment event nên có release ID và thời gian UTC. Khi hệ thống nhiều cluster/region, ghi cluster/region để phân biệt candidate ở một vùng với Stable ở vùng khác.

## 10. Phân tích theo deployment strategy

### 10.1. Rolling Update

Trong Rolling Update, Pod cũ và mới có thể cùng nhận traffic. Phân tích:

- Error rate/latency theo `service.version` hoặc image digest.
- Số request và traffic share của mỗi version.
- Có lỗi chỉ xuất hiện khi request chuyển giữa hai version hoặc khi schema dùng chung thay đổi không?
- Pod mới có readiness/restart khác thường không?
- Downstream có nhận payload/enum mới từ v2 mà chưa hỗ trợ không?

Không gộp toàn bộ Pod vào một metric trung bình; lỗi ở 1/10 Pod mới có thể bị che bởi 9 Pod cũ.

### 10.2. Blue-Green

Blue và Green có thể chạy song song. Gắn slot và version vào telemetry để so sánh trước và sau cutover. Kiểm tra Green ở trạng thái nhận traffic thật, không chỉ synthetic health check. Nếu rollback về Blue, xác minh Blue còn tương thích với dữ liệu, event và config mà Green đã tạo.

### 10.3. Canary

Canary cần theo dõi traffic share thực tế cùng error rate và latency. Một tỷ lệ 5% được cấu hình không bảo đảm 5% request thực tế nếu routing theo connection, session affinity hoặc cohort. Phân tích theo route, tenant tier, region và client version để phát hiện lỗi chỉ ảnh hưởng nhóm nhỏ.

Nếu Canary nhận ít request, trace sample có thể không đủ để đại diện. Kết hợp metrics không sample, log có cấu trúc và sampling tăng tạm thời cho candidate.

### 10.4. Recreate

Recreate có thể tạo khoảng dừng khi Pod cũ bị thu hồi trước khi Pod mới Ready. So sánh telemetry trước/sau theo deployment event, kiểm tra startup duration, health probes, migration và thời điểm traffic quay lại. Nếu lỗi xuất hiện ngay khi version mới khởi động, kiểm tra config/secret/schema trước khi kết luận request logic sai.

## 11. Phân biệt regression do code mới và yếu tố khác

### 11.1. Traffic mix thay đổi

Candidate có thể nhận nhiều request nặng hơn do routing, tenant selection hoặc thời điểm trong ngày. So sánh raw error rate có thể gây kết luận sai. Phân đoạn theo route, payload size bucket, client version, region và tenant tier; so sánh trên cùng nhóm request khi có thể.

### 11.2. Dependency chung suy giảm

Nếu Stable và Candidate cùng lỗi ở cùng thời điểm và trace cho thấy cùng dependency timeout, nguyên nhân có thể nằm ở dependency. Tuy nhiên, Candidate có thể tạo query nặng hơn khiến dependency chỉ quá tải khi nhận traffic từ version mới. So sánh số lượng call, query duration, payload và concurrency của từng version.

### 11.3. Config hoặc feature flag khác nhau

Một release thường đi kèm config/flag change. Ghi flag key, variant và config revision vào telemetry ở mức cho phép. Nếu version mới chỉ lỗi khi flag ON, hãy kiểm tra feature path, targeting rule và giá trị config. Đừng gắn mọi lỗi sau deployment cho binary mới nếu có nhiều thay đổi cùng thời điểm.

### 11.4. Database migration và schema

Trace có thể cho thấy query mới chậm hoặc lỗi unknown column/constraint. Correlate migration ID, schema revision, query latency và application version. Một migration chạy trước khi toàn bộ Pod cũ được thu hồi có thể tạo lỗi chỉ ở một version hoặc chỉ trên một số request.

### 11.5. Client version và compatibility

Server mới có thể nhận payload từ client cũ hoặc trả enum/field mới cho client cũ. Ghi `client.version` hoặc client platform/version đã được xác thực; không tin header client tự khai báo nếu dùng cho quyết định bảo mật. Phân tích parse error, validation error và response handling theo client version.

## 12. Quy trình điều tra sự cố sau phát hành

### 12.1. Quy trình từng bước

1. **Khoanh vùng alert:** service, route, region, thời điểm và loại lỗi.
2. **Xác minh release:** version, image digest, rollout revision, config/flag và traffic share.
3. **So sánh Stable/Candidate:** error rate, latency, request count và saturation.
4. **Chọn trace đại diện:** trace lỗi, trace chậm và trace thành công tương tự.
5. **Tìm span bất thường:** span đầu tiên có error/latency khác thường và dependency liên quan.
6. **Nối log:** tìm trace ID/span ID, error code, retry và business event.
7. **Kiểm tra yếu tố gây nhiễu:** traffic mix, client version, config, migration, dependency và region.
8. **Đưa ra giả thuyết:** nêu bằng chứng ủng hộ và bằng chứng có thể bác bỏ.
9. **Containment:** giảm Canary, tắt feature flag, pause rollout hoặc rollback theo mức độ ảnh hưởng.
10. **Xác minh:** theo dõi metrics/traces sau hành động và xác nhận lỗi giảm.
11. **Ghi nhận:** lưu timeline, release ID, trace/log links, quyết định và action item.

### 12.2. Chọn trace đại diện

Đừng chỉ chọn trace chậm nhất. Chọn ít nhất:

- Một trace lỗi điển hình ở Candidate.
- Một trace thành công ở Candidate cùng route/điều kiện.
- Một trace thành công ở Stable tương tự.
- Nếu có, một trace lỗi ở Stable để xem dependency hoặc lỗi nền.

So sánh span tree, attributes, event và call count. Nếu Candidate có một span thêm, query khác hoặc retry nhiều hơn, đây là manh mối cần kiểm tra.

### 12.3. Viết giả thuyết có thể kiểm chứng

Ví dụ:

> Từ khi release `2.8.1` nhận 10% traffic, `POST /orders` ở Candidate có timeout tăng. Trace lỗi cho thấy `inventory.reserve` chiếm 1,2 giây và downstream DB query có lock wait. Stable cùng route không có query này. Giả thuyết: nhánh code mới bổ sung truy vấn tồn kho theo từng item, làm tăng số query và contention.

Kiểm chứng bằng query count, DB span, log query fingerprint và trace thành công. Nếu query count không tăng hoặc Stable cũng có lock wait cùng thời điểm, cần điều chỉnh giả thuyết.

## 13. Ví dụ thực tế: lỗi chỉ xuất hiện ở v2

### 13.1. Dấu hiệu ban đầu

Sau khi Canary `orders-api:2.8.1` tăng từ 5% lên 15%, alert báo p95 của `POST /orders` tăng từ 280 ms lên 900 ms và error rate của Candidate đạt 3%. Stable vẫn ở mức dưới 0,3%.

### 13.2. Truy vấn metrics

Nhóm vận hành lọc theo `service.version`, route và region. Request count cho thấy Candidate có đủ traffic để so sánh; lỗi tập trung ở một region và một nhóm tenant có nhiều item trong giỏ.

### 13.3. Mở trace

Trace Candidate cho thấy `inventory.reserve` được gọi một lần cho mỗi item; Stable gọi bulk endpoint một lần. Các span con có latency tăng theo số item. Một số trace kết thúc với timeout từ inventory-service.

### 13.4. Nối log

Log theo trace ID cho thấy v2 bật code path mới khi `inventory.batch_mode=false`. Config revision được triển khai cùng release. Một số Pod Candidate nhận config khác do rollout ConfigMap chưa đồng bộ.

### 13.5. Containment và xác minh

Nhóm phát hành giảm Canary về 0%, giữ nguyên Stable và điều tra config/code. Sau khi sửa thành bulk call và xác minh config checksum đồng nhất, Canary được mở lại ở tỷ lệ thấp. Metrics và trace cho thấy query count/request và p95 trở về gần baseline.

Bài học: version là chiều phân tích cần thiết nhưng chưa đủ; phải gắn cả config revision, feature flag và traffic mix để phân biệt lỗi code với thay đổi cấu hình đi kèm.

## 14. Công cụ và truy vấn tham khảo

### 14.1. Log query

Với hệ thống log dạng SQL-like, truy vấn khái niệm:

```sql
SELECT
  service_version,
  route,
  error_type,
  COUNT(*) AS error_count
FROM application_logs
WHERE service_name = 'orders-api'
  AND severity = 'ERROR'
  AND timestamp >= :rollout_start
GROUP BY service_version, route, error_type
ORDER BY error_count DESC;
```

Tên bảng/cột và cú pháp timestamp phụ thuộc log platform. Nếu log được sample hoặc chỉ ghi lỗi, không dùng `COUNT(*)` làm error rate; cần request denominator từ metrics hoặc access log đầy đủ.

### 14.2. Trace query

Trong trace backend, lọc:

```text
service.name = "orders-api"
AND service.version = "2.8.1"
AND span.status = ERROR
AND http.route = "/v1/orders"
```

Sau đó group theo span name, error type, dependency và region. Lọc trace chậm riêng, ví dụ duration lớn hơn SLO threshold. Cú pháp attribute có thể khác theo backend.

### 14.3. Kubernetes đối chiếu rollout

```bash
kubectl -n production get deployment orders-api -o wide
kubectl -n production get rs -l app=orders-api
kubectl -n production get pods -l app=orders-api -o wide
kubectl -n production describe deployment orders-api
kubectl -n production rollout history deployment/orders-api
```

Đối chiếu Pod labels, ReplicaSet owner, image và events với `service.instance.id` trong telemetry. Nếu có nhiều container trong Pod, xác định log/trace thuộc application container hay sidecar.

## 15. Những lỗi thường gặp khi phân tích telemetry

### 15.1. Version label bị thiếu hoặc sai

Nếu mọi Pod đều ghi `service.version=latest`, không thể phân biệt bản phát hành. Dùng version bất biến từ build metadata và kiểm tra trên Pod thực tế. Nếu version thiếu ở một số service downstream, không kết luận trace đó thuộc candidate chỉ dựa trên root span; ghi rõ ranh giới chưa được xác minh.

### 15.2. Log không có trace ID

Nguyên nhân có thể là logger không lấy current span context, context bị mất qua async task hoặc message queue, hoặc log được ghi trước khi trace được khởi tạo. Tích hợp logging với OpenTelemetry context và kiểm tra propagation ở ranh giới thread/process.

### 15.3. Sampling làm lệch so sánh

Nếu Stable sample 1% nhưng Candidate giữ 100% trace lỗi, số trace lỗi được lưu không thể so sánh trực tiếp. Dùng metrics không sample cho tỷ lệ; ghi sampling policy theo version; nếu cần, áp dụng cùng sampling logic hoặc tail sampling có tiêu chí rõ.

### 15.4. Cardinality quá cao

Đưa `trace_id`, `user_id`, `order_id` hoặc URL có ID vào metric label có thể tạo hàng triệu series. Giữ các ID này trong trace/log; metric dùng dimension hữu hạn như service version, route template, region và error class.

### 15.5. Log timestamp và trace timeline không khớp

Clock skew, buffering hoặc log shipper delay có thể khiến thứ tự log trong kho khác thứ tự sự kiện. Dùng trace span relationship, event timestamp và timestamp ingest riêng nếu có; không dựa duy nhất vào thứ tự hiển thị trong log search.

### 15.6. Ghi quá nhiều dữ liệu nhạy cảm

Raw request/response, authorization header, cookie, token và PII có thể xuất hiện trong exception hoặc span attribute. Áp dụng allowlist, redaction ở SDK/collector và quyền truy cập theo vai trò. Không tăng logging payload production để debug khi chưa có biện pháp bảo vệ.

## 16. Runbook điều tra lỗi chỉ xuất hiện ở phiên bản mới

| Bước | Việc cần làm | Kết quả cần lưu |
| --- | --- | --- |
| 1. Alert triage | Xác định service, route, region, thời điểm và SLO bị ảnh hưởng | Incident ID và phạm vi |
| 2. Release mapping | Xác minh app version, image digest, rollout revision, config/flag | Release ID và artifact identity |
| 3. Version comparison | So sánh request volume, error rate, latency, saturation theo version | Dashboard/query snapshot |
| 4. Trace selection | Chọn trace lỗi, trace chậm và trace đối chứng | Trace IDs và span đáng chú ý |
| 5. Log correlation | Tìm log theo trace/span ID và error code | Log links và event timeline |
| 6. Dependency check | Kiểm tra downstream, DB, queue, cache và region | Dependency metrics và trace child spans |
| 7. Confounder review | Kiểm tra traffic mix, client, config, migration, feature flag | Các yếu tố đã loại trừ/chưa rõ |
| 8. Containment | Giảm traffic, pause rollout, tắt flag hoặc rollback theo policy | Trạng thái trước/sau và actor |
| 9. Verify | So sánh metrics sau hành động, kiểm tra request mới | Bằng chứng lỗi giảm và SLO phục hồi |
| 10. Learn | Ghi root cause, thiếu sót instrumentation và action item | Post-incident record |

### 16.1. Khi nào nên rollback?

Rollback hoặc giảm traffic candidate khi có bằng chứng regression nghiêm trọng, guardrail bị vượt hoặc không thể giới hạn tác động. Không cần chờ xác định toàn bộ root cause mới containment. Tuy nhiên, trước khi rollback code, kiểm tra migration và dữ liệu có tương thích với phiên bản cũ không; nếu không, có thể cần tắt feature flag, forward-fix hoặc giữ traffic ở mức giới hạn trong lúc xử lý.

### 16.2. Xác minh sau rollback

- Candidate không còn nhận traffic ngoài phạm vi đã quyết định.
- Error rate/latency theo version trở về mức chấp nhận được.
- Stable vẫn khỏe và không bị ảnh hưởng bởi dữ liệu/config mới.
- Queue backlog, retry và dead-letter không tiếp tục tăng.
- Không có task/giao dịch đang chạy bị bỏ dở.
- Deployment event và audit log ghi rõ người thực hiện, thời điểm và revision.

## 17. Checklist observability cho mỗi lần phát hành

### Trước release

- [ ] Mỗi service ghi `service.name`, `service.version` và environment.
- [ ] Có image digest, release/deployment ID và rollout revision để đối chiếu.
- [ ] Logs là structured và có trace ID/span ID khi nằm trong request context.
- [ ] HTTP, database, cache, queue và external calls được instrument ở ranh giới quan trọng.
- [ ] Context propagation hoạt động qua gateway, service và message queue.
- [ ] Dashboard so sánh version, route, region và traffic share.
- [ ] Metrics denominator không phụ thuộc trace sampling.
- [ ] Có redaction, access control, retention và cardinality policy.

### Trong rollout

- [ ] Ghi deployment event, traffic weight, flag/config change và migration timeline.
- [ ] Theo dõi error rate, p95/p99, request count và saturation theo version.
- [ ] Giữ trace/log đại diện cho error và slow request của candidate.
- [ ] So sánh cùng route/client/region/traffic class khi có thể.
- [ ] Kiểm tra downstream spans, retry, timeout và queue lag.
- [ ] Dừng tăng traffic nếu telemetry stale hoặc version mapping không đáng tin.

### Sau release hoặc rollback

- [ ] Xác minh lỗi giảm theo đúng version/route.
- [ ] Kiểm tra task, message và side effect chưa hoàn tất.
- [ ] Lưu trace/log links, query, release ID và timeline.
- [ ] Ghi nhận nguyên nhân, yếu tố gây nhiễu và khoảng trống instrumentation.
- [ ] Tạo action item có owner để ngăn tái diễn.

## 18. Bài tập thực hành

### Bài tập 1 — Tìm version gây lỗi

Sau rollout, error rate tổng của `orders-api` tăng từ 0,4% lên 0,8%. Dashboard theo version cho thấy v1 là 0,3%, v2 là 4% nhưng v2 chỉ nhận 10% traffic. Hãy giải thích vì sao metric tổng che khuất regression và nêu dữ liệu cần kiểm tra tiếp.

**Gợi ý:** phân tích riêng theo version, request count, route, region và client version; kiểm tra image digest/rollout revision; mở trace lỗi và trace đối chứng; không dùng số trace sampled làm denominator.

### Bài tập 2 — Đọc trace waterfall

Một trace `POST /orders` có root span 1.500 ms. `orders-api` gọi inventory-service 1.250 ms; inventory-service gọi database 1.200 ms và gặp timeout. Hãy xác định span cần điều tra đầu tiên và dữ liệu bổ sung cần lấy.

**Gợi ý:** mở span database và log theo trace ID; xem query fingerprint, lock wait, connection pool, DB version và các trace Stable cùng route. Inventory span dài là dấu hiệu, chưa chắc root cause.

### Bài tập 3 — Phân biệt code và config

Chỉ một nửa Pod Candidate lỗi. Tất cả cùng `service.version=2.8.1` nhưng lỗi tập trung ở Pod có `config.revision=17`; Pod còn lại dùng revision 16. Hãy lập giả thuyết và kế hoạch xác minh.

**Gợi ý:** so sánh config diff đã được phê duyệt, flag state, trace attributes và request path. Kiểm tra rollout ConfigMap/secret revision; không kết luận binary mới gây lỗi nếu config thay đổi không đồng nhất.

### Bài tập 4 — Sampling làm sai kết luận

Stable giữ 1% trace ngẫu nhiên; Candidate giữ 100% trace có lỗi và 5% trace thành công. Có thể so sánh số trace lỗi lưu trong hai version để tính error rate không?

**Gợi ý:** không. Sampling khác nhau và phụ thuộc kết quả. Dùng request/error metrics không sample làm denominator; ghi sampling policy và dùng trace để phân tích nguyên nhân.

### Bài tập 5 — Quyết định containment

Canary 5% có lỗi payment timeout tăng gấp 10 lần; trace cho thấy candidate retry ba lần tới payment provider, Stable chỉ gọi một lần. Root cause chưa xác định hoàn toàn. Hãy đề xuất hành động và các bước xác minh sau đó.

**Gợi ý:** dừng tăng hoặc đưa Canary về 0 theo safety policy, bảo vệ idempotency và đối soát payment attempt; lưu trace/log, so sánh retry policy/config và dependency health. Sau khi sửa, chạy test và mở lại với tỷ lệ nhỏ, theo dõi error/latency theo version.

## Ghi nhớ

- Metrics phát hiện xu hướng; traces cho thấy đường đi và span bất thường; logs cung cấp sự kiện và ngữ cảnh.
- Gắn version, image digest, release ID, environment và instance metadata nhất quán vào telemetry.
- Dùng trace ID/span ID để nối log với trace; truyền context qua HTTP và queue.
- So sánh Stable/Candidate trên cùng route, traffic class, client, region và feature/config state.
- Span dài nhất chưa chắc là root cause; tìm span đầu tiên bất thường và theo critical path.
- Error rate phải dùng request metrics không sample; sampling khác nhau làm số trace lưu không thể so sánh trực tiếp.
- Tránh cardinality cao và không ghi secret, token, raw payload hoặc PII vào log/trace.
- Correlate deployment event với metrics, trace, Pod/image digest và config revision.
- Có thể containment trước khi biết hết root cause; rollback phải kiểm tra migration, dữ liệu và side effect.
- Sau rollback, xác minh theo version và lưu bằng chứng để cải thiện instrumentation và quy trình phát hành.
