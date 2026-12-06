# Cấu hình địa chỉ, scheme, metrics_path và tham số truy vấn

Prometheus thu thập metrics theo cơ chế **pull**: tại mỗi lần scrape, Prometheus chủ động gửi HTTP request đến một endpoint, đọc response, xử lý nhãn và ghi samples vào TSDB. Vì vậy, việc cấu hình **đúng URL cần truy cập** là bước cơ bản trước khi tối ưu service discovery, relabeling, PromQL, recording/alerting rules hoặc dashboard Grafana.

Trong chương **Thu thập** của module `OBSERVABILITY_METRICS_PROMETHEUS`, bài này tập trung vào bốn thành phần tạo URL scrape: **địa chỉ target**, **scheme** (`http` hoặc `https`), **`metrics_path`** và **`params` (query parameters)**. Nội dung cũng giải thích cách sửa chúng qua relabeling, kiểm thử bằng `curl`/`promtool`, và chẩn đoán lỗi khi Prometheus không lấy được metrics.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Phân tích một URL scrape thành `scheme://host:port/path?query` và ánh xạ từng phần vào `scrape_configs`.
2. Tạo cấu hình cho endpoint `/metrics` mặc định, endpoint khác đường dẫn (ví dụ `/actuator/prometheus`) và endpoint dùng HTTPS/TLS.
3. Dùng `params` để gửi query parameters, hiểu cách URL-encode, nhiều giá trị cùng khóa và sự khác biệt giữa query parameter với metric label.
4. Thay đổi địa chỉ, scheme, path và parameter theo từng target bằng các nhãn nội bộ `__address__`, `__scheme__`, `__metrics_path__`, `__param_<name>` trong `relabel_configs`.
5. Giải thích đúng multi-target exporter, đặc biệt mô hình Blackbox Exporter dùng `/probe?module=...&target=...`.
6. Xác minh URL thực tế, trạng thái scrape và phân biệt lỗi đường dẫn, giao thức, chứng chỉ, xác thực, phản hồi metrics không hợp lệ và target đã biến mất.

## 2. Một lần scrape hình thành URL thế nào?

Một URL minh họa:

```text
https://metrics.internal.example:9443/actuator/prometheus?format=prometheus
└─┬─┘ └─────────────┬─────────────┘└───────┬──────────┘ └───────┬───────┘
scheme           host:port               metrics_path          params
```

Trong `prometheus.yml`, cùng ý tưởng được cấu hình thành:

```yaml
scrape_configs:
  - job_name: backend_metrics
    scheme: https
    metrics_path: /actuator/prometheus
    params:
      format: [prometheus]
    static_configs:
      - targets:
          - metrics.internal.example:9443
```

**Giả định quan trọng:** endpoint ví dụ thực sự hỗ trợ query parameter `format=prometheus`. Nếu không hỗ trợ, hãy **bỏ hẳn `params`**; nhiều ứng dụng (bao gồm phần lớn endpoint `/actuator/prometheus`) không cần parameter này. Không thêm query chỉ vì cấu hình cho phép.

```mermaid
flowchart LR
    SD["Targets từ static_configs<br/>hoặc service discovery"] --> RL["Target relabeling"]
    SC["Job: scheme,<br/>metrics_path, params"] --> RL
    RL --> URL["URL scrape cuối cùng"]
    URL -->|"HTTP GET"| EXP["Ứng dụng / exporter"]
    EXP -->|"Exposition metrics"| ING["Parse + metric relabel<br/>ingest vào TSDB"]
    ING --> API["PromQL / Rules / Grafana"]
```

URL scrape điển hình có dạng:

```text
<scheme>://<host>:<port><metrics_path>?<query_parameters>
```

Nếu không khai báo, `scheme` mặc định là `http` và `metrics_path` mặc định là `/metrics`. `params` tùy chọn; khi không có query parameter, URL không cần dấu `?`. **Địa chỉ `host:port` lấy từ target sau target relabeling**, không phải do `job_name` hoặc giá trị nhãn `instance` tự quyết định.

## 3. Cấu hình địa chỉ target

### 3.1. `static_configs.targets` là địa chỉ mà Prometheus truy cập được

Một scrape job đơn giản:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: payments_api
    static_configs:
      - targets:
          - payments-01.internal:8080
          - payments-02.internal:8080
        labels:
          environment: lab
          service: payments
```

Prometheus sẽ cố scrape:

```text
http://payments-01.internal:8080/metrics
http://payments-02.internal:8080/metrics
```

Các giá trị trên chỉ là hostname minh họa. Chúng phải được phân giải DNS và kết nối **từ nơi tiến trình Prometheus đang chạy**; truy cập được từ laptop của người vận hành không đủ để chứng minh Prometheus cũng truy cập được.

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| `job_name` | `payments_api` | Nhóm cấu hình scrape; thông thường trở thành nhãn `job` |
| `targets` | `payments-01.internal:8080` | Hostname/IP và port cho từng endpoint, không chứa đường dẫn `/metrics` |
| `static_configs.labels` | `environment: lab` | Nhãn thêm vào series thu thập từ các target trong nhóm |
| `instance` | `payments-01.internal:8080` | Nhãn định danh target, theo mặc định lấy từ `__address__` sau relabel nếu chưa được đặt |

**Không khai báo full URL trực tiếp trong `targets` của một job scrape HTTP thông thường.** Ví dụ sau sai ngữ nghĩa:

```yaml
# SAI: đây không phải cách khai báo target HTTP thông thường.
static_configs:
  - targets: ["https://payments-01.internal:8443/metrics"]
```

Thay bằng `targets: ["payments-01.internal:8443"]`, `scheme: https` và `metrics_path: /metrics`. Một **ngoại lệ có chủ đích** là multi-target exporter: danh sách ban đầu có thể chứa URL cần probe, nhưng sau đó `relabel_configs` chuyển URL ấy thành query parameter và **ghi đè `__address__` thành địa chỉ exporter** trước khi scrape.

### 3.2. Các lỗi địa chỉ dễ gặp

- **`localhost`/`127.0.0.1`:** chỉ trỏ về **chính host/container/network namespace của Prometheus**. Nếu Prometheus chạy trong container, `127.0.0.1:8080` không tự trỏ về ứng dụng chạy trên host hoặc container khác.
- **Thiếu port:** dùng port mà dịch vụ thực sự lắng nghe; HTTP thường dùng 80 và HTTPS thường dùng 443, nhưng exporter thường dùng các port riêng như `9100`, `9115` hoặc `8080`.
- **Dùng IP pod cố định:** địa chỉ có thể đổi khi Kubernetes reschedule; ở môi trường động, dùng Kubernetes SD/file SD và relabel thay cho danh sách IP quản trị thủ công.
- **Nhầm địa chỉ truy vấn Prometheus với địa chỉ exporter:** Prometheus HTTP API ở cổng 9090 không mặc nhiên thay thế `/metrics` của ứng dụng.
- **Trùng endpoint nhiều lần:** cùng một target bị scrape dưới nhiều job có thể sinh dữ liệu trùng ngữ nghĩa, tăng cardinality hoặc làm truy vấn cộng đôi nếu không lọc nhãn.

Đối với IPv6, URL cần dấu ngoặc vuông bao quanh địa chỉ, ví dụ `[2001:db8::10]:9100`. Việc endpoint thực sự lắng nghe IPv6 và firewall cho phép kết nối là một yêu cầu riêng.

## 4. `scheme`: chọn HTTP hay HTTPS

`scheme` quyết định giao thức của **kết nối Prometheus → target**:

```yaml
scrape_configs:
  - job_name: app_http
    scheme: http
    static_configs:
      - targets: ["app-http:8080"]

  - job_name: app_https
    scheme: https
    static_configs:
      - targets: ["metrics-secure.internal:9443"]
```

`scheme` chỉ nhận `http` hoặc `https`. Đặt `scheme: https` không làm một HTTP endpoint bỗng hỗ trợ TLS; ứng dụng hoặc reverse proxy ở target **phải thực sự phục vụ HTTPS**. Ngược lại, dùng HTTP để scrape một cổng chỉ nhận TLS sẽ gây lỗi giao thức.

### 4.1. HTTPS với CA nội bộ

Đối với HTTPS dùng CA doanh nghiệp, ví dụ:

```yaml
scrape_configs:
  - job_name: app_secure
    scheme: https
    metrics_path: /metrics
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
      server_name: metrics-secure.internal
    static_configs:
      - targets:
          - metrics-secure.internal:9443
```

Tệp CA phải đọc được từ tiến trình Prometheus; hostname/SNI và **SAN trong chứng chỉ** phải phù hợp với host mà client xác minh. `tls_config.server_name` là tùy chọn giúp xác định tên cần xác minh khi có yêu cầu cụ thể; nếu scrape nhiều hostname khác nhau trong một job, không nên đặt một `server_name` cố định mà không kiểm tra mọi target.

Trong production, **không sửa lỗi TLS bằng cách mặc định bật `insecure_skip_verify: true`**. Cần khắc phục chuỗi CA, hostname, ngày hết hạn, cấu hình reverse proxy hoặc chứng chỉ máy chủ.

### 4.2. Endpoint có xác thực

Một ví dụ khi server dùng Basic Auth:

```yaml
scrape_configs:
  - job_name: app_auth
    scheme: https
    static_configs:
      - targets: ["metrics-auth.internal:9443"]
    basic_auth:
      username: metrics-reader
      password_file: /etc/prometheus/secrets/metrics-reader.password
```

Chỉ dùng loại auth mà **endpoint thật sự hỗ trợ**. Prometheus còn có cấu hình `authorization`, OAuth2 và TLS client certificates tùy trường hợp. Giữ secrets trong file có phân quyền phù hợp; không đặt token hoặc mật khẩu trong `params` vì query string có thể xuất hiện trong log, proxy, trace hoặc URL hiển thị.

## 5. `metrics_path`: chọn đúng HTTP resource

Prometheus mặc định gọi `/metrics`, nhưng các framework/exporter có thể dùng một đường dẫn khác:

| Loại endpoint | Đường dẫn thường thấy | Ghi chú |
|---|---|---|
| Ứng dụng đã instrument / exporter thông thường | `/metrics` | Đường dẫn phổ biến, mặc định của Prometheus |
| Ứng dụng Spring Boot với Actuator Prometheus được bật | `/actuator/prometheus` | Chỉ hoạt động khi actuator dependency và endpoint exposure được cấu hình |
| Blackbox Exporter để chạy một phép probe | `/probe` | Cần parameters như `module` và `target` |
| Prometheus federation | `/federate` | Cần một hoặc nhiều `match[]` để chọn series |
| Custom exporter | `/custom/metrics` | Chỉ dùng nếu exporter thực sự phục vụ đường dẫn này |

Ví dụ tách job theo metrics path:

```yaml
scrape_configs:
  - job_name: api_plain
    metrics_path: /metrics
    static_configs:
      - targets: ["api-plain:8080"]

  - job_name: api_spring
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["api-spring:8080"]
```

Khi một ứng dụng nằm sau ingress/reverse proxy có path prefix như `/internal`, cần xác minh **đường dẫn mà Prometheus nhìn thấy** là gì; không suy từ route nội bộ của ứng dụng. Ví dụ proxy chỉ chuyển tiếp `/internal/metrics` thì Prometheus phải cấu hình đúng đường dẫn bên ngoài ấy.

**Phân biệt path và query:** `metrics_path` là phần đường dẫn URL, chẳng hạn `/actuator/prometheus`; query như `?module=http_2xx` thuộc `params`. Không nhúng `?foo=bar` vào `metrics_path` như một cách thay thế khai báo params.

Với HTTP response, status 200 chỉ khẳng định có phản hồi HTTP; nội dung còn phải thuộc định dạng exposition mà Prometheus chấp nhận. Một trang HTML lỗi được proxy trả HTTP 200 vẫn có thể khiến scrape thất bại ở bước parse.

## 6. `params`: tham số truy vấn HTTP

`params` là một map từ **tên parameter** đến **danh sách các giá trị dạng chuỗi**:

```yaml
scrape_configs:
  - job_name: exporter_query
    metrics_path: /custom/metrics
    params:
      scope: ["cluster-a"]
      format: ["prometheus"]
    static_configs:
      - targets: ["query-exporter:8080"]
```

Nếu exporter hỗ trợ hai tham số này, URL scrape có dạng:

```text
http://query-exporter:8080/custom/metrics?scope=cluster-a&format=prometheus
```

**Thứ tự các query parameters không phải điều cần dựa vào**; `format=prometheus&scope=cluster-a` có ý nghĩa như vậy. `params` chỉ thay đổi **HTTP request**, không tự tạo label `scope="cluster-a"` trong time series. Muốn có nhãn trong dữ liệu cần instrumentation/exporter trả nhãn đó hoặc cấu hình thêm target labels khi phù hợp.

### 6.1. Nhiều giá trị trên cùng một khóa

Ví dụ federation là use case rõ ràng cho query parameter nhiều giá trị:

```yaml
scrape_configs:
  - job_name: upstream_federation
    metrics_path: /federate
    honor_labels: true
    params:
      "match[]":
        - '{job="node"}'
        - '{__name__=~"checkout_.*"}'
    static_configs:
      - targets: ["regional-prometheus:9090"]
```

Request có thể mang **hai parameter cùng tên** `match[]`:

```text
GET /federate?match%5B%5D=%7Bjob%3D%22node%22%7D&match%5B%5D=%7B__name__%3D~%22checkout_.%2A%22%7D
```

Đây là cách viết URL-encoded minh họa; thứ tự có thể khác. Ở phía server, hai parameter đều có tên `match[]` và mỗi giá trị là một selector PromQL riêng. `honor_labels: true` trong federation thường dùng để giữ nhãn từ Prometheus nguồn, tránh thay thế nhãn `job`/`instance` theo target collector khi có xung đột; không bật tùy tiện cho mọi scrape job.

Các chuỗi có dấu cách, dấu ngoặc, dấu `&`, `=` hoặc một URL khác làm giá trị sẽ được **URL-encode**. Trong YAML chỉ ghi **giá trị logic**, ví dụ `target: ["https://example.org/health"]`, không tự encode thành `https%3A%2F%2F...`. Nếu tự encode trước, bạn có thể bị **double encoding** và exporter nhận sai giá trị.

### 6.2. Cách phân biệt parameter với config khác

| Thành phần | Ví dụ | Tác động |
|---|---|---|
| `params.module` | `module: [http_2xx]` | Gửi `?module=http_2xx` cho exporter |
| `static_configs.labels.environment` | `environment: prod` | Gắn nhãn `environment="prod"` cho samples |
| `metrics_path` | `/probe` | Quyết định URL path |
| `scheme` | `https` | Quyết định HTTP/TLS transport |
| `scrape_interval` | `30s` | Quyết định tần suất scrape, **không** phải URL parameter |
| `relabel_configs` | `__param_target` | Có thể tạo/thay đổi một URL parameter trước scrape |

Không phải exporter nào cũng chấp nhận mọi parameter. Ví dụ `params: {module: [http_2xx]}` có ý nghĩa với Blackbox Exporter đã cấu hình module ấy, nhưng một Node Exporter thông thường không dùng module này để đổi cách thu thập.

## 7. Nhãn nội bộ và target relabeling: ghi đè URL theo từng target

Trong bước target relabeling, Prometheus có các nhãn nội bộ:

| Nhãn nội bộ | Nguồn / tác dụng |
|---|---|
| `__address__` | Địa chỉ target dạng host:port; quyết định nơi gửi HTTP request |
| `__scheme__` | Scheme từ job, thường là `http` hoặc `https`; có thể ghi đè |
| `__metrics_path__` | Path từ job, mặc định `/metrics`; có thể ghi đè |
| `__param_<name>` | Giá trị **đầu tiên** của query parameter `<name>` trong cấu hình; dùng để đổi/đặt parameter |
| `__meta_*` | Metadata từ cơ chế service discovery, chỉ có trong giai đoạn relabel |
| `instance` | Nhãn thông thường; mặc định được điền từ `__address__` sau relabel nếu chưa có |

Những nhãn bắt đầu bằng `__` được dành cho xử lý nội bộ và sẽ bị loại khỏi **target labels thông thường sau target relabeling**. Vì vậy nếu cần truy vấn identity của nơi được giám sát, hãy lưu nó vào một nhãn công khai như `instance` trước khi thay `__address__`. Một số trường metadata của discovery có thể dùng để quyết định URL mà không cần lưu lại tất cả làm metric labels.

### 7.1. Mỗi target một scheme và metrics path

Giả sử job có hai exporter, một qua HTTP `/metrics` và một qua HTTPS `/internal/metrics`. Có thể dùng nhãn tạm ở `static_configs`:

```yaml
scrape_configs:
  - job_name: mixed_metrics
    static_configs:
      - targets: ["app-http:8080"]
        labels:
          scrape_scheme: http
          scrape_path: /metrics
      - targets: ["app-https:9443"]
        labels:
          scrape_scheme: https
          scrape_path: /internal/metrics

    relabel_configs:
      - source_labels: [scrape_scheme]
        target_label: __scheme__
        regex: (http|https)
        action: replace
      - source_labels: [scrape_path]
        target_label: __metrics_path__
        regex: (/.+)
        action: replace
      - action: labeldrop
        regex: scrape_scheme|scrape_path
```

Sau relabel, URL mục tiêu tương ứng:

```text
http://app-http:8080/metrics
https://app-https:9443/internal/metrics
```

Ở đây `scrape_scheme` và `scrape_path` là **nhãn trung gian** để cấu hình URL, được xóa sau khi sử dụng để chúng không trở thành nhãn trên mọi sample. Chỉ dùng mô hình này khi các target chia sẻ chung những thuộc tính scrape khác như timeout, xác thực và TLS. Nếu mỗi dịch vụ có secret/CA riêng, tách **scrape job** thường rõ ràng và an toàn hơn.

Regex của target relabeling phải được thiết kế có giới hạn; nếu giá trị nhãn thiếu hoặc không khớp, quy tắc `replace` không thực hiện thay thế và các giá trị mặc định/job còn hiệu lực. Với service discovery, nguyên lý tương tự: có thể lấy `__meta_...` để xây dựng `__scheme__`, `__metrics_path__` hoặc `__address__`, nhưng tên meta label tùy loại discovery.

### 7.2. Relabel URL khác với lọc samples

```text
static_configs / service discovery
  -> relabel_configs       # Target: host, scheme, path, params, nhãn target
  -> HTTP scrape
  -> parse / gắn nhãn
  -> metric_relabel_configs # Sample: chọn/đổi metric labels trước ingestion
  -> TSDB / remote_write
```

Sửa `__metrics_path__` trong `metric_relabel_configs` **không chuyển HTTP request sang đường dẫn mới**: lúc này HTTP request đã hoàn tất. Với `remote_write`, `write_relabel_configs` xảy ra sau khi lấy dữ liệu, chỉ quyết định dữ liệu gửi remote, không sửa URL scrape. Đừng dùng chúng để khắc phục lỗi `404 /metrics`.

## 8. Ví dụ thực tế: Blackbox Exporter và nhiều URL cần probe

Blackbox Exporter làm **multi-target exporter**: nó nhận một request vào `/probe`, rồi tự thực hiện phép kiểm tra đến URL/IP thực sự cần quan sát. Đây là nơi thấy rõ cả **địa chỉ exporter** và **URL đích được truyền trong query**.

Ví dụ cấu hình:

```yaml
scrape_configs:
  - job_name: blackbox_http
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://example.org/health
          - https://api.example.org/status
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter:9115
```

**Các URL ở `static_configs.targets` không được scrape trực tiếp.** Trước khi Prometheus gửi request, ba quy tắc relabel sẽ:

1. Chép URL cần probe ở `__address__` ban đầu vào `__param_target`, hình thành query parameter `target`.
2. Chép URL đó vào nhãn `instance` để các series kết quả phân biệt theo URL được giám sát.
3. Ghi đè `__address__` thành `blackbox-exporter:9115`, tức **địa chỉ HTTP mà Prometheus thực sự scrape**.

Luồng:

```mermaid
flowchart LR
    P["Prometheus"] -->|"GET /probe?module=http_2xx<br/>&target=https%3A%2F%2Fexample.org%2Fhealth"| B["Blackbox exporter<br/>:9115"]
    B -->|"HTTPS probe"| W["https://example.org/health"]
    W -->|"HTTP response"| B
    B -->|"Prometheus metrics: probe_success..."| P
```

Một scrape URL cuối cùng (mô tả, thứ tự query parameter có thể khác):

```text
http://blackbox-exporter:9115/probe?module=http_2xx&target=https%3A%2F%2Fexample.org%2Fhealth
```

**Cần có Blackbox Exporter** chạy tại hostname `blackbox-exporter:9115` và module `http_2xx` được cấu hình. Một request `/probe` có thể được scrape HTTP thành công nhưng phép kiểm tra website vẫn thất bại. Vì vậy:

```promql
# Prometheus có scrape được exporter không?
up{job="blackbox_http"}
```

```promql
# Đích website có qua được phép probe của Blackbox Exporter không?
probe_success{job="blackbox_http"}
```

`up=1` chỉ khẳng định lần scrape từ Blackbox Exporter thành công. `probe_success=0` có thể cho biết website đích gặp lỗi DNS, TLS, timeout hoặc HTTP status không đúng điều kiện của module. Cần kiểm tra `probe_http_status_code` và các metrics/logs của exporter để xác định nguyên nhân.

Không dùng `module` tùy ý: module phải được khai báo trong cấu hình Blackbox Exporter. Cũng không tạo `instance` bằng hostname exporter cho tất cả đích probe vì khi đó các series có thể không phân biệt được URL nguồn.

## 9. Kiểm tra cấu hình, URL thực tế và trạng thái scrape

### 9.1. Kiểm tra trước khi reload

Sau khi sửa `prometheus.yml`, chạy:

```bash
promtool check config prometheus.yml
```

Sau khi kiểm tra thành công, reload theo cách triển khai (ví dụ gửi `SIGHUP` tới tiến trình Prometheus hoặc dùng `systemctl reload prometheus` nếu unit đã định nghĩa `ExecReload` đúng). Kiểm tra trạng thái nạp cấu hình:

```promql
prometheus_config_last_reload_successful
```

`promtool check config` phát hiện lỗi cấu trúc và một số vấn đề cấu hình, nhưng **không thể xác nhận** DNS, đường mạng, chứng chỉ TLS hoặc dữ liệu response của target thật đã hợp lệ. `prometheus_config_last_reload_successful==1` cũng không bảo đảm mọi target đang UP.

### 9.2. Tự gửi HTTP request đến đúng URL scrape

Ví dụ endpoint HTTPS:

```bash
curl --fail --silent --show-error \
  --cacert /etc/prometheus/certs/internal-ca.pem \
  'https://metrics-secure.internal:9443/metrics'
```

Khi thử từ shell trên laptop, cần nhớ việc DNS và mạng có thể khác so với host/container Prometheus. Nên thử **từ cùng mạng hoặc cùng môi trường runtime với Prometheus**, với quyền và chứng chỉ gần giống service thật.

Với query parameters:

```bash
# Để curl xử lý URL-encoding đúng, dùng --get và --data-urlencode.
curl --fail --silent --show-error --get \
  --data-urlencode 'module=http_2xx' \
  --data-urlencode 'target=https://example.org/health' \
  'http://blackbox-exporter:9115/probe'
```

Nếu response HTML/JSON trong khi Prometheus kỳ vọng exposition metrics, hãy kiểm tra lại endpoint, route của reverse proxy và định dạng phản hồi. Một response hợp lệ thường có metric names, labels, số đo và các dòng `# HELP`/`# TYPE` tùy format.

### 9.3. Trang Targets và API

Trong giao diện Prometheus, mở **Status → Targets** (đường dẫn thường là `/targets`) để xem **Endpoint**, **State**, **Last Scrape**, **Scrape Duration** và **Error**. Tên menu có thể khác giữa các phiên bản UI.

API:

```bash
curl --fail --silent --show-error \
  'http://localhost:9090/api/v1/targets?state=active'
```

Trong JSON, các trường như `discoveredLabels`, `labels`, `scrapeUrl`, `health` và `lastError` giúp phân biệt **địa chỉ ban đầu** với **URL sau relabeling**. `scrapeUrl` thường là bằng chứng trực quan nhất để đối chiếu `scheme`, `__address__`, `metrics_path` và `params`. Tuy nhiên URL có thể chứa giá trị query nhạy cảm nếu cấu hình không an toàn; hạn chế quyền truy cập API và log.

Trong PromQL:

```promql
# Trạng thái thành công/thất bại của lần scrape.
up{job="payments_api"}
```

```promql
# Thời gian scrape gần nhất tính bằng giây.
scrape_duration_seconds{job="payments_api"}
```

```promql
# Số samples đọc được trước metric relabeling.
scrape_samples_scraped{job="payments_api"}
```

```promql
# Job không còn series up nào trong instant query.
absent(up{job="payments_api"})
```

`up=0` thường có nghĩa target **vẫn nằm trong danh sách scrape** nhưng lần lấy thất bại. Nếu target biến mất khỏi discovery hoặc bị target relabeling loại bỏ, series `up` tương ứng có thể không còn trong truy vấn tức thời; `absent(up{job="..."})` chỉ cho biết **toàn bộ tập series** của selector không hiện diện, không xác nhận thiếu một replica cụ thể khi job vẫn còn replica khác.

## 10. Chẩn đoán lỗi theo thành phần URL

| Triệu chứng | Nơi nên xem đầu tiên | Giải thích và hướng xử lý |
|---|---|---|
| `connection refused` hoặc `no route to host` | `__address__`, port, mạng | Host/port sai, exporter không lắng nghe, firewall/namespace/network policy chặn |
| `no such host` / lỗi DNS | `targets`, DNS tại Prometheus | Prometheus không phân giải được hostname; thử trong cùng runtime/network |
| `404 Not Found` | `metrics_path`, reverse proxy | Đường dẫn sai hoặc prefix/ingress routing khác kỳ vọng |
| `400 Bad Request` từ exporter | `params` | Thiếu tham số bắt buộc, module không hợp lệ, tên/giá trị query không đúng |
| `401 Unauthorized` hoặc `403 Forbidden` | Auth/TLS client config, ACL | Sai hoặc thiếu credentials, thiếu quyền; không đặt secret vào query |
| `server gave HTTP response to HTTPS client` hoặc TLS handshake lỗi | `scheme`, port, proxy | Cổng chỉ nói HTTP nhưng job dùng HTTPS, hoặc ngược lại |
| `x509: certificate signed by unknown authority` | `tls_config.ca_file` | Chưa tin đúng CA hoặc chain chưa đầy đủ |
| `x509: certificate is valid for ..., not ...` | Hostname, TLS SAN, `server_name` | Tên dùng để xác minh không khớp chứng chỉ |
| Response HTML/JSON, parse failure | `metrics_path`, content type, exporter | URL trả nội dung không phải định dạng metrics được hỗ trợ |
| `context deadline exceeded` | Timeout, latency endpoint, tải server | `scrape_timeout` hoặc network/endpoint chậm; quan sát `scrape_duration_seconds` |
| `up=1` nhưng không thấy metric mong muốn | Exposition, metric relabel, query labels | Scrape thành công nhưng metric có thể không xuất, bị drop hoặc truy vấn nhầm tên |
| `up` biến mất thay vì bằng 0 | Discovery / target relabeling | Target không còn được scrape; đối chiếu `/service-discovery` và danh sách targets |
| Blackbox `up=1` nhưng `probe_success=0` | URL đích trong `__param_target` | Exporter vẫn được scrape, còn phép probe thất bại vì một nguyên nhân riêng |

Lưu ý lỗi `404` cũng có thể do xác thực hoặc reverse proxy cố tình che giấu endpoint, không hoàn toàn chứng minh path sai. Luôn đối chiếu response HTTP, access log, `scrapeUrl` và cấu hình server trước khi sửa.

### Timeout và tần suất scrape

`scrape_interval` là chu kỳ giữa các lần scrape được lập lịch; `scrape_timeout` là thời gian tối đa cho một lần scrape. Timeout **không được lớn hơn interval**. Một cấu hình ví dụ:

```yaml
scrape_configs:
  - job_name: slow_exporter
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /metrics
    static_configs:
      - targets: ["slow-exporter:9200"]
```

Tăng timeout có thể giúp endpoint thực sự cần nhiều thời gian, nhưng cũng có thể che khuất exporter bị nghẽn. Nên đo `scrape_duration_seconds`, kích thước response, số samples, CPU/network và số target trước khi mở rộng interval/timeout.

## 11. Bảo mật và tác động hiệu năng khi cấu hình URL

- **Không đưa token/password vào `params`**: query string có thể bị ghi vào access logs, proxy, trace hoặc API hiển thị URL. Dùng `authorization`/`basic_auth`/`oauth2` hoặc TLS client auth theo endpoint thật.
- **Hạn chế quyền truy cập `/metrics`**: metrics có thể chứa hostname, môi trường, phiên bản hoặc nhãn nhạy cảm. Dùng mạng nội bộ, TLS, auth và chính sách ingress/firewall phù hợp.
- **Đừng scrape cùng endpoint với nhiều URL query chỉ để tạo thêm dữ liệu** nếu exporter trả các series giống nhau: trùng danh tính hoặc thêm nhãn biến động có thể tăng tải và gây báo cáo sai.
- **Đừng gắn URL có ID động làm label**: `instance` hoặc các nhãn theo request ID có thể làm tăng cardinality/churn trong TSDB. Với Blackbox, URL được giám sát thường là một danh sách hữu hạn và có chủ đích; tránh tạo một target theo từng request của người dùng.
- **Kiểm soát volume dữ liệu từ `params`**: một vài exporter chấp nhận filter làm thay đổi số lượng metrics. Cần biết query nào sẽ trả nhiều series, theo dõi `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling` và ngân sách TSDB.
- **Cân nhắc redirects và proxy**: nếu HTTP client theo redirect hoặc proxy được cấu hình, địa chỉ đích cuối có thể khác hostname ban đầu. Xác minh đường TLS, quyền truy cập, proxy và giới hạn timeout; không giả định request chỉ chạm một hệ thống.
- **Tách trách nhiệm ở từng tầng**: Prometheus chọn URL và lịch scrape; exporter chịu trách nhiệm trả metrics hợp lệ; Grafana/PromQL chỉ tiêu thụ dữ liệu đã ingest. Sửa dashboard không thể làm endpoint `404` trở thành endpoint đúng.

## 12. Thực hành: từ cấu hình tĩnh đến exporter có parameter

**Điều kiện:** Có một Prometheus Server để chạy PromQL, `promtool`, `curl`, một ứng dụng HTTP có endpoint `/metrics` hoặc `/actuator/prometheus`, và Blackbox Exporter nếu thực hành phần C. Ví dụ hostname chỉ mang tính minh họa; thay bằng địa chỉ mà **Prometheus thực sự truy cập được**.

### Phần A — Tạo hai job với scheme/path khác nhau

Tạo một `prometheus.yml` trong môi trường lab:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: prometheus_self
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: spring_actuator
    scheme: http
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["spring-app:8080"]
```

1. Xác minh `spring-app:8080/actuator/prometheus` trả exposition metrics; trường hợp Spring Actuator chưa bật endpoint thì cấu hình nó trước.
2. Chạy `promtool check config prometheus.yml`.
3. Reload Prometheus bằng cơ chế được triển khai, mở `/targets` và xem `scrapeUrl` qua API.
4. Query `up{job="prometheus_self"}` và `up{job="spring_actuator"}`; khi target tồn tại và scrape được, mỗi series phải bằng `1`.
5. Đổi `metrics_path` sang đường dẫn không có thật **chỉ trong lab**, kiểm tra `up=0` và lỗi 404; sửa lại rồi xác nhận hồi phục.

Nếu Prometheus chạy container, `127.0.0.1:9090` trỏ về chính container ấy; `spring-app` phải là hostname/DNS có thể phân giải trong mạng của Prometheus.

### Phần B — Xác minh HTTPS và parameter

Tạo một job riêng cho endpoint HTTPS thật có chứng chỉ hợp lệ:

```yaml
  - job_name: secure_metrics
    scheme: https
    metrics_path: /metrics
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
    static_configs:
      - targets: ["metrics-secure.internal:9443"]
```

Đây là đoạn **thêm dưới `scrape_configs`**, không phải một file YAML độc lập. Dùng `curl --cacert ...` để thử endpoint; đối chiếu `up`, TLS/CA, quyền đọc file CA nếu scrape lỗi. Nếu endpoint không dùng CA nội bộ, bỏ `tls_config.ca_file` để dùng trust store hệ thống phù hợp.

Với một exporter hỗ trợ parameter `scope`, thêm `params: {scope: ["cluster-a"]}` ở cấp job và quan sát query string trong `scrapeUrl`. Khẳng định lại rằng `scope` chỉ là URL parameter, không phải label được Prometheus tạo tự động.

### Phần C — Blackbox và `__param_target`

1. Chạy Blackbox Exporter ở `blackbox-exporter:9115`, xác nhận `/metrics` của nó trả metrics và module `http_2xx` tồn tại.
2. Thêm job `blackbox_http` theo cấu hình mục 8 và điều chỉnh URL đích.
3. Xem `scrapeUrl` thực tế: host phải là `blackbox-exporter:9115`, path `/probe`, query có `module` và `target`.
4. Query `up{job="blackbox_http"}` và `probe_success{job="blackbox_http"}`. Phân biệt lỗi exporter không truy cập được với phép probe website thất bại.
5. Tạm đưa một URL đích không tồn tại vào danh sách **chỉ trong lab**; kiểm tra `probe_success` mà không nhầm với `up`.

### Câu hỏi tự kiểm tra

1. **`targets: ["https://app:9443/metrics"]` có phải dạng đúng cho scrape HTTP thông thường?** Không; dùng host:port, `scheme` và `metrics_path`.
2. **`params: {module: [http_2xx]}` có tự thêm label `module="http_2xx"` cho metric?** Không; nó là HTTP query parameter, trừ khi exporter/target labels thực sự cung cấp nhãn đó.
3. **Đổi `__metrics_path__` ở bước metric relabeling có sửa lỗi 404 không?** Không; cần thay URL **trước scrape** bằng config job/target relabeling.
4. **Blackbox `up=1` và `probe_success=0` có mâu thuẫn không?** Không; exporter scrape được nhưng đích probe có thể lỗi.
5. **Tại sao `curl` từ laptop thành công mà Prometheus vẫn timeout?** Vì DNS, namespace, route, firewall, TLS và credentials từ **môi trường Prometheus** có thể khác.
6. **Đổi `scrape_interval` có làm thay đổi URL query không?** Không; nó đổi lịch thu thập, trong khi `params` mới trực tiếp tạo query string.

## 13. Tài liệu tham khảo chính thức

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `scheme`, `metrics_path`, `params`, `static_configs`, `tls_config` và target relabeling.
- [Prometheus — Understanding and using the multi-target exporter pattern](https://prometheus.io/docs/guides/multi-target-exporter/): ví dụ Blackbox Exporter, `__address__`, `__param_target` và nhãn `instance`.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `job`, `instance`, `up` và những metrics tự sinh khi scrape.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): endpoint `/api/v1/targets` để xem `scrapeUrl` và trạng thái target.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): truy vấn `up`, selectors và label matchers.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): reload cấu hình và các endpoint quản trị.

**Ghi nhớ:** URL mà Prometheus gọi được xây dựng từ **target host:port + scheme + metrics_path + params** rồi có thể được chỉnh ở bước **target relabeling**. Hãy xem `scrapeUrl` trong API Targets và thử từ cùng môi trường mạng với Prometheus. Với multi-target exporter, nhớ rằng **địa chỉ exporter là nơi Prometheus scrape**, còn URL cần giám sát là **giá trị của query parameter**.
