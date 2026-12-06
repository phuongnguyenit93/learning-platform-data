# Phân biệt mẫu số thực với mẫu native histogram

Trong Prometheus, một chuỗi thời gian được xác định bởi **tên metric và tập label**. Tại mỗi thời điểm, chuỗi có một **sample** (mẫu dữ liệu): **mẫu số thực (float sample)** hoặc **mẫu native histogram (native histogram sample)**. Hai dạng sample khác nhau ở chính kiểu giá trị được lưu trữ, được truy vấn và tổng hợp. Việc hiểu nhầm một histogram có “nhiều bucket” với “nhiều chuỗi thời gian” sẽ dẫn đến PromQL sai, dashboard trống hoặc tính nhầm cardinality.

Bài thuộc chương **Mô hình dữ liệu** của **OBSERVABILITY_METRICS_PROMETHEUS**. Kiến thức này là nền tảng để vận hành scrape/discovery/relabeling, thiết kế nhãn, viết PromQL, recording và alerting rules, đọc dữ liệu trong Grafana, quản lý TSDB và xử lý hiệu năng khi tăng số lượng chuỗi. **Mục tiêu** là đọc được một sample, nhận ra kiểu giá trị của nó và lựa chọn phép toán phù hợp.

## 1. Một sample trong mô hình dữ liệu Prometheus

Hình dung một chuỗi thời gian như sau:

~~~text
metric name + labels
       |
       v
http_requests_total{job="api",instance="api-1",status="200"}
       |
       +---- 12:00:00 ---- 100
       +---- 12:00:15 ---- 125
       +---- 12:00:30 ---- 139
~~~

Mỗi dòng dữ liệu ở một thời điểm gồm:

1. **Timestamp:** mốc thời gian có độ chính xác đến mili giây trong mô hình dữ liệu.
2. **Value:** một giá trị **float64** hoặc một đối tượng **native histogram**.

Tên metric và tập label nhận diện **time series**, không phải nhận diện kiểu sample. Thay đổi label, chẳng hạn từ **instance="api-1"** sang **instance="api-2"**, tạo một chuỗi thời gian khác. Cùng một chuỗi có thể chứa float samples ở một giai đoạn và native histogram samples ở giai đoạn khác nếu hệ thống thay đổi cách xuất hoặc nhập dữ liệu; đây là một vấn đề thực tế khi di trú.

~~~mermaid
flowchart TD
    A["Chuỗi thời gian: tên metric + tập label"] --> B["Các sample theo timestamp"]
    B --> C["Float sample: một số float64"]
    B --> D["Native histogram sample: count + sum + bucket distribution"]
    C --> E["TSDB lưu mẫu, PromQL tính toán"]
    D --> E
~~~

**Không nhầm ba khái niệm:**

- **Float sample** và **native histogram sample** là **kiểu giá trị của mẫu**.
- **Counter, Gauge, Histogram** mô tả **ngữ nghĩa metrics**; counter/gauge không đồng nghĩa với một kiểu giá trị mới trong TSDB.
- **Scalar, instant vector, range vector, string** là **kiểu kết quả biểu thức PromQL**. Một instant vector có thể chứa sample giá trị float, native histogram hoặc hỗn hợp ở các chuỗi khác nhau. Một range vector có thể chứa nhiều thời điểm của từng chuỗi.

Ví dụ biểu thức **up{job="api"}** thường trả instant vector gồm các float samples bằng 0 hoặc 1. Một biểu thức chọn trực tiếp native histogram cũng trả instant vector, nhưng giá trị mỗi phần tử có thể là histogram thay vì một số.

## 2. Mẫu số thực (float sample) là gì?

Mẫu số thực có **một giá trị số float64 tại một timestamp**. Đây là dạng sample quen thuộc khi scrape counter, gauge và tất cả các chuỗi cấu thành classic histogram.

Các ví dụ:

~~~text
# Ví dụ dạng text exposition, giá trị minh họa:
up{job="api",instance="api-1:8000"} 1
http_requests_total{job="api",status="200"} 1250
process_resident_memory_bytes{job="api"} 268435456
node_load1{instance="node-1:9100"} 0.82
~~~

Dù các metric biểu đạt ý nghĩa khác nhau, mỗi dòng vẫn chứa một số. Một sample đơn lẻ **1250** của Counter không tự chứa quy tắc “chỉ tăng”; cách diễn giải đến từ kiểu metric/metadata, quy ước đặt tên và ngữ nghĩa instrumentation. Cả một Counter và Gauge có thể được biểu diễn bằng float samples.

| Metric | Thông thường | Giá trị biểu diễn điều gì? | Cách truy vấn hay dùng |
|---|---|---|---|
| **http_requests_total** | Counter dạng float | Tổng số request tích lũy đến thời điểm scrape | **rate()**, **increase()** |
| **queue_depth** | Gauge dạng float | Số phần tử đang ở hàng đợi | So sánh ngưỡng, **avg_over_time()** |
| **up** | Gauge dạng float | Prometheus scrape target thành công (1) hay thất bại (0) | **== 0**, **min_over_time()** |
| **http_request_duration_seconds_bucket** | Counter dạng float của classic histogram | Số quan sát có giá trị không vượt mức **le** | **rate()** rồi **histogram_quantile()** |

Các giá trị float theo chuẩn IEEE 754 có thể bao gồm **NaN**, **+Inf**, **-Inf** trong những tình huống được hỗ trợ, nhưng điều đó không biến chúng thành histogram. Khi thấy một giá trị có dấu thập phân, không thể suy ra nó là Gauge; một Counter cũng dùng float64.

### 2.1. Diễn giải sự thay đổi float samples

Giả sử Counter của một instance được scrape lúc 12:00, 12:01, 12:02 lần lượt là **100**, **160**, **220**. Trong hai phút nó tăng 120, tương đương trung bình 1 request/giây. Cú pháp PromQL thực tế thường dùng:

~~~promql
rate(http_requests_total{instance="api-1:8000"}[5m])
~~~

**rate()** ước lượng tốc độ tăng mỗi giây, có xử lý các lần Counter reset và sự lệch thời điểm scrape. Lấy **220 - 100** thủ công để tạo cảnh báo không đầy đủ trong trường hợp target restart hoặc không có đủ mẫu.

Với Gauge như **queue_depth**, truy vấn **rate(queue_depth[5m])** thường không trả lời câu hỏi về số phần tử hiện tại; nên truy vấn trực tiếp hoặc dùng **avg_over_time()**, **max_over_time()** tùy câu hỏi.

## 3. Mẫu native histogram là gì?

Native histogram sample lưu **một phân phối các quan sát trong một giá trị tổng hợp**. Một sample thường mang thông tin:

- **Count:** số lần quan sát.
- **Sum:** tổng giá trị các quan sát.
- **Buckets:** số quan sát thuộc các khoảng giá trị; native histogram có thể dùng lược đồ bucket theo hàm mũ tiêu chuẩn hoặc các ranh giới tùy chỉnh tùy nguồn dữ liệu.
- **Bucket schema, độ rộng vùng zero, các bucket âm/dương khi phù hợp:** thông tin cần để diễn giải phân phối.
- **Counter hoặc gauge flavor:** khác với float sample, native histogram sample có thể mang thông tin về ngữ nghĩa counter/gauge của histogram.

Điểm đáng nhớ là **buckets là thành phần của một sample**, không phải mặc nhiên mỗi bucket là một time series. Khi Prometheus scrape một endpoint đã xuất native histogram bằng giao thức hỗ trợ, có thể nhận một sample histogram cho một bộ label ở một timestamp.

### 3.1. Ví dụ phân phối thời gian request

Một ứng dụng quan sát 5 request có thời gian xử lý:

~~~text
0.05 s, 0.08 s, 0.12 s, 0.35 s, 0.60 s
~~~

Khi đó:

- Count = **5**.
- Sum = **1.20 giây**.
- Trung bình = **1.20 / 5 = 0.24 giây**.
- Phân phối theo khoảng cho phép ước lượng phần lớn request rơi vào vùng độ trễ nào.

Sơ đồ sau là **mô hình khái niệm để học**, không phải payload text exposition hay JSON chính xác của native histogram. Ranh giới minh họa bên dưới được đơn giản hóa; một native histogram thật còn có schema và cách mã hóa bucket riêng:

~~~text
http_request_duration_seconds{job="api",instance="api-1"}
  timestamp: 12:00:00
  native_histogram_value:
    count: 5
    sum: 1.20
    buckets (giản lược):
      (0,    0.1] : 2
      (0.1,  0.5] : 2
      (0.5,  1.0] : 1
~~~

Lúc 12:00:15, cùng series có thể nhận **một native histogram sample khác**, chẳng hạn count tích lũy tăng lên 30 và các bucket cũng tăng theo nếu đây là **counter histogram**. Không có nghĩa Prometheus lưu riêng 30 điểm dữ liệu về từng request. Nó lưu một biểu diễn thống kê của những quan sát đã được instrumentation tổng hợp.

Native histogram có thể sử dụng bucket có độ phân giải cao hơn classic histogram mà không phải cấu hình một danh sách dài bucket cố định cho mỗi phép đo. Bucket theo lược đồ hàm mũ thường có tỷ lệ độ rộng tương đối, với vùng zero riêng và khả năng biểu diễn giá trị âm. Kích thước mỗi sample phụ thuộc vào số bucket thực có, lược đồ và các đặc tính mã hóa; **một native histogram sample lớn hơn một float sample** xét theo lượng thông tin, dù một metric native histogram có thể cần ít time series hơn nhiều chuỗi **_bucket** của classic histogram.

### 3.2. Counter histogram và gauge histogram

Histogram biểu thị thời gian xử lý request kể từ khi tiến trình khởi động thường có **counter flavor**: count và các bucket tích lũy tăng khi có thêm quan sát. Histogram mô tả phân phối tại một thời điểm, chẳng hạn phân phối tuổi các tác vụ đang nằm trong hàng đợi, có thể mang **gauge flavor**.

Cần phân biệt **histogram đang tích lũy** và **histogram sau rate()**:

- Với counter histogram, **rate(metric[5m])** tạo một histogram biểu diễn tốc độ quan sát theo giây trong từng bucket, count và sum. Kết quả này có tính chất một gauge histogram trong biểu thức PromQL.
- Với gauge histogram, **rate()** không diễn đạt “tốc độ sự kiện tích lũy” như thường kỳ vọng và có thể dẫn tới cảnh báo về flavor. Tùy mục đích cần dùng dữ liệu phân phối hiện tại, hoặc các hàm delta dành cho gauge histogram.

Vì native histogram mang flavor, Prometheus có cơ sở để phát cảnh báo khi dùng các phép toán không phù hợp. Float sample **không tự lưu flavor**, nên người truy vấn phải hiểu semantic của metric.

## 4. Classic histogram có phải là native histogram không?

**Không.** Classic histogram là một **họ nhiều chuỗi thời gian chứa float samples**. Ví dụ một Histogram cổ điển mang tên gốc **http_request_duration_seconds** có thể xuất:

~~~text
http_request_duration_seconds_bucket{job="api",le="0.1"} 20
http_request_duration_seconds_bucket{job="api",le="0.3"} 55
http_request_duration_seconds_bucket{job="api",le="1"} 90
http_request_duration_seconds_bucket{job="api",le="+Inf"} 100
http_request_duration_seconds_sum{job="api"} 25.0
http_request_duration_seconds_count{job="api"} 100
~~~

Đây là **sáu chuỗi float sample**, vì tên metric và/hoặc nhãn **le** khác nhau. Bucket classic là **tích lũy**: bucket **le="0.3"** đếm tất cả quan sát có giá trị không quá 0.3 giây, bao gồm các quan sát đã nằm trong bucket **le="0.1"**. Bucket **+Inf** cho biết số quan sát tổng cộng và phải bằng **_count** nếu cùng thời điểm/same label set đúng.

Ngược lại, native histogram thường xuất một sample gắn với tên gốc **http_request_duration_seconds** cho bộ nhãn đó; count, sum và các bucket nằm trong sample. Với dạng native, truy vấn **http_request_duration_seconds_bucket** có thể không tồn tại nếu ứng dụng không đồng thời xuất classic histogram.

~~~mermaid
flowchart LR
    O["100 quan sát request latency"] --> C["Classic histogram"]
    O --> N["Native histogram"]
    C --> C1["_bucket{le=...}: nhiều chuỗi float"]
    C --> C2["_sum: chuỗi float"]
    C --> C3["_count: chuỗi float"]
    N --> N1["Một chuỗi; mỗi sample là histogram<br/>chứa count, sum, buckets"]
~~~

### 4.1. Bảng so sánh ba dạng thường gặp

| Đặc điểm | Float sample thông thường | Classic histogram | Native histogram |
|---|---|---|---|
| **Giá trị của một sample** | Một số float64 | Mỗi sample vẫn là một số float64 | Một cấu trúc gồm count, sum, buckets... |
| **Số chuỗi cho một bộ label gốc** | Thường một | Nhiều chuỗi (**_bucket** theo **le**, **_sum**, **_count**) | Thường một cho metric histogram |
| **Metric name trong truy vấn** | Tên metric trực tiếp | **_bucket**, **_sum**, **_count** | Tên gốc của histogram |
| **Bucket** | Không có trong sample | Số lượng chuỗi tùy số mức **le** | Thành phần bên trong sample |
| **Bucket boundaries** | Không áp dụng | Thường đặt trước ở instrumentation | Có thể dùng schema hàm mũ tiêu chuẩn hoặc tùy chỉnh |
| **Tính đồng bộ count/sum/buckets** | Không áp dụng | Các chuỗi thành phần có thể được xử lý riêng | Các thành phần đi cùng một sample |
| **PromQL p95 phổ biến** | Không trực tiếp áp dụng | **histogram_quantile()** trên **rate(_bucket)** | **histogram_quantile()** trên **rate(metric gốc)** |
| **Cardinality** | Theo tập label | Nhân thêm số bucket và các chuỗi phụ | Không nhân số chuỗi theo số bucket bên trong sample |

**Lưu ý:** Có thể xuất classic và native histogram cho cùng một họ metric trong một số cấu hình nhằm hỗ trợ chuyển đổi. Việc nhìn thấy cả các chuỗi **_bucket** và sample native không có nghĩa chúng là cùng kiểu sample.

### 4.2. Lỗi gọi tên phổ biến

- “Histogram là một loại sample riêng” chỉ đúng khi đang nói **native histogram sample**. Classic histogram không tạo ra loại sample histogram của PromQL.
- “Một metric có tên **_bucket** chắc chắn là native histogram” là sai; trong thiết kế thông thường, hậu tố đó thuộc **classic histogram**.
- “Native histogram không có buckets” là sai; native histogram **có buckets**, nhưng buckets được chứa bên trong sample.
- “Đổi tên metric để bỏ **_bucket** là đủ di trú sang native” là sai; nguồn dữ liệu phải thật sự xuất hoặc được chuyển đổi thành native histogram và đường ingestion phải hỗ trợ.

## 5. PromQL khác nhau thế nào theo kiểu sample?

Các hàm PromQL không nhất thiết xử lý float và histogram giống nhau. Ví dụ sau giả định metric thời gian xử lý request tên gốc **http_request_duration_seconds**, target được scrape 15 giây/lần và các metric đều là Counter hoặc counter histogram tích lũy.

### 5.1. Tính p95 độ trễ qua nhiều instance

**Classic histogram:** lấy tốc độ tăng của từng chuỗi bucket, sau đó tổng hợp theo **job** và **le** để giữ ranh giới bucket:

~~~promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

**Native histogram:** lấy tốc độ tăng của histogram sample, tổng hợp theo **job** rồi tính quantile. Không cần giữ nhãn **le**, vì native histogram không biểu diễn mỗi bucket như một series có nhãn **le**:

~~~promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

**histogram_quantile()** đưa ra ước lượng quantile từ phân phối bucket, không truy xuất lại độ trễ từng request. Độ chính xác phụ thuộc độ phân giải của histogram và nội suy bên trong bucket.

**Thứ tự rất quan trọng:** áp dụng **rate() trước sum()** để mỗi instance được xử lý Counter reset riêng. Nếu cộng giá trị tích lũy giữa các replica trước rồi mới rate, một replica khởi động lại có thể làm kết quả sai.

### 5.2. Tổng request/giây

Khi có Counter độc lập **http_requests_total** (float), tốc độ request là:

~~~promql
sum by (job) (rate(http_requests_total[5m]))
~~~

Với **classic histogram**, trường **_count** là một Counter float bình thường:

~~~promql
sum by (job) (rate(http_request_duration_seconds_count[5m]))
~~~

Với **native histogram**, phải **trích count từ histogram** sau khi rate:

~~~promql
sum by (job) (
  histogram_count(rate(http_request_duration_seconds[5m]))
)
~~~

Có thể tương đương về mục đích với:

~~~promql
histogram_count(
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
~~~

Phép **histogram_count()** trả về **float samples** đại diện count, không còn giá trị histogram sau bước này. Tùy cách nhóm labels, hai biểu thức thường cho kết quả tương đương về mặt số học nếu các histogram cộng gộp tương thích.

### 5.3. Thời gian xử lý trung bình

Với classic histogram, sử dụng **_sum** và **_count**, lấy rate của cả hai rồi chia:

~~~promql
sum by (job) (rate(http_request_duration_seconds_sum[5m]))
/
sum by (job) (rate(http_request_duration_seconds_count[5m]))
~~~

Với native histogram, lấy tỷ lệ sum/count từ histogram rate đã gộp:

~~~promql
histogram_avg(
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
~~~

Hoặc viết tường minh:

~~~promql
histogram_sum(sum by (job) (rate(http_request_duration_seconds[5m])))
/
histogram_count(sum by (job) (rate(http_request_duration_seconds[5m])))
~~~

**histogram_avg()** là một hàm chuyên biệt, trích trung bình **các quan sát bên trong histogram**. Nó khác **avg()** (toán tử aggregation) áp dụng trên các histogram: **avg()** dùng để tính trung bình giữa **các sample histogram**, tạo ra một histogram khác.

Không lấy trung bình đơn giản của các trung bình theo instance khi các instance có số request khác nhau; cần gộp dựa trên tổng sum và count để được trung bình có trọng số.

### 5.4. Tỷ lệ request dưới ngưỡng SLO

Một ví dụ khác với native histogram là ước lượng tỷ lệ request có độ trễ từ **0 đến 0.3 giây**:

~~~promql
histogram_fraction(
  0,
  0.3,
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
~~~

**histogram_fraction()** trả giá trị dạng float, thường nằm trong khoảng 0 đến 1 khi dữ liệu phù hợp. Đây là **ước lượng dựa trên bucket**, không phải đếm chính xác từng request. Với dữ liệu có thể chứa giá trị âm, phải cân nhắc cận dưới thích hợp (ví dụ **-Inf**). Trường hợp latency request thông thường không âm.

Classic histogram muốn tính tỷ lệ vượt/đạt một ngưỡng thường dùng tỷ lệ bucket **le** so với bucket **+Inf** hoặc **_count**; ranh giới bucket phải khớp ngưỡng cần đo để diễn giải chính xác theo cách đếm tích lũy.

### 5.5. Tóm tắt các hàm liên quan native histogram

| Hàm/Toán tử | Kiểu đầu vào hữu ích | Kiểu kết quả chủ yếu | Ghi chú |
|---|---|---|---|
| **rate(native_histogram[5m])** | Range vector histogram counter | Histogram samples | Tốc độ mỗi giây trong count/sum/buckets |
| **increase(native_histogram[5m])** | Range vector histogram counter | Histogram samples | Mức tăng trong khoảng truy vấn, có ngoại suy |
| **histogram_count()** | Instant vector chứa native histogram | Float samples | Trích count |
| **histogram_sum()** | Instant vector chứa native histogram | Float samples | Trích sum |
| **histogram_avg()** | Instant vector chứa native histogram | Float samples | Trung bình quan sát = sum / count |
| **histogram_quantile()** | Classic buckets dạng float hoặc native histogram | Float samples | Ước lượng phân vị |
| **histogram_fraction()** | Phân phối histogram phù hợp | Float samples | Ước lượng phần quan sát trong khoảng |
| **sum by (...) (histogram)** | Instant vector histogram tương thích | Histogram samples | Gộp phân phối, khác việc lấy trung bình quan sát |
| **min()**, **max()** | Các float samples | Float samples | Bỏ qua native histogram samples, có thể có annotation |

Các hàm **histogram_count()**, **histogram_sum()**, **histogram_avg()** không dùng trực tiếp cho chuỗi **_bucket** hoặc **_count** của classic histogram: chúng kỳ vọng sample native histogram và sẽ bỏ qua các float samples.

## 6. Những phép toán có thể làm mất sample khi hai kiểu bị trộn

### 6.1. Một series thay đổi kiểu theo thời gian

Khi một hệ thống đang xuất **http_request_duration_seconds** là float rồi được chuyển sang native histogram với **cùng tên metric và cùng labels**, series đó có thể có:

~~~text
12:00:00 : float sample
12:00:15 : float sample
12:00:30 : native histogram sample
12:00:45 : native histogram sample
~~~

Trong một cửa sổ **[5m]** chứa cả float và native histogram samples, **rate()**, **increase()**, **delta()** không tạo kết quả cho phần tử range vector đó; PromQL bỏ phần tử và phát **warn-level annotation**. Cần điều tra query warnings nếu có khoảng trống trong dashboard khi đang chuyển đổi.

Các hàm khác có quy tắc khác nhau. Ví dụ **changes()** có thể đếm một lần chuyển kiểu float ↔ histogram là một thay đổi; **resets()** cũng coi chuyển kiểu như một lần reset. Không giả định mọi hàm tự động chuyển float thành histogram hoặc ngược lại.

### 6.2. Cộng gộp float và histogram trong cùng nhóm

Giả sử biểu thức tạo ra một group **job="api"** chứa một sample float từ instance A và một native histogram sample từ instance B. Lệnh:

~~~promql
sum by (job) (http_request_duration_seconds)
~~~

không thể “cộng một số” trực tiếp với “cả một phân phối” có ý nghĩa tương đương. Prometheus **loại bỏ group kết quả liên quan** và trả về **warn-level annotation**. Tương tự với **avg()** khi nhóm trộn hai kiểu. Các toán tử như **min()**, **max()**, **topk()** được thiết kế cho float nên có thể **bỏ qua histogram samples**, thường kèm annotation mức thông tin.

Ngay cả khi toàn bộ đầu vào là native histograms, **bucket layouts** không phải lúc nào cũng tương thích. Prometheus có thể hòa giải các schema tương thích khi cộng gộp; nếu không thể hòa giải, phần tử kết quả sẽ bị loại và kèm cảnh báo. Vì thế khi chuyển đổi phải xem cả các annotation trả từ PromQL API, không chỉ dựa trên biểu đồ còn số hay không.

### 6.3. Một truy vấn trả cả hai loại sample

Instant vector có thể chứa float samples ở một số series và native histogram samples ở các series khác. Nếu truy vấn trực tiếp qua HTTP API **/api/v1/query**, dữ liệu float dùng trường **value**; native histogram dùng trường **histogram**. Đối với range query, một series có thể có **values** (float), **histograms** (native) hoặc cả hai nếu có giai đoạn chuyển kiểu. Đây là bằng chứng trực tiếp để phân loại sample khi biểu đồ Grafana hoặc UI đang làm trừu tượng hóa giá trị.

Không suy ra kiểu sample chỉ từ cách UI vẽ đồ thị. Một hệ thống hiển thị chỉ số p95 là float sau **histogram_quantile()** dù nguồn dữ liệu đầu vào là native histogram.

## 7. Từ scrape đến TSDB: phân biệt cardinality và kích thước sample

Trong vận hành, Prometheus scrape các endpoints, áp dụng discovery/relabeling, ghi samples vào TSDB và thực thi PromQL. Điểm khác biệt nằm ở lượng chuỗi và dữ liệu trên mỗi sample:

~~~mermaid
flowchart TB
    I["Instrumentation hoặc exporter"] --> S["Scrape / nhận dữ liệu"]
    S --> L["Tạo series theo tên metric + labels"]
    L --> F["Float sample: 1 giá trị"]
    L --> H["Native histogram sample: count + sum + buckets"]
    F --> T["TSDB: chunks, WAL, blocks"]
    H --> T
    T --> P["PromQL / recording rules / alerts"]
    P --> G["Grafana"]
~~~

Giả sử dịch vụ có **50 instance**, mỗi instance chia latency theo **5 route** và **3 status**. Có tối đa **50 × 5 × 3 = 750** tổ hợp label, nếu mọi tổ hợp đều được quan sát.

- **Classic histogram** có 12 bucket (đã tính **+Inf**) và hai chuỗi phụ **_sum**, **_count**: tối đa **750 × 14 = 10.500 time series**.
- **Native histogram** thường có một time series trên tổ hợp: tối đa **750 time series**, nhưng mỗi sample có thể mang nhiều bucket bên trong.

Hai con số trên **chỉ là ví dụ tính toán cardinality**, không đo thực tế và không bảo đảm native histogram luôn rẻ hơn ở mọi workload. Số bucket, độ phân giải, tần suất scrape, mật độ quan sát, lưu lượng remote write và cách lưu trữ vẫn ảnh hưởng RAM/CPU/disk. Native histogram giải quyết việc phải mở một series cho từng bucket, nhưng **không giải quyết label cardinality cao**: nếu đặt **user_id** hoặc **request_id** làm label, cả hai cách đều tạo số series rất lớn.

Prometheus tự xuất các chỉ số như **prometheus_tsdb_head_series** để quan sát lượng series đang trong head của TSDB, và **scrape_duration_seconds** để quan sát thời gian scrape. Cần phân biệt **số series** với **lượng bytes hoặc độ phức tạp của sample**; các phép ước lượng chi phí dựa hoàn toàn trên số series có thể đánh giá thấp native histogram có độ phân giải quá cao.

## 8. Triển khai và chuyển đổi native histogram có kiểm soát

### 8.1. Khả năng xuất và nhận dữ liệu

Để lưu native histogram, cần đồng thời thỏa mãn:

1. **Nguồn metrics** (client library, exporter hoặc thành phần OpenTelemetry) hỗ trợ xuất định dạng chứa native histogram hoặc chuyển đổi dữ liệu histogram sang dạng này.
2. **Prometheus ingestion/scrape** được cấu hình hỗ trợ native histogram tương ứng với phiên bản đang vận hành.
3. **Các thành phần nhận remote write, lưu trữ dài hạn, giao diện và quy tắc truy vấn** sử dụng bộ metric phù hợp với kiểu dữ liệu này.

Chỉ đổi một chữ trong tên metric không tự chuyển các float samples thành histogram samples. Với phiên bản Prometheus **3.8 trở lên**, có tùy chọn cấu hình **scrape_native_histograms**; kể từ **3.9**, feature flag cũ **native-histograms** không còn là cách bật tính năng cần thiết. Ví dụ cấu hình cho một phiên bản hỗ trợ:

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: api
    scrape_native_histograms: true
    static_configs:
      - targets:
          - api-1:8000
          - api-2:8000
~~~

Đây là ví dụ về **ingestion**, không có nghĩa mọi ứng dụng ở cổng 8000 đều tự xuất native histogram. Khi nâng cấp từ 2.x hoặc dùng hệ sinh thái mixed versions, cần đọc đúng tài liệu phiên bản triển khai. Một số client libraries có thể công bố cả classic và native histogram; khi cần thu thập đồng thời, kiểm tra tùy chọn phiên bản hiện tại như **always_scrape_classic_histograms**. Ngoài ra, một số cấu hình có thể chuyển classic histogram thành **native histogram with custom buckets (NHCB)** ở phía ingestion; cách này thuận tiện nhưng độ phân giải và đặc tính bucket khác với native histogram sử dụng lược đồ hàm mũ tiêu chuẩn.

### 8.2. Lộ trình chuyển đổi an toàn

- **Kiểm kê** các dashboard, recording rules và alerting rules đang tham chiếu **_bucket**, **_sum**, **_count**; xác định chúng dùng classic histogram hay metric khác trùng tên.
- **Thử ở môi trường nhỏ** với nguồn và Prometheus hỗ trợ native histogram; kiểm tra target scrape, các nhãn, query API và kết quả PromQL.
- **So sánh cùng cửa sổ thời gian** giữa p95, request rate, mean latency và SLO fraction để nhận biết khác biệt do bucket resolution/interpolation, không kỳ vọng hai kiểu cho kết quả số giống tuyệt đối.
- **Di trú từng nguồn và từng rule**, chú ý group chứa mixed float/native samples và cửa sổ **rate()** cắt ngang thời điểm chuyển kiểu. Có thể dùng tên metric riêng trong giai đoạn chuyển tiếp để tránh tạo series với giá trị đổi kiểu, tùy kiến trúc và cam kết tương thích.
- **Theo dõi tiêu thụ RAM, TSDB, CPU của PromQL và remote write** sau khi mở rộng triển khai; đánh giá cả bytes/sample lẫn số series.
- **Cập nhật dashboard Grafana** theo dữ liệu được PromQL chuyển thành số đo phù hợp (p95, tỷ lệ đạt SLO, trung bình). Không giả định mọi panel/plugin tự vẽ được đối tượng histogram thô.

Các recording rules có thể lưu histogram sau **rate/sum**, hoặc lưu các chỉ số float đã rút ra. Ví dụ:

~~~yaml
groups:
  - name: api_latency
    interval: 30s
    rules:
      - record: job:http_request_duration_seconds:rate5m
        expr: |
          sum by (job) (
            rate(http_request_duration_seconds[5m])
          )
      - record: job:http_request_duration_seconds:p95
        expr: |
          histogram_quantile(
            0.95,
            job:http_request_duration_seconds:rate5m
          )
~~~

Rule thứ nhất trả **native histogram sample** khi đầu vào là native histogram tương thích; rule thứ hai trả **float sample** vì **histogram_quantile()** rút thành một số. Alerting rules có thể dùng chỉ số float của p95, nhưng nên thêm điều kiện lưu lượng tối thiểu để tránh nhiễu khi rất ít request hoặc khi không có mẫu.

## 9. Những lỗi đọc dữ liệu và cách khắc phục

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng chẩn đoán |
|---|---|---|
| Query **..._bucket** không có dữ liệu sau chuyển đổi | Nguồn chỉ còn xuất native histogram | Truy vấn metric gốc và sửa biểu thức **histogram_quantile(rate(...))** |
| **histogram_count(metric)** trả rỗng | **metric** là float hoặc classic histogram | Dùng **..._count** cho classic; xác minh thực sự có native histogram sample |
| P95 mất dữ liệu ở một giai đoạn deploy | Trong cửa sổ rate có cả float và native histogram | Kiểm tra query warnings, cách đặt tên và lịch chuyển kiểu |
| **sum by (job)** bỏ mất group | Một group có cả float và histogram hoặc các layout không hòa giải được | Kiểm tra type từng series, nhãn, phiên bản instrumentation và query annotation |
| **min()**/**topk()** không có histogram trong kết quả | Toán tử được áp dụng cho float samples | Trích số bằng **histogram_count()**, **histogram_avg()** hay **histogram_quantile()** trước |
| Dashboard báo giá trị “không phải số” | Panel nhận histogram thô thay vì một float sau truy vấn | Dùng PromQL rút p95/mean/count hoặc panel có hỗ trợ dữ liệu thích hợp |
| TSDB ít series hơn nhưng CPU tăng | Native histogram dùng nhiều buckets hoặc truy vấn phân phối lớn | Giảm độ phân giải nếu hợp lý, tối ưu rule và theo dõi tài nguyên |
| Counter sau deploy “giảm” | Tiến trình restart, reset hoặc đổi nhãn | Dùng **rate()**, kiểm tra resets và nhãn instance |
| Chỉ số SLO lệch giữa classic và native | Khác bucket boundaries và phương pháp nội suy | So sánh mức phân giải, ngưỡng SLO và cấu hình histogram |

Quy trình chẩn đoán: **xác nhận target tồn tại**, kiểm tra scrape thành công, xác định metric name cùng label set, **kiểm tra sample type**, thử PromQL theo đúng kiểu, đọc warnings/annotations, rồi mới điều chỉnh recording rules hoặc Grafana. Nếu truy vấn native histogram trả về số float, điều đó có thể là kết quả đúng của hàm **histogram_sum()** hay **histogram_quantile()**.

## 10. Bài thực hành tự kiểm tra

**Bối cảnh:** đội vận hành hệ thống API có 2 instance. Ở giai đoạn đầu ứng dụng xuất classic histogram, sau đó bắt đầu thử nghiệm native histogram nhằm giảm lượng series từ hàng chục bucket.

### 10.1. Phân loại dữ liệu

Xét bốn nhóm mẫu mô tả sau:

~~~text
(A) up{job="api",instance="api-1"} 1

(B) http_request_duration_seconds_bucket{job="api",le="0.5"} 700
    http_request_duration_seconds_count{job="api"} 900

(C) http_request_duration_seconds{job="api",instance="api-1"}
    @ 12:00:00 -> native_histogram{count=900, sum=135.0, buckets=...}
    (đây là ký hiệu khái niệm, không phải text exposition thực tế)

(D) histogram_quantile(0.95, rate(http_request_duration_seconds[5m]))
    -> {job="api",instance="api-1"} 0.36
~~~

Trả lời: **(1)** nhóm nào chứa float samples? **(2)** nhóm nào chứa native histogram sample? **(3)** nhóm nào là kết quả đã chuyển histogram thành float? **(4)** có thể dùng **histogram_count()** trực tiếp với nhóm B không?

**Đáp án:** A và các chuỗi trong B là float samples. C là native histogram sample (biểu diễn khái niệm). D là float sample sau phép tính quantile. Không dùng **histogram_count()** cho B; đối với classic, lấy trực tiếp chuỗi **_count** hoặc dùng **rate(_count[5m])** tùy câu hỏi.

### 10.2. Viết truy vấn cho tình huống

1. **Tính p95 toàn bộ API theo classic histogram:** dùng **rate(http_request_duration_seconds_bucket[5m])**, gộp theo **le**, gọi **histogram_quantile(0.95, ...)**.
2. **Tính p95 toàn bộ API theo native histogram:** dùng **sum(rate(http_request_duration_seconds[5m]))** rồi **histogram_quantile(0.95, ...)**.
3. **Tính số request/giây từ native histogram:** dùng **histogram_count(rate(http_request_duration_seconds[5m]))**, sau đó tổng hợp theo job nếu cần.
4. **Tính mean latency toàn bộ API từ native histogram:** gộp histogram theo job sau **rate()**, rồi **histogram_avg()**.
5. **Khi query trả không có dữ liệu trong 5 phút chuyển đổi:** xem sample type và các annotation trước khi quyết định tăng scrape interval hoặc đổi PromQL.

Một đáp án p95 cho toàn bộ API:

~~~promql
# Classic:
histogram_quantile(0.95, sum by (le) (
  rate(http_request_duration_seconds_bucket[5m])
))

# Native:
histogram_quantile(0.95, sum(
  rate(http_request_duration_seconds[5m])
))
~~~

Các câu trên là **hai truy vấn độc lập**; không nên dán cả hai vào một ô PromQL nếu nơi thực thi không hỗ trợ comment hoặc nhiều biểu thức. Để kiểm tra, hãy chạy từng biểu thức, so sánh theo cùng khoảng thời gian và chọn series đang thật sự hiện diện trong hệ thống.

### 10.3. Tiêu chí hoàn thành

Người học hoàn thành bài khi có thể:

- Chỉ ra **timestamp và value type** của một sample và phân biệt nó với định danh series.
- Giải thích vì sao classic histogram gồm **nhiều chuỗi float samples**, còn native histogram chứa phân phối trong **một sample**.
- Viết đúng PromQL cho **count, mean, p95** theo từng định dạng và hiểu vì sao cần **rate() trước sum()**.
- Nhận diện trường hợp **mixed float/native** làm query bỏ kết quả, cùng rủi ro tương thích bucket schema.
- Ước lượng cardinality theo nhãn/bucket và thiết kế kế hoạch chuyển đổi phù hợp với lưu trữ TSDB, rules và dashboard.

## Ghi nhớ nhanh

- **Float sample = timestamp + một giá trị float64.** Counter, Gauge và các chuỗi của classic histogram đều có thể tạo float samples.
- **Native histogram sample = timestamp + một phân phối gồm count, sum, buckets và metadata cần thiết.** Một sample không phải một giá trị scalar đơn lẻ.
- **Classic histogram không phải native histogram:** classic là tập nhiều chuỗi float với hậu tố **_bucket**, **_sum**, **_count**; native là histogram sample gắn với tên metric gốc.
- **Kiểu sample có thể thay đổi theo thời gian trong cùng một series**, gây vấn đề với các phép toán xử lý range vector như **rate()**.
- **histogram_count()**, **histogram_sum()**, **histogram_avg()** rút native histogram thành float; **histogram_quantile()** cũng trả float, nhưng tính trên phân phối có độ chính xác phụ thuộc bucket.
- **Native histogram giúp giảm số chuỗi do buckets classic tạo ra**, song vẫn cần kiểm soát nhãn, độ phân giải, chi phí lưu trữ, quy tắc truy vấn và khả năng tương thích của toàn hệ thống.

## Tài liệu tham khảo

- [Prometheus – Data model](https://prometheus.io/docs/concepts/data_model/): time series, sample value, labels.
- [Prometheus – Metric types](https://prometheus.io/docs/concepts/metric_types/): Counter, Gauge, classic/native histogram.
- [Prometheus – PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): kiểu sample, instant/range vector, mixed samples.
- [Prometheus – PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, histogram_quantile, histogram_avg, histogram_count, histogram_sum.
- [Prometheus – Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): phân phối bucket, hòa giải schema, phép toán và thông báo khi trộn kiểu.
- [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/): cách đo latency và chọn histogram phù hợp.
