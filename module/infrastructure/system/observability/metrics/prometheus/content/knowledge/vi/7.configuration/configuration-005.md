# Khai báo scrape_configs, rule_files và đích Alertmanager

## Mục tiêu bài học

Prometheus vận hành theo một chuỗi công việc: **tìm target → scrape metrics → lưu TSDB → đánh giá PromQL và rules → gửi alert sang Alertmanager → định tuyến thông báo**. Ba khối cấu hình trong `prometheus.yml` giữ vai trò quan trọng nhất để nối các bước đó:

- `scrape_configs` định nghĩa Prometheus lấy metrics **từ đâu, khi nào và với những nhãn nào**.
- `rule_files` khai báo những file chứa **recording rules** và **alerting rules** mà Prometheus phải nạp và đánh giá.
- `alerting.alertmanagers` chỉ ra những **đích Alertmanager** để Prometheus gửi các alert đã được đánh giá.

Bài học thuộc chương **Cấu hình** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`, tập trung vào cách kết nối mô hình thu thập metrics dạng chuỗi thời gian với PromQL, rule evaluation và hệ thống cảnh báo. Sau bài, bạn có thể:

1. Viết một `prometheus.yml` hợp lệ với self-scrape, một job ứng dụng và Alertmanager.
2. Phân biệt target discovery, target relabeling và metric relabeling.
3. Tạo recording rule, alerting rule, hiểu `for`, khoảng đánh giá và vòng đời pending/firing.
4. Cấu hình Prometheus gửi alert đến đúng Alertmanager và phân biệt cấu hình **gửi** với cấu hình **route/receiver** của Alertmanager.
5. Kiểm tra cấu hình bằng `promtool`, kiểm thử luồng alert và xử lý các lỗi thường gặp.
6. Áp dụng một số nguyên tắc giới hạn cardinality, bảo mật kết nối và triển khai thay đổi an toàn.

## 1. Tổng thể cấu hình Prometheus

Prometheus dùng file YAML được chỉ định qua `--config.file`. Một cấu hình tối thiểu thường tổ chức theo cấu trúc sau:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]
~~~

| Khối | Chức năng | Kết quả vận hành |
|---|---|---|
| `global` | Thiết lập mặc định: thời gian scrape, thời gian đánh giá rules và một số thông số dùng chung | Định nhịp thu thập, đánh giá |
| `scrape_configs` | Mỗi phần tử định nghĩa một **scrape job**: target, discovery, endpoint, nhãn, relabeling, bảo mật | Prometheus tạo các target và thu thập sample |
| `rule_files` | Một hoặc nhiều đường dẫn/glob đến file rule | Prometheus nạp các rule group vào engine |
| `alerting.alertmanagers` | Địa chỉ, giao thức và discovery của các Alertmanager đích | Alert đang firing được gửi đến Alertmanager |

Không có yêu cầu đặt ba khối theo đúng thứ tự này trong YAML, nhưng giữ một cấu trúc nhất quán giúp review dễ hơn. `rule_files` là **danh sách đường dẫn/glob**, không chứa trực tiếp toàn bộ các rule. `alerting.alertmanagers` là **đích gửi alert**, không phải nơi khai báo người nhận email/Slack.

### 1.1. Luồng hoạt động

~~~mermaid
flowchart LR
    SD["Discovery / static_configs"] --> RL["Target relabeling"]
    RL --> SC["Scrape /metrics"]
    SC --> MR["Metric relabeling"]
    MR --> DB["TSDB: samples + labels"]
    DB --> RE["Rule evaluator (PromQL)"]
    RF["rule_files"] --> RE
    RE --> RR["Recording rule: new metrics"]
    RR --> DB
    RE --> AF["Alerting rule: pending / firing"]
    AF --> AL["Alert relabeling + external labels"]
    AL --> AM["Alertmanager API v2"]
    AM --> RT["Grouping / routing / silences / inhibition"]
    RT --> RC["Receivers"]
~~~

**Phân biệt trách nhiệm:** Prometheus quyết định điều kiện nào cần cảnh báo; Alertmanager nhận alert, nhóm, khử trùng lặp, tạm im lặng hoặc ngăn cảnh báo theo luật và gửi qua receiver đã cấu hình.

## 2. Cấu hình một scrape job với scrape_configs

Mỗi job cần một tên duy nhất trong danh sách `scrape_configs`. Một job thường mô tả **loại công việc hoặc nhóm target** như `prometheus`, `node`, `payment-api`.

### 2.1. Các trường thường dùng

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `job_name` | Tên job, thường trở thành nhãn `job` trên series | `payment-api` |
| `scrape_interval` | Chu kỳ scrape riêng cho job, ghi đè mặc định global | `15s` |
| `scrape_timeout` | Giới hạn thời gian một lần scrape; không được lớn hơn scrape interval | `10s` |
| `metrics_path` | Đường dẫn endpoint metrics | `/metrics` |
| `scheme` | Giao thức HTTP/HTTPS | `https` |
| `static_configs` | Danh sách target cố định và nhãn tĩnh | `targets: ["api:8080"]` |
| `file_sd_configs`, `kubernetes_sd_configs`, ... | Khám phá target thay đổi động | Dùng khi hạ tầng thay đổi |
| `relabel_configs` | Xử lý nhãn **target**, lọc/chuyển địa chỉ trước scrape | `keep`, `drop`, `replace` |
| `metric_relabel_configs` | Xử lý **sample** ngay trước khi ingest vào TSDB | Bỏ metric quá tốn kém |
| `basic_auth`, `authorization`, `tls_config` | Cấu hình bảo mật khi kết nối endpoint metrics | Credential file, CA, chứng chỉ |

Ví dụ một job ứng dụng cố định:

~~~yaml
scrape_configs:
  - job_name: payment-api
    scrape_interval: 15s
    scrape_timeout: 10s
    metrics_path: /metrics
    scheme: http
    static_configs:
      - targets:
          - payment-api-a:8080
          - payment-api-b:8080
        labels:
          environment: staging
          service: payment-api
~~~

Prometheus định kỳ truy vấn các endpoint:

~~~text
http://payment-api-a:8080/metrics
http://payment-api-b:8080/metrics
~~~

Lưu ý: `payment-api-a` và `payment-api-b` là **tên DNS minh họa**; chỉ hoạt động nếu mạng của Prometheus phân giải và truy cập được. Với Docker, `localhost` bên trong container Prometheus chỉ chính container đó. Với Kubernetes, nên dùng tên service hoặc service discovery theo topology và yêu cầu của cụm.

### 2.2. Job, instance và nhãn target

Khi scrape, Prometheus thường gắn:

- `job`: từ `job_name`.
- `instance`: mặc định là giá trị địa chỉ target cuối cùng (`__address__`) nếu chưa có nhãn `instance` được định nghĩa.
- Nhãn riêng như `service`, `environment`: do cấu hình, discovery hoặc ứng dụng xuất.

Một series có thể là:

~~~text
http_requests_total{
  job="payment-api",
  instance="payment-api-a:8080",
  environment="staging",
  service="payment-api",
  method="POST",
  code="200"
}
~~~

Nhãn `job` và `instance` có thể tham gia PromQL như `sum by (job)` hoặc `sum by (service)`. Chúng cũng rất quan trọng trong cảnh báo: một lỗi riêng target nên giữ `instance`, trong khi cảnh báo lỗi toàn service nên được aggregate có chủ đích.

Tránh các nhãn có cardinality cao như ID request, transaction, user, full URL động hoặc thông báo lỗi chứa dữ liệu thay đổi. Các nhãn ấy tạo số series khổng lồ và làm tăng chi phí TSDB, PromQL và remote write.

### 2.3. Target relabeling và metric relabeling khác nhau

**Target relabeling** xảy ra sau discovery, **trước scrape**. Nó thường chọn target, biến đổi địa chỉ và gắn nhãn ổn định. Các nhãn nội bộ bắt đầu bằng `__` (ví dụ `__address__`, `__scheme__`, `__metrics_path__` hoặc `__meta_*` từ discovery) được dùng trong quá trình này; các nhãn nội bộ không còn phù hợp được loại bỏ trước khi lưu series.

**Metric relabeling** xảy ra **sau scrape, trước ingestion**. Nó dùng để bỏ hoặc đổi nhãn của sample. Nó không tiết kiệm tải mạng khi endpoint đã được scrape và **không áp dụng cho các series tự sinh như `up`**.

Ví dụ:

~~~yaml
scrape_configs:
  - job_name: payment-api
    static_configs:
      - targets:
          - payment-api-a:8080
          - payment-api-b:8080

    relabel_configs:
      - target_label: service
        replacement: payment-api
        action: replace

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'payment_debug_.*'
        action: drop
~~~

Trong ví dụ, `relabel_configs` thêm nhãn mục tiêu `service`. `metric_relabel_configs` bỏ các metric có tên bắt đầu bằng `payment_debug_` **sau khi chúng đã được nhận qua HTTP**, giúp giảm lượng sample đưa vào TSDB. Đây chỉ là ví dụ nếu metric debug không cần thiết; cần kiểm tra dashboard/rules nào đang sử dụng các metric đó trước khi triển khai.

| Câu hỏi | `relabel_configs` | `metric_relabel_configs` |
|---|---|---|
| Diễn ra lúc nào? | Trước scrape | Sau scrape, trước ingestion |
| Có thể loại toàn bộ target? | Có | Không, chỉ bỏ sample |
| Có giúp giảm request HTTP đến target bị loại? | Có | Không |
| Có dùng metadata từ discovery? | Có, các nhãn `__meta_*` khi có | Thường không còn metadata nội bộ |
| Có tác động tới `up` tự sinh? | Có thể bỏ target trước khi nó được scrape | Không áp dụng cho `up` |

### 2.4. Service discovery cho hạ tầng động

Trong hệ thống nhiều replica, các địa chỉ thay đổi theo lịch deploy. Dùng service discovery giúp giảm cấu hình tĩnh thủ công.

Ví dụ job đọc danh sách target từ file do hệ thống quản lý service discovery cập nhật:

~~~yaml
scrape_configs:
  - job_name: payment-api
    scrape_interval: 15s
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/payment-*.yml
        refresh_interval: 30s
~~~

Một file discovery tương ứng có định dạng:

~~~yaml
- targets:
    - payment-api-a:8080
    - payment-api-b:8080
  labels:
    service: payment-api
    environment: staging
~~~

Đây là **ví dụ định dạng file discovery**, không phải file cần tạo thêm trong bài này. Trong Kubernetes, `kubernetes_sd_configs` cung cấp nhãn metadata của pods/services/endpoints; cần dùng `relabel_configs` để chọn đúng đối tượng và tránh scrape nhầm workload. Các nhãn `__meta_kubernetes_*` khác nhau theo vai trò discovery, nên phải kiểm tra đúng loại đang dùng.

**Kiểm tra discovery:** xem trang `/targets` của Prometheus hoặc dùng:

~~~bash
promtool check service-discovery prometheus.yml payment-api
~~~

Lệnh `promtool check service-discovery` hỗ trợ điều tra mục tiêu được phát hiện và kết quả relabeling, nhưng không thay thế việc xác nhận scrape thực sự thành công trong runtime.

## 3. Khai báo rule_files

Khối `rule_files` là một danh sách đường dẫn hoặc glob đến file YAML chứa các **rule groups**:

~~~yaml
rule_files:
  - /etc/prometheus/rules/*.rules.yml
~~~

Ví dụ cấu trúc triển khai ở máy/container:

~~~text
/etc/prometheus/
├── prometheus.yml
└── rules/
    ├── api.rules.yml
    └── infrastructure.rules.yml
~~~

Đường dẫn tuyệt đối trong ví dụ tránh nhầm về working directory của tiến trình. Nếu dùng Docker hoặc Kubernetes, các file trong `rule_files` phải **thực sự được mount/cấp cho container** ở đúng đường dẫn. Một glob không trùng file mong đợi có thể khiến nhóm rules không được nạp như dự kiến, dù nội dung `prometheus.yml` nhìn có vẻ đúng.

### 3.1. Rule group và khoảng đánh giá

Một file `api.rules.yml` có thể gồm recording rule và alerting rule:

~~~yaml
groups:
  - name: api-availability
    interval: 30s
    rules:
      - record: job:targets_up:sum
        expr: sum by (job) (up)

      - alert: TargetScrapeFailed
        expr: up == 0
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Scrape thất bại: {{ $labels.job }} / {{ $labels.instance }}"
          description: "Prometheus không scrape được target trong ít nhất 2 phút."
~~~

**Các thành phần:**

- `groups`: danh sách nhóm rules; mỗi nhóm có `name`.
- `interval`: chu kỳ đánh giá nhóm; ghi đè `global.evaluation_interval` nếu được khai báo.
- `record`: tên series mới được tính từ PromQL và ghi lại vào TSDB; thường dùng cho truy vấn hay lặp lại hoặc tổng hợp nặng.
- `alert`: tên cảnh báo; biểu thức PromQL xác định các phần tử đang vi phạm.
- `for`: điều kiện phải còn đúng trong khoảng thời gian này trước khi alert chuyển thành firing.
- `labels`: metadata giúp định tuyến, ví dụ `severity` và `team`; nên có tập giá trị ổn định.
- `annotations`: nội dung diễn giải, có thể dùng template `{{ $labels.job }}`, `{{ $labels.instance }}` và `{{ $value }}`.

**Lưu ý:** `TargetScrapeFailed` chỉ phát hiện target đã được biết đến nhưng scrape trả `up == 0`. Nếu một target biến mất hoàn toàn khỏi discovery, nó có thể không còn series `up` để rule này phát hiện. Dùng cơ chế kiểm tra mục tiêu kỳ vọng hoặc truy vấn `absent()` thích hợp. Nếu chính Prometheus dừng hoàn toàn, Prometheus không thể tự đánh giá alert; cần một hệ thống giám sát ngoài, ví dụ probe/HA.

### 3.2. Recording rules và alerting rules phục vụ mục đích khác nhau

| Loại rule | Sinh ra thứ gì? | Khi nào dùng? |
|---|---|---|
| Recording rule | Series mới, ví dụ `job:targets_up:sum` | Tính toán dùng lặp nhiều lần; giảm truy vấn Grafana tốn kém |
| Alerting rule | Alert instance pending/firing | Phát hiện điều kiện bất thường cần theo dõi hoặc thông báo |

Ví dụ thêm recording rule cho lưu lượng request của một dịch vụ có metric `http_requests_total`:

~~~yaml
groups:
  - name: api-traffic
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))

      - alert: APIErrorRatioHigh
        expr: |
          (
            sum by (job) (
              increase(http_requests_total{code=~"5.."}[10m])
            )
            /
            clamp_min(
              sum by (job) (increase(http_requests_total[10m])),
              1
            )
          ) > 0.05
          and on (job)
          (
            sum by (job) (increase(http_requests_total[10m])) > 100
          )
        for: 5m
        labels:
          severity: warning
          team: api
        annotations:
          summary: "HTTP 5xx chiếm hơn 5% số request của {{ $labels.job }}"
~~~

Rule này giả định instrumentation dùng nhãn `code` cho HTTP status. Nếu thực tế dùng `status` hoặc `status_code`, phải chỉnh selector theo metric contract. Tử số/mẫu số đếm request trong 10 phút và có điều kiện >100 request để hạn chế cảnh báo nhiễu ở lưu lượng thấp. `clamp_min` ở đây tránh mẫu số 0, nhưng điều kiện số request vẫn là phần cần thiết để chỉ diễn giải một tỷ lệ có đủ số quan sát.

Một lỗi phổ biến là dùng `sum(rate(...))` rồi kỳ vọng tự xử lý mọi restart của từng instance: nên chạy `rate()` hoặc `increase()` **trên từng series trước khi tổng hợp**, bởi các counter có thể reset độc lập.

### 3.3. Alert pending, firing và resolved

Với `for: 2m`:

1. Rule được đánh giá và trả về một phần tử vector → alert của bộ nhãn đó chuyển sang **pending**.
2. Điều kiện còn đúng đủ 2 phút → alert chuyển sang **firing**.
3. Prometheus gửi trạng thái alert sang Alertmanager theo cơ chế truyền alert của hệ thống.
4. Điều kiện không còn đúng → alert được giải quyết, trừ khi dùng `keep_firing_for` để giữ trạng thái firing thêm một khoảng thời gian.

Không nên hiểu `for: 2m` là Prometheus chờ đúng 2 phút rồi mới đánh giá. Rule vẫn được đánh giá theo `evaluation_interval` hoặc `groups[].interval`.

Trong Prometheus có thể xem tab **Alerts**, truy vấn:

~~~promql
ALERTS{alertname="TargetScrapeFailed",alertstate="pending"}
~~~

~~~promql
ALERTS{alertname="TargetScrapeFailed",alertstate="firing"}
~~~

Đây là những series tự sinh biểu diễn alert đang hoạt động. Khi điều kiện hết hiệu lực, series liên quan sẽ bị đánh dấu stale.

### 3.4. Vì sao alerting rule chưa đủ để gửi thông báo?

Nếu bạn có `rule_files` đầy đủ nhưng không khai báo Alertmanager, Prometheus vẫn có thể tính và hiển thị alert firing, **nhưng chưa có đích xử lý thông báo**. Ngược lại, khai báo Alertmanager nhưng không có rule hoặc không có alert firing thì không tự tạo thông báo.

Cần cả **rule đánh giá đúng**, **kết nối Prometheus → Alertmanager** và **route/receiver của Alertmanager** nếu muốn hệ thống gửi notification.

## 4. Khai báo đích Alertmanager trong prometheus.yml

Một cấu hình tối thiểu với Alertmanager dùng DNS nội bộ:

~~~yaml
alerting:
  alertmanagers:
    - scheme: http
      api_version: v2
      static_configs:
        - targets:
            - alertmanager:9093
~~~

Đây là cấu hình **trên Prometheus**. `alertmanager:9093` là tên đích của Alertmanager mà tiến trình Prometheus phải truy cập được. Alertmanager lắng nghe cổng **9093** theo mặc định trong các ví dụ phổ biến; cần điều chỉnh theo môi trường thực.

### 4.1. Các trường thường dùng

| Trường | Mục đích |
|---|---|
| `alerting.alertmanagers` | Danh sách nhóm Alertmanager destinations |
| `static_configs[].targets` | Địa chỉ host:port cố định; không thêm `http://` vào target |
| `scheme` | HTTP hoặc HTTPS |
| `api_version` | Phiên bản Alertmanager API; dùng `v2` |
| `path_prefix` | Prefix nếu Alertmanager được reverse proxy dưới một đường dẫn khác |
| `timeout` | Giới hạn thời gian kết nối/gửi mỗi target |
| `relabel_configs` | Lọc/điều chỉnh **Alertmanager target discovery** trước khi gửi |
| `authorization`, `basic_auth`, `tls_config` | Xác thực và mã hóa kết nối tới Alertmanager |

Ví dụ dùng HTTPS với một chứng chỉ CA nội bộ và file token:

~~~yaml
alerting:
  alertmanagers:
    - scheme: https
      api_version: v2
      authorization:
        type: Bearer
        credentials_file: /etc/prometheus/secrets/alertmanager.token
      tls_config:
        ca_file: /etc/prometheus/certs/ca.pem
      static_configs:
        - targets: ["alertmanager.internal.example:9093"]
~~~

Các đường dẫn token/CA là **minh họa**: file phải được mount/cấp quyền đọc cho tiến trình Prometheus. Không đưa token thật trực tiếp vào Git, dashboard, tài liệu hay nhãn metric. Nếu môi trường dùng mTLS, cấu hình thêm chứng chỉ client và private key phù hợp. Không đặt `insecure_skip_verify: true` để giải quyết tạm thời lỗi chứng chỉ trong production.

### 4.2. Phân biệt ba loại relabeling

Dễ nhầm các khóa có tên gần giống:

| Khóa | Áp dụng lên | Thời điểm | Tác dụng |
|---|---|---|---|
| `scrape_configs[].relabel_configs` | Scrape target | Trước scrape | Chọn/đổi target và nhãn |
| `scrape_configs[].metric_relabel_configs` | Metric samples | Sau scrape, trước TSDB | Đổi/bỏ sample khi ingest |
| `alerting.alert_relabel_configs` | Alert labels | Sau external labels, trước gửi Alertmanager | Chuẩn hóa labels gửi sang Alertmanager |
| `alerting.alertmanagers[].relabel_configs` | Target của Alertmanager | Sau discovery Alertmanager | Chọn/đổi đích Alertmanager |

Ví dụ: trong một cặp Prometheus HA có nhãn `replica` khác nhau, bạn có thể bỏ nhãn `replica` **trên alert gửi ra** để hai replica gửi cùng fingerprint alert tới Alertmanager:

~~~yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica

  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]
~~~

Chỉ dùng cách này nếu kiến trúc HA, external labels và yêu cầu dedup thực tế cho phép. `alert_relabel_configs` không xóa nhãn khỏi mọi sample đã lưu trong TSDB. Không xóa các nhãn phân biệt môi trường/cluster quan trọng, vì có thể khiến alert từ hai hệ thống khác nhau bị gộp sai.

### 4.3. Nhiều Alertmanager và discovery

Trong hệ thống HA, Prometheus có thể cấu hình nhiều Alertmanager:

~~~yaml
alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-a:9093
            - alertmanager-b:9093
~~~

Đây là **hai peer Alertmanager được cấu hình như hai target**, không phải một URL load balancer được tự suy ra. Với Alertmanager cluster, cần cấu hình cơ chế peer/cluster riêng trên Alertmanager và kiểm tra dedup, routing, silences và trạng thái cluster. Prometheus có thể phát alert sang các Alertmanager đã được phát hiện; không nên phụ thuộc duy nhất vào một DNS alias hoặc một load balancer nếu điều đó tạo điểm lỗi đơn.

Đối với Kubernetes, có thể dùng `kubernetes_sd_configs` cho Alertmanager discovery và `relabel_configs` để chọn đúng endpoints. Việc chọn kiểu discovery phải dựa trên kiến trúc mạng/cluster hiện có.

## 5. Cấu hình bên trong Alertmanager là một file khác

**Prometheus không định nghĩa receiver email/Slack/Webhook trong `prometheus.yml`.** Alertmanager có file cấu hình riêng, thường là `alertmanager.yml`:

~~~yaml
global:
  resolve_timeout: 5m

route:
  receiver: lab-null
  group_by: ["alertname", "job"]
  group_wait: 5s
  group_interval: 5m
  repeat_interval: 1h

receivers:
  - name: lab-null
~~~

Ví dụ dùng **receiver không cấu hình integration gửi ngoài**, phù hợp để kiểm tra việc Prometheus đã gửi alert đến Alertmanager UI mà không gửi tin nhắn thật. Alert vẫn hiển thị trong Alertmanager, nhưng receiver `lab-null` không gửi email, chat hay webhook.

Trong production, cần thay receiver này bằng integration đã xác thực và kiểm tra (email, webhook, PagerDuty, Slack, v.v.). Không ghi secrets trực tiếp trong file ở repository; ưu tiên secrets manager, file mount có quyền phù hợp hoặc cơ chế quản lý bí mật của nền tảng.

### 5.1. Vai trò các trường route

| Trường | Công dụng |
|---|---|
| `receiver` | Tên đích gửi notification của route |
| `group_by` | Các nhãn dùng để gom alert thành nhóm |
| `group_wait` | Thời gian chờ đầu tiên để gom các alert mới |
| `group_interval` | Khoảng tối thiểu giữa cập nhật notification cho nhóm đã có |
| `repeat_interval` | Chu kỳ nhắc lại khi alert vẫn còn firing |
| `routes` | Các route con lọc theo label như `severity`, `team` |
| `inhibit_rules` | Quy tắc chặn cảnh báo phụ thuộc khi cảnh báo gốc đang xảy ra |
| `mute_time_intervals` / silences | Lựa chọn hạn chế thông báo trong giai đoạn bảo trì |

Khi alert có label `severity="critical"` và `team="platform"`, Alertmanager quyết định route dựa trên các nhãn ấy. Các nhãn ảnh hưởng đến routing nên **ổn định** và không chứa ID giao dịch, email hoặc dữ liệu nhạy cảm.

### 5.2. Ví dụ route theo severity

~~~yaml
route:
  receiver: platform-default
  group_by: ["alertname", "cluster"]
  routes:
    - receiver: platform-critical
      matchers:
        - severity="critical"
      group_wait: 0s
      repeat_interval: 30m

receivers:
  - name: platform-default
  - name: platform-critical
~~~

Đây là ví dụ minh họa routing. Hai receiver trên chưa có integration nên **không phát notification thật**. Trong cấu hình production, khai báo integration cho từng receiver và kiểm tra hành vi notification/resolve.

Phân biệt: **Prometheus quyết định alert nào đang firing; Alertmanager quyết định người/nhóm nào nhận thông báo, thời điểm và cách gom thông báo**.

## 6. Ví dụ lab đầy đủ: Prometheus tự scrape và gửi alert tới Alertmanager

Lab này dùng ba file cấu hình và một file Compose để cho thấy sự liên kết của các khối. Các ví dụ có thể được người học tạo trong thư mục lab riêng; bài học hiện tại **không tạo những file đó trong repository**.

### 6.1. Cấu trúc thư mục của lab

~~~text
prometheus-lab/
├── compose.yaml
├── prometheus.yml
├── alertmanager.yml
└── rules/
    └── base.rules.yml
~~~

### 6.2. prometheus.yml

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: local-lab
    environment: dev

rule_files:
  - /etc/prometheus/rules/*.rules.yml

scrape_configs:
  - job_name: prometheus
    metrics_path: /metrics
    static_configs:
      - targets: ["prometheus:9090"]

alerting:
  alertmanagers:
    - scheme: http
      api_version: v2
      static_configs:
        - targets: ["alertmanager:9093"]
~~~

Hai tên DNS `prometheus` và `alertmanager` là **tên service của Docker Compose**, nhờ đó các container trong cùng default network tìm nhau. `external_labels` được sử dụng khi Prometheus giao tiếp với hệ thống bên ngoài như remote storage hoặc Alertmanager; **không** nên kỳ vọng các nhãn ấy được thêm vào mọi kết quả truy vấn cục bộ tại `/api/v1/query`.

### 6.3. rules/base.rules.yml

~~~yaml
groups:
  - name: lab-rules
    interval: 30s
    rules:
      - record: job:targets_up:sum
        expr: sum by (job) (up)

      - alert: TargetScrapeFailed
        expr: up == 0
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Target {{ $labels.instance }} đang DOWN"

      # Bật trong lab để kiểm chứng đường đi alert;
      # xóa rule này sau khi kiểm tra.
      - alert: LabPipelineSmokeTest
        expr: vector(1)
        for: 1m
        labels:
          severity: info
          team: lab
        annotations:
          summary: "Alert thử nghiệm từ Prometheus"
~~~

`vector(1)` luôn tạo một phần tử có giá trị 1, nên alert thử nghiệm sẽ chuyển từ **pending** sang **firing** khi đủ `for: 1m` và các vòng đánh giá. **Không dùng rule này ở production:** nó luôn firing và sẽ tạo thông báo lặp nếu receiver có integration thật.

### 6.4. alertmanager.yml

~~~yaml
global:
  resolve_timeout: 5m

route:
  receiver: lab-null
  group_by: ["alertname", "job"]
  group_wait: 5s
  group_interval: 5m
  repeat_interval: 1h

receivers:
  - name: lab-null
~~~

### 6.5. compose.yaml

~~~yaml
services:
  prometheus:
    image: prom/prometheus:v3.16.0
    restart: unless-stopped
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=15d
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules:/etc/prometheus/rules:ro
      - prometheus-data:/prometheus
    depends_on:
      - alertmanager

  alertmanager:
    image: prom/alertmanager:v0.35.1
    restart: unless-stopped
    command:
      - --config.file=/etc/alertmanager/alertmanager.yml
      - --storage.path=/alertmanager
    ports:
      - "127.0.0.1:9093:9093"
    volumes:
      - ./alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
      - alertmanager-data:/alertmanager

volumes:
  prometheus-data:
  alertmanager-data:
~~~

Các image tags là **ví dụ gắn phiên bản cụ thể tại thời điểm viết**, không phải chỉ dẫn tự động dùng bản mới nhất cho mọi thời điểm. Khi triển khai thật cần xác nhận release và khóa image digest được chấp nhận theo quy trình nội bộ. Port chỉ bind vào loopback host để tránh mở UI ra mạng ngoài; nếu cần truy cập từ xa phải cấu hình bảo vệ phù hợp.

### 6.6. Chạy lab và xác minh

Tại thư mục chứa các file mẫu:

~~~bash
docker compose config
docker compose up -d

docker compose ps
docker compose logs --tail=50 prometheus
docker compose logs --tail=50 alertmanager
~~~

Kiểm tra bằng đúng `promtool` được đóng gói cùng Prometheus:

~~~bash
docker compose exec prometheus \
  /bin/promtool check config /etc/prometheus/prometheus.yml

docker compose exec prometheus \
  /bin/promtool check rules /etc/prometheus/rules/base.rules.yml
~~~

Kiểm tra cấu hình Alertmanager bằng `amtool` trong image tương ứng:

~~~bash
docker compose exec alertmanager \
  /bin/amtool check-config /etc/alertmanager/alertmanager.yml
~~~

Tiếp theo truy cập:

- Prometheus: `http://127.0.0.1:9090`; xem **Status → Targets** và **Alerts**.
- Alertmanager: `http://127.0.0.1:9093`; xem mục **Alerts**.
- Chạy truy vấn `up{job="prometheus"}` và `job:targets_up:sum`. Sau ít nhất một scrape thành công và một vòng evaluation, giá trị kỳ vọng là **1** cho self-scrape.
- Sau khoảng đánh giá và thời gian `for`, `LabPipelineSmokeTest` trở thành firing trong Prometheus, sau đó xuất hiện trong Alertmanager nếu đường kết nối hoạt động.

Có thể kiểm tra API:

~~~bash
curl -fsS http://127.0.0.1:9090/-/ready

curl -G -fsS \
  --data-urlencode 'query=up{job="prometheus"}' \
  http://127.0.0.1:9090/api/v1/query

curl -fsS http://127.0.0.1:9090/api/v1/rules
curl -fsS http://127.0.0.1:9090/api/v1/alertmanagers
curl -fsS http://127.0.0.1:9090/api/v1/alerts
~~~

**Diễn giải:** `/-/ready` trả thành công chứng minh Prometheus đã sẵn sàng xử lý request; nó **không** xác nhận scrape/rules/Alertmanager đều khỏe. `/api/v1/alertmanagers` giúp xem đích Alertmanager đang active/discovered, `/api/v1/alerts` cho biết trạng thái alert. Cần đối chiếu cả UI hoặc API Alertmanager để xác nhận nó đã **nhận** alert.

Sau khi kiểm thử xong, **xóa rule `LabPipelineSmokeTest`**, kiểm tra lại và nạp cấu hình mới; nếu còn active, rule sẽ tiếp tục tạo alert cố ý.

## 7. Kiểm tra và nạp lại cấu hình khi thay đổi

### 7.1. Các bước an toàn

1. Chỉnh `prometheus.yml` hoặc file trong `rules/`.
2. Kiểm tra YAML và rule syntax bằng `promtool` **cùng phiên bản** với server triển khai.
3. Kiểm tra khác biệt bằng source control; chắc chắn các path, mount, secret và target mới có thực.
4. Nạp lại cấu hình bằng cơ chế reload hoặc khởi động lại có kiểm soát.
5. Xem logs, active configuration, targets, rules và Alertmanager discovery.
6. Kiểm tra metric, alert và dashboard; theo dõi ít nhất một số chu kỳ scrape/evaluation phù hợp.

Lệnh kiểm tra trên máy đã cài binaries:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
promtool check rules /etc/prometheus/rules/base.rules.yml
~~~

Trong Docker Compose lab, hai lệnh tương ứng chạy trong container Prometheus như phần 6.6.

### 7.2. Reload khác restart

Prometheus có thể **reload** configuration và rule files khi nhận tín hiệu **SIGHUP**. Nếu bật tùy chọn `--web.enable-lifecycle`, cũng có thể gửi HTTP POST tới `/-/reload`; endpoint này phải được bảo vệ chặt chẽ vì có thể ảnh hưởng cấu hình đang chạy.

Ví dụ chạy từ môi trường có quyền gửi tín hiệu:

~~~bash
docker compose kill -s SIGHUP prometheus
~~~

Trong lab có thể dùng:

~~~bash
docker compose restart prometheus
~~~

`restart` tạo gián đoạn ngắn hơn hoặc dài hơn tùy môi trường, vì vậy trong production cần đánh giá HA và thời gian downtime. Cấu hình không hợp lệ khi reload sẽ bị từ chối, cấu hình đang chạy trước đó tiếp tục được áp dụng; tuy nhiên **đừng xem điều này là cơ chế rollback đầy đủ**. Vẫn cần chạy `promtool` và kiểm tra kết quả thật.

Alertmanager có **file cấu hình riêng** và có thể reload bằng SIGHUP hoặc POST `/-/reload` theo cấu hình của Alertmanager. Thay `prometheus.yml` không tự động sửa route/receiver trong `alertmanager.yml`.

### 7.3. Cách nhận biết server đã nạp đúng

Kiểm tra:

- Trang **Status → Configuration** của Prometheus.
- Endpoint `/api/v1/status/config` để xem nội dung cấu hình server đang dùng.
- `/api/v1/rules`: nhóm rule nào đang được nạp, tình trạng evaluation.
- `/api/v1/targets`: các target đã được phát hiện và scrape ra sao.
- `/api/v1/alertmanagers`: danh sách Alertmanager active/discovered.
- Logs reload; metrics về config reload/rule evaluation nếu cần.

Một file đã thay đổi trên host **chưa chứng minh** Prometheus đã nạp nếu mount sai, không reload hoặc reload thất bại.

## 8. Chẩn đoán lỗi theo từng mắt xích

| Triệu chứng | Nguyên nhân thường gặp | Hướng điều tra |
|---|---|---|
| Target không xuất hiện trong `/targets` | `static_configs` sai, discovery không trả target, bị `relabel_configs` loại | Xem active config, discovery và labels sau relabel |
| Target có mặt nhưng `up=0` | DNS/network, sai port/path, timeout, TLS/auth hoặc exposition invalid | Xem lỗi scrape trong trang Targets và response HTTP |
| Scrape thành công nhưng thiếu metric | Ứng dụng không xuất, metric đổi tên, `metric_relabel_configs` drop | Kiểm tra `/metrics` và cấu hình metric relabel |
| `rule_files` đã khai báo nhưng không có rules | Sai path/glob, thiếu volume mount, file không parse được hoặc chưa reload | `promtool check config`, logs và `/api/v1/rules` |
| Recording rule không có dữ liệu | PromQL trả vector rỗng, chưa đủ cửa sổ dữ liệu, rule không nạp | Query biểu thức gốc, xem rule evaluation |
| Alert pending mãi hoặc không firing | `for` chưa đủ, expression thay đổi trạng thái/label, evaluation thiếu dữ liệu | Xem Alerts tab và biểu thức PromQL |
| Alert firing nhưng Alertmanager không nhận | Sai DNS `alertmanager:9093`, auth/TLS, protocol hoặc network | Xem `/api/v1/alertmanagers` và logs Prometheus |
| Alertmanager nhận nhưng không gửi thông báo | Route sai matcher, receiver chưa có integration, silence hoặc inhibition | Xem UI Alertmanager, routing tree và receiver config |
| Nhiều cảnh báo giống nhau | Nhãn `replica` khác nhau, HA thiếu dedup hoặc labels không ổn định | Kiểm tra `external_labels`, `alert_relabel_configs` và cluster Alertmanager |
| Báo động khi traffic thấp | Tỷ lệ lỗi có mẫu rất nhỏ, cửa sổ quá ngắn | Thêm điều kiện số quan sát tối thiểu, `for` và SLO thích hợp |
| RAM/TSDB tăng sau thay đổi | Metric labels động, scrape dày, histogram nhiều bucket | Kiểm tra active series, cardinality, scrape volume |
| Thay đổi cấu hình không có tác dụng | Chưa reload, mount sai, file mới không được đọc | So sánh file trên host/container và active config |

### 8.1. Debug theo thứ tự

Khi không thấy alert mong đợi:

1. **Target:** `up` có giá trị 1 không? Nếu không, sửa scrape/discovery trước.
2. **Dữ liệu:** metric đầu vào có series và giá trị đúng không? Có bị bỏ bởi metric relabeling không?
3. **PromQL:** chạy trực tiếp biểu thức trong alert rule; có trả **phần tử vector** hay không?
4. **Rule:** rule đã được nạp chưa, đang pending/firing/healthy hay lỗi evaluation?
5. **Alertmanager:** đích đang active không, Prometheus gửi được không?
6. **Routing:** Alertmanager có nhận alert không, receiver có integration không, có silence/inhibition không?
7. **Thông báo:** hệ thống nhận ngoài như email/webhook có trả lỗi, quota hoặc bị chặn không?

Tách rõ từng bước giúp tránh sửa nhầm receiver trong khi lỗi thật nằm ở scrape hoặc metric.

## 9. Bảo mật và hiệu năng của cấu hình

### 9.1. Bảo mật

- Chỉ scrape endpoint từ mạng/namespace được phép; không để `/metrics` chứa token, email, ID giao dịch hoặc thông tin nhạy cảm không cần thiết.
- Dùng `https`, `authorization`/`basic_auth` và `tls_config` theo yêu cầu của target; lưu secret trong file mount bảo vệ hoặc hệ thống quản lý secrets.
- Xác minh chứng chỉ thực; tránh `insecure_skip_verify` trong production.
- Bảo vệ Prometheus UI/API và endpoint reload; giới hạn truy cập nội bộ hoặc thông qua reverse proxy có xác thực.
- Dùng receiver thử nghiệm khi test; chỉ bật notification thật sau khi route/permissions đã được kiểm chứng.
- Giữ môi trường, nhóm trách nhiệm và cluster trong labels có ý nghĩa; không làm lộ secrets qua annotations hoặc logs.

### 9.2. Hiệu năng và cardinality

- Chọn `scrape_interval` tương ứng SLO và tốc độ biến đổi số liệu; thời gian quá ngắn làm tăng sample/s và storage cost.
- Giữ `scrape_timeout` phù hợp và không lớn hơn interval.
- Đặt rule evaluation interval phù hợp: quá thường xuyên có thể làm tăng CPU/query load, quá thưa có thể làm chậm phát hiện sự cố.
- Dùng recording rules cho truy vấn tốn kém thường lặp lại; chọn aggregation giữ các nhãn có giá trị vận hành.
- Theo dõi series churn khi dùng dynamic discovery; không thêm nhãn thay đổi theo mỗi lần deploy/transaction nếu không cần.
- Có chiến lược retention và TSDB capacity; nếu dùng Grafana/remote write, kiểm tra sự phù hợp của từng backend với số series và sample volume.

## 10. Bài tập vận dụng

**Bài tập A — Không thấy target.** Bạn thêm:

~~~yaml
scrape_configs:
  - job_name: api
    static_configs:
      - targets: ["localhost:8080"]
~~~

Prometheus chạy trong container riêng và API ở container khác. `up{job="api"}` bằng 0. Vì sao?

**Gợi ý:** `localhost` trong container Prometheus không chỉ tới container API. Dùng DNS service của Docker Compose hoặc địa chỉ mạng có thể truy cập từ tiến trình Prometheus; kiểm tra `/targets` và kết nối thực tế.

**Bài tập B — Metric biến mất sau khi thêm metric relabeling.** Prometheus scrape thành công nhưng `http_requests_total` không còn xuất hiện. Trong `metric_relabel_configs` có rule `action: drop` với regex tên metric khớp `http_.*`. Nên kiểm tra gì?

**Gợi ý:** Quy tắc đã loại sample khỏi TSDB; `up` vẫn có thể bằng 1. Cần xác nhận dữ liệu ở endpoint, thay regex và cân nhắc metric contract của rules/dashboard.

**Bài tập C — Alert firing, không thấy email.** `TargetScrapeFailed` đang firing trong Prometheus và xuất hiện trong UI Alertmanager. File Alertmanager dùng receiver `lab-null`.

**Gợi ý:** Đường Prometheus → Alertmanager hoạt động, nhưng receiver hiện không có integration email. Cần cấu hình route/receiver tương ứng trong Alertmanager và kiểm tra an toàn.

**Bài tập D — Nhiều replica HA tạo alert trùng nhau.** Hai Prometheus tạo alert giống nhau nhưng khác label `replica`.

**Gợi ý:** Xem `external_labels`, `alert_relabel_configs` áp dụng trước khi gửi, cấu hình cluster/dedup của Alertmanager. Chỉ bỏ label `replica` khi đây đúng là hai replica của cùng một nguồn cảnh báo.

**Bài tập E — Rule có trong file nhưng không hoạt động.** `promtool check rules` PASS, nhưng API `/api/v1/rules` không có rule.

**Gợi ý:** Kiểm tra `rule_files` có trỏ đúng file tại **đường dẫn trong container** hay không, file đã được mount chưa và server đã reload thành công chưa. Kiểm tra thêm `/api/v1/status/config`.

## 11. Checklist trước khi đưa vào production

- [ ] Có `scrape_configs` cho tất cả job quan trọng; các target discovery thực sự được tìm thấy.
- [ ] `job_name` duy nhất, nhãn `job`/`instance`/`service` rõ nghĩa và cardinality hợp lý.
- [ ] `scrape_interval` và `scrape_timeout` có chủ đích; endpoint scrape có TLS/auth nếu cần.
- [ ] Phân biệt rõ `relabel_configs`, `metric_relabel_configs`, `alert_relabel_configs` và Alertmanager target relabeling.
- [ ] `rule_files` trỏ đúng file/glob, các file tồn tại trong môi trường chạy; `promtool check config` và `promtool check rules` PASS.
- [ ] Alerting rules được kiểm tra với trường hợp traffic thấp, missing data, counter reset và time window thực.
- [ ] `alerting.alertmanagers` dùng đúng DNS/port/scheme/API/auth; Alertmanager active/discovered được xác minh.
- [ ] Alertmanager có route/receiver đúng và đã thử alert an toàn end-to-end.
- [ ] Có kế hoạch HA/giám sát ngoài để phát hiện Prometheus itself down, Alertmanager down hoặc telemetry mất.
- [ ] Cấu hình được version control, secret được bảo vệ, thay đổi được kiểm tra và reload/restart có kiểm soát.
- [ ] Đã xem lại `/targets`, `/rules`, `/alerts` và API tương ứng sau thay đổi.
- [ ] Đã xóa các rule smoke test luôn firing khỏi cấu hình production.

**Điểm cần nhớ:** `scrape_configs` đưa dữ liệu vào Prometheus; `rule_files` biến dữ liệu đó thành metric tổng hợp hoặc điều kiện alert; `alerting.alertmanagers` đưa alert đến hệ thống xử lý thông báo. Ba khối chỉ vận hành đúng khi **target scrape được, rules thực sự được nạp, alert chuyển firing và Alertmanager nhận/route chính xác**.

## Tài liệu tham khảo

1. [Prometheus — Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
2. [Prometheus — Getting started: scrape jobs và recording rules](https://prometheus.io/docs/prometheus/latest/getting_started/)
3. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
4. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
5. [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
6. [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
7. [Prometheus — Alertmanager concepts](https://prometheus.io/docs/alerting/latest/alertmanager/)
8. [Prometheus — Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/)
