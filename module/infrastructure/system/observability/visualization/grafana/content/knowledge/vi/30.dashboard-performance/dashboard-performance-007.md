# Kiểm tra hiệu quả của recording rule và dữ liệu tổng hợp

## 1. Vì sao cần kiểm chứng một dashboard đã tối ưu?

Trong chương **Hiệu năng dashboard** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học dùng Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Dashboard ứng dụng thường có nhiều panel về request rate, error ratio, CPU, p95/p99 và các biến service/environment. Khi số lượng series tăng, một PromQL query có thể phải đọc, xử lý và tổng hợp rất nhiều samples ở mỗi lần mở/refresh dashboard.

Một cách tối ưu phổ biến là dùng **Prometheus recording rule** để tính trước biểu thức PromQL theo chu kỳ và ghi kết quả thành metric mới. Dashboard sau đó đọc series đã tổng hợp thay vì tính lại toàn bộ biểu thức nặng ở mỗi query. Tuy nhiên, thấy đường biểu đồ xuất hiện nhanh hơn **không đủ** để kết luận tối ưu thành công:

- Rule có thể tạo số liệu **sai** vì làm mất label dùng để phân biệt các nhóm.
- Rule có thể tính trước **p95 từng pod** rồi cộng/trung bình sai, làm biến dạng phân bố latency.
- Rule có thể tăng số time series được lưu và chi phí đánh giá trên Prometheus/ruler.
- Dashboard có thể nhanh hơn trong một lần truy vấn chỉ vì cache, thay đổi time range hoặc số điểm trả về.
- Rule evaluation chậm, lỗi, stale hoặc bị trễ khiến dashboard hiển thị dữ liệu cũ mà người xem không biết.
- Một dashboard Grafana có thêm Loki/Tempo queries có thể vẫn chậm dù metric panel đã được tối ưu.

**Mục tiêu của bài:** thiết kế một thí nghiệm trước–sau có điều kiện kiểm soát; chứng minh **query nhanh hơn mà ngữ nghĩa vẫn đúng**, và ghi rõ chi phí vận hành chuyển từ dashboard-time sang rule-evaluation-time.

Sau bài, người học có thể:

1. Giải thích recording rule, evaluation interval, output series và vai trò của dữ liệu tổng hợp.
2. Chọn phép tính nên record và bộ labels phải giữ; tránh lưu giá trị đã chia/tổng hợp sai.
3. Xây các rule về request rate, 5xx rate và classic-histogram bucket rates.
4. Đổi dashboard PromQL từ biểu thức on-demand sang recorded series theo UID datasource đúng.
5. Đo query wall time, backend execution time khi có, số series/samples và độ trễ rendering.
6. Đối chiếu raw và recorded với cùng service, environment, time range, query step và cửa sổ tính toán.
7. Phân tích staleness, missing series, rule failures, cardinality, retention và chi phí storage.
8. Báo cáo PASS/FAIL dựa trên cả **tính đúng**, **hiệu năng**, **độ tươi** và **chi phí**.

> **Thông điệp chính:** Recording rule không làm câu truy vấn gốc biến mất; nó chuyển công việc tính toán từ mỗi lần mở dashboard sang mỗi lần ruler đánh giá. Hiệu quả phải được đo ở cả hai phía.

## 2. Recording rule hoạt động như thế nào?

### 2.1. Đường đi không có recording rule

Một panel có thể query trực tiếp:

~~~promql
sum by (environment, service) (
  rate(http_requests_total[5m])
)
~~~

Khi nhiều người mở dashboard, đổi variables hoặc dashboard tự refresh, Prometheus phải thực hiện biểu thức nhiều lần theo time range, query step và lượng series phù hợp. Khối lượng công việc thực tế phụ thuộc số series, samples trong range vectors, time range, step, loại aggregation, bộ nhớ, index, cache và bộ máy truy vấn.

### 2.2. Đường đi có recording rule

Ruler đánh giá biểu thức theo chu kỳ, chẳng hạn 30 giây, và ghi kết quả thành metric `service:http_requests:rate5m`. Panel chỉ query:

~~~promql
service:http_requests:rate5m
~~~

Với rule kiểu:

~~~yaml
groups:
  - name: dashboard-service-rollups
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (environment, service) (
            rate(http_requests_total[5m])
          )
~~~

Đây là **một rule group trích đoạn**, chưa phải toàn bộ cấu hình Prometheus server. Tên metric có dấu hai chấm hợp lệ theo quy ước recording rules; hậu tố `rate5m` mô tả cửa sổ nguồn, nhưng tên **không tự bảo đảm** query thực sự dùng 5 phút nếu ai đó sửa expression mà quên đổi tên.

### 2.3. Sơ đồ luồng

~~~mermaid
flowchart LR
  A[Application metrics] --> B[Prometheus scrape/ingest]
  B --> C[Raw time series]
  C --> D[Rule group: evaluate mỗi 30s]
  D --> E[Recorded time series trong TSDB]
  C --> F[Grafana: raw PromQL khi benchmark]
  E --> G[Grafana: optimized PromQL]
  F --> H[Đối chiếu giá trị và latency]
  G --> H
~~~

Trong Prometheus đơn lẻ, rule được đánh giá và ghi vào TSDB của Prometheus đó. Ở kiến trúc Mimir/Thanos/Cortex hoặc remote-write/ruler độc lập, vị trí đánh giá, ghi và truy vấn có thể khác nhau. Không giả định **rule đã tồn tại ở Prometheus A** thì datasource Grafana đang trỏ Prometheus B hoặc tenant khác sẽ thấy metric đó.

### 2.4. Evaluation interval và query step khác nhau

- **Scrape interval:** khoảng Prometheus lấy samples từ target, ví dụ 15 giây.
- **Rule evaluation interval:** khoảng ruler chạy rule, ví dụ 30 giây.
- **Query step:** khoảng thời gian giữa các điểm trên Time series do Grafana/backend chọn, có thể 15s, 30s, 1m...
- **Rate window:** khoảng mẫu gốc bên trong `rate(...[5m])`; độc lập với ba khoảng trên.
- **Dashboard refresh interval:** chu kỳ trình duyệt yêu cầu truy vấn lại.

Nếu rule đánh giá mỗi 30 giây mà dashboard query step 5 giây, số điểm có giá trị mới không tăng lên: query có thể nhìn cùng sample đã record cho nhiều evaluation times trong lookback phù hợp. Vì vậy không yêu cầu đường recorded có chi tiết 5 giây nếu rule chỉ tạo sample 30 giây một lần.

### 2.5. Recording rule không phải materialized view tùy ý

Recording rule tạo chuỗi thời gian theo dạng vector output của PromQL. Nó không tự lưu toàn bộ request logs, không phải trace sampling policy, không phải Grafana transformation, không tự xuất dữ liệu sang Loki/Tempo và không thay đổi instrumentation của ứng dụng.

Mỗi cặp metric name + label set tạo một series; nếu rule vẫn giữ labels có cardinality cao, recorded series có thể nhiều và không đem lại lợi ích như kỳ vọng.

## 3. Tại sao dashboard có thể chậm?

### 3.1. Nguồn chi phí thường gặp

| Thành phần | Ví dụ gây nặng | Có thể cải thiện bằng recording rule? |
| --- | --- | --- |
| PromQL range vector | `rate(metric[5m])` trên rất nhiều series | Có, nếu pre-aggregate đúng scope |
| Nhiều biểu thức trùng | Mười panel lặp cùng phép rate + sum | Có, chia sẻ recorded metric |
| Histogram bucket aggregation | `sum by (le,service)(rate(bucket[5m]))` | Có, record bucket rates rồi tính quantile theo yêu cầu |
| Query range dài/step nhỏ | 30 ngày với step 15s và rất nhiều series | Có thể giúp, nhưng vẫn nhiều điểm trả về |
| High-cardinality labels | `pod`, `instance`, `path`, `user_id` | Chỉ khi aggregation loại bỏ chiều không cần |
| Grafana transformations | Join/merge nhiều result frames trong browser | Không trực tiếp; cần xem panel design |
| Grafana variables | Query lấy hàng nghìn options | Không nhất thiết; có thể cần tối ưu variable query |
| Loki LogQL | Scan nhiều log streams, parser nặng | Prometheus recording rule không giải quyết |
| Tempo TraceQL | Search trace trong nhiều blocks | Prometheus recording rule không giải quyết |
| Backend/network/browser | Datasource timeout, proxy, JS rendering | Chỉ cải thiện nếu query raw là nguyên nhân thực |

Cần tìm đúng bottleneck trước khi triển khai. Một dashboard có 20 panels query Prometheus và 5 panels query Loki sẽ không tự nhanh toàn bộ nếu Loki vẫn chiếm phần lớn loading time.

### 3.2. Số series và số điểm trả về

Hai đại lượng quan trọng nhưng khác nhau:

- **Input series/sample scan:** dữ liệu backend đọc/tính toán khi thực thi query.
- **Output series/datapoints:** dữ liệu Grafana nhận và phải render.

Ví dụ query raw đọc 10.000 series cấp pod, nhưng `sum by (service)` trả 50 series. Recording rule trả lại 50 recorded series có thể giảm công việc tính lại nhiều lần. Tuy vậy, nếu dashboard hiển thị 30 ngày với 5s step, lượng output datapoints vẫn có thể lớn và giới hạn như `Max data points`/`Min interval` cần được xem riêng.

### 3.3. Cardinality: tổng hợp sai chiều sẽ gây tốn kém

Một metric giả định có các chiều sau:

| Label | Số giá trị |
| --- | ---: |
| service | 50 |
| route | 10 |
| method | 5 |
| region | 3 |
| pod | 20 |

Tổ hợp lý thuyết có thể lên tới `50 × 10 × 5 × 3 × 20 = 150.000` series, nếu mọi tổ hợp tồn tại. Nếu dashboard chỉ cần `service` và `region`, record lại sau `sum by (service, region)` có thể giảm tối đa số nhóm đầu ra xuống `50 × 3 = 150` (trong tình huống lý thuyết đã đơn giản hóa). Đây **không phải** cam kết giảm dung lượng TSDB 1.000 lần, vì series gốc thường vẫn được giữ và còn chi phí ghi series mới.

Không đưa `request_id`, `user_id`, path chưa chuẩn hóa hoặc trace ID vào label của recorded metric. Các giá trị đó có thể làm phát nổ cardinality, tăng memory, storage và chi phí query.

### 3.4. Mất chiều phân tích cũng là một loại lỗi

Nếu rule `sum by (service)` làm mất `environment` hoặc `version`, dashboard không thể tách production/staging hoặc canary/stable từ recorded metric đó. Một biểu đồ nhanh nhưng trộn toàn bộ môi trường **không đạt yêu cầu**. Thiết kế label keys từ nhu cầu drill-down, tenant và bảo mật trước khi quyết định aggregation.

## 4. Tính đúng của dữ liệu tổng hợp

### 4.1. Rate trước, aggregate sau

Một counter có thể reset khi process restart. Prometheus `rate()` xử lý counter resets theo từng series; vì vậy mẫu thường dùng là:

~~~promql
sum by (environment, service) (
  rate(http_requests_total[5m])
)
~~~

Không thay bằng biểu thức tính `rate(sum(http_requests_total)[5m])` theo một suy luận đại số đơn giản. Ngoài chuyện cú pháp/subquery, tổng counter trước khi xử lý reset theo từng series có thể làm sai số. Trong bài, **rate từng counter rồi mới sum** là nguyên tắc giữ nguyên ở raw và recording rule.

### 4.2. Tỷ lệ lỗi cần cùng population

Giả sử trong 5 phút:

| Dữ liệu | Số lượng | Average per second |
| --- | ---: | ---: |
| HTTP requests | 600 | 2,0 |
| HTTP 5xx | 30 | 0,1 |
| HTTP không 5xx | 570 | 1,9 |

Error ratio:

\[
\frac{30}{600}=\frac{0{,}1}{2{,}0}=0{,}05=5\%.
\]

Giữ hai recorded metrics có cùng tập nhãn `environment,service`:

- `service:http_requests:rate5m` cho mẫu số.
- `service:http_requests_5xx:rate5m` cho tử số.

Sau đó chia hai metrics trong Grafana để được raw ratio `0.05`; format **Percent (0.0–1.0)** cho ra `5%`. Nếu ghi nhãn `Percent (0–100)` cho raw 0.05, kết quả sẽ hiển thị sai thành 0,05%.

### 4.3. Không cộng hoặc trung bình percentiles

Đối với classic histogram `http_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (environment, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Rule đúng để hỗ trợ p95/p99 linh hoạt thường record **bucket rates đã aggregate**, giữ label `le`:

~~~promql
sum by (environment, service, le) (
  rate(http_request_duration_seconds_bucket[5m])
)
~~~

Khi đó dashboard tự tính:

~~~promql
histogram_quantile(
  0.95,
  service:http_request_duration_seconds_bucket:rate5m
)
~~~

Cùng recorded bucket rate còn có thể dùng cho `histogram_quantile(0.99, ...)`, tránh tạo nhiều rule percentiles nếu không cần.

**Sai về thống kê:** lấy trung bình p95 của từng pod, hoặc `avg by(service)(pod_p95)`, **không** tương đương p95 của tất cả requests toàn service. Quantile không có tính chất cộng/trung bình đó. Cũng không cộng bucket rates trước khi bảo đảm các series thuộc cùng histogram schema, cùng unit/labels và metric population.

### 4.4. Cẩn thận với native histograms

Native histogram được Prometheus hỗ trợ theo phiên bản/cấu hình, có cách biểu diễn khác các classic `_bucket{le="..."}`. Query/rule cho classic histogram không áp dụng y nguyên nếu dữ liệu là native histogram. Xác định loại histogram trước khi tối ưu; đọc tài liệu chính xác của Prometheus/ruler backend và phiên bản đang chạy.

### 4.5. Vắng dữ liệu không đồng nghĩa giá trị 0

Nếu một service không có traffic, recorded series có thể mất vì raw series không tồn tại hoặc query không tạo output. Phép chia numerator/denominator cũng có thể trả No Data/NaN do mẫu số bằng 0 hoặc thiếu series. Đừng tự thay tất cả missing thành 0% error, bởi còn khả năng scrape target down, rule evaluation thất bại hoặc datasource trỏ nhầm tenant.

Các panel cần hiển thị rõ No data/Query error, đồng thời có telemetry health về `up`, số rules thất bại và tuổi của recorded samples.

## 5. Thiết kế recording rules phục vụ dashboard ứng dụng

### 5.1. Tách rule groups và cấu hình Prometheus server

Ví dụ Prometheus cấu hình đọc file rule:

~~~yaml
# Trích từ prometheus.yml của lab
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/application-dashboard.yml
~~~

Và file `/etc/prometheus/rules/application-dashboard.yml`:

~~~yaml
groups:
  - name: app-dashboard-rollups
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (environment, service) (
            rate(http_requests_total[5m])
          )

      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (environment, service) (
            rate(http_requests_total{code=~"5.."}[5m])
          )

      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (environment, service, le) (
            rate(http_request_duration_seconds_bucket[5m])
          )
~~~

Đây là cấu hình ví dụ, chỉ áp dụng khi hệ thống **thực sự có** metrics và labels nêu trên. Với môi trường dùng `status_code` thay vì `code` hoặc metric `http_server_request_duration_seconds_bucket` thay vì tên ví dụ, phải đổi thống nhất trong expression **và** dashboard. Không gắn nhãn `environment="production"` cứng vào output nếu nguồn gồm nhiều environments; rule ở trên giữ label `environment` hiện có.

### 5.2. Thiết kế tên metric dễ kiểm toán

Quy ước ví dụ:

| Recorded metric | Ý nghĩa | Unit |
| --- | --- | --- |
| `service:http_requests:rate5m` | Request attempts/second, tính từ cửa sổ 5 phút | req/s |
| `service:http_requests_5xx:rate5m` | HTTP 5xx attempts/second | errors/s |
| `service:http_request_duration_seconds_bucket:rate5m` | Rate của cumulative histogram buckets theo `le` | observations/s |
| Tỷ lệ tính khi query | `5xx_rate / all_request_rate` | ratio 0–1 |
| Quantile tính khi query | `histogram_quantile(0.95, bucket_rate)` | seconds |

Tên metric đã record **không** tự làm Grafana đổi unit; cần chọn Unit trong field options. Dùng name phản ánh aggregation level và rate window giúp tránh lẫn những series cùng nghĩa nhưng khác window, ví dụ `rate1m` và `rate5m`.

### 5.3. Khi nào không nên loại `route` hoặc `version`?

Nếu dashboard on-call cần so canary với stable hoặc phân tích chỉ một route, `sum by (environment,service)` làm mất `version` và `route`. Có hai cách:

1. Giữ thêm nhãn có giá trị điều tra, ví dụ `sum by (environment,service,version,route)`, rồi có thể aggregate các recorded rates tiếp trong query.
2. Tạo các rule ở những cấp tổng hợp khác nhau, chẳng hạn `service:http_requests:rate5m` và `service_route:http_requests:rate5m`, với naming, owners và giới hạn cardinality rõ ràng.

Đừng giữ mọi label “phòng khi cần”. Mỗi chiều mới làm tăng số recorded series; nên dựa trên các panel thật, incident use cases, số series dự kiến và retention.

### 5.4. Rule levels và điều kiện metric population

Ví dụ ratio theo `environment,service` dùng numerator 5xx và denominator all requests cùng selector. Nếu denominator metric có cả gRPC/HTTP requests nhưng numerator chỉ HTTP 5xx, hai population khác nhau thì phép chia sai. Mọi rule phải có bản mô tả input series, labels preserved/dropped, window và unit.

Khi dùng nhiều clusters/tenants trên một Prometheus, label `environment` có thể chưa đủ để tách dữ liệu. Trước khi aggregate, phải giữ thêm `cluster`/`tenant` theo ranh giới sử dụng và phân quyền phù hợp; không để aggregation hợp nhất hai tenant mà dashboard người dùng lại trình bày như dữ liệu của một tenant.

### 5.5. Kiểm tra cú pháp và nạp rules

Trong môi trường lab có `promtool` đúng phiên bản Prometheus, các lệnh **tham khảo để người học chạy sau khi đã tạo file**:

~~~bash
promtool check rules /etc/prometheus/rules/application-dashboard.yml
promtool check config /etc/prometheus/prometheus.yml
~~~

`promtool check rules` kiểm tra cấu trúc/cú pháp, **không đảm bảo** expression tồn tại dữ liệu hoặc đơn vị đúng. Khi triển khai, có thể reload rule config qua cơ chế Prometheus hỗ trợ (chẳng hạn reload endpoint được cho phép hoặc gửi tín hiệu phù hợp) hoặc restart có kiểm soát; không giả định file được nạp chỉ vì đã thay trên disk.

Kiểm tra rule group trong trang **Status / Rules** của Prometheus hoặc API `/api/v1/rules` theo version, xem state/health, last evaluation và last error nếu hiển thị. Sau đó query metric mới trực tiếp, ví dụ `service:http_requests:rate5m` trong Prometheus Explore/Grafana Explore.

### 5.6. Rule unit test với dữ liệu đã biết

Prometheus có cơ chế `promtool test rules` sử dụng YAML test-case khai báo input series và expected outputs. Với rule mới, bổ sung test cho:

- Counter tăng đều và multiple pods.
- Counter reset trong một pod.
- No 5xx traffic, zero traffic và missing input.
- Chia theo service/environment/region.
- Histogram buckets monotonic và p95/p99 sau aggregate.
- Rule output labels đúng sau `sum by`.

Unit test đảm bảo một số logic với fixture; vẫn cần **runtime validation** trước khi dùng production. Bài này hướng dẫn kiểm tra, không tự nhận đã chạy `promtool` trên hệ thống thật.

## 6. Xác minh dữ liệu recording rule đã được tạo và còn tươi

### 6.1. Điều kiện xuất hiện của recorded series

Sau khi rule được nạp:

1. Input series phải tồn tại trong Prometheus/ruler tenant được chọn.
2. Expression phải trả output vector có giá trị.
3. Rule phải chạy thành công ở ít nhất một evaluation.
4. Output phải được ghi thành time series và query datasource phải thấy được.
5. Labels trong output phải khớp query selector của dashboard.

Nếu expression trả empty vector, rule có thể **không tạo series** cho service đó. Nếu expression lỗi, rule có thể giữ lại sample cũ trong một khoảng hoặc output bị stale theo semantics của backend. Phân biệt “không có traffic” với “không có output do rule lỗi”.

### 6.2. Xem timestamp và tuổi sample

Trong Grafana Explore, query:

~~~promql
service:http_requests:rate5m{environment="staging", service="checkout"}
~~~

Với backend PromQL hỗ trợ hàm tương ứng, có thể tham khảo:

~~~promql
time()
-
timestamp(
  service:http_requests:rate5m{
    environment="staging",
    service="checkout"
  }
)
~~~

Đây là **độ tuổi sample** theo giây tại thời điểm query evaluation. Khi rule hoạt động định kỳ, giá trị thường gần bằng trễ từ lần đánh giá gần nhất, cộng ảnh hưởng ingest/query. Nó không trực tiếp đo network request latency hay khả năng dữ liệu ứng dụng được scrape kịp thời.

Tìm sample timestamp thay vì chỉ tin dashboard hiển thị một giá trị Stat “Last not null”. Nếu rule không còn tạo samples, Grafana có thể tiếp tục hiển thị giá trị cũ theo reducer/transform và khiến người dùng tưởng hệ thống ổn định.

### 6.3. Cửa sổ rate và chu kỳ đánh giá

Ví dụ:

- Scrape interval: 15s.
- Rule interval: 30s.
- Rate range: 5m.
- Dashboard query step: 30s.
- Dashboard refresh: 60s.

Mỗi điểm rule tại `10:05:30` là một kết quả `rate(...[5m])` được đánh giá ở thời điểm đó. Nếu dashboard raw query được đánh giá ở `10:05:45`, nó nhìn cửa sổ nguồn dịch thêm 15 giây. Hai series có thể hơi khác ngay cả khi logic đúng. Để kiểm chứng chính xác, so trên **cùng evaluation timestamp** của sample rule.

### 6.4. Rule và datasource có ở cùng backend?

Một dashboard dùng Prometheus datasource A trong Grafana nhưng rule lại chạy trong Mimir tenant B có thể trả No Data dù cả hai đều kết nối thành công. Kiểm tra:

- Grafana datasource UID và URL.
- Prometheus/ruler instance hoặc tenant chứa rule.
- Remote write/remote read, nếu có.
- Tên metric, labels và timestamp của samples đã record.
- Permissions tới tenant/namespace.

Trong cluster dùng nhiều Prometheus replicas, không mặc định mỗi replica đã nạp cùng rules; trạng thái khác nhau có thể làm dashboard khó tái hiện.

## 7. Cập nhật dashboard từ query raw sang recorded metric

### 7.1. Giữ một panel raw để làm đối chứng

Trước khi thay panel production, tạo **bản dashboard test** hoặc panel đối chứng để giữ truy vấn raw. Ghi lại datasource UID, selectors, variables, time range, step, Min interval, Max data points và field unit.

Ví dụ raw query request rate:

~~~promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[5m]
  )
)
~~~

Recorded query tương ứng:

~~~promql
service:http_requests:rate5m{
  environment=~"${environment:regex}",
  service=~"${service:regex}"
}
~~~

Các variables trong hai query phải có giá trị giống nhau. Nếu dashboard cho chọn multi-value/All, xác minh định dạng `:regex` được nội suy đúng theo Grafana Prometheus datasource.

### 7.2. Raw và recorded error ratio

Raw:

~~~promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}",
      code=~"5.."
    }[5m]
  )
)
/
sum by (environment, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[5m]
  )
)
~~~

Recorded:

~~~promql
service:http_requests_5xx:rate5m{
  environment=~"${environment:regex}",
  service=~"${service:regex}"
}
/
service:http_requests:rate5m{
  environment=~"${environment:regex}",
  service=~"${service:regex}"
}
~~~

Cả hai trả **ratio 0–1** (nếu numerator/denominator đầy đủ). Đặt Grafana Unit **Percent (0.0–1.0)**, ví dụ raw 0.05 → 5%. Nếu panel raw nhân `* 100` rồi recorded không nhân, phải sửa cả unit và threshold để so được; không dùng hình dạng đường giống nhau thay cho kiểm tra raw values.

### 7.3. Raw và recorded p95 latency

Raw classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (environment, service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment=~"${environment:regex}",
        service=~"${service:regex}"
      }[5m]
    )
  )
)
~~~

Recorded buckets:

~~~promql
histogram_quantile(
  0.95,
  service:http_request_duration_seconds_bucket:rate5m{
    environment=~"${environment:regex}",
    service=~"${service:regex}"
  }
)
~~~

Đối với dashboard này, recorded bucket rates đã được aggregate theo `environment,service,le`. Không cần `sum by (le,service)` lần nữa nếu muốn giữ `environment` và không gộp các dịch vụ. Khi muốn tổng hợp ở cấp cao hơn, phải xem việc combine bucket rates có hợp lệ theo histogram schema/unit và nhu cầu phân tích.

### 7.4. Vì sao phải kiểm tra phiên bản rule sau khi đổi?

Nếu bạn đổi rule input window từ 5m sang 1m mà vẫn giữ tên `...:rate5m`, dashboard có thể có spike khác trước và người xem nhầm đây là thay đổi sản phẩm. Quản lý rule files và dashboard JSON/YAML trong Git, review release cùng nhau, gắn version/commit và lưu kết quả kiểm thử để có thể rollback.

### 7.5. Không thay thế panel ngay khi chỉ nhanh hơn

Trước khi chuyển dashboard chính thức:

- Kiểm tra output label set, unit và No Data behavior.
- Đối chiếu raw/recorded tại ít nhất baseline, biến động, peak và no-traffic window.
- Kiểm tra tần suất sample ghi mới và rule evaluation health.
- So latency ở cùng time range và step.
- Kiểm tra storage/chạy rule có đủ headroom.
- Xem dashboards/alerts khác có dùng metric cũ hoặc query raw không.

Rule có thể là lựa chọn hợp lý cho dashboard thường mở, nhưng không phải mọi ad-hoc query đều cần recording rule.

## 8. Phương pháp benchmark hiệu năng có kiểm soát

### 8.1. Đặt giả thuyết và phạm vi trước khi đo

Một kế hoạch thử nghiệm rõ ràng:

> “Với dashboard checkout/staging có 6 panels Prometheus trên khoảng 6 giờ và step 30s, thay các biểu thức raw nặng bằng recorded metrics sẽ giảm median query wall time ít nhất 50%, không làm thay đổi nhãn/đơn vị/giá trị ngoài tolerance đã định, đồng thời không đẩy rule evaluation vượt giới hạn vận hành.”

Đây là **mục tiêu kiểm thử tự chọn**, không phải tiêu chuẩn Grafana hay Prometheus bắt buộc.

### 8.2. Những biến phải giữ cố định

| Biến | Cách kiểm soát |
| --- | --- |
| Grafana datasource | Cùng UID, endpoint, tenant và credentials |
| Metric population | Cùng service/environment/version/cluster |
| Time range | Absolute start/end, ví dụ 6 giờ cố định |
| Query step | Cùng `Min interval`, `Max data points` hoặc step từ query inspector |
| Query range | Đều dựa trên cửa sổ 5m; không so 1m với 5m |
| Panel type | Cùng Time series hoặc query-only để tránh nhiễu rendering |
| Refresh/concurrency | Cùng mức; không tăng đồng thời người xem trong một nhóm |
| Backend load | Ghi lại CPU, queue, concurrent queries và compaction khi test |
| Cache | Lặp theo chiến lược cold/warm có ghi rõ, không lẫn hai chế độ |
| Rule evaluation | Rule đã chạy ổn định và có data; không tính warm-up thành tối ưu |

Nếu raw và recorded chạy ở hai backend khác cấu hình/resources, kết quả không chỉ phản ánh tác dụng của recording rule. Ghi rõ mọi khác biệt đó.

### 8.3. Quy trình A/B trong Grafana

1. Sao chép dashboard sang bản **benchmark** để không ảnh hưởng người dùng.
2. Tạo hai panels A và B tương đương về visualization, labels, time range và units.
3. Panel A chạy raw PromQL; panel B chạy recorded metric.
4. Tắt các transformations không cần hoặc giữ y hệt hai bên.
5. Mở **Query Inspector** của mỗi panel để lưu query cuối, datasource, step, query result và thời gian quan sát.
6. Lặp lại nhiều lần, ví dụ 20 lần ở cùng phạm vi; luân phiên thứ tự A/B để giảm ảnh hưởng cache và tải.
7. Ghi thêm thời gian backend xử lý/query statistics nếu backend/phiên bản cung cấp; không mặc định Grafana response time chính là thời gian thực thi PromQL.
8. So median (p50), p95, min/max và số query errors/timeouts; không chọn một lần nhanh nhất.
9. Đo dashboard-level load riêng, vì nhiều panel có thể chạy song song, đợi variable queries hoặc chậm ở frontend.
10. Nếu khác biệt chưa rõ, thử thêm time ranges 1h/6h/24h và các selector có cardinality khác nhau.

### 8.4. Query Inspector đo những gì?

Grafana Query Inspector giúp quan sát yêu cầu và phản hồi, query cuối, dữ liệu trả về, network/query timing hoặc thông tin thực thi tùy version/plugin. Chỉ số “Duration” ở một lớp có thể bao gồm proxy, network, response serialization và backend processing; **không tự xem đó là CPU time của Prometheus**.

Muốn định lượng backend, dùng Prometheus query logs/metrics, query statistics/API nếu phiên bản hỗ trợ, server profiling hoặc tracing riêng của đường truy vấn. Ghi **tên trường, đơn vị và nguồn đo** vào báo cáo; tránh cộng nhiều phép đo khác tầng như thể chúng là một.

### 8.5. Bảng kết quả benchmark giả định

Ví dụ sau là **dữ liệu giả định**, không phải một lần đo thực tế:

| Metric (20 lần, 6h range) | Raw query A | Recorded query B |
| --- | ---: | ---: |
| Median client-observed query time | 900 ms | 180 ms |
| p95 client-observed query time | 1.400 ms | 280 ms |
| Số lỗi/timeout | 0 | 0 |
| Output series | 40 | 40 |
| Query step | 30s | 30s |
| Time range | 6h | 6h |
| Tolerance data differences | Chưa chấm | Cần so từng series |
| Rule group evaluation health | Không áp dụng | Chưa chấm |

Nếu đúng cùng phạm vi và phép đo, median giảm từ 900 ms xuống 180 ms, tương đương **5 lần nhanh hơn** hoặc giảm **80% thời gian**. Nhưng chưa thể kết luận PASS nếu dữ liệu recorded bị thiếu labels, stale hoặc rule evaluation quá tốn kém. Một benchmark đúng phải báo cáo cả correctness và cost.

## 9. Đánh giá kết quả nhanh hơn có đáng đổi lấy chi phí không?

### 9.1. Phân biệt ba loại thời gian

- **Query latency:** thời gian thực thi/nhận kết quả query dashboard.
- **Rule evaluation duration:** thời gian engine tính expression định kỳ, có thể chồng với tải query khác.
- **Data freshness lag:** độ trễ giữa sự kiện, scrape, rule evaluation và điểm được panel hiển thị.

Có thể cải thiện query latency nhưng làm data freshness giảm hoặc gây quá tải rule group. Không tối ưu một KPI bằng cách phá KPI khác.

### 9.2. Ước lượng sample storage tăng thêm

Giả sử một group tạo **60 recorded series** với evaluation interval **30 giây**. Mỗi series nhận khoảng `24 × 60 × 2 = 2.880` samples/ngày nếu output luôn tồn tại. Tổng:

\[
60\times2.880=172.800\text{ samples/ngày}.
\]

Đây là **số samples ghi thêm**, không phải số bytes ổn định. Storage thực phụ thuộc encoding, compaction, labels/index, retention, replication, remote-write và object storage. Nếu nhóm chuyển từ 30s sang 15s mà không đổi số series, chi phí samples/ngày tăng xấp xỉ gấp đôi.

### 9.3. Khi recorded series giúp nhiều người đọc

Nếu một biểu thức raw tốn thời gian và được 100 người mở/refresh nhiều lần, rule tính trước mỗi 30 giây có thể làm giảm chi phí query lặp. Ngược lại, một ad-hoc panel chỉ được xem vài lần mỗi tuần có thể không đáng để tạo thêm rule chạy liên tục. Quyết định cần cân bằng:

\[
\text{Lợi ích query tiết kiệm}
\quad \text{so với}\quad
\text{chi phí evaluation + storage + vận hành}.
\]

Không quy đổi toàn bộ chi phí sang milliseconds rồi tuyên bố đã tối ưu hạ tầng nếu chưa đo CPU/memory/IO, sample ingest và query load tổng thể.

### 9.4. Tiêu chí chất lượng bốn chiều

| Trục đánh giá | Câu hỏi PASS |
| --- | --- |
| Correctness | Query raw và recorded có cùng population, labels, unit và giá trị trong tolerance? |
| Performance | Query p50/p95 và dashboard load time có cải thiện đủ mục tiêu? |
| Freshness/reliability | Rule đánh giá đều, không stale hoặc failed, không che missing data? |
| Resource cost | Evaluation duration, series count, sample ingest, RAM/CPU/retention có trong ngân sách? |

Chỉ báo cáo “recording rule hiệu quả” khi có đủ bốn góc nhìn. Nếu dữ liệu nhanh hơn nhưng sai hoặc mất nhãn, kết quả là **FAIL**.

## 10. Giám sát recording rule như một thành phần vận hành

### 10.1. Vì sao cần monitor rule?

Recording rule chuyển chi phí từ dashboard queries sang rule evaluator. Nếu group đánh giá chậm hơn interval, bị lỗi, overload hoặc output không còn, dashboard tối ưu có thể **hiển thị một chuỗi thiếu dữ liệu**. Vì vậy phải đặt monitoring cho chính pipeline tạo recorded metrics.

Các tín hiệu quan trọng:

| Tín hiệu | Ý nghĩa | Điều cần làm khi bất thường |
| --- | --- | --- |
| Rule group last evaluation duration | Một lần đánh giá group mất bao lâu | So với evaluation interval và mức sử dụng CPU |
| Rule evaluations failed | Số lần không đánh giá thành công | Xem query error, backend timeout, syntax, OOM |
| Last successful evaluation timestamp | Rule có đang được đánh giá theo lịch không | Kiểm tra scheduler, process, configuration |
| Recorded series timestamp | Dashboard có nhận sample mới không | So datasource/tenant, output của rule, dữ liệu nguồn |
| Backend samples/series/ingest rate | Rule có tạo thêm tải storage không | Kiểm tra cardinality, retention, remote write |
| Query CPU/memory/queue | Rule có làm nghẽn query engine không | Tái đánh giá interval, rule complexity, capacity |
| Error/no-data ở Grafana | Người dùng có thấy cảnh báo dữ liệu thiếu không | Kiểm tra reducer, stale value và rule health panel |

Một số Prometheus versions expose internal metrics dạng `prometheus_rule_group_last_duration_seconds` hoặc `prometheus_rule_evaluation_failures_total`. **Không giả định mọi distribution/Mimir/Thanos ruler có cùng metric name hoặc labels**; trước khi viết dashboard rule health, xem endpoint `/metrics`, trang Rules và tài liệu phiên bản đang chạy. Nếu có metric group duration thì có thể so với `30s` của group, nhưng phải dùng label selector đúng với metrics thực tế.

### 10.2. Evaluation duration sát interval

Ví dụ group interval 30 giây, last evaluation duration trung bình 28 giây và đôi lúc >30 giây. Đây là dấu hiệu mất headroom; có nguy cơ missed evaluations, trễ sample hoặc cạnh tranh tài nguyên. Đừng chỉ tăng `evaluation_interval` lên 5 phút rồi coi tối ưu thành công, vì điều đó làm giảm độ tươi và khả năng xem sự cố nhanh.

Cần cân nhắc:

- Giảm số series đầu vào bằng selector và nhãn đúng.
- Đơn giản hóa biểu thức hoặc tách nhóm theo workload/rules có dependency rõ.
- Tăng capacity query/ruler phù hợp kiến trúc.
- Tách workload dashboard khỏi workload alerting/critical rules nếu backend hỗ trợ.
- Điều chỉnh evaluation interval sau khi có yêu cầu freshness và benchmark.

### 10.3. Đánh giá lỗi và sự vắng mặt của rule

Nếu rule query trả rỗng:

1. Kiểm tra source metric raw còn tồn tại không.
2. Kiểm tra rule group đã được nạp, có health error không.
3. Kiểm tra expression riêng ở Prometheus Explore, tại thời điểm có dữ liệu nguồn.
4. Xem thiếu label nào khiến selector không còn khớp.
5. Đối chiếu tenant/datasource UID và source backend.
6. Kiểm tra sample timestamp để phát hiện output cũ.
7. Kiểm tra scrape gaps, process restarts và series staleness.

**Không** cấu hình `or vector(0)` hoặc `fill(null,0)` một cách máy móc để che mất rule failures. Số 0 thực và thiếu dữ liệu phải phân biệt được.

### 10.4. Một rule không nhất thiết chạy cho mỗi panel

Rule được evaluate theo interval độc lập với việc có ai mở dashboard. Nếu dashboard ít người dùng, lịch cố định có thể đắt hơn việc chạy raw query theo nhu cầu. Nếu dashboard thường truy vấn và nhiều panels cùng dùng một aggregate, reuse mới phát huy lợi ích.

Đánh giá tổng số rule groups/rules trong cả deployment, không chỉ group mới thêm. Một rule “nhanh” riêng lẻ vẫn có thể làm tổng scheduler load vượt capacity khi hàng trăm rule groups cùng đánh giá.

## 11. Kiểm chứng tính đúng bằng dữ liệu tổng hợp đã biết

### 11.1. Fixture ba pods của service checkout

Giả định ba pods của `checkout` trong `staging` phát ra 600 HTTP requests trong 5 phút, mỗi pod nhận 200 requests. Không có scrape gap hoặc counter reset trong fixture; mọi sample được căn theo biên đánh giá.

| Pod | Requests/5m | HTTP 5xx/5m | Req/s | 5xx/s |
| --- | ---: | ---: | ---: | ---: |
| checkout-a | 200 | 2 | 0,6667 | 0,0067 |
| checkout-b | 200 | 8 | 0,6667 | 0,0267 |
| checkout-c | 200 | 20 | 0,6667 | 0,0667 |
| **Tổng** | **600** | **30** | **2,0000** | **0,1000** |

Kết quả **đã biết** cho service:

\[
\text{request rate}=\frac{600}{300}=2\ \text{requests/s}
\]

\[
\text{5xx rate}=\frac{30}{300}=0{,}1\ \text{errors/s}
\]

\[
\text{error ratio}=\frac{30}{600}=0{,}05=5\%.
\]

Rule đúng phải sinh **một** series theo `environment="staging",service="checkout"` với request rate xấp xỉ 2,0; một series 5xx rate xấp xỉ 0,1. Dashboard ratio raw 0.05 phải format 5%.

### 11.2. Fixture histogram của cùng population

Giả sử mỗi completed request được ghi vào histogram duration tính bằng **seconds**. Cumulative counts cộng từ ba pods:

| Bucket `le` | Aggregated observations in 5m |
| --- | ---: |
| 0.1 | 180 |
| 0.3 | 450 |
| 0.5 | 540 |
| 1.0 | 588 |
| 2.0 | 600 |
| +Inf | 600 |

Số observations là 600; các buckets phải không giảm khi `le` tăng.

**p95:** rank `0.95 × 600 = 570` nằm trong bucket từ 0.5 đến 1.0 giây (cumulative 540 → 588).

\[
p95 \approx 0{,}5 +
\frac{570-540}{588-540}\times(1{,}0-0{,}5)
=0{,}8125\ \text{giây}.
\]

**p99:** rank `0.99 × 600 = 594` nằm trong bucket từ 1.0 đến 2.0 giây (588 → 600).

\[
p99 \approx 1{,}0+
\frac{594-588}{600-588}\times(2{,}0-1{,}0)
=1{,}5\ \text{giây}.
\]

Nếu các bucket rates được aggregate đúng (mỗi bucket cumulative count chia cho cùng 300 giây trong fixture), `histogram_quantile(0.95, ...)` và `histogram_quantile(0.99, ...)` sẽ cho giá trị gần 0.8125s và 1.5s. **Không** tính p95/p99 riêng từng pod rồi lấy trung bình.

### 11.3. Tại sao nên so theo đúng rule evaluation timestamp?

Một raw PromQL query `rate(...[5m])` tại 10:05:30 có thể khác recorded metric được tính từ 10:05:00 nếu request rate biến động trong 30 giây đó. Điều này là khác biệt **time alignment**, không tự động là lỗi rule.

Cách kiểm tra:

1. Tra một sample timestamp `t` của recorded metric.
2. Query raw expression ở đúng evaluation timestamp `t` với cùng datasource/tenant.
3. Query recorded metric tại `t`, bảo đảm value đến từ sample được evaluate ở `t`.
4. So label set và giá trị raw, không chỉ số hiển thị đã làm tròn.
5. Lặp lại cho giai đoạn ổn định, spike và hồi phục.
6. Nếu có cache/resampling/lookback, ghi rõ kết quả có dùng sample gần nhất hay đúng instant.

Sự chênh lệch ở các điểm không căn trục cần được giải thích trước khi đặt một tolerance quá rộng.

### 11.4. Kiểm tra labels bị mất hoặc bị thừa

Ví dụ output mong đợi:

~~~text
service:http_requests:rate5m{
  environment="staging",
  service="checkout"
} 2.0
~~~

Nếu output vẫn có `pod`, rule có thể không loại được chiều cấp pod; dashboard query có thể trả ba series, tăng chi phí và nhầm legend. Nếu output không còn `environment`, rule đã gộp hoặc làm mất khả năng chọn staging. Cả hai trường hợp có thể hiển thị một đường trông hợp lý nhưng **không đáp ứng thiết kế**.

### 11.5. Kiểm tra traffic bằng 0 và missing series

Một test chỉ có traffic thành công có thể có `http_requests_total{code="200"}` mà **không hề có** series `code="500"` nếu exporter chưa từng quan sát 5xx. Rule numerator `sum(rate(...{code=~"5.."}[5m]))` có thể trả empty vector, kéo theo error ratio no data thay vì 0%.

Nếu cần hiển thị 0% khi thực sự không có lỗi nhưng denominator có traffic, cần thiết kế cách tạo zero series hoặc vector matching an toàn trong instrumentation/PromQL, **không làm ẩn scrape/rule failures**. Với dashboard nghiêm túc, phân biệt ba trạng thái: 0 lỗi có traffic, 0 traffic, và không có telemetry.

## 12. Dữ liệu tổng hợp theo nhiều cấp và time range

### 12.1. Chọn cấp aggregate theo câu hỏi

| Nhu cầu | Labels nên giữ | Điều cần cân nhắc |
| --- | --- | --- |
| Sức khỏe tổng service | environment, service | Ít series; không drilldown route/version |
| Canary vs stable | environment, service, version | Có thể tăng cardinality khi version thay đổi |
| Route lỗi | environment, service, route | Route phải chuẩn hóa, không chứa ID tự do |
| Một region gặp sự cố | environment, service, region | Tránh gộp lỗi vùng cục bộ vào global |
| Tenant isolation | tenant + các nhãn được phép | Không aggregate qua tenant ngoài ý muốn |
| Histogram latency | environment, service, le (+ chiều cần thiết) | Bắt buộc giữ `le` cho classic histogram |

Dữ liệu tổng hợp cấp service tốt cho overview nhưng không thay thế raw metrics khi điều tra pod cụ thể. Dashboard có thể sử dụng **recorded metrics cho overview** và raw queries chỉ khi drilldown/Explore.

### 12.2. Rate window cố định và nhu cầu zoom

Rule `service:http_requests:rate5m` luôn phản ánh rate trong cửa sổ 5 phút, bất kể người dùng zoom vào 30 giây hay 30 ngày. Trong khi đó panel raw dùng `$__rate_interval` có thể tự chọn cửa sổ rate khác theo query resolution/scrape interval.

Để so đúng, benchmark raw dùng **`[5m]` cố định**. Sau đó cân nhắc:

- Một rule `rate1m` cho phát hiện spike ngắn, nếu tải và mục tiêu freshness cho phép.
- Một rule `rate5m` cho dashboard vận hành tổng quát.
- Một rule `rate30m` hoặc downsampled backend cho time range dài, nếu có nhu cầu.
- Dữ liệu raw khi cần kiểm tra chi tiết mà recorded metrics làm mượt quá mức.

Không đổi panel raw `$__rate_interval` thành recorded `rate5m` rồi khẳng định hai query phải luôn trùng ở mọi zoom level. Đây là một thay đổi **ngữ nghĩa cửa sổ tính toán**, cần được người dùng biết.

### 12.3. Recording rule khác downsampling và remote storage rollups

- **Recording rule:** tính PromQL expression theo lịch và tạo series mới.
- **Downsampling:** giảm số điểm ở độ phân giải thời gian theo cơ chế backend, thường phục vụ truy vấn lịch sử dài.
- **Grafana Min interval/Max data points:** điều chỉnh query resolution và lượng dữ liệu vẽ.
- **Dashboard transformations:** xử lý dữ liệu sau query trong Grafana.
- **Loki/Tempo query acceleration:** cơ chế dành cho logs/traces; không được thay bằng Prometheus recording rule.

Một hệ thống có thể dùng cả recording rules và downsampling, nhưng phải ghi rõ dữ liệu đang xem là raw, recorded hay downsampled. Khi đọc SLO, p95/p99 và incident ngắn, độ phân giải rất quan trọng.

### 12.4. Retention và lịch sử trước ngày tạo rule

Nếu hôm nay mới thêm recording rule, **hầu hết hệ thống không tự tính lại recorded series cho dữ liệu lịch sử từ tháng trước**. Query recorded 30 ngày có thể không có đoạn đầu, dù raw metrics vẫn còn retention. Muốn có lịch sử tương đương, cần chiến lược backfill được backend hỗ trợ, có kiểm soát chi phí, hoặc dùng raw query fallback và ghi rõ sự khác biệt.

Không “backfill” bằng cách đổi timestamp tùy ý hoặc copy samples ngoài quy trình kiểm thử; điều đó có thể gây trùng series, sai trạng thái hoặc vi phạm chính sách TSDB.

### 12.5. Xử lý query dùng recording metric ngoài retention

Một datasource Grafana có thể trỏ vào hệ thống long-term storage, nhưng recorded series chỉ được lưu ở Prometheus local retention ngắn nếu không remote-write. Khi dashboard đổi sang 90 ngày, những đoạn recorded series ngoài retention có thể trống. Xác minh data flow của recorded series tới long-term backend và retention policy trước khi dùng cho dashboards lịch sử.

## 13. Prometheus recording rules không tối ưu tất cả tín hiệu

### 13.1. Khi dashboard có Prometheus, Loki và Tempo

Một dashboard có thể đồng thời chứa:

- Prometheus: request rate, error ratio, latency quantiles, saturation.
- Loki: logs errors, log rate, text search và structured fields.
- Tempo: trace search, waterfall, trace links và service graph.
- Grafana transformations: join metrics/labels với các frames hoặc biến đổi kết quả nhiều targets.

Recording rule Prometheus có thể giảm chi phí **PromQL**. Nó không trực tiếp làm LogQL quét logs nhanh hơn, không làm TraceQL search nhanh hơn và không rút ngắn waterfall rendering của một trace cụ thể.

### 13.2. Kiểm tra bottleneck theo datasource

Trong Query Inspector, xem từng panel target và datasource UID. Nếu phần lớn thời gian nằm ở Loki hoặc Tempo:

- Với Loki: tối ưu stream labels, time range, filter/parser và volume logs theo phương pháp của Loki.
- Với Tempo: thu hẹp thời gian/selector TraceQL, dùng trace ID lookup khi đã biết ID, xem limits/index/ingest/retention theo backend.
- Với Grafana transformations: giảm frames có cardinality cao, tránh join dữ liệu quá lớn trong frontend.

Không mở thêm Prometheus rule chỉ để cải thiện một dashboard mà Prometheus đã trả dữ liệu nhanh.

### 13.3. Correlation cũng phải giữ nguyên

Sau khi đổi PromQL sang recorded metrics:

- Exemplar links có thể không được giữ như ở metric gốc tùy cách record/ingest. **Không mặc định** recorded series bảo toàn exemplars hoặc trace IDs.
- Data links tới logs/traces vẫn phải trỏ đúng datasource UID, service, environment và labels.
- Nếu rule làm mất `version` hoặc `region`, trace drilldown theo ngữ cảnh đó có thể không còn chính xác.
- Một metric có thể hiển thị “5% lỗi” nhưng không có exemplars; vẫn có thể dùng Loki logs/Tempo bằng trace ID hoặc request ID nếu instrumentation có.

Đưa **link/correlation behavior** vào acceptance criteria, không chỉ so số và tốc độ.

## 14. Triển khai rule có kiểm soát và kế hoạch rollback

### 14.1. Thứ tự triển khai giảm rủi ro

1. **Định nghĩa owner/SLI:** xác minh metric semantics, label scope, retention và query hiện tại.
2. **Thiết kế rule:** chọn naming, labels, group interval, rate window, expected cardinality.
3. **Static checks:** validate YAML/PromQL với công cụ phiên bản tương ứng, review no-secret/no-tenancy leakage.
4. **Staging:** nạp rule, chờ có output và theo dõi rule evaluation health.
5. **Correctness test:** so raw/recorded theo sample timestamp, trên baseline, spike, no-data.
6. **Performance test:** benchmark A/B và đo dashboard-level load.
7. **Resource test:** đo rule evaluation, series/sample ingest và storage/CPU trong ngân sách.
8. **Canary dashboard rollout:** chỉ một nhóm người dùng/panels dùng recorded metrics trước.
9. **Production promotion:** chuyển dashboard/recording rules cùng commit hoặc release có thứ tự.
10. **Post-deploy verification:** kiểm tra phiên bản rule và panel queries, freshness, no-data, query p95.
11. **Rollback:** giữ raw query hoặc feature switch có thể quay về; không xóa rule trước khi dashboard thôi phụ thuộc nó.

### 14.2. Không tạo vòng phụ thuộc khó hiểu

Nếu rule `A` dùng output của rule `B`, kết quả phụ thuộc thứ tự đánh giá và thời điểm samples xuất hiện; rule groups khác nhau có lịch riêng. Tránh tạo chuỗi rule dependencies dài không cần thiết. Nếu dùng, document thứ tự, evaluation intervals, freshness budget và test trên backend/version cụ thể.

Recording rule về error ratio thường có thể được tính từ hai base recorded rates, nhưng việc tách thành các rules phụ thuộc nhau phải được xem xét cẩn thận để tránh dùng sample cũ hoặc missing numerator. Với dashboard thông thường, chia hai rates ngay tại query có thể đủ nhanh và dễ hiểu.

### 14.3. Rollback dashboard khác rollback rule

Khi query recorded sai, ưu tiên chuyển panel về raw PromQL đã được kiểm chứng, sau đó sửa rule và test lại. Nếu xóa recorded metric hoặc ngừng rule ngay khi dashboard vẫn phụ thuộc, dashboard sẽ thành No Data. Rollback cấu hình YAML không tự xóa mọi samples lịch sử đã ghi, cũng không khôi phục được raw metrics đã hết retention.

Ghi lại version/cấu hình trước–sau, ai phê duyệt, thời điểm chuyển và kết quả benchmark để tránh lặp lại một thay đổi không hiệu quả.

## 15. Bài thực hành A — xác minh rule với fixture đã biết

### 15.1. Bối cảnh

Staging có ba pods checkout, mỗi pod ghi metrics counter và classic histogram; cửa sổ kiểm tra là 5 phút, tổng 600 HTTP requests và 30 responses 5xx. Dashboard dùng Prometheus datasource cùng backend/ruler có thể đọc raw và recorded series.

Số liệu mong đợi độc lập với Grafana:

| Chỉ số | Expected |
| --- | ---: |
| Tổng requests trong 300s | 600 |
| Tổng 5xx trong 300s | 30 |
| Request rate | 2,0000 req/s |
| 5xx rate | 0,1000 errors/s |
| Error ratio raw | 0,0500 |
| Error ratio formatted | 5,00% |
| Classic histogram p95 | 0,8125s |
| Classic histogram p99 | 1,5000s |
| Output label keys | environment, service |
| Histogram output label keys | environment, service, le |

Các expected numbers chỉ áp dụng cho **fixture** được mô tả ở phần 11, không phải yêu cầu production bắt buộc. Nếu dữ liệu nguồn không đủ hoặc không khớp 600 observations, trước tiên sửa input/test dataset thay vì chỉnh panel cho giống bảng.

### 15.2. Nhiệm vụ

1. Tạo rule group trong staging từ ví dụ ở phần 5, dùng đúng metric names/labels của fixture.
2. Validate YAML/PromQL và xác nhận rule group đã được nạp.
3. Query `service:http_requests:rate5m{environment="staging",service="checkout"}`.
4. Query `service:http_requests_5xx:rate5m{environment="staging",service="checkout"}`.
5. Tạo hai panel raw/recorded error ratio với Unit Percent (0.0–1.0).
6. Tạo hai panel raw/recorded p95 từ classic histogram.
7. So query ở đúng rule evaluation timestamp để hạn chế sai khác do lệch cửa sổ.
8. Kiểm tra output label set không có `pod`, `route` nếu thiết kế chỉ giữ environment/service.
9. Kiểm tra series freshness và rule evaluation errors.
10. Viết báo cáo PASS/FAIL, ghi rõ tolerance và số samples thực.

### 15.3. Đối chiếu trực tiếp trong PromQL

Với dữ liệu đã căn thời điểm và cùng một backend, có thể thử biểu thức kiểm tra chênh lệch tuyệt đối:

~~~promql
abs(
  service:http_requests:rate5m{
    environment="staging",
    service="checkout"
  }
  -
  sum by (environment, service) (
    rate(
      http_requests_total{
        environment="staging",
        service="checkout"
      }[5m]
    )
  )
)
~~~

Khi đánh giá tại các timestamp **không trùng** lần rule chạy, biểu thức có thể có độ lệch vì recorded query dùng sample gần nhất; đừng mặc định chênh lệch khác 0 nghĩa là lỗi. Với kiểm chứng đúng đắn, ghi lại rule evaluation timestamp và so giá trị ở cùng thời điểm đó; sử dụng instant queries nếu phù hợp.

### 15.4. Đáp án gợi ý

- Recorded request rate khoảng **2 req/s**.
- Recorded 5xx rate khoảng **0,1 errors/s**.
- Tỷ số khoảng **0,05**, hiển thị **5%** với Unit Percent (0.0–1.0).
- Bucket rates giữ label `le`, p95 khoảng **0,8125s**, p99 khoảng **1,5s**.
- Nếu output còn ba series `pod`, aggregation chưa đạt mục tiêu.
- Nếu output mất `environment`, recorded metric không còn dùng an toàn cho dashboard có nhiều environments.
- Nếu output 0 hoặc No Data, cần xem raw counters và rule health, không tự xác nhận PASS.

**Tiêu chí đạt:** số liệu đúng trong tolerance, label scope đúng, samples còn tươi và không có rule evaluation errors. Nêu được rằng precomputation không chứng minh hiệu năng nếu chưa benchmark.

## 16. Bài thực hành B — benchmark raw và recorded dashboard

### 16.1. Dataset thời gian truy vấn giả định

Hai panels được chạy luân phiên trên cùng datasource, cùng time range 6 giờ, step 30 giây, 40 output series và cùng visualization. Sau khi warm-up, đo 10 lượt mỗi bên:

| Lượt | Raw (ms) | Recorded (ms) |
| --- | ---: | ---: |
| 1 | 820 | 140 |
| 2 | 870 | 150 |
| 3 | 900 | 160 |
| 4 | 920 | 170 |
| 5 | 950 | 180 |
| 6 | 980 | 190 |
| 7 | 1.010 | 200 |
| 8 | 1.040 | 220 |
| 9 | 1.100 | 240 |
| 10 | 1.200 | 300 |

Đây là số **giả định phục vụ bài toán**, không phải kết quả từ Grafana thực. Để benchmark production đáng tin hơn, nên lấy nhiều lượt hơn, luân phiên thứ tự theo thời gian thực, kiểm tra cache và backend load.

### 16.2. Yêu cầu

1. Tính median raw query time và median recorded query time.
2. Tính hệ số speedup và tỷ lệ giảm thời gian dựa trên median.
3. Cho biết có thể tin p95 từ 10 lượt đo này không, vì sao?
4. Nếu recorded output thiếu label `version` mà dashboard yêu cầu canary/stable, có thể PASS không?
5. Nếu group evaluation mất 25s trên interval 30s, nên kết luận tối ưu thành công ngay không?
6. Nếu recorded query dùng time range 1h thay vì 6h, benchmark còn công bằng không?
7. Nếu query latency giảm mà total Grafana page-load time không đổi, bước tiếp theo là gì?
8. Đề xuất bảng đo production gồm query p50/p95, dashboard load, rule health, sample freshness, series count và error rates.

### 16.3. Đáp án

Median raw là trung bình hai giá trị giữa (950 và 980 ms): **965 ms**.

Median recorded là trung bình 180 và 190 ms: **185 ms**.

Speedup xấp xỉ:

\[
\frac{965}{185}\approx5{,}22\ \text{lần}.
\]

Giảm thời gian theo median:

\[
\frac{965-185}{965}\times100\%\approx80{,}83\%.
\]

Đây là cải thiện lớn **trong bộ số giả định**, nhưng không đủ để chứng minh thí nghiệm thực. Với chỉ 10 mẫu, ước lượng p95 rất không ổn định; cần thêm lượt đo/tải và quy tắc định nghĩa quantile. Sai label `version` hoặc rule gần hết evaluation budget là vấn đề correctness/reliability: dashboard **không PASS** cho use case canary cho dù query nhanh hơn.

Nếu dashboard load không đổi, đo variable queries, Loki/Tempo targets, network, browser rendering và panel concurrency thay vì tiếp tục tối ưu duy nhất PromQL.

### 16.4. Mẫu ghi chép benchmark

| Trường | Giá trị cần ghi |
| --- | --- |
| Dashboard UID / panel ID | ID thật |
| Grafana datasource UID | UID thật |
| Prometheus/ruler backend | Instance, tenant và version |
| Git commit của rules | Commit đã triển khai |
| Metric population | Service/environment/version/cluster |
| Raw query | PromQL cuối sau nội suy |
| Recorded query | PromQL cuối sau nội suy |
| Time range / step | Absolute start-end / step |
| Caching | Cold/warm và phương pháp |
| Query p50/p95 | Raw và recorded, n đủ lớn |
| Dashboard load time | Giá trị người dùng quan sát |
| Input/output series | Labels, cardinality, number of points |
| Correctness error | Delta tuyệt đối/tương đối, units, missing labels |
| Freshness | Tuổi sample, rule interval |
| Rule health / cost | Evaluation failures/duration, CPU/ingest |
| Kết luận | PASS, FAIL hoặc NOT TESTED kèm bằng chứng |

**Tiêu chí đạt:** kết luận có điều kiện, không “cherry-pick” một lần chạy và không đánh đổi tính đúng hoặc sự tươi mới để lấy query latency thấp.

## 17. Ma trận test cases và điều kiện nghiệm thu

### 17.1. Ma trận kiểm thử gợi ý

| ID | Tình huống | Expected | Phân loại |
| --- | --- | --- | --- |
| RR-01 | File rules hợp lệ | Cú pháp/structure hợp lệ; group load được | Correctness |
| RR-02 | Service checkout có traffic | Rule tạo output đúng labels và values | Correctness |
| RR-03 | Multi-pod counter reset | `rate` xử lý per series trước aggregate | Correctness |
| RR-04 | HTTP 5xx ratio | Numerator/denominator cùng population; raw ratio 0–1 | Correctness |
| RR-05 | Classic histogram | `le` giữ lại, p95/p99 tính từ bucket rates | Correctness |
| RR-06 | Canary vs stable | `version` được giữ nếu dashboard cần | Correctness |
| RR-07 | Multi-environment | Không gộp staging với production | Correctness/security |
| RR-08 | Missing 5xx series | Phân biệt 0 error và No Data | Correctness |
| RR-09 | Scrape target down | Rule/panel không che thiếu telemetry | Reliability |
| RR-10 | Rule evaluation failed | Rule health cảnh báo; không hiển thị stale như mới | Reliability |
| RR-11 | Rule interval | Samples xuất hiện đúng cadence/tolerance | Freshness |
| RR-12 | Raw vs recorded query | Time range, step, labels, window được kiểm soát | Benchmark |
| RR-13 | Query duration | p50/p95 cải thiện đạt mục tiêu đã định | Performance |
| RR-14 | Dashboard load | Cải thiện được kiểm tra ở cấp người dùng | Performance |
| RR-15 | Storage/cardinality | Recorded series và sample ingest trong ngân sách | Cost |
| RR-16 | Time range dài | Không có khoảng lịch sử recorded bị trống ngoài dự kiến | Correctness |
| RR-17 | Variable multi-value/All | Filter vẫn đúng, không lấy sai service | Correctness |
| RR-18 | Loki/Tempo panels | Không bị báo “tối ưu” nếu bottleneck ở tín hiệu khác | Scope |
| RR-19 | Exemplar/data link | Không mất khả năng điều tra mà không ghi chú | Correlation |
| RR-20 | Rollback | Chuyển về raw query và phục hồi dashboard an toàn | Recovery |

### 17.2. Ngưỡng mẫu cho một pilot, không phải tiêu chuẩn chung

Nhóm có thể tự đặt pilot gates, ví dụ:

- **Correctness:** sai khác median của raw và recorded ở các thời điểm căn chỉnh không vượt 1% đối với rate ổn định, với giải thích các điểm ngoại lệ; labels/units phải khớp tuyệt đối. Với histogram quantile, kiểm tra tolerance riêng theo bucket và fixture.
- **Performance:** query p50 giảm ít nhất 50%; query p95 không xấu đi ở các service quan trọng.
- **Freshness:** phần lớn recorded samples có tuổi trong ngân sách quan sát, chẳng hạn dưới 60s cho rule interval 30s, nhưng phải định nghĩa và theo dõi missing data riêng.
- **Reliability:** không có failures trong cửa sổ test; rule group duration còn headroom đáng kể so với interval.
- **Cost:** số series/samples tạo thêm, CPU/memory và remote-write không vượt budget đã duyệt.

Các con số là **ví dụ mục tiêu do nhóm đặt**, không phải default của Grafana/Prometheus. Với traffic biến động nhanh, ngay cả 1% khác biệt raw/recorded ngoài các evaluation timestamps có thể là bình thường; độ lệch phải được phân tích theo rule sample times và semantics trước khi chấm.

### 17.3. Quy tắc PASS/FAIL

**PASS** chỉ khi: (a) rule được nạp và đánh giá ổn định, (b) output đúng scope/labels/units và comparable values, (c) query/dashboard nhanh hơn theo phương pháp đo nhất quán, (d) freshness/cost trong budget, (e) không phá đường điều tra logs/traces cần thiết.

**FAIL** nếu: query nhanh nhưng metric sai, rule tạo dữ liệu stale bị che, kết hợp nhầm tenants/environments hoặc làm quá tải ruler.

**NOT TESTED** nếu: chưa có môi trường runtime để truy vấn, mới lint YAML hoặc mới đọc tài liệu. Đừng dùng số giả định của bài thực hành làm evidence rằng dashboard thật đã đạt.

## 18. Bảng xử lý sự cố raw–recorded không khớp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra ưu tiên |
| --- | --- | --- |
| Recorded query No Data | Rule chưa nạp, output empty, sai tenant/UID, thiếu metric nguồn | Check Rules page, expression raw, datasource và timestamps |
| Recorded metric có thêm `pod` | Grouping chưa loại pod, rule chưa deploy mới | So `sum by` và output label set |
| Recorded metric mất `environment` | Rule gộp môi trường | Kiểm tra label-preservation và ranh giới tenant |
| Giá trị giống dạng nhưng lệch điểm | Rule interval khác query step/evaluation time | So tại cùng rule sample timestamp |
| Spike ngắn mất trên recorded | Rate window cố định dài, evaluation quá thưa | Cân nhắc rate1m/step/freshness, giữ raw drilldown |
| Error ratio hiển thị 0,05% thay vì 5% | Dùng Percent (0–100) cho raw ratio 0.05 | Đặt Percent (0.0–1.0) hoặc đổi query/Unit đồng bộ |
| Error ratio >100% | Scope tử/mẫu khác hoặc cặp labels không match | So label set, window và raw values |
| Error ratio No Data khi 0 lỗi | Chưa tồn tại series 5xx trong input | Kiểm tra instrumentation và zero-series semantics |
| p95 recorded khác p95 raw nhiều | Quên `le`, cộng/trung bình p95, khác histogram schema | Đối chiếu bucket rates và label set |
| Query mới vẫn chậm | Recorded series còn cardinality cao, output nhiều điểm hoặc bottleneck network | Xem Query Inspector, backend stats, labels, step |
| Grafana page-load không giảm | Variable query, Loki/Tempo hoặc rendering chiếm thời gian | Đo từng panel/datasource và frontend |
| Rule evaluation failed | Bad expression, backend timeout, resource pressure | Rules UI, logs, internal metrics |
| Rule group quá sát interval | Query/ruler không đủ headroom | Giảm expression cost/cardinality, capacity planning |
| Rule tạo series nhưng rất cũ | Group ngừng chạy, sample stale, query giữ giá trị cũ | Xem timestamp(), rule health, refresh behavior |
| Time range 90 ngày bị mất đầu | Rule mới tạo, chưa backfill hoặc retention khác | So recording start time, long-term storage |
| Grafana thấy metric nhưng tenant khác | Trỏ nhầm datasource/backend/tenant | Kiểm tra datasource UID, URL, credentials, labels |
| Exemplars biến mất sau tối ưu | Recorded series không giữ metadata exemplar như raw | Kiểm tra links, giữ raw panel hoặc đường trace lookup riêng |
| Storage tăng sau rollout | Rule thêm series/samples ở interval ngắn | Đo cardinality, ingest/retention và remote write |
| Pod restart làm rate đột biến | Aggregation/reset xử lý sai | So raw counters per pod và rule rate-before-sum |
| Dashboard rollback rồi No Data | Rule/datasource xóa trước khi panel được đổi | Khôi phục raw query/datasource tham chiếu trước |

**Thứ tự chẩn đoán:** kiểm tra nguồn/label → rule expression → rule evaluation health → timestamp/freshness → Grafana query parameters → unit/visualization → backend performance → dashboard load tổng thể. Không sửa threshold, đổi unit hoặc xóa dữ liệu TSDB để “làm đẹp” biểu đồ trong khi nguyên nhân chưa được xác định.

## 19. Checklist trước khi thay query trên dashboard chính thức

- [ ] Có baseline performance đo bằng Query Inspector/backend stats trước thay đổi.
- [ ] Đã chứng minh raw query thực sự là bottleneck, không phải Loki/Tempo/frontend.
- [ ] Metric input là counter/gauge/histogram đúng loại và unit.
- [ ] Rate được tính per-series trước khi aggregate counters.
- [ ] Rule group, evaluation interval và rate window được ghi rõ.
- [ ] Output labels đủ cho service/environment/version/region/tenant theo yêu cầu.
- [ ] Không giữ labels high-cardinality không cần thiết (user ID, trace ID, raw path).
- [ ] Histogram classic giữ `le` và bucket rates; không trung bình p95/p99 per pod.
- [ ] Numerator/denominator của error ratio dùng cùng population/labels.
- [ ] Unit Percent 0–1, seconds và req/s phù hợp raw values.
- [ ] Đã thử no-traffic, no-error, target-down, missing series và counter reset.
- [ ] Rule file đã validate, group load được, không có runtime errors.
- [ ] Grafana datasource UID/tenant trỏ backend chứa recorded metric.
- [ ] Rule evaluation duration có headroom so với interval.
- [ ] Recorded samples có timestamp và độ tươi trong budget.
- [ ] Query raw và recorded so tại cùng rule evaluation timestamp khi chấm correctness.
- [ ] Dashboard benchmark giữ cùng absolute range, step, selectors và cache strategy.
- [ ] Có nhiều lượt đo, p50/p95 query duration và dashboard page-load evidence.
- [ ] Số recorded series/samples, CPU/memory và retention/remote write đã được tính đến.
- [ ] History trước ngày rule tạo không bị hiểu sai là metric bằng 0.
- [ ] Raw drilldown/links tới Loki/Tempo/exemplars vẫn hoạt động hoặc có giải pháp thay thế.
- [ ] Đã test variable multi-value/All và environment boundaries.
- [ ] Có Git commit, owner, kế hoạch rollout, monitor và rollback.
- [ ] Báo cáo tách kết quả thử nghiệm thật khỏi dữ liệu minh họa.
- [ ] Bài viết/CI không tự nhận runtime PASS khi chưa chạy trên môi trường thực.

**Kết luận:** Recording rule có thể giúp Grafana load dashboard metrics nhanh hơn bằng cách tính sẵn các aggregate từ Prometheus, nhưng đó là sự **dịch chuyển chi phí**, không phải phép tối ưu miễn phí. Hãy kiểm tra **đúng phép tính và bộ nhãn, đúng thời điểm đánh giá, đúng query step, hiệu quả thực đo được và sức khỏe ruler**, rồi mới quyết định thay query trên dashboard chính thức.

## 20. Tài liệu tham khảo chính thức

- Prometheus — Recording rules: https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- Prometheus — Rule group configuration: https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/#configuring-rules
- Prometheus — PromQL basics: https://prometheus.io/docs/prometheus/latest/querying/basics/
- Prometheus — PromQL functions: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — PromQL operators/vector matching: https://prometheus.io/docs/prometheus/latest/querying/operators/
- Prometheus — Histograms and summaries: https://prometheus.io/docs/practices/histograms/
- Prometheus — Unit testing rules: https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/
- Prometheus — Management API / Rules API: https://prometheus.io/docs/prometheus/latest/querying/api/
- Prometheus — Storage: https://prometheus.io/docs/prometheus/latest/storage/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Prometheus query editor: https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/
- Grafana — Query Inspector and inspect data: https://grafana.com/docs/grafana/latest/panels-visualizations/panel-inspector/
- Grafana — Performance considerations: https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/
- Grafana — Loki datasource: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo datasource: https://grafana.com/docs/grafana/latest/datasources/tempo/

Các tài liệu nhánh `latest` có thể có API, metric names, schema hoặc UI khác phiên bản Prometheus, Mimir/ruler hay Grafana đang triển khai. Đối chiếu tài liệu của **đúng phiên bản**, xác minh metric labels và rule output thực tế. Tất cả số liệu fixture, thời gian benchmark và tiêu chí pilot trong bài là **minh họa**; việc tạo Markdown ở STEP 4 không đồng nghĩa đã chạy benchmark, test rules, production rollout hoặc Content QA chuyên môn của STEP 6 NEW.



