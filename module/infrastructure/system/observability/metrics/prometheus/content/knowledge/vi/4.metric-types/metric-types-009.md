# Nhận biết dùng sai loại metric khi đo số yêu cầu, hàng đợi hoặc độ trễ

Một hệ thống có thể **scrape thành công, Grafana vẫn vẽ được biểu đồ nhưng kết luận vận hành lại sai**. Nguyên nhân đôi khi nằm ở cách chọn loại metric ngay từ lúc instrument ứng dụng: đếm số yêu cầu bằng Gauge, đo số việc đang chờ bằng Counter hoặc ghi độ trễ bằng một giá trị trung bình duy nhất. Prometheus lưu dữ liệu mà ứng dụng công bố; nó không thể tự phục hồi những thông tin mà kiểu đo đã làm mất.

Bài học thuộc chương **Loại phép đo** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Để vận hành hiệu quả luồng thu thập time series, scrape/discovery/relabeling, PromQL, recording/alerting rules, Grafana và TSDB, cần phân biệt **sự kiện tích lũy**, **trạng thái hiện tại** và **phân phối của các phép đo**. Điều đó cũng quyết định độ chính xác của SLO, cảnh báo, chi phí cardinality và cách khắc phục khi dashboard hiển thị số liệu bất thường.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn đúng **Counter, Gauge, Histogram hoặc Summary** cho số request, request đang xử lý, độ dài hàng đợi, số job hoàn tất và độ trễ.
2. Phát hiện các biểu hiện thường gặp của metric bị chọn sai: Counter giảm khi không reset, Gauge được truy vấn bằng `rate()`, độ trễ trung bình che khuất đuôi dài, p95 bị cộng hoặc lấy trung bình giữa các replica.
3. Đọc đúng các series `_total`, `_bucket`, `_sum`, `_count` và nhãn `le`; tính request rate, backlog, latency p95 và tỷ lệ đáp ứng SLO bằng PromQL.
4. Phân biệt **classic histogram**, **native histogram** và **summary** theo khả năng tổng hợp, chọn cửa sổ thời gian, sai số và số lượng series.
5. Thiết kế ví dụ instrumentation, dashboard và alerting có thể kiểm chứng, đồng thời kiểm soát tác động tới TSDB và cardinality.

## 2. Quy tắc chọn loại metric theo ý nghĩa đại lượng

| Câu hỏi cần trả lời | Loại metric phù hợp | Ví dụ tên metric | Cách đọc đúng |
|---|---|---|---|
| Đã xử lý tổng cộng bao nhiêu request từ khi tiến trình bắt đầu? | **Counter** | `checkout_http_requests_total` | `rate()` để tính request/s, `increase()` để ước lượng số request trong khoảng |
| Có bao nhiêu request **đang xử lý ngay lúc này**? | **Gauge** | `checkout_http_requests_in_flight` | Giá trị hiện tại; `max_over_time()` nếu cần đỉnh trong các mẫu đã scrape |
| Hàng đợi đang chứa bao nhiêu job? | **Gauge** | `checkout_queue_depth` | Giá trị hiện tại theo queue; không dùng `rate()` để suy ra throughput |
| Tổng số job đã nhận/đã xử lý/đã thất bại? | **Các Counter riêng** | `checkout_queue_enqueued_total`, `checkout_queue_processed_total` | `rate()` hoặc `increase()` từng dòng sự kiện |
| Job lâu nhất trong hàng đợi đã chờ bao lâu? | **Gauge** | `checkout_queue_oldest_job_age_seconds` | Số giây tại thời điểm scrape; đo tình trạng backlog |
| Mỗi job phải đợi bao lâu từ enqueue tới khi bắt đầu xử lý? | **Histogram** (ưu tiên khi cần phân phối/tổng hợp) | `checkout_queue_wait_duration_seconds` | Quantile, trung bình, tỷ lệ dưới ngưỡng |
| API latency p95 toàn bộ 10 replica là bao nhiêu? | **Histogram** | `checkout_http_request_duration_seconds` | Tổng hợp phân phối, sau đó tính p95 |
| Cần một quantile tính trực tiếp trong một tiến trình, không cần gộp nhiều instance? | **Summary** có cấu hình quantile | `checkout_batch_duration_seconds` | Đọc quantile tại client, hiểu cửa sổ tính và giới hạn |

**Quy tắc cốt lõi:** đại lượng chỉ **tăng hoặc reset** khi vòng đời Counter bắt đầu lại → Counter; có thể tăng và giảm như một **trạng thái hiện tại** → Gauge; muốn biết **phân phối nhiều lần quan sát** → Histogram (hoặc Summary trong điều kiện phù hợp).

### Metric type và time series không phải cùng một khái niệm

Prometheus lưu time series với tên metric, tập nhãn, timestamp và giá trị. Trong text exposition thường thấy metadata `# TYPE`, ví dụ:

```text
# HELP checkout_http_requests_total Total HTTP requests handled.
# TYPE checkout_http_requests_total counter
checkout_http_requests_total{route="/checkout",status="200"} 18520

# HELP checkout_queue_depth Jobs waiting in queue.
# TYPE checkout_queue_depth gauge
checkout_queue_depth{queue="payments"} 37
```

Đối với **float samples** thông thường, engine PromQL không kiểm tra kiểu Counter/Gauge một cách chặt chẽ trên mọi phép toán. Bạn có thể viết `rate(checkout_queue_depth[5m])` và nhận một con số, nhưng **con số đó không trở thành throughput** chỉ vì truy vấn chạy được. Các **native histogram samples** có thông tin riêng về counter/gauge flavor; các phép toán trên chúng có thể phát hiện một số trường hợp dùng sai. Vì thế cần đọc **ý nghĩa và cách cập nhật metric tại nguồn**, không suy diễn chỉ từ dashboard.

## 3. Đo số yêu cầu: Counter, không phải Gauge đếm đi đếm lại

### 3.1. Số yêu cầu đã xảy ra là sự kiện tích lũy

Mỗi khi nhận một HTTP request cần tính, ứng dụng **tăng Counter lên 1** (hoặc tăng theo số sự kiện thực tế) và không tự giảm sau khi response hoàn tất:

```text
# TYPE checkout_http_requests_total counter
checkout_http_requests_total{route="/checkout",status="200"} 1000
```

Sau 15 giây, giá trị có thể là `1060`. Chênh lệch cho thấy đã có thêm request; không có nghĩa ứng dụng **đang xử lý 1060 request đồng thời**. Khi tiến trình restart, Counter có thể bắt đầu lại từ 0; Prometheus xử lý các trường hợp reset thông thường khi dùng hàm thích hợp.

PromQL cho số request **trên giây trung bình** qua cửa sổ 5 phút:

```promql
sum by (route) (
  rate(checkout_http_requests_total{job="checkout"}[5m])
)
```

Để ước lượng tổng request trong 30 phút:

```promql
sum by (route) (
  increase(checkout_http_requests_total{job="checkout"}[30m])
)
```

`increase()` dựa trên thuật toán ngoại suy giữa các mẫu scrape, nên kết quả **có thể không phải số nguyên**. Nó hữu ích để quan sát xu hướng và SLO, không thay thế ledger/audit không được phép mất sự kiện. Với các khoảng quá ngắn hoặc target hiếm khi có mẫu, truy vấn có thể thiếu dữ liệu hoặc biến động; chọn cửa sổ phù hợp scrape interval và tải thực tế.

### 3.2. Counter reset không giống request giảm

Một chuỗi mẫu minh họa:

| Thời điểm | Giá trị Counter | Diễn giải |
|---|---:|---|
| 10:00:00 | 500 | Tiến trình đã xử lý 500 request |
| 10:00:15 | 545 | Có thêm 45 request |
| 10:00:30 | 12 | Tiến trình vừa restart, Counter bắt đầu lại |
| 10:00:45 | 31 | Có thêm 19 request sau restart |

Lấy `31 - 500` rồi chia thời gian là **sai**. `rate()` và `increase()` có xử lý reset của Counter trong cửa sổ quan sát. Nếu cần xem số lần giảm nghi do reset:

```promql
resets(checkout_http_requests_total{job="checkout"}[1h])
```

`resets()` chỉ đếm số lần giảm phát hiện được giữa các samples trong cửa sổ; với float counter, nó **không phân biệt tự động** reset hợp lệ do restart với bug instrumentation làm giá trị giảm. Hãy đối chiếu uptime và log khi nghi ngờ.

### 3.3. Đặt Gauge cho tổng request gây hại như thế nào?

Một lỗi phổ biến là mỗi lần scrape ứng dụng cập nhật Gauge từ một bộ đếm có thể bị **xóa hoặc thay đổi nghĩa**:

```text
# TYPE checkout_http_requests gauge
checkout_http_requests 120
# Sau lần reset nội bộ không gắn với restart:
checkout_http_requests 0
```

Nếu gọi `rate(checkout_http_requests[5m])`, Prometheus xử lý cú giảm như **reset Counter** dù đây chỉ là Gauge, làm báo cáo throughput sai. Nếu ứng dụng thiết kế một Gauge phản ánh “số request trong phút hiện tại”, kết quả sẽ **nhảy về 0 mỗi phút**; việc tính `increase()` trên Gauge đó càng sai.

**Cách sửa:** instrument Counter `checkout_http_requests_total` chỉ tăng mỗi request; dùng `rate()` hay `increase()` trong PromQL để tính theo cửa sổ thời gian. Nếu cần số request **đang chạy**, tạo một Gauge khác thay vì thay đổi ý nghĩa của Counter.

### 3.4. Request đang xử lý là Gauge

Giả sử một request vào hệ thống, số xử lý đồng thời tăng từ 8 lên 9, khi request kết thúc lại giảm về 8. Metric thích hợp là:

```text
# TYPE checkout_http_requests_in_flight gauge
checkout_http_requests_in_flight{route="/checkout"} 8
```

Một Counter `checkout_http_requests_in_flight_total` chỉ tăng khi request bắt đầu sẽ đo **số lần bắt đầu xử lý**, không phải số đang xử lý. Nếu cố dùng nó để cảnh báo concurrency thì biểu đồ chỉ tăng theo tuổi tiến trình.

Truy vấn snapshot và đỉnh trong các lần quan sát:

```promql
checkout_http_requests_in_flight{job="checkout"}
```

```promql
max_over_time(checkout_http_requests_in_flight{job="checkout"}[10m])
```

`max_over_time()` chỉ xét các samples đã được scrape; nếu một đỉnh concurrency xảy ra rồi biến mất giữa hai lần scrape, đỉnh đó có thể không xuất hiện. Khi cần đỉnh chính xác tuyệt đối theo từng sự kiện, phải instrument phép đo bổ sung phù hợp.

## 4. Đo hàng đợi: cần phân biệt độ dài, lưu lượng và thời gian chờ

Một queue có ba góc nhìn khác nhau:

1. **Độ dài hiện tại (backlog):** số job đang chờ → **Gauge** `checkout_queue_depth`.
2. **Số sự kiện theo thời gian:** job enqueue, xử lý thành công, thất bại, bị hủy → **các Counter**.
3. **Phân phối thời gian chờ/xử lý:** mỗi job chờ hoặc chạy bao lâu → **Histogram** hay Summary khi thật sự phù hợp.

```mermaid
flowchart LR
    P["Producer"] -->|"enqueue event<br/>Counter tăng"| Q["Queue<br/>depth = Gauge"]
    Q -->|"dequeue event"| W["Worker<br/>in-flight = Gauge"]
    W -->|"success/failure<br/>Counter tăng"| F["Kết quả"]
    Q -. "thời gian chờ mỗi job" .-> H["Histogram<br/>queue_wait_seconds"]
    W -. "thời gian xử lý" .-> HP["Histogram<br/>processing_seconds"]
```

### 4.1. Gauge đúng cho queue depth

Một queue có thể tăng hoặc giảm:

| Lúc đo | Job mới vào | Job lấy ra | Queue depth |
|---|---:|---:|---:|
| Bắt đầu | — | — | 20 |
| Phút 1 | 50 | 30 | 40 |
| Phút 2 | 10 | 35 | 15 |
| Phút 3 | 4 | 19 | 0 |

`checkout_queue_depth` cần trả lần lượt **20, 40, 15, 0**. Counter không được phép giảm như vậy, nên dùng Counter để chứa trực tiếp queue depth sẽ phá vỡ ngữ nghĩa loại metric.

Truy vấn độ dài queue tổng hợp **chỉ khi các nguồn không bị đếm lặp**:

```promql
sum by (queue) (checkout_queue_depth{job="queue-worker"})
```

**Chú ý tính sở hữu:** nếu ba worker cùng báo **độ dài của một queue dùng chung** (cả ba đều thấy `depth=40`), phép cộng cho kết quả **120 sai**. Khi đó dùng một exporter có thẩm quyền cho queue, hoặc chọn nguồn đo thống nhất, hoặc dùng phép tổng hợp khác theo kiến trúc. Nếu mỗi worker có **queue riêng**, tổng các queue mới có thể có ý nghĩa.

### 4.2. Counter đúng cho luồng enqueue/dequeue

Những metrics như sau là sự kiện tích lũy:

```text
# TYPE checkout_queue_enqueued_total counter
checkout_queue_enqueued_total{queue="payments"} 350000

# TYPE checkout_queue_dequeued_total counter
checkout_queue_dequeued_total{queue="payments"} 349700

# TYPE checkout_queue_failed_total counter
checkout_queue_failed_total{queue="payments"} 36
```

Tốc độ đến và tốc độ được lấy ra:

```promql
sum by (queue) (rate(checkout_queue_enqueued_total[5m]))
```

```promql
sum by (queue) (rate(checkout_queue_dequeued_total[5m]))
```

Giá trị `rate(enqueued) - rate(dequeued)` mô tả **chênh lệch tốc độ** trong một cửa sổ; nó không phải queue depth và không tự thay thế Gauge. Công thức `enqueued_total - dequeued_total` cũng **không đáng tin nếu Counter reset khác lúc, mất sự kiện, retry/requeue, nhiều producer/consumer hay trạng thái job thay đổi**. Nguồn dữ liệu queue là nơi thích hợp nhất để trả độ sâu hiện tại.

### 4.3. Queue rỗng chưa chắc hệ thống khỏe

Queue depth có thể bằng 0 nhưng worker đang xử lý lượng lớn request chậm. Ngược lại queue depth chỉ tăng nhẹ nhưng **job lâu nhất** đã chờ 20 phút vì một phần queue bị kẹt. Vì vậy nên kết hợp:

| Metric | Kiểu | Thông tin bổ sung |
|---|---|---|
| `checkout_queue_depth` | Gauge | Backlog hiện tại |
| `checkout_queue_oldest_job_age_seconds` | Gauge | Độ tuổi job đang chờ lâu nhất, đo theo đồng hồ của queue |
| `checkout_queue_in_flight` | Gauge | Số job đã dequeue nhưng chưa hoàn tất |
| `checkout_queue_enqueued_total` | Counter | Tốc độ job vào |
| `checkout_queue_processed_total` | Counter | Tốc độ job xử lý xong |
| `checkout_queue_wait_duration_seconds` | Histogram | Phân phối thời gian chờ thực tế của các job đã được lấy ra |
| `checkout_job_processing_duration_seconds` | Histogram | Phân phối thời gian xử lý job |

Nếu cần biết **SLO 95% job bắt đầu xử lý trong 2 giây**, một histogram của **từng lần chờ** phù hợp hơn Gauge ghi “thời gian chờ của job cuối”. Nếu cần cảnh báo “job cũ nhất đang chờ quá lâu” thì Gauge độ tuổi job lâu nhất trả lời trực tiếp hơn histogram chỉ quan sát **các job đã ra khỏi queue**.

## 5. Đo độ trễ: tại sao Gauge trung bình thường đánh lừa?

Latency là **phân phối của nhiều lần quan sát**, không đơn thuần là một con số trạng thái. Ví dụ trong 100 request, có 99 request mất `0,05s` và 1 request mất `5s`. Độ trễ trung bình xấp xỉ:

\[
\overline{x} = \frac{99 \times 0.05 + 5}{100} = 0.0995\ \text{giây}
\]

Giá trị trung bình gần `100ms` nhưng đã có một request mất **5 giây**. Một Gauge cập nhật theo thời gian xử lý của **request cuối cùng** có thể đổi từ `5` về `0,05` ngay trước lúc scrape và khiến lần chậm biến mất. Một Gauge cập nhật thành **trung bình kể từ khi khởi động** có thể che khuất đợt sự cố mới.

### 5.1. Classic Histogram: lưu các bucket tích lũy

Với histogram tên `checkout_http_request_duration_seconds`, ứng dụng quan sát **mỗi lần hoàn tất request** bằng một giá trị thời lượng (đơn vị giây). Một bản xuất exposition minh họa:

```text
# HELP checkout_http_request_duration_seconds Duration of checkout requests.
# TYPE checkout_http_request_duration_seconds histogram
checkout_http_request_duration_seconds_bucket{route="/checkout",le="0.1"} 1
checkout_http_request_duration_seconds_bucket{route="/checkout",le="0.3"} 3
checkout_http_request_duration_seconds_bucket{route="/checkout",le="1"} 4
checkout_http_request_duration_seconds_bucket{route="/checkout",le="+Inf"} 4
checkout_http_request_duration_seconds_sum{route="/checkout"} 1.32
checkout_http_request_duration_seconds_count{route="/checkout"} 4
```

Bốn quan sát có thể là `0.05s`, `0.15s`, `0.22s`, `0.9s` (tổng `1.32s`). Bucket `le="0.3"` chứa **3 trên 4** quan sát không vượt quá 300ms; bucket `le="+Inf"` chứa **tất cả** quan sát và bằng `_count`. Các bucket **tích lũy**, vì vậy không được cộng bốn giá trị bucket với nhau để tính request count.

| Thành phần | Ý nghĩa | Bản chất của series classic |
|---|---|---|
| `_bucket{le="0.3"}` | Tổng số quan sát ≤ 0,3 giây, tăng tích lũy | Counter, có thể reset |
| `_bucket{le="+Inf"}` | Tổng số quan sát mọi thời lượng | Counter, có thể reset |
| `_count` | Tổng số quan sát | Counter, có thể reset |
| `_sum` | Tổng thời lượng các quan sát | Counter-like nếu các quan sát không âm |

Độ trễ request thông thường là số không âm nên `_sum` có thể dùng `rate()`. Với các quan sát có thể **âm**, `_sum` của classic histogram/summary có thể giảm; khi đó `rate()` có thể hiểu nhầm là counter reset. Hãy chọn cách instrument khác cho loại quan sát đó.

### 5.2. Tính thông lượng, trung bình, p95 và tỷ lệ đạt SLO

Các ví dụ sau giả sử **classic histogram** có bucket `0.3`. Mỗi biểu thức PromQL là **một truy vấn độc lập**.

**Số request/giây** có thể lấy trực tiếp từ bộ đếm quan sát:

```promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_count[5m])
)
```

**Thời lượng trung bình theo route**, tính theo trung bình **có trọng số trên request thực tế**:

```promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_sum[5m])
)
/
sum by (route) (
  rate(checkout_http_request_duration_seconds_count[5m])
)
```

**p95 theo route**, tổng hợp các bucket từ nhiều replica trước khi tính quantile:

```promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(checkout_http_request_duration_seconds_bucket[5m])
  )
)
```

**Tỷ lệ request hoàn thành trong 300ms**, tính theo bucket tại chính ngưỡng 0,3 giây:

```promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (route) (
  rate(checkout_http_request_duration_seconds_count[5m])
)
```

Kết quả cuối là **tỷ lệ từ 0 đến 1**, có thể nhân với `100` để hiển thị phần trăm. Nếu không có bucket `le="0.3"`, biểu thức không thể đo chính xác số request dưới 300ms bằng phép chọn bucket; cần chọn bucket thích hợp **khi instrument**. Một bucket quá rộng quanh ngưỡng SLO cũng làm p95 ước tính kém chính xác.

**Hai điều kiện để tính được:** có đủ samples trong cửa sổ (thực tế thường cần nhiều hơn hai) và có request phát sinh trong cửa sổ. Khi denominator = 0, tỷ lệ không có ý nghĩa; Grafana/alert cần xử lý tình huống không có traffic thay vì hiểu thành 0% hoặc 100%.

### 5.3. Native Histogram và Summary khác gì?

| Đặc điểm | Classic Histogram | Native Histogram | Summary có quantile |
|---|---|---|---|
| Dữ liệu quan sát | Các series `_bucket`, `_sum`, `_count` | Một sample histogram tổng hợp chứa buckets/count/sum | Các quantile tính tại client cộng `_sum`/`_count` |
| Tính p95 toàn hệ thống nhiều replica | **Có**, cộng bucket rồi dùng `histogram_quantile()` | **Có**, cộng histogram rồi dùng `histogram_quantile()` | **Không** được lấy trung bình hoặc cộng p95 giữa replica |
| Chọn lại p90/p99 sau khi ingest | Có, nếu buckets đủ độ phân giải | Có, tùy độ phân giải histogram | Không nếu client không cấu hình quantile ấy |
| Đổi khoảng tính từ 5m sang 30m | Có qua `rate(...[30m])` | Có qua `rate(...[30m])` | Quantile window định sẵn tại client; không suy ra tùy ý |
| Độ chính xác | Phụ thuộc ranh giới buckets | Phụ thuộc độ phân giải/schema | Phụ thuộc thuật toán và sai số quantile ở client |
| Chi phí lưu/chuyển | Một series mỗi bucket cộng `_sum`/`_count` | Gọn số series nhưng sample histogram phức tạp | Các series quantile, `_sum` và `_count` |

Native Histogram là lựa chọn nên cân nhắc khi **client library, Prometheus, remote_write và remote backend đều hỗ trợ tương thích**. Trong PromQL:

```promql
# Với native histogram (không có suffix _bucket trong selector):
histogram_quantile(
  0.95,
  sum by (route) (
    rate(checkout_http_request_duration_seconds[5m])
  )
)
```

```promql
# Trung bình request duration từ native histogram:
sum by (route) (
  histogram_sum(rate(checkout_http_request_duration_seconds[5m]))
)
/
sum by (route) (
  histogram_count(rate(checkout_http_request_duration_seconds[5m]))
)
```

Không giả định một dashboard dùng PromQL của native histogram sẽ truy vấn được classic histogram ngay; biểu thức và loại sample khác nhau. Cũng cần xác minh đường truyền và backend có chấp nhận native histogram, nếu không có thể gặp dữ liệu thiếu hoặc chỉ còn bản classic.

**Summary** công bố các quantile được tính tại nguồn:

```text
# TYPE checkout_http_request_duration_seconds summary
checkout_http_request_duration_seconds{route="/checkout",quantile="0.5"} 0.09
checkout_http_request_duration_seconds{route="/checkout",quantile="0.95"} 0.72
checkout_http_request_duration_seconds_sum{route="/checkout"} 198
checkout_http_request_duration_seconds_count{route="/checkout"} 1000
```

Đây là **ví dụ thay thế**, không cấu hình đồng thời metric Histogram và Summary có **cùng tên** trong một endpoint. Summary đo quantile theo cửa sổ và thuật toán đã cấu hình ở client; tổng số quan sát và tổng giá trị vẫn xuất qua `_count`/`_sum`. Một số client hỗ trợ Summary nhưng **không xuất quantile**, chỉ có sum/count, vì vậy cần kiểm tra khả năng thực của thư viện.

Sai lầm hay gặp là tính p95 toàn dịch vụ như sau:

```promql
# SAI: trung bình của p95 trên các instance không phải p95 toàn bộ request.
avg by (route) (
  checkout_http_request_duration_seconds{quantile="0.95"}
)
```

Hai replica có số request khác nhau và phân phối khác nhau; p95 đã bị tính cục bộ nên không thể gộp lại chính xác bằng trung bình hay tổng. Nếu cần p95 của nhiều instance, nên dùng Histogram và tổng hợp **phân phối trước khi tính quantile**.

## 6. Sáu kiểu sai loại metric và dấu hiệu chẩn đoán

| Lỗi instrumentation / truy vấn | Dấu hiệu quan sát | Vì sao sai | Hướng sửa |
|---|---|---|---|
| Dùng **Gauge** cho tổng request nhưng reset về 0 theo phút | `rate()` báo spike kỳ lạ, dễ sai khi reset | Gauge không có quy ước Counter tích lũy | Dùng Counter chỉ tăng mỗi request; tính cửa sổ trong PromQL |
| Dùng **Counter** cho queue depth hoặc in-flight | Hàng đợi rỗng mà giá trị vẫn tăng | Số job đang chờ/còn xử lý cần có thể giảm | Dùng Gauge lấy từ trạng thái nguồn, hoặc inc/dec đúng vòng đời |
| Dùng `rate(queue_depth[5m])` để gọi là jobs/s | Có giá trị âm khi queue rút bớt | Đạo hàm của backlog không phải throughput | Đo enqueue/dequeue bằng Counter độc lập |
| Chỉ xuất **Gauge của request cuối** làm latency | Biểu đồ đẹp dù thỉnh thoảng timeout | Scrape có thể bỏ lỡ sự kiện chậm, không có phân phối | Observe từng request bằng Histogram |
| Dùng **Summary quantile**, rồi `avg(p95)` giữa replicas | p95 “toàn hệ thống” vô lý | Quantile không cộng/gộp bằng trung bình | Histogram rồi aggregate bucket/sample, sau đó tính p95 |
| Cấu hình Histogram có buckets không đúng SLO | p95 biến động hoặc nội suy rất thô; không tính được tỷ lệ dưới threshold | Thiếu ranh giới bucket phù hợp và phân giải quanh mục tiêu | Thiết kế buckets theo latency thực tế/SLO hoặc chọn native histogram phù hợp |

### Một dấu hiệu không tự chứng minh sai metric type

**Counter có reset** hoặc **Gauge dao động** không phải lúc nào cũng là lỗi. Counter reset hợp lệ khi tiến trình restart; Gauge tăng/giảm là hành vi bình thường. Muốn kết luận sai, hãy xem **đại lượng đang đo là tích lũy hay trạng thái**, mã nguồn cập nhật, `# TYPE`, tên metric, nhãn, lần restart và đường PromQL đang dùng.

## 7. Ví dụ instrumentation có thể áp dụng

Ví dụ Python với thư viện `prometheus_client` minh họa **bốn đại lượng riêng biệt**. Mã dưới đây dành cho việc đọc và tùy biến vào ứng dụng, không phải một dịch vụ production hoàn chỉnh:

```python
import time
from prometheus_client import Counter, Gauge, Histogram

REQUESTS = Counter(
    "checkout_http_requests_total",
    "Completed HTTP requests.",
    ["route", "status"],
)

IN_FLIGHT = Gauge(
    "checkout_http_requests_in_flight",
    "HTTP requests currently being handled.",
    ["route"],
)

QUEUE_DEPTH = Gauge(
    "checkout_queue_depth",
    "Jobs waiting in the authoritative queue.",
    ["queue"],
)

QUEUE_WAIT = Histogram(
    "checkout_queue_wait_duration_seconds",
    "Time from enqueue until dequeue.",
    ["queue"],
    buckets=(0.05, 0.1, 0.3, 0.5, 1, 2, 5, 10),
)

REQUEST_DURATION = Histogram(
    "checkout_http_request_duration_seconds",
    "Time spent processing HTTP requests.",
    ["route"],
    buckets=(0.05, 0.1, 0.2, 0.3, 0.5, 1, 2, 5),
)


def handle_checkout(route, handler):
    """handler() trả HTTP status hoặc ném exception."""
    with IN_FLIGHT.labels(route=route).track_inprogress():
        with REQUEST_DURATION.labels(route=route).time():
            try:
                status_code = handler()
            except Exception:
                REQUESTS.labels(route=route, status="500").inc()
                raise
            else:
                REQUESTS.labels(route=route, status=str(status_code)).inc()
                return status_code


def observe_queue(queue_name, queue_client, enqueued_at):
    """Gọi khi dequeue; enqueued_at dùng cùng chuẩn đồng hồ đo elapsed time."""
    QUEUE_DEPTH.labels(queue=queue_name).set(queue_client.current_depth())
    waited_seconds = max(0.0, time.time() - enqueued_at)
    QUEUE_WAIT.labels(queue=queue_name).observe(waited_seconds)
```

Các điểm cần điều chỉnh trước khi áp dụng:

- `route` phải là mẫu **đã chuẩn hóa** như `/orders/{id}`, không phải URL có ID thực. `status` nên là HTTP status hoặc nhóm status hữu hạn.
- `REQUESTS` tăng đúng một lần khi request **kết thúc**; tùy mục đích có thể đo request khi bắt đầu nhưng phải nhất quán giữa logic và metric.
- Context manager `track_inprogress()` tăng Gauge khi vào và giảm khi thoát, kể cả khi handler ném lỗi; cách này tránh sót thao tác giảm khi có nhiều nhánh kết thúc.
- `REQUEST_DURATION.time()` quan sát duration khi thoát, kể cả exception; các bucket đơn vị **giây** và chỉ là ví dụ cho một API có SLO quanh 300ms.
- `QUEUE_DEPTH.set(...)` dựa trên nguồn queue có thẩm quyền. Một phép gọi `current_depth()` có thể là xấp xỉ tùy broker; phải mô tả rõ trong dashboard, đặc biệt với queue phân tán.
- Dùng `time.time()` để lấy hiệu với timestamp enqueue từ cùng chuẩn thời gian có thể chịu ảnh hưởng của đồng bộ đồng hồ và clock skew. Khi đo elapsed time hoàn toàn trong một tiến trình, nên dùng monotonic clock. Với job gửi qua nhiều host, cần thống nhất timestamp và xử lý clock skew.
- Cần tích hợp exporter/HTTP endpoint `/metrics` để Prometheus scrape. Ví dụ chỉ minh họa cách **cập nhật metric**, không định nghĩa máy chủ HTTP hay toàn bộ lifecycle của ứng dụng.

### Tránh chênh lệch đếm khi nhiều worker

Nếu job được thêm vào queue ở producer và lấy ra ở worker, Counter enqueue/dequeue phải cập nhật tại **đúng nơi phát sinh sự kiện**, tránh tất cả replica cùng cộng một event. Với Gauge queue depth, đọc từ **một nguồn có thẩm quyền** để không nhân đôi backlog khi tổng hợp. Khi worker chạy nhiều process, cần sử dụng mô hình multiprocess/exporter thích hợp theo client library và topology, thay vì giả định một biến Gauge trong một process đại diện toàn cluster.

## 8. PromQL chẩn đoán nhanh theo triệu chứng

### 8.1. “Dashboard traffic báo 0 nhưng API vẫn nhận request”

Kiểm tra lần lượt:

1. Target còn `UP` không? `up{job="checkout"}`.
2. Counter nguồn có xuất hiện không? `checkout_http_requests_total{job="checkout"}`.
3. Metric tăng theo thời gian không? `rate(checkout_http_requests_total[5m])`.
4. Có đổi tên metric, `metric_relabel_configs` drop hoặc đổi label `job`/\`instance` không?
5. Ứng dụng có cập nhật Gauge theo phút, thay vì Counter liên tục, hay không?

Nếu scrape interval 30 giây, một truy vấn `rate(...[30s])` có thể không đủ mẫu để tính ổn định. Chọn cửa sổ dài hơn, ví dụ 5 phút, và xem cả lượng traffic thực tế.

### 8.2. “Hàng đợi ngày càng dài nhưng throughput hiển thị âm”

Đừng sử dụng `rate(checkout_queue_depth[5m])` làm jobs/s. Kiểm tra hai Counter:

```promql
# Producer: job/giây đi vào.
sum by (queue) (rate(checkout_queue_enqueued_total[5m]))
```

```promql
# Consumer: job/giây đã lấy ra.
sum by (queue) (rate(checkout_queue_dequeued_total[5m]))
```

Quan sát riêng `checkout_queue_depth` để biết backlog. Dấu âm trong chênh lệch tốc độ enqueue và dequeue có thể **hoàn toàn bình thường** khi queue đang được rút bớt. Cần phân biệt enqueue/dequeue/ack/retry để tránh tính sai khi broker có requeue hoặc job thất bại.

### 8.3. “Độ trễ trung bình ổn nhưng người dùng than phiền”

Kiểm tra p95/p99 từ histogram và tỷ lệ request vượt SLO:

```promql
# Classic histogram: p99 toàn route sau khi gộp các instance.
histogram_quantile(
  0.99,
  sum by (route, le) (
    rate(checkout_http_request_duration_seconds_bucket[5m])
  )
)
```

```promql
# Với bucket 0.3s: phần trăm request > 300ms.
100 * (
  1 -
  sum by (route) (
    rate(checkout_http_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (route) (
    rate(checkout_http_request_duration_seconds_count[5m])
  )
)
```

Nếu bảng dữ liệu chỉ có Gauge `last_request_duration_seconds` hay Summary quantile ở từng instance, bạn có thể **không đủ thông tin** để tính chính xác p99 toàn hệ thống trong một cửa sổ tùy chọn. Cần bổ sung Histogram tại nguồn.

## 9. Alerting rules: phải cảnh báo đúng đại lượng

Ví dụ file rules cho một ứng dụng đã có các metrics trong bài. Các ngưỡng là **giả định thực hành**, cần thay theo SLO/tải thực tế:

```yaml
groups:
  - name: checkout-metrics
    interval: 30s
    rules:
      - alert: CheckoutQueueBacklogHigh
        expr: max by (queue) (checkout_queue_depth) > 250
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Queue {{ $labels.queue }} đang tồn nhiều job"
          description: "Queue depth vượt 250 trong ít nhất 10 phút."

      - alert: CheckoutOldestJobWaitHigh
        expr: max by (queue) (checkout_queue_oldest_job_age_seconds) > 120
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Job cũ nhất đã chờ quá 120 giây"

      - alert: CheckoutLatencyP95High
        expr: |
          histogram_quantile(
            0.95,
            sum by (route, le) (
              rate(checkout_http_request_duration_seconds_bucket[5m])
            )
          ) > 0.5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "P95 latency vượt 500ms ở route {{ $labels.route }}"
```

**Đọc đúng logic:**

- Queue backlog là **Gauge**, nên so sánh trực tiếp với ngưỡng; không dùng `rate(queue_depth)`.
- Độ tuổi job cũ nhất là Gauge; nếu queue rỗng, nguồn đo cần quy định rõ trả 0 hay không xuất series, và alert phải xử lý thiếu dữ liệu theo ý định.
- P95 được tính từ **các Counter buckets** của Histogram qua `rate()` trước khi áp ngưỡng. Đặt cửa sổ và `for` theo mục tiêu phát hiện; lưu lượng thấp có thể khiến p95 không ổn định hoặc series rỗng.
- `up=1` chỉ khẳng định scrape thành công, không khẳng định metric có đủ series/traffic. Cảnh báo thiếu metrics hoặc mất target nên được thiết kế riêng.
- Mẫu rules chỉ chạy ở Prometheus **Server mode** hoặc rule engine tương thích; Prometheus Agent mode không chạy recording/alerting rules tại chỗ.

Khi thực hành, kiểm tra file YAML bằng:

```bash
promtool check rules checkout-rules.yml
```

`promtool` kiểm tra cú pháp/rule, nhưng không thể xác nhận ngưỡng phù hợp hoặc metric tồn tại trong hệ thống production. Nếu muốn kiểm chứng biểu thức, chạy từng query ở Prometheus UI và đối chiếu nhãn/traffic.

## 10. Chi phí loại metric, nhãn và cardinality

Một lựa chọn đúng về ý nghĩa vẫn có thể tốn tài nguyên nếu số chiều nhãn quá cao.

Giả sử một Histogram độ trễ classic được instrument theo **10 instance × 20 route**, có **10 bucket series** cho mỗi tập nhãn (tính cả `+Inf`), cùng `_sum` và `_count`:

\[
10 \times 20 \times (10 + 1 + 1) = 2{,}400\ \text{time series}
\]

Nếu thêm nhãn `user_id` với 5.000 người dùng vào cùng Histogram, số series tiềm năng có thể tăng lên **12 triệu** (nếu mọi tổ hợp xuất hiện). Đây là lý do cần tránh user ID, request ID, token, raw path có ID và timestamp trong nhãn.

**Lưu ý:** Native Histogram có mô hình biểu diễn khác, giúp giảm số series so với classic histogram, nhưng **không làm cardinality của tập nhãn biến mất** và kích thước mỗi sample có thể lớn hơn float sample. Summary có quantiles tính tại client cũng tạo thêm series theo từng nhãn và quantile. Số lượng bucket/quantile phải cân bằng giữa độ chính xác, khả năng tổng hợp, tốc độ scrape, WAL/TSDB và băng thông `remote_write`.

### Một số nguyên tắc kiểm soát chi phí

- **Counter:** tránh tạo counter riêng cho mỗi URL hay request ID; dùng nhãn route được chuẩn hóa hoặc nhóm status có ý nghĩa.
- **Gauge:** tránh “đếm mọi thứ theo mọi dimension”; chỉ giữ các chiều cần dashboard/alert. Với queue dùng chung, chọn nguồn đo đáng tin để không nhân bản giá trị.
- **Classic Histogram:** chọn bucket quanh mục tiêu SLO và các vùng latency quan trọng; quá nhiều buckets làm tăng số series.
- **Native Histogram:** xem xét khi pipeline hỗ trợ; thiết lập độ phân giải phù hợp và kiểm thử hiệu năng truy vấn/remote backend.
- **Summary:** quantile per-instance không tổng hợp được; đừng tạo nhiều quantile hoặc cửa sổ client chỉ để thay thế nhu cầu p95 toàn dịch vụ.

## 11. Bài thực hành: sửa một dashboard đang diễn giải sai

**Bối cảnh:** đội vận hành có dịch vụ checkout gồm ba replica, một queue chung và API có SLO **95% request ≤ 300ms**. Dashboard hiện dùng:

```text
checkout_requests_per_minute     gauge    (reset mỗi phút)
checkout_queue_jobs_total       counter  (tăng khi enqueue, không giảm)
checkout_last_latency_seconds   gauge    (latency request cuối)
checkout_latency_seconds        summary  (quantile=0.95 ở từng replica)
```

Bạn cần điều tra và chuyển sang bộ metric:

```text
checkout_http_requests_total             counter
checkout_http_requests_in_flight         gauge
checkout_queue_depth                    gauge
checkout_queue_enqueued_total           counter
checkout_queue_dequeued_total           counter
checkout_queue_oldest_job_age_seconds   gauge
checkout_queue_wait_duration_seconds    histogram
checkout_http_request_duration_seconds  histogram
```

**Các bước thực hiện:**

1. **Kiểm tra nguồn:** xem endpoint `/metrics` và dòng `# TYPE`. Đối chiếu mã instrument để biết mỗi metric được cập nhật ở sự kiện nào, khi nào có thể giảm và có reset định kỳ không.
2. **Sửa cách đếm request:** thay Gauge “requests/minute” bằng Counter tăng theo request kết thúc; dùng `sum(rate(checkout_http_requests_total[5m]))` để biểu diễn request/giây và `increase()` cho tổng khoảng thời gian.
3. **Sửa hàng đợi:** lấy độ dài từ hệ thống queue có thẩm quyền vào Gauge; dùng Counter riêng cho enqueue/dequeue. Vẽ 3 đường: queue depth, enqueue rate và dequeue rate để phân biệt backlog với throughput.
4. **Sửa độ trễ:** thay Gauge “latency request cuối” bằng Histogram quan sát từng request; chọn bucket có `le="0.3"` và đủ độ phân giải xung quanh 300ms. Nếu nhiều replica, gộp bucket bằng `sum by (le)` hoặc `sum by (route, le)` **trước** khi tính p95.
5. **Thực hành kiểm chứng:** tạo tải bình thường và một nhóm request chậm, rồi xác nhận `rate(requests_total)` vẫn hợp lý, queue depth có thể lên/xuống, và tỷ lệ dưới 300ms/p95 phản ánh nhóm request chậm.
6. **Kiểm tra chuyển đổi:** đổi tên metric có thể tạo series mới; cập nhật Grafana, recording/alerting rules, dashboard variables. Nếu tạm xuất cả hai phiên bản, tránh cộng chúng làm tăng gấp đôi tổng request và đặt thời hạn xóa metric cũ.
7. **Đánh giá tài nguyên:** kiểm tra số series mới theo route/instance/bucket; tránh nhãn request ID và chọn khoảng scrape đủ để quan sát. Dùng `scrape_samples_scraped`, `prometheus_tsdb_head_series` và giới hạn hiện có để theo dõi tác động.

### Câu hỏi tự kiểm tra và đáp án ngắn

1. *“Tổng request đã xử lý” có thể giảm từ 10.000 về 9.000 nếu traffic giảm không?* — **Không**; Counter chỉ tăng hoặc reset theo vòng đời, còn traffic giảm nghĩa là **tốc độ tăng chậm lại**.
2. *Độ dài queue tăng từ 3 lên 80 rồi về 0 dùng loại nào?* — **Gauge**, vì đó là trạng thái có thể giảm.
3. *`rate(queue_depth[5m])` có phải jobs/s của consumer không?* — **Không**; đó là tốc độ thay đổi của Gauge, không phản ánh riêng tốc độ dequeue.
4. *Muốn p95 chung của 10 replica nên lấy trung bình 10 giá trị p95 của Summary không?* — **Không**; quantile không tổng hợp được như vậy. Dùng Histogram, gộp distribution rồi tính p95.
5. *Bucket `le="0.3"` trong classic histogram đếm chỉ các request từ 0.2 tới 0.3 giây?* — **Không**; đó là bucket **tích lũy**: đếm mọi quan sát **≤ 0.3s**.
6. *Nếu hàng đợi rỗng giữa hai lần scrape, `max_over_time(queue_depth[5m])` có đảm bảo biết đỉnh chính xác không?* — **Không**; chỉ biết đỉnh từ các mẫu đã scrape.
7. *Một Histogram với nhiều bucket và nhãn `request_id` có rẻ vì chỉ là một metric name không?* — **Không**; mỗi tổ hợp nhãn và mỗi classic bucket tạo series khác nhau, có thể làm cardinality bùng nổ.

## 12. Tài liệu tham khảo chính thức

- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/): Counter, Gauge, Histogram, Summary và native histograms.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): cách tính trung bình, quantile, tỷ lệ SLO; khác biệt classic/native/Summary và giới hạn tổng hợp.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): chọn Counter/Gauge và cách thiết kế metrics có thể vận hành.
- [Prometheus — Understanding metric types](https://prometheus.io/docs/tutorials/understanding_metric_types/): ví dụ exposition và truy vấn cơ bản.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `increase()`, `resets()`, `histogram_quantile()` và các hàm over-time.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): tên metric, đơn vị, suffix và cardinality.

**Ghi nhớ:** **Counter** đo tổng sự kiện đã xảy ra, **Gauge** đo trạng thái hiện tại có thể tăng/giảm, **Histogram** đo phân phối để tính latency/SLO và tổng hợp nhiều nguồn, **Summary** tính quantile tại client nhưng không gộp quantile giữa replicas. Khi số liệu đáng ngờ, hãy kiểm tra **ý nghĩa cập nhật tại nguồn → kiểu metric → cách query → khả năng tổng hợp → nhãn/cardinality**; biểu đồ có dữ liệu chưa đủ chứng minh phép đo đúng.
