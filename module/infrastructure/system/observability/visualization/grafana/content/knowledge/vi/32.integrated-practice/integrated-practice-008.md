# Liên kết metric, exemplar và trace để điều tra độ trễ tăng

## Mục tiêu và tình huống thực tế

Một buổi chiều, dashboard của `checkout-api` cho thấy p95 latency tăng từ khoảng 180 ms lên gần 1,4 giây. Error rate vẫn thấp, request rate không giảm, CPU và memory chưa vượt ngưỡng cảnh báo. Người trực ca biết dịch vụ đang chậm nhưng chưa biết request nào chậm, span nào bị nghẽn và dependency nào kéo dài thời gian xử lý.

Nếu chỉ nhìn metric, nhóm biết **độ trễ đã tăng và tăng vào thời điểm nào**, nhưng khó xác định một request cụ thể. Nếu chỉ mở Tempo, nhóm có thể phải tìm thủ công trong một lượng trace lớn. **Exemplar** nối hai bước đó: một metric sample có thể đính kèm một ví dụ quan sát được, thường chứa Trace ID, để người trực ca mở trace liên quan ngay từ biểu đồ metric.

Bài thực hành này hướng dẫn một quy trình điều tra tích hợp:

1. Dùng metrics để nhận biết độ trễ tăng, xác định service và khoảng thời gian.
2. Dùng histogram và percentile để hiểu phân bố latency.
3. Dùng exemplar để tìm một trace đại diện được liên kết với metric sample.
4. Mở trace trong Tempo để xác định span chậm và dependency.
5. Đối chiếu logs, deployment annotations và các metrics khác để kiểm chứng nguyên nhân.
6. Ghi lại bằng chứng, giới hạn của sampling và kết quả sau khắc phục.

Bài thuộc chương **Thực hành tổng hợp** của module `OBSERVABILITY_VISUALIZATION_GRAFANA`. Module sử dụng Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học thực hành Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

### Kết quả cần đạt

Sau bài học, bạn có thể:

- Thiết kế dashboard latency có request rate, error rate, p50/p95/p99 và phân bố histogram.
- Giải thích histogram bucket, `histogram_quantile` và những giới hạn của percentile.
- Mô tả exemplar là gì, exemplar khác label metric thông thường như thế nào và tại sao không gắn Trace ID thành label time series.
- Kiểm tra instrumentation, trace context propagation, exemplar generation, scrape/export và storage.
- Cấu hình Grafana Prometheus datasource để nhận diện label Trace ID và liên kết tới Tempo.
- Bật/kiểm tra exemplar markers ở panel phù hợp, chọn marker và mở trace.
- Điều tra span chậm, critical path, downstream calls, retries, queueing và database operations.
- Dùng logs, annotations và metrics để xác nhận hoặc bác bỏ giả thuyết.
- Phân biệt trace không tìm thấy với request không xảy ra; hiểu sampling, retention và ingestion delay.
- Kiểm thử luồng metric → exemplar → trace bằng test traffic và Viewer identity.
- Lưu evidence và viết kết luận có thể tái hiện.

> **Nguyên tắc cốt lõi:** Metric cho biết xu hướng và mức độ ảnh hưởng; exemplar đưa ra một liên kết tới trace mẫu; trace cho thấy đường đi và thời gian của các spans trong request đó. Một exemplar không phải bằng chứng rằng mọi request đều có trace, và một trace đơn lẻ không đại diện cho toàn bộ phân bố latency.

---

## 1. Bức tranh tổng thể: metric → exemplar → trace

### 1.1. Ba tín hiệu trả lời ba câu hỏi

| Tín hiệu | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Metrics | Hiện tượng xảy ra ở mức nào, khi nào, phạm vi bao nhiêu? | p95 latency, requests/s, 5xx rate |
| Exemplars | Có ví dụ quan sát nào gắn với metric sample này? | Trace ID của một request có latency cao |
| Traces | Request đó đi qua những service/span nào và thời gian tiêu tốn ở đâu? | checkout-api → payment-api → PostgreSQL |

Metrics có lợi thế tổng hợp, chi phí truy vấn ổn định và phù hợp dashboard/alert. Traces có chi tiết theo từng request, span và dependency. Exemplars nối hai thế giới bằng một mẫu có ngữ cảnh.

### 1.2. Luồng dữ liệu tham khảo

~~~mermaid
flowchart LR
    APP[Application instrumentation] --> MET[Metrics SDK / Prometheus client]
    APP --> TRACE[Tracing SDK]
    MET --> EXP[Histogram samples + exemplars]
    TRACE --> OTLP[OTel Collector / trace exporter]
    EXP --> PROM[(Prometheus)]
    OTLP --> TEMPO[(Tempo)]
    PROM --> GRAF[Grafana]
    TEMPO --> GRAF
    GRAF --> DASH[Latency dashboard]
    DASH --> CLICK[Select exemplar marker]
    CLICK --> TRACEVIEW[Open related trace]
~~~

Luồng thực tế có thể dùng OpenTelemetry SDK, Prometheus client, OpenTelemetry Collector, remote write hoặc backend tương thích. Tên thành phần không quan trọng bằng việc **Trace ID trong exemplar phải trỏ tới trace được lưu và có thể truy vấn ở backend đích**.

### 1.3. Exemplar là gì?

Exemplar là một mẫu quan sát được gắn với một sample metric, kèm một số labels/context bổ sung. Trong bài toán latency, exemplar thường chứa:
- Trace ID để tìm request trace.
- Có thể có span ID hoặc attributes khác tùy instrumentation/exporter.
- Timestamp/value của exemplar.
- Quan hệ với series/bucket metric mà nó được gắn vào.

Ví dụ minh họa:

~~~text
metric:
  http_request_duration_seconds_bucket{
    service_name="checkout-api",
    le="1"
  }

exemplar:
  trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
  observed_value=0.83
~~~

Đây là mô tả logic, không phải format lưu trữ chính xác của mọi exporter. Tên label có thể là `trace_id`, `traceID` hoặc một tên khác; Grafana mapping phải khớp chính xác tên được lưu.

### 1.4. Exemplar không phải label thông thường của time series

Không thêm `trace_id` vào labels của metric time series cho mỗi request. Làm vậy sẽ tạo cardinality cực lớn:
- Mỗi request có thể sinh một Trace ID mới.
- Mỗi giá trị label combination có thể tạo một series riêng.
- TSDB index và storage tăng nhanh.
- Query và retention trở nên tốn kém.

Exemplar lưu một số ví dụ gắn với samples mà không biến mỗi Trace ID thành một time-series dimension thông thường. Hãy giữ metric labels ở mức ổn định như service, environment, route template, status class và region; Trace ID đi qua exemplar/trace context.

### 1.5. Vì sao exemplar không phải “trace của percentile p95”?

p95 là một thống kê tổng hợp trên phân bố requests trong cửa sổ thời gian. Exemplar là một hoặc một số observations được chọn theo cơ chế instrumentation/SDK/backend. Trace gắn với exemplar có thể rất chậm và hữu ích để điều tra, nhưng nó không nhất thiết là request chính xác tạo ra giá trị p95 hoặc đại diện cho đúng percentile đó.

Cách diễn đạt đúng:
- “Metric p95 tăng trong khoảng này.”
- “Exemplar cung cấp một trace mẫu trong vùng metric có latency cao.”
- “Trace mẫu này cho thấy database span chiếm phần lớn thời gian.”
- “Cần thêm mẫu và dữ liệu backend để xác định mức độ phổ biến của nguyên nhân.”

Không kết luận: “Đây chính là request p95” nếu hệ thống không cung cấp bằng chứng cụ thể.

---

## 2. Kịch bản lab và kiến trúc tham chiếu

### 2.1. Ứng dụng mẫu

Dùng hệ thống giả lập gồm:
- `frontend`: nhận request từ người dùng.
- `checkout-api`: xử lý checkout và gọi payment.
- `payment-api`: xác thực/thanh toán.
- PostgreSQL: lưu order/payment.
- Prometheus: lưu metrics và exemplars.
- Tempo: lưu traces.
- Loki: lưu logs.
- Grafana: dashboard, Explore và liên kết signals.

Tình huống tạo lỗi: truy vấn database của `payment-api` tăng latency sau một thay đổi index hoặc một đợt connection pool saturation. `checkout-api` chờ downstream nên p95 tổng tăng.

### 2.2. Kiến trúc signals

~~~mermaid
flowchart TB
    U[User / Load generator] --> FE[frontend]
    FE --> CO[checkout-api]
    CO --> PA[payment-api]
    PA --> DB[(PostgreSQL)]
    FE --> OTEL[OpenTelemetry SDK / Collector]
    CO --> OTEL
    PA --> OTEL
    OTEL --> TEMPO[(Tempo traces)]
    OTEL --> LOGPIPE[Log pipeline]
    LOGPIPE --> LOKI[(Loki logs)]
    FE --> PM[Prometheus scrape/export]
    CO --> PM
    PA --> PM
    PM --> PROM[(Prometheus metrics + exemplars)]
    PROM --> G[Grafana]
    TEMPO --> G
    LOKI --> G
~~~

Sơ đồ rút gọn. Thực tế, metrics và traces có thể cùng đi qua Collector hoặc được export riêng; logs có thể được thu qua agent/collector khác. Đường đi phải được xác nhận trong môi trường thực tế.

### 2.3. Điều kiện tiên quyết

Trước khi lab:
- Có Grafana instance test/staging và quyền Edit dashboard.
- Có Prometheus hoặc backend tương thích với exemplar support.
- Có Tempo datasource đã hoạt động và người học có quyền query trace.
- Có metric histogram latency từ application.
- Có instrumentation tạo exemplars có Trace ID.
- Trace context được propagate qua các service.
- Grafana Prometheus datasource được cấu hình exemplar destination.
- Có traffic test với trace được lưu.
- Đồng hồ hệ thống và timestamp telemetry đủ đồng bộ.
- Dữ liệu không chứa secrets/PII hoặc đã được làm sạch.

Nếu một điều kiện chưa sẵn sàng, có thể hoàn thành phần dashboard metrics/traces riêng, nhưng không thể xác nhận luồng exemplar end-to-end.

### 2.4. Phạm vi và an toàn lab

Chỉ tạo load và thay đổi cấu hình trong môi trường được cấp phép. Dùng service/tenant test, không tạo traffic nhân tạo trên production. Không vô hiệu sampling, tăng cardinality hoặc tăng load backend nếu chưa có owner phê duyệt.

---

## 3. Chuẩn hóa metric và trace context

### 3.1. Metric latency nên dùng histogram

Histogram lưu các bucket/count để mô tả phân bố quan sát. Với classic Prometheus histogram thường có:
- `http_request_duration_seconds_bucket` với label `le`.
- `http_request_duration_seconds_sum`.
- `http_request_duration_seconds_count`.

Ví dụ một số bucket:

| Bucket `le` | Số observations tích lũy |
| --- | ---: |
| 0.1 | 1200 |
| 0.25 | 2200 |
| 0.5 | 2900 |
| 1 | 3200 |
| +Inf | 3300 |

Các giá trị chỉ minh họa. Bucket là **cumulative**: bucket `le="0.5"` bao gồm observations nhỏ hơn hoặc bằng 0.5 giây, không phải chỉ những observations trong khoảng 0.25–0.5 giây.

### 3.2. Chọn labels có giá trị chẩn đoán

Một histogram latency có thể có labels:
- `service_name`
- `environment`
- `http_route` hoặc route template
- `http_method`
- `status_class`
- `region`

Tránh labels có cardinality cao như:
- `trace_id`
- `span_id`
- `user_id`
- `order_id`
- URL path chứa ID động
- request ID

Trace ID thuộc exemplar/trace, không thuộc label series thường.

### 3.3. Trace context propagation

Để exemplar trỏ tới trace đúng:
1. SDK tạo span và Trace ID cho request.
2. Context được propagate giữa service qua W3C Trace Context hoặc cơ chế tương thích.
3. Instrumentation của metric quan sát request trong context có trace.
4. Exemplar reservoir/filter chọn một observation và gắn trace context.
5. Trace exporter gửi span về Tempo.
6. Metrics exporter/scrape path giữ exemplar.
7. Grafana đọc Trace ID và tạo link tới Tempo.

Nếu context bị mất tại một hop, trace có thể bị chia thành nhiều trace hoặc exemplar không có Trace ID tương ứng.

### 3.4. W3C Trace Context

Một request HTTP thường truyền context bằng header `traceparent` theo chuẩn W3C. Header này mang trace ID, parent span ID và trace flags. Không tự tạo `traceparent` thủ công trong ứng dụng nếu SDK đã quản lý context.

Kiểm tra:
- Inbound instrumentation bắt đầu span.
- Outbound HTTP/gRPC client inject context.
- Server downstream extract context.
- Async jobs/queues có cơ chế context propagation phù hợp.
- Không ghi hoặc chia sẻ raw headers có dữ liệu nhạy cảm.

### 3.5. Sampling ảnh hưởng thế nào?

Sampling quyết định traces nào được lưu/export. Exemplar có thể trỏ tới Trace ID nhưng trace tương ứng không tìm thấy nếu:
- Trace bị drop theo sampling policy.
- Parent-based sampler không giữ trace đó.
- Collector/exporter loại span.
- Tempo ingestion/retention không còn dữ liệu.
- Trace ID trong exemplar không khớp context thực tế.

Exemplar generation và trace sampling phải được thiết kế phối hợp. Tùy SDK/implementation, exemplar filter/reservoir có thể ưu tiên sampled traces hoặc có hành vi khác. Hãy xác minh behavior của SDK và pipeline; không giả định mọi exemplar đều có trace đầy đủ.

---

## 4. Kiểm tra instrumentation tạo exemplar

### 4.1. Xác định nguồn metrics

Trước khi chỉnh Grafana, xác nhận:
- Metric histogram nào đang đo HTTP server duration?
- Metric được tạo bởi Prometheus client hay OpenTelemetry SDK?
- Exporter có hỗ trợ exemplar không?
- Exemplar labels có tên gì?
- Exemplar có được ghi khi active span tồn tại không?
- Trace sampling policy hiện tại là gì?

Grafana không tự sinh exemplar nếu application/exporter không cung cấp.

### 4.2. OpenTelemetry metrics

Với OpenTelemetry, SDK có thể gắn exemplar vào metric measurements dựa trên trace context và exemplar filter/reservoir của SDK. Hành vi cụ thể phụ thuộc ngôn ngữ, SDK version, exporter và cấu hình.

Kiểm tra:
- Histogram instrument được tạo đúng unit.
- Measurement được ghi khi span context hợp lệ.
- Exemplar filter có giữ sampled trace context theo mong muốn.
- Exporter/Collector chuyển tiếp exemplar.
- Backend nhận và lưu exemplar.

### 4.3. Prometheus client/instrumentation

Với Prometheus client libraries, exemplar support và API để attach exemplar phụ thuộc ngôn ngữ/client version. Không copy API của một ngôn ngữ sang runtime khác. Hãy đọc tài liệu client đang dùng và tạo một request test có trace context.

### 4.4. Không biến Trace ID thành metric label

Ví dụ sai về thiết kế:

~~~text
http_request_duration_seconds{
  service_name="checkout-api",
  trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

Đây là label series thông thường, có thể tạo một series cho từng trace. Thiết kế mong muốn là metric series ổn định và exemplar metadata gắn với observation/sample, tùy định dạng backend.

### 4.5. Kiểm tra dữ liệu exemplar ở nguồn

Trước khi mở Grafana:
- Query/inspect metric histogram.
- Dùng API/tool hỗ trợ exemplar của Prometheus/backend để xác nhận exemplar có được lưu trong time range.
- Kiểm tra exemplar có label Trace ID.
- Kiểm tra Trace ID đó tồn tại trong Tempo.
- So timestamp exemplar và span start time.
- Ghi lại backend/version/retention để tái hiện.

Nếu backend không lưu exemplar, sửa pipeline/storage trước khi debug Grafana visualization.

---

## 5. Prometheus: histogram, percentile và exemplar query

### 5.1. Query p95 từ classic histogram

Với classic histogram, PromQL minh họa:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name) (
    rate(http_request_duration_seconds_bucket{
      service_name="checkout-api",
      environment="production"
    }[5m])
  )
)
~~~

Query:
- Tính rate của bucket counters.
- Tổng hợp theo `le` và service.
- Tính quantile 0.95 từ bucket distribution.

Đảm bảo metric thực tế có đúng tên/labels và bucket. Với native histograms, cú pháp/behavior có thể khác và cần theo tài liệu Prometheus/backend đang dùng.

### 5.2. p50, p95, p99

Có thể tạo các series:

~~~promql
histogram_quantile(0.50, sum by (le) (rate(http_request_duration_seconds_bucket{service_name="checkout-api"}[5m])))
~~~

~~~promql
histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{service_name="checkout-api"}[5m])))
~~~

~~~promql
histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket{service_name="checkout-api"}[5m])))
~~~

Không diễn giải p99 là latency của một request duy nhất; đó là ước lượng percentile của phân bố trong cửa sổ và population đã chọn.

### 5.3. Request rate và error rate

Request rate:

~~~promql
sum by (service_name) (
  rate(http_requests_total{
    service_name="checkout-api",
    environment="production"
  }[5m])
)
~~~

5xx rate:

~~~promql
sum by (service_name) (
  rate(http_requests_total{
    service_name="checkout-api",
    environment="production",
    status_class="5xx"
  }[5m])
)
~~~

Error ratio cần cùng scope và denominator hợp lệ:

~~~promql
sum(rate(http_requests_total{service_name="checkout-api",status_class="5xx"}[5m]))
/
sum(rate(http_requests_total{service_name="checkout-api"}[5m]))
~~~

Nếu denominator bằng zero hoặc series thiếu, kết quả có thể rỗng/NaN/Inf tùy dữ liệu. Không ép thành 0% healthy nếu chưa xác minh telemetry coverage.

### 5.4. Exemplar cần query series phù hợp

Điểm quan trọng: panel p95 dùng `histogram_quantile(...)` là một biểu thức tổng hợp. Exemplar thường gắn với observations/bucket series ở nguồn, không tự động được bảo toàn như một marker trên mọi biểu thức tổng hợp.

Để hiển thị exemplar markers, hãy tạo panel Time series riêng dùng query metric series có exemplar, ví dụ selector cho histogram bucket:

~~~promql
http_request_duration_seconds_bucket{
  service_name="checkout-api",
  environment="production",
  le="+Inf"
}
~~~

Selector cụ thể phụ thuộc cách instrumentation ghi exemplar. Trong nhiều thiết kế, exemplar được attach vào histogram bucket observation tương ứng; query selector cần trỏ tới series có exemplar. Không mặc định `le="+Inf"` là series duy nhất có exemplar trong mọi implementation; kiểm tra raw metric và exemplar API của backend.

Một số backend/plugin hỗ trợ query exemplars theo cách khác. Dùng cấu hình và query model của phiên bản thực tế.

### 5.5. Tại sao cần hai panel?

| Panel | Query | Mục đích |
| --- | --- | --- |
| Latency percentiles | `histogram_quantile(...)` | Theo dõi p50/p95/p99 theo thời gian |
| Histogram/exemplar source | Bucket series có exemplar | Hiển thị exemplar markers và mở trace |

Tách panel giúp người học hiểu p95 là thống kê, exemplar là observation sample. Dashboard có thể đặt chúng cùng hàng, dùng cùng time range và variables để dễ tương quan.

### 5.6. Rate window và scrape interval

Chọn window phù hợp với scrape interval và yêu cầu dashboard:
- Window quá ngắn có thể nhiễu hoặc thiếu samples.
- Window quá dài làm phản ứng chậm khi incident bắt đầu.
- Step quá thưa có thể bỏ qua spike.
- Step quá dày có thể làm query nặng.
- p95 từ histogram có thể thay đổi theo bucket layout và traffic volume.

Ghi rõ window trong panel title/description hoặc query documentation. So p95 với trace duration của một exemplar phải lưu ý cửa sổ thống kê và timestamp khác nhau.


---

## 6. Cấu hình Prometheus datasource và exemplar destination trong Grafana

### 6.1. Kiểm tra datasource trước

Trong Grafana:
1. Mở phần Connections/Data sources theo navigation của version đang dùng.
2. Chọn Prometheus datasource của môi trường lab.
3. Xác minh URL/backend, UID, authentication và tenant.
4. Dùng Save & test hoặc thao tác test tương đương.
5. Xác nhận query metrics thông thường chạy được.
6. Kiểm tra version Grafana và datasource plugin có hỗ trợ exemplar workflow cần dùng.

Không bắt đầu bằng cấu hình link Tempo khi Prometheus datasource chưa truy vấn được metric.

### 6.2. Khai báo exemplar destination

Trong cấu hình Prometheus datasource, tìm phần **Exemplars** hoặc khu vực exemplar trace destinations tương ứng với phiên bản. Mục tiêu là khai báo:
- Label name chứa Trace ID trong exemplar.
- Loại destination là internal link tới datasource Tempo hoặc link phù hợp.
- Tempo datasource đích.
- URL/field mapping nếu cấu hình dùng URL label.
- Các tùy chọn hiển thị có sẵn trong phiên bản.

Ví dụ khái niệm:

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| Exemplar label | `trace_id` |
| Destination | Tempo datasource nội bộ |
| Datasource | `tempo-main` |
| Query target | Trace ID từ exemplar |

Tên trường UI/JSON và khả năng chọn internal/external link thay đổi theo Grafana version. Không sao chép cấu hình từ một version khác mà không kiểm tra schema hiện tại.

### 6.3. Mapping label phải khớp dữ liệu thực

Nếu exemplar lưu `traceID` mà Grafana mapping `trace_id`, marker có thể xuất hiện nhưng click không mở trace đúng. Ngược lại, mapping tới nhầm label có thể tạo URL rỗng hoặc ID không hợp lệ.

Trước khi lưu:
- Xem exemplar thực ở Prometheus/backend.
- Copy chính xác tên label, phân biệt chữ hoa/thường.
- Kiểm tra giá trị có đúng Trace ID format.
- Kiểm tra Tempo datasource UID.
- Không dùng label có thể chứa token/PII làm URL destination.

### 6.4. Internal link và external link

**Internal link** tới Tempo datasource thường giữ người dùng trong Grafana và dùng quyền/datasource đã cấu hình. Đây là lựa chọn phù hợp khi tổ chức quản lý Tempo trong cùng Grafana.

**External link** có thể trỏ tới một trace UI hoặc URL ngoài. Khi dùng:
- URL phải được kiểm soát và không chứa secret.
- Trace ID phải được encode đúng.
- Destination phải yêu cầu authentication theo chính sách.
- Người xem phải có quyền ở hệ thống đích.
- Không xây link tùy ý từ field không tin cậy.

### 6.5. Kiểm tra quyền truy cập datasource Tempo

Một Viewer có thể mở dashboard nhưng không được query Tempo. Hãy kiểm tra:
- Dashboard/folder permissions.
- Datasource permissions/RBAC nếu edition hỗ trợ.
- Tenant headers hoặc datasource scope.
- Quyền Explore/trace detail của Viewer.
- Link có dùng đúng Tempo datasource không.

Không dùng credential Admin trong URL để làm exemplar link hoạt động.

---

## 7. Xây dashboard điều tra latency

### 7.1. Bố cục theo câu hỏi vận hành

Một dashboard lab nên có các vùng:

| Vùng | Panel | Câu hỏi |
| --- | --- | --- |
| Overview | Request rate, error ratio, p95/p99 | Phạm vi và mức độ incident? |
| Latency detail | p50/p95/p99, histogram | Phân bố latency thay đổi ra sao? |
| Exemplars | Histogram bucket/time series có markers | Có request mẫu để drill-down không? |
| Dependency | Latency/error theo downstream | Dependency nào bất thường? |
| Logs | Error logs theo service/time | Có thông báo hoặc exception tương ứng? |
| Deployments | Annotations | Có release/config change cùng thời điểm? |

Không nhồi toàn bộ raw logs/traces vào overview. Dashboard tổng quan cần dẫn tới điều tra chi tiết bằng link.

### 7.2. Variables

Các variables phù hợp:
- `$environment`
- `$service`
- `$region`
- `$cluster` nếu cần

Thiết kế:
- Default chọn môi trường cụ thể, không mặc định All nếu làm query quá rộng.
- Dùng cùng semantics cho Prometheus, Loki và Tempo.
- Kiểm tra multi-value/All interpolation.
- Tránh variables dựa trên labels có cardinality rất cao.
- Variables chỉ lọc query/UX; quyền truy cập phải được thực thi ở backend/datasource/tenant.

### 7.3. Panel 1 — Request rate

Dùng query rate theo service/environment để xác định traffic có thay đổi cùng lúc latency tăng không. Nếu latency tăng đồng thời traffic tăng đột biến, giả thuyết capacity/load có thể hợp lý; nếu request rate ổn định, tìm downstream saturation hoặc thay đổi code/config.

### 7.4. Panel 2 — Error ratio

Tính 5xx rate chia tổng requests trong cùng scope và cùng window. Hiển thị No data/Unknown nếu denominator hoặc telemetry coverage không đủ. Không để empty vector thành zero healthy.

### 7.5. Panel 3 — Latency percentiles

Dùng p50, p95 và p99 từ histogram. Giữ unit nhất quán (seconds hoặc milliseconds). Hiển thị legend rõ service/environment. Nếu p50 ổn định nhưng p95/p99 tăng, có thể vấn đề tập trung ở tail latency hoặc một nhóm request/dependency.

### 7.6. Panel 4 — Histogram distribution

Histogram giúp thấy phân bố thay đổi:
- Bucket nhỏ có thể vẫn tăng bình thường.
- Bucket lớn tăng nhanh có thể cho thấy nhiều requests chậm.
- So cumulative bucket rates theo cùng scope.
- Đừng cộng các bucket cumulative với nhau như các nhóm rời rạc.

### 7.7. Panel 5 — Exemplar markers

Tạo Time series panel có query tới series mà backend lưu exemplars. Trong phần query options/Exemplars của Prometheus query editor, bật hiển thị exemplars nếu tùy chọn đó có trong phiên bản.

Kiểm tra:
- Query trả metric series đúng.
- Exemplar markers xuất hiện trong khoảng thời gian có test traffic.
- Marker có timestamp phù hợp.
- Tooltip/marker hiển thị exemplar labels.
- Trace ID mapping đúng destination Tempo.

Panel p95 và panel exemplar có thể dùng cùng time picker/variables, nhưng không giả định marker tự xuất hiện trên mọi query tổng hợp.

### 7.8. Panel 6 — Dependency latency

Nếu ứng dụng có client metrics theo dependency, hiển thị latency/error theo downstream service hoặc database. Nếu chưa có metric này, dùng traces để xác định dependency span; không tự tạo metric label có cardinality cao.

### 7.9. Panel 7 — Logs và annotations

- Logs panel lọc theo service/environment và time range.
- Log lines nên có trace ID khi policy cho phép.
- Data link từ log sang Tempo có thể giúp điều tra tiếp.
- Annotation deploy/release đánh dấu mốc thay đổi.
- Không đưa secrets hoặc raw payload nhạy cảm vào dashboard.

---

## 8. Thực hiện thao tác click exemplar để mở trace

### 8.1. Trình tự kiểm tra

1. Mở dashboard test với service/environment đã chọn.
2. Chọn time range bao phủ traffic test.
3. Quan sát p95/p99 và panel exemplar.
4. Tìm một exemplar marker trong vùng latency tăng.
5. Mở marker/tooltip theo cách UI phiên bản hỗ trợ.
6. Kiểm tra Trace ID/labels.
7. Chọn link hoặc action tới Tempo.
8. Xác nhận trace detail mở đúng Trace ID.
9. Kiểm tra trace timestamp có gần exemplar timestamp.
10. Kiểm tra service và operation tương ứng.

Tên thao tác click/tooltip có thể thay đổi theo Grafana version, panel visualization và datasource plugin.

### 8.2. Nếu không thấy marker

Kiểm tra theo thứ tự:

1. Metric query có trả series trong time range không?
2. Series có exemplar ở backend không?
3. Exemplar storage/backend có được bật và giữ dữ liệu không?
4. Exporter/Collector có giữ exemplar không?
5. Panel query có đúng series/bucket không?
6. Query options có bật exemplars không?
7. Grafana datasource/plugin có hỗ trợ không?
8. Time range có chứa timestamp exemplar không?
9. Có đủ traffic/observations để exemplar filter chọn mẫu không?

Không sửa Tempo link trước khi xác nhận exemplar tồn tại ở nguồn.

### 8.3. Nếu marker có nhưng click không mở trace

Kiểm tra:
- Exemplar label name có khớp cấu hình không?
- Trace ID có đúng format và không bị truncate?
- Tempo datasource UID có đúng không?
- Trace có thực sự được ingest/lưu?
- Trace ID có thuộc tenant hiện tại?
- Viewer có quyền truy vấn?
- Internal/external link mapping có đúng?
- Link target có cần time range hay không?

Một marker có thể hiển thị ngay cả khi trace đã hết retention hoặc bị sampling/drop; marker không bảo đảm trace tồn tại mãi.

### 8.4. Nếu trace mở nhưng không khớp exemplar

So:
- Trace ID đầy đủ.
- Exemplar timestamp và trace start/end.
- Service/resource attributes.
- Clock skew.
- Trace ID từ môi trường/tenant khác.
- Metric series labels và variables.

Không kết luận correlation sai chỉ vì trace start time khác timestamp exemplar một chút; exemplar có thể được ghi tại thời điểm observation, còn trace có thời lượng và timestamps riêng.

### 8.5. Ghi lại một đường điều tra

Ví dụ evidence:

~~~text
Dashboard: checkout-latency
Environment: staging
Service: checkout-api
Time range: 14:00–14:30 UTC
Metric: p95 increased from baseline
Exemplar series: http_request_duration_seconds_bucket
Exemplar timestamp: 14:18:22 UTC
Exemplar trace_id: [redacted test trace ID]
Tempo trace: opened successfully
Slow span: payment-api / database query
Observed span duration: [measured value]
Related log: connection pool wait
Conclusion: hypothesis supported; verify with additional traces and DB metrics
~~~

Đây là mẫu ghi chép; điền giá trị thực tế từ lab, không dùng các giá trị minh họa làm kết luận.

---

## 9. Đọc trace để xác định nơi latency tăng

### 9.1. Trace và span

Trace biểu diễn một request end-to-end. Span biểu diễn một operation trong request:
- Server span nhận request.
- Client span gọi downstream.
- Server span của service downstream.
- Database/client span.
- Internal operation hoặc queue processing.

Trace thường có parent-child relationships và timestamps. Tổng thời gian của root span có thể bao gồm thời gian chờ downstream; không cộng tất cả span durations một cách máy móc vì các spans có thể lồng nhau hoặc chạy song song.

### 9.2. Tìm critical path

Trong Tempo trace view:
1. Xác định root server span.
2. Xem timeline và duration của từng span.
3. Tìm span dài nằm trên đường thực thi quan trọng.
4. Xem child spans có overlap/parallel không.
5. Tìm khoảng thời gian không có child span nhưng root vẫn chạy.
6. Kiểm tra retry, queue wait, lock wait và client-side timeout.
7. So sánh trace chậm với một trace bình thường cùng operation.

Critical path là đường phụ thuộc quyết định thời gian hoàn thành. Một span dài nhưng chạy song song và không nằm trên critical path có thể không phải nguyên nhân làm response chậm tương ứng.

### 9.3. Tìm downstream latency

Ví dụ trace:
- `checkout-api` root: 1.45 s.
- `payment-api` client span: 1.30 s.
- `payment-api` server span: 1.26 s.
- Database query span: 1.05 s.
- Connection pool wait: 0.18 s.

Các con số chỉ minh họa. Nếu span database chiếm phần lớn thời gian, kiểm tra DB query plan, locks, connection pool, network và saturation. Không chỉ nhìn tên span; cần attributes/events và metrics backend.

### 9.4. So trace chậm và trace bình thường

So cùng:
- Service/operation.
- Environment/region.
- Request class/route.
- Deployment version.
- Trace instrumentation.
- Sampling policy.

Tìm sự khác biệt ở:
- Span durations.
- Child span count.
- Retry count.
- Database statements/operation names (đã sanitize).
- Queue wait.
- HTTP status.
- Resource attributes.
- Events/exception.

Một trace mẫu có thể không đủ; tìm thêm exemplars/traces cùng giai đoạn và dùng metrics để định lượng phạm vi.

### 9.5. Không nhầm span duration với CPU time

Span duration thường là elapsed wall-clock time giữa start/end, có thể bao gồm chờ I/O, network, lock, scheduler hoặc dependency. Nó không đồng nghĩa CPU time. Để kết luận CPU saturation, đối chiếu process/container CPU metrics và runtime profiling nếu có.

### 9.6. Kiểm tra retries và fan-out

Một request có thể chậm do:
- Retry nhiều lần.
- Fan-out gọi nhiều downstream services.
- Một nhánh chậm nhất quyết định response.
- Timeout/backoff.
- Queue backlog.
- Connection pool exhausted.

Trace cho thấy cấu trúc spans; metrics về retry count, queue depth, pool utilization và dependency latency giúp xác định tần suất/toàn cảnh.

---

## 10. Kết hợp logs để xác nhận giả thuyết

### 10.1. Logs bổ sung ngữ cảnh

Khi trace cho thấy database span chậm, tìm logs cùng:
- Service.
- Environment/tenant.
- Time window.
- Trace ID hoặc span ID nếu có.
- Request/operation class.

Ví dụ log event có thể báo connection pool wait hoặc query timeout. Một dòng log riêng lẻ không xác nhận tần suất; cần so với metric/log counts.

### 10.2. Từ trace sang logs

Trong trace view:
- Kiểm tra span attributes/events có trace ID và service context.
- Dùng data links hoặc derived fields nếu đã cấu hình.
- Giữ time range phù hợp.
- Mở Loki datasource đúng tenant.
- Kiểm tra Viewer permissions.

Nếu log không có trace ID, vẫn có thể lọc theo service/time/operation, nhưng độ chính xác correlation thấp hơn.

### 10.3. Từ logs sang trace

Trong Loki:
- Parse/extract trace ID nếu schema hỗ trợ.
- Dùng data link với trace ID field.
- Chuyển sang đúng Tempo datasource.
- Encode value đúng.
- Kiểm tra quyền và tenant.

Không tạo link bằng cách nối chuỗi không kiểm soát từ raw log body; dùng field đã được xác thực/encode.

### 10.4. Logs không thay thế trace

Log có thể ghi exception, nhưng không nhất thiết mô tả toàn bộ thời gian request. Trace có thể cho thấy span nào chờ lâu ngay cả khi không có error log. Metrics cho biết tần suất. Cần dùng đúng tín hiệu cho câu hỏi.

---

## 11. Đối chiếu deployment annotations và thay đổi hệ thống

### 11.1. Đặt annotations trên cùng time range

Nếu latency bắt đầu tăng ngay sau release:
- Xem annotation deploy trên dashboard.
- So timestamp deploy với metric change.
- Kiểm tra deployment version/resource attributes trong trace.
- Xác định service nào vừa thay đổi.
- Đối chiếu config/feature flags nếu có.

Tương quan thời gian không tự chứng minh quan hệ nhân quả. Cần kiểm tra thêm.

### 11.2. Tạo giả thuyết có thể bác bỏ

Ví dụ giả thuyết: “Release mới làm truy vấn payment chậm vì đổi index.”

Bằng chứng hỗ trợ:
- Latency tăng ngay sau release.
- Trace chậm có database spans dài.
- Query duration metric tăng.
- Logs có query plan/timeout signal phù hợp.
- Trace/resource attributes cho thấy version mới.

Bằng chứng bác bỏ:
- Trace chậm xuất hiện ở service chưa deploy.
- DB latency ổn định.
- Latency tăng trước release.
- Bottleneck nằm ở queue hoặc network.

### 11.3. Phân biệt symptom và root cause

- Symptom: p95 checkout latency tăng.
- Location: payment-api/database span kéo dài.
- Suspected cause: pool saturation hoặc query plan regression.
- Root cause: chỉ xác nhận khi có bằng chứng từ DB metrics/logs/config/plan và loại trừ giả thuyết khác.

Ghi rõ mức độ chắc chắn; đừng viết “root cause” chỉ dựa trên một exemplar.

---

## 12. Quy trình điều tra latency tăng từ đầu đến cuối

### 12.1. Bước 1 — Xác nhận symptom bằng metrics

Trên dashboard:
1. Chọn environment/service cụ thể.
2. Chọn time range bao phủ lúc incident bắt đầu.
3. So p50, p95, p99.
4. So request rate và error ratio.
5. Kiểm tra latency theo route/region nếu có.
6. Ghi mốc bắt đầu và mức tăng so với baseline.

Câu hỏi:
- Chỉ p99 tăng hay cả p50/p95?
- Traffic có tăng đột biến?
- Error ratio có tăng cùng lúc?
- Chỉ một service/route/region hay toàn hệ thống?
- Metric có stale hoặc thiếu series không?

### 12.2. Bước 2 — Xác định nơi có exemplar

Mở panel histogram/exemplar:
- Kiểm tra marker nằm trong đúng time range.
- Xác định series labels.
- Ghi timestamp exemplar.
- Chọn một marker có trace destination.
- Nếu không có marker, quay lại kiểm tra instrumentation/storage/query options; không suy ra rằng không có request chậm.

### 12.3. Bước 3 — Mở trace và xác định critical path

Trong Tempo:
- Xác nhận Trace ID.
- Xác nhận service/environment.
- Tìm root span.
- Đọc timeline.
- Xác định span dài trên critical path.
- Xem child spans và retry/queue/database operations.
- So sánh với một trace bình thường cùng loại request.

### 12.4. Bước 4 — Đối chiếu logs

Mở logs theo trace ID hoặc service/time:
- Tìm timeout, retry, pool wait, lock, DNS/network errors.
- So timestamp log với span.
- Kiểm tra exception/status.
- Đọc context quanh log line.
- Không chỉ dựa trên một dòng log; xem volume và tần suất.

### 12.5. Bước 5 — Kiểm tra dependency metrics

Nếu trace chỉ ra database:
- DB connection pool in-use/idle/wait.
- Query duration.
- Active connections.
- Lock waits/deadlocks.
- CPU, I/O và storage latency.
- Database queue/saturation.

Nếu trace chỉ ra downstream HTTP:
- Client request duration.
- Retry count.
- Connection errors/timeouts.
- Dependency request rate/error ratio.
- Network latency và saturation.

### 12.6. Bước 6 — Kiểm tra thay đổi và annotations

So release/config annotations:
- Có deploy trùng thời điểm?
- Có migration/schema/index change?
- Có feature flag mới?
- Có thay đổi autoscaling/resource limits?
- Trace resource attributes cho biết version nào?

### 12.7. Bước 7 — Viết kết luận có mức độ tin cậy

Mẫu:

~~~text
Symptom:
  checkout-api p95 increased from [baseline] to [observed].

Scope:
  environment=[...], route=[...], region=[...], time=[...]

Metric evidence:
  p50=[...], p95=[...], p99=[...], request_rate=[...], 5xx_ratio=[...]

Exemplar:
  source series=[...], timestamp=[...], trace_id=[redacted]

Trace evidence:
  root span=[...], critical path=[...], slow span=[...]

Log evidence:
  matching events=[...], time correlation=[...]

Dependency evidence:
  database/client metrics=[...]

Change correlation:
  deployment/config annotation=[...]

Conclusion:
  confirmed / likely / inconclusive

Next action:
  owner, test, rollback or follow-up
~~~

Chỉ chọn “confirmed” khi bằng chứng đủ mạnh và các giả thuyết quan trọng đã được kiểm tra.

### 12.8. Bước 8 — Xác nhận sau khắc phục

Sau khi xử lý:
- p95/p99 có trở về baseline không?
- Request rate/error ratio có bình thường?
- Exemplars vẫn mở trace?
- Dependency metrics có cải thiện?
- Logs có còn timeout/retry?
- Trace mới có cùng bottleneck không?
- Dashboard được xem bằng Viewer?
- Annotation ghi thời điểm thay đổi/rollback?

Không đóng incident chỉ vì một trace mới nhanh hơn; xác nhận trên metrics population và một khoảng quan sát đủ dài.

---

## 13. Các failure modes của luồng metric → exemplar → trace

### 13.1. Metric có, exemplar không có

Nguyên nhân có thể:
- SDK/exporter không tạo exemplar.
- Không có active trace context khi metric observation được ghi.
- Exemplar filter/reservoir không chọn observation.
- Prometheus/backend không lưu exemplar.
- Collector/remote write loại metadata.
- Grafana query không lấy series có exemplar.
- Time range không chứa exemplar.

Cách xử lý: kiểm tra từ application tới backend theo từng hop.

### 13.2. Exemplar có, Trace ID không hợp lệ

Có thể do:
- Label mapping sai.
- Trace ID bị truncate/encode sai.
- Exemplar lưu ID từ một hệ thống trace khác.
- Trace context không hợp lệ.
- Field mapping chọn nhầm label.

So giá trị raw exemplar và format Trace ID trước khi kiểm tra Tempo.

### 13.3. Exemplar có, Tempo không tìm thấy trace

Nguyên nhân:
- Trace bị sampling/drop.
- Exporter/Collector không gửi.
- Tempo ingestion delay.
- Retention đã xóa trace.
- Tenant mismatch.
- Trace ID mapping sai.

Marker và trace storage có lifecycle khác nhau; không đảm bảo exemplar tồn tại đúng bằng thời gian trace.

### 13.4. Tempo có trace nhưng exemplar không link

Nguyên nhân:
- Metric exporter không gắn Trace ID.
- Label name không khớp mapping.
- Datasource destination sai.
- Panel không hiển thị exemplar.
- Query không tương thích exemplar retrieval.
- Viewer không có quyền mở destination.

Kiểm tra từng lớp, không thay đổi toàn bộ tracing config cùng lúc.

### 13.5. Trace không thể kết nối giữa services

Nếu trace có root span nhưng thiếu downstream:
- Outbound client instrumentation thiếu.
- Header propagation không được inject/extract.
- Service downstream không instrument.
- Collector pipeline drop spans.
- Sampling policy khác nhau giữa services.
- Async messaging không propagate context.

Đối chiếu Trace ID, parent span ID, service.name và trace flags ở từng hop.

### 13.6. Trace tồn tại nhưng không có đủ spans

Trace có thể chỉ chứa một số spans vì:
- Sampling/instrumentation.
- Collector tail sampling.
- Export failure.
- Span processor limits.
- Instrumentation chưa bao phủ database/client call.

Không kết luận rằng dependency không chậm chỉ vì không thấy span; có thể thiếu instrumentation.

### 13.7. Timestamp lệch

Các hệ thống có thể có clock skew:
- Exemplar timestamp khác metric sample timestamp.
- Span timestamp lệch so với logs.
- Collector/remote write có buffering.
- Timezone UI khác UTC.

Đồng bộ NTP/clock, kiểm tra UTC và dùng time range đủ rộng để tìm trace. Không dùng timezone display để tự ý sửa timestamp nguồn.

### 13.8. Sampling làm mẫu không đại diện

Exemplar là mẫu được chọn; sampling có thể ưu tiên hoặc loại bỏ một số trace. Một trace rất chậm có thể hữu ích để tìm nguyên nhân nhưng không cho biết tỷ lệ request gặp cùng lỗi.

Dùng histogram/metrics để định lượng và nhiều traces để xác nhận pattern.

---

## 14. Bảng chẩn đoán nhanh

| Triệu chứng | Metric/Exemplar | Tempo | Logs/Backend | Hướng ưu tiên |
| --- | --- | --- | --- | --- |
| p95 tăng, không có marker | Histogram có data? | Trace search riêng có data? | Exemplar API/storage | Instrumentation/export/storage/query |
| Marker có, click không chạy | Trace ID label có đúng? | Datasource/tenant? | Grafana link mapping | Label/destination/RBAC |
| Marker mở trace rỗng | Exemplar time/ID | Sampling/retention/ingestion | Collector/export logs | Trace pipeline |
| Trace có root nhưng thiếu child | Metric vẫn tăng? | Parent/child IDs | SDK/collector pipeline | Context propagation/instrumentation |
| Trace có DB span dài | p95 DB/query metrics | Critical path? | DB logs/locks/pool | Database owner |
| Logs không có trace ID | Exemplar vẫn có? | Trace detail | Log schema/pipeline | Log correlation fields |
| p99 tăng nhưng p50 ổn | Tail distribution | So nhiều traces | Dependency outliers | Tail latency investigation |
| Trace nhanh nhưng p95 vẫn cao | Population metric | Sample bias? | Sampling/traffic mix | Thu thập thêm traces, kiểm tra sampling |
| Link hoạt động với Editor, lỗi Viewer | Marker/label giống nhau | Viewer access? | Datasource RBAC/tenant | Quyền tối thiểu |
| Timestamp không khớp | Exemplar timestamp | Span times | NTP/ingestion delay | Clock/time range |

---

## 15. Bảo mật, quyền và dữ liệu nhạy cảm

### 15.1. Trace ID không phải credential, nhưng vẫn là identifier

Trace ID thường không tự cấp quyền truy cập. Tuy vậy, nó có thể liên kết tới dữ liệu nhạy cảm trong logs/traces. Không đưa trace links vào nơi công khai nếu backend trace không được bảo vệ.

### 15.2. Không đưa PII vào exemplar labels

Exemplar labels nên tối thiểu, thường chỉ có Trace ID hoặc một số metadata cần thiết. Không gắn:
- Email.
- User ID.
- Order ID.
- Authorization token.
- Session ID.
- Raw URL/query parameters.

Nếu cần điều tra theo business identifier, dùng hệ thống có kiểm soát truy cập và cơ chế redaction.

### 15.3. RBAC và tenant isolation

Kiểm tra:
- Người xem dashboard có quyền Prometheus không?
- Người xem có quyền Tempo không?
- Tenant context có giữ khi click?
- Internal link dùng datasource UID đúng?
- Logs panel có lộ dữ liệu ngoài scope?
- Variables có bị hiểu nhầm là cơ chế bảo mật không?

Filter ở dashboard không thay thế authorization của backend.

### 15.4. Sanitize trace attributes và logs

Trace spans có thể chứa SQL statements, URLs, exception messages và resource attributes. Logs có thể chứa payload. Trước khi chia sẻ screenshot/trace:
- Redact PII/secrets.
- Không xuất auth headers.
- Không gửi raw database statements nếu có thông tin nhạy cảm.
- Dùng test dataset.
- Lưu evidence trong hệ thống được phân quyền.

### 15.5. Exemplar storage và retention

Prometheus exemplar storage có giới hạn/cấu hình riêng theo version/backend. Tempo retention có thể khác Prometheus retention. Thiết kế retention cần cân bằng:
- Thời gian cần điều tra incident.
- Chi phí lưu exemplars/traces.
- Sampling rate.
- Privacy/compliance.
- Khả năng link vẫn hoạt động sau một khoảng thời gian.

Không hứa rằng một exemplar sẽ luôn mở được trace sau nhiều ngày nếu retention hai hệ thống khác nhau.

---

## 16. Kiểm thử end-to-end và tiêu chí nghiệm thu

### 16.1. Kiểm thử từng hop

| Hop | Test | PASS khi |
| --- | --- | --- |
| Application → span | Tạo request test | Có trace ID và spans mong đợi |
| Trace context → downstream | Gọi payment-api | Parent/child cùng trace |
| Metric observation → exemplar | Ghi histogram trong active span | Exemplar có Trace ID |
| Export/scrape → Prometheus | Query exemplar ở backend | Exemplar có timestamp/label |
| Prometheus → Grafana | Mở exemplar panel | Marker xuất hiện |
| Exemplar → Tempo | Click marker | Mở đúng Trace ID |
| Trace → logs | Dùng trace ID/time | Tìm được log liên quan nếu log pipeline có field |
| Viewer → all datasources | Dùng Viewer identity | Chỉ xem được scope được cấp |

### 16.2. Smoke test dashboard

- Variables chọn đúng service/environment.
- Request rate và error ratio có data.
- p50/p95/p99 dùng unit đúng.
- Exemplar marker có trong time range test.
- Click mở đúng trace.
- Trace có root và downstream spans.
- Logs link mở đúng tenant/time.
- Deployment annotations đúng timezone.
- Viewer có quyền phù hợp.
- No data/Error hiển thị rõ, không false healthy.

### 16.3. Regression test khi thay instrumentation

Nếu PR đổi SDK/exporter/Collector:
- Kiểm tra trace context propagation.
- Kiểm tra exemplar label name.
- Kiểm tra exemplar storage.
- Kiểm tra histogram metric name/labels.
- Kiểm tra query p95.
- Kiểm tra trace link.
- Kiểm tra sampling/retention assumptions.
- Chạy end-to-end test trong staging.

### 16.4. Regression test khi thay dashboard

Nếu PR đổi datasource UID, exemplar mapping, query, variables hoặc panel:
- So JSON/config diff.
- Giữ panel IDs/links khi có dependency.
- Kiểm tra query selector.
- Kiểm tra exemplar marker option.
- Kiểm tra Tempo destination.
- Test Viewer.
- Lưu evidence đã redacted.
- Deploy và readback actual dashboard.

### 16.5. Tiêu chí nghiệm thu

Bài lab đạt khi người học chứng minh được:
1. Metric p95 tăng trong một time range xác định.
2. Histogram/exemplar panel trả marker từ backend.
3. Exemplar có Trace ID hợp lệ.
4. Click marker mở đúng trace trong Tempo.
5. Trace cho thấy một span/dependency đáng điều tra.
6. Logs/metrics bổ sung hỗ trợ hoặc bác bỏ giả thuyết.
7. Phân biệt được symptom, location và root cause.
8. Luồng hoạt động với Viewer identity được cấp quyền.
9. Có evidence, limitations và kết quả retest.

---

## 17. Case study 1 — p95 tăng nhưng exemplar panel không có marker

### Bối cảnh

Dashboard cho thấy p95 checkout tăng mạnh trong 15 phút. Panel exemplar trống dù request rate vẫn cao.

### Điều tra

1. Xác nhận panel p95 dùng histogram metric có data.
2. Mở panel exemplar và kiểm tra query có trỏ đúng bucket series không.
3. Dùng Prometheus/backend exemplar query để kiểm tra time range.
4. Kiểm tra application instrumentation có active span khi histogram observation được ghi không.
5. Kiểm tra exporter/Collector có giữ exemplar.
6. Kiểm tra exemplar storage và giới hạn retention.
7. Xác minh query options hiển thị exemplars đã bật.

### Nguyên nhân khả dĩ

Metric histogram được export bình thường nhưng exemplar generation hoặc exemplar storage chưa được cấu hình. Dashboard p95 đúng; chỉ có đường dẫn drill-down bị thiếu.

### Khắc phục

Sửa instrumentation/export/storage theo phiên bản thực tế, tạo request test có trace context và xác nhận exemplar tồn tại ở backend trước khi kiểm tra Grafana panel.

**Bài học:** p95 có data không chứng minh exemplar đã được tạo hoặc lưu.

---

## 18. Case study 2 — Marker hiển thị nhưng Tempo không tìm thấy trace

### Bối cảnh

Time series có exemplar marker. Click marker mở Tempo nhưng trang báo trace not found.

### Điều tra

- Copy Trace ID từ exemplar raw label.
- So label mapping và URL parameter.
- Kiểm tra datasource UID và tenant.
- Query Tempo trực tiếp theo Trace ID.
- Kiểm tra trace sampling, Collector export errors và ingestion delay.
- Kiểm tra retention của Tempo so với Prometheus exemplar storage.

### Nguyên nhân khả dĩ

Exemplar còn tồn tại trong Prometheus nhưng trace đã bị drop bởi sampling/export hoặc hết retention. Một nguyên nhân khác là label mapping bị cắt/encode sai.

### Khắc phục

Nếu mapping sai, sửa destination. Nếu trace không được lưu, xem lại sampling/export/retention policy theo yêu cầu điều tra. Không mở rộng quyền hoặc tắt sampling trên production chỉ để làm một marker test.

**Bài học:** Exemplar và trace có lifecycle riêng; marker không bảo đảm trace luôn còn tồn tại.

---

## 19. Case study 3 — Trace chỉ có frontend và checkout-api

### Bối cảnh

Exemplar mở được trace, nhưng trace chỉ có root span và một client span; không có spans của payment-api hoặc database.

### Điều tra

1. So Trace ID và parent span IDs.
2. Kiểm tra outbound client instrumentation của checkout-api.
3. Kiểm tra downstream server instrumentation.
4. Kiểm tra W3C context inject/extract.
5. Xem Collector logs/drop counters.
6. Kiểm tra sampling policy ở từng service.
7. Xác nhận các service export cùng trace tới đúng Tempo tenant.

### Nguyên nhân khả dĩ

Một service không propagate context hoặc spans downstream bị drop. Database instrumentation có thể chưa được bật.

### Khắc phục

Sửa instrumentation/context propagation, xác minh parent-child relationships bằng request test mới và thêm smoke test cho downstream span.

**Bài học:** Trace có thể hợp lệ nhưng không đầy đủ; thiếu span không chứng minh dependency không chậm.

---

## 20. Case study 4 — Exemplar mở trace khác environment

### Bối cảnh

Dashboard đang chọn production nhưng click exemplar mở trace thuộc staging.

### Điều tra

- Xem exemplar series labels.
- Kiểm tra Prometheus datasource UID/tenant.
- Kiểm tra trace ID có trùng giữa environments do test fixture không.
- Kiểm tra Tempo datasource/tenant mapping.
- Xem variable interpolation và data link.
- Kiểm tra exporter có gửi metric từ nhiều environments vào cùng series không.

### Nguyên nhân khả dĩ

Metrics label/environment scope không đầy đủ hoặc datasource/tenant mapping không nhất quán. Trace ID link được mở đúng theo ID nhưng ID thuộc dataset khác.

### Khắc phục

Sửa labels và routing ở nguồn, tách tenant/datasource phù hợp, đảm bảo query selector có environment. Test lại với hai request có trace IDs khác nhau.

**Bài học:** Trace ID là định danh trace, không tự chứa authorization hoặc environment context cho dashboard.

---

## 21. Case study 5 — p95 ổn định nhưng một số traces rất chậm

### Bối cảnh

On-call thấy vài traces có root duration trên 5 giây nhưng p95 dashboard vẫn ổn định.

### Điều tra

- Kiểm tra request volume và percentile population.
- Xác định exemplar sampling có chọn một số outliers không.
- So trace operation/route/region.
- Xem latency distribution theo route hoặc status.
- Kiểm tra p99 và bucket tail.
- Xác minh trace sample có thuộc population metrics đang tổng hợp không.

### Nguyên nhân khả dĩ

Outlier hiếm không đủ làm thay đổi p95 tổng; hoặc query metrics đang aggregate quá rộng che một route nhỏ. Exemplar có thể làm nổi bật một request hiếm.

### Khắc phục

Thêm breakdown có cardinality hợp lý theo route/service/region, theo dõi p99 và tail buckets, dùng trace để hiểu outlier nhưng giữ metrics làm cơ sở định lượng.

**Bài học:** Một trace chậm không chứng minh toàn service đang chậm; metrics distribution cho biết mức độ phổ biến.

---

## 22. Case study 6 — Trace duration dài nhưng CPU bình thường

### Bối cảnh

Trace của payment-api có span dài 1,8 giây. CPU container thấp và không có saturation CPU.

### Điều tra

- Xem span timeline và child spans.
- Tìm khoảng chờ không có CPU-intensive operation.
- Kiểm tra connection pool wait, database query, network và queue.
- Đối chiếu DB connection metrics/lock waits.
- Xem retry/backoff events.
- So với trace bình thường.

### Nguyên nhân khả dĩ

Request chờ connection hoặc I/O; span duration là wall-clock elapsed time, không phải CPU time.

### Khắc phục

Tối ưu pool sizing/query/lock hoặc dependency theo evidence. Không tăng CPU limit khi chưa chứng minh CPU là bottleneck.

**Bài học:** Span duration đo thời gian trôi qua; cần metrics khác để phân biệt compute với wait.

---

## 23. Case study 7 — Exemplar marker không xuất hiện trên p95 panel

### Bối cảnh

Metric histogram có exemplars và Tempo có traces, nhưng panel p95 tạo từ `histogram_quantile` không hiển thị marker.

### Điều tra

- Xác nhận exemplar có gắn với bucket series.
- Kiểm tra panel p95 có phải biểu thức tổng hợp không.
- Tạo panel riêng query bucket series có exemplar.
- Bật exemplar display/query options.
- Xem datasource/plugin hỗ trợ retrieval cho query đó không.

### Nguyên nhân

Exemplar được lưu trên series nguồn; biểu thức percentile tổng hợp không nhất thiết giữ hoặc truy xuất exemplar markers.

### Khắc phục

Tách percentile panel và exemplar-source panel, dùng cùng time picker/variables. Giữ đường drill-down rõ ràng.

**Bài học:** Không giả định marker của raw histogram sẽ tự đi theo mọi phép tổng hợp PromQL.

---

## 24. Case study 8 — Link exemplar hoạt động với Editor nhưng lỗi Viewer

### Bối cảnh

Editor click marker mở Tempo. Viewer thấy marker nhưng link báo Access denied.

### Điều tra

- Xác nhận cùng Trace ID và destination.
- So datasource permissions.
- Kiểm tra folder/dashboard role.
- Kiểm tra tenant headers và identity mapping.
- Kiểm tra quyền Explore/trace detail.
- Xác định viewer có được phép xem trace chứa dữ liệu đó không.

### Nguyên nhân

Dashboard visibility và datasource/tenant permissions là các lớp quyền khác nhau. Editor có quyền rộng hơn Viewer.

### Khắc phục

Cấp quyền tối thiểu nếu Viewer cần trace access; nếu không, cung cấp workflow escalation. Không dùng Admin credential hoặc public link để vượt quyền.

**Bài học:** Luồng correlation phải hoạt động trong ranh giới quyền của người nhận, không chỉ với người tạo dashboard.

---

## 25. Thực hành A — Xác minh histogram và percentile

**Mục tiêu:** Tạo metric panels để xác nhận latency tăng trước khi điều tra exemplar.

### Chuẩn bị

- Grafana staging.
- Prometheus datasource test.
- Histogram latency của một service.
- Traffic test đủ để tạo observations.
- Quyền Explore/Inspect.

### Các bước

1. Ghi metric name, unit và labels thực tế.
2. Query bucket series trong Explore.
3. Xác nhận các bucket `le` tồn tại và cumulative.
4. Tạo Time series panel request rate.
5. Tạo p50/p95/p99 từ histogram.
6. Tạo panel error ratio cùng service/environment.
7. Cố định time range và variables.
8. Tạo traffic bình thường trong môi trường test.
9. Ghi baseline p50/p95/p99 và request rate.
10. Tạo tải chậm có kiểm soát trong test, chẳng hạn delay ở downstream mock.
11. Quan sát tail latency và histogram buckets.
12. Xác nhận unit và No data semantics.
13. Lưu query và evidence đã sanitize.

### Tiêu chí đạt

Người học chứng minh p95/p99 tăng trên metrics population, giải thích được histogram bucket và không dùng một trace đơn lẻ thay cho percentile.

---

## 26. Thực hành B — Xác minh exemplar từ application tới Prometheus

**Mục tiêu:** Kiểm tra exemplar có được tạo và lưu ở backend.

### Các bước

1. Chọn một request test có tracing instrumentation.
2. Ghi Trace ID từ trace context ở môi trường test.
3. Xác nhận trace được export tới Tempo.
4. Xác nhận histogram measurement được ghi khi span context active.
5. Kiểm tra SDK/client exemplar support và filter/reservoir.
6. Kiểm tra Collector/exporter không loại exemplar.
7. Query metric histogram trong Prometheus.
8. Dùng exemplar API/tool của backend để xem exemplar trong time range.
9. So Trace ID trong exemplar với trace đã lưu.
10. Kiểm tra timestamp exemplar và span timeline.
11. Lặp lại nhiều requests để đánh giá exemplar sampling.
12. Ghi backend/client/SDK versions và kết quả.

### Tiêu chí đạt

Có bằng chứng một exemplar được lưu với Trace ID hợp lệ và trace tương ứng tồn tại trong Tempo. Nếu không đạt, chỉ rõ hop đầu tiên bị mất.

---

## 27. Thực hành C — Cấu hình Grafana và mở trace từ marker

**Mục tiêu:** Tạo đường đi từ Prometheus exemplar marker sang Tempo.

### Các bước

1. Xác nhận Prometheus và Tempo datasources đã hoạt động.
2. Ghi UID của từng datasource.
3. Mở cấu hình Prometheus datasource.
4. Tìm phần Exemplars/trace destinations.
5. Map chính xác label name chứa Trace ID.
6. Chọn internal link tới Tempo datasource hoặc destination đã được phê duyệt.
7. Lưu cấu hình và xác nhận query metrics vẫn hoạt động.
8. Tạo panel Time series cho histogram bucket có exemplar.
9. Bật exemplar display/query option nếu có.
10. Dùng cùng time range với p95 panel.
11. Chạy test traffic và đợi scrape/ingestion.
12. Chọn marker và kiểm tra Trace ID.
13. Mở Tempo trace và xác nhận đúng trace.
14. Lặp lại bằng Viewer identity.
15. Ghi UI labels/version vì các menu có thể khác nhau.

### Tiêu chí đạt

Marker xuất hiện, link mở đúng Trace ID trong Tempo, và Viewer chỉ truy cập dữ liệu trong phạm vi được cấp.

---

## 28. Thực hành D — Điều tra latency tăng end-to-end

**Mục tiêu:** Kết hợp metric, exemplar, trace, logs và deployment annotation để xác định bottleneck có bằng chứng.

### Kịch bản

Trong staging, tạo một đợt latency tăng ở payment dependency. Không tác động production. Có sẵn:
- Histogram latency.
- Request/error metrics.
- Exemplars.
- Tempo traces.
- Loki logs.
- Deployment annotations.

### Các bước

1. Ghi baseline p50/p95/p99 và request rate.
2. Kích hoạt tình huống test có kiểm soát.
3. Xác định thời điểm p95 tăng.
4. Chọn exemplar marker trong time range đó.
5. Mở trace và xác nhận service/operation.
6. Xác định root span và critical path.
7. Ghi span chậm nhất trên đường phụ thuộc.
8. Mở logs theo Trace ID/service/time.
9. Đối chiếu dependency metrics như DB latency/pool wait hoặc downstream request duration.
10. So deployment annotation/config change.
11. Viết ít nhất hai giả thuyết cạnh tranh.
12. Chỉ rõ evidence hỗ trợ và evidence bác bỏ từng giả thuyết.
13. Đưa ra kết luận confirmed/likely/inconclusive.
14. Thực hiện khắc phục trong test theo hướng dẫn lab.
15. Xác nhận p95/p99 và dependency metrics hồi phục.
16. Tạo request mới, click exemplar mới và xác minh trace link vẫn hoạt động.
17. Lưu report đã redacted.

### Tiêu chí đạt

Báo cáo có chuỗi bằng chứng metric → exemplar → trace → logs/dependency metrics, phân biệt symptom/location/root cause và xác nhận sau khắc phục.

---

## 29. Bài tập tổng hợp — Điều tra p95 checkout tăng sau release

### Đề bài

Một release mới của hệ thống checkout vừa được triển khai. Dashboard hiển thị:
- p50 gần như không đổi.
- p95 tăng gấp ba.
- p99 tăng mạnh hơn p95.
- Request rate ổn định.
- Error ratio chỉ tăng nhẹ.
- Exemplars xuất hiện trên histogram bucket panel.
- Một số exemplar mở Tempo trace có payment-api/database spans dài.
- Loki có log connection pool wait ở một phần requests.
- Deployment annotation đánh dấu release mới.

Người học cần lập kế hoạch điều tra, thu thập bằng chứng và đề xuất bước tiếp theo.

### Yêu cầu

1. Xác định scope: environment, service, route, region, time range.
2. Xác nhận histogram metric và query p50/p95/p99.
3. Giải thích vì sao p50 ổn định nhưng tail tăng.
4. Kiểm tra exemplar markers và Trace ID.
5. Xác nhận trace có đúng environment/service.
6. So ít nhất ba traces chậm với traces bình thường cùng operation.
7. Tìm critical path và span dài.
8. Đối chiếu logs có connection pool wait.
9. Kiểm tra database pool utilization, wait time, query duration và saturation.
10. Kiểm tra deployment version trong trace resource attributes.
11. Đề xuất ít nhất hai giả thuyết nguyên nhân.
12. Nêu bằng chứng có thể bác bỏ mỗi giả thuyết.
13. Phân biệt correlation theo thời gian với quan hệ nhân quả.
14. Đề xuất cách giảm tác động/rollback trong môi trường phù hợp.
15. Định nghĩa tiêu chí xác nhận sau khắc phục.
16. Kiểm tra Viewer access và redaction evidence.

### Mẫu báo cáo đầu ra

~~~text
Incident:
  [ID / title]

Scope:
  environment:
  service:
  route:
  region:
  time range:

Metrics:
  p50:
  p95:
  p99:
  request rate:
  error ratio:

Exemplar:
  source series:
  timestamp:
  trace ID: [redacted]

Trace:
  root span:
  critical path:
  slow span:
  deployment version:

Logs:
  matching event:
  frequency/context:

Dependencies:
  database/pool/network metrics:

Hypotheses:
  H1:
  evidence for:
  evidence against:
  H2:
  evidence for:
  evidence against:

Conclusion:
  confirmed / likely / inconclusive

Action and validation:
  owner:
  change:
  expected recovery:
  retest evidence:
~~~

### Tiêu chí chấm

| Tiêu chí | Đạt khi |
| --- | --- |
| Metrics | Dùng percentile/histogram đúng population và window |
| Exemplars | Xác nhận Trace ID và timestamp |
| Traces | Tìm critical path, không chỉ span dài nhất |
| Logs | Đối chiếu theo context và thời gian |
| Dependency | Có metrics bổ sung để xác minh |
| Reasoning | Có giả thuyết và bằng chứng bác bỏ |
| Security | Viewer scope và redaction đúng |
| Recovery | Có retest metrics và trace mới |

---

## 30. Câu hỏi tự kiểm tra

### Câu 1 — Metrics
Metric p95 cho biết điều gì trong một cửa sổ thời gian?

### Câu 2 — Histogram
Vì sao bucket của classic histogram là cumulative?

### Câu 3 — Percentile
p99 có phải latency của một request duy nhất không?

### Câu 4 — Exemplar
Exemplar nối metrics và traces bằng cách nào?

### Câu 5 — Cardinality
Vì sao không nên thêm Trace ID làm label thông thường của metric?

### Câu 6 — Representative sample
Một exemplar có phải luôn là request p95 không?

### Câu 7 — Trace context
Trace context cần được propagate qua những thành phần nào?

### Câu 8 — W3C
Header traceparent giúp truyền thông tin gì?

### Câu 9 — Sampling
Vì sao exemplar có thể tồn tại nhưng Tempo không tìm thấy trace?

### Câu 10 — Instrumentation
Grafana có tự sinh exemplar khi panel được bật tùy chọn Exemplars không?

### Câu 11 — SDK
Những thành phần nào cần kiểm tra khi OpenTelemetry tạo exemplar?

### Câu 12 — Storage
Vì sao cần kiểm tra exemplar storage ở Prometheus/backend?

### Câu 13 — Query
Vì sao p95 query và exemplar source query có thể cần hai panels riêng?

### Câu 14 — Histogram query
Trong classic histogram, label le biểu diễn điều gì?

### Câu 15 — Grafana mapping
Điều gì xảy ra nếu exemplar label name trong Grafana không khớp tên label thực?

### Câu 16 — Internal link
Internal link tới Tempo cần những điều kiện nào?

### Câu 17 — Critical path
Vì sao không thể cộng duration của mọi spans để suy ra root duration?

### Câu 18 — Wall-clock
Span duration khác CPU time thế nào?

### Câu 19 — Logs
Logs bổ sung bằng chứng gì khi trace cho thấy database span chậm?

### Câu 20 — Annotations
Deployment annotation có tự chứng minh release là nguyên nhân không?

### Câu 21 — Missing span
Trace thiếu downstream span có chứng minh downstream không chậm không?

### Câu 22 — Tail latency
Vì sao một số traces rất chậm nhưng p95 tổng vẫn ổn định?

### Câu 23 — Error ratio
Tại sao không ép empty denominator thành zero healthy?

### Câu 24 — Freshness
Cần so sánh timestamp nào khi kiểm tra exemplar và trace?

### Câu 25 — Retention
Prometheus exemplar retention và Tempo trace retention có cần đồng bộ không?

### Câu 26 — Permissions
Vì sao Editor mở trace được nhưng Viewer có thể bị Access denied?

### Câu 27 — Security
Những dữ liệu nào không nên đưa vào exemplar labels?

### Câu 28 — Dashboard
Dashboard điều tra latency nên có những nhóm panel nào?

### Câu 29 — End-to-end
Một luồng metric → exemplar → trace đạt yêu cầu khi nào?

### Câu 30 — Root cause
Vì sao không nên kết luận root cause chỉ dựa trên một exemplar?

---

## 31. Đáp án tham khảo

1. p95 là ước lượng percentile 95 của latency observations trong population, scope và time window được query; khoảng 95% observations nằm ở hoặc dưới giá trị đó theo định nghĩa percentile.
2. Mỗi bucket le chứa số observations có giá trị nhỏ hơn hoặc bằng giới hạn đó; bucket sau bao gồm observations của các bucket trước.
3. Không. p99 là thống kê phân bố, không phải một request cụ thể.
4. Exemplar gắn một observation/sample với metadata như Trace ID để người dùng mở trace liên quan.
5. Trace ID gần như thay đổi theo từng request, tạo cardinality cực cao và làm TSDB index/storage/query tốn kém.
6. Không. Exemplar là mẫu được chọn; nó có thể là request chậm nhưng không tự động là chính xác p95.
7. Từ inbound request qua service handler, outbound HTTP/gRPC, downstream server và async messaging/queue nếu có.
8. Trace ID, parent span ID và trace flags để downstream tiếp tục cùng trace context theo W3C Trace Context.
9. Sampling/drop, exporter/Collector failure, ingestion delay, retention hoặc tenant mismatch có thể làm trace không còn trong Tempo.
10. Không. Application/SDK/exporter/backend phải tạo và lưu exemplar; Grafana chỉ truy vấn/hiển thị và tạo link.
11. Histogram instrument, active span context, exemplar filter/reservoir, SDK/exporter, Collector translation và backend storage.
12. Vì exemplar có thể bị tắt, giới hạn, hết retention hoặc bị loại trong export/scrape; Grafana không thể hiển thị dữ liệu chưa được lưu.
13. p95 là biểu thức tổng hợp, còn exemplar thường gắn với source bucket/observation series; không phải mọi aggregation đều giữ marker.
14. le là giới hạn bucket; giá trị bucket đếm cumulative observations nhỏ hơn hoặc bằng giới hạn.
15. Marker có thể không có link đúng hoặc tạo URL/Trace ID rỗng/sai.
16. Mapping label đúng, Tempo datasource UID/tenant đúng, trace tồn tại và người xem có quyền truy vấn.
17. Spans có thể lồng nhau hoặc chạy song song; tổng duration của chúng có thể đếm trùng thời gian.
18. Span duration là elapsed wall-clock time, có thể gồm chờ I/O/network/lock; CPU time chỉ đo thời gian xử lý CPU.
19. Logs có thể cho timeout, retry, pool wait, exception và context tại thời điểm span chậm; cần đối chiếu tần suất.
20. Không. Nó chỉ cho tương quan thời gian; cần trace/metrics/logs/config/DB evidence để xác nhận quan hệ nhân quả.
21. Không. Instrumentation, propagation, sampling hoặc Collector có thể thiếu spans.
22. Outliers có thể hiếm hoặc thuộc route/region nhỏ; p95 tổng vẫn có thể không thay đổi nhiều.
23. Empty denominator/telemetry missing không chứng minh không có lỗi; zero healthy có thể che mất dữ liệu.
24. Exemplar timestamp, metric sample timestamp, trace start/end và log event timestamps; xem clock skew/ingestion delay.
25. Cần thiết kế tương thích với thời gian điều tra; nếu trace hết hạn trước exemplar, link sẽ hỏng.
26. Dashboard/folder permissions khác datasource/tenant/trace detail permissions.
27. PII, user/order IDs, tokens, session IDs, request IDs và URL/query parameters nhạy cảm.
28. Overview rate/error/p95; latency percentiles/histogram; exemplar source; dependency metrics; logs; deployment annotations.
29. Metric query có dữ liệu đúng, exemplar được lưu với Trace ID hợp lệ, click mở đúng trace, Viewer permissions đúng và có evidence end-to-end.
30. Một exemplar chỉ là mẫu; cần nhiều traces, metrics population, logs và dependency evidence để xác nhận nguyên nhân và phạm vi.

---

## 32. Checklist nghiệm thu luồng metric → exemplar → trace

### A. Metrics và histogram

- [ ] Metric latency có tên/unit/labels được ghi rõ.
- [ ] Classic histogram có bucket/count/sum phù hợp hoặc native histogram được hỗ trợ.
- [ ] Bucket semantics cumulative được hiểu đúng.
- [ ] p50/p95/p99 query dùng đúng scope và time window.
- [ ] Request rate và error ratio dùng cùng service/environment.
- [ ] Không dùng Trace ID làm metric label thông thường.
- [ ] No data/zero/denominator zero được phân biệt.
- [ ] Query step/rate window phù hợp scrape interval.

### B. Instrumentation và exemplar

- [ ] SDK/client version hỗ trợ exemplar.
- [ ] Histogram observation được ghi trong active trace context.
- [ ] Exemplar filter/reservoir được kiểm tra.
- [ ] Trace context propagation hoạt động qua downstream.
- [ ] Exemplar có label Trace ID đúng tên.
- [ ] Exporter/Collector giữ exemplar.
- [ ] Prometheus/backend lưu exemplar trong time range.
- [ ] Exemplar timestamp/Trace ID được xác minh.

### C. Tempo và trace

- [ ] Tempo datasource/tenant hoạt động.
- [ ] Trace ID trong exemplar có trace tương ứng.
- [ ] Trace có root span.
- [ ] Downstream parent/child relationships hợp lệ.
- [ ] Critical path được xác định.
- [ ] Span duration không bị nhầm với CPU time.
- [ ] Sampling/retention/ingestion delay được hiểu.
- [ ] So sánh nhiều traces khi cần xác nhận pattern.

### D. Grafana dashboard và links

- [ ] Prometheus datasource UID đúng.
- [ ] Exemplar label mapping đúng.
- [ ] Tempo destination đúng datasource/URL.
- [ ] Exemplar markers bật ở panel phù hợp.
- [ ] p95 panel và exemplar source panel dùng cùng time picker/variables.
- [ ] Marker mở đúng Trace ID.
- [ ] Logs links và deployment annotations có context phù hợp.
- [ ] Unit/legend/title mô tả đúng semantics.
- [ ] Không giả định marker có trên mọi biểu thức aggregate.

### E. Điều tra và bằng chứng

- [ ] Có baseline p50/p95/p99 và request/error rate.
- [ ] Có time range và service/environment scope.
- [ ] Có exemplar timestamp/Trace ID đã redacted.
- [ ] Có trace critical path/slow span evidence.
- [ ] Có logs hoặc dependency metrics hỗ trợ.
- [ ] Có giả thuyết cạnh tranh và evidence bác bỏ.
- [ ] Symptom/location/root cause được phân biệt.
- [ ] Có validation sau khắc phục.

### F. Bảo mật và vận hành

- [ ] Viewer truy cập được đúng datasource/tenant.
- [ ] Không đưa PII/secrets vào exemplar labels.
- [ ] Trace/log exports đã redacted.
- [ ] Prometheus exemplar retention và Tempo retention được xem xét.
- [ ] Không thay đổi production sampling/load ngoài policy.
- [ ] Dashboard changes được review/provision theo ownership.
- [ ] Có runbook khi marker không xuất hiện hoặc trace không tìm thấy.
- [ ] Có owner cho instrumentation, metrics, traces và dashboard.

---

## 33. Tổng kết và tài liệu tham khảo

### 33.1. Quy trình ghi nhớ

~~~text
1. Metrics phát hiện tail latency tăng
        |
        v
2. Histogram xác định phân bố và scope
        |
        v
3. Exemplar cung cấp Trace ID mẫu
        |
        v
4. Grafana mở trace tương ứng trong Tempo
        |
        v
5. Trace xác định critical path và span chậm
        |
        v
6. Logs + dependency metrics + annotations kiểm chứng
        |
        v
7. Kết luận, khắc phục và retest
~~~

### 33.2. Những nguyên tắc quan trọng

- Metrics định lượng hiện tượng; trace giải thích một request; exemplar nối hai tín hiệu.
- Histogram là cơ sở tính percentile; exemplar không phải percentile sample được bảo đảm.
- Trace ID chỉ nằm trong exemplar/context, không phải metric label thông thường.
- Trace context propagation phải liên tục qua các service.
- Exemplar có thể tồn tại nhưng trace không còn do sampling/export/retention.
- p95 query và exemplar source query có thể cần hai panels khác nhau.
- Span duration là elapsed time, không phải CPU time.
- Một trace đơn lẻ không đủ xác nhận root cause.
- Dashboard filters không thay thế datasource/tenant authorization.
- Chỉ kết luận sau khi có evidence và retest end-to-end.

### 33.3. Tài liệu tham khảo

Các liên kết sau là tài liệu chính thức để đối chiếu với phiên bản SDK, Prometheus, Grafana, Loki và Tempo đang triển khai:

- [Grafana — Prometheus data source and exemplars](https://grafana.com/docs/grafana/latest/datasources/prometheus/)
- [Grafana — Configure data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [Prometheus — Exemplars](https://prometheus.io/docs/prometheus/latest/feature_flags/#exemplars-storage)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [OpenTelemetry — Metrics API](https://opentelemetry.io/docs/specs/otel/metrics/api/)
- [OpenTelemetry — Exemplars](https://opentelemetry.io/docs/specs/otel/metrics/data-model/#exemplars)
- [OpenTelemetry — Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/)
- [Grafana Loki — Query logs](https://grafana.com/docs/loki/latest/query/)
- [Grafana Loki — LogQL metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/)

Tên menu, cấu hình exemplar destination, exemplar query behavior, storage flags/limits và SDK APIs có thể thay đổi theo Grafana/Prometheus/Tempo/SDK version. Kiểm tra tài liệu đúng phiên bản trước khi áp dụng cấu hình vào môi trường thật.

### 33.4. Thông điệp kết thúc

Một quy trình điều tra latency tốt không dừng ở câu “p95 đang cao”. Nó trả lời được:
- Tình trạng tăng bắt đầu khi nào và ảnh hưởng tới service/route nào?
- Histogram cho thấy tail latency thay đổi ra sao?
- Exemplar nào cung cấp trace mẫu?
- Trace chỉ ra span/dependency nào nằm trên critical path?
- Logs và dependency metrics có xác nhận giả thuyết?
- Sau thay đổi, metrics và traces mới có chứng minh hệ thống hồi phục?

Khi người vận hành có thể đi từ **metric → exemplar → trace → bằng chứng dependency → retest**, Grafana trở thành điểm điều phối điều tra giữa các tín hiệu quan sát, thay vì chỉ là nơi hiển thị biểu đồ.
