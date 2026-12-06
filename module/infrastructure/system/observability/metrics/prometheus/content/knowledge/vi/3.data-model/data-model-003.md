# Vai trò của nhãn đặc biệt `__name__` và tên metric

Trong **mô hình dữ liệu của Prometheus**, mỗi time series được nhận diện bằng **tên metric** và tập các **label (nhãn)** của nó. Có một quy ước dễ bị bỏ qua: bên trong Prometheus và khi truy vấn bằng PromQL, tên metric được biểu diễn qua **nhãn đặc biệt `__name__`**. Vì vậy `http_requests_total` và `{__name__="http_requests_total"}` cùng xác định một tập time series theo tên.

Bài học này nằm trong module `OBSERVABILITY_METRICS_PROMETHEUS`, hướng tới vận hành Prometheus từ thu thập metrics dạng chuỗi thời gian, scrape, discovery, relabeling, PromQL đến thiết kế nhãn, recording/alerting rules, TSDB, Grafana và kiểm soát cardinality. Hiểu đúng `__name__` giúp tránh các lỗi thay đổi danh tính series, truy vấn nhầm metric, đặt tên khó bảo trì hoặc làm tăng số chuỗi thời gian ngoài dự kiến.

## 1. Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Mô tả quan hệ giữa **metric name**, `__name__`, các nhãn thông thường và danh tính của một time series.
2. Viết PromQL để chọn một metric theo tên, lọc nhiều tên bằng regex và kết hợp điều kiện nhãn.
3. Phân biệt tên metric khi xuất qua HTTP, `__name__` trong Prometheus/PromQL và tên được sinh ra bởi recording rule.
4. Dùng `metric_relabel_configs` để khớp hoặc đổi tên metric một cách có kiểm soát, đồng thời phân biệt với target relabeling.
5. Đánh giá hệ quả của việc đổi tên metric đối với TSDB, truy vấn, biểu đồ, cảnh báo và cardinality.

## 2. Tên metric là một phần của danh tính time series

Giả sử một dịch vụ thanh toán công bố qua endpoint `/metrics`:

```text
# HELP checkout_http_requests_total Total number of HTTP requests.
# TYPE checkout_http_requests_total counter
checkout_http_requests_total{method="GET",status="200"} 1548
checkout_http_requests_total{method="POST",status="200"} 374
checkout_http_requests_total{method="POST",status="500"} 9
```

Ở dạng text exposition này, `checkout_http_requests_total` xuất hiện như **tên metric trước cặp ngoặc nhọn**. Prometheus có thể gắn thêm nhãn target, ví dụ `job="checkout"` và `instance="checkout-1:8080"`, khi scrape. Về mặt khái niệm, series đầu tiên tương đương:

```text
{
  __name__="checkout_http_requests_total",
  job="checkout",
  instance="checkout-1:8080",
  method="GET",
  status="200"
}
```

Ký hiệu trên nhằm làm rõ cấu trúc **nhãn nội bộ của series**, không phải cú pháp mà ứng dụng phải xuất nguyên xi trong `/metrics`.

Có thể diễn đạt danh tính một chuỗi thời gian là:

\[
\text{series identity} =
(\text{metric name},\ \text{tập cặp label name/value})
\]

Hai time series có **cùng tên metric và cùng toàn bộ nhãn/giá trị nhãn** được xem là cùng danh tính, dù giá trị đo và timestamp thay đổi theo thời gian. Chỉ cần khác tên metric hoặc một nhãn là khác danh tính:

| Metric name | Các nhãn còn lại | Kết luận |
|---|---|---|
| `checkout_http_requests_total` | `method="GET", status="200", instance="checkout-1:8080"` | Series A |
| `checkout_http_requests_total` | `method="POST", status="200", instance="checkout-1:8080"` | Series B vì `method` khác |
| `checkout_http_errors_total` | `method="GET", status="200", instance="checkout-1:8080"` | Series C vì **tên metric** khác |
| `checkout_http_requests_total` | `method="GET", status="200", instance="checkout-2:8080"` | Series D vì `instance` khác |

Trong bảng chỉ hiển thị các nhãn dùng để phân biệt; giả sử các nhãn khác (như `job`) giống nhau. **Giá trị `1548` không tham gia định danh**: lần scrape sau có thể thấy `1559` nhưng vẫn là series A.

### Tên metric và nhãn thường phục vụ hai mục đích khác nhau

- **Tên metric** trả lời câu hỏi *đại lượng nào đang được đo?* Ví dụ `checkout_http_requests_total` là số HTTP request tích lũy, còn `checkout_request_duration_seconds` là thời gian xử lý request, đơn vị giây.
- **Nhãn thường** trả lời câu hỏi *đại lượng đó được chia theo chiều nào?* Ví dụ `method="POST"`, `status="500"` hoặc `environment="prod"`.
- **Timestamp và sample value** trả lời câu hỏi *đại lượng đó có giá trị bao nhiêu, vào lúc nào?* Chúng không phải label và không tạo series mới khi thay đổi.

Một nhãn `metric="checkout_http_requests_total"` tự đặt **không thay thế được** tên metric thực sự: nó chỉ tạo thêm một chiều dữ liệu. Đổi `metric` thành `metric="new_name"` không đổi `__name__` của series.

## 3. Vì sao `__name__` được gọi là nhãn đặc biệt?

Prometheus biểu diễn **tên metric như giá trị của nhãn nội bộ `__name__`**. Điều này cho phép engine áp dụng cơ chế khớp nhãn của PromQL cho chính tên metric.

Tuy nhiên, `__name__` **khác** nhãn nghiệp vụ như `method` hoặc `status`:

| Tiêu chí | `__name__` | Nhãn thông thường |
|---|---|---|
| Chức năng | Biểu diễn **tên metric**; một phần danh tính của series | Phân chia series theo các chiều của metric |
| Trong text exposition phổ biến | Xuất ở vị trí **tên metric**, trước `{...}` | Xuất dưới dạng cặp `key="value"` trong `{...}` |
| Trong PromQL | Có thể dùng matcher `__name__="..."` hoặc regex | Dùng matcher như `method="GET"` |
| Nguồn giá trị | Tên metric từ nguồn, từ thao tác đổi tên khi ingest hoặc từ recording rule | Instrumentation, exporter, nhãn target và pipeline relabel |
| Có nên tự tạo làm label nghiệp vụ? | **Không**; tên bắt đầu bằng `__` được dành cho mục đích nội bộ | Có, nếu có ý nghĩa ổn định và cardinality phù hợp |

Các tên nhãn bắt đầu bằng hai dấu gạch dưới `__` được **dành riêng cho Prometheus**. Ví dụ trong quá trình discovery và target relabeling có `__address__`, `__scheme__`, `__metrics_path__`, `__meta_kubernetes_*`. Các nhãn nội bộ này có chức năng riêng và thường bị loại bỏ khỏi nhãn target thông thường sau giai đoạn relabel. `__name__` đặc biệt ở chỗ nó biểu diễn danh tính tên **của từng metric**, không phải địa chỉ hay metadata của target.

Một cách ghi nhớ:

```mermaid
flowchart TD
    T["Time series"] --> N["__name__<br/>Tên metric: checkout_http_requests_total"]
    T --> L["Labels<br/>job, instance, method, status"]
    T --> S["Samples theo thời gian<br/>timestamp + value"]
    N --> I["Định danh series"]
    L --> I
    S --> H["Lịch sử giá trị trong TSDB"]
```

**Không nhầm lẫn `# HELP` và `# TYPE` với `__name__`:** hai dòng đầu của exposition format cung cấp metadata mô tả metric family, không phải các nhãn định danh của từng time series. Counter/gauge/histogram là kiểu hoặc quy ước dữ liệu; không có nghĩa tồn tại thêm một nhãn nghiệp vụ `type="counter"` trên mọi series.

## 4. Truy vấn metric bằng `__name__` trong PromQL

### 4.1. So khớp chính xác

Hai biểu thức sau **tương đương** khi chọn các series có tên `checkout_http_requests_total`:

```promql
checkout_http_requests_total
```

```promql
{__name__="checkout_http_requests_total"}
```

Có thể kết hợp với matcher khác để lọc theo instance, phương thức hoặc môi trường:

```promql
checkout_http_requests_total{job="checkout",method="POST"}
```

```promql
{__name__="checkout_http_requests_total",job="checkout",method="POST"}
```

Matcher sử dụng tên metric **sau các thao tác relabel/ingestion** trong dữ liệu đang được truy vấn, không nhất thiết trùng tên ban đầu mà ứng dụng từng xuất ra.

### 4.2. Chọn nhiều tên metric bằng regex

Khi cần quan sát nhóm metric của một ứng dụng:

```promql
{__name__=~"checkout_.*",job="checkout"}
```

Hoặc chỉ tìm những metric có hậu tố `_total`, trong phạm vi job:

```promql
{__name__=~"checkout_.*_total",job="checkout"}
```

Hoặc loại trừ chính một tên:

```promql
{__name__!="checkout_http_requests_total",job="checkout"}
```

Các toán tử matcher gồm `=` (bằng), `!=` (khác), `=~` (khớp regex) và `!~` (không khớp regex). Regex trong các label matcher PromQL được **neo theo toàn bộ giá trị**, nghĩa là `checkout_.*` khớp tên bắt đầu bằng `checkout_`, còn chỉ `checkout` không tự khớp `checkout_http_requests_total`.

**Ràng buộc cú pháp:** bộ chọn vector không ghi trực tiếp tên metric phải có **ít nhất một matcher không khớp chuỗi rỗng**. Vì vậy:

```promql
# Không hợp lệ: regex ".*" cũng khớp chuỗi rỗng.
{__name__=~".*"}
```

Thay bằng mẫu thu hẹp tên có ký tự thực, ví dụ `{__name__=~"checkout_.+"}`, hoặc thêm một matcher thực sự giới hạn phạm vi như `job="checkout"`. Tránh truy vấn regex bao trùm toàn bộ kho metrics trong dashboard có tần suất refresh cao.

### 4.3. Trường hợp tên metric cần được đặt trong dấu nháy

Kể từ Prometheus 3.0, mô hình dữ liệu cho phép nhiều tên UTF-8 hơn. Dù vậy, quy ước ASCII `[a-zA-Z_:][a-zA-Z0-9_:]*` vẫn là lựa chọn **tương thích cao**; những tên có dấu chấm hoặc ký tự khác có thể cần cú pháp trích dẫn của PromQL:

```promql
{"http.server.request.duration", "service.name"="checkout"}
```

Không mặc định viết `http.server.request.duration` không có nháy: việc dùng tên UTF-8 chưa trích dẫn phụ thuộc phiên bản và cờ tính năng của PromQL. Với những keyword như `on` hay `bool`, cú pháp tên metric trần cũng không hợp lệ; có thể truy vấn bằng `{__name__="on"}` nếu thực sự có metric mang tên đó.

Trong thực tế, chọn `checkout_request_duration_seconds` dễ sử dụng xuyên suốt client library, exporter, PromQL, Grafana và hệ sinh thái bên thứ ba hơn.

## 5. Đặt tên metric để truyền đúng ngữ nghĩa

Tên metric không chỉ là chuỗi khóa để Prometheus truy vấn. Nó cũng là một **giao diện dữ liệu** mà dashboard, recording/alerting rules và dịch vụ khác phụ thuộc vào.

Quy ước thường dùng:

1. **Mô tả đại lượng được đo:** `checkout_http_requests_total` diễn đạt rõ là tổng request tích lũy; `checkout_request_duration_seconds` đo thời lượng request.
2. **Đặt tên có ngữ cảnh ổn định:** sử dụng tiền tố ứng dụng/miền nghiệp vụ khi cần, chẳng hạn `checkout_`, `worker_`. Tránh tên chung chung dễ đụng nhau như `latency` hay `requests`.
3. **Ghi đơn vị cơ sở trong tên:** dùng `_seconds` thay cho `_ms`, `_bytes` thay cho `_mb`; không trộn các đơn vị khác nhau trong một metric.
4. **Bộc lộ bản chất counter:** dùng hậu tố `_total` cho các counter tích lũy, như `checkout_http_requests_total` hay `process_cpu_seconds_total`.
5. **Giữ một metric gắn với một ý nghĩa nhất quán:** không dùng `checkout_value` để vừa ghi số đơn hàng, vừa ghi thời gian phản hồi tùy `type`. Hai đại lượng có đơn vị khác nhau nên là hai metric khác nhau.
6. **Ưu tiên nhãn cho các chiều phân loại hữu hạn:** phương thức HTTP, trạng thái, tên route chuẩn hóa nên là nhãn khi thích hợp; không đưa các giá trị thay đổi liên tục vào tên metric.

| Cách đặt tên | Hạn chế | Gợi ý rõ nghĩa hơn |
|---|---|---|
| `requests` | Không biết requests của hệ nào, counter hay gauge | `checkout_http_requests_total` |
| `checkout_latency_ms` | Dùng đơn vị nhỏ và dễ khó thống nhất | `checkout_request_duration_seconds` (giá trị tính bằng giây) |
| `checkout_memory` | Không chỉ rõ đại lượng/đơn vị | `checkout_process_resident_memory_bytes` nếu đúng là resident memory |
| `checkout_requests_POST_500` | Trộn các chiều vào tên; khó tổng hợp | `checkout_http_requests_total{method="POST",status="500"}` |
| `checkout_request_84721_duration_seconds` | Mã request biến động tạo metric name mới | `checkout_request_duration_seconds{route="/orders/{id}"}` kèm biểu diễn route chuẩn hóa |

**Lưu ý:** suffix `_total` là một **quy ước mạnh** để nhận diện counter; suffix không tự ép engine diễn giải giá trị float thành counter. PromQL vẫn cần chọn hàm đúng như `rate()` hoặc `increase()`; với histogram, cách thể hiện metric family và các series phụ thuộc kiểu histogram/định dạng xuất.

### Tên metric và cardinality

Một metric có 3 instance, 4 phương thức và 5 mã trạng thái **có thể tạo tối đa 3 × 4 × 5 = 60 series** nếu tất cả các tổ hợp đều xuất hiện. Thêm nhãn `user_id` với 20.000 giá trị tiềm năng có thể làm số tổ hợp tăng rất lớn. Tương tự, tạo tên metric mới cho từng `request_id` cũng làm tăng số time series; việc chuyển thông tin không giới hạn từ label vào metric name **không giải quyết được cardinality**.

Tách hai câu hỏi thiết kế:

- *Điều gì đang được đo?* → quyết định **metric name**.
- *Cần chia chỉ số theo những nhóm ổn định nào?* → quyết định **labels**.

Tránh dùng user ID, email, token, raw URL chứa ID hoặc timestamp làm metric name hay label biến động cao. Cardinality ảnh hưởng tới số series trong head block TSDB, bộ nhớ, lượng mẫu ghi, hiệu năng truy vấn PromQL và chi phí remote write.

## 6. `__name__` xuất hiện ở đâu trong vòng đời dữ liệu?

```mermaid
flowchart LR
    I["App / exporter<br/>Tên metric trong /metrics"] --> T["Prometheus<br/>target discovery & relabel"]
    T --> S["HTTP scrape + parse"]
    S --> M["Metric relabel<br/>có thể khớp __name__"]
    M --> DB["TSDB<br/>__name__ + labels + samples"]
    DB --> Q["PromQL, Grafana, rules"]
    Q --> R["Recording rule<br/>đặt tên qua record:"]
    R --> DB
```

Các mốc cần nhớ:

| Giai đoạn | Tên metric được quyết định hoặc sử dụng thế nào? |
|---|---|
| Instrumentation / exporter | Code hoặc exporter công bố tên metric, ví dụ `checkout_http_requests_total`. |
| Scrape & parsing | Prometheus đọc exposition data và ánh xạ tên metric thành `__name__` trong mô hình series. |
| Target relabeling: `relabel_configs` | Chạy **trước khi scrape**, xử lý địa chỉ và nhãn target; không phải nơi đổi tên từng metric từ response. |
| Metric relabeling: `metric_relabel_configs` | Chạy trên samples **trước khi ingest**, có thể lọc, thay nhãn và sử dụng `__name__` để khớp/đổi tên metric. |
| TSDB / truy vấn | Phân biệt series dựa trên tên metric và nhãn. Một metric sau khi đổi tên được truy vấn bằng tên mới. |
| Recording rules | Biểu thức PromQL tính toán kết quả, trường `record` cung cấp **tên metric mới** cho các series được ghi lại. |

Đừng nhầm một metric cùng ý nghĩa với cùng **danh tính lưu trữ**: nếu exporter đổi `checkout_http_requests_total` thành `checkout_requests_total`, thì các samples nhận sau khi đổi thuộc series **mới**. Dữ liệu lịch sử dưới tên cũ không tự chuyển tên trong TSDB. Query hoặc biểu đồ chỉ dựa vào tên mới sẽ không tự lấy lịch sử từ tên cũ.

## 7. Thao tác với `__name__` bằng metric relabeling

Giả sử một exporter cũ vẫn xuất `legacy_checkout_requests_total`, trong khi các truy vấn mới thống nhất dùng `checkout_http_requests_total`. Có thể đổi tên **trước khi ghi TSDB** cho một scrape job:

```yaml
scrape_configs:
  - job_name: checkout
    metrics_path: /metrics
    static_configs:
      - targets: ["checkout:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "legacy_checkout_requests_total"
        target_label: __name__
        replacement: "checkout_http_requests_total"
        action: replace
```

Trước relabel:

```text
legacy_checkout_requests_total{method="POST",status="500"} 9
```

Sau relabel (kèm nhãn target khi lưu):

```text
checkout_http_requests_total{job="checkout",instance="checkout:8080",method="POST",status="500"} 9
```

**Điều kiện vận hành:** quy tắc trên chỉ tác động vào samples của job `checkout` mà regex khớp. Nó không thay đổi endpoint ban đầu; `curl http://checkout:8080/metrics` vẫn thấy tên cũ. Nếu nguồn đồng thời xuất **cả tên cũ và tên mới** với cùng nhãn, hai series có thể bị đổi thành cùng danh tính, gây xung đột/duplicate samples. Phương án bền vững là sửa instrumentation và phối hợp việc đổi tên với consumer; relabeling phù hợp làm cầu nối có thời hạn hoặc chuẩn hóa có kiểm soát.

Để loại bỏ một metric không cần thiết trước khi ingest:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "unneeded_debug_metric_total"
    action: drop
```

Quy tắc `drop` chỉ minh họa cách lọc sample bằng tên; không áp dụng bừa bãi cho dữ liệu cần dùng trong alert hoặc dashboard. `metric_relabel_configs` **không áp dụng** cho các chuỗi tự sinh như `up`. Muốn bỏ một target khỏi việc scrape, dùng target discovery/`relabel_configs` (khác giai đoạn với metric relabeling).

Nên kiểm tra cú pháp trước khi reload Prometheus:

```bash
promtool check config prometheus.yml
```

Sau khi thay đổi cấu hình, kiểm tra `/targets`, metric mới trong PromQL và các chỉ số `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`. Kết quả kiểm tra cấu hình hợp lệ **không đảm bảo** không có va chạm nhãn/metric khi scrape; vẫn phải quan sát runtime và log.

**Không nên** xóa hoặc thay `__name__` bằng cách đặt nó thành chuỗi rỗng: tên metric là thành phần nhận dạng bắt buộc của dữ liệu. Nếu chỉ muốn đổi **nhãn nghiệp vụ**, đặt `target_label` thành tên nhãn thường; không động đến `__name__`.

## 8. Vì sao tên metric có thể biến mất khỏi kết quả PromQL?

PromQL chọn dữ liệu bằng metric name, nhưng **không phải kết quả của mọi biểu thức đều còn `__name__`**. Kết quả phép tính có thể đã mất ý nghĩa metric name gốc:

```promql
# Selector trực tiếp: giữ tên metric của series được chọn.
checkout_http_requests_total{method="GET"}
```

```promql
# Phép cộng số vào một instant vector: kết quả mất metric name.
checkout_http_requests_total + 1
```

```promql
# Aggregation tạo kết quả không còn tên metric gốc.
sum by (job) (rate(checkout_http_requests_total[5m]))
```

Với phép so sánh vector và scalar không dùng `bool` như `checkout_http_requests_total > 0`, metric name thường được giữ lại trong kết quả lọc; khi dùng `> bool 0`, metric name bị loại bỏ. Các phép toán giữa vectors với `on(...)` và `group_right` có thêm quy tắc riêng cho metric name. Đừng viết logic vận hành dựa trên giả định rằng **mọi** biểu thức PromQL đều giữ `__name__` từ dữ liệu đầu vào.

Nếu cần kết quả tính toán được lưu thành một metric **có tên ổn định**, hãy dùng recording rule:

```yaml
groups:
  - name: checkout_recording
    interval: 30s
    rules:
      - record: job:checkout_http_requests:rate5m
        expr: sum by (job) (rate(checkout_http_requests_total[5m]))
```

Sau khi rule được nạp và đánh giá thành công, có thể truy vấn:

```promql
job:checkout_http_requests:rate5m{job="checkout"}
```

`record` quyết định tên **metric mới** được ghi. Dấu hai chấm `:` trong tên thường được dành cho các metric do recording rules tạo ra; exporter hoặc instrumentation trực tiếp nên ưu tiên tên không chứa dấu hai chấm. Các recording rules cần được kiểm tra bằng `promtool check rules <file.yml>` trước khi sử dụng.

## 9. Tình huống vận hành: metric bị “mất” sau một lần triển khai

**Hiện tượng:** dashboard Grafana từng truy vấn `checkout_http_requests_total` nhưng sau triển khai code mới biểu đồ không còn cập nhật. Target vẫn `UP`.

Phân tích theo trình tự:

1. **Kiểm tra endpoint gốc:** `curl -fsS http://checkout:8080/metrics`, tìm `checkout_http_requests_total` hoặc tên tương tự. Địa chỉ `checkout:8080` chỉ là ví dụ, cần thay theo môi trường thực tế.
2. **Kiểm tra trạng thái scrape:** `up{job="checkout"}` và trang **Status → Targets**. `up=1` chứng tỏ scrape thành công, **không** chứng minh tên metric cũ còn tồn tại.
3. **Tìm các metric liên quan trong TSDB:** truy vấn `{__name__=~"checkout_.*",job="checkout"}` để xem những tên hiện tại; so sánh với metric ban đầu ở HTTP endpoint.
4. **Kiểm tra cấu hình ingestion:** tìm `metric_relabel_configs` của job, xem có quy tắc `replace` hoặc `drop` khớp `__name__` hay không.
5. **Đối chiếu consumer:** tìm tên cũ trong Grafana queries, recording/alerting rules, dashboard variables và tài liệu vận hành. Cập nhật theo kế hoạch tương thích nếu tên đổi có chủ đích.
6. **Đánh giá lịch sử:** dữ liệu cũ có thể vẫn nằm trong TSDB dưới tên trước đó, đến khi hết retention. Dùng truy vấn phạm vi thời gian theo từng tên để phân biệt **đổi tên** với **mất scrape**.

Có thể thống kê nhanh số series hiện có theo metric name (nếu job đang xuất dữ liệu):

```promql
count by (__name__) ({__name__=~"checkout_.*",job="checkout"})
```

Với metric mang nhãn biến động bất thường, kết quả có số series lớn thường gợi ý kiểm tra lại các chiều như `path`, `user_id` hoặc `request_id`. Đối với toàn Prometheus, `prometheus_tsdb_head_series` có thể giúp theo dõi số series trong head TSDB; chú ý nó là tổng số series, không quy nguyên nhân cho một metric cụ thể.

### Kế hoạch đổi tên metric có kiểm soát

Đổi tên metric là một thay đổi **data contract**. Trước triển khai cần thống nhất tên/đơn vị/ý nghĩa, kiểm kê các consumer, xác định khoảng tương thích với lịch sử (nếu cần), kiểm thử truy vấn và recording rules, rồi mới xóa đường cũ. Nếu xuất tạm cả hai tên để chuyển đổi, lượng series có thể tăng; phải đặt thời hạn kết thúc và bảo đảm không vô tình đếm gấp đôi khi tổng hợp hai họ metric.

## 10. Bài thực hành tự kiểm chứng

**Điều kiện:** Prometheus đã scrape được một dịch vụ xuất metrics; có thể thực hành trên metric có sẵn như `prometheus_http_requests_total` hoặc trên dịch vụ `checkout` giả định ở các ví dụ. Dùng Prometheus Expression Browser để chạy từng truy vấn.

1. **So sánh hai cách chọn metric.** Chạy `prometheus_http_requests_total` và `{__name__="prometheus_http_requests_total"}`. Nếu metric tồn tại, so sánh tập series và giá trị trả về.
2. **Lọc nhóm metric theo tên.** Chạy `{__name__=~"prometheus_http_.*"}`, quan sát tên metric và các label đang có. Thu hẹp scope theo `job` phù hợp để giảm lượng dữ liệu.
3. **Kiểm tra tên metric trong kết quả.** Chạy `prometheus_http_requests_total`, rồi `prometheus_http_requests_total + 1`. So sánh metric name hiển thị ở từng kết quả và giải thích vì sao phép tính làm mất tên.
4. **Thử phép tổng hợp.** Chạy `sum by (job) (rate(prometheus_http_requests_total[5m]))`; kết quả diễn đạt giá trị mới là tốc độ request mỗi giây, không còn là counter tích lũy gốc.
5. **Xác nhận lỗi thường gặp.** Thử truy vấn `{__name__=~".*"}` và quan sát thông báo lỗi selector không có matcher đủ ràng buộc. Thay bằng một regex có phạm vi rõ.
6. **Thảo luận đổi tên an toàn.** Giả sử exporter mới chuyển `legacy_checkout_requests_total` thành `checkout_http_requests_total`. Xác định truy vấn/rules bị ảnh hưởng, đánh giá nhu cầu tạm tương thích và đề xuất cách kiểm tra sau khi chuyển đổi.

### Câu hỏi tự đánh giá

1. Nếu `checkout_http_requests_total{method="GET"}` tăng từ 10 lên 100 giữa hai lần scrape, có tạo time series mới không? **Không**: danh tính không đổi, chỉ sample value tăng.
2. Đổi `method="GET"` thành `method="POST"` hay đổi `checkout_http_requests_total` thành `checkout_requests_total` có tạo series mới không? **Có** ở cả hai trường hợp vì danh tính series thay đổi.
3. Vì sao `__name__` không nên được tạo như nhãn ứng dụng thông thường? Vì nó là **nhãn nội bộ đại diện cho tên metric**, khác với nhãn phân loại nghiệp vụ.
4. Khi chạy `metric_relabel_configs` đổi tên metric, `curl /metrics` có hiện tên mới không? **Không**: đổi tên diễn ra khi Prometheus xử lý samples, không sửa phản hồi HTTP của exporter.
5. Tại sao cùng lúc xuất `checkout_http_requests_total` và `checkout_http_requests_by_status_200_total` có thể là thiết kế kém? Vì nó trùng lặp khái niệm đo theo những cấu trúc tên khác nhau, làm truy vấn và quản trị cardinality phức tạp; nên dùng một metric có nhãn `status="200"` khi đúng ngữ nghĩa.

## 11. Tài liệu tham khảo chính thức

- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): series identity, metric names, labels, quy tắc ký tự và nhãn nội bộ.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): bộ chọn vector, `__name__`, regex và cú pháp tên metric cần trích dẫn.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): cách phép toán/aggregation tác động đến metric name của kết quả.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `relabel_configs`, `metric_relabel_configs` và thời điểm áp dụng.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): quy ước ngữ nghĩa, đơn vị, hậu tố và cardinality.
- [Prometheus — Recording rules](https://prometheus.io/docs/practices/rules/): cách đặt tên và thiết kế output metrics cho rules.

**Điểm cần nhớ:** Trong Prometheus, `__name__` biểu diễn **tên metric** và là một phần của danh tính time series. Giữ metric name phản ánh đúng đại lượng đo; dùng label cho các chiều hữu hạn; dùng PromQL để lọc tên, metric relabeling để đổi tên khi ingest và recording rule để tạo metric kết quả có tên ổn định. Mọi thay đổi tên metric cần xét đồng thời lịch sử TSDB và các consumer như Grafana, dashboard, PromQL và alerting rules.
