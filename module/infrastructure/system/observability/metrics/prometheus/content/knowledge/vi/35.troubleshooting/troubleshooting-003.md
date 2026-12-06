# Metric không xuất hiện do chưa phát sinh, sai tên hoặc bị lọc sau scrape

## 1. Tình huống: dashboard báo “No data” nhưng ứng dụng và Prometheus vẫn xanh

Một ứng dụng thanh toán có exporter hoạt động tại `/metrics`. Prometheus Target UI hiển thị `UP`. Dashboard Grafana lại không tìm thấy counter `payment_attempts_total`:

~~~promql
sum(rate(payment_attempts_total{service="checkout"}[5m]))
~~~

Nhóm trực vận hành đưa ra ba giả thuyết rất khác nhau:

1. **Chưa phát sinh:** ứng dụng chưa xử lý lần thanh toán nào từ khi khởi động nên thư viện instrumentation chưa tạo time series tương ứng.
2. **Sai tên hoặc selector:** exporter đã xuất `checkout_payment_attempts_total`, trong khi dashboard hỏi `payment_attempts_total`, hoặc label thực là `job="checkout-api"` chứ không phải `service="checkout"`.
3. **Bị lọc sau scrape:** Prometheus đã tải được payload chứa metric, nhưng `metric_relabel_configs` loại series khỏi TSDB trước khi nó có thể được truy vấn.

Nếu chỉ nhìn `up==1`, cả ba trường hợp đều có thể giống nhau. Nhưng **bản chất lỗi và cách sửa khác nhau**. Bài học trình bày cách dựng **chuỗi bằng chứng** từ code instrumentation, HTTP payload, scrape target, relabeling, TSDB, PromQL đến recording rules/Grafana, thay vì đoán hoặc tắt hàng loạt filters.

Bài nằm trong chương **Xử lý sự cố** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Phạm vi module gồm dữ liệu chuỗi thời gian, scrape, service discovery, relabeling, PromQL, nhãn, recording/alerting rules, TSDB, Grafana, hiệu năng và cardinality. Chủ đề này tập trung vào ba nguyên nhân được nêu trong tiêu đề, đồng thời chỉ ra các sự cố kế cận cần loại trừ để không chẩn đoán nhầm.

### 1.1. Sau bài học, bạn sẽ làm được gì?

1. Phân biệt **metric family có metadata nhưng chưa có sample**, sample bằng **0** và time series **không tồn tại**.
2. Nhận diện instrumentation tạo series theo sự kiện, đặc biệt counters/histograms có labels.
3. Tra cứu tên metric chính xác, namespace/subsystem, tên được exporter expose, các suffix của histogram/summary và thay đổi API client library.
4. Điều tra label matchers khiến PromQL trả vector rỗng dù series tồn tại.
5. Đối chiếu **payload trước ingestion** với **samples được lưu sau metric relabeling**.
6. Xác định đúng khác biệt giữa target `relabel_configs`, `metric_relabel_configs` và `write_relabel_configs`.
7. Phân biệt metric chưa phát sinh với metric stale, chưa đủ samples cho `rate()`, query sai time range hoặc recording rule chưa đánh giá.
8. Sử dụng `/api/v1/targets`, `/api/v1/query`, `/api/v1/series`, `/metrics` và các self-metrics `scrape_samples_*` để khoanh vùng.
9. Hoàn thành lab cô lập tạo ra **ba lỗi có chủ đích** rồi chứng minh nguyên nhân bằng evidence.
10. Đề xuất giải pháp instrumentation/config phù hợp, không che No data bằng số 0 sai ngữ nghĩa hoặc gây bùng nổ cardinality.

### 1.2. Quy ước an toàn

Các lệnh `curl` và PromQL trong bài dùng endpoint sandbox/URL minh họa. **Không gửi secret/token, customer ID, metric payload chứa PII lên chat hoặc ticket**. Không đổi `metric_relabel_configs`, xóa dữ liệu TSDB, restart collectors production hoặc kích hoạt giao dịch thật chỉ để “cho metric xuất hiện”. Lab dùng số liệu nhân tạo và chỉ bind host port vào `127.0.0.1`. Những cấu hình trong bài cần được đối chiếu với phiên bản Prometheus, exporter và client library đang vận hành.

## 2. Mental model: metric chỉ truy vấn được sau khi vượt qua những lớp nào?

### 2.1. Đường dữ liệu từ code đến biểu đồ

~~~mermaid
flowchart LR
    EVENT["Code / sự kiện ứng dụng"] --> REG["Registry / Collector"]
    REG --> ENDPOINT["Exporter HTTP /metrics"]
    ENDPOINT --> SD["Discovery + target relabel"]
    SD --> SCRAPE["Prometheus scrape + parse"]
    SCRAPE --> MREL["metric_relabel_configs"]
    MREL --> TSDB["Local TSDB / Head + blocks"]
    TSDB --> QUERY["PromQL / recording rules"]
    QUERY --> GRAF["Grafana dashboard"]
    SCRAPE --> UP["up + scrape self-metrics"]
~~~

Nếu thiếu metric tại biểu đồ, cần xác định **lớp đầu tiên mà metric không còn tồn tại**. Suy luận dựa trên thứ tự:

| Bước | Cần có gì? | Nguồn chứng cứ gần nhất |
| --- | --- | --- |
| 1. Instrumentation | Collector/metric được đăng ký và tạo sample | Code, library registry tests, exporter unit tests |
| 2. HTTP exposition | Response `/metrics` chứa tên/labels/sample | `curl` đúng endpoint từ vùng mạng scrape |
| 3. Target selection | Target nằm trong active scrape pool | `/targets`, `/service-discovery`, SD/relabel configs |
| 4. HTTP scrape/parser | Endpoint 2xx, format hợp lệ, scrape không fail | `up`, target lastError, scrape duration |
| 5. Metric relabeling | Sample không bị drop/label rewrite | `scrape_samples_scraped` vs `scrape_samples_post_metric_relabeling`, effective config |
| 6. Local TSDB | Sample có series identity/timestamp ở query time | Bare metric PromQL, `/series`/`/labels` có time scope |
| 7. Query/rule | Name, matchers, functions, time range đúng | Expression browser, API, `/rules` |
| 8. Grafana | Datasource, range/step/variables đúng | Explore, Query inspector, panel datasource |

### 2.2. `up=1` chứng minh điều gì?

Prometheus tạo series `up` cho **target scrape**:

~~~promql
up{job="checkout-api",instance="checkout:8080"}
~~~

Thông thường:

- `1`: lần scrape gần nhất của target **thành công**.
- `0`: target vẫn được biết tới nhưng scrape lỗi.
- **Không có series:** target chưa từng được chọn, đã biến mất khỏi discovery, khác label/Prometheus hoặc đã stale.

**`up=1` không chứng minh metric bạn tìm đã được expose**. Exporter hoàn toàn có thể trả HTTP 200 với một metric `process_start_time_seconds` mà không có `payment_attempts_total`. `up` được Prometheus tạo ở bước scrape, **không phải metric do exporter cung cấp**, và không bị loại bởi `metric_relabel_configs` như samples từ exporter.

### 2.3. Không thấy tại một thời điểm khác không có lịch sử

~~~text
T0  app khởi động; chưa expose counter event-driven
T1  có giao dịch; exporter tạo series; Prometheus scrape thành công
T2  app restart; counter về zero hoặc chưa tạo series mới
T3  exporter bị drop khỏi discovery; series cũ stale
T4  một người query 5m hoặc 24h sau
~~~

Một instant query tại T4 có thể rỗng dù một range query tại T1 trả samples. Ngược lại, metric hiện tại có mặt không chứng minh **toàn bộ khoảng range lịch sử** đầy đủ. Khi chẩn đoán, luôn ghi **evaluation timestamp**, query range, step và thời điểm scrape cuối.

### 2.4. Phân biệt “không có metric” với “không có dữ liệu ở query”

Một PromQL selector có thể trả vector rỗng vì:

- Metric **không bao giờ được expose**.
- Metric đã expose nhưng **chưa được scrape**.
- Scrape fail toàn target.
- Metric bị **drop sau scrape**, hoặc sample bị từ chối do limits/format errors.
- Metric từng tồn tại nhưng **stale/outside lookback**.
- Label matcher sai, chẳng hạn `service="checkout"` không tồn tại.
- Query vào **Prometheus instance/tenant** không lưu series đó.
- Function/aggregation cần đủ lịch sử; ví dụ `rate(counter[5m])` thường cần ít nhất hai samples.
- Recording rule chưa chạy, rule name không trùng hoặc evaluation lỗi.
- Grafana đang dùng datasource/range/variables khác Expression browser.

Việc xác định **“đã từng xuất hiện ở /metrics?”** và **“đã từng vào local TSDB?”** là cặp câu hỏi phân nhánh quan trọng nhất.

## 3. Bước 0 — Khoanh vùng bằng bốn truy vấn và một HTTP request

### 3.1. Chỉ dùng đúng Prometheus và đúng timestamp

Trong incident, ghi:

~~~text
Prometheus URL/query backend:
Datasource/tenant/cluster:
Metric name người dùng hỏi:
Expected job/instance/namespace/service:
Lúc bắt đầu sự cố (UTC):
Timestamp đang query:
Time range:
Owner exporter / scrape config:
~~~

Khi có Prometheus HA/shards, mỗi instance có thể giữ tập series khác nhau; truy vấn một shard không được suy thành kết luận toàn hệ thống. Với remote storage, federation và recording rules, phải biết dữ liệu nào được query engine thực sự truy cập.

### 3.2. Tìm metric **không có matcher** trước

~~~promql
payment_attempts_total
~~~

Nếu có series, **metric có tồn tại trong query scope tại thời điểm đó**; chuyển sang kiểm tra labels. Nếu không có, **chưa thể kết luận exporter chưa xuất**; cần xem payload và scrape/relabel path.

### 3.3. Đọc target health

~~~promql
up{job="checkout-api"}
~~~

So với job/instance trên `/targets`, tránh để một metric cùng tên trong target khác làm nhầm. `up=1` chỉ xác nhận scrape hiện hành, `up=0` đưa bạn sang lớp target/network/parser; không có `up` yêu cầu kiểm tra discovery hoặc label selector.

### 3.4. Tìm tên gần giống trong registry API

HTTP API Prometheus:

~~~bash
curl --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/label/__name__/values'
~~~

Endpoint này có thể trả **rất nhiều tên** trong production. Hạn chế bằng thời gian và lọc **ở client** khi đã nhận response phù hợp; nếu hệ thống lớn, dùng UI metrics explorer/metadata API được phép. Một số API cung cấp `start`/`end` và `match[]` tùy endpoint/version; không mặc định mọi version đều hỗ trợ cùng bộ filter.

Tìm các biến thể hợp lý:

~~~text
payment_attempts_total
checkout_payment_attempts_total
payments_attempts_total
payment_attempts
payment_duration_seconds_count
payment_duration_seconds_sum
payment_duration_seconds_bucket
~~~

Không tự đổi tên metric production chỉ vì query cũ đang rỗng. Xác nhận tên trong **payload exporter**, **client library implementation** và **metric contract**.

### 3.5. Đọc payload thực từ đúng network namespace

Ví dụ từ môi trường có quyền hợp lệ:

~~~bash
curl --fail --silent --show-error \
  'http://checkout:8080/metrics'
~~~

Kiểm tra status, đúng port/path, TLS/auth và phần text exposition. Đừng dùng browser laptop nhìn được endpoint khác với target Prometheus scrape: service mesh, ingress, auth proxy, canary deployments và Pod replicas có thể cho payload khác nhau.

**Nguyên tắc:** nếu exporter **không có sample** bạn tìm, ưu tiên điều tra instrumentation/điều kiện phát sinh; nếu exporter **có sample** mà Prometheus không thấy, ưu tiên scrape/relabeling/ingestion/query scope.

## 4. Nguyên nhân A — Metric chỉ được tạo khi sự kiện đầu tiên phát sinh

### 4.1. Đăng ký metric family khác tạo time series

Nhiều client libraries cho phép đăng ký một `CounterVec`/`HistogramVec` mà **chưa khởi tạo child series cho từng label tuple**. Ví dụ server xử lý requests nhưng chỉ gọi increment sau khi xảy ra lỗi:

~~~text
Metric family: checkout_payment_failures_total
Labels: method, payment_provider
Sự kiện: increment khi thanh toán thất bại
~~~

Nếu chưa từng có lỗi cho tuple `{method="POST",payment_provider="sandbox"}`, series cho tuple đó có thể **chưa tồn tại**, không phải có value 0. Với Counter không labels, thư viện có thể khởi tạo sample ở 0 ngay khi đăng ký; hành vi còn tùy language/client/library và kiểu collector.

### 4.2. Mã minh họa Python client

~~~python
from prometheus_client import Counter, generate_latest

failed_payments = Counter(
    "checkout_payment_failures",
    "Total payment failures by method and provider.",
    ["method", "provider"],
)

# Chưa gọi labels(...): thường chưa có child series được xuất.
# Khi một lỗi cụ thể được ghi:
failed_payments.labels(method="POST", provider="sandbox").inc()

# Sau đó exposition có checkout_payment_failures_total{...} 1.
print(generate_latest().decode("utf-8"))
~~~

Python client Prometheus truyền thống thêm suffix `_total` cho Counter trong exposition; metadata/help output có thể có thêm `_created` tùy phiên bản/thiết lập. **Kiểm tra output thực** chứ không suy tên chỉ từ biến Python.

### 4.3. Ba trạng thái về mặt ngữ nghĩa

| Trạng thái | PromQL selector | Ý nghĩa |
| --- | --- | --- |
| Counter child chưa tạo | Vector rỗng | Không có time series cho tuple |
| Counter child đã initialize ở 0 | Sample value 0 | Series tồn tại; chưa increment kể từ init |
| Counter child đã increment và scrape | Sample value dương (hoặc về 0 khi restart) | Có samples theo thời gian |

Với business data, **không được tùy tiện thay “không biết/chưa có metric” thành 0**. Đôi khi 0 nghĩa đúng “không có sự kiện”; đôi khi nguồn bị lỗi và không có quan sát.

### 4.4. Khởi tạo label tuples hữu hạn khi có ý nghĩa

Với tập label values hữu hạn, có thể tạo child ở 0 khi startup:

~~~python
METHODS = ("GET", "POST")
PROVIDERS = ("sandbox", "internal")

for method in METHODS:
    for provider in PROVIDERS:
        failed_payments.labels(method=method, provider=provider)
~~~

Trước khi làm:

- Xác định **tất cả tuple thực sự có ý nghĩa**, không giả định mọi tổ hợp đều hợp lệ.
- Tránh enumerate customer/user/request IDs hoặc nhãn vô hạn; tạo tất cả tổ hợp có thể **nổ cardinality**.
- Đảm bảo metric zero tương ứng đúng hợp đồng nghiệp vụ; không che trạng thái collector chưa sẵn sàng.
- Kiểm tra client lib có tự tạo sample 0 khi truy cập `labels(...)` không và có hỗ trợ remove/reset child không.

Đối với histogram, pre-initialize child tương tự có thể xuất nhiều bucket series cho mỗi tuple; cân nhắc footprint trước khi làm.

### 4.5. Instrumentation thường “lười” theo đường code

Một metric chỉ xuất ở nhánh exception/timeout, scheduled job chưa chạy, feature flag chưa bật hoặc một code path chưa được gọi. Các ví dụ:

~~~text
retry_attempts_total       → chỉ xuất khi retry lần đầu
cache_evictions_total      → chỉ xuất khi có eviction
batch_job_runs_total       → chỉ xuất khi job hoàn tất
http_requests_total{route="/new"} → route chưa có request
queue_processing_seconds_bucket{queue="X"} → collector chưa observe
~~~

**Không suy “tổng requests đã bằng 0” từ absence của một labeled child** nếu SDK chưa tạo child. Có thể tạo **readiness/initialization metric riêng** hoặc kiểm tra process build/version để phân biệt “chưa phát sinh event” với “instrumentation code không được chạy”.

### 4.6. Không dùng giao dịch thật để “ép metric xuất hiện”

Khi debug production:

- Đọc code/exporter/test environments để xác định chỗ tạo sample.
- Dùng **synthetic request được phép** trong sandbox hoặc một endpoint canary có opt-in.
- Nếu cần, tạo test data ẩn danh theo quy trình, không thực hiện giao dịch thật/hủy thanh toán để thử metric.
- Xác minh counter tăng và Prometheus scrape được từ đúng exporter replica.
- Thêm unit test cho trường hợp chưa phát sinh và đã phát sinh.

Khi metric là **required SLI** (ví dụ error counter), một họ metric có labels ổn định được initialize hợp lý sẽ giảm nhầm lẫn; nhưng còn phải đo coverage và tránh drop/missing data ở các bước khác.

## 5. Nguyên nhân B — Tên metric hoặc nhãn trong truy vấn không trùng với sample

### 5.1. Tên trong code, tên exposition và tên đã lưu là ba thứ phải đối chiếu

Ví dụ nhóm ứng dụng ghi:

~~~python
requests = Counter(
    "checkout_payment_attempts",
    "Payment attempts.",
    ["result"],
)
~~~

Trong cách đặt tên Counter của Python client Prometheus phổ biến, exporter expose metric:

~~~text
# HELP checkout_payment_attempts_total Payment attempts.
# TYPE checkout_payment_attempts_total counter
checkout_payment_attempts_total{result="ok"} 12
~~~

Khi query:

~~~promql
# Đúng theo exposition minh họa:
checkout_payment_attempts_total

# Sai nếu metric được expose bằng tên ở trên:
payment_attempts_total
~~~

**Không phỏng đoán metric prefix từ biến trong code.** Namespace, subsystem, exporter naming conventions, OpenMetrics compatibility và phiên bản SDK có thể ảnh hưởng tên expose. Đọc **dòng sample**, không chỉ HELP/TYPE, rồi đối chiếu với API `__name__` trong TSDB.

### 5.2. Histogram cổ điển không lưu một series duy nhất

Histogram truyền thống:

~~~text
http_request_duration_seconds_bucket{le="0.1"} 12
http_request_duration_seconds_bucket{le="0.5"} 41
http_request_duration_seconds_bucket{le="+Inf"} 50
http_request_duration_seconds_sum 8.6
http_request_duration_seconds_count 50
~~~

Tương ứng:

~~~promql
# Số observations/s:
rate(http_request_duration_seconds_count[5m])

# Tổng thời gian quan sát/s:
rate(http_request_duration_seconds_sum[5m])

# Ước lượng p95 với classic histogram:
histogram_quantile(
  0.95,
  sum by (le, job) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

**Lỗi thường gặp:** chỉ query `http_request_duration_seconds` trên một classic histogram rồi kết luận metric mất. Với **native histograms**, sample có thể nằm dưới **tên metric gốc** theo native histogram semantics, không có cùng mô hình per-bucket series `_bucket` như classic. Đối chiếu exposition format, feature/SDK version và kiểu sample; không suy “histogram nào cũng phải có `_bucket`”.

### 5.3. Summary, Gauges, Counters và naming suffix

| Metric type/kiểu exposition | Tên có thể thấy | Đọc nhầm thường gặp |
| --- | --- | --- |
| Counter | `foo_total` | Truy vấn `foo` hoặc thêm `_total_total` |
| Gauge | `queue_depth` | Tự thêm `_total` dù không phải Counter |
| Classic histogram | `latency_seconds_bucket`, `_sum`, `_count` | Hỏi tên family trần trong PromQL |
| Summary | `latency_seconds{quantile="0.95"}` khi client xuất quantiles, cùng `_sum`/`_count` | Coi quantile client-side là bucket histogram |
| Native histogram | Base metric name với sample kiểu histogram | Tìm `_bucket` mà không tồn tại |

Tên metric và suffix của native histogram/counter trong text exposition có những chi tiết tương thích OpenMetrics/Prometheus thay đổi theo phiên bản. **Nguồn sự thật là series thực tại exporter và TSDB của version đang chạy.**

### 5.4. Label matcher mới là nguyên nhân, dù metric name đúng

Giả sử exporter/TSDB có:

~~~text
checkout_payment_attempts_total{
  job="checkout-payments",
  instance="checkout-2:8080",
  route="/payments/{id}",
  result="ok"
} 12
~~~

Nhưng dashboard query:

~~~promql
checkout_payment_attempts_total{
  job="payments",
  route="/payments/123",
  status="200"
}
~~~

Vector rỗng vì:

- `job` thực là `checkout-payments`.
- `route` chứa **route template**, không chứa path đã gắn ID.
- Không có label `status`, mà dùng `result`.

**Cách xác minh không phá dữ liệu:**

~~~promql
# Bước 1: bỏ hết label matchers.
checkout_payment_attempts_total

# Bước 2: thêm từng matcher đã thấy thật.
checkout_payment_attempts_total{job="checkout-payments"}

# Bước 3: giới hạn kết quả phục vụ điều tra.
checkout_payment_attempts_total{
  job="checkout-payments",
  result="ok"
}
~~~

Khi xóa matchers trên TSDB lớn, hãy dùng **time range ngắn** và giới hạn query/query result phù hợp để tránh tải rất nhiều series. Một query không có matchers có thể vượt query budget; ưu tiên kiểm tra từ `/metrics` hoặc `/series` có label matchers hẹp nếu biết job.

### 5.5. PromQL regex matchers và tên label sai

Prometheus dùng matcher:

~~~promql
http_requests_total{status=~"5.."}

http_requests_total{status!="200"}

http_requests_total{route!~"/health|/ready"}
~~~

Chú ý:

- Regex matchers được **anchored** cho toàn label value theo PromQL semantics; `"foo"` không tự match `"foobar"`.
- `=~` dùng regex, `=` so khớp chính xác.
- Matcher âm đối với label không có có thể match rộng ngoài dự kiến (tương tác empty label value). Không dùng bất cẩn cho data isolation hoặc absence diagnosis.
- Trong query selector có nhãn không tồn tại, `label=""` có thể match cả series thiếu nhãn theo PromQL matching semantics, tùy matcher; đừng suy nó chứng minh label thực sự tồn tại.

Ví dụ label `http_status` không có trong exporter nhưng dashboard dùng `status`: thay regex không giải quyết được, phải kiểm tra actual label keys.

### 5.6. Đổi tên metric là đổi hợp đồng chuỗi thời gian

Một lần deploy đổi:

~~~text
old: app_requests_total
new: http_server_requests_total
~~~

Khi đó dashboard/rules cũ vẫn query old metric và nhận empty vector sau khi old series stale. Metrics mới **không tự nối vào lịch sử cũ**, vì `__name__` là một phần của series identity. Cần:

1. Version metric contract và thông báo consumers.
2. Dual emit/record hai tên trong giai đoạn chuyển tiếp nếu khả thi, với kiểm soát cardinality và không double count.
3. Chuyển queries/rules/dashboards theo canary.
4. Đo parity, time gaps và rollback.
5. Kiểm tra retention: old data có thể còn ở historical range.

Không dùng `label_replace`/đổi tên tại dashboard để gọi đó là sửa instrumentation; nó chỉ thay query outputs, không sửa dữ liệu đã lưu.

### 5.7. Nhãn có thể bị đổi bởi relabeling

Một metric tồn tại, nhưng scrape config sửa labels:

~~~yaml
metric_relabel_configs:
  - source_labels: [endpoint]
    target_label: route
    action: replace
~~~

Nếu nguồn xuất `endpoint="/health"`, TSDB có thể nhận thêm `route="/health"`; nếu cấu hình dùng `labeldrop`, `labelkeep` hoặc `replace` với nhãn nguồn sai, matcher trong dashboard có thể không còn chính xác. Một số relabel rules chỉ hoạt động nếu source label tồn tại; output còn phụ thuộc action, regex và missing labels.

Để chẩn đoán, so **nhãn trong exporter response** với **nhãn trong PromQL raw selector**, đặc biệt các labels `job`, `instance`, `namespace` và `environment` đã được target relabel.

## 6. Nguyên nhân C — Metric bị lọc sau scrape bởi `metric_relabel_configs`

### 6.1. Thứ tự các lớp relabeling quyết định ý nghĩa

~~~text
Kubernetes/file/static SD target labels
       ↓
relabel_configs (target relabeling: chọn/sửa target labels)
       ↓
HTTP request /metrics + parse samples
       ↓
metric_relabel_configs (lọc/sửa sample labels trước local ingestion)
       ↓
Local TSDB
       ↓
recording rules / PromQL
       ↓
remote_write queue
       ↓
write_relabel_configs (lọc/sửa samples cho remote destination)
       ↓
Remote storage
~~~

**Hậu quả:**

- `relabel_configs` có thể **drop target trước khi scrape**: target không thành active scrape hoặc bị drop ở service discovery.
- `metric_relabel_configs` có thể **drop từng sample đã scrape**: target vẫn `up=1` nhưng metric không vào local TSDB.
- `write_relabel_configs` **chỉ ảnh hưởng samples gửi ra remote write**, không xóa sample đã lưu local. Nếu Prometheus local query được nhưng remote backend không thấy, đây là điểm cần kiểm tra.

Trong trường hợp `metric_relabel_configs` drop toàn bộ exporter series, tự động generated `up`/scrape metrics vẫn có thể hiện diện. Đây là dấu hiệu nhận diện quan trọng.

### 6.2. Cấu hình drop theo tên

~~~yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ["checkout:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'checkout_payment_attempts_total'
        action: drop
~~~

Sau khi scrape, sample tên `checkout_payment_attempts_total` match regex và **bị loại trước ingestion**. Dashboard không có series, dù:

~~~bash
curl --fail --silent --show-error 'http://checkout:8080/metrics'
~~~

đã có sample ấy. Regex trong relabeling mặc định anchored vào **toàn chuỗi**, nên `regex: 'checkout_payment_attempts'` không tự match `checkout_payment_attempts_total`.

### 6.3. `keep` có thể vô tình loại một metric mới

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'up|process_.*|http_.*'
    action: keep
~~~

Rule này giữ những exporter sample names match regex, loại những names khác như `checkout_payment_attempts_total`. Auto-generated `up` được tạo sau metric relabel stage; việc ghi `up` vào allowlist không có tác dụng chọn exporter `up` (nếu có) theo cách người dùng thường hiểu. **Không coi ví dụ keep-list là bộ lọc production chuẩn**, nó chỉ minh họa một failure mode.

### 6.4. `labeldrop`/`labelkeep` có thể làm đổi series identity

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: 'pod|container'
~~~

Khi bỏ các nhãn tạo phân biệt series, hai series khác nhau có thể thành **cùng labelset**, gây duplicate sample/ingestion error nếu cùng scrape timestamp. Không mặc định `labeldrop` chỉ “giảm cardinality an toàn”; cần thiết kế aggregation thực sự (recording rule/collector) khi muốn gộp giá trị, thay vì xóa nhãn phân biệt mà không cộng mẫu.

### 6.5. Regex có thể match sai do nối nhiều source labels

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__, job]
    separator: ';'
    regex: 'demo_.*;sandbox'
    action: drop
~~~

`source_labels` được nối bằng `separator` rồi áp regex. Một người sửa `separator`, job label hoặc nguồn `job` có thể làm filter match ít/nhiều hơn dự kiến. Hãy ghi lại effective target labels và thực hiện relabel simulation/test trong môi trường staging khi filters phức tạp.

### 6.6. Bằng chứng số lượng samples trước/sau lọc

Prometheus tạo các per-target metrics như:

~~~promql
# Số samples đọc trong lần scrape gần nhất (từ payload).
scrape_samples_scraped{job="checkout-api"}

# Số samples sau metric relabeling trong lần scrape gần nhất.
scrape_samples_post_metric_relabeling{job="checkout-api"}

# Chênh lệch, không nhất thiết chỉ do một rule cụ thể.
scrape_samples_scraped{job="checkout-api"}
-
scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

Nếu chênh lệch dương: **có samples bị loại ở metric relabeling** (trong triển khai phổ biến). Nhưng đừng suy “metric đang tìm chắc chắn bị drop” chỉ từ tổng chênh lệch; một rule khác có thể loại metric khác. Cần đối chiếu **tên + effective config + exporter payload**.

Không dùng `rate(scrape_samples_scraped[5m])` để đo samples/s: đây thường là Gauge biểu thị **số mẫu của mỗi scrape**, không phải Counter tích lũy. Nếu cần ingestion rate, dùng counter self-metrics tương ứng với version đang chạy, ví dụ `prometheus_tsdb_head_samples_appended_total` hoặc một backend ingestion counter được kiểm chứng, chứ không `rate()` trên scrape Gauge.

### 6.7. Nếu `scrape_samples_scraped` bằng 0 nhưng `up=1`

Có thể exporter trả HTTP 200 nhưng không có **bất kỳ sample exposition** nào, hoặc exporter response chỉ có HELP/TYPE metadata mà không có sample lines. Đây **không nhất thiết do metric relabel drop**. Hãy đọc raw payload trước.

Nếu `scrape_samples_scraped` dương và `scrape_samples_post_metric_relabeling` = 0, **rất có thể** allow/drop filters loại toàn bộ exporter samples. Kiểm tra sample families, effective `metric_relabel_configs` và target labels.

### 6.8. Khắc phục an toàn

1. Xác định filter nào match đúng `__name__` và labels đang bị mất.
2. Kiểm tra ai/thay đổi GitOps/Helm values nào áp filter.
3. Ước lượng cardinality/samples/s nếu cho phép metric trở lại.
4. Sửa **tối thiểu** rule đúng job/namespace; không gỡ toàn bộ metric relabeling trên production.
5. Validate `promtool check config` và thực hiện canary trên staging.
6. Sau reload/rollout, so `scrape_samples_*` và query bare metric ở **scrape mới**.
7. Xác minh recording/alerting rules đã nhìn thấy data mới, nhưng lịch sử cũ bị lọc **không tự backfill**.
8. Ghi hậu kiểm để metric required không bị loại ở lần thay filter sau.

Đừng dùng đường admin API của Prometheus để xóa dữ liệu vì một metric thiếu; hành động xóa TSDB **không tạo lại samples đã bị drop**.

## 7. Không phải mọi sự cố thiếu metric đều thuộc ba nguyên nhân chính

### 7.1. Target bị loại trước scrape

Ví dụ:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: 'production'
    action: keep
~~~

Nếu target ở namespace `staging`, nó có thể **không được scrape**. Trong `/service-discovery` nó có thể nằm ở `Dropped Targets`, còn `up` không xuất hiện cho dropped target. Hãy phân biệt điều này với `metric_relabel_configs`, nơi target vẫn active/`up=1`.

### 7.2. Endpoint sai, permission lỗi hoặc payload invalid

Nếu exporter có metric nhưng Prometheus không lấy được:

- Sai `scheme`/`metrics_path`/port hoặc DNS.
- TLS CA/SAN không đúng, credentials hết hạn, HTTP 401/403/404/5xx.
- Timeout, response body quá lớn, gzip/parser lỗi.
- Exposition text không hợp lệ, duplicate metric families, invalid names/labels hoặc timestamp handling.
- Scrape sample/label/body limits vượt giới hạn.

Khi scrape **thất bại**, `up=0` và `/targets` thường có `lastError` hữu ích. Một target `up=0` **không chứng minh metric bị metric-relabel drop**. Ưu tiên sửa scrape connectivity/format trước.

### 7.3. `sample_limit`/`label_limit` khác drop một metric

Ví dụ:

~~~yaml
scrape_configs:
  - job_name: heavy-exporter
    static_configs:
      - targets: ["heavy:8080"]
    sample_limit: 20000
    label_limit: 30
~~~

`sample_limit` là giới hạn mẫu sau metric relabeling trên một scrape; nếu vượt giới hạn, **toàn scrape có thể bị coi thất bại**, không phải chỉ cắt đúng những sample cuối theo thứ tự. Các giới hạn labels cũng có thể khiến scrape fail. Cần xem `up`, target `lastError` và scrape metrics/version; không kết luận một tên riêng lẻ đã bị filter khi thực tế scrape không được ingest.

### 7.4. Native histogram và lỗi parser/feature compatibility

Một exporter dùng native histogram hoặc OpenMetrics exposition mới có thể không được parser phiên bản cũ hiểu đầy đủ, hoặc HTTP content negotiation khiến hai consumers nhìn thấy loại sample khác nhau. Kiểm tra:

- Prometheus và client library versions thực tế.
- Content-Type trả về và định dạng exposition.
- Metric type/sample encoding của metric được hỏi.
- Feature flags/ingestion settings nếu runtime đó còn yêu cầu.
- `up`, lastError và health của rule/query consumers.

Không “sửa” bằng cách đổi tên metric suffix tùy tiện khi vấn đề nằm ở **kiểu dữ liệu hoặc format**.

### 7.5. Prometheus Operator selectors

Trong Kubernetes, nếu dùng ServiceMonitor/PodMonitor:

- Prometheus `serviceMonitorSelector`/`podMonitorSelector` chọn CR theo metadata labels.
- `serviceMonitorNamespaceSelector`/`podMonitorNamespaceSelector` chọn namespaces chứa CR.
- Bên trong ServiceMonitor, `spec.selector` và `spec.namespaceSelector` chọn **Services**.
- `endpoints[].metricRelabelings` (hoặc cấu hình tương đương) tạo relabeling ở cấp sample.

Vì vậy một metric thiếu do:

1. **CR không được Prometheus chọn**.
2. **CR được chọn nhưng không tìm thấy Service/Pod/endpoint**.
3. **Target được scrape nhưng metricRelabelings loại metric**.

Ba bước này rất dễ bị gọi chung thành “ServiceMonitor lỗi”, nhưng bằng chứng `/targets`, `/service-discovery` và `scrape_samples_*` sẽ phân biệt.

## 8. Metric đã vào TSDB nhưng truy vấn vẫn “No data”

### 8.1. Thứ tự tối thiểu của một phép thử PromQL

Khi biết metric name chính xác, hãy so các biểu thức:

~~~promql
# 1. Raw instant vector (có sample gần thời điểm query?).
checkout_payment_attempts_total

# 2. Metric với đúng job đã thấy trên target.
checkout_payment_attempts_total{job="checkout-api"}

# 3. Cửa sổ có samples (không đòi hai mẫu).
count_over_time(
  checkout_payment_attempts_total{job="checkout-api"}[10m]
)

# 4. Counter tăng theo thời gian (đòi >=2 samples hợp lệ).
rate(
  checkout_payment_attempts_total{job="checkout-api"}[5m]
)
~~~

Các biểu thức **không tương đương**. Bare metric trả sample hiện thời khi còn trong lookback; `count_over_time` trả số samples trong range cho những series có samples; `rate` sử dụng nhiều mẫu counter. Một sample duy nhất trong 5 phút có thể tạo raw instant vector nhưng **không đủ** để tính `rate()`.

### 8.2. Cửa sổ `rate()` không khớp với scrape interval

Giả sử:

~~~text
scrape_interval = 60s
range window    = 30s
~~~

`rate(counter[30s])` thường không có đủ hai samples. Mở range lên một mức phù hợp với cadence đã đo, ví dụ `[5m]`, nhưng không áp một ngưỡng duy nhất bất chấp yêu cầu độ nhạy/lịch sử. Mở range quá dài sẽ làm chậm khả năng phát hiện thay đổi và trộn nhiều trạng thái trước/sau deploy.

### 8.3. Tại sao raw instant metric biến mất sau restart?

Prometheus instant query bình thường chỉ lấy **sample gần thời điểm evaluation** trong lookback window; khi một series không còn nhận samples, nó có thể thành **stale**. Prometheus dùng stale markers và lookback semantics để không giữ mãi giá trị cũ như hiện tại.

Ví dụ:

~~~text
12:00 exporter báo checkout_payment_attempts_total 10
12:01 process restart, no-event counter chưa tạo child
12:02 scrape vẫn UP; payload chỉ có build_info
12:10 instant query cũ trả vector rỗng
~~~

Không được suy counter đã “giảm thành 0”; Prometheus có thể đang **không có time series mới** cho metric đó. Range query qua 12:00 có thể vẫn thấy samples cũ.

### 8.4. Đừng biến mọi No data thành số 0

Biểu thức:

~~~promql
sum(rate(checkout_payment_attempts_total[5m])) or vector(0)
~~~

có thể hữu ích trong trường hợp **đã xác nhận** metrics absence đồng nghĩa tổng sự kiện 0 và data collection còn đầy đủ. Nhưng nếu metric bị metric-relabel drop, target DOWN hoặc label bị đổi, việc tự thay bằng 0 sẽ **che sự cố telemetry**.

Tách tối thiểu hai trạng thái:

~~~promql
# Mức độ sẵn sàng của exporter/target.
up{job="checkout-api"}

# Sự hiện diện của metric trong 10 phút.
absent_over_time(
  checkout_payment_attempts_total{job="checkout-api"}[10m]
)
~~~

`absent_over_time` chỉ trả một synthetic series khi **không có samples** matching selector trong cửa sổ; với nhiều targets, chỉ cần một target còn metric thì biểu thức có thể không báo thiếu target khác. Để bảo đảm per-target coverage, đối chiếu với inventory targets/expected identities ở nguồn tin cậy.

### 8.5. Chú ý toán tử `or` khi gán 0

~~~promql
rate(counter_a_total[5m]) or vector(0)
~~~

`or vector(0)` chỉ thêm unlabeled zero vector khi toàn bộ vector bên trái không có matching element tương ứng. Nó **không tự sinh zero cho mọi combination** `{job, instance, route}` từng tồn tại; dùng nó cho per-route dashboards có thể vừa che missing data vừa cho kết quả label set khác mong đợi.

Nếu nghiệp vụ yêu cầu hiển thị zero theo **một tập targets hữu hạn**, cần một inventory series đáng tin để join/match phù hợp, kiểm tra cardinality và chỉ fill zero sau khi chứng minh data path đang khỏe. Không tạo hàng loạt labels động chỉ để “đủ dữ liệu”.

### 8.6. So sánh instantaneous và historical query

~~~bash
# Một instant query trên Prometheus lab.
curl --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=checkout_payment_attempts_total'

# Range query cần start/end/step hợp lệ; thời điểm là Unix timestamps.
curl --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=checkout_payment_attempts_total' \
  --data-urlencode 'start=1735689600' \
  --data-urlencode 'end=1735693200' \
  --data-urlencode 'step=30'
~~~

Các Unix timestamps trên là **ví dụ lịch sử**, không tương ứng với thời điểm hiện tại của người học. Đừng copy rồi hỏi “hôm nay tại sao rỗng?”. Sử dụng khoảng thời gian UTC của incident thực và kiểm tra retention. Không dùng `query_range` dài/step quá nhỏ trên high-cardinality production TSDB.

### 8.7. Kiểu PromQL và phép tổng hợp có thể đánh lừa

~~~promql
# Metric series hiện có?
checkout_payment_attempts_total

# Tổng counter hiện tại; nếu vector rỗng, không tự coi sum bằng 0.
sum(checkout_payment_attempts_total)

# Rate cần samples và semantics Counter.
sum by (job) (rate(checkout_payment_attempts_total[5m]))
~~~

Một biểu thức trộn native histogram/float samples hoặc binary vector matching có thể loại/không ghép được kết quả; query engine có thể trả warnings/annotations. Hãy thử bare selector và kiểm tra API `warnings`/`infos` khi có. Không chẩn đoán exporter mất metric chỉ vì expression sau phép join trả empty.

### 8.8. Recording rule chưa tạo output

Giả sử Grafana query:

~~~promql
job:checkout_payment_attempts:rate5m
~~~

nhưng nguồn raw có:

~~~promql
checkout_payment_attempts_total
~~~

Có thể recording rule:

- Chưa được load/selected vào đúng Prometheus.
- Evaluation chưa xảy ra kể từ khi tạo.
- Expression trả empty do thiếu samples hoặc labels.
- Rule evaluation báo ERROR.
- Output được đặt tên khác ở `record:`.
- Rule mới chỉ ghi samples kể từ lúc bắt đầu, **không tự backfill lịch sử trước đó**.

Kiểm tra `/api/v1/rules`, rule group health và query trực tiếp expression nguồn. Nếu raw metric có samples mà recording output rỗng, tìm lỗi ở **rule stage**, không quay lại sửa exporter ngay.

### 8.9. Grafana “No data” có thể là lỗi datasource hoặc time range

Trong Grafana, ghi:

~~~text
Panel datasource UID / tenant:
Dashboard time range / timezone:
Query instant vs range:
Variables: $job, $cluster, $namespace, $service:
Min step / interval / $__rate_interval:
Final expanded query:
Query inspector response (có warnings/errors?):
~~~

Một panel sử dụng `$job` còn giá trị cũ sau khi job đổi tên sẽ trả empty, trong khi Explore chọn datasource khác vẫn có metric. So cùng **expression/time/step/datasource**, không so hai màn hình với cấu hình khác nhau.

## 9. Quy trình xử lý theo cây quyết định — 12 phút đầu của sự cố

### 9.1. Cây phân nhánh

~~~mermaid
flowchart TD
    A["Metric không có trên dashboard"] --> B{"Bare metric query có series?"}
    B -->|"Có"| Q["Kiểm tra matchers/time/rate/recording/Grafana"]
    B -->|"Không"| C{"Raw /metrics chứa sample?"}
    C -->|"Không"| I["Instrumentation: chưa phát sinh / tên khác / registry"]
    C -->|"Có"| D{"Target active và up=1?"}
    D -->|"Không"| T["SD/relabel target, network, auth, parse/limits"]
    D -->|"Có"| E{"Post-metric-relabeling thấp hơn scraped?"}
    E -->|"Có"| M["Đối chiếu filter theo __name__/labels"]
    E -->|"Không"| S["TSDB/query scope, target labels, staleness, sample validity"]
    Q --> FIX["Sửa đúng lớp, kiểm chứng lại"]
    I --> FIX
    T --> FIX
    M --> FIX
    S --> FIX
~~~

**Giới hạn:** chênh lệch tổng số scraped/post-relabeled **chỉ là tín hiệu lọc chung**, không đủ định danh chính xác series bị drop. Phải đọc effective config và sample raw.

### 9.2. Bảy câu hỏi trước khi thay cấu hình

1. Metric có **đúng tên** trên một response exporter gần đây không?
2. Response đến từ **đúng Pod/instance/port/path** mà Prometheus scrape không?
3. Target có **active** và lần scrape gần nhất có `up=1` không?
4. Có `metric_relabel_configs`/Operator metricRelabelings nào match sample đó không?
5. Nếu không drop, TSDB ở **đúng server/shard/tenant** có raw series không?
6. Nếu raw có, labels/window/function/recording rule/Grafana đang loại nó ở đâu?
7. Có **sự kiện nghiệp vụ** nào đủ để instrumentation tạo child series không?

### 9.3. Ma trận ba nguyên nhân chính

| Dấu hiệu | Chưa phát sinh | Sai tên/query | Bị metric relabel drop |
| --- | --- | --- | --- |
| Exporter `/metrics` sample đúng tên? | Không | Có thể có dưới tên **khác** | **Có** |
| `up` target | Thường 1 | Thường 1 | Thường 1 |
| Bare query tên đúng thực tế | Rỗng | Có sample nếu dùng tên thật | Rỗng ở job bị lọc |
| Samples scraped | Có thể ít hơn sau sự kiện | Không phải dấu hiệu quyết định | Bao gồm metric trước lọc |
| Post-metric-relabel samples | Thường bằng scraped nếu không filter | Thường bằng scraped | **Nhỏ hơn** khi sample bị drop |
| Khắc phục | Initialize/sinh test event đúng cách | Sửa hợp đồng tên, labels, consumers | Sửa rule filter đúng job, đánh giá cardinality |
| Dữ liệu lịch sử | Chưa từng có sample | Có thể nằm ở tên cũ | Không tự backfill phần đã drop |

### 9.4. Xử lý khi có hai nguyên nhân cùng lúc

Có thể cả instrumentation chưa tạo sample **và** `metric_relabel_configs` đã có rule drop. Khi chưa có event, filter chưa có gì để drop; nếu chỉ bỏ filter, metric vẫn không xuất hiện. Vì vậy:

- Chứng minh **từng lớp** bằng một synthetic event ở sandbox.
- Xác nhận sample có tại `/metrics` trước khi đánh giá filter.
- Sau sửa, kiểm tra bare metric ở TSDB, rồi query đầy đủ.
- Đừng gộp “No data fixed” với “root cause explained”: ghi rõ các lỗi độc lập đã phát hiện.

## 10. Mẫu thu thập bằng chứng chuẩn hóa

### 10.1. Evidence sheet

~~~text
Incident ID:
Time first observed (UTC):
Prometheus instance / tenant / shard:
Datasource / Grafana panel:
Expected metric name:
Actual raw exposition sample name:
Actual raw labels:
Target URL / job / instance:
Target state / up / last scrape / last error:
scrape_samples_scraped:
scrape_samples_post_metric_relabeling:
Relevant metric_relabel_configs or metricRelabelings:
Bare PromQL result:
PromQL with matchers:
Function query window / query timestamp:
Recording rule status:
Confirmed root cause:
Remediation / change review:
Post-change readback evidence:
Owner and preventive test:
~~~

Không copy toàn bộ `/api/v1/status/config`, raw exporter payload hoặc bearer token vào ticket vì có thể chứa thông tin vận hành nhạy cảm. Chỉ ghi cấu hình và labels liên quan đã được kiểm tra/classify.

### 10.2. Cách kết luận có trách nhiệm

**Chưa đủ bằng chứng:**

> “Metric mất vì Prometheus không thu thập; restart là được.”

**Có bằng chứng:**

> “Lúc 10:15 UTC, exporter `checkout:8080/metrics` trả mẫu `checkout_payment_attempts_total{result="ok"} 12`; target `checkout-api` có `up=1`; `scrape_samples_scraped=312` và `scrape_samples_post_metric_relabeling=311`. Effective `metric_relabel_configs` chứa regex drop chính xác tên này. Local TSDB không có series tương ứng. Sau sửa filter trong staging và có scrape mới, raw series xuất hiện. Phần lịch sử trước sửa không tự được khôi phục.”

Một báo cáo tốt cho biết **phép đo, phạm vi, thời điểm và bước sửa**, không phải những nhận định chung chung như “Prometheus hỏng”.

## 11. Lab Docker Compose — tái hiện đủ ba lỗi với cùng một exporter

### 11.1. Mục tiêu và tiêu chí kiểm chứng

Lab cần chứng minh:

1. **Chưa phát sinh:** trước khi gọi synthetic event, `demo_http_requests_total` không có trong exporter payload.
2. **Sai tên:** sau khi event xuất hiện, tên đúng `demo_http_requests_total` có sample, nhưng truy vấn `demo_http_request_total` (thiếu chữ **s**) vẫn rỗng.
3. **Bị lọc sau scrape:** hai jobs đọc **cùng một endpoint**, job `demo-raw` lưu metric, job `demo-filtered` có `metric_relabel_configs` drop metric; cả hai targets vẫn `up=1`.

Lab còn kiểm tra nhãn `method`, sự khác biệt giữa một sample và `rate()`, và sau sửa filter thì **chỉ samples từ các lần scrape mới** được lưu.

~~~mermaid
flowchart TD
    APP["Synthetic Python exporter"] -->|"/metrics: ready + optional request counter"| RAW["job=demo-raw"]
    APP -->|"/metrics: cùng payload"| FLT["job=demo-filtered"]
    RAW --> RAWTSDB["TSDB: giữ demo_http_requests_total"]
    FLT --> DROP{"metric_relabel_configs drop theo __name__"}
    DROP -->|sample bị loại| NODATA["TSDB: không có counter cho job filtered"]
    DROP -->|up vẫn được tạo| UP["up{job=demo-filtered}=1"]
    RAWTSDB --> PROMQL["Query raw metric / rate / labels"]
~~~

**An toàn:** chỉ dùng số giả lập, không kết nối ứng dụng ngoài, không bật admin/lifecycle APIs, không gửi metrics tới remote storage. Host ports bind vào `127.0.0.1`. Không chạy test này trên Prometheus production. Script là ví dụ để học viên chạy trong sandbox; worker không thực thi Docker/Python.

### 11.2. Cấu trúc tệp lab

~~~text
missing-metric-lab/
  compose.yaml
  prometheus.yml
  exporter.py
~~~

Docker Compose dùng một named volume riêng cho local Prometheus TSDB; không chia sẻ storage với Prometheus thật.

### 11.3. File `exporter.py` — counter chỉ xuất sau event đầu tiên

~~~python
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

LOCK = threading.Lock()
STATE = {"requests": 0}
PORT = int(os.environ.get("PORT", "8080"))


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, body, content_type):
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        route = urlsplit(self.path).path
        if route == "/healthz":
            return self.respond(
                200, '{"healthy":true}', "application/json"
            )
        if route == "/metrics":
            with LOCK:
                n = STATE["requests"]
            lines = [
                "# HELP demo_exporter_ready Synthetic exporter readiness.",
                "# TYPE demo_exporter_ready gauge",
                "demo_exporter_ready 1",
                "# HELP demo_http_requests_total Synthetic events handled.",
                "# TYPE demo_http_requests_total counter",
            ]
            # Quan trọng: KHÔNG phát child series cho counter khi n == 0.
            if n > 0:
                lines.append(
                    'demo_http_requests_total{method="POST",route="/lab"} '
                    + str(n)
                )
            return self.respond(
                200, "\n".join(lines) + "\n", "text/plain; version=0.0.4"
            )
        return self.respond(404, '{"error":"not found"}', "application/json")

    def do_POST(self):
        if urlsplit(self.path).path == "/emit":
            with LOCK:
                STATE["requests"] += 1
                n = STATE["requests"]
            return self.respond(
                200, json.dumps({"requests": n}), "application/json"
            )
        return self.respond(404, '{"error":"not found"}', "application/json")


if __name__ == "__main__":
    print("Starting synthetic metric exporter", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
~~~

**Giới hạn demo:** Đây là synthetic server không có AuthN/TLS, không persist Counter qua restart, dùng `POST /emit` để mô phỏng một event và chỉ được mở ở loopback trên host. Nó cố tình **không expose child series khi `n=0`**, tương tự instrumentation lazy (nhưng không dùng Prometheus client SDK thật, để tự chủ nguồn phát sinh). Counter trở về trạng thái chưa có sample khi container restart.

Trong exporter production, nên dùng client SDK chính thức và tuân theo registry/Counter semantics; ví dụ ở đây chỉ phục vụ chẩn đoán, không phải thư viện metrics production.

### 11.4. File `prometheus.yml` — hai jobs, cùng một target

~~~yaml
global:
  scrape_interval: 5s
  scrape_timeout: 3s
  evaluation_interval: 5s

scrape_configs:
  - job_name: demo-raw
    static_configs:
      - targets: ["exporter:8080"]

  - job_name: demo-filtered
    static_configs:
      - targets: ["exporter:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_http_requests_total'
        action: drop
~~~

Hai jobs đều có target `instance="exporter:8080"`, nhưng label `job` khác nhau, nên series nhận dạng riêng. `demo-filtered` tải **cùng raw payload** rồi bỏ đúng counter mẫu. Auto-generated `up` vẫn có cho cả hai jobs. Không có `remote_write`, `write_relabel_configs` hoặc dashboard để làm nhiễu quan sát.

### 11.5. File `compose.yaml`

~~~yaml
services:
  exporter:
    image: python:3.12-alpine
    command: ["python", "/app/exporter.py"]
    environment:
      PORT: "8080"
    volumes:
      - ./exporter.py:/app/exporter.py:ro
    ports:
      - "127.0.0.1:18080:8080"

  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-missing-metric-lab:/prometheus
    ports:
      - "127.0.0.1:19090:9090"
    depends_on:
      - exporter

volumes:
  prometheus-missing-metric-lab: {}
~~~

Lưu ý `depends_on` chỉ tạo thứ tự khởi động, không đảm bảo exporter đã Ready. Trên Docker Desktop, bind loopback cần được kiểm tra theo networking setup cụ thể. `latest` chỉ được dùng để trình bày lab; production phải pin release/digest đã được kiểm chứng.

### 11.6. Kiểm tra cấu hình rồi khởi chạy

~~~bash
docker compose config

# Dùng promtool có trong image Prometheus phù hợp.
docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
docker compose logs --tail=60 prometheus
docker compose logs --tail=60 exporter
~~~

Kỳ vọng hai HTTP endpoints:

~~~text
Exporter:   http://127.0.0.1:18080/metrics
Prometheus: http://127.0.0.1:19090/
~~~

Nếu exporter/Prometheus không khởi động, kiểm tra file path/port mapping/permissions trước. Không sửa tệp Prometheus production hay bật lifecycle API để làm lab chạy.

### 11.7. Bước A — Chưa có sự kiện, exporter chưa có sample counter

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:18080/metrics'
~~~

Output minh họa:

~~~text
# HELP demo_exporter_ready Synthetic exporter readiness.
# TYPE demo_exporter_ready gauge
demo_exporter_ready 1
# HELP demo_http_requests_total Synthetic events handled.
# TYPE demo_http_requests_total counter
~~~

**Quan sát:** metric family metadata `HELP/TYPE` xuất hiện, nhưng **không có sample line** bắt đầu bằng `demo_http_requests_total{...}`. Đây là trạng thái instrumentation không tạo time series child.

Prometheus:

~~~promql
up{job=~"demo-raw|demo-filtered"}

demo_exporter_ready{job="demo-raw"}

demo_http_requests_total{job="demo-raw"}
~~~

Kỳ vọng: cả hai `up=1`, exporter ready = 1 ở job raw, nhưng counter selector trả vector rỗng. Không tự đổ lỗi relabel filter ở job raw vì **exporter chưa phát sample ngay từ đầu**.

### 11.8. Bước B — Phát sinh đúng một sự kiện synthetic

~~~bash
curl --fail --silent --show-error \
  --request POST \
  'http://127.0.0.1:18080/emit'
~~~

Kỳ vọng:

~~~json
{"requests": 1}
~~~

Sau đó:

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:18080/metrics'
~~~

Có thêm dòng:

~~~text
demo_http_requests_total{method="POST",route="/lab"} 1
~~~

Lúc này **nguyên nhân chưa có event đã được loại trừ**. Nhưng cần thêm ít nhất một lượt scrape (lab đặt 5 giây) để sample mới có thể được Prometheus query. Nếu bạn query ngay sau POST mà vẫn rỗng, kiểm tra scrape timestamp trước khi kết luận pipeline hỏng.

### 11.9. Bước C — Chứng minh metric xuất hiện tại job raw

~~~promql
demo_http_requests_total{job="demo-raw"}

demo_exporter_ready{job="demo-raw"}
~~~

Kỳ vọng: counter value **1**, có nhãn `method="POST"`, `route="/lab"`, `job="demo-raw"` và `instance="exporter:8080"`; exporter ready = 1.

Tại `job="demo-filtered"`:

~~~promql
demo_http_requests_total{job="demo-filtered"}
~~~

Kỳ vọng **vector rỗng**, dù cả hai jobs scrape cùng exporter và endpoint payload đã có counter. Như vậy **nguyên nhân không phát sinh** không còn giải thích được sự khác biệt raw/filtered.

### 11.10. Bước D — Tái hiện lỗi sai tên

Trên cùng Prometheus:

~~~promql
# Sai: thiếu chữ s trong requests.
demo_http_request_total{job="demo-raw"}

# Đúng:
demo_http_requests_total{job="demo-raw"}
~~~

Kỳ vọng biểu thức đầu rỗng, biểu thức thứ hai có series. Một `/api/v1/label/__name__/values` query hoặc exporter response cho thấy tên đúng. Lỗi nằm trong **query contract**, không phải filter hoặc scrape.

### 11.11. Bước E — Tái hiện label matcher sai

~~~promql
# Sai: exporter chỉ có method="POST".
demo_http_requests_total{job="demo-raw",method="GET"}

# Đúng:
demo_http_requests_total{job="demo-raw",method="POST"}
~~~

Kỳ vọng lần lượt vector rỗng và counter value **1**. Đây là bằng chứng phải tách **sai tên metric** và **sai label matcher** dù đều gây “No data”.

### 11.12. Bước F — Chứng minh filter với `scrape_samples_*`

~~~promql
up{job=~"demo-raw|demo-filtered"}

scrape_samples_scraped{job=~"demo-raw|demo-filtered"}

scrape_samples_post_metric_relabeling{
  job=~"demo-raw|demo-filtered"
}
~~~

Khi exporter đã có một request counter và một ready Gauge, bảng kỳ vọng lý tưởng (nếu không có metrics khác hoặc scrape lỗi):

| Job | `up` | `scrape_samples_scraped` | `scrape_samples_post_metric_relabeling` | `demo_http_requests_total` |
| --- | ---: | ---: | ---: | --- |
| `demo-raw` | 1 | 2 | 2 | Có |
| `demo-filtered` | 1 | 2 | 1 | **Không** |

**Bằng chứng chốt:** payload có counter, target filtered `up=1`, counts sau metric relabel giảm một, effective filter drop theo `__name__=demo_http_requests_total`. Không dùng chênh lệch count đơn lẻ để chỉ mặt metric nếu exporter có nhiều metric families.

### 11.13. Bước G — Quan sát `rate()` cần mẫu lịch sử

Ngay sau sample counter đầu tiên:

~~~promql
demo_http_requests_total{job="demo-raw"}

rate(demo_http_requests_total{job="demo-raw"}[1m])
~~~

Bare selector có thể thấy value 1 sau scrape; `rate()` có thể **rỗng** nếu chưa có hai samples trong window. Sau hai lượt scrape, nếu không có increment mới, `rate()` có thể bằng **0** — đó là kết quả khác với “metric mất”.

Gọi thêm:

~~~bash
curl --fail --silent --show-error --request POST \
  'http://127.0.0.1:18080/emit'
~~~

Trong cửa sổ `[1m]` có đủ samples trước/sau increment, query `rate()` trên job raw có thể trả tốc độ dương. Giá trị phụ thuộc pha scrape và extrapolation, **không cam kết chính xác 1/5 mỗi giây**. Job filtered vẫn không có series dù raw tăng.

### 11.14. Bước H — Thử sửa filter trên **lab** mà không xóa lịch sử

Trong tệp `prometheus.yml` **của sandbox**, tạm bỏ khối:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'demo_http_requests_total'
    action: drop
~~~

khỏi **job `demo-filtered`**, giữ nguyên hai jobs và static targets. Validate lại config, rồi khởi động lại **duy nhất Prometheus lab** (không bật `--web.enable-lifecycle`):

~~~bash
docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d --force-recreate --no-deps prometheus
~~~

Khi exporter đang tiếp tục expose counter, các lượt scrape mới sẽ cho:

~~~promql
demo_http_requests_total{job="demo-filtered"}
~~~

**Có series**. Điều này chứng minh đúng filter là nguyên nhân. Tuy nhiên những timestamps khi filter còn bật **không được tự backfill** vào `job="demo-filtered"`. Nếu quay lại historical range chứa thời kỳ đó, vẫn có khoảng trống.

Không khuyến nghị “bỏ toàn bộ filters” ở production: đó là phép thử **chỉ dành cho lab** có dữ liệu nhỏ. Trên production phải review cardinality và làm canary change theo owner.

### 11.15. Bước I — Restart exporter để thấy lazy initialization tái diễn

Trong lab:

~~~bash
docker compose restart exporter
~~~

Counter trong RAM của exporter reset thành **chưa có child series**, `/metrics` lại không có sample `demo_http_requests_total`, nhưng `demo_exporter_ready=1`. Sau scrape/staleness, instant query counter có thể trở thành empty dù `up=1`. Nếu gọi `POST /emit` lần nữa, nó tạo counter từ 1 và series mới xuất hiện; do Counter reset có thể cần cân nhắc `rate()`/resets semantics khi phân tích lịch sử.

Đây là lý do một metric chỉ xuất sau event thường “biến mất sau deploy”, mặc dù ứng dụng vẫn đang khỏe. Đừng quy nó là lỗi TSDB ngẫu nhiên.

### 11.16. Bước J — Dừng và dọn lab có kiểm soát

~~~bash
docker compose down
~~~

Mặc định named TSDB volume vẫn được giữ; không xóa volumes/shared storage mà chưa kiểm tra đúng Compose project. Nếu chạy lab lần thứ hai, một số samples lịch sử có thể còn trong TSDB volume. Để kiểm tra trạng thái **thật sự chưa từng có sample**, nên dùng Compose project/volume disposable mới theo quy trình của học viên; không dùng lệnh xóa trực tiếp WAL hoặc blocks của Prometheus production.

### 11.17. Phiếu kết quả phải nộp

| Checkpoint | Kỳ vọng | Nguyên nhân được phân biệt |
| --- | --- | --- |
| Trước `POST /emit`, exporter response | Có HELP/TYPE nhưng không có sample counter | Metric chưa phát sinh |
| Trước event, `up` | Hai jobs đều 1 | Scrape thành công không đồng nghĩa metric có |
| Sau event, raw exporter response | Counter sample = 1 | Code path tạo series |
| Sai tên trong job raw | Vector rỗng | Query sai tên |
| Sai `method="GET"` | Vector rỗng | Query sai matcher |
| Tên đúng trong job raw | Có series | Raw data vào TSDB |
| Tên đúng trong job filtered | Rỗng | Sample bị metric relabel drop |
| Scraped vs post metric relabel | Raw 2/2; filtered 2/1 | Bằng chứng giảm samples khi lọc |
| Sau sửa filter trong lab | Filtered có sample mới | Root cause xác nhận |
| Historical range trước sửa | Không tự xuất hiện samples đã bị drop | Không có automatic backfill |
| Restart exporter | Counter child lại vắng tới khi có event | Lazy init/reset |

**Kết luận lab:** “No data” không phải một root cause. Ba trường hợp có thể tạo cùng biểu đồ trống, nhưng kiểm tra **dòng sample trong exporter, metric name + labels, và sự khác nhau giữa counts trước/sau metric relabeling** giúp xác định lớp đúng mà không gây thay đổi tùy tiện.

## 12. Case studies: 12 kiểu “metric mất” thường bị chẩn đoán nhầm

### 12.1. Case A — Error counter biến mất sau một lần deploy

**Dấu hiệu:** Trong hai giờ trước deploy, `checkout_payment_failures_total` có series. Sau khi ứng dụng restart, `up=1` nhưng counter rỗng.

**Điều tra:** Client library tạo child `{provider="sandbox"}` khi có lỗi đầu tiên; sau restart không còn lỗi nào, registry chưa khởi tạo child mới. Raw `/metrics` có HELP/TYPE nhưng không có sample, `scrape_samples_post_metric_relabeling` không thấp hơn kỳ vọng từ các metrics khác.

**Cách xử lý:** Với tập labels hữu hạn và một counter phải luôn được quan sát, initialize child ở 0 lúc startup; thử trong staging. Nếu không initialize, điều chỉnh dashboard/runbook để phân biệt **no errors** với **not observed** bằng exporter health/coverage. Không tạo lỗi payment thật chỉ để sinh counter.

### 12.2. Case B — Bảng tên metric trong tài liệu cũ không khớp SDK mới

**Dấu hiệu:** Query `http_server_requests_total` biến mất sau nâng thư viện, trong khi exporter có `http_server_request_duration_seconds_count`.

**Điều tra:** Thay đổi instrumentation library/metric contract, không phải Prometheus scrape. Đọc raw exposition và changelog/release notes phù hợp; xác minh metric type đã chuyển từ counter requests sang duration histogram hay không.

**Cách xử lý:** Cập nhật dashboards/rules theo semantics mới, kiểm thử các hàm tính RPS/error rate. Không đổi suffix cho giống tên cũ nếu thực chất kiểu dữ liệu khác.

### 12.3. Case C — Metric đúng nhưng Grafana variable còn job cũ

**Dấu hiệu:** Expression browser có metric `app_requests_total{job="orders-v2"}`; Grafana panel dùng `{job="$job"}` với `$job=orders-v1` và trả No data.

**Điều tra:** So query đã expand và datasource UID, không chỉ query template.

**Cách xử lý:** Cập nhật Grafana variables/filters và migration contract cho job rename, kiểm chứng cả dashboards và alerts. Không sửa exporter.

### 12.4. Case D — Allowlist regex chỉ giữ metric bắt đầu bằng `http_`

**Dấu hiệu:** `checkout_queue_depth` có ở exporter, target `up=1`, local TSDB rỗng.

**Cấu hình:**

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'http_.*|process_.*'
    action: keep
~~~

**Giải thích:** `keep` loại tên không match, dù metric được ứng dụng expose đúng. **Sửa tối thiểu:** thêm đúng metric/family cần cho SLI, review tác động cardinality; không thay `keep` thành “giữ tất cả” khi chưa hiểu vì sao filter tồn tại.

### 12.5. Case E — Một target bị drop trước khi scrape

**Dấu hiệu:** Người dùng nghĩ metric bị `metric_relabel_configs` drop, nhưng `up{job="new-service"}` cũng không có và target nằm trong Dropped Targets.

**Nguyên nhân:** Target `relabel_configs` `keep` chọn sai namespace hoặc `ServiceMonitor` không được Operator chọn.

**Cách xử lý:** Kiểm tra `/service-discovery`, `/targets` và target selectors; không sửa metric filter khi chưa có một scrape target active.

### 12.6. Case F — Exposition có metric nhưng scrape lỗi vì sample limit

**Dấu hiệu:** Raw payload có toàn bộ metrics, nhưng `up=0` sau khi exporter tăng labels/series; target `lastError` báo vượt sample limit.

**Giải thích:** Vượt `sample_limit` có thể làm scrape thất bại nguyên lượt, khác việc drop một metric đã chỉ định. Bật thêm high-cardinality metric không đúng thiết kế có thể khiến nhiều metrics tưởng như biến mất.

**Cách xử lý:** Giảm dynamic labels/collector output, cân nhắc giới hạn hợp lý, không chỉ tăng `sample_limit` vô hạn trên production. Kiểm tra CPU/RAM/Head/WAL và scrape budget.

### 12.7. Case G — Exporter có classic histogram, dashboard hỏi tên native histogram

**Dấu hiệu:** `request_duration_seconds_bucket`/`_sum`/`_count` có nhưng dashboard hỏi `request_duration_seconds` rồi báo missing.

**Giải thích:** Classic histogram là nhiều float series với suffix; native histogram có representation khác.

**Cách xử lý:** Chọn PromQL theo kiểu metric thực, ví dụ `histogram_quantile` trên `rate(_bucket[5m])` với `le`; review native histogram support/feature flags nếu cần. Không kết luận “metric bị lọc” chỉ vì query base name rỗng.

### 12.8. Case H — `rate()` rỗng khi scrape thưa

**Dấu hiệu:** Bare counter có sample, `rate(counter[30s])` rỗng, `scrape_interval=1m`.

**Giải thích:** Thiếu hai samples trong range để ước lượng tốc độ.

**Cách xử lý:** Chọn range phù hợp scrape cadence và bài toán; thử `count_over_time` để nhìn số samples. Không gán nguồn thiếu khi thực tế TSDB có dữ liệu.

### 12.9. Case I — Metric chỉ còn trong lịch sử sau deploy

**Dấu hiệu:** Series xuất hiện ở biểu đồ tuần trước nhưng instant query giờ rỗng, `up=1`.

**Giải thích:** Sample đã stale sau metric rename hoặc instrumentation lazy; query range tại thời điểm trước vẫn có dữ liệu.

**Cách xử lý:** So timestamps trong raw source và query_range; kiểm tra semantic diff theo deployment. Không coi dữ liệu lịch sử là hiện trạng.

### 12.10. Case J — Local Prometheus có metric, remote backend không có

**Dấu hiệu:** Expression browser local query metric có series, Grafana datasource long-term backend query rỗng.

**Khả năng:** `write_relabel_configs` đã loại metric trên đường remote write, tenant identity sai, remote_write queue/rejections hoặc compactor/downstream query scope.

**Cách xử lý:** So local và remote cùng timestamp/labelset; kiểm tra outbound filter, queue/backpressure và receiver permissions. Không sửa `metric_relabel_configs` nếu local sample vốn đã có và yêu cầu chỉ là remote visibility.

### 12.11. Case K — Một replica có metric nhưng truy vấn shard khác không có

**Dấu hiệu:** Query trực tiếp Prometheus shard 0 có `job="api-x"`, shard 1 trả empty.

**Giải thích:** Target sharding phân tập series khác nhau; query một shard không thể đại diện toàn hệ thống. HA replicas thì thường có cùng target subset; vẫn cần kiểm tra lifecycle và target assignment.

**Cách xử lý:** Query qua HA-aware/global query layer được cấp quyền hoặc truy vấn đúng shard/tenant; kiểm tra nguồn target discovery. Không copy dữ liệu bằng cách gắn nhãn `job` giả giữa các shards.

### 12.12. Case L — Recording rule output thiếu dù raw metric có

**Dấu hiệu:** `http_requests_total` có, nhưng `job:http_requests:rate5m` rỗng.

**Điều tra:** Rule chưa được load do Operator `ruleSelector` sai, PromQL expression dùng label không có, rule group lỗi hoặc chưa chạy đủ lịch sử.

**Cách xử lý:** Kiểm tra `/api/v1/rules` health/evaluation, chạy raw expression trong cùng instance/time; rule output **không backfill** dữ liệu từ trước lần đánh giá đầu. Nếu SLI quan trọng, tạo test phát hiện source presence và rule output cùng dữ liệu synthetic.

## 13. Runbook ứng cứu theo loại dấu hiệu

### 13.1. Khi exporter có metric nhưng Prometheus không có

1. Ghi chính xác exporter URL được scrape và timestamp sample gần nhất.
2. Kiểm tra `/targets`, `up` và `lastError`; nếu scrape fail, ưu tiên network/TLS/parser/limits.
3. Đọc effective `scrape_configs` và `metric_relabel_configs` của **đúng job** (cẩn trọng thông tin bí mật trong config).
4. So `__name__`/labels từ payload với regex/drop/keep/replace rules.
5. So `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling` từ cùng job/instance.
6. Nếu chênh lệch phù hợp, lập một test sample synthetic hoặc phân tích regex để quy trách nhiệm đúng rule.
7. Xác định phạm vi: một target, một job, cả namespace hay toàn cluster?
8. Lập change/rollback plan, đánh giá cardinality và số series mới.
9. Chạy validation config và canary staging; sau đó sửa đúng một rule/selector.
10. Xác minh local metric xuất hiện **sau scrape mới**, ghi rõ không có backfill tự động.

### 13.2. Khi raw payload không có metric

1. Xác định binary/version/exporter instance và metric name hợp đồng.
2. Kiểm tra code path đăng ký metric, registration errors hoặc feature flags.
3. Xác định metric **event-driven** hay được initialize ở startup.
4. Kiểm tra có nhu cầu bắt buộc value 0 khi chưa có event hay không.
5. Dùng unit test hoặc synthetic sandbox event để tạo child tuple.
6. Kiểm tra HELP/TYPE và sample lines; không chỉ kiểm tra xem family name xuất hiện.
7. Kiểm tra lỗi exporter runtime/registry collection và metrics format.
8. Nếu đổi tên, cập nhật contract/dashboard/rules theo kế hoạch.
9. Nếu initialize, chỉ initialize label tuple hữu hạn và đo series cardinality.
10. Ghi test regression cho giai đoạn **zero events after restart**.

### 13.3. Khi Prometheus có raw metric, Grafana không thấy

1. So Prometheus datasource UID/tenant, URL, cluster/shard mà Grafana query.
2. Lấy **expanded query** từ Grafana Query Inspector.
3. Chạy bare metric selector (có scope hẹp) trên cùng backend và thời điểm.
4. Thêm từng label matcher; kiểm tra variables.
5. So instant/range semantics, step, `$__rate_interval` và time zone.
6. Kiểm tra recording rule output vs raw metric.
7. Nếu remote data source, kiểm tra outbound relabeling/remote store/query auth.
8. Cập nhật dashboard/rule, không tự ý bỏ source metrics từ storage.
9. Test thêm một panel/alert consumer để tránh sửa chỉ một chỗ.
10. Ghi tên/labels/schema contract cho các lần rollout sau.

### 13.4. Khi exporter có metric, `up=0`

Không bắt đầu bằng sửa metric_relabeling. Làm:

~~~text
Target discovery / job / URL
→ HTTP status / TLS / auth / timeout
→ response body / parser / sample limits
→ scrape duration / lastError
→ quay lại metric relabeling sau khi up trở lại 1
~~~

Nếu pod restart/Service target stale, xem endpoint mapping và target labels của scrape pool hiện tại; không chỉ ping một Pod IP cũ.

### 13.5. Khi metric stale sau restart

1. So timestamp của process startup và lần nhận event cuối.
2. Query bare metric từ **đúng instance** tại trước/sau restart.
3. Xem fresh exporter response; có sample chưa?
4. Nếu chưa phát sinh và contract cho phép lazy, đợi test synthetic được duyệt hoặc thêm init.
5. Nếu có sample, kiểm tra một scrape mới đã diễn ra và relabeling hiện tại.
6. Kiểm tra Counter reset/`rate` không dùng tính sai từ old/new process.
7. Xác minh alert về telemetry absence tách khỏi alert nghiệp vụ.

### 13.6. Không làm gì trong production?

- Không tắt toàn bộ `metric_relabel_configs` để “tìm metric”.
- Không tăng `sample_limit` lên vô hạn nếu scrape fail vì cardinality.
- Không dùng `or vector(0)` để che mọi series missing.
- Không thực hiện request thật có rủi ro tài chính/privacy chỉ để tạo event.
- Không gửi bearer token/`/metrics` chứa PII trong ticket công khai.
- Không dùng TSDB admin delete làm giải pháp cho metric missing.
- Không ghi metric name có customer ID động vào labels/annotations.
- Không sửa PrometheusRule/routing production trước khi có evidence đúng lớp.
- Không cho phép URL/query quá rộng gây quá tải production chỉ để thử existence.
- Không tuyên bố “đã khôi phục lịch sử” khi mới chỉ có samples từ các scrape mới.

## 14. Thiết kế quy tắc phát hiện thiếu metric mà không nhầm absence với zero

### 14.1. Đặt hợp đồng “metric bắt buộc phải xuất hiện”

Trước khi alert `absent`, hỏi:

| Câu hỏi | Nếu trả lời “không” | Cách phù hợp |
| --- | --- | --- |
| Metric phải có ngay sau startup? | Child chỉ tạo sau event | Không page trên absence đơn thuần |
| Mỗi target có tối thiểu một series? | Chỉ một số targets/roles expose | Phân loại target types |
| Nhãn `job/instance` ổn định? | SD/renaming thường xuyên | Expected inventory và relabel ownership |
| Có scrape tối thiểu một lần/đúng range? | Target vừa deploy | Grace period |
| Missing metric phải được báo độc lập? | Rule chạy trên chính Prometheus lỗi | External checker/monitoring-of-monitoring |
| Có cardinality budget khi initialize? | Labels có tenant/user ID động | Thiết kế metric mới với labels hữu hạn |

Một metric “chỉ có khi xảy ra lỗi” **không nên** được bắt buộc tồn tại trên mọi target nếu không initialize, trừ khi đó là yêu cầu đã được instrument rõ.

### 14.2. Cảnh báo một metric required bị mất trên **toàn bộ job**

Chỉ dùng khi đây là **metric bắt buộc luôn có**:

~~~yaml
groups:
  - name: telemetry.contract
    interval: 30s
    rules:
      - alert: CheckoutRequiredMetricMissing
        expr: |
          absent_over_time(
            checkout_payment_attempts_total{job="checkout-api"}[10m]
          )
        for: 5m
        labels:
          severity: warning
          owner: checkout
        annotations:
          summary: "Required checkout metric missing in job for 10m"
          description: "Kiểm tra source /metrics, scrape, relabel và query contract"
~~~

Giới hạn: `absent_over_time` báo khi **không có bất kỳ sample nào** từ job trong cửa sổ. Nếu có 10 targets và chỉ 1 target tiếp tục xuất, biểu thức không báo thiếu 9 targets. Nó cũng không phân biệt exporter chưa tạo event với filter drop. Đây là **telemetry contract alert**, không phải nghiệp vụ error-rate alert.

### 14.3. So target UP với sample presence theo `job,instance`

Đối với metric bắt buộc có **ít nhất một sample mỗi target**, trong một TSDB có `job,instance` consistent:

~~~promql
(
  up{job="checkout-api"} == 1
)
unless on (job, instance)
(
  checkout_payment_attempts_total{job="checkout-api"}
)
~~~

Kết quả là những targets `UP` nhưng **không có series metric tương ứng** tại evaluation time. `unless` thực hiện set subtraction theo labels `job` và `instance`; có thể dùng làm nền cho alert với `for` và suppression controls phù hợp.

**Điều kiện bắt buộc kiểm tra:**

- Nếu metric chỉ có child sau event, biểu thức sẽ báo false positive cho những targets chưa có event.
- Nếu metric có nhiều label tuples, chỉ cần một tuple tồn tại là target được coi có metric; không phát hiện một tuple riêng bị mất.
- Nếu `job/instance` bị đổi bởi metric relabeling, matching có thể sai.
- Một target `up=0` không nằm ở vế trái; phải có alert scrape-failure riêng.
- Với nhiều shards/remote backends, cả `up` và metric cần cùng dataset/query scope.

Không đưa rule này vào production trước khi chứng minh contract và target label semantics.

### 14.4. Phân biệt “0 sự kiện” với “telemetry hỏng”

Một service có thể phục vụ zero traffic trong 5 phút, nhưng telemetry vẫn khỏe. Nên theo dõi:

~~~promql
# 1. Exporter còn truy cập?
up{job="checkout-api"}

# 2. Có metric phục vụ readiness/source presence?
checkout_exporter_initialized{job="checkout-api"}

# 3. Có event trong cửa sổ?
sum(rate(checkout_payment_attempts_total{job="checkout-api"}[5m]))
~~~

`checkout_exporter_initialized` là **tên giả định do đội instrumentation định nghĩa**, không phải metric Prometheus tự tạo. Nếu thứ nhất bằng 1, thứ hai có series/giá trị 1, còn tốc độ requests bằng 0 thì có thể là **không có giao dịch**; nếu metric thứ hai cũng rỗng thì phải điều tra collector path. Đừng bắt buộc mọi service phải tạo một metric mới nếu còn cách kiểm chứng đáng tin khác.

### 14.5. Kiểm tra filter ngay trong CI/config review

Một quy trình có thể:

1. Lập danh sách **required metric families** cho mỗi scrape job.
2. Kiểm tra static generated config sau Helm/Operator reconciliation, không chỉ values.
3. So những required names với `metric_relabel_configs` drop/keep rules.
4. Dùng synthetic exporter **có tên metric cần bảo vệ** để smoke-test trên staging.
5. Quan sát `scrape_samples_*` và query raw series sau scrape.
6. Kiểm tra metric family name và labels theo client library version.
7. Lưu kết quả và owner vào PR change.

`promtool check config` đảm bảo cú pháp, **không** chứng minh một regex keep/drop phù hợp hợp đồng dữ liệu. Cần tests dựa trên samples thật/synthetic và config effective.

### 14.6. Mẫu test metric contract ở cấp exporter

Một unit/integration test mô tả:

~~~text
Given: exporter mới khởi động, chưa có request
Expect: demo_exporter_ready sample == 1
Expect: demo_http_requests_total child chưa có (nếu contract lazy)

When: synthetic POST /emit được gọi 1 lần
Expect: demo_http_requests_total{method="POST",route="/lab"} == 1

When: Prometheus job raw scrape hoàn tất
Expect: raw series xuất hiện

When: Prometheus job filtered scrape hoàn tất
Expect: filtered series không tồn tại vì intentional drop
Expect: up{job="demo-filtered"} == 1
~~~

Tương tự, nếu metric required **phải initialize 0**, sửa bước Given để khẳng định zero sample có mặt ngay từ đầu. Không đưa cả hai yêu cầu mâu thuẫn vào cùng một metric contract.

## 15. Những tín hiệu vận hành để phát hiện lỗi sớm

### 15.1. Các chỉ số ở lớp target

~~~promql
up{job="checkout-api"}

scrape_duration_seconds{job="checkout-api"}

scrape_samples_scraped{job="checkout-api"}

scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

Khi exporter thay đổi code:

- `scrape_samples_scraped` giảm mạnh, `up` vẫn 1 → exporter có thể đã ngừng tạo một số metrics.
- `scrape_samples_scraped` giữ ổn nhưng `post_metric_relabeling` giảm → filter hoặc target labels ảnh hưởng metric relabel.
- Cả hai giảm nhưng `up=1` → vừa thay exporter schema vừa thay filtering hoặc khác request/target payload.
- `up=0` → điều tra scrape failure trước khi so counts.
- Một target biến mất hoàn toàn → phải dùng expected target inventory, không chỉ `up==0`.

### 15.2. Không dùng Gauge như một Counter

Ví dụ `scrape_samples_scraped` là số samples ở lần scrape gần nhất. Không áp:

~~~promql
rate(scrape_samples_scraped[5m])
~~~

để tính tốc độ samples/s vì Gauge không phải số mẫu tích lũy. Muốn ước lượng samples/s, có thể dựa vào số mẫu/scrape và scrape interval cho **một tình huống ổn định**, hoặc dùng Prometheus ingestion counters/self-metrics theo phiên bản; phải hiểu các loại samples bị drop, auto-generated metrics và HA replicas.

### 15.3. Kiểm tra độ mới và coverage

Các phép kiểm:

~~~promql
# Mẫu gần nhất của metric trong range, trả timestamp sample value.
timestamp(checkout_payment_attempts_total{job="checkout-api"})

# Số samples trong 10 phút đối với mỗi series còn data trong range.
count_over_time(checkout_payment_attempts_total{job="checkout-api"}[10m])

# Không có sample của required metric toàn job.
absent_over_time(checkout_payment_attempts_total{job="checkout-api"}[10m])
~~~

`timestamp(metric)` trả timestamp của sample mà instant query đã chọn, **không phải thời điểm exporter thực tạo metric** nếu Prometheus gán timestamp tại scrape. Với recording rule, timestamp còn phụ thuộc evaluation time. Không lấy timestamp một sample duy nhất để suy full pipeline latency.

### 15.4. Bảng “self-metrics healthy” không chứng minh metric đúng

| Quan sát | Điều chứng minh | Không chứng minh |
| --- | --- | --- |
| Process Ready | Prometheus web endpoint sẵn sàng | Exporter đang expose metric cần tìm |
| `up=1` | HTTP scrape target thành công | Một metric family/child đã được tạo |
| `scrape_samples_scraped>0` | Payload có ít nhất một sample | Tên metric cụ thể đã có |
| `post_metric_relabeling < scraped` | Có sample bị loại trong relabel stage | Metric đang điều tra chính là sample bị loại |
| Local bare metric tồn tại | Query scope/time hiện có sample | Grafana/rule/query đúng |
| Grafana panel có điểm dữ liệu | Query trả kết quả | Dữ liệu đủ nguồn/SLO chính xác |

Đây là lý do phải kết hợp **chứng cứ tầng trước + tầng sau** thay vì chỉ một đèn xanh/đỏ.

### 15.5. Alert khi filter có drift

Ví dụ đội vận hành kỳ vọng filter chỉ loại một nhóm metric debug. Khi exporter nâng version, tỉ lệ bị drop tăng:

~~~promql
(
  scrape_samples_scraped{job="checkout-api"}
  -
  scrape_samples_post_metric_relabeling{job="checkout-api"}
)
/
clamp_min(scrape_samples_scraped{job="checkout-api"}, 1)
~~~

Đây là **tỉ lệ samples bị loại của một lần scrape** trong scope job/instance (nếu labels khớp để phép trừ PromQL hoạt động). Nó không biết một sample được drop đúng hay sai, và mức tỉ lệ hợp lệ tùy cấu hình. Dùng nó làm **tín hiệu drift** sau khi có baseline, không dùng threshold “>0 là lỗi” vì filter có thể được cấu hình cố ý.

### 15.6. Cardinality trước khi cho metric quay lại

Nếu filter đã drop `http_requests_total{user_id="..."}` với hàng triệu values, sửa filter để ingest lại có thể gây:

- Tăng active series và Head memory.
- WAL/disk write throughput và compaction.
- Query label enumeration/metadata scan đắt.
- Remote write samples/s và traffic.
- Rủi ro data leak từ labels.

Phương án đúng có thể là **sửa instrumentation bỏ user_id** hoặc replace label bằng route/status class hữu hạn, chứ không đơn giản mở filter. Đánh giá `prometheus_tsdb_head_series`, churn và query cost theo capacity trước rollout.

## 16. Checklist nghiệm thu sau khi xử lý

### 16.1. Bằng chứng dữ liệu

- [ ] Đã chốt tên metric ở exporter **sample line**, không chỉ HELP/TYPE.
- [ ] Biết metric có lazy initialization hay value 0 ngay từ đầu.
- [ ] Có bằng chứng nếu chưa có sự kiện: code path/registry/client library semantics.
- [ ] Đã xác minh exporter URL, port, path, HTTP status và version đúng với target.
- [ ] Đã kiểm tra `up` target và dropped/active service discovery.
- [ ] Nếu `up=0`, đã xử lý lastError trước metric relabeling.
- [ ] Đã so `scrape_samples_scraped` và `post_metric_relabeling` theo cùng job/instance.
- [ ] Đã xác định filter đúng regex/labels gây drop, không chỉ dựa tổng counts.
- [ ] Đã kiểm tra `metric_relabel_configs` và Operator `metricRelabelings` nếu có.
- [ ] Nếu dùng remote backend, đã kiểm tra `write_relabel_configs` riêng.

### 16.2. Query đúng nghĩa

- [ ] Đã query bare metric với đúng `__name__`.
- [ ] Đã kiểm tra label matcher từng bước và giá trị thực của `job/instance`.
- [ ] Đã dùng đúng metric type/representation, nhất là classic/native histogram.
- [ ] Đã so instant query với historical range tại thời điểm sự cố.
- [ ] Đã kiểm tra scrape interval và đủ samples cho `rate()`.
- [ ] Không dùng `or vector(0)` che sự cố telemetry trái business semantics.
- [ ] Nếu dùng recording rule, đã kiểm tra rule health, expression và evaluation.
- [ ] Grafana datasource/variables/time range/step/tenant được xác minh.
- [ ] Query một shard không bị gọi nhầm thành kết luận toàn cluster.
- [ ] Warnings/infos của query API đã được xét nếu expression xử lý histogram/mixed samples.

### 16.3. An toàn thay đổi và hậu kiểm

- [ ] Sửa đúng lớp gây lỗi, review filter/cardinality/PII trước khi mở ingestion.
- [ ] Có config validation/test hoặc synthetic canary trên sandbox/staging.
- [ ] Có rollback và quyền owner phê duyệt change.
- [ ] Đã xác nhận metric xuất hiện **sau scrape mới**, không nhầm với history backfill.
- [ ] Đã kiểm tra SLI/recording/alerting consumers phụ thuộc metric.
- [ ] Không gây duplicate series do labeldrop/rewrites.
- [ ] Không tạo giao dịch thật hoặc tải cao trái quyền để ép metric sinh ra.
- [ ] Không chụp màn hình/log chứa tokens/PII vào ticket.
- [ ] Có regression test cho zero-events, renamed metrics và metric filters.
- [ ] Ghi incident report có root cause, evidence, phạm vi và owner.

### 16.4. “Không go-live” khi nào?

Không go-live thay đổi nếu:

- Chưa chứng minh metric đang tìm có sample ở exporter hoặc được định nghĩa phải có sample.
- Bỏ filter dự kiến sẽ ingest labels có cardinality/PII không được chấp thuận.
- Chưa biết metric name thực sau upgrade client library.
- Chưa biết liệu metric local thiếu do scrape fail, sample limit hay filter.
- Recording/alerting rules vẫn query tên cũ và có nguy cơ silent No data.
- Chưa kiểm tra ngữ nghĩa zero/absent trong error-rate/availability SLI.
- Không có rollback khi config relabeling mới làm cả job mất dữ liệu.
- Các dashboards đang hiển thị 0 nhờ fallback nhưng nguồn telemetry chưa được xác nhận khỏe.

## 17. Câu hỏi và bài tập tự kiểm tra

### 17.1. Bảy mươi câu hỏi chẩn đoán theo nguyên nhân

1. Ba nguyên nhân chính của việc metric không xuất hiện trong tiêu đề bài là gì?
2. Vì sao `up=1` không chứng minh một metric cụ thể đã được scrape/ingest?
3. Phân biệt metric family metadata, một sample bằng 0 và một time series chưa tồn tại.
4. Với labeled CounterVec chưa gọi `labels(...)`, series có bắt buộc tồn tại không?
5. Vì sao một error-only counter có thể biến mất sau restart dù service khỏe?
6. Khi cần hiển thị 0 khi chưa có event, khởi tạo counter labels như thế nào cho an toàn?
7. Tại sao không pre-initialize label values chứa mỗi request/customer ID?
8. Một exporter trả `HELP/TYPE` cho Counter nhưng không có sample line chứng minh điều gì?
9. Cần dùng phép kiểm nào trước khi kết luận code path chưa chạy?
10. Vì sao không nên tạo giao dịch production thật để “ép metric xuất hiện”?
11. Trong Python Prometheus client, Counter tên `foo` thường xuất thành tên gì?
12. Metric family `latency_seconds` của classic histogram xuất những series suffix nào?
13. `http_request_duration_seconds_bucket` có luôn tồn tại với native histograms không?
14. Counter, Gauge và histogram có nên dùng cùng hàm `rate()` theo cùng cách không?
15. Làm sao tra tên metric thực khi tên dashboard đã cũ?
16. Nếu metric name đúng nhưng `job` matcher sai, query sẽ trả kết quả gì?
17. Thứ tự loại bỏ/thêm lại matchers nên thực hiện như thế nào?
18. Vì sao `route="/orders/123"` có thể sai nếu exporter dùng route template?
19. PromQL regex matcher `=~"foo"` có mặc định match toàn chuỗi không?
20. `status!="200"` có thể match series thiếu `status` không?
21. Khi metric được rename sau deploy, chuỗi lịch sử có tự nối không?
22. Tại sao đổi tên metric là thay đổi series identity?
23. Phân biệt `relabel_configs` với `metric_relabel_configs`.
24. `write_relabel_configs` áp ở đâu so với local TSDB?
25. Lý do một target vẫn `up=1` nhưng một sample bị mất sau scrape là gì?
26. Một `metric_relabel_configs` với `action: drop` và `source_labels: [__name__]` làm gì?
27. Một rule `action: keep` có thể khiến metric mới bị mất ra sao?
28. Relabel regex được anchored theo kiểu nào?
29. `source_labels` nhiều nhãn và `separator` ảnh hưởng regex ra sao?
30. Vì sao `labeldrop` có thể làm hai series collision?
31. `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling` phản ánh hai thời điểm nào?
32. Chênh lệch hai gauges này có chứng minh đúng metric đang hỏi bị drop không?
33. `scrape_samples_scraped=0` và `up=1` có thể có lý do gì?
34. `post_metric_relabeling=0` còn `scraped>0` nên điều tra ở đâu?
35. Có nên dùng `rate(scrape_samples_scraped[5m])` để tính ingestion samples/s không?
36. Nếu target nằm trong Dropped Targets, nên kiểm tra relabel nào?
37. Nếu scrape fail vì HTTP 401, có nên sửa metric relabel filter trước không?
38. `sample_limit` vượt giới hạn dẫn đến điều gì?
39. `label_limit` và format parse errors có thể làm `up=0` không?
40. Prometheus Operator dùng selector nào để chọn ServiceMonitors?
41. `ServiceMonitor.spec.namespaceSelector` chọn loại đối tượng nào?
42. `metricRelabelings` trong ServiceMonitor tác động ở tầng nào?
43. Một raw metric query có sample nhưng `rate()[30s]` rỗng khi scrape mỗi 1 phút là vì sao?
44. `rate()` thường cần tối thiểu bao nhiêu samples trong range?
45. Sau khi có một event nhưng chưa scrape, exporter và TSDB khác nhau như thế nào?
46. Tại sao metric từng có có thể biến mất khỏi instant query sau restart?
47. `count_over_time(metric[10m])` chứng minh điều gì?
48. `timestamp(metric)` trả thời gian nào?
49. `absent_over_time(metric{job="x"}[10m])` có phát hiện từng instance missing khi job nhiều targets không?
50. Vì sao không nên dùng `or vector(0)` cho mọi truy vấn No data?
51. Nếu raw metric tồn tại nhưng recording rule output rỗng, nên kiểm tra đâu?
52. Recording rule mới có tự backfill các samples cũ không?
53. Những dữ liệu nào trong Grafana Query Inspector quan trọng để so sánh?
54. Vì sao hai Grafana panels cùng metric name có thể khác kết quả?
55. Nếu local Prometheus có metric nhưng remote backend không có, hãy nêu ba nguyên nhân.
56. Nếu một shard có metric, có được kết luận toàn cluster đã có metric không?
57. Trong lab, tên counter đúng là gì?
58. Trong lab, metric nào vẫn có trước event đầu tiên?
59. Trong lab, hai scrape jobs có tên gì?
60. Trước `POST /emit`, counter có sample line trong `/metrics` không?
61. Sau một `POST /emit`, exporter counter value là bao nhiêu?
62. Vì sao query `demo_http_request_total` trả rỗng?
63. Vì sao query `demo_http_requests_total{method="GET"}` trả rỗng?
64. Sau event, tại sao job raw có counter nhưng job filtered không?
65. `up{job="demo-filtered"}` kỳ vọng vẫn bằng bao nhiêu?
66. Sau event, trong lab `scrape_samples_scraped` và `post_metric_relabeling` dự kiến là bao nhiêu ở mỗi job?
67. Sau khi bỏ filter trong lab, các samples bị drop trong quá khứ có xuất hiện lại không?
68. Vì sao `rate()` có thể rỗng ngay sau lần expose đầu tiên dù bare counter có sample?
69. Khởi động lại exporter lab làm counter có trạng thái gì trước event tiếp theo?
70. Nêu năm tiêu chí bằng chứng trước khi kết luận incident “metric bị lọc sau scrape”.

### 17.2. Đáp án định hướng

- **1–5.** (1) Chưa có sample do code/event, sai metric name/selector, bị metric-relabel drop. (2) `up` là self-metric của scrape target, không kiểm tra mọi metric family. (3) HELP/TYPE chỉ metadata; sample 0 là series tồn tại; absence là không có child/series. (4) Không, tùy SDK. (5) Registry/labeled child được tái tạo khi có event đầu tiên.
- **6–10.** (6) Initialize những child label tuples hữu hạn khi 0 đúng ngữ nghĩa. (7) Gây cardinality explosion/PII. (8) Metric family được mô tả nhưng chưa có sample. (9) Đọc raw /metrics, code path và synthetic unit test trong sandbox. (10) Rủi ro tài chính, bảo mật, biến đổi nghiệp vụ thật.
- **11–15.** (11) Thường `foo_total`; đối chiếu SDK/version. (12) `_bucket`, `_sum`, `_count`. (13) Không, native histogram representation khác. (14) `rate` dành Counters; classic histograms dùng `rate` trên bucket/count/sum nếu phù hợp; Gauge không xử lý như Counter. (15) Đọc raw exposition, `__name__` values/API và contract.
- **16–20.** (16) Empty vector. (17) Bắt đầu từ raw name rồi thêm từng label matcher đúng. (18) Exporter dùng `/orders/{id}` thay raw ID. (19) Có, regex match toàn label value. (20) Có thể do missing label match semantics; cần xem selector.
- **21–25.** (21) Không. (22) `__name__` là một phần nhãn của series identity. (23) Target trước scrape vs samples sau scrape trước local TSDB. (24) Trên pipeline remote write, không xóa local series. (25) Drop/keep sample trong metric relabel, dù target scrape thành công.
- **26–30.** (26) Loại samples có metric name regex match. (27) Metric name mới không nằm allowlist. (28) Anchored toàn string. (29) Các label values được nối bởi separator trước regex. (30) Bỏ nhãn phân biệt có thể tạo duplicate labelsets/timestamp.
- **31–35.** (31) Số mẫu từ payload so với sau metric relabeling trên một lần scrape. (32) Không, chỉ chứng minh có mẫu bị loại. (33) Exporter không xuất sample hoặc chỉ có HELP/TYPE. (34) Effective keep/drop filters. (35) Không; chúng thường là Gauges.
- **36–40.** (36) Target `relabel_configs`/Operator target selection. (37) Không, sửa auth/network/scrape trước. (38) Toàn scrape có thể fail nếu sau metric relabel vượt limit. (39) Có. (40) `serviceMonitorSelector` và `serviceMonitorNamespaceSelector`.
- **41–45.** (41) Namespace chứa Services được ServiceMonitor chọn. (42) Sample metric relabeling trước ingestion. (43) Window quá ngắn, không đủ samples. (44) Ít nhất hai. (45) Exporter đã có sample nhưng TSDB chưa được cập nhật đến scrape kế tiếp.
- **46–50.** (46) Child chưa tạo lại hoặc sample stale/lookback. (47) Số mẫu trong cửa sổ, không phải Counter events. (48) Timestamp sample instant query chọn, thường scrape timestamp. (49) Không khi job vẫn có instance khác; cần inventory/per-target check. (50) Nó che sự cố collection và có thể tạo unlabeled zero khác identity.
- **51–55.** (51) `/rules` health, rule expression, evaluation, output record name và source samples. (52) Không. (53) Expanded query, datasource UID, tenant, time range, step, variables, errors/warnings. (54) Khác datasource, labels, time/range/variables/step. (55) `write_relabel_configs` drop; queue/rejections; tenant/query scope/retention.
- **56–60.** (56) Không, sharding/HA/query tier khác nhau. (57) `demo_http_requests_total`. (58) `demo_exporter_ready`. (59) `demo-raw` và `demo-filtered`. (60) Không, chỉ có HELP/TYPE.
- **61–65.** (61) 1. (62) Sai tên, thiếu chữ **s** ở `requests`. (63) Child chỉ có `method="POST"`. (64) `metric_relabel_configs` drop theo `__name__` ở job filtered. (65) 1 vì scrape target vẫn thành công.
- **66–70.** (66) Khi chỉ có hai exporter samples: raw scraped/post = **2/2**; filtered **2/1**. (67) Không tự backfill; chỉ scrape mới lưu. (68) Chưa có ≥2 samples. (69) Chưa tạo child/sample counter trong RAM. (70) Raw exporter sample đúng tên; target `up=1`; effective sample filter match name/labels; counts trước/sau giảm; raw-vs-filtered hoặc canary chứng minh local TSDB nhận sample sau khi sửa.

### 17.3. Bài tập 1 — Chẩn đoán hai lỗi đồng thời

Một service mới không có traffic, metric `checkout_payment_failures_total` chỉ được khởi tạo sau lỗi đầu tiên. Đồng thời Prometheus có rule `metric_relabel_configs: keep` chỉ giữ `http_.*`. Cả exporter và Prometheus đều `UP`.

Hãy trình bày:

1. Nếu chưa có event, bạn nhìn thấy gì ở raw `/metrics`?
2. Vì sao bỏ keep-filter vẫn chưa chắc làm metric xuất hiện?
3. Cần thực hành synthetic test nào trong sandbox để có sample?
4. Khi có sample rồi, filter sẽ tác động ra sao?
5. Nếu cuối cùng sửa instrumentation và filter, làm sao chứng minh hai root causes đã được xử lý?

**Tiêu chí đạt:** không kết luận filter là nguyên nhân duy nhất trước khi sample tồn tại; có bằng chứng riêng ở mỗi lớp và không cần tạo lỗi thanh toán thật.

### 17.4. Bài tập 2 — Thiết kế metric contract và cảnh báo presence

Một API có 10 instances. `http_requests_total{route="...",status="..."}` chỉ tạo child khi request đầu tiên. Người vận hành muốn alert nếu **mỗi instance** mất metric này.

Hãy quyết định:

- Có hợp lý bắt buộc luôn có child hay nên thêm một `exporter_initialized`/request collector health metric khác?
- Nếu initialize, các route/status combinations nào được phép?
- Viết phép kiểm per-target với `up==1 unless on(job,instance) ...` và giải thích false positives.
- Thiết kế thêm alert cho targets DOWN/biến mất khỏi discovery.
- Định nghĩa cách xử lý restart và cửa sổ chấp nhận dữ liệu mới.

**Tiêu chí đạt:** không cho phép metric/label theo request/customer ID, không che dữ liệu thiếu thành 0, và phân biệt exporter down với required metric missing.

### 17.5. Bài tập 3 — Lỗi sau nâng Helm chart

Sau nâng chart, `ServiceMonitor` vẫn tồn tại nhưng Grafana No data. `/metrics` có counter, một số Prometheus shards có `up=1` và một số không thấy target. Đồng thời chart mới thêm một `metricRelabelings` rule `action: drop`.

Hãy viết:

1. Sơ đồ các lớp cần kiểm tra từ Prometheus CR selectors đến target labels/metric sample.
2. Lệnh/API read-only xem active/dropped targets và effective config.
3. Bằng chứng phân biệt target không được chọn và sample bị filter.
4. Chiến lược canary rollback nếu mở filter gây tăng cardinality.
5. Bộ regression tests cho chart version mới.

**Tiêu chí đạt:** không xóa toàn bộ filters, không mở namespace selectors vô hạn và không kết luận global metric missing từ một shard.

## 18. Tài liệu tham khảo chính thức và tổng kết

### 18.1. Tài liệu chính thức theo từng lớp

Đối chiếu các tài liệu sau với **đúng phiên bản Prometheus, exporter, SDK, Prometheus Operator và Grafana** đang chạy. Một số chi tiết tên metric, định dạng native histogram và khả năng relabel/parser có thể thay đổi theo version:

- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/) — `__name__`/labels làm series identity, samples và timestamps.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/) — Counter, Gauge, classic/native histogram và Summary; các suffix theo exposition.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/) — nên instrument gì, cách biểu diễn hoạt động và hạn chế labels động.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/) — hợp đồng tên metric, units, labels có cardinality hữu hạn.
- [Prometheus — Writing exporters](https://prometheus.io/docs/instrumenting/writing_exporters/) — cấu trúc exporters, collectors và khả năng xử lý lỗi.
- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/) — HELP/TYPE metadata, sample lines và các formats.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `scrape_configs`, `relabel_configs`, `metric_relabel_configs`, `write_relabel_configs`, `sample_limit`, `label_limit`.
- [Prometheus — Service discovery and relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config) — regex/`source_labels`/`__name__`/drop/keep/labeldrop.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range selectors, lookback, stale data, matchers.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `count_over_time`, `absent_over_time`, `timestamp`.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — vector matching, `or`/`unless`, aggregation, histogram mixing.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `/api/v1/query`, `/query_range`, `/series`, `/labels`, `/targets`, `/status/config` và warnings.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — `record:`, group evaluation và rule health.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — `for` và semantics of empty vectors.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/) — `promtool test rules` với input series/synthetic evaluations.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/) — `promtool check config` và công cụ kiểm tra tương ứng.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — local TSDB, retention và các khoảng trống lịch sử.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/) — remote queue, write semantics và tác động data egress.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/) — ServiceMonitor/PodMonitor selectors, endpoints/metricRelabelings, Prometheus resource.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/) — khi CR/target/rules không được chọn.
- [Prometheus Python client — Counter](https://prometheus.github.io/client_python/instrumenting/counter/) — ví dụ Python Counter labels, increment và exposition.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/) — query editor, instant/range, variables và debugging.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/) — quyền query HTTP, cảnh giác với metric labels chứa dữ liệu nhạy cảm.

### 18.2. Bảng ghi nhớ một phút khi đang trực

| Quan sát đầu tiên | Hành động kế tiếp |
| --- | --- |
| `up=1` nhưng metric raw rỗng | Đọc đúng exporter `/metrics` **có sample line hay chỉ HELP/TYPE** |
| `/metrics` không có sample | Kiểm tra code path/event, lazy child, tên metric thực và exporter instance |
| `/metrics` có sample, `up=0` | Kiểm tra HTTP/TLS/auth/parser/limits/lastError |
| `/metrics` có sample, `up=1`, local metric rỗng | Kiểm tra metric relabeling, target labels và query scope |
| `scraped > post_metric_relabeling` | Có sample bị drop; tìm rule theo `__name__`/labels |
| Bare metric có, matcher query rỗng | Sửa selector/label values; không đụng filter |
| Bare metric có, `rate()` rỗng | Kiểm tra số samples/range/scrape interval |
| Raw metric có, recording output rỗng | Kiểm tra `/rules`/group errors/record name |
| Local raw có, remote không | Kiểm tra write relabeling/remote receiver/tenant/queue |
| Grafana No data, Expression browser có | So datasource/time/step/expanded query |
| Sau deploy metric cũ mất | Kiểm tra rename/child initialization/staleness |
| Fix filter xong metric mới hiện | Không khẳng định lịch sử đã được backfill |

### 18.3. Câu trả lời ba tình huống từ phần mở đầu

**Tình huống 1 — Chưa phát sinh:** Exporter trả HTTP 200, `up=1` nhưng không có sample line vì không có sự kiện hoặc chưa khởi tạo child labeled counter. Phải xác minh instrumentation/registry/contract; nếu cần zero ban đầu, initialize những labels hữu hạn đúng ngữ nghĩa.

**Tình huống 2 — Sai tên:** Exporter/TSDB có series dưới tên khác (hoặc khác label values), trong khi dashboard dùng tên cũ. Khắc phục metric contract/query consumers và lịch sử chuyển đổi, không sửa scrape filter vì dữ liệu đã có.

**Tình huống 3 — Bị lọc sau scrape:** Raw exporter có sample đúng tên, target `up=1`, nhưng `metric_relabel_configs` drop/keep khiến sample không vào local TSDB. Dùng counts `scrape_samples_scraped` vs `scrape_samples_post_metric_relabeling` và effective filter để chứng minh, sửa tối thiểu theo quyền/nguồn, đánh giá cardinality trước rollout; các scrape đã bỏ qua không có lịch sử tự khôi phục.

**Kết luận:** Khi một metric không xuất hiện, đừng vội restart Prometheus, đổi tên nhãn bừa bãi hay trả về số 0 mặc định. Hãy đi theo **chuỗi bằng chứng theo thời gian**: **code đã tạo child sample chưa → raw `/metrics` có sample đúng tên/labels chưa → target có được chọn và scrape thành công không → metric có bị `metric_relabel_configs` loại trước TSDB không → local TSDB có sample ở đúng thời điểm không → PromQL/recording/Grafana có dùng đúng tên, matchers và cửa sổ không**. Một metric chưa phát sinh, một metric bị query sai tên và một metric bị lọc sau scrape có thể cùng tạo biểu đồ “No data”, nhưng chỉ có **phép kiểm ở đúng tầng** mới cho biện pháp khắc phục an toàn, bảo toàn tính đúng dữ liệu và không vô tình gây cardinality explosion.
