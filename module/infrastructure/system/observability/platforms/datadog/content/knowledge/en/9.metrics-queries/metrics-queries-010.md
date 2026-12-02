# Kiểm tra chênh lệch kết quả giữa dashboard và monitor

Dashboard đang hiển thị số thấp nhưng monitor vẫn cảnh báo có thể là hành vi đúng. Hai nơi có thể dùng cùng tên metric nhưng khác nhóm nguồn, cửa sổ thời gian, phép tổng hợp hoặc thời điểm dữ liệu sẵn sàng. Muốn kết luận monitor sai, cần tái hiện phép đánh giá cụ thể của nó.

Bài này hướng dẫn điều tra chênh lệch theo ba lớp: dữ liệu được chọn, giá trị được tính và trạng thái cảnh báo. Mục tiêu là tìm ra khác biệt có thể kiểm chứng, rồi sửa đúng cấu hình liên quan mà vẫn giữ được ý nghĩa giám sát.

## 1. Xác định đang so sánh điều gì

| Giá trị đang nhìn | Nó biểu diễn gì? | Chưa tự chứng minh điều gì? |
|---|---|---|
| Một điểm trên timeseries dashboard | Kết quả truy vấn trong một bucket | Giá trị đánh giá toàn cửa sổ monitor |
| Một số trên Query Value | Phép giảm dữ liệu của widget | Luôn là giá trị mới nhất |
| Source Data của monitor | Dữ liệu từ truy vấn nền của monitor | Đã áp dụng toàn bộ logic cảnh báo |
| Evaluated Data của monitor | Kết quả từng lần đánh giá theo cửa sổ | Cùng nghĩa với mọi điểm trên dashboard |
| Trạng thái ALERT/OK/NO DATA | Trạng thái monitor theo cấu hình | Chỉ phụ thuộc điểm metric mới nhất |
| Một thông báo nhận được | Kết quả của trạng thái và cơ chế thông báo | Trạng thái hiện tại vẫn giống lúc gửi |

Trên trang monitor có hỗ trợ các chế độ tương ứng, Source Data giúp xem truy vấn nền, còn Evaluated Data cho biết giá trị tại từng lần đánh giá. Ví dụ, với trung bình 5 phút, mỗi điểm evaluated là trung bình của cửa sổ 5 phút tương ứng. [Monitor Status Graphs](https://docs.datadoghq.com/monitors/status/graphs/).

Điều tra đúng bắt đầu bằng một câu cụ thể: “Tại lần đánh giá lúc nào, nhóm nào có giá trị bao nhiêu và tại sao?”. Câu “dashboard xanh nhưng monitor đỏ” chưa chứa đủ thông tin để so sánh.

## 2. Cố định thời gian và nhóm trước khi sửa cấu hình

Chọn một lần chuyển trạng thái hoặc một lần đánh giá cụ thể. Ghi thời điểm tuyệt đối kèm múi giờ, thay vì chỉ ghi “5 phút trước”.

Ví dụ:

```text
Thời điểm đánh giá: 2026-11-29 10:10:00 +07:00
Nhóm: env:prod, service:checkout-api, region:us-east-1
Monitor: metric threshold
Cửa sổ: 5 phút
Evaluation delay: 120 giây
```

Với cửa sổ dài W và evaluation delay D, phép mô tả thời gian cơ bản là:

```text
kết_thúc_cửa_sổ = thời_điểm_đánh_giá - D
bắt_đầu_cửa_sổ  = kết_thúc_cửa_sổ - W
```

Trong ví dụ:

```text
Lần đánh giá 10:10
Delay 2 phút
Cửa sổ cần đối chiếu: 10:03 → 10:08
```

Dashboard đang xem “last 5 minutes” lúc 10:10 thường có giai đoạn 10:05 → 10:10. Hai khoảng đó không trùng nhau.

Sau khi chọn thời gian, lọc chính xác nhóm đang điều tra. Trong multi alert monitor, một region có thể cảnh báo trong khi tổng hoặc trung bình toàn bộ service vẫn thấp. Trạng thái của một nhóm không nên đối chiếu với một biểu đồ đang gộp mọi nhóm.

## 3. Đặt cấu hình hai bên cạnh nhau

Chép biểu thức hiệu lực và các tùy chọn liên quan vào một bảng điều tra. Đây là thao tác đọc và đối chiếu; chưa cần chỉnh monitor.

| Thành phần | Dashboard hoặc widget | Monitor |
|---|---|---|
| Nguồn dữ liệu | Metric, logs, spans hay nguồn khác | Metric monitor hay loại khác |
| Tên metric | Tên đầy đủ, không chỉ alias | Tên đầy đủ trong query |
| Scope | Bộ lọc sau khi thay biến template | Bộ lọc tường minh của monitor |
| Nhóm | Các khóa sau `by` và nhóm đang xem | Các khóa nhóm và nhóm cảnh báo |
| Tổng hợp theo nguồn | avg, sum, min, max hoặc phép phù hợp | Phép tương ứng trong query |
| Khoảng thời gian | Global time hay thời gian riêng của widget | Cửa sổ đánh giá và delay |
| Tổng hợp theo thời gian | Rollup và phép giảm của widget | Hàm đánh giá như avg hoặc max |
| Modifier và hàm | as_count, as_rate, fill, formula... | Toàn bộ modifier và công thức |
| Đơn vị | Raw unit, đổi đơn vị, nhân phần trăm | Đơn vị thực của ngưỡng |
| Dữ liệu thiếu | Hàm mặc định, nội suy, cách vẽ | Missing data, full window |
| Trạng thái | Màu theo điều kiện widget nếu có | Threshold, recovery, delay nhóm |

Một alias như “Checkout CPU” không chứng minh hai nơi dùng cùng metric hoặc cùng scope. Đọc biểu thức và cấu hình phía dưới nhãn.

Không đối chiếu metric APM tự sinh với một metric tùy chỉnh cùng mô tả rồi mặc định chúng có cùng sampling, loại dữ liệu hoặc ranh giới đo. Trước tiên xác nhận hai nguồn thực sự đo cùng đại lượng.

## 4. Kiểm tra tag và biến dashboard

Dashboard thường dùng biến như `$env`, `$service` hoặc `$region`. Monitor có thể dùng một scope cố định. Giá trị mặc định hoặc lựa chọn của người xem dashboard có thể khiến phạm vi thay đổi.

Ví dụ dashboard:

```text
avg:learning.checkout.queue.depth{$env,$service} by {region}
```

Monitor:

```text
avg(last_5m):avg:learning.checkout.queue.depth{env:prod,service:checkout-api} by {region} > 25
```

Để đối chiếu, thay biến bằng chính giá trị hiệu lực đang chọn. Kiểm tra widget có được áp dụng biến đó không, thay vì chỉ nhìn bộ chọn ở đầu trang. Template variables có thể áp dụng cho các widget được lựa chọn. [Template Variables](https://docs.datadoghq.com/dashboards/template_variables/).

Một số chênh lệch tag dễ gặp:

- Dashboard chọn mọi môi trường, monitor chỉ production.
- Dashboard chỉ chọn version mới, monitor gồm cả version cũ.
- Dashboard gộp các region, monitor cảnh báo từng region.
- Một khóa nhóm thiếu trên một số metric tạo giá trị N/A trong dashboard.
- Một tag được gửi vào hệ thống nhưng không còn queryable theo cấu hình quản trị metric.

Nếu metric thiếu khóa mà monitor cần nhóm theo, các nhóm xuất hiện trong dashboard không nhất thiết được monitor đánh giá theo cùng cách. Kiểm tra tag thực tế của nguồn thay vì thêm wildcard để làm hết lỗi. [Troubleshooting Monitor Alerts](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/).

## 5. Phân biệt ba phép tổng hợp

Một truy vấn có thể chứa nhiều lớp tổng hợp:

```text
avg(last_5m):max:learning.checkout.queue.depth{env:prod,service:checkout-api} by {region} > 25
```

| Phần | Câu hỏi |
|---|---|
| `max:` | Trong mỗi nhóm region, gộp các nguồn theo cực đại ra sao? |
| Rollup của dữ liệu | Trong từng bucket, các mẫu thời gian được gộp ra sao? |
| `avg(last_5m)` | Sau khi có chuỗi kết quả, lấy giá trị đánh giá cho cửa sổ ra sao? |

Đừng đọc `avg(last_5m):max:` thành “cực đại 5 phút”. Nó giữ ý định gộp nguồn bằng max và đánh giá chuỗi trên cửa sổ bằng avg.

Với một tập giá trị đã được căn chỉnh, không có gap và đi vào cùng một cửa sổ:

```text
10, 10, 110, 10, 10
```

Các phép giảm cho kết quả:

| Phép giảm | Giá trị |
|---|---:|
| last | 10 |
| avg | 30 |
| max | 110 |
| min | 10 |
| sum | 150 |

Ngưỡng lớn hơn 25 sẽ có kết quả khác nếu đánh giá last, avg hoặc min. Chỉ đổi tên widget để ghi “5m” không làm phép giảm của nó tự khớp monitor.

Datadog mô tả các aggregator monitor như average, maximum, minimum và sum với ý nghĩa khác nhau. Chọn phép phù hợp câu hỏi cảnh báo rồi mới so sánh số. [Monitor aggregators](https://docs.datadoghq.com/monitors/guide/monitor_aggregators/).

## 6. Ví dụ: dashboard bằng 10, monitor bằng 30

Giả sử metric gauge của cùng một nhóm có năm bucket một phút đầy đủ:

| Bucket trong cửa sổ 10:03 → 10:08 | Giá trị |
|---|---:|
| 10:03 → 10:04 | 10 |
| 10:04 → 10:05 | 10 |
| 10:05 → 10:06 | 110 |
| 10:06 → 10:07 | 10 |
| 10:07 → 10:08 | 10 |

Monitor đánh giá trung bình:

```text
(10 + 10 + 110 + 10 + 10) / 5 = 30
```

Với điều kiện `> 25`, lần đánh giá này vượt ngưỡng.

Một Query Value dùng `last` trên cùng khoảng sẽ hiển thị 10. Widget này đang trả lời “điểm cuối là bao nhiêu?”, còn monitor trả lời “trung bình cửa sổ có vượt 25 không?”.

Query Value có thể dùng last hoặc một phép giảm như avg, min, max, sum trên khoảng đã chọn; số của nó không mặc định là số tức thời. Widget cũng có thể dùng thời gian riêng thay cho global time. [Query Value Widget](https://docs.datadoghq.com/dashboards/widgets/query_value/).

Bằng chứng kết luận trong tình huống này là:

```text
Dữ liệu nguồn: khớp
Scope và nhóm: khớp
Cửa sổ: đã căn chỉnh
Phép giảm: widget last khác monitor avg
Kết luận: hai số khác nhau đúng theo cấu hình
```

Nếu dashboard muốn phản ánh điều monitor đang đánh giá, đổi widget để thể hiện phép giảm và cửa sổ tương ứng, đồng thời ghi rõ delay. Không cần nới ngưỡng monitor chỉ để nó có cùng màu với widget.

## 7. Rollup và độ phân giải có thể che một đỉnh

Dashboard kéo dài từ 15 phút sang 24 giờ có thể gộp điểm vào bucket thô hơn. Một đỉnh ngắn bị trung bình hóa trong biểu đồ dài không chứng minh monitor ở cửa sổ ngắn chưa từng thấy đỉnh đó.

Ví dụ một bucket dài chứa nhiều mẫu thấp và một mẫu cao. `.rollup(avg,...)` và `.rollup(max,...)` trả lời hai câu hỏi khác nhau. Khi điều tra, giữ time range và rollup ổn định để biết sự khác biệt đến từ đâu.

Mọi truy vấn metric đều có tổng hợp thời gian. Custom rollup còn chịu giới hạn theo truy vấn và loại hiển thị, nên yêu cầu một interval nhỏ không luôn giữ được độ phân giải đó. [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/).

Với monitor, rollup thủ công có thể tạo bucket chưa đầy hoặc lệch với cửa sổ đánh giá. Đừng sao chép một rollup dài từ dashboard vào monitor mà chưa xét cửa sổ và delay. Nếu không đủ bucket phù hợp hoặc có yêu cầu full window, đánh giá có thể thiếu dữ liệu.

Một kiểm tra hữu ích là đối chiếu monitor Source Data với dashboard thử ở cùng giai đoạn nhỏ. Nếu các dữ liệu nền đã khác, giải quyết phần truy vấn trước khi tranh luận về trạng thái cảnh báo.

## 8. Modifier và thứ tự công thức có thể làm kết quả khác nhau

Đọc đầy đủ các hậu tố như `.as_count()`, `.as_rate()`, `.fill(...)`, `default_zero(...)` và các công thức. Phần metric name và tag giống nhau chưa đủ.

Với COUNT/RATE, count theo bucket và tốc độ mỗi giây có đơn vị khác nhau. Một widget hiển thị 120 sự kiện mỗi phút không nên đối chiếu trực tiếp với ngưỡng 120 sự kiện/s.

Đặc biệt, monitor có `as_count()` có đường đánh giá riêng cho thứ tự tổng hợp và phép toán. Tổng lỗi chia tổng request không bằng trung bình các tỷ lệ theo bucket. [as_count in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/).

Ví dụ giả định hai bucket cùng scope:

| Bucket | Lỗi | Request | Tỷ lệ |
|---|---:|---:|---:|
| A | 2 | 20 | 10% |
| B | 2 | 2.000 | 0,1% |

Tổng lỗi trên tổng request:

```text
4 / 2.020 ≈ 0,198%
```

Trung bình hai tỷ lệ:

```text
(10% + 0,1%) / 2 = 5,05%
```

Nếu dashboard chọn công thức thứ hai và monitor chọn công thức thứ nhất, chênh lệch là do câu hỏi thống kê khác nhau. Để so sánh, ghi cả cách gộp theo nguồn, theo bucket và theo toàn cửa sổ.

Không chỉ bỏ `as_count()` hoặc thêm `default_zero()` để làm hai số gần nhau. Trước hết xác định cần tỷ lệ request lỗi toàn cửa sổ hay mức trung bình không trọng số của các tỷ lệ.

## 9. Đơn vị và định dạng hiển thị

Một widget có thể tự đổi 0,25 giây thành 250 ms. Monitor vẫn phải dùng ngưỡng theo đơn vị thực mà truy vấn yêu cầu.

Ví dụ:

```text
Giá trị gốc: 0,25 giây
Widget hiển thị: 250 ms
Ngưỡng mong muốn: 300 ms
Ngưỡng số theo giây: 0,3
```

Các cặp cần kiểm tra:

| Trường hợp | Sai khác dễ gặp |
|---|---|
| Giây và mili giây | Hệ số 1.000 |
| Tỷ số 0–1 và phần trăm 0–100 | Hệ số 100 |
| Byte và MiB | Đổi đơn vị hoặc custom unit không khớp |
| Sự kiện/bucket và sự kiện/s | Phụ thuộc độ dài bucket và modifier |
| Số gốc và số làm tròn | Điểm hiển thị bằng ngưỡng nhưng số thật đã vượt |

Màu nền của Query Value do conditional formatting của widget quyết định. Nó không tự đồng bộ với trạng thái monitor chỉ vì dùng cùng màu đỏ và xanh.

Nếu monitor dùng `> 25`, một điểm bằng đúng 25 không thỏa điều kiện đó. Widget làm tròn 25,04 thành 25 có thể khiến người xem tưởng monitor cảnh báo sai. Khi điều tra, xem độ chính xác đủ cao và dấu so sánh cụ thể.

## 10. Dữ liệu đến muộn và lịch sử được nhìn lại

Một lần đánh giá sử dụng dữ liệu sẵn sàng khi nó chạy. Vài phút sau, dashboard có thể đã nhận thêm dữ liệu backfill mang timestamp thuộc cùng cửa sổ quá khứ.

Vì vậy, “dashboard hiện nay có dữ liệu ở 10:05” chưa chứng minh dữ liệu đó đã sẵn sàng cho monitor lúc 10:06. Xem đặc tính độ trễ của nguồn, log thu thập và lịch sử đánh giá nếu có.

Evaluation delay giúp chờ dữ liệu đến bằng cách dịch cửa sổ lùi về quá khứ. Nó khác với việc kéo dài cửa sổ và khác với new group delay, vốn trì hoãn đánh giá nhóm mới. [Adjusting No Data alerts](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/).

Khi đo độ trễ, đừng chọn một giá trị chung cho mọi nguồn chỉ vì cùng dùng Datadog. Metric ứng dụng gửi qua Agent và metric từ một crawler cloud có thể có thời gian đến rất khác nhau.

Trong báo cáo, phân biệt “tái tính từ dữ liệu hiện có” với “giá trị của lần đánh giá lúc sự kiện xảy ra”. Hai loại bằng chứng đều hữu ích nhưng không đồng nhất.

## 11. Dữ liệu thưa và đánh giá bị bỏ qua

Dashboard có thể vẽ đường nối qua một khoảng không có mẫu. Monitor phải đánh giá các bucket thực tế cùng quy tắc dữ liệu thiếu của nó.

Những điểm cần đối chiếu:

- Nguồn có phát đều theo hợp đồng hay chỉ phát khi có sự kiện?
- Có `fill(last)`, nội suy tuyến tính hoặc zero không?
- `default_zero()` có đang đổi khoảng trống thành một kết quả bằng 0 không?
- Công thức có vế thiếu hoặc phép chia cho 0 không?
- Monitor có yêu cầu full window trong khi dữ liệu thưa không?
- Cửa sổ có đủ dài so với chu kỳ gửi không?

Nếu lần đánh giá bị skipped, monitor có thể giữ trạng thái trước. Một trạng thái ALERT đang giữ lại không nhất thiết có nghĩa giá trị mới nhất vẫn đang vượt ngưỡng. Cần đọc lịch sử đánh giá và thiết lập Missing data. [Troubleshooting Monitor Alerts](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/).

Không điền 0 chỉ để monitor chuyển xanh. Đối với heartbeat, khoảng thiếu là thông tin quan trọng; đối với một metric sự kiện thưa có hợp đồng rõ, zero có thể phù hợp. Giữ sức khỏe telemetry là một câu hỏi riêng với giá trị nghiệp vụ.

## 12. Giá trị đã thấp hơn ngưỡng nhưng monitor chưa phục hồi

Một monitor có thể cấu hình ngưỡng phục hồi riêng để giảm flapping.

Ví dụ:

```text
Cảnh báo khi:          giá trị > 100
Phục hồi khi:          giá trị <= 80
Giá trị đánh giá mới:  90
```

Nếu monitor đã cảnh báo, giá trị 90 thấp hơn ngưỡng cảnh báo nhưng chưa qua điều kiện phục hồi. Một widget đổi xanh ở mức dưới 100 có thể vì dùng quy tắc màu khác.

Recovery threshold thêm điều kiện cho lần chuyển từ trạng thái cảnh báo về phục hồi. Đọc cả ngưỡng cảnh báo, ngưỡng warning và các ngưỡng phục hồi tương ứng. [Recovery thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/).

Cũng cần phân biệt hiện tại với quá khứ. Chấm màu trạng thái hiện tại cạnh tên nhóm không thay thế cho trạng thái tại timestamp cũ mà bạn đang điều tra.

Các tùy chọn như auto-resolve hoặc cách xử lý khi không còn dữ liệu có thể ảnh hưởng trạng thái. Chúng cần được đưa vào giải thích nếu liên quan, thay vì kết luận chỉ từ một điểm metric.

## 13. Giá trị, trạng thái và thông báo là ba bước

Nếu đã chứng minh phép đánh giá đúng nhưng người dùng vẫn nhận thông báo không mong đợi, chuyển điều tra sang lớp trạng thái và thông báo.

| Quan sát | Lớp cần kiểm tra |
|---|---|
| Evaluated Data vượt ngưỡng nhưng chưa có trạng thái ALERT | Điều kiện, nhóm, delay, cấu hình monitor |
| Trạng thái ALERT nhưng không có thông báo | Downtime, mute, routing, điều kiện trong message và cấu hình thông báo |
| Có thông báo cũ nhưng hiện tại dashboard thấp | Thời điểm gửi, cửa sổ lúc đánh giá và tiến trình phục hồi |
| Nhiều thông báo cho cùng sự cố | Nhóm thông báo, renotify và các monitor liên quan |

Không dùng việc không có email để kết luận metric chưa vượt ngưỡng. Cũng không dùng một email đã nhận từ trước để kết luận trạng thái hiện tại vẫn là ALERT.

Trong phạm vi bài này, việc so sánh số liệu kết thúc khi đã tái hiện được giá trị đánh giá. Nếu lỗi nằm ở routing hoặc thông báo, báo rõ kết luận đó và chuyển phần xử lý sang cấu hình tương ứng.

## 14. Quy trình điều tra có thể lặp lại

### Bước 1: Chọn sự kiện gốc

Chọn đúng monitor, nhóm và lần đánh giá. Ghi timestamp tuyệt đối, query hiện hành và cấu hình có hiệu lực tại thời điểm cần điều tra nếu biết.

### Bước 2: Xem dữ liệu nền của monitor

Mở Source Data, lọc nhóm cần kiểm tra. Đọc dữ liệu đó trước khi chuyển sang một dashboard tổng quan có nhiều biến.

### Bước 3: Tạo bản đối chiếu tạm thời

Trong Notebook hoặc widget lab, dùng cùng metric, scope, nhóm và modifier. Chọn thời gian tuyệt đối trùng cửa sổ sau khi tính delay. Không sửa tài sản sản phẩm trong bước tái hiện chỉ để thử các giả thuyết.

### Bước 4: Tái hiện phép giảm

Dùng các bucket thực tế của cửa sổ để kiểm tra avg, max, min, sum hoặc công thức phù hợp. Nếu có `as_count()`, xét đường đánh giá tương ứng thay vì dùng thứ tự phép tính thông thường.

### Bước 5: Đối chiếu trạng thái

Kiểm tra dấu so sánh, threshold, recovery threshold, dữ liệu thiếu và lịch sử chuyển trạng thái.

### Bước 6: Kiểm tra thông báo nếu cần

Chỉ sau khi dữ liệu và trạng thái đã rõ, kiểm tra mute, downtime, message hoặc routing khi vấn đề thực sự thuộc lớp đó.

### Bước 7: Sửa một nguyên nhân đã chứng minh

Có thể cần sửa widget để hiển thị cùng ý nghĩa, sửa tag thiếu, chọn aggregator đúng hoặc điều chỉnh delay dựa trên độ trễ đo được. Giữ một thay đổi có phạm vi rõ để có thể đánh giá hiệu quả.

Không bắt đầu bằng việc nới ngưỡng hoặc xóa một hàm mà chưa biết nó đang đóng vai trò gì. Mục đích là giữ cảnh báo phản ánh câu hỏi vận hành mong muốn.

## 15. Bài thực hành với dữ liệu lab

Dùng một gauge lab có thể tạo mức thấp, một đỉnh và mức thấp trở lại. Giữ đơn vị và tag ổn định.

1. Tạo một timeseries xem dữ liệu của một nhóm.
2. Tạo Query Value lấy last và một Query Value lấy avg trên cùng cửa sổ.
3. Dùng chuỗi năm bucket 10, 10, 110, 10, 10 để giải thích các kết quả 10 và 30.
4. Trong monitor lab hoặc preview, chọn avg trên cửa sổ tương ứng và ngưỡng 25.
5. Thêm một evaluation delay có chủ đích rồi tính lại khoảng tuyệt đối cần đối chiếu.
6. Chọn một nhóm khác để thấy ảnh hưởng của scope.
7. Tạo gap ngắn trong nguồn lab và quan sát dữ liệu nền, evaluated value và trạng thái.
8. Nếu dùng recovery threshold, kiểm tra một giá trị nằm giữa ngưỡng cảnh báo và phục hồi.

Không cấu hình gửi thông báo sản phẩm chỉ để thử phép tính. Preview hoặc monitor lab có phạm vi thông báo đã được kiểm soát đủ để hiểu hành vi.

Một báo cáo đối chiếu ngắn có thể dùng mẫu:

```text
Thời điểm và múi giờ:
Nhóm:
Tên metric và đơn vị:
Query dashboard sau khi thay biến:
Phép giảm của widget:
Query monitor:
Cửa sổ đánh giá:
Evaluation delay:
Khoảng tuyệt đối được so sánh:
Modifier và rollup:
Giá trị tái tính:
Giá trị Evaluated Data:
Threshold và recovery:
Khác biệt đã chứng minh:
Thay đổi cần thực hiện:
```

Điền bằng chứng cụ thể thay cho kết luận “có vẻ do rollup”. Nếu chưa chứng minh được, ghi rõ giả thuyết còn mở và phép kiểm tra tiếp theo.

## 16. Câu hỏi tự kiểm tra

- Vì sao Query Value bằng 10 và monitor bằng 30 có thể cùng đúng?
- Source Data khác Evaluated Data ở điểm nào?
- Monitor đánh giá lúc 10:10, cửa sổ 5 phút, delay 2 phút thì cần đối chiếu giai đoạn nào?
- `avg(last_5m):max:...` có hai lớp tổng hợp nào khác nhau?
- Tại sao một spike biến mất khi zoom xa không chứng minh monitor đã cảnh báo sai?
- Vì sao dữ liệu backfill nhìn thấy hiện nay chưa chứng minh nó đã có lúc monitor đánh giá?
- Khi một nhóm thiếu tag cần thiết, dashboard và monitor có thể khác nhau thế nào?
- Vì sao tỷ lệ tổng lỗi/tổng request khác trung bình tỷ lệ các bucket?
- Vì sao monitor đã xuống dưới ngưỡng cảnh báo nhưng vẫn chưa phục hồi?
- Khi giá trị và trạng thái đều đúng nhưng thông báo sai, cần chuyển điều tra sang đâu?

Một chênh lệch được giải quyết khi bạn chỉ ra được dữ liệu nào được chọn, phép tính nào tạo ra mỗi số và quy tắc nào dẫn đến trạng thái. Khi ba lớp đó đã rõ, thay đổi cấu hình sẽ có mục đích và có thể kiểm chứng.