# Cân bằng độ chi tiết, tốc độ tải và chi phí truy vấn

> **Chương:** Hiệu năng dashboard  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Bài học tập trung vào cách chọn độ phân giải và độ chi tiết vừa đủ, giữ dashboard phản hồi nhanh, kiểm soát tải truy vấn và bảo toàn ngữ nghĩa quan sát.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích mối quan hệ giữa độ chi tiết dữ liệu, tốc độ tải dashboard và chi phí xử lý truy vấn.
2. Phân biệt độ phân giải hiển thị, độ phân giải lấy mẫu, scrape interval, query step, rate window và độ phân giải lưu trữ.
3. Chọn time range, Max data points, Min interval và query step theo kích thước màn hình và câu hỏi vận hành.
4. Ước lượng số điểm dữ liệu đầu ra từ số series, time range và step, đồng thời nhận diện giới hạn của công thức.
5. Thiết kế overview, trend và drill-down ở các mức chi tiết khác nhau.
6. Tối ưu PromQL mà không làm sai counter, gauge, histogram, rate, error ratio hoặc percentile.
7. Kiểm soát LogQL theo stream selectors, time range, volume và parsing stages.
8. Kiểm soát TraceQL theo phạm vi tìm kiếm, attributes, time range và sampling/retention.
9. Đánh giá tác động của cardinality, số panels, transformations, repeated content, variables, refresh và số người xem.
10. Cân nhắc recording rules, caching và pre-aggregation theo chi phí tổng, độ trễ dữ liệu và khả năng bảo trì.
11. Đặt ngân sách latency và chi phí cho từng lớp: browser, Grafana, datasource/plugin và backend.
12. Đo bằng Query Inspector, Network, query statistics và telemetry backend.
13. Tạo bộ tiêu chí nghiệm thu để so sánh độ chi tiết, chất lượng điều tra, tốc độ và chi phí trước/sau tối ưu.
14. Hoàn thành lab chọn cấu hình cho dashboard overview và drill-down trong điều kiện tải đại diện.

**Câu hỏi trọng tâm:** “Độ chi tiết nào thực sự giúp người vận hành ra quyết định, và mức dữ liệu đó có thể được cung cấp nhanh với chi phí chấp nhận được không?”

## 2. Bài toán ba chiều

Một dashboard thường phải đáp ứng đồng thời ba mục tiêu:

- **Độ chi tiết:** nhìn thấy spikes, khác biệt giữa services/regions, lỗi hiếm và các mốc thời gian quan trọng.
- **Tốc độ tải:** mở dashboard nhanh, tương tác mượt, không timeout và refresh đúng nhịp.
- **Chi phí truy vấn:** giới hạn CPU, memory, I/O, bytes scanned, series, samples, network, concurrency và tài nguyên browser.

~~~mermaid
flowchart TD
    A["Câu hỏi vận hành"] --> B["Chọn mức chi tiết cần thiết"]
    B --> C["Thiết kế time range / step / series scope"]
    C --> D["Ước lượng query cost"]
    D --> E["Đo latency và tải thực"]
    E --> F{"Đạt chất lượng và budget?"}
    F -->|Có| G["Chấp nhận và theo dõi"]
    F -->|Không| H["Điều chỉnh aggregation / refresh / drill-down"]
    H --> C
~~~

### 2.1. Không tối ưu một chiều

- Tăng step quá lớn có thể giảm số điểm nhưng che spikes.
- Tăng time range có thể giúp thấy xu hướng dài nhưng tăng lượng dữ liệu cần xử lý.
- Giảm số series có thể làm dashboard nhanh hơn nhưng mất phân rã theo service.
- Cache có thể giảm backend work nhưng làm số liệu cũ hơn.
- Recording rules có thể tăng tốc panel queries nhưng tạo workload và storage nền.
- Tăng refresh interval giảm tải nhưng có thể không phù hợp dashboard on-call.

Không có cấu hình tối ưu cho mọi dashboard. Cần xuất phát từ câu hỏi và SLO vận hành.

### 2.2. “Đủ chi tiết” phải có định nghĩa

| Câu hỏi | Độ chi tiết cần |
|---|---|
| RPS tổng của hệ thống đang tăng? | Trend theo phút có thể đủ |
| Service nào gây 5xx? | Phân rã theo service/region |
| Request nào chậm bất thường? | Trace/request-level drill-down |
| Spike kéo dài 10 giây có xảy ra? | Step và scrape resolution đủ nhỏ |
| Database pool có cạn theo pod? | Chi tiết theo instance/pod |
| SLO tuần có vi phạm? | Rollup dài hạn, không nhất thiết raw samples |

Một dashboard không cần hiển thị toàn bộ raw data ở màn hình đầu tiên để hỗ trợ đầy đủ điều tra.

## 3. Các loại độ phân giải cần phân biệt

| Khái niệm | Ý nghĩa | Điều khiển bởi |
|---|---|---|
| Instrumentation resolution | Tần suất ứng dụng/exporter phát metric | SDK/exporter |
| Scrape interval | Chu kỳ Prometheus lấy mẫu target | Prometheus scrape config |
| Storage resolution | Độ phân giải dữ liệu lưu trữ/rollup | Backend/retention/downsampling |
| Query range | Khoảng thời gian được truy vấn | Dashboard time picker |
| Query step | Khoảng cách giữa các evaluation points | Query request/Grafana |
| Rate window | Khoảng lookback để tính rate/increase | PromQL expression |
| Panel resolution | Số điểm tối đa/độ phân giải phù hợp với chiều rộng panel | Max data points/interval |
| Visual resolution | Mức chi tiết thực sự nhìn thấy trên màn hình | Kích thước, pixels, axes, legend |
| Report resolution | Độ chi tiết khi render/export | Kích thước trang/ảnh, time range và query |

### 3.1. Scrape interval không phải query step

Nếu Prometheus scrape mỗi 15 giây, query step 1 giây không tạo ra metric samples mới mỗi giây. Nó có thể đánh giá expression nhiều lần trên cùng dữ liệu đã scrape hoặc nội suy theo quy tắc của query engine.

Ngược lại, query step 5 phút có thể bỏ qua biến động ngắn giữa hai evaluation points.

### 3.2. Rate window không phải step

Ví dụ:

~~~promql
rate(http_requests_total[5m])
~~~

Cửa sổ 5 phút xác định khoảng dữ liệu lookback để tính rate tại mỗi evaluation time. Nếu query step là 30 giây, kết quả có thể có một điểm mỗi 30 giây, mỗi điểm sử dụng một cửa sổ 5 phút.

Không thu nhỏ rate window chỉ để biểu đồ có nhiều điểm hơn.

### 3.3. Max data points và chiều rộng panel

Grafana có thể dùng Max data points hoặc tính toán interval từ chiều rộng panel và time range để chọn resolution. Tên trường/behavior có thể khác theo panel/plugin/version.

Một panel rộng 1.200 pixels không thể hiển thị hàng trăm nghìn điểm độc lập một cách hữu ích; giảm resolution đầu ra có thể cải thiện render mà không mất xu hướng nhìn thấy.

### 3.4. Độ phân giải lưu trữ

Nếu backend có downsampling hoặc rollups cho time range dài, truy vấn historical có thể dùng dữ liệu tổng hợp. Điều này có thể nhanh hơn nhưng không còn cùng mức chi tiết với raw data.

Cần ghi rõ dashboard đang hiển thị raw hay downsampled data, đặc biệt khi so sánh incident ngắn với báo cáo dài hạn.

## 4. Ước lượng số điểm dữ liệu

Với time range dài D giây và query step Δ giây:

\[
K \approx \left\lfloor\frac{D}{\Delta}\right\rfloor+1
\]

K là số evaluation points gần đúng cho một series trong query range.

Nếu query trả S series:

\[
P \approx S\times K
\]

P là số output points gần đúng.

### 4.1. Ví dụ một giờ

- D = 3.600 giây;
- Δ = 15 giây;
- S = 20 series.

\[
K=3600/15+1=241
\]

\[
P=20\times241=4.820
\]

Một query có thể trả khoảng 4.820 points.

### 4.2. Ví dụ 24 giờ

- D = 86.400 giây;
- Δ = 60 giây;
- S = 20.

\[
K=1441
\]

\[
P=28.820
\]

Nếu giữ step 15 giây trong 24 giờ:

\[
K=5761,\quad P=115.220
\]

Cùng một dashboard, chỉ thay step đã làm output points tăng khoảng bốn lần.

### 4.3. Ví dụ dashboard nhiều panels

Nếu có 10 panels, mỗi panel trung bình trả 20 series và 1.441 points:

\[
P_{\text{total}}\approx10\times20\times1441=288.200
\]

Đây là output estimate đơn giản; không tính các queries khác, transformations, duplicate frames, retries hoặc dữ liệu bị thiếu.

### 4.4. Giới hạn của công thức

Công thức không phải số samples backend đọc. Prometheus range functions có lookback windows; Loki scan chunks/logs; Tempo truy xuất trace data theo cách khác. Query có thể đọc nhiều dữ liệu hơn số points trả về.

Dùng công thức để ước lượng response size và render pressure, sau đó đo backend work riêng.

## 5. Chọn step theo time range và câu hỏi

| Time range | Mục đích | Step khởi đầu để thử | Cần kiểm chứng |
|---|---|---|---|
| 15 phút | Điều tra incident ngắn | 5–15 giây hoặc phù hợp scrape | Spike có bị bỏ qua? |
| 1 giờ | Quan sát diễn biến | 15–30 giây | Đủ độ phân giải? |
| 6 giờ | Phân tích ca trực | 30–60 giây | Trend và deploy markers |
| 24 giờ | So sánh trong ngày | 1–5 phút | Có mất biến động quan trọng? |
| 7 ngày | Xu hướng tuần | 5–15 phút | Rollups và timezone |
| 30 ngày | Xu hướng dài | 15–60 phút | Downsampling/retention |

Các khoảng trên là giá trị khởi đầu minh họa, không phải cấu hình mặc định bắt buộc. Chọn dựa trên scrape interval, instrumentation, SLO và câu hỏi.

### 5.1. Không để step nhỏ hơn dữ liệu nguồn mà không có lý do

Nếu scrape interval 30 giây mà panel query mỗi 1 giây, output có thể chứa nhiều điểm lặp/nội suy nhưng không thêm quan sát mới tương ứng.

Điều này có thể tăng query evaluation cost mà không tăng information gain.

### 5.2. Không để step lớn hơn sự kiện cần quan sát

Nếu cần phát hiện spike kéo dài 20 giây, step 5 phút có thể bỏ qua nó hoặc làm biểu đồ thể hiện sai mức độ.

### 5.3. Resolution theo panel, không nhất thiết toàn dashboard

Một panel SLO 30 ngày có thể cần step 15 phút; panel incident 15 phút có thể cần step 5 giây. Không ép cùng Max data points/Min interval cho mọi panel nếu nhu cầu khác nhau.

## 6. Max data points, Min interval và $__interval

### 6.1. Max data points

Max data points đặt giới hạn số điểm mong muốn/được phép trả về cho panel trong một số query modes. Grafana và datasource plugin có thể dùng giá trị này để tính interval/step.

Nếu đặt quá thấp, spikes ngắn có thể biến mất. Nếu đặt quá cao, response lớn và render chậm.

### 6.2. Min interval

Min interval đặt mức interval tối thiểu trong một số panel query calculations. Nó không thay scrape interval và không tự thay đổi dữ liệu nguồn.

Cần xác định đúng nơi cấu hình: panel query options, datasource settings hoặc plugin-specific controls.

### 6.3. $__interval

Grafana variable $__interval thường đại diện interval được tính cho panel/time range/resolution. Nó hữu ích cho query grouping và aggregation.

Ví dụ minh họa:

~~~promql
sum by (service) (
  increase(http_requests_total[$__interval])
)
~~~

Phép dùng increase cần phù hợp mục đích và cách diễn giải đơn vị. Không thay mọi rate window bằng $__interval một cách máy móc.

### 6.4. $__rate_interval

Với Prometheus datasource, $__rate_interval thường giúp chọn range window phù hợp với step và scrape interval đã cấu hình. Ví dụ:

~~~promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Kiểm tra cấu hình scrape interval/min step và giá trị query thực tế trong Query Inspector. Nếu datasource không có thông tin scrape interval đúng, rate interval có thể không đạt kỳ vọng.

### 6.5. Không đồng nhất interval với refresh

- $__interval: khoảng giữa các evaluation points.
- $__rate_interval: lookback window cho rate query.
- Dashboard refresh: chu kỳ làm mới dữ liệu.
- Scrape interval: chu kỳ lấy mẫu từ target.

Bốn khái niệm tác động khác nhau tới độ phân giải và chi phí.

## 7. Độ chi tiết và cardinality

Một panel trả 5 series thường nhẹ hơn panel trả 5.000 series, nếu các yếu tố khác tương tự.

### 7.1. Label dimensions

Ví dụ metric HTTP có labels:

~~~text
service, environment, region, route, method, status_code, instance, pod
~~~

Giữ nhiều dimensions trong aggregation có thể tạo tổ hợp series lớn.

Nếu có:

- 20 services;
- 5 regions;
- 40 routes;
- 5 status groups;
- 10 instances/service;

số tổ hợp tiềm năng rất lớn. Không phải tất cả đều tồn tại, nhưng mỗi dimension thêm vào có thể làm tăng cardinality.

### 7.2. Overview nên tổng hợp

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[$__rate_interval])
)
~~~

Đây là mức tổng hợp phù hợp để so RPS theo service, nếu labels và semantics đúng.

### 7.3. Drill-down mới mở rộng dimensions

Khi phát hiện service checkout bất thường, mở dashboard chi tiết:

~~~promql
sum by (route, status_code) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[$__rate_interval])
)
~~~

Giới hạn service trước khi phân rã route/status giúp tránh truy vấn toàn hệ thống ở mọi lần tải.

### 7.4. Tránh high-cardinality labels

Không đưa request_id, trace_id, user_id hoặc raw URL path có ID vào Prometheus labels chỉ để panel chi tiết. Dùng logs/traces hoặc exemplars theo kiến trúc phù hợp.

### 7.5. Topk không tự loại bỏ scan cost

topk giới hạn số series kết quả nhưng backend vẫn phải xử lý tập series đầu vào phù hợp để tính toán. Dùng filters/recording rules/cardinality controls ở nguồn khi cần.

## 8. Chọn aggregation mà không mất semantics

### 8.1. Counter

Counter tăng dần, thường cần rate/increase trước khi aggregate:

~~~promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Không sum raw counter giữa các instances rồi dùng phép tính sai để diễn giải tốc độ.

### 8.2. Gauge

Gauge thể hiện giá trị hiện tại như queue depth, memory usage hoặc active connections. Có thể dùng sum/avg/max theo câu hỏi; không mặc định rate() cho mọi gauge.

### 8.3. Histogram p95

Classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[$__rate_interval])
  )
)
~~~

Giữ le khi aggregate bucket. Không lấy trung bình p95 từ từng pod để tạo p95 toàn service.

### 8.4. Native histogram và summary

Native histogram và summary có semantics khác classic bucket. Query và functions cần hỗ trợ của backend/version; không giả định có _bucket series trong mọi schema.

### 8.5. Error ratio

~~~promql
sum by (service) (
  rate(http_requests_total{status_code=~"5.."}[$__rate_interval])
)
/
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Tử số và mẫu số phải cùng service/environment/region scope và cùng định nghĩa request. Giảm cardinality bằng cách bỏ labels nhưng không giữ group key cần thiết có thể làm tỷ lệ sai.

## 9. Overview, trend và drill-down theo tầng

~~~mermaid
flowchart TD
    A["Service overview"] --> B["Service detail"]
    B --> C["Route / dependency breakdown"]
    C --> D["Logs and traces in Explore"]
    A --> E["SLO / long-range trend"]
~~~

### 9.1. Tầng 1: Overview

Mục tiêu: phát hiện nhanh tình trạng dịch vụ.

- Availability/SLO;
- RPS;
- 5xx ratio;
- p95 latency;
- Top unhealthy services;
- Freshness/target health.

Độ chi tiết thấp đến trung bình, time range vừa đủ, refresh theo nhu cầu on-call.

### 9.2. Tầng 2: Service detail

Mục tiêu: xác định service, region hoặc dependency gây vấn đề.

- RPS theo region;
- Errors theo route/status;
- Latency histogram;
- Queue/database pool;
- Deployment annotations.

Query scope hẹp hơn và có thể step nhỏ hơn.

### 9.3. Tầng 3: Request-level investigation

Mục tiêu: xác định request/span/log cụ thể.

- Loki logs với trace_id;
- Tempo trace search;
- Exemplars;
- Detailed query panels;
- Explore.

Không chạy mọi request-level searches ở overview refresh.

### 9.4. Tầng 4: Long-range reporting

Mục tiêu: xu hướng ngày/tuần/tháng.

- Recording rules/rollups;
- Step dài hơn;
- Aggregation theo service/team;
- SLO burn trends;
- Capacity planning.

Dữ liệu có thể đã downsampled; cần ghi rõ mức phân giải và nguồn.

### 9.5. Link phải giữ context

Dashboard/data links cần truyền service, environment, region, time range và trace ID khi có. Nếu target dashboard không có biến tương ứng, cần ghi rõ filter nào không được giữ.

## 10. Refresh interval và tốc độ phản hồi

| Dashboard | Refresh định hướng | Lý do |
|---|---|---|
| On-call overview | 15–30 giây hoặc theo SLO | Phát hiện nhanh |
| Service drill-down | 30–60 giây hoặc thủ công | Query chi tiết hơn |
| Capacity trend | 5 phút hoặc lâu hơn | Không cần realtime |
| Weekly SLO report | Theo lịch hoặc manual | Dữ liệu lịch sử |
| Incident forensic | Manual/refresh có chủ đích | Tránh lặp truy vấn nặng |

Đây là gợi ý thiết kế, không phải mặc định của Grafana.

### 10.1. Refresh nhanh hơn scrape interval không tạo dữ liệu mới

Nếu metric scrape mỗi 30 giây nhưng dashboard refresh 5 giây, phần lớn ticks có thể đọc cùng mẫu mới nhất. Điều đó có thể tăng query cost mà không làm số liệu mới hơn đáng kể.

### 10.2. Refresh không phải latency

Một dashboard refresh mỗi 30 giây vẫn có thể tải mất 8 giây. Refresh interval là lịch yêu cầu cập nhật; query/render duration là thời gian hoàn tất.

### 10.3. Nhiều người xem đồng thời

\[
\text{Query executions/min}
\approx U\times N_{\text{tick}}\times\frac{60}{T}
\]

Đây là ước lượng logical executions trước cache, batching, throttling và retries. Cần stress-test incident surge.

### 10.4. Kiosk/wallboards

Một màn hình TV để 24/7 là một session tải dữ liệu bổ sung. Dùng refresh phù hợp, overview nhẹ và tránh lặp nội dung quá lớn.

## 11. Latency budget từ browser tới backend

~~~mermaid
flowchart LR
    A["Browser"] --> B["Grafana API / dashboard model"]
    B --> C["Datasource plugin / proxy"]
    C --> D["Backend query engine"]
    D --> C
    C --> B
    B --> E["Transform / panel render"]
    E --> A
~~~

### 11.1. Các thành phần latency

- Browser network và tải dashboard assets;
- Dashboard metadata/variables;
- Datasource plugin queue/processing;
- Backend query execution;
- Network return;
- Transformations;
- Visualization rendering;
- Fonts, legends, tables và layout;
- Các panels chậm nhất.

### 11.2. Waterfall thay vì chỉ nhìn trung bình

Một dashboard có 12 panels, 11 panel xong trong 500 ms nhưng panel cuối mất 8 giây. Người dùng có thể coi dashboard chưa sẵn sàng nếu panel quan trọng nằm trong số đó.

Ghi p50/p95/p99 cho query duration và dashboard ready time nếu hệ thống đo được.

### 11.3. Parallelism có giới hạn

Các panels có thể query song song, nhưng số request đồng thời quá cao có thể làm tăng queue ở Grafana/backend. Không giả định tăng concurrency luôn giảm tổng thời gian.

### 11.4. Frontend cũng có ngân sách

Hàng chục panels, nhiều repeated elements, hàng chục nghìn data points và transformations phức tạp có thể làm browser lag dù backend query nhanh.

## 12. Chi phí theo từng datasource

### 12.1. Prometheus

Các yếu tố:

- Series cardinality;
- Time range và step;
- Range functions/lookback;
- Histogram buckets;
- Regex selectors;
- Aggregation/join;
- Query concurrency;
- Remote storage/federation nếu có.

Một PromQL target không có cost cố định. Dùng query stats/backend telemetry để đo.

### 12.2. Loki

Các yếu tố:

- Stream selector có chọn lọc hay không;
- Số streams/chunks;
- Bytes scanned;
- Time range;
- Parsing stages (json, regexp);
- Log lines trả về;
- Query concurrency và cache.

Ví dụ:

~~~logql
{service_name="checkout", env="prod"}
| json
| level="error"
~~~

Chỉ dùng selector labels thực sự tồn tại. Nếu env nằm trong log body, query cần lọc theo schema tương ứng.

### 12.3. Tempo

Các yếu tố:

- Time range;
- TraceQL attribute filters;
- Trace volume;
- Index/search characteristics;
- Sampling/retention;
- Kết quả traces/spans;
- Tenant và concurrency.

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Không suy ít trace trả về đồng nghĩa query rẻ hoặc telemetry đầy đủ.

### 12.4. Không cộng cost các backend bằng một đơn vị giả

Có thể dùng cost units nội bộ đã đo để so sánh, nhưng phải công bố cách quy đổi. Không nói một Prometheus query bằng một Loki query về tài nguyên.

## 13. Caching: tăng tốc nhưng cần freshness

Cache có thể xuất hiện ở nhiều lớp:

- Browser/client state;
- Grafana/datasource plugin;
- Query frontend/cache layer;
- Backend/cache store;
- Object storage/cache cho logs/traces.

Khả năng và behavior phụ thuộc edition, plugin và kiến trúc triển khai.

### 13.1. Cache hit

Khi cache hit, backend work có thể giảm đáng kể nhưng request logic từ browser vẫn có thể tồn tại. Không lấy số HTTP requests làm số backend executions.

### 13.2. Cache TTL

TTL quá ngắn có thể ít hit; quá dài có thể khiến dữ liệu chậm cập nhật. Cần cân bằng freshness requirement, query repetition, time range, variable scope, tenant isolation và incident response.

### 13.3. Moving time range

Query từ now-1h đến now có thể thay đổi bounds mỗi tick, làm cache hit behavior khác query với absolute time range. Đo theo query pattern thực.

### 13.4. Không dùng cache để che lỗi ingest

Cache trả dữ liệu cũ có thể khiến panel trông vẫn có số khi telemetry pipeline đang down. Cần hiển thị timestamp/freshness và cảnh báo stale.

## 14. Recording rules và pre-aggregation

### 14.1. Khi đáng cân nhắc

- Cùng biểu thức nặng được nhiều dashboard gọi liên tục;
- Query p95/aggregation có chi phí lớn;
- Dashboard overview cần dữ liệu tổng hợp ổn định;
- Long-range reporting cần rollup;
- Có owner và policy quản lý rule.

### 14.2. Khi không nên

- Query ít khi được dùng;
- Nguồn thay đổi thường xuyên;
- Rule làm cardinality tăng;
- Độ trễ mới không chấp nhận;
- Chưa định nghĩa semantics và labels;
- Chi phí rule evaluation lớn hơn query tiết kiệm.

### 14.3. Tính tổng cost

~~~text
Trước:
  N dashboards × refresh rate × query cost

Sau:
  Recording rule evaluation cost
  + storage cost
  + lighter dashboard query cost
  + maintenance cost
~~~

Không coi recording rule miễn phí vì nó chạy trước dashboard.

## 15. Độ chi tiết của Table và transformations

- Một panel Table trả 50.000 rows có thể khiến browser nặng, kể cả query backend hoàn thành nhanh.
- Join by field, Group by, Reduce, Organize fields có thể làm tăng CPU/RAM và render time.
- Join theo service/region thay vì row position.
- Reduce Last not null có thể hiển thị sample cũ sau khi datasource ngừng cập nhật; cần freshness indicator.
- Top N dễ đọc hơn hàng nghìn series nhưng phải giải thích phạm vi và phần Other.

Transformations thường xử lý data frames, không mặc định phát thêm PromQL query. Đo frontend processing riêng.

## 16. Thời gian dài: rollups và downsampling có kiểm soát

### 16.1. Raw data và long-range trends

Raw metrics có thể giữ chi tiết cao trong thời gian ngắn, trong khi long-term storage dùng downsampling/rollups. Dashboard 30 ngày có thể không cần query raw 15-second points nếu câu hỏi là xu hướng.

### 16.2. Đừng đánh mất spikes quan trọng

Rollup average có thể làm biến mất spike ngắn. Với incident analysis, cần max/percentile hoặc raw resolution phù hợp, tùy câu hỏi.

### 16.3. SLO windows

SLO daily/weekly thường dùng aggregation theo đúng window definition. Không tính một error ratio đơn giản từ averages đã downsample nếu numerator/denominator và weighting không tương đương.

### 16.4. Ghi nguồn độ phân giải

Panel hoặc dashboard description nên nói nếu dữ liệu đã rollup/downsample, đặc biệt khi người đọc so sánh với raw incident dashboard.

## 17. Variables và độ chi tiết có điều kiện

- Đặt default variable value có phạm vi hẹp.
- Tránh All mặc định nếu query/repeat cardinality cao.
- Chained variables có thể tốn query options và cascade.
- Một panel sum by(service) với multi-value khác repeated panel theo service.
- Variables không phải ranh giới bảo mật; backend permissions mới thực thi isolation.

## 18. Chọn time range hợp lý

- Last 15m: điều tra hiện tại;
- Last 1h: diễn biến gần;
- Last 6h: ca trực;
- Last 24h: so sánh trong ngày;
- Last 7d: xu hướng tuần;
- Absolute range: tái hiện incident.

Time range quá rộng tăng lượng dữ liệu; quá hẹp có thể thiếu samples cho rate/histogram hoặc mất bối cảnh. Ghi timezone và dùng absolute from/to cho incident forensic.

## 19. Đặt ngân sách độ trễ theo lớp

| Lớp | Số đo | Câu hỏi |
|---|---|---|
| Browser | Time to usable/render | Tín hiệu chính đã nhìn thấy chưa? |
| Grafana API | Dashboard/query orchestration | Có queue hoặc xử lý lâu? |
| Datasource plugin | Request processing/queue | Plugin có bottleneck? |
| Backend | Query execution p95 | Query engine mất bao lâu? |
| Data volume | Series/points/bytes/lines/spans | Kết quả có quá lớn? |
| Frontend transforms | CPU/memory/render duration | Browser có lag? |
| End-to-end | Time to actionable dashboard | Người trực có hành động kịp? |

Ví dụ budget lab minh họa: first useful overview dưới 3 giây, main panels dưới 5 giây, drill-down dưới 8 giây. Đây không phải SLA của Grafana; target thực tế phải do nhóm đặt theo nhu cầu và hạ tầng.

## 20. Quy trình benchmark trước và sau tối ưu

~~~mermaid
flowchart TD
    A["Chọn câu hỏi và SLO"] --> B["Ghi baseline dashboard/config"]
    B --> C["Đo query, points, latency, resource"]
    C --> D["Đề xuất một thay đổi"]
    D --> E["Kiểm tra metric semantics"]
    E --> F["Benchmark cùng time range/selection"]
    F --> G{"Quality + speed + cost đạt?"}
    G -->|Có| H["Review và promote"]
    G -->|Không| I["Rollback hoặc thử hướng khác"]
~~~

### 20.1. Ghi baseline

- Dashboard UID/revision;
- Grafana/plugin/backend versions;
- Time range và variables;
- Refresh interval;
- Panel dimensions;
- Max data points/Min interval;
- Number of panels/targets;
- Repeated instances;
- Users/sessions;
- Cache state;
- Query duration, series, samples/bytes;
- Browser ready time.

### 20.2. Chỉ thay đổi một nhóm biến

Ví dụ trước hết giảm repeated instances, sau đó mới điều chỉnh step. Nếu thay refresh, query, aggregation và cache cùng lúc, khó xác định thay đổi nào mang lại lợi ích hoặc gây regression.

### 20.3. Giữ tính đúng

So sánh RPS/error ratio/p95 với cùng scope/time range. Kiểm tra spikes và incident windows. Không chỉ so chart có vẻ mượt.

### 20.4. Thử warm/cold cache

Ghi rõ cache cold hay warm. Báo p50/p95 qua nhiều runs, không lấy lần warm nhất.

### 20.5. Kiểm thử peak

Thử All/large service scope, nhiều viewers, time range dài và refresh ngắn trong lab. Không tạo load test gây ảnh hưởng production.

## 21. Lab: cân bằng độ chi tiết và chi phí

### 21.1. Điều kiện

- Grafana lab;
- Prometheus metrics có thật hoặc datasource test;
- Dashboard có một overview và một detail panel;
- Query Inspector;
- Browser Network/performance tools nếu được phép;
- Không benchmark trên production nếu chưa có approval.

### 21.2. Bước A — Chọn câu hỏi

Ví dụ: On-call cần phát hiện checkout 5xx trong 15 phút, biết service/region nào có vấn đề và mở được logs/traces.

### 21.3. Bước B — Ghi source resolution

Ghi scrape interval, instrumentation cadence, retention và backend support. Không giả định metric mới mỗi giây nếu exporter scrape 30 giây.

### 21.4. Bước C — Tạo overview

Panel RPS theo service:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="lab"}[$__rate_interval])
)
~~~

Panel 5xx ratio:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab",
    status_code=~"5.."
  }[$__rate_interval])
)
/
sum by (service) (
  rate(http_requests_total{environment="lab"}[$__rate_interval])
)
~~~

Panel p95 nếu classic histogram tồn tại:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="lab"
    }[$__rate_interval])
  )
)
~~~

Nếu metric không có, thay bằng telemetry lab có thật và ghi rõ limitation.

### 21.5. Bước D — Thử ba mức step

Ví dụ step 15s, 30s, 60s với cùng time range 1h. Ghi points per series, query duration, visual spikes, panel ready time và backend resources nếu có.

### 21.6. Bước E — Thử ba time ranges

15 phút, 1 giờ, 24 giờ. Giữ panel width và Max data points để quan sát interval thay đổi. Ghi query step thực tế trong Inspector.

### 21.7. Bước F — Thử cardinality

So:

- Sum by service;
- Sum by service, region;
- Sum by service, route, status_code.

Ghi số series/output points và thời gian. Không giữ dimensions chỉ vì có thể giữ.

### 21.8. Bước G — Thử repeated detail

Tạo repeated panel theo service. Chọn 1, 5, 20 values nếu dataset đủ. Ghi instances, query executions và browser render.

### 21.9. Bước H — Thử refresh

Đặt 15s và 60s trong lab, đo query executions/minute, freshness và p95 latency. Chọn khoảng phù hợp với nhu cầu.

### 21.10. Bước I — Logs/traces drill-down

Nếu có Loki/Tempo, thay panel logs luôn chạy bằng data link mở Explore theo service/time. Đo dashboard overview trước và sau, rồi xác minh thao tác drill-down vẫn hoạt động.

### 21.11. Bước J — Recording rule/cache nếu có quyền

Chỉ thử nếu hạ tầng lab hỗ trợ. Đo cold/warm cache và chi phí rule evaluation/storage. Không tạo rule production tùy tiện.

### 21.12. Bước K — So sánh

| KPI | Baseline | Thiết kế tối ưu | Điều kiện |
|---|---|---|---|
| Dashboard ready p50/p95 | | | Cùng browser/time |
| Query duration p50/p95 | | | Cùng query scope |
| Series/points | | | Cùng time range |
| Backend CPU/bytes | | | Nếu đo được |
| Refresh load/min | | | Cùng sessions |
| Browser memory/render | | | Cùng viewport |
| Error ratio correctness | | | Sai số cho phép |
| p95 latency correctness | | | Histogram semantics |
| Spike visibility | | | Known test window |
| Drill-down success | | | Loki/Tempo links |
| Data freshness | | | Cùng ingest state |

### 21.13. Bước L — Kết luận

Nêu lựa chọn step/Max data points/refresh, lý do giữ hoặc bỏ dimensions, kết quả latency/cost và những trade-offs còn lại.

## 22. Case study: giảm points nhưng bỏ lỡ spike 20 giây

Một dashboard 24h tải chậm. Nhóm tăng step từ 15 giây lên 5 phút. Dashboard nhanh hơn nhưng incident spike ngắn không còn xuất hiện rõ.

Nguyên nhân: step 5 phút giảm output points nhưng spike 20 giây có thể nằm giữa các evaluation points; average aggregation có thể làm spike mờ đi.

Khắc phục:

1. Tách long-range trend khỏi incident detail.
2. Giữ step dài cho dashboard 24h/7d.
3. Dùng dashboard 15m/1h với step nhỏ hơn để điều tra.
4. Dùng max/appropriate rollup nếu mục tiêu phát hiện spikes và semantics cho phép.
5. Đảm bảo scrape interval đủ nhỏ để ghi nhận spike.
6. Kiểm thử known incident window.

**Bài học:** Nhiều điểm hơn không luôn tốt, nhưng ít điểm hơn cũng không luôn an toàn. Độ phân giải phải phù hợp với thời lượng sự kiện cần phát hiện.

## 23. Case study: một query overview rẻ hơn repeated panels nhưng vẫn quá nặng

Nhóm thay 50 repeated panels bằng một panel sum by(service). Số query targets giảm từ 50 xuống 1 nhưng Prometheus query vẫn chậm.

Nguyên nhân: query tổng hợp vẫn scan nhiều series do services, routes, statuses, instances, histogram buckets, time range dài và step nhỏ.

Khắc phục:

- Giới hạn environment/cluster;
- Tổng hợp đúng các dimensions không cần;
- Giảm time range/step phù hợp;
- Dùng recording rule nếu query lặp và cost analysis có lợi;
- Tách overview và drill-down;
- Đo samples/series scanned nếu backend cung cấp.

**Bài học:** Query count là một chỉ số của workload, không phải đơn vị cost đầy đủ.

## 24. Ma trận nghiệm thu

| ID | Kiểm tra | PASS khi |
|---|---|---|
| B-01 | Operational question | Có câu hỏi và người xem rõ |
| B-02 | Source resolution | Scrape/instrumentation interval được biết |
| B-03 | Query step | Phù hợp time range và sự kiện |
| B-04 | Rate window | Đủ samples và đúng semantics |
| B-05 | Max data points | Không mất spikes quan trọng |
| B-06 | Min interval | Được kiểm tra theo plugin/version |
| B-07 | $__interval | Giá trị nội suy được xác minh |
| B-08 | $__rate_interval | Scrape config đúng |
| B-09 | Cardinality | Series/output trong budget |
| B-10 | Aggregation | Giữ đúng metric semantics |
| B-11 | Histogram | Percentile tính đúng |
| B-12 | Time range | Đủ bối cảnh, không query rộng vô ích |
| B-13 | Refresh | Đúng SLO và nguồn dữ liệu |
| B-14 | Concurrency | Có scenario nhiều viewers |
| B-15 | Prometheus | Query duration/series được đo |
| B-16 | Loki | Scan scope/parsing được đo |
| B-17 | Tempo | Search scope/retention được kiểm tra |
| B-18 | Transformations | Frontend/backend processing hợp lý |
| B-19 | Cache | TTL và freshness được hiểu |
| B-20 | Recording rules | Tính cả evaluation/storage |
| B-21 | Browser | Render/DOM/data frames chấp nhận |
| B-22 | Drill-down | Context và links đúng |
| B-23 | No data/stale | Không hiển thị Healthy giả |
| B-24 | Regression | Known spikes/SLO giữ nguyên |
| B-25 | Rollback | Có revision và phương án trở lại |

Ghi PASS/FAIL/BLOCKED/NOT APPLICABLE và evidence. Không đánh dấu PASS chỉ vì dashboard mở nhanh.

## 25. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Step càng nhỏ càng tốt | Nhiều points và query work | Chọn theo scrape/resolution |
| Step càng lớn càng tốt | Mất spikes | Tách trend và detail |
| Max data points chỉ là thẩm mỹ | Ảnh hưởng query resolution | Kiểm tra Inspector |
| Scrape interval = refresh interval | Đọc lặp cùng sample | Thiết kế riêng |
| Rate window = query step | Sai cách tính counter | Hiểu hai khoảng |
| Một target luôn rẻ | Có thể scan cardinality lớn | Đo backend work |
| Sum by quá ít labels | Mất phân rã cần thiết | Overview + drill-down |
| Giữ mọi labels | Cardinality lớn | Chỉ giữ dimensions có ích |
| Topk loại hết scan cost | Backend vẫn tính tập đầu vào | Filter/preaggregate |
| Recording rule miễn phí | Tăng evaluation/storage | Tính tổng cost |
| Cache luôn tốt | Dữ liệu stale | TTL/freshness |
| Refresh nhanh tạo realtime | Có thể nhanh hơn scrape nhưng không thêm data | Căn theo ingestion/SLO |
| Tất cả panels phải load cùng lúc | Query detail không cần thiết | Progressive drill-down |
| Một query overview thay thế mọi detail | Mất điều tra | Link tới detail |
| Logs panels luôn chạy ở overview | Scan lớn | Dùng Explore theo nhu cầu |
| Trace link là trace query | Chưa click có thể chưa query | Phân biệt event |
| Browser không ảnh hưởng performance | Nhiều points/transforms gây lag | Đo frontend |
| Chỉ đo average | Che tail latency | Dùng p95/p99 |
| So hai lần đo khác time range | Kết luận sai | Giữ điều kiện benchmark |
| Giảm cost nhưng metric sai | Quyết định vận hành sai | Semantic regression |

## 26. Bài tập tự đánh giá

### Bài A — Points

Time range 6 giờ, step 30 giây, 40 series. Ước lượng output points. Công thức có cho biết backend scanned samples không?

### Bài B — Resolution

Prometheus scrape 30 giây, panel step 1 giây. Điều gì xảy ra và khi nào vẫn có lý do chọn step nhỏ?

### Bài C — Rate

Giải thích khác biệt giữa rate window 5 phút và query step 30 giây. Vì sao không thay rate window bằng step?

### Bài D — Max data points

Panel rộng 600 pixels, time range 30 ngày, Max data points cao bất thường. Nêu rủi ro và cách test giảm resolution.

### Bài E — Cardinality

Metric có service, route, method, status, pod, instance. Dashboard overview cần RPS theo service. Nên giữ labels nào trong aggregation và vì sao?

### Bài F — p95

Một nhóm lấy avg(p95 từng pod) để giảm số series. Vì sao không đúng? Viết query histogram phù hợp.

### Bài G — Refresh

Một dashboard refresh 5 giây nhưng scrape 30 giây. Nêu trade-off và cách chọn refresh mới.

### Bài H — Multi-user

N=20 logic executions/tick, refresh 30 giây, 10 sessions. Tính logical executions/phút. Nêu vì sao backend cost không thể suy từ kết quả này.

### Bài I — Logs

Một LogQL query quét toàn bộ logs 24h rồi mới parse JSON. Đề xuất scope/selector và workflow drill-down.

### Bài J — Tempo

TraceQL trả ít traces. Có thể kết luận query nhẹ hoặc không có lỗi không? Xem xét sampling/retention và query scope.

### Bài K — Cache

Cache TTL 10 phút giúp giảm backend CPU nhưng dashboard SLO phải cập nhật mỗi phút. Có phù hợp không? Cần freshness contract nào?

### Bài L — Recording rule

Một query nặng được 20 dashboards gọi mỗi 15 giây. Khi nào recording rule có lợi và chi phí nào phải tính?

### Bài M — Long-range

Dashboard 30 ngày dùng raw 15-second data. Đề xuất kiến trúc trend/rollup và cách không làm mất incident spikes.

### Bài N — Browser lag

Backend query p95 300 ms nhưng dashboard vẫn lag 8 giây. Kiểm tra data points, transformations, DOM/panels và rendering.

### Bài O — Regression

Một tối ưu tăng step 5 phút làm dashboard nhanh hơn nhưng bỏ lỡ spike 20 giây. Thiết kế bộ test để phát hiện regression.

## 27. Checklist trước khi phát hành dashboard

- [ ] Mục đích và câu hỏi vận hành rõ ràng.
- [ ] Đã định nghĩa mức “đủ chi tiết” theo loại panel.
- [ ] Đã ghi scrape/instrumentation interval.
- [ ] Đã phân biệt query step, rate window và refresh.
- [ ] Max data points được kiểm tra theo panel width.
- [ ] Min interval và $__interval được xác minh.
- [ ] $__rate_interval phù hợp scrape config.
- [ ] Time range theo nhu cầu, không rộng mặc định.
- [ ] Output points/series được ước lượng.
- [ ] Cardinality labels được rà soát.
- [ ] Counter/gauge/histogram semantics đúng.
- [ ] Error ratio numerator/denominator cùng scope.
- [ ] p95/p99 được tính đúng.
- [ ] Overview và drill-down có ranh giới rõ.
- [ ] Repeated panels/rows không tạo tải mặc định quá lớn.
- [ ] Variables và Include All được kiểm soát.
- [ ] Refresh interval phù hợp ingestion/SLO.
- [ ] Multi-viewer/incident surge được tính.
- [ ] Prometheus query duration/series được đo.
- [ ] Loki scan bytes/streams được kiểm tra.
- [ ] Tempo search scope/retention được kiểm tra.
- [ ] Transformations không làm browser quá tải.
- [ ] Cache TTL không phá freshness.
- [ ] Recording rules có cost/owner.
- [ ] Long-range data có rollup/downsampling phù hợp.
- [ ] Known spikes không bị mất do step/aggregation.
- [ ] Dashboard ready p50/p95 được đo.
- [ ] Query latency p50/p95 được đo.
- [ ] No data/stale/zero được phân biệt.
- [ ] Data links giữ service/time/tenant context.
- [ ] Viewer RBAC và datasource permissions đúng.
- [ ] Có benchmark trước/sau cùng điều kiện.
- [ ] Có source revision, owner và rollback.
- [ ] Đã test sau thay Grafana/plugin/backend versions.

## 28. Ghi nhớ

**Độ chi tiết là một quyết định thiết kế, không phải giá trị càng cao càng tốt.** Panel cần đủ resolution để trả lời câu hỏi vận hành: phát hiện spike, xác định service/region, đánh giá SLO hoặc drill-down tới logs/traces. Khi tăng time range, giảm step, thêm labels, series hoặc repeated panels, số điểm dữ liệu, query work và chi phí frontend/backend có thể tăng.

Hãy phân biệt scrape interval, query step, rate window, Max data points, refresh interval và storage resolution. Chọn overview tổng hợp cho câu hỏi rộng, detail có scope cho service/region, và request-level investigation qua Explore khi cần. Đánh giá riêng Prometheus series/samples, Loki bytes/streams và Tempo search, đồng thời tính cache freshness, recording-rule cost, browser transformations và concurrency.

Quy trình đáng tin cậy là **định nghĩa câu hỏi → chọn resolution → ước lượng → đo p50/p95 và backend work → kiểm tra metric semantics → tối ưu → regression test**. Dashboard chỉ được xem là tối ưu khi tốc độ và chi phí cải thiện mà người vận hành vẫn nhìn thấy đúng sự kiện, đúng phạm vi và có đủ thông tin để hành động.
