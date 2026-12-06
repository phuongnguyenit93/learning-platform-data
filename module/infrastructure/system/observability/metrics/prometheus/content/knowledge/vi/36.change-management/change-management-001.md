# Quản lý cấu hình, quy tắc và dashboard bằng Git

## 1. Tình huống: sửa rule trên Git, dashboard Grafana vẫn trỏ vào bản cũ

Một nhóm vận hành đang quản lý Prometheus bằng ba con đường:

- Kỹ sư A SSH vào máy, tự sửa `/etc/prometheus/prometheus.yml` để thêm một scrape job.
- Kỹ sư B chỉnh recording rule trong Git, nhưng không biết một dashboard đang sử dụng tên metric cũ.
- Kỹ sư C đổi panel trong Grafana UI và bấm Save; Pod Grafana bị tạo lại, dashboard được file provisioning ghi đè về phiên bản trong Git.

Khi một alert biến mất, không ai trả lời được **cấu hình nào đang thực sự chạy**, ai phê duyệt, lúc nào nạp vào runtime, và rollback bằng cách nào.

Giải pháp không dừng ở “đặt YAML trong Git”. Cần quy trình **desired state → kiểm tra → phê duyệt → triển khai → nạp runtime → kiểm chứng → rollback** bao phủ Prometheus, recording/alerting rules, Alertmanager và Grafana.

Bài thuộc chương **Quản lý thay đổi**, tiêu đề **“Quản lý cấu hình, quy tắc và dashboard bằng Git”**, nằm trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Phạm vi module từ thu thập chuỗi thời gian qua scrape, discovery/relabeling, PromQL, rules, TSDB tới Grafana, hiệu năng và cardinality. `SPECIAL_NOTE` do prime truyền rỗng; không có ràng buộc học thuật bổ sung.

### Mục tiêu

Người học sẽ:

1. Phân biệt Git **nguồn chân lý khai báo** với files đã deploy và cấu hình **đã được process nạp**.
2. Tạo layout repository phù hợp cho `prometheus.yml`, rule files/tests, Alertmanager config và Grafana dashboards JSON/provisioning.
3. Thiết kế quy ước owner/branch review/CODEOWNERS, stable dashboard `uid` và nhãn metrics.
4. Thực hành `promtool check config`, `check rules`, `test rules` và biết giới hạn từng bước.
5. Thiết kế pipeline GitOps/CI/CD và validation staging → canary → production.
6. Hiểu SIGHUP và `POST /-/reload` của Prometheus, cùng hành vi reload lỗi.
7. Quản lý Grafana dashboard bằng file provisioning, hiểu overwrite khi UI edits.
8. Quản lý Operator CRDs `ServiceMonitor`, `PodMonitor`, `PrometheusRule` qua Git.
9. Kiểm tra tác động thay đổi scrape, relabeling, recording rules, histogram và alert routing.
10. Phát hiện drift khi file trong Git khác actual runtime.
11. Giữ credentials/secret khỏi repository và giới hạn thay đổi có rủi ro.
12. Có rollback plan và runbook cụ thể cho config/rule/dashboard sự cố.
13. Làm lab Git repo nhỏ, review PR + intentional failing test, thử restore.
14. Phân biệt STEP 4 viết tài liệu với vòng QA học thuật STEP 6.

## 2. Bốn đối tượng Git cần quản lý

| Tài nguyên | Định dạng thường gặp | Cơ chế áp dụng | Hậu quả nếu sai |
| --- | --- | --- | --- |
| Prometheus server config | `prometheus.yml` YAML; flags qua deployment | File + reload, hoặc Operator reconciliation | Target biến mất, double scrape, ingest tăng |
| Recording/alerting rules | `*.rules.yml` hoặc `PrometheusRule` | Prometheus rule loader/reload | SLI và alerts sai, rule group chậm |
| Alertmanager routing | `alertmanager.yml`/`AlertmanagerConfig` | Alertmanager reload hoặc controller | Người trực không nhận alert, routing sai |
| Grafana dashboard | JSON và YAML provisioning/provider | File watcher/polling, API, Terraform/Operator | Panel No Data, JSON bị ghi đè, UID trùng |

**Prometheus reload không tự nạp Grafana dashboard.** Tương tự, thay đổi file dashboard không tự sửa rules của Prometheus. Phải xác định đúng controller cho từng tài nguyên.

### 2.1. Desired state khác actual state

```mermaid
flowchart LR
    G["Git commit desired state"] --> C["CI checks & reviews"]
    C --> D["CD / GitOps sync"]
    D --> F["ConfigMap/Secret/files mounted"]
    F --> L["Reload/reconcile/provision"]
    L --> R["Actual running state"]
    R --> V["Runtime readback & telemetry"]
    V -->|"Drift / regression"| G
```

Commit/merge thành công **không chứng minh** process đã nạp file mới.

### 2.2. Định nghĩa “Done” theo từng loại

Với scrape config, cần xác minh `Status → Configuration`, Targets và `up`. Với rule file, cần `/api/v1/rules`, firing behavior và expected labels. Với dashboard, cần đúng UID, datasource, panel queries và file version. Với Alertmanager, cần thử **notification delivery** tới receiver test được phép.

## 3. Git là nơi quyết định thay đổi, runtime là nơi xác minh

### 3.1. Luồng đề xuất

1. Tạo issue/CR mô tả mục tiêu và phạm vi dịch vụ.
2. Tạo nhánh, sửa config/rules/dashboard.
3. Viết tests và impact analysis cho labels/SLI/cardinality.
4. Tạo PR, yêu cầu reviewers theo CODEOWNERS và on-call.
5. CI validate syntax/schema, PromQL tests, JSON và security.
6. Merge và khóa version SHA/tag/artifact digest.
7. Đồng bộ tới staging, quan sát các chỉ số canary.
8. Triển khai production có giới hạn blast radius.
9. Đọc lại runtime, xác minh state và metric quality.
10. Ghi thời điểm rollout, kết quả, rollback nếu sai.

### 3.2. Break-glass edits

Khi incident nghiêm trọng, đội vận hành có thể phải chỉnh tạm trực tiếp nếu policy cho phép. Sau đó:

- Ghi log người sửa, lý do, time, diff.
- Reconcile thay đổi ngược về Git hoặc rollback tạm thời theo owner.
- Tránh để GitOps controller tự động overwrite bản sửa mà không biết.
- Không biến “break-glass” thành đường deploy thường ngày.

### 3.3. Ownership cần rõ

- **Platform/observability**: Prometheus config, infrastructure alerts.
- **Service team**: metrics contract, queries nghiệp vụ.
- **SRE/on-call**: severity, routing, escalation.
- **Dashboard owner**: panels, variables, datasource references.
- **Security**: credentials và quyền CI/CD.

Approve PR không thay thực tế phải có người **trực tiếp chịu incident** nếu thay đổi sai.

## 4. Cấu trúc repository mẫu

```text
observability-config/
├── README.md
├── CODEOWNERS
├── prometheus/
│   ├── base/
│   │   ├── prometheus.yml
│   │   └── rules/
│   │       ├── checkout.rules.yml
│   │       └── platform.rules.yml
│   ├── environments/
│   │   ├── staging/
│   │   │   └── targets.yml
│   │   └── production/
│   │       └── targets.yml
│   └── tests/
│       ├── checkout.test.yml
│       └── platform.test.yml
├── alertmanager/
│   └── alertmanager.yml
├── grafana/
│   ├── provisioning/
│   │   ├── dashboards/
│   │   │   └── dashboards.yml
│   │   └── datasources/
│   │       └── prometheus.yml
│   └── dashboards/
│       ├── checkout-overview.json
│       └── prometheus-self.json
├── kubernetes/
│   ├── base/
│   │   ├── servicemonitor-checkout.yml
│   │   └── prometheusrule-checkout.yml
│   └── overlays/
│       ├── staging/
│       └── production/
└── ci/
    └── validate.sh
```

Đây là **sơ đồ hướng dẫn**, không phải files đã tồn tại. Không cần duy trì đồng thời plain Prometheus YAML và Operator CRDs nếu chỉ dùng một kiểu deployment.

### 4.1. Base và overlays

- **Base**: metric naming, queries, rules semantics, dashboards chung.
- **Staging**: test receiver, canary targets, test data.
- **Production**: endpoints/retention/HA labels, routing và resource budgets.
- **Secrets**: lưu trong credential store, chỉ có references trong Git.

Không đưa production tokens vào một file `.env` rồi commit, kể cả trong Git repository private.

### 4.2. Files có tính ownership

Ví dụ `checkout.rules.yml` thuộc service checkout và observability; `platform.rules.yml` thuộc platform. Đặt các tests gần rules nhưng **không** để CI tự bỏ qua test vì path không khớp.

## 5. Dependency graph: vì sao sửa một nhãn phải xem nhiều tài nguyên?

```mermaid
flowchart TD
    APP["App metrics /metrics"] --> SD["Discovery + target relabel"]
    SD --> TSDB["Prometheus TSDB"]
    TSDB --> REC["Recording rules"]
    REC --> ALERT["Alert rules"]
    ALERT --> AM["Alertmanager"]
    AM --> PAGER["On-call"]
    TSDB --> G["Grafana panels"]
    REC --> G
```

### 5.1. Ví dụ đổi job label

Đổi `job="checkout"` thành `job="checkout-backend"`:

- Query `up{job="checkout"}` có thể trả rỗng.
- Recording rule `sum by(job)` sinh series label khác.
- Alert selector trên job cũ **không firing**.
- Grafana variable theo job cũ không hiện data.
- Remote-write relabel dựa trên job có thể drop nhầm samples.
- Dữ liệu lịch sử vẫn mang nhãn cũ nên dashboard có thể gãy giữa khoảng rollout.

### 5.2. Đổi histogram buckets

Thay bucket boundaries trong classic histogram làm thay đổi `_bucket{le=...}` series. Kiểm tra p95/SLI, relabeling, recording rule và query tương ứng, đồng thời xem tăng cardinality/TSDB memory.

### 5.3. Đổi recording rule name

Nếu `service:http_requests:rate5m` đổi tên, mọi consumers (alert/dashboard/API) phải có migration plan. Có thể phát song song metric cũ/mới trong thời gian giới hạn, nhưng **không cộng cả hai** như hai traffic sources.

### 5.4. Đổi alert severity/route

`severity=critical` sang `warning` có thể đổi người nhận và giảm paging dù expression không đổi. Review on-call bắt buộc khi có thay đổi escalation.

## 6. Prometheus config trong Git

```yaml
# prometheus/base/prometheus.yml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: demo-cluster

rule_files:
  - /etc/prometheus/rules/*.rules.yml

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: checkout
    static_configs:
      - targets: ["checkout.internal:8080"]
        labels:
          service: checkout
          env: staging
    relabel_configs:
      - source_labels: [env]
        action: keep
        regex: staging
```

Các hostnames là giả định lab. Khi chạy containers/Pods, `127.0.0.1` của Prometheus không phải loopback của Pod khác.

### 6.1. Không nhầm config YAML với startup flags

Flags như `--storage.tsdb.path`, `--storage.tsdb.retention.time` và `--web.listen-address` thường yêu cầu process rollout/restart khi thay đổi. Các mục `scrape_configs`, `rule_files`, `remote_write` và `global` nằm trong YAML có thể **reload**.

### 6.2. Reload đã được xác nhận bằng tài liệu chính thức

Prometheus cho phép:

- Gửi `SIGHUP` tới process.
- `POST /-/reload` nếu `--web.enable-lifecycle` đã được bật.

```bash
# Trong đúng host/container có quyền quản lý process:
kill -HUP "$PROMETHEUS_PID"
```

```bash
# Chỉ khi lifecycle endpoint đã được bảo vệ và được phép:
curl -fsS -X POST 'http://127.0.0.1:9090/-/reload'
```

**Không bật lifecycle/admin API công khai** để tiện gọi từ CI. Không dùng `GET /-/reload` như một health-check.

### 6.3. Reload thất bại

Khi cấu hình mới không hợp lệ, Prometheus không áp dụng thay đổi; có thể tiếp tục chạy config trước đó. Vì vậy cần:

```promql
prometheus_config_last_reload_successful
```

và API `GET /api/v1/status/config`/Status → Configuration để chứng minh file được nạp, không chỉ Git commit đã merge.

### 6.4. Rule files cần đúng đường dẫn được mount

`rule_files: ["/etc/prometheus/rules/*.rules.yml"]` chỉ hoạt động khi CD đồng bộ file vào chính đường dẫn và reload rules. File có trong Git nhưng thiếu ở Pod không tạo recording rule.

## 7. Ba mức promtool validation

### 7.1. Static config

```bash
promtool check config prometheus/base/prometheus.yml
```

PASS cho biết config parse/schema hợp lệ; không đảm bảo target reachable hoặc runtime đã reload.

### 7.2. Parse rule files

```bash
promtool check rules prometheus/base/rules/checkout.rules.yml
```

PASS cho thấy rule file hợp lệ, **không** chứng minh PromQL đúng nghiệp vụ.

### 7.3. Unit test query và alerts

```bash
promtool test rules prometheus/tests/checkout.test.yml
```

Synthetic metrics + expected values/labels + alert evaluation times. Nó không chạy HTTP scrape, Kubernetes discovery hay Alertmanager notification thật.

| Bước | Bắt được | Không bắt được |
| --- | --- | --- |
| `check config` | YAML schema lỗi | Sai target actual |
| `check rules` | Expression/parser lỗi | Error ratio tính sai |
| `test rules` | Wrong computed values/timing trên test data | RBAC/network/TSDB runtime |
| Staging | Scrape discovery/query thực | Mọi sự cố production có thể xảy ra |
| Runtime verify | Nạp config, targets/rules/panels thực | Mọi lỗi tương lai |

### 7.4. Không sửa expected để test xanh

Nếu test kỳ vọng 5% error rate nhưng rule trả 25%, kiểm tra weight/aggregation và label scope; không copy actual vào expected khi chưa hiểu hành vi.

## 8. Mẫu PR để người khác có thể duyệt

```markdown
## Mục tiêu
Giảm noise alert CheckoutHighErrorRatio ở staging.

## Phạm vi
- Recording rule: tính weighted ratio theo toàn service.
- Alert: thêm điều kiện traffic >= 1 RPS.
- Dashboard: hiển thị numerator, denominator và ratio.

## Ảnh hưởng
Không đổi target discovery, scrape interval, remote_write.

## Nguy cơ
Có thể bỏ lỡ lỗi trong các cửa sổ ít traffic.
Availability alert riêng vẫn giữ.

## Kiểm thử
promtool check config/rules
promtool test rules: happy path + no traffic + high errors
Dashboard JSON schema/lint và staging panel query

## Triển khai
staging -> canary production -> full rollout

## Rollback
Revert commit và reconcile về revision trước;
kiểm tra runtime reload/target/rule/dashboard readback.

## Owner
Service owner, observability reviewer, on-call.
```

### 8.1. CODEOWNERS tham khảo

```text
/prometheus/             @observability-team
/prometheus/base/rules/checkout.rules.yml @checkout-team @observability-team
/alertmanager/           @oncall-platform
/grafana/dashboards/     @observability-team
```

Tên teams minh họa; cần cấu hình reviewer policy trên Git host thực. Đừng xem việc có `CODEOWNERS` tự động thay thế branch protections/required approvals.

## 9. Thay đổi nguyên tử nhưng có kế hoạch tương thích

### 9.1. Khi nào gom nhiều files vào một PR?

Nếu rename một recording rule ảnh hưởng dashboard và alert, gom trong một change set có thể giúp **review đồng bộ**. Nếu deploy từng component theo các cadence khác, lại cần migration nhiều bước với tương thích ngược.

### 9.2. Tránh PR cực lớn

Một PR vừa đổi 20 scrape jobs, vừa thay 40 alerts, vừa đổi datasource UID khiến phạm vi lỗi rộng, khó rollback và thiếu bằng chứng causal. Tách theo one-goal/one-risk domain khi có thể.

### 9.3. Migration rule name theo các bước

1. Tạo metric recording mới song song (đo tăng samples).
2. Thay alerts/dashboards tham chiếu tên mới.
3. Nghiệm thu query, labels, freshness, error budget.
4. Bỏ metric cũ khi không còn consumers.
5. Ghi mốc cắt chuyển và ảnh hưởng historical graphs.

**Không** cộng cùng một phép đo từ cả metric cũ và mới như hai workloads độc lập.

## 10. Quản lý recording/alerting rules như code

Một rule file `prometheus/base/rules/checkout.rules.yml`:

```yaml
groups:
  - name: checkout-sli
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by(service) (
            rate(http_requests_total[5m])
          )

      - record: service:http_errors:ratio5m
        expr: |
          sum by(service) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
          /
          sum by(service) (
            rate(http_requests_total[5m])
          )

      - alert: CheckoutHighErrorRatio
        expr: |
          (service:http_errors:ratio5m > 0.05)
          and on(service)
          (service:http_requests:rate5m > 1)
        for: 10m
        labels:
          severity: warning
          team: checkout
        annotations:
          summary: "Checkout đang có tỷ lệ lỗi HTTP 5xx cao"
          description: "Tỷ lệ 5xx vượt 5% và tải >1 RPS trong 10 phút."
          runbook_url: "https://runbooks.example.net/checkout/high-5xx"
```

URL runbook là **minh họa**, cần thay bằng địa chỉ runbook được kiểm soát trong hệ thống thực.

### 10.1. Vì sao ghi rate trước ratio?

- `http_requests_total` là Counter.
- `rate(...[5m])` tính tốc độ từng series, xử lý counter reset.
- `sum by(service)` tạo rate toàn service.
- Lấy tổng 5xx/s chia tổng all/s → weighted error ratio.

Không dùng `avg(error_ratio_per_instance)` nếu các instances có request volumes khác nhau.

### 10.2. Cảnh báo có traffic gate

Nếu không có traffic, error ratio có thể rỗng/NaN. Điều kiện `service:http_requests:rate5m > 1` giúp loại cửa sổ lưu lượng quá thấp **theo chính sách ví dụ**. Cần alert availability/zero traffic riêng nếu zero traffic là sự cố, không coi traffic gate là “đã giám sát đủ”.

### 10.3. `for: 10m` là yêu cầu trạng thái

Condition phải duy trì true qua các evaluations đủ 10 phút. Thay đổi `for` có thể giảm noise nhưng làm chậm phát hiện; reviewer cần tính cả alert evaluation interval, scrape interval và business SLO.

### 10.4. Thứ tự trong cùng group

Recording rules đứng trước alert phụ thuộc của chúng. Trong cùng rule group, Prometheus đánh giá theo thứ tự danh sách; khi tách sang groups khác, không giả định chúng được scheduler production thực hiện theo đúng thứ tự file.

### 10.5. Naming convention

Dạng `level:metric:operations` như `service:http_requests:rate5m` làm người đọc biết aggregation level và phép biến đổi. Chọn quy ước nhất quán, không phải đổi tên mọi rule hiện có chỉ vì thích phong cách khác.

## 11. Unit test rules đi kèm PR

Một file `prometheus/tests/checkout.test.yml` tối thiểu để kiểm tra phép tính tay:

```yaml
rule_files:
  - ../base/rules/checkout.rules.yml

evaluation_interval: 1m

tests:
  - name: checkout-high-error-ratio
    interval: 1m
    input_series:
      - series: 'http_requests_total{service="checkout",instance="a",code="200"}'
        values: '0+48x14'
      - series: 'http_requests_total{service="checkout",instance="a",code="500"}'
        values: '0+12x14'
      - series: 'http_requests_total{service="checkout",instance="b",code="200"}'
        values: '0+96x14'
      - series: 'http_requests_total{service="checkout",instance="b",code="500"}'
        values: '0+24x14'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m'
        eval_time: 6m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout"}'
            value: 3

      - expr: 'service:http_errors:ratio5m'
        eval_time: 6m
        exp_samples:
          - labels: 'service:http_errors:ratio5m{service="checkout"}'
            value: 0.2

    alert_rule_test:
      - eval_time: 8m
        alertname: CheckoutHighErrorRatio
        exp_alerts: []

      - eval_time: 12m
        alertname: CheckoutHighErrorRatio
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: warning
              team: checkout
            exp_annotations:
              summary: "Checkout đang có tỷ lệ lỗi HTTP 5xx cao"
              description: "Tỷ lệ 5xx vượt 5% và tải >1 RPS trong 10 phút."
              runbook_url: "https://runbooks.example.net/checkout/high-5xx"
```

### 11.1. Tính tay kết quả mong đợi

Mỗi phút:

- A: 48 thành công + 12 lỗi = 60 req/min → 1 RPS; 0,2 errors/s.
- B: 96 thành công + 24 lỗi = 120 req/min → 2 RPS; 0,4 errors/s.
- Tổng: 180 req/min = 3 RPS; lỗi 36 req/min = 0,6/s.
- Ratio: `0,6/3 = 0,2` (20%).

Tại `t=6m`, counter tuyến tính đủ dữ liệu cho `rate[5m]`, expected rõ. Rule condition `0,2 > 0,05` và traffic `3 > 1` đúng từ khi có đủ samples đầu tiên (trong synthetic test thường t≈1m), nên t=8m chưa đủ `for: 10m`, còn t=12m đã đủ nếu không có gián đoạn.

### 11.2. Kiểm tra cả labelsets

Khi query recording rule, output có **metric name mới** `service:http_errors:ratio5m` và label `service="checkout"`. Unit test phải assert cả tên và nhãn; một kết quả `0,2` gắn sai namespace/instance có thể làm dashboard hoặc Alertmanager route mất cảnh báo.

### 11.3. Test negative cases

Không chỉ có happy path. Ít nhất bổ sung:

- 0% errors nhưng >1 RPS → alert không firing.
- 20% errors nhưng <1 RPS → traffic gate không firing.
- Toàn metric family mất → vector rỗng; không coi là 0%.
- Hai instances có request volumes khác nhau → weighted ratio đúng.
- Một counter reset → `sum(rate(...))` vẫn hợp lý.
- Labels `service` đổi → alert selectors phải được xem lại.
- Tỷ lệ lỗi cao liên tục chưa đủ `for` → pending, không firing.
- Một evaluation false giữa chu kỳ → pending timer reset.

### 11.4. Đừng mô tả unit test là production end-to-end

`promtool test rules` dùng data nhân tạo, **không** chứng minh ServiceMonitor/RBAC, scrape TLS, remote write hoặc notification delivery. Đây là một lớp trong test pyramid.

## 12. Pipeline CI: validate trước khi merge

Một ví dụ script `ci/validate.sh` dùng để người học tham khảo:

```bash
#!/usr/bin/env bash
set -euo pipefail

promtool --version

# Kiểm tra schema cấu hình Prometheus.
promtool check config --syntax-only prometheus/base/prometheus.yml

# Kiểm tra syntax/PromQL rule file.
promtool check rules prometheus/base/rules/checkout.rules.yml
promtool check rules prometheus/base/rules/platform.rules.yml

# Đánh giá rules với synthetic samples/expected outputs.
promtool test rules prometheus/tests/checkout.test.yml
promtool test rules prometheus/tests/platform.test.yml

# Kiểm tra JSON parse cho mỗi Grafana dashboard.
for dashboard in grafana/dashboards/*.json; do
  jq -e . "$dashboard" >/dev/null
done

# Bổ sung kiểm tra trùng dashboard uid/schema/queries
# bằng tool phù hợp Grafana version trong CI thực.
```

**Đây là ví dụ, không phải CI đã thực thi.** Các files `platform.rules.yml`/`platform.test.yml` cần có nội dung hợp lệ trong lab trước khi chạy toàn bộ script; nếu chỉ tạo file checkout trong lab, bỏ các dòng tham chiếu platform.

**Giải thích `--syntax-only`:** file `prometheus.yml` ở ví dụ dùng đường dẫn rule files tuyệt đối `/etc/prometheus/rules/*.rules.yml` của container production. Trong CI chưa mount đường dẫn này, `promtool check config --syntax-only` xác minh cấu trúc cấu hình nhưng **bỏ qua kiểm tra file được tham chiếu**. Các lệnh `check rules` và `test rules` phía sau kiểm tra bản trong repository. Với release artifact, còn phải chạy `promtool check config` **không** có `--syntax-only` trên cây files/paths đã được render hoặc staging mount đúng như runtime để kiểm chứng tham chiếu thực. Không dùng `--syntax-only` thay thế toàn bộ kiểm tra release.

### 12.1. Vì sao dùng `set -euo pipefail`?

Khi một validator trả exit code khác 0, pipeline fail; không che lỗi bằng `|| true` hoặc chạy tiếp rồi báo success.

### 12.2. Promtool version phải được pin

Lý tưởng CI chạy cùng major/minor Prometheus runtime dự kiến. Test schema, PromQL feature và histogram semantics có thể thay đổi giữa versions. Một test PASS ở binary mới không bảo đảm production đang dùng bản cũ chấp nhận cùng rule.

### 12.3. JSON parse chưa đủ

`jq -e .` chứng minh JSON parse được nhưng **không** chứng minh:

- Grafana dashboard schema hợp lệ với instance hiện tại.
- Datasource UID tồn tại.
- Panel targets chứa PromQL parse/semantics đúng.
- Dashboard UID không trùng ở toàn bộ repository.
- Variables và time ranges hoạt động.
- Dashboard rendering đúng theme/timezone/access rights.

Cần bổ sung validation bằng API/staging Grafana và query smoke tests.

### 12.4. CI không nên có quyền ghi production

PR validator lý tưởng read-only, không dùng production Grafana admin token hoặc quyền Kubernetes cluster-admin. Deployment job riêng sau approve mới có quyền sync tương ứng environment.

## 13. Validation trước deploy: kiểm tra semantic và chi phí

### 13.1. Cấu hình scrape

Một PR đổi:

```yaml
global:
  scrape_interval: 15s
```

từ 30s sang 15s có thể **gần gấp đôi samples/s** nếu cùng số active time series và scrape thành công. Với 100.000 series ổn định:

\[
\frac{100\,000}{30} \approx 3\,333\ \text{samples/s},
\quad
\frac{100\,000}{15} \approx 6\,667\ \text{samples/s}.
\]

Đây là ước lượng, không tính native histograms, target churn, recording rule outputs hay metric filtering. PR phải kèm dự đoán ảnh hưởng CPU, WAL/TSDB, remote-write và retention disk.

### 13.2. Target relabeling

Một `keep` regex sai có thể làm mất toàn bộ targets trước scrape, khiến `up{job="checkout"}` biến mất chứ không chỉ thành 0. Unit/static validation không đủ; cần test sample SD metadata, staging target inventory và canary queries.

### 13.3. Metric relabeling

Drop một series family sau scrape có thể làm dashboard/alert rỗng dù target vẫn UP. Review output `scrape_samples_scraped` vs `scrape_samples_post_metric_relabeling`, recording rules dependencies và thẻ metric name.

### 13.4. Remote write

Sửa `write_relabel_configs` hoặc `remote_write` endpoint có thể khiến local data khỏe nhưng remote Grafana mất metric. Kiểm tra sender/receiver configs, credentials, queue pending/lag, remote last sample age và đúng tenant.

### 13.5. TSDB retention và flags

Đổi retention/disk budget có thể cần restart và làm dữ liệu lịch sử bị xóa theo chính sách. Rollback config **không khôi phục blocks đã bị xóa**. Đây là thay đổi có rủi ro dữ liệu, phải có storage backup/recovery strategy.

## 14. Grafana dashboard JSON trong Git: UID là danh tính

Một dashboard ví dụ `grafana/dashboards/checkout-overview.json`, dạng **Classic dashboard model**:

```json
{
  "id": null,
  "uid": "checkout-overview",
  "title": "Checkout Overview",
  "tags": ["checkout", "observability"],
  "timezone": "browser",
  "schemaVersion": 39,
  "version": 1,
  "refresh": "30s",
  "time": {"from": "now-1h", "to": "now"},
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "title": "HTTP RPS",
      "gridPos": {"h": 8, "w": 12, "x": 0, "y": 0},
      "datasource": {"type": "prometheus", "uid": "prometheus-primary"},
      "targets": [
        {
          "refId": "A",
          "expr": "service:http_requests:rate5m{service=\"checkout\"}",
          "legendFormat": "{{service}}"
        }
      ],
      "fieldConfig": {"defaults": {"unit": "reqps"}, "overrides": []},
      "options": {}
    }
  ]
}
```

### 14.1. Stable `uid`

- `uid: checkout-overview` tạo identity ổn định, giúp URL và cross-links ít đổi.
- Không dùng random UID mới mỗi khi export; có thể tạo dashboard duplicate và gãy hyperlinks.
- Tránh trùng UID giữa các dashboards trong **cùng Grafana instance**.
- `id: null` không phải UID; numeric ID do Grafana DB cấp, không nên hardcode khi chuyển môi trường.

### 14.2. Datasource UID là một hợp đồng

Panel trỏ datasource `uid="prometheus-primary"`. Datasource provisioning cần tạo đúng UID ấy trong môi trường cần triển khai. Có thể dùng biến datasource khi kiến trúc yêu cầu nhiều environments; việc chép một UID không tồn tại sẽ khiến panel lỗi.

### 14.3. Classic vs Grafana Dashboard v2 resources

Các Grafana versions mới có thêm mô hình dashboard resource kiểu V2/Kubernetes. Đoạn JSON ở trên minh họa **Classic model** được dùng rộng rãi. Phải chọn loại tài nguyên/format mà Grafana version và provisioning mechanism của tổ chức hỗ trợ; đừng đưa object API wrapper `{"dashboard": ...,"overwrite": true}` vào một file mà provider mong một Classic dashboard model nếu chưa xác minh format tương ứng.

### 14.4. UI export phải được chuẩn hóa trước commit

Sau khi export:

- Loại numeric `id` phụ thuộc instance.
- Giữ `uid` và query targets.
- Loại thông tin vô ích, timestamps tạm, metadata môi trường không cần.
- Kiểm tra JSON valid và thứ tự/format để PR diff dễ đọc.
- Không commit secrets/URLs có token trong panel links.

## 15. Grafana provisioning: dashboard được đồng bộ từ file

Ví dụ `grafana/provisioning/dashboards/dashboards.yml`:

```yaml
apiVersion: 1

providers:
  - name: git-dashboards
    orgId: 1
    type: file
    disableDeletion: false
    updateIntervalSeconds: 30
    allowUiUpdates: false
    options:
      path: /var/lib/grafana/dashboards
      foldersFromFilesStructure: true
```

Điều kiện: CD sync thư mục `grafana/dashboards` từ version Git được duyệt vào `/var/lib/grafana/dashboards` trong container/host Grafana. Chỉ có file provider nhưng chưa mount dashboards files sẽ không tạo panels.

### 15.1. `allowUiUpdates: false` bảo vệ Git as truth

Người dùng sẽ không thể lưu trực tiếp sửa đổi của dashboard được provisioned qua UI. Thay đổi cần quay về Git rồi sync. Nếu cho phép `allowUiUpdates: true`, chỉnh sửa lưu trong DB vẫn có thể **bị file provisioning ghi đè** khi source cập nhật; không tự ghi ngược ra Git.

### 15.2. `updateIntervalSeconds` và filesystem watchers

Theo Grafana docs:

- `updateIntervalSeconds` lớn hơn 10s dùng polling theo chu kỳ.
- 10s hoặc nhỏ hơn có thể dùng filesystem watch events.
- Một số bind mounts/network filesystems/ConfigMap sync không chuyển đầy đủ watch events; **30s polling** thường dễ quan sát hơn trong những môi trường đó.

Đừng khẳng định Grafana luôn tự refresh tức thì sau khi file đổi: cần đợi polling hoặc kiểm tra log/provisioned state.

### 15.3. `disableDeletion` có rủi ro cụ thể

Với `disableDeletion: false`, khi file dashboard bị xóa khỏi provisioning source, Grafana có thể xóa dashboard tương ứng trong DB. Vì thế một PR xóa file JSON là **thao tác xóa có tác động thực**, cần review và backup/export khi cần. `disableDeletion: true` ngăn xóa theo cơ chế này nhưng có thể để tồn tại dashboards không còn quản lý, nên cũng cần drift policy.

### 15.4. `version` trong JSON không phải khóa chống overwrite

Grafana provisioning có thể ghi đè dashboard từ file bất kể số `version` trong JSON thấp hơn bản lưu trong DB. Không dùng `"version": 9999` làm cơ chế bảo vệ chỉnh sửa UI.

### 15.5. Folders from file structure

`foldersFromFilesStructure: true` tạo folder hierarchy từ files. Không đồng thời đặt `folder` hoặc `folderUid` trong cùng provider nếu đã chọn cơ chế folders-from-files theo tài liệu. Giữ cấu trúc folder đơn giản và version-compatible.

## 16. Grafana datasource cũng cần được khai báo

Ví dụ `grafana/provisioning/datasources/prometheus.yml`:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus Primary
    uid: prometheus-primary
    type: prometheus
    access: proxy
    url: http://prometheus.monitoring.svc:9090
    isDefault: true
    editable: false
    jsonData:
      httpMethod: POST
```

Đây là cấu hình **tham khảo**; tên DNS chỉ hợp lệ trong cluster có service tương ứng. Không dùng `localhost` trong Grafana Pod để trỏ Prometheus Pod khác.

### 16.1. Auth/secrets cho datasource

Nếu Prometheus yêu cầu Bearer token/TLS, dùng provisioning `secureJsonData` với values được inject qua secret store hoặc cơ chế môi trường được quản lý. **Không commit token plaintext** trong file YAML hoặc JSON dashboard.

### 16.2. URL đúng không có nghĩa queries có data

Sau provisioning, chạy query smoke test:

```promql
up{job="prometheus-self"}
```

và query của dashboard. Phân biệt datasource unreachable, query rỗng do nhãn đổi, metric family mất và recording rule chưa nạp.

### 16.3. Dashboard variables cũng là API contract

Biến `$service` có query `label_values(service)` hoặc Grafana variable query tương ứng version; đổi label `service` trong Prometheus có thể làm dropdown trống. Đưa variable definitions vào JSON và review cùng relabel/rule changes.

## 17. Alertmanager config và chuyện route tới ai

Một Alertmanager config minh họa:

```yaml
global:
  resolve_timeout: 5m

route:
  receiver: "staging-null-sink"
  group_by: ["alertname", "team"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: "staging-webhook"
      matchers:
        - team="checkout"
        - severity="warning"

receivers:
  - name: "staging-null-sink"
  - name: "staging-webhook"
    webhook_configs:
      - url: "https://alerts-staging.example.net/ingest"
        send_resolved: true
```

**Lưu ý:** URLs/receivers là staging giả định và không có credential production. Không triển khai trực tiếp bản mẫu mà không xác minh policy, allowlist, TLS và receiver thực. Trên một số cài đặt, regex/matcher cấu hình cần kiểm tra version Alertmanager.

### 17.1. Validate Alertmanager riêng

Sử dụng binary `amtool` tương ứng version:

```bash
amtool check-config alertmanager/alertmanager.yml
```

Công cụ này **khác `promtool`**; Prometheus rule test không chứng minh Alertmanager routes đúng.

### 17.2. Notification route là thay đổi có blast radius

Thay `group_by`, `group_interval`, `repeat_interval`, matcher hoặc receiver có thể tăng alert flood hoặc cắt notifications. Review với on-call, chạy test notification staging và theo dõi Alertmanager errors trước/sau.

### 17.3. Alertmanager config cần cơ chế apply riêng

Tùy packaging, Alertmanager có reload endpoint/SIGHUP/Operator reconciliation riêng. Không giả định reload Prometheus sẽ tự reload Alertmanager config. Tránh bật endpoint thao tác cho mạng không tin cậy.

## 18. Kubernetes và Prometheus Operator: Git quản lý CRDs thay vì sửa cấu hình sinh tự động

Khi triển khai bằng Prometheus Operator, nhiều công việc quản lý scrape/rules diễn ra qua Kubernetes Custom Resources (CRs) chứ không phải tự chỉnh `prometheus.yml` bên trong Pod:

- `Prometheus`: khai báo instance/replicas, các selectors và các chính sách khác.
- `ServiceMonitor`: lựa chọn Services và endpoints để scrape.
- `PodMonitor`: lựa chọn Pods.
- `PrometheusRule`: recording/alerting rule groups.
- `Alertmanager` và `AlertmanagerConfig`: cấu hình alert routing theo cơ chế Operator khi được sử dụng.

### 18.1. ServiceMonitor dưới dạng Git manifest

Ví dụ `kubernetes/base/servicemonitor-checkout.yml`:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: payments
  labels:
    team: checkout
spec:
  namespaceSelector:
    matchNames:
      - payments
  selector:
    matchLabels:
      app: checkout
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
```

**Điều kiện:** Kubernetes Service ở namespace `payments` phải có `metadata.labels.app=checkout` và `spec.ports[].name=metrics`. Tên `endpoints.port` trong ServiceMonitor trỏ **named Service port**, không phải container port hay số port trực tiếp.

### 18.2. Prometheus CR chọn ServiceMonitor nào?

Trích đoạn minh họa trong `Prometheus.spec`:

```yaml
spec:
  serviceMonitorNamespaceSelector:
    matchNames:
      - payments
  serviceMonitorSelector:
    matchLabels:
      team: checkout
```

- Namespace selector chọn **namespace chứa ServiceMonitor**.
- ServiceMonitor selector chọn **metadata labels của ServiceMonitor CR**.
- `ServiceMonitor.spec.namespaceSelector` chọn namespace **chứa Kubernetes Service**.
- `ServiceMonitor.spec.selector` chọn **Service.metadata.labels**.

Một CR hợp lệ và đã được GitOps apply vẫn có thể **không được Prometheus chọn** nếu selectors ở bất kỳ lớp nào không match.

### 18.3. PrometheusRule CR versioned trong Git

Ví dụ `kubernetes/base/prometheusrule-checkout.yml`:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-availability
  namespace: payments
  labels:
    team: checkout
spec:
  groups:
    - name: checkout-availability
      interval: 1m
      rules:
        - alert: CheckoutTargetDown
          expr: up{job="checkout"} == 0
          for: 3m
          labels:
            severity: warning
            team: checkout
          annotations:
            summary: "Checkout target không được scrape thành công"
```

Cần kiểm tra `job` thực sau Operator-generated relabeling; `up{job="checkout"}` có thể rỗng nếu tên scrape pool là một chuỗi do Operator tạo và relabel không gán `job=checkout`.

### 18.4. Prometheus CR chọn PrometheusRule nào?

Trích đoạn:

```yaml
spec:
  ruleNamespaceSelector:
    matchNames:
      - payments
  ruleSelector:
    matchLabels:
      team: checkout
```

Nếu một `PrometheusRule` chưa match selectors, nó không nằm trong generated rule files của Prometheus; không thể làm nó hoạt động chỉ bằng việc sửa expression trong Git.

### 18.5. Đừng sửa generated Secret/ConfigMap thủ công

Operator thường tạo/duy trì tài nguyên nội bộ để chuyển cấu hình cho Prometheus. Sửa trực tiếp generated files có thể bị reconciliation ghi đè, gây drift, hoặc làm mất audit trail. Hãy thay **source CR/Helm values/Kustomize overlay** được quản lý.

### 18.6. Reconciliation không thay validation

Operator có thể nạp tài nguyên/đồng bộ thay đổi khi chúng hợp lệ, nhưng không phải mọi `PrometheusRule` được apply đều tự động lọt vào target server. Cần xem generated config, `/api/v1/rules`, rule health và các alerts sau deploy.

## 19. GitOps controller: Argo CD/Flux làm gì, không làm gì?

Một controller GitOps so desired manifests trong Git với resources đang tồn tại trong Kubernetes và đồng bộ theo policy.

```mermaid
flowchart LR
    PR["PR merged to Git"] --> SRC["Source commit SHA"]
    SRC --> GITOPS["Argo CD / Flux reconciliation"]
    GITOPS --> CRD["PrometheusRule, ServiceMonitor, ConfigMaps"]
    CRD --> OP["Operator / reloader"]
    OP --> P["Prometheus runtime"]
    P --> VERIFY["Readback: targets / rules / metrics"]
```

### 19.1. GitOps có thể báo Synced nhưng runtime vẫn sai

Một `ServiceMonitor` CR được Kubernetes API chấp nhận không chắc Prometheus CR selector đã chọn nó. Một `PrometheusRule` được Operator chọn cũng chưa chứng minh PromQL expression tạo dữ liệu đúng, alert có firing theo ý định hoặc Alertmanager nhận được notification.

Do đó cần **runtime verify sau reconcile**, không chỉ xem trạng thái `Synced` trong giao diện Argo CD.

### 19.2. Argo CD auto-sync và drift

Argo CD có thể tự động đồng bộ khi desired/live state khác nhau; `selfHeal` là policy riêng cho việc reconcile resource khi có out-of-band edits. Đừng mặc định automated sync luôn self-heal mọi chỉnh sửa thủ công.

Với `prune`, việc xóa manifest khỏi Git có thể dẫn tới **xóa resource** đang chạy. Đây là thao tác có blast radius lớn: một PR xóa `PrometheusRule` có thể khiến alert biến mất, còn xóa `ServiceMonitor` làm mất targets.

### 19.3. Sync ordering và CRDs

Khi cài stack mới, cần bảo đảm CRDs/Operator có mặt trước khi apply `PrometheusRule` hoặc `ServiceMonitor`. Nếu controller chưa biết kind, sync có thể fail với lỗi resource mapping. Dùng dependency/sync waves/Helm chart sequencing phù hợp công cụ triển khai; không giả định Kubernetes tự hiểu một CR trước khi CRD được đăng ký.

### 19.4. Kustomize overlay cho staging

Một `kubernetes/overlays/staging/kustomization.yml` minh họa:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base/servicemonitor-checkout.yml
  - ../../base/prometheusrule-checkout.yml
namespace: payments
commonLabels:
  environment: staging
```

Đây là ví dụ về overlay, phải kiểm tra Kustomize version hiện dùng (một số fields/features thay đổi theo version) và hệ thống namespace/label selectors. Không vô tình tạo label mới khiến Prometheus CR `serviceMonitorSelector`/`ruleSelector` không match; nhìn vào rendered manifests.

### 19.5. Lệnh xem diff trước khi apply

```bash
kubectl kustomize kubernetes/overlays/staging
kubectl diff -k kubernetes/overlays/staging
```

Các lệnh trên để người học kiểm tra trong môi trường có quyền, **không phải hành động worker đã chạy**. Khi dùng Argo CD/Flux GitOps, nên để controller áp dụng thay đổi sau approval thay vì vừa `kubectl apply` thủ công vừa bật auto reconcile lên cùng resource.

### 19.6. Rollback dưới auto-sync

Đừng chỉ chạy `kubectl rollout undo` trên resource do GitOps sở hữu rồi cho rằng xong. Controller có thể áp lại desired state trong Git. Cách khôi phục bền vững thường là **revert commit/change desired revision và sync lại**, hoặc tạm khóa reconciliation có quy trình nếu cần intervention có kiểm soát.

## 20. Quản lý secrets, credentials và quyền với Git

### 20.1. Những thứ tuyệt đối không đặt plaintext trong Git

- `remote_write.authorization.credentials` và bearer tokens.
- Prometheus Kubernetes API tokens/Client TLS private keys.
- Grafana `secureJsonData` plaintext sau khi export.
- Alertmanager SMTP passwords, Slack/webhook secrets, PagerDuty keys.
- Cloud discovery IAM access keys hoặc credentials embedded URLs.
- Dữ liệu PII của khách hàng dùng làm labels/annotations.

**Private repository không phải một secret store.** Nếu token đã vào commit history, xóa từ working tree chưa bảo đảm token bị loại khỏi clones/caches; cần rotate/revoke và xử lý lịch sử theo security process.

### 20.2. Đưa references vào Git

Ví dụ một Prometheus remote-write config tham chiếu file credential đã được mount an toàn:

```yaml
remote_write:
  - url: https://metrics-backend.example.net/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
```

Các cách phổ biến để cung cấp file gồm Kubernetes Secret có owner rõ, External Secrets Operator, CSI Secret Store, Vault/managed secret manager hoặc hệ thống tương đương. Không có nghĩa cứ tạo Kubernetes Secret từ plaintext YAML trong Git là đủ an toàn.

### 20.3. Scope và least privilege

- CI PR validator: quyền đọc repository/test configs, không có prod write keys.
- CD GitOps controller: quyền apply **đúng namespaces/resources** cần quản lý.
- Prometheus ServiceAccount: list/watch discovery resources, không dùng `cluster-admin` khi không cần.
- Grafana provisioning job: quyền cập nhật dashboards/datasources theo folder/org scope.
- Alertmanager config owner: quyền thay notification routing giới hạn theo chính sách.

### 20.4. Secrets và rollback

Revert Git không tự động rotate token đã bị lộ. Nếu credential đổi trong một rollout, rollback cần biết **bản secret cũ còn hợp lệ không**; không tái kích hoạt một token đã bị revoke.

### 20.5. Secret scanning

Kết hợp secret scanning trong CI/pre-commit và review thay đổi có nhắc tới `password`, `apiKey`, `authorization`, `bearerToken`. Dù scanner báo sạch, vẫn cần policy quản lý secret references và permission boundaries.

## 21. Phát hiện drift giữa Git và runtime

`Drift` nghĩa trạng thái chạy khác với source of truth hoặc trạng thái vừa được deploy.

| Lớp | Cách kiểm tra | Ví dụ drift |
| --- | --- | --- |
| Git HEAD/commit | `git rev-parse HEAD`, release tag | Nhánh khác commit đã build |
| Deployed artifact | Container image digest/config bundle SHA | Pod dùng chart revision cũ |
| Kubernetes resources | GitOps OutOfSync/diff, `kubectl get -o yaml` | Resource bị sửa tay |
| Prometheus config loaded | `GET /api/v1/status/config` | Reload fail, còn config cũ |
| Prometheus rules loaded | `GET /api/v1/rules`, UI Rules | Rule file mới chưa mount/reload |
| Target discovery | `GET /api/v1/targets`, Status → Targets | ServiceMonitor bị selector bỏ qua |
| Alertmanager | Config/status endpoint và alert delivery test | Route mới chưa được nạp |
| Grafana dashboard | UID/version/panel JSON API | UI edit chưa về Git, file bị ghi đè |
| Grafana datasource | Datasource UID/URL/config test | Dashboard trỏ sai datasource |

### 21.1. Runtime config API

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

API trả YAML cấu hình đã nạp, thích hợp để so **ngữ nghĩa** với bản mong đợi. Không gửi output ra nơi công khai vì có thể tiết lộ endpoints/metadata dù secrets nhạy cảm thường được che trong một số contexts.

### 21.2. Rule readback

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
```

Xem `groups`, `rules`, `health`, `lastError`, timestamps, expression, alert state nếu có. Kiểm tra đúng Prometheus replica/shard và đúng rule group, không chỉ tìm thấy tên metric trong file Git.

### 21.3. Config reload metric

```promql
prometheus_config_last_reload_successful
```

Nếu là 0, lần reload gần nhất thất bại. Tuy nhiên 1 **không** chứng minh process đã nạp commit mới nhất; có thể last successful reload là nhiều giờ trước. Kết hợp `prometheus_config_last_reload_success_timestamp_seconds`, version hash, runtime API và deploy events.

### 21.4. Drift dashboard UI

Một provisioned dashboard cho phép `allowUiUpdates: true` có thể có thay đổi lưu trong DB mà Git chưa chứa. Khi file provisioning đổi, Grafana ghi đè DB; đó là dạng drift dễ mất công sức. Với Git as truth, nên đặt `allowUiUpdates: false` hoặc có quy trình export-diff-PR rõ ràng.

### 21.5. Tránh so raw YAML bằng chuỗi rồi khẳng định khác

Runtime config có thể normalize defaults, quote/order fields hoặc mang templating đã render từ Helm/Kustomize. So sánh semantic/rendered manifests và test behavior, không chỉ diff whitespace. Tuy vậy, raw hashes của artifact đã deploy vẫn hữu ích cho traceability.

## 22. Quan sát post-deploy sau mỗi thay đổi

Sau mỗi rollout, tối thiểu kiểm tra:

### 22.1. Scrape/target health

```promql
count by(job) (up)
```

```promql
sum by(job) (up == 0)
```

Đếm `up=0` **không** phát hiện target bị mất hoàn toàn khỏi discovery/relabel. Cần expected target inventory (từ Kubernetes/CMDB/ServiceMonitor hoặc baseline) ngoài query này.

### 22.2. TSDB series và append rate

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

Các metrics trên có thể đổi labels/names giữa versions, cần kiểm tra exposition thực. Dùng để phát hiện cardinality/ingest tăng mạnh sau thêm scrape jobs, thay relabel, hoặc tăng scrape frequency.

### 22.3. Rule failures và missed iterations

```promql
increase(prometheus_rule_evaluation_failures_total[10m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[10m])
```

Không chỉ nhìn alert firing count, vì rule engine chậm có thể bỏ lỡ conditions. Khi process Prometheus đã chết, cần observer bên ngoài.

### 22.4. Remote write backlog

Theo version, kiểm tra `prometheus_remote_storage_samples_pending`, send errors, queue lag và remote backend freshness. Một local config reload successful không chứng minh remote backend đã nhận samples.

### 22.5. Grafana UI/query

- Datasource health và UID được provision đúng.
- Panel queries trả dữ liệu trong recent window.
- Dashboard variables có giá trị mong đợi.
- No Data/Error được phân biệt với số 0.
- Dashboard UID/URL không bị thay khi deploy.
- Panel transformations/units (s, %, bytes) đúng như dashboard contract.

### 22.6. Alertmanager

- Alerts thực sự được gửi tới Alertmanager.
- Receiver route khớp labels `team`/`severity`.
- Contact point/webhook/SMTP có delivery thành công.
- Watchdog/external dead-man heartbeat nếu có, để phát hiện “alerting im lặng”.

## 23. Canary và rollout nhiều giai đoạn

### 23.1. Canary là gì trong thay đổi observability?

Không nhất thiết phải chạy riêng một ứng dụng canary; có thể:

- Chạy Prometheus instance/shard thử cấu hình trên một tập targets cô lập.
- Chọn staging namespace hoặc một ServiceMonitor nhỏ.
- Áp dụng Grafana dashboard trên folder staging/UID staging riêng.
- Đánh giá recording/alerting rule mới bằng shadow metrics hoặc staging rule evaluator.
- Sử dụng remote storage tenant validation khác production.

### 23.2. Không tạo hai ingest paths trùng vào cùng TSDB

Một Prometheus canary và production cùng scrape một exporter vào **hai TSDB riêng** không phải lỗi double counting trong một backend. Nhưng nếu cả hai remote_write cùng raw metrics vào **một tenant/backend** rồi dashboard `sum` cả hai copies, có thể nhân đôi số liệu. Phải tách tenancy/labels và query selection đúng.

### 23.3. Các pha rollout

| Pha | Mục tiêu | Điều kiện chuyển pha |
| --- | --- | --- |
| PR/CI | Syntax, unit tests, security và lint | Không có lỗi, owner approve |
| Staging | Discovery/scrape/rules/dashboards thực | Query và alerts staging đúng |
| Canary production | Blast radius nhỏ | Targets/ingest/cardinality/alert delivery ổn |
| Full production | Áp trên các shards/replicas | Không regression, đủ coverage |
| Verification | So actual state và SLO | Có evidence để đóng change |

### 23.4. Lưu ý với HA replicas

Nếu A và B là cặp HA Prometheus, rollout tuần tự có thể duy trì coverage. Tuy nhiên cần xem external labels, remote-write HA dedup, Alertmanager routing, rule evaluations và khả năng chạy phiên bản config hỗn hợp trong giai đoạn chuyển đổi. Không mặc định HA có nghĩa không có gaps.

### 23.5. Kiểm soát thay đổi liên quan đến alerting

Một alert đang critical không nên bị xóa/silence mà không có alternate detector. Khi sửa threshold, giữ “known bad” test cases và theo dõi notification volume. Canary rule có thể mang nhãn/routing staging riêng để không page duplicate production.

## 24. Rollback không giống git reset trên laptop

### 24.1. Các loại rollback

| Loại thay đổi | Rollback thông thường | Điều phải xác minh |
| --- | --- | --- |
| Scrape config YAML | Revert commit → deploy old file → reload | Targets/labels/up trở lại |
| Rule expression/alert | Revert rules → reload | Rule health + expected firing |
| Prometheus Operator CRDs | Revert manifests → GitOps reconcile | CR selection/generated config/rules |
| Grafana JSON | Revert file → sync provisioning | Same stable UID, panels/datasource |
| Grafana datasource | Revert datasource provisioning | Correct URL/UID/auth |
| Alertmanager route | Revert config → apply/reload | Test notification đúng receiver |
| Startup flags/TSDB retention | Revert deployment flags/rollout | Pod health, storage/history consequences |

### 24.2. Một rollback có thể không khôi phục dữ liệu lịch sử

Nếu thay retention làm blocks bị xóa, revert config không tự phục hồi chúng. Nếu bị duplicate scrape ghi nhiều samples một giờ, revert làm data tương lai đúng nhưng lịch sử một giờ vẫn chứa duplicates. Nếu đổi labelset, phần lịch sử sau rollout vẫn mang nhãn mới.

### 24.3. Không rollback bằng cách xóa ngẫu nhiên TSDB/WAL

Xóa TSDB để “dọn” series sai có thể gây mất toàn bộ dữ liệu. Cần backup/restore policy và đánh giá rủi ro theo vận hành thực. Bước đầu tiên thường là ngừng tạo samples sai, sau đó xử lý historical queries/annotations.

### 24.4. GitOps phải ngừng kéo revision lỗi về

Khi rollback live resource thủ công nhưng desired Git vẫn lỗi, controller có thể đồng bộ lỗi trở lại. Rollback bền vững là **revert desired commit/manifest**, hoặc tạm dừng reconcile theo runbook nếu cần emergency fix.

### 24.5. Rollback có thể yêu cầu hai bước tương thích

Nếu dashboard query tên recording rule cũ đã bị xóa, revert chỉ dashboard hoặc chỉ rule không đủ. Cần tìm dependency graph và chọn thứ tự khôi phục producer/consumer để tránh No Data trong quá trình rollback.

## 25. Compatibility matrix: thay đổi nào đòi restart, reload hay provision?

| Thay đổi | Chủ sở hữu runtime | Áp dụng thường gặp | Kiểm chứng quan trọng |
| --- | --- | --- | --- |
| `global.scrape_interval` | Prometheus | Config reload | Sample rate/targets |
| `scrape_configs`/`relabel_configs` | Prometheus | Config reload | SD/Targets/labels/up |
| `rule_files`/rule YAML | Prometheus | Reload file config/rules | `/api/v1/rules`, rule errors |
| `remote_write` | Prometheus | Config reload | Queues/remote freshness |
| TSDB retention/startup flags | Prometheus process/deployment | Restart/rollout | Storage health/history |
| `ServiceMonitor`/`PodMonitor` CR | Prometheus Operator | Reconcile resources | Target discovery/port labels |
| `PrometheusRule` CR | Prometheus Operator | Reconcile/rule reload | Rule group loaded/healthy |
| Alertmanager routes | Alertmanager | Its own config reload/reconcile | Delivery test |
| Grafana dashboard file | Grafana provisioning | File scan/watch/API sync | UID/panels queries |
| Grafana datasource provisioning | Grafana | Provisioning lifecycle/version | UID/auth/query |
| Git branch policy/CODEOWNERS | Git host | Administrative config | Required reviews respected |

Đây là các cơ chế **điển hình**, không thay release notes và implementation của Helm/GitOps controller cụ thể. Một số chart/Operator có reloader sidecar; một số mounts cần Pod restart để thay file. Đọc runtime status, không suy từ tên file.

## 26. Tác động không hiển thị trong một PR diff

### 26.1. Cardinality blast radius

Một relabel copy `pod_uid`, `request_id`, raw URL hoặc user IDs vào metrics labels có thể nhân số series, tăng Go heap, WAL/TSDB, query cost và remote-write backlog. Review không chỉ xem thay đổi bao nhiêu dòng YAML.

### 26.2. Rules và thời gian historical windows

Tăng `evaluation_interval` hoặc thay `[5m]` thành `[1m]` có thể ảnh hưởng alert `for`, rate extrapolation và thưa samples. Thay interval phải review kết quả cảnh báo khi traffic thấp và counter resets.

### 26.3. Dashboard query cardinality

Regex selectors rộng, vector joins `group_left` với nhiều matches, `topk` quá lớn có thể làm panel timeout và ảnh hưởng Prometheus query engine/rule evaluation latency.

### 26.4. HA và duplication

Thêm Prometheus replica mà không cấu hình remote backend HA dedup có thể làm metrics tổng tăng gấp đôi. Dù Git diff chỉ thêm `replicas: 2`, cần review external labels, replica identity, receiver dedup và SLO query.

### 26.5. Notification security

Bổ sung webhook URL hoặc cấu hình receiver mới có thể gửi alert labels/annotations chứa thông tin nội bộ ra ngoài tổ chức. Cần allowlist, TLS/auth, data minimization và owner approval.

## 27. Lab Git-as-code: chuẩn bị một thay đổi có thể review

**Mục tiêu:** tạo một repository thử nghiệm (không phải production repo), đưa Prometheus config/rules/tests/dashboard vào Git, chạy validation, tạo một diff nhỏ, rồi mô phỏng revert. Bài tập dành cho người học tự chạy; worker **không chạy lab và không tạo các files ngoài Markdown được giao**.

### 27.1. Điều kiện

- Linux/macOS hoặc WSL; shell `bash`.
- `git`, `promtool` cùng phiên bản tương thích với Prometheus mục tiêu.
- `jq` để kiểm tra JSON và `curl` nếu muốn chạy smoke-test trên staging server riêng.
- Thư mục tạm **mới**, không ghi đè dữ liệu/TSDB thật.
- Không có token, API key hoặc địa chỉ production trong các files mẫu.

Ví dụ:

```bash
LAB="$(mktemp -d -t prometheus-gitops-XXXXXX)"
cd "$LAB"
git init

mkdir -p prometheus/base/rules prometheus/tests
mkdir -p grafana/dashboards grafana/provisioning/dashboards
mkdir -p ci
```

### 27.2. Tạo các files mẫu

Người học tạo:

```text
prometheus/base/prometheus.yml
prometheus/base/rules/checkout.rules.yml
prometheus/tests/checkout.test.yml
grafana/dashboards/checkout-overview.json
grafana/provisioning/dashboards/dashboards.yml
ci/validate.sh
```

Sử dụng nội dung ví dụ ở các mục 6, 10, 11, 12, 14 và 15. Cần điều chỉnh `rule_files`/path, datasource UID và mounts phù hợp nếu thực sự chạy Prometheus/Grafana trong lab.

### 27.3. Kiểm tra trước commit

```bash
promtool check config --syntax-only prometheus/base/prometheus.yml
promtool check rules prometheus/base/rules/checkout.rules.yml
promtool test rules prometheus/tests/checkout.test.yml
jq -e . grafana/dashboards/checkout-overview.json >/dev/null
git diff --check
```

Trong `checkout.test.yml`, giá trị `rule_files` phải trỏ tới file rules có thể tìm được **từ cách promtool resolve paths trong môi trường chạy**. Nếu chưa chắc, test tối giản bằng cách copy cặp rules/test vào cùng một thư mục và dùng `rule_files: [checkout.rules.yml]` khi chạy từ thư mục ấy; đừng để test PASS ngầm trên một rule file khác cùng tên.

### 27.4. Ghi commit baseline

```bash
git add prometheus grafana ci
git diff --cached --check
git commit -m "chore(observability): establish versioned Prometheus and Grafana baseline"
git log --oneline -1
```

Git có thể yêu cầu đặt identity commit trong repository lab. Không thay đổi cấu hình `--global` của user nếu không được phép; có thể dùng `git -c user.name=... -c user.email=... commit ...` với identity được cấp trong môi trường thực hành.

### 27.5. Mở nhánh thay đổi

```bash
git switch -c change/checkout-alert-window
```

Ví dụ thay alert `for: 10m` thành `for: 5m`. Đây là thay đổi làm alert có thể firing sớm hơn, cần **bổ sung expected alert timeline** trong `checkout.test.yml` và giải thích trade-off noise/latency.

### 27.6. Xem diff trước khi PR

```bash
git diff -- prometheus/base/rules/checkout.rules.yml
git diff -- prometheus/tests/checkout.test.yml
git diff --check
```

Review phải đọc *cả* threshold/`for`, dữ liệu test, labels, dashboard dependencies và rollout note; không chỉ vì diff hai dòng mà bỏ qua blast radius.

### 27.7. Viết mô tả PR có điều kiện nghiệm thu

Ghi: “Alert firing tại t=6m thay vì t=11m nếu condition bắt đầu true tại t=1m”, minh họa mục tiêu chuyển từ `for=10m` sang `for=5m`. Chọn timestamps theo evaluation interval/test data thực, không nói một cách mơ hồ “nhanh hơn một chút”.

### 27.8. Thử staging trước production

Nếu có Prometheus staging được cấp quyền:

1. Deploy rules đúng owner pipeline.
2. Đọc lại `/api/v1/rules`, xem expression/health.
3. Kiểm tra alert state trên dữ liệu staging an toàn.
4. Xác minh Alertmanager test receiver, không page production on-call.
5. Theo dõi missed evaluations, rule group duration và load.

### 27.9. Rollback thử nghiệm

Trên môi trường lab, có thể dùng `git revert` của commit thay đổi nếu commit đã được tạo và muốn giữ lịch sử:

```bash
git log --oneline
git revert <CHANGE_COMMIT_SHA>
```

`<CHANGE_COMMIT_SHA>` chỉ là placeholder trong ví dụ shell, không phải lệnh để copy nguyên văn; thay bằng SHA thực và review diff trước khi chạy. Với môi trường GitOps, bước tiếp theo là **merge/sync revision mới** rồi xác minh runtime, không chỉ revert ở laptop.

### 27.10. Kết quả học tập

Người học nộp:

- Một baseline commit.
- Một PR/diff nhỏ có test sửa tương ứng.
- Log output của `check config`/`check rules`/`test rules`/JSON parse.
- Một canary verification checklist đã điền.
- Một rollback plan nêu đúng file, revision và điều kiện khôi phục.

## 28. Lab negative: một thay đổi hợp lệ về cú pháp nhưng sai nghiệp vụ

Giả sử team muốn tính tỷ lệ lỗi toàn service nhưng viết:

```promql
avg by(service) (
  sum by(service, instance) (
    rate(http_requests_total{code=~"5.."}[5m])
  )
  /
  sum by(service, instance) (
    rate(http_requests_total[5m])
  )
)
```

Biểu thức có thể **parse thành công** nhưng lấy trung bình tỷ lệ mỗi instance **không trọng số**.

### 28.1. Tạo số dễ tính

- Instance a: 1 request/s, 50% lỗi.
- Instance b: 9 requests/s, 0% lỗi.

Tính đúng:

\[
\frac{0.5+0}{1+9}=0.05=5\%.
\]

Biểu thức trung bình tỷ lệ hai instances:

\[
\frac{50\%+0\%}{2}=25\%.
\]

### 28.2. Chứng minh lỗi bằng test

Tạo `promql_expr_test` với synthetic input counters tăng đều và expected `0.05`, không phải `0.25`. Lệnh `promtool check rules` vẫn PASS vì syntax hợp lệ, nhưng `promtool test rules` phải FAIL nếu đang dùng expression unweighted.

### 28.3. Sửa có chủ đích

Dùng:

```promql
sum by(service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by(service) (
  rate(http_requests_total[5m])
)
```

Sau sửa, test PASS cho case đã xây dựng, rồi thêm case missing data và zero traffic. Không sửa expected thành 25% để CI xanh.

### 28.4. Rủi ro với SLO

Nếu alert error ratio sai do unweighted average, dịch vụ có thể page quá mức hoặc không page khi tải cao có lỗi. Đây là ví dụ vì sao quản lý Git phải kèm **unit tests semantics**, không chỉ lint YAML.

## 29. Lab negative: sửa dashboard bằng UI rồi bị file provisioning ghi đè

Giả định Grafana dashboard `uid=checkout-overview` đang được file provider quản lý.

### 29.1. Nếu `allowUiUpdates: false`

Người dùng không lưu được thay đổi trực tiếp trong provisioned dashboard; cần export/PR/sync. Đây là hành vi mong muốn cho Git-as-source-of-truth.

### 29.2. Nếu `allowUiUpdates: true`

Người dùng có thể lưu bản trong Grafana DB. Khi source file trong Git/synced filesystem thay đổi, Grafana provisioning **ghi đè** DB dashboard kể cả khi `version` trong JSON thấp hơn.

### 29.3. Bài kiểm chứng staging

Trong một **Grafana staging instance được cấp quyền**:

1. Import/provision dashboard có `uid=checkout-overview`.
2. Kiểm tra dashboard URL/UID.
3. Chỉnh title/panel theo cơ chế đang bật và ghi lại kết quả UI.
4. Cập nhật file JSON trong staging datasource mount (đúng provider).
5. Đợi polling, ví dụ `updateIntervalSeconds=30`.
6. Xem dashboard revert/overwrite theo file source.
7. Quay về `allowUiUpdates=false` nếu policy chọn Git là nguồn chân lý.

Không thực hiện thử nghiệm trên dashboard production đang dùng cho incident response.

### 29.4. Vì sao cần UID ổn định?

Nếu mỗi export sinh UID mới, Grafana có thể tạo dashboard khác thay vì update đúng bản, khiến links trong runbooks và alert annotations gãy. Unit/JSON lint không đủ bắt lỗi này; cần test uniqueness trong repository và runtime lookups.

## 30. Runbook: Prometheus reload không áp dụng cấu hình mới

### 30.1. Triệu chứng

- GitOps Synced hoặc Deployment mới hoàn tất.
- `Status → Configuration` vẫn cho thấy scrape job cũ.
- `prometheus_config_last_reload_successful=0`.
- Target inventory/recording rules không thay đổi như PR mong đợi.
- Logs có lỗi parse/missing rule file/relabel config invalid.

### 30.2. Thu evidence trước khi sửa

Ghi: commit SHA, deployed artifact revision, thời điểm apply, config source path, Prometheus server/Pod, reload attempt/error, runtime API output. Tránh paste nội dung có secrets vào public issue.

### 30.3. Kiểm tra validator

```bash
promtool check config --syntax-only prometheus/base/prometheus.yml
promtool check rules prometheus/base/rules/checkout.rules.yml
```

Với release artifact đã render vào filesystem đúng paths, chạy thêm `promtool check config` **không có `--syntax-only`** để kiểm tra referenced files. Nếu thiếu paths hoặc file trong mount, đây có thể là nguyên nhân runtime fail dù repo CI syntax PASS.

### 30.4. Check đúng file loaded

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

Đây là endpoint demo. Với production TLS/auth, gọi URL đã bảo vệ và đúng process. Xem `--config.file`, ConfigMap mount, reloader/Operator logs và SHA của artifact.

### 30.5. Sửa và reload có kiểm soát

Sửa config/rule file nguồn đã được owner duyệt → deploy → reload qua SIGHUP, lifecycle API đã bảo vệ hoặc Operator flow. Nếu thay startup flag, dùng rollout/restart thay vì chờ reload.

### 30.6. Nghiệm thu

- `prometheus_config_last_reload_successful=1` ở lần reload mới.
- `Status → Configuration` có job/labels mong đợi.
- `/api/v1/rules` có rule group và rule health tốt.
- Targets và scrape count đúng.
- Ingest/cardinality không tăng ngoài budget.
- Không phát sinh alert flood/no data bất ngờ.

### 30.7. Rollback nếu chưa khôi phục

Revert PR/change và redeploy previous known-good artifact. Đảm bảo controller không kéo bản lỗi trở lại; đánh dấu incident và lưu evidence.

## 31. Runbook: dashboard Git đúng nhưng Grafana vẫn không hiện thay đổi

### 31.1. Kiểm tra thay đổi đã vào filesystem nào?

- Commit SHA nào được sync?
- File JSON có mặt tại `options.path` bên trong **Grafana container** không?
- Dashboard provider tên/`orgId` đúng không?
- Grafana provisioning có logs parse/permission error không?

### 31.2. Polling/watch semantics

Nếu provider `updateIntervalSeconds<=10` dựa vào filesystem watch và mount không phát watch events, dashboard có thể chậm hoặc không được reload theo cách bạn mong đợi. Thử tăng interval lên `30` để buộc polling trong staging, không reload/restart production không có change process.

### 31.3. Kiểm tra JSON model và UID

- JSON parse được bằng `jq`.
- File format đúng Grafana version/provider (Classic/V2).
- `uid` không trùng với dashboard khác.
- Folder/provider không bị nhầm.
- Datasource UID tham chiếu có tồn tại.

### 31.4. UI edit conflicts

Nếu `allowUiUpdates=true`, bản DB do UI chỉnh có thể bị file overwrite. Quay về Git as truth và nêu policy rõ; nếu cần lấy thay đổi UI, export → review → commit trước khi sync file khác.

### 31.5. Deleted file side effects

Nếu PR xóa dashboard JSON và `disableDeletion=false`, provisioning có thể xóa dashboard khỏi DB. Khôi phục file bằng Git revision cũ và sync lại; URL/UID cần được kiểm tra để bảo toàn links.

### 31.6. Nghiệm thu

Dashboard UID ổn định, panel queries trả samples trong khung thời gian mới, templating variables hoạt động, service SLI đúng và người dùng thấy phiên bản file mới.

## 32. Runbook: sau đổi rule, alerts mất hoặc flooding

### 32.1. Phân loại biểu hiện

- Alert query không trả series: metric name/labels thay, recording rule thiếu.
- Alert Pending mãi: condition không duy trì đủ `for` hoặc evaluation failures.
- Alert Firing nhưng không tới on-call: Alertmanager route/receiver/network/silences.
- Alert storm: threshold/`for` quá nhạy, nhiều replicas duplicate, matcher rộng, label explosion.

### 32.2. Kiểm tra rule runtime trước

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

Dùng endpoint thực có quyền và auth, không dựa vào output của Git file alone. Xem `health`, `lastError` và `state` pending/firing.

### 32.3. Query source metrics

Tách numerator/denominator và label selectors; tránh chỉ query boolean alert expression khi nó đã trả vector rỗng. Xem target `up`, recording rule outputs, timestamp freshness và remote backend nếu dùng.

### 32.4. Kiểm tra Alertmanager độc lập

- Alerts từ Prometheus có được gửi?
- Route match `team`/`severity` đúng?
- Có silences/inhibitions đang chặn không?
- Test receiver/notification channel có nhận?
- Watchdog heartbeat còn tới external checker không?

### 32.5. Phản ứng khi flooding

Không xóa toàn bộ alerts để hết ồn. Dùng silencing có expiry/owner khi cần, sửa threshold/labels hoặc route qua PR, giữ detector thay thế cho critical incidents. Ghi danh sách alerts chịu ảnh hưởng.

### 32.6. Rollback

Revert rule/config/Alertmanager change tương ứng. Nếu cả expression và route đổi, có thể cần rollback cả hai theo thứ tự đảm bảo không mất khả năng phát hiện/notification.

## 33. Runbook: GitOps báo Synced nhưng ServiceMonitor không có targets

GitOps đã apply `ServiceMonitor` là bước quản lý tài nguyên, chưa chắc Prometheus chọn nó.

### 33.1. Kiểm tra selectors

- Prometheus CR `serviceMonitorNamespaceSelector` chọn namespace chứa Monitor chưa?
- `serviceMonitorSelector` match metadata labels của Monitor chưa?
- Monitor `spec.namespaceSelector` chọn namespace chứa Service chưa?
- Monitor `spec.selector` match **Service.metadata.labels** chưa?
- Service `spec.selector` match Pods và có EndpointSlices chưa?

### 33.2. Named Service port

`ServiceMonitor.spec.endpoints[].port` chọn tên `Service.spec.ports[].name`, không phải numeric port. Một đổi tên port trong Service có thể làm target biến mất khỏi generated scrape selection.

### 33.3. RBAC

Runtime Prometheus SA cần list/watch Pods/Services/EndpointSlices tùy discovery role. Operator controller SA có quyền rộng hơn không thay thế cho runtime SA.

### 33.4. Kiểm tra generated config

Nếu Monitor không được chọn, job có thể vắng khỏi `Status → Configuration`. Nếu job có nhưng targets bị drop, xem relabeling/discovered labels qua `/api/v1/targets`. Nếu target UP nhưng metric vắng, xem metric relabeling/exporter.

### 33.5. Nghiệm thu

Không dừng ở “CR object tồn tại”. Phải xác minh **từ ServiceMonitor selector tới Service/Pod Endpoint → active target → up → metric family → recording rule/dashboard**.

## 34. Rollback drill có kiểm soát

Một bài thử rollback ở staging nên có:

1. Baseline known-good commit A.
2. Commit B đổi một rule/dashboard có thể quan sát khác biệt.
3. Lưu SHA của A/B và mục tiêu.
4. Deploy B qua chính pipeline của môi trường.
5. Xác minh actual state B.
6. Revert commit B qua Git và sync revision C.
7. Xác minh runtime đã nhận nội dung tương đương A.
8. Kiểm tra alerts/dashboards/targets không mất dữ liệu hoặc thiếu coverage.
9. Ghi thời gian phát hiện, thời gian rollback và những dependencies còn trễ.

### 34.1. Rollback không làm sạch lịch sử metrics

Nếu B sinh nhãn/metric mới trong 15 phút, sau revert còn historical samples trong TSDB. Dashboard có thể hiển thị hai đoạn labelset trên range dài. Cần annotation/cách query lịch sử có chủ đích, không xóa WAL để “đúng hình”.

### 34.2. Rollback cần điều kiện dừng

Ví dụ: “Sau 5 phút apply, nếu target count giảm trên 10% so baseline hoặc rule evaluation errors >0 kéo dài, halt rollout và rollback.” Đây là policy **minh họa**, phải chọn theo SLA/scrape intervals và workloads thực, không áp chung mọi cluster.

### 34.3. Khi API mất kết nối

Nếu Prometheus A không truy cập được, không thể dùng chính A để chứng minh rollback thành công. Dùng Prometheus B/meta-monitor, blackbox probe và controller/POD status ở failure domain khác.

## 35. Checklist thay đổi: từ issue tới đóng change

### 35.1. Thiết kế

- [ ] Mục tiêu và lý do thay đổi được mô tả bằng một câu có thể kiểm chứng.
- [ ] Có owner dịch vụ, owner monitoring và on-call reviewer.
- [ ] Xác định nguồn chân lý: plain Prometheus YAML, Operator CRDs, Grafana provisioning/API, hay Alertmanager.
- [ ] Inventory consumers của metric/rule/dashboard được đụng tới.
- [ ] Biết labels/metric names/units/histogram schema trước-sau.
- [ ] Có baseline target count, active head series, ingestion rate và alert volume.
- [ ] Blast radius (namespace/cluster/tenant/replica) được ghi rõ.
- [ ] Tác động tới availability, latency, SLO/error budget, cardinality đã được tính.
- [ ] Tài nguyên chứa secrets chỉ dùng references/managed secret store.

### 35.2. Git và review

- [ ] Mọi file config/rules/dashboard chịu thay đổi nằm trong version control.
- [ ] PR có diff nhỏ, không chứa thay đổi không liên quan.
- [ ] Không commit bearer tokens, API keys, SMTP passwords hoặc webhook secrets.
- [ ] CODEOWNERS/required approvals thực sự được Git host áp dụng.
- [ ] PR có đầy đủ mục tiêu, rủi ro, validation evidence, rollout và rollback.
- [ ] Alert severity/routing có on-call approve.
- [ ] Rename recording rule đã có kế hoạch migration consumers.
- [ ] UID dashboard ổn định và không trùng.
- [ ] Datasource UID được khai báo và hiện diện trong environments tương ứng.
- [ ] Git tags/commit SHA và artifact digest traceable.

### 35.3. Validation

- [ ] `promtool check config --syntax-only` PASS ở môi trường CI chưa stage external paths.
- [ ] `promtool check rules` PASS.
- [ ] `promtool test rules` PASS với expected values/labels và thời điểm alert.
- [ ] Full `promtool check config` PASS trên rendered/release filesystem đúng referenced paths.
- [ ] Grafana JSON parse/schema/provider syntax được kiểm tra.
- [ ] Dashboard query semantics và datasources được smoke-test trong staging.
- [ ] Alertmanager `amtool check-config` PASS nếu có thay đổi routing.
- [ ] Kubernetes manifests được render/diff theo đúng kustomize/Helm version.
- [ ] Target discovery/relabeling được test trong staging với real metadata.
- [ ] Negative cases: metric absent, counter reset, low traffic, label mismatches có kiểm thử.
- [ ] Prometheus/promtool, Grafana và Operator versions được pin/đối chiếu support.
- [ ] Có ít nhất một cách kiểm tra runtime state không phụ thuộc vào Git diff.

### 35.4. Rollout

- [ ] Staging có owner/channels tách production.
- [ ] Canary scope nhỏ, không tạo double write vào cùng logical backend.
- [ ] CD/GitOps đã sync đúng commit/revision.
- [ ] Nếu sửa config file, reload đã chạy và thành công.
- [ ] Nếu sửa startup flags, kế hoạch rolling restart/HA được duyệt.
- [ ] Nếu dùng Operator, CR được chọn và generated config/rules đã xuất hiện.
- [ ] Alertmanager routing không âm thầm gửi test alerts tới production on-call.
- [ ] Grafana provisioning path đúng và dashboard UID không đổi.
- [ ] Không xóa resources do `prune` hoặc `disableDeletion=false` ngoài kế hoạch.
- [ ] Quan sát đủ thời gian so với scrape_interval/evaluation_interval/for và provision polling.

### 35.5. Nghiệm thu/rollback

- [ ] Runtime config API phản ánh ý định mới.
- [ ] `prometheus_config_last_reload_successful=1` trên lần reload vừa thực hiện.
- [ ] Target count, down count và service discovery đúng với expected inventory.
- [ ] TSDB head series/append rate không regression.
- [ ] Recording/alerting rule health và actual query values đúng.
- [ ] Grafana variables/panels hiển thị dữ liệu recent đúng.
- [ ] Alertmanager routing/delivery nhận đúng và Watchdog hoạt động nếu áp dụng.
- [ ] Đã có điều kiện dừng rollout và bản rollback known-good.
- [ ] Nếu rollback, desired Git cũng được sửa/reconcile, không chỉ live object.
- [ ] Impact tới historical TSDB được ghi chú, không tự xóa data.
- [ ] Change log có SHA, deploy time, owner, tests, incident links và kết quả.

## 36. Bài tập ôn tập — có đáp án

### Bài 1. “Git đã merge” có bằng “Prometheus đã reload” không?

*Đáp án:* Không. Git là desired state; file phải được triển khai rồi nạp bằng reload hoặc Operator reconciliation. Xác minh qua config API, rule API và reload metrics.

### Bài 2. Prometheus lấy thông số nào từ startup flags thay vì YAML?

*Đáp án:* Ví dụ TSDB path/retention và web listen flags. Các thay đổi này thường cần rollout/restart, không chỉ reload `prometheus.yml`.

### Bài 3. Lệnh reload HTTP của Prometheus là gì?

*Đáp án:* `POST /-/reload` khi `--web.enable-lifecycle` đã bật và endpoint được bảo vệ; cũng có thể gửi SIGHUP tới process.

### Bài 4. Nếu reload YAML mới sai, điều gì xảy ra?

*Đáp án:* Thay đổi không được áp dụng; server có thể tiếp tục chạy cấu hình cũ. Kiểm tra logs, runtime config và `prometheus_config_last_reload_successful`.

### Bài 5. `promtool check config` có chứng minh target Kubernetes đã xuất hiện không?

*Đáp án:* Không. Nó xác minh cấu hình, không chứng minh Kubernetes RBAC/selector/endpoint hoạt động. Phải kiểm tra discovery/Targets và `up`.

### Bài 6. Khi CI không mount `/etc/prometheus/rules` thì dùng gì?

*Đáp án:* Có thể dùng `promtool check config --syntax-only` cho cấu trúc rồi `check rules`/`test rules` trên repository, và kiểm tra đầy đủ config trên rendered release filesystem đúng paths.

### Bài 7. `promtool test rules` kiểm tra được notification đến PagerDuty không?

*Đáp án:* Không. Nó test PromQL/alerts trên synthetic data; notification delivery cần test Alertmanager/kênh nhận staging.

### Bài 8. Rule ratio tính từ Counter nên dùng thứ tự nào?

*Đáp án:* `sum(rate(counter))` từng source trước aggregation; với ratio service, tổng error rates chia tổng all rates.

### Bài 9. Tính chi phí đổi scrape_interval 30s → 15s với 100.000 series.

*Đáp án:* Approx samples/s từ 3.333 lên 6.667, gần gấp đôi nếu số series giữ nguyên và scrape thành công. Chưa tính overhead khác.

### Bài 10. Một recording rule đổi tên nhưng expression giống nhau, có breaking change không?

*Đáp án:* Có nếu dashboards/alerts dùng tên metric cũ. Cần migration plan, có thể song song tên cũ/mới tạm thời.

### Bài 11. Đổi `severity=critical` thành `warning` là chỉ đổi giao diện?

*Đáp án:* Không. Có thể thay route/receiver/on-call escalation, cần owner duyệt.

### Bài 12. Tại sao `CODEOWNERS` trong repo chưa đủ?

*Đáp án:* Git host còn cần branch protection/required approvals; tên teams phải tồn tại và owners phải hiểu metric semantics.

### Bài 13. Grafana dashboard `uid` khác `id` thế nào?

*Đáp án:* UID là định danh ổn định dùng URL/provisioning. Numeric id là DB-specific, không nên hardcode khi chuyển môi trường.

### Bài 14. `allowUiUpdates: false` có ý nghĩa gì?

*Đáp án:* Người dùng không thể lưu trực tiếp thay đổi trên dashboard provisioned qua UI; thay đổi phải được đưa vào source provisioning/Git.

### Bài 15. `allowUiUpdates: true` có làm file tự cập nhật vào Git không?

*Đáp án:* Không. UI save lưu DB, file provisioning sau đó có thể overwrite bản DB khi source thay đổi.

### Bài 16. `version` trong dashboard JSON cao hơn có chặn overwrite không?

*Đáp án:* Không theo Grafana file provisioning behavior; provisioning có thể ghi đè bất chấp JSON version thấp/cao.

### Bài 17. `disableDeletion: false` có rủi ro gì?

*Đáp án:* Xóa dashboard file khỏi provisioning source có thể khiến Grafana xóa dashboard tương ứng khỏi DB.

### Bài 18. `updateIntervalSeconds=5` khác `30` thế nào?

*Đáp án:* ≤10s có thể dựa filesystem watch events, còn >10s dùng polling. Với mounts không phát watch events, 30s polling có thể đáng tin cậy hơn.

### Bài 19. Grafana dashboard còn panels nhưng No Data ngay sau deploy. Kiểm tra gì?

*Đáp án:* Datasource UID/URL/permissions, recording rule name/labels, query selectors, target/rule health và data freshness.

### Bài 20. ServiceMonitor có CR nhưng không sinh target. GitOps Synced nghĩa là gì?

*Đáp án:* Resource đã được apply/sync, nhưng chưa chứng minh Prometheus CR selectors, Service labels/ports, EndpointSlices và runtime discovery đúng.

### Bài 21. `ServiceMonitor.endpoints.port` trỏ tới gì?

*Đáp án:* Tên Service port (field `Service.spec.ports[].name`), không phải numeric port string.

### Bài 22. PrometheusRule ở namespace `payments` có metadata `team=checkout` nhưng không được chọn. Xem gì?

*Đáp án:* Prometheus CR `ruleNamespaceSelector` và `ruleSelector`, Operator-generated rules, then runtime `/api/v1/rules`.

### Bài 23. Argo CD Synced có bảo đảm Prometheus reload success không?

*Đáp án:* Không. Controller-level sync và process-level load là hai lớp khác nhau.

### Bài 24. Argo CD `prune`/Grafana `disableDeletion` liên quan gì tới Git PR xóa file?

*Đáp án:* Xóa khỏi desired state có thể dẫn tới xóa Kubernetes resource/dashboard runtime. Phải review việc xóa như một thay đổi thực chứ không chỉ “dọn file”.

### Bài 25. Hai Prometheus canary/primary cùng remote_write identical metrics vào một tenant. Có rủi ro gì?

*Đáp án:* Duplicate samples/double counting hoặc backend HA dedup conflicts nếu không có hợp đồng labels, owner và tenant isolation.

### Bài 26. Rollback Git commit có hồi phục TSDB blocks đã bị retention xóa không?

*Đáp án:* Không. Rollback config không tự phục hồi dữ liệu lịch sử đã bị xóa; cần backup/restore riêng.

### Bài 27. Metric `prometheus_config_last_reload_successful=1` có chắc đang chạy Git HEAD không?

*Đáp án:* Không. 1 chỉ báo lần reload gần nhất thành công. So runtime config và deploy SHA/reload timestamp.

### Bài 28. Nếu external secret đã bị revoke, revert config cũ tham chiếu token đó có hoạt động không?

*Đáp án:* Không nhất thiết. Credentials cần lifecycle/rollback plan riêng, không tái sử dụng revoked secrets.

### Bài 29. Có nên cho PR validator token cluster-admin để thử `kubectl apply` không?

*Đáp án:* Không. CI PR nên read-only; apply production cần CD controller/approval với quyền tối thiểu.

### Bài 30. Một panel last 24h vẫn vẽ đường sau khi metric đã ngừng sinh 10 phút, có chứng minh rollout khỏe không?

*Đáp án:* Không. Historical data có thể còn; cần recent-window query, sample timestamp freshness, external health probe.

### Bài 31. Một rule mới alert Firing nhưng người trực chưa nhận được gì. Vòng nào cần kiểm tra?

*Đáp án:* Prometheus→Alertmanager→routing/receiver/contact point/network/inhibition/silence. Alert Firing không tương đương delivery.

### Bài 32. Vì sao dùng `absent(...)` không thay được target inventory?

*Đáp án:* `absent(up{job="checkout"})` chỉ phát hiện toàn job không có series; mất một target trong nhiều targets không khiến toàn vector rỗng.

### Bài 33. Khi xảy ra incident, sửa trực tiếp Prometheus config có được không?

*Đáp án:* Có thể khi policy break-glass cho phép, nhưng phải log và reconcile về Git sau đó để không bị GitOps overwrite/mất audit.

### Bài 34. Một PR đổi regex relabel `prod` thành `.*prod.*` có rủi ro gì?

*Đáp án:* Match cả `nonprod/preprod` tùy metadata, có thể scrape ngoài scope, tăng cardinality, chi phí và rủi ro dữ liệu.

### Bài 35. Vì sao cần test missing/zero traffic ngoài happy path?

*Đáp án:* PromQL empty vector, NaN/denominator 0 và alert traffic gating có hành vi khác với lúc đầy đủ mẫu; có thể che mất sự cố.

### Bài 36. Một thay đổi dashboard làm UID mới được sinh mỗi lần deploy, triệu chứng?

*Đáp án:* Dashboard duplicates, URLs/runbook links gãy, provisioning update không tìm đúng resource. Giữ UID ổn định.

## 37. Câu hỏi phỏng vấn và gợi ý trả lời

**1.** GitOps là gì trong monitoring stack và đâu là ranh giới với runtime verification?

*Gợi ý:* Git desired state, controller reconciliation, process reload và query/alert checks sau deploy.

**2.** Vì sao cần `promtool check config`, `check rules` và `test rules` riêng?

*Gợi ý:* Schema, parse/PromQL, semantic expected values/alert times. Không cái nào thay HTTP integration.

**3.** Xây dependency graph khi đổi một label `job` như thế nào?

*Gợi ý:* Scrape → TSDB → recording rules → alerts → Alertmanager; song song dashboards/datasource và remote write.

**4.** Khi nào cần rollback rule cùng dashboard?

*Gợi ý:* Recording metric được rename hoặc query labels đổi; consumer và producer phải tương thích.

**5.** Với Grafana provisioning, tại sao UI edits đôi khi biến mất?

*Gợi ý:* File is source of truth; allowUiUpdates có thể lưu DB nhưng file update overwrites, kể cả JSON version thấp.

**6.** Dashboard UID quan trọng với vận hành ra sao?

*Gợi ý:* Stable URLs, cross-links, provisioning identity, avoid duplicates.

**7.** So sánh ServiceMonitor selector, Service label, EndpointSlice và Prometheus CR selector.

*Gợi ý:* Bốn cấp selection/ownership riêng, Sync success không chứng minh target active.

**8.** Cách phân loại failed Prometheus reload?

*Gợi ý:* Syntax/schema, referenced file missing, mount path, reloader not triggered, generated config, runtime readback.

**9.** Vì sao đẩy thêm canary Prometheus có thể làm méo SLO?

*Gợi ý:* Hai scrape paths remote write vào một logical TSDB có thể double count; cần isolation/dedup.

**10.** Cơ chế bảo vệ PR chứa secret thế nào?

*Gợi ý:* Secrets refs, scanners, least privilege, rotation khi lộ, no plaintext CI logs.

**11.** Rollback dưới Argo CD auto-sync khác `kubectl apply` thủ công ở đâu?

*Gợi ý:* Desired Git revision và reconciliation, manual live state có thể bị overwrite.

**12.** Nếu CI xanh nhưng Grafana panel sai, thêm những loại test nào?

*Gợi ý:* Datasource UID availability, query smoke tests, rendered dashboard schema, staging Grafana, recent samples và user-facing visual review.

## 38. Tình huống thực tế để ra quyết định

### 38.1. Case A — Một PR đổi scrape interval và memory tăng

Nhóm observability rút `scrape_interval` từ 30s xuống 10s để có dữ liệu mịn hơn, nhưng không điều chỉnh capacity.

**Tín hiệu:** `prometheus_tsdb_head_samples_appended_total` rate tăng gần 3 lần, WAL/remote queue bandwidth tăng, CPU tăng. Head series count có thể không đổi dù sample throughput tăng.

**Cách xử lý:** Đối chiếu baseline, tính lại samples/s và storage/remote-write budget; cân nhắc chỉ áp interval thấp cho jobs thực sự cần. Nếu vượt ngân sách, revert config theo Git và reload; không xóa TSDB.

### 38.2. Case B — Rule rename làm dashboards No Data

Một PR rename `service:http_requests:rate5m` thành `service:http_requests:rate2m` rồi xóa metric cũ ngay. Prometheus rules khỏe, nhưng Grafana nhiều panels No Data.

**Cách xử lý:** Inventory consumers, phục hồi tên cũ tạm thời hoặc migrate dashboards/alerts đồng bộ, nghiệm thu per-panel; ghi compatibility window trước khi loại metric cũ.

### 38.3. Case C — PrometheusRule CR đã apply nhưng alert không xuất hiện

Argo CD Synced cho `PrometheusRule` checkout nhưng Prometheus CR `ruleSelector` không match metadata label `team=checkout`, hoặc `ruleNamespaceSelector` không chứa namespace `payments`.

**Cách xử lý:** Kiểm tra CR selectors, generated rule files và `/api/v1/rules`. Không làm nó hiện bằng cách thêm query PromQL hằng `vector(1)` hoặc sửa Grafana dashboard.

### 38.4. Case D — Alertmanager route bị đổi làm mất paging

Config mới có matcher `team="checkouts"` nhưng Prometheus alerts mang `team="checkout"`. Alerts vẫn firing ở Prometheus, người trực không nhận.

**Cách xử lý:** Test route/matcher trên labels thật, kiểm tra silences/receivers/notification delivery, rollback route nếu critical, đưa negative routing test vào staging và CODEOWNERS.

### 38.5. Case E — Dashboards biến mất sau “dọn” JSON

Một PR xóa `grafana/dashboards/checkout-overview.json` vì tưởng đã đổi sang dashboard mới. Provider dùng `disableDeletion: false`.

**Cách xử lý:** Khôi phục file/UID từ Git theo PR đã duyệt, đồng bộ và xác minh dashboard; tiếp đó thiết lập deprecation policy, soft-delete review và danh sách links trong runbooks.

### 38.6. Case F — GitOps cứ ghi đè emergency fix

Trong incident, kỹ sư `kubectl edit` một `ServiceMonitor` để sửa endpoint, target UP trong vài giây nhưng ngay sau đó lại DOWN.

**Cách xử lý:** Xác minh Argo CD/Flux desired state và auto-reconciliation; tạo emergency PR/revert change, hoặc dùng break-glass suspend flow có thời hạn. Đóng incident phải reconcile Git và audit ai sửa.

## 39. Tổng kết và tài liệu tham khảo

### 39.1. Các nguyên tắc quan trọng nhất

1. **Git ghi desired state, runtime quyết định actual state.** Merge PR không đồng nghĩa Prometheus/Grafana đã nạp thay đổi.
2. Quản lý **config**, **recording/alerting rules**, **Alertmanager routing** và **Grafana dashboards** bằng những cơ chế apply/verify phù hợp từng tài nguyên.
3. Repository layout/owners/tên metric/datasource/dashboard UID cần ổn định để có audit trail và rollback.
4. Thay đổi Prometheus YAML thường cần **reload**; các startup flags/TSDB retention thường cần rollout/restart.
5. `promtool check config`/`check rules`/`test rules` giải quyết các tầng khác nhau; **không** tự chứng minh scrape và notification delivery.
6. Khi CI không stage paths production, `--syntax-only` giúp validate config cấu trúc, nhưng **release cần full validation** trên rendered filesystem thực.
7. Recording rules nên có synthetic unit tests tính tay; alert `for`/traffic gate và missing-data cases cần test riêng.
8. Dashboard JSON nên có stable `uid`; file provisioning có thể overwrite UI edits bất kể JSON `version`.
9. `allowUiUpdates=false` hỗ trợ Git as source of truth, `updateIntervalSeconds>10` dùng polling khi filesystem watches không tin cậy.
10. Xóa file Grafana/CR dưới chính sách delete/prune có thể **xóa tài nguyên runtime**; review như thay đổi chức năng.
11. Prometheus Operator có các selector ở nhiều lớp; CR apply/sync thành công không chứng minh target/rule được chọn.
12. GitOps auto-sync/self-heal/prune có semantics riêng; rollback phải sửa **desired Git revision**, không chỉ live object.
13. Credentials phải nằm trong secret store, Git chỉ chứa safe references, CI/CD dùng least privilege.
14. Canary/staging phải cô lập để tránh double scrape/write gây sai dữ liệu.
15. Post-deploy phải quan sát targets, TSDB samples/series, rule errors, remote freshness, Grafana panels và notification path.
16. Rollback config không tự sửa dữ liệu lịch sử đã ingest sai hoặc bị retention xóa; cần annotation/restore plan riêng.
17. Mọi thay đổi cần owner, PR review, tests, release SHA, drift detection và runbook có điều kiện dừng.
18. Bài này chỉ hoàn thành **ghi nội dung STEP 4 NEW**; chạy lab/CI thực tế và Content QA chuyên môn STEP 6 là những bước độc lập.

### 39.2. Tài liệu chính thức và chuyên sâu

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `rule_files`, `remote_write`, runtime reload và flags.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/healthy`, `/-/ready`, `POST /-/reload` và `--web.enable-lifecycle`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/config`, `/api/v1/rules`, `/api/v1/targets`.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config --syntax-only`, `check rules`, `test rules`, `check service-discovery`.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): synthetic `input_series`, `promql_expr_test` và `alert_rule_test`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): `rule_files`, rule group evaluation và syntax validation.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, labels/annotations và alert state.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase` và histogram functions.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): counter/gauge/histogram semantics.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): queue/backpressure và ingestion cost.
- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/): routing, receivers, repeat/group intervals và matchers.
- [Grafana — Provision Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/): datasources, dashboards as files, `allowUiUpdates`, `disableDeletion`, `updateIntervalSeconds`.
- [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/): UID, ID, panels và model structure.
- [Grafana — Dashboard management best practices](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/): dashboard maintainability và consistent queries.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `PrometheusRule`, `ServiceMonitor`, `PodMonitor`, Prometheus/Alertmanager CRs.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): labels/selector reconciliation, generated config và discovery.
- [Argo CD — Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/): auto-sync, prune, self-heal, rollback interactions.
- [Kubernetes — Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/): base/overlays và rendering manifests.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret objects, RBAC và bảo vệ credentials.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): roles, bindings và least privilege.
- [OpenGitOps Principles](https://opengitops.dev/): declarative desired state, versioning, agents và continuous reconciliation.
