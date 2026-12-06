# Chọn loại metric theo câu hỏi cần trả lời

## 1. Bắt đầu từ câu hỏi, không bắt đầu từ tên metric

Trong hệ thống **OBSERVABILITY_METRICS_PROMETHEUS**, ứng dụng và exporter công bố các phép đo để Prometheus scrape, lưu dưới dạng chuỗi thời gian trong TSDB và truy vấn bằng PromQL. Lựa chọn loại metric khi instrumentation quyết định câu hỏi nào có thể trả lời chính xác về sau, cách thiết kế labels, recording/alerting rules, cách trình bày trên Grafana và cả lượng tài nguyên tiêu thụ khi số series tăng.

Một giá trị số đơn lẻ chưa cho biết nên dùng loại nào. Chẳng hạn, “100 request” có thể là:

- **Tổng số request đã xử lý kể từ khi tiến trình khởi động** → **Counter**.
- **Số request đang được xử lý ngay lúc này** → **Gauge**.
- **Số request có thời gian xử lý không quá 100 ms** trong một tập quan sát tích lũy → **Histogram bucket**.
- **Một phân vị thời gian phản hồi** đã được tính tại ứng dụng → có thể là **Summary**.

Prometheus có bốn loại metric nền tảng trong API của các thư viện instrumentation: **Counter, Gauge, Histogram, Summary**. Riêng Histogram gồm **classic histogram** và **native histogram**. Ở phía TSDB, phần lớn dữ liệu cuối cùng là các chuỗi mẫu số thực; native histogram là trường hợp có mẫu dữ liệu histogram cấu trúc riêng. Vì thế phải chọn **đúng ngữ nghĩa**, không dựa vào hình dạng số được hiển thị. Xem [Metric types](https://prometheus.io/docs/concepts/metric_types/).

### Mục tiêu sau bài học

Người học có thể tự trả lời: “Đang cần đếm một quá trình tích lũy, xem trạng thái hiện tại, hay đo phân bố nhiều quan sát?”; sau đó chọn loại metric, nhãn, cách cập nhật và PromQL phù hợp. Đồng thời, người học nhận biết trường hợp cần percentile p95/p99, tổng hợp nhiều replica, đáp ứng SLO, cảnh báo và kiểm soát cardinality.

## 2. Bảng quyết định nhanh theo câu hỏi vận hành

| Câu hỏi cần trả lời | Loại nên chọn | Ví dụ metric | PromQL hoặc cách đọc |
| --- | --- | --- | --- |
| Có bao nhiêu HTTP request đã được phục vụ? | **Counter** | `api_http_requests_total` | `increase(...[5m])` để ước tính số request trong 5 phút |
| API nhận bao nhiêu request mỗi giây? | **Counter** | `api_http_requests_total` | `sum(rate(...[5m]))` |
| Tỷ lệ request trả 5xx là bao nhiêu? | **Counter** cho tổng và lỗi | `api_http_requests_total{code="500"}` | Tốc độ 5xx chia tốc độ tất cả request |
| Có bao nhiêu tác vụ đang chạy? | **Gauge** | `worker_jobs_in_progress` | Giá trị hiện tại hoặc `max_over_time` |
| Hàng đợi hiện đang có bao nhiêu thông điệp? | **Gauge** | `queue_messages_ready` | Giá trị hiện tại hoặc `avg_over_time` |
| Lần chạy thành công cuối là khi nào? | **Gauge** chứa Unix timestamp | `pipeline_last_success_timestamp_seconds` | `time() - ...` để tính số giây kể từ lần thành công |
| 95% request được xử lý nhanh đến mức nào? | **Histogram**, ưu tiên native nếu toàn bộ hệ thống hỗ trợ | `api_request_duration_seconds` | `histogram_quantile(0.95, ...)` |
| Bao nhiêu phần trăm request đáp ứng dưới 300 ms? | **Histogram** với ranh giới bucket phù hợp | `api_request_duration_seconds_bucket{le="0.3"}` | Tốc độ bucket chia tốc độ count |
| Kích thước response phân bố ra sao? | **Histogram** | `api_response_size_bytes` | Bucket, trung bình, phân vị |
| Chỉ cần p95 cục bộ của một instance và biết trước cửa sổ đo? | **Summary**, nếu có lý do rõ ràng | `api_request_duration_seconds{quantile="0.95"}` | Đọc trực tiếp quantile phía client |
| Tổng byte dữ liệu đã truyền kể từ khi chạy? | **Counter** | `network_transmitted_bytes_total` | `rate()` cho byte/giây |
| Dung lượng RAM đang dùng hiện tại? | **Gauge** | `process_resident_memory_bytes` | Giá trị tức thời |

**Lưu ý:** Câu hỏi “bao nhiêu trong 5 phút” thường dẫn đến **Counter + `increase()`**, còn câu hỏi “có bao nhiêu ngay lúc này” dẫn đến **Gauge**. Hai đại lượng có thể đều là số nguyên không âm nhưng khác hoàn toàn về hành vi khi cập nhật và truy vấn.

```mermaid
flowchart TD
    A["Câu hỏi cần trả lời?"] --> B{"Muốn đếm sự kiện<br/>hoặc khối lượng tích lũy?"}
    B -->|Có| C["Counter<br/>rate / increase"]
    B -->|Không| D{"Muốn xem trạng thái<br/>tại một thời điểm?"}
    D -->|Có| E["Gauge<br/>giá trị hiện tại / over_time"]
    D -->|Không| F{"Muốn phân bố, p95/p99<br/>hoặc tỷ lệ đạt ngưỡng?"}
    F -->|Có| G{"Cần gộp nhiều instance<br/>hoặc đổi ngưỡng về sau?"}
    G -->|Có| H["Histogram<br/>ưu tiên native nếu hỗ trợ"]
    G -->|Không| I["Histogram thường vẫn phù hợp;<br/>Summary chỉ khi cần quantile<br/>client-side cố định"]
    F -->|Không| J["Xác định lại đơn vị đo,<br/>điều kiện cập nhật, câu hỏi"]
```

## 3. Counter: “Đã có bao nhiêu sự kiện hoặc đơn vị tích lũy?”

**Counter** biểu diễn lượng tích lũy: tăng khi có một sự kiện hoặc một phần khối lượng mới, và có thể bị **reset** khi tiến trình khởi động lại. Trong một vòng đời tiến trình, counter **không được giảm**. Dùng khi cần trả lời số lần xảy ra sự kiện, tổng số byte đã gửi, số lần retry, số lỗi phát sinh, số job hoàn tất.

Ví dụ ứng dụng xuất:

```text
# TYPE api_http_requests_total counter
api_http_requests_total{method="GET",route="/orders/:id",code="200"} 1120
api_http_requests_total{method="GET",route="/orders/:id",code="500"} 30
```

Mỗi dòng là **một series** được phân biệt theo tập nhãn. Giá trị 1120 và 30 là **tổng kể từ lần reset gần nhất**, không phải request/giây hoặc số request trong một phút.

### Các truy vấn đúng với Counter

```promql
# Request/giây trung bình trong 5 phút, gộp mọi instance
sum(rate(api_http_requests_total{job="api"}[5m]))

# Số request ước tính đã xử lý trong 5 phút
sum(increase(api_http_requests_total{job="api"}[5m]))

# Request/giây theo tuyến và phương thức
sum by (route, method) (
  rate(api_http_requests_total{job="api"}[5m])
)

# Tỷ lệ lỗi HTTP 5xx
sum(rate(api_http_requests_total{job="api",code=~"5.."}[5m]))
/
sum(rate(api_http_requests_total{job="api"}[5m]))
```

`rate()` tính tốc độ trung bình theo **giây**, có tính đến reset và ngoại suy trên cửa sổ quan sát. `increase()` ước tính mức tăng theo cửa sổ, cũng xử lý reset; vì có ngoại suy, nó có thể trả về **số không nguyên** ngay cả khi counter chỉ tăng từng đơn vị. Cần đủ mẫu trong khoảng thời gian; cửa sổ 5 phút thường phù hợp scrape 15–30 giây, nhưng phải điều chỉnh theo cấu hình thực tế.

**Quan trọng: tính `rate()` trước khi `sum()`.** Nếu cộng các counter của nhiều replica trước rồi mới tính tốc độ, việc một replica restart có thể bị che khuất bởi replica còn lại đang tăng, làm phát hiện reset sai:

```promql
# Đúng: xử lý reset của từng series rồi mới gộp
sum by (job) (rate(api_http_requests_total[5m]))

# Tránh: cộng counter tích lũy trước khi xử lý reset
rate((sum by (job) (api_http_requests_total))[5m:])
```

Biểu thức thứ hai minh họa cách dùng subquery để tính rate trên một tổng tích lũy, nhưng **không phải chiến lược đúng** cho counter nhiều instance. Đừng dùng `delta()` để tính mức tăng counter; `delta()` dành cho gauge. Khi cần đọc biến động rất tức thời, `irate()` dùng hai mẫu cuối nhưng dễ dao động; ưu tiên `rate()` cho cảnh báo và xu hướng.

### Khi không dùng Counter

Không dùng Counter cho số request **đang xử lý**, số pod hiện hoạt động, độ dài queue hoặc dung lượng RAM: các giá trị này có thể giảm tự nhiên. Cũng không dùng Counter cho “nhiệt độ cao nhất đang thấy”, “độ trễ của request mới nhất” hoặc phần trăm CPU hiện tại; chúng không phải lượng tích lũy đơn điệu.

## 4. Gauge: “Giá trị đang là bao nhiêu?”

**Gauge** là phép đo tức thời có thể **tăng, giảm hoặc đứng yên**. Dùng cho số tác vụ đang chạy, queue depth, dung lượng bộ nhớ, kết nối hiện mở, dung lượng còn trống, số worker đang online, nhiệt độ và các trạng thái tương tự.

Ví dụ:

```text
# TYPE worker_jobs_in_progress gauge
worker_jobs_in_progress{queue="payments"} 6

# TYPE queue_messages_ready gauge
queue_messages_ready{queue="payments"} 183

# TYPE process_resident_memory_bytes gauge
process_resident_memory_bytes 287014912
```

Các giá trị này có thể giảm khi công việc hoàn tất, thông điệp bị xử lý hoặc bộ nhớ được giải phóng. Với dữ liệu đo được trực tiếp, có thể cập nhật bằng thao tác `set`; với số tác vụ đang chạy, thường cần tăng lúc bắt đầu và giảm **kể cả khi hàm xử lý lỗi**, chẳng hạn trong khối `finally`.

```promql
# Queue hiện đang có bao nhiêu thông điệp?
queue_messages_ready{queue="payments"}

# Queue cao nhất từng thấy trong 30 phút
max_over_time(queue_messages_ready{queue="payments"}[30m])

# Số tác vụ đang chạy trung bình trong 10 phút
avg_over_time(worker_jobs_in_progress[10m])

# Gauge thay đổi bao nhiêu giữa hai đầu cửa sổ 15 phút?
delta(queue_messages_ready[15m])
```

**Gauge không áp dụng `rate()` kiểu counter khi muốn phát hiện reset**. Nếu cần xem tốc độ thay đổi của một gauge, `deriv()` cho xu hướng tuyến tính, còn `delta()` cho hiệu giữa hai đầu cửa sổ (có ngoại suy); phải giải thích kết quả theo ngữ nghĩa đại lượng. Không mặc định mọi gauge đều hợp với những hàm này.

### Timestamp cũng có thể là Gauge

Ứng dụng ghi Unix timestamp (tính theo giây) tại lần xử lý thành công gần nhất:

```text
pipeline_last_success_timestamp_seconds{pipeline="invoice-import"} 1765000000
```

Để biết lần thành công đã cách bao lâu:

```promql
time() - pipeline_last_success_timestamp_seconds{pipeline="invoice-import"}
```

Timestamp gần nhất được lưu như một **Gauge** chứ không phải Counter: giá trị có thể được đặt lại, điều chỉnh hoặc bị thay thế bởi trạng thái mới. Nếu metric biến mất vì target ngừng được scrape, truy vấn không có sample mới, không nên mặc định khoảng thời gian bằng 0. Kết hợp với `up` và các kiểm tra vắng mặt nếu đây là chỉ báo cảnh báo quan trọng.

## 5. Histogram: “Phân bố các lần quan sát như thế nào?”

Nếu câu hỏi liên quan đến **độ trễ, kích thước, khoảng cách, thời gian xử lý, mức phân bố**, hãy nghĩ đến Histogram. Ví dụ p95 request latency, tỷ lệ request hoàn thành trong 300 ms, trung bình thời gian xử lý hoặc tỷ lệ response lớn hơn 1 MiB.

Một histogram ghi **nhiều quan sát** (observations). Thay vì chỉ giữ “thời gian của request cuối cùng”, nó lưu phân bố quan sát và tổng/số lượng để có thể phân tích theo cửa sổ thời gian và gộp qua instance.

### Classic histogram: các chuỗi `_bucket`, `_sum`, `_count`

Classic histogram tách một phép đo thành nhiều series dạng số thực. Với tên cơ sở `api_request_duration_seconds`:

```text
# TYPE api_request_duration_seconds histogram
api_request_duration_seconds_bucket{route="/pay",le="0.1"} 20
api_request_duration_seconds_bucket{route="/pay",le="0.3"} 75
api_request_duration_seconds_bucket{route="/pay",le="0.5"} 90
api_request_duration_seconds_bucket{route="/pay",le="1"} 98
api_request_duration_seconds_bucket{route="/pay",le="+Inf"} 100
api_request_duration_seconds_sum{route="/pay"} 25.5
api_request_duration_seconds_count{route="/pay"} 100
```

Cách đọc:

- `le` là **cận trên bao gồm** của bucket. `le="0.3"` bằng 75 nghĩa là **75 trong tổng 100 request** có độ trễ không quá 0,3 giây tính từ lần reset gần nhất.
- Bucket **cộng dồn**: `le="0.5"` bao gồm các quan sát đã nằm trong bucket `le="0.3"`. Không cộng tất cả bucket để tìm tổng request.
- `le="+Inf"` bao phủ mọi quan sát; giá trị phải nhất quán với `_count`.
- `_sum` là tổng các thời lượng, đơn vị giây. `_count` là số quan sát. Có thể chia 25,5/100 để biết **trung bình tích lũy** 0,255 giây, nhưng để tính trung bình **5 phút gần nhất** phải lấy tốc độ thay đổi của sum/count.

### Đo tỷ lệ đạt SLO

Giả sử SLO: **ít nhất 95% request thành công về mặt hiệu năng trong 300 ms**. Nếu histogram có bucket `le="0.3"`, truy vấn tỷ lệ request đáp ứng ngưỡng ở cấp job:

```promql
sum(rate(api_request_duration_seconds_bucket{job="api",le="0.3"}[5m]))
/
sum(rate(api_request_duration_seconds_count{job="api"}[5m]))
```

Tỷ lệ này đo **phần request có độ trễ không quá ngưỡng**; nó không tự loại bỏ request HTTP 5xx trừ khi instrumented metric có nhãn và query lọc 5xx. Nếu muốn SLO chỉ cho request 2xx/3xx thì phải thiết kế và lọc nhãn trạng thái tương ứng.

Nếu không có bucket đúng `0.3`, không thể suy chính xác số request dưới 300 ms từ các bucket 0.1 và 0.5. Chọn ranh giới bucket theo **ngưỡng SLO quan trọng** ngay khi thiết kế classic histogram.

### Tính latency p95 từ classic histogram

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(api_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

`histogram_quantile()` ước tính giá trị dưới đó có khoảng 95% quan sát. Với classic histogram, cần **giữ `le`** khi gộp các bucket; kết quả là ước lượng dựa vào ranh giới bucket và giả định nội suy, không phải chính xác tuyệt đối. Bucket quá thưa làm p95 kém chính xác, bucket quá dày làm tăng số series và tài nguyên scrape/TSDB.

### Thời gian trung bình 5 phút

```promql
sum(rate(api_request_duration_seconds_sum{job="api"}[5m]))
/
sum(rate(api_request_duration_seconds_count{job="api"}[5m]))
```

Với thời gian xử lý request (luôn không âm), tổng thời lượng và số lần quan sát tăng như counter, nên truy vấn trên hoạt động tốt. Nếu các quan sát có thể **âm**, `_sum` của classic histogram/summary có thể giảm vì giá trị âm và làm phép `rate()` hiểu nhầm reset; cần cân nhắc lại cách instrumentation.

## 6. Native histogram: lựa chọn ưu tiên khi hạ tầng hỗ trợ

**Native histogram** ghi count, sum và cấu trúc bucket trong **mẫu histogram đặc biệt**, thay vì có một series riêng cho mỗi bucket như classic histogram. Nó hỗ trợ độ phân giải bucket cao, thường hiệu quả hơn về lưu trữ/truy vấn trong các bài toán phân bố, và có thể gộp histogram nhiều instance bằng PromQL. Một số native histogram còn được tạo từ classic histogram với ranh giới tùy chỉnh, thường gọi là **NHCB**.

Tài liệu Prometheus hiện khuyến nghị: **ưu tiên native histogram** nếu client library, giao thức scrape, máy chủ và backend truy vấn đã hỗ trợ đầy đủ. Điều này không đồng nghĩa bật tự động ở mọi phiên bản: native histogram ổn định từ **Prometheus 3.8**, nhưng scrape native histogram vẫn cần cấu hình `scrape_native_histograms` rõ ràng ở các bản 3.x liên quan; phiên bản 3.9 không còn dùng feature flag cũ để kích hoạt. Kiểm tra phiên bản triển khai trước khi đổi instrumentation. [Native Histograms specification](https://prometheus.io/docs/specs/native_histograms/).

Với **native histogram thực sự có trong TSDB**, truy vấn p95 qua nhiều instance:

```promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(api_request_duration_seconds{job="api"}[5m])
  )
)
```

Khác classic histogram, **không cần label `le`** trong phần `by` vì các bucket nằm trong mẫu native histogram. Có thể tính trung bình:

```promql
histogram_avg(
  sum by (route) (rate(api_request_duration_seconds{job="api"}[5m]))
)

# Tương đương về ý nghĩa:
histogram_sum(sum by (route) (rate(api_request_duration_seconds{job="api"}[5m])))
/
histogram_count(sum by (route) (rate(api_request_duration_seconds{job="api"}[5m])))
```

Cần tránh dùng biểu thức native histogram cho các metric đang **chỉ xuất classic bucket series**. Kiểm tra dữ liệu thực tế trước, vì cùng tên cơ sở không đảm bảo mẫu là native.

**Điểm đánh đổi:** độ phân giải native histogram cao hơn vẫn tiêu tốn lưu trữ và CPU; hỗ trợ giữa thư viện/collector/backend có thể khác nhau. Classic histogram phù hợp hơn khi hệ thống chưa hỗ trợ native, cần dùng đúng bucket SLO cố định hoặc cần tương thích công cụ hiện tại.

## 7. Summary: “Ứng dụng tính sẵn quantile cho một phạm vi cố định”

**Summary** cũng nhận nhiều quan sát và luôn có các series `_sum`, `_count`. Tùy thư viện, nó còn có thể tính sẵn các **quantile** (chẳng hạn median, p95, p99) ở phía client trên một **cửa sổ thời gian cấu hình từ trước**:

```text
# TYPE api_request_duration_seconds summary
api_request_duration_seconds{instance="api-1:8080",quantile="0.5"} 0.12
api_request_duration_seconds{instance="api-1:8080",quantile="0.95"} 0.42
api_request_duration_seconds{instance="api-1:8080",quantile="0.99"} 0.78
api_request_duration_seconds_sum{instance="api-1:8080"} 311.5
api_request_duration_seconds_count{instance="api-1:8080"} 1800
```

Giá trị `quantile="0.95"` là p95 đã được phía **một instance** tính trên cửa sổ và thuật toán của client. Không dùng `rate()` trên series quantile; giá trị có thể lên xuống tùy phân bố gần đây. Các series `_sum` và `_count` là đại lượng tích lũy, có thể dùng để tính **trung bình** hoặc **throughput** theo cách tương tự classic histogram (với quan sát không âm).

**Hạn chế lớn nhất:** các quantile đã được tính cho từng instance **không thể cộng, trung bình hay lấy p95 của các p95** để thu được p95 toàn dịch vụ.

Ví dụ:

```promql
# Sai ngữ nghĩa: trung bình p95 của các replica không phải p95 toàn hệ thống
avg(api_request_duration_seconds{quantile="0.95",job="api"})

# Có thể tính trung bình trên toàn job từ sum/count của summary
sum(rate(api_request_duration_seconds_sum{job="api"}[5m]))
/
sum(rate(api_request_duration_seconds_count{job="api"}[5m]))
```

Summary có thể hợp lý khi **chỉ quan tâm quantile cục bộ của một tiến trình**, chấp nhận cấu hình cửa sổ và quantile từ trước, và chi phí tính quantile ở client phù hợp. Nhưng nếu muốn thay đổi cửa sổ trong PromQL, tính p95 toàn job/cluster hoặc phân tích SLO theo ngưỡng, **Histogram thường phù hợp hơn**.

Một số thư viện (ví dụ Python client ở những bản thông dụng) xuất **Summary không có các series `quantile`** mà chỉ có `_sum` và `_count`. Đừng giả định chỉ cần khai báo Summary là PromQL đọc được p95: phải kiểm tra exposition thực tế.

## 8. Đối chiếu Histogram và Summary khi cần p95 hoặc SLO

| Tiêu chí | Native histogram | Classic histogram | Summary có quantile |
| --- | --- | --- | --- |
| Quantile tính ở đâu? | PromQL từ mẫu histogram | PromQL từ các bucket series | Client tính sẵn |
| Gộp chính xác dữ liệu nguồn qua instance? | Có thể gộp histogram rồi **ước lượng quantile** | Có thể gộp bucket rồi **ước lượng quantile** | Không thể gộp các quantile đã tính |
| Đổi p90 thành p99 trong PromQL | Có | Có | Không, nếu client chưa cấu hình p99 |
| Đổi cửa sổ 5m thành 30m | Có | Có | Không với quantile đã tính theo cửa sổ cố định phía client |
| Tỷ lệ ≤ ngưỡng SLO | Có thể ước lượng qua phân bố | Chính xác theo bucket tích lũy nếu có đúng ngưỡng | Không suy được từ một vài quantile |
| Chi phí nhiều series bucket | Thường tiết kiệm hơn classic | Tăng theo số bucket × tổ hợp labels | Một số series cho quantile + sum/count |
| Ràng buộc hỗ trợ | Phải xác minh toàn bộ stack | Hỗ trợ rộng | Cách tính quantile phụ thuộc thư viện |

Một lưu ý về chữ **“chính xác”**: gộp histogram giữa các instance là phép cộng **số quan sát/phân bố** có ý nghĩa, nhưng `histogram_quantile()` vẫn có thể phải **nội suy** nên p95 là ước lượng. Với classic histogram, tỷ lệ ≤ đúng ranh giới bucket có thể tính trực tiếp từ bộ đếm bucket; đây là lý do chọn bucket theo SLO.

## 9. Ví dụ instrumentation của một API

Giả sử API đặt hàng cần trả lời đồng thời ba câu hỏi: “Lưu lượng request là bao nhiêu?”, “Đang có bao nhiêu request chạy?” và “p95 độ trễ mỗi route ra sao?”. Đây là trường hợp nên dùng **ba loại phép đo bổ trợ**:

```python
import time
from prometheus_client import Counter, Gauge, Histogram, start_http_server

REQUESTS = Counter(
    "api_http_requests_total",
    "Total completed API requests",
    ["method", "route", "code"],
)

IN_FLIGHT = Gauge(
    "api_http_requests_in_flight",
    "HTTP requests currently in progress",
    ["route"],
)

LATENCY = Histogram(
    "api_request_duration_seconds",
    "Request processing duration in seconds",
    ["method", "route"],
    buckets=(0.1, 0.3, 0.5, 1.0, 2.5),
)

def handle_request(method, route_template, handler):
    # route_template, ví dụ "/orders/:id", không dùng URL thực "/orders/1234".
    begin = time.perf_counter()
    IN_FLIGHT.labels(route=route_template).inc()
    code = "500"

    try:
        response = handler()
        code = str(response.status_code)
        return response
    finally:
        LATENCY.labels(method=method, route=route_template).observe(
            time.perf_counter() - begin
        )
        REQUESTS.labels(method=method, route=route_template, code=code).inc()
        IN_FLIGHT.labels(route=route_template).dec()

# Gọi một lần lúc khởi động để xuất /metrics tại cổng 8000.
start_http_server(8000)
```

Đoạn code minh họa instrumentation cho một tiến trình Python. Trong ứng dụng thật, gọi `handle_request` từ middleware/router tương ứng, truyền `route_template` ổn định và xử lý đúng trạng thái của request, kể cả lỗi phát sinh từ handler. Endpoint của thư viện tại port 8000 là nơi Prometheus scrape; cần cấu hình target và đường truyền phù hợp với môi trường triển khai.

- Mỗi request kết thúc → tăng **Counter** đúng một lần.
- Trong thời gian thực thi handler → **Gauge** tăng khi bắt đầu, giảm trong `finally`.
- Mỗi request kết thúc → gọi `observe(seconds)` vào **Histogram** để cập nhật phân bố.
- Nhãn `code` chỉ gắn cho Counter để phân tích lỗi; nếu cần latency riêng cho 5xx, có thể bổ sung một nhãn status vào Histogram sau khi đánh giá tác động cardinality.

Ví dụ cấu hình scrape tối thiểu:

```yaml
scrape_configs:
  - job_name: orders-api
    scrape_interval: 15s
    static_configs:
      - targets: ["orders-api:8000"]
```

Lưu ý nếu API có nhiều process/worker: việc xuất metrics từ nhiều tiến trình cần cơ chế multiprocess hoặc kiến trúc exporter phù hợp với client library; không mặc nhiên dùng cùng một đoạn khởi tạo `start_http_server()` cho tất cả worker trên một cổng.

## 10. Kết nối lựa chọn metric với PromQL, recording và alerting rules

### Dashboard Grafana cho dịch vụ API

| Panel / mục tiêu | Metric và truy vấn |
| --- | --- |
| Requests/second | `sum(rate(api_http_requests_total{job="orders-api"}[5m]))` |
| Error ratio 5xx | `sum(rate(api_http_requests_total{code=~"5.."}[5m])) / sum(rate(api_http_requests_total[5m]))` |
| Số request đang chạy | `sum(api_http_requests_in_flight{job="orders-api"})` |
| p95 latency theo route | `histogram_quantile(0.95, sum by (le, route) (rate(api_request_duration_seconds_bucket{job="orders-api"}[5m])))` |
| Tỷ lệ đáp ứng ≤ 300 ms | `sum(rate(api_request_duration_seconds_bucket{le="0.3",job="orders-api"}[5m])) / sum(rate(api_request_duration_seconds_count{job="orders-api"}[5m]))` |

Các phép chia tỷ lệ cần để ý **mẫu số bằng 0 hoặc không có sample**; tùy truy vấn, kết quả có thể không hữu hạn hoặc không tồn tại. Dashboard không nên hiển thị “0% lỗi” khi thực tế **không có lưu lượng**. Một hệ thống có ít request sẽ cần cửa sổ lớn hơn hoặc ngưỡng tối thiểu lưu lượng cho alert.

### Recording rules để tái sử dụng kết quả

```yaml
groups:
  - name: orders-api-derived
    interval: 30s
    rules:
      - record: job:api_http_requests:rate5m
        expr: sum by (job) (rate(api_http_requests_total[5m]))

      - record: job_route:api_latency_seconds:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (job, route, le) (
              rate(api_request_duration_seconds_bucket[5m])
            )
          )
```

Recording rule ghi **series mới là kết quả** của PromQL và có thể giúp dashboard giảm chi phí khi cùng truy vấn được tính thường xuyên. Tuy nhiên nó **không làm giảm số series gốc** đang được scrape/lưu trữ; để giảm tải TSDB cần thiết kế labels và histogram bucket ngay từ nguồn.

### Alerting rules theo đúng ý nghĩa phép đo

```yaml
groups:
  - name: orders-api-alerts
    rules:
      - alert: OrdersApiHighErrorRatio
        expr: |
          (
            sum by (job) (rate(api_http_requests_total{code=~"5.."}[5m]))
            /
            sum by (job) (rate(api_http_requests_total[5m]))
          ) > 0.05
          and on (job)
          sum by (job) (rate(api_http_requests_total[5m])) > 1
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Tỷ lệ lỗi 5xx của job {{ $labels.job }} cao"

      - alert: OrdersApiQueueBacklog
        expr: queue_messages_ready{job="orders-api"} > 500
        for: 15m
        labels:
          severity: warning
```

Ở đây cảnh báo lỗi dùng **tốc độ Counter** và yêu cầu lưu lượng tối thiểu, còn cảnh báo backlog dùng **giá trị Gauge** tồn tại liên tục qua `for`. Các rule là ví dụ học tập; phải điều chỉnh threshold theo SLO và tải thực tế, khai báo file qua `rule_files`, và cấu hình Alertmanager nếu cần gửi thông báo.

## 11. Nhãn, cardinality và chi phí của từng lựa chọn

Tất cả loại metric đều dùng **tên metric + bộ nhãn** làm danh tính series. Mỗi giá trị mới của `route`, `method`, `code`, `instance` có thể tạo thêm một series. Histogram classic còn nhân số series theo các bucket.

Ví dụ API có 20 route dạng template, 3 method, 5 lớp mã HTTP và 8 instance:

```text
Counter với cả 4 chiều:
20 routes × 3 methods × 5 status codes × 8 instances = 2.400 series tối đa

Classic Histogram với route, method, instance (không có code),
5 buckets hữu hạn + bucket +Inf + _sum + _count = 8 series cho một tổ hợp:
20 routes × 3 methods × 8 instances × 8 = 3.840 series tối đa
```

Đây là **ước tính theo tích các giá trị có thể xuất hiện**, không phải số đo chắc chắn của hệ thống thực. Nếu histogram có thêm `code`, số series lý thuyết có thể tăng thêm 5 lần. Với native histogram, các bucket không cần một series riêng cho mỗi `le`, nhưng chi phí một mẫu phụ thuộc số lượng bucket và độ phân giải.

**Thiết kế nhãn an toàn:** dùng `route="/orders/:id"` thay vì `route="/orders/1387284"`; dùng `code`/nhóm lỗi và `method` khi thực sự cần truy vấn; tránh `request_id`, `user_id`, `session_id`, `trace_id`, URL đầy đủ có query string hoặc nội dung thông điệp lỗi làm giá trị label. Nên đưa thông tin yêu cầu chi tiết vào **logs/traces**, còn metrics để phân tích tổng hợp.

```promql
# Theo dõi số series đang ở TSDB head của Prometheus
prometheus_tsdb_head_series

# Số sample scrape được từ mỗi target
scrape_samples_scraped

# Số sample sau metric relabeling
scrape_samples_post_metric_relabeling
```

Việc drop metric qua `metric_relabel_configs` có thể giảm số series được lưu, nhưng **không giảm khối lượng dữ liệu mà exporter tạo và Prometheus nhận qua HTTP trong lần scrape đó**. Đừng dùng metric relabeling như phương án mặc định để sửa metric bị cardinality quá cao; thiết kế đúng từ instrumentation hiệu quả hơn.

## 12. Những sai lầm làm kết quả sai dù PromQL chạy thành công

| Sai lầm | Vì sao sai | Cách làm phù hợp |
| --- | --- | --- |
| Dùng Counter cho request đang chạy | Giá trị phải giảm khi request kết thúc | Gauge với `inc/dec` cân bằng |
| Dùng Gauge cho tổng request tích lũy rồi tính `rate()` | Không có ngữ nghĩa counter/reset rõ ràng | Counter, sau đó `rate()`/`increase()` |
| Dùng histogram cho số job đang đợi | Đang cần trạng thái hiện tại, không phải phân bố các quan sát | Gauge cho queue depth |
| Gắn `request_id` vào labels | Mỗi request sinh series mới | Bỏ ID động; dùng logs/traces |
| Tính p95 toàn cluster bằng `avg(summary{quantile="0.95"})` | Phân vị các nhóm không cộng/trung bình được | Histogram, gộp bucket/phân bố rồi tính quantile |
| Dùng `avg(latency)` để đọc p95 | Giá trị trung bình không phải phân vị 95 | `histogram_quantile()` |
| Dùng `sum(counter)` như request/giây | Counter là tổng tích lũy từ lúc reset | `sum(rate(counter[5m]))` |
| Dùng `rate(sum(counter))` | Có thể mất thông tin reset từng instance | `sum(rate(counter[5m]))` |
| Dùng bucket `le="0.5"` để báo SLO ≤ 300 ms | Ngưỡng 0.5 s không đại diện cho 0.3 s | Tạo bucket `le="0.3"` khi instrument |
| Dùng `rate()` trên Summary quantile | Quantile là giá trị đã ước lượng, không phải counter | Đọc trực tiếp hoặc chuyển sang Histogram |
| Xem query rỗng thành giá trị 0 | Series có thể chưa tồn tại hoặc bị stale | Kiểm tra `up`, `absent()`, window, nhãn |
| Truy vấn native histogram trên classic histogram | Dạng dữ liệu khác nhau | Dùng `_bucket` + `le` cho classic; tên cơ sở cho native |

### Phân biệt “không có request”, “không có metric” và “scrape lỗi”

`api_http_requests_total{code="500"}` có thể **chưa xuất hiện** nếu không có request lỗi nào, tùy thư viện/việc khởi tạo label. Khi đó truy vấn có thể trả về **không có series** thay vì giá trị 0. Ngược lại, `up=0` biểu thị Prometheus không scrape được target; điều này không có nghĩa số request của ứng dụng bằng 0.

Muốn xây dashboard và cảnh báo vững, cần chủ động khởi tạo những tổ hợp label hữu hạn ở 0 khi hợp lý, kiểm tra `up` và áp dụng `absent()`/`absent_over_time()` cho trường hợp thiếu metric. Không dùng lệnh “thay mọi null thành 0” một cách máy móc.

## 13. Thực hành tự kiểm tra

**Tình huống A – hệ thống hàng đợi**

Yêu cầu: theo dõi số job hoàn tất mỗi phút, số job đang chờ và p99 thời gian thực thi job. Hãy chọn metric.

**Gợi ý đáp án:** `jobs_completed_total` dùng Counter và truy vấn `increase(jobs_completed_total[1m])` hoặc `rate(...[5m]) * 60`; `queue_jobs_ready` dùng Gauge; `job_duration_seconds` dùng Histogram có phân bố đủ rộng để ước lượng p99. Nếu muốn p99 qua nhiều worker, chọn Histogram thay vì Summary có quantile cục bộ.

**Tình huống B – SLO cho API thanh toán**

Yêu cầu: tỷ lệ request hoàn thành trong 250 ms ít nhất 99%, đánh giá theo 30 phút. Cần quyết định gì trước khi instrument?

**Gợi ý đáp án:** nếu dùng classic Histogram, chọn ranh giới `le="0.25"` (đơn vị giây). Sau đó dùng `sum(rate(duration_bucket{le="0.25"}[30m])) / sum(rate(duration_count[30m]))` với đúng tên metric và tập nhãn lọc. Với native histogram, ước lượng tỷ lệ theo phân bố; độ chính xác phụ thuộc resolution. Không thể suy chính xác tỷ lệ ≤ 250 ms chỉ từ p99 đã tính sẵn của Summary.

**Tình huống C – nhiều replica**

Yêu cầu: mỗi replica có counter lỗi, replica A vừa restart. Truy vấn nào đo tổng lỗi/giây đúng hơn?

```promql
# Phương án 1
sum(rate(api_errors_total[5m]))

# Phương án 2
rate((sum(api_errors_total))[5m:])
```

**Đáp án:** Phương án 1. `rate()` xử lý reset trên từng series trước khi tổng hợp; phương án 2 có thể làm sai lệch tốc độ do tổng counter che khuất reset.

**Tình huống D – có metric và vẫn mất dữ liệu**

Yêu cầu: Gauge queue vẫn bằng 200 nhưng target không được scrape trong 10 phút. Có thể kết luận queue vẫn đang ở mức 200 không?

**Đáp án:** Không. Các mẫu cũ có thể không còn xuất hiện trong instant query do staleness/lookback. Muốn biết tình trạng hệ thống, kiểm tra `up`, `scrape_duration_seconds`, sự hiện diện của metric và các metric nghiệp vụ liên quan; số liệu cũ không chứng minh trạng thái hiện tại.

## 14. Checklist cuối cùng trước khi đưa metric vào production

1. **Đại lượng gì?** Tích lũy, trạng thái hiện tại hay phân bố các quan sát?
2. **Tăng/giảm thế nào?** Counter phải có ngữ nghĩa tăng tích lũy và reset; Gauge có thể giảm.
3. **Cần hỏi gì trong PromQL?** Tốc độ, mức tăng, trung bình, p95, tỷ lệ dưới ngưỡng, hay giá trị hiện tại?
4. **Có cần gộp nhiều instance?** Nếu cần percentile toàn hệ thống, ưu tiên Histogram; không gộp các Summary quantile.
5. **Ngưỡng SLO nào quan trọng?** Classic Histogram phải có bucket ở ngưỡng cần đo; Native Histogram cần resolution phù hợp.
6. **Nhãn có ổn định không?** Ước lượng số tổ hợp label và số series histogram; tránh ID động.
7. **Hạ tầng có hỗ trợ loại đã chọn không?** Kiểm tra phiên bản Prometheus, client library, exporter/collector, remote storage và Grafana, đặc biệt với native histogram.
8. **Đã phân biệt mất dữ liệu với giá trị 0 chưa?** Dashboard và alert cần xét scrape lỗi, sample thiếu và số liệu ít.
9. **Đã kiểm tra bằng dữ liệu thực tế chưa?** Đọc `/metrics`, kiểm tra `up`, chạy PromQL, rà lại recording/alerting rules và quan sát cardinality trong TSDB.

Nếu hai câu hỏi giám sát khác nhau yêu cầu hai ngữ nghĩa khác nhau, **có thể dùng nhiều metric bổ trợ**. Với API, Counter cho throughput/error rate, Gauge cho in-flight requests, Histogram cho latency là tổ hợp thường thấy và có lý do rõ ràng.

### Tài liệu chính thức tham khảo

- [Prometheus – Metric types](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus – Native Histograms specification](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus – PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus – Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
