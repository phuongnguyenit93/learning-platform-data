# Nhãn nhận diện cụm, replica và phạm vi của `external_labels`

## Mục tiêu bài học

Một hệ thống có hai Prometheus cùng scrape các targets của cụm `prod-eu` để tăng tính sẵn sàng. Mỗi Prometheus có TSDB riêng, cùng ghi dữ liệu tại các thời điểm gần nhau. Backend trung tâm nhận được hai series:

```text
http_requests_total{cluster="prod-eu", replica="prom-a", job="api", instance="api-1:8080"} 1350
http_requests_total{cluster="prod-eu", replica="prom-b", job="api", instance="api-1:8080"} 1348
```

Làm cách nào backend biết hai series là **hai bản sao quan sát cùng đối tượng**, chứ không phải hai services độc lập? Vì sao local PromQL ở mỗi Prometheus có thể **không có** nhãn `cluster`/`replica` nhưng remote query lại có? Nếu một exporter đã phát `cluster="staging"` thì `external_labels: {cluster: prod-eu}` có ghi đè nó không? Khi gửi alert sang Alertmanager, có cần giữ nhãn replica không?

Đây là những câu hỏi quyết định **identity và phạm vi** của `global.external_labels`. Sai một nhãn có thể khiến HA dedup mất tác dụng, query nhân đôi lưu lượng, alert gửi trùng, hoặc tệ hơn là **gộp nhầm dữ liệu từ các cụm khác nhau**.

Bài học thuộc chương **HA và mở rộng** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Trong tổng thể vận hành Prometheus từ scrape, discovery, relabeling, PromQL, rules, TSDB, Grafana tới hiệu năng/cardinality, bài tập trung vào **nhận diện đúng nguồn và replica khi đưa dữ liệu/alerts ra bên ngoài**.

Sau bài học bạn có thể:

1. Cấu hình `global.external_labels` theo ngữ nghĩa `cluster`, `replica`, `environment`, `region` và `shard`.
2. Giải thích chính xác phạm vi của external labels trong **local PromQL/TSDB**, **remote write**, **federation**, **remote read**, **Thanos sidecar** và **Alertmanager**.
3. Phân biệt external labels với `relabel_configs`, `metric_relabel_configs`, `write_relabel_configs`, rule `labels` và `honor_labels`.
4. Hiểu quy tắc **chỉ bổ sung khi series chưa có cùng tên nhãn**; không hiểu nhầm là “ghi đè mọi nhãn”.
5. Thiết kế bộ nhãn **cùng cluster, khác replica** cho cặp HA, đồng thời **khác shard** cho các partitions scrape thật sự.
6. Biết rằng external labels **không phải** cơ chế HA replication, sharding, tenant authorization hay dedup tự động.
7. Thiết kế `alert_relabel_configs` để các replicas gửi cùng alert identity nếu Alertmanager cần deduplicate.
8. Biết vì sao `labeldrop: replica` trên remote write **không tương đương** query-layer dedup và có thể tạo duplicate/out-of-order.
9. Kiểm tra biến môi trường, stable label identity qua restart/rollout, backend labels, target labels và lỗi collision.
10. Làm lab với hai cấu hình Prometheus, mô phỏng HA/dedup và xác minh dữ liệu local–remote trước khi triển khai thật.

> **Giới hạn phiên bản & nhà cung cấp:** Phần cấu hình `global.external_labels` và nguyên tắc “only add when missing” bám sát [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/). Cách backend deduplicate, nhận dạng tenant hoặc tổ chức external labels của object-store blocks phụ thuộc hệ thống (Thanos, Cortex/Mimir, VictoriaMetrics hay một receiver khác) và phiên bản. Các tên host, URL, metric samples và kết quả số trong bài chỉ dùng để minh họa.

## 1. `external_labels` là gì — và **không phải** là gì?

### 1.1. Định nghĩa

Theo Prometheus, `global.external_labels` là **các nhãn bổ sung cho time series hoặc alerts khi giao tiếp với hệ thống bên ngoài**, gồm federation, remote storage và Alertmanager.

Ví dụ cấu hình:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
  external_labels:
    cluster: prod-eu
    replica: prom-a
    region: eu-west
```

Ba nhãn này mô tả **ngữ cảnh của nguồn Prometheus** khi data/alert đi ra ngoài. Chúng **không bắt buộc** phải là labels của từng target và không tự sửa bản ghi đã ingest trong local TSDB.

### 1.2. Những việc `external_labels` làm

- Giúp remote backend biết mẫu đến từ **cụm/region/môi trường nào**.
- Giúp hệ thống HA query nhận diện **replica nào** đã scrape cùng một logical target.
- Giúp Thanos sidecar gắn identity của Prometheus vào **block metadata** và query semantics.
- Được áp dụng trước `write_relabel_configs`, nên rule write relabel có thể lọc theo `cluster`/`replica`.
- Được áp dụng trước `alert_relabel_configs` khi gửi alerts tới Alertmanager, có thể giúp định tuyến/nhận diện hoặc được chủ ý loại bỏ trên đường alert.
- Có vai trò trong một số đường federation/remote read, với semantics phải kiểm tra theo API/backend.

### 1.3. Những việc `external_labels` **không** tự làm

- **Không thêm các nhãn đó vào mọi local TSDB sample** để local PromQL luôn query được.
- **Không sửa nhãn** đã tồn tại trên sample; không override ngẫu nhiên `cluster` hay `job`.
- **Không biến hai Prometheus thành shared-disk database** hay tự đồng bộ WAL/TSDB.
- **Không thực hiện HA dedup**, không chọn một replica tốt hơn và không ngăn double-count.
- **Không chia scrape targets thành các shards**; phải có cấu hình scrape/discovery/relabeling để phân công thực sự.
- **Không tổng hợp metrics**: `sum`, `rate` và các recording rules là chuyện khác.
- **Không thay quyền truy cập** tới remote receiver: labels không phải xác thực tenant.
- **Không tự xuất hiện thành nhãn** của output alert expression trước khi gửi ra ngoài; local evaluation vẫn dựa trên bộ nhãn local.

### 1.4. Luồng mẫu qua Prometheus

```mermaid
flowchart TD
    A["Exporter /metrics"] --> B["Target relabeling"]
    B --> C["Scrape + metric relabeling"]
    C --> D[("Local TSDB")]
    D --> E["Local PromQL / recording rules"]
    D --> F["Remote write branch"]
    F --> G["Bổ sung external_labels nếu chưa có"]
    G --> H["write_relabel_configs"]
    H --> I["Remote receiver"]
    D --> J["Thanos sidecar / federation"]
    J --> K["External labels ở boundary / block metadata"]
    K --> L["Global query"]
    E --> M["Alerting rule evaluation"]
    M --> N["External labels + alert_relabel_configs"]
    N --> O["Alertmanager"]
```

Đây là **sơ đồ khái niệm**; remote write, sidecar/federation và alerting có các bước triển khai riêng. Điều cốt yếu là **local time series** và **nhãn dùng ở boundary bên ngoài** là hai phạm vi khác nhau.

### 1.5. Bảng phân biệt bốn lớp identity

| Phạm vi | Nhãn thường có | Ai kiểm soát? | Định danh thứ gì? |
|---|---|---|---|
| **Target** | `job`, `instance`, `namespace`, `pod` | Service discovery, `relabel_configs` | Endpoint được scrape. |
| **Sample local** | `__name__`, `job`, `instance`, `status`, `route` | Exporter, target labels, metric relabel, recording rules | Một time series trong TSDB local. |
| **Prometheus external** | `cluster`, `replica`, `region`, `shard` | `global.external_labels` | Nguồn Prometheus và phạm vi tập dữ liệu bên ngoài. |
| **Backend/tenant** | Tenant ID/organization/ingestion partition | Receiver credentials, auth, backend config | Ranh giới ingest/query/security do backend áp dụng. |

**Không đồng nhất:** một nhãn tên `tenant` ở series là dữ liệu người gửi khai báo; nó không đương nhiên là danh tính được **receiver xác thực**.

## 2. Cấu hình `global.external_labels` và phạm vi trên một Prometheus

### 2.1. Vị trí trong `prometheus.yml`

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
  external_labels:
    environment: production
    cluster: prod-eu
    replica: prom-a

scrape_configs:
  - job_name: api
    static_configs:
      - targets: ['api-1.internal:8080', 'api-2.internal:8080']
```

`global.external_labels` không nằm dưới `scrape_configs` hay `remote_write`; nó là cấu hình **cấp Prometheus instance** và có thể dùng bởi **nhiều kênh giao tiếp bên ngoài**.

Sai phổ biến:

```yaml
# PHẢN VÍ DỤ — sai cấp cấu hình.
scrape_configs:
  - job_name: api
    external_labels:
      cluster: prod-eu
```

Không dùng mục này để gắn nhãn theo từng scrape job. Nếu muốn gắn `cluster` vào **local series của riêng một job**, dùng target labels/`relabel_configs` phù hợp.

### 2.2. Local query không nhất thiết có `cluster`/`replica`

Giả sử exporter không phát hai nhãn đó. Local Prometheus A có:

```promql
up{job="api"}
```

Kết quả local có thể là:

```text
up{job="api", instance="api-1.internal:8080"} 1
up{job="api", instance="api-2.internal:8080"} 1
```

**Không nhất thiết** là:

```text
up{cluster="prod-eu", replica="prom-a", job="api", instance="api-1.internal:8080"} 1
```

Trong khi ở **remote backend**, cùng series có thể mang thêm `cluster="prod-eu"` và `replica="prom-a"` sau external-label processing.

Hệ quả: một selector local:

```promql
up{cluster="prod-eu"}
```

có thể trả **empty vector** dù `global.external_labels.cluster` đúng. Để kiểm chứng nhãn external trên Prometheus **không thể chỉ dựa vào local PromQL**.

### 2.3. `sum by(cluster)` ở local không tự phân nhóm theo external label

Ví dụ:

```promql
sum by (cluster) (rate(http_requests_total[5m]))
```

Nếu tất cả series local **không có `cluster`**, phép tổng hợp sẽ gộp chúng thành một nhóm **không có nhãn cluster**, chứ không tự nhìn `global.external_labels` rồi gắn cluster cho output.

Muốn local PromQL phân nhóm thật theo cluster, phải đưa cluster vào **series local** từ đầu (target labels/instrumentation thích hợp), hoặc chọn chiến lược recorded metric/label transformation được thiết kế và test, tránh trùng identity sau aggregation.

### 2.4. Recording rules vẫn lưu series theo local label semantics

Ví dụ:

```yaml
groups:
  - name: api-rates
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
```

Recorded metric được lưu với nhãn từ **kết quả PromQL và rule labels** (nếu khai báo). `external_labels` không nhất thiết là nhãn local của recorded metric. Khi recorded series được remote write, external labels mới có thể được bổ sung trên đường gửi.

Nếu cần recorded metric tự mang `cluster` ở local, phải thiết kế local labels/rule `labels` rõ ràng. Đừng đưa `replica` vào recorded rule chỉ để “thêm external identity” khi backend đã có cơ chế HA dedup — sẽ dễ làm sai ngữ nghĩa.

### 2.5. Self-monitoring `/metrics` và API targets cũng không tự được gắn mọi external labels

Prometheus `/metrics` cung cấp metrics của tiến trình; một Prometheus khác scrape endpoint này cũng nhìn thấy scrape labels **theo cấu hình của observer**, không mặc nhiên nhận `external_labels` của server được quan sát.

`/api/v1/targets` mô tả discovered/active target labels; nó không phải API lấy output labels cuối cùng của remote write. Muốn debug external labels, kết hợp **effective configuration**, remote receiver query, Thanos sidecar metadata hoặc Alertmanager payload tùy đường đi.

### 2.6. Cùng một external-label set cho nhiều endpoints

Nếu:

```yaml
global:
  external_labels:
    cluster: prod-eu
    replica: prom-a

remote_write:
  - name: analytics
    url: https://analytics.example.invalid/api/v1/write
  - name: backup_remote
    url: https://backup.example.invalid/api/v1/write
```

thì cả hai destinations xuất phát từ **cùng global external-label set**, nhưng mỗi endpoint có thể có `write_relabel_configs` làm thay đổi nhãn hoặc lọc mẫu sau đó. `external_labels` không phải một cấu hình **riêng cho từng remote_write entry**.

**Nếu muốn thêm phân loại riêng cho một endpoint**, dùng `write_relabel_configs` của endpoint đó với cân nhắc identity/tenancy, thay vì thay global labels rồi vô tình ảnh hưởng federation/Alertmanager và endpoints khác.

## 3. Quy tắc ưu tiên: chỉ bổ sung nhãn **chưa tồn tại**

### 3.1. Không phải một lớp `override` toàn cục

Theo Prometheus configuration, khi giao tiếp với hệ thống ngoài, **external label chỉ được thêm khi time series chưa có nhãn cùng tên**. Nếu series đã có tên nhãn, giá trị hiện có được giữ và external label cùng tên không được áp lên series đó.

Ví dụ:

```yaml
global:
  external_labels:
    cluster: prod-eu
    environment: production
    replica: prom-a
```

| Sample labels local | External labels áp thêm | Nhãn quan sát ở đường remote |
|---|---|---|
| `{job="api",instance="a"}` | cluster, environment, replica | `cluster="prod-eu",environment="production",replica="prom-a"` |
| `{cluster="prod-eu",job="api"}` | environment, replica | Giữ cluster local prod-eu |
| `{cluster="staging",job="api"}` | environment, replica | **Giữ cluster local staging**, không đổi thành prod-eu |
| `{environment="test",job="api"}` | cluster, replica | **Giữ environment local test** |
| `{replica="source-x",job="api"}` | cluster, environment | **Giữ replica local source-x**, không đổi thành prom-a |

Quy tắc này rất quan trọng nếu **một exporter, federation hoặc job tự tạo** đã có label `cluster`, `replica` hoặc `environment` mang ý nghĩa khác. Việc đặt external labels đúng trong YAML **không tự chữa sai nhãn dữ liệu nguồn**.

### 3.2. Hai cách ngăn xung đột

**Cách A — dùng tên nhãn khác cho identity cấp Prometheus.** Ví dụ nguồn có `cluster` để chỉ Kubernetes app cluster nhưng external cần định danh hệ thống giám sát:

```yaml
global:
  external_labels:
    prometheus_cluster: monitoring-prod-eu
    prometheus_replica: prom-a
```

Tuy vậy, backend như Thanos hoặc Mimir có thể cấu hình nhận dạng replica theo **tên nhãn mong đợi**. Đổi tên nhãn phải đồng bộ receiver/query/sidecar config, không chọn tên lạ rồi kỳ vọng dedup tự phát hiện.

**Cách B — thống nhất contract nhãn với instrumentation/scrape.** Đảm bảo `cluster` trên sample thực sự có cùng ý nghĩa với `external_labels.cluster`; nếu cần đổi toàn bộ nguồn, thực hiện chỉnh ở bước scrape/relabel hoặc ở backend với kế hoạch migration.

### 3.3. Không dùng `honor_labels` để buộc external label ghi đè

Trong `scrape_configs`, `honor_labels` giải quyết **conflicts giữa labels của scraped data và server-side target labels** (như `job`, `instance`). Nó **không điều khiển** quy tắc ưu tiên của `global.external_labels`.

```yaml
scrape_configs:
  - job_name: federated-upstream
    honor_labels: true
    metrics_path: /federate
    # ...
```

Ngay cả khi `honor_labels: true` hoặc `false`, external labels vẫn chỉ được áp dụng khi series **chưa có cùng nhãn** tại thời điểm giao tiếp bên ngoài. Không sửa xung đột `cluster` bằng cách lật một boolean mà không đọc dữ liệu.

### 3.4. Vì sao `job` và `instance` thường không phải external labels?

`job`/`instance` là nhãn nhận diện **scrape target**. Nếu bạn đặt:

```yaml
global:
  external_labels:
    instance: prometheus-a
```

phần lớn samples đã có `instance` nên external label sẽ không thay chúng. Những samples local không có `instance` có thể được gắn `instance="prometheus-a"` trên đường external, tạo identity không đồng nhất. Để nhận diện replica, dùng một nhãn chuyên biệt như `replica` hoặc `prometheus_replica`.

### 3.5. “Nhãn rỗng” và “nhãn không tồn tại” cần kiểm thử

Trong mô hình labels của Prometheus, selector có thể xem nhãn giá trị rỗng tương đương nhãn không có trong một số phép match. Nhưng **thứ tự bổ sung external label và các label rewrites ở đường gửi** phải được kiểm chứng trên phiên bản/nguồn dữ liệu thật, đặc biệt nếu metric đã có một nhãn cùng tên với giá trị `""`.

**Cách bảo thủ:** không dùng nhãn identity rỗng. Không để `cluster: ""` hoặc `replica: ""` trong production. Chặn cấu hình thiếu environment variables trước rollout, thay vì dựa vào hành vi khi nhãn rỗng để quyết định HA dedup.

## 4. `external_labels` khác những lớp relabeling nào?

### 4.1. Bảng phân biệt theo thời điểm

| Cơ chế | Nơi khai báo | Đối tượng | Khi nào diễn ra? | Tác động đến local TSDB? |
|---|---|---|---|---|
| `relabel_configs` | `scrape_configs` | Targets | Trước scrape | Có, thay targets/labels gắn vào samples |
| `metric_relabel_configs` | `scrape_configs` | Scraped samples | Trước ingestion | Có, thay/bỏ samples trước local write |
| `global.external_labels` | `global` | Outgoing time series/alerts | Boundary ra hệ thống ngoài | Không tự sửa local TSDB |
| `write_relabel_configs` | Từng `remote_write` | Outgoing remote samples | **Sau external labels** | Không sửa local; per-endpoint |
| `alert_relabel_configs` | `alerting` | Outgoing alerts | **Sau external labels** | Không sửa local metrics |
| Recording rule `labels` | `groups[].rules[]` | Recorded metric samples | Trước lưu recorded series | **Có**, ghi series theo labels rule |
| Alerting rule `labels` | `groups[].rules[]` | Alert instances | Khi evaluate alert | Thay labels của alert instance; ảnh hưởng route/dedup |

Từ bảng này: “cần có `cluster` trong dashboard local” là **một yêu cầu khác** với “cần có `cluster` khi ship dữ liệu tới Thanos”.

### 4.2. Ví dụ dùng `relabel_configs` tạo local `cluster`

```yaml
scrape_configs:
  - job_name: api
    static_configs:
      - targets: ['api-1.internal:8080']
    relabel_configs:
      - target_label: cluster
        replacement: prod-eu

global:
  external_labels:
    cluster: prod-eu
    replica: prom-a
```

Với static target này, `cluster` được thêm **trước scrape** vào bộ labels target, nên local metric có thể mang `cluster="prod-eu"`. Khi remote write, external label cluster cùng tên không ghi đè; `replica` còn thiếu sẽ được thêm.

**Cảnh báo:** nếu có hàng trăm jobs, một `relabel_configs` ở **một job** không biến cluster thành local label của mọi jobs. Điều này hợp lệ nếu bạn muốn chỉ một số nguồn, nhưng cần thống nhất khi làm global PromQL.

### 4.3. Ví dụ `write_relabel_configs` lọc theo external cluster

```yaml
global:
  external_labels:
    cluster: prod-eu
    replica: prom-a

remote_write:
  - name: prod_metrics
    url: https://remote.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [cluster]
        regex: prod-eu
```

`write_relabel_configs` chạy **sau external labels**, nên rule trên có thể nhìn thấy `cluster="prod-eu"` ngay cả khi local TSDB không có nhãn cluster. Nếu local series đã có `cluster="staging"`, sample đó bị **lọc khỏi remote** vì external label không ghi đè.

**Không dùng bộ lọc này như ranh giới bảo mật tenant duy nhất.** Giá trị nhãn có thể tới từ instrumentation hoặc target relabeling; receiver vẫn phải xác thực/authorize.

### 4.4. Bỏ một nhãn ở sender không làm phép tổng hợp

Phản ví dụ:

```yaml
remote_write:
  - url: https://remote.example.invalid/api/v1/write
    write_relabel_configs:
      - action: labeldrop
        regex: replica
```

Hai Prometheus A/B gửi cùng logical series:

```text
{cluster="prod-eu",replica="a",job="api",instance="api-1"} 1000
{cluster="prod-eu",replica="b",job="api",instance="api-1"} 1003
```

Nếu bỏ `replica` ở **sender** của cả hai, receiver có thể nhận hai writers vào **cùng một time-series identity**, gây duplicate/out-of-order hoặc mất khả năng phân biệt hai nguồn. Điều này không phải dedup. Đúng hơn là **giữ nhãn replica ở ingestion** và cho query/ingestion backend đã được thiết kế HA xử lý.

### 4.5. Quy tắc xem conflict theo từng lớp

```text
Scraped metric labels      → exporter / target honor_labels
Target relabeling          → relabel_configs
Sample relabeling          → metric_relabel_configs
Local TSDB                 → labels tồn tại thật
External boundary          → external_labels chỉ bổ sung nhãn còn thiếu
Remote destination branch  → write_relabel_configs có thể đổi/bỏ nhãn sau đó
Backend ingestion          → receiver labels, HA-dedup, tenant/auth policies
Backend query              → query dedup + selectors + aggregation
```

Khi một nhãn không giống kỳ vọng ở backend, cần kiểm tra **cả chuỗi**, không chỉ một dòng `global.external_labels`.

## 5. Thiết kế bộ nhãn `cluster`, `replica`, `environment`, `region`

### 5.1. Ba câu hỏi phân loại nhãn

- **Cùng logical targets, hai processes?** → Khác `replica`, còn các nhãn như `cluster`, `environment`, `region` phải ổn định và tương thích cho nhóm HA.
- **Hai clusters thực sự khác nhau?** → Khác `cluster` (hoặc nhãn nguồn thích hợp) để không bị nhầm là hai replicas của cùng một tập dữ liệu.
- **Một cluster được chia thành nhiều shards scrape disjoint?** → Mỗi shard cần một identity phân biệt (như `prometheus_shard`); chúng **không phải** các replicas tương đương để dedup.

Ví dụ:

| Prometheus | Logical cluster | Replica | Shard | Quan hệ |
|---|---|---|---|---|
| A | prod-eu | a | 0 | HA với B trong shard 0 |
| B | prod-eu | b | 0 | HA với A trong shard 0 |
| C | prod-eu | a | 1 | Shard khác, targets khác A/B |
| D | prod-eu | b | 1 | HA với C trong shard 1 |
| E | prod-us | a | 0 | Cluster khác, không dedup với A |
| F | staging-eu | a | 0 | Môi trường khác, không dedup với A |

### 5.2. Cấu hình A/B theo mẫu

**Replica A:**

```yaml
global:
  external_labels:
    environment: production
    region: eu-west
    cluster: prod-eu
    prometheus_shard: "0"
    replica: prom-a
```

**Replica B:**

```yaml
global:
  external_labels:
    environment: production
    region: eu-west
    cluster: prod-eu
    prometheus_shard: "0"
    replica: prom-b
```

Những nhãn **không phải replica** cần cùng giá trị trong cùng HA group. Backend query phải được cấu hình **replica-label đúng tên**; `replica` chỉ là một convention, không có phép thuật tự động trong mọi remote store.

### 5.3. Không nhầm “hai bản sao” với “hai shards”

Hai Prometheus scrape **tập targets không chồng nhau** là **sharding**. Nếu gắn cho chúng cùng `cluster` và chỉ khác `replica` nhưng không có nhãn shard định danh, query layer có thể đánh giá chúng như HA replicas và **loại sai dữ liệu**.

Hai Prometheus HA thường scrape **cùng logical targets**; snapshots tại mỗi replica có thể khác thời điểm và mất mẫu thoáng qua, nhưng chúng là hai nguồn thay thế cho cùng bộ series.

### 5.4. Một bộ nhãn tối thiểu và một bộ nhãn mở rộng

| Mức | Nhãn gợi ý | Khi nào đủ? |
|---|---|---|
| Tối thiểu | `cluster`, `replica` | Chỉ một environment/region rõ ràng trong backend; backend hiểu `replica`. |
| Nhiều môi trường | `environment`, `cluster`, `replica` | Có prod/staging, cluster name có thể trùng môi trường. |
| Đa vùng | `environment`, `region`, `cluster`, `replica` | Cần phân biệt failure domains và nhiều clusters. |
| Sharding + HA | Thêm `prometheus_shard` | Mỗi shard scrape partition khác; replicas của cùng shard chia sẻ shard ID. |
| Multi-tenant | Có thể thêm `tenant` theo data contract | Cần **backend authorization riêng**, không chỉ một label. |

**Thiết kế theo identity thực** thay vì nhồi mọi metadata: quá nhiều labels làm config phức tạp, tăng số label combinations ở remote và khiến backend mapping/dedup khó review hơn.

### 5.5. Đặt tên phải ổn định và có một chủ sở hữu

Nên dùng:

- `cluster`: mã **logic** của cụm quan sát, ổn định qua restart.
- `replica`: mã **instance/replica slot** phân biệt các HA members, không dùng giá trị ngẫu nhiên đổi sau mỗi Pod recreation nếu muốn identity ổn định.
- `region`: vùng triển khai có ý nghĩa cho phân tách dữ liệu/query.
- `environment`: production/staging/lab theo chính sách tổ chức.
- `prometheus_shard`: phần tập targets do instance chịu trách nhiệm.

Tránh dùng `pod_uid` làm replica nếu nó thay đổi mỗi lần deploy, trừ khi backend đã thiết kế đặc biệt để xử lý churn; thay đổi identity liên tục khiến remote tạo thêm series và HA dedup có thể khó theo dõi.

### 5.6. Khác biệt giữa instance identity và target identity

`instance="api-1:8080"` là **target**, `replica="prom-a"` là **Prometheus collector**. Không đặt `replica` bằng target hostname hay dùng `instance` để thay thế HA label.

Với một cluster có 100 targets, replica prom-a thu 100 series `up` (mỗi target một series), replica prom-b cũng thu 100. Bộ nhãn `replica` cho phép backend biết 100 cặp tương ứng, không phải chỉ 1 sample “toàn bộ Prometheus”.

## 6. HA Prometheus: external labels là điều kiện cho dedup, **không phải** dedup

### 6.1. Kiến trúc hai Prometheus độc lập

```mermaid
flowchart LR
  T["100 targets của prod-eu"] --> A["Prometheus A"]
  T --> B["Prometheus B"]
  A --> DA[("TSDB A độc lập")]
  B --> DB[("TSDB B độc lập")]
  A -->|cluster=prod-eu; replica=a| R["Remote ingest / global query"]
  B -->|cluster=prod-eu; replica=b| R
  R --> Q["HA dedup đúng theo backend"]
  Q --> G["Grafana / dashboards / SLO"]
```

Cặp này là HA ở lớp **thu thập**: nếu A không scrape được, B vẫn có thể scrape, với điều kiện chúng nằm trên failure domains đủ độc lập. **TSDB A và B không dùng chung data directory**. Các values/timestamps có thể khác nhau do scrape không đồng bộ.

### 6.2. Nếu không dedup, `sum` có thể nhân đôi traffic

Trong một cửa sổ 5 phút, remote backend có:

```text
rate(http_requests_total{cluster="prod-eu",replica="a",job="api"}[5m]) ≈ 100/s
rate(http_requests_total{cluster="prod-eu",replica="b",job="api"}[5m]) ≈ 100/s
```

Query:

```promql
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
```

nếu chạy **trực tiếp trên hai raw streams chưa dedup**, có thể ra ~200/s dù traffic thật chỉ ~100/s.

### 6.3. `sum without(replica)` không phải giải pháp

```promql
sum without (replica) (
  rate(http_requests_total[5m])
)
```

Lệnh này bỏ label replica khỏi **output nhóm** nhưng vẫn **cộng cả hai** rates, nên vẫn double count. Nó là phép **aggregation**, không phải thuật toán HA dedup.

`avg without(replica)` hoặc `max without(replica)` đôi khi cho con số gần đúng trong những trường hợp đơn giản, nhưng chúng **không** tương đương HA dedup đáng tin cậy: replicas có thể bị missing, không đồng bộ timestamps, có resets, gaps, histogram buckets/labels khác. Hãy dùng cơ chế **dedup thực sự của backend/query layer**.

### 6.4. Dedup đúng đòi hỏi “replica label” được khai cho query layer

Trong Thanos, Querier có tùy chọn khai báo replica label, ví dụ:

```bash
# Ví dụ cú pháp cấu hình Thanos Querier; StoreAPI targets cần được thiết lập riêng.
thanos query \
  --query.replica-label=replica \
  --endpoint=thanos-sidecar-a.internal:10901 \
  --endpoint=thanos-sidecar-b.internal:10901
```

Thanos query layer có thể xem `replica` là nhãn **được phép bỏ khi gộp hai nguồn HA**; các nhãn còn lại, ví dụ `cluster`/`prometheus_shard`, xác định nhóm. Tùy phiên bản, cách kết nối StoreAPI, flags và behavior dedup có thể khác; cần đọc **Thanos Query docs của phiên bản triển khai**, không copy một dòng flag để coi toàn hệ thống đã HA.

Các backend remote write khác có thể dedup **lúc ingest** hoặc **lúc query**, với cấu hình tenant/replica khác; `global.external_labels` không tự buộc chúng dedup.

### 6.5. Ví dụ một query sai và đúng về ý định

**Sai:**

```promql
sum(rate(http_requests_total{cluster="prod-eu"}[5m]))
```

chạy trên source chứa **hai raw streams** A/B chưa dedup.

**Đúng theo kiến trúc:** cấu hình HA dedup trong backend/query, sau đó chạy cùng ý tưởng query trên **datasource đã dedup**:

```promql
sum(
  rate(http_requests_total{cluster="prod-eu"}[5m])
)
```

Lệnh PromQL nhìn giống nhau; **khác biệt nằm ở nguồn dữ liệu query đã được xử lý HA hay chưa**. Cần ghi rõ datasource Grafana nào là raw vs deduplicated.

### 6.6. Vì sao nhãn shard không được coi là replica label?

Một hệ thống chia 100 targets:

```text
Shard 0 → targets 1–50
Shard 1 → targets 51–100
```

Hai shards **không thu thập cùng data**. Nếu cấu hình query dedup `prometheus_shard` như replica label, backend có thể bỏ một phần dữ liệu vì tưởng hai shards tương đương. `replica` mới là nhãn thường dùng cho **hai nguồn thay thế của cùng shard**.

Đúng:

```text
HA group 0: cluster=prod-eu, shard=0, replica=a/b  → targets 1–50
HA group 1: cluster=prod-eu, shard=1, replica=a/b  → targets 51–100
```

### 6.7. Khác cluster nhưng cùng `replica=a` là bình thường

`prod-eu/replica=a` và `prod-us/replica=a` là **hai nhóm khác nhau** vì cluster khác. Không cần `replica` globally unique trên mọi cụm nếu bộ nhãn identity ngoài replica đủ phân biệt.

Tuy nhiên, nếu cả hai clusters cùng phát series có cùng `job`/`instance` và **cùng external cluster do lỗi cấu hình**, backend có thể coi nhầm chúng là HA equivalents và dedup/gộp không đúng. Đây là lý do chọn nhãn cluster như một **contract quản trị**, không phải giá trị trang trí.

### 6.8. HA giúp availability, không tự bảo đảm data completeness

Khi A/B cùng scrape một target, có thể:

- Cả hai scrape thành công nhưng timestamps lệch vài giây.
- A bị lỗi một số scrape, B có thể có samples thay thế.
- Cả A và B cùng mất target hoặc cùng gặp lỗi relabeling → cùng thiếu metric.
- Cả hai cùng phụ thuộc một route/network đến receiver → cùng remote-write lag.
- Một replica down nhưng backend query vẫn hoạt động nhờ replica kia.

Do đó phải đo **thời gian/query completeness** và giả lập một replica lỗi, không chỉ đếm `replicas=2` trong Kubernetes.

## 7. Thanos: external labels còn là **metadata của blocks**

### 7.1. Sidecar truyền ngữ cảnh của Prometheus

Trong mô hình Thanos sidecar:

```mermaid
flowchart LR
  A["Prometheus A: TSDB A"] --> S["Thanos Sidecar A"]
  S --> O[("Object storage blocks")]
  S --> Q["Thanos Querier / StoreAPI"]
  O --> G["Store Gateway"]
  G --> Q
  Q --> R["Thanos Query HTTP / Grafana"]
```

Theo tài liệu Thanos, sidecar nhận **external labels** của Prometheus và dùng để định danh nguồn, đồng thời khi upload blocks có thể ghi chúng vào `meta.json` phần `thanos.labels`. Dữ liệu raw local Prometheus không nhất thiết phải có các nhãn đó trên từng time series.

### 7.2. External labels ở tầng block metadata để làm gì?

Thanos có thể dùng chúng để:

- Nhận diện **producer/owner** của block.
- Group blocks cùng nguồn, phục vụ compaction hợp lệ.
- Phân biệt cluster/region/shard khi query toàn hệ thống.
- Nhận biết những **replication labels** được phép xử lý HA dedup.
- Hỗ trợ lọc Store APIs và chia phạm vi truy vấn khi cluster lớn.

Nếu `cluster` bị đổi tùy tiện giữa các lần restart, lịch sử blocks trước/sau có thể nằm ở **những identity groups khác nhau**; tính nhất quán của query/retention/compaction trở nên khó kiểm soát.

### 7.3. Thanos yêu cầu nhãn nhận diện đủ unique

Tài liệu Thanos sidecar nhấn mạnh external labels cần có **định danh duy nhất cho một nguồn Prometheus trong toàn hệ thống Thanos**. Với A/B cùng cluster, dùng nhãn `replica` khác nhau để đảm bảo A/B không có cùng bộ external labels.

```text
Thanos sidecar A: {cluster="prod-eu", replica="a"}
Thanos sidecar B: {cluster="prod-eu", replica="b"}
Thanos sidecar C: {cluster="prod-us", replica="a"}
```

Hai key-value pairs A/B khác nhau; C khác cluster. Nếu một shard khác cũng đặt `cluster=prod-eu,replica=a`, cần bổ sung `shard` hoặc nhãn khác để tránh collision.

### 7.4. Cấu hình giản lược của Prometheus + sidecar

```yaml
# prometheus-a.yml
global:
  external_labels:
    cluster: prod-eu
    replica: prom-a
    prometheus_shard: "0"

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ['localhost:9090']
```

Thanos sidecar thường được cấu hình với URL Prometheus và TSDB path cùng nguồn:

```bash
# Minh họa — cần bổ sung auth/TLS, StoreAPI endpoint và object store config phù hợp.
thanos sidecar \
  --prometheus.url=http://localhost:9090 \
  --tsdb.path=/var/lib/prometheus \
  --objstore.config-file=/etc/thanos/bucket.yml
```

Đây **không phải manifest production đầy đủ**. Khi upload blocks, Thanos có những yêu cầu về block durations/compaction, retention, bucket credentials và tương thích phiên bản riêng. Không chạy sidecar chỉ dựa vào vài flags trên và cho rằng data retention đã được bảo vệ.

### 7.5. Sidecar không biến TSDB thành shared-disk HA

Hai Prometheus phải có **local TSDB paths riêng**; sidecar đọc metadata/blocks từ Prometheus mà nó đi kèm qua cơ chế hỗ trợ. Không mount cùng một TSDB path cho A/B để “tiết kiệm volume”. `external_labels` cũng không cấp phép multi-writer.

### 7.6. Tránh đánh đồng `external_labels` của Prometheus và labels do Thanos Receive tạo

Nếu có Thanos Receive, receiver cũng có thể thêm labels của **chính receiver** (ví dụ `receive_replica`) trong metadata để phân biệt receive instances. Đây không phải `replica` của Prometheus scraper.

Đặt tên namespace labels khác nhau cho **scraper replicas** và **receiver replicas** để tránh xung đột identity/HA grouping. Điều đó còn giúp debug khi query ra nhiều streams không mong đợi.

### 7.7. Các bẫy phổ biến với Thanos

| Lỗi | Hậu quả |
|---|---|
| Hai sidecars công bố **cùng toàn bộ external label set** | Không phân biệt được hai nguồn blocks/StoreAPIs. |
| Quên `replica` trên HA sidecar B | Query layer khó xác định HA cặp đúng. |
| Đưa `shard` vào danh sách dedup replica labels | Nguy cơ loại nhầm dữ liệu của shard khác. |
| Đổi `cluster` khi đổi node nhưng logical cluster vẫn cũ | Split identity, query/metadata bị phân mảnh. |
| Đặt `replica` bằng Pod UID thay đổi mỗi rollout | Churn và khó theo dõi HA groups. |
| Local exporter đã có `cluster` mâu thuẫn | Outgoing series khác identity Thanos meta/receiver kỳ vọng. |
| `sum` trên raw A/B, chưa bật/query dedup | Double count. |

**Kết luận:** external labels là **khóa định danh**, nhưng **Thanos/remote backend phải được cấu hình cụ thể** để hiểu khóa nào dùng dedup, khóa nào dùng phân vùng dữ liệu.

## 8. Alertmanager: khi nào phải bỏ `replica` trên đường alert?

### 8.1. Hai Prometheus HA cùng evaluate alert

Hai Prometheus A/B cùng rule:

```yaml
groups:
  - name: api-alerts
    rules:
      - alert: ApiHighErrorRate
        expr: |
          (
            sum by (job) (rate(http_requests_total{status=~"5.."}[5m]))
            /
            sum by (job) (rate(http_requests_total[5m]))
          ) > 0.05
        for: 5m
        labels:
          severity: page
        annotations:
          summary: 'API error ratio > 5% for job {{ $labels.job }}'
```

Lưu ý: `$labels` là nhãn của **alert instance** lấy từ biểu thức; `$externalLabels` dùng khi cần đọc rõ nhãn global của Prometheus trong template.

Với external labels:

```yaml
# Prometheus A
global:
  external_labels:
    cluster: prod-eu
    replica: a

# Prometheus B
# external_labels: cluster=prod-eu, replica=b
```

Khi gửi alert ra Alertmanager, external labels được bổ sung. Nếu alert A mang `replica=a` và B mang `replica=b`, **alert label sets khác nhau**, nên Alertmanager có thể xem là hai alert instances khác nhau; dedup notification/grouping không nhất thiết hoạt động như mong đợi.

### 8.2. `alert_relabel_configs` được chạy **sau external labels**

Theo Prometheus config docs:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - static_configs:
        - targets: ['alertmanager.internal:9093']
```

Rule này **chỉ áp dụng cho alerts trên đường gửi Alertmanager**, không đổi time series remote-write và không xóa replica trong TSDB.

Khi hai HA replicas gửi cùng alert:

```text
Trước alert_relabel:
  A: {alertname="ApiHighErrorRate",job="api",cluster="prod-eu",replica="a",severity="page"}
  B: {alertname="ApiHighErrorRate",job="api",cluster="prod-eu",replica="b",severity="page"}

Sau alert_relabel:
  A: {alertname="ApiHighErrorRate",job="api",cluster="prod-eu",severity="page"}
  B: {alertname="ApiHighErrorRate",job="api",cluster="prod-eu",severity="page"}
```

Nếu mọi labels còn lại tương ứng và cùng Alertmanager cluster/route, chúng có thể được xử lý như **cùng alert identity** cho notification dedup.

### 8.3. Bỏ `replica` trên **alerts** có thể đúng, nhưng trên **metrics** có thể sai

| Đường dữ liệu | Muốn gì? | Quy tắc thường dùng |
|---|---|---|
| Remote write metrics HA | Receiver/query biết mỗi replica gửi samples nào | **Giữ `replica`**, cấu hình dedup tại backend. |
| Thanos sidecar block metadata | Biết blocks thuộc replica nào | **Giữ `replica`** trong external identity. |
| Alert gửi Alertmanager | Hai replicas phát cùng alert **không tạo thông báo lặp** | Có thể **`alert_relabel_configs: labeldrop replica`**. |
| Local query/recording | Query đúng theo labels hiện trong local series | Không giả định external `replica` hiện diện. |

Lấy một recipe “drop replica” rồi dán vào sai nơi (remote write thay vì alert relabel) có thể phá identity.

### 8.4. Cảnh báo cần phân biệt cluster

Không làm:

```yaml
# PHẢN VÍ DỤ nếu Alertmanager cần phân biệt prod-eu và prod-us.
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: 'cluster|replica'
```

Khi đó alert có cùng `alertname`/`job` ở prod-eu và prod-us có thể thành **cùng identity** nếu không còn nhãn phân biệt. Nên chỉ loại nhãn replica khi hai sources thật sự là **HA của cùng logical alert**, giữ `cluster`/`environment` và các nhãn phân vùng quan trọng.

### 8.5. Alert rule `labels` và `external_labels` khác nhau

Một alert rule có thể tự đặt:

```yaml
labels:
  severity: critical
  team: platform
```

Đây là **nhãn của alert instance**. External labels được bổ sung trên đường gửi Alertmanager khi chưa có tên tương ứng. Nếu alert rule đã đặt `replica` với ý nghĩa khác, external `replica` có thể không được thêm. Để tránh đó, đừng dùng tên nhãn external identity cho nội dung alert rule khác ngữ nghĩa.

Trong template alerting, Prometheus cũng hỗ trợ biến `$externalLabels` để lấy external labels rõ ràng khi soạn annotation, nhưng **bản thân template không thay đổi identity của alert**:

```yaml
annotations:
  summary: 'High errors in {{ $externalLabels.cluster }} / {{ $labels.job }}'
```

### 8.6. Alertmanager grouping chưa chắc bằng dedup

Alertmanager có **group_by**, grouping, inhibition, routing và notification dedup. Nếu hai alert instances khác label `replica`, chúng có thể vẫn ở **cùng notification group** nhưng là **hai alerts** trong group. Không đồng nhất “chỉ một message” với “chỉ một alert identity”.

Khi test, phải xem:

- Alert labels trước và sau `alert_relabel_configs`.
- Alertmanager API/UI nhận bao nhiêu alert instances.
- Cách `group_by` và route hoạt động.
- Nếu chỉ một Prometheus thực sự firing còn replica kia chưa đạt `for` vì scrape timing khác, không cố ép hai alert states luôn đồng bộ.

### 8.7. Hai hướng HA không giống nhau

**Metrics HA**: cần biết replicas để query layer chọn sample hợp lệ và không double-count.

**Alerting HA**: cùng một alert phát từ nhiều evaluators có thể cần một **label identity ổn định** để dedup notification. Hai đường dữ liệu nên có **quy tắc replica label khác nhau tại đúng stage**.

## 9. Federation: `external_labels` đi ra, `honor_labels` đi vào

### 9.1. Mục đích của federation

Federation cho phép một Prometheus **cấp trên** lấy những series được chọn từ một hoặc nhiều Prometheus **cấp dưới** qua endpoint `/federate`. Đây là một cách tổng hợp/hierarchical monitoring; nó không tự cung cấp HA dedup như Thanos Query.

```mermaid
flowchart TD
  A["Prometheus A prod-eu"] -->|/federate| F["Prometheus global"]
  B["Prometheus B prod-us"] -->|/federate| F
  F --> G["Global PromQL"]
```

Các Prometheus nguồn có thể gắn nhãn `cluster` để phân biệt data khi xuất ra đường federation. Prometheus ở cấp trên cần tránh vô tình thay/đè các nhãn nguồn đã cung cấp.

### 9.2. Scrape `/federate` theo tài liệu chính thức

Ví dụ cấu hình ở **Prometheus cấp trên**:

```yaml
scrape_configs:
  - job_name: federate
    scrape_interval: 30s
    honor_labels: true
    metrics_path: /federate
    params:
      'match[]':
        - '{job="api"}'
        - '{__name__=~"job:.*"}'
    static_configs:
      - targets:
          - prometheus-eu.internal:9090
          - prometheus-us.internal:9090
```

`honor_labels: true` giúp giữ các labels do **source federation endpoint** phát thay vì bị target labels của Prometheus cấp trên ghi đè khi tên xung đột. Nhưng:

- Nó **không** bật HA dedup tự động.
- Nó **không** buộc `external_labels` phía cấp trên ghi đè nhãn nguồn.
- Nó **không** tạo một identity mới cho mọi source nếu các Prometheus nguồn đều dùng external labels giống nhau.

### 9.3. Phải phân biệt labels của federation source và collector

Giả sử `prometheus-eu` trả:

```text
up{job="api",instance="api-1",cluster="prod-eu"} 1
```

Prometheus global có thể lưu series với `cluster="prod-eu"` do nhận từ federation. Nếu chính nó cũng khai:

```yaml
global:
  external_labels:
    cluster: monitoring-global
```

khi nó **remote write series đã có `cluster="prod-eu"`**, giá trị source được giữ vì external label cùng tên **không override**. Nếu federation source **không** có cluster, có thể ở đường external của Prometheus global được thêm `monitoring-global`.

Điều này có thể làm bộ nhãn cuối **không đồng nhất**. Tạo một **naming contract** rõ ràng: `source_cluster` vs `monitoring_cluster` hoặc đảm bảo metadata upstream được phát đầy đủ.

### 9.4. Federation không nên dùng để trộn nhầm hai HA replicas

Nếu một Prometheus global scrape trực tiếp `/federate` từ cả A và B cùng logical cluster, rồi lưu cả hai streams mà **không còn nhãn replica**, có thể sinh duplicates/collisions hoặc nhân đôi kết quả. Federation chỉ lấy data, **không tự thực hiện Thanos-like dedup**.

Để có high availability với nhiều sources, cần kiến trúc quan sát phù hợp (HA query layer/remote backend hoặc logic federate chọn nguồn có chủ đích), cùng danh tính cluster/replica được bảo toàn.

### 9.5. Dùng federation cho global aggregates có điều kiện

Một lựa chọn để giảm số samples trên Prometheus cấp trên là chỉ federate **recording rules đã tổng hợp** từ các Prometheus nguồn. Tuy nhiên phải giữ nhãn cluster/source quan trọng, tránh trường hợp hai nguồn có recorded metric name và labels trùng.

`global.external_labels` giúp identity khi xuất data, nhưng việc **quyết định metric nào được federate** là do `match[]` selectors và cấu hình scrape phía cấp trên.

## 10. Remote read và external-label matching

### 10.1. Remote read không có cùng semantics đơn giản với remote write

Prometheus hỗ trợ `remote_read` để local query engine có thể truy vấn samples từ remote server thông qua API tương ứng. Theo [Remote Read API](https://prometheus.io/docs/prometheus/latest/querying/remote_read_api/), external labels còn ảnh hưởng tới **request selectors** và **response labels**:

- Một Prometheus **exposing remote read** có thể gắn external labels vào series trả về tại thời điểm response; chúng **không lưu trong local TSDB**.
- Một Prometheus **querying remote read** có thể thêm external labels của chính nó vào equality matchers, rồi bỏ chúng khỏi response theo ngữ nghĩa API.
- Nếu external labels hai phía không tương thích, query có thể **không ra dữ liệu** dù remote backend có samples.

Những chi tiết này khác với mệnh đề “external labels chỉ xuất hiện trong remote write”. Phạm vi chính thức còn gồm **remote read và federation/alerts**, nhưng cách áp dụng ở từng hướng khác nhau.

### 10.2. `filter_external_labels` ở `remote_read`

Ví dụ:

```yaml
remote_read:
  - url: https://read.example.invalid/api/v1/read
    filter_external_labels: true
```

Tài liệu config hiện hành mô tả `filter_external_labels` mặc định **true**: sử dụng external labels như selectors khi gửi remote read request. Nếu sai cluster label ở phía querying Prometheus, request có thể lọc hết dữ liệu từ remote backend.

**Không khuyến nghị** sửa thành `false` ngay trong production chỉ để “làm query có data” mà chưa đánh giá multi-cluster separation/tenant isolation. Cần xác định chính xác labels expected ở receiver và truy vấn.

### 10.3. Ví dụ mismatch

```text
Prometheus query side external_labels:
    cluster = prod-eu

Remote store only has:
    cluster = prod-us

Remote read request có lọc equality cluster=prod-eu
    → có thể trả empty result.
```

Vì vậy một remote read query rỗng không tự kết luận “đã mất raw samples”. Kiểm tra effective external labels của querying Prometheus, filter setting và nhãn thực ở remote.

### 10.4. Giới hạn an toàn

Remote Read API không phải mọi nhà cung cấp đều hỗ trợ như nhau; thông số/query backend có thể đổi theo phiên bản. Đừng áp một recipe của remote write hoặc Thanos sidecar cho remote read khi chưa xác minh hỗ trợ và desired semantics.

## 11. Biến môi trường, Kubernetes và tính ổn định của `replica`

### 11.1. Nhãn `replica` nên là identity ổn định của một slot HA

Khi chạy Kubernetes StatefulSet hai replicas, Pod names có thể là:

```text
prometheus-main-0
prometheus-main-1
```

Các tên này thường giữ ổn định theo ordinal khi Pod được recreate. Có thể dùng Pod name làm `replica` nếu phù hợp với contract query/remote. Tránh dùng `POD_UID`/ngẫu nhiên mỗi restart làm label nếu không có kế hoạch quản lý churn.

### 11.2. Prometheus config có hỗ trợ tham chiếu environment variables

Trong tài liệu Prometheus configuration mới, `external_labels` có thể tham chiếu các environment variables dạng `$VAR` hoặc `${VAR}`; biến chưa định nghĩa có thể được thay bằng chuỗi rỗng, và ký tự `$` literal có thể escape bằng `$$`.

Ví dụ:

```yaml
global:
  external_labels:
    cluster: ${CLUSTER_NAME}
    replica: ${POD_NAME}
    environment: ${ENVIRONMENT}
```

**Không đồng nghĩa** file YAML luôn được Helm/envsubst render trước. Cần phân biệt:

- Biến môi trường do **Prometheus config parser** hỗ trợ khi load đúng version.
- Template Helm/Operator có thể sinh cấu hình cuối theo cách khác.
- Một số loại cấu hình/flags **không** hỗ trợ substitution như external_labels; đừng suy rộng.

### 11.3. Ví dụ Pod env từ Downward API

Một phần cấu hình Pod minh họa:

```yaml
containers:
  - name: prometheus
    image: prom/prometheus:<validated-version>
    env:
      - name: POD_NAME
        valueFrom:
          fieldRef:
            fieldPath: metadata.name
      - name: CLUSTER_NAME
        value: prod-eu
      - name: ENVIRONMENT
        value: production
    args:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
```

Đoạn này **không phải manifest Kubernetes đầy đủ**; cần Deployment/StatefulSet, RBAC, headless service, PVC riêng, container resources và cấu hình scrape theo mô hình triển khai.

Kết hợp với `prometheus.yml` ở mục 11.2, replica của Pod 0/1 có thể được thay theo environment tương ứng.

### 11.4. Biến chưa được khai báo: một failure mode nghiêm trọng

Nếu config có:

```yaml
global:
  external_labels:
    cluster: ${CLUSTER_NAME}
    replica: ${POD_NAME}
```

nhưng `POD_NAME` không có trong environment, `replica` có nguy cơ thành chuỗi rỗng theo semantics substitution được document. Nếu cả hai replicas đều thành cùng identity (hoặc thiếu nhãn hiệu lực), Thanos/remote backend có thể không nhận biết chúng là hai nguồn khác nhau.

**Preflight cần chặn lỗi này**, ví dụ:

1. Xác minh environment variables tồn tại trong container.
2. Mở effective config `/api/v1/status/config` (đường quản trị được ủy quyền).
3. Kiểm tra labels hiện ra ở receiver/Thanos StoreAPI, không chỉ nhìn template.
4. Có alert hoặc deployment guard khi cluster/replica rỗng/trùng.

### 11.5. Helm/Operator thường có lớp điều phối riêng

Với Prometheus Operator, cấu hình có thể xuất phát từ custom resources, Helm chart values và template/controller. Tên fields/CRD thay đổi theo phiên bản chart/operator, nên không tự khai một field `externalLabels` tùy ý mà kỳ vọng mọi chart nhận.

Hãy:

- Kiểm tra **values/CRD schema của phiên bản đang dùng**.
- Kiểm tra config được render và nạp vào Prometheus thật.
- So A/B có **cùng cluster, khác replica**, không phải cả hai cùng lấy một giá trị default.
- Không đặt nhãn replica theo service name chung mà hai Pods dùng giống nhau.

### 11.6. Không để Pod relocation làm nhảy cluster

`region`/`cluster` nên phản ánh **nguồn metrics có ý nghĩa**, không phải địa chỉ node ngẫu nhiên. Khi Pod được reschedule sang node khác nhưng vẫn scrape cùng logical prod-eu cluster, đổi `cluster` theo node có thể làm remote tạo **một identity series mới** và phá logic HA grouping.

Tuy nhiên nếu thực sự di chuyển Prometheus sang **region hoặc cluster khác** với tập targets khác, identity phải phản ánh nguồn mới. Không đóng băng nhãn khi hệ thống thực tế đã đổi phạm vi.

### 11.7. Các biến có giá trị rỗng phải được xử lý trước rollout

Không dùng `replica: ""` hoặc `cluster: ""` làm giá trị mặc định production. Khi cài đặt nhiều replicas, lỗi biến môi trường thường chỉ hiện ra ở backend dedup/Thanos block metadata hoặc alert routing — **quá muộn** nếu không có config validation.

Quy trình release nên có lệnh kiểm tra config trong CI/k8s preflight và một phép xác minh có hai bộ labels external khác nhau trước khi bật query HA.

## 12. Vòng đời thay đổi nhãn: vì sao phải làm migration plan?

### 12.1. Remote series identity là tập hợp đầy đủ labels

Trong Prometheus data model, một time series được xác định bởi **metric name và toàn bộ label set**. Nếu một label trong remote output thay đổi:

```text
TRƯỚC:
  http_requests_total{cluster="prod-eu",replica="a",job="api"} ...

SAU:
  http_requests_total{cluster="production-eu",replica="a",job="api"} ...
```

thì ở remote backend đây có thể là **hai identities khác nhau** với khoảng thời gian lịch sử riêng. Đổi nhãn không “rename” dữ liệu cũ trong TSDB/object store.

### 12.2. Thay tên cluster sẽ ảnh hưởng những gì?

| Thành phần | Hệ quả có thể xảy ra |
|---|---|
| Remote series index | Các label sets mới; historical series với cluster cũ vẫn tồn tại theo retention. |
| Thanos block metadata | Các blocks trước/sau có external identity khác nhau, có thể group/compact/query khác. |
| Grafana variables | Dashboard filter `cluster="prod-eu"` có thể mất dữ liệu mới. |
| Recording/alerting backend | Query/rules lọc theo cluster cũ không còn match nguồn mới. |
| Alertmanager routing | Các alerts mang cluster mới có thể đến route/team khác nếu config phụ thuộc label. |
| HA dedup | Nếu replica A đổi trước B, trong thời gian chuyển tiếp backend có thể xem chúng là **hai logical groups**. |
| Remote retention/cost | Series churn tạm tăng vì có hai sets lịch sử; billing có thể thay đổi. |

### 12.3. Thay `replica` cũng có chi phí

Nếu một HA member đổi từ `replica=a` sang `replica=prom-a-2026` còn member khác vẫn `replica=b`:

- Backend có thể nhận diện A dưới một identity mới.
- Thanos/remote query dedup có thể vẫn hoạt động nếu replica label được cấu hình và các nhãn còn lại đủ nhất quán, nhưng lịch sử labels đổi, metrics inventory và alerts có thể bị ảnh hưởng.
- Nếu replica thay đổi **mỗi restart**, active series churn tăng và trace nguyên nhân khó hơn.
- Nếu thay replica làm trùng với giá trị của B, dữ liệu có thể mất khả năng phân biệt nguồn.

Không nên đổi replica chỉ để “đẹp tên” hoặc lấy Pod UID mà không có kế hoạch.

### 12.4. Một quy trình migration nhãn an toàn

1. **Inventory:** xác định ai sử dụng `cluster`/`replica`/`environment`/`prometheus_shard` trong queries, dashboards, alert rules, recording rules, remote backend và Thanos.
2. **Contract:** thống nhất tên mới, phạm vi, giá trị, tính unique và target groups.
3. **Compatibility plan:** cập nhật dashboard variables/alerts/query selectors để nhận cả nhãn cũ và mới trong cửa sổ chuyển tiếp (nếu nghiệp vụ cho phép).
4. **Staged rollout:** thay một HA group hoặc cluster trước; không đổi bừa nhiều nhóm cùng lúc.
5. **Validate:** kiểm tra effective config, remote labels, Thanos StoreAPI metadata, query dedup on/off và Alertmanager label identity.
6. **Observe:** theo dõi missing series, duplicates, remote sent/failed, query results và cardinality.
7. **Rollback:** quay về cấu hình cũ nếu phát hiện lỗi; lưu ý samples/blocks đã ghi dưới nhãn mới **không tự trở về nhãn cũ**.
8. **Retire:** chỉ bỏ selectors cũ và tài liệu chuyển tiếp khi dữ liệu/quy trình phụ thuộc cũ không còn cần thiết.

### 12.5. Đừng sửa `external_labels` của một replica giữa outage để “cứu data”

Nếu A bị lỗi network, đổi `cluster` trên B để “bắt chước A” thường không sửa được HA outage. Nó có thể gây collision hoặc đặt B vào một identity group khác. Thay vì vậy, điều tra remote-write queue/receiver, data path và query dedup.

## 13. Quan sát và xác minh nhãn ở đúng tầng

### 13.1. Lệnh kiểm tra config và runtime flags

```bash
prometheus --version
promtool check config /etc/prometheus/prometheus.yml

# Trên instance được phép truy cập.
curl -fsS 'http://localhost:9090/api/v1/status/config'
curl -fsS 'http://localhost:9090/api/v1/status/flags'
```

`promtool check config` kiểm tra **schema và cú pháp**. Nó không biết hai replicas có cùng `replica` hay không, hay backend đang trộn sai clusters. Vì vậy phải kiểm tra **giá trị thực được nạp** và **kết quả bên ngoài**.

### 13.2. Kiểm tra local query trước

```bash
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="api"}'
```

Nếu response local không có cluster/replica nhưng `global.external_labels` đã khai đúng, **đừng coi đó là lỗi**. Đây là phạm vi local TSDB.

### 13.3. Kiểm tra remote write receiver sau

Nếu có remote backend query API:

```promql
up{cluster="prod-eu"}

count by (cluster, replica, job) (
  up{job="api"}
)
```

Nhìn theo từng replica, kiểm tra series có:

- `cluster` đúng logical cluster.
- `replica` khác giữa A/B.
- `job`/`instance` tương ứng với cùng targets khi test HA.
- `environment`/`region`/`prometheus_shard` nhất quán.
- Không có labels đáng lẽ unique nhưng bị `write_relabel_configs` xóa.

Nếu remote query rỗng, kiểm tra đường gửi/protocol/tenant và thời gian delay trước khi suy do external labels.

### 13.4. Kiểm tra label values ở backend

Query mẫu:

```promql
count by (cluster, replica) (
  up{job="api"}
)
```

Nếu thấy cả A/B trong cùng cluster, đó là **bằng chứng hai series groups đang tồn tại**, **chưa phải bằng chứng backend HA dedup đúng**. Thử query qua **raw datasource** và qua **dedup-enabled query layer** để so số series và giá trị tổng. Một metric `up` có thể có 0/1 khác nhau giữa replicas vì scrape timing, nên kiểm tra cả time range.

### 13.5. Thanos StoreAPI và Query

Trong Thanos, xem trang Stores/StoreAPI metadata hoặc các endpoint giám sát được phiên bản hỗ trợ:

- Có đúng hai sidecar sources cho một nhóm HA?
- Bộ external labels của A/B có unique không?
- `cluster`, `prometheus_shard` giống nhau với đúng nhóm HA?
- `replica` khác nhau và Querier có cấu hình `--query.replica-label=replica`?
- Query khi `dedup=true` và `dedup=false` khác nhau **như mong đợi**?

**Không xem số stores = 2 đồng nghĩa có HA**: nếu một store trỏ đến shard khác, dedup chúng sẽ làm mất dữ liệu.

### 13.6. Kiểm tra alerts ở Alertmanager

Ví dụ kiểm tra:

1. Tạo một alert test có điều kiện ít rủi ro trong **môi trường lab**.
2. Xem Prometheus A/B có cùng `alertname`/`job`/`cluster`/`severity` và khác `replica` trước outbound stage không.
3. Xem `alert_relabel_configs` đã chạy và Alertmanager nhận alert labels cuối cùng ra sao.
4. Xác minh **cùng alert identity** khi dự kiến dedup; không nhầm với cùng notification group.
5. Nếu alerts ở prod-eu và prod-us bị nhập chung, kiểm tra bạn có vô tình drop `cluster` hoặc `environment` không.

Không thử tạo nhiều notifications thực cho toàn đội chỉ để kiểm tra label matching.

### 13.7. Nhận diện va chạm nhãn

Một báo cáo kiểm tra đơn giản:

```text
Nguồn           cluster      shard    replica     Ý nghĩa
Prom A          prod-eu       0       prom-a      HA shard 0
Prom B          prod-eu       0       prom-b      HA shard 0
Prom C          prod-eu       1       prom-a      shard 1
Prom D          prod-eu       1       prom-b      shard 1
Prom E          prod-us       0       prom-a      cluster khác
```

Nếu Prom C thực ra scrape shard 1 nhưng thiếu label `shard`, external labels có thể trùng hoàn toàn với Prom A (`prod-eu/prom-a`), dù chúng là nguồn khác. Phải sửa **label identity contract** trước khi tin kết quả query.

## 14. Quy trình xử lý sự cố external labels

### 14.1. Tình huống: local có series, remote không có `cluster=prod-eu`

**Thứ tự kiểm tra:**

1. Local scrape có sample không? Nếu không, đừng điều tra external labels trước.
2. Effective `global.external_labels.cluster` có đúng `prod-eu` không?
3. Local sample có `cluster` **khác** do exporter/scrape không? Nếu có, external label không ghi đè.
4. `write_relabel_configs` có drop hoặc replace cluster không?
5. Remote receiver có lỗi 4xx/5xx, pending/retries cao hay tenant selector sai không?
6. Grafana datasource đang trỏ đúng backend/tenant/time range chưa?
7. Thanos sidecar metadata/query layer có nhận external labels đúng không?

### 14.2. Tình huống: remote có hai series, tổng request tăng gấp đôi

1. Kiểm tra có **hai HA replicas** cùng scrape logical targets không.
2. So raw query từng `replica`; nếu mỗi replica có ~100/s, tổng raw ~200/s là double-count.
3. Kiểm tra query/ingest HA dedup đã được bật trên **đúng backend** chưa.
4. Với Thanos, kiểm tra `--query.replica-label` và query parameter `dedup`.
5. Đảm bảo `shard` không bị chọn làm replica label.
6. Không sửa bằng `sum without(replica)` hoặc `labeldrop replica` ở sender.

### 14.3. Tình huống: hai replicas hiển thị như một source duy nhất

1. Xác minh A/B có **hai TSDBs riêng** và đều gửi data.
2. Kiểm tra `replica` ở **effective config**, không chỉ Helm template.
3. Kiểm tra biến env có bị trống hay cả hai dùng cùng `POD_NAME` hardcoded không.
4. Kiểm tra `write_relabel_configs` có xóa `replica` không.
5. Kiểm tra backend có **dedup đúng** hay **trộn vào một time series do collision**.
6. Kiểm tra alerts và remote metrics riêng: một số hệ thống query dedup chủ động ẩn replica, nên việc nhìn một line **không phải dấu hiệu lỗi** nếu raw sources vẫn unique.

### 14.4. Tình huống: Alertmanager gửi hai notifications giống nhau

1. Xem labels của alerts A/B tại receiver.
2. Nếu chỉ khác `replica`, cân nhắc `alert_relabel_configs: labeldrop replica` (theo nhu cầu routing).
3. Nếu còn khác `pod`, `source`, `prometheus` hoặc các labels khác, việc chỉ drop replica không làm alert identity giống nhau.
4. Kiểm tra Alertmanager clustering, grouping, dedup, resend interval và labels sau relabel.
5. Đảm bảo cluster/environment được giữ để không gộp nhầm alerts ở hai cụm khác nhau.

### 14.5. Tình huống: sau rollout dashboard cũ đột ngột No Data

1. Kiểm tra thời điểm đổi `cluster` hoặc `environment`.
2. Test selector mới và cũ riêng:

```promql
up{cluster="prod-eu"}
up{cluster="production-eu"}
```

3. Xem remote backend vẫn có historical series với nhãn cũ không.
4. Nếu dashboard cần theo dõi xuyên migration, dùng variable/matcher chuyển tiếp phù hợp, nhưng tránh vô tình double-count khi hai labels có dữ liệu chồng thời gian.
5. Nếu thay đổi sai, rollback config và ghi nhận khoảng dữ liệu đã dùng identity mới; không hứa tất cả history tự đổi về nhãn cũ.

### 14.6. Tình huống: Thanos dedup thiếu một shard

1. Lập danh sách scrape target partition theo shard.
2. Kiểm tra `shard`/`prometheus_shard` trên external labels từng source.
3. Xem Querier replica-label config có vô tình chứa `shard` không.
4. Với đúng kiến trúc, chỉ replicas của **cùng shard** mới là tương đương.
5. Nếu các shard bị gộp, sửa cấu hình dedup và xác minh lại số series/targets, không thay đổi label thô mà không có migration plan.

### 14.7. Tình huống: federation tạo nhãn `exported_*` ngoài ý muốn

Khi Prometheus cấp trên scrape `/federate` và gặp nhãn nguồn xung đột với labels target của chính nó, mặc định `honor_labels=false` có thể đổi một số nhãn nguồn thành `exported_<name>`. Với federation thường bật `honor_labels=true` để giữ labels upstream; đồng thời kiểm tra external labels ở source đã có identity đủ unique.

Đây là bài toán **scrape label conflict**, không phải dấu hiệu `external_labels` bị mất hoặc cần ép ghi đè.

## 15. HA và mở rộng nhiều clusters: identity, failure domain và chi phí

### 15.1. Hai processes không đồng nghĩa hai failure domains

Nếu A/B dùng TSDB riêng nhưng chạy cùng node và phụ thuộc một ổ/network path, một sự cố node/storage có thể làm cả hai ngừng hoạt động. External labels giúp phân biệt **replica**, nhưng không giúp:

- Phân tán Pod sang các nodes/availability zones khác.
- Tạo network routes độc lập.
- Cấp storage/WAL disk riêng.
- Đồng bộ rule state hoặc xử lý network partition.
- Tự tăng throughput remote write backend.

HA thực sự cần thiết kế **sự độc lập của nguồn scrape, storage, network, receiver, alerting và query**.

### 15.2. Nếu cần scale ingestion, hãy phân chia targets

Khi một Prometheus không đủ CPU/RAM/disk để scrape nhiều targets, có thể triển khai nhiều shards, mỗi shard scrape một **tập targets được phân công**. Với HA, thường có hai replicas mỗi shard.

```mermaid
flowchart LR
  T["Targets của prod-eu"] --> P["Partition theo target identity"]
  P --> S0["Shard 0: targets A–M"]
  P --> S1["Shard 1: targets N–Z"]
  S0 --> A0["prom s0-replica A"]
  S0 --> B0["prom s0-replica B"]
  S1 --> A1["prom s1-replica A"]
  S1 --> B1["prom s1-replica B"]
  A0 --> R["Global query / receiver"]
  B0 --> R
  A1 --> R
  B1 --> R
```

External-label contract:

```text
Prom s0/A: cluster=prod-eu, shard=0, replica=a
Prom s0/B: cluster=prod-eu, shard=0, replica=b
Prom s1/A: cluster=prod-eu, shard=1, replica=a
Prom s1/B: cluster=prod-eu, shard=1, replica=b
```

**Quan trọng:** `external_labels.shard=0` chỉ **nói nguồn thuộc shard 0**, không tự phân targets. Phân công targets thực hiện bằng scrape configs, discovery/relabel hoặc operator sharding features. Nếu cả shard 0 và shard 1 cùng scrape tất cả targets, chỉ đổi nhãn shard sẽ làm dữ liệu **bị nhân đôi** chứ không chia tải.

### 15.3. Quy tắc partition ổn định

Một chiến lược hash target dùng `hashmod` trong `relabel_configs` có thể dùng để phân công:

```yaml
# Ví dụ nguyên lý cho shard 0/2; mỗi shard phải dùng
# một giá trị keep khác và cùng khóa băm ổn định.
relabel_configs:
  - source_labels: [__address__]
    action: hashmod
    modulus: 2
    target_label: __tmp_hash
  - source_labels: [__tmp_hash]
    action: keep
    regex: "0"
```

Phương pháp băm trên `__address__` có tradeoff: nếu target address thay đổi sau Pod rollout, target có thể chuyển shard; nếu cần độ ổn định cao hơn, chọn khóa target identity phù hợp. `__tmp_hash` là label tạm để filtering, không phải external label.

Hai replicas cùng shard phải có **cùng target partitioning rules** (hash key/modulus/keep value), khác `replica` để phục vụ HA. Mỗi shard khác có `keep regex` tương ứng.

### 15.4. Tại sao `environment` vẫn quan trọng dù cluster có tên duy nhất?

Một tổ chức có cluster names:

```text
eu-west-1
us-west-1
```

nhưng cùng tên cluster có thể được tái sử dụng trong môi trường lab hoặc quá trình tái tạo hạ tầng. Nếu `cluster` không globally unique theo contract, thêm `environment` hoặc tenant/organization identity được quản trị giúp tránh gộp nhầm dữ liệu.

Không nên dựa vào hostname ngẫu nhiên của server làm ID cluster nếu logical data source thực sự ổn định qua sự cố failover.

### 15.5. Phạm vi của `region` và `zone`

Nếu A/B ở hai availability zones nhưng scrape **cùng logical targets**, bạn có thể muốn ghi location của Prometheus process để phân tích sự cố. Tuy nhiên nếu đặt `zone=a` trên A và `zone=b` trên B trong **external labels**, rồi query dedup chỉ bỏ `replica`, **zone còn lại khác nhau** khiến hai streams có thể **không được coi là cùng HA group**.

Cân nhắc:

- Đưa `zone` vào label dedup policy nếu backend hỗ trợ **và** bạn xác định rõ đây cũng là replication indicator.
- Hoặc đặt zone vào **tầng inventory/process metadata** thay vì identity của series cần dedup.
- Hoặc thống nhất một `source_region` trong external labels và lưu vị trí collector ở metric khác.

Không gắn tất cả metadata node vào external labels nếu mục tiêu của nó là HA dedup ổn định. **Nhãn còn lại sau khi bỏ replica phải giống nhau giữa các replicas** của cùng logical source.

### 15.6. Global query khác local query về chi phí/cardinality

Hai HA replicas có thể tạo gấp đôi số **raw series ở remote** trước dedup (tùy backend). Khi bật dedup ở query layer, số series hiện ra cho người dùng có thể giảm, nhưng:

- Storage/ingestion có thể vẫn giữ cả hai raw copies.
- Index, network, blocks và metadata có thể tốn tài nguyên cho cả hai.
- Query plan/store fan-out phụ thuộc cluster/shard labels và StoreAPI metadata.
- Một bản thiết kế tenant/region thất bại có thể khiến query quét nhiều data hơn.

External labels giúp query **lọc phạm vi** nhưng không tự giảm remote storage bill hay local TSDB cardinality.

## 16. Security, tenancy và contract nhãn

### 16.1. Nhãn không phải bằng chứng danh tính

Một sender có thể khai:

```yaml
global:
  external_labels:
    tenant: acme
    cluster: prod-eu
```

Điều đó **không** xác thực sender được quyền ghi vào tenant `acme`. Backend cần TLS/auth, tenant isolation, authorization và token scope phù hợp. Không dùng matcher `tenant="acme"` là ranh giới bảo mật duy nhất khi ai có quyền gửi samples cũng có thể gắn label.

### 16.2. Không sửa labels để “chuyển tenant” tùy tiện

```yaml
# PHẢN VÍ DỤ nếu áp lên remote write không qua review.
write_relabel_configs:
  - target_label: tenant
    replacement: shared
```

Một `replace` rộng có thể làm data từ nhiều tenants trở thành một identity/namespace, hoặc tạo collisions. Cần contract mapping được kiểm chứng, và receiver vẫn phải enforce permissions.

### 16.3. External labels có thể được nhiều người đọc

Nhãn như `cluster`/`environment`/`tenant` có thể xuất hiện trong:

- Remote metrics, query results, dashboards, query logs.
- Thanos block metadata/StoreAPI.
- Alerts gửi Alertmanager và notification templates.
- Federation responses.
- API results của các thành phần observability.

Không đưa secrets, passwords, private tokens, customer email hay thông tin cá nhân vào `external_labels`. Chọn IDs có ý nghĩa vận hành nhưng không tiết lộ bí mật.

### 16.4. Phân biệt nhãn cố định và labels cardinality cao

`cluster="prod-eu"` và `replica="prom-a"` thường cố định theo instance, nên bản thân chúng không làm local TSDB tạo một label value mới mỗi request. Nhưng:

- 1000 clusters × 3 replicas làm số **sources** và remote series groups tăng mạnh.
- Nếu `replica=pod_uid` đổi sau mỗi rollout, remote active series churn tăng.
- Nếu `tenant` từ dữ liệu user không được kiểm soát, còn có rủi ro multi-tenant và chi phí.

Cardinality và lưu trữ thực phải được đo tại **remote receiver**; external labels không tự điều chỉnh số samples local.

### 16.5. Contract nên có owner, không chỉ YAML

| Nhãn | Chủ sở hữu logic | Quy tắc định danh | Ai dùng? |
|---|---|---|---|
| `cluster` | Platform/SRE | Mã logical cluster ổn định | Global dashboards, Thanos, alert route |
| `environment` | Deployment platform | production/staging/lab cố định | Access control, dashboards |
| `region` | Infrastructure | Region nguồn metrics | Disaster recovery, query filters |
| `replica` | Prometheus operator/StatefulSet | Unique trong nhóm HA, ổn định theo slot | HA dedup, diagnostics |
| `prometheus_shard` | Scrape topology controller | Cùng ID cho replicas của cùng partition | Query grouping, shard debug |
| `tenant` | Auth/receiver layer | Được backend xác thực, không tin nhãn đơn thuần | Billing, auth, retention |

Một kế hoạch tốt ghi rõ **ai được phép đổi** các nhãn này, quy trình review, dashboard/alert impact và cách rollback.

### 16.6. Tránh đặt tên đụng với nhãn ứng dụng

Nếu exporter đã dùng `replica` để nói “database replica shard id”, việc Prometheus cũng dùng `replica` làm collector identity có thể tạo conflict. Do nguyên tắc “chỉ thêm khi chưa có”, external `replica` **không override**, dễ làm HA dedup hiểu nhầm.

Giải pháp:

1. Audit tên nhãn trên các metric families từ ứng dụng.
2. Định nghĩa namespace nhãn collector, như `prometheus_replica`, rồi cấu hình backend tương ứng.
3. Hoặc đổi nhãn ứng dụng ở bước scrape/metric relabel nếu có migration và semantics hợp lệ.
4. Không hy sinh label có ý nghĩa nghiệp vụ để ép một convention chung mà không đánh giá downstream.

### 16.7. Đối chiếu với `--web.external-url`

`--web.external-url` là cấu hình **URL công khai/đường dẫn của Prometheus web UI** và ảnh hưởng đến các links/URL được sinh; nó **không có vai trò tương đương `global.external_labels`**.

Tên cùng bắt đầu bằng “external” không có nghĩa cùng loại identity.

## 17. Lab: kiểm chứng external labels bằng hai Prometheus HA

> **Phạm vi an toàn:** Chỉ thực hiện trên **lab được phép quản trị**. Không dừng Prometheus/Alertmanager/Thanos production để kiểm thử. Các URLs, hosts và metric values phía dưới là ví dụ; cần thay theo môi trường có thực. Bài thực hành có thể hoàn thành bằng so sánh cấu hình và truy vấn khi không có receiver riêng.

### 17.1. Mục tiêu và điều kiện thành công

Bạn chuẩn bị:

- **Prometheus A** với local TSDB A và `external_labels.replica=a`.
- **Prometheus B** với local TSDB B và `external_labels.replica=b`.
- Cả hai có `external_labels.cluster=lab-eu` và scrape một tập targets test giống nhau.
- Tùy điều kiện, có **remote receiver test** hoặc **Thanos sidecars/Querier test** để xem nhãn external được áp dụng trên đường ra.
- Không chia sẻ cùng TSDB data directory giữa A và B.

Kiểm tra cần chứng minh:

1. Local query không nhất thiết có cluster/replica external.
2. Outgoing/remote query có đủ nhãn cluster/replica.
3. Khi không dedup, hai HA copies có thể tồn tại đồng thời.
4. Khi backend query-layer dedup đúng, hai copies đại diện **một logical series**, không nhân đôi metrics.
5. Alertmanager có thể nhận cùng alert identity sau `alert_relabel_configs` mà remote samples vẫn giữ replica.

### 17.2. Cấu hình Prometheus A

```yaml
# /tmp/prom-a.yml — lab only.
global:
  scrape_interval: 15s
  evaluation_interval: 1m
  external_labels:
    environment: lab
    cluster: lab-eu
    replica: a

scrape_configs:
  - job_name: "shared-test"
    static_configs:
      - targets: ["127.0.0.1:9100"]
```

Chạy A nếu máy lab có binary và target exporter test hoạt động:

```bash
prometheus \
  --config.file=/tmp/prom-a.yml \
  --storage.tsdb.path=/tmp/prom-a-data \
  --web.listen-address=:9090
```

### 17.3. Cấu hình Prometheus B

```yaml
# /tmp/prom-b.yml — lab only.
global:
  scrape_interval: 15s
  evaluation_interval: 1m
  external_labels:
    environment: lab
    cluster: lab-eu
    replica: b

scrape_configs:
  - job_name: "shared-test"
    static_configs:
      - targets: ["127.0.0.1:9100"]
```

Chạy B trên **data dir khác** và port khác:

```bash
prometheus \
  --config.file=/tmp/prom-b.yml \
  --storage.tsdb.path=/tmp/prom-b-data \
  --web.listen-address=:9091
```

Hai servers cùng host lab có thể scrape chung `127.0.0.1:9100`. Khi chạy ở containers khác namespaces hoặc hosts khác, `127.0.0.1` của mỗi instance **không** trỏ tới cùng target; cần dùng DNS/IP target thật.

**Cảnh báo:** hai Prometheus trên cùng lab host không tạo HA chống lỗi host; đây chỉ là phép kiểm tra identity/labels.

### 17.4. Kiểm tra YAML và local API

```bash
promtool check config /tmp/prom-a.yml
promtool check config /tmp/prom-b.yml

curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9091/api/v1/status/config'

curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="shared-test"}'

curl -G 'http://127.0.0.1:9091/api/v1/query' \
  --data-urlencode 'query=up{job="shared-test"}'
```

Kỳ vọng nếu không có local target labels cluster/replica: mỗi query local hiện `up{job="shared-test",instance="127.0.0.1:9100"}`, không nhất thiết hiện `cluster` và `replica`. Nếu exporter down, `up=0` vẫn là sample hữu ích; test label logic không cần đo `up=1`.

### 17.5. Kiểm tra remote write

Nếu lab có remote receiver tương thích, thêm **từng** entry vào A/B:

```yaml
# Thêm dưới root prometheus.yml của mỗi instance.
remote_write:
  - name: lab_remote
    url: http://127.0.0.1:9200/api/v1/write
```

`127.0.0.1:9200` chỉ là **placeholder**; phải chạy receiver riêng ở port này, có isolation và authentication thích hợp, không mặc định receiver đã tồn tại.

Query remote backend tại cùng khoảng thời gian:

```promql
count by (cluster, replica, job, instance) (
  up{job="shared-test"}
)
```

Nếu remote receiver nhận đủ cả A/B, kỳ vọng có **hai bộ series** tương ứng `replica=a` và `replica=b`, cùng `cluster=lab-eu`. Local vẫn không nhất thiết có các nhãn này.

### 17.6. Trường hợp backend hỗ trợ query dedup

Nếu có Thanos Querier test:

```bash
# Chỉ minh họa hai Thanos StoreAPI endpoints lab hợp lệ.
thanos query \
  --http-address=127.0.0.1:19192 \
  --endpoint=127.0.0.1:10901 \
  --endpoint=127.0.0.1:10911 \
  --query.replica-label=replica
```

Cần sidecars hoặc StoreAPI servers đã được chạy/config hợp lệ; **một lệnh Querier đơn lẻ không tạo ra hai Stores**.

Thử query tương đương với `dedup=false` và `dedup=true` (API/query UI theo version). Kỳ vọng hai raw streams thành một logical stream ở query layer khi cluster/targets/other labels tương ứng và replica được cấu hình đúng.

### 17.7. Test collision bằng **lý luận**, không đổ data sai vào production

Giả sử B vô tình cũng có:

```yaml
external_labels:
  cluster: lab-eu
  replica: a
```

Lập bảng chứng minh A/B không còn unique labels; dự đoán Thanos sidecar/remote backend có thể nhận diện không đúng, rồi sửa trước khi gửi nhiều dữ liệu. **Không cố tình gây corruption bằng cách bơm hai writers trùng identity vào receiver thật**.

### 17.8. Test local sample có `cluster` mâu thuẫn

Thêm vào một job **test** trên A:

```yaml
static_configs:
  - targets: ["127.0.0.1:9100"]
    labels:
      cluster: other-source
```

Với nguồn đó, local sample đã có `cluster="other-source"`. Khi remote write, `global.external_labels.cluster=lab-eu` **không ghi đè**. Kiểm tra sample remote giữ cluster nào; ghi nhận vì sao cùng Prometheus có thể gửi series mang cluster labels khác nhau.

Không sửa trong production nếu backend đang giả định mọi series từ một Prometheus thuộc cùng cluster.

### 17.9. Test alert identity ở lab

Trên A/B khai cùng một test alert rule, ví dụ:

```yaml
groups:
  - name: identity-lab
    rules:
      - alert: IdentityLabTest
        expr: up{job="shared-test"} == 1
        for: 0m
        labels:
          severity: info
        annotations:
          description: "Chỉ dùng trong lab, không route paging production."
```

Nếu dùng Alertmanager lab, cấu hình:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - static_configs:
        - targets: ["127.0.0.1:9093"]
```

Hai alert instances có thể được nhận như **cùng identity sau relabel** nếu mọi labels khác giống nhau. Không dùng cùng rule này với paging routes thật.

Nếu không có Alertmanager lab, test **bảng label sets** trước/sau relabel về mặt logic thay vì giả vờ đã xác minh giao tiếp thực.

### 17.10. Bảng kết quả thực hành

| Kiểm tra | Kỳ vọng | Bằng chứng cần ghi |
|---|---|---|
| Effective A external labels | `cluster=lab-eu,replica=a` | Config API |
| Effective B external labels | `cluster=lab-eu,replica=b` | Config API |
| Local A/B `up` | Có target sample, không nhất thiết có external labels | Local query |
| Remote raw `up` | Có A và B với hai replica labels | Receiver query |
| Dedup on | Một logical stream, không mất cluster identity | Thanos/global query |
| Dedup off | Thấy cả hai raw replicas | Thanos/global query |
| Conflict local cluster | Giữ label local, không override | Controlled sample test |
| Outbound alerts | Replica có thể bị bỏ chỉ trên alert path | Alertmanager lab labels |
| Thay replica config | Có thể tạo identity mới ở backend | Query labels trước/sau |

### 17.11. Tiêu chí hoàn thành lab

Người học phải giải thích được:

- Vì sao `external_labels` có ở remote nhưng không nhất thiết ở local.
- Vì sao `cluster` giống và `replica` khác trong một cặp HA.
- Vì sao `shard` không được dedup như replica.
- Vì sao `alert_relabel_configs` có thể bỏ replica nhưng `write_relabel_configs` không nên làm vậy.
- Vì sao đổi một external label giữa rollout là **migration identity**, không chỉ sửa một string.
- Cách chứng minh từ config API, remote labels, Thanos StoreAPI/query hoặc Alertmanager thật.

## 18. Hai mươi bài tập có lời giải

**Giả định chung:** hai Prometheus A/B scrape cùng logical targets nếu đề nói “HA replicas”; một nguồn khác `cluster` không phải replica HA trừ khi đề xác nhận. Các câu hỏi dựa trên ngữ nghĩa chuẩn của Prometheus `global.external_labels` và một backend Thanos/remote write được **cấu hình cụ thể** khi cần dedup.

### 18.1. Bài 1 — tại sao local query thiếu cluster?

Prometheus A có:

```yaml
global:
  external_labels:
    cluster: prod-eu
    replica: a
```

Local query:

```promql
up{cluster="prod-eu"}
```

trả empty vector. Có chắc `external_labels` chưa được nạp không?

**Lời giải:** **không**. External labels được áp dụng khi giao tiếp với hệ thống ngoài, không tự lưu vào mọi local time series. Kiểm tra `/api/v1/status/config` và remote receiver/sidecar labels để xác nhận. Local query nên bắt đầu bằng `up` hoặc selectors có thật trong TSDB.

### 18.2. Bài 2 — external labels có override sample đã có cluster không?

Local sample:

```text
up{job="api",cluster="staging"} 1
```

External:

```yaml
external_labels:
  cluster: prod-eu
  replica: a
```

**Lời giải:** outbound sample **giữ `cluster="staging"`**, đồng thời có thể nhận `replica="a"` nếu chưa có. External cluster **không ghi đè** local cluster. Cần sửa nhãn nguồn hoặc đổi naming contract nếu đây là xung đột không mong muốn.

### 18.3. Bài 3 — `honor_labels=true` có buộc override không?

Bạn thêm `honor_labels: true` vào scrape job rồi mong external `cluster="prod-eu"` ghi đè local `cluster="staging"`. Kết quả?

**Lời giải:** không. `honor_labels` kiểm soát conflicts giữa scraped labels và target labels ở scrape stage, không ảnh hưởng quy tắc external label **only add if absent**.

### 18.4. Bài 4 — hai Prometheus HA cần nhãn nào giống, nhãn nào khác?

Hai Prometheus scrape đúng cùng 20 targets trong `prod-eu`. A có `cluster=prod-eu,replica=a`. B nên cấu hình thế nào?

**Lời giải:** B nên có `cluster=prod-eu,replica=b`, giữ các nhãn phân nhóm HA khác (`environment`, `shard`, source region…) nhất quán. Cả hai phải có **TSDB riêng**. Backend/query dedup phải hiểu `replica` là indicator, không tự dedup chỉ vì hai streams cùng tên metric.

### 18.5. Bài 5 — hai cụm độc lập có cùng `replica=a`?

A: `cluster=prod-eu,replica=a`; C: `cluster=prod-us,replica=a`. Có bắt buộc C đổi replica không?

**Lời giải:** không nhất thiết. `replica` cần unique **trong cùng HA group**, còn `cluster` phân biệt groups. Nếu receiver/Thanos query bỏ replica nhưng vẫn giữ cluster, A/C vẫn là hai logical sources.

### 18.6. Bài 6 — hai shards bị nhận nhầm là replicas

Prometheus S0 scrape targets 1–50; S1 scrape 51–100. Cả hai có `cluster=prod-eu` và `replica=a/b` nhưng **không có shard**. Backend dedup theo replica. Rủi ro?

**Lời giải:** S0/S1 không phải hai bản sao cùng tập series, mà là **hai partitions khác nhau**. Nếu label sets của data trùng sau bỏ replica hoặc metadata identity không đủ, query layer có thể gộp/ẩn sai dữ liệu. Gắn `prometheus_shard=0/1`, đảm bảo target assignment thật sự disjoint, và chỉ dedup replica **trong cùng shard**.

### 18.7. Bài 7 — `sum without(replica)` có sửa double-count?

Hai replicas đều báo ~100 requests/s. Raw query:

```promql
sum without (replica) (
  rate(http_requests_total[5m])
)
```

cho ~200/s. Có sai PromQL không?

**Lời giải:** PromQL đang **cộng đúng hai streams**; sai ở chỗ dùng aggregation để thay HA dedup. Phải query từ backend đã cấu hình dedup hoặc dùng cơ chế ingest HA phù hợp; `sum without` không chọn một sample series thay thế.

### 18.8. Bài 8 — Thanos cần flag gì?

Thanos Query có hai Stores cho A/B, nhưng query vẫn thấy hai series `replica=a` và `replica=b`. Cần xem gì?

**Lời giải:** kiểm tra Querier có `--query.replica-label=replica`, request có `dedup=true`, StoreAPI external labels có cùng `cluster` và các nhãn non-replica tương ứng hay không. Nếu có `region/zone` khác nhau ngoài replica, Querier có thể không coi chúng là một group. Kiểm tra theo version, không chỉ bật một boolean.

### 18.9. Bài 9 — có nên bỏ replica bằng `write_relabel_configs`?

```yaml
remote_write:
  - url: https://remote.example.invalid/api/v1/write
    write_relabel_configs:
      - action: labeldrop
        regex: replica
```

Hai HA instances gửi cùng metrics. Cấu hình này có tạo dedup không?

**Lời giải:** **không**. Nó làm hai streams mất khóa phân biệt, có nguy cơ duplicate/out-of-order hoặc không thể chẩn đoán replica. Dedup phải được thực hiện tại query/ingestion backend theo đúng giao thức HA.

### 18.10. Bài 10 — tại sao có thể bỏ replica trước Alertmanager?

Hai Prometheus A/B cùng alert rule và giống mọi labels trừ `replica`. Nếu cả hai gửi đến Alertmanager, có thể làm gì để chúng trở thành cùng alert identity?

**Lời giải:** dùng `alert_relabel_configs` sau external labels:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
```

Chỉ loại replica trên **alert path**, giữ cluster và các nhãn phân biệt sự cố thật. Không áp cùng rule vào remote-write sample path.

### 18.11. Bài 11 — bỏ cả cluster và replica trên alerts

Một rule:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: 'cluster|replica'
```

**Hỏi:** nếu prod-eu và prod-us cùng có alert `ApiHighErrorRate{job="api"}`, chuyện gì có thể xảy ra?

**Lời giải:** chúng có thể thành **cùng label identity** nếu không còn nhãn nào phân biệt cluster. Alertmanager có thể gộp sai sự cố từ hai regions. Chỉ nên bỏ đúng replica label của hai HA evaluators, giữ cluster/environment/tenant cần phân biệt alerts.

### 18.12. Bài 12 — local recording rule `sum by(cluster)`

Local samples không có nhãn cluster, nhưng `global.external_labels.cluster=prod-eu`. Query:

```promql
sum by (cluster) (
  rate(http_requests_total[5m])
)
```

cho một series không có label cluster. Vì sao?

**Lời giải:** local PromQL chỉ thấy bộ labels **trong local TSDB**. `external_labels` không tự hiện trong kết quả trước khi ghi recording rule. Nếu cần local phân nhóm theo cluster, gắn cluster vào local samples bằng target relabeling hoặc rule logic phù hợp.

### 18.13. Bài 13 — `write_relabel_configs` lọc theo external cluster

Local sample không có cluster; external `cluster=prod-eu`. Rule:

```yaml
write_relabel_configs:
  - action: keep
    source_labels: [cluster]
    regex: prod-eu
```

**Hỏi:** sample có được giữ trên nhánh remote không?

**Lời giải:** **có**, với điều kiện không có rule khác bỏ sample: external labels được áp dụng **trước write relabeling**, nên `cluster` đã có mặt khi rule chạy. Nếu local sample có `cluster=staging`, nó không match và bị drop.

### 18.14. Bài 14 — Federation và `honor_labels`

Prometheus global scrape `/federate` của Prometheus prod-eu, nguồn cung cấp `cluster=prod-eu`. Tại sao federation thường dùng `honor_labels: true`?

**Lời giải:** để giữ labels do nguồn federation phát, tránh xung đột với target labels của collector cấp trên làm xuất hiện `exported_*` hoặc thay giá trị không mong muốn. Tuy nhiên `honor_labels` không tự dedup HA và không biến external labels cấp trên thành lớp override.

### 18.15. Bài 15 — Remote read lọc sai cluster

Querying Prometheus có `external_labels.cluster=prod-eu` và `remote_read.filter_external_labels=true`. Remote store chỉ có `cluster=prod-us`. Query có thể trả gì?

**Lời giải:** có thể **rỗng** vì querying Prometheus bổ sung external labels làm equality matchers cho remote read; remote không có cluster khớp. Kiểm tra nhãn và hiệu lực filter trước khi kết luận remote đã mất samples.

### 18.16. Bài 16 — biến `POD_NAME` không có

Config:

```yaml
global:
  external_labels:
    cluster: prod-eu
    replica: ${POD_NAME}
```

Nhưng container không có environment variable `POD_NAME`. Điều gì có thể xảy ra?

**Lời giải:** tài liệu Prometheus mô tả biến chưa được định nghĩa được thay bằng **empty string** trong external-label config ở phiên bản có hỗ trợ. Hai replicas có thể thành cùng/empty identity. Chặn bằng preflight env values, effective config và kiểm tra remote labels; không chỉ tin Helm template.

### 18.17. Bài 17 — tại sao Pod UID không phải replica label tốt?

Sau mỗi rollout, replica A nhận Pod UID mới; external `replica` dùng UID đó. Dù vẫn scrape cùng logical targets, hệ quả?

**Lời giải:** nhãn remote identity đổi liên tục, tạo series churn và khiến grouping/query/dashboards/alerts khó ổn định. Dùng tên/slot ổn định (ví dụ StatefulSet ordinal) nếu phù hợp kiến trúc; Backend phải phân biệt A/B và chịu được các biến động đã được phê duyệt.

### 18.18. Bài 18 — zone khác nhau làm Thanos không dedup

A/B cùng scrape targets prod-eu nhưng A có `zone=az-a`, B có `zone=az-b`, còn `replica=a/b`. Thanos Querier chỉ khai `--query.replica-label=replica`. Có thể thấy gì?

**Lời giải:** khi bỏ replica, **zone vẫn khác**, hai series không trở thành cùng label set nên có thể không được dedup như mong đợi. Xem zone có thực sự là thành phần identity cần query hay chỉ metadata collector; điều chỉnh labeling/dedup policy theo backend một cách có chủ đích, không xóa zone tùy tiện.

### 18.19. Bài 19 — Thanos block metadata chứa external labels ở đâu?

Prometheus local TSDB blocks không tự có label `replica` trên từng sample. Thanos sidecar upload blocks và người học thấy `replica` trong metadata. Có mâu thuẫn không?

**Lời giải:** không. Thanos sidecar dùng external labels để tạo **block metadata `thanos.labels` trong `meta.json`** ở lớp Thanos, phục vụ group/compaction/query. Đó không có nghĩa Prometheus local samples đã có `replica`. Cần phân biệt local TSDB và metadata của Thanos.

### 18.20. Bài 20 — thay cluster name trong rollout có tự đổi history không?

Prom A/B trước đây dùng `cluster=prod-eu`. Trong rollout, A đã đổi sang `cluster=production-eu`, B chưa đổi. Sau rollback, remote có dữ liệu thời gian đổi nhãn dưới key nào?

**Lời giải:** các samples A đã được gửi trong giai đoạn đổi nhãn có thể thuộc **identity `cluster=production-eu`**. Rollback chỉ ảnh hưởng samples mới, không tự rename historical data. Trong giai đoạn lệch, A/B có thể không thuộc cùng HA group nên queries có double count/gaps. Cần migration plan, kiểm tra cả hai labels và thời điểm transition.

### 18.21. Bài tổng hợp — thiết kế HA hai shards, hai regions

Một tổ chức có:

```text
prod-eu: 2 shards × 2 replicas = 4 Prometheus
prod-us: 2 shards × 2 replicas = 4 Prometheus
staging-eu: 1 shard × 2 replicas = 2 Prometheus
```

**Yêu cầu:**

1. Chọn một bộ external labels duy nhất cho mỗi process.
2. Nêu nhãn nào backend dedup và nhãn nào phải giữ để phân biệt shards/clusters.
3. Nêu điều kiện để hai Prometheus được coi là replicas.
4. Cấu hình alert labels để không gửi thông báo trùng từ HA pairs.
5. Mô tả một phép kiểm chứng trước production.

**Lời giải mẫu:**

| Environment | Cluster | Shard | Replica A | Replica B |
|---|---|---|---|---|
| production | prod-eu | 0 | `replica=a` | `replica=b` |
| production | prod-eu | 1 | `replica=a` | `replica=b` |
| production | prod-us | 0 | `replica=a` | `replica=b` |
| production | prod-us | 1 | `replica=a` | `replica=b` |
| staging | staging-eu | 0 | `replica=a` | `replica=b` |

Mỗi entry đại diện **hai processes**, tổng 10 processes. Nhãn external gồm `environment,cluster,prometheus_shard,replica`. Query HA dedup nên dùng **replica** làm indicator; giữ `environment/cluster/prometheus_shard` làm identity còn lại. A/B trong cùng row phải scrape cùng logical target partition, khác replicas và TSDB directory.

Nếu hai Prometheus cùng evaluate một alert cho cùng target, dùng `alert_relabel_configs` để loại `replica` trên outbound alerts (giữ cluster/shard/environment theo nhu cầu). Cấu hình Thanos Query hoặc backend remote HA dedup riêng cho metrics.

**Kiểm chứng:** lấy 10 effective configs, xác nhận có 10 full label sets unique; query raw/dedup on/off theo từng cluster/shard; kill một **replica lab** (không production) và quan sát logical series còn query được; inspect Alertmanager labels để không gộp nhầm alerts từ prod-eu/prod-us.

## 19. Checklist review `external_labels` trước production

### 19.1. Semantics và phạm vi

- [ ] `global.external_labels` được đặt **đúng cấp global** trong `prometheus.yml`.
- [ ] Đã xác minh ý nghĩa `cluster`, `replica`, `environment`, `region` và `prometheus_shard` theo contract.
- [ ] Hiểu external labels chỉ được bổ sung **khi series chưa có label cùng tên**.
- [ ] Không dùng `honor_labels` để kỳ vọng external labels sẽ override.
- [ ] Không mong local `/api/v1/query` hay recording rules tự thấy tất cả external labels.
- [ ] Nếu cần local cluster label, đã gắn từ target labels/relabeling hoặc rule labels có kiểm thử.
- [ ] Biết `write_relabel_configs` chạy **sau external labels** và có thể thay/bỏ external identity trên nhánh từng endpoint.
- [ ] Biết `alert_relabel_configs` chạy **sau external labels**, riêng cho alert path.
- [ ] Federation có xem xét `honor_labels=true` và identity của source/collector.
- [ ] Remote read có xem xét `filter_external_labels`, equality matchers và backend compatibility.
- [ ] Không nhầm `global.external_labels` với `--web.external-url` hay HTTP tenant credentials.

### 19.2. HA labels và sharding

- [ ] Mỗi Prometheus HA replica có **local TSDB path/PVC riêng**, không shared writer.
- [ ] Hai replicas của cùng HA group scrape **cùng logical target partition**.
- [ ] `replica` khác nhau giữa HA members và ổn định qua bình thường restart/rollout.
- [ ] `cluster`/`environment`/`prometheus_shard` và các nhãn non-replica giống nhau giữa các members của cùng HA group.
- [ ] Hai logical clusters độc lập **không dùng bộ external identity dễ nhầm**.
- [ ] Hai shards disjoint có nhãn `prometheus_shard` phân biệt và scrape assignment thực sự disjoint.
- [ ] Backend/query đã được cấu hình **replica label name đúng**, không suy từ default.
- [ ] `--query.replica-label` **không** vô tình chứa nhãn shard/environment.
- [ ] Nếu dùng `zone` khác nhau giữa A/B, đã xem ảnh hưởng tới HA grouping/dedup.
- [ ] Không `labeldrop replica` trong remote write chỉ để “tiết kiệm series”.
- [ ] Không dùng `sum without(replica)` hoặc `avg without(replica)` làm HA dedup thay thế.
- [ ] Đã test query **raw vs dedup enabled** và xem data khi một replica mất.

### 19.3. Alerting và routing

- [ ] Cùng alert từ hai HA replicas có bộ labels nhất quán sau relabel outbound.
- [ ] Nếu dùng `alert_relabel_configs: labeldrop replica`, chỉ drop trên đường **alerts**, không làm sai metrics/blocks.
- [ ] Giữ `cluster`, `environment` hoặc các identity labels cần để không trộn alerts từ các cụm khác.
- [ ] Alertmanager route/grouping/dedup đã được kiểm chứng trên actual alert instances.
- [ ] Không nhầm một notification group với một alert instance; có thể chứa nhiều alerts.
- [ ] Không gắn `replica` từ alert rule labels với ý nghĩa khác collector identity.
- [ ] Đã kiểm tra template dùng `$externalLabels` đúng nhu cầu và không coi annotation text là identity.
- [ ] Có monitoring khi một hoặc cả hai Prometheus replicas mất khả năng gửi alerts.

### 19.4. Thanos, remote backend và dữ liệu lịch sử

- [ ] Thanos sidecar công bố bộ external labels **unique cho từng source**.
- [ ] Đã phân biệt sidecar metadata `thanos.labels` với local TSDB sample labels.
- [ ] Mọi sidecars/StoreAPIs dự kiến có mặt trong Thanos Query/StoreAPI inventory.
- [ ] Query layer biết nhãn replica chính xác và không nhầm shard.
- [ ] Nếu có Thanos Receive, đã phân biệt identity của **scraper replica** và **receiver replica**.
- [ ] Nếu remote-write vào backend khác Thanos, đã xác minh **cơ chế dedup cụ thể của nhà cung cấp**.
- [ ] Không tin chỉ external labels là đủ tạo HA, storage replication hoặc access isolation.
- [ ] Biết đổi cluster/replica tạo **remote time-series identity mới**, không rename lịch sử.
- [ ] Có migration plan cho dashboards/alerts/recorded metrics khi nhãn thay đổi.
- [ ] Có phương án xử lý series/blocks lịch sử với labels cũ trong retention window.
- [ ] Đã review chi phí remote raw replicas, cardinality, ingestion và query fan-out.

### 19.5. Deployment, security, config validation

- [ ] Cấu hình `cluster`/`replica` được lấy từ nguồn authoritative, không phải chuỗi hardcoded dùng lại cho mọi Pod.
- [ ] Biến `POD_NAME`/`CLUSTER_NAME` được khai đầy đủ, không bị substitute thành chuỗi rỗng.
- [ ] Đã dùng `promtool check config` trên **file cấu hình hiệu lực**.
- [ ] Đã đọc `/api/v1/status/config` của từng replica, không chỉ Helm values.
- [ ] Đã kiểm chứng remote query labels và Thanos/Alertmanager khi cần.
- [ ] Không đưa secrets/customer identifiers nhạy cảm vào `external_labels`.
- [ ] Tenant access được kiểm soát ở **receiver authentication/authorization**, không chỉ matcher label.
- [ ] Thay đổi labels đã được review vì ảnh hưởng HA dedup, routing, billing và dashboards.
- [ ] Có rollback plan và thời điểm bắt đầu/đóng đợt migration rõ ràng.
- [ ] Có independent monitoring và quy trình nhận biết duplicate/missing series.

## 20. Tổng kết: năm nguyên tắc không được nhầm

### 20.1. External labels là identity tại boundary

`global.external_labels` **không tự sửa mọi local series**. Chúng giúp Prometheus mô tả nguồn khi gửi dữ liệu/alerts ra hệ thống ngoài. Local query thấy **nhãn đã thật sự được ingest**; remote write, federation/remote read, Thanos/Alertmanager có lớp external-label semantics tương ứng.

### 20.2. Bổ sung khi thiếu, không phải ghi đè

Nếu một local sample có `cluster="staging"`, global external `cluster="prod-eu"` không tự biến nó thành production. Khi thiết kế labels, phải audit conflicts trên exporter, target relabeling, recording rules, và backend stages.

### 20.3. Cluster, replica, shard mang ý nghĩa khác nhau

`cluster` (và `environment`/`region` nếu cần) xác định **logical nguồn**; `replica` phân biệt **HA members của cùng logical nguồn**; `shard` phân biệt **target partitions khác nhau**. Dedup chỉ nên bỏ/đánh giá **replica identity**, không gộp shards hoặc clusters tùy tiện.

### 20.4. Metrics HA và alert HA không xử lý replica giống nhau

**Metrics** thường cần giữ `replica` tới backend/query dedup. **Alerts** có thể bỏ `replica` ở `alert_relabel_configs` để HA evaluators cùng phát một alert identity. **Không** áp nhầm quy tắc labeldrop từ alert path sang remote sample path.

### 20.5. Nhãn thay đổi = dữ liệu đổi identity

Một lần sửa `cluster`, `replica` hoặc `shard` có thể tạo series mới, block metadata groups mới, dashboard filters mất data, alert route khác và HA dedup tạm đứt. Đây là **thay đổi giao ước dữ liệu**, phải kiểm thử và có kế hoạch migration.

### 20.6. Sơ đồ ghi nhớ

```text
             Prometheus A                     Prometheus B
       external: cluster=prod-eu         external: cluster=prod-eu
                 replica=a                        replica=b
                 shard=0                          shard=0
                    │                                │
           Scrape same targets               Scrape same targets
                    │                                │
           Local TSDB riêng                  Local TSDB riêng
                    │                                │
         ┌──────────┴────────┐            ┌──────────┴────────┐
         │                   │            │                   │
     Remote write      Alertmanager   Remote write       Alertmanager
     giữ replica       bỏ replica     giữ replica        bỏ replica
         │                   │            │                   │
         └────────────┐      └────────────┴──────┐            │
                      ▼                           ▼            │
              Global query/HA dedup       Alertmanager identity ◄┘
              (chỉ replica indicators)    (giữ cluster, bỏ replica)
                      │                           │
                 Grafana/SLO                Notification dedup
```

**Một câu chốt:** bộ nhãn external giúp biết **data thuộc đâu và do replica nào gửi**, nhưng không tự khiến hệ thống **hiểu cách dedup, phân quyền hay giữ đủ dữ liệu**. Cần thiết kế đúng topology và kiểm chứng end-to-end.

## 21. Tài liệu tham khảo chính thức

### Prometheus

- [Prometheus — Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `global.external_labels` cho federation/remote storage/Alertmanager; chỉ thêm khi series chưa có cùng tên nhãn; `honor_labels` độc lập; `write_relabel_configs` và `alert_relabel_configs` chạy sau external labels; biến môi trường trong external labels.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time-series identity qua metric name và label set; tại sao đổi label làm series mới.
- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): `/federate`, `match[]` và lý do chọn `honor_labels: true`.
- [Prometheus — Remote Read API](https://prometheus.io/docs/prometheus/latest/querying/remote_read_api/): external labels ở hai phía remote read, request matchers và response labels.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert instance labels, `$labels`, `$externalLabels` và định nghĩa rule.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): recorded series được tính từ PromQL và có labels rule riêng.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): label selectors, instant/range vectors và evaluation semantics.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`/`without` là aggregation, không phải HA dedup.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/config`, `/api/v1/query` và cách kiểm chứng runtime/config.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB single-node và giới hạn không hỗ trợ shared writers.

### Thanos và Kubernetes

- [Thanos — Querier/Query](https://thanos.io/tip/components/query.md/): query global view, `--query.replica-label`, `dedup` và grouping các HA replica series.
- [Thanos — Sidecar](https://thanos.io/tip/components/sidecar.md/): external-label uniqueness của Prometheus sidecar, block uploads, StoreAPI và các yêu cầu về TSDB.
- [Thanos — Storage, External Labels](https://thanos.io/tip/thanos/storage.md/): `meta.json`, `thanos.labels`, block owners, replica/group labels và compactor/query semantics.
- [Kubernetes — Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/): cách đưa Pod name hoặc metadata vào environment cho Prometheus config.
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): Pod ordinal ổn định, `volumeClaimTemplates` và identity cho stateful HA.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC ownership và vì sao không dùng chung một TSDB data dir làm HA.

**Tiêu chí nắm vững bài học:** bạn phải đọc được một cặp `cluster/replica` và xác định **đây là hai replicas hay hai nguồn khác nhau**, đoán nhãn nào tồn tại ở **local/remote/alert**, kiểm tra dedup bằng **nguồn thật**, và giải thích tác động của việc đổi một external label trước khi đề nghị rollout.
