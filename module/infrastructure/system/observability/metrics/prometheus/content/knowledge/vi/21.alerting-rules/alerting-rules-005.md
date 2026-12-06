# Mỗi bộ nhãn kết quả tạo một trường hợp cảnh báo

## 1. Một rule, nhiều alert instances: điều dễ bị hiểu sai nhất

Trong chương **Quy tắc cảnh báo** thuộc module **OBSERVABILITY_METRICS_PROMETHEUS**, một service thường có nhiều instances, pods, mountpoints, routes và clusters. Một alerting rule Prometheus có thể đánh giá đồng thời tất cả đối tượng đó. **Một rule không đồng nghĩa với một cảnh báo duy nhất**: mỗi phần tử khác biệt trong instant vector kết quả, sau khi áp dụng labels của rule, có thể tạo **một alert instance** độc lập.

Giả sử ba nhóm hàng đợi của service checkout có giá trị:

```text
lab_queue_depth{service="checkout",node="a"} 14
lab_queue_depth{service="checkout",node="b"} 16
lab_queue_depth{service="checkout",node="c"}  4
```

Một rule:

```yaml
groups:
  - name: checkout-queue-alerts
    rules:
      - alert: QueueAboveTen
        expr: lab_queue_depth{service="checkout"} > 10
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Một hàng đợi checkout vượt ngưỡng 10"
```

không tạo một thông báo có giá trị chung cho cả service. Phép so sánh `> 10` giữ **hai series** `node="a"` và `node="b"`. Khi đủ điều kiện thời gian, Prometheus có **hai trường hợp cảnh báo đang firing** với cùng `alertname="QueueAboveTen"` nhưng bộ nhãn khác nhau. `node="c"` không vượt ngưỡng nên **không tạo alert instance đang active**.

### Kết quả muốn ghi nhớ

| Quy tắc | Số lượng |
| --- | ---: |
| Rule YAML tên `QueueAboveTen` | 1 |
| Phần tử instant vector thỏa `>10` | 2 |
| Alert instances có thể ở trạng thái pending/firing | 2 |
| Thông báo Alertmanager gửi tới người trực | **Không suy ra trực tiếp** từ hai con số trên |

Alertmanager có thể **group** hai instances vào một notification, tách thành nhiều notifications theo receiver, hoặc tạm chưa gửi vì `group_wait`, silence/inhibition và các điều kiện routing. **Grouping notifications không xóa bỏ danh tính và trạng thái riêng của từng alert instance**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Từ một biểu thức PromQL, liệt kê đúng **bao nhiêu bộ nhãn kết quả** và **bao nhiêu alert instances**.
2. Giải thích vòng đời `inactive → pending → firing → resolved/inactive` của **từng bộ nhãn**, không phải chỉ ở cấp alert rule.
3. Hiểu vì sao giá trị 0 từ `bool` vẫn là **phần tử vector hiện diện**, có thể khiến alert active.
4. Phân biệt **nhãn xác định danh tính** (labels) với **nội dung mô tả** (annotations) và giá trị `$value`.
5. Dự đoán điều gì xảy ra khi thêm/bỏ nhãn `node, instance, pod, route, severity`, hoặc đặt `sum by(service)`.
6. Tách khái niệm **Prometheus alert instance** khỏi **Alertmanager notification group/fingerprint/dedup**.
7. Thực hành bằng Docker Compose, một exporter có ba logical nodes, PromQL, API và `promtool test rules`.
8. Viết alert rules đủ cụ thể nhưng tránh bùng nổ cardinality, giữ tín hiệu no-data và hạn chế alert flapping.

## 2. Đầu vào alerting rule là instant vector, không phải số boolean duy nhất

Prometheus đánh giá `expr` của một alerting rule tại mỗi **evaluation timestamp** của rule group. Đối với alerting, kết quả cần được xem như một **instant vector gồm 0, 1 hoặc nhiều phần tử**.

Ví dụ:

```promql
lab_queue_depth{service="checkout"} > 10
```

trả một vector với các phần tử có bộ nhãn và giá trị. Nếu `a=14, b=16, c=4`, biểu thức **không dùng `bool`** trả:

```text
{service="checkout",node="a"} 14
{service="checkout",node="b"} 16
```

Giá trị được giữ là **giá trị LHS (14 và 16)**, không phải hai giá trị 1. `c` bị loại vì phép so sánh là false.

### Một cách hiểu hình thức

Giả sử tại thời điểm `t`:

\[
V(t)=\bigl\{(\ell_i,v_i)\bigr\}_{i=1}^{n}
\]

trong đó `ℓ_i` là bộ nhãn của một phần tử sau khi biểu thức được đánh giá, `v_i` là giá trị mẫu. Prometheus áp dụng các nhãn được cấu hình ở alerting rule và tên cảnh báo để tạo **bộ nhãn cảnh báo cuối**.

**Một bộ nhãn cảnh báo cuối khác biệt** xác định **một alert instance**. Với mỗi instance, Prometheus duy trì trạng thái `pending/firing` theo thời gian. Nó không gộp các phần tử chỉ vì chúng cùng là kết quả của một biểu thức, cùng severity hay cùng receiver.

### Tên metric có phải nhãn định danh alert không?

Metric gốc có `__name__`, nhưng cảnh báo có tên **`alertname`** lấy từ trường `alert`. Các nhãn nội dung như `service,job,instance,node,route` thường đi vào alert instance nếu biểu thức và rule giữ chúng; không nên dựa vào tên metric gốc để phân biệt alert instances.

Với phép so sánh lọc và quy tắc label processing, **danh tính cảnh báo cuối cùng** mới là điều cần xem trong `/api/v1/alerts`, không chỉ nhìn text của metric selector.

## 3. Bộ nhãn nào thực sự tạo một alert instance?

Tại một thời điểm, hãy tưởng tượng biểu thức:

```promql
lab_queue_depth{job="queue-lab"} > 10
```

trả:

```text
{job="queue-lab",instance="demo-exporter:8000",service="checkout",node="a"} 14
{job="queue-lab",instance="demo-exporter:8000",service="checkout",node="b"} 16
```

Rule:

```yaml
- alert: QueueAboveTen
  expr: lab_queue_depth{job="queue-lab"} > 10
  labels:
    severity: warning
    team: platform
  annotations:
    summary: "Hàng đợi checkout vượt ngưỡng"
```

có hai **alert labelsets** điển hình:

```text
{alertname="QueueAboveTen",
 job="queue-lab",
 instance="demo-exporter:8000",
 service="checkout",node="a",
 severity="warning",team="platform"}

{alertname="QueueAboveTen",
 job="queue-lab",
 instance="demo-exporter:8000",
 service="checkout",node="b",
 severity="warning",team="platform"}
```

Chúng chỉ khác `node` nhưng vẫn là **hai danh tính khác nhau**. Chúng có thể:

- Bắt đầu `pending` tại các thời điểm khác nhau.
- Đủ `for` tại các thời điểm khác nhau.
- Được một người trực xử lý riêng.
- Firing và resolved ở những lần evaluation khác nhau.

### Labels quan trọng hơn giá trị sample trong danh tính

Một instance `node="a"` tăng từ 14 lên 30 nhưng **labels không đổi** thì vẫn là **cùng alert instance**; trạng thái `pending/firing` không reset chỉ do `$value` thay đổi mà điều kiện vẫn đúng.

Ngược lại, nếu `node="a"` đổi nhãn `revision="v1"` thành `revision="v2"` trong alert labels, Prometheus có thể xem đó là **hai danh tính alert khác nhau**; trạng thái của instance mới không mặc nhiên kế thừa thời gian pending từ instance cũ.

### Một bảng so sánh nhanh

| Điều thay đổi | Cùng alert instance? | Điều cần kiểm tra |
| --- | --- | --- |
| Giá trị từ 14 lên 30, nhãn không đổi | **Có** | Còn vượt ngưỡng hay không |
| `node=a` sang `node=b` | Không | Hai đối tượng logic khác nhau |
| `instance` đổi sau Pod rollout | Thường không | Có cần alert theo service thay vì Pod không |
| `severity` đổi từ warning sang critical | Không nếu đây là label cuối cùng khác | Có làm alert tách danh tính không |
| Chỉ annotation `summary` đổi | **Có** nếu labels giữ nguyên | Notification content có thể cập nhật |
| Rule `alert` đổi tên | Không | `alertname` thay đổi |
| Rule giữ `node` nhưng xóa `pod_uid` qua aggregation | Có thể giảm số instances | Mức phân nhóm mới có đúng scope không |

## 4. Phân biệt ba lớp: vector output, alert instance và notification

```mermaid
flowchart TD
  Q["PromQL expression: queue_depth > 10"] --> V["Instant vector: node a, node b"]
  V --> A["Alert instance: QueueAboveTen / node=a"]
  V --> B["Alert instance: QueueAboveTen / node=b"]
  A --> AM["Alertmanager"]
  B --> AM
  AM --> G["Notification group theo alertname + service"]
  G --> N["Một thông báo có thể chứa cả a và b"]
```

**Lớp 1 — PromQL:** Quyết định phần tử nào thỏa biểu thức; output có nhãn và value.

**Lớp 2 — Prometheus alerting engine:** Với từng bộ nhãn cảnh báo cuối, theo dõi `activeAt`, `pending`, `firing` và xử lý khi phần tử biến mất/không còn thỏa.

**Lớp 3 — Alertmanager:** Nhận alerts từ Prometheus, xử lý routing, grouping, deduplication, silence, inhibition, timing và gửi notifications. Một notification có thể chứa nhiều alert instances; một alert instance có thể xuất hiện ở nhiều thông báo lặp lại hoặc receivers theo cấu hình.

**Không đồng nhất ba lớp.** Một dashboard đếm 2 firing alert instances trong Prometheus không chứng minh đã có 2 messages Slack/email. Và một tin Slack chứa 6 incidents không có nghĩa Prometheus chỉ tạo 1 alert instance.

## 5. Phép so sánh không `bool` và bẫy `bool` trong alerting

Đây là một lỗi rất nguy hiểm:

```promql
lab_queue_depth{job="queue-lab"} > bool 10
```

Nếu có `a=14, b=16, c=4`, biểu thức này có thể trả:

```text
{node="a",...} 1
{node="b",...} 1
{node="c",...} 0
```

**Prometheus alerting rules coi một phần tử trong kết quả instant vector là một điều kiện active**, không yêu cầu sample value phải bằng 1. Nếu dùng `> bool 10` làm **biểu thức cuối của alerting rule**, cả `node="c"` với sample 0 vẫn có thể vào trạng thái `pending` rồi `firing`.

So sánh:

| Biểu thức | Kết quả `a` | `b` | `c` |
| --- | ---: | ---: | --- |
| `lab_queue_depth > 10` | 14 | 16 | **Không có phần tử** |
| `lab_queue_depth > bool 10` | 1 | 1 | **0, nhưng vẫn là phần tử** |
| `(lab_queue_depth > bool 10) == 1` | 1 | 1 | **Không có phần tử** |

**Khuyến nghị:** sử dụng biểu thức so sánh **lọc** `> 10` trong alerting rules. Dùng `bool` chủ yếu khi cần giá trị 0/1 trong các phép tính tiếp theo và **lọc lại kết quả** trước khi dùng làm alert.

### `vector(0)` cũng không phải biểu thức alert “an toàn”

```promql
vector(0)
```

trả một phần tử có giá trị 0 và bộ nhãn rỗng. Nếu một alert rule có `expr: vector(0)`, nó có thể trở thành một alert instance active/firing — vì **vector có phần tử**, không phải vì giá trị bằng 0 có nghĩa true.

Ngược lại:

```promql
vector(0) > 0
```

trả vector rỗng vì phép so sánh lọc không thỏa điều kiện.

### Khi kết quả là NaN hoặc Inf

Một biểu thức chia cho 0 có thể tạo sample `NaN`/`Inf` khi cả tử và mẫu tồn tại. Các mẫu này vẫn là **các phần tử của instant vector** nếu không được loại bằng điều kiện khác. Cần thiết kế metric contract/denominator guard phù hợp; không viết alert dựa trên giả định “chỉ sample >0 mới được tính là active”.

## 6. Cấu trúc alerting rule: group, alert, expr, for, labels, annotations

Ví dụ hoàn chỉnh:

```yaml
groups:
  - name: checkout-queue-alerts
    interval: 15s
    rules:
      - alert: QueueAboveTen
        expr: |
          lab_queue_depth{
            job="queue-lab",
            service="checkout"
          } > 10
        for: 45s
        keep_firing_for: 45s
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Hàng đợi checkout vượt 10 phần tử"
          description: "Kiểm tra nhãn node, tải công việc và exporter."
```

### Giải thích các trường

| Trường | Ý nghĩa | Có làm đổi danh tính alert? |
| --- | --- | --- |
| `groups[].name` | Tên nhóm đánh giá, dùng cho quản trị | Không tự thêm nhãn vào instance |
| `groups[].interval` | Chu kỳ engine chạy rules trong nhóm | Không trực tiếp |
| `rules[].alert` | Tên cảnh báo; trở thành `alertname` | **Có** |
| `rules[].expr` | PromQL trả instant vector | **Có**, quyết định output labels |
| `rules[].for` | Thời gian cần điều kiện tiếp tục thỏa trước khi firing | Không, nhưng ảnh hưởng trạng thái |
| `rules[].keep_firing_for` | Duy trì firing một thời gian sau khi điều kiện không còn thỏa | Không, nhưng ảnh hưởng lúc resolve |
| `rules[].labels` | Thêm/ghi đè labels cảnh báo | **Có** |
| `rules[].annotations` | Thông tin mô tả/runbook/summary | **Không**, dù ảnh hưởng nội dung notification |

**`for` và `keep_firing_for` thuộc alerting rules**, không phải recording rules. `for: 45s` chỉ là khoảng thời gian chờ của **mỗi labelset**; nó không biến ba nodes thành một cảnh báo chung.

## 7. `for` được theo dõi riêng theo từng bộ nhãn

Giả sử `evaluation_interval=15s` và `for: 45s`. Hai nodes bắt đầu vượt ngưỡng không cùng thời điểm:

| Thời điểm | Node a | Node b | Node c |
| --- | --- | --- | --- |
| 00:00 | `14`, bắt đầu **pending** | `5`, inactive | `4`, inactive |
| 00:15 | `14`, pending | `5`, inactive | inactive |
| 00:30 | `14`, pending | `5`, inactive | inactive |
| 00:45 | `14`, **firing** | `5`, inactive | inactive |
| 01:15 | `14`, firing | `16`, bắt đầu **pending** | inactive |
| 01:30 | `14`, firing | `16`, pending | inactive |
| 02:00 | `14`, firing | `16`, **firing** | inactive |

Đây là **mô hình lý tưởng khi evaluation ticks diễn ra như bảng**. Trong vận hành thực tế, scrape timing, scheduler jitter, lỗi evaluation, rule reload và dữ liệu stale ảnh hưởng thời điểm chính xác. Không suy rằng `for: 45s` sẽ luôn bắn thông báo chính xác 45 giây sau sự kiện thực ở ứng dụng.

### Điều gì làm reset `pending`?

- Điều kiện không còn thỏa khiến phần tử không còn xuất hiện trong instant vector của rule.
- **Bộ nhãn cảnh báo cuối** thay đổi, khiến một instance cũ kết thúc và một instance mới được tạo.
- Rule bị xóa/đổi tên hoặc vòng đời rule engine thay đổi do reload/restart; cần xét semantics phiên bản và cơ chế restore `for` state khi vận hành HA.

**Không reset chỉ vì sample value đổi** từ 14 lên 20 nếu biểu thức vẫn đúng và labels không đổi.

### `for: 0s` thì sao?

Không đặt `for` hoặc để `for: 0s` khiến một phần tử thỏa biểu thức có thể chuyển **firing ngay trong lần đánh giá đầu tiên**. Đây là lựa chọn dành cho những điều kiện cần phản ứng ngay như một số kiểm tra critical, nhưng dễ flapping khi nguồn đo có noise hoặc nhãn churn. Chọn `for` theo độ nhạy vận hành, không phải theo thói quen.

## 8. Khi một instance ngừng thỏa: `keep_firing_for` và resolved

`keep_firing_for` là thời gian giữ alert ở **firing** sau khi biểu thức không còn trả phần tử đó, giúp giảm flapping khi metric thay đổi tạm thời hoặc scrape mất ngắn hạn. Ví dụ:

```yaml
- alert: QueueAboveTen
  expr: lab_queue_depth{job="queue-lab"} > 10
  for: 45s
  keep_firing_for: 45s
```

Giả sử node b đã firing, rồi queue giảm về 5:

```text
03:00  node b vẫn >10   -> firing
03:15  node b <=10     -> có thể được giữ firing (grace period)
03:30  node b <=10     -> tiếp tục trong khoảng grace period
...
Sau khi grace period hết và điều kiện không quay lại -> resolved/inactive
```

**Phân biệt hai trường hợp:**

- Một instance **đang pending** mà điều kiện false: nó thường trở về inactive, không áp dụng grace period của `keep_firing_for` để được nâng lên firing.
- Một instance **đã firing** mà điều kiện false: `keep_firing_for` có thể giữ nó firing đến hết thời gian cấu hình.

Khi điều kiện thật sự bình thường trở lại, khoảng keep firing này có thể **làm chậm thông báo resolved**. Nếu điều kiện false vì **mất telemetry**, giữ firing có thể che sự cố đo đạc. Cần alerts riêng cho `up`, expected targets và missing metrics; không dùng keep-firing như cách thay thế giám sát no-data.

### `resolved` là trạng thái ở đâu?

Trong Prometheus API và UI, một alerting rule có thể cho thấy active alert đang `pending` hoặc `firing`. Khi nó không còn active, nó thường **không còn trong danh sách active alerts**. Alertmanager có thêm vòng đời nhận thông tin resolved và gửi thông báo resolved nếu route/receiver hỗ trợ; không kỳ vọng một phần tử `state="resolved"` tồn tại mãi trong `/api/v1/alerts` của Prometheus.

### Vì sao mỗi node có thời điểm resolved khác nhau?

Node a vẫn `14` còn node b xuống `5`: b có thể resolve sau grace period, trong khi a tiếp tục firing. Prometheus không đợi **tất cả nodes cùng khỏe** mới resolve một instance, trừ khi biểu thức của bạn đã aggregate chúng thành **một labelset service**.

## 9. `labels` và `annotations`: hai vai trò không được nhầm lẫn

Với alerting rules, **labels** giúp xác định đối tượng, severity và routing; **annotations** cung cấp thông tin đọc hiểu, link runbook, dashboard hoặc giá trị đo tại lần evaluation. Hai trường có thể sử dụng Go templating của Prometheus với `$labels` và `$value`, nhưng hậu quả của chúng rất khác.

Ví dụ:

```yaml
- alert: QueueAboveTen
  expr: lab_queue_depth{job="queue-lab"} > 10
  for: 45s
  labels:
    severity: warning
    team: platform
  annotations:
    summary: 'Queue trên node {{ $labels.node }} vượt 10'
    description: 'Giá trị gần nhất: {{ $value }} phần tử; service={{ $labels.service }}'
    runbook_url: 'https://example.invalid/runbooks/checkout-queue'
```

Đoạn `example.invalid` là địa chỉ **minh họa không hoạt động**, phải thay bằng URL runbook nội bộ đáng tin trước production. Thông tin nhạy cảm như token, PII và thông tin khách hàng không nên đưa vào alert labels/annotations trừ khi hệ thống đã được phân quyền và rà soát.

### Vì sao `$value` thường nên ở annotations?

Giả sử node a có queue depth:

```text
15 -> 17 -> 22 -> 19 -> 30
```

Nếu labels giữ nguyên `alertname,job,instance,service,node,severity,team`, đây là **cùng một instance** qua các lần đánh giá. Annotation description có thể cập nhật `$value` mà không sinh danh tính mới.

Đoạn cấu hình **không nên dùng**:

```yaml
- alert: QueueAboveTenBadIdentity
  expr: lab_queue_depth{job="queue-lab"} > 10
  for: 45s
  labels:
    severity: warning
    current_value: '{{ $value }}'
```

Khi `$value` thay đổi, nhãn `current_value` thay đổi và **một labelset mới** có thể bắt đầu `pending`. Điều này gây alert churn, tạo thêm alert identities, làm mất tính liên tục của `for` và khiến Alertmanager khó deduplicate.

### Templating có thể làm đổi severity

Ví dụ mức severity phụ thuộc giá trị:

```yaml
labels:
  severity: '{{ if gt $value 20.0 }}critical{{ else }}warning{{ end }}'
```

Đây là cú pháp template minh họa, **không phải khuyến nghị mặc định**. Khi queue từ 19 lên 21, `severity` chuyển từ warning sang critical, làm **bộ nhãn alert thay đổi**. `for` có thể phải được đáp ứng lại cho instance critical mới. Nếu cần hai cấp độ, thường dễ kiểm soát hơn khi định nghĩa **hai alerting rules rõ điều kiện và `for`**, hoặc dùng chính sách escalation được kiểm thử.

### Quy tắc chọn nhãn ổn định

Nên đưa vào labels: `alertname`, `service`, `cluster`, `namespace`, `node` hoặc `instance` (nếu định danh đối tượng cần khắc phục), `severity`, `team`.

Hạn chế đưa vào labels: `$value`, current timestamp, request ID, trace ID, danh sách lỗi biến đổi hoặc những chuỗi thay đổi theo mỗi lần evaluation. Giá trị/thông tin mô tả nên đặt trong **annotations**; log/tracing link cũng có thể để ở annotations.

## 10. Aggregation quyết định có một hay nhiều alert instances

Xét ba nodes:

```text
node=a 14
node=b 16
node=c  4
```

### Trường hợp A — Alert per node

```promql
lab_queue_depth{job="queue-lab"} > 10
```

Output giữ `node`; có **hai instances** a và b.

### Trường hợp B — Alert ở cấp service khi bất kỳ node nào vượt ngưỡng

```promql
max by (service) (
  lab_queue_depth{job="queue-lab"}
) > 10
```

Output:

```text
{service="checkout"} 16
```

Có **một alert instance cấp service**, vì `max by(service)` loại nhãn `node`, `job` và `instance` trước phép so sánh. Cảnh báo nói “có ít nhất một node vượt 10” nhưng **không tự cho biết node nào**; người trực cần drill-down vào raw metrics.

### Trường hợp C — Alert khi ít nhất hai nodes vượt ngưỡng

```promql
count by (service) (
  lab_queue_depth{job="queue-lab"} > 10
) >= 2
```

Kết quả với dữ liệu trên:

```text
{service="checkout"} 2
```

Có **một alert instance cho service**; `count` ở đây đếm số series được giữ sau phép so sánh **lọc** `> 10`. Nếu viết `> bool 10` ở trong `count`, cả node c có giá trị 0 cũng là phần tử và kết quả có thể thành 3, khiến logic sai.

### Trường hợp D — Alert theo tổng queue của service

```promql
sum by (service) (
  lab_queue_depth{job="queue-lab"}
) > 20
```

Tổng = 14 + 16 + 4 = **34**, một service alert. Nhưng ý nghĩa khác hoàn toàn với “một node vượt 10”: tổng queue có thể lớn do nhiều nodes hơi cao, còn một node quá tải riêng lẻ có thể bị che khi rule chỉ nhìn tổng/average.

| Cách viết | Bộ nhãn đầu ra | Số instance (dữ liệu mẫu) | Câu hỏi |
| --- | --- | ---: | --- |
| `queue > 10` | Per node | 2 | Node nào vượt 10? |
| `max by(service)(queue) > 10` | Per service | 1 | Service có node nào vượt 10 không? |
| `count by(service)(queue>10) >= 2` | Per service | 1 | Có ít nhất hai nodes vượt 10 không? |
| `sum by(service)(queue) > 20` | Per service | 1 | Tổng hàng đợi service vượt 20 không? |

**Không chọn aggregation chỉ để giảm số thông báo.** Nó thay đổi **điều kiện nghiệp vụ** của cảnh báo. Nếu muốn giữ từng node incident nhưng giảm độ ồn trên Slack, cân nhắc grouping trong Alertmanager thay vì làm mất chiều `node` ở PromQL.

## 11. Nhãn không ổn định làm biến động số lượng instances

Trong Kubernetes, service discovery và relabeling có thể gắn nhiều nhãn:

```text
cluster
namespace
deployment
pod
pod_uid
instance
container
revision
node
job
team
```

Chẳng hạn một Pod được thay mới:

```text
Trước rollout:
{service="checkout",pod="checkout-7caa",pod_uid="uid-111"} 14

Sau rollout:
{service="checkout",pod="checkout-8dbb",pod_uid="uid-222"} 14
```

Nếu alert giữ `pod` và `pod_uid`, Prometheus coi đây là **hai instances** khác nhau; tình trạng queue cao của Pod mới không tự kế thừa thời gian `pending` từ Pod cũ. Một service-level alert aggregate theo `service,cluster,namespace` có danh tính ổn định hơn trong rollout, nhưng không còn cảnh báo chi tiết từng Pod.

### Các chiến lược có ý nghĩa

- **Alert phải hành động trên Pod cụ thể**: giữ `cluster,namespace,pod` (và `container` khi cần), chấp nhận Pod churn nhưng có nhóm thông báo/thời gian chờ phù hợp.
- **Alert báo SLO hoặc mức dịch vụ**: tổng hợp theo `cluster,namespace,service`, không giữ Pod UID.
- **Alert về host/disk**: giữ `instance,device,mountpoint`; không gộp các filesystem không thể thay thế cho nhau.
- **Alert về từng route**: giữ `service,route` khi owner có thể khắc phục riêng, nhưng **route phải là template**, không phải URL chứa ID động.
- **Alert về tỷ lệ lỗi chung**: gộp counters theo cùng nhãn trước khi chia; không giữ `code` ở một vế rồi vô tình tạo unmatched vectors.

### Cảnh giác với high cardinality

Một ứng dụng phát 50.000 giá trị `request_id` khác nhau trong metric sẽ có thể tạo **rất nhiều alert instances**, nếu expression giữ nhãn đó và vượt ngưỡng. Hậu quả gồm chi phí evaluation, quá tải Alertmanager, log/notification noise và hàng loạt identities không thể quản lý.

**Sửa ở instrumentation/relabeling/aggregation** theo hợp đồng nhãn; không dùng `group_by: ['alertname']` trong Alertmanager để “chữa” hàng chục nghìn alert instances ngay từ nguồn.

## 12. Vector matching khi alert dùng hai metrics

Alerting rules thường không chỉ so một Gauge với scalar. Ví dụ error ratio từ hai Counters:

```promql
sum by (service, node) (
  rate(lab_requests_total{job="queue-lab",code="500"}[2m])
)
/
sum by (service, node) (
  rate(lab_requests_total{job="queue-lab"}[2m])
)
> 0.05
```

Nếu hai phía tạo cùng labels `service,node`, Prometheus ghép **one-to-one** theo các nhãn đó, rồi chỉ giữ các nodes có tỷ lệ >5%. **Số alert instances là số bộ nhãn tỷ lệ vượt 5%**, không phải số dòng Counter raw hay số timeseries của cả hai metric cộng lại.

### Sai lầm 1 — Phép chia không có cặp

```promql
rate(lab_requests_total{code="500"}[2m])
/
rate(lab_requests_total[2m])
```

Hai instant vectors này có nhãn `code` khác nhau ở nhiều phần tử (500 so với 200), khiến phép chia mặc định có thể chỉ khớp cặp code 500 với chính code 500 — tỷ lệ thành **1** — chứ không phải errors/all requests. Nếu tử số và denominator có các nhãn khác nữa, có thể không có match. Phải aggregate **tất cả codes** ở denominator, chỉ **code 500** ở numerator rồi mới chia.

### Sai lầm 2 — `or vector(0)` che dữ liệu mất

Nếu Counter lỗi 500 chưa từng được phát cho một node, numerator có thể **không có series**. Phép chia trả vector rỗng cho node đó, không có nghĩa tỷ lệ là 0. `or vector(0)` tạo một phần tử nhãn rỗng, không tự sinh đúng từng `service,node` bị thiếu.

Khi metric contract quy định zero-error Counter luôn tồn tại, cách tốt là khởi tạo series 0 ở nguồn. Nếu muốn fallback zero có điều kiện theo denominator, phải kiểm tra ingestion đầy đủ, matching keys, target health và chấp nhận chính sách này trong SLO.

### Sai lầm 3 — `bool` biến nodes khỏe thành alert instances

```promql
(
  sum by (service,node)(rate(lab_requests_total{code="500"}[2m]))
  /
  sum by (service,node)(rate(lab_requests_total[2m]))
) > bool 0.05
```

Đây là vector 0/1 cho **các cặp đã matching**. Không dùng nguyên output đó làm alerting expression, vì node có tỷ lệ dưới 5% vẫn có thể tạo instance với value 0. Chọn so sánh **không `bool`** khi muốn filter.

## 13. Mất metric, mất target và kết quả cảnh báo rỗng

Một alert không firing có thể có **ít nhất ba nguyên nhân**:

1. Service thật sự ở trạng thái an toàn: phép so sánh lọc loại toàn bộ phần tử.
2. Metric gốc không xuất hiện: selector rỗng, không có dữ liệu để tính ngưỡng.
3. Query evaluation thất bại hoặc alert engine không đánh giá đúng lịch.

Những tình huống này **không tương đương**. Phải kiểm tra `up`, raw metric, `/api/v1/rules` và các self-monitoring metrics.

### Target active nhưng scrape DOWN

```promql
up{job="queue-lab"} == 0
```

chỉ ra những targets **đang được Prometheus biết đến** nhưng scrape thất bại.

### Job bắt buộc biến mất hẳn

```promql
absent(up{job="queue-lab"})
```

cho biết **không còn bất kỳ series `up` nào** cho job đó trong instant view. Nó thường tạo **một phần tử tổng quan**, không tạo một alert riêng cho mỗi target đã biến mất. Nếu job có 10 targets và chỉ mất 1, `absent(up{job=...})` vẫn không trả phần tử vì còn 9 targets; cần **expected target inventory** hoặc kiểm tra desired count theo nhãn quan trọng.

### Exporter UP nhưng metric bắt buộc thiếu

```promql
(up{job="queue-lab"} == 1)
unless on (job, instance)
lab_queue_depth{job="queue-lab"}
```

Biểu thức này xác định một **target UP nhưng không phát bất kỳ `lab_queue_depth` nào**, không xác định **node logic cụ thể** nào biến mất nếu exporter vẫn phát các nodes khác.

### Một số nodes thiếu trong khi exporter vẫn có metric

Nếu yêu cầu luôn có `node=a,b,c`, cần một nguồn **inventory dự kiến** có các labelsets tương ứng và dùng `unless on(...)` để tìm từng node thiếu. Bạn không thể khôi phục tên node đã biến mất chỉ từ dữ liệu histogram/Gauge của node còn lại. Inventory và các labelsets mong đợi phải được thiết kế riêng, có ownership và refresh policy.

### Range queries có thể chứa dữ liệu cũ

`max_over_time(lab_queue_depth[5m])` vẫn có thể trả một giá trị cao từ vài phút trước sau khi metric hiện hành ngừng phát. Nó không tự chứng minh node vẫn đang được scrape. Khi dùng range windows để chống nhiễu, ghép với target/metric presence theo mục tiêu alert cụ thể.

## 14. Alertmanager grouping không làm giảm số alert instances trong Prometheus

Giả sử Prometheus phát hai alerts:

```text
QueueAboveTen{service="checkout",node="a",severity="warning"}
QueueAboveTen{service="checkout",node="b",severity="warning"}
```

Một cấu hình Alertmanager **minh họa**:

```yaml
route:
  receiver: platform-oncall
  group_by: ['alertname', 'service']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

receivers:
  - name: platform-oncall
    webhook_configs:
      - url: http://example-webhook:8080/alerts
```

Đây là **fragment** của cấu hình Alertmanager, không phải một hệ thống notifications production đã sẵn sàng. Endpoint là ví dụ cục bộ cần thay bằng receiver thật, có xác thực/mạng phù hợp và kiểm tra quyền truy cập.

Với `group_by: ['alertname','service']`, hai alert instances khác `node` có thể được đưa vào **cùng notification group**, bởi chúng có cùng `alertname` và `service`. Nhưng Prometheus vẫn lưu **hai active alert instances** và mỗi instance có labels, fingerprint, start/end/lifecycle riêng.

### Vai trò từng nhóm trường

| Trường Alertmanager | Ý nghĩa | Có hợp nhất danh tính alert instances không? |
| --- | --- | --- |
| `group_by` | Những labels dùng để gom alerts vào notification group | **Không** |
| `group_wait` | Chờ một khoảng trước khi gửi thông báo nhóm mới | Không |
| `group_interval` | Thời gian tối thiểu giữa các notifications cập nhật nhóm theo semantics Alertmanager | Không |
| `repeat_interval` | Chu kỳ nhắc lại nếu alerts vẫn còn firing và không có thay đổi khác | Không |
| `receiver` | Điểm đến được routing chọn | Không |
| Silence/inhibition | Có thể ngăn notifications trong điều kiện chỉ định | Không xóa alert instances ở Prometheus |

### Hệ quả khi vận hành

Nếu Alertmanager gửi **một thông báo cho hai nodes**, người trực vẫn có thể xử lý node a rồi node b tiếp tục firing. Thông báo resolved/silence cũng phụ thuộc **labels và cấu hình grouping**. Đừng dùng số lượng messages để suy ra số lượng active incidents hay đếm SLO violations.

### Alertmanager có thể thêm một tầng labels

Khi Prometheus gửi alerts, những **external labels** cấu hình trên Prometheus và các labels được áp dụng trong đường gửi có thể ảnh hưởng routing/dedup giữa nhiều Prometheus HA replicas. Phải kiểm tra labelsets **sau khi chuyển tới Alertmanager**, nhất là nhãn `cluster` và `replica`, thay vì giả định chúng giống hệt mọi nhãn trong metric raw.

Với HA, thiết kế external labels/dedup giúp tránh hai Prometheus replicas tạo hai notifications cho cùng một logical incident. Không xóa tùy tiện nhãn `cluster` để “dedup” khi các clusters khác nhau có incidents độc lập.

## 15. Quan sát alert instances trong UI, HTTP API và metrics

Prometheus có giao diện **Alerts**, **Status → Rules** và các API như:

```text
/api/v1/rules?type=alert
/api/v1/alerts
```

`/api/v1/rules` giúp xem groups, định nghĩa expressions, health, evaluation metadata và các alerts theo rule. `/api/v1/alerts` trả **những alert instances đang active** với labels và state tương ứng.

Ví dụ khi node a firing và node b pending:

```text
QueueAboveTen{service="checkout",node="a"} state=firing
QueueAboveTen{service="checkout",node="b"} state=pending
```

Đây là **hai alert instances**, dù một group YAML chỉ chứa một rule `QueueAboveTen`.

### Synthetic metric `ALERTS`

Prometheus cũng phơi bày time series có tên `ALERTS` để truy vấn những trạng thái alerting rule:

```promql
ALERTS{alertname="QueueAboveTen",alertstate="pending"}
```

```promql
ALERTS{alertname="QueueAboveTen",alertstate="firing"}
```

Các series `ALERTS` thường mang bộ nhãn của alert kèm `alertname` và `alertstate`, với sample value **1** khi trạng thái còn active; các series tương ứng có thể bị stale khi trạng thái kết thúc hoặc chuyển. Đừng coi một giá trị `ALERTS=1` là số lượng alerts — nó là giá trị của **một series**.

Đếm số instances firing tại thời điểm đánh giá:

```promql
count(ALERTS{alertname="QueueAboveTen",alertstate="firing"})
```

Đếm theo service:

```promql
count by (service) (
  ALERTS{alertname="QueueAboveTen",alertstate="firing"}
)
```

Nếu không có phần tử nào, `count(...)` có thể trả vector rỗng trong một số phạm vi thay vì một con số 0 cho mỗi service mong đợi. Khi thiết kế dashboard, phân biệt **zero active alerts** với lỗi telemetry/query, và kiểm tra rule engine cũng như target health.

### Truy vấn Prometheus API

Trong môi trường lab local:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'
```

Đọc trường `status` của JSON API, các `labels` và `state` của từng alert; nếu `status="error"`, không được coi response đó là danh sách alerts rỗng bình thường.

### Alertmanager UI không phải Prometheus Rules UI

Alertmanager hiển thị các alerts đã nhận và áp dụng grouping/routing/silences. Nó có thể chưa nhận một instance đang **pending**, vì Prometheus chủ yếu gửi firing alerts đi Alertmanager. Muốn xác minh timer `for`, xem **Prometheus Alerts/Rules** trước khi kết luận “Alertmanager làm mất cảnh báo”.

## 16. Số alert instances thay đổi thế nào theo rule evaluations?

Với rule `QueueAboveTen` và một lần đổi giá trị tại node b:

```text
                 node a         node b        node c
00:00            pending        inactive      inactive
00:45            firing         inactive      inactive
01:15            firing         pending       inactive
02:00            firing         firing        inactive
03:15            firing         giữ firing    inactive
04:00            firing         inactive      inactive
```

Số firing instances theo các mốc lý tưởng có thể là `0 → 1 → 2 → 2 → 1`. Những lần thay đổi này **không tạo thêm rule mới**, chỉ phản ánh các instances có bộ nhãn khác nhau ở cùng một rule.

Nếu node b quay lại vượt ngưỡng trong `keep_firing_for`, nó có thể duy trì cùng trạng thái firing mà không bắt đầu từ pending. Nếu quay lại sau khi resolved, nó lại phải đáp ứng `for` theo chu kỳ mới.

### “Một alert firing” không nói điều gì về số pods

Một alert aggregation cấp service có thể firing dù có hàng nghìn pods, bởi nó chỉ còn nhãn `service`. Ngược lại một alert per pod có thể firing 300 instances cho cùng một đợt sự cố dependency. Số lượng alert instances phản ánh **cách tổ chức labelsets trong expression**, không tự là một chỉ số khách hàng bị ảnh hưởng hay tài nguyên cần thêm.

## 17. Lab tự chứa: ba nodes, một alert rule, hai alert instances

Lab sử dụng:

- Một exporter Python mô phỏng ba **logical nodes** `a`, `b`, `c` trong **cùng một exporter process**.
- Prometheus scrape mỗi 5 giây và đánh giá một rule group mỗi 15 giây.
- Một alert `LabNodeQueueAboveTen` với `for: 45s` và `keep_firing_for: 45s`.
- Một alert error ratio **cấp service** để so số instances khi aggregation làm mất nhãn `node`.
- Hai alert chất lượng telemetry: exporter scrape DOWN và metric queue thiếu dù exporter UP.
- Unit tests `promtool test rules` để quan sát đúng các mốc pending/firing/resolved theo bộ nhãn, không phải đoán qua UI.

**Các nodes là nhãn giả lập**, không đại diện ba Pods hoặc ba targets thật. Vì chỉ có một endpoint, `up` của lab có một series ứng với exporter, không có `up{node="a"}`, `up{node="b"}`, `up{node="c"}`. Điều này cố ý giúp phân biệt **nhãn trên metric** với **nhãn trên target**.

### Kịch bản queue depth

Exporter tính số giây kể từ lúc nó khởi động:

| Khoảng thời gian kể từ khi exporter chạy | `node=a` | `node=b` | `node=c` |
| --- | ---: | ---: | ---: |
| 0 đến trước 75 giây | 14 | 5 | 4 |
| 75 đến trước 195 giây | 14 | 16 | 4 |
| Từ 195 giây trở đi | 14 | 5 | 4 |

Khi `node=b` tăng từ 5 lên 16, Prometheus bắt đầu một **instance pending mới** cho b. Khi b giảm, chỉ b bước vào grace period/resolve; a tiếp tục firing. Kết quả phù hợp với mô hình `0 → 1 → 2 → 2 → 1` firing instances theo các giai đoạn, tùy thời điểm scrape/evaluation thực.

### Dữ liệu Counter để phân biệt cảnh báo service-level

| Node | HTTP 200 / giây | HTTP 500 / giây | Tổng requests/giây | Tỷ lệ 500 |
| --- | ---: | ---: | ---: | ---: |
| a | 18 | 2 | 20 | 10% |
| b | 15 | 1 | 16 | 6,25% |
| c | 10 | 0 | 10 | 0% |
| **Service** | **43** | **3** | **46** | **≈6,52%** |

Nếu rule tính per-node `>5%`, nó tạo **hai instances** (a/b). Nếu rule aggregate về `sum by(service)` ở cả tử và mẫu rồi `>6%`, output là **một service instance**, dù hai nodes đóng góp lỗi.

### Cây thư mục thực hành

Trong một thư mục lab riêng trên Linux/macOS hoặc terminal POSIX:

```bash
mkdir -p prometheus-alert-instances-lab/config
mkdir -p prometheus-alert-instances-lab/exporter
mkdir -p prometheus-alert-instances-lab/rules
mkdir -p prometheus-alert-instances-lab/tests
cd prometheus-alert-instances-lab
```

Các file người học sẽ tạo:

```text
prometheus-alert-instances-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
├── exporter/
│   └── exporter.py
├── rules/
│   └── queue.rules.yml
└── tests/
    └── queue.test.yml
```

Trên Windows/PowerShell, tạo các thư mục tương ứng bằng lệnh phù hợp. Các ví dụ này **chỉ là hướng dẫn**; bài học không tự tạo các file bên ngoài Markdown được giao.

## 18. Exporter Python cho lab: nhãn ổn định và thay đổi giá trị theo thời gian

Tạo `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

STARTED = monotonic()

# Fixed rates per second for each logical node and HTTP status code.
HTTP_RATES = [
    ("a", "200", 18),
    ("a", "500", 2),
    ("b", "200", 15),
    ("b", "500", 1),
    ("c", "200", 10),
    ("c", "500", 0),
]


def queue_depths(elapsed: float):
    if elapsed < 75:
        b = 5
    elif elapsed < 195:
        b = 16
    else:
        b = 5
    return {"a": 14, "b": b, "c": 4}


def exposition():
    elapsed = max(0.0, monotonic() - STARTED)
    rows = [
        "# HELP lab_queue_depth Simulated queued items by logical node.",
        "# TYPE lab_queue_depth gauge",
    ]

    for node, depth in queue_depths(elapsed).items():
        rows.append(
            f'lab_queue_depth{{service="checkout",node="{node}"}} '
            f"{depth}"
        )

    rows += [
        "# HELP lab_requests_total Simulated cumulative HTTP requests.",
        "# TYPE lab_requests_total counter",
    ]
    for node, code, rate in HTTP_RATES:
        rows.append(
            f'lab_requests_total{{service="checkout",node="{node}",'
            f'code="{code}"}} {int(elapsed * rate)}'
        )

    rows.append("")
    return "\n".join(rows).encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return
        body = exposition()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Điểm cần hiểu:

1. `lab_queue_depth` là **Gauge**; a và c luôn ở mức tương ứng, b đổi theo elapsed time.
2. `lab_requests_total` là **Counter**; rate phản ánh giá trị tổng từ thời gian process chạy, reset khi exporter restart.
3. Các nhãn `service` và `node` có tập giá trị cố định, không có timestamp hay `$value` làm label.
4. `job` và `instance` sẽ được Prometheus thêm khi scrape target. Đó là các nhãn thuộc target-level, không phải các biến nội bộ exporter.
5. Cả ba logical nodes dùng chung một endpoint: nếu exporter process DOWN thì cả ba metrics cùng mất.

**An toàn lab:** exporter không có TLS/auth, không dùng cho production. Mọi dữ liệu đều là mô phỏng; việc nhận định số firing alerts trong lab không phản ánh SLA thực của hệ thống checkout.

## 19. Cấu hình Prometheus và Docker Compose

### 19.1. Tạo `config/prometheus.yml`

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/rules/*.rules.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: queue-lab
    metrics_path: /metrics
    scrape_interval: 5s
    static_configs:
      - targets: ["demo-exporter:8000"]
```

`scrape_interval` thu metrics; `evaluation_interval` là mặc định cho rule groups. Trong file rules, group sẽ khai báo `interval: 15s` để làm rõ nhịp đánh giá của bài.

### 19.2. Tạo `compose.yaml`

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules:/etc/prometheus/rules:ro
      - ./tests:/etc/prometheus/tests:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

volumes:
  prometheus-data:
```

Các image tags là **ví dụ để tái lập lab**, không được xem là phiên bản mới nhất hoặc được hỗ trợ bảo mật vô thời hạn. Trước production cần xác minh release notes/registry và pin image digest nếu chính sách yêu cầu.

Prometheus bind vào loopback của host để tránh mở API ra mạng ngoài. Exporter không publish host port; Prometheus truy cập qua Docker Compose network. `depends_on` không bảo đảm exporter đã **ready**, vì vậy lần scrape đầu tiên có thể DOWN.

## 20. File rules: cảnh báo per-node, per-service và telemetry

Tạo `rules/queue.rules.yml`:

```yaml
groups:
  - name: checkout-queue-demo
    interval: 15s
    rules:
      - alert: LabNodeQueueAboveTen
        expr: |
          lab_queue_depth{job="queue-lab"} > 10
        for: 45s
        keep_firing_for: 45s
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Hàng đợi checkout vượt 10 phần tử"
          description: "Kiểm tra lab_queue_depth và nhãn node"

      - alert: LabServiceErrorRatioHigh
        expr: |
          (
            sum by (service) (
              rate(lab_requests_total{
                job="queue-lab",code="500"
              }[2m])
            )
            /
            sum by (service) (
              rate(lab_requests_total{
                job="queue-lab"
              }[2m])
            )
          ) > 0.06
        for: 30s
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Tỷ lệ HTTP 500 cấp service trên 6%"

      - alert: LabExporterDown
        expr: up{job="queue-lab"} == 0
        for: 30s
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Không scrape được exporter lab"

      - alert: LabQueueMetricMissingWhileUp
        expr: |
          (up{job="queue-lab"} == 1)
          unless on (job, instance)
          lab_queue_depth{job="queue-lab"}
        for: 30s
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Exporter UP nhưng metric queue thiếu hoàn toàn"
```

### Bốn rules, bốn ý nghĩa khác nhau

| Rule | Expression trả nhãn nào? | Số instances kỳ vọng |
| --- | --- | --- |
| `LabNodeQueueAboveTen` | `job,instance,service,node`, thêm `severity,team,alertname` | Ban đầu **1** sau khi a firing, có thể **2** khi b firing |
| `LabServiceErrorRatioHigh` | `service`, thêm rule labels và alertname | **1** khi đủ rate samples và ratio >6% |
| `LabExporterDown` | `job,instance`, thêm rule labels và alertname | **0** khi exporter UP; tối đa **1** cho target duy nhất khi DOWN |
| `LabQueueMetricMissingWhileUp` | `job,instance` của `up`, thêm rule labels và alertname | **0** khi còn ít nhất một queue metric; **1** nếu exporter UP nhưng không còn metric family |

**Lưu ý:** số instances thực sự còn phụ thuộc thời gian `for` và trạng thái mẫu. Bảng mô tả **các phần tử đủ điều kiện theo expression** và số instances có thể phát sinh khi thời gian được đáp ứng; không có cam kết về notification delivery.

### Vì sao không thêm `node` vào alert cấp service?

Rule `LabServiceErrorRatioHigh` dùng `sum by(service)` ở cả hai phía; sau aggregation **không còn nhãn `node`**. Không thể tham chiếu `$labels.node` để xác định node gây lỗi: nó không tồn tại trong output. Muốn chẩn đoán, xem raw per-node rates; muốn alert per-node, dùng `sum by(service,node)` ở cả tử và mẫu (nhưng số alert instances sẽ khác).

### Vì sao alert missing metric không phát hiện node b bị mất riêng lẻ?

Expression `unless on(job,instance)` so `up` target-level với **sự hiện diện của metric family**. Nếu node a và c vẫn xuất metric, toàn bộ target vẫn được coi là có metric. Muốn phát hiện node b mất, cần inventory `node=b` độc lập hoặc contract với expected labels.

## 21. Chạy lab và quan sát trạng thái từng instance

Đứng trong thư mục `prometheus-alert-instances-lab`, sau khi tạo các file:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules/queue.rules.yml

docker compose up -d
docker compose ps
docker compose logs --tail=80 prometheus
```

Mở `http://127.0.0.1:9090`:

1. **Status → Targets:** xác nhận job `queue-lab` đạt UP.
2. **Status → Rules:** tìm group `checkout-queue-demo` và bốn alerting rules.
3. **Alerts:** mở `LabNodeQueueAboveTen`; xem a/b riêng biệt và trạng thái pending/firing.
4. **Query UI:** so expression raw với `ALERTS` theo từng nhãn node.

### Query dữ liệu gốc

```promql
up{job="queue-lab"}
```

```promql
lab_queue_depth{job="queue-lab"}
```

```promql
lab_queue_depth{job="queue-lab"} > 10
```

```promql
lab_queue_depth{job="queue-lab"} > bool 10
```

**Kỳ vọng:** ở giai đoạn b thấp, biểu thức **không bool** chỉ có a; biểu thức **bool** có đủ a/b/c với a=1, b=0, c=0. Khi b lên 16, không-bool có a/b; bool trả a=1,b=1,c=0.

### Query số lượng instances đã firing

```promql
ALERTS{alertname="LabNodeQueueAboveTen",alertstate="pending"}
```

```promql
ALERTS{alertname="LabNodeQueueAboveTen",alertstate="firing"}
```

```promql
count by (service) (
  ALERTS{alertname="LabNodeQueueAboveTen",alertstate="firing"}
)
```

Nếu đang ở giai đoạn b tăng và đủ `for`, có thể thấy hai series `node=a`/`node=b` cùng firing. Khi b giảm, `keep_firing_for` giữ b firing thêm một khoảng rồi b kết thúc; a vẫn firing. **Số alert instances thay đổi, tên rule và group không thay đổi.**

### Theo dõi alert service-level

```promql
sum by (service) (
  rate(lab_requests_total{job="queue-lab",code="500"}[2m])
)
/
sum by (service) (
  rate(lab_requests_total{job="queue-lab"}[2m])
)
```

Kỳ vọng sau khi đủ Counter samples: service checkout có error ratio ≈ `3/46=0.065217`, vượt ngưỡng `0.06` và có **một service-level alert instance** sau khi đủ `for`. Không phải một alert riêng cho từng code, worker hay HTTP 200 series.

### Xem API

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'
```

API có thể trả `state="pending"`/`"firing"` và labels cụ thể của các instances. Thời điểm trong lab phụ thuộc lúc exporter/Prometheus thực sự khởi động, scrape và evaluation ticks; đừng dùng bảng thời gian lý tưởng như một lịch tuyệt đối đến từng giây.

### Kết thúc lab

```bash
docker compose down
```

Lệnh trên dừng/xóa containers của project nhưng không xóa named volume theo mặc định. **Không dùng `docker compose down --volumes` trên môi trường chứa dữ liệu TSDB quan trọng** nếu chưa có chủ ý rõ ràng và backup.

## 22. Unit test `promtool`: đếm chính xác các instances ở từng mốc

Kiểm tra cú pháp bằng `promtool check rules` là cần thiết, nhưng **không chứng minh** vòng đời `for` và `keep_firing_for` đúng theo kỳ vọng. Có thể dùng `promtool test rules` để mô phỏng bộ nhãn và các sample ở từng timestamp.

### 22.1. Tạo `tests/queue.test.yml`

Đoạn test chỉ kiểm tra rule `LabNodeQueueAboveTen`. Dù test trỏ tới file chứa bốn rules, các input khác có thể không xuất hiện; điều đó không làm unit test bên dưới trở thành bài kiểm tra đầy đủ cho cả bốn rules.

```yaml
rule_files:
  - /etc/prometheus/rules/queue.rules.yml

evaluation_interval: 15s

tests:
  - interval: 15s
    input_series:
      - series: 'lab_queue_depth{job="queue-lab",instance="demo-exporter:8000",service="checkout",node="a"}'
        values: '14 14 14 14 14 14 14 14 14 14 14 14 14 14 14 14 14'

      - series: 'lab_queue_depth{job="queue-lab",instance="demo-exporter:8000",service="checkout",node="b"}'
        values: '5 5 5 5 5 16 16 16 16 16 16 16 16 5 5 5 5'

      - series: 'lab_queue_depth{job="queue-lab",instance="demo-exporter:8000",service="checkout",node="c"}'
        values: '4 4 4 4 4 4 4 4 4 4 4 4 4 4 4 4 4'

    alert_rule_test:
      # t=30s: a has not satisfied for:45s yet.
      - eval_time: 30s
        alertname: LabNodeQueueAboveTen
        exp_alerts: []

      # t=45s: a fires; b and c are below threshold.
      - eval_time: 45s
        alertname: LabNodeQueueAboveTen
        exp_alerts:
          - exp_labels:
              job: queue-lab
              instance: demo-exporter:8000
              service: checkout
              node: a
              severity: warning
              team: platform
            exp_annotations:
              summary: "Hàng đợi checkout vượt 10 phần tử"
              description: "Kiểm tra lab_queue_depth và nhãn node"

      # t=2m: a and b have each satisfied their own for:45s.
      - eval_time: 2m
        alertname: LabNodeQueueAboveTen
        exp_alerts:
          - exp_labels:
              job: queue-lab
              instance: demo-exporter:8000
              service: checkout
              node: a
              severity: warning
              team: platform
            exp_annotations:
              summary: "Hàng đợi checkout vượt 10 phần tử"
              description: "Kiểm tra lab_queue_depth và nhãn node"
          - exp_labels:
              job: queue-lab
              instance: demo-exporter:8000
              service: checkout
              node: b
              severity: warning
              team: platform
            exp_annotations:
              summary: "Hàng đợi checkout vượt 10 phần tử"
              description: "Kiểm tra lab_queue_depth và nhãn node"

      # t=3m30s: b fell below 10 after t=3m; keep_firing_for applies.
      - eval_time: 3m30s
        alertname: LabNodeQueueAboveTen
        exp_alerts:
          - exp_labels:
              job: queue-lab
              instance: demo-exporter:8000
              service: checkout
              node: a
              severity: warning
              team: platform
            exp_annotations:
              summary: "Hàng đợi checkout vượt 10 phần tử"
              description: "Kiểm tra lab_queue_depth và nhãn node"
          - exp_labels:
              job: queue-lab
              instance: demo-exporter:8000
              service: checkout
              node: b
              severity: warning
              team: platform
            exp_annotations:
              summary: "Hàng đợi checkout vượt 10 phần tử"
              description: "Kiểm tra lab_queue_depth và nhãn node"

      # t=4m: b has passed its keep-firing grace period; only a fires.
      - eval_time: 4m
        alertname: LabNodeQueueAboveTen
        exp_alerts:
          - exp_labels:
              job: queue-lab
              instance: demo-exporter:8000
              service: checkout
              node: a
              severity: warning
              team: platform
            exp_annotations:
              summary: "Hàng đợi checkout vượt 10 phần tử"
              description: "Kiểm tra lab_queue_depth và nhãn node"
```

### Đọc bộ input series

17 giá trị từ index 0 đến 16, mỗi bước 15 giây, tương ứng các mốc từ 0 đến 4 phút:

```text
index  0.. 4  => 00:00..01:00: node b = 5
index  5..12  => 01:15..03:00: node b = 16
index 13..16  => 03:15..04:00: node b = 5

node a = 14 ở mọi thời điểm
node c =  4 ở mọi thời điểm
```

Theo `for: 45s`, a được kỳ vọng firing từ `00:45`; b từ `02:00`. Node b không còn vượt ngưỡng từ `03:15` nhưng đã từng firing, nên `keep_firing_for: 45s` giữ b trong một phần khoảng còn lại. Ở `03:30` nó vẫn firing; tới `04:00` thì không.

### 22.2. Chạy test

Ở thư mục lab:

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  test rules /etc/prometheus/tests/queue.test.yml
```

Khi test PASS, nó xác nhận những **assertions được khai báo** về labels và trạng thái firing ở các mốc trong dữ liệu nhân tạo. **Không** có nghĩa đã xác minh toàn bộ cảnh báo trên hệ thống thật, network, Alertmanager routing hoặc timing chính xác của exporter thực.

Nếu test FAIL, đọc `expected`/`got`, đối chiếu phiên bản image và kiểm tra:

- `evaluation_interval` trong test đã khớp lịch rule group chưa?
- Những labels `job,instance,service,node,severity,team` có đúng sau xử lý rule-level labels không?
- `for` có yêu cầu trạng thái pending trước firing không?
- `keep_firing_for` có đang áp dụng cho instance **đã firing** không?
- Các time series đầu vào có đủ samples trong mốc cần kiểm tra không?

### 22.3. Một test thứ hai nên kiểm tra lỗi `bool`

Tạo một **bản thử nghiệm** của rule:

```yaml
- alert: LabBadBoolQueue
  expr: lab_queue_depth{job="queue-lab"} > bool 10
  for: 45s
```

Nếu metrics a/b/c **đều tồn tại**, test nên dự đoán **cả node c** có thể tạo instance firing sau `for`, dù nó có sample value 0. Đây là điều cần phát hiện trước khi triển khai, không phải hành vi mong muốn. **Không thêm rule lỗi này vào production**; sau khi quan sát, thay `> bool 10` bằng `> 10`.

## 23. Thí nghiệm kiểm tra danh tính: biến đổi nhãn và aggregation

Các phép thử sau có thể chạy trong **Prometheus expression browser** của lab. Chúng không cần sửa exporter.

### 23.1. Đếm các phần tử đang vượt ngưỡng theo node

```promql
count(
  lab_queue_depth{job="queue-lab"} > 10
)
```

Với b thấp, kết quả count là **1**; với b cao, **2**. Đây là số **phần tử PromQL thỏa điều kiện** tại thời điểm query, **không phải số firing alert instances** vì `for` và `keep_firing_for` có thể làm hai con số khác nhau.

### 23.2. Đếm sau khi aggregate về service

```promql
count(
  max by (service) (
    lab_queue_depth{job="queue-lab"}
  ) > 10
)
```

Kết quả thường là **1**, vì `max by(service)` biến ba nodes thành một series với bộ nhãn `{service="checkout"}`. Nó không có một nhãn `node` để tạo ba alert instances nữa.

### 23.3. Xem sự khác nhau giữa group count và alert instances

```promql
count by (service) (
  ALERTS{alertname="LabNodeQueueAboveTen",alertstate="firing"}
)
```

Đây mới là số **instances firing đã được Prometheus quản lý** theo mỗi service tại thời điểm hiện tại. Nó có thể bằng 1 khi b còn pending hoặc sau khi b resolved, và bằng 2 khi a/b cùng firing.

### 23.4. Chỉ alert nếu ít nhất hai nodes vượt 10

```promql
count by (service) (
  lab_queue_depth{job="queue-lab"} > 10
) >= 2
```

Khi b thấp: không có service output. Khi b cao: một phần tử `service="checkout"` mang giá trị count **2**. Một rule dùng expression này chỉ tạo **một alert instance** chứ không tạo hai incidents per node.

### 23.5. Test lỗi nhãn giá trị động

Một template:

```yaml
labels:
  current_value: '{{ $value }}'
```

đặt trong rule alert thực là **phản ví dụ**. Khi giá trị đổi giữa các lần evaluation, key alert thay đổi. Có thể cùng một sự cố gây nhiều pending instances nối tiếp hoặc các notifications liên tục như những incidents mới. Thay bằng:

```yaml
annotations:
  observed_value: '{{ $value }}'
```

để giữ nguyên identity theo nhãn đối tượng.

### 23.6. Metric selector giữ một nhãn phụ làm tăng số instances

Giả sử bạn thêm `route` vào một metric và alert theo từng route:

```text
{service="checkout",node="a",route="/orders"}
{service="checkout",node="a",route="/payments"}
```

Khi cả hai vượt ngưỡng, cùng một `node=a` có **hai alert instances**, bởi bộ labels khác nhau ở `route`. Nếu muốn một cảnh báo mỗi node, cân nhắc:

```promql
max by (service, node) (
  lab_queue_depth
) > 10
```

Chỉ dùng biểu thức này nếu định nghĩa metric per-route và phép `max` thật sự đúng nghĩa “node có ít nhất một route quá tải”. Nếu muốn **tổng queue của tất cả routes**, `sum by(service,node)` có ngữ nghĩa khác; không thay bằng `max` chỉ để giảm alert count.

## 24. Thiết kế alert labels trong môi trường nhiều clusters và HA

Một cảnh báo production cần xác định **đối tượng sửa chữa** và **ranh giới trách nhiệm**. Bộ nhãn quá ít làm trộn những incidents độc lập; bộ nhãn quá nhiều tạo churn và tăng chi phí.

### Một label contract ví dụ

| Nhãn | Nguồn hợp lý | Mục đích |
| --- | --- | --- |
| `alertname` | Rule `alert` | Loại sự cố |
| `cluster` | Target/external labels hoặc metric instrumentation | Phân biệt các cụm |
| `namespace` | Discovery/metric | Phân vùng workloads |
| `service` | Ứng dụng/aggregation | Nhóm nghiệp vụ |
| `node` hoặc `pod` | Metric/target | Đối tượng để khắc phục |
| `severity` | Rule-level label ổn định | Routing/priority |
| `team` | Rule-level hoặc metadata ổn định | Ownership |
| `route` | Route template có cardinality kiểm soát | Chẩn đoán endpoint khi cần |

Đừng thêm `cluster="prod"` sau khi `sum by(service)` đã gộp cả prod/staging. Đừng bỏ `cluster` khỏi aggregation chỉ vì Alertmanager grouping sẽ “gộp” các alerts. **Grouping không khôi phục được ranh giới dữ liệu đã bị mất trong PromQL.**

### Hai Prometheus replicas cùng đánh giá một rule

Trong HA, hai Prometheus có thể đều đánh giá `QueueAboveTen` trên cùng targets. Cần cấu hình **external labels, Alertmanager deduplication và routing** để tránh hai notifications cho một logical event khi phù hợp.

Nhưng nếu hai clusters thực sự khác nhau, cần giữ nhãn `cluster` khác nhau để không dedup incidents độc lập. Thiết kế HA label contract phải được test end-to-end giữa **Prometheus → Alertmanager → receiver**; không chỉ đếm `ALERTS` ở một Prometheus.

### Silences và inhibition

Silence thường chọn các alerts bằng **label matchers**; inhibition ngăn notifications của những cảnh báo được bao phủ bởi cảnh báo nghiêm trọng hơn theo quy tắc equality/matching. Cả hai tác động ở **Alertmanager**, không xóa rule hay alert instances đang được Prometheus theo dõi.

Nếu một notification bị silence, kiểm tra Alertmanager trước khi sửa PromQL; nếu một instance không có trong `/api/v1/alerts` của Prometheus, kiểm tra biểu thức, labelsets, `for`, rule health và scrape.

## 25. Runbook chẩn đoán: số alert instances hoặc notifications không như kỳ vọng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Một rule nhưng nhiều alerts firing | Biểu thức trả nhiều bộ nhãn | Xem `/api/v1/alerts`, labels `node/pod/route` |
| Nhiều nodes vượt ngưỡng nhưng chỉ có một instance | `sum/max by(service)` đã bỏ node | Chạy `expr` trực tiếp, xem output labels |
| Node c khỏe vẫn firing | `> bool 10` giữ sample 0 | Đổi sang phép so sánh lọc `>10` |
| Giá trị đổi làm alert luôn pending | `$value`/timestamp đặt trong labels | Chuyển sang annotations; giữ stable identity |
| Firing biến mất khi Pod thay thế | `pod`/`pod_uid`/`instance` thay đổi | Xem label churn/rollout và phạm vi alert |
| B không firing dù đã >10 | Chưa đủ `for` hoặc evaluation bị lỗi | Xem `activeAt`, timestamps, group health |
| B vẫn firing sau khi queue bình thường | `keep_firing_for` chưa hết | Xem rule config, last active và evaluation |
| Exporter mất nhưng alert queue hết firing | Input vector không còn, keep-firing đã hết | Tách `up`/presence/expected inventory alerts |
| `up=0` không phát cảnh báo khi target bị gỡ | Không còn series `up` | So inventory, expected count, `absent` cấp job |
| Tỷ lệ lỗi alert có quá nhiều node instances | Aggregation còn `node`/`instance` | Quyết định per-node hay per-service trước khi sửa query |
| Error ratio rỗng khi chỉ có requests | Numerator metrics thiếu/matching labels sai | Đọc raw Counter và labelsets, xử lý missing khác 0 |
| Một message Slack chứa nhiều nodes | Alertmanager `group_by` gom notifications | Mở message group/Alertmanager alerts |
| Prometheus có firing nhưng Slack không nhận | Group wait, silence, inhibition, receiver/routing lỗi | Alertmanager UI/logs, routing tree |
| Hai Prometheus replicas gửi notifications trùng | HA dedup/external labels chưa thống nhất | Kiểm tra source labels, Alertmanager dedup |
| Cảnh báo critical không đi đúng team | `severity` hoặc `team` bị ghi đè/thiếu | Rule labels, templates, Alertmanager routing |
| `ALERTS` không hiển thị instance đã resolved | Series đã inactive/stale | Xem range history và Alertmanager resolved |
| Alert suddenly creates thousands of instances | Labels động, raw URL, request ID | Cardinality và tập nhãn output |
| Nhóm rules xuất hiện nhưng không có alert | Query input rỗng, biểu thức sai, rule evaluation error | `/api/v1/rules` health, chạy `expr` trực tiếp |
| Dashboard đếm 2 nhưng Alertmanager chỉ có 1 | Pending chưa gửi hoặc grouping/dedup | Phân biệt count ở ba lớp |

### Quy trình chẩn đoán từ nguồn đến notification

**Bước 1 — Đọc đúng alerting expression:** xác nhận có dùng `bool`, aggregation, vector matching, regex hoặc labels cần giữ không.

**Bước 2 — Chạy query ở đúng evaluation time:** xem **từng phần tử output**, giá trị và labels. Nếu output có hai labelsets, một alert rule có thể sinh hai instances.

**Bước 3 — Kiểm tra các nhãn sau rule-level labels:** có ghi đè `service`, `cluster` hoặc thêm dynamic `$value` vào label không? Có làm hai series trùng key hay tăng identity churn?

**Bước 4 — Xem trạng thái Prometheus:** trong Alerts UI/`/api/v1/alerts`, phân biệt pending/firing, activeAt, value và labels của mỗi instance.

**Bước 5 — Kiểm tra lịch:** `for`, `keep_firing_for`, group interval, missed evaluations, rule reload và Counter/Gauge sampling.

**Bước 6 — Kiểm tra source telemetry:** `up`, raw metrics, missing series, staleness, expected inventory; một alert không firing có thể do nguồn mất.

**Bước 7 — Kiểm tra Alertmanager:** routing, grouping, group wait, repeat interval, silence, inhibition, receiver errors và các nhãn sau external labels.

**Bước 8 — Đối chiếu người trực nhận gì:** một notification có bao nhiêu alert instances, incidents nào đang active và thông báo resolved có tới không.

**Bước 9 — Kiểm soát cardinality:** số active instances theo `alertname,service,cluster,team` có hợp lý không; có labels động xuất hiện sau rollout không?

**Bước 10 — Lưu regression test:** tạo unit test cho labelsets, lifecycle và tính toán đã gặp; kiểm tra lại sau khi sửa instrumentation hoặc alert rules.

### Prometheus self-monitoring cho alert rule evaluation

```promql
increase(prometheus_rule_evaluation_failures_total[10m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[10m])
```

```promql
prometheus_rule_group_last_duration_seconds
```

Những tên metrics và labels có thể thay đổi theo phiên bản Prometheus; hãy đối chiếu raw metric đang thực sự xuất trong hệ thống. Khi rule engine evaluation thất bại, một số alerts có thể mất cập nhật; **không** dùng “không có firing alerts” như chứng nhận hệ thống đã khỏe.

## 26. Bài tập thực hành và đáp án

### Bài 1 — Một rule có ba sample outputs

Một alert rule `expr: lab_queue_depth > 10` trả ba phần tử với `node=a,b,c`. Có bao nhiêu instances có thể active?

**Đáp án:** tối đa **3**, nếu cả ba phần tử đều có mặt trong **kết quả cuối của expression** và có các labelsets khác nhau. Nếu đây là đầu ra sau phép so sánh lọc, thì các nodes không vượt 10 **không nằm trong kết quả**. Số instances phải được đếm trên **output vector**, không trên số raw metric series trước filter.

### Bài 2 — Dữ liệu a=14, b=16, c=4

Với `lab_queue_depth > 10` không có `bool`, có mấy phần tử?

**Đáp án:** **2 phần tử**, mang nhãn `node=a` và `node=b`, lần lượt giữ giá trị 14 và 16. Node c bị loại.

### Bài 3 — Có `bool`

Với cùng dữ liệu, `lab_queue_depth > bool 10` có mấy phần tử? Nếu dùng nguyên expression làm alert thì sao?

**Đáp án:** có **3 phần tử** a=1, b=1, c=0. Trong alerting rules, **sample 0 vẫn là phần tử active**. Node c có thể pending/firing dù queue thực tế không vượt ngưỡng. Dùng phép so sánh không `bool` để filter.

### Bài 4 — Value thay đổi, labels giữ nguyên

Node a tăng `14→19→30` nhưng vẫn vượt 10 và các labels không đổi. Có ba alert instances khác nhau không?

**Đáp án:** **không**. Một bộ nhãn cảnh báo cuối vẫn xác định cùng alert instance, với annotation/`$value` thay đổi theo evaluation. `for` không bị reset chỉ vì giá trị thay đổi mà điều kiện vẫn đúng.

### Bài 5 — Hai nodes có cùng `alertname`

`QueueAboveTen{service="checkout",node="a"}` và `QueueAboveTen{service="checkout",node="b"}` có phải cùng một instance không?

**Đáp án:** không. `node` khác nên chúng là **hai bộ nhãn riêng biệt**. Có thể cùng rule, cùng severity, cùng notification group nhưng mỗi instance có lifecycle riêng.

### Bài 6 — `for: 45s`

Node a vượt ngưỡng liên tục từ evaluation `t=0`, group đánh giá mỗi 15 giây. Với `for:45s`, lần nào có thể firing đầu tiên?

**Đáp án:** theo lịch lý tưởng, tại `t=45s`: các lần t=0,15,30 còn pending, t=45 đủ 45 giây. Thực tế còn lệ thuộc mốc evaluation đầu tiên có sample, scheduler và dữ liệu nguồn.

### Bài 7 — Node b vào sau

Node a đã firing; node b mới vượt ngưỡng tại t=75s. Cả hai cùng dùng `for:45s`. b có firing ngay khi a đã firing không?

**Đáp án:** **không**. b cần thỏa riêng `for`; trong lịch lý tưởng b firing từ t=120s. `for` không áp ở cấp group hay chung cho tất cả nodes.

### Bài 8 — Grace period

Node b đang firing rồi giảm dưới ngưỡng, rule có `keep_firing_for:45s`. Nó lập tức resolved chứ?

**Đáp án:** không nhất thiết. Nếu instance đã firing, Prometheus có thể giữ firing thêm khoảng `keep_firing_for` sau lần gần nhất còn active. Khi hết grace và điều kiện không quay lại, instance kết thúc. Không lấy grace period này để che mất telemetry.

### Bài 9 — Pending thì `keep_firing_for` có cứu không?

Node c mới pending 30s với `for:45s` rồi giảm dưới ngưỡng. Nó có tiếp tục được giữ để firing sau 15s nữa không?

**Đáp án:** **không** theo mục đích của `keep_firing_for`: nó nhằm duy trì **firing instances**, không biến một pending incident đã hết điều kiện thành firing.

### Bài 10 — Grouping Alertmanager

Prometheus có hai firing instances `node=a` và `node=b`. Alertmanager `group_by: ['alertname','service']` gửi một message chứa cả hai. Trong Prometheus còn bao nhiêu instances?

**Đáp án:** vẫn **2**. Một notification group không phải một alert instance; mỗi node có labels/state riêng.

### Bài 11 — Một service-level alert

`max by(service)(lab_queue_depth) > 10` trên a=14,b=16,c=4 trả bao nhiêu instances?

**Đáp án:** **1** phần tử `{service="checkout"}`, giá trị 16. Đây là điều kiện “ít nhất một node vượt 10” nhưng không còn nhãn node để chỉ ra đối tượng.

### Bài 12 — Có ít nhất hai nodes vi phạm

Viết query chỉ phát một alert cấp service khi ít nhất hai nodes `queue>10`.

**Đáp án:**

```promql
count by (service) (
  lab_queue_depth{job="queue-lab"} > 10
) >= 2
```

Đừng đổi phép so sánh bên trong thành `> bool 10`; khi đó `count` vẫn đếm các nodes có value 0 và có thể kích hoạt sai.

### Bài 13 — Aggregation có sửa notification noise không?

Đội vận hành muốn giữ incidents riêng per node nhưng Slack chỉ gửi một message cho service. Nên xóa nhãn `node` khỏi PromQL không?

**Đáp án:** chưa chắc. Nếu vẫn cần điều tra/resolve riêng từng node, **giữ nhãn node** để bảo toàn alert instances. Dùng Alertmanager grouping theo `alertname,service` để gom notifications, kèm routing phù hợp.

### Bài 14 — `$value` trong labels

Một rule dùng `labels: {current_value: '{{ $value }}'}` và queue a liên tục thay đổi. Hậu quả?

**Đáp án:** danh tính cảnh báo thay đổi theo value, dẫn đến churn/pending resets/notification dedup khó. Chuyển current value vào **annotations**; giữ labels ổn định để xác định đối tượng.

### Bài 15 — Severity thay đổi

Một template rule chuyển `severity` từ warning sang critical khi `$value` từ 19 lên 21. Có thể giữ nguyên cùng một alert instance xuyên suốt không?

**Đáp án:** không, vì `severity` là **label** của alert, nên đổi severity làm đổi bộ nhãn cuối. Nếu cần escalation, thiết kế hai rules/levels hoặc chiến lược routing được kiểm thử để tránh việc `for` phải bắt đầu lại không mong muốn.

### Bài 16 — Thay Pod

Một Pod mới có `pod_uid` khác nhưng cùng service và queue >10. Rule giữ `pod_uid`. Có kế thừa trạng thái pending của Pod cũ?

**Đáp án:** **không**. Bộ nhãn mới tạo alert identity mới. Muốn alert cấp service ổn định, có thể aggregate theo `cluster,namespace,service`, nhưng phải chấp nhận thay đổi ý nghĩa cảnh báo và giảm chi tiết Pod.

### Bài 17 — Mất exporter

`up{job="queue-lab"}==0` có luôn phát hiện job bị gỡ hoàn toàn khỏi discovery không?

**Đáp án:** **không**. Khi target không còn trong active inventory, `up` của nó có thể biến mất; phép so sánh `==0` không có input. Dùng expected inventory/desired count và `absent(up{job="..."})` khi job bắt buộc, lưu ý `absent` không phát hiện từng target bị mất nếu còn targets khác.

### Bài 18 — Metric per node biến mất

Exporter còn phát metric a/c nhưng không phát node b. `(up==1) unless on(job,instance) lab_queue_depth` có phát hiện b thiếu không?

**Đáp án:** **không**. Nó chỉ kiểm tra có **ít nhất một** series queue của target đang UP. Muốn kiểm tra b, cần inventory có `node=b` và so với metric presence theo các nhãn định danh tương ứng.

### Bài 19 — Missing numerator

Một ratio alert tính `rate(errors[5m]) / rate(requests[5m]) > 0.05`. Khi metric errors hoàn toàn không có series, alert không firing. Có chứng minh 0% lỗi không?

**Đáp án:** **không**. Không có numerator làm query có thể rỗng do vector matching; cần telemetry/data contract và zero-series initialization phù hợp. Missing khác zero.

### Bài 20 — Alert tên giống nhau ở hai clusters

Hai clusters `prod-eu` và `prod-apac` có cùng `service="checkout"`. Nếu alert expression aggregate `sum by(service)`, điều gì có thể xảy ra?

**Đáp án:** nếu dữ liệu cả hai clusters cùng được query mà `cluster` không giữ, PromQL có thể gộp chúng thành **một labelset service**, che incident riêng ở từng cluster. Phải giữ `cluster` hoặc filter scope theo hợp đồng. Alertmanager grouping không sửa phép aggregate sai này.

### Bài 21 — Đếm `ALERTS`

`ALERTS{alertname="LabNodeQueueAboveTen",alertstate="firing"}` trả hai series value 1. Tổng số firing instances là 2 hay 1?

**Đáp án:** **2**. Hai samples 1 thuộc hai labelsets khác nhau; `count(ALERTS{...})` trả số phần tử tương ứng khi hiện diện. Không hiểu value 1 của mỗi series là “toàn rule chỉ có một alert”.

### Bài 22 — API Prometheus và Alertmanager

Prometheus có một instance pending nhưng Alertmanager UI chưa thấy nó. Có chắc Alertmanager lỗi?

**Đáp án:** chưa. Prometheus quản lý pending nội bộ; Alertmanager thường nhận alerts khi chúng **firing**, sau đó còn nhóm/chờ và routing. Kiểm tra `for` và Prometheus API trước khi điều tra đường gửi.

### Bài 23 — Tốc độ lỗi per node

Lab có HTTP 500 rates a=2,b=1,c=0 và tổng requests a=20,b=16,c=10. Nếu alert per-node tỷ lệ >5%, nodes nào thỏa?

**Đáp án:** **a=10%**, **b=6,25%**; c=0% không thỏa. Query cần tổng hợp cả tử và mẫu theo **`service,node`** để matching đúng, không chia Counter raw theo nhãn `code` và gọi đó là error ratio.

### Bài 24 — Tốc độ lỗi cấp service

Cùng dữ liệu bài 23, khi `sum by(service)` từ tất cả nodes, ratio và số alert instances nếu ngưỡng >6% là gì?

**Đáp án:** `3/46≈6,52%` nên có **một** alert instance `service="checkout"` sau khi đáp ứng `for`. Đây là một incident ở cấp service, không phải ba hoặc hai per-node incidents.

### Bài 25 — Giám sát rule bị lỗi

Prometheus không có active alerts nào nhưng `prometheus_rule_evaluation_failures_total` tăng. Có được kết luận không có sự cố không?

**Đáp án:** không. Rule engine có thể không đánh giá đúng expressions. Xem `/api/v1/rules` health/errors, kiểm tra raw metrics, scheduler, PromQL và cảnh báo riêng cho lỗi rule evaluation.

## 27. Mẫu thiết kế thường gặp và những phản ví dụ

| Mục tiêu | Mẫu phù hợp | Phản ví dụ cần tránh |
| --- | --- | --- |
| Alert một instance mỗi Pod | Giữ `cluster,namespace,pod` | Đặt `$value`/timestamp vào labels |
| Alert một instance mỗi service | `sum/max/count by(cluster,service)` theo đúng ý nghĩa | Xóa nhãn `cluster` vô ý, gộp môi trường |
| Alert nhiều nodes vượt ngưỡng | `count by(service)(queue>10)>=2` | Dùng `queue>bool10` trong `count` |
| Giữ vòng đời alert ổn định | Stable labels; value ở annotations | Severity/template thay đổi liên tục |
| Giảm notifications khi nhiều nodes firing | Alertmanager `group_by` hợp lý | Xóa `node` khỏi identity khi vẫn cần chẩn đoán riêng |
| Chống flapping | `for` và `keep_firing_for` được kiểm thử | Grace quá dài che incident đã resolve/mất telemetry |
| Ratio alerts | `rate` trước aggregate; hai phía cùng keys | Chia trực tiếp các series `code` khác nhau |
| Theo dõi no-data | `up`, presence, expected inventory | Coi không firing là 0 sự cố |
| Kiểm tra state chuyển đổi | `promtool test rules` với labels/timestamps | Chỉ `check rules` rồi suy là logic đúng |
| HA Prometheus | External labels/dedup rõ scope | Dedup hai clusters độc lập chỉ vì cùng service |
| Quan sát firing count | `count(ALERTS{alertstate="firing"})` | Đếm số Slack messages làm số incidents |

### Một số quyết định phải được ghi lại trong runbook

**Phạm vi:** sự cố này cần đội trực khắc phục theo node, pod, route hay service? Cùng một rule expression mà đổi `sum by` có thể thay đổi hoàn toàn ranh giới trách nhiệm.

**Ngưỡng:** dùng Gauge tức thời, 5 phút trung bình hay tỷ lệ Counter? Mỗi kiểu dữ liệu có nghĩa khác và độ trễ riêng; tuyệt đối không dùng `rate` cho Gauge không đơn điệu rồi áp chung cho mọi rule.

**Lifecycle:** `for` bao lâu phù hợp độ nhạy; `keep_firing_for` có cần không; cách cảnh báo mất telemetry độc lập với logic business?

**Routing:** team/severity có ổn định trong labels; Alertmanager group_by theo những chiều nào; khi nhiều nodes cùng lỗi có tạo một message nhưng vẫn giữ từng labelset?

**Kiểm thử:** đã có unit test cả trường hợp một instance, nhiều instances, missing, label churn, zero, recovered và HA? Nếu chưa, một lần rollout relabeling có thể làm alert count thay đổi ngoài dự kiến.

## 28. Checklist triển khai và tài liệu tham khảo

### Checklist A — Biểu thức PromQL và số instances

- [ ] Đã chạy riêng `expr` như một **instant query** ở cùng evaluation timestamp.
- [ ] Đã liệt kê tất cả các **output labelsets** và sample values, không suy số incidents từ tên rule.
- [ ] Hiểu **mỗi labelset cảnh báo cuối khác biệt** xác định một alert instance độc lập.
- [ ] Hiểu một rule có thể tạo **0, 1 hoặc nhiều instances** tùy kết quả PromQL.
- [ ] Biết sample value bằng **0** vẫn là một **phần tử vector hiện diện**.
- [ ] Tránh dùng `> bool` làm alerting expression cuối khi mục tiêu là lọc các series vi phạm.
- [ ] Nếu dùng `bool` để tính toán trung gian, đã lọc lại 0/1 đúng cách trước khi alert.
- [ ] Với Counter ratio, đã `rate` từng raw Counter trước khi aggregate, kiểm tra cùng đơn vị và matching labels.
- [ ] Phân biệt zero, absent, NaN/Inf, staleness và query execution error.
- [ ] Khi metric numerator thiếu, không kết luận tỷ lệ bằng 0 nếu chưa có data contract.
- [ ] Đã xác định whether alert per `node/pod`, `route`, `service` hay `cluster` là đúng đối tượng vận hành.
- [ ] Aggregation `sum/max/count by(...)` được chọn theo **ý nghĩa điều kiện**, không chỉ để giảm số thông báo.
- [ ] Nếu dùng `count(queue>threshold)`, phép so sánh bên trong thực sự **lọc** các phần tử không vi phạm.

### Checklist B — Alert identity, labels và lifecycle

- [ ] `alertname` và các labels định danh chính được giữ **ổn định**.
- [ ] `$value`, timestamps, diagnostic strings được đặt ở **annotations**, không đặt trong labels.
- [ ] Rule-level `labels` không ghi đè nhãn `cluster/service/namespace` dẫn đến nhầm phạm vi.
- [ ] Nhãn `severity`/`team` nhất quán với routing và không thay đổi liên tục theo sample value.
- [ ] Đã quyết định rõ có giữ `instance`, `pod`, `pod_uid` hay chỉ service label khi rollout.
- [ ] Không để raw `request_id`, `user_id`, trace ID hoặc dynamic URL path tạo ra hàng nghìn alert instances.
- [ ] Hiểu `for` được theo dõi **riêng từng alert instance** từ thời điểm nó bắt đầu xuất hiện.
- [ ] Đã thử node mới pending trong khi node khác đã firing.
- [ ] Đã thử cùng một labelset đổi sample value nhưng không mất trạng thái nếu điều kiện vẫn thỏa.
- [ ] Đã thử labelset đổi khiến instance mới bắt đầu lại vòng đời.
- [ ] `keep_firing_for` chỉ dùng khi cần chống flapping và có khả năng chậm resolve; không thay thế missing-metric alerts.
- [ ] Không kỳ vọng một instance đã resolved vẫn tồn tại mãi trong Prometheus active alerts API.
- [ ] `for`/`keep_firing_for`/group interval được chọn theo SLO, nhịp scrape, latency phản ứng và noise.

### Checklist C — Prometheus, Alertmanager và HA

- [ ] `rule_files` trỏ đúng các file đang được Prometheus nạp trong container/máy chủ.
- [ ] `promtool check config` và `promtool check rules` PASS trước khi reload/rollout.
- [ ] Unit tests bằng `promtool test rules` kiểm tra **exp_labels**, **exp_annotations** và trạng thái firing ở các timestamps.
- [ ] Test cả node dưới ngưỡng, node vượt ngưỡng, pending, firing, grace period và resolved.
- [ ] Đã xem `/api/v1/rules?type=alert` để kiểm tra health và query của rules sau reload.
- [ ] Đã xem `/api/v1/alerts` để đếm các instances pending/firing thực tế.
- [ ] Hiểu `ALERTS` là metric theo **mỗi instance/state**, không phải số messages Alertmanager đã gửi.
- [ ] Có alerts độc lập cho exporter DOWN, metric missing khi UP và expected target bị gỡ discovery.
- [ ] `absent(up{job=...})` không được dùng như detector phát hiện từng target mất nếu job vẫn còn targets khác.
- [ ] Alertmanager `group_by`/routing/silence/inhibition được kiểm thử, **không** bị nhầm là thay đổi số instances tại Prometheus.
- [ ] `group_wait`, `group_interval` và `repeat_interval` được cấu hình theo yêu cầu trực vận hành.
- [ ] Đã kiểm chứng external labels/dedup trong HA và giữ ranh giới clusters độc lập.
- [ ] Nhận thức rằng một instance pending có thể chưa xuất hiện trong Alertmanager.
- [ ] Có khả năng xác minh notification delivery/receiver errors độc lập với trạng thái firing.
- [ ] Giám sát rule evaluation failures và missed iterations; “không có firing” không tự nghĩa là hệ thống an toàn.

### Checklist D — Học liệu và vận hành

- [ ] Từng alert có owner, severity, hành động đề xuất và runbook phù hợp.
- [ ] Grafana phân biệt **raw metric**, **expression output**, **firing instances** và **Alertmanager notifications**.
- [ ] Đã ghi lại nhãn nào là danh tính, nhãn nào chỉ là chiều phân tích bổ sung.
- [ ] Alerts per service có thể tìm được các nodes/routes đóng góp qua raw metrics hoặc dashboard drill-down.
- [ ] Tỷ lệ lỗi/histogram queries được kiểm tra no-data, Counter reset, vector matching và cardinality.
- [ ] Đã có regression tests cho thay đổi exporter, relabeling, rollout Pod, thêm route và thay đổi severity.
- [ ] Đã thử lab a/b/c và xác minh kết quả **một rule, nhiều instances** qua UI và `promtool`.
- [ ] Có quy trình rollback rule, kiểm tra reload status và tránh xóa dữ liệu TSDB khi lỗi chỉ ở alert expression.

### Tài liệu Prometheus và Alertmanager chính thức

- **Alerting rules — syntax, `for`, `keep_firing_for`, templating:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Unit testing for recording and alerting rules:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/
- **PromQL operators — filtering, `bool`, set operators:** https://prometheus.io/docs/prometheus/latest/querying/operators/
- **PromQL basics — instant vectors, labels, staleness:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Prometheus HTTP API — alerts and rules:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Prometheus configuration — rule files, evaluation interval, external labels:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Alertmanager overview — grouping, deduplication, silences, routing:** https://prometheus.io/docs/alerting/latest/alertmanager/
- **Best practices for alerting:** https://prometheus.io/docs/practices/alerting/

Các server Prometheus/Alertmanager có thể khác nhau về phiên bản, hỗ trợ các trường cấu hình và cách hiển thị metadata. Đối chiếu **phiên bản đang chạy** với tài liệu tương ứng, kiểm tra những expressions thực trên endpoint của bạn, và không coi một ví dụ lab là bảo đảm thông báo production sẽ đến đúng người.

**Kết luận:** Đơn vị cốt lõi của một alerting rule **không chỉ là tên `alert`**, mà là **mỗi bộ nhãn cảnh báo cuối** được tạo từ một phần tử của instant vector cùng labels của rule. Hai nodes khác nhau có thể cùng firing một loại cảnh báo nhưng vẫn có thời điểm pending, firing và resolved riêng. Một giá trị 0 có thể vẫn là **một phần tử active** nếu expression dùng `bool` không đúng; một metric mất có thể làm cảnh báo **biến mất** chứ không trở thành “khỏe”. Aggregation thay đổi **ý nghĩa và số instances**, còn Alertmanager grouping chỉ thay đổi **cách gửi notifications**. Khi thiết kế đúng label contract, vòng đời `for/keep_firing_for`, telemetry presence, alert grouping và unit tests, hệ thống Prometheus mới phản ánh trung thực từng trường hợp sự cố mà đội vận hành cần hành động, thay vì sinh cảnh báo trùng lặp hoặc im lặng vì thiếu dữ liệu.
