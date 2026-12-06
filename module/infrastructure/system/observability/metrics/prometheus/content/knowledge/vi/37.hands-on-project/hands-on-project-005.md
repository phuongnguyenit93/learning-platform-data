# Thiết kế histogram và kiểm chứng tỷ lệ đáp ứng ngưỡng

## Mục tiêu bài học và kết quả bàn giao

Đây là **đồ án thực hành tổng hợp** thuộc mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`: vận hành Prometheus từ metric time-series, scrape/discovery/relabeling, PromQL, recording/alerting rules, TSDB và Grafana tới tối ưu hiệu năng/cardinality. Bài tập trung vào một quyết định có thể kiểm chứng: **bao nhiêu phần trăm request thực sự hoàn thành trong không quá 300 ms?** Bạn sẽ thiết kế histogram với ngưỡng 300 ms là bucket boundary, chủ động phát dữ liệu mẫu có đáp án, tính SLI bằng PromQL, đối chiếu kết quả và đưa kiểm tra vào rules/tests.

Nhiều hệ thống có biểu đồ P95 nhưng không trả lời chính xác câu hỏi “có đạt 99% request trong 300 ms hay không?”. Một histogram được thiết kế đúng cho phép lấy trực tiếp **tử số là số quan sát ở hoặc dưới ngưỡng** và **mẫu số là tất cả quan sát thuộc population đã định nghĩa**. Nếu ngưỡng không trùng bucket boundary của classic histogram, bạn không thể có câu trả lời chính xác từ buckets đã gộp mà không có dữ liệu gốc.

Sau bài này, người học có thể:

1. Chuyển yêu cầu SLO thành một **SLI có tử số, mẫu số, thời gian và population rõ ràng**.
2. Chọn histogram thay vì summary/quantile gauge; chọn ngưỡng `le="0.3"` để đo yêu cầu 300 ms bằng đơn vị giây.
3. Hiểu classic histogram: `_bucket{le="..."}` là **cumulative counter**, `_count` đếm mọi quan sát, `_sum` cộng giá trị quan sát.
4. Viết ứng dụng lab có `prometheus_client.Histogram`, labels có giới hạn, metric HTTP exporter và endpoint ghi quan sát tổng hợp.
5. Chạy Prometheus lab thu thập metric, kiểm `Content-Type`, `up`, scrape samples và label identity.
6. Tính **latency-only SLI**, **good-and-fast SLI**, và **latency của successful requests**; giải thích vì sao ba tỉ lệ khác nhau.
7. Dùng `rate()` trước `sum()` để giữ chính xác counter reset khi cộng nhiều replicas.
8. Kiểm chứng số học với một fixture 10 requests có kết quả đã biết và lặp lại fixture cho rolling window.
9. Tách đúng trạng thái **0 traffic**, **missing metrics**, **scrape down** và **SLI thực sự bằng 0**.
10. Tạo recording rules/alerting rule có minimum-volume gate, kiểm `promtool check rules` và `promtool test rules`.
11. Đưa ra biểu đồ Grafana: traffic, compliant fraction, error budget, P95 và target health.
12. Ước lượng series cardinality khi thêm bounds/labels; giữ label `route` là route template.
13. Hiểu lựa chọn **native histogram** và `histogram_fraction()` (ước lượng nếu ngưỡng không khớp bucket boundary).
14. Xử lý các lỗi thường gặp: sai đơn vị, dùng tổng bucket, thiếu `+Inf`, `rate(sum())`, bucket migration và mất labels.
15. Bàn giao một checklist nghiệm thu, bài tập có đáp án và tài liệu tham khảo.

**Giới hạn thực thi:** Toàn bộ filenames, endpoints, chương trình và command trong bài là hướng dẫn để người học chạy **trong lab riêng do mình kiểm soát**. Trong quá trình biên soạn bài này, không có script, exporter, Prometheus hay workload nào được chạy lên production. Ví dụ số học là giả định có chủ đích để kiểm chứng.

## 1. Đề bài và tiêu chí nghiệm thu

### 1.1. Bối cảnh Checkout API

Một dịch vụ `checkout` phục vụ route logic `/checkout`. Nhóm sản phẩm muốn đánh giá:

> Trong 30 ngày, ít nhất **99% các HTTP request hoàn thành** có thời lượng không quá **300 milliseconds**.

Chúng ta cần biết thêm: một request trả HTTP 500 nhưng hoàn thành trong 50 ms có được tính là đạt latency SLI không? Để không nhập nhằng, bài phân biệt hai chỉ số:

- **Latency-only SLI:** tỷ lệ *tất cả completed requests* có duration ≤ 300 ms, **kể cả request lỗi**.
- **Good-and-fast SLI:** tỷ lệ *tất cả completed requests* vừa có kết quả thành công (`result="ok"`), vừa có duration ≤ 300 ms.

Một chỉ số thứ ba, **success-only latency**, lấy population chỉ gồm successful requests, hữu ích để debug nhưng **có thể che error rate** nếu dùng nhầm làm SLO end-to-end.

### 1.2. Contract dữ liệu của đồ án

| Thuộc tính | Quy ước trong lab | Lý do |
|---|---|---|
| Service | `checkout` | Một ownership boundary |
| Route | `/checkout` | Route template hữu hạn |
| Latency unit | **seconds** | Prometheus dùng base unit |
| SLO threshold | 300 ms = **0.3 s** | Chọn bucket đúng 0.3 |
| Quan sát | Request hoàn thành | Không đếm in-flight/chưa xong |
| Error handling | Gắn `result="ok"` hoặc `result="error"` | Cắt được fast-success |
| Histogram family | `checkout_http_request_duration_seconds` | Quantity + unit trong tên |
| Counter đối chiếu | `checkout_http_requests_total` | Independent request count |
| Labels | `route`, `result` | Tập giá trị có giới hạn |
| Window để xem nhanh | `[5m]` | Rolling interval cho dashboard |
| Window của mục tiêu SLO | 30 ngày | Không đồng nhất với alert ngắn hạn |
| Target SLO | 0.99 = 99% | Tỷ lệ trong [0,1] |
| Zero traffic | Undefined/no observation | Không tự xem là pass hay fail |
| Missing scrape | Monitoring failure | Có alert riêng trên `up`/absence |

**Cần chốt thêm trước khi triển khai thực:** xử lý timeout, cancellations, client disconnect, long-running/streaming requests, retries, synthetic traffic và sampling. Đồ án quy ước **mỗi logical completed request được quan sát đúng một lần**; trong production phải xác định chỗ đo để không double count ở gateway và application.

### 1.3. Tiêu chí nghiệm thu có số

Sau khi đưa **10 sự kiện** của fixture vào một histogram mới:

- Tổng số quan sát `_count` là **10**.
- Bucket `le="0.3"` cộng các result là **7**.
- Tỷ lệ latency-only ≤300 ms là **7/10 = 0.70 = 70%**.
- Số request `result="ok"` trong bucket 0.3 là **5**, nên good-and-fast là **5/10 = 50%**.
- Chỉ có **7** request thành công, nên success-only latency là **5/7 ≈ 71.43%**.
- Bucket `le="+Inf"` bằng `_count=10`; buckets phải tăng theo `le`.
- Khi lặp fixture đều qua nhiều scrapes và xem rolling window đủ dữ liệu, PromQL phải xấp xỉ các tỷ lệ trên.
- Rule unit test phải dự đoán `0.70` và `0.50` từ series đầu vào; không cần Prometheus production.

Nghiệm thu cuối cần bằng chứng từ **cả 3 tầng**: (a) số học dữ liệu phát ra, (b) PromQL/rule tests, (c) Prometheus thực sự scrape được và hiển thị series.

### 1.4. Những gì không coi là bằng chứng đạt

- Chỉ thấy HTTP 200 trên `/metrics`.
- `up=1` nhưng histogram không xuất hiện hoặc labels sai.
- Một biểu đồ P95 giảm nhưng không có query đo tỷ lệ ≤300 ms.
- Tử số là `le="0.5"` vì không có bucket 0.3.
- Lấy trung bình phần trăm của từng Pod (không trọng số).
- Dùng `rate()` trên gauge latency mới nhất thay vì histogram counters.
- Lấy kết quả 70% của **fixture 10 requests** và coi đó là SLO 30 ngày của production.
- Xem 0 traffic là 100% compliant mà không ghi chính sách no-data.

## 2. Từ khái niệm bucket đến tỷ lệ đáp ứng ngưỡng

### 2.1. Classic histogram có cấu trúc gì?

Một classic histogram có base name `checkout_http_request_duration_seconds` và các time series:

~~~text
checkout_http_request_duration_seconds_bucket{route="/checkout",result="ok",le="0.1"} ...
checkout_http_request_duration_seconds_bucket{route="/checkout",result="ok",le="0.3"} ...
checkout_http_request_duration_seconds_bucket{route="/checkout",result="ok",le="+Inf"} ...
checkout_http_request_duration_seconds_sum{route="/checkout",result="ok"} ...
checkout_http_request_duration_seconds_count{route="/checkout",result="ok"} ...
~~~

`_bucket{le="T"}` ghi **số quan sát ≤T**, tích lũy kể từ lúc process/series bắt đầu. `_count` ghi tổng quan sát, `_sum` là tổng durations tính bằng seconds. Một thư viện client thông thường tự tạo bucket `+Inf`.

### 2.2. Bucket cumulative khác bucket rời nhau

Cho một tập 10 durations:

| Bound | Ý nghĩa | Số quan sát cộng dồn |
|---|---|---:|
| `le="0.05"` | ≤ 50 ms | 1 |
| `le="0.1"` | ≤ 100 ms | 2 |
| `le="0.2"` | ≤ 200 ms | 4 |
| `le="0.3"` | ≤ 300 ms | 7 |
| `le="0.5"` | ≤ 500 ms | 9 |
| `le="1.25"` | ≤ 1.25 s | 10 |
| `le="2.5"` | ≤ 2.5 s | 10 |
| `le="+Inf"` | Tất cả quan sát | 10 |

**Không cộng 1+2+4+7+9+10+10+10** để lấy tổng requests. Đó là đếm trùng cùng event ở nhiều ngưỡng. Muốn số observation nằm trong khoảng `(0.2,0.3]`, lấy **bucket 0.3 − bucket 0.2 = 7−4 = 3**. Ngưỡng upper bound là **inclusive**.

### 2.3. Công thức chính

Với các request hoàn thành trong cửa sổ `W`:

\[
\mathrm{LatencySLI}(T,W)
=
\frac{\#\{\text{completed requests có duration}\le T\ \text{trong }W\}}
     {\#\{\text{completed requests trong }W\}}.
\]

Với classic histogram có bucket đúng `T=0.3`:

\[
\mathrm{LatencySLI}(0.3,W)
=
\frac{\Delta\mathrm{bucket}_{le=0.3}(W)}
     {\Delta\mathrm{count}(W)}.
\]

Trong Prometheus, bucket/count là cumulative counters, nên dùng `rate(...[W])` hoặc `increase(...[W])` để tính **phần thay đổi trên cửa sổ**, không chia giá trị tích lũy suốt đời process nếu mục tiêu là 5 phút/30 ngày.

### 2.4. Vì sao chọn đúng bucket boundary?

Nếu histogram chỉ có bounds 0.2 và 0.5 giây, thì bạn biết:

~~~text
# 4 request <= 0.2 s
# 9 request <= 0.5 s
~~~

nhưng **không biết** bao nhiêu trong năm request còn lại nằm ≤0.3 s. Không thể khôi phục câu trả lời chính xác từ các counters đã gộp. `le="0.5"` cho upper bound của số đáp ứng 300 ms, còn `le="0.2"` cho lower bound; **không** được thay bằng `0.5` rồi gọi đó là “SLO ≤300ms”.

Đối với yêu cầu nhị phân cứng `≤300ms`, thiết kế classic histogram nên **bắt buộc có bucket `0.3`**. Đây là điểm quan trọng hơn việc có rất nhiều buckets theo cấp số nhân mà không có bucket sát SLO.

### 2.5. Cần phân biệt tỷ lệ dưới ngưỡng với P95/P99

- “99% request ≤300ms” là **tỷ lệ pass trên một ngưỡng**.
- “P99 latency = 300ms” là **ước lượng vị trí quantile**.
- `histogram_quantile(0.99, ...)` ước lượng P99 bằng nội suy bucket; nó không cho số chính xác ở một ngưỡng không khớp buckets.
- Ngược lại, `_bucket{le="0.3"} / _count` đo **chính xác cấu trúc bucket** tại 0.3 đối với các counters quan sát (khi không có data-quality issues), không phụ thuộc nội suy P99.

Cả hai có ích: trực tiếp dùng fraction under T để kiểm SLO, dùng quantiles để quan sát profile latency.

### 2.6. SLI có tính đúng request failures không?

Ba định nghĩa:

\[
\mathrm{LatencyOnly}=\frac{N_{\le 0.3}}{N_{\mathrm{all}}},
\qquad
\mathrm{GoodAndFast}=\frac{N_{\le 0.3,\ ok}}{N_{\mathrm{all}}},
\qquad
\mathrm{LatencyGivenOk}=\frac{N_{\le 0.3,\ ok}}{N_{\mathrm{ok}}}.
\]

Không gọi đồng loạt chúng là `latency_sli` nếu không ghi rõ population. Một server trả lỗi 500 trong 5ms có thể làm **LatencyOnly tăng** trong khi **GoodAndFast giảm**; phần mềm giám sát cần biết đó là outcome nào.

### 2.7. Ghi nhận request ở ranh giới nào?

- **Start:** Khi handler/gateway thực sự nhận request.
- **End:** Khi request hoàn thành (hoặc outcome kết thúc theo contract).
- **Duration:** Dùng **monotonic clock** để tránh wall-clock/NTP jumps.
- **Observation:** Một lần cho mỗi completed logical request.
- **Result:** Thành công/lỗi theo tiêu chí được duyệt, không tùy tiện coi `HTTP 3xx`/`4xx` là lỗi server nếu business rule khác.
- **Retries:** Nếu yêu cầu SLO về trải nghiệm người dùng, một user transaction có thể có retries; đo từng HTTP attempt không đồng nghĩa đo end-to-end transaction. Phải chọn rõ.

## 3. Thiết kế bộ số liệu mẫu có đáp án

### 3.1. Danh sách 10 requests

Một fixture có bảy successful requests và ba errors:

| # | Result | Duration (ms) | Duration (s) | ≤300ms? | Thành công và nhanh? |
|---:|---|---:|---:|---|---|
| 1 | ok | 80 | 0.08 | Có | Có |
| 2 | ok | 110 | 0.11 | Có | Có |
| 3 | ok | 180 | 0.18 | Có | Có |
| 4 | ok | 220 | 0.22 | Có | Có |
| 5 | ok | 260 | 0.26 | Có | Có |
| 6 | ok | 310 | 0.31 | Không | Không |
| 7 | ok | 450 | 0.45 | Không | Không |
| 8 | error | 50 | 0.05 | Có | Không |
| 9 | error | 280 | 0.28 | Có | Không |
| 10 | error | 1200 | 1.20 | Không | Không |

Tổng duration: `3.14 s`; mean: `3.14/10 = 0.314 s`. Nhưng **mean 314ms không trả lời** câu hỏi bao nhiêu request ≤300ms. Nhìn mean, median hoặc P95 đều không thay phép đếm ở một threshold.

### 3.2. Phân tích bucket theo result

| Bound | `ok` cumulative | `error` cumulative | Tổng |
|---|---:|---:|---:|
| ≤0.05 s | 0 | 1 | 1 |
| ≤0.1 s | 1 | 1 | 2 |
| ≤0.2 s | 3 | 1 | 4 |
| ≤0.3 s | 5 | 2 | 7 |
| ≤0.5 s | 7 | 2 | 9 |
| ≤1.25 s | 7 | 3 | 10 |
| ≤2.5 s | 7 | 3 | 10 |
| ≤+Inf | 7 | 3 | 10 |
| `_count` | 7 | 3 | 10 |
| `_sum` (s) | 1.61 | 1.53 | 3.14 |

Đây là **golden answer** của đồ án; người học sẽ đối chiếu với `/metrics` sau khi bơm fixture vào exporter lab.

### 3.3. Ba đáp án cần phân biệt

- **Latency-only:** `(5+2)/(7+3)=7/10=70%`.
- **Good-and-fast:** `5/(7+3)=5/10=50%`.
- **Latency conditional on success:** `5/7≈71.43%`.

Nếu muốn error rate, độc lập từ Counter/histogram result labels: `3/10=30%`. Không nhầm `70% latency-only` thành `70% “giao dịch thành công nhanh”`.

### 3.4. Cảnh báo fixture không phải rolling-window data tự động

Nếu cả 10 events được ghi **trước lần scrape đầu tiên**, Prometheus có thể chỉ thấy counters đã ở mức cuối và **không thấy quá trình tăng**. `rate(...[5m])` lúc đó có thể bằng 0 hoặc không đủ hai samples. Để query rolling-window đo 70%/50%, cần bơm **cùng phân bố nhiều lần giữa các chu kỳ scrape** hoặc dùng synthetic input series trong `promtool test rules`.

Vì vậy lab sẽ có hai bài kiểm chứng khác nhau:

1. **Raw fixture kiểm số học:** nhìn counters sau đúng 10 events.
2. **Streaming fixture kiểm PromQL:** lặp 10 events mỗi 30 giây trong môi trường lab, để `rate()` quan sát sự tăng ở nhiều scrapes.

Không thay đổi SLO 30 ngày thành 5 phút chỉ vì dễ demo; 5 phút là **cửa sổ kiểm chứng/quan sát**, còn 30 ngày là mục tiêu sản phẩm.

## 4. Chọn histogram schema và nhãn trước khi viết mã

### 4.1. Chọn bounds theo các quyết định cần trả lời

Dùng classic histogram với finite bucket upper bounds:

~~~text
0.05, 0.10, 0.20, 0.30, 0.50, 1.25, 2.50 seconds
~~~

Client library sẽ thêm `+Inf`. Bound `0.30` **không thể thiếu** nếu ta cần đếm chính xác request ≤300ms. Bound `0.05` giúp thấy request rất nhanh, `0.50` giúp phân tích độ trễ sau ngưỡng, `1.25` phản ánh long tail; chúng là lựa chọn lab, không phải bộ buckets tối ưu cho mọi workload.

Với workload nhiều bậc độ trễ (10ms tới 10s), cần benchmark/capacity budget và chọn nhiều bounds có ý nghĩa cho user-facing SLO, retry timeout và p95/p99. Một bộ bounds quá dày tốn series, còn quá thưa làm `histogram_quantile()` ước lượng kém. **Dày quanh SLO nhưng vẫn có coverage tail** là điểm khởi đầu hợp lý.

### 4.2. Vì sao duration luôn dùng seconds?

Trong Prometheus, duration và bucket boundary theo đơn vị cơ sở: `0.3` là **300 milliseconds**. Nếu ứng dụng đo 300ms nhưng gọi:

~~~python
duration_histogram.observe(300)
~~~

thì Prometheus hiểu là **300 seconds**, không phải 300 ms. Cách đúng khi nguồn cho milliseconds:

~~~python
duration_histogram.observe(duration_ms / 1000.0)
~~~

Đây là lỗi làm ratio gần 0% dù request thật nhanh. Tên `_duration_seconds` và HELP phải đi đôi với code thực, không chỉ đẹp về quy ước.

### 4.3. Label cardinality dự kiến

Chọn `route` là **route template**, `result` trong tập `ok|error`. Không dùng raw URL `/checkout/123?user_id=...`, email, token, request ID hoặc duration value làm nhãn. Duration là **giá trị quan sát**, không phải label.

Với 7 finite bounds, cộng `+Inf` thành 8 bucket series. Thêm `_sum`, `_count` thành **10 series mỗi bộ labels** (chưa kể implementation-specific `_created` hoặc metadata khác).

Ví dụ: `5 route templates × 2 outcomes × 10 series = 100 series/instance`. Với 20 instances, khoảng **2.000 series** cho family này (nếu mọi combination đều xuất hiện). Tăng result từ 2 giá trị hữu hạn lên `request_id` không giới hạn có thể tăng TSDB cardinality/churn nghiêm trọng.

### 4.4. Chọn nhãn outcome có ý nghĩa thống nhất

Trong lab, `result="ok"` là giao dịch thành công theo synthetic outcome, `result="error"` là thất bại. Trong production, phải định nghĩa relation với HTTP status:

- HTTP 500 có thể luôn là error.
- HTTP 400 có thể do input sai, nhưng SLI end-to-end có thể vẫn xem là “không successful” tùy business contract.
- HTTP 302 có thể là legitimate successful redirect.
- Timeout/client-cancel cần thống nhất cách đếm và đo.
- Instrumentation một lần duy nhất ở handler/gateway boundary đã chọn.

Đừng đổi semantics của `result="error"` giữa phiên bản ứng dụng mà vẫn dùng cùng metric family và recording rule.

### 4.5. Histogram vs Summary vs Native histogram

| Lựa chọn | Điểm mạnh | Giới hạn với đồ án |
|---|---|---|
| Classic Histogram | `_bucket{le="0.3"}` cho **exact bucket count** ở ngưỡng; cộng across instances được | Phải chọn boundaries trước, mỗi bound tăng series |
| Summary quantiles | Client-side P50/P90 có thể tiện quan sát | Không cộng quantile trực tiếp giữa instances, không có exact “≤300ms count” |
| Native Histogram | Composite histogram, merge linh hoạt, độ phân giải tốt với ít series hơn trong nhiều tình huống | `histogram_fraction()` thường **ước lượng** ở arbitrary threshold; support/version/encoding khác nhau |
| Counter `fast_total`/`all_total` riêng | Đo nhị phân trực tiếp ở đúng threshold | Không giữ distribution cho P95, nhiều threshold/analysis sẽ khó |
| Gauge “last_request_ms” | Dễ ghi | Không biểu diễn phân bố; không đo pass fraction |

Đồ án chọn classic histogram để kiểm chính xác một ngưỡng và học về cumulative buckets. Phần 14 sẽ thực hiện tư duy tương tự với native histogram.

## 5. Ứng dụng Python lab phát classic histogram

### 5.1. Điều kiện tiên quyết và cách bố trí tệp trong lab

Người học có thể tạo **thư mục lab riêng** với các file theo hướng dẫn, không phải trong module tài liệu đang được biên soạn:

~~~text
histogram-sli-lab/
  histogram_lab.py
  replay_fixture.py
  prometheus.yml
  sli-rules.yml       (tạo sau ở mục 10)
  sli-rules.test.yml  (tạo sau ở mục 11)
  prom-tsdb-lab/      (Prometheus tự tạo)
~~~

Cần Python 3, package `prometheus-client`, Prometheus và `promtool` tương thích. Chạy trên máy lab hoặc VM/namespace cô lập, có quyền lắng nghe các cổng 8000/8001/9090. Không bind exporter control endpoint ra Internet hoặc production network.

Cài Python client trong virtual environment của **người học**:

~~~bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install prometheus-client
~~~

Trên Windows PowerShell, activation có đường dẫn khác; có thể dùng `py -m venv .venv` rồi `.venv\Scripts\python.exe -m pip install prometheus-client`. Không cài package bằng quyền root/admin nếu không cần.

### 5.2. Nội dung `histogram_lab.py`

~~~python
import math
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from prometheus_client import CollectorRegistry, Counter, Histogram, start_http_server


REGISTRY = CollectorRegistry()

DURATION = Histogram(
    "checkout_http_request_duration_seconds",
    "Synthetic completed checkout request duration in seconds.",
    labelnames=("route", "result"),
    buckets=(0.05, 0.1, 0.2, 0.3, 0.5, 1.25, 2.5),
    registry=REGISTRY,
)

REQUESTS = Counter(
    "checkout_http_requests_total",
    "Synthetic completed checkout requests.",
    labelnames=("route", "result"),
    registry=REGISTRY,
)

ROUTE = "/checkout"
RESULTS = ("ok", "error")

# Tạo sẵn các label combinations hữu hạn để thấy counter=0
# ngay cả trước khi có events, không tạo dynamic user/request IDs.
for outcome in RESULTS:
    DURATION.labels(route=ROUTE, result=outcome)
    REQUESTS.labels(route=ROUTE, result=outcome)


class ControlHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path)
        if path.path != "/observe":
            self.send_error(404, "Use /observe?ms=100&result=ok")
            return

        params = parse_qs(path.query)
        try:
            ms = float(params["ms"][0])
            result = params["result"][0]
            if (
                not math.isfinite(ms)
                or not 0 <= ms <= 5000
                or result not in RESULTS
            ):
                raise ValueError("Invalid observation")
        except (KeyError, IndexError, ValueError):
            self.send_error(400, "Expected finite ms in [0,5000], result=ok|error")
            return

        # Đây là duration GIẢ LẬP, tính bằng milliseconds ở đầu vào.
        # Production phải đo wall-independent elapsed time
        # bằng monotonic clock quanh request lifecycle.
        duration_seconds = ms / 1000.0

        DURATION.labels(route=ROUTE, result=result).observe(duration_seconds)
        REQUESTS.labels(route=ROUTE, result=result).inc()

        # HTTP 200 chỉ nói việc ghi nhận event lab thành công.
        # Outcome mô phỏng "error" KHÔNG biến control API thành HTTP 500.
        payload = b"recorded\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


if __name__ == "__main__":
    # Server /metrics ở 127.0.0.1:8000 từ prometheus_client.
    start_http_server(8000, addr="127.0.0.1", registry=REGISTRY)

    # Endpoint ghi observation giả lập ở cổng riêng, chỉ localhost.
    ThreadingHTTPServer(
        ("127.0.0.1", 8001), ControlHandler
    ).serve_forever()
~~~

Code cố ý tách **metrics endpoint** khỏi **control endpoint**. Không dùng HTTP result của `/observe` để đánh giá success SLI; `result` trong query là giá trị mô phỏng đã được validate. Trong ứng dụng thật, hãy quan sát latency một lần ở middleware/handler bằng `time.perf_counter()` hoặc monotonic clock và xác định outcome từ response thực.

### 5.3. Chạy ứng dụng lab

Trong terminal A:

~~~bash
python histogram_lab.py
~~~

Sau đó trong terminal B, có thể thử một quan sát:

~~~bash
curl -fsS \
  'http://127.0.0.1:8001/observe?ms=100&result=ok'
~~~

Xem metrics:

~~~bash
curl -fsS 'http://127.0.0.1:8000/metrics'
~~~

Response text chứa families `checkout_http_request_duration_seconds_bucket`, `_sum`, `_count` và `checkout_http_requests_total`. Client có thể xuất thêm `_created`. Đó là metadata/series bổ sung của library, không phải một bucket latency.

**Sau phép thử 100ms này, registry không còn sạch.** Để kiểm fixture 10 events ở mục sau, hãy **khởi động lại process lab trước khi replay**, hoặc trừ baseline counters trước/sau; nếu không `_count` sẽ là 11 thay vì 10.

### 5.4. Vì sao không dùng một label `duration_ms`?

~~~text
# ANTI-PATTERN: Không làm!
checkout_http_request_duration_seconds_bucket{
  route="/checkout", duration_ms="83", le="0.3"
} 1
~~~

Một label chứa giá trị đo biến mỗi request thành series khác, làm mất ý nghĩa histogram aggregation, tăng cardinality và gây áp lực TSDB. Labels chỉ nên chứa dimensions **phân nhóm ổn định**, duration được ghi bằng `observe(float)`.

### 5.5. Sử dụng registry riêng có lợi gì?

`CollectorRegistry()` tách lab metrics khỏi process/Python runtime metrics mặc định, giúp Golden counts rõ ràng. Trong production có thể dùng default registry và thu process/GC metrics theo policy; số series, buckets và `_created` có thể khác giữa client library versions. Không hardcode tổng sample count của toàn endpoint như acceptance test duy nhất.

### 5.6. Kiểm tra Content-Type và định dạng

Một exporter được scrape cần trả HTTP 200 và Content-Type hợp lệ, chẳng hạn:

~~~http
Content-Type: text/plain; version=0.0.4; charset=utf-8
~~~

`prometheus_client.start_http_server` dùng serializer/library để tạo response. Trong Prometheus 3.x, header thiếu/unsupported có thể làm scrape fail dù body có vẻ hợp lệ; kiểm bằng GET `curl -i` khi debug, không chỉ grep metric name:

~~~bash
curl --include --silent --show-error \
  'http://127.0.0.1:8000/metrics'
~~~

Không gửi query/body của synthetic control endpoint vào production; nó chỉ phục vụ bài thực hành.

## 6. Sinh fixture 10 requests và đọc raw bucket counters

### 6.1. Nội dung `replay_fixture.py`

~~~python
from urllib.parse import urlencode
from urllib.request import urlopen

# Result, duration in milliseconds.
CASES = [
    ("ok", 80),
    ("ok", 110),
    ("ok", 180),
    ("ok", 220),
    ("ok", 260),
    ("ok", 310),
    ("ok", 450),
    ("error", 50),
    ("error", 280),
    ("error", 1200),
]

for result, ms in CASES:
    query = urlencode({"ms": ms, "result": result})
    url = "http://127.0.0.1:8001/observe?" + query
    with urlopen(url, timeout=3) as response:
        if response.status != 200:
            raise RuntimeError("Fixture event was not accepted")

print("Recorded 10 completed requests")
~~~

Chương trình gửi 10 lệnh tới **localhost lab**. Không liên quan production hay tạo HTTP traffic tới hệ thống người dùng. Mỗi lần chạy lại làm histogram counters tăng thêm 10 theo cùng phân bố.

### 6.2. Kiểm toán một lần replay

Khởi động lại `histogram_lab.py` để counters về zero, sau đó:

~~~bash
python replay_fixture.py
curl -fsS 'http://127.0.0.1:8000/metrics'
~~~

Kết quả được kỳ vọng theo labels:

~~~text
# Các dòng tiêu biểu, bỏ bớt buckets không cần
checkout_http_request_duration_seconds_bucket{le="0.3",result="ok",route="/checkout"} 5.0
checkout_http_request_duration_seconds_bucket{le="0.3",result="error",route="/checkout"} 2.0
checkout_http_request_duration_seconds_bucket{le="+Inf",result="ok",route="/checkout"} 7.0
checkout_http_request_duration_seconds_bucket{le="+Inf",result="error",route="/checkout"} 3.0
checkout_http_request_duration_seconds_count{result="ok",route="/checkout"} 7.0
checkout_http_request_duration_seconds_count{result="error",route="/checkout"} 3.0
checkout_http_request_duration_seconds_sum{result="ok",route="/checkout"} 1.61
checkout_http_request_duration_seconds_sum{result="error",route="/checkout"} 1.53
checkout_http_requests_total{result="ok",route="/checkout"} 7.0
checkout_http_requests_total{result="error",route="/checkout"} 3.0
~~~

**Chú ý:** Serializer có thể thay thứ tự labels, cách in float, thêm metadata, và sai số biểu diễn nhị phân float gần `1.61`/`1.53`. So giá trị với tolerance thay vì diff bytes cứng. `_bucket{le="+Inf"}` = `_count` theo mỗi label group là một bất biến quan trọng.

### 6.3. Tự tính kết quả bằng raw counters

| Công thức | Giá trị |
|---|---:|
| Tổng `_bucket{le="0.3"}` | 5 + 2 = **7** |
| Tổng `_count` | 7 + 3 = **10** |
| Latency-only ratio | 7/10 = **0.70** |
| `ok` và ≤0.3s | **5** |
| Good-and-fast ratio | 5/10 = **0.50** |
| Successful-only ratio | 5/7 ≈ **0.7143** |
| Error rate | 3/10 = **0.30** |
| Mean duration | (1.61+1.53)/10 = **0.314 s** |

Các tỷ lệ ở bảng **tính trên một batch fixture**, không phải PromQL rolling `[5m]`. Đây là bài kiểm chứng số học để phát hiện instrumentation unit sai, missing observations và bucket boundary không đúng.

### 6.4. Kiểm tra các bucket invariants

Cùng `route="/checkout",result="ok"` phải có:

~~~text
le=0.05: 0
le=0.10: 1
le=0.20: 3
le=0.30: 5
le=0.50: 7
le=1.25: 7
le=2.50: 7
le=+Inf: 7 = _count
~~~

Cùng result `error`:

~~~text
le=0.05: 1
le=0.10: 1
le=0.20: 1
le=0.30: 2
le=0.50: 2
le=1.25: 3
le=2.50: 3
le=+Inf: 3 = _count
~~~

Tất cả buckets **cumulative theo le**, không giảm khi upper bound tăng. Qua thời gian, trong cùng process, bucket counters và `_count` tăng hoặc giữ nguyên, trừ reset khi process restart. Không dùng `sum_over_time(_bucket)` thay `rate` để đo event rate.

### 6.5. Kiểm chứng fixture thất bại có chủ đích

Thử sửa code lab `observe(ms)` thay vì `observe(ms/1000)`; khi replay, bucket `le="0.3"` gần như luôn bằng 0, dù các durations nhập là 80–1200 ms. Đó là lỗi **đơn vị**, không phải PromQL.

Thử thay `0.3` trong bucket list bằng `0.35`; query `le="0.3"` không có series, còn `le="0.35"` đếm cả những durations từ 300–350 ms nếu có. Cần giữ **đúng 0.3** cho SLO 300ms.

Thử thêm label `request_id` vào histogram; cardinality tăng theo mỗi event. Đây là test thiết kế có chủ đích **trên giấy**, không khuyến nghị đưa unbounded labels vào lab có scrape retention dài.

## 7. Cấu hình Prometheus lab và xác nhận đường scrape

### 7.1. Cấu hình `prometheus.yml` tối thiểu

Trong thư mục lab, tạo:

~~~yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: checkout-lab
    metrics_path: /metrics
    static_configs:
      - targets:
          - "127.0.0.1:8000"
~~~

Đây là config **cho Prometheus chạy cùng máy với `histogram_lab.py`**. Nếu Prometheus nằm trong Docker container/Pod khác, `127.0.0.1` sẽ chỉ container/Pod **của Prometheus**, không phải Python exporter. Khi đó phải dùng địa chỉ/service DNS có thể route được từ network context của Prometheus và giữ endpoint control ở lab an toàn.

### 7.2. Validate cấu hình

~~~bash
promtool check config prometheus.yml
~~~

Lệnh kiểm cú pháp/config references; nó **không** xác nhận exporter đã trả đúng buckets hoặc scraper kết nối thành công. Để kiểm runtime cần chạy Prometheus và xem Targets/PromQL.

### 7.3. Chạy Prometheus lab

Trên máy lab có binary Prometheus:

~~~bash
prometheus \
  --config.file=prometheus.yml \
  --storage.tsdb.path=./prom-tsdb-lab \
  --web.listen-address=127.0.0.1:9090
~~~

Port `9090` được bind localhost. Không dùng file TSDB của Prometheus production và không xóa volume/TSDB thật để reset lab. Khi cần bài kiểm chứng raw fixture mới, có thể **chỉ restart Python exporter lab**, còn Prometheus giữ dữ liệu historical, nên query có thể quan sát resets; để test hoàn toàn isolated thì dùng Prometheus lab directory mới có owner/permissions rõ ràng.

### 7.4. Kiểm target thực sự được scrape

Truy cập giao diện `http://127.0.0.1:9090/targets` hoặc HTTP API:

~~~bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

Kiểm `health="up"`, `lastError=""`, `scrapeUrl` trỏ `127.0.0.1:8000/metrics` và `lastScrape` mới. Target không xuất hiện có thể là `scrape_configs`/network issue, không phải lỗi histogram.

### 7.5. Kiểm self-metrics scrape

~~~promql
up{job="checkout-lab"}
~~~

~~~promql
scrape_samples_scraped{job="checkout-lab"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-lab"}
~~~

~~~promql
scrape_duration_seconds{job="checkout-lab"}
~~~

`up=1` là dấu hiệu scrape thành công, **không chứng minh** SLI histogram có đúng 10 events hoặc labels đúng. `up=0` gợi ý HTTP/Content-Type/parser/timeout/limits. Một target bị drop trong discovery có thể **không có `up`** để query; xem Targets/Service Discovery.

### 7.6. Kiểm count/bucket sau scrape

~~~promql
checkout_http_request_duration_seconds_count{job="checkout-lab"}
~~~

~~~promql
checkout_http_request_duration_seconds_bucket{
  job="checkout-lab",
  le="0.3"
}
~~~

~~~promql
checkout_http_requests_total{job="checkout-lab"}
~~~

So label sets với `/metrics`; Prometheus tự thêm `job`/`instance` khi scrape, ngoài `route`/`result` do Python xuất. Không đổi `honor_labels` hoặc drop `instance` nếu chưa hiểu target identity.

### 7.7. Lặp fixture để tính rolling rate

Sau khi đã kiểm raw counts, hãy để Python exporter chạy và ở terminal dành riêng cho **lab**:

~~~bash
while true; do
  python replay_fixture.py
  sleep 30
done
~~~

Mỗi 30 giây có 10 sự kiện trong cùng phân bố (7 nhanh, 5 ok-nhanh). Prometheus scrape mỗi 5 giây nên `rate(...[5m])` có nhiều điểm counter tăng. Hãy dừng vòng lặp bằng `Ctrl+C` khi hoàn thành.

**Không chạy loop trên production endpoint.** Nếu vòng lặp dừng, counters đứng yên; trong cửa sổ 5 phút sau đó rate giảm dần về 0 và tỷ lệ cuối cùng có thể thành `0/0=NaN` hoặc mất series theo lookback. Đó không phải bằng chứng histogram sai.

### 7.8. Expected behavior theo giai đoạn

| Giai đoạn | Raw histogram | `rate(...[5m])` / SLI |
|---|---|---|
| Vừa khởi động, chưa observe | Counters = 0 do pre-init | Có thể no data/NaN; traffic=0 |
| Bơm 10 events một lần | Bucket 0.3=7, count=10 | Chưa chắc có đủ samples/đang ở 0 |
| Replay mỗi 30s vài phút | Counters tăng đều | Ratio dần ≈0.70 và ≈0.50 |
| Dừng replay, exporter còn chạy | Counters giữ nguyên | Rate giảm về 0, ratio undefined |
| Restart exporter | Counter reset về 0 | `rate()` xử lý reset nếu đủ samples |
| Exporter DOWN | `/metrics` không scrape được | `up=0` và eventually missing/stale series |

Không assert chính xác từng pixel biểu đồ trong một giây; Prometheus scrape không đồng bộ hoàn toàn với lúc batch fixture gửi 10 events.

## 8. PromQL đo tỷ lệ đáp ứng ngưỡng đúng

### 8.1. Trước tiên: kiểm tử số và mẫu số tách rời

Tử số của **latency-only**:

~~~promql
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_bucket{
      job="checkout-lab", le="0.3"
    }[5m]
  )
)
~~~

Mẫu số:

~~~promql
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m]
  )
)
~~~

Tử số có đơn vị **requests/second ở hoặc dưới 0.3s**, mẫu số là **all observed requests/second**. Khi replay ổn định 10 events/30s, kỳ vọng tử số gần 14/min và mẫu số 20/min. Giá trị rate hiển thị theo **/second**, nên tương ứng gần `0.2333` và `0.3333`.

### 8.2. Latency-only SLI

~~~promql
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_bucket{
      job="checkout-lab", le="0.3"
    }[5m]
  )
)
/
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m]
  )
)
~~~

Kết quả lab kỳ vọng gần **0.70**. Cả hai vế đều gom theo `route`, do vậy nhãn `result`, `instance` được cộng lại. Tên metric `_bucket` có `le` nhưng selector đã chọn một bound `le="0.3"`; không cần giữ `le` trong output.

### 8.3. Good-and-fast SLI: thành công và dưới ngưỡng

~~~promql
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_bucket{
      job="checkout-lab",
      result="ok",
      le="0.3"
    }[5m]
  )
)
/
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m]
  )
)
~~~

Kết quả lab kỳ vọng **0.50**. Tử số chỉ đếm `ok` và ≤0.3s; mẫu số gồm mọi `ok` và `error`. Đây là SLI tổng hợp thành công+latency nếu business contract quyết định mọi errors đều “not good”.

**Không** lọc `result="ok"` ở mẫu số nếu mục tiêu là good requests trong **tất cả attempts**. Nếu lọc cả hai vế, đó là SLI *conditioned on success*, khác nghĩa.

### 8.4. Latency trong nhóm successful requests

~~~promql
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_bucket{
      job="checkout-lab",
      result="ok",
      le="0.3"
    }[5m]
  )
)
/
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_count{
      job="checkout-lab",
      result="ok"
    }[5m]
  )
)
~~~

Kết quả lab kỳ vọng **5/7 ≈ 0.7143**. Nó giúp debug performance khi loại các errors, nhưng nếu error rate là 80%, chỉ xem chỉ số này có thể đưa ra kết luận giả rằng service khỏe.

### 8.5. Tỷ lệ requests bị chậm

Trong population có lưu lượng hợp lệ:

~~~promql
1 -
(
  sum by (route) (
    rate(checkout_http_request_duration_seconds_bucket{
      job="checkout-lab",le="0.3"
    }[5m])
  )
  /
  sum by (route) (
    rate(checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m])
  )
)
~~~

Dự kiến **0.30** (=30% slow). Đây là fraction >300ms **với giả định histogram chứa mọi completed requests**, không phải `error_rate`. Một error có thể nhanh và một success có thể chậm.

### 8.6. Tỷ lệ errors độc lập từ Counter

~~~promql
sum by (route) (
  rate(checkout_http_requests_total{
    job="checkout-lab",result="error"
  }[5m])
)
/
sum by (route) (
  rate(checkout_http_requests_total{
    job="checkout-lab"
  }[5m])
)
~~~

Dự kiến **3/10=0.30**. So Counter requests với histogram `_count` là một **invariant quan trọng**: nếu mỗi request được observe và increment đúng một lần, tổng rates của hai họ phải khớp gần nhau (sau điều chỉnh scrape timing).

### 8.7. P95 để quan sát, không thay exact threshold fraction

~~~promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(
      checkout_http_request_duration_seconds_bucket{
        job="checkout-lab"
      }[5m]
    )
  )
)
~~~

Classic histogram quantile **cần giữ label `le`** trong aggregation. Hàm ước lượng vị trí P95 bằng phân bố buckets; không phải phép đếm trực tiếp số requests ≤300ms. Nếu bucket boundaries thưa, P95 có sai số đáng kể nhưng SLI fraction ở đúng `0.3` vẫn là phép đếm chính xác theo cấu trúc histogram.

### 8.8. Average latency từ `_sum/_count`

Vì duration không âm trong lab:

~~~promql
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_sum{
      job="checkout-lab"
    }[5m]
  )
)
/
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m]
  )
)
~~~

Dự kiến **0.314 s** khi fixture được lặp đều. Mean không đại diện cho percent compliant. Với classic histogram chứa observations âm, `_sum` có thể giảm dù count tăng; `rate(_sum)` cần thận trọng. Durations không có giá trị âm theo contract của bài.

### 8.9. Tỷ lệ dưới ngưỡng cho tất cả routes

Nếu có thêm nhiều route templates hữu hạn, bỏ `by(route)`:

~~~promql
sum(
  rate(
    checkout_http_request_duration_seconds_bucket{
      job="checkout-lab",le="0.3"
    }[5m]
  )
)
/
sum(
  rate(
    checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m]
  )
)
~~~

Đây là **traffic-weighted fraction** cho toàn bộ population, không phải trung bình không trọng số của các route/Pod fractions. Nếu route `/checkout` được 10 request nhưng `/status` được 100.000 request, cái sau sẽ chi phối overall SLI. Tùy SLO, có thể loại health checks, internal admin routes khỏi population hoặc tạo SLO riêng; phải định nghĩa trước.

### 8.10. Vì sao `rate()` phải nằm trước `sum()`?

Đúng:

~~~promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_count[5m])
)
~~~

Sai khi có nhiều replicas và counter resets:

~~~promql
rate(
  (
    sum by (route) (
      checkout_http_request_duration_seconds_count
    )
  )[5m:]
)
~~~

Ví dụ thứ hai biến instant-vector aggregation thành subquery rồi rate tổng counters. Khi một replica restart, sum có thể giảm hoặc chỉ dao động nhỏ tùy traffic của replicas khác, gây reset detection sai. **Rate từng series riêng**, sau đó sum; nguyên tắc này áp dụng cả `_bucket` và `_count`.

## 9. Đọc kết quả đúng theo thời gian, traffic và missing data

### 9.1. Một batch nhỏ không tự cho SLI 5 phút

Nếu bơm 10 events trước **lần scrape đầu tiên**, Prometheus không thấy counter tăng từ 0 lên 10 trong một cặp samples; `rate(...[5m])` có thể bằng 0 hoặc rỗng. Để kiểm số liệu raw batch, đọc `/metrics` trước và sau hoặc dùng expected fixture. Để kiểm PromQL rate, replay xuyên qua **nhiều chu kỳ scrape**.

### 9.2. `rate()` là tốc độ trung bình mỗi giây

`rate(counter[5m])` ước tính tốc độ tăng mỗi giây, có xử lý resets và extrapolation ở hai đầu window. Khi muốn tổng events gần đúng trong 30 phút:

~~~promql
sum by (route) (
  increase(checkout_http_request_duration_seconds_count{
    job="checkout-lab"
  }[30m])
)
~~~

`increase()` ngoại suy theo window nên có thể cho kết quả không nguyên dù sự kiện thực đếm số nguyên. Để test **chính xác một batch 10 events**, dùng raw counter deltas hoặc fixture script; để test streaming SLI, dùng ratio từ `rate`.

### 9.3. Zero traffic không phải 0% compliant

Nếu `_count` không tăng, denominator `rate` là 0, numerator là 0:

\[
\frac{0}{0}=\mathrm{NaN}\quad(\text{undefined}).
\]

Nếu target chưa scrape hoặc series stale, kết quả có thể **không có series**. Không dùng `or vector(0)` vô điều kiện để coi idle “0% pass”, cũng không coi idle “100% pass”. Xử lý no-traffic và mất telemetry bằng policy/alert riêng.

### 9.4. Lọc SLI khi denominator dương

~~~promql
(
  sum by (route) (
    rate(checkout_http_request_duration_seconds_bucket{
      job="checkout-lab",le="0.3"
    }[5m])
  )
  /
  sum by (route) (
    rate(checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m])
  )
)
and on (route)
(
  sum by (route) (
    rate(checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m])
  ) > 0
)
~~~

Biểu thức loại groups có denominator=0, **không tự chứng minh** exporter đã healthy. Vẫn phải kiểm `up`/expected target inventory và số families tồn tại. Việc thiếu numerator cho kết quả rỗng, không được tự chuyển thành 0 vì có thể do exporter không xuất metric.

### 9.5. Gate theo sample volume

Khi traffic thấp, 1/2 request chậm làm SLI =50% nhưng chưa đủ để kết luận hệ thống bị sự cố trên diện rộng. Một cảnh báo demo có thể yêu cầu ít nhất 50 requests trong 5 phút:

~~~promql
(
  sum by (route) (
    rate(checkout_http_request_duration_seconds_bucket{
      job="checkout-lab",le="0.3"
    }[5m])
  )
  /
  sum by (route) (
    rate(checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m])
  )
  < 0.99
)
and on (route)
(
  sum by (route) (
    increase(checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m])
  ) >= 50
)
~~~

Ngưỡng 50 chỉ là **minh họa**. Lựa chọn production cần dựa traffic/SLO/error-budget. Một SLO 30 ngày không được đánh giá chỉ bằng tỷ lệ tức thời 5 phút; alert production nên cân nhắc multi-window burn rate và độ ổn định số mẫu.

### 9.6. Alert thiếu dữ liệu độc lập

~~~promql
up{job="checkout-lab"} == 0
~~~

Một target bị drop trong discovery có thể không có `up` series. Kết hợp expected target count hoặc `absent(up{job="checkout-lab"})` khi phù hợp với topology; PromQL absence không thay review `activeTargets`/Service Discovery.

Một dashboard nên tách **chất lượng service** khỏi **chất lượng observability**: “SLI = NaN/no data” khác “SLI =0 vì mọi request chậm”.

### 9.7. Các cửa sổ có mục tiêu khác nhau

| Window | Dùng cho | Hạn chế |
|---|---|---|
| 5m | Debug và alert demo | Dễ nhiễu nếu ít traffic |
| 1h | Vận hành theo ca | Có thể che outage ngắn |
| 30d | Mục tiêu SLO trong đề | Đòi retention/data completeness |
| 1m | Debug nếu scrape rất ngắn | Dễ thiếu samples/window |

**Không** lấy trung bình không trọng số của từng ratio 5 phút để tính SLO 30 ngày; windows có lưu lượng khác nhau. Phải cộng **numerator** và **denominator** theo traffic và lấy tỷ lệ sau cùng.

### 9.8. Biểu thức SLO 30 ngày

~~~promql
sum by (route) (
  increase(checkout_http_request_duration_seconds_bucket{
    job="checkout-lab",le="0.3"
  }[30d])
)
/
sum by (route) (
  increase(checkout_http_request_duration_seconds_count{
    job="checkout-lab"
  }[30d])
)
~~~

Trên hệ thống lớn, query 30d có thể tốn tài nguyên và phải có retention/backends phù hợp. Có thể dùng recording rules lưu các thành phần đã tổng hợp trong các mốc thời gian, nhưng **không trung bình rates/ratios không đúng trọng số** và không tính SLO dài ngày bằng cách lặp một tỷ lệ 5m.

### 9.9. SLI có thể đúng toán nhưng population thiếu

Nếu code chỉ observe `result="ok"` và bỏ lỗi 500, tỷ lệ latency-only có thể rất đẹp dù khách hàng thấy thất bại. Đối chiếu counter độc lập `checkout_http_requests_total` với tổng histogram `_count`. Nếu cả hai cùng bỏ các requests, chúng vẫn có thể khớp nhau: nên dùng synthetic requests có count biết trước và một nguồn độc lập như gateway accounting/logs với quyền phù hợp.

## 10. Tạo recording rules và alerting rule cho dự án

### 10.1. Khi nào cần recording rule?

Truy vấn ratio phải tính nhiều `rate()`/`sum()` trên các bucket series; Grafana cập nhật liên tục và nhiều teams query có thể tạo tải không cần thiết. Recording rules tính trước các SLI thành series mới, giúp dashboard dùng một query đơn giản, và là nơi quản lý **định nghĩa SLI có owner**.

Nhưng recording rule sai label group sẽ ghi dữ liệu sai vào TSDB ở mỗi chu kỳ. Cần versioned rule contract, tests và migration policy.

### 10.2. File `sli-rules.yml` đầy đủ trong lab

~~~yaml
groups:
  - name: checkout-histogram-sli
    interval: 1m
    rules:
      - record: checkout:latency_le_300ms:ratio5m
        expr: |
          (
            sum by (route) (
              rate(checkout_http_request_duration_seconds_bucket{
                job="checkout-lab",le="0.3"
              }[5m])
            )
            /
            sum by (route) (
              rate(checkout_http_request_duration_seconds_count{
                job="checkout-lab"
              }[5m])
            )
          )
          and on (route)
          (
            sum by (route) (
              rate(checkout_http_request_duration_seconds_count{
                job="checkout-lab"
              }[5m])
            ) > 0
          )

      - record: checkout:good_fast_le_300ms:ratio5m
        expr: |
          (
            sum by (route) (
              rate(checkout_http_request_duration_seconds_bucket{
                job="checkout-lab",result="ok",le="0.3"
              }[5m])
            )
            /
            sum by (route) (
              rate(checkout_http_request_duration_seconds_count{
                job="checkout-lab"
              }[5m])
            )
          )
          and on (route)
          (
            sum by (route) (
              rate(checkout_http_request_duration_seconds_count{
                job="checkout-lab"
              }[5m])
            ) > 0
          )

      - record: checkout:completed_requests:rate5m
        expr: |
          sum by (route) (
            rate(checkout_http_request_duration_seconds_count{
              job="checkout-lab"
            }[5m])
          )

      - alert: CheckoutLatencySLIBelowTarget
        expr: |
          (checkout:latency_le_300ms:ratio5m < 0.99)
          and on (route)
          (
            sum by (route) (
              increase(checkout_http_request_duration_seconds_count{
                job="checkout-lab"
              }[5m])
            ) >= 50
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Checkout latency fraction below 99 percent"
          description: "At least 50 requests; latency SLI below target."
~~~

**Lưu ý:** `CheckoutLatencySLIBelowTarget` là alert **đơn giản để học**, không phải chính sách paging SLO hoàn chỉnh. Nó không thay alert `up==0`, target absence, zero traffic hoặc multi-window error-budget burn rate. Tên recording rule có colon hợp lệ theo convention; giá trị ratio nằm trong khoảng [0,1] khi dữ liệu/denominator đúng, không phải 0–100.

### 10.3. Thêm rule file vào `prometheus.yml`

Thêm ở top level:

~~~yaml
rule_files:
  - sli-rules.yml
~~~

Sau đó kiểm:

~~~bash
promtool check rules sli-rules.yml
promtool check config prometheus.yml
~~~

Nếu Prometheus lab đã chạy, dùng **SIGHUP hoặc restart riêng Prometheus lab** theo môi trường. Endpoint `/-/reload` chỉ hoạt động khi bật lifecycle API và phải được bảo vệ; bài lab không cần mở một management endpoint public. Sau reload, kiểm `/api/v1/rules` và `prometheus_config_last_reload_successful` theo version.

### 10.4. Đọc series đã ghi

~~~promql
checkout:latency_le_300ms:ratio5m{route="/checkout"}
~~~

~~~promql
checkout:good_fast_le_300ms:ratio5m{route="/checkout"}
~~~

~~~promql
checkout:completed_requests:rate5m{route="/checkout"}
~~~

Sau vài chu kỳ đánh giá, khi replay ổn định, ba kết quả dự kiến lần lượt xấp xỉ `0.70`, `0.50` và `0.3333 requests/s`. Nếu rule trả rỗng ở phút đầu, kiểm cửa sổ 5m có đủ scrapes/traffic chưa.

### 10.5. Tại sao không ghi sẵn “slo_pass = 1/0”?

Một series `(ratio >= 0.99)` chỉ cho **Boolean comparison** nếu dùng `bool`, nhưng đánh mất mức độ vi phạm và có thể nhầm “không dữ liệu” thành pass. Recording **ratio gốc** giúp tính error budget, canary và thống kê; alert logic định nghĩa threshold, duration và minimum volume riêng.

### 10.6. Error budget minh họa

SLO 99% dưới ngưỡng cho phép **1% chậm** trên population của mục tiêu. Với 10.000 requests, ngân sách lý thuyết cho phép tối đa 100 requests chậm. Nếu tỷ lệ latency-only là 70%, có 3.000 chậm, tức dùng **30 lần** lượng lỗi cho phép trên cùng số requests.

\[
\mathrm{BurnFactor}
=
\frac{1-\mathrm{SLI}}{1-\mathrm{SLO}}
=
\frac{1-0.70}{1-0.99}
=30.
\]

Tương tự, nếu SLO đặt trên **good-and-fast** với SLI=0.50 thì burn factor là 50, không phải 30. Đây là cách định lượng mức độ vi phạm, không phải lịch alert production mặc định; còn phải chọn time windows, minimum volume và incident policy.

## 11. Kiểm thử recording rules bằng `promtool test rules`

### 11.1. Tại sao cần test rule mà không phụ thuộc Prometheus lab?

`promtool test rules` cho phép mô phỏng các counter series theo bước thời gian và kiểm biểu thức recording/alerting. Nó giúp bắt lỗi chọn nhãn `le` sai, quên cộng `result`, mẫu số dùng `result="ok"` sai, hoặc chia nhầm percent. Test chạy trên **dữ liệu kiểm soát**, không cần khởi động ứng dụng HTTP, nhưng không thay integration test /metrics và actual scrape.

### 11.2. Tạo `sli-rules.test.yml`

~~~yaml
rule_files:
  - sli-rules.yml

evaluation_interval: 1m
fuzzy_compare: true

tests:
  - name: deterministic-histogram-70-percent
    interval: 1m
    input_series:
      - series: 'checkout_http_request_duration_seconds_bucket{job="checkout-lab",route="/checkout",result="ok",le="0.3"}'
        values: '0+5x10'
      - series: 'checkout_http_request_duration_seconds_bucket{job="checkout-lab",route="/checkout",result="error",le="0.3"}'
        values: '0+2x10'
      - series: 'checkout_http_request_duration_seconds_bucket{job="checkout-lab",route="/checkout",result="ok",le="+Inf"}'
        values: '0+7x10'
      - series: 'checkout_http_request_duration_seconds_bucket{job="checkout-lab",route="/checkout",result="error",le="+Inf"}'
        values: '0+3x10'
      - series: 'checkout_http_request_duration_seconds_count{job="checkout-lab",route="/checkout",result="ok"}'
        values: '0+7x10'
      - series: 'checkout_http_request_duration_seconds_count{job="checkout-lab",route="/checkout",result="error"}'
        values: '0+3x10'

    promql_expr_test:
      - expr: 'checkout:latency_le_300ms:ratio5m'
        eval_time: 10m
        exp_samples:
          - labels: 'checkout:latency_le_300ms:ratio5m{route="/checkout"}'
            value: 0.7

      - expr: 'checkout:good_fast_le_300ms:ratio5m'
        eval_time: 10m
        exp_samples:
          - labels: 'checkout:good_fast_le_300ms:ratio5m{route="/checkout"}'
            value: 0.5

      - expr: 'checkout:completed_requests:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'checkout:completed_requests:rate5m{route="/checkout"}'
            value: 0.16666666666666666
~~~

**Đọc fixtures:** `0+5x10` là 11 samples, bắt đầu 0 rồi tăng 5 mỗi phút trong 10 phút. `_bucket le=0.3` tăng 5 ok +2 errors mỗi phút, còn `_count` tăng 7 ok +3 errors mỗi phút. Do đó `rate(_bucket)/rate(_count)=7/10=0.7`; good-and-fast =5/10=0.5. Completed requests rate tổng là `10/60 = 1/6 requests/s`, **khác** với replay lab 10 events/30s (=1/3 requests/s). Đây là cố ý: cùng tỷ lệ ở hai workloads có tốc độ khác nhau.

`fuzzy_compare: true` bỏ qua sai lệch cực nhỏ ở bit cuối của float; không cho phép dung sai lớn hay sửa sai 0.5 thành 0.7.

### 11.3. Chạy bộ kiểm thử

~~~bash
promtool check rules sli-rules.yml
promtool test rules sli-rules.test.yml
~~~

Hai lệnh này được mô tả để người học chạy trong lab/CI, **không được thực thi trong phiên biên soạn Markdown này**. Nếu test không PASS, kiểm chính xác label sets, sample time intervals, rule group interval và Prometheus/promtool version. Không sửa expected value theo output lỗi nếu chưa chứng minh phép tính đúng.

### 11.4. Negative tests hữu ích

Thêm fixtures để bắt những lỗi có chủ đích:

- **Sai ngưỡng:** không có series `le="0.3"`, chỉ `le="0.5"`; query bắt buộc phải báo missing/incompatible, không tự thay threshold.
- **Mẫu số lọc ok:** expected good-and-fast 0.50 phải FAIL nếu expression trả 5/7≈0.7143.
- **Thiếu result=error:** nếu exporter không observe error, cross-check tổng histogram/count với counter requests phải FAIL.
- **Counter reset:** thêm một instance restart; kỳ vọng rate-then-sum vẫn hợp lý.
- **Idle:** counters không tăng; rule SLI với denominator gate không emit “0%” giả.
- **Missing bucket:** tử số không có; query không được âm thầm coerce thành perfect compliance.
- **Không đủ volume:** alert demo không fire khi cửa sổ chỉ có vài requests.
- **Không đồng nhất labels:** numerator có label `route` nhưng denominator không, dẫn đến no match.

### 11.5. Một lỗi thường gặp trong test fixtures

Nếu input series ghi:

~~~yaml
values: '5x10'
~~~

thì cả 11 samples đều có value 5, tức counter **không tăng** và `rate=0`. Muốn mô phỏng **5 events mỗi phút**, dùng `0+5x10`. Tương tự, `rate` cần ít nhất hai samples trong range; test tại `eval_time: 0m` không có đủ data để kiểm 5m rate.

### 11.6. Giới hạn của unit tests

Promtool rule tests không tự kết nối HTTP exporter, không đọc `Content-Type`, không xác minh app đo đúng clock/seconds, và không thấy labels bị `metric_relabel_configs` drop trong môi trường thật. Do đó vẫn cần **trước/ sau scrape integration** với 10 events raw và replay, cùng CI checks trên instrumentation.

## 12. Dashboard Grafana: đọc SLI đúng thay vì chỉ nhìn màu xanh

### 12.1. Bố cục dashboard đề xuất

Một dashboard production nên tách **service health**, **SLI quality** và **telemetry reliability**. Với lab:

| Panel | Query / nguồn | Unit | Ý nghĩa |
|---|---|---|---|
| Traffic | `checkout:completed_requests:rate5m` | req/s | Denominator của SLI |
| Latency compliance ≤300ms | `checkout:latency_le_300ms:ratio5m` | Percent (0.0–1.0) | Tỷ lệ tất cả completed requests nhanh |
| Good-and-fast fraction | `checkout:good_fast_le_300ms:ratio5m` | Percent (0.0–1.0) | Thành công và nhanh / tất cả |
| P95 | `histogram_quantile(0.95,...)` | seconds → display ms | Tail latency, có nội suy |
| Error fraction | `sum(rate(requests_total{result="error"}))/sum(rate(requests_total))` | Percent (0.0–1.0) | Availability-like signal |
| SLO threshold | Constant 0.99/alert threshold | Ratio/percent | Đường chuẩn 99% |
| Scrape health | `up{job="checkout-lab"}` | 0/1 | Target có được scrape? |
| Scrape sample counts | `scrape_samples_scraped` | samples | Nhận diện sudden drop |
| Histogram invariants | `_bucket{le="+Inf"}` vs `_count` | requests/s | Kiểm cấu trúc |
| Event completeness | `rate(_count)` vs `rate(requests_total)` | req/s | Kiểm double-count/missing |

### 12.2. Không nhân 100 hai lần

PromQL ratio `0.70` nghĩa là **70%**. Trong Grafana nếu chọn unit `Percent (0.0–1.0)` thì panel tự nhân 100 để hiển thị. Nếu expression đã là `100 * ratio`, phải dùng unit `Percent (0–100)`, tránh hiển thị `7000%`.

Tương tự đường target SLO ở dữ liệu ratio là `0.99`, không phải `99`. Tooltip/legend phải ghi window `5m` và route; không gọi 5m ratio là kết quả toàn bộ 30 ngày.

### 12.3. Hiển thị idle và monitoring down rõ ràng

Không cấu hình panel `Null as zero` để mọi khoảng trống biến thành 0% compliant. Ít nhất:

- Panel ratio có thể hiển thị **No data / Undefined** khi 0 traffic.
- Panel traffic hiển thị 0 req/s cho trường hợp exporter healthy nhưng không có observations.
- Panel target health có `up=1`, `up=0` hoặc missing target.
- Alert thiếu metrics/exporter chạy độc lập với alert latency.
- Annotation đánh dấu deploy/restart/bucket schema changes.

Một “đường ratio không có mẫu” không nên là màu xanh vì không có evidence request nào đạt.

### 12.4. Hiển thị SLO và error budget

Với target 99%, error budget fraction của latency-only là `0.01`. Một dashboard dài hạn có thể hiển thị:

\[
\mathrm{BudgetConsumedFraction}
=
\frac{N_{\mathrm{all}}-N_{\le 0.3}}
     {(1-0.99)\,N_{\mathrm{all}}}.
\]

Chỉ tính khi có denominator dương và data completeness đủ. Với fixture 10 events, có 3 slow, allowance chỉ 0.1 event theo tỷ lệ, nên `3/0.1 = 30`; trên batch nhỏ đây chỉ là **minh họa toán học**, không dùng làm quyết định paging.

### 12.5. Chọn aggregation grouping đúng mục tiêu

Một dashboard có thể hiển thị:

- `by(route)`: route nào chậm?
- `by(service,route)`: nhiều services cùng tên route.
- `by(cluster,service,route)`: phân chia theo cluster trong remote backend.
- `sum(...)` across all routes: traffic-weighted overall SLI.

Cảnh báo: `external_labels` thường được áp vào dữ liệu khi gửi đi remote/alerts, **không tự luôn có trong local TSDB PromQL**. Đừng thêm `by(cluster)` trên query local nếu các series không có label đó; xác minh data source.

### 12.6. Dashboard không thể tự sửa cardinality

Việc Grafana chọn `sum without(pod)` chỉ giảm số series đầu ra của query, **không xóa series TSDB đã ingest**. Phải xử lý label cardinality ở instrumentation/metric relabeling (cẩn trọng collisions) hoặc chia module, không trông chờ dashboard aggregation.

## 13. Nhiều replicas: phép tính đúng và sai khác nhau ra sao?

### 13.1. Vì sao phải tính tỷ lệ của tổng, không trung bình các tỷ lệ?

Cho hai instances trong cùng window:

| Instance | Requests ≤300ms | All completed | Ratio |
|---|---:|---:|---:|
| A | 10 | 10 | 100% |
| B | 40 | 100 | 40% |
| Tổng | 50 | 110 | **45.45%** |

Trung bình không trọng số `(100%+40%)/2=70%` là **sai** với mục tiêu “tỷ lệ request toàn dịch vụ”. Tỷ lệ chính xác là `(10+40)/(10+100)=50/110≈45.45%`, tức **ratio of sums**, vì request ở B nhiều hơn A.

### 13.2. PromQL đúng khi nhiều replicas

~~~promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_bucket{
    le="0.3",job="checkout-lab"
  }[5m])
)
/
sum by (route) (
  rate(checkout_http_request_duration_seconds_count{
    job="checkout-lab"
  }[5m])
)
~~~

Cần giữ `job`/`instance`/`pod` identity của từng target **trước** khi `rate` tính reset. `sum by(route)` là phép cộng sau cùng theo mục tiêu service-level.

### 13.3. Một counter reset ở replica A

Giả định A restart và `_count` giảm từ 1000 về 0, B tiếp tục tăng từ 1000→1100. Nếu bạn cộng A+B trước rồi tính rate, tổng counter giảm hoặc dao động, làm reset detection sai.

Đúng:

~~~promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_count[5m])
)
~~~

Sai:

~~~promql
rate(
  (
    sum by (route) (checkout_http_request_duration_seconds_count)
  )[5m:]
)
~~~

`rate()` phát hiện resets trên **mỗi time series**. Không gộp/loại identity ở target/metric relabeling để “tiết kiệm labels” trước khi rate.

### 13.4. Hai scrapers HA không có nghĩa hai lần traffic

Nếu Prometheus A và B cùng scrape một exporter và gửi remote_write với labels `replica` khác nhau, remote backend có thể **deduplicate HA samples** theo config. Nếu dashboard query cộng cả hai replica sources mà không dedup, count/traffic có thể bị đếm đôi.

Hãy phân biệt:

- **Application replicas**: mỗi replica xử lý requests khác nhau, cần **sum**.
- **Prometheus HA replicas**: thu cùng data, backend nên **dedup** theo quy ước, không cộng hai lần.
- **Gateway và app metrics**: hai instrumentation points khác nhau có thể đếm cùng request, không tự sum.

Một SLI đẹp không có ý nghĩa nếu numerator/denominator đều bị double-count một cách khác nhau.

### 13.5. Scrape consistency và thời gian

Một replica app khởi động sau hoặc tạm không scrape được có thể chỉ có một phần window. `sum(rate(...))` trên những series còn hoạt động không bao gồm bị mất. Nếu tỷ lệ của replica down có latency khác, global SLI bị lệch dù PromQL đúng cú pháp.

Cần target health/missing target inventory, data completeness, observed vs expected request volume và availability alerts song song.

### 13.6. Histogram bucket schema drift giữa replicas

Replica A có buckets `0.1,0.3,0.5,...`; replica B có `0.1,0.25,0.5,...`, không có `0.3`. Khi bạn query `le="0.3"`, B **không góp numerator**, nhưng `_count` của B vẫn góp denominator. Kết quả thấp giả tạo.

Không dùng query `le="0.5"` để “vá” nếu ngưỡng SLO vẫn 300ms. Để migrate classic histogram:

1. Chốt buckets chung trong source code/config.
2. Canary exporter versions cùng tồn tại và test `le="0.3"` trên mọi target.
3. Đánh giá query/data windows có series cũ/mới.
4. Chỉ rollout khi SLO computation vẫn đúng hoặc có migration policy được review.
5. Không xóa TSDB hay tự sửa historical counts để “đẹp” dashboard.

### 13.7. Grouping dimension mới có thể tạo no-match

Nếu numerator có label `route` nhưng denominator một số replicas chỉ có `handler`, phép `sum by(route)` cho những series ấy không phân nhóm như dự kiến. Query không nhất thiết báo syntax error; nó có thể gộp missing labels vào một nhóm rỗng hoặc trả no data do vector matching.

Giữ **label contract xuyên suốt _bucket/_sum/_count và across versions**, test fixture multi-replica và series labels sau ingest.

## 14. Native histogram: đo fraction ở ngưỡng bằng hàm chuyên dụng

### 14.1. Classic và native không cùng representation

Classic histogram công bố nhiều float time series `_bucket{le}`, `_sum`, `_count`. Native histogram lưu **composite histogram sample** ở tên metric gốc (trong các protocol/versions hỗ trợ) và có bucket schema dạng exponential/custom.

Nên chọn native histogram khi cả client, scraper, storage và PromQL hỗ trợ và mục tiêu cần nhiều quantiles/aggregation linh hoạt. Nhưng bài này có yêu cầu **ngưỡng cứng 300ms**: classic bucket `le="0.3"` đưa ra phép đếm exact ở bound đó, trong khi native histogram thường **ước lượng** fraction ở arbitrary boundary theo resolution/interpolation.

### 14.2. PromQL native histogram

Nếu `checkout_http_request_duration_seconds` đã thực sự được ingest dưới dạng **native counter histogram**:

~~~promql
histogram_fraction(
  0,
  0.3,
  sum by (route) (
    rate(checkout_http_request_duration_seconds{
      job="checkout-lab"
    }[5m])
  )
)
~~~

Đây là ước lượng fraction quan sát trong khoảng 0–0.3 s. Duration không âm theo data contract, nên lower bound 0 phù hợp. Nếu histogram chứa NaN observations, ngữ nghĩa hàm có thể khác simple numerator/count vì NaNs không luôn nằm trong các interval buckets; cần xác minh data-quality.

**Không chạy biểu thức này trên classic histogram float series `_bucket` rồi giả định kết quả là native.** Trong Prometheus hiện hành, `histogram_fraction` cũng có chế độ cho classic histograms với input buckets theo spec/version, nhưng cách kiểm exact một bound classic đơn giản và ít nhầm nhất vẫn là `rate(_bucket{le="0.3"}) / rate(_count)`.

### 14.3. Đếm observations của native histogram

~~~promql
sum by (route) (
  histogram_count(
    rate(checkout_http_request_duration_seconds{
      job="checkout-lab"
    }[5m])
  )
)
~~~

Kết quả là request rate từ native histogram count, không phải raw counter `_count` của classic. Hàm nhận native histogram samples; với mixed float/native trong cùng range, `rate` có thể bỏ series và gắn warning annotation theo implementation.

### 14.4. P95 native histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(checkout_http_request_duration_seconds{
      job="checkout-lab"
    }[5m])
  )
)
~~~

**Không cần `by(le)`** với native histogram, vì không có các float bucket series mang label `le` như classic. Đừng copy nguyên classic query sang native hoặc trộn cả hai representations rồi double-count.

### 14.5. Khi nào fraction là exact và khi nào là estimate?

- **Classic với bucket bound đúng 0.3:** số request ≤300ms được histogram đếm exact cho dataset đã observe.
- **Classic thiếu bound 0.3:** không thể suy exact 300ms từ buckets 0.2 và 0.5.
- **Native exponential histogram:** `histogram_fraction(0,0.3,...)` thường cần interpolation, sai số phụ thuộc resolution và vị trí boundary.
- **Native histogram với custom buckets/compatible alignment:** sai số và behavior phụ thuộc layout/bucket alignment cụ thể, cần test.
- **Binary Counter trực tiếp “met_300ms” + “all”**: có thể exact tại threshold nếu instrumentation population/clock đúng, nhưng không cho cả distribution.
- **Quantile estimate P99:** không thay numerator count ở một threshold cụ thể.

Với SLO có yêu cầu pháp lý/hợp đồng **exact count dưới một ngưỡng**, cân nhắc giữ classic bucket boundary hoặc thêm Counter pass/fail đúng ngưỡng (và đối chiếu total) ngay cả khi dùng native histogram để phân tích tail latency.

### 14.6. Native histogram compatibility checklist

- [ ] Exporter/client library hỗ trợ native histogram và thực sự gửi đúng wire format.
- [ ] Prometheus scrape protocol/feature flags và TSDB hỗ trợ sample type.
- [ ] Backend remote write/Grafana/PromQL functions tương thích.
- [ ] Schema/resolution và zero bucket được kiểm tra theo product need.
- [ ] `histogram_fraction` estimate error được đo trên dữ liệu test biết phân phối.
- [ ] Alert/recording rule không trộn classic/native bừa bãi.
- [ ] Query result cảnh báo mixed float/histogram samples được quan sát.
- [ ] Migration có canary/rollback và dữ liệu lịch sử vẫn có thể query.
- [ ] Label contract/HA dedup/remote storage vẫn nhất quán.

### 14.7. Native không sửa được lỗi đo thời gian

Nếu code đo duration bằng clock sai, observe milliseconds thay vì seconds, bỏ error requests hoặc có unbounded route labels, cả classic và native đều cho SLI **sai ngữ nghĩa**. Chọn loại histogram là quyết định representation/aggregation, không thay data contract.

## 15. Chi phí cardinality, retention và an toàn triển khai

### 15.1. Công thức dự toán classic series

Với `B` finite boundaries, classic histogram có `B+1` bucket series (bao gồm +Inf), cộng `_sum` và `_count` => **B+3 series** cho mỗi label combination, chưa kể optional `_created` hay metric family/process metadata phụ thuộc library.

Ví dụ B=7, routes=5, outcomes=2, application replicas=20:

\[
(7+3)\times5\times2\times20=2{,}000
\text{ series}.
\]

Đây chỉ là riêng histogram, chưa tính `checkout_http_requests_total` và metrics khác. Nếu route raw path biến thành hàng nghìn unique URLs, số series tăng theo tích số combinations; TSDB head/cardinality và remote write traffic có thể bùng nổ.

### 15.2. Chọn route templates thay vì raw URLs

Đúng:

~~~text
route="/checkout"
route="/orders/:id"
~~~

Sai:

~~~text
route="/orders/123456"
route="/orders/123457"
~~~

Không đưa account IDs, request IDs, session tokens hoặc query strings vào metrics labels. Dữ liệu chi tiết cho từng request nên ở logs/traces có policy privacy phù hợp.

### 15.3. Bucket count tăng tạo series mới

Thêm bound 0.25 vào 7-bound histogram tạo thêm một `_bucket{le="0.25"}` series cho **mỗi label combination**. Nếu exporter library/versions rollout không đồng bộ, metric family layout drift có thể làm SLO query theo một bound không đại diện toàn hệ thống.

Điều chỉnh buckets là **schema change**, không phải cấu hình dashboard thuần túy; cần benchmark và rollback.

### 15.4. Đừng giảm cardinality bằng labeldrop nguy hiểm

Giả sử hai series của cùng target khác `route`; nếu `metric_relabel_configs` xóa `route`, có thể làm hai series trùng identity thay vì tự động aggregate counts. Ingestion không thực hiện `sum()` cho các labeldrop collisions.

Giảm cardinality tại source bằng labels hữu hạn, giảm routes/unused dimensions; dùng PromQL recording rules để **aggregate sau ingest** nếu capacity cho phép.

### 15.5. Limits và ingestion chất lượng dữ liệu

Một exporter có thể trả HTTP 200, body hợp lệ nhưng Prometheus đánh dấu target DOWN do vượt `sample_limit`, `label_limit`, `body_size_limit`. Nếu histogram thiếu vì `metric_relabel_configs` drop `_bucket` nhưng còn `_count`, ratio query sai/missing.

Kiểm:

~~~promql
up{job="checkout-lab"}
~~~

~~~promql
scrape_samples_scraped{job="checkout-lab"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-lab"}
~~~

và Target `lastError` cùng loaded config. Không nới limits vô hạn để che dynamic label bug.

### 15.6. Đưa thay đổi vào production qua canary

1. Chốt SLI population/threshold/labels trong RFC/metric contract.
2. Chọn histogram schema, confirm `le="0.3"`/duration seconds trên mọi replicas.
3. Đưa instrumentation vào một canary service/pod.
4. Thu raw `/metrics` và kiểm counter/bucket invariants.
5. Validate Prometheus text/OpenMetrics protocol và scrape labels/limits.
6. Chạy known-workload replay chỉ trên **staging** hoặc traffic test cô lập.
7. So ratio với event accounting; test recording rules.
8. So TSDB series/cardinality/CPU/RAM và remote write impact.
9. Rollout theo từng nhóm, xác minh cùng bucket schema across versions.
10. Theo dõi no-data/alerting behavior và có rollback về code + rules tương thích.

Không sinh artificial load vào production để test ngưỡng nếu chưa có thiết kế capacity/approval. Data từ canary cần được phân vùng để không làm nhiễu business SLO.

## 16. Runbook: histogram có dữ liệu nhưng tỷ lệ sai hoặc không hiện

### 16.1. Bước 1 — Chốt lại câu hỏi đang đo

Trước khi sửa query, ghi:

~~~text
SLI name:
Good event criterion (latency-only / good-and-fast):
Total event population:
Threshold: 300 ms = 0.3 seconds
Included HTTP statuses/outcomes:
Included routes/tenants/regions:
Time window:
Expected baseline traffic:
Metric family and labels:
Known rollout/SDK changes:
~~~

Nếu chưa thống nhất errors có thuộc population không, không thể gọi 70% hay 50% là “đúng” theo sản phẩm. Một metric có thể hoàn toàn chính xác về mặt parser nhưng sai **business definition**.

### 16.2. Bước 2 — Xác minh exporter trước PromQL

Đọc `/metrics` từ đúng network path:

~~~bash
curl -fsS 'http://127.0.0.1:8000/metrics'
~~~

Tìm:

- `checkout_http_request_duration_seconds_bucket{le="0.3"}` thực sự có mặt.
- `+Inf` bucket và `_count` cho mỗi `route,result`.
- Các values tăng khi gửi known-workload events.
- `_sum` có đơn vị seconds, không phải milliseconds.
- Duplicate label sets/registration exceptions.
- Metric family được khai báo kiểu histogram, không phải summary/gauge.

Nếu dùng client/endpoint qua proxy, kiểm HTTP `Content-Type` và Prometheus parser diagnostics. Lệnh `promtool check metrics` chỉ lint text exposition qua stdin, **không chứng minh** Counter semantics hay SLI numerator/denominator đúng.

### 16.3. Bước 3 — Kiểm target health và relabeling

~~~bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
~~~

Kiểm `scrapeUrl`, `health`, `lastError`, `job`/`instance` labels, `scrape_samples_scraped` và `post_metric_relabeling`. Nếu target DOWN thì không sửa `histogram_quantile` ngay; sửa HTTP/network/Content-Type/limits trước.

Nếu `up=1` nhưng `_bucket{le="0.3"}` biến mất, xem metric relabel regex, histogram schema drift, name translation và target labels thay đổi.

### 16.4. Bước 4 — Chạy từng vế ratio riêng

~~~promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_bucket{
    job="checkout-lab",le="0.3"
  }[5m])
)
~~~

~~~promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_count{
    job="checkout-lab"
  }[5m])
)
~~~

Nếu chỉ có denominator: numerator thiếu/matcher sai. Nếu cả hai bằng zero: idle hoặc không có increment trong window. Nếu cả hai có nhưng ratio sai: điều tra labels, bucket semantics, outcomes và event accounting.

### 16.5. Bước 5 — So metric request counter độc lập

~~~promql
sum by (route) (
  rate(checkout_http_requests_total{
    job="checkout-lab"
  }[5m])
)
-
sum by (route) (
  rate(checkout_http_request_duration_seconds_count{
    job="checkout-lab"
  }[5m])
)
~~~

Gần **0** khi đúng một observation và một Counter inc cho mỗi completed request, cùng window/scrape/source. Chênh lệch kéo dài có thể do:

- Histogram chỉ observe successes.
- Requests Counter và histogram lấy ở hai middleware boundaries.
- Một collector bị relabel drop.
- Thread/process multi-worker instrumentation chưa aggregate đúng.
- Một target bị missing hoặc label groups không khớp.
- Counters cập nhật không atomically đúng lúc scrape, có chênh lệch thoáng qua.

Không sửa bằng `clamp_min` hoặc `abs` để che nguyên nhân.

### 16.6. Bước 6 — Counter reset và cửa sổ

~~~promql
sum by (route, instance) (
  resets(checkout_http_request_duration_seconds_count{
    job="checkout-lab"
  }[1h])
)
~~~

`resets` nhiều sau rollout có thể bình thường khi Pods restart; quá nhiều resets/flapping làm SLI noisy. Đừng dùng `rate(sum(...))` để “giảm nhiễu”; nó mất khả năng nhận reset theo source.

Nếu một series biến thành Gauge hoặc exporter dùng delta tạm thời rồi gắn Histogram Counter, `rate()` không thể sửa nguyên nhân. Cần kiểm instrumentation/temporality.

### 16.7. Bước 7 — Histogram bucket invariants

Với mỗi label group ngoài `le`:

\[
0\le b_{0.05}\le b_{0.1}\le b_{0.2}
\le b_{0.3}\le b_{0.5}\le b_{1.25}\le b_{2.5}
\le b_{+\mathrm{Inf}}=\mathrm{count}.
\]

Nếu `b_{0.3}>b_{0.5}`, exporter/scrape data có lỗi semantic. Nếu `+Inf≠_count`, kiểm source library/custom histogram, labels bị drop hoặc race/mixed snapshots. Không lấy count của route A so với bucket route B.

### 16.8. Bước 8 — SLO threshold có thật sự chính xác?

Một số câu hỏi quan trọng:

- Instrumentation dùng bounds `0.3` hay `300`?
- Duration input ms có được chia 1000?
- Query filter `le="0.3"` có match exact serialized label?
- Một số replicas dùng histogram schema cũ không có `0.3`?
- Đã chọn **inclusive** `≤300ms` hay policy muốn **strictly less than 300ms**?
- Request đúng **300ms** phải pass theo `≤`; custom code của app có cùng comparison không?
- Có NaN/Inf durations? Histogram library có xử lý chúng thế nào?
- Population có bao gồm retries/timeouts/client cancellations đúng contract?

Nếu muốn **strictly less than** 300ms, classic bucket `le="0.3"` đếm cả equals 300ms; cần thay requirement hoặc instrument một Counter riêng với điều kiện `duration < 0.3`. Không thể trừ “số request đúng bằng 300ms” từ bucket nếu không có dữ liệu chi tiết.

### 16.9. Bước 9 — Native histograms và data type drift

Một dashboard query `_bucket` có thể trả rỗng sau migration sang native histogram; điều này không nhất thiết scraper hỏng. Kiểm actual sample kind, function/query compatibility và rollout plan. `histogram_fraction()` estimate không bằng phép đếm exact tại classic bound, nên cần điều chỉnh acceptance tolerance và chứng cứ sai số.

### 16.10. Bước 10 — Kết luận sự cố theo tầng

| Triệu chứng | Chẩn đoán ưu tiên | Cách sửa |
|---|---|---|
| Bucket 0.3 vắng | Schema/typo/metric relabel | Chọn bound 0.3 và migration |
| Tất cả durations nhìn 300s | Milliseconds chưa đổi sang seconds | Sửa producer observe unit |
| Ratio 100% khi phần lớn requests lỗi | Numerator/mẫu số lọc success sai | Chốt population/GoodAndFast |
| `up=0` | Scrape error | Targets/HTTP parser/limits |
| `up=1`, ratio NaN | Zero traffic hoặc thiếu increments | Traffic + data-quality state |
| Một Pod chậm nhưng global ratio quá tốt | Traffic weight/canary sample | Per-pod/per-route context |
| Ratio thay đổi mạnh sau rollout | Bucket bounds/labels/clock | Schema diff, canary replay |
| `+Inf` khác `_count` | Lỗi histogram/label group | Sửa instrumentation/filters |
| P95 khác 300ms dù ratio 99% | Quantile interpolation/distribution | Dùng direct bucket fraction |
| Remote Grafana khác local Prometheus | HA dedup/labels/tenant/record rules | So query plane |
| Count histogram < request Counter | Missing observations | Middleware/instrumentation |
| Alert im lặng dù app DOWN | Missing targets, denominator=0 | `up`/absence alert riêng |
| Alert nhảy ở một request | Low traffic | Minimum volume/window |

## 17. Các thí nghiệm mở rộng và tiêu chí phản chứng

### 17.1. Thí nghiệm A — Chính xác tại ranh giới 300ms

Khởi động lại lab exporter, sau đó ghi hai sự kiện:

~~~bash
curl -fsS 'http://127.0.0.1:8001/observe?ms=300&result=ok'
curl -fsS 'http://127.0.0.1:8001/observe?ms=301&result=ok'
~~~

Kỳ vọng:

- `_count{result="ok"}=2`.
- `_bucket{le="0.3",result="ok"}=1`.
- `_bucket{le="0.5",result="ok"}=2`.
- Latency-only SLI batch = `1/2=50%`.

Điều này chứng minh upper bound **≤300 ms**, bao gồm event đúng 300ms. 301ms không pass. Khi đo thời gian thực bằng clock có jitter, không nên kiểm boundary với một sleeping thread không chính xác; dùng input duration giả lập có kiểm soát.

### 17.2. Thí nghiệm B — Vượt ngưỡng 300 ms nhưng vẫn dưới 500ms

Ghi requests `310ms,350ms,450ms`. Khi không có sự kiện nhanh, bucket 0.3 giữ 0, bucket 0.5 là 3, `_count=3`. Nếu query dùng `le="0.5"` cho yêu cầu 300ms, nó trả **100% sai** thay vì 0%. Đây là phản chứng mạnh cho việc chọn bucket “gần nhất”.

### 17.3. Thí nghiệm C — Một error rất nhanh

Ghi `result="error",ms=10` và một success `ms=250`. Latency-only SLI batch =2/2=100%, good-and-fast =1/2=50%. Do đó **latency-only không phải availability**. Nếu customer SLO bao gồm correctness, phải định nghĩa good-and-fast hoặc SLO success riêng.

### 17.4. Thí nghiệm D — Một request rất chậm

Ghi 99 requests ở 100ms và một request ở 5s. Latency-only fraction ≤300ms =99%, đạt ngưỡng SLO 99% về **count**, nhưng P99 estimate hoặc mean có thể phản ánh tail khác. Đây là lý do cần vừa fraction threshold vừa P95/P99 để quan sát tail.

Lưu ý control endpoint lab giới hạn `ms≤5000`, nên 5s là giá trị tối đa hợp lệ. Với sample 99/100, kết quả raw exact; PromQL rolling vẫn cần multiple scrapes để quan sát delta.

### 17.5. Thí nghiệm E — Ít traffic, một event chậm

Một route chỉ có một request 400ms trong 5 phút, tỷ lệ 0%. Không được tự suy “hệ thống outage 5 phút”; thiếu volume làm ước lượng dễ dao động. Alert demo có gate `increase(_count[5m])≥50` nên không fire vì một request, trong khi dashboard vẫn có thể hiển thị 0% kèm 1 request.

### 17.6. Thí nghiệm F — Không có traffic

Không gửi sự kiện trong 10 phút, target vẫn `up=1`. Query ratio denominator 0 nên NaN/absent theo cách expression và stale data được xử lý. **Không ép thành 100%** vì chẳng có quan sát chứng minh compliance; ghi “idle” và xem expected traffic policy.

### 17.7. Thí nghiệm G — Mất exporter

Dừng **chỉ Python exporter lab**. Prometheus target `up=0`, các series trở nên stale; dashboard SLI có thể rỗng. Đừng gửi thành “0% requests nhanh”; lỗi chính là observability outage và có thể mất data, không phải phép đo latency thực.

### 17.8. Thí nghiệm H — Metric count khác counter requests

Thay đổi mô phỏng để chỉ observe histogram khi `result="ok"`, nhưng luôn inc `REQUESTS`. Sau batch, histogram count=7 trong khi request Counter=10. Một SLI latency-only 5/7≈71.43% thay vì 7/10=70%, và good-and-fast 5/7≈71.43% thay vì 5/10=50% nếu mẫu số cũng bị sai. Đây là lỗi **instrumentation completeness**.

Trong production, không thử cố ý làm mất metrics trực tiếp; dùng mock/test build/staging để xác minh.

### 17.9. Thí nghiệm I — Hai replicas có traffic không đều

Cho instance A 10 requests và tất cả nhanh, B 100 requests với 40 nhanh. Đáp án toàn dịch vụ 50/110≈45.45%. Nếu dashboard hiển thị 70%, nó đang trung bình tỉ lệ hai replicas không theo traffic. Đổi query thành **sum of numerator/sum of denominator**.

### 17.10. Thí nghiệm J — Thay schema bucket giữa lần rollout

Giả sử Pod A có bucket 0.3, Pod B không có, nhưng cả hai có `_count`. Query shared numerator bỏ Pod B dẫn đến tỷ lệ giả. Chạy canary `count by(instance) (_bucket{le="0.3"})` và đối chiếu với `count by(instance) (_count)` (khi label grouping cho phép) để nhận biết coverage.

### 17.11. Thí nghiệm K — Counter reset

Restart exporter sau nhiều events rồi tiếp tục replay. Nếu metrics có labels phân biệt instance và query dùng `sum(rate(...))`, PromQL có thể xử lý reset; nếu dùng `rate(sum(...))`, giá trị sai. Dùng `resets(_count[1h])` và UTC rollout timeline để xác nhận.

### 17.12. Thí nghiệm L — Native histogram

Với client/server lab khác có hỗ trợ native histogram, giữ dataset 10 events rồi so `histogram_fraction(0,0.3,rate(native[...]))` với exact 0.7. Chọn resolution khác và đo estimation error. **Không mặc định** kết quả native phải trùng 0.700000 tuyệt đối nếu ngưỡng cắt qua bucket.

### 17.13. Mẫu báo cáo thí nghiệm

~~~text
Experiment ID:
UTC time:
Definition / threshold / population:
Exporter + Prometheus version:
Histogram type/classic bounds/native schema:
Input observations and expected results:
Raw _bucket, _sum, _count:
Target health/lastError:
PromQL numerator/denominator/ratio:
Recording/alert results:
Difference and root cause:
PASS / FAIL / UNKNOWN:
~~~

Đây là cấu trúc chứng cứ để reviewer phân biệt **lỗi metric**, **lỗi query**, **lỗi scrape** và **thay đổi business contract**. Không đưa token/PII hoặc raw customer paths vào artifacts.

## 18. Bài tập có đáp án (24 câu)

### Bài A — Tính latency-only từ fixture

Trong 10 events của mục 3, có bao nhiêu request hoàn thành ≤300ms? SLI latency-only bằng bao nhiêu?

**Đáp án:** 7/10 = **0.70 = 70%**. Bao gồm cả hai error requests hoàn thành nhanh, vì population của latency-only là mọi completed requests.

### Bài B — Ngưỡng có inclusive không?

Một request đúng 300ms được ghi vào bucket `le="0.3"` hay chỉ các requests dưới 300ms?

**Đáp án:** Classic histogram bucket `le="0.3"` đếm mọi observation **≤0.3s**, bao gồm 300ms. Request 301ms không vào bucket này.

### Bài C — Tính good-and-fast

Trong fixture, có 5 successful requests ≤300ms, 3 errors và tổng 10. Good-and-fast SLI là?

**Đáp án:** `5/10=0.50=50%`. Không dùng `5/7` nếu mục tiêu yêu cầu “good trong mọi completed requests”.

### Bài D — Tính latency conditional on success

Có 7 successful requests, trong đó 5 ≤300ms. Ratio là bao nhiêu và có thể thay good-and-fast không?

**Đáp án:** `5/7≈0.7142857=71.43%`. **Không** thay good-and-fast vì đã loại errors khỏi denominator, có thể che availability failure.

### Bài E — Kiểm histogram `+Inf`

Bucket +Inf của result ok là 7, error là 3, trong khi `_count` theo result là 7 và 3. Bất biến nào được thỏa?

**Đáp án:** Với mỗi label group ngoài `le`, `_bucket{le="+Inf"} == _count`. Tổng toàn service là 10. Không cộng mọi buckets để tính count.

### Bài F — Buckets cumulative

Bucket ≤0.2s là 4, bucket ≤0.3s là 7. Có bao nhiêu requests nằm trong **(0.2s,0.3s]**?

**Đáp án:** `7−4=3`. Các bucket cumulative theo ngưỡng, không phải các bins rời nhau.

### Bài G — Mean duration

Tổng durations của 10 events là 3.14s. Mean bằng bao nhiêu? Mean có trả lời tỷ lệ dưới 300ms không?

**Đáp án:** `3.14/10=0.314s=314ms`. **Không**, mean không cho biết có bao nhiêu requests nằm dưới một threshold; dùng bucket count fraction.

### Bài H — Chọn bounds

SLO cần ≤300ms. Histogram chỉ có buckets 200ms và 500ms. Có thể dùng `le="0.5"` và nói đó là ratio ≤300ms không?

**Đáp án:** Không. `le="0.5"` đếm tất cả requests ≤500ms, gồm những request chậm hơn 300ms. Cần bucket đúng `0.3` hoặc một Counter nhị phân exact ở 300ms.

### Bài I — Sử dụng đơn vị đúng

Ứng dụng đo 250ms và gọi `observe(250)` cho histogram tên `_duration_seconds`. Điều gì xảy ra?

**Đáp án:** Hệ thống hiểu là **250 seconds**, không phải 0.25 seconds. Phải gọi `observe(250/1000.0)`. Sai đơn vị có thể làm toàn bộ SLI gần 0%.

### Bài J — Viết tử số latency-only

Trong một job `checkout-lab`, biểu thức PromQL nào lấy request rate ≤300ms theo route?

**Đáp án:**

~~~promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_bucket{
    job="checkout-lab",le="0.3"
  }[5m])
)
~~~

Cộng trên result/instance sau khi rate. Nếu muốn good-and-fast, thêm `result="ok"` vào numerator.

### Bài K — Đúng/sai với `le` ở histogram_quantile

Tính P95 từ classic histogram nhiều replicas bằng:

~~~promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(checkout_http_request_duration_seconds_bucket[5m])
  )
)
~~~

Có vấn đề gì?

**Đáp án:** Classic histogram `histogram_quantile` cần bucket label `le`; phải dùng `sum by(route,le)`. Xóa `le` làm mất thông tin các bucket bounds.

### Bài L — Tính ratio khi có errors nhanh

Một service có 80 successful requests chậm 400ms và 20 error requests nhanh 10ms. Latency-only dưới 300ms là bao nhiêu, good-and-fast là bao nhiêu?

**Đáp án:** Latency-only `20/100=20%`; good-and-fast `0/100=0%`. Error nhanh vẫn tính vào numerator latency-only nhưng không thành good-and-fast.

### Bài M — Một batch trước lần scrape đầu tiên

Replay 10 events trước lần Prometheus scrape đầu tiên, query `rate(...[5m])` không có kết quả kỳ vọng. Có phải library mất event?

**Đáp án:** Không nhất thiết. Counter sau replay có thể chính xác, nhưng `rate` cần ít nhất hai samples và sự tăng trong cửa sổ quan sát. Kiểm raw `/metrics` rồi replay giữa các scrapes hoặc dùng rule test fixtures.

### Bài N — Zero traffic khác scrape DOWN

Exporter khỏe, `up=1`, không có completed requests trong 10 phút; numerator/denominator rates đều 0. Nên cho SLI bằng 0 hay 100%?

**Đáp án:** **Không tự gán cả hai.** Ratio `0/0` undefined/no observation. Hiển thị No data/idle, đồng thời có target health. Nếu exporter DOWN thì là monitoring failure, không phải idle traffic.

### Bài O — Rate trước sum

Tại sao `sum(rate(histogram_count[5m]))` đúng hơn `rate((sum(histogram_count))[5m:])` khi nhiều Pods?

**Đáp án:** Reset xảy ra trên từng Counter series. `rate` per-series nhận diện reset của từng Pod, rồi mới sum. Rate của tổng có thể coi các thay đổi do restart/traffic ở Pod khác thành reset giả.

### Bài P — Trung bình tỷ lệ Pod sai

Pod A: 10/10 nhanh; Pod B: 40/100 nhanh. Tỷ lệ toàn service là 70% hay 45.45%?

**Đáp án:** `(10+40)/(10+100)=50/110≈45.45%`. `(100%+40%)/2=70%` là average of ratios không theo traffic, sai SLI request-level.

### Bài Q — Cardinality của histogram

Histogram có 7 finite buckets, thêm +Inf, _sum, _count; 5 routes, 2 outcomes, 20 replicas. Có bao nhiêu classic histogram series trước các metadata optional?

**Đáp án:** `(7+1+2)×5×2×20=2.000` series. Nếu dùng raw path/request ID làm label, count có thể tăng rất mạnh theo traffic.

### Bài R — Ý nghĩa fixtures promtool

Trong `promtool test rules`, `values: '0+5x10'` mô phỏng counter gì? Còn `'5x10'`?

**Đáp án:** `0+5x10` tạo 11 samples từ 0 tăng 5 mỗi interval; `5x10` là 11 samples có giá trị **không đổi 5**, rate=0. Không dùng constant fixture để test throughput tăng đều.

### Bài S — Phân biệt promtool subcommands

Chọn đúng công cụ: kiểm config, kiểm rule syntax, test rule evaluation và lint text metrics lần lượt là gì?

**Đáp án:** `promtool check config prometheus.yml`; `promtool check rules sli-rules.yml`; `promtool test rules sli-rules.test.yml`; và `promtool check metrics` qua stdin. Mỗi công cụ có phạm vi riêng, không tự chứng minh endpoint scrape/SLI đúng.

### Bài T — Minimum-volume alert

Route chỉ có 2 requests trong 5 phút, một chậm. Ratio=50%, SLO=99%. Alert demo có gate ≥50 requests/5m phải fire không?

**Đáp án:** Không, vì volume=2 không đạt gate. Dashboard vẫn có thể hiển thị 50% với chú thích n=2. Production nên chọn gate và burn-rate window theo độ nghiêm trọng/traffic, không bỏ qua route low traffic mãi mãi.

### Bài U — SLO dài hạn

Một cửa sổ 5m có 1/1 nhanh (100%), cửa sổ khác 90/100 nhanh (90%). Average hai tỉ lệ là 95%. SLI đúng theo mọi requests là gì?

**Đáp án:** `(1+90)/(1+100)=91/101≈90.10%`. Không average percentages của windows có traffic khác nhau; tính numerator/denominator tổng.

### Bài V — Native histogram_fraction

Dùng `histogram_fraction(0,0.3,...)` trên native histogram schema exponential. Có bảo đảm chính xác tuyệt đối như bucket classic `le="0.3"` không?

**Đáp án:** Không. Với threshold không khớp boundary native, hàm nội suy và có **estimation error** phụ thuộc resolution/layout. Nếu cần exact count tại 300ms, dùng classic bucket đúng hoặc Counter pass/fail có contract.

### Bài W — Migration bucket giữa replicas

Pod A xuất `le="0.3"`, Pod B chỉ xuất `le="0.5"`, nhưng cả hai có `_count`. Global query bucket 0.3/count có đúng không?

**Đáp án:** Không. Numerator thiếu requests ở Pod B trong khi denominator gồm cả B, làm ratio sai. Cần đảm bảo schema đồng nhất hoặc có migration/canary query có scope rõ; không dùng 0.5 thay thế 0.3 tùy tiện.

### Bài X — Chọn phương án điều tra

Một dashboard báo latency SLI =0 sau deploy, exporter `up=1` và có samples. Ba đề xuất: (1) tăng `scrape_timeout`, (2) dùng `or vector(0)` để che no-data, (3) tách numerator/denominator, kiểm bucket `le="0.3"`, đơn vị seconds, labels, histogram _count vs requests counter và fixture known-workload. Chọn ai?

**Đáp án:** **Phương án (3)**. Có thể exporter dùng milliseconds như seconds, thiếu bucket hoặc lọc nhầm labels. Chưa có bằng chứng timeout. `or vector(0)` che missing data, không sửa ngữ nghĩa. Chỉ sau khi chứng minh raw exporter/PromQL đúng mới đánh giá SLO và alert.

## 19. Checklist nghiệm thu đồ án và tiêu chí đánh giá

### 19.1. Hợp đồng SLI và số học

- [ ] Population được xác định là **completed requests**, có quyết định rõ về retries, errors, timeouts và cancellations.
- [ ] SLO latency-only được viết: **ít nhất 99% completed requests có duration ≤300ms trong 30 ngày**.
- [ ] Phân biệt latency-only với good-and-fast và success-only latency.
- [ ] Threshold được chuyển **300ms = 0.3s**; sample values và bucket bounds dùng seconds.
- [ ] Fixture 10 events có danh sách durations/outcomes và tổng count **10**.
- [ ] Tổng bucket `le="0.3"` = **7**, good-and-fast numerator = **5**.
- [ ] Ba giá trị kỳ vọng ghi rõ: `0.70`, `0.50`, `5/7≈0.7143`.
- [ ] Kiểm inclusive: 300ms vào bucket, 301ms ở ngoài.
- [ ] Có bằng chứng mean duration `0.314s` **không thay** pass fraction.
- [ ] Không gọi P95/P99 là phép đếm chính xác dưới một ngưỡng không phù hợp bucket.
- [ ] Tách 5m operational window với 30d SLO reporting window.
- [ ] Không average percentages không trọng số across replicas/windows.

### 19.2. Thiết kế histogram, label contract và resource budget

- [ ] Classic histogram dùng đúng family name `checkout_http_request_duration_seconds`.
- [ ] `_bucket{le="0.3"}` thực sự có trong mọi relevant replica.
- [ ] `+Inf` bucket tồn tại, bằng `_count` theo từng label group.
- [ ] Cumulative buckets tăng khi `le` tăng, không âm.
- [ ] Bucket counters và `_count` tăng qua thời gian trừ reset hợp lệ.
- [ ] `_sum` được hiểu là tổng **seconds**, không phải milliseconds.
- [ ] Labels chỉ gồm route template/outcome hữu hạn; không có request ID/email/token/raw path.
- [ ] Response outcomes có semantic ổn định qua versions.
- [ ] Histogram quan sát **mọi** completed requests theo population contract.
- [ ] Mỗi request được observe chính xác một lần ở instrumentation boundary đã chọn.
- [ ] Counter độc lập `checkout_http_requests_total` khớp histogram count trong fixture.
- [ ] Dự toán `(B+3)×label combinations×replicas` cho classic histogram series.
- [ ] Có budget series/cardinality/churn và giới hạn body/sample/label phù hợp.
- [ ] Thay bucket bounds được xem là schema change có migration test.

### 19.3. Ứng dụng và metrics endpoint

- [ ] Lab exporter chỉ bind localhost hoặc mạng thử nghiệm cô lập.
- [ ] Endpoint control không được public, không dùng trên production.
- [ ] `Histogram.observe` nhận số giây và từ chối duration âm/non-finite.
- [ ] `result` chỉ nhận `ok|error`; `route` là constant/template, không từ untrusted user input.
- [ ] `/metrics` có HTTP status/Content-Type hợp lệ và payload parse được.
- [ ] Có raw counters/buckets trước và sau 10 events.
- [ ] Ứng dụng có process lifecycle rõ để reset fixture hoặc trừ baseline.
- [ ] Fixture streaming được replay qua nhiều scrapes để kiểm rate.
- [ ] Không dùng response HTTP 200 của control API để suy giao dịch synthetic là success.
- [ ] Không gửi traffic giả vào production endpoint.
- [ ] Client library/Prometheus versions được ghi trong biên bản.

### 19.4. Prometheus, PromQL và data quality

- [ ] `promtool check config` đạt với config lab.
- [ ] Target `checkout-lab` xuất hiện trong Targets API và `up=1`.
- [ ] `scrape_samples_scraped` và post metric relabeling có số liệu hợp lý.
- [ ] Cả tử số và mẫu số `rate` được query **riêng** trước khi chia.
- [ ] `rate()` chạy từng Counter series **trước** `sum()`.
- [ ] Latency-only query dùng `le="0.3"` và denominator **tất cả** count.
- [ ] Good-and-fast query chỉ lọc `result="ok"` ở numerator, denominator vẫn tất cả.
- [ ] Conditional success query lọc result ở **cả hai** vế và được đặt tên rõ.
- [ ] `histogram_quantile()` classic giữ `by(le)`; native không dùng float `le`.
- [ ] No traffic/NaN được hiển thị undefined, không biến thành zero.
- [ ] Missing target/data quality có alert riêng, không bị `or vector(0)` che.
- [ ] Recordings/alerts có volume gate phù hợp và không thay 30d SLO objective.
- [ ] Raw batch results và PromQL rolling results nhất quán về **tỷ lệ**, xét scrape timing.
- [ ] Production backend có chính sách dedup HA Prometheus khi sử dụng remote data.
- [ ] Query phân vùng theo route/service/cluster đúng với environment contract.

### 19.5. Rule tests, dashboard và rollout

- [ ] `promtool check rules sli-rules.yml` được dùng trong CI/lab.
- [ ] `promtool test rules sli-rules.test.yml` có golden expected `0.7`/`0.5` và rate `1/6`.
- [ ] Fixtures có bài negative test: thiếu bucket, lỗi denominator, zero traffic, reset.
- [ ] Rule syntax PASS không bị nhầm với scrape integration PASS.
- [ ] Grafana ratio dùng unit **Percent (0.0–1.0)** hoặc đổi đúng cách.
- [ ] Dashboard có target SLO 0.99, traffic volume, health/no-data, latency P95.
- [ ] Dashboard không báo “100% pass” cho zero requests.
- [ ] Error budget/burn factor tính từ bad fraction và SLO target đúng.
- [ ] Canary nhiều replicas đã kiểm histogram bound 0.3 xuất hiện đồng bộ.
- [ ] Không drop `instance`/`route` trước khi `rate()` làm trùng series.
- [ ] Histogram client library/backend native feature compatibility được review trước migration.
- [ ] Remote write, TSDB head series và cardinality impact được quan sát.
- [ ] Có owner/version/rollback plan và ghi data gaps nếu scrape bị mất.
- [ ] Bài không đòi restart hoặc xóa TSDB production.

### 19.6. Bảng nghiệm thu tổng hợp

| Bằng chứng | Expected | Nếu không đạt |
|---|---|---|
| 10 fixture raw `_count` | 10 | Kiểm observe/missed events/reset |
| Bucket `le="0.3"` tổng | 7 | Kiểm bounds/units/label grouping |
| Bucket `+Inf` tổng | 10 | Kiểm histogram structure |
| `_sum` tổng | 3.14s (với sai số float nhỏ) | Kiểm milliseconds/seconds |
| Count `ok`/`error` | 7/3 | Kiểm outcome semantics |
| Latency-only batch | 70% | Kiểm numerator/denominator |
| Good-and-fast batch | 50% | Kiểm result filter |
| Success-only latency | ≈71.43% | Kiểm conditional population |
| Rule unit test latency | 0.7 | Kiểm `rate`/`sum`/le |
| Rule unit test good-fast | 0.5 | Kiểm result & total denominator |
| Rule unit test throughput | 1/6 req/s | Kiểm fixture interval |
| Lab Target | `up=1` | Kiểm config/network/exposition |
| Streaming ratio sau nhiều scrapes | Gần 0.70 và 0.50 | Kiểm replay/time windows |
| Idle/no traffic | Undefined/no-data cho ratio | Không zero-fill bừa |
| Schema qua replicas | Có bucket 0.3 ở tất cả | Chặn rollout/schema migration |
| No secrets/unbounded labels | PASS | Sửa instrumentation/policy |

### 19.7. Thang đánh giá gợi ý cho người hướng dẫn

| Hạng mục | Điểm tối đa | Tiêu chí |
|---|---:|---|
| SLI contract/population | 15 | Chỉ rõ latency-only/good-fast, windows, no-data |
| Histogram design | 20 | Exact 0.3 bound, units, label budget, invariants |
| Instrumentation + raw fixture | 20 | Chạy được ở lab, raw 7/10, 5/10, count/sum đúng |
| Prometheus + PromQL | 20 | Scrape health, rate-before-sum, ratios chính xác |
| Rules + tests | 15 | Golden promtool fixtures, no-traffic/volume gate |
| Dashboards/runbook/rollout | 10 | Grafana units/health, canary, migration |
| **Tổng** | **100** | Nghiệm thu khi phần quan trọng có evidence |

Chấm theo **kết quả và bằng chứng** chứ không dựa vào số dòng code hoặc ảnh chụp một panel đẹp. Nếu không thể chạy lab do môi trường thiếu Prometheus/pip, cần ghi rõ `NOT_RUN` và vẫn có thể chấm bài thiết kế/số học/unit test trên giấy; không tuyên bố integration PASS.

### 19.8. Mẫu báo cáo cuối của người học

~~~text
Project: checkout histogram threshold SLI
Owner / UTC / branch:
Requirement: completed requests <=300ms / 99% over 30d
Interpretation: latency-only vs good-and-fast
Exporter/Prometheus/client library versions:
Classic buckets and labels:
Fixture raw _bucket[0.3], +Inf, _count, _sum:
Expected and actual ratios (batch):
Scrape URL / up / lastError:
Rate windows and streaming evidence:
Recording rule + promtool test results:
Grafana panels / SLO & traffic states:
Zero-traffic handling:
Cardinality estimate and actual sample budget:
Native histogram considerations:
Known uncertainty / WARN / NOT_RUN:
Canary and rollback:
Final decision: PASS / FAIL / PARTIAL
~~~

## 20. Tổng kết và tài liệu tham khảo chính thức

### 20.1. Năm nguyên tắc không được quên

**(1) Chọn bucket theo ngưỡng cần kiểm chứng.** Một classic histogram có `le="0.3"` cho phép đếm observation ≤300ms; histogram chỉ có 0.2 và 0.5 không trả lời chính xác.

**(2) Tỷ lệ đúng là numerator/denominator của cùng population trong cùng window.** Với fixture: latency-only 7/10, good-and-fast 5/10, success-only 5/7. Các con số không thay thế nhau.

**(3) Rate trước, sum sau.** Khi cộng nhiều replicas hoặc xử lý Counter resets, dùng `sum(rate(_bucket)) / sum(rate(_count))`, không average per-instance ratios.

**(4) Zero traffic hoặc mất metrics không đồng nghĩa SLO fail/pass.** Có trạng thái quan sát độc lập và alert `up`/absence.

**(5) Code, rules, tests, Grafana và remote backend phải chia sẻ một metric contract.** Một dashboard P95 đẹp không cứu một instrumentation bỏ lỗi 500 hoặc một histogram dùng sai milliseconds/seconds.

### 20.2. Tài liệu tham khảo

1. [Prometheus — Histograms and Summaries: thiết kế SLI fractions, buckets, native histograms](https://prometheus.io/docs/practices/histograms/)
2. [Prometheus — Metric Types: Counter/Gauge/Histogram/Summary, classic vs native](https://prometheus.io/docs/concepts/metric_types/)
3. [Prometheus — Understanding Metric Types: cumulative histogram buckets](https://prometheus.io/docs/tutorials/understanding_metric_types/)
4. [Prometheus — PromQL Functions: rate, increase, histogram_quantile, histogram_fraction](https://prometheus.io/docs/prometheus/latest/querying/functions/)
5. [Prometheus — PromQL Operators: sum by, binary operations, vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
6. [Prometheus — Querying Basics: selectors, range windows và sample types](https://prometheus.io/docs/prometheus/latest/querying/basics/)
7. [Prometheus — Defining Recording Rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
8. [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
9. [Prometheus — Unit Testing for Rules: promtool test rules syntax](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
10. [Prometheus — Promtool CLI: check config, check rules, test rules, check metrics](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
11. [Prometheus — Configuration: scrape jobs, rule files, metric relabeling, limits](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
12. [Prometheus — HTTP API: Targets, status/config, queries, rules](https://prometheus.io/docs/prometheus/latest/querying/api/)
13. [Prometheus — Exposition Formats: text, OpenMetrics, protobuf, Content-Type](https://prometheus.io/docs/instrumenting/exposition_formats/)
14. [Prometheus — Instrumentation Best Practices: online serving systems](https://prometheus.io/docs/practices/instrumentation/)
15. [Prometheus — Metric and Label Naming: units, cardinality, label dimensions](https://prometheus.io/docs/practices/naming/)
16. [Prometheus — Data Model: time-series identity](https://prometheus.io/docs/concepts/data_model/)
17. [Prometheus — Jobs and Instances: up, scrape samples, scrape duration](https://prometheus.io/docs/concepts/jobs_instances/)
18. [Prometheus — Native Histograms Specification](https://prometheus.io/docs/specs/native_histograms/)
19. [Prometheus — Storage: TSDB and retention](https://prometheus.io/docs/prometheus/latest/storage/)
20. [Prometheus — Remote Write Tuning](https://prometheus.io/docs/practices/remote_write/)
21. [Prometheus Python Client — Official GitHub](https://github.com/prometheus/client_python)
22. [Prometheus Python Client — Histogram Documentation](https://prometheus.github.io/client_python/instrumenting/histogram/)
23. [Grafana — Prometheus Data Source](https://grafana.com/docs/grafana/latest/datasources/prometheus/)
24. [Grafana — Standard Field Options: units/thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
25. [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)

### 20.3. Phạm vi phiên bản và kiểm chứng

Nội dung tham khảo Prometheus/PromQL/client libraries/Grafana được đối chiếu ngày **06/12/2026**. Tên flags, HTTP content negotiation, native histogram feature support, `histogram_fraction` behavior, `promtool` syntax và client library serialization có thể thay đổi theo phiên bản; trước production, kiểm **Prometheus version, promtool --help, client library release, scrape protocol, remote backend/Grafana compatibility**.

Đồ án này cung cấp **mã nguồn và lệnh để người học tự chạy trong lab**; không phải một bản ghi triển khai hay kết quả runtime đã được thực thi. Những kết quả số học 70%/50%/71.43%, bucket counts và rule test expectations là **kỳ vọng được suy từ fixture công khai trong bài**. Khi học viên chạy lab, họ cần đính kèm thực tế của chính mình và phân biệt PASS với NOT_RUN. Không có thao tác lên Prometheus production, Kubernetes cluster, TSDB hoặc remote write thật nào được thực hiện khi biên soạn bài học.
