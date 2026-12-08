# Giảm số điểm, số hàng và kích thước phản hồi

## 1. Mục tiêu: dashboard nhanh nhưng không đánh mất tín hiệu

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc các nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống. Trong chương **Hiệu năng dashboard**, bài này tập trung vào việc **giảm số điểm dữ liệu, số hàng trong kết quả và kích thước phản hồi** mà vẫn giữ đủ bằng chứng để người trực ca đưa ra quyết định đúng.

Ví dụ: dashboard production có 30 panels, mỗi panel truy vấn vài trăm series trong 24 giờ, mỗi series có vài nghìn điểm. Một panel Table lại trả hàng chục nghìn dòng request/log, trong khi người xem chỉ muốn top lỗi hoặc một trang kết quả. Các vấn đề có thể đồng thời xuất hiện:
- Prometheus/Loki/SQL/Tempo mất thời gian xử lý query.
- Grafana backend phải truyền các kết quả lớn về trình duyệt.
- Trình duyệt tiêu tốn bộ nhớ để tạo data frames, chạy transformations và render.
- Các legend, tooltip hoặc bảng trở nên khó đọc.
- Auto-refresh liên tục tạo thêm tải dù chưa có dữ liệu mới.

Mục tiêu tối ưu **không đơn thuần là ép mọi panel trả ít dữ liệu nhất**. Nếu làm mờ spike 30 giây, loại một incident hiếm khỏi Top N, hoặc dùng `LIMIT` sai thứ tự thì dashboard có thể nhanh hơn nhưng đánh lừa người xem.

Sau bài học, bạn có thể:
1. Phân biệt **series**, **point/sample**, **row**, **field/column**, **response bytes**, **query cost** và **render cost**.
2. Thiết lập ngân sách số điểm/hàng/kích thước phản hồi theo mục đích của panel.
3. Dùng Grafana **Max data points, Min interval, step, $__interval và $__rate_interval** đúng bản chất.
4. Dùng aggregation, downsampling/rollup, recording rules và lọc scope ở datasource.
5. Viết SQL có `WHERE`, group theo thời gian, `ORDER BY` và `LIMIT` đúng ngữ nghĩa.
6. Giảm số log lines trong Loki và giới hạn truy vấn trace từ Tempo mà không nhầm lẫn dữ liệu bị lấy mẫu.
7. Phân biệt giảm kích thước kết quả với giảm khối lượng backend phải scan.
8. Đo trước/sau bằng Grafana Inspect, Query Inspector, stats và kiểm tra sự cố.
9. Thiết kế dashboard tổng quan nhẹ, có đường drilldown sang dữ liệu thô khi cần.

> **Lưu ý về phiên bản và datasource:** Tên tùy chọn trong Grafana có thể thay đổi; macro SQL tùy plugin/dialect. Metric names và labels bên dưới là ví dụ. Kiểm tra query thực tế trong **Explore** và **Inspect / Query Inspector** trên Grafana đang vận hành, không sao chép giả định schema.

## 2. Phân biệt ba lượng cần giảm

Một truy vấn có thể “lớn” theo nhiều cách khác nhau:

| Đại lượng | Đo cái gì? | Ví dụ | Vì sao cần quan tâm? |
| --- | --- | --- | --- |
| **Số series** | Số dòng thời gian/phân loại riêng biệt | 120 services | Quá nhiều series gây rối và tăng xử lý |
| **Số points mỗi series** | Số timestamps có giá trị | 2.880 points/series | Vẽ đường tốn CPU/bộ nhớ, payload dài |
| **Tổng points** | Tổng samples trong kết quả | 120 × 2.880 = 345.600 | Tác động tới truyền/parse/render |
| **Số rows** | Số hàng của bảng hoặc log result | 20.000 log entries | Table lớn khó xem, dễ tăng response bytes |
| **Số fields/columns** | Chiều rộng schema của kết quả | 45 columns | Mỗi row mang nhiều dữ liệu dư thừa |
| **Response size** | Dung lượng serialized trả về | MB JSON/Arrow/gzip tùy giao thức | Network latency, memory, parsing |
| **Query scan cost** | Dữ liệu backend phải đọc/xử lý | 10 triệu log entries scanned | Có thể cao dù result nhỏ |
| **Rendering cost** | Công việc Grafana/browser làm sau query | 400 series + transformations | Ảnh hưởng tốc độ tương tác |

**Số hàng và số points không phải hai cách nói cùng một đại lượng.** Với time series, một data frame có thể mang field thời gian và nhiều value fields. Với Table, 1 row có thể chứa 20 columns và một cột JSON lớn. Với Logs, một log entry có thể chứa vài kilobytes text, nên chỉ 1.000 rows vẫn đủ nặng.

### 2.1. Một số thay đổi chỉ cải thiện một lớp

- `sum by(service)` có thể giảm **số series trả về**, không tự giảm cardinality tại nguồn.
- Tăng query step có thể giảm **số points trả về**, không bảo đảm backend ít đọc raw samples tương ứng.
- `LIMIT 100` có thể giảm **số rows output**, nhưng một SQL query có `ORDER BY`/aggregation vẫn có thể phải scan/sort rất nhiều rows.
- Ẩn một column trong Grafana transformation có thể giảm **thông tin hiển thị**, nhưng không chắc giảm bytes đã được chuyển từ datasource.
- Chọn time range ngắn hơn có thể giảm cả backend scan và payload, nhưng có thể loại mất incident cần xem.

Vì vậy luôn nêu: **tối ưu lớp nào, bằng phép đo nào và trade-off ngữ nghĩa ra sao**.

## 3. Tính ngân sách points trước khi mở dashboard

Giả sử một dashboard truy vấn 120 services, 3 chỉ số mỗi service, trong 24 giờ với step 15 giây.

```text
Số bước xấp xỉ = 24 × 3.600 / 15 = 5.760
Tổng points ≈ 120 services × 3 metrics × 5.760
             = 2.073.600 points
```

Nếu thay step đầu ra bằng 3 phút (180 giây) cho biểu đồ tổng quan 24 giờ:

```text
Số bước xấp xỉ = 24 × 3.600 / 180 = 480
Tổng points ≈ 120 × 3 × 480 = 172.800 points
Mức giảm theo ước tính ≈ 12 lần
```

Đây chỉ là **ước tính dựa trên số bước**. API range query có thể gồm cả điểm đầu/cuối (N+1), series bị thiếu samples và backend/Grafana có cách tổ chức data frames riêng. Không dùng phép nhân trên để suy chính xác dung lượng byte hoặc CPU.

### 3.1. Ước lượng step từ time range và độ rộng panel

Công thức bắt đầu:

```text
step_ước_lượng ≈ độ_dài_khoảng_thời_gian / số_điểm_mục_tiêu

24 giờ / 1.000 ≈ 86,4 giây mỗi bước
24 giờ / 480   = 180 giây mỗi bước
6 giờ  / 720   = 30 giây mỗi bước
```

Một biểu đồ rộng khoảng 900 pixel thường không cần hàng chục nghìn points trên **mỗi** series chỉ để xem xu hướng tổng quan. Tuy nhiên, không có công thức “1 pixel = 1 điểm” bắt buộc: spikes, threshold crossing, annotations, dashboard zoom và loại visualization ảnh hưởng đến mức chi tiết cần thiết.

**Không dùng một ngân sách cho mọi panel.** Panel p95 có spike ngắn có thể cần nhiều points hơn panel heap usage rất chậm thay đổi.

## 4. Bắt đầu từ câu hỏi vận hành và cấp độ dữ liệu

| Câu hỏi | Output nên ưu tiên | Quy tắc giảm dữ liệu |
| --- | --- | --- |
| Toàn hệ thống có tăng lỗi không? | Một số time series theo service | Lọc environment, aggregate labels |
| Service nào có RPS cao nhất lúc này? | Table/Bar Top N | Instant/range aggregation rồi xếp hạng có giải thích |
| p95 tăng tại thời điểm nào? | Time series | Giữ độ phân giải đủ phát hiện spikes |
| Một request lỗi có chi tiết gì? | Logs/trace drilldown | Truy vấn có time/service/trace ID cụ thể |
| 20 sự kiện gần nhất là gì? | Table/Logs | Sort theo timestamp rồi limit |
| 7 ngày có xu hướng gì? | Time series rollup | Dùng step lớn/recording rule nếu phù hợp |
| SQL có bao nhiêu lỗi theo giờ? | Time-bucketed table/time series | Aggregate ngay trong SQL |
| Có bao nhiêu tracing spans theo operation? | Trace metrics nếu pipeline hỗ trợ | Không nhầm số sampled traces với toàn traffic |

Cách tổ chức tốt: **overview ít điểm và ít nhóm → breakdown có filter → Explore truy vấn raw**. Không phải dashboard nào cũng cần đưa 50.000 log lines vào Table để “đủ thông tin”.

## 5. Pipeline chi phí: tối ưu càng sớm càng hiệu quả

```mermaid
flowchart LR
    A["Raw telemetry: metrics / logs / traces / rows"] --> B["Backend scan + query"]
    B --> C["Filter + aggregation + bucketing"]
    C --> D["Result: series / rows / fields"]
    D --> E["Grafana datasource/backend"]
    E --> F["Serialization + network"]
    F --> G["Transformations + browser rendering"]
    G --> H["Dashboard panel / tooltip / table"]
```

Các điểm giảm dữ liệu:
1. **Scope/time filter** càng gần storage càng tốt, đồng thời giữ đúng tập dữ liệu cần trả lời.
2. **Aggregation/bucketing** tại datasource giảm dữ liệu đi qua mạng.
3. **Top N/Limit** sau khi đã định nghĩa đúng thứ hạng và tổng cần bảo toàn.
4. **Projection**: lấy ít columns/log fields cần dùng thay vì `SELECT *`.
5. **Grafana query options** giảm data points/step hoặc điều khiển result limits theo plugin.
6. **Frontend transformations/render options** phục vụ trình bày, nhưng không tự giải quyết tải scan gốc.

Ví dụ Table `SELECT * FROM logs` rồi dùng Grafana Transformations để Hide 40 columns thường tốn payload hơn query SQL chỉ trả 5 columns ngay từ backend.

## 6. Phân biệt Grafana Max data points, Min interval và query step

Trong nhiều Grafana time series panels, Query options có:
- **Max data points**: giới hạn số điểm mục tiêu mỗi time series theo cách Grafana/datasource plugin xây request hoặc downsampling; giá trị mặc định thường liên quan chiều rộng panel.
- **Min interval**: ngưỡng sàn cho khoảng tính toán/step, thường đặt không nhỏ hơn độ phân giải ghi dữ liệu hữu ích hoặc scrape interval khi phù hợp.
- **Interval / Step**: khoảng giữa các evaluation timestamps trong range query.
- **Relative time / Time shift**: override khoảng thời gian panel; chỉ dùng khi câu hỏi đòi hỏi.
- **Query caching** (nếu datasource/edition hỗ trợ): tối ưu truy vấn lặp lại, không thay đổi ngữ nghĩa point count.

Không coi Max data points là công tắc “Prometheus sẽ chỉ đọc tối đa đúng N raw samples”. Một request range có thể đánh giá ở N timestamps nhưng vẫn phải đọc nhiều raw samples để tính `rate`/aggregation, còn datasource plugin có thể có hành vi riêng.

### 6.1. Ví dụ

Dashboard chọn Last 24 hours, panel rộng 1.000 px, Max data points 1.000. Grafana có thể yêu cầu step khoảng 86 giây hoặc giá trị làm tròn theo min interval. Nếu Min interval đặt 5m, step có thể lớn hơn ~86 giây. Nếu metric scrape mỗi 30s, chọn step 1s không tạo thêm **thông tin đo thực tế** giữa các lần scrape, dù expression có thể được đánh giá nhiều lần trên cùng raw samples.

Không dùng Min interval lớn một cách tùy tiện: một spike 30 giây có thể không được thể hiện đầy đủ ở panel 5m, đặc biệt nếu dùng reducer `avg`.

## 7. Biến $__interval và $__rate_interval: khác chức năng

Trong Grafana Prometheus datasource:
- `$__interval` là khoảng động dựa trên time range, độ rộng panel, số points mục tiêu và các thiết lập interval; hay dùng cho bucketing/aggregation.
- `$__rate_interval` là một khoảng thích hợp hơn cho **rate/increase trên counters**, tính đến scrape interval và khoảng panel để có đủ samples/khả năng xử lý biến động.
- `$__range` và các biến thời gian khác thể hiện time range được chọn, khi datasource/query context hỗ trợ.

Ví dụ tổng request rate theo service:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[$__rate_interval])
)
```

Ví dụ số request ước tính trong một bucket hiển thị:

```promql
sum by (service) (
  increase(http_requests_total{
    environment="prod"
  }[$__interval])
)
```

**Cảnh báo:** `increase(...[$__interval])` có thể không ổn định/empty nếu `$__interval` quá nhỏ so với scrape interval; dùng khoảng đếm có đủ samples hoặc window được thiết kế riêng. Với hiển thị tốc độ, `rate(...[$__rate_interval])` thường là lựa chọn mặc định an toàn hơn. `$__rate_interval` không phải bảo đảm cho mọi tình huống mất samples/stale data.

### 7.1. Rate window và step khác nhau

- **Range window 5m:** mỗi giá trị tính từ samples trong 5 phút nhìn lại.
- **Query step 1m:** đánh giá biểu thức một lần mỗi phút.
- Có thể dùng window 5m và step 1m; điều đó bình thường.

Nếu tăng step từ 15s lên 2m nhưng giữ range window 5m, số points trả về giảm; độ mượt/lượng thông tin cũng thay đổi. Nếu tăng cả window lên 30m, spikes ngắn có thể bị làm phẳng. **Đừng đánh đồng bước đánh giá với thời gian cửa sổ thống kê.**

## 8. Query PromQL cho ít output nhưng vẫn đúng ngữ nghĩa

Giả sử metric HTTP có labels `service`, `instance`, `region`, `route`, `status` và `environment`. Query thô:

```promql
rate(http_requests_total{environment="prod"}[5m])
```

Có thể trả nhiều series. Nếu overview chỉ cần RPS theo service:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

Nếu chỉ cần service Checkout:

```promql
sum(
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[$__rate_interval])
)
```

Phân biệt:
- **Lọc service/region/environment** thường giúp giảm phạm vi series datasource xét.
- **`sum by(service)`** giảm số series output; backend vẫn có thể phải đọc nhiều raw series để tổng hợp.
- **Tăng step / Max data points** giảm số evaluation timestamps, không nhất thiết giảm toàn bộ scan.
- **Recording rule** có thể chuyển việc aggregate nặng sang bước ghi trước, khi phù hợp.

### 8.1. Vì sao rate trước sum?

Counter reset theo instance khi restart. Với HTTP counter:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Đúng hơn việc cố `rate` trên một tổng counter giữa nhiều instances, vì mỗi series cần xử lý resets riêng. Không tối ưu output bằng cách làm sai thứ tự phép đo.

### 8.2. Histogram có thể có nhiều buckets nhưng panel p95 chỉ cần ít series

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[$__rate_interval])
  )
)
```

Đối với **classic histogram**, giữ `le` trong `sum by`, nhưng output cuối chỉ cần một p95 series/service. Không vẽ từng bucket như một đường nếu câu hỏi chỉ là p95.

Không tính p95 toàn service bằng cách trung bình p95 các instances; đó là tối ưu sai ngữ nghĩa. Nếu dùng native histogram hoặc schema khác, query phù hợp sẽ khác.

## 9. Downsampling: chọn phép gộp phù hợp từng loại tín hiệu

“Giảm từ 1.000 points thành 100 points” chỉ mô tả số lượng, chưa mô tả **thông tin được giữ**.

| Loại tín hiệu | Reducer có thể cân nhắc | Rủi ro |
| --- | --- | --- |
| Gauge thay đổi chậm (heap used) | Mean/last theo window | Mean có thể che peak |
| Gauge critical peak (queue depth) | Max theo window | Không biết thời lượng peak |
| Gauge dip critical (available capacity) | Min theo window | Không phản ánh trạng thái trung bình |
| Counter (requests total) | Rate/increase rồi aggregate đúng scope | Lấy mean raw counter gây hiểu lầm |
| Error ratio | Sum(errors)/sum(requests) cùng window | Average các ratios không có trọng số |
| Latency histogram | Rate buckets, aggregate, quantile | Mean p95 không đúng |
| Sparse alerts/events | Count/sum by window + annotation raw | Bucket lớn có thể làm mất thời điểm |
| Binary health 0/1 | Min/max/count_over_time theo mục tiêu | Average che mất outage ngắn |

Ví dụ muốn bảo toàn đỉnh queue depth trong 5 phút:

```promql
max_over_time(
  queue_depth{service="checkout"}[5m]
)
```

Đây là **sliding-window maximum**, không phải một point đại diện cho mỗi khối 5 phút không giao nhau. Tăng query step vẫn cần để giảm số points được trả. Với gauge bình thường:

```promql
avg_over_time(
  jvm_memory_used_bytes{area="heap"}[5m]
)
```

`avg_over_time` lấy trung bình samples hiện có trong window, không phải trung bình theo thời gian tuyệt đối trong mọi tình huống scrape không đều. Khi phải bảo toàn cả trung bình và đỉnh, dùng **hai series/panels có nhãn rõ** thay vì một phép gộp mơ hồ.

## 10. Không để step lớn che spike và sự kiện hiếm

Giả sử 5xx spike chỉ kéo dài 45 giây giữa một khoảng 1 giờ. Nếu lấy giá trị trung bình theo mỗi bucket 10 phút, spike có thể bị pha loãng đáng kể.

Chiến lược:
1. **Overview 24h** dùng step lớn để thấy xu hướng chung.
2. **Panel lỗi/outlier** giữ Max/increase/alert annotations để bảo toàn sự kiện ngắn.
3. **Drilldown 15m hoặc 1h** dùng step nhỏ hơn và query cụ thể.
4. **Alerting/SLO** được tính độc lập theo rule/window phù hợp, không phụ thuộc chart point budget.
5. Khi zoom, kiểm tra raw dữ liệu hoặc Explore query tương đương.

Ví dụ tạo hai góc nhìn:
- “Average queue depth (5m)” để xem nền tải.
- “Peak queue depth (5m)” để nhận ra saturation.

Nếu cần biết chính xác **thời điểm bắt đầu/kết thúc** outage ngắn, một chart downsample có thể chưa đủ; cần logs, annotations, traces hoặc raw/high-resolution time series.

## 11. Recording rules và downsampling ở backend

Với những truy vấn PromQL được dùng lại ở nhiều dashboards và tốn nhiều CPU do phải aggregate rất nhiều raw series, có thể dùng **Prometheus recording rules** để tạo một series tổng hợp trước.

Ví dụ rule minh họa (thay metric/labels bằng dữ liệu thật):

```yaml
groups:
  - name: service-rates
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total[5m])
          )
```

Grafana có thể query:

```promql
service:http_requests:rate5m{environment="prod"}
```

Lợi ích:
- Query panel có thể đọc ít series kết quả đã tổng hợp.
- Tính toán nặng được chuyển sang bước evaluation của rule.
- Các dashboards dùng thống nhất một định nghĩa metric.

Trade-off:
- Rule tạo thêm series, cần storage và evaluation capacity.
- Độ trễ cập nhật phụ thuộc rule interval và scrape freshness.
- Aggregation mất các labels đã loại; muốn drilldown phải giữ raw metric riêng.
- Recording rule 1m **không phải thay thế** cho raw 15s metrics nếu cần sự kiện chi tiết 15s.
- Với remote stores có downsampling tiers, phải kiểm tra resolution và rollup semantics của backend (Prometheus OSS tự thân không tự tạo mọi tầng downsampling giống hệ thống long-term metrics).

Không tạo hàng loạt recording rules cho mọi combinations chỉ để né giới hạn Max data points.

## 12. SQL Time series: group theo thời gian tại database, không trả mọi sự kiện

Giả sử PostgreSQL datasource có bảng `http_request_events` với các cột:
- `event_time` (timestamp).
- `service` (text).
- `status` (integer).
- `duration_ms` (numeric).

Một query raw cho toàn 24 giờ:

```sql
SELECT event_time, service, status, duration_ms
FROM http_request_events
WHERE $__timeFilter(event_time)
ORDER BY event_time;
```

Có thể trả hàng triệu rows, khó làm một Time series panel. Nếu câu hỏi là **request count theo 5 phút và service**, aggregate ngay trong SQL:

```sql
SELECT
  $__timeGroupAlias(event_time, '5m'),
  service,
  COUNT(*) AS requests
FROM http_request_events
WHERE $__timeFilter(event_time)
GROUP BY 1, service
ORDER BY 1, service;
```

Đây là ví dụ macro cho **Grafana PostgreSQL datasource**, cần kiểm tra query generated/Query Inspector và Time series formatting. `COUNT(*)` ở đây đếm các hàng sự kiện request được lưu, **không** tự bằng Prometheus request count nếu ingestion có sampling/duplicates.

### 12.1. Chọn bucket và time range có chủ đích

Với 24h ở 5m/bucket:

```text
24 h × 60 / 5 = 288 buckets/service
20 services × 288 ≈ 5.760 grouped rows
```

Nếu dùng 1h/bucket thì chỉ 24 buckets/service, nhưng có thể che spike dưới 1h. Nếu dùng `$__interval` thay `'5m'`, hãy kiểm tra cách datasource macro xử lý dynamic interval; cần bảo đảm SQL plugin thực sự hỗ trợ variable và kích thước bucket phù hợp.

### 12.2. Đếm 5xx đúng

```sql
SELECT
  $__timeGroupAlias(event_time, '5m'),
  service,
  COUNT(*) FILTER (WHERE status BETWEEN 500 AND 599) AS errors_5xx,
  COUNT(*) AS requests
FROM http_request_events
WHERE $__timeFilter(event_time)
GROUP BY 1, service
ORDER BY 1, service;
```

Đây là PostgreSQL-specific `FILTER` syntax. Với SQL Server/MySQL hoặc plugin khác cần đổi syntax và time-bucketing. Nếu muốn error ratio, dùng `errors_5xx / requests` từ cùng bucket/scope với numeric casting khi cần; không lấy average các ratios có volumes khác nhau.

## 13. SQL Table: lọc, chọn cột, sắp xếp rồi mới LIMIT

Nếu người dùng muốn **100 request lỗi gần nhất**, không cần `SELECT *` mọi sự kiện.

```sql
SELECT
  event_time,
  service,
  status,
  duration_ms
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND status BETWEEN 500 AND 599
ORDER BY event_time DESC
LIMIT 100;
```

Truy vấn này:
1. Lọc time range và lỗi.
2. Chọn đúng bốn columns.
3. Xếp mới nhất trước.
4. Lấy 100 hàng theo thứ tự đã xác định.

**`LIMIT 100` không tự có nghĩa “100 hàng mới nhất”** nếu thiếu `ORDER BY`. Cũng không bảo đảm chỉ scan 100 hàng: database vẫn có thể phải lọc/sort một lượng lớn rows, tùy index và execution plan.

Nếu `event_time` trùng nhau và cần phân trang ổn định, thêm khóa duy nhất như `event_id` trong `ORDER BY event_time DESC, event_id DESC`. Offset pagination dễ chậm khi offset lớn và dễ trôi dữ liệu khi có inserts; với bảng lớn có thể dùng keyset/cursor pagination theo thứ tự ổn định.

### 13.1. Các cột lớn làm tăng payload

Tránh truy vấn thêm các cột như:
- JSON payload nhiều KB.
- Stack trace nguyên văn.
- Raw HTTP body.
- User metadata nhạy cảm.
- Dữ liệu không được hiển thị.

Nếu cần chi tiết của một request, cho người xem **click vào liên kết chi tiết có quyền** từ Table, thay vì gửi toàn bộ raw body cho tất cả rows trên overview.

## 14. SQL Top N: giới hạn đúng sau aggregation

Câu hỏi “20 services có số lỗi nhiều nhất trong time range” khác “20 rows event lỗi mới nhất”.

Đúng theo mục tiêu xếp hạng services:

```sql
SELECT
  service,
  COUNT(*) AS errors_5xx
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND status BETWEEN 500 AND 599
GROUP BY service
ORDER BY errors_5xx DESC, service ASC
LIMIT 20;
```

Đối với Table, query trả 20 hàng sau tổng hợp và sort. Nhưng:
- Database có thể vẫn phải đọc nhiều events để tính số lỗi.
- Top N làm **mất các services ngoài Top 20** khỏi kết quả.
- Nếu số lỗi rất thấp, denominator của các service khác có thể quan trọng.
- Không dùng Top N lỗi để tính **tổng lỗi toàn hệ thống**; cần query tổng riêng.

### 14.1. Tránh LIMIT trước khi GROUP BY

Ví dụ anti-pattern:

```sql
SELECT service, COUNT(*) AS errors_5xx
FROM (
  SELECT service
  FROM http_request_events
  WHERE $__timeFilter(event_time)
    AND status BETWEEN 500 AND 599
  LIMIT 100
) AS partial_events
GROUP BY service;
```

Đây là Top services **chỉ trên 100 events tùy ý**, không phải trên toàn time range. Nếu người học chỉ muốn **sample 100 events** thì nên đặt tên và giải thích rõ “sample”, còn nếu cần xếp hạng production thì đây là phép tính sai.

## 15. SQL performance: response nhỏ không bảo đảm scan nhỏ

Giả sử query:

```sql
SELECT service, COUNT(*) AS total
FROM http_request_events
WHERE $__timeFilter(event_time)
GROUP BY service
ORDER BY total DESC
LIMIT 5;
```

Kết quả chỉ 5 rows, nhưng database vẫn có thể scan/aggregate triệu events trước khi sort. Cải thiện backend thường cần:
- Predicate thời gian có khả năng dùng index/partition pruning.
- Index phù hợp với filters/order, theo workload thực tế.
- Partitioning/chunking theo time.
- Materialized view/continuous aggregate nếu workload lặp lại.
- Pre-aggregation phục vụ dashboard định kỳ.
- Tránh function lên cột indexed trong `WHERE` nếu làm mất khả năng dùng index.
- Chọn time range và filter cụ thể.
- Dùng `EXPLAIN (ANALYZE, BUFFERS)` chỉ ở môi trường và phạm vi được phép, hiểu overhead và dữ liệu nhạy cảm trong plan.

**Đừng chạy EXPLAIN ANALYZE trên query production cực nặng** nếu không có quyền và kế hoạch. Trong PostgreSQL, `EXPLAIN ANALYZE` thực sự thực thi query; cần test có kiểm soát.

## 16. Loki Logs: ít dòng kết quả khác với ít log bytes phải đọc

Với Loki, một truy vấn log có thể trả hàng nghìn entries cho một khoảng ngắn, trong khi người xem chỉ cần:
- Các errors gần nhất của một service.
- Số error log lines mỗi phút.
- Một trace ID hoặc request ID để điều tra.
- Các dòng quanh timestamp xảy ra sự cố.

Ví dụ lấy các log lines có chữ “timeout” của Checkout:

```logql
{environment="prod", service_name="checkout"} |= "timeout"
```

Nếu câu hỏi là **tốc độ các dòng timeout**, đổi sang metric query:

```logql
sum by (service_name) (
  rate(
    {environment="prod", service_name="checkout"} |= "timeout" [5m]
  )
)
```

Query thứ hai trả một time series tổng hợp, không cần gửi mọi log line về Grafana. Nhưng nó biểu diễn **log lines/second**, không tự bằng số requests lỗi: một request có thể sinh nhiều log entries.

### 16.1. Giới hạn số entries trong Logs result

Trong Loki datasource / Explore / Logs visualization, có thể có **Line limit/Limit** cho số log lines trả về. Kiểm tra Query options của plugin/version đang dùng. Ví dụ:
- Điều tra nhanh: 100–500 log entries mới nhất quanh incident.
- Tiếp tục tìm: thu hẹp service, severity, time range hoặc trace ID.
- Nếu cần export toàn bộ logs, dùng workflow có phân trang/batch và policy riêng, không dùng một dashboard panel làm công cụ xuất dữ liệu hàng triệu dòng.

Các số trên là **ngưỡng khởi đầu minh họa**, không phải giới hạn mặc định Grafana/Loki. Direction forward/backward, timestamp trùng nhau và retention có thể ảnh hưởng những entries được trả.

### 16.2. Chọn stream trước, lọc line sau

```logql
{environment="prod", service_name="checkout", level="error"} |= "timeout"
```

Nếu `level` thực sự là **stream label**, thêm vào selector có thể giúp thu hẹp streams. Nếu level chỉ nằm trong JSON log body, selector `level="error"` không thể tự lọc đúng theo stream labels; có thể parse:

```logql
{environment="prod", service_name="checkout"}
  | json
  | level="error"
  |= "timeout"
```

Cần kiểm tra cách parser trích field `level` và pipeline filter trên phiên bản Loki. Không thêm `trace_id` hay request ID vào **stream labels** chỉ để làm query nhanh: những labels này có cardinality cao. Khi tìm trace ID, nên giữ nó trong structured metadata/log body hoặc field thích hợp và dùng filter phù hợp.

### 16.3. Giảm bytes trong từng log entry

Đối với JSON logs chứa payload lớn, có thể dùng `line_format` để trình bày những field cần xem:

```logql
{environment="prod", service_name="checkout"}
  | json
  | level="error"
  | line_format "{{.ts}} {{.service}} {{.message}}"
```

Kiểm tra keys thực tế, ví dụ ts, service, message. Đây là biến đổi hiển thị/query pipeline, **không phải bảo đảm Loki đọc ít raw bytes từ storage**. Dùng nó để trả output dễ đọc hơn khi thích hợp; nếu cần giảm dữ liệu gốc, phải xem log ingestion, retention, structured metadata và pipeline quản trị riêng.

## 17. Loki metric query: giảm rows nhưng không đánh đồng đếm logs với đếm events

Ví dụ cần số log lines có `level="error"` trong cửa sổ mỗi 5 phút:

```logql
sum by (service_name) (
  count_over_time(
    {environment="prod"} | json | level="error" [5m]
  )
)
```

Query trả kết quả metric theo service, không phải danh sách raw entries. Để hiển thị theo thời gian, điều chỉnh step phù hợp Grafana và window [5m] theo nhu cầu.

**Chú ý:**
- `count_over_time` đếm log entries khớp filter, có thể có duplicates hoặc nhiều entries/request.
- Với ingestion delay hoặc log sampling, kết quả không tự đúng bằng tổng request count.
- Nếu query pipeline `| json` tốn CPU và selector quá rộng, response ít series vẫn có thể tốn scan lớn.
- Nếu cần error rate HTTP, ưu tiên counter HTTP từ Prometheus đã được instrument và kiểm chứng.
- Nếu cần biết chi tiết một lỗi hiếm, giữ data link sang Logs/Explore trong khoảng thời gian phù hợp.

### 17.1. Top N của logs

```logql
topk(
  5,
  sum by (service_name) (
    rate({environment="prod"} |= "timeout" [5m])
  )
)
```

Khi dùng range query, thành viên Top 5 có thể đổi theo từng timestamp; legend cả range có thể hiện **hơn năm** services. Đừng dùng Top N để thay thế tổng số lỗi nếu cần đo toàn hệ thống. Giữ query total riêng nếu cần.

## 18. Tempo/TraceQL: limit kết quả và phạm vi tìm kiếm

Một TraceQL search có thể tìm nhiều traces, mỗi trace chứa nhiều spans. Trong dashboard hiệu năng, không nên thực hiện full-trace lookup cho hàng nghìn trace IDs chỉ để vẽ traffic overview.

Ví dụ TraceQL tìm traces/span có service Checkout:

```traceql
{ resource.service.name = "checkout" }
```

Nếu cần giới hạn theo duration:

```traceql
{ resource.service.name = "checkout" && duration > 200ms }
```

Hai ví dụ minh họa điều kiện TraceQL cho backend Tempo/TraceQL hỗ trợ; cần kiểm tra version và actual instrumentation. Phạm vi **time range**, **service**, **operation** và **result limit** (nếu query UI/backend hỗ trợ) giúp tránh tải quá mức.

### 18.1. Giảm số traces trả về không đồng nghĩa giảm số spans backend scan

- Đặt search result limit có thể giảm số trace sets hiển thị.
- Tempo vẫn có thể phải scan metadata/block/index để tìm candidate traces, tùy backend và query.
- Một trace lớn có thể chứa rất nhiều spans và response bytes.
- Trace ID lookup trả một trace thường phù hợp khi đã có ID từ log.
- Sampling/retention có thể khiến một trace không tìm thấy; **No data không phải bằng chứng không xảy ra lỗi**.
- Query duration/attributes quá rộng có thể bị timeout dù result limit nhỏ.

Muốn xu hướng lỗi/latency theo service trên dashboard, dùng **metrics instrumented hoặc metrics-generator** đã được cấu hình và hiểu sampling. Tránh query tất cả raw traces để suy RPS khi hệ thống chỉ thu một phần request.

### 18.2. Drilldown hợp lý

```mermaid
flowchart TD
  A["Prometheus: p95 hoặc error ratio"] --> B["Chọn service + time range"]
  B --> C["Loki Logs: 100 dòng lỗi gần thời điểm"]
  C --> D["Lấy trace ID từ log"]
  D --> E["Tempo: một trace ID"]
  E --> F["Spans và dependency path"]
```

Thiết kế này giảm việc truyền lượng logs/traces lớn ngay khi dashboard mới mở, đồng thời vẫn cho phép truy cập evidence sâu khi cần.

## 19. Một Table rộng 100 cột có thể nặng hơn 1.000 hàng hẹp

Giả sử một bảng có:
- 10.000 rows.
- 40 columns.
- Một cột `payload_json` trung bình 2 KB/row.

Chỉ riêng cột payload đã khoảng **20 MB dữ liệu thô** (10.000 × 2 KB), chưa tính các cột khác, timestamps, JSON field names, serialization hay memory overhead. Nén ở network có thể giảm số bytes truyền nhưng **không loại bỏ việc parse/giữ dữ liệu sau giải nén**.

Nếu dashboard chỉ cần:
- event_time
- service
- status
- duration_ms

hãy **project bốn columns tại datasource**, lọc scope và limit/paginate theo câu hỏi. Không gửi payload 20 MB lên Grafana rồi ẩn bằng Organize fields.

### 19.1. Response size gồm nhiều lớp

| Lớp | Điều có thể đo | Lưu ý |
| --- | --- | --- |
| Datasource query | Backend scanned bytes/rows/timing | Không phải số response bytes |
| Datasource → Grafana | Kích thước payload/giao thức nội bộ | Có thể khác wire browser |
| Grafana → browser | Transferred bytes, JSON/binary framing/compression | Cần kiểm tra Network/Query Inspector |
| Browser memory | Data frames, objects, parsed strings | Có thể lớn hơn số compressed bytes |
| Render | Chart/table/transform CPU | Không tỉ lệ tuyến tính chỉ theo bytes |

Một response HTTP nén 2 MB không bảo đảm trình duyệt chỉ tốn 2 MB RAM. Ngược lại, query trả 50 KB vẫn có thể scan terabytes nếu backend phải xử lý dữ liệu rộng trước khi aggregate.

## 20. Transformations: chỉ giảm trình bày hay giảm kết quả thực?

Grafana có transformations như:
- `Organize fields` để đổi tên/ẩn/reorder columns.
- `Filter fields by name` để chọn fields.
- `Reduce` để tạo một giá trị/stat từ series.
- `Group by`, `Join by field`, `Labels to fields` để biến đổi data shape.
- `Limit` transformation trong những phiên bản/panels hỗ trợ.

Ví dụ:
1. SQL trả 50.000 rows × 20 columns.
2. Grafana `Limit` giữ 100 rows.
3. Panel Table thấy nhẹ hơn nhưng datasource **có thể đã gửi đủ 50.000 rows** vào Grafana trước khi transform.

Để giảm response/network thực, cần query SQL có `WHERE`, columns và `LIMIT` đúng; hoặc datasource/plugin có **server-side limits**. Transformation vẫn hữu ích cho UI, nhưng không được dùng làm bằng chứng rằng upstream response đã giảm.

### 20.1. Join có thể làm kết quả phình to

Nếu Query A có 100 rows/service và Query B có 10 rows/service, join theo `service` không duy nhất có thể tạo nhiều hơn 1.000 rows. Tình huống này xảy ra cả khi mỗi query riêng đều nhỏ.

Trước khi join:
- Kiểm tra **key cardinality**: one-to-one, one-to-many hay many-to-many?
- Aggregate về grain cần thiết trước khi join.
- Kiểm tra duplicate keys và timestamp alignment.
- Không join time series bằng cách chỉ dựa vào label `service` nếu chưa xử lý time.
- Inspect Data trước/sau transform và so totals.

Không tăng hàng triệu rows trong transformation rồi dùng Limit 100 để che lỗi join.

## 21. Tables: pagination, sorting và virtualization

Một Table panel thường hiển thị hiệu quả hơn khi người dùng nhìn thấy một trang kết quả hoặc một số rows đã sắp xếp. Nhưng cần phân biệt:
- **Frontend pagination**: chia những rows đã nhận thành trang; chưa chắc giảm query response.
- **Server-side pagination**: truy vấn từng trang/limit ở backend, có thể giảm bytes mỗi request.
- **Sorting ở Grafana UI**: có thể sort dữ liệu đã tải; không chắc giảm backend scan.
- **Sorting trong SQL**: `ORDER BY` xác định top/latest rows trước `LIMIT`.
- **Virtualized rows**: UI chỉ render phần nhìn thấy; không có nghĩa server chưa gửi các rows còn lại.

Với event table lớn, cách tiếp cận thường tốt:
1. Đặt time range.
2. Lọc service/status.
3. Query columns cần thiết.
4. Sort theo timestamp và unique ID.
5. Server-side limit/pagination nếu plugin và giao diện hỗ trợ.
6. Drilldown vào row chi tiết.

### 21.1. Khi nên dùng Table thay vì Time series

Nếu cần danh sách “Top 50 services có error count cao nhất”, Table hoặc Bar chart dễ dùng hơn một biểu đồ 50 đường. Nếu cần quan sát tiến triển 15 phút của một service, Time series hợp lý hơn. **Giảm output bằng cách đổi visualization** đôi khi giúp người xem đáng kể, nhưng vẫn cần tối ưu query để giảm payload.

## 22. Điều chỉnh auto-refresh và parallel panels để tránh response storm

Một dashboard 30 panels có auto-refresh 5 giây có thể chạy khoảng:

```text
30 panels × 12 refresh/minute = 360 panel refreshes/minute
```

Đây là phép nhân **xấp xỉ**, chưa tính panel caching, request merging, paused panels, query batching, throttling, user interactions và các sources khác. Dù vậy, nó cho thấy load có thể lớn hơn một query đơn lẻ nhiều lần.

Khi tối ưu:
- Chọn refresh phù hợp tốc độ scrape/ingestion.
- Không refresh mỗi 5 giây khi metrics scrape mỗi 60 giây và dashboard dùng 24h overview.
- Đừng hiển thị quá nhiều panels cùng một lúc nếu có thể nhóm Rows hoặc tạo drilldown.
- Nếu backend/Grafana có cache hỗ trợ, dùng hợp lý với freshness SLA.
- Hạn chế query trùng lặp và dashboard variables có queries rất rộng.
- Test với nhiều người dùng đồng thời, không chỉ một người trên laptop.

**Refresh nhanh không làm dữ liệu xuất hiện sớm hơn scrape/ingestion.** Nó có thể chỉ làm tăng tổng bytes/queries truyền trong giờ.

## 23. Datasource query caching, precomputation và result freshness

Tùy Grafana edition, datasource, caching layers và backend:
- **Query caching** có thể giảm công việc cho truy vấn lặp lại; cần cân nhắc TTL so với độ mới dữ liệu.
- **Recording rules** chuyển aggregation lặp lại từ dashboard sang evaluation theo lịch.
- **Materialized views/continuous aggregates** có thể giúp SQL time-series queries.
- **Precomputed summaries** có thể giảm payload cho overview.
- **Long-term metrics downsampling** có thể dùng ở backend hỗ trợ nhiều resolutions.

Nhưng:
1. Cache có thể trả dữ liệu cũ trong TTL.
2. Recording rule có evaluation lag hoặc gaps.
3. Materialized view có refresh lag.
4. Downsampling có thể mất spikes.
5. Một tổng đã tính trước không thay thế được dữ liệu raw để giải thích nguyên nhân.
6. Không dùng caching làm cách che metric label mismatch hoặc query sai.

Khi đưa cache/precompute vào vận hành, ghi rõ **freshness expectation** trong panel description hoặc dashboard metadata nếu cần. Đặt câu hỏi: “Người trực ca có thể chấp nhận dữ liệu chậm bao nhiêu giây/phút cho quyết định này?”

## 24. Xác minh bằng Grafana Inspect và Query Inspector

Trong Grafana panel, các thao tác thường dùng (tên UI phụ thuộc version):
1. Mở panel menu → `Inspect`.
2. Xem `Data` để biết frames, fields, rows và series thực nhận.
3. Xem `Query` hoặc `Query Inspector` để thấy request/response, query đã interpolate và errors.
4. Xem `Stats` nếu datasource/plugin cung cấp query duration, processing time hoặc các thống kê khác.
5. So output table/time series sau query trước khi kết luận visualization chậm.
6. Nếu cần, dùng browser Developer Tools Network/Performance theo quyền và chính sách tổ chức để đo transfer size/render, không lộ tokens/credentials trong chia sẻ screenshot/log.

Các số liệu cần ghi:

| Chỉ số | Trước tối ưu | Sau tối ưu | Diễn giải |
| --- | ---: | ---: | --- |
| Time range | 24h | 24h | Giữ cùng scope khi so |
| Series returned | 200 | 20 | Đã aggregate labels |
| Points/series xấp xỉ | 2.880 | 480 | Đã tăng step |
| Total points xấp xỉ | 576.000 | 9.600 | Giảm khoảng 60× |
| Response bytes | Đo thực tế | Đo thực tế | Không suy tuyến tính từ points |
| Query duration | Đo thực tế | Đo thực tế | Cần chạy lặp và xem variability |
| Render latency | Đo thực tế | Đo thực tế | Dùng cùng browser/thiết bị |
| Missing incident signals | Kiểm tra | Kiểm tra | Không được tăng do tối ưu |

**Các giá trị 200, 20, 2.880 và 480 chỉ là số minh họa**; không phải kết quả đo trong một hệ thống cụ thể. Số response bytes và duration bắt buộc lấy từ đo thật.

### 24.1. Đừng so hai query khác scope rồi tuyên bố nhanh hơn

Nếu query trước đọc toàn production, query sau chỉ đọc checkout, tốc độ cải thiện có thể do filter chứ không phải do interval/Max data points. Khi benchmark một thay đổi:
- Giữ time range, service, environment, datasource và điều kiện mạng nhất quán.
- Thay **một biến** mỗi lần nếu muốn biết hiệu quả của chính biến đó.
- Chạy nhiều lần để xem cache/cold vs warm effects.
- Ghi timestamp và query expression cuối.
- So đúng data semantics/total và spikes.

## 25. Phát hiện lỗi “response quá lớn” không chỉ bằng No data

Các dấu hiệu hiệu năng:
- Panel load chậm hoặc spinner kéo dài.
- Query trả error timeout, resource exhausted, result limit, max series/points exceeded.
- Trình duyệt giật khi hover tooltip/scroll Table.
- Một Table chỉ có 100 rows hiển thị nhưng Network response rất lớn.
- Query Inspector báo nhiều frames/fields/samples bất ngờ.
- Query chạy được khi 15m nhưng thất bại khi Last 7d.
- Auto-refresh khiến nhiều panels đồng loạt thất bại.
- Cùng datasource dùng trong Explore trả nhanh, nhưng panel transformations chậm.

Quy trình điều tra:
1. Xác minh datasource/target vẫn hoạt động.
2. Tách query latency khỏi render latency.
3. Xác định số series, points, rows, columns, bytes.
4. Kiểm tra query scope/time range/step và variables.
5. Loại bỏ `SELECT *`, group theo field dynamic hoặc JSON payload dư.
6. Chuyển tính toán vào datasource nếu phù hợp.
7. Thử Max data points/Min interval/limit có mục tiêu.
8. Kiểm tra biến động ngữ nghĩa và sự kiện hiếm không bị mất.
9. Test load đồng thời và auto-refresh.
10. Ghi trước/sau; đừng chỉ tăng timeout hay resource limits.

## 26. Case study: dashboard Checkout “nặng” trong giờ trực

### 26.1. Bối cảnh

Một dashboard Grafana giả định có:
- **12 panels** Time series Prometheus.
- Mỗi panel trả **150 series × 2.880 points** cho time range đang xét.
- **2 Tables** SQL trả 25.000 rows × 18 columns.
- **1 Logs panel** Loki trả hàng nghìn lines dài, mỗi line kèm payload JSON.
- Auto-refresh **10 giây**.
- Một panel Tempo thực hiện trace search với time range rộng.

Đây là **tình huống mô phỏng**. Mục tiêu: người trực thấy lỗi 5xx, p95 và dependency saturation trong 15 phút, có thể drilldown sang dữ liệu chi tiết khi cần.

### 26.2. Chẩn đoán bước đầu

| Thành phần | Phát hiện | Nguyên nhân khả dĩ |
| --- | --- | --- |
| Time series | Nhiều services/instances/routes trong overview | Grouping dư và step nhỏ |
| SQL Table | 25.000 rows không phân trang từ nguồn | Không filter/order/limit hợp lý |
| Loki Logs | Nhiều messages và payload không cần xem | Selector rộng, line limit quá cao |
| Tempo | Search traces cả ngày | Không filter service/duration/time |
| Refresh | 10s cho nguồn scrape 30s | Nhiều queries lặp trước sample mới |
| Browser | Data frames/transformations nặng | Join/hidden columns xảy ra sau khi tải |

### 26.3. Kế hoạch tối ưu có ngữ nghĩa

**Panel A — RPS theo service:**

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

Giảm instance/route/status ở output, nhưng giữ một series/service để thấy phân bố.

**Panel B — p95 latency theo service:**

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[$__rate_interval])
  )
)
```

Giữ `le` trong aggregation; panel cuối không vẽ từng bucket.

**SQL Table — 100 lỗi gần nhất:**

```sql
SELECT event_time, service, status, duration_ms
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND status BETWEEN 500 AND 599
ORDER BY event_time DESC
LIMIT 100;
```

**Loki Logs:**

```logql
{environment="prod", service_name="checkout"} |= "error"
```

Đặt line limit theo ngữ cảnh điều tra, ví dụ 200 trong sandbox, sau đó lọc route/trace ID khi cần.

**Tempo:** chỉ tìm trace từ service Checkout trong thời gian incident; mở trace ID cụ thể từ log thay vì quét mọi traces trong dashboard overview.

**Refresh:** đổi từ 10s sang 30s/1m nếu freshness SLA và scrape/ingest cadence cho phép. Không mặc định mọi panel có thể chịu cùng lịch làm mới.

### 26.4. Kết quả mong đợi và điều phải kiểm tra

Mục tiêu có thể là:
- Hàng trăm series → vài chục series ở overview.
- Vài nghìn points/series → vài trăm, tùy độ rộng panel/time range.
- 25.000 SQL rows → 100 rows cho mục tiêu “100 lỗi gần nhất”.
- Loki log payload thu hẹp và query có selector cụ thể.
- Ít queries/byte truyền hơn khi refresh.
- Các links sang dữ liệu raw vẫn còn.

Nhưng các con số **không chứng minh tốc độ đã cải thiện**; cần đo thật trong Inspect/Query Inspector và browser. Đồng thời xác minh:
- Vẫn nhìn thấy 5xx spikes và p95 bất thường.
- Không biến No data thành zero.
- Không làm mất dữ liệu critical do `topk`/`LIMIT` sai.
- Tổng traffic/error ratio vẫn đúng.
- User Viewer có thể drilldown nếu được cấp quyền.

## 27. Bài thực hành: tối ưu một dashboard có kiểm chứng

Làm trên **Grafana sandbox hoặc dashboard bản sao** có quyền chỉnh. Không thay đổi trực tiếp dashboard on-call production nếu chưa có quy trình phê duyệt.

### Bước 1 — Ghi baseline

Chọn:
- Một Time series Prometheus có nhiều points.
- Một SQL Table trả nhiều rows (nếu có datasource phù hợp).
- Một Loki Logs/Tempo panel nếu môi trường hỗ trợ.

Ghi time range, interval/step, Max data points, Min interval, số series/rows, response bytes và query duration từ các công cụ có thể truy cập. Nếu một thông số không có, ghi `Unavailable`, không tự đoán.

### Bước 2 — Tính points budget

Với time range 6h và mục tiêu khoảng 600 points/series:

```text
6 × 3.600 / 600 = 36 giây mỗi bước
```

Đây là phép tính sơ bộ. Ghi scrape interval thực tế và Max data points của panel để chọn Min interval/step có căn cứ.

### Bước 3 — Giảm series trong PromQL

So raw query:

```promql
rate(http_requests_total{environment="prod"}[5m])
```

với query aggregate:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Ghi số series và query duration. So total RPS để phát hiện filter/aggregation sai. Nếu label khác trên dữ liệu thật, thay tên selector.

### Bước 4 — Giảm số points

Giữ cùng query aggregate, time range và service scope. Thử Max data points/Min interval phù hợp. Kiểm tra query step thực gửi và tổng data points trả về. Quan sát các spikes cũ có bị che không.

### Bước 5 — Đối chiếu gauge average/peak

Chọn một gauge như queue depth hoặc heap used:
- So trend từ `avg_over_time(metric[5m])`.
- So peak từ `max_over_time(metric[5m])`.
- Xem liệu kết luận vận hành có thay đổi khi reducer khác nhau.

### Bước 6 — SQL time grouping

Trên dữ liệu sự kiện thử, so raw event table và query `$__timeGroupAlias(event_time,'5m')` cộng `COUNT(*)`. So row counts, time range, total counts. Không chạy query không filter trên bảng quá lớn.

### Bước 7 — SQL LIMIT đúng nghĩa

Tạo Table “100 lỗi gần nhất” với `WHERE`, `ORDER BY event_time DESC` và `LIMIT 100`. Chứng minh vì sao `LIMIT` trước aggregation không dùng được để xếp Top services trên toàn range.

### Bước 8 — Loki Logs và log metrics

So việc trả raw entries với metric query count/rate. Ghi rõ kết quả count/rate là **log entries**, không phải số HTTP errors độc lập. Thử line limit nhỏ hơn sau khi đã filter service/time.

### Bước 9 — Tempo search phạm vi hẹp

Tìm một trace theo trace ID hợp lệ hoặc một query service + time range hẹp. So số results và thời gian query với một query rộng trong phạm vi được phép. Không kết luận trace “không tồn tại” nếu hệ thống sampled.

### Bước 10 — Kiểm tra transformations

Nếu Table dùng Hide/Limit transformation, xem Query Inspector để xác nhận datasource thực sự trả bao nhiêu rows/bytes. Thử chuyển projection/limit lên SQL và đo lại.

### Bước 11 — Đánh giá refresh và tải đồng thời

Thử refresh cadence gần scrape/ingestion rate. Nếu được phép, mở nhiều người dùng/test tabs với tải có kiểm soát; tránh tự tạo load test ảnh hưởng production. Ghi backend query duration và browser responsiveness.

### Bước 12 — Nghiệm thu

Dashboard sau tối ưu phải:
1. Giữ đúng số liệu tổng và unit.
2. Giữ khả năng phát hiện spikes/outages quan trọng.
3. Truy vấn và render ổn định ở time range mục tiêu.
4. Có đường drilldown sang raw logs/traces.
5. Có bảng before/after với **các số đo thật**.
6. Reload và hiển thị được với Viewer permissions phù hợp.
7. Có mô tả các đánh đổi (độ phân giải, freshness, Top N) trong dashboard/documentation.

## 28. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân khả dĩ | Hành động |
| --- | --- | --- |
| Query Time series rất nhiều điểm | Step quá nhỏ so với time range | Điều chỉnh Max data points/Min interval |
| Step tăng nhưng backend vẫn chậm | Scan raw samples/aggregation vẫn nặng | Filter labels, recording rule, index/backend |
| Grafana giảm points nhưng mất spike | Window/step quá thưa hoặc reducer trung bình | Max/peak panel, drilldown high-resolution |
| `$__interval` khiến `increase` trống | Window ngắn hơn scrape interval | Dùng window có đủ samples/`$__rate_interval` khi phù hợp |
| p95 sau aggregate sai | Không giữ histogram `le` hoặc avg p95 | Sum buckets theo le trước quantile |
| SQL Table có 50.000 rows | Chưa filter/project/limit ở query | `WHERE`, select columns, sort + limit |
| `LIMIT 100` không trả 100 rows mới nhất | Không có `ORDER BY` | Sort theo timestamp và ID |
| SQL chỉ trả 5 rows nhưng timeout | Query phải scan/aggregate nhiều rows | Index, partition, materialization, query plan |
| Server không giảm response sau Hide fields | Transform chạy ở Grafana | Project fields tại datasource |
| Join transform tạo hàng triệu rows | Khóa join không duy nhất | Pre-aggregate, kiểm tra cardinality |
| Browser giật khi scroll Table | Payload và columns lớn, rendering | Server-side pagination/projection |
| Loki panel có quá nhiều log lines | Selector/time quá rộng hoặc limit cao | Thu hẹp scope, line limit, Explore |
| Loki metric query chậm dù chỉ 1 series | Pipeline scan/parser quá rộng | Chọn stream labels chính xác, giảm range |
| Tempo search timeout | Quét nhiều traces/spans | Lọc service/time/duration, result limit |
| Tempo No data trong incident | Sampling/retention/tenant/query sai | Positive control, trace ID, backend |
| Query Inspector phản hồi nhỏ nhưng chậm | Backend scan nặng hoặc transformations | So query duration vs render timings |
| Refresh mỗi 5s nhưng data scrape mỗi 1m | Lặp requests không có sample mới | Điều chỉnh refresh |
| Query cache giúp nhanh nhưng dữ liệu cũ | TTL quá dài | Chỉnh TTL theo freshness SLA |
| Top N làm mất route lỗi hiếm | Xếp hạng theo traffic không phải errors | Có error count/ratio và drilldown |
| Panel load nhanh nhưng Viewer No data | Datasource permissions/tenant khác | Test Viewer và RBAC |
| Tăng timeout chỉ làm chờ lâu hơn | Query/data shape chưa tối ưu | Giảm scan và payload trước |

## 29. Checklist trước khi phát hành dashboard tối ưu

- [ ] Tôi xác định rõ mục đích panel trước khi giảm điểm/hàng.
- [ ] Tôi phân biệt series, points, rows, columns, payload bytes, query scan và render.
- [ ] Tôi biết time range, step, Max data points và Min interval hiện dùng.
- [ ] Tôi không nhầm `$__interval` với `$__rate_interval`.
- [ ] Counter được tính rate/increase đúng trước khi aggregate.
- [ ] Tôi giữ đủ độ phân giải cho incident/outage quan trọng.
- [ ] Khi cần bảo toàn peak, đã cân nhắc Max/Min thay vì chỉ Avg.
- [ ] Không lấy average p95, average error ratios hoặc mean raw counters sai nghĩa.
- [ ] PromQL group/filter chỉ giữ dimensions hữu ích.
- [ ] Recording rules/rollups có owner, cadence, freshness và đường drilldown raw.
- [ ] SQL dùng `WHERE $__timeFilter`, projection columns và time grouping khi phù hợp.
- [ ] SQL `ORDER BY` + `LIMIT` phục vụ đúng mục tiêu Top/latest.
- [ ] Không áp `LIMIT` trước aggregation rồi coi đó là kết quả toàn thời gian.
- [ ] Với bảng lớn, hiểu frontend pagination khác server-side pagination.
- [ ] Không dựa vào Hide/Limit transformation để tuyên bố upstream response nhỏ đi.
- [ ] Đã kiểm tra joins không nhân rows do khóa không duy nhất.
- [ ] Loki Logs có stream/time filter, limit và không hiểu nhầm log lines là requests.
- [ ] Tempo queries giới hạn service/time/result, có xét sampling/retention.
- [ ] Không dùng trace ID/user ID làm metric label cardinality cao.
- [ ] Dashboard auto-refresh hợp với scrape/ingest freshness, không tạo request storm.
- [ ] Đã đo response size, query duration và số data points thực từ Inspector.
- [ ] Các số trước/sau được so cùng scope, time range và thiết bị.
- [ ] Đã test variable All, time range 15m/6h/24h và màn hình nhỏ.
- [ ] Tôi giữ links sang Explore/Loki/Tempo để xem dữ liệu chi tiết khi cần.
- [ ] Đã thử reload với Viewer và đúng datasource/tenant permissions.
- [ ] Có ghi nhận trade-offs và phương án rollback nếu mất tín hiệu.

## 30. Câu hỏi tự đánh giá và đáp án định hướng

**Câu hỏi 1 — quy mô:** 120 services, 3 metrics/service, time range 24h và step 15s sẽ cho xấp xỉ bao nhiêu points? Nếu tăng step lên 3m thì số points thay đổi bao nhiêu lần?

**Câu hỏi 2 — Max data points:** Giảm Max data points có bảo đảm Prometheus chỉ đọc từng ấy raw samples từ storage không?

**Câu hỏi 3 — intervals:** Phân biệt `$__interval`, `$__rate_interval` và query step. Vì sao rate window không nên luôn bằng một step rất ngắn?

**Câu hỏi 4 — SQL:** Vì sao `SELECT ... LIMIT 100` không tự lấy 100 rows mới nhất? Thêm gì để bảo đảm thứ tự?

**Câu hỏi 5 — Top N:** Nếu cần Top 20 services theo errors, vì sao không được `LIMIT 100` raw error events trước `GROUP BY service`?

**Câu hỏi 6 — backend:** Một query SQL chỉ trả 5 rows nhưng chạy 10 giây. Có thể do đâu? Tối ưu gì ngoài `LIMIT`?

**Câu hỏi 7 — Loki:** Một LogQL metric query trả một series 10 log lines/s. Có được gọi đó là HTTP error rate không?

**Câu hỏi 8 — Tempo:** Vì sao kết quả search traces có limit 10 không đồng nghĩa Tempo chỉ cần scan 10 spans?

**Câu hỏi 9 — client/server:** Table dùng Grafana Limit transformation chỉ hiện 100 rows nhưng Query Inspector cho thấy 20.000 rows trả về. Điều gì đã tối ưu và điều gì chưa?

**Câu hỏi 10 — spike:** Vì sao dùng average của bucket 10m có thể làm người trực bỏ qua outage kéo dài 30s?

**Câu hỏi 11 — refresh:** Với 20 panels và refresh mỗi 10s, khoảng bao nhiêu panel refreshes/minute theo phép tính thô? Vì sao thực tế có thể khác?

**Câu hỏi 12 — nghiệm thu:** Những số liệu nào cần so trước/sau để xác nhận dashboard vừa nhanh hơn vừa giữ đủ thông tin?

### 30.1. Đáp án định hướng

1. Xấp xỉ **2.073.600 points** ở step 15s; khoảng **172.800** ở step 180s, giảm khoảng **12 lần** theo số bước.
2. Không. Nó ảnh hưởng request resolution/output theo datasource plugin; backend vẫn có thể đọc nhiều raw samples để tính toán.
3. `$__interval` là interval động cho bucketing/step, `$__rate_interval` là window rate có tính đến scrape; query step là khoảng giữa evaluation timestamps. Window quá ngắn có thể không đủ samples và làm rate nhiễu/rỗng.
4. `LIMIT` chỉ giới hạn rows sau các bước query; dùng `ORDER BY event_time DESC, event_id DESC` nếu muốn mới nhất và tie-break ổn định.
5. Vì chỉ xếp hạng trên 100 events bị cắt, không đại diện toàn time range. Aggregate/filter trên đúng scope rồi sort/limit nhóm kết quả.
6. Có thể scan/aggregate/sort rất nhiều dữ liệu; xem indexes, partition pruning, materialization, time filters, query plan và workload.
7. Không tự động. Nó đếm log entries khớp filter; một request có thể có nhiều logs hoặc logs bị drop.
8. Limit kết quả chỉ kiểm soát output, backend có thể phải scan/index/filter nhiều traces/spans để tìm matches.
9. UI/render có thể nhẹ hơn, nhưng upstream truyền 20.000 rows; cần server-side filter/limit/projection hoặc pagination.
10. Average pha loãng sự kiện ngắn; cần panel peak/outlier, query độ phân giải cao hoặc alert rule phù hợp.
11. Khoảng 20 × 6 = **120 panel refreshes/minute**, chưa tính caching, deduplication, disabled panels, batching và scheduling.
12. Cùng scope/time range: số series, points, rows, fields, response bytes, query duration, render latency, freshness và độ chính xác totals/spikes/drilldown.

## 31. Tổng kết: giảm output đúng tầng, giữ bằng chứng đúng lúc

Muốn dashboard Grafana vận hành nhanh, hãy đặt câu hỏi “**mình đang gửi những gì từ nguồn dữ liệu tới người xem, và phần nào thực sự cần cho quyết định?**”:

- **Metrics:** aggregate đúng scope, dùng step hợp lý, `$__rate_interval` cho counter rates, recording rules khi cần.
- **SQL:** time-bucket và aggregate tại database; filter, chọn columns, sort, limit/paginate đúng nghĩa.
- **Loki:** stream/time filter trước, metric query cho số lượng tổng hợp, Logs/Explore cho entries chi tiết.
- **Tempo:** search có scope/limit, mở trace ID cụ thể khi điều tra, nhớ sampling/retention.
- **Grafana UI:** Max data points và Transformations giúp tối ưu hiển thị nhưng không tự khẳng định backend scan thấp.
- **Hiệu năng:** đo cùng điều kiện trước/sau từ Inspect/Query Inspector, network, datasource và browser.
- **Độ tin cậy:** bảo toàn spikes, error denominators, p95 semantics, đúng unit và đường drilldown.

**Ghi nhớ:** **giảm số điểm, số hàng và kích thước phản hồi chỉ là tối ưu tốt khi còn giữ đúng câu trả lời vận hành**. Hãy giảm dữ liệu càng gần nguồn càng phù hợp, nhưng không che mất sự kiện quan trọng; đo hiệu quả thật và duy trì đường tới metrics/logs/traces gốc khi điều tra cần độ chi tiết cao hơn.



