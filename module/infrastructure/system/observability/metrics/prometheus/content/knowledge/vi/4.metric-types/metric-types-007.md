# Phân biệt ngữ nghĩa counter hoặc gauge với kiểu dữ liệu trong PromQL

## 1. Vì sao phải phân biệt ba lớp khái niệm?

Một lỗi thường gặp khi học Prometheus là cho rằng **Counter** và **Gauge** là hai kiểu dữ liệu của PromQL, giống như số nguyên và chuỗi trong ngôn ngữ lập trình. Thực tế, Counter/Gauge trước hết mô tả **ý nghĩa và quy luật biến đổi của metric**. PromQL có hệ kiểu riêng để biểu diễn **kết quả của biểu thức**; thêm vào đó, sample có thể mang **giá trị float hoặc native histogram**. Ba lớp này có quan hệ nhưng không thay thế cho nhau.

Bài thuộc chương **Loại phép đo** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Việc hiểu ba lớp giúp vận hành hệ thống thu thập metrics dạng chuỗi thời gian: instrument/exporter chính xác, scrape và discovery phù hợp, thiết kế nhãn có cardinality kiểm soát được, viết PromQL đúng, định nghĩa recording/alerting rules có ý nghĩa và tạo dashboard Grafana không dẫn đến kết luận sai. Hiểu kiểu dữ liệu cũng giúp chẩn đoán truy vấn chậm, kết quả rỗng và khác biệt giữa classic và native histogram trong TSDB.

Sau bài, bạn có thể:

- Chỉ ra **Counter/Gauge là ngữ nghĩa của metric**, còn **instant vector/range vector/scalar/string** là các kiểu biểu thức PromQL.
- Phân biệt kiểu biểu thức PromQL với **loại giá trị của sample: float hoặc native histogram**.
- Giải thích vì sao `rate(gauge[5m])` thường *cú pháp hợp lệ nhưng sai về ý nghĩa*.
- Phát hiện lỗi kiểu biểu thức, lỗi phối hợp vector và lỗi sử dụng hàm không phù hợp với ngữ nghĩa metric.
- Chọn đúng hàm PromQL cho Counter, Gauge và histogram; tổ chức truy vấn thành dashboard, recording rule và alerting rule.

## 2. Bản đồ ba lớp kiểu và ngữ nghĩa

| Lớp | Câu hỏi cần trả lời | Các khả năng điển hình | Do đâu quyết định? |
| --- | --- | --- | --- |
| **Ngữ nghĩa metric** | Giá trị đại diện cho điều gì, biến đổi như thế nào? | Counter, Gauge; Histogram/Summary là các họ metric phục vụ phân phối | Cách **instrument** ở ứng dụng/exporter và bản chất đại lượng |
| **Kiểu giá trị sample** | Một quan sát tại một thời điểm chứa dạng dữ liệu nào? | Float sample; native histogram sample | Dữ liệu được ingest/lưu/truy vấn trong Prometheus |
| **Kiểu biểu thức PromQL** | Một biểu thức trả về dạng cấu trúc nào? | Instant vector, range vector, scalar, string | Cú pháp selector, hàm và toán tử PromQL |

Ví dụ cùng một Counter:

~~~text
Metric name: http_requests_total
Labels:      {service="checkout", instance="api-1:8080"}
Semantic:    counter (tích lũy request)
Samples:     (t1, 120.0), (t2, 135.0), (t3, 151.0)  [float samples]

PromQL expression                          Expression type
----------------------------------------------------------------
http_requests_total                        instant vector
http_requests_total[5m]                    range vector
rate(http_requests_total[5m])              instant vector
sum(rate(http_requests_total[5m]))         instant vector
scalar(sum(rate(http_requests_total[5m]))) scalar (nếu chỉ có một phần tử float)
~~~

**Điểm cốt lõi:** việc áp dụng `rate()` không “đổi kiểu metric trong bộ nhớ ứng dụng từ Counter thành Gauge”; nó **tạo kết quả truy vấn** biểu diễn tốc độ (một đại lượng có thể lên/xuống), trong khi metric nguồn vẫn là Counter. Kết quả `rate(...)` trên float Counter là một **instant vector chứa float samples**, không phải một kiểu PromQL tên `gauge`.

~~~mermaid
flowchart TD
    A["Ứng dụng / exporter: Counter, Gauge, Histogram, Summary"] --> B["/metrics và metadata TYPE"]
    B --> C["Prometheus scrape và TSDB: series + samples"]
    C --> D{"Dạng giá trị sample"}
    D --> E["Float sample"]
    D --> F["Native histogram sample"]
    E --> G["PromQL: instant vector / range vector / scalar"]
    F --> G
    G --> H["Recording rules / Grafana / alerting rules"]
    H --> I["Prometheus gửi alert đến Alertmanager"]
~~~

## 3. Counter và Gauge: ngữ nghĩa, không phải kiểu biểu thức

### 3.1. Counter: tăng tích lũy, có thể reset

Counter thường bắt đầu từ 0 và tăng theo sự kiện hoặc lượng không âm. Nó có thể reset khi tiến trình restart hoặc khi nguồn số liệu được khởi tạo lại:

~~~text
# HELP http_requests_total Total HTTP requests.
# TYPE http_requests_total counter
http_requests_total{service="checkout",result="success"} 150
http_requests_total{service="checkout",result="error"} 7
~~~

Một series Counter có thể được scrape thành samples:

| Mốc thời gian | Giá trị | Diễn giải |
| --- | ---: | --- |
| 00:00:00 | 100 | Tổng tích lũy kể từ lần khởi tạo gần nhất |
| 00:00:15 | 110 | Có thêm 10 sự kiện |
| 00:00:30 | 123 | Có thêm 13 sự kiện |
| 00:00:45 | 4 | Có dấu hiệu reset |
| 00:01:00 | 10 | Có thêm 6 sự kiện sau reset |

Không lấy `10 - 100` để tính số sự kiện hoặc tốc độ qua reset. Các hàm `rate()`, `increase()`, `irate()` và `resets()` có xử lý sự sụt giảm quan sát được. Nhưng nếu Counter reset và tăng vượt giá trị trước đó giữa hai lần scrape, hệ thống có thể không phát hiện reset. Vì vậy `increase()` là **ước lượng từ dữ liệu quan sát**, không phải sổ cái chính xác.

### 3.2. Gauge: có thể tăng hoặc giảm tự nhiên

Gauge đo **trạng thái hiện tại** hoặc một đại lượng biến thiên hai chiều: số kết nối mở, bộ nhớ sử dụng, nhiệt độ, độ sâu hàng đợi:

~~~text
# HELP queue_depth Number of jobs currently waiting.
# TYPE queue_depth gauge
queue_depth{service="checkout"} 18
~~~

Samples `18 → 12 → 21 → 5` hoàn toàn bình thường đối với Gauge; sự giảm từ `21` xuống `5` **không phải reset Counter**. Có thể lấy mức hiện tại, min/max/trung bình qua cửa sổ hoặc độ thay đổi và xu hướng.

### 3.3. Vì sao tên và TYPE chưa đủ để “kiểm kiểu”?

Định dạng exposition có thể mang dòng `# TYPE ... counter` hoặc `# TYPE ... gauge` để mô tả metric. Client library cũng giúp thực hiện đúng phép cập nhật, và tên Counter thường có hậu tố `_total`. Tuy nhiên, đối với **float time series thông thường**, PromQL phần lớn **không kiểm tra chặt ngữ nghĩa Counter/Gauge khi chạy biểu thức**. Nó thấy float samples và hình thức cấu trúc của đối số.

Vì thế:

- `rate(queue_depth[5m])` có thể được parser/type checker chấp nhận vì `queue_depth[5m]` là một **range vector**; nhưng xử lý giảm như reset Counter làm kết quả lệch ý nghĩa. Đừng dùng `rate()` trên Gauge float để suy ra tốc độ biến thiên.
- `avg_over_time(http_requests_total[5m])` thường hợp lệ về kiểu và trả kết quả, nhưng “trung bình tổng tích lũy kể từ lúc tiến trình chạy” hiếm khi trả lời câu hỏi vận hành về traffic.
- `delta(http_requests_total[5m])` cũng có thể chạy, nhưng không tính đúng lượng tăng khi Counter reset.
- `rate(http_requests_total)` là **lỗi kiểu biểu thức**: hàm cần range vector, trong khi selector không kèm `[5m]` là instant vector.

Một trường metadata TYPE giúp người viết query và tooling hiểu mục đích; việc kết quả PromQL “chạy được” **không chứng minh** query đúng ngữ nghĩa.

## 4. Kiểu dữ liệu biểu thức của PromQL

PromQL có **bốn kiểu biểu thức**:

| Kiểu | Nội dung | Ví dụ biểu thức | Dùng để làm gì? |
| --- | --- | --- | --- |
| **Instant vector** | Tập series, mỗi series một sample tại thời điểm đánh giá | `up`; `rate(http_requests_total[5m])` | Hiển thị trạng thái/tốc độ tại một thời điểm, input cho nhiều phép toán và alerting |
| **Range vector** | Tập series, mỗi series gồm nhiều samples trong cửa sổ | `http_requests_total[5m]`; `queue_depth[10m]` | Input cho các hàm theo thời gian như `rate()`, `max_over_time()` |
| **Scalar** | Một giá trị float đơn lẻ, không có labels | `42`; `1 + 2`; `scalar(vector(7))` | Ngưỡng, hệ số, một giá trị tổng hợp đặc biệt |
| **String** | Giá trị chuỗi, ít/không dùng trong PromQL thông thường | Literal chuỗi trong các trường hợp được hỗ trợ | Không phải loại metric text dành cho dashboard |

### 4.1. Instant vector và range vector

Ví dụ target đang được Prometheus scrape:

~~~promql
# Instant vector: chọn sample gần thời điểm đánh giá cho mỗi series
up{job="prometheus"}

# Range vector: tất cả samples phù hợp trong cửa sổ 5 phút của mỗi series
up{job="prometheus"}[5m]
~~~

Kiểu được xác định bởi **hình thức selector** (`[...]` tạo range vector) và hàm áp dụng, không do metric nguồn là Counter hay Gauge:

~~~promql
# Cùng là instant vector, nhưng ngữ nghĩa nguồn khác nhau
http_requests_total
queue_depth

# Cùng là range vector, dù source là Counter hoặc Gauge
http_requests_total[5m]
queue_depth[5m]
~~~

Range vector chỉ là **cấu trúc chứa lịch sử các samples**; bản thân nó không phải “Counter”. Một biểu thức `rate(...)` nhận range vector rồi trả **instant vector**, còn `avg_over_time(...)` cũng nhận range vector và trả instant vector.

### 4.2. Scalar không đồng nghĩa với Gauge

~~~promql
# Scalar: một số không labels
0.05

# Instant vector: một series nhân tạo, không có labels
vector(0.05)

# Instant vector: tổng traffic toàn hệ thống tại thời điểm đánh giá
sum(rate(http_requests_total[5m]))
~~~

Điểm dễ nhầm là `sum(...)` **vẫn trả instant vector** ngay cả khi kết quả chỉ có một series. Hàm `scalar(v)` chỉ chuyển một instant vector có **đúng một phần tử float** sang scalar; nếu không thỏa điều kiện sẽ trả `NaN`. Counter/Gauge không quyết định sự khác nhau này.

### 4.3. Hàm PromQL có ràng buộc kiểu cấu trúc

Ví dụ:

~~~promql
# Đúng kiểu đối số: rate cần range vector
rate(http_requests_total[5m])

# Đúng kiểu đối số: sum nhận instant vector
sum(rate(http_requests_total[5m]))

# Đúng kiểu: so sánh instant vector với scalar
queue_depth > 50

# Đúng kiểu: dùng max_over_time với range vector của Gauge
max_over_time(queue_depth[10m])
~~~

Các biểu thức sai về kiểu:

~~~text
rate(http_requests_total)
  -> LỖI KIỂU: rate() cần range vector, nhận instant vector.

sum(http_requests_total[5m])
  -> LỖI KIỂU: sum() cần instant vector, nhận range vector.

rate(5)
  -> LỖI KIỂU: rate() cần range vector, nhận scalar.
~~~

Quy trình kiểm tra query gồm **hai câu hỏi nối tiếp**: (1) Cấu trúc đầu vào có đúng kiểu mà hàm yêu cầu không? (2) Đại lượng được biểu diễn có phù hợp với toán học/ngữ nghĩa của hàm không? Trả lời được câu thứ nhất chưa đủ để bảo đảm câu thứ hai.

### 4.4. Instant query, range query và range vector không phải một khái niệm

**Instant query** đánh giá một biểu thức tại **một thời điểm**. **Range query** đánh giá nhiều lần cùng biểu thức ở nhiều thời điểm (các bước `step`), thường trả dữ liệu cho biểu đồ thời gian. Trong khi đó, **range vector** là **kiểu biểu thức trung gian** truy xuất samples trong một cửa sổ của *một lần đánh giá*.

Ví dụ một request `/api/v1/query_range` chạy:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

Tại **mỗi step**, biểu thức `rate(...)` trả instant vector; HTTP API xếp các kết quả theo thời gian thành dữ liệu dạng **matrix** (`resultType: "matrix"`). Điều đó **không biến** biểu thức `sum(rate(...))` thành kiểu range vector trong ngôn ngữ PromQL.

## 5. Kiểu giá trị sample: float và native histogram

Một time series gồm tên metric, labels và các samples theo thời gian. Ở Prometheus hiện đại, sample có thể chứa:

- **Float sample:** một giá trị số dấu phẩy động; một Counter float và một Gauge float **cùng có dạng lưu giá trị là float**.
- **Native histogram sample:** chứa phân phối thống kê trong một mẫu: bucket populations, count, sum và thông tin schema/layout. Đây **không** phải một số float duy nhất.

Do đó, **kiểu biểu thức instant vector/range vector** có thể chứa float samples hoặc histogram samples; trong một số tình huống, vector hoặc series có thể liên quan đến cả hai dạng. Khả năng thực hiện phép toán phụ thuộc **cả kiểu cấu trúc và dạng sample**.

### 5.1. Classic histogram vẫn dùng các series float

Ví dụ histogram cổ điển của độ trễ HTTP:

~~~text
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{le="0.1",service="checkout"} 200
http_request_duration_seconds_bucket{le="0.5",service="checkout"} 480
http_request_duration_seconds_bucket{le="+Inf",service="checkout"} 500
http_request_duration_seconds_sum{service="checkout"} 83.7
http_request_duration_seconds_count{service="checkout"} 500
~~~

Mỗi series `_bucket` và `_count` là các **float samples** có ngữ nghĩa Counter. `_sum` cũng tăng nếu toàn bộ quan sát không âm (như độ trễ); với quan sát có thể âm, `_sum` không nhất thiết tăng đơn điệu. Bucket `le` là ngưỡng cộng dồn, nên không cộng các buckets như nhóm rời nhau.

Truy vấn p95 theo ngưỡng bucket:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

**Kết quả cuối** là instant vector chứa **float samples** (ước lượng thời lượng p95 theo giây). Metric nguồn có TYPE histogram, nhưng không có một “kiểu biểu thức histogram” riêng trong bốn kiểu PromQL.

### 5.2. Native histogram: sample có thể có “counter/gauge flavor”

Native histogram là một dạng sample riêng. Khác với float sample, histogram sample có thể mang dấu hiệu ngữ nghĩa **counter histogram** hoặc **gauge histogram**. Counter histogram mô tả phân phối tích lũy; gauge histogram có thể mô tả phân phối tại một thời điểm hoặc kết quả phép tính.

Ví dụ `rate()` trên **counter histogram** tạo ra một **gauge histogram** biểu thị tốc độ biến thiên của các thành phần phân phối, nhưng kết quả biểu thức vẫn là **instant vector**:

~~~promql
# Chỉ dùng nếu metric này thực sự xuất native histogram
rate(http_request_duration_seconds[5m])

# Chuyển thành scalar-like float value ở mỗi series: trung bình thời lượng
histogram_avg(rate(http_request_duration_seconds[5m]))

# p95 theo native histogram, có thể tổng hợp theo service
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

**Chú ý:** lời gọi `rate(http_request_duration_seconds[5m])` phía trên dùng **native histogram**, còn classic histogram cần `_bucket` và nhãn `le`. Không áp dụng một cú pháp cho cả hai dạng nếu chưa kiểm tra metric thực tế.

Các hàm/toán tử không hỗ trợ mọi phép phối hợp dạng float–histogram. Chẳng hạn `histogram_avg()` đọc native histogram samples, bỏ qua float samples. Một số phép toán sai dạng sẽ bỏ phần tử khỏi kết quả, đi kèm annotations dạng `info`/`warn`. Cửa sổ chứa **trộn float và native histogram samples** có thể khiến các hàm như `rate()` loại bỏ series đó và cảnh báo. Kết quả thiếu series vì không tương thích kiểu không đồng nghĩa hệ thống không phát metrics.

Khi thao tác với histogram, cần xét **cả hai chiều**:

1. **Kiểu cấu trúc:** hàm cần instant vector hay range vector?
2. **Dạng và flavor của sample:** float hay histogram; Counter hay Gauge trong histogram?

### 5.3. HTTP API phản ánh dạng sample

Với một instant vector chứa **float sample**, JSON API thường có:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"__name__": "up", "job": "prometheus"},
        "value": [1700000000, "1"]
      }
    ]
  }
}
~~~

`value` là mảng `[Unix timestamp theo giây, giá trị float dạng chuỗi]`. Còn native histogram sample có thể được biểu diễn qua trường `histogram` chứa đối tượng phân phối thay cho `value`. Một **range query HTTP** dùng `values` hoặc `histograms` tương ứng; không giả định mọi phần tử trả về đều có trường `value` hoặc có thể ép thành float. Hãy xem tài liệu HTTP API và native histogram theo phiên bản Prometheus đang vận hành.

## 6. Chọn PromQL theo ngữ nghĩa metric

| Nhu cầu | Metric nguồn | Hàm hoặc biểu thức nên bắt đầu | Điều cần tránh |
| --- | --- | --- | --- |
| Request/giây | Counter `http_requests_total` | `rate(http_requests_total[5m])` | `rate()` không có `[5m]`; `delta()` qua reset |
| Tổng request ước tính 10 phút | Counter | `increase(http_requests_total[10m])` | Xem `increase()` là số sự kiện kiểm toán tuyệt đối |
| Phát hiện Counter reset | Counter | `resets(http_requests_total[1h])` | Coi số reset quan sát là số restart chính xác |
| Số tác vụ đang chờ | Gauge `queue_depth` | `queue_depth` | `rate(queue_depth[5m])` |
| Độ sâu queue cao nhất 10 phút | Gauge | `max_over_time(queue_depth[10m])` | `increase(queue_depth[10m])` |
| Giá trị trung bình của Gauge | Gauge | `avg_over_time(queue_depth[10m])` | `avg_over_time()` của Counter để suy ra request/s |
| Thay đổi của nhiệt độ | Gauge `temperature_celsius` | `delta(temperature_celsius[10m])` | Giả định giảm nhiệt độ là reset |
| Xu hướng tuyến tính của Gauge | Gauge float | `deriv(temperature_celsius[10m])` | Dùng `deriv()` trên Counter có reset |
| p95 classic histogram | Counter series `_bucket` | `histogram_quantile(0.95, sum by (le, ...)(rate(..._bucket[5m])))` | Bỏ nhãn `le` |
| p95 native histogram | Counter histogram samples | `histogram_quantile(0.95, sum by (...)(rate(metric[5m])))` | Giả định metric là float classic bucket |

### 6.1. Hai truy vấn cùng hợp lệ nhưng chỉ một truy vấn trả lời đúng câu hỏi

**Mục tiêu:** API checkout xử lý trung bình bao nhiêu request/giây trong 5 phút?

~~~promql
# ĐÚNG: biến Counter thành tốc độ
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)

# SAI Ý NGHĨA cho mục tiêu trên, dù cú pháp hợp lệ:
sum by (service) (
  avg_over_time(http_requests_total{service="checkout"}[5m])
)
~~~

Query thứ hai trả trung bình **giá trị tổng tích lũy** trong cửa sổ, chịu ảnh hưởng thời điểm tiến trình bắt đầu, số instance và lần reset. Nó không có đơn vị request/giây.

**Mục tiêu khác:** hàng đợi trung bình có bao nhiêu tác vụ trong 10 phút?

~~~promql
# ĐÚNG: lấy trung bình Gauge trong cửa sổ
avg_over_time(queue_depth{service="checkout"}[10m])

# SAI Ý NGHĨA: giảm của Gauge không phải Counter reset
rate(queue_depth{service="checkout"}[10m])
~~~

Với float samples, PromQL có thể tính `rate()` cho Gauge mà **không báo lỗi kiểm kiểu**, nhưng kết quả có thể thành số dương giả tạo do cách xử lý bước giảm. Đối với **gauge histogram samples**, việc dùng `rate()` có thể nhận cảnh báo vì flavor không phù hợp. Khả năng phát hiện sai ngữ nghĩa vì vậy khác nhau giữa float và native histogram.

### 6.2. Lọc/ngưỡng vẫn cần hiểu vector matching

~~~promql
# So sánh mỗi series Gauge với một scalar
queue_depth{service="checkout"} > 100

# Tổng request/giây theo service
sum by (service) (rate(http_requests_total[5m]))
~~~

Biểu thức so sánh instant vector với scalar có thể hợp lệ dù metric là Counter hay Gauge. Nhưng khi dùng **hai vectors**, PromQL match phần tử theo labels; không có cặp phù hợp có thể khiến kết quả trống. Nếu dùng `on(...)` hay `ignoring(...)`, cần chọn nhãn nhất quán. Kết quả trống do không match **khác** với “đại lượng bằng 0”.

Ví dụ tỷ lệ lỗi theo service từ hai nhóm Counter:

~~~promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Đây là phép chia **instant vector cho instant vector** đã được nhóm tương thích theo `service`; kết quả là instant vector float phản ánh tỷ lệ lỗi. Nếu mẫu số bằng 0 hoặc không có series, cần quy định rõ cách dashboard/alert xử lý `NaN`/không dữ liệu.

## 7. Từ metric nguồn đến recording và alerting rules

### 7.1. Recording rule tạo metric mới có ý nghĩa khác

Counter gốc có thể tạo ra một recording rule lưu **request/giây**:

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
~~~

Metric `service:http_requests:rate5m` chứa các **float samples thể hiện tốc độ**, có thể tăng hoặc giảm. Nó **không còn là Counter tích lũy** chỉ vì được tính từ Counter, và cũng không phải kiểu biểu thức PromQL mới. Nếu chạy tiếp `rate(service:http_requests:rate5m[5m])` để tìm “request/giây”, bạn đang tính tốc độ biến đổi của một tốc độ; điều đó không trả lời câu hỏi request/giây ban đầu.

Ghi nhớ: **kiểu biểu thức của `sum(rate(...))` là instant vector**, đáp ứng yêu cầu đầu ra của recording rule. Ý nghĩa đơn vị của kết quả là request/giây, phải được ghi rõ trong dashboard/đặt tên recording rule.

### 7.2. Alerting rule dùng một biểu thức instant vector

Giả sử muốn báo động khi có **hơn 20 request lỗi/giây** ổn định trong 10 phút:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorTraffic
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout",code=~"5.."}[5m])
          ) > 20
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Checkout có lưu lượng lỗi HTTP 5xx cao"
          description: "Kiểm tra lỗi ứng dụng, dependency và request rate."
~~~

Prometheus đánh giá biểu thức tại các thời điểm rule evaluation và dùng trạng thái điều kiện qua `for`; kết quả của truy vấn alert là instant vector. Alertmanager sau đó xử lý routing/grouping/notification. Nhãn của kết quả alert cần bảo đảm không làm tăng số alert ngoài dự kiến.

**Phân biệt hai lớp:** `for: 10m` trong alerting rule yêu cầu điều kiện đúng liên tục đủ lâu; `[5m]` trong `rate()` là cửa sổ lịch sử để ước lượng tốc độ tại *mỗi lần đánh giá*. Hai độ dài thời gian này có vai trò khác nhau.

### 7.3. Dashboard Grafana cần biết đơn vị đầu ra

| Panel | Truy vấn | Đơn vị nên đặt |
| --- | --- | --- |
| Requests/s | `sum(rate(http_requests_total[5m]))` | req/s |
| Queue đang chờ | `sum(queue_depth)` | items |
| Queue cao nhất theo instance | `max_over_time(queue_depth[10m])` | items |
| Tỷ lệ lỗi | `sum(rate(http_requests_total{code=~"5.."}[5m])) / sum(rate(http_requests_total[5m]))` | fraction (0–1) hoặc nhân 100 để hiển thị % |
| p95 request latency | Query `histogram_quantile(...)` cho nguồn classic/native phù hợp | seconds hoặc milliseconds sau đổi đơn vị |

Grafana không tự biến metric thành Counter hay Gauge. Panel nhận kết quả PromQL, hiển thị giá trị theo thời gian và đơn vị cấu hình; chọn sai query vẫn có thể tạo biểu đồ đẹp nhưng sai ý nghĩa.

## 8. Thực hành trên Prometheus

### 8.1. Cấu hình lab nguồn dữ liệu

Bạn cần một Prometheus có thể truy cập, đã scrape chính nó (metric `up`), đồng thời scrape một ứng dụng hoặc exporter có Counter `http_requests_total` và Gauge `queue_depth`. Nếu chưa có nguồn này, có thể dựng ứng dụng mô phỏng bằng Python `prometheus_client`:

~~~bash
python -m pip install prometheus-client
~~~

Tạo `metric_semantics_demo.py` trong thư mục thực hành:

~~~python
import time
from prometheus_client import Counter, Gauge, start_http_server

REQUESTS = Counter(
    "demo_http_requests",
    "Number of completed demo requests.",
    ["code"],
)
QUEUE = Gauge(
    "demo_queue_depth",
    "Current items waiting to be processed.",
)

REQUESTS.labels(code="200")
REQUESTS.labels(code="500")

start_http_server(8000)
cycle = 0

while True:
    cycle += 1
    REQUESTS.labels(code="500" if cycle % 10 == 0 else "200").inc()
    QUEUE.set(cycle % 13)  # Giá trị có thể tăng hoặc giảm.
    time.sleep(1)
~~~

Chạy:

~~~bash
python metric_semantics_demo.py
~~~

Kiểm tra `http://localhost:8000/metrics`. Counter có tên `demo_http_requests_total` vì client library Python thêm hậu tố `_total`, trong khi Gauge giữ tên `demo_queue_depth`. Đây là những **metric names**, không phải các kiểu dữ liệu của PromQL.

Nếu Prometheus chạy **trên cùng host**, thêm job vào danh sách `scrape_configs` đang có:

~~~yaml
scrape_configs:
  - job_name: demo-metric-semantics
    scrape_interval: 5s
    static_configs:
      - targets: ["localhost:8000"]
        labels:
          service: demo
~~~

Ví dụ chỉ minh họa **một mục cấu hình**; giữ các jobs khác khi ghép vào cấu hình thực. Khi Prometheus chạy **trong container**, `localhost` chỉ đến container đó; phải thay target bằng địa chỉ host hoặc service trong cùng mạng mà container truy cập được. Nạp lại cấu hình và xem `/targets` để xác nhận job `UP`.

### 8.2. Thử các biểu thức và dự đoán kiểu kết quả

| Thử nghiệm | Query | Kiểu biểu thức | Điều quan sát được |
| --- | --- | --- | --- |
| 1 | `demo_http_requests_total` | Instant vector | Giá trị Counter tích lũy theo từng `code` |
| 2 | `demo_queue_depth` | Instant vector | Giá trị Gauge, lên hoặc xuống |
| 3 | `demo_http_requests_total[1m]` | Range vector | Nhiều float samples của mỗi series trong phút gần nhất |
| 4 | `rate(demo_http_requests_total[1m])` | Instant vector | Tốc độ tăng theo từng `code` |
| 5 | `avg_over_time(demo_queue_depth[1m])` | Instant vector | Giá trị queue trung bình theo samples |
| 6 | `rate(demo_queue_depth[1m])` | Instant vector | **Có thể chạy nhưng không có ý nghĩa Counter** |
| 7 | `rate(demo_http_requests_total)` | Không hợp lệ | Lỗi kiểu: hàm cần range vector |
| 8 | `sum(rate(demo_http_requests_total[1m]))` | Instant vector | Tổng tốc độ request |
| 9 | `3.14` | Scalar | Số đơn lẻ, không phải time series |
| 10 | `vector(3.14)` | Instant vector | Một series float không có nhãn |

Các thử nghiệm giúp tách **vấn đề cấu trúc PromQL** khỏi **vấn đề diễn giải thống kê**. Trong dashboard, không nên thay một query sai ngữ nghĩa bằng cách chỉnh đơn vị hiển thị.

### 8.3. Quan sát Counter reset so với Gauge giảm

1. Ghi lại `demo_http_requests_total` và `demo_queue_depth` khi chương trình đang chạy; chờ đủ samples.
2. Quan sát Gauge `demo_queue_depth` chuyển `12 → 0` theo vòng lặp. Đây **không phải Counter reset**.
3. Chạy `resets(demo_http_requests_total[10m])`; dừng rồi khởi động lại Python để tái khởi tạo Counter; theo dõi sau vài lần scrape.
4. So sánh `rate(demo_http_requests_total[1m])` với `rate(demo_queue_depth[1m])`. Cả hai có thể trả float instant vectors nhưng chỉ biểu thức đầu phù hợp với bản chất metric.
5. Thử `delta(demo_queue_depth[1m])` và `max_over_time(demo_queue_depth[1m])` để quan sát phép toán dành cho Gauge.

**Kỳ vọng:** raw Counter có thể giảm sau restart; các hàm Counter xử lý dấu reset trong samples quan sát được. Gauge giảm không có ý nghĩa reset. Nếu Counter restart giữa hai lần scrape rồi đã tăng cao hơn mốc trước, reset có thể bị bỏ sót. Không đồng nhất `resets()` với số lần restart tuyệt đối.

## 9. Các lỗi và dấu hiệu thường gặp khi triển khai

| Dấu hiệu | Lớp cần kiểm tra | Gợi ý xử lý |
| --- | --- | --- |
| `rate(metric)` báo lỗi tham số | **Kiểu biểu thức** | Đổi sang `rate(metric[5m])` nếu metric có ngữ nghĩa Counter |
| Query chạy nhưng traffic/giây vô lý | **Ngữ nghĩa metric** | Kiểm tra metric là Counter/Gauge, dùng `rate()` đúng đối tượng |
| `sum(metric[5m])` báo lỗi kiểu | **Kiểu biểu thức** | Dùng hàm `*_over_time()` để biến range vector thành instant vector trước |
| Một số series biến mất sau phép toán histogram | **Dạng sample** | Kiểm tra hỗn hợp float/histogram, hàm hỗ trợ và annotations `warn/info` |
| `resets()` không tăng dù app restart | **Đặc tính series/scrape** | Kiểm tra nhãn instance thay đổi, reset giữa các scrapes, lỗi scrape |
| Dashboard hiển thị một điểm nhưng API có nhiều samples | **Instant query vs range query** | Kiểm tra `query`/`query_range`, step và khoảng hiển thị |
| Tỷ lệ lỗi hiển thị số không mong đợi | **Đơn vị/ngữ nghĩa** | Dùng hai tốc độ Counter và định dạng fraction/% phù hợp |
| Biểu thức trả về vector trống | **Nhãn/khớp vector** | Kiểm tra labels, selectors, `on/ignoring`, và tình trạng series |
| Query chậm hoặc chiếm RAM cao | **Cardinality/TSDB** | Giảm labels động, kiểm tra số series và khối lượng samples/query |

### 9.1. Thiết kế labels và cardinality không phụ thuộc vào PromQL “kiểu gì”

Mỗi tổ hợp `metric name + labels` là một series; số series tăng theo số giá trị nhãn. Ví dụ 30 instances × 40 routes × 5 status codes tạo tối đa **6.000 series** cho một tên metric nếu mọi tổ hợp tồn tại. Scrape mỗi 15 giây có thể tạo tới 24.000 float samples/phút cho tập series đó khi tất cả được xuất liên tục, chưa kể metric khác hoặc overhead.

Việc một metric là Counter hay Gauge **không làm giảm** số series do labels động như `request_id`, `user_id`, `session_id` hoặc path chứa ID. Chọn labels có tập giá trị giới hạn; chuẩn hóa route ở instrumentation, dùng service discovery/relabeling để gắn nhãn hạ tầng hữu ích và tránh tạo hàng loạt series vô ích. Recording rules cũng có thể tạo thêm series; kiểm soát nhãn của kết quả tổng hợp.

## 10. Câu hỏi tự kiểm tra

1. `http_requests_total` được instrument là Counter. Kết quả của `http_requests_total` trong PromQL là kiểu gì? Sau `rate(http_requests_total[5m])`, kiểu biểu thức có thay đổi không?
2. Vì sao `rate(queue_depth[5m])` có thể được PromQL chấp nhận trên float Gauge, trong khi kết quả lại sai ý nghĩa?
3. `sum(rate(http_requests_total[5m]))` trả về scalar hay instant vector? Nếu cần một scalar thực sự trong một trường hợp đơn lẻ, hàm nào có thể chuyển?
4. Sự khác nhau giữa **range vector** và **HTTP range query** là gì? Vì sao `/api/v1/query_range` có thể trả `resultType: "matrix"` khi biểu thức bên trong là instant vector?
5. Classic histogram dùng `*_bucket` và `le`; native histogram sample có gì khác? Vì sao cùng một công thức `histogram_quantile()` phải được xây khác nhau?
6. Kết quả `rate(counter_histogram[5m])` có tính chất Counter hay Gauge histogram? Nó thuộc kiểu biểu thức PromQL nào?
7. Khi `rate(http_requests_total[5m])` trả số gần 2, đơn vị là gì? Có nên chạy tiếp `rate()` trên recording rule chứa kết quả 2 này để tìm “requests/s” không?
8. Một query không báo lỗi cú pháp nhưng Grafana hiển thị `No data`. Ngoài metric không tồn tại, cần kiểm tra các yếu tố nào về labels, vector matching và sample flavor?

**Gợi ý đối chiếu:** (1) Cả hai là instant vector; metric nguồn có ngữ nghĩa Counter. (2) Hàm nhận đúng range vector nhưng mặc định xử lý sự giảm như reset Counter. (3) Instant vector; `scalar()` có thể chuyển vector đúng một float sample. (4) Range vector là kiểu bên trong biểu thức; range query lặp lại đánh giá theo step. (5) Classic dùng nhiều float series, native dùng mẫu histogram cấu trúc. (6) Gauge histogram trong instant vector. (7) Request/giây, kết quả đã là tốc độ. (8) Scrape/staleness, bộ nhãn, đối sánh vector, kết hợp float/histogram, annotations và cửa sổ truy vấn.

## 11. Tài liệu tham khảo chính thức

- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/): ngữ nghĩa Counter, Gauge và Histogram.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): bốn kiểu biểu thức PromQL; float/native histogram samples; instant/range selectors.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): hợp đồng đầu vào, kết quả và cảnh báo của `rate()`, `delta()`, `deriv()`, `histogram_avg()`.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): phép toán scalar/vector, histogram, vector matching và các trường hợp phần tử bị loại.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): định dạng và xử lý các histogram samples.

**Kết luận học tập:** Counter/Gauge nói lên **ý nghĩa của phép đo**; float/native histogram nói lên **dạng giá trị của sample**; instant vector/range vector/scalar/string nói lên **kiểu cấu trúc của biểu thức PromQL**. Muốn xây hệ thống Prometheus đáng tin cậy, phải kiểm tra cả ba lớp trước khi chọn hàm, tổng hợp dữ liệu, đặt đơn vị dashboard hoặc phát cảnh báo.
