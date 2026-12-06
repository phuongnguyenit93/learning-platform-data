# Cấu trúc alert, expr, for, labels và annotations

## 1. Alerting rule giải quyết bài toán gì?

Trong phạm vi **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus định kỳ scrape metrics từ ứng dụng/exporter, khám phá targets, relabel dữ liệu, ghi TSDB và đánh giá PromQL. Để biến số liệu đo thành tín hiệu vận hành, Prometheus cung cấp **alerting rules**: các quy tắc định nghĩa khi nào một điều kiện bất thường trở thành **alert instance**.

Một alerting rule có thể kiểm tra:

- API target đang không scrape được (`up == 0`).
- Error ratio vượt ngưỡng theo một cửa sổ (`rate` trên Counter, rồi aggregate).
- Disk sắp hết dung lượng, CPU quá tải kéo dài, queue backlog tăng.
- Batch job quá hạn và metric thời điểm thành công cuối vẫn hợp lệ.
- Một target hoặc metric bắt buộc **biến mất** khỏi tập đang theo dõi.

**Prometheus chịu trách nhiệm phát hiện điều kiện và đánh giá trạng thái alert**. Việc gom nhóm, chống gửi lặp, mute, silence, inhibition, routing và gửi thông báo tới email/chat/on-call thường do **Alertmanager** thực hiện. Một alert trong Prometheus đang **firing** không bảo đảm rằng ai đó đã nhận được notification; phải theo dõi cả đường gửi và Alertmanager.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Tạo một file YAML alerting rules đúng cấu trúc `groups → rules → alert/expr/for/labels/annotations`.
2. Phân biệt vai trò của `alert`, `expr`, `for`, `keep_firing_for`, `labels` và `annotations`.
3. Dự đoán số alert instances và trạng thái `inactive → pending → firing` theo các kỳ evaluation.
4. Dùng đúng PromQL với Counter, Gauge, nhãn và trường hợp **No data**.
5. Thiết kế labels ổn định để định danh/routing, annotations hữu ích để xử lý incident.
6. Kiểm tra syntax bằng `promtool check rules`, kiểm thử hành vi bằng `promtool test rules` và quan sát `ALERTS`.

## 2. Vị trí của rule trong pipeline Prometheus

```mermaid
flowchart LR
    A["Ứng dụng / exporter"] --> B["Prometheus scrape + TSDB"]
    B --> C["PromQL expr của alerting rule"]
    C --> D{"Instant vector<br/>có phần tử?"}
    D -->|Không| E["Alert không active<br/>hoặc hết điều kiện"]
    D -->|Có| F["Alert instance<br/>pending / firing"]
    F --> G["Prometheus gửi alert<br/>kèm labels + annotations"]
    G --> H["Alertmanager<br/>route / group / silence / inhibit"]
    H --> I["Pager / chat / email"]
```

Điểm then chốt: **mỗi phần tử** trong instant vector trả về từ `expr` có thể trở thành **một alert instance**, với labelset tương ứng. Ví dụ `up{job="api"} == 0` trả hai targets down thì có thể tạo **hai alert instances** cùng tên nhưng khác `instance`.

### Alert rule khác recording rule

| Loại rule | Trường định danh | Kết quả |
| --- | --- | --- |
| Recording rule | `record: metric_name` | Ghi một metric mới vào TSDB từ biểu thức PromQL |
| Alerting rule | `alert: AlertName` | Tạo/tracking alert instances từ các phần tử vector |

Hai loại rule cùng nằm trong một `groups:` file, có thể cùng được Prometheus evaluation theo chu kỳ. **Không dùng `record` để mong hệ thống gửi notification**, và không đặt `alert` như tên metric mới để tính `rate()`.

## 3. File YAML đầy đủ đầu tiên

Ví dụ sau là một rules file độc lập với hai cảnh báo:

```yaml
groups:
  - name: api-availability
    interval: 30s
    rules:
      - alert: ApiScrapeDown
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: page
          team: platform
          service: api
        annotations:
          summary: "Không scrape được API {{ $labels.instance }}"
          description: |
            Target {{ $labels.instance }} của job {{ $labels.job }}
            liên tục báo up=0 trong ít nhất 3 phút.
          runbook_url: "https://runbooks.example.org/api/scrape-down"

      - alert: ApiHighErrorRatio
        expr: |
          (
            sum by (cluster, service) (
              rate(http_requests_total{job="api",status=~"5.."}[5m])
            )
            /
            sum by (cluster, service) (
              rate(http_requests_total{job="api"}[5m])
            )
          ) > 0.05
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Tỷ lệ 5xx cao ở {{ $labels.service }}"
          description: "Error ratio hiện đo được {{ $value }} (>0.05)."
          runbook_url: "https://runbooks.example.org/api/high-5xx"
```

**Các địa chỉ runbook là ví dụ, không phải URL vận hành có thật.** Thay bằng tài liệu nội bộ đã được duyệt. Ví dụ Counter `http_requests_total` và nhãn `status`, `cluster`, `service` chỉ đúng nếu hệ thống thực sự xuất đúng tên và bộ nhãn ấy.

### Cây cấu trúc

```text
<rules-file>.yml
└── groups:
    └── - name: api-availability
        ├── interval: 30s
        └── rules:
            ├── - alert: ApiScrapeDown
            │   ├── expr: ...
            │   ├── for: 3m
            │   ├── labels:
            │   └── annotations:
            └── - alert: ApiHighErrorRatio
                ├── expr: ...
                ├── for: 10m
                ├── labels:
                └── annotations:
```

Tên `api-availability` là **rule group name**, `ApiScrapeDown` là **alert name**, `severity` là **label**, còn `summary` là **annotation**. Chúng phục vụ các tầng chức năng khác nhau; không dùng lẫn.

## 4. Rule group: `groups`, `name`, `interval`, `rules`

Một rules file gồm danh sách `groups`. Mỗi group tập hợp các recording/alerting rules được đánh giá theo lịch của group đó.

```yaml
groups:
  - name: api-health
    interval: 15s
    rules:
      - alert: ApiScrapeDown
        expr: up{job="api"} == 0
        for: 2m

  - name: slow-slo-analysis
    interval: 1m
    rules:
      - alert: ApiLongTermErrorBurn
        expr: |
          (
            sum(rate(http_requests_total{job="api",status=~"5.."}[1h]))
            /
            sum(rate(http_requests_total{job="api"}[1h]))
          ) > 0.0144
        for: 5m
```

| Trường | Mức | Vai trò | Lưu ý |
| --- | --- | --- | --- |
| `groups` | File | Danh sách rule groups | Bắt buộc |
| `name` | Group | Tên group | Phải duy nhất **trong cùng rules file** |
| `interval` | Group | Chu kỳ đánh giá | Nếu bỏ, dùng `global.evaluation_interval` |
| `rules` | Group | Danh sách rules | Bao gồm alerting và recording rules |
| `limit` | Group | Giới hạn số alerts/series do một rule tạo | Tùy chọn, cần hiểu lỗi khi vượt giới hạn |
| `query_offset` | Group | Dời evaluation timestamp về quá khứ | Tùy chọn, dùng khi data ingest đến trễ có kiểm soát |
| `labels` | Group | Nhãn chung cho rules trong group | Có thể bị rule-level labels ghi đè khi trùng |

### `interval` khác `for`

`interval: 30s` nghĩa Prometheus **đánh giá expr mỗi 30 giây**. `for: 3m` nghĩa một labelset phải duy trì trạng thái active đủ khoảng **3 phút** trước khi chuyển thành firing.

**Không tính `for` bằng số lần scrape**. Prometheus scrape có `scrape_interval` riêng; nếu rule chạy mỗi 30 giây và scrape mỗi 15 giây, giữa hai lần đánh giá rule có thể có hai samples mới. Nếu scrape lỗi hoặc dữ liệu stale, biểu thức có thể biến mất khiến trạng thái pending không đủ lâu.

## 5. Trường `alert`: tên loại cảnh báo, không phải ID duy nhất

`alert` khai báo tên của quy tắc:

```yaml
- alert: ApiScrapeDown
  expr: up{job="api"} == 0
```

Tên thường dùng **PascalCase** rõ chủ ngữ/sự cố: `ApiScrapeDown`, `NodeFilesystemNearlyFull`, `BatchLastSuccessTooOld`. Đây là một quy ước trình bày, không phải yêu cầu parser phải dùng PascalCase.

Prometheus gắn nhãn đặc biệt **`alertname`** với giá trị tương ứng cho alert instance. Nếu hai targets cùng down:

```text
{alertname="ApiScrapeDown",job="api",instance="api-1:8080",severity="page"}  -> alert A
{alertname="ApiScrapeDown",job="api",instance="api-2:8080",severity="page"}  -> alert B
```

**Alert identity gồm các labels**, không chỉ `alertname`. Vì vậy:

- Có thể có nhiều alert instances cùng `alertname`.
- Thay `instance`, `cluster` hay `severity` có thể làm thay đổi identity/routing.
- Không đưa một giá trị thay đổi liên tục như `current_value`, `timestamp`, `request_id` vào labels vì mỗi lần evaluation có thể tạo **alert mới**, làm hỏng `for` và gây notification churn.

Thông tin dao động như mức CPU hiện tại phù hợp hơn với **annotations**, vì không cần trở thành khóa định danh.

## 6. Trường `expr`: điều kiện thực sự tạo alert instance

`expr` là một biểu thức PromQL được đánh giá **theo kiểu instant query** tại mỗi kỳ của rule.

```yaml
- alert: NodeLowDiskSpace
  expr: |
    (
      node_filesystem_avail_bytes{job="node",fstype!~"tmpfs|overlay"}
      /
      node_filesystem_size_bytes{job="node",fstype!~"tmpfs|overlay"}
    ) < 0.10
  for: 10m
```

Biểu thức tạo instant vector gồm những filesystems có tỷ lệ available **dưới 10%**. Mỗi phần tử trả về có thể trở thành alert instance riêng theo labels (ví dụ `instance`, `device`, `mountpoint`). Nếu query trả vector **rỗng**, không có alert mới active.

### Quy tắc quan trọng: presence, không phải giá trị Boolean

Prometheus xét **sự hiện diện của phần tử** ở `expr`. Một phần tử có **value=0** nhưng vẫn tồn tại trong vector **vẫn là điều kiện active**.

```promql
# ĐÚNG: so sánh lọc; chỉ giữ targets up=0.
up{job="api"} == 0

# SAI cho alert "target down": có thể trả cả up=1 và up=0.
up{job="api"} == bool 0
```

Với `up == bool 0`:

| Target | `up` | Giá trị sau `== bool 0` | Có phần tử trong expr? |
| --- | ---: | ---: | --- |
| API A khỏe | 1 | 0 | **Có** |
| API B scrape lỗi | 0 | 1 | **Có** |
| API C mất khỏi discovery | Không có series | Không có phần tử | **Không** |

Do đó một alerting rule dùng `up == bool 0` có thể phát alert **cả target khỏe**. **Số 0 trong kết quả expr không có nghĩa false đối với alerting engine**; muốn loại phần tử phải dùng comparison **không `bool`** hoặc filter tương đương.

## 7. `expr` và kiểu dữ liệu: vì sao kết quả cần là vector?

Các biểu thức thông dụng:

| Ví dụ | Kiểu | Phù hợp làm alert? |
| --- | --- | --- |
| `up{job="api"} == 0` | Instant vector | Có |
| `rate(http_requests_total[5m]) > 100` | Instant vector | Có |
| `sum(rate(http_requests_total[5m])) > 100` | Instant vector | Có |
| `absent(up{job="api"})` | Instant vector hoặc rỗng | Có, để phát hiện toàn job vắng mặt |
| `time()` | Scalar | Không nên dùng trực tiếp; không phải vector điều kiện |
| `vector(1)` | Instant vector một phần tử | Cú pháp có thể hợp lệ, nhưng **luôn active** |
| `metric[5m]` | Range vector | Không phải output trực tiếp của điều kiện alerting |

Một alerting expr lý tưởng là **đúng một giá trị float/histogram phù hợp với mục tiêu mỗi labelset**, chỉ có phần tử khi điều kiện vi phạm. Với histogram samples, các toán tử comparison có hạn chế về kiểu; thường tính ra một **float** như error ratio hoặc p95 trước khi so ngưỡng.

### Đầu ra nhiều series nghĩa là nhiều alerts

```promql
rate(http_requests_total{job="api",status=~"5.."}[5m]) > 10
```

Query này có thể tạo alert riêng cho mỗi `job,instance,method,status,route`. Nếu cần **một alert mỗi service**, tổng hợp rates trước:

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
) > 10
```

Lúc này `instance` và `status` không còn trong output. Annotations không thể dùng `{{ $labels.instance }}` để hiện instance nếu đã tổng hợp bỏ nhãn ấy.

## 8. Trường `for`: từ PENDING đến FIRING

`for` là thời gian điều kiện phải **tiếp tục được trả về** qua các kỳ rule evaluation trước khi alert được coi là firing.

```yaml
- alert: ApiScrapeDown
  expr: up{job="api"} == 0
  for: 3m
```

Nếu điều kiện bắt đầu được thấy ở 10:00:00 và group đánh giá mỗi 30 giây:

| Mốc evaluation | Kết quả `up == 0` | Trạng thái |
| --- | --- | --- |
| 09:59:30 | Rỗng | INACTIVE |
| 10:00:00 | Có series A | **PENDING** (bắt đầu đếm) |
| 10:00:30 | Vẫn có A | PENDING |
| 10:01:00 | Vẫn có A | PENDING |
| 10:02:30 | Vẫn có A | PENDING |
| 10:03:00 | Vẫn có A | **FIRING** |

Ví dụ này giả định các kỳ evaluation diễn ra đúng lịch và series có **cùng identity labels**. Trong thực tế, thời điểm firing bị lượng tử hóa theo chu kỳ evaluation và có thể chậm bởi scheduler/load.

### `for` không phải điều kiện kéo dài scrape chính xác tới mili-giây

Không có nghĩa Prometheus chứng minh lỗi diễn ra **liên tục trong từng mili-giây** của ba phút. Nó chỉ quan sát output của `expr` tại các kỳ evaluation đã diễn ra. Nếu đợt lỗi ngắn bắt đầu và kết thúc hoàn toàn giữa hai kỳ, rule có thể không thấy.

### Không khai báo `for` thì sao?

`for` mặc định `0s`. Khi `expr` trả phần tử lần đầu, alert có thể chuyển sang **FIRING ngay kỳ evaluation đầu**, thay vì đợi một khoảng Pending.

```yaml
- alert: ApiNoDiscoveredTargets
  expr: absent(up{job="api"})
  labels:
    severity: warning
```

Không dùng `for: 0s` bừa bãi cho metric ồn; nhưng với một số điều kiện cực nghiêm trọng hoặc trạng thái inventory biến mất, phản ứng ngay có thể là chủ đích.

## 9. Nếu một evaluation không còn phần tử thì `for` ra sao?

Giả sử trong ví dụ `for: 3m`:

```text
10:00  A vi phạm -> PENDING
10:01  A vi phạm -> PENDING
10:02  A KHÔNG xuất hiện trong kết quả expr -> INACTIVE
10:03  A vi phạm trở lại -> PENDING mới, không kế thừa từ 10:00
10:06  A vẫn vi phạm -> FIRING
```

Khi điều kiện **không còn được trả về**, alert chưa firing không tiếp tục tích lũy thời gian Pending. Điều này xảy ra khi:

- Giá trị trở về ngưỡng bình thường.
- Metric trở thành vector **rỗng** do scrape/discovery, staleness hoặc thiếu samples.
- Nhãn trong output thay đổi, tạo **alert instance khác**.
- Query tạm thời không tạo phần tử vì denominator bằng 0/NaN hoặc thiếu vector matching.

**No data không tự động là "healthy".** Nhưng về mặt alert rule cụ thể, nếu `expr` không trả labelset, engine không còn thấy alert instance đó đang active. Vì thế cần các alerts riêng cho scrape/metric absence và sức khỏe của chính Prometheus.

## 10. `keep_firing_for`: giữ FIRING sau khi điều kiện đã hết

Prometheus hiện hỗ trợ:

```yaml
- alert: ApiHighErrorRatio
  expr: |
    (
      sum by (cluster, service) (
        rate(http_requests_total{job="api",status=~"5.."}[5m])
      )
      /
      sum by (cluster, service) (
        rate(http_requests_total{job="api"}[5m])
      )
    ) > 0.05
  for: 5m
  keep_firing_for: 2m
  labels:
    severity: warning
```

`keep_firing_for: 2m` nghĩa: **sau khi alert đã FIRING**, nếu biểu thức không còn trả điều kiện, Prometheus có thể tiếp tục giữ nó ở trạng thái FIRING trong khoảng hai phút kể từ lần cuối điều kiện được thỏa. Điều này giảm flapping và những lần resolve giả do data loss ngắn.

| Thời điểm | Điều kiện | Trạng thái minh họa |
| --- | --- | --- |
| 10:00–10:05 | Liên tục vi phạm | PENDING rồi FIRING |
| 10:06 | Không còn vi phạm | Vẫn FIRING trong keep window |
| 10:07 | Vẫn không vi phạm, đủ keep window | INACTIVE/RESOLVED |
| 10:07 | Vi phạm trở lại trong keep window | Có thể tiếp tục FIRING, không phải bắt đầu Pending mới |

Đây là một **cơ chế giữ trạng thái đã FIRING**, không phải cách rút ngắn `for` và không làm một alert đang pending chuyển thành firing khi điều kiện đã biến mất. Cả `for` và `keep_firing_for` có thể bị ảnh hưởng bởi sự thay đổi identity labels.

### Khi nào không nên giữ firing lâu?

- Alert yêu cầu nhận biết **khôi phục gần thời gian thực**.
- Alert có hành động tự động hoặc chi phí on-call rất cao khi giữ trạng thái.
- Nguyên nhân là metric missing kéo dài; giữ firing quá lâu có thể **che sự cố telemetry**.

Chọn keep window nhỏ có cơ sở từ flapping thực tế; vẫn cần alert về **No data** riêng. Hành vi Alertmanager `group_wait`/`repeat_interval` là một tầng khác, không thay thế `keep_firing_for` ở Prometheus.

## 11. Sơ đồ vòng đời của một alert instance

```mermaid
stateDiagram-v2
    [*] --> Inactive
    Inactive --> Pending: expr trả labelset\n(for > 0)
    Inactive --> Firing: expr trả labelset\n(for = 0)
    Pending --> Firing: liên tục active đủ for
    Pending --> Inactive: expr không còn labelset
    Firing --> Inactive: điều kiện hết,\nkhông giữ firing
    Firing --> Keeping: điều kiện hết,\nkeep_firing_for > 0
    Keeping --> Firing: vi phạm trở lại\ntrong keep window
    Keeping --> Inactive: hết keep window
```

`Keeping` ở sơ đồ chỉ là **trạng thái minh họa cho thời gian giữ FIRING**, không phải một giá trị `alertstate` mới được Prometheus xuất. Trạng thái được thể hiện trong `ALERTS` thường là `pending` hoặc `firing` khi còn active.

### Alert có thể firing mà Alertmanager không gửi thông báo

Nguyên nhân có thể gồm:

- Silence hoặc inhibition chặn thông báo.
- Route không match receiver kỳ vọng.
- `group_wait` chưa kết thúc hoặc đã group alerts.
- Receiver/credential/network gặp lỗi.
- Prometheus chưa cấu hình/không kết nối Alertmanager.

Không dùng duy nhất `ALERTS{alertstate="firing"}` để kết luận notification đã tới pager. Kiểm tra Alertmanager UI/API và pipeline gửi.

## 12. `labels`: danh tính, phân tuyến và nhóm cảnh báo

`labels` gắn các nhãn bổ sung hoặc ghi đè nhãn trùng của alert instance:

```yaml
- alert: ApiScrapeDown
  expr: up{job="api"} == 0
  for: 3m
  labels:
    severity: page
    team: platform
    service: api
    environment: prod
```

Những nhãn thường hữu ích:

| Label | Vai trò | Ví dụ |
| --- | --- | --- |
| `alertname` | Loại cảnh báo (Prometheus tự đặt từ `alert`) | `ApiScrapeDown` |
| `cluster` | Phân biệt cluster | `prod-hcm` |
| `environment` | Production/staging | `prod` |
| `service` | Đơn vị dịch vụ | `orders` |
| `team` | Owner/receiver routing | `platform` |
| `severity` | Mức ưu tiên theo quy ước | `page`, `warning` |
| `instance` | Target cụ thể | `api-1:8080` |
| `namespace` | Không gian Kubernetes khi có | `payments` |

**Không tự đặt bừa severity values**: Alertmanager routes phải dùng cùng contract. Nếu receiver match `severity="critical"` nhưng rule gửi `severity="page"`, route có thể không như dự tính.

### Label mới có thể ghi đè label cũ

Nếu expr đã trả `service="orders"` nhưng rule có:

```yaml
labels:
  service: api
```

label `service` ở alert output bị đặt thành `api`. Nếu rule đang tổng hợp nhiều services, hành động này có thể **gộp các alert instances vốn khác service**, làm sai identity và routing. Tránh ghi đè nhãn nguồn có ý nghĩa trừ khi thực sự muốn chuẩn hóa.

### Labels không phải nơi để nhét nội dung dài

Không đưa stack trace, exception message, request ID, tên người dùng, raw URL hay giá trị float hiện tại vào labels. Chúng tạo cardinality/alert identity churn và có thể chứa dữ liệu nhạy cảm. Dùng annotations đã tổng quát hóa, logs/traces phù hợp hoặc runbook link được cấp quyền.

## 13. `annotations`: mô tả cho người xử lý, không dùng làm khóa định danh

Annotations thường chứa nội dung phục vụ ứng cứu:

```yaml
annotations:
  summary: "Tỷ lệ lỗi 5xx cao ở {{ $labels.service }}"
  description: |
    Error ratio >5% trong ít nhất 10 phút.
    Giá trị tại kỳ đánh giá gần nhất: {{ $value }}.
    Kiểm tra gateway metrics, các instances và deployment gần đây.
  runbook_url: "https://runbooks.example.org/api/high-error-ratio"
  dashboard_url: "https://grafana.example.org/d/api-health"
```

| Annotations | Mục đích |
| --- | --- |
| `summary` | Một câu ngắn tóm tắt điều đang sai |
| `description` | Bằng chứng đo, ngưỡng, ý nghĩa, bước điều tra |
| `runbook_url` | Quy trình đã duyệt |
| `dashboard_url` | Panel giúp khoanh vùng |
| `impact` | Phạm vi ảnh hưởng đã biết, **không bịa** mức độ |

Tên khóa annotation không phải một tập cố định bắt buộc: `summary`/`description` là quy ước phổ biến. Receiver templates có thể mong đợi những khóa nhất định, nên đội vận hành nên thống nhất schema.

### Khác với labels

- **Labels** tham gia nhận diện/routing/grouping/silences của alerts.
- **Annotations** dùng để **giải thích**, có thể thay giá trị giữa các lần đánh giá mà không cố ý tạo identity mới.
- Annotations cũng là dữ liệu được gửi tới hệ thống thông báo, cần tránh secrets/PII và URL truy cập không phù hợp.

**Ví dụ phản mẫu:**

```yaml
# KHÔNG KHUYẾN NGHỊ:
labels:
  current_error_ratio: "{{ $value }}"
```

Error ratio biến động từng chu kỳ có thể làm labels thay đổi liên tục. Chuyển sang:

```yaml
annotations:
  current_error_ratio: "{{ $value }}"
```

## 14. Template variables: `$labels`, `$value`, `$externalLabels`

Prometheus hỗ trợ **Go template syntax** trong values của alert `labels` và `annotations`:

```yaml
annotations:
  summary: "Target {{ $labels.instance }} lỗi scrape"
  description: |
    job={{ $labels.job }}
    value={{ $value }}
    prometheus_cluster={{ $externalLabels.cluster }}
```

| Biến | Nội dung | Chú ý |
| --- | --- | --- |
| `$labels.<key>` | Nhãn từ **phần tử kết quả expr** | Không có key nếu đã aggregate bỏ nhãn |
| `$value` | Giá trị sample của phần tử result | Không tự mang đơn vị; tùy expr là ratio, bytes, giây... |
| `$externalLabels.<key>` | External labels cấu hình của Prometheus | Dùng nếu có cấu hình; không nhầm metric labels |
| `$externalURL` | URL ngoài Prometheus được cấu hình | Hữu ích tạo liên kết đúng hệ thống |

Nếu `expr` là `up == 0`, `$value` thường là **0**, không phải 1 đại diện Boolean true. Nếu `expr` là `ratio > 0.05` không `bool`, `$value` là **ratio gốc** của phần tử (ví dụ 0.08), không phải 1.

### Nhãn biến mất vì aggregation

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
) > 10
```

Output chỉ giữ `cluster`/`service`. Trong annotations:

```yaml
annotations:
  summary: "{{ $labels.cluster }}/{{ $labels.service }} có 5xx rate cao"
```

là hợp lý. Còn `{{ $labels.instance }}` không thể tự suy ra instance gốc sau khi đã tổng hợp. Muốn tìm instance gây lỗi, đặt link dashboard/runbook hoặc alert riêng có identity theo instance.

### Templates có thể query bổ sung, nhưng cần tiết chế

Go templates của Prometheus có thể hỗ trợ hàm như `query`, `humanize` và cấu trúc điều kiện. Tuy nhiên Prometheus **render template trên mỗi evaluation cho mỗi alert instance**; query phụ nặng có thể làm rule evaluation tốn chi phí và phát sinh lỗi khi data missing. Đối với alert vận hành, ưu tiên nội dung ngắn lấy ngay từ `$labels`/`$value`; đẩy phân tích phức tạp vào dashboard/runbook.

## 15. YAML quoting, multiline và ký tự template

YAML là dữ liệu cấu hình, không phải ngôn ngữ PromQL. Một vài quy tắc giúp tránh syntax lỗi:

### Dùng `|` cho expr nhiều dòng

```yaml
- alert: ApiHighErrorRatio
  expr: |
    (
      sum by (service) (
        rate(http_requests_total{status=~"5.."}[5m])
      )
      /
      sum by (service) (
        rate(http_requests_total[5m])
      )
    ) > 0.05
  for: 5m
```

`expr: |` nối các dòng thành **một chuỗi nhiều dòng hợp lệ**, PromQL parser xử lý whitespace bình thường.

### Quote template-containing strings

```yaml
annotations:
  summary: "Target {{ $labels.instance }} down"
  description: |
    Giá trị {{ $value }}.
    Xem dashboard và runbook trước khi xử lý.
```

Dấu `{{ ... }}` là syntax của template **bên trong chuỗi YAML**. Quote double hoặc dùng block scalar giúp tránh YAML diễn giải nhầm ký tự đặc biệt.

### Đừng trộn alert và record

```yaml
# Sai mục đích: không định nghĩa cùng một rule vừa là record vừa alert.
- alert: ApiScrapeDown
  record: api:up:state
  expr: up == 0
```

Một rule là **alerting** hoặc **recording**, không phải cả hai. Trước khi thêm vào production, chạy `promtool check rules`.

## 16. Một alert mẫu theo Counter: error ratio

Giả sử Counter có schema:

```text
http_requests_total{cluster="prod",service="orders",instance="api-1",status="200"}
http_requests_total{cluster="prod",service="orders",instance="api-1",status="500"}
http_requests_total{cluster="prod",service="orders",instance="api-2",status="200"}
http_requests_total{cluster="prod",service="orders",instance="api-2",status="503"}
```

Tỷ lệ 5xx trong năm phút:

```promql
sum by (cluster, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

Nếu kết quả:

```text
{cluster="prod",service="orders"} 0.08
{cluster="prod",service="catalog"} 0.02
```

thì `> 0.05` chỉ giữ **orders**, với value **0.08**, không phải 1. Alert:

```yaml
- alert: ApiHighErrorRatio
  expr: |
    (
      sum by (cluster, service) (
        rate(http_requests_total{status=~"5.."}[5m])
      )
      /
      sum by (cluster, service) (
        rate(http_requests_total[5m])
      )
    ) > 0.05
  for: 10m
  labels:
    severity: warning
    team: platform
  annotations:
    summary: "5xx > 5% ở {{ $labels.service }}"
    description: "Tỷ lệ quan sát: {{ $value }}; xét traffic và data coverage."
```

### Vì sao `rate` phải trước `sum`?

Mỗi instance có Counter có thể reset độc lập khi restart. `sum(rate(counter[5m]))` cho Prometheus phát hiện reset ở **từng series**, rồi cộng tốc độ. Nếu gộp Counter thô rồi tính rate, reset một instance có thể tạo spike giả hoặc bị instance khác che mất.

### Giới hạn của tỷ lệ 5xx

- Nếu denominator bằng 0, kết quả có thể `NaN`.
- Nếu toàn bộ metric missing/stale, expr có thể rỗng → alert **không firing**.
- `5xx` không phải định nghĩa hoàn chỉnh của **bad request** cho mọi SLO: client timeout, gateway drop, business error trả 200... có thể bị bỏ sót.
- Traffic thấp có thể làm ratio dao động mạnh; đặt `for`/ngưỡng theo mục tiêu thật, xem cả request volume.

## 17. Alert cho Gauge: disk available và tuổi sự kiện

### Disk available dưới 10%

```yaml
- alert: NodeFilesystemLowAvailable
  expr: |
    (
      node_filesystem_avail_bytes{job="node",fstype!~"tmpfs|overlay"}
      /
      node_filesystem_size_bytes{job="node",fstype!~"tmpfs|overlay"}
    ) < 0.10
    and on (job, instance, device, mountpoint, fstype)
    node_filesystem_readonly{job="node",fstype!~"tmpfs|overlay"} == 0
  for: 15m
  labels:
    severity: warning
    team: platform
  annotations:
    summary: "Filesystem gần đầy: {{ $labels.instance }} {{ $labels.mountpoint }}"
    description: "Tỷ lệ available thấp; kiểm tra dung lượng và tiến trình ghi."
```

Ví dụ trên lọc filesystem read-write theo metric `node_filesystem_readonly` (0 là writable), nhưng còn tùy filesystem/device inventory và labels thực tế. Nếu metric readonly vắng mặt, phép `and` có thể loại mất phần tử. Để triển khai, phải kiểm tra bộ nhãn của cả hai vectors và đảm bảo query thực sự trả những filesystem mong muốn.

### Batch quá hạn theo event timestamp

Giả sử Gauge `batch_last_success_timestamp_seconds` lưu **Unix seconds của sự kiện thành công cuối**, không phải sample timestamp:

```yaml
- alert: BatchSuccessOverdue
  expr: |
    (
      time() -
      batch_last_success_timestamp_seconds{job="batch",task="import_orders"}
    ) > 900
  for: 2m
  labels:
    severity: warning
    team: data-platform
  annotations:
    summary: "Batch import_orders chưa thành công > 15 phút"
    description: "Độ tuổi event gần nhất: {{ $value }} giây."
```

**Bẫy:** nếu Gauge **chưa từng tồn tại** hoặc đã stale, `time()-metric` là vector rỗng; alert không phát. Cần signal riêng cho “job chưa từng thành công” hoặc metric bắt buộc biến mất, theo hợp đồng instrumentation.

## 18. `absent`, `up` và No data: ba trường hợp khác nhau

### A. Target được theo dõi nhưng scrape thất bại

```yaml
- alert: ApiScrapeDown
  expr: up{job="api"} == 0
  for: 3m
```

### B. Toàn bộ job không còn target nào được chọn

```yaml
- alert: ApiNoTargets
  expr: absent(up{job="api"})
  for: 5m
```

`absent(up{job="api"})` chỉ phát hiện **không có bất kỳ series nào** cho selector. Nếu job có 10 replicas mà 9 replicas biến mất, còn 1 replica, hàm `absent` **không firing**.

### C. Target UP nhưng metric bắt buộc vắng mặt

Giả sử mọi API target được instrument `api_requests_total` ngay khi start:

```yaml
- alert: ApiRequiredCounterMissing
  expr: |
    (up{job="api"} == 1)
    unless on (job, instance)
    api_requests_total{job="api"}
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "Thiếu Counter trên {{ $labels.instance }}"
```

`unless` giữ phần tử `up=1` phía trái nếu không có bất kỳ series `api_requests_total` cùng `job,instance`. Nó kiểm tra hiện diện, **không kiểm tra Counter có tăng hay không**.

### D. Mất bớt replicas

Khi có contract **tối thiểu 3 targets**:

```promql
(count(up{job="api"}) or vector(0)) < 3
```

Kết quả có thể tạo alert về **số lượng target** đang được theo dõi, không phải số targets khỏe. Với autoscaling, số replicas kỳ vọng thay đổi; nên so với desired replicas của orchestrator chứ không hard-code 3.

**Không đồng nhất:** `up=0` (scrape thất bại), `up` absent (không được chọn/target mất), và metric ứng dụng absent khi `up=1` (instrumentation/metric relabeling).

## 19. Labels ổn định: tránh alert flapping khi giá trị thay đổi

### Phản mẫu 1 — Dynamic severity theo `$value`

```yaml
labels:
  severity: "{{ if gt $value 0.20 }}page{{ else }}warning{{ end }}"
```

Về mặt template có thể thay severity theo ngưỡng, nhưng nó làm **labelset thay đổi** khi value dao động quanh 0.20. Điều này có thể tạo **một alert identity mới**, reset `for`, làm thay đổi routing và tăng notification churn. Không dùng kiểu này nếu chưa có thiết kế rõ ràng.

**Cách ổn định hơn:** dùng **hai alert rules** có ngưỡng và `for` riêng, label severity tĩnh:

```yaml
- alert: ApiErrorRatioWarning
  expr: api:error_ratio5m > 0.05
  for: 10m
  labels:
    severity: warning

- alert: ApiErrorRatioCritical
  expr: api:error_ratio5m > 0.20
  for: 3m
  labels:
    severity: page
```

Ở đây `api:error_ratio5m` là **tên recording rule giả định** đã được định nghĩa riêng. Nếu không có rule ấy thì biểu thức không tạo alert. Thiết kế Alertmanager inhibition phù hợp để warning không gửi thông báo trùng khi critical cùng sự cố.

### Phản mẫu 2 — Đổi nhãn giữa các kỳ

Giả sử biểu thức source chứa `pod` thay đổi sau rollout:

```text
Kỳ 1: {alertname="ApiErrorRatioHigh",pod="api-abc"} -> PENDING
Kỳ 2: {alertname="ApiErrorRatioHigh",pod="api-def"} -> alert khác
```

Nếu cần một alert **theo service**, hãy aggregate `sum by(cluster,service)` để bỏ `pod`/`instance` khỏi output, và đặt labels ổn định. Nếu cần phát hiện từng pod thật, giữ `pod` và chấp nhận identity mới là đúng khi pod đổi.

## 20. Quy tắc đặt nhãn theo cấp: nguồn, group, rule và external labels

Nhãn của alert có thể xuất phát từ:

1. **Labels của phần tử trong kết quả `expr`** (sau aggregation/vector matching).
2. **Labels ở group** (nếu cấu hình hỗ trợ).
3. **Labels ở từng rule**, có thể ghi đè khi trùng tên với group/input.
4. **External labels** của Prometheus được thêm theo cơ chế liên lạc với hệ thống ngoài, ví dụ Alertmanager, khi thích hợp.

Ví dụ:

```yaml
groups:
  - name: api-health
    labels:
      team: shared-platform
      environment: prod
    rules:
      - alert: ApiScrapeDown
        expr: up{job="api"} == 0
        labels:
          team: api-platform
          severity: page
```

Ở alert output, `team="api-platform"` ở rule được ưu tiên so với `team="shared-platform"` ở group.

### `external_labels` không thay thế metadata của source

`external_labels` thường dùng để phân biệt Prometheus replica/cluster khi gửi alerts/remote write ra ngoài. Ví dụ một server có `cluster="hcm-prod"`. Nhưng nếu bạn muốn **tổng hợp per-cluster ngay trong `expr`**, cần hiểu nhãn `cluster` hiện diện trong **TSDB input series** hay chỉ được thêm ở ngoài. Không mặc định `sum by(cluster)` sẽ thấy `external_labels.cluster` nếu target metrics chưa được gắn nhãn này tại ingest.

### Tránh nhãn trùng gây identity sai

Nếu hai Prometheus replicas HA gửi cùng alert đến một Alertmanager, cần thiết kế external labels và cách dedup đúng mô hình HA; không tự xóa `replica`/`prometheus` labels mà chưa hiểu cách AM group/dedup. Nhãn có thể quyết định alert instances có được coi là cùng một sự cố hay không.

## 21. Alertmanager: rule không đồng nghĩa notification policy

Mối quan hệ:

| Vấn đề | Prometheus alerting rule | Alertmanager |
| --- | --- | --- |
| Điều kiện xấu là gì? | `expr` | Không định nghĩa lại PromQL condition |
| Lỗi cần kéo dài bao lâu trước firing? | `for` | Không thay `for` |
| Giữ trạng thái firing sau khi expr hết? | `keep_firing_for` | Không thay trực tiếp |
| Ai nhận cảnh báo? | Gắn labels như `team`/`severity` | Routing tới receiver |
| Gom alerts thành nhóm? | Đầu ra labels ảnh hưởng khả năng group | `group_by` và grouping intervals |
| Silence/đặt lịch im lặng? | Không | Silences |
| Critical che warning? | Không phải trách nhiệm rule đơn lẻ | Inhibition |
| Gửi lặp khi sự cố còn firing? | Đánh giá và chuyển alert states | `repeat_interval` và notification log |

### Ví dụ Alertmanager route rút gọn

```yaml
route:
  receiver: general
  group_by: ["alertname", "cluster", "service"]
  routes:
    - receiver: platform-oncall
      matchers:
        - team="platform"
        - severity="page"
receivers:
  - name: general
  - name: platform-oncall
```

Đây là **ví dụ về routing labels**, không phải file Alertmanager hoàn chỉnh để triển khai: các receiver chưa cấu hình webhook/email/chat integration, authentication hoặc secrets. Không đưa file này vào production rồi mong tự gửi tin nhắn.

### `for` và `group_wait` khác nhau

Nếu `for=5m`, Prometheus chờ điều kiện đủ 5 phút để firing. Sau đó, Alertmanager có thể chờ thêm `group_wait` trước khi gửi notification đầu tiên. Vì vậy latency từ lúc sự cố bắt đầu đến lúc on-call nhận tin có thể lớn hơn `for`.

## 22. Giám sát bản thân alerting engine bằng `ALERTS`

Prometheus công bố series tổng hợp về trạng thái:

```promql
ALERTS{alertname="ApiScrapeDown",alertstate="pending"}

ALERTS{alertname="ApiScrapeDown",alertstate="firing"}

sum by (alertname, alertstate) (
  ALERTS
)
```

`ALERTS` thường có giá trị **1** khi alert instance ở trạng thái tương ứng, và series trở nên stale khi trạng thái ấy kết thúc. Vì vậy `sum(ALERTS)` có thể được dùng để **đếm active alert instances đang có** trong một nhóm, với giả định đầu vào là các series có value=1.

### Cần kiểm tra thêm rule-group metrics

```promql
# Số kỳ đánh giá rule group bị bỏ lỡ (nếu metric có trên phiên bản).
rule_group_iterations_missed_total

# Thời gian gần đây một nhóm thực thi rules, tùy metric/version.
prometheus_rule_group_last_duration_seconds
```

Với lỗi đánh giá, xem Prometheus UI **Status → Rules**, logs và các self-metrics phiên bản đang chạy. **Không tự giả định** mọi metric self-monitoring có cùng labels giữa các phiên bản.

### Alert firing nhưng `ALERTS` biến mất?

Có thể do Prometheus restart/lỗi, rule bị đổi tên/labels, rule evaluation hỏng hoặc query của người kiểm tra đang ở time range không phù hợp. Cần giám sát Prometheus từ bên ngoài và có HA nếu dịch vụ phụ thuộc nghiêm trọng vào cảnh báo; tự giám sát bằng chính server đang down là không đủ.

## 23. `limit` và `query_offset` ở rule group: liên quan gì?

### Giới hạn số alert instances

```yaml
groups:
  - name: api-health
    interval: 30s
    limit: 1000
    rules:
      - alert: ApiScrapeDown
        expr: up{job="api"} == 0
        for: 3m
```

`limit` có thể giới hạn số alerts do **một rule** tạo. Nếu vượt giới hạn, evaluation của rule có thể thất bại và **kết quả bị loại**; đây là một cơ chế bảo vệ tải, **không phải cách ưu tiên 1000 alerts đầu rồi giữ chúng**. Khi viết rule có `group by(user_id)` hoặc output cardinality quá lớn, cần sửa design chứ không chỉ tăng limit.

### Dời rule evaluation với nguồn ingest chậm

```yaml
groups:
  - name: delayed-batch-metrics
    interval: 30s
    query_offset: 1m
    rules:
      - alert: BatchProcessingRateLow
        expr: |
          sum by (job) (
            rate(batch_processed_total{job="batch"}[10m])
          ) < 1
        for: 5m
```

`query_offset` dời timestamp mà PromQL dùng để chọn samples về **quá khứ** nhằm chờ dữ liệu đến. Điều đó tạo **độ trễ đánh giá tín hiệu hiện tại**, không sửa source timestamp sai, missing ingest hoặc samples bị từ chối. **Không dùng offset lớn cho cảnh báo cần phản ứng ngay** như target down.

## 24. Cú pháp và validation: `promtool check rules`

Một file rule không nên được đưa vào production chỉ vì YAML nhìn hợp mắt. Lỗi phổ biến gồm sai indent, thiếu `groups`, `expr` không parse, tên/nhãn không hợp lệ, sai chữ ký hàm hoặc rule group trùng tên.

### Trước khi deploy

```bash
# Kiểm tra cú pháp và cấu trúc rules file.
promtool check rules ./alerts.yml

# Nếu muốn kiểm tra cả cấu hình Prometheus và rule_files:
promtool check config ./prometheus.yml
```

`promtool` cần tương thích với **phiên bản Prometheus mục tiêu**; flag/function mới có thể chưa được bản cũ hỗ trợ. Phần `prometheus.yml` phải có:

```yaml
global:
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/alerts.yml
```

Đây chỉ là **đoạn cấu hình minh họa**; không phải file đầy đủ gồm scrape configs. Path phải tồn tại trong môi trường chạy Prometheus (pod/container/host), không chỉ trên laptop.

### Sau deploy

1. Xem trạng thái load/last evaluation trong **Status → Rules**.
2. Kiểm tra `/api/v1/rules` và `/api/v1/alerts` khi cần đối chiếu automation.
3. Quan sát `ALERTS` trong PromQL.
4. Thử dữ liệu vi phạm có kiểm soát ở staging.
5. Kiểm tra Alertmanager routing/test receiver theo quy trình vận hành.

Nếu server có hỗ trợ config reload bằng SIGHUP hoặc HTTP lifecycle endpoint, chỉ dùng **cơ chế đã được bật và cho phép**. Không mặc định gọi `POST /-/reload` sẽ hoạt động: HTTP reload cần bật lifecycle tương ứng.

## 25. Unit test alerting rule: kiểm tra `for` và templates bằng `promtool`

Giả sử file `alerts.yml` trong lab:

```yaml
groups:
  - name: api-health
    interval: 1m
    rules:
      - alert: ApiScrapeDown
        expr: up{job="api"} == 0
        for: 2m
        labels:
          severity: page
          team: platform
        annotations:
          summary: "API target {{ $labels.instance }} down"
```

Tạo **test rules file** `alerts_test.yml`:

```yaml
rule_files:
  - alerts.yml
evaluation_interval: 1m

tests:
  - name: api-down-for-two-minutes
    interval: 1m
    input_series:
      - series: 'up{job="api",instance="api-1:8080"}'
        values: '0 0 0 0 1 1'
      - series: 'up{job="api",instance="api-2:8080"}'
        values: '1 1 1 1 1 1'

    alert_rule_test:
      # Kỳ t=1m: api-1 đang PENDING, chưa FIRING.
      - eval_time: 1m
        alertname: ApiScrapeDown
        exp_alerts: []

      # Kỳ t=3m: api-1 đã vi phạm đủ for=2m.
      - eval_time: 3m
        alertname: ApiScrapeDown
        exp_alerts:
          - exp_labels:
              job: api
              instance: "api-1:8080"
              severity: page
              team: platform
            exp_annotations:
              summary: "API target api-1:8080 down"

      # Kỳ t=5m: api-1 đã up=1 nên không còn FIRING.
      - eval_time: 5m
        alertname: ApiScrapeDown
        exp_alerts: []
```

Chạy trong thư mục có đúng hai file test và rules:

```bash
promtool check rules alerts.yml
promtool test rules alerts_test.yml
```

**Vì sao test có ý nghĩa?** `promtool test rules` đánh giá rule trên **input_series nhân tạo**, xác minh alert firing và expanded labels/annotations tại các thời điểm. Với `for`, test cần kiểm tra ít nhất một mốc **trước** và **sau** ngưỡng.

### Đọc chính xác kỳ evaluation

Ở `t=0m`, biểu thức đã trả `up=0` cho api-1 → Pending. Ở `t=1m` vẫn pending, `t=2m` trở đi có thể firing. File test kiểm tra tại `3m` để tránh dựa vào sự khác biệt ở đúng biên. Ở `t=4m`, `up` trở lại 1 nên đến `t=5m` không còn firing; `keep_firing_for` mặc định 0.

Không cần tắt target production để thực hành; unit test chạy dữ liệu mô phỏng và không thay đổi traffic thật.

## 26. Debug năm nhóm lỗi thường gặp

| Dấu hiệu | Nguyên nhân thường gặp | Kiểm tra |
| --- | --- | --- |
| Rule không xuất hiện trong Status → Rules | Chưa khai báo `rule_files`, path không mount, reload/load lỗi | Cấu hình, logs, `promtool check config` |
| Expression browser có giá trị nhưng alert không active | Query eval timestamp/labels khác, expr dùng `bool` hoặc filter sai | Chạy lại nguyên expr ở cùng mốc |
| Alert PENDING mãi | Điều kiện bị mất giữa các kỳ, labels thay đổi, `for` dài, scrape gaps | `ALERTS{alertstate="pending"}`, timeline input |
| Alert quá nhiều instances | Chưa aggregate, giữ `route/status/instance` hoặc cardinality cao | `count by(...)`, output labels |
| Alert firing nhưng không có pager | Alertmanager route, silence, inhibition, receiver/network | AM UI, config, logs |
| Annotation trống `instance` | `sum by(service)` đã loại `instance` | Xem expr output labels |
| Label `severity` đổi liên tục | Template theo `$value` | Ổn định labels, chuyển value sang annotation |
| Target biến mất nhưng `up==0` không firing | `up` absent không phải 0 | Thêm `absent(up{...})`/replica inventory |
| Error ratio NaN/rỗng | Denominator 0, numerator absent, missing samples | Kiểm tra good/bad counts, traffic, health |
| Alert nhanh resolve sau data gap | `for`/`keep_firing_for` và data coverage không phù hợp | Kiểm tra staleness, missing-data alerts |
| Rule query lâu/missed evaluations | Cardinality/query window quá nặng | Query profiling, group metrics, recordings |
| Template lỗi | Biến không tồn tại, Go template syntax sai, query phụ tốn | `promtool test rules`, logs |

### Checklist chẩn đoán theo thứ tự

**Bước 1:** Kiểm tra rules file đã load và evaluation có lỗi không.

**Bước 2:** Copy **nguyên `expr`** sang Prometheus Table tại cùng evaluation time, xem những series nào còn.

**Bước 3:** Kiểm tra labels thật của output; đối chiếu với `$labels` trong annotations và `on/by` của PromQL.

**Bước 4:** Dùng `ALERTS{alertname="..."}` để phân biệt pending/firing, so với timeline `for`.

**Bước 5:** Kiểm tra `up`, missing target, missing metric, scrape duration, remote-write lag nếu biểu thức rỗng.

**Bước 6:** Nếu alert firing nhưng không có thông báo, chuyển sang Alertmanager UI/route/silences, không sửa ngưỡng expr vô căn cứ.

**Bước 7:** Viết regression test trong `promtool test rules` cho tình huống vừa gặp, trước khi rollout fix.

## 27. Một cấu hình tham khảo nhiều mức độ, có phân tách No data

File ví dụ minh họa các tầng khác nhau:

```yaml
groups:
  - name: api-critical-health
    interval: 30s
    labels:
      environment: prod
      team: platform
    rules:
      # Khi target vẫn tồn tại nhưng scrape thất bại.
      - alert: ApiTargetScrapeFailed
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: page
        annotations:
          summary: "Scrape fail: {{ $labels.instance }}"
          description: "Kiểm tra network, TLS, auth, port và exporter."

      # Khi toàn bộ job biến mất khỏi instant selector.
      - alert: ApiJobNoTargets
        expr: absent(up{job="api"})
        for: 5m
        labels:
          severity: page
        annotations:
          summary: "Không còn target nào của job api"

      # Có target UP nhưng Counter bắt buộc vắng mặt.
      - alert: ApiRequiredMetricMissing
        expr: |
          (up{job="api"} == 1)
          unless on (job, instance)
          api_requests_total{job="api"}
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Thiếu Counter ở {{ $labels.instance }}"

  - name: api-quality
    interval: 1m
    labels:
      environment: prod
      team: api
    rules:
      - alert: ApiHigh5xxRatio
        expr: |
          (
            sum by (cluster, service) (
              rate(http_requests_total{job="api",status=~"5.."}[5m])
            )
            /
            sum by (cluster, service) (
              rate(http_requests_total{job="api"}[5m])
            )
          ) > 0.05
        for: 10m
        keep_firing_for: 2m
        labels:
          severity: warning
        annotations:
          summary: "5xx ratio > 5%: {{ $labels.service }}"
          description: "Tỷ lệ hiện đo được: {{ $value }}."
          runbook_url: "https://runbooks.example.org/api/5xx"
```

**Cấu hình là mẫu học thuật, không phải file drop-in**: nó giả định có `api_requests_total`, `http_requests_total` và các nhãn cụ thể, đồng thời có Alertmanager và runbooks phù hợp. Mọi alert phải được nghiệm thu trên metric contract thực của dự án.

### Bốn thông điệp từ cấu hình

1. Một alert **ScrapeDown** không tự xử lý target **mất discovery**.
2. Một alert **ErrorRatio** có thể rỗng khi không có data; cần alert **MetricMissing/JobNoTargets** riêng.
3. `labels` xác định severity, owner và định danh; `annotations` giải thích.
4. `for` và `keep_firing_for` chỉnh chuyển trạng thái của Prometheus; Alertmanager là tầng routing/notifying sau đó.

## 28. Bài tập thực hành có đáp án

### Bài 1 — Nhận dạng các trường

**Đề:** Trong `groups[].rules[]`, trường nào xác định tên alert, biểu thức điều kiện, thời gian chờ, nhãn routing và mô tả?

**Đáp án:** `alert`, `expr`, `for`, `labels`, `annotations` theo thứ tự. `name` ở group là tên nhóm, không phải tên alert.

### Bài 2 — Một rule, ba targets down

**Đề:** `up{job="api"} == 0` trả ba labelsets có `instance` khác nhau.

**Đáp án:** Prometheus có thể tạo **ba alert instances** cùng `alertname` nhưng khác nhãn `instance`, nếu labels khác không bị ghi đè khiến danh tính trùng.

### Bài 3 — `bool` có dùng cho alert down được không?

**Đề:** Rule dùng `expr: up == bool 0`, nhiều targets khỏe.

**Đáp án:** Không phù hợp. `== bool 0` vẫn **trả phần tử cho target khỏe** với value 0; alert engine thấy phần tử tồn tại và có thể coi điều kiện active. Dùng `up == 0` không `bool`.

### Bài 4 — Trạng thái với `for: 3m`

**Đề:** Group đánh giá mỗi 30 giây. Điều kiện xuất hiện từ 10:00:00 và liên tục trả cùng labelset tới 10:03:00.

**Đáp án:** Pending từ 10:00:00, có thể firing tại kỳ 10:03:00. Nếu mất labelset ở 10:02:30, Pending bị ngắt và không firing ở 10:03 theo lần bắt đầu cũ.

### Bài 5 — Không khai báo `for`

**Đáp án:** Mặc định `for=0s`. Phần tử đầu tiên trong `expr` có thể tạo alert firing ở kỳ đánh giá đầu tiên, không qua ba phút Pending.

### Bài 6 — `keep_firing_for` giữ thứ gì?

**Đề:** Alert đã FIRING rồi condition hết; có `keep_firing_for: 2m`.

**Đáp án:** Prometheus giữ alert **FIRING tối đa khoảng hai phút kể từ lần điều kiện cuối được thỏa**; không làm một alert mới đang Pending tự firing. Nó không sửa việc mất telemetry kéo dài.

### Bài 7 — Tên instance trong annotations bị rỗng

**Đề:** `expr: sum by(service)(rate(...)) > 10`, annotation `{{ $labels.instance }}` rỗng.

**Đáp án:** `sum by(service)` đã bỏ nhãn `instance`. Dùng `$labels.service` hoặc link đến bảng per-instance; muốn alert per-instance phải thay aggregation.

### Bài 8 — Thay severity theo giá trị

**Đề:** `severity: "{{ $value }}"` thay đổi mỗi 30 giây.

**Đáp án:** Đây là label **không ổn định**, thay đổi alert identity/routing, có thể gây flapping. Đưa giá trị sang annotation, giữ severity tĩnh hoặc tạo rules riêng với ngưỡng đã định.

### Bài 9 — Tại sao `up==0` không bắt được job biến mất?

**Đáp án:** Khi target bị loại khỏi discovery, `up` có thể **không còn series**; comparison không tạo một phần tử 0. Dùng `absent(up{job="api"})` cho toàn job và inventory/desired replica count khi cần theo từng target.

### Bài 10 — Error ratio 8%, rule ngưỡng 5%

**Đề:** `expr: ratio > 0.05`, sample ratio 0.08. `$value` là bao nhiêu?

**Đáp án:** **0.08**, vì comparison không `bool` lọc và giữ giá trị ratio gốc, không đổi thành 1.

### Bài 11 — Firing nhưng không có notification

**Đáp án:** Kiểm tra Prometheus có gửi alerts tới Alertmanager không, rồi route, silence, inhibition, group_wait, receiver credentials/network. Không tự hạ `for` hoặc đổi `expr` để “kích thông báo”.

### Bài 12 — Đặt `instance` là hằng số cho mọi alert

**Đề:** Rule `up == 0` có `labels: {instance: api}`.

**Đáp án:** Ghi đè `instance` nguồn có thể khiến nhiều alert instances trùng labelset, mất khả năng phân biệt targets, gây route/dedup sai. Không ghi đè nhãn định danh nguồn để tạo “một alert tổng”; nếu muốn tổng hợp phải viết PromQL đúng cấp nhóm.

### Bài 13 — Phân biệt `interval` và `for`

**Đáp án:** `interval` là **nhịp evaluation của group**; `for` là **thời gian labelset phải duy trì active** trước firing. Hai trường không phải số lần scrape.

### Bài 14 — Unit test nên kiểm tra thời điểm nào?

**Đề:** Rule có `for: 2m`, expr bắt đầu trả labelset ở t=0 và giữ đến t=3m.

**Đáp án:** Test một mốc **pending** (ví dụ t=1m, `exp_alerts: []` vì unit test chỉ xét FIRING), một mốc **firing** (t=3m), và một mốc sau khi condition hết để đảm bảo resolve.

### Bài 15 — `labels` hay `annotations` cho runbook?

**Đáp án:** `runbook_url` thường đặt trong **annotations**, vì là thông tin hỗ trợ người xử lý chứ không cần là khóa identity/routing. Mặc dù annotation thay đổi được, hãy giữ URL an toàn và chính xác.

## 29. Checklist trước khi deploy alerting rules

1. Rule nằm trong `groups[].rules[]` và tên group duy nhất trong file?
2. Đã dùng `alert` cho alerting, không trộn với `record`?
3. `expr` trả **instant vector được lọc đúng điều kiện**, không dùng `bool` vô ý?
4. Đã xem **labelsets và values** thực sự trong Prometheus Table?
5. Nếu cần alert per-service, `sum by(cluster,service)` đã bỏ nhãn per-instance đúng mục đích?
6. Nếu cần alert per-instance, `instance`/`pod` còn đủ phân biệt nguồn?
7. Counter đã dùng `rate()` **trước khi tổng hợp** và có đủ samples trong range?
8. Denominator bằng 0/NaN có chính sách xử lý, không ngầm hiểu là 0% lỗi?
9. `up=0`, target absent và metric absent có alerts phù hợp riêng?
10. `for` có phù hợp `evaluation_interval`, độ trễ chấp nhận và mức nhiễu của số đo?
11. `keep_firing_for` có giảm flapping mà không che sự cố telemetry hay giữ page quá lâu?
12. Labels có **ổn định qua các kỳ evaluation**, không chứa `$value` hoặc timestamp thay đổi?
13. Severity/owner/environment/cluster labels nhất quán với Alertmanager routes?
14. Rule-level labels có vô ý ghi đè `service`/`instance` nguồn?
15. Annotations có summary ngắn, description có điều kiện/ngưỡng và runbook?
16. Tất cả `{{ $labels.* }}` có thật trong **expr output** sau aggregation?
17. `$value` được ghi đúng đơn vị: ratio, seconds, bytes, percent hay requests/s?
18. Không có token, secret, PII hoặc raw request identifiers trong labels/annotations?
19. `rule_files` được mount vào đúng path **phía Prometheus**?
20. Đã chạy `promtool check rules` và `promtool check config` với bản phù hợp?
21. Đã chạy `promtool test rules` cho Pending/Firing/Resolved và template expansion?
22. Có kiểm tra rule group `interval`, missed evaluations, `limit`, `query_offset`?
23. Đã xác minh alert xuất hiện trong **Status → Rules/Alerts** và `ALERTS`?
24. Đã thử Alertmanager route/silence/inhibition/receiver trong môi trường được phép?
25. Có giám sát độc lập cho Prometheus và Alertmanager mất kết nối/down?
26. Có owner, escalation policy và quy tắc xử lý alert sau giờ hành chính?
27. Nếu alert mới gây nhiễu, có kế hoạch rollback và ghi nhận feedback/tuning?
28. Đã phân biệt “alert firing” với “notification được gửi/nhận” trong báo cáo?

**Tổng kết:** Một alerting rule trong Prometheus không chỉ gồm một ngưỡng. `alert` đặt tên loại cảnh báo; `expr` chọn **các labelsets vi phạm**; `for` xác định thời gian chờ trước **FIRING**; `keep_firing_for` giữ trạng thái đã firing trong một khoảng khi điều kiện hết; `labels` xác định danh tính/phân tuyến và `annotations` cung cấp ngữ cảnh xử lý. Thiết kế đúng yêu cầu hiểu PromQL vector semantics, lookback/staleness, nhãn kết quả, lịch evaluation và mối liên hệ với Alertmanager. Kiểm thử cả **cú pháp lẫn hành vi Pending/Firing/Resolved** là bước bắt buộc trước khi để một rule ảnh hưởng on-call.

### Tài liệu tham khảo chính thức

- [Prometheus – Alerting rules: alert, expr, for, keep_firing_for, labels, annotations](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Defining recording rules và rule group schema](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Prometheus – Template examples](https://prometheus.io/docs/prometheus/latest/configuration/template_examples/)
- [Prometheus – Querying basics: instant vectors, lookback, staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Operators: bool, vector matching, aggregations](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/)
- [Prometheus – Alertmanager concepts](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [Prometheus – promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
