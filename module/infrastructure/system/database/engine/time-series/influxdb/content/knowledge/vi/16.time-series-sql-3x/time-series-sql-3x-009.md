# Phân vị, độ lệch và thống kê chuỗi theo hàm được hỗ trợ

## Mục tiêu: đọc phân bố dữ liệu thay vì chỉ nhìn giá trị trung bình

Một dashboard giám sát API có thể cho thấy độ trễ trung bình chỉ 80 ms, nhưng người dùng vẫn thường xuyên gặp request chậm vài giây. Một cảm biến rung có trung bình ổn định nhưng đôi lúc xuất hiện các đỉnh bất thường. Một cụm máy có cùng CPU trung bình nhưng mức dao động giữa các host rất khác nhau. Những tình huống này cần nhiều hơn `AVG()`:

- **Phân vị (percentile)** cho biết ngưỡng mà một tỷ lệ quan sát nằm ở hoặc dưới ngưỡng đó. P95 thường dùng để theo dõi phần đuôi độ trễ.
- **Median (trung vị)** mô tả giá trị ở giữa và ít bị kéo bởi một số outlier hơn mean.
- **Variance và standard deviation** mô tả mức phân tán của dữ liệu quanh mean.
- **Window functions** tính thống kê theo từng nhóm hoặc khung thời gian mà vẫn giữ từng hàng để quan sát sự thay đổi.
- **DATE_BIN()** chia chuỗi thời gian thành các bucket cố định, cho phép tính p95, median và độ lệch riêng cho từng khoảng.

Bài này thuộc chương **SQL thời gian (3.x)** của module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Ví dụ tập trung vào SQL của InfluxDB 3 Core và các hàm được tài liệu Core công bố. Tập hàm có thể khác theo edition và phiên bản; hãy kiểm tra tài liệu đúng môi trường trước khi đưa truy vấn vào production.

Sau bài học, bạn có thể:

1. Phân biệt percentile threshold với percentile rank của từng hàng.
2. Tính P50, P90, P95, P99 bằng các hàm percentile được hỗ trợ.
3. Chọn median chính xác hoặc approximate percentile phù hợp với kích thước dữ liệu.
4. Chọn `stddev_pop()` hay `stddev_samp()` theo ý nghĩa tập dữ liệu.
5. Tính thống kê theo thiết bị, site và time bucket bằng `GROUP BY`.
6. Dùng `OVER (PARTITION BY ... ORDER BY ...)` để tính thống kê theo cửa sổ mà không gộp mất từng point.
7. Diễn giải đúng độ phủ mẫu, outlier, NULL, đơn vị và chi phí của phép thống kê.

## 1. Vì sao mean chưa đủ?

Giả sử một API ghi độ trễ của 10 request (ms):

```text
18, 20, 21, 22, 23, 24, 25, 27, 31, 900
```

Mean là 111,1 ms vì request cuối có độ trễ 900 ms kéo trung bình lên. Median là trung bình của hai giá trị giữa, bằng 23,5 ms. Hai số đo kể hai câu chuyện khác nhau:

- Mean phản ánh tổng mức độ lớn của tất cả quan sát và nhạy với giá trị cực đoan.
- Median phản ánh vị trí giữa của phân bố và bền vững hơn trước một số outlier.
- P95/P99 tập trung vào phần đuôi phân bố, hữu ích khi muốn biết trải nghiệm của nhóm request chậm.
- Standard deviation cho biết các quan sát phân tán xa hay gần mean đến mức nào.

| Thống kê | Câu hỏi | Cách diễn giải |
|---|---|---|
| `AVG()` / `MEAN()` | Giá trị trung bình là bao nhiêu? | Mean của các quan sát |
| `MEDIAN()` | Giá trị ở giữa là bao nhiêu? | Trung vị |
| P95 | Ngưỡng nào bao phủ khoảng 95% quan sát? | Khoảng 5% quan sát ở phía trên ngưỡng |
| P99 | Ngưỡng nào bao phủ khoảng 99% quan sát? | Nhìn phần đuôi rất chậm/cực trị |
| `STDDEV_POP()` | Mức phân tán của toàn bộ tập đang xét? | Độ lệch chuẩn tổng thể |
| `STDDEV_SAMP()` | Mức phân tán ước lượng từ mẫu? | Độ lệch chuẩn mẫu |

Không có một thống kê duy nhất tốt nhất cho mọi câu hỏi. Dashboard vận hành thường cần kết hợp p95, median, mean, sample count và một chỉ số phân tán để tránh diễn giải sai.

## 2. Percentile là gì?

Percentile (phân vị) chia phân bố đã sắp xếp thành 100 phần theo vị trí tương đối. P95 là giá trị ngưỡng mà khoảng 95% quan sát nằm ở hoặc dưới nó, còn khoảng 5% nằm phía trên. P50 tương ứng median theo định nghĩa vị trí.

Ví dụ độ trễ request:

| Chỉ số | Giá trị minh họa | Ý nghĩa |
|---|---:|---|
| P50 | 42 ms | Một nửa request không vượt 42 ms |
| P90 | 115 ms | Khoảng 90% request không vượt 115 ms |
| P95 | 180 ms | Khoảng 95% request không vượt 180 ms |
| P99 | 640 ms | Khoảng 99% request không vượt 640 ms |

Các số trên là ví dụ minh họa. Khi percentile được ước lượng, ngưỡng không nhất thiết khớp chính xác với một quan sát thực tế; cách nội suy và thuật toán ảnh hưởng kết quả.

### 2.1. P95 không có nghĩa là 95% thời gian hệ thống tốt

P95 tính trên **tập quan sát được chọn**. Nếu query lọc `service = 'checkout'` trong một khoảng 5 phút, P95 mô tả phân bố độ trễ của các request checkout có mặt trong tập đó. Nó không tự nói:

- 95% thời gian trong ngày hệ thống đáp ứng tốt.
- 95% người dùng hài lòng.
- 95% thiết bị đang hoạt động.
- 95% mọi request của toàn hệ thống đều nằm dưới ngưỡng, nếu query đã lọc mất một số dịch vụ hoặc loại request.

Luôn xác định population: request nào, thiết bị nào, site nào, khoảng thời gian nào và điều kiện loại trừ nào.

### 2.2. Percentile khác percentile rank

Hai khái niệm thường bị nhầm:

- `APPROX_PERCENTILE_CONT(0.95)`: trả về **giá trị ngưỡng** P95 của tập.
- `PERCENT_RANK()` hoặc `CUME_DIST()`: trả về **vị trí tương đối của từng hàng** trong phân bố.

Nếu cần biết P95 latency là bao nhiêu millisecond, dùng hàm percentile aggregate. Nếu cần gắn mỗi quan sát với thứ hạng tương đối của nó trong một nhóm, dùng window ranking function.

## 3. Các hàm percentile và thống kê được InfluxDB 3 Core hỗ trợ

Tài liệu SQL aggregate của InfluxDB 3 Core liệt kê các hàm liên quan trực tiếp:

| Hàm | Vai trò | Ghi chú |
|---|---|---|
| `median(expression)` | Trung vị | Aggregate median được hỗ trợ |
| `approx_median(expression)` | Trung vị xấp xỉ | Alias của approximate percentile tại 0,5 |
| `approx_percentile_cont(p) WITHIN GROUP (ORDER BY expression)` | Phân vị xấp xỉ | Dùng t-digest; `p` nằm trong `[0, 1]` |
| `approx_percentile_cont_with_weight(weight, p) WITHIN GROUP (ORDER BY expression)` | Phân vị xấp xỉ có trọng số | Dùng khi mỗi giá trị đại diện cho số quan sát khác nhau |
| `stddev(expression)` | Độ lệch chuẩn | Có biến thể tổng thể/mẫu tường minh |
| `stddev_pop(expression)` | Độ lệch chuẩn tổng thể | Chia theo kích thước tổng thể |
| `stddev_samp(expression)` | Độ lệch chuẩn mẫu | Ước lượng độ phân tán của tổng thể từ mẫu |
| `var(expression)` | Phương sai | Có biến thể population/sample |
| `var_pop(expression)` | Phương sai tổng thể | Bình phương độ lệch chuẩn tổng thể |
| `var_samp(expression)` | Phương sai mẫu | Bình phương độ lệch chuẩn mẫu |

Các hàm `approx_percentile_cont` và `approx_percentile_cont_with_weight` dùng cú pháp ordered-set aggregate `WITHIN GROUP (ORDER BY ...)`. Không thay chúng bằng cú pháp của InfluxQL hoặc của một SQL engine khác nếu chưa kiểm tra.

**Phạm vi hỗ trợ:** danh sách trên dựa vào tài liệu InfluxDB 3 Core. Không suy rằng mọi hàm đều có mặt trong InfluxDB 1.x, InfluxDB 2.x, InfluxDB 3 Enterprise hay các dịch vụ Cloud với cùng cú pháp và cùng phiên bản runtime.

## 4. Tính percentile xấp xỉ bằng t-digest

### 4.1. Cú pháp

```sql
approx_percentile_cont(percentile [, centroids])
    WITHIN GROUP (ORDER BY expression)
```

Trong đó:

- `percentile`: tỷ lệ từ `0` đến `1`, không phải thang `0` đến `100`.
- `centroids`: số centroid dùng trong t-digest; mặc định là `100`.
- `expression`: cột hoặc biểu thức số cần tính phân vị.

Ví dụ:

```sql
SELECT
    approx_percentile_cont(0.50)
        WITHIN GROUP (ORDER BY latency_ms) AS p50_ms,
    approx_percentile_cont(0.95)
        WITHIN GROUP (ORDER BY latency_ms) AS p95_ms,
    approx_percentile_cont(0.99)
        WITHIN GROUP (ORDER BY latency_ms) AS p99_ms
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND latency_ms IS NOT NULL;
```

Kết quả là một hàng aggregate cho tập request đã lọc. Các cột p50, p95, p99 có cùng đơn vị với `latency_ms`.

### 4.2. Vì sao là xấp xỉ?

t-digest là cấu trúc tóm tắt phân bố giúp tính percentile trên nhiều giá trị mà không cần sắp xếp và giữ toàn bộ dữ liệu thô như một phép tính exact đơn giản. Hàm trả kết quả xấp xỉ; độ chính xác phụ thuộc dữ liệu và cấu hình centroid.

Theo tài liệu Core:

- Mặc định dùng `100` centroids.
- Tăng số centroids có thể tăng độ chính xác của kết quả.
- Tăng centroids cần thêm bộ nhớ để tính toán.
- Nếu số giá trị duy nhất không vượt số centroids, có thể kỳ vọng kết quả exact.

Không diễn giải `centroids = 200` thành “độ chính xác 200%” hoặc một sai số phần trăm cố định. Đây là tham số kích thước cấu trúc t-digest, không phải cam kết percentile sai lệch tối đa.

### 4.3. Chọn số centroid

| Cấu hình | Đánh đổi | Khi nào thử |
|---|---|---|
| Mặc định `100` | Ít bộ nhớ hơn, độ chính xác phù hợp nhiều dashboard | Bắt đầu đo baseline |
| `200` hoặc `300` | Có thể cải thiện độ chính xác, dùng thêm bộ nhớ | P95/P99 nhạy với quyết định vận hành |
| Cao hơn nữa | Chi phí tăng; mức cải thiện cần đo thực tế | Chỉ khi benchmark chứng minh cần thiết |

Ví dụ chỉ định 200 centroids:

```sql
SELECT
    approx_percentile_cont(0.99, 200)
        WITHIN GROUP (ORDER BY latency_ms) AS p99_ms
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND latency_ms IS NOT NULL;
```

Hãy so sánh kết quả với `median()`, sample nhỏ có thể sắp xếp và kiểm tra trực tiếp, hoặc một pipeline phân tích độc lập trên cùng tập dữ liệu. Dùng cùng filter, cùng khoảng thời gian và cùng cách xử lý NULL khi so sánh.

### 4.4. Median và approximate median

`median(expression)` trả median; `approx_median(expression)` là alias của `approx_percentile_cont(0.5) WITHIN GROUP (ORDER BY expression)`.

```sql
SELECT
    median(latency_ms) AS median_ms,
    approx_median(latency_ms) AS approx_median_ms
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND latency_ms IS NOT NULL;
```

Median phù hợp khi cần một thống kê trung tâm ít nhạy với outlier. Approximate median phù hợp khi muốn dùng cùng họ thuật toán t-digest với percentile xấp xỉ. Đừng coi hai giá trị bắt buộc giống nhau trên tập lớn.

### 4.5. Percentile có trọng số

Một số pipeline ghi histogram đã gộp: mỗi hàng chứa một giá trị đại diện và số lượng quan sát tương ứng. Có thể dùng `approx_percentile_cont_with_weight()` nếu trọng số thật sự biểu diễn số lần giá trị xuất hiện:

```sql
SELECT
    service,
    approx_percentile_cont_with_weight(
        request_count,
        0.95
    ) WITHIN GROUP (ORDER BY bucket_upper_ms) AS weighted_p95_ms
FROM latency_histogram
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND request_count > 0
GROUP BY service;
```

Trong ví dụ, `request_count` là số quan sát được đại diện bởi `bucket_upper_ms`. Đây chỉ là xấp xỉ theo giá trị đại diện của bucket; nó không khôi phục được phân bố bên trong bucket đã bị gộp. Không dùng một cột trọng số tùy ý như CPU, số byte hay thời lượng để thay cho số lần quan sát nếu không có định nghĩa thống kê rõ ràng.

## 5. Độ lệch chuẩn và phương sai

### 5.1. Độ lệch chuẩn biểu diễn điều gì?

Standard deviation (độ lệch chuẩn) đo mức phân tán của các giá trị quanh mean. Độ lệch chuẩn nhỏ nghĩa là các quan sát thường nằm gần mean; độ lệch chuẩn lớn nghĩa là chúng phân tán rộng hơn.

Ví dụ hai cảm biến đều có mean 25°C:

| Cảm biến | Các giá trị | Mean | Độ phân tán |
|---|---|---:|---|
| sensor-A | 24.8, 25.0, 25.1, 25.1 | 25.0 | Thấp |
| sensor-B | 18.0, 23.0, 27.0, 32.0 | 25.0 | Cao |

Chỉ nhìn mean sẽ bỏ qua việc sensor-B dao động mạnh hơn nhiều.

### 5.2. Population standard deviation

Nếu dữ liệu trong query là toàn bộ tập quan sát mà câu hỏi muốn mô tả, dùng `stddev_pop(expression)`.

\[
\sigma = \sqrt{\frac{\sum_{i=1}^{N}(x_i-\mu)^2}{N}}
\]

Trong đó `N` là số quan sát của tổng thể và `μ` là mean của tổng thể đó.

### 5.3. Sample standard deviation

Nếu dữ liệu là một mẫu dùng để ước lượng độ phân tán của một quá trình rộng hơn, dùng `stddev_samp(expression)`.

\[
s = \sqrt{\frac{\sum_{i=1}^{n}(x_i-\bar{x})^2}{n-1}}
\]

Mẫu số `n - 1` hiệu chỉnh ước lượng phương sai mẫu. Với cùng tập dữ liệu có ít nhất hai giá trị, sample standard deviation thường lớn hơn population standard deviation một chút.

Một frame chỉ có một giá trị hợp lệ không đủ để ước lượng sample standard deviation; kết quả có thể là NULL. Khi xây dựng cảnh báo rolling SD, nên kiểm tra số mẫu tối thiểu trong frame trước khi đánh giá độ ổn định.

### 5.4. Chọn hàm rõ ràng

| Hàm | Diễn giải | Ví dụ |
|---|---|---|
| `stddev_pop(cpu_pct)` | Độ lệch chuẩn của tất cả mẫu CPU trong bucket đang xét | Tất cả lần đo trong bucket là tập cần mô tả |
| `stddev_samp(cpu_pct)` | Ước lượng độ lệch chuẩn của quá trình CPU từ các lần đo | Các lần đo là mẫu của hành vi rộng hơn |
| `var_pop(cpu_pct)` | Phương sai tổng thể | Đơn vị là bình phương đơn vị gốc |
| `var_samp(cpu_pct)` | Phương sai mẫu | Đơn vị là bình phương đơn vị gốc |
| `stddev(cpu_pct)` | Độ lệch chuẩn tổng quát được cung cấp | Dùng biến thể pop/samp tường minh khi ý nghĩa quan trọng |

Tài liệu Core cung cấp cả `stddev`, `stddev_pop`, `stddev_samp`, `var`, `var_pop` và `var_samp`. Trong báo cáo có ý nghĩa thống kê, ưu tiên tên `_pop` hoặc `_samp` để người đọc biết rõ giả định.

### 5.5. Đơn vị và cách đọc

Nếu `cpu_pct` đo theo phần trăm:

- Mean có đơn vị phần trăm CPU.
- Standard deviation cũng có đơn vị điểm phần trăm CPU.
- Variance có đơn vị bình phương điểm phần trăm.

Nếu latency đo bằng millisecond:

- `stddev_samp(latency_ms)` có đơn vị millisecond.
- `var_samp(latency_ms)` có đơn vị millisecond bình phương.

Không so sánh trực tiếp variance của hai field có đơn vị khác nhau. Để diễn giải, standard deviation thường trực quan hơn vì cùng đơn vị với dữ liệu gốc.

### 5.6. Standard deviation không phải thước đo outlier hoàn hảo

Độ lệch chuẩn nhạy với outlier vì nó bình phương khoảng cách tới mean. Nếu phân bố lệch mạnh hoặc có đuôi dài (như latency), hãy xem thêm median và percentile. Một hệ thống có p99 rất cao có thể có standard deviation lớn, nhưng standard deviation đơn lẻ không cho biết phần đuôi nằm ở đâu.

## 6. Kết hợp percentile và độ lệch theo thiết bị hoặc site

Aggregate function trả một hàng cho mỗi SQL group. Nếu group theo `device`, mỗi thiết bị có bộ thống kê riêng:

```sql
SELECT
    site,
    device,
    COUNT(*) AS sample_count,
    AVG(temperature_c) AS mean_c,
    median(temperature_c) AS median_c,
    approx_percentile_cont(0.95)
        WITHIN GROUP (ORDER BY temperature_c) AS p95_c,
    stddev_pop(temperature_c) AS stddev_c
FROM environment
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND temperature_c IS NOT NULL
GROUP BY site, device
ORDER BY site, device;
```

Truy vấn cung cấp mean, median, p95, standard deviation và số mẫu trong cùng một khoảng. `COUNT(*)` đếm hàng sau filter; vì `temperature_c IS NOT NULL` đã được áp dụng, số hàng này cũng là số quan sát có nhiệt độ trong tập được thống kê.

### 6.1. Không lấy trung bình các percentile để tạo percentile tổng

Giả sử hai host có:

| Host | Số request | P95 latency |
|---|---:|---:|
| host-A | 10.000 | 100 ms |
| host-B | 100 | 900 ms |

Trung bình hai P95 là 500 ms, nhưng đó **không phải P95 của toàn bộ 10.100 request**. Percentile là thống kê phi tuyến; không thể gộp bằng cách lấy trung bình percentile của các nhóm.

Nếu cần p95 toàn site, tính percentile trực tiếp trên tập request đã gộp theo site:

```sql
SELECT
    site,
    approx_percentile_cont(0.95)
        WITHIN GROUP (ORDER BY latency_ms) AS site_p95_ms
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND latency_ms IS NOT NULL
GROUP BY site;
```

Đừng tính p95 từng host rồi lấy `AVG(p95)` để báo cáo p95 site. Nếu dữ liệu chỉ còn histogram đã gộp, cần dùng phương pháp hợp nhất histogram hoặc hàm percentile có trọng số với định nghĩa bucket/weight phù hợp.

## 7. Tính thống kê theo time bucket bằng DATE_BIN()

Một truy vấn toàn khoảng một giờ chỉ cho một p95. Dashboard thường cần biết p95 thay đổi thế nào theo từng 5 phút hoặc 15 phút. `DATE_BIN()` gán mỗi timestamp vào đầu bucket thời gian:

```sql
DATE_BIN(
    INTERVAL '5 minutes',
    time,
    TIMESTAMP '1970-01-01T00:00:00Z'
)
```

Tham số:

- Interval: độ dài bucket.
- `time`: cột timestamp.
- Origin: mốc gốc để căn ranh giới bucket. Nếu bỏ origin, mặc định là Unix epoch.

Ví dụ tính p95 và độ lệch chuẩn latency theo từng service mỗi 5 phút:

```sql
SELECT
    DATE_BIN(
        INTERVAL '5 minutes',
        time,
        TIMESTAMP '1970-01-01T00:00:00Z'
    ) AS bucket_start,
    service,
    COUNT(*) AS request_count,
    median(latency_ms) AS median_ms,
    approx_percentile_cont(0.95)
        WITHIN GROUP (ORDER BY latency_ms) AS p95_ms,
    approx_percentile_cont(0.99)
        WITHIN GROUP (ORDER BY latency_ms) AS p99_ms,
    stddev_samp(latency_ms) AS latency_sd_ms
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T10:00:00Z'
  AND latency_ms IS NOT NULL
GROUP BY 1, service
ORDER BY bucket_start, service;
```

Mỗi hàng mô tả một service trong một bucket 5 phút. Timestamp output là đầu bucket; `p95_ms` được tính từ các request nằm trong bucket đó.

### 7.1. Chọn bucket đủ lớn để có đủ mẫu

Nếu một service chỉ có 3 request trong 5 phút, p95 của bucket không đại diện tốt cho đuôi phân bố. Nếu service có hàng chục nghìn request mỗi phút, bucket 5 phút có thể phù hợp. Chọn bucket theo lưu lượng thực và mục tiêu giám sát.

| Tình huống | Bucket nên thử | Điều cần quan sát |
|---|---|---|
| API lưu lượng cao | 1–5 phút | P95/P99 và biến động nhanh |
| API lưu lượng vừa | 5–15 phút | Số mẫu mỗi bucket |
| Cảm biến gửi mỗi phút | 15–60 phút | Độ ổn định và số lần đo |
| Cảm biến gửi thưa | 1 giờ hoặc dài hơn | Tránh bucket có quá ít mẫu |

Đây là điểm khởi đầu để benchmark, không phải quy tắc cứng. Với dữ liệu thưa, median và percentile vẫn có thể được tính nhưng dễ thay đổi mạnh khi chỉ thêm hoặc bớt một mẫu.

### 7.2. DATE_BIN và thời gian địa phương

`DATE_BIN()` dùng origin để căn bucket. Ví dụ trên dùng epoch UTC nên ranh giới 5 phút được căn theo UTC. Nếu báo cáo theo ngày/ca địa phương, hãy chuyển mốc origin hoặc tạo timestamp đã chuẩn hóa theo quy tắc lịch rõ ràng; đừng chỉ đổi nhãn hiển thị mà quên ranh giới bucket.

`DATE_BIN()` là phép chia duration. Với lịch có DST hoặc tháng có độ dài khác nhau, không giả định mọi “ngày” đều tương đương 24 giờ hoặc mọi “tháng” có cùng số ngày. Kiểm tra các bucket quanh mốc đổi timezone nếu nghiệp vụ phụ thuộc lịch địa phương.

## 8. Window functions: thống kê mà không gộp mất từng point

Aggregate với `GROUP BY` thường rút nhiều hàng thành một hàng mỗi nhóm. Window function tính thống kê trên một tập hàng liên quan nhưng giữ lại từng hàng trong kết quả.

Ví dụ hiển thị từng phép đo CPU cùng mean và độ lệch chuẩn của host trong toàn khoảng:

```sql
SELECT
    time,
    host,
    cpu_pct,
    AVG(cpu_pct) OVER (
        PARTITION BY host
    ) AS host_mean_cpu,
    STDDEV_SAMP(cpu_pct) OVER (
        PARTITION BY host
    ) AS host_sample_sd
FROM host_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND cpu_pct IS NOT NULL
ORDER BY host, time;
```

Mỗi hàng vẫn là một phép đo. Hai cột mới cung cấp mean và sample standard deviation của partition tương ứng.

### 8.1. PARTITION BY xác định phạm vi thống kê

- `PARTITION BY host`: thống kê riêng cho từng host.
- `PARTITION BY service`: thống kê riêng cho từng service.
- `PARTITION BY site, host`: thống kê cho từng tổ hợp site-host.
- Không có `PARTITION BY`: toàn bộ hàng trong kết quả thuộc một partition.

Nếu bỏ `host` khỏi partition, các phép đo của nhiều host có thể bị gộp trong cùng thống kê. Chọn partition đúng với câu hỏi trước khi viết hàm.

### 8.2. Cửa sổ theo thời gian với RANGE

`RANGE` xác định frame dựa trên giá trị của cột `ORDER BY`. Với timestamp, có thể dùng interval:

```sql
SELECT
    time,
    device,
    temperature_c,
    AVG(temperature_c) OVER (
        PARTITION BY device
        ORDER BY time
        RANGE BETWEEN INTERVAL '15 minutes' PRECEDING
                  AND CURRENT ROW
    ) AS rolling_mean_15m,
    STDDEV_SAMP(temperature_c) OVER (
        PARTITION BY device
        ORDER BY time
        RANGE BETWEEN INTERVAL '15 minutes' PRECEDING
                  AND CURRENT ROW
    ) AS rolling_sd_15m
FROM environment
WHERE time >= TIMESTAMP '2026-12-07T07:45:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND temperature_c IS NOT NULL
ORDER BY device, time;
```

Frame tại mỗi hàng gồm các quan sát của cùng device trong 15 phút trước đó đến thời điểm hiện tại. `RANGE` với interval yêu cầu `ORDER BY` đúng một cột timestamp. Nếu có nhiều hàng cùng timestamp, các hàng có cùng giá trị sort key có thể cùng thuộc frame; cân nhắc tổng hợp theo time bucket trước nếu muốn một hàng duy nhất mỗi timestamp.

Ví dụ query ở trên lấy thêm 15 phút dữ liệu trước 08:00 để cửa sổ đầu tiên trong dashboard có đủ lịch sử. Nếu chỉ query từ 08:00, các frame đầu tiên chỉ có dữ liệu kể từ 08:00 và chưa đại diện đủ 15 phút. Khi dashboard chỉ muốn hiển thị từ 08:00, có thể tính window trong CTE rồi lọc output ở query ngoài:

```sql
WITH rolling AS (
    SELECT
        time,
        device,
        temperature_c,
        STDDEV_SAMP(temperature_c) OVER (
            PARTITION BY device
            ORDER BY time
            RANGE BETWEEN INTERVAL '15 minutes' PRECEDING
                      AND CURRENT ROW
        ) AS rolling_sd_15m
    FROM environment
    WHERE time >= TIMESTAMP '2026-12-07T07:45:00Z'
      AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
      AND temperature_c IS NOT NULL
)
SELECT *
FROM rolling
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
ORDER BY device, time;
```

### 8.3. Cửa sổ theo số hàng với ROWS

Nếu muốn thống kê trên 10 mẫu gần nhất, bất kể khoảng cách thời gian:

```sql
SELECT
    time,
    device,
    temperature_c,
    AVG(temperature_c) OVER (
        PARTITION BY device
        ORDER BY time
        ROWS BETWEEN 9 PRECEDING AND CURRENT ROW
    ) AS rolling_mean_10_samples,
    STDDEV_SAMP(temperature_c) OVER (
        PARTITION BY device
        ORDER BY time
        ROWS BETWEEN 9 PRECEDING AND CURRENT ROW
    ) AS rolling_sd_10_samples
FROM environment
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND temperature_c IS NOT NULL
ORDER BY device, time;
```

`ROWS BETWEEN 9 PRECEDING AND CURRENT ROW` gồm tối đa 10 hàng. Nếu cảm biến gửi không đều, 10 hàng có thể trải dài 10 phút hoặc vài giờ. Dùng `RANGE` nếu yêu cầu dựa trên thời lượng; dùng `ROWS` nếu yêu cầu dựa trên số mẫu.

### 8.4. Frame mặc định có thể rộng hơn mong muốn

Nếu không chỉ định frame, window function dùng các hàng theo quy tắc mặc định của SQL window. Với `ORDER BY`, frame mặc định có thể kéo dài từ đầu partition đến peer/current row, không phải lúc nào cũng là một cửa sổ ngắn. Khi xây dựng moving statistic, khai báo frame tường minh để người đọc biết chính xác dữ liệu nào tham gia.

## 9. Percentile rank và cumulative distribution

Khi cần biết một phép đo nằm ở đâu trong phân bố của nhóm, dùng ranking functions:

- `PERCENT_RANK()`: thứ hạng tương đối, tính theo `(rank - 1) / (total_rows - 1)`.
- `CUME_DIST()`: tỷ lệ tích lũy của các hàng có giá trị sort key nhỏ hơn hoặc bằng giá trị hiện tại; kết quả lớn hơn 0 và không vượt 1.

Ví dụ xếp thứ hạng độ trễ trong từng service:

```sql
SELECT
    time,
    service,
    latency_ms,
    PERCENT_RANK() OVER (
        PARTITION BY service
        ORDER BY latency_ms
    ) AS latency_percent_rank,
    CUME_DIST() OVER (
        PARTITION BY service
        ORDER BY latency_ms
    ) AS latency_cume_dist
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND latency_ms IS NOT NULL
ORDER BY service, latency_ms;
```

Các hàm này trả một giá trị rank cho **mỗi request**, không trả p95 latency theo millisecond. Ví dụ `cume_dist = 0.95` nói rằng quan sát đang xét ở vị trí tích lũy khoảng 95% trong partition; để lấy ngưỡng p95, dùng `approx_percentile_cont(0.95)`.

## 10. Phân tích độ ổn định và phát hiện bất thường

### 10.1. So sánh mean, median và p95

Nếu mean cao hơn median nhiều, phân bố có thể lệch phải do một nhóm giá trị lớn. Nếu p95 cao hơn median rất nhiều, phần đuôi có thể chứa request chậm hoặc spike.

Ví dụ:

| Metric | Mean | Median | P95 | Diễn giải ban đầu |
|---|---:|---:|---:|---|
| API A | 70 ms | 65 ms | 95 ms | Phân bố tương đối tập trung |
| API B | 130 ms | 68 ms | 700 ms | Có đuôi chậm rõ rệt |
| Sensor C | 25.1°C | 25.0°C | 25.8°C | Dao động nhỏ |

Đây là tín hiệu để điều tra, không phải chẩn đoán nguyên nhân. Cần drill down theo route, status code, host, zone hoặc thiết bị.

### 10.2. Độ lệch chuẩn kết hợp ngưỡng

Một cảnh báo dựa trên `mean + 3 * stddev` đôi khi hữu ích với dữ liệu gần phân bố chuẩn, nhưng nhiều metric hệ thống không tuân theo phân bố chuẩn. Với latency lệch phải, ngưỡng percentile thường dễ diễn giải hơn. Đừng tự động áp dụng “ba sigma” cho mọi field.

Query thống kê theo host:

```sql
SELECT
    host,
    AVG(cpu_pct) AS mean_cpu,
    STDDEV_POP(cpu_pct) AS cpu_sd,
    MIN(cpu_pct) AS min_cpu,
    MAX(cpu_pct) AS max_cpu,
    approx_percentile_cont(0.95)
        WITHIN GROUP (ORDER BY cpu_pct) AS p95_cpu
FROM host_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND cpu_pct IS NOT NULL
GROUP BY host;
```

Nếu CPU được lưu theo phần trăm 0–100, `cpu_sd` là điểm phần trăm. So sánh host có mean tương đương nhưng SD khác nhau để tìm máy có tải dao động mạnh.

### 10.3. Dữ liệu có outlier

Không xóa outlier chỉ vì nó làm p95 hoặc standard deviation tăng. Trước tiên xác định:

1. Giá trị có thể xảy ra trong miền vật lý/kỹ thuật không?
2. Có phải lỗi cảm biến, timestamp sai, đơn vị sai hoặc retry trùng không?
3. Outlier là sự kiện hiếm nhưng thật, hay lỗi ingest?
4. Dashboard cần hiển thị cả raw và thống kê robust nào?

Median và percentile giúp mô tả phân bố nhưng không chứng minh một outlier là dữ liệu sai. Nếu cần lọc, ghi rõ điều kiện và giữ khả năng truy ngược dữ liệu gốc.

## 11. Chất lượng dữ liệu và số mẫu

### 11.1. Đếm đúng số quan sát

Trước khi diễn giải percentile hoặc standard deviation, kiểm tra số mẫu. Trong tài liệu SQL aggregate của InfluxDB 3 Core, `COUNT(expression)` được mô tả là đếm hàng trong cột và **bao gồm NULL**. Muốn đếm số giá trị hợp lệ, lọc `IS NOT NULL`:

```sql
SELECT
    service,
    COUNT(*) AS valid_latency_samples
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND latency_ms IS NOT NULL
GROUP BY service;
```

Do đã loại NULL trước aggregate, `COUNT(*)` ở đây đếm hàng có latency. Nếu cần báo cáo cả số hàng tổng và số hàng hợp lệ, dùng hai query/CTE với định nghĩa rõ ràng; không giả định `COUNT(column)` tự bỏ NULL như một số SQL engine khác.

### 11.2. Sample size ảnh hưởng độ tin cậy

P99 của 20 request rất nhạy với từng quan sát. P99 của hàng triệu request ổn định hơn nhưng vẫn chịu ảnh hưởng của phân bố và cách lấy mẫu. Luôn hiển thị `sample_count` cùng p95/p99.

Gợi ý vận hành:

- Không đặt cảnh báo P99 ở bucket có vài request.
- Gộp thời gian dài hơn khi lưu lượng thấp.
- Dùng ngưỡng sample count tối thiểu trước khi diễn giải p95/p99.
- Theo dõi số thiết bị có dữ liệu, không chỉ số point.

### 11.3. NULL và khoảng trống thời gian

NULL, không có row và giá trị 0 là ba tình huống khác nhau:

- NULL: row có mặt nhưng cột thống kê thiếu giá trị.
- Không có row: không có quan sát trong tập truy vấn hoặc bucket.
- 0: một giá trị đo thật bằng không.

Các hàm thống kê không thể tự phân biệt mất kết nối với trạng thái vật lý bằng không nếu pipeline không ghi tín hiệu chất lượng dữ liệu. Kết hợp telemetry với heartbeat, collector status hoặc metric số mẫu.

### 11.4. Tránh trộn đơn vị

Không tính percentile chung trên:

- Latency millisecond và microsecond.
- Nhiệt độ Celsius và Fahrenheit.
- CPU theo tỷ lệ 0–1 và phần trăm 0–100.
- Counter tổng và delta.

Chuẩn hóa đơn vị trước aggregate hoặc tách nhóm theo nguồn/đơn vị. Một percentile toán học trên dữ liệu trộn đơn vị không có ý nghĩa nghiệp vụ.

## 12. Phân biệt SQL 3.x với InfluxQL

InfluxDB có nhiều ngôn ngữ truy vấn qua các thế hệ. Các hàm có tên gần nhau không có nghĩa cú pháp và thang tham số giống nhau:

| Ngôn ngữ | Phân vị | Độ lệch chuẩn | Nhóm thời gian |
|---|---|---|---|
| SQL InfluxDB 3 Core | `approx_percentile_cont(0.95) WITHIN GROUP (ORDER BY value)`; `median()` | `stddev_pop()`, `stddev_samp()`, `var_pop()`, `var_samp()` | `DATE_BIN()` + `GROUP BY`; window `OVER()` |
| InfluxQL (các phiên bản có hỗ trợ) | `PERCENTILE(field, 95)` với N theo thang 0–100 | `STDDEV(field)` | `GROUP BY time(interval[, offset])` |
| Flux 2.x | Không dùng cú pháp SQL `WITHIN GROUP`; dùng các transformation/function của Flux | Dùng hàm Flux tương ứng và stream-of-tables | `aggregateWindow()` và các transformation theo table |

Ví dụ InfluxQL sau là **không phải SQL**:

```sql
-- InfluxQL, không dùng trong SQL query:
SELECT PERCENTILE(latency_ms, 95)
FROM api_metrics
GROUP BY time(5m);
```

Trong SQL InfluxDB 3 Core, percentile xấp xỉ dùng tỷ lệ `0.95`, không phải `95`:

```sql
SELECT
    approx_percentile_cont(0.95)
        WITHIN GROUP (ORDER BY latency_ms)
FROM api_metrics;
```

Không chuyển nguyên truy vấn InfluxQL sang SQL chỉ bằng cách đổi tên hàm. SQL dùng table, biểu thức, `GROUP BY`, `DATE_BIN` và window functions theo cú pháp SQL.

## 13. Ma trận lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| P95 trả lỗi kiểu dữ liệu | Dùng `PERCENTILE(field, 95)` trong SQL | Dùng `approx_percentile_cont(0.95) WITHIN GROUP (ORDER BY field)` |
| P95 gần 0 hoặc không đúng mong đợi | Dùng `0.95`/`95` nhầm thang, hoặc field sai đơn vị | Kiểm tra percentile từ 0–1, đơn vị và filter |
| P99 thay đổi mạnh giữa các bucket | Sample count thấp | Hiển thị count, tăng bucket hoặc chờ đủ mẫu |
| P95 của site nhỏ bất thường | Lấy trung bình p95 của từng host | Tính percentile trên toàn bộ sample đã gộp theo site |
| Approx percentile khác kết quả công cụ khác | Thuật toán t-digest và số centroids khác nhau | So sánh cùng population, kiểm tra centroid và chấp nhận sai số xấp xỉ |
| Tăng centroids làm query tốn tài nguyên | Cấu trúc t-digest lớn hơn | Benchmark accuracy/memory; không tăng tùy tiện |
| SD lớn dù mean ổn định | Dữ liệu có spike hoặc phân bố rộng | Xem median, p95/p99, min/max và raw series |
| SD khác nhau giữa các báo cáo | Một query dùng population, query khác dùng sample | Chốt rõ `stddev_pop` hay `stddev_samp` |
| Variance khó diễn giải | Đơn vị bị bình phương | Dùng standard deviation để báo cáo cùng đơn vị gốc |
| Bucket đầu tiên có thống kê thiếu mẫu | WHERE bắt đầu đúng tại mốc hiển thị, thiếu warm-up | Mở rộng range hoặc CTE rồi lọc output ở ngoài |
| Window rolling trộn thiết bị | Thiếu `PARTITION BY device` | Partition theo thiết bị/nhóm nghiệp vụ |
| Window 15 phút không bao phủ đúng 15 phút | Dùng `ROWS` thay vì `RANGE INTERVAL` | Chọn frame theo duration hoặc theo số hàng đúng yêu cầu |
| DATE_BIN lệch ranh giới dashboard | Origin không cùng mốc với dashboard | Đặt origin rõ ràng và thống nhất UTC/local calendar |
| COUNT lớn hơn số mẫu hợp lệ | COUNT trong Core bao gồm NULL | Lọc `field IS NOT NULL` trước khi đếm |
| P95 thấp bất thường sau khi lọc | Filter đã loại nhóm request chậm hoặc lỗi | Kiểm tra predicate và xác nhận population |

## 14. Bài thực hành và đáp án

### Bài A — P95 và P99 latency theo service

Tính p50, p95, p99 và số request hợp lệ cho mỗi service trong một giờ.

**Đáp án:**

```sql
SELECT
    service,
    COUNT(*) AS sample_count,
    median(latency_ms) AS p50_ms,
    approx_percentile_cont(0.95)
        WITHIN GROUP (ORDER BY latency_ms) AS p95_ms,
    approx_percentile_cont(0.99)
        WITHIN GROUP (ORDER BY latency_ms) AS p99_ms
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND latency_ms IS NOT NULL
GROUP BY service
ORDER BY service;
```

### Bài B — Độ lệch chuẩn tổng thể và mẫu

Tính mean, population SD và sample SD của CPU theo host.

**Đáp án:**

```sql
SELECT
    host,
    COUNT(*) AS sample_count,
    AVG(cpu_pct) AS mean_cpu,
    STDDEV_POP(cpu_pct) AS population_sd,
    STDDEV_SAMP(cpu_pct) AS sample_sd
FROM host_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND cpu_pct IS NOT NULL
GROUP BY host;
```

### Bài C — P95 theo từng bucket 10 phút

Tính P95 latency theo service và bucket 10 phút.

**Đáp án:**

```sql
SELECT
    DATE_BIN(
        INTERVAL '10 minutes',
        time,
        TIMESTAMP '1970-01-01T00:00:00Z'
    ) AS bucket_start,
    service,
    COUNT(*) AS sample_count,
    approx_percentile_cont(0.95)
        WITHIN GROUP (ORDER BY latency_ms) AS p95_ms
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T12:00:00Z'
  AND latency_ms IS NOT NULL
GROUP BY 1, service
ORDER BY bucket_start, service;
```

### Bài D — Độ lệch chuẩn trượt 15 phút

Giữ từng point nhiệt độ và thêm rolling sample SD của 15 phút trước đó.

**Đáp án:**

```sql
SELECT
    time,
    device,
    temperature_c,
    STDDEV_SAMP(temperature_c) OVER (
        PARTITION BY device
        ORDER BY time
        RANGE BETWEEN INTERVAL '15 minutes' PRECEDING
                  AND CURRENT ROW
    ) AS rolling_sd_15m
FROM environment
WHERE time >= TIMESTAMP '2026-12-07T07:45:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND temperature_c IS NOT NULL
ORDER BY device, time;
```

### Bài E — Chọn đúng hàm

| Nhu cầu | Lựa chọn | Lý do |
|---|---|---|
| Median của một tập vừa phải | `median()` | Hàm median được hỗ trợ |
| P95 của lưu lượng lớn | `approx_percentile_cont(0.95)` | t-digest cho percentile xấp xỉ |
| SD của toàn bộ các point trong bucket | `stddev_pop()` | Mô tả population đang quan sát |
| Ước lượng độ phân tán quá trình từ mẫu | `stddev_samp()` | Sample estimator |
| Xếp thứ hạng tương đối từng request | `percent_rank()` / `cume_dist()` | Ranking function, không trả ngưỡng ms |
| Thống kê 15 phút cho từng point | Window `RANGE INTERVAL` | Giữ từng row và dùng thời gian làm frame |

## 15. Checklist trước khi đưa thống kê vào dashboard

- [ ] Đã xác định population cần thống kê: thiết bị, site, service, field và khoảng thời gian.
- [ ] Đã xác nhận đơn vị của mọi giá trị trong cùng phép tính.
- [ ] P95/P99 dùng tỷ lệ `0.95`/`0.99` cho `approx_percentile_cont()`.
- [ ] Không dùng cú pháp InfluxQL `PERCENTILE(field, 95)` trong SQL.
- [ ] Đã chọn `median()` hoặc approximate percentile theo quy mô và yêu cầu chính xác.
- [ ] Nếu dùng t-digest, đã kiểm tra số centroids, độ chính xác và memory.
- [ ] Đã chọn `stddev_pop()` hay `stddev_samp()` theo ý nghĩa dữ liệu.
- [ ] Đã hiển thị sample count cùng percentile/standard deviation.
- [ ] Đã lọc NULL nếu muốn chỉ thống kê trên giá trị có mặt.
- [ ] Không lấy trung bình percentile của các nhóm để tạo percentile tổng.
- [ ] `DATE_BIN()` có interval và origin rõ ràng.
- [ ] Window function có `PARTITION BY`, `ORDER BY` và frame tường minh.
- [ ] Đã phân biệt `RANGE INTERVAL` với `ROWS n PRECEDING`.
- [ ] Đã lấy đủ warm-up data cho rolling window ở đầu khoảng hiển thị.
- [ ] Đã kiểm tra outlier trên raw data trước khi loại bỏ hoặc thay đổi dữ liệu.
- [ ] Đã thử query trên đúng InfluxDB 3 edition/version và query endpoint.

## Tài liệu chính thức để đối chiếu

1. [InfluxDB 3 Core — SQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/) — `median`, `approx_median`, t-digest percentile, weighted percentile, standard deviation và variance.
2. [InfluxDB 3 Core — SQL window functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/window/) — `OVER`, `PARTITION BY`, `ORDER BY`, frame `RANGE`/`ROWS`/`GROUPS`, `percent_rank()` và `cume_dist()`.
3. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — `DATE_BIN()` và cách căn bucket theo origin.
4. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/) — các hàm và cú pháp SQL được hỗ trợ.
5. [InfluxDB 3 Core — Aggregate data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/) — nhóm dữ liệu và vai trò aggregate/selector.
6. [InfluxDB 3 Core — InfluxQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/aggregates/) — đối chiếu cú pháp aggregate của InfluxQL, gồm `STDDEV()` và `PERCENTILE()`.
7. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/) — xác minh các hàm InfluxQL được hỗ trợ trong Core.

**Ghi nhớ:** percentile cho biết ngưỡng của phân bố; `percent_rank()`/`cume_dist()` cho biết vị trí tương đối của từng hàng. InfluxDB 3 Core SQL cung cấp `approx_percentile_cont()` dựa trên t-digest, `median()`, các hàm `stddev_*()` và `var_*()`. Dùng `DATE_BIN()` để chia chuỗi thành bucket và window `OVER()` để tính thống kê mà vẫn giữ từng point. Luôn kiểm tra sample count, NULL, đơn vị, group/partition và edition trước khi diễn giải p95 hoặc độ lệch.
