# Histogram cổ điển: bucket tích lũy, tổng giá trị và số quan sát

Một API có trung bình thời gian phản hồi 200 ms chưa chắc đã nhanh: phần lớn request có thể hoàn tất trong 50 ms, nhưng một tỷ lệ nhỏ mất vài giây. Muốn theo dõi độ trễ theo phân phối, tính tỷ lệ request đáp ứng SLO và ước lượng p95/p99, chỉ một <code>Gauge</code> hoặc một <code>Counter</code> riêng lẻ là không đủ. **Histogram cổ điển (classic histogram)** trong Prometheus ghi lại số quan sát nằm dưới các ngưỡng định trước, tổng giá trị đã quan sát và tổng số lần quan sát.

Bài học thuộc chương **Loại phép đo** trong module **OBSERVABILITY_METRICS_PROMETHEUS**, gắn kiến thức mô hình chuỗi thời gian với scrape, thiết kế nhãn, PromQL, recording/alerting rules, TSDB và Grafana. Mục tiêu là đọc được chính xác các metric <code>_bucket</code>, <code>_sum</code>, <code>_count</code>; tính toán được các đại lượng vận hành; và lựa chọn bucket cân bằng giữa độ chính xác với cardinality.

Sau bài học, bạn có thể:

- Giải thích vì sao bucket histogram cổ điển **tích lũy theo ngưỡng <code>le</code>**, không phải các nhóm rời nhau.
- Phân biệt ý nghĩa và mối quan hệ giữa <code>_bucket{le="+Inf"}</code>, <code>_count</code> và <code>_sum</code>.
- Dùng <code>rate</code>, <code>increase</code>, <code>histogram_quantile</code> và phép tổng hợp để tính throughput, mean, tỷ lệ dưới ngưỡng và percentile.
- Thiết kế bucket quanh mục tiêu SLO, đánh giá chi phí số lượng chuỗi và nhận diện những truy vấn dễ đưa ra kết luận sai.

## 1. Histogram giải quyết bài toán gì?

Giả sử hệ thống checkout nhận sáu request với thời gian xử lý tính bằng giây:

~~~text
0.05, 0.09, 0.17, 0.24, 0.60, 1.40
~~~

Nếu chỉ đo trung bình, ta biết tổng thời gian là 2,55 giây, trung bình 0,425 giây. Nhưng giá trị trung bình **không trả lời** được có bao nhiêu request hoàn tất trong 300 ms hoặc khoảng p95 nằm ở đâu.

Histogram lưu **phân phối đã được chia nhóm** thay vì giữ toàn bộ từng lần quan sát trong TSDB. Mỗi lần ứng dụng xử lý xong một request, chương trình gọi một phép <code>observe(durationSeconds)</code>. Instrumentation tăng các bộ đếm có liên quan trong histogram.

| Kiểu metric | Lưu gì? | Câu hỏi phù hợp |
|---|---|---|
| Counter | Một tổng đếm tăng dần | Có bao nhiêu request, lỗi, sự kiện? |
| Gauge | Một giá trị hiện thời tăng hoặc giảm | Còn bao nhiêu request đang chạy? |
| Classic histogram | Nhiều chuỗi bộ đếm bucket, tổng và số quan sát | Tỷ lệ nhanh hơn ngưỡng SLO? p95 xấp xỉ? |
| Summary | Tổng, số quan sát; có thể thêm quantile do client tính | Quantile trong cấu hình cửa sổ của từng client? |

Prometheus hiện cũng hỗ trợ **native histogram** với mẫu dữ liệu cấu trúc và hệ bucket khác. Bài này chỉ phân tích **classic histogram**, nơi mỗi bucket cùng tổng và số quan sát là những chuỗi float riêng biệt. Cú pháp truy vấn của native histogram có khác biệt; không áp dụng máy móc công thức <code>_bucket{le="..."}</code> cho dữ liệu native.

## 2. Ba họ metric của một classic histogram

Giả sử tên metric cơ sở là <code>http_request_duration_seconds</code>. Một classic histogram tạo các chuỗi:

| Tên chuỗi | Ý nghĩa | Ví dụ |
|---|---|---|
| <code>http_request_duration_seconds_bucket{le="0.1"}</code> | Tổng số lần quan sát có giá trị **nhỏ hơn hoặc bằng 0,1 giây** | Request trong tối đa 100 ms |
| <code>http_request_duration_seconds_bucket{le="0.3"}</code> | Tổng số lần quan sát nhỏ hơn hoặc bằng 0,3 giây | Request trong tối đa 300 ms |
| <code>http_request_duration_seconds_bucket{le="+Inf"}</code> | Tổng số lần quan sát ở mọi giá trị | Bucket bao phủ toàn bộ |
| <code>http_request_duration_seconds_sum</code> | Tổng **giá trị** của các quan sát, với đơn vị giây | Tổng thời gian xử lý |
| <code>http_request_duration_seconds_count</code> | Tổng **số lần** quan sát | Tổng số request được <code>observe()</code> |

Các đặc điểm cần nhớ:

1. Nhãn <code>le</code> là viết tắt của **less than or equal**: ngưỡng trên **bao gồm cả** giá trị đúng bằng ngưỡng. Nhãn này chỉ có ở chuỗi <code>_bucket</code>.
2. Mỗi bucket là một **counter tích lũy theo thời gian**, đồng thời giá trị bucket cũng **tích lũy theo ngưỡng**. Không được hiểu bucket <code>le="0.3"</code> chỉ chứa khoảng (0,1; 0,3].
3. Bucket <code>le="+Inf"</code> bao phủ tất cả quan sát và trong một classic histogram hợp lệ có giá trị bằng <code>_count</code> **tại cùng bộ nhãn và thời điểm**.
4. <code>_sum</code> đo **tổng đại lượng**, không phải tổng số quan sát. Đơn vị xuất phát từ tên metric: nếu hậu tố là <code>_seconds</code>, tổng là tổng giây; còn <code>_count</code> không có đơn vị giây.
5. Các chuỗi cùng tên cơ sở, cùng các nhãn khác <code>le</code> (như <code>job</code>, <code>instance</code>, <code>route</code>, <code>method</code>) tạo thành **một histogram logic**. Thay nhãn tạo histogram logic khác.

### Ví dụ dữ liệu exposition từ exporter

Sau sáu lần quan sát ở phần 1, nếu chọn ngưỡng 0,1; 0,3; 1 giây, một exporter có thể phát ra:

~~~text
# HELP http_request_duration_seconds Thoi gian xu ly HTTP request, giay
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{route="/checkout",le="0.1"} 2
http_request_duration_seconds_bucket{route="/checkout",le="0.3"} 4
http_request_duration_seconds_bucket{route="/checkout",le="1.0"} 5
http_request_duration_seconds_bucket{route="/checkout",le="+Inf"} 6
http_request_duration_seconds_sum{route="/checkout"} 2.55
http_request_duration_seconds_count{route="/checkout"} 6
~~~

Đây là dữ liệu tích lũy tại **một thời điểm minh họa**. Trong Prometheus thật, các chuỗi còn có thể được gắn nhãn <code>job</code> và <code>instance</code> từ quá trình scrape. Viết <code>le="1.0"</code> trong ví dụ để dễ đọc; các phiên bản Prometheus mới chuẩn hóa biểu diễn số trong nhãn <code>le</code>, nên khi xây query thực tế cần dùng dạng giá trị đã ingest (chẳng hạn <code>le="1"</code>) phù hợp phiên bản và dữ liệu.

## 3. Tự tính bucket: tích lũy theo ngưỡng

Với sáu quan sát <code>0.05, 0.09, 0.17, 0.24, 0.60, 1.40</code>, ta có:

| Bucket | Các quan sát được tính vào bucket | Giá trị tích lũy |
|---|---|---:|
| <code>le="0.1"</code> | 0,05; 0,09 | 2 |
| <code>le="0.3"</code> | 0,05; 0,09; 0,17; 0,24 | 4 |
| <code>le="1"</code> | 0,05; 0,09; 0,17; 0,24; 0,60 | 5 |
| <code>le="+Inf"</code> | Tất cả sáu giá trị | 6 |
| <code>_count</code> | Số lần gọi <code>observe()</code> | 6 |
| <code>_sum</code> | 0,05 + 0,09 + 0,17 + 0,24 + 0,60 + 1,40 | 2,55 giây |

Một lần quan sát 0,09 giây làm tăng **tất cả** bucket có ngưỡng từ 0,1 trở lên, không chỉ một bucket. Một lần quan sát 1,40 giây chỉ làm tăng bucket <code>+Inf</code> trong cấu hình này. Vì vậy, tại cùng timestamp, giá trị bucket theo <code>le</code> phải **không giảm** khi ngưỡng tăng (nếu bỏ qua sai số số học/lỗi dữ liệu).

~~~mermaid
flowchart LR
    A["≤ 0,1 giây<br/>2 quan sát"] -->|"cộng thêm 2"| B["≤ 0,3 giây<br/>4 quan sát"]
    B -->|"cộng thêm 1"| C["≤ 1 giây<br/>5 quan sát"]
    C -->|"cộng thêm 1"| D["≤ +Inf<br/>6 quan sát"]
~~~

Từ bucket tích lũy, có thể suy ra các **khoảng rời nhau** bằng phép trừ:

| Khoảng giá trị | Công thức | Số lần |
|---|---|---:|
| ≤ 0,1 giây | bucket(0,1) | 2 |
| (0,1; 0,3] giây | bucket(0,3) − bucket(0,1) | 2 |
| (0,3; 1] giây | bucket(1) − bucket(0,3) | 1 |
| > 1 giây | bucket(+Inf) − bucket(1) | 1 |

**Quan trọng:** các bucket trên cộng lại thành sáu quan sát chỉ **sau khi** đã chuyển sang khoảng rời nhau. Nếu cộng trực tiếp <code>2 + 4 + 5 + 6</code> sẽ đếm trùng nhiều lần.

## 4. Hai chiều tích lũy: theo ngưỡng và theo thời gian

Ví dụ trên là **ảnh chụp tại một thời điểm**. Classic histogram kiểu quan sát thông thường là bộ đếm: theo thời gian các bucket và <code>_count</code> tăng lên (trừ khi process restart/reset).

Giả sử sau lần scrape thứ nhất ở phần 3, ứng dụng xử lý thêm **hai request 0,25 giây và 1,50 giây**:

| Chuỗi | Giá trị trước | Giá trị sau | Tăng thêm giữa hai lần scrape |
|---|---:|---:|---:|
| <code>_bucket{le="0.1"}</code> | 2 | 2 | 0 |
| <code>_bucket{le="0.3"}</code> | 4 | 5 | 1 |
| <code>_bucket{le="1"}</code> | 5 | 6 | 1 |
| <code>_bucket{le="+Inf"}</code> | 6 | 8 | 2 |
| <code>_count</code> | 6 | 8 | 2 |
| <code>_sum</code> (giây) | 2,55 | 4,30 | 1,75 |

Để tính hoạt động **trong một khoảng thời gian**, dùng <code>rate(counter[5m])</code> (tốc độ/giây) hoặc <code>increase(counter[5m])</code> (mức tăng ước lượng trong cửa sổ). <code>rate</code> xử lý việc reset counter khi process khởi động lại; lấy <code>sum</code> các counter từ nhiều instance **trước rồi mới <code>rate</code>** có thể che dấu reset và dẫn tới sai số.

**Ngoại lệ về <code>_sum</code>:** Với độ trễ HTTP, quan sát luôn không âm nên <code>_sum</code> tăng dần và có thể tính <code>rate</code> như counter. Nếu histogram ghi đại lượng **có giá trị âm**, <code>_sum</code> có thể giảm, nên không thể áp dụng trực tiếp quy tắc counter/rate cho tổng giá trị đó. <code>_count</code> và <code>_bucket</code> của histogram quan sát thông thường vẫn là bộ đếm.

## 5. PromQL cơ bản: lưu lượng, trung bình và tỷ lệ đúng SLO

Các ví dụ tiếp theo giả định có dữ liệu histogram <code>http_request_duration_seconds</code> với các nhãn <code>job</code>, <code>instance</code>, <code>route</code>. Dữ liệu này do application/exporter xuất qua <code>/metrics</code>, Prometheus scrape và ghi trong TSDB; Grafana truy vấn từ Prometheus.

### 5.1. Tốc độ quan sát mỗi giây

~~~promql
sum by (job) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
~~~

Với giả định **mỗi HTTP request gọi <code>observe()</code> đúng một lần**, kết quả là số request/giây trung bình trong năm phút theo từng <code>job</code>. Nếu chỉ một phần request được quan sát hoặc gọi <code>observe()</code> nhiều lần, <code>_count</code> không còn bằng tổng traffic; cần kiểm tra instrumentation trước khi suy diễn.

Đếm số quan sát ước lượng trong cửa sổ 30 phút:

~~~promql
sum by (job) (
  increase(http_request_duration_seconds_count{job="api"}[30m])
)
~~~

<code>increase</code> có thể cho kết quả phân số do nội suy/ngoại suy theo độ dài cửa sổ; không cần ép nó thành số nguyên trước khi tổng hợp.

### 5.2. Thời gian xử lý trung bình

~~~promql
sum by (job) (
  rate(http_request_duration_seconds_sum{job="api"}[5m])
)
/
sum by (job) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
~~~

Tử số là **giây xử lý tích lũy tăng thêm mỗi giây thực**, mẫu số là **số quan sát tăng thêm mỗi giây thực**; thương số có đơn vị **giây/quan sát**. Không sử dụng <code>avg(http_request_duration_seconds_sum)</code> hoặc lấy trung bình các tỷ số theo từng instance: hai instance có lưu lượng rất khác nhau phải được cân theo **số lần quan sát**.

Ví dụ ở phần 3 cho trung bình mẫu **2,55 / 6 = 0,425 giây**. Trong một dashboard thực tế, công thức <code>rate(sum)/rate(count)</code> dùng dữ liệu thay đổi theo thời gian, chứ không phải tổng cộng từ lúc process khởi động.

Nếu không có quan sát mới trong cửa sổ, mẫu số có thể bằng 0; giá trị trung bình trở thành **không xác định**, không nên tự đánh giá là 0 giây.

### 5.3. Tỷ lệ request đáp ứng mục tiêu 300 ms

~~~promql
sum by (job) (
  rate(http_request_duration_seconds_bucket{job="api",le="0.3"}[5m])
)
/
sum by (job) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
~~~

Vì bucket <code>le="0.3"</code> đã chứa **tất cả** quan sát ≤ 300 ms, kết quả là tỷ lệ request đáp ứng ngưỡng. Với bộ dữ liệu sáu quan sát, tỷ lệ là **4/6 ≈ 66,7%**. Nhân thêm 100 để hiển thị **percent (0–100)** trong Grafana.

Đây là phép tính **trực tiếp từ bộ đếm** khi SLO trùng chính xác ngưỡng bucket, nên không phụ thuộc phép nội suy percentile. Để tính tỷ lệ nằm trong khoảng (0,1; 0,3] giây, có thể trừ hai tốc độ bucket (giữ đúng nhãn):

~~~promql
sum by (job) (
  rate(http_request_duration_seconds_bucket{job="api",le="0.3"}[5m])
)
-
sum by (job) (
  rate(http_request_duration_seconds_bucket{job="api",le="0.1"}[5m])
)
~~~

Hai bucket phải đo **cùng loại quan sát, cùng phạm vi nhãn và cùng khoảng thời gian**. Không trừ các nhóm có nhãn khác nhau mà chưa chủ động ghép vector.

## 6. Ước lượng p95/p99 bằng histogram_quantile()

Percentile là ước lượng một ngưỡng giá trị: ví dụ p95 khoảng 0,5 giây có nghĩa **xấp xỉ 95% quan sát nằm dưới hoặc bằng 0,5 giây** theo phân phối dữ liệu đã chia bucket. Classic histogram **không lưu từng thời gian request**; <code>histogram_quantile</code> phải **nội suy** bên trong khoảng bucket.

~~~promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
~~~

Giải thích thứ tự:

1. <code>rate(..._bucket[5m])</code> chuyển các bucket counter của từng target thành **tốc độ quan sát/giây trong mỗi bucket**.
2. <code>sum by (job, le)</code> cộng các target thuộc cùng <code>job</code> nhưng **giữ nhãn <code>le</code>** để hệ thống còn nhận biết ranh giới bucket.
3. <code>histogram_quantile(0.95, ...)</code> dùng dãy bucket đã được cộng để nội suy giá trị p95 của toàn job.

Để tách theo từng tuyến API, giữ thêm nhãn <code>route</code>:

~~~promql
histogram_quantile(
  0.99,
  sum by (job, route, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
~~~

### Vì sao kết quả chỉ là ước lượng?

Xét sáu quan sát ở phần 3. Nếu cần tìm p75, vị trí tương ứng là <code>0,75 × 6 = 4,5</code> quan sát. Bucket ≤ 0,3 giây chứa bốn quan sát; bucket ≤ 1 giây chứa năm. Vì không biết chính xác giá trị bên trong khoảng (0,3; 1], Prometheus giả định phân bố đều trong bucket để nội suy:

~~~text
p75 xấp xỉ = 0.3 + (4.5 - 4)/(5 - 4) * (1.0 - 0.3)
            = 0.65 giây
~~~

Giá trị **0,65 giây** chỉ là **ước lượng từ bucket**, dù ta biết trong dữ liệu gốc có một request 0,60 giây và một request 1,40 giây. Tăng số lượng bucket và đặt ranh giới gần miền quan trọng giúp giảm khoảng sai số giá trị. Bucket quá rộng quanh mục tiêu SLO làm p95 dễ thiếu chính xác.

**Chú ý đuôi phân phối:** Nếu quantile rơi vào bucket cuối <code>+Inf</code>, <code>histogram_quantile</code> trả về **ngưỡng trên của bucket hữu hạn ngay trước đó**, vì không thể nội suy trong khoảng vô hạn. Trong ví dụ sáu quan sát, p95 nằm trong bucket <code>+Inf</code>, nên kết quả có thể là **1 giây** dù đã có quan sát 1,40 giây. Đừng xem p95 histogram như một phép đo chính xác từng request.

Nếu thiếu bucket <code>+Inf</code>, không đủ số bucket hoặc dữ liệu bucket không hợp lệ, <code>histogram_quantile</code> có thể trả về <code>NaN</code> hay thông báo chẩn đoán. Hàm cũng có cơ chế điều chỉnh những giá trị bucket không đơn điệu do sai số số thực hoặc dữ liệu lỗi; khi thấy thông tin sửa monotonicity, cần kiểm tra exporter, recording rule và việc tổng hợp.

### Sai lầm: tổng hợp quantile thay vì tổng hợp histogram

~~~promql
# SAI về mặt thống kê: trung bình p95 của các instance
avg by (job) (
  histogram_quantile(
    0.95,
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)

# ĐÚNG mục tiêu p95 trên toàn job: cộng tốc độ bucket trước
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
~~~

Mỗi instance có thể xử lý số request khác nhau và phân phối khác nhau. **Trung bình các p95** không phải p95 của toàn bộ request. Một ưu thế lớn của histogram so với summary quantile tính ở client là có thể gộp các bucket tương thích của nhiều replica **trước** khi tìm percentile.

## 7. Thiết kế bucket đúng với đơn vị đo và SLO

Bucket được chọn lúc instrument ứng dụng (hoặc theo cơ chế chuyển đổi của hệ thống nhận metrics). Một histogram classic thông thường có **ranh giới bucket cố định**. Cần dựa trên phân phối dự kiến và điều kiện mà dashboard/alert sẽ sử dụng.

Ví dụ với latency HTTP có mục tiêu <code>95% request ≤ 0,3 giây</code> và quan tâm mức nghiêm trọng trên 1,2 giây:

~~~text
Ranh giới hữu hạn đề xuất (giây):
0.05, 0.10, 0.20, 0.30, 0.45, 0.75, 1.20, 2.00, 5.00
Thêm bucket +Inf do thư viện histogram quản lý.
~~~

Ranh giới 0,3 giây giúp tính **chính xác tỷ lệ đạt 300 ms theo bộ đếm**, còn nhiều bucket quanh 0,3 giúp nội suy p95 ổn hơn. Các bucket lớn hơn ghi nhận request chậm đáng kể. Không nhất thiết dùng càng nhiều bucket càng tốt.

| Quyết định | Hệ quả |
|---|---|
| Bucket quá thưa | p95/p99 bị nội suy trên khoảng rộng; khó định vị tail latency |
| Bucket quá dày | Tăng số series, RAM, TSDB, dữ liệu remote write và chi phí truy vấn |
| Không có ranh giới đúng ngưỡng SLO | Tỷ lệ đạt SLO cần ước lượng hoặc thay đổi instrumentation |
| Mỗi replica dùng cấu hình bucket khác nhau | Gộp bucket giữa replica có thể sai hoặc thiếu nghĩa |
| Dùng milliseconds trong giá trị nhưng tên metric <code>_seconds</code> | Sai đơn vị, panel và alert bị lệch hệ số 1000 |
| Dùng nhãn chứa ID request, user, URL động | Cardinality tăng theo lượt truy cập; cần chuẩn hóa route |

### Tính chi phí chuỗi

Nếu histogram có **k ranh giới hữu hạn**, theo kiểu classic nó tạo **k + 3 series cho mỗi tổ hợp nhãn được khởi tạo**:

~~~text
k bucket hữu hạn
1 bucket +Inf
1 chuỗi _sum
1 chuỗi _count
----------------
= k + 3 chuỗi
~~~

Ví dụ một histogram có **7 ngưỡng hữu hạn**, 4 route cố định, 2 method, 5 instance. Nếu mọi tổ hợp đều được quan sát/khởi tạo, số series xấp xỉ:

~~~text
(7 + 3) × 4 × 2 × 5 = 400 chuỗi
~~~

Đây mới là **một** metric logic; nhiều histogram cùng các nhãn có thể khuếch đại số chuỗi. Vì vậy các nhãn <code>route</code> nên mang mẫu đường dẫn như <code>/users/{id}</code>, tránh <code>/users/12345</code> cho từng người dùng. Relabeling/metric relabeling có thể hỗ trợ lọc, nhưng thiết kế nhãn đúng từ instrumentation vẫn là giải pháp căn bản.

**Thay bucket sau khi triển khai** cũng là thay cách biểu diễn phân phối. Nếu trộn dữ liệu cũ/mới có ranh giới khác nhau trong cùng một truy vấn range hoặc giữa nhiều instance, kết quả quantile có thể bị méo. Cần phối hợp rollout, kiểm tra sự tương thích và dự trù khoảng thời gian chuyển tiếp.

## 8. Ví dụ instrumentation thực hành bằng Python

Mã minh họa sau dùng thư viện client Prometheus cho Python; chạy ở môi trường thử nghiệm có cài <code>prometheus_client</code>. Nó phát một histogram có nhãn hữu hạn và endpoint HTTP <code>/metrics</code> tại cổng 8000.

~~~python
import random
import time
from prometheus_client import Histogram, start_http_server

REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    labelnames=("method", "route"),
    buckets=(0.05, 0.10, 0.20, 0.30, 0.45, 0.75, 1.20, 2.0, 5.0),
)

start_http_server(8000)

while True:
    # Giả lập một request /checkout; chương trình thật đo thời gian thực.
    duration_seconds = random.uniform(0.02, 0.80)
    REQUEST_DURATION.labels(
        method="GET",
        route="/checkout",
    ).observe(duration_seconds)
    time.sleep(0.5)
~~~

Trong ứng dụng thật, <code>observe()</code> phải nhận **thời gian request đo được**, thường bằng monotonic clock hoặc middleware HTTP. Đo và gọi <code>observe()</code> **đúng một lần** cho mỗi request thuộc phạm vi đã xác định. Ví dụ chỉ tạo dữ liệu giả để nhìn rõ bucket; nó không đại diện phân phối latency sản xuất.

Prometheus có thể scrape exporter từ nơi tiến trình Prometheus truy cập được:

~~~yaml
scrape_configs:
  - job_name: api
    scrape_interval: 15s
    static_configs:
      - targets: ["demo-exporter:8000"]
~~~

Tên <code>demo-exporter</code> là hostname minh họa; nếu chương trình và Prometheus ở những mạng khác nhau, thay bằng địa chỉ mà Prometheus phân giải được. Sau khi scrape thành công, truy vấn:

~~~promql
http_request_duration_seconds_count{job="api"}
http_request_duration_seconds_bucket{job="api",le="0.3"}
http_request_duration_seconds_sum{job="api"}
~~~

Chú ý các chuỗi phụ thuộc nhãn <code>method</code> và <code>route</code> sẽ chỉ xuất hiện sau khi chúng được khởi tạo qua <code>labels(...).observe(...)</code>, trừ khi instrumentation khởi tạo trước bộ nhãn.

## 9. Recording rule và dashboard Grafana

Khi cùng biểu thức p95 hoặc tỷ lệ đáp ứng SLO được dùng ở nhiều dashboard, có thể dùng **recording rule** để tính sẵn các tốc độ bucket đã tổng hợp theo <code>job</code>. Ví dụ:

~~~yaml
groups:
  - name: api-histogram
    interval: 30s
    rules:
      - record: job:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (job, le) (
            rate(http_request_duration_seconds_bucket{job="api"}[5m])
          )
      - record: job:http_request_duration_seconds_count:rate5m
        expr: |
          sum by (job) (
            rate(http_request_duration_seconds_count{job="api"}[5m])
          )
~~~

Sau đó panel Grafana tính p95 qua:

~~~promql
histogram_quantile(
  0.95,
  job:http_request_duration_seconds_bucket:rate5m
)
~~~

Và tỷ lệ request ≤ 300 ms qua:

~~~promql
job:http_request_duration_seconds_bucket:rate5m{le="0.3"}
/
job:http_request_duration_seconds_count:rate5m
~~~

**Vì sao phải giữ <code>le</code> ở recording rule bucket?** Nếu dùng <code>sum by (job)</code> và bỏ <code>le</code>, các bucket có ngưỡng khác nhau bị cộng lẫn, không còn phân phối để <code>histogram_quantile</code> tính toán.

Gợi ý bố cục dashboard cho <code>job="api"</code>:

| Panel | PromQL chính | Đơn vị và mục đích |
|---|---|---|
| Throughput | <code>sum(rate(http_request_duration_seconds_count{job="api"}[5m]))</code> | req/s; nhìn mức tải |
| Mean latency | <code>sum(rate(..._sum[5m])) / sum(rate(..._count[5m]))</code> | giây; so tổng giá trị / tổng quan sát |
| p95 latency | <code>histogram_quantile(0.95, sum by (le)(rate(..._bucket[5m])))</code> | giây; nhìn phân phối ở phần đuôi |
| SLO pass ratio | <code>sum(rate(..._bucket{le="0.3"}[5m])) / sum(rate(..._count[5m]))</code> | 0–1 hoặc ×100%; tỷ lệ dưới ngưỡng |
| Histogram bucket rates | <code>sum by (le)(rate(..._bucket[5m]))</code> | số quan sát/giây **tích lũy**; xem phân phối |

Trong bảng trên, dấu <code>...</code> chỉ rút gọn tên metric dài để dễ đọc; **không phải biểu thức có thể copy nguyên xi**. Dùng những biểu thức đầy đủ ở phần 5–6 khi tạo panel. Nếu cần alert SLO, điều kiện ngưỡng được đánh giá tại **Prometheus alerting rule**; Alertmanager nhận alert và điều phối notification. Grafana chỉ hiển thị dữ liệu trong kiến trúc này.

## 10. Chẩn đoán sai lệch histogram

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh và xử lý |
|---|---|---|
| <code>_bucket{le="+Inf"}</code> và <code>_count</code> khác nhau | So sánh nhầm nhãn/timestamp, dữ liệu không đồng nhất, exporter lỗi | So cùng <code>job</code>, <code>instance</code>, <code>route</code> và cùng thời điểm |
| p95 trống hoặc <code>NaN</code> | Chưa có mẫu trong cửa sổ, không đủ bucket, thiếu <code>+Inf</code>, sai nhãn <code>le</code> | Truy vấn riêng <code>_bucket</code>, <code>_count</code>, <code>rate(...[5m])</code>; kiểm tra số ngưỡng |
| p95 thay đổi đột ngột khi tăng traffic | Bucket quanh tail quá rộng, thay phân phối thực hoặc trộn layout khác nhau | So bucket rates và cấu hình instrumentation giữa replica |
| p95 toàn service sai nhưng từng instance có vẻ đúng | Đã trung bình các quantile thay vì cộng bucket | Sửa thành <code>histogram_quantile(..., sum by (le, ...)(rate(bucket[5m])))</code> |
| Tỷ lệ SLO lớn hơn 1 hoặc âm bất thường | Trộn nhãn không khớp, tổng hợp bucket sai, dữ liệu không đơn điệu | Đối chiếu scope numerator/denominator, kiểm tra cùng label set và reset |
| Metric không còn tăng nhưng panel hiển thị 0 req/s | Không có request mới, hoặc metric đã biến mất và query bị biến đổi về 0 | Xem <code>up</code>, instant <code>_count</code>, staleness, time range |
| TSDB hoặc query rất tốn bộ nhớ | Quá nhiều bucket/route/instance, nhãn động cao cardinality | Đếm series, thu gọn nhãn, chọn lại ranh giới có ích |
| Tốc độ tăng âm hay nhảy bất thường quanh restart | Tính chênh lệch raw counter hoặc tổng hợp sai trước khi rate | Tính <code>rate</code> cho từng series trước, sau đó mới tổng hợp |

### Kiểm tra tính đơn điệu bucket

Với cùng nhãn, kỳ vọng <code>bucket(le="0.1") ≤ bucket(le="0.3") ≤ bucket(le="+Inf")</code>. Để so sánh cặp bucket ở cùng một instance, cần loại nhãn <code>le</code> khỏi phép ghép:

~~~promql
http_request_duration_seconds_bucket{job="api",le="0.1"}
>
ignoring (le)
http_request_duration_seconds_bucket{job="api",le="0.3"}
~~~

Query trên **chỉ trả về** những bộ nhãn có giá trị bucket 0,1 lớn hơn bucket 0,3 (bất thường). Nó không phát hiện mọi lỗi (ví dụ thiếu một bucket hoặc trộn layout); dùng kết hợp kiểm tra exposition, cấu hình client và cảnh báo của <code>histogram_quantile</code>.

## 11. Bài tập tự kiểm chứng

**Bài 1 — Đọc số liệu thô.** Với các bucket <code>le="0.1": 2</code>, <code>le="0.3": 4</code>, <code>le="1": 5</code>, <code>le="+Inf": 6</code>, hãy tính số request trong (0,1; 0,3] giây; tỷ lệ request ≤ 0,3 giây; số request > 1 giây. Kết quả lần lượt: **2 request, 4/6 ≈ 66,7%, 1 request**.

**Bài 2 — Tính mean.** Nếu <code>_sum = 2.55</code> và <code>_count = 6</code>, mean là **0,425 giây**. Nếu hai instance có mean lần lượt 0,2 giây (100 request) và 1 giây (1 request), mean cả service **không phải** (0,2 + 1)/2 = 0,6 giây; phải tính tổng sum chia tổng count, được khoảng **0,2079 giây**.

**Bài 3 — Viết query đúng.** Bạn có hai instance cùng xuất classic histogram với cùng bộ bucket và cần p99 toàn service trong 10 phút. Biểu thức:

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{job="api"}[10m])
  )
)
~~~

**Bài 4 — Chọn bucket.** Nếu SLO là 95% request trong tối đa **250 ms**, hãy bảo đảm bucket có ngưỡng **0,25 giây** rồi tính tỷ lệ bằng <code>rate(_bucket{le="0.25"}[5m]) / rate(_count[5m])</code> với phép tổng hợp tương ứng. Một bucket ở 0,3 giây **không đủ** để trả lời chính xác mục tiêu 0,25 giây.

**Bài 5 — Tìm lỗi.** Nếu một dashboard lấy <code>avg by (job)(histogram_quantile(...))</code> từ từng replica, hãy thay bằng công thức tính <code>rate</code> cho từng bucket, <code>sum by (job, le)</code>, rồi mới <code>histogram_quantile</code>. Giải thích rằng quantile không thể cộng hoặc trung bình như counter.

## 12. Tài liệu tham khảo chính thức

- [Prometheus – Metric types](https://prometheus.io/docs/concepts/metric_types/): định nghĩa classic histogram, các hậu tố và quan hệ giữa bucket <code>+Inf</code> với count.
- [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/): thiết kế bucket, mean, Apdex, quantile và lựa chọn classic/native.
- [Prometheus – Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, <code>histogram_quantile</code> cùng các giới hạn nội suy.
- [Prometheus – Understanding metric types](https://prometheus.io/docs/tutorials/understanding_metric_types/): ví dụ quan sát và đếm bucket.

Điểm mấu chốt: **bucket classic histogram đếm tích lũy theo ngưỡng; <code>_count</code> đếm quan sát; <code>_sum</code> cộng giá trị quan sát**. Khi phân tích theo thời gian, chuyển các counter thành tốc độ bằng <code>rate</code>. Khi phân tích nhiều instance, **cộng các bucket tương thích trước khi tính quantile**. Thiết kế đúng ranh giới bucket và nhãn giúp biểu đồ, alert và TSDB vừa có ý nghĩa thống kê vừa kiểm soát được chi phí vận hành.
