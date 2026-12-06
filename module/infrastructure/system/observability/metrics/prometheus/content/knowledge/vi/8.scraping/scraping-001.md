# Vòng đời một lần scrape từ yêu cầu HTTP đến ghi mẫu

## 1. Bức tranh tổng thể

Trong hệ thống **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập số liệu dạng chuỗi thời gian (*time series*) từ ứng dụng và exporter, dùng nhãn để phân tích, cung cấp PromQL, recording/alerting rules, dữ liệu cho Grafana và các chức năng vận hành TSDB. Điểm xuất phát của những khả năng đó thường là một hoạt động rất ngắn: **scrape**.

Một *scrape* là lần Prometheus lấy dữ liệu metric từ **một target** theo lịch, thường qua HTTP. Target là một endpoint cung cấp metric; job là nhóm target dùng chung cấu hình scrape. Lịch scrape có thể lặp lại nhiều lần đối với mỗi target và nhiều target được thu thập song song. Kết quả của một lần scrape không phải một file log hay một trace: đó là tập các mẫu metric, mỗi mẫu thuộc một series được nhận diện bởi **tên metric + tập nhãn**.

Bài thuộc chương **Thu thập** và tập trung vào câu hỏi: *Từ lúc Prometheus chuẩn bị gửi HTTP request tới khi mẫu có mặt trong TSDB, dữ liệu trải qua những bước nào và có thể thất bại ở đâu?*

Sau bài này, bạn có thể:

- Mô tả thứ tự **discovery → target relabeling → lập lịch → HTTP GET → parse → thêm nhãn → metric relabeling → kiểm tra/ghi mẫu**.
- Phân biệt HTTP trả `200 OK` với việc một scrape được Prometheus coi là thành công.
- Đọc `up`, `scrape_duration_seconds`, `scrape_samples_scraped` và các metric liên quan để tìm lỗi.
- Giải thích sự khác nhau giữa series đang được scrape, series bị loại, series bị stale và mẫu đã lưu trong TSDB.
- Đánh giá sơ bộ ảnh hưởng của scrape interval, timeout và cardinality đến tài nguyên.

## 2. Đường đi của một lần scrape

```mermaid
sequenceDiagram
    autonumber
    participant SD as Discovery / cấu hình
    participant S as Prometheus scraper
    participant E as Target / exporter
    participant T as TSDB cục bộ
    participant Q as PromQL / rules / Grafana

    SD->>S: Danh sách target, job, nhãn sau target relabel
    Note over S: Lên lịch theo scrape_interval
    S->>E: HTTP GET /metrics (Accept, timeout, xác thực nếu có)
    E-->>S: HTTP response + metric exposition
    Note over S: Kiểm tra phản hồi, parse, chuẩn hóa nhãn
    Note over S: Metric relabeling, giới hạn, xác thực mẫu
    S->>T: Append các mẫu và metric trạng thái scrape
    Note over T: Head/WAL; tạo block và dọn dữ liệu theo retention ở nền
    T-->>Q: Dữ liệu có thể truy vấn theo thời gian và nhãn
```

Sơ đồ thể hiện một lần scrape **thành công**. Nhánh thất bại có thể xảy ra tại HTTP, giải mã định dạng, kiểm tra giới hạn hoặc ghi dữ liệu. Prometheus ghi nhận trạng thái scrape và, khi phù hợp, xử lý *staleness* cho các series cũ.

Hãy tách ba lớp để tránh nhầm lẫn:

1. **Trước khi scrape:** chọn đúng target và tạo thông số cho nó.
2. **Trong lần scrape:** gửi request, đọc nội dung, chuyển từng metric thành mẫu hợp lệ và áp dụng quy tắc lọc.
3. **Sau khi scrape:** lưu dữ liệu vào TSDB, phục vụ truy vấn và đánh giá rules; các tác vụ như tạo block, retention và remote write vận hành theo cơ chế riêng.

## 3. Bước 0 — Prometheus biết cần scrape ai bằng cách nào?

Prometheus bắt đầu từ `scrape_configs` trong cấu hình. Danh sách target có thể đến từ `static_configs` hoặc cơ chế service discovery, chẳng hạn Kubernetes, file SD hoặc hệ thống quản lý dịch vụ. Discovery có thể liên tục cập nhật danh sách; Prometheus không cần restart chỉ vì một target xuất hiện hoặc biến mất qua cơ chế discovery đã cấu hình.

Ví dụ một cấu hình tối thiểu:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s
  evaluation_interval: 30s

scrape_configs:
  - job_name: checkout-api
    metrics_path: /metrics
    scheme: http
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          environment: staging
```

Trong ví dụ, có **một job** và **hai target**, mỗi target có endpoint như `http://checkout-1:8080/metrics`. Nếu job không ghi đè, nó dùng `global.scrape_interval: 15s` và `global.scrape_timeout: 5s`. `evaluation_interval: 30s` điều khiển đánh giá rules, **không** quyết định khi nào một lần scrape xảy ra.

### 3.1. Target relabeling xảy ra trước HTTP

`relabel_configs` hoạt động trên **nhãn và thông tin target** trước khi scrape. Nó có thể giữ/bỏ target, chọn địa chỉ, thay đường dẫn metric hoặc gán nhãn để định danh workload. Một số nhãn nội bộ thường gặp:

| Nhãn nội bộ | Ý nghĩa trong quá trình xây target |
| --- | --- |
| `__address__` | Địa chỉ host:port để scrape |
| `__scheme__` | `http` hoặc `https` |
| `__metrics_path__` | Đường dẫn endpoint metric |
| `__param_<name>` | Giá trị tham số URL khi cấu hình scrape parameter |
| `__meta_*` | Metadata do service discovery cung cấp, có thể dùng làm nguồn cho relabeling |

Các nhãn nội bộ dùng trong giai đoạn xây target, phần lớn **không trở thành nhãn metric lưu trong TSDB**. Target có thể bị `drop` trước khi gửi bất kỳ request nào. Với target đã được giữ lại, Prometheus tạo các nhãn nhận diện phổ biến như `job` và `instance` (mặc định `instance` thường là địa chỉ target nếu chưa được đặt lại).

Ví dụ lọc chỉ các target có metadata được map thành nhãn `environment=staging`:

```yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ['checkout-1:8080', 'checkout-2:8080']
        labels:
          environment: staging
    relabel_configs:
      - source_labels: [environment]
        regex: staging
        action: keep
```

Đây là ví dụ giữ target theo nhãn đã gắn tĩnh. Với Kubernetes discovery, nhãn nguồn thường đến từ `__meta_kubernetes_*` và cần được biến đổi theo nhu cầu thực tế. `relabel_configs` khác với `metric_relabel_configs`: hai cơ chế tác động ở **hai thời điểm khác nhau**.

## 4. Bước 1 — Lập lịch, mở kết nối và gửi HTTP GET

Đến thời điểm được lập lịch, scraper gửi một yêu cầu HTTP tới URL đã xây dựng từ scheme, địa chỉ, path và tham số. Với ví dụ trên:

```http
GET /metrics HTTP/1.1
Host: checkout-1:8080
Accept: application/openmetrics-text; version=1.0.0; ..., text/plain; version=0.0.4; ...
```

Header `Accept` ở đây được **rút gọn để minh họa**. Prometheus có thể thương lượng nhiều định dạng exposition và gửi ưu tiên tùy phiên bản, tính năng đã bật và cấu hình `scrape_protocols`. Không nên hardcode danh sách đó chỉ dựa trên ví dụ. Với target cần bảo mật, request còn có thể được cấu hình TLS, bearer token, basic auth hoặc các cơ chế HTTP client tương ứng.

Các yếu tố quan trọng của request:

- **`scrape_interval`:** khoảng cách định kỳ giữa các lần Prometheus cố gắng scrape target, ví dụ `15s`.
- **`scrape_timeout`:** thời gian tối đa chờ hoàn tất một lần scrape, ví dụ `5s`; timeout có hiệu lực không được lớn hơn interval có hiệu lực.
- **`metrics_path`:** mặc định `/metrics`, nhưng một số framework sử dụng endpoint khác, ví dụ `/actuator/prometheus` khi được bật và cấu hình phù hợp.
- **`scheme`:** mặc định `http`; đổi thành `https` nếu target cung cấp HTTPS và cấu hình TLS hợp lệ.

Prometheus **chủ động kéo** metric từ exporter. Target không cần biết Prometheus sẽ truy vấn bao nhiêu lần, chỉ cần trả đúng định dạng tại endpoint được cấu hình. Đây là mô hình pull chủ đạo; một số trường hợp đặc biệt có thành phần như Pushgateway, nhưng không làm thay đổi luồng scrape từ Prometheus đến endpoint mà nó thu thập.

### 4.1. HTTP `200 OK` chỉ mới là một điều kiện

Một HTTP response có mã trạng thái thành công nhưng body bị hỏng, không đúng định dạng đã thương lượng hoặc vượt giới hạn thu thập vẫn có thể khiến Prometheus đánh dấu lần scrape thất bại. Ngược lại, endpoint trả `404`, `500`, bị từ chối kết nối, lỗi DNS, TLS hoặc timeout sẽ không cung cấp một lần scrape hợp lệ.

Do đó kiểm tra bằng `curl` chỉ xác nhận được một phần: URL có thể truy cập và trả nội dung tại thời điểm kiểm tra. Kết luận Prometheus thực sự ingest thành công phải kiểm tra kết quả **từ phía Prometheus**.

## 5. Bước 2 — Exporter công bố dữ liệu metric

Endpoint `/metrics` không phải một API JSON tùy ý. Nó công bố metric ở định dạng exposition được Prometheus hỗ trợ, chẳng hạn Prometheus text format hoặc OpenMetrics. Một phản hồi kiểu Prometheus text minh họa:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; version=0.0.4; charset=utf-8
```

```text
# HELP http_requests_total Total HTTP requests processed.
# TYPE http_requests_total counter
http_requests_total{method="GET",route="/orders",code="200"} 4821
http_requests_total{method="POST",route="/orders",code="500"} 12

# HELP app_inflight_requests Number of requests in progress.
# TYPE app_inflight_requests gauge
app_inflight_requests 7

# HELP http_request_duration_seconds Duration of HTTP requests.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{route="/orders",le="0.1"} 730
http_request_duration_seconds_bucket{route="/orders",le="0.5"} 940
http_request_duration_seconds_bucket{route="/orders",le="+Inf"} 1000
http_request_duration_seconds_sum{route="/orders"} 182.6
http_request_duration_seconds_count{route="/orders"} 1000
```

Phần `# HELP` mô tả metric, `# TYPE` khai báo loại metric theo text exposition, các dòng còn lại là mẫu số. Trong ví dụ:

- `http_requests_total` là **counter**: giá trị tích lũy, thường chỉ tăng, nhưng có thể reset khi tiến trình khởi động lại.
- `app_inflight_requests` là **gauge**: giá trị tức thời, có thể tăng hoặc giảm.
- `http_request_duration_seconds` là **classic histogram**: các bucket cộng dồn, `_sum` và `_count` biểu thị tổng thời lượng và số quan sát. Bucket `le="+Inf"` chứa mọi quan sát.

Exporter phải bảo đảm định dạng và ý nghĩa metric nhất quán. Prometheus không tự biết `/orders` là endpoint nghiệp vụ hay `http_requests_total` có đúng ý nghĩa hay không; nó dựa trên dữ liệu được ứng dụng instrument. Với OpenMetrics hoặc native histogram, chi tiết mã hóa và kiểu mẫu có thể khác với text exposition ở trên, nhưng nguyên tắc chung vẫn là đọc mẫu và chuyển chúng thành chuỗi thời gian.

### 5.1. Giá trị, nhãn và thời gian

Một series được định danh bằng tên metric và tập nhãn. Ví dụ:

```text
http_requests_total{job="checkout-api",instance="checkout-1:8080",method="GET",route="/orders",code="200"}
```

Thời gian scrape (hoặc timestamp hợp lệ do exporter cung cấp khi cấu hình cho phép) giúp tạo mẫu `(timestamp, value)` cho series đó. **Không nên nhầm nhãn với timestamp:** hai lần scrape cùng một tập nhãn là hai mẫu trên cùng một series, còn thay `instance` hoặc `code` sẽ tạo một series khác.

Prometheus mặc định gắn thời điểm thu thập nếu endpoint không cung cấp timestamp riêng. `honor_timestamps` liên quan việc có sử dụng timestamp từ exporter hay không; những timestamp quá cũ, trong tương lai hoặc trùng/đảo thứ tự có thể gây vấn đề ingest tùy ngữ cảnh. Khi instrument thông thường, để Prometheus quản lý thời điểm scrape là cách dễ vận hành.

## 6. Bước 3 — Parse, gắn nhãn và chuẩn hóa mẫu

Sau khi đọc response, Prometheus kiểm tra định dạng đã khai báo, parse tên metric, nhãn, giá trị, timestamp và metadata liên quan. Nó cần xác định mỗi mẫu thuộc series nào và kết hợp nhãn do exporter trả với nhãn target đã xác định trước đó.

Giả sử exporter trả:

```text
http_requests_total{method="GET",route="/orders",code="200"} 4821
```

Với target `checkout-1:8080` thuộc job `checkout-api`, nhãn sau kết hợp thường là:

```text
http_requests_total{job="checkout-api",instance="checkout-1:8080",environment="staging",method="GET",route="/orders",code="200"} 4821
```

Lưu ý nhãn kết quả còn phụ thuộc cấu hình relabeling và các nhãn thực tế exporter phát ra. Không phải mọi metric đều có nhãn `route`, `method` hay `code`.

### 6.1. Nếu exporter trùng tên nhãn với target?

Theo mặc định, `honor_labels: false` khiến nhãn target được ưu tiên khi trùng tên nhãn exporter. Nhãn bị trùng do exporter trả về thường được đổi sang dạng `exported_<label>`. Ví dụ exporter tự xuất `job="legacy"` trong khi scrape job là `checkout-api`, Prometheus giữ `job="checkout-api"` và có thể chuyển giá trị exporter sang `exported_job="legacy"`.

Nếu bật `honor_labels: true`, Prometheus ưu tiên nhãn exporter khi có xung đột và xử lý nhãn target xung đột theo cơ chế tương ứng. Tùy chọn này thường cần cân nhắc khi federation hoặc thu thập từ nguồn đã có hệ thống nhãn rõ ràng. Không bật chỉ để che giấu một lỗi thiết kế label.

### 6.2. Phân biệt nhãn metric với `external_labels`

`global.external_labels` dùng để bổ sung nhãn khi Prometheus giao tiếp với hệ thống bên ngoài, như Alertmanager, federation hoặc remote storage theo ngữ cảnh. Chúng không mặc nhiên xuất hiện như nhãn của tất cả series trong truy vấn PromQL cục bộ. Vì vậy không dùng `external_labels` thay cho `static_configs.labels` hoặc `relabel_configs` khi muốn phân nhóm các target trong truy vấn cục bộ.

## 7. Bước 4 — Metric relabeling và kiểm tra giới hạn

`metric_relabel_configs` chạy **sau khi Prometheus đọc/parse mẫu từ target và trước khi ingest**. Nó có thể đổi tên nhãn, xóa nhãn hoặc loại bỏ những series không cần lưu. Ví dụ:

```yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ['checkout-1:8080']
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
```

Quy tắc trên loại khỏi quá trình ingest những metric có tên bắt đầu bằng `debug_`. Target vẫn được scrape và exporter vẫn phải tạo/trả body chứa các metric đó: **metric relabeling giúp giảm số series/mẫu được lưu nhưng không giảm toàn bộ chi phí phát sinh ở phía exporter và truyền response**.

So sánh ba tầng lọc:

| Tầng | Thời điểm | Có thể ngăn HTTP scrape? | Ảnh hưởng chính |
| --- | --- | --- | --- |
| `relabel_configs` | Trước scrape, trên nhãn target | **Có**, nếu `drop` target | Chọn target, sửa địa chỉ và nhãn target |
| `metric_relabel_configs` | Sau parse mẫu, trước ingest | **Không** | Lọc/đổi series cần lưu |
| `write_relabel_configs` của `remote_write` | Trước khi gửi dữ liệu sang nơi lưu từ xa | **Không** | Lọc/đổi mẫu của luồng remote write, không thay đổi mẫu đã ingest cục bộ |

Đặc biệt, các metric trạng thái do scraper tự tạo như `up` được tạo trong luồng scrape của Prometheus và **không chịu `metric_relabel_configs` như các mẫu lấy từ exporter**.

### 7.1. Giới hạn và tính hợp lệ có thể khiến scrape thất bại

Một job có thể cấu hình các giới hạn như `sample_limit`, `label_limit`, `label_name_length_limit`, `label_value_length_limit`, `body_size_limit` hoặc giới hạn liên quan target tùy phiên bản. Những giới hạn này bảo vệ hệ thống trước exporter trả dữ liệu quá lớn, nhãn bất thường hoặc cardinality tăng đột biến.

Ví dụ:

```yaml
scrape_configs:
  - job_name: checkout-api
    sample_limit: 10000
    static_configs:
      - targets: ['checkout-1:8080']
```

`sample_limit` giới hạn số mẫu **sau metric relabeling** của một lần scrape. Nếu một lần scrape vượt giới hạn, Prometheus có thể coi lần đó là thất bại. Trong môi trường thực tế cần kiểm tra phiên bản và thông báo lỗi để biết chính xác giới hạn nào bị vi phạm.

Mẫu cũng có thể bị từ chối khi có nhãn hoặc tên metric không hợp lệ theo định dạng, hay khi timestamp không phù hợp với quy tắc ingest của TSDB. Một response HTTP `200` không bảo đảm mọi mẫu đều được chấp nhận và lưu; quá trình tiếp nhận còn nhiều kiểm tra sau HTTP.

## 8. Bước 5 — Append vào TSDB: từ mẫu đến dữ liệu truy vấn được

Khi một mẫu đủ điều kiện ingest, Prometheus chuyển nó vào **TSDB cục bộ**. Đối với kiểu metric float thông thường, có thể hình dung bản ghi cần lưu gồm:

```text
series = {__name__="http_requests_total",job="checkout-api",instance="checkout-1:8080",method="GET",route="/orders",code="200"}
sample = (timestamp_milliseconds, 4821)
```

Tên metric và tập nhãn định danh series; timestamp và giá trị tạo thành điểm dữ liệu trên series đó. TSDB ánh xạ series sang định danh nội bộ, lập chỉ mục nhãn để phục vụ truy vấn và lưu dữ liệu dạng chunk hiệu quả. Với native histogram, mẫu có cấu trúc histogram thay vì chỉ một giá trị float; Prometheus xử lý theo kiểu dữ liệu tương ứng.

### 8.1. Head, WAL và block

Để hiểu luồng ghi mà không gắn chặt vào một phiên bản triển khai, hãy nhớ ba thành phần:

1. **Head block:** vùng dữ liệu đang được tiếp nhận, gồm mẫu gần đây và cấu trúc chỉ mục in-memory/được hỗ trợ bằng các cơ chế lưu trên đĩa tùy thời điểm vận hành.
2. **Write-ahead log (WAL):** nhật ký giúp phục hồi các thay đổi gần đây sau sự cố hoặc restart, trước khi dữ liệu trở thành những block lưu trữ lâu dài. WAL không có nghĩa mọi cấu hình đều bảo đảm zero data loss khi toàn bộ đĩa bị hỏng; mức bền vững còn tùy hệ thống lưu trữ.
3. **TSDB block và compaction:** Prometheus định kỳ tạo block từ dữ liệu head, nén/gộp các block và xóa dữ liệu cũ theo retention cấu hình. Compaction **không phải một thao tác cần hoàn tất cho từng HTTP request scrape**.

```mermaid
flowchart LR
    S[Mẫu hợp lệ sau parse và lọc] --> A[TSDB append]
    A --> H[Head: dữ liệu gần đây]
    A --> W[WAL: hỗ trợ phục hồi]
    H -.->|định kỳ| B[TSDB blocks trên đĩa]
    B -.-> C[Compaction / retention]
    H --> Q[PromQL]
    B --> Q
    W -.->|đọc để chuyển tiếp| R[Remote write queue]
    R --> X[Hệ thống lưu trữ từ xa]
```

Các thành phần truy vấn thường có thể đọc dữ liệu từ head và block, vì vậy mẫu mới được ingest có thể truy vấn mà không phải đợi compaction. **Remote write** là luồng chuyển tiếp không đồng bộ khi được cấu hình; thành công của lần scrape không đồng nghĩa dữ liệu đã được hệ thống từ xa nhận và xác nhận.

### 8.2. Sau khi ghi mẫu, điều gì xảy ra?

- **PromQL:** biểu thức như `rate(http_requests_total[5m])` dùng nhiều điểm dữ liệu để tính tốc độ counter, tự xử lý các counter reset được quan sát.
- **Recording rules:** tạo series mới từ kết quả biểu thức được đánh giá theo lịch rules; đây là dữ liệu phát sinh *sau* giai đoạn scrape.
- **Alerting rules:** đánh giá điều kiện từ dữ liệu gần đây, có thể gửi trạng thái alert tới Alertmanager.
- **Grafana:** truy vấn Prometheus để vẽ dashboard; Grafana không trực tiếp điều khiển lịch scrape của target thông qua một panel bình thường.

Các bước này **không nằm trong đường xử lý HTTP của một lần scrape duy nhất**. Chúng đọc và khai thác dữ liệu mà nhiều lần scrape đã cung cấp.

## 9. Thành công, thất bại và dữ liệu stale

Prometheus tự tạo các metric trạng thái scrape để quan sát chính quá trình thu thập. Những series này thường có nhãn của target như `job` và `instance`.

| Metric | Diễn giải | Cách dùng |
| --- | --- | --- |
| `up` | `1` nếu lần scrape gần nhất thành công, `0` nếu thất bại | Xác định target đang được thu thập thành công hay không |
| `scrape_duration_seconds` | Thời lượng lần scrape | So sánh với timeout và quan sát exporter chậm |
| `scrape_samples_scraped` | Số mẫu scraper đọc được từ target | Kiểm tra độ lớn phản hồi metric |
| `scrape_samples_post_metric_relabeling` | Số mẫu còn lại sau khi áp dụng metric relabeling | Đánh giá mức độ lọc trước ingest |
| `scrape_series_added` | Số series mới scraper ghi nhận trong một scrape | Theo dõi khả năng tăng nhanh series/cardinality, tùy phiên bản |

### 9.1. Tại sao `up=0` dù tự `curl` thấy HTTP 200?

Một số nguyên nhân có thể xảy ra:

- Người vận hành `curl` một địa chỉ khác với địa chỉ sau relabeling của Prometheus; có thể khác DNS, host, path hoặc môi trường mạng.
- Exporter đôi lúc phản hồi chậm vượt `scrape_timeout`, còn lần `curl` thủ công không đặt timeout như Prometheus.
- Cấu hình xác thực, TLS hoặc proxy của scraper khác với lệnh kiểm tra thủ công.
- Endpoint trả HTTP 200 nhưng `Content-Type`, body hoặc mẫu không hợp lệ; hoặc response vi phạm một giới hạn scrape.
- Scrape xảy ra vào thời điểm exporter bị gián đoạn, trong khi `curl` được chạy khi exporter đã phục hồi.

Điều tra cần đối chiếu thông tin target, thời gian scrape và thông báo lỗi trong giao diện **Status → Targets**, chứ không suy ra nguyên nhân chỉ từ `up`.

### 9.2. `up=0` khác với không có series `up`

Khi target vẫn nằm trong danh sách scrape nhưng lần thu thập thất bại, Prometheus thường lưu `up{...}=0`. Khi target bị loại khỏi discovery hoặc bởi target relabeling, nó có thể **không còn xuất hiện dưới nhãn tương ứng** trong truy vấn `up` hiện tại.

Đối với các series metric trước đó từ exporter, Prometheus sử dụng cơ chế **staleness marker** để biểu thị chuỗi không còn dữ liệu mới sau một scrape thất bại hoặc khi target biến mất (đôi khi việc ghi marker khi mất target có độ trễ). Khi đó truy vấn instant thông thường không coi giá trị cũ là giá trị mới nhất đang có. Nếu marker không được ghi do sự cố hoặc restart, cơ chế *lookback delta* của truy vấn cũng giới hạn khoảng thời gian mà mẫu cũ còn được xem là hiện hành (thường mặc định khoảng 5 phút). Điều này **không xóa ngay các mẫu cũ khỏi TSDB**; dữ liệu lịch sử vẫn được lưu đến lúc hết retention.

Vì vậy có ba câu hỏi khác nhau:

| Câu hỏi | Kiểm tra |
| --- | --- |
| Target còn được đăng ký để scrape? | Danh sách Targets / service discovery |
| Lần scrape gần nhất có thành công? | `up` và thông tin lỗi scrape |
| Series có mẫu mới, và mẫu cũ còn truy vấn được theo khoảng thời gian? | Truy vấn instant/range và hành vi staleness |

### 9.3. Đừng nhầm sự thất bại của scrape với lỗi của ứng dụng

API trả nhiều lỗi HTTP 500 cho người dùng nhưng `/metrics` vẫn khỏe mạnh thì `up=1`. Ngược lại, API vẫn phục vụ nghiệp vụ nhưng `/metrics` bị timeout thì `up=0`. `up` phản ánh **sức khỏe của quá trình scrape**, không phản ánh toàn bộ trải nghiệm người dùng. Để biết lỗi nghiệp vụ, cần instrument counter như `http_requests_total{code="500"}` và truy vấn tỷ lệ lỗi.

## 10. Thực hành theo dõi trọn vòng scrape

Giả sử bạn có một ứng dụng đang cung cấp `/metrics` tại `http://localhost:8080/metrics` và một Prometheus chạy trên máy. Các lệnh bên dưới là ví dụ; tùy hạ tầng mà cần thay địa chỉ hoặc đường dẫn.

### Bước 1 — Kiểm tra endpoint trực tiếp

```bash
curl -i http://localhost:8080/metrics
```

Quan sát HTTP status, `Content-Type`, vài dòng `# HELP`, `# TYPE` và mẫu metric. Đừng chỉ nhìn status; hãy bảo đảm nội dung có định dạng exposition hợp lệ. Endpoint thường có nhiều metric, vì vậy khi kiểm tra trong môi trường thực tế chỉ cần xem phần liên quan.

### Bước 2 — Cấu hình một job nhỏ

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s

scrape_configs:
  - job_name: demo-app
    static_configs:
      - targets: ['localhost:8080']
        labels:
          environment: lab
```

Nếu Prometheus chạy **trong container**, `localhost:8080` trong container là địa chỉ của **chính container**, không nhất thiết là host chạy exporter. Hãy dùng hostname/địa chỉ có thể truy cập từ tiến trình Prometheus, ví dụ tên service trong cùng Docker network.

Trước khi áp dụng, kiểm tra cấu hình:

```bash
promtool check config prometheus.yml
```

Reload theo cơ chế triển khai (SIGHUP, hệ thống quản lý tiến trình hoặc endpoint `/-/reload` khi đã bật `--web.enable-lifecycle`). Kiểm tra **Status → Configuration** để chắc chắn Prometheus dùng phiên bản cấu hình mong đợi và **Status → Targets** để xem URL, trạng thái scrape, thời lượng và lỗi gần nhất.

### Bước 3 — Truy vấn từ Prometheus

```promql
up{job="demo-app"}
```

Kỳ vọng `1` nếu target scrape thành công. Các biểu thức tiếp theo giúp nhìn số mẫu và thời gian:

```promql
scrape_duration_seconds{job="demo-app"}
```

```promql
scrape_samples_scraped{job="demo-app"}
```

```promql
scrape_samples_post_metric_relabeling{job="demo-app"}
```

Nếu exporter có `http_requests_total`:

```promql
sum by (code) (rate(http_requests_total{job="demo-app"}[5m]))
```

Biểu thức cuối tính tốc độ tăng counter theo nhãn `code` trong cửa sổ 5 phút. Nếu exporter dùng nhãn khác hoặc chưa có mẫu, cần điều chỉnh truy vấn; không phải mọi `/metrics` đều có metric này.

### Bước 4 — Tạo một lỗi có kiểm soát

Trong môi trường thực hành, có thể tạm thời dừng exporter hoặc chuyển job sang một port không mở. Sau một vài kỳ scrape:

- Xem **Status → Targets** để quan sát lỗi kết nối hoặc timeout.
- `up{job="demo-app"}` thường chuyển sang `0` khi target vẫn được đăng ký nhưng scrape thất bại.
- Các metric do exporter phát có thể không còn hiển thị trong instant query vì staleness, nhưng vẫn có thể xem lịch sử trong range query.
- Khôi phục exporter, xác nhận `up=1` và chuỗi mẫu tiếp tục được thu thập.

Không thực hiện thao tác dừng exporter thật của môi trường production để mô phỏng lỗi. Dùng instance thử nghiệm để tránh tác động đến hệ thống đang phục vụ người dùng.

## 11. Hiệu năng: vì sao cùng một bước scrape có thể trở thành điểm nghẽn?

### 11.1. Tần suất scrape ảnh hưởng số mẫu ghi

Ước lượng đơn giản, nếu có `N` target, mỗi target có khoảng `S` mẫu hợp lệ sau lọc và chu kỳ scrape là `T` giây:

```text
samples_per_second ≈ N × S / T
```

Ví dụ có 80 target, mỗi target ghi trung bình 2.500 mẫu trong một lần scrape:

- Scrape `30s`: khoảng `80 × 2500 / 30 ≈ 6.667` mẫu/giây.
- Scrape `10s`: khoảng `80 × 2500 / 10 = 20.000` mẫu/giây.

Giảm interval xuống một phần ba có thể làm tốc độ ghi mẫu tăng gấp ba, nếu lượng mẫu và số target giữ nguyên. Công thức không bao gồm chi phí scrape HTTP, parse, index, WAL, histogram/native histogram, exemplar hoặc remote write, nhưng hữu ích để thấy quy mô tác động.

### 11.2. Cardinality và nhãn động

Một metric `http_requests_total` có các nhãn `route`, `method`, `code`, `instance`. Nếu có 30 tuyến, 4 phương thức, 6 mã trạng thái và 80 instance, số tổ hợp lý thuyết có thể đạt `30 × 4 × 6 × 80 = 57.600` series cho **một họ metric**, nếu các tổ hợp đó thực sự phát sinh. Histogram còn tăng số series vì nhiều bucket.

Không đặt `request_id`, `trace_id`, user ID hoặc URL thực có ID riêng (`/orders/12345`) làm nhãn metric thông thường. Nên dùng mẫu tuyến như `/orders/{id}`. Dữ liệu theo từng request thuộc log/trace; metric dành cho tổng hợp định lượng. `metric_relabel_configs` có thể giảm lượng lưu trữ, nhưng giải pháp bền vững thường bắt đầu từ thiết kế instrumentation và nhãn ở exporter.

### 11.3. Vì sao interval rất ngắn chưa chắc tốt?

- Exporter có thể tốn CPU/IO để tạo metric, đặc biệt khi mỗi lần scrape phải truy vấn database hoặc hệ thống bên ngoài.
- Tăng số request, mẫu, WAL write, kích thước TSDB và lưu lượng remote write.
- Nếu timeout sát interval, mỗi scrape chậm có thể khiến hệ thống thu thập kém ổn định.
- Dữ liệu có độ phân giải cao hơn vẫn không tự biến metric thành log hay trace theo từng request.

Lựa chọn interval cần gắn với yêu cầu SLO, thời gian phát hiện sự cố và giới hạn tài nguyên. Với counter, dùng cửa sổ `rate()` có đủ mẫu; một quy tắc kinh nghiệm thường dùng là cửa sổ dài ít nhất khoảng bốn lần interval, sau đó tinh chỉnh theo độ biến động của chỉ số.

## 12. Bảng tra cứu sự cố theo từng giai đoạn

| Giai đoạn | Dấu hiệu | Nơi kiểm tra | Hướng xử lý |
| --- | --- | --- | --- |
| Discovery / target relabel | Không thấy target trong danh sách | Service discovery, Targets, `relabel_configs` | Kiểm tra nhãn, quy tắc `keep/drop`, địa chỉ sinh ra |
| Lập lịch và cấu hình | Nhịp scrape khác kỳ vọng | `global`, `scrape_configs`, cấu hình đã reload | Kiểm tra override theo job, interval và timeout có hiệu lực |
| HTTP | `up=0`, lỗi connect/TLS/401/404/timeout | Trang Targets và log Prometheus | Kiểm tra DNS, network, auth, path, scheme và thời gian phản hồi |
| Exposition / parse | HTTP 200 nhưng scrape lỗi | Body `/metrics`, Content-Type, thông báo lỗi | Sửa định dạng, duplicate/invalid labels, metadata hoặc mẫu không hợp lệ |
| Metric relabeling | `up=1`, metric mong đợi biến mất | `metric_relabel_configs`, số mẫu trước/sau lọc | Sửa quy tắc lọc hoặc đổi nhãn, kiểm tra metric gốc |
| Giới hạn / ingest | Dữ liệu không đầy đủ hoặc scrape fail khi số series tăng | `sample_limit`, giới hạn nhãn, lỗi TSDB | Giảm cardinality, tối ưu exporter, xử lý mẫu bất thường |
| TSDB / tài nguyên | WAL/đĩa tăng, query chậm | Metric nội bộ Prometheus, head series, tài nguyên host | Điều chỉnh retention, nhãn, nhịp scrape, dung lượng đĩa |
| Remote write | Local query có dữ liệu nhưng hệ thống xa thiếu | Metric queue/remote write, kết nối và log | Kiểm tra retry, queue, endpoint và cấu hình remote write |

Sơ đồ quyết định nhanh:

```mermaid
flowchart TD
    A[Không thấy metric mong đợi] --> B{Target có trong danh sách Targets?}
    B -->|Không| C[Kiểm tra discovery và target relabeling]
    B -->|Có| D{up bằng 1?}
    D -->|Không| E[Kiểm tra HTTP, timeout, parse, giới hạn]
    D -->|Có| F{Metric có trên endpoint /metrics?}
    F -->|Không| G[Kiểm tra instrumentation / exporter]
    F -->|Có| H[Kiểm tra metric relabeling, nhãn, timestamp và ingest]
```

## 13. Bài tập vận dụng

### Tình huống

Một Prometheus có cấu hình sau:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s

scrape_configs:
  - job_name: payments
    scrape_interval: 15s
    scrape_timeout: 6s
    static_configs:
      - targets: ['payments:8080']
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
```

Exporter `/metrics` trả HTTP 200, gồm 1.000 mẫu; 200 mẫu có tên `debug_*`. Sau đó bạn quan sát `up{job="payments"}=1`, `scrape_samples_scraped{job="payments"}` xấp xỉ 1.000 và `scrape_samples_post_metric_relabeling{job="payments"}` xấp xỉ 800 (giả sử không có mẫu phát sinh/loại khác ảnh hưởng số liệu).

Hãy trả lời:

1. Target sẽ được scrape theo interval nào? Timeout có hiệu lực là bao nhiêu?
2. Vì sao `up=1` nhưng không truy vấn được `debug_*` từ TSDB?
3. HTTP response có thực sự nhỏ đi nhờ `metric_relabel_configs` không?
4. Nếu target biến mất khỏi service discovery, việc không còn thấy `up` có tương đương `up=0` không?
5. Nếu Grafana thấy dữ liệu ở Prometheus cục bộ nhưng hệ thống remote storage không thấy, bước nào cần kiểm tra?

### Gợi ý đáp án

1. Job `payments` **ghi đè** mặc định: interval `15s`, timeout `6s`.
2. `metric_relabel_configs` loại các metric `debug_*` **sau khi parse, trước ingest**. Scrape vẫn thành công và các metric trạng thái scraper như `up` vẫn được tạo.
3. **Không.** Exporter vẫn tạo và trả 1.000 mẫu; chỉ khoảng 800 mẫu được giữ để ghi vào TSDB cục bộ theo giả định.
4. **Không.** Target bị loại khỏi discovery có thể không còn series `up` hiện tại. `up=0` thường biểu thị target vẫn có trong danh sách nhưng lần scrape thất bại.
5. Kiểm tra **remote write queue, endpoint, cấu hình `write_relabel_configs`, retry và kết nối**. Truy vấn cục bộ có dữ liệu chỉ cho thấy ingest nội bộ đã hoạt động.

## 14. Ghi nhớ

Một scrape bắt đầu **trước HTTP** bằng việc chọn target và lập lịch, tiếp tục qua HTTP, parse exposition, kết hợp nhãn, metric relabeling, kiểm tra mẫu và kết thúc ở đường ingest TSDB. `up` phản ánh trạng thái scrape; metric nghiệp vụ phản ánh trạng thái ứng dụng; hai điều này không đồng nhất. Mẫu mới có thể truy vấn từ dữ liệu head mà không phải đợi compaction, và remote write là đường chuyển tiếp độc lập. Nắm rõ từng giai đoạn giúp định vị lỗi chính xác và thiết kế các nhãn, chu kỳ scrape, recording/alerting rules cùng dashboard Grafana có độ tin cậy cao.

### Tài liệu tham khảo chính thức

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, target/metric relabeling, interval, timeout và giới hạn.
- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/): các định dạng công bố metric trên endpoint.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, WAL, block, retention và remote write.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range query, timestamp và lookback.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): kiểm tra cấu hình trước khi nạp.
