# Phân biệt cảnh báo được Grafana đánh giá với quy tắc do Prometheus đánh giá

## 1. Tình huống: cùng một PromQL, tại sao có hai nơi phát cảnh báo?

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập metrics, tổ chức nhãn/time series, lưu TSDB, tính PromQL, quản lý recording/alerting rules và làm data source cho Grafana. Khi đội vận hành tạo cảnh báo “API down” trong Grafana, một câu hỏi nền tảng cần trả lời là:

> **Ai thực sự đánh giá điều kiện cảnh báo — Grafana hay Prometheus?**

Kết nối Prometheus vào Grafana cho phép Grafana **truy vấn** dữ liệu Prometheus để hiển thị biểu đồ. Nhưng một rule được tạo bằng Grafana Alerting với loại **Grafana-managed** sẽ được **scheduler của Grafana** đánh giá; Prometheus chỉ **trả lời truy vấn**, không tự động có một alerting rule mới. Ngược lại, một rule trong file `rules.yml` được Prometheus nạp sẽ được **rule manager của Prometheus** đánh giá, dù bạn có thể **nhìn thấy** nó trên giao diện Grafana.

Sự khác biệt này quyết định:

- **Vị trí lưu định nghĩa rule:** Grafana database/provisioning hay Prometheus rules files.
- **Ai chạy evaluation, giữ trạng thái Pending/Firing và chịu lỗi nếu bị down.**
- **Cách xử lý No Data, query error và missing series.**
- **Nơi cấu hình thông báo:** Grafana Alertmanager, Prometheus Alertmanager hoặc mô hình tích hợp được thiết kế riêng.
- **Cách kiểm thử, cập nhật, rollback, audit và tránh tạo hai cảnh báo trùng cho cùng một sự cố.**

**Mục tiêu bài:** đọc được kiến trúc hai đường alerting, cấu hình một ví dụ cho mỗi đường, dự đoán trạng thái và nhãn đầu ra, lựa chọn đúng hệ thống chịu trách nhiệm, kiểm chứng từ UI/API và thiết kế migration không gây bỏ sót hay double page.

## 2. Hai khái niệm không được đánh đồng

| Thuật ngữ | Ý nghĩa chính xác |
| --- | --- |
| **Grafana-managed alert rule** | Rule được **Grafana lưu/quản lý và đánh giá**. Query có thể đọc Prometheus, Mimir, Loki hoặc các backend data sources có hỗ trợ alerting. |
| **Prometheus alerting rule** | Rule được **Prometheus nạp và đánh giá** từ cấu hình/rule files. Nó tạo alert instances khi biểu thức PromQL trả các phần tử phù hợp. |
| **Data source-managed rule trong Grafana** | Rule **do hệ thống data source quản lý/đánh giá**; Grafana có thể hiển thị/quản lý tùy loại data source. |
| **Prometheus data source** | Cấu hình kết nối để Grafana **truy vấn metrics/đọc một số tài nguyên Prometheus**. Không đồng nghĩa Grafana-managed và Prometheus-managed. |
| **Grafana Alertmanager** | Bộ nhận/routing/nhóm/silence thông báo thuộc Grafana Alerting, **không phải engine tính PromQL**. |
| **Prometheus Alertmanager** | Bộ nhận alerts từ Prometheus và các client hỗ trợ, thực hiện routing/grouping/silence/inhibition, **không đánh giá PromQL thay Prometheus**. |

**Điểm cốt lõi:** “Grafana dùng Prometheus” là mô tả **nguồn dữ liệu**, còn “Grafana-managed/Prometheus-managed” mô tả **chủ sở hữu và bộ máy đánh giá rule**.

## 3. So sánh nhanh theo từng trách nhiệm

| Câu hỏi | Grafana-managed | Prometheus-evaluated |
| --- | --- | --- |
| Rule được tạo ở đâu? | Grafana Alerting UI, provisioning/API/Terraform thích hợp | File YAML mà Prometheus đọc hoặc quy trình cấu hình Prometheus |
| Rule được lưu ở đâu? | Kho lưu trữ/configuration của Grafana | Rule files/deployment của Prometheus |
| Engine đánh giá? | Grafana alert scheduler/expression engine | Prometheus rule manager/PromQL engine |
| Lấy dữ liệu Prometheus bằng cách nào? | Grafana gửi query tới Prometheus data source | Prometheus đọc TSDB/local query engine của chính nó |
| Có kết hợp nhiều data sources? | Có khi backend plugins hỗ trợ Grafana Alerting | Không trực tiếp trong một PromQL local; dữ liệu phải hiện hữu trong hệ thống truy vấn |
| Điều kiện firing? | Grafana query + Reduce/Math/Threshold hoặc condition tương đương | `expr` trả instant-vector elements và `for` |
| Thời gian đợi? | Pending period | `for` |
| Giữ firing sau hồi phục? | Keep firing for, trạng thái Recovering | `keep_firing_for`, tiếp tục xem là Firing |
| No Data / Error | Có hành vi cấu hình riêng (Grafana-managed) | Empty vector hoặc lỗi evaluation, cần rule/monitoring bổ sung |
| Nhãn định danh? | Labels của output Grafana expressions và rule labels | Labels của vector PromQL + rule labels |
| Nơi quan sát trạng thái? | Grafana Alerting → Alert rules/instances/history | Prometheus Rules/Alerts UI, `/api/v1/rules`, `/api/v1/alerts`, `ALERTS` |
| Gửi notification thường gặp? | Grafana Alertmanager hoặc Alertmanager ngoài được cấu hình | Prometheus gửi firing alerts tới Alertmanager đã cấu hình |
| Khi Grafana down? | Không tiếp tục đánh giá nếu không còn evaluator Grafana/HA khác | Vẫn đánh giá nếu Prometheus còn chạy |
| Khi Prometheus down? | Query dùng Prometheus có thể lỗi/No Data | Chính evaluator Prometheus đó không còn chạy |
| Rule có xuất hiện trong `ALERTS` của Prometheus? | **Không tự động** | Có, theo nhãn `alertstate` khi active |

**Lưu ý theo phiên bản:** Grafana và Prometheus cập nhật tính năng, giao diện và API theo thời gian. Nội dung này dùng mô hình **Grafana Alerting hiện đại**, không đồng nhất với cơ chế *legacy dashboard alerts* đã được thay thế.

## 4. Hai luồng kiến trúc đặt cạnh nhau

```mermaid
flowchart TB
  subgraph P["Luồng A: Prometheus-managed"]
    E["Exporter / ứng dụng"] --> SCR["Prometheus scrape + TSDB"]
    SCR --> PR["Prometheus rule manager<br/>expr, for, labels, annotations"]
    PR --> PA["Prometheus Alertmanager"]
    PA --> PN["Pager / chat / email"]
  end
  subgraph G["Luồng B: Grafana-managed"]
    SCR -. "Prometheus HTTP query API" .-> DS["Grafana data source query"]
    DS --> GE["Grafana alert scheduler<br/>Reduce / Math / Threshold"]
    GE --> GA["Grafana Alertmanager<br/>hoặc external Alertmanager"]
    GA --> GN["Pager / chat / email"]
  end
```

**Trường hợp đồng thời:** cả Prometheus và Grafana có thể dùng **cùng một time series** rồi đánh giá **hai rule riêng**. Nếu cả hai rule cùng gửi tới on-call, một sự cố vật lý có thể tạo **hai alert identities và hai notifications**. Không có một cơ chế mặc định nào bảo đảm chúng được deduplicate chỉ vì cùng dùng PromQL hoặc cùng datasource.

## 5. Ví dụ Prometheus-managed: rule trong YAML do Prometheus nạp

Giả sử Prometheus đã scrape các targets API và có metric:

```text
up{job="api",instance="api-1:8080"} 1
up{job="api",instance="api-2:8080"} 0
```

Một file rules `api-alerts.yml`:

```yaml
groups:
  - name: api-health
    interval: 30s
    rules:
      - alert: ApiScrapeDown
        expr: up{job="api"} == 0
        for: 3m
        keep_firing_for: 1m
        labels:
          severity: page
          team: platform
        annotations:
          summary: "Scrape thất bại: {{ $labels.instance }}"
          description: |
            Target {{ $labels.instance }} thuộc job {{ $labels.job }}
            liên tục có up=0 ít nhất 3 phút.
          runbook_url: "https://runbooks.example.invalid/prometheus/api-scrape-down"
```

Đây là **file minh họa**, URL runbook không phải endpoint có thật; thay tên metric, labels, ngưỡng, owner và runbook theo hệ thống thực tế.

### Prometheus nạp rule file

```yaml
# Trích đoạn prometheus.yml
global:
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/api-alerts.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - "alertmanager:9093"
```

Prometheus đọc `rule_files`, đánh giá `up{job="api"} == 0` theo nhịp của group và gửi alert đến Alertmanager được cấu hình trong phần `alerting`.

### Cách biểu thức hoạt động

- `instance="api-1:8080"` có `up=1` nên **không xuất hiện** trong output `== 0`.
- `instance="api-2:8080"` có `up=0` nên output vẫn chứa phần tử có **giá trị 0** và các labels tương ứng.
- Vì phần tử được trả về **có mặt**, Prometheus tạo một alert instance Pending, rồi chuyển Firing nếu điều kiện tồn tại đủ `3m`.
- `for` thuộc **Prometheus**, không phải pending period của Grafana.

**Không dùng `up == bool 0` cho alert này**: boolean comparison có thể trả cả targets khỏe với giá trị 0; alert rule xét **sự hiện diện của phần tử**, không coi value=0 là false.

## 6. Cách cập nhật và kiểm tra rule Prometheus

Trước khi triển khai trong môi trường được phép:

```bash
promtool check rules ./api-alerts.yml
promtool check config ./prometheus.yml
```

Sau khi đưa file mới vào đúng mount/path phía Prometheus, quy trình vận hành có thể reload bằng **SIGHUP** hoặc `POST /-/reload` **chỉ khi** Prometheus bật `--web.enable-lifecycle` và đường HTTP quản trị được bảo vệ. **Không cần Grafana chạy để Prometheus nạp rule**.

Đối chiếu qua:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

Hoặc:

```promql
ALERTS{alertname="ApiScrapeDown",alertstate="pending"}
ALERTS{alertname="ApiScrapeDown",alertstate="firing"}
```

**Prometheus Alertmanager không phải nơi viết `expr`.** Alertmanager chỉ nhận alert đã được đánh giá và xử lý routing/grouping/silence/inhibition. Các cấu hình Alertmanager cũng không làm Prometheus tự sinh rule nếu `rule_files` chưa nạp.

## 7. Ví dụ Grafana-managed: Grafana đánh giá dữ liệu do Prometheus cung cấp

Để có logic tương đương, trong **Grafana Alerting** tạo rule mới với loại **Grafana-managed** (thường là loại mặc định).

### Thiết lập theo UI, áp dụng với phiên bản có cấu hình tương ứng

1. Vào **Alerting → Alert rules → New alert rule** (nhãn menu có thể thay đổi tùy phiên bản/cấu hình).
2. Đặt tên, ví dụ `ApiScrapeDownGrafana`, chọn folder và quyền chỉnh sửa phù hợp.
3. Ở **Query A**, chọn **Prometheus data source**, chế độ Instant, truy vấn `up{job="api"}`.
4. Đặt điều kiện **IS BELOW 1** theo **mỗi series** của A, thông qua Threshold/Reduce nếu UI yêu cầu.
5. Chọn evaluation group chạy mỗi **30s**, pending period **3m**, keep firing for **1m** nếu mong muốn.
6. Gắn labels tĩnh `severity=page`, `team=platform`; annotations dùng nhãn từ kết quả, mô tả tác động và runbook.
7. Thiết kế chính sách **No Data** và **Error** thay vì nhận mặc định một cách vô thức.
8. Chọn notification policy/contact point của Grafana Alertmanager hoặc external Alertmanager đã được tích hợp.
9. Dùng **Preview** để xem các series và trạng thái dự kiến, sau đó lưu theo quy trình của nhóm.

**Tại sao dùng query `up` thay vì `up == 0` ở Query A?** Trong Grafana, một cách dễ kiểm soát là query trả **giá trị 0/1 cho mọi target có dữ liệu**, sau đó Threshold kiểm tra **below 1** theo từng instance. Nếu ngay Query A dùng `up == 0`, khi mọi targets khỏe nó trả vector rỗng, có thể kích hoạt **No Data** của Grafana-managed rule dù tình trạng thực tế là **không có target down**.

### Lưu ý về condition có labels

Nếu query A trả nhiều instances, nên dùng cơ chế **multi-dimensional alerts** (Reduce/Math/Threshold thích hợp) để giữ `instance`, `job`. Tránh **Classic condition (legacy)** khi muốn cảnh báo **riêng từng instance**: cơ chế này thường gộp thành **một alert instance** và làm mất các dimension labels của các series nguồn.

## 8. Biểu thức Grafana: A → Reduce B → Threshold C

Một mô hình Grafana-managed rất thường gặp:

```text
Query A  (Prometheus, range 5m)
   |
   v
Expression B (Reduce: last)
   |
   v
Expression C (Threshold: B < 1)
   |
   v
Grafana scheduler xác định Normal / Pending / Alerting
```

Với `up`, instant vector đã là một giá trị hiện tại trên mỗi series nên có thể sử dụng A trực tiếp với Threshold theo phiên bản và UI. Với range query, bước Reduce cần thiết để chuyển mỗi dãy điểm thành một giá trị có thể so sánh.

| Thành phần | Công việc | Điều dễ nhầm |
| --- | --- | --- |
| Query A | Truy vấn data source qua Grafana backend | **Prometheus trả dữ liệu, không quyết định rule Grafana** |
| Reduce B | Biến range/time series thành một số mỗi labelset | Chọn last/mean/max làm thay đổi ý nghĩa |
| Threshold/Math C | Xác định các labelsets vi phạm | Phải bảo đảm giữ dimensions mong muốn |
| Scheduler | Đánh giá theo interval, theo dõi Pending/Firing/Recovering | Không dựa vào việc người dùng đang mở dashboard |
| Notification routing | Gửi active/resolved alerts qua Alertmanager/contact points | Không thay thế bước đánh giá |

### Hai cách query `up` và khác biệt nguy hiểm

```promql
# Dùng cho Prometheus alerting rule: chỉ trả series khi có lỗi.
up{job="api"} == 0

# Dùng Query A Grafana-managed: trả 0/1 cho mỗi target đang có sample.
up{job="api"}
```

Trong Grafana Threshold, đặt `A < 1`. Khi một target biến mất khỏi discovery, `up` **không còn phần tử** cho target ấy; xem tiếp mục No Data/MissingSeries. Không coi điều kiện `A < 1` là thay thế hoàn toàn cơ chế phát hiện target biến mất.

## 9. Vì sao một rule hiển thị trong Grafana không đồng nghĩa Grafana đánh giá?

Grafana có thể **hiển thị data source-managed alert rules**. Với **Prometheus** làm data source, tài liệu Grafana hiện hành cho biết:

- Bật tùy chọn **Manage alerts via Alerting UI** của data source khi muốn hiển thị các Prometheus alert/recording rules ở Grafana Alerting (tùy phiên bản UI).
- Grafana có thể **đọc và hiển thị** rules Prometheus trong Alerting UI.
- **Không thể tạo/sửa trực tiếp Prometheus alert rules trong Grafana** bằng cơ chế data source-managed vì Prometheus không cung cấp Ruler API hỗ trợ thao tác ấy như Mimir/Loki.
- Muốn thay đổi rule Prometheus, chỉnh **rule files/configuration GitOps/operator** rồi reload/redeploy Prometheus theo quy trình.

Đây là điều rất dễ gây sai lầm:

```text
Rule hiển thị trong Grafana Alerting
       ≠
Rule do Grafana đánh giá
```

### Phân biệt với Mimir/Loki

Với **Grafana Mimir** và **Grafana Loki**, Grafana có thể hỗ trợ **tạo/sửa data source-managed rules** thông qua Ruler APIs tương ứng. Khi ấy rule **vẫn được đánh giá tại hệ thống data source**, không phải scheduler của Grafana.

**Đừng tổng quát hóa “Grafana không chỉnh sửa data source-managed rules” cho mọi backend.** Với Prometheus, quyền từ Grafana thường là **xem/import**; với Mimir/Loki, khả năng quản lý có thể khác. Trong Grafana Cloud, một số kiểu data source-managed pre-provisioned đang bị thu hẹp cho stacks mới; phải kiểm tra chính sách của phiên bản/plan.

## 10. Hệ quả của nơi lưu rule và nơi chạy evaluation

### Prometheus-managed

- Source-of-truth là **rules files** hoặc tài nguyên của Operator được biến thành cấu hình Prometheus.
- Rule manager xử lý vòng đời alert; `for`/`keep_firing_for` là tham số của chính Prometheus.
- Khi Grafana bị dừng, Prometheus **vẫn đánh giá rule** nếu Prometheus và Alertmanager còn hoạt động.
- Thay rule không phải sửa dashboard JSON, mà là thay config/rules với đúng quyền deployment.

### Grafana-managed

- Source-of-truth là **rule trong Grafana DB/provisioning/API/Terraform** theo cách đã chọn.
- Grafana scheduler thực hiện queries và expression evaluation.
- Khi Grafana evaluator chết mà không có node HA thay thế, **không còn evaluation** của Grafana-managed rules, dù Prometheus data source vẫn khỏe.
- Nếu Prometheus data source unreachable, Grafana không còn metrics hiện tại; cần xử lý **Error/No Data** và health của cả pipeline.

### Điều quan trọng khi tự động hóa

**Không chỉnh cùng một Grafana rule vừa bằng UI vừa bằng provisioning file như hai nguồn chân lý.** Rules được provision bằng file có thể **không chỉnh sửa được qua UI**, vì lần reload/restart sẽ ghi lại trạng thái theo file. Với Prometheus-managed, GitOps/operator cũng có thể ghi đè sửa tay trong container.

## 11. Đối chiếu câu lệnh, thời gian đợi và cách chuyển trạng thái

| Khái niệm | Grafana-managed | Prometheus-managed |
| --- | --- | --- |
| Chu kỳ đánh giá | Grafana evaluation group interval | Prometheus `evaluation_interval` / rule group `interval` |
| Điều kiện | Grafana query & expression/threshold | PromQL `expr` trả phần tử vi phạm |
| Chờ trước báo động | Pending period | `for` |
| Đã firing | Trạng thái **Alerting** | Trạng thái **Firing** |
| Giữ firing sau điều kiện hết | **Keep firing for**, thường hiển thị **Recovering** | `keep_firing_for`, trạng thái thường tiếp tục **Firing** |
| No Data từ query | Có trạng thái/behavior được cấu hình | Empty vector thường không sinh active alert cho labelset |
| Query lỗi hoặc timeout | Có **Error** state/behavior được cấu hình | Rule evaluation có thể fail; xem logs/self-metrics, không mặc định sinh alert về chính lỗi |
| Series riêng biến mất | Có stale/missing-series policy (Grafana-managed) | Instance không còn trong output; lifecycle theo quy tắc Prometheus |

**Không đồng nhất tên trạng thái UI:** Grafana dùng `Normal`/`Pending`/`Alerting`/`Recovering` và `No Data`/`Error`; Prometheus thường dùng `inactive`/`pending`/`firing`.

## 12. Timeline: cả hai đều yêu cầu điều kiện đủ lâu

Giả sử evaluation interval `30s`, pending/for `2m`, source labelset `instance="api-2"` vi phạm từ 10:00:

| Mốc | Prometheus-managed | Grafana-managed |
| --- | --- | --- |
| 09:59:30 | Inactive | Normal |
| 10:00:00 | Pending bắt đầu | Pending bắt đầu |
| 10:00:30 | Pending | Pending |
| 10:01:00 | Pending | Pending |
| 10:01:30 | Pending | Pending |
| 10:02:00 | Firing | Alerting |
| 10:02:30: điều kiện hết | Inactive hoặc tiếp tục Firing nếu `keep_firing_for>0` | Normal hoặc Recovering nếu Keep firing for >0 |

Đây là timeline **minh họa** với scheduler hoạt động đều, cùng identity labels, đủ samples và không có lỗi truy vấn. Thời điểm thực tế phụ thuộc evaluation jitter, thời điểm scrape, network latency và thời điểm scheduler chạy.

### Lưu ý quan trọng

- **Đừng đặt interval=5m nhưng Pending=1m** rồi kỳ vọng firing chính xác sau 60 giây; bộ máy chỉ phát hiện tại các kỳ evaluation.
- Grafana-managed và Prometheus-managed có thể đánh giá **lệch nhịp** dù cùng interval 30 giây, nên firing timestamps không nhất thiết giống nhau.
- Grafana expression có thể Reduce một range; Prometheus `expr` so sánh instant vector. Nếu logic khác nhau, không được gọi hai rules là tương đương.

## 13. No Data: sự khác biệt lớn nhất trong xử lý sự cố telemetry

Hãy tách ba trường hợp:

1. **Dữ liệu hợp lệ có giá trị 0** — ví dụ `up{instance="x"} 0`.
2. **Không có series nào** — vector rỗng, như target bị rút khỏi discovery.
3. **Không truy vấn được** — query timeout, authorization, DNS, Prometheus data source down.

Ba trường hợp này **không giống nhau**.

### Với Prometheus-managed

```promql
up{job="api"} == 0
```

Nếu `up` vắng mặt hoàn toàn, expression **không trả phần tử**, nên rule này **không tự firing** chỉ vì mất target. Cần quy tắc **riêng** về `absent(up{...})`, giám sát số target mong đợi hoặc alert hệ thống Prometheus/Service Discovery.

```promql
# Chỉ phát khi không có BẤT KỲ series up của job api:
absent(up{job="api"})

# Từng target đang được theo dõi nhưng scrape thất bại:
up{job="api"} == 0
```

`absent` **không phát hiện** một trong mười replicas biến mất nếu chín replicas còn lại vẫn có `up`. Muốn giám sát replica count cần nguồn inventory.

### Với Grafana-managed

Grafana Alerting có thể cấu hình hành vi **No Data** khi evaluation thành công nhưng **không trả dữ liệu nào**:

- **No Data (mặc định trong nhiều phiên bản)**: chuyển trạng thái No Data và có thể sinh alert `DatasourceNoData`.
- **Alerting**: coi không có dữ liệu là điều kiện vi phạm.
- **Normal**: coi không có dữ liệu là trạng thái bình thường — rủi ro che mất telemetry.
- **Keep last state**: giữ trạng thái trước đó, giảm flapping nhưng có thể che data outage kéo dài.

Hành vi cụ thể phụ thuộc pending period và thiết lập của rule. **Không mặc định Grafana coi một vector rỗng là good**, và cũng không mặc định Grafana sẽ làm page nếu chưa cấu hình notification cho No Data.

## 14. `DatasourceNoData` và `DatasourceError` không phải lỗi ứng dụng

Grafana-managed có khả năng tạo những alert instances đặc biệt:

```text
alertname="DatasourceNoData"
alertname="DatasourceError"
```

Các instances này có thể kèm labels như `datasource_uid` và `rulename`, giúp nhận diện **query/rule liên quan**.

| Trạng thái | Diễn giải | Hành động |
| --- | --- | --- |
| `No Data` | Query chạy được nhưng không có dữ liệu phù hợp | Kiểm tra time range, PromQL, labels, scrape, retention |
| `Error` | Query failure/timeout hoặc data source lỗi | Kiểm tra Grafana backend ↔ Prometheus, auth/TLS/network/query load |
| `Alerting` | Giá trị đã vượt điều kiện theo rule | Điều tra SLI/metrics, ảnh hưởng người dùng |
| `Normal` | Điều kiện không vi phạm theo dữ liệu được đánh giá | Không tự đồng nghĩa mọi ứng dụng khỏe |

**Bẫy routing:** `DatasourceNoData` và `DatasourceError` có **labels khác** rule gốc. Nếu policy chỉ match `alertname="ApiScrapeDownGrafana"`, notifications về data source failure có thể đi theo **route khác** hoặc không được ai xử lý.

Thiết kế notification policy riêng cho `DatasourceNoData`/`DatasourceError`, ví dụ route tới đội phụ trách observability, kèm owner/source context. **Không gửi hàng trăm trang trùng** nếu một Prometheus instance lỗi khiến hàng trăm Grafana rules mất dữ liệu.

## 15. Missing series không hoàn toàn giống No Data

Ví dụ Grafana query `up{job="api"}` trả hai series ở kỳ đầu:

```text
up{instance="api-a"} 1
up{instance="api-b"} 0
```

Kỳ sau chỉ còn:

```text
up{instance="api-a"} 1
```

Toàn bộ query **vẫn có dữ liệu** (A), nên không nhất thiết kích hoạt trạng thái **No Data toàn rule**. Nhưng dimension `api-b` **đã biến mất**.

Với Grafana-managed alerts, tài liệu hiện hành mô tả cơ chế **stale alert instances / MissingSeries**:

1. Một alert instance trước đó có identity `api-b`.
2. Instance ấy không còn xuất hiện trong kết quả sau một số evaluation intervals (mặc định thường **2**, tùy cấu hình).
3. Grafana có thể đánh dấu `Normal (MissingSeries)`, resolve rồi loại instance khỏi tập active.
4. Có thể thấy annotation `grafana_state_reason=MissingSeries` trong diễn biến trạng thái.

**Thiết kế hệ thống:** MissingSeries **không khẳng định api-b khỏe lại**. Nó chỉ cho biết instance không còn được query trả về. Nếu cần cảnh báo replica biến mất, phải có **target inventory/desired replicas check** độc lập.

### Tại sao khác Prometheus?

Prometheus-managed alert dùng chính output của `expr` tại mỗi kỳ; khi một labelset không còn output, rule xử lý hết active theo `for/keep_firing_for`. Grafana-managed có một chính sách riêng về **series dimension biến mất**, cần hiểu khi migrate vì alerts có thể resolve khác thời điểm.

## 16. Query error: Grafana và Prometheus không cùng cách “báo lỗi vì lỗi”

Giả sử Prometheus query API trả `503` do query timeout.

### Grafana-managed

Grafana scheduler **là client** gọi Prometheus. Nếu query fail:

- Grafana đánh dấu trạng thái **Error** hoặc xử lý theo rule-level error policy.
- Có thể sinh `DatasourceError` để định tuyến notification.
- Tùy thiết lập có thể chọn Alerting, Normal, Keep last state hoặc Error.
- Rule có query-dependent states; phải phân biệt **metrics xấu** với **không lấy được metrics**.

### Prometheus-managed

Prometheus rule manager đánh giá PromQL cục bộ:

- Nếu query/rule evaluation thất bại, đọc self-metrics/logs và UI/API rules.
- Không nên mặc định một rule bị lỗi sẽ sinh một **alert Firing về chính lỗi evaluation đó**.
- Nếu Prometheus process chết hẳn, rules của nó **không chạy** để thông báo sự cố của chính nó.

**Thực hành quan trọng:** thiết lập **meta-monitoring từ bên ngoài** để kiểm tra Prometheus lẫn Grafana alerting scheduler/Alertmanager. Không giao toàn bộ trách nhiệm “báo khi hệ thống cảnh báo chết” cho chính hệ thống ấy.

## 17. Tại sao `up==0` không nên sao chép nguyên xi giữa hai hệ thống?

Prometheus alerting engine xét **phần tử có mặt** ở `expr`. Grafana-managed thường dùng **query + explicit condition/threshold**.

| Tình huống | Prometheus `expr: up == 0` | Grafana query A=`up`, condition `A < 1` |
| --- | --- | --- |
| Target đang UP=1 | Không có phần tử => không active | A=1, threshold false => Normal |
| Target DOWN=0 | Có phần tử giá trị 0 => active | A=0, threshold true => Pending/Alerting |
| Target bị xóa khỏi discovery | Không có phần tử => không tự cảnh báo | Series có thể thành MissingSeries |
| Job không có target nào | Vector rỗng => rule này không active | Toàn query No Data, xử lý theo policy |
| Prometheus query timeout | Local rule error nếu chính server evaluate fail | Grafana data source Error/timeout |

**Bài học:** so sánh hai engines bằng **cùng ý nghĩa** (target down) nhưng **không nhất thiết cùng PromQL literal**. Nếu muốn một migration tương đương thật sự, phải test đủ case UP, DOWN, ABSENT, timeout và source stale.

## 18. Ví dụ thứ hai: error ratio của dịch vụ

Giả sử có Counter:

```text
http_requests_total{cluster="prod",service="orders",instance="a",status="200"}
http_requests_total{cluster="prod",service="orders",instance="a",status="500"}
http_requests_total{cluster="prod",service="orders",instance="b",status="200"}
http_requests_total{cluster="prod",service="orders",instance="b",status="503"}
```

Tính tỷ lệ lỗi:

```promql
sum by (cluster, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

Đầu ra minh họa:

```text
{cluster="prod",service="orders"} 0.08
{cluster="prod",service="catalog"} 0.02
```

### Prometheus-managed

```yaml
groups:
  - name: api-slo
    interval: 1m
    rules:
      - alert: ApiHigh5xxRatio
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
          team: api
        annotations:
          summary: "5xx >5%: {{ $labels.service }}"
          description: "Ratio đo được là {{ $value }}."
```

Với `orders` ratio 0.08, Prometheus trả một phần tử có value **0.08**, tạo Pending/Firing theo `for`. `catalog` ratio 0.02 không xuất hiện.

### Grafana-managed

1. Query **A** = biểu thức ratio **không có** `> 0.05`; chế độ Instant nếu phù hợp.
2. Threshold trên mỗi series: **A IS ABOVE 0.05**.
3. Evaluation interval **1m**, Pending period **10m**.
4. Labels `severity=warning`, `team=api` và giữ `cluster,service`.
5. Chọn No Data và Error policies riêng.
6. Thiết lập notification routing và annotations theo Grafana templates.

**Tại sao tách threshold khỏi PromQL ở Grafana?** Để query trả kết quả ratio cho cả orders và catalog, Grafana còn biết các series **đang bình thường**. Nếu query A chỉ trả những series vi phạm, những dịch vụ khỏe sẽ biến mất khỏi query result và có thể ảnh hưởng cơ chế MissingSeries/NoData.

### Số liệu không phải SLO chính thức

`5xx` chỉ là một loại lỗi; timeout ở gateway, business failures trả HTTP 200, retry hay các requests bị mất trước instrumentation có thể không được đếm. Hai engines cùng trả 0.08 **không chứng minh nguồn đo đủ đại diện người dùng**.

## 19. Vì sao hai cảnh báo có giá trị khác nhau dù cùng metric?

Một số lý do:

- **Evaluation timestamps khác nhau**: Grafana và Prometheus không nhất thiết đánh giá cùng giây.
- **Query range khác**: Grafana range query rồi Reduce mean/last vs Prometheus instant query dùng `rate(...[5m])`.
- **Step và lookback**: Grafana query window/step có thể khác với Prometheus rule evaluation.
- **Data source khác**: Grafana có thể trỏ tới một Prometheus replica, LB, Mimir, remote-read backend hoặc tenant khác.
- **Những nhãn cố định khác**: Grafana data source đặt custom headers/tenant ID, Prometheus rule đọc TSDB local.
- **Thời điểm rollout**: Prometheus recording rule chưa có sample mới tại Grafana query time.
- **No Data/Error semantics** khác; một bên empty vector, bên kia DatasourceNoData.
- **Aggregation và reducer**: Query A=`sum by(service)(...)` nhưng Grafana Reduce thực hiện bổ sung có thể làm mất dimensions.
- **Chiều so sánh**: `> 0.05` với `>= 0.05` khác tại biên.

Khi so sánh, ghi rõ **query text, datasource UID/URL, evaluation timestamp, interval, reducer, threshold, labels và trạng thái data source** trước khi kết luận rule nào “sai”.

## 20. Nhãn alert và notification không giống nhau chỉ vì cùng tên

Với Prometheus:

```yaml
labels:
  severity: page
  team: platform
annotations:
  summary: "Target {{ $labels.instance }} down"
```

Với Grafana-managed, labels cũng có thể đặt `severity`/`team` nhưng template syntax và biến có **ngữ cảnh Grafana khác**; không sao chép nguyên từng biến template Prometheus và mặc định chúng hoạt động giống hệt.

Những phần cần đối chiếu:

| Thuộc tính | Prometheus | Grafana-managed |
| --- | --- | --- |
| Rule name | `alert: ApiScrapeDown`, thành `alertname` | Tên Grafana rule, có UID/organization/folder metadata |
| Labels từ query | Từ vector `expr` | Từ các dimensions sau pipeline query/expressions |
| Custom labels | `labels: ...` ở rule YAML | Labels trong rule/UI/provisioning |
| Annotation templates | Prometheus Go templates như `{{ $labels.instance }}` | Grafana templates/labels/values theo Grafana Alerting syntax |
| Receiver routing | Prometheus Alertmanager | Grafana Alertmanager mặc định hoặc external Alertmanager được cấu hình |
| Nhãn động | Có thể reset identity và phá `for` | Có thể tạo identities mới/notification churn |

**Nguyên tắc chung:** labels phải **ổn định** để định danh/routing. Mức lỗi hiện tại, thời gian và thông tin mô tả nên ở **annotations**; không gắn user ID, request ID, timestamp hoặc số `$value` thay đổi liên tục vào labels.

## 21. Notification routing: Grafana Alertmanager và Prometheus Alertmanager

### Luồng Prometheus phổ biến

```text
Prometheus rule manager
  -> Prometheus Alertmanager
     -> routing tree: team / severity / cluster
     -> group_wait, group_interval, repeat_interval
     -> silences, inhibition
     -> receiver: pager/chat/email
```

### Luồng Grafana phổ biến

```text
Grafana alert scheduler
  -> Grafana Alertmanager (mặc định trong nhiều cài đặt)
     -> notification policies / contact points
     -> mute timings / templates
     -> receiver: pager/chat/email
```

Grafana cũng có thể **tích hợp Alertmanager bên ngoài** theo khả năng/version, kể cả Prometheus Alertmanager. Nhưng **không tự động** gửi mọi Grafana-managed alert tới cùng Alertmanager chỉ vì đã cấu hình Prometheus làm *metrics data source*.

### Alertmanager là bộ nhận, không phải bộ đánh giá

Hai Alertmanagers có thể nhận cùng một sự cố theo hai quy tắc riêng; đồng thời một Alertmanager có thể nhận alerts từ **nhiều evaluators**. Do đó cần quản trị **đường gửi** một cách tường minh:

- Rule nào đang là source-of-truth?
- Evaluator nào gửi tới Alertmanager nào?
- Labels có ổn định và trùng chính sách dedup không?
- Có silence/inhibition từ nơi người vận hành tưởng là “chính” nhưng không áp dụng cho nơi nhận thật?
- Có contact point nào nhận hai bản sao không?

**Khả năng dedup không phải lời hứa “cùng thông báo text thì hợp nhất”**. Alertmanager chủ yếu dùng labels/fingerprint và cấu hình nhóm; hai alerts khác labels có thể tạo hai identities.

## 22. Khi Grafana chỉ làm giao diện xem Prometheus rules

Một kiểu kiến trúc hoàn toàn hợp lệ:

```mermaid
flowchart LR
    P["Prometheus"] -->|/api/v1/rules và alerts| G["Grafana Alerting UI<br/>chỉ xem Prometheus rules"]
    P -->|"Firing alerts"| A["Prometheus Alertmanager"]
    A --> N["On-call notifications"]
```

Ở đây:

1. Grafana hiển thị Prometheus-managed rules để người vận hành xem chung một nơi.
2. Prometheus vẫn sở hữu YAML, evaluation schedule, pending state và gửi alerts.
3. Grafana UI **không phải điểm bắt buộc** trên đường cảnh báo production.
4. Grafana có thể bị down nhưng Prometheus+Alertmanager vẫn đánh giá/gửi notifications.

**Bẫy thường gặp:** nhìn thấy `ApiScrapeDown` trong Grafana Alerting rồi xóa Grafana data source với suy nghĩ “xóa rule Grafana”. Rule YAML của Prometheus có thể **vẫn còn và tiếp tục firing**. Việc đổi data source connection chỉ thay khả năng Grafana **nhìn/query**, không có nghĩa Prometheus xóa rules.

## 23. Rule mà Grafana có thể tạo khác rule Prometheus chỉ có thể xem

Theo tài liệu Grafana hiện hành:

| Kiểu | Nơi rule thực thi | Grafana UI làm được gì |
| --- | --- | --- |
| **Grafana-managed** | Grafana | Tạo, sửa, xem, quản lý theo quyền và provisioning |
| **Prometheus data source-managed** | Prometheus | **Xem** rules hiện hữu (khi bật cấu hình), **không tạo/sửa trực tiếp** bằng data source-managed editing |
| **Mimir data source-managed** | Mimir Ruler | Có thể tạo/sửa khi có support, permissions và API |
| **Loki data source-managed** | Loki Ruler | Có thể tạo/sửa khi có support, permissions và API |

Như vậy, câu “Grafana quản lý được alert rules” là **chưa đủ chính xác**. Hỏi tiếp “rule type nào?”, “backend là gì?” và “được lưu ở đâu?”.

### Tính năng import/convert không phải phép biến đổi không rủi ro

Grafana có công cụ import data source-managed rules thành Grafana-managed ở các bản hỗ trợ. **Import không nên được hiểu là tắt evaluator cũ tự động ở mọi deployment**. Cần lập kế hoạch cutover, tránh hai rule cùng chạy/gửi page.

## 24. Provisioning: cách quản lý rule bằng code khác nhau

### Với Prometheus

```text
Git repository / Operator CRD / config management
  -> prometheus.yml + rule_files
  -> promtool check rules
  -> SIGHUP hoặc authorized /-/reload
  -> Prometheus Rules API/UI
```

### Với Grafana-managed

```text
Grafana Alerting UI / file provisioning / Terraform / Grafana Alerting APIs
  -> Grafana-managed rule definitions
  -> Grafana DB + scheduler
  -> Grafana Alerting UI / provisioning export
```

**Không dùng `promtool check rules` để validate nguyên một Grafana rule provisioning file** có schema Grafana đặc thù, vì đó không phải `groups: - rules: - alert:...` của Prometheus. Grafana có schemas/API riêng và cần xác minh qua UI/API, preview và môi trường staging.

### Lưu ý file provisioning Grafana OSS/self-managed

Các resources được provision từ files thường **không chỉnh sửa qua UI** theo cách bình thường; muốn đổi phải cập nhật file và restart/reload provisioning theo docs. Trong Grafana Cloud, provisioning từ file local có các hạn chế khác.

**Cấm trộn hai nguồn chân lý:** Prometheus rule YAML không được tự sửa đồng thời ở Pod và GitOps; Grafana provisioned rule không được vừa sửa UI vừa commit file mà không có chiến lược đồng bộ.

## 25. Quy tắc ghi trước khi dùng alert: recording rules ở đâu?

Recording rule tính trước một biểu thức rồi ghi kết quả thành time series. Nó không đồng nghĩa alerting rule:

```yaml
# Prometheus recording rule minh họa
groups:
  - name: api-aggregates
    rules:
      - record: service:http_errors:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
```

Prometheus tạo series mới `service:http_errors:rate5m`. **Grafana-managed alert** có thể truy vấn series này qua Prometheus data source và tự quyết định threshold.

Vì vậy ta có thể có mô hình **hybrid**:

```text
Prometheus scrape/TSDB
  -> Prometheus recording rules
     -> derived metrics
        -> Grafana-managed alert rules
           -> Grafana Alertmanager
```

Ở một số Grafana phiên bản mới, Grafana-managed recording rules cũng có workflow riêng; cần target/backend có khả năng nhận dữ liệu đã được ghi. Không mặc định mọi data source đều hỗ trợ remote write hoặc nhận recording-rule output.

### Evaluation order quan trọng

Nếu Grafana alert cần series của recording rule vừa tính, trong thời điểm rollout có thể gặp **chưa có sample**, delay hoặc window chưa đủ cho `rate`. Việc rule A được đánh giá trước rule B không bảo đảm **đã có thể đọc lại** sample ngay lập tức ở backend. Thiết kế No Data policy và theo dõi freshness.

## 26. Khả năng chịu lỗi: ai chết thì đường cảnh báo nào dừng?

| Tình huống | Grafana-managed | Prometheus-managed |
| --- | --- | --- |
| Một instance Grafana chết, không có Grafana HA | Không có evaluator Grafana cho rules đó | Vẫn chạy nếu Prometheus còn sống |
| Prometheus query source chết | Grafana query bị Error/No Data tùy kết nối | Rule manager của Prometheus chết, không đánh giá |
| Grafana UI frontend truy cập lỗi nhưng scheduler Grafana backend còn sống | Có thể vẫn đánh giá | Không phụ thuộc Grafana UI |
| Prometheus vẫn query được nhưng Alertmanager Prometheus chết | Không ảnh hưởng nếu Grafana route riêng; có thể ảnh hưởng nếu dùng chung AM | Đánh giá được nhưng notification lỗi |
| Grafana Alertmanager lỗi | Grafana vẫn có thể đánh giá nhưng notification bị ảnh hưởng | Không ảnh hưởng nếu Prometheus route tới AM riêng |
| HA cluster Grafana còn node khác | Có thể tiếp tục đánh giá theo mô hình HA | Không phụ thuộc Grafana HA |
| Mất dữ liệu do scrape target rời discovery | Query Grafana có thể thiếu series | Prometheus rule cũng thiếu series |
| Grafana và Prometheus cùng trỏ nguồn TSDB lỗi | Cả hai có rủi ro | Cả hai có rủi ro |

**Cần theo dõi evaluator và notifier riêng.** Không tự suy “Grafana down thì mọi alert ngừng” (Prometheus có thể còn), hoặc “Prometheus down thì mọi Grafana alert ngừng” (Grafana có thể dùng data source khác).

## 27. HA và tải truy vấn: Grafana-managed không miễn phí

Theo tài liệu Grafana Alerting HA hiện hành, mặc định **mỗi Grafana instance trong HA cluster đánh giá mọi Grafana-managed rule**; các Alertmanagers phối hợp best-effort để giảm duplicate notifications. Điều này cho phép tiếp tục đánh giá khi một node hỏng, nhưng có thể **nhân tải truy vấn vào Prometheus** theo số Grafana nodes.

Nếu có 3 Grafana replicas và mỗi node đánh giá 100 Grafana-managed Prometheus queries/30s, về nguyên tắc có thể có **nhiều lượt query tương ứng** tới backend, không phải một central evaluator phân bổ mặc định.

Các phiên bản mới có **single-node evaluation mode** để giảm tải, nhưng đổi lại có khoảng gián đoạn ngắn lúc leader chuyển quyền. Chỉ sử dụng khi đã hiểu HA cluster configuration và metrics xác minh.

### Prometheus HA cũng cần thiết kế riêng

Hai Prometheus replicas thường cùng scrape/đánh giá rules; nếu cả hai gửi tới Alertmanager, cần cấu hình **external labels/dedup** đúng để tránh double page. Không tự giả định rule name giống nhau là đủ để deduplicate mọi trường hợp.

**Không để toàn bộ alerting phụ thuộc một node/TSDB mà không có monitor bên ngoài** nếu yêu cầu on-call mang tính nhiệm vụ trọng yếu.

## 28. Sự cố thường gặp: hai alerts trùng nhau sau migration

Ví dụ:

```text
Prometheus:
  ApiHigh5xxRatio{cluster="prod",service="orders",severity="page"}
  -> Prometheus Alertmanager -> Pager

Grafana:
  ApiHigh5xxRatio{cluster="prod",service="orders",severity="page",folder="SLO"}
  -> Grafana Alertmanager -> Pager
```

Kết quả: **hai alert notifications** cho cùng một đợt lỗi, vì hai evaluators và hai notification pipelines độc lập.

### Cách xử lý bền vững

1. Chọn rõ **owner/evaluator chính** cho mỗi rule.
2. Dùng môi trường staging hoặc tạm thời ngừng route thông báo ở rule thử nghiệm.
3. Đối chiếu query, thresholds, labels, intervals và trạng thái.
4. Chỉ định **một đường paging chủ động** khi cutover.
5. Sau khi nghiệm thu, tắt/xóa rule cũ theo owner/source-of-truth tương ứng.
6. Kiểm tra cả Alertmanager configurations và silences; không chỉ xóa một Grafana dashboard.

**Đừng chỉ đổi `severity` để “né trùng”**: đổi severity có thể khiến routing khác và vô tình bỏ cảnh báo khẩn cấp hoặc tạo identity mới.

## 29. Migration Prometheus → Grafana: quy trình có kiểm soát

### Giai đoạn A — Inventory và chọn rule phù hợp

Trước tiên liệt kê:

- Rule name, YAML source, owner, Prometheus instance và Alertmanager.
- PromQL, `for`, `keep_firing_for`, evaluation group/interval.
- Labels, annotations và nhãn định danh `cluster`/`service`/`instance`.
- Mức severity, receiver, silences, inhibition và escalation policy.
- Nguồn metrics và giới hạn theo SLO/tenant.

### Giai đoạn B — Ánh xạ điều kiện

| Từ Prometheus | Sang Grafana-managed |
| --- | --- |
| `expr: up == 0` | Query A=`up` + threshold below 1, test No Data |
| `expr: rate(...[5m]) > 100` | A=`rate(...[5m])` + threshold above 100 |
| `for: 5m` | Pending period 5m |
| `keep_firing_for: 2m` | Keep firing for 2m (theo behavior Grafana) |
| `labels` | Grafana labels, bảo toàn identity/routing hợp lý |
| `annotations` | Grafana annotations/templates, kiểm tra cú pháp |
| Prometheus group interval | Grafana evaluation group interval |
| Prometheus rule file | Grafana-managed rule provisioning/API/DB |
| Prometheus Alertmanager route | Grafana notification policy hoặc external AM explicit |

**Không xem bảng là phép thay thế mã tự động 1:1.** Grafana Reduce/Threshold, query type, No Data policies và label semantics cần QA riêng.

### Giai đoạn C — Chạy đối chiếu không gửi page

Chạy Grafana-managed rule trong môi trường được phép, cấu hình notification testing hoặc route riêng. Không để cả rule cũ lẫn mới gửi đến pager production cùng lúc.

### Giai đoạn D — Kiểm thử tình huống

Kiểm tra: healthy, vượt ngưỡng, hồi phục, target missing, toàn query empty, query timeout, Grafana node restart, Prometheus source down. So sánh trạng thái, số alert instances và labels.

### Giai đoạn E — Cutover và rollback

Định ngày/giờ, backup/export rules, chuyển route có kiểm soát, vô hiệu rule cũ theo owner, kiểm tra alerts và notifications. Nếu Grafana evaluator/nofifier không đáp ứng, rollback theo kế hoạch, tránh bật lại song song rồi quên tắt.

## 30. Migration Grafana → Prometheus cũng cần kiểm tra tương đương

Nếu muốn Prometheus đánh giá thay Grafana:

- Grafana có thể sử dụng **nhiều data sources/Math expressions**, trong khi Prometheus rule chỉ thấy dữ liệu mà Prometheus/Mimir/remote backend tương ứng có thể truy vấn bằng PromQL. Cần thay đổi nguồn đo trước khi chuyển, không copy nguyên Grafana expression sang Prometheus YAML.
- Grafana No Data/Error policies không có mapping trực tiếp sang `expr`; phải tạo **absent/telemetry-health alerts riêng**.
- Grafana Threshold/Reduce phải được chuyển thành PromQL có ngữ nghĩa tương đương. `avg_over_time` khác `last_over_time`.
- Nếu Grafana rule có nhiều dimensions, PromQL mới cần giữ `cluster/service/instance` theo đúng scope, tránh gộp quá mức.
- Phải cập nhật Prometheus `rule_files` và Alertmanager routing, không chỉ xóa rule Grafana.

**Khi nào phù hợp:** muốn cảnh báo hạ tầng nền độc lập Grafana, tận dụng Prometheus rule engine và promtool tests, hoặc giữ policy trung tâm tại Prometheus/Alertmanager. Nhưng nếu Grafana rule kết hợp SQL, logs và metrics từ nhiều nguồn, chuyển sang Prometheus có thể **không thực hiện trực tiếp** nếu chưa xây telemetry pipeline mới.

## 31. Kiểm thử tương đương bằng bảng dữ liệu giả lập

Giả sử source metric:

```text
Time      up{instance="api-a"}  up{instance="api-b"}
10:00:00            1                    1
10:00:30            1                    0
10:01:00            1                    0
10:01:30            1                    0
10:02:00            1                    0
10:02:30            1                    0
10:03:00            1                    1
```

Hai rules cùng interval 30s, pending/for 2m.

### Prometheus-managed

```promql
up{job="api"} == 0
```

Giả sử labelset của B ổn định, B Pending từ 10:00:30, Firing tại lần evaluation 10:02:30; A không active.

### Grafana-managed

Query A:

```promql
up{job="api"}
```

Threshold: **A IS BELOW 1**, pending 2m. B Pending từ 10:00:30 và Alerting tại 10:02:30 nếu scheduler/evaluation chính xác, A Normal.

### Nếu B biến mất lúc 10:01:30?

- Prometheus `up==0` không có B => Pending có thể bị ngắt; **không có bằng chứng B hồi phục**.
- Grafana query A vẫn có A nhưng mất B => B có thể đi vào **MissingSeries** lifecycle.
- Cả hai cần hệ thống kiểm tra target inventory/missing telemetry theo contract.

**Kết luận:** hai rules nhìn giống nhau khi dữ liệu đầy đủ nhưng **khác xử lý absence**. Điều này phải được thử trước khi thay evaluator production.

## 32. Lab A — Quan sát Prometheus rule không cần chỉnh Grafana

**Môi trường:** Prometheus và Grafana thử nghiệm có quyền đọc. Không thực hiện trong production.

### Bước 1 — Kiểm tra query đơn giản

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="api"}'
```

### Bước 2 — Quan sát Prometheus rules

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

Không thấy `ApiScrapeDown` nghĩa rule chưa được nạp trong Prometheus ấy, hoặc đang query nhầm instance/tenant. **Không thể kết luận chỉ từ việc nó xuất hiện trong Grafana Alert rules UI**.

### Bước 3 — Quan sát state qua PromQL

```promql
ALERTS{alertname="ApiScrapeDown",alertstate="pending"}
ALERTS{alertname="ApiScrapeDown",alertstate="firing"}
```

Nếu không có active instance, hai expressions có thể rỗng dù **rule vẫn tồn tại**. Dùng Rules API/UI để kiểm tra rule definition và health.

### Bước 4 — Kiểm tra Grafana hiển thị Prometheus rules

Trong data source settings của Prometheus, kiểm tra tùy chọn hiển thị rules trong Grafana Alerting. **Nếu chỉ xem**, thay đổi Grafana data source không làm Prometheus xóa rule trên disk.

## 33. Lab B — Tạo Grafana-managed rule kiểm soát bằng dữ liệu giả định

**Môi trường:** Grafana staging có Prometheus data source và contact point thử nghiệm; **không** gửi notification production. Dùng PromQL `vector(0)`/`vector(1)` để không cần thay đổi exporters.

### Bước 1 — Rule luôn vi phạm (staging)

Query A trong Grafana Prometheus data source (Instant):

```promql
vector(0)
```

Threshold **A IS BELOW 1**, pending **1m**, evaluation interval **30s**. Sau khi đủ số kỳ, một alert instance không nhãn nguồn có thể vào **Alerting**. Đặt một tên duy nhất như `GrafanaAlertingLabAlwaysBad` và team/test labels để nhận diện.

**Cảnh báo:** Đây là rule cố ý luôn vi phạm. Chỉ tạo ở staging với route thử nghiệm và **xóa/disable sau lab**, không tạo ở môi trường shared production.

### Bước 2 — Rule luôn bình thường

Thay Query A bằng:

```promql
vector(1)
```

Threshold below 1 không đạt => **Normal** (nếu expression pipeline không thêm bước làm biến giá trị).

### Bước 3 — No Data behavior

Query A:

```promql
vector(1) > 2
```

Đây là query valid trả vector rỗng. Grafana có thể chuyển sang **No Data** hoặc policy được chọn, **không tự coi là threshold false** giống Query A `vector(1)`.

### Bước 4 — Test Error

Chọn một PromQL **cố ý sai trong preview staging** hoặc mô phỏng data source unavailable bằng test tooling nếu có. **Không ngắt Prometheus thật** chỉ để tạo Error. Xem Grafana trả lỗi query như thế nào và route `DatasourceError` trong staging.

### Bước 5 — Đối chiếu với Prometheus

Query `/api/v1/rules` hoặc `ALERTS` trên Prometheus. Rule Grafana-managed trong lab **không tự xuất hiện** thành Prometheus-managed alert rule trong các endpoint đó.

### Bước 6 — Kết thúc sạch

Disable/delete các staging rules theo chính sách, loại bỏ route thử nghiệm nếu không còn dùng; xác nhận không để một rule `vector(0)` luôn firing chạy sau lab.

## 34. Theo dõi nguồn gốc của một alert trong incident

Khi on-call thấy notification:

| Dấu hiệu | Cách xác minh |
| --- | --- |
| Tên alert xuất hiện trong Prometheus `/api/v1/alerts` | Có thể là Prometheus-managed; xem `/api/v1/rules` và rule group |
| Alert chỉ hiện trong Grafana-managed UI/history | Kiểm tra Grafana rule UID, folder, evaluation group |
| Alert hiển thị trong Grafana dưới data source-managed | Có thể do Prometheus/Mimir/Loki phát; xem backend tương ứng |
| Notification từ Grafana contact point | Đường notifier Grafana, nhưng vẫn cần xem evaluator nguồn |
| Notification từ external Alertmanager | Có thể nhận từ nhiều evaluators; xem labels/source/receiver |
| Có `DatasourceError` | Kiểm tra health query/data source Grafana, không mặc định app lỗi |
| `ALERTS` của Prometheus rỗng | Không chứng minh Grafana-managed alerts không active |
| Cùng service có hai pager messages | Kiểm tra rules của cả Grafana và Prometheus cùng scope |

### Runbook truy nguồn nhanh

1. **Xác định alertname, labels, timestamps và Alertmanager/receiver đang gửi**.
2. **Tìm trong Prometheus Rules/Alerts API** của đúng cluster/tenant.
3. **Tìm trong Grafana Alerting** và kiểm tra type (Grafana-managed hay data source-managed).
4. So query expressions/thresholds, evaluation timestamps, data sources và labels.
5. Nếu duplicate, chỉ định rule owner chính rồi xử lý route còn lại theo change-management.
6. Nếu No Data/Error, kiểm tra telemetry-path và evaluator health trước khi thay threshold.
7. Ghi lại source-of-truth và runbook cho đợt sau.

## 35. Chọn engine nào trong từng tình huống?

| Tình huống | Cách tiếp cận hợp lý | Vì sao |
| --- | --- | --- |
| Alert nền tảng “Prometheus scrape thất bại” | Thường **Prometheus-managed** + Alertmanager độc lập | Ít phụ thuộc Grafana khi Grafana lỗi |
| Alert dùng nhiều data sources (metrics + logs + SQL) | **Grafana-managed** nếu backend plugins hỗ trợ | Grafana có expression engine đa nguồn |
| Team đã quản lý rules GitOps bằng `promtool`/Operator | Giữ **Prometheus-managed** trừ khi có yêu cầu rõ | Ít nguồn chân lý, dễ kiểm soát review |
| Dashboard-centric rule mới trong Grafana | **Grafana-managed** khi có owner và routing rõ | UI/provisioning tích hợp Alerting |
| Mimir/Loki Ruler quy mô lớn | Cân nhắc **data source-managed** trên Mimir/Loki | Hệ thống data source đánh giá/quản lý rules |
| Một SLO cần không phụ thuộc Grafana UI/DB | Có thể ưu tiên Prometheus/Mimir ruler phù hợp | Giảm một dependency vào Grafana evaluator |
| Alert gồm dữ liệu Prometheus-only nhưng cần No Data/Error policy phong phú | Grafana-managed có lợi thế | Có trạng thái và routing data source riêng |
| Rule đang production tốt ở Prometheus | Không migrate chỉ vì Grafana có nút New alert | Migration thêm rủi ro và vận hành hai hệ thống |

**Không có câu trả lời “Grafana luôn tốt hơn” hoặc “Prometheus luôn tốt hơn”**. Lựa chọn phụ thuộc dữ liệu, độ tin cậy, quyền quản trị, owner, notification policies, HA, chi phí query và khả năng QA.

## 36. Những lỗi cần tránh khi xem Grafana như Prometheus Alertmanager

| Hiểu nhầm | Sự thật |
| --- | --- |
| “Grafana đang hiển thị rule, vậy Grafana đang đánh giá nó” | Có thể chỉ **xem** Prometheus data source-managed rule |
| “Đã thêm Prometheus datasource thì Prometheus biết rule Grafana” | Grafana-managed rule được đánh giá ở **Grafana** |
| “Alertmanager chạy PromQL” | Alertmanager **nhận và định tuyến**, không tính PromQL |
| “Khi `up==0` rỗng nghĩa mọi mục tiêu khỏe” | Có thể toàn job mất series hoặc target bị rút khỏi discovery |
| “Copy `up==0` sang Grafana A rồi threshold, logic y hệt” | Grafana No Data/MissingSeries semantics có thể khác |
| “Grafana Pending period là Prometheus `for` nhưng backend y hệt” | Ý tưởng tương tự, lifecycle/error behaviors khác |
| “Hai cảnh báo cùng tên sẽ luôn dedup” | Khác labels/receiver/Alertmanager có thể **double page** |
| “Grafana down làm Prometheus rules dừng” | Prometheus rules vẫn chạy nếu Prometheus sống |
| “Prometheus down thì mọi Grafana rules chết” | Grafana có thể query nguồn khác, nhưng rules dùng Prometheus sẽ Error/No Data |
| “Prometheus `ALERTS` luôn thấy mọi Grafana alerts” | Không tự động hiển thị Grafana-managed instances |
| “Đổi Grafana data source sẽ tắt rule Prometheus” | Rule source ở Prometheus còn nguyên |
| “Một ratio 0.08 từ hai engines chứng minh SLO đạt độ chính xác cao” | Cần kiểm tra nguồn đo, population, cardinality, missing data |
| “Grafana-managed thì không cần quản lý HA” | Scheduler/Alertmanager cũng cần HA và meta-monitoring |
| “Provisioned rule nên sửa UI trực tiếp” | Provisioning source-of-truth có thể ghi đè/khóa UI |

## 37. Bài tập tình huống — có đáp án

### Bài 1 — Xác định evaluator

**Đề:** Một Grafana-managed rule query `rate(http_requests_total[5m])` từ Prometheus data source. Ai đánh giá cảnh báo?

**Đáp án:** **Grafana scheduler**. Prometheus trả query result; nó không tự có `alert` trong rule files chỉ vì Grafana gửi query.

### Bài 2 — Rule Prometheus hiện trong Grafana

**Đề:** Grafana hiển thị rule `NodeDiskNearlyFull` từ Prometheus datasource. Ai quyết định Pending/Firing?

**Đáp án:** **Prometheus rule manager**. Grafana chỉ xem (khi đó là Prometheus data source-managed rule).

### Bài 3 — Sửa rule Prometheus qua Grafana

**Đề:** Người dùng muốn đổi `for: 5m` của rule Prometheus ngay trong data source-managed Grafana UI.

**Đáp án:** Với Prometheus backend, Grafana **không hỗ trợ tạo/sửa rule trực tiếp** qua UI đó. Cần sửa YAML/Operator source, `promtool check rules` và reload/redeploy.

### Bài 4 — Có thể sửa Mimir/Loki rules không?

**Đáp án:** Có thể, khi cấu hình/phiên bản/permissions Ruler API tương thích; evaluation vẫn thuộc Mimir/Loki backend, không chuyển thành Grafana-managed.

### Bài 5 — Khi Grafana chết

**Đề:** Prometheus và Prometheus Alertmanager vẫn chạy.

**Đáp án:** Prometheus-managed rules **tiếp tục đánh giá/gửi** qua Prometheus Alertmanager. Grafana-managed rules phụ thuộc các Grafana evaluators; nếu không còn node HA, không có evaluation mới.

### Bài 6 — Khi Prometheus query API chết

**Đáp án:** Grafana-managed rules dùng source Prometheus gặp **Error/No Data** tùy failure và policy. Prometheus-managed rules trên **chính process chết** không chạy; các Prometheus khác có thể vẫn chạy riêng.

### Bài 7 — `up==0` có giá trị 0

**Đề:** Trong Prometheus, `up==0` trả một sample value 0. Alert có active không?

**Đáp án:** Có. Prometheus alert engine xét **phần tử output có mặt**, không dùng `value=0` làm false.

### Bài 8 — Grafana A=`up` và Threshold below 1

**Đề:** A có 1, B có 0, cùng nhãn job/instance. Kết quả?

**Đáp án:** A **Normal**, B **Pending/Alerting** sau thời gian quy định, nếu dùng multi-dimensional condition giữ labels.

### Bài 9 — Grafana No Data

**Đề:** Query A trả vector rỗng vì toàn job biến mất.

**Đáp án:** Theo policy Grafana-managed có thể vào **No Data**, tạo `DatasourceNoData`, coi Alerting/Normal hoặc Keep last state. Không được tự suy chắc có page hoặc chắc mọi target khỏe.

### Bài 10 — MissingSeries khác NoData?

**Đáp án:** Có. Khi vẫn còn series A mà B biến mất, đây là **missing dimension**; Grafana có thể resolve B bằng `MissingSeries` theo số evaluations được cấu hình, không phải toàn query No Data.

### Bài 11 — Hai thông báo trùng

**Đề:** Prometheus và Grafana cùng đánh giá `ApiHigh5xxRatio` và cùng gửi pager.

**Đáp án:** Có thể tạo **hai alerts và hai notifications**. Xác định owner, route và cutover, không giả định Alertmanager tự dedup vì cùng tên.

### Bài 12 — Prometheus `ALERTS` rỗng nhưng Grafana đang Alerting

**Đáp án:** Hoàn toàn có thể khi alert do Grafana đánh giá. `ALERTS` trên Prometheus phản ánh **Prometheus-evaluated alerts** của chính server đó.

### Bài 13 — Khác nhau giữa điều kiện

**Đề:** Prometheus dùng `expr: up==0`, Grafana dùng query A=`up==0`, Threshold A > 0.

**Đáp án:** Grafana A=`up==0` giữ value gốc 0 cho target down, threshold > 0 sẽ **không vi phạm**! Cần dùng query A=`up` với condition below 1 hoặc thiết kế expression tương đương có kiểm thử.

### Bài 14 — Vì sao không dùng Classic condition cho per-instance?

**Đáp án:** Classic condition có xu hướng tạo **một alert instance** dù nhiều series thỏa; muốn giữ labels per-instance dùng Reduce/Math/Threshold theo đa chiều.

### Bài 15 — Recording rule vẫn ở Prometheus

**Đề:** Prometheus tính `service:http_errors:rate5m`; Grafana-managed rule truy vấn metric ấy và vượt ngưỡng.

**Đáp án:** **Prometheus đánh giá recording rule**, **Grafana đánh giá alerting rule**. Nguồn rule khác nhau dù đều liên quan cùng metrics.

### Bài 16 — Grafana HA có 3 replicas

**Đề:** Mặc định mọi Grafana instances đánh giá rules. Có thể query backend nhiều lần không?

**Đáp án:** Có; tải query có thể nhân theo số evaluators. Alertmanager HA cố giảm duplicate notifications nhưng không bảo đảm tuyệt đối. Có chế độ single-node evaluation ở phiên bản hỗ trợ với tradeoff failover.

### Bài 17 — Grafana rule không hiện trong Prometheus Rules API

**Đáp án:** Bình thường nếu rule là Grafana-managed. Xem Grafana Alerting UI/Provisioning APIs; không thêm `rule_files` vào Prometheus chỉ để “nhìn thấy”.

### Bài 18 — Một rule kết hợp SQL và Prometheus

**Đáp án:** Grafana-managed có thể phù hợp nếu hai backend data sources hỗ trợ server-side alerting queries; Prometheus local rule không thể trực tiếp đánh giá SQL. Cần xác minh từng plugin và độ tin cậy kết nối.

## 38. Checklist chọn và vận hành evaluator cảnh báo

1. Đã xác định rõ **Grafana-managed hay Prometheus/data source-managed** cho từng rule?
2. Có biết **rule stored ở đâu**, source-of-truth là gì và ai có quyền sửa?
3. Rule Prometheus xuất hiện trong Grafana có đang chỉ ở **chế độ xem** không?
4. Nếu dùng Prometheus backend, đã tránh giả định Grafana sửa được rule Prometheus trực tiếp?
5. Evaluation chạy trên **Grafana scheduler** hay **Prometheus rule manager**?
6. Query data source nào, URL/tenant/cluster nào và có thể truy cập server-side?
7. Grafana UI/Panels hoạt động có đồng nghĩa backend scheduler query được không? Đã kiểm chứng riêng?
8. Rule evaluation interval, Pending/`for` và Keep firing for đã xác định?
9. Nếu Grafana sử dụng range query, Reduce last/mean/max có đúng SLI cần đo?
10. Multi-dimensional labels `cluster`/`service`/`instance` có được giữ đúng?
11. Có tránh Grafana Classic condition khi cần per-instance alerts?
12. Với Prometheus expr, đã hiểu **phần tử tồn tại là điều kiện active**, kể cả value=0?
13. Với Grafana Threshold, đã chọn so sánh đúng chiều và đúng kiểu số?
14. **No Data** khác value 0, Error khác No Data đã có chính sách?
15. `DatasourceNoData`/`DatasourceError` có notification policy/owner phù hợp?
16. MissingSeries có được phân biệt với toàn query No Data?
17. Có alert độc lập cho target **mất discovery**/inventory và Prometheus Down?
18. Có monitor riêng cho Grafana scheduler và Grafana Alertmanager?
19. Nếu dùng Prometheus HA, external labels/dedup và Alertmanager cluster đã được kiểm tra?
20. Nếu dùng Grafana HA, đã hiểu mặc định nhiều evaluators và query load?
21. Alertmanager nào nhận alerts, Grafana hay Prometheus hay external?
22. Contact point, silence, inhibition và escalation được quản lý tại **đúng nơi nhận**?
23. Có nguy cơ hai rule cùng phạm vi **double page** khi dual-run/migration?
24. Có recording rules phụ thuộc nguồn nào, nhãn nào, độ mới sample ra sao?
25. Có chạy `promtool check rules` đối với **Prometheus rules**, không áp nhầm cho Grafana schemas?
26. Có kiểm thử Grafana-managed rule với preview/staging, test states và error handling?
27. Provisioning file/Terraform/API/UI có một source-of-truth, không ghi đè nhau?
28. Có thể truy vết alert qua Prometheus `/api/v1/alerts` hoặc Grafana Alerting UI/UID?
29. Sau thay đổi có xác minh alerts thực **được gửi và nhận** chứ không chỉ Firing?
30. Có kế hoạch rollback cutover với thời điểm và owner rõ ràng?
31. Có chính sách xử lý low traffic, missing telemetry và sampling?
32. Có runbook/link dashboard và tránh lộ secrets/PII trong annotations/notifications?
33. Nếu Prometheus down, ai **bên ngoài** sẽ báo Prometheus down?
34. Nếu Grafana down, những alert nào vẫn được Prometheus đánh giá?
35. Đã đối chiếu phiên bản Grafana/Prometheus docs trước khi dùng tính năng mới?

**Tổng kết:** Điều phân biệt bản chất không phải là Grafana có hiển thị một alert hay không, mà là **nơi rule được lưu và engine nào đánh giá nó**. Với **Grafana-managed**, Grafana thực hiện truy vấn và expressions, giữ trạng thái Alerting/No Data/Error và gửi thông báo theo đường Alertmanager của Grafana hoặc external integration. Với **Prometheus-managed**, Prometheus tải YAML từ `rule_files`, đánh giá `expr`/`for`, lưu trạng thái Pending/Firing và gửi tới Alertmanager của nó. Grafana **có thể đọc/hiển thị Prometheus rules**, nhưng với Prometheus data source không có nghĩa Grafana đang đánh giá hay có thể sửa chúng. Khi triển khai, hãy kiểm chứng owner, condition semantics, missing data, HA và notification route để tránh hai sai lầm đắt giá: **bỏ sót sự cố khi evaluator chết** và **gửi trùng nhiều cảnh báo khi hai evaluators cùng chạy**.

### Tài liệu chính thức

- [Grafana – Configure Grafana-managed alert rules](https://grafana.com/docs/grafana/latest/alerting/alerting-rules/create-grafana-managed-rule/)
- [Grafana – Configure data source-managed alert rules (Prometheus view-only)](https://grafana.com/docs/grafana/latest/alerting/alerting-rules/create-data-source-managed-rule/)
- [Grafana – Prometheus alerting datasource workflows](https://grafana.com/docs/grafana/latest/datasources/prometheus/alerting/)
- [Grafana – Alert rule evaluation and lifecycle](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/)
- [Grafana – No Data and Error states](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/nodata-and-error-states/)
- [Grafana – Stale alert instances and MissingSeries](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/stale-alert-instances/)
- [Grafana – Queries and conditions](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rules/queries-conditions/)
- [Grafana – Alerting HA configuration](https://grafana.com/docs/grafana/latest/alerting/set-up/configure-high-availability/)
- [Grafana – Provision alerting resources via files](https://grafana.com/docs/grafana/latest/alerting/set-up/provision-alerting-resources/file-provisioning/)
- [Grafana – Alertmanager data source](https://grafana.com/docs/grafana/latest/datasources/alertmanager/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [Prometheus – Configuration and rule_files](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – HTTP API rules/alerts](https://prometheus.io/docs/prometheus/latest/querying/api/)
