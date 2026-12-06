# Dùng Collector để công bố dữ liệu dạng Prometheus hoặc chuyển tiếp theo kiến trúc

## 1. Bài toán: kết nối thế giới OpenTelemetry với Prometheus

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, chúng ta vận hành Prometheus từ mô hình chuỗi thời gian, scrape, service discovery, relabeling, nhãn, PromQL đến recording/alerting rules, TSDB và Grafana. Tuy nhiên, nhiều ứng dụng hiện đại không chỉ xuất `/metrics` theo dạng Prometheus: chúng gửi **OpenTelemetry Protocol (OTLP)** với metrics, traces và logs đến một điểm thu thập chung.

Một câu hỏi thực tế xuất hiện: **làm thế nào đưa metrics qua OpenTelemetry Collector mà vẫn quan sát và truy vấn bằng Prometheus?** Có ít nhất ba lựa chọn:

1. Collector **nhận OTLP metrics**, chuyển đổi rồi **công bố `/metrics`** để Prometheus chủ động scrape.
2. Collector **nhận OTLP hoặc tự scrape metrics** rồi **push bằng Prometheus Remote Write** tới backend tương thích.
3. Collector **chuyển tiếp OTLP/HTTP hoặc OTLP/gRPC** tới backend nhận OTLP trực tiếp; với Prometheus server có thể dùng OTLP/HTTP receiver nếu bật tính năng đó.

Các lựa chọn khác nhau về **pull/push**, nơi lưu dữ liệu, retry/buffer, quyền truy cập mạng, cách chuyển đổi OTel resource attributes, temporality, kiểu histogram và sự phù hợp với HA. **Collector không tự trở thành một TSDB PromQL đầy đủ** chỉ vì có Prometheus exporter.

### Mục tiêu sau bài

Bạn có thể:

- Vẽ được pipeline `receiver → processors → exporters` và phân biệt receiver/exporter theo **hướng của dữ liệu**, không nhầm tên component.
- Cấu hình `otlp` receiver + `prometheus` exporter để expose metrics cho Prometheus scrape.
- Cấu hình `prometheus` receiver + `prometheus_remote_write` exporter để scrape một nguồn rồi forward tới receiver.
- Giải thích sự khác nhau giữa OTLP/HTTP, OTLP/gRPC, Prometheus text exposition và remote-write protobuf.
- Thiết kế resource/metric attributes thành Prometheus labels, tránh cardinality và identity collisions.
- Xử lý cumulative/delta temporality, Counter resets, Gauge, classic/native histograms, exemplars và missing-data semantics đúng phạm vi.
- Phân biệt **Collector exporter endpoint** với **Collector self-telemetry endpoint**.
- Dựng lab Docker Compose có emitter/Prometheus exporter, Collector, Prometheus pull server và Prometheus remote-write receiver.
- Giám sát queue, retry, dropped data, freshness, timeout và chọn topology khi WAN/backend không khả dụng.
- Có checklist production và runbook chẩn đoán từ nguồn tới PromQL.

## 2. Ba đường kết nối cơ bản

```mermaid
flowchart TB
  A["Ứng dụng có OpenTelemetry SDK"] -->|"OTLP/HTTP hoặc gRPC (push)"| C1["Collector: otlp receiver"]
  C1 --> P1["Processors: filter / attributes / batch"]
  P1 --> PE["Collector: prometheus exporter"]
  PE -->|"/metrics: pull"| PM["Prometheus server scrape + TSDB"]
  B["Ứng dụng /metrics"] -->|"Prometheus scrape (pull)"| C2["Collector: prometheus receiver"]
  C2 --> P2["Processors: resource / batch"]
  P2 --> PRW["Collector: prometheus_remote_write exporter"]
  PRW -->|"Remote Write HTTP POST (push)"| R["Prometheus-compatible receiver/TSDB"]
  C1 --> PO["Collector: otlphttp exporter"]
  PO -->|"OTLP/HTTP (push)"| O["OTLP-compatible metrics backend"]
```

**Nhìn từ ứng dụng:** OTel SDK đẩy OTLP vào Collector; exporter Prometheus của Collector **không gửi** metrics đi, mà **đợi Prometheus đến lấy**. Ngược lại, Prometheus receiver bên trong Collector **chủ động scrape** một exporter; exporter Remote Write **chủ động gửi** đến backend.

### Ba câu hỏi quyết định đường đi

**Ai mở kết nối?** Với Prometheus exposition, server ở trung tâm mở HTTP GET tới Collector. Với remote write/OTLP, Collector mở kết nối outbound tới receiver.

**Ai giữ dữ liệu lâu dài?** Prometheus server hoặc backend như Thanos Receive/Mimir/VictoriaMetrics; Collector chủ yếu là pipeline/processor, không phải database lịch sử để query PromQL.

**Khi đích không hoạt động?** Với scrape exporter, Prometheus có thể ghi `up=0` và mất những samples chưa được scrape; Collector không có mặc định một queue “đợi Prometheus scrape”. Với push exporter, có thể dùng retry/queue/WAL nếu hỗ trợ và cấu hình, nhưng vẫn có giới hạn.

## 3. Collector pipeline gồm những gì?

Đường đi tổng quát của một tín hiệu metrics:

```text
Source / SDK / Exporter
    ↓
Receiver (otlp, prometheus, hostmetrics, ...)
    ↓
Processors (memory_limiter, filter, resource, transform, batch, ...)
    ↓
Exporter (prometheus, prometheus_remote_write, otlp, otlphttp, ...)
    ↓
Prometheus scrape hoặc backend ingestion
```

Trong YAML Collector, **khai báo một component chưa khiến nó hoạt động**. Nó phải được tham chiếu trong `service.pipelines.metrics.receivers/processors/exporters` tương ứng. Một Collector có nhiều pipelines: ví dụ `metrics/expose`, `metrics/forward`, `traces` và `logs`. Mỗi pipeline có input/output rõ ràng.

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  prometheus:
    endpoint: 0.0.0.0:8889

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
```

Ví dụ này có nghĩa: Collector **nhận OTLP/HTTP metrics** trên cổng 4318 và **công bố Prometheus exposition** trên 8889. Nó **không** gửi OTLP trở lại port 8889; Prometheus server cần scrape `collector:8889/metrics`.

### Phân biệt distributions

OpenTelemetry Collector có nhiều bản phân phối (**core**, **contrib**, vendor distributions, custom builds). Không mặc định mọi component đều tồn tại trong image đang chạy. Các tên dùng trong bài tương ứng những thành phần được hỗ trợ ở **Collector Contrib**, nhưng cụ thể `prometheus_remote_write`/`prometheusremotewrite`, config `http.endpoint`, `remote_write_queue` và feature gates có thay đổi theo phiên bản. Kiểm tra danh sách components và chạy config validation trên **image tag cụ thể**.

## 4. Bảng tên dễ nhầm: receiver và exporter cùng chữ “Prometheus”

| Component của Collector | Hướng dữ liệu | Giao thức/đích | Điểm cần nhớ |
| --- | --- | --- | --- |
| `receivers.otlp` | **Vào** Collector | OTLP/gRPC 4317 hoặc OTLP/HTTP 4318 | Ứng dụng/SDK chủ động push |
| `receivers.prometheus` | **Vào** Collector | Scrape Prometheus text/OpenMetrics từ targets | Collector là scraper |
| `exporters.prometheus` | **Ra**, theo nghĩa phơi bày để bị pull | `/metrics` HTTP, ví dụ port 8889 | **Không chủ động push** |
| `exporters.prometheus_remote_write` | **Ra**, push | Remote Write HTTP POST đến backend | Cần backend nhận Remote Write |
| `exporters.otlp` | **Ra**, push | OTLP/gRPC | Không phải Prometheus text |
| `exporters.otlphttp` | **Ra**, push | OTLP/HTTP | Có thể đến Prometheus OTLP receiver |
| `receivers.prometheusremotewrite` (nếu build hỗ trợ) | **Vào**, push | Remote Write receiver protocol | Không nhầm với exporter cùng tên |
| `extensions.health_check` | Diagnostics | Collector health endpoint | **Không chứa application metrics TSDB** |

Trong các phiên bản Collector hiện đại, tên exporter Remote Write thường được biểu diễn là **`prometheus_remote_write`** (các tài liệu cũ dùng `prometheusremotewrite`). Tài liệu component hiện hành ưu tiên cấu hình URL dưới `http.endpoint` và dùng **`remote_write_queue`**, không phải exporterhelper `sending_queue` như nhiều OTLP exporters khác. Đừng chuyển nguyên YAML giữa releases mà không kiểm tra. Nguồn: https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/prometheusremotewriteexporter

### Một sự trùng tên khác: hai cổng `/metrics`

- `collector:8889/metrics` trong lab sẽ là **application metrics do Prometheus exporter chuyển đổi từ OTLP**.
- Collector có **self-telemetry metrics** riêng, trên endpoint/cấu hình khác theo version (thường gặp `:8888` ở các bản cũ); không nên query endpoint self-telemetry để tìm business `orders_total`.
- `prometheus:9090/metrics` là **self-metrics của chính Prometheus**.

Nếu một dashboard hiển thị `otelcol_exporter_send_failed_metric_points`, đó là **sức khỏe pipeline**, không phải Counter orders của ứng dụng.

## 5. Chọn expose/pull, remote-write/push hay OTLP/push?

| Tiêu chí | Collector Prometheus exporter | Collector Remote Write exporter | Collector OTLP exporter |
| --- | --- | --- | --- |
| Collector mở kết nối đến backend? | Không; Prometheus đến scrape | **Có** | **Có** |
| Backend cần hỗ trợ | Prometheus-compatible scrape | Remote-write receiver | OTLP/gRPC hoặc OTLP/HTTP receiver |
| Nơi tạo `up` target scrape | Prometheus scraper | Không tự có `up` từ exporter | Không tự có `up` từ exporter |
| Khi backend ngắt | Có thể mất samples giữa các scrape | Queue/retry nếu được cấu hình | Queue/retry nếu được cấu hình |
| Dữ liệu có cần pull reachability? | **Có** | Không bắt buộc | Không bắt buộc |
| Đặc điểm HA | Cần hạn chế scrape trùng/label collisions | Push duplicated series nếu nhiều collectors | Backend-dependent |
| Phù hợp | Prometheus truyền thống trong cùng network | Central Mimir/Thanos Receive/Prom remote receiver | End-to-end OTLP và backend OTLP-native |
| Một Collector tự làm TSDB lịch sử? | **Không** | **Không** | **Không** |

### Chọn theo mạng và data ownership

- Một cụm có Prometheus server sẵn, có thể reach Collector: **Prometheus exporter** dễ tích hợp, ít thay đổi.
- Edge/cluster chỉ mở outbound đến trung tâm: **Remote Write** hoặc **OTLP** thuận tiện hơn, nhưng phải xử lý receiver HA/backpressure.
- Backend hỗ trợ OTLP metric semantics trực tiếp: **OTLP** có thể giảm bước chuyển đổi trung gian, tùy contract của backend.
- Một hệ vừa có Java/.NET OpenTelemetry SDK vừa có legacy node_exporter: Collector có thể **nhận OTLP và scrape legacy metrics**, rồi gửi đến hai outputs khác nhau khi cần.

### Không chọn hai paths rồi vô tình ingest hai lần

Nếu cùng một metric stream vừa được Prometheus scrape từ `collector:8889`, vừa được Collector remote-write trực tiếp tới **cùng TSDB**, bạn có thể nhận series trùng, xung đột timestamps hoặc double counting tùy labels. Phải định nghĩa một **authoritative ingest path** cho từng source metric và quy định replica/dedup nếu HA.

## 6. OpenTelemetry → Prometheus: đổi tên metric và labels

OpenTelemetry metric names thường dùng dấu chấm như `checkout.orders`, đơn vị (unit) và kiểu metric riêng; Prometheus convention thường dùng **snake_case**, suffix `_total` cho Counter và suffix đơn vị khi thích hợp. Một exporter có thể chuyển:

```text
OTLP Sum:
  name="checkout.orders"
  isMonotonic=true
  aggregationTemporality=CUMULATIVE
  unit="1"

Prometheus exposition (ví dụ với suffix translation):
  checkout_orders_total{route="/checkout"} 42
```

Tên cụ thể phụ thuộc **`translation_strategy`**, type/unit suffix và Collector version. Đừng hard-code `_total` theo một tên metric mà không kiểm tra `/metrics` thật.

### Hai nhóm labels OTel

**Data-point attributes** mô tả mỗi observation/time series:

```text
method="GET"
route="/checkout"
status_class="2xx"
```

**Resource attributes** mô tả source/service/process, ví dụ:

```text
service.name="checkout"
service.instance.id="pod-04"
deployment.environment.name="production"
k8s.cluster.name="vn-north"
```

Không phải mọi resource attribute tự trở thành label trên tất cả metric series. Exporter có thể tạo **`target_info`** chứa resource metadata, hoặc bạn chủ động chọn resource attributes được đưa vào data-point labels qua transform/connector theo kiến trúc. Đó là quyết định có thể **tăng cardinality mạnh**, không phải một công tắc luôn có lợi.

## 7. Metric temporality: cumulative và delta không thể dùng thay nhau

Prometheus Counter là **giá trị cộng dồn**. OpenTelemetry Sum/Histogram có thêm thuộc tính **aggregation temporality**:

- **CUMULATIVE**: giá trị từ một `startTimeUnixNano` đến thời điểm sample; Counter có thể reset khi process restart hoặc khi start time đổi.
- **DELTA**: giá trị chỉ tính trong một khoảng đo gần nhất; không phải một Counter tăng liên tục.
- **UNSPECIFIED**: không đủ thông tin để suy đúng semantics; phải kiểm tra nguồn và exporter.

Ví dụ một OTLP monotonic Sum:

| Thời điểm | Cumulative Sum | Delta Sum mỗi 10s |
| --- | ---: | ---: |
| 10:00:10 | 50 | 50 |
| 10:00:20 | 80 | 30 |
| 10:00:30 | 110 | 30 |

Nếu xuất các **delta values** 50,30,30 như Counter `requests_total` rồi chạy:

```promql
rate(requests_total[1m])
```

Prometheus sẽ thấy các giảm giá trị và xử lý như Counter reset, cho throughput **sai**. Collector/exporter phải có chuyển đổi temporality được hỗ trợ, ví dụ một stateful **`deltatocumulative` processor** khi phù hợp, trước khi xuất sang Prometheus Counter convention.

### Chuyển Delta → Cumulative không miễn phí

Để cộng dồn các delta events theo time-series identity, processor cần **state**:

- Giữ khóa metric + resource + attributes để cộng dồn.
- Xử lý stream restart, missing intervals, reordering và clock skew.
- Đảm bảo cùng logical time series được xử lý ổn định bởi một worker/stateful processor nếu chạy nhiều Collector replicas.
- Có kế hoạch restart/rebalance, tránh dồn kết quả sai khi state mất.

Không thêm một processor stateful vào các Collectors load-balanced ngẫu nhiên rồi giả định cumulative totals vẫn liên tục. Đặc biệt, OpenTelemetry Collector **Prometheus Remote Write exporter** theo tài liệu có giới hạn: một số loại non-cumulative monotonic Sum/Histogram/Summary **bị drop** thay vì tự chuyển thành series Prometheus tương đương. Phải xác minh temporality đầu vào và metric coverage. Nguồn: https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/prometheusremotewriteexporter

### Counter reset cần được xử lý ở query

```promql
sum by (service, route) (
  rate(checkout_orders_total[5m])
)
```

`rate` trước `sum` để mỗi Counter reset được phát hiện ở series nguồn; không `sum` Counter raw từ nhiều instance trước rồi `rate` trên kết quả đã gộp. Khi source chuyển từ OTLP sang Prometheus, kiểm chứng **reset/start time** và label identity, không chỉ nhìn xem tên metric có suffix `_total`.

## 8. Resource attributes, `target_info` và PromQL joins

OTel Resource có thể có `service.name="checkout"`, `k8s.cluster.name="vn-north"`, `service.instance.id="pod-a"`. Một exporter có thể chọn một phần resource attributes làm labels của **`target_info`**, giúp tra cứu metadata theo identity, thay vì **sao chép tất cả** attributes lên mọi metric series.

Ví dụ một nguồn được xuất thành các metrics:

```text
checkout_orders_total{job="checkout",instance="pod-a",route="/checkout"} 120
target_info{job="checkout",instance="pod-a",k8s_cluster_name="vn-north"} 1
```

Tại Prometheus có thể join khi labels `job/instance` tương ứng và `target_info` đúng cardinality:

```promql
rate(checkout_orders_total[5m])
* on (job, instance) group_left(k8s_cluster_name)
target_info
```

**Đây là minh họa**, không bảo đảm chính xác những labels có trong lab phía sau. Nếu `job`/`instance` không có hoặc duplicate `target_info` cho một identity, PromQL có thể không match hoặc báo many-to-many errors. Không dùng `group_left` để né validation khi có duplicate source identity.

### Vì sao không bật chuyển *tất cả* resource attrs thành labels?

Một resource có `service.instance.id` thay đổi sau mỗi Pod restart, `container.id` thay đổi nhanh, `deployment.version` tăng theo rollouts. Nếu sao chép mọi thuộc tính lên mỗi Counter/Histogram:

\[
\text{cardinality} \approx \text{service}\times\text{pod}\times\text{route}\times\text{status}\times\text{histogram buckets}.
\]

Với 200 pods × 30 routes × 5 codes × 12 buckets đã có thể hàng trăm nghìn series cho **một metric family**, chưa tính nhiều clusters và scrape jobs. Chọn **resource attrs làm dimension thực sự cần query**, chuẩn hóa tên, giới hạn cardinality và theo dõi series churn.

### Mẫu transform chọn lọc

Trong Collector hỗ trợ OTTL transform processor:

```yaml
processors:
  transform/copy_cluster:
    metric_statements:
      - context: datapoint
        statements:
          - set(attributes["cluster"], resource.attributes["k8s.cluster.name"]) where resource.attributes["k8s.cluster.name"] != nil
```

Fragment này **không tự tạo data** và chỉ hoạt động khi config đã nạp processor vào metrics pipeline, resource thực sự có `k8s.cluster.name`, và OTTL syntax được version hỗ trợ. Cần kiểm tra nếu metric đã có label `cluster`: thao tác `set` có thể ghi đè một giá trị khác. Không tự động promoto dynamic user IDs hay PII.

## 9. Counter, Gauge, Histogram, Summary và Exemplars khi đi qua Collector

| OTLP data type | Prometheus-side semantics | Rủi ro khi chuyển |
| --- | --- | --- |
| Monotonic Sum cumulative | Counter | Start time/reset, `_total`/naming |
| Non-monotonic Sum | Gauge-like | Không dùng `rate` như Counter |
| Gauge | Gauge | Missing samples/expiration, không phải Counter |
| Explicit bucket Histogram cumulative | Classic histogram `_bucket/_sum/_count` hoặc dạng được translator hỗ trợ | `le` bucket boundaries/temporality |
| Exponential Histogram | Native histogram hoặc conversion khác nếu pipeline hỗ trợ | Compatibility, schemas, receiver feature flags |
| Summary | Summary dạng `_sum/_count` và quantile samples nếu có hỗ trợ | Client-side quantiles **không aggregate** trực tiếp |
| Exemplar | Sample liên kết trace/span | Backend/exposition version và storage có hỗ trợ hay không |

### Histogram p95 sau chuyển đổi

Với classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_duration_seconds_bucket[5m])
  )
)
```

Giữ `le` khi aggregate, không lấy trung bình p95 từng instance. Nếu unit OTel ban đầu là milliseconds, translator có thể chuyển suffix/đơn vị, nhưng **không giả định** mọi exporter luôn đổi giá trị theo cùng một ruleset; đối chiếu exposition và query trên data thật.

### Native histogram

Prometheus các bản hiện đại hỗ trợ native histogram ở những đường ingest được bật/cấu hình thích hợp. Nhưng **không phải mọi Collector exporter, Prometheus receiver, remote-write version và backend** đều tương thích đầy đủ. Khi có mixed float/histogram samples, negative buckets, schemas hoặc temporality khác nhau, phải kiểm thử. Không đổi classic histogram sang native chỉ vì muốn giảm số series mà chưa xác minh SLO query parity.

### Exemplars và tracing

Collector có thể nhận spans và metrics; một exemplar có thể mang trace/span IDs để liên kết **Grafana metric → trace**, nhưng bản thân Prometheus exporter `/metrics` **không lưu traces**. Muốn xem trace phải có backend tracing và pipeline traces độc lập; metric labels không nên chứa raw trace ID cho **mỗi sample** vì cardinality bùng nổ.

## 10. Exporter `prometheus`: phơi bày series theo mô hình pull

Một cấu hình điển hình:

```yaml
exporters:
  prometheus:
    endpoint: 0.0.0.0:8889
    translation_strategy: UnderscoreEscapingWithSuffixes
```

Sau khi pipeline metrics gửi data đến exporter này, Collector cung cấp `http://collector:8889/metrics` để **Prometheus server GET**.

### Các tùy chọn đáng chú ý

- `endpoint`: cổng/interface HTTP listen cho application metrics; không có default an toàn cho mọi bản.
- `namespace`: nếu đặt, có thể thay tên series, cần cập nhật dashboards/rules.
- `translation_strategy`: chọn cách đổi dấu chấm/đơn vị/suffix; ví dụ `UnderscoreEscapingWithSuffixes`.
- `send_timestamps`: nếu true, có thể xuất explicit sample timestamps; default thường false, nghĩa là Prometheus gắn scrape time.
- `metric_expiration`: series có thể tiếp tục được exporter expose một khoảng sau last update, sau đó bị loại theo lifecycle; không coi giá trị Gauge cũ là dữ liệu realtime vô thời hạn.
- `const_labels`: nhãn chung đặt trên mọi exported metric nếu dùng; phải tránh collisions với labels gốc.

Nếu dùng Prometheus exporter, **Collector không tự gắn một `up=0` cho ứng dụng ngừng gửi OTLP**. Prometheus scrape Collector `up=1` chỉ cho thấy Collector đang phản hồi; business series có thể stale/biến mất. Thiết kế thêm **source heartbeat / last sample freshness** và health of each pipeline khi cần.

### Một request scrape thành công không chứng minh pipeline đủ data

```promql
up{job="otel-exposition"}
```

bằng 1 chứng minh endpoint của Collector reachable, **không** bảo đảm OTLP source đang gửi, translation thành công hay mọi metric names đã được giữ. Kiểm tra `scrape_samples_scraped`, metric presence, exporter errors và latest timestamps.

## 11. Exporter `prometheus_remote_write`: đẩy samples sang backend

Tên component thường dùng trong config Collector Contrib hiện đại:

```yaml
exporters:
  prometheus_remote_write:
    http:
      endpoint: https://metrics.example.invalid/api/v1/write
    remote_write_queue:
      enabled: true
      queue_size: 10000
```

Đây là **fragment production-shaped**, nhưng URL không tồn tại (`example.invalid`), chưa có auth/TLS secrets và các tham số phải đối chiếu version. Trong lab, endpoint sẽ là `http://remote-receiver:9090/api/v1/write` qua Compose DNS.

### Đừng dùng nhầm `sending_queue`

Với exporterhelper thông thường như `otlphttp`, cú pháp có thể là:

```yaml
exporters:
  otlphttp/backend:
    endpoint: https://otlp.example.invalid
    sending_queue:
      enabled: true
    retry_on_failure:
      enabled: true
```

Riêng **Prometheus Remote Write exporter** phiên bản hiện hành tài liệu ghi hỗ trợ **`remote_write_queue`** và tùy chọn **`wal`** của chính exporter, chứ không hỗ trợ `sending_queue` exporterhelper. Trước khi cấu hình disk queue, kiểm tra đúng component guide; không copy `file_storage` queue config của OTLP exporter rồi mong PRW exporter sử dụng tự động.

### Remote write không phải Prometheus exposition

Remote Write dùng HTTP POST payload protobuf nén Snappy theo specification (có các phiên bản protocol khác nhau), **không** phải HTTP POST text của `/metrics`. Một Prometheus server muốn nhận Remote Write trong lab phải bật `--web.enable-remote-write-receiver` và lắng nghe `/api/v1/write`. Với các backend Mimir/Thanos Receive/VictoriaMetrics, endpoints và tenant headers khác nhau.

### Limitations cần để ý

- OTel Delta temporality có thể không được PRW exporter chấp nhận cho các loại metrics nhất định.
- Mỗi OTLP resource/attribute có thể được chuyển thành labels, `target_info` hoặc bỏ qua tùy cấu hình; không tự nhận mọi metadata đều đi theo.
- Remote-write v1/v2, native histograms, exemplars, metadata và created/start timestamps có khả năng hỗ trợ khác theo Collector/backend versions.
- Một Collector HA fan-out có thể tạo out-of-order samples nếu nhiều workers cùng gửi series tới backend mà không giữ thứ tự.
- HTTP 2xx là ACK ở ingestion interface, không mặc định là cam kết backup/retention nhiều năm.

## 12. Exporter `otlphttp`: chuyển tiếp mà không qua Remote Write

Prometheus từ các bản hiện đại có thể nhận OTLP/HTTP metrics trực tiếp khi bật:

```text
--web.enable-otlp-receiver
```

Với Prometheus, OTLP metrics endpoint:

```text
POST /api/v1/otlp/v1/metrics
```

Collector có thể forward bằng:

```yaml
exporters:
  otlphttp/prometheus:
    metrics_endpoint: http://prometheus:9090/api/v1/otlp/v1/metrics
```

Đây là **OTLP/HTTP exporter**, không phải `prometheus_remote_write`. Trong một số Collector versions, cấu hình `endpoint: http://prometheus:9090/api/v1/otlp` có thể tự thêm `/v1/metrics`; để tránh sai path, `metrics_endpoint` explicit sẽ rõ hơn khi được version hỗ trợ.

### Prometheus OTLP receiver mặc định tắt vì lý do bảo mật

Không bật receiver qua `--web.enable-otlp-receiver` hoặc `--web.enable-remote-write-receiver` trên Prometheus public không auth. Prometheus documentation cảnh báo server có thể không có authentication nếu được cấu hình mặc định; dùng network isolation, reverse proxy/TLS và chính sách phù hợp. OTLP receiver native là **một lựa chọn nữa**, không thay thế nhu cầu cân nhắc durability, TSDB disk và ingestion capacity.

### Prometheus-side resource promotion

Prometheus cấu hình `otlp.promote_resource_attributes` để đưa **các resource attrs chọn lọc** lên metric labels, ví dụ `service.name`, `k8s.cluster.name`. Bật `promote_all_resource_attributes: true` có thể tạo cardinality lớn khi resource thay đổi; không dùng vô điều kiện. Xem https://prometheus.io/docs/guides/opentelemetry/ .

## 13. Collector `prometheus` receiver: scrape rồi tái xuất qua OTLP/PRW

Collector cũng có thể **thay vai Prometheus scraper** cho những exporters cũ:

```yaml
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: legacy-node
          scrape_interval: 15s
          static_configs:
            - targets: ["node-exporter:9100"]
```

Khi đó dữ liệu đi:

```text
node-exporter /metrics
    ↓ Prometheus scrape (Collector receiver)
Collector metrics pipeline
    ↓ PRW hoặc OTLP exporter
Remote metrics backend
```

### Receiver này có PromQL hay recording rules không?

**Không**. Collector prometheus receiver có scrape/discovery/relabeling features thích hợp nhưng không phải full Prometheus TSDB/PromQL/rule engine. Không cho rằng thêm:

```yaml
rule_files:
  - rules.yml
```

vào Collector scrape config sẽ tạo recording/alerting rules như full Prometheus. Nếu cần local PromQL/alerts offline, giữ Prometheus server/ruler phù hợp. Chỉ chuyển scrape trách nhiệm khi topology network và team operations cho phép.

### Không scrape trùng cùng target không có kế hoạch

Nếu một Prometheus server và Collector `prometheus` receiver cùng scrape một exporter, exporter bị tăng tải. Nếu cả hai cùng forward metrics với labels giống nhau sang một backend, có thể sinh **duplicated/OOO samples** hoặc đếm đôi khi labels khác. Cần sharding/HA dedup contract và phân vai target owners.

## 14. Queue, retry, backpressure và độ bền: hai kiểu exporter khác nhau

**Prometheus exporter dạng pull** và **PRW/OTLP exporter dạng push** có failure semantics rất khác:

| Trạng thái | Prometheus exposition | Remote Write / OTLP push |
| --- | --- | --- |
| Prometheus/backend down | Collector vẫn có thể expose latest OTLP metrics | Collector có thể buffer/retry theo exporter |
| Dữ liệu mới giữa hai lần scrape | Có thể chỉ lấy snapshot cuối | Có thể chuyển từng điểm nhận theo batch |
| Mạng không reach đích | Prometheus tự ghi `up=0` | Exporter logs/queue/retry |
| Collector process restart | State exposition thường mất, chờ source gửi lại | In-memory queue mất; persistent queue nếu hỗ trợ/cấu hình |
| Outage dài hơn buffer/expiration | Có thể mất các khoảng sample | Có thể hết queue/retry hoặc mất WAL pending |
| Khả năng backfill history | Không phải chức năng của `/metrics` | Không tự có, trừ cơ chế pipeline/storage riêng |

### OTLP exporter thường dùng exporterhelper queue

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

exporters:
  otlphttp/central:
    endpoint: https://otlp.example.invalid
    sending_queue:
      enabled: true
      queue_size: 5000
      storage: file_storage
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 10m

service:
  extensions: [file_storage]
```

Đây là **fragment dành cho OTLP HTTP exporter**, không phải Prometheus Remote Write exporter. Nó cần file storage extension có trong distribution và **persistent writable volume** thật. Dù queue được ghi đĩa, việc receiver down lâu, disk full, retry expiration hay corruption vẫn có thể gây mất dữ liệu. `queue_size` thường tính theo **batches/requests**, không phải số Prometheus samples.

### Remote Write exporter có queue/WAL riêng

```yaml
exporters:
  prometheus_remote_write:
    http:
      endpoint: http://remote-receiver:9090/api/v1/write
    remote_write_queue:
      enabled: true
      queue_size: 10000
```

Một số phiên bản hỗ trợ thêm `wal.directory` và tùy chọn truncation của PRW exporter. **Bật queue trong memory không đồng nghĩa buffer vẫn còn sau Collector restart**; nếu cần durability mạnh hơn, kiểm tra WAL support của **chính exporter version** và cấp volume bền. Không giả định exporter nhận cấu hình `sending_queue.storage: file_storage` như OTLP exporter.

### Xử lý các lỗi gửi

- **HTTP 401/403**: sai auth/tenant; retry vô hạn không sửa được token.
- **HTTP 400/422**: invalid labels/timestamps/temporality/schema, có thể bị drop tùy exporter.
- **HTTP 429/5xx/timeout**: có thể retry tùy config/feature gate, nhưng luôn có giới hạn dung lượng/độ trễ.
- **HTTP 413**: proxy/body limit, cần xem batch size hoặc gateway.
- **Out-of-order samples**: nhiều workers/collector replicas gửi cùng series không theo thứ tự; cần kiểm tra timestamp/identity, không chỉ tăng timeout.

**Một lần send thất bại không có nghĩa data đã mất**, và **một lần send 2xx không có nghĩa mọi dữ liệu đã durable trong nhiều năm**. Kiểm tra receiver ingestion, queue và real query data.

## 15. Kích thước batch, memory limiter và giới hạn Collector

Processor `batch` giúp gom telemetry để giảm overhead gửi sang remote exporters:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 256
    spike_limit_mib: 64
  batch:
    timeout: 5s
    send_batch_size: 1000
```

**Không phải vì có batch nên Prometheus exporter sẽ tự giữ tất cả points trong một TSDB local.** Batch chỉ thay đổi cách processor chuyển data sang exporter, còn exporter có exposure state/expiration riêng.

### Thứ tự processors

Một quy tắc phổ biến là đặt **`memory_limiter` sớm** rồi filter/resource/transform và `batch` gần cuối. Điều này giúp tránh Collector bị OOM trước khi kịp backpressure; nhưng memory limiter có thể **từ chối data để upstream retry**, không phải phép nén thần kỳ. Nếu input sender không retry, metrics bị drop.

### Công thức sample rate sơ bộ

Giả sử một Collector scrape **5.000 series** mỗi 15 giây và nhận thêm OTLP **2.000 points/s**:

\[
\text{Scrape rate} \approx 5000/15 \approx 333.3\ \text{points/s}.
\]

\[
\text{Total} \approx 333.3+2000 = 2333.3\ \text{points/s}.
\]

Trong một outage 10 phút, nếu mọi points đều cần buffer:

\[
2333.3\times600 \approx 1.4\ \text{triệu points}.
\]

Đây chỉ là lượng points **logic**, không phải WAL bytes hoặc queue entries. Histogram/native histogram datapoints, metadata, resource attributes và batch serialization có footprint rất khác nhau. Cần đo bytes/point, queue size, disk headroom, throughput drain và receiver quota trên workload thật.

### Khi receiver phục hồi

Nếu Collector tiếp tục nhận **2.333 points/s** và backend chỉ có thể nhận **2.500 points/s**, tốc độ drain backlog tối đa theo mô hình đơn giản là **167 points/s**. 1,4 triệu points sẽ cần hơn **2 giờ** để drain trong trường hợp lý tưởng, dù outage chỉ kéo dài 10 phút. Phải capacity-plan **throughput sau recovery**, không chỉ độ dài outage.

## 16. Topology Collector: agent, gateway và nhiều vùng

```mermaid
flowchart TB
  A["Ứng dụng OTLP / Exporters"] --> LA["Local Collector (agent/DaemonSet)"]
  LA -->|"OTLP outbound"| GW["Gateway Collector pool"]
  GW -->|"prometheus exporter /metrics"| PS["Prometheus scrape"]
  GW -->|"Remote Write / OTLP"| BE["Remote metrics backend"]
```

**Local agent Collector** gần ứng dụng giúp nhận traffic trong mạng cục bộ, giảm nhu cầu ứng dụng trực tiếp kết nối cross-region, gom thêm host/k8s metadata. **Gateway Collector** có thể xử lý transform, filtering, multi-tenant routing và export tập trung.

### Điều dễ sai khi scale

- **Prometheus exporter là stateful exposure theo series**. Nếu các OTLP requests của cùng logical source đi ngẫu nhiên đến **nhiều gateway Collector replicas** sau load balancer, mỗi replica có thể chỉ thấy một phần samples; Prometheus scrape một replica không đại diện toàn bộ stream.
- Nếu Prometheus scrape **tất cả gateway replicas**, series được chia tách/label khác nhau có thể bị duplicate hoặc thiếu; `rate` và staleness trở nên khó hiểu.
- **Stateful temporality conversion** cần state affinity; Collector pool thay workers tùy ý có thể tạo reset/gaps.
- Với push Remote Write/OTLP, backend có thể hỗ trợ sharding/HA dedup nhưng cần labels, receiver ordering, tenant/routing phù hợp.

Nếu cần nhiều replicas cho pull `/metrics`, thiết kế **consistent routing/sharding theo source identity** hoặc đặt exporter gần ứng dụng để mỗi Prometheus target có ownership rõ. Không dùng TCP load balancer round-robin trước Prometheus exporter rồi coi đó là một endpoint tổng hợp stateful.

### Phương án phù hợp theo phạm vi

| Môi trường | Topology đáng cân nhắc | Điều kiện |
| --- | --- | --- |
| Một service trong một cụm | Một Collector nhận OTLP → expose → Prometheus scrape | Prometheus reach Collector |
| Hệ nhiều exporters legacy | Collector Prometheus receiver → remote write | Scrape discovery/labels rõ |
| Edge chỉ outbound | Collector gateway → remote write/OTLP | Queue/durable buffer, link recovery |
| Nhiều tenant | Collector gateway pool và backend multi-tenant | Auth mapping/quotas, anti-dup |
| Local alerts khi WAN down | Full Prometheus/ruler tại chỗ + backend trung tâm | Collector alone không có local rule engine |

## 17. Thiết kế labels và giới hạn cardinality

OTel resource attributes và Prometheus labels đều tham gia xác định **danh tính time series**. Sai lầm hay gặp là biến những thuộc tính thay đổi theo từng request thành labels:

```text
http_server_requests_total{
  user_id="928319",
  trace_id="abc-def-unique",
  path="/orders/928319"
}
```

Thay bằng dimensions hữu hạn:

```text
http_server_requests_total{
  service="checkout",
  method="GET",
  route="/orders/{order_id}",
  status_class="2xx"
}
```

### Một bảng review nhãn

| Thuộc tính | Có nên đưa lên metric labels? | Lý do |
| --- | --- | --- |
| `service.name` | Thường có | Nhận diện service |
| `deployment.environment.name` | Có khi cần | Phân production/staging |
| `k8s.cluster.name` | Có theo data contract | Phân cụm và HA |
| `http.route` đã template | Có thể | Số route hữu hạn |
| `http.response.status_code` | Có thể | Giá trị hữu hạn; cân nhắc status class |
| `service.instance.id` | Có thể ở raw metrics | Instance churn tăng cardinality |
| `k8s.pod.uid` | Cân nhắc kỹ | Cao và churn sau rollout |
| `http.target` chứa IDs/query | **Không** | Cardinality/PII |
| `user.id`/`session.id` | **Không** | Bảo mật và high cardinality |
| `trace_id`/`span_id` | Không làm label time-series | Dùng exemplars/traces thay thế |

### Đừng đổi label name không có versioning

Nếu trước khi chuyển OTel→Prometheus, dashboard dùng `service="checkout"` nhưng translator mới chỉ xuất `service_name="checkout"` hoặc metadata trong `target_info`, PromQL selectors cũ có thể không match. Phải kiểm chứng **metric names, label names, types và units** qua `/metrics`/Query API trước khi cutover và có migration rule rõ.

## 18. Bảo mật: Collector không phải cổng nhận dữ liệu public mặc định

Một Collector có thể expose OTLP receivers trên `0.0.0.0:4317/4318` hoặc Prometheus exporter trên `0.0.0.0:8889`. Đây là **bind address nội bộ container**, không có nghĩa an toàn nếu publish host port ra Internet.

**Biện pháp tối thiểu:**

1. OTLP ingress dùng TLS/mTLS hoặc authenticated ingress/gateway theo mức tin cậy; không mở anonymous receiving từ mạng công cộng.
2. Prometheus scrape endpoint có network policy để chỉ scraping servers tin cậy truy cập.
3. Remote Write/OTLP outbound dùng TLS, token/mTLS, certificate validation; không hard-code secrets thật trong YAML/Git.
4. Hạn chế resource attrs/labels chứa PII, URL query strings, auth headers, trace IDs.
5. Cấp file-storage/WAL volume có đúng ownership, encryption/permissions nếu chứa dữ liệu nhạy cảm.
6. Multi-tenant backend phải xác thực tenant via gateway/identity, không tin header client tự khai báo.
7. Có scrape `sample_limit`/OTLP rate limits và memory limiter để tránh DoS từ một source sai.
8. Health/pprof/zpages/debug endpoints không public; chỉ bật theo nhu cầu và kiểm soát quyền.
9. Kiểm tra pipelines không vô tình forward **traces/logs** đến endpoint chỉ nhận metrics.
10. Đối chiếu exporter/relabel/filter config với data governance trước khi gửi telemetry ra khỏi vùng.

### Auth fragment minh họa

```yaml
exporters:
  otlphttp/secured:
    endpoint: https://otel-gateway.example.invalid
    headers:
      Authorization: "Bearer REPLACE_WITH_SECRET_INJECTION"
```

Đây chỉ là cú pháp minh họa để chỉ vị trí auth; **không commit token thật** hoặc dùng chuỗi placeholder trong production. Với Collector distributions hiện hành có thể dùng biến môi trường hoặc auth extensions/workload identity đã được xác minh.

### Giữ cấu hình an toàn ngay cả trong lab

Lab dùng HTTP **chỉ trong Compose network** và host ports được bind **127.0.0.1**; demo này không có HA, TLS, authentication hoặc retention chuyên dụng. Không tái sử dụng nguyên Compose để vận hành Internet-facing ingestion.

## 19. Lab: hai pipelines tách biệt trong một Collector

Lab gồm **một demo application Python**, **một OpenTelemetry Collector Contrib** và **hai Prometheus servers độc lập**:

```mermaid
flowchart TB
  APP["demo-app: Python stdlib"]
  APP -->|"OTLP/HTTP POST :4318"| O["Collector otlp receiver"]
  O --> B1["batch processor"]
  B1 --> PX["Collector prometheus exporter :8889"]
  PX -->|"Prometheus pull /metrics"| PP["prometheus-pull :9090\nTSDB A"]
  APP -->|"Prometheus exposition GET :8000"| R["Collector prometheus receiver"]
  R --> B2["batch processor"]
  B2 --> RW["Collector prometheus_remote_write"]
  RW -->|"POST /api/v1/write"| PR["remote-receiver :9090\nTSDB B"]
```

### Hai metric families hoàn toàn riêng

| Nguồn | Input của Collector | Output của Collector | TSDB kỳ vọng |
| --- | --- | --- | --- |
| `lab.otel.orders` và `lab.otel.temperature_celsius` | OTLP/HTTP | `/metrics` ở `collector:8889` | **prometheus-pull** |
| `lab_source_requests_total` và `lab_source_queue_depth` | Prometheus scrape | Remote Write push | **remote-receiver** |

Việc tách metric names làm cho kết quả **có/không có series** ở từng TSDB là một test rất rõ: `lab_otel_orders_total` không tự xuất hiện ở remote receiver, và `lab_source_requests_total` không tự xuất hiện ở Prometheus pull nếu không cố ý thêm một pipeline khác.

### Bộ tiêu chí PASS

1. Collector nhận OTLP/HTTP từ app, exporter `:8889/metrics` trả metric names đã translate.
2. Prometheus pull có `up{job="otel-exposition"}=1` và query OTLP-origin metric được.
3. Collector Prometheus receiver scrape `demo-app:8000`, rồi PRW exporter gửi samples.
4. Prometheus remote receiver **không scrape demo-app trực tiếp** nhưng query được `lab_source_requests_total`.
5. Source process và target health **không được nhầm** với Collector self metrics.
6. Dừng receiver thử trong lab gây retry/backlog ở PRW exporter, không làm pipeline OTLP exposition đổi data path.
7. Restart/resume receiver rồi query samples mới; không coi bài test outage ngắn chứng minh exactly-once durability.

### Những gì lab không có

Không có production TLS/auth, HA, Kubernetes RBAC, object-store storage dài hạn, tenant isolation, persistent PRW WAL, rolling upgrades hoặc multi-cluster dedup. Các tệp trong phần sau là **tệp người học tự tạo**; Worker chỉ chỉnh sửa bài Markdown được giao.

## 20. Chuẩn bị Docker Compose, ports và thư mục

Yêu cầu **Docker Compose V2**, terminal Bash/zsh (hoặc tương đương), ba ports host còn trống: **8889, 9090, 9091**. Cổng OTLP 4318 và app 8000 chỉ cần bên trong Compose network.

```bash
mkdir -p otel-collector-prometheus-lab/config
mkdir -p otel-collector-prometheus-lab/app
cd otel-collector-prometheus-lab
```

```text
otel-collector-prometheus-lab/
├── compose.yaml
├── app/
│   └── app.py
└── config/
    ├── collector.yaml
    ├── prometheus-pull.yml
    └── prometheus-remote.yml
```

### Phiên bản image minh họa

| Image | Vai trò |
| --- | --- |
| `otel/opentelemetry-collector-contrib:0.166.0` | Collector Contrib với OTLP, Prometheus receiver/exporter và Remote Write exporter |
| `prom/prometheus:v3.5.0` | Hai Prometheus server độc lập |
| `python:3.12-alpine` | Demo app, chỉ dùng Python standard library |

Các tags được chọn để minh họa và tái lập tương đối, không phải khuyến nghị chạy mãi trên production. Collector 0.166.0 là một release được công bố cuối tháng 11/2026; nếu image của bạn khác, cần kiểm tra tên component/flags qua config validation. Mỗi phiên bản có thể khác cách chuyển metrics và cấu hình queue.

### Host ports

| URL trên máy học | Vai trò | Lưu ý |
| --- | --- | --- |
| `http://127.0.0.1:8889/metrics` | Collector Prometheus exporter | **Application metrics từ OTLP**, không phải Prometheus Query API |
| `http://127.0.0.1:9090` | Prometheus pull server/query | Scrape Collector 8889 |
| `http://127.0.0.1:9091` | Prometheus remote receiver/query | Nhận Remote Write từ Collector |
| `http://collector:4318/v1/metrics` | OTLP/HTTP receiver trong Compose | App POST, không cần host publish |
| `http://demo-app:8000/metrics` | Python Prometheus exposition trong Compose | Collector scrape |

Các container dùng **service DNS** (ví dụ `collector:8889`) trên mạng Compose, **không dùng 127.0.0.1** để gọi container khác. Trong mỗi container, loopback `127.0.0.1` chính là container đó.

## 21. App Python: vừa phát OTLP cumulative Sum vừa expose Prometheus metrics

Tạo `app/app.py`:

```python
import json
import os
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STARTED_MONOTONIC = time.monotonic()
STARTED_UNIX_NANO = time.time_ns()
OTLP_URL = os.environ.get(
    "OTLP_URL", "http://collector:4318/v1/metrics"
)


def prom_text():
    seconds = max(0, int(time.monotonic() - STARTED_MONOTONIC))
    lines = [
        "# HELP lab_source_requests_total Requests from legacy exposition.",
        "# TYPE lab_source_requests_total counter",
        (
            'lab_source_requests_total{service="checkout",code="200"} '
            + str(seconds * 3)
        ),
        "# HELP lab_source_queue_depth Pending jobs.",
        "# TYPE lab_source_queue_depth gauge",
        'lab_source_queue_depth{service="checkout"} 4',
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is supported")
            return

        payload = prom_text()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def attr(key, value):
    return {"key": key, "value": {"stringValue": value}}


def emit_otlp():
    count = 0
    while True:
        count += 5
        now = str(time.time_ns())

        body = {
            "resourceMetrics": [
                {
                    "resource": {
                        "attributes": [
                            attr("service.name", "demo-checkout"),
                            attr("deployment.environment.name", "lab"),
                        ]
                    },
                    "scopeMetrics": [
                        {
                            "scope": {"name": "lab.manual.otlp"},
                            "metrics": [
                                {
                                    "name": "lab.otel.orders",
                                    "unit": "1",
                                    "sum": {
                                        "aggregationTemporality": 2,
                                        "isMonotonic": True,
                                        "dataPoints": [
                                            {
                                                "attributes": [
                                                    attr("route", "/checkout")
                                                ],
                                                "startTimeUnixNano": str(
                                                    STARTED_UNIX_NANO
                                                ),
                                                "timeUnixNano": now,
                                                "asInt": str(count),
                                            }
                                        ],
                                    },
                                },
                                {
                                    "name": "lab.otel.temperature_celsius",
                                    "gauge": {
                                        "dataPoints": [
                                            {
                                                "attributes": [
                                                    attr("sensor", "room-a")
                                                ],
                                                "timeUnixNano": now,
                                                "asDouble": 24.0 + count % 3,
                                            }
                                        ]
                                    },
                                },
                            ],
                        }
                    ],
                }
            ]
        }

        req = urllib.request.Request(
            OTLP_URL,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=3) as response:
                print(
                    "OTLP HTTP:",
                    response.status,
                    "orders:",
                    count,
                    flush=True,
                )
        except (urllib.error.URLError, TimeoutError) as exc:
            print("OTLP send failed:", exc, flush=True)
        time.sleep(5)


threading.Thread(target=emit_otlp, daemon=True).start()
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### Vì sao dùng Python standard library thay vì SDK?

Lab muốn người học **nhìn trực tiếp payload OTLP/HTTP JSON** và hai dòng dữ liệu độc lập. Mã tạo OTLP protobuf-JSON JSON mapping với `resourceMetrics/scopeMetrics/metrics` và đặt **`aggregationTemporality=2` (CUMULATIVE)**, `isMonotonic=true` cho Sum. Trong ứng dụng thật, hãy dùng OpenTelemetry SDK/auto-instrumentation để có lifecycle, export retries, aggregation và context propagation chuẩn — không sao chép đoạn emitter thủ công này làm SDK production.

### Quan sát những giá trị kỳ vọng

- OTLP `lab.otel.orders` tăng **5 events mỗi ~5 giây**, `rate` ở Prometheus pull có thể gần **1 order/s** khi đủ samples.
- OTLP Gauge `lab.otel.temperature_celsius` dao động trong lab, không phải Counter.
- Legacy exposition Counter `lab_source_requests_total` tăng **3 requests/s** từ uptime.
- Legacy Gauge `lab_source_queue_depth` bằng **4**.
- Nếu app restart, cumulative Sum/Counter bắt đầu lại từ state mới và **start timestamp mới**; Prometheus rate query có thể có gap/reset tùy scrape/lifecycle.

### Một nhược điểm chủ ý của lab

Python thread gửi OTLP **không có persistent retry queue**. Nếu Collector down tại thời điểm POST, app log lỗi và tiếp tục gửi giá trị cumulative mới ở vòng sau; điều này có thể cho phép query Counter tăng trở lại nếu Collector tiếp tục nhận samples, nhưng **không khôi phục mọi sample timestamps của khoảng outage**. Không suy từ lab rằng SDK/Collector cam kết exactly-once delivery.

## 22. Collector YAML: hai pipelines độc lập

Tạo `config/collector.yaml`:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

  prometheus:
    config:
      scrape_configs:
        - job_name: legacy-app
          scrape_interval: 5s
          scrape_timeout: 3s
          metrics_path: /metrics
          static_configs:
            - targets: ["demo-app:8000"]

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 256
    spike_limit_mib: 64

  batch/otlp:
    timeout: 5s
    send_batch_size: 100

  batch/remote:
    timeout: 5s
    send_batch_size: 100

exporters:
  prometheus:
    endpoint: 0.0.0.0:8889
    translation_strategy: UnderscoreEscapingWithSuffixes

  prometheus_remote_write:
    http:
      endpoint: http://remote-receiver:9090/api/v1/write
    remote_write_queue:
      enabled: true
      queue_size: 10000
      num_consumers: 1
    max_batch_request_parallelism: 1

service:
  pipelines:
    metrics/otlp_to_pull:
      receivers: [otlp]
      processors: [memory_limiter, batch/otlp]
      exporters: [prometheus]

    metrics/legacy_to_remote:
      receivers: [prometheus]
      processors: [memory_limiter, batch/remote]
      exporters: [prometheus_remote_write]
```

### Đọc từng dòng như luồng dữ liệu

**Pipeline A — OTLP → pull:** `otlp` nhận `lab.otel.*` từ demo app, `prometheus` exporter tạo `/metrics` tại 8889. Chỉ Prometheus pull server scrape endpoint đó.

**Pipeline B — legacy scrape → push:** `prometheus` receiver tự scrape demo-app trên 8000, `prometheus_remote_write` push samples sang `remote-receiver:9090/api/v1/write`.

Hai exporters không cùng xuất từ một pipeline. Điều này **cố ý tránh duplicate ingestion** và giúp phân biệt endpoint/label semantics. Collector dùng hai instances `batch` độc lập để tránh trộn định nghĩa pipeline; một `memory_limiter` shared theo khả năng framework. Với lab receiver không bật out-of-order ingestion, `num_consumers: 1` và `max_batch_request_parallelism: 1` trong PRW exporter giúp giới hạn concurrent sends để giảm nguy cơ đảo thứ tự samples; vẫn phải kiểm tra timestamp và nguồn duplicate.

### Kiểm tra tên component theo version

YAML trên dùng tên `prometheus_remote_write`, `http.endpoint` và `remote_write_queue` theo tài liệu component hiện đại. Một số Collector cũ dùng `prometheusremotewrite` hoặc `endpoint` top-level. Nếu Collector báo `unknown type`, `invalid keys` hoặc `error decoding configuration`, phải đối chiếu component docs đúng image thay vì đoán tên tùy ý. Trong production nên pin **image digest và cùng version** cho Collector deployment, không để một Pod âm thầm nâng version.

### Vì sao chưa bật persistent WAL?

Lab tập trung **mô hình pull vs push**, không hứa recovery khi Container restart. `remote_write_queue` ở đây là một queue có giới hạn; nếu yêu cầu bền qua process restart, phải **xác minh exporter WAL support** của version và cấp volume bền tương ứng. Không mô tả cấu hình lab này là storage layer dài hạn.

### Nếu muốn chỉ xuất một subset metrics

Ví dụ dùng `filter` processor trên pipeline thứ hai hoặc `metric_relabel_configs` ở Prometheus receiver. Tuy nhiên, metric bị lọc **trước khi remote-write** không có ở remote backend. Khi điều tra “Collector scrape được nhưng receiver thiếu metric”, phải kiểm tra cả filters, transforms và exporters, không chỉ network.

## 23. Hai Prometheus configs: một scraper và một receiver

Tạo `config/prometheus-pull.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 10s

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["prometheus-pull:9090"]

  - job_name: otel-exposition
    scrape_interval: 5s
    metrics_path: /metrics
    static_configs:
      - targets: ["collector:8889"]
```

Tạo `config/prometheus-remote.yml`:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: receiver-self
    static_configs:
      - targets: ["remote-receiver:9090"]
```

**Quan trọng:**

- `prometheus-pull` **không scrape demo-app**, chỉ scrape Collector `:8889` (và self).
- `remote-receiver` **không scrape demo-app**, chỉ scrape self. Metrics `lab_source_*` đến từ Collector Remote Write.
- `remote-receiver` phải chạy với `--web.enable-remote-write-receiver` thì endpoint `POST /api/v1/write` mới hoạt động.
- Hai TSDB giữ trên **hai Docker named volumes khác nhau**; không có sự liên thông local giữa chúng.

### `up` của hai paths khác nhau

Ở Prometheus pull:

```promql
up{job="otel-exposition"}
```

được tạo khi **Prometheus pull scrape Collector**.

Ở remote receiver:

```promql
up{job="receiver-self"}
```

được tạo khi **remote receiver scrape chính nó**. Collector Prometheus receiver có thể sinh scrape-health series từ job `legacy-app`, nhưng sự hiện diện/labels của chúng ở remote phụ thuộc PRW translator, filters và pipeline. Đừng dùng `up{job="receiver-self"}` để kết luận app đang được Collector scrape UP.

## 24. Docker Compose: bốn services và hai volumes

Tạo `compose.yaml`:

```yaml
services:
  remote-receiver:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9091:9090"
    volumes:
      - ./config/prometheus-remote.yml:/etc/prometheus/prometheus.yml:ro
      - remote-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
      - --web.enable-remote-write-receiver

  collector:
    image: otel/opentelemetry-collector-contrib:0.166.0
    restart: unless-stopped
    command: ["--config=/etc/otelcol-contrib/config.yaml"]
    ports:
      - "127.0.0.1:8889:8889"
    volumes:
      - ./config/collector.yaml:/etc/otelcol-contrib/config.yaml:ro
    depends_on:
      - remote-receiver

  demo-app:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "-u", "/app/app.py"]
    volumes:
      - ./app/app.py:/app/app.py:ro
    environment:
      OTLP_URL: http://collector:4318/v1/metrics
    depends_on:
      - collector

  prometheus-pull:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus-pull.yml:/etc/prometheus/prometheus.yml:ro
      - pull-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - collector

volumes:
  pull-data:
  remote-data:
```

### Không nhầm `prometheus-pull:9090` với host port 9090

Trong Compose, containers gọi qua DNS `prometheus-pull:9090` và `remote-receiver:9090`; host ports lần lượt **9090** và **9091** chỉ là hai ánh xạ cổng khác nhau trên máy người học. Collector gửi PRW tới `remote-receiver:9090/api/v1/write`, **không phải `127.0.0.1:9091` bên trong Collector**.

### Startup order không bằng readiness

`depends_on` chỉ đảm bảo thứ tự tạo container, **không** đợi OTLP receiver/proxy/Prometheus TSDB sẵn sàng nhận lưu lượng. Python demo app có retry mỗi vòng gửi; Collector PRW exporter có cơ chế retry theo cấu hình/implementation. Log error đầu tiên lúc startup chưa chứng minh cấu hình sai.

### Không phải có `restart: unless-stopped` là data bền

Restart policy chỉ khởi chạy lại process. Nếu Collector có queue in-memory và container bị tạo mới, các batches chưa gửi có thể mất. Các Prometheus containers dùng named volumes riêng nên TSDB local có khả năng giữ data qua container restart trong phạm vi volume, nhưng **không phải replication, DR hay backup**.

## 25. Validate cấu hình và khởi động lab

Từ thư mục `otel-collector-prometheus-lab`:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus-pull \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool remote-receiver \
  check config /etc/prometheus/prometheus.yml
```

Collector config validation có thể dùng command của binary cùng image:

```bash
docker compose run --rm --no-deps collector \
  validate --config=/etc/otelcol-contrib/config.yaml
```

**Lưu ý:** Collector CLI subcommands/flags `validate`/`components` và layout binary có thể khác theo version. Nếu lệnh trên không được image hỗ trợ, dùng `docker compose logs collector` sau startup và tham khảo `--help` của binary đã pin để biết lệnh validation chính xác. `docker compose config` kiểm tra YAML Compose, **không** kiểm chứng cấu hình nội bộ Collector hoặc Prometheus.

Khởi động:

```bash
docker compose up -d
docker compose ps
```

Kiểm tra logs:

```bash
docker compose logs --tail=80 collector
docker compose logs --tail=80 demo-app
docker compose logs --tail=80 prometheus-pull
docker compose logs --tail=80 remote-receiver
```

Trong log `demo-app` kỳ vọng thấy các lần `OTLP HTTP: 200` hoặc response thành công khác tùy collector protocol; có thể có vài lỗi kết nối lúc đầu do startup ordering. Nếu lặp lại mã lỗi 400/404/415, kiểm tra OTLP JSON mapping, URL `/v1/metrics`, content-type và receiver.

### Kiểm tra readiness hai Prometheus

```bash
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9091/-/ready'
```

Readiness chỉ là service health, không chứng minh ứng dụng đã phát metric, Collector đã translate hay receiver đã ingest được một point. Các phần thử tiếp theo kiểm tra từng hop.

## 26. Thí nghiệm A: OTLP/HTTP → Collector `/metrics` → Prometheus pull

### Bước 1 — Xem Prometheus exposition do Collector tạo

```bash
curl -fsS 'http://127.0.0.1:8889/metrics'
```

Sau khi demo app gửi OTLP thành công, có thể thấy các series tên gần như:

```text
# TYPE lab_otel_orders_total counter
lab_otel_orders_total{route="/checkout",...} 10

# TYPE lab_otel_temperature_celsius gauge
lab_otel_temperature_celsius{sensor="room-a",...} 25
```

`...` chỉ **các labels phát sinh theo phiên bản/translator**, không phải cú pháp exposition thực để copy vào một exporter. Tên các metric và suffix được quy định bởi `translation_strategy: UnderscoreEscapingWithSuffixes`; nếu không thấy đúng `lab_otel_orders_total`, **đọc `/metrics` thật**, kiểm tra `otel` receiver, translation lỗi và thay đổi naming trước khi sửa PromQL.

### Bước 2 — Query từ Prometheus pull server

```bash
curl -fsSG \
  --data-urlencode 'query=lab_otel_orders_total' \
  'http://127.0.0.1:9090/api/v1/query'
```

Kỳ vọng result vector có một series orders Counter với label `route="/checkout"` (các resource attributes khác có thể xuất qua `target_info` thay vì gắn vào đây).

Query Gauge:

```bash
curl -fsSG \
  --data-urlencode 'query=lab_otel_temperature_celsius' \
  'http://127.0.0.1:9090/api/v1/query'
```

Kỳ vọng Gauge dao động trong phạm vi app demo (24–26 theo công thức), không phải một Counter tăng vô hạn.

### Bước 3 — Tính rate

```promql
sum by (route) (
  rate(lab_otel_orders_total[1m])
)
```

Sau khi Collector đã expose và Prometheus scrape đủ ít nhất **hai mẫu** trong range, kết quả có thể xấp xỉ **1 order/s**. Nếu query rỗng sau vài giây đầu, đọc raw Counter và trạng thái scrape trước. **Không chạy `rate` trực tiếp trên OTel Delta points chưa được chuyển thành Cumulative**.

### Bước 4 — Kiểm tra Collector target `up`

```promql
up{job="otel-exposition"}
```

Nếu bằng 1, Prometheus pull đang scrape Collector `:8889`. Nó **không** khẳng định `demo-app` còn gửi OTLP và **không** nói PRW path đang hoạt động.

### Bước 5 — Kiểm tra metric names theo translator

Nếu source OTel khai báo `lab.otel.orders`, exporter có thể đổi thành `lab_otel_orders_total` với suffix. Dùng:

```promql
{__name__=~"lab_otel_.*"}
```

để liệt kê các series có prefix này ở Prometheus pull. Tránh đặt matcher `{__name__=~".*"}` mà không hiểu quy tắc selector hợp lệ và query cost; dùng regex có phạm vi rõ.

### Nếu chỉ thấy `target_info`

Collector đã có resource metadata nhưng thiếu business metrics có thể do OTLP payload sai, `isMonotonic/temporality` không hợp lệ, exporter translation lỗi hoặc một processor drop metrics. Không coi `target_info` xuất hiện là bằng chứng các Counter đã tới.

## 27. Thí nghiệm B: Collector tự scrape app rồi push Remote Write

### Bước 1 — Chứng minh demo app có `/metrics` riêng

Vì demo-app không publish host port, gọi ngay bên trong container:

```bash
docker compose exec demo-app python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/metrics").read().decode())'
```

Kỳ vọng:

```text
lab_source_requests_total{service="checkout",code="200"} ...
lab_source_queue_depth{service="checkout"} 4
```

Đây là **Prometheus exposition của ứng dụng**, không đi qua OTLP. Collector `prometheus` receiver sẽ là client scrape endpoint này mỗi 5 giây.

### Bước 2 — Chứng minh receiver TSDB có metric dù không trực tiếp scrape app

Tại Prometheus Remote Write receiver:

```bash
curl -fsSG \
  --data-urlencode 'query=lab_source_requests_total' \
  'http://127.0.0.1:9091/api/v1/query'
```

Kỳ vọng raw Counter đến qua PRW path, có labels nhận diện job/instance từ Collector receiver và service/code. Labels cụ thể tùy OTel translation/version, nên kiểm tra JSON result thay vì giả định chúng giống hoàn toàn target labels của một Prometheus server scrape trực tiếp.

Query Queue Gauge:

```bash
curl -fsSG \
  --data-urlencode 'query=lab_source_queue_depth' \
  'http://127.0.0.1:9091/api/v1/query'
```

Kỳ vọng **4**, nếu receiver đã ingest point.

### Bước 3 — Tính request rate

```promql
sum by (service) (
  rate(lab_source_requests_total[1m])
)
```

Với exporter Python dùng `int(monotonic_seconds) * 3`, kỳ vọng khoảng **3 requests/s** khi đủ samples và không có gaps. Nếu không có data, query raw metric và kiểm tra Collector PRW exporter logs/errors.

### Bước 4 — So sánh hai TSDB để chứng minh không copy nhầm

| Query | Prometheus pull `:9090` | Remote receiver `:9091` |
| --- | --- | --- |
| `lab_otel_orders_total` | **Có** | Không kỳ vọng có |
| `lab_otel_temperature_celsius` | **Có** | Không kỳ vọng có |
| `lab_source_requests_total` | Không kỳ vọng có | **Có** |
| `lab_source_queue_depth` | Không kỳ vọng có | **Có** |
| `up{job="otel-exposition"}` | **Có** | Không kỳ vọng có |
| `up{job="receiver-self"}` | Không kỳ vọng có | **Có** |

Mỗi query HTTP 200 `status="success"` với `result=[]` ở **TSDB không chịu trách nhiệm metric** là kết quả đúng thiết kế. Nếu cùng series bất ngờ xuất hiện ở cả hai, kiểm tra thêm scrape jobs/exporters đã bị copy hoặc config thật không còn tách biệt.

### Phân biệt `target_info`

OTLP-exporter path và Prometheus-receiver-to-PRW path có thể sinh `target_info`/metadata theo semantics khác nhau. Không dùng `target_info` làm phép thử rằng hai business Counter là cùng stream. Trước khi join resource attributes với metrics, cần kiểm tra labels `job/instance` và mapping thực tế.

## 28. Thí nghiệm C: dữ liệu mất ở đâu nếu source ngừng gửi?

### Kịch bản 1 — Chỉ OTLP sender ngừng nhưng Collector vẫn chạy

Ví dụ sửa app chỉ để tạm dừng thread `emit_otlp` trong **lab**, giữ HTTP `/metrics` server hoạt động. Collector Prometheus exporter có thể tiếp tục expose **giá trị cuối** trong một khoảng `metric_expiration`, rồi ngừng xuất series nếu không có updates. Tại Prometheus pull, `up{job="otel-exposition"}` có thể vẫn là 1 vì Collector endpoint khỏe.

**Không kết luận orders rate = 0** chỉ từ `up=1`. Một Counter cumulative ngừng tăng nhưng vẫn được expose có thể trả `rate=0` trong một khoảng; sau khi series không còn được expose hoặc stale, query có thể trả **vector rỗng**. Cần đánh giá metadata/source heartbeat để phân biệt “không có đơn hàng thật” và “source không gửi telemetry”.

### Kịch bản 2 — Collector ngừng

Trong lab:

```bash
docker compose stop collector
```

Kết quả mong đợi:

- Prometheus pull không reach `collector:8889`, target `up{job="otel-exposition"}` có thể thành 0 sau lần scrape lỗi.
- Demo app có thể tiếp tục expose legacy `/metrics` trên 8000 nhưng **không còn Collector scrape nó**.
- Demo app log OTLP send failures vì không kết nối được endpoint 4318.
- Remote receiver không nhận samples mới từ PRW path; instant query có thể còn data trong lookback ngắn, rồi stale/absent.

Khởi động lại:

```bash
docker compose start collector
```

**Collector restart không bảo đảm bù lại mọi điểm bị bỏ qua**. Python OTLP emitter gửi cumulative value sau restart, giúp phục hồi số đếm trạng thái nếu identity được giữ; những timestamps trước đó vẫn có thể không còn. Legacy Prometheus exporter giữ value cumulative, nên lần scrape mới có thể tiếp tục Counter nhưng không backfill mỗi missed scrape.

### Đừng diễn giải vector rỗng thành zero

```promql
absent(lab_otel_orders_total)
```

giúp phát hiện việc metric không có ở thời điểm đánh giá tại Prometheus pull, nhưng chỉ dùng khi **expected metric identity/tenant** rõ. `absent` không tự giải thích nguyên nhân mất: app down, Collector down, exporter expiration, Prometheus scrape lỗi, metric renaming hay filter đều có thể làm series biến mất.

## 29. Thí nghiệm D: Remote Write receiver ngừng và phục hồi

Chỉ chạy với **lab**, không dừng receiver production.

### Bước 1 — Xác nhận baseline

Trước khi dừng, query ở `:9091`:

```promql
lab_source_queue_depth
```

```promql
rate(lab_source_requests_total[1m])
```

### Bước 2 — Dừng Remote Write receiver

```bash
docker compose stop remote-receiver
```

Collector vẫn tiếp tục:

- Nhận OTLP/HTTP từ demo-app, expose `:8889`.
- Scrape legacy `demo-app:8000/metrics`.
- Cố gửi PRW nhưng receiver unreachable, queue/retry/backpressure tùy exporter.

Kiểm tra logs:

```bash
docker compose logs --tail=100 collector
```

Trong khi receiver down, **không query được receiver** để xem pending metrics. Cần đọc Collector self-telemetry qua một tuyến quan sát độc lập (nếu đã cấu hình) hoặc logs, rồi kiểm tra data khi khôi phục. Prometheus pull `:9090` vẫn có thể query OTLP-origin metrics nếu Collector và app khỏe.

### Bước 3 — Khôi phục

```bash
docker compose start remote-receiver
docker compose ps
```

Kiểm tra Collector logs, receiver readiness và samples ở Query API:

```bash
curl -fsSG \
  --data-urlencode 'query=lab_source_requests_total' \
  'http://127.0.0.1:9091/api/v1/query'
```

Nếu queue có dữ liệu chưa hết hạn và exporter retry thành công, một số buffered samples có thể được chuyển khi receiver trở lại. **Không khẳng định tất cả samples đều được replay**: queue capacity, retries, WAL/persistence và server out-of-order policy đều giới hạn kết quả.

### Bước 4 — So data freshness

```promql
time() - timestamp(lab_source_requests_total)
```

Đây là **tuổi của instant-selected sample** ở receiver. Nếu series stale/absent thì kết quả có thể rỗng, không tự tăng mãi; cần kết hợp missing-data check và expected source inventory.

## 30. Nhánh tùy chọn: gửi OTLP trực tiếp đến Prometheus server

Để so sánh với PRW, Prometheus có thể bật:

```text
--web.enable-otlp-receiver
```

và nhận OTLP/HTTP POST:

```text
http://prometheus:9090/api/v1/otlp/v1/metrics
```

Một **fragment thay thế** cho exporter config của Collector:

```yaml
exporters:
  otlphttp/prometheus:
    metrics_endpoint: http://prometheus:9090/api/v1/otlp/v1/metrics
```

Sau đó gắn exporter này vào **pipeline metrics chỉ định**, bật Prometheus flag và áp dụng `otlp.promote_resource_attributes` nếu cần labels. Đây **không phải cấu hình đang chạy trong Compose lab**: để thử, phải sửa tệp config, target backend và startup flags một cách có chủ đích, tránh cả OTLP và PRW cùng ghi một metric stream.

### Ba đường nhìn gần giống nhưng thực chất khác

| Đường | Receiver endpoint | Payload |
| --- | --- | --- |
| Prometheus pull Collector | `GET /metrics` ở Collector | Prometheus text/OpenMetrics |
| Collector PRW → Prometheus | `POST /api/v1/write` ở Prometheus | Remote Write protobuf/Snappy |
| Collector OTLP HTTP → Prometheus | `POST /api/v1/otlp/v1/metrics` ở Prometheus | OTLP/HTTP protobuf hoặc JSON theo receiver |

Không dùng `curl -X POST -d 'foo 1'` như cách kiểm tra Remote Write/OTLP receiver: payload không đúng sẽ bị từ chối, và điều đó **không chứng minh** server hỏng.

### Không bật receiver công khai không auth

Hai flags `--web.enable-remote-write-receiver` và `--web.enable-otlp-receiver` mặc định tắt vì lý do an toàn trong các Prometheus versions tương ứng. Đặt một HTTP listener cho phép nhiều nguồn push metrics là một **bề mặt tấn công/overload mới**; dùng gateway có auth, TLS, quotas, network policy và tenant mapping đúng kiến trúc.

## 31. Fan-out và nhiều pipelines: sao chép dữ liệu có chủ đích, không phải free HA

Một Collector có thể gửi **cùng metrics** đến nhiều exporters:

```yaml
service:
  pipelines:
    metrics/example:
      receivers: [otlp]
      processors: [batch]
      exporters:
        - prometheus
        - prometheus_remote_write
```

Fragment trên chỉ minh họa **fan-out**, giả định các component `batch`/exporters đã được định nghĩa; **không phải** lab chính đang chạy. Nó có thể hữu ích khi:

- Migrating dashboards sang một backend mới và cần **shadow comparison** trong thời gian giới hạn.
- Gửi metrics đến **hai hệ thống khác nhau** có ownership/retention riêng.
- Expose local `/metrics` để debug và remote-write central để lưu giữ metrics theo chính sách.

Nhưng có rủi ro:

1. **Hai exporters có failure behavior độc lập**; một thành công, một fail không phải transaction atomic.
2. Nếu một Prometheus server vừa scrape Collector exporter vừa nhận PRW cùng stream, có thể tạo duplicate/OOO samples.
3. Nếu fan-out thành công tới hai backend nhưng Grafana global query cả hai cùng một logical source, `sum` có thể double count.
4. Batches, queue, memory/disk và bandwidth tăng theo số destinations.
5. Một exporter lỗi có thể tạo backpressure/retry tùy pipeline implementation; cần load/failure tests trước production.

### Quy tắc an toàn khi migration

Dùng **các backend/tenants tách biệt** để so parity, ghi rõ nơi nào là authoritative. Đừng bỏ nhãn `replica` hoặc thêm ngẫu nhiên một label `unique_copy` để “chống trùng” mà không sửa dashboard: một bản copy tách series có thể chuyển lỗi từ collision sang **double counting**.

### Fan-out không phải HA replication

Hai remote-write destinations nhận cùng samples không tự tạo quorum, atomic write hay consistent replay. Khi một backend down, Collector có thể tiếp tục gửi đến backend kia, nhưng phạm vi mất samples và data freshness của mỗi nơi khác nhau. Nếu yêu cầu HA production, dùng backend replication/queue architecture và recovery contract phù hợp.

## 32. Tự giám sát Collector: theo dõi từng hop chứ không chỉ process UP

Collector có **internal telemetry** metrics, logs và có thể traces. Tên metric và endpoint self-telemetry đã thay đổi qua versions; ví dụ:

```text
otelcol_receiver_accepted_metric_points
otelcol_receiver_refused_metric_points
otelcol_exporter_sent_metric_points
otelcol_exporter_send_failed_metric_points
otelcol_exporter_queue_size
otelcol_exporter_queue_capacity
otelcol_process_memory_rss
```

**Các tên trên chỉ là ví dụ nhóm metrics hay gặp**, không đảm bảo mọi tên đều có mặt dưới dạng Prometheus exposition với suffix `_total` hay ở mọi phiên bản Collector. Một số internal metric points dùng tên OTLP hoặc được dịch khi xuất qua Prometheus; luôn quan sát `/metrics`/OTLP internal telemetry thật trước khi viết alert.

### Ba nhóm monitoring thiết yếu

**Input/receiver:**

- Số accepted/refused metric points theo receiver ID.
- OTLP HTTP 4xx/5xx, decoding errors, resource attribute validation.
- Prometheus receiver target health, scrape duration và samples.
- Tốc độ data vào theo metric family/tenant và series churn.

**Processors:**

- Memory limiter từ chối points hay process memory gần giới hạn.
- Filter/transform drops và conversion failures.
- Batch size/timeout, buffer pressure.
- Stateful temporality processor reset/restart hoặc unmatched resource series.

**Output/exporter:**

- Send success/failed, retry attempts, queue size/capacity.
- PRW exporter WAL lag, batches rejected và translated series khi version có metrics đó.
- Network timeout, HTTP codes, tenant quota và remote ACK semantics.
- Latest sample timestamp/receiver data freshness, không chỉ success counter.

### Cách xem internal telemetry trong triển khai thật

Collector có cấu hình `service.telemetry.metrics` để expose hoặc export self metrics tùy version. Ở các bản mới, cấu hình `readers` và OpenTelemetry/Prometheus exporter dành cho internal telemetry có thể khác ví dụ `service.telemetry.metrics.address` đời cũ. **Không hứa Collector luôn mở port 8888**; check CLI/config docs của image 0.166.0 hoặc phiên bản thực tế, không nhầm `:8889` (application Prometheus exporter) với self-telemetry.

### Monitoring khi backend bị lỗi

Nếu chỉ gửi Collector internal telemetry qua **chính Remote Write backend đang down**, các dashboard có thể không hiển thị lỗi trong thời điểm cần nhất. Cân nhắc out-of-band logs/health probes, platform monitoring hoặc independent metrics path (với quyền truy cập an toàn) để phát hiện sự cố của telemetry pipeline.

## 33. PromQL, recording rules và alerts sau Collector

Collector **không** có engine đánh giá PromQL rules tương đương full Prometheus. Cho dù Collector đã nhận và transform dữ liệu, **recording/alerting rules** chạy ở Prometheus server hoặc backend ruler thích hợp.

### Recording rule tại Prometheus pull

```yaml
groups:
  - name: checkout-otel
    interval: 30s
    rules:
      - record: service:lab_otel_orders:rate1m
        expr: |
          sum by (route) (
            rate(lab_otel_orders_total[1m])
          )
```

Fragment này là **rule file tùy chọn**; muốn thực thi, phải tạo file ở Prometheus pull server, mount/khai báo `rule_files` và validate bằng `promtool check rules`. Lab mặc định **chưa nạp** rule này.

### Alert thiếu OTLP metric

```yaml
groups:
  - name: checkout-otel-health
    rules:
      - alert: CheckoutOTLPMetricsMissingLab
        expr: |
          absent(lab_otel_orders_total{route="/checkout"})
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Không thấy OTLP orders metric ở Prometheus pull"
```

Đây là minh họa dành cho **source luôn được kỳ vọng có**. Nếu metric chỉ phát khi có traffic, `absent` có thể báo sai; cần data contract/source heartbeat. Alert rules ở Prometheus server khác Alertmanager: **Prometheus/ruler đánh giá điều kiện**, Alertmanager chỉ routing/grouping/silencing alerts đã sinh ra.

### Cảnh báo đường pull bị mất

```promql
up{job="otel-exposition"} == 0
```

Nếu collector target vẫn trong Prometheus discovery nhưng GET fail, `up=0` là tín hiệu. Nếu target biến mất hoàn toàn khỏi discovery, `up` có thể không có series; cần expected target inventory để nhận biết.

### Cảnh báo đường Remote Write bị mất

Tại receiver:

```promql
absent(lab_source_requests_total)
```

có thể phát hiện thiếu metric, nhưng không tự chỉ nguyên nhân. Kết hợp exporter send failures/queue, receiver ingestion rejects và explicit source heartbeat để giảm false positives. Không dùng `rate(metric[5m])==0` như detector chung cho no-data, vì một series stale/absent có thể làm toàn bộ expression rỗng.

### Không gọi recording rules ở Collector bằng tên processor

Một `transform` processor có thể sửa metric values/attributes hoặc thực thi OTTL statements, nhưng **không tương đương** một Prometheus TSDB-backed recording rules engine với lookback ranges, `rate`, vector matching, `for` và scheduling. Đừng thay thế SLO alerts bằng một processor chỉ đổi labels.

## 34. Runbook: tìm đúng hop khi Prometheus không thấy OTel metric

### Bảng triệu chứng

| Triệu chứng | Tầng nghi ngờ | Kiểm tra đầu tiên |
| --- | --- | --- |
| App OTLP POST báo 404 | Sai `/v1/metrics` path/receiver | OTLP URL, Collector receiver config |
| App OTLP POST báo 415 | Content-Type không đúng | OTLP JSON vs protobuf headers |
| App OTLP POST báo 400 | Invalid OTLP payload/protobuf mapping | Required fields, temporality, timestamps |
| Collector không startup | Component chưa có hoặc invalid YAML | `collector validate`, logs, image tag |
| Collector chạy, `:8889` không reachable | Port/endpoint/container startup | Compose ps/logs, binding |
| `:8889` trả HTTP 200 nhưng thiếu Counter | OTLP source/translator/expiration | App logs, exporter output, errors |
| Counter tên khác kỳ vọng | `translation_strategy`/unit suffix | Raw exposition |
| `target_info` có mà Counter thiếu | Metric conversion/drop | OTLP data types/temporality |
| `up{job="otel-exposition"}=0` | Prometheus→Collector network | Targets/errors, Compose DNS |
| `up=1` nhưng business metric vắng mặt | App source ngừng, expiration/filter | Metric presence, source heartbeat |
| Collector scrape legacy app thất bại | Prometheus receiver DNS/target | App `/metrics`, receiver logs |
| Remote receiver thiếu `lab_source_requests_total` | PRW queue/endpoint/schema | Collector logs, receiver flag |
| Remote write HTTP 404 | Sai `/api/v1/write`/flag | `--web.enable-remote-write-receiver` |
| Remote write HTTP 401/403 | Auth/tenant/gateway | Headers, token, TLS policy |
| Remote write HTTP 429 | Quota/throttle | Tenant limit, retry capability |
| Remote write HTTP 400/422 | Invalid labels/timestamps | PRW translation, OOO, type |
| Queue tăng khi receiver down | Backpressure | Retry/WAL/disk/throughput |
| Data mất sau Collector restart | In-memory queue hoặc source gap | Persistent storage policy |
| Prometheus query `rate` rỗng | Thiếu hai samples/window | Raw series, range, scrape interval |
| Dữ liệu duplicated/đếm đôi | Hai ingest paths/HA replicas | Pipelines, external labels/dedup |
| Metric Gauge “đứng” nhưng `up=1` | Cached exposition chưa expire | Last OTLP update, metric expiration |
| `target_info` join many-to-many | Resource/instance identity trùng | Group keys, info series cardinality |
| Grafana báo no data | Sai datasource/labels/time | Query API đúng TSDB |
| OTel Histogram p95 khác | Buckets/units/temporality | Exported bucket series, `le` |
| Collector OOM | Cardinality, queues, transformations | Memory limiter/dimensions |
| Trace hiện nhưng metric thiếu | Khác pipelines/signal config | `service.pipelines.metrics` |

### Bước 1 — Xác định pipeline đúng

Trong lab:

```text
lab_otel_*   : Python OTLP POST -> Collector otlp receiver
             -> Collector prometheus exporter -> Prometheus pull

lab_source_* : Python /metrics <- Collector prometheus receiver
             -> Collector prometheus_remote_write -> Remote receiver
```

Không debug PRW endpoint nếu lỗi chỉ xảy ra ở OTLP exposition path; cũng không debug Prometheus scrape `collector:8889` nếu chỉ remote receiver không có `lab_source_*`.

### Bước 2 — Kiểm tra app phát dữ liệu

```bash
docker compose logs --tail=100 demo-app
```

Xem POST status và Counter increments, sau đó dùng `docker compose exec demo-app` đọc `/metrics` để chứng minh legacy source còn phát. Lỗi Python sender là **trước Collector**; không giải quyết bằng tăng Prometheus scrape timeout.

### Bước 3 — Kiểm tra Collector config và phân phối component

```bash
docker compose logs --tail=120 collector
```

Tìm `unknown type`, `invalid configuration`, OTLP receive errors, Prometheus receiver scrape errors, queue errors và exporter send failures. Chú ý bản Collector 0.166.0 có thể yêu cầu tên `prometheus_remote_write` và `http.endpoint`; không dùng YAML sample từ bản cũ nếu không validate.

### Bước 4 — Với đường pull, đọc exposition trước Query API

```bash
curl -fsS 'http://127.0.0.1:8889/metrics'
```

Nếu output có metric nhưng Prometheus pull không thấy, kiểm tra `up{job="otel-exposition"}`, scrape interval/target labels và label matchers. Nếu output không có metric dù app POST success, điều tra processors, metric type/temporality và exporter translation/expiration.

### Bước 5 — Với đường push, kiểm tra receiver thật sự sẵn sàng nhận

```bash
docker compose logs --tail=100 remote-receiver
docker compose logs --tail=100 collector
```

Đảm bảo remote receiver có `--web.enable-remote-write-receiver`, URL là `remote-receiver:9090/api/v1/write` trong Compose, payload PRW compatible và không có 4xx/quota/time-ordering rejects.

### Bước 6 — Query tại đúng TSDB, không tại Collector

```bash
curl -fsSG \
  --data-urlencode 'query=lab_otel_orders_total' \
  'http://127.0.0.1:9090/api/v1/query'

curl -fsSG \
  --data-urlencode 'query=lab_source_requests_total' \
  'http://127.0.0.1:9091/api/v1/query'
```

Nếu API trả HTTP 200 `status=success` với `result=[]`, nghĩa là biểu thức hợp lệ nhưng **không có matching series** ở thời điểm query. Không coi success response là bằng chứng metric đã tới.

### Bước 7 — Kiểm tra data model

So sánh:

- Metric name trước/sau translation.
- `service.name` vs `service_name` vs `service` label, và `target_info` nếu có.
- Counter cumulative/reset/start timestamps.
- Histogram bucket units, boundaries/`le`.
- Source/receiver time-skew, last sample timestamps và freshness.
- Tenant/cluster/replica identity, duplicate stream possibilities.

### Bước 8 — Kết luận và regression test

Ghi root cause thuộc **input, processor, exporter, network hay TSDB/query**; thống kê samples bị drop/mất khoảng thời gian, không chỉ thông báo “container restarted”. Thêm test cho config upgrade, metric rename, Delta→Cumulative, HA routing và backend failover để không tái phát.

## 35. Capacity planning: Collector và Prometheus chịu tải khác nhau

Khi chuyển từ direct Prometheus scrape sang Collector, chi phí **không tự biến mất**. Nó được phân chia lại:

| Công việc | Ở Collector | Ở Prometheus/backend |
| --- | --- | --- |
| OTLP JSON/protobuf parse | Có | Không trên pull path |
| Prometheus exposition translation | Có ở exporter | Scrape parser và TSDB ingest |
| Prometheus scrape targets | Có nếu dùng `prometheus` receiver | Có nếu scrape Collector `/metrics` |
| Resource attributes/transform | Có | Query labels đã được tạo |
| PRW serialize/compress/retry | Có | Remote Write decode/ingest |
| TSDB head/WAL/blocks/query PromQL | **Không như full server** | **Có** |
| Recording/alert rules | Không thay full server | Prometheus/ruler |

### Ước lượng số samples đến backend

Giả sử có:

- 3.000 series từ Prometheus receiver với scrape interval 15 giây.
- 2.000 series OTLP cumulative cập nhật mỗi 10 giây.
- 5 trạng thái HTTP status code trên 20 routes và 10 service instances trong một Counter.

Input point rate từ hai nguồn đầu:

\[
\frac{3000}{15}+\frac{2000}{10}=200+200=400\ \mathrm{points/s}.
\]

Nếu thêm Counter dimensions:

\[
5\times20\times10=1000\ \text{series}.
\]

Nếu Counter đó cập nhật mỗi 10 giây, thêm khoảng **100 points/s**. Tổng dữ liệu logic có thể khoảng **500 points/s**, trước khi tính histograms/exemplars, resource labels, target_info metadata và fan-out replication. Với classic histogram có 12 buckets, một tổ hợp dimensions có thể tạo **nhiều series mỗi histogram**.

### Sizing queue trong outage

Với 500 points/s và outage 20 phút:

\[
500\times(20\times60)=600{,}000\ \text{points}.
\]

Nếu PRW exporter có `remote_write_queue.queue_size=10000`, tài liệu component hiện hành mô tả đó là sức chứa **OTLP metrics**, không phải lời hứa giữ đúng 10.000 batches hoặc 600.000 Prometheus samples. Ngược lại, `sending_queue.queue_size` của OTLP exporterhelper thường tính theo **requests/batches**. Phải đối chiếu units và batch composition theo version. Nếu remote throughput sau recovery bằng incoming rate, backlog không giảm. Ví dụ receiver chấp nhận 800 points/s thì năng lực drain lý tưởng là 800−500=300 points/s, cần:

\[
600{,}000/300 = 2000\ \mathrm{s}\approx33.3\ \mathrm{phút}.
\]

Mô hình bỏ qua retries, outages tiếp diễn, dropped data, serialization overhead, flow control và time-ordering; cần đo trên staging.

### Chọn metrics để giám sát hiệu năng

- Collector process RSS/memory limiter refusals và CPU.
- OTLP receiver accepted/refused metric points.
- Prometheus receiver scraped samples/target errors.
- Batch processor sizes và pipeline queue pressure.
- Remote Write exporter accepted/sent/retried/failed, WAL lag nếu bật.
- Prometheus/backend TSDB head series, ingestion samples/s, query latency, WAL/compaction.
- Độ mới sample, metric coverage và số nguồn expected.

**Không tối ưu bằng cách drop tất cả labels bừa bãi**: có thể giảm cardinality nhưng cũng mất `cluster/service/route` cần để phân tích SLO và HA. Thiết kế metric contract trước khi giảm dữ liệu.

## 36. Migration: từ scrape trực tiếp hoặc SDK riêng sang Collector

### Giai đoạn 1 — Kiểm kê input/output hiện tại

1. Liệt kê các Prometheus scrape jobs, exporters, labels, service discovery và relabeling.
2. Liệt kê ứng dụng dùng OTel SDK, metric types, units, resource attrs, temporality và export interval.
3. Liệt kê recording/alert rules và Grafana dashboards đang phụ thuộc metric names.
4. Kiểm tra backend hỗ trợ OTLP HTTP/gRPC, Remote Write v1/v2, native histograms và authentication.
5. Đặt mục tiêu data freshness, ingest availability, query parity và retention.

### Giai đoạn 2 — Chọn target topology

**Option A:** Collector expose `/metrics` gần ứng dụng, Prometheus server scrape Collector. Không thay đổi Prometheus TSDB ownership; phải chắc chắn scrape reaches Collector và source stream affinity.

**Option B:** Collector `prometheus` receiver scrape exporters, rồi Remote Write tới backend tập trung. Backend phải hỗ trợ protocol, tenant mapping và labels; Collector không chạy recording rules.

**Option C:** SDK → Collector → OTLP backend. Có thể tránh Prometheus text translation nhưng phải kiểm chứng backend OTel/Prometheus query semantics và resource label policy.

### Giai đoạn 3 — Canary có parity tests

Trong thời gian test, có thể gửi hai outputs đến **hai backend/tenants tách biệt**. So sánh:

- Metric names `_total`/units theo translator.
- Labels và số series theo service/instance/route.
- Counter rate sau restart.
- Gauge/Histogram/Exemplar coverage, duration units.
- Timestamp/temporality/OTLP resource metadata và `target_info` joins.
- Missing-data behavior khi OTLP sender dừng.
- Query/alert outputs và end-to-end sample freshness.

Không mở dual ingest về cùng TSDB với cùng logical labels mà không có dedup design, vì có thể tạo samples trùng hoặc double counting.

### Giai đoạn 4 — Rollout và rollback

Pin Collector distribution/image tag, validate cấu hình, deploy theo từng vùng/service, theo dõi accepted/refused/sent/failed và TSDB ingestion. Cập nhật Grafana datasource/PromQL/recording rules nếu metric names hoặc labels thay đổi. **Giữ rollback plan** về scrape trực tiếp/OTLP endpoint cũ trong thời gian đánh giá; không xóa ngay retention/history cũ.

### Giai đoạn 5 — Kiểm thử failure/recovery

Trên staging:

- Chặn OTLP sender hoặc restart Collector.
- Dừng receiver Remote Write ngắn, xem retries/queue và data gaps.
- Thay source resource attributes để kiểm tra series churn.
- Rollout hai Collector replicas để phát hiện duplicate/OOO samples.
- Thử receiver 429/5xx và giới hạn queue/timeout.
- Kiểm tra data freshness trên Query API khi pipeline chịu lỗi.

Chỉ tuyên bố migration thành công khi **query và alerts đúng semantics**, không chỉ khi containers đều `RUNNING`.

## 37. Collector trên Kubernetes: Agent, Gateway và Prometheus Operator

### Một topology thường gặp

```mermaid
flowchart TB
  P["Pod có OpenTelemetry SDK"] -->|"OTLP"| A["OpenTelemetry Collector DaemonSet / sidecar"]
  A -->|"OTLP internal"| G["Collector Gateway Deployment"]
  G -->|"prometheus exporter /metrics"| SM["Service / ServiceMonitor"]
  SM --> PR["Prometheus Operator-managed server"]
  G -->|"Remote Write hoặc OTLP"| RB["Central metrics backend"]
```

### Các điểm triển khai quan trọng

**1. Distribution/operator:** OpenTelemetry Operator CRD fields và Collector image/components thay đổi theo version. Không giả định YAML `collector.yaml` tự động là một `OpenTelemetryCollector` Kubernetes manifest hoàn chỉnh.

**2. OTLP endpoints:** 4317 gRPC và 4318 HTTP theo convention, nhưng receiver phải được bật đúng protocol/bind address, Service exposes đúng port và NetworkPolicy cho phép.

**3. Exposition endpoint:** Prometheus exporter trên port 8889 có thể được scrape qua một Kubernetes Service. Với Prometheus Operator có thể dùng **ServiceMonitor/PodMonitor** khi CRDs đã cài; raw Prometheus có thể dùng kubernetes_sd_configs.

**4. Multi-replica mapping:** Khi Gateway Deployment có nhiều Pods, Prometheus scrape **địa chỉ từng Pod** hay một Service load-balanced? Nếu chỉ scrape Service VIP và traffic OTLP phân tán giữa Pods, `/metrics` response từ một replica có thể thiếu dữ liệu của replica khác. Thiết kế consistent routing hoặc per-Pod scrape với đúng identity/dedup, không để LB ngẫu nhiên.

**5. Sharding Prometheus receiver:** Nếu nhiều Collector replicas cùng cấu hình scrape mọi targets, tạo duplicate scrape. Phải chia target sets/shards hoặc dùng HA dedup được backend hỗ trợ; không mặc định Collector Operator tự biết ownership của mọi custom job.

**6. Resource metadata:** Kubernetes attributes processor cần API access/RBAC và association rules; không tự biến Pod UID hoặc node labels thành label trên mọi data-point. Chọn labels có giá trị phân tích và số chiều kiểm soát.

**7. Queue/WAL:** Nếu dùng remote forwarding với persistent queue, file storage phải gắn PVC/volume đúng lifecycle và được process ghi được. `emptyDir` có thể mất dữ liệu khi Pod bị reschedule; PVC bảo đảm durability trong những giới hạn storage class, không thay backup/replication.

**8. Security:** mTLS/OTLP auth, namespace isolation, egress receiver, secret mounts, pprof/debug endpoints, per-tenant limits và target scrape credentials.

**9. Alerts:** Collector có thể được platform monitoring scrape self metrics; Prometheus/ruler vẫn là nơi đánh giá critical local alerts khi WAN mất. Nếu remote backend down, không chỉ giám sát nó bằng chính tuyến remote-write đã hỏng.

### Ví dụ khái niệm ServiceMonitor

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: otel-metrics-exposition
spec:
  selector:
    matchLabels:
      app: otel-gateway
  endpoints:
    - port: prom-metrics
      path: /metrics
      interval: 15s
```

Đây là **manifest minh họa cần Service thật có label `app=otel-gateway` và named port `prom-metrics`**; nó không tự được áp dụng trong lab Docker. Nếu Service selectors, ServiceMonitor namespace selectors hoặc RBAC sai, Prometheus sẽ không discover endpoint. Trước khi dùng production phải kiểm tra chart/operator versions và quan sát Targets page.

## 38. Bài tập thực hành có đáp án

### Bài 1 — Collector exporter Prometheus có tự push metrics không?

Một người cấu hình `exporters.prometheus.endpoint=0.0.0.0:8889` rồi chờ metric tự gửi tới Prometheus server. Cách hiểu đúng?

**Đáp án:** **không tự push**. Exporter phơi bày `/metrics` trên Collector; cần Prometheus scrape job GET endpoint để lấy samples.

### Bài 2 — Receiver Prometheus của Collector làm gì?

`receivers.prometheus` trong Collector là HTTP server nhận Remote Write hay là scraper?

**Đáp án:** là **scraper của những Prometheus/OpenMetrics targets** theo `scrape_configs`. Remote Write receiver là component/giao thức khác.

### Bài 3 — Ứng dụng OpenTelemetry SDK gửi dữ liệu bằng gì?

Khi Collector bật `receivers.otlp.protocols.http.endpoint=:4318`, app dùng GET `/metrics` hay POST `/v1/metrics`?

**Đáp án:** **OTLP/HTTP POST `/v1/metrics`**, với body protobuf hoặc JSON đúng OTLP HTTP mapping và Content-Type phù hợp.

### Bài 4 — Ba tầng là gì?

Nêu ba nhóm component tạo thành một Collector metrics pipeline.

**Đáp án:** **receiver → processors → exporter**; tất cả phải được tham chiếu trong `service.pipelines.metrics...` để chạy.

### Bài 5 — Collector có PromQL không?

Collector có `prometheus` exporter và `prometheus` receiver. Nó có thể query `rate(http_requests_total[5m])` như full server không?

**Đáp án:** **không**. Collector pipeline xử lý/forward/expose metrics; PromQL Query API và recording/alerting rule engine thuộc Prometheus server/ruler/backend.

### Bài 6 — Phân biệt hai ports

Trong lab, `collector:8889/metrics` và `prometheus-pull:9090/metrics` hiển thị cùng loại telemetry?

**Đáp án:** **không**. `8889` là **application metrics chuyển từ OTLP**, còn `9090/metrics` là **self-metrics của Prometheus**. Prometheus Query API lại ở `/api/v1/query`.

### Bài 7 — Counter OTel và hậu tố

OTLP monotonic Sum cumulative có tên `checkout.orders`. Dưới `UnderscoreEscapingWithSuffixes`, Prometheus output có thể là tên nào?

**Đáp án:** `checkout_orders_total`, nếu unit translation không thêm suffix khác. Kiểm tra actual exposition/version; không hard-code tên trước khi đọc output.

### Bài 8 — Temporality là gì?

Ứng dụng gửi ba DELTA points 50,30,30 rồi exporter phát chúng như một Prometheus Counter. Có gì sai?

**Đáp án:** Prometheus coi các giá trị giảm như Counter resets hoặc đo sai throughput; cần đầu vào **CUMULATIVE** hoặc stateful chuyển Delta→Cumulative được hỗ trợ.

### Bài 9 — Stateful conversion có HA dễ không?

Hai gateway Collector replicas load-balanced ngẫu nhiên giữa các DELTA points của cùng series. Có bảo đảm chuyển cumulative đúng không?

**Đáp án:** **không**. Stateful conversion cần source affinity/state management, xử lý restarts, missing intervals và ordering; phân tán ngẫu nhiên có thể tạo gaps/resets.

### Bài 10 — Resource attributes

`service.name` và `k8s.cluster.name` có tự xuất hiện trên mọi Prometheus series sau khi Collector nhận OTLP không?

**Đáp án:** **không mặc định tất cả**. Translator/exporter có thể đặt trong `target_info` hoặc cần transform chọn lọc; labels phụ thuộc config/version.

### Bài 11 — Tại sao `target_info` cần join keys?

Muốn lấy label `k8s_cluster_name` từ `target_info` bằng `group_left` nhưng time series không có `job/instance` tương ứng thì sao?

**Đáp án:** join không match hoặc báo many-to-many khi identity không unique. Cần xác định resource-to-series identity đúng, không chỉ thêm `group_left` tùy tiện.

### Bài 12 — Label cardinality

Một metric có 100 pods × 20 routes × 5 status codes. Số series ít nhất với một Counter cùng dimension là bao nhiêu?

**Đáp án:** `100 × 20 × 5 = 10.000 series`, trước thêm cluster/environment/bucket dimensions. Nếu thêm histogram 12 buckets, footprint có thể lớn hơn nhiều.

### Bài 13 — Resource attribute nhạy cảm

Có nên đưa `user.id`, `trace_id` hoặc URL path có order_id vào metric labels để query theo từng request không?

**Đáp án:** **không**. Gây high cardinality, nguy cơ privacy và TSDB/query pressure; dùng tracing/logs/exemplars, giữ `http.route` có template.

### Bài 14 — PRW endpoint ở Prometheus

Collector Remote Write exporter muốn gửi đến Prometheus server trong lab. Endpoint và startup flag nào?

**Đáp án:** `http://remote-receiver:9090/api/v1/write` trong Compose, và server bật `--web.enable-remote-write-receiver`.

### Bài 15 — OTLP native endpoint ở Prometheus

Nếu không dùng Remote Write, Prometheus có thể nhận OTLP/HTTP metrics ở path nào khi đã bật flag phù hợp?

**Đáp án:** `/api/v1/otlp/v1/metrics` với `--web.enable-otlp-receiver`. Đây là **protocol khác** `/api/v1/write`.

### Bài 16 — Sai queue config

Một ví dụ cũ đặt `sending_queue.storage=file_storage` trong `prometheus_remote_write` exporter và báo unknown config key. Cần làm gì?

**Đáp án:** kiểm tra **`remote_write_queue`** và `wal` theo đúng component/version; `sending_queue` của exporterhelper như OTLP exporter **không dùng trực tiếp** cho PRW exporter hiện hành.

### Bài 17 — Queue không phải lưu trữ vô hạn

Collector bật `remote_write_queue.enabled=true`. Điều đó có bảo đảm samples không mất khi container bị xóa và receiver down vài ngày không?

**Đáp án:** **không**. Queue in-memory có thể mất lúc restart; WAL/file storage nếu hỗ trợ vẫn bị disk/retention/retry limits. Phải thiết kế RPO/recovery và kiểm thử.

### Bài 18 — Hai TSDB độc lập

Trong lab, series `lab_otel_orders_total` nằm ở đâu? `lab_source_requests_total` ở đâu?

**Đáp án:** `lab_otel_orders_total` ở **Prometheus pull :9090** qua Collector exposition; `lab_source_requests_total` ở **remote receiver :9091** qua PRW path.

### Bài 19 — Khi nào `up=1` là chưa đủ?

`up{job="otel-exposition"}==1` nhưng orders Counter ngừng cập nhật. Có chắc ứng dụng khỏe không?

**Đáp án:** **không**. Chỉ Collector HTTP exporter endpoint reachable; OTLP sender/translator có thể lỗi hoặc metric còn cached tới `metric_expiration`. Cần metric presence/freshness/source heartbeat.

### Bài 20 — Rate trong lab

OTLP Sum tăng 5 events mỗi 5s và Prometheus scrape đều. Sau đủ samples, `rate(lab_otel_orders_total[1m])` gần bao nhiêu?

**Đáp án:** khoảng **1 order/s**, với sai số do batching, scrape timing, extrapolation và những điểm thiếu.

### Bài 21 — Gauge từ legacy exporter

`lab_source_queue_depth` của demo app bằng 4. Có nên dùng `rate(lab_source_queue_depth[5m])` để biết số jobs đang đợi không?

**Đáp án:** **không**. Đây là Gauge biểu diễn số jobs tại thời điểm lấy mẫu; query raw hoặc aggregate `sum`/`max` theo ngữ nghĩa. `rate` phù hợp Counter, không phải Gauge hiện trạng.

### Bài 22 — Collector dừng nhưng app vẫn sống

Trong lab `docker compose stop collector`. Prometheus pull `up{job="otel-exposition"}` sẽ phản ánh gì sau scrape fail?

**Đáp án:** thường trở thành **0** khi target còn trong config và HTTP scrape thất bại. Remote Write receiver không nhận metrics mới từ Collector. App legacy exporter có thể còn hoạt động, nhưng không còn Collector scrape.

### Bài 23 — Receiver Remote Write down

Khi dừng `remote-receiver`, Prometheus pull vẫn query được `lab_otel_orders_total` không?

**Đáp án:** **có thể có**, vì đó là **pipeline độc lập** OTLP→exposition→Prometheus pull, miễn app/Collector/pull vẫn khỏe. Không coi một backend down làm mọi metrics path down.

### Bài 24 — Retry và HTTP status

Collector PRW bị HTTP 401 liên tục. Tăng `queue_size` có giải quyết không?

**Đáp án:** **không**. Cần sửa authorization/secret/tenant gateway, không chỉ tăng buffer. Queue lớn có thể trì hoãn phát hiện mất data hoặc dùng thêm tài nguyên.

### Bài 25 — Out-of-order

Hai Collector replicas cùng push samples cùng metric/labels tới một Prometheus receiver với thứ tự timestamp không ổn định. Rủi ro?

**Đáp án:** receiver có thể reject **out-of-order** hoặc duplicate timestamp samples; chọn series ownership/sharding/HA design và kiểm tra backend OOO window cùng protocol support.

### Bài 26 — Histogram p95

Sau translation có `http_server_duration_seconds_bucket`. Viết query p95 toàn service.

**Đáp án:**

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_duration_seconds_bucket[5m])
  )
)
```

Phải giữ `le` và đảm bảo bucket boundaries/units tương thích, không average percentile từng instance.

### Bài 27 — Capacity

Collector nhận 3.000 series scrape mỗi 15s và 2.000 OTel series cập nhật mỗi 10s. Tổng points/s sơ bộ?

**Đáp án:** `3000/15+2000/10=200+200=400 points/s` trước histograms, metrics phụ, fan-out và churn.

### Bài 28 — Backlog drain

Collector ingest 500 points/s, backend down 20 phút rồi chấp nhận 800 points/s. Backlog lý tưởng và drain time?

**Đáp án:** backlog ≈`500×1200=600.000 points`; net drain capacity `800−500=300 points/s`; ideal drain time `600.000/300=2.000s≈33,3 phút`, chưa tính retries/queue/drop.

### Bài 29 — K8s gateway replicas

Ba Collector gateway Pods nhận OTLP load-balanced ngẫu nhiên và cùng expose `/metrics`. Prometheus scrape chỉ Service VIP qua một Pod. Có chắc đủ metrics không?

**Đáp án:** **không**. Mỗi Pod có thể giữ subset of current series; cần per-source affinity, sharding, per-Pod scrape với correct identity/dedup hoặc chọn một push backend architecture.

### Bài 30 — Quyết định theo yêu cầu vận hành

Một chi nhánh chỉ có outbound WAN, cần central retention 90 ngày và local critical alerts khi WAN đứt. Chỉ một Collector `prometheus` exporter có đáp ứng không?

**Đáp án:** **không**. Prometheus exporter là pull endpoint đòi central reachability, không chạy local PromQL/rules. Cần một local Prometheus/ruler cho critical alerts và một tuyến remote-write/OTLP outbound với retention/buffering/backend HA được thiết kế riêng, hoặc kiến trúc tương đương đã thử nghiệm.

## 39. Checklist triển khai Collector với Prometheus

### A. Quyết định kiến trúc đúng

- [ ] Đã xác định nguồn là OpenTelemetry SDK/OTLP hay Prometheus `/metrics` exporter.
- [ ] Đã phân biệt `otlp receiver`, `prometheus receiver`, `prometheus exporter`, `prometheus_remote_write exporter` và `otlphttp exporter`.
- [ ] Đã chọn **pull `/metrics`**, **Remote Write push** hoặc **OTLP push** dựa trên reachability, backend/protocol support và failure requirements.
- [ ] Không gọi Collector là full Prometheus TSDB hoặc xem nó có PromQL/recording/alerting rules.
- [ ] Có một authoritative ingest path cho mỗi logical metric stream, tránh copy cùng samples vào một TSDB không có dedup contract.
- [ ] Nếu có fan-out sang hai backends, đã mô tả failure/consistency và chi phí từng destination.
- [ ] Đã xác định scrape ownership, source routing và HA khi nhiều Collector replicas cùng tồn tại.
- [ ] Các requirements local critical alerts/wan offline được xử lý bởi Prometheus/ruler thích hợp, không nhầm với Collector.

### B. Config và protocol

- [ ] Collector distribution/image pin version, có đủ components cần dùng.
- [ ] Mọi receiver/processor/exporter đều được tham chiếu trong đúng `service.pipelines.metrics`.
- [ ] OTLP/HTTP dùng `/v1/metrics` với đúng Content-Type; OTLP/gRPC dùng transport/channel riêng.
- [ ] Collector `prometheus` exporter expose `/metrics` tại port đã mở; Prometheus có scrape job tương ứng.
- [ ] Collector `prometheus` receiver scrape đúng exporters, target labels và relabeling contract.
- [ ] PRW exporter dùng component name/`http.endpoint`/`remote_write_queue` đúng version.
- [ ] Không nhét `sending_queue` exporterhelper vào PRW exporter nếu version không hỗ trợ.
- [ ] PRW receiver backend bật endpoint/protocol thực tế, Prometheus server có flag `--web.enable-remote-write-receiver` nếu dùng.
- [ ] Nếu dùng OTLP native ingestion vào Prometheus, bật `--web.enable-otlp-receiver` và đúng `/api/v1/otlp/v1/metrics`.
- [ ] Không trộn `/metrics` text, OTLP JSON/protobuf và Remote Write protobuf/Snappy thành cùng một POST format.
- [ ] `collector validate`, Prometheus `promtool check config` và runtime logs không có errors.

### C. Metric data model và labels

- [ ] Đã đo tên metrics trước/sau `translation_strategy`; suffix `_total` và đơn vị không phá dashboards/rules.
- [ ] Counter monotonic Sum có **CUMULATIVE** temporality hoặc bước conversion hợp lệ; không dùng raw DELTA như Counter.
- [ ] Stateful Delta→Cumulative processing có ownership/state affinity và restart/rebalance plan.
- [ ] Không aggregate Counter trước `rate` khi có independent instance resets.
- [ ] Gauge không bị diễn giải như Counter; Histogram buckets/units phù hợp với `histogram_quantile`.
- [ ] Native histogram/exemplar support đã được test theo Collector/Prometheus/backend versions.
- [ ] Resource attrs được đưa vào metric labels **chọn lọc**, hiểu `target_info` và join keys.
- [ ] Không biến `user.id`, `trace_id`, URLs động hay Pod UID churn thành nhãn trên mọi sample.
- [ ] `service,environment,cluster,instance,replica` identity nhất quán giữa exporter, Collector và backend.
- [ ] Đã kiểm tra no-data/staleness/metric_expiration, không coi missing series là zero.

### D. Reliability và performance

- [ ] Collector memory limiter, batch config và queue capacity được dựa trên workload thật.
- [ ] Kiểm tra PRW `num_consumers`/`max_batch_request_parallelism` và backend out-of-order tolerance.
- [ ] Có retry/backoff phù hợp 429/5xx/timeouts; 4xx non-retryable được xử lý nguyên nhân.
- [ ] Nếu cần bền qua restart, dùng persistent queue/WAL **theo exporter thực tế hỗ trợ** và volume phù hợp.
- [ ] Không coi in-memory queue/metric exposition cache là long-term retention.
- [ ] Đã tính incoming points/s, outage window và drain capacity sau receiver recovery.
- [ ] Có cảnh báo Queue full, send failures, translation errors, source missing và end-to-end freshness.
- [ ] Có giới hạn per-source cardinality, OTLP ingest quota, scrape sample limits và memory pressure.
- [ ] Internal telemetry Collector được expose/export qua tuyến phù hợp và không phụ thuộc hoàn toàn vào backend đang hỏng.
- [ ] Cấu hình `metric_expiration`/sample timestamps không vô tình che dữ liệu stale.

### E. Bảo mật và phân vùng mạng

- [ ] OTLP ingress, Prometheus exposition, Remote Write/OTLP outbound có network policy phù hợp.
- [ ] Public ingress được bảo vệ bằng TLS/mTLS/auth gateway, không mặc định mở port 4318/8889.
- [ ] Secrets lấy từ workload identity/secret manager/file có quyền chặt, không commit plaintext tokens.
- [ ] Tenant routing được xác thực; không tin tenant header do client chưa auth tự đặt.
- [ ] Không xuất metadata nhạy cảm/PII trong labels hoặc debug logs.
- [ ] Collector self-telemetry/pprof/zpages endpoints không public.
- [ ] Nếu có storage queue/WAL, data-at-rest policy, disk permissions và cleanup lifecycle rõ.
- [ ] Khi dùng Kubernetes Operator, RBAC/ServiceMonitor/PodMonitor/service selectors khớp và phiên bản CRD đã kiểm tra.

### F. Bài lab và bằng chứng cuối

- [ ] `docker compose config` PASS, Collector khởi động bằng config hợp lệ.
- [ ] Prometheus pull ở `127.0.0.1:9090` thấy `up{job="otel-exposition"}=1`.
- [ ] `curl http://127.0.0.1:8889/metrics` có OTLP-origin metrics sau translation.
- [ ] Query `lab_otel_orders_total` tại pull server có data; `rate` gần 1/s khi đủ samples.
- [ ] Query `lab_otel_temperature_celsius` trả Gauge biến thiên.
- [ ] Demo app `/metrics` phát `lab_source_requests_total` và `lab_source_queue_depth`.
- [ ] Remote receiver ở `127.0.0.1:9091` nhận PRW-origin metrics mà **không trực tiếp scrape demo-app**.
- [ ] Query `lab_source_requests_total` có data và `rate` gần 3/s; Queue Gauge bằng 4.
- [ ] OTLP-origin metric không xuất hiện trong remote receiver và PRW-origin metric không xuất hiện trong pull TSDB, theo thiết kế tách biệt.
- [ ] Dừng Collector khiến pull target fail, đúng với pull reachability semantics.
- [ ] Dừng remote receiver trong lab không làm mất ngay pipeline OTLP exposition; backlog/retry được điều tra.
- [ ] Khi phục hồi, kiểm tra **data thực trong TSDB** và timestamps, không chỉ `/-/ready` hoặc container status.
- [ ] Không tuyên bố lab thử exactly-once, HA, long-term retention hay persistent queue khi chưa thiết kế/thử riêng.
- [ ] Có ghi lại ảnh hưởng khi upgrade version hoặc thay metric names/labels, cùng rollback plan.

## 40. Nguồn tham khảo, dừng lab và kết luận

### Tài liệu chính thức về Collector

- **OpenTelemetry Collector: cấu trúc receivers/processors/exporters/pipelines:** https://opentelemetry.io/docs/collector/
- **Cấu hình Collector, pipelines và exporters:** https://opentelemetry.io/docs/collector/configuration/
- **Khả năng chịu lỗi: sending queues, retry, file storage:** https://opentelemetry.io/docs/collector/resiliency/
- **Collector internal telemetry:** https://opentelemetry.io/docs/collector/internal-telemetry/
- **Collector Contrib Prometheus exporter: endpoint, translation strategy, target_info, expiration, native histogram:** https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/prometheusexporter
- **Collector Contrib Prometheus receiver: scrape configuration, relabeling, receiver semantics:** https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/prometheusreceiver
- **Collector Contrib Remote Write exporter: http.endpoint, remote_write_queue, WAL, protobuf messages, temporality limits:** https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/prometheusremotewriteexporter
- **Collector OTLP receiver:** https://github.com/open-telemetry/opentelemetry-collector/tree/main/receiver/otlpreceiver
- **Collector OTLP HTTP exporter:** https://github.com/open-telemetry/opentelemetry-collector/tree/main/exporter/otlphttpexporter
- **Collector processor Delta→Cumulative:** https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/deltatocumulativeprocessor
- **Collector transform processor (OTTL):** https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor

### Tài liệu OpenTelemetry metrics và OTLP protocol

- **OpenTelemetry Metrics data model/temporality:** https://opentelemetry.io/docs/specs/otel/metrics/data-model/
- **OTLP exporter và protocol transport:** https://opentelemetry.io/docs/specs/otlp/
- **OTLP HTTP protocol/mapping:** https://opentelemetry.io/docs/specs/otlp/#otlphttp
- **OpenTelemetry ↔ Prometheus compatibility:** https://opentelemetry.io/docs/compatibility/prometheus/
- **OpenTelemetry instrumentation semantic conventions:** https://opentelemetry.io/docs/specs/semconv/

### Tài liệu Prometheus và các kiểu receiver

- **Prometheus dùng làm OpenTelemetry backend — OTLP receiver và resource promotion:** https://prometheus.io/docs/guides/opentelemetry/
- **Prometheus Configuration — scrape, labels, remote write, OTLP và storage:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Prometheus Query API:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **PromQL functions (`rate`, `timestamp`, `histogram_quantile`):** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus data model:** https://prometheus.io/docs/concepts/data_model/
- **Prometheus Remote Write 1.0 specification:** https://prometheus.io/docs/specs/prw/remote_write_spec/
- **Prometheus Remote Write 2.0 specification:** https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/
- **Prometheus remote write tuning:** https://prometheus.io/docs/practices/remote_write/

### Nguồn tham khảo cần kiểm tra theo release

**Tên component, YAML settings, exporter queue semantics và metric naming thay đổi theo phiên bản.** Ví dụ:

- Collector Contrib hiện mô tả `prometheus_remote_write` với `http.endpoint`, `remote_write_queue` và `wal`; các ví dụ cũ có thể dùng `prometheusremotewrite` + `endpoint` top-level.
- `prometheus` exporter có `translation_strategy`, `metric_expiration` và chính sách `target_info`/resource labels tùy release.
- Collector self-telemetry đã thay đổi tên metrics, suffix và cách cấu hình endpoint.
- Prometheus native OTLP receiver, native histogram và Remote Write 2.0 đều có version/feature compatibility khác nhau.

Với một bài thực hành chưa chạy trực tiếp trên máy người học, **không đánh dấu PASS runtime chỉ từ việc đọc code**. Khi dùng trong môi trường thật, phải pin đúng image digest, dùng `collector validate`/`promtool` và chạy toàn bộ phép thử GET/POST/PromQL, ghi kết quả/phiên bản/lỗi cụ thể.

### Dừng lab và giữ lại dữ liệu

Từ thư mục `otel-collector-prometheus-lab`:

```bash
docker compose down
```

Lệnh này dừng/xóa containers và network thuộc Compose project nhưng **giữ hai Docker named volumes TSDB theo mặc định**. Nếu muốn học lại từ trạng thái trống, hãy dùng một Compose project mới hoặc cleanup **chỉ những volumes của demo đã xác minh ownership**. Không dùng `docker compose down --volumes` hoặc xóa TSDB/WAL/bucket trên production hay workspace không rõ nguồn.

### Bảng ghi nhớ cuối

| Câu hỏi | Câu trả lời |
| --- | --- |
| Collector `prometheus` exporter làm gì? | **Expose `/metrics` để Prometheus pull** |
| Collector `prometheus` receiver làm gì? | **Scrape exporters** vào Collector pipeline |
| Collector `prometheus_remote_write` exporter làm gì? | **Push Remote Write** tới backend nhận protocol |
| Collector `otlphttp` exporter làm gì? | **Push OTLP/HTTP**, không phải Remote Write |
| Cổng OTLP/HTTP convention? | 4318, path `/v1/metrics` |
| Cổng Prometheus exposition lab? | `collector:8889/metrics` |
| Prometheus remote-write receiver path? | `/api/v1/write`, cần server flag tương ứng |
| Prometheus OTLP HTTP receiver path? | `/api/v1/otlp/v1/metrics`, cần server flag tương ứng |
| Collector có PromQL/TSDB historical query? | **Không** như full Prometheus server |
| Resource attributes có tự thành mọi metric labels? | **Không**, phải kiểm tra `target_info`/translation/promotion |
| Delta monotonic Sum có thể phát nguyên thành Counter? | **Không**, cần xử lý temporality đúng |
| PRW exporter config queue hiện hành? | **`remote_write_queue`**, không nhầm `sending_queue` |
| Collector nhiều replicas expose cùng metrics có tự aggregate? | **Không**, cần source affinity/sharding/dedup |
| `up=1` của Collector endpoint có chứng minh app healthy? | **Không**, phải kiểm tra metric freshness |
| Backend down có tự buffer vô hạn? | **Không**, queue/WAL/retry có giới hạn |
| Rules và Grafana Query API ở đâu? | Prometheus server/backend query/ruler |

**Kết luận:** **OpenTelemetry Collector** là lớp **tiếp nhận, chuyển đổi, lọc và chuyển tiếp telemetry**, không phải bản thay thế toàn diện của Prometheus TSDB. Khi mục tiêu là dùng **Prometheus pull**, đặt **`otlp` receiver → `prometheus` exporter** để công bố `/metrics` và cho Prometheus scrape. Khi Collector cần đi **outbound tới backend**, đặt **`prometheus` receiver hoặc `otlp` receiver → `prometheus_remote_write` exporter** để push Remote Write; hoặc dùng **`otlphttp` exporter** khi backend nhận OTLP trực tiếp. Chọn đúng con đường không đủ nếu metrics sai **temporality, naming, resource labels, histogram semantics, source identity** hoặc bị mất vì queue/retry limits. Một kiến trúc vận hành tốt phải giám sát đủ **source → Collector receiver → processors → exporter → receiver/Prometheus TSDB → PromQL/rules**, chứng minh được dữ liệu mới và dữ liệu thiếu, kiểm soát cardinality/HA dedup, bảo vệ endpoints và có quy trình khôi phục rõ ràng khi một mắt xích mất kết nối.
