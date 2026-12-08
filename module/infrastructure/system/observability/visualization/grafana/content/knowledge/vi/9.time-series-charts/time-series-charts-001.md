# Khi nào dùng Time series cho dữ liệu biến đổi theo thời gian trong Grafana?

## 1. Mục tiêu: chọn biểu đồ vì câu hỏi cần trục thời gian

**Time series** là kiểu trực quan hóa phù hợp khi muốn quan sát **một đại lượng số biến đổi theo thời gian**. Ví dụ: lưu lượng checkout có giảm sau triển khai không, tỷ lệ lỗi tăng từ phút nào, độ trễ p95 kéo dài bao lâu, hay dung lượng bộ nhớ có xu hướng tăng trong nhiều giờ? Time series đặt **thời gian trên trục ngang** và **giá trị đo trên trục dọc**, nhờ đó thể hiện xu hướng, đột biến, chu kỳ và những khoảng thiếu dữ liệu.

Trong chương **Biểu đồ thời gian** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`, người học thiết kế dashboard Grafana để truy vấn metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; kết hợp Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning nhằm phân tích sự cố hệ thống.

Sau bài học, người học có thể:

1. Xác định khi nào **Time series** phù hợp hơn **Stat**, **Table**, **Bar chart**, **Logs**, **State timeline** hoặc **Trace view**.
2. Xác minh dữ liệu có trường **timestamp**, giá trị **number** và định danh series đáng tin cậy.
3. Chọn biểu thức đúng cho counter, gauge và histogram thay vì chỉ vẽ metric thô.
4. Chọn Range/Instant, time range, step, unit, legend, trục, cách hiển thị điểm thiếu và ngưỡng.
5. Sử dụng Time series để nhận diện giai đoạn bất thường, rồi drilldown sang logs/traces mà không trộn nhầm ngữ nghĩa.

> **Nguyên tắc:** Dùng Time series khi **hình dạng biến đổi theo thời gian** giúp người xem đưa ra quyết định. Nếu chỉ cần một con số mới nhất, danh sách bản ghi hoặc đường đi của một request, kiểu hiển thị khác thường thích hợp hơn.

## 2. Cấu trúc dữ liệu nào phù hợp Time series?

Một điểm trong chuỗi thời gian phải có ít nhất:

- **Time (timestamp):** thời điểm mẫu được ghi nhận hoặc thời điểm query được đánh giá.
- **Value:** đại lượng số có đơn vị rõ ràng, ví dụ requests/s, seconds, bytes hoặc tỷ lệ 0–1.
- **Series identity:** tên metric, bộ nhãn hoặc tên field xác định đối tượng và đại lượng.

Giả sử truy vấn tính tốc độ request của hai dịch vụ:

| Time (UTC) | service | requests_per_second |
|---|---|---:|
| 03:00 | checkout | 110 |
| 03:01 | checkout | 118 |
| 03:02 | checkout | 123 |
| 03:03 | checkout | 79 |
| 03:00 | catalog | 82 |
| 03:01 | catalog | 84 |
| 03:02 | catalog | 80 |
| 03:03 | catalog | 81 |

Grafana có thể vẽ thành **hai series riêng**: checkout và catalog. Đường checkout cho thấy sự sụt giảm tại 03:03; một bảng chỉ có giá trị cuối (79 và 81 requests/s) không thể hiện được điều đó.

```mermaid
flowchart LR
    S[Ứng dụng / exporter / collector]
    D[(Prometheus hoặc nguồn số liệu)]
    Q[Query trong Explore/Panel<br/>lọc, tính toán, nhóm]
    F[Data frame<br/>Time, Value, nhãn]
    P[Time series<br/>xu hướng, spike, gap]
    S --> D --> Q --> F --> P
```

**Bảng có timestamp chưa chắc là numeric time series.** Danh sách log chứa `timestamp` và `message` là dữ liệu sự kiện; để biểu diễn “số log lỗi/giây”, cần **đếm/tính tốc độ theo thời gian**. Các spans trong một trace của Tempo có thời gian nhưng phù hợp **Trace view/waterfall** hơn là một đường đại diện p95 của toàn bộ dịch vụ.

### 2.1. Dạng long, wide và định danh series

Grafana dùng **data frame** với field có kiểu. Dữ liệu có thể dạng **long** (`Time, service, Value`) hoặc **wide** (`Time, checkout, catalog`). Khi chuyển qua transformations như Prepare time series, Labels to fields hoặc Convert field type (nếu plugin/phiên bản hỗ trợ), cần xác minh:

- `Time` đã được parse thành **field time**, không phải chuỗi trông giống ngày giờ.
- Giá trị là **number**, có cùng đơn vị trong từng series.
- Các nhãn phân biệt service/pod/route được giữ đúng, không gộp nhầm hai đối tượng.
- Các timestamp không khớp nhau hoặc bị thiếu được xử lý có chủ đích.
- Không suy diễn lịch sử từ bảng chỉ có **một snapshot**.

Nếu nguồn chỉ có `service=checkout, cpu=0.8` tại thời điểm hiện tại và không lưu lịch sử, đổi visualization sang Time series **không tạo được biểu đồ CPU 24 giờ**.

## 3. Ma trận lựa chọn Time series và panel thay thế

| Câu hỏi vận hành | Dạng hiển thị phù hợp | Lý do |
|---|---|---|
| “Traffic checkout giảm lúc nào sau deploy?” | **Time series** | Cần thấy đường biến động trước/sau mốc |
| “Tỷ lệ lỗi 5xx tăng bao lâu rồi hồi phục?” | **Time series** | Cần xu hướng và thời gian xảy ra spike |
| “p95 latency thay đổi thế nào trong sáu giờ?” | **Time series** | Cần theo dõi phân vị theo các cửa sổ |
| “Bộ nhớ tăng đều suốt một ngày?” | **Time series** | Gauge có lịch sử thể hiện xu hướng |
| “Hiện có bao nhiêu pod Ready?” | **Stat**; Time series nếu quan tâm lịch sử | Con số mới nhất và diễn biến là hai câu hỏi |
| “Top 10 service theo requests/s tại thời điểm này?” | **Table hoặc Bar chart** | Tập trung so sánh đối tượng, không phải trục thời gian |
| “Những bản ghi log ERROR mới nhất?” | **Logs hoặc Table** | Cần nội dung từng sự kiện |
| “Pod chuyển Pending → Running khi nào?” | **State timeline** | Trạng thái rời rạc, không phải giá trị số liên tục |
| “Request cụ thể chậm ở span nào?” | **Tempo Trace view** | Cần cây span và waterfall |
| “Tổng log lỗi theo bucket mỗi phút?” | **Time series dạng bars** hoặc Bar chart theo thời gian | Cần giá trị số đã được đếm theo bucket |

**Cách tự hỏi:** Nếu bỏ trục thời gian mà người trực **mất một thông tin quan trọng**, Time series có thể là lựa chọn đúng. Nếu thời gian chỉ là metadata của bản ghi (ví dụ một log event có message), hãy ưu tiên hiển thị bản ghi.

### 3.1. Những mẫu hình được Time series thể hiện tốt

**Xu hướng:** queue depth tăng dần khi worker xử lý chậm; RAM tăng đều sau nhiều giờ.

**Đột biến:** HTTP 5xx tăng ngay sau deploy hoặc p95 latency xuất hiện spike.

**Chu kỳ:** traffic theo giờ cao điểm, công việc batch theo lịch.

**Thời gian phục hồi:** nhìn được từ lúc bất thường bắt đầu, đạt đỉnh đến khi trở lại mức nền.

**Khoảng trống telemetry:** series mất điểm vì scrape/ingest gián đoạn, có thể là tín hiệu cần xử lý.

**Tương quan:** nhiều đường cùng thay đổi gần một thời điểm, tạo giả thuyết điều tra. **Tương quan thời gian không chứng minh quan hệ nhân quả.**

## 4. Xử lý đúng loại metric trước khi vẽ

Time series chỉ vẽ **giá trị query trả về**. Query có thể chạy thành công mà vẫn đo sai ý nghĩa nghiệp vụ.

| Kiểu dữ liệu | Ý nghĩa | Query thường dùng | Không nên làm |
|---|---|---|---|
| **Counter** | Tổng số tích lũy, có thể reset khi restart | `rate()` cho tốc độ/giây, `increase()` cho mức tăng trong cửa sổ | Gọi tổng counter thô là `requests/s` |
| **Gauge** | Giá trị hiện thời, có thể tăng/giảm | Vẽ trực tiếp, hoặc `avg_over_time`/`max_over_time` | Coi gauge cũ là số mới nhất; lấy rate cho mọi gauge |
| **Classic histogram** | Các bucket tích lũy `_bucket` với nhãn `le` | `histogram_quantile` trên rate bucket | Trung bình p95 của nhiều pod rồi gọi là p95 toàn dịch vụ |
| **Native histogram** | Histogram dạng native, nếu backend hỗ trợ | Biểu thức đúng kiểu dữ liệu và phiên bản | Áp công thức classic cho metric không có bucket series |
| **Summary** | Sum/count và có thể quantiles tại client | Rate sum/count cho trung bình khi hợp lệ | Gộp/trung bình quantile của instance để ra quantile chung |

### 4.1. Throughput: từ counter đến requests/s

Giả sử ứng dụng instrument counter `http_requests_total` với labels `service`, `environment`:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[$__rate_interval]
  )
)
```

Kết quả là **requests/second** được ước lượng trong một cửa sổ trượt, phù hợp **Time series**. Phải chạy `rate()` **trước** `sum()` để xử lý counter resets ở từng series trước khi tổng hợp. `$__rate_interval` do Grafana xác định theo bối cảnh query Prometheus và cấu hình scrape/resolution; kiểm tra mục tiêu thống kê và khoảng scrape thực tế trước khi dựa vào kết quả.

Nếu chỉ vẽ:

```promql
sum(
  http_requests_total{service="checkout",environment="prod"}
)
```

ta đang vẽ **tổng tích lũy của những instance hiện có**, không phải tốc độ; số có thể giảm vì counter reset hoặc tập instance thay đổi. Đồ thị tăng dần không chứng minh lưu lượng đang tăng.

### 4.2. Tỷ lệ HTTP 5xx: kết hợp tử và mẫu tương thích

```promql
sum(
  rate(http_requests_total{
    service="checkout", environment="prod", status=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[$__rate_interval])
)
```

Kết quả là **tỷ số** trong khoảng 0–1 khi tử số là tập con của mẫu số và dữ liệu hợp lệ; ví dụ `0.025` tương đương **2,5%**. Trong Grafana chọn unit **Percent (0.0–1.0)**. Nếu biểu thức đã nhân với 100, chọn **Percent (0–100)**; tránh đổi hai lần.

Giới hạn của chỉ số:

- Cần cùng population (cùng HTTP instrumentation, environment, thời gian và nhãn phù hợp).
- Không tự bao phủ request lỗi trước khi đến HTTP server, như lỗi ở ingress nếu không đo ở đó.
- Tổng traffic bằng 0, series thiếu hoặc scrape gián đoạn có thể làm query không trả giá trị hữu ích.
- **No data không đồng nghĩa 0% lỗi.**

### 4.3. Độ trễ p95: classic histogram

Nếu có metric classic histogram `http_request_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout", environment="prod"
      }[$__rate_interval]
    )
  )
)
```

Đơn vị đầu ra là **giây**. Đây là **ước lượng p95 trong cửa sổ** từ histogram buckets; nó không phải thời lượng lớn nhất hoặc duration của một request cá biệt. Muốn chia theo route có thể giữ nhãn trong phép tổng hợp `sum by (le, route)` nếu bucket tương thích. **Không lấy trung bình các p95 riêng từng pod rồi gọi là p95 toàn dịch vụ.**

### 4.4. Gauge: độ sâu hàng đợi và mức sử dụng

Giả sử `checkout_queue_depth` là gauge đếm số mục đang chờ trên các shard:

```promql
sum(
  checkout_queue_depth{service="checkout",environment="prod"}
)
```

Kết quả là **items tại mỗi thời điểm đánh giá**, hợp lý nếu các shard độc lập, không đếm trùng công việc. Vẽ Time series để xem hàng đợi tích tụ; dùng Stat khi chỉ cần con số gần nhất. Không đổi tên kết quả thành `items/s`.

Với `rate(container_cpu_usage_seconds_total[5m])`, đầu ra là **CPU cores**, vì CPU-seconds/second. Một kết quả `0.8` không tự là **80% CPU**; cần xác định mẫu số năng lực/quota thích hợp trước khi tính phần trăm.

## 5. Prometheus Range và Instant: cùng công thức, câu hỏi khác

| Query type | Cách đánh giá | Hiển thị thường phù hợp |
|---|---|---|
| **Range** | Đánh giá cùng biểu thức ở nhiều mốc giữa From/To với step | Time series để xem lịch sử |
| **Instant** | Đánh giá biểu thức một lần tại evaluation time | Stat/Table để so giá trị tại một thời điểm |

Một Instant query chứa `rate(counter[5m])` **vẫn dùng mẫu counter trong 5 phút** để tính, nhưng chỉ đánh giá một lần. Range query đánh giá ở nhiều mốc; mỗi điểm có thể phụ thuộc các mẫu **trước mốc đó** chứ không phải quan sát độc lập tại một mili giây.

Đổi visualization từ Stat sang Time series **không tự tạo lịch sử** nếu query chỉ trả snapshot; cần dùng Range query cùng backend có lưu mẫu lịch sử.

## 6. Ba lớp thời gian: From/To, step và cửa sổ tính

1. **Dashboard/Explore time range:** khoảng như `now-1h → now` hoặc mốc tuyệt đối `09:00–10:00`.
2. **Query step/resolution:** khoảng cách giữa các mốc đánh giá, chịu ảnh hưởng max data points, min interval, chiều rộng panel và tùy chọn query.
3. **Cửa sổ tính toán:** ví dụ `rate(counter[5m])` nhìn lại 5 phút ở mỗi timestamp.

```mermaid
flowchart LR
    R[Dashboard range<br/>09:00–10:00]
    S[Step<br/>ví dụ 30 giây]
    W[Cửa sổ thống kê<br/>rate 5 phút]
    O[Time series<br/>các điểm kết quả]
    R --> S --> W --> O
```

**Time range dài hơn có thể làm mất chi tiết.** Khi xem 30 ngày, số điểm được giới hạn, backend có thể downsample và một spike 20 giây bị làm mờ. Thu hẹp bằng **absolute time range** quanh sự cố, kiểm tra step và dữ liệu gốc trong Explore trước khi kết luận spike không tồn tại.

**Auto-refresh không phải scrape interval.** Refresh 5 giây không khiến Prometheus scrape 5 giây nếu scrape interval của target là 15 giây. Truy vấn quá dày có thể tăng tải mà không thêm dữ liệu. Log/traces còn có ingest delay nên không mặc định dữ liệu sát `now` đã đầy đủ.

### Chọn thời gian theo mục đích

- **Relative** như `now-1h → now`: giám sát hiện tại, cửa sổ dịch chuyển khi refresh.
- **Absolute** như 09:50–10:20 ngày 08/12/2026 theo `Asia/Ho_Chi_Minh`: tái hiện sự cố và đối chiếu nguồn khác.

Ở UTC+07:00, **10:05 ngày 08/12/2026** là **03:05 UTC** cùng ngày. Timezone trên dashboard có thể làm thay đổi cách hiển thị giờ mà không đổi timestamp thực; nếu đồng hồ ứng dụng hoặc collector sai, cần sửa ở nguồn.

## 7. Chọn lines, points, bars, legend và trục

Grafana Time series có thể dùng đường, điểm hoặc thanh tùy cấu hình và phiên bản. Mỗi tùy chọn cần phản ánh tính chất đại lượng.

| Tùy chọn | Khi hữu ích | Cảnh báo |
|---|---|---|
| **Lines** | Xu hướng của số đo được lấy mẫu lặp lại | Đường nối không chứng minh đã đo liên tục giữa hai mẫu |
| **Points** | Dữ liệu thưa hoặc cần thấy sample thực | Quá nhiều điểm có thể làm biểu đồ khó đọc |
| **Bars trong Time series** | Số sự kiện theo bucket thời gian | Nêu rõ bucket; không nhầm count/bucket với rate/s |
| **Fill opacity** | Nhấn mạnh mức độ hoặc vùng dưới đường | Tô đậm có thể che series và khoảng trống |
| **Stacking** | Các thành phần **có thể cộng được**, ví dụ req/s theo route | Không stack p95, tỷ lệ độc lập hoặc đại lượng khác đơn vị |
| **Legend** | Phân biệt series và số Last/Min/Max/Mean | Last không phải Mean; phép thống kê phụ thuộc vùng đang xem |
| **Tooltip** | Đọc timestamp và giá trị từng series | Series khác step có thể không có sample tại cùng mốc |
| **Thresholds** | Đối chiếu SLO hoặc giới hạn có căn cứ | Ngưỡng cần unit và định nghĩa đúng, không tự xác định root cause |
| **Y-axis scale** | Linear thông thường, log khi có lý do rõ | Log không biểu diễn 0/giá trị âm như linear |
| **Field overrides** | Định dạng riêng cho series/field | Đừng làm các đường khác unit trông có vẻ so sánh trực tiếp được |

### 7.1. Vì sao không stack tùy tiện?

Ba series **requests/s theo route** cùng điểm đo và không đếm trùng có thể cộng để ra throughput tổng. Nhưng **ba p95 latency** không thể cộng thành p95 chung; tương tự stack các tỷ lệ % có mẫu số khác nhau thường không có nghĩa. Không dùng stacking chỉ để tạo đồ thị đẹp.

### 7.2. Khi có nhiều đơn vị

`requests/s`, `error_ratio (%)` và `p95 seconds` là ba đại lượng khác nhau. Đưa lên cùng một trục y dễ bóp méo. Có thể dùng hai trục khi cần và có nhãn/unit rõ ràng, nhưng **tách ba Time series panel đồng bộ time range** thường dễ đọc hơn và tránh ngụy tương quan.

| Giá trị query | Unit đúng gợi ý | Lỗi diễn giải cần tránh |
|---|---|---|
| `rate(http_requests_total[5m])` | requests/s | Gọi là số request của đúng 5 phút |
| `increase(http_requests_total[5m])` | requests trong cửa sổ | Gọi là requests/s |
| `0.025` từ lỗi/tổng requests | Percent (0–1) → 2,5% | Chọn Percent 0–100 rồi thấy 0,025% |
| `0.250` từ metric `_seconds` | seconds (tương đương 250 ms) | Chuyển đơn vị hai lần |
| `rate(container_cpu_usage_seconds_total[5m])=0.8` | CPU cores | Gọi là 80% khi chưa biết mẫu số |
| `queue_depth=40` | items | Gọi là 40 jobs/s |

## 8. No data, null và khoảng trống trên đường

Một đường liên tục có thể tạo cảm giác backend quan sát không gián đoạn, dù thực tế mỗi series có thể thiếu sample vì target ngừng scrape, restart, đổi nhãn, query ngoài retention hoặc pipeline ingest lỗi.

**Phải phân biệt:**

- **0:** query thực sự tính ra số không theo đại lượng đang đo.
- **Null/gap:** thiếu giá trị hợp lệ ở một đoạn thời gian.
- **No data/series vắng mặt:** query không trả series khớp ở phạm vi đang xem.

**Không tự coi No data là hệ thống khỏe.** Nếu `checkout` ngừng scrape thì tỷ lệ lỗi 5xx biến mất không chứng minh lỗi bằng 0. Tránh dùng `or vector(0)` hoặc transform thay null thành 0 chỉ để panel “đẹp” khi điều đó che sự cố telemetry.

Tùy phiên bản, Time series có các lựa chọn như **Connect null values** và kiểu hiển thị điểm. Nếu scrape gap có ý nghĩa vận hành, **giữ khoảng trống** thường trung thực hơn nối đường. Nếu quyết định nối hoặc nội suy, phải có lý do phù hợp ngữ nghĩa phép đo, đồng thời theo dõi độ tươi và sức khỏe pipeline.

## 9. Loki và Tempo: khi nào cần biến dữ liệu thành Time series?

### 9.1. Loki: từ log events đến numeric time series

Một truy vấn LogQL đơn giản trả **các dòng log**:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

Các bản ghi này phù hợp **Logs/Explore**. Nếu muốn quan sát **tần suất log chứa timeout theo thời gian**, dùng metric query:

```logql
sum(
  rate(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Đầu ra là **log lines/second**, phù hợp Time series. Nếu cần **số dòng log trong cửa sổ 5 phút**:

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Query thứ hai trả **lines/window**, không phải lines/s. **Không gọi hai chuỗi này là HTTP 5xx error ratio**, vì một request có thể tạo nhiều log hoặc không tạo log lỗi nào. Các tên nhãn trong selector chỉ minh họa, cần xác minh stream labels và tenant thật.

### 9.2. Tempo: traces thường cần waterfall, không phải đường tổng hợp

Một trace có spans với start time, duration và quan hệ parent–child; **Trace view** trả lời request cụ thể chậm ở span nào. Ví dụ tìm traces có resource attribute:

```traceql
{ resource.service.name = "checkout" }
```

Kết quả tìm traces **không tự đại diện cho p95 toàn dịch vụ**. Nếu pipeline có span metrics/metrics-generator (và xác định rõ sampling, điểm đo, mẫu số), metrics được sinh có thể lưu vào backend metrics để truy vấn Time series. Một trace rất chậm đơn lẻ vẫn có thể là outlier nằm ngoài p95.

### 9.3. Time series dẫn người vận hành vào drilldown

```mermaid
flowchart LR
    M[Prometheus Time series<br/>5xx / p95 tăng]
    L[Loki Logs / Explore<br/>cùng service và time range]
    T[Tempo Trace view<br/>theo trace_id]
    H[Giả thuyết nguyên nhân<br/>kiểm chứng thêm]
    M -->|Chọn giai đoạn bất thường| L
    L -->|Có trace_id| T
    T --> H
```

Data links, Loki derived fields và exemplars (khi được instrument và hỗ trợ) giúp chuyển từ metrics sang log/trace. Luôn truyền đúng **time range**, **service/environment** và **trace ID** nếu có; xem xét quyền truy vấn backend, tenant và retention. Liên kết giúp điều tra chứ không tự chứng minh quan hệ nhân quả.

## 10. Thực hành: dashboard checkout và sự cố lúc 10:05

**Bối cảnh giả định:** checkout instrument metric HTTP vào Prometheus, logs vào Loki và traces vào Tempo. Sau deploy, một số response 5xx tăng gần 10:05 giờ Việt Nam. Nhiệm vụ là thiết kế giao diện giúp nhận ra thời gian thay đổi rồi drilldown.

### 10.1. Đề xuất panel

| Panel | Nguồn / công thức | Visualization | Unit / mục tiêu |
|---|---|---|---|
| **Checkout throughput** | Prometheus `sum(rate(http_requests_total[...]))` | Time series | requests/s; xem traffic tăng/giảm |
| **Checkout 5xx ratio** | Prometheus `sum(rate(5xx))/sum(rate(all))` | Time series | Percent (0–1); xem tỷ lệ lỗi |
| **Checkout p95 latency** | Prometheus `histogram_quantile(...)` khi có classic histogram | Time series | seconds; xem phân vị độ trễ |
| **Checkout queue depth** | Gauge nếu ứng dụng có instrument | Time series | items; thấy hàng đợi tích tụ |
| **Recent error logs** | Loki log query theo service/time | Logs | Xem từng sự kiện, không gọi là requests/s |
| **Selected trace** | Tempo qua trace ID | Trace view | Xem spans của request cụ thể |

Không tạo panel queue nếu không có metric đúng; thiếu telemetry phải được xử lý ở ứng dụng/collector, không thể bổ sung lịch sử bằng transformations.

### 10.2. Các bước thao tác

1. **Kiểm tra Explore:** xác minh `http_requests_total` là counter, histogram latency có đúng nhãn, các label `service`/`status`/`environment` hiện diện.
2. **Viết Range query:** kiểm tra throughput, 5xx ratio, p95 và unit; chạy tử/mẫu của tỷ lệ lỗi riêng khi cần.
3. **Tạo Time series panel:** nhập query đã kiểm chứng, đặt tên và mô tả điểm đo, nguồn, population, cửa sổ và những giới hạn.
4. **Định dạng:** chọn unit, legend, line/point/bar; không stack tỷ lệ hoặc p95; kiểm tra axis và thresholds.
5. **Chọn thời gian:** giám sát bằng `Last 1 hour`; khi nhận ra spike 10:05 thì khóa absolute `09:50–10:20` theo timezone xác nhận.
6. **Kiểm tra gap:** so sánh panel với dữ liệu thô và tín hiệu `up`/scrape nếu một series mất điểm; không ép gap thành 0.
7. **Drilldown:** mở Loki logs cùng thời gian, tìm `trace_id` để mở Tempo; ghi nhận khi trace không có vì sampling/retention.
8. **Thử biến lọc:** tạo variable `service` nếu cần, với multi-value dùng regex matcher và kiểm tra nội suy `=~"${service:regex}"`; Loki có thể dùng nhãn khác Prometheus.
9. **Kiểm tra hiệu năng:** thử time range/refresh dự kiến, giới hạn số series và chọn resolution hợp lý.
10. **Quản trị:** lưu dashboard vào folder có quyền thích hợp; nếu dùng provisioning, quản lý cấu hình qua quy trình review/version control.

### 10.3. Tình huống mô phỏng

Trong cùng giai đoạn, throughput giảm từ **120** xuống **80 requests/s**, 5xx ratio tăng **0,2% → 3%**, p95 tăng **0,20 → 0,75 giây**. Ba Time series giúp thấy diễn biến và xác định **thời điểm nghi vấn**; chúng **không tự chứng minh** payment dependency là nguyên nhân. Để kết luận cần kiểm tra logs, traces, các dependency metrics, lịch deploy, trạng thái scrape và giả thuyết khác.

## 11. Chẩn đoán khi biểu đồ gây hiểu nhầm

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm chứng |
|---|---|---|
| Counter tăng rồi giảm đột ngột | Reset hoặc thay đổi tập instance | Dùng `rate()/increase()` cho mục tiêu phù hợp |
| CPU 0,8 hiển thị thành 0,8% | CPU cores bị gắn unit % | Tìm quota/capacity và tính mẫu số chính xác |
| Tỷ lệ lỗi hiển thị 250% | Sai unit, tử/mẫu không tương thích hoặc nhân 100 sai | Chạy từng query trong Explore, kiểm tra Percent 0–1/0–100 |
| p95 thấp hơn duration của một trace chậm | Outlier, sampling, bucket hoặc phép tổng hợp | Kiểm tra classic histogram, population, trace riêng |
| Time series chỉ hiện một điểm | Query Instant, time range quá hẹp hoặc thiếu lịch sử | Kiểm tra Range query, retention và time field |
| Series biến mất nhưng người xem nghĩ là 0 | Scrape/ingest lỗi hoặc panel che gap | Để lộ gaps, kiểm tra nguồn và độ tươi |
| Quá nhiều series không nhìn được | Grouping/labels có cardinality cao | Tổng hợp hợp lý, dùng nhiều panel hoặc bảng |
| Spike nhỏ biến mất khi xem 30 ngày | Step lớn, max data points, downsampling | Zoom absolute, xem resolution và retention |
| Stacking p95 cho giá trị vô nghĩa | Các phân vị không cộng được | Không stack, tính phân vị từ phân phối |
| Log query không thể hiện đường số | Kết quả là log events | Dùng Logs panel hoặc LogQL metric query |
| Đồng nghiệp mở dashboard bị 403 | Quyền Grafana/backend/tenant khác | Kiểm tra chính sách quyền, không nhúng token vào URL |

### Checklist trước khi phê duyệt

- [ ] Câu hỏi thực sự cần **biến đổi theo thời gian**, không chỉ snapshot?
- [ ] Có trường time, giá trị number và series identity rõ?
- [ ] Metric/label và query đã kiểm chứng trong Explore?
- [ ] Counter, gauge, histogram, unit và aggregation được xử lý đúng?
- [ ] Range/Instant, dashboard time range, rate window, step và refresh rõ ràng?
- [ ] Legend, axis, thresholds và stacking không đánh lừa người đọc?
- [ ] Gap/No data không bị ngụy trang thành 0?
- [ ] Có cách truy vết đến logs/traces hoặc runbook ở thời điểm bất thường?
- [ ] Chi phí query, quyền backend và provisioning đã được xem xét?

## 12. Bài tự luyện

**Bài 1 — Chọn visualization.** Có bốn nhu cầu: (a) xem xu hướng p95 trong 6 giờ; (b) xem 20 log ERROR gần nhất; (c) top 10 service theo throughput hiện tại; (d) mở cây span của một request chậm. Hãy chọn Time series, Logs, Table/Bar, Trace view phù hợp và giải thích.

**Bài 2 — Query và đơn vị.** Cho counter `http_requests_total{service="checkout",status="500"}`. Viết query tốc độ status 500 requests/s. Muốn tính **tỷ lệ toàn bộ 5xx**, cần thêm tử/mẫu nào và dùng unit gì trong Grafana? Phân biệt `status="500"` với `status=~"5.."`.

**Bài 3 — Đọc spike.** Throughput giảm, 5xx ratio tăng, một trace chậm 8 giây. Hãy nêu ba giả thuyết cần kiểm chứng từ metrics/logs/traces. Vì sao một trace chậm không tự chứng minh p95 toàn hệ thống đã tăng?

**Bài 4 — Null/No data.** Sau restart, Time series lỗi biến mất 2 phút; Stat vẫn hiện giá trị gần nhất. Có được báo dịch vụ đã hồi phục? Cần xem sample timestamp, trạng thái scrape và cách Stat reduce như thế nào?

**Bài 5 — Trục và stacking.** Ba đường mang đơn vị requests/s, %, seconds. Có nên đặt chung một trục y và stack không? Đề xuất cách đặt panel rõ nghĩa, cùng time range, đủ legend để so sánh giai đoạn sự cố.

**Gợi ý đối chiếu:** Time series dành cho dữ liệu số theo timestamp; `rate()` biến counter thành tốc độ; 5xx ratio có cùng population ở tử và mẫu; một trace đơn lẻ không đại diện cho phân vị; logs cần metric query nếu muốn đường số; gap không đồng nghĩa 0; series khác đơn vị thường nên tách panel.

## 13. Ghi nhớ

**Time series phù hợp khi người xem cần biết một đại lượng số biến đổi ra sao theo thời gian:** xu hướng, đột biến, chu kỳ, phục hồi và sự thiếu telemetry. Độ tin cậy của đường biểu diễn phụ thuộc timestamp, metric type, unit, labels, phép tổng hợp, Range query, time range và step. Prometheus thường cung cấp numeric time series; Loki có thể tạo numeric series qua metric query từ log; Tempo phù hợp xem trace cụ thể hoặc góp dữ liệu cho metrics khi pipeline hỗ trợ. **Chọn Time series theo câu hỏi vận hành, không theo thói quen**, rồi dùng Explore, logs và traces để kiểm chứng bất thường trong cùng bối cảnh thời gian.
