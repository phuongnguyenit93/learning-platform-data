# Gauge: đại lượng tăng giảm phản ánh trạng thái hiện tại

## 1. Gauge là gì và dùng để trả lời câu hỏi nào?

Trong chương **Loại phép đo** của module **OBSERVABILITY_METRICS_PROMETHEUS**, **Gauge** là loại metric biểu diễn **giá trị tại một thời điểm** của một đại lượng có thể **tăng, giảm hoặc giữ nguyên** theo thời gian. Giá trị Gauge không có ràng buộc phải tăng dần. Một Gauge có thể nhận giá trị âm nếu đại lượng được đo có ý nghĩa âm, chẳng hạn nhiệt độ theo độ C hoặc mức chênh lệch so với một mốc.

Ví dụ:

- Số yêu cầu đang được xử lý (*in-flight requests*): tăng khi bắt đầu xử lý và giảm khi kết thúc.
- Độ sâu hàng đợi (*queue depth*): tăng khi công việc đến, giảm khi công việc được xử lý.
- Dung lượng bộ nhớ đang sử dụng hoặc còn khả dụng: có thể tăng hoặc giảm.
- Số kết nối đang mở: tăng khi kết nối được tạo, giảm khi đóng.
- Nhiệt độ thiết bị: biến đổi theo điều kiện hoạt động.
- Số replica hiện sẵn sàng: thay đổi khi triển khai, autoscaling hoặc xảy ra lỗi.

Với Gauge, câu hỏi điển hình là **“Hiện tại có bao nhiêu?”**, **“Trạng thái vừa thay đổi ra sao?”** hoặc **“Mức cao nhất/thấp nhất quan sát được trong một khoảng thời gian là bao nhiêu?”**. Nếu câu hỏi là **“Đã có bao nhiêu sự kiện xảy ra kể từ khi tiến trình khởi động?”**, thông thường nên dùng **Counter**.

### Mục tiêu sau bài

1. Xác định đúng khi nào một đại lượng nên được instrument bằng Gauge.
2. Giải thích sự khác nhau giữa Gauge và Counter, nhất là khi chọn hàm PromQL.
3. Tạo một Gauge có tên, đơn vị, nhãn và ngữ nghĩa rõ ràng.
4. Truy vấn giá trị hiện tại, trung bình, cực đại, cực tiểu và mức thay đổi Gauge.
5. Đọc đúng tác động của scrape interval, dữ liệu thiếu, nhãn và cardinality lên việc diễn giải Gauge.
6. Biết cách sử dụng Gauge trong Grafana, recording/alerting rules và điều tra sự cố.

## 2. Mô hình thời gian: phép đo tức thời được lấy mẫu theo chu kỳ

Giả sử ứng dụng checkout có số công việc đang chờ trong hàng đợi:

| Thời điểm | Giá trị hàng đợi | Sự kiện có thể xảy ra |
| --- | ---: | --- |
| 10:00:00 | 3 | Hệ thống hoạt động bình thường |
| 10:00:15 | 12 | Nhiều công việc mới được thêm |
| 10:00:30 | 24 | Tốc độ tiếp nhận lớn hơn tốc độ xử lý |
| 10:00:45 | 9 | Worker xử lý được phần lớn hàng đợi |
| 10:01:00 | 0 | Hàng đợi đã trống |

Nếu ứng dụng xuất metric:

```text
# HELP checkout_queue_depth Current number of jobs waiting in the checkout queue.
# TYPE checkout_queue_depth gauge
checkout_queue_depth{service="checkout",queue="payments"} 3
```

thì ở lần scrape tiếp theo, giá trị có thể lần lượt là `12`, `24`, `9`, `0` cho **cùng một chuỗi thời gian** nếu tên metric và toàn bộ nhãn không đổi.

```mermaid
flowchart LR
    A["Ứng dụng đo queue depth<br/>giá trị có thể tăng/giảm"] --> B["/metrics<br/># TYPE ... gauge"]
    B --> C["Prometheus scrape<br/>mỗi 15 giây"]
    C --> D["TSDB<br/>timestamp + giá trị"]
    D --> E["PromQL<br/>instant / range"]
    E --> F["Grafana / rules"]
```

**Phân biệt hai tần suất:** Ứng dụng có thể thay đổi trạng thái hàng đợi hàng trăm lần mỗi giây, trong khi Prometheus chỉ lấy một mẫu tại mỗi lần scrape (ví dụ 15 giây/lần). Prometheus không tự biết tất cả trạng thái giữa hai lần scrape. Nếu hàng đợi tăng lên 1.000 rồi giảm về 0 trong 5 giây nằm giữa hai lần scrape, Gauge lưu ở Prometheus có thể **không ghi nhận đỉnh 1.000**.

Vì vậy, `max_over_time` cho Gauge cho biết giá trị lớn nhất **trong các mẫu đã thu thập**, không bảo đảm là đỉnh thực tế liên tục. Khi cần biết số sự kiện hoặc độ trễ phân bố chi tiết theo thời gian, hãy bổ sung Counter hoặc Histogram phù hợp.

## 3. So sánh Gauge với các kiểu metric khác

| Tiêu chí | Gauge | Counter | Histogram |
| --- | --- | --- | --- |
| Đại lượng đo | Trạng thái tại thời điểm quan sát | Tổng số sự kiện/lượng tích lũy | Phân bố nhiều quan sát qua các bucket hoặc cấu trúc histogram |
| Chiều biến đổi | Tăng, giảm, bằng 0 hoặc âm khi hợp lệ | Thường tăng, có thể reset khi tiến trình khởi động lại | Bucket count/sum/count tích lũy cho các quan sát được ghi |
| Ví dụ | `queue_depth`, `memory_bytes`, `active_connections` | `requests_total`, `errors_total` | `request_duration_seconds` |
| Hàm PromQL thường gặp | `avg_over_time`, `max_over_time`, `min_over_time`, `delta`, `deriv` | `rate`, `increase` | `histogram_quantile`, `rate` và aggregation tùy loại histogram |
| Dùng để đo request/giây? | Không dùng Gauge cho tổng số request đã hoàn thành | Có, qua `rate(counter[5m])` | Có thể tính tốc độ quan sát từ count tương ứng |
| Bẫy phổ biến | Dùng `rate` như Counter; bỏ lỡ đỉnh ngắn | Lấy chênh lệch thô bỏ qua reset | Tính trung bình các p95 độc lập hoặc gộp bucket sai |

**Ví dụ chọn kiểu metric:**

```text
checkout_inflight_requests{service="checkout"} 17   # Gauge: đang xử lý 17 request
checkout_requests_total{service="checkout"} 87231    # Counter: đã xử lý 87.231 request
```

Nếu 5 request hoàn tất, Gauge `checkout_inflight_requests` có thể giảm từ 17 xuống 12, trong khi Counter `checkout_requests_total` tăng thêm 5 (nếu ứng dụng định nghĩa Counter là số request hoàn tất). Dùng hai metric cùng lúc cho phép biết cả **tải đang diễn ra** và **tốc độ xử lý**.

Tên và đơn vị phải nhất quán: bộ nhớ nên dùng `_bytes`, thời gian `_seconds`, nhiệt độ có thể dùng `_celsius`. Gauge không có nghĩa là “phần trăm”: có thể phát tỷ lệ `0..1` hoặc phần trăm `0..100`, nhưng phải chọn một cách rõ ràng rồi đặt tên và hiển thị đơn vị phù hợp.

## 4. Gauge trong định dạng metrics và mô hình dữ liệu

Một response hợp lệ của endpoint theo định dạng text exposition có thể là:

```text
# HELP checkout_queue_depth Number of queued jobs for the checkout service.
# TYPE checkout_queue_depth gauge
checkout_queue_depth{service="checkout",queue="payments",env="prod"} 26
checkout_queue_depth{service="checkout",queue="refunds",env="prod"} 4

# HELP checkout_inflight_requests Number of checkout requests being processed.
# TYPE checkout_inflight_requests gauge
checkout_inflight_requests{service="checkout",env="prod"} 8
```

Giải thích:

- `# HELP` mô tả **ý nghĩa đo lường**; nên viết rõ đó là số đang chờ hay tổng số đã xử lý.
- `# TYPE ... gauge` công bố kiểu metric để trình thu thập và công cụ liên quan hiểu metadata.
- `checkout_queue_depth` là tên metric; hai tổ hợp `queue="payments"` và `queue="refunds"` là **hai series**.
- `26` và `4` là giá trị tại lúc đo; chúng không tạo series mới khi thay đổi theo thời gian.
- `service`, `queue`, `env` là các nhãn có mục đích lọc và tổng hợp; không nên gắn `request_id`, `session_id` hoặc ID từng đơn hàng.

Prometheus lưu dữ liệu theo **tên metric + tập nhãn + các mẫu (timestamp, value)**. Gauge không làm thay đổi quy tắc định danh này. Nếu đổi `env="prod"` sang `env="staging"`, bạn tạo một series khác, dù giá trị ở cả hai thời điểm đều bằng 26. Dữ liệu cũ không tự đổi nhãn.

### Giá trị 0, âm và dữ liệu thiếu là ba tình huống khác nhau

```text
checkout_queue_depth{queue="payments"} 0     # Hàng đợi đã trống: giá trị có nghĩa
temperature_celsius{sensor="rack-1"} -2.5   # Giá trị âm hợp lệ theo đại lượng
                                            # Không có dòng metric: chưa chắc là 0
```

Khi Gauge không được xuất hoặc target không còn scrape được, Prometheus có thể không có mẫu hiện tại cho series đó. Trạng thái **“No data”** trên Grafana không đồng nghĩa Gauge bằng 0; phải kiểm tra `up`, targets, selector và thời gian truy vấn. Trong thời gian ngắn sau khi mất mẫu, quy tắc staleness/lookback có thể ảnh hưởng cách một instant query hiện giá trị cũ.

## 5. Cách instrument Gauge: `set`, `inc`, `dec` và vòng đời đo

Hai chiến lược thường dùng:

**Chiến lược A — Đặt giá trị từ nguồn sự thật (`set`).** Với số hàng đợi, định kỳ đọc số công việc đang chờ từ queue manager rồi `set` vào Gauge. Giá trị Gauge phản ánh lần đo mới nhất. Nếu chưa đo xong hoặc API nguồn lỗi, cần có cách báo lỗi/staleness; không tự ghi 0 như thể chắc chắn hàng đợi trống.

**Chiến lược B — Theo dõi các thay đổi (`inc`/`dec`).** Với số request đang xử lý, tăng khi request bắt đầu, giảm khi hoàn thành. Phải xử lý cả đường lỗi, timeout và exception, nếu không Gauge dễ “kẹt” ở giá trị quá cao.

Ví dụ Python dùng thư viện `prometheus_client`:

```python
from prometheus_client import Gauge, Counter, start_http_server
import time

# Một hàng đợi có danh tính ổn định: payments
QUEUE_DEPTH = Gauge(
    "checkout_queue_depth",
    "Number of jobs currently waiting to be processed.",
    ["queue"],
)

# Số yêu cầu đang xử lý (Gauge); số đã hoàn tất (Counter).
INFLIGHT = Gauge(
    "checkout_inflight_requests",
    "Number of checkout requests currently being processed.",
)
COMPLETED = Counter(
    "checkout_requests_completed_total",
    "Total number of checkout requests completed.",
)

def process_checkout(job):
    with INFLIGHT.track_inprogress():
        # Thay bằng nghiệp vụ thực tế; nếu phát sinh exception,
        # context manager vẫn giảm Gauge in-flight.
        handle_checkout(job)
    COMPLETED.inc()

def refresh_queue_depth(queue_client):
    # Nguồn thực tế phải trả về số job đang chờ.
    depth = queue_client.pending_count("payments")
    QUEUE_DEPTH.labels(queue="payments").set(depth)
```

Đây là **đoạn instrumentation để tích hợp vào ứng dụng**, nên `handle_checkout` và `queue_client` là các thành phần nghiệp vụ cần được cài đặt. Khi sử dụng thư viện Prometheus client, ứng dụng phải xuất metrics qua HTTP endpoint theo cách tương thích với framework đang dùng. Với ứng dụng đơn giản, có thể gọi `start_http_server(8000)` và để Prometheus scrape `:8000/metrics`.

Nếu `handle_checkout` lỗi thì Gauge in-flight vẫn được giảm nhờ `track_inprogress`; Counter `COMPLETED` ở ví dụ trên chỉ tăng khi lời gọi hoàn thành thành công. Trong thực tế, định nghĩa “completed” cần nhất quán: nếu muốn đếm **cả thất bại**, phải có Counter riêng hoặc nhãn `outcome` có số giá trị hữu hạn và tăng trong khối `finally` theo kết quả.

Với Gauge dựa trên `inc/dec`, cần lưu ý:

- Một lần `inc()` phải tương ứng với đúng một lần `dec()` khi công việc kết thúc; tránh rò rỉ giá trị sau exception.
- Đếm theo tiến trình chỉ đúng trong phạm vi tiến trình đó. Khi ứng dụng chạy nhiều worker/process, phải dùng cơ chế thu thập/định tuyến dữ liệu phù hợp; đừng giả định các process tự chia sẻ cùng một Gauge trong bộ nhớ.
- Nếu hệ thống có thể restart, Gauge trong bộ nhớ trở về trạng thái khởi tạo. Nếu cần trạng thái thật sau restart, nên tái đo từ nguồn sự thật.
- Không cộng các giá trị Gauge từ nhiều replica khi mỗi replica đang báo **cùng một tổng toàn cục**; tổng sẽ bị đếm lặp. Chỉ cộng khi mỗi replica đo một phần không trùng nhau.

## 6. Lab: tự tạo Gauge tăng giảm và scrape bằng Prometheus

Ví dụ sau tạo nguồn metrics **giả lập** để học. Bạn cần Python và thư viện `prometheus-client` ở môi trường thử nghiệm, cùng một Prometheus đã cài hoặc có thể khởi chạy riêng. Không dùng giá trị giả lập để đưa ra quyết định trực ca thực tế.

### Bước 1 — Tạo endpoint Gauge tối giản

Lưu thành `gauge_demo.py` trong thư mục lab của bạn:

```python
import time
from prometheus_client import Gauge, Counter, start_http_server

QUEUE = Gauge(
    "demo_checkout_queue_depth",
    "Current number of checkout jobs waiting in the demo queue.",
    ["queue"],
)
PROCESSED = Counter(
    "demo_checkout_jobs_processed_total",
    "Total number of processed demo jobs.",
    ["queue"],
)

# Một giai đoạn thấp, sau đó ùn ứ kéo dài và cuối cùng phục hồi.
observations = [2, 5, 11, 9] + [25] * 16 + [10, 6, 1, 0]

start_http_server(8000)
queue = QUEUE.labels(queue="payments")
processed = PROCESSED.labels(queue="payments")

while True:
    for depth in observations:
        queue.set(depth)       # Gauge có thể tăng hoặc giảm.
        processed.inc(1)      # Counter chỉ tăng.
        time.sleep(5)
```

Cài đặt và chạy trong môi trường lab:

```bash
python -m pip install prometheus-client
python gauge_demo.py
```

Ở terminal khác, kiểm tra:

```bash
curl -fsS http://127.0.0.1:8000/metrics
```

Bạn sẽ thấy cả `demo_checkout_queue_depth` (kiểu Gauge) và `demo_checkout_jobs_processed_total` (kiểu Counter). Cứ mỗi 5 giây, Gauge đổi theo danh sách quan sát. Giai đoạn `25` kéo dài khoảng 80 giây nên có thể thực hành alert `for: 30s`; thời điểm alert thực tế phụ thuộc vào lịch scrape và evaluation.

### Bước 2 — Cấu hình Prometheus scrape endpoint

Trong `prometheus.yml` của **lab**, thêm một job vào danh sách `scrape_configs`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: gauge-demo
    static_configs:
      - targets: ["127.0.0.1:8000"]
        labels:
          env: lab
          service: checkout
```

Đây là cấu hình **ví dụ tối thiểu** của một Prometheus chạy trực tiếp trên cùng máy với Python. Nếu Prometheus chạy bên trong Docker, `127.0.0.1:8000` trỏ vào **container Prometheus**, vì vậy cần thay bằng hostname/IP có thể truy cập từ container (chẳng hạn `host.docker.internal:8000` trên Docker Desktop khi phù hợp). Nếu thêm vào cấu hình đang có, chỉ bổ sung job; không thay mất các jobs khác.

Kiểm tra cấu hình bằng `promtool check config prometheus.yml` nếu đã có `promtool`, reload/restart Prometheus theo cách vận hành hiện tại, rồi mở trang `/targets` để xác nhận job `gauge-demo` là **UP**.

### Bước 3 — Quan sát sự khác nhau giữa Gauge và Counter

Chạy **từng truy vấn riêng biệt** tại trang Prometheus Query:

```promql
demo_checkout_queue_depth{job="gauge-demo",queue="payments"}
```

```promql
demo_checkout_jobs_processed_total{job="gauge-demo",queue="payments"}
```

Kỳ vọng: Gauge có đoạn tăng từ 2 lên 25 rồi giảm về 0, sau đó lặp lại; Counter tiến dần lên, trừ trường hợp tiến trình demo khởi động lại. Nếu Gauge không biến thiên như mong đợi, kiểm tra ứng dụng có tiếp tục chạy và scrape interval đã đặt đúng.

### Bước 4 — Dùng range query để diễn giải trạng thái

```promql
# Giá trị nhỏ nhất quan sát được trong 2 phút
min_over_time(demo_checkout_queue_depth{queue="payments"}[2m])

# Giá trị lớn nhất quan sát được trong 2 phút
max_over_time(demo_checkout_queue_depth{queue="payments"}[2m])

# Trung bình các giá trị được scrape trong 2 phút
avg_over_time(demo_checkout_queue_depth{queue="payments"}[2m])

# Mức thay đổi ước lượng trong 2 phút
delta(demo_checkout_queue_depth{queue="payments"}[2m])

# Số lần giá trị quan sát được thay đổi trong 2 phút
changes(demo_checkout_queue_depth{queue="payments"}[2m])

# Tốc độ xử lý công việc từ Counter, tính job/giây
rate(demo_checkout_jobs_processed_total{queue="payments"}[2m])
```

Các dấu `#` chỉ chú thích để giải thích; trong giao diện Query hãy chạy riêng từng biểu thức. `delta` và `deriv` phù hợp khi **định lượng mức thay đổi/trend của Gauge**; `rate` và `increase` được thiết kế cho Counter, có xử lý reset và **không dùng để tính tốc độ biến đổi của Gauge theo cùng ngữ nghĩa**. `avg_over_time` ở đây là trung bình các **mẫu được thu thập**, không nhất thiết là trung bình liên tục theo thời gian nếu khoảng cách giữa các mẫu không đều.

### Bước 5 — Một cảnh báo thử nghiệm cho backlog

Tạo rule riêng trong file rules của lab và bảo đảm Prometheus đã cấu hình `rule_files` tương ứng:

```yaml
groups:
  - name: demo-gauge
    interval: 5s
    rules:
      - alert: DemoQueueBacklog
        expr: demo_checkout_queue_depth{job="gauge-demo",queue="payments"} > 20
        for: 30s
        labels:
          severity: warning
        annotations:
          summary: "Hàng đợi demo duy trì trên 20 công việc"
          description: "Kiểm tra tốc độ xử lý và số worker của hàng đợi payments."
```

Quan sát trang `/alerts`: alert có thể chuyển từ **inactive → pending → firing** khi Gauge vượt 20 liên tục đủ `for: 30s`, rồi trở lại inactive khi Gauge giảm. Prometheus tự đánh giá rule; muốn **gửi** thông báo đến người trực ca phải có kết nối Alertmanager và cấu hình receiver/routing tương ứng.

Nếu rule không firing, kiểm tra thời điểm bắt đầu của chuỗi quan sát, kết quả biểu thức, target `UP` và việc nạp rule. Trạng thái không có dữ liệu không nên được hiểu ngầm là Gauge đã xuống 0.

## 7. PromQL cho Gauge: truy vấn nào đúng, truy vấn nào dễ sai?

### 7.1. Giá trị hiện tại và tổng theo các instance

Đọc trạng thái hàng đợi:

```promql
demo_checkout_queue_depth{job="gauge-demo",queue="payments"}
```

Với một ứng dụng thật mà mỗi instance chỉ đo **request của chính instance đó**, có thể tổng hợp:

```promql
sum by (service) (
  checkout_inflight_requests{env="prod"}
)
```

Điều kiện là metric tồn tại, nhãn `service`/`env` có thật và các instance không trùng phần công việc được đếm. Nếu mỗi instance đều công bố cùng số backlog của **một queue toàn cục**, phép `sum` sẽ nhân đôi/trùng tổng và không phản ánh số công việc thực.

### 7.2. Cực đại, cực tiểu và trung bình theo cửa sổ

```promql
max_over_time(demo_checkout_queue_depth{queue="payments"}[5m])
min_over_time(demo_checkout_queue_depth{queue="payments"}[5m])
avg_over_time(demo_checkout_queue_depth{queue="payments"}[5m])
last_over_time(demo_checkout_queue_depth{queue="payments"}[5m])
```

| Biểu thức | Câu hỏi cần trả lời | Giới hạn |
| --- | --- | --- |
| Giá trị tức thời `gauge` | “Gần thời điểm truy vấn, giá trị là bao nhiêu?” | Dùng mẫu gần nhất hợp lệ theo cơ chế lookback/staleness |
| `max_over_time(gauge[5m])` | “Đỉnh cao nhất **đã được scrape** trong 5 phút?” | Không bảo đảm thấy đỉnh ngắn giữa hai scrape |
| `min_over_time(gauge[5m])` | “Mức thấp nhất đã quan sát được?” | Cần chú ý dữ liệu bị thiếu |
| `avg_over_time(gauge[5m])` | “Trung bình của các mẫu quan sát?” | Không tự điều chỉnh khi các mẫu cách nhau không đều |
| `last_over_time(gauge[5m])` | “Mẫu cuối trong cửa sổ là bao nhiêu?” | Có thể là mẫu cũ nếu nguồn vừa ngừng phát |

Ví dụ vận hành: nếu queue depth hiếm khi lên 500 nhưng mỗi lần chỉ kéo dài 2 giây, Grafana có thể chỉ hiện giá trị 10–30 với scrape interval 15 giây. Đừng kết luận hệ thống không có đợt bùng tải; cần điều chỉnh phương pháp instrument hoặc bổ sung metric phản ánh event/độ trễ.

### 7.3. `delta`, `deriv` và `predict_linear`

Các hàm theo chiều biến động giúp khảo sát Gauge:

```promql
# Thay đổi ước lượng của queue depth trong 5 phút
delta(demo_checkout_queue_depth{queue="payments"}[5m])

# Độ dốc hồi quy tuyến tính mỗi giây của queue depth trong 5 phút
deriv(demo_checkout_queue_depth{queue="payments"}[5m])

# Ngoại suy giá trị 15 phút tới từ 30 phút quan sát trước đó
predict_linear(demo_checkout_queue_depth{queue="payments"}[30m], 15 * 60)
```

`delta` là chênh lệch được **ngoại suy theo cửa sổ truy vấn**, không đơn thuần là lấy hai mẫu gần nhất trừ nhau trong mọi tình huống. `deriv` dùng hồi quy tuyến tính trên mẫu trong cửa sổ và trả kết quả theo đơn vị Gauge/giây. `predict_linear` cũng dùng xu hướng tuyến tính; chỉ đáng xem xét khi đại lượng thật sự có xu hướng tương đối đều. Queue, traffic và memory của ứng dụng có thể thay đổi đột ngột do batch job, GC, autoscaling hoặc rollout nên dự báo tuyến tính có thể sai lớn.

Đối với bộ nhớ còn trống, một cảnh báo dựa trên xu hướng có thể giúp nhận biết tốc độ cạn dung lượng; tuy nhiên cần đặt điều kiện đủ mẫu và xác minh nguồn metric trước khi dùng như tín hiệu trực ca.

### 7.4. Đừng dùng `rate` và `increase` như Counter

Ví dụ **không nên dùng để diễn giải Gauge**:

```promql
rate(demo_checkout_queue_depth[5m])
increase(demo_checkout_queue_depth[5m])
```

PromQL có thể chạy những biểu thức trên do dữ liệu được xử lý dưới dạng mẫu số thực, nhưng `rate`/`increase` dựa trên giả định Counter có thể reset. Khi Gauge giảm hợp lệ, hàm có thể diễn giải sự giảm đó như reset của Counter, khiến “tốc độ tăng” tính ra không phản ánh thực tế. Nếu cần biến thiên số công việc đang chờ, dùng `delta`/`deriv` cùng diễn giải rõ đơn vị; nếu cần tốc độ công việc đến và đi, instrument hai Counter riêng, chẳng hạn `jobs_enqueued_total` và `jobs_completed_total`, rồi dùng `rate`.

## 8. Thiết kế Gauge theo đúng ý nghĩa và nhãn

Đặt tên trước khi chọn query. Một thiết kế tốt phân biệt rõ:

| Tên metric ví dụ | Kiểu | Diễn giải | Quy tắc cập nhật |
| --- | --- | --- | --- |
| `checkout_queue_depth` | Gauge | Số việc hiện còn chờ | `set` từ queue hoặc cập nhật đúng theo enqueue/dequeue |
| `checkout_inflight_requests` | Gauge | Số request đang xử lý | Tăng khi vào, giảm khi ra (kể cả lỗi) |
| `checkout_worker_threads` | Gauge | Số thread đang được cấp phát | Lấy snapshot từ runtime |
| `process_resident_memory_bytes` | Gauge | Resident memory của tiến trình, đơn vị byte | Runtime/exporter đo định kỳ |
| `node_memory_MemAvailable_bytes` | Gauge | Bộ nhớ Linux còn khả dụng theo ước lượng kernel, byte | Node Exporter đo từ hệ điều hành |
| `checkout_jobs_processed_total` | Counter | Tổng công việc đã xử lý | `inc` theo sự kiện |
| `checkout_job_duration_seconds` | Histogram | Phân bố độ trễ xử lý từng công việc | Quan sát `observe` mỗi khi hoàn thành |

**Chọn nhãn theo nhu cầu quan sát:**

- `service="checkout"` và `env="prod"` hữu ích để lọc các môi trường.
- `queue="payments"` và `queue="refunds"` hữu ích nếu số hàng đợi hữu hạn, được quản lý.
- `instance` phù hợp khi mỗi tiến trình đo trạng thái riêng.
- Không dùng `job_id`, `request_id`, `user_id` hoặc URL động làm nhãn Gauge; mỗi giá trị mới tạo thêm series, tăng cardinality và TSDB churn.
- Khi đổi tên hoặc giá trị nhãn, Prometheus coi đó là series mới, có thể tạo khoảng trống trên dashboard và làm recording/alerting rules cố định nhãn cũ mất dữ liệu.

### Một Gauge toàn cục hay Gauge theo từng worker?

Giả sử ba worker xử lý riêng ba phần hàng đợi:

```text
checkout_queue_depth{worker="w1"} 4
checkout_queue_depth{worker="w2"} 7
checkout_queue_depth{worker="w3"} 2
```

Nếu ba phần này **không chồng lặp**, tổng backlog là 13:

```promql
sum(checkout_queue_depth)
```

Nhưng nếu cả ba worker cùng hỏi một API trung tâm và đều báo **backlog toàn cục = 13**, phép cộng sẽ trả 39, tức là sai. Khi thiết kế nhãn và aggregation, phải xác định rõ metric là **global state**, **per-instance state**, hay **per-shard state**.

### Cardinality của nhãn Gauge

Một Gauge có 10 service, 4 môi trường, 5 loại queue và 20 instances có thể tạo tới `10 × 4 × 5 × 20 = 4.000` tổ hợp nhãn nếu mọi kết hợp thực sự tồn tại. Nếu còn thêm `request_id` duy nhất mỗi lần đo, số series mới có thể tăng theo số request. Dù Gauge chỉ chứa một giá trị mỗi series, cardinality cao vẫn tốn bộ nhớ head, WAL, chỉ mục TSDB, dung lượng ổ đĩa và chi phí truy vấn.

Mỗi nhãn cần có **ngữ nghĩa nhất quán và số giá trị có thể kiểm soát**. Thêm một nhãn chỉ để thuận tiện debug một request thường không đáng đổi lấy hàng nghìn series mới; request ID phù hợp hơn trong logs/traces.

## 9. Alerting và Grafana với Gauge

### 9.1. Cảnh báo trạng thái kéo dài

Gauge phù hợp với cảnh báo một ngưỡng trạng thái:

```yaml
groups:
  - name: checkout-gauge
    rules:
      - alert: CheckoutQueueTooDeep
        expr: checkout_queue_depth{service="checkout",env="prod"} > 100
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Checkout queue có backlog lớn kéo dài"
          description: "Kiểm tra số worker, tốc độ nhận/hoàn tất job và độ trễ queue."
```

`for: 10m` nghĩa là biểu thức phải duy trì điều kiện đúng qua các lần evaluation đủ lâu mới chuyển sang **firing**. Nếu metric biến mất (không còn series), biểu thức so sánh đơn thuần không trả “0” hoặc một vi phạm được đảm bảo; cần có thiết kế alert cho dữ liệu thiếu/target down riêng. Tùy yêu cầu vận hành, có thể dùng `up`, `absent`, kiểm tra số targets kỳ vọng hoặc cơ chế liveness của pipeline.

Khi kiểm tra tài nguyên máy chủ, ví dụ với Node Exporter trên Linux:

```promql
node_memory_MemAvailable_bytes
/
node_memory_MemTotal_bytes
< 0.10
```

Biểu thức phát hiện bộ nhớ còn khả dụng dưới 10% ở các targets có đủ hai metric. Đưa vào alert thực tế phải cân nhắc thời gian duy trì, sự kiện deployment, tải baseline và liệu bộ nhớ thực sự là nguyên nhân gây suy giảm dịch vụ.

### 9.2. Dashboard nên hiển thị như thế nào?

Một bảng điều khiển vận hành đơn giản gồm:

| Panel | PromQL gợi ý | Đơn vị/kiểu hiển thị |
| --- | --- | --- |
| Backlog hiện tại | `checkout_queue_depth{service="checkout"}` | Số job, Stat hoặc Time series |
| Đỉnh backlog trong 15 phút | `max_over_time(checkout_queue_depth{service="checkout"}[15m])` | Số job |
| Request đang chạy theo instance | `checkout_inflight_requests{service="checkout"}` | Số request, Time series |
| Bộ nhớ tiến trình | `process_resident_memory_bytes` | Byte hoặc MiB (đổi đơn vị ở Grafana) |
| Tốc độ xử lý | `sum by (service) (rate(checkout_jobs_processed_total[5m]))` | Job/giây; Counter, không phải Gauge |

Chọn nhãn `service`, `queue`, `instance` làm biến lọc khi cần. Trên Stat, chỉ báo “giá trị cuối” phải có chính sách rõ ràng với dữ liệu thiếu; không nên mặc định hiển thị 0 khi datasource không trả kết quả. Khi tạo cảnh báo quan trọng, liên kết panel với runbook và metric về sức khỏe scrape.

### 9.3. Recording rules cho truy vấn Gauge lặp lại

Nếu cùng một biểu thức Gauge được nhiều dashboard sử dụng, có thể tính trước:

```yaml
groups:
  - name: checkout-recording
    interval: 30s
    rules:
      - record: checkout_queue_depth:avg5m
        expr: avg_over_time(checkout_queue_depth{service="checkout"}[5m])
```

Rule trên tạo series mới chứa trung bình các mẫu Gauge trong 5 phút cho từng tập nhãn kết quả. Đây không phải giá trị Gauge hiện tại, nên tên `:avg5m` cần thể hiện ý nghĩa. Cần chú ý việc lựa chọn khoảng đánh giá và số mẫu trong cửa sổ; recording rule không thể khôi phục đỉnh mà scrape đã bỏ lỡ.

## 10. Xử lý sự cố thường gặp

| Hiện tượng | Khả năng nguyên nhân | Kiểm tra/khắc phục |
| --- | --- | --- |
| Gauge luôn là 0 | Không cập nhật `set`, đọc sai nguồn, khởi tạo 0 nhưng chưa đo | So sánh endpoint `/metrics` với trạng thái nguồn; thêm đo lường đúng |
| Gauge chỉ tăng, không giảm | Thiếu `dec` ở luồng exception/timeout, lifecycle không cân bằng | Bao bọc bằng `try/finally` hoặc `track_inprogress`; kiểm tra rò rỉ công việc |
| Giá trị giảm đột ngột sau restart | Gauge được giữ trong bộ nhớ tiến trình rồi khởi tạo lại | Kiểm tra tiến trình restart; đo lại từ nguồn sự thật, không áp dụng logic Counter |
| Query không có dữ liệu | Target down, selector nhãn sai, metric ngừng phát, dữ liệu bị stale | Kiểm tra `/targets`, `up`, endpoint và thời gian truy vấn |
| Giá trị trên Grafana khác ứng dụng | Sai unit, scrape trễ, thời gian panel, aggregation sai | So sánh raw `/metrics`, PromQL và panel cùng thời điểm |
| Đỉnh tải không xuất hiện | Spike ngắn hơn khoảng scrape, sampling bỏ lỡ | Xem xét scrape interval phù hợp, thêm Counter/Histogram/event metrics |
| Tổng Gauge lớn gấp số thực | Nhiều replica báo cùng đại lượng toàn cục | Bỏ phép `sum` sai; chọn một nguồn hoặc mô hình per-shard không trùng |
| Prometheus dùng nhiều RAM | Nhãn Gauge quá nhiều giá trị, biến thiên liên tục | Kiểm tra số series và nhãn; sửa instrumentation, chuẩn hóa nhãn |
| Alert không firing dù service lỗi | Sai nhãn, điều kiện chỉ dùng Gauge bị thiếu mẫu, `for` chưa đủ | Kiểm tra expression, evaluation interval, target health và alert trạng thái dữ liệu thiếu |
| `rate(gauge[5m])` cho kết quả kỳ lạ | Dùng logic Counter cho Gauge tăng giảm | Dùng `delta`/`deriv` hoặc instrument Counter sự kiện |

Một quy trình kiểm tra có thể áp dụng ngay:

1. **Nguồn:** giá trị thực từ queue manager, runtime hoặc OS là bao nhiêu?
2. **Exposition:** dòng Gauge tại `/metrics` có đúng kiểu, đơn vị và nhãn không?
3. **Scrape:** target có `UP`, có timeout hay lỗi HTTP/TLS không?
4. **Ingestion:** metric có bị lọc bởi `metric_relabel_configs` hoặc thay nhãn không?
5. **Query:** instant selector có đúng không, có đủ mẫu trong range, aggregation có nhân đôi dữ liệu không?
6. **Dashboard/alert:** panel có đúng unit và time range, alert có `for` và đường xử lý “No data” không?

Đi từ nguồn ra hệ thống hiển thị giúp tránh sửa sai tầng. Ví dụ Gauge backlog luôn bằng 0 có thể là do vòng đo bị ngừng, chứ không phải dịch vụ khỏe; nếu `up == 1` nhưng mã ứng dụng không còn gọi `set`, Prometheus vẫn scrape được một giá trị đã cũ mà không tự biết ngữ nghĩa của nó sai.

## 11. Bài tập vận dụng

### Bài 1 — Chọn đúng kiểu metric

Phân loại các đại lượng sau và nêu lý do:

1. Số kết nối TCP hiện đang mở.
2. Tổng số lỗi HTTP 500 đã ghi nhận.
3. Số byte bộ nhớ khả dụng hiện tại.
4. Thời gian xử lý của từng request và p95 độ trễ.
5. Số job đang chờ.
6. Tổng số lần job được đưa vào queue từ khi ứng dụng chạy.

**Gợi ý đáp án:** (1), (3), (5) là **Gauge**; (2), (6) là **Counter**; (4) thường dùng **Histogram** để quan sát phân bố và ước lượng phân vị. Một hệ thống đầy đủ có thể dùng cả Counter và Gauge trên cùng luồng công việc để nắm trạng thái lẫn tốc độ.

### Bài 2 — Phân tích giá trị Gauge

Một Gauge `queue_depth` được scrape mỗi 15 giây, lần lượt nhận giá trị `5, 12, 30, 10, 4`. Hãy trả lời:

- Gauge có hợp lệ khi giảm từ 30 xuống 10 không?
- `max_over_time(queue_depth[1m])` có chắc là đỉnh thực tế của queue trong phút đó không?
- `increase(queue_depth[1m])` có phải số job mới đến trong phút đó không?
- Khi dashboard hiển thị “No data”, có thể khẳng định queue rỗng không?

**Gợi ý đáp án:** Giảm là hợp lệ; cực đại quan sát bằng 30 nhưng có thể bỏ lỡ đỉnh giữa hai scrape; `increase` không đo được số job đã đến vì Gauge còn giảm theo số job xử lý; “No data” không tương đương 0.

### Bài 3 — Viết PromQL cho dashboard

Giả sử ứng dụng có `checkout_queue_depth{service,queue,env}` và `checkout_jobs_processed_total{service,queue,env}`. Viết query:

```promql
# Queue depth hiện tại của payments trong production
checkout_queue_depth{queue="payments",env="prod"}

# Đỉnh backlog trong 15 phút cho từng queue
max_over_time(checkout_queue_depth{env="prod"}[15m])

# Tổng tốc độ hoàn tất job của checkout theo queue
sum by (queue) (
  rate(checkout_jobs_processed_total{service="checkout",env="prod"}[5m])
)
```

Giải thích vì sao `rate` đặt trên Counter ở truy vấn cuối, còn `max_over_time` đặt trên Gauge ở truy vấn thứ hai. Khi tổng hợp nhiều instances, kiểm tra các instance có đếm các phần dữ liệu độc lập hay không.

### Bài 4 — Từ metrics đến cảnh báo hành động được

Đề xuất một alert khi backlog của `queue="payments"` vượt 100 trong ít nhất 10 phút. Kèm theo kế hoạch phát hiện **endpoint không còn cung cấp metric**, vì chỉ dùng điều kiện `gauge > 100` không bao phủ tình huống thiếu dữ liệu. Runbook nên bắt đầu bằng kiểm tra `/targets`, tình trạng các worker, tốc độ nhập/hoàn tất job và backlog thực tế từ queue.

Một bài làm tốt không chỉ có biểu thức đúng cú pháp mà còn **định nghĩa ý nghĩa đo lường, nguồn sự thật, nhãn và phản ứng khi không có dữ liệu**.

## 12. Ghi nhớ để vận hành Prometheus đúng

Gauge là **ảnh chụp của một đại lượng đang tồn tại**: giá trị có thể tăng, giảm và đứng yên. Prometheus scrape các ảnh chụp theo chu kỳ nên việc diễn giải phải tính đến lấy mẫu, nhãn và độ mới dữ liệu. Với Gauge, bắt đầu bằng giá trị hiện tại và các hàm `min_over_time`, `max_over_time`, `avg_over_time`; dùng `delta` hoặc `deriv` khi phân tích xu hướng. Dùng Counter và `rate`/`increase` để đo sự kiện hoặc tốc độ xử lý; dùng Histogram khi cần phân bố độ trễ.

Vòng đời Gauge đi xuyên suốt pipeline **instrumentation → scrape/discovery/relabeling → TSDB → PromQL → recording/alerting rules → Grafana**. Một phép đo được thiết kế tốt có ngữ nghĩa rõ, cập nhật đúng, nhãn ổn định, cardinality kiểm soát được và cơ chế nhận diện dữ liệu thiếu. Đó là điều kiện để Gauge phản ánh chính xác trạng thái hiện tại và hỗ trợ xử lý sự cố hiệu quả.
