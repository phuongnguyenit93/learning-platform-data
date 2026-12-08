# Thu hẹp thời gian, nhãn và số nhóm ngay tại nguồn

Một dashboard Grafana của dịch vụ checkout có 24 panels. Mỗi lần mở, trình duyệt phải chờ nhiều truy vấn Prometheus, một panel logs tìm trên toàn bộ Loki streams, còn bảng top routes tạo hàng nghìn nhóm. Người trực chỉ cần biết tình trạng checkout trong 15 phút gần nhất, nhưng dashboard đang truy vấn 30 ngày và giữ cả những chiều như pod UID, request ID, user ID. Biểu đồ tải chậm, Prometheus phải xử lý nhiều time series, Loki đọc quá nhiều dữ liệu, và kết quả vẫn khó đọc.

Giải pháp hiệu quả thường bắt đầu **ở nguồn truy vấn**: giới hạn đúng khoảng thời gian, chọn đúng labels, tổng hợp về đúng số nhóm cần thiết trước khi dữ liệu được gửi tới Grafana. Một panel gọn sau khi query trả về nhiều triệu samples vẫn có thể tốn kém; ẩn bớt cột hoặc dùng transformation không làm backend quét ít dữ liệu hơn.

Bài học thuộc chương **Hiệu năng dashboard** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học sử dụng Explore, panels, variables, transformations và liên kết tín hiệu để phân tích sự cố. Trọng tâm ở đây là **thu hẹp thời gian, nhãn và số nhóm ngay tại nguồn**, đồng thời đo tác động trước/sau thay đổi.

Sau bài học, bạn có thể:

- Giải thích vì sao time range, query step và số samples ảnh hưởng thời gian/tài nguyên truy vấn.
- Chọn label selectors có tính chọn lọc cho Prometheus và Loki.
- Giảm cardinality và số nhóm bằng cách chỉ giữ những chiều cần cho câu hỏi vận hành.
- Dùng PromQL aggregation đúng thứ tự, đặc biệt với counter và histogram.
- Giới hạn Top N, tránh query toàn bộ routes/instances khi chỉ cần nhóm nổi bật.
- Thu hẹp LogQL bằng stream labels, time range và line filters trước các bước parse tốn kém.
- Giới hạn tìm kiếm Tempo/TraceQL theo service, status, duration và incident window.
- Thiết kế Grafana variables/All sao cho không vô tình mở rộng query scope.
- Biết khi nào recording rules, query caching hoặc dashboard refresh phù hợp.
- Phân biệt lọc tại datasource với transformations chạy sau khi dữ liệu đã được trả về.
- Dùng Query Inspector và Explore để xác định query tốn kém, rồi kiểm chứng kết quả.

## 1. Bắt đầu từ câu hỏi vận hành và chi phí truy vấn

### 1.1. Một dashboard nhanh phải trả lời câu hỏi đúng

Trước khi sửa query, hãy ghi câu hỏi mà panel cần trả lời:

| Câu hỏi | Dữ liệu cần | Phạm vi thường phù hợp |
| --- | --- | --- |
| Checkout có đang tăng lỗi? | Error ratio/RPS | 15–60 phút, theo service |
| Route nào có nhiều lỗi nhất? | Error count/rate theo route | 15–60 phút, Top N route |
| Latency p95 có vượt SLO? | Histogram buckets/quantile | 1–6 giờ hoặc theo incident |
| Pod nào đang bão hòa CPU? | CPU usage/limit theo pod | 15–60 phút, chỉ pods của service |
| Logs có lỗi ở thời điểm deploy? | Loki logs theo service/level | Vài phút quanh deploy |
| Trace nào chậm? | TraceQL theo service/duration | Cửa sổ incident, giới hạn thuộc tính |

Nếu câu hỏi chỉ yêu cầu tình trạng service, query theo từng user, request hoặc toàn bộ span là quá chi tiết. Nếu đang debug một request cụ thể, chỉ xem tổng hợp theo service có thể chưa đủ. **Độ chi tiết phải tương ứng với quyết định người dùng cần đưa ra.**

### 1.2. Bốn nguồn chi phí chính

1. **Thời gian và độ phân giải:** time range càng dài, query step càng nhỏ thì càng có nhiều điểm đánh giá.
2. **Số series/streams/spans:** selectors rộng và labels cardinality cao làm tăng lượng dữ liệu phải xét.
3. **Độ phức tạp của phép tính:** regex, parsing, joins, histogram quantiles, subqueries và transformations phức tạp có thể tăng CPU/memory.
4. **Tần suất và mức đồng thời:** nhiều panels, nhiều queries, refresh thường xuyên và nhiều người xem làm cùng lúc nhân tải.

Một panel có thể chậm do backend query, mạng, Grafana transformations hoặc render trình duyệt. Cần đo đúng lớp trước khi tối ưu.

### 1.3. Ước lượng tải dashboard

Một ước lượng đơn giản cho số lần thực thi query mỗi giây:

\[
QPS_{\mathrm{dashboard}}\approx
\frac{N_{\mathrm{viewers}}\times N_{\mathrm{queries\ per\ refresh}}}
{T_{\mathrm{refresh\ (seconds)}}}
\]

Ví dụ minh họa: 20 người xem, mỗi lần refresh thực thi 18 queries, refresh mỗi 30 giây:

\[
\frac{20\times18}{30}=12\ \text{query executions/second}
\]

Đây chỉ là ước lượng sơ bộ, chưa tính dashboard load, query retries, cache hits, panel visibility, Explore, alerting, hoặc query fan-out trong backend. Nó giúp nhận ra rằng giảm query count và refresh frequency có thể quan trọng như tối ưu một biểu thức đơn lẻ.

### 1.4. Đo trước khi thay đổi

Ghi lại:

- Dashboard load time và thời gian từng panel.
- Query duration, số rows/series/points trả về.
- Datasource và query type.
- Time range, step/max data points.
- Số panel và số queries trong mỗi panel.
- Query errors, timeouts và trạng thái No data.
- Mức tải backend nếu có dashboard/metrics vận hành cho Prometheus, Loki, Tempo.

Không chỉ ghi “dashboard chậm”. Hãy nêu panel/query cụ thể và thời điểm đo để có thể so sánh trước/sau.

### 1.5. Nguyên tắc ưu tiên

Thực hiện theo thứ tự:

1. Xác định panel không cần thiết hoặc trùng query.
2. Giới hạn time range và độ phân giải.
3. Thu hẹp datasource selectors bằng labels có tính chọn lọc.
4. Tổng hợp về số nhóm thực sự cần.
5. Đơn giản hóa parsing/expressions và chuyển phép tính lặp lại sang recording rules khi phù hợp.
6. Điều chỉnh refresh, caching và concurrency.
7. Kiểm tra lại tính đúng đắn của metric, SLI/SLO và drilldown.

Không tối ưu chỉ để có số thời gian nhỏ hơn nếu query mới bỏ mất lỗi hoặc thay đổi ý nghĩa thống kê.

## 2. Thu hẹp thời gian và độ phân giải truy vấn

### 2.1. Time range quyết định dữ liệu nào được xét

Một query dashboard có khoảng thời gian từ 30 ngày trước đến hiện tại sẽ xét nhiều dữ liệu hơn cùng query trong 15 phút. Hãy dùng:

- **15–60 phút:** triage sự cố đang diễn ra.
- **6–24 giờ:** xem thay đổi trong ngày hoặc sau deploy.
- **7–30 ngày:** xu hướng, capacity, seasonality và SLO window phù hợp.

Đây là gợi ý, không phải giới hạn cứng. SLO 30 ngày có thể cần 30 ngày dữ liệu; panel realtime không cần truy vấn 30 ngày chỉ vì dashboard khác đang dùng range đó.

Đặt default dashboard range theo mục tiêu chính, cho phép người dùng mở rộng khi cần. Panel link sang dashboard điều tra nên giữ đúng thời gian incident nếu người xem cần tái hiện một sự kiện lịch sử.

### 2.2. Query step và Max data points

Với Prometheus range query, Grafana gửi query cùng khoảng thời gian và độ phân giải (step). Step nhỏ tạo nhiều điểm trả về; step lớn giảm số điểm nhưng có thể bỏ qua spike ngắn hoặc làm đồ thị trông mượt hơn thực tế.

Các thiết lập liên quan trong Grafana có thể gồm:

- **Max data points:** giới hạn số điểm tối đa mà panel yêu cầu/hiển thị theo resolution.
- **Min interval:** ngăn query sử dụng interval nhỏ hơn mức phù hợp.
- **Query interval/step:** ảnh hưởng khoảng cách giữa các evaluation timestamps.
- **Time range:** from/to xác định cửa sổ truy vấn.

Ví dụ một panel rộng 1.000 pixels không cần 100.000 điểm chỉ để vẽ một đường. Nhưng giảm xuống 10 điểm có thể làm mất spike quan trọng. Hãy chọn resolution theo câu hỏi và kiểm tra khi zoom vào khoảng ngắn.

### 2.3. Dùng $__rate_interval cho counter

Với Prometheus counter, `rate()` cần đủ samples trong range vector. Grafana cung cấp macro `$__rate_interval` để chọn cửa sổ phù hợp với scrape interval và query resolution trong những cấu hình tương thích:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[$__rate_interval]
  )
)
```

Macro này không phải phép thay thế cho việc hiểu metric. Kiểm tra scrape interval, datasource settings và query được nội suy trong Query Inspector. Nếu dùng range quá ngắn so với scrape interval, rate có thể thiếu samples; quá dài thì spike ngắn bị làm mượt.

### 2.4. $__interval và $__rate_interval không giống nhau

- `$__interval` thường đại diện khoảng thời gian/step phù hợp với chiều rộng panel và time range.
- `$__rate_interval` được thiết kế cho range vector của các hàm rate trên counter, có tính đến scrape interval.

Không thay mọi `[5m]` bằng `$__interval` một cách máy móc. Nếu query là `rate(counter[...])`, hãy xem macro phù hợp. Nếu query là `avg_over_time(gauge[...])`, câu hỏi thống kê có thể yêu cầu một window khác.

### 2.5. Chọn query type Instant hay Range

**Range query** trả chuỗi điểm theo thời gian, thích hợp cho Time series. **Instant query** đánh giá biểu thức tại một thời điểm, phù hợp với Stat hoặc một giá trị hiện tại. Dùng range query cho một Stat có thể trả nhiều samples không cần thiết; dùng Instant cho panel xu hướng sẽ không tạo lịch sử.

Khi người dùng chọn time range lịch sử, Instant query thường đánh giá tại thời điểm kết thúc của range hoặc theo tùy chọn query tương ứng; kiểm tra UI và Query Inspector để tránh hiểu nhầm “current value” là giá trị hiện tại của wall clock.

### 2.6. Tránh range quá dài cho panel realtime

Một dashboard Last 30 days với 20 panels refresh mỗi 10 giây sẽ liên tục chạy các truy vấn dài, dù người xem chỉ quan sát phút gần nhất. Hãy cân nhắc:

- Default range ngắn hơn cho dashboard realtime.
- Refresh 30–60 giây hoặc phù hợp với scrape/ingestion.
- Panel xu hướng dài hạn dùng refresh chậm hơn hoặc dashboard riêng.
- Không refresh khi người dùng không cần dữ liệu mới từng giây.

### 2.7. Cửa sổ query phải khớp semantics

Đặt title rõ:

- `5xx ratio — rolling 5m`
- `p95 latency — last 1h`
- `SLO availability — rolling 30d`
- `CPU usage — last 15m`

Hai panels có time range dashboard giống nhau nhưng range vector/window khác nhau có thể trả lời các câu hỏi khác nhau. Không so sánh chúng như cùng một phép đo.

## 3. Thu hẹp label selectors trong Prometheus

### 3.1. Chọn các nhãn xác định đúng phạm vi

Một Prometheus metric thường có nhiều labels. Ví dụ:

```text
http_requests_total{
  environment="production",
  cluster="ap-southeast-1",
  namespace="commerce",
  service="checkout",
  route="/orders/{id}",
  method="POST",
  status_code="500"
}
```

Nếu câu hỏi là error rate của checkout production, các chiều như user ID, request ID hoặc pod hash không cần thiết. Selector nên giữ các chiều giúp khoanh đúng môi trường/service:

```promql
http_requests_total{
  environment="production",
  service="checkout",
  status_code=~"5.."
}
```

Nếu dashboard có variables, thay giá trị tĩnh bằng biến phù hợp. Hãy xác nhận label names đúng với instrumentation; không giả định mọi exporter dùng cùng tên `service`, `app` hay `job`.

### 3.2. Equality matcher thường dễ khoanh vùng hơn regex rộng

Khi biết chính xác giá trị, dùng matcher bằng:

```promql
http_requests_total{
  environment="production",
  service="checkout"
}
```

Regex matcher hữu ích cho multi-value hoặc pattern có chủ đích:

```promql
http_requests_total{
  environment="production",
  service=~"checkout|inventory"
}
```

Tránh selector quá rộng như `service=~".*"` khi panel chỉ cần một service. Regex phủ mọi giá trị không giúp thu hẹp tập series; negative matchers hoặc matcher trên label có độ chọn lọc thấp cũng có thể mở rộng phạm vi đáng kể.

Thứ tự viết các matcher trong dấu ngoặc không phải thủ thuật tối ưu đáng tin cậy. Điều quan trọng là **các điều kiện thực sự loại bỏ được nhiều series** và được hỗ trợ bởi label/index của hệ thống.

### 3.3. Tránh selector không giới hạn metric

Một query như:

```promql
{environment="production"}
```

có thể chọn nhiều metric families trong production. Nếu panel chỉ cần HTTP requests, thêm metric name:

```promql
http_requests_total{environment="production"}
```

Metric name là điều kiện quan trọng để tránh quét một phạm vi dữ liệu không cần thiết. Chỉ dùng selector tổng quát khi thực sự muốn khám phá nhiều metric trong Explore.

### 3.4. Nhãn không tồn tại và giá trị rỗng

Trong Prometheus, label matcher có thể khớp cả series không có label đó nếu giá trị được xem là rỗng theo semantics matcher. Vì vậy, selector:

```promql
http_requests_total{region!="ap-southeast-1"}
```

có thể bao gồm cả series không có `region`. Nếu câu hỏi yêu cầu chỉ những series có region, cần bảo đảm label được gắn nhất quán hoặc thêm điều kiện thích hợp như matcher không rỗng và kiểm tra semantics thực tế.

Không dùng label có schema không nhất quán để quyết định ranh giới production/staging hoặc tenant.

### 3.5. Chọn label có tính chọn lọc và ổn định

Một selector tốt thường gồm:

- Environment hoặc tenant đã được kiểm soát.
- Service/workload cụ thể.
- Cluster/namespace nếu cần khoanh vùng.
- Status class hoặc operation nếu câu hỏi cần.

Không thêm mọi label chỉ vì chúng tồn tại. Mỗi chiều thêm vào có thể tăng số nhóm đầu ra; một chiều high-cardinality như `request_id` có thể làm mỗi request thành một series riêng.

### 3.6. Đếm series trước khi thêm group-by

Để khám phá cardinality, có thể dùng các phép đếm trong PromQL, ví dụ:

```promql
count by (service) (
  count by (service, route) (
    http_requests_total{environment="production"}
  )
)
```

Ví dụ này đếm số route groups theo service trong tập series hiện có. Nếu cần biết số series thô, dùng:

```promql
count(http_requests_total{environment="production"})
```

Các phép đếm là một phép quan sát tại thời điểm đánh giá, không phải báo cáo cardinality hoàn chỉnh của toàn bộ TSDB. Có thể dùng Prometheus TSDB status/cardinality tools được quản trị cung cấp để phân tích sâu hơn.

### 3.7. Không đưa identifiers theo từng sự kiện vào metric labels

Các labels thường cần tránh vì cardinality cao:

- `request_id`, `trace_id`, `span_id`.
- `user_id`, `session_id`, `order_id`.
- URL path chứa ID thực như `/orders/938273`.
- Raw SQL, exception message hoặc chuỗi tự do.

Thay bằng route template `/orders/{id}`, status class, service, environment và những dimension có tập giá trị kiểm soát được. Correlation IDs phù hợp hơn trong logs/traces hoặc exemplars theo kiến trúc telemetry.

## 4. Tổng hợp về đúng số nhóm trong PromQL

### 4.1. Mỗi label trong by(...) tạo một chiều nhóm

Query:

```promql
sum by (service, route, method, status_code) (
  rate(http_requests_total{environment="production"}[5m])
)
```

trả về các nhóm theo service, route, method và status. Nếu có 8 services, 400 routes, 5 methods và 6 status codes, số nhóm lý thuyết có thể rất lớn (dù không phải mọi tổ hợp đều tồn tại).

Nếu câu hỏi chỉ là “service nào có error rate cao?”, bỏ route/method khỏi output:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="production",
    status_code=~"5.."
  }[5m])
)
```

Giảm dimensions đầu ra giúp giảm series Grafana phải xử lý và người trực phải đọc.

### 4.2. Dùng allow-list labels bằng sum by(...)

Với dashboard tổng quan, `sum by (service)` thường rõ hơn `sum without (pod)` nếu input có thể thêm nhiều labels mới theo thời gian. `without` giữ lại mọi label trừ những label đã liệt kê; khi instrumentation bổ sung label mới, output có thể vô tình tăng số nhóm.

Ví dụ:

```promql
sum without (instance, pod) (
  rate(http_requests_total{environment="production"}[5m])
)
```

có thể vẫn giữ route, method, status_code và các labels khác. Nếu muốn một nhóm/service, dùng:

```promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
```

Chọn `by` hoặc `without` theo semantics cần bảo toàn; không có một kiểu luôn đúng cho mọi query.

### 4.3. Tính rate trước khi aggregate counter

Với counter, thứ tự đúng thông thường là:

```promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
```

Không aggregate counter trước rồi mới áp dụng `rate()` nếu phép tổng hợp làm mất thông tin reset riêng của từng series. Rate từng counter series trước rồi mới cộng giúp Prometheus xử lý counter resets đúng hơn.

### 4.4. Chỉ giữ labels cần thiết cho phép tính tiếp theo

Ví dụ error ratio theo service:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="production",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
```

Hai vế phải có cùng grouping key `service` để phép chia vector matching tạo kết quả theo service. Không giữ thêm `pod` ở tử nhưng không có ở mẫu số nếu chưa chủ động cấu hình vector matching.

### 4.5. Histogram: giữ le đến khi tính quantile

Với classic histogram, p95 theo service:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
```

Label `le` phải còn lại khi gọi `histogram_quantile`. Nếu bỏ `le` trong aggregation, bucket boundaries mất và phép tính không còn đúng. Sau khi quantile được tính, kết quả có thể được hiển thị theo service mà không cần thêm route/pod nếu câu hỏi không yêu cầu.

### 4.6. Dùng Top N khi câu hỏi thực sự là “những nhóm nổi bật nhất”

Ví dụ Top 10 routes theo request rate:

```promql
topk(
  10,
  sum by (route) (
    rate(http_requests_total{
      environment="production",
      service="checkout"
    }[5m])
  )
)
```

Top N giảm số series được trả ra ở mỗi evaluation step, nhưng query vẫn phải xét dữ liệu cần thiết để xác định top. Với range query, membership có thể thay đổi theo từng step; legend có thể xuất hiện/biến mất khi route lên/xuống Top 10.

Nếu muốn “Top 10 tại thời điểm hiện tại”, cân nhắc Instant query. Nếu muốn xu hướng các routes có lỗi cao trong suốt khoảng, cần định nghĩa rõ ranking window/logic thay vì cho rằng Top N là danh sách cố định.

### 4.7. Tránh group theo pod khi dashboard chỉ cần service

Panel tổng quan:

```promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
```

Panel chi tiết instance:

```promql
sum by (pod) (
  rate(http_requests_total{
    environment="production",
    service="checkout"
  }[5m])
)
```

Đặt query theo từng câu hỏi/panel. Dashboard overview không cần giữ hàng trăm pod series; dashboard drilldown mới mở rộng khi cần xác định instance có vấn đề.

### 4.8. Recording rules cho phép tính lặp lại

Nếu nhiều dashboards liên tục tính cùng service request rate/error rate, Prometheus recording rules có thể lưu trước kết quả tổng hợp:

```yaml
groups:
  - name: service-dashboard
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (environment, service) (
            rate(http_requests_total[5m])
          )
      - record: service:http_errors:rate5m
        expr: |
          sum by (environment, service) (
            rate(http_requests_total{status_code=~"5.."}[5m])
          )
```

Đây là ví dụ, cần xác nhận label schema, rule evaluation interval, naming convention và tải Prometheus. Recording rules đánh đổi compute/query lặp lại để lưu thêm time series đã tính; chúng **không miễn phí** và phải được quản lý, review, test như cấu hình khác.

### 4.9. Không xóa dimensions nếu câu hỏi SLI cần chúng

Giảm nhóm quá mức có thể che khuất vấn đề:

- Gộp tất cả regions có thể che một region đang lỗi.
- Gộp tất cả routes có thể làm lỗi một endpoint bị pha loãng.
- Bỏ status code có thể khiến error ratio không tính đúng.
- Gộp histogram buckets sai cách có thể làm p95 không còn hợp lệ.

Trước khi bỏ label, hỏi: “Nếu label này bị mất, người trực có còn xác định được nơi cần hành động không?”

## 5. Cardinality: giảm số series từ thiết kế nguồn

### 5.1. Cardinality là số tổ hợp label values

Một metric có labels:

```text
environment: 3 values
service: 20 values
route: 200 values
method: 5 values
status_code: 6 values
```

có số tổ hợp tối đa theo lý thuyết là:

\[
3\times20\times200\times5\times6=360{,}000
\]

Không phải tất cả tổ hợp đều tồn tại, nhưng phép nhân cho thấy thêm dimension có thể làm số series tăng nhanh. Một label mới với hàng triệu giá trị như `request_id` có thể khiến cardinality tăng vượt xa khả năng quản lý.

### 5.2. Cardinality khác số nhóm đang hiển thị

- **Series cardinality:** số time series trong storage.
- **Query output cardinality:** số series/rows mà một query trả về.
- **Panel groups:** số nhóm người xem đang nhìn thấy.

`sum by(service)` giảm output series của query nhưng không xóa các source series đã lưu trong Prometheus. Muốn giảm cardinality lâu dài, cần sửa instrumentation/labels hoặc pipeline ingestion theo chính sách.

### 5.3. Thiết kế labels theo dimensions ổn định

Ưu tiên:

- Service/workload.
- Environment/cluster/region nếu có số lượng giới hạn.
- Route template hoặc operation name.
- HTTP method.
- Status class hoặc error category có tập giá trị hữu hạn.

Tránh:

- IDs theo từng request/user/order.
- Raw URL/path động.
- Exception text, SQL statement hoặc message.
- Timestamp chính xác, random values hoặc token.

### 5.4. Route template thay cho path thực

Không nên phát sinh:

```text
/orders/10001
/orders/10002
/orders/10003
```

Hãy chuẩn hóa:

```text
/orders/{id}
```

Route template giúp nhóm requests theo endpoint và tránh mỗi order ID thành một label value. Nếu framework tự động ghi raw path, cấu hình instrumentation để dùng route template hoặc một attribute có số lượng giá trị được kiểm soát.

### 5.5. Không dùng label làm nơi lưu trace context

Trace ID, span ID, request ID và user ID có ích cho điều tra một request nhưng không nên trở thành metric labels mặc định. Dùng:

- Logs có structured fields.
- Distributed traces và span attributes.
- Exemplars để liên kết metric sample với trace khi pipeline hỗ trợ.

Khi cần link từ metrics sang trace, dùng exemplar/correlation hoặc một cơ chế phù hợp, không biến mỗi Trace ID thành một time series.

### 5.6. Xem xét label cardinality ở từng lớp

Một label có thể ít giá trị trong Prometheus nhưng có cardinality rất cao trong Loki nếu dùng làm stream label. Loki index stream labels; đưa trace ID/user ID vào stream labels có thể tạo quá nhiều streams và làm chi phí index tăng. Với Loki, giữ labels ổn định, ít cardinality; các metadata có cardinality cao nên được lưu theo structured metadata hoặc trong log line tùy kiến trúc/version.

Với Tempo, resource attributes/span attributes cũng cần được cân nhắc khi thiết kế query và indexing. Không phải mọi attribute đều được index theo cùng cách; kiểm tra cấu hình backend và query capabilities của version.

## 6. Thu hẹp LogQL ngay trong Loki

### 6.1. Bắt đầu bằng stream selectors

Loki tổ chức logs thành streams dựa trên tập label. Query selector nên chọn đúng service/environment/namespace:

```logql
{service_name="checkout", environment="production", namespace="commerce"}
```

Tránh mở toàn bộ streams:

```logql
{}
```

Selector rộng buộc Loki xét nhiều dữ liệu hơn. Hãy dùng các labels ổn định đã được index để khoanh vùng; tên labels phụ thuộc pipeline ingestion, không mặc định mọi Loki deployment dùng `service_name`.

### 6.2. Dùng line filters trước parsing khi có thể

Ví dụ:

```logql
{service_name="checkout", environment="production"}
  |= "error"
  | json
  | level="error"
```

Bộ lọc chuỗi đơn giản `|= "error"` có thể loại bớt log lines trước khi parser JSON xử lý. Nếu chỉ lọc bằng field JSON, parser phải đọc các dòng thuộc stream selector trước khi áp dụng điều kiện field. Hãy đo query với log format thực tế và giữ semantics đúng: chữ “error” trong message chưa chắc là severity error.

### 6.3. Dùng đúng operator line filter

Các line filters phổ biến trong LogQL:

- `|=`: chứa chuỗi.
- `!=`: không chứa chuỗi.
- `|~`: khớp regex.
- `!~`: không khớp regex.

Khi chỉ cần chuỗi cố định, ưu tiên filter chuỗi thay vì regex phức tạp. Regex có thể cần nhiều CPU hơn, nhất là khi query đã chọn một lượng log lớn.

### 6.4. Parse đúng một lần và chỉ khi cần

Nếu panel chỉ đếm logs chứa từ `timeout`, không nhất thiết parse toàn bộ JSON:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="production"}
      |= "timeout" [5m]
  )
)
```

Nếu cần severity từ JSON:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="production"}
      |= "error"
      | json
      | level="error" [5m]
  )
)
```

Hai query trả lời hai câu hỏi khác nhau. Đừng bỏ parser nếu điều kiện chính xác là JSON field `level`, nhưng cũng đừng parse mọi field khi chỉ cần substring.

### 6.5. Giữ stream labels có cardinality thấp

Loki stream labels nên là những chiều ổn định và có số lượng giá trị được kiểm soát, ví dụ:

- `service_name` hoặc workload.
- `environment`.
- `cluster`/`namespace`.
- Một số thành phần workload/region phù hợp với kiến trúc.

Tránh đưa `trace_id`, `request_id`, `user_id`, `order_id` hoặc URL path động vào stream labels. Mỗi tổ hợp label có thể tạo stream mới, làm index/compaction và query tốn kém.

### 6.6. Structured metadata và fields trong log line

Metadata có cardinality cao vẫn có thể cần để điều tra. Tùy Loki version và ingestion schema, cân nhắc structured metadata hoặc giữ giá trị trong log line JSON thay vì biến thành stream labels. Cách filter và hiệu năng khác nhau:

| Vị trí dữ liệu | Tác dụng | Cân nhắc |
| --- | --- | --- |
| Stream labels | Chọn streams qua index | Giữ cardinality thấp và ổn định |
| Structured metadata | Lưu metadata bổ sung theo hỗ trợ của Loki | Hữu ích cho correlation/high-cardinality metadata, nhưng không phải stream label index |
| Log line JSON | Giữ payload và fields của event | Parse/filter sau stream selector; parsing có chi phí |

Không chuyển một field sang structured metadata mà chưa xác nhận schema/feature của Loki đang chạy.

### 6.7. Giới hạn thời gian và số dòng trả về

Loki query cũng chịu ảnh hưởng của from/to. Chọn cửa sổ incident đủ hẹp, giới hạn kết quả Explore/Logs view ở mức người trực cần đọc và tránh truy vấn toàn bộ ngày logs cho một panel realtime.

Nếu mục tiêu là xu hướng số lỗi, dùng metric query như `count_over_time` thay vì tải hàng trăm nghìn log lines để trình duyệt tự đếm. Nếu mục tiêu là đọc nội dung cụ thể, chọn cửa sổ và selector trước, rồi giới hạn số dòng hiển thị.

### 6.8. Đếm logs theo service/level thay vì trả mọi dòng

Ví dụ số lỗi theo service trong 5 phút:

```logql
sum by (service_name) (
  count_over_time(
    {environment="production"}
      |= "error" [5m]
  )
)
```

Đây là query minh họa; nó đếm substring `error`, không đảm bảo đúng severity semantics. Nếu log JSON có level chuẩn, dùng parser/field filter để đếm chính xác hơn. Grouping chỉ theo service giúp giảm số series đầu ra.

### 6.9. Tránh query không giới hạn khi dùng dashboard variables

Một Loki variable `service=All` có thể mở tất cả streams nếu custom All value là regex phủ mọi giá trị. Điều này có thể hợp lý trong một Explore ad hoc, nhưng panel dashboard tổng quan nên có default service/environment rõ ràng hoặc giới hạn phạm vi.

Khi dùng multi-value selector, xác nhận variable formatter phù hợp với regex và các label values thực. Đừng dùng string interpolation raw để xây LogQL từ dữ liệu không tin cậy.

## 7. Thu hẹp truy vấn traces trong Tempo

### 7.1. Traces thường tốn kém khi tìm quá rộng

Một trace có thể gồm nhiều spans và attributes. Search trên khoảng thời gian dài, nhiều services và điều kiện không chọn lọc có thể trả về nhiều kết quả hoặc phải xét nhiều trace records. Bắt đầu bằng:

- Incident time window.
- Resource service name.
- Environment/cluster nếu được ghi nhận.
- Status error hoặc duration threshold khi phù hợp.
- Operation/span name nếu cần khoanh vùng.

### 7.2. Ví dụ TraceQL giới hạn service và lỗi

```traceql
{ resource.service.name = "checkout" && status = error }
```

Đây là ví dụ TraceQL; resource attribute thực tế có thể khác. Chọn time range trong Grafana Explore/Tempo query context trước khi search.

### 7.3. Giới hạn trace duration để tìm traces chậm

```traceql
{ resource.service.name = "checkout" && trace:duration > 1s }
```

Duration threshold giúp tập trung vào traces vượt ngưỡng, nhưng không chứng minh trace đó là lỗi. Chọn threshold theo SLO hoặc baseline; một service batch có thể có traces dài bình thường.

### 7.4. Resource attributes và span attributes

`resource.service.name` mô tả service ở resource scope. Span attributes như operation, HTTP route hoặc database system nằm ở span scope tùy instrumentation. Chọn đúng scope để tránh query không khớp.

Không giả định attribute đã được index chỉ vì nó tồn tại trong span. Cấu hình search/index của Tempo và version có thể ảnh hưởng khả năng lọc/hiệu năng; kiểm tra backend capabilities.

### 7.5. Sampling và retention ảnh hưởng kết quả

Không tìm thấy trace không nhất thiết nghĩa là request chưa xảy ra:

- Sampling có thể không lưu trace đó.
- Trace có thể chưa được ingest.
- Retention đã xóa trace cũ.
- Trace ID/tenant/datasource sai.
- Attribute name hoặc query scope không khớp.

Dashboard nên hiển thị thời gian và nguồn tìm kiếm rõ. Đừng dùng No traces found để kết luận No traffic.

### 7.6. Mở một trace cụ thể khác với search traces

Nếu đã có Trace ID từ logs/exemplars, mở trực tiếp trace theo ID có thể chính xác hơn một search rộng. Khi cần tìm nhóm traces chậm, dùng TraceQL với service/time range và điều kiện phù hợp. Hai workflow có mục tiêu khác nhau; đừng gửi một Trace ID vào filter như một label Prometheus.

### 7.7. Giữ correlation nhưng không tạo cardinality metric

Trace ID hữu ích để nhảy từ log sang trace và ngược lại. Hãy giữ nó trong log fields/trace context hoặc cơ chế correlation được hỗ trợ. Không đưa trace ID vào Prometheus label hoặc Loki stream label chỉ để tiện lọc dashboard.

## 8. Giới hạn số nhóm và dữ liệu trả về cho Grafana

### 8.1. Chỉ group theo chiều người xem cần

Ví dụ:

| Panel | Grouping phù hợp | Tránh |
| --- | --- | --- |
| Service overview | service | pod, request_id, user_id |
| Route health | route template | raw path, order_id |
| Instance diagnostics | pod/instance của một service | mọi services trong cluster |
| Dependency overview | dependency/service | span_id, trace_id |
| Logs error count | service/level | mỗi message thành một nhóm |
| Latency distribution | bucket + service hoặc route cần thiết | labels không liên quan |

Nếu cần drilldown, tạo panel/link chi tiết. Đừng làm dashboard overview thành bảng inventory của mọi object telemetry.

### 8.2. Top N giảm output nhưng phải nêu cách xếp hạng

Một panel Top 10 routes có thể dùng error count, error rate, request rate hoặc p95. Mỗi metric dẫn tới danh sách khác nhau:

- Top by error count: route có nhiều lỗi tuyệt đối.
- Top by error ratio: route có tỷ lệ lỗi cao, nhưng có thể ít traffic.
- Top by request rate: route có traffic lớn.
- Top by p95: route có latency tail cao.

Title cần nói rõ ranking metric và time window. Có thể hiển thị thêm request volume để tránh ưu tiên sai một route có một request và một lỗi.

### 8.3. Không group theo label không phục vụ quyết định

Một query trả 2.000 series có thể render được nhưng legend/tooltip sẽ khó sử dụng và Grafana phải xử lý nhiều data frames. Trước khi group-by, tự hỏi:

- Người trực có cần biết từng giá trị riêng không?
- Có thể tổng hợp theo service/route trước không?
- Có thể dùng Table/Explore drilldown khi cần chi tiết không?
- Một panel có đang kết hợp các chiều cardinality khác nhau không?

### 8.4. Transformations không giảm chi phí query đã chạy

Grafana transformations xử lý dữ liệu sau khi datasource trả kết quả. Ví dụ:

- Filter data by values.
- Organize fields.
- Reduce.
- Join by field.
- Labels to fields.

Chúng có thể giảm số hàng hiển thị hoặc làm bảng dễ đọc, nhưng nếu Prometheus/Loki đã trả hàng triệu samples thì backend đã phải xử lý phần lớn chi phí đó. Hãy lọc/aggregate trong PromQL/LogQL/TraceQL trước, dùng transformations cho bước trình bày còn lại.

### 8.5. Chia panels theo độ chi tiết

Một dashboard tốt có thể chia:

1. Overview: service-level metrics và vài trạng thái chính.
2. Endpoint detail: route-level rates/errors/latency.
3. Instance detail: pod/instance resource signals.
4. Logs/Traces: mở Explore theo sự cố.

Người trực chỉ chạy query chi tiết khi cần. Các panels có thể sử dụng variables để thu hẹp service/route, thay vì luôn query mọi services/pods.

### 8.6. Giới hạn result size và field payload

Với Table/Logs/Traces, tránh trả các fields lớn hoặc nội dung không cần. Giới hạn số rows/log lines trong UI phù hợp với thao tác, và dùng data links để mở chi tiết. Tuy nhiên, giới hạn hiển thị phía client không nhất thiết giới hạn dữ liệu backend phải đọc; query và datasource limit mới là phần cần kiểm tra.

## 9. Variables không được vô tình mở rộng phạm vi query

### 9.1. Query variable nên được giới hạn bằng parent selector

Ví dụ biến `service` lấy service theo environment:

```text
label_values(
  http_requests_total{environment="$environment"},
  service
)
```

Đây là dạng query variable minh họa cho Prometheus datasource. Cú pháp và lựa chọn Query type trong UI có thể thay đổi theo Grafana version. Quan trọng là query lấy danh sách service từ **environment đang chọn**, thay vì lấy tất cả services trong toàn bộ hệ thống.

### 9.2. Chained variables

Ví dụ:

```text
environment → cluster → namespace → service
```

Mỗi variable con nên phụ thuộc vào parent để giảm danh sách options và tránh query panels trên phạm vi quá rộng. Nếu người dùng chọn production, danh sách service chỉ nên lấy trong production/cluster/namespace tương ứng.

Kiểm tra refresh behavior của variables:

- **On dashboard load:** cập nhật options khi mở dashboard.
- **On time range change:** chỉ cần khi options thực sự phụ thuộc khoảng thời gian.

Không refresh variable query mỗi lần đổi time range nếu danh sách services không phụ thuộc thời gian; điều đó tạo thêm query overhead.

### 9.3. Multi-value cần regex matcher tương ứng

Nếu variable cho phép nhiều service, query PromQL thường cần regex matcher:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="$environment",
    service=~"${service:regex}"
  }[$__rate_interval])
)
```

Không dùng `service="$service"` khi biến mở rộng thành chuỗi nhiều giá trị. Với regex formatting, Grafana escape các giá trị theo format của variable; vẫn phải kiểm tra query thực sau interpolation.

### 9.4. Include All có thể mở rộng toàn bộ dữ liệu

Một biến `service` có Include All với Custom all value `.*` có thể tạo selector khớp mọi service:

```promql
service=~"${service:regex}"
```

Khi chọn All, selector có thể rộng hơn đáng kể so với một service. Đừng đặt All làm mặc định cho dashboard cần query đắt tiền nếu người dùng chỉ thường xuyên xem một service.

Các lựa chọn:

- Đặt default service/namespace cụ thể.
- Chỉ cho All trên dashboard overview có giới hạn hợp lý.
- Tách dashboard overview và drilldown.
- Giới hạn time range hoặc group-by khi All được chọn.
- Đặt cảnh báo trong description nếu All tạo query rộng.

### 9.5. Không lạm dụng biến regex chứa mọi thứ

Một variable cho phép regex tùy ý có thể làm selector trở nên không chọn lọc. Nếu người dùng nhập `.*` hoặc pattern rộng, query có thể tải nhiều dữ liệu. Dùng query variables với options kiểm soát được, và hạn chế free-form regex trong dashboard dành cho người trực nếu không cần.

### 9.6. Repeat panels và rows có thể nhân số query

Một panel repeat theo 20 services có thể tạo 20 bản panel; nếu mỗi panel chạy 3 queries, một refresh có thể kích hoạt khoảng 60 query executions cho phần đó (tùy cách Grafana xử lý/cache). Repeat theo mọi pod/route có thể nhanh chóng tạo dashboard nặng.

Chỉ repeat theo tập nhỏ có ý nghĩa. Với nhiều giá trị, dùng Table/Top N hoặc dashboard chi tiết có filter thay vì lặp panel cho tất cả.

### 9.7. Datasource variables không nên thay đổi scope ngoài ý muốn

Một biến datasource cho phép chuyển Prometheus/Loki/Tempo hoặc staging/production. Khi user chọn All hoặc datasource khác, query semantics, labels, permissions và latency có thể thay đổi. Đặt defaults và options theo mục đích dashboard; kiểm tra datasource UID và quyền truy cập thay vì giả định mọi datasource tương đương.

## 10. Cấu hình panels và dashboard để giảm query overhead

### 10.1. Giảm panel và query trùng lặp

Một dashboard có 30 panels không nhất thiết tốt hơn dashboard có 12 panels. Hãy:

- Xóa panel không hỗ trợ quyết định nào.
- Gộp panels có cùng query nhưng chỉ khác cách trình bày nếu hợp lý.
- Dùng recording rules cho phép tính lặp lại nặng ở backend.
- Tách trang overview và trang deep dive.
- Không lặp một query giống nhau trên nhiều panels mà không có lý do.

Grafana có thể có cơ chế cache/deduplication trong một số datasource/workflow, nhưng không nên giả định mọi query giống nhau được chạy một lần. Kiểm tra Query Inspector và backend load.

### 10.2. Đặt refresh interval theo nhịp dữ liệu

Nếu Prometheus scrape mỗi 30 giây, dashboard refresh mỗi giây thường không làm dữ liệu mới xuất hiện nhanh hơn mà chỉ tạo thêm requests. Chọn refresh dựa trên:

- Scrape interval và recording rule interval.
- Log/trace ingestion latency.
- Mức độ realtime cần thiết của người trực.
- Tải backend và số người dùng đồng thời.

Một dashboard triage có thể refresh 30 giây; dashboard báo cáo xu hướng có thể refresh vài phút hoặc tắt auto-refresh. Đây là ví dụ, phải đo theo môi trường.

### 10.3. Panel interval và Max data points

Đặt Min interval/Max data points phù hợp với:

- Chiều rộng panel.
- Time range mặc định.
- Mức spike cần quan sát.
- Scrape interval và datasource resolution.

Nếu step lớn hơn nhiều so với scrape interval, dữ liệu được downsample ở mức truy vấn; spike ngắn có thể không xuất hiện. Nếu step quá nhỏ trên range dài, số điểm và thời gian query tăng. Kiểm tra cả zoomed-out và zoomed-in views.

### 10.4. Query type đúng với visualization

| Visualization | Query thường phù hợp | Mục tiêu |
| --- | --- | --- |
| Stat hiện tại | Instant | Một giá trị tại evaluation time |
| Time series | Range | Chuỗi điểm theo thời gian |
| Table top services | Instant hoặc range đã tổng hợp phù hợp | Danh sách nhóm hiện tại/biến thiên |
| Logs | Loki range query | Các log lines trong cửa sổ |
| Traces search | Tempo query/TraceQL trong khoảng | Tìm traces phù hợp |

Không dùng query type chỉ vì nó mặc định trong editor. Kiểm tra số lượng dữ liệu trả về và semantics.

### 10.5. Transformations chỉ để trình bày phần còn lại

Nếu cần join RPS và p95 theo service, tốt hơn là query hai tập đã tổng hợp theo cùng service key. Đừng tải toàn bộ instance series rồi dùng transformation để bỏ pod sau đó nếu query có thể aggregate ngay tại datasource.

Transformation vẫn hữu ích để:

- Đổi tên fields và sắp xếp cột.
- Reduce một chuỗi về một giá trị.
- Join hai kết quả nhỏ theo key.
- Ẩn fields kỹ thuật không cần cho người xem.

Nhưng hãy giữ đúng data frame, join key, unit và null semantics. Transformation có thể tạo ra kết quả sai hoặc tốn bộ nhớ nếu input quá lớn.

### 10.6. Query caching khi phù hợp

Một số Grafana deployments/datasource plugins hỗ trợ query caching hoặc có caching layer ở reverse proxy/backend. Cache có ích khi nhiều người chạy cùng query/time range và dữ liệu không thay đổi liên tục.

Lưu ý:

- Không phải datasource hoặc edition nào cũng hỗ trợ cùng cách caching.
- Query realtime với dữ liệu mới mỗi vài giây có thể ít cache hits.
- Time range/variables khác nhau có thể tạo cache keys khác nhau.
- TTL dài có thể làm dashboard hiển thị dữ liệu cũ.
- Cache không sửa được query scope quá rộng hoặc cardinality cao.

Kiểm tra cấu hình và metrics cache thực tế trước khi kỳ vọng caching cải thiện load.

### 10.7. Recording rules không thay thế mọi query

Recording rules hữu ích cho phép tính thường xuyên, lặp lại và được nhiều dashboards/alerts dùng chung. Nhưng không nên tạo recording rule cho mọi filter ad hoc hoặc mọi combination của labels, vì chính recording rules có thể làm tăng series cardinality và storage.

Chọn dimensions ở recording rule theo contract ổn định, ví dụ environment/service/route template nếu route có số lượng kiểm soát được. Để các filter ít phổ biến hoặc điều tra sâu chạy ở dashboard/Explore khi cần.

### 10.8. Panel repeat, collapsed rows và lazy workflows

Rows có thể được tổ chức để người trực mở phần detail khi cần. Tuy nhiên, collapsed UI không luôn bảo đảm backend không chạy query; hành vi query phụ thuộc Grafana version, panel visibility và refresh settings. Kiểm tra thực tế trước khi dựa vào collapsed rows như một tối ưu.

### 10.9. Giới hạn concurrent query có thể bảo vệ backend nhưng làm tăng thời gian chờ

Grafana/datasource/backend có thể áp dụng giới hạn concurrency, query timeout hoặc queue. Giới hạn quá thấp có thể làm panel chờ; giới hạn quá cao có thể gây quá tải backend. Đây là cấu hình vận hành cần owner/administrator đánh giá, không phải giải pháp thay cho query tốt.

### 10.10. Tách dashboard realtime và phân tích dài hạn

Dashboard realtime nên:

- Time range ngắn.
- Ít panels/queries.
- Grouping service/route vừa đủ.
- Refresh phù hợp ingestion.
- Link sang detail khi cần.

Dashboard capacity/SLO dài hạn nên:

- Range nhiều ngày/tuần.
- Query tổng hợp/recording rules.
- Refresh chậm.
- Ít raw logs/traces.

Tách hai mục tiêu giúp người trực không phải trả chi phí truy vấn dài hạn mỗi lần mở trang realtime.

## 11. Đo query bằng Grafana Query Inspector và Explore

### 11.1. Query Inspector cho biết điều gì?

Mở panel menu → Inspect/Query inspector (tên menu tùy Grafana version) để xem thông tin request và response mà panel đã gửi/nhận. Các dữ liệu có thể quan sát:

- Query sau khi Grafana nội suy variables/macros.
- Datasource/query type và request parameters.
- From/To, interval/step, max data points.
- Response frames, series/rows và thời gian thực thi được datasource báo cáo.
- Query errors, timeout hoặc response lớn.
- Request/response details và query statistics nếu datasource hỗ trợ.

Không phải mọi plugin đều trả cùng loại statistics. Query Inspector là điểm bắt đầu để biết **Grafana thực sự đã gửi gì**, không phải công cụ thay thế profiling/monitoring backend.

### 11.2. Kiểm tra query sau khi variables được nội suy

Ví dụ dashboard source có:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="$environment",
    service=~"${service:regex}"
  }[$__rate_interval])
)
```

Khi chọn production/checkout, query thực tế phải tương ứng với những giá trị đó và macro rate interval được thay thành range hợp lệ. Nếu variable All mở rộng thành regex rộng, query thực tế có thể lớn hơn dự kiến.

Đọc query sau interpolation để phát hiện:

- Giá trị variable rỗng.
- Matcher equality dùng sai cho multi-value.
- Regex All khớp mọi services.
- Datasource UID hoặc query type không đúng.
- Time range/step quá rộng hoặc quá nhỏ.

### 11.3. So sánh với Explore

Khi query panel chậm:

1. Copy query thực từ Inspector.
2. Mở Explore với đúng datasource.
3. Đặt cùng time range và query mode.
4. Chạy query và ghi duration/result size nếu có.
5. Thay đổi **một yếu tố** (time range, selector hoặc grouping).
6. So kết quả và xác minh semantics không đổi ngoài ý muốn.

Nếu query nhanh trong Explore nhưng dashboard vẫn chậm, kiểm tra panel transformations, số panels đồng thời, repeat rows, dashboard refresh và render browser.

### 11.4. Phân biệt backend query với frontend rendering

Một dashboard có thể chậm dù từng query backend nhanh vì:

- Nhiều query được gửi đồng thời.
- Response lớn qua mạng.
- Grafana xử lý transformations.
- Browser render hàng nghìn points/rows/series.
- Plugin visualization hoặc tooltip/legend xử lý nhiều dữ liệu.

Nếu query duration thấp nhưng panel render chậm, giảm số groups/points và kiểm tra transformations/rendering. Nếu query duration cao, tối ưu selector/time/aggregation ở datasource trước.

### 11.5. Xem thống kê riêng theo datasource

**Prometheus:** kiểm tra query duration, samples/chunks nếu có, cardinality/TSDB status và tải server. Các metrics/query logs quản trị có thể cần quyền admin.

**Loki:** kiểm tra bytes/lines processed, streams/chunks, query range và query stats nếu phiên bản trả về. Nếu selector chọn quá nhiều streams, tối ưu stream labels trước.

**Tempo:** xem số traces/spans tìm được, search duration và điều kiện TraceQL; xác minh time range, index/search configuration và ingestion/retention.

Không so sánh trực tiếp các số liệu backend khác định nghĩa. Ví dụ “lines processed” của Loki không tương đương “samples scanned” của Prometheus.

### 11.6. Aggregation output ít không có nghĩa input ít

Query:

```promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
```

có thể trả chỉ vài service series, nhưng Prometheus vẫn cần xét các source series khớp selector để tính tổng. Nếu selector khớp hàng triệu series, việc group về một service không tự làm chi phí đọc ban đầu biến mất.

Vì vậy, kết hợp:

1. Selector có tính chọn lọc.
2. Chỉ giữ dimensions cần thiết.
3. Recording rules nếu phép tính lặp lại.
4. Thay đổi instrumentation khi cardinality nguồn quá cao.

### 11.7. Không lấy một lần chạy làm kết luận

Query cache, backend load, network và ingestion có thể thay đổi giữa các lần chạy. Đo nhiều lần với cùng conditions; ghi median và p95 nếu có đủ mẫu. So sánh trước/sau với cùng time range, variables, datasource và trạng thái cache gần tương đương.

## 12. Quy trình benchmark và tối ưu có kiểm soát

### 12.1. Ghi baseline

Chọn một dashboard và một khoảng thời gian đại diện. Ghi:

| Chỉ số | Baseline |
| --- | --- |
| Dashboard load time | … |
| Panel/query chậm nhất | … |
| Median query duration | … |
| p95 query duration (nếu đo được) | … |
| Tổng số queries mỗi refresh | … |
| Số series/rows/points trả về | … |
| Time range và step | … |
| Datasource/backend | … |
| Query errors/timeouts | … |
| Backend CPU/memory hoặc query load | … |

Nếu không có backend metrics, ghi NOT_AVAILABLE thay vì tự suy ra.

### 12.2. Thay một nhóm yếu tố mỗi vòng

Một trình tự thử:

1. Thu hẹp time range từ 30 ngày về 1 giờ nếu mục tiêu là triage.
2. Điều chỉnh step/max data points phù hợp.
3. Thêm environment/service selectors.
4. Giảm group-by từ service/route/pod/status xuống service hoặc route cần thiết.
5. Chuyển Top N sang một truy vấn rõ ranking.
6. Đưa parsing/filter trong Loki theo đúng thứ tự.
7. Giới hạn TraceQL theo service/status/duration/time.
8. Giảm refresh, panel count và duplicate queries.

Sau mỗi bước, đo lại và so kết quả dữ liệu.

### 12.3. Kiểm tra độ chính xác trước khi chấp nhận nhanh hơn

Ví dụ, query trước group theo service/route/status. Query mới chỉ group theo service. Kết quả tổng service có thể đúng, nhưng người trực không còn thấy route cụ thể đang lỗi. Đây không phải tối ưu thành công nếu panel cần quyết định theo route.

Đối chiếu:

- Tổng request rate trước/sau.
- Error counts/ratio cùng event population.
- Histogram quantile giữ đúng bucket.
- Time range và unit.
- No data/zero behavior.
- Các routes/services có impact lớn có còn hiện?

### 12.4. So sánh công bằng

Khi benchmark:

- Giữ cùng datasource, time range và variable selection.
- Giữ cùng query mode/step/max data points.
- Đo nhiều lần và ghi cache state nếu biết.
- Tránh so một lần cache nóng với một lần cache lạnh.
- Ghi tải backend và thời điểm đo.
- Dùng cùng phiên bản dashboard/plugin khi có thể.

Không tuyên bố cải thiện 10 lần dựa trên một lần chạy duy nhất.

### 12.5. Đặt mục tiêu hiệu năng

Mỗi dashboard có thể đặt mục tiêu nội bộ:

- Load time mục tiêu.
- p95 query duration.
- Số panels/queries tối đa ở overview.
- Giới hạn series/rows trả về.
- Refresh interval tối thiểu.
- Ngưỡng backend resource hoặc timeout.

Các con số phải dựa trên hạ tầng và mức độ quan trọng. Không có một ngưỡng milliseconds/series phổ quát phù hợp mọi Grafana deployment.

### 12.6. Giám sát sau triển khai

Sau khi tối ưu:

1. Theo dõi dashboard load và query errors.
2. Quan sát Prometheus/Loki/Tempo resource usage.
3. Kiểm tra số người dùng đồng thời và refresh traffic.
4. Thu thập phản hồi người trực: panel có thiếu chi tiết cần thiết không?
5. Rà lại khi instrumentation thêm labels hoặc services mới.

Tối ưu query không phải một lần rồi kết thúc; schema metrics và quy mô hệ thống thay đổi theo thời gian.

## 13. Lỗi thường gặp khi thu hẹp thời gian, nhãn và nhóm

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Dashboard chậm dù mỗi panel chỉ hiện một series | Aggregation output nhỏ nhưng selector vẫn quét nhiều source series | Thu hẹp labels/time range, xem query stats và cardinality |
| Không thấy spike ngắn sau khi tăng step | Resolution quá thô | Giảm step/Max data points phù hợp và kiểm tra time window |
| `rate()` trả No data | Range vector quá ngắn hoặc thiếu samples | Kiểm tra scrape interval và `$__rate_interval` |
| Query All service chậm | Include All mở rộng selector | Default service cụ thể, giới hạn time/grouping hoặc tách dashboard |
| Regex `.*` không giảm query cost | Matcher khớp gần như mọi giá trị | Dùng equality/regex có chọn lọc |
| Top N route thay đổi liên tục | Ranking được đánh giá tại mỗi step | Ghi rõ top-by/time window, cân nhắc Instant cho snapshot |
| Error ratio theo service bị lệch | Tử/mẫu số có grouping hoặc event population khác | Dùng cùng grouping key và cùng population |
| p95 giảm bất thường sau aggregation | Đã bỏ label `le` hoặc aggregate histogram sai | Giữ `le` tới `histogram_quantile()` |
| Query tổng counter trước rate cho kết quả lạ | Mất khả năng nhận diện counter reset từng series | Áp dụng `rate()` trước rồi mới sum |
| Bảng vẫn nặng sau khi ẩn nhiều cột | Backend đã trả quá nhiều rows | Lọc/group tại PromQL/LogQL trước |
| Loki query đọc nhiều chunks | Stream selector quá rộng | Chọn indexed labels ổn định, giới hạn time |
| Loki parser chậm | Parse nhiều dòng trước khi lọc chuỗi | Dùng line filter trước parser khi đúng semantics |
| Loki có hàng triệu streams | High-cardinality stream labels | Chuyển identifiers sang structured metadata/log fields theo schema |
| TraceQL trả quá nhiều traces | Time range rộng hoặc thiếu service filter | Giới hạn time/resource attributes/status/duration |
| Không tìm thấy trace nhưng có logs | Sampling, ingestion delay, retention hoặc sai Trace ID | Kiểm tra Tempo datasource/tenant và sampling |
| Dashboard repeat tạo quá nhiều panels | Variable chứa nhiều services/pods/routes | Giới hạn selection, dùng Table/Top N/drilldown |
| Refresh quá thường xuyên nhưng dữ liệu không mới | Refresh nhanh hơn scrape/ingestion | Điều chỉnh theo nhịp dữ liệu |
| Query Inspector nhanh nhưng dashboard vẫn chậm | Nhiều panels, transformations hoặc browser rendering | Kiểm tra panel concurrency, response size và rendering |
| Recording rules làm storage tăng | Tạo quá nhiều tổ hợp labels | Giảm dimensions, chỉ record phép tính dùng chung |
| Time range ngắn nhưng query vẫn chậm | Cardinality/regex/expensive expression cao | Kiểm tra selector, parser, grouping và query stats |
| Dashboard nhanh nhưng số liệu thiếu | Tối ưu làm mất route/status/region cần thiết | Khôi phục dimension theo câu hỏi và xác minh semantics |
| No data bị hiểu thành zero | Null/empty bị thay bằng 0 | Giữ trạng thái No data và kiểm tra telemetry |

### 13.1. Thứ tự chẩn đoán

1. Xác định query/panel chậm nhất.
2. Kiểm tra time range, step và query mode.
3. Xem query sau interpolation.
4. Đếm series/groups và kiểm tra labels cardinality.
5. Kiểm tra grouping và thứ tự phép tính.
6. Với Loki, xem stream selector/line filters/parser.
7. Với Tempo, xem service scope/time range/index/search.
8. Đánh giá panel count, repeat, refresh và transformations.
9. So backend duration với frontend/render time.
10. Thay một yếu tố và benchmark lại.

## 14. Bài thực hành: tối ưu dashboard checkout tại nguồn

### 14.1. Mục tiêu và điều kiện

Tối ưu một dashboard lab theo service checkout, từ Prometheus metrics tới Loki logs và Tempo traces nếu các datasource này có sẵn. Mục tiêu:

- Dashboard overview dùng time range ngắn, refresh hợp lý.
- PromQL chỉ chọn đúng environment/service và group theo chiều cần thiết.
- Không đưa request/trace/user IDs thành metric labels hoặc Loki stream labels.
- Top N routes giới hạn output và có ranking metric rõ.
- LogQL dùng stream selector và line filter trước parsing khi phù hợp.
- TraceQL có service/time/status/duration filters phù hợp.
- Variables không vô tình mở rộng query qua All hoặc multi-value.
- Query Inspector có bằng chứng trước/sau.
- Số liệu và semantics không bị sai khi tối ưu.

Điều kiện:

- Grafana lab có quyền chỉnh sửa dashboard.
- Có Prometheus datasource với metric request counter/histogram mẫu, hoặc test data được cấp.
- Loki/Tempo là tùy chọn; nếu không có, đánh dấu NOT_VERIFIED.
- Có thể mở Query Inspector và Explore; quyền backend statistics có thể cần administrator.
- Không chạy benchmark tải lớn trên production hoặc thay đổi instrumentation thật nếu chưa được phê duyệt.

### 14.2. Tình huống baseline giả định

Giả sử dashboard có:

| Thuộc tính | Trước tối ưu |
| --- | --- |
| Panels | 24 |
| Queries mỗi refresh | 38 |
| Default time range | Last 30 days |
| Refresh | 10 seconds |
| PromQL output | service + route + pod + status |
| Loki selector | `{}` |
| Tempo search | không có service filter |
| Service variable | Include All mặc định |
| Repeat panels | lặp theo toàn bộ pods |

Các số liệu chỉ là kịch bản lab, không đại diện Grafana deployment thực tế.

### Phần A — Đo baseline

1. Ghi Grafana version, dashboard UID, folder và datasource UIDs.
2. Chọn time range baseline và ghi rõ timezone.
3. Ghi dashboard refresh interval.
4. Đếm panels và queries trong dashboard.
5. Chọn 3 panels chậm nhất; ghi query duration/result size từ Inspector nếu có.
6. Ghi PromQL query thực sau khi variables/macros được nội suy.
7. Ghi số series/rows/points trả về nếu Inspector hỗ trợ.
8. Ghi Loki/Tempo query scope và thời gian trả về nếu có.

### Phần B — Thu hẹp time và resolution

9. Xác định panel nào phục vụ triage realtime và panel nào phục vụ trend dài hạn.
10. Đặt default time range 1 giờ cho dashboard triage trong lab.
11. Giữ một panel riêng hoặc dashboard riêng cho SLO/capacity window dài hơn nếu cần.
12. Chọn query step/Max data points theo độ rộng panel và spike cần thấy.
13. Kiểm tra Min interval không nhỏ hơn mức phù hợp với scrape interval.
14. Thay range vector counter bằng `$__rate_interval` khi phù hợp với datasource.
15. Xác nhận query type Instant cho Stat snapshot và Range cho Time series.
16. Ghi lại from/to, step và kết quả mới trong phiếu benchmark.

### Phần C — Thu hẹp PromQL và số nhóm

17. Kiểm tra metric name và label schema thực tế trong Explore.
18. Thêm selectors environment/service có tính chọn lọc.
19. Loại khỏi dashboard query các labels không cần cho câu hỏi.
20. Chuyển aggregation sang `sum by(service)` cho panel overview nếu phù hợp.
21. Giữ `rate()` trước khi sum counter series.
22. Với histogram, giữ label `le` đến khi gọi `histogram_quantile()`.
23. Tạo Top 10 routes theo metric ranking đã chọn; ghi rõ count/rate/ratio.
24. So sánh số groups và kiểm tra route quan trọng vẫn xuất hiện.

### Phần D — Giảm cardinality và tối ưu Loki/Tempo

25. Liệt kê labels có giá trị động như request_id, trace_id, user_id, raw path.
26. Ghi rõ labels nào là metric labels, Loki stream labels hoặc trace attributes.
27. Đề xuất route template thay raw path cho metrics.
28. Với Loki, thay `{}` bằng stream selector service/environment phù hợp.
29. Thêm line filter chuỗi trước parser khi đúng semantics.
30. Chỉ parse JSON nếu cần field như level/status.
31. Kiểm tra TraceQL có service resource attribute và incident time range.
32. Nếu có TraceQL search, thêm status/duration threshold phù hợp; xác nhận không nhầm No traces với No traffic.

### Phần E — Tối ưu variables, panels và refresh

33. Giới hạn service variable options theo environment/cluster.
34. Kiểm tra multi-value dùng matcher/formatter đúng.
35. Xem Include All có tạo regex rộng; đặt default selection phù hợp.
36. Giảm repeat panels theo pod/route; chuyển sang Table/Top N khi phù hợp.
37. Giảm refresh interval theo scrape/ingestion và mục tiêu người trực.
38. Kiểm tra transformations; chuyển filter/aggregation về datasource nếu có thể.

### Phần F — Đo lại và bàn giao

39. Mở Query Inspector, ghi query thực và thời gian sau tối ưu.
40. Chạy lại cùng time range, variables và datasource để so sánh.
41. So sánh query duration, series/rows/points, backend load nếu có.
42. Đối chiếu RPS/error ratio/p95 và kiểm tra không mất chiều cần thiết.
43. Kiểm tra No data/zero, link Explore, logs/traces và All/multi-value.
44. Hoàn thành phiếu kết quả, nêu rõ PASS/FAIL/NOT_VERIFIED và đề xuất thay đổi tiếp theo.

### 14.3. Phiếu kết quả

| Hạng mục | Trước | Sau | Kết quả |
| --- | --- | --- | --- |
| Dashboard load time | … | … | PASS / FAIL |
| Panels / queries | … | … | PASS / FAIL |
| Time range / step | … | … | PASS / FAIL |
| Query chậm nhất | … | … | … |
| PromQL selectors/grouping | … | … | PASS / FAIL |
| PromQL output series | … | … | PASS / FAIL |
| Histogram/SLI correctness | … | … | PASS / FAIL |
| Loki streams/lines processed | … | … | PASS / FAIL / NOT_VERIFIED |
| Tempo search scope | … | … | PASS / FAIL / NOT_VERIFIED |
| Variable All/multi-value | … | … | PASS / FAIL |
| Refresh interval | … | … | PASS / FAIL |
| Backend CPU/memory/query load | … | … | PASS / FAIL / NOT_AVAILABLE |
| Query errors/timeouts | … | … | PASS / FAIL |
| No data vs zero behavior | … | … | PASS / FAIL |
| Dashboard data correctness | … | … | PASS / FAIL |
| Kết luận | … | … | PASS / FAIL / NOT_VERIFIED |

**Tiêu chí đạt:** dashboard giảm phạm vi truy vấn và số nhóm ở nguồn theo câu hỏi vận hành, có bằng chứng Inspector trước/sau, vẫn giữ đúng event population, histogram semantics, route cần điều tra và trạng thái No data/zero. Nếu không có quyền hoặc datasource để đo backend, ghi NOT_VERIFIED thay vì khẳng định đã giảm tải Prometheus/Loki/Tempo.

## 15. Câu hỏi tự kiểm tra

**1. Vì sao thu hẹp time range thường giúp query nhanh hơn?**  
Vì backend cần đánh giá dữ liệu trong một cửa sổ ngắn hơn, thường giảm số samples/chunks/spans phải xét.

**2. Query step nhỏ có lợi và hại gì?**  
Nó giữ độ phân giải cao và có thể thấy spike ngắn, nhưng tăng số evaluation points, response size và chi phí query.

**3. `$__interval` khác `$__rate_interval` thế nào?**  
`$__interval` thường là step/resolution theo panel/time range; `$__rate_interval` dành cho range vector rate trên counter, có tính đến scrape interval.

**4. Vì sao nên dùng equality matcher khi biết chính xác service?**  
Nó khoanh vùng một giá trị cụ thể; regex rộng như `.*` không giảm số series được chọn.

**5. Vì sao metric name selector quan trọng?**  
Nó giới hạn query vào metric family cần thiết thay vì chọn nhiều metric families qua một selector tổng quát.

**6. Vì sao `sum by(service)` không tự làm cardinality trong Prometheus storage giảm?**  
Nó giảm số series **đầu ra của query**, nhưng source series vẫn tồn tại trong TSDB; muốn giảm storage cardinality phải sửa instrumentation/labels hoặc pipeline.

**7. Vì sao với counter cần `rate()` trước rồi mới sum?**  
Để Prometheus nhận diện reset của từng counter series trước khi aggregate.

**8. Vì sao phải giữ `le` khi tính histogram quantile?**  
`le` biểu diễn bucket boundary; bỏ nó trước `histogram_quantile()` sẽ mất cấu trúc histogram cần cho phép tính.

**9. Top N có làm backend không cần xét dữ liệu đầu vào không?**  
Không. Nó giới hạn kết quả được trả ở mỗi evaluation step nhưng backend vẫn phải xét dữ liệu phù hợp để xác định top.

**10. Vì sao `sum by(service)` thường phù hợp dashboard overview hơn group theo pod?**  
Overview cần trạng thái service; grouping theo pod tạo nhiều series hơn và nên dành cho trang drilldown.

**11. Vì sao không nên đưa `request_id` hoặc `trace_id` vào Prometheus labels?**  
Chúng có cardinality gần như theo từng request, có thể tạo số time series rất lớn.

**12. Loki stream labels nên có đặc tính nào?**  
Ổn định, có số lượng giá trị được kiểm soát và hữu ích để chọn streams; tránh IDs động/high-cardinality.

**13. Vì sao line filter có thể nên chạy trước JSON parser trong LogQL?**  
Nó có thể loại bỏ nhiều log lines trước khi parser xử lý; tuy nhiên phải giữ đúng semantics của filter.

**14. Vì sao TraceQL nên có service/time filters?**  
Để giới hạn phạm vi search traces theo service và incident window, giảm kết quả không liên quan.

**15. Không tìm thấy trace có nghĩa service không có request không?**  
Không. Có thể sampling, ingestion delay, retention, tenant hoặc attribute/query sai.

**16. Vì sao Include All có thể làm dashboard chậm?**  
Nó có thể mở rộng selector ra toàn bộ services/streams, làm tăng dữ liệu và số groups cần xử lý.

**17. Repeat panels theo 100 pods có rủi ro gì?**  
Nó có thể nhân số panels và queries, tăng tải backend và browser; nên dùng Table/Top N/drilldown.

**18. Grafana transformations có thay thế được PromQL/LogQL filtering không?**  
Không. Transformations chạy sau khi datasource trả dữ liệu; lọc và aggregation tại datasource thường giảm chi phí sớm hơn.

**19. Khi nào recording rules hữu ích?**  
Khi một phép tính nặng/lặp lại được nhiều dashboards/alerts dùng chung và dimensions ổn định; chúng cũng tiêu thụ compute/storage và phải được kiểm soát.

**20. Cần kiểm tra gì trước khi kết luận dashboard đã được tối ưu?**  
So sánh cùng time range/variables/datasource, query duration và số kết quả; xác nhận metric/SLI semantics, không mất dữ liệu cần thiết, và xem backend load nếu có.

## 16. Tài liệu tham khảo và giới hạn phiên bản

Các nguồn chính thức để tra cứu chi tiết:

1. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, label matchers, instant/range queries.
2. [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `histogram_quantile`, `count_over_time` và các hàm PromQL.
3. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): tính trước các biểu thức query dùng thường xuyên.
4. [Prometheus — TSDB status API](https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-stats): xem thống kê TSDB khi được phép.
5. [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): query type, interval và các thiết lập Prometheus datasource.
6. [Grafana — Query inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): kiểm tra query request/response và panel data.
7. [Grafana — Variables](https://grafana.com/docs/grafana/latest/dashboards/variables/): query variables, multi-value, All và chained variables.
8. [Grafana Loki — Log queries](https://grafana.com/docs/loki/latest/query/): stream selectors, line filters, parsers và LogQL.
9. [Grafana Loki — Cardinality](https://grafana.com/docs/loki/latest/get-started/labels/cardinality/): thiết kế labels và tránh high cardinality.
10. [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): resource/span selectors, duration và trace search.
11. [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/): transformations và cách xử lý data frames.
12. [Grafana — Query caching](https://grafana.com/docs/grafana/latest/administration/data-source-management/#query-and-resource-caching): caching và các giới hạn phụ thuộc datasource/deployment.

**Giới hạn phiên bản:** tên menu Query Inspector, Query options, variable query types, datasource query statistics, Loki structured metadata, Tempo search/index và query caching có thể khác theo Grafana/datasource version, edition và backend configuration. Đọc tài liệu tương ứng phiên bản đang chạy; không giả định mọi plugin cung cấp cùng metrics hoặc cùng hành vi cache. Các metric names, labels, UIDs, ngưỡng và số liệu trong bài là ví dụ; phải kiểm tra instrumentation/schema và SLO của môi trường thực tế trước khi triển khai.

## Ghi nhớ

**Tối ưu hiệu năng dashboard bắt đầu ở nguồn truy vấn.** Chọn đúng time range và step; dùng label selectors có tính chọn lọc; tổng hợp về đúng số nhóm; giữ semantics của counter và histogram; tránh cardinality cao từ request/user/trace IDs. Với Loki, giới hạn stream labels và lọc sớm trước parsing khi phù hợp; với Tempo, thu hẹp time/service/status/duration. Grafana variables, All và repeat panels có thể mở rộng phạm vi hoặc nhân số query. Transformations làm dữ liệu dễ trình bày nhưng không thay thế lọc ở datasource. Dùng Query Inspector/Explore để đo query thực, benchmark cùng điều kiện và kiểm tra lại SLI/No data trước khi chấp nhận nhanh hơn. **Một dashboard chỉ thực sự được tối ưu khi truy vấn ít dữ liệu hơn mà vẫn trả lời đúng câu hỏi vận hành.**

