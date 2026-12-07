# Vì sao không cộng hoặc lấy trung bình các phân vị một cách tùy tiện

> **Chương:** Tính đúng đắn dữ liệu  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp và các thế hệ InfluxDB; thực hành thu thập, lưu giữ, cảnh báo và tối ưu vận hành.

## 1. Phân vị trả lời một câu hỏi về phân phối

Trong hệ thống giám sát, p50, p90, p95 và p99 thường được dùng để mô tả latency, thời gian xử lý, kích thước payload hoặc mức tiêu thụ tài nguyên. Ví dụ, p95 latency = 240 ms có nghĩa khoảng 95% quan sát trong tập dữ liệu không vượt quá ngưỡng phân vị 95% (theo quy ước tính phân vị được sử dụng); khoảng 5% còn lại nằm ở phía đuôi cao hơn.

Phân vị là vị trí trong **phân phối các quan sát đã sắp xếp**. Nó không phải tổng, không phải trung bình và không phải một thành phần độc lập có thể cộng gộp như số request hoặc số byte.

Với dữ liệu đã sắp xếp:

\[
x_{(1)} \le x_{(2)} \le \ldots \le x_{(N)}
\]

Phân vị p chọn một vị trí gần mức \(p \times 100\%\) trong dãy. Cách xác định vị trí và nội suy giữa hai giá trị phụ thuộc thuật toán/phương pháp percentile. Vì vậy, khi so sánh p95 giữa các hệ thống, cần giữ cùng định nghĩa, đơn vị, cách lọc và phạm vi quan sát.

**Quy tắc cốt lõi:** không cộng p95 của nhiều nhóm để suy ra p95 tổng thể; cũng không lấy trung bình các p95 của host, shard, ngày hoặc bucket để gọi đó là p95 của toàn bộ dữ liệu.

## 2. Vì sao phân vị không cộng được?

Một thống kê có thể gộp được khi ta biết đủ thông tin để tái tạo kết quả sau khi kết hợp các nhóm. Tổng có tính cộng:

\[
\operatorname{SUM}(A \cup B)=\operatorname{SUM}(A)+\operatorname{SUM}(B)
\]

Trung bình có thể kết hợp nếu giữ cả tổng và số lượng:

\[
\operatorname{AVG}(A \cup B)=
\frac{\operatorname{SUM}(A)+\operatorname{SUM}(B)}
{|A|+|B|}
\]

Nhưng phân vị không có tính chất tương tự:

\[
P95(A \cup B) \ne
\frac{P95(A)+P95(B)}{2}
\]

và nói chung:

\[
P95(A \cup B) \ne P95(A)+P95(B)
\]

Lý do: một p95 duy nhất không mô tả đầy đủ phân phối. Nó không cho biết số lượng mẫu, mật độ quanh p95, hình dạng đuôi, hay phần dữ liệu nằm ở dưới và trên ngưỡng. Khi chỉ giữ p95, thông tin cần để sắp xếp lại toàn bộ quan sát đã bị mất.

### 2.1. Phản ví dụ: trung bình p95 của hai host sai lệch lớn

Giả sử trong cùng một giờ:

| Host | Số request | Phân phối latency | p95 của host |
| --- | ---: | --- | ---: |
| app01 | 1.000 | Tất cả 1.000 request đều 10 ms | 10 ms |
| app02 | 10 | Tất cả 10 request đều 100 ms | 100 ms |

Lấy trung bình không trọng số của hai p95:

\[
\frac{10+100}{2}=55\text{ ms}
\]

Nhưng tập dữ liệu gộp có 1.010 request: 1.000 request ở 10 ms và chỉ 10 request ở 100 ms. Mốc p95 của tập gộp vẫn nằm trong nhóm 10 ms, vì hơn 95% quan sát có latency 10 ms.

| Phép tính | Kết quả |
| --- | ---: |
| p95 app01 | 10 ms |
| p95 app02 | 100 ms |
| Trung bình hai p95 | 55 ms |
| p95 trên toàn bộ 1.010 request | 10 ms |

Giá trị 55 ms không đại diện cho p95 của traffic gộp. Nó chỉ là trung bình số học của hai con số p95, với mỗi host được cho trọng số như nhau dù lượng request chênh lệch 100 lần.

### 2.2. Trung bình có trọng số của p95 vẫn không giải quyết được

Nếu lấy số request làm trọng số:

\[
\frac{1000 \times 10 + 10 \times 100}{1010}
\approx 10.89\text{ ms}
\]

Kết quả 10,89 ms vẫn không phải p95 toàn cục (10 ms trong ví dụ này). Trọng số chỉ sửa được việc hai host có số lượng mẫu khác nhau; nó không khôi phục hình dạng phân phối bên trong từng host.

Đây là khác biệt quan trọng:

- Trung bình nhóm có thể gộp bằng tổng và số lượng.
- Phân vị nhóm không thể gộp chỉ bằng phân vị và số lượng.
- Muốn tổng hợp phân vị, phải giữ dữ liệu quan sát hoặc một biểu diễn phân phối có thể gộp đúng cách.

## 3. Vì sao không cộng p95 của các thành phần trong một request?

Giả sử request đi qua hai dịch vụ A và B. Mỗi dịch vụ có p95 latency là 100 ms. Không thể kết luận p95 latency end-to-end là 200 ms.

Kết quả tổng phụ thuộc việc các request chậm ở A có trùng với request chậm ở B hay không:

| Kịch bản | Dịch vụ A | Dịch vụ B | Latency end-to-end |
| --- | --- | --- | --- |
| Đuôi chậm trùng nhau | 10% request chậm 100 ms ở cả A và B | Cùng nhóm request | 200 ms ở 10% request chậm |
| Đuôi chậm tách nhau | 10% request chậm ở A | 10% request khác chậm ở B | 100 ms ở 20% request |

Trong cả hai kịch bản, p95 riêng của A và B đều là 100 ms. Nhưng p95 tổng có thể khác nhau vì tương quan giữa hai thành phần khác nhau. Cộng p95 thành 200 ms chỉ đúng trong một số trường hợp đặc biệt, không phải quy tắc chung.

Để tính p95 end-to-end, cần đo latency end-to-end cho từng request (hoặc giữ dữ liệu đủ để tái tạo phân phối tổng). Không cộng các percentile riêng của từng service.

## 4. Phân vị theo host, thời gian và shard

Trong InfluxDB, một query có thể tính p95 theo host hoặc theo bucket thời gian. Mỗi kết quả trả về là phân vị của tập quan sát thuộc nhóm đó:

```sql
SELECT
  host,
  approx_percentile_cont(0.95)
    WITHIN GROUP (ORDER BY latency_ms) AS p95_latency_ms,
  COUNT(*) AS request_count
FROM http_requests
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY host
ORDER BY host;
```

Query này trả p95 riêng cho từng host. `request_count` giúp hiểu quy mô mẫu, nhưng không biến p95 thành số liệu có thể cộng hoặc lấy trung bình.

### 4.1. P95 theo bucket thời gian

Ví dụ chia thành bucket 5 phút:

```sql
SELECT
  DATE_BIN(
    INTERVAL '5 minutes',
    time,
    '2026-01-01T00:00:00Z'
  ) AS window_start,
  approx_percentile_cont(0.95)
    WITHIN GROUP (ORDER BY latency_ms) AS p95_latency_ms,
  COUNT(*) AS request_count
FROM http_requests
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY window_start
ORDER BY window_start;
```

Mỗi hàng là p95 của request nằm trong bucket 5 phút tương ứng. Nếu muốn p95 cho cả 6 giờ, không lấy AVG(p95_latency_ms) của 72 bucket. Hãy chạy lại percentile trên các request gốc của toàn bộ 6 giờ, hoặc gộp histogram/sketch tương thích trước khi đọc percentile.

### 4.2. Không cộng p95 qua shard

Nếu dữ liệu được chia theo host, partition, region hoặc shard, p95 từng shard là thống kê cục bộ. Tổng hợp p95 các shard bằng SUM/AVG sẽ không tạo p95 toàn hệ thống. Query toàn cục phải tính trên population kết hợp:

```sql
SELECT
  approx_percentile_cont(0.95)
    WITHIN GROUP (ORDER BY latency_ms) AS global_p95_latency_ms,
  COUNT(*) AS total_requests
FROM http_requests
WHERE time >= now() - INTERVAL '1 hour';
```

Ở đây engine nhận toàn bộ các giá trị latency trong phạm vi lọc để tính percentile của population chung. Không cần tính p95 từng host rồi ghép các con số đó.

## 5. Histogram: giữ phân phối thay vì chỉ giữ p95

Histogram chia miền giá trị thành các bucket. Mỗi bucket có ranh giới và số quan sát nằm trong bucket (hoặc số tích lũy tới ranh giới đó). Khi các nhóm dùng **cùng bucket boundaries, cùng đơn vị và cùng semantics**, có thể cộng số đếm tương ứng để tạo histogram tổng hợp.

Ví dụ hai host cùng xuất histogram latency với các ngưỡng 50, 100, 200, 500 ms và +Inf. Sau khi cộng số đếm tích lũy:

| Bucket upper bound | app01 cumulative count | app02 cumulative count | Combined cumulative count |
| --- | ---: | ---: | ---: |
| 50 ms | 1.000 | 1.000 | 2.000 |
| 100 ms | 3.000 | 4.000 | 7.000 |
| 200 ms | 4.500 | 5.000 | 9.500 |
| 500 ms | 4.900 | 5.000 | 9.900 |
| +Inf | 5.000 | 5.000 | 10.000 |

Tổng có 10.000 request; vị trí p95 tương ứng 9.500 request tích lũy. P95 nằm ở ranh giới bucket 200 ms (theo cách đọc histogram này). Histogram chỉ cho biết phân vị nằm trong một khoảng; muốn ước lượng chi tiết hơn phải nội suy trong bucket và chấp nhận giả định về phân phối bên trong bucket.

### 5.1. Điều kiện để cộng histogram

- Bucket boundaries phải giống nhau hoàn toàn, cùng thứ tự và cùng đơn vị.
- Phải biết bucket count là **cumulative** hay **per-bucket non-cumulative**; không cộng lẫn hai định dạng.
- Các nhóm phải đo cùng đại lượng và cùng cách lọc request.
- Nếu histogram là cumulative, cộng count ở từng ranh giới tương ứng.
- Nếu histogram là non-cumulative, cộng count của từng bucket trước rồi tính cumulative count.
- Giữ bucket +Inf hoặc tổng số quan sát để kiểm tra tổng count.

Nếu một host dùng bucket 50/100/200 ms, host khác dùng 40/80/160 ms, không thể cộng trực tiếp từng hàng theo vị trí. Cần chuyển đổi về bucket scheme chung bằng dữ liệu đủ chi tiết hoặc thu thập lại histogram đồng nhất.

### 5.2. Histogram không phải danh sách percentile

Một histogram giữ số lượng quan sát theo khoảng giá trị; nó còn nhiều thông tin hơn p50/p95/p99 riêng lẻ. Tuy nhiên, histogram vẫn mất chi tiết bên trong từng bucket. Kết quả percentile suy ra từ histogram là ước lượng theo bucket, không nhất thiết trùng percentile tính từ raw observations.

Không thể tái tạo histogram chỉ từ p95. Cũng không thể khôi phục chính xác mọi percentile khác từ một vài percentile đã lưu.

## 6. Quantile sketch và t-digest

Với dữ liệu lớn, lưu toàn bộ raw samples để tính percentile có thể tốn dung lượng và chi phí xử lý. Một lựa chọn là cấu trúc tóm tắt phân phối có thể gộp (mergeable quantile sketch), ví dụ t-digest.

Sketch giữ thông tin xấp xỉ về phân phối, cho phép hợp nhất nhiều sketch tương thích rồi truy vấn percentile trên phân phối đã gộp. Đây là loại trạng thái có thể kết hợp; một con số p95 đã tính ra không phải sketch.

### 6.1. InfluxDB 3 SQL dùng approx_percentile_cont

InfluxDB 3 Core cung cấp `approx_percentile_cont` để tính percentile xấp xỉ bằng thuật toán t-digest:

```sql
SELECT
  host,
  approx_percentile_cont(0.95)
    WITHIN GROUP (ORDER BY latency_ms) AS p95_latency_ms
FROM http_requests
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY host;
```

Tham số percentile nằm trong khoảng 0 đến 1; `0.95` nghĩa là p95. Có thể chỉ định số centroids:

```sql
SELECT
  approx_percentile_cont(0.95, 200)
    WITHIN GROUP (ORDER BY latency_ms) AS p95_latency_ms
FROM http_requests
WHERE time >= now() - INTERVAL '1 hour';
```

Theo tài liệu InfluxDB 3 Core, số centroids mặc định là 100. Tăng số centroids có thể cải thiện độ chính xác xấp xỉ nhưng cần thêm memory. Đây là trade-off; nên đo sai số và tài nguyên trên phân phối thực tế, đặc biệt ở đuôi p99/p99.9.

### 6.2. Không gộp các scalar p95 như thể chúng là t-digest

Query `approx_percentile_cont` trả về **giá trị percentile**, ví dụ 240 ms. Giá trị đó không mang toàn bộ trạng thái t-digest để merge. Nếu mỗi giờ chỉ lưu một cột `p95_latency_ms`, query tháng sau không thể lấy 24 giá trị p95 theo giờ rồi tính trung bình để có p95 của ngày.

Muốn tổng hợp qua nhiều giờ/host:

1. Giữ raw observations và tính percentile lại trên toàn khoảng cần báo cáo; hoặc
2. Giữ histogram có bucket scheme tương thích rồi cộng bucket counts; hoặc
3. Thu thập/lưu một mergeable sketch có định dạng và phiên bản tương thích, sau đó merge sketch trước khi đọc percentile.

Không giả định InfluxDB SQL scalar output tự động là một sketch có thể lưu rồi merge. Nếu pipeline chỉ ghi scalar p95 vào rollup measurement, thông tin phân phối đã bị mất.

## 7. Weighted percentile: trọng số phải mô tả quan sát

InfluxDB 3 Core có hàm `approx_percentile_cont_with_weight` để tính weighted approximate percentile. Cú pháp ordered-set:

```sql
approx_percentile_cont_with_weight(weight, percentile [, centroids])
  WITHIN GROUP (ORDER BY expression)
```

Trọng số có ý nghĩa khi mỗi hàng đại diện cho nhiều lần quan sát có cùng giá trị expression và weight là số lần lặp tương ứng. Ví dụ:

```sql
SELECT
  approx_percentile_cont_with_weight(
    observation_count,
    0.95
  ) WITHIN GROUP (ORDER BY representative_latency_ms) AS weighted_p95
FROM latency_value_counts;
```

Query này chỉ hợp lý nếu mỗi hàng thực sự mô tả `observation_count` quan sát tại đúng `representative_latency_ms`. Nếu mỗi hàng là một trung bình bucket, một p95 cục bộ hoặc một mẫu đại diện tùy ý, trọng số không khôi phục được phân phối gốc.

### 7.1. Weighted percentile không phải weighted average của percentile

Hai phép tính khác nhau:

- `approx_percentile_cont_with_weight(value_count, 0.95) WITHIN GROUP (ORDER BY value)` tính phân vị trên các giá trị có tần suất được biểu diễn bởi weight.
- `SUM(local_p95 * request_count) / SUM(request_count)` chỉ là trung bình có trọng số của các p95 cục bộ; nó không phải p95 tổng thể.

Không đưa cột `local_p95` vào hàm weighted percentile rồi coi kết quả là percentile của request gốc. Đầu vào phải là các giá trị latency đại diện cho từng quan sát hoặc histogram/sketch phù hợp, không phải các thống kê đã mất phân phối.

## 8. Cách thiết kế báo cáo percentile đúng

Trước khi tạo dashboard hoặc rollup, xác định rõ câu hỏi:

1. **Percentile của từng host:** tính riêng theo host để tìm node có tail latency cao.
2. **Percentile của toàn service:** tính trên tất cả request thuộc service trong cùng time range.
3. **Percentile theo từng time bucket:** tính trên raw observations trong từng bucket, không lấy trung bình các p95 bucket để tạo p95 dài hạn.
4. **Percentile end-to-end:** đo trên request hoàn chỉnh, không cộng p95 của từng component.

### 8.1. Lưu đủ thông tin cho nhu cầu báo cáo

Nếu dashboard chỉ cần hiển thị p95 từng host, có thể lưu scalar p95 cùng count, time range và điều kiện lọc để giải thích phạm vi. Nhưng nếu tương lai cần p95 toàn vùng hoặc toàn ngày, chỉ p95 từng host/giờ là không đủ.

Một rollup có thể chọn một trong các cấu trúc:

| Cấu trúc lưu | Có thể làm gì? | Giới hạn |
| --- | --- | --- |
| Scalar p50/p95/p99 + count | Hiển thị percentile cục bộ đã tính | Không tái tạo percentile của tập hợp lớn hơn |
| Raw observations | Tính lại percentile theo bất kỳ nhóm/range nào còn dữ liệu | Tốn storage và query cost |
| Histogram có bucket boundaries chung + counts | Cộng bucket giữa host/time bucket và ước lượng percentile | Độ chính xác giới hạn bởi độ rộng bucket |
| Mergeable quantile sketch | Merge trạng thái phân phối rồi truy vấn percentile | Cần định dạng, version và cấu hình tương thích |

Không đặt tên trường `p95_global` cho trung bình p95 của các host. Nếu đó là một chỉ số tùy chỉnh, đặt tên phản ánh phép tính, ví dụ `mean_of_host_p95`, và giải thích rõ ý nghĩa.

### 8.2. Lưu metadata để so sánh công bằng

Hai percentile chỉ có thể so sánh có ý nghĩa nếu cùng:

- Đại lượng và đơn vị, ví dụ latency_ms chứ không trộn giây với millisecond.
- Định nghĩa percentile và thuật toán (exact hay approximate).
- Khoảng thời gian và cách xác định biên bucket.
- Bộ lọc traffic, loại request, status code và điều kiện loại bỏ outlier.
- Population: cùng tập host, region, endpoint hoặc tenant.
- Cách xử lý retry, timeout, request bị hủy và giá trị null.

Nếu p95 tháng này được tính từ request thành công còn p95 tháng trước tính cả timeout, hai số không mô tả cùng một population.

## 9. Những lỗi diễn giải thường gặp

| Cách làm sai | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| AVG(p95_host) để gọi là p95 toàn service | Mỗi p95 là một điểm tóm tắt, không chứa phân phối của host | Tính percentile trên raw observations gộp hoặc merge histogram/sketch |
| SUM(p95_host) | Percentile không có tính cộng | Không cộng percentile; đo trực tiếp metric tổng nếu có ý nghĩa |
| Weighted AVG(p95_host, request_count) | Count không khôi phục phân phối bên trong mỗi host | Dùng weighted percentile trên các giá trị quan sát có trọng số đúng hoặc dữ liệu phân phối |
| AVG(p95_5m) để gọi là p95_1h | p95 của từng bucket không đủ thông tin để dựng phân phối một giờ | Tính p95 lại từ raw trong 1 giờ hoặc merge representation tương thích |
| Cộng p95 của service A và B để có p95 end-to-end | Tail latency của hai service có thể trùng hoặc tách nhau | Ghi nhận latency end-to-end theo từng request |
| Merge histogram có bucket khác nhau theo index | Mỗi index đại diện một khoảng khác | Chuẩn hóa bucket boundaries trước khi cộng |
| Lấy percentile từ trung bình mỗi bucket | Trung bình bucket đã loại bỏ biến thiên bên trong bucket | Giữ raw values hoặc histogram/sketch có đủ thông tin |
| Coi p95 approximate là giá trị tuyệt đối chính xác | t-digest là thuật toán xấp xỉ | Đánh giá sai số, centroids và độ ổn định theo workload |

## 10. Ví dụ thực hành: so sánh p95 đúng và sai

### 10.1. Tính p95 từng host và p95 toàn bộ request

```sql
-- p95 riêng từng host
SELECT
  host,
  approx_percentile_cont(0.95)
    WITHIN GROUP (ORDER BY latency_ms) AS host_p95,
  COUNT(*) AS request_count
FROM http_requests
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY host
ORDER BY host;

-- p95 toàn bộ population trong cùng time range
SELECT
  approx_percentile_cont(0.95)
    WITHIN GROUP (ORDER BY latency_ms) AS service_p95,
  COUNT(*) AS request_count
FROM http_requests
WHERE time >= now() - INTERVAL '1 hour';
```

Query thứ hai không lấy trung bình các giá trị `host_p95`; nó tính lại percentile trên các giá trị latency của tất cả request.

### 10.2. Tính p95 theo endpoint

```sql
SELECT
  endpoint,
  approx_percentile_cont(0.95)
    WITHIN GROUP (ORDER BY latency_ms) AS p95_latency_ms,
  COUNT(*) AS request_count
FROM http_requests
WHERE time >= now() - INTERVAL '30 minutes'
GROUP BY endpoint
HAVING COUNT(*) >= 100
ORDER BY p95_latency_ms DESC;
```

Điều kiện số lượng mẫu tối thiểu giúp tránh diễn giải percentile trên population quá nhỏ. Ngưỡng 100 chỉ là ví dụ; ngưỡng thực tế phụ thuộc tần suất traffic và yêu cầu độ tin cậy. Với traffic thấp, p95 có thể gần như là một trong vài quan sát lớn nhất.

### 10.3. Đọc kết quả approximate

```sql
SELECT
  approx_percentile_cont(0.95, 200)
    WITHIN GROUP (ORDER BY latency_ms) AS p95_latency_ms
FROM http_requests
WHERE time >= now() - INTERVAL '1 hour';
```

Tham số centroids cao hơn có thể tăng độ chính xác của t-digest nhưng cũng cần thêm memory. Không chọn centroids chỉ để làm con số ổn định hơn trên một lần chạy; hãy so sánh kết quả với tập raw mẫu hoặc phương pháp tham chiếu, đo sai số ở tail percentile và kiểm tra chi phí query.

## 11. Bài tập tự kiểm tra có đáp án

**Câu 1.** Hai host có p95 lần lượt 10 ms và 100 ms. Trung bình hai p95 có phải p95 toàn service không?  
**Đáp án:** Không. P95 toàn service phải được tính trên population request gộp hoặc từ histogram/sketch có thể merge. Trung bình hai p95 chỉ là một phép tính trên hai scalar.

**Câu 2.** Vì sao trung bình có thể gộp bằng count và sum, còn percentile thì không?  
**Đáp án:** Mean được xác định từ tổng và số lượng. Percentile phụ thuộc thứ tự và hình dạng toàn bộ phân phối; một p95 không giữ thông tin về các giá trị còn lại.

**Câu 3.** Nếu mỗi giờ chỉ lưu p95, có thể tính p95 của 24 giờ bằng AVG 24 giá trị đó không?  
**Đáp án:** Không. Cần raw observations trong 24 giờ hoặc representation phân phối có thể merge.

**Câu 4.** Weighted percentile có thể dùng request_count làm trọng số cho mỗi p95_host không?  
**Đáp án:** Không. Request count không biến một p95 scalar thành phân phối của host. Weight phải mô tả tần suất của chính giá trị expression đầu vào.

**Câu 5.** Khi nào có thể cộng histogram của hai host?  
**Đáp án:** Khi bucket boundaries, đơn vị, cách biểu diễn cumulative/non-cumulative và semantics đo lường tương thích.

**Câu 6.** p95 latency của hai service A và B đều 100 ms. p95 end-to-end có chắc là 200 ms không?  
**Đáp án:** Không. Phân vị tổng phụ thuộc tương quan giữa latency của A và B trên cùng request. Phải đo latency end-to-end theo request.

**Câu 7.** InfluxDB 3 Core dùng thuật toán gì trong approx_percentile_cont?  
**Đáp án:** t-digest; hàm trả percentile xấp xỉ, không phải trạng thái sketch để merge.

**Câu 8.** Tham số centroids ảnh hưởng thế nào?  
**Đáp án:** Nhiều centroids hơn có thể tăng độ chính xác xấp xỉ nhưng cần thêm memory.

**Câu 9.** Vì sao p95 của bucket 5 phút không thể lấy trung bình để ra p95 của một giờ?  
**Đáp án:** Mỗi p95 chỉ giữ một vị trí phân phối trong bucket; nó không giữ số lượng và hình dạng phân phối đủ để dựng population một giờ.

**Câu 10.** Nếu chỉ lưu scalar p50, p95, p99 và count, có thể khôi phục p90 bất kỳ của tập dữ liệu gốc không?  
**Đáp án:** Không. Một vài percentile và count không đủ mô tả toàn bộ phân phối; cần raw values hoặc histogram/sketch phù hợp.

## 12. Checklist trước khi tổng hợp percentile

- [ ] Xác định rõ population: host, service, endpoint, region hay toàn hệ thống.
- [ ] Giữ cùng đơn vị, time range, bộ lọc và quy tắc loại bỏ dữ liệu.
- [ ] Không SUM hoặc AVG các p50/p95/p99 để suy ra percentile tổng.
- [ ] Không cộng percentile của các thành phần request để suy ra percentile end-to-end.
- [ ] Tính lại percentile trên raw observations nếu dữ liệu còn sẵn.
- [ ] Nếu dùng histogram, xác minh bucket boundaries và semantics tương thích trước khi cộng.
- [ ] Nếu dùng sketch, merge trạng thái sketch tương thích; không merge scalar percentile.
- [ ] Chỉ dùng weighted percentile khi weight biểu diễn đúng số lần lặp của giá trị đầu vào.
- [ ] Ghi request_count cùng percentile để hiểu quy mô mẫu, nhưng không coi count là đủ để tái tạo phân phối.
- [ ] Phân biệt exact với approximate percentile; đánh giá sai số tail p95/p99 trên workload thực.
- [ ] Kiểm tra centroids và chi phí memory/query khi dùng t-digest.
- [ ] Đặt tên rõ cho chỉ số tùy chỉnh như mean_of_host_p95; không gắn nhãn global_p95 nếu chưa tính trên population chung.

### Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — SQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/): approx_median, approx_percentile_cont, t-digest, centroids và weighted approximate percentile.
2. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): danh sách hàm SQL và nhóm approximate functions được hỗ trợ.
3. [Apache DataFusion — Aggregate functions](https://datafusion.apache.org/user-guide/sql/aggregate_functions.html): ordered-set aggregates, percentile_cont, approx_percentile_cont và weighted percentile.
4. [Apache DataFusion — SQL window functions](https://datafusion.apache.org/user-guide/sql/window_functions.html): phân biệt window function với ordered-set aggregate dùng WITHIN GROUP.

**Ghi nhớ:** Percentile là vị trí trong phân phối, không phải số có thể cộng hoặc lấy trung bình. Muốn p95 tổng thể, hãy tính trên population gốc hoặc merge histogram/sketch tương thích. Một scalar p95 và số lượng mẫu không đủ tái tạo phân phối; weighted percentile chỉ đúng khi trọng số gắn với tần suất của từng giá trị quan sát.
