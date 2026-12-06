# Quy tắc không được nạp, đánh giá chậm hoặc không chuyển sang firing

## Mục tiêu bài học

Một nhóm triển khai rule cảnh báo lỗi dịch vụ nhưng sau khi reload Prometheus, tab **Rules** không thấy rule. Nhóm khác thấy rule có mặt, song số lần đánh giá bị bỏ lỡ tăng và recording series có các khoảng trống. Nhóm thứ ba có biểu thức PromQL “đúng” trên Grafana, nhưng alert vẫn **inactive** hoặc luôn **pending** mà không chuyển sang **firing**. Cùng một triệu chứng “không có cảnh báo” có thể có ba nguyên nhân ở ba lớp hoàn toàn khác nhau.

Bài học thuộc chương **Xử lý sự cố** trong module **OBSERVABILITY_METRICS_PROMETHEUS**, liên hệ toàn bộ chuỗi vận hành từ scrape, discovery, relabeling, PromQL, recording/alerting rules, TSDB đến Grafana, hiệu năng và cardinality. Trọng tâm là **đi từ triệu chứng đến bằng chứng**, xác định lớp gây lỗi trước khi chỉnh cấu hình hoặc giảm ngưỡng cảnh báo.

Sau bài học, bạn sẽ có khả năng:

1. Phân loại sự cố rule thành **không được nạp**, **nạp được nhưng đánh giá lỗi/chậm**, **đánh giá thành công nhưng không active/firing**, hoặc **đã firing nhưng không có notification**.
2. Kiểm tra `rule_files`, đường dẫn/globs, YAML/PromQL, quyền đọc tệp và sự khác nhau giữa **cấu hình trên đĩa** với **cấu hình đã load**.
3. Sử dụng `promtool check config`, `promtool check rules`, `promtool test rules` và đọc đúng phạm vi những phép kiểm đó chứng minh.
4. Xác minh reload qua `/-/reload` hoặc SIGHUP, `/api/v1/status/config`, `/api/v1/status/runtimeinfo`, `prometheus_config_last_reload_successful` và `/api/v1/rules`.
5. Phân tích thời lượng đánh giá nhóm rule, `evaluation_interval`, rule-group miss, execution failures, query timeout, resource limits và cardinality/query cost.
6. Đọc API health/lastEvaluation/evaluationTime/lastError của rule và self metrics mà không nhầm **không có sample** với **giá trị 0**.
7. Phân tích `for`, `keep_firing_for`, `activeAt`, `ALERTS`, expression matching, staleness và label identity khi alert không firing.
8. Nhận ra lỗi `bool`, missing vector, range window quá ngắn, histogram type mismatch, data lag và query offset.
9. Phân biệt **rule firing** với **Alertmanager đã nhận/gửi notification**, gồm routing/silence/inhibition/dedup.
10. Thực hành bộ **runbook quyết định**, test fixtures, lab an toàn, bảng chứng cứ expected/actual và checklist phòng ngừa tái diễn.

> **Phạm vi và an toàn:** Tài liệu sử dụng thuật ngữ và API của Prometheus **server mode** và Alertmanager, đối chiếu tài liệu chính thức về rules, management API, HTTP API và promtool. Một số metrics/API/flags thay đổi theo phiên bản; luôn ghi `prometheus --version` và `promtool --version` và kiểm tra `/metrics` thực tế. Các địa chỉ host, tệp và số liệu bên dưới là **ví dụ lab**, không phải câu lệnh đã chạy trên production. Không sửa rule production, gửi alert giả đến pager thật, bật lifecycle/admin API công khai hoặc gây lỗi TSDB chỉ để kiểm tra.

## 1. Sơ đồ chẩn đoán: lần theo pipeline trước khi sửa

### 1.1. Bốn lớp “không có cảnh báo”

| Lớp | Dấu hiệu chính | Bằng chứng đầu tiên | Không nên vội làm |
|---|---|---|---|
| **Load/config** | Rule không xuất hiện ở API Rules | `/api/v1/rules`, config loaded, reload status | Đổi ngưỡng `expr` |
| **Evaluation** | Rule có mặt nhưng health err, duration dài, missed ticks | `lastError`, `evaluationTime`, rule self metrics | Tắt `for` |
| **State/PromQL** | Rule healthy nhưng inactive/pending | Query `expr` đúng timestamp, `/api/v1/alerts`, `activeAt` | Kết luận Alertmanager hỏng |
| **Delivery** | Rule firing nhưng không thấy email/chat | Alertmanager API/group/silence/receiver logs | Sửa rule expression |

“Prometheus không gửi alert” là mô tả chưa đủ: cần ghi rõ **đã đến lớp nào** và có những evidence nào.

### 1.2. Decision tree

```mermaid
flowchart TD
  A["Không thấy cảnh báo hoặc kết quả rule"] --> B{"Rule có trong /api/v1/rules?"}
  B -->|Không| C["Kiểm tra rule_files, glob, promtool, reload"]
  B -->|Có| D{"Rule health OK, đánh giá đúng lịch?"}
  D -->|Không| E["lastError, duration/interval, missed eval, query limits"]
  D -->|Có| F{"Instant PromQL expr trả element?"}
  F -->|Không| G["Selector, no-data, stale, offset, range, bool"]
  F -->|Có| H{"Pending hay firing?"}
  H -->|Pending| I["activeAt, for, identity churn, evaluation gaps"]
  H -->|Firing| J{"Alertmanager đã nhận?"}
  J -->|Không| K["Sender/discovery/TLS/network"]
  J -->|Có| L["group_wait, silence, inhibition, receiver delivery"]
  C --> Z["Sửa đúng lớp + regression test"]
  E --> Z
  G --> Z
  I --> Z
  K --> Z
  L --> Z
```

### 1.3. Một câu hỏi mở đầu giúp tiết kiệm phần lớn thời gian

> **Rule này có xuất hiện trong `/api/v1/rules` của đúng Prometheus instance đang chịu trách nhiệm evaluate hay không?**

Nếu **không**, điều tra load trước; mọi phân tích `for`/`rate` lúc này chưa đúng hướng. Nếu **có**, đọc `health` và lần đánh giá gần nhất; nếu **healthy**, mới chuyển qua PromQL và state.

### 1.4. Phân biệt recording rules và alerting rules

```yaml
groups:
  - name: api
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))

      - alert: APIErrorRateHigh
        expr: job:http_requests:rate5m > 100
        for: 5m
```

- **Recording rule** tạo time series mới khi expression trả samples và evaluation ghi thành công. Nó **không có** pending/firing.
- **Alerting rule** biến các instant-vector elements thành alert instances, có `for` và có thể `keep_firing_for`. Nó **không gửi email trực tiếp**; Prometheus phải có Alertmanager integration.

Đừng dùng `ALERTS` để kiểm tra recording rule đã append sample hay chưa, hoặc query tên recording metric để kết luận alert đã firing.

### 1.5. Các dữ liệu nên chụp ngay khi nhận incident

```text
Incident time UTC:
Prometheus URL / cluster / shard / replica:
Prometheus version, mode:
Rule filename, group, alert/record name:
Expected expr, interval, for, keep_firing_for:
rule_files effective patterns:
Rule visible in API?:
health / lastError / lastEvaluation / evaluationTime:
Expression result at evaluation timestamp:
ALERTS pending/firing, activeAt:
Alertmanager receipt and delivery:
Scrape/rule/data freshness:
Recent deployments/reloads/recording rule changes:
```

Giữ thông tin kỹ thuật cần thiết nhưng tránh dán token, PII hoặc full query chứa secret vào ticket không kiểm soát truy cập.

## 2. Rule lifecycle: từ file trên đĩa đến state

### 2.1. Rule không tự nạp vì file đã tồn tại

Prometheus chỉ load các rule files được khai trong **`rule_files`** của cấu hình Prometheus đang chạy. Tạo một file YAML mới trong thư mục mà không để pattern khớp hoặc không reload/restart hợp lệ **không đảm bảo** rule có mặt.

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

rule_files:
  - /etc/prometheus/rules/*.yml
  - /etc/prometheus/alerts/*.yaml
```

Các globs được xử lý trong filesystem mà **Prometheus process** nhìn thấy, không phải filesystem của máy đang gõ lệnh. `/etc/prometheus/rules/*.yml` không match `foo.yaml` hoặc file nằm trong volume chưa mount đúng.

### 2.2. Đường dẫn trong container/Kubernetes

```text
Git repository:         deploy/rules/api.yml
ConfigMap volume path:  /etc/prometheus/alerts/api.yml
Prometheus rule_files:  /etc/prometheus/rules/*.yml
```

Ở đây pattern trỏ **khác thư mục** với volume; file có thật trong repo và container, nhưng rule vẫn không được nạp. Kiểm tra mount và effective `rule_files` trong server. Không đọc config file ở laptop rồi suy nó đã được mount lên pod.

### 2.3. Group và rule run trong Prometheus server

```text
Configuration loaded
   ↓
rule_files expanded / parsed
   ↓
Groups registered
   ↓ mỗi group.interval hoặc global.evaluation_interval
Evaluate PromQL
   ↓
  ├─ Recording rule → append output samples to TSDB
  └─ Alerting rule → pending/firing state → alert sender
                                        ↓
                                  Alertmanager
```

Một lỗi có thể xuất hiện ở mỗi điểm khác nhau: file chưa match, parse fail, query timeout, output limit, append conflict, expression empty hoặc notification route bị mute.

### 2.4. `rule_files` khác `scrape_configs`

Prometheus vẫn scrape targets và có `up=1` **không chứng minh** rule đã load. Ngược lại rules có thể load dù source metric hiện không có. Hai pipeline có trạng thái riêng.

### 2.5. Per-group evaluation interval

```yaml
groups:
  - name: api-errors
    interval: 30s
    rules:
      - alert: APIErrorRateHigh
        expr: sum(rate(http_requests_total{code=~"5.."}[5m])) > 10
        for: 5m
```

`interval` ở group **override** `global.evaluation_interval` cho nhóm đó. Nếu người vận hành đang tính `for` bằng tick 1m trong khi group có `interval:30s`, timeline sai ngay từ đầu.

### 2.6. Group evaluation order

Trong cùng một group, rules được đánh giá **tuần tự** với cùng evaluation timestamp (theo recording rules docs). Recording rule được định nghĩa trước có thể được rule sau dùng khi engine thực thi tuần tự. **Giữa groups**, không được dựa vào thứ tự không được đảm bảo; cần có thiết kế dependency/offset rõ ràng.

### 2.7. Output ảnh hưởng TSDB

Recording rule output một instant vector có thể tạo nhiều time series. Nếu output labels trùng nhau sau aggregation/relabeling, TSDB có thể gặp append errors. Nếu result quá nhiều series và vượt `group.limit`, **cả output của lần đánh giá rule đó bị discard**; với alerting rule, active/pending states có thể bị clear. Đây là lỗi evaluation, **không phải** query cho empty vector bình thường.

### 2.8. Vai trò của PromQL và nhãn

Một alert instance được xác định bởi **tên alert và label set**. Nếu expression hoặc labels rule thay đổi mỗi lần đánh giá (ví dụ đặt `current_value: '{{ $value }}'` vào `labels`), Pending có thể reset liên tục.

### 2.9. Version/mode

Prometheus **Agent mode** không triển khai đầy đủ local query/rule evaluation như server; không kỳ vọng endpoint/rule behavior giống server. Với Thanos Ruler/Mimir/Cortex hoặc Grafana-managed alerts, engine/config/API khác. Trong bài này, nếu cần vận hành rule manager của **Prometheus server**, xác nhận mode và binary.

## 3. Chẩn đoán “không được nạp” từ cấu hình và file path

### 3.1. Thứ tự kiểm tra ngắn nhất

1. Xác định **đúng Prometheus instance** đang kỳ vọng có rule.
2. Kiểm tra `/api/v1/rules` có rule/group không.
3. Kiểm tra **effective** `rule_files` trong `/api/v1/status/config`.
4. Kiểm tra pattern có match tệp trong filesystem của process.
5. Kiểm tra file readable, nội dung YAML hợp lệ, rule names và expressions.
6. Kiểm tra config reload success/last time/logs.
7. Chỉ sau khi rule có mặt và health được đọc, mới test behavior.

### 3.2. Cấu hình minh họa đúng

```yaml
global:
  evaluation_interval: 1m

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

Ví dụ này chỉ đúng khi `127.0.0.1` thực sự trỏ tới Prometheus ở network namespace đó; mục tiêu minh họa là rule_files, không phải deployment hoàn chỉnh cho production.

### 3.3. Lỗi extension/glob

```text
File:          /etc/prometheus/rules/api.yaml
Pattern:       /etc/prometheus/rules/*.yml
Result:        không match.
```

Sửa pattern hoặc tên tệp theo cấu hình đang dùng và reload có kiểm soát. Không dùng “file đã mount” như một bằng chứng nó được load.

### 3.4. Lỗi volume mount/Kubernetes operator

Với Prometheus chạy dưới một operator, nguồn cấu hình có thể đến từ CRDs/Selectors/Namespaces rồi được render thành rule files. Nếu `PrometheusRule` CRD không được chọn theo selectors hoặc thiếu RBAC, tạo object không đảm bảo Prometheus đã load. **Không được khẳng định** mọi operator dùng cùng layout hoặc label selectors; xem cấu hình/operator documentation đúng phiên bản và kết quả API Rules. Rule manager cuối vẫn chỉ xác nhận load được bằng API và metrics.

### 3.5. Quyền đọc

Một tệp có thể tồn tại trong container nhưng process UID/GID không có quyền đọc, hoặc parent directory thiếu execute permission. Log của Prometheus và reload result sẽ cho biết lỗi thực; sửa permissions theo policy, không dùng `chmod 777` trong production.

### 3.6. Lỗi YAML indentation

**Sai**:

```yaml
groups:
  - name: api
    rules:
    - alert: APIIsDown
    expr: up{job="api"} == 0
    for: 5m
```

`expr`/`for` đang thụt dòng sai so với item rule; có thể parse/YAML schema fail. **Đúng**:

```yaml
groups:
  - name: api
    rules:
      - alert: APIIsDown
        expr: up{job="api"} == 0
        for: 5m
```

Đừng chỉ dùng một YAML linter chung; `promtool check rules` kiểm tra cả cấu trúc Prometheus rule và PromQL.

### 3.7. Sai khóa hoặc kiểu giá trị

Trong rule file phải dùng `groups` → `name` → `rules` → `alert`/`record` → `expr`. Các khóa sai như `alerts:` thay `rules:` không hợp lệ cho Prometheus rule spec. `for` là duration như `5m`, không phải một text tự do `five minutes`.

### 3.8. Tên group lặp trong cùng tệp

Tài liệu Prometheus yêu cầu tên group **unique trong một file**. Nếu copy một group template và giữ cùng tên, kiểm tra bằng promtool; không assume Prometheus sẽ merge hai groups theo ý bạn.

### 3.9. Rule expression sai parse

Ví dụ:

```promql
sum by(job)(rate(http_requests_total[5m])
```

Thiếu dấu `)` khiến PromQL parse fail; lỗi không phải do data. Cần `promtool check rules` trước khi reload. Cảnh báo có template annotation sai cũng có thể gặp evaluation/template errors; kiểm tra riêng syntax/template.

### 3.10. Rule dùng tính năng không có trên binary

Một rule dùng PromQL function/feature mới hoặc field config `query_offset` mà server cũ không hỗ trợ. `promtool` mới trên laptop có thể check PASS nhưng runtime cũ FAIL. Ghi `promtool version` và `prometheus --version`; tốt nhất kiểm thử bằng tool cùng release/tính năng tương thích và rollout canary.

### 3.11. Không tự load mọi file ở mọi cấp thư mục

Pattern `/etc/prometheus/rules/*.yml` thường chỉ match files ở cấp đó; một file `/etc/prometheus/rules/api/latency.yml` không tự match. Muốn đa cấp, dùng các patterns chính xác được Prometheus/config glob hỗ trợ; không suy rằng `**/*.yml` có behavior giống shell glob ở mọi version.

### 3.12. Kết luận triage load

Nếu không thấy rule trong `/api/v1/rules`, chụp **effective config, rule paths/mounts, promtool output, reload status/logs**. Chỉ khi rule xuất hiện mới chuyển sang nhánh evaluation và firing.

## 4. `promtool`: xác minh cấu hình và rule trước reload

### 4.1. Hai lệnh kiểm tra phục vụ hai lớp khác nhau

```bash
promtool check config /etc/prometheus/prometheus.yml
promtool check rules /etc/prometheus/rules/api.yml
```

- `check config` phân tích cấu hình Prometheus server, gồm các phần như `global`, `scrape_configs` và tham chiếu rule files.
- `check rules` phân tích rule file cụ thể, PromQL và schema tương ứng.

**Không đánh đồng:** `check rules` PASS không chứng minh tệp đó đã được tham chiếu bởi cấu hình đã load; `check config` PASS trên tệp local không chứng minh chính tệp đó đang chạy ở process/replica bạn điều tra.

### 4.2. Kiểm tra từng rule file trong phạm vi deploy

Nếu Prometheus config match nhiều files, cần validate **tất cả các tệp sẽ được load**. Một rule file sai trong tập globs có thể khiến reload không áp dụng thay đổi như mong đợi.

Trong một CI runner **đã có danh sách tệp do pipeline cung cấp**, có thể chạy:

```bash
promtool check rules rules/api.yml rules/database.yml rules/storage.yml
```

Các file path trên chỉ là ví dụ của dự án học viên; không quét repo ngoài phạm vi cho phép. Luôn dùng đúng version của Prometheus binary sẽ thực thi rules.

### 4.3. Exit code là tín hiệu chứ không phải stdout “Looks OK”

Theo docs Prometheus, `promtool check rules` exit `0` khi hợp lệ và nonzero khi sai. Trong CI, fail build nếu exit nonzero; không parse một chuỗi tùy ý trong output rồi coi exit 1 là PASS.

### 4.4. Không giải quyết data-missing bằng linter

Rule:

```yaml
- alert: APIIsDown
  expr: imaginary_metric > 0
  for: 5m
```

có thể **parse hợp lệ**, dù `imaginary_metric` chưa từng được scrape. Vì thế `promtool check rules` PASS **không chứng minh** PromQL có data, đúng label selector hay alert sẽ firing.

### 4.5. Rule unit tests với synthetic input

```bash
promtool test rules /tmp/alert-rule-tests.yml
```

Fixture `promtool test rules` có thể xác minh firing alert sets tại các mốc `eval_time` và kết quả PromQL expression. Nó chạy offline, không kết nối Alertmanager. Nó không chứng minh một pending alert xuất hiện ở API runtime hay notification đã đến on-call.

### 4.6. Những lỗi unit test có thể bắt

- `for` bị xóa khiến firing quá sớm.
- Grouping labels vô tình đổi từ per-instance thành aggregate.
- Threshold thay từ 5% sang 50%.
- Annotation template xuất sai instance.
- Metric rename khiến expression rỗng trên fixture mới.
- Một case recovery trước firing vẫn sinh firing.
- Two-instance alert expected nhưng chỉ một instance được phát.

### 4.7. Những lỗi unit test **không** bắt một mình

- Prometheus container không mount rule file.
- Rule group bị query timeout dưới production load.
- Scrape target bị stale hoặc service discovery biến mất.
- Alertmanager route/silence/receiver bị lỗi.
- Prometheus server process chưa sẵn sàng vì WAL replay.
- Runtime phiên bản khác với `promtool` đang test.

### 4.8. Có nên thay đổi rule để “chỉ mong test PASS”?

Không. Khi test báo rule chưa firing tại ngưỡng, trước hết xác định expected condition và `activeAt` đúng chưa. Nếu chạy test fixture t=4m trên rule `for:5m` rồi muốn assert firing, đó là lỗi **expected test**, không phải lý do giảm `for` để test xanh.

### 4.9. Không sửa file khi chưa xác định source-of-truth

Trong Helm/Prometheus Operator/GitOps, một file trực tiếp trong container có thể bị controller ghi đè. Sửa tay rồi restart có thể khiến lỗi quay lại. Hãy xác định nguồn khai báo chính thức và deploy qua quy trình versioned để sau reload có bằng chứng cấu hình đang chạy.

### 4.10. Gói thông tin chuyển giao CI → runtime

```text
Git revision:
promtool version:
rule_paths:
rule_files globs:
check config exit code:
check rules exit code:
test rules exit code:
deploy revision:
reload timestamp/status:
/api/v1/rules matched?:
rule evaluation health:
```

Một dòng `promtool PASS` không thay thế gói chứng cứ này.

## 5. Reload Prometheus: file mới chưa chắc đã thành cấu hình mới

### 5.1. Hai cách reload phổ biến

Prometheus Management API cung cấp:

```text
POST /-/reload
PUT  /-/reload
```

Endpoint này **bị tắt theo mặc định** và chỉ được bật khi process chạy với `--web.enable-lifecycle`. Một cách khác là gửi `SIGHUP` cho Prometheus process qua cơ chế quản trị phù hợp.

**Không bật `--web.enable-lifecycle` và mở port ra mạng công cộng chỉ để test**; endpoint reload và quit có tác động quản trị.

### 5.2. Lệnh minh họa trong môi trường được phép

```bash
# Chỉ khi lifecycle API đã được bật và caller có quyền.
curl -fsS -X POST http://prometheus-lab:9090/-/reload
```

HTTP request có thể thành công ở mức network nhưng chưa đủ kết luận mọi rule mới đã active nếu process/proxy/config đang sai. Dùng reload status metric, API Rules và logs để chứng minh.

### 5.3. Reload failed không nên tự động xóa cấu hình đang chạy

Prometheus docs nêu rule-file changes chỉ áp dụng khi tất cả rules hợp lệ; khi reload lỗi, phần cấu hình cũ có thể tiếp tục hoạt động tùy component/change. Điều hành an toàn:

1. Giữ lại phiên bản config đã load.
2. Không nghĩ file local mới đã có hiệu lực.
3. Kiểm tra reload result/log.
4. Sửa nguyên nhân trong source-of-truth, validate, deploy/reload lại.

### 5.4. Metric reload thành công

```promql
prometheus_config_last_reload_successful
```

Là Gauge có giá trị `1` nếu lần reload/config load gần nhất thành công và `0` nếu thất bại (theo Prometheus self-metrics phổ biến). Tùy release cụ thể, có thể xuất thêm timestamp:

```promql
prometheus_config_last_reload_success_timestamp_seconds
```

Đừng hiểu `1` là bằng chứng **rule X có trong file**; chỉ chứng minh một lần reload hợp lệ cho cấu hình mà process đã đọc. Cần kiểm tra `/api/v1/rules` cho rule X.

### 5.5. API runtimeinfo

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/status/runtimeinfo'
```

Một số versions trả:

```json
{
  "status": "success",
  "data": {
    "reloadConfigSuccess": true,
    "lastConfigTime": "2026-12-01T09:00:00Z"
  }
}
```

JSON rút gọn chỉ là **ví dụ**. Fields trong runtimeinfo được docs lưu ý có thể thay đổi theo version. Ghi chính xác timestamp/instance khi dùng làm chứng cứ.

### 5.6. Effective config API

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/status/config'
```

API trả YAML của **cấu hình đang load**, không nhất thiết là bản trên máy mà người dùng đang xem. Xem `rule_files` paths, evaluation interval và selectors. Các comments trong YAML ban đầu có thể không xuất hiện vì API dump lại cấu hình.

### 5.7. Effective flags

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/status/flags'
```

Xác minh mode, query limits, lifecycle-related settings, `rules.alert.for-*` (nếu có). Flags khác giữa bản Prometheus mới/cũ; đừng suy từ default trong bài học nếu binary có override.

### 5.8. Mismatch giữa config và mounted rule file

`/api/v1/status/config` chỉ cho biết **patterns** như `/etc/prometheus/rules/*.yml`, không nhất thiết liệt kê nội dung từng rule file theo path. Để xác minh rule cụ thể, dùng `/api/v1/rules` (có trường file/name) và kiểm tra mounted files trong môi trường được phép.

### 5.9. Một replica reload, replica kia chưa reload

Với HA Prometheus A/B, nếu A đã reload version 2 mà B còn version 1:

- API Rules qua load balancer có thể luân phiên trả hai danh sách.
- Alert statuses/notifications có thể khác nhau.
- Một Grafana datasource dedup có thể che drift.

Truy vấn **từng Prometheus instance trực tiếp** trong lab/sự cố, so reload timestamp/version và rule groups. Không coi `sum(config_reload_successful) = 2` là bằng chứng **cùng một revision**.

### 5.10. `/-/ready` khác rule readiness

`/-/ready` trả 200 khi Prometheus ready phục vụ traffic, nhưng **không hứa** mọi rule đã evaluate thành công lần gần nhất. `/-/healthy` theo docs luôn trả 200 cho health endpoint cơ bản, nên không dùng nó để chứng minh rule syntax/evaluation khỏe.

### 5.11. Không dùng restart như phương pháp đầu tiên

Nếu chỉ thiếu rule vì glob sai, restart không tự sửa glob và còn có thể làm gián đoạn self-monitoring/WAL replay. Nếu reload failed, đọc logs và fix first. Restart là một hành động quản trị có kiểm soát khi có nguyên nhân cụ thể, không phải thay thế chẩn đoán.

### 5.12. Checklist nghiệm thu reload

```text
Correct Prometheus server/shard/replica? YES
Config source-of-truth revision? known
promtool check config? PASS
promtool check rules? PASS
Reload result? success
Config reload metric? 1 at correct process
Last config time? after rollout
Effective rule_files patterns? expected
/api/v1/rules includes exact file/group/name? YES
Rule health? ok
Rule lastEvaluation advancing? YES
```

Thiếu một số dòng không tự cho biết root cause, nhưng giúp xác định **lớp nào** còn cần điều tra.

## 6. Quan sát rule manager qua API, không suy từ màn hình

### 6.1. `GET /api/v1/rules`

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/rules'

curl -fsS 'http://prometheus-lab:9090/api/v1/rules?type=alert'

curl -fsS 'http://prometheus-lab:9090/api/v1/rules?type=record'
```

Endpoint liệt kê **rules đang được load** và thông tin evaluation; dùng filter `type=alert|record` theo tài liệu version. Không chỉ tìm text ở UI vì UI có thể đang chọn tab/filter khác.

### 6.2. Cấu trúc thông tin cần đọc

Trong response thường có:

```text
groups[].name
groups[].file
groups[].interval
groups[].lastEvaluation
groups[].evaluationTime
groups[].rules[].name
groups[].rules[].query
groups[].rules[].type
groups[].rules[].health
groups[].rules[].lastError
groups[].rules[].lastEvaluation
groups[].rules[].evaluationTime
groups[].rules[].alerts (alerting rules)
```

Đây là danh sách trường **mang tính tham khảo**, schema có thể thay đổi theo Prometheus version. Một số fields/chế độ tùy chọn, kiểm tra response thực. Không hardcode scripts fail nếu field mới chưa tồn tại ở release đang chạy.

### 6.3. `health=ok`, `err` và `unknown`

`health` là status đánh giá rule. Một rule có thể:

- `ok`: evaluation gần nhất không báo lỗi.
- `err`: evaluation lỗi, cần đọc `lastError`.
- `unknown`: chưa có evaluation hoặc trạng thái chưa xác định.

**Health ok không nghĩa condition true.** Một alert expression có thể trả empty nhưng evaluation vẫn `ok`; một recording rule có thể không tạo output series khi input absent mà vẫn healthy.

### 6.4. LastEvaluation và evaluationTime khác nhau

- `lastEvaluation`: mốc thời gian evaluation vừa diễn ra.
- `evaluationTime`: thời lượng của lần evaluation.

Nếu `lastEvaluation` đứng yên hơn nhiều `interval`, có thể group không chạy, server không sẵn sàng, query pending hoặc API đang gọi sai instance. Nếu `evaluationTime` gần hoặc vượt interval, nhóm có nguy cơ bỏ lỡ ticks.

### 6.5. Response minh họa rút gọn

```json
{
  "status": "success",
  "data": {
    "groups": [
      {
        "name": "api-health",
        "file": "/etc/prometheus/rules/api.yml",
        "interval": 60000,
        "lastEvaluation": "2026-12-01T10:01:00Z",
        "evaluationTime": 0.045,
        "rules": [
          {
            "name": "APIIsDown",
            "type": "alerting",
            "query": "up{job=\"api\"} == 0",
            "health": "ok",
            "lastError": "",
            "evaluationTime": 0.001
          }
        ]
      }
    ]
  }
}
```

Các số/timestamp trong response **được dựng để minh họa**. `interval` trong API thường tính milliseconds; `evaluationTime` tính seconds. Không so 60000 với 0.045 mà không quy đơn vị.

### 6.6. Trường `alerts` có thể rỗng khi rule healthy

`[]` ở `rules[].alerts` nghĩa là rule không có active alerts theo snapshot, có thể vì expression false, missing data, filter label hoặc rule chưa chạy. Nó **không** tự là lỗi load nếu rule vẫn có mặt với health=ok.

### 6.7. `/api/v1/alerts` để xem pending/firing

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/alerts'
```

Endpoint trả các alert instances đang active với `labels`, `annotations`, `state` (pending/firing), `activeAt` và value tùy version. Dùng để xác định vì sao alert không chuyển firing; cần đối chiếu timestamp UTC và labels, không chỉ tên alert.

### 6.8. Khi API trả rỗng do load balancer

Nếu `prometheus.lab` là Service route tới nhiều replicas, mỗi request `/rules`, `/alerts` có thể vào process khác. Chụp exact URL/certificate/instance label; với triệu chứng “rule lúc có lúc không”, loại trừ LB drift trước khi phân tích `for`.

### 6.9. Lọc rule APIs khi có hàng nghìn groups

Prometheus mới hỗ trợ filters `rule_name[]`, `rule_group[]`, `file[]` và pagination `group_limit` (tùy release). Có thể truy vấn mục tiêu thay vì tải tất cả groups:

```bash
curl -G 'http://prometheus-lab:9090/api/v1/rules' \
  --data-urlencode 'type=alert' \
  --data-urlencode 'rule_name[]=APIIsDown'
```

Nếu release không hỗ trợ filter, quay lại endpoint không filter; đừng kết luận rule vắng chỉ vì tham số lọc không được hỗ trợ/đang không khớp.

### 6.10. Đọc raw API khi dashboard sai

Grafana có thể trỏ Thanos/Mimir hoặc cluster khác, còn Prometheus UI trỏ local server. Khi alert rule không như panel, query expression và rule state trực tiếp trên **đúng local rule evaluator**; không coi mọi datasource đều áp dụng cùng lookback/tenant/dedup.

## 7. Quy tắc đánh giá chậm: đo duration, interval và missed ticks

### 7.1. Ba đại lượng phải xem cùng nhau

```promql
prometheus_rule_group_last_duration_seconds
prometheus_rule_group_interval_seconds
prometheus_rule_group_iterations_missed_total
```

- **Last duration:** thời gian **lần đánh giá group gần nhất** tiêu tốn (Gauge).
- **Interval:** khoảng thời gian dự kiến giữa các lần đánh giá của group (Gauge).
- **Missed iterations:** số evaluations dự kiến đã bỏ lỡ vì rule group còn đang chạy (Counter).

Các metric phổ biến có label `rule_group`, đôi khi còn file/instance theo version/self-scrape configuration. Đọc `/metrics` thực và giữ labels phân biệt HA replica; không giả định group name duy nhất toàn cluster.

### 7.2. Ratio duration/interval

```promql
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

Khi labels của hai gauges khớp, ratio cho biết lần chạy gần nhất chiếm bao nhiêu phần deadline:

| Duration | Interval | Ratio | Cách hiểu |
|---:|---:|---:|---|
| 0,5s | 30s | 0,017 | Có nhiều dư địa |
| 10s | 30s | 0,33 | Chưa miss, cần xem xu hướng |
| 27s | 30s | 0,90 | Sát deadline, nhạy với jitter/load |
| 35s | 30s | 1,17 | Có nguy cơ bỏ lỡ tick tiếp theo |

**Ratio >1** là tín hiệu rất mạnh, nhưng không phải đẳng thức “số missed=1” nếu scheduler/timestamps khác. **Missed counter** và `lastEvaluation` mới xác nhận thực trạng.

### 7.3. Metric alert missed evaluations

```promql
increase(prometheus_rule_group_iterations_missed_total[15m]) > 0
```

Counter tăng khi scheduled evaluation bị bỏ lỡ do group trước chưa kết thúc, theo recording rules docs. Alert này thuộc **observability của Prometheus**, không trực tiếp báo ứng dụng lỗi.

Không dùng:

```promql
prometheus_rule_group_iterations_missed_total > 0
```

như alert “miss hiện tại” vì Counter có thể từng tăng từ lâu; dùng `increase`/`rate` theo cửa sổ thích hợp để nhận sự kiện mới.

### 7.4. Vì sao một group chậm làm mất ticks?

Rule groups thường được chạy theo `interval`. Nếu lần đánh giá trước vẫn chạy khi đến lịch tiếp theo, Prometheus **bỏ qua** lần kế tiếp thay vì chồng vô hạn executions của cùng group. Tài liệu recording rules nêu nhóm sẽ tiếp tục skip cho tới khi lần đánh giá đang chạy kết thúc hoặc timeout.

Hệ quả:

- Recording rule có **lỗ dữ liệu** ở output.
- Alert condition có thể không được quan sát ở đúng tick kỳ vọng.
- `for`/`keep_firing_for` khó dự đoán theo timeline lý tưởng.
- Alertmanager không phải nơi sửa đánh giá bị miss.

### 7.5. `lastEvaluation` là lịch sử gần nhất, không là lịch hẹn

API Rules trả `lastEvaluation` và `evaluationTime`. Nếu `lastEvaluation` không tiến sau nhiều intervals, dù process vẫn `up=1`, cần xem rule manager có đang blocked, version/ready state, query timeout và logs.

### 7.6. Ghi timeline thực tế

Ví dụ group interval 30s:

```text
Expected ticks: 10:00:00  10:00:30  10:01:00  10:01:30
Actual start:   10:00:00            10:01:00  10:01:30
First run:      duration=48s
Outcome:        missed scheduled tick 10:00:30
```

Đây là mô hình dễ hiểu, không phải trace scheduler thực tế. Để xác nhận đúng mốc phải xem missed counter và evaluation metadata/logs.

### 7.7. Tổng rule duration vs group duration

Những versions mới có metrics:

```promql
prometheus_rule_group_last_rule_duration_sum_seconds

prometheus_rule_evaluation_duration_seconds
```

Thứ nhất có thể biểu diễn tổng thời gian individual rule evaluations (đặc biệt khi có parallelism); thứ hai thường là Summary về duration của từng rule evaluation. **Không suy** group duration bằng tổng rule duration ở mọi version: overhead, parallelism, TSDB append/state handling và concurrency có thể thay đổi.

Trước khi dùng metric thứ nhất, **xem actual exported names** trên `/metrics` vì release có thể thay field. Group total duration/interval ratio vẫn là tín hiệu vận hành cốt lõi.

### 7.8. Summary metrics không được cộng quantile ngang các replicas

```promql
prometheus_rule_group_duration_seconds{quantile="0.99"}
```

Nếu metric Summary này được export, quantile tính tại process và cửa sổ summary implementation. Không tính `avg by(cluster)(...quantile="0.99")` rồi gọi p99 toàn cluster. Với tổng quan, dùng group last duration/ratio per replica và counters missed/errors.

### 7.9. Quy tắc đặt cảnh báo dựa vào budget

```promql
(
  prometheus_rule_group_last_duration_seconds
  /
  prometheus_rule_group_interval_seconds
) > 0.8
```

Nếu kéo dài 10 phút trên một group, cảnh báo “sát deadline”. **0.8 chỉ là ví dụ**, có thể cần mức thấp hơn khi workload nhiều biến động. Kết hợp:

```promql
increase(prometheus_rule_group_iterations_missed_total[10m]) > 0
```

để phát hiện có missed ticks thật. Không coi ratio 0.79 là an toàn khi evaluation có heavy-tail mà chỉ đo last sample.

### 7.10. Đơn vị đúng của metrics

`prometheus_rule_group_last_duration_seconds` tính **seconds**, `prometheus_rule_group_interval_seconds` cũng **seconds**. API `groups[].interval` có thể là **milliseconds** ở JSON. Nếu làm bảng so sánh, phải quy về một đơn vị trước khi kết luận duration > interval.

### 7.11. Rule group là đơn vị bottleneck

Một group 20 rules chạy tuần tự có thể chậm vì chỉ **một** rule query nặng. Cần xác định offending rule qua per-rule evaluation times từ API, query log hoặc profiling được phép; không giảm toàn bộ group interval hoặc tắt mọi rules trước khi biết root cause.

### 7.12. Đọc chart qua ít nhất hai cửa sổ

- 5m: sự cố burst gần đây.
- 1h: missed count và duration p95/trend.
- 24h: drift sau deploy/TSDB growth.

Nếu group đánh giá mỗi 15m, một cửa sổ 5m có thể không đủ samples/counter increments để diễn giải. Tùy chỉnh window theo interval thực.

## 8. Vì sao rule evaluation chậm: query cost, data và tài nguyên

### 8.1. Chẩn đoán dựa trên dấu hiệu, không đoán

| Triệu chứng | Nghi phạm chính | Bằng chứng bổ sung |
|---|---|---|
| Duration tăng khi series count tăng | Cardinality/index scan | `prometheus_tsdb_head_series`, TSDB API |
| CPU tăng, samples/s ổn, query duration tăng | Rule PromQL/Grafana contention | CPU cores, engine queries |
| Disk IO bão hòa, compaction đang chạy | TSDB blocks/index IO | Node/PVC/disk telemetry |
| Một rule group chậm còn groups khác nhanh | Heavy expression/group-specific | Per-rule eval time |
| Nhiều groups đồng loạt chậm | Global CPU/RAM/query concurrency | Process/Go/engine metrics |
| Chỉ chậm khi long range/regex | Range-vector fan-out | Query plan/selector cardinality |
| Query timeout hoặc too many samples | Query limits, volume | `lastError`, flags, log |
| Recording outputs nhiều series | High-cardinality recording result | Rule group output/TSDB head |

### 8.2. Regex matcher quá rộng

```promql
sum(rate(http_requests_total{job=~".+"}[5m]))
```

Chọn mọi jobs có metric `http_requests_total` trong hệ thống có thể khiến scan lớn. Nếu thật sự chỉ quan tâm `api`:

```promql
sum by(job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Đừng tối ưu bằng làm mất label grouping cần thiết cho alert identity; chọn selector theo business scope.

### 8.3. Unbounded labels làm bùng matching series

Ví dụ metric:

```text
http_requests_total{route="/checkout/12345",user_id="u987",...}
```

`route` chứa raw IDs thay vì route template có thể tăng hàng trăm nghìn series. Recording rule quét toàn bộ rồi `sum` vẫn phải đọc input cardinality rất lớn, dù output chỉ một series. Sửa instrumentation/metric relabeling có kiểm soát; không chỉ thêm `sum` ở cuối và mong query cost giảm tương ứng.

### 8.4. Range-vector window dài

```promql
sum(rate(http_requests_total[30d]))
```

Một rule chạy mỗi 30s nhưng quét 30 ngày dữ liệu có thể tốn rất nhiều samples. Nếu mục tiêu là 5m error rate, dùng `[5m]`. Nếu thật sự cần 30d statistics, cân nhắc recording rules pre-aggregation/downsample phù hợp thay vì quét full history mỗi lần evaluation.

### 8.5. Subquery fan-out

```promql
max_over_time(
  (
    sum by (job) (rate(http_requests_total[5m]))
  )[24h:10s]
)
```

Subquery 24h với resolution 10s có thể tạo khoảng 8.640 evaluation steps **mỗi output series** (chưa kể input scans), rất đắt nếu chạy mỗi phút. Chọn resolution và range theo SLO; dùng recorded time series nếu cần repeated window aggregation.

### 8.6. Join không cần thiết và many-to-many

```promql
rate(container_cpu_usage_seconds_total[5m])
* on(pod) group_left(node)
kube_pod_info
```

Nếu `pod` không unique giữa namespaces/clusters, join có thể lỗi many-to-many hoặc tạo semantics sai. Dùng `on(cluster,namespace,pod)` và bảo đảm một phía unique. Một rule evaluation error do vector matching **không phải “condition false”**; đọc `lastError` thay vì trông đợi alert firing.

### 8.7. Regex và `label_replace` trong query nặng

Repeated `label_replace` trên hàng triệu series và regex phức tạp có thể làm tăng CPU/allocations; tốt hơn chuẩn hóa labels ở instrumentation/relabeling khi có thể. Nhưng sửa label schema có tác động tới dashboards, rules và Alertmanager; thực hiện qua migration có regression tests.

### 8.8. Histogram queries

Classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

Nếu classic histogram có 50 bucket series × hàng trăm routes/instances, input query cost lớn. Với native histograms, biểu thức khác:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

Đừng dùng classic `_bucket` query khi source đã chuyển hoàn toàn sang native và gọi empty vector là “dịch vụ khỏe”. Xác minh metric type/representation trước.

### 8.9. Query warnings/infos

HTTP query API có thể trả `warnings` hoặc `infos` (tùy tính năng/phiên bản), ví dụ khi mixed float/native histogram samples khiến một phần kết quả bị bỏ. Một graph có series ít hơn mong đợi chưa chắc do target absent; kiểm tra payload đầy đủ và version-specific annotations.

### 8.10. Query limit/timeout

```text
execution exceeded time limit
query processing would load too many samples
too many series / max samples
```

Thông báo cụ thể thay đổi theo engine/version; log/API `lastError` là bằng chứng. Với `query-cost` feature ở các Prometheus versions mới, còn có các giới hạn series/sample-read/time khác; verify flags/documentation của server.

### 8.11. Query concurrent contention

Prometheus có giới hạn query concurrency và một số releases có `--rules.max-concurrent-evals`. Nếu nhiều Grafana queries và rule evaluations cạnh tranh CPU/memory, duration có thể tăng khi traffic không đổi. Kiểm tra `prometheus_engine_queries` và process CPU/RSS, query duration, cache/storage IO; không tự động tăng concurrency vô hạn (có thể làm OOM).

### 8.12. Garbage collection và TSDB compaction

Go heap GC, Head compaction, WAL write/checkpoint và disk mmap reads có thể khiến queries/rules chậm tạm thời. So `prometheus_tsdb_head_series`, `process_resident_memory_bytes`, CPU, disk IO và compaction counters. Nếu một query riêng chậm có ổn định, sửa query trước; nếu toàn engine chậm trong nhiều giờ, xét capacity/sharding/storage.

### 8.13. Điều tra query có tác dụng phụ

Một lệnh `query_range` 30 ngày step 1s trên toàn TSDB để tìm lỗi có thể làm server chậm thêm. Trong incident, ưu tiên:

1. API Rules health/lastError.
2. Self metrics per group.
3. Query expression ở **một timestamp**/bounded labels.
4. Thu hẹp range/step khi cần.
5. Chỉ bật query logging/profiling sau khi cân nhắc overhead/privacy.

### 8.14. Tối ưu theo vòng lặp đo trước/sau

```text
Baseline group duration / missed / CPU / Head series
  → candidate expression change
  → promtool tests và staging
  → measure same workload
  → canary rollout
  → compare rule duration, output labels và alert state
```

Không chấp nhận một phép tối ưu chỉ vì duration giảm mà nó **bỏ mất labels quan trọng**, làm `for` reset hoặc thay đổi business threshold.

## 9. Evaluation error khác evaluation chậm và expression rỗng

### 9.1. Ba kết quả khác nhau

| Kết quả evaluation | API/metric | Tác động |
|---|---|---|
| **Success + nonempty vector** | health=ok, vector có elements | Recording có output; alert có thể pending/firing |
| **Success + empty vector** | health=ok, expression empty | Recording không output; alert không active |
| **Failed evaluation** | health=err, lastError, failure Counter tăng | Không có kết quả thành công; không coi là điều kiện false |

Một rule “không firing” vì lỗi query phải được điều tra khác rule healthy nhưng expression không match.

### 9.2. Counter đánh giá thất bại

```promql
prometheus_rule_evaluation_failures_total
```

Metric này là Counter tổng số lần rule evaluations failed. Để phát hiện gần đây:

```promql
increase(prometheus_rule_evaluation_failures_total[15m]) > 0
```

Không dùng raw Counter `>0` để cảnh báo liên tục sau một lỗi đã qua. Dùng labels thực để liên kết đến rule group/rule type/instance nếu version xuất; API `lastError` để xem thông điệp cụ thể.

### 9.3. Ghi ý nghĩa của `group.limit`

Theo recording-rules docs: khi số **alert instances** hoặc **recorded series** của một rule vượt `limit` ở group, kết quả lần đó bị discard; đối với alerting rules, **active/pending/inactive alert states của rule có thể bị xóa** và evaluation ghi lỗi (không ghi stale markers theo docs).

```yaml
groups:
  - name: api-limits
    limit: 100
    rules:
      - alert: APITooManyErrors
        expr: rate(http_requests_total{code=~"5.."}[5m]) > 1
        for: 5m
```

Nếu expression trả 5.000 label sets >100, **không** mong Prometheus chọn “100 alerts đầu tiên” rồi tiếp tục. Đây là **evaluation failure**, có thể làm alert state bị clear; xem `lastError` và đầu vào cardinality.

### 9.4. Không giải quyết limit bằng `limit: 0` bất chấp tải

`limit: 0` nghĩa là không giới hạn output của group theo cơ chế này; nó có thể làm lượng alert instances/time series quá lớn, gây memory/Alertmanager storms. Nguyên nhân có thể do raw request IDs hoặc aggregation thiếu; cần sửa query/labels trước khi điều chỉnh budget.

### 9.5. Template evaluation errors

Một annotation dùng template gọi series/label không tồn tại hoặc syntax sai có thể làm rule evaluation không như mong đợi (mức độ lỗi phụ thuộc context). Kiểm tra `promtool check rules`, runtime `lastError` và test expected annotations. Tốt nhất dùng template đơn giản:

```yaml
annotations:
  summary: 'Instance {{ $labels.instance }} is down'
  description: 'Current value {{ $value }}'
```

Đặt dynamic values vào **annotations**, không dùng làm identity labels.

### 9.6. Append conflict cho recording rules

Nếu recording rule `record: job:http_requests:rate5m` viết series có same metric name/label set và timestamp với nguồn khác, TSDB có thể reject duplicate/out-of-order. Kiểm tra rule output labels, recording name uniqueness, write/relabel pipeline và TSDB append errors; không chỉ điều tra PromQL parse.

### 9.7. Stale output và data gaps

Recording rule chạy chậm/missed một vài evaluations sẽ khiến output có gaps; Prometheus có staleness semantics khi expression trả empty cho previously recorded series. Không fill mọi missing sample bằng 0 trong dashboard rồi xem như recording rule thành công.

### 9.8. Evaluation error không đồng nghĩa instant “resolved”

Không suy alert đã hết điều kiện chỉ vì rule status err. Cần xem Prometheus actual active alerts, rule state policy/version và dữ liệu nguồn; một lỗi evaluation có thể che tình trạng ứng dụng hỏng. Alert riêng cho rule engine health là cần thiết.

### 9.9. Nhánh triage evaluation error

1. Lấy `lastError` với timestamp từ `/api/v1/rules`.
2. Query exact expression trên đúng Prometheus time/offset nếu có.
3. Phân loại parse/runtime/limit/timeout/many-to-many/append.
4. Đọc metrics failure/missed/duration.
5. Xem nguồn data và resource budget.
6. Sửa query/config trong lab, validate và canary; đo lại.

### 9.10. Nên có alert tự giám sát rule engine

```promql
increase(
  prometheus_rule_evaluation_failures_total{job="prometheus-self"}[15m]
) > 0

increase(
  prometheus_rule_group_iterations_missed_total{job="prometheus-self"}[15m]
) > 0
```

Cảnh báo về **Prometheus rule engine health** nên được một external observer/HA Prometheus khác giám sát thêm: khi chính Prometheus down, self-scrape và self-evaluated alerts có thể biến mất.

## 10. “Không chuyển sang firing”: hiểu đúng `for` và trạng thái alert

### 10.1. `for` là thời gian condition có mặt qua evaluations

```yaml
groups:
  - name: api-health
    interval: 1m
    rules:
      - alert: APIIsDown
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: critical
```

Nếu instance `api-a` lần đầu matching ở evaluation **10:02** và liên tục match sau đó:

| Tick UTC | `up` | Expr result | Alert state |
|---|---:|---|---|
| 10:00 | 1 | Empty | inactive |
| 10:01 | 1 | Empty | inactive |
| 10:02 | 0 | Element | pending, `activeAt=10:02` |
| 10:03 | 0 | Element | pending |
| 10:04 | 0 | Element | pending |
| 10:05 | 0 | Element | **firing** |
| 10:06 | 1 | Empty | inactive nếu không có grace |

`for:3m` **không** là “3 samples lỗi”, “3 lần scrape thất bại” hoặc “3 phút kể từ lúc app thực sự down” bất kể scrape/evaluation cadence. Nó tính từ khi **rule evaluation lần đầu thấy matching alert instance**.

### 10.2. Pending reset trước ngưỡng

```text
10:02 condition true → pending
10:03 condition true → pending
10:04 condition false → inactive
10:05 condition true → pending MỚI
10:08 condition true → firing nếu liên tục từ 10:05
```

Một sự cố phục hồi trước `for` làm pending biến mất; lần sau phải tích lũy lại. Nếu rule pending mãi, kiểm tra **biểu thức có match liên tục tại mọi tick và labels có ổn định không**.

### 10.3. `keep_firing_for` chỉ ảnh hưởng sau firing

```yaml
- alert: APIIsDown
  expr: up{job="api"} == 0
  for: 3m
  keep_firing_for: 5m
```

`keep_firing_for` giữ **alert đã firing** trong một khoảng khi condition không còn match; không áp dụng để giữ pending khi rule chưa từng firing. Tăng grace để chữa pending không bao giờ firing là **sai lớp**.

### 10.4. Các tín hiệu cần xem

```promql
ALERTS{alertname="APIIsDown",alertstate="pending"}

ALERTS{alertname="APIIsDown",alertstate="firing"}
```

Prometheus lưu synthetic `ALERTS` series giá trị **1** khi active ở state tương ứng, rồi đánh stale khi state kết thúc. **Không** giả định trạng thái kết thúc sẽ được ghi thành sample value 0.

### 10.5. `/api/v1/alerts` và `activeAt`

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/alerts'
```

Tìm `labels`/`state=pending|firing`, `activeAt`, `value`. Nếu `activeAt` bị đổi từ 10:02 thành 10:04, đó là bằng chứng instance trước đã reset/đổi identity (hoặc state restoration/reload ảnh hưởng), không đơn giản “Prometheus quên tính for”.

### 10.6. Không có `for`

Nếu `for` không khai hoặc bằng `0s`, alert có thể firing ngay **tại lần evaluation đầu tiên** mà expression trả element. Nhưng notification Alertmanager có thể đến muộn vì `group_wait`/routing/receiver, nên không lấy giờ nhận email làm giờ firing.

### 10.7. Alert evaluation chậm không tự cộng `for` chính xác

Nếu group interval 30s nhưng duration thường 45s, missed iterations có thể khiến thời điểm quan sát match đầu tiên trễ hoặc bỏ một số ticks. Dù `for` là duration từ `activeAt`, việc có/không có condition trong khoảng bị miss không được quan sát liên tục. Cần xem `missed_total` và `lastEvaluation`, không hứa “firing sau đúng 3m tính từ app failure”.

### 10.8. Rule time offset

Nếu group có `query_offset:2m`, biểu thức tại wall clock 10:05 có thể đánh giá **dữ liệu tại 10:03** (thay đổi theo version/semantics). `activeAt` và sự xuất hiện dữ liệu condition có thể trễ. Khi so Grafana current query với rule manager, phải đánh giá expression ở **cùng effective time**.

### 10.9. Alert tên giống nhưng nhãn khác là instance khác

```text
APIIsDown{job="api",instance="a",severity="critical"}
APIIsDown{job="api",instance="b",severity="critical"}
```

Hai instances có `activeAt` độc lập. Nếu A bị lỗi 5m còn B mới 1m, A có thể firing, B pending; không có một đồng hồ `for` chung cho toàn alertname.

### 10.10. Đừng nhìn Grafana dashboard làm nguồn state duy nhất

Grafana có thể query server khác, dùng step/offset khác hoặc hiển thị downsampled averages. Để chẩn đoán no-firing, query expression **trên chính Prometheus instance đang evaluate rule** và đọc API state cùng mốc UTC.

### 10.11. Alert expression có element value 0 vẫn active

```promql
up{job="api"} == 0
```

Với `up=0`, comparison kiểu filter giữ vector element có **sample value 0**. Rule coi element này active; **không cần** value >0.

Lỗi phổ biến:

```promql
up{job="api"} == bool 0
```

Với `up=1`, bool comparison có thể trả value 0 **nhưng vẫn là một element**; nếu dùng trực tiếp trong alert rule, nó cũng active và có thể firing sai. Dùng filter comparison `== 0` cho alert này.

### 10.12. Kiểm tra `for` bằng fixture, không chỉ bằng tắt service

Một testcase nên assert:

```text
t0 healthy: no firing
t1 first match: pending, no firing
t2 before for: still no firing
t3 at for threshold: firing
t4 recovery: inactive if keep=0
t5 new match: pending from zero
```

`promtool alert_rule_test` chỉ kiểm tra **firing alerts**, nên no-firing assertions không tự chứng minh trạng thái pending. Kết hợp `/api/v1/alerts`/`ALERTS` trong runtime lab khi cần xác minh đầy đủ.

## 11. Expression rỗng, stale, zero và no-data: lý do no-firing phổ biến nhất

### 11.1. Alert chỉ xuất hiện khi instant-vector result chứa element

Prometheus expression:

```promql
up{job="api"} == 0
```

trả:

- `up=0`: element matching.
- `up=1`: empty (condition false).
- `up` hoàn toàn **vắng**: empty (không có data để kết luận).

Hai trường hợp empty có ý nghĩa vận hành khác nhau. Phân biệt bằng query `up{job="api"}` và inventory targets.

### 11.2. Scrape fail khác target biến mất khỏi discovery

**Target còn discovered nhưng HTTP scrape fail:**

```text
up{job="api",instance="api-a"} = 0
```

**Target bị xóa khỏi service discovery hoặc mất label set:**

```text
up{job="api",instance="api-a"} có thể stale/biến mất
```

Do đó rule `up==0` không chắc phát hiện “mất cả một target” khi target biến mất khỏi discovery. Nên có expected-target inventory và no-data/target-count alert riêng.

### 11.3. `absent` dùng thế nào?

```promql
absent(up{job="api"})
```

Trả một element khi **không có bất kỳ `up{job="api"}` nào** ở thời điểm query, nhưng không bắt thiếu một instance cụ thể nếu các instances khác vẫn có data.

```promql
absent_over_time(up{job="api"}[10m])
```

Trả element khi không có samples nào trong khoảng 10m theo selector (xét staleness/range semantics). Không dùng `absent_over_time` thay thế kiểm tra `up=0` cho target vẫn được scrape nhưng lỗi.

### 11.4. Missing sample và stale marker khác nhau

Prometheus instant selector có **lookback delta**; khi một scrape thiếu sample nhưng chưa stale marker, query có thể chọn sample gần nhất còn phù hợp trong lookback. Một stale marker làm instant selector ngừng chọn sample cũ từ thời điểm stale.

Không suy “tại t=10:02 không có một sample mới” → “query instant tại 10:02 empty” nếu chưa xem lookback/stale semantics.

### 11.5. Range-vector window quá ngắn

```promql
rate(http_requests_total[1m]) > 100
```

Nếu scrape interval 60s, trong nhiều evaluation windows chỉ có **một sample** hoặc không đủ cho `rate`. Expression có thể empty, pending reset dù application thực có load cao.

Khắc phục đúng: chọn range đủ **ít nhất vài samples**, phù hợp cadence/jitter, rồi đo kết quả. Không tăng `for` vô hạn để che query input rỗng.

### 11.6. Lỗi nhãn trong selector

Ví dụ source:

```promql
up{job="api-server",namespace="prod"}
```

Rule:

```promql
up{job="api",namespace="production"} == 0
```

Metric có nhưng labels không match. Đọc actual `/api/v1/series` trong time scope nhỏ và `/api/v1/targets`, kiểm tra target relabeling, external labels, remote datasource; không tự đổi selector mù.

### 11.7. Query expression ghi trong file khác effective expression

Sửa `expr` trong Git nhưng chưa deploy/reload, Prometheus vẫn evaluate query cũ; Grafana chạy query mới sẽ cho kết quả khác. API Rules trường `query` là nguồn xác nhận expression đang chạy.

### 11.8. Zero traffic khi tính error ratio

```promql
sum by (job) (rate(http_requests_total{code=~"5.."}[5m]))
/
sum by (job) (rate(http_requests_total[5m]))
> 0.05
```

Nếu không traffic, denominator 0/missing, ratio có thể là NaN/empty/Inf tùy samples và labels. Không gọi empty result là “0% lỗi” khi thực chất dữ liệu không đủ. Test zero-traffic và có traffic tối thiểu:

```promql
(
  sum by (job)(rate(http_requests_total{code=~"5.."}[5m]))
  /
  sum by (job)(rate(http_requests_total[5m]))
  > 0.05
)
and on(job)
(
  sum by (job)(rate(http_requests_total[5m])) > 1
)
```

Đơn vị `>1` là requests/s trong ví dụ; điều chỉnh theo baseline. Nếu mục tiêu là phát hiện **zero traffic bất thường**, làm alert khác về expected traffic.

### 11.9. `or vector(0)` có thể che vấn đề

```promql
rate(http_requests_total[5m]) or vector(0)
```

Một fallback zero vô điều kiện có thể làm dashboard “xanh” ngay khi metric biến mất, hoặc tạo element không có labels gây alert logic sai. Chỉ dùng fallback khi semantics rất rõ; không lấy zero làm bằng chứng scrape đã thành công.

### 11.10. Sai loại metric/naming khi đổi histogram

Classic:

```promql
histogram_quantile(
  0.95, sum by (job, le) (rate(request_duration_seconds_bucket[5m]))
)
```

Native:

```promql
histogram_quantile(
  0.95, sum by (job) (rate(request_duration_seconds[5m]))
)
```

Nếu instrumentation mới chuyển sang native mà rule vẫn tìm `_bucket`, query có thể empty; rule **health=ok nhưng không firing**. Đọc `__name__` inventory và native histogram support/version, không coi empty result là latency thấp.

### 11.11. Recording rule phụ thuộc đang không có data

Alert:

```promql
job:http_requests:rate5m > 100
```

Nếu recording rule `job:http_requests:rate5m` chưa load hoặc chưa được evaluate thành công, alert phụ thuộc sẽ empty dù raw `http_requests_total` có data. Kiểm tra recording rule API, metric query và nhóm dependency; không chỉ kiểm tra alert group.

### 11.12. Quan sát data freshness

```promql
time() - timestamp(up{job="api"})
```

Đơn vị là **giây từ sample gần nhất được instant selector chọn**. Một phép so sánh freshness có ích nhưng phải biết lookback, timestamps từ exporters và stale markers; nếu series đã missing thì expression này cũng có thể empty, không trả “vô hạn”.

### 11.13. Query đúng thời điểm evaluation

Nếu rule group có `query_offset: 2m`, nó evaluate dữ liệu ở thời điểm lùi. Nếu Grafana show query tại “now”, có thể thấy element mà rule chưa thấy. Dùng `/api/v1/query?time=...` trên đúng process/time window/offset để tái hiện.

### 11.14. Khi không đủ data, phải chủ động báo data quality

Một hệ thống alerting tốt tách:

```text
ServiceDown       = target discovered, up=0
ServiceNotObserved = expected target/metric absent
RuleEngineUnhealthy = rule eval failures/missed
```

Không đòi một biểu thức `up==0` phát hiện mọi dạng lỗi monitoring, hoặc dùng `bool` để ép zero vì sẽ tạo false positives.

## 12. Label identity, pending reset, state restoration và HA

### 12.1. Identity quan trọng hơn tên rule

Hai alerts cùng `alertname` nhưng khác `instance` là hai instance khác nhau:

```text
APIIsDown{job="api",instance="api-a",severity="warning"}
APIIsDown{job="api",instance="api-b",severity="warning"}
```

Mỗi instance có `activeAt`/pending timer riêng. Nếu aggregator vô tình xóa `instance`, từ nhiều alerts thành một alert; ngược lại thêm nhãn unbounded tạo hàng nghìn instances và bão Alertmanager.

### 12.2. Lỗi dynamic label từ `$value`

**Sai**:

```yaml
- alert: APIQueueHigh
  expr: queue_depth{job="api"} > 100
  for: 10m
  labels:
    severity: warning
    current_depth: '{{ $value }}'
```

Khi `queue_depth` đổi 120→121→123, `current_depth` tạo **alert label set mới** mỗi evaluation; `for` có thể reset và không bao giờ đạt ngưỡng.

**Đúng**:

```yaml
- alert: APIQueueHigh
  expr: queue_depth{job="api"} > 100
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: 'Queue depth high on {{ $labels.instance }}'
    description: 'Current depth={{ $value }}'
```

Dynamic values thuộc **annotations**, labels nên chứa identity/routing dimensions ổn định.

### 12.3. Đừng chỉ nhìn labels trong Grafana

Source metric có `team="payments"` nhưng rule labels gán `team: platform` sẽ override theo Prometheus docs. Khi routing hoặc `activeAt` khác, so label set **sau rule processing** trong `/api/v1/alerts`, không chỉ raw metric labels.

### 12.4. Grouping đổi identity

```promql
sum(rate(http_requests_total{status=~"5.."}[5m])) > 10
```

Expression trên trả một alert tổng hợp không giữ `job`/`instance`. Nếu cần per-service:

```promql
sum by(job) (
  rate(http_requests_total{status=~"5.."}[5m])
) > 10
```

Nếu cần per-instance, dùng `sum by(job,instance)`. Không giữ `request_id` hoặc raw URL path trong alerts nếu chưa có cardinality budget.

### 12.5. Đổi severity/team có thể reset pending

Deploy đổi `severity: warning` → `severity: critical`. Final alert identity khác; rule/Alertmanager có thể coi là instance mới pending, alert cũ resolved. Test rollout phải bao gồm tên, labels, thời điểm reload và routing, không chỉ expression syntax.

### 12.6. HA replicas là hai rule evaluators

Prometheus HA A/B có thể cùng evaluate rule với một logical application label set:

```text
prometheus-a: APIIsDown{job="api",instance="api-a"}
prometheus-b: APIIsDown{job="api",instance="api-a"}
```

Nếu A/B gửi Alertmanager cùng final labels, Alertmanager có thể dedup; nếu mỗi replica gắn `replica=a/b` vào external labels mà không có thiết kế normalization, chúng có thể trở thành hai identities khác nhau.

Phải phân biệt **local Prometheus rule state**, **final labels Alertmanager nhận**, và **notification dedup behavior**.

### 12.7. Prometheus có cơ chế khôi phục `for` state sau outage

Prometheus server có các cờ tùy version:

```text
--rules.alert.for-outage-tolerance
--rules.alert.for-grace-period
```

Trong command-line docs hiện hành, các defaults có thể là **1h** và **10m**. Hai knobs hỗ trợ khôi phục pending `for` sau Prometheus outage; chúng **không** là `for`/`keep_firing_for` ở rule YAML và không phải Alertmanager `group_wait`.

### 12.8. Restart không nhất thiết luôn reset hoặc luôn giữ pending

Prometheus có thể phục hồi pending state nhờ các samples `ALERTS_FOR_STATE` và config flags, nhưng không thể bảo đảm khi outage quá dài, rule label identity đổi, data thiếu hoặc restore conditions không đáp ứng.

Do đó cả “mọi restart reset `for`” lẫn “`for` luôn giữ nguyên qua restart” đều sai để áp dụng phổ quát. Trong staging, test **đúng binary version, flags và outage durations**.

### 12.9. `ALERTS_FOR_STATE` khác `ALERTS`

Prometheus dùng synthetic `ALERTS_FOR_STATE` để hỗ trợ persistence/restore thời điểm `for` theo implementation:

- `ALERTS`: các alert instances pending/firing mà rule hiện tạo.
- `/api/v1/alerts`: snapshot active state và `activeAt`.
- `ALERTS_FOR_STATE`: dữ liệu hỗ trợ restoration, **không phải notification log** và không nên dùng như nguồn duy nhất để xem pending hiện tại.

### 12.10. Rule reload cũng cần test state

Prometheus có cơ chế update groups khi reload. Nếu expression, group interval, labels, query_offset hoặc group config đổi, rule state có thể được giữ/chuyển khác theo implementation. Đừng thay nhiều tham số trong một rollout rồi khẳng định biết nguyên nhân reset pending. Test một thay đổi tại một thời điểm trên canary.

### 12.11. Local labels khác external labels

`external_labels` có thể được gắn khi gửi alerts ra Alertmanager/remote systems, nhưng không nhất thiết xuất hiện trong local metric query. Khi so identity, ghi:

```text
Metric labels at evaluation:
Rule output labels:
Prometheus external labels:
Alertmanager received labels:
```

Thiếu một trong bốn lớp có thể khiến người vận hành hiểu nhầm hai alerts là cùng hoặc khác nhau.

### 12.12. Hai instances lỗi lệch thời gian

Với `for:3m` và evaluation 1m:

```text
api-a first match at t2 → firing t5
api-b first match at t4 → firing t7
```

Ở t5, A firing và B pending là trạng thái **đúng**. Không gọi B “kẹt pending” khi nó mới active 1 phút.

### 12.13. Chứng cứ label churn

```text
10:02: APIQueueHigh{instance="api-a",current_depth="121"}
10:03: APIQueueHigh{instance="api-a",current_depth="123"}
```

Alertname giống nhưng identity khác. Sửa labels rồi theo dõi `activeAt` ổn định qua `for`. Tăng `for` chỉ làm vấn đề tệ hơn.

## 13. Recording-rule dependencies và query offset

### 13.1. Dependency qua recorded series

```yaml
groups:
  - name: api-recording
    interval: 30s
    rules:
      - record: job:api_errors:rate5m
        expr: |
          sum by(job) (
            rate(http_requests_total{code=~"5.."}[5m])
          )

  - name: api-alerts
    interval: 30s
    rules:
      - alert: APIErrorsHigh
        expr: job:api_errors:rate5m > 20
        for: 5m
```

Alert có thể healthy nhưng inactive nếu recording metric chưa tồn tại, đang delayed hoặc stale.

### 13.2. Quy trình điều tra

```promql
http_requests_total{job="api"}

job:api_errors:rate5m

job:api_errors:rate5m > 20
```

Nếu raw metric có data, recorded metric vắng → điều tra recording rule load/evaluation/append. Nếu recorded metric có data nhưng comparison empty → xem threshold/time/labels. Nếu expression có element nhưng alert pending → kiểm tra `for`/identity.

### 13.3. Không dựa vào thứ tự giữa groups

Rules trong cùng group chạy tuần tự, nhưng **không** giả định two independent groups chạy một thứ tự cố định tại cùng wall clock tick. Nếu alert group chạy trước recording group, nó có thể thấy sample cũ; cần thiết kế dependency, interval và query offset theo dữ liệu thực.

### 13.4. Query offset có tradeoff

```yaml
groups:
  - name: api-alerts
    interval: 30s
    query_offset: 1m
    rules:
      - alert: APIErrorsHigh
        expr: job:api_errors:rate5m > 20
        for: 5m
```

Offset giúp đợi dữ liệu remote/scrape/recording đến, nhưng **tăng detection và recovery latency**. Không bật offset quá lớn chỉ để test PASS.

### 13.5. Global rule query offset

Các release hiện hành có `global.rule_query_offset` làm default, per-group `query_offset` override. Khi hai groups có kết quả khác nhau, kiểm tra effective offsets qua API/config đang load.

### 13.6. Scrape interval không bằng evaluation interval

```text
Scrape every 60s
Recording every 30s
Alert group every 30s
```

Một số evaluations sẽ thấy cùng sample cũ; `rate(...[1m])` có thể không đủ 2 samples. Không giảm evaluation interval xuống 1s để “làm rate cập nhật nhanh” nếu input chỉ được scrape mỗi 60s.

### 13.7. Recording rule mới không có lịch sử tự nhiên

Rule mới chỉ tạo recorded samples từ lần evaluation đầu tiên; không tự backfill 30 ngày lịch sử. Dashboard query nhiều ngày có gap trước deployment là điều dự kiến, không chứng minh rule chưa load.

### 13.8. Output limit có thể làm recorded metric biến mất

Group `limit` vượt khiến output bị discard và health=err. Chỉ tăng limit khi biết nguyên nhân cardinality; nếu không, rule có thể đưa hàng triệu series vào TSDB.

### 13.9. Same-group dependency cũng có chi phí

Rules trong cùng group chạy tuần tự và cùng evaluation timestamp theo docs; một chain nhiều expensive computations làm total group duration tăng. Cân đối sequential dependency và group interval, không tách bừa sang groups rồi mong kết quả luôn đồng bộ.

### 13.10. Rule name là data contract

Thay expression raw bằng recorded series `job:api_errors:rate5m` làm nó thành metric mới, có naming, labels, evaluation interval, freshness riêng. Test recording output trước khi chuyển alert và dashboards, không để alert trỏ tên chưa sinh.

### 13.11. `for` bắt đầu theo recorded condition

Nếu recording metric đến trễ một phút, onset pending có thể trễ tương ứng; `for:5m` tính từ **first matching evaluation** của alert chứ không từ event gốc trong app.

### 13.12. Đo freshness của recorded sample

```promql
time() - timestamp(job:api_errors:rate5m)
```

Unit seconds; nếu recorded series stale, expression này có thể empty. Kết hợp `lastEvaluation` và missed/errors counters để phân biệt no-data với delayed data.

## 14. Đã firing nhưng không có notification: đó là nhánh Alertmanager

### 14.1. Chốt Prometheus state trước

Nếu:

```promql
ALERTS{alertname="APIErrorsHigh",alertstate="firing"}
```

trả một element value 1, rule đã qua lớp `for`. Lỗi tiếp theo phải được xem ở alert sender/Alertmanager; **không giảm threshold hoặc xóa `for`** để “ép gửi email”.

### 14.2. Prometheus có Alertmanager endpoint nào?

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/alertmanagers'
```

Kiểm tra active/dropped endpoints và kết nối DNS/host/port, scheme, TLS/auth/tenant, network policy, path prefix. Một Alertmanager unreachable có thể khiến rule firing mãi mà notification không đến.

### 14.3. Alertmanager có nhận alert?

```text
GET http://alertmanager-lab:9093/api/v2/alerts
GET http://alertmanager-lab:9093/api/v2/alerts/groups
```

Nếu Alertmanager thấy alert, tiếp tục kiểm tra routing/silences/inhibition/group timing. Nếu không, xem Prometheus alert sender queue/backoff/failures/logs, đặc biệt khi Prometheus HA replicas dùng external labels khác.

### 14.4. Bốn loại thời gian dễ nhầm

| Tham số | Lớp | Chức năng |
|---|---|---|
| `for` | Prometheus | Điều kiện phải tồn tại bao lâu mới firing |
| `keep_firing_for` | Prometheus | Giữ firing sau khi condition false |
| `group_wait` | Alertmanager | Chờ trước notification đầu trong group |
| `group_interval` / `repeat_interval` | Alertmanager | Lịch cập nhật/lặp notification |

Chúng không cộng thành một SLA cố định. Alertmanager scheduler, retries, receiver latency, dedup và silence/inhibit cũng tác động.

### 14.5. Silence/inhibited không phải rule failure

Một alert đang firing có thể bị suppress bởi:

- Silence matching `alertname`/`team`/`severity`.
- Inhibition do một alert upstream (ví dụ cluster unavailable).
- Mute/active time intervals.
- Grouping và dedup theo route.

Kiểm tra Alertmanager APIv2 flags/group và config; không tắt silence production để test trừ khi có thẩm quyền/quy trình phê duyệt.

### 14.6. `group_wait` có thể che firing ngắn

Alert firing 20s rồi resolved, `group_wait=30s`: có thể **không có firing notification nào** dù rule hoạt động đúng. Đây là behavior chủ đích để tránh bão thông báo từ transient failures.

### 14.7. Labels route sai

`severity=page` nhưng route matcher chỉ nhận `severity=critical`; alert sẽ đi route khác/default hoặc không đến receiver bạn kỳ vọng. So **final labels** trong Alertmanager, không chỉ source labels của PromQL.

### 14.8. HA dedup

Hai Prometheus HA replicas có thể cùng gửi cùng logical alert. Nếu final labels giống theo thiết kế Alertmanager, dedup có thể tạo một notification; nếu labels khác, có thể xuất hiện hai alerts/notifications. Phải test expected behavior theo HA architecture, không đếm số emails thay cho số firing alerts.

### 14.9. Receiver HTTP 200 không chứng minh người nhận đã xem

Webhook HTTP 200 cho biết receiver xử lý request ở một tầng; Slack/email/pager có thể có downstream queue/rate limit hoặc user ack chưa xảy ra. Với SLO notification delivery, cần bằng chứng đến kênh nhận/ack phù hợp.

### 14.10. Test an toàn qua sink

Trong lab, route alert đến HTTP notification sink nội bộ:

```text
received_at_utc
alertname / labels / groupKey
status firing|resolved
startsAt / endsAt
receiver
webhook HTTP status
```

Không gửi synthetic alerts vào Alertmanager production, không log PII/secrets. Đó là test integration, **không** thay thế Prometheus rule unit test.

## 15. Runbook A: rule không được nạp

### 15.1. Điều kiện kích hoạt

Rule có trong Git/ConfigMap, `promtool check rules` PASS nhưng API `/api/v1/rules` của process dự kiến **không có rule**.

### 15.2. Bước A1 — xác nhận đúng instance

Ghi Prometheus URL, cluster/shard/replica, version, mode. Nếu query đi qua Service load balance, xác định backend request thực. Một replica có thể nạp còn replica khác chưa nạp.

### 15.3. Bước A2 — effective config

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/status/config'
```

Đọc `rule_files` (không chỉ nguồn Git); kiểm tra glob match filename/extension/thư mục **trên container filesystem**.

### 15.4. Bước A3 — kiểm tra mounted path

Trong môi trường được cấp quyền quản trị, kiểm tra file có tồn tại ở path mà Prometheus process nhìn thấy, symlink/UID permissions/ConfigMap mount và source-of-truth revision. Không sửa file khác trong production ngoài change process.

### 15.5. Bước A4 — kiểm tra syntax/config

```bash
promtool check rules /etc/prometheus/rules/api.yml
promtool check config /etc/prometheus/prometheus.yml
```

Chạy trên đúng files/container/version tương thích; không suy từ promtool trên laptop mà container đang load.

### 15.6. Bước A5 — kiểm tra reload

```promql
prometheus_config_last_reload_successful

prometheus_config_last_reload_success_timestamp_seconds
```

Với API:

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/status/runtimeinfo'
```

Đối chiếu rollout UTC, log parse/permissions và expected revision. Không bật lifecycle API công khai chỉ để reload.

### 15.7. Bước A6 — reload có kiểm soát

Sau khi sửa source-of-truth và validate, dùng mechanism được phê duyệt để trigger reload (SIGHUP hoặc `POST /-/reload` nếu đã bật). Chờ API Rules cho thấy exact group/file/name, kiểm tra health/lastEvaluation tiến lên.

### 15.8. Bước A7 — xác nhận không mất rule khác

Một thay đổi glob có thể khiến file cũ không match nữa. So inventory rule groups trước/sau và CI expectations; không chỉ xem một rule mới xuất hiện.

### 15.9. Rollback

Nếu config reload fail: xác định phiên bản cấu hình còn hiệu lực, rollback Git/ConfigMap theo quy trình và validate lại. Không xóa tệp rule đang dùng hoặc restart hàng loạt HA replicas cùng lúc.

### 15.10. Phân loại root cause

```text
RULE_NOT_FOUND
RULE_FILE_GLOB_MISMATCH
RULE_FILE_NOT_MOUNTED
RULE_PERMISSION_DENIED
RULE_SYNTAX_ERROR
RULE_UNSUPPORTED_VERSION
CONFIG_RELOAD_FAILED
WRONG_PROMETHEUS_INSTANCE
```

Mỗi loại nên có evidence (API, log, path, version) thay vì ghi chung “Prometheus bug”.

## 16. Runbook B: group/rule đánh giá chậm hoặc lỗi

### 16.1. Điều kiện kích hoạt

Rule có trong API, nhưng:

```text
health=err
lastError không rỗng
evaluationTime cao
group duration/interval gần hoặc trên 1
missed iterations tăng
recorded metric có gaps
```

### 16.2. Bước B1 — đo chính xác group

```promql
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds

increase(prometheus_rule_group_iterations_missed_total[15m])
```

Chọn `instance`/`rule_group` cụ thể, tránh sum qua HA replicas khiến bỏ mất một group bị chậm.

### 16.3. Bước B2 — kiểm tra failure Counter

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

Nếu >0, đọc `lastError`, logs và classify: timeout, max samples, many-to-many, template error, output limit hoặc append/storage issue. Nếu không lỗi nhưng duration cao, tập trung performance.

### 16.4. Bước B3 — identify expensive rule

Lấy `groups[].rules[].evaluationTime` và `lastEvaluation` qua API. Một group có 10 rules, 9 rules mỗi cái 1ms và một rule 20s cần tối ưu **rule 20s**, không mở rộng mọi rule.

### 16.5. Bước B4 — tái hiện bounded PromQL

Query expression ở đúng evaluation timestamp, giới hạn matcher/range vừa đủ, không chạy `query_range` hàng ngày/step=1s trên TSDB đang căng. Đối chiếu input series counts, regex, vector joins, subquery resolution và histogram buckets.

### 16.6. Bước B5 — kiểm tra saturation

```promql
rate(process_cpu_seconds_total[5m])
process_resident_memory_bytes
prometheus_tsdb_head_series
```

Kèm disk IO/PVC, Go GC, compaction, Grafana concurrent queries và recording outputs. Không tăng `--query.max-concurrency` hoặc `--rules.max-concurrent-evals` vô hạn để “đánh giá nhanh hơn”.

### 16.7. Bước B6 — sửa query, không che lỗi

Các hướng:

- Thu hẹp exact labels/job/namespace.
- Giảm unbounded dimensions upstream.
- Loại unnecessary `label_replace`/regex.
- Giảm subquery range/resolution quá dày.
- Dùng recording rules/aggregation theo đúng contract.
- Chọn group interval đủ theo thời gian thực của query.
- Scale/shard targets nếu saturation là giới hạn kiến trúc.

Không xóa `for` để alert firing trước khi rule kịp evaluate; đó không khắc phục missed ticks.

### 16.8. Bước B7 — so sánh trước/sau

Ghi duration p95/peak, ratio, missed count, failure count, CPU/RSS và recorded output labels. Test phải xác nhận behavior của alerts không đổi ngoài mục đích sửa.

### 16.9. Bước B8 — alert engine health

Áp dụng rule riêng giám sát failures/missed, lý tưởng được external observer/HA replica quan sát để không phụ thuộc cùng process đang lỗi.

### 16.10. Root cause categories

```text
QUERY_TIMEOUT
QUERY_TOO_MANY_SAMPLES
MANY_TO_MANY_MATCHING
RULE_GROUP_OUTPUT_LIMIT
RULE_EVALUATION_MISSED
QUERY_COST_CARDINALITY
QUERY_DEPENDENCY_DELAY
CPU_MEMORY_DISK_SATURATION
TSDB_APPEND_ERROR
```

## 17. Runbook C: healthy rule nhưng không chuyển firing

### 17.1. Điều kiện kích hoạt

Rule có mặt ở `/api/v1/rules`, `health=ok` và `lastEvaluation` tiến lên; nhưng không có firing alert theo expected incident.

### 17.2. Bước C1 — đọc chính `expr` đang chạy

Lấy `rules[].query` từ API, không từ file Git nếu chưa xác minh reload. Chạy query instant trên **đúng Prometheus evaluator** tại tương ứng `lastEvaluation`/`query_offset`.

### 17.3. Bước C2 — expression có element?

- **Empty:** kiểm tra selector, missing metric, stale target, range-window/scrape mismatch, recording dependency và unit/metric name.
- **Nonempty:** đọc `/api/v1/alerts` xem pending/firing, `activeAt` và label sets.
- **Query error:** quay lại Runbook B, đừng coi là condition false.

### 17.4. Bước C3 — nếu pending, tính `for` từ `activeAt`

Ví dụ first matching tick 10:02, `for:5m`, group interval 1m → firing sớm nhất 10:07 nếu liên tục match. Tại 10:06 pending vẫn **đúng**.

### 17.5. Bước C4 — pending reset?

So `activeAt` qua nhiều ticks; nếu reset:

- Metric mất/stale giữa chừng?
- Threshold dao động quanh ranh giới?
- Label dynamic như `current_value`?
- Rule reload/HA replica khác?
- Evaluation error/output limit?

Khắc phục đúng nguyên nhân trước khi đổi `for`.

### 17.6. Bước C5 — data quality

Đọc `up`, `scrape_samples_scraped`, `scrape_duration_seconds`, `/api/v1/targets` và expected discovery inventory. Một target bị **remove khỏi discovery** có thể khiến `up` biến mất chứ không thành `0`.

### 17.7. Bước C6 — recording dependencies và offset

Nếu alert dựa trên recorded metric, xác nhận recording rule load/health, sample freshness và group order/offset. Nếu source mới chuyển classic→native histogram, kiểm tra query name/type và warnings.

### 17.8. Bước C7 — label identity và HA

Đọc exact labels/`activeAt` từ API riêng của từng replica. Nếu user query qua LB, một request có thể nhìn state A, request sau state B, tạo cảm giác “pending reset”.

### 17.9. Bước C8 — ruling out Alertmanager

Nếu Prometheus **chưa firing**, Alertmanager không phải nguyên nhân rule chưa chuyển state. Chỉ khi Prometheus firing mà receiver vắng mới sang nhánh delivery.

### 17.10. Root cause categories

```text
EXPR_EMPTY
EXPR_BOOL_SEMANTICS
METRIC_MISSING_OR_STALE
SELECTOR_LABEL_MISMATCH
INSUFFICIENT_RANGE_SAMPLES
RECORDING_DEPENDENCY_NOT_READY
PENDING_FOR_NOT_ELAPSED
PENDING_RESET_DUE_TO_FLAP
PENDING_RESET_DUE_TO_LABEL_CHURN
STATE_RESTORE_RELOAD_EFFECT
WRONG_HA_REPLICA
```

## 18. Dashboard và alert tự giám sát rule manager

### 18.1. Dashboard phải có ba nhóm

| Nhóm | Metric/API | Câu hỏi |
|---|---|---|
| Load/reload | `prometheus_config_last_reload_successful`, runtimeinfo | Config gần nhất PASS không? |
| Rule inventory | `/api/v1/rules` | Rule/group/file có thật trên process? |
| Evaluation health | `prometheus_rule_evaluation_failures_total` | Lần đánh giá nào lỗi? |
| Evaluation timing | `prometheus_rule_group_last_duration_seconds`, `...interval_seconds` | Duration có sát deadline? |
| Missed ticks | `prometheus_rule_group_iterations_missed_total` | Có bỏ lỡ scheduled evaluations? |
| Alert state | `ALERTS{alertstate="pending"}`, `ALERTS{alertstate="firing"}` | Có instances nào pending/firing? |
| Source completeness | `up`, `scrape_samples_*`, recorded freshness | Expression có đủ data? |
| Resources | CPU, RSS, TSDB Head, disk | Query engine có bị resource pressure? |

Dashboard phải giữ nhãn `instance`/`cluster`/`replica` thích hợp. Không gộp HA replicas khiến instance lỗi bị che.

### 18.2. Panel group duration ratio

```promql
100 *
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

Unit **% evaluation budget**. Nếu hai metrics có labels khác nhau trong bản runtime, phải vector-match có căn cứ; không bỏ `rule_group` để ép group tất cả.

### 18.3. Cảnh báo evaluations bị bỏ lỡ

```yaml
groups:
  - name: prometheus-rule-health
    interval: 30s
    rules:
      - alert: PrometheusRuleGroupMissedEvaluations
        expr: |
          increase(
            prometheus_rule_group_iterations_missed_total{
              job="prometheus-self"
            }[15m]
          ) > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: 'Prometheus rule group bỏ lỡ evaluation'
```

Điều kiện 15m cho phép thấy recent missed counter increments, còn `for:5m` chống noise; điều chỉnh theo interval/SLO của group cụ thể.

### 18.4. Cảnh báo rule evaluation failures

Một rule khác trong `rules:` của group ở mục 18.3:

```yaml
      - alert: PrometheusRuleEvaluationsFailed
        expr: |
          increase(
            prometheus_rule_evaluation_failures_total{
              job="prometheus-self"
            }[15m]
          ) > 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: 'Prometheus ghi nhận rule evaluation failures'
```

Đây là **fragment**, không là file YAML độc lập; ghép vào group/validate bằng `promtool check rules` khi áp dụng.

### 18.5. Cảnh báo duration sát deadline

```promql
(
  prometheus_rule_group_last_duration_seconds
  /
  prometheus_rule_group_interval_seconds
) > 0.8
```

`0.8` là threshold minh họa, không là universal capacity limit. Dùng `for` và baseline phù hợp, xem cả missed counter và trend.

### 18.6. Cảnh báo config reload fail

```promql
prometheus_config_last_reload_successful{job="prometheus-self"} == 0
```

Comparison kiểu filter giữ element khi Gauge bằng 0, không cần `bool`. Nếu self metric biến mất vì process down, phải có external observer riêng.

### 18.7. Ratio recording rule

```yaml
groups:
  - name: rule-perf
    interval: 30s
    rules:
      - record: prometheus:rule_group_duration_interval:ratio
        expr: |
          prometheus_rule_group_last_duration_seconds
          /
          prometheus_rule_group_interval_seconds
```

Recording rule này lưu một series per group/instance, tăng chút ingest/cardinality. Không tạo một recording rule per raw dynamic alert label.

### 18.8. `absent` không biết expected group inventory

```promql
absent(prometheus_rule_group_last_duration_seconds)
```

phát hiện metric vắng **trong phạm vi selector**; không biết “group X bị xóa trong 500 groups”. Phải có expected inventory độc lập (Git/Operator/API snapshot) hoặc monitoring theo group selector cụ thể.

### 18.9. Self-monitoring có giới hạn

Prometheus rule engine sập thì có thể không tự evaluate cảnh báo về chính nó. External Prometheus/blackbox/HA observer giám sát `/-/ready`, scrape freshness, disk và Rule API; tránh điểm hỏng duy nhất.

### 18.10. Dashboard có thể tự làm rule chậm

Không refresh 50 panels mỗi giây với regex quét toàn TSDB khi rule engine đang quá tải. Dashboard troubleshooting nên dùng self metrics đã có, đúng selectors, range/step ngắn hợp lý và không gọi cardinality API heavy liên tục.

### 18.11. Điều kiện nghiệm thu dashboard

Operator phải xác định được:

- Process nào vừa reload, phiên bản config/last success?
- Rule/group/file có loaded không?
- Health/lastError/lastEvaluation là gì?
- Duration/interval và missed count hiện tại?
- Condition vector có match tại effective query time không?
- Alert instances nào pending/firing với `activeAt` nào?
- Alertmanager có nhận và gửi notification không?

## 19. Unit test: chứng minh expression, firing và giới hạn promtool

### 19.1. Một suite gồm bốn tầng

```text
CONFIG PARSE      → promtool check config
RULE PARSE        → promtool check rules
PROMQL/FIRING     → promtool test rules
RUNTIME & NOTIFY  → /api/v1/rules, /api/v1/alerts, Alertmanager lab
```

Một lần `promtool` PASS không chứng minh mounted file, reload, rule group query timeout, pending state runtime hoặc email đã gửi.

### 19.2. Các file ví dụ trong một lab độc lập

```text
lab/
├── prometheus.yml
├── api.rules.yml
└── api.rule-tests.yml
```

Đây là tên file trong ví dụ học tập. Không tạo chúng trong repository/module đang viết STEP4.

### 19.3. `api.rules.yml`

```yaml
groups:
  - name: api-health
    interval: 1m
    rules:
      - alert: APIIsDown
        expr: up{job="api"} == 0
        for: 3m
        labels:
          team: platform
          severity: page
        annotations:
          summary: 'API {{ $labels.instance }} is down'
```

### 19.4. `api.rule-tests.yml` với hai đợt lỗi

```yaml
rule_files:
  - api.rules.yml

evaluation_interval: 1m

tests:
  - name: down-pending-firing-recover-and-repeat
    interval: 1m
    input_series:
      - series: 'up{job="api",instance="api-a:8080"}'
        # t=0..11m, mỗi token là một phút
        values: '1 1 0 0 0 0 1 1 0 0 0 0'

    alert_rule_test:
      # t=0: healthy
      - eval_time: 0m
        alertname: APIIsDown
        exp_alerts: []

      # t=2: pending, not firing
      - eval_time: 2m
        alertname: APIIsDown
        exp_alerts: []

      # t=4: still pending
      - eval_time: 4m
        alertname: APIIsDown
        exp_alerts: []

      # t=5: firing (first matching at t2 + 3m)
      - eval_time: 5m
        alertname: APIIsDown
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              team: platform
              severity: page
            exp_annotations:
              summary: 'API api-a:8080 is down'

      # t=6: recovered, no grace
      - eval_time: 6m
        alertname: APIIsDown
        exp_alerts: []

      # t=8: new pending period
      - eval_time: 8m
        alertname: APIIsDown
        exp_alerts: []

      # t=11: second firing
      - eval_time: 11m
        alertname: APIIsDown
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              team: platform
              severity: page
            exp_annotations:
              summary: 'API api-a:8080 is down'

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

### 19.5. Kiểm tra offline

```bash
promtool check rules api.rules.yml
promtool test rules api.rule-tests.yml
```

Đảm bảo `promtool` cùng/compatible release Prometheus server. Exit code nonzero = failed unit test/config check, không được bỏ qua trong CI.

### 19.6. `exp_alerts: []` không chứng minh pending

At t2: empty expected firing alerts, dù alert **pending**. At t6: cùng empty expected, alert **inactive**. Vì vậy `alert_rule_test` chỉ assert **firing alerts**, không là nguồn chứng minh pending. Muốn biết pending, dùng `/api/v1/alerts` hoặc `ALERTS{alertstate="pending"}` trong runtime.

### 19.7. Fixture phục hồi trước firing

Một trường hợp khác:

```text
t0=1
t1=0 → pending
t2=0 → pending
t3=1 → inactive
t4=0 → pending mới
t5=0 → pending
t6=0 → pending
t7=0 → firing
```

Test t3/t6 no firing và t7 firing. Nó bắt lỗi khi code vô tình cộng thời gian pending giữa hai đợt lỗi.

### 19.8. Missing/stale trong promtool

Theo tài liệu official unit testing:

```text
_     = missing sample
stale = staleness marker
1+0x3 = 1 1 1 1
```

`_` không nhất thiết làm instant vector rỗng ngay vì lookback; `stale` làm selector không tiếp tục lấy dữ liệu đã stale. Dùng `promql_expr_test` tại từng eval_time để xác định actual condition.

### 19.9. Test dynamic alert labels

Làm test staging với `current_depth: '{{ $value }}'` trong rule labels và input Gauge đổi mỗi phút. Pending có thể liên tục reset; sau đó chuyển dynamic value sang annotations, kiểm chứng firing timeline trở lại. Đừng làm test này trên alert production đang page.

### 19.10. Test slow rules không thể chỉ chạy promtool

promtool test rules hoạt động trên input nhỏ, có thể PASS trong khi production expression timeout khi phải scan 10 triệu samples. Muốn nghiệm thu performance cần staging load/capacity tests, group duration/missed counters và metrics CPU/RAM/IO.

### 19.11. Test group.limit có kiểm soát

Trong lab riêng, đặt output limit rất nhỏ và input tạo ít alerts hơn vài chục để thấy error; không tạo hàng triệu series. Kỳ vọng error/active state behavior cần xác minh runtime/API với đúng version.

### 19.12. CI acceptance matrix

```text
RULE_SYNTAX             PASS
PROMQL_EXPECTED_OUTPUT  PASS
FIRING_TIMELINE_TEST    PASS
RULE_LOADED_RUNTIME     NOT_RUN
RULE_EVALUATION_HEALTH  NOT_RUN
PENDING_STATE_RUNTIME   NOT_RUN
ALERTMANAGER_RECEIPT    NOT_RUN
NOTIFICATION_DELIVERY   NOT_RUN
OVERALL                 UNIT_TESTS_ONLY
```

Không ghi “end-to-end PASS” khi mới kiểm tra file YAML và synthetic PromQL.

## 20. Lab an toàn: tái hiện cả ba nhánh sự cố

> **Chỉ dùng môi trường lab/staging được cấp quyền.** Không làm dừng production workload, không bật `--web.enable-lifecycle` trên mạng công cộng, không tạo query cố ý gây OOM, không xóa TSDB/WAL và không gửi notification tới on-call thật. Nếu không có Prometheus lab, có thể làm **dry-run** bằng input/output giả định; kết quả phải ghi `SIMULATED` hoặc `NOT_RUN`, không báo PASS runtime.

### 20.1. Kiến trúc lab tối thiểu

```mermaid
flowchart LR
  E["Mock API exporter"] --> P["Prometheus server lab"]
  P --> Q["API /rules /alerts /query"]
  P --> M["Self /metrics: rule duration/failures/missed"]
  P --> AM["Alertmanager lab (optional)"]
  AM --> W["Internal webhook sink"]
  Q --> R["Báo cáo lab"]
  M --> R
  W --> R
```

Prometheus lab có quyền đọc API/metrics; dùng `mock-exporter.lab:9200` làm target HTTP không chứa dữ liệu thật.

### 20.2. Chuẩn bị

- Prometheus server mode, ghi `prometheus --version`.
- `promtool` tương thích, ghi `promtool --version`.
- Mock exporter lab trả `/metrics`; có cách **ngắt/khôi phục chỉ ở lab**.
- Self scrape job Prometheus để có `prometheus_rule_*` và reload metrics.
- Một group ghi nhận alert `APIIsDown`.
- Alertmanager lab + webhook sink nếu muốn thử notification.
- Truy cập logs và labels của **đúng** instance.

### 20.3. Prometheus lab config

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]
  - job_name: api
    static_configs:
      - targets: ["mock-exporter.lab:9200"]
```

Trong container, `127.0.0.1` trỏ đúng Prometheus process chỉ khi có network namespace phù hợp. Nếu không, dùng một host/service cụ thể trên mạng lab; không bắt mọi topology giống nhau.

### 20.4. Rule lab

```yaml
groups:
  - name: api-health
    interval: 1m
    rules:
      - alert: APIIsDown
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: warning
          team: lab
        annotations:
          summary: 'Mock API {{ $labels.instance }} is down'
```

Lưu dưới path được `rule_files` match, ví dụ `/etc/prometheus/rules/api.yml` trong lab. Không ghi/đọc bất kỳ file nào ngoài phạm vi STEP4 của bài đang biên soạn — phần này chỉ là hướng dẫn cho học viên thực hành riêng.

### 20.5. Bước 1 — kiểm tra syntax

```bash
promtool check config /etc/prometheus/prometheus.yml
promtool check rules /etc/prometheus/rules/api.yml
```

Expected cả hai exit 0. Nếu không, sửa YAML/schema trong lab trước khi thử runtime.

### 20.6. Bước 2 — xác nhận source healthy

```bash
curl -G 'http://prometheus-lab:9090/api/v1/query' \
  --data-urlencode 'query=up{job="api"}'
```

Expected `up{job="api",instance="mock-exporter.lab:9200"}=1`. Nếu `up` rỗng, đã là bài toán discovery/mount, không được tiếp tục coi stop exporter sẽ tạo `up=0`.

### 20.7. Bước 3 — thử nhánh “rule không được nạp”

Trong **lab config copy riêng**, chủ ý đặt `rule_files` glob vào một path **không match** (ví dụ đổi `*.yml` thành `*.yaml` trong khi file là `api.yml`). Reload có kiểm soát theo mechanism lab.

Expected:

- `/api/v1/status/config` cho thấy pattern mới (nếu reload config thành công).
- `/api/v1/rules` **không còn APIIsDown** nếu glob không match.
- `promtool check rules /etc/.../api.yml` riêng vẫn có thể PASS.

Điểm học tập: syntax PASS không chứng minh load. Khôi phục glob và reload lại; xác minh rule xuất hiện trước các bước tiếp.

### 20.8. Bước 4 — thử YAML lỗi trong bản sao

Trong lab-only file, gây lỗi thụt dòng hoặc sai PromQL syntax, chạy `promtool check rules` để thấy nonzero. **Không** cần reload một file lỗi lên production để chứng minh. Nếu lab cho phép kiểm tra reload fail, chụp `prometheus_config_last_reload_successful=0` và last error logs, rồi rollback file.

### 20.9. Bước 5 — chụp loaded rules API

```bash
curl -fsS \
  'http://prometheus-lab:9090/api/v1/rules?type=alert'
```

Ghi `group/file/rule/query/health/lastEvaluation/evaluationTime`. Đây là **chứng cứ rule đã được nạp**.

### 20.10. Bước 6 — đo duration/interval baseline

```promql
prometheus_rule_group_last_duration_seconds

prometheus_rule_group_interval_seconds

prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

Đợi ít nhất vài evaluations để có số liệu; không suy một metric rỗng là duration=0. Ghi instance/group labels.

### 20.11. Bước 7 — kiểm tra missed/failure baseline

```promql
increase(prometheus_rule_group_iterations_missed_total[15m])

increase(prometheus_rule_evaluation_failures_total[15m])
```

Trong lab ổn định thường kỳ vọng không có failures/missed; nhưng khi process vừa start và không đủ historical samples, `increase` có thể empty. Ghi `NO_DATA` thay vì PASS giả.

### 20.12. Bước 8 — thử query-performance theo cách không gây quá tải

Chỉ quan sát một recorded query đơn giản có bounded labels/data, ví dụ trong lab:

```promql
sum by(job) (rate(prometheus_http_requests_total[5m]))
```

So duration trước/sau khi thêm một rule trong group ở lab, **không kỳ vọng** nó tự đủ nặng để tạo missed ticks. Để học nhánh chậm khi không có stress test an toàn, dùng **bảng dữ liệu giả lập**:

```text
Group interval 30s
Run durations  0.5s, 1s, 29s, 43s
Missed count   0, 0, 0, +1 (mô hình giả định)
```

Giải thích ratio và sự kiện miss; đánh dấu mô hình này `SIMULATED`, không báo đã gây missed evaluation trên Prometheus thực.

### 20.13. Bước 9 — thử source failure, không xóa target discovery

Ngắt HTTP mock exporter **nhưng vẫn giữ target trong scrape config**. Trước tiên query:

```promql
up{job="api"} == 0
```

Nó phải trả matching element; nếu target biến mất hẳn, thay đổi cách injection hoặc ghi nhánh `NO_DATA` riêng.

### 20.14. Bước 10 — chụp `activeAt` khi pending

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/alerts'
```

Ghi `state=pending`, `activeAt` và label set. Đó là mốc để tính `for:3m`, không phải lúc người test bấm stop exporter.

### 20.15. Bước 11 — xác minh firing

```promql
ALERTS{alertname="APIIsDown",alertstate="pending"}

ALERTS{alertname="APIIsDown",alertstate="firing"}
```

Trong lúc pending, expect pending series value 1, firing empty; sau khi condition match liên tục đủ `for` qua evaluations, expect firing series value 1 và API state `firing`.

### 20.16. Bước 12 — phục hồi trước threshold trong lần thử thứ hai

Khôi phục mock exporter sau khoảng 1–2 phút pending, **trước** t_first_match +3m. Expected: rule về inactive mà không firing. Nếu alert vẫn firing, xem actual first match, group interval, labels và effective rule `for` thay vì lập tức kết luận Prometheus sai.

### 20.17. Bước 13 — phục hồi sau firing

Khôi phục exporter sau khi đã firing; query `up=1`, expression `up==0` empty. Nếu không có `keep_firing_for`, rule về inactive tại evaluation không còn match. Alertmanager resolved/delivery có scheduling riêng; không kỳ vọng email đúng giây đó.

### 20.18. Bước 14 — thử discovery disappearance riêng

Trong lab tách biệt, bỏ mock target khỏi scrape config/discovery và quan sát `up{job="api"}` stale/absent. Rule `up==0` có thể không firing. Kiểm tra `absent_over_time` với window thích hợp và đưa requirement expected-target count vào test design.

### 20.19. Bước 15 — kiểm tra Alertmanager nếu có

```text
Prometheus /api/v1/alerts: firing
Alertmanager /api/v2/alerts: received
Webhook sink: received firing or intentionally suppressed
Prometheus after recovery: inactive
Alertmanager after recovery: resolved
Webhook sink: resolved if send_resolved/policy allows
```

Nếu thiếu Alertmanager lab, ghi `NOT_RUN`; một bài kiểm thử rules có thể kết thúc ở Prometheus API mà không giả vờ đã test notification.

### 20.20. Bước 16 — rollback và biên bản

Khôi phục cấu hình rule glob, mock exporter health, tránh để lab bắn alert tiếp tục. Không xóa TSDB đang hoạt động chỉ để “dọn lab” nếu không thuộc quy trình của môi trường test.

| Phép kiểm | Expected | Actual | Result |
|---|---|---|---|
| Rule match glob | Có trong `/api/v1/rules` | (Điền) | |
| Invalid glob | Rule không trong API | | |
| Invalid YAML | `promtool` nonzero | | |
| Reload status | PASS khi file valid | | |
| Rule health | ok khi query hợp lệ | | |
| Group duration ratio | Dưới budget lab | | |
| Missed evaluations | Không có trong test tải nhẹ | | |
| `up=0` | Expression trả element | | |
| Pending activeAt | First matching eval | | |
| Firing | `activeAt + 3m` theo ticks | | |
| Recovery | Inactive sau nonmatch tick | | |
| Missing discovery | Query `up==0` có thể empty | | |
| Alertmanager received | Nếu lab có kết nối | | |
| Notification | Theo policy sink | | |

### 20.21. Tiêu chí pass lab

Người học giải thích được:

- Syntax rule file PASS khác rule load PASS.
- Reload success khác rule-specific API inventory.
- Duration/interval ratio cao và missed Counter đo những thứ khác nhau.
- Health `err` không đồng nghĩa condition false.
- Query result có element quyết định pending; `for` tính từ `activeAt`.
- Missing/stale khác `up=0`.
- Rule firing khác notification delivered.
- Tất cả thao tác failure injection đều ở lab, không tác động production.

## 21. Hai mươi bài tập tình huống có lời giải

**Giả định:** các câu về Prometheus rule manager áp dụng **server mode**. Nếu đề cho `t0,t1,...`, mỗi bước là một **evaluation tick cách nhau 1 phút** và source data đã kịp ingest, trừ khi có ghi chú khác. Số liệu là giả định để luyện triage, không phải kết quả quan trắc ở production.

### 21.1. Bài 1 — promtool PASS nhưng rule không thấy

`promtool check rules /etc/prometheus/alerts/api.yaml` PASS. Prometheus `rule_files: ['/etc/prometheus/alerts/*.yml']`. API `/api/v1/rules` không có rule. Root cause đầu tiên?

**Lời giải:** glob `*.yml` **không match** file `api.yaml`. Sửa pattern/file extension trong source-of-truth, validate, reload an toàn và xác minh API Rules. Không thay `expr` hay `for` khi rule chưa nạp.

### 21.2. Bài 2 — YAML trong Git khác YAML trong container

Git có rule `APIIsDown`, ConfigMap đã được update nhưng `/api/v1/status/config` trên server A vẫn chỉ tới `/etc/prometheus/rules/old/*.yml`. Kỹ sư cho rằng “Prometheus cache query sai”. Kết luận?

**Lời giải:** chưa có bằng chứng rule được process A load. Kiểm tra mounted files/Operator selector, rule_files effective path và config reload/revision. Query engine không có trách nhiệm auto-load một file nằm ngoài patterns.

### 21.3. Bài 3 — reload status=0

Sau `POST /-/reload` trong lab, `prometheus_config_last_reload_successful=0`. Prometheus vẫn trả `up=1`. Có thể coi rule mới đã nạp?

**Lời giải:** **không**. `up=1` chứng minh self-scrape HTTP thành công, không phải config reload. Xem logs/`promtool`/effective config/rules, sửa root cause rồi reload lại.

### 21.4. Bài 4 — hai HA replicas khác rule inventory

Prometheus A có `APIIsDown`, B không có. Một dashboard qua Service đôi khi thấy rule, đôi khi mất. Có phải bug rule state flapping?

**Lời giải:** trước tiên nghi **HA config/reload drift hoặc load balancer**. Query trực tiếp A/B và so `/api/v1/rules`, reload timestamps, rule file mounts và revisions. Không chỉnh alert threshold khi inventory chưa đồng bộ.

### 21.5. Bài 5 — API health=ok, alert không firing

`/api/v1/rules` trả `APIIsDown health=ok` và `alerts:[]`. Biểu thức `up{job="api"}==0` query trên đúng server trả empty. Có nghĩa rule engine lỗi?

**Lời giải:** **không nhất thiết**. Evaluation có thể thành công nhưng condition false hoặc source metric missing. Phải query `up{job="api"}` và `/api/v1/targets`, phân biệt `up=1` với `up` absent. Health=ok không là bằng chứng condition true.

### 21.6. Bài 6 — ratio duration/interval

Một group có last duration 27s và interval 30s. Ratio và rủi ro?

**Lời giải:** `27/30=0,9`, dùng 90% budget. Chưa tự chứng minh missed tick, nhưng sát deadline, cần xem `prometheus_rule_group_iterations_missed_total`, duration trend và resource/query cost.

### 21.7. Bài 7 — group đánh giá 45s mỗi 30s

Prometheus rule group interval 30s, một lần evaluate kéo dài 45s. Theo docs, scheduled ticks kế tiếp có thể ra sao?

**Lời giải:** nếu group chưa xong khi đến tick kế, Prometheus **bỏ lỡ evaluation** thay vì chạy chồng không giới hạn; missed Counter tăng. Recording outputs có thể có gaps. Sửa query/capacity hoặc cân nhắc interval phù hợp, không tắt `for` như giải pháp.

### 21.8. Bài 8 — Counter missed=100

`prometheus_rule_group_iterations_missed_total=100` nhưng trong một giờ gần đây nó không tăng. Kỹ sư đặt alert raw `metric>0`. Phù hợp?

**Lời giải:** không cho cảnh báo sự kiện mới vì Counter tích lũy từ lúc process chạy; dùng `increase(...[15m])>0` hoặc rate theo window phù hợp. Raw >0 sẽ báo động mãi kể cả không còn missed ticks.

### 21.9. Bài 9 — group.limit=100, result 3000 alerts

Rule expression trả 3.000 instances, group `limit:100`. Kỹ sư nghĩ Prometheus chọn ngẫu nhiên 100 alerts để gửi. Đúng?

**Lời giải:** **không**. Theo docs, vượt limit làm **discard result của rule** và với alerting rule active/pending states có thể bị clear; evaluation được ghi là error. Cần sửa high-cardinality query/labels hoặc budget limit có kiểm soát, kiểm tra `lastError`.

### 21.10. Bài 10 — nhiều query errors nhưng alert không firing

`prometheus_rule_evaluation_failures_total` tăng, `lastError` là many-to-many matching. Có nên coi alert expression false?

**Lời giải:** **không**. Đây là **evaluation failure**, không phải successful empty vector. Xác minh join uniqueness và correct labels, test PromQL trong lab. Có alert rule engine health để không bỏ qua mất khả năng giám sát.

### 21.11. Bài 11 — first match và `for`

Rule `for:4m`, interval 1m. First matching evaluation ở 10:03; condition true liên tục sau đó. Firing sớm nhất khi nào?

**Lời giải:** **10:07** (10:03+4m). Tick 10:03 chỉ bắt đầu pending; không thể gọi 10:06 firing vì đã có “4 bad samples”.

### 21.12. Bài 12 — pending bị reset

`for:3m`, matching t1–t2, false t3, matching lại t4–t7. Expected first firing?

**Lời giải:** **t7**, vì đợt pending trước reset ở t3. `keep_firing_for` (nếu có) cũng không áp dụng cho alert **chưa từng firing**.

### 21.13. Bài 13 — dynamic `$value` label

Rule `queue_depth>100` luôn true 20 phút, nhưng label `current_depth: '{{ $value }}'` thay mỗi phút. Vì sao không firing dù `for:5m`?

**Lời giải:** final alert identity đổi theo value, có thể tạo instance mới và reset pending. Di chuyển `$value` vào annotations, giữ labels ổn định, test lại `activeAt` qua ticks.

### 21.14. Bài 14 — sai `bool`

`up{instance="api-a"}=1`. Alert expression `up{instance="api-a"} == bool 0` có thể active không?

**Lời giải:** **có**. Bool comparison tạo element value 0 cho healthy target; Prometheus coi mọi returned vector elements là active, bất kể sample value. Dùng `up==0` filter comparison, không `bool`.

### 21.15. Bài 15 — target bị xóa khỏi discovery

Kubernetes Service thay đổi, `up{job="api",instance="old"}` trở stale/absent. Rule `up{job="api"}==0` không firing. Có thể kết luận service khỏe?

**Lời giải:** **không**. Target không còn discovered có thể khiến `up` **biến mất**, không thành 0. Cần expected-target inventory/no-data alert riêng, tách khỏi scrape-failed condition.

### 21.16. Bài 16 — rate 1m, scrape interval 60s

Alert `rate(http_requests_total[1m])>100` healthy nhưng luôn empty. Tại sao?

**Lời giải:** nhiều windows không chứa đủ hai mẫu cho `rate`, nhất là có jitter/missing scrapes. Tăng range window hợp lý so với scrape interval, kiểm tra input series và use `promql_expr_test` tại ticks, không chữa bằng hạ `for`.

### 21.17. Bài 17 — recording dependency vắng

`http_requests_total` có dữ liệu, nhưng `job:api_errors:rate5m` không xuất hiện. Alert `job:api_errors:rate5m>20` không firing. Nên kiểm tra gì đầu tiên?

**Lời giải:** recording rule **đã load, health ok, lastEvaluation tiến, output limit không vượt, source labels đúng và append thành công** chưa. Chỉ sau khi recorded series có dữ liệu mới debug threshold/`for` của alert phụ thuộc.

### 21.18. Bài 18 — query offset

Ở wall clock 10:05 source error rate vừa tăng mạnh. Alert group đặt `query_offset:2m`. Vì sao query Grafana “now” có breach còn rule vẫn inactive?

**Lời giải:** rule có thể evaluate dữ liệu ở **10:03** chưa breach; first matching eval sẽ trễ. Query đúng effective evaluation timestamp/offset; cân bằng detection latency với data arrival lag thay vì tắt offset mù.

### 21.19. Bài 19 — Prometheus firing, email không đến

`ALERTS{alertname="APIIsDown",alertstate="firing"}=1`; Alertmanager API có alert nhưng silence team=platform đang active. Có phải rule chưa hoạt động?

**Lời giải:** **không**. Rule đã firing, Alertmanager có thể cố ý suppress notification theo silence. Kết quả phân lớp: RULE_STATE=PASS, ALERTMANAGER_RECEIPT=PASS, NOTIFICATION=EXPECTED_SUPPRESSED. Đừng sửa `expr`/`for` để chữa silence.

### 21.20. Bài 20 — restart khi pending

Rule `for:30m`, Prometheus restart sau 15m pending. Một người khẳng định `for` chắc chắn reset; người khác khẳng định chắc chắn tiếp tục từ phút 15. Ai đúng?

**Lời giải:** không người nào được khẳng định tuyệt đối. Prometheus có cơ chế `ALERTS_FOR_STATE` và flags `--rules.alert.for-outage-tolerance`, `--rules.alert.for-grace-period`; behavior tùy version, outage duration, persisted state và rule labels. Phải test đúng setup, ghi `activeAt` trước/sau restart, kiểm tra rule evaluation health.

### 21.21. Tình huống tổng hợp — ba lỗi nối tiếp

Một đội triển khai cảnh báo cho checkout API:

```text
Environment: staging
Prometheus: server mode, HA replicas A/B
Group: checkout-alerts, interval=30s
Alert: CheckoutErrorRateHigh
Expr: checkout:errors:rate5m / checkout:requests:rate5m > 0.05
for: 5m
Alertmanager: group_wait=30s, silence team=checkout active

T0: Git đã có rule; API /rules trên A không thấy, B thấy.
T1: A reload sau khi mount file, rule xuất hiện.
T2: API health=err; lastError=too many samples.
T3: Expression được tối ưu; health=ok, input recorded
    metric có lúc empty, alert chưa active.
T4: Recorded dependency ổn định, alert pending từ 10:02.
T5: 10:06 alert vẫn pending, 10:07 firing.
T6: Alertmanager có alert, nhưng Slack không nhận message.
```

**Yêu cầu:**

1. Vì sao T0 là lỗi load/HA drift chứ chưa là lỗi `for`?
2. Ở T2, vì sao không coi expression empty là condition false?
3. Khi health=ok ở T3 nhưng recorded metric missing, cần tìm nguyên nhân ở đâu?
4. Vì sao 10:06 pending vẫn hợp lệ?
5. Khi T6 không có Slack message, lỗi nào phù hợp nhất?
6. Đề xuất remediation và regression checks ở từng tầng.

**Lời giải mẫu:**

1. A/B rule inventory khác nhau. Kiểm tra rule file mount/glob/reload trên **A**, không chẩn đoán state cho rule chưa nạp.
2. `lastError=too many samples` là **query evaluation failure**: phải giảm range/cardinality/cost hoặc có budget hợp lý, không coi là successful false comparison.
3. Kiểm tra source raw metrics, recording rule load/health/lastEvaluation/output labels, group dependency/order/offset, scrape freshness và possible staleness.
4. `for:5m` bắt đầu từ `activeAt=10:02`, nên 10:06 mới được 4m; **10:07** là firing sớm nhất nếu match liên tục.
5. Alertmanager có alert và silence `team=checkout` đang active: notification có thể được **suppress đúng policy**, không phải Prometheus rule chưa firing.
6. Chuỗi kiểm chứng: (i) A/B cùng load rule revision, `/api/v1/rules` và reload metrics PASS; (ii) failures/missed counters ổn, duration/interval trong budget; (iii) recorded inputs đủ/ổn định, `expr` match; (iv) pending/activeAt/firing API đúng; (v) Alertmanager routing/silence/sink expected. Tạo regression fixtures cho matching/empty, threshold/for, HA labels và notification policy trong lab.

**Điều kiện pass:** xác định **từng lớp** và không dùng một thay đổi `for` để giải quyết load drift, timeout, missing recordings hoặc silence của Alertmanager.

## 22. Checklist vận hành, bảng tra cứu và tài liệu tham khảo

### 22.1. Kiểm tra trước triển khai

- [ ] Source-of-truth rules rõ ràng (Git/ConfigMap/Operator) và deployment revision được ghi lại.
- [ ] `rule_files` paths/globs trong cấu hình hiệu lực trỏ đúng **mounted files**, đúng extensions và namespace.
- [ ] Rule file có `groups`, group names unique trong file, rules/`expr` đúng cấu trúc.
- [ ] `promtool check config` và `promtool check rules` cùng release tương thích PASS.
- [ ] `promtool test rules` bao phủ healthy, bad input, trước firing, sau firing và recovery.
- [ ] Rule dependencies vào recorded series được ghi thành contract có tests.
- [ ] Labels/annotations đúng, không dùng `$value` làm nhãn động.
- [ ] Group `limit` không loại bỏ kết quả mong muốn; nếu đặt 0, cardinality đã được cân nhắc.
- [ ] `evaluation_interval`/group interval/query_offset phù hợp scrape/ingest latency.
- [ ] Đã review changes `for`/`keep_firing_for` so với SLO phát hiện/phục hồi.
- [ ] Có rollback plan cho file/reload/alert routing.
- [ ] Không bật lifecycle/admin API công khai hoặc cho CI post synthetic production alerts.

### 22.2. Kiểm tra nạp rule runtime

- [ ] Biết đúng **Prometheus server mode** và instance/shard/HA replica cần kiểm tra.
- [ ] `/api/v1/status/config` có đúng `rule_files` patterns sau rollout.
- [ ] Tệp được process nhìn thấy, readable, không bị ConfigMap/glob mismatch.
- [ ] Reload success metric cho **đúng process** là 1 và timestamp sau rollout.
- [ ] API `/api/v1/status/runtimeinfo`/logs không báo reload failed.
- [ ] `/api/v1/rules` có exact filename/group/rule name/query.
- [ ] Nếu HA, các replicas đã nạp cùng revision và không bị LB che drift.
- [ ] Không coi `up=1` hay `/-/healthy=200` là bằng chứng rule loaded/healthy.
- [ ] Khi sửa config lỗi, xác minh process vẫn chạy revision cũ nào và review rollback.

### 22.3. Kiểm tra evaluation health/performance

- [ ] `health` và `lastError` của rule đã được đọc.
- [ ] `lastEvaluation` tiến lên phù hợp group interval.
- [ ] `evaluationTime` và `prometheus_rule_group_last_duration_seconds` được quy về giây.
- [ ] Ratio `last_duration / interval` có baseline và budget; không chỉ nhìn một lần.
- [ ] `increase(prometheus_rule_group_iterations_missed_total[15m])` được kiểm tra.
- [ ] `increase(prometheus_rule_evaluation_failures_total[15m])` được kiểm tra.
- [ ] Rule-group output limit không khiến results/alert state bị discard.
- [ ] Query error do many-to-many, timeout, max samples, wrong types không bị gọi nhầm “condition false”.
- [ ] Query cost được xem xét theo label cardinality, range, subquery resolution, regex, joins và histograms.
- [ ] Có bức tranh CPU/RSS/TSDB Head/IO và concurrent query/rule workloads.
- [ ] Không tăng query concurrency hoặc group limit vô hạn khi resource budget chưa rõ.
- [ ] Khi tối ưu rule, test lại labels/recorded output/alert state để không đổi semantics.
- [ ] Nếu nhóm đánh giá missed, đã xem tác động lên recording gaps và `for` timeline.

### 22.4. Kiểm tra alert chưa firing

- [ ] Rule thực tế đã nạp, health ok và lastEvaluation gần đây.
- [ ] Expression được lấy từ API Rules chứ không chỉ bản YAML trong Git.
- [ ] Query expression chạy trên **đúng Prometheus process** và đúng evaluation timestamp/query offset.
- [ ] Đã phân biệt result **empty**, sample value 0 và error.
- [ ] Không dùng comparison `bool` trực tiếp gây false active alerts.
- [ ] Labels selectors khớp source data; có kiểm tra metric rename/relabeling.
- [ ] Với `rate`/`increase`, range chứa đủ samples so với scrape interval/jitter.
- [ ] Đã tách `up=0` (scrape failed) khỏi `up` absent (target removed).
- [ ] Có expected target inventory/no-data monitoring khi ứng dụng có thể biến mất khỏi discovery.
- [ ] Recorded dependency tồn tại, có sample mới và evaluation health tốt.
- [ ] Histogram classic/native naming/type phù hợp PromQL.
- [ ] `/api/v1/alerts` có pending/firing, `activeAt` và label sets đúng.
- [ ] `for` được tính từ first matching evaluation, không từ event/scrape timestamp tùy ý.
- [ ] Có kiểm tra pending reset do condition flap hoặc dynamic labels.
- [ ] `keep_firing_for` chỉ được hiểu cho alert đã firing.
- [ ] Có kế hoạch kiểm tra state restore/restart theo version/flags nếu incident liên quan outage.
- [ ] Không kết luận pending chỉ từ `promtool exp_alerts=[]`.

### 22.5. Kiểm tra notification

- [ ] Prometheus state **firing** đã được xác nhận trước khi debug delivery.
- [ ] `/api/v1/alertmanagers` cho thấy active Alertmanager endpoint phù hợp.
- [ ] Alertmanager APIv2 đã nhận alert với **final labels** đúng.
- [ ] Grouping, `group_wait`, `group_interval`, `repeat_interval` được hiểu riêng với `for`.
- [ ] Route matchers/receiver đúng team/severity.
- [ ] Silences, inhibition, mute/active time intervals được kiểm tra.
- [ ] HA dedup/external labels được xác minh.
- [ ] `send_resolved` và receiver notification policy được biết rõ.
- [ ] Delivery sink/webhook logs chứng minh notification đã/không đến đúng như expected.
- [ ] Không gọi intentionally silenced notification là rule evaluation failure.
- [ ] Không dùng SMS/Slack/PagerDuty production để test synthetic failure nếu chưa có change authorization.

### 22.6. Bảng tra cứu một trang

| Bạn nhìn thấy | Kiểm tra ngay | Hướng xử lý |
|---|---|---|
| Rule không có ở UI | `/api/v1/rules` đúng instance | Path/glob/mount/reload |
| Rule file hợp lệ nhưng API thiếu | `/api/v1/status/config` | Effective rule_files và deploy |
| Reload vừa fail | `prometheus_config_last_reload_successful`, logs | Sửa syntax/permissions, rollback |
| Rule health=unknown | LastEvaluation và startup/reload state | Chờ evaluation hợp lệ hoặc điều tra manager |
| Rule health=err | `lastError` và failures Counter | Query limit/timeout/matching/append |
| Duration gần interval | Group ratio, missed ticks | Tối ưu query, capacity |
| Missed iterations ↑ | `increase(...missed_total[15m])` | Group query đang quá chậm |
| Recording output không có | Source input + recording rule API | Dependency/query/limit/append |
| Alert luôn inactive | Query `expr` tại right timestamp | Labels/no-data/threshold |
| Alert pending mãi | `activeAt` qua các ticks | `for`/flapping/label churn |
| `up==0` không firing | `up` series tồn tại không | Target discovery vs failed scrape |
| Alert vừa firing rồi biến mất | Condition nonmatch, grace, rule error/limit | Tách recovery thật và engine fault |
| Alert firing nhưng email không | `/api/v1/alertmanagers`, Alertmanager API | Route/silence/inhibition/delivery |
| Restart khi pending | `ALERTS_FOR_STATE` và for restore flags | Test exact version/outage |
| Grafana báo breach, local rule không | Datasource/offset/eval timestamp | Query tại rule evaluator |

### 22.7. Sáu nguyên tắc không được nhầm

**1. File trên đĩa chưa phải loaded rule.** Dùng `rule_files`/reload/API inventory để chứng minh đã nạp; `promtool` chỉ kiểm tra tính hợp lệ của files được cung cấp.

**2. Healthy evaluation chưa phải true condition.** Một rule health=ok nhưng expression empty là hành vi bình thường; lỗi query health=err không phải condition false.

**3. Duration, missed và failures là ba tín hiệu khác nhau.** Duration/interval gần 1 cho thấy áp lực; missed Counter xác nhận bị bỏ tick; evaluation failure Counter báo lỗi thực thi.

**4. `for` theo `activeAt` của từng alert identity.** Metric missing, stale, condition flap, label đổi và restart/reload có thể làm tiến trình pending khác dự kiến.

**5. Recording input và query offset là một lớp riêng.** Alert có thể không match vì recorded metric chưa được sinh hoặc đến trễ, dù raw source khỏe.

**6. Prometheus firing không tương đương notification delivered.** Alertmanager nhóm, silence, inhibit, route và retry; xác định đúng lớp trước khi thay rule.

### 22.8. Tài liệu Prometheus chính thức

- [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule_files, syntax, group interval/limit/query_offset, execution order, rule evaluation delay và missed iterations.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, label/annotation templates, `ALERTS` pending/firing và tương tác với Alertmanager.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules` fixtures, `alert_rule_test` (firing), `promql_expr_test`, `_`/`stale` và thời gian.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `rule_files`, `evaluation_interval`, `rule_query_offset`, `scrape_configs` và Alertmanager discovery.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/healthy`, `/-/ready`, `/-/reload` và lifecycle API bảo vệ bởi flag.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/rules`, `/api/v1/alerts`, `/api/v1/status/config`, `/api/v1/status/runtimeinfo`, `/api/v1/alertmanagers` và queries.
- [Prometheus — PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant selector, range selector, staleness, lookback, offset.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): filter comparison vs `bool`, vector matching và grouping.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `absent`, `absent_over_time`, `timestamp`.
- [Prometheus — Prometheus command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--rules.alert.for-outage-tolerance`, `--rules.alert.for-grace-period`, query limits và query/rule concurrency flags.
- [Prometheus — promtool CLI reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`, `check rules` và `test rules`.
- [Prometheus — TSDB / Storage](https://prometheus.io/docs/prometheus/latest/storage/): storage behavior, recording-rule history và disk/TSDB pressure.

### 22.9. Alertmanager và source references

- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/): routing tree, `group_wait`, `group_interval`, `repeat_interval`, receiver, silence/inhibition và `send_resolved`.
- [Alertmanager — Alerts API](https://prometheus.io/docs/alerting/latest/alerts_api/): v2 alert payloads, `startsAt`/`endsAt` và client resend/resolve behavior.
- [Alertmanager — High availability](https://prometheus.io/docs/alerting/latest/high_availability/): HA dedup/notification log và các giới hạn.
- [Prometheus source — rules/group.go](https://github.com/prometheus/prometheus/blob/main/rules/group.go): Group evaluation metrics, missed ticks và `for` state restoration implementation; **xem đúng Git tag của binary đang chạy**.
- [Prometheus source — rules/alerting.go](https://github.com/prometheus/prometheus/blob/main/rules/alerting.go): `ALERTS`/`ALERTS_FOR_STATE`, active label identity, pending/firing state; source code có thể đổi theo release.
- [Prometheus mixin alerts](https://github.com/prometheus/prometheus/blob/main/documentation/prometheus-mixin/alerts.libsonnet): ví dụ alert rule evaluation failures/missed iterations, dùng để tham khảo thiết kế chứ không copy threshold vô điều kiện.

### 22.10. Các giới hạn cần ghi trong báo cáo

Nội dung tập trung vào **Prometheus server rule manager**. Với Prometheus Agent mode, Thanos Ruler, Mimir/Cortex ruler, Grafana-managed alerts hoặc managed-cloud engine, rule APIs, no-data behavior và state restoration có thể khác. Nếu environment có experimental query-cost/concurrent rule evaluations, kiểm tra release notes/config version trước khi dựa vào thứ tự hay metric details.

Một `promtool` test file PASS không thay thế kiểm tra ingestion thực, data freshness, performance under load hoặc Alertmanager end-to-end. Không gắn nhãn test runtime PASS khi chỉ tính thời gian trên giấy hoặc đọc ví dụ từ bài học.

**Kết luận:** Muốn chữa “rule không nạp, đánh giá chậm hoặc không firing”, hãy theo đúng thứ tự **đã load → evaluation khỏe → expression có element → pending đủ `for` → firing → Alertmanager nhận/gửi**. Mỗi bước phải có bằng chứng API, PromQL hoặc logs ở **đúng Prometheus process và timestamp**; sửa lớp gây lỗi, kiểm thử hồi quy và chỉ sau đó mới triển khai rộng.
