# Giữ đơn vị, quy ước màu và nhãn nhất quán

Một dashboard Grafana có thể truy vấn đúng Prometheus, Loki và Tempo mà vẫn dẫn người đọc đến kết luận sai nếu các panel không dùng cùng đơn vị, màu hoặc cách đặt tên. Ví dụ, một panel ghi **Latency (ms)** nhưng giá trị trả về là seconds; một panel hiển thị lỗi màu xanh vì cấu hình tự động chọn bảng màu; hoặc hai series mang nhãn “Total” nhưng một series là số request và series còn lại là tỷ lệ lỗi. Các lỗi trình bày này làm giảm tốc độ phát hiện và phân tích sự cố, đặc biệt khi nhiều người chuyển qua lại giữa dashboard tổng quan, dashboard chẩn đoán và Grafana Explore.

Bài học thuộc chương **Thiết kế giao diện** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Phạm vi module là thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trọng tâm ở đây là thiết lập một **quy ước thiết kế có thể kiểm chứng** cho **đơn vị, màu sắc và nhãn**, để mỗi panel truyền đạt đúng ý nghĩa dữ liệu và các dashboard được đọc nhất quán.

> **Nguyên tắc cốt lõi:** Đơn vị mô tả đại lượng; nhãn mô tả **đối tượng và phép đo**; màu cho biết **ý nghĩa hoặc trạng thái theo một quy ước đã công bố**. Không để màu, legend hoặc tên panel tự động thay thế định nghĩa metric. **Đổi unit trong Grafana thường chỉ thay đổi cách hiển thị, không sửa phép tính sai ở nguồn truy vấn.**

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt giá trị thô, đơn vị dữ liệu, đơn vị hiển thị, scale và format.
2. Chọn unit đúng cho tỷ lệ, phần trăm, giây/millisecond, byte, byte/s, request/s và số lượng.
3. Nhận biết lỗi thường gặp khi chuyển đổi rate, percent, throughput và histogram latency.
4. Thiết kế một bảng **quy ước màu theo ngữ nghĩa** cho các dashboard ứng dụng và hạ tầng.
5. Sử dụng **Thresholds, Value mappings, Color scheme và Field overrides** trong Grafana một cách nhất quán.
6. Không dùng màu sắc làm kênh duy nhất để phân biệt tình trạng; bảo đảm khả năng đọc khi mù màu, in đen trắng hoặc màn hình có tương phản thấp.
7. Đặt tên panel, field, series, legend, axes và variables theo một glossary chung.
8. Phân biệt **0**, **No data**, **Error**, **Unknown** và **Stale** khi dùng Stat/Gauge/Table.
9. Áp dụng nguyên tắc thống nhất cho Time series, Stat, Table, Bar gauge, State timeline và logs/traces.
10. Kiểm thử quy ước trong Query inspector, Inspect Data, Explore và dashboard đã lưu.
11. Tránh làm sai nghĩa dữ liệu bằng transformations hoặc unit overrides.
12. Xây dựng checklist đánh giá giao diện trước khi chia sẻ hoặc provisioning dashboard.

## 2. Ba lớp cần phân biệt: dữ liệu, trình bày và ý nghĩa

Trong Grafana, một panel kết hợp **query result**, **field configuration** và **visualization**.

~~~mermaid
flowchart LR
    S["Nguồn<br/>Prometheus / Loki / Tempo"] --> Q["Query<br/>đại lượng và phép tính"]
    Q --> D["Data frame<br/>field names, labels, values"]
    D --> F["Field options<br/>unit, decimals, mappings"]
    F --> V["Visualization<br/>color, legend, axis"]
    V --> R["Người đọc<br/>diễn giải trạng thái"]
~~~

Ví dụ service checkout có 200 request lỗi trên 10.000 request trong 5 phút.

- **Giá trị toán học** của tỷ lệ lỗi: 200/10.000 = **0,02**.
- **Đơn vị bản chất**: tỷ lệ vô thứ nguyên (fraction).
- **Hiển thị mong muốn**: **2%**.
- **Ngữ nghĩa vận hành**: tỷ lệ lỗi 2% có nghiêm trọng hay không phụ thuộc SLO và tải thực tế.
- **Màu**: chỉ được gán sau khi định nghĩa ngưỡng và chiều “tốt/xấu”.

Nếu query trả 0,02 nhưng panel chọn đơn vị Percentage (0–100), màn hình có thể hiển thị **0,02%**, thấp hơn thực tế 100 lần. Nếu query đã nhân 100, việc lại chọn Percentage (0–1) có thể làm số bị phóng đại 100 lần.

### 2.1. Một quy ước phải theo đại lượng, không theo panel

Các dashboard cùng diễn giải HTTP error ratio phải có cùng cách đặt tên, unit và hướng ngưỡng, dù một dashboard dùng Stat và dashboard khác dùng Time series. Không thiết kế unit riêng cho từng panel tùy cảm hứng.

### 2.2. Không đồng nhất “đẹp” với “dễ hiểu”

Nhiều màu, nhiều chữ số thập phân hoặc nhiều legend không đồng nghĩa cung cấp thêm thông tin. Một giao diện tốt giúp trả lời nhanh:
- Đại lượng này là gì?
- Phạm vi và thời gian tính toán?
- Đơn vị nào?
- Giá trị hiện tại có thể tin được không?
- Trạng thái so với ngưỡng đã định nghĩa?
- Cần click vào đâu để điều tra?

## 3. Lập từ điển đại lượng trước khi chọn unit

Trước khi tạo panels, nhóm vận hành nên có một **measurement dictionary**. Mỗi đại lượng có tên, công thức, đơn vị nguồn, đơn vị hiển thị, chiều tốt/xấu và chú thích.

| Đại lượng | Ví dụ truy vấn | Đơn vị nguồn | Unit hiển thị | Diễn giải |
|---|---|---|---|---|
| Request rate | `rate(http_requests_total[5m])` | requests/s | req/s | Tốc độ request |
| Error ratio | `errors / total` | 0–1 | Percent (0.0–1.0) | Tỷ lệ request lỗi |
| p95 latency | `histogram_quantile(...)` | seconds | seconds/ms theo format | Phân vị 95 thời lượng |
| CPU usage ratio | CPU busy / CPU capacity | 0–1 | Percent (0.0–1.0) | Mức sử dụng tài nguyên |
| Memory bytes | Working set | bytes | bytes (IEC nếu phù hợp) | Dung lượng |
| Network throughput | `rate(bytes_total[5m])` | bytes/s | bytes/s | Tốc độ truyền dữ liệu |
| Queue depth | Gauge | messages | Count | Số công việc đang chờ |
| Queue oldest age | Gauge | seconds | Duration | Tuổi công việc cũ nhất |
| Loki log rate | `rate(log-range[5m])` | entries/s | logs/s | Tần suất log entries |
| Trace duration | Tempo span duration | duration | ms/s | Thời gian operation |

**Lưu ý:** Một số tên metric trong bảng chỉ minh họa. Đơn vị thực tế phải được xác minh từ documentation/instrumentation của metric đang truy vấn.

### 3.1. Thuật ngữ không được trộn lẫn

- **Request count:** số request trong một cửa sổ.
- **Request rate:** request mỗi giây.
- **Error count:** số lỗi, theo định nghĩa error event.
- **Error ratio:** số lỗi / số quan sát đủ điều kiện.
- **Error percentage:** error ratio nhân 100.
- **Latency:** thời lượng.
- **Duration percentile:** phân vị của tập thời lượng.
- **Availability:** tỷ lệ hoặc phần trăm thành công theo contract.

“Traffic”, “Errors” và “Performance” là những nhóm chủ đề hữu ích nhưng không thay thế tên đại lượng cụ thể.

## 4. Quy tắc chọn unit trong Grafana

Grafana có thể chọn **Standard options → Unit** theo field. Tên và vị trí control thay đổi theo phiên bản nhưng nguyên tắc tương tự.

### 4.1. Các loại unit

| Loại dữ liệu | Ví dụ giá trị | Cách trình bày gợi ý |
|---|---:|---|
| Số lượng | 1250 | 1.25k messages hoặc Count, tùy ngữ cảnh |
| Fraction 0–1 | 0.025 | 2.5% với Percent (0.0–1.0) |
| Percentage 0–100 | 2.5 | 2.5% với Percent (0–100) |
| Duration seconds | 0.42 | 420 ms hoặc 0.42 s |
| Milliseconds | 420 | 420 ms |
| Bytes | 1048576 | 1 MiB nếu dùng IEC |
| Bytes per second | 1048576 | 1 MiB/s |
| Bits per second | 8000000 | 8 Mb/s nếu dùng SI |
| Temperature | 45 | 45 °C nếu đo nhiệt độ |
| Epoch seconds | Unix timestamp | Cần chuyển đúng kiểu/format thời gian |

### 4.2. Unit chỉ thay đổi hiển thị, không thay thế phép tính

Nếu metric trả duration bằng **seconds**, đừng chỉ đổi nhãn panel thành “ms”. Chọn format Duration/seconds thích hợp để Grafana tự trình bày, hoặc **nhân query với 1000** rồi dùng unit milliseconds. Không làm cả hai một cách thiếu kiểm soát.

### 4.3. Tự động đổi prefix

Grafana có thể tự chọn ms, s, KiB, MiB, k hoặc M tùy loại unit và giá trị. Điều này có lợi cho khả năng đọc nhưng cũng có thể gây so sánh khó nếu hai panels chuyển prefix khác nhau. Với các panels được so sánh trực tiếp, cố định unit hoặc ghi rõ trong axis/tooltip nếu cần.

### 4.4. Chọn số chữ số thập phân

- Message count: thường 0 chữ số thập phân nếu là gauge đếm nguyên.
- Request rate: có thể 1–2 chữ số tùy lưu lượng.
- Error ratio: mức chính xác đủ thấy thay đổi quan trọng; không ngụy tạo độ chính xác.
- Latency: giữ ít chữ số khi hiển thị ms; tăng khi giá trị rất nhỏ.
- Timestamp: dùng datetime format phù hợp, không hiển thị epoch number như count.

**Rate và `increase()` có thể là số thập phân** do nội suy/extrapolation; không mặc định chúng là count nguyên chỉ vì metric gốc là counter.

## 5. Percent: tránh sai hệ số 100

Đây là lỗi cần kiểm tra đầu tiên khi thấy dashboard có tỷ lệ vô lý.

### 5.1. Query trả fraction 0–1

Ví dụ PromQL:

~~~promql
sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Nếu result = 0.025, đó là **2.5%**. Trong Grafana chọn unit **Percent (0.0–1.0)** hoặc lựa chọn tương đương.

### 5.2. Query trả percentage 0–100

~~~promql
100 *
sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Nếu result = 2.5, chọn **Percent (0–100)**.

### 5.3. Hai cách hợp lệ, nhưng không được trộn

| Query result | Grafana unit | Hiển thị đúng |
|---:|---|---|
| 0.025 | Percent (0.0–1.0) | 2.5% |
| 2.5 | Percent (0–100) | 2.5% |
| 0.025 | Percent (0–100) | 0.025% — sai nghĩa mong muốn |
| 2.5 | Percent (0.0–1.0) | 250% — sai nghĩa mong muốn |

Nếu dùng thresholds, chúng cũng phải ở **thang giá trị thô mà field nhận được**. Với fraction, threshold 5% là **0.05**; với percentage, threshold đó là **5**.

### 5.4. Mẫu số bằng 0

Nếu không có traffic, tỷ lệ lỗi có thể không xác định hoặc No data. Không ép nó thành 0% rồi tô xanh để kết luận hệ thống khỏe. Hiển thị trạng thái “Không có lưu lượng” hoặc “Chưa đủ dữ liệu” khi có bằng chứng phù hợp.

## 6. Đơn vị thời gian: seconds, milliseconds và microseconds

### 6.1. Prometheus histogram latency

Histogram được instrument bằng seconds có thể truy vấn:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{env="prod"}[5m])
  )
)
~~~

Kết quả của `histogram_quantile` theo **seconds**, vì bucket boundaries `le` được định nghĩa bằng seconds. Chọn duration unit phù hợp.

### 6.2. Chuyển rõ ràng sang milliseconds

~~~promql
1000 *
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{env="prod"}[5m])
  )
)
~~~

Query này trả milliseconds; panel có thể dùng unit milliseconds. Ghi chú trong panel description khi query chủ động nhân 1000.

### 6.3. Tempo span duration và Loki numeric field

- Tempo span duration thường là khoảng thời gian; kiểm tra đơn vị khi backend/plugin trả về table/metrics.
- Loki có thể chứa field JSON `duration_ms`; dùng `unwrap duration_ms` để tính trung bình hoặc phân vị sẽ trả giá trị cùng đơn vị ms nếu không có chuyển đổi.
- SQL source có thể trả duration bằng milliseconds, microseconds hoặc timestamp difference; phải kiểm tra phép tính SQL.

Không đặt chung ba chuỗi có đơn vị khác nhau trên cùng trục mà chưa chuẩn hóa.

### 6.4. Timezone khác duration

Timezone ảnh hưởng cách hiển thị timestamp, **không** nhân/chia duration. 500 ms vẫn là 500 ms dù dashboard hiển thị UTC hay Asia/Ho_Chi_Minh. Đừng áp dụng timezone offset vào duration.

## 7. Throughput, byte và bit: tránh sai hệ số 8 và 1024

### 7.1. Byte/s từ counter

~~~promql
sum by (service) (
  rate(app_network_transmit_bytes_total{env="prod"}[5m])
)
~~~

Nếu metric là bytes counter, `rate` tạo giá trị **bytes/second**. Chọn unit bytes/s phù hợp.

### 7.2. Bit/s phải chuyển đổi

Nếu muốn hiển thị bits/second:

~~~promql
8 *
sum by (service) (
  rate(app_network_transmit_bytes_total{env="prod"}[5m])
)
~~~

Chọn bit/s. Không chọn bit/s cho giá trị bytes/s mà không nhân 8 hoặc dùng conversion được định nghĩa rõ.

### 7.3. SI và IEC

| Prefix | Hệ thập phân SI | Hệ nhị phân IEC |
|---|---:|---:|
| kilo / kibi | 1 kB = 1,000 B | 1 KiB = 1,024 B |
| mega / mebi | 1 MB = 1,000,000 B | 1 MiB = 1,048,576 B |
| giga / gibi | 1 GB = 1,000,000,000 B | 1 GiB = 1,073,741,824 B |

Dung lượng RAM, filesystem và object size có thể được trình bày theo SI hoặc IEC tùy team. Chọn quy ước và ghi rõ; không đặt “MB” trên panel khi unit đang tự chuyển thành MiB.

### 7.4. Log volume không phải request rate

Loki:

~~~logql
sum by (service) (
  bytes_rate({env="prod", service="checkout"}[5m])
)
~~~

Đây là **byte log/giây**, không phải bytes response/giây hoặc request/giây. Dùng panel title “Log ingestion volume” hoặc “Loki log bytes/s” thay vì “Traffic”.

## 8. Count, rate, rolling count và timestamp

Một số metric có vẻ đều là số nhưng cách đọc rất khác nhau.

| Biểu thức | Ý nghĩa | Đơn vị hiển thị |
|---|---|---|
| `app_queue_messages_ready` | Ready messages tại thời điểm | messages |
| `rate(app_jobs_completed_total[5m])` | Job completions mỗi giây | jobs/s |
| `increase(app_jobs_completed_total[1h])` | Số jobs hoàn tất trong 1h | jobs/1h |
| `count_over_time(log-range[5m])` | Số log entries trong 5 phút | log entries/5m |
| `time() - last_success_timestamp_seconds` | Thời gian từ last success | seconds/duration |
| `last_success_timestamp_seconds` | Unix timestamp của last success | datetime nếu được chuyển/format đúng |

### 8.1. Kết quả 120 có thể có nhiều nghĩa

- 120 messages trong queue.
- 120 request/s.
- 120 log entries trong 5 phút.
- 120 seconds từ lần thành công gần nhất.

Nếu legend chỉ ghi “120” hoặc panel chỉ ghi “Current”, người đọc không thể biết ý nghĩa.

### 8.2. Rolling count không phải rate

`count_over_time(...[5m])` trả số log lines trong cửa sổ 5 phút trượt. `rate(...[5m])` trả log lines/s. Hai panel có thể cùng đường cong nhưng y-axis khác nhau; ghi rõ **/5m** so với **/s**.

### 8.3. Timestamp cần xử lý riêng

Unix timestamps là mốc thời gian, không phải duration. Nếu dùng Grafana date-time unit, đảm bảo timestamp được chuyển đúng độ phân giải (seconds hay milliseconds). Chọn unit date-time cho giá trị seconds khi plugin đòi milliseconds có thể cho kết quả sai; xác minh trong Inspect Data.

## 9. Quy ước màu: màu phải có nghĩa

Màu có hai nhiệm vụ khác nhau:

1. **Định danh series:** phân biệt checkout, payment, inventory trên biểu đồ.
2. **Biểu thị trạng thái:** normal, warning, critical hoặc unknown.

Không dùng cùng một logic màu cho cả hai nhiệm vụ mà không giải thích. Một service được gán màu tím để nhận diện **không** có nghĩa service đó đang cảnh báo.

### 9.1. Bảng quy ước minh họa

| Ý nghĩa | Biểu đạt gợi ý | Đi kèm với |
|---|---|---|
| **Normal / within objective** | Xanh lá có kiểm tra tương phản | “OK”, giá trị, ngưỡng |
| **Warning / approaching limit** | Vàng hổ phách | “Cảnh báo”, số vượt ngưỡng |
| **Critical / breached** | Đỏ hoặc màu nhấn có tương phản rõ | “Nguy cấp”, threshold, thời điểm |
| **Unknown / No data** | Xám trung tính, pattern hoặc biểu tượng | “Không có dữ liệu” |
| **Informational / neutral** | Xanh dương hoặc bảng màu trung tính | Tên series/đơn vị |
| **Maintenance / intentionally disabled** | Màu trung tính riêng | “Bảo trì”, “Disabled” |

Đây là ví dụ khởi đầu, **không phải bảng màu bắt buộc**. Tổ chức có thể chọn bảng màu khác miễn là quy ước nhất quán, đủ tương phản và không truyền tải tình trạng sai.

### 9.2. Không dùng màu đỏ cho “giá trị lớn” một cách máy móc

Một số giá trị lớn là tốt:
- Job throughput cao khi backlog có thể xử lý.
- Cache hit ratio cao.
- Availability cao.

Một số giá trị lớn là xấu:
- Error ratio cao.
- Oldest-message age cao.
- p99 latency cao.

Một số giá trị không có chiều tốt/xấu cố định:
- Request rate cao.
- CPU utilization ở mức trung bình khi autoscaling.
- Log volume tăng sau deployment.
- Queue depth 0 trong môi trường không có traffic.

Màu phải dựa trên **ngữ nghĩa metric và ngưỡng đã thỏa thuận**, không chỉ trên thứ tự tăng/giảm.

### 9.3. Cùng màu không đồng nghĩa cùng unit

Người đọc có thể so sánh các panels đỏ, nhưng cần biết mỗi panel có threshold khác nhau. Màu là tín hiệu dẫn hướng chứ không thay thế định nghĩa SLO hoặc SLA.

## 10. Màu nhận diện series và legend

### 10.1. Màu theo service phải ổn định khi có ích

Nếu checkout được gán màu xanh dương trong dashboard overview và màu khác trong dashboard detail, người xem dễ mất dấu. Có thể duy trì mapping màu theo service trên những dashboard mà việc nhận diện service liên tục là quan trọng.

### 10.2. Không cố định quá nhiều màu

Khi có hàng chục services, mapping thủ công mọi màu trở nên khó bảo trì và dễ lặp. Ưu tiên:
- Chỉ hiển thị top N series khi hợp lý.
- Cho phép filter theo service.
- Dùng legend rõ ràng và tooltip.
- Dùng palette có đủ sự khác biệt cho số series thật sự cần so sánh.

### 10.3. Đừng lạm dụng màu trạng thái cho identity

Nếu màu đỏ luôn có nghĩa Critical, không nên đồng thời dùng đỏ tùy ý cho service payment trên mọi panel. Người đọc có thể hiểu nhầm payment luôn bị lỗi. Tách **series palette** và **state palette** theo nguyên tắc thống nhất.

### 10.4. Màu giữ vai trò phụ trợ cho tên

Legend phải nói rõ service/route/region; không được yêu cầu người dùng nhớ “đường màu tím là checkout” khi legend bị ẩn.

## 11. Thresholds trong Grafana

Grafana hỗ trợ thiết lập **Thresholds** để định nghĩa các mốc đổi màu hiển thị trong nhiều visualizations. Ngưỡng áp dụng lên **giá trị số của field**, do đó phải tương thích với thang đo.

### 11.1. Ví dụ error ratio

Giả sử query trả fraction 0–1. Ngưỡng minh họa:
- Normal: dưới 0.01 (dưới 1%).
- Warning: từ 0.01 đến dưới 0.05.
- Critical: từ 0.05 trở lên.

Một Stat có thể tô màu theo thresholds và hiển thị phần trăm.

### 11.2. Ví dụ latency

Giả sử query trả seconds:
- Normal: dưới 0.2 s.
- Warning: từ 0.2 đến dưới 0.5 s.
- Critical: từ 0.5 s trở lên.

Nếu cùng panel chuyển query sang milliseconds, thresholds phải đổi tương ứng thành **200** và **500**. Đổi chỉ Unit mà không đánh giá lại giá trị gốc dễ khiến ngưỡng sai.

### 11.3. Ngưỡng một chiều và hai chiều

- **Higher is worse:** error ratio, latency, queue age.
- **Lower is worse:** availability, success ratio, free disk capacity.
- **Target range:** một số đại lượng có vùng tốt ở giữa, quá thấp và quá cao đều đáng điều tra.

Không gán cùng cấu hình threshold cho mọi field chỉ vì chúng nằm cùng dashboard.

### 11.4. Thresholds khác alert rules

**Threshold hiển thị** làm đổi màu hoặc vạch mốc trong panel. Nó không tự tạo Grafana alert rule, không gửi notification và không quyết định pending period. Nếu cần alert, phải cấu hình rule/evaluator riêng và giữ định nghĩa ngưỡng đồng bộ theo quy trình vận hành.

### 11.5. Tại sao phải ghi nguồn ngưỡng?

Panel description nên nêu ngưỡng xuất phát từ SLO, yêu cầu nghiệp vụ, runbook hay giá trị minh họa. Nếu threshold là 500 ms không có cơ sở, màu đỏ có thể trông uy tín nhưng thực tế không đáng tin.

## 12. Field options, Overrides và Value mappings

Cùng một data frame có thể chứa nhiều fields. Grafana cho phép đặt **Standard options** và các **Overrides** để định dạng từng field hoặc nhóm field.

### 12.1. Standard options phổ biến

- **Unit:** đơn vị hiển thị.
- **Decimals:** số chữ số thập phân.
- **Min / Max:** phạm vi hiển thị, tùy visualization.
- **Display name:** tên hiển thị.
- **Color scheme:** cách chọn màu.
- **Thresholds:** mốc đổi màu.
- **Value mappings:** đổi giá trị đặc biệt thành nhãn và màu theo cấu hình.

Tên và vị trí tùy phiên bản Grafana/panel plugin.

### 12.2. Override theo field name hoặc matcher

Ví dụ Table trả các fields:
- queue
- ready_messages
- oldest_age_seconds
- ack_rate_per_second
- health_status

Không đặt toàn bộ fields thành “seconds”. Dùng overrides:
- ready_messages → Count.
- oldest_age_seconds → Duration/seconds.
- ack_rate_per_second → messages/s.
- health_status → Value mapping.

### 12.3. Chọn matcher ổn định

Override theo field name, regex hoặc query ID có thể hữu ích, nhưng sẽ hỏng nếu transform rename field hoặc query alias thay đổi. Tránh matcher quá rộng khiến unit của nhiều fields không liên quan bị đổi.

### 12.4. Value mappings cho status

Ví dụ một status code từ datasource:

| Giá trị | Nhãn hiển thị | Ý nghĩa |
|---:|---|---|
| 0 | OK | Có tín hiệu healthy |
| 1 | Warning | Cần theo dõi |
| 2 | Critical | Cần xử lý |
| null/absent | No data | Không xác định |

Mappings này phải dựa trên contract của nguồn. Không tự coi “không có result” là status 0, và không biến “UNKNOWN” thành “OK”.

### 12.5. Field overrides không sửa dữ liệu nguồn

Nếu query tạo ratio sai, override chỉ khiến nó trông hợp lý hơn; phải sửa query trước. Nếu field đã là milliseconds nhưng unit seconds, sửa unit thay vì âm thầm thêm transformation nhân/chia mà không ghi chú.

## 13. Nhãn panel: gọi đúng câu hỏi

Một tên panel tốt mô tả:
- Đại lượng.
- Đối tượng/phạm vi.
- Thời gian hoặc phép tổng hợp khi cần.
- Đơn vị nếu visualization không hiển thị rõ.

### 13.1. Ví dụ tên tốt và tên mơ hồ

| Mơ hồ | Rõ nghĩa hơn |
|---|---|
| Traffic | Checkout request rate (req/s) |
| Errors | HTTP 5xx request ratio — 5m |
| Latency | Checkout p95 request duration |
| CPU | CPU usage by instance (%) |
| Logs | ERROR log lines/s — checkout |
| Queue | Ready messages by queue |
| Jobs | Last successful job run age |
| Health | Service availability over 30d |

### 13.2. Tránh đặt tên vượt quá dữ liệu

Nếu Loki query `rate({service="checkout"} |= "ERROR" [5m])` trả **log lines/s**, không đặt title là **Failed requests/s**, vì một request có thể ghi nhiều ERROR lines.

Nếu query Tempo chỉ tìm traces được sampling, không đặt title là **Total requests**.

### 13.3. Panel description giúp người đọc hiểu nguồn

Ví dụ description:
- “HTTP 5xx responses divided by all HTTP requests, rolling 5m, production only.”
- “p95 của request duration histogram; raw source unit seconds.”
- “ERROR log entries/s từ Loki, không phải request failure rate.”
- “Không có dữ liệu không đồng nghĩa zero.”

Description không phải nơi thay thế title dài. Title ngắn, description đủ định nghĩa.

### 13.4. Giữ cùng thuật ngữ trong cùng hệ thống

Nếu một dashboard dùng “error rate” để chỉ errors/s và dashboard khác dùng để chỉ error percentage, người đọc sẽ nhầm. Nên quy ước:
- **Error event rate:** events/s.
- **Request error ratio:** phần trăm request.
- **Error count:** events trong cửa sổ.
- **Availability:** phần trăm thành công theo contract.

## 14. Legend names, labels và Display name

### 14.1. Label trong Prometheus có ý nghĩa định danh

Ví dụ:

~~~promql
sum by (service, region) (
  rate(http_requests_total{env="prod"}[5m])
)
~~~

Kết quả có labels service và region. Legend có thể dùng:
- service + region.
- Tên được cấu trúc từ hai labels.
- Chỉ service nếu region được cố định bằng dashboard variable.

Không bỏ region khỏi legend nếu các series khác region đang cùng xuất hiện.

### 14.2. Legend template

Với Grafana Prometheus datasource, legend thường có thể dùng template theo labels như:

~~~text
{{service}} / {{region}}
~~~

Kiểm tra template trên dữ liệu thật; nếu label thiếu, legend có thể trở nên trống hoặc trùng. Cách đặt label trong Query options và Display name phụ thuộc datasource/panel.

### 14.3. Đừng dùng một nhãn cho nhiều chuỗi

Nếu hai series cùng tên “Checkout” nhưng khác region hoặc version, legend bị trùng làm người dùng không phân biệt được. Giữ ít nhất chiều phân nhóm thực sự còn lại trong query.

### 14.4. Nhãn phải ổn định qua transformations

Transformations như Rename by regex, Join by field, Organize fields có thể đổi tên field. Sau transformation, kiểm tra:
- Unit override còn match field không?
- Legend còn phân biệt series không?
- Data link dùng `__field.labels` còn giá trị không?
- Field names trong Table có còn dễ hiểu?

### 14.5. Không đưa IDs có cardinality cao vào legend tổng quan

Trace ID, request ID, user ID không phù hợp làm legend của Time series tổng quan. Dùng chúng ở Logs/Trace details hoặc Table chẩn đoán có phạm vi giới hạn và quyền phù hợp.

## 15. Trục X, trục Y và giới hạn biểu đồ

### 15.1. Time series dùng chung trục thời gian

Nếu hai panels so sánh trực tiếp cùng incident, dùng cùng dashboard time range, timezone và refresh context; ghi rõ panel nào có time override riêng.

### 15.2. Trục Y phải dùng đơn vị rõ

Không đặt request/s, error %, CPU % và latency seconds lên cùng một trục Y. Nếu cần dual-axis, chỉ dùng khi thực sự cần, gắn unit/axis label rõ và tránh gây cảm giác hai chuỗi có cùng scale.

### 15.3. Min/Max theo đại lượng

- Ratio fraction: có thể cố định 0–1 nếu muốn so sánh toàn thang.
- Percentage: 0–100 nếu đã nhân 100.
- Queue depth: không có max chung trừ khi là capacity hữu hạn.
- Latency: có thể tự động scale để thấy thay đổi, nhưng cần tránh trục bị cắt gây phóng đại.

Khi trục bị cắt không bắt đầu từ 0, cần cân nhắc đặc biệt với bar chart và gauge vì chiều cao thanh có thể làm người đọc đánh giá sai tỷ lệ.

### 15.4. Scale log và giá trị zero

Logarithmic scale có thể hữu ích cho dữ liệu trải nhiều bậc độ lớn, nhưng zero/negative không biểu diễn theo log scale như thông thường. Nếu dùng log scale, ghi rõ và không áp dụng cho series có zero/negative mà chưa xử lý nghĩa của dữ liệu.

### 15.5. Không dùng nhiều chữ số để “giả” độ chính xác

Giá trị p95 tính từ histogram buckets là một ước lượng; hiển thị 0.123456789 s không khiến dữ liệu chính xác tới nano-second. Chọn mức làm tròn phù hợp instrumentation và câu hỏi vận hành.

## 16. Áp dụng cho từng loại visualization

| Visualization | Ưu tiên hiển thị | Lỗi thường gặp |
|---|---|---|
| **Time series** | Đơn vị Y-axis, legend, threshold bands | Trộn đơn vị, tên series trùng |
| **Stat** | Giá trị hiện tại, unit, trạng thái, freshness | Null bị ép thành 0, màu không rõ nghĩa |
| **Gauge** | Min/Max, threshold và chiều tốt/xấu | Thanh 100% nhưng query trả fraction chưa chuẩn |
| **Bar gauge** | So sánh cùng đại lượng giữa nhóm | Bars so sánh khác unit, trục bị cắt |
| **Table** | Header, field-level units, value mappings | Một override unit áp vào mọi cột |
| **State timeline** | Nhãn trạng thái, màu, thời gian chuyển trạng thái | Chỉ có màu, không có state label |
| **Logs** | Level, timestamp, labels và text | ERROR level màu trùng với service identity |
| **Traces** | Span duration, status, service, operation | Đọc total duration bằng tổng child durations |

### 16.1. Stat: không để số đứng một mình

Một Stat hiển thị “4.2” không đủ thông tin. Nên có title “Checkout 5xx request ratio” và unit 4.2%, cùng status phù hợp hoặc mô tả threshold.

### 16.2. Table: mỗi cột một hợp đồng định dạng

Ví dụ bảng queue:

| Queue | Ready messages | Oldest age | Ack rate | Status |
|---|---:|---:|---:|---|
| payments | 12 | 4m 30s | 3.2 msg/s | Warning |
| email | 0 | — | 5.1 msg/s | OK |
| analytics | — | — | — | No data |

Dấu **—** cần được giải thích: không áp dụng hoặc không có dữ liệu. Không dùng cùng dấu cho cả hai trạng thái nếu người đọc cần phân biệt.

### 16.3. State timeline: màu đi kèm văn bản

Trong State timeline, mỗi vùng màu cần một state label, ví dụ “Running”, “Pending”, “Failed” hoặc “Disabled”. Không bắt người dùng phân biệt chỉ bằng màu đỏ/lục.

### 16.4. Time series: legend phản ánh series thực

Nếu query `sum by(service, region)` tạo nhiều series, tooltip và legend phải giữ cả hai dimensions hoặc cung cấp filter để chỉ còn một dimension.

## 17. No data, zero, null, stale và error

Đây là một trong những nơi màu và value mappings gây hiểu lầm lớn nhất.

| Trạng thái | Ý nghĩa | Hiển thị nên dùng |
|---|---|---|
| **0** | Có đo đạc và kết quả bằng zero | 0 đúng đơn vị |
| **No data** | Query không trả field/series có dữ liệu | “Không có dữ liệu” |
| **Null/gap** | Một điểm trong chuỗi không có giá trị | Gap hoặc ký hiệu thiếu |
| **Stale** | Telemetry không còn cập nhật đáng tin | “Dữ liệu cũ” nếu có cách xác minh |
| **Query error** | Datasource/permission/timeout lỗi | “Truy vấn lỗi” |
| **Not applicable** | Đại lượng không áp dụng cho đối tượng | “N/A” |
| **Unknown** | Không đủ dữ kiện xác định trạng thái | “Chưa xác định” |

### 17.1. Vì sao không tô xanh No data?

Một Stat service error ratio có No data không chứng minh service không có lỗi. Prometheus có thể ngừng scrape hoặc query filter sai. Màu xanh chỉ nên dùng khi **có bằng chứng** trạng thái healthy theo định nghĩa.

### 17.2. Connect null values

Một số Time series panels có chế độ nối qua gaps. Chức năng này có thể giúp nhìn xu hướng nhưng cũng có thể che giấu khoảng thiếu telemetry. Với service health hoặc incident analysis, cân nhắc để gap hiển thị hoặc ghi rõ đã nội suy.

### 17.3. Query trả zero khác query không trả series

`sum(rate(...))` có thể trả không có series khi không có dữ liệu. Nếu dùng phép bù zero, phải chắc chắn trường hợp vắng series có nghĩa zero chứ không phải target down hoặc data source sai.

### 17.4. Color scheme cho unknown

Sử dụng trung tính có nhãn rõ cho unknown; đừng tái sử dụng màu “OK” chỉ vì một mapping mặc định xem null như 0.

## 18. Accessibility: dashboard phải đọc được khi không phân biệt màu

Một số người dùng khó phân biệt đỏ/xanh, xanh dương/tím hoặc các sắc thái gần nhau. Chế độ màu màn hình, ánh sáng phòng điều hành và việc in đen trắng cũng làm khác biệt màu giảm.

### 18.1. Màu + chữ + số

Một cảnh báo nên có:
- Giá trị thực tế.
- Unit.
- Threshold.
- Text “Warning” hoặc “Critical”.
- Có thể có icon hoặc hình dạng, nếu visualization hỗ trợ.

### 18.2. Độ tương phản và kích thước chữ

- Tránh chữ xám rất nhạt trên nền xám hoặc đỏ nhạt trên nền tối.
- Kiểm tra dashboard ở light/dark theme nếu tổ chức dùng cả hai.
- Không thu nhỏ title/legend tới mức khó đọc trên màn hình vận hành.
- Dùng labels ngắn nhưng không tối nghĩa.

### 18.3. Không tạo màu “mặc định tốt” khi chưa có dữ liệu

Một số plugin có theme color tự động. Nếu trạng thái health chưa được tính, giữ màu trung tính. Định nghĩa status mapping tường minh cho các trạng thái có ý nghĩa.

### 18.4. Tooltip và keyboard/interaction

Nếu người đọc phải hover mới biết đại lượng là gì, dashboard thiếu self-description. Tooltip giúp bổ sung chi tiết, không nên là nơi duy nhất có unit hoặc legend. Khi có thể, kiểm tra điều hướng và thao tác click với nhóm người dùng thực tế.

### 18.5. Màu phân loại log level

Log level như DEBUG, INFO, WARN, ERROR thường có màu convention riêng; trạng thái một service cũng có palette riêng. Không trộn nghĩa hai lớp: một dòng ERROR không tự động chứng minh toàn service Critical nếu chỉ có một lỗi không ảnh hưởng SLO.

## 19. Nhất quán giữa metrics, logs và traces

### 19.1. Metrics trả tổng quan

Prometheus query thường trả time series và labels. Tên panel nên nói rõ:
- Đại lượng.
- Scope.
- Aggregation.
- Unit.

Ví dụ: “Checkout request rate — prod (req/s)”.

### 19.2. Logs trả sự kiện

Loki query trả log entries hoặc numeric LogQL metric query:

~~~logql
sum by (service) (
  rate({env="prod", service="checkout"} |= "ERROR" [5m])
)
~~~

Đơn vị **log entries/s**, không phải requests/s. Nếu panel thể hiện log rate, legend dùng service. Nếu panel hiển thị từng log entry, level colors/labels có semantics khác với threshold colors của Time series.

### 19.3. Traces trả spans

Tempo TraceQL:

~~~traceql
{
  resource.service.name = "checkout"
  && duration > 500ms
}
~~~

Truy vấn trên tìm spans với duration trên 500 ms, không tạo ra một latency percentile hay số request/s. Nếu mở trace viewer, giữ service name, span name, duration và status rõ ràng. Không tự đặt tên “p95 latency” cho một danh sách traces.

### 19.4. Liên kết nhưng không đánh đồng đại lượng

Một incident có thể hiển thị:
- Prometheus: 5xx request ratio 3%.
- Loki: ERROR log entries 20/s.
- Tempo: payment span 900 ms trong một trace.

Ba con số mô tả ba góc nhìn khác nhau; đừng đặt chúng vào cùng cột tên “Errors” hoặc tô cùng mức severity nếu không có quy tắc riêng.

### 19.5. Dùng tên phạm vi chung

Giữ nhất quán **service**, **environment**, **region**, **cluster**, **namespace** trong dashboard variables và links, nhưng nhớ label key có thể khác nhau giữa Prometheus/Loki/Tempo. Thực hiện mapping rõ ở query/link, không đổi nhãn UI khiến người xem tưởng cùng một đối tượng khi thực tế khác scope.

## 20. Khung thiết kế cho một dashboard vận hành

Một bộ quy ước có thể chia dashboard thành ba cấp:

~~~mermaid
flowchart TD
    O["Overview<br/>SLO/error ratio/latency"] --> D["Diagnostic<br/>service, route, dependency"]
    D --> E["Explore<br/>logs, traces, raw queries"]
    O --> R["Runbook và cảnh báo"]
    D --> R
~~~

### 20.1. Overview: ít đại lượng, tên rất rõ

Hiển thị 4–8 tín hiệu chính, ví dụ:
- Availability (%).
- Error ratio (%).
- Request rate (req/s).
- p95 latency (ms).
- Queue oldest age (duration).
- Active incidents (count).

### 20.2. Diagnostic: nhiều chiều nhưng không mất unit

Có thể có series theo route, region, pod, dependency. Tên series phải có chiều phân tách; cân nhắc Table khi legend quá dài.

### 20.3. Explore: dữ liệu chi tiết vẫn giữ glossary

Khi link sang Loki/Tempo:
- Giữ thời gian, service, env và region nếu hợp lý.
- Ghi rõ log event count không phải request count.
- Giữ định nghĩa duration và status.
- Đảm bảo quyền truy cập dữ liệu đích.

### 20.4. Cùng một loại đo, cùng một cách nhìn

Nếu p95 latency trên overview dùng ms, p95 latency cùng scope ở diagnostic nên dùng ms hoặc một chuyển đổi có ghi rõ. Nếu error ratio trên overview dùng fraction 0–1 nhưng hiển thị %, diagnostic cũng nên hiển thị %.

## 21. Cách cấu hình một panel Grafana nhất quán

Các bước áp dụng cho nhiều loại visualization; UI có thể khác theo Grafana version.

1. Mở dashboard và chỉnh sửa panel.
2. Chọn datasource phù hợp.
3. Chạy query và kiểm tra kết quả thô trong Query inspector/Inspect Data.
4. Xác nhận metric trả unit gì trước khi thay presentation.
5. Chọn visualization phù hợp: Time series, Stat, Table hoặc Gauge.
6. Vào **Standard options** và chọn Unit đúng.
7. Chọn Decimals phù hợp.
8. Đặt Display name, legend hoặc field alias rõ ràng.
9. Thiết lập Thresholds/Value mappings theo **raw value scale**.
10. Chọn Color scheme phù hợp cho identity hoặc status.
11. Dùng Overrides khi nhiều fields có đơn vị khác nhau.
12. Kiểm tra trường hợp No data, zero và error.
13. Thêm panel description có định nghĩa metric, window và threshold.
14. Chọn **Apply** và **Save dashboard**.
15. Mở lại dashboard, thay time range/variables và kiểm tra mọi panel.

### 21.1. Dùng field overrides cho bảng hỗn hợp

Ví dụ bảng có các cột “Errors (count)”, “5xx ratio (%)”, “p95 duration (ms)”:
- Query hoặc transformation giữ field names tường minh.
- Override count không cần decimals.
- Override ratio dùng Percent đúng thang.
- Override duration dùng milliseconds nếu raw values là ms.
- Không đặt Standard unit chung cho tất cả columns.

### 21.2. Khi đổi query phải kiểm tra lại field options

Một query trước đây trả seconds, query mới nhân 1000; nếu giữ unit cũ có thể sai. Mỗi lần đổi phép tính/aggregation phải kiểm tra:
- Unit.
- Threshold values.
- Legend.
- Axis min/max.
- Data links.
- Value mappings.

## 22. Bài thực hành A — Chuẩn hóa error ratio và latency

**Mục tiêu:** Tạo hai panels có unit và màu đúng, trong cùng dashboard checkout.

### 22.1. Error ratio

~~~promql
sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

1. Chạy query và ghi nhận raw value trong Inspect Data.
2. Chọn unit **Percent (0.0–1.0)**.
3. Đặt title “Checkout 5xx request ratio — 5m”.
4. Đặt thresholds minh họa 0.01 (Warning), 0.05 (Critical).
5. Thêm description giải thích numerator/denominator và yêu cầu đủ traffic.
6. Thử cửa sổ không có request và quan sát No data; không ép thành 0%.

### 22.2. Latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

1. Kiểm tra raw value trả seconds.
2. Chọn đơn vị seconds/duration hoặc nhân query với 1000 rồi chọn ms.
3. Đặt title “Checkout p95 request duration”.
4. Định nghĩa thresholds theo unit thô, ví dụ 0.2 s và 0.5 s.
5. Kiểm tra rằng 0.42 seconds được diễn giải đúng là 420 ms, không phải 0.42 ms.

**Tiêu chí đạt:** Hai panels dùng thang đo chính xác, thresholds không lệch hệ số và không nhầm No data với Healthy.

## 23. Bài thực hành B — Bảng queue nhiều đơn vị

**Mục tiêu:** Dựng Table cho queue với các đơn vị và nhãn độc lập.

Giả sử dữ liệu có fields:
- queue
- ready_messages
- oldest_age_seconds
- ack_rate_per_second
- health_status

Các bước:

1. Tạo query hoặc transformations trả mỗi queue một hàng.
2. Dùng **Organize fields** đặt thứ tự và tên cột.
3. Đặt Unit “Count” cho ready_messages.
4. Đặt Unit “Duration” hoặc seconds cho oldest_age_seconds.
5. Đặt unit messages/s cho ack_rate_per_second.
6. Đặt Value mappings cho health_status.
7. Chọn thresholds theo SLA của oldest_age_seconds, không áp một threshold cho count.
8. Thêm mô tả “Queue age là tuổi message cũ nhất, không phải p95 wait”.
9. Kiểm tra queue rỗng và metric chưa có dữ liệu.
10. Mở ở light/dark theme nếu cần.

**Tiêu chí đạt:** Người đọc phân biệt được count, duration, throughput và trạng thái chỉ bằng title/header/unit, kể cả không nhìn màu.

## 24. Bài thực hành C — Giữ nhãn qua nhiều dashboards

**Mục tiêu:** Duy trì legend và nhãn khi mở từ overview sang diagnostic.

### 24.1. Query có nhiều dimensions

~~~promql
sum by (service, region) (
  rate(http_requests_total{env="prod"}[5m])
)
~~~

1. Tạo Time series, chọn unit req/s.
2. Legend template hiển thị service và region.
3. Chọn một cặp service/region, ghi lại nhãn và màu nhận diện.
4. Tạo dashboard diagnostic cùng đại lượng, giữ tên và unit.
5. Tạo data link truyền service, region và time range.
6. Mở link, xác minh dashboard đích không mất region hoặc đổi unit.
7. Đổi query hoặc rename field rồi kiểm tra lại overrides và link.
8. Xác minh người đọc vẫn hiểu được khi màu thay đổi hoặc bị tắt.

**Tiêu chí đạt:** Series identity rõ trong cả hai dashboards; màu chỉ là hỗ trợ, không phải định danh duy nhất.

## 25. Bài thực hành D — Phân biệt No data với trạng thái Healthy

**Mục tiêu:** Tạo Stat cho job freshness và kiểm thử thiếu dữ liệu.

Giả sử scheduler xuất metric Unix timestamp của lần chạy thành công gần nhất:

~~~promql
time()
-
app_scheduled_job_last_success_timestamp_seconds{job="daily-reconciliation"}
~~~

1. Kiểm tra kết quả là **seconds kể từ lần thành công gần nhất**.
2. Chọn unit duration/seconds.
3. Đặt title “Age since last successful run”.
4. Đặt thresholds theo lịch chạy và grace period của job.
5. Kiểm tra trường hợp job chưa từng thành công (series vắng hoặc timestamp chưa khởi tạo).
6. Kiểm tra trường hợp scraper/exporter dừng.
7. Dùng mapping “No data” hoặc “Never succeeded” chỉ khi có dữ liệu hỗ trợ phân biệt.
8. Không hiển thị màu xanh nếu query không có dữ liệu.
9. Ghi lại quy tắc và kiểm tra dashboard sau khi Save.

**Tiêu chí đạt:** Người học giải thích vì sao zero, No data, stale và Never succeeded là bốn khái niệm khác nhau.

## 26. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Error ratio 0.03 hiển thị 0.03% | Chọn Percent (0–100) cho fraction | Chuyển sang Percent (0.0–1.0) |
| Error ratio 3 hiển thị 300% | Chọn Percent (0–1) sau khi nhân 100 | Dùng Percent (0–100) |
| p95 0.5 s bị ghi là 0.5 ms | Đổi title mà không đổi scale | Xác minh raw seconds và unit |
| Network byte/s thành bit/s sai | Chọn unit bit/s nhưng không nhân 8 | Chuyển đổi trước hoặc dùng đúng unit |
| RAM hiển thị “MB” nhưng scale IEC | Nhầm SI/IEC | Chọn unit và ký hiệu nhất quán |
| Legend có hai “Checkout” | Bỏ region/version | Thêm dimension phân biệt |
| Một Table mọi cột đều “seconds” | Unit Standard options áp toàn field | Override theo từng field |
| Màu đỏ xuất hiện cho throughput cao | Threshold giả định higher-is-worse | Xác định ngữ nghĩa đại lượng |
| Stat xanh khi No data | Null/No data bị map thành zero | Tách No data và zero |
| Time series nối qua downtime | Connect null values che gap | Hiển thị gaps hoặc ghi rõ cách nội suy |
| Hai dashboard cùng error ratio nhưng màu khác | Thresholds/palette phân tán | Chuẩn hóa threshold/state palette |
| Query đổi từ seconds sang ms, màu sai | Threshold vẫn theo seconds | Sửa ngưỡng theo raw scale |
| Legend bị mất sau transformations | Rename/Join thay field labels | Kiểm tra Display name, overrides, links |
| Chart quá nhiều màu không đọc được | Quá nhiều series | Filter/top N, Table, stable legend |
| Dark theme không đủ tương phản | Màu chữ/đường quá gần nền | Kiểm tra contrast trên cả themes |
| TraceQL result bị gọi là p95 | Nhầm tìm kiếm trace với aggregate | Đặt đúng title theo query result |
| Log rate bị gọi request rate | Nhầm log entries với requests | Đổi title/unit và mô tả nguồn |
| Số chữ số thập phân quá nhiều | Auto formatting không phù hợp | Đặt Decimals theo độ chính xác hữu ích |
| Job age 1.7e9 s | Trừ từ metric đã là age thay vì timestamp | Kiểm tra định nghĩa metric |
| Dual-axis tạo tương quan giả | Hai series có scale khác nhau | Tách panel hoặc ghi rõ axes |
| Unknown bị tô “OK” | Mapping mặc định không có trạng thái thiếu dữ liệu | Thêm Unknown/No data mapping |
| Panel title quá chung | “Status”, “Errors”, “Latency” | Thêm đại lượng, scope, window/unit |
| Màu được hiểu như danh tính duy nhất | Thiếu legend/labels | Giữ nhãn, tooltip, value và shape nếu có |

## 27. Câu hỏi tự kiểm tra

**Câu 1.** Query trả 0.025 nhưng yêu cầu hiển thị 2.5%. Chọn unit nào?

**Câu 2.** Query đã nhân tỷ lệ với 100 và trả 2.5. Chọn unit nào?

**Câu 3.** Query histogram_quantile trả 0.42 seconds. Nếu muốn 420 ms, có những cách nào?

**Câu 4.** Vì sao threshold của ratio cần thay đổi khi query từ fraction chuyển sang percentage?

**Câu 5.** Byte/s khác bit/s bao nhiêu lần?

**Câu 6.** MB và MiB khác nhau như thế nào?

**Câu 7.** Vì sao không dùng màu đỏ cho mọi giá trị lớn?

**Câu 8.** Màu nhận diện series và màu trạng thái khác nhau như thế nào?

**Câu 9.** Vì sao “No data” không nên được map thành 0 và tô xanh mặc định?

**Câu 10.** Trong một Table có cột queue depth và age seconds, vì sao cần field overrides?

**Câu 11.** Legend có hai series đều tên “Checkout” nhưng khác region. Nên sửa thế nào?

**Câu 12.** LogQL `rate(...[5m])` đo gì nếu đầu vào là log range?

**Câu 13.** Threshold hiển thị trong Grafana có tự gửi cảnh báo không?

**Câu 14.** Vì sao p95 latency có 9 chữ số sau dấu phẩy không nhất thiết chính xác hơn?

**Câu 15.** Khi đổi query hoặc transformation, những cấu hình presentation nào phải kiểm tra lại?

### Gợi ý đáp án

1. **Percent (0.0–1.0)**.
2. **Percent (0–100)**.
3. Chọn unit duration phù hợp cho giá trị seconds, hoặc nhân query với 1000 rồi dùng milliseconds; không nhân đôi.
4. Ngưỡng áp lên raw field value: 5% là 0.05 khi fraction, 5 khi percentage.
5. 1 byte = 8 bits, nên cần nhân 8 để đổi bytes/s sang bits/s.
6. 1 MB = 1,000,000 bytes; 1 MiB = 1,048,576 bytes.
7. Vì chiều tốt/xấu phụ thuộc metric; throughput cao có thể tốt, error ratio cao là xấu.
8. Một màu phân biệt service/series, màu còn lại mã hóa severity/status đã định nghĩa.
9. Không có dữ liệu không chứng minh đại lượng bằng zero hoặc hệ thống Healthy.
10. Hai fields có đơn vị khác nhau; mỗi field phải có unit và threshold riêng.
11. Giữ region trong legend hoặc filter còn một region.
12. Số log entries phù hợp mỗi giây, không tự động là request/s.
13. Không; cần alert rule độc lập.
14. Vì query/histogram/sampling có giới hạn độ chính xác; nhiều decimals không tăng chất lượng đo.
15. Unit, decimals, thresholds, value mappings, color scheme, legend, axis bounds và data links.

## 28. Checklist trước khi phát hành dashboard

- [ ] Mỗi panel có title mô tả đúng đại lượng và scope.
- [ ] Tôi biết raw query result có đơn vị gì.
- [ ] Tôi không nhầm fraction 0–1 với percentage 0–100.
- [ ] Thresholds dùng cùng thang giá trị thô với query.
- [ ] Histogram p95/p99 có đơn vị đúng theo bucket.
- [ ] Duration seconds và milliseconds không bị nhân/chia hai lần.
- [ ] Byte/s và bit/s được chuyển đổi đúng.
- [ ] SI/IEC được dùng nhất quán và ghi ký hiệu chính xác.
- [ ] Count, rate, rolling count và timestamp có unit riêng.
- [ ] Legend giữ các dimensions thật sự phân biệt series.
- [ ] Display name và transformations không làm mất label cần thiết.
- [ ] Field overrides chỉ áp vào fields phù hợp.
- [ ] Color scheme tách series identity và severity.
- [ ] Màu tốt/xấu xuất phát từ ngữ nghĩa/SLO, không chỉ độ lớn.
- [ ] Warning/Critical/No data có nhãn rõ và đủ tương phản.
- [ ] Trạng thái không phụ thuộc duy nhất vào màu sắc.
- [ ] No data không bị ép thành zero/Healthy thiếu căn cứ.
- [ ] Các panels dùng cùng time range/timezone khi so sánh trực tiếp.
- [ ] Dual-axis hoặc log-scale nếu dùng đều có giải thích.
- [ ] Description nêu metric definition, query window và nguồn threshold.
- [ ] Chữ số thập phân phù hợp độ chính xác dữ liệu.
- [ ] Links sang dashboard/Explore giữ unit và biến quan trọng.
- [ ] Đã thử light/dark theme, viewport nhỏ và bảng/legend dài.
- [ ] Đã kiểm tra Query inspector/Inspect Data.
- [ ] Đã lưu, mở lại và thử giá trị thực, zero, No data và lỗi.

## 29. Ghi nhớ

**Nhất quán trong thiết kế Grafana bắt đầu từ định nghĩa dữ liệu.** Unit phải đi theo phép đo: request/s không phải request count, fraction không phải percentage, seconds không phải milliseconds, byte/s không phải bit/s. Chọn Standard options và Field overrides để hiển thị đúng giá trị; khi query đổi thang đo, thresholds và labels cũng cần được kiểm tra.

**Màu phải truyền tải ý nghĩa đã thống nhất.** Tách màu để nhận diện series khỏi màu trạng thái, xác định chiều tốt/xấu theo SLO và không dùng màu như tín hiệu duy nhất. Value mappings phải phân biệt zero, No data, Unknown và Error, tránh hiển thị “Healthy” khi telemetry thiếu.

**Nhãn là hợp đồng với người đọc.** Panel title, axis, legend và Table headers phải nói rõ đại lượng, phạm vi và đơn vị. Duy trì glossary chung từ Prometheus metrics sang Loki logs và Tempo traces, đồng thời kiểm tra sau transformations, links và provisioning. Một dashboard được thiết kế tốt giúp người vận hành hiểu đúng dữ liệu ngay cả khi không nhìn màu: **đang đo gì, ở đâu, trong khoảng nào, đơn vị nào và cần hành động gì**.
