# Khả năng nhận OTLP của Prometheus và cấu hình bật theo phiên bản

## 1. Vấn đề: ứng dụng gửi OpenTelemetry, Prometheus lại không nhận

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thường được triển khai để **scrape** endpoint `/metrics` của ứng dụng/exporter, khám phá targets bằng service discovery, quản lý nhãn, ghi dữ liệu vào TSDB, truy vấn PromQL và phục vụ recording/alerting rules cùng Grafana. Tuy nhiên, một ứng dụng dùng OpenTelemetry (OTel) có thể **push metrics** theo giao thức **OpenTelemetry Protocol (OTLP)** thay vì expose định dạng Prometheus.

Một số dấu hiệu vận hành điển hình:

- OTel SDK export tới `http://prometheus:9090` nhưng nhận **404**.
- Collector gửi bằng **OTLP/gRPC** tới port 9090 nhưng không thể kết nối.
- Đã viết `otlp:` trong `prometheus.yml` nhưng endpoint vẫn không được bật.
- Request HTTP 2xx đã tới receiver nhưng PromQL không thấy metric mong đợi vì **tên hoặc resource labels được chuyển đổi**.
- Hai Collector replicas gửi data không theo thứ tự, dẫn tới lỗi **out-of-order** hoặc duplicate samples.
- Đã bật tính năng theo tài liệu Prometheus 3.x rồi mang config sang Prometheus 2.47, khiến startup/check config thất bại.

Bài này tập trung vào **khả năng nhận OTLP Metrics của Prometheus và cách bật đúng theo từng phiên bản**, rồi mở rộng đến cấu hình thực tế OTel SDK/Collector, labels, temporality, histogram, bảo mật, giám sát và runbook. Các bản Prometheus/Collector thay đổi theo thời gian: **kiểm tra binary/version và schema của đúng deployment** trước khi áp dụng.

### Kết quả học tập

Người học cần có khả năng:

1. Phân biệt OTLP/HTTP metrics, OTLP/gRPC, Prometheus scrape và Prometheus Remote Write.
2. Xác định **Prometheus nào** hỗ trợ native OTLP metrics receiver.
3. Bật receiver bằng đúng **CLI flag** hoặc trường **Prometheus Operator**.
4. Chọn **endpoint URL chuẩn**, phân biệt base URL và per-signal URL.
5. Dùng `prometheus.yml` để quyết định OTLP resource attribute promotion/name translation mà **không nhầm với flag bật receiver**.
6. Chọn Collector pipeline hoặc SDK xuất metrics vào Prometheus.
7. Giải thích job/instance/`target_info`, metric naming và cardinality.
8. Hiểu xử lý cumulative/delta metrics, histogram, exemplars và out-of-order data theo version.
9. Validate cấu hình, thực hành lab chỉ trong môi trường được phép và chẩn đoán HTTP/giao thức.

> **Phạm vi:** Các URL `example.invalid`, Service và token path bên dưới chỉ minh họa. Không bật public ingestion endpoint, không thay đổi Prometheus/Collector production hoặc gửi metric thử vào tenant thật chỉ để làm lab. Nội dung phân biệt các khả năng **có hỗ trợ trong phiên bản** với khả năng **đã bật trong deployment cụ thể**.

## 2. Định nghĩa đúng OTLP và phạm vi Prometheus hỗ trợ

**OTLP** là giao thức trao đổi dữ liệu observability gồm ba signal phổ biến: **metrics**, **traces** và **logs**. OTLP có các transport như **gRPC** hoặc **HTTP**, với protobuf làm payload phổ biến.

Prometheus native **OTLP receiver** hiện được mô tả chính thức là **nhận OTLP Metrics qua HTTP**. Endpoint receiver trên Prometheus server:

```text
POST http(s)://<prometheus-host>:<web-port>/api/v1/otlp/v1/metrics
```

Không suy ra Prometheus trở thành generic OTLP gateway:

- **Không** xem cổng 9090 của Prometheus là OTLP/gRPC receiver ở cổng 4317.
- **Không** gửi OTLP traces hoặc logs tới endpoint metrics để mong Prometheus lưu chúng.
- **Không** nhầm `/api/v1/otlp/v1/metrics` với `/metrics` phục vụ Prometheus self-metrics.
- **Không** nhầm với Prometheus Remote Write `/api/v1/write` hoặc receiver riêng của vendor.

### Vì sao Prometheus không mặc định mở OTLP ingress?

Prometheus có thể chạy không cần auth ở web endpoint. Bật ingest push mà không phân quyền có nguy cơ cho client bất kỳ gây cardinality explosion, ghi sample sai hoặc làm đầy TSDB. Vì vậy OTLP receiver **mặc định bị tắt**, và tài liệu Prometheus cảnh báo nó **không phải đường ingest hiệu quả để thay toàn bộ scrape ở quy mô lớn**. [Nguồn 1](https://prometheus.io/docs/guides/opentelemetry/)

## 3. Kiến trúc bốn đường metrics cần phân biệt

```mermaid
flowchart LR
  A["Ứng dụng Prometheus client"] -->|"Expose /metrics"| P["Prometheus Server"]
  P -->|"Pull scrape"| A
  B["Ứng dụng OTel SDK"] -->|"OTLP HTTP/gRPC"| C["OTel Collector"]
  C -->|"OTLP/HTTP POST"| O["Prometheus OTLP receiver"]
  O --> T["Prometheus TSDB / PromQL"]
  P -->|"Remote Write push"| R["Remote backend"]
  T --> G["Grafana / Rules / Alerts"]
```

Sơ đồ là các nhánh kiến trúc **có thể chọn**, không phải yêu cầu dùng đồng thời hai chiều scrape và push cùng một metric.

| Luồng | Bên gửi / nhận | Giao thức / đường | Ghi chú |
| --- | --- | --- | --- |
| Prometheus scrape | Prometheus chủ động pull exporter | GET `/metrics` | Cách thu thập mặc định và được khuyến nghị |
| OTLP SDK → Collector | SDK gửi tới Collector | OTLP gRPC `:4317` hoặc HTTP `:4318/v1/metrics` | Collector có pipelines/batch/filter |
| Collector → Prometheus OTLP | Collector push Prometheus | OTLP/HTTP POST `/api/v1/otlp/v1/metrics` | Cần bật receiver |
| Prometheus Remote Write | Prometheus/Collector push tới remote-write receiver | Remote Write protobuf POST `/api/v1/write` ở Prometheus nếu đã bật | **Giao thức khác OTLP** |
| PromQL | Grafana/query client hỏi Prometheus | `/api/v1/query` hoặc `/query_range` | Truy vấn, **không phải ingress** |

Prometheus vẫn có thể **scrape các targets khác** khi đã bật OTLP receiver. Bật OTLP **bổ sung** một ingress path; không vô hiệu hóa service discovery, relabeling, TSDB hay query server mode.

## 4. Ma trận phiên bản: điều gì có từ khi nào?

| Prometheus version | Điểm quan trọng về OTLP | Hành động |
| --- | --- | --- |
| **Trước 2.47** | Chưa có native Prometheus OTLP Metrics HTTP receiver được tài liệu hóa | Dùng scrape exporter/Collector hoặc nâng cấp có kế hoạch |
| **2.47 trở lên (2.x)** | Thêm **OTLP Metrics HTTP receiver** với `--web.enable-otlp-receiver` | Kiểm tra flags/schema riêng của minor version |
| **3.0 trở lên** | UTF-8 metric/label names trong Prometheus; OTLP `translation_strategy` có các lựa chọn tương ứng | Chọn naming contract và migrate dashboards có kiểm chứng |
| **3.1 trở lên** | `keep_identifying_resource_attributes` khả dụng theo Operator compatibility matrix | Giữ thêm identifying attributes trên `target_info` khi cần |
| **3.2 trở lên** | `--enable-feature=otlp-deltatocumulative`, tính năng **experimental** | Chỉ bật khi có OTLP delta và đã test |
| **3.4 trở lên** | `convert_histograms_to_nhcb` theo Operator compatibility | Đánh giá histogram mapping/payload và query |
| **3.5 trở lên** | `promote_all_resource_attributes`/`ignore_resource_attributes` trong cấu hình theo Operator matrix | Chỉ dùng khi kiểm soát cardinality |
| **3.6 trở lên** | `promote_scope_metadata` theo Operator matrix | Thận trọng scope metadata và nhãn |
| **3.8 trở lên** | Một số tùy chọn sanitization tên nhãn bằng dấu gạch dưới theo Operator matrix | Chỉ bật khi schema và compatibility rõ |

Nguồn xác minh: [Prometheus HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/#otlp-receiver) (ghi receiver **new in v2.47**, Delta **new in v3.2**) và [Prometheus Operator API reference](https://prometheus-operator.dev/docs/api-reference/api/) cho ngưỡng của từng field. [Nguồn 1](https://prometheus.io/docs/prometheus/latest/querying/api/#otlp-receiver) [Nguồn 2](https://prometheus-operator.dev/docs/api-reference/api/)

**Không diễn giải “3.2 hỗ trợ delta” là delta được bật mặc định.** Đây là **feature flag experimental**; cumulative vẫn là hướng tương thích Prometheus chuẩn.

### Cần biết thêm về “v3”

Prometheus 3.x chấp nhận các tên UTF-8 rộng hơn, nhưng **OTLP translation mặc định hiện hành vẫn là `UnderscoreEscapingWithSuffixes`** để tương thích. Nâng version mà **không đổi `translation_strategy`** không có nghĩa metric `http.server.request.duration` sẽ tự xuất hiện ở PromQL dưới tên có dấu chấm. [Nguồn 1](https://prometheus.io/docs/guides/opentelemetry/)

## 5. Bật receiver trong binary Prometheus: cờ nào chính xác?

Ví dụ **Prometheus server mode trong lab**:

```bash
prometheus \
  --config.file=./prometheus.yml \
  --storage.tsdb.path=./data \
  --web.listen-address=127.0.0.1:9090 \
  --web.enable-otlp-receiver
```

Giải thích:

- `--web.enable-otlp-receiver`: bật **HTTP route cho OTLP metrics ingestion**.
- `--config.file`: cấu hình scrape, rules và `otlp:` translation policy nếu version hỗ trợ.
- `--storage.tsdb.path`: đường TSDB data/WAL của Prometheus server.
- `--web.listen-address`: ví dụ chỉ bind loopback; trong cluster cần bind Pod IP/0.0.0.0 đi kèm network policy.

**Cờ bật receiver không nằm dưới `scrape_configs` và không phải `remote_write:`.** Nó là process flag; chỉnh YAML `otlp:` rồi chỉ gọi reload sẽ **không tự bật** route nếu process chưa có flag.

### Ba dạng cờ dễ nhầm

```text
ĐÚNG: --web.enable-otlp-receiver

KHÔNG phải tên flag OTLP ingress:
  --web.enable-remote-write-receiver
  --enable-feature=otlp-receiver

Riêng Delta tùy version và chỉ khi thật sự cần:
  --enable-feature=otlp-deltatocumulative
```

Hai flags `--web.enable-otlp-receiver` và `--enable-feature=otlp-deltatocumulative` có **mục đích khác nhau**: flag thứ nhất mở HTTP route, flag thứ hai điều khiển **chuyển Delta → Cumulative**.

## 6. Cấu hình tối thiểu của Prometheus — tách CLI và YAML

Tệp `prometheus.yml` của một Prometheus server **lab** có thể là:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

**Không cần thêm `otlp:` chỉ để mở route** khi process đã khởi động với `--web.enable-otlp-receiver`. Với Prometheus 3.x và nhu cầu labels rõ ràng có thể thêm:

```yaml
otlp:
  # Chỉ promote labels phục vụ nhu cầu query đã được duyệt.
  promote_resource_attributes:
    - service.name
    - service.namespace
    - k8s.cluster.name
    - k8s.namespace.name
```

Phần `otlp:` này cấu hình **cách map OTLP Resource attributes vào Prometheus labels**, không điều khiển port/URL; nếu Prometheus 2.x minor không biết field, `promtool check config` sẽ báo lỗi. [Nguồn 1](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)

### Kiểm tra version trước khi dùng flag

```bash
prometheus --version
prometheus --help
promtool check config ./prometheus.yml
```

Nếu `prometheus --help` của binary cụ thể không có flag, **không copy manifest 3.x lên binary 2.x**. Đọc thông báo validation để biết sai **flag**, sai **schema YAML**, hay **runtime network/auth**.

## 7. Endpoint OTLP/HTTP: URL đầy đủ là gì?

Giả sử Prometheus web lắng nghe tại `http://prometheus:9090` trong mạng lab:

```text
URL OTLP metrics hoàn chỉnh:
http://prometheus:9090/api/v1/otlp/v1/metrics

Base OTLP endpoint cho client tự nối signal:
http://prometheus:9090/api/v1/otlp

KHÔNG phải endpoint OTLP metrics:
http://prometheus:9090/metrics
http://prometheus:9090/api/v1/write
http://prometheus:9090/v1/metrics
```

OTLP metrics sử dụng **HTTP POST**, thường `Content-Type: application/x-protobuf` với protobuf `ExportMetricsServiceRequest`; `GET` tới endpoint không phải bài test gửi metrics thành công. HTTP 404/405 khi GET không chứng minh receiver có thể ingest payload.

### Vì sao `/api/v1/otlp` không giống `/api/v1/otlp/v1/metrics`?

Base URL có thể được OTLP exporter **tự động nối `/v1/metrics`**. URL hoàn chỉnh có thể được exporter dùng **nguyên trạng**. Cần xem chính option client thuộc loại nào; không ghép đường dẫn theo cảm tính.

## 8. OpenTelemetry SDK: endpoint chung và endpoint riêng có quy tắc khác

Theo **OTLP Exporter Specification** (đặc tả chuẩn), hai cách này đều có thể tạo cùng request URL:

**Cách A — Dùng endpoint chung (base), client nối `/v1/metrics`:**

```bash
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:9090/api/v1/otlp
export OTEL_METRICS_EXPORTER=otlp
export OTEL_TRACES_EXPORTER=none
export OTEL_LOGS_EXPORTER=none
```

**Cách B — Dùng endpoint riêng cho metrics, client sử dụng nguyên URL:**

```bash
export OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://127.0.0.1:9090/api/v1/otlp/v1/metrics
export OTEL_METRICS_EXPORTER=otlp
export OTEL_TRACES_EXPORTER=none
export OTEL_LOGS_EXPORTER=none
```

**Điểm đặc biệt cần kiểm chứng:** Hướng dẫn Prometheus có ví dụ `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://localhost:9090/api/v1/otlp` và ghi chú client tự nối đường dẫn. Nhưng **đặc tả OTLP exporter** quy định biến **per-signal** `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` phải dùng **URL nguyên trạng**; chỉ biến chung `OTEL_EXPORTER_OTLP_ENDPOINT` mới tự nối `/v1/metrics`. Để tránh phụ thuộc implementation, bài này chọn **Cách B với URL đầy đủ** hoặc **Cách A với base URL**, rồi kiểm tra network trace/request thực. [Nguồn 1](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) [Nguồn 2](https://prometheus.io/docs/guides/opentelemetry/)

### Khoảng thời gian xuất metric

Với SDK hỗ trợ env config:

```bash
# Giá trị đơn vị millisecond: 15000ms = 15s.
export OTEL_METRIC_EXPORT_INTERVAL=15000
export OTEL_SERVICE_NAME=orders-lab
```

Nhiều SDK dùng export interval mặc định khoảng 60s, nhưng behavior phụ thuộc language/exporter; không mặc định các env vars có tác dụng với mọi runtime chưa instrument. Cần dùng chính OpenTelemetry SDK tương ứng và có data points được tạo thực tế.

## 9. OTLP/gRPC không phải giao thức native ingress của Prometheus

Nhiều OTel SDK/Collector mặc định dùng **OTLP/gRPC** ở `4317`; Prometheus receiver native được tài liệu hóa là **OTLP/HTTP Metrics** trên web port (ví dụ `9090`). Nếu cấu hình:

```text
otlp/grpc exporter -> prometheus:9090
```

thì việc TCP có connect hay không **không chứng minh server hiểu HTTP/2 gRPC service**. Cần chuyển client/exporter sang `http/protobuf` hoặc đi qua Collector nhận gRPC rồi **xuất HTTP** vào Prometheus.

```mermaid
flowchart LR
    SDK["OTel SDK"] -->|"OTLP/gRPC :4317"| COL["OpenTelemetry Collector"]
    COL -->|"OTLP/HTTP POST /api/v1/otlp/v1/metrics"| P["Prometheus server"]
    P --> TSDB["TSDB / PromQL"]
```

**Không** mở port 4317 trực tiếp trên Prometheus Pod rồi coi là đã thêm native OTLP/gRPC support. Port chỉ có tác dụng khi có server gRPC thật (thường là Collector) lắng nghe.

## 10. Cấu hình Collector: nhận OTLP/gRPC rồi gửi OTLP/HTTP tới Prometheus

Ví dụ Collector hiện hành, dành cho **môi trường staging có receiver Prometheus đã bật**:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
    spike_limit_mib: 128
  batch:
    send_batch_size: 1024
    timeout: 5s

exporters:
  otlp_http/prometheus:
    endpoint: http://prometheus:9090/api/v1/otlp
    metrics_endpoint: http://prometheus:9090/api/v1/otlp/v1/metrics
    encoding: proto

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp_http/prometheus]
```

**Hai tùy chọn endpoint ở exporter minh họa cách hoạt động**: `endpoint` là base; `metrics_endpoint` ghi đè đích metrics bằng URL **hoàn chỉnh**. Với Collector đã xác minh hỗ trợ, có thể bỏ `metrics_endpoint` và chỉ dùng base `endpoint` để tự nối `/v1/metrics`. Theo Collector core hiện hành, tên canonical `otlp_http`, còn alias cũ `otlphttp` được đánh dấu deprecated; dùng tên component theo **version Collector đang cài**. [Nguồn 1](https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/otlphttpexporter/README.md)

### Không nhầm `receivers` và `exporters`

- `receivers.otlp` ở Collector chấp nhận gRPC/HTTP từ ứng dụng.
- `exporters.otlp_http/prometheus` **đẩy sang Prometheus**.
- `service.pipelines.metrics` là điều kiện để receiver, processors và exporter thật sự tham gia pipeline.
- `processors.batch` giảm số HTTP requests và tạo buffering; không tự bảo đảm **không mất dữ liệu** khi Collector crash.
- `memory_limiter` bảo vệ Collector RAM nhưng khi backend overload có thể tạo backpressure/drop tùy queue/retry policy.

Không dùng `exporters.prometheus` (expose `/metrics` để Prometheus scrape) như thể nó là OTLP/HTTP exporter; cũng không dùng `prometheus_remote_write` exporter với `/api/v1/otlp/v1/metrics` — đó là **hai protocol khác nhau**.

## 11. Collector phải có retries và queue tùy nhu cầu dữ liệu

Ví dụ thêm vào `exporters.otlp_http/prometheus` sau khi review version/schema:

```yaml
exporters:
  otlp_http/prometheus:
    endpoint: https://prometheus-ingest.example.invalid/api/v1/otlp
    metrics_endpoint: https://prometheus-ingest.example.invalid/api/v1/otlp/v1/metrics
    encoding: proto
    timeout: 15s
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 10s
      max_elapsed_time: 5m
    sending_queue:
      enabled: true
      queue_size: 1000
      num_consumers: 4
```

Đây là **mẫu logic**, không phải thông số production. Các field queue/retry và đơn vị `queue_size` có thể thay đổi theo Collector release; hãy validate bằng đúng binary `otelcol` và tài liệu exporter. Queue mặc định có thể là RAM; muốn survive restart phải đánh giá **persistent queue storage extension** và giới hạn disk/RPO.

**Không mở retry vô hạn để bù một Prometheus TSDB không chịu nổi lượng dữ liệu**. Nếu receiver tối đa xử lý 20k metric points/s mà source liên tục tạo 50k/s, backlog tăng dù tăng queue.

## 12. Cách thức bật theo môi trường triển khai

| Hình thức | Điểm cấu hình | Ví dụ/kiểm tra |
| --- | --- | --- |
| Binary trực tiếp | Process arg `--web.enable-otlp-receiver` | Xem command-line flags thực |
| Docker/Compose | `command: ["--config.file=...", "--web.enable-otlp-receiver"]` | Bảo toàn các flags khác |
| Kubernetes container | `spec.containers[].args` | Phải khởi động lại Pod để áp dụng flag |
| Prometheus Operator | `Prometheus.spec.enableOTLPReceiver: true` | CRD/Operator version hỗ trợ |
| Prometheus Operator có `spec.otlpConfig` | Receiver được Operator bật theo API reference | Kiểm generated flags/config thực |
| Helm chart | Chart-specific values hoặc `extraArgs` | Chart kube-prometheus-stack khác community/prometheus chart |

**Không có một field Helm `enableOTLPReceiver` dùng chung cho mọi chart**. Đọc đúng chart version và render `helm template` trước khi deploy.

## 13. Docker/Compose: chạy OTLP-enabled Prometheus lab

Đoạn Compose rút gọn, **không chứa một OTel Collector/exporter thật** và cần `prometheus.yml` ở mục 6:

```yaml
services:
  prometheus:
    image: prom/prometheus:YOUR_PINNED_VERSION
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
      - --web.enable-otlp-receiver
    ports:
      # Chỉ expose web API trên loopback máy lab.
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus

volumes:
  prometheus-data: {}
```

Thay `YOUR_PINNED_VERSION` bằng bản đã kiểm thử **ít nhất 2.47**. Với container trong cùng network Compose, Collector có thể dùng `http://prometheus:9090/api/v1/otlp`. Với SDK chạy trên host, có thể dùng `127.0.0.1:9090`.

### Vì sao không đưa cổng 4318 vào Prometheus?

`4318` là cổng OTLP/HTTP thường thấy của **Collector**, còn Prometheus native HTTP receiver sử dụng **web listener** do `--web.listen-address` quản lý. Cần expose **đúng đường trên 9090** trong môi trường ví dụ.

### Data durability

`prometheus-data` là Docker named volume. Nó bảo toàn TSDB qua container recreate bình thường nhưng **không phải backup**, không bảo vệ khỏi xóa volume/disk; retention và snapshot vẫn cần riêng.

## 14. Kubernetes: thêm flag vào Prometheus Pod khi tự quản lý

Trong một StatefulSet/Deployment do đội vận hành **tự quản lý**:

```yaml
spec:
  template:
    spec:
      containers:
        - name: prometheus
          image: prom/prometheus:YOUR_PINNED_VERSION
          args:
            - --config.file=/etc/prometheus/prometheus.yml
            - --storage.tsdb.path=/prometheus
            - --web.listen-address=0.0.0.0:9090
            - --web.enable-otlp-receiver
          ports:
            - name: web
              containerPort: 9090
```

Đây là **trích đoạn Pod template**, chưa có `volumeMounts`, PVC, readiness/startup probes, securityContext, Service và NetworkPolicy. Đừng apply nguyên đoạn như Kubernetes manifest hoàn chỉnh.

### Service và mạng

Một ClusterIP Service chỉ được phép truy cập bởi Collector namespace có quyền. Ingress/gateway có thể bảo vệ mTLS/JWT/rate limits; **đừng public port 9090** cùng OTLP receiver nếu không có auth.

```text
OTel SDK -> Collector:4317/4318
Collector -> Prometheus ClusterIP:9090/api/v1/otlp/v1/metrics
Grafana -> Prometheus query API:9090/api/v1/query
```

**NetworkPolicy:** cho inbound tới Prometheus từ Pod/namespace Collector cần thiết, outbound từ Collector tới Prometheus Service, và tách quyền query/ingest theo gateway nếu có. Kubernetes Service không tự bật authentication.

## 15. Prometheus Operator CR: trường `enableOTLPReceiver`

Khi dùng **Prometheus Operator với CRD có hỗ trợ**, ví dụ:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: metrics-platform
  namespace: monitoring
spec:
  replicas: 1
  enableOTLPReceiver: true
  serviceAccountName: prometheus-platform
  # Các selectors, storage và resources cần khai báo riêng.
```

Theo Prometheus Operator API reference, `enableOTLPReceiver` yêu cầu Prometheus **>= 2.47.0**. Operator cũng mô tả rằng việc cấu hình `.spec.otlpConfig` **tự động bật endpoint**. Dù vậy, với bài lab lần đầu, đặt `enableOTLPReceiver: true` rõ ràng giúp người đọc phân biệt intent **bật ingress** với policy **map labels**. [Nguồn 1](https://prometheus-operator.dev/docs/api-reference/api/)

### CR dành cho Prometheus 3.x với OTLP labels

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: metrics-platform
  namespace: monitoring
spec:
  replicas: 1
  enableOTLPReceiver: true
  otlpConfig:
    promoteResourceAttributes:
      - service.name
      - service.namespace
      - k8s.cluster.name
    translationStrategy: UnderscoreEscapingWithSuffixes
    keepIdentifyingResourceAttributes: true
```

**Quan trọng:** `otlpConfig` là **camelCase theo CRD**, còn Prometheus YAML gốc dùng `otlp: promote_resource_attributes` kiểu **snake_case**. Không copy `otlpConfig` vào `prometheus.yml` hoặc `otlp:` vào `spec`. Tùy chọn `keepIdentifyingResourceAttributes` cần Prometheus >=3.1; `translationStrategy` cần >=3.0 theo Operator matrix.

### Kiểm tra version và reconcile

```bash
# Đọc schema CRD theo đúng cluster được phép.
kubectl explain prometheus.spec.enableOTLPReceiver
kubectl explain prometheus.spec.otlpConfig

# Đọc CR cụ thể, không sửa cluster:
kubectl -n monitoring get prometheus metrics-platform -o yaml
```

Operator reconcile ra StatefulSet/flags. Nếu CR có field nhưng Pod/image version cũ không hỗ trợ, có thể không startup đúng. **Kiểm process flags/Pod logs và runtime route**, không dựa duy nhất vào việc Kubernetes API chấp nhận CR.

## 16. Helm: giá trị chart khác Prometheus YAML

Ví dụ với **kube-prometheus-stack** nếu chart version đang dùng exposes `prometheus.prometheusSpec.enableOTLPReceiver`:

```yaml
# Trích values.yaml theo chart-specific contract.
prometheus:
  prometheusSpec:
    enableOTLPReceiver: true
    otlpConfig:
      promoteResourceAttributes:
        - service.name
        - k8s.cluster.name
```

Với chart `prometheus-community/prometheus` (không phải kube-prometheus-stack), values thường có một `server.extraArgs` và `server.otlp` tương ứng **theo chart release cụ thể**. Không dùng `prometheusSpec` ở mọi chart.

**Quy trình an toàn:**

1. Kiểm chart **name, repository, version** và Operator compatibility.
2. Đọc `helm show values <chart> --version <version>`.
3. Dùng `helm template` kiểm xem kết quả là `Prometheus.spec.enableOTLPReceiver` hay `containers.args` đúng.
4. Kiểm generated Service/Ingress/NetworkPolicy; bật receiver không tự mở hoặc bảo vệ route.
5. Canary trong cluster lab; rollback theo GitOps/Helm source-of-truth.

Không sửa StatefulSet do Operator quản lý bằng tay rồi kỳ vọng thay đổi tồn tại sau reconcile.

## 17. Vì sao `otlp:` trong YAML không tự mở HTTP route?

`prometheus.yml` gồm nhiều nhóm cấu hình có mục đích khác nhau:

```yaml
# Thể hiện ý đồ xử lý OTLP đã nhận — KHÔNG tự mở cổng.
otlp:
  promote_resource_attributes:
    - service.name
    - k8s.cluster.name
```

`--web.enable-otlp-receiver` là lựa chọn **ở startup** quyết định có route OTLP hay không.

### Trường hợp dễ bị nhầm với Operator

Operator API nói `.spec.otlpConfig` có thể tự bật receiver, vì **Operator là controller sinh flags** từ CR. Đây là **hành vi của Operator**, không phải khi Prometheus binary trực tiếp đọc `otlp:`. Phải tách đúng ngữ cảnh: binary, Helm chart và Operator không cùng schema.

## 18. Bật receiver có đồng nghĩa chấp nhận mọi OTLP signal?

Không. Một vài URL cần phân biệt:

| URL | Chức năng | Dữ liệu |
| --- | --- | --- |
| `/api/v1/otlp/v1/metrics` | Native OTLP/HTTP receiver | **Metrics** |
| `/api/v1/otlp/v1/traces` | Không phải native Prometheus traces API | **Không gửi ở đây** |
| `/api/v1/otlp/v1/logs` | Không phải native Prometheus logs API | **Không gửi ở đây** |
| `/api/v1/write` | Prometheus Remote Write receiver | Prometheus Remote Write payload |
| `/metrics` | Prometheus exposition/self-scrape | Text/OpenMetrics/Prometheus metrics |
| `/api/v1/query` | PromQL query HTTP API | JSON query response |

Nếu ứng dụng đang instrument cả traces, logs và metrics qua một SDK, hãy **route signals**:

```text
metrics -> Prometheus OTLP HTTP receiver hoặc metrics backend
traces  -> trace backend/collector (ví dụ Tempo/Jaeger)
logs    -> log backend/collector
```

**Không** gửi cả ba sang Prometheus web endpoint vì “nó có chữ OTLP”. Collector được thiết kế để route từng signal tới backend đúng.

## 19. Từ OTLP Resource attributes đến labels: mặc định không promote tất cả

Một OTLP Resource có thể mô tả:

```text
service.name=orders
service.namespace=checkout
service.instance.id=f92d-example
k8s.cluster.name=prod-hcm
k8s.namespace.name=apps
k8s.pod.name=orders-7d9b4b-mnp12
deployment.environment.name=production
cloud.region=ap-southeast-1
```

Đây là **ví dụ giả định**; giá trị `cloud.region` không được suy là môi trường thực của người học.

Trong Prometheus, một series được định danh bởi `__name__` và toàn bộ metric labels. Mặc định Prometheus **không promote mọi resource attributes thành labels trên từng metric**. Thay vào đó nó có cơ chế `job`/`instance` và một info metric `target_info` để giữ resource metadata.

### Vì sao không nên promote tất cả?

- Các attributes như Pod UID, container ID, build SHA, request ID thay đổi thường xuyên.
- Mỗi label mới có thể nhân tổ hợp series, tăng TSDB head/WAL và query cost.
- Attributes không được kiểm soát có thể chứa tenant identifiers hoặc metadata không phù hợp để expose.
- Mỗi thay đổi giá trị label làm series identity đổi, gây churn/đứt đường Grafana.

**Chiến lược mặc định:** chỉ promote một tập **được định nghĩa trong metric contract**, dựa trên câu hỏi cần trả lời, query patterns và ngân sách cardinality.

## 20. `target_info` và mapping `job`/`instance`

Theo Prometheus OTLP guide, nếu resource chứa `service.name` và/hoặc `service.instance.id`, Prometheus có thể tạo series thông tin `target_info`:

```text
target_info{
  job="checkout/orders",
  instance="f92d-example",
  k8s_cluster_name="prod-hcm",
  k8s_namespace_name="apps"
} 1
```

Quy tắc đáng nhớ:

- `job` lấy từ `service.name`; nếu có `service.namespace` thì dạng `namespace/name`.
- `instance` lấy từ `service.instance.id`.
- Resource attributes khác (không được promote) có thể xuất hiện ở `target_info`.
- Ba resource attrs định danh `service.name`, `service.namespace`, `service.instance.id` được chuyển thành `job`/`instance` và **không nhất thiết** còn là labels trực tiếp trên `target_info` mặc định.
- Nếu resource thiếu cả `service.name` và `service.instance.id`, **không có `target_info` tương ứng** theo tài liệu.

Tên resource attribute kiểu dấu chấm như `k8s.cluster.name` thường được normalize thành `k8s_cluster_name` theo strategy mặc định. [Nguồn 1](https://prometheus.io/docs/guides/opentelemetry/)

### Giữ identifying attributes trên info metric khi cần

Trên phiên bản hỗ trợ:

```yaml
otlp:
  keep_identifying_resource_attributes: true
```

Như vậy `target_info` cũng có thể chứa các labels `service_name`, `service_namespace`, `service_instance_id` ngoài `job`/`instance`. **Đừng coi đây là cách bật OTLP receiver**; nó chỉ ảnh hưởng identity metadata.

## 21. Query resource attributes qua `target_info`

Ví dụ metrics application đã được OTLP receiver map thành `http_server_request_duration_seconds_count` (tên phụ thuộc conversion, phải xác minh):

```promql
# Metric series và info metric có cùng job/instance.
rate(http_server_request_duration_seconds_count[5m])
* on (job, instance) group_left (k8s_cluster_name)
target_info
```

Ý nghĩa: lấy `k8s_cluster_name` từ `target_info` ghép vào series. **Chỉ đúng khi `job`/`instance` được xác định nhất quán** và `target_info` không có nhiều series trùng identifying labels tại cùng evaluation time.

### Hạn chế của phép join

Khi resource metadata thay đổi mà series `target_info` cũ còn nằm trong lookback, PromQL có thể báo **many-to-many matching** hoặc “multiple matches”. Không xóa labels/mặc định drop tạm để che lỗi. Cần kiểm identity/staleness và khả năng dùng function `info`.

### Function `info` khi đã bật experimental

Trong những phiên bản hỗ trợ:

```promql
info(
  rate(http_server_request_duration_seconds_count[5m]),
  {k8s_cluster_name=~".+"}
)
```

Hàm `info` thuộc **PromQL experimental functions** tại các phiên bản liên quan, cần `--enable-feature=promql-experimental-functions`. Nó **không phải** yêu cầu để nhận OTLP metrics; có thể dùng join thông thường nếu không bật. [Nguồn 1](https://prometheus.io/docs/guides/opentelemetry/)

## 22. Naming: OTLP có dấu chấm, Prometheus có quy ước suffix

Một metric OTel đặt tên `http.server.request.duration` với unit `s` hoặc `ms` có thể được map thành tên Prometheus có `_seconds` (nếu chuyển đổi unit hợp lệ), histogram classic có `_bucket`, `_sum`, `_count`.

Không đoán tên từ exporter:

```promql
# Xem những series tên tương ứng sau khi ingest.
{__name__=~"http_server_request_duration.*"}
```

**Sự tồn tại chính xác của metric phụ thuộc OTel semantic conventions version, unit, metric type, histogram conversion và translation strategy.** Đừng viết alert vào `http_server_request_duration_seconds_bucket` khi thực tế receiver đang lưu native histogram samples hoặc tên có UTF-8 dấu chấm.

### Suffixes không chỉ mang tính thẩm mỹ

- `_total` thường biểu thị Counter kiểu Prometheus.
- `_seconds` thể hiện unit time sau chuẩn hóa.
- `_bucket`/`_sum`/`_count` thể hiện classic histogram.
- Bỏ suffix có thể khiến hai OTel metrics cùng tên nhưng khác unit/type **va chạm series**.

Vì vậy phải có naming contract cho PromQL, recording rules, dashboard và alerts **trước khi đổi translation strategy trên production**.

## 23. `translation_strategy`: các lựa chọn theo Prometheus 3.x

Prometheus hiện hành mô tả bốn chiến lược:

| Strategy | Tên metric/label | Suffix unit/type | Rủi ro |
| --- | --- | --- | --- |
| `UnderscoreEscapingWithSuffixes` | Escaping ký tự không tương thích thành underscore | **Có** | An toàn tương thích hơn; tên PromQL khác OTel |
| `UnderscoreEscapingWithoutSuffixes` | Escaping tương tự | **Không** | Collision khi metrics khác unit/type |
| `NoUTF8EscapingWithSuffixes` | Giữ ký tự đặc biệt/dots theo UTF-8 support | **Có** | Phải bảo đảm client/dashboard hiểu tên UTF-8 |
| `NoTranslation` | Giữ nguyên tên OTLP | **Không** | **Experimental**, nguy cơ collision/UX khó trong PromQL |

Mặc định **`UnderscoreEscapingWithSuffixes`**, kể cả khi Prometheus 3.x lưu được metric/label names UTF-8. [Nguồn 1](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)

### Ví dụ Prometheus 3.x — vẫn dùng tên Prometheus truyền thống

```yaml
otlp:
  translation_strategy: UnderscoreEscapingWithSuffixes
  promote_resource_attributes:
    - service.name
    - k8s.cluster.name
```

### Ví dụ chỉ khi toàn bộ tooling hỗ trợ UTF-8

```yaml
otlp:
  translation_strategy: NoUTF8EscapingWithSuffixes
```

**Không đổi strategy trên production chỉ để thấy dấu chấm trong metric names.** Một thay đổi translator có thể tạo **series name mới**: recording rules, alerts, Grafana dashboards và dedup logic cũ sẽ bị ảnh hưởng. Thực hiện canary/dual-query migration theo source-of-truth.

## 24. Vì sao `NoTranslation` có thể gây collision?

Giả sử ứng dụng OTel có hai instruments:

```text
Name: cache.lookup.duration
Unit: ms
Type: histogram

Name: cache.lookup.duration
Unit: s
Type: histogram
```

Nếu translator **không thêm suffix hoặc không phân biệt unit/type**, hai dòng metrics có thể map về cùng `__name__` và labelset, tạo samples trùng/timestamp out-of-order hoặc dữ liệu bị trộn mà PromQL không biết unit nào.

### Một rủi ro khác: downstream tools

Một số tooling cũ giả định metric name chỉ gồm `[a-zA-Z_:][a-zA-Z0-9_:]*`. Prometheus 3.x hỗ trợ UTF-8 rộng hơn, nhưng các rules/dashboards/query parsers và receiver downstream khác có thể không dùng escape đúng.

**Quy trình:** export một bộ metrics đại diện (Counter, Gauge, Histogram có unit), kiểm tên/labels sau ingest, compare PromQL và recording rules, sau đó mới điều chỉnh translation.

## 25. `promote_resource_attributes`: chọn labels có giá trị truy vấn

Ví dụ Prometheus 3.x:

```yaml
otlp:
  promote_resource_attributes:
    - service.name
    - service.namespace
    - k8s.cluster.name
    - k8s.namespace.name
    - deployment.environment.name
```

Các tên OTel resource attribute sẽ được map sang Prometheus labels theo translation strategy, thường như `service_name`, `k8s_cluster_name`, `k8s_namespace_name` và `deployment_environment_name`.

### Khi nào nên promote?

Promote khi team cần:

- Query bằng `{k8s_cluster_name="prod-hcm"}` mà không join `target_info`.
- Group service/namespace trong dashboards/Grafana.
- Route alerts theo cluster/environment có labels ổn định.

Không promote khi thuộc tính có số lượng giá trị rất lớn, thay liên tục hoặc chứa dữ liệu nhạy cảm không cần cho metrics.

### Định lượng cardinality trước khi bật

```text
100 metric name families
× 20 services
× 3 environments
× 6 pods/service
= 36.000 tổ hợp có thể xảy ra (giả định)
```

Nếu thêm `request_id` với 100.000 giá trị khác nhau **cho mỗi tổ hợp**, số tổ hợp lý thuyết có thể lên tới hàng tỷ — vượt xa TSDB budget. Trong thực tế không phải mọi Cartesian combination tồn tại; dùng formula để **đánh giá rủi ro**, rồi đo `prometheus_tsdb_head_series`/ingest rate trên canary.

## 26. `promote_all_resource_attributes` là lựa chọn rủi ro

Ở các bản Prometheus mới hỗ trợ (theo Operator compatibility **>=3.5**):

```yaml
otlp:
  promote_all_resource_attributes: true
  ignore_resource_attributes:
    - service.instance.id
    - k8s.pod.uid
    - process.command_line
```

**Chỉ là ví dụ để giải thích option, không phải khuyến nghị production.** Thuộc tính `service.instance.id` vẫn liên quan `instance` từ resource identity; ignore promotion không có nghĩa xóa mọi identity trong hệ thống.

### Hai quy tắc schema

1. `promote_all_resource_attributes: true` **không dùng đồng thời** `promote_resource_attributes`.
2. `ignore_resource_attributes` chỉ dùng khi promote-all bật.

Kể cả có ignore list, một attribute mới do ứng dụng thêm vào cũng có thể ngay lập tức xuất hiện thành label trên **mọi metric series**, gây churn không dự báo. **Ưu tiên allowlist `promote_resource_attributes`**.

## 27. OTLP scope metadata và rủi ro thêm nhãn

OTel metrics còn có **Instrumentation Scope**: tên thư viện instrument, version, schema URL và scope attributes. Trong phiên bản mới:

```yaml
otlp:
  promote_scope_metadata: true
```

Theo Operator matrix, field này cần Prometheus **>=3.6**. Nó làm scope metadata tham gia nhận dạng series bằng labels; tốt nếu cần phân biệt metrics phát từ nhiều instrumentation libraries, nhưng có thể làm **series cardinality tăng**, đặc biệt khi version/schema thay đổi.

Không cần bật field này chỉ để SDK có thể gửi metrics. Bật riêng sau khi đã có cách kiểm tra labels và chấp nhận số series tăng thêm.

## 28. OTLP Cumulative và Delta temporality: khác nhau về đại lượng

OTLP Metrics có thể phát:

- **Cumulative temporality:** mỗi điểm Counter mang tổng từ thời điểm bắt đầu instrument; tương thích tư duy Prometheus Counter.
- **Delta temporality:** mỗi điểm báo **lượng phát sinh trong một khoảng**; sender có thể reset interval theo export cycle.

Ví dụ minh họa:

| Khoảng | Delta requests | Cumulative requests |
| --- | ---: | ---: |
| 00–15s | 10 | 10 |
| 15–30s | 20 | 30 |
| 30–45s | 15 | 45 |

Nếu coi các delta values `10,20,15` là Counter cumulative, `rate` sẽ hiểu sai số tăng và có thể nhìn thấy “Counter reset” giả.

### Phương án tương thích

1. Ưu tiên **SDK/exporter cumulative** nếu pipeline yêu cầu Prometheus metrics.
2. Nếu nguồn chỉ có delta, chọn Collector processor/chức năng convert theo version có hỗ trợ, hoặc bật native Prometheus conversion **khi phiên bản >=3.2 và đã test**.
3. Validate reset/start timestamps, Collector restart và out-of-order batches; delta-to-cumulative cần **stateful conversion**, không tự bảo vệ vô hạn qua restart hoặc load balancing.

## 29. Delta-to-cumulative trong Prometheus 3.2+

Prometheus HTTP API reference mô tả khả năng tích hợp conversion từ OTel Delta sang Cumulative, bật bằng:

```bash
prometheus \
  --config.file=./prometheus.yml \
  --web.enable-otlp-receiver \
  --enable-feature=otlp-deltatocumulative
```

**Trạng thái: experimental** theo tài liệu; không bật như một “fix all” mọi ingestion issues. Nếu Prometheus trước 3.2 không nhận ra flag, không cố thêm YAML option tự đặt tên để thay thế.

### Rủi ro stateful conversion

- Nếu nhiều Collector replicas gửi delta cho cùng series từ những đường khác nhau, converter có thể nhận intervals lệch hoặc duplicate.
- Restart Prometheus/Collector làm state/StartTime và cumulative continuity có thể thay đổi.
- Deltas đến muộn, thứ tự đảo hoặc trùng có thể làm cumulative sai dù HTTP requests thành công.
- Một data pipeline hỗn hợp **cumulative + delta** không thể xử lý bằng cùng một giả định đơn giản.

**Benchmark trong staging** so generated Counter với ground-truth request count, kiểm cả Collector restart và Prometheus failover. Không lấy một rate chart trông hợp lý làm bằng chứng đếm chính xác.

## 30. Out-of-order samples và `storage.tsdb.out_of_order_time_window`

OTLP ingestion là **push**, có batching, retries, load balancing và nhiều collectors. Các data points cùng một labelset có thể **không đến theo timestamp tăng dần**.

Ví dụ:

```text
Request A (chậm) chứa sample @12:00:00
Request B (nhanh) chứa sample @12:00:15

Receiver ingest B trước, rồi A:
  sample @12:00:00 có timestamp cũ hơn sample đã ingest.
```

Prometheus có tùy chọn TSDB cho phép out-of-order trong cửa sổ:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
```

Đây là **ví dụ trong tài liệu chính thức**, không phải mặc định cần bật với mọi traffic. [Nguồn 1](https://prometheus.io/docs/guides/opentelemetry/)

### Vì sao không tự đặt 30m trên tất cả clusters?

- Cửa sổ rộng làm tăng complexity/memory/disk khi Prometheus phải xử lý out-of-order samples.
- Nó **không sửa** duplicate labelset do nhiều writers cùng series, sai start timestamps hoặc metrics đã ở ngoài retention window.
- Nó không bảo đảm mọi sample đủ cũ sẽ được chấp nhận.
- Nếu retry order sai do kiến trúc, nên sửa routing, aggregation hoặc queue policy trước.

**Đừng coi bật OOO window là bước đầu tiên** khi có error logs. Xác minh timestamps, labels và số senders trước, rồi chỉ cấu hình window theo delay distribution đã đo.

## 31. Histogram OTLP: explicit buckets và exponential histograms

OpenTelemetry có histogram metrics (explicit bucket hoặc exponential) và Sum/Gauge data points. Prometheus có classic histogram time series và native histogram samples.

| Dạng nguồn | Có thể được biểu diễn thế nào | Kiểm tra |
| --- | --- | --- |
| OTLP explicit buckets | Classic histogram buckets/sum/count theo translator | Query `_bucket`/`_sum`/`_count` |
| OTLP exponential histogram | Native histogram khi receiver/version hỗ trợ | Query native histogram sample và `histogram_count` |
| OTLP explicit buckets → NHCB | Tùy option `convert_histograms_to_nhcb` mới | Kiểm encoding, schema/compatibility |
| Counter/Gauge | Float time series sau chuyển đổi | Kiểm type/suffix/labels |

**Không coi mọi histogram OTLP đều ra series classic `_bucket`**. Native histograms có representation khác và dashboard/query sử dụng chức năng phù hợp. Đặc biệt, một receiver/backend downstream có thể chưa đọc được native histograms dù Prometheus local lưu được.

## 32. `convert_histograms_to_nhcb` trên phiên bản có hỗ trợ

Prometheus 3.x hiện có:

```yaml
otlp:
  convert_histograms_to_nhcb: true
```

Theo Operator compatibility, cần **Prometheus >=3.4**. Nó cho phép chuyển OTLP explicit bucket histograms thành native histograms với custom buckets, khi phù hợp. [Nguồn 1](https://prometheus-operator.dev/docs/api-reference/api/)

**Hãy kiểm tra:**

- Receiver version và PromQL features native histogram tương thích.
- Metric family output còn `_bucket` hay chuyển sang native sample, vì dashboards có thể phải sửa.
- Chi phí payload/TSDB và remote write backend có hỗ trợ histogram type.
- Counter vs Gauge histogram semantics và bucket boundaries.
- Queries như `histogram_quantile(0.95, ...)` được viết theo đúng representation.

Không bật để “tăng độ chính xác” mà không benchmark; conversion thay đổi data representation, không tạo thêm observations hoặc xóa errors của instrumentation gốc.

## 33. Exemplars và trace linkage: không phải ingest traces

Một exemplar có thể liên kết một metric observation với trace/span identifiers. Khi OTLP metrics mang exemplars và receiver/TSDB có hỗ trợ:

- Prometheus có thể lưu exemplars theo chính sách phiên bản.
- Grafana có thể hiển thị links tới trace backend **nếu cấu hình đúng data source và trace-id mappings**.
- Prometheus **không trở thành trace storage** chỉ vì exemplar chứa trace id.

### Kiểm tra môi trường

1. SDK thực sự xuất exemplars trong OTLP Metrics data points.
2. Collector/exporter không drop exemplars trong quá trình chuyển đổi.
3. Prometheus version/flags/storage có khả năng ingest và query exemplars.
4. Trace id hợp lệ và người dùng có quyền truy cập trace backend.
5. Không đưa user secrets/PII vào exemplar labels hoặc resource attributes.

**Không suy “không thấy exemplar trong Grafana” nghĩa OTLP metrics bị từ chối toàn bộ.** Data points chính có thể đã được ingest; cần kiểm response/logs và query riêng từng signal.

## 34. `up` không được tự sinh cho một OTLP push source

Trong scrape pipeline, Prometheus tạo `up{job=...,instance=...}` cho **mỗi scrape target**. Với OTLP push qua HTTP:

```text
OTLP client ---> POST /api/v1/otlp/v1/metrics
```

Không có một scrape target tương ứng bắt buộc để Prometheus tự sinh `up` cho ứng dụng OTel. Vì vậy:

```promql
up{job="orders-lab"}
```

có thể **rỗng hoàn toàn** dù Prometheus đã nhận OTel metrics tốt. Đây là khác biệt về **cơ chế thu thập**, không tự chứng minh app down.

### Thay bằng chỉ số freshness thật

Cho ứng dụng phát một gauge heartbeat ổn định (ví dụ `otel_application_heartbeat` do đội chủ động instrument), kiểm:

```promql
time() - timestamp(otel_application_heartbeat{job="orders-lab"})
```

Tên metric chỉ minh họa; cần xác minh chính xác sau name translation. Chỉ số heartbeat **không thay thế** monitor độc lập của Collector, ứng dụng hoặc endpoint health.

## 35. Bảo mật ingestion: OTLP push có thể làm đầy TSDB

Khi một endpoint nhận metrics được expose, một client có thể push hàng nghìn tên metric và labels không kiểm soát. Prometheus lưu time series theo `__name__` và tập labels, nên rủi ro không chỉ là CPU HTTP request mà còn:

- Tăng đột biến `prometheus_tsdb_head_series`, WAL và PVC.
- Thêm dữ liệu giả mạo vào alerts/SLO nếu sender không được xác thực.
- Dùng labels chứa thông tin nội bộ/PII được query qua Grafana.
- Ghi samples quá cũ, trùng timestamp hoặc out of order làm TSDB reject.
- Làm cạnh tranh I/O với các scrape jobs, recording/alerting rules quan trọng.

### Phòng vệ theo nhiều lớp

1. Bật receiver chỉ khi có **use case đã phê duyệt**, không bật “cho tiện”.
2. Đặt Prometheus dưới **private network**, không expose OTLP route public.
3. Dùng **TLS/mTLS**, authentication và authorization tại proxy/gateway hoặc Prometheus web config phù hợp.
4. Áp **allowlist senders/tenants**, IP/network policy/rate limits và body limits ở gateway.
5. Lọc resource/metric attributes rủi ro ngay tại SDK/Collector.
6. Đặt RAM/CPU/PVC budgets và monitor ingest/series churn/HTTP errors.
7. Khi cần multi-tenant ingest mạnh, cân nhắc **backend được thiết kế cho workload multi-tenant push** thay vì một Prometheus server chung.

**Không coi `service.name` hoặc nhãn `tenant` là lớp phân quyền.** Client có thể tự chọn giá trị resource attribute; tenant isolation phải thực hiện ở auth gateway/backend.

## 36. Prometheus web config, reverse proxy và đường nhận metrics

Prometheus web có thể được cấu hình HTTPS/basic authentication thông qua `--web.config.file` theo tài liệu; trong Kubernetes còn có Ingress/Gateway/API proxy.

### Ví dụ route an toàn về mặt kiến trúc

```mermaid
flowchart LR
    COL["OTel Collector<br/>mTLS client"] --> GW["Ingress / Gateway<br/>AuthN/AuthZ + rate limit"]
    GW -->|"Private HTTP(s) tới /api/v1/otlp/v1/metrics"| P["Prometheus server"]
    P --> T["TSDB"]
    Q["Grafana users"] --> AQ["Query gateway riêng"] --> P
```

**Không dùng cùng token không hạn chế cho ingest và query/admin** khi platform có thể phân quyền tách rời. Prometheus web config có khả năng khác gateway policy; lựa chọn phụ thuộc yêu cầu mTLS, OIDC, quotas và observability stack.

### Secret management

Không commit `Authorization: Bearer <token>` trong ConfigMap, source code hoặc Markdown lesson chạy production. Dùng Kubernetes Secrets/secret manager, cấu hình exporter headers/credentials qua môi trường hoặc file được cấp quyền. Không in token trong `curl -v`/HTTP traces gửi vào ticket.

### Lab

Ở máy localhost, có thể bind Prometheus `127.0.0.1:9090`. Trong Kubernetes, bind `0.0.0.0:9090` để Service có thể tới, **nhưng NetworkPolicy/Gateway phải giới hạn** ai được vào. Không đánh đồng bind loopback với một phương án production remote access.

## 37. Bảo vệ data correctness: client identity, duplicate và HA

Hai SDK instances có cùng:

```text
service.name=orders
service.instance.id=same-id
metric=orders_processed_total
attributes={status="ok"}
```

có thể tạo cùng series identity trong Prometheus. Nếu cả hai push độc lập, các timestamps/values có thể **va chạm** hoặc gây out-of-order; đây không phải một phép “sum across instances”.

### Cấu hình OTel Resource đúng ý

- `service.name`: một tên logic ổn định cho dịch vụ.
- `service.namespace`: phân biệt nhóm dịch vụ khi có.
- `service.instance.id`: **duy nhất** cho từng instance đang chạy; phù hợp lifecycle khi instance restart.
- `k8s.cluster.name`, `k8s.namespace.name`: cần chuẩn hóa với các nguồn scrape khác nếu query chung.

Nếu Collector HA replicas nhận cùng data, cần route/shard ownership hoặc backend-aware dedup strategy. **Đừng chỉ nhân đôi Collector replicas rồi coi là HA ingest chuẩn xác**.

### Temporal identity

OTLP Sum có `start_time_unix_nano`, `time_unix_nano`; Counter resets/Collector restarts cần diễn giải theo temporality. Đừng sửa bằng cách gán mỗi request một `instance` mới: việc đó tạo series churn và che trách nhiệm lifecycle.

## 38. Khi vừa scrape vừa push cùng metrics

Một ứng dụng có thể expose `/metrics` (Prometheus client) **và** OTel SDK push phiên bản tương tự qua Collector:

```text
App -> /metrics -> Prometheus scrape
App -> OTLP -> Collector -> Prometheus receiver
```

Nếu cả hai đường ghi vào **cùng Prometheus TSDB**:

- Cùng tên metric/labelset có thể tạo **duplicate/out-of-order**.
- Khác labels có thể tạo **hai series riêng**, dashboards `sum` double count.
- Metric naming và histogram representation của hai đường có thể **khác**, gây gap hoặc dashboard không thống nhất.

### Quyết định rõ source of truth

| Chọn | Điều kiện |
| --- | --- |
| **Scrape only** | Ứng dụng/exporter có endpoint Prometheus tốt, SD/PromQL hiện hữu |
| **OTLP/HTTP only** | Cần OTel native metric pipeline, Prometheus receiver được kiểm soát và throughput nhỏ/phù hợp |
| **Hai đường nhưng partition** | Metrics/scope/tenants được phân vùng rõ, không nhập trùng |
| **Collector → Remote Write backend** | Cần push quy mô lớn qua backend có khả năng ingest/tenancy, không ép Prometheus single-node |

**Không bật OTLP receiver chỉ để chuyển mọi target scrape sang push**. Tài liệu Prometheus HTTP API cảnh báo OTLP push receiver không được xem là cách hiệu quả thay thế scrape toàn phần.

## 39. OTLP Collector vs `prometheus_remote_write` exporter

Cùng một OTel Collector có hai kiểu gửi vào hệ sinh thái Prometheus:

**A — Gửi OTLP vào Prometheus native receiver:**

```yaml
exporters:
  otlp_http/prometheus:
    endpoint: http://prometheus:9090/api/v1/otlp
```

**B — Chuyển sang Prometheus Remote Write:**

```yaml
# SƠ ĐỒ tên component tùy Collector distribution/version.
exporters:
  prometheus_remote_write/backend:
    http:
      endpoint: https://remote-write.example.invalid/api/v1/push
```

**Không coi hai đoạn có thể đổi URL cho nhau.** Kiểu B cần exporter/prometheus-remote-write có trong Collector distribution và receiver/backend tương thích Remote Write; schema gần đây có thể dùng `http.endpoint`, bản cũ dùng `endpoint`. Có các giới hạn về temporality, histogram và metadata khi chuyển từ OTel sang Remote Write, phải theo đúng exporter release notes.

### Khi nào chọn cái nào?

- Nếu muốn dùng **Prometheus 2.47+ đơn lẻ** nhận một lượng OTel metrics giới hạn và query local: A có thể phù hợp.
- Nếu đang vận hành **backend long-term** hỗ trợ Remote Write và cần scale tenants/ingest: B có thể phù hợp, sau khi benchmark.
- Nếu cần thu thập target Prometheus exposition từ OTel Collector, dùng **Prometheus receiver/exporter phù hợp**, không phải native OTLP receiver Prometheus.

## 40. Timeout, batching, retry và HTTP status khi gửi OTLP

| Dấu hiệu | Có thể do | Hướng xử lý |
| --- | --- | --- |
| TCP connect refused | Sai host/port, Service không lắng nghe | Kiểm Prometheus listen address, Service endpoints |
| `404 Not Found` | Route sai, receiver chưa bật, reverse proxy rewrite | Kiểm `--web.enable-otlp-receiver` và URL |
| `405 Method Not Allowed` | Dùng GET thay POST hoặc proxy policy | Dùng exporter OTLP/HTTP thật |
| `400 Bad Request` | Payload protobuf/content type sai, temporality/schema invalid | Xem logs và payload contract |
| `401/403` | Auth token/scope/tenant bị từ chối | Sửa credentials/ACL; không tắt auth |
| `413 Payload Too Large` | Body vượt gateway/receiver limit | Giảm batch/payload, đánh giá histogram size |
| `415 Unsupported Media Type` | Content-Type/encoding sai | Cấu hình `http/protobuf` phù hợp |
| `429 Too Many Requests` | Ingest quota/rate limit | Backoff/quota/giảm traffic |
| `5xx` | Receiver quá tải, TSDB disk full hoặc lỗi proxy | Sửa backend/storage, tránh retry storm |
| HTTP 2xx nhưng query rỗng | Nhãn/tên dịch, tenant sai, SDK chưa có sample | Xác minh raw metric selectors/receiver health |

**Bảng là hướng chẩn đoán, không là lời hứa cố định mỗi lỗi luôn trả đúng một code**; middleware và version có thể thay đổi response. Một GET trả 404/405 không chứng minh POST OTLP hợp lệ sẽ fail hay succeed.

### Retry semantics

OTLP exporter có thể retry lỗi tạm thời với exponential backoff; một số lỗi validation là non-retryable. **Không tăng timeout/retries không giới hạn** để che receiver không đủ throughput, vì sẽ làm queues tăng, SDK/Collector memory/disk bị áp lực và dữ liệu có nguy cơ bị drop.

## 41. Chọn kích thước batch và vòng đời queues từ tốc độ ingest

Giả sử Collector nhận `R_in=40.000 metric points/s`, Prometheus OTLP endpoint chỉ xử lý bền vững `R_out=30.000/s`.

\[
R_{\text{backlog}}=\max(0,R_{\text{in}}-R_{\text{out}})
=10{,}000\ \mathrm{points/s}.
\]

Trong 10 phút:

\[
B=10{,}000\times600=6{,}000{,}000\ \mathrm{points}.
\]

**Không giải quyết bằng cách tăng queue RAM 6 triệu items** và tuyên bố không mất data: queue tăng có thể làm Collector OOM; phải scale receiver/backend, giảm series/attributes, hoặc đưa dữ liệu sang pipeline được thiết kế cho độ bền dài hạn.

### Quan hệ batch/retry

- Batch lớn giảm request overhead nhưng tăng body bytes và latency per request.
- Queue lớn hấp thụ spike ngắn nhưng không tăng receiver steady-state capacity.
- Nhiều consumers tăng concurrency nhưng có thể gây **out-of-order** cho cùng series.
- Retry cần giới hạn và phải quan sát failure classification.
- Persistent Collector queue cần cấu hình extension/storage, disk và restore policy riêng.

## 42. Self-metrics: theo dõi Collector lẫn Prometheus receiver

| Phía | Metric ví dụ/nhóm | Mục tiêu |
| --- | --- | --- |
| Collector receiver | `otelcol_receiver_accepted_metric_points` | Có points được Collector chấp nhận? |
| Collector receiver | `otelcol_receiver_refused_metric_points` | Có bị reject ở đầu vào? |
| Collector exporter | `otelcol_exporter_sent_metric_points` | Số points báo đã gửi thành công? |
| Collector exporter | `otelcol_exporter_send_failed_metric_points` | Có lỗi gửi ra backend? |
| Collector exporter queue | `otelcol_exporter_queue_size`, capacity | Queue đang gần trần? |
| Prometheus TSDB | `prometheus_tsdb_head_samples_appended_total` | Ingestion append rate |
| Prometheus TSDB | `prometheus_tsdb_head_series` | Active series/cardinality |
| Prometheus TSDB | `prometheus_tsdb_head_series_created_total` | Series churn |
| Prometheus HTTP | `prometheus_http_requests_total` hoặc tương đương | HTTP status/path khi sender gọi endpoint |
| Kubernetes/host | RSS, CPU, disk free, OOM, PVC usage | Pressure do push ingestion |

**Tất cả metrics là ví dụ:** Collector v0.x → v1.x và Prometheus 2.x → 3.x có thể đổi names/labels. Trước khi dùng query vào dashboard, hãy đọc `/metrics` thực tế, tách label exporter/receiver, route và instance. Đừng kết luận metric rỗng nghĩa bằng 0.

### PromQL theo dõi được nếu version expose

```promql
# Prometheus đã append bao nhiêu samples/s vào head?
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Series count hiện tại.
prometheus_tsdb_head_series

# Mức churn trong 15 phút.
increase(prometheus_tsdb_head_series_created_total[15m])

# Collector xuất OTLP metric points thành công, nếu metrics có sẵn.
rate(otelcol_exporter_sent_metric_points[5m])

# Collector gửi metric points thất bại.
rate(otelcol_exporter_send_failed_metric_points[5m])
```

**Không đòi `rate(prometheus_tsdb_head_samples_appended_total)` phải đúng bằng Collector sent metric points**: có thể có scrape jobs khác, resource metadata `target_info`, histogram samples, Collector filtering và exporter retries.

## 43. Quan sát HTTP route mà không leak token

Prometheus self-metrics có thể expose HTTP handler/status counters. Trong một số version có các labels như `handler`, `code`; **xem thực tế**:

```promql
# Minh họa, chỉ dùng nếu self-metric có đúng các labels.
sum by (code) (
  rate(prometheus_http_requests_total{
    handler=~".*otlp.*"
  }[5m])
)
```

Một số HTTP instrumentation không expose route labels như kỳ vọng; query rỗng có thể do selector quá hẹp, không phải không có HTTP ingestion.

### Cần thêm log/metric từ Gateway

| Telemetry | Vai trò |
| --- | --- |
| Requests by status, path | Phân biệt endpoint bị 404/401/429/500 |
| HTTP request duration p95 | Phát hiện receiver chậm |
| Bytes/request body | Batch/Histogram có vượt limits? |
| Auth failures by client identity | Token/quyền sai, không ghi raw secrets |
| Collector retry/queue | Phát hiện backpressure trước Prometheus |
| Prometheus TSDB appends/series | Xem dữ liệu đã vào storage chưa |
| PromQL sample freshness | Xem dữ liệu được query thực có mới không |

Không dùng **HTTP 2xx đơn lẻ** làm SLO ingestion. Còn cần dữ liệu query đúng tên/labels/time range và không bị duplicate/missing qua nhiều exporters.

## 44. Kiểm tra tên metrics và labels sau ingestion

Sau khi exporter gửi dữ liệu thành công, dùng **PromQL query API read-only**:

```bash
# Read-only API, chạy trên Prometheus lab.
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=target_info'
```

Với metrics service:

```promql
target_info

count by (job, instance) (target_info)

{__name__=~"http_server_request_duration.*"}
```

**Chỉ là selectors minh họa**. Nếu ứng dụng không gửi resource attributes phù hợp thì `target_info` có thể không xuất hiện; nếu OTel semantic metric name khác thì regex này rỗng. Tốt hơn nên có **metric test được instrument trước** với tên đã biết.

### Ví dụ có label

```promql
count by (job, instance, k8s_cluster_name) (
  {__name__=~"orders_.*"}
)
```

Nếu `k8s_cluster_name` không được promote, group by có thể không phân loại đúng cho metric, dù attribute vẫn có ở `target_info`. Cần hiểu promotion/join, không tự tăng bộ lọc metric để che thiếu labels.

## 45. Lab A — Kiểm tra version và capability trước khi bật receiver

**Mục tiêu:** xác minh đúng binary/flags, không cần thay đổi một process production.

### Chuẩn bị

Một Prometheus binary hoặc container image lab; không yêu cầu OTel app/Collector ngay ở bước này.

```bash
# Kiểm tra binary mà bạn dự định triển khai.
prometheus --version
prometheus --help
promtool check config ./prometheus.yml
```

### Checklist diễn giải

1. Version có **>=2.47** không?
2. `--web.enable-otlp-receiver` có trong help của binary thực không?
3. File `prometheus.yml` hợp lệ theo chính phiên bản đó không?
4. Những fields `translation_strategy`, `keep_identifying_resource_attributes` và `promote_all_resource_attributes` có đúng ngưỡng phiên bản đã xác minh?
5. HTTP listener/port được định nghĩa rõ chưa?
6. Có auth/network policy và storage budget chưa?

### Kết quả kỳ vọng

| Trường hợp | Kết luận |
| --- | --- |
| Prometheus 2.46 | Không có native receiver được giới thiệu trong v2.47 |
| Prometheus 2.47 có `--web.enable-otlp-receiver` | Có thể thử OTLP/HTTP metrics, kiểm schema config cũ |
| Prometheus 3.1 có `translation_strategy` | Có thể chọn UTF-8 translation, cần đúng flags/config |
| Prometheus 3.2 có feature `otlp-deltatocumulative` | Có thể **thử nghiệm** Delta conversion |
| Prometheus 3.8 có các field mới | Chỉ bật các field mà binary/config parser thực hỗ trợ |

**Không hiểu “có cờ” là đã bật trong process đang chạy.** Phải kiểm runtime args và endpoint bằng exporter test.

## 46. Lab B — Endpoint base vs full URL không bị nối path sai

**Điều kiện:** Prometheus server lab có OTLP receiver bật, một app OTel SDK phát metric `orders_processed` hoặc metric test tương đương.

### Phương án base

```bash
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:9090/api/v1/otlp
export OTEL_METRICS_EXPORTER=otlp
export OTEL_METRIC_EXPORT_INTERVAL=15000
```

Endpoint kỳ vọng gửi metrics:

```text
http://127.0.0.1:9090/api/v1/otlp/v1/metrics
```

### Phương án per-signal

```bash
export OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://127.0.0.1:9090/api/v1/otlp/v1/metrics
export OTEL_METRICS_EXPORTER=otlp
```

### Đối chiếu

1. Chạy exporter ở một trong hai cấu hình (không cần bật song song cùng metric).
2. Dùng Collector/SDK debug logs **không chứa secrets** để xác minh request URL.
3. Xem Prometheus HTTP handler/TSDB append metrics.
4. Query metric test thực.
5. Thử cấu hình sai `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://.../api/v1/otlp` trên **lab** và ghi khác biệt tùy SDK; đừng copy lời giải từ trang guide mà không xác minh behavior.

**Đáp án chính:** endpoint chung tự nối `/v1/metrics`; endpoint **metrics-specific** dùng nguyên URL theo OTel spec.

## 47. Lab C — Collector nhận gRPC rồi xuất OTLP HTTP

**Mục tiêu:** kết nối SDK dùng gRPC với một Prometheus chỉ có OTLP HTTP.

### Topology

```text
OTel SDK
  --OTLP/gRPC--> Collector:4317
  --OTLP/HTTP--> Prometheus:9090/api/v1/otlp/v1/metrics
  --query-----> Prometheus:9090/api/v1/query
```

### Bước thực hành

1. Chọn Collector binary/OCI image đã kiểm thử; đối chiếu tên component `otlp_http` hay `otlphttp`.
2. Dùng Collector config ở mục 10 trong môi trường lab, sửa hostname/namespace thật.
3. Kiểm receiver gRPC đang lắng nghe 4317 và exporter HTTP gửi tới đúng path.
4. Bảo đảm `service.pipelines.metrics` chứa đúng receiver, processor, exporter.
5. Khởi động test application có OTel SDK sinh metric.
6. Kiểm Collector accepted/sent/failed counters.
7. Query metric và `target_info` ở Prometheus.
8. Ngắt receiver **chỉ trong lab** và quan sát queue/retry/backoff; xác minh không nhầm “không gửi” với “không tạo data”.
9. Khôi phục receiver; kiểm data freshness và missing sample windows.

### Điều gì không cần làm?

Không bật native gRPC trên Prometheus: gRPC chỉ được Collector tiếp nhận. Không cấu hình OTel SDK đẩy traces/logs vào Prometheus metrics route.

## 48. Lab D — Resource promotion so với `target_info`

**Input giả lập:**

```text
service.name=orders
service.namespace=checkout
service.instance.id=instance-a
k8s.cluster.name=lab-hcm
metrics: orders.processed = 10
```

### Cấu hình 1 — không promote `k8s.cluster.name`

Prometheus vẫn có thể tạo `target_info` mang `k8s_cluster_name` nếu resource đủ định danh. Metric app có thể chỉ có `job="checkout/orders"`, `instance="instance-a"` và metric attributes.

Query:

```promql
target_info{job="checkout/orders"}
```

### Cấu hình 2 — promote

```yaml
otlp:
  promote_resource_attributes:
    - k8s.cluster.name
```

Sau config reload/canary và **nhận samples mới**, metric có thể thêm `k8s_cluster_name` trực tiếp, làm tạo **series labelset mới**.

**Bài học:** Attribute promotion không hồi tố sửa labels của samples đã lưu trước. So độ phủ metric và storage/churn trong khoảng trước/sau thay đổi.

## 49. Lab E — Tính tác động cardinality khi promote thêm resource labels

Cho:

```text
Số metric families        = 150
Số services              = 20
Số instances/service     = 6
Số status values/metric  = 3 (giả định)
Tổng series tiềm năng    = 150×20×6×3 = 54.000
```

Nếu thêm một label có **5 giá trị độc lập trên mỗi tổ hợp**:

\[
S_{\mathrm{new}}\approx 54{,}000\times5=270{,}000.
\]

Nếu label có 100 giá trị trên mỗi tổ hợp:

\[
54{,}000\times100=5{,}400{,}000.
\]

**Giải thích:** Đây chỉ là upper-bound theo mô hình Cartesian. Trong thực tế, một Pod cụ thể thường thuộc đúng một cluster/namespace, nên thêm label phụ thuộc lẫn nhau không nhất thiết nhân mọi tổ hợp. Nhưng label request_id có thể làm churn cực lớn; hãy benchmark với thực tế thay vì chỉ tin phép nhân.

### Câu hỏi

Có nên bật `promote_all_resource_attributes` để khỏi quản lý allowlist?

**Đáp án:** Không. Nó khiến thuộc tính mới có thể trở thành nhãn mọi metric và làm TSDB tăng không kiểm soát, đặc biệt trên hệ thống nhiều services.

## 50. Lab F — Temporality: delta không thể đọc như cumulative

Một OTel instrument phát:

```text
15s đầu   delta=20
15s sau   delta=30
15s sau   delta=10
```

### Kết quả đúng khi chuyển cumulative

```text
@15s -> 20
@30s -> 50
@45s -> 60
```

Nếu một Collector replays batch `@30s` **sau khi** `@45s` đã được ingested, bạn còn gặp vấn đề thứ tự; nếu delta bị gửi hai lần thì cumulative có thể double count tùy converter/dedup.

**Bài lab trên giấy** yêu cầu người học tính cumulative tại 45s (**60**) và giải thích tại sao phải dùng đúng semantics, không “rate thẳng” trên raw deltas.

### Trên lab thật

Chỉ thử `--enable-feature=otlp-deltatocumulative` khi Prometheus >=3.2 và có metric delta, sau đó so tổng với nguồn ground truth qua collector restart và batch retries.

## 51. Lab G — Kiểm tra bật receiver qua Prometheus Operator

**Điều kiện:** Operator/CRD và namespace lab đã được cấp quyền, Prometheus image >=2.47.

### Các bước

1. Dùng `kubectl explain prometheus.spec.enableOTLPReceiver` kiểm schema.
2. Đọc CR hiện tại và note version/image.
3. Tạo thay đổi GitOps/staging thêm `enableOTLPReceiver: true`.
4. Nếu cần `otlpConfig`, dùng tên camelCase và fields đúng version.
5. Để Operator reconcile; xác minh Pod args có `--web.enable-otlp-receiver`.
6. Kiểm Pod Ready và Prometheus self-scrape.
7. Kiểm request OTLP/HTTP POST test thành công từ Collector lab.
8. Kiểm query metric và network policy; rollback canary khi bất kỳ error/series churn bất thường.

### Không làm

Không sửa generated StatefulSet trực tiếp và không bật cả `enableOTLPReceiver` trên toàn fleet chỉ để thấy “có endpoint”.

## 52. Lab H — Thiết kế SLO ingestion end-to-end

**Giả định:**

```text
OTel metric export interval  = 15s
Collector batch timeout      = 5s
Network + receiver ingest    = 2s (giả định)
Grafana refresh              = 30s
```

Một **mô hình maximum waiting theo lịch** trong điều kiện **không lỗi**:

\[
L_{\text{display}}\lesssim15+5+2+30=52\ \mathrm{s}.
\]

Nhưng `52s` **không phải hard upper bound hay p95 có bảo đảm**. Batch có thể flush sớm, thời gian export/scheduler và queueing có thể thay đổi, retries/outage gây trễ lâu hơn; Prometheus query lookback có thể còn hiển thị data cũ khi source chết.

### Nghiệm thu

Phát một heartbeat metric có timestamp/source value, kiểm:

```promql
time() - timestamp(otel_application_heartbeat)
```

và theo dõi **series missing**, Collector queue, HTTP 429/5xx, Prometheus appends. Tuổi sample phải được hiểu đúng khi exporter/Collector giữ event/source timestamps hoặc tự gán timestamp khác.

## 53. Runbook A — OTLP endpoint 404 hoặc 405

**Triệu chứng:** SDK/Collector báo `HTTP 404` khi gửi metrics.

### Thứ tự kiểm tra

1. Xác minh Prometheus version **>=2.47** và đúng binary instance.
2. Kiểm process args có `--web.enable-otlp-receiver` chưa.
3. Kiểm `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf`/`OTEL_EXPORTER_OTLP_METRICS_PROTOCOL`, không dùng gRPC.
4. Kiểm **URL thực** (đặc biệt base vs signal-specific).
5. Đường route chính xác: `/api/v1/otlp/v1/metrics`.
6. Có proxy rewrite prefix hai lần hoặc strip `/api/v1/otlp` không?
7. Kiểm Service/Ingress đến đúng Prometheus pod, không trỏ sang Grafana/Thanos Query.
8. Phân biệt **GET test** và exporter thật **POST protobuf**.
9. Sau khi sửa, query metric có mẫu mới, không chỉ thấy HTTP status thay đổi.

**Không khắc phục bằng `--web.enable-remote-write-receiver`**: flag đó mở một receiver/protocol **khác**.

## 54. Runbook B — gRPC connection failure / HTTP 415

**Triệu chứng:** Collector exporter `otlp` (gRPC) gọi Prometheus 9090, TLS handshake hoặc gRPC `UNIMPLEMENTED`.

### Cách sửa

1. Xác định exporter đang dùng `otlp` (gRPC) hay `otlp_http` (HTTP).
2. Nếu Prometheus native receiver, chọn **HTTP/protobuf**.
3. Ở Collector: `exporters.otlp_http/...` với base `http(s)://prometheus:9090/api/v1/otlp` hoặc `metrics_endpoint` đầy đủ.
4. Kiểm HTTP `Content-Type`/encoding; `encoding: proto` theo exporter.
5. Nếu cần gRPC input, để **Collector nhận gRPC 4317** rồi forward HTTP vào Prometheus.
6. Không tắt TLS validation chỉ để qua lỗi handshake; sửa CA/server name.
7. Kiểm receiver 2xx và dữ liệu PromQL.

**Không kết luận port 4317 phải mở ở Prometheus**: 4317 là convention của Collector OTLP/gRPC receiver.

## 55. Runbook C — HTTP 2xx nhưng PromQL không thấy dữ liệu

**Triệu chứng:** Collector `sent_metric_points` tăng; Prometheus vẫn query rỗng.

### Check theo pipeline

1. SDK có instrument metric và thực sự ghi điểm mới chưa?
2. Exporter có đúng **metrics pipeline**, không chỉ traces/logs?
3. Đã chọn đúng Prometheus/tenant/time range (có thể có nhiều instances)?
4. `translation_strategy` đổi tên metric hoặc suffix unit/type không?
5. Resource attributes đã được promote hay chỉ nằm trong `target_info`?
6. Metric có `job`/`instance` nào sau OTLP translation?
7. OTel metric type/temporality có được receiver hỗ trợ trong version này không?
8. Prometheus TSDB có failed append/out-of-order/duplicate errors không?
9. Prometheus retention, lookback và timestamp source có bỏ quá cũ/quá tương lai không?
10. Query raw series với **metric name đã xác minh**, không tự đoán dashboard regex.
11. Có chạm vào một server instance khác qua load balancer vì replica độc lập không?
12. Ghi lại expected count/labels và so ingress acceptance với query reality.

### Phân biệt `target_info`

Nếu `target_info` có data nhưng app metric không có, khả năng còn liên quan instrument, translation, type/temporality hoặc query selector. Nếu app metric có data nhưng `target_info` rỗng, kiểm resource identity `service.name`/`service.instance.id`. Hai loại metric không bắt buộc xuất hiện/biến mất cùng nhau ở mọi workload.

## 56. Runbook D — Out-of-order hoặc duplicate timestamps

**Triệu chứng:** Prometheus logs có thông báo out-of-order/duplicate sample, các metric points mất hoặc series không cập nhật.

### Điều tra

1. Xác định **metric name + toàn bộ labelset** và timestamps xảy ra lỗi.
2. SDK gửi cumulative hay delta? Có hai exporters gửi cùng series?
3. Nhiều Collector replicas có cùng route/shard ownership không?
4. Batches/queues có thể xử lý **không theo thứ tự timestamp**?
5. OTel `service.instance.id` có bị trùng giữa instances?
6. Một ứng dụng đang đồng thời **scrape + OTLP push** cùng metric không?
7. Đồng hồ hệ thống, source timestamps và Collector replay/retry có chính xác?
8. Đã bật `out_of_order_time_window` chưa, và có lý do thực tế để bật?
9. Nếu dùng Delta conversion, có duplicate/late deltas hoặc state reset?
10. Khắc phục đúng nguyên nhân identity/order, rồi kiểm dữ liệu query được và không còn errors.

**Không xóa labels phân biệt replica/instance** để làm collisions “biến mất”. Việc đó có thể biến hai logical streams thành cùng labelset và làm lỗi nặng hơn.

## 57. Runbook E — Tăng cardinality, WAL/TSDB quá tải sau khi bật OTLP

**Triệu chứng:** sau khi bật `promote_all_resource_attributes`, `prometheus_tsdb_head_series`, RSS, disk usage hoặc compaction latency tăng đột biến.

### Phân tích

1. Xem thời điểm rollout `otlp:`/Collector.
2. Lấy growth rate của active series, append rate và storage bytes.
3. So danh sách resource attrs mới giữa hai config.
4. Tìm nhãn biến động (`request_id`, `trace_id`, `pod_uid`, build hash).
5. Đối chiếu labels thực trên các series, không chỉ nhìn count tổng.
6. Rollback promote-all về allowlist có review, tránh filter mất SLI.
7. Đánh giá metric views/SDK attribute filtering/Collector transform trước ingest.
8. Monitor series churn và WAL replay sau rollout/rollback.

### Tại sao không chỉ tăng PVC?

High-cardinality trước tiên có thể làm **TSDB head memory tăng và OOM**; thêm disk không chữa RAM/CPU/query cost. Với mỗi HTTP ingestion batch, TSDB còn phải index labels và tạo series.

## 58. Runbook F — HTTP 429/5xx hoặc receiver chậm

**Triệu chứng:** Collector retry queue tăng, `send_failed_metric_points` tăng, OTLP POST latency cao.

### Xử lý

1. Xem HTTP codes/logs của proxy, ingress và Prometheus receiver.
2. Kiểm Kubernetes Pod RSS/CPU/PVC/compaction, không chỉ network.
3. Đo received points/s, exporter sent/s, queue growth và retries.
4. Xác minh source rate thấp hơn receiver **bền vững**; nếu không, xử lý capacity/traffic.
5. Giảm metric/resource attributes không thiết yếu theo contract.
6. Điều chỉnh batch size/request frequency nếu HTTP overhead/body limit là nguyên nhân.
7. Điều chỉnh max consumers/queue/retry có kiểm soát; nhiều concurrency có thể tăng OOO.
8. Nếu Prometheus single-node không đáp ứng, chuyển sang backend dành cho remote push workload.
9. Khi recovery, kiểm backlog drain và remote query data continuity.

**Không gỡ authentication, disable TLS hoặc tăng mọi batch/shard cùng lúc** để che quota/throttling.

## 59. Runbook G — Đã bật feature trên Operator nhưng endpoint vẫn 404

**Triệu chứng:** `Prometheus.spec.enableOTLPReceiver: true` được API chấp nhận nhưng Collector không gửi được.

### Điều cần đối chiếu

1. CRD Operator hiện có field `enableOTLPReceiver` không?
2. Prometheus image có version >=2.47 không?
3. Generated StatefulSet args đã có `--web.enable-otlp-receiver` chưa?
4. Pod có hoàn tất rollout/restart để nhận CLI flag mới chưa?
5. Service ports/selectors có trỏ tới đúng Pods không?
6. Gateway có rewrite path hoặc strip prefix không?
7. NetworkPolicy có cho Collector → Prometheus HTTP port không?
8. Có một Prometheus instance khác chưa bật receiver đứng sau load balancer không?
9. Có authorization proxy trả 404 để che endpoint không?
10. Chạy test bằng exporter/SDK HTTP/protobuf thật, rồi query metric test.

### Vì sao không sửa StatefulSet bằng tay?

Operator reconcile lại các generated resources, có thể ghi đè. Sửa ở **Prometheus CR hoặc Helm values** và kiểm Operator logs, schema compatibility.

## 60. Runbook H — Metrics có data, nhưng histogram/quantile hoặc Counter sai

### Phân loại

| Dấu hiệu | Câu hỏi |
| --- | --- |
| `rate` âm/giật hoặc trống | Metrics là Delta hay Cumulative? Có đủ hai samples không? |
| Counter reset không rõ | `start_time_unix_nano` đổi, ứng dụng restart, converter state? |
| `_bucket` không có | Receiver đang lưu native histogram? Translation strategy khác? |
| `histogram_quantile` rỗng | Classic bucket labels `le` hay native histogram samples thực? |
| Traces không có link | Exemplar đã được gửi/lưu? Trace backend cấu hình? |
| Sample count chênh với Collector | Processor filter, dropped points, `target_info`, data type mapping? |

### Hướng xử lý

1. Chọn **một metric instrument** và capture type, unit, start/end timestamps.
2. Kiểm OTLP payload semantics ở Collector trước receiver.
3. Kiểm phiên bản Prometheus cùng flags `otlp-deltatocumulative`/`convert_histograms_to_nhcb`.
4. Query series name/labels thực trong Prometheus.
5. So Counter với ground-truth events, histogram buckets/count/sum với test input.
6. Không tự trung bình `p95` từ nhiều services; dùng đúng bucket/native histogram aggregation.
7. Khi thay translation strategy, chuẩn bị migration dashboards/rules và theo dõi series churn.

**Tính đúng số liệu quan trọng hơn đồ thị “có đường”.** Một metric được ingest với tên đúng vẫn có thể sai nếu temporality/aggregation/bucket semantics không nhất quán.

## 61. Alerting cho receiver health: phân biệt HTTP và dữ liệu cuối

Một Prometheus server có thể **tự đánh giá rules** trên data OTLP đã nhận, nhưng nếu chính server bị OOM/disk full thì rules có thể dừng; cần monitor từ **Prometheus độc lập hoặc platform monitoring**.

```yaml
groups:
  - name: otlp-ingest-observability
    interval: 1m
    rules:
      - alert: PrometheusTSDBSeriesGrowthUnexpected
        expr: |
          prometheus_tsdb_head_series > 1000000
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Active TSDB series vượt ngưỡng đã đặt"

      - alert: CollectorOTLPSendFailures
        expr: |
          increase(otelcol_exporter_send_failed_metric_points[10m]) > 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "OTLP Collector exporter có metric points gửi lỗi"
```

**Chỉ là mẫu**: ngưỡng 1 triệu phải tính theo capacity/budget thật, tên self-metrics tùy Collector version, và `send_failed` có thể bao gồm lỗi retry mà chưa phải permanently dropped. Cần thêm policy cho **heartbeat missing**, queue age/capacity, disk/RSS và ingestion success ratio.

### Vì sao self-OTLP metrics qua cùng đường có thể im lặng?

Nếu Collector chỉ xuất **own health metrics** qua đúng đường OTLP đang lỗi, Prometheus sẽ không nhận thêm metrics mới để báo lỗi đúng lúc. Nên có một hệ thống **scrape Collector/receiver độc lập** hoặc Kubernetes/remote monitor không phụ thuộc ingress path đang gặp sự cố.

## 62. Dashboard để nghiệm thu pipeline

| Panel | Nguồn | Giá trị |
| --- | --- | --- |
| SDK export attempts/failures | SDK logs/metrics (nếu có) | SDK đang gửi data? |
| Collector accepted/refused metric points | Collector self-metrics | Receiver nhận đầu vào? |
| Collector exporter sent/failed | Collector self-metrics | Có lỗi sang Prometheus? |
| Collector queue size/capacity | Collector | Backlog/risk |
| HTTP status/p95 latency | Gateway/Prometheus | Path/auth/protocol/overload |
| TSDB append rate | Prometheus | Samples đã append? |
| Active/head series | Prometheus | Cardinality |
| Head series created | Prometheus | Churn do labels |
| Latest sample freshness | PromQL | Query được sample mới không? |
| `target_info` by job/instance | PromQL | Resource identity translation |
| Histogram/Counter correctness | Ground-truth test | Semantics đúng không? |
| PVC/disk/RSS | Kubernetes | Ingest có phá local Prometheus không? |

**Đừng chỉ đặt một panel “OTLP HTTP 2xx” và cho đó là SLO.** Đường đầu-cuối cần kiểm **sender → Collector → receiver → TSDB → PromQL** và hành vi khi có retry/HA.

## 63. Nâng cấp version: những thay đổi cần canary

Ví dụ đội muốn chuyển **2.47.x → 3.x**:

1. Kiểm Prometheus 3.x release notes và TSDB/WAL compatibility/rollback.
2. Chạy `promtool check config` bằng binary đích trước rollout.
3. Ghi naming contract hiện tại, query families, `target_info` và resource attrs.
4. Nếu đổi `translation_strategy`, xác định **series names và labelsets mới**.
5. Nếu bật feature Delta conversion, chọn một metric test đo đúng trước/sau restart.
6. Nếu bật NHCB conversion, kiểm representation histogram và downstream query/backends.
7. Kiểm Prometheus Operator CRD/Helm values field availability.
8. Khi canary qua ingress/load balancer, route test traffic **chỉ tới canary** để tránh khác biệt giữa server 2.x và 3.x.
9. Đo queue/retry/HTTP statuses, TSDB series churn và data gaps.
10. Chuẩn bị rollback strategy hiểu rõ **định dạng dữ liệu mới có thể không tương thích với binary cũ**.

**Không đổi tất cả options cùng một lần**; nếu vừa chuyển binary, translator, scope metadata, promote-all và delta conversion thì rất khó xác định nguyên nhân mất dữ liệu.

## 64. Ra quyết định: dùng native OTLP receiver khi nào?

| Nhu cầu | Native Prometheus OTLP receiver? | Thiết kế phù hợp |
| --- | --- | --- |
| OTel application metrics nhỏ, muốn query trực tiếp Prometheus | **Có thể phù hợp** | OTLP/HTTP + controlled ingress + TSDB budget |
| OTel SDK dùng gRPC | Không trực tiếp | Collector nhận gRPC, chuyển HTTP |
| Traces/logs | Không | Backend traces/logs chuyên biệt |
| Scrape exporters truyền thống | Không cần bật OTLP | `scrape_configs` và SD |
| Push ingest hàng triệu series với multi-tenancy | **Không phải default** | Backend chuyên ingestion/tenancy + Collector |
| Cần remote write từ Collector | Giao thức khác | PRW exporter + compatible receiver |
| Gửi metrics từ nhiều HA collectors | Có điều kiện | Identity, order, dedup, retry design |
| Cần backfill nhiều ngày data lịch sử | Không mặc định | Migration/backfill pipeline riêng |
| Chỉ cần điều chỉnh labels target scrape | Không liên quan trực tiếp | Target/metric relabel cho scrape |
| Cần làm giàu OTel resource attrs | Có | `otlp:` promotion/`target_info` theo version |

**Không có một “Prometheus OTLP mode” bao trùm tất cả.** Có process flag mở route, YAML quy định translation, Collector/SDK quyết định transport và pipeline, còn storage/HA/security vẫn là trách nhiệm vận hành riêng.

## 65. Bài tập kiểm tra kiến thức (30 câu có đáp án)

### Bài 1 — Native OTLP receiver được bổ sung vào Prometheus từ version nào?

**Đáp án:** Prometheus **2.47** theo HTTP API reference. Cần binary cụ thể hỗ trợ `--web.enable-otlp-receiver`.

### Bài 2 — OTLP receiver được bật mặc định?

**Đáp án:** **Không.** Vì Prometheus web API có thể chạy không auth, receiver mặc định tắt; phải bật có chủ đích.

### Bài 3 — Flag bật native OTLP Metrics receiver?

**Đáp án:** `--web.enable-otlp-receiver`. Không nhầm với `--web.enable-remote-write-receiver`.

### Bài 4 — URL OTLP metrics?

**Đáp án:** `/api/v1/otlp/v1/metrics` trên Prometheus web listener, theo HTTP POST.

### Bài 5 — Prometheus native receiver là OTLP/gRPC hay OTLP/HTTP?

**Đáp án:** **OTLP/HTTP Metrics**. Muốn gRPC client, dùng Collector nhận gRPC rồi xuất HTTP.

### Bài 6 — Gửi OTLP logs và traces tới Prometheus?

**Đáp án:** Native OTLP receiver Prometheus chỉ nhận metrics; traces/logs phải đi vào backend phù hợp.

### Bài 7 — Thêm `otlp:` vào `prometheus.yml` có tự mở route?

**Đáp án:** **Không** với binary tự quản lý. `otlp:` quy định translation/resource mapping. Cần CLI flag. Với Operator `spec.otlpConfig` có thể tự sinh flag theo controller contract.

### Bài 8 — Vì sao per-signal endpoint dễ gây 404?

**Đáp án:** Theo OTel spec, `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` được dùng **nguyên trạng**; đặt base `/api/v1/otlp` mà không thêm `/v1/metrics` có thể gửi tới URL sai.

### Bài 9 — Dùng endpoint chung thế nào?

**Đáp án:** `OTEL_EXPORTER_OTLP_ENDPOINT=http://prometheus:9090/api/v1/otlp` cùng `http/protobuf`; SDK tự nối `/v1/metrics` khi không có endpoint riêng.

### Bài 10 — Port 4317 dùng cho gì?

**Đáp án:** Convention của **OTLP/gRPC** thường ở Collector; không phải native Prometheus OTLP/gRPC listener.

### Bài 11 — Port 4318 dùng cho gì?

**Đáp án:** Convention của **OTLP/HTTP** Collector; Prometheus native endpoint trong ví dụ nằm ở web port **9090**.

### Bài 12 — Prometheus 3.x có tự giữ dấu chấm trong metric names OTLP?

**Đáp án:** Không mặc định. `translation_strategy` mặc định thường là `UnderscoreEscapingWithSuffixes` dù 3.x có UTF-8 support.

### Bài 13 — `NoTranslation` có an toàn mặc định?

**Đáp án:** **Không.** Experimental và có nguy cơ name/unit/type collisions, ảnh hưởng PromQL/tooling.

### Bài 14 — `service.namespace` và `service.name` ảnh hưởng `job`?

**Đáp án:** `job` có thể là `<namespace>/<name>`; `instance` lấy từ `service.instance.id`.

### Bài 15 — `target_info` dùng cho gì?

**Đáp án:** Giữ resource metadata OTel không promote thành metric labels; có thể join qua `job`/`instance`.

### Bài 16 — `target_info` luôn tồn tại?

**Đáp án:** Không. Nếu thiếu cả `service.name` và `service.instance.id`, Prometheus không tạo info series tương ứng theo guide.

### Bài 17 — Promote tất cả resource attributes có rủi ro gì?

**Đáp án:** Cardinality/series churn tăng, WAL/TSDB/memory cost, rủi ro lộ metadata và out-of-order từ collisions.

### Bài 18 — `promote_all_resource_attributes` cùng `promote_resource_attributes`?

**Đáp án:** Không được cấu hình đồng thời theo schema hiện hành. Nên dùng allowlist cụ thể.

### Bài 19 — Delta và Cumulative khác nhau thế nào?

**Đáp án:** Delta ghi lượng tăng trong từng khoảng; Cumulative ghi tổng từ start. Prometheus Counter/rate semantics phù hợp Cumulative.

### Bài 20 — Bật Delta conversion trong version nào?

**Đáp án:** Prometheus **3.2+** với `--enable-feature=otlp-deltatocumulative`, **experimental**.

### Bài 21 — Vì sao Delta conversion phải kiểm restart?

**Đáp án:** Conversion có state/start time; khi process/Collector restart hoặc các deltas replay, state continuity/duplicate có thể bị sai.

### Bài 22 — Khi nào dùng `out_of_order_time_window: 30m`?

**Đáp án:** Chỉ khi cần chấp nhận samples đến muộn đã đo, trên phiên bản hỗ trợ; không sửa nhầm identity collision và không phải yêu cầu chung cho mọi OTLP pipeline.

### Bài 23 — `convert_histograms_to_nhcb` yêu cầu version?

**Đáp án:** Theo Operator compatibility, **Prometheus >=3.4**. Phải xác minh output histogram representation trước khi sửa PromQL.

### Bài 24 — `up{job="orders"}` rỗng dù OTLP nhận metrics?

**Đáp án:** Bình thường nếu `orders` chỉ là **push source**; `up` thường là series tự sinh cho targets **scrape**.

### Bài 25 — HTTP 2xx nhưng PromQL metric rỗng, điều tra gì?

**Đáp án:** SDK có tạo points? Collector metrics pipeline? Endpoint/tenant đúng? Translator đổi tên/suffix? Resource promotion? TSDB append errors/timestamp? Query window? Query raw metric đã xác minh.

### Bài 26 — Hai Collector replicas gửi cùng labelset/timestamps?

**Đáp án:** Có nguy cơ duplicate/out-of-order, không tự là HA dedup. Thiết kế identity/sharding/order/replication rõ.

### Bài 27 — Có nên vừa scrape vừa OTLP push cùng một metric?

**Đáp án:** Không nếu chưa partition/label/dedup. Dễ double count hoặc collision, nên xác định source of truth.

### Bài 28 — Kubernetes Operator bật receiver bằng field nào?

**Đáp án:** `Prometheus.spec.enableOTLPReceiver: true`. `spec.otlpConfig` là mapping camelCase và có thể tự bật receiver theo Operator behavior; version phải phù hợp.

### Bài 29 — Prometheus standalone phù hợp push scale vô hạn?

**Đáp án:** Không. Prometheus HTTP API cảnh báo OTLP receiver không phải ingestion path hiệu quả để thay scrape quy mô lớn; cần sizing và cân nhắc backend chuyên biệt.

### Bài 30 — Nghiệm thu hoàn tất có cần PromQL verification?

**Đáp án:** Có. Phải xác minh **SDK → Collector → HTTP receiver → TSDB → PromQL** đúng tên/labels/timestamps/semantics, không chỉ thấy 2xx hoặc Pod Ready.

## 66. Checklist nghiệm thu OTLP receiver theo phiên bản

### Khả năng và kích hoạt

1. Đã xác minh Prometheus binary đang chạy **>=2.47**?
2. `prometheus --help` có `--web.enable-otlp-receiver`?
3. Đã tách flag bật HTTP receiver với cấu hình `otlp:` trong YAML?
4. Có xác minh receiver **mặc định tắt** trước khi bật không?
5. Có hiểu native receiver chỉ nhận **OTLP Metrics qua HTTP**?
6. Không nhầm OTLP/gRPC 4317 của Collector với web port Prometheus?
7. Không nhầm `/api/v1/otlp/v1/metrics` với `/metrics` và `/api/v1/write`?
8. Không gửi OTLP traces/logs vào Prometheus metrics route?
9. Đã chạy `promtool check config` với đúng binary/schema?
10. Sau thay CLI flags, đã rollout/restart và kiểm args thực?

### SDK và Collector transport

11. `OTEL_EXPORTER_OTLP_PROTOCOL` hoặc `_METRICS_PROTOCOL` là `http/protobuf`?
12. `OTEL_EXPORTER_OTLP_ENDPOINT` dùng đúng **base** `/api/v1/otlp`?
13. `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` dùng **full** `/api/v1/otlp/v1/metrics`?
14. Đã thử actual POST URL thay vì chỉ GET endpoint?
15. Đã xác minh SDK/runtime thực sự instrument và export data points?
16. Export interval có phù hợp latency/SLO và payload limits?
17. Collector receiver đã bật gRPC/HTTP đúng ports nếu được dùng?
18. Collector exporter tên component đúng **version/distribution**?
19. `service.pipelines.metrics` chứa đúng receiver/processors/exporter?
20. Không nhầm `otlp_http` và `prometheus_remote_write` exporters?
21. Batch/timeout/retry/queue đã được sizing và đo trong staging?
22. Không dùng retry/queue lớn để bù receiver thiếu throughput bền vững?

### Cấu hình và tương thích phiên bản

23. Đã ghi riêng Prometheus 2.47 vs 3.x features được phép dùng?
24. Nếu dùng `translation_strategy`, Prometheus >=3.0 và parser chấp nhận?
25. Nếu dùng `keep_identifying_resource_attributes`, đã kiểm >=3.1?
26. Nếu dùng Delta conversion, đã kiểm >=3.2 và feature **experimental**?
27. Nếu dùng `convert_histograms_to_nhcb`, đã kiểm >=3.4?
28. Nếu dùng promote-all/ignore-resource, đã kiểm >=3.5?
29. Nếu dùng `promote_scope_metadata`, đã kiểm >=3.6?
30. Nếu dùng label underscore sanitation options, đã kiểm >=3.8?
31. Có phân biệt snake_case `prometheus.yml` với camelCase Operator CR?
32. Nếu dùng Helm, đã render đúng chart và CR/args thực tế?
33. Không chỉnh generated StatefulSet của Operator như source-of-truth?
34. Đã kiểm phiên bản Collector trước khi dùng schema retry/queue mới?

### Semantic correctness

35. `service.name`/`service.instance.id` có identity nhất quán và không va chạm?
36. `job`/`instance` mapping đã được kiểm trên series thực?
37. `target_info` có được query, và absence có được giải thích đúng?
38. Resource attrs được promote bằng allowlist có review?
39. Không promote request ID/trace ID/Pod UID không cần thiết trên mọi metric?
40. `translation_strategy` mặc định và naming suffix đã được ghi contract?
41. Không bật `NoTranslation` mà không test collisions/UTF-8 tooling?
42. Nếu thay translator, đã chuẩn bị migration recording rules/Grafana panels?
43. Với Counter, đã biết nguồn là Cumulative hay Delta?
44. Delta conversion đã test restarts, replay và out-of-order behavior?
45. Histogram classic/native/NHCB representation đã được xác minh?
46. Exemplars có backend traces và quyền truy cập nếu cần?
47. Không dựa vào `up` của scrape targets để theo dõi một OTLP push source?
48. Có heartbeat/freshness và expected series inventory riêng?

### Bảo mật, hiệu năng và vận hành

49. Receiver route không được public mà thiếu auth/TLS/rate limits?
50. Gateway/Prometheus web config thực thi đúng clients/tenant scope?
51. Credentials/secret không xuất hiện trong URLs, labels hoặc logs?
52. Có giới hạn body/batch/quotas/CPU/RAM/PVC cho ingestion?
53. Có monitor Collector accepted/refused/sent/failed points?
54. Có monitor exporter queues, retries và backpressure?
55. Có monitor Prometheus TSDB appends, head series/churn và disk?
56. HTTP status/p95 latency được thu thập từ đúng route?
57. Có chẩn đoán 404, 415, 401, 429 và 5xx theo từng nguyên nhân?
58. Có meta-monitoring độc lập nếu chính đường OTLP đang lỗi?
59. Có thiết kế HA collectors/source identity và xử lý duplicate/OOO?
60. Có policy tránh ingest trùng qua scrape và OTLP push?
61. Có benchmark receiver capacity trước khi đưa data volume lớn vào?
62. Có rule/alert quan sát **missing series** thay vì chỉ query các series còn tồn tại?
63. Có test failover/restart và data continuity trong lab?
64. Có rolling upgrade/rollback và hiểu TSDB format/series name changes?
65. Đã nghiệm thu **đủ đường data từ SDK tới PromQL** thay vì chỉ endpoint 2xx?

## 67. Tổng kết: bật OTLP đúng phiên bản, kiểm chứng đúng đường dữ liệu

**Prometheus có khả năng nhận OTLP Metrics từ v2.47 qua HTTP**, nhưng receiver **không tự bật**. Với Prometheus binary, sử dụng `--web.enable-otlp-receiver`; khi dùng Prometheus Operator, dùng `spec.enableOTLPReceiver` (hoặc `spec.otlpConfig` theo controller behavior), sau đó kiểm generated process args. URL nhận dữ liệu là `/api/v1/otlp/v1/metrics`; OTLP/gRPC **không phải** endpoint native của Prometheus, có thể đi qua OpenTelemetry Collector để chuyển HTTP.

Không chỉ có một bước “bật receiver”:

```text
OpenTelemetry SDK / metrics instruments
  -> OTLP HTTP hoặc gRPC
  -> [Collector pipeline/batch/retry (tùy chọn)]
  -> OTLP/HTTP POST /api/v1/otlp/v1/metrics
  -> Prometheus OTLP metric translation
  -> TSDB append / WAL / cardinality
  -> PromQL / Recording & Alerting rules / Grafana
```

Để dữ liệu **đúng ngữ nghĩa và đủ mới**, cần:

- Chọn **base endpoint vs per-signal endpoint** theo đặc tả OTel, không dùng một URL cho mọi biến.
- Thiết kế `service.name`, `service.instance.id`, `job/instance` và `target_info` ổn định.
- Dùng `otlp.promote_resource_attributes` có chọn lọc, kiểm soát cardinality.
- Xác nhận translation strategy trước khi viết alert/query; Prometheus 3.x hỗ trợ UTF-8 nhưng **không mặc định giữ dấu chấm trong OTel metric names**.
- Kiểm Counter Cumulative/Delta, histogram type và OOO/duplicate behavior theo **đúng version**.
- Bảo vệ receiver bằng network/auth/TLS/rate limits; đo queue, TSDB append, disk và query freshness.

**Định nghĩa hoàn tất** không phải “Pod Ready”, “có flag” hoặc “HTTP 2xx”, mà là **request thực từ một OTel SDK/Collector hợp lệ được nhận, TSDB lưu samples đúng tên/nhãn/thời gian, PromQL query thấy data đúng và vận hành có cảnh báo lỗi/mất dữ liệu**.

### Tài liệu chính thức để đối chiếu theo phiên bản

- [Prometheus — Using Prometheus as your OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/)
- [Prometheus — HTTP API: OTLP receiver (new in v2.47), Delta (new in v3.2)](https://prometheus.io/docs/prometheus/latest/querying/api/#otlp-receiver)
- [Prometheus — Configuration reference: otlp, translation_strategy, resource promotion](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Command-line flags: web.enable-otlp-receiver, feature flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — Feature flags: experimental PromQL và OTLP features](https://prometheus.io/docs/prometheus/latest/feature_flags/)
- [Prometheus — Storage: TSDB, WAL, out-of-order và cardinality](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Querying basics: PromQL, labels, UTF-8 names](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — UTF-8 metric and label names guide](https://prometheus.io/docs/guides/utf8/)
- [Prometheus Operator — API reference: enableOTLPReceiver và otlpConfig version matrix](https://prometheus-operator.dev/docs/api-reference/api/)
- [OpenTelemetry — OTLP exporter specification: base vs per-signal endpoint URLs](https://opentelemetry.io/docs/specs/otel/protocol/exporter/)
- [OpenTelemetry — OTLP metrics export to Prometheus](https://opentelemetry.io/docs/compatibility/prometheus/otlp-metrics-export/)
- [OpenTelemetry — Collector configuration: receivers, processors, exporters, pipelines](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector — OTLP HTTP exporter canonical name, metrics_endpoint](https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/otlphttpexporter/README.md)
- [OpenTelemetry — Prometheus and OpenTelemetry interoperability overview](https://opentelemetry.io/blog/2024/prom-and-otel/)
- [Prometheus — Remote Write tuning: when choosing an alternative ingestion design](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Security model for HTTP endpoints](https://prometheus.io/docs/operating/security/)
