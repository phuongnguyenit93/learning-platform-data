# Tạo Stat, Time series, Table và Heatmap cho cùng bài toán vận hành

## 1. Mục tiêu: một sự cố, bốn góc nhìn có liên kết

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống. Trong chương **Thực hành tổng hợp**, bài này hướng dẫn xây dựng một dashboard vận hành có bốn kiểu visualization: **Stat, Time series, Table và Heatmap**, cùng giải quyết một bài toán.

Tình huống xuyên suốt: dịch vụ Checkout đang có dấu hiệu chậm và tăng lỗi khi gọi payment dependency. Người trực ca cần trả lời bốn câu hỏi:
1. **Stat:** Tỷ lệ HTTP 5xx hiện tại của Checkout có vượt ngưỡng không?
2. **Time series:** P95 latency biến động thế nào trong khoảng thời gian đang xem?
3. **Table:** Route nào đang tạo ra nhiều lỗi 5xx nhất?
4. **Heatmap:** Phân bố latency đang dịch chuyển ra sao; có xuất hiện vùng request chậm bất thường không?

Bốn panel cần cùng sử dụng một nguồn metric Prometheus và cùng quy ước label; cùng biến chọn environment/service; cùng dashboard time range; cùng định nghĩa metric và đơn vị; một đường drilldown để chuyển từ metric sang logs/traces khi cần điều tra.

Kết quả mong đợi là người trực mở dashboard và nhanh chóng nhận ra trạng thái, xu hướng, đối tượng bị ảnh hưởng, phân bố độ trễ; sau đó đi sâu bằng Explore, Loki hoặc Tempo. **Bốn visualization là bốn cách trả lời các câu hỏi khác nhau trên cùng bối cảnh vận hành**, không phải bốn bản sao của một query.

## 2. Bài toán và hợp đồng dữ liệu

### 2.1. Sự cố giả định

Trong giờ cao điểm, Checkout có lưu lượng bình thường nhưng một số route gọi Payment chậm. Error ratio tăng và p95 vượt SLO. Team muốn phân biệt toàn dịch vụ đang xấu hay chỉ một route; độ trễ tăng đồng đều hay chỉ một phần request bị kéo dài; lỗi tập trung ở route nào; có thể tìm logs và trace của đúng service/time range không.

### 2.2. Metric contract

Bài thực hành giả định Prometheus đã scrape các metric sau:

| Metric | Loại | Labels chính | Đơn vị/ngữ nghĩa |
| --- | --- | --- | --- |
| `http_requests_total` | Counter | `environment`, `service`, `route`, `status` | Tổng request tích lũy |
| `http_request_duration_seconds_bucket` | Classic histogram bucket counter | `environment`, `service`, `route`, `le` | Số quan sát tích lũy theo bucket, thời gian là seconds |
| `http_request_duration_seconds_sum` | Counter | `environment`, `service`, `route` | Tổng thời lượng request, seconds |
| `http_request_duration_seconds_count` | Counter | `environment`, `service`, `route` | Tổng số quan sát |

Đây là **metric contract minh họa**. Nếu hệ thống thật dùng tên metric/label khác, hãy thay bằng schema đã xác minh trong Prometheus. Không giả định mọi ứng dụng đều export đúng các metric này.

### 2.3. Label cần có và label cần tránh

- `environment`: môi trường như `prod`, `staging`.
- `service`: tên service ổn định, ví dụ `checkout`.
- `route`: route template ổn định, ví dụ `/orders/{id}`.
- `status`: status code hoặc nhóm status có quy ước nhất quán.
- `le`: upper bound của mỗi histogram bucket cổ điển.

Không dùng raw URL chứa order ID, user ID, email hoặc request ID làm Prometheus label. Cardinality tăng nhanh sẽ làm storage/query nặng và khiến dashboard không bền vững. Dùng route template thay cho path cụ thể.

## 3. Thiết kế vai trò của từng visualization

| Visualization | Câu hỏi | Data shape | Kiểu query điển hình |
| --- | --- | --- | --- |
| **Stat** | Error ratio hiện tại là bao nhiêu? | Một giá trị tổng hợp | Instant |
| **Time series** | P95 thay đổi theo thời gian thế nào? | Timestamp + value | Range |
| **Table** | Top route có 5xx rate cao nhất? | Một hàng/route | Instant + Table format |
| **Heatmap** | Latency phân bố theo bucket và thời gian ra sao? | Histogram buckets theo time | Range + Heatmap format |

Quy tắc chọn: Stat ưu tiên một số liệu quan trọng có ngưỡng rõ; Time series dùng khi xu hướng và thời điểm biến động quan trọng; Table dùng để so sánh các đối tượng có tên/thuộc tính và cần sắp xếp; Heatmap dùng để xem phân bố histogram biến đổi theo thời gian.

Không chọn visualization chỉ vì panel trông đẹp. Hãy bắt đầu từ câu hỏi người trực cần trả lời và data shape datasource thực sự cung cấp.

## 4. Bố cục dashboard tích hợp

```text
+----------------------+--------------------------------------+
| Variables: env, service | Time range: Last 1 hour             |
+----------------------+--------------------------------------+
| Stat: 5xx ratio      | Time series: p95 latency             |
| current value        | trend over selected time range      |
+----------------------+--------------------------------------+
| Table: Top 10 routes | Heatmap: latency distribution        |
| by 5xx rate          | by bucket over time                 |
+----------------------+--------------------------------------+
| Drilldown: Loki logs / Tempo traces / Explore                  |
+----------------------------------------------------------------+
```

Bố cục đề xuất: hàng đầu là dashboard variables và time picker; hàng thứ hai là Stat và Time series; hàng thứ ba là Table và Heatmap; panel links hoặc data links cho Logs/Traces/Explore.

Đặt Stat ở vị trí dễ thấy vì đây là tín hiệu trạng thái nhanh. Time series giúp nhìn xu hướng. Table giúp xác định route cần điều tra. Heatmap cho thấy sự phân bố latency thay đổi theo thời gian.

Không bắt buộc giữ đúng bố cục này trên mọi màn hình. Kiểm tra chiều rộng, chiều cao và khả năng đọc trên laptop/on-call display.

## 5. Chuẩn bị dashboard variables dùng chung

Tạo hai variables:
- `environment`: lựa chọn môi trường, ví dụ `prod` và `staging`.
- `service`: lựa chọn service; giá trị mặc định là `checkout`.

Nếu datasource Prometheus hỗ trợ query variable theo label values, có thể tạo service variable từ metric có label environment, ví dụ:

```text
label_values(
  http_requests_total{environment=~"$environment"},
  service
)
```

Cú pháp variable query có thể khác giữa các phiên bản Grafana/plugin; dùng Query type/Builder phù hợp trên instance thực tế. Không coi đoạn này là PromQL expression chạy trong panel.

Thiết lập Multi-value nếu cần chọn nhiều service; Include All nếu dashboard cần xem nhiều service; đặt Custom all value là `.*` khi dùng regex matcher; dùng `=~` cho variables có thể chứa nhiều giá trị; đặt default rõ ràng để dashboard mở ra không truy vấn toàn bộ production ngoài ý muốn.

Ví dụ selector dùng chung:

```promql
{environment=~"$environment", service=~"$service"}
```

Nếu chỉ dùng một giá trị cố định, có thể dùng equality matcher. Nếu dùng multi-value/All, kiểm tra query đã interpolate trong Query Inspector và xác nhận regex không mở rộng quá rộng.

## 6. Chuẩn hóa time range và query behavior

Cả bốn panel cùng dùng dashboard time picker, ví dụ `Last 1 hour`. Không cấu hình panel time override riêng trừ khi có lý do nghiệp vụ và phải ghi rõ.

| Panel | Query type | Lý do |
| --- | --- | --- |
| Stat | Instant | Lấy giá trị tại thời điểm cuối của range |
| Time series | Range | Trả các điểm theo thời gian |
| Table | Instant | Trả một giá trị hiện tại cho mỗi route |
| Heatmap | Range | Trả bucket distribution qua thời gian |

Trong Prometheus query editor: **Instant** trả một sample gần nhất tại evaluation time trong khoảng được chọn; **Range** trả series với nhiều điểm theo range/step; **Time series** là format mặc định phù hợp chart; **Table** phù hợp Table visualization; **Heatmap** chuyển histogram buckets tích lũy của Prometheus thành bucket thường và sắp xếp theo bucket boundary.

Tên tùy chọn có thể thay đổi theo Grafana version. Sau khi cấu hình, mở Query Inspector để xác nhận Type, Format, range, step và query thực tế.

## 7. Panel 1 — Stat: tỷ lệ lỗi 5xx hiện tại

### 7.1. Câu hỏi và công thức

Stat trả lời: **trong cửa sổ rate đang xét, tỷ lệ requests có status 5xx là bao nhiêu?**

```promql
(
  sum(
    rate(http_requests_total{
      environment=~"$environment",
      service=~"$service",
      status=~"5.."
    }[$__rate_interval])
  )
  or vector(0)
)
/
sum(
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
```

Giải thích: tử số là tổng tốc độ request 5xx trong environment/service được chọn; `or vector(0)` nếu không có series 5xx nhưng có traffic tổng thì coi numerator là zero; mẫu số là tổng tốc độ tất cả requests trong cùng scope/window. Kết quả là **fraction 0–1**, ví dụ `0.025` tương đương `2.5%`.

Chỉ dùng `or vector(0)` khi metric contract đã được xác minh và việc không có series 5xx thực sự có nghĩa là không có lỗi. Nếu scrape hỏng, label `status` bị thiếu hoặc selector sai, fallback này có thể che mất lỗi telemetry và tạo ra 0% giả. Vì vậy phải kiểm tra tổng request rate, scrape health và positive control; nếu không thể phân biệt missing telemetry với zero errors, hãy để panel hiển thị No data.

Nếu không có traffic tổng, mẫu số không tồn tại hoặc bằng zero; không ép kết quả thành 0 vì không có traffic không giống với có traffic nhưng không có lỗi. Hiển thị No data/N/A và điều tra nguồn metric nếu cần.

### 7.2. Cấu hình panel

1. Add visualization → chọn **Stat**.
2. Chọn Prometheus datasource.
3. Dán query error ratio.
4. Query Type: **Instant**.
5. Format: Time series hoặc format tương thích với response instant của plugin.
6. Value options: hiển thị một giá trị; nếu query trả range thay vì Instant, dùng calculation Last/Last not null có chủ đích.
7. Unit: **Percent (0.0–1.0)**.
8. Decimals: 2.
9. Title: **Checkout — 5xx error ratio**.
10. Description: **Tỷ lệ 5xx / tổng request trong cửa sổ rate interval; raw value là fraction 0–1.**

### 7.3. Thresholds và màu

Ví dụ ngưỡng minh họa: bình thường dưới 1% (raw `< 0.01`); cảnh báo từ 1% đến dưới 5% (raw `0.01–0.05`); nghiêm trọng từ 5% trở lên (raw `>= 0.05`).

Đặt thresholds trên **raw fraction** nếu unit là Percent (0.0–1.0). Không nhập `1` và `5` như thể raw data đã là 0–100.

Màu chỉ hỗ trợ nhận diện trạng thái; không dùng màu thay thế nhãn/title/unit. Ghi ngưỡng thực tế theo SLO của dịch vụ, không sao chép giá trị ví dụ thành production policy.

### 7.4. Kiểm tra Stat

- Chọn `prod` và `checkout`.
- Đặt time range 1h.
- So query raw numerator/denominator trong Explore.
- Kiểm tra raw result `0.025` hiển thị `2.5%`.
- Tạm chọn environment không có traffic để xác nhận panel hiển thị No data/N/A.
- Chọn một environment có traffic nhưng không có 5xx để xác nhận numerator zero cho kết quả 0%.

Stat trả **một trạng thái tại evaluation time**, không thay thế time series lịch sử.

## 8. Panel 2 — Time series: p95 latency theo thời gian

### 8.1. Câu hỏi và công thức

Time series trả lời: **p95 latency của các requests Checkout thay đổi thế nào trong time range?**

Với classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      environment=~"$environment",
      service=~"$service"
    }[$__rate_interval])
  )
)
```

Giải thích: `rate` xử lý counter resets trên từng bucket series; `sum by (le)` tổng hợp bucket của các instances/routes trong service đã chọn; giữ label `le` để `histogram_quantile` có ranh giới bucket; kết quả p95 có đơn vị **seconds** vì metric bucket gốc đo seconds.

Đây là ví dụ classic histogram. Nếu datasource dùng native histograms hoặc schema khác, query có thể cần điều chỉnh.

### 8.2. Cấu hình panel

1. Add visualization → **Time series**.
2. Chọn Prometheus datasource.
3. Dán query p95.
4. Query Type: **Range**.
5. Format: **Time series**.
6. Unit: **seconds (s)**; Grafana có thể hiển thị prefix phù hợp.
7. Title: **Checkout — P95 request latency**.
8. Description: **P95 tính từ classic histogram, gộp bucket theo le; unit seconds.**
9. Legend: tên service hoặc biểu thức dễ hiểu.
10. Line width và fill vừa phải; tránh quá nhiều series.

Nếu muốn hiển thị milliseconds, có thể nhân kết quả với 1.000 và chọn unit milliseconds, nhưng chỉ thực hiện một lần. Giữ seconds thường giúp query bám sát metric convention.

### 8.3. Threshold và đọc xu hướng

Nếu SLO latency là 300 ms, threshold trên raw seconds là `0.3`, không phải `300`. Có thể vẽ threshold line ở 0.3 s và mô tả rõ SLO.

Đọc chart: đường tăng liên tục có thể là degradation kéo dài; spike ngắn có thể là hiccup; khoảng trống có thể là thiếu samples/no data, không tự động là zero; đường phẳng bất thường cần kiểm tra scrape, query step, aggregation và stale data.

Không kết luận p95 tốt chỉ từ một đường trung bình hoặc từ Stat hiện tại. P95 là quantile, không phải average latency.

## 9. Panel 3 — Table: Top 10 route có 5xx rate cao nhất

### 9.1. Câu hỏi và query

Table trả lời: **route nào đang tạo ra nhiều lỗi 5xx mỗi giây nhất tại thời điểm cuối của time range?**

```promql
topk(
  10,
  sum by (route) (
    rate(http_requests_total{
      environment=~"$environment",
      service=~"$service",
      status=~"5.."
    }[$__rate_interval])
  )
)
```

Query trả tối đa 10 route theo tốc độ lỗi 5xx tại evaluation time. Đơn vị là **errors/second**.

Đây là xếp hạng theo số lỗi mỗi giây, **không phải error ratio**. Một route có traffic lớn có thể có 5xx/s cao hơn route ít traffic dù tỷ lệ lỗi thấp hơn. Nếu cần xếp hạng theo error ratio, cần query numerator/denominator cùng route và xử lý route không có lỗi rõ ràng.

### 9.2. Cấu hình panel

1. Add visualization → **Table**.
2. Chọn Prometheus datasource.
3. Dán query Top 10.
4. Query Type: **Instant**.
5. Format: **Table**.
6. Title: **Checkout — Top routes by 5xx rate**.
7. Unit của field Value: errors/second theo unit list có sẵn.
8. Rename/display name của Value thành `5xx/s`.
9. Rename label `route` thành `Route`.
10. Sort descending theo `5xx/s` nếu cần.

Nếu datasource plugin trả frame khác mong đợi, mở Inspect Data và xem fields/labels. Dùng Organize fields để đổi tên/ẩn cột sau khi hiểu data frame. Không dùng transformation Limit để thay query Top N ở backend nếu mục tiêu là giảm số rows trả về.

### 9.3. Giới hạn của Top 10

- Top 10 được tính tại evaluation time cuối range do query Instant.
- Route ngoài Top 10 không xuất hiện.
- Route không có 5xx có thể không có row.
- Một route có lỗi ít nhưng error ratio cao có thể bị bỏ qua.
- Nếu cần tổng error ratio, vẫn dùng Stat; nếu cần lịch sử từng route, dùng query range riêng.

Bảng là công cụ **định vị đối tượng cần điều tra**, không phải bảng đầy đủ mọi route.

## 10. Panel 4 — Heatmap: phân bố latency theo thời gian

### 10.1. Câu hỏi và query

Heatmap trả lời: **các requests đang tập trung ở vùng latency nào, và phân bố đó thay đổi theo thời gian ra sao?**

Với classic histogram buckets:

```promql
sum by (le) (
  rate(http_request_duration_seconds_bucket{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
```

Đặc điểm: label `le` chứa upper bound của mỗi histogram bucket; mỗi evaluation time có một phân bố bucket; `rate` chuyển bucket counter thành tốc độ quan sát theo thời gian; kết quả có thể dùng để tạo heatmap theo time và latency bucket.

### 10.2. Cấu hình query và visualization

1. Add visualization → **Heatmap**.
2. Chọn Prometheus datasource.
3. Dán query histogram bucket.
4. Query Type: **Range**.
5. Trong Prometheus query editor, chọn Format: **Heatmap**.
6. Grafana Prometheus datasource chuyển cumulative histogram buckets thành buckets thường và sắp xếp theo bucket boundary.
7. Y-axis unit: **seconds** vì metric gốc là `_seconds_bucket`.
8. X-axis biểu diễn thời gian.
9. Chọn color scheme dễ nhận ra vùng có mật độ cao.
10. Đặt title: **Checkout — Request latency distribution**.

**Không dùng query p95 của Time series làm đầu vào Heatmap.** P95 là một quantile cho mỗi thời điểm, không còn toàn bộ phân bố bucket. Heatmap cần histogram bucket data.

### 10.3. Cách đọc Heatmap

- Trục X: thời gian.
- Trục Y: latency bucket/boundary.
- Màu: cường độ/mật độ observations trong bucket theo time slice.
- Vùng màu đậm dần dịch lên bucket latency cao: nhiều requests đang chậm hơn.
- Một dải mỏng ở latency cao: có thể là tail latency/outliers.
- Khoảng trắng: có thể không có observations, query gaps hoặc bucket/data issue.

Heatmap **không trực tiếp biểu diễn p95**. Đọc nó cùng Time series p95: Time series cho một quantile, Heatmap cho hình dạng phân bố.

### 10.4. Classic histogram và native histogram

Query trên dành cho classic histogram có label `le`. Với native histogram, cách query/format có thể khác theo Prometheus, Grafana và backend version. Không cố tạo label `le` giả cho native histogram; dùng tài liệu datasource và ví dụ đúng loại histogram đang thu thập.

Nếu không có histogram buckets ở nguồn, không thể dựng phân bố latency đáng tin cậy chỉ từ metric average hoặc p95. Cần instrument histogram hoặc nguồn phân bố phù hợp.

## 11. Vì sao bốn panel phải dùng cùng scope?

Nếu Stat chọn `service="checkout"`, Time series chọn tất cả services, Table chọn `staging` và Heatmap chỉ query 15 phút gần nhất, người xem không thể kết luận chúng mô tả cùng sự cố.

| Thuộc tính | Stat | Time series | Table | Heatmap |
| --- | --- | --- | --- | --- |
| Datasource | Prometheus | Prometheus | Prometheus | Prometheus |
| Environment | `$environment` | `$environment` | `$environment` | `$environment` |
| Service | `$service` | `$service` | `$service` | `$service` |
| Dashboard time range | Chung | Chung | Chung | Chung |
| Rate window | `$__rate_interval` | `$__rate_interval` | `$__rate_interval` | `$__rate_interval` |
| Query type | Instant | Range | Instant | Range |
| Output unit | Fraction/percent | Seconds | Errors/s | Bucket rate + seconds |

Các panel không nhất thiết có cùng output grain, nhưng phải có **scope và semantics nhất quán**. Nếu một panel dùng time override hoặc filter bổ sung, ghi rõ trên title/description.

## 12. Tổ chức transformations đúng chỗ

Transformations giúp thay đổi data frame để trình bày. Ví dụ Organize fields để đổi tên Route, 5xx/s, ẩn cột không cần; Sort by để sắp xếp hàng theo errors/s; Filter by value để lọc kết quả hiển thị; Labels to fields để chuyển label thành cột khi data frame phù hợp; Join by field để kết hợp nhiều query theo khóa chung nếu grain tương thích.

Thực hành:
1. Ưu tiên filter, aggregate và Top N trong PromQL/datasource.
2. Dùng transformations để hoàn thiện schema/format.
3. Không join query theo route nếu mỗi query có nhiều timestamps mà chưa xử lý time alignment.
4. Kiểm tra duplicate keys trước Join by field.
5. Inspect Data trước/sau mỗi transformation.
6. Không dùng Limit transformation để che một query trả quá nhiều series/rows.

Ví dụ Table hiện có `Time`, `route`, `Value`. Dùng Organize fields để ẩn Time nếu query Instant và cột đó không có giá trị cho người đọc; đổi Value thành `5xx/s`. Nếu Time cần thiết để giải thích freshness, giữ lại hoặc đưa vào description.

## 13. Màu sắc, unit và thresholds nhất quán

Mỗi panel cần có title mô tả metric và đối tượng; description giải thích query/aggregation/window; unit đúng với raw result; thresholds cùng thang raw values; màu có ý nghĩa nhất quán; legend/column names không gây hiểu nhầm.

Ví dụ: Stat raw fraction 0–1, unit Percent (0.0–1.0), threshold 0.01 và 0.05; Time series raw seconds, unit seconds, SLO threshold 0.3 nếu SLO là 300 ms; Table raw errors/second, unit errors/s, không ghi error percentage; Heatmap bucket boundary seconds, cell intensity là rate/count theo query format, không đặt unit của cell thành p95.

Không dùng một palette xanh-vàng-đỏ cho mọi loại giá trị nếu ngữ nghĩa khác nhau. Với Heatmap, màu thể hiện cường độ phân bố; với Stat, màu threshold thể hiện trạng thái so với ngưỡng. Ghi chú legend/description nếu người xem có thể hiểu nhầm.

## 14. Liên kết từ dashboard sang Logs và Traces

Bốn panel cho thấy **nơi và thời điểm** có vấn đề; logs/traces giúp tìm nguyên nhân.

### 14.1. Data link từ Stat/Time series

Có thể tạo panel link sang dashboard Logs/Explore; truyền environment/service đang chọn; truyền time range hiện tại; mở Loki query đã lọc service và severity nếu target dashboard hỗ trợ; giữ timezone/absolute time context.

### 14.2. Data link từ Table

Với route đang có 5xx rate cao, truyền service, route và environment; mở Logs dashboard với selector tương ứng; nếu có trace ID trong log result, mở Tempo theo trace ID.

Không giả định metric counter có sẵn trace ID; trace ID thường là thuộc tính của log/trace, không phải label Prometheus do cardinality. Có thể mở Logs dashboard theo service/route/time rồi lấy trace ID từ log entry.

### 14.3. Heatmap drilldown

Heatmap giúp chọn time slice/bucket đáng chú ý. Từ time range đó, người trực mở Logs/Explore hoặc Time series zoom-in. Nếu muốn data link theo cell, xác minh visualization/plugin có cung cấp timestamp/value context phù hợp; không giả định mọi panel link đều truyền được cell coordinates.

## 15. Query Inspector và Inspect Data: kiểm tra bốn data shape

Mỗi panel cần được xác minh độc lập:

| Panel | Kiểm tra trong Inspect |
| --- | --- |
| Stat | Một giá trị instant, raw fraction, labels đúng |
| Time series | Timestamp + p95 seconds; giữ le ở query trước histogram_quantile |
| Table | Tối đa 10 rows, route label và errors/s |
| Heatmap | Range data có le buckets; Format=Heatmap và bucket boundary tăng dần |

Query Inspector giúp xem query đã interpolate sau variables; query type Instant/Range; time range from/to; step/interval; format và response; lỗi datasource/plugin.

Inspect Data giúp xem data frames, fields/labels, raw values và kết quả transformations.

Nếu Heatmap chỉ hiện một đường hoặc Table có một hàng không mong muốn, kiểm tra data shape/Format trước khi đổi màu hoặc visualization.

## 16. Tối ưu hiệu năng mà vẫn giữ ý nghĩa

Giữ số route/series vừa phải trong overview; dùng `$__rate_interval` cho counter rate phù hợp scrape cadence; giới hạn Table bằng `topk` ở query; không dùng raw request URL làm label; không refresh nhanh hơn khả năng cập nhật dữ liệu nếu không có lý do; chọn Max data points và Min interval phù hợp time range/panel width; Heatmap có thể tốn CPU/memory nếu quá nhiều buckets/points; không thay histogram bằng average nếu mục tiêu là tail latency; giữ đường drilldown để truy vấn chi tiết thay vì tải toàn bộ logs/traces ngay khi dashboard mở.

Heatmap đặc biệt có thể nặng vì chứa nhiều bucket theo thời gian. Cần cân bằng time range, query step, số buckets và khả năng đọc outliers. Không giảm buckets tùy tiện đến mức làm mất tail latency.

## 17. Kịch bản đọc dashboard trong incident

Giả sử dashboard hiển thị Stat 5xx ratio tăng lên 6.2%; Time series p95 tăng từ 180 ms lên 900 ms; Table cho thấy `/payments/authorize` có 5xx/s cao nhất; Heatmap cho thấy mật độ observations dịch chuyển lên các latency buckets cao.

Quy trình:
1. Xác nhận environment/service đúng.
2. Chọn khoảng thời gian incident trên dashboard.
3. Dùng Time series để xác định spike bắt đầu và kết thúc.
4. Dùng Table để xác định route bị ảnh hưởng.
5. Dùng Heatmap để xem phân bố tail latency có thay đổi đồng thời không.
6. Mở Logs dashboard theo service/route/time.
7. Tìm trace ID trong log.
8. Mở Tempo trace tương ứng.
9. So thời gian, status, span duration và service labels.
10. Ghi lại evidence và cập nhật incident timeline.

Không kết luận payment dependency là nguyên nhân chỉ từ p95/Heatmap. Cần trace/log hoặc kiểm tra dependency metrics để xác minh.

## 18. Case study: một dashboard, bốn panel, một kết luận có bằng chứng

### 18.1. Baseline

Trong một giờ bình thường, 5xx ratio là 0.2%, p95 là 180 ms, Top route 5xx/s thấp và Heatmap tập trung ở bucket latency thấp. Trong một giờ có sự cố giả định, 5xx ratio là 6.2%, p95 là 900 ms, route `/payments/authorize` có 5xx/s cao nhất và Heatmap xuất hiện vùng mật độ cao ở các bucket từ 0.5 đến 1.0 giây.

Các con số là dữ liệu mô phỏng để học cách đọc dashboard, không phải ngưỡng khuyến nghị cho mọi dịch vụ.

### 18.2. Phân tích

| Bằng chứng | Điều có thể kết luận | Điều chưa thể kết luận |
| --- | --- | --- |
| Stat 5xx ratio tăng | Tỷ lệ lỗi tổng tăng trong scope/window | Chưa biết route gây lỗi |
| Time series p95 tăng | Tail latency tăng theo thời gian | Chưa xác định dependency |
| Table route đứng đầu | Route có error rate tuyệt đối cao nhất | Chưa chắc route có error ratio cao nhất |
| Heatmap dịch lên bucket cao | Phân bố latency xấu đi, tail dày hơn | Chưa xác định nguyên nhân gốc |

### 18.3. Xác minh bằng logs/traces

Mở Loki theo service=checkout, route `/payments/authorize` và time range incident; tìm logs có timeout/5xx và lấy trace ID; mở Tempo trace tương ứng; xem span gọi Payment dependency có duration/error; so các traces thành công và thất bại; nếu trace không có, kiểm tra sampling, retention, tenant và instrumentation trước khi kết luận không có request.

Kết luận ví dụ: panel cho thấy route authorize là điểm nóng; traces cho thấy span payment dependency chiếm phần lớn thời gian và có timeout. Đây là bằng chứng tốt hơn việc suy nguyên nhân chỉ từ chart.

## 19. Bài thực hành từng bước

Thực hiện trên Grafana sandbox hoặc dashboard bản sao có quyền chỉnh. Cần một Prometheus datasource có metric contract tương đương mục 2; nếu thiếu classic histogram buckets, hãy dùng dataset thử nghiệm hoặc ghi rõ Heatmap chưa thể nghiệm thu.

### Bước 1 — Kiểm tra dữ liệu nguồn

Trong Explore, kiểm tra `http_requests_total` có labels environment/service/route/status; kiểm tra `http_request_duration_seconds_bucket` có label `le`; kiểm tra metric type/cadence và một số raw samples; xác minh route là route template; ghi datasource UID và environment đang dùng.

### Bước 2 — Tạo dashboard và variables

Tạo dashboard mới; tạo variable environment; tạo variable service; bật Multi-value/All nếu cần; đặt default prod và checkout trong sandbox phù hợp; kiểm tra interpolation bằng một query thử; chọn time range Last 1 hour.

### Bước 3 — Tạo Stat

Add panel Stat; dùng query error ratio ở mục 7; đặt Type Instant; chọn Percent (0.0–1.0); cấu hình thresholds theo raw fraction; kiểm tra traffic bằng 0 và trường hợp không có series 5xx; đối chiếu numerator/denominator trong Explore.

### Bước 4 — Tạo Time series

Add Time series; dùng query histogram_quantile ở mục 8; chọn Type Range và Format Time series; giữ label `le` trong aggregation; đặt unit seconds; thêm threshold SLO 0.3 seconds nếu phù hợp bài lab; kiểm tra spike và khoảng No data.

### Bước 5 — Tạo Table

Add Table; dùng query topk 10 route ở mục 9; chọn Type Instant và Format Table; đặt unit errors/s; rename fields Route và 5xx/s; sort descending; xác nhận query chỉ trả tối đa 10 route và hiểu ý nghĩa ranking.

### Bước 6 — Tạo Heatmap

Add Heatmap; dùng query classic histogram bucket ở mục 10; chọn Type Range; chọn Format Heatmap trong Prometheus query editor; xác minh bucket `le` được chuyển đổi/sắp xếp; đặt Y-axis unit seconds; kiểm tra X-axis time và color intensity; so sánh với p95 Time series.

### Bước 7 — Đồng bộ scope

So sánh environment/service variables ở cả bốn panels; xác minh cùng dashboard time range; bỏ panel time override nếu không cần; kiểm tra cùng rate window; mở Query Inspector cho từng panel.

### Bước 8 — Hoàn thiện hiển thị

Đặt titles/descriptions mô tả metric và aggregation; đặt units, decimals và thresholds đúng scale; Table chỉ giữ columns cần thiết; Heatmap palette dễ phân biệt mật độ; legend Time series ngắn gọn; không dùng màu threshold của Stat làm màu diễn giải Heatmap.

### Bước 9 — Tạo drilldown

Tạo panel link hoặc data link từ dashboard sang Logs/Explore với environment/service/time; từ Table route sang Logs dashboard theo route/time; từ log entry có trace ID sang Tempo trace; kiểm tra quyền Viewer có thể mở dashboard đích.

### Bước 10 — Kiểm thử và lưu

Dùng positive control với dữ liệu có traffic, latency và một số lỗi đã biết; dùng negative control với environment không có dữ liệu; xác nhận No data không bị đổi thành zero sai nghĩa; thử variable All và một service cụ thể; thử time range 15m, 1h và 24h; reload dashboard bằng Viewer; lưu dashboard và ghi UID; ghi lại query, units, thresholds và kết quả kiểm thử.

## 20. Tiêu chí nghiệm thu

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Stat | Error ratio raw fraction hiển thị đúng phần trăm; no-traffic không giả thành 0% |
| Time series | P95 theo thời gian, unit seconds và threshold cùng scale |
| Table | Tối đa 10 route theo 5xx/s, đơn vị đúng và thứ tự rõ |
| Heatmap | Histogram buckets theo time, bucket boundary là seconds, color intensity có ý nghĩa |
| Variables | Cả bốn panels đổi environment/service đồng nhất |
| Time range | Cả bốn panels cùng range, không có override ngoài ý muốn |
| Query Inspector | Query đã interpolate đúng, Type/Format phù hợp |
| Data shape | Stat scalar; Time series range; Table rows; Heatmap histogram buckets |
| Drilldown | Logs/Tempo nhận đúng service/time/trace context |
| Permissions | Viewer xem được panels và chỉ truy cập dữ liệu được cấp quyền |
| No data | Không đánh đồng thiếu dữ liệu với giá trị zero |
| Performance | Thời gian query/render và số series/buckets phù hợp dashboard overview |

Không nghiệm thu chỉ bằng screenshot. Phải kiểm tra query result, data shape, unit, variable interpolation và behavior khi không có dữ liệu.

## 21. Bảng xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Stat hiển thị 0% dù không có traffic | Query ép No data thành zero hoặc denominator không đúng | Kiểm tra total rate và semantics no-traffic |
| Stat hiển thị 250% | Query đã nhân 100 nhưng unit lại dùng fraction hoặc ngược lại | Kiểm tra raw value và percent unit |
| Stat trả nhiều ô | Query giữ labels hoặc chọn Show All values | Aggregate về một giá trị hoặc cấu hình Stat |
| Time series không có dữ liệu | Sai metric/labels hoặc histogram chưa được scrape | Kiểm tra Explore và metric contract |
| P95 luôn bằng 0 | Bucket thiếu/không đúng, query window quá ngắn hoặc dữ liệu không đủ | Kiểm tra buckets, rate window và samples |
| P95 tăng nhưng Heatmap không đổi | Khác scope/query/format hoặc heatmap không dùng histogram buckets | So selector, Type, Format và data |
| Heatmap chỉ có một đường | Query Format vẫn là Time series hoặc panel nhận sai frame | Chọn Format Heatmap và inspect response |
| Heatmap trục Y không phải seconds | Unit/metric schema khác giả định | Kiểm tra bucket boundary và metric name |
| Heatmap rất nặng | Quá nhiều buckets/points/time range | Giảm time range/step có kiểm soát |
| Table không có route | Không có series 5xx hoặc route label khác | Kiểm tra selector và raw metric |
| Table trả hơn 10 rows | `topk` không nằm trong query hoặc transformation khác | Kiểm tra query thực đã interpolate |
| Table xếp theo thứ tự sai | Sort field không đúng hoặc unit/field rename nhầm | Sort theo raw Value 5xx/s |
| Table có path chứa ID | Instrumentation dùng raw URL label | Dùng route template ở instrumentation |
| Chọn service nhưng một panel không đổi | Panel thiếu variable matcher | Kiểm tra query selector của từng panel |
| All không hoạt động | Variable all value không phải regex tương ứng | Kiểm tra `.*`, matcher `=~` và interpolation |
| Panel lệch time range | Panel time override hoặc relative time khác | Xóa override/đặt cùng range |
| Query Inspector có lỗi | Datasource/plugin/query syntax | Xem lỗi cụ thể và kiểm tra query trong Explore |
| Data link mở sai service | Link không truyền variable/field đúng | Kiểm tra URL và field context |
| Logs có dữ liệu nhưng Tempo không có trace | Sampling, retention, tenant hoặc trace ID sai | Kiểm tra trace ID, tenant và sampling |
| Viewer thấy No data | Datasource permissions hoặc tenant access | Kiểm tra quyền Viewer và datasource |
| Dashboard load chậm | Cardinality/buckets/refresh quá lớn | Giảm scope, step, series và refresh |

## 22. Checklist trước khi phát hành

- [ ] Bốn panels cùng giải quyết một bài toán vận hành và dùng chung scope.
- [ ] Metric contract đã được xác minh trong Prometheus.
- [ ] Route labels dùng route template ổn định.
- [ ] Variables environment/service có default và All behavior rõ.
- [ ] Stat query là Instant và aggregate về một giá trị.
- [ ] Stat error ratio dùng numerator/denominator cùng scope/window.
- [ ] Stat unit Percent (0.0–1.0) khớp raw fraction.
- [ ] Stat thresholds dùng đúng thang raw value.
- [ ] Time series query là Range và dùng histogram_quantile đúng classic buckets.
- [ ] Label `le` được giữ trong aggregation trước histogram_quantile.
- [ ] Time series unit seconds hoặc conversion milliseconds được áp đúng một lần.
- [ ] Table query là Instant, Format Table và Top N ở datasource.
- [ ] Table unit errors/s, không bị gọi nhầm là error percentage.
- [ ] Heatmap query dùng histogram bucket data, không dùng p95 scalar.
- [ ] Prometheus Format Heatmap được bật cho classic cumulative buckets.
- [ ] Heatmap bucket unit và color intensity được giải thích.
- [ ] Cả bốn panels dùng cùng environment/service và time range.
- [ ] Không có time override ngoài ý muốn.
- [ ] Query Inspector và Inspect Data đã được kiểm tra.
- [ ] Transformations không che lỗi query/data shape.
- [ ] No data và zero được phân biệt.
- [ ] Data links giữ đúng service, environment, time và trace context.
- [ ] Logs/Tempo drilldown hoạt động theo quyền Viewer.
- [ ] Đã thử positive/negative controls, All và time ranges khác nhau.
- [ ] Dashboard có title/description/units/thresholds rõ.
- [ ] Query/render performance phù hợp mục tiêu overview.
- [ ] Có owner và quy trình cập nhật dashboard.

## 23. Câu hỏi tự đánh giá và đáp án định hướng

**Câu hỏi 1 — Stat:** Vì sao error ratio 0.025 cần unit Percent (0.0–1.0) để hiển thị 2.5%?

**Câu hỏi 2 — No data:** Vì sao không nên ép Stat thành 0% khi tổng request rate không có dữ liệu?

**Câu hỏi 3 — Time series:** Vì sao phải giữ label `le` trong phép `sum by` trước `histogram_quantile`?

**Câu hỏi 4 — Table:** Query Top 10 route theo 5xx/s có đồng nghĩa Top 10 route theo error ratio không?

**Câu hỏi 5 — Heatmap:** Vì sao không thể dùng query p95 scalar làm dữ liệu Heatmap phân bố latency?

**Câu hỏi 6 — Prometheus format:** Format Heatmap làm gì với classic cumulative histogram buckets?

**Câu hỏi 7 — Query type:** Vì sao Stat/Table thường dùng Instant, còn Time series/Heatmap dùng Range?

**Câu hỏi 8 — Variables:** Khi variable hỗ trợ Multi-value/All, vì sao thường dùng regex matcher `=~`?

**Câu hỏi 9 — Cardinality:** Vì sao không nên dùng raw URL hoặc trace ID làm Prometheus labels?

**Câu hỏi 10 — Scope:** Nếu Table lọc prod nhưng Heatmap lọc staging, điều gì sai khi đọc dashboard?

**Câu hỏi 11 — Drilldown:** Vì sao không nên giả định Prometheus metric luôn có trace ID?

**Câu hỏi 12 — Nghiệm thu:** Ngoài screenshot, cần kiểm tra những gì để chứng minh dashboard đúng?

### 23.1. Đáp án định hướng

1. 0.025 là fraction; formatter 0–1 biểu diễn thành 2.5%.
2. Không có traffic/metric không đồng nghĩa traffic có nhưng không có lỗi; zero sẽ che mất missing telemetry.
3. `le` chứa upper bound của histogram bucket; bỏ label này thì không còn cấu trúc phân bố cần cho quantile.
4. Không. 5xx/s đo tốc độ lỗi tuyệt đối; error ratio cần chia cho tổng request rate cùng route.
5. P95 chỉ là một quantile mỗi timestamp; Heatmap cần nhiều buckets để mô tả phân bố.
6. Datasource chuyển cumulative buckets thành buckets thường và sắp xếp theo bucket boundary để Heatmap sử dụng.
7. Instant trả một sample/series tại evaluation time; Range trả nhiều điểm theo time range để vẽ xu hướng/phân bố.
8. Regex matcher có thể khớp một giá trị, nhiều giá trị hoặc All value như `.*`.
9. Raw URL/trace ID có cardinality rất cao, làm tăng series và chi phí storage/query.
10. Các panel không còn cùng scope; không thể so sánh chúng như bốn góc nhìn của một incident.
11. Trace ID thường nằm trong log/trace context; đưa vào metric labels gây cardinality cao và không phải metric instrumentation nào cũng cung cấp.
12. Kiểm tra query, Type/Format, data frames, units, thresholds, variable interpolation, time range, no-data behavior, links và Viewer permissions.

## 24. Tài liệu Grafana chính thức

Các trang tài liệu dưới đây mô tả các visualization và cách datasource Prometheus định dạng dữ liệu. Tên option có thể thay đổi theo Grafana version; hãy kiểm tra tài liệu đúng phiên bản đang triển khai.

- [Stat visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/stat/) — hiển thị một giá trị, reducer, thresholds và sparkline.
- [Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/) — biểu diễn giá trị theo timestamp.
- [Table visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/) — bảng hàng/cột, field styling và data links.
- [Heatmap visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/heatmap/) — histogram distribution theo thời gian và bucket settings.
- [Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/) — Type Instant/Range và Format Time series/Table/Heatmap.
- [Introduction to histograms and heatmaps](https://grafana.com/docs/grafana/latest/fundamentals/intro-histograms/) — histogram buckets, density và pre-bucketed data.
- [Configure data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/) — liên kết dashboard/panel và giữ context.
- [Configure standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/) — unit, display name và cách formatter ảnh hưởng trình bày.

## 25. Tổng kết: mỗi panel trả lời một câu hỏi, cả dashboard tạo thành một quy trình

Một dashboard vận hành hiệu quả phối hợp bốn visualization: **Stat** cho biết trạng thái hiện tại và mức độ vượt ngưỡng; **Time series** cho biết sự cố bắt đầu, tăng hoặc giảm khi nào; **Table** cho biết route/service nào cần ưu tiên điều tra; **Heatmap** cho biết hình dạng phân bố latency và tail behavior thay đổi ra sao.

Để chúng kể cùng một câu chuyện: dùng cùng datasource, variables và time range; chọn query type/format đúng với data shape; giữ đơn vị và thresholds đúng với raw values; aggregate ở datasource khi có thể và dùng transformations để hoàn thiện cách trình bày; kiểm tra query bằng Query Inspector và Inspect Data; tạo links sang Loki/Tempo để lấy bằng chứng nguyên nhân; nghiệm thu với dữ liệu đã biết và thử cả trường hợp No data.

**Ghi nhớ:** Stat, Time series, Table và Heatmap không phải bốn cách trang trí một query. Chúng là bốn công cụ trả lời bốn câu hỏi vận hành khác nhau. Khi dùng cùng một scope, cùng thời gian và cùng định nghĩa metric, chúng giúp người trực đi từ phát hiện bất thường đến xác định đối tượng, hiểu phân bố và mở đúng logs/traces để tìm nguyên nhân.
