# Giá trị NaN, dương vô cực và âm vô cực trong dữ liệu hoặc kết quả truy vấn

## Mục tiêu bài học

Prometheus lưu và xử lý sample dạng số thực. Ngoài các giá trị hữu hạn như `0`, `12.5` hoặc `-3`, dữ liệu và biểu thức PromQL có thể tạo ra ba giá trị đặc biệt: **NaN** (Not a Number), **+Inf** (dương vô cực) và **-Inf** (âm vô cực).

Những giá trị này hợp lệ trong một số tình huống theo chuẩn số thực và định dạng exposition. Tuy nhiên, chúng có thể làm thay đổi kết quả phép tính, khiến truy vấn lọc mất chuỗi, làm sai lệch percentile hoặc khiến cảnh báo không kích hoạt như dự kiến. Cần phân biệt chúng với **không có sample** và **stale marker** của Prometheus.

Sau bài học, bạn có thể:

- Giải thích ý nghĩa và nguyên nhân xuất hiện của NaN, +Inf và -Inf.
- Phân biệt sample NaN với dữ liệu thiếu và stale marker nội bộ.
- Dự đoán cách PromQL xử lý các giá trị đặc biệt trong phép toán, so sánh, aggregation và histogram quantile.
- Viết truy vấn để phát hiện giá trị bất thường và tránh phép chia không xác định.
- Thiết kế instrumentation, dashboard và alert để dữ liệu không hợp lệ không bị hiểu nhầm là hệ thống khỏe.

## 1. Ba giá trị đặc biệt là gì?

Trong số thực dấu phẩy động theo IEEE 754, ba nhóm giá trị sau có ý nghĩa khác nhau:

| Giá trị | Ý nghĩa | Ví dụ tạo ra | Cách hiểu trong metrics |
|---|---|---|---|
| **NaN** | Kết quả không phải một số hữu hạn có thể so sánh theo thứ tự thông thường | `0 / 0`, `+Inf - +Inf`, logarit của số âm | Phép tính không xác định hoặc đầu vào không hợp lệ; không đồng nghĩa dữ liệu bị thiếu |
| **+Inf** | Dương vô cực, lớn hơn mọi số hữu hạn | Số dương chia cho 0 theo IEEE 754; tràn số dương | Kết quả vượt giới hạn biểu diễn hoặc phép toán có mẫu số bằng 0 |
| **-Inf** | Âm vô cực, nhỏ hơn mọi số hữu hạn | Số âm chia cho 0; logarit của 0 | Kết quả đi về âm vô cực hoặc tràn số âm |

NaN không phải một số lớn hay nhỏ. Nó có thuộc tính quan trọng: **NaN không bằng chính nó**. Vì vậy, phép so sánh `NaN == NaN` là sai, còn `NaN != NaN` là đúng theo quy tắc IEEE 754. Các phép so sánh thứ tự như `NaN > 0` và `NaN < 0` đều sai.

`+Inf` và `-Inf` vẫn có thứ tự: `+Inf > 1000000` là đúng, `-Inf < -1000000` là đúng. Tuy vậy, một số phép toán với vô cực vẫn tạo ra NaN, chẳng hạn `+Inf - +Inf` hoặc `0 * +Inf`.

**NaN là giá trị sample, không phải metric type.** Một gauge có thể chứa sample NaN; một biểu thức PromQL có thể tạo NaN dù dữ liệu đầu vào đều là số hữu hạn. Counter cũng được lưu bằng số thực, nhưng đưa NaN hoặc vô cực vào counter thường là dấu hiệu instrumentation sai vì counter phải biểu diễn một lượng đếm hữu hạn, không âm và đơn điệu.

## 2. Giá trị đặc biệt xuất hiện từ đâu?

### 2.1. Dữ liệu do exporter hoặc ứng dụng xuất ra

Prometheus Text Format chấp nhận các sample có giá trị `NaN`, `+Inf` và `-Inf`. Ví dụ:

~~~text
# HELP sensor_reading_value Current sensor reading.
# TYPE sensor_reading_value gauge
sensor_reading_value{sensor="north"} 23.7
sensor_reading_value{sensor="south"} NaN
sensor_reading_value{sensor="east"} +Inf
sensor_reading_value{sensor="west"} -Inf
~~~

Prometheus có thể ingest những giá trị này như sample float. Việc định dạng chấp nhận một giá trị không có nghĩa đó là cách tốt để báo lỗi hoặc báo thiếu dữ liệu. OpenMetrics nêu rõ NaN không được dùng làm dấu hiệu cho dữ liệu thiếu hoặc dữ liệu xấu.

Nếu cảm biến không thể đo, exporter nên thể hiện tình trạng không có phép đo theo hợp đồng metric đã chọn, đồng thời xuất một tín hiệu chất lượng dữ liệu riêng. Không nên tự ý phát NaN cho mọi tình huống lỗi vì người dùng PromQL có thể hiểu nhầm đây là kết quả số học.

### 2.2. Phép chia cho 0 hoặc phép toán không xác định

Một số ví dụ cơ bản:

| Biểu thức | Kết quả | Giải thích |
|---|---:|---|
| `5 / 0` | `+Inf` | Số dương chia cho 0 |
| `-5 / 0` | `-Inf` | Số âm chia cho 0 |
| `0 / 0` | `NaN` | Không xác định được thương |
| `+Inf - +Inf` | `NaN` | Hiệu của hai vô cực cùng dấu |
| `0 * +Inf` | `NaN` | Tích không xác định |
| `1 / +Inf` | `0` | Nghịch đảo của vô cực dương |

Trong hệ thống giám sát, nguyên nhân phổ biến là tỷ lệ có mẫu số bằng 0. Ví dụ, trong một khoảng 5 phút không có request nào, cả số request lỗi và tổng số request đều bằng 0. Tỷ lệ `0 / 0` không phải là 0%; nó là NaN vì không có mẫu để tính tỷ lệ.

Một nguyên nhân khác là dữ liệu ngoài miền xác định. Ví dụ, `ln(0)` cho kết quả `-Inf` và `ln(x)` với `x < 0` cho kết quả `NaN`.

### 2.3. Hàm truy vấn hoặc thống kê

Một số hàm PromQL có thể trả về giá trị đặc biệt trong các trường hợp biên:

- `histogram_quantile()` trả về NaN khi histogram không có quan sát; với classic histogram, số bucket không đủ hoặc thiếu bucket `+Inf` cũng có thể làm kết quả là NaN.
- `histogram_quantile(φ, ...)` trả về `-Inf` khi `φ < 0`, `+Inf` khi `φ > 1` và NaN khi `φ` là NaN.
- `deriv()` và `predict_linear()` có thể trả NaN nếu dãy đầu vào chứa `+Inf` hoặc `-Inf` vì phép hồi quy tuyến tính không thể tạo slope/offset hữu ích từ các giá trị vô cực.
- `ln()` trả về `-Inf` cho 0, NaN cho số âm và giữ `+Inf` khi đầu vào là `+Inf`.

Vì thế, nhìn thấy NaN trong kết quả truy vấn không tự động chứng minh exporter đã gửi NaN. Cần xem cả công thức PromQL và dữ liệu đầu vào.

## 3. Đừng nhầm sample NaN với dữ liệu thiếu hoặc stale marker

Ba trạng thái có thể tạo ra biểu hiện tương tự trên dashboard nhưng có ngữ nghĩa khác nhau:

| Trạng thái | Ý nghĩa | Có sample tại thời điểm truy vấn? | Tín hiệu cần kiểm tra |
|---|---|---|---|
| **Sample có giá trị NaN** | Series tồn tại và sample có giá trị NaN | Có | Giá trị do exporter gửi hoặc phép toán PromQL tạo ra |
| **Không có sample / series không tồn tại** | Metric chưa được xuất, không có dữ liệu phù hợp hoặc series đã biến mất | Không có sample khớp | `absent()`, `absent_over_time()`, hợp đồng metric |
| **Scrape thất bại** | Prometheus không lấy được dữ liệu từ target | Metric ứng dụng có thể không có sample mới; `up` bằng 0 cho target đã được phát hiện | `up`, scrape duration, scrape error |
| **Stale marker** | Dấu nội bộ cho biết một series không còn hiện diện ở lần scrape hoặc target tương ứng | Marker không được trả trực tiếp như sample trong kết quả truy vấn thông thường | Service discovery, target health và lịch sử scrape |

### 3.1. Stale marker của Prometheus không phải NaN thông thường

Prometheus dùng một **bit pattern NaN đặc biệt** để đánh dấu stale trong TSDB. Đây là một giá trị NaN được dành riêng cho mục đích nội bộ. Nó khác với NaN thông thường do ứng dụng xuất ra hoặc phép tính số học tạo ra. TSDB xử lý stale marker trước khi trả dữ liệu cho truy vấn; marker này không được trả trực tiếp như một sample NaN bình thường.

Vì vậy:

- Sample `NaN` do exporter xuất ra vẫn là một sample có giá trị NaN.
- Stale marker biểu thị vòng đời của series, không biểu thị phép tính bị lỗi.
- PromQL không có hàm `isNaN()` chuyên dụng; có thể dùng phép so sánh `metric != metric` để phát hiện sample NaN, nhưng cách này không thay thế cơ chế stale handling.
- Một metric không có sample không đồng nghĩa với sample NaN.

### 3.2. Cách phân biệt khi điều tra

Giả sử dashboard của `temperature_celsius` hiển thị một khoảng trống:

1. Chạy truy vấn gốc `temperature_celsius` tại cùng thời điểm. Nếu series vẫn xuất hiện với giá trị NaN, dữ liệu đang có sample NaN.
2. Chạy `up{job="sensor-exporter"}`. Giá trị 0 cho thấy scrape target thất bại; giá trị 1 chỉ xác nhận scrape thành công.
3. Chạy `absent_over_time(temperature_celsius[5m])` để kiểm tra không có sample trong khoảng thời gian. Hàm này không báo thiếu nếu trong cửa sổ vẫn có sample NaN.
4. Kiểm tra target discovery, log exporter và thay đổi cấu hình nếu series đã biến mất.

Một scrape thành công không bảo đảm mọi metric ứng dụng đều có sample. Tương tự, một metric không xuất hiện không chứng minh sensor trả NaN. Phải xem trạng thái scrape và hợp đồng xuất metric riêng.

## 4. PromQL xử lý NaN và vô cực như thế nào?

### 4.1. Phép toán số học theo IEEE 754

Các phép toán số học PromQL trên scalar và float sample tuân theo quy tắc IEEE 754. Kết quả đặc biệt có thể tiếp tục lan truyền qua biểu thức:

~~~promql
# Nếu hai tổng đều bằng 0, biểu thức cho NaN.
sum(rate(request_errors_total[5m]))
/
sum(rate(requests_total[5m]))

# Logarit của giá trị gauge.
ln(sensor_reading_value)
~~~

Nếu một biểu thức trung gian tạo NaN, các phép tính tiếp theo thường tiếp tục nhận NaN theo quy tắc số thực. Ví dụ, cộng một số hữu hạn vào NaN vẫn cho NaN. Khi kết quả cuối cùng được đưa vào dashboard hoặc alert rule, cần hiểu nguồn gốc của giá trị thay vì chỉ cố ép nó về 0.

### 4.2. Toán tử so sánh có thể lọc NaN khỏi vector

Toán tử so sánh PromQL mặc định là **filter**: chỉ những phần tử thỏa điều kiện mới được giữ lại. Với NaN:

- `metric > 0` không giữ sample NaN vì so sánh thứ tự với NaN là sai.
- `metric == metric` không giữ sample NaN vì NaN không bằng chính nó.
- `metric != metric` giữ sample NaN vì NaN khác chính nó.
- Với modifier `bool`, phần tử được giữ và giá trị kết quả là 0 hoặc 1 thay vì bị lọc.

Ví dụ:

~~~promql
# Mẫu NaN sẽ không còn trong kết quả.
sensor_reading_value > 0

# Trả 1 cho sample NaN, 0 cho sample không phải NaN.
sensor_reading_value != bool sensor_reading_value

# Lọc chỉ các sample NaN; hữu ích cho truy vấn và alert.
sensor_reading_value != sensor_reading_value
~~~

Truy vấn thứ hai thuận tiện để xem trạng thái theo từng series. Truy vấn thứ ba dùng so sánh filter nên chỉ giữ các series có NaN. Nếu metric không tồn tại, cả hai truy vấn đều không tạo series cho metric đó; cần truy vấn riêng để phát hiện dữ liệu thiếu.

Đừng chỉ nhìn truy vấn ngưỡng như `sensor_reading_value > 80` rồi kết luận hệ thống bình thường khi không có cảnh báo. Sample NaN bị lọc khỏi vector và không tạo alert instance cho điều kiện đó. Hãy có alert riêng cho chất lượng dữ liệu và cho tình trạng thiếu series.

### 4.3. Phát hiện +Inf và -Inf

Có thể tạo scalar vô cực bằng phép chia cho 0 rồi so sánh với sample:

~~~promql
# Chỉ giữ sample +Inf.
sensor_reading_value == (1 / 0)

# Chỉ giữ sample -Inf.
sensor_reading_value == (-1 / 0)

# Dạng bool để hiển thị 1/0 cho từng series.
sensor_reading_value == bool (1 / 0)
~~~

Dùng truy vấn riêng cho từng metric có miền giá trị hữu hạn đã biết. Không nên áp dụng một cảnh báo chung cho mọi metric: với một số phép tính hoặc mô hình toán học, vô cực có thể là kết quả có chủ ý. Trong metrics vận hành thông thường như nhiệt độ, số request, queue depth hoặc thời gian phản hồi, vô cực thường cần được điều tra.

### 4.4. Aggregation cũng có quy tắc riêng

Không phải mọi aggregation đều xử lý NaN giống nhau:

| Hàm / toán tử | Hành vi đáng chú ý |
|---|---|
| `sum()`, `avg()` | Phép cộng/trung bình theo số thực; NaN trong đầu vào có thể làm kết quả NaN |
| `min()`, `max()` | NaN chỉ được xem là cực tiểu/cực đại nếu mọi giá trị được tổng hợp đều là NaN |
| `quantile(φ, v)` | NaN được xem là giá trị nhỏ nhất trong tập dữ liệu đầu vào |
| `count()` | Đếm số phần tử vector, không kiểm tra sample có hữu hạn hay không |

Ví dụ, `count(sensor_reading_value)` vẫn có thể đếm một series có sample NaN vì series đó có phần tử trong vector. Do đó, count series không phải là số lượng sample hữu hạn hoặc số sensor khỏe.

`quantile(0.95, ...)` có thể bị ảnh hưởng bởi NaN vì PromQL xem NaN là giá trị nhỏ nhất. Nếu muốn percentile có ý nghĩa, phải loại bỏ hoặc xử lý nguồn NaN theo quy tắc nghiệp vụ trước khi tính.

### 4.5. Histogram quantile và giá trị biên

Với classic histogram, bucket cao nhất bắt buộc có nhãn `le="+Inf"`. Đây là **giới hạn trên của bucket được ghi trong label**, không phải sample count có giá trị vô cực. Giá trị sample của bucket vẫn là số lượng quan sát tích lũy.

Ví dụ:

~~~text
http_request_duration_seconds_bucket{le="0.5"} 920
http_request_duration_seconds_bucket{le="1"} 980
http_request_duration_seconds_bucket{le="+Inf"} 1000
http_request_duration_seconds_count 1000
~~~

Ở đây, `"+Inf"` là chuỗi label biểu diễn bucket không có giới hạn trên. Sample value `1000` là số đếm hữu hạn.

Với `histogram_quantile()`:

- Histogram không có quan sát trả NaN.
- Classic histogram có ít hơn hai bucket hoặc thiếu bucket cao nhất `+Inf` trả NaN.
- Tham số quantile `φ < 0` trả `-Inf`; `φ > 1` trả `+Inf`; `φ` là NaN trả NaN.
- Native histogram có quan sát NaN cần được xử lý cẩn thận. Với schema exponential chuẩn, PromQL có thể xem các quan sát NaN như `+Inf` trong một số trường hợp tính quantile và phát info annotation; nếu quantile rơi phía trên mọi bucket hiện có, kết quả có thể là NaN. Điều này có thể làm percentile bị lệch và cần xử lý dữ liệu đầu vào.

Không gửi giá trị NaN như một observation của latency hoặc kích thước nếu nó không phải một phép đo hợp lệ. Quan sát NaN không đại diện cho một thời gian xử lý thực.

## 5. Viết truy vấn an toàn và giữ ngữ nghĩa dữ liệu

### 5.1. Không chia khi mẫu số không dương

Giả sử cần tính tỷ lệ lỗi request trong 5 phút. Khi không có request, tỷ lệ không được định nghĩa. Có thể chỉ trả tỷ lệ khi mẫu số dương:

~~~promql
(
  sum(rate(request_errors_total[5m]))
  /
  sum(rate(requests_total[5m]))
)
and
(
  sum(rate(requests_total[5m])) > 0
)
~~~

Hai vế aggregation đều trả vector với cùng bộ nhãn rỗng nên toán tử `and` giữ kết quả tỷ lệ khi điều kiện mẫu số đúng. Khi không có lưu lượng, kết quả không có series. Điều này có ngữ nghĩa khác với ép tỷ lệ thành 0.

Nếu dashboard cần hiển thị 0 khi không có request, chỉ làm điều đó khi yêu cầu sản phẩm định nghĩa rõ “không có request” phải được trình bày là 0. Đồng thời giữ một panel hoặc cảnh báo riêng để nhận biết no data. Không dùng giá trị 0 để che giấu việc scrape thất bại hoặc metric biến mất.

### 5.2. Dùng tín hiệu chất lượng dữ liệu tách biệt

Thay vì đưa NaN vào metric nghiệp vụ để biểu thị lỗi, exporter có thể xuất các metric độc lập:

~~~text
# HELP sensor_reading_value Current finite sensor reading.
# TYPE sensor_reading_value gauge
sensor_reading_value{sensor="north"} 23.7

# HELP sensor_reading_valid Whether the latest reading is valid (1) or invalid (0).
# TYPE sensor_reading_valid gauge
sensor_reading_valid{sensor="north"} 1
sensor_reading_valid{sensor="south"} 0

# HELP sensor_reading_errors_total Invalid readings observed by the exporter.
# TYPE sensor_reading_errors_total counter
sensor_reading_errors_total{sensor="south",reason="out_of_range"} 3
~~~

Metric `sensor_reading_valid` chỉ có hai giá trị hữu hạn 0/1. Counter lỗi ghi số lần lỗi theo nhóm lý do hữu hạn; không gắn nội dung lỗi động hoặc ID từng sự kiện vào label. Nếu không có phép đo, exporter cần quy định rõ có giữ giá trị cũ kèm trạng thái stale/invalid, bỏ sample, hay xuất một gauge tuổi dữ liệu. Cách làm phải nhất quán và được ghi trong HELP/documentation.

Có thể cảnh báo khi sensor không hợp lệ:

~~~promql
sensor_reading_valid == 0
~~~

Và phát hiện không có trạng thái mới:

~~~promql
absent_over_time(sensor_reading_valid[5m])
~~~

Hai truy vấn này phục vụ hai tình huống khác nhau: một series có mặt và báo invalid; một series không có sample trong khoảng thời gian.

### 5.3. Không biến giá trị vô cực thành số hữu hạn một cách mù quáng

Các hàm như `clamp_max()` hoặc `clamp_min()` có thể giới hạn giá trị. Tuy nhiên, clamp chỉ nên được dùng khi giới hạn có ý nghĩa trong miền dữ liệu. Ví dụ, giới hạn phần trăm sử dụng CPU trong [0, 100] có thể hợp lý nếu định nghĩa metric cho phép; ép mọi giá trị vô cực về 100 có thể che lỗi phép chia hoặc lỗi exporter.

Trước khi clamp, cần xác định:

- Giá trị vô cực là kết quả hợp lệ theo định nghĩa hay là lỗi dữ liệu?
- Nếu giới hạn giá trị, dashboard có còn phân biệt được “đạt mức trần” và “đã phát sinh lỗi số học” không?
- Có metric riêng để đếm lỗi hoặc đánh dấu trạng thái không hợp lệ chưa?
- Cảnh báo có cần phát hiện raw value trước khi clamp không?

Giữ raw metric hoặc tín hiệu chất lượng dữ liệu riêng giúp điều tra nguyên nhân sau này.

## 6. Cảnh báo và dashboard

### 6.1. Tạo alert riêng cho NaN và vô cực

Ví dụ rule phát hiện NaN:

~~~yaml
groups:
  - name: metric-data-quality
    rules:
      - alert: SensorReadingIsNaN
        expr: sensor_reading_value != sensor_reading_value
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Sensor reading is NaN"
          description: "Metric đang có sample NaN; kiểm tra exporter và phép tính đầu vào."

      - alert: SensorReadingIsPositiveInfinity
        expr: sensor_reading_value == (1 / 0)
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Sensor reading is +Inf"
          description: "Metric đang có sample dương vô cực."

      - alert: SensorReadingIsNegativeInfinity
        expr: sensor_reading_value == (-1 / 0)
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Sensor reading is -Inf"
          description: "Metric đang có sample âm vô cực."
~~~

Các biểu thức so sánh không dùng `bool` để lọc chỉ những series bất thường. Trong alerting rule, một phần tử còn tồn tại trong vector kết quả là một alert instance; do đó không dùng biểu thức `metric != bool metric` trực tiếp làm alert nếu không lọc tiếp, vì biểu thức đó cũng trả sample 0 cho các giá trị bình thường.

Những rule trên chỉ phù hợp với metric có miền hợp lệ là số hữu hạn. Nếu metric được định nghĩa để chứa vô cực hợp lệ, không nên cảnh báo vô điều kiện.

### 6.2. Theo dõi cả ba lớp: scrape, presence và value

Một dashboard vận hành tốt nên có panel riêng cho:

1. **Scrape health:** `up`, scrape duration, số target discovered và scrape error.
2. **Metric presence:** `absent()` hoặc `absent_over_time()` cho các metric quan trọng.
3. **Value quality:** truy vấn phát hiện NaN và ±Inf, hoặc metric validity do exporter xuất.
4. **Business/system signal:** giá trị hữu hạn thực tế, tỷ lệ, độ trễ hoặc queue depth sau khi đã kiểm tra chất lượng.

Một panel trống không cho biết nguyên nhân duy nhất. Nó có thể do series không tồn tại, sample đã stale, truy vấn lọc phần tử, dữ liệu NaN được visualization xử lý như khoảng trống hoặc lỗi data source. Khi xem Grafana, mở query inspector hoặc chạy truy vấn trực tiếp trong Prometheus expression browser để phân biệt kết quả truy vấn với cách panel hiển thị.

### 6.3. Đừng dùng no data như zero

Trong Grafana, lựa chọn hiển thị no data, null hoặc giá trị thay thế phụ thuộc cấu hình panel và data source. Trước khi cấu hình thay thế bằng 0, hãy xác định ý nghĩa:

- **Zero:** có dữ liệu và giá trị đo thực sự bằng 0.
- **No data:** không có sample để trả lời câu hỏi tại thời điểm đó.
- **NaN:** có sample nhưng giá trị không xác định theo số thực.
- **Infinity:** có sample nhưng giá trị không hữu hạn.

Nếu gộp các trạng thái này thành 0, dashboard có thể báo “không có lỗi” trong khi hệ thống thực tế đang mất telemetry hoặc phép tính bị lỗi.

## 7. Nguyên tắc thiết kế instrumentation

- **Giữ counter hữu hạn và đơn điệu.** Counter biểu diễn số lượng sự kiện, không biểu diễn kết quả tính toán không xác định.
- **Chỉ xuất gauge đặc biệt khi ngữ nghĩa rõ ràng.** Nếu NaN/Inf không phải giá trị đo hợp lệ, dùng validity gauge hoặc error counter riêng.
- **Kiểm tra mẫu số và miền đầu vào.** Với phép tính tỷ lệ, xác định hành vi khi mẫu số bằng 0; với logarit, căn bậc hai và hàm toán học khác, kiểm tra miền xác định.
- **Dùng đơn vị và HELP rõ ràng.** Người dùng cần biết giá trị là nhiệt độ, giây, byte, phần trăm hay tỷ lệ. Một giá trị hữu hạn nhưng sai đơn vị cũng có thể nguy hiểm như NaN.
- **Giữ nhãn có cardinality thấp.** Phân loại nguyên nhân bằng tập nhãn hữu hạn như `reason="timeout"` hoặc `reason="out_of_range"`; không đưa message lỗi, ID request hay payload vào label.
- **Không giả định mọi backend hiển thị giống nhau.** Prometheus API, remote storage, Grafana và thư viện xử lý dữ liệu có thể biểu diễn special values khác nhau; kiểm tra đường đi end-to-end.
- **Theo dõi chất lượng trước khi tổng hợp.** Khi một nhóm series có NaN hoặc Inf, hãy xác định nguồn và xử lý theo hợp đồng dữ liệu trước khi tính average, quantile hay recording rule.

## 8. Tình huống thực hành

### Tình huống A — Tỷ lệ lỗi biến mất khỏi dashboard khi không có traffic

Dashboard dùng:

~~~promql
sum(rate(api_errors_total[5m]))
/
sum(rate(api_requests_total[5m]))
~~~

Trong một khoảng không có request, nếu hai counter vẫn được xuất và cả hai rate bằng 0 thì tỷ lệ thành NaN. Nếu series chưa từng được xuất, biểu thức có thể trả vector rỗng thay vì NaN. Một panel khác có thể hiển thị khoảng trống; alert dựa trên `error_ratio > 0.05` không có alert instance vì so sánh với NaN là sai.

**Cách xử lý:** giữ điều kiện mẫu số dương như phần 5.1, hiển thị no data có chủ ý, và theo dõi riêng scrape health. Không đổi NaN thành 0 nếu mục tiêu là phân biệt “không có request” với “tỷ lệ lỗi bằng 0”.

### Tình huống B — Sensor gửi NaN khi mất kết nối

Exporter vẫn scrape thành công và trả:

~~~text
sensor_reading_value{sensor="north"} NaN
~~~

`up` vẫn bằng 1 vì endpoint trả lời bình thường. `absent(sensor_reading_value)` cũng không phát hiện thiếu metric vì series vẫn tồn tại.

**Cách xử lý:** sửa hợp đồng exporter để xuất trạng thái hợp lệ riêng, ví dụ `sensor_reading_valid`, và tăng `sensor_reading_errors_total`. Dùng `sensor_reading_value != sensor_reading_value` để phát hiện sample NaN trong giai đoạn chuyển tiếp.

### Tình huống C — p95 latency trở thành NaN

Một nhóm target mới được triển khai nhưng chưa có request. Histogram có zero observations trong cửa sổ truy vấn; `histogram_quantile()` trả NaN.

**Cách xử lý:** xem count/rate của histogram cùng thời điểm, phân biệt target mới chưa có traffic với scrape lỗi, và chỉ hiển thị p95 khi có đủ observations theo yêu cầu của dashboard. Không coi NaN là latency bằng 0 giây.

### Tình huống D — Dùng vô cực để báo lỗi phép chia

Một exporter tính `current_connections / max_connections`. Khi `max_connections` bằng 0, kết quả có thể là NaN hoặc ±Inf tùy tử số và quy tắc số học. Dashboard chỉ hiển thị tỷ lệ vượt ngưỡng.

**Cách xử lý:** kiểm tra mẫu số ở ứng dụng hoặc trong PromQL; xuất metric trạng thái cấu hình/validity riêng; tạo alert cho mẫu số không hợp lệ. Chỉ clamp tỷ lệ khi giới hạn có ý nghĩa và vẫn giữ khả năng phát hiện lỗi nguồn.

## 9. Checklist kiểm tra trước khi đưa vào production

- [ ] Đã xác định NaN, +Inf và -Inf có thể xuất hiện ở metric nào và do phép tính nào tạo ra.
- [ ] Đã phân biệt sample NaN thông thường với stale marker nội bộ, series absent và scrape failure.
- [ ] Counter chỉ chứa giá trị đếm hợp lệ, hữu hạn và không âm.
- [ ] Mẫu số bằng 0 và dữ liệu ngoài miền xác định có quy tắc xử lý rõ ràng.
- [ ] Dashboard không tự động thay mọi no data hoặc NaN bằng 0 nếu điều đó làm sai ngữ nghĩa.
- [ ] Có truy vấn phát hiện NaN và ±Inf cho các metric cần hữu hạn.
- [ ] Có cảnh báo riêng cho scrape failure, metric absent và invalid value.
- [ ] Histogram/summary không nhận observation NaN ngoài chủ ý; quantile được kiểm tra cùng count.
- [ ] Các phép aggregation và recording rule được đánh giá với trường hợp đầu vào có special values.
- [ ] Đã kiểm tra cách special values đi qua Prometheus, remote storage và Grafana trong môi trường thực.

**Tiêu chí vận hành:** NaN và vô cực là các giá trị số thực có thể xuất hiện hợp lệ trong dữ liệu hoặc kết quả PromQL. Hãy giữ nguyên ngữ nghĩa của chúng khi điều tra, phát hiện bằng truy vấn phù hợp, và xử lý nguyên nhân ở nơi tạo dữ liệu. Khi cần biểu diễn “không có phép đo” hoặc “phép đo không hợp lệ”, hãy dùng cơ chế presence/validity rõ ràng thay vì mã hóa tất cả thành NaN.

## Tài liệu tham khảo

- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/)
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Native Histograms: staleness markers and special values](https://prometheus.io/docs/specs/native_histograms/)
- [OpenMetrics — Specification](https://github.com/prometheus/OpenMetrics/blob/main/specification/OpenMetrics.md)
