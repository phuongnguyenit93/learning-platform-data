# Native histogram: phân phối được biểu diễn trong một mẫu có cấu trúc

## Mục tiêu bài học

Trong Prometheus, một metric biểu diễn thời gian phản hồi không chỉ cần trả lời “trung bình bao nhiêu giây?” mà còn cần trả lời “bao nhiêu request chậm hơn 300 ms?”, “p95 của toàn bộ service là bao nhiêu?” và “độ trễ thay đổi ra sao sau khi tăng số replica?”. Những câu hỏi này cần thông tin về **phân phối** của các quan sát.

**Native histogram** là một kiểu giá trị mẫu (sample) của Prometheus: thay vì mỗi sample chỉ chứa một số thực, **một sample có cấu trúc chứa count, sum và thông tin về các bucket của cả phân phối**. Với cùng tổ hợp nhãn, các bucket nằm trong một series native histogram, thay vì bị trải ra thành nhiều series số thực có nhãn `le` như classic histogram.

Sau bài học, bạn có thể:

- Mô tả cấu trúc native histogram, bucket dương/âm, zero bucket, schema và độ phân giải.
- Phân biệt native histogram với classic histogram, summary và native histogram có custom buckets (NHCB).
- Dùng PromQL để tính request rate, average, p95 và tỷ lệ vượt SLO từ native histogram.
- Giải thích tác động của scrape, định dạng truyền dữ liệu, TSDB, recording/alerting rules và Grafana.
- Lập kế hoạch chuyển đổi metric hiện có, kiểm soát cardinality, bucket count và xử lý lỗi tương thích.

## 1. Từ một số thực đến một mẫu chứa cả phân phối

### 1.1. Vì sao một giá trị trung bình chưa đủ?

Giả sử một API có năm thời gian phản hồi (giây):

~~~text
0.08, 0.12, 0.17, 0.40, 0.90
~~~

Tổng bằng **1,67 giây**, trung bình bằng **0,334 giây**. Nhưng con số trung bình không nói rõ có bao nhiêu request đáp ứng mục tiêu 300 ms: ở ví dụ này có **3/5 request (60%)** dưới 300 ms. Hai dịch vụ có cùng trung bình cũng có thể khác rất xa về tail latency.

Có ba cách đo phổ biến:

1. **Gauge hoặc counter đơn lẻ:** lưu một số tổng hợp như “thời gian của request gần nhất”; không giữ phân phối.
2. **Summary:** tính quantile ở phía client; thuận tiện cho số liệu tại một instance nhưng không thể cộng các quantile để lấy p95 của toàn service.
3. **Histogram:** lưu các count theo khoảng giá trị; Prometheus có thể tổng hợp nhiều instance và ước lượng quantile/tỷ lệ đáp ứng SLO ở phía truy vấn.

Native histogram là cách Prometheus biểu diễn histogram như một **sample type hạng nhất**, giúp việc lưu, vận chuyển và truy vấn phân phối nhất quán hơn.

### 1.2. Series, sample và giá trị native histogram

Một time series được nhận diện bằng **tên metric + tập nhãn**. Mỗi lần scrape thành công, Prometheus ghi thêm một sample tại một timestamp.

Với metric:

~~~text
http_request_duration_seconds{service="checkout",route="/pay",method="POST"}
~~~

- **Tên và nhãn** xác định series.
- **Timestamp** xác định thời điểm mẫu được thu thập.
- **Giá trị sample** có thể là float thông thường hoặc một native histogram.
- Nếu là native histogram, sample chứa nhiều trường số và dữ liệu bucket, chứ không chỉ một giá trị float.

Ví dụ mang tính khái niệm của **một sample native histogram** sau năm lần quan sát; đây **không phải cú pháp text exposition hoặc JSON API thực tế**:

~~~yaml
series: 'http_request_duration_seconds{service="checkout",route="/pay",method="POST"}'
timestamp: "2026-12-06T02:00:00Z"
sample_type: native_histogram
value:
  count: 5
  sum: 1.67
  schema: 4
  zero_threshold: 0
  zero_count: 0
  positive_buckets: "<cac bucket duoc danh chi so va so lan quan sat>"
  negative_buckets: "<khong co quan sat am>"
~~~

Các nhãn như `service`, `route`, `method` vẫn là nhãn thông thường. Số bucket là **nội dung bên trong sample**, không trở thành các giá trị nhãn `le` riêng biệt. Phân phối được lưu theo từng thời điểm scrape; Prometheus **không** lưu lại năm bản ghi request gốc.

### 1.3. Sơ đồ luồng dữ liệu

~~~mermaid
flowchart LR
    A["API gọi Observe(duration)"] --> B["Native histogram ở client"]
    B -->|"Exposition tương thích"| C["Prometheus scrape"]
    C --> D["TSDB: một series, nhiều histogram samples"]
    D --> E["rate() / sum()"]
    E --> F["histogram_count / histogram_avg / histogram_quantile / histogram_fraction"]
    F --> G["Grafana / recording rules / alerting rules"]
~~~

Từ ứng dụng tới dashboard, các bucket và count/sum vẫn là một cấu trúc có thể được xử lý bằng PromQL. Các hàm `histogram_*` sẽ biến phân phối thành các giá trị float để hiển thị hoặc cảnh báo khi cần.

## 2. Cấu trúc của một native histogram

Một native histogram điển hình có các thành phần:

| Thành phần | Ý nghĩa | Vai trò |
|---|---|---|
| `count` | Tổng số quan sát | Tính throughput hoặc làm mẫu số của trung bình |
| `sum` | Tổng giá trị các quan sát | Tính average; với thời gian phản hồi có đơn vị giây |
| `schema` | Quy tắc xác định biên bucket | Cho biết độ phân giải và cách hợp nhất bucket |
| `positive buckets` | Số quan sát trong các khoảng dương | Mô tả phân phối giá trị dương |
| `negative buckets` | Số quan sát trong các khoảng âm | Hỗ trợ các phép đo có giá trị âm |
| `zero bucket` và `zero threshold` | Khoảng quanh số 0 và lượng quan sát tương ứng | Tránh tạo nhiều bucket sát 0 và ghi nhận giá trị 0 |
| `counter/gauge flavor` | Các bucket được hiểu như counter tích lũy hay gauge tại thời điểm đo | Quyết định nên áp dụng `rate()` hay `delta()` |

### 2.1. Bucket không cộng dồn

**Classic histogram** có các bucket đếm **cộng dồn**: `le="0.3"` đếm mọi quan sát ≤ 0,3 giây; `le="1"` đếm mọi quan sát ≤ 1 giây.

**Native histogram** lưu số quan sát trong **từng bucket** (bucket populations), không biểu diễn bucket như một tập counter cộng dồn có nhãn `le`. Các bucket rỗng có thể không cần lưu nhờ biểu diễn thưa (*sparse*).

Để dễ hình dung năm giá trị ở phần trước, hãy chia thành các **khoảng minh họa** (các biên dưới đây chỉ để học cách đếm, không phải schema exponential thực tế):

| Khoảng giây | Số quan sát trong khoảng | Tổng cộng đến biên trên |
|---|---:|---:|
| (0; 0,1] | 1 | 1 |
| (0,1; 0,2] | 2 | 3 |
| (0,2; 0,5] | 1 | 4 |
| (0,5; 1,0] | 1 | 5 |

Cột giữa giống ý nghĩa các **population** của native bucket; cột cuối giống số đếm của **classic cumulative bucket**. Một native histogram còn lưu `count=5` và `sum=1.67` trong cùng sample.

### 2.2. Standard exponential schema và độ phân giải

Với **standard exponential buckets**, các biên bucket được sinh theo quy tắc mũ, thay vì chọn thủ công một danh sách biên cố định. Với schema số nguyên `n`, tỉ lệ giữa hai biên dương liên tiếp là:

\[
g = 2^{2^{-n}}
\]

Biên trên của bucket dương có chỉ số `i` là `g^i`; biên dưới là `g^{i-1}`. Các bucket âm được đối xứng về dấu.

Ví dụ:

| Schema | Hệ số tăng giữa hai biên liên tiếp, xấp xỉ | Đặc điểm |
|---|---:|---|
| `0` | 2,000 | Thô, bucket rộng |
| `2` | 1,189 | Độ phân giải vừa |
| `4` | 1,044 | Tinh hơn, phân biệt các giá trị gần nhau tốt hơn |
| `8` | 1,003 | Rất tinh, có thể tốn thêm bucket và tài nguyên |

Các schema exponential hiện được định nghĩa cho dải **-4 đến 8**. Số schema càng lớn, độ phân giải càng cao; đồng thời có thể cần nhiều bucket hơn nếu dữ liệu trải rộng. Khi cần giảm độ phân giải, các bucket lân cận ở schema tinh có thể được **gộp** vào schema thô hơn.

**Không phải native histogram luôn giữ một độ phân giải cố định theo thời gian.** Client hoặc Prometheus có thể giảm độ phân giải để giới hạn số bucket. Việc hợp nhất thường làm mất một phần chi tiết, nhưng vẫn giữ count và sum.

### 2.3. Zero bucket và giá trị âm

Native histogram hỗ trợ một **zero bucket** chứa các quan sát trong khoảng đóng `[-z, +z]`, trong đó `z` là `zero threshold`.

- Nếu `z = 0`, zero bucket đếm đúng các giá trị bằng 0.
- Nếu `z > 0`, các giá trị rất gần 0 có thể được gộp vào cùng bucket để tiết kiệm tài nguyên.
- Phân phối có giá trị âm được theo dõi bằng các bucket âm, không phải bằng cách biến giá trị âm thành 0.

Ví dụ, nếu đo độ lệch đồng hồ hoặc chênh lệch nhiệt độ thì giá trị âm có ý nghĩa. Nếu đo **request duration**, giá trị âm thường là lỗi đo đạc hoặc sai đơn vị và nên được loại bỏ/đánh dấu tại nguồn.

### 2.4. Counter histogram và gauge histogram

Native histogram có thể mang một trong hai ý nghĩa:

- **Counter histogram:** mỗi quan sát mới làm tăng `count` và population của bucket tương ứng; đây là loại thường gặp với request duration, payload size hoặc request bytes. `rate()`, `increase()` phù hợp để tính trên cửa sổ thời gian.
- **Gauge histogram:** sample mô tả phân phối tại một thời điểm; các bucket có thể tăng hoặc giảm theo trạng thái hiện tại. Khi cần mức thay đổi giữa các sample gauge histogram, `delta()` có thể phù hợp. Không mặc định áp dụng `rate()` cho gauge histogram.

Lưu ý: với counter histogram chứa các **quan sát âm**, `sum` có thể giảm ngay cả khi `count` và bucket counts vẫn tăng. Vì vậy, phát hiện reset cần xét **toàn bộ histogram**, không chỉ nhìn sự thay đổi của `sum`.

## 3. So sánh native histogram, classic histogram và summary

| Tiêu chí | Classic histogram | Native histogram | Summary có quantile |
|---|---|---|---|
| Dữ liệu từng sample | Float trên nhiều series `_bucket`, `_sum`, `_count` | Một sample có cấu trúc gồm count, sum và buckets | Các quantile đã tính + count/sum |
| Bucket | Biên do ứng dụng cấu hình, giá trị `le` trên series riêng | Exponential schema hoặc custom buckets | Không có bucket để Prometheus tính quantile lại |
| Lượng series cho mỗi bộ nhãn | Số bucket cộng thêm sum/count | Thường một series native histogram | Một số series cho quantiles và count/sum |
| Tính p95 của nhiều replica | Có, qua tổng bucket cộng dồn | Có, qua tổng các histogram samples | Không thể lấy p95 toàn service bằng cách cộng/average p95 từng replica |
| Đổi percentile/cửa sổ truy vấn | Có, với sai số do bucket | Có, với sai số do bucket/interpolation | Hạn chế bởi quantile và cửa sổ đã tính ở client |
| Độ phân giải | Phụ thuộc biên cố định ban đầu | Có thể chọn và giảm độ phân giải của exponential schema | Phụ thuộc thuật toán phía client |
| Hỗ trợ hệ sinh thái | Phổ biến | Cần kiểm tra client, scrape protocol, backend, Grafana | Phổ biến |

Ví dụ **classic histogram** cần nhiều series float:

~~~text
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{service="checkout",le="0.1"} 1500
http_request_duration_seconds_bucket{service="checkout",le="0.3"} 4300
http_request_duration_seconds_bucket{service="checkout",le="1"} 4900
http_request_duration_seconds_bucket{service="checkout",le="+Inf"} 5000
http_request_duration_seconds_sum{service="checkout"} 862.4
http_request_duration_seconds_count{service="checkout"} 5000
~~~

Còn **native histogram** có thể dùng tên gốc `http_request_duration_seconds` cho series chứa các histogram samples. Vì dữ liệu sample có cấu trúc, **đừng tự tạo ví dụ exposition bằng cách viết YAML/JSON cấu trúc lên `/metrics` text 0.0.4**: client và scrape protocol phải hỗ trợ định dạng native histogram tương ứng.

### 3.1. Native histogram có custom buckets: NHCB

Prometheus còn hỗ trợ **Native Histograms with Custom Bucket boundaries (NHCB)**. Khi chuyển classic histogram có biên cố định sang NHCB:

- Mỗi tổ hợp nhãn được lưu như một native histogram có cấu trúc.
- **Biên bucket cũ vẫn là custom boundaries**; conversion không tự tạo độ phân giải exponential tốt hơn.
- Query từ native histogram dùng cùng kiểu hàm `histogram_count()`, `histogram_quantile()`, `histogram_fraction()` như native exponential histogram.
- Hiệu quả lưu trữ và số series có thể tốt hơn classic, nhưng sai số quantile vẫn chịu ảnh hưởng của **biên classic ban đầu**.

**NHCB là bước chuyển tiếp hữu ích** nếu client chưa xuất được exponential native histogram mà Prometheus đã hỗ trợ chuyển đổi lúc ingest.

## 4. PromQL thực hành với native histogram

Giả sử ứng dụng xuất counter native histogram tên `http_request_duration_seconds` và nhãn `service`, `route`, `method`. Các biểu thức sau giả định đã được Prometheus scrape **như histogram samples**, không phải chỉ những series classic `_bucket`.

### 4.1. Request/giây

~~~promql
histogram_count(
  rate(http_request_duration_seconds[5m])
)
~~~

`rate()` tạo một histogram mô tả **tốc độ gia tăng** các thành phần trong cửa sổ 5 phút. `histogram_count()` lấy ra tốc độ tăng tổng số quan sát, đơn vị request/giây.

Để cộng các instance thành lưu lượng theo service:

~~~promql
sum by (service) (
  histogram_count(rate(http_request_duration_seconds[5m]))
)
~~~

**Thứ tự có ý nghĩa:** tính `rate()` trên từng series trước khi `sum()` để Prometheus phát hiện counter reset theo đúng từng instance. Không cộng counter trước rồi mới tính `rate()`.

### 4.2. Độ trễ trung bình trong 5 phút

~~~promql
histogram_avg(rate(http_request_duration_seconds[5m]))
~~~

Một cách tương đương, theo từng series:

~~~promql
histogram_sum(rate(http_request_duration_seconds[5m]))
/
histogram_count(rate(http_request_duration_seconds[5m]))
~~~

Để tính trung bình **toàn service**, nên cộng histogram trên các instance trước rồi lấy average:

~~~promql
histogram_avg(
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Điểm cần tránh: lấy `avg()` của average latency từng instance sẽ cho kết quả sai nếu các instance phục vụ số request rất khác nhau. Cần trọng số là **số quan sát**, điều mà histogram aggregation giữ được.

### 4.3. p95 toàn service

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Ở đây:

1. `rate()` tính histogram theo cửa sổ thời gian cho từng series.
2. `sum by (service)` gộp phân phối của nhiều replica theo service.
3. `histogram_quantile(0.95, ...)` trả về một giá trị float, **ước lượng** p95 theo bucket.

Với **classic histogram**, truy vấn tương ứng là:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Sự khác biệt dễ thấy là native histogram **không cần nhóm theo `le`**. Đừng dùng biểu thức `_bucket` của classic cho native metric nếu pipeline chỉ ingest native histogram.

### 4.4. Tỷ lệ request đáp ứng SLO

Mục tiêu: thời gian phản hồi ≤ **300 ms** với ít nhất 95% số request.

~~~promql
histogram_fraction(
  -Inf, 0.3,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Hàm `histogram_fraction(lower, upper, histogram)` ước lượng tỷ lệ quan sát nằm trong khoảng. Dùng `-Inf` làm biên dưới giúp bao gồm mọi quan sát có giá trị nhỏ hơn hoặc bằng ngưỡng, dù latency thực tế đáng lẽ không âm.

Tỷ lệ request chậm hơn ngưỡng:

~~~promql
histogram_fraction(
  0.3, +Inf,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Kết quả là số trong khoảng 0–1 trong những trường hợp dữ liệu hợp lệ thông thường. Nếu ngưỡng không trùng chính xác với biên bucket, Prometheus **nội suy** để ước lượng; đây không phải phép đếm chính xác từng request. Với standard exponential buckets, nội suy khác với nội suy tuyến tính của classic/NHCB.

### 4.5. Hiểu sai số quantile và fraction

Native histogram không giữ các quan sát thô. Nếu p95 nằm trong bucket tương ứng khoảng 240–310 ms, hệ thống cần ước lượng một giá trị trong bucket đó.

- **Standard exponential buckets:** thường dùng nội suy theo cấu trúc mũ cho các bucket khác zero bucket.
- **Zero bucket** và **NHCB/custom buckets:** dùng giả định phân bố đều trong khoảng phù hợp.
- **Bucket càng rộng**, mức bất định về giá trị quantile càng lớn.
- **Không có quan sát** trong histogram thường dẫn tới NaN khi tính `histogram_quantile()`.
- Các quan sát `NaN` hoặc cấu trúc bucket bất thường có thể tạo cảnh báo thông tin hoặc kết quả không mong muốn.

Số `0.95` trong `histogram_quantile(0.95, ...)` biểu thị **phân vị 95%**, không phải “95% request thành công” về nghiệp vụ.

### 4.6. Lưu ý về kiểu dữ liệu của hàm và toán tử

| Biểu thức | Kết quả đối với native histogram |
|---|---|
| `rate(native_counter_histogram[5m])` | Histogram thể hiện rate của count, sum và bucket populations |
| `histogram_count(...)` | Float: số quan sát |
| `histogram_sum(...)` | Float: tổng giá trị quan sát |
| `histogram_avg(...)` | Float: trung bình |
| `histogram_quantile(...)` | Float: phân vị ước lượng |
| `histogram_fraction(...)` | Float: tỷ lệ ước lượng |
| `sum by (...) (histogram_vector)` | Histogram hợp nhất theo nhãn |
| `avg by (...) (histogram_vector)` | Histogram trung bình về population; **không** phải độ trễ trung bình của các quan sát |
| `min()`, `max()` trên histogram samples | Không hỗ trợ như float; phần tử histogram có thể bị bỏ qua cùng thông tin chú giải |

PromQL có quy tắc riêng khi trộn float và native histogram. Ví dụ, `rate()` có thể **bỏ series** nếu trong cửa sổ có lẫn float sample và histogram sample, kèm warning annotation. Trường hợp này hay xuất hiện trong quá trình migration khi kiểu sample của cùng series thay đổi.

## 5. Scrape, exposition và TSDB

### 5.1. Luồng scrape cần hỗ trợ native histogram

Prometheus hỗ trợ native histogram ổn định từ **v3.8**. Tuy vậy, trong các bản Prometheus 3.x hiện hành, việc scrape native histogram **cần bật rõ** bằng `scrape_native_histograms: true` trong cấu hình. Từ v3.9, feature flag cũ `--enable-feature=native-histograms` không còn là cách bật ingest; phải dùng cấu hình scrape tương ứng.

Ví dụ cấu hình cho một service nội bộ:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: checkout-api
    metrics_path: /metrics
    scrape_native_histograms: true
    native_histogram_bucket_limit: 160
    static_configs:
      - targets:
          - "checkout-api.internal:9100"
~~~

Đây là cấu hình **minh họa**, cần thay endpoint, giới hạn và thời gian theo môi trường thực. Cổng `9100` chỉ là ví dụ.

Khi bật scrape native histograms, Prometheus có thể ưu tiên giao thức protobuf thích hợp trong quá trình content negotiation. **Client library/exporter phải thực sự hỗ trợ xuất native histogram**; bật một cấu hình trên Prometheus không tự động biến mọi classic histogram của ứng dụng thành exponential native histogram.

Nếu hệ thống thu metrics qua OpenTelemetry, cần xem nguồn đang phát explicit bucket histogram hay exponential histogram và cách collector/backend chuyển đổi. Không suy ra kiểu sample chỉ từ tên metric.

### 5.2. Giới hạn số bucket

`native_histogram_bucket_limit` đặt giới hạn trên số bucket dương/âm của **một native histogram** khi ingest. Với standard exponential schema, nếu vượt giới hạn, Prometheus có thể **giảm độ phân giải** cho đến khi đủ điều kiện.

Điều đó là đánh đổi:

- Ít bucket hơn → chi phí ingest và lưu trữ có thể giảm.
- Bucket rộng hơn → quantile/fraction có thể kém chính xác hơn.
- Nếu không thể đáp ứng giới hạn, scrape có thể **thất bại**; với NHCB vượt giới hạn, không thể downscale như schema exponential chuẩn.

Theo dõi `up` và lỗi scrape sau khi thay đổi cấu hình. Không chọn giới hạn quá thấp chỉ để giảm dung lượng mà chưa xem ảnh hưởng đến ngưỡng SLO quan trọng.

### 5.3. Lưu trữ: số series giảm không có nghĩa sample miễn phí

Với classic histogram có **10 bucket hữu hạn**, thêm bucket `+Inf` và hai series `_sum`, `_count` sẽ có **13 float series** cho mỗi bộ nhãn.

Ví dụ 6 route × 3 service × 2 environment = **36 tổ hợp nhãn**:

- Classic histogram: tối đa **36 × 13 = 468 series** cho bộ bucket này.
- Native histogram: về mặt logic **36 series histogram**, mỗi sample chứa nhiều phần tử bucket.

Native histogram có thể giảm mạnh áp lực **cardinality do nhãn `le`**. Tuy nhiên, kích thước và chi phí xử lý mỗi histogram sample phụ thuộc số bucket thực sự có dữ liệu, schema, tốc độ scrape, compression và cách truy vấn. Nó không bảo đảm mọi cấu hình đều rẻ hơn về CPU, RAM, disk hay remote write.

Dù dùng native histogram, một nhãn `user_id` hoặc `request_id` đổi theo từng request vẫn tạo ra rất nhiều **series khác nhau**. Native histogram không giải quyết được cardinality phát sinh từ thiết kế nhãn kém.

### 5.4. Remote write và hệ thống phía sau

Khi dùng remote write, cả bên gửi và bên nhận cần hỗ trợ native histogram:

~~~yaml
# Chỉ minh họa một phần cấu hình; backend phải hỗ trợ native histograms.
remote_write:
  - url: "https://metrics.example.invalid/api/v1/write"
    send_native_histograms: true
~~~

Với remote write v1, cấu hình `send_native_histograms` điều khiển việc gửi native histogram; với message `io.prometheus.write.v2.Request`, hỗ trợ native histogram là một phần của giao thức và lựa chọn này không có tác dụng tương tự. Cần đọc tài liệu đúng phiên bản của Prometheus và remote backend trước khi triển khai.

Đồng thời kiểm tra các thành phần đọc dữ liệu như long-term storage, federation, Grafana data source và query engine. Việc Prometheus **lưu được** native histogram không tự bảo đảm mọi downstream đều xử lý và hiển thị đúng.

## 6. Recording rules và alerting rules

### 6.1. Lưu histogram đã tổng hợp theo service

Khi nhiều dashboard liên tục truy vấn cùng dữ liệu, có thể tạo recording rule:

~~~yaml
groups:
  - name: checkout-native-histograms
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds:rate5m
        expr: |
          sum by (service) (
            rate(http_request_duration_seconds[5m])
          )
~~~

Rule này tạo **histogram sample** đã tổng hợp theo service. Từ đó, dashboard có thể tính p95 hoặc request rate mà không phải gộp mọi series nguồn mỗi lần:

~~~promql
histogram_quantile(
  0.95,
  service:http_request_duration_seconds:rate5m
)
~~~

~~~promql
histogram_count(service:http_request_duration_seconds:rate5m)
~~~

Recording rule tăng số series được lưu trữ, nên chỉ tạo các phép tổng hợp thực sự được dùng. Bảo đảm tên rule thể hiện rõ đó là **histogram rate** chứ không phải một float latency.

### 6.2. Cảnh báo p95 vượt 300 ms khi có đủ traffic

~~~yaml
groups:
  - name: checkout-latency-alerts
    interval: 30s
    rules:
      - alert: CheckoutLatencyP95High
        expr: |
          (
            histogram_quantile(
              0.95,
              sum by (service) (
                rate(http_request_duration_seconds[5m])
              )
            ) > 0.3
          )
          and on (service)
          (
            sum by (service) (
              histogram_count(rate(http_request_duration_seconds[5m]))
            ) > 1
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "p95 request duration cao"
          description: "p95 > 300 ms và lưu lượng > 1 request/s trong cửa sổ 5 phút."
~~~

Điều kiện lưu lượng tối thiểu giảm báo động nhiễu khi số quan sát quá thấp. Cần hiệu chỉnh ngưỡng theo SLO thực tế; `for: 10m` yêu cầu điều kiện tiếp diễn trước khi cảnh báo chuyển sang trạng thái firing.

Tách thêm cảnh báo scrape failure (`up == 0`), metric biến mất (`absent()` nếu phù hợp) và chất lượng telemetry. **Không có alert latency** khi dữ liệu histogram mất đi **không đồng nghĩa** hệ thống đang đáp ứng SLO.

### 6.3. Cảnh báo tỷ lệ request chậm

Trong một số hệ thống, tỷ lệ request vượt SLO dễ diễn giải hơn p95:

~~~promql
histogram_fraction(
  0.3, +Inf,
  sum by (service) (
    rate(http_request_duration_seconds[10m])
  )
) > 0.05
~~~

Truy vấn này kiểm tra ước lượng tỷ lệ quan sát trên 300 ms có vượt **5%** hay không. Vì native histogram nội suy trong bucket, ngưỡng nằm giữa hai biên có sai số; kiểm tra độ phân giải thực tế và số quan sát trước khi chọn ngưỡng alert.

## 7. Thiết kế metric và nhãn thực tế

### 7.1. Chọn đúng đại lượng quan sát

Native histogram phù hợp với các phân phối có giá trị số:

- Thời gian xử lý HTTP request, RPC, database query (đơn vị **giây**).
- Kích thước payload hoặc response (đơn vị **byte**).
- Thời gian chờ hàng đợi, thời gian hoàn tất một bước xử lý.
- Phân phối độ lệch, sai số hoặc chênh lệch có thể âm khi mô hình đo yêu cầu.

Không dùng histogram để thay thế log sự kiện, tracing hay cơ sở dữ liệu nghiệp vụ. Một sample tổng hợp không cho biết danh tính của request, thứ tự sự kiện hoặc dữ liệu giao dịch gốc.

Pseudocode minh họa cho ứng dụng; **không phải API cụ thể của bất kỳ client library nào**:

~~~text
histogram = create_native_histogram(
    name = "http_request_duration_seconds",
    help = "Time spent handling HTTP requests.",
    labels = ["service", "route", "method"]
)

start = monotonic_clock()
handle_request()
duration_seconds = monotonic_clock() - start

histogram.with_labels(
    service = "checkout",
    route = "/pay",
    method = "POST"
).observe(duration_seconds)
~~~

Dùng đồng hồ **monotonic** để đo duration, tránh ảnh hưởng khi đồng hồ hệ thống thay đổi. Ứng dụng nên chuẩn hóa `route` bằng template như `/orders/{id}` thay vì đưa ID thật vào nhãn. Đo cả request thành công và thất bại nếu SLO định nghĩa trên toàn bộ lưu lượng.

### 7.2. Dự toán cardinality và độ phân giải

Hai ngân sách cần quản lý riêng:

1. **Số series:** tích các giá trị nhãn, số target/replica và số metric. Không đưa `user_id`, `request_id`, email, full URL động, token hoặc message lỗi tùy ý vào label.
2. **Số bucket trên mỗi histogram sample:** chịu ảnh hưởng của khoảng giá trị, schema, zero threshold và những giá trị thực sự đã quan sát.

Nếu tăng độ phân giải nhưng số bucket quan sát cũng tăng mạnh, chi phí scrape/ingest/TSDB/remote write có thể tăng. Nếu hạ độ phân giải quá thấp, p95 và tỷ lệ SLO dễ lệch. Chọn độ phân giải bằng benchmark trên **phân phối đại diện**, không chỉ dựa vào số active series.

### 7.3. Khi native histogram chưa chắc là lựa chọn tốt nhất

- Client/Exporter hoặc remote backend hiện tại chưa hỗ trợ native histogram và việc nâng cấp có rủi ro vận hành đáng kể.
- Ngưỡng SLO phải được đếm theo một **biên chính xác**; classic histogram với bucket `le` đặt đúng ngưỡng có thể trực tiếp tính tỷ lệ ở ranh giới đó, còn standard exponential native histogram có thể cần nội suy.
- Dữ liệu có nhiều mẫu đặc biệt hoặc phân phối trải rộng cực lớn làm số bucket/chi phí cao; cần điều chỉnh schema và giới hạn.
- Có yêu cầu giữ tương thích dài hạn với dashboard và alert cũ đang dùng `_bucket`.

Trong những tình huống này, có thể giữ classic histogram tạm thời hoặc chuyển sang NHCB trước khi đổi toàn bộ pipeline.

## 8. Chuyển đổi classic sang native an toàn

### 8.1. Kiểm tra hỗ trợ theo từng lớp

Trước khi thay đổi:

1. **Instrumented service:** thư viện có hỗ trợ exponential native histogram hoặc xuất cả classic/native không? Phiên bản cụ thể ra sao?
2. **Exposition:** định dạng nào truyền được histogram sample có cấu trúc? Đừng giả định mọi text endpoint hiện có đều đủ.
3. **Prometheus:** phiên bản, `scrape_native_histograms`, giới hạn bucket, giao thức scrape và trạng thái target.
4. **Remote write/storage:** bên nhận và format có hiểu native histogram không?
5. **PromQL/Grafana:** dashboard, rule và backend truy vấn có xử lý các hàm `histogram_*` không?

### 8.2. Trường hợp chỉ có classic: chuyển thành NHCB

Nếu ứng dụng chỉ phát classic histogram, cấu hình ingest thành NHCB có thể như sau:

~~~yaml
scrape_configs:
  - job_name: checkout-legacy
    convert_classic_histograms_to_nhcb: true
    static_configs:
      - targets:
          - "checkout-legacy.internal:9100"
~~~

Các classic bucket được đổi thành NHCB khi scrape; **vẫn giữ các biên custom** đã được ứng dụng định nghĩa. Nếu cần duy trì các series classic `_bucket` song song trong một giai đoạn, kiểm tra thiết lập `always_scrape_classic_histograms` và chi phí/khả năng trùng dữ liệu. Không bật song song mù quáng trong mọi môi trường.

### 8.3. Trình tự chuyển đổi khuyến nghị

1. **Inventory:** liệt kê metric histogram, các dashboard, recording/alerting rules, SLO và nơi remote write dữ liệu.
2. **Thử nghiệm giới hạn:** bật native histogram trên một số target; xác nhận kiểu sample, chu kỳ scrape, `up`, số bucket, kích thước dữ liệu.
3. **Đối chiếu truy vấn:** dùng cùng traffic và cùng cửa sổ để so sánh count, average, p95 và tỷ lệ SLO với classic.
4. **Chuyển PromQL:** thay `rate(metric_bucket[...])` + `by (le, ...)` bằng `rate(metric[...])` + aggregation theo nhãn nghiệp vụ; dùng `histogram_count`, `histogram_sum` khi cần float.
5. **Quan sát tính liên tục:** nếu cùng một series chuyển từ float sang histogram, `rate()` trên cửa sổ hỗn hợp có thể không trả kết quả. Chú ý dashboard và rule trong giai đoạn chuyển tiếp.
6. **Mở rộng dần:** xác minh remote write, Grafana, storage và alerts trước khi bật toàn bộ target.
7. **Loại bỏ cấu hình cũ:** chỉ gỡ các đường classic không còn cần thiết sau khi downstream đã được cập nhật.

Khi thay đổi cấu trúc histogram hoặc schema, đừng coi các percentile giữa hai giai đoạn là các phép đo giống hệt nhau nếu độ phân giải và nội suy đã thay đổi.

## 9. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra/khắc phục |
|---|---|---|
| Truy vấn `metric_bucket` không còn dữ liệu | Chỉ ingest native histogram, không còn classic buckets | Kiểm tra metric base name, thử `histogram_count(rate(metric[5m]))` |
| `histogram_quantile` trả NaN | Chưa có quan sát, metric absent hoặc dữ liệu không phù hợp | Kiểm tra `histogram_count(rate(...))`, `up`, query warning và traffic |
| p95 của service lệch khi cộng replica | Lấy trung bình p95 từng instance | `sum by (service) (rate(histogram[5m]))` trước `histogram_quantile` |
| Query có kết quả rỗng sau migration | Trong cửa sổ có lẫn float/histogram samples | Kiểm tra chú giải warning, thời điểm chuyển đổi; không ép hai kiểu sample vào một phép tính |
| Scrape fail khi bật native | Client/protocol không tương thích, bucket limit quá thấp hoặc exporter lỗi | Kiểm tra target scrape error, content negotiation, `native_histogram_bucket_limit` |
| Lưu trữ tăng dù series ít hơn | Sample histogram nhiều bucket, scrape dày, nhãn nhiều hoặc remote write tốn kém | Giảm nhãn và độ phân giải hợp lý, kiểm tra bucket count và kích thước WAL/TSDB |
| `histogram_fraction` không khớp tuyệt đối với số request chậm | Biên SLO nằm trong bucket và phải nội suy | Kiểm tra schema và bucket gần ngưỡng; xác định sai số chấp nhận được |
| Dashboard không hiển thị histogram | Panel hoặc backend cần float sample, chưa hỗ trợ visualization histogram | Chuyển sang `histogram_count`, `histogram_avg`, `histogram_quantile` hoặc dùng panel hỗ trợ |

Một nguyên tắc điều tra hữu ích là đi từ **endpoint của ứng dụng → trạng thái scrape → kiểu sample trong TSDB → biểu thức PromQL → dữ liệu trả về → Grafana panel**. Với một metric đang mất, không nên bắt đầu bằng cách chỉnh công thức p95 nếu scrape chưa thành công.

## 10. Bài tập tự kiểm tra

**Bài 1 — Vì sao cần gộp phân phối trước khi tính p95?** Hai instance xử lý lần lượt 1.000 và 10 request trong 5 phút. Mỗi instance có một p95 khác nhau. Phép trung bình số học của hai p95 có đại diện cho p95 toàn service không?

*Gợi ý:* Không. Hai instance đóng góp số lượng quan sát rất khác nhau, và quantile không phải phép cộng tuyến tính. Hãy dùng `histogram_quantile(0.95, sum by (service)(rate(http_request_duration_seconds[5m])))`.

**Bài 2 — Phân biệt bucket của classic và native.** Classic có bucket `le="0.3"` bằng 1.500. Native có một bucket riêng chứa 300 quan sát trong một khoảng gần 300 ms. Hai con số có cùng ngữ nghĩa không?

*Gợi ý:* Không. Classic bucket là **cộng dồn đến biên trên**; native bucket population là số quan sát **trong khoảng riêng**.

**Bài 3 — SLO 95% ≤ 300 ms.** Bạn có histogram native với labels `service`, `route`, `instance`. Viết biểu thức ước lượng tỷ lệ request trên 300 ms theo service trong 10 phút.

~~~promql
histogram_fraction(
  0.3, +Inf,
  sum by (service) (
    rate(http_request_duration_seconds[10m])
  )
)
~~~

Giải thích vì sao giá trị chỉ là ước lượng khi ngưỡng không trùng ranh giới bucket.

**Bài 4 — Giới hạn bucket.** Sau khi bật `native_histogram_bucket_limit` thấp, memory giảm nhưng p95 sát ngưỡng SLO thay đổi rõ rệt. Vì sao?

*Gợi ý:* Histogram exponential có thể bị giảm độ phân giải khi ingest; bucket rộng hơn làm độ bất định của nội suy cao hơn. Chọn lại giới hạn dựa trên sai số chấp nhận được và kiểm thử với phân phối thực.

## 11. Checklist triển khai

- [ ] Hiểu khác biệt giữa float sample và native histogram sample có cấu trúc.
- [ ] Metric có đơn vị rõ ràng, nhãn hữu hạn và không chứa ID động.
- [ ] Xác định đây là counter histogram hay gauge histogram; dùng `rate()` hoặc `delta()` phù hợp.
- [ ] Kiểm tra client library, exposition format, Prometheus scrape và remote backend đều hỗ trợ native histogram.
- [ ] Có ngân sách cho số series **và** số bucket/sample.
- [ ] PromQL tính `rate()` trước khi `sum()`; không average các p95 của replica.
- [ ] Dashboard phân biệt count, average, p95, SLO fraction; biết các giá trị quantile/fraction là ước lượng.
- [ ] Có cảnh báo `up`, missing data và lưu lượng tối thiểu để không xem thiếu telemetry là khỏe mạnh.
- [ ] Nếu chuyển classic → NHCB, hiểu custom boundaries không trở thành exponential boundaries.
- [ ] Đã đối chiếu truy vấn và đánh giá gián đoạn do float/histogram mixed samples trong giai đoạn migration.
- [ ] Đã kiểm tra Grafana, recording rules, alerting rules, retention và remote write sau chuyển đổi.

**Điểm cần nhớ:** Native histogram cho phép một sample chứa cả phân phối để Prometheus lưu và tổng hợp hiệu quả hơn theo thời gian và theo nhãn. Nó giúp giảm số series `_bucket` và làm PromQL cho histogram rõ ràng hơn, nhưng **không khôi phục từng quan sát gốc, không loại bỏ cardinality do nhãn, và không bảo đảm quantile chính xác tuyệt đối**.

## Tài liệu tham khảo

- [Prometheus — Native Histograms: Data Model and Specification](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus — Histograms and summaries: classic, native và NHCB](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — PromQL query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Configuration: scrape và remote write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/)
