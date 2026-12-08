# Tạo luồng từ dashboard tổng quan đến log và trace của một yêu cầu lỗi

> **Chương:** Thực hành tổng hợp  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Bài thực hành nối các tín hiệu metrics → logs → traces để điều tra một yêu cầu lỗi từ góc nhìn tổng quan tới request cụ thể.

## 1. Mục tiêu thực hành

Sau bài học, người học có thể:

1. Giải thích vai trò của metrics, logs và traces trong cuộc điều tra sự cố.
2. Xây dựng dashboard tổng quan cho một service với request rate, error ratio và latency.
3. Dùng PromQL để nhận diện service có tỷ lệ lỗi tăng và thu hẹp time range.
4. Phân biệt drill-down theo service/time với liên kết tới trace cụ thể qua exemplar.
5. Xác định hợp đồng correlation giữa ứng dụng, OpenTelemetry, log pipeline, Prometheus, Loki và Tempo.
6. Tạo log có trace_id/span_id và thuộc tính service/environment nhất quán.
7. Truy vấn logs trong Loki theo service, environment, thời gian và trace ID.
8. Dùng Grafana derived fields hoặc data links để chuyển từ log sang trace trong Tempo.
9. Cấu hình liên kết từ trace sang logs bằng Trace to logs khi datasource/version hỗ trợ.
10. Giữ service, environment, time range và tenant context qua các bước điều tra.
11. Phân biệt trace ID với metric labels và tránh đưa trace ID thành Prometheus label có cardinality cao.
12. Kiểm tra quyền truy cập, tenant isolation và dữ liệu nhạy cảm trong toàn bộ luồng.
13. Đo thời gian từ overview tới trace, kiểm tra query errors và xác nhận kết quả bằng evidence.
14. Hoàn thành lab end-to-end với một lỗi mẫu, báo cáo nguyên nhân và đề xuất hành động.

**Kết quả cần đạt:** Từ một panel báo error ratio tăng, người trực xác định service và khoảng thời gian, tìm log của request lỗi, mở trace tương ứng và chỉ ra span/operation chậm hoặc thất bại.

## 2. Bối cảnh sự cố mẫu

Một hệ thống checkout có các service gateway, checkout, payment, inventory và database. Gateway nhận HTTP request; checkout điều phối; payment gọi cổng thanh toán; inventory giữ hàng; database lưu trạng thái đơn.

Trong một khoảng thời gian, người dùng báo checkout trả lỗi. Dashboard tổng quan cho thấy error ratio tăng và p95 latency cao hơn bình thường. Nhóm trực cần trả lời:

1. Service nào bị ảnh hưởng?
2. Lỗi bắt đầu từ khi nào?
3. Request nào thể hiện lỗi?
4. Log có nội dung gì và có cùng trace ID không?
5. Trace cho thấy span nào chậm hoặc thất bại?
6. Lỗi bắt nguồn ở checkout, payment, inventory hay dependency khác?

~~~mermaid
flowchart TD
    A["Dashboard overview: error ratio tăng"] --> B["Chọn service + time range"]
    B --> C["Service detail / exemplar"]
    C --> D["Loki: lọc log theo service và trace_id"]
    D --> E["Mở trace trong Tempo"]
    E --> F["Phân tích spans và dependency"]
    F --> G["Kết luận nguyên nhân + evidence"]
~~~

### 2.1. Ba tín hiệu trả lời ba câu hỏi

| Tín hiệu | Trả lời | Không tự trả lời đầy đủ |
|---|---|---|
| Metrics | Vấn đề phổ biến tới mức nào, bắt đầu lúc nào, service nào bị ảnh hưởng? | Request cụ thể đã xảy ra điều gì |
| Logs | Ứng dụng ghi nhận sự kiện/lỗi nào, với context nào? | Toàn bộ thứ tự và thời lượng các spans |
| Traces | Request đi qua service/dependency nào, span nào lỗi/chậm? | Tần suất và tỷ lệ của toàn hệ thống |

Khi kết hợp, ba tín hiệu tạo thành hành trình điều tra. Không nên dùng một tín hiệu thay thế hoàn toàn hai tín hiệu còn lại.

## 3. Kiến trúc và luồng dữ liệu

~~~mermaid
flowchart LR
    U["Client / Load generator"] --> G["Gateway"]
    G --> C["Checkout"]
    C --> P["Payment"]
    C --> I["Inventory"]
    P --> DB["Database / payment dependency"]
    I --> DB
    G -. "metrics" .-> PR["Prometheus"]
    C -. "metrics" .-> PR
    P -. "metrics" .-> PR
    I -. "metrics" .-> PR
    G -. "logs" .-> LK["Loki"]
    C -. "logs" .-> LK
    P -. "logs" .-> LK
    I -. "logs" .-> LK
    G -. "traces" .-> OT["OTel Collector"]
    C -. "traces" .-> OT
    P -. "traces" .-> OT
    I -. "traces" .-> OT
    OT --> TM["Tempo"]
    PR --> GF["Grafana"]
    LK --> GF
    TM --> GF
~~~

### 3.1. Thành phần

- Ứng dụng instrument metrics, logs và traces.
- Prometheus scrape metrics.
- Loki nhận logs có structured fields.
- OpenTelemetry Collector hoặc pipeline tương đương nhận traces và gửi tới Tempo.
- Grafana có ba datasources được cấu hình đúng UID.
- Dashboard cung cấp panels, variables, data links và Explore workflow.

### 3.2. Vai trò của Grafana

Grafana là điểm điều phối hiển thị và điều tra. Grafana không tự tạo trace ID đúng nếu ứng dụng không propagate context; không thể khôi phục log đã bị pipeline loại bỏ; và không thể liên kết tín hiệu nếu schema/attributes không nhất quán.

### 3.3. Dùng UID ổn định

| Datasource | Ví dụ UID trong lab | Vai trò |
|---|---|---|
| Prometheus | prometheus | Metrics và exemplars |
| Loki | loki | Structured logs |
| Tempo | tempo | Trace search/detail |

Tên hiển thị không thay thế UID trong provisioning hoặc links. Dùng UID thực tế của môi trường.

## 4. Hợp đồng correlation phải thống nhất

Luồng metrics → logs → traces chỉ hoạt động nếu các hệ thống đồng ý về danh tính service, môi trường và trace context.

| Trường | Metrics | Logs | Traces |
|---|---|---|---|
| service | Label có cardinality kiểm soát | Structured field/label phù hợp | Resource attribute service.name |
| environment | Label theo môi trường | Field/label | Resource attribute |
| region | Label nếu cardinality hợp lý | Field/label | Resource attribute |
| trace_id | Exemplar hoặc trace context, không phải label thường | Structured field | Trace identity |
| span_id | Thường không phải metric label | Structured field | Span identity |
| route/operation | Route template có giới hạn | Field | Span name/attribute |
| status | Status class/code có giới hạn | Field | Span status/status code |
| timestamp | Sample timestamp | Event timestamp | Span start/end |

Tên trường cụ thể có thể khác do instrumentation, collector processors và log format. Chọn schema chuẩn cho tổ chức và mapping tường minh giữa các nguồn.

### 4.1. Không đưa trace_id vào Prometheus labels

Mỗi request có thể có trace ID riêng. Nếu dùng trace_id làm label thông thường của metric, cardinality tăng gần theo số request và có thể làm Prometheus tốn bộ nhớ/CPU nghiêm trọng.

Dùng exemplars để gắn một số quan sát metric với trace ID nếu instrumentation, exporter, Prometheus và Grafana datasource hỗ trợ. Nếu không có exemplars, dùng service/time/route để drill-down logs hoặc trace search.

### 4.2. Trace ID phải cùng một request context

Gateway và downstream services cần propagate trace context theo chuẩn đang dùng, thường là W3C Trace Context. Không tự tạo trace ID mới tại mỗi service nếu muốn có distributed trace xuyên suốt.

### 4.3. Log cần ghi trace context

Log record nên có trace_id và span_id khi có active span. Giữ trace ID ở dạng string; không biến thành number. Trace ID thường là chuỗi hex cố định, span ID có độ dài khác.

### 4.4. Service naming phải nhất quán

Nếu metrics dùng checkout-api, logs dùng checkout và traces dùng checkout-service, dashboard cần mapping rõ hoặc chuẩn hóa producer. Không dựa vào display title để đoán tên resource.

## 5. Instrumentation: tạo metrics, logs và traces có thể liên kết

### 5.1. Metrics

Ứng dụng cần phát các metric đủ trả lời câu hỏi overview:

- Request count theo service/status;
- Request duration histogram;
- Dependency request/error metrics;
- Queue/database metrics nếu liên quan.

Metric names và labels phải được xác minh từ exporter thực tế. Tên minh họa trong bài không khẳng định có sẵn trong mọi ứng dụng.

### 5.2. Logs dạng cấu trúc

Ví dụ log JSON cho một request lỗi:

~~~json
{
  "timestamp": "2026-12-08T09:15:32.418Z",
  "level": "error",
  "service_name": "checkout",
  "environment": "prod",
  "region": "ap-southeast-1",
  "message": "payment authorization failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "http_route": "/orders/{orderId}/checkout",
  "http_status_code": 502,
  "error_type": "PaymentGatewayTimeout"
}
~~~

Đây là record giả lập. Không đưa email, access token, payment card, raw order payload hoặc secret vào log.

### 5.3. Traces

Một trace ví dụ có thể chứa:

| Span | Service | Duration | Status |
|---|---|---:|---|
| POST /checkout | gateway | 1.8 s | Error |
| checkout.process | checkout | 1.7 s | Error |
| payment.authorize | payment | 1.5 s | Error |
| db.update_order | database | 40 ms | Unset/OK |

Trace giúp thấy payment span chiếm phần lớn thời gian và trả lỗi. Tên span/attributes phải theo schema instrumentation thực.

### 5.4. Timestamps và clock skew

Metrics, logs và traces phải dùng đồng hồ đồng bộ đủ tốt. Clock skew giữa hosts có thể làm logs nằm ngoài trace window hoặc gây hiểu sai thứ tự sự kiện.

### 5.5. Log pipeline không được bỏ correlation fields

Nếu collector/agent parse JSON rồi chỉ giữ message và level, trace_id có thể biến mất. Kiểm tra end-to-end sau parse, relabeling, structured metadata và retention policy.

## 6. Chuẩn bị Grafana datasources

### 6.1. Prometheus datasource

Kiểm tra URL/server access, authentication/TLS, UID ổn định, query timeout/limits, scrape interval mặc định, exemplar support/configuration nếu dùng và quyền truy cập theo organization/tenant.

### 6.2. Loki datasource

Kiểm tra UID ổn định, URL/auth/TLS, tenant header hoặc organization mapping, log labels/structured metadata, derived fields để nhận diện trace ID, query limits và timeout.

### 6.3. Tempo datasource

Kiểm tra UID ổn định, URL/auth/TLS, search API/query support, Trace to logs mapping nếu dùng, service/operation attributes, tenant context và trace retention.

### 6.4. Datasource links

Trong Grafana, datasource UID dùng cho liên kết giữa nguồn. Kiểm tra quyền và mapping thực tế bằng Viewer; Admin test đơn lẻ không đủ.

### 6.5. Version compatibility

Tên menu và cấu trúc provisioning JSON/YAML có thể thay đổi giữa Grafana/plugin versions. Cấu hình trong bài là hướng dẫn khái niệm; xác nhận trường cụ thể trong UI/docs của phiên bản đang chạy.

## 7. Tạo dashboard tổng quan

Tạo dashboard có tên gợi ý: Service Reliability Overview.

Controls ở đầu dashboard:

- environment;
- service;
- region nếu cần;
- time range;
- refresh interval phù hợp với scrape/ingest latency.

### 7.1. Panel 1: Request rate

Ví dụ metric counter có labels service, environment:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="$environment"
  }[5m])
)
~~~

Đây là RPS theo service nếu metric thực sự là counter requests và labels đúng.

### 7.2. Panel 2: Error rate

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="$environment",
    status_code=~"5.."
  }[5m])
)
~~~

### 7.3. Panel 3: Error ratio

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="$environment",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="$environment"
  }[5m])
)
~~~

Đặt unit phù hợp với ratio/percent. Nếu denominator bằng 0, xác định semantics cho No data/undefined; không tự động coi mọi trường hợp là Healthy.

### 7.4. Panel 4: p95 latency

Ví dụ classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="$environment"
    }[5m])
  )
)
~~~

Giữ le khi aggregate buckets. Metric schema có thể khác; native histogram cần query phù hợp.

### 7.5. Panel 5: Availability/freshness

Thêm trạng thái target health hoặc timestamp dữ liệu mới nhất phù hợp nguồn. Một panel không có data phải phân biệt scrape failure, no traffic, query error và zero.

### 7.6. Sắp xếp panels theo câu hỏi

- Hệ thống có khỏe không?
- Service nào có error ratio cao?
- Lỗi có bắt đầu cùng thời điểm với deploy không?
- Service nào cần drill-down?

Đừng bắt đầu bằng hàng chục log panels chạy liên tục.

## 8. Variables và giữ context

### 8.1. Variables tối thiểu

| Variable | Ví dụ | Vai trò |
|---|---|---|
| environment | prod/staging | Scope môi trường |
| service | checkout/payment | Scope service |
| region | ap-southeast-1 | Scope vùng |
| trace_id | Giá trị khi drill-down | Tìm một trace cụ thể |

### 8.2. Query variables

Query variable có thể lấy options từ datasource. Dùng refresh mode phù hợp, tránh query options quá rộng. Kiểm tra multi-value/All interpolation trong Query Inspector.

### 8.3. Default values

Đặt default có phạm vi an toàn và nhẹ. Không chọn All mặc định nếu dashboard có repeated panels hoặc query rộng.

### 8.4. Variable không phải authorization

Người dùng sửa URL hoặc query có thể thay variable. Backend datasource permissions và tenant isolation phải thực thi quyền truy cập.

### 8.5. Giữ context qua dashboard links

Data link nên truyền service, environment, region và from/to. Đường dẫn khái niệm tới dashboard detail:

~~~text
/d/service-detail/service-detail?var-environment=ENVIRONMENT&var-service=SERVICE&from=FROM&to=TO
~~~

Thay placeholders bằng interpolation syntax phù hợp trong Grafana link editor. Xác minh URL được encode đúng và dashboard đích có các variable tương ứng.

## 9. Từ error panel tới service detail

Khi error ratio tăng:

1. Chọn service có tỷ lệ lỗi cao.
2. Thu hẹp time range quanh thời điểm lỗi.
3. Mở dashboard Service Detail.
4. Giữ environment/service/region/time range.
5. So error rate với RPS và p95.
6. Kiểm tra deploy annotations và dependency panels.
7. Chọn một request/trace sample để tiếp tục.

### 9.1. Data link trên service row

Trong Table panel, tạo data link từ field service. Dùng field value và dashboard variables để mở detail dashboard. Cú pháp interpolation phụ thuộc field context và Grafana version.

Các system variables thường có thể dùng trong link editor gồm value hiện tại, from/to và field labels. Chọn từ variable picker của Grafana và xác minh resolved URL thay vì gõ placeholder theo trí nhớ.

### 9.2. Không chuyển toàn bộ label cardinality sang URL

Chỉ truyền fields cần thiết. URL có thể được lưu trong browser history, proxy logs hoặc audit logs. Không truyền secrets hoặc PII.

## 10. Metrics tới traces bằng exemplars

Exemplar là một mẫu liên kết giữa observation metric và trace context. Nó cho phép đi từ biểu đồ tổng hợp tới một trace cụ thể mà không cần thêm trace_id thành metric label thông thường.

~~~mermaid
flowchart LR
    A["Prometheus histogram observation"] --> B["Exemplar with trace ID"]
    B --> C["Grafana time-series panel"]
    C --> D["Exemplar marker"]
    D --> E["Tempo trace detail"]
~~~

### 10.1. Điều kiện cần

- Application instrumentation tạo exemplar gắn trace context;
- Exporter/client library hỗ trợ;
- Prometheus scrape/storage path giữ exemplars;
- Prometheus datasource/Grafana hỗ trợ đọc và hiển thị;
- Exemplar trace ID label mapping đúng;
- Tempo có trace tương ứng và user có quyền xem.

Thiếu bất kỳ mắt xích nào, marker có thể không xuất hiện hoặc link không mở được.

### 10.2. Bật hiển thị exemplars

Trong panel/query options, bật tùy chọn hiển thị exemplars nếu datasource/plugin hỗ trợ. Trong Prometheus datasource, cấu hình mapping trace ID label sang Tempo datasource theo UI/version hiện hành.

Không giả định tên option hoặc JSON provisioning giống nhau ở mọi phiên bản.

### 10.3. Query histogram minh họa

~~~promql
sum by (le) (
  rate(http_request_duration_seconds_bucket{
    service="checkout",
    environment="prod"
  }[5m])
)
~~~

Exemplar thường gắn với observation của histogram/counter instrumented; query và client library phải giữ đường dữ liệu exemplar tương ứng. Không phải mọi điểm output tổng hợp đều có exemplar.

### 10.4. Một exemplar không đại diện mọi lỗi

Exemplars thường là các samples được chọn, không phải bản ghi đầy đủ mọi request. Nếu cần tìm tất cả lỗi, dùng logs/trace search theo service/time/status và sampling policy.

### 10.5. Nếu không có exemplars

Dùng service detail để lọc logs theo service/environment/time, sau đó click trace ID từ log. Hoặc tìm traces theo service/operation/time range trong Tempo. Ghi rõ đây là đường fallback.

## 11. Metrics tới logs bằng service và time range

Không phải mọi hệ thống đều hỗ trợ metrics-to-logs trực tiếp. Một workflow phổ biến là link từ service panel sang dashboard logs hoặc Explore với filters và time range.

### 11.1. Log query theo service

~~~logql
{service_name="checkout", environment="prod"}
~~~

Tên labels phải khớp Loki schema thực tế. Một số môi trường lưu environment trong structured metadata hoặc JSON body thay vì indexed label.

### 11.2. Chỉ lọc lỗi

~~~logql
{service_name="checkout", environment="prod"}
| json
| level="error"
~~~

Dùng parser phù hợp với log format. Nếu log không phải JSON, pipeline phải dùng parser/filters tương ứng.

### 11.3. Data link giữ time range

Link tới Logs dashboard/Explore cần truyền environment, service, region nếu có, from/to và query filters an toàn. Dùng absolute time range từ panel context để log search bao phủ đúng cửa sổ incident.

### 11.4. Không query toàn bộ logs mặc định

Overview dashboard nên hiển thị error counts/top messages nếu cần; raw logs có thể được tải khi người dùng drill-down. Điều này hạn chế scan cost và tránh đưa log payload nhạy cảm lên trang tổng quan.

## 12. Tìm trace ID trong Loki logs

### 12.1. Structured log record

~~~json
{
  "level": "error",
  "service_name": "checkout",
  "environment": "prod",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "payment authorization failed"
}
~~~

### 12.2. LogQL lọc theo trace ID

~~~logql
{service_name="checkout", environment="prod"}
| json
| trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
~~~

Trong thực tế, trace ID được truyền qua variable hoặc data link. Không hardcode ID của một request vào dashboard dùng chung.

### 12.3. Trace ID không nhất thiết là Loki index label

Giữ trace_id dưới dạng structured metadata hoặc field trong log body thường tránh tạo indexed label cardinality cực cao. Chỉ dùng indexed labels cho dimensions có cardinality và query behavior được đánh giá phù hợp.

### 12.4. Kiểm tra pipeline

Mở raw log trong Explore và xác nhận trace_id không bị parse sai, lowercase/uppercase không bị thay đổi ngoài ý, không bị cắt ngắn hoặc loại bỏ.

## 13. Logs sang traces bằng derived fields

Derived fields cho phép Grafana nhận diện một field trong log và tạo liên kết tới datasource trace.

### 13.1. Ý tưởng cấu hình

| Thuộc tính | Ví dụ | Ý nghĩa |
|---|---|---|
| Name | trace_id | Tên field |
| Matcher | Regex/JSON extraction phù hợp | Cách lấy ID |
| Datasource UID | tempo | Nguồn trace đích |
| Display label | View trace | Text hiển thị |

Cấu trúc và tên property trong provisioning thay đổi theo Grafana/plugin versions; dùng datasource editor hoặc schema tài liệu đúng version.

### 13.2. Regex minh họa

Nếu log JSON chứa trường trace_id dạng 32 ký tự hex, matcher có thể trích capture group từ nội dung tương ứng:

~~~regex
"trace_id"\s*:\s*"([0-9a-fA-F]{32})"
~~~

Đây chỉ là ví dụ. Nếu Loki parser đã tạo field trace_id, ưu tiên cấu hình derived field dựa trên field/JSON extraction được hỗ trợ, tránh regex không cần thiết.

### 13.3. Mở trace

Khi Grafana nhận diện trace_id trong log line, người dùng chọn link View trace để mở trace tương ứng trong Tempo. Kiểm tra UID datasource, ID format và tenant context.

### 13.4. Khi link không xuất hiện

- Regex không match log format;
- JSON escaping khác;
- Trace ID bị thiếu;
- Field nằm trong structured metadata thay vì body;
- Datasource UID sai;
- User không có quyền Tempo;
- Trace đã hết retention;
- Plugin/Grafana version không hỗ trợ cấu hình hiện tại.

## 14. Traces sang logs bằng Trace to logs

Tempo datasource có thể cung cấp Trace to logs để mở log query quanh span/trace.

### 14.1. Mapping attributes

| Trace resource/span attribute | Loki label/field |
|---|---|
| service.name | service_name |
| deployment.environment.name | environment |
| cloud.region | region |
| trace_id | trace_id trong structured log |

Tên attributes/labels cần đồng nhất với instrumentation và Loki schema.

### 14.2. Time shifts

Logs có thể được ghi trước/sau span timestamp do buffering, asynchronous processing hoặc clock skew. Trace to logs có thể cấu hình khoảng mở rộng trước/sau span. Chọn window đủ rộng nhưng tránh scan quá lớn.

### 14.3. Filter by trace ID

Nếu log chứa trace_id, bật filter theo trace ID khi mapping hỗ trợ. Nếu không, service + time + span attributes chỉ là filter gần đúng, có thể trả thêm logs khác.

### 14.4. Kiểm tra đường đi hai chiều

- Từ log click sang Tempo trace;
- Trong trace click sang logs quanh span;
- Đối chiếu trace ID và service;
- Kiểm tra time range và tenant;
- Xác nhận không có query toàn bộ tenant.

## 15. TraceQL và phân tích request lỗi

Tempo hỗ trợ tìm traces theo thời gian và attributes thông qua TraceQL hoặc search UI tùy version.

Ví dụ truy vấn khái niệm:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Cú pháp attribute/status có thể khác theo TraceQL version và UI query builder. Xác nhận query trên Tempo target.

### 15.1. Bắt đầu bằng service và duration

Tìm traces checkout có duration cao trong incident window. Sau đó mở trace detail và kiểm tra root span, child spans, start/end times, duration, status, error events, service/resource attributes và parent-child relationship.

### 15.2. Xác định span lỗi

Không chỉ nhìn span dài nhất. Một span dài có thể là downstream wait; lỗi thực có thể xuất hiện ở child span. Đối chiếu status, exception events và log message.

### 15.3. Trace sampling

Nếu head/tail sampling loại trace, trace ID từ log có thể không tồn tại trong Tempo. Đây là giới hạn collection/sampling, không nhất thiết là Grafana link lỗi.

### 15.4. Retention

Trace có thể đã hết retention trong khi logs còn giữ lâu hơn. Thiết kế retention và điều tra theo incident SLA.

## 16. Giữ time range và variables trong suốt hành trình

### 16.1. Time context

Từ overview, chọn một khoảng đủ hẹp quanh incident. Khi mở logs/trace, truyền from/to hoặc dùng span time range hợp lý.

### 16.2. Service context

Giữ service và environment qua links. Nếu trace chuyển sang payment, người dùng vẫn cần biết service ban đầu là checkout và dependency đang được điều tra.

### 16.3. Region/cluster context

Khi logs/traces có nhiều tenants hoặc regions, giữ filter nếu backend hỗ trợ. Không tự mở rộng scope chỉ vì dashboard đích không có variable.

### 16.4. Trace ID variable

Có thể tạo text box variable trace_id để người dùng dán ID và truy vấn log/trace. Cần validate format, escape input và giới hạn quyền truy cập.

### 16.5. Query interpolation

Xác minh interpolation trong Query Inspector. Multi-value, regex escaping, empty selection và All có thể làm query khác mong đợi.

## 17. Data links: thiết kế và kiểm thử

### 17.1. Link từ service table

Một Table row có field service, error ratio và region. Data link có thể mở dashboard detail theo field values và thời gian hiện tại.

### 17.2. Link từ trace ID field

Trong Logs panel, derived field có thể là đường link chuyên dụng; nếu không, tạo data link từ field trace_id khi panel context hỗ trợ.

### 17.3. Link từ exemplar

Nếu exemplar marker có trace ID và mapping đúng, click marker có thể mở trace. Kiểm tra label name chứa ID có khớp cấu hình datasource không.

### 17.4. URL encoding

Service name có thể chứa dấu gạch ngang hoặc ký tự đặc biệt. Dùng interpolation/URL encoding phù hợp, không nối URL bằng string thủ công thiếu escaping.

### 17.5. Không đưa secrets vào URL

Không truyền bearer token, session token, user email hoặc nội dung nhạy cảm. URL có thể được lưu trong browser history, reverse proxy logs và referrer.

### 17.6. Test links như người dùng thật

Test bằng Viewer, không chỉ Editor/Admin. Xác nhận target datasource và dashboard folder được phép.

## 18. Dashboard detail cho service

Tạo dashboard Service Detail với variables environment, service, region và time range.

Panels đề xuất:

1. Request rate và error ratio;
2. p50/p95/p99 latency;
3. Error breakdown theo status/route;
4. Dependency latency/error;
5. Deployment annotations;
6. Logs error summary;
7. Link tới Explore/trace.

### 18.1. Query theo service

~~~promql
sum by (status_code) (
  rate(http_requests_total{
    environment="$environment",
    service="$service"
  }[5m])
)
~~~

### 18.2. Error count theo status

~~~promql
sum by (status_code) (
  rate(http_requests_total{
    environment="$environment",
    service="$service",
    status_code=~"5.."
  }[5m])
)
~~~

### 18.3. Dependency panels

Dùng metrics client request duration/error nếu instrumentation có. Giữ dependency name ở cardinality có kiểm soát.

### 18.4. Không làm detail dashboard thành overview thứ hai

Chỉ thêm dimensions phục vụ quyết định tiếp theo. Nếu panel route/status quá rộng, dùng Top N hoặc link sang query cụ thể.

## 19. Logs dashboard hoặc Explore

### 19.1. Query mặc định

~~~logql
{service_name="$service", environment="$environment"}
| json
| level=~"error|warn"
~~~

Đảm bảo level là JSON field và parser đúng. Nếu level là indexed label, selector phải dùng label thay pipeline filter.

### 19.2. Bảng log cần hiển thị

- Timestamp;
- Level;
- Service;
- Message;
- Trace ID;
- Span ID;
- Route/status;
- Region.

Ẩn payload nhạy cảm và tránh bảng quá rộng.

### 19.3. Lọc theo trace

~~~logql
{service_name="$service", environment="$environment"}
| json
| trace_id="$trace_id"
~~~

Nếu trace_id không nằm trong JSON body, thay bằng filter theo schema thực.

### 19.4. Explore

Explore phù hợp truy vấn ad hoc, mở rộng thời gian và chuyển datasource. Giữ query context khi mở từ dashboard nếu Grafana version/workflow hỗ trợ.

### 19.5. Query limits

Giới hạn time range, log volume và result limit. Một trace ID thường giúp scope hẹp hơn, nhưng service-level search rộng vẫn có thể scan nhiều logs.

## 20. Xử lý trace không tìm thấy

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Link trace mở No data | Trace chưa ingest | Kiểm tra collector/Tempo ingest delay |
| Trace ID sai | Field parse/truncate | So log raw và ID format |
| Trace hết hạn | Retention | Kiểm tra time range/retention |
| Link không xuất hiện | Derived field matcher lỗi | Test regex/field mapping |
| Trace thiếu child spans | Context propagation hoặc sampling | Kiểm tra SDK/collector |
| Search không tìm thấy | Attribute filter sai | Mở trace theo ID nếu có |
| Viewer bị denied | Datasource/RBAC/tenant | Test đúng role |
| Trace mở sai tenant | Context mapping sai | Kiểm tra auth/tenant headers |
| Timestamp lệch | Clock skew/buffering | So event và span times |
| Exemplar không có | Instrumentation/storage/config thiếu | Kiểm tra exemplar pipeline |

### 20.1. Không kết luận ứng dụng không tạo trace

Trace không tìm thấy có thể do sampling, retention, ingest delay, query scope hoặc quyền. Kiểm tra từng lớp trước khi kết luận.

## 21. Bảo mật và quyền truy cập

- Trace ID thường là correlation identifier, không phải credential; tuy nhiên nó có thể giúp truy cập thông tin nội bộ khi kết hợp với datasource permissions.
- Không ghi password, token, payment data hoặc request body nhạy cảm vào logs/traces.
- Prometheus, Loki và Tempo có thể có tenancy/auth model khác nhau; links không được làm mất tenant context.
- Test Viewer, Editor và service account theo quyền tối thiểu.
- Không truyền dữ liệu nhạy cảm trong URL query parameters.
- Kiểm tra browser history, reverse proxy logs và external referrer.
- Variable UI không phải security boundary; backend permissions mới thực thi isolation.

## 22. Performance và trải nghiệm điều tra

### 22.1. Overview nhẹ

Metrics overview thường có query scope nhỏ và refresh định kỳ. Logs/traces detail nên tải khi cần hoặc có panel summary đủ nhẹ.

### 22.2. Không auto-refresh trace search nặng

Trace search và log scans rộng không nhất thiết chạy mỗi 5 giây. Dùng manual refresh hoặc link drill-down nếu câu hỏi yêu cầu.

### 22.3. Giữ query time range hẹp

Từ error spike, chọn time window phù hợp. Nới rộng khi cần context. Đừng mở Loki/Tempo toàn bộ 24 giờ mặc định.

### 22.4. Đo hành trình end-to-end

Ghi time to open overview, time to identify service, time to load logs, time to open trace, number of queries, query duration p95, errors/timeouts và data completeness.

### 22.5. Giảm số bước nhưng không bỏ bằng chứng

Một link tốt giữ context và đưa người dùng tới đúng trace. Người điều tra vẫn phải xác nhận trace ID, service và timestamp.

## 23. Troubleshooting theo từng ranh giới

| Ranh giới | Lỗi thường gặp | Bằng chứng |
|---|---|---|
| App → OTel SDK | Không tạo span/trace ID | App instrumentation diagnostics |
| Service → service | Context không propagate | Parent/child trace relationship |
| App → logs | Log thiếu trace_id | Raw log record |
| App → metrics | Labels không nhất quán | Prometheus series |
| Exporter → Prometheus | Exemplars bị mất | Scrape/exemplar inspection |
| Collector → Tempo | Export failure/sampling | Collector logs/metrics |
| Loki → Grafana | Derived field không match | Loki query + field mapping |
| Tempo → Grafana | Datasource/search config sai | Trace query/permissions |
| Panel → link | Placeholder/UID sai | Resolved URL |
| Viewer → datasource | RBAC/tenant denial | Role-specific test |

### 23.1. Debug từ nguồn đi lên

Khi link không hoạt động, trước hết xác minh trace_id có trong log và trace có trong Tempo. Sau đó mới kiểm tra derived field, datasource mapping và link UI. Tránh sửa dashboard để che mất lỗi instrumentation.

### 23.2. Debug từ destination đi ngược

Nếu trace detail mở được bằng trace ID thủ công nhưng link từ log không mở, lỗi nằm ở extraction/link/context hơn là Tempo ingest.

## 24. Quy trình diễn tập incident

1. Mở Service Reliability Overview.
2. Chọn environment và time range.
3. Xác định service có error ratio tăng.
4. Kiểm tra request rate để biết có traffic hay không.
5. Kiểm tra p95 và deployment annotation.
6. Mở Service Detail theo data link.
7. Thu hẹp khoảng thời gian quanh lỗi.
8. Chọn exemplar nếu có, hoặc mở Logs/Explore.
9. Lọc logs theo service, environment và level.
10. Chọn trace_id của một request lỗi.
11. Mở trace trong Tempo.
12. Kiểm tra root/child spans, status, duration và attributes.
13. Đối chiếu log message với span error event.
14. Ghi nhận dependency hoặc operation gây lỗi.
15. Đề xuất hành động và lưu evidence.

### 24.1. Evidence tối thiểu

- Dashboard UID/revision;
- Environment/service/region;
- Absolute time range/timezone;
- Error ratio/RPS/p95;
- Log timestamp/level/message đã redact;
- Trace ID và trace link;
- Span gây lỗi/chậm;
- Query expressions và datasource UIDs;
- Quyền truy cập persona đã dùng.

### 24.2. Kết luận không được vượt quá bằng chứng

Một trace lỗi đơn lẻ không chứng minh toàn bộ incident do cùng nguyên nhân. So với metrics trend, nhiều logs/traces mẫu và deployment/dependency context.

## 25. Lab: tạo luồng metrics → logs → traces

### 25.1. Điều kiện

- Grafana lab hoặc staging;
- Prometheus datasource có HTTP metrics;
- Loki datasource có structured logs;
- Tempo datasource có traces;
- Ứng dụng demo hoặc telemetry fixture tạo request có lỗi;
- Có thể dùng OpenTelemetry SDK/Collector;
- Quyền Viewer/Editor cần thiết;
- Không thực hiện trên production nếu chưa được phép.

Nếu thiếu một backend, hoàn thành các phần có thể kiểm chứng và ghi BLOCKED cho integration chưa có. Không đánh dấu PASS bằng dữ liệu tưởng tượng.

### 25.2. Bước A — Chuẩn bị một endpoint lỗi có kiểm soát

Dùng demo service có endpoint tạo lỗi dependency giả lập, ví dụ payment timeout. Không gây lỗi cho dịch vụ production.

Ghi route template, expected status, service name, environment, region và correlation/trace context.

### 25.3. Bước B — Xác minh trace propagation

Gửi một request qua gateway → checkout → payment. Xác nhận cùng trace ID xuất hiện xuyên services và có parent-child spans.

Nếu trace bị tách, sửa instrumentation/propagation trước khi tiếp tục.

### 25.4. Bước C — Xác minh logs

Mở Loki Explore, tìm service/environment/time. Mở raw log và kiểm tra trace_id/span_id, timestamp, message, status. Xác nhận không có PII/secrets.

### 25.5. Bước D — Xác minh metrics

Trong Prometheus, xác nhận request counter và duration histogram có labels cần thiết. Không thêm trace_id làm metric label. Nếu dùng exemplar, kiểm tra exemplar tồn tại ở scrape/storage path.

### 25.6. Bước E — Tạo overview dashboard

Tạo RPS, error ratio, p95 latency, service status/freshness. Dùng variables environment/service. Chọn refresh interval phù hợp scrape interval.

### 25.7. Bước F — Thêm service drill-down

Tạo Table theo service/status/region. Data link giữ environment/service/from/to tới Service Detail. Test bằng Viewer.

### 25.8. Bước G — Cấu hình metrics-to-trace

Nếu exemplar support có sẵn:

- Bật exemplar display trong panel;
- Mapping exemplar trace ID label;
- Chọn Tempo datasource UID;
- Click exemplar marker;
- Xác nhận đúng trace.

Nếu không có:

- Ghi BLOCKED/NOT AVAILABLE cho exemplar path;
- Tiếp tục fallback qua logs và trace search;
- Không đưa trace ID vào metric labels để thay thế.

### 25.9. Bước H — Cấu hình Loki derived field

Cấu hình matcher trích trace ID từ log record và liên kết tới Tempo datasource. Xác minh đúng field, regex, datasource UID và label hiển thị theo version đang chạy.

### 25.10. Bước I — Cấu hình Tempo Trace to logs

Map service/environment attributes sang Loki labels/fields; chọn time shifts phù hợp; bật trace ID filter nếu datasource/version hỗ trợ. Mở trace và thử chuyển ngược sang logs.

### 25.11. Bước J — Diễn tập một lỗi

- Tạo một request lỗi mới;
- Chờ telemetry ingest;
- Xác định service trên overview;
- Mở log và trace;
- So timestamp/trace ID/service;
- Chỉ ra span lỗi;
- Ghi nguyên nhân có bằng chứng.

### 25.12. Bước K — Kiểm tra negative cases

Thử log thiếu trace ID, trace chưa ingest, trace hết retention, Viewer không có quyền Tempo, sai service variable, time range quá hẹp và trace ID malformed.

Xác nhận UI báo lỗi/No data rõ, không hiển thị kết quả khác như thể liên kết đúng.

### 25.13. Bước L — Báo cáo lab

| Tiêu chí | Kết quả | Evidence |
|---|---|---|
| Metrics overview | PASS/FAIL/BLOCKED | |
| Error ratio | PASS/FAIL/BLOCKED | |
| Service drill-down | PASS/FAIL/BLOCKED | |
| Variables/time context | PASS/FAIL/BLOCKED | |
| Exemplar path | PASS/FAIL/BLOCKED/N/A | |
| Loki query | PASS/FAIL/BLOCKED | |
| Trace ID extraction | PASS/FAIL/BLOCKED | |
| Logs → Tempo | PASS/FAIL/BLOCKED | |
| Tempo → logs | PASS/FAIL/BLOCKED/N/A | |
| Trace spans | PASS/FAIL/BLOCKED | |
| Viewer/RBAC | PASS/FAIL/BLOCKED | |
| Privacy | PASS/FAIL/BLOCKED | |
| Performance | PASS/FAIL/BLOCKED | |
| Negative cases | PASS/FAIL/BLOCKED | |

## 26. Ma trận nghiệm thu tích hợp

| ID | Kiểm tra | PASS khi |
|---|---|---|
| I-01 | Service naming | Metrics/logs/traces map đúng |
| I-02 | Environment | Scope nhất quán |
| I-03 | Trace propagation | Parent/child chain tồn tại |
| I-04 | Log correlation | Log có trace_id/span_id |
| I-05 | Metrics | Request/error/latency metrics đúng |
| I-06 | Cardinality | Không dùng trace_id làm metric label |
| I-07 | Exemplars | Marker/link đúng nếu hỗ trợ |
| I-08 | Overview | Error spike nhìn thấy |
| I-09 | Service detail | Link giữ service/time |
| I-10 | Loki | Query trả đúng logs |
| I-11 | Derived field | Extract trace ID đúng |
| I-12 | Tempo | Trace mở đúng ID |
| I-13 | TraceQL | Search filter đúng |
| I-14 | Trace to logs | Context/filter hoạt động nếu hỗ trợ |
| I-15 | Time range | Không lệch cửa sổ incident |
| I-16 | Variables | Interpolation đúng |
| I-17 | Tenant | Không mất tenant scope |
| I-18 | RBAC | Viewer chỉ thấy nguồn được phép |
| I-19 | Privacy | Không lộ PII/secrets |
| I-20 | Retention | Trace/log availability được hiểu |
| I-21 | Sampling | Giới hạn sampling được ghi |
| I-22 | Clock | Timestamp đủ đồng bộ |
| I-23 | Performance | Query/latency trong budget |
| I-24 | Negative cases | Lỗi/No data phân biệt |
| I-25 | Evidence | Có trace/log/query/time context |

Kết quả phải kèm bằng chứng. Nếu không có exemplar support hoặc một datasource chưa được triển khai, ghi NOT APPLICABLE/BLOCKED đúng lý do, không tự đánh dấu PASS.

## 27. Case study: error ratio tăng nhưng không có trace link

Dashboard báo checkout error ratio tăng. Logs có lỗi payment timeout nhưng không thấy link tới Tempo.

Điều tra theo lớp:

1. Mở raw log, xác nhận trace_id có tồn tại.
2. Nếu không có trace_id, kiểm tra app instrumentation/context propagation/log enrichment.
3. Nếu có, kiểm tra trace có tồn tại trong Tempo bằng ID.
4. Nếu trace tồn tại, kiểm tra Loki derived field matcher và datasource UID.
5. Test Viewer permissions và tenant context.
6. Kiểm tra trace retention và time range.

Nếu log có trace ID, Tempo tìm được trace thủ công nhưng derived field không xuất hiện, lỗi nằm ở cấu hình extraction/link. Nếu Tempo không có trace, điều tra sampling/export/retention trước khi thay link.

## 28. Case study: trace mở được nhưng logs trống

Nguyên nhân có thể:

- Log pipeline không enrich trace context;
- Field trace_id không nằm ở nơi query parser mong đợi;
- Log labels khác service/environment;
- Trace-to-logs mapping dùng sai attribute key;
- Time shift quá hẹp;
- Tenant mismatch;
- Logs hết retention hoặc ingest trễ.

Chạy LogQL theo service/time trước, chưa lọc trace ID. Nếu có logs, kiểm tra field. Nếu không có, kiểm tra ingestion/retention/tenant. Sau đó thử trace ID filter.

Nới time shift có chủ đích và theo dõi scan cost. Không bỏ toàn bộ filters để “làm cho có kết quả”.

## 29. Case study: exemplar trỏ tới trace không tồn tại

Nguyên nhân có thể:

- Exemplar trace ID được ghi nhưng trace bị sampling;
- Tempo ingest delay;
- Trace retention ngắn hơn metrics retention;
- ID label mapping sai;
- Exemplar backend/storage path không đầy đủ;
- Tenant hoặc auth context không khớp.

Kiểm tra instrumentation sampling strategy, exporter/collector delivery, retention, mapping và quyền. Cân nhắc fallback từ logs và đánh dấu trace availability rõ ràng.

Exemplar là một liên kết hữu ích nhưng không phải bảo đảm mọi metric point đều có trace và mọi trace đều được giữ.

## 30. Checklist trước khi đưa workflow vào on-call

- [ ] Có câu hỏi vận hành và service owner.
- [ ] Metrics/logs/traces dùng service naming thống nhất.
- [ ] Environment/region attributes được mapping.
- [ ] Trace context propagate xuyên service.
- [ ] Logs có trace_id/span_id khi có active span.
- [ ] Không đưa trace_id vào Prometheus labels thông thường.
- [ ] Exemplar support được kiểm tra nếu dùng.
- [ ] Prometheus/Loki/Tempo datasource UIDs ổn định.
- [ ] Query scopes và time range hợp lý.
- [ ] Overview có RPS/error ratio/latency/freshness.
- [ ] Histogram p95 query đúng semantics.
- [ ] Variables có default và interpolation an toàn.
- [ ] Service link giữ environment/time range.
- [ ] Loki derived field trích trace ID đúng.
- [ ] Tempo trace detail mở đúng trace.
- [ ] Trace to logs mapping đúng nếu dùng.
- [ ] Logs/trace retention đủ cho incident SLA.
- [ ] Sampling limits được ghi.
- [ ] Clock synchronization được kiểm tra.
- [ ] RBAC và tenant isolation được test với Viewer.
- [ ] Không lộ PII/secrets qua logs hoặc URL.
- [ ] Query performance/refresh phù hợp tải.
- [ ] Negative cases có hành vi rõ.
- [ ] Evidence đủ để tái hiện cuộc điều tra.
- [ ] Có owner và runbook cho khi correlation bị đứt.

## 31. Bài tập tự đánh giá

### Bài A — Ba tín hiệu

Metrics cho biết error ratio tăng; logs có error message; trace có spans. Mỗi tín hiệu trả lời câu hỏi gì và giới hạn gì?

### Bài B — Cardinality

Vì sao không thêm trace_id làm label vào http_requests_total? Hãy mô tả thay thế bằng exemplar.

### Bài C — Context propagation

Gateway và checkout có trace IDs khác nhau. Nêu các điểm cần kiểm tra trong instrumentation và propagation.

### Bài D — Structured logs

Viết một JSON log record tối thiểu có timestamp, service_name, environment, level, trace_id, span_id và message.

### Bài E — LogQL

Viết query tìm log error của checkout trong prod, sau đó lọc trace_id cụ thể. Xác định field nào là indexed label và field nào được parse.

### Bài F — Derived field

Log có trace_id nhưng link View trace không xuất hiện. Nêu năm nguyên nhân và cách xác minh matcher.

### Bài G — Exemplars

Exemplar marker có nhưng click mở No data. Kiểm tra instrumentation, Prometheus, Tempo, mapping, retention và tenant như thế nào?

### Bài H — Trace to logs

Trace mở được nhưng logs không hiển thị. Kiểm tra service attribute mapping, time shift, trace ID filter và Loki schema.

### Bài I — Variables

Một data link mở dashboard detail nhưng service variable rỗng. Kiểm tra URL interpolation, URL encoding và tên variable đích.

### Bài J — Security

Tại sao trace ID không phải credential nhưng vẫn cần quản lý quyền truy cập? Nêu nguy cơ URL/query params.

### Bài K — Sampling

Vì sao log có trace ID nhưng Tempo không có trace? Phân biệt sampling, ingest delay, retention và link lỗi.

### Bài L — Incident timeline

Thiết kế time range để tìm một lỗi xuất hiện lúc 09:15:32Z, có buffering logs và clock skew nhỏ. Cần ghi metadata nào?

### Bài M — Performance

Overview nhanh nhưng logs search 24h chậm. Đề xuất cách thu hẹp mà không làm mất khả năng điều tra.

### Bài N — Evidence

Liệt kê evidence đủ để một kỹ sư khác tái hiện hành trình từ error panel tới span lỗi.

### Bài O — Kết luận nguyên nhân

Một trace mẫu cho thấy payment timeout. Cần thêm bằng chứng nào trước khi kết luận payment là nguyên nhân của toàn bộ incident?

## 32. Ghi nhớ

**Một luồng điều tra tốt nối được phạm vi rộng với bằng chứng request cụ thể.** Metrics giúp nhận diện mức độ và thời điểm vấn đề; logs cho biết sự kiện và context; traces cho thấy đường đi và thời gian của request. Grafana nối chúng qua variables, data links, exemplars, Loki derived fields và Tempo Trace to logs.

Liên kết chỉ đáng tin khi service/environment naming thống nhất, trace context được propagate, logs giữ trace_id/span_id, exemplars được lưu nếu dùng và datasource permissions/tenant context đúng. Tránh đưa trace ID thành metric label có cardinality cao, tránh log secrets/PII và không giả định mọi exemplar đều có trace do sampling/retention.

Hãy diễn tập từ overview tới service detail, log, trace và span; giữ time range/context ở mỗi bước; xác minh query và quyền bằng Viewer; ghi evidence đủ để người khác tái hiện. **Mục tiêu không chỉ là mở được một trace, mà là nối đúng trace với đúng lỗi, đúng service, đúng thời điểm và đúng bằng chứng.**
