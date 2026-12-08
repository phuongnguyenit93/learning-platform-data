# Thiết kế trang tổng quan sức khỏe cho một dịch vụ

Một đội vận hành có hàng chục dashboard nhưng khi checkout chậm, người trực vẫn phải mở nhiều tab để tìm xem service nào đang có lỗi, request rate có thay đổi không, latency tăng ở endpoint nào và dependency nào đang ảnh hưởng người dùng. Một trang tổng quan sức khỏe cho dịch vụ giải quyết câu hỏi đầu tiên: **dịch vụ đang hoạt động ra sao ngay lúc này, điều gì đang thay đổi và nên điều tra ở đâu tiếp theo?**

Dashboard ứng dụng tốt không phải một bộ sưu tập biểu đồ. Nó là giao diện điều tra có thứ tự: bắt đầu từ sức khỏe tổng thể và các chỉ số người dùng cảm nhận, sau đó thu hẹp theo endpoint, instance hoặc dependency, cuối cùng dẫn tới logs và traces để tìm bằng chứng. Mỗi panel phải trả lời một câu hỏi vận hành rõ ràng.

Bài học thuộc chương **Dashboard ứng dụng** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Bài này tập trung vào thiết kế một trang tổng quan sức khỏe cho **một dịch vụ**, từ chọn chỉ số, bố cục, truy vấn đến drilldown và vận hành dashboard.

Sau bài học, bạn có thể:

- Xác định người xem và câu hỏi vận hành dashboard cần trả lời.
- Dùng RED (Rate, Errors, Duration) làm nền tảng quan sát sức khỏe dịch vụ; bổ sung USE (Utilization, Saturation, Errors) khi cần xem tài nguyên.
- Định nghĩa SLI/SLO, error ratio, latency percentiles và error budget với cửa sổ thời gian rõ ràng.
- Thiết kế bố cục từ overview tới endpoint/dependency và chi tiết instance.
- Chọn đúng Stat, Time series, Bar gauge, Heatmap, Table, State timeline, Logs và Traces panels.
- Tạo variables cho environment, cluster, namespace và service; hiểu All, multi-value và refresh behavior.
- Dùng links, annotations và Explore để chuyển từ tín hiệu tổng hợp sang logs/traces.
- Kiểm soát quyền truy cập, provisioning, UID và hiệu năng dashboard.
- Hoàn thành lab xây dựng dashboard sức khỏe dịch vụ có tiêu chí nghiệm thu.

## 1. Dashboard sức khỏe dịch vụ trả lời câu hỏi nào?

### 1.1. Xác định người xem trước khi chọn biểu đồ

Một dashboard có thể phục vụ nhiều vai trò, nhưng cần xác định **người dùng chính** để chọn mức chi tiết:

| Người xem | Câu hỏi chính | Mức hiển thị phù hợp |
| --- | --- | --- |
| On-call/SRE | Service có đang ảnh hưởng người dùng? Bắt đầu từ đâu? | Sức khỏe, RED, SLO, lỗi, latency, drilldown |
| Developer | Endpoint/dependency nào có vấn đề? | Route, status code, version, traces và logs |
| Team lead | Chất lượng dịch vụ có ổn định theo thời gian? | SLO, error budget, xu hướng, release markers |
| Platform engineer | Hạ tầng có gây ra vấn đề cho service? | CPU, memory, saturation, queue, connection pool |

Không cố hiển thị mọi thông tin cho mọi người trong cùng một màn hình. Overview phục vụ triage; dashboard chuyên sâu hoặc Explore phục vụ điều tra tiếp.

### 1.2. Chuyển câu hỏi thành panel

Trước khi tạo panel, viết câu hỏi mà panel phải trả lời:

- Người dùng có đang gặp lỗi không? → Error ratio và request rate.
- Request có chậm hơn bình thường không? → p50/p95/p99 latency.
- Vấn đề tập trung ở route nào? → Error/latency theo route.
- Một instance có bất thường không? → Rate/error/latency theo instance.
- Dependency nào đang làm chậm request? → Client spans và dependency metrics.
- Sự cố bắt đầu sau release nào? → Deploy annotations và version breakdown.
- Có đủ dữ liệu để kết luận không? → No-data state, scrape health, trace/log availability.

Một panel chỉ nên trả lời một câu hỏi chính. Nếu panel có nhiều series nhưng không giúp phân biệt nguyên nhân, hãy tách nó hoặc chuyển sang một dashboard chi tiết hơn.

### 1.3. Phạm vi dashboard là một service

Dashboard này nên có một **service identity** rõ ràng. Các chiều thường dùng:

- Environment: production, staging, development.
- Cluster/region: nơi workload đang chạy.
- Namespace: vùng triển khai.
- Service: service được theo dõi.
- Version/revision: phiên bản đang phát hành.
- Route/operation: endpoint hoặc operation name đã chuẩn hóa.

Service có thể chạy nhiều replicas/instances; overview thường tổng hợp tất cả instances. Dashboard cần cho phép drilldown khi aggregate cho thấy bất thường.

### 1.4. Phân biệt dashboard tổng quan và dashboard chuyên biệt

| Dashboard | Mục đích | Ví dụ |
| --- | --- | --- |
| Service health overview | Triage nhanh cho một service | Checkout health |
| Endpoint/API detail | Phân tích route và status code | API latency by route |
| Dependency detail | Điều tra database, queue, downstream | Inventory dependency |
| Infrastructure detail | Xem CPU, memory, saturation | Kubernetes workload |
| SLO/reliability | Theo dõi mục tiêu và error budget | Checkout availability SLO |

Trang overview có thể chứa liên kết tới các dashboard chi tiết. Không nhồi mọi biểu đồ CPU, JVM, database, queue, endpoint và trace vào một trang đầu tiên.

## 2. Chọn tín hiệu nền tảng: RED và USE

### 2.1. RED cho sức khỏe ứng dụng

RED là cách tổ chức các chỉ số chính của một service:

| Chữ | Chỉ số | Câu hỏi |
| --- | --- | --- |
| Rate | Số requests/operations mỗi giây | Có bao nhiêu yêu cầu đang đi qua service? |
| Errors | Số lỗi hoặc tỷ lệ lỗi | Bao nhiêu yêu cầu thất bại? |
| Duration | Thời lượng xử lý | Người dùng phải chờ bao lâu? |

Đây là nhóm phù hợp cho hàng đầu của dashboard sức khỏe dịch vụ vì nó gần với trải nghiệm người dùng. Cần thống nhất định nghĩa request, error và duration giữa metrics, alerts và SLO.

### 2.2. Rate: lưu lượng theo thời gian

Rate cho biết service có đang nhận traffic, traffic tăng/giảm bất thường hay không. Với counter tổng số requests, dùng `rate()` hoặc `irate()` phù hợp thay vì hiển thị raw counter:

```promql
sum(
  rate(http_requests_total{
    service=~"$service",
    environment=~"$environment"
  }[5m])
)
```

Đây là ví dụ với metric và labels minh họa. Tên thực tế có thể là `http_server_request_duration_seconds_count`, `http_server_requests_total` hoặc tên do instrumentation đặt. Hãy xác nhận metric trong Prometheus trước khi đưa vào dashboard.

`rate()` tính tốc độ trung bình mỗi giây trong cửa sổ; counter reset được xử lý. Với dashboard tổng quan, cửa sổ 5 phút thường làm mượt nhiễu ngắn hạn. Cửa sổ ngắn hơn phản ứng nhanh hơn nhưng dao động lớn hơn.

### 2.3. Errors: count và ratio

Error count cho biết số lỗi tuyệt đối. Error ratio cho biết tỷ lệ lỗi trên tổng requests:

\[
\text{Error ratio}=\frac{\text{Failed requests}}{\text{All requests}}
\]

Ví dụ PromQL giả định label `status_code` dùng HTTP status:

```promql
sum(rate(http_requests_total{
  service=~"$service",
  environment=~"$environment",
  status_code=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service=~"$service",
    environment=~"$environment"
  }[5m])),
  1e-9
)
```

Trong ví dụ này, error được định nghĩa là HTTP 5xx. Một ứng dụng có thể cần tính thêm một số 4xx nghiệp vụ hoặc RPC status; không tự động coi mọi 4xx là lỗi server. Ghi rõ error policy trong panel description và dùng cùng định nghĩa cho SLI/alert.

Nếu không có traffic, ratio không có ý nghĩa. Dùng No data/No traffic state rõ ràng thay vì hiển thị 0% lỗi như thể đã xác nhận service khỏe.

### 2.4. Duration: latency percentiles

Latency cần xem phân phối, không chỉ trung bình. p50 mô tả trải nghiệm điển hình; p95/p99 làm lộ tail latency mà một nhóm request nhỏ phải chịu.

Với Prometheus histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service=~"$service",
      environment=~"$environment"
    }[5m])
  )
)
```

Thay `0.95` bằng `0.50` hoặc `0.99` để lấy p50/p99. Với nhiều services hoặc routes trong cùng query, giữ thêm label trong `sum by (le, service, route)` để tính percentile riêng cho từng nhóm.

**Không lấy trung bình các p95 của từng instance** để tạo p95 toàn service. Phải aggregate histogram buckets trước rồi mới gọi `histogram_quantile()`. Nếu metric là summary quantile, không thể aggregate quantiles giữa instances theo cách tương tự histogram.

### 2.5. USE cho tài nguyên và saturation

USE hữu ích khi RED cho thấy service có vấn đề và người trực cần kiểm tra tài nguyên:

| Chữ | Chỉ số | Ví dụ |
| --- | --- | --- |
| Utilization | Mức sử dụng tài nguyên | CPU usage / CPU limit |
| Saturation | Công việc chờ hoặc backlog | Queue depth, pending requests, throttling |
| Errors | Lỗi liên quan tài nguyên | OOM, connection failures, disk errors |

Không cần đưa mọi USE metrics lên trang đầu. Chọn những tài nguyên có liên hệ thực tế với service: CPU throttling, memory pressure, thread pool, connection pool, queue depth hoặc database connections.

### 2.6. RED và USE bổ sung nhau

RED mô tả **kết quả mà service tạo ra**. USE mô tả **tình trạng tài nguyên mà service phụ thuộc**. CPU cao không tự chứng minh người dùng bị ảnh hưởng; latency tăng trong khi CPU thấp có thể gợi ý chờ network, queue hoặc dependency.

Khi điều tra:

1. Bắt đầu từ RED để xác nhận symptom.
2. Phân tách theo route/status/version.
3. Kiểm tra USE của workload và dependencies liên quan.
4. Mở traces để tìm đoạn chờ.
5. Mở logs để đọc lỗi cụ thể.

## 3. SLI, SLO và error budget trên dashboard

### 3.1. SLI là đại lượng đo được

**Service Level Indicator (SLI)** là phép đo định lượng chất lượng dịch vụ theo góc nhìn người dùng hoặc hợp đồng dịch vụ. Ví dụ:

- Availability SLI: tỷ lệ requests hợp lệ thành công.
- Latency SLI: tỷ lệ requests hoàn tất dưới ngưỡng đã chọn.
- Freshness SLI: tỷ lệ dữ liệu được cập nhật trong thời gian yêu cầu.

Định nghĩa SLI cần có:

- Event population: requests nào được tính?
- Good event: điều kiện nào được coi là tốt?
- Bad event: điều kiện nào được coi là xấu?
- Window: cửa sổ đánh giá.
- Exclusions: health checks, synthetic tests hoặc traffic nội bộ có bị loại không?

Nếu thiếu những điều kiện này, cùng một dashboard có thể cho hai nhóm kết quả khác nhau dù truy vấn không đổi.

### 3.2. SLO là mục tiêu trong một cửa sổ

Ví dụ:

```text
Service: checkout
Availability SLO: 99.9%
Window: rolling 30 days
Good event: request hợp lệ không trả 5xx
Bad event: request hợp lệ trả 5xx
```

Đây chỉ là ví dụ minh họa. SLO thực tế cần được thống nhất với product/service owner. Không chọn 99.9% chỉ vì đó là con số phổ biến.

### 3.3. Error budget

Với availability SLO 99.9%, error budget theo tỷ lệ là:

\[
1-0.999=0.001=0.1\%
\]

Trong cửa sổ có 1.000.000 requests thuộc population, budget lý thuyết là 1.000 bad events. Nếu đã có 700 bad events, còn 300 bad events trong cửa sổ đó, theo đúng định nghĩa ví dụ.

Dashboard nên hiển thị:

- SLO target.
- SLI hiện tại trong cửa sổ.
- Error budget còn lại hoặc tỷ lệ budget đã tiêu thụ.
- Burn rate nếu có.
- Time window và event population rõ ràng.

Không hiển thị một số phần trăm “availability” mà không nói cửa sổ và population.

### 3.4. Latency SLI

Ví dụ latency SLI: tỷ lệ requests hợp lệ hoàn tất trong 300 ms:

\[
\text{Latency SLI}=
\frac{\text{Requests có duration}\leq 300ms}
{\text{Tổng requests hợp lệ}}
\]

Đây là một SLI theo ngưỡng (threshold-based), khác với p95 latency. p95 là percentile của phân phối; latency SLI là tỷ lệ events nằm dưới một ngưỡng. Có thể dùng cả hai trên dashboard nhưng phải ghi rõ ý nghĩa.

### 3.5. Burn rate

Burn rate cho biết tốc độ tiêu thụ error budget so với tốc độ cho phép để đạt SLO trong cửa sổ. Với SLO 99.9%, error budget fraction là 0.001. Nếu error ratio thực tế là 0.5%, burn rate:

\[
\text{Burn rate}=\frac{0.005}{0.001}=5
\]

Burn rate 5 nghĩa là tiêu thụ budget nhanh gấp 5 lần tốc độ trung bình cho phép. Đây là tín hiệu về tốc độ suy giảm reliability, không phải số lượng errors.

Một dashboard overview có thể hiển thị burn rate ngắn hạn và dài hạn; alerting policy cần được thiết kế riêng theo mức độ tác động và cửa sổ SLO.

## 4. Time range, refresh và dashboard variables

### 4.1. Time range quyết định ý nghĩa của biểu đồ

Một dashboard phải làm rõ khoảng thời gian đang xem. Các lựa chọn phổ biến:

| Time range | Mục đích |
| --- | --- |
| Last 15 minutes | Triage sự cố đang diễn ra |
| Last 1 hour | Xem xu hướng gần và tác động của thay đổi |
| Last 6 hours | So sánh các giai đoạn trong ca trực |
| Last 24 hours | Nhìn mẫu traffic theo chu kỳ ngày |
| Last 7 days | So sánh xu hướng tuần |
| Rolling 30 days | SLI/SLO và error budget nếu định nghĩa theo tháng |

Không dùng một time range duy nhất cho mọi panel nếu ý nghĩa khác nhau. Ví dụ p95 latency vận hành có thể dùng cửa sổ rate 5 phút trong dashboard time range 1 giờ; SLO 30 ngày cần query window riêng hoặc recording rule.

### 4.2. Auto refresh và khoảng lấy mẫu

Refresh quá nhanh có thể tạo tải query lớn mà không giúp dữ liệu mới hơn scrape interval hoặc ingestion delay. Chọn refresh theo:

- Scrape interval và độ trễ ingest.
- Tốc độ biến động của service.
- Chi phí query và số panels.
- Vai trò dashboard (NOC live view hay phân tích xu hướng).

Một lựa chọn khởi đầu thường là 30 giây hoặc 1 phút cho service overview; dashboard phân tích dài hạn có thể không cần auto refresh. Đây là điểm khởi đầu, không phải quy tắc cho mọi hệ thống.

### 4.3. Dashboard variables tạo một mẫu dùng lại

Thứ tự biến thường nên là:

1. `environment`
2. `cluster`
3. `namespace`
4. `service`
5. `route` (nếu cần drilldown)

Biến phía trên lọc tập giá trị của biến phía dưới. Ví dụ, khi đổi environment sang staging, danh sách cluster/service cần cập nhật theo staging.

### 4.4. Ví dụ query cho Prometheus variables

Trong Prometheus datasource, Grafana variable query có thể dùng cú pháp `label_values()` ở các phiên bản hỗ trợ:

```text
environment:
label_values(http_requests_total, environment)

cluster:
label_values(http_requests_total{environment=~"$environment"}, cluster)

namespace:
label_values(http_requests_total{
  environment=~"$environment",
  cluster=~"$cluster"
}, namespace)

service:
label_values(http_requests_total{
  environment=~"$environment",
  cluster=~"$cluster",
  namespace=~"$namespace"
}, service)
```

Metric và label names trong ví dụ cần được thay theo schema thực tế. Với datasource/plugin version mới, query editor có thể cung cấp các loại variable query khác; dùng UI hiện hành để chọn label values và metric selector.

### 4.5. Multi-value và All

Nếu variable cho phép nhiều giá trị, dùng regex matcher trong PromQL:

```promql
http_requests_total{
  environment=~"$environment",
  service=~"$service"
}
```

Nếu variable chỉ cho phép một giá trị, equality matcher có thể rõ ràng hơn. Khi bật Include All, cấu hình Custom all value là `.*` nếu query dùng regex matcher. Không dùng All value `.*` với equality matcher vì nó sẽ tìm giá trị label đúng bằng chuỗi `.*`.

### 4.6. Refresh behavior

Chọn refresh variables theo cách dữ liệu thay đổi:

- **On dashboard load:** phù hợp cho danh sách service/namespace thường xuyên thay đổi.
- **On time range change:** dùng khi danh sách giá trị phụ thuộc time range, chẳng hạn labels chỉ xuất hiện trong khoảng đang xem.
- **Never:** dùng cho biến tĩnh được quản trị thủ công.

Không refresh mọi variable liên tục mỗi vài giây nếu danh sách labels lớn. Variable query có thể tốn tài nguyên và làm dashboard tải chậm.

### 4.7. Hiển thị biến để người trực biết phạm vi

Giữ các biến quan trọng như environment/service ở đầu dashboard. Có thể ẩn biến kỹ thuật ít cần thao tác, nhưng cần mô tả rõ phạm vi lọc. Tránh để dashboard hiển thị production trong khi người dùng tưởng đang xem staging.

## 5. Bố cục dashboard: từ sức khỏe tới điều tra

### 5.1. Hàng đầu: nhận biết tình trạng trong vài giây

Hàng đầu nên trả lời ba câu hỏi:

- Service có traffic không?
- Lỗi có vượt mức bình thường không?
- Latency có đang vượt mục tiêu không?

Một bố cục khởi đầu:

| Panel | Nội dung | Visualization |
| --- | --- | --- |
| Service status | Healthy / Degraded / No traffic / No data | Stat |
| Request rate | Requests per second | Time series hoặc Stat |
| Error ratio | % lỗi trong cửa sổ ngắn | Stat |
| p95 latency | ms hoặc s | Stat |
| SLO / budget | SLI hiện tại, budget còn lại | Stat hoặc Gauge |

Không gán Healthy chỉ dựa vào một query trả 0 errors. Cần kiểm tra traffic, scrape health và data freshness; phân biệt No traffic với No data.

### 5.2. Hàng hai: xu hướng RED

Đặt Rate, Errors và Duration theo cùng time axis để người trực thấy thay đổi đồng thời:

- Request rate tăng cùng error ratio có thể cho thấy overload hoặc một đợt traffic mới.
- Latency tăng nhưng rate ổn định có thể gợi ý dependency hoặc saturation.
- Rate giảm đột ngột có thể do outage, routing hoặc telemetry gap.
- Error count tăng nhưng ratio ổn định có thể chỉ do traffic tăng.

Dùng cùng time range và timezone để tránh so sánh lệch.

### 5.3. Hàng ba: phân tách theo route và dependency

Các panel phù hợp:

- Top routes theo request rate.
- Routes có error ratio cao.
- Routes có p95/p99 latency cao.
- Dependency request rate/error/duration.
- Bảng endpoint có data link sang dashboard chi tiết hoặc Explore.

Giới hạn số series. Nếu route labels có path chứa ID động, chuẩn hóa route template như `/orders/{id}`; nếu không, cardinality và legend có thể tăng rất lớn.

### 5.4. Hàng cuối: tài nguyên và release context

Đặt USE metrics và deploy annotations ở phần dưới:

- CPU usage/throttling.
- Memory working set/limit hoặc OOM events.
- Connection pool active/idle/waiting.
- Queue depth/backlog.
- Pod/instance availability.
- Deployment/version markers.

Những panel này giúp giải thích RED, nhưng không nên chiếm vị trí cao hơn symptom người dùng cảm nhận.

### 5.5. Sơ đồ bố cục tham khảo

```text
┌─────────────────────────────────────────────────────────────┐
│ Environment | Cluster | Namespace | Service | Time range     │
├─────────────────────────────────────────────────────────────┤
│ Service status | RPS | Error % | p95 latency | SLO budget    │
├─────────────────────────────────────────────────────────────┤
│ Request rate over time       | Error ratio over time         │
│ Latency p50/p95/p99          | Latency distribution/heatmap  │
├─────────────────────────────────────────────────────────────┤
│ Top routes by error/latency  | Dependency health              │
│ Route details table          | Trace/log drilldown            │
├─────────────────────────────────────────────────────────────┤
│ CPU / throttling             | Memory / OOM                   │
│ Queue / pool saturation      | Deployments / annotations      │
└─────────────────────────────────────────────────────────────┘
```

Đây là bố cục logic, không phải yêu cầu dùng đúng số cột hoặc kích thước. Sắp xếp lại theo câu hỏi thường gặp của service.

## 6. Chọn visualization và cách trình bày panel

### 6.1. Stat

Dùng **Stat** cho một giá trị tóm tắt trong khoảng hiện tại hoặc giá trị cuối cùng:

- Request rate hiện tại.
- Error ratio.
- p95 latency.
- SLO compliance.
- Active instances.

Stat nên có:

- Unit rõ ràng: req/s, %, ms, s, bytes, count.
- Decimals phù hợp.
- Thresholds có ý nghĩa và gắn với SLO/operational policy.
- Description ghi query window và cách tính.
- No value/No data behavior rõ ràng.

Không dùng Stat cho dữ liệu cần hiểu xu hướng; dùng Time series nếu người xem cần biết giá trị tăng lúc nào.

### 6.2. Time series

Dùng Time series để xem xu hướng theo thời gian:

- RPS và error ratio.
- p50/p95/p99 latency.
- CPU/memory/queue.
- Request duration của từng dependency.

Đặt legend có tên series dễ hiểu. Đơn vị phải đồng nhất; không trộn seconds và milliseconds trên cùng một trục nếu không giải thích. Nếu series khác scale lớn, cân nhắc trục riêng hoặc panel riêng.

### 6.3. Heatmap

Heatmap phù hợp cho phân phối latency theo histogram buckets qua thời gian. Nó giúp thấy tail latency và dịch chuyển phân phối mà một đường p95 không thể hiện đầy đủ.

Ví dụ query histogram buckets:

```promql
sum by (le) (
  rate(http_request_duration_seconds_bucket{
    service=~"$service",
    environment=~"$environment"
  }[5m])
)
```

Chọn Heatmap visualization và cấu hình bucket format theo dữ liệu Prometheus histogram. Nếu panel không nhận bucket series như mong muốn, kiểm tra query format và mapping; không dùng Heatmap chỉ vì dữ liệu là số.

### 6.4. Bar gauge

Dùng Bar gauge để so sánh một tập giá trị hiện tại:

- CPU usage theo instance.
- Error ratio theo route.
- Queue depth theo worker.
- Active connections theo pool.

Sắp xếp theo giá trị giảm dần và giới hạn top N. Cần hiển thị tên instance/route đủ rõ; không đưa hàng trăm series vào một gauge panel.

### 6.5. Table

Table phù hợp để điều tra chi tiết và tạo data links:

| Service/Route | RPS | Error % | p95 | Action |
| --- | ---: | ---: | ---: | --- |
| GET /catalog | 120 | 0.1% | 85 ms | Explore |
| POST /orders | 45 | 2.4% | 680 ms | Trace |

Ví dụ là dữ liệu minh họa. Có thể dùng transformations để join query results hoặc organize fields, nhưng tránh biến một bảng đơn giản thành pipeline transformations khó bảo trì.

### 6.6. State timeline và annotations

State timeline phù hợp cho trạng thái theo thời gian như:

- Deployment rollout status.
- Pod ready/unready.
- Circuit breaker open/closed.
- Queue consumer state.
- Maintenance window.

Annotations đánh dấu deploy, rollback, incident hoặc config change. Marker giúp liên hệ thời gian, nhưng không chứng minh quan hệ nhân quả.

### 6.7. Logs và Traces panels

Logs panel cho biết sự kiện cụ thể, còn Traces panel cho biết cấu trúc một request:

- Logs: message, severity, service, trace ID, request ID.
- Traces: waterfall, parent-child, span status, duration, attributes.

Đặt link từ panel tổng quan tới Explore hoặc dashboard chuyên sâu. Không nhúng một trace cố định vào overview rồi để người xem nhầm nó đại diện cho mọi requests.

### 6.8. Thresholds và màu sắc

Thresholds phải phản ánh SLO hoặc ngưỡng vận hành đã thống nhất:

- Error ratio: cảnh báo khi vượt error policy.
- p95: so với latency objective.
- CPU: theo limit/capacity và thời gian duy trì.
- Queue depth: theo khả năng xử lý backlog.

Không đặt cùng một ngưỡng cho tất cả services nếu workload và SLO khác nhau. Dùng màu có chủ đích và kèm nhãn chữ; không chỉ dựa vào màu để truyền đạt tình trạng.

### 6.9. No data, null và zero

Ba trạng thái này khác nhau:

- **Zero:** query có dữ liệu và giá trị bằng 0.
- **Null:** có điểm thời gian nhưng giá trị rỗng/không xác định.
- **No data:** query không trả series/điểm nào trong phạm vi.

Không chuyển No data thành 0 một cách máy móc. Ví dụ, không có request metrics có thể là không traffic, scrape lỗi, service chưa chạy hoặc label filter sai. Hãy dùng panel phụ kiểm tra target health hoặc traffic để giải thích.

### 6.10. Panel title, description và unit

Đặt tên theo đại lượng và phạm vi, ví dụ:

- `Request rate — req/s`
- `5xx error ratio — last 5m`
- `p95 request duration — ms`
- `CPU throttling — by pod`

Panel description nên ghi query window, population, metric assumptions, threshold và liên kết tới tài liệu SLO nếu có. Tránh title chung như `Overview 1`, `Graph` hoặc `Value`.

## 7. Xây dựng các panel RED bằng PromQL

Các query dưới đây dùng metric names và labels minh họa. Trước khi sử dụng, kiểm tra metric thật trong Prometheus Explore; tên metric, label keys và error semantics có thể khác theo SDK/exporter.

### 7.1. Tổng request rate

```promql
sum(
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
```

`$__rate_interval` tự chọn cửa sổ rate phù hợp với scrape interval và khoảng hiển thị của Grafana. Nếu datasource/version không hỗ trợ macro này, dùng một range vector rõ ràng như `[5m]` và điều chỉnh theo tần suất scrape.

### 7.2. Request rate theo route

```promql
sum by (route) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
```

Route phải được chuẩn hóa thành route template, ví dụ `/orders/{id}`. Tránh label chứa URL path với ID thực tế.

### 7.3. Error ratio toàn service

```promql
sum(rate(http_requests_total{
  environment=~"$environment",
  service=~"$service",
  status_code=~"5.."
}[$__rate_interval]))
/
clamp_min(
  sum(rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])),
  1e-9
)
```

Đặt Unit = Percent (0.0–1.0) hoặc Percent (0–100) tương ứng với cách Grafana format giá trị. Không nhân 100 nếu panel unit đã tự đổi fraction sang phần trăm.

### 7.4. Error ratio theo route

```promql
sum by (route) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service",
    status_code=~"5.."
  }[$__rate_interval])
)
/
clamp_min(
  sum by (route) (
    rate(http_requests_total{
      environment=~"$environment",
      service=~"$service"
    }[$__rate_interval])
  ),
  1e-9
)
```

Để tránh top route có traffic rất thấp gây ratio cao nhưng ít tác động, hãy xem đồng thời RPS/error count. Có thể đặt minimum request threshold trong query hoặc filter kết quả.

### 7.5. p95 latency theo route

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket{
      environment=~"$environment",
      service=~"$service"
    }[$__rate_interval])
  )
)
```

Đặt Unit = seconds hoặc chuyển sang milliseconds trong panel bằng field unit/scale. Giữ bucket label `le` trong aggregation; bỏ nó sẽ làm histogram_quantile không tính đúng.

### 7.6. p50, p95 và p99 trên cùng panel

Có thể tạo ba query cùng histogram buckets, mỗi query dùng quantile khác nhau. Đặt legend tường minh `p50`, `p95`, `p99`. Nếu dùng nhiều query cùng một panel, đảm bảo mỗi query có cùng time range và service selector.

### 7.7. SLO latency threshold ratio

Nếu histogram có bucket đúng tại 300 ms, tỷ lệ request dưới ngưỡng có thể được tính:

```promql
sum(rate(http_request_duration_seconds_bucket{
  environment=~"$environment",
  service=~"$service",
  le="0.3"
}[$__rate_interval]))
/
clamp_min(
  sum(rate(http_request_duration_seconds_count{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])),
  1e-9
)
```

Query chỉ đúng nếu bucket `le="0.3"` thực sự tồn tại và metric count dùng cùng event population. Nếu histogram buckets không có ranh giới đúng, cần dùng bucket phù hợp hoặc recording rule được thiết kế cho SLI; không nội suy chính xác từ bucket không tồn tại.

### 7.8. Instance count và availability

Một service có thể có requests thành công nhưng chỉ còn một replica hoạt động. Theo dõi số instances/targets:

```promql
count(up{
  job=~"$service",
  environment=~"$environment"
} == 1)
```

Metric labels và job naming cần khớp scrape configuration. Đối chiếu số targets hiện có với desired replicas từ Kubernetes metrics nếu cần. Đừng dùng riêng Prometheus target count để khẳng định application readiness.

### 7.9. CPU utilization và throttling

Query minh họa CPU usage theo pod:

```promql
sum by (pod) (
  rate(container_cpu_usage_seconds_total{
    namespace=~"$namespace",
    pod=~"$service-.*",
    container!="",
    image!=""
  }[$__rate_interval])
)
```

Kết quả có đơn vị CPU cores đang sử dụng. Nếu muốn utilization theo limit, cần chia cho CPU limit tương ứng và đảm bảo hai query có cùng labels/granularity. Metric container có thể khác giữa cAdvisor, kubelet và platform.

### 7.10. Recording rules cho query lặp lại

Nếu dashboard có nhiều panels dùng cùng phép tính error ratio hoặc latency histogram, có thể tạo recording rules ở Prometheus để tính trước. Ví dụ:

```yaml
groups:
  - name: service-health
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: sum by (environment, service) (
          rate(http_requests_total[5m])
        )
      - record: service:http_errors:rate5m
        expr: sum by (environment, service) (
          rate(http_requests_total{status_code=~"5.."}[5m])
        )
```

Đây là ví dụ cần kiểm tra label schema, rule evaluation interval và naming convention của nhóm. Dashboard có thể dùng recording rules để giảm query cost; thay đổi rule cần review và deploy qua cấu hình Prometheus được quản trị.

## 8. Transformations và cách tổng hợp dữ liệu

### 8.1. Khi nào cần transformation?

Transformations xử lý kết quả query trong Grafana để tạo bảng hoặc visualization dễ đọc. Dùng khi cần:

- Join hai query results theo service/route/instance.
- Organize fields và đổi display names.
- Reduce time series thành một giá trị hiện tại.
- Filter fields/rows.
- Sort hoặc limit top N.
- Convert labels thành columns.

Nếu có thể tính đúng ở PromQL/LogQL/TraceQL, thường nên giữ logic ở datasource để kết quả có thể tái sử dụng và kiểm tra độc lập.

### 8.2. Join theo key ổn định

Ví dụ muốn tạo bảng route có RPS và p95:

- Query A trả route và RPS.
- Query B trả route và p95.
- Transformation join by field dùng route làm key.
- Organize fields để đặt thứ tự cột và tên hiển thị.

Hai query phải dùng cùng route normalization và cùng filter environment/service. Nếu một query có route `/orders/123` còn query kia có `/orders/{id}`, join sẽ thất bại hoặc tạo hàng thiếu.

### 8.3. Reduce

Reduce chuyển time series thành một giá trị hoặc một tập giá trị theo calculation như Last, Mean, Max, Min. Dùng Last cho Stat hiện tại; dùng Max khi câu hỏi là peak trong time range. Không dùng Mean cho p95 series rồi gọi kết quả là p95 của cả khoảng.

### 8.4. Organize fields

Organize fields có thể:

- Đổi tên field.
- Ẩn field kỹ thuật.
- Sắp xếp cột.
- Giữ các trường quan trọng cho data links.

Không ẩn Trace ID/route/service fields nếu data link cần chúng. Sau khi sửa transformation, kiểm tra lại link và panel query.

### 8.5. Merge và join không giống nhau

Merge ghép các series/frames theo cấu trúc dữ liệu mà Grafana nhận được; join theo field ghép các rows dựa trên key. Nếu kết quả có nhiều rows trùng key hoặc time fields không tương thích, bảng có thể nhân dòng hoặc tạo nulls. Kiểm tra input frames trước khi thêm transformation.

### 8.6. Tránh transformation chain khó hiểu

Một panel có nhiều transformation liên tiếp có thể khiến kết quả khó debug. Đặt tên query rõ (A, B với alias có ý nghĩa), giữ transformation tối thiểu, ghi description và kiểm tra panel ở cả single-service lẫn All selection. Nếu logic quá phức tạp, chuyển sang recording rule hoặc query rõ ràng hơn.

## 9. Drilldown: từ dashboard tới logs và traces

### 9.1. Dashboard link và panel link

Dashboard link phù hợp để chuyển sang một dashboard liên quan, ví dụ từ Checkout health sang Checkout API details. Panel link mở một dashboard/URL từ panel context. Data link gắn vào một field/series/row cụ thể, thích hợp để mở route, instance hoặc Trace ID đang chọn.

| Loại link | Dùng khi |
| --- | --- |
| Dashboard link | Chuyển sang dashboard khác với cùng service/environment |
| Panel link | Mở trang điều tra gắn với panel |
| Data link | Truyền giá trị của series/row đang chọn |
| Derived field | Tạo link từ field log như Trace ID |
| Explore link | Mở query đã điền sẵn trong Explore |

### 9.2. Link từ route table sang dashboard chi tiết

Trong route table, cấu hình data link lấy giá trị route từ row đang chọn và truyền vào dashboard API details. Giữ environment, cluster, namespace và service để dashboard đích có cùng phạm vi.

Ví dụ URL pattern minh họa:

```text
/d/checkout-api/checkout-api-details?var-environment=production&var-service=checkout&var-route=%2Forders%2F%7Bid%7D
```

Đây là mẫu đường dẫn; thay dashboard UID và biến theo dashboard thật. Encode route đúng cách để dấu `/`, `{}`, query characters không làm sai URL.

### 9.3. Link từ log tới trace

Loki datasource có thể cấu hình Derived fields để trích `trace_id` và tạo internal link tới Tempo. Log line cần chứa Trace ID đúng format, datasource đích phải đúng UID/tenant và trace phải tồn tại. Derived field tạo link tới giá trị đã trích; nó không tạo trace hoặc đảm bảo trace được lưu.

Nếu log chỉ có `request_id`, không gửi nó vào Tempo như thể đó là Trace ID. Hãy tìm request ID trong Loki hoặc mở request console hiểu ID đó.

### 9.4. Link từ trace tới logs

Tempo datasource có thể cấu hình Trace to logs trỏ tới Loki. Tag mapping phải khớp labels của Loki; time shifts cần đủ rộng quanh span; filter by trace ID/span ID chỉ hoạt động khi log records có các IDs tương ứng.

Một link chỉ lọc theo thời gian có thể trả logs của request khác. Hãy kiểm tra Trace ID, Span ID, service và tenant trước khi coi log line thuộc đúng span.

### 9.5. LogQL panel cho service

Ví dụ truy vấn logs của service:

```logql
{service_name=~"$service", environment=~"$environment"}
  |= "error"
```

Nếu label names khác, điều chỉnh selector. Có thể parse JSON để filter severity:

```logql
{service_name=~"$service", environment=~"$environment"}
  | json
  | level="error"
```

Không đưa trace ID, request ID hoặc user ID có cardinality cao thành Loki stream labels chỉ để dashboard filter.

### 9.6. TraceQL panel/search cho service

Ví dụ tìm traces có span Error từ service:

```traceql
{ resource.service.name =~ "$service" && status = error }
```

Ví dụ tìm traces có duration lớn hơn 1 giây:

```traceql
{ resource.service.name =~ "$service" && trace:duration > 1s }
```

Đảm bảo resource attribute name đúng với spans thật và Tempo datasource hỗ trợ TraceQL. Dùng Explore để kiểm tra query trước khi đưa vào dashboard.

### 9.7. Giữ ngữ cảnh giữa các tín hiệu

Một drilldown hữu ích cần giữ:

- Environment/tenant.
- Service và namespace.
- Time range hoặc khoảng thời gian quanh event.
- Route/operation nếu có.
- Trace ID hoặc request ID khi có dữ liệu.

Nếu dashboard link làm mất time range, người trực có thể mở logs nhưng không thấy event. Kiểm tra URL/data link sau khi save dashboard và thử từ một row/series thực.

## 10. Annotations, alerting, quyền truy cập và provisioning

### 10.1. Annotations tạo mốc ngữ cảnh

Annotations có thể ghi nhận:

- Deploy/release bắt đầu và kết thúc.
- Rollback.
- Thay đổi cấu hình.
- Incident start/mitigation/resolution.
- Maintenance window.

Một annotation tốt có timestamp, loại sự kiện, service/version và link tới release/incident record nếu được phép. Không ghi secrets, token hoặc dữ liệu khách hàng vào annotation.

Đặt annotations trên panels RED để người xem so thời điểm thay đổi với rate/error/latency. Một sự kiện xảy ra trước symptom chỉ là mối liên hệ thời gian; cần đối chiếu nhiều bằng chứng để kết luận nguyên nhân.

### 10.2. Threshold của panel không phải alert rule

Thresholds trong visualization chủ yếu đổi cách hiển thị giá trị. Chúng không tự gửi notification và không thay thế alert rule.

Alert rule cần có:

- Query và điều kiện rõ.
- Evaluation interval.
- Pending period/for duration để tránh alert theo spike ngắn.
- Labels như service, environment, severity.
- Annotations mô tả symptom và runbook.
- Contact point/notification policy được quản trị riêng.

Dashboard nên liên kết tới alert rule/runbook nếu có. Tránh tạo hai định nghĩa error ratio khác nhau giữa dashboard và alert; tốt nhất dùng cùng recording rule hoặc cùng query contract.

### 10.3. Quyền truy cập theo folder và datasource

Dashboard sức khỏe production có thể chứa thông tin nhạy cảm về topology, logs, traces, URL nội bộ và hoạt động người dùng. Cần quản lý:

- Quyền xem folder/dashboard theo team hoặc role.
- Quyền chỉnh sửa dashboard theo owner.
- Quyền truy cập datasource Loki/Tempo/Prometheus.
- Tenant và data source permissions nếu dùng multi-tenant.
- Quyền xem logs/traces chi tiết theo chính sách dữ liệu.

Ẩn một panel hoặc variable không phải cơ chế bảo mật. Người dùng có quyền truy vấn datasource có thể truy cập dữ liệu theo quyền backend của họ. Kiểm tra quyền ở cả Grafana và hệ thống nguồn.

### 10.4. Datasource UID ổn định

Dashboard JSON thường tham chiếu datasource bằng UID. Đặt UID tường minh và ổn định cho Prometheus, Loki, Tempo; tránh chỉ dựa vào display name. Khi đổi tên datasource hoặc triển khai qua môi trường, kiểm tra lại UID và mapping.

Ví dụ cấu hình datasource có UID:

```yaml
apiVersion: 1
datasources:
  - name: Prometheus - production
    uid: prometheus-prod
    type: prometheus
    access: proxy
    url: http://prometheus.monitoring.svc:9090
    isDefault: true
```

Đây là cấu hình minh họa; URL, authentication, TLS và access mode phải theo môi trường. Không đưa mật khẩu hoặc token thật vào ví dụ/dashboard JSON.

### 10.5. Provisioning dashboard từ file

Với dashboard được quản trị bằng Git/configuration management, có thể dùng file provisioning:

```yaml
apiVersion: 1
providers:
  - name: service-dashboards
    orgId: 1
    folder: Application Services
    type: file
    disableDeletion: false
    editable: false
    options:
      path: /var/lib/grafana/dashboards/services
```

Provider trên minh họa cách Grafana nạp dashboards từ thư mục. Đường dẫn phải tồn tại trong container/host Grafana và file dashboard phải có JSON hợp lệ.

Một số metadata dashboard nên được quản lý rõ:

```json
{
  "uid": "checkout-health",
  "title": "Checkout Service Health",
  "tags": ["service-health", "checkout", "production"],
  "timezone": "browser",
  "refresh": "30s",
  "time": {
    "from": "now-1h",
    "to": "now"
  }
}
```

Đây là một fragment minh họa, không phải dashboard JSON đầy đủ. Dashboard cần có panels, datasource references, variables và schema phù hợp với Grafana version triển khai.

### 10.6. Quy trình thay đổi dashboard

1. Chỉnh dashboard ở môi trường phát triển hoặc file source được quản trị.
2. Review query, UID, variables, links, permissions và panel descriptions.
3. Export/commit JSON hoặc cập nhật file source theo quy trình.
4. Deploy vào staging; kiểm tra datasource mapping và data availability.
5. Kiểm tra dashboard ở time ranges ngắn/dài và single/multi-value variables.
6. Publish vào folder production theo quyền được cấp.
7. Theo dõi dashboard load time và query errors sau rollout.

Nếu datasource/dashboard được provisioned và UI chỉ đọc, cập nhật source of truth; không dựa vào thay đổi UI tạm thời.

### 10.7. Owner và tài liệu vận hành

Mỗi dashboard production nên có:

- Owner/team.
- Mô tả service và environment.
- Link runbook.
- Link SLO/SLI definition.
- Danh sách datasource/UID.
- Contact hoặc escalation path theo quy trình tổ chức.
- Ngày review gần nhất nếu dashboard thay đổi thường xuyên.

Dashboard không có owner dễ trở thành nơi lưu các query cũ và threshold đã lỗi thời.

## 11. Hiệu năng và khả năng bảo trì

### 11.1. Giảm số lượng query không cần thiết

Một dashboard có 30 panels, mỗi panel chạy 3 queries và refresh mỗi 10 giây có thể tạo tải lớn. Tối ưu bằng cách:

- Chỉ giữ panels phục vụ câu hỏi vận hành.
- Dùng recording rules cho phép tính lặp lại/nặng.
- Giới hạn time range và series.
- Dùng query type phù hợp: Range cho xu hướng, Instant cho một giá trị hiện tại.
- Tránh duplicate queries giống nhau ở nhiều panels khi có thể dùng shared query/recording rule.

### 11.2. Dùng $__rate_interval và Min interval hợp lý

`$__rate_interval` giúp chọn range vector phù hợp với scrape interval và query resolution. Nếu cửa sổ rate nhỏ hơn khoảng cách giữa samples, rate có thể không có đủ điểm để tính.

Min interval/max data points ảnh hưởng độ phân giải truy vấn. Đặt quá thấp có thể tạo nhiều điểm và tải cao; đặt quá cao có thể làm mất chi tiết spike. Kiểm tra query inspector và dữ liệu thực khi chỉnh.

### 11.3. Cardinality của labels

Không đưa giá trị duy nhất theo request/user/order vào metric labels. Những label có cardinality cao làm tăng số time series, memory và chi phí query. Các ví dụ thường cần tránh:

- request_id, trace_id, span_id.
- user_id, session_id, order_id.
- URL path chứa ID động.
- raw SQL hoặc exception message.

Dùng route template, service, environment, status class và các dimensions có số lượng kiểm soát được. Trace ID nên nằm trong exemplars/correlation hoặc logs/traces theo thiết kế phù hợp.

### 11.4. Giới hạn top N và legend

Panel route/dependency nên giới hạn Top N theo rate/error/latency. Dùng legend gọn, alias có ý nghĩa và tránh hiển thị cả pod UID/hash nếu người trực không cần.

Nếu cần xem toàn bộ instances, dùng Table hoặc dashboard chi tiết thay vì nhồi hàng trăm series lên một Time series panel.

### 11.5. Repeat panels và variables

Repeat panels theo service/instance có thể tiện khi so sánh một nhóm nhỏ. Nhưng nhiều giá trị variable có thể nhân số panels và query lên rất nhanh. Đặt giới hạn số selections, tránh repeat theo mọi route nếu route cardinality lớn.

### 11.6. Query caching và dashboard load

Dashboard time range dài, nhiều users và refresh liên tục có thể tạo tải đồng thời. Cân nhắc query caching ở datasource/backend nếu phù hợp; giảm refresh cho dashboard dài hạn; ưu tiên recording rules; và đo load time thay vì chỉ đo số panels.

### 11.7. Kiểm tra bằng Query Inspector

Khi panel chậm hoặc lỗi:

1. Mở Inspect/Query inspector.
2. Xem query thực sau khi variables/macros được interpolate.
3. Kiểm tra time range, step, max data points và response size.
4. Xác định query nào chậm nhất.
5. Thử query trực tiếp trong datasource Explore.
6. Thu hẹp selector/time range hoặc dùng recording rule nếu cần.

Không kết luận datasource chậm chỉ từ thời gian render toàn dashboard; panel có thể chờ nhiều queries hoặc transformation phía Grafana.

## 12. Kiểm tra chất lượng dashboard trước khi đưa vào vận hành

### 12.1. Metric contract

Mỗi metric panel cần biết:

- Metric type (counter, gauge, histogram, summary).
- Unit.
- Label keys và cardinality.
- Scope (service, route, instance, region).
- Error/success definition.
- Scrape/recording interval.

Nếu metric name có vẻ đúng nhưng label schema khác, query có thể trả No data mà không có lỗi cú pháp.

### 12.2. Kiểm tra consistency

So sánh:

- RPS toàn service với tổng RPS theo route.
- Error count với error ratio và request volume.
- p95 theo route với p95 tổng service.
- Availability SLI với error policy.
- Dashboard query với alert rule/recording rule.

Không kỳ vọng tổng p95 route bằng p95 toàn service; quantiles không cộng được. Nhưng request counts theo route có thể đối chiếu tổng nếu population/labels không bị loại.

### 12.3. No traffic và telemetry failure

Nếu request rate = 0:

- Kiểm tra target up và scrape health.
- Kiểm tra service có được deploy/routing không.
- Kiểm tra time range và environment/service variables.
- Kiểm tra metric name/label selector.

Nếu target down hoặc metrics mất, dashboard phải thể hiện tình trạng telemetry/No data, không hiển thị Healthy chỉ vì error ratio không có mẫu.

### 12.4. Kiểm tra biến ở mọi trạng thái

Thử:

- Một environment, một service.
- All services nếu được cho phép.
- Multi-value selection.
- Không có dữ liệu trong time range.
- Thay đổi time range sau khi dashboard đã tải.
- Variable dependent (cluster → namespace → service).

Đảm bảo All value, regex matcher và variable refresh hoạt động nhất quán trên tất cả panels.

### 12.5. Kiểm tra link và quyền

Click thử:

- Dashboard link và panel link.
- Data link từ route/instance row.
- Logs/Trace links.
- Runbook/SLO links.

Kiểm tra các links giữ đúng environment, service, tenant và time range; user không có quyền không được xem dữ liệu nguồn qua một link vô tình mở rộng phạm vi.

### 12.6. Kiểm tra panel rendering

Xem dashboard ở:

- Màn hình laptop và màn hình lớn.
- Dark/light theme nếu nhóm dùng cả hai.
- Time range ngắn và dài.
- Nhiều series và ít series.
- No data và query error.

Tránh title bị cắt, legend trùng, unit không rõ, trục bị scale gây hiểu nhầm hoặc màu threshold không nhất quán.

## 13. Tình huống điều tra: checkout chuyển sang trạng thái degraded

**Kịch bản giả định:** người trực nhận được phản ánh một số khách hàng không tạo được đơn hàng. Dashboard checkout cho thấy:

| Chỉ số | Trước sự cố | Hiện tại |
| --- | ---: | ---: |
| Request rate | 80 req/s | 82 req/s |
| 5xx error ratio | 0,1% | 4,8% |
| p95 latency | 240 ms | 1.420 ms |
| Active instances | 6 | 6 |
| CPU utilization | 45% | 48% |

Các con số chỉ dùng minh họa. Chúng gợi ý service vẫn nhận traffic và replicas vẫn tồn tại; lỗi/latency tăng trong khi CPU gần như ổn định. Không thể kết luận nguyên nhân chỉ từ bảng này.

### 13.1. Xác nhận symptom bằng RED

1. Chọn environment production và service checkout.
2. Đặt time range 1 giờ, refresh 30 giây.
3. So request rate trước và trong sự cố.
4. Xác nhận error ratio tăng trên cùng event population.
5. So p95/p99 latency và xem thời điểm bắt đầu tăng.
6. Kiểm tra no-data/target health để loại trừ telemetry gap.

### 13.2. Thu hẹp theo route

Mở Top routes by error ratio và route details table. Giả sử POST /orders có error ratio cao, trong khi GET /catalog bình thường. Điều này thu hẹp phạm vi vào luồng tạo đơn.

Kiểm tra đồng thời request volume; một route có 1 lỗi trên 1 request có ratio 100% nhưng impact khác route có hàng trăm lỗi mỗi giây.

### 13.3. Kiểm tra USE và dependencies

CPU không tăng đáng kể, nên không có bằng chứng rõ về CPU saturation. Kiểm tra:

- Connection pool active/waiting.
- Database latency và connection errors.
- Inventory dependency error/latency.
- Queue backlog hoặc timeout.
- Pod restarts và memory pressure.

Nếu connection pool waiting tăng cùng p95, đây là giả thuyết cần kiểm chứng bằng traces/logs.

### 13.4. Drilldown sang traces và logs

Từ route table, mở Explore hoặc dashboard endpoint details giữ nguyên service/environment/time range. Tìm traces có status Error hoặc duration cao. Mở một trace, đọc critical path và span details; sau đó mở Logs for this span nếu đã cấu hình.

Log có thể cho thấy `connection acquisition timed out`; trace có thể cho thấy span database client chờ gần hết thời gian request. Cần kiểm tra metrics connection pool để xác nhận đó là pattern trên nhiều requests.

### 13.5. Kiểm tra release annotations

Nếu annotation cho thấy release mới được triển khai ngay trước khi latency tăng:

- So sánh version mới/cũ theo error ratio và p95.
- Xem rollout timeline và instance count.
- Kiểm tra cấu hình connection pool hoặc timeout thay đổi.
- Đối chiếu logs và traces trước/sau release.

Mốc deploy là một manh mối. Chỉ kết luận release gây lỗi khi có bằng chứng nhất quán; nếu cần rollback, thực hiện theo quy trình change/incident của tổ chức.

### 13.6. Kết luận vận hành có căn cứ

Nhận định tốt:

> “Checkout vẫn nhận traffic và có đủ sáu instances được scrape. Error ratio và p95 tăng tập trung ở POST /orders. CPU gần như không đổi; connection pool waiting tăng và traces cho thấy database client span kéo dài. Cần kiểm tra thay đổi connection pool/configuration trong release gần nhất và xác nhận bằng metrics/database logs.”

Nhận định chưa được chứng minh:

> “CPU không cao nên hạ tầng không liên quan” hoặc “release gần nhất chắc chắn là nguyên nhân.”

Dashboard overview giúp xác định nơi điều tra; bằng chứng nguyên nhân cần được xác minh qua nhiều tín hiệu.

## 14. Bài thực hành: xây dựng dashboard sức khỏe cho một service

### Mục tiêu và điều kiện lab

Tạo một dashboard Grafana cho service mẫu `checkout` có:

- Variables environment, cluster, namespace, service.
- Hàng đầu hiển thị service status, request rate, error ratio, p95 latency và SLO/budget.
- Time series RED và một panel latency distribution.
- Bảng routes/dependencies để drilldown.
- USE panels phù hợp.
- Links tới Loki/Tempo Explore.
- Annotations release/incident.
- Quyền truy cập, UID và provisioning được kiểm tra.

Điều kiện:

- Grafana có quyền tạo dashboard trong folder lab.
- Prometheus datasource trả metrics cho service mẫu.
- Nếu có, Loki và Tempo datasource chứa logs/traces tương ứng.
- Người học có quyền đọc datasource và cấu hình dashboard lab.

Nếu chưa có telemetry thật, có thể dựng dashboard bằng query giả lập/CSV test datasource theo quy định lab, nhưng phải đánh dấu **SIMULATED/NOT_VERIFIED**. Không tuyên bố các panels đã được kiểm chứng với Prometheus/Loki/Tempo production.

### Phần A — Xác định metric contract

1. Ghi tên service, owner, environment và datasource UID.
2. Xác định metric request counter và label keys thực tế.
3. Xác định metric histogram/summary latency và unit.
4. Ghi định nghĩa error: HTTP 5xx, RPC errors hay business failures.
5. Xác định event population của availability/latency SLI.
6. Ghi SLO target, rolling window và error budget policy đã được owner xác nhận; nếu chưa có, đánh dấu NOT_DEFINED.
7. Kiểm tra route labels đã chuẩn hóa và không chứa ID động.
8. Kiểm tra service/route labels có cardinality phù hợp.

### Phần B — Tạo dashboard và variables

9. Tạo dashboard trong folder Application Services (lab).
10. Đặt title rõ như `Checkout Service Health` và UID ổn định nếu dashboard được provision.
11. Tạo variable `environment` từ label values.
12. Tạo variable `cluster` phụ thuộc environment.
13. Tạo variable `namespace` phụ thuộc cluster.
14. Tạo variable `service` phụ thuộc namespace; cấu hình Include All/multi-value theo nhu cầu.
15. Kiểm tra variable regex matcher và Custom All value `.*` nếu query dùng `=~`.
16. Kiểm tra refresh behavior của variables; đổi environment và xác minh danh sách dependent variables.

### Phần C — Tạo hàng overview RED/SLO

17. Tạo Stat panel Service status với trạng thái Healthy/Degraded/No traffic/No data có logic được mô tả.
18. Tạo Stat request rate với unit req/s.
19. Tạo Stat error ratio với error definition rõ.
20. Tạo Stat p95 latency với unit ms hoặc s.
21. Tạo panel SLI/SLO hoặc budget; nếu SLO chưa được owner định nghĩa, ghi rõ NOT_DEFINED thay vì tự đặt target.
22. Kiểm tra zero, null, no data và không có traffic được phân biệt.

### Phần D — Tạo xu hướng và phân tích route

23. Tạo Time series request rate theo thời gian.
24. Tạo Time series error ratio theo cùng time axis.
25. Tạo Time series p50/p95/p99 từ histogram buckets.
26. Tạo Heatmap latency histogram nếu dữ liệu bucket tương thích.
27. Tạo Table/Bar gauge top routes theo error ratio và request volume.
28. Tạo p95 theo route và kiểm tra route normalization.
29. Thêm dependency panel nếu có metrics downstream.
30. Thêm USE panel có liên hệ với service: CPU/throttling, memory, queue hoặc connection pool.

### Phần E — Drilldown và annotations

31. Thêm Dashboard link tới endpoint/API detail và giữ environment/service/time range.
32. Thêm Data link từ route row tới dashboard đích, giữ route đã encode.
33. Thêm Logs panel/Explore link dùng Loki selector theo service/environment.
34. Thêm TraceQL query hoặc Traces panel nếu Tempo có dữ liệu.
35. Kiểm tra correlation Trace ID/request ID; không dùng request ID thay Trace ID.
36. Thêm annotation release/incident mẫu có timestamp và link hợp lệ trong lab.
37. Click thử tất cả links, xác minh UID, tenant, time range và quyền.

### Phần F — Review, performance và bàn giao

38. Kiểm tra query bằng Query Inspector; ghi query chậm nhất.
39. Đánh giá refresh interval và max data points.
40. Giới hạn top N/series và tránh labels cardinality cao.
41. Kiểm tra dashboard ở time range 15 phút, 1 giờ, 24 giờ và 7 ngày.
42. Kiểm tra folder permissions, datasource permissions và owner.
43. Nếu provisioned, xác nhận file source, datasource UIDs và dashboard UID; kiểm tra ở staging trước khi publish.
44. Hoàn thành phiếu kết quả với PASS, FAIL hoặc NOT_VERIFIED.

### Phiếu kết quả

| Hạng mục | Ghi nhận |
| --- | --- |
| Grafana version / folder | … |
| Dashboard title / UID | … |
| Service owner / environment | … |
| Datasource names / UIDs | … |
| Metric names / label schema | … |
| Error policy / SLI definition | … |
| SLO / window / budget | … |
| Variables và All value | … |
| RED panels | PASS / FAIL |
| SLO/error budget panel | PASS / FAIL / NOT_DEFINED |
| Route/dependency drilldown | PASS / FAIL |
| USE panels | PASS / FAIL |
| Logs/Traces links | PASS / FAIL / NOT_VERIFIED |
| Annotations | PASS / FAIL |
| No data/zero/null behavior | PASS / FAIL |
| Query performance | … |
| Folder/datasource permissions | PASS / FAIL |
| Provisioning/UID checks | PASS / FAIL / NOT_VERIFIED |
| Kết quả cuối | PASS / FAIL / NOT_VERIFIED |

**Tiêu chí đạt:** dashboard trả lời được service đang khỏe hay degraded, hiển thị RED với unit/time window đúng, có route/dependency drilldown, phân biệt No data và zero, giữ đúng environment/time range khi mở Explore, và không dùng labels cardinality cao. Mọi SLO chưa được owner xác nhận phải được đánh dấu NOT_DEFINED.

## 15. Câu hỏi tự kiểm tra

**1. Dashboard sức khỏe cho một service cần trả lời câu hỏi đầu tiên nào?**  
Service có đang hoạt động bình thường theo góc nhìn người dùng không, điều gì đang thay đổi và nên điều tra ở đâu tiếp theo?

**2. RED gồm những tín hiệu nào?**  
Rate, Errors và Duration: lưu lượng, lỗi và thời lượng xử lý.

**3. USE gồm những tín hiệu nào?**  
Utilization, Saturation và Errors: mức sử dụng, mức chờ/bão hòa và lỗi tài nguyên.

**4. RED và USE bổ sung nhau thế nào?**  
RED mô tả kết quả service tạo ra; USE giúp xem tài nguyên mà service phụ thuộc có bị bão hòa hoặc lỗi không.

**5. Vì sao cần xem error ratio cùng request volume?**  
Một tỷ lệ cao trên một request có impact khác tỷ lệ thấp hơn nhưng xảy ra trên hàng trăm requests mỗi giây.

**6. Error ratio phải có định nghĩa nào?**  
Event population, good/bad events, status/error policy, exclusions và time window.

**7. SLI khác SLO thế nào?**  
SLI là phép đo chất lượng; SLO là mục tiêu cần đạt cho SLI trong một cửa sổ xác định.

**8. Error budget của SLO availability 99.9% là bao nhiêu?**  
0,1% bad events trong event population và window được định nghĩa.

**9. Burn rate 5 có nghĩa gì?**  
Error budget đang bị tiêu thụ nhanh gấp 5 lần tốc độ trung bình cho phép theo SLO.

**10. p95 latency khác latency SLI theo threshold thế nào?**  
p95 là percentile của phân phối; latency SLI là tỷ lệ requests hoàn tất dưới một ngưỡng cụ thể.

**11. Vì sao không lấy trung bình p95 của từng instance để tính p95 toàn service?**  
Quantiles không thể aggregate bằng trung bình; phải aggregate histogram buckets rồi tính quantile.

**12. Khi nào nên dùng Stat và khi nào nên dùng Time series?**  
Stat cho một giá trị tóm tắt; Time series cho xu hướng và thời điểm thay đổi.

**13. Vì sao No data không nên tự động đổi thành zero?**  
No data có thể do không traffic, scrape failure, sai selector hoặc telemetry gap; zero chỉ có nghĩa query trả dữ liệu với giá trị 0.

**14. Variable multi-value cần matcher nào trong PromQL?**  
Thường dùng regex matcher `=~`; Include All value `.*` phù hợp với regex matcher.

**15. Vì sao route phải được chuẩn hóa thành template?**  
Để tránh mỗi path chứa ID tạo một label/series riêng, gây cardinality cao và legend khó đọc.

**16. Dashboard threshold có tự gửi alert không?**  
Không. Threshold thường chỉ định dạng visualization; notification cần alert rule và contact/notification policy riêng.

**17. Dashboard link, panel link và data link khác nhau thế nào?**  
Dashboard link chuyển giữa dashboards; panel link gắn với panel; data link truyền giá trị cụ thể từ series/row đang chọn.

**18. Vì sao datasource UID cần ổn định?**  
Dashboard JSON và links tham chiếu datasource bằng UID; UID đổi có thể làm panel/correlation hỏng.

**19. Vì sao cần kiểm tra Query Inspector?**  
Để xem query sau khi variables/macros được nội suy, time range, step, response size và query nào gây chậm.

**20. Dashboard overview có thể tự chứng minh nguyên nhân gốc không?**  
Không. Nó giúp xác định symptom và hướng điều tra; cần xác minh bằng traces, logs, metrics và bối cảnh release.

## 16. Tài liệu tham khảo và giới hạn phiên bản

Các tài liệu chính thức để đối chiếu cách thiết kế và cấu hình:

1. [Grafana — Dashboards](https://grafana.com/docs/grafana/latest/dashboards/): tạo, quản lý, chia sẻ và tổ chức dashboards.
2. [Grafana — Variables](https://grafana.com/docs/grafana/latest/dashboards/variables/): template variables, query variables, multi-value, All và refresh.
3. [Grafana — Panels and visualizations](https://grafana.com/docs/grafana/latest/panels-visualizations/): panel editor, Stat, Time series, Heatmap, Table, Bar gauge và visualization options.
4. [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/): Reduce, Join, Merge, Organize fields và các transformations.
5. [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/): dashboard, panel và data links.
6. [Grafana — Dashboard provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/): quản lý dashboards bằng file provisioning.
7. [Grafana — Dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/): folder/dashboard permissions và role access.
8. [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, histogram_quantile, increase và các hàm PromQL.
9. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): tính trước và lưu biểu thức query thường dùng.
10. [Google SRE — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): SLI, SLO và cách định nghĩa mục tiêu reliability.
11. [Grafana Tempo — Trace to logs](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/): correlation giữa traces và logs.

Đường dẫn tài liệu có thể thay đổi theo phiên bản Grafana/Prometheus. Tên menu, variable query editor, visualization options và provisioning schema có thể khác theo version. Trước khi triển khai, xác nhận **Grafana version, datasource plugin, metric/label schema, UID, permissions và SLO contract** của môi trường.

## Ghi nhớ

**Dashboard sức khỏe dịch vụ phải giúp người trực nhận biết symptom và đi tới bằng chứng.** Bắt đầu với RED để xem rate, errors và duration; bổ sung USE để kiểm tra tài nguyên; hiển thị SLI/SLO cùng cửa sổ và event population rõ ràng. Sắp xếp trang từ trạng thái tổng quan tới route, dependency và instance; dùng Stat cho giá trị tóm tắt, Time series/Heatmap cho xu hướng và phân phối, Table cho drilldown. Variables phải giữ đúng environment/service; links phải giữ time range, tenant và datasource UID. Threshold của panel không thay thế alert rule. Dùng provisioning và quyền folder/datasource để vận hành dashboard ổn định; kiểm tra No data, cardinality và query cost trước khi đưa vào production. **Dashboard là bản đồ triage; traces, logs và metrics chi tiết mới cung cấp bằng chứng để kết luận nguyên nhân.**
