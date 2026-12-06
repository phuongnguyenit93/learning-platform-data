# Lọc dữ liệu gửi bằng `write_relabel_configs`

## Mục tiêu bài học

Một Prometheus có thể scrape hàng trăm nghìn time series mỗi phút nhưng chỉ cần gửi **một phần** tới kho metrics từ xa. Ví dụ, đội vận hành muốn giữ **toàn bộ metrics trong TSDB local** để debug ngắn hạn, nhưng chỉ chuyển các metrics SLO và hạ tầng thiết yếu sang backend dài hạn nhằm kiểm soát chi phí, network bandwidth và số lượng time series được ingest ở đích.

Nếu dùng sai `metric_relabel_configs`, các metrics bị loại **ngay trước khi ingest**, đồng nghĩa local PromQL, Grafana và alerting rules cũng mất dữ liệu. Nếu chỉ cần hạn chế dữ liệu **đi ra remote endpoint**, Prometheus cung cấp `write_relabel_configs` dưới từng phần tử `remote_write`.

**Luận điểm cốt lõi:** `write_relabel_configs` là một bộ biến đổi/lọc **ở nhánh gửi remote write**, sau khi Prometheus đã tạo chuỗi số liệu local và **sau khi external labels được áp dụng**, nhưng trước khi các samples được gửi đến endpoint tương ứng. Nó **không phải** công cụ giảm local TSDB cardinality và **không phải** biện pháp thay thế cho kiểm soát dữ liệu ở nguồn.

Bài thuộc chương **Lưu trữ từ xa** trong module **OBSERVABILITY_METRICS_PROMETHEUS**. Toàn module bao quát Prometheus từ time series, scrape, discovery, relabeling, PromQL, recording/alerting rules đến TSDB, Grafana, quản trị hiệu năng và cardinality. Trong bài này, người học thực hành thiết kế **hợp đồng dữ liệu đưa ra remote backend**, tính đúng tính đủ của nhãn, điều kiện giữ/bỏ samples, an toàn khi rollout và khả năng kiểm chứng dòng dữ liệu.

Sau bài học, bạn sẽ:

1. Xác định chính xác nơi `write_relabel_configs` hoạt động và khác `relabel_configs`, `metric_relabel_configs`, `alert_relabel_configs` như thế nào.
2. Viết các thao tác `keep`, `drop`, `replace`, `labeldrop`, `labelkeep` và kết hợp `source_labels`, `separator`, `regex` theo cú pháp RE2.
3. Chỉ gửi các `job`/`environment`/`cluster`/`namespace` hoặc `__name__` nhất định; quyết định giữ cả metric families cho histogram, Counters và recording rules.
4. Hiểu vì sao một chuỗi nhiều `keep` có nghĩa **AND**, còn regex có `|` có thể tạo **OR** trong cùng một điều kiện.
5. Giữ được **identity labels** của mỗi time series, tránh collisions/duplicate samples do xóa `instance`, `pod` hoặc `replica` sai cách.
6. Tạo cấu hình **khác nhau cho hai remote-write endpoints** mà không ảnh hưởng dữ liệu local.
7. Nhận diện ảnh hưởng tới HA replicas, remote query, billing/cardinality và các chính sách tenant.
8. Kiểm tra cú pháp với `promtool check config`, kiểm tra hành vi với receiver thử nghiệm, so sánh local/remote và theo dõi queue health.
9. Rollout lọc dữ liệu theo kế hoạch có thể rollback; phân biệt “drop theo chủ đích” với “mất dữ liệu do lỗi gửi”.

> **Lưu ý về phiên bản:** Các cấu hình trong bài dựa trên cú pháp Prometheus hiện hành. Trường `protobuf_message` có lựa chọn Remote Write 1.0/2.0 ở nhiều bản mới, nhưng bài **không yêu cầu đổi protocol** để sử dụng `write_relabel_configs`. Mọi URL có đuôi `example.invalid` là địa chỉ **minh họa, không thể dùng để gửi dữ liệu thật**. Xác minh binary bằng `prometheus --version` và tài liệu tương ứng trước khi áp dụng production.

## 1. Vị trí của `write_relabel_configs` trong chuỗi xử lý

### 1.1. Toàn bộ đường đi của một sample

```mermaid
flowchart TD
  A["Service discovery: danh sách targets"] --> B["relabel_configs: giữ/bỏ/sửa TARGET trước scrape"]
  B --> C["HTTP scrape /metrics"]
  C --> D["metric_relabel_configs: xử lý SAMPLE trước ingest"]
  D --> E["Local TSDB: Head + WAL + blocks"]
  E --> F["Local PromQL / alerts / Grafana"]
  E --> G["remote_write: đọc các mẫu cần chuyển từ WAL"]
  G --> H["Gắn external_labels nếu nhãn chưa có"]
  H --> I["write_relabel_configs theo TỪNG remote endpoint"]
  I --> J["Remote write queue / HTTP send"]
  J --> K["Remote receiver / remote TSDB"]
```

Sơ đồ là mô hình khái niệm về các điểm xử lý. Việc đọc WAL, xử lý nhãn và tổ chức shard queues có chi tiết triển khai theo version; điều phải nhớ là **write relabel ở nhánh remote, sau external labels**, không phải trước khi lưu local.

### 1.2. Bốn loại relabeling hay bị nhầm

| Vị trí cấu hình | Đầu vào xử lý | Thời điểm | Nếu `drop` thì tác động chính |
|---|---|---|---|
| `scrape_configs[].relabel_configs` | **Target labels** | Trước scrape | Target có thể không còn được scrape; ảnh hưởng toàn bộ metrics từ target đó. |
| `scrape_configs[].metric_relabel_configs` | **Samples** từ scrape | Trước local ingestion | Metric bị loại khỏi local TSDB và thường không còn trong remote write. |
| `remote_write[].write_relabel_configs` | **Samples** cho từng remote endpoint | Sau local ingestion, sau external labels | Không gửi mẫu tương ứng tới endpoint đó; local TSDB vẫn có. |
| `alerting.alert_relabel_configs` | **Alerts** gửi Alertmanager | Trước gửi alerts, sau external labels | Thay đổi/lọc nhãn alerts đi Alertmanager; không lọc samples remote write. |

Ví dụ `metric_relabel_configs` lọc metric `go_gc_duration_seconds` trước ingest: local PromQL sẽ **không** có metric đó nếu không xuất hiện từ nguồn khác. Cùng điều kiện dưới `write_relabel_configs`: local vẫn có series, chỉ remote receiver của phần cấu hình đó không nhận.

### 1.3. Cấu hình ví dụ hoàn chỉnh tối thiểu

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
  external_labels:
    cluster: prod-a
    replica: prom-a

scrape_configs:
  - job_name: node
    static_configs:
      - targets:
          - node-1.internal:9100

remote_write:
  - name: long_term
    url: https://metrics.example.invalid/api/v1/write
    write_relabel_configs:
      - source_labels: [job]
        regex: node
        action: keep
```

Ý nghĩa: trên nhánh `long_term`, **chỉ những samples có `job="node"`** đi tiếp đến remote endpoint, trong khi local TSDB vẫn thu thập samples từ các jobs khác. `cluster="prod-a"` và `replica="prom-a"` có thể được thêm vào series ở đường remote khi các nhãn đó chưa tồn tại; `write_relabel_configs` có thể kiểm tra chúng.

**Không chạy nguyên ví dụ:** URL `example.invalid` không phải remote receiver, hostname `node-1.internal` cũng chỉ mang tính minh họa. Khi triển khai thật cần cấu hình receiver, bảo mật kết nối, authentication và phương án rollback.

### 1.4. Lọc remote không đồng nghĩa giảm ingestion local

Giả sử Prometheus đang ingest **100.000 samples/s**; bạn đặt `write_relabel_configs` chỉ gửi 15.000 samples/s đến đích:

- **Local Head, WAL và TSDB blocks:** vẫn ingest khoảng 100.000 samples/s nếu các stages trước không đổi.
- **Local queries và recording rules:** vẫn thấy dữ liệu local phù hợp.
- **Remote receiver:** chỉ nhận tập được giữ lại, nếu pipeline gửi thành công.
- **Remote-write throughput/network/remote cardinality:** có thể giảm đáng kể.
- **Chi phí CPU/RAM/WAL đọc và cache series ở sender:** có thể giảm ở vài thành phần nhưng **không biến mất hoàn toàn**; không tính tiết kiệm bằng tỉ lệ phần trăm samples bị drop một cách tuyến tính.

Nếu mục tiêu là **giảm local TSDB disk, Head memory và số series ingest**, cần xem instrumentation, metrics/labels tại exporter, `relabel_configs` hoặc `metric_relabel_configs` trước ingestion, và cân nhắc sampling/cardinality budget.

### 1.5. Điểm quyết định: giữ thứ gì ở đâu?

```text
Muốn không scrape một target?
  → relabel_configs trước scrape.

Muốn sample không được lưu local?
  → metric_relabel_configs trước ingestion.

Muốn sample vẫn lưu local nhưng không gửi tới remote X?
  → remote_write của X: write_relabel_configs.

Muốn hai remote endpoints nhận những tập samples khác nhau?
  → mỗi remote_write entry có write_relabel_configs riêng.

Muốn thay đổi nhãn của alert gửi Alertmanager?
  → alert_relabel_configs, không phải write_relabel_configs.
```

## 2. Cú pháp `remote_write` và cấu trúc `write_relabel_configs`

### 2.1. Vị trí YAML đúng

```yaml
remote_write:
  - name: critical_metrics
    url: https://critical.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [job]
        regex: 'api|node'

      - action: drop
        source_labels: [__name__]
        regex: 'process_.*'
```

`write_relabel_configs` là **một danh sách quy tắc dưới MỘT remote_write entry**, không phải top-level sibling của `remote_write`. Nếu có hai endpoints, mỗi endpoint có danh sách riêng (hoặc không có bộ lọc, nghĩa là nhận toàn bộ samples đủ điều kiện).

### 2.2. Các trường thường dùng

| Trường | Ý nghĩa | Giá trị mặc định/liên hệ |
|---|---|---|
| `action` | Phép xử lý relabel | `replace` khi không khai báo. |
| `source_labels` | Danh sách nhãn đọc giá trị | Thường dùng `[job]`, `[environment]`, `[__name__]`. |
| `separator` | Nối các giá trị source labels | Mặc định dấu chấm phẩy `;`. |
| `regex` | Mẫu RE2 so với giá trị đã nối | Mặc định `(.*)`, **khớp toàn bộ chuỗi** (anchored). |
| `target_label` | Nhãn đầu ra cho `replace`/một số actions | Bắt buộc với `replace`. |
| `replacement` | Giá trị thay thế khi `replace` | Mặc định `$1`, hỗ trợ capture groups. |
| `modulus` | Số modulus cho `hashmod` | Dùng khi băm phân tuyến series, cần thiết kế đặc biệt. |

**Quy tắc quan trọng:** nếu nhãn trong `source_labels` không tồn tại, giá trị được xem như **chuỗi rỗng**. Điều này đặc biệt dễ làm sai với một điều kiện `keep` dùng regex quá rộng.

### 2.3. Cách diễn giải một rule

```yaml
- action: keep
  source_labels: [environment]
  regex: production
```

Đọc thành: **giữ sample nếu giá trị nhãn `environment` khớp toàn bộ `production`; mọi sample khác bị loại khỏi nhánh remote**.

Nếu sample có `environment="production"` thì qua; nếu `environment="staging"` hoặc nhãn environment không tồn tại thì bị drop.

### 2.4. Thứ tự danh sách rules quan trọng

```yaml
write_relabel_configs:
  - action: replace
    source_labels: [environment]
    regex: prod
    target_label: environment
    replacement: production

  - action: keep
    source_labels: [environment]
    regex: production
```

Rule thứ nhất chuẩn hóa `prod` thành `production`, rule sau lọc. Nếu đảo hai rules, sample có `environment="prod"` sẽ bị loại **trước khi được chuẩn hóa**.

Khi một sample đã bị `drop` hoặc bị loại bởi `keep`, các rules tiếp theo **không hồi sinh** sample đó. Thiết kế pipeline theo từng bước và test từng nhóm input.

## 3. Hai thao tác lọc chủ lực: `keep` và `drop`

### 3.1. `keep` — allowlist: không khớp thì bỏ

```yaml
remote_write:
  - name: slo_only
    url: https://slo.example.invalid/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'http_requests_total|http_request_duration_seconds_(bucket|sum|count)'
        action: keep
```

Với cách này, chỉ các metric names đúng mẫu mới được **giữ trong nhánh remote**. Những metrics khác như `go_gc_duration_seconds` hoặc `process_resident_memory_bytes` sẽ không được gửi đến endpoint đó.

Nhận xét:

- `__name__` là **nhãn đặc biệt định danh metric name** trong mô hình Prometheus, có thể được tham chiếu trong relabeling.
- `regex` dùng RE2 và được **neo hai đầu chuỗi**. Mẫu trên tương đương khớp **đúng tên** `http_requests_total` hoặc `http_request_duration_seconds_bucket`, `_sum`, `_count`.
- Nếu metric không tồn tại trong TSDB thì `keep` không tạo nó.
- Đây là chính sách **allowlist**: thêm metric mới vào exporter sẽ **không tự xuất hiện** ở remote nếu mẫu không bao gồm.

### 3.2. `drop` — denylist: khớp thì bỏ

```yaml
remote_write:
  - name: all_except_noise
    url: https://archive.example.invalid/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: '(go|process|promhttp)_.*'
        action: drop
```

Các series có metric name bắt đầu bằng `go_`, `process_` hoặc `promhttp_` bị loại khỏi **remote endpoint này**. Những metric names khác đi tiếp.

Điểm cần cân nhắc:

- Denylist **thất bại mở** trước metric mới không khớp regex: metric mới có thể được gửi đi mà chưa qua review.
- Loại các metrics tự giám sát `go_*`/`process_*` có thể khiến remote không đủ tín hiệu debug khi Prometheus/exporter gặp sự cố.
- Một metric có tên giống “noise” vẫn có thể quan trọng cho alerting và root-cause analysis; phải phân loại theo mục tiêu retention/SLO.

### 3.3. Bảng kết quả thực tế

Hai quy tắc độc lập:

```yaml
# A. Chỉ gửi jobs api hoặc node:
- action: keep
  source_labels: [job]
  regex: 'api|node'

# B. Không gửi process metrics:
- action: drop
  source_labels: [__name__]
  regex: 'process_.*'
```

| Labels mẫu | A: `keep` | B: `drop` | Cả A rồi B |
|---|---|---|---|
| `job="api", __name__="http_requests_total"` | Giữ | Giữ | **Giữ** |
| `job="api", __name__="process_resident_memory_bytes"` | Giữ | Bỏ | **Bỏ** |
| `job="node", __name__="node_cpu_seconds_total"` | Giữ | Giữ | **Giữ** |
| `job="billing", __name__="http_requests_total"` | Bỏ | Giữ | **Bỏ** |
| Không có `job`, `__name__="up"` | Bỏ | Giữ | **Bỏ** |

Ở cột cuối, sample phải **qua mọi bộ lọc** để đến remote. Việc viết hai `keep` cũng tương đương một phép **AND** trên các điều kiện.

### 3.4. Có thể phối hợp allowlist và denylist

```yaml
remote_write:
  - name: production_critical
    url: https://critical.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [environment]
        regex: production

      - action: keep
        source_labels: [job]
        regex: 'api|node|prometheus'

      - action: drop
        source_labels: [__name__]
        regex: 'go_.*|promhttp_.*'
```

Diễn giải: chỉ gửi các samples thuộc **production**, job thuộc **api/node/prometheus**, **ngoại trừ** metrics `go_*`/`promhttp_*`. Một rule `keep` làm sample bị loại thì rule `drop` phía sau không còn áp dụng tới nó.

**Khuyến nghị:** chọn allowlist cho remote backend đắt tiền hoặc nhạy cảm; chọn denylist khi cần gửi gần như toàn bộ metrics, nhưng phải có guardrails chống metrics mới cardinality cao.

## 4. RE2, `source_labels` và điều kiện thiếu nhãn

### 4.1. Regex khớp toàn bộ chuỗi

Trong relabeling, regex được neo hai đầu. Các ví dụ:

| Regex | `api` | `api-server` | `payments-api` | `node` |
|---|---|---|---|---|
| `api` | Khớp | Không | Không | Không |
| `api.*` | Khớp | Khớp | Không | Không |
| `.*api.*` | Khớp | Khớp | Khớp | Không |
| `api|node` | Khớp | Không | Không | Khớp |
| `api-.*|payments-api` | Không | Khớp | Khớp | Không |

Vì vậy:

```yaml
- source_labels: [job]
  action: keep
  regex: api
```

không giữ `job="api-server"`. Nếu cần các jobs có prefix api, dùng `regex: 'api.*'`. Nếu cần một tập chính xác, liệt kê `'api|node'` để tránh gửi ngẫu nhiên các jobs như `api-debug`.

### 4.2. `source_labels` được nối bằng `separator`

```yaml
- action: keep
  source_labels: [environment, job]
  separator: ';'
  regex: 'production;(api|node)'
```

Các cặp:

| `environment` | `job` | Chuỗi được so regex | Kết quả |
|---|---|---|---|
| production | api | `production;api` | Giữ |
| production | node | `production;node` | Giữ |
| production | payments | `production;payments` | Bỏ |
| staging | api | `staging;api` | Bỏ |
| thiếu | api | `;api` | Bỏ |

Chỉ định dấu phân cách khác nếu nhãn có thể chứa dấu `;` và bạn cần thiết kế tránh ambiguity; cũng có thể dùng hai `keep` riêng cho dễ đọc và review.

### 4.3. Hai `keep` là phép AND, không phải OR

```yaml
write_relabel_configs:
  - action: keep
    source_labels: [job]
    regex: api

  - action: keep
    source_labels: [job]
    regex: node
```

Đây là cấu hình **sai ý định** nếu muốn gửi cả api và node: không sample nào có thể đồng thời `job="api"` và `job="node"`. Với hai điều kiện trên cùng nhãn, kết quả là **0 sample được giữ**.

Đúng:

```yaml
write_relabel_configs:
  - action: keep
    source_labels: [job]
    regex: 'api|node'
```

Nếu muốn điều kiện kiểu “job api **hoặc** environment production” trên **hai nhãn khác nhau**, không có cú pháp nối nhiều `keep` để biểu diễn OR trực tiếp; cần tạo một điều kiện chung qua `source_labels`/`separator` và regex được kiểm chứng, hoặc định nghĩa nhãn phân loại trung gian rồi lọc. Đừng tự suy rằng YAML list là OR.

### 4.4. Thiếu nhãn được coi như chuỗi rỗng

```yaml
- action: keep
  source_labels: [namespace]
  regex: '.*'
```

**Phản ví dụ:** mẫu regex `.*` khớp **cả chuỗi rỗng**, nên sample **không có `namespace` vẫn có thể được giữ**. Nếu thật sự muốn chỉ những samples có giá trị namespace **không rỗng**:

```yaml
- action: keep
  source_labels: [namespace]
  regex: '.+'
```

Nhưng `.+` không bảo đảm namespace thuộc danh sách được phê duyệt. Nếu remote chỉ dành cho `team-a` và `team-b`, dùng:

```yaml
- action: keep
  source_labels: [namespace]
  regex: 'team-a|team-b'
```

### 4.5. Lỗi phổ biến: regex “mặc định” quá rộng

Giả sử:

```yaml
- action: keep
  source_labels: [environment]
  # Không có regex → default (.*)
```

`regex` mặc định `(.*)`, khớp mọi chuỗi bao gồm **empty string**. Rule này gần như **không lọc** theo environment! Đừng xem hành động `keep` đơn độc là “chỉ giữ những gì có nhãn”.

### 4.6. Không có negative lookahead trong RE2

RE2 không hỗ trợ một số tính năng như **lookahead/lookbehind** và backreferences thường thấy ở regex engines khác. Ví dụ để “lọc mọi metric name trừ prefix debug_”, không dùng cấu trúc lookahead kiểu `^(?!debug_).*`.

Hãy dùng `drop` trực tiếp:

```yaml
- action: drop
  source_labels: [__name__]
  regex: 'debug_.*'
```

Nguyên tắc: dùng **hành động relabel phù hợp**, không cố ép regex diễn đạt logic loại trừ bằng cú pháp RE2 không hỗ trợ.

### 4.7. Không còn truy cập được các labels tạm của discovery

Những labels nội bộ như `__meta_kubernetes_namespace` được sinh trong giai đoạn service discovery/target relabeling, và thông thường **bị xóa trước khi trở thành labels của samples**. Do đó:

```yaml
# SAI ý định trong write_relabel_configs: __meta_* thường không còn.
- action: keep
  source_labels: [__meta_kubernetes_namespace]
  regex: production
```

Nếu muốn lọc theo namespace ở remote, đảm bảo scrape target relabeling **đã giữ nó thành nhãn bình thường** như `namespace` trước khi ingest. Ví dụ ở `relabel_configs`: copy `__meta_kubernetes_namespace` sang `namespace`; ở `write_relabel_configs`: lọc `source_labels: [namespace]`.

### 4.8. Cẩn thận với các nhãn `__...`

`__name__` là nhãn đặc biệt biểu diễn **metric name** trên series. Nó không giống các nhãn tạm `__meta_*` hoặc `__address__` của target discovery: những nhãn đó thường chỉ có ý nghĩa trước scrape. Không dùng `labeldrop` hay `labelkeep` tùy tiện khiến `__name__` bị loại, vì remote receiver cần một identity hợp lệ cho time series.

## 5. Lọc theo môi trường, cluster, tenant và namespace

### 5.1. Chỉ gửi production

```yaml
remote_write:
  - name: prod_only
    url: https://prod-remote.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [environment]
        regex: production
```

Điều kiện này **không giữ** samples có `environment="prod"`, `environment="staging"` hoặc không có environment. Điều đó là hợp lý cho **allowlist chặt**, nhưng có thể làm mất những metrics nền như `up` của Prometheus nếu các targets không có nhãn environment.

**Trước khi rollout:** query local số series có nhãn environment và kiểm tra từng job quan trọng. Một “production-only” policy cần định nghĩa rõ sản phẩm nào phải có nhãn `environment`.

### 5.2. Gắn `external_labels` rồi lọc theo cluster

```yaml
global:
  external_labels:
    cluster: prod-a
    replica: prom-a

remote_write:
  - name: archive_prod_a
    url: https://archive.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [cluster]
        regex: prod-a
```

Theo tài liệu Prometheus, `write_relabel_configs` được áp dụng **sau external labels**, vì vậy nó có thể thấy `cluster` do `global.external_labels` cung cấp.

**Ngoại lệ quan trọng:** external labels thường được gắn **nếu time series chưa có nhãn cùng tên**. Nếu sample local đã mang `cluster="prod-b"`, bạn không được mặc nhiên nghĩ external label `prod-a` sẽ ghi đè nó. Hãy xác định label contract, tránh tạo các chuỗi có cluster label mâu thuẫn.

### 5.3. Một nguồn nhiều namespaces, chỉ gửi namespaces cho phép

```yaml
remote_write:
  - name: platform_namespaces
    url: https://platform.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [namespace]
        regex: 'payments|checkout|observability'
```

Không nên chỉ nhìn `namespace` rồi suy rằng việc lọc này là **hàng rào bảo mật multi-tenant**. Nếu có metrics từ tenant A bị gắn nhãn sai thành namespace payments, nó có thể được gửi nhầm. Bảo mật tenant còn cần authentication, network policy, authorization/RBAC, bảo vệ secrets và tách đường ingest ở receiver.

### 5.4. Sao chép namespace từ Kubernetes discovery

Một cấu hình minh họa một scrape job có Kubernetes Pod SD:

```yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      # Chỉ nên giữ những Pods thật sự có endpoint /metrics phù hợp.
      - action: keep
        source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: 'true'

      # Lưu namespace thành nhãn thông thường trước khi scrape.
      - action: replace
        source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      - action: replace
        source_labels: [__meta_kubernetes_pod_name]
        target_label: pod

remote_write:
  - name: scoped_remote
    url: https://scoped.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [namespace]
        regex: 'payments|checkout'
```

Đây là **một phần cấu hình minh họa**, chưa phải cấu hình production đầy đủ cho Pod scrape: còn cần cân nhắc ports, scrape scheme/path, service discovery permissions, relabeling endpoint, TLS, target cardinality, security và các annotations thực tế.

Sơ đồ nhãn:

```text
Kubernetes SD:
  __meta_kubernetes_namespace="payments"
       │
       ▼  relabel_configs
  namespace="payments"
       │
       ▼  scrape + local ingest
  http_requests_total{namespace="payments",...}
       │
       ▼  write_relabel_configs
  được giữ để gửi remote
```

Nếu không có bước copy sang nhãn `namespace` trước ingestion, source label `__meta_kubernetes_namespace` thường **không có ở write relabel stage**, dẫn tới mọi samples bị loại khi `keep regex='payments|checkout'`.

### 5.5. Tenant id: phải phân biệt labels dữ liệu với quyền truy cập

Giả sử metrics có `tenant="acme"`, `tenant="globex"`. Bạn tạo hai remote endpoints:

```yaml
remote_write:
  - name: acme_backend
    url: https://acme.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [tenant]
        regex: acme

  - name: globex_backend
    url: https://globex.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [tenant]
        regex: globex
```

Kỹ thuật trên giới hạn samples được gửi theo **giá trị label**; nó **không chứng minh an toàn cô lập tenant** nếu metrics có nhãn sai, labels bị override hoặc các remote credentials có quyền vượt tenant. Nếu có yêu cầu cô lập dữ liệu theo hợp đồng/pháp lý, dùng các ranh giới rõ ràng ở sender, credential, receiver và policy review.

### 5.6. Khi không phải metrics nào cũng có `namespace`

`up` của static jobs, metrics Node Exporter và self-monitoring Prometheus có thể **không có namespace**. Nếu lọc toàn bộ remote theo `namespace=~"payments|checkout"`, chúng bị loại, khiến remote mất lớp tín hiệu **scrape health**.

Có ba lựa chọn thiết kế:

1. **Không gửi** loại metrics global này sang backend namespace-scoped, nhưng vẫn quan sát chúng trên local hoặc backend vận hành riêng.
2. Gán một nhãn phân loại hợp lệ ở **scrape stage** cho những targets cần remote, rồi thay điều kiện lọc theo nhãn đó.
3. Dùng **remote_write thứ hai** dành cho health/platform metrics, với allowlist metric name/job riêng.

Đừng chọn regex `.*` để “cho qua trường hợp namespace vắng” nếu mục tiêu đang là allowlist nghiêm ngặt; như vậy bạn đã làm chính sách mất ý nghĩa.

## 6. Lọc theo tên metric và giữ đủ metric family

### 6.1. `__name__` cho Counter và Gauge

```yaml
write_relabel_configs:
  - action: keep
    source_labels: [__name__]
    regex: 'up|http_requests_total|node_memory_MemAvailable_bytes'
```

Đây là danh sách chính xác ba tên metric (cho mọi series khớp các tên này nếu không có quy tắc khác). **Không** dựa vào tên một metric để suy rằng bạn cũng đã giữ tất cả measurements cần tính SLO.

### 6.2. Classic histogram là **nhiều metric names**

Một classic histogram duration thường phát:

```text
http_request_duration_seconds_bucket{le="0.1",...}
http_request_duration_seconds_bucket{le="0.2",...}
http_request_duration_seconds_bucket{le="+Inf",...}
http_request_duration_seconds_sum{...}
http_request_duration_seconds_count{...}
```

Nếu chỉ giữ `http_request_duration_seconds_bucket`:

- Bạn vẫn có thể tính classic `histogram_quantile()` nếu **đầy đủ buckets**, nhãn `le` và raw samples cần thiết còn nguyên.
- Nhưng bạn không còn `_sum`/`_count` để tính mean latency bằng `rate(_sum)/rate(_count)` hoặc kiểm tra request counts.
- Người khác có thể tưởng toàn bộ histogram family đã được chuyển remote.

Để giữ cả family, dùng:

```yaml
- action: keep
  source_labels: [__name__]
  regex: 'http_request_duration_seconds_(bucket|sum|count)'
```

Để giữ thêm request Counter:

```yaml
- action: keep
  source_labels: [__name__]
  regex: 'http_requests_total|http_request_duration_seconds_(bucket|sum|count)'
```

**Lưu ý:** thông thường không có metric tên `http_request_duration_seconds` với classic histogram; đó có thể là **native histogram** hoặc một metric khác tùy instrumentation/SDK. Không tự áp regex family classic cho native và mong nó có `_bucket`/`le`.

### 6.3. Native histograms và Remote Write 1.0/2.0

Native histogram có thể được biểu diễn như **một sample histogram** dưới tên metric cơ sở thay vì nhiều float series `_bucket`. Khả năng truyền native histograms qua remote write phụ thuộc:

- **Kiểu dữ liệu** và cách Prometheus ingest.
- Sender version và cấu hình `send_native_histograms` khi dùng protocol cũ.
- `protobuf_message` (Remote Write 1.0 vs 2.0), hỗ trợ/đàm phán receiver.
- Backend có chấp nhận native histograms, temporality và exemplars hay không.

Ví dụ nếu local có native histogram tên `http_request_duration_seconds`, allowlist classic family ở trên **sẽ không tự giữ metric cơ sở đó**. Cần thêm đúng tên nếu phải gửi.

```yaml
- action: keep
  source_labels: [__name__]
  regex: 'http_requests_total|http_request_duration_seconds(_(bucket|sum|count))?'
```

Đây chỉ là ví dụ lọc tên, **không có nghĩa receiver tự hỗ trợ cả hai histogram formats**. Hãy xác minh dữ liệu trên remote bằng query, không chỉ xác minh YAML hợp lệ.

### 6.4. Giữ các recording rules dùng cho dashboards/SLO

Một local recording rule:

```yaml
groups:
  - name: api-rollups
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (cluster, job) (
            rate(http_requests_total[5m])
          )
```

Record name có dấu `:`, vẫn có thể lọc qua `__name__`:

```yaml
- action: keep
  source_labels: [__name__]
  regex: 'job:http_requests:rate5m|up'
```

Nếu remote chỉ nhận recorded rate nhưng không nhận raw `http_requests_total`, Grafana remote có thể vẽ rate theo job, **nhưng không drill down được** raw status/route/instance nữa. Đây là tradeoff dữ liệu, không phải lỗi Grafana.

### 6.5. Không xóa nhãn `le` nếu còn cần classic quantile

Một classic histogram bucket được nhận diện bởi cả `le` và các nhãn chiều khác. Nếu cấu hình:

```yaml
# PHẢN VÍ DỤ: có nguy cơ phá classic histograms.
- action: labeldrop
  regex: le
```

mọi bucket trong cùng histogram có thể mất **nhãn biên bucket** và trở thành các series có cùng bộ nhãn. Điều này làm mất ý nghĩa để tính `histogram_quantile` và có thể tạo collisions/duplicate samples ở receiver.

Không dùng `labeldrop: le` để giảm cardinality “nhanh”; nếu không cần histogram buckets, loại cả metric family bằng `drop` theo metric name, hoặc tạo recording metrics aggregate phù hợp và gửi chúng.

### 6.6. Histogram families và exemplars: dự toán chi phí theo dữ liệu thật

Một histogram có nhiều buckets, mỗi bucket đi với labels như `route`, `status`, `instance` sẽ tạo nhiều series. Lọc có thể giảm dữ liệu gửi remote đáng kể, nhưng cân nhắc:

- Remote SLO thật sự cần p95/p99 ở cấp nào?
- Có giữ đủ `_bucket`, `le` và `_sum`/`_count` cho nhu cầu drilldown không?
- Exemplars (nếu dùng) có được sender/receiver cấu hình gửi không?
- Tại remote, có chỉ giữ aggregates trong khi dữ liệu raw còn cục bộ để debug ngắn hạn được không?

**Không giả định** mọi histogram đều classic hoặc mọi remote backend xử lý giống nhau; đo thực tế qua protocol đang dùng.

## 7. Biến đổi labels bằng `replace`, `labeldrop` và `labelkeep`

### 7.1. `replace` để chuẩn hóa nhãn **trên nhánh remote**

```yaml
remote_write:
  - name: standardized_remote
    url: https://standard.example.invalid/api/v1/write
    write_relabel_configs:
      - action: replace
        source_labels: [environment]
        regex: prod
        target_label: environment
        replacement: production

      - action: keep
        source_labels: [environment]
        regex: production
```

Sample local:

```text
http_requests_total{job="api",environment="prod"} 1200
```

trong nhánh remote có thể mang:

```text
http_requests_total{job="api",environment="production"} 1200
```

**Local sample không bị đổi** thành `production` bởi write relabeling. Điều đó có thể gây khác biệt khi so query local và remote theo label, nên cần ghi rõ trong contract và áp dụng nhất quán giữa replicas.

### 7.2. Capture groups và `replacement`

Giả sử label `namespace` có dạng `prod-payments`, muốn tạo nhãn mới `team` là `payments`:

```yaml
- action: replace
  source_labels: [namespace]
  regex: 'prod-(.+)'
  target_label: team
  replacement: '$1'
```

Với `namespace="prod-payments"`, capture `(.+)` là `payments`. Với `namespace="staging-payments"` không match, rule không tạo hoặc sửa `team`.

**Đây không phải phương án tin cậy để phân quyền team** vì tên namespace có thể thay đổi và không phải cơ sở xác thực. Chỉ dùng như nhãn trình bày khi ownership mapping được kiểm chứng.

### 7.3. `labeldrop` chọn **tên nhãn**, không chọn giá trị nhãn

```yaml
- action: labeldrop
  regex: 'pod_uid|container_id'
```

Rule này loại khỏi bộ nhãn remote **hai label keys** `pod_uid` và `container_id` nếu chúng tồn tại. Nó **không** có nghĩa “drop những samples có `pod_uid` bằng một giá trị cụ thể”.

Ngược lại, muốn loại những samples từ một namespace:

```yaml
- action: drop
  source_labels: [namespace]
  regex: experiments
```

Hai thao tác giải quyết **hai bài toán rất khác nhau**.

### 7.4. Xóa nhãn có thể gây **trùng identity**

Giả sử local có:

```text
http_requests_total{job="api",instance="api-1:8080",pod_uid="uid-1"} 100
http_requests_total{job="api",instance="api-1:8080",pod_uid="uid-2"} 200
```

Nếu cả hai series có timestamps trùng nhau và chỉ khác `pod_uid`, rồi `labeldrop: pod_uid`, cả hai sẽ thành:

```text
http_requests_total{job="api",instance="api-1:8080"} ...
```

Remote receiver không còn phân biệt hai nguồn. Có thể phát sinh lỗi duplicate/out-of-order samples hoặc dữ liệu không còn đúng. **labeldrop không cộng số liệu lại**; nó chỉ xóa nhãn. Đặc biệt nguy hiểm nếu đang gửi counters từ nhiều Pods và muốn “tổng theo service”.

Nếu mục tiêu là tổng request/giây theo service, hãy tạo recording rule đúng:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

Sau đó gửi **recorded series đã được tổng hợp**. Không xóa instance/pod labels rồi tưởng backend tự `sum`.

### 7.5. `labelkeep` giữ một tập tên nhãn được chỉ định

```yaml
# PHẢN VÍ DỤ nguy hiểm nếu metric còn cần các nhãn khác:
- action: labelkeep
  regex: '__name__|job|cluster|replica'
```

Rule sẽ **loại tất cả label keys không khớp danh sách**. Trong hệ thống có nhiều instances cùng job, nó có thể xóa `instance`, khiến nhiều time series trở thành cùng identity.

Nếu có histogram, nó cũng xóa `le`, làm hỏng classic buckets. Nếu có tenant, nó có thể xóa `tenant` và trộn số liệu giữa tenants. Vì vậy `labelkeep` **đòi hỏi inventory nhãn và kiểm thử collisions kỹ hơn** nhiều so với lọc sample bằng `keep`/`drop`.

### 7.6. Bảng phân biệt thao tác

| Thao tác | Match theo | Sửa hoặc bỏ cái gì? | Rủi ro |
|---|---|---|---|
| `keep` | Giá trị nối từ `source_labels` | Bỏ sample **nếu không match** | Có thể drop toàn bộ remote vì nhãn thiếu/regex quá chặt. |
| `drop` | Giá trị nối từ `source_labels` | Bỏ sample **nếu match** | Có thể loại thiếu metrics thiết yếu. |
| `replace` | Giá trị nối từ `source_labels` | Tạo/đổi một `target_label` | Có thể thay identity, tạo collisions hoặc sai tenant. |
| `labeldrop` | **Tên mọi nhãn** | Loại keys match regex | Mất uniqueness, bỏ `le`/tenant/replica. |
| `labelkeep` | **Tên mọi nhãn** | Chỉ giữ keys match regex | Rất dễ xóa nhãn định danh quan trọng. |
| `hashmod` | Giá trị nối của `source_labels` | Ghi modulus kết quả hash vào label | Có thể đổi partition/ownership nếu key thay đổi. |

Mọi rules chỉ áp dụng cho **remote branch tương ứng**. Local TSDB vẫn giữ các labels gốc trước write relabeling.

### 7.7. `hashmod` để chia remote traffic — cần khác với allowlist đơn giản

Một mô hình sharding minh họa:

```yaml
write_relabel_configs:
  - action: hashmod
    source_labels: [cluster, namespace, job, instance]
    separator: ';'
    modulus: 2
    target_label: __tmp_shard

  - action: keep
    source_labels: [__tmp_shard]
    regex: '0'
```

Ý tưởng: cùng một identity key được hash ra một trong hai buckets; nhánh này chỉ nhận bucket 0. Để làm shard 1, dùng rule `regex: '1'` trong remote write entry khác.

**Cảnh báo thiết kế:**

- Không dùng cơ chế này nếu receiver có nhiệm vụ giữ **mọi metrics** nhưng chưa có shard khác thu nửa còn lại.
- Key thiếu/không nhất quán làm distribution lệch; thay hash key/modulus có thể làm series chuyển shard, phá đường query và history.
- `__tmp_shard` là nhãn tạm do bạn tạo; cần làm sạch ở cuối nếu nó không được phép xuất hiện ở backend, **và phải kiểm thử compatibility với phiên bản relabel implementation**.
- Một số hệ thống remote storage đã tự shard/replicate; đừng tự phân tuyến samples từ sender khi không có yêu cầu rõ ràng.

Đây là ứng dụng nâng cao của relabeling, **không phải lựa chọn mặc định** để giảm chi phí.

## 8. Hai remote endpoints với chính sách khác nhau

### 8.1. Gửi SLO metrics đến backend dài hạn, debug metrics tới backend khác

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-a
    replica: prom-a

remote_write:
  - name: slo_long_term
    url: https://slo-store.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [__name__]
        regex: 'job:http_requests:rate5m|job:http_5xx:ratio_rate5m|up'

  - name: infra_diagnostics
    url: https://infra-store.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [job]
        regex: 'node|prometheus'

      - action: drop
        source_labels: [__name__]
        regex: 'debug_.*'
```

Kết quả:

- Endpoint `slo_long_term` nhận **một tập metric names được chọn** bất kể job, miễn matching name và các điều kiện khác (nếu có).
- Endpoint `infra_diagnostics` nhận những series có job node/prometheus, ngoại trừ debug metrics.
- Một series có thể được gửi tới **cả hai**, **một** hoặc **không endpoint nào**.
- Local TSDB không bị ảnh hưởng bởi chính sách write relabel của từng endpoint.

Trong ví dụ, `job:http_5xx:ratio_rate5m` là **recorded metric minh họa**, chỉ tồn tại nếu rules thật sự tạo ra nó.

### 8.2. Bảng định tuyến kiểm chứng

| Series ví dụ | SLO store | Infra store | Lý do |
|---|---|---|---|
| `job:http_requests:rate5m{job="api"}` | Có | Không | Tên trong allowlist SLO, job api không nằm trong infra. |
| `up{job="node"}` | Có | Có | Trong SLO name allowlist và infra job allowlist. |
| `node_cpu_seconds_total{job="node"}` | Không | Có | Chỉ infra job khớp. |
| `process_resident_memory_bytes{job="prometheus"}` | Không | Có | Không bị deny `debug_*`, job phù hợp. |
| `debug_cache_entries{job="node"}` | Không | Không | Infra denylist, SLO metric name không khớp. |
| `http_requests_total{job="api"}` | Không | Không | Chỉ có local nếu không endpoint nào gửi raw Counter. |

**Tổng lượng gửi** không đơn giản bằng tổng unique series ở local, vì series có thể được sao chép tới nhiều endpoints. Mỗi endpoint có queue, retries và network usage riêng.

### 8.3. Endpoint không có `write_relabel_configs`

```yaml
remote_write:
  - name: full_backup_remote
    url: https://full.example.invalid/api/v1/write

  - name: cost_reduced_remote
    url: https://compact.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [__name__]
        regex: 'up|job:http_requests:rate5m'
```

Endpoint đầu **không lọc bằng write relabel** nên sẽ nhận các samples có thể gửi theo cấu hình/capabilities của remote write. Endpoint thứ hai chỉ nhận allowlist.

Không nên xem `remote_write` thứ nhất là **backup** có RPO/RTO được bảo đảm chỉ vì nó nhận toàn bộ samples. Muốn sao lưu/DR phải xác minh độ bền, retry window, retention, receiver health và quy trình restore.

### 8.4. Không “sao chép ngược” samples về local bằng remote write

`remote_write` là **đường gửi**, không phải đường đọc. Khi bạn loại một sample khỏi endpoint SLO, nó vẫn có local và có thể có ở endpoint infra. Nhưng điều đó **không khiến SLO backend tự truy cập lại TSDB local** để lấy sample bị bỏ.

`remote_read` (nếu cấu hình) là cơ chế khác, và các backend global query/Thanos-like/remote_read có semantics riêng. Đừng suy rằng thêm `remote_read` tự hoàn thành các gaps do write relabel drop trong backend đã nhận.

## 9. Lọc remote có giải quyết cardinality và chi phí hay không?

### 9.1. Ba ngân sách cần đo riêng

| Ngân sách | Phát sinh ở đâu? | `write_relabel_configs` giúp mức nào? |
|---|---|---|
| **Local Head/WAL/blocks** | Prometheus khi scrape, rules và ingest | **Không giảm ingestion local** của những samples đã có. |
| **Remote-write CPU/RAM/queue/network** | Sender đọc WAL, relabel, xếp shard queue và gửi HTTP | Giảm số samples đi tiếp có thể giúp network/queue, nhưng việc đọc WAL/series metadata vẫn có overhead. |
| **Remote ingest/storage/billing** | Receiver tạo index, blocks và lưu samples | **Có thể giảm đáng kể**, tùy cách tính phí và loại samples/metadata thực tế được nhận. |

Một metric có labels cardinality cao đã được ghi vào local TSDB sẽ không tự biến mất ở local chỉ vì bị drop trước remote. Nếu áp dụng lọc **từ bây giờ**, dữ liệu cũ ở remote cũng **không tự được xóa**; retention/xóa lịch sử ở receiver là một chính sách riêng.

### 9.2. Ước lượng sample volume trước và sau lọc

Giả sử:

```text
Local ingestion: 80,000 samples/s
  - API SLO metrics:         12,000/s
  - Node infra metrics:      18,000/s
  - High-cardinality debug:  35,000/s
  - Các metrics khác:        15,000/s
```

Nếu remote chỉ gửi SLO + infra, số samples gửi kỳ vọng khoảng **30.000/s**, so với 80.000/s local. Trong một ngày:

```text
80,000 × 86,400 = 6,912,000,000 local samples/day
30,000 × 86,400 = 2,592,000,000 remote samples/day
Giảm dự kiến: ~62.5% sample volume trên một remote destination
```

Đây là **giả định tính toán**, không phải số đã đo trên hệ thống. Thực tế còn gồm:

- Histogram samples và overhead phụ thuộc format.
- Metadata/exemplars/created timestamps có cơ chế gửi riêng theo protocol.
- Retries/duplicate requests và receiver dedup.
- Recording rules tạo thêm samples.
- Thời gian giữ local/remote khác nhau.
- Sự thay đổi label cardinality trong ngày.

Không suy rằng **chi phí remote giảm đúng 62,5%**; nhiều nhà cung cấp tính theo active series, ingest volume, retention, queries và phân tầng storage.

### 9.3. Giảm samples/s khác giảm active series

Một rule có thể giảm samples/s nhưng không giảm tương ứng **số unique label sets** nhận ở remote, chẳng hạn nó giữ một sample/series với nhịp thấp hơn. Ngược lại, loại trọn một metric family có hàng triệu tổ hợp labels có thể giảm active series rất mạnh.

Khi lập chính sách, đo cả:

1. **Samples/sec:** dữ liệu gửi/giây.
2. **Active series:** số bộ nhãn hiện hành trên remote.
3. **Series churn:** số bộ nhãn mới theo giờ/ngày.
4. **Wire bytes:** bytes nén gửi qua mạng.
5. **Số queries và số lượng mẫu phải scan** ở remote.

### 9.4. Đừng biến cost optimization thành mất SLO

Ví dụ xóa `http_request_duration_seconds_bucket` để tiết kiệm trong khi SLO latency p95 remote cần histogram thì dashboard/alerts remote mất khả năng tính p95. Cần xác định:

- Những PromQL expressions nào chạy **trên remote**?
- Có cần raw Counter, classic buckets, native histograms, hay chỉ recorded aggregate?
- Có giữ labels `cluster,service,le` hoặc tenant để phân tích chính xác?
- Có cần đối chiếu qua Grafana/Alertmanager khi local Prometheus chết?

Nên giữ **một hợp đồng dữ liệu ít nhất để đáp ứng SLO và điều tra sự cố**, không đơn thuần drop nhiều nhất có thể.

## 10. HA Prometheus và nhãn `replica`: lỗi dễ gây double count

### 10.1. Hai replicas cùng scrape một tập targets

```text
Prometheus A: cluster=prod-a, replica=prom-a
Prometheus B: cluster=prod-a, replica=prom-b
                         │
                         ▼
                   Remote receiver
                         │
                         ▼
                Global query / Grafana
```

Hai Prometheus có TSDB local riêng, mỗi instance scrape cùng targets để giảm nguy cơ mất dữ liệu khi một replica chết. Dữ liệu tới remote mang một **label replica** (nếu external labels được gắn đúng trên đường remote).

Nếu remote query thực hiện:

```promql
sum(rate(http_requests_total[5m]))
```

trên cả hai replicas mà không có dedup, tổng traffic có thể bị **đếm hai lần**. Xóa `replica` trong Grafana legend **không** làm dữ liệu được deduplicate.

### 10.2. Không `labeldrop: replica` như “cách dedup nhanh”

```yaml
# PHẢN VÍ DỤ: không phải cơ chế HA dedup.
- action: labeldrop
  regex: replica
```

Hai input streams:

```text
http_requests_total{cluster="prod-a",job="api",replica="prom-a"} ...
http_requests_total{cluster="prod-a",job="api",replica="prom-b"} ...
```

sau khi bỏ label có thể trùng identity, khiến receiver thấy các samples từ hai writers với timestamps khác nhau hoặc trùng và có nguy cơ nhận lỗi out-of-order/duplicate. **Không có phép tổng hợp hay thuật toán chọn sample tốt hơn** chỉ từ việc bỏ nhãn.

Nếu backend có HA dedup protocol hoặc query layer hiểu external labels, cấu hình **đúng cơ chế của backend**. Ví dụ dedup ở query layer cần biết cluster/replica labels và các giả định về timestamp; không tự xóa chúng tại sender.

### 10.3. `replica` có thể cần ở cả hai phía

Một remote backend lưu trữ từng replica riêng, sau đó query layer dedup theo `replica`; một backend khác có thể nhận samples qua HA ingestion dedup trước khi lưu. Cách triển khai phụ thuộc provider. Vì vậy:

- Kiểm tra backend **có hỗ trợ HA dedup không**.
- Kiểm tra nhãn `cluster` và `replica` được gắn ở đâu.
- Kiểm tra có một hay hai writers cùng gửi cùng series identity.
- Nếu dùng `write_relabel_configs` để lọc theo replica, giải thích vì sao loại một replica khỏi remote vẫn đáp ứng HA.
- Thử outage một replica trong lab, xác minh remote không xuất hiện gap ngoài SLA.

### 10.4. Lọc theo replica có thể triệt tiêu lợi ích HA

```yaml
write_relabel_configs:
  - action: keep
    source_labels: [replica]
    regex: prom-a
```

Nếu cả A/B dùng cùng cấu hình và external labels khác nhau, rule giữ **chỉ samples của A**. Khi A hỏng, B còn scrape local nhưng **không gửi remote**, nên remote mất nguồn dự phòng. Không viết một rule như thế nếu mục tiêu là remote ingestion HA.

### 10.5. Multi-tenant và HA trùng nhãn

Không xóa `tenant`, `cluster` hoặc `namespace` nếu các nhãn này cần xác định uniqueness/ownership. Hai môi trường có thể dùng cùng tên `job="api"` và `instance="10.0.0.4:8080"`; bỏ `cluster` khiến chúng thành cùng identity.

Những labels được coi là “metadata thừa” ở một dashboard có thể là **khóa phân vùng thiết yếu** ở remote backend.

## 11. Remote-write queue, WAL và giám sát sức khỏe đường gửi

### 11.1. Luồng queue

```mermaid
flowchart LR
  A["Local TSDB WAL"] --> B["Remote-write WAL reader"]
  B --> C["Per-remote sample selection / relabel"]
  C --> D["Queue shards"]
  D --> E["Batch + HTTP + retry"]
  E --> F["Remote endpoint"]
```

Mỗi remote destination quản lý queue/đường gửi của chính nó. Theo tài liệu Prometheus Remote write tuning:

- WAL reader đọc samples mới để chuẩn bị gửi.
- Samples được đưa tới nhiều shards để gửi song song.
- Nếu một shard bị nghẽn và queue đầy, việc đọc WAL vào shards có thể bị chặn, sinh backlog.
- Khi remote outage kéo dài quá giới hạn dữ liệu WAL còn giữ, **những mẫu chưa gửi có thể mất**, không có cam kết vô hạn rằng mọi mẫu rồi sẽ được replay.

Vì vậy phải phân biệt **drop có chủ đích theo relabel** với **mất dữ liệu không mong muốn do queue/receiver errors**.

### 11.2. Các metrics quan sát cơ bản

Kiểm tra tên metric và labels trên `/metrics` của **phiên bản Prometheus đang chạy**:

```promql
# Số mẫu còn đợi trong remote-write shards:
prometheus_remote_storage_samples_pending

# Số mẫu đã gửi thành công (counter):
rate(prometheus_remote_storage_succeeded_samples_total[5m])

# Số lần gửi thất bại/retry (counters, theo phiên bản):
rate(prometheus_remote_storage_failed_samples_total[5m])
rate(prometheus_remote_storage_retried_samples_total[5m])

# Số mẫu bị drop trước khi gửi, có thể có reason label:
rate(prometheus_remote_storage_samples_dropped_total[5m])

# Tốc độ bytes nén được gửi:
rate(prometheus_remote_storage_bytes_total[5m])

# Số shards hoạt động:
prometheus_remote_storage_shards
prometheus_remote_storage_shards_desired
```

**Quan trọng:** các tên metric remote storage thay đổi qua các phiên bản; một số exporters/bản cũ dùng `samples_total`, `samples_failed_total`, `samples_dropped_total` khác nhau và labels `remote_name`/`url`/`reason`. Những biểu thức ở trên là **gợi ý điều tra**, không phải khẳng định mọi phiên bản đều xuất chính xác tên đó.

### 11.3. “Dữ liệu bị drop” có nhiều nguyên nhân

Trong một số phiên bản Prometheus, metric `prometheus_remote_storage_samples_dropped_total` có nhãn `reason`, chẳng hạn nhóm reason liên quan relabel hoặc samples quá cũ. Đừng lấy tổng dropped samples rồi kết luận “có lỗi”: sau một allowlist mới, **drop theo relabel tăng là kết quả mong muốn**.

Phân loại:

| Tín hiệu | Có thể là bình thường? | Cần kiểm tra |
|---|---|---|
| Dropped do `write_relabel_configs` | **Có** khi đúng allowlist/denylist | Mẫu có được giữ theo contract không? |
| Drop do WAL reference/too old | Thường **không mong muốn** | Queue lag, outage, restart, retention/retry window. |
| Failed sends tăng | Không nếu kéo dài | Receiver 4xx/5xx, auth, network, quotas. |
| Retries tăng | Có thể ngắn hạn | Tần suất, queue backlog và giới hạn retry. |
| Pending samples tăng liên tục | Không nếu kéo dài | Sender CPU/RAM, shards, remote ingestion throughput. |
| Remote query không có series | Có thể do filter **hoặc** lỗi | So local labels, config effective, receiver query. |

### 11.4. Remote queue lag bằng timestamps

Khi Prometheus xuất metrics tương ứng:

```promql
# Mốc gần nhất đã gửi thành công qua queue, dạng Unix seconds.
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Một biểu thức thường dùng để quan sát **tuổi sample được gửi cuối**:

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

**Thận trọng:** một nhánh lọc rất chặt có thể **không có samples hợp lệ để gửi** trong một khoảng thời gian dài. Khi đó tuổi timestamp lớn không nhất thiết do queue lỗi. Cần so với dòng samples **kỳ vọng sau lọc**, không chỉ so với tổng ingestion local.

Nếu dùng metric queue highest timestamp và highest timestamp received, có thể so khoảng trễ **đầu vào → đầu ra** ở chính endpoint, nhưng loại metric/name và nhãn phụ thuộc version.

### 11.5. WAL không phải buffer vô hạn

Theo tài liệu remote-write tuning, một outage dài có thể làm sender mất những samples chưa gửi khi WAL được checkpoint/compaction và dữ liệu cũ không còn cho queue đọc. Không được hứa “remote_write luôn đảm bảo exactly-once delivery” chỉ vì có WAL và retries.

Muốn định lượng khả năng chịu outage, cần biết:

- Mức ingest local và mức filter được giữ.
- WAL/Head retention và khả năng queue phục hồi.
- Số shards, capacity, retry behavior.
- Receiver rate limit/quota, network và backpressure.
- Nếu receiver yêu cầu sorted samples, nguy cơ out-of-order sau thay đổi nhãn/dedup.

**Lọc để giảm traffic không sửa được receiver bị lỗi auth/TLS.** Đừng che nguyên nhân bằng cách drop 99% metrics chỉ để queue tạm ngừng tăng.

### 11.6. Bảng theo dõi tối thiểu mỗi endpoint

| Panel/alert | Đơn vị | Điều cần hiểu |
|---|---|---|
| In samples/s vs successfully sent samples/s | Samples/s | Kỳ vọng theo bộ lọc; không buộc sent bằng total local ingest. |
| Dropped by reason | Samples/s | Intentional relabel hay data loss? |
| Samples pending | Samples | Queue có tắc? |
| Latest sent sample age | Seconds | Đích có nhận mẫu gần đây không, với điều kiện có mẫu được chọn. |
| Failed/retried samples rate | Samples/s | Lỗi endpoint/protocol/network? |
| Compressed bytes/s | Bytes/s | Dự toán network cost. |
| Shard desired/current | Shards | Có nghẽn throughput không? |
| Remote query presence | Boolean hoặc series count | Bộ metric contract có thực sự tới đích? |

Không đặt một alert “sent samples < local ingested samples” nếu **chủ đích lọc** 70% dữ liệu: nó sẽ cảnh báo liên tục dù pipeline đúng.

## 12. Xác minh bộ lọc trước khi gửi dữ liệu thật

### 12.1. `promtool check config` — kiểm tra cú pháp, không kiểm tra ý định

Giả sử bạn đã lưu cấu hình minh họa thành `prometheus.yml`:

```bash
promtool check config prometheus.yml
```

Lệnh giúp kiểm tra schema và cú pháp của cấu hình Prometheus (và tài nguyên liên quan theo chế độ). Nó **không thể biết**:

- `job` trên runtime là `api` hay `api-server`.
- Các metrics thuộc backend đích có cần `le` hay không.
- Regex có bỏ hết samples vì external label không tồn tại không.
- Receiver hỗ trợ Remote Write 1.0 hay 2.0 không.
- Credential/TLS/namespace/tenant policy ở receiver có hợp lệ không.
- Hai input series có trở thành cùng identity sau `labeldrop` không.

Một file YAML **hợp lệ** vẫn có thể gửi **0 samples** hoặc làm trùng nhãn trên remote.

### 12.2. Không dùng `promtool test rules` để kiểm tra `write_relabel_configs`

`promtool test rules` là công cụ unit test **recording/alerting rules**. Nó **không phải** bộ mô phỏng đường remote write theo `remote_write[].write_relabel_configs`, và không chứng minh sample nào được chuyển tới receiver.

Tương tự, `promtool check service-discovery` hỗ trợ phân tích **target discovery và target relabeling** của một scrape job, chứ không thay thế test kết quả remote write post-ingestion.

Để kiểm tra write relabeling **thực tế**, dùng môi trường thử nghiệm với:

1. Một Prometheus test đã cấu hình bộ lọc.
2. Một remote-write receiver test có thể nhận và query samples.
3. Một tập series đầu vào được tạo có chủ đích, bao gồm **case khớp**, **không khớp**, **nhãn thiếu** và **collision**.
4. Bản so sánh local query, receiver query và metrics remote-write queue.

### 12.3. Ma trận test input/expected output

Ví dụ bộ lọc:

```yaml
write_relabel_configs:
  - action: keep
    source_labels: [environment]
    regex: production

  - action: keep
    source_labels: [job]
    regex: 'api|node'

  - action: drop
    source_labels: [__name__]
    regex: 'go_.*'
```

Kiểm thử:

| `__name__` | `environment` | `job` | Remote expected? |
|---|---|---|---|
| `http_requests_total` | production | api | **Có** |
| `node_memory_MemAvailable_bytes` | production | node | **Có** |
| `go_gc_duration_seconds` | production | api | **Không**, bị drop ở cuối |
| `http_requests_total` | staging | api | **Không**, environment |
| `http_requests_total` | production | billing | **Không**, job |
| `up` | không có | node | **Không**, thiếu environment |
| `http_requests_total` | `production` | thiếu | **Không**, job rỗng |

Khi cả local và receiver query cùng trả một metric, so **labels**, **timestamps** và **giá trị**, không chỉ so có/không có. Với external labels, remote có thể có thêm `cluster/replica` so với local.

### 12.4. Tránh thay đổi nhiều khía cạnh cùng lúc

Trong một rollout, nếu đồng thời đổi:

- Regex allowlist.
- `protobuf_message` Remote Write 1.0 → 2.0.
- `queue_config.max_shards`.
- Receiver endpoint/tenant ID.
- External labels.
- Histogram format.

thì khi mất dữ liệu rất khó cô lập nguyên nhân. Nên thay **một nhóm quyết định có thể đo lường mỗi lần**, giữ baseline metrics trước/sau và kế hoạch rollback.

### 12.5. Tạo canary receiver

Mô hình kiểm thử:

```mermaid
flowchart TD
  A["Prometheus local đang scrape"] --> B["remote_write chính: policy cũ"]
  A --> C["remote_write canary: policy mới"]
  B --> D["Backend production"]
  C --> E["Backend test giới hạn phạm vi"]
  E --> F["Query so sánh label sets và samples"]
```

Trong môi trường có thể triển khai hai destinations, đưa rule mới vào **canary remote** với một tập metrics được chọn và receiver quyền hạn thấp. Sau khi xác minh đủ dữ liệu/chi phí/labels, mới điều chỉnh production route.

**Lưu ý tải:** thêm canary remote_write tạo thêm queue/network/CPU; phải đo tài nguyên Prometheus. Nếu môi trường không cho phép nhiều remote entries, có thể dùng một Prometheus **test riêng** scrape fake targets và gửi receiver lab.

### 12.6. Dùng Prometheus API xem config hiệu lực

```bash
# Cấu hình đã tải và được chấp nhận ở một Prometheus lab.
curl -fsS http://localhost:9090/api/v1/status/config

# Flags, version và targets để kiểm tra môi trường.
curl -fsS http://localhost:9090/api/v1/status/flags
curl -fsS http://localhost:9090/api/v1/targets
```

Xác minh rule **đúng remote entry** và **đúng thứ tự**; đừng chỉ kiểm tra file bạn vừa chỉnh nếu server chưa reload, Helm/Operator chưa reconcile hoặc server đang chạy config path khác.

Khi reload với API `/-/reload`, phải bật `--web.enable-lifecycle` và bảo vệ endpoint quản trị; không expose ra mạng công cộng:

```bash
# Chỉ ví dụ cho Prometheus lab có quản trị được ủy quyền.
curl -X POST http://localhost:9090/-/reload
```

Ngay sau reload, kiểm tra logs/effective config và sender metrics. Nếu config sai, Prometheus thường từ chối áp config mới, nhưng không nên tin tuyệt đối vào việc UI hiển thị file vừa lưu.

### 12.7. So query local và remote

**Local Prometheus**:

```promql
count by (job, environment) (http_requests_total)

count by (job) (
  node_memory_MemAvailable_bytes
)
```

**Remote backend**:

```promql
count by (job, environment) (http_requests_total)

count by (job) (
  node_memory_MemAvailable_bytes
)
```

So sánh kết quả tại **cùng mốc query** và đúng tenant/backend; lưu ý remote write có thể trễ ingestion, external labels làm bộ nhãn thay đổi, và HA replicas có thể tạo duplicate series. Nếu metric bị lọc có chủ đích, **local có/remote không có** là expected.

### 12.8. Snapshot kết quả trước/ sau thay đổi

Ghi một bảng nhỏ trong change ticket:

| Chỉ số | Trước | Sau dự kiến | Sau đo thực |
|---|---:|---:|---:|
| Local ingest samples/s | 80.000 | 80.000 | (đo) |
| Remote sent samples/s | 80.000 | 30.000 | (đo) |
| Dropped-by-relabel samples/s | 0 | ~50.000 | (đo) |
| Remote pending | ổn định | ổn định | (đo) |
| SLO required metrics ở remote | đầy đủ | đầy đủ | (query) |
| Unique remote series/tenant | theo baseline | giảm | (đo) |
| Local disk/Head cardinality | theo baseline | tương tự | (đo) |

Đây là **số giả định minh họa**; không dùng bảng này làm tiêu chuẩn tuyệt đối vì metric names, cách tính sample và billing khác theo provider.

## 13. Quy trình rollout an toàn và rollback

### 13.1. Review hợp đồng dữ liệu trước khi thao tác

Tối thiểu phải thống nhất:

- Destination nào sẽ nhận dữ liệu và với quyền hạn gì?
- Metric names/labels nào là **bắt buộc cho SLO, alerts và dashboards**?
- Raw vs recorded metrics — có cần drilldown không?
- Nếu target biến mất, receiver còn đủ `up`/inventory metrics để phát hiện không?
- Có cần giữ classic histogram `le`, `_sum`/`_count`?
- Có yêu cầu retention dài hơn local; mất dữ liệu do drop có thể khôi phục trước khi local hết hạn không?
- Nguồn nào là authoritative cho `environment`, `cluster` và `tenant`?
- Ai phê duyệt việc dữ liệu không còn được gửi tới remote?

### 13.2. Trình tự triển khai đề xuất

1. **Inventory:** liệt kê các queries/alerts/consumers đang dùng remote backend.
2. **Baseline:** đo local ingestion, remote sent/pending/dropped/retries, remote query presence.
3. **Define policy:** chọn allowlist hay denylist, ghi lý do giữ/bỏ từng nhóm.
4. **Review labels:** kiểm tra `__name__`, external labels, identity keys và regex cho nhãn thiếu.
5. **Validate syntax:** chạy `promtool check config` trên đúng config candidate.
6. **Run controlled test:** gửi tới receiver lab/canary, kiểm tra ma trận input/output.
7. **Staged rollout:** triển khai một subset sender hoặc endpoint khi kiến trúc cho phép.
8. **Observe:** theo dõi 5–30 phút đầu và nhiều giờ sau để phát hiện thay đổi trong workload theo lịch.
9. **Compare:** xem local và remote queries tại cùng timestamp, tính toán mức giảm volume.
10. **Document:** cập nhật dashboards, recording rules và runbook để phản ánh chính sách data contract.
11. **Rollback khi cần:** quay lại config trước đó qua quy trình đổi cấu hình được quản lý; xác minh sender metrics/receiver.
12. **Review gaps:** mọi samples đã bị lọc khi policy sai **không tự được “gửi bù”** chỉ bằng rollback.

### 13.3. Rollback không khôi phục lịch sử đã bị lọc

Giả sử từ 12:00 đến 13:00, một `keep` sai làm SLO backend không nhận `job:http_requests:rate5m`. Đến 13:05 bạn sửa config để gửi lại:

- Từ lúc policy mới có hiệu lực, những samples phù hợp **có thể tiếp tục được gửi**.
- Những samples đã bị `write_relabel_configs` drop trong 12:00–13:00 thường **không tự phát lại** vì WAL reader đã xử lý/loại chúng.
- Local TSDB vẫn có chúng cho đến khi local retention hết; việc backfill (nếu khả thi) cần quy trình riêng theo receiver/provider, format, identity và timestamp.

**Không khẳng định “rollback là đủ để khôi phục dữ liệu”**. Khi thay đổi bộ lọc remote, phải có cả kế hoạch rollback và đánh giá **rủi ro lịch sử dữ liệu bị mất ở remote**.

### 13.4. Cách ứng phó khi canary báo dữ liệu thiếu

1. Kiểm tra remote backend có nhận **bất kỳ metric** nào trong khoảng thử không.
2. Kiểm tra `remote_write.name`, URL, xác thực và TLS.
3. So sánh labels local với labels **sau external labels** (nếu có thể quan sát từ receiver).
4. Đọc từng `keep` theo thứ tự; không giả định các rules là OR.
5. Đảm bảo `__name__` allowlist chứa đúng metric names, bao gồm histogram family.
6. Đảm bảo không drop `cluster,tenant,replica,le,instance` gây collision.
7. Kiểm tra pending/retries/failed và `reason` của dropped metrics để phân biệt lọc chủ đích với transport errors.
8. Nếu không xác định được nguyên nhân, rollback trong thời gian đã quy định và ghi nhận khoảng remote gap.

### 13.5. Kế hoạch thay đổi phải có owner

Đặt người chịu trách nhiệm cho:

- **Sender policy** và version của config.
- **Remote receiver** (tenant/namespace/retention).
- **Dashboard/SLO consumers**.
- **Rollback và quan sát sự cố**.
- **Bảo mật credentials** (không đưa token vào Markdown/commit công khai).

Không nên để một team tối ưu chi phí remote mà không biết team khác đang dùng remote data cho alerts production.

## 14. An toàn bảo mật và các giới hạn của relabel filtering

### 14.1. Lọc theo nhãn không phải chứng thực tenant

`write_relabel_configs` là **hành vi chọn/lược data theo labels**, không xác minh người dùng hay nguồn gốc logic của từng mẫu. Một exporter hoặc pipeline có thể xuất nhãn `tenant` không đúng, và một `replace` cũng có thể vô tình chuyển dữ liệu sang sai tenant.

Với yêu cầu phân quyền:

- Sử dụng URL/credential khác cho từng tenant khi cần.
- Buộc receiver kiểm tra authorization và enforce tenant boundary.
- Giới hạn quyền của sender; tránh một token có thể ghi vào mọi tenant nếu không cần.
- Đảm bảo TLS và quản trị certificate/secret rotation.
- Dùng policy kiểm chứng mapping giữa scrape targets, namespace/cluster và tenant.

### 14.2. Không coi labeldrop là công cụ che dữ liệu nhạy cảm tuyệt đối

Giả sử sample có `user_email` hoặc `customer_id` trong labels. Xóa chúng ở write relabeling có thể ngăn gửi các label keys đó đến một endpoint, nhưng:

- Chúng **đã có trong local TSDB và WAL**.
- Có thể đã bị gửi tới endpoint khác, backup hoặc logs.
- Các labels mới có thể được exporter thêm sau đó.
- Dữ liệu nhạy cảm không nên được đặt trong metric labels ngay từ đầu.

Hướng đúng là **thiết kế instrumentation không phát thông tin nhạy cảm/high-cardinality**, kết hợp RBAC, audit và data retention. Relabel tại remote chỉ là một lớp kiểm soát bổ sung.

### 14.3. Không drop critical health metrics vô tình

Nếu remote còn là nguồn alerting của đội SRE, đừng loại `up`, self-monitoring metrics, blackbox probe metrics hoặc các series dùng phát hiện “mất dữ liệu” mà không có kế hoạch thay thế. Nếu bạn remote-write chỉ SLO metrics, ai sẽ cảnh báo khi **không còn dữ liệu SLO nào**? Thiết kế watchdog/expected-inventory/telemetry health ở một pipeline đáng tin cậy.

### 14.4. Không lạm dụng `replace` để đổi tenant/cluster labels

```yaml
# PHẢN VÍ DỤ: có nguy cơ đưa mọi series vào cùng tenant.
- action: replace
  target_label: tenant
  replacement: shared
```

Khi không có điều kiện source/regex thích hợp, một thao tác replace kiểu này có thể đổi identity rất rộng. Việc hợp nhất labels không thể thay thế cơ chế **multi-tenant isolation**, cũng có thể tạo collisions. Nếu phải chuẩn hóa, quản lý mapping có review và test.

### 14.5. Cấu hình protocol không giải quyết rò dữ liệu

Remote Write 2.0 có ưu điểm về thông tin metadata/native histograms và hiệu suất so với 1.0 trong nhiều trường hợp, nhưng **chọn protocol không tự bảo đảm lọc đúng**, bảo mật tenant hoặc giảm cardinality. Trước khi đổi `protobuf_message`, phải xác nhận receiver hỗ trợ, kiểm tra counters/metadata/exemplars/histograms và rollout riêng với policy.

## 15. Chẩn đoán khi local có dữ liệu nhưng remote không có

### 15.1. Bảng lỗi thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Hướng kiểm chứng |
|---|---|---|
| Sau rollout remote không còn metrics nào | Hai `keep` mâu thuẫn; regex thiếu nhãn; endpoint/auth lỗi | Kiểm từng rule, inspect local labels, queue metrics và receiver query. |
| `keep regex: 'api'` không gửi `api-server` | Regex anchored toàn chuỗi | Dùng `api.*` nếu chủ ý giữ prefix, hoặc liệt kê tên. |
| `keep` có nhưng vẫn gửi cả staging | `regex: '.*'`; dùng nhầm nhãn; external label bị override | Kiểm effective config và labels post-external. |
| Filter `__meta_kubernetes_namespace` không có tác dụng | Metadata discovery đã bị bỏ trước write relabel | Copy thành `namespace` trong `relabel_configs` trước scrape. |
| Dùng hai `keep` job api/node, remote rỗng | Hai điều kiện AND trên cùng nhãn không thể cùng đúng | Gộp thành regex `api|node`. |
| Remote có các samples local không thấy nhãn cluster | `external_labels` được thêm trên đường remote | So nhãn cùng mốc, biết external label semantics. |
| Classic p95 không còn tính được | Drop `_bucket` hoặc label `le` | Giữ histogram bucket family và `le`; test query `histogram_quantile`. |
| Mean latency remote không tính được | Chỉ giữ `_bucket`, drop `_sum`/`_count` | Giữ cả family phù hợp nếu cần mean. |
| Native histogram không đến remote | Allowlist chỉ classic names hoặc receiver không hỗ trợ format | Kiểm metric cơ sở, protocol và khả năng nhận NH. |
| Local alerts vẫn chạy, remote dashboards mất metric | `write_relabel_configs` drop riêng remote | Đối chiếu data contract; rollback/backfill nếu khả thi. |
| Remote chậm/mất dữ liệu dù filter đúng | Queue backlog, 4xx/5xx, auth/TLS, throttling | Pending, failed, retries, latest sent timestamp và logs. |
| `samples_dropped_total` tăng | Có thể là intentional relabel hoặc lỗi too-old/reference | Phân loại `reason` theo version; so expected dropped rate. |
| Two replicas remote cho double traffic | HA streams chưa dedup | Kiểm cluster/replica, query/ingest dedup của backend. |
| Sau `labeldrop` receiver báo duplicate/out-of-order | Mất identity label `instance`/`pod`/`replica` | Khôi phục unique labels, tính aggregate bằng recording rules. |
| Chỉ một remote endpoint mất dữ liệu | Endpoint-specific rules hoặc receiver-specific errors | So từng `remote_write[].name` và metric label `remote_name`. |
| Local TSDB vẫn rất lớn sau giảm remote traffic | Write relabel ở sau local ingest | Giảm cardinality trước ingest hoặc điều chỉnh retention hợp lý. |
| Remote vẫn có metric đã bị drop | Dữ liệu lịch sử còn trong remote retention | Query interval sau thay đổi và phân biệt old/new samples. |
| Tắt filter rồi remote không khôi phục gap cũ | Những mẫu đã drop không tự replay | Lập phương án backfill riêng nếu backend hỗ trợ. |
| Filter theo namespace làm mất `up` | Static/node metrics không có namespace | Thiết kế health remote riêng hoặc phân loại labels phù hợp. |
| Drop debug label nhưng remote bill tăng | Active series/churn/remote metadata và tính phí khác | Đo actual series/bytes/queries, không dự đoán bằng samples/sec duy nhất. |

### 15.2. Phân luồng chẩn đoán

```mermaid
flowchart TD
  A["Remote thiếu metric X"] --> B{"Local PromQL có X?"}
  B -->|Không| C["Điều tra scrape / metric_relabel / rules / TSDB"]
  B -->|Có| D{"X có match mọi write_relabel rules?"}
  D -->|Không| E["Drop theo chính sách; xem data contract"]
  D -->|Có| F{"Remote-write queue/HTTP có lỗi?"}
  F -->|Có| G["Auth/TLS/network/receiver/quota/retry"]
  F -->|Không| H["Kiểm tenant, labels, time range, HA dedup, receiver"]
```

Điều đầu tiên cần hỏi luôn là: **vắng vì bị lọc đúng chủ đích hay vắng vì mất khả năng gửi?** Việc chỉ tìm `up==0` không trả lời câu hỏi đó.

### 15.3. Bước 1 — xác minh ở local

```promql
# Có raw Counter của job api?
http_requests_total{job="api"}

# Có recorded rate cần gửi?
job:http_requests:rate5m

# Có metric tự giám sát sender?
prometheus_remote_storage_samples_pending
```

Nếu metric local không có, `write_relabel_configs` **không phải nguyên nhân đầu tiên**. Kiểm tra scrape/discovery, `metric_relabel_configs`, local retention, rules hoặc name mismatch.

### 15.4. Bước 2 — đọc nhãn đúng ngay trước remote filter

Xem:

- Metric name `__name__`.
- `job`, `instance` và các nhãn source thật.
- `external_labels` có áp dụng trên remote hay bị local labels cùng tên giữ nguyên.
- `__meta_*` có còn tồn tại không (thông thường không).
- Chuỗi ghép `source_labels` với `separator` và regex anchored.

Viết từng dòng sample vào **bảng input → rule 1 → rule 2 → output**; đây là cách debug có thể kiểm chứng hơn việc đoán regex bằng mắt.

### 15.5. Bước 3 — xác minh queue/receiver

Nếu sample hợp lệ qua lọc:

1. Xác nhận `remote_write.name` và URL là destination dự kiến.
2. Xem metrics pending/failed/retried/dropped by reason.
3. Xem logs sender/receiver theo khoảng thời gian tương ứng.
4. Xem receiver authentication, tenant headers, quotas và backend write health.
5. Query remote với **cùng time range, label scope, query type**; lưu ý delay và external labels.

Không test bằng cách gửi token thật trong một lệnh curl bị lưu vào shell history. Dùng secret management của hệ thống.

### 15.6. Bước 4 — kiểm tra các series bị collision

Nếu đã dùng `labeldrop` hoặc `replace`:

- Lập danh sách **mọi nhãn dùng phân biệt series** trước và sau.
- Kiểm tra hai raw series khác nhau có trở thành cùng identity không.
- Kiểm tra metric family cần `le`/`quantile`/`replica`/`tenant` còn đủ không.
- Xem receiver logs cho lỗi out-of-order, duplicate timestamps, too old samples.
- Nếu dữ liệu bị gộp sai, khôi phục nhãn và sửa logic aggregation; không tự chọn một sample “bất kỳ” làm đúng.

### 15.7. Bước 5 — kiểm tra hiệu lực rollout và lịch sử

Một filter có thể đã được thay trong Git nhưng Prometheus **chưa reload**. Ngược lại, Prometheus có thể đã reload nhưng receiver vẫn có lịch sử metrics cũ trước thời điểm thay đổi.

Để tránh nhầm:

- Ghi exact timestamp config bắt đầu được áp dụng.
- So query remote **trước và sau timestamp này**.
- Theo dõi count/last sample của chính metrics nằm trong filter.
- Xác nhận dashboard đang hỏi đúng remote datasource, cluster và tenant.

**Mất dữ liệu do drop trước remote** phải được ghi nhận như một **retention/data-contract change**; không lặng lẽ coi đó là lỗi UI.

## 16. Bốn cấu hình mẫu theo bài toán vận hành

### 16.1. Mẫu A — allowlist metric names quan trọng

```yaml
remote_write:
  - name: core_slo
    url: https://core-slo.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [__name__]
        regex: 'up|http_requests_total|http_request_duration_seconds_(bucket|sum|count)'
```

Đặc điểm: metrics mới mặc định **không gửi**, dễ review. Nhược điểm: phải cập nhật khi instrumentation thêm metrics mới hoặc chuyển classic → native histogram. Dùng khi backend chỉ cần bộ dữ liệu chặt chẽ.

### 16.2. Mẫu B — lọc production và bỏ metrics quá tốn chi phí

```yaml
remote_write:
  - name: production_baseline
    url: https://production.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [environment]
        regex: production

      - action: drop
        source_labels: [__name__]
        regex: 'debug_.*|experimental_.*'
```

Đặc điểm: gửi tất cả metric names trong production trừ nhóm được deny. Nhược điểm: metrics mới có thể tự lọt lên remote, và jobs thiếu environment bị loại. Nên giám sát remote cardinality và có pipeline phê duyệt labels mới.

### 16.3. Mẫu C — chỉ chuyển một số namespaces trong cluster

```yaml
global:
  external_labels:
    cluster: prod-a

remote_write:
  - name: application_metrics
    url: https://applications.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [cluster]
        regex: prod-a

      - action: keep
        source_labels: [namespace]
        regex: 'payments|checkout'
```

Đặc điểm: chỉ gửi metrics đã có `namespace` tương ứng. Nhược điểm: Node Exporter/self-monitoring metrics không có namespace sẽ bị loại; cần backend health riêng hoặc phương án gắn nhãn theo data contract.

### 16.4. Mẫu D — giữ recording rules, không gửi raw high-cardinality debug

```yaml
remote_write:
  - name: summary_remote
    url: https://rollups.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [__name__]
        regex: 'job:http_requests:rate5m|job:http_errors:rate5m|job:http_error:ratio_rate5m'
```

Đặc điểm: remote chứa rollups đã được local recording rules tính sẵn. Nhược điểm:

- Không còn raw request/status/route/instance để drilldown remote.
- Nếu recording rule ngừng evaluate, remote có thể mất toàn bộ SLO series dù local raw vẫn có.
- Các nhãn trong recorded metric phải bảo toàn `cluster`, `job`, `service`, `tenant` theo hợp đồng.
- Remote không thể tái tạo một phân phối histogram chính xác chỉ từ một p95 đã tính sẵn.

Trong nhiều tình huống, nên giữ thêm `up`, data freshness metrics hoặc một watchdog bên cạnh recorded metrics.

## 17. Giữ consistency giữa remote filter và recording/alerting rules

### 17.1. Recording rules vẫn có thể chạy trên local raw

Nếu:

```yaml
remote_write:
  - name: rollups
    url: https://rollups.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [__name__]
        regex: 'job:http_requests:rate5m'
```

thì local recording rule:

```promql
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
```

vẫn có thể chạy bình thường nếu raw `http_requests_total` có trong **local TSDB**. `write_relabel_configs` không làm raw Counter biến mất khỏi local query engine.

### 17.2. Nhưng một global query trên remote sẽ thấy tập hẹp hơn

Nếu Grafana trên remote thử:

```promql
rate(http_requests_total[5m])
```

thì có thể **không có dữ liệu**. Người vận hành cần biết metric đã bị drop **theo chủ đích**, không đổ lỗi nhầm cho exporter.

Ghi data contract:

```text
Local:
  - Full http_requests_total, histograms, instance/route/status labels.

Remote rollups:
  - job:http_requests:rate5m by cluster/job.
  - Không có raw Counter, không có instance-level drilldown.
```

### 17.3. Alerting ở remote cần nguồn data độc lập

Nếu remote alerting rules dựa vào `job:http_requests:rate5m`, có ít nhất ba nguyên nhân khiến rule không có output:

1. Local recording rule không còn tạo samples.
2. `write_relabel_configs` không giữ recorded metric.
3. Queue/receiver không chuyển/nhận được samples.

Một alert chỉ kiểm tra rate vượt ngưỡng có thể im lặng khi metric biến mất. Cần một **telemetry presence alert** (hoặc kiểm tra queue/expected data) tại nơi có đủ thông tin, không mặc định `absent()` trên một selector toàn hệ thống có thể chỉ ra đúng mọi job bị mất.

### 17.4. Đừng xóa nhãn để “ép” một recording metric thành aggregate

`labeldrop: instance` không tương đương:

```promql
sum by (job) (rate(http_requests_total[5m]))
```

Đây là hai phép biến đổi hoàn toàn khác nhau: xóa identity label vs **thực hiện phép cộng theo semantics Counter rate**. Nếu muốn gửi cấp service, tạo recording rule đúng ở local, rồi allowlist recorded name đi remote.

## 18. Bài thực hành có lời giải

**Giả định cho các bài tập:** local Prometheus đang ingest thành công các samples được nêu, `write_relabel_configs` chỉ ảnh hưởng remote destination tương ứng, regex dùng RE2 anchored toàn chuỗi, nhãn thiếu được coi như chuỗi rỗng. Các remote URLs chỉ là giả định và không cần có receiver thật để giải phần logic.

### 18.1. Bài 1 — `keep` theo tên job

Bộ lọc:

```yaml
- source_labels: [job]
  regex: api
  action: keep
```

Ba samples:

```text
http_requests_total{job="api",instance="a"} 100
http_requests_total{job="api-server",instance="b"} 200
up{job="node",instance="c"} 1
```

**Hỏi:** mẫu nào gửi tới remote?

**Lời giải:** chỉ sample `job="api"`. `regex: api` được neo toàn bộ, không match `api-server`. `job="node"` cũng không match. Tất cả ba samples vẫn có trong local TSDB vì lọc diễn ra sau ingestion.

### 18.2. Bài 2 — hai `keep` không tạo OR

```yaml
write_relabel_configs:
  - action: keep
    source_labels: [job]
    regex: api
  - action: keep
    source_labels: [job]
    regex: node
```

**Hỏi:** có sample nào với job api hoặc node đi qua không?

**Lời giải:** không. Sample phải khớp cả hai rules theo thứ tự, nên không thể có cùng một giá trị `job` vừa api vừa node. Sửa:

```yaml
- action: keep
  source_labels: [job]
  regex: 'api|node'
```

### 18.3. Bài 3 — phối hợp `keep` và `drop`

```yaml
write_relabel_configs:
  - action: keep
    source_labels: [environment]
    regex: production
  - action: drop
    source_labels: [__name__]
    regex: 'debug_.*'
```

**Hỏi:** `http_requests_total{environment="production"}` và `debug_queue_depth{environment="production"}` có đi remote không?

**Lời giải:** metric `http_requests_total` được giữ (production khớp, tên không có prefix debug). `debug_queue_depth` bị drop ở rule thứ hai. Metric staging hoặc thiếu environment bị drop từ rule đầu.

### 18.4. Bài 4 — trường hợp thiếu nhãn

```yaml
- action: keep
  source_labels: [namespace]
  regex: '.*'
```

**Hỏi:** một series không có nhãn `namespace` có bị loại không?

**Lời giải:** không nhất thiết. Thiếu nhãn được xem như chuỗi rỗng, mà `.*` match chuỗi rỗng. Nếu chỉ muốn namespace có giá trị, dùng `regex: '.+'`. Nếu chỉ muốn những namespaces được phê duyệt, dùng regex tên cụ thể như `payments|checkout`.

### 18.5. Bài 5 — nhiều nhãn nối bằng dấu chấm phẩy

```yaml
- action: keep
  source_labels: [environment, job]
  regex: 'production;(api|node)'
```

**Hỏi:** những cặp nào đi qua trong bốn cặp `production/api`, `production/billing`, `staging/node`, `production/node`?

**Lời giải:** `production/api` và `production/node`. Giá trị nguồn được nối `;` theo thứ tự đã khai; regex match toàn chuỗi. Hai cặp còn lại không match.

### 18.6. Bài 6 — lọc theo `__name__`

```yaml
- action: keep
  source_labels: [__name__]
  regex: 'http_requests_total|up'
```

**Hỏi:** đây có phải filter theo label `job` không?

**Lời giải:** không. `__name__` là nhãn đặc biệt chứa tên metric. Bộ lọc giữ mọi series có tên metric `http_requests_total` hoặc `up` bất kể job (trừ khi có rules khác). Muốn thêm job condition, đặt thêm `keep` theo `job`.

### 18.7. Bài 7 — vì sao classic histogram p95 mất?

Một remote filter chỉ giữ:

```yaml
- action: keep
  source_labels: [__name__]
  regex: http_request_duration_seconds_sum
```

**Hỏi:** có tính được p95 classic histogram từ remote chỉ với `_sum` không?

**Lời giải:** không. `histogram_quantile` với classic histogram cần **các bucket series `_bucket` và nhãn `le`**, không chỉ tổng thời lượng. Nếu cần cả mean và quantile, hãy giữ `http_request_duration_seconds_(bucket|sum|count)` và nhãn `le`. Hoặc lưu recorded quantile có ý nghĩa rõ nhưng không giả định nó đủ tái dựng histogram raw.

### 18.8. Bài 8 — native histogram không đi qua classic allowlist

Local có native histogram `http_request_duration_seconds`. Filter:

```yaml
- action: keep
  source_labels: [__name__]
  regex: 'http_request_duration_seconds_(bucket|sum|count)'
```

**Hỏi:** native histogram metric cơ sở có được giữ không?

**Lời giải:** không vì `__name__="http_request_duration_seconds"` không khớp regex đòi suffix. Cần thêm tên cơ sở vào allowlist **và xác minh receiver/protocol có hỗ trợ native histogram**; giữ tên không đủ nếu backend không xử lý đúng format.

### 18.9. Bài 9 — namespace metadata bị mất ở giai đoạn nào?

Một config:

```yaml
remote_write:
  - url: https://scoped.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [__meta_kubernetes_namespace]
        regex: payments
```

**Hỏi:** vì sao một Pod trong payments có thể bị drop hết?

**Lời giải:** `__meta_kubernetes_namespace` là label nội bộ của **service discovery/target relabeling**, không còn ở sample trước remote write. Cần copy nó vào một nhãn bình thường `namespace` trong `scrape_configs[].relabel_configs`, rồi lọc `source_labels: [namespace]` tại remote.

### 18.10. Bài 10 — `labeldrop` là lọc sample hay xóa label?

```yaml
- action: labeldrop
  regex: 'container_id|pod_uid'
```

**Hỏi:** rule này có bỏ tất cả samples mà `pod_uid` tồn tại không?

**Lời giải:** không. Nó xóa **hai tên nhãn** khỏi mỗi bộ labels trên nhánh remote, không drop samples theo giá trị nhãn. Nếu đây là hai labels phân biệt series, có thể gây collisions. Muốn drop samples dựa trên giá trị dùng `action: drop` với `source_labels`.

### 18.11. Bài 11 — trùng identity sau khi bỏ `instance`

Hai series:

```text
http_requests_total{job="api",instance="api-1"} 100
http_requests_total{job="api",instance="api-2"} 200
```

**Hỏi:** `labeldrop: instance` có tự cộng chúng thành một Counter `job="api"` có giá trị 300 không?

**Lời giải:** **không**. Nó làm hai series trùng identity, có thể dẫn đến duplicate/out-of-order errors hoặc dữ liệu sai, chứ không tạo phép tổng hợp. Nếu cần requests/s theo job, dùng `sum by(job)(rate(http_requests_total[5m]))` trong recording rule rồi gửi recorded metric.

### 18.12. Bài 12 — external labels và điều kiện lọc cluster

Local metric không có `cluster`. `global.external_labels.cluster=prod-a` và `write_relabel_configs` có:

```yaml
- action: keep
  source_labels: [cluster]
  regex: prod-a
```

**Hỏi:** remote filter có thấy cluster không?

**Lời giải:** **có**, vì write relabeling được áp dụng **sau external labels**. Nhưng nếu local sample đã có `cluster="prod-b"`, không được giả định external label sẽ ghi đè nó. Hãy kiểm tra bộ nhãn cuối thực tế và contract.

### 18.13. Bài 13 — hai remote endpoints khác tập data

Remote A có `keep __name__='up|job:http_requests:rate5m'`; remote B có `keep job='node|prometheus'`. Đánh giá ba series:

```text
up{job="node"}                         1
job:http_requests:rate5m{job="api"}   120
node_cpu_seconds_total{job="node"}    700
```

**Lời giải:** `up{job="node"}` đi **cả A và B**; recorded rate `job=api` chỉ đi **A**; node CPU Counter chỉ đi **B**. Local giữ tất cả ba. Mỗi endpoint là một policy riêng, không dùng bộ lọc A để thay đổi B.

### 18.14. Bài 14 — giảm remote traffic có giảm local TSDB?

Một Prometheus ingest 100.000 samples/s và nhờ write relabel chỉ gửi 10.000/s. Có thể kỳ vọng số series trong `prometheus_tsdb_head_series` giảm 90% không?

**Lời giải:** không. Head/WAL local vẫn ingest số samples đã qua `metric_relabel_configs`. Write relabel chỉ thay đổi nhánh remote; local Head cardinality không tự giảm. Muốn giảm local, cần xử lý instrumentation và các bước trước ingestion.

### 18.15. Bài 15 — `samples_dropped_total` tăng là lỗi?

Sau khi áp dụng denylist `debug_.*`, remote dropped samples/s tăng từ 0 lên 40.000, còn pending ổn định và SLO metrics vẫn có.

**Lời giải:** chưa thể coi là sự cố. Drop theo `write_relabel_configs` có thể **đúng chính sách**. Kiểm tra lý do dropped theo phiên bản (reason), tỷ lệ khớp bảng dự kiến, remote query contract, failed/retried samples. Nếu dropped do samples quá cũ/reference lỗi thì cần điều tra.

### 18.16. Bài 16 — `replica` và HA

Hai Prometheus A/B có `replica="prom-a"` và `replica="prom-b"`. Đội muốn tránh double count nên thêm:

```yaml
- action: labeldrop
  regex: replica
```

**Lời giải:** **không hợp lệ như cơ chế dedup**. Xóa nhãn có thể khiến các series từ A/B trùng identity, làm lỗi duplicate/out-of-order hoặc thay đổi ngữ nghĩa. Cần cơ chế HA dedup của backend/query layer, giữ nhãn replica khi hợp đồng yêu cầu.

### 18.17. Bài 17 — filter theo replica làm hỏng remote HA

Cả Prometheus A/B đều cấu hình:

```yaml
- action: keep
  source_labels: [replica]
  regex: prom-a
```

**Hỏi:** remote có còn dữ liệu khi A down và B vẫn scrape khỏe?

**Lời giải:** thường là **không từ B**, vì samples của B có `replica="prom-b"` sẽ bị drop. Cấu hình này vô tình loại nguồn dự phòng khỏi remote. Nếu mục tiêu HA remote, cần để cả hai replicas gửi và dedup đúng ở backend.

### 18.18. Bài 18 — rollback có backfill được remote gap?

Một `keep` sai làm remote không nhận `up` trong 30 phút, local vẫn có. Bạn sửa filter lúc 12:30. Remote có tự nhận đủ `up` của 12:00–12:30 không?

**Lời giải:** **không tự động**. Những samples đã bị drop khi đọc WAL **không được phát lại chỉ vì config mới**. Muốn lấp lịch sử cần một quy trình backfill riêng được receiver hỗ trợ và tính đến local retention, nhãn/timestamps cùng bảo vệ duplicates. Rollback chỉ khôi phục đường gửi mới.

### 18.19. Bài 19 — `promtool check config` đủ chưa?

`promtool check config prometheus.yml` trả exit code 0 nhưng remote query không có metrics. Có thể kết luận remote receiver lỗi không?

**Lời giải:** chưa. Cú pháp hợp lệ không bảo đảm semantic filter đúng. Kiểm tra từng `keep`, thiếu nhãn, regex, external labels, queue metrics, auth, receiver và query scope. `promtool test rules` cũng không thay thế việc test write relabel. Dùng canary receiver và ma trận expected samples.

### 18.20. Bài 20 — lọc theo nhãn tenant có bảo đảm bảo mật?

`remote_write A` giữ `tenant="acme"`, `remote_write B` giữ `tenant="globex"`. Một exporter phát nhầm metrics của Globex với `tenant="acme"`. Bộ lọc có ngăn gửi dữ liệu nhầm tới A không?

**Lời giải:** không. Filter tin giá trị nhãn đã được cung cấp và có thể gửi sai tenant. Cần xác thực nguồn, mapping namespace/cluster/tenant đáng tin, credential và authorization ở receiver. Write relabeling là **chọn dữ liệu**, không phải boundary bảo mật hoàn chỉnh.

### 18.21. Lab tổng hợp: hai remote policies, một nguồn local

**Chuẩn bị trong môi trường lab được ủy quyền**:

- Một Prometheus scrape một endpoint test có ít nhất hai metric families: một Counter `demo_http_requests_total` và một Gauge `demo_queue_depth`.
- Các samples test có labels `environment`, `job`, `instance` và nếu có, `namespace`.
- Một remote-write receiver thử nghiệm có khả năng xác nhận chính xác **series/labels/timestamps** đã nhận.
- Cấu hình hai `remote_write` entries, không cần receiver production.

**Quy trình:**

1. Đọc `prometheus --version`, kiểm tra `promtool check config` cho file cấu hình mẫu.
2. Ghi lại raw series/label sets bằng local instant query và, nếu cần, query-range cùng timestamps.
3. Thêm `global.external_labels.cluster=lab-a` và `replica=prom-lab-a`; xác minh remote nhận đúng nhãn.
4. Với remote A, dùng `keep environment=production` rồi `keep job=api`.
5. Với remote B, dùng `keep __name__='demo_queue_depth|up'`; không filter theo environment.
6. Chuẩn bị ma trận sample cases: production/api, production/node, staging/api và missing environment.
7. Đối chiếu local/remote A/remote B theo từng mẫu; ghi rõ series nào bị drop vì rule nào.
8. Đổi hai `keep` trên cùng nhãn thành `keep job=api` rồi `keep job=node`; xác minh remote A không có samples và giải thích AND.
9. Sửa thành `keep job='api|node'`; xác minh gửi lại **samples mới**, đừng giả định tự backfill gap cũ.
10. Thử `labeldrop` với một label thử có tính phân biệt; nhận diện trường hợp hai series thành cùng label set, **không** tạo tình trạng ghi trùng vào production.
11. Thử metric name allowlist cho classic histogram test, xác minh có `_bucket`/`le` và `_sum`/`_count` khi cần.
12. Theo dõi `prometheus_remote_storage_samples_pending`, sent/failed/retried/dropped metrics có nhãn destination; không dùng queue lag của remote A để suy queue B.
13. Giả lập receiver lab tạm từ chối ghi; phân biệt failed/retried samples với intentional relabel drops.
14. Thử rollback filter theo quy trình quản lý cấu hình, ghi nhận khoảng gap remote không tự được bù.
15. Tổng kết chính sách remote tối thiểu cho SLO, health metrics và quyền dữ liệu theo team.

**Tiêu chí hoàn thành:** người học có thể dự đoán *chính xác* sample/label nào sẽ đi tới **mỗi destination**, chứng minh bằng receiver query, phân biệt lỗi semantic filter với lỗi transport, và trình bày được tác động lên local cardinality, remote cost, HA và khả năng rollback.

## 19. Checklist review trước khi chấp nhận `write_relabel_configs`

### 19.1. Đúng vị trí và đúng phạm vi

- [ ] `write_relabel_configs` nằm **dưới đúng entry `remote_write`** của endpoint định lọc.
- [ ] Đã phân biệt target `relabel_configs`, sample `metric_relabel_configs`, write `write_relabel_configs` và alert `alert_relabel_configs`.
- [ ] Biết rõ **local TSDB vẫn ingest** samples trước write relabeling; không hứa giảm local Head/WAL disk.
- [ ] Đã xác định chính sách per endpoint: một series có thể vào nhiều destinations hoặc không vào destination nào.
- [ ] Không coi `remote_read` là cơ chế tự phục hồi những samples đã drop khi remote write.
- [ ] Đã biết config/flags hiệu lực sau reload, không chỉ dựa trên file YAML trong Git.

### 19.2. Chính xác về bộ lọc, labels và regex

- [ ] Mỗi `keep`/`drop` có `source_labels` và `regex` phù hợp, đã kiểm chứng với input labels thật.
- [ ] Regex sử dụng **RE2** và **anchored**, không dùng lookahead/backreference không hỗ trợ.
- [ ] Đã test giá trị nhãn **thiếu/rỗng**, nhất là khi regex là `.*` hoặc mặc định `(.*)`.
- [ ] Nhiều `keep` được hiểu là **AND**, không nhầm thành OR.
- [ ] Nếu dùng `separator` và nhiều `source_labels`, đã test đúng thứ tự nối, dấu phân cách và các trường hợp thiếu nhãn.
- [ ] `__name__` chỉ tên metric; `__meta_*` là nhãn discovery tạm, thường không còn ở write stage.
- [ ] `external_labels` có thể được nhìn thấy khi write relabeling, nhưng không tùy tiện giả định ghi đè label đã có.
- [ ] Nếu lọc theo Kubernetes namespace, đã bảo đảm nhãn `namespace` thực sự được giữ từ target relabeling.
- [ ] Mọi `replace` được review về ý nghĩa, identity collision và thay đổi namespace/tenant.
- [ ] Trước khi `labeldrop`/`labelkeep`, đã so sánh các bộ nhãn phân biệt series và kiểm chứng không va chạm.

### 19.3. Đủ dữ liệu phục vụ consumers

- [ ] Allowlist chứa metric names thực tế; không chỉ dựa vào các ví dụ giả định.
- [ ] Classic histogram giữ đủ `_bucket` và `le` khi tính quantile, cùng `_sum`/`_count` khi cần mean/count.
- [ ] Nếu dùng native histograms, đã kiểm chứng **metric name gốc, protocol và receiver capabilities**.
- [ ] Recording rules gửi remote có labels cần cho SLO/dashboard/alerting.
- [ ] `up`, sender health metrics, blackbox probes hoặc watchdog được giữ ở nơi cần giám sát pipeline.
- [ ] Không gộp raw Counter nhiều instances bằng cách chỉ xóa nhãn `instance`.
- [ ] Không xóa `replica` để giả vờ HA dedup; dedup được thiết kế ở backend/query phù hợp.
- [ ] Không filter chỉ một HA replica nếu yêu cầu remote ingestion HA.
- [ ] Các consumers ở remote biết rằng những raw metrics không được chuyển sẽ không thể query/drill down.

### 19.4. Hiệu năng và chi phí

- [ ] Đã đo local samples/s, local Head series và remote sent/dropped/pending baseline.
- [ ] Cost forecast xem cả **samples, active series, churn, bytes, retention, queries** theo cách provider tính.
- [ ] Đã kiểm tra filtering **không làm giảm** local TSDB cardinality và có thể vẫn cần CPU/RAM cho remote reader/series cache.
- [ ] Mỗi destination có dashboard queue health, retries/failed sends, dropped by reason và receiver query presence.
- [ ] Có cảnh báo nếu queue backlog kéo dài, kể cả khi remote filter vẫn lọc đúng.
- [ ] Đã tính việc gửi cùng một series đến **nhiều endpoints** có thể tăng tổng network cost.
- [ ] Nếu đổi histogram format hoặc Remote Write protocol, có kế hoạch kiểm thử compatibility riêng.

### 19.5. Bảo mật, rollout và vận hành

- [ ] Sender/receiver có TLS, authentication và authorization phù hợp; không commit secrets vào YAML.
- [ ] Lọc theo label tenant không được coi là **security boundary** duy nhất.
- [ ] Không để thông tin nhạy cảm/high-cardinality phát ra exporter chỉ rồi dựa vào remote labeldrop để che giấu.
- [ ] Đã chạy `promtool check config` và **test output** bằng receiver lab/canary, không chỉ syntax check.
- [ ] Ma trận tests có case match, no match, thiếu nhãn, multi-keep AND, histogram và label collision.
- [ ] Đã ghi timestamp rollout, version config và owner của thay đổi.
- [ ] Đã so query local/remote với cùng time range và labels hiệu lực.
- [ ] Có rollback plan, đồng thời hiểu samples bị drop trong quá khứ **không tự backfill**.
- [ ] Có runbook phân biệt lọc có chủ đích, queue failure, receiver rejection và query mismatch.
- [ ] Đã thông báo cho owners của dashboards/alerts dùng remote về hợp đồng dữ liệu mới.

## 20. Ghi nhớ cốt lõi

**`write_relabel_configs` quyết định *mẫu nào được gửi tới từng remote-write endpoint*, không quyết định *mẫu nào được ingest vào local TSDB*.**

Hãy luôn tự hỏi năm câu:

1. **Lọc ở đâu?** Trước scrape, trước ingest local, trước remote send hay trước gửi alerts? Chỉ bước thứ ba là `write_relabel_configs`.
2. **Lọc theo gì?** Metric name `__name__`, `job`, `environment`, `namespace`, `cluster` hay `tenant`? Những nhãn đó **có tồn tại** ở bước write relabel không?
3. **Giữ/bỏ đúng không?** `keep` là giữ match, `drop` là bỏ match; hai `keep` liên tiếp là AND; regex neo toàn chuỗi và nhãn thiếu được đọc như chuỗi rỗng.
4. **Có làm hỏng identity và khả năng tính toán không?** `labeldrop` không aggregate series; classic histogram cần `le`; HA thường cần `replica`/dedup; external labels và label rewrite phải được kiểm tra.
5. **Đã chứng minh kết quả chưa?** Config check không đủ; hãy xác minh trên receiver test, so queries local/remote, metrics queue và phương án rollback không backfill.

### 20.1. Bốn công thức cấu hình nên nhớ

```yaml
# A. Chỉ giữ hai jobs:
- action: keep
  source_labels: [job]
  regex: 'api|node'

# B. Bỏ metrics debug:
- action: drop
  source_labels: [__name__]
  regex: 'debug_.*'

# C. Giữ production API:
- action: keep
  source_labels: [environment, job]
  regex: 'production;api'

# D. Giữ đủ classic histogram family:
- action: keep
  source_labels: [__name__]
  regex: 'http_request_duration_seconds_(bucket|sum|count)'
```

**Bốn đoạn trên là các rules riêng lẻ**, không phải danh sách cần copy nối tiếp vào một endpoint cùng lúc. Nếu dán tất cả thành một danh sách, chúng sẽ lọc tuần tự và có thể loại hết series không thỏa **tất cả** các điều kiện.

### 20.2. Sơ đồ kết luận

```text
                  Ingested samples
                       │
                       ▼
                 Local TSDB/WAL
                       │
               ┌───────┴────────┐
               ▼                ▼
        Local PromQL/Alerts   remote_write destination X
                                │
                         external_labels
                                │
                        write_relabel_configs
                          /          \\
                      KEEP           DROP
                       │               │
                       ▼               └─ Không gửi đến X
                   Queue/send
                       │
                       ▼
                 Receiver của X
```

Một **local series bị drop khỏi remote X** vẫn có thể tồn tại trong local TSDB và có thể được gửi đến remote Y nếu Y có filter khác. Đừng nhầm “không thấy trên remote X” thành “không còn trong Prometheus”.

## 21. Tài liệu tham khảo chính thức

### Prometheus — cấu hình và relabeling

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): cú pháp `remote_write[].write_relabel_configs`, thời điểm xử lý sau `external_labels`, khai báo `source_labels`, `separator`, `regex`, `keep`, `drop`, `replace`, `labelkeep`, `labeldrop`, và các khả năng remote-write protocol.
- [Prometheus — Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): mô tả các actions, mặc định regex `(.*)`, RE2 anchored, nhãn vắng và rủi ro mất uniqueness sau khi xóa labels.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL reader, shards, queue capacity, retries, rủi ro backlog/outage kéo dài và tài nguyên CPU/RAM/network.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check config`, giới hạn unit test rules và lệnh kiểm tra service discovery.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, metric name `__name__`, labels và cách query raw/recorded metrics.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation `sum by` khác phép loại nhãn, vector matching và bộ nhãn định danh.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): tạo metrics aggregate trước khi gửi thay vì xóa nhãn thô để giả vờ tổng hợp.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert expression, trạng thái firing khi data thiếu và giám sát telemetry.

### Remote-write protocol và triển khai

- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): chuẩn gửi samples qua HTTP/protobuf ở receiver.
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): format v2, metadata, native histograms, capabilities và xử lý response; kiểm tra compatibility với receiver trước rollout.
- [Prometheus — Remote write receiver](https://prometheus.io/docs/prometheus/latest/feature_flags/): các tính năng/config liên quan receiver theo phiên bản; production cần backend remote được thiết kế cho ingest và retention tương ứng.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): thiết kế nhãn ổn định, cardinality và tránh high-cardinality/sensitive label values.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/config`, instant/range queries, phản hồi và đối chiếu source/remote.
