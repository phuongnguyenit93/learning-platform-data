# Tái gán nhãn (relabeling) là gì và được áp dụng ở giai đoạn nào

## 1. Mục tiêu: hiểu relabeling như một bước xử lý dữ liệu có vị trí rõ ràng

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus cần biết *scrape ở đâu*, *lưu những phép đo nào*, *gửi series nào đến hệ thống ngoài* và *gửi alert với nhãn gì*. **Relabeling (tái gán nhãn)** là cơ chế biến đổi hoặc lọc **tập nhãn** theo một chuỗi quy tắc cấu hình. Nó thường được dùng để chuẩn hóa metadata, gắn nhãn cho mục đích truy vấn, thay đổi endpoint scrape, loại target không cần giám sát hoặc chọn dữ liệu được gửi đi.

Relabeling **không phải là** một truy vấn PromQL, không cộng dồn giá trị metrics, không thay đổi cách một Counter được tăng trong ứng dụng và không tự sinh lịch sử mới cho một metric. Kết quả tùy thuộc **vị trí trong pipeline**: thao tác tương tự trong `relabel_configs` và `metric_relabel_configs` có thể tạo ra hành vi hoàn toàn khác.

Khi hoàn thành bài này, người học sẽ:

- Phân biệt **target relabeling, metric relabeling, write relabeling và alert relabeling**.
- Biết **trước hay sau scrape**, **trước hay sau lưu TSDB**, và **trước hay sau áp dụng external labels**.
- Hiểu nhóm nhãn nội bộ `__address__`, `__meta_*`, `__name__`, `__param_*`, `__tmp*`.
- Đọc và dự đoán kết quả của các hành động `replace`, `keep`, `drop`, `labelmap`, `labeldrop`, `labelkeep` và một số thao tác khác.
- Nhận ra rủi ro **cardinality, sai danh tính series, duplicate samples** và tín hiệu giám sát bị che mất.
- Tự kiểm tra cấu hình bằng `promtool`, UI Service Discovery/Targets và PromQL.

## 2. Bức tranh tổng thể: bốn điểm áp dụng relabeling

Prometheus có bốn nhóm cấu hình relabeling phổ biến, mỗi nhóm tác động lên một đối tượng và thời điểm khác nhau:

| Nhóm cấu hình | Áp dụng cho | Giai đoạn | Có thể làm gì? |
| --- | --- | --- | --- |
| **`relabel_configs`** | **Target labels** từ discovery/static config | **Trước scrape** | Chọn/bỏ target, đổi địa chỉ, scheme, path, tham số URL hoặc gắn nhãn target |
| **`metric_relabel_configs`** | **Samples/series** vừa lấy từ endpoint | **Sau scrape, trước ingest vào TSDB** | Bỏ metric, đổi/tạo/xóa nhãn của sample, lọc lượng dữ liệu được ghi |
| **`write_relabel_configs`** | Series chuẩn bị gửi qua một `remote_write` | **Trước gửi đến remote endpoint**, sau external labels | Chọn metric/nhãn được gửi từ Prometheus đến backend ngoài |
| **`alert_relabel_configs`** | Tập nhãn của các alert chuẩn bị gửi Alertmanager | **Trước gửi alert**, sau external labels | Chuẩn hóa/thay đổi nhãn alert để định tuyến hoặc dedup |

```mermaid
flowchart TD
    D["Service discovery / static targets"] --> R1["1. relabel_configs<br/>TARGET labels"]
    R1 -->|Target được giữ| S["HTTP scrape /metrics"]
    R1 -->|Target bị drop| DROP["Không scrape target"]
    S --> M["2. metric_relabel_configs<br/>SCRAPED samples"]
    M -->|Samples được giữ| TSDB[("Local TSDB")]
    M -->|Samples bị drop| DISCARD["Không ingest samples đó"]
    TSDB --> Q["PromQL / recording rules"]
    Q --> RULE["Recording-rule results<br/>lưu thành series"]
    RULE --> TSDB
    TSDB --> EXT["Thêm external_labels khi gửi ngoài"]
    EXT --> R3["3. write_relabel_configs<br/>REMOTE_WRITE series"]
    R3 --> REMOTE["Remote storage"]
    Q --> ALERT["Đánh giá alerting rules"]
    ALERT --> AEXT["External labels cho alert"]
    AEXT --> R4["4. alert_relabel_configs<br/>ALERT labels"]
    R4 --> AM["Alertmanager"]
```

Sơ đồ mang tính khái niệm: Prometheus không bắt buộc cấu hình cả bốn nhóm. Recording rules tạo series lưu vào TSDB; dữ liệu mới này cũng có thể tham gia remote write, dù nó **không đi qua metric relabeling của một scrape endpoint**. Remote write có hàng đợi và cơ chế gửi riêng, nên “trước gửi” không có nghĩa mọi sample vừa scrape lập tức được đẩy đến backend.

**Câu hỏi cốt lõi:** đang muốn thay đổi **target**, **mẫu metric local**, **dữ liệu gửi từ xa** hay **nhãn của alert**? Trả lời đúng sẽ chọn đúng trường cấu hình.

## 3. Target relabeling: xử lý nhãn trước khi Prometheus scrape

`relabel_configs` nằm **bên trong một `scrape_configs` job**. Nó chạy trên mỗi target được hệ thống khám phá: từ `static_configs`, DNS SD, Kubernetes SD, Consul SD, file SD và các cơ chế discovery khác.

Prometheus có thể biết những thông tin tạm thời như:

```text
__address__="10.10.4.21:8080"
__scheme__="http"
__metrics_path__="/metrics"
job="orders-api"
__meta_kubernetes_namespace="production"
__meta_kubernetes_pod_name="orders-api-7b4f..."
__meta_kubernetes_pod_label_app="orders"
```

Các nhãn dạng `__meta_*` là **metadata do service discovery cung cấp**; tên cụ thể phụ thuộc cơ chế discovery. Với `static_configs` thuần túy sẽ không tự xuất hiện Kubernetes metadata.

Một quy tắc target relabeling có thể:

1. **Giữ hoặc bỏ target** dựa trên namespace/role/nhãn discovery.
2. **Thay `__address__`** để scrape một endpoint khác, chẳng hạn proxy hay Blackbox Exporter.
3. **Thay `__scheme__`**, `__metrics_path__` hoặc `__param_<name>` khi có nhu cầu đặc biệt.
4. **Sao chép metadata nội bộ thành nhãn bình thường** như `namespace`, `app` hoặc `team` để dùng trong PromQL.
5. **Giữ một khóa danh tính phân biệt** cho mỗi nguồn metrics.

### Ví dụ chọn target production và gắn tên service

```yaml
scrape_configs:
  - job_name: orders-api
    scrape_interval: 15s
    static_configs:
      - targets: ["orders-1:8080", "orders-2:8080"]
        labels:
          environment: production
          team: payments
    relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep

      - target_label: service
        replacement: orders
        action: replace
```

Ở ví dụ này, tất cả targets có `environment="production"` được giữ, target khác sẽ bị bỏ trước khi scrape. Mỗi sample từ target còn lại sẽ mang các nhãn target `job="orders-api"`, `environment="production"`, `team="payments"`, `service="orders"` và thông thường có thêm `instance` khác nhau, ví dụ `orders-1:8080` hoặc `orders-2:8080`.

Nếu đổi `regex` thành `staging` nhưng target chỉ có `production`, **toàn bộ target có thể bị loại**, không phải chỉ bỏ nhãn `environment`. Khi đó không có series `up` tương ứng với các target bị loại: `up=0` chỉ dành cho target **vẫn tồn tại trong tập scrape nhưng scrape thất bại**.

## 4. Nhãn nội bộ và vòng đời của chúng

Những nhãn bắt đầu bằng `__` có vai trò đặc biệt trong Prometheus; nhiều nhãn chỉ tồn tại **trong lúc chuẩn bị target** và được bỏ đi sau target relabeling.

| Nhãn | Vai trò thường gặp |
| --- | --- |
| `__address__` | Địa chỉ `host:port` dùng để scrape; ban đầu đến từ discovery |
| `__scheme__` | Scheme `http` hoặc `https` |
| `__metrics_path__` | Đường dẫn endpoint metrics, mặc định thường là `/metrics` |
| `__param_<name>` | Giá trị một tham số query URL được dùng cho scrape |
| `__scrape_interval__` | Chu kỳ scrape được cấu hình cho target |
| `__scrape_timeout__` | Timeout scrape của target |
| `__meta_*` | Metadata do cơ chế discovery cung cấp; ví dụ Kubernetes pod labels, DNS SRV record |
| `__tmp*` | Tiền tố dành cho nhãn tạm có thể dùng trong nhiều bước relabeling |
| `__name__` | Tên metric khi thao tác với một sample/series |

Nhãn `__name__` không có nghĩa giống `__address__`: `__name__` định danh **metric** trong một series và có ý nghĩa khi lọc mẫu trong `metric_relabel_configs` hoặc `write_relabel_configs`. Còn `__address__` điều khiển **địa chỉ scrape** ở giai đoạn target.

### Tại sao cần sao chép `__meta_*`?

Giả sử target discovery có:

```text
__meta_kubernetes_namespace="production"
__meta_kubernetes_pod_label_app="orders"
```

Các nhãn này sẽ không tự xuất hiện trong series thông thường. Muốn giữ ngữ cảnh cho query:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace

  - source_labels: [__meta_kubernetes_pod_label_app]
    target_label: app
```

Sau relabeling, sample có thể mang `namespace="production"` và `app="orders"`. Hai nhãn mới **trở thành một phần của series identity**, có thể tác động đến cardinality và lịch sử. Đừng sao chép hàng loạt metadata động (pod UID, container ID, annotation thay đổi thường xuyên) nếu không cần phân tích theo chúng.

### Quy tắc mặc định cho `instance`

Nếu không có nhãn `instance` sau target relabeling, Prometheus thường đặt `instance` theo giá trị `__address__` cuối cùng. Vì vậy đổi `__address__` có thể làm `instance` đổi theo. Nếu chủ động gán `instance`, phải đảm bảo nó **phân biệt được các nguồn**. Hai target trả Counter khác nhau nhưng có cùng tập nhãn cuối có nguy cơ đưa dữ liệu vào cùng series.

## 5. Metric relabeling: sau HTTP scrape, trước khi ghi TSDB

`metric_relabel_configs` cũng nằm trong `scrape_configs` nhưng chạy **sau khi Prometheus đã lấy và phân tích mẫu từ endpoint**. Nó không quyết định có gửi HTTP request tới target hay không.

Ví dụ ứng dụng xuất các metric:

```text
api_http_requests_total{method="GET",code="200"} 1000
api_http_requests_total{method="POST",code="500"} 8
api_request_duration_seconds_sum{route="/orders"} 12.5
api_request_duration_seconds_count{route="/orders"} 100
debug_request_payload_bytes{request_id="req-123"} 200
```

Giả sử metric `debug_request_payload_bytes` không được phép đi vào TSDB vì `request_id` quá biến thiên. Có thể lọc nó sau scrape:

```yaml
scrape_configs:
  - job_name: orders-api
    static_configs:
      - targets: ["orders-1:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: debug_request_payload_bytes
        action: drop
```

Kết quả: Prometheus vẫn scrape endpoint `orders-1:8080/metrics`, nhưng không lưu sample của `debug_request_payload_bytes`. Các metrics khác vẫn có thể được ghi.

**Điểm quan trọng:** metric relabeling diễn ra **sau khi exporter đã tạo response và Prometheus đã nhận dữ liệu**. Nó có thể giảm số series lưu trong TSDB và số sample gửi tiếp đến một số đường xử lý, nhưng **không làm giảm chi phí tạo metrics ở ứng dụng, số byte HTTP đã truyền hoặc công việc parse ban đầu**. Khi một nhãn nguy hiểm được tạo cho từng request, nên sửa instrumentation ở nguồn thay vì chỉ dựa vào filter.

### Metric relabeling và các series tự sinh khi scrape

Prometheus tự sinh những series như `up` để báo trạng thái scrape. `metric_relabel_configs` **không áp dụng cho các series tự sinh như `up`**. Vì vậy một rule metric relabeling `drop` theo tên không phải cách đáng tin cậy để ẩn `up`. Tương tự, cần phân biệt các metrics về quá trình scrape (`scrape_duration_seconds`, `scrape_samples_scraped`...) với các mẫu xuất từ exporter.

### Nguy cơ thay nhãn rồi tạo va chạm

Giả sử exporter có:

```text
api_http_requests_total{code="200"} 100
api_http_requests_total{code="500"} 5
```

Nếu dùng:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: code
```

hai series đều trở thành tên và nhãn `api_http_requests_total` giống nhau. **Prometheus không tự cộng 100 + 5**; có thể có duplicate sample/timestamp hoặc dữ liệu bị từ chối/ghi lỗi. Muốn tổng hợp qua `code`, giữ nhãn phân biệt ở nguồn rồi dùng:

```promql
sum without (code) (
  rate(api_http_requests_total[5m])
)
```

Lưu ý biểu thức `rate()` tính tốc độ từng Counter trước khi `sum`, giúp xử lý reset đúng theo từng series.

## 6. Write relabeling: trước khi gửi mẫu đến remote write

`write_relabel_configs` được đặt **trong từng entry `remote_write`**, không đặt dưới `scrape_configs`. Nó áp dụng cho dữ liệu chuẩn bị được gửi từ Prometheus tới hệ thống lưu trữ từ xa, ví dụ backend metrics có retention dài hoặc hệ thống thu thập tập trung.

```yaml
global:
  external_labels:
    cluster: prod-hcm
    replica: prometheus-a

remote_write:
  - url: https://metrics-receiver.example.com/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "(api_http_requests_total|api_request_duration_seconds_.*)"
        action: keep
```

Trong ví dụ, chỉ các series có tên metric khớp biểu thức mới được gửi qua **remote write endpoint đó**. Những metric khác vẫn có thể tồn tại và truy vấn trong **local TSDB**.

**Thứ tự quan trọng:** write relabeling được áp dụng **sau khi external labels được thêm** cho dữ liệu gửi ra ngoài. Vì vậy một rule trong `write_relabel_configs` có thể dựa trên nhãn `cluster` hoặc `replica` thuộc `global.external_labels`. External labels chủ yếu phục vụ dữ liệu/alert giao tiếp với hệ thống ngoài; không mặc nhiên xuất hiện như nhãn mới trong mọi instant query local.

Nếu có **hai** `remote_write` destinations, mỗi destination có thể có tập `write_relabel_configs` khác nhau. Dropping một metric ở endpoint A không bảo đảm metric đó cũng bị drop ở endpoint B.

### Khác biệt với metric relabeling

| Câu hỏi | `metric_relabel_configs` | `write_relabel_configs` |
| --- | --- | --- |
| Áp dụng trước local TSDB? | **Có** | **Không** |
| Giảm sample lưu local? | Có thể | Không |
| Giảm dữ liệu gửi sang một remote endpoint? | Có thể, vì dữ liệu đã bị loại trước khi lưu | **Có**, theo cấu hình của endpoint đó |
| Có thể lọc series của recording rules? | Không; recording-rule outputs không đi qua scrape metric relabeling | Có thể, vì recording-rule outputs có thể được gửi remote write |
| Đường cấu hình | `scrape_configs[].metric_relabel_configs` | `remote_write[].write_relabel_configs` |

**Không dùng write relabeling để giải quyết thiếu RAM/đĩa local TSDB**: dữ liệu đã ở local pipeline trước khi được lọc cho remote endpoint. Muốn giảm tải local, hãy giảm nhãn/metrics tại nguồn, lọc target hoặc metric trước ingest, và theo dõi tác động của cấu hình.

## 7. Alert relabeling: trước khi gửi alert đến Alertmanager

`alert_relabel_configs` là cấu hình **cấp cao nhất** của Prometheus, không đặt trong mỗi `scrape_configs`. Nó áp dụng cho **nhãn của alert** sau khi các `external_labels` đã được thêm, trước khi gửi alert đến Alertmanager.

Ví dụ một cặp Prometheus HA có thể cùng đánh giá alert, nhưng dùng external label `replica` khác nhau:

```yaml
global:
  external_labels:
    cluster: prod-hcm
    replica: prometheus-a

alert_relabel_configs:
  - action: labeldrop
    regex: replica
```

Ý nghĩa: bỏ nhãn `replica` khỏi alert gửi đi, giúp hai Prometheus HA có thể tạo **tập nhãn alert giống nhau** để Alertmanager deduplicate khi các nhãn còn lại và danh tính alert tương ứng. Đây là ví dụ phổ biến cho HA, **không nên áp dụng mù quáng** nếu nhãn replica có giá trị định tuyến hoặc cần phân biệt nguồn cảnh báo.

Alert relabeling **không đổi định nghĩa recording/alerting rule trong file**, không thay giá trị sample trong TSDB, và không làm thay đổi kết quả truy vấn metric. Nó tác động lên **gói alert đi ra**. Nếu muốn thay đổi nhãn mà rule lưu/đánh giá, cần xem chính biểu thức và label trong rule.

## 8. Một rule relabeling được cấu tạo từ những trường nào?

Một quy tắc có dạng:

```yaml
- source_labels: [label_a, label_b]
  separator: ";"
  regex: "(.*)"
  action: replace
  target_label: some_label
  replacement: "$1"
```

**Cách xử lý theo thứ tự:**

1. Lấy giá trị của các nhãn trong `source_labels`, theo đúng thứ tự đã khai báo.
2. Nối các giá trị đó bằng `separator` (mặc định `;`). Nhãn không có mặt thường đóng góp chuỗi rỗng.
3. So khớp chuỗi kết quả với `regex` bằng **RE2**. Regex trong relabeling được xem như **được neo vào toàn bộ chuỗi**; muốn tìm một phần phải biểu diễn điều đó rõ, ví dụ `.*api.*`.
4. Thực hiện `action`; tùy action, dùng `target_label` và `replacement`.
5. Áp dụng **quy tắc tiếp theo trên tập nhãn đã được biến đổi bởi quy tắc trước**.

Giá trị mặc định thường gặp: `separator: ";"`, `regex: "(.*)"`, `replacement: "$1"` và `action: replace`. Trường `target_label` cần thiết cho những thao tác ghi nhãn như `replace`. Các action khác có bộ trường hợp lệ riêng; không sao chép toàn bộ field cho mọi action nếu chúng không được hỗ trợ.

### Ví dụ ghép hai nguồn label

```yaml
relabel_configs:
  - source_labels: [environment, service]
    separator: "/"
    regex: "([^/]+)/([^/]+)"
    target_label: workload
    replacement: "$1:$2"
    action: replace
```

Nếu target có `environment="prod"` và `service="orders"`, nhãn mới `workload="prod:orders"`. Nếu thiếu một giá trị và regex không khớp, rule `replace` **không ghi nhãn mới** theo ví dụ này. Regex phải được thiết kế theo định dạng nguồn; không giả định mọi label đều luôn có mặt.

### RE2 và những chi tiết dễ gây lỗi

- RE2 không hỗ trợ một số kỹ thuật regex như **lookaround**; đừng sao chép một regex PCRE phức tạp vào Prometheus mà không kiểm tra.
- Regex khớp **toàn bộ chuỗi** sau khi Prometheus neo; `regex: api` không khớp `api-prod`, còn `regex: "api.*"` có thể khớp.
- Khi `source_labels` chứa nhiều nhãn, phép nối mặc định là `;`, ví dụ `"prod;orders"`.
- Các bước chạy tuần tự: một rule `labeldrop` có thể xóa nhãn mà rule sau định dùng.
- Rule không khớp regex sẽ có hành vi tùy `action`: với `replace` thường không thay đổi; với `keep` target/sample sẽ bị loại.

## 9. Các action quan trọng và cách dùng đúng

| Action | Tác dụng | Trường hợp thường dùng |
| --- | --- | --- |
| `replace` | Thay hoặc tạo nhãn đích từ regex/replacement | Gắn `team`, `service`, thay `__address__` |
| `keep` | Giữ đối tượng **chỉ khi** regex khớp giá trị nguồn | Chỉ scrape namespace production |
| `drop` | Bỏ đối tượng **khi** regex khớp | Bỏ target test hoặc metric debug |
| `labelmap` | Đổi/sao chép **tên nhãn** khớp regex sang tên mới | Chọn metadata Kubernetes để giữ |
| `labeldrop` | Xóa những **nhãn có tên** khớp regex | Bỏ nhãn không cần trong dữ liệu đi ra |
| `labelkeep` | Giữ chỉ các **tên nhãn** khớp regex, bỏ các nhãn còn lại | Giới hạn tập nhãn cho một pipeline cụ thể |
| `hashmod` | Băm chuỗi nguồn, lấy phần dư theo `modulus`, ghi vào nhãn đích | Phân shard danh sách target |
| `lowercase` / `uppercase` | Chuẩn hóa chữ hoa/chữ thường của giá trị nguồn rồi ghi nhãn đích | Chuẩn hóa `environment` hoặc `region` |
| `keepequal` / `dropequal` | So sánh giá trị nguồn với giá trị của `target_label` | Giữ/bỏ khi hai giá trị bằng/khác nhau |

**Lưu ý:** `labelmap`, `labeldrop` và `labelkeep` khớp trên **tên nhãn**, không phải giá trị nhãn. Ví dụ `labeldrop regex: "pod_uid"` xóa nhãn tên `pod_uid`; nó không xóa mọi nhãn có giá trị là một pod UID.

### Ví dụ: bỏ target dev trước scrape

```yaml
relabel_configs:
  - source_labels: [environment]
    regex: dev
    action: drop
```

### Ví dụ: bỏ một metric debug sau scrape

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "debug_.*"
    action: drop
```

### Ví dụ: giữ một số Kubernetes pod labels

```yaml
relabel_configs:
  - action: labelmap
    regex: "__meta_kubernetes_pod_label_(app|team)"
    replacement: "$1"
```

Hai metadata `__meta_kubernetes_pod_label_app` và `__meta_kubernetes_pod_label_team` có thể được chuyển thành nhãn `app` và `team`. Đừng dùng `labelmap regex: "__meta_kubernetes_pod_label_(.*)"` một cách vô hạn định cho mọi pod label; metadata biến thiên có thể làm tăng cardinality.

### Ví dụ: hashmod cho sharding target

```yaml
relabel_configs:
  - source_labels: [__address__]
    modulus: 2
    target_label: __tmp_shard
    action: hashmod

  - source_labels: [__tmp_shard]
    regex: "0"
    action: keep
```

Đây là **cấu hình cho shard 0 trong hai shard**. Một Prometheus khác dùng `regex: "1"` với cùng cách băm có thể nhận phần target còn lại. Bài toán sharding phải đồng bộ cấu hình giữa các shard, xử lý HA và quan sát target bị mất; nếu chỉ dùng cấu hình trên ở một Prometheus duy nhất, các target thuộc shard 1 sẽ **không được scrape**.

## 10. Bài toán blackbox exporter minh họa target relabeling

Ví dụ Prometheus cần kiểm tra HTTP `https://shop.example.com/health` bằng Blackbox Exporter chạy tại `blackbox:9115`. Target ban đầu là **URL cần probe** nhưng endpoint được Prometheus scrape phải là exporter.

```yaml
scrape_configs:
  - job_name: blackbox-http
    metrics_path: /probe
    params:
      module: ["http_2xx"]
    static_configs:
      - targets:
          - "https://shop.example.com/health"
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target

      - source_labels: [__param_target]
        target_label: instance

      - target_label: __address__
        replacement: "blackbox:9115"
```

### Theo dõi từng bước thay đổi

| Giai đoạn | `__address__` | `__param_target` | `instance` |
| --- | --- | --- | --- |
| Target mới được tạo | `https://shop.example.com/health` | Chưa có | Chưa có nếu chưa được gán |
| Sau rule 1 | Giữ nguyên | `https://shop.example.com/health` | Chưa có |
| Sau rule 2 | Giữ nguyên | Giữ nguyên | `https://shop.example.com/health` |
| Sau rule 3 | `blackbox:9115` | Giữ nguyên | Giữ URL cần probe |

Request scrape được gửi tới Blackbox Exporter, xấp xỉ:

```text
GET http://blackbox:9115/probe?module=http_2xx&target=https%3A%2F%2Fshop.example.com%2Fhealth
```

Exporter mới thực hiện HTTP probe tới `shop.example.com`. `up{job="blackbox-http"}=1` chỉ cho biết **lấy metrics từ exporter thành công**; `probe_success{job="blackbox-http"}=1` mới là tín hiệu probe đạt theo module. Ví dụ cho thấy **target relabeling có thể điều hướng địa chỉ scrape**, điều mà `metric_relabel_configs` không làm được vì lúc đó request HTTP đã xong.

## 11. Vị trí các rule trong cấu trúc `prometheus.yml`

Lỗi cấu hình phổ biến là đặt đúng rule nhưng **sai cấp YAML**. Ví dụ tổng hợp các vị trí:

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-hcm

scrape_configs:
  - job_name: orders-api
    static_configs:
      - targets: ["orders-1:8080", "orders-2:8080"]
        labels:
          environment: production

    # 1. Trước scrape: nhãn của target.
    relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep

    # 2. Sau scrape: nhãn của sample, trước local TSDB.
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*"
        action: drop

# 3. Trước gửi sample đến endpoint remote write.
remote_write:
  - url: https://metrics-receiver.example.com/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "(api_.*|prometheus_.*)"
        action: keep

# 4. Trước gửi alerts sang Alertmanager.
alert_relabel_configs:
  - action: labeldrop
    regex: replica
```

Đây là cấu hình **minh họa vị trí**, không phải bản cài đặt production hoàn chỉnh: `remote_write.url` chỉ là địa chỉ giả định và cần cơ chế TLS, xác thực, quyền mạng và khả năng nhận dữ liệu phù hợp. Không sử dụng một regex `keep` quá hẹp nếu nó vô tình loại metrics thiết yếu cho backend.

## 12. Relabeling thay đổi danh tính series như thế nào?

Prometheus lưu một time series theo **tên metric + toàn bộ bộ nhãn cuối cùng**. Vì vậy các thao tác `replace`, `labelmap` hoặc `labeldrop` có thể làm thay đổi danh tính của dữ liệu mới.

Giả sử trước thay đổi:

```text
http_requests_total{job="orders",instance="orders-1:8080",environment="prod"} 100
```

Sau khi relabeling đổi `environment="prod"` thành `environment="production"`:

```text
http_requests_total{job="orders",instance="orders-1:8080",environment="production"} 110
```

Dù vẫn là một Counter từ cùng tiến trình, hai bộ nhãn khác nhau tạo ra **hai series khác nhau**. Series cũ không bị sửa ngược lịch sử; nó dừng nhận mẫu mới và cuối cùng trở nên stale đối với instant query. Grafana hoặc alerting rule vẫn lọc `environment="prod"` có thể không thấy dữ liệu mới sau khi cấu hình được áp dụng.

### Không coi relabeling là phép cộng

Nếu muốn xem tổng tốc độ của nhiều instance:

```promql
sum by (job) (
  rate(http_requests_total{environment="production"}[5m])
)
```

Đó là thao tác tổng hợp qua PromQL, không phải xóa nhãn `instance` bằng relabeling. Việc xóa nhãn phân biệt quá sớm có thể làm **trùng danh tính series** hoặc đánh mất khả năng phát hiện instance riêng lẻ.

### Cardinality thay đổi ra sao?

Với 8 instance, 10 route và 3 status hợp lệ trên mỗi route, một Counter có thể tạo tối đa:

```text
8 instance × 10 route × 3 status = 240 series
```

Nếu sao chép thêm nhãn `request_id` có giá trị mới mỗi request, cardinality có thể tăng rất mạnh. Xóa nhãn đó bằng `metric_relabel_configs` có thể gây **va chạm** nếu sample chứa nhiều giá trị request ID trong một lượt scrape. Thiết kế đúng là không đưa `request_id` vào metric labels ngay từ ứng dụng.

Nếu sử dụng classic histogram, mỗi tổ hợp nhãn còn được nhân bởi số bucket, `_sum` và `_count`; việc gắn thêm metadata bằng target relabeling có thể ảnh hưởng **tất cả** các series của target đó.

## 13. Relabeling không làm được những việc gì?

Đây là ranh giới quan trọng khi chọn giải pháp:

| Mong muốn | Relabeling có phù hợp? | Cách làm thích hợp hơn nếu không |
| --- | --- | --- |
| Chỉ scrape các target `production` | **Có, target relabeling** | — |
| Đổi endpoint từ URL cần probe sang Blackbox Exporter | **Có, target relabeling** | — |
| Bỏ một nhóm metric debug khỏi local TSDB | **Có, metric relabeling** | Tốt hơn nếu còn có thể bỏ instrumentation debug ở nguồn |
| Gửi chỉ metric nghiệp vụ tới remote write A | **Có, write relabeling** | — |
| Bỏ external label `replica` trước khi gửi alert HA | **Có, alert relabeling** | — |
| Cộng hai Counter khác nhau thành một số có ý nghĩa | **Không** | PromQL `sum(rate(...))` hoặc recording rule |
| Sửa giá trị sample số thực từ 100 thành 200 | **Không** | Sửa nguồn đo hoặc dùng PromQL cho phép tính sau ingest |
| Giảm dữ liệu exporter phải tạo/gửi qua HTTP bằng metric relabeling | **Không** | Bớt metric/labels tại nguồn hoặc chọn ít target hơn |
| Xóa ngay series lịch sử sau đổi label | **Không** | Retention, TSDB admin APIs có kiểm soát hoặc cơ chế retention backend |
| Tạo dashboard hiển thị 0 cho một metric chưa từng phát sinh | **Không mặc định** | Pre-initialize Counter/Gauge có nghĩa tại nguồn, kiểm tra absent/no data |
| Chỉnh tên nhóm alert hiển thị trên Grafana mà không đổi TSDB | **Có thể với alert relabeling tới Alertmanager**, không đổi metric local | Chọn đúng nơi muốn đổi: rule labels, Alertmanager hay Grafana |

Relabeling là **biến đổi nhãn**, không phải thay thế cho thiết kế mô hình dữ liệu, loại metric và truy vấn PromQL.

## 14. Kiểm tra relabeling trước và sau khi áp dụng

### Bước 1 — Kiểm tra tệp cấu hình

```bash
promtool check config /etc/prometheus/prometheus.yml
```

Trong Docker Compose nếu file đã bind-mount vào container:

```powershell
docker compose exec prometheus /bin/promtool check config /etc/prometheus/prometheus.yml
```

Kiểm tra này phát hiện nhiều lỗi cú pháp/schema, nhưng **không chứng minh target mới truy cập được** hay các regex đang cho ra tập label như dự kiến. Cần kiểm tra runtime.

### Bước 2 — Reload cấu hình đúng cơ chế

Khi chỉ thay `prometheus.yml`/rules, có thể gửi `SIGHUP` tới tiến trình Prometheus. Trong Docker Compose:

```powershell
docker compose kill --signal=SIGHUP prometheus
```

Hoặc nếu server đã được khởi động với `--web.enable-lifecycle` và endpoint quản trị được bảo vệ:

```bash
curl -X POST http://127.0.0.1:9090/-/reload
```

HTTP reload **không được bật mặc định**. Không bật `--web.enable-lifecycle` chỉ để làm lab trên một server công khai, vì flag còn mở cơ chế quản lý vòng đời server. Nếu thay startup flags thì phải restart/recreate tiến trình chứ không chỉ reload config.

### Bước 3 — Kiểm tra target relabeling

Mở giao diện **Status → Service Discovery** và **Status → Targets**. Xem:

- **Discovered labels** trước khi target relabeling; ở đây có thể có `__meta_*`.
- **Target labels** sau relabeling, gồm `job`, `instance`, `environment` và các nhãn khác được giữ lại.
- Các target bị drop và nguyên nhân đến từ các `keep/drop` rules.
- **Scrape URL**, trạng thái `UP/DOWN` và `Last Error` của target còn được scrape.

API `/api/v1/targets` cũng trả danh sách target cùng các trường như `discoveredLabels`, `labels`, `scrapeUrl` và `health` để đối chiếu. Đừng kiểm tra chỉ ở `/metrics` của ứng dụng: relabeling diễn ra ở Prometheus, nên response gốc không nhất thiết chứa những nhãn target bổ sung sau discovery.

### Bước 4 — Kiểm tra metric relabeling và lượng mẫu

```promql
# Số mẫu scrape từ exporter, trước metric relabeling.
scrape_samples_scraped{job="orders-api"}

# Số mẫu còn lại sau metric relabeling.
scrape_samples_post_metric_relabeling{job="orders-api"}

# Tình trạng scrape sau target relabeling.
up{job="orders-api"}

# Số series của metric nghiệp vụ hiện được chọn.
count(api_http_requests_total{job="orders-api"})

# Có còn metric debug bị drop trong local TSDB không?
{job="orders-api",__name__=~"debug_.*"}
```

Nếu `scrape_samples_post_metric_relabeling` giảm sau khi thêm filter, chứng tỏ một số samples bị loại trước ingest. Không suy ra chi phí HTTP scrape đã giảm; cần xem `scrape_samples_scraped` và `scrape_duration_seconds`.

### Bước 5 — Kiểm tra remote write và alerts riêng biệt

`write_relabel_configs` có thể thay đổi dữ liệu gửi đến remote endpoint nhưng **không đổi kết quả query local**. Cần kiểm tra tại backend nhận dữ liệu và self-metrics queue/remote write để biết kết quả; không lấy việc local query còn metric làm bằng chứng remote đã nhận.

`alert_relabel_configs` tác động nhãn alert gửi Alertmanager, nên kiểm tra **nhãn alert tại Alertmanager** hoặc log/telemetry của đường alerting, không chỉ nhìn nhãn của sample trong TSDB.

## 15. Thực hành suy luận pipeline từng bước

Giả sử discovery trả hai target:

```text
Target A:
  __address__ = api-1:8000
  environment = production
  team = core

Target B:
  __address__ = api-2:8000
  environment = staging
  team = core
```

Trong `prometheus.yml`:

```yaml
scrape_configs:
  - job_name: api
    static_configs:
      - targets: ["api-1:8000"]
        labels:
          environment: production
          team: core
      - targets: ["api-2:8000"]
        labels:
          environment: staging
          team: core

    relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep
      - target_label: service
        replacement: checkout

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "internal_debug_.*"
        action: drop
```

### Dự đoán đúng đường đi

1. **Target relabeling** đọc `environment` của A và B: A được giữ, B bị drop. Không có HTTP scrape đến B từ job này.
2. Quy tắc tiếp theo gắn `service="checkout"` cho A.
3. Prometheus scrape `http://api-1:8000/metrics`; sample của ứng dụng mang các nhãn target đã được gắn.
4. **Metric relabeling** loại các series tên `internal_debug_.*` trong response của A, nhưng không làm việc scrape A kết thúc sớm hơn.
5. Các samples còn lại vào local TSDB. Recording rules/PromQL có thể đọc dữ liệu đó.
6. Nếu có remote write, **write relabeling** quyết định thêm dữ liệu nào rời Prometheus; nó không thay đổi việc B đã bị drop từ bước 1.

**Bài học về vị trí:** không thể chuyển một rule từ `relabel_configs` sang `metric_relabel_configs` mà vẫn mong kết quả “không gửi HTTP đến target staging”. Khi rule chạy sau scrape, chi phí HTTP và parsing đã phát sinh.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đặt `relabel_configs` thay cho `metric_relabel_configs` khi muốn lọc `__name__` | Target relabeling không có dữ liệu metric sample để lọc theo tên | Dùng metric relabeling cho metric name |
| Đặt `metric_relabel_configs` khi muốn bỏ toàn bộ target | Target vẫn bị scrape, không giảm tải mạng/parse | `relabel_configs` với `keep/drop` |
| Dùng `labeldrop regex: "prod"` để lọc giá trị nhãn `environment` | `labeldrop` khớp **tên nhãn**, không khớp giá trị | Dùng `source_labels: [environment]` + `keep/drop` |
| Quên rằng regex được neo | `regex: api` không khớp `api-prod` | Sử dụng `api.*` nếu thực sự muốn match tiền tố |
| Sao chép mọi `__meta_*` sang nhãn public | Cardinality/churn tăng theo pod metadata | Chỉ giữ nhãn cần cho query, hạn chế metadata động |
| Xóa `instance` trên nhiều target | Series bị va chạm hoặc không còn phân biệt nguồn | Giữ khóa target duy nhất; tổng hợp bằng PromQL |
| Xóa `code` của Counter nhiều mã | Có thể nhập các bộ đếm khác nhau thành cùng danh tính | Giữ `code`; `sum without(code)(rate(...))` |
| Lọc metric tại remote write rồi mong giảm local TSDB | Dữ liệu local vẫn được lưu | Lọc sớm hơn hoặc sửa instrumentation |
| Dùng alert relabeling để sửa metric labels trong TSDB | Không có tác dụng với local query | Sửa nhãn ở đúng giai đoạn |
| Thêm `keep` quá hẹp và không có alert target count | Bỏ hết target, mất cả `up` của chúng | Dùng Service Discovery/Targets và alert số lượng target |
| Nghĩ `up=0` bao gồm target bị drop | `up` có thể **không tồn tại** cho target bị drop | Theo dõi count targets và tính toàn vẹn discovery |
| Chỉ kiểm tra config valid mà không kiểm tra dữ liệu | Regex hợp lệ nhưng target/metric sai vẫn xảy ra | Kiểm tra labels, scrape URLs, sample counts, Grafana/rules |

## 17. Bài tập và đáp án

### Bài 1 — Chọn đúng giai đoạn

**Yêu cầu:** Chỉ scrape các pod có nhãn `monitoring="enabled"`; đồng thời loại metric `go_gc_.*` khỏi local TSDB.

**Đáp án:** Dùng **`relabel_configs`** với `keep` trên nhãn pod discovery để chọn target, và **`metric_relabel_configs`** với `drop` trên `__name__` để lọc mẫu sau scrape. Không đảo vị trí hai nhóm.

### Bài 2 — Cùng một regex nhưng tác động khác nhau

Giả sử `environment="staging"` trên target. Rule:

```yaml
- source_labels: [environment]
  regex: production
  action: keep
```

**Hỏi:** Đặt dưới `relabel_configs` khác gì đặt dưới `metric_relabel_configs`?

**Đáp án:** Ở `relabel_configs`, target staging bị bỏ **trước scrape**. Ở `metric_relabel_configs`, Prometheus vẫn scrape target và sau đó loại các **samples** không khớp (với giả định nhãn `environment` đã được gắn cho sample), còn `up` tự sinh vẫn có thể hiện diện. Vì vậy tác động đến tải mạng và nội dung local TSDB khác nhau.

### Bài 3 — Vì sao một metric không còn trong backend từ xa?

Server có local `api_http_requests_total`, nhưng remote storage không thấy. Trong cấu hình:

```yaml
remote_write:
  - url: https://remote.example.com/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "process_.*"
        action: keep
```

**Đáp án:** `api_http_requests_total` không khớp `process_.*` nên bị loại **trên đường remote write**, dù local vẫn có. Nếu muốn gửi cả hai nhóm, cập nhật regex sau khi đánh giá phạm vi metric, băng thông và cardinality ở backend.

### Bài 4 — Xóa nhãn không phải phép aggregation

Có:

```text
http_requests_total{method="GET",code="200"} 120
http_requests_total{method="GET",code="500"} 3
```

**Hỏi:** Dùng `labeldrop regex: code` có tạo ra một series Counter tổng 123 không?

**Đáp án:** Không. Hai series có thể trở thành cùng tên và bộ nhãn, gây va chạm/duplicate samples. Muốn tính request/giây không phân biệt code: `sum without(code)(rate(http_requests_total[5m]))`.

### Bài 5 — Alert HA cần khử khác biệt replica

Hai Prometheus cùng giám sát một cụm và tạo alert giống nhau, chỉ khác `external_labels.replica`. Nhóm muốn Alertmanager nhận cùng danh tính alert để dedup.

**Đáp án:** Có thể dùng `alert_relabel_configs` với `action: labeldrop`, `regex: replica` **sau khi đánh giá tác động đến định tuyến/nhận diện nguồn**. Quy tắc này tác động alert gửi đi, không tự xóa nhãn replica trên mọi local metric.

### Bài 6 — Suy luận từ biểu đồ trống

Sau khi thêm target relabeling, `up{job="orders-api"}` biến mất hoàn toàn. Bạn có thể kết luận tất cả target `up=0` không?

**Đáp án:** Không. Rule `keep/drop` có thể loại sạch target trước scrape, nên không còn series `up` để so sánh. Kiểm tra **Service Discovery**, target relabel rules, API targets và số lượng target dự kiến. Nếu một target còn được scrape nhưng scrape lỗi thì mới có thể thấy `up=0`.

## 18. Checklist khi review relabeling trước production

1. **Mục tiêu là gì?** Chọn target, lọc sample local, lọc remote write hay đổi nhãn alert?
2. Cấu hình đã nằm **đúng vị trí YAML** tương ứng với giai đoạn chưa?
3. `source_labels` đã có mặt **ở giai đoạn đó** chưa (ví dụ `__meta_*` chỉ ở target discovery)?
4. Regex đã được thiết kế cho **khớp toàn chuỗi** theo RE2 chưa?
5. Thứ tự rule có gây mất nhãn nguồn trước khi dùng ở rule sau không?
6. Khi thay `__address__`, `__scheme__`, `__metrics_path__` hoặc `__param_*`, scrape URL cuối có đúng không?
7. Sau sao chép/drop nhãn, **job/instance và các nhãn nguồn còn phân biệt được** các instance không?
8. Có nguy cơ hai series khác nhau bị biến thành **cùng tên metric + cùng tập nhãn** không?
9. Có nhãn `user_id`, `request_id`, `pod_uid` hoặc annotation động gây cardinality/churn không?
10. Có giữ được các metrics bắt buộc cho SLO, recording/alerting rules và dashboard Grafana không?
11. Với remote write, đã hiểu external labels được thêm **trước write relabeling** và mỗi endpoint có filter riêng chưa?
12. Với alert relabeling, đã kiểm tra route/dedup Alertmanager và không lộ quyền quản trị không cần thiết?
13. Đã chạy `promtool check config`, reload có kiểm soát và xác minh runtime chưa?
14. Đã so sánh `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`, `up` và danh sách target thực chưa?
15. Đã chuẩn bị rollback nếu nhãn thay đổi khiến PromQL/Grafana mất các series mới chưa?

**Kết luận:** Relabeling không chỉ là vài thao tác regex. Nó là **quyết định đưa hoặc không đưa target/sample/alert đi tiếp tại một ranh giới cụ thể của pipeline**. Hãy luôn trả lời ba câu hỏi trước khi viết rule: **đối tượng là gì, bước này chạy lúc nào, và danh tính cuối cùng của series/alert sẽ ra sao?** Khi hiểu đúng bốn giai đoạn, việc thiết kế nhãn, giảm cardinality, quan sát TSDB và vận hành Prometheus sẽ rõ ràng và an toàn hơn.

### Tài liệu Prometheus chính thức để đối chiếu

- [Prometheus – Configuration: relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config)
- [Prometheus – Configuration: scrape_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#scrape_config)
- [Prometheus – Configuration: remote_write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#remote_write)
- [Prometheus – Configuration: alert_relabel_configs](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Data model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus – PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – HTTP API: targets](https://prometheus.io/docs/prometheus/latest/querying/api/#targets)
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/)
