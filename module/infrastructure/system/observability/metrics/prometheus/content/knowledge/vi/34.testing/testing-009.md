# Kiểm thử cảnh báo qua các mốc pending, firing và hết điều kiện

## Mục tiêu bài học

Một rule Prometheus báo lỗi khi một service không phản hồi liên tục trong 5 phút. Trong thử nghiệm, dịch vụ bị ngừng 4 phút rồi phục hồi nhưng đội vận hành vẫn nhận thông báo; lần khác, dịch vụ hỏng 8 phút và cảnh báo ở trạng thái **firing**, nhưng Slack lại không có tin nhắn. Có lúc condition đã hết mà màn hình Alertmanager vẫn hiển thị notification trước đó; ngược lại, một dashboard Grafana hiển thị giá trị 0 trong khi Prometheus rule không hề chuyển sang pending.

Những hiện tượng này chỉ có thể được giải thích khi phân biệt **bốn khái niệm**:

1. **Biểu thức PromQL có trả về vector element hay không** tại từng lần đánh giá?
2. **Prometheus alert rule** đang **inactive, pending hay firing**?
3. Nếu rule có `keep_firing_for`, alert giữ firing bao lâu sau khi điều kiện không còn thỏa?
4. **Alertmanager** đã nhận, nhóm, trì hoãn, silence, inhibit, gửi hoặc giải quyết notification như thế nào?

Bài học thuộc chương **Kiểm thử** trong module **OBSERVABILITY_METRICS_PROMETHEUS**, hướng đến vận hành Prometheus từ scrape/discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana đến hiệu năng và cardinality. Chủ đề tập trung vào **kiểm thử logic thời gian của cảnh báo bằng dữ liệu có thể lặp lại**, thay vì chỉ tạo một sự cố rồi chờ email.

Sau khi học, bạn có thể:

1. Diễn giải chính xác vòng đời **inactive → pending → firing → resolved/inactive** của một instance alert.
2. Tính mốc firing từ `for`, `evaluation_interval`, lần đầu expression trả vector element và các lần đánh giá kế tiếp.
3. Hiểu `for: 0m`/không có `for`, `keep_firing_for` và cách chúng tác động đến trạng thái khi condition chập chờn.
4. Thiết kế test case bao phủ **trước ngưỡng, đúng ngưỡng, sau ngưỡng, recovery, fail lại, missing series, stale markers**.
5. Dùng `promtool check rules` và `promtool test rules` để kiểm thử rule definitions, PromQL và **firing alert sets** tại các mốc thời gian xác định.
6. Không hiểu nhầm `alert_rule_test.exp_alerts: []` là bằng chứng **pending**: nó chỉ chứng minh **chưa có firing alert**, có thể do pending, inactive hoặc expression thiếu dữ liệu.
7. Quan sát pending/firing runtime qua trang **Alerts**, `/api/v1/alerts` và synthetic `ALERTS{alertstate="pending"}` / `ALERTS{alertstate="firing"}`.
8. Phân biệt giá trị **0**, **missing time series**, **stale**, **empty instant vector**, **false comparison**, và những hệ quả đối với `for`.
9. Phân biệt **Prometheus firing** và **Alertmanager notification delivered** khi có `group_wait`, `group_interval`, `repeat_interval`, silence, inhibition và receiver errors.
10. Kiểm thử label identity, template trong annotations, multi-instance alert, flapping, restart/rule reload và query/rule evaluation failures.
11. Lập test matrix, chạy lab an toàn, ghi biên bản expected/actual và đưa kiểm thử vào CI.
12. Thực hiện bài tập có lời giải và hoàn thiện checklist vận hành cảnh báo.

> **Phạm vi kỹ thuật:** Prometheus server/rule engine phát hiện điều kiện; Alertmanager xử lý thông báo. Các ví dụ `promtool`, HTTP API và YAML tuân theo tài liệu chính thức hiện hành, nhưng behavior/version/độ chính xác thời gian chịu chi phối bởi rule evaluation, scrape timing và implementation cụ thể. Những đoạn mã trong bài là **mẫu để thực hành**, chưa được chạy trên hệ thống của người học. Không tự dừng production service, gọi webhook thông báo thật hoặc gửi synthetic incident vào Alertmanager production chỉ để thử.

## 1. Alert có ba trạng thái vận hành, notification là hệ thống khác

### 1.1. Ngôn ngữ phải nhất quán

| Khái niệm | Nghĩa trong Prometheus | Dấu hiệu |
|---|---|---|
| **Inactive** | Expression không trả một element đủ điều kiện cho label set đó, alert không còn active | Không có active alert trong API; `ALERTS` cũ stale |
| **Pending** | Expression đã trả một element nhưng chưa đủ thời gian `for` để firing | `ALERTS{alertstate="pending"} = 1` |
| **Firing** | Điều kiện đã duy trì đủ `for` hoặc không có `for`; có thể còn firing do `keep_firing_for` | `ALERTS{alertstate="firing"} = 1` |
| **Resolved** | Alert từng firing nay đã hết điều kiện và không còn trong firing window | Prometheus inactive; Alertmanager có thể hiển thị resolved/event |
| **Notification** | Thông điệp do Alertmanager receiver gửi | Không đồng nghĩa với bước chuyển pending→firing |

“Resolved” thường là **trạng thái/hoạt động báo hết điều kiện ở luồng notifications**; trong Prometheus rule manager, một instance không tiếp tục có trạng thái “resolved” như pending/firing ở trang active alerts sau khi nó trở thành inactive.

### 1.2. Expression chọn điều kiện bằng vector

```promql
up{job="api"} == 0
```

PromQL comparison **không có `bool`** hoạt động như filter:

- Khi `up=0`, series được giữ trong instant vector (thường giá trị giữ là `0`).
- Khi `up=1`, series **bị loại khỏi kết quả**.
- Khi không có series `up`, expression cũng có thể trả **empty vector**.

Prometheus alerting rule coi **mọi phần tử vector được trả về** là alert active, **không** đòi sample value khác 0. Vì vậy `up == 0` đúng dù sample value của phần tử kết quả là 0.

### 1.3. Không dùng `bool` như một phép lọc alert thông thường

```promql
up{job="api"} == bool 0
```

Khi `up=1`, phép so sánh bool có thể trả sample `0` **nhưng vẫn giữ series trong result**. Nếu dùng làm biểu thức alert, Prometheus vẫn coi series này **active**! Đây là một lỗi điều kiện đặc biệt nghiêm trọng.

**Đúng:**

```promql
up{job="api"} == 0
```

**Chỉ dùng `bool`** khi thật sự muốn tạo giá trị 0/1 để tính toán/hiển thị; nếu đưa vào alerting rule, phải có filter kết quả sau đó phù hợp với semantics.

### 1.4. Một alert có nhiều instances

```text
up{job="api",instance="api-a:8080"} = 0
up{job="api",instance="api-b:8080"} = 0
```

Rule `alert: InstanceDown` tạo **hai alert instances** với label sets khác nhau. A có thể pending từ 10:00, B chỉ pending từ 10:03; chúng không chuyển firing cùng lúc dù cùng tên alert.

Thời gian `for` và `keep_firing_for` được theo dõi theo **identity của mỗi alert label set**.

### 1.5. Sơ đồ vòng đời cơ bản

```mermaid
stateDiagram-v2
  [*] --> Inactive
  Inactive --> Pending: expr trả element, for > 0
  Inactive --> Firing: expr trả element, for = 0
  Pending --> Firing: expr liên tục trả element đủ for
  Pending --> Inactive: expr không còn element
  Firing --> Inactive: expr không còn element, keep_firing_for=0
  Firing --> Firing: vẫn đúng hoặc trong keep_firing_for
  Inactive --> Pending: condition xuất hiện lại
```

Đây là sơ đồ tổng quát. Nếu condition chập chờn trong `keep_firing_for`, alert đã firing có thể **giữ firing** chứ không quay lại pending. Nếu một rule thay nhãn alert, đó có thể là **instance mới** chứ không cùng một trạng thái.

### 1.6. Tại sao “không nhận thông báo” không có nghĩa rule chưa firing?

Sau khi Prometheus chuyển firing:

```text
Prometheus rule
   │ firing
   ▼
Prometheus alert sender / Alertmanager discovery
   │ alerts with labels/StartsAt/EndsAt
   ▼
Alertmanager routing / grouping / dedup / silence / inhibition
   │ group_wait / group_interval / repeat_interval
   ▼
Receiver: email, chat, pager, webhook
```

Có thể Prometheus firing hoàn toàn đúng nhưng Alertmanager đang `group_wait` hoặc alert bị silence/inhibit, receiver retry/fail. **Test rule state** và **test notification path** phải có bằng chứng riêng.

## 2. `for` và mốc thời gian: khi nào pending trở thành firing?

### 2.1. `for` tính từ lần đầu Prometheus thấy condition ở một evaluation

Giả sử rule:

```yaml
groups:
  - name: api-health
    interval: 1m
    rules:
      - alert: APIInstanceDown
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: page
        annotations:
          summary: 'API instance {{ $labels.instance }} unavailable'
```

Tại lần đánh giá 10:02, expression lần đầu trả element của `api-a:8080`; nếu tiếp tục trả element liên tục qua các evaluations, thời điểm sớm nhất firing theo ví dụ là **10:05** (10:02 + 3 phút), không phải 10:04.

### 2.2. Bảng timeline chuẩn với interval 1 phút

Input `up` giả lập cho API:

| Evaluation UTC | `up` | Expr `up==0` có element? | State sau đánh giá | Lý do |
|---|---:|---|---|---|
| 10:00 | 1 | Không | inactive | Service khỏe |
| 10:01 | 1 | Không | inactive | Không active |
| 10:02 | 0 | Có | pending | `activeAt = 10:02` |
| 10:03 | 0 | Có | pending | Đã 1m |
| 10:04 | 0 | Có | pending | Đã 2m |
| 10:05 | 0 | Có | **firing** | Đã đủ 3m |
| 10:06 | 1 | Không | inactive | Không có `keep_firing_for` |

Đây là các evaluation timestamps đã cố định. Thời điểm ứng dụng thực sự ngừng hoạt động có thể nằm **giữa hai scrape/evaluation ticks**, nên độ trễ từ sự cố thực đến firing **không chính xác tuyệt đối bằng 3 phút**.

### 2.3. Đồ thị diễn tiến

```text
Time:      10:00 10:01 10:02 10:03 10:04 10:05 10:06
up:           1     1     0     0     0     0     1
expr:         -     -    yes   yes   yes   yes     -
state:        I     I     P     P     P     F     I
duration:                 0m    1m    2m    3m

I = inactive, P = pending, F = firing
```

### 2.4. `for` không phải một bộ đếm “số lần bad samples”

`for: 3m` không có nghĩa “ba samples `up=0`” hay “ba HTTP scrape thất bại” một cách phổ quát. Rule có `evaluation_interval=1m`, có thể dùng query `rate(...[5m])` trên nhiều scrape samples. Điều kiện cần là expression **tiếp tục có matching element ở mỗi lần rule evaluation trong thời gian yêu cầu**.

### 2.5. Lưu ý về evaluation cadence

Với `evaluation_interval=30s`, `for: 3m`:

```text
first match at 10:02:00
pending evaluations: 10:02:00, :30, 10:03:00, ..., 10:04:30
firing earliest     : 10:05:00
```

Nếu evaluation bị miss/timeout hoặc Prometheus restart, timeline có thể khác. Không dùng bảng dự kiến làm bằng chứng runtime đã diễn ra chính xác nếu không đọc `activeAt` và rule health.

### 2.6. Không có `for` hoặc `for: 0s`

```yaml
- alert: CriticalAPIUnavailable
  expr: up{job="api"} == 0
  labels:
    severity: critical
```

Khi condition có element ở evaluation đầu tiên, alert có thể **firing ngay tại tick đó**. Điều đó vẫn khác “nhận pager ngay”: Alertmanager `group_wait`/routing/receiver có thể trì hoãn hoặc không gửi.

### 2.7. Khác biệt giữa `for` và PromQL range window

```yaml
- alert: HTTPHighErrorRate
  expr: |
    sum(rate(http_requests_total{code=~"5.."}[5m]))
    /
    clamp_min(sum(rate(http_requests_total[5m])), 1)
    > 0.05
  for: 10m
```

`[5m]` là **window tính rate** tại mỗi evaluation; `for: 10m` là **thời gian expression liên tục trả element**. Chúng không đơn giản cộng thành “luôn đúng 15 phút kể từ request lỗi đầu tiên”: ramping average, data freshness/scrape timing và query cadence ảnh hưởng.

### 2.8. `activeAt` là điểm tham chiếu

Prometheus `/api/v1/alerts` trả trường `activeAt` của alert instance; đối với một đợt liên tục, đây là dấu mốc bắt đầu active/pending để so với `for`. Nếu điều kiện biến mất rồi quay lại, instance có thể được tạo mới và `activeAt` đổi.

Không dùng giờ thông báo Alertmanager thay `activeAt` để tính `for`; một notification có thể trễ thêm grouping/route delays.

## 3. Hết điều kiện trước `for`, sau `for` và tái diễn

### 3.1. Condition phục hồi khi đang pending

Rule `for: 3m`, evaluation mỗi phút:

| t | `up` | Expr | State |
|---|---:|---|---|
| 00:00 | 1 | Empty | inactive |
| 01:00 | 0 | Match | pending |
| 02:00 | 0 | Match | pending |
| 03:00 | 1 | Empty | **inactive** |
| 04:00 | 0 | Match | **pending mới** |
| 05:00 | 0 | Match | pending |
| 06:00 | 0 | Match | pending |
| 07:00 | 0 | Match | **firing** |

Đợt đầu chỉ active 2 phút trước khi hết điều kiện; **chưa từng firing**. Đợt thứ hai bắt đầu từ 04:00 và firing tại 07:00.

### 3.2. Bỏ `for` không “giữ nguyên lịch sử pending”

Khi thay rule `for: 3m` thành `for: 0m` trong lúc cảnh báo pending, state behavior trên reload/rule migration phụ thuộc identity/reload mechanics; không coi đây là kỹ thuật “fast-forward” kiểm thử an toàn. Trong lab/CI, tạo rule test riêng và ghi phiên bản config; production reload cần review/rollback.

### 3.3. Condition hết sau khi firing

Với `keep_firing_for` **không có**:

```text
10:02 pending
10:05 firing
10:06 condition no longer matches
10:06 inactive/resolved ở rule manager
```

Đây là mốc rule kết thúc, **không bảo đảm** Alertmanager đã gửi resolved notification tại 10:06. Alert sender, group interval, dedup, `send_resolved`, receipt và channel vận hành có lịch khác.

### 3.4. Một sự cố lần hai không tự cộng `for` với lần đầu

Nếu alert về inactive lúc 10:06, sau đó điều kiện lại true lúc 10:07, alert mới có `activeAt≈10:07` và `for` bắt đầu lại từ đầu. Không cộng 2 phút pending của đợt trước với 1 phút sau recovery.

**Ngoại lệ theo thiết kế:** Nếu `keep_firing_for` giữ một alert đã firing xuyên qua khoảng condition false ngắn, alert đó có thể tiếp tục firing, không đi qua chu trình pending mới.

### 3.5. “No data” không nhất thiết giống “recovered”

Với `up==0`:

- `up=1` → condition false (series có, nhưng filter trả empty).
- `up` **không tồn tại** → expression empty.
- `up=0` → condition true.

Từ góc nhìn rule này, hai trường hợp đầu đều khiến alert không còn matching element, nhưng **nguyên nhân và tác động** hoàn toàn khác. Nếu target **biến mất khỏi service discovery**, `up==0` có thể **không firing**, dù dịch vụ không còn được theo dõi.

Thiết kế alert coverage riêng cho mất target/discovery, ví dụ expected inventory hoặc `absent_over_time` với tập labels được định nghĩa rõ.

### 3.6. Không có nghĩa cứ hết condition là Alertmanager gửi “resolved”

Thông báo resolved phụ thuộc:

- Alert đó từng được Alertmanager nhận và/hoặc notified chưa.
- Receiver hỗ trợ/đã bật `send_resolved`.
- Alertmanager grouping, dedup và notification log.
- Prometheus tiếp tục gửi updates/resolved alerts trong vòng đời thiết kế.
- Network delivery và receiver availability.

Nếu alert firing nhưng đã bị silence trước lần group_wait, người dùng có thể **không bao giờ** nhận firing notification, nên cũng không mong một cặp “firing + resolved email” cho mọi test.

## 4. `keep_firing_for`: điều kiện hết nhưng alert chưa resolved

### 4.1. Phân biệt hai khoảng thời gian

```yaml
groups:
  - name: api-health
    interval: 1m
    rules:
      - alert: APIInstanceDown
        expr: up{job="api"} == 0
        for: 3m
        keep_firing_for: 5m
        labels:
          severity: page
        annotations:
          summary: 'API instance unavailable'
```

Hai khoảng có ý nghĩa khác nhau:

- `for: 3m`: sau lần đầu matching, phải active liên tục đủ thời gian trước khi **firing**.
- `keep_firing_for: 5m`: alert **đã firing** được giữ firing một khoảng kể từ khi điều kiện cuối cùng còn đúng, nhằm tránh flapping/false recovery.

`keep_firing_for` không biến một alert **chưa từng firing** thành firing trong khi condition đã hết. Nó giải quyết pha **firing → inactive**, không phải pha **pending → firing**.

### 4.2. Ví dụ có điều kiện false ngắn

```text
Evaluation cadence = 1m
for                  = 3m
keep_firing_for      = 5m

10:02 first match   → pending
10:05 match         → firing
10:06 no match      → still firing (trong grace period)
10:07 no match      → still firing
10:08 match again   → remains firing, grace interruption được xóa/điều chỉnh
10:09 match         → firing
```

Đây là mô hình tình huống, không phải bằng chứng một mốc resolved sau khi false. Nếu condition tiếp tục true lúc 10:08, alert vốn vẫn firing sẽ không cần bắt đầu `for` mới.

### 4.3. Mốc resolved sau khoảng grace

Giả sử **lần cuối condition đúng** là 10:05 và không có lần true nào khác. Với `keep_firing_for: 5m` và evaluations 1m, alert tiếp tục firing trong các tick sau đó, rồi về inactive khi vượt/đến giới hạn grace theo implementation. Cần kiểm thử **đúng boundary tick** trên version cụ thể bằng `promtool`/runtime API, vì rule manager đánh giá ở ticks và event timestamps có thể lệch scrape.

Điều chắc chắn về semantics là **không resolved ngay ở first-false evaluation** như khi `keep_firing_for: 0s`.

### 4.4. Không cộng `for + keep_firing_for` thành latency báo động

Một cách hiểu sai:

```text
for: 3m
keep_firing_for: 5m
→ "alert sẽ firing sau 8 phút"
```

Sai. Alert bắt đầu firing sau khi condition duy trì đủ `for`; `keep_firing_for` chỉ ảnh hưởng thời gian **sau khi condition không còn đúng** và alert đã firing.

### 4.5. Thử flapping phải có hai nhánh

| Nhánh | Dữ liệu | Expected |
|---|---|---|
| Trước firing | Condition true 2m, false, sau đó true lại | Pending reset; không firing nhờ grace |
| Sau firing | Condition true đủ 3m, false 2m, true lại | Giữ firing nếu trong `keep_firing_for: 5m` |
| Sau firing, recovery dài | Condition true đủ 3m, false lâu hơn grace | Eventually inactive/resolved |
| Sau khi resolved | Condition lại true | Pending mới, đủ `for` mới firing |

Đây là bốn nhánh khác nhau; một test “alert đã firing rồi condition false” không chứng minh hành vi pending reset.

### 4.6. Không dùng grace để che data outage kéo dài

`keep_firing_for` hữu ích khi dữ liệu thỉnh thoảng missing, nhưng nếu mọi metrics ngừng xuất, Prometheus có thể vẫn giữ một alert firing thêm vài phút rồi âm thầm resolve dù service còn lỗi. Cần có alert riêng về **telemetry missing** và freshness/discovery, không biến grace period thành thay thế hoàn toàn data quality monitoring.

### 4.7. Thay đổi grace là thay đổi hành vi sự cố

Từ `keep_firing_for: 0s` sang `15m`:

- Có thể giảm resolved/firing flapping.
- Alertmanager sẽ thấy một alert firing lâu hơn sau recovery.
- On-call có thể phải chờ lâu hơn để thấy resolved.
- Có thể kéo dài inhibition đối với alerts phụ thuộc.

Review SLO, escalation và notification policy trước khi rollout; không copy threshold từ một đội khác.

## 5. PromQL điều kiện cảnh báo: truthiness, empty vector và phép so sánh

### 5.1. Alert rule cần instant vector làm kết quả

Prometheus alerting rule nhận một **instant vector**; mỗi element tạo một alert instance cho label set đó. Các biểu thức scalar phải được biến đổi phù hợp (nếu logic cần), nhưng phải cẩn thận không tạo một element vô điều kiện.

Ví dụ tốt:

```promql
up{job="api"} == 0

node_filesystem_avail_bytes{mountpoint="/data"} < 10 * 1024 * 1024 * 1024

sum by (job) (
  rate(http_requests_total{code=~"5.."}[5m])
) > 10
```

### 5.2. Vì sao `== bool 0` nguy hiểm?

Giả sử:

```text
up{instance="api-a"} = 1
up{instance="api-b"} = 0
```

Query thường:

```promql
up == 0
```

trả **chỉ** API B với sample value `0`. Query bool:

```promql
up == bool 0
```

có thể trả **cả A và B**, A có value 0, B có value 1. Khi expression này được dùng trực tiếp làm alerting rule, **cả A và B active** vì chúng đều là vector elements.

### 5.3. `unless`, `and` và vector matching có thể làm mất identity

Ví dụ:

```promql
up{job="api"} == 0
unless on (instance)
maintenance_mode{job="api"} == 1
```

Biểu thức loại alerts cho instances có maintenance flag theo matching. Nhưng nếu `maintenance_mode` có nhiều series/labels trùng hoặc bị stale, kết quả có thể khác expected. Unit test phải bao phủ:

- Có/không có maintenance series.
- Maintenance=0/1.
- Join labels và cardinality.
- Một service nhiều instances.

### 5.4. `absent` và `absent_over_time`

Nếu:

```promql
absent(up{job="api"})
```

trả một phần tử khi **không có bất kỳ series `up{job="api"}` nào**, cảnh báo có thể phát hiện job biến mất hoàn toàn. Nó **không** bảo đảm báo thiếu **một instance** khi vẫn còn các instances khác. Muốn kiểm tra per-instance expected inventory, cần nguồn expected targets hoặc recording rules đối chiếu.

Ví dụ:

```promql
absent_over_time(up{job="api"}[10m])
```

trả phần tử nếu hoàn toàn không có raw samples phù hợp trong 10 phút; không được hiểu là “một lỗi scrape bất kỳ trong 10 phút”.

### 5.5. `or vector(0)` có thể che missing series

Một query:

```promql
some_metric or vector(0)
```

thay empty bằng một value 0 không label trong một số tình huống. Nó có thể biến “không có dữ liệu” thành “giá trị bằng 0” đối với dashboard/alert. Không thêm fallback 0 tùy tiện khi sự mất metrics là lỗi cần phát hiện.

### 5.6. Alert trên Counter: `rate` và `increase`

```promql
rate(http_requests_total{job="api",code=~"5.."}[5m]) > 1
```

Alert kiểm tra rate tại mỗi evaluation; cửa sổ `[5m]` cần ít nhất hai samples hợp lệ. Nếu target mới xuất hiện, rate có thể empty dù dịch vụ có lỗi; đây là trường hợp test phải có **warm-up series** hoặc test nhánh thiếu samples.

### 5.7. Ratio và denominator bằng 0

Ví dụ:

```promql
sum by (job) (rate(http_requests_total{code=~"5.."}[5m]))
/
sum by (job) (rate(http_requests_total[5m]))
> 0.05
```

Nếu không có traffic, denominator=0 hoặc expression empty; phép chia có thể sinh NaN/Inf tùy trường hợp. Cần policy rõ:

- Không báo error ratio khi traffic quá thấp.
- Có cảnh báo traffic missing độc lập nếu đáng ra phải có traffic.
- Lọc dựa trên **minimum request rate** hoặc observations với labels match đúng.

Thí dụ phiên bản có guard:

```promql
(
  sum by (job) (rate(http_requests_total{code=~"5.."}[5m]))
  /
  sum by (job) (rate(http_requests_total[5m]))
  > 0.05
)
and on(job)
(
  sum by(job) (rate(http_requests_total[5m])) > 1
)
```

Không dùng `clamp_min(denominator,1)` một cách mù quáng vì nó đổi semantics khi traffic nhỏ, nhất là khi tính error ratio.

### 5.8. `NaN`, `+Inf`, stale và zero không giống nhau

| Trạng thái | PromQL biểu hiện | Hệ quả |
|---|---|---|
| Sample 0 | Series có mặt, value 0 | `metric == 0` giữ series |
| Sample 1 | Series có mặt, value 1 | `metric == 0` loại series |
| Missing | Không có series trong instant vector | Không tạo alert cho selector đó |
| Stale | Sample cũ đã được đánh stale | Instant vector có thể không chọn series |
| NaN/Inf | Giá trị số đặc biệt | Comparisons/query có semantics khác; test riêng |
| `bool` filter | Có thể vẫn giữ element value 0 | Có thể kích hoạt alert ngoài ý muốn |

### 5.9. Tránh alert tự tham chiếu không có guard

Một alert về số firing alerts:

```promql
count(ALERTS{alertstate="firing"}) > 100
```

có thể hữu ích để phát hiện alert storm, nhưng nếu alert này làm tăng firing count thì phải xem feedback và logic thresholds. Đừng dùng `ALERTS` query để thay thế test logic rule của một ứng dụng.

### 5.10. Validation hai tầng

Với mỗi alert rule:

1. Test **PromQL expression** ở các mốc (match/empty, value và labels).
2. Test **alert state** với `for`/`keep_firing_for`, label identity, evaluation cadence.

Hai tầng này giúp tránh lỗi: “PromQL đúng tại t=10:05, nhưng alert không firing vì pending bắt đầu từ t=10:04”.

## 6. Scrape interval, evaluation interval, lookback và staleness

### 6.1. Ba đồng hồ độc lập

```text
Application:         sự kiện/down/up thật
Scrape interval:     khi Prometheus hỏi metrics target
Evaluation interval: khi rule PromQL được đánh giá
Alertmanager:        notification grouping/dispatch ticks
```

Ví dụ ứng dụng down 10:00:10, scrape mỗi 30s và rule evaluate mỗi 1m. Lần đầu `up==0` được rule thấy có thể là 10:01:00 (hoặc sớm hơn tùy lịch), nên `for:5m` có thể firing khoảng 10:06:00, không phải 10:05:10.

### 6.2. Tạo một bảng timeline kiểm chứng

Cho một test hãy ghi:

```text
t_event_down
t_scrape_detects_up_0
t_first_rule_evaluation_matching
t_pending_activeAt
t_firing
t_event_recovered
t_scrape_detects_up_1
t_first_rule_evaluation_without_match
t_resolved_or_keep_firing_expiry
t_alertmanager_receipt
t_notification_sent_or_suppressed
```

Đây là bảng **xác minh end-to-end**, không chỉ một cặp timestamps “dừng ứng dụng” và “nhận email”.

### 6.3. Lookback delta không tạo sample mới

Prometheus instant query có lookback để chọn sample gần nhất còn hợp lệ khi evaluation time không khớp scrape timestamp. Nếu một target không còn được scrape nhưng chưa stale, giá trị gần nhất có thể vẫn được chọn trong một khoảng, ảnh hưởng mốc bắt đầu/thoát condition.

Không coi giá trị lấy theo lookback là sample mới chứng minh target còn hoạt động. Test cần có dữ liệu stale và explicit missing, không chỉ data points 0/1.

### 6.4. Staleness markers

Prometheus có cơ chế đánh stale khi series ngừng được scrape hoặc target biến mất. Khi stale marker có hiệu lực, instant vector không tiếp tục giữ sample cũ dù lookback window chưa hết. Nhưng staleness behavior có ngoại lệ/timing sau restart/discovery thay đổi; không khẳng định mọi target removal tạo stale marker **ngay tại giây mất**.

### 6.5. Lỗi scrape vs mất target khỏi discovery

**Scrape thất bại nhưng target vẫn discovered:**

```text
up{job="api",instance="api-a"} = 0
```

**Target không còn discovered:**

```text
up{job="api",instance="api-a"} có thể stale/biến mất
```

Rule `up==0` xử lý hai tình huống **khác nhau**. Nếu môi trường autoscaling/Kubernetes có thể xóa targets, cần expected target count và no-data monitoring.

### 6.6. `for` không duy trì qua một evaluation empty nếu không có keep behavior

Ví dụ:

```text
10:00 expr match     → pending
10:01 expr match     → pending
10:02 expr empty     → inactive (pending reset)
10:03 expr match     → pending mới
```

Điều này có thể xảy ra do scrape gap/series staleness dù ứng dụng thực đang lỗi. `keep_firing_for` **không tự cứu pending chưa firing**; cần sửa data availability, query robustness hoặc lựa chọn threshold/timing phù hợp.

### 6.7. Query range window phải đủ samples

Alert:

```promql
rate(http_requests_total[1m]) > 100
```

với scrape interval 60s dễ có window chỉ một sample (hoặc không đủ cho rate) tại nhiều evaluation ticks. Dù vận hành hệ thống có lưu lượng, expression có thể empty gây reset pending. Nên chọn range window đủ lớn so với scrape interval và jitter, thường ít nhất vài scrapes, đo thực tế.

### 6.8. Missed rule evaluations

Nếu rule group mất 2 phút vì query overload trong khi interval 30s, Prometheus có thể miss các evaluation ticks. `for` là duration từ lần đầu active; nhưng việc condition có tiếp tục đúng trong khoảng missed ticks không được đo trực tiếp tại từng tick. Đây là **suy giảm độ tin cậy quan sát**; kiểm tra `prometheus_rule_group_iterations_missed_total` hoặc metric tương đương của version, evaluation duration/health và logs.

Không coi mốc lý tưởng trong test là SLA firing time nếu rule group đang chậm.

### 6.9. Query offset và remote ingestion delay

Prometheus có `query_offset` cho rule group hoặc `global.rule_query_offset` theo release, dùng đánh giá dữ liệu lùi thời gian để chờ ingest. Nếu bật offset 2m, condition “thời điểm hiện tại” mà rule nhìn có thể là **data 2 phút trước**. Điều này ảnh hưởng phát hiện/recovery latency; khi test, phải ghi effective rule offset.

### 6.10. Độ trễ alerting đầu-cuối là tổng nhiều thành phần

Một mô hình để ước lượng:

```text
Detection latency:
  event → next scrape/ingest → next rule evaluation

Persistence:
  for duration + evaluation quantization

Notification:
  Prometheus alert delivery → Alertmanager group_wait/group_interval
  → receiver retries/network/channel
```

Không cam kết “for:5m → thông báo sau đúng 5m” trong SLO mà không đo toàn tuyến.

## 7. Label identity, annotations và biến động làm reset pending

### 7.1. Identity là alert name cộng labels

Rule:

```yaml
- alert: APIHighLatency
  expr: |
    histogram_quantile(
      0.95,
      sum by (job, instance, le) (
        rate(http_request_duration_seconds_bucket[5m])
      )
    ) > 0.5
  for: 10m
  labels:
    team: platform
    severity: warning
  annotations:
    summary: 'High p95 on {{ $labels.instance }}'
```

Output labels từ expression, tên alert và các rule labels tạo identity alert instance. Nếu labels của alert thay đổi giữa evaluations, Prometheus coi đó là **instance khác**, có thể làm `for` bắt đầu lại.

### 7.2. Không đặt `$value` vào labels thay đổi liên tục

**Sai:**

```yaml
labels:
  severity: warning
  current_p95: '{{ $value }}'
```

`$value` thay đổi mỗi lần evaluate; `current_p95` thành label biến động, tạo alert identity mới liên tục, reset pending/flapping, tăng `ALERTS` series cardinality và gửi notifications lặp.

**Đúng:**

```yaml
labels:
  severity: warning
annotations:
  description: 'Current p95={{ $value }}s'
```

Annotations không phải labels dùng để định danh alert; dùng cho thông tin động và runbook/context.

### 7.3. Rule labels có thể override input labels

Theo Prometheus alerting rules, `labels` trên rule có thể thay labels cùng tên từ expression. Ví dụ expression trả `team="payments"` nhưng rule gắn `team: platform`, output alert identity/team routing sẽ là `platform`. Test phải kiểm tra **labels cuối cùng**, không chỉ selector labels từ metric.

### 7.4. Grouping làm mất identity cần thiết

```promql
sum(rate(http_requests_total{code=~"5.."}[5m])) > 10
```

Expression tổng không giữ `job`/`instance` → một alert aggregate duy nhất. Nếu muốn per-job:

```promql
sum by (job) (
  rate(http_requests_total{code=~"5.."}[5m])
) > 10
```

Chọn aggregation theo mục đích cảnh báo, không giữ request-level labels gây bão alert.

### 7.5. Thử hai instances start khác thời điểm

Một test với:

```text
api-a unhealthy bắt đầu t=2m
api-b unhealthy bắt đầu t=4m
for=3m, evaluation interval=1m
```

Expected:

```text
api-a firing at t=5m
api-b firing at t=7m
```

Không tạo một group alert chỉ vì cả hai cùng `alertname`; test expected per-label set.

### 7.6. External labels và Alertmanager fingerprint

Prometheus có thể gắn `external_labels` khi gửi alerts ra Alertmanager; hai HA Prometheus cùng một logical alert có thể được deduplicate nếu Alertmanager nhận cùng labels phù hợp. Nếu mỗi replica gắn `replica=a/b` mà không có thiết kế dedup/label normalization, Alertmanager có thể coi hai alerts khác nhau.

**Test runtime Alertmanager** cần ghi labels thực nhận sau các bước relabeling, không chỉ output local rule labels.

### 7.7. Severity, team và annotations có vai trò khác nhau

- `severity`/`team` là labels để routing/dedup và xác định identity.
- `summary`/`description`/`runbook_url` là annotations mô tả người đọc.
- Các giá trị động (mức latency, current count) nên nằm trong **annotations**.
- Các labels động có thể tạo churn/notification storm.

### 7.8. Không dùng raw URL và user ID làm alert labels

Một rule theo `path="/order/12345"` có thể tạo vô số alerts per unique URL; alert identity cũng churn. Chuẩn hóa route templates trong instrumentation hoặc aggregate về dimension bounded:

```promql
sum by (job, route) (
  rate(http_requests_total{code=~"5.."}[5m])
) > 10
```

Với `route` đã normalized (ví dụ `/order/{id}`). Tránh che root cause bằng `labeldrop` không có đánh giá ảnh hưởng data quality.

### 7.9. Rule label changes trong rollout

Thay `severity: warning` thành `severity: critical` có thể thay identity alert, khiến phiên bản alert cũ resolved và phiên bản mới pending/firing theo `for`. Kiểm thử rollout phải xét giai đoạn dual-label và Alertmanager routing, không chỉ PromQL expression.

### 7.10. Tên alert trùng nhau không nhất thiết là một alert instance

Prometheus cho phép nhiều rules có cùng `alertname`, các alert instances khác labels; khi `promtool alert_rule_test` có nhiều rules chung name, expected list phải chứa **hợp các firing alerts** của tên đó. Tránh đặt trùng names trong một bộ rules nếu không có lý do vận hành rõ.

## 8. Bộ kiểm thử đầu tiên bằng `promtool test rules`

### 8.1. Unit test thay cho việc gây sự cố thật

`promtool test rules` cung cấp input time series giả theo timestamps, chạy rule evaluations và so **firing alerts** với expected labels/annotations; có thể test riêng PromQL expression. Nó không cần kết nối production Prometheus hoặc gửi notification cho người dùng.

### 8.2. Bố cục lab

```text
lab/
├── rules.yml              # rules cần test
└── rule-tests.yml         # input_series + assertions
```

Hai file chỉ là **minh họa trong bài viết**; khi làm bài thực hành, tạo chúng ở workspace lab được ủy quyền, không sao chép vào cấu hình production khi chưa review.

### 8.3. `rules.yml`

```yaml
groups:
  - name: api-health
    interval: 1m
    rules:
      - alert: APIInstanceDown
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: page
          team: platform
        annotations:
          summary: 'API instance {{ $labels.instance }} is unavailable'
          description: 'Prometheus has observed up=0 for 3 minutes.'
```

### 8.4. `rule-tests.yml` — fixture đủ hai đợt sự cố

```yaml
rule_files:
  - rules.yml

evaluation_interval: 1m

tests:
  - name: api-down-pending-firing-recovery-repeat
    interval: 1m
    input_series:
      - series: 'up{job="api",instance="api-a:8080"}'
        # t=0..12m, mỗi token là một phút
        values: '1 1 0 0 0 0 1 1 0 0 0 0 0'

    alert_rule_test:
      # T=0: khỏe, không firing
      - eval_time: 0m
        alertname: APIInstanceDown
        exp_alerts: []

      # T=2: mới pending
      - eval_time: 2m
        alertname: APIInstanceDown
        exp_alerts: []

      # T=4: chưa đủ 3m
      - eval_time: 4m
        alertname: APIInstanceDown
        exp_alerts: []

      # T=5: đủ 3m liên tục, firing
      - eval_time: 5m
        alertname: APIInstanceDown
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              severity: page
              team: platform
            exp_annotations:
              summary: 'API instance api-a:8080 is unavailable'
              description: 'Prometheus has observed up=0 for 3 minutes.'

      # T=6: recovery, keep_firing_for không khai
      - eval_time: 6m
        alertname: APIInstanceDown
        exp_alerts: []

      # T=8: đợt mới chỉ pending
      - eval_time: 8m
        alertname: APIInstanceDown
        exp_alerts: []

      # T=11: đủ 3m trong đợt thứ hai
      - eval_time: 11m
        alertname: APIInstanceDown
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              severity: page
              team: platform
            exp_annotations:
              summary: 'API instance api-a:8080 is unavailable'
              description: 'Prometheus has observed up=0 for 3 minutes.'

    promql_expr_test:
      - expr: 'up{job="api"} == 0'
        eval_time: 2m
        exp_samples:
          - labels: 'up{job="api",instance="api-a:8080"}'
            value: 0

      - expr: 'up{job="api"} == 0'
        eval_time: 6m
        exp_samples: []
```

### 8.5. Chạy test

```bash
# Chạy trong thư mục lab chứa cả hai YAML.
promtool check rules rules.yml
promtool test rules rule-tests.yml
```

`promtool check rules` kiểm tra cú pháp/PromQL và `promtool test rules` so simulated evaluations. Hai lệnh này **không** chứng minh đã gửi/nhận một notification trong Alertmanager.

### 8.6. Bảng diễn giải fixture

```text
index:   0  1  2  3  4  5  6  7  8  9 10 11 12
time m:  0  1  2  3  4  5  6  7  8  9 10 11 12
up:      1  1  0  0  0  0  1  1  0  0  0  0  0
state:   I  I  P  P  P  F  I  I  P  P  P  F  F

I=inactive, P=pending, F=firing
```

**Cẩn thận:** `alert_rule_test.exp_alerts: []` chỉ nói **không có firing alert**. Ở t2 (pending) và t6 (inactive) đều expected rỗng. Để xác minh riêng pending, dùng Prometheus runtime UI/`/api/v1/alerts`/`ALERTS` hoặc framework state inspection được hỗ trợ trên version cụ thể.

### 8.7. Regression test trước thay đổi `for`

Nếu một thay đổi chuyển `for: 3m` thành `for: 4m` mà không sửa expectation, assertion firing tại t5m cần fail. Đây là tín hiệu thay đổi behavior ảnh hưởng SLO, phải review cùng on-call team.

### 8.8. Multi-instance expected outputs

Nếu API A lỗi từ t2 và API B lỗi từ t4:

```text
at t5: A firing, B pending  → exp_alerts chỉ chứa A
at t7: A firing, B firing   → exp_alerts chứa A và B
```

Đừng đưa regex matcher `instance=~"api-.*"` vào `exp_labels`; expected labels phải là literal strings cho từng alert instance.

## 9. Bổ sung negative cases, missing samples và PromQL tests

### 9.1. Recovery trước firing reset pending

Test input khác cho chính rule `for:3m`:

```yaml
tests:
  - name: pending-recovery-reset
    interval: 1m
    input_series:
      - series: 'up{job="api",instance="api-a:8080"}'
        values: '1 0 0 1 0 0 0 0'
    alert_rule_test:
      - eval_time: 2m
        alertname: APIInstanceDown
        exp_alerts: []
      - eval_time: 3m
        alertname: APIInstanceDown
        exp_alerts: []
      - eval_time: 6m
        alertname: APIInstanceDown
        exp_alerts: []
      - eval_time: 7m
        alertname: APIInstanceDown
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              severity: page
              team: platform
            exp_annotations:
              summary: 'API instance api-a:8080 is unavailable'
              description: 'Prometheus has observed up=0 for 3 minutes.'
```

Từ t1→t2 chưa đủ 3m, t3 condition hết, t4 bắt đầu pending **mới**, t7 mới firing.

### 9.2. `_` và `stale` trong promtool fixture

Tài liệu unit testing cho phép:

- `_`: missing sample ở vị trí đó.
- `stale`: staleness marker.
- `1+0x3`: bốn giá trị 1.
- `0x3`: bốn giá trị 0.

Ví dụ:

```yaml
input_series:
  - series: 'up{job="api",instance="api-a:8080"}'
    values: '1 0 0 stale _ _ 0 0 0 0'
```

Một `_` không có nghĩa instant query tại tick đó **ngay lập tức empty**, vì selector có thể lấy sample cũ trong lookback. `stale` có semantics khác. Khi cần test failure, hãy kiểm chứng expected query result ở tick đó, không đoán từ dấu `_`.

### 9.3. Ba failure cases phải tách

| Fixture | Thực tế tượng trưng | Kết quả thường thấy với `up==0` |
|---|---|---|
| `up=0` | Target discovered nhưng scrape failed | Element matching → pending/firing |
| `up=1` | Target scraped thành công | Filter trả empty → inactive |
| `up stale/absent` | Target bị mất hoặc không còn dữ liệu | Có thể empty → không alert |

Đây là lý do **test mất discovery** phải riêng với **test HTTP endpoint không phản hồi**.

### 9.4. Test PromQL không phải test state

Ví dụ:

```yaml
promql_expr_test:
  - expr: 'up{job="api",instance="api-a:8080"} == 0'
    eval_time: 2m
    exp_samples:
      - labels: 'up{job="api",instance="api-a:8080"}'
        value: 0
```

Nó chứng minh PromQL trả series tại t2, không chứng minh alert đã firing ở t2 khi `for>0`. Đó là hai khẳng định khác nhau.

### 9.5. Time-dependent rules

Mặc định thời gian của unit tests bắt đầu từ Unix epoch. Đặt `start_timestamp` nếu rule dùng `hour()`, `day_of_week()` hoặc label templates phụ thuộc thời gian:

```yaml
tests:
  - name: time-zone-boundary
    start_timestamp: '2026-12-01T00:00:00Z'
    interval: 1m
    input_series: []
    # eval_time trong tests là offset tương đối với start_timestamp
```

Đừng truyền absolute wall clock time vào `eval_time` sau khi đã có `start_timestamp`.

### 9.6. Floating point fuzzy compare

`fuzzy_compare: true` có thể bỏ qua sai số bit cuối mantissa trong floating point tests. Không dùng nó để bỏ qua khác biệt lớn về thời gian firing, labels, severity hoặc values.

### 9.7. Evaluation order

Nếu một alert query recording rule thuộc group khác, kiểm thử dependency có thể cần:

```yaml
group_eval_order:
  - recording-group
  - alerting-group
```

Test cũng cần phản ánh điều kiện runtime: rule groups có thể có offset/interval khác và không nhất thiết dùng cùng sample được vừa ghi trong cùng tick.

### 9.8. Alertnames trùng nhau

Khi nhiều rules có cùng `alertname`, `promtool` expected list của tên đó phải gồm **union tất cả firing instances**. Nếu test chỉ liệt kê một rule instance thì có thể fail vì thiếu expected alert khác.

### 9.9. Test annotations có template

Input label `instance=api-a:8080`, annotation:

```yaml
summary: 'API instance {{ $labels.instance }} is unavailable'
```

Expected:

```yaml
exp_annotations:
  summary: 'API instance api-a:8080 is unavailable'
```

Các giá trị động như `$value` nên nằm trong annotations, không nên nằm trong labels do thay đổi identity.

### 9.10. Negative assertions trước, tại và sau firing

Một bộ test đáng tin phải bao phủ:

```text
before first match   → no firing
first matching tick  → no firing nếu for>0
just before for      → no firing
at threshold         → firing
first recovered tick → no firing nếu keep=0
reoccurrence         → pending mới
second threshold     → firing
```

Kết quả no firing không phân biệt pending/inactive; bổ sung runtime state observation khi yêu cầu kiểm tra ba trạng thái đầy đủ.

## 10. Kiểm thử `keep_firing_for` bằng fixture riêng

### 10.1. Rule chuyên biệt cho grace behavior

Trong lab, dùng một `grace-rules.yml`:

```yaml
groups:
  - name: grace-test
    interval: 1m
    rules:
      - alert: APIInstanceDownWithGrace
        expr: up{job="api"} == 0
        for: 2m
        keep_firing_for: 3m
        labels:
          severity: warning
```

Kiểm tra binary `promtool`/Prometheus version có hỗ trợ field `keep_firing_for` trước khi chạy; nếu không, ghi giới hạn và nâng cấp theo quy trình thay vì âm thầm xóa field.

### 10.2. `grace-tests.yml`

```yaml
rule_files:
  - grace-rules.yml

evaluation_interval: 1m

tests:
  - name: keep-firing-after-recovery
    interval: 1m
    input_series:
      - series: 'up{job="api",instance="api-a:8080"}'
        # t0=1; t1-t3=0; t4-t8=1; t9-t11=0
        values: '1 0 0 0 1 1 1 1 1 0 0 0'
    alert_rule_test:
      - eval_time: 2m
        alertname: APIInstanceDownWithGrace
        exp_alerts: []
      - eval_time: 3m
        alertname: APIInstanceDownWithGrace
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              severity: warning
            exp_annotations: {}
      - eval_time: 4m
        alertname: APIInstanceDownWithGrace
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              severity: warning
            exp_annotations: {}
      - eval_time: 5m
        alertname: APIInstanceDownWithGrace
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              severity: warning
            exp_annotations: {}
      - eval_time: 8m
        alertname: APIInstanceDownWithGrace
        exp_alerts: []
      - eval_time: 10m
        alertname: APIInstanceDownWithGrace
        exp_alerts: []
      - eval_time: 11m
        alertname: APIInstanceDownWithGrace
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              severity: warning
            exp_annotations: {}
```

Giải thích: t1 bắt đầu pending, t3 firing sau 2m; t4/t5 condition false nhưng alert còn trong grace window. t8 đã lâu hơn 3m không match nên inactive. t9 bắt đầu pending mới, t11 firing. Các assertion tránh tick **đúng ranh giới** grace t6 để tập trung vào semantics, không phụ thuộc rounding/evaluation implementation.

### 10.3. Hai negative tests không thể thiếu

1. **Before firing:** condition true t1, false t2, true lại t3. Alert chưa firing ở t1, nên không được giữ pending xuyên false chỉ vì có grace.
2. **After grace:** alert đã firing, condition false đủ lâu. Test một tick chắc chắn ngoài grace để chứng minh nó eventually inactive.

Nếu chỉ test t4 firing, một bug “không bao giờ resolve” vẫn có thể lọt.

### 10.4. Recovery ngắn rồi lỗi lại

```text
t1..t3 condition true  → fires at t3
t4..t5 condition false → grace giữ firing
t6..t7 condition true  → tiếp tục firing
t8..N condition false  → grace tính lại theo last-met semantics
```

Phải có test riêng nếu tổ chức phụ thuộc chống flapping; ghi exact ticks và phiên bản để chốt kỳ vọng tại boundary.

### 10.5. Vì sao không dùng grace để thay monitoring data loss?

Nếu exporter ngừng gửi metrics trong nhiều phút, alert đang firing có thể được giữ tạm rồi resolved. Điều đó **không có nghĩa service đã hồi phục**. Song song nên có alert loss of telemetry/scrape discovery và kiểm tra freshness.

## 11. Kiểm chứng pending/firing ở Prometheus runtime

### 11.1. Ba nguồn quan sát trạng thái

| Nguồn | Giá trị | Giới hạn |
|---|---|---|
| Prometheus **Alerts** UI | Liệt kê active pending/firing, labels và state | Người dùng phải có quyền xem Prometheus |
| `GET /api/v1/alerts` | JSON active alerts, `state` và `activeAt` | API state snapshot, không phải lịch sử đầy đủ |
| `ALERTS{alertstate="pending"|"firing"}` | Synthetic series trong TSDB | Chỉ biểu thị khi trạng thái active; stale khi hết |

### 11.2. Đọc API active alerts

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

Một kết quả **minh họa**:

```json
{
  "status": "success",
  "data": {
    "alerts": [
      {
        "labels": {
          "alertname": "APIInstanceDown",
          "job": "api",
          "instance": "api-a:8080",
          "severity": "page",
          "team": "platform"
        },
        "annotations": {
          "summary": "API instance api-a:8080 is unavailable"
        },
        "state": "pending",
        "activeAt": "2026-12-01T10:02:00Z",
        "value": "0e+00"
      }
    ]
  }
}
```

JSON này minh họa **một instant snapshot**, không phải kết quả đã chạy. Khi rule firing tại t10:05 trong ví dụ, `state` sẽ được kỳ vọng thành `firing` còn `activeAt` có thể vẫn phản ánh mốc đầu 10:02.

### 11.3. Query `ALERTS` synthetic metric

```promql
ALERTS{alertname="APIInstanceDown",alertstate="pending"}

ALERTS{alertname="APIInstanceDown",alertstate="firing"}
```

Theo tài liệu Prometheus, sample value là **1 khi alert ở trạng thái được mô tả**, stale khi không còn ở trạng thái đó. Do đó:

```text
10:02 pending: ALERTS{alertstate="pending"} = 1
10:05 firing:  ALERTS{alertstate="firing"}  = 1
10:06 resolved, keep=0: không còn active ALERTS series
```

Không dùng query `ALERTS{alertstate="pending"} == 0` để tìm pending đã hết — series đã stale/biến mất, không chuyển value về 0.

### 11.4. Query API trực tiếp

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=ALERTS{alertname="APIInstanceDown",alertstate="pending"}'

curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=ALERTS{alertname="APIInstanceDown",alertstate="firing"}'
```

Chạy trong **lab khi condition đang diễn ra**; nếu không, snapshots có thể empty. Query instant ở mốc hiện tại không tự khôi phục lịch sử pending đã qua.

### 11.5. Query lịch sử bằng `query_range`

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=ALERTS{alertname="APIInstanceDown"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:10:00Z' \
  --data-urlencode 'step=30s'
```

Prometheus evaluation step trong `query_range` là **thời điểm evaluate expression**, không phải nguồn raw rule execution history chính xác từng giây. Synthetic `ALERTS` được ghi theo rule evaluations và staleness; khi phân tích boundary, xem cả rule interval và raw series timestamps.

### 11.6. `ALERTS` không đồng nghĩa notifications

`ALERTS{alertstate="firing"}=1` chứng minh alert đang firing trong Prometheus (theo self metrics), **không chứng minh Alertmanager đã nhận hoặc gửi email**.

Tương tự, một notification Slack cũ vẫn tồn tại trên kênh sau khi `ALERTS` stale; điều đó không chứng minh Prometheus còn firing.

### 11.7. Xem danh sách rules và health

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'
```

API `/api/v1/rules` cho phép xem rule groups/alert rule state và evaluation health tùy version. Kiểm tra:

- Rule đã **load** từ đúng file/config chưa?
- Expression và `for` đúng giá trị đang chạy?
- Nhóm rule có `lastEvaluation`, `evaluationTime` và health phù hợp?
- Có evaluation error hay missed iterations không?

Không nhầm YAML ở Git với **cấu hình đã nạp thực tế** trong Prometheus.

### 11.8. Rule errors/missed evaluations

Các self metrics thường gồm:

```promql
prometheus_rule_evaluation_failures_total

prometheus_rule_group_iterations_missed_total

prometheus_rule_group_last_duration_seconds
```

Đọc labels thực của bản chạy; tên/khả dụng khác theo version. Nếu evaluation failures tăng, một alert không firing có thể do **rule evaluation không thành công**, không phải điều kiện đã an toàn.

### 11.9. Đối chiếu mốc `activeAt`

Một biên bản:

```text
first matching evaluation: 10:02
for: 3m
observed activeAt: 10:02
observed first firing: 10:05 (sau evaluation)
first nonmatching evaluation: 10:06
keep_firing_for: absent
observed active alert removed: around 10:06
```

Nếu khác, kiểm tra evaluation interval, scrape timestamps, rule expression result, rule reload/restart, labels và actual server clock. Đừng sửa `for` trước khi xác định **tick đầu tiên condition thực sự match**.

### 11.10. Đọc Prometheus Alert UI khi đang pending

Đi tới **Status → Rules/Alerts** tùy phiên bản UI và chọn rule; trạng thái pending/firing và current value xuất hiện trên giao diện. Khi dùng ảnh chụp màn hình làm chứng cứ, kèm timestamp UTC, server identity/replica và labels — một ảnh không có mốc thời gian có thể không còn đại diện cho state hiện tại.

## 12. Phân biệt Alertmanager nhận alert với gửi notification

### 12.1. Tại sao phải test hai hệ thống?

Prometheus giải quyết câu hỏi **có vấn đề đang tồn tại đủ lâu không**. Alertmanager giải quyết câu hỏi **ai cần được thông báo, khi nào, với nhóm nào, có silence/inhibit/dedup hay không**.

Một alert firing ở Prometheus không đi thẳng tới Slack mà không qua cấu hình gửi alerts/Alertmanager routing/receiver.

### 12.2. Các tham số timeline của Alertmanager

| Tham số | Vai trò | Không nên nhầm với |
|---|---|---|
| `group_wait` | Chờ trước thông báo đầu của một alert group | `for` |
| `group_interval` | Khoảng chờ cho lần thông báo cập nhật khi nhóm thay đổi | Rule evaluation interval |
| `repeat_interval` | Khi nào nhắc lại alert vẫn firing nếu không có thay đổi đáng kể | `keep_firing_for` |
| `send_resolved` | Có gửi notification khi giải quyết alert hay không | Prometheus rule tự resolved |
| `resolve_timeout` | Hỗ trợ expiry khi sender không truyền `EndsAt` | `keep_firing_for` hoặc retention |

Các durations được tính theo internal scheduler và có thể chịu HA/dedup/throttling; không hứa notification timestamp chính xác tới giây.

### 12.3. Ví dụ Alertmanager routing lab

```yaml
route:
  receiver: lab-webhook
  group_by: [alertname, team]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

receivers:
  - name: lab-webhook
    webhook_configs:
      - url: 'http://notification-sink.lab:5001/alerts'
        send_resolved: true
```

`notification-sink.lab` là **dịch vụ nhận HTTP nội bộ của lab, giả định đã được phép**; không dùng Slack/PagerDuty thật cho thử nghiệm. Cần xác minh Alertmanager version/config schema và liệu sink có logging với privacy controls.

### 12.4. Ví dụ timeline phát notification

```text
10:02 Prometheus alert pending
10:05 Prometheus alert firing
10:05 Alertmanager nhận một firing alert mới
10:05:30 Earliest likely group notification (group_wait=30s, nếu không bị mute)
10:06 Prometheus condition false, keep_firing_for=0
10:06+ Alertmanager có thể gửi resolved theo route/scheduler/receiver policy
```

Mốc 10:05:30 là **minh họa trong một lab với receiver khỏe và không có dedup/silence**, không phải SLA bắt buộc ở tất cả deployments.

### 12.5. Recovery trước `group_wait`

Nếu một alert firing tại 10:05 nhưng resolved tại 10:05:15 trong khi `group_wait=30s`, theo tài liệu Alertmanager có thể **không gửi firing notification nào**. Không thể đòi “mọi firing alert phải có email” khi routing cố ý trì hoãn để giảm nhiễu.

### 12.6. Silence, inhibition và mute time

Alertmanager có thể nhận alert trong state firing nhưng không gửi do:

- **Silence** phù hợp labels/time range.
- **Inhibition** bởi alert ưu tiên cao hơn (ví dụ cluster down ức chế pod down).
- **Mute/active time interval** trên route.
- Grouping/dedup theo notification log.

Test phải chụp trạng thái silence/inhibition và matchers; không sửa rule Prometheus khi chỉ receiver bị mute có chủ đích.

### 12.7. API v2 của Alertmanager

Một số endpoint:

```text
GET /api/v2/alerts
GET /api/v2/alerts/groups
POST /api/v2/alerts
```

Trong môi trường có quyền, GET dùng để quan sát alerts/groups. **Không POST synthetic alerts vào Alertmanager production** để kiểm thử notification — có thể gây page thật, phá dedup và lẫn dữ liệu sự cố. Nếu test POST API v2, dùng Alertmanager lab riêng.

### 12.8. `StartsAt`, `EndsAt`, `resolve_timeout`

Alertmanager APIv2 có `startsAt`/`endsAt`. Sender định kỳ cập nhật firing alerts; nếu không cung cấp `endsAt`, Alertmanager dùng `resolve_timeout` để suy expiry. Với Prometheus alerts có `EndsAt` và resolved updates, semantics không giống “đợi resolve_timeout kể từ lúc condition hết” một cách đơn giản.

Đừng chỉnh `resolve_timeout` để sửa `for` của Prometheus — chúng ở hai lớp khác nhau.

### 12.9. Tại sao gửi resolved có thể chậm?

Khi alert từ firing→inactive:

1. Prometheus cập nhật state sau evaluation.
2. Alert sender truyền trạng thái/`EndsAt` tới Alertmanager.
3. Alertmanager cập nhật group.
4. Receiver `send_resolved`/dedup/scheduler quyết định notification.

Nếu network/Alertmanager down, thời điểm notification có thể trễ; cần quan sát API và notification logs thay vì dựa vào một timestamp UI.

### 12.10. Kết quả ba tầng

Ghi riêng:

```text
PROMETHEUS_RULE_STATE = FIRING at 10:05
ALERTMANAGER_RECEIVED  = YES at 10:05:03
NOTIFICATION_DELIVERED = NO (silenced intentionally)
```

Trường hợp này **rule test có thể PASS**, integration transport PASS, notification suppressed **EXPECTED**. Không gọi toàn bộ pipeline “FAIL” khi policy chủ đích silence alert.

## 13. Kiểm thử resolution, notification và incident closing

### 13.1. “Hết điều kiện” có thể mang bốn ý khác nhau

1. Metric input đã trở về vùng an toàn (ví dụ `up=1`).
2. PromQL alert expression tại lần evaluation sau đã không còn vector element.
3. Prometheus alert instance đã inactive (hoặc hết grace).
4. Alertmanager và notification receiver đã cập nhật resolved.

Khi viết testcase, phải ghi **đang test mốc nào**. Tránh kết luận từ một dấu tick xanh chung.

### 13.2. Bảng mốc resolution

| Mốc | Dữ liệu cần thu | Điều gì xác nhận? |
|---|---|---|
| Application recovered | Health endpoint, traffic, logs | App thực sự phục hồi |
| Next successful scrape | `up=1`, sample timestamps | Prometheus đã thấy recovery |
| Rule next nonmatch | Instant query expression empty | Điều kiện rule hết |
| Alert inactive | `/api/v1/alerts` hoặc `ALERTS` stale | Prometheus không còn active alert |
| Alertmanager resolved | Alertmanager API/`EndsAt` | Alertmanager hiểu đã resolved |
| Resolved notification delivered | Receiver sink logs | On-call nhận được |

Không cần notification resolved nếu policy `send_resolved=false`, nhưng phải ghi NOT_APPLICABLE/EXPECTED_SUPPRESSED thay vì PASS giả.

### 13.3. Test một alert có `for` nhưng recovery trước firing

```text
t1 pending
t2 pending
t3 condition false (for=3m chưa đủ)
```

Expected:

- Prometheus alert inactive.
- Không có firing event cần gửi.
- Không bắt buộc có resolved notification vì alert chưa firing/được notify.

### 13.4. Test firing rồi recovery

```text
t1 pending
t4 firing
t5 condition false
keep_firing_for=0
```

Expected:

- Prometheus trở về inactive sau evaluation t5.
- Alertmanager có thể thấy resolved sau network/scheduler delay.
- Receiver có thể gửi resolved nếu policy cho phép và đã có prior notification.

### 13.5. Test firing với grace

```text
t1 pending
t4 firing
t5 first false
keep_firing_for=5m
```

Expected: Prometheus **tiếp tục firing** trong grace window, không resolved ngay tại t5. Test thêm một tick chắc chắn sau grace để xác nhận inactive.

### 13.6. Test flapping lặp

```text
bad (đủ for) → firing
good 1m → still firing (grace)
bad 1m → still firing
good > grace → resolved
```

Đo bao nhiêu firing/resolved notifications thực được gửi; khi grace giúp tránh flapping, số notification có thể ít hơn số lần condition biến động.

### 13.7. Khi Alertmanager không reachable

Prometheus firing nhưng Alertmanager down/network không thông: rule state vẫn firing; notify pipeline lỗi. Dùng `/api/v1/alertmanagers`, self metrics về alert sender và Alertmanager logs/health, không thay biểu thức `up==0` để cố gửi page.

### 13.8. Receiver test bằng sink có kiểm soát

Một sink giả chỉ cần ghi:

```text
received_at_utc
group_key
receiver_name
alert labels/fingerprint
notification status (firing/resolved)
StartsAt/EndsAt
HTTP response status
```

Không log credentials, PII, URL tokens hoặc toàn bộ nội dung nhạy cảm. Sink phải nằm trong mạng lab, có retention ngắn và không nối tới on-call production.

### 13.9. Không dùng “đã gửi HTTP 200” làm bằng chứng người nhận đã thấy

Webhook nhận HTTP 200 chứng minh **sink HTTP xử lý request theo giao thức**, nhưng người dùng Slack/Email/Pager vẫn có thể không thấy nếu downstream queue/channel lỗi. Test có yêu cầu end-user delivery phải có bằng chứng trên kênh nhận hoặc ack phù hợp, không chỉ server logs.

### 13.10. Resolution SLA bắt đầu tại mốc nào?

Tùy cam kết:

- **Detection recovery latency:** app recovered → Prometheus inactive.
- **Notification recovery latency:** app recovered → resolved notification delivered.
- **Incident close latency:** app recovered → on-call/automation acknowledge and close.

Không lấy thời gian Alertmanager receiver làm độ trễ scrape/rule nếu chưa tách các mốc trung gian.

## 14. Các tình huống làm test sai: missing data, flapping, restart và rule reload

### 14.1. Pending hết vì series biến mất

Một alert:

```promql
sum by (job) (
  rate(api_http_requests_total{code=~"5.."}[5m])
) > 10
```

đang pending. Nếu app mất toàn bộ metrics `api_http_requests_total`, expression có thể chuyển thành empty vector, và pending **bị reset**. Điều này không chứng minh error rate đã giảm.

Giải pháp thiết kế: test rule với **no data** và có alert telemetry completeness độc lập theo expected job/target inventory.

### 14.2. Missing denominator trong ratio

Trong một error ratio, nếu total requests Counter biến mất mà error Counter vẫn có data, phép chia có thể empty/Inf/NaN. Cần:

- Giữ join labels đúng.
- Có minimum traffic guard.
- Có no-data alert.
- Test khi numerator/denominator riêng lẻ missing.
- Không dùng constant 0 như một bằng chứng “100% hệ thống khỏe”.

### 14.3. Flapping quanh threshold

Rule:

```yaml
- alert: APIHighLatency
  expr: job:api_latency_p95:seconds > 0.5
  for: 5m
```

Input đánh giá 1m:

```text
p95: 0.49 0.51 0.53 0.48 0.56 0.57 0.49 ...
```

Condition true không liên tục 5m nên alert có thể **luôn pending rồi reset**, không firing. Đây có thể là **đúng** nếu chính sách yêu cầu sustained breach.

Nếu muốn cảnh báo nhanh hơn, có thể chỉnh `for`/threshold hoặc query smoothing/rolling-window theo SLO, nhưng phải viết test để tránh nhiều false positives.

### 14.4. Label churn làm pending không bao giờ đủ lâu

Một rule:

```yaml
- alert: LatencyHigh
  expr: job:latency_p95:seconds > 0.5
  for: 10m
  labels:
    current_value: '{{ $value }}'
```

Nếu `$value` thay đổi liên tục, alert label set đổi từng evaluation → instance identity mới liên tục. Prometheus có thể không đạt `for=10m` dù p95 luôn cao. Đưa current value sang `annotations`.

### 14.5. Alert restart có thể mất hoặc khôi phục state

Prometheus lưu dữ liệu rule evaluation/`ALERTS` và có cơ chế phục hồi alert state trong điều kiện/phiên bản cấu hình cho phép. Nhưng **không nên cam kết** `for` giữ nguyên qua mọi restart/reload, nhất là khi source labels, rule name, expression, external labels hoặc TSDB data thay đổi.

Test kế hoạch rolling restart trong staging:

1. Cho alert pending.
2. Restart một replica theo quy trình.
3. Đọc lại `activeAt` và state sau recovery.
4. Kiểm tra firing threshold không bất ngờ.
5. So HA replica còn sống và Alertmanager dedup.

### 14.6. Rule group reload với lỗi cú pháp

Nếu YAML rule không hợp lệ, Prometheus có thể **không áp dụng** cập nhật; cấu hình cũ vẫn có thể chạy (tùy reload path). Vì vậy một lần `POST /-/reload` thành công ở network level chưa đủ để khẳng định rule mới đã active.

Cần:

```bash
promtool check rules rules.yml
```

và xác minh effective rules via API/Status, logs và rule manager metrics. Chỉ gọi `POST /-/reload` ở môi trường được ủy quyền và khi server có bật lifecycle endpoint.

### 14.7. Rule group limit

Rule group có thể cấu hình giới hạn số alerts/series output. Theo tài liệu rules, khi vượt limit, evaluation có thể bị đánh lỗi và active/pending alert states bị clear cho rule đó. Đây **không phải** recovery của application.

Test một situation với cardinality vượt budget trong staging có kiểm soát; không tạo unbounded alerts trên production. Theo dõi rule evaluation errors và labels bị loại.

### 14.8. Query errors/timeout

Nếu PromQL quá nặng, query timeout hoặc gặp error, alert không necessarily nhận condition false theo một tick evaluation thành công. Khi test resilience, ghi:

```text
rule lastEvaluation
rule health / lastError
evaluation duration
missed iterations
ALERTS transitions
Prometheus logs
```

Không báo “resolved” từ việc không có API data trong một cửa sổ mà rule evaluation thực tế đang fail.

### 14.9. Alertmanager route label changes

Đổi `team=platform` → `team=backend` có thể khiến:

- Prometheus coi đây là label identity khác.
- Alertmanager route sang receiver khác.
- Notification group key khác.
- Dedup history trước đó không áp dụng như bạn dự kiến.

Vì vậy cần test cả rule labels và Alertmanager routing/receiver config.

### 14.10. Không suy “giá trị trong Grafana thấp” = expression false

Grafana có thể dùng downsampling, min step, queries với offset hoặc datasource/tenant khác. Rule manager evaluate **expression đúng trên Prometheus instance configured với rule**, thường tại timestamp không trùng Grafana graph points. Khi tranh luận condition đã hết chưa, query trực tiếp rule expression ở **đúng Prometheus** tại time tương ứng.

### 14.11. Native histogram và loại mẫu PromQL

Nếu threshold dựa trên p95, migration classic `_bucket` sang native histogram có thể làm query cũ empty; pending reset và alert không firing. Test naming/metric type/schema migration:

```promql
# Classic histogram:
histogram_quantile(0.95,
  sum by (job, le) (rate(http_request_duration_seconds_bucket[5m])))

# Native histogram:
histogram_quantile(0.95,
  sum by (job) (rate(http_request_duration_seconds[5m])))
```

Hai expressions không nên chạy chồng trong production mà không có kế hoạch migration. Alert rule test nên bao phủ data type được dùng thực tế.

### 14.12. NaN và thiếu samples trong tỉ lệ

Đặt một scenario denominator 0 và một scenario denominator missing. Kiểm tra actual expression output bằng `promql_expr_test` rồi mới xem alert state. Không gán hai tình huống cùng expected 0 khi PromQL có thể trả empty hoặc giá trị đặc biệt.

## 15. CI: lint, unit tests, regression và policy review

### 15.1. Bốn tầng kiểm thử

| Tầng | Phép kiểm | Công cụ |
|---|---|---|
| Syntax | Rule YAML/PromQL parse hợp lệ? | `promtool check rules` |
| Semantics | Expression khớp/không khớp ở các dữ liệu mẫu? | `promql_expr_test` |
| State | Alert **firing** đúng evaluation time/labels/annotations? | `alert_rule_test` |
| Integration | Pending/firing runtime và Alertmanager delivery/resolution đúng? | Lab Prometheus + API + Alertmanager sink |

Không gộp bốn tầng thành một trạng thái “test passed” khi mới chạy syntax lint.

### 15.2. Thứ tự trong CI

```text
Review changed alert rules
   ↓
promtool check rules
   ↓
promtool test rules
   ↓
Review test cases & expected labels
   ↓
Optional sandbox runtime state tests
   ↓
Alertmanager route/receiver integration tests
   ↓
Canary deployment
   ↓
Production monitored rollout
```

Mỗi bước có owner và bằng chứng pass/fail. CI không nên có credential cho Alertmanager production khi chỉ cần unit test.

### 15.3. Ví dụ command-line CI jobs

```bash
promtool check rules ./alerts/api.yml
promtool test rules ./tests/api-tests.yml
```

Đường dẫn chỉ là ví dụ trong pipeline của người học; ở task biên soạn này không tạo những file test. Trong CI thực, dùng exit code: nonzero → fail build/PR.

### 15.4. Kiểm tra test file được tham chiếu

`rule_files` trong test YAML phải trỏ tới file rule hiện hữu, đường dẫn tương đối được resolve theo vị trí/cách chạy được promtool xác định. Nếu đổi folder/file name, test có thể fail vì **không tìm thấy file**, không phải lỗi business semantics.

### 15.5. Test matrix khi sửa một rule

Mỗi PR sửa `expr`, `for`, `keep_firing_for` hoặc labels phải có ít nhất:

- Input healthy.
- First matching tick.
- One tick before firing.
- Exact firing tick.
- Recovery before firing.
- Recovery after firing.
- Failure again after recovery.
- Missing/stale input.
- Multi-instance label sets.
- Alert annotations/routing labels.
- Alertmanager route effect nếu labels hoặc severity thay đổi.

### 15.6. Chạy test với version đúng

Không dùng một `promtool` rất mới test YAML cho Prometheus runtime rất cũ rồi mặc định mọi syntax/behavior được hỗ trợ. Pin tương thích version trong CI; ghi:

```text
prometheus version
promtool version
alertmanager version
unit test fixture version
rule file commit SHA
```

### 15.7. JUnit report

`promtool test` CLI mới hỗ trợ `--junit` để xuất JUnit XML cho CI; kiểm tra cách đặt flag theo `promtool help test rules` bản đang chạy. Đây là **báo cáo test automation**, không thay thế runtime observation pending.

### 15.8. Fuzzy compare phải được review

Nếu một test floating point thay `fuzzy_compare` từ false sang true, reviewer cần biết lý do. Nó chỉ cho phép sai số rất nhỏ, không hợp thức hóa lỗi ngưỡng từ 5% thành 50% hoặc thay labels.

### 15.9. Test labels như API contract

Một rule có `team` và `severity` được Alertmanager dùng để route; thay các giá trị này là thay đổi behavior quan trọng ngang ngửa `expr`. Có expected labels/annotations sẽ giúp phát hiện thay đổi ngoài ý muốn.

### 15.10. Tránh test “ever firing” không có negative cases

Một bài chỉ assert firing ở t20m không biết rule đã firing sớm hơn yêu cầu ở t2m hay không. Luôn test **trước firing** để bắt lỗi thiếu `for`.

### 15.11. Không dùng CI để gây sự cố production

Không chạy `kubectl scale deployment --replicas=0` trên namespace production, không bật route nhận page thật hay POST synthetic alerts vào Alertmanager đang dùng. Unit test dữ liệu giả trong CI và runtime canary trong lab đạt mục tiêu mà ít rủi ro hơn.

### 15.12. Test notification không nhất thiết bắt đầu bằng POST API trực tiếp

POST vào Alertmanager APIv2 kiểm tra **Alertmanager routing/receiver** với payload giả, nhưng **bỏ qua** Prometheus `for`/`keep_firing_for` và input expression. End-to-end test cần đi từ metrics/Prometheus rule state tới Alertmanager. Đừng lấy một test POST thành công để khẳng định rule evaluation đúng.

### 15.13. Tổ chức fixtures dễ review

Tên tests nên nêu rõ chủ đích:

```text
api-down-pending-until-for
api-down-recovers-before-for
api-down-fires-after-for
api-down-stays-firing-during-grace
api-down-resolves-after-grace
api-down-missing-target
api-down-two-instances
api-down-label-identity-regression
```

Đưa mốc UTC/ticks trực tiếp vào comment và expected table; tránh test dài một hàng numbers không giải thích.

### 15.14. Kiểm thử monitoring của chính rule evaluation

Trong production, giám sát:

```promql
rate(prometheus_rule_evaluation_failures_total[5m])

rate(prometheus_rule_group_iterations_missed_total[5m])
```

Các counters/labels thay đổi theo version. Một rule có test fixture pass nhưng runtime group evaluation fail là **hai vấn đề khác nhau**; cần monitor rule engine health.

## 16. Ma trận test chuẩn từ input đến resolved

### 16.1. Mỗi test phải có expected trạng thái, không chỉ query

Đề xuất format:

```text
Test ID | Input pattern | First matching eval | For | Keep firing |
Expected pending intervals | Expected firing timestamp |
Expected inactive timestamp | Expected Alertmanager receipt |
Expected notification/suppression | Actual evidence | Result
```

Khi không kiểm thử Alertmanager, đánh dấu **NOT_RUN/NOT_APPLICABLE**, không ghi PASS.

### 16.2. Bảng golden scenarios

Với interval rule = 1m, `for:3m`, `keep_firing_for:0`:

| ID | Input | First match | Kết quả dự kiến |
|---|---|---|---|
| A01 | `up=1` suốt | Không | Inactive, không firing |
| A02 | `up=0` từ t2 đến t4, t5=1 | t2 | Pending t2–t4, inactive t5, **không firing** |
| A03 | `up=0` từ t2 đến t5 | t2 | Pending t2–t4, firing t5 |
| A04 | `up=0` t2–t5, t6=1 | t2 | Firing t5, inactive t6 |
| A05 | A04 rồi `up=0` t8–t11 | t2 rồi t8 | Firing t5, inactive t6, pending t8–t10, firing t11 |
| A06 | Hai instances, B lỗi t4 | A t2, B t4 | Firing A t5, B t7 |
| A07 | Series `up` stale t3 | t2 | Pending có thể reset khi expression empty |
| A08 | `for:0` và match t2 | t2 | Firing tại tick t2 |
| A09 | Template label thay từng tick | t2 liên tục nhưng identity đổi | Pending có thể reset |
| A10 | Rule evaluation timeout/missed | Không ổn định | Không kết luận state từ input snapshots đơn thuần |

### 16.3. Golden cases cho `keep_firing_for`

Với `for:2m`, `keep_firing_for:3m`:

| ID | Input | Expected |
|---|---|---|
| G01 | True t1–t3, false t4–t5 | Firing t3–t5 |
| G02 | True t1–t3, false kéo dài qua t8 | Đã inactive ở t8 |
| G03 | True t1, false t2 trước firing | Không giữ pending, inactive t2 |
| G04 | True t1–t3, false t4–t5, true t6 | Firing liên tục |
| G05 | Sau khi inactive, true lần nữa | Pending mới, theo `for` mới |

### 16.4. Golden cases cho Alertmanager

| ID | Prometheus rule state | Policy | Expected notification |
|---|---|---|---|
| N01 | Firing kéo dài | No silence, sink up, group_wait elapsed | Có firing notification |
| N02 | Firing rồi resolved trước group_wait | Wait dài hơn thời gian firing | Có thể không có firing notification |
| N03 | Firing | Silence matching | Suppressed, có thể vẫn thấy alert trên API |
| N04 | Firing | Inhibited by cluster-down | Suppressed theo inhibition |
| N05 | Firing kéo dài không đổi | Repeat interval chưa tới | Không lặp thông báo sớm |
| N06 | Resolved | `send_resolved: true`, đủ điều kiện | Resolved notification có thể được gửi |
| N07 | Resolved | `send_resolved: false` | Không kỳ vọng resolved notification |
| N08 | Firing | Alertmanager unreachable | Prometheus firing, notification transport fail |

### 16.5. Chọn timestamp assertions đúng

Không test duy nhất `eval_time=5m` khi `for:3m`. Thêm:

```text
t=2m: first match
t=4m: just before firing
t=5m: firing
t=6m: recovered
```

Đối với exact boundary với `keep_firing_for`, đưa cả **một tick trước boundary, boundary và một tick sau** trong suite đã được chạy với đúng version nếu team cần bảo đảm SLA tới tick. Các ví dụ minh họa dùng mốc an toàn để không khẳng định implementation-specific edge.

### 16.6. Exact labels assertions

Mỗi expected firing alert nên có:

```yaml
exp_labels:
  job: api
  instance: api-a:8080
  severity: page
  team: platform
```

Không chỉ kiểm tra `alertname`: severity/team labels quyết định notification routing, và instance label phân biệt các sự cố.

### 16.7. Test mọi trạng thái missing separately

- `metric==0`: value 0 có mặt.
- `metric=1`: value 1 có mặt.
- Missing raw sample `_`: lookback có thể giữ sample cũ.
- Stale marker: instant selector không dùng sample cũ.
- Discovered target scrape failure: `up=0`.
- Target removed from discovery: `up` có thể biến mất.
- Rule execution error: không có một successful evaluation có thể kết luận expression false.

### 16.8. Test rollback và configuration drift

Khi rule thay đổi `for`/`keep_firing_for`/labels:

1. Giữ baseline expected ở commit cũ.
2. Chạy tests trên commit mới.
3. So group/rule config đã load runtime sau deploy.
4. So alert routing labels và alert delivery policies.
5. Theo dõi một canary incident rồi mới triển khai diện rộng.

### 16.9. Test nào có thể làm offline, test nào bắt buộc runtime?

| Định dạng | Offline `promtool` | Runtime |
|---|---|---|
| YAML syntax và PromQL parsing | Có | Không bắt buộc |
| Firing state tại tick với giả lập | Có | Chỉ cần nếu yêu cầu integration |
| Pending state lộ trong API | Không trực tiếp bằng `alert_rule_test` | Cần |
| No-data/stale PromQL semantics | Có, theo fixture | Cần nếu xác nhận scrape integration |
| Alertmanager group_wait/silence | Không | Cần Alertmanager lab |
| Notification receiver delivery | Không | Cần sink/kênh nhận test |
| Production on-call escalation | Không nên thử bằng synthetic production incident | Diễn tập theo quy trình được phê duyệt |

### 16.10. Định nghĩa PASS không mơ hồ

```text
RULE_SYNTAX: PASS
PROMQL_CONDITION: PASS
PROMTOOL_FIRING_TIMELINE: PASS
PROMETHEUS_PENDING_RUNTIME: PASS
PROMETHEUS_FIRING_RUNTIME: PASS
PROMETHEUS_RESOLVED_RUNTIME: PASS
ALERTMANAGER_ROUTING: PASS
NOTIFICATION_DELIVERY: NOT_RUN
OVERALL: PARTIAL_ACCEPTANCE
```

Không đánh dấu overall PASS khi mục tiêu “notification tới người nhận” chưa được chạy.

## 17. Lab end-to-end an toàn: pending → firing → recovered

> **Chỉ chạy trong lab hoặc staging có quyền, với người nhận notification là một sink test nội bộ**. Không dùng production PagerDuty/Slack, không vô hiệu NetworkPolicy, không bật admin API không cần thiết, không scale workload thật về 0. Các đường dẫn/tên container/host trong bài là placeholders; **không có lệnh nào ở đây được khẳng định đã thực thi**.

### 17.1. Kiến trúc lab

```mermaid
flowchart LR
  M["Mock exporter: up via scrape"] --> P["Prometheus lab"]
  P --> A["Alerts UI / API"]
  P --> T["ALERTS time series"]
  P --> AM["Alertmanager lab"]
  AM --> S["HTTP notification sink"]
  A --> R["Biên bản test"]
  T --> R
  S --> R
```

Với `up==0`, cần làm target mock exporter **không reachable** nhưng vẫn nằm trong target discovery. Mất target khỏi discovery có thể khiến `up` biến mất thay vì trở thành 0; do đó lab phải kiểm soát topology và tự quan sát `up` trước khi diễn giải alerts.

### 17.2. Chuẩn bị

1. Một Prometheus server lab với `--version` biết rõ.
2. Một HTTP metrics target test cho `job="api"`, có thể bật/tắt **trong lab**.
3. Một file alert rule `for:3m`, evaluation interval 1m.
4. Một Alertmanager lab route tới webhook sink nội bộ, có `send_resolved: true`.
5. Đồng hồ UTC thống nhất, quyền GET Prometheus/Alertmanager APIs.
6. Không có silence/inhibition cũ gây nhiễu, hoặc ghi chúng là expected test settings.

### 17.3. Manifest cấu hình Prometheus mẫu

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

rule_files:
  - /etc/prometheus/rules/api-health.yml

scrape_configs:
  - job_name: api
    static_configs:
      - targets:
          - 'api-mock.lab:9200'
```

Ở lab thật, cấu hình Alertmanager target trong `alerting.alertmanagers` theo network/address của Alertmanager; đoạn trên **chỉ minh họa scrape/rules**, chưa phải cấu hình push alerts hoàn chỉnh.

### 17.4. Rule file lab

```yaml
groups:
  - name: api-health
    interval: 1m
    rules:
      - alert: APIInstanceDown
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: warning
          team: lab
        annotations:
          summary: 'Lab API target {{ $labels.instance }} is down'
```

Giữ labels ổn định; không đưa `$value` vào labels.

### 17.5. Kiểm tra rules trước deploy

```bash
promtool check rules api-health.yml
promtool check config prometheus.yml
```

Chạy trong thư mục có file cấu hình lab tương ứng. Cấu hình có thể hợp lệ mà target chưa tồn tại; vẫn phải kiểm tra Targets UI/`up` runtime.

### 17.6. Xác nhận Prometheus target healthy ban đầu

```bash
curl -G 'http://prometheus.lab:9090/api/v1/query' \
  --data-urlencode 'query=up{job="api"}'
```

Expected:

```text
up{job="api",instance="api-mock.lab:9200"} = 1
```

Kiểm tra `/api/v1/targets` để xác nhận target đang discovered; nếu label `instance` khác do relabeling, cập nhật expected test labels theo thực tế.

### 17.7. Xác nhận rule loaded

```bash
curl -fsS 'http://prometheus.lab:9090/api/v1/rules?type=alert'
```

Xác minh `alertname`, `expr`, `for`, labels, rule group interval và health. Nếu rule không loaded, không đi tiếp tạo failure rồi suy nó không firing.

### 17.8. Chọn failure injection có kiểm soát

Mock target được thiết kế để **ngừng trả HTTP trong lab** nhưng vẫn được Prometheus discovered. Có thể cho exporter test dừng listener tạm thời theo phương thức được nhóm platform cấp quyền, nhưng **không** dùng thao tác tương tự với production workload.

Sau injection, trước tiên phải quan sát:

```promql
up{job="api"} == 0
```

nó **thực sự trả vector element**. Nếu target biến mất khỏi discovery và `up` không có, lab không đang test đúng `APIInstanceDown` condition như dự định.

### 17.9. Ghi t_first_match

Kiểm tra Prometheus Alerts UI/API sau mỗi evaluation tick:

```bash
curl -fsS 'http://prometheus.lab:9090/api/v1/alerts'
```

Lưu `activeAt` và state pending; đây là mốc từ Prometheus **sau rule evaluation**. Không lấy giờ ngừng mock exporter bằng công tắc làm mốc pending nếu scrape/rule chưa thấy sự cố.

### 17.10. Theo dõi pending 3 phút

Trong từng rule evaluation:

```promql
ALERTS{alertname="APIInstanceDown",alertstate="pending"}
```

Expected trong đợt này: value 1, alert instance labels giống nhau, không có firing series của cùng identity **trước đủ `for`**.

### 17.11. Kiểm tra firing đúng mốc

Sau ít nhất 3 phút tính từ `activeAt` và condition còn match ở các evaluations:

```promql
ALERTS{alertname="APIInstanceDown",alertstate="firing"}
```

Kiểm tra API state `firing` và `activeAt`; ghi actual first observed firing timestamp. Đừng yêu cầu alert chuyển firing ở đúng giây inject failure nếu rule evaluation interval 1 phút.

### 17.12. Alertmanager nhận alert

Nếu Alertmanager route lab đã cấu hình, dùng:

```text
GET http://alertmanager.lab:9093/api/v2/alerts
GET http://alertmanager.lab:9093/api/v2/alerts/groups
```

Kiểm tra `alertname`/labels/severity/team, startsAt/endsAt, inhibition/silence flags và group. Tránh POST synthetic alerts vào server production.

### 17.13. Receiver notification

Sink nhận:

```text
status=firing
alertname=APIInstanceDown
team=lab
received_at_utc=...
StartsAt/EndsAt=...
```

Nếu sink không nhận trong khoảng mong đợi, kiểm tra group_wait/route/receiver auth/network và Alertmanager logs, không sửa `for` khi Prometheus đã firing.

### 17.14. Recovery sau firing

Khôi phục mock exporter trong lab, xác minh `up=1` được scrape rồi rule expression:

```promql
up{job="api"} == 0
```

trả empty. Với `keep_firing_for` không khai, alert về inactive ở evaluation không còn match. `ALERTS{alertstate="firing"}` trở stale/không có element; Alertmanager nhận resolved theo sender/transport schedule.

### 17.15. Kiểm tra resolved notification

Nếu `send_resolved: true` và alert đã được gửi firing trước đó, sink có thể nhận resolved notification. Ghi thời gian/nguyên nhân nếu không nhận; kiểm tra Alertmanager grouping/dedup/routing trước khi báo lỗi app.

### 17.16. Recovery **trước** firing trong lần thử thứ hai

Lặp lại trong lab:

1. Bắt đầu từ `up=1`.
2. Ngắt mock target để `up=0`.
3. Ghi pending `activeAt`.
4. Khôi phục trước khi đủ 3m.
5. Kiểm tra Prometheus không có firing alert.
6. Kiểm tra sink không phát page ngoài policy.

Đây là test quan trọng để xác nhận `for` thật sự lọc sự cố ngắn.

### 17.17. Test grace nếu cần

Trong lab khác (hoặc thay rule qua deploy review), bật `keep_firing_for: 5m` và `for:3m`. Cho rule firing, khôi phục mock target ngắn, xác minh còn firing; sau thời gian false dài hơn grace, xác minh inactive. Không “nhảy tới mốc cuối” mà bỏ qua state snapshots khi yêu cầu chứng minh pending/firing.

### 17.18. Test no-data riêng

Thay vì stop listener mà vẫn discovered, hãy tạo một tình huống lab làm **up series stale/absent** (ví dụ thay đổi target discovery trong namespace lab), rồi:

- Xem `up==0` có còn element hay không.
- Xem `absent_over_time(up{job="api"}[...])` theo cửa sổ.
- Xác nhận rule `APIInstanceDown` có thể không firing khi target biến mất.
- Ghi yêu cầu alert discovery/expected target inventory riêng.

Đừng dùng một cách injection cho cả scrape failure và discovery disappearance.

### 17.19. Biên bản kết quả

| Mốc | UTC kỳ vọng | UTC thực | Bằng chứng |
|---|---|---|---|
| Mock down | (Ghi) | | Mock logs |
| Scrape thấy `up=0` | | | `/api/v1/targets`/PromQL |
| First rule match | | | PromQL at eval |
| Pending `activeAt` | | | `/api/v1/alerts` |
| Firing | `activeAt + 3m` theo tick | | API/`ALERTS` |
| Alertmanager receives | Sau firing | | APIv2/groups |
| Sink firing notification | Sau grouping/delivery | | Sink logs |
| Mock recovered | | | Mock health |
| Scrape thấy `up=1` | | | PromQL |
| Rule inactive | Next nonmatch tick nếu no grace | | API/`ALERTS` |
| Alertmanager resolved | Sau state propagation | | APIv2 |
| Sink resolved notification | Nếu policy cho phép | | Sink logs |

### 17.20. Điều kiện lab đạt

Người học phải giải thích được vì sao:

- Timestamp failure injection khác `activeAt`.
- `for` được tính theo matching evaluations, không theo số scrapes.
- Một test `exp_alerts=[]` không chứng minh pending.
- Rule firing không bảo đảm notification đã gửi.
- False condition trước firing reset pending.
- False condition sau firing sẽ resolve trừ khi có `keep_firing_for`.
- Mất target discovery không giống scrape failure với `up=0`.
- Lab không tạo sự cố production hoặc gửi notification thật.

## 18. Troubleshooting: alert không đi qua các mốc như dự kiến

### 18.1. Bảng tra nhanh

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm chứng |
|---|---|---|
| Rule file hợp lệ nhưng không thấy alert | Rule chưa load/Prometheus khác instance | `/api/v1/rules?type=alert`, effective config |
| Expression trong Grafana true nhưng rule inactive | Khác datasource/timestamp/evaluation; matcher khác | Query expression trực tiếp trên rule server |
| `up=0` nhưng không pending | Rule chưa evaluate; labels không match | `/api/v1/alerts`, rule health/interval |
| Pending không đủ `for` | Condition chập chờn/empty/stale; label churn | `ALERTS`, raw series, `activeAt` |
| Alert pending đủ thời gian nhưng không firing | Rule eval missed/errors; `activeAt` reset | Rule group metrics, API |
| Alert firing sớm hơn mong đợi | `for` không set hoặc rule loaded khác | Effective rule YAML/API |
| Alert firing khi metric value=0 mà tưởng false | `bool` trả vector element 0 | Inspect actual PromQL vector |
| Target mất khỏi discovery nhưng `up==0` không firing | `up` biến mất thay vì 0 | Targets inventory, stale/no-data tests |
| Alert firing sau khi `up=1` | `keep_firing_for` hoặc query lookback/lag | Rule config, `activeAt`, expression |
| Alert resolved chậm | Grace period, evaluation cadence, Alertmanager delays | So Prometheus vs Alertmanager timestamps |
| Prometheus firing nhưng webhook không nhận | group_wait, silence/inhibit, routing, transport fail | Alertmanager APIv2/receiver logs |
| Webhook nhận firing nhưng không thấy resolved | `send_resolved=false`, group/dedup or sender issue | Receiver config, Alertmanager groups |
| Hai HA replicas gửi 2 notifications | Alert labels khác/Alertmanager HA dedup | Compare labels/fingerprints/external labels |
| Alert “đổi instance” mỗi phút | Dynamic label templates, unstable labels | Compare label set snapshots |
| Alert storm khi threshold breach | Per-user/path labels, missing aggregation | PromQL grouping, label cardinality |
| `promtool` test PASS nhưng production wrong | Different Prometheus version, data/missed eval, routing | Version/config/integration tests |
| Unit test `exp_alerts=[]` PASS mà pending không có | Unit test chỉ kiểm tra firing | Runtime `ALERTS`/`/api/v1/alerts` |
| Rule state API biến mất | Process down, auth, wrong server/tenant | External health/logs/targets |

### 18.2. Runbook A — không pending dù condition “đang đúng”

1. Kiểm tra rule đã load trên đúng Prometheus process.
2. Kiểm tra `expr` thực bằng `/api/v1/query` tại timestamp tương ứng, không chỉ Grafana panel.
3. Xác định output vector có element với **labels đúng**.
4. Nếu không, xem stale/missing samples, `bool` semantics, aggregation, regex và lookback.
5. Xem rule last evaluation/health/error, `evaluation_interval` và query offset.
6. Chỉ sau đó sửa query/labels và thêm regression test.

### 18.3. Runbook B — pending reset liên tục

1. Chụp `activeAt` mỗi evaluation.
2. Xem `ALERTS{alertstate="pending"}` bị stale theo chu kỳ không.
3. So raw source labels; có value động như `route=/order/12345` hoặc `current_value` không?
4. Kiểm tra expression có empty tại một số ticks (missing rate samples)?
5. Kiểm tra scrape interval vs range window, staleness, false/recovery giữa ticks.
6. Sửa nguồn sự cố: labels ổn định, query đủ dữ liệu, hoặc `for`/threshold phù hợp SLO.

### 18.4. Runbook C — firing nhưng không có notification

1. Chụp firing state ở Prometheus, `activeAt` và labels.
2. Xem `/api/v1/alertmanagers` có active Alertmanager endpoint không.
3. Xem Alertmanager APIv2 có alert và group không.
4. Kiểm tra routing `matchers`, receiver, `group_wait`.
5. Kiểm tra silences, inhibitions, mute time intervals.
6. Xem notification logs/failed attempts, network/TLS/auth.
7. Khi group_wait chưa hết, không coi là lỗi; khi receiver hỏng, sửa delivery path, không giảm `for`.

### 18.5. Runbook D — condition đã hết nhưng firing còn tồn tại

1. Xác nhận source mới nhất thực đã hồi phục; không chỉ Grafana downsampling.
2. Query rule expression trực tiếp; có còn element không?
3. Nếu vẫn match, vấn đề nằm ở PromQL/underlying measurements.
4. Nếu không match, kiểm tra `keep_firing_for` và last-met timestamp.
5. Xem rule evaluation cadence/health.
6. Nếu Prometheus inactive mà Alertmanager còn firing, kiểm tra sender/`EndsAt`/network/Alertmanager instance.

### 18.6. Runbook E — thông báo resolved không đến

1. Prometheus alert thật sự đã inactive chưa?
2. Alertmanager API đã cập nhật resolved chưa?
3. Receiver `send_resolved` bật không?
4. Firing notification đã từng được gửi trước group_wait hay bị suppress?
5. Group scheduler/dedup có giữ/trì hoãn không?
6. Receiver logs/notifications có fail không?

Không ép mọi alert đã pending rồi hết condition phải sinh một thông báo resolved.

### 18.7. Runbook F — test đúng một replica nhưng HA báo hai alerts

So tất cả labels từ hai Prometheus replicas, nhất là `external_labels`/`replica`/`cluster`. Alertmanager dedup xác định identity theo final labels; nếu khác thì có thể coi là hai alerts. Sửa theo HA routing design, **không** xóa nhãn `instance` của application khiến hai sự cố khác nhau bị nhập chung.

### 18.8. Runbook G — group wait che alert ngắn

Nếu alert đã firing nhưng resolved trước `group_wait`, Alertmanager có thể không gửi notification. Đây là một feature để chống nhiễu. Muốn page nhanh hơn, review `group_wait` theo severity/route và test impact; không thay đổi rule logic với giả định sẽ sửa scheduler delay.

### 18.9. Runbook H — simulation thiếu data

Trong promtool, input:

```text
1 0 0 _ stale 0 0
```

không tự bảo đảm trạng thái vì lookback/stale semantics. Dùng `promql_expr_test` ở mỗi mốc quan trọng, rồi test firing; nếu cần chứng minh pending, dựng runtime lab và query `/api/v1/alerts`.

### 18.10. Runbook I — rule evaluation failed

Nếu alert không firing kèm `prometheus_rule_evaluation_failures_total` tăng:

- Lỗi syntax/runtime query, too many samples hoặc timeout?
- Group evaluation duration lớn hơn interval, missed iterations?
- Retention/no data/label matcher?
- Recording rule dependency chưa được evaluate?

Đừng interpret empty alert result như recovery khi engine đang fail.

### 18.11. Runbook J — alert chưa recovery sau deploy

Nếu application đã rollout phiên bản mới, metric name/labels có thể đổi. Query cũ có thể stale; alert có `keep_firing_for` nên còn firing. Cần xác minh **telemetry contract** của bản deploy, không dùng `or vector(0)` để che missing data, không tắt alert thô bạo khi chưa hiểu tác động.

### 18.12. Runbook K — một alert bị silence trong lab

Nếu test expected receiver có notification mà Alertmanager đang có silence matching `alertname`/`team`, kết quả sẽ suppressed. Chụp silences/inhibitions trước test, hoặc ghi expected suppression trong test case. Không xóa silence production để test.

### 18.13. Biên bản incident

```text
INCIDENT_ID:
PROMETHEUS_INSTANCE / VERSION:
RULE_GROUP / ALERTNAME / LABEL_SET:
SCRAPE_INTERVAL / EVALUATION_INTERVAL:
FOR / KEEP_FIRING_FOR / QUERY_OFFSET:
FIRST_BAD_SOURCE_TIMESTAMP:
FIRST_MATCH_EVALUATION:
PROMETHEUS_ACTIVE_AT / PENDING / FIRING:
FIRST_FALSE_EVALUATION / INACTIVE:
ALERTMANAGER_RECEIVED / GROUP / ROUTE:
SILENCE / INHIBITION / GROUP_WAIT:
NOTIFICATION_DELIVERED / RESOLVED:
DATA_MISSING / QUERY_ERROR / RESTART:
ROOT_CAUSE / MITIGATION / REGRESSION_TEST:
```

Lưu thông tin UTC và các labels cần chẩn đoán; không lưu token/PII vào ticket.

## 19. Hai mươi bài tập có lời giải

**Quy ước chung:** Các mốc `t0,t1,...` là **lần đánh giá rule cách đều 1 phút** với dữ liệu nguồn được biết trước, trừ khi nêu khác. “Condition true” nghĩa là **expression trả matching vector element**; “condition false” nghĩa là không có element đó. Các thông báo Alertmanager **không** được suy tự động từ trạng thái rule. Nếu không nêu `keep_firing_for`, mặc định 0.

### 19.1. Bài 1 — tính mốc firing đầu

Rule:

```yaml
- alert: ServiceDown
  expr: up{job="payments"} == 0
  for: 4m
```

Condition lần đầu match tại evaluation 10:03:00, tiếp tục match mỗi phút. Mốc firing sớm nhất?

**Lời giải:** **10:07:00** (10:03+4m) nếu tất cả các evaluations đều match và không có restart/rule error; 10:03–10:06 pending. Không tính 10:03 là “đã được một phút”.

### 19.2. Bài 2 — hồi phục ngay trước firing

`for=4m`, matching từ t2 tới t5; tại t6 condition false. Rule có từng firing không?

**Lời giải:** **không**. Từ t2 tới t5 mới 3m elapsed; t6 false reset pending. `alert_rule_test` với expected firing list rỗng tại t5/t6 nên PASS, nhưng muốn chứng minh pending t2–t5 cần runtime/API evidence.

### 19.3. Bài 3 — không có `for`

Một rule:

```yaml
- alert: CriticalDown
  expr: up{job="payments"} == 0
```

Đánh giá đầu tiên match ở t2. Khi nào firing?

**Lời giải:** **ngay tại t2** vì không có `for` (tương đương duration 0). Alertmanager vẫn có thể chờ `group_wait` trước notification.

### 19.4. Bài 4 — `for` không phải số scrapes

Scrape interval 15s, rule evaluation interval 1m, `for:5m`. Target bị lỗi ở 10:00:10, Prometheus scrape `up=0` lần đầu 10:00:15; rule lần đầu match ở 10:01. Mốc firing sớm nhất?

**Lời giải:** **10:06**, nếu match liên tục tại mọi evaluation. Có khoảng từ sự cố thật đến first matching evaluation (50s) ngoài `for`. Không đếm 20 scrapes lỗi rồi bắt đầu firing ở 10:05:15.

### 19.5. Bài 5 — pending hay inactive khi `exp_alerts=[]`?

Unit test:

```yaml
- eval_time: 2m
  alertname: ServiceDown
  exp_alerts: []
```

PASS chứng minh gì?

**Lời giải:** chỉ chứng minh **không có firing alert tương ứng tại t2**. Có thể pending, inactive, label set khác hoặc expression không có dữ liệu. Cần `/api/v1/alerts`, `ALERTS{alertstate="pending"}` và condition query để chứng minh pending.

### 19.6. Bài 6 — sai lầm `bool`

`up{instance="api-a"}=1`. Rule:

```yaml
- alert: ServiceDown
  expr: up{instance="api-a"} == bool 0
```

Có thể firing không?

**Lời giải:** **có**. Kết quả bool có thể giữ element `api-a` với sample value 0; Prometheus alert manager xét sự **có mặt của vector element**, không xét value có phải 1. Đổi thành `up{instance="api-a"} == 0` (filter).

### 19.7. Bài 7 — mất target discovery

Prometheus ban đầu có `up{job="api",instance="api-a"}=1`. Kubernetes Service bị xóa làm target biến mất khỏi discovery; sau staleness không còn `up`. Rule `up==0` có nhất thiết firing không?

**Lời giải:** **không**. Khi `up` vắng, expression có thể empty; rule không tạo alert mới và pending có thể reset. Cần expected-inventory/no-data/discovery alert, tách khỏi scrape-failure alert khi target còn discovered.

### 19.8. Bài 8 — missing sample `_` khác `stale`

Fixture:

```yaml
values: '1 0 _ stale 0 0'
```

Vì sao không thể kết luận tại t2 (ký hiệu `_`) rule `up==0` chắc chắn inactive?

**Lời giải:** một missing input sample có thể làm instant selector lấy **sample gần nhất trong lookback**, còn `stale` có thể khiến series biến mất. Phải test PromQL result tại tick đó trước khi suy alert state.

### 19.9. Bài 9 — ranh giới `keep_firing_for`

`for:2m`, `keep_firing_for:5m`. Condition bắt đầu match t1, firing t3, false t4 và t5 rồi true t6. Alert cần làm gì trong t4/t5?

**Lời giải:** **tiếp tục firing** trong grace window; lúc t6 condition match lại, alert có thể tiếp tục firing, không cần một `for:2m` mới. Điều này khác nhánh **pending chưa firing** khi false.

### 19.10. Bài 10 — pending không được “giữ” bởi grace

`for:3m`, `keep_firing_for:10m`. Condition match t1/t2, false t3, true trở lại t4–t7. Firing đầu tiên lúc nào?

**Lời giải:** **t7** nếu match liên tục từ t4. Grace không áp dụng cho alert chưa từng firing ở t1–t2; t3 reset pending, t4 bắt đầu lần mới.

### 19.11. Bài 11 — nhãn động làm reset state

Rule:

```yaml
- alert: QueueHigh
  expr: queue_depth > 100
  for: 10m
  labels:
    current_depth: '{{ $value }}'
```

Queue luôn trên 100, nhưng value đổi mỗi phút. Vì sao rule có thể không firing?

**Lời giải:** `current_depth` nằm trong **labels** tạo alert identity. Mỗi value mới tạo label set mới và có thể reset pending. Dùng stable labels cho team/severity/instance, đưa value động vào **annotations**.

### 19.12. Bài 12 — hai instances lỗi lệch mốc

`for:3m`, A condition match từ t2, B match từ t4. Ở t5 và t7 expected alerts gì?

**Lời giải:** t5 **A firing, B pending**; t7 **A và B firing** nếu đều còn matching. Test `exp_alerts` at t5 phải liệt kê **A**, at t7 **A và B**, với literal label sets.

### 19.13. Bài 13 — dữ liệu high error-rate và `[5m]`

Rule `rate(errors_total[5m]) > 10` có `for:10m`. Một kỹ sư nói “firing đúng 15 phút kể từ request lỗi đầu tiên”. Đúng?

**Lời giải:** **không**. `[5m]` là window tính rate tại mỗi evaluation, cần đủ samples và chịu averaging/extrapolation; `for:10m` bắt đầu tính **khi expression lần đầu match**. Không thể cộng tuyến tính 5+10 từ sự kiện lỗi đầu tiên mà không biết dữ liệu/evaluation cadence.

### 19.14. Bài 14 — metric về 0 vs hoàn toàn vắng

`queue_depth=0` và `queue_depth` absent có cùng ý nghĩa với rule `queue_depth > 100` không?

**Lời giải:** cả hai có thể làm expression **không match**, nhưng underlying meaning khác: có sample 0 tức exporter báo queue rỗng, absent có thể do scrape/discovery/instrumentation failure. Cần missing telemetry monitoring riêng; không replace absent→0 không có lý do.

### 19.15. Bài 15 — Alertmanager group_wait

Prometheus firing từ 10:05 đến 10:05:15, Alertmanager `group_wait:30s`, receiver khỏe và không có silence. Có bắt buộc gửi firing notification?

**Lời giải:** **không**. Nếu alert resolved trước khi `group_wait` kết thúc, Alertmanager có thể không gửi firing notification theo policy. Không có message không đồng nghĩa rule chưa firing.

### 19.16. Bài 16 — resolve timeout khác grace

Alertmanager `resolve_timeout: 5m`, Prometheus rule `keep_firing_for:0`. Condition false ở 10:06. Có thể kết luận Alertmanager sẽ đợi đúng tới 10:11 mới resolved không?

**Lời giải:** **không**. Prometheus gửi alert updates với `EndsAt`/resolved semantics; Alertmanager `resolve_timeout` chủ yếu hỗ trợ trường hợp sender không cung cấp `EndsAt`. Resolution và notification còn phụ thuộc sender, group scheduler, `send_resolved` và network.

### 19.17. Bài 17 — resolved notification không tới

Prometheus API đã inactive, Alertmanager API đã resolved, sink không có resolved event; receiver đang `send_resolved:false`. Đây là bug?

**Lời giải:** **không** nếu đây là policy chủ đích. Kết quả test notification resolved là **EXPECTED_SUPPRESSED/NOT_APPLICABLE**. Không báo Prometheus rule lỗi.

### 19.18. Bài 18 — rule có hai tên severity

Rule giữ nguyên PromQL nhưng thay label `severity: warning` thành `severity: critical`. Vì sao cần test lại `for`/routing?

**Lời giải:** severity là **label identity**; đổi có thể tạo alert instance mới, pending restart và Alertmanager đổi route/group/dedup. Đây là thay đổi behavior, không phải chỉ giao diện thông báo.

### 19.19. Bài 19 — missed evaluation

Rule evaluation interval 30s, một query mất 90s, self metric `prometheus_rule_group_iterations_missed_total` tăng. Nhóm vẫn mong alert firing chính xác sau `for:2m` kể từ lỗi ứng dụng. Có đảm bảo không?

**Lời giải:** **không**. First matching evaluation có thể trễ, các ticks bị miss/health fail làm thời gian quan sát khác timeline lý tưởng. Cần giám sát rule evaluation health/missed iterations và tính detection SLO từ measured events, không chỉ `for`.

### 19.20. Bài 20 — unit test PASS nhưng notification fail

`promtool test rules` PASS tất cả `alert_rule_test`. Trong staging, Prometheus firing, Alertmanager nhận alert, sink HTTP 503 nên không nhận thông báo. Có thể chấp nhận toàn bộ E2E test?

**Lời giải:** **không**. Unit logic/rule state pass, nhưng delivery integration fail. Phải báo tách:

```text
RULE_SYNTAX=PASS
PROMQL_CONDITION=PASS
FIRING_STATE=PASS
ALERTMANAGER_RECEIPT=PASS
NOTIFICATION_DELIVERY=FAIL
OVERALL=FAIL/PARTIAL (tùy acceptance contract)
```

Sửa sink/network/receiver retry/routing; không đổi `for` của Prometheus để chữa HTTP 503 downstream.

### 19.21. Bài tổng hợp — từ pending đến email bị chặn

Một môi trường staging có:

```text
prometheus evaluation interval = 1m
scrape interval                = 15s
alert rule expr                = up{job="checkout"} == 0
for                            = 3m
keep_firing_for                = 2m
Alertmanager group_wait        = 30s
Alertmanager group_interval    = 5m
receiver                       = internal sink, send_resolved=true
```

Timeline:

```text
10:00:10 service checkout-a bị lỗi thật
10:00:15 scrape đầu thấy up=0
10:01:00 first rule evaluation match → pending
10:02:00 condition còn đúng
10:03:00 condition còn đúng
10:04:00 condition còn đúng
10:04:05 service khôi phục thật
10:04:15 scrape thấy up=1
10:05:00 rule evaluation expression empty
10:06:00 rule evaluation vẫn empty
10:07:00 rule evaluation vẫn empty

Alertmanager có silence team=checkout hiệu lực
từ 09:00 đến 11:00.
```

**Yêu cầu:**

1. Khi nào Prometheus chuyển pending, firing?
2. 10:05 alert đã inactive chưa?
3. 10:07 có còn firing không?
4. Có bắt buộc sink nhận firing notification không?
5. Để kiểm tra đúng ba trạng thái, cần API/metrics nào?
6. Nếu team tắt silence, có nên tạo test trực tiếp trong production?

**Lời giải mẫu:**

1. First match **10:01**, pending từ 10:01 tới trước 10:04; firing sớm nhất **10:04** vì đủ `for:3m`. Sự cố thực bắt đầu 10:00:10 nhưng first rule evaluation match sau đó.
2. **Chưa**. Condition false ở evaluation **10:05**, nhưng `keep_firing_for:2m` giữ alert đã firing một khoảng sau last match tại 10:04. T10:05 nằm trong grace.
3. 10:07 nằm tại/ngoài mép grace tính từ lần match cuối 10:04; theo semantics, đến **10:07** alert đã phải inactive nếu không match trở lại. Exact boundary t10:06 cần thử trên version nếu có requirement tới tick.
4. **Không bắt buộc**. Alertmanager có **silence team=checkout**, vì vậy notification có thể bị suppress; ngay cả khi không silence, `group_wait` làm notification trễ. Kết quả rule state đúng và notification intentionally suppressed vẫn là đúng policy.
5. `/api/v1/alerts`/`activeAt`, `ALERTS{alertstate="pending"}`/`ALERTS{alertstate="firing"}`, query `up==0`, `/api/v1/rules` health; Alertmanager `/api/v2/alerts/groups` và sink logs để kiểm tra delivery.
6. **Không**. Giữ silence production theo governance, tạo scenario trong staging Alertmanager/notification sink riêng và ghi result; nếu cần diễn tập production, thực hiện theo change window và phê duyệt rõ.

**Điều kiện pass:** giải thích đúng độ trễ phát hiện → `for` → grace → Alertmanager routing/silence; không suy từ email không có rằng Prometheus chưa firing.

## 20. Checklist kiểm thử cảnh báo trước production

### 20.1. Rule definition

- [ ] `alert` name rõ ràng và không trùng ngoài ý muốn.
- [ ] `expr` là PromQL instant-vector expression, trả elements khi condition **đúng**.
- [ ] Không dùng `== bool`/`> bool` trực tiếp làm alert filter rồi vô tình alert trên result 0.
- [ ] `for` duration phù hợp SLO, tránh giả định số scrapes bằng số evaluations.
- [ ] `keep_firing_for` chỉ đặt khi cần giữ firing sau condition false, đã thử false ngắn và dài.
- [ ] `evaluation_interval` và nếu có `query_offset` được chốt theo source freshness.
- [ ] Group `limit`, evaluation health và error modes đã được review.
- [ ] Labels `team`/`severity`/`instance` ổn định; không đặt `$value` hoặc request ID vào alert labels.
- [ ] Annotations có summary, description, runbook URL đúng và không chứa secrets.
- [ ] Alert labels có đủ identity để phân instance và routing nhưng không quá high-cardinality.

### 20.2. Test dữ liệu đầu vào

- [ ] Input healthy trả expression empty.
- [ ] Input failing trả expression có **matching element**, không chỉ giá trị số 0.
- [ ] Đã thử first match tick, trước `for`, đúng `for` và sau `for`.
- [ ] Đã thử recovery trước firing: pending reset, không firing.
- [ ] Đã thử recovery sau firing: inactive nếu không có grace.
- [ ] Đã thử `keep_firing_for`: false ngắn vẫn firing, false dài eventually resolves.
- [ ] Đã thử fail lại sau inactive: `for` bắt đầu mới.
- [ ] Đã thử multi-instance bắt đầu ở các ticks khác nhau.
- [ ] Đã thử input missing `_`, stale, metric absent và target removed from discovery.
- [ ] Đã thử discovered target failed scrape (`up=0`) riêng.
- [ ] Đã thử scrape interval lớn hơn/rất gần range-vector window gây rate empty.
- [ ] Đã thử denominator bằng 0/NaN/Inf khi dùng ratio và minimum traffic guard.
- [ ] Đã thử relabeling/metric renaming trong rollout làm selector empty.
- [ ] Đã thử labels thay đổi/dynamic label churn gây pending reset.
- [ ] Đã thử threshold flapping và data jitter.

### 20.3. `promtool`

- [ ] `promtool check rules` PASS trên rule YAML.
- [ ] `promtool test rules` PASS với file fixture đúng đường dẫn.
- [ ] `evaluation_interval` và `interval` của tests được khai rõ.
- [ ] Có negative firing assertions (`exp_alerts: []`) **trước** ngưỡng.
- [ ] Có expected firing alerts với exact labels và annotations.
- [ ] Test hai instances có đúng union của firing alerts theo alertname.
- [ ] Có `promql_expr_test` riêng cho expression match/empty ở mốc khó.
- [ ] Biết `alert_rule_test` test **firing**, không phải bằng chứng pending.
- [ ] Có test recovery/missing/no-data và grace boundary theo version.
- [ ] Test time-dependent functions có `start_timestamp` rõ ràng.
- [ ] CI dùng `promtool` tương thích Prometheus server version.
- [ ] Không dùng fuzzy comparisons che sai values lớn.
- [ ] CI exit nonzero thì PR fail; không bypass vì “chỉ sửa nhãn”.

### 20.4. Runtime state

- [ ] Rules đã loaded trên **đúng Prometheus** (`/api/v1/rules?type=alert`).
- [ ] PromQL expression được query trên cùng instance/datasource/time range với rule.
- [ ] Đã quan sát `/api/v1/alerts` với `state=pending` và `activeAt`.
- [ ] Đã quan sát `ALERTS{alertstate="pending"}` bằng value 1 khi pending.
- [ ] Đã quan sát `ALERTS{alertstate="firing"}` bằng value 1 khi firing.
- [ ] Đã xác minh synthetic ALERTS series stale/absent sau inactive, **không biến về 0**.
- [ ] Đã xác minh no-data case khi `up` biến mất (không mặc nhiên `up=0`).
- [ ] Đã đo mốc first source failure, scrape detects, first match, firing và inactive.
- [ ] Có health metrics về rule evaluation errors/missed iterations.
- [ ] Có bằng chứng rule config/version sau deploy, không chỉ file Git đã commit.
- [ ] Đã thử restart/reload behavior khi thay label/config nếu yêu cầu.
- [ ] Có external health observer nếu Prometheus có thể down và tự mất alert metrics.

### 20.5. Alertmanager và notification

- [ ] Prometheus được cấu hình gửi alerts tới đúng Alertmanager endpoints.
- [ ] Alertmanager nhận firing alert có labels/fingerprint như kỳ vọng.
- [ ] Route receiver và `group_by` đúng business ownership.
- [ ] `group_wait` có đủ/không quá độ trễ yêu cầu.
- [ ] `group_interval`, `repeat_interval` được hiểu riêng với `for`/`keep_firing_for`.
- [ ] Silence/inhibition/mute time được ghi vào expected tests.
- [ ] `send_resolved` đúng policy, không bắt buộc resolved email khi đã tắt.
- [ ] Test case resolved trước group_wait được xem là có thể không gửi firing notification.
- [ ] Đã phân biệt Alertmanager received và downstream receiver delivered.
- [ ] Đã kiểm tra auth/TLS/tenant/network khi transport failed.
- [ ] HA alert labels/dedup được thử nếu có nhiều Prometheus replicas.
- [ ] Không dùng POST synthetic alerts vào Alertmanager production.
- [ ] Test receiver là sink lab có privacy controls, không phải on-call production.

### 20.6. Vận hành và báo cáo

- [ ] Test matrix có **expected** và **actual** state tại từng evaluation tick.
- [ ] Mốc UTC đồng nhất, server/replica và alert label set được ghi.
- [ ] Test có cả **positive** (firing) và **negative** (không firing) assertions.
- [ ] Test phân biệt pending/inactive thay vì suy qua `exp_alerts=[]`.
- [ ] Có phân loại PASS/FAIL/NOT_RUN/NOT_SUPPORTED/EXPECTED_SUPPRESSED.
- [ ] Không hứa notification SLA chỉ bằng thời gian `for`.
- [ ] Có runbook link rõ cho alert firing.
- [ ] Có rollback nếu thay `for`/labels làm behavior xấu đi.
- [ ] Có giám sát data completeness để phát hiện alert không xuất hiện vì missing metrics.
- [ ] Có tài liệu giải thích vì sao một notification không được gửi do grouping/silence.
- [ ] Không làm thay đổi production workloads/permissions để tạo test condition.

## 21. Ghi nhớ và tài liệu tham khảo chính thức

### 21.1. Bảy câu phải trả lời trước khi kết luận alert hoạt động

1. **Expression thật sự trả vector element ở evaluation tick nào?** Không trả element thì alert chưa active dù Grafana vẽ metric dưới/ trên ngưỡng ở một timestamp khác.
2. **`activeAt` là lúc nào và `for` bao lâu?** Firing chỉ sau khi đủ thời gian condition match liên tục qua evaluations.
3. **Alert pending có bị reset không?** Recovery, stale/no-data, label identity churn và rule errors có thể làm thay đổi quá trình tích lũy `for`.
4. **Alert đã firing có `keep_firing_for` không?** Nếu có, condition false không khiến nó inactive ngay.
5. **Prometheus API/UI báo state gì?** Không suy pending từ một `promtool exp_alerts=[]`.
6. **Alertmanager đã nhận alert chưa?** Một alert firing không bảo đảm đã gửi notification do grouping, silence/inhibition và receiver transport.
7. **“Hết điều kiện” được đo ở mốc nào?** App recovered, next scrape, next rule nonmatch, Prometheus inactive, Alertmanager resolved và notification delivered là các điểm khác nhau.

### 21.2. Một bảng ghi nhớ

| Câu hỏi | Nguồn kiểm chứng |
|---|---|
| Rule syntax có hợp lệ? | `promtool check rules` |
| Alert firing đúng mốc trong fixture? | `promtool test rules`, `alert_rule_test` |
| PromQL condition có element? | `promql_expr_test`, instant query |
| Đang pending? | `/api/v1/alerts`/`ALERTS{alertstate="pending"}` |
| Đang firing? | `/api/v1/alerts`/`ALERTS{alertstate="firing"}` |
| Condition đã hết? | Query expression tại evaluation timestamp |
| State inactive sau grace? | API/`ALERTS` sau evaluation ngoài grace |
| Alertmanager đã nhận? | `/api/v2/alerts`/`alerts/groups` |
| Notification bị delay/mute? | `group_wait`/silence/inhibition/route config |
| Receiver đã nhận thông báo? | Notification sink logs/ack |
| Target biến mất? | `/api/v1/targets`, expected inventory, stale/no-data query |
| Rule evaluation lỗi? | `/api/v1/rules`, Prometheus rule self metrics |

### 21.3. Ví dụ kiểm thử 10 phút phải ghi được

```text
Rule expression: up{job="api"} == 0
Rule evaluation: 1m
for: 3m
keep_firing_for: 0

t0: up=1 → inactive
t1: up=1 → inactive
t2: up=0 → pending (activeAt t2)
t3: up=0 → pending
t4: up=0 → pending
t5: up=0 → firing
t6: up=1 → inactive
t7: up=1 → inactive
t8: up=0 → pending mới
t9: up=0 → pending
t10:up=0 → pending
t11:up=0 → firing
```

**Lưu ý:** trong test thực, promtool `alert_rule_test` xác minh firing t5/t11, còn pending t2–t4/t8–t10 cần quan sát runtime hoặc công cụ state verification khác. Tất cả timestamps là simulated evaluation ticks, không phải timestamps email.

### 21.4. Nguồn Prometheus chính thức

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, label/annotation templates, synthetic `ALERTS`, pending/firing states và vai trò Alertmanager.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `rule_files`, `evaluation_interval`, `input_series`, `values`, `_`/`stale`, `alert_rule_test`, `promql_expr_test`, `exp_alerts` và `start_timestamp`.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check rules`, `test rules`, test debug/run, báo cáo JUnit theo CLI version.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `query_range`, `/api/v1/alerts`, `/api/v1/rules`, `/api/v1/targets` và `/api/v1/alertmanagers`.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `evaluation_interval`, `alerting.alertmanagers`, `global.rule_query_offset` và reload behavior.
- [Prometheus — Recording rules / alerting rule groups](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): group interval, query offset, labels, per-group output limit và missed evaluations.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vectors, selectors, lookback và staleness.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): comparison filter/`bool`, vector matching, `and`/`unless`.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`/`increase`, `absent`/`absent_over_time` và range evaluation semantics.

### 21.5. Nguồn Alertmanager chính thức

- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/): routing tree, `group_wait`, `group_interval`, `repeat_interval`, `mute_time_intervals`, receivers và `send_resolved`.
- [Alertmanager — Alerts API](https://prometheus.io/docs/alerting/latest/alerts_api/): APIv2, alert labels/annotations, `startsAt`/`endsAt`, resend/resolve semantics và `resolve_timeout`.
- [Alertmanager — High availability](https://prometheus.io/docs/alerting/latest/high_availability/): notification log, gossip-based dedup và HA notification behavior.
- [Alertmanager — Notification template reference](https://prometheus.io/docs/alerting/latest/notifications/): firing/resolved status, group labels và metadata trong receiver templates.
- [Alertmanager — Management API](https://prometheus.io/docs/alerting/latest/management_api/): readiness/health và reload endpoint.

### 21.6. Những giới hạn cần nhớ

Tài liệu và ví dụ ở đây phân tích rule state theo **Prometheus server** và notifications qua **Alertmanager**. Nếu tổ chức dùng **Grafana-managed alert rules**, Mimir/Cortex ruler, managed cloud alerting hoặc một notification engine khác, state machine/no-data policy, scheduler và API có thể khác. Không bê nguyên `promtool` fixture vào một engine khác rồi kỳ vọng semantics trùng tuyệt đối.

Phần unit test trong bài chỉ mô phỏng dữ liệu; nó **không thay thế** kiểm tra runtime khi scrape failed, target discovery biến mất, Alertmanager HA failover hoặc receiver bị rate-limit. Cần xác nhận phiên bản binary trước khi dùng các flags/fields mới.

**Kết luận:** Kiểm thử cảnh báo đáng tin phải **đặt đầu vào trên trục thời gian**, xác nhận expression match, kiểm tra `for` đưa alert từ pending sang firing, kiểm tra recovery và `keep_firing_for`, rồi tách riêng Alertmanager routing/notification. Một cảnh báo được coi là đáp ứng yêu cầu khi **state đúng, labels ổn định, không mất tín hiệu vì no data và kết quả thông báo tuân thủ policy**, chứ không đơn thuần khi một email xuất hiện.
