# Tránh thu thập trùng khi cùng phép đo đi qua nhiều đường

## 1. Bối cảnh: một request, hai lần được tính

Dịch vụ `checkout` đã có một bộ đếm cho số HTTP requests. Nhóm vận hành muốn sử dụng OpenTelemetry (OTel) để thống nhất traces, metrics và logs, nhưng hệ thống hiện tại vẫn chạy Prometheus. Trong giai đoạn chuyển đổi, họ bật đồng thời:

- Prometheus trực tiếp scrape `http://checkout:8080/metrics`.
- OTel Collector cũng lấy metrics của ứng dụng rồi chuyển chúng đến **chính backend Prometheus ấy** qua OTLP hoặc Prometheus Remote Write.

Ứng dụng thực sự phục vụ khoảng **100 requests/giây**, nhưng dashboard tổng hợp có thể hiển thị gần **200 requests/giây**.

Vấn đề không nhất thiết là SDK đếm request hai lần. Rất có thể **cùng một phép đo đã đi vào cùng miền truy vấn qua hai đường thu thập khác nhau**.

```mermaid
flowchart LR
    APP["Ứng dụng checkout<br/>1 logical measurement"]
    P["Prometheus<br/>TSDB"]
    COL["OTel Collector"]
    APP -->|"/metrics scrape trực tiếp"| P
    APP -->|"OTLP push hoặc scrape /metrics"| COL
    COL -->|"OTLP HTTP / Remote Write<br/>hoặc /metrics exporter"| P
    P --> G["Grafana<br/>sum(rate(...))"]
```

**Trọng tâm bài học:** Phân biệt *dữ liệu được vận chuyển qua nhiều thành phần* với *dữ liệu bị ingest hai lần vào cùng một tập series*, rồi thiết kế **một đường ingest được ủy quyền** cho mỗi phép đo và phạm vi nguồn.

Bài thuộc chương **OpenTelemetry**, đề bài **“Tránh thu thập trùng khi cùng phép đo đi qua nhiều đường”** của module `OBSERVABILITY_METRICS_PROMETHEUS`, chuyên về vận hành Prometheus từ scrape/discovery/relabeling, metric design, PromQL, recording/alerting rules đến lưu trữ TSDB, Grafana và tối ưu cardinality. Không có ghi chú bổ sung ngoài metadata do prime giao.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt *logical event*, *OTel measurement*, *metric data stream*, *Prometheus time series* và *ingestion path*.
2. Nhận diện bốn kiểu trùng: **lặp đường vận chuyển**, **lặp instrumentation**, **xung đột writer identity** và **hai biểu diễn metric cùng nghĩa**.
3. Vẽ sơ đồ từ SDK, `/metrics`, OTel Collector receivers/processors/exporters, Prometheus scrape, OTLP receiver và Remote Write.
4. Giải thích vì sao OTel Metrics Data Model yêu cầu **single logical writer** cho mỗi metric data stream.
5. Hiểu trường hợp hai series khác labels gây **đếm đôi âm thầm**, và trường hợp cùng labelset/timestamp gây **duplicate/out-of-order**.
6. Xác định đường dữ liệu mong muốn trong ba mô hình: **Prometheus scrape trực tiếp**, **Collector nhận OTLP rồi expose /metrics**, hoặc **Collector push một lần tới backend**.
7. Viết cấu hình OTel Collector/Prometheus nhỏ, tránh cấu hình đồng thời hai đường vào cùng TSDB.
8. So sánh counter cumulative/delta, histogram, resource attributes và naming conversion để không nhầm khác tên với khác dữ liệu.
9. Sử dụng PromQL và metrics nội bộ xác minh số series, ingestion lag, duplicate, resets và hiệu suất.
10. Thực hiện lab có kiểm soát tạo trùng rồi **loại bỏ một đường** để nghiệm thu.
11. Thiết kế cutover và rollback không đếm đôi, không tạo gaps lớn.
12. Chọn ranh giới quyền sở hữu pipeline, ghi thành checklist vận hành và runbook.

## 2. Khái niệm nền tảng: cái gì là “cùng một phép đo”?

Một HTTP request đến checkout làm tăng bộ đếm logical `checkout_requests_total` đúng **một đơn vị**. Nhưng một ứng dụng có thể export một số đo ấy bằng nhiều giao thức:

```text
Event thực tế: một HTTP request thành công
     |
     v
Instrument/metric aggregation trong process
     |
     +--> Prometheus text /metrics
     |
     +--> OTLP Sum metric
              |
              v
            Collector
```

### 2.1. Measurement và series không phải một

- **Measurement:** một sự kiện/giá trị quan sát, ví dụ request được xử lý trong 120ms.
- **Instrument/aggregation:** counter, gauge, histogram tổng hợp nhiều measurements.
- **OTel metric stream:** metric name + Resource identity + Instrumentation Scope + attributes, aggregation temporality và metric type theo mô hình OTel.
- **Prometheus time series:** `__name__` và toàn bộ labels sau khi được normalize/translate.
- **Ingestion path:** đường truyền từ process/exporter tới backend lưu trữ.

Một logical measurement có thể được biến thành nhiều series: histogram sinh buckets, tổng count, sum; một request có thể tác động đúng một bucket cumulative và nhiều bucket boundaries tùy loại histogram.

**Không vì có nhiều series mà tự kết luận dữ liệu trùng.** Một classic histogram có nhiều `le` buckets là điều bình thường.

### 2.2. Trùng nghiệp vụ và trùng series khác nhau

Hai series:

```text
checkout_requests_total{service="checkout",job="direct",instance="checkout:8080"}
checkout_requests_total{service="checkout",job="collector",instance="otelcol:8889"}
```

có labelsets khác nhau nên Prometheus lưu được **hai series độc lập**. Nhưng nếu chúng đều mô tả **cùng một counter gốc**, một query `sum(rate(...))` sẽ cộng dữ liệu hai lần.

Ngược lại, nếu hai paths ghi:

```text
checkout_requests_total{service="checkout",instance="checkout:8080"}
checkout_requests_total{service="checkout",instance="checkout:8080"}
```

thì cùng metric identity; các writes trùng timestamp hoặc đến lệch thứ tự có thể gây duplicate/out-of-order sample warnings. Điều này không tự mang nghĩa backend sẽ hợp nhất hay cộng chúng hợp lý.

### 2.3. Cùng tên chưa chắc là cùng measurement

`http_requests_total{job="frontend"}` và `http_requests_total{job="backend"}` có thể là hai counters cho hai service khác nhau; không được drop một trong hai vì tên giống nhau.

Cũng không được coi `service=checkout,instance=pod-a` và `service=checkout,instance=pod-b` là duplicates: đó có thể là **hai workloads thực sự phục vụ các requests khác nhau**, cần tổng hợp theo scope.

Cần phân biệt **HA replicas cùng scrape một target** với **các instances khác nhau** và **một metric được chuyển qua hai đường**.

## 3. Bản đồ đường đi của metrics khi tích hợp OTel và Prometheus

### 3.1. Đường A — Prometheus tự scrape ứng dụng

```mermaid
flowchart LR
    A["App SDK / exporter"] -->|"/metrics"| P["Prometheus scrape engine"]
    P --> T["TSDB"]
```

Prometheus chịu trách nhiệm pull/scrape, timestamps, `job`/`instance`, target relabel và sample ingestion.

### 3.2. Đường B — SDK gửi OTLP trực tiếp vào Collector, rồi Collector expose /metrics

```mermaid
flowchart LR
    S["OTel SDK"] -->|"OTLP gRPC/HTTP"| C["Collector OTLP receiver<br/>metrics pipeline"]
    C --> E["Collector prometheus exporter<br/>/metrics"]
    E -->|"scrape"| P["Prometheus TSDB"]
```

Collector `prometheus` exporter mở HTTP server exposition; **Prometheus vẫn pull**. Không nên đồng thời scrape ứng dụng `/metrics` nếu nó là một *bản biểu diễn khác của đúng metrics đang xuất qua Collector* và cả hai đi về cùng TSDB.

### 3.3. Đường C — Collector push vào Prometheus OTLP HTTP receiver

```mermaid
flowchart LR
    S["OTel SDK"] -->|"OTLP"| C["Collector OTLP receiver"]
    C -->|"OTLP HTTP"| P["Prometheus<br/>/api/v1/otlp/v1/metrics"]
    P --> T["TSDB"]
```

Prometheus có thể ingest OTLP HTTP nếu bật `--web.enable-otlp-receiver`. Đây là **push ingest path**, không cần Prometheus scrape Collector `/metrics` để nhận cùng dữ liệu.

### 3.4. Đường D — Collector Prometheus receiver lấy exporter metrics rồi push Remote Write

```mermaid
flowchart LR
    A["Existing /metrics endpoint"] -->|"scrape"| PR["Collector prometheus receiver"]
    PR --> RW["Collector prometheus_remote_write exporter"]
    RW -->|"Remote Write"| B["Prometheus-compatible backend"]
```

Đây là phương án bridge từ Prometheus exposition sang backend remote write. Nếu **một Prometheus khác đang trực tiếp scrape cùng endpoint và dữ liệu của nó cũng được remote write vào B**, có thể tạo duplicate tại B dù Collector không nhận OTLP từ ứng dụng.

### 3.5. Đường E — Một nguồn fan-out tới hai backend độc lập

```mermaid
flowchart LR
    S["OTel SDK"] --> C["OTel Collector"]
    C --> A["Backend A"]
    C --> B["Backend B"]
```

Đây **không nhất thiết là lỗi**. Một copy metrics sang hai hệ thống lưu trữ tách biệt để migrate/compare là *intentional fan-out*, miễn không có pipeline quay vòng khiến cả hai copies quay lại **cùng backend/cùng phạm vi query**.

### 3.6. Tóm tắt

| Đường | Ai thu thập? | Ai lưu cuối? | Trùng khi nào? |
| --- | --- | --- | --- |
| App `/metrics` → Prometheus | Prometheus | Prometheus | Có đường thứ hai mang same logical data vào cùng TSDB/query view |
| SDK → Collector → Prom exporter → scrape | SDK/Collector rồi Prometheus pull | Prometheus | Vẫn scrape app direct cho cùng data |
| SDK → Collector → OTLP HTTP receiver | SDK/Collector push | Prometheus | Vẫn scrape app/collector exposition tương ứng |
| Prom receiver → Collector → Remote Write | Collector pull, exporter push | Remote backend | Backend đồng thời nhận same samples từ another Prometheus |
| Collector fan-out A/B | Một Collector export | Hai independent backends | Khi A/B được ingest chồng lại vào same view không dedup |
| HA Prometheus A/B → remote backend | Hai scrapers | Remote backend | Backend không có dedup HA hoặc nhãn replicas sai |

## 4. Single-writer principle trong OTel Metrics Data Model

Đặc tả OpenTelemetry Metrics Data Model quy định **mỗi metric data stream có một logical writer**. Tinh thần là tại một thời điểm chỉ một nguồn chịu trách nhiệm viết một chuỗi dữ liệu theo cùng identity.

### 4.1. Single-writer không có nghĩa chỉ một Collector trên toàn hệ thống

Một OTel Collector gateway có thể có nhiều replicas để nhận OTLP. Điều quan trọng là **các points của một stream không bị hai pipelines độc lập xử lý/ghi trùng vào cùng backend** theo cách phá semantics.

Khi Delta-to-Cumulative conversion cần state, nhiều Collector replicas nhận các points của cùng stream một cách không ổn định có thể gây sai accumulator, gaps hoặc resets. Cần routing/sticky assignment/stateful processor theo thiết kế, không chỉ bật thêm replicas rồi kỳ vọng dedup.

### 4.2. Single-writer không cấm replication có chủ đích

Bạn có thể gửi một luồng metrics tới hai backends độc lập để dự phòng hoặc migrate. Đó không nhất thiết là vi phạm khi từng backend có một logical representation rõ ràng và không ghi đè/merge lẫn nhau không kiểm soát.

**Sai** là hai writers với cùng identity gửi các points chồng chéo thời gian vào cùng logical stream mà receiver không có cơ chế hợp nhất có chủ đích.

### 4.3. “Receiver sẽ tự dedup” không phải thiết kế an toàn

Đặc tả có các khuyến nghị để receivers xử lý overlaps, nhưng **không bảo đảm mọi Collector, Prometheus hoặc vendor backend đều tự khử trùng lặp chính xác theo nghiệp vụ**.

Không thể dựa vào HTTP 200/202 hoặc một exporter không báo error để kết luận đã dedup đúng.

## 5. Bốn lớp trùng lặp thường gặp

### 5.1. Duplicated ingestion path

```text
App /metrics ---> Prometheus
       |
       +----> Collector prometheus receiver --> OTLP --> Prometheus
```

Một counter gốc bị ingest hai lần qua hai pipelines, có thể trở thành hai series khác labels hoặc một labelset có samples xung đột.

### 5.2. Duplicated instrumentation

```text
Một HTTP request
   |
   +--> Micrometer HTTP server timer
   +--> OTel HTTP semantic-convention instrumentation
```

Cả hai libraries có thể đo cùng request, nhưng xuất metric names/attributes khác nhau. Prometheus không thể tự đoán chúng là *semantically equivalent*. Một dashboard cộng cả hai counter families sẽ đếm đôi dù chỉ có một ingestion path cho từng family.

### 5.3. Duplicated export/pipeline fan-out quay về cùng backend

```text
Collector OTLP receiver
      |
      +--> metrics/main --> exporter prometheus_remote_write/main --> Backend A
      |
      +--> metrics/legacy --> exporter otlphttp/legacy --> Backend A
```

Hai exporters **khác protocol** nhưng cùng destination logical TSDB. Nếu cùng metric được chuyển thành hai series, backend thấy duplicate theo identity khác nhau; nếu cùng identity sẽ có collision hoặc out-of-order. Đây là kiến trúc sai trừ khi có filtering rõ và **hai pipelines xuất hai tập dữ liệu không giao nhau**.

### 5.4. Duplicated scrape configuration

Hai Prometheus jobs trong cùng server, hoặc hai Prometheus HA replicas, có thể scrape một target:

```yaml
scrape_configs:
  - job_name: direct-app
    static_configs:
      - targets: ["checkout:8080"]
  - job_name: duplicate-app
    static_configs:
      - targets: ["checkout:8080"]
```

Hai jobs tạo hai `job` labels khác nhau nên metrics có thể được lưu thành hai series dù cùng exporter. Sửa ở scrape configuration/source ownership, không phải PromQL chia đôi.

## 6. Vì sao duplicate có thể “âm thầm” hoặc gây lỗi TSDB?

### 6.1. Hai series khác labels: double count âm thầm

Ví dụ:

```text
checkout_requests_total{service="checkout",pipeline="direct"} 1000
checkout_requests_total{service="checkout",pipeline="otel"} 1001
```

Query:

```promql
sum by(service) (
  rate(checkout_requests_total[5m])
)
```

cộng cả hai. Nếu ứng dụng có 10 RPS thật, output có thể gần 20 RPS.

### 6.2. Cùng labelset, khác timestamp: interleaving không hợp lệ

Hai writers ghi:

```text
writer A: (10:00:00, 100); (10:00:15, 115)
writer B: (10:00:03, 103); (10:00:18, 117)
```

Trong cùng TSDB series, backend nhận theo thời điểm mạng gửi chứ không đảm bảo thứ tự timestamp. Một point đến muộn có thể bị `out of order` hoặc tạo chuỗi đan xen không còn đúng giả định single writer.

Ngay cả khi samples được chấp nhận, chuỗi counter có thể có nhiều bước lên/xuống giả do hai nguồn lấy mẫu ở thời điểm khác nhau.

### 6.3. Cùng timestamp, cùng value không tạo thêm dữ liệu hữu ích

Nếu Prometheus nhận cùng sample timestamp/value hai lần, có implementation coi là duplicate vô hại, nhưng **không phải một phép cộng tự động**. Hai writers không làm counter value tăng gấp đôi chỉ vì đẩy cùng timestamp/value.

Nếu timestamp giống nhau nhưng values khác nhau, receiver có thể báo `duplicate sample for timestamp`/collision. Vì vậy chỉ nhìn PromQL không bị nhân đôi **không chứng minh đường ingest không trùng**.

### 6.4. Nhiều namespaces, labels mất định danh gây collision

Nếu pipelines copy/dropped labels khác nhau, ví dụ:

```text
Source A: requests_total{service="api",pod="api-1",region="east"}
Source B: requests_total{service="api",pod="api-2",region="east"}
```

mà Collector/Prometheus relabel `labeldrop: pod` thì hai workloads độc lập bị nén về cùng identity `requests_total{service="api",region="east"}`, gây collision — **không phải dedup**.

## 7. Dấu hiệu trong PromQL: số liệu bị nhân đôi

### 7.1. Trước hết xem raw labels

```promql
checkout_requests_total
```

Trong Prometheus UI hoặc Grafana Explore, inspect `__name__`, `job`, `instance`, `service_name`, `service_instance_id`, `pipeline`, `cluster`, `pod` và timestamps.

### 7.2. Đếm series theo nguồn, không chỉ tổng

```promql
count by(job, instance) (
  checkout_requests_total
)
```

Nếu một logical instance xuất hiện dưới hai jobs khác nhau, đó là một **dấu hiệu cần điều tra**, chưa phải bằng chứng cuối cùng vì hai metrics ở hai jobs có thể đo hai tầng khác nhau.

### 7.3. So RPS từng source

```promql
sum by(job) (
  rate(checkout_requests_total[5m])
)
```

Nếu hai jobs có RPS gần bằng nhau cho cùng target, còn request logs/gateway chỉ ghi một luồng, nghi ngờ duplicate ingestion.

### 7.4. Query tổng đang che nhãn nguồn

```promql
sum without(job, instance, pipeline) (
  rate(checkout_requests_total[5m])
)
```

Câu này **vẫn cộng toàn bộ series**. Bỏ nhãn bằng `without` không loại nguồn trùng.

### 7.5. Nếu metric names khác nhau

```promql
{__name__=~"http_server_.*|http_requests_total|checkout_requests_total"}
```

Đây là selector điều tra, không phải query dashboard production. Sau khi dịch OTLP → Prometheus, tên metric có thể đổi dấu chấm thành gạch dưới và thêm suffix `_total`/đơn vị. Không kết luận “không có trùng” chỉ vì hai names khác nhau.

## 8. Metric identity giữa OTel Resource và Prometheus labels

OpenTelemetry có `Resource` attributes như:

```text
service.name = checkout
service.namespace = payments
service.instance.id = checkout-7f8c9bd-x2
k8s.namespace.name = payments
k8s.pod.name = checkout-7f8c9bd-x2
k8s.cluster.name = prod-east
```

Prometheus chỉ thấy labels sau translator, promotion và target labels. Với OTLP receiver native của Prometheus, `service.name` và `service.instance.id` có thể tạo `job` và `instance`; các resource attributes khác có thể được đưa vào `target_info` hoặc promoted thành labels tùy `otlp` config.

### 8.1. Sự khác nhau làm double count dễ bị che

Direct scrape:

```text
checkout_requests_total{
  job="checkout",
  instance="10.1.0.4:8080",
  namespace="payments"
}
```

OTLP ingestion:

```text
checkout_requests_total{
  job="payments/checkout",
  instance="checkout-7f8c9bd-x2",
  service_name="checkout"
}
```

Đây chỉ là **ví dụ minh họa về translation**, không phải output bắt buộc của mọi SDK/config. Cả hai có thể mô tả một process, nhưng `job`/`instance` đã khác. Một dashboard dùng `sum` qua hai jobs có thể đếm đôi; một query filter `job="checkout"` có thể vô tình bỏ nhánh OTLP.

### 8.2. Resource attributes và `target_info`

Prometheus OTLP receiver có thể tạo `target_info` để lưu resource metadata và tham chiếu qua `job`/`instance`. Mặc định không phải tất cả resource attributes được copy lên mọi metric, trừ khi `promote_resource_attributes` được cấu hình.

Không dựa vào việc `service.instance.id` luôn có mặt thành một label cùng tên. Xem phiên bản, translation strategy và raw series đang lưu.

### 8.3. Rủi ro của `resource_to_telemetry_conversion` toàn bộ

Một số Collector exporters hỗ trợ chuyển resource attributes thành labels. Việc copy **mọi** `resource` attribute vào metrics có thể:

- Làm cùng data qua hai exporters có labelsets khác nhau.
- Tăng cardinality mạnh bởi Pod UID, process ID hoặc build IDs.
- Phá queries cũ và tạo series churn khi rollout.
- Làm khó phân biệt duplicate paths và legitimately distinct instances.

Chỉ promote các attributes phục vụ truy vấn/aggregation, có chuẩn nhãn thống nhất giữa pipelines.

## 9. Counter, histogram và temporality khiến lỗi trùng khó nhận biết hơn

### 9.1. Cumulative counter

Prometheus counter thường tăng tích lũy rồi reset khi process restart:

```text
T0: 100
T1: 140
T2: 180
```

Nếu **hai đường** báo cùng counter cumulative vào backend với hai labelsets khác nhau, `rate` của mỗi series đều gần bằng nhau. `sum(rate(...))` sẽ gần gấp đôi.

Nếu hai đường ghi chồng cùng labelset nhưng lệch timestamps, có thể gây apparent resets hoặc out-of-order.

### 9.2. Delta counter

OTLP Sum có `AggregationTemporality: DELTA` (giá trị tăng trong một khoảng), khác `CUMULATIVE` (giá trị từ thời điểm bắt đầu). Một số Prometheus-compatible exporters/receivers yêu cầu chuyển delta → cumulative cho các counter semantics; đường chuyển đổi này cần state và tính đúng đắn của start/end times.

**Không** lấy một delta value mỗi 15 giây rồi coi nó là cumulative counter và chạy `rate()` như bình thường. Cũng không ingest cùng sự kiện bằng cả delta và cumulative paths rồi cộng chúng: hai cách biểu diễn một logical measurement.

### 9.3. Delta-to-cumulative cần một writer logic

Nếu Collector A và B đồng thời nhận các delta points của cùng stream nhưng tự tích lũy ở hai nơi, cumulative outputs có thể có offsets/reset khác nhau. Hai outputs gửi vào một backend có thể xung đột hoặc bị cộng đôi. Thiết kế stateful conversion phải bảo đảm stream ownership, routing hoặc receiver/backend dedup đúng đắn.

### 9.4. Classic histogram

Một histogram latency có thể có nhiều metric names:

```text
http_request_duration_seconds_bucket{le="0.1",service="checkout"}
http_request_duration_seconds_bucket{le="0.5",service="checkout"}
http_request_duration_seconds_bucket{le="+Inf",service="checkout"}
http_request_duration_seconds_sum{service="checkout"}
http_request_duration_seconds_count{service="checkout"}
```

Đó là **các thành phần hợp lệ** của một histogram, không phải duplicate scrape. Tuy nhiên nếu cùng bucket family được scrape direct và qua Collector thành **hai bản**, tổng `rate(_bucket)` có thể đếm hai lần.

Một p95 được tính sau khi nhân đều tất cả buckets đôi khi gần như không đổi; **không vì p95 giống mà khẳng định không có duplicate**. Kiểm tra `_count`/request rate và source identities.

### 9.5. Native histogram và classic histogram cùng tồn tại

Trong migration, một exporter có thể expose classic components và native histogram representation cho cùng phép đo. Đây có thể là **hai representations** được chủ động giữ để đối chiếu, không phải hai workloads.

Đừng cộng counts của classic và native representations như thể hai tập events độc lập. Chọn một đường/kiểu histogram cho SLO query và kiểm tra backend format compatibility.

## 10. Khi nào fan-out hợp lệ?

OTel Collector có thể fan-out metrics tới nhiều exporters. Ví dụ:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "127.0.0.1:4317"

exporters:
  otlphttp/primary:
    metrics_endpoint: "https://metrics-primary.example.net/v1/metrics"
  otlphttp/validation:
    metrics_endpoint: "https://metrics-staging.example.net/v1/metrics"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [otlphttp/primary, otlphttp/validation]
```

**Đây là ví dụ cấu hình định tuyến**; URLs là minh họa và cần TLS/auth phù hợp. Nếu hai backends lưu data **độc lập**, fan-out phục vụ so sánh/cutover có thể hợp lệ.

Nguy cơ xuất hiện nếu:

- Validation backend lại remote-write sang primary.
- Prometheus federation từ validation được primary scrape lại.
- Grafana/global query layer đồng thời đọc cả primary và validation rồi `sum` mà không biết đây là bản sao.
- Cả hai URLs thực ra là hai ingress gateways của **cùng tenant/TSDB**, cùng dữ liệu gửi hai lần.

**Điều cần kiểm soát là đích lưu/truy vấn cuối, không chỉ số lượng exporter trong Collector YAML.**

## 11. Mẫu kiến trúc an toàn A: Prometheus scrape trực tiếp

Nếu ứng dụng đã expose `/metrics` và không cần Collector xử lý metrics ứng dụng này, đơn giản nhất là **chỉ có Prometheus scrape ứng dụng**.

```yaml
# prometheus.yml — job duy nhất thu thập metric checkout
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout-direct
    static_configs:
      - targets: ["checkout.internal:8080"]
        labels:
          service: checkout
```

**Không đồng thời** cấu hình OTel Collector `prometheus` receiver scrape cùng endpoint và đẩy về chính Prometheus TSDB này.

OTel Collector vẫn có thể tiếp tục thu traces/logs từ ứng dụng. “Không dùng Collector cho checkout metrics” **không** có nghĩa phải bỏ OpenTelemetry hoàn toàn.

### 11.1. Ai có trách nhiệm?

- SDK/exporter ứng dụng: tạo một bộ metric series.
- Prometheus: scrape, relabel, gắn target labels, ingest.
- Collector: nếu không giữ đường metrics đó thì không gửi bản copy metrics checkout vào cùng backend.
- Grafana: truy vấn một source metric đã được thống nhất.

### 11.2. Ưu điểm và giới hạn

Ưu điểm: vận hành đơn giản, không cần bật OTLP receiver, giữ target health `up` và scrape errors. Giới hạn: Collector không thể xử lý/filter/enrich những metrics không đi qua nó; cần Kubernetes discovery và network route từ Prometheus tới app.

### 11.3. Không nhầm với Collector self-metrics

Collector có thể expose **metrics của chính tiến trình Collector**, ví dụ memory usage, receiver accepted points, exporter failures. Scrape self-metrics riêng không tự động là duplicate của checkout application metrics.

Điều tra *metric identity* và *source* trước khi xóa một self-monitoring scrape job có ích.

## 12. Mẫu kiến trúc an toàn B: SDK OTLP → Collector Prometheus exporter → Prometheus scrape

Nếu muốn SDK xuất OTLP và Collector chịu trách nhiệm chuyển đổi sang định dạng Prometheus, dùng **một đường** sau:

```mermaid
flowchart LR
    A["Checkout OTel SDK"] -->|"OTLP HTTP/gRPC"| C["OTel Collector"]
    C -->|"/metrics exposition"| P["Prometheus scrape collector"]
    P --> T["TSDB"]
```

### 12.1. Cấu hình Collector

Ví dụ với **otelcol-contrib** bản có `prometheus` exporter:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "127.0.0.1:4317"
      http:
        endpoint: "127.0.0.1:4318"

processors:
  batch: {}

exporters:
  prometheus:
    endpoint: "127.0.0.1:18889"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
```

Cổng chỉ bind localhost để minh họa triển khai cùng host; nếu Collector/Prometheus chạy ở Pods/containers khác nhau, cần DNS/network namespace thích hợp và giới hạn ingress/egress, không tự đổi thành `0.0.0.0` trên production không có policy.

### 12.2. Prometheus chỉ scrape Collector exporter

```yaml
scrape_configs:
  - job_name: checkout-from-otel
    static_configs:
      - targets: ["127.0.0.1:18889"]
```

Không giữ job direct-scrape `checkout:8080` cho **cùng phép đo** trong cùng backend nếu toàn bộ metrics ấy đã đi qua Collector.

### 12.3. Exporter pull có buffer/trạng thái

Collector `prometheus` exporter **expose một snapshot metrics theo cách pull**, không phải tự push toàn bộ OTLP datapoints vào Prometheus. Nó có các lựa chọn như `metric_expiration`, `send_timestamps`, `translation_strategy`. Với defaults, `send_timestamps` thường false: Prometheus gắn thời điểm scrape.

Vì thế tốc độ OTLP export và scrape interval có thể khác nhau; không giả định thời gian giữ mẫu/temporal resolution giống native OTLP push.

### 12.4. Lưu ý labels và resource attributes

Collector Prometheus exporter có `target_info` để biểu diễn resource metadata và `job`/`instance` có thể được hình thành từ `service.name`/`service.instance.id`. Ở các phiên bản mới, `resource_constant_labels` được khuyến nghị thay vì `resource_to_telemetry_conversion` cũ đã deprecated.

Đừng bật copy mọi resource attributes để “chữa thiếu service label” nếu không có cardinality budget. Chọn các attributes ổn định/được truy vấn thật sự.

### 12.5. Nếu nhiều Collectors cùng expose cùng data

Hai Collector replicas cùng nhận cùng OTLP metrics rồi expose endpoints riêng; Prometheus scrape cả hai có thể lại đếm đôi. Cần bảo đảm mỗi logical metrics stream có **một Collector exporter owner** hoặc query/backend dedup được hỗ trợ và cấu hình đúng.

## 13. Mẫu kiến trúc an toàn C: SDK → Collector → OTLP HTTP receiver Prometheus

Khi Prometheus được chọn làm backend OTLP native, không cần một scrape job thứ hai cho cùng ứng dụng.

### 13.1. Bật receiver trên Prometheus

Ví dụ lệnh lab:

```bash
prometheus \
  --config.file=prometheus.yml \
  --storage.tsdb.path=./prom-data \
  --web.listen-address=127.0.0.1:19090 \
  --web.enable-otlp-receiver
```

Prometheus phục vụ OTLP HTTP metrics tại:

```text
POST /api/v1/otlp/v1/metrics
```

**Receiver tắt mặc định** vì nó mở một đường ghi dữ liệu. Không expose endpoint này ra Internet công khai hoặc cho nguồn không đáng tin truy cập.

### 13.2. Collector gửi bằng OTLP HTTP

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "127.0.0.1:4317"
      http:
        endpoint: "127.0.0.1:4318"

processors:
  batch: {}

exporters:
  otlphttp/prometheus:
    metrics_endpoint: "http://127.0.0.1:19090/api/v1/otlp/v1/metrics"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlphttp/prometheus]
```

Điểm quan trọng: `metrics_endpoint` là **địa chỉ đầy đủ của endpoint metrics**. Nếu dùng cấu hình `endpoint` chung thay `metrics_endpoint`, nhiều OTLP HTTP exporters sẽ **tự thêm path `/v1/metrics`**; tránh nhầm thành `/api/v1/otlp/v1/metrics/v1/metrics`.

### 13.3. Không scrape Collector exporter nếu không dùng

Khi Collector chỉ dùng `otlphttp/prometheus`, không cần bật `prometheus` exporter ở cùng pipeline rồi cấu hình Prometheus scrape nó nữa.

Một Collector có thể đồng thời dùng `prometheus` exporter cho **self-telemetry hoặc tập metrics không giao nhau**, nhưng phải phân biệt rõ source/destination scope.

### 13.4. Prometheus nhận OTLP cần tính đến out-of-order

Prometheus docs cho biết OTLP + Collector batching/multi-replica có thể khiến datapoints đến không theo thứ tự timestamps. Có thể cân nhắc:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
```

**Đây không phải cấu hình dedup.** Nó chỉ cho phép ingest các samples đến muộn trong cửa sổ theo khả năng/version TSDB; nhiều writers cùng metric identity vẫn là lỗi logic và có thể làm counter sai. Không bật cửa sổ lớn chỉ để che hai pipelines cùng gửi trùng.

### 13.5. Cấu hình Resource promotion

Ví dụ theo tài liệu Prometheus:

```yaml
otlp:
  promote_resource_attributes:
    - service.name
    - service.namespace
    - service.instance.id
    - k8s.namespace.name
    - k8s.pod.name
    - k8s.cluster.name
```

Các attributes này sẽ có ảnh hưởng đến labels/time-series identity sau translation. Chọn tập nhỏ thực sự cần và so với direct scrape labels nếu đang migrate. Giá trị `service.instance.id` thay đổi theo process/pod có thể tạo churn; điều đó có thể đúng cho per-instance metrics nhưng không nên dùng cho metric chỉ cần service-level aggregate.

### 13.6. Đừng nhầm OTLP receiver với Remote Write receiver

Prometheus có hai flags/đường khác nhau:

```text
--web.enable-otlp-receiver           -> /api/v1/otlp/v1/metrics
--web.enable-remote-write-receiver   -> /api/v1/write
```

OTLP HTTP và Prometheus Remote Write **không tương thích bằng cách chỉ đổi URL**. Collector `otlphttp` exporter phải gửi tới OTLP receiver; `prometheus_remote_write` exporter phải gửi tới remote-write receiver/backend compatible.

## 14. Mẫu kiến trúc an toàn D: Collector scrape exporter rồi push Remote Write

Một số tổ chức đã có Prometheus exposition endpoints, nhưng muốn Collector làm agent thu thập và backend là Mimir/Cortex/Thanos Receive.

```mermaid
flowchart LR
    APP["Exporter /metrics"] -->|scrape| C["Collector prometheus receiver"]
    C -->|"Prometheus Remote Write"| B["Mimir / Cortex / Receive"]
```

### 14.1. Ví dụ Collector

```yaml
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: checkout-via-collector
          scrape_interval: 15s
          static_configs:
            - targets: ["checkout.internal:8080"]

processors:
  batch: {}

exporters:
  prometheus_remote_write:
    http:
      endpoint: "https://metrics-write.example.net/api/v1/push"

service:
  pipelines:
    metrics:
      receivers: [prometheus]
      processors: [batch]
      exporters: [prometheus_remote_write]
```

Tên exporter `prometheus_remote_write` và `http.endpoint` theo tài liệu Collector mới; alias `prometheusremotewrite`/top-level `endpoint` cũ có thể deprecated. Kiểm tra binary distribution và version: component thường thuộc **otelcol-contrib**, không mặc nhiên có trong mọi build Collector.

### 14.2. Hãy bảo đảm không còn sender thứ hai

Nếu đang có một Prometheus khác trực tiếp scrape `checkout.internal:8080` rồi `remote_write` vào cùng backend, đường Collector mới có thể là **bản thứ hai**.

Trước khi bật Collector production ingestion:

1. Kiểm kê owner của target.
2. Xác định receiver tenant và backend cluster.
3. Nếu dùng shadow tests, gửi sang **validation tenant/backend riêng**.
4. Cutover ownership: tắt/loại job cũ hoặc thay đường vào backend sao cho chỉ một writer.
5. So metric names/labels và sample timestamps sau cutover.

### 14.3. Temporality của Remote Write exporter

Theo tài liệu Collector Prometheus Remote Write exporter, **non-cumulative monotonic, histogram và summary OTLP metrics có thể bị drop** nếu chưa được chuyển đổi phù hợp. Từ “metrics không xuất hiện” không đồng nghĩa tự động là “đã dedup”.

Kiểm tra loại metric và `AggregationTemporality` gốc trước khi lựa chọn exporter. Không biến Delta Sum thành Cumulative bằng một phép cộng trong PromQL sau khi backend đã bỏ points.

### 14.4. WAL và retries không giải quyết duplicates nhiều nguồn

Remote Write exporter có queue/retry và tùy version có WAL riêng. Retries giúp reliability cho một pipeline; không ngăn một Prometheus khác đồng thời gửi cùng logical measurements.

Bật nhiều exporter workers có thể tăng out-of-order khi backend không hỗ trợ; tuân thủ ordered send/batch constraints của exporter và version.

## 15. Cấu hình SAI dễ gặp: một Collector mở hai exporters vào cùng Prometheus

```yaml
# CẢNH BÁO: cấu hình dùng để MINH HỌA lỗi, không triển khai production.
receivers:
  otlp:
    protocols:
      http:
        endpoint: "127.0.0.1:4318"

exporters:
  otlphttp/route_a:
    metrics_endpoint: "http://127.0.0.1:19090/api/v1/otlp/v1/metrics"
  otlphttp/route_b:
    metrics_endpoint: "http://127.0.0.1:19090/api/v1/otlp/v1/metrics"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [otlphttp/route_a, otlphttp/route_b]
```

Hai exporters đưa **cùng bộ datapoints** tới cùng endpoint. Prometheus không tự biết route A/B là “hai bản sao chỉ để dự phòng”; có thể nhận duplicate timestamps/ingest errors hoặc interleaving theo thứ tự mạng.

### 15.1. Chỉnh SAI thành ĐÚNG

```yaml
exporters:
  otlphttp/prometheus:
    metrics_endpoint: "http://127.0.0.1:19090/api/v1/otlp/v1/metrics"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [otlphttp/prometheus]
```

Đây là **trích đoạn thay đổi**, giả định `receivers.otlp` đã khai báo. Một pipeline metrics vào cùng backend chỉ cần một exporter route được chọn.

### 15.2. Hai pipelines cùng dùng một receiver cũng có thể gây trùng

```yaml
# MẪU SAI: cùng receiver được gắn vào 2 pipelines, 2 exporters
# cuối cùng gửi cùng metrics đến một logical backend.
service:
  pipelines:
    metrics/path_a:
      receivers: [otlp]
      exporters: [otlphttp/route_a]
    metrics/path_b:
      receivers: [otlp]
      exporters: [otlphttp/route_b]
```

Collector cho phép nhiều pipelines sử dụng cùng receiver. Dù `service.pipelines` có hai tên khác nhau, nếu cả hai xuất cùng data vào cùng backend thì **fan-out thành duplicated ingestion**.

### 15.3. Tắt một pipeline không đủ nếu còn đường app /metrics

Nếu đã bỏ route B nhưng Prometheus vẫn scrape `checkout:8080/metrics` và Collector route A vẫn push đúng same application metrics, duplicate còn tồn tại. Kiểm tra **toàn bộ end-to-end graph**, không chỉ Collector YAML.

## 16. Cấu hình SAI thứ hai: Prometheus scrape direct và scrape Collector Prometheus exporter

```yaml
# SAI nếu hai targets expose cùng logical checkout measurements.
scrape_configs:
  - job_name: checkout-direct
    static_configs:
      - targets: ["checkout.internal:8080"]

  - job_name: checkout-from-otel
    static_configs:
      - targets: ["otel-collector:8889"]
```

Prometheus không hiểu `checkout-from-otel` là bản sao của `checkout-direct`. Mỗi `job`/`instance` tạo labelset khác; `sum(rate(...))` có thể đếm hai nguồn.

**Sửa:** Chọn một job để ingest checkout metrics. Vẫn có thể scrape Collector **self-metrics** ở endpoint khác nếu chúng mô tả sức khỏe Collector, không phải bản copy checkout workload.

### 16.1. Một ngoại lệ hợp lệ: tách metric families

Nếu Collector exporter chỉ expose `service:checkout_sli:rate5m` (aggregate riêng), còn direct scrape chỉ chứa raw `checkout_requests_total` và không nhập aggregate vào phép tổng raw, cả hai có thể cùng tồn tại với **metric contracts rõ**.

Nhưng phải xác định người dùng không vô tình cộng series raw và pre-aggregated như những workloads độc lập. Không gọi hai metric families khác nhau là “đã dedup”; chúng là **hai outputs có semantics được định nghĩa**.

## 17. Prometheus còn ghi thêm internal metrics: không phải tất cả là duplicate

Mỗi scrape target có `up`, `scrape_duration_seconds`, `scrape_samples_scraped` do Prometheus tạo. Đây là **scrape-health metrics**, không phải ứng dụng tự export. Collector cũng có internal telemetry về pipelines, retries và processors.

Một query:

```promql
count(up)
```

đếm các scrape targets, không đếm logical ứng dụng services. Sau khi đổi app scrape thành Collector scrape, `up` có thể chuyển từ “app metrics endpoint được scrape” sang “Collector prometheus exporter endpoint được scrape”, hai semantics khác nhau.

Trong hệ thống push OTLP trực tiếp, app metric series **không tự có target-level `up`** như một Prometheus scrape job thông thường. Để kiểm tra pipeline health, phải theo dõi Collector receiver/exporter metrics, target application health và backend ingestion freshness bằng cách riêng.

### 17.1. Không thay `up` bằng metric nghiệp vụ tùy tiện

`up=1` chỉ xác nhận scrape HTTP endpoint thành công; metrics ứng dụng vẫn có thể missing. Ngược lại OTLP push metrics đến Prometheus không có `up` tương ứng; không đánh giá data path chỉ bằng `up{job="checkout"}` nếu job đã bị bỏ khi migrate.

### 17.2. Quan sát `target_info`

`target_info` biểu diễn Resource metadata của OTLP ingestion, không phải counter `checkout_requests_total`. Nhưng nếu two resource identities tạo hai `target_info` entries cho cùng process, đó là dấu hiệu cần kiểm tra resource mapping/duplicated paths.

## 18. Tên metric, labels, units thay đổi khi qua OTel

Một metric OTel có thể tên `http.server.request.duration`, unit `s`, kiểu Histogram, với attributes `http.request.method` và `http.response.status_code`.

Sau mapping sang Prometheus, metric name có thể đổi thành:

```text
http_server_request_duration_seconds
```

hoặc có variants theo translation strategy, encoding và compatibility version. Vì vậy đừng so số lượng series chỉ bằng tên metric thô.

### 18.1. Translation có thể tạo hai tên cho một logic

Ví dụ direct instrumentation dùng `http_request_duration_seconds` trong khi OTel semantic conventions dùng `http_server_request_duration_seconds`. Hai histogram families cùng đo server latency cho một request nhưng khác tên.

Một dashboard “tổng toàn latency” không thể chỉ cộng cả hai `_count` rồi gọi đó là requests thật.

### 18.2. Units phải nhất quán

Nếu một đường xuất latency bằng milliseconds, đường khác seconds, cộng trực tiếp values là sai **dù không có double counting**. Đọc HELP/UNIT metadata, OTel instrument units và translation strategy; chuẩn hóa ở instrumentation/Collector conversion.

### 18.3. Histogram buckets có thể khác

Cùng latency events qua two histograms có bucket boundaries khác nhau; một `sum by(le)` của classic buckets có thể trộn những boundaries không đồng nhất, khiến p95 không đáng tin.

Trước khi cộng histogram rates, chọn một instrumentation/source và xác minh bucket schema, `le`, aggregation scope, sample type (classic/native).

## 19. OTel Collector xử lý dữ liệu qua pipeline: đâu là chỗ có thể cắt trùng?

Một Collector metrics pipeline:

```text
Receiver(s)
    -> Processor(s)
       -> Exporter(s)
           -> Backend
```

Bạn có thể ngăn duplicated path ở nhiều lớp:

1. **SDK/exporter:** tắt một MetricReader/exporter đo cùng metric.
2. **Collector receiver:** chỉ một receiver thu logical source.
3. **Collector pipelines:** tránh cùng receiver xuất cùng metrics qua hai routes tới same destination.
4. **Collector processor:** lọc riêng một metric family trong cutover nếu có contract rõ.
5. **Backend ingest:** có policy idempotency/HA dedup *đã được chứng minh*, không tự dựa vào.
6. **Query:** selectors chọn một family/route — thường là workaround tạm, không sửa tài nguyên bị ingest trùng.

### 19.1. Filters phải ở đúng nguồn trùng

Nếu một ứng dụng dùng hai libraries instrument cùng endpoint, filter trong Collector theo **metric name/instrumentation scope** có thể chọn một family làm source of truth. Nếu trùng phát sinh từ **direct Prometheus scrape ngoài Collector** và **Collector push**, processor trong Collector chỉ cắt **nhánh Collector**, không tự vô hiệu direct Prometheus scrape.

### 19.2. Filter processor là “drop”, không phải HA merge

Với OTel Collector `filter` processor hỗ trợ OTTL (tùy build/version):

```yaml
processors:
  filter/drop_legacy_checkout:
    error_mode: ignore
    metrics:
      metric:
        - 'name == "legacy_checkout_requests"'
```

Đây là ví dụ **chỉ drop toàn metric theo tên OTel trước translation**; không được dùng khi vẫn có consumer quan trọng của family đó. Syntax và scope cần xác minh với binary/Collector version. `filter` không suy biết 2 metric families khác tên có cùng events, cũng không thay thế một HA-aware deduplicator.

### 19.3. Đừng drop cả service để chữa một metric

Một filter dựa trên `service.name=checkout` có thể xóa mọi metrics dịch vụ, khiến alerting mất CPU/memory/latency. Ưu tiên sửa nguồn duplicate ở graph configuration, hoặc filter metric names có ranh giới tạm thời rất rõ.

### 19.4. Debug exporter để xem dữ liệu **trước** khi push

```yaml
exporters:
  debug:
    verbosity: detailed
```

Có thể thêm `debug` exporter vào metrics pipeline **ở môi trường lab/staging** để xem type, resource attrs và metric names trước conversion. Không bật `verbosity: detailed` rộng trên production vì chi phí logs và rủi ro lộ labels/dữ liệu nhạy cảm.

## 20. Lab: tái hiện việc cùng counter đi vào một Prometheus qua hai đường

Lab này dùng một exporter Python độc lập: bộ đếm tăng **10 requests/s** theo nhịp timer, không phụ thuộc số lần scrape. Ta chủ động cấu hình:

1. **Đường trực tiếp:** Prometheus scrape `http://127.0.0.1:19080/metrics`.
2. **Đường gián tiếp:** OTel Collector `prometheus` receiver scrape đúng exporter ấy, rồi `otlphttp` exporter gửi metrics tới **native OTLP receiver của cùng Prometheus**.

Nếu paths tạo ra hai series khác labels nhưng cùng tên metric, `sum(rate(...))` có thể gần **20 requests/s** dù exporter chỉ tăng 10/s. Nếu translator tạo tên khác hoặc labels trùng, có thể biểu hiện thành metric families khác nhau hoặc duplicate/out-of-order errors. **Không khẳng định mọi phiên bản đều cho đúng 20/s.**

Tất cả lệnh là **hướng dẫn trên máy lab Linux/WSL/macOS**, không phải hành động worker đang thực thi. Không dùng production data directory, credentials hoặc public bind addresses.

### 20.1. Sơ đồ lab

```mermaid
flowchart TD
    APP["Python exporter<br/>127.0.0.1:19080<br/>10 count/s"] -->|"direct scrape"| P["Prometheus<br/>127.0.0.1:19090"]
    APP -->|"Collector prometheus receiver"| C["OTel Collector contrib"]
    C -->|"OTLP HTTP POST"| P
    P -->|"PromQL"| Q["Query API"]
```

### 20.2. Chuẩn bị folder riêng

```bash
LAB="/tmp/otel-prom-duplicate-lab"
test ! -e "$LAB" || {
  echo "Folder exists; choose a new lab path" >&2
  exit 1
}
mkdir -p "$LAB/prom-data"
```

Không dùng `rm -rf` để tự xóa thư mục đã có. Các cổng 19080, 19090 và service Collector phải cùng network namespace; trong Docker/Kubernetes cần đổi địa chỉ DNS phù hợp.

### 20.3. Exporter Python

Lưu `$LAB/demo_exporter.py`:

```python
#!/usr/bin/env python3
"""Lab exporter: 10 logical requests per second, independent of scrape."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock, Thread
from time import sleep

lock = Lock()
counter = 0


def generate():
    global counter
    while True:
        sleep(1)
        with lock:
            counter += 10


class Metrics(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404)
            return
        with lock:
            value = counter
        body = "\n".join([
            "# HELP demo_checkout_requests_total Synthetic completed requests.",
            "# TYPE demo_checkout_requests_total counter",
            f'demo_checkout_requests_total{{service="checkout"}} {value}',
            ""
        ]).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    Thread(target=generate, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", 19080), Metrics).serve_forever()
```

`"\n".join(...)` tạo Prometheus exposition có line breaks hợp lệ. Giá trị counter không tăng do lệnh `curl`/scrape mà tăng vì luồng `generate`; nhờ vậy có một baseline độc lập.

Terminal A:

```bash
python3 "$LAB/demo_exporter.py"
```

Terminal kiểm tra:

```bash
curl -fsS 'http://127.0.0.1:19080/metrics'
```

Sau 10 giây, counter tăng khoảng 100. Không chạy mã này ở môi trường production.

### 20.4. Cấu hình Prometheus direct scrape

Lưu `$LAB/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: demo-direct
    static_configs:
      - targets: ["127.0.0.1:19080"]
        labels:
          ingest_path: direct
```

Nhãn `ingest_path` cố ý giúp phân biệt paths trong lab; nó **không** nên trở thành nhãn động cho mọi request hoặc được dùng để hợp pháp hóa ingestion trùng trong production.

### 20.5. Khởi động Prometheus có OTLP HTTP receiver

```bash
promtool check config "$LAB/prometheus.yml"

prometheus \
  --config.file="$LAB/prometheus.yml" \
  --storage.tsdb.path="$LAB/prom-data" \
  --web.listen-address=127.0.0.1:19090 \
  --web.enable-otlp-receiver
```

Terminal B. Flag `--web.enable-otlp-receiver` chỉ dành cho lab loopback, không mở public write endpoint.

### 20.6. Đối chiếu baseline một đường

```bash
curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="demo-direct"}'
```

Sau vài lần scrape, `up` thường bằng 1.

```promql
rate(demo_checkout_requests_total{ingest_path="direct"}[2m])
```

Khi đủ mẫu, kỳ vọng **xấp xỉ 10 requests/s**. Query tổng cùng thời điểm:

```promql
sum(rate(demo_checkout_requests_total[2m]))
```

cũng xấp xỉ 10/s khi chưa có Collector.

### 20.7. Cấu hình Collector tạo đường thứ hai

Lưu `$LAB/otelcol.yml`:

```yaml
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: demo-via-collector
          scrape_interval: 15s
          static_configs:
            - targets: ["127.0.0.1:19080"]
              labels:
                ingest_path: via_collector

processors:
  batch: {}

exporters:
  otlphttp/to_prom:
    metrics_endpoint: "http://127.0.0.1:19090/api/v1/otlp/v1/metrics"

service:
  pipelines:
    metrics:
      receivers: [prometheus]
      processors: [batch]
      exporters: [otlphttp/to_prom]
```

Dùng distribution **otelcol-contrib** có Prometheus receiver. Đây là cấu hình **cố tình tạo duplicate logical data** để học; không deploy production.

### 20.8. Validate và chạy Collector

```bash
otelcol-contrib validate --config="$LAB/otelcol.yml"
otelcol-contrib --config="$LAB/otelcol.yml"
```

Terminal C. Nếu binary không hỗ trợ subcommand `validate`, tham khảo help/version; phải bảo đảm config được parse đúng và components có trong build. Nếu trả HTTP 404/415/400, kiểm tra OTLP path/flag/content type và error logs.

### 20.9. Inspect raw series sau hai đường

```bash
curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query={__name__=~"demo_checkout_requests.*"}'
```

Tìm:

- Metric name đã normalized/translated như thế nào?
- Có `ingest_path=direct` và `ingest_path=via_collector`?
- `job`/`instance`/Resource attrs có thay đổi?
- Có warnings duplicate/out-of-order không?

Nếu cùng metric name và hai `ingest_path` khác nhau:

```promql
sum by(ingest_path) (
  rate(demo_checkout_requests_total[2m])
)
```

có thể trả gần 10/s cho mỗi path.

```promql
sum(rate(demo_checkout_requests_total[2m]))
```

có thể gần **20/s**, tức gấp đôi logical counter thực. Nếu hai paths bị dịch thành tên khác, đối chiếu hai metric families tương đương thay vì chạy một selector rồi tuyên bố không bị trùng.

### 20.10. Ngừng route thứ hai

Dừng tiến trình **Collector lab** tại terminal C bằng Ctrl+C. Giữ exporter Python và Prometheus hoạt động. Kiểm tra:

```promql
sum(rate(demo_checkout_requests_total{ingest_path="direct"}[2m]))
```

khoảng 10/s, và khi samples của route Collector hết window/lookback, query tổng gần 10/s.

**Historical series không bị xóa ngay.** Một query range bao gồm giai đoạn Collector đã gửi dữ liệu vẫn có thể thấy samples trùng/đếm đôi trong quá khứ. Đây là lý do migration cần đánh dấu cutover và thiết kế dashboards/recording rules có timestamp/range phù hợp.

### 20.11. Kiểm tra tại mốc thời gian xác định

```bash
curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=demo_checkout_requests_total' \
  --data-urlencode 'time=2026-12-06T03:20:00Z'
```

Timestamp là **minh họa**; phải đổi thành mốc lab thực sự có data. Không dùng query `now` để phán xét các samples rất cũ.

### 20.12. Quan sát chi phí thêm

So một đường và hai đường về:

- `prometheus_tsdb_head_series`.
- Tốc độ appended samples.
- Collector receiver accepted/exporter sent metric points.
- OTLP HTTP receiver request count/errors.
- CPU/RAM/network của Collector và Prometheus.
- `count by(job,instance)` và service-level RPS.

Nếu backend reject same-label duplicates, series count có thể không tăng gấp hai; sự trùng vẫn gây request/processing waste và TSDB append errors.

### 20.13. Giới hạn của lab

Lab không kiểm thử Mimir HA dedup, Remote Write backend, native histogram/exemplars, production TLS/auth/tenant, Kubernetes SD hay real request server code. Nó chỉ chứng minh logic **hai ingestion routes → cùng đích** và cách cắt bớt.

## 21. Lab phụ: hai OTLP exporters cùng endpoint

Trên Collector staging, dùng một OTel SDK test làm nguồn. Cấu hình hai exporter instances:

```yaml
exporters:
  otlphttp/a:
    metrics_endpoint: "http://127.0.0.1:19090/api/v1/otlp/v1/metrics"
  otlphttp/b:
    metrics_endpoint: "http://127.0.0.1:19090/api/v1/otlp/v1/metrics"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [otlphttp/a, otlphttp/b]
```

Đây là **trích đoạn intentionally wrong**, giả định `receivers.otlp` đã cấu hình. Nhìn logs/metrics:

- Một batch nhận ở OTLP receiver.
- Hai exporters gửi cùng batch tới cùng endpoint.
- Backend có thể reject duplicate timestamps hoặc ingest interleaved data, không nhất thiết tăng RPS gấp đôi.
- Source `rate()` có thể trông bình thường nếu receiver drop duplicates; đó không chứng minh pipeline graph đúng.

Sửa bằng cách giữ một exporter route hoặc đưa route thứ hai sang **validation backend tách biệt** với ownership rõ ràng.

## 22. Giám sát hai đầu để phát hiện trùng

### 22.1. Collector self-telemetry

Các families có ích (tên/labels/suffix có thể thay đổi theo binary):

- `otelcol_receiver_accepted_metric_points`: datapoints receiver nhận vào pipeline.
- `otelcol_receiver_refused_metric_points`: datapoints receiver từ chối.
- `otelcol_exporter_sent_metric_points`: datapoints exporter đã gửi.
- `otelcol_exporter_send_failed_metric_points`: datapoints gửi lỗi.
- `otelcol_exporter_queue_size` và `otelcol_exporter_queue_capacity`: queue pressure nếu có.
- Collector HTTP/gRPC request counts, retry/drop logs, CPU/memory.

Từ một receiver có hai exporters, tổng exporter sent points có thể tăng gấp hai **một cách hợp lệ khi fan-out ra hai backends độc lập**, nhưng đáng ngờ nếu hai exporters cùng đổ vào **một backend**. Luôn hiểu destination topology.

### 22.2. Suffix/version internal metrics

OTel Collector có khác biệt giữa internal OTLP metric names và Prometheus exposition names, tiền tố `otelcol_`, `_total` hoặc UTF-8/dotted names tùy version. Không hardcode dashboard từ bài học mà không xem `/metrics` và HELP text thật.

### 22.3. Prometheus TSDB

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

Hai số này giúp phát hiện tăng cardinality/ingest sau rollout, nhưng phải so với request log/gateway baseline, vì tăng workload hợp lệ cũng làm chúng tăng.

### 22.4. Prometheus scrape timestamp errors

```promql
rate(prometheus_target_scrapes_sample_duplicate_timestamp_total[5m])
```

```promql
rate(prometheus_target_scrapes_sample_out_of_order_total[5m])
```

Hai counters phản ánh errors của **scrape path** theo phiên bản Prometheus. Không suy mọi lỗi native OTLP receiver cũng phản ánh ở đó. Với OTLP path, xem request HTTP handler/error logs và TSDB append metrics liên quan.

### 22.5. Ruler/Grafana phải có baseline độc lập

So:

```promql
sum by(job)(
  rate(demo_checkout_requests_total[5m])
)
```

với event generator/gateway logs/real ingress request rate. Nếu các jobs cùng phản ánh chính một measurement, cần sửa ownership.

Nếu tên metrics khác nhau do translation, so cả **hai families có semantics giống nhau**. Một dashboard một family không tăng không có nghĩa backend không ingest duplicate family khác.

## 23. Ma trận triệu chứng và chẩn đoán

| Triệu chứng | Nghi vấn ưu tiên | Cách kiểm tra |
| --- | --- | --- |
| RPS gấp đôi sau khi bật Collector | Direct scrape + Collector push/expose cùng data | Raw series by job/path |
| Hai tên metric cùng đo một HTTP request | Dual Micrometer/OTel instrumentation | Instrumentation scope/semconv |
| Hai series chỉ khác `job` | Two scrape jobs hoặc translation labeling | Prometheus targets + OTel resources |
| Collector accepted bình thường, exporter sent gấp đôi | Fan-out cùng destination | Service pipelines/exporters |
| Duplicate timestamps | Same identity từ nhiều writers | Source timestamp/TSDB logs |
| Out-of-order samples | Reordered writers/batching/retry | Timeline và receiver queues |
| OTLP receiver HTTP 404 | Flag/URL sai | `--web.enable-otlp-receiver` và endpoint |
| Collector Prometheus receiver nhận được, backend không có metric | OTLP exporter lỗi/drop type/tenant | Exporter errors/temporality |
| Classic histogram count gấp đôi | Bucket family duplicated | `_count` + `le`/path grouping |
| p95 gần không đổi nhưng samples gấp đôi | Buckets scale gần đồng đều | Request rate và _count |
| Target `up=1` nhưng metric bị trùng | `up` đo scrape health, không đo uniqueness | Metric family/labels |
| Sau cắt route data mất | Route vừa cắt là nguồn duy nhất của family | Ownership map, rollback |
| Sau cắt route vẫn thấy 2 series lịch sử | TSDB retention/PromQL lookback | Query timestamp/range |
| Head series tăng do nhãn pod ID | Resource promotion/cardinality | Inspect labels, churn |
| Counter vọt/reset bất thường | Delta/Cumulative handling hoặc writers đan xen | Start time/temporality |
| OTLP accepted 2xx nhưng query rỗng | Translator naming, tenant, start times, retention | Raw names & labels, logs |
| Backend 400 out-of-order | Data ordering, not necessarily duplicate events | Time series identity/queues |
| Một Pod có hai `ServiceMonitor`/`PodMonitor` jobs | Duplicate scrape from Operator configs | Generated Prometheus config |
| Data trùng ở global view, từng backend độc lập đúng | Query federation/cross-backend merge | Query frontend sources & HA policy |

## 24. Runbook 1: RPS tăng gần gấp đôi sau khi bật OTel Collector

Tình huống: checkout được đo gần 800 requests/s từ gateway, sau rollout OTel Collector, Grafana hiển thị gần 1.600 requests/s.

### Bước 1 — Ghi lại mục tiêu so sánh

Rà soát gateway và app có đo cùng scope không: incoming requests hay completed requests, health checks, retries, 4xx/5xx, ingress path, region và 5 phút đánh giá. **Không so một counter “cả requests” với một metric “chỉ successful requests” rồi kết luận nhân đôi.**

Ghi fixed query timestamp và cùng khoảng thời gian để so before/after.

### Bước 2 — Inspect raw series

```promql
{__name__=~".*checkout.*requests.*"}
```

Xác định names đã được convert từ OTel. Với metric family nghi ngờ:

```promql
count by(job, instance, service, ingest_path)(
  checkout_requests_total
)
```

Chú ý nếu labels `service` hoặc `ingest_path` không tồn tại ở tất cả series, chúng sẽ không tự được thêm. Cần đọc kết quả thật thay vì tin labels trong ví dụ.

### Bước 3 — Chia RPS theo source/path

```promql
sum by(job, instance)(
  rate(checkout_requests_total[5m])
)
```

Nếu hai jobs có rates tương đương, xem chúng có cùng physical target/app process không. Ngược lại nếu hai jobs đo hai workload khác nhau, không được loại một.

### Bước 4 — Vẽ graph pipeline ngoài Prometheus

Kiểm tra cả:

- App metric exporter: `/metrics`, OTel SDK MetricReader(s).
- Prometheus `scrape_configs`, `ServiceMonitor`/`PodMonitor`/`ScrapeConfig`.
- Collector `receivers` và `service.pipelines.metrics*`.
- Collector `exporters` có đổ tới cùng logical backend không.
- Backend OTLP receiver và Remote Write receiver endpoints.
- HA Prometheus replicas/receiver query layers; có dedup hay không.
- Recording rules đã tạo derived metric và dashboards có cộng raw + derived không.

### Bước 5 — Xác định source of truth

Chọn một trong ba:

1. Prometheus direct scrape.
2. SDK OTLP → Collector → Prometheus OTLP receiver.
3. SDK OTLP → Collector Prometheus exporter → Prometheus scrape.

Nếu Collector nhận Prometheus exposition rồi Remote Write thì coi đó là một phương án khác, nhưng vẫn chỉ **một authoritative route cho cùng raw metric vào cùng backend**.

### Bước 6 — Cutover có canary

Trong staging:

- Bật route mới ở validation backend/tenant **độc lập**.
- Đo một counter và một histogram có unit/labels đúng.
- So traffic baseline cùng timestamps.
- Cắt đường cũ hoặc đảm bảo metrics sets không giao nhau.
- Xác nhận data freshness, `rate`, error rate và alerts.
- Tắt shadow route sau nghiệm thu hoặc giữ hoàn toàn tách biệt.

### Bước 7 — Điều tra historical duplication

Sau khi chấm dứt route trùng, data cũ vẫn còn trong TSDB. Dashboard `last 24h` vẫn có thể nhìn thấy giai đoạn trước cutover được nhân đôi. Ghi một annotation mốc chuyển và quyết định có cần query filter theo thời gian/label không; **không tự xóa TSDB blocks** để “xóa số liệu sai” khi chưa có kế hoạch backup và blast-radius review.

## 25. Runbook 2: TSDB bị duplicate timestamp/out-of-order nhưng RPS không tăng

Không phải mọi duplicated ingestion đều tạo 2 series. Hai sources có thể bị map thành **cùng labelset**, khiến TSDB reject hoặc các points đan xen bất thường.

### 25.1. Bước phân loại

| Dấu hiệu | Cần phân biệt |
| --- | --- |
| `duplicate sample for timestamp` | Hai writers cùng timestamp, khác value |
| `out-of-order sample` | Điểm đến có timestamp cũ hơn series đã ghi |
| `sample out of bounds` | Timestamps ngoài cửa sổ TSDB |
| OTel SDK semantic error | Duplicate instrument identity/type/unit |
| Collector exporter retry | Có thể gửi lại cùng batch nhưng thường một logical writer |
| OTLP sender replicas | Hai pipelines/cùng stream identity |
| Scrape jobs collision | Relabel rules xóa job/instance/source distinction |

### 25.2. Chẩn đoán đích

- Đọc labels cuối của sample lỗi (nếu log cung cấp) và tìm những scrapers/exporters có thể tạo đúng labelset ấy.
- Đối chiếu collector receivers/exporters và resource-to-label translation.
- Kiểm tra `honor_timestamps` ở scrape path; nếu một exporter expose explicit timestamps, nhiều scrape routes có thể gửi sample cùng timestamp.
- So clock sync và end/start time của OTLP points.
- Kiểm tra queue/retries/parallel writers có làm đảo thứ tự không.

### 25.3. Không dùng out-of-order window làm dedup

Thêm:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
```

có thể xử lý các points đến muộn trong trường hợp cần hỗ trợ OTLP batching, nhưng **không** bảo đảm hai writers cùng data được merge đúng. Tăng window mà không sửa ownership có thể làm ingest data mâu thuẫn dễ dàng hơn.

### 25.4. Khi label collision do relabel/drop

Nếu hai real instances bị loại `instance`/`pod` và merge thành một labelset, **đừng chỉ drop một instance** để hết log errors. Cần phục hồi identity phân biệt **hai workloads thật**, hoặc aggregate tại đúng nơi có semantics xác định.

## 26. Quy trình migration không nhân đôi khi chuyển sang OTel

### 26.1. Ba pha đề xuất

**Pha 1 — Đối chiếu nguồn và hợp đồng metrics.**

- Inventory tất cả direct scrapes, Collector receivers, exporters và remote-write senders.
- Ghi mỗi logical signal do thành phần nào tạo, metric name/unit/type, labels, temporality, owner.
- Chọn route mới và dữ liệu quan trọng (RPS, error rate, latency buckets, saturation) làm canary.
- Phát hiện cùng metric có hai SDK instrumentations khác nhau.

**Pha 2 — Shadow mode cô lập.**

- Đưa route mới tới **validation backend/tenant** tách biệt, không trở lại primary.
- Chạy song song để đo chênh lệch và reconcile metrics với events thực.
- Không để Grafana global view cộng primary+validation như các sources độc lập.
- Review OTLP translation, resource identity, histogram types và support của backend.

**Pha 3 — Cutover một writer.**

- Tại cùng thời điểm có kiểm soát, rút route cũ khỏi primary và bật route mới ở primary.
- Xác minh không có khoảng overlap dài; kiểm tra retries/queues của route cũ còn drain vào primary không.
- Quan sát first sample, rate after two samples, staleness, alert thresholds và TSDB errors.
- Có quyền rollback có quản lý; tránh bật đồng thời cả hai sau khi rollback.

### 26.2. Cutover "break before make" hay "make before break"?

Nếu cần giảm data gaps, có thể có một khoảng **overlap ngắn nhưng được kiểm soát** ở **validation backend**, trong khi primary chỉ nhận một writer. Nếu buộc overlap trên primary để không mất sample, cần cơ chế ingest-dedup có thật, cùng logic identity và xác minh; nếu không backend có thể đếm đôi hoặc reject.

Không có một quy tắc “bật route mới 5 phút trước rồi tắt route cũ” an toàn cho mọi TSDB. Đó có thể là **5 phút sai số**.

### 26.3. Chuyển từ direct scrape sang OTLP push làm đổi target-health semantics

Trước cutover:

```promql
up{job="checkout-direct"}
```

Sau cutover chỉ push OTLP: không còn `up` direct scrape cho ứng dụng. Điều đó có thể khiến alert `up == 0` ngừng hữu ích hoặc query `absent(up{job="checkout-direct"})` kích hoạt.

Cần thay bằng:

- Health/liveness/probe của app.
- Collector receiver/exporter health.
- Ingestion freshness canary.
- Missing-series alert theo inventory và semantics mới.

### 26.4. Quy tắc roll back

Nếu route mới gây data loss, rollback bằng cách **khôi phục một route cũ** và rút route mới, không chạy cả hai không giới hạn. Đánh dấu cutover timestamps để các historical queries không bị diễn giải sai.

## 27. Những gì KHÔNG phải cách sửa duplicate bền vững

### 27.1. `sum without(source)`

```promql
sum without(ingest_path) (
  rate(checkout_requests_total[5m])
)
```

Vẫn cộng cả hai routes. Nó chỉ bỏ label khỏi grouping key.

### 27.2. `/ 2`

```promql
sum(rate(checkout_requests_total[5m])) / 2
```

Có thể tình cờ đúng khi đúng hai streams đầy đủ và cùng traffic. Sau khi một route lỗi, lại báo thiếu một nửa. Không dùng production.

### 27.3. `max by(service)`

```promql
max by(service) (
  rate(checkout_requests_total[5m])
)
```

Chọn series có rate lớn nhất, có thể hợp một dashboard **theo semantics max**, nhưng không phải dedup sample-level: time skew/resets/gaps tạo thiên lệch. Không áp chung cho histogram hoặc nhiều real instances.

### 27.4. `labeldrop` hết mọi labels khác biệt

```yaml
# VÍ DỤ SAI: xóa nhãn định danh để 'giống nhau'
metric_relabel_configs:
  - action: labeldrop
    regex: "instance|pod|job"
```

Khi nhiều workloads real trở thành cùng identity, sẽ có collision và data loss. Muốn aggregate, dùng PromQL/recording rules sau khi dữ liệu từ distinct sources được xác định đúng, không xóa identity trước ingest một cách mù quáng.

### 27.5. Tăng `out_of_order_time_window`

Chỉ giải quyết một điều kiện thời gian ingest, không tự quyết định source-of-truth. Bật cửa sổ lớn mà không kiểm soát writers có thể kéo dài lỗi semantic.

### 27.6. Bật HA tracker cho mọi duplicate route

Mimir/Thanos HA dedup dành cho những **replicas thực sự đại diện một logical target set** và có nhãn replica/HA group theo backend contract. Hai instrumentation SDKs khác nhau hoặc hai metric families có names/types khác nhau không tự trở thành HA pair.

### 27.7. Chỉ đổi metric name

Đổi `checkout_requests_total` thành `otel_checkout_requests_total` làm bớt label collision nhưng có thể **che double instrumentation** khi dashboard cộng cả hai metric families. Sửa nguồn/owner và query contract, không chỉ đổi tên.

## 28. SLO, alerting và histogram khi một phép đo có hai bản sao

### 28.1. Error rate

Nếu cả successful và failed counters đều bị duplicate **theo đúng một hệ số**, tỷ lệ error ratio:

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

có thể **tình cờ không đổi**, vì cả tử và mẫu được nhân đôi. Điều đó không chứng minh ingest đúng; absolute error budget consumption, request counts và query cost vẫn sai. Nếu hai paths có gaps/label differences, ratio cũng có thể lệch.

### 28.2. Histogram p95

Nếu tất cả classic histogram bucket rates nhân đôi đồng đều, `histogram_quantile` có thể cho p95 tương tự vì phân phối tỉ lệ giữ nguyên. Nhưng `_count`/`_sum` và throughput bị nhân đôi.

Nếu chỉ một subset được duplicate (một service/route/status), p95 có thể sai rõ rệt. Đối chiếu bucket schema và phạm vi từng route.

### 28.3. Recording rules

Một rule:

```yaml
groups:
  - name: checkout-sli
    interval: 30s
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by(service) (
            rate(checkout_requests_total[5m])
          )
```

sẽ **ghi lại giá trị đã bị nhân đôi** nếu input đã trùng. Thêm một rule aggregate không chữa data path. Sau khi sửa route, những recording samples lịch sử vẫn lưu giá trị sai, cần ghi chú thay đổi/điều chỉnh analysis.

### 28.4. Alerts có thể kích hoạt sai

Một alert vượt 1.200 requests/s có thể trigger khi traffic thật chỉ 700/s nhưng bị nhân đôi. Ngược lại latency p95 hoặc error ratio có thể trông ổn nên không cảnh báo; cần data-quality alerts về ingestion source ownership, sample anomalies và count discrepancies.

### 28.5. Không coi double count là tăng traffic thật

Trước khi đưa ra quyết định autoscaling, capacity hoặc rate limits từ metrics sau Collector rollout, kiểm chứng với ingress logs và direct exporter values. Một graph tăng gấp hai đúng lúc thay telemetry topology là dấu hiệu rất đáng kiểm tra.

## 29. Bảo mật và kiểm soát dữ liệu trên những đường ingest

### 29.1. OTLP receiver là một write endpoint

Prometheus docs mặc định tắt `--web.enable-otlp-receiver` vì nếu không có authentication, bất kỳ ai truy cập receiver có thể gửi time series tùy ý làm tăng cardinality/disk/CPU hoặc ghi dữ liệu giả.

- Không expose `/api/v1/otlp/v1/metrics` công khai.
- Dùng TLS/auth gateway và network policy/ingress allowlists theo tổ chức.
- Phân tách tenant credentials.
- Giới hạn rate/size/series và các labels cho phép.
- Giám sát request errors, cardinality/TSDB growth.
- Không ghi secrets/token ở metric labels hoặc trong `debug` exporter logs.

### 29.2. Collector OTLP receiver cũng là ingress

Collector `receivers.otlp.protocols.grpc/http` được bind tới địa chỉ cụ thể; `0.0.0.0` dễ vô tình mở rộng mạng. Nếu cần nhận từ Pods khác, dùng Service/NetworkPolicy/mTLS/auth phù hợp, không dựa vào “nội bộ cluster nên an toàn”.

### 29.3. Không dùng tenant headers để dedup

`X-Scope-OrgID` hoặc authorization token chỉ quyết định tenant/routing khi backend hỗ trợ, không phải bằng chứng hai writers là HA replicas. Trùng trong cùng tenant vẫn trùng; hai backends cùng query global view cũng có thể trùng.

### 29.4. Đọc logs theo nguyên tắc tối thiểu

Các attributes có thể chứa hostnames, pod IDs, URLs, business counters. Khi debug duplicates, chỉ log metric name, service/instance identity, path và timestamp cần thiết; redact customer/PII và tokens.

## 30. Cây quyết định chọn một nguồn ingest

| Tình huống | Đường đề xuất | Đường cần tránh |
| --- | --- | --- |
| App đã expose `/metrics`, Prometheus scrape ổn | App → Prometheus scrape | Collector scrape cùng app rồi push vào cùng TSDB |
| App chỉ có OTel SDK Metrics | SDK OTLP → Collector → một backend | SDK vừa gửi thẳng vào backend vừa qua Collector |
| SDK dùng OTLP nhưng Prometheus cần pull | SDK → Collector prometheus exporter → Prometheus | Prometheus vẫn scrape app direct cho cùng family |
| Backend Mimir/Thanos Receive nhận remote write | Collector prometheus receiver → PRW backend | Một Prometheus khác remote_write cùng raw samples |
| Đang thử migration | Route mới đến backend/tenant validation độc lập | Hai routes cùng primary rồi chia tổng cho 2 |
| Hai Prometheus HA replicas | Backend HA-aware dedup có contract nhãn | Coi HA replicas là hai workloads và cộng |
| Hai collectors scrape hai shards khác nhau | Giữ đủ hai shards, labels phân biệt | Drop một shard vì cùng metric name |
| Collector chỉ nhận traces/logs | Giữ direct metrics scrape, Collector phục vụ traces/logs | Tự tạo thêm metrics route không cần thiết |

### 30.1. Nguyên tắc nhanh

Hãy viết một câu cho từng metric family:

> “`<metric family>` của `<service/workload scope>` do `<owner>` chịu trách nhiệm tạo và đi qua **một** pipeline authoritative tới `<backend/tenant>`.”

Nếu chưa điền được câu này, bạn chưa có data ownership đủ rõ để khẳng định không bị double count.

### 30.2. Ghi rõ các trường hợp ngoại lệ

- **Validation/dual write**: có thể fan-out tới hai backends **tách biệt**, nhưng query production chỉ chọn authoritative one.
- **HA source**: hai scrapers cùng targets chỉ hợp lệ trong một backend nếu backend có dedup semantics được kiểm chứng.
- **Raw và derived metrics**: có thể cùng tồn tại nhưng không được cộng như hai tập events.
- **Classic và native histogram**: có thể dual-export khi migrate, nhưng SLO query chọn representation phù hợp.

## 31. Checklist trước khi rollout OpenTelemetry Metrics

### 31.1. Kiểm kê toàn đường

- [ ] Liệt kê ứng dụng/SDKs đang phát Prometheus exposition và OTLP Metrics.
- [ ] Liệt kê `scrape_configs`, `ServiceMonitor`, `PodMonitor` và jobs trùng target.
- [ ] Liệt kê Collector `receivers`, `processors`, `exporters` và `service.pipelines` thực sự được bật.
- [ ] Liệt kê OTLP HTTP/gRPC, PRW ingress, backend URLs và tenants.
- [ ] Biết Collector nào dùng resource/metric translation và đúng version.
- [ ] Biết Grafana/query frontend có thể hợp nhất hai independent backends hay không.
- [ ] Vẽ sơ đồ một logical metric đi tới những destinations nào.

### 31.2. Chuẩn hóa metric identity

- [ ] Metric name/type/unit/temporality của mỗi route đã đối chiếu.
- [ ] `service.name`/`service.instance.id`, `job`/`instance`, `cluster`/`pod` có ý nghĩa rõ.
- [ ] Không có raw label collision do labeldrop.
- [ ] Không copy mọi resource attrs chứa IDs động vào labels nếu không cần.
- [ ] Không trộn Delta Sum với Cumulative Counter mà không có transformation đúng.
- [ ] Histogram classic/native/exponential representations được phân biệt.
- [ ] Nếu có hai SDK instrumentations cùng business event, đã chọn một authoritative family.

### 31.3. Cấu hình backend và pipeline

- [ ] Chỉ một route ingest raw family vào primary TSDB.
- [ ] Collector `prometheus` receiver không scrape target mà primary đã scrape, trừ khi data được tách backend.
- [ ] Collector `prometheus` exporter không đồng thời được primary scrape nếu primary đã nhận same metrics qua OTLP push.
- [ ] Không có hai exporter instances cùng endpoint gửi same metrics.
- [ ] Không có shared receiver trong hai pipelines trùng cùng backend.
- [ ] OTLP endpoint là `/api/v1/otlp/v1/metrics` với flag đúng, hoặc PRW endpoint phù hợp protocol.
- [ ] Delta metrics/Native histogram support được xác minh ở exporter/backend.
- [ ] No unintended loops qua federation/query fan-in.
- [ ] HA dedup chỉ áp dụng cho đúng HA replica groups/labels.

### 31.4. Nghiệm thu

- [ ] Raw series names/labels được ghi lại trước và sau rollout.
- [ ] RPS/error counts đối chiếu independent event baseline cùng time/scope.
- [ ] Histogram counts/quantiles và bucket schemas hợp lý.
- [ ] Không có duplicate timestamp/out-of-order regression.
- [ ] Collector receiver/exporter sent/failures/queue metrics khỏe.
- [ ] TSDB head series/samples tăng đúng dự kiến.
- [ ] Alerts/recording rules được sửa khi direct `up` không còn.
- [ ] Có annotation thời điểm cutover để diễn giải historical double count.
- [ ] Rollback chỉ khôi phục **một** route authoritative.
- [ ] OTLP ingress/credentials/TLS/tenant permissions được bảo vệ.

## 32. Bài tập suy luận có đáp án

**Bài 1.** App có 500 RPS thật. Direct scrape và Collector OTLP push cùng counter thành hai series khác labels trong một Prometheus. `sum(rate(...))` có thể trả bao nhiêu?

*Đáp án:* Gần 1.000 RPS nếu hai series cùng metric name/scope, tức đếm hai lần cùng traffic.

**Bài 2.** Hai writers gửi cùng labelset và timestamp. Có chắc backend cộng hai values?

*Đáp án:* Không. Có thể duplicate/reject; cùng identity không bảo đảm ingest hợp lệ.

**Bài 3.** Hai Pods khác nhau cùng metric name là duplicates?

*Đáp án:* Không nếu phục vụ workloads độc lập; cần giữ nhãn Pod/instance và aggregate theo nhu cầu.

**Bài 4.** `sum without(ingest_path)(rate(...))` có tự loại một route?

*Đáp án:* Không, chỉ bỏ nhãn khỏi grouping.

**Bài 5.** Vì sao không chia kết quả cho 2?

*Đáp án:* Số routes có thể thay đổi, một route có thể down/gap hoặc khác scope; phép chia sai.

**Bài 6.** Hai Collector exporters cùng gửi tới một OTLP receiver có gì đáng ngại?

*Đáp án:* Duplicate write requests/data từ cùng một pipeline, timestamp conflicts hoặc interleaving.

**Bài 7.** Collector fan-out cùng metrics tới hai backends độc lập luôn sai?

*Đáp án:* Không, phù hợp với migration/validation nếu không merge hai copies như hai workloads.

**Bài 8.** Micrometer và OTel Java agent cùng instrument server HTTP, có thể gây double counting dù metric names khác nhau?

*Đáp án:* Có, đây là duplicated instrumentation/semantic family, cần chọn một nguồn.

**Bài 9.** OTLP Delta Sum có dùng `rate()` như một cumulative Counter được không?

*Đáp án:* Không trực tiếp; phải hiểu temporality hoặc dùng conversion/query thích hợp.

**Bài 10.** Vì sao delta-to-cumulative cần một logical writer/stateful ordering?

*Đáp án:* Mỗi delta phải được tích lũy một lần, theo đúng time interval; nhiều writers làm reset/overlap.

**Bài 11.** Cách bật Prometheus nhận OTLP HTTP?

*Đáp án:* `--web.enable-otlp-receiver` và endpoint `/api/v1/otlp/v1/metrics`.

**Bài 12.** OTLP receiver và Remote Write receiver của Prometheus có cùng giao thức không?

*Đáp án:* Không, endpoint/format/flag khác.

**Bài 13.** Exporter `prometheus` của Collector đóng vai trò pull hay push?

*Đáp án:* Expose `/metrics` để Prometheus **pull**; Collector `prometheus` receiver lại là thành phần **scrape** endpoints nguồn.

**Bài 14.** Sau migration từ scrape sang OTLP push, `up{job="checkout"}` không còn. App chắc chắn down?

*Đáp án:* Không; push-only không tự tạo target-level `up`. Cần health/freshness mới.

**Bài 15.** Có nên xóa `job`/`instance`/`pod` để các routes “giống nhau”?

*Đáp án:* Không, có thể merge nhầm real workloads và gây collisions.

**Bài 16.** Tại sao cùng p95 không chứng minh không bị double count?

*Đáp án:* Bucket counts có thể nhân cùng tỉ lệ, giữ percentile gần như không đổi dù request counts sai.

**Bài 17.** `target_info` xuất hiện thêm có chắc metric nghiệp vụ bị nhân đôi?

*Đáp án:* Không; nó mô tả OTLP Resource, cần xem app series/identity thật.

**Bài 18.** Collector receiver accepted bình thường nhưng exporter sent tăng gấp hai nghĩa là gì?

*Đáp án:* Có thể fan-out hợp lệ tới hai backends hoặc lỗi export trùng cùng backend; phải xem destinations.

**Bài 19.** Tắt một route mà historical graph vẫn cho thấy trùng, vì sao?

*Đáp án:* Dữ liệu cũ đã lưu trong TSDB, chưa hết retention và query range còn khoảng đó.

**Bài 20.** Bật out-of-order window có sửa single-writer violation?

*Đáp án:* Không. Chỉ thay tolerance của TSDB với late samples.

**Bài 21.** Hai HA Prometheus replicas remote-write cùng backend, phải dùng một lời giải giống duplicated SDK instrumentation không?

*Đáp án:* Không nhất thiết. HA replicas có thể dùng backend dedup chuyên biệt với labels và chính sách HA đúng; SDK dual instrumentation thì cần chọn semantic family.

**Bài 22.** Collector A scrape `payments`, Collector B scrape `inventory`. Có nên drop một bên để tránh metric name trùng?

*Đáp án:* Không; hai shards có workloads riêng, phải giữ đủ dữ liệu và labels đúng.

**Bài 23.** `write_relabel_configs` drop một metric có tác dụng với OTLP native receiver không?

*Đáp án:* Không theo cách của Prometheus remote_write sender. Filter phải nằm đúng pipeline; `write_relabel_configs` áp trên sender remote_write, không là lớp filter chung của mọi OTLP ingest.

**Bài 24.** RPS sau migration tăng đúng hai lần, baseline gateway không tăng. Nên kiểm tra gì đầu tiên?

*Đáp án:* Raw metric families/labels và đường direct-scrape vs Collector push; so cùng scope/time.

**Bài 25.** Vì sao cutover cần sửa recording rules?

*Đáp án:* Rule có thể đang aggregate dữ liệu trùng, hoặc dùng metric name/labels/`up` của đường cũ; phải kiểm chứng sau đổi nguồn.

## 33. Câu hỏi phỏng vấn vận hành

**1.** Duplicated instrumentation khác duplicated ingest path?

*Gợi ý:* Hai instruments ghi cùng event vs một aggregation được gửi hai route.

**2.** Single-writer principle nghĩa là không được có hai Collector instances?

*Gợi ý:* Không, vấn đề là một metric stream có một logical origin và không bị writes chồng lấp.

**3.** Hai series khác labels có thể đếm đôi mà TSDB không báo lỗi vì sao?

*Gợi ý:* Prometheus coi chúng là hai time-series identities độc lập.

**4.** Vì sao không tin mỗi `sum(rate)` khi làm migration?

*Gợi ý:* Query có thể tổng cả hai routes/metric families.

**5.** Phân biệt Collector `prometheus` receiver và exporter.

*Gợi ý:* Receiver scrape nguồn; exporter expose `/metrics` cho Prometheus scrape.

**6.** Prometheus native OTLP receiver khác Remote Write ở đâu?

*Gợi ý:* Protocol, endpoint, flag và exporter.

**7.** Delta/Cumulative có thể làm chuyện đếm đôi khó thấy thế nào?

*Gợi ý:* Conversion state, start/end timestamps, resets.

**8.** Vì sao p95 không đổi vẫn có thể có duplicated histograms?

*Gợi ý:* Quantile scale-invariant khi mọi buckets cùng nhân đôi, nhưng counts/sums sai.

**9.** Làm thế nào phân biệt two real service instances và two copies của một instance?

*Gợi ý:* Physical target/resource identity, tenant, labels, instrumentation ownership.

**10.** Có thể dựa vào backend duplicate timestamp errors để chứng minh duplicate path đã được xử lý không?

*Gợi ý:* Không. Rejections có thể gây data gaps/overhead.

**11.** Shadow route nên đi đâu?

*Gợi ý:* Validation backend/tenant độc lập, tránh merge vào production sums.

**12.** Dấu hiệu nghiệm thu cutover quan trọng nhất là gì?

*Gợi ý:* Một authoritative writer, đúng metrics/labels/temporality, baseline events, không errors/gaps lớn, roll back an toàn.

## 34. Ba tình huống kiến trúc

### 34.1. Spring Boot vừa Micrometer vừa OTel Java agent

Actuator Prometheus registry expose classic histogram `http_server_requests_seconds_*`. OTel Java agent cũng export HTTP server duration histogram qua OTLP. Cả hai có thể đo cùng requests với names/units/buckets khác nhau.

**Giải pháp:** Chọn metric family authoritative cho latency/error rate; validation family dùng backend riêng. Không tổng `_count` của hai representations rồi gọi đó là requests thật.

### 34.2. Hai OTel Collectors cùng scrape mọi Pod

Hai Collector replicas đều chạy Prometheus receiver có cùng Kubernetes SD targets, không có target allocation/sharding. Cả hai đẩy về một backend Remote Write.

**Giải pháp:** Phân bổ target ownership/sharding hoặc dùng HA dedup backend với contract HA đúng nếu chúng là HA replicas thực. Chỉ thêm `collector_id` thành labels rồi `sum` sẽ càng làm duplicate hiện rõ.

### 34.3. Two-backend shadow test nhưng query frontend hợp nhất

Primary nhận direct Prometheus scrape, validation nhận Collector OTLP. Mỗi backend riêng không có trùng. Tuy nhiên global query layer lại lấy cả primary+validation rồi cộng như hai workloads.

**Giải pháp:** Production datasource chỉ query authoritative primary; validation được query riêng để so. Nếu muốn query cả hai, phải có quy tắc source selection/dedup rõ và kiểm thử trước.

## 35. Tổng kết

1. Một phép đo qua hai đường **không** mặc định là hai workloads; phải vẽ pipeline nguồn → Collectors → backend/query.
2. OTel Metrics Data Model theo **single logical writer** cho mỗi stream. Fan-out nhiều backends độc lập khác với hai writers chồng vào một logical TSDB.
3. Hai paths **khác labelsets** thường gây double count âm thầm; cùng labelset/timestamp có thể gây duplicate/out-of-order chứ không cộng đều hai lần.
4. Phân biệt duplicate instrumentation, duplicate ingest, legitimate instances và HA replicas.
5. Ba lựa chọn cơ bản: **direct Prometheus scrape**, **Collector Prometheus exporter được scrape**, hoặc **Collector push qua native OTLP/Remote Write** — chọn một authoritative route cho cùng raw metric.
6. Prometheus native OTLP receiver dùng `--web.enable-otlp-receiver` và `/api/v1/otlp/v1/metrics`, khác Remote Write receiver.
7. Cumulative/Delta, metric type/unit, resource attributes và naming conversion phải đồng nhất trước khi so rates.
8. `sum without`, `max`, `/2`, `labeldrop` và out-of-order window không phải dedup tổng quát.
9. Lab counter 10/s giúp thấy data path bị lặp và cách giữ một writer; historical duplicate không tự biến mất.
10. Migration nên dùng validation backend riêng, canary, cutover có kiểm soát, rollback và annotations.
11. Giám sát Collector receiver/exporter metrics, Prometheus TSDB/ingest errors, raw labels và baseline request/gateway logs.
12. Bảo vệ OTLP/PRW write endpoints, credentials và tenant isolation, không mở ingress để debug tùy tiện.

### Tài liệu tham khảo chính thức và chuyên sâu

- [OpenTelemetry — Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): single-writer principle, stream identity, temporality, overlaps.
- [OpenTelemetry — Collector architecture](https://opentelemetry.io/docs/collector/architecture/): receivers/processors/exporters và fan-out.
- [OpenTelemetry — Collector configuration](https://opentelemetry.io/docs/collector/configuration/): service pipelines và exporters.
- [OpenTelemetry — Collector internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/): receiver/exporter metrics và naming.
- [OpenTelemetry — Prometheus/OpenMetrics compatibility](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/): metric names/types/exposition.
- [Collector Contrib — Prometheus receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/receiver/prometheusreceiver/README.md): Collector scrape behavior.
- [Collector Contrib — Prometheus exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusexporter/README.md): pull exporter, labels và translation.
- [Collector Contrib — Prometheus Remote Write exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusremotewriteexporter/README.md): remote-write protocol, queue, temporality.
- [Prometheus — Using Prometheus as OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/): native OTLP receiver, labels, target_info, out-of-order.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): Delta metrics và PromQL warnings theo version.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time-series identity.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape/relabel/OTLP settings.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate và histogram functions.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): retries, WAL/backpressure.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): metric types và naming.
- [PromLabs — Duplicate samples and out-of-order errors](https://promlabs.com/blog/2022/12/15/understanding-duplicate-samples-and-out-of-order-timestamp-errors-in-prometheus/): troubleshooting sample collisions.
