# Đưa kiểm tra vào CI và lưu bằng chứng phục vụ thay đổi cấu hình

## 1. Tại sao cấu hình Prometheus phải đi qua CI?

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, một thay đổi nhỏ trong `scrape_configs`, discovery/relabeling, PromQL, recording/alerting rules, remote write hoặc retention có thể làm biến mất hàng nghìn series, tăng cardinality, gây cảnh báo sai hoặc khiến hệ thống quan sát bị mù. YAML hợp lệ về cú pháp **không đồng nghĩa** với cấu hình an toàn về hành vi.

Ví dụ nhóm vận hành thay:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_app]
    action: keep
    regex: "payments"
```

thành:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_app]
    action: keep
    regex: "payment"
```

Hai đoạn có thể đều được Prometheus chấp nhận, nhưng nếu workload mang label `app=payments`, đoạn mới sẽ loại tất cả targets của ứng dụng đó. `promtool check config` **không thể tự đoán** tên ứng dụng chính xác trong cluster. Vì vậy, CI cần nhiều tầng kiểm tra, còn **bằng chứng** phải gắn với commit, version công cụ, manifest thực sẽ triển khai, kết quả kiểm tra và quyết định của người duyệt.

### Kết quả học tập

Sau bài này, người học có thể:

1. Thiết kế pipeline CI cho thay đổi cấu hình Prometheus, Alertmanager, Helm/Operator và Grafana.
2. Kiểm tra file config, rules và web config bằng phiên bản binary phù hợp.
3. Viết unit tests cho recording/alerting rules bằng `promtool test rules`.
4. Kiểm thử semantics: thời gian `for`, missing series, counter reset, histogram, relabeling và cardinality.
5. Phân biệt kiểm tra offline, kiểm thử môi trường staging và xác nhận sau triển khai.
6. Lưu artifact bằng chứng có thể tái hiện: commit SHA, image digest, test outputs, manifests và approvals.
7. Thiết lập quality gates, thay đổi có kiểm soát, canary, rollback và audit trail.

> **Phạm vi:** Bài dùng các tên file, namespace, service và đường dẫn **minh họa**, không phải lệnh để chạy trên production. Chỉ thay đổi đúng nguồn cấu hình do nhóm sở hữu và được phê duyệt. Quy trình học không yêu cầu kích hoạt Admin API hoặc đẩy dữ liệu thử vào hệ thống thật. Tên flags của `promtool` có thể khác theo version; luôn đối chiếu `promtool --version` và `promtool help ...`.

## 2. Sơ đồ kiểm thử và bằng chứng từ pull request đến rollout

```mermaid
flowchart TD
  A["PR: configs/rules/dashboards"] --> B["Static: schema, YAML, promtool"]
  B --> C["Semantic: rule unit tests, policy"]
  C --> D["Render Helm/Operator + diff"]
  D --> E["Staging: scrape, PromQL, alerts"]
  E --> F{"Đạt tiêu chí thay đổi?"}
  F -->|Không| X["Reject / sửa / kiểm tra lại"]
  F -->|Có| G["Approval + immutable evidence"]
  G --> H["Progressive rollout"]
  H --> I["Post-deploy verification"]
  I --> J{"SLO và data contract đạt?"}
  J -->|Có| K["Close change + lưu evidence"]
  J -->|Không| L["Rollback/mitigate + incident log"]
```

**CI là hàng rào trước triển khai; staging và sau triển khai là bằng chứng vận hành.** Một log “check passed” chỉ chứng minh tool đó chấp nhận input trong môi trường chạy test, không chứng minh hệ thống sẽ thu đúng dữ liệu khi gặp network, RBAC, TSDB, quotas và workloads thật.

## 3. Phạm vi thay đổi: file nào tác động tới lớp nào?

| Loại | Ví dụ nguồn | Validator tối thiểu | Hành vi cần kiểm thêm |
| --- | --- | --- | --- |
| Prometheus server config | `prometheus.yml` | `promtool check config` | Scrape/SD, remote write, alertmanager targets |
| Rule groups | `rules/*.yml` | `promtool check rules` | Unit tests của PromQL, `for`/labels, series missing |
| Prometheus web config | `web.yml` | `promtool check web-config` | TLS/certificate/auth behavior |
| Alertmanager | `alertmanager.yml` | `amtool check-config` | Routing, matchers, silences, delivery |
| Helm values | `values.yaml` | YAML/schema, `helm lint`, `helm template` | Generated config/CR/Pod args |
| Prometheus Operator | `Prometheus`, `ServiceMonitor`, `PrometheusRule` | Kubernetes/OpenAPI/CRD validation | Selectors, namespace, generated rules/config |
| Kubernetes policy | `NetworkPolicy`, RBAC | Schema/admission | Positive/negative network tests |
| Grafana dashboard | JSON/provisioning | JSON/schema/provisioning tests | Panel PromQL, variable labels, datasource, No Data |
| Recording contract | Tên series, labels, units | Unit/golden assertions | Cardinality, query compatibility, downstream consumers |

Không cho rằng một lần `promtool check config` đã bao trùm Alertmanager, Grafana, Operator CRDs hay semantic rules tests.

## 4. Kiểm thử theo ba tầng: syntax, semantics và integration

| Tầng | Câu hỏi | Ví dụ phát hiện |
| --- | --- | --- |
| **Syntax/schema** | File được parser chấp nhận? | YAML sai indent, field lạ, PromQL parse error |
| **Semantics offline** | Input mẫu cho output/rule state đúng? | Alert firing sai `for`, group label bị mất |
| **Integration/staging** | Deployment thật có target/data và security đúng? | PodMonitor selector không match, TLS 403, CNI deny |

### Một ví dụ cả hai tầng đầu đều pass nhưng staging fail

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout.apps.svc:9464"]
```

Parser xác nhận schema hợp lệ; rule tests có thể dùng synthetic `up`. Nhưng nếu app thực nghe port `8080`, staging sẽ có `up=0`. Đó là lý do **synthetic input không thay được kiểm connectivity và target inventory**.

## 5. Chính sách quality gates trước khi chấp thuận một PR

Đề xuất các gates:

1. **G0 — Scope:** PR chỉ sửa nguồn cấu hình sở hữu; có issue/change ID và owner.
2. **G1 — Format/schema:** YAML/JSON valid, không có secrets, các field đúng version.
3. **G2 — Promtool:** `check config`, `check rules`, `check web-config` cho các file thích hợp.
4. **G3 — Unit:** `test rules` với cases bình thường, outage, recovery, missing series.
5. **G4 — Render/diff:** Helm/Operator generated resources được kiểm với version pinned.
6. **G5 — Behavioral contracts:** số targets, nhãn, series cardinality, alert routing, metric name migration.
7. **G6 — Staging:** smoke tests, canary và monitoring golden signals.
8. **G7 — Approval:** đúng nhóm sở hữu phê duyệt dựa trên evidence.
9. **G8 — Post-deploy:** observed behavior và SLO đạt, có rollback report.

**Không mọi PR cần chạy lại performance benchmark hàng giờ.** Có thể chọn test plan theo rủi ro, nhưng *các gates nền tảng* không nên được bỏ qua vì thay đổi được mô tả là “chỉ chỉnh YAML”.

## 6. Định nghĩa “bằng chứng” thay vì chỉ lưu ảnh chụp pipeline xanh

Bằng chứng tốt phải trả lời:

- **Input:** commit SHA, pull request, base SHA, diff và source-of-truth.
- **Toolchain:** Prometheus/promtool/Alertmanager/Helm versions, image digests, chart/CRD version.
- **Command:** validator nào, flags nào, working directory nào?
- **Output:** stdout/stderr, exit code, test count, warnings, JUnit nếu hỗ trợ.
- **Scope:** file/targets/metrics/rules nào đã kiểm, và phạm vi nào chưa kiểm?
- **Runtime:** staging deployment revision, `/targets`/`/rules`, query samples, timing và SLO.
- **Decision:** người review, yêu cầu phê duyệt, ngoại lệ hoặc rollback decision.
- **Integrity:** artifact checksum/immutable storage/retention policy và liên kết với release.

Ảnh chụp “CI ✅” không đủ nếu sau đó workflow dùng một Prometheus binary khác, artifact bị ghi đè hoặc thay đổi cấu hình được deploy ngoài commit đã test.

## 7. Kiến trúc mẫu: nguồn Git và output tách biệt

```text
repo/
  prometheus.yml
  rules/
    availability.rules.yml
    recording.rules.yml
  tests/
    availability.test.yml
    recording.test.yml
  alertmanager/
    alertmanager.yml
  web/
    web.yml
  helm/
    values.yaml
  dashboards/
    platform-health.json
  ci/
    quality-gates.sh

CI artifacts (do not commit generated secret-bearing output):
  reports/
    validators.json
    unit-tests.xml
    rendered-manifests.redacted.yaml
    diff-summary.txt
    evidence-manifest.json
    hashes.sha256
```

Đây chỉ là **sơ đồ cấu trúc tham khảo**, không yêu cầu tạo từng file trong module học. Trong một mono-repo lớn, dùng config inventory hoặc change detection để chọn chính xác các targets liên quan, nhưng một thay đổi dùng chung (Prometheus version/Helm chart/CRD) cần chạy lại kiểm tra rộng hơn.

## 8. Chốt version công cụ: một lần pass không chuyển được qua mọi bản

Prometheus và `promtool` có thể bổ sung field/feature cho OTLP, native histograms, promql functions, parser/lint; Alertmanager có parser strict/fallback; Kubernetes Operator/Helm có schema riêng.

### Quy tắc

1. Test bằng **Promtool tương thích với Prometheus thực sẽ triển khai**.
2. Khi hỗ trợ nhiều fleets, test qua một **version matrix** có owner rõ.
3. Dùng container image **pin tag/digest**, không tự động lấy `latest` trong release gate.
4. Lưu `promtool --version`, `amtool --version` và digest thực vào evidence.
5. Thất bại vì field chưa được version cũ hỗ trợ **không được sửa bằng cách tắt validation**.

### Ví dụ evidence metadata

```text
Prometheus target version: 3.x.y (PINNED)
Promtool version:          3.x.y (matching target)
Alertmanager version:      0.x.y (PINNED)
Helm chart version:        x.y.z
Prometheus Operator CRD:   compatible version
Git commit:                <full-commit-sha>
Build/run id:              <ci-run-id>
UTC evaluated at:          <timestamp>
```

Không dùng các chuỗi placeholder như version thật. Vì **đây là tài liệu hướng dẫn**, các con số minh họa phải được thay bằng version/digest đã xác minh khi tạo workflow sản xuất.

## 9. Phân biệt `check config` với `check rules`

```bash
# Kiểm Prometheus config và các references mà công cụ có thể truy cập.
promtool check config prometheus.yml

# Kiểm từng rule file độc lập.
promtool check rules rules/availability.rules.yml
promtool check rules rules/recording.rules.yml
```

`promtool check config` sẽ kiểm YAML config và có thể đọc/kiểm các `rule_files` được khai báo theo working directory/paths. **Không giả định** nó đã kiểm một file chưa được cấu hình hoặc không có trong checked-in workspace. Dùng bước enumerate rules và check độc lập khi cần.

### Các câu hỏi người review

- File `prometheus.yml` có trỏ đúng `rule_files` của bản deploy không?
- Glob rule files có match files sau Helm/ConfigMap render không?
- Check config đang dùng đường dẫn file trên CI hay đường dẫn bên trong container?
- Rule YAML nào được Operator tạo từ `PrometheusRule` CR thay vì file local?
- Các files được test có đúng là artifacts được deploy hay chỉ bản copy cũ?

## 10. Vì sao `--syntax-only` không thay kiểm tra đầy đủ

Trong các phiên bản `promtool` hỗ trợ:

```bash
promtool check config --syntax-only prometheus.yml
```

`--syntax-only` hữu ích khi CI chưa mount các certificate, secret paths hoặc referenced rules và muốn kiểm grammar/schema. Nhưng nó **bỏ qua một số kiểm tra file/content references**; nếu coi kết quả pass là full validation, deployment có thể fail vì thiếu file, sai path hoặc rule invalid.

### Tách hai gates

- **PR fast lane:** syntax-only nếu thật sự cần môi trường ít secrets.
- **Pre-deploy rendered lane:** full `promtool check config` với files/paths tương thích môi trường đích và credentials được cấp bởi cơ chế an toàn.

**Không đưa secrets production vào CI** chỉ để pass check; dùng staging/test credentials, mount read-only files cần thiết hoặc chạy validation trong môi trường bảo mật có quyền phù hợp.

## 11. Lint: warning phải được xử lý có chính sách

Trong các bản promtool hiện hành, `check config` và `check rules` có thể hỗ trợ `--lint` và `--lint-fatal`:

```bash
promtool check rules --lint=all --lint-fatal rules/availability.rules.yml
promtool check config --lint=duplicate-rules --lint-fatal prometheus.yml
```

Đây là **ví dụ cho version có flags này**; xác minh `promtool check rules --help`. Có thể chọn `--lint=all`, `duplicate-rules` hoặc `none` theo version.

### Quality gate tốt

- Parser/schema errors: **fail**.
- Duplicate recording/alerting rules (nếu checker phát hiện): **fail**.
- Lint warnings làm sai metric naming conventions: **fail hoặc exception có hạn**.
- Warnings không liên quan, có documented exception: **review**.
- Không dùng `--lint=none` mặc định để lờ lỗi; ghi rõ lý do nếu tắt từng check.

## 12. Web config và Alertmanager phải có validator riêng

```bash
# TLS/basic auth listener của Prometheus:
promtool check web-config web/web.yml

# Alertmanager routing/receivers/matchers:
amtool check-config alertmanager/alertmanager.yml
```

### Chú ý compatibility của Alertmanager matchers

Alertmanager có quá trình chuyển đổi parser matchers giữa classic/fallback/UTF-8 strict mode. `amtool check-config` có thể báo **warning về UTF-8 matchers** dù lệnh tổng thể thành công trên một version; đọc stderr và dùng strict-mode validation **nếu version hỗ trợ** trước khi bật parser tương ứng trên server.

**Không đồng nhất `amtool check-config` thành test notification delivery.** Config routes parse được không chứng minh webhook/SMTP credentials và external receivers hoạt động hoặc on-call nhận page.

## 13. Unit test PromQL/rules: vì sao quan trọng hơn việc parse pass?

Ví dụ rule:

```promql
rate(http_requests_total{job="checkout",code=~"5.."}[5m])
/
rate(http_requests_total{job="checkout"}[5m])
```

Cú pháp có thể hợp lệ nhưng biểu thức sai ý nghĩa vì:

- Kết quả mẫu số là nhiều series theo `code` còn tử cũng nhiều series theo `code`; vector matching có thể rỗng hoặc thiếu tỷ lệ dự kiến.
- Sample series bị mất có thể làm alert **không firing** dù lỗi hệ thống tăng.
- Counter reset, scrape gap hoặc thời gian range quá ngắn làm `rate` thay đổi.
- Alert `for: 5m` có thể bị reset giữa các evaluations nếu biểu thức chập chờn.
- Labels/annotations có thể không chứa owner, cluster hoặc severity đúng.

**Unit test phải kiểm expected output trong tình huống cụ thể**. Không chỉ đếm số test cases mà cần chọn những cases có thể gây false-negative hoặc false-positive trong thực tế.

## 14. Ví dụ đầy đủ: rule file để dùng trong test

Giả sử file `rules/availability.rules.yml` chứa:

```yaml
groups:
  - name: checkout-availability
    interval: 1m
    rules:
      - record: job:up:ratio
        expr: avg by (job) (up{job="checkout"})

      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: page
          team: checkout
        annotations:
          summary: 'Checkout {{ $labels.instance }} down'
```

**Contract:**

1. Khi các `up` input samples bằng 1, recording rule ra tỷ lệ 1 cho job checkout.
2. Khi một target down, recording ratio của **các targets còn hiện diện** giảm tương ứng.
3. Alert chỉ firing sau condition liên tục thỏa `for: 2m`.
4. Recovery trước khi đủ `for` không tạo firing alert.
5. Nếu target biến mất khỏi service discovery, rule `up == 0` không tự phát hiện; cần **separate missing-target test** với expected inventory.

Tên `job:up:ratio` là ví dụ nội bộ; trong một module production phải chọn recording rule naming convention, owner và labels ổn định.

## 15. Unit test đầy đủ cho `for`, recovery và recording rule

File `tests/availability.test.yml`:

```yaml
rule_files:
  - ../rules/availability.rules.yml

evaluation_interval: 1m

tests:
  - name: checkout-target-down-and-recovers
    interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="checkout-a:8080"}'
        # 0m=1, 1m=1, 2m=0, 3m=0, 4m=0, 5m=1, 6m=1
        values: '1 1 0 0 0 1 1'

    alert_rule_test:
      - eval_time: 3m
        alertname: CheckoutTargetDown
        exp_alerts: []

      - eval_time: 4m
        alertname: CheckoutTargetDown
        exp_alerts:
          - exp_labels:
              job: checkout
              instance: checkout-a:8080
              severity: page
              team: checkout
            exp_annotations:
              summary: "Checkout checkout-a:8080 down"

      - eval_time: 5m
        alertname: CheckoutTargetDown
        exp_alerts: []

    promql_expr_test:
      - eval_time: 0m
        expr: job:up:ratio
        exp_samples:
          - labels: 'job:up:ratio{job="checkout"}'
            value: 1

      - eval_time: 4m
        expr: job:up:ratio
        exp_samples:
          - labels: 'job:up:ratio{job="checkout"}'
            value: 0
```

Chạy từ repository root:

```bash
promtool check rules rules/availability.rules.yml
promtool test rules tests/availability.test.yml
```

### Cách đọc trục thời gian

| Phút | Input `up` | Alert status kỳ vọng |
| --- | ---: | --- |
| 0 | 1 | Inactive |
| 1 | 1 | Inactive |
| 2 | 0 | Pending bắt đầu |
| 3 | 0 | Pending, chưa đủ 2m |
| 4 | 0 | Firing |
| 5 | 1 | Resolved/không firing |
| 6 | 1 | Inactive |

Ở unit test, `exp_alerts: []` **đúng nghĩa** là không có alert firing tại evaluation time đó; nó không phân biệt pending và inactive. Nếu cần kiểm pending state chi tiết, dùng thêm integration test với Prometheus API `/api/v1/alerts` hoặc thiết kế test logic tương ứng.

Nguồn chuẩn: [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/).

## 16. Test file là input của `promtool test rules`, không phải rule file

Phân biệt:

```text
rules/availability.rules.yml
  groups:
    - name: ...
      rules:
        ...

tests/availability.test.yml
  rule_files:
    - ../rules/availability.rules.yml
  evaluation_interval: 1m
  tests:
    - input_series: ...
      alert_rule_test: ...
      promql_expr_test: ...
```

**Lỗi thường gặp:** gọi `promtool check rules tests/availability.test.yml` hoặc `promtool test rules rules/availability.rules.yml`. Hai kiểu YAML có **schema và mục đích khác nhau**. Nếu test runner không tìm thấy `../rules/...`, kiểm relative path từ **test file path** và làm thử bằng working directory CI giống local.

## 17. Fixture input_series: notation, reset, missing, stale

Prometheus test file hỗ trợ shorthand:

```yaml
input_series:
  - series: 'up{job="a",instance="x"}'
    values: '1+0x3 0 0 1'

  - series: 'http_requests_total{job="a"}'
    values: '0+10x4 5 15'

  - series: 'app_queue_depth{job="a"}'
    values: '3 _ _ stale 2 1'
```

Giải nghĩa:

- `1+0x3` = bốn samples 1 liên tục.
- `0+10x4` = `0 10 20 30 40`, sau đó 5 là **Counter reset**.
- `_` là sample không có ở scrape slot đó.
- `stale` biểu diễn staleness marker, khác một sample value 0.

Unit test có hỗ trợ native histogram notation ở các versions mới; khi đổi loại histogram hoặc Prometheus binary phải xác minh test fixture notation mà version đó hỗ trợ.

### Bẫy phổ biến

`_` không phải sample 0. Một Counter reset không phải error nếu process thực restart. Muốn kiểm PromQL đúng, test cả **reset + scrape gap + series mất toàn bộ** chứ không chỉ dãy tăng đều đẹp.

## 18. Test `start_timestamp` và các hàm dùng thời gian

Mặc định, unit test dùng mốc thời gian bắt đầu **Unix epoch 0**; `eval_time` trong test là offset. Hàm `time()` cũng tuân theo thời gian giả lập. Với các rules dựa trên Unix timestamps nên khai báo:

```yaml
rule_files:
  - ../rules/availability.rules.yml
evaluation_interval: 1m
tests:
  - name: deterministic-clock
    start_timestamp: "2026-01-01T00:00:00Z"
    interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="checkout-a:8080"}'
        values: '1 1 1'
    promql_expr_test:
      - expr: vector(time())
        eval_time: 0m
        exp_samples:
          - labels: "{}"
            value: 1767225600
```

Đây là minh họa schema thời gian; khi kiểm thử hãy xác minh Promtool version có `start_timestamp`. Nếu test `time()` hoặc so timestamp với business event time mà quên mốc, kết quả tính tuổi sẽ lệch hàng chục năm.

### Lưu ý về labels của scalar

`time()` vốn là **scalar** nên ví dụ dùng `vector(time())` để tạo **instant vector với labelset rỗng** cho `promql_expr_test`. Không tự gắn `job`/`instance` vào output này. Nếu tester của một phiên bản cũ không hỗ trợ `start_timestamp`, hãy tách fixture phù hợp version hoặc nâng test tool theo kế hoạch.

## 19. Test nhiều rule groups, dependencies và evaluation order

Recording rule ở group A có thể là input cho alerting rule ở group B. Khi chúng có cùng evaluation timestamp, **thứ tự evaluation có thể ảnh hưởng** expected results.

```yaml
rule_files:
  - ../rules/recording.rules.yml
  - ../rules/alerts.rules.yml
evaluation_interval: 1m
group_eval_order:
  - record-service-rate
  - alert-service-slo
tests:
  - name: rule-groups-same-timestamp
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="checkout"}'
        values: '0+10x10'
    promql_expr_test:
      - expr: 'sum(rate(http_requests_total{job="checkout"}[5m]))'
        eval_time: 10m
        exp_samples:
          - labels: "{}"
            value: 0.16666666666666666
```

**Sơ đồ minh họa có reference files chưa được định nghĩa trong bài**; cần thêm rule files/expected names tương ứng mới là test suite hoàn chỉnh. Nếu cần giá trị floating-point chính xác, dùng `fuzzy_compare: true` theo phạm vi tài liệu nhưng không để tùy chọn đó che sai số đáng kể. Chủ yếu cần kiểm **dependency/ordering**, không chỉ expression parse.

## 20. Negative tests cần nằm trong CI

Không chỉ tạo input “mọi metric bình thường”:

| Scenario | Input | Expected contract |
| --- | --- | --- |
| Normal | Counter tăng đều | Recording rate/ratio đúng |
| Target down | `up` đổi từ 1→0 | Alert pending rồi firing theo `for` |
| Recovery nhanh | Condition false trước `for` | Không firing |
| Target mất khỏi SD | Input `up` trở thành stale/missing | Expected-target alert khác phát hiện |
| Counter reset | Counter đột ngột về số thấp | `rate/increase` xử lý reset |
| Zero traffic | Counter đứng yên, vẫn present | Value 0 hợp lệ, không No Data |
| Missing numerator | Error counter không có | Không báo “0% lỗi” sai nếu còn demand |
| Missing denominator | Total count không có | Không chia 0 rồi hiểu là healthy |
| Label churn | `instance`/`pod` đổi | Truy vấn có giữ service identity? |
| Histogram buckets | Classic/native shape hợp lệ | Quantile query không trộn representation |
| Cardinality regression | Label mới nhiều giá trị | Budget check hoặc review gate |
| Rule template | Label thiếu/đổi | Annotation/route không rỗng/sai |

**Test case negative càng có giá trị khi nó chứng minh được một failure mode đã xảy ra trong quá khứ** và được gắn với incident/change ID.

## 21. Một cảnh báo sai thường gặp: `absent` không biết toàn bộ fleet

Ví dụ alert:

```promql
absent(up{job="checkout"})
```

Nó phát hiện khi **không còn một series nào** match selector. Nó **không** phát hiện một target đã mất nếu các targets checkout khác vẫn xuất hiện.

Để kiểm đúng coverage, CI phải có fixture về **independent inventory**:

```promql
monitoring_expected_target{job="checkout"}
  unless on (job, instance)
up{job="checkout"}
```

Nhưng biểu thức này chỉ đúng khi labels expected/actual có identity ổn định và cùng naming contract. Trong CI phải tạo case **một target missing, một target down** và yêu cầu hai alerts có semantics khác nhau.

## 22. PromQL correctness trước khi tối ưu hiệu năng

Một số lỗi mà `promtool check rules` có thể **không phát hiện dưới dạng lỗi syntax**:

- `sum(rate(requests_total[5m]))` trên nhiều tenants không giữ label `tenant`; sau đó dùng cho multi-tenant alert.
- `rate(metric[1m])` khi scrape interval 60s dễ chỉ có 1–2 samples và biến mất.
- `avg(p95_latency)` không phải global p95; phải aggregate histogram buckets/native samples đúng.
- Vector matching `group_left` nhân series hoặc many-to-many trong workload thật.
- `or vector(0)` biến trạng thái “không có dữ liệu” thành zero.
- `label_replace` regex quá rộng/đổi join key.
- Recording rule viết đè một metric name nguồn hoặc đặt labels gây collision.

**Quality gate semantics** cần kết hợp unit fixture, lint naming/labels và query trên staging data đại diện. Không chỉ đo PromQL trả HTTP 200.

## 23. Kiểm tra annotation/labels của alert như một API contract

Alert rule khi firing cung cấp `alertname`, `severity`, `team`, `cluster`, `service` và annotations được gửi qua Alertmanager.

```yaml
labels:
  severity: page
  team: checkout
annotations:
  summary: "Checkout {{ $labels.instance }} down"
  runbook_url: "https://runbooks.example.invalid/checkout-down"
```

### Test bắt buộc khi đổi alert

1. Firing state ở mốc `for` mong muốn.
2. `exp_labels` gồm tất cả routing labels **thực sự cần**.
3. `exp_annotations` không rỗng, không có secret/PII.
4. Runbook URL có chủ sở hữu và version.
5. Một Alertmanager receiver route tương ứng được kiểm ở staging.
6. Không vô tình đổi `severity=warning` thành `page` cho toàn fleet.

**Đặt routing labels vào `exp_labels`** làm test thất bại khi ai đó sửa một label có thể làm lạc alerts mà YAML vẫn valid.

## 24. Tại sao unit test không chứng minh notification delivery?

`promtool test rules` mô phỏng input series/rule evaluations. Nó **không** khởi động Alertmanager hay xác nhận webhook/SMTP/PagerDuty.

Một pipeline thực tế cần:

```text
Unit tests:
  Rule expression -> firing labels/annotations

Staging:
  Prometheus -> Alertmanager routing/inhibit/silence
  -> test notification receiver (authorized) -> ACK
```

Không gửi canary đến on-call thật ngoài lịch kiểm thử được phê duyệt. Luôn tách test receiver/route để không làm “page storm” khi CI re-run.

## 25. Kết xuất JUnit và làm bằng chứng test cases

Promtool hiện hành có tùy chọn JUnit XML cho test suite:

```bash
mkdir -p reports

# Trên những phiên bản có flag --junit trong lệnh "test".
promtool test --junit=reports/rules-junit.xml \
  rules tests/availability.test.yml
```

Kiểm vị trí flag với `promtool test --help` của binary đang dùng. Một số pipeline chạy từ container có file permissions khác; CI phải mount `reports` writable và upload XML ngay cả khi exit code khác 0.

### Lưu bằng chứng có cấu trúc

| Artifact | Ý nghĩa |
| --- | --- |
| `rules-junit.xml` | Test names/cases, passed/failed/skipped |
| `promtool-check-rules.log` | Syntax/lint và warnings |
| `promtool-version.txt` | Binary version |
| `test-input-hashes.sha256` | Định danh fixtures/rule files |
| `pr-diff-summary.txt` | Tác động của thay đổi |
| `ci-run-metadata.json` | Commit/run/approval links |

**Không tự coi “không sinh JUnit” là test pass.** Gate phải kiểm exit code/test discovery và artifact presence; báo **FAILED/INCOMPLETE** khi suite không được thực thi.

## 26. CI mẫu: GitHub Actions kiểm rules và lưu artifacts

Ví dụ workflow dành cho một **repo có files như mục 7**. Trong triển khai thật phải pin action SHAs và container image digest qua security review; tag `v3.7.0` dưới đây là **ví dụ một phiên bản cụ thể**, không phải khẳng định latest hoặc lựa chọn đã được phê duyệt.

```yaml
# .github/workflows/prometheus-validate.yml
name: Validate Prometheus rules
on:
  pull_request:
    paths:
      - "prometheus.yml"
      - "rules/**"
      - "tests/**"
      - ".github/workflows/prometheus-validate.yml"

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    env:
      PROM_IMAGE: "prom/prometheus:v3.7.0"
    steps:
      - uses: actions/checkout@v4

      - name: Record validator version
        run: |
          mkdir -p reports
          docker run --rm --entrypoint /bin/promtool \
            "$PROM_IMAGE" --version > reports/promtool-version.txt

      - name: Check Prometheus config syntax
        run: |
          set -euo pipefail
          docker run --rm \
            -v "$PWD:/src:ro" -w /src \
            --entrypoint /bin/promtool "$PROM_IMAGE" \
            check config --syntax-only prometheus.yml \
            > reports/check-config-syntax.log 2>&1

      - name: Check Prometheus rules
        run: |
          set -euo pipefail
          docker run --rm \
            -v "$PWD:/src:ro" -w /src \
            --entrypoint /bin/promtool "$PROM_IMAGE" \
            check rules --lint=duplicate-rules --lint-fatal \
            rules/availability.rules.yml \
            > reports/check-rules.log 2>&1

      - name: Test rule behavior
        run: |
          set -euo pipefail
          docker run --rm \
            -v "$PWD:/src:ro" \
            -v "$PWD/reports:/reports:rw" \
            -w /src --entrypoint /bin/promtool \
            "$PROM_IMAGE" \
            test --junit=/reports/rules-junit.xml \
            rules tests/availability.test.yml \
            > reports/test-rules.log 2>&1

      - name: Store review evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: prometheus-checks
          path: reports/
          if-no-files-found: error
          retention-days: 30
```

### Điều kiện quan trọng

- Đây là workflow **tham khảo**, không tự động áp vào repo; pin `PROM_IMAGE` theo **target Prometheus version và digest xác minh**.
- `actions/checkout` và `upload-artifact` trong production nên pin **immutable commit SHA**, không chỉ major tag.
- Volume `/src:ro` khiến test không thể sửa source; `/reports:rw` chỉ cho artifact.
- Những lệnh ghi output vào file; nếu command fail, workflow step fail, `if: always()` vẫn cố upload logs để điều tra.
- Workflow chỉ kiểm **cú pháp config**; chưa full-check referenced files/web/Alertmanager/Helm/staging. Đây là một **job minh họa**; thêm jobs theo các gates trong ma trận trước khi trở thành release gate đầy đủ.
- Docker command có thể cần `--entrypoint promtool` hoặc `/bin/promtool` tùy image; xác minh layout image đã pin.

### CI không nên dùng secrets production cho untrusted pull requests

PR từ fork hoặc contributor không đáng tin phải chạy sandbox ít quyền, không có production kubeconfig, remote-write tokens hoặc signing keys. Các jobs cần credentials cho staging/provenance phải chạy **sau review, trên branch/commit trusted** và có environment protection.

## 27. Fail-fast, fail-safe và bằng chứng của bước thất bại

Một pipeline tốt làm hai việc đồng thời:

1. **Chặn deploy** khi validator trả non-zero.
2. **Giữ nguyên failure evidence** để người review biết lỗi ở input, version, runner hay hạ tầng.

### Mẫu shell cho mỗi gate

```bash
mkdir -p reports
set +e
promtool check rules rules/availability.rules.yml \
  > reports/check-rules.log 2>&1
code=$?
set -e
printf '%s\n' "$code" > reports/check-rules.exitcode
exit "$code"
```

Artifact upload thường chạy với điều kiện **always** nhưng phải phân biệt:

- `FAIL`: validator chạy, test không pass.
- `ERROR`: runner/toolchain/network không chạy được.
- `NOT_RUN`: step skip vì path filter/dependency.
- `PASS`: validator chạy với đúng input và exit code 0.

Không ghi `PASS` cho một step bị skip; điều đó tạo **false-green** và làm evidence vô giá trị.

## 28. Khi nào chỉ test files thay đổi, khi nào test toàn bộ?

| Thay đổi | Phạm vi tối thiểu | Lý do |
| --- | --- | --- |
| Một alert rule | Rule file + tests + downstream route labels | Rule behavior và routing contract |
| Một recording rule | Rule + dependent alerts/dashboards | Semantic downstream break |
| `scrape_configs` / relabeling | Full config + SD/target contract + staging | Có thể làm mất/mở thêm targets |
| `external_labels` | Tất cả rules/remote/HA/dashboards | Series identity đổi |
| Prometheus version | **Tất cả configs/rules/tests** theo version matrix | Parser, features, native hist |
| Operator/Helm chart upgrade | Render toàn bộ CRs/manifests + behavior | Generated resources thay đổi |
| Alertmanager routes/templates | Full config + route test + integration canary | Notification có thể đi sai |
| Remote write/OTLP | Sender config + receiver staging + labels/data pressure | Data correctness và quotas |
| Grafana datasource/variables | Dashboard validation + queries trên staging | Silent No Data/multi-tenant exposure |

**Path filters phải bao gồm chính workflow/test scripts/toolchain pins.** Nếu chỉ trigger khi `rules/**` đổi mà developer sửa validator script, CI có thể không chạy, bỏ lọt thay đổi quality gate.

## 29. Test Helm charts: validate giá trị và rendered output

Helm template có thể hợp lệ nhưng tạo ra ConfigMap/Prometheus CR khác dự kiến.

```bash
# Các lệnh minh họa trên một chart đã được checkout/cố định version.
helm lint ./helm-chart -f helm/values.yaml
helm template prometheus-lab ./helm-chart \
  --namespace monitoring-lab \
  -f helm/values.yaml \
  > rendered-manifests.yaml
```

### Các bước CI sau khi render

1. Parse all generated YAML documents.
2. Validate Kubernetes object kinds/fields bằng schema phù hợp với cluster version.
3. Xem `ConfigMap.data["prometheus.yml"]` hoặc Prometheus CR `spec` được render thực.
4. Extract generated Prometheus config/rule groups **vào staging workspace**, kiểm bằng binary tương ứng.
5. So diff semantic của selectors, ports, retention, rule paths, args, RBAC, PVC và network policies.
6. Dùng snapshot/golden manifest tests nếu chart có risk làm đổi tài nguyên ngoài dự kiến.
7. Lưu bản render đã **redact secrets**; không upload Kubernetes Secrets nguyên dạng vào PR public.

**`helm lint` và `helm template` không kết nối Kubernetes API** và không chứng minh CRD admission/reconcile thành công. Với CRDs, cần thêm server-side validation trên staging cluster đúng Operator version.

## 30. Operator: raw `PrometheusRule` khác native rule YAML

Prometheus Operator dùng CRs như:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-alerts
  namespace: monitoring
spec:
  groups:
    - name: checkout
      rules:
        - alert: CheckoutDown
          expr: up{job="checkout"} == 0
          for: 2m
          labels:
            severity: page
```

Đây là Kubernetes CR, không phải file rule thuần để `promtool check rules` đọc trực tiếp. Phải:

1. Validate CR schema bằng CRD/Operator version đúng.
2. Extract `spec.groups` thành YAML root `groups: ...` trong CI **tại working directory tạm**, rồi chạy `promtool check rules`/`test rules`.
3. Kiểm `Prometheus.spec.ruleSelector` và `ruleNamespaceSelector` có chọn CR này không.
4. Trong staging, kiểm `/api/v1/rules` sau Operator reconcile để bảo đảm server thực sự load rule.

**Tài liệu bài này không yêu cầu tạo file tạm trong module đang biên soạn.** Đó là quy trình cho CI tương lai của dự án ứng dụng.

## 31. Helm/Operator: selector đúng cú pháp chưa chắc đúng nhãn

Một `ServiceMonitor` có thể được Kubernetes API accept nhưng Prometheus không chọn vì:

```text
Prometheus.spec.serviceMonitorSelector
Prometheus.spec.serviceMonitorNamespaceSelector
ServiceMonitor.spec.selector
ServiceMonitor.spec.namespaceSelector
Service metadata labels
Service port name
Endpoint scheme/TLS/credentials
```

### Quality gate cho thay đổi ServiceMonitor

| Gate | Bằng chứng |
| --- | --- |
| CR schema valid | Admission/validation output |
| Prometheus chọn monitor | Selector contract + reconciliation evidence |
| Monitor chọn Service | Labels/namespaces/port name inventory |
| Target hiện ở Prometheus | `/api/v1/targets`/service discovery |
| Scrape thành công | `up=1` và samples scraped |
| Metric family xuất hiện | PromQL query expected series |
| Không tăng cardinality ngoài budget | TSDB head series/delta |

Chỉ có “CR created successfully” **không đáp ứng** yêu cầu full verification.

## 32. Kubernetes validation: offline vs server-side

```bash
# Client-side: không lưu thay đổi.
kubectl apply --dry-run=client -f rendered-manifests.yaml

# Server-side: cần cluster staging phù hợp và RBAC phù hợp.
kubectl apply --dry-run=server -f rendered-manifests.yaml
```

**Server dry-run không hoàn toàn mô phỏng controller reconcile, actual scheduling, CSI provisioning hoặc live network behavior.** Đặc biệt Prometheus Operator sẽ xử lý CRs bất đồng bộ sau API admission; CI vẫn phải kiểm Pod args/config/rules và target discovery trong staging.

### Vì sao không chạy server dry-run trên production?

Nó vẫn cần quyền truy cập API production, có thể làm lộ manifests/secrets qua CI logs và chịu admission rules khác staging. Dùng staging cluster đúng schema; muốn kiểm version production phải có quy trình thay đổi có quyền và read-only verification phù hợp.

## 33. Dashboard Grafana: schema pass nhưng panels có thể No Data

Dashboard JSON hợp lệ chưa bảo đảm:

- Datasource UID tồn tại và user có quyền.
- Variables `cluster`/`job`/`namespace` dùng đúng labels.
- `$__rate_interval` có scrape interval đúng.
- Query PromQL trả series mong muốn và sample mới.
- `No Data` không được map thành Healthy.
- Datasource query auth/tenant scoping không lộ data ngoài quyền.

### Hệ thống test hai bước

1. **Static:** JSON schema, panel IDs/UID, no embedded secrets, variables/datasource refs và policy lint.
2. **Integration:** provision lên Grafana staging, kiểm datasource health, chạy panel queries/variables qua API và nếu cần synthetic screenshot **trên staging**.

Screenshot chỉ là **bổ sung**. Nếu lưu hình không có datasource/run ID và expected timestamp, ảnh có thể che việc panel đang hiển thị data quá khứ.

## 34. Kiểm thử relabeling: snapshot targets trước và sau

`promtool check config` phân tích cú pháp relabeling nhưng không thể biết một Pod thực sẽ bị drop ngoài ý muốn. Với service discovery ở môi trường có quyền, `promtool check service-discovery` hỗ trợ chạy SD cho một job và in kết quả/relabeling.

```bash
# Khi tool/version có hỗ trợ, chỉ dùng với credentials staging.
promtool check service-discovery \
  --timeout=30s \
  prometheus.yml checkout
```

**Lưu ý:** Lệnh này có thể truy cập API/discovery providers và credentials, không phải kiểm tra hoàn toàn offline; tránh chạy với production token trong untrusted PR. Nếu không có test SD offline, dùng staging và diff danh sách active/dropped targets qua Prometheus read-only API.

### Golden target inventory

```text
Expected:
  cluster=lab-a, job=checkout, target=checkout-1:9464
  cluster=lab-a, job=checkout, target=checkout-2:9464

Actual after proposed relabel:
  cluster=lab-a, job=checkout, target=checkout-1:9464

Result:
  FAIL: checkout-2 is missing
```

**Golden list phải được tạo từ nguồn mong đợi độc lập**, không ghi lại chính output đã bị lỗi làm baseline mới mà không review.

## 35. Thay `external_labels` có thể đổi cả remote/HA semantics

Ví dụ:

```yaml
global:
  external_labels:
    cluster: prod-hcm
    replica: "0"
```

Đổi `cluster` hoặc `replica` có thể ảnh hưởng Remote Write receiver/dedup, Alertmanager grouping, Federation và global dashboards. Trong CI:

1. Parse/compare labels trước/sau render.
2. Bảo đảm HA replicas dùng **replica label khác nhau** theo contract.
3. Kiểm query/global dedup không double count.
4. Kiểm alert grouping/routing labels dự kiến.
5. Kiểm series identity migration và dashboard selectors.

**Không dùng tổng `sum(up)` across HA replicas làm chỉ tiêu số targets duy nhất** nếu chưa dedup. CI phải có assertions về identity contract, không chỉ schema.

## 36. Kiểm thử khả năng chịu tải/cardinality bằng số liệu có mẫu số

Một thay đổi thêm label `user_id` vào mọi HTTP request metric có thể vượt capacity ngay dù config/rules parse và test pass.

### Risk model

```text
Original:
  20 services × 10 routes × 5 status codes = 1.000 series (giả định)

After dynamic user_id with 10.000 distinct values:
  1.000 × 10.000 = 10.000.000 combinations lý thuyết
```

Không phải mọi tổ hợp thực sự xuất hiện; đây là **upper bound minh họa**. CI có thể:

- Lint instrumentation/OTel resource promotion config cho dynamic labels.
- So sample cardinality với generated fixtures.
- Chạy canary load nhỏ, đo `prometheus_tsdb_head_series`, created series/s, RAM và samples/s.
- Fail PR khi vượt **capacity budget đã được định nghĩa**, không dựa trên cảm giác.
- Yêu cầu performance review cho changes thêm metric family/histogram buckets/recording output lớn.

**CI không ước lượng chính xác production cardinality chỉ từ YAML**; cần staging representative workload và historical baselines.

## 37. Dữ liệu test có thể chứa secrets — đừng đưa vào artifact

Config/manifest có thể chứa:

- Bearer tokens, Basic Auth credentials.
- TLS private keys và CA bundles.
- Remote Write URL có query token.
- Kubernetes Secrets, annotations nhạy cảm.
- Metric labels chứa user IDs/PII và Alertmanager webhook URLs.

### Nguyên tắc

1. Fixture là **synthetic**, không copy raw production series có PII vào PR.
2. CI credentials đến từ secret manager, không log giá trị.
3. Artifact render được **redact trước khi upload** nếu chứa sensitive fields.
4. Không ghi `curl -v` hoặc stdout có `Authorization` headers vào publicly accessible logs.
5. Artifact access phải theo repo/team scopes; retention phù hợp security/data policy.
6. Chỉ đánh dấu **REDACTED** cùng hash của input gốc khi có chỗ lưu gốc an toàn; không upload plaintext secret để chứng minh hash.

**Bằng chứng có thể tái hiện không có nghĩa phải lưu mọi secret.** Lưu version, secret reference name/type và hash/identity metadata thích hợp, còn actual values nằm trong cơ chế quản lý riêng.

## 38. CI policy-as-code cho thay đổi có rủi ro cao

Ngoài validator kỹ thuật, đặt các rule quản trị:

| Thay đổi | Yêu cầu bổ sung |
| --- | --- |
| Bật `--web.enable-admin-api` | Security review và explicit production change |
| Mở `--web.enable-remote-write-receiver` | Ingest auth/quotas/cardinality assessment |
| Bật OTLP receiver | Network/auth và metric translation/cardinality tests |
| Thay `honor_labels: true` | Source trust và identity-collision review |
| Tăng `sample_limit`/`body_size_limit` | Performance justification |
| Giảm `retention.time`/`retention.size` | Data retention/RPO review |
| Thay TLS/auth/NetworkPolicy | Positive & negative connectivity tests |
| Xóa alerts/rules | Owner approval và dependent dashboard review |
| Đổi Alertmanager receivers | Verified destination và notification canary |

Không tạo rule “CI tự phê duyệt mọi thay đổi ít dòng” vì một thay đổi 1 dòng có thể bật admin endpoint hoặc làm mất toàn bộ targets.

## 39. Phân loại rủi ro thay đổi để chọn bộ kiểm thử

| Mức | Ví dụ | Kiểm tối thiểu | Phê duyệt |
| --- | --- | --- | --- |
| **Low** | Sửa comment, description không ảnh hưởng runtime | Diff, lint, unit liên quan | Owner |
| **Medium** | Thêm một rule/target có owner | Full static + unit + targeted staging | Rule/platform owner |
| **High** | Đổi relabel shared jobs, SLO alerts, external labels | Full gates + impact inventory + canary | Platform + service/SLO owner |
| **Critical** | Remote Write destination, retention, admin/TLS/auth, major version upgrade | Full gates + DR/rollback/security review | Change authority theo policy |

**Đây là ma trận đề xuất**. Tổ chức phải xác định tiêu chí risk theo hệ thống và SLA; mức rủi ro không nên dựa đơn thuần số dòng changed. Một lệnh xóa Alertmanager receiver hay sửa `namespaceSelector` có thể chỉ một dòng nhưng phá notification toàn fleet.

## 40. Pull request template: điều cần có trước khi review

```markdown
## Change summary
- Change ID:
- Business/operational reason:
- Owner and reviewer:
- Affected environments/clusters:
- Expected metrics/targets/rules/alerts changed:

## Risk and compatibility
- Prometheus version / promtool version:
- Operator/Helm/CRD version:
- Expected label/cardinality/retention impact:
- Dependencies (Grafana, Alertmanager, Remote Write):
- Security/secret handling:

## Evidence
- CI run and commit SHA:
- Check config/rules/test rules JUnit links:
- Rendered manifest diff:
- Staging target/rule/query verification:
- Negative scenarios tested:

## Deployment
- Canary blast radius and stop conditions:
- Success SLI thresholds and observation window:
- Rollback to reviewed revision:
- Post-deploy checks:
```

PR template phải trỏ **artifact của đúng SHA đang merge**. Nếu push thêm commit sau khi có approval, workflow phải re-run/invalidates approvals theo branch protection policy; không mượn một CI run xanh từ commit cũ.

## 41. Evidence manifest chuẩn hóa: xác minh input–tool–output

Ví dụ `evidence-manifest.json` được CI tạo từ thông tin thật:

```json
{
  "schema_version": "1.0",
  "change_id": "CHG-EXAMPLE-101",
  "repository": "example/observability-config",
  "commit_sha": "<full-commit-sha>",
  "base_sha": "<full-base-sha>",
  "ci_run_id": "<immutable-ci-run-id>",
  "evaluated_at_utc": "2026-12-06T00:00:00Z",
  "toolchain": {
    "promtool_version": "<verified-version>",
    "prometheus_image_digest": "sha256:<verified-digest>",
    "alertmanager_version": "<verified-version>",
    "helm_version": "<verified-version>",
    "chart_version": "<verified-version>"
  },
  "inputs": [
    {
      "path": "rules/availability.rules.yml",
      "sha256": "<verified-hash>"
    },
    {
      "path": "tests/availability.test.yml",
      "sha256": "<verified-hash>"
    }
  ],
  "checks": [
    {
      "id": "promtool-test-rules",
      "status": "PASS",
      "exit_code": 0,
      "log": "reports/test-rules.log",
      "junit": "reports/rules-junit.xml"
    }
  ],
  "environment": "ci-sandbox",
  "approval_ref": "<protected-approval-record>",
  "notes": "Illustrative data; replace all placeholders in real CI."
}
```

**Không ghi thông tin do người dùng nhập tùy ý là “verified”** mà không kiểm. Manifest cần được tạo bởi CI runner từ Git commit, image digest, commands và files thực. Artifact kiểm bằng hash, không chỉ tên file.

## 42. Hash artifact và nguyên tắc tái lập

Trong runner Linux, ví dụ:

```bash
mkdir -p reports

# Input hashes; liệt kê đúng các files CI đã kiểm.
sha256sum prometheus.yml \
  rules/availability.rules.yml \
  tests/availability.test.yml \
  > reports/inputs.sha256

# Hash các artifacts sau khi đã redact.
sha256sum reports/check-rules.log \
  reports/test-rules.log \
  reports/rules-junit.xml \
  > reports/outputs.sha256
```

### Kiểm chứng

```bash
sha256sum -c reports/inputs.sha256
sha256sum -c reports/outputs.sha256
```

**Điều kiện:** các files có thực. Nếu `rules-junit.xml` không được tạo khi test fail, ghi artifact missing với status ERROR thay vì giả mạo file rỗng cho hash. Đối với security-sensitive provenance, đặt manifest/hashes trong **immutable artifact store hoặc ký attestation**; một file chứa hashes nằm ngay cạnh artifact có thể cùng bị sửa bởi người có quyền ghi.

### Bằng chứng reproducibility

Từ commit + pinned image digest + commands + synthetic fixtures, một người độc lập có thể chạy lại offline tests và so outputs. Những kết quả phụ thuộc staging time/network phải kèm **environment snapshot và observation window**, không kỳ vọng bit-for-bit đồng nhất.

## 43. Artifact retention, quyền truy cập và phân loại dữ liệu

| Artifact | Tính nhạy cảm | Retention ví dụ | Quyền |
| --- | --- | --- | --- |
| Unit-test JUnit (synthetic) | Thấp | 90 ngày | Developers/reviewers |
| Promtool logs | Trung bình nếu chứa paths/labels | 30–90 ngày | Repo team |
| Rendered manifests đã redact | Có thể lộ topology | Theo change policy | SRE/Change approvers |
| Staging scrape/target snapshots | Có thể lộ service names/IPs | Theo audit policy | Platform team |
| Runtime query samples | Có thể có tenant labels/PII | Giảm tối thiểu | Authorized owners |
| Credentials/private keys | **Không lưu trong CI artifacts** | N/A | Secret manager |
| Approved change record | Audit evidence | Theo retention pháp lý/chính sách | Change/audit roles |

**Con số retention là ví dụ, không phải chuẩn bắt buộc.** Người dùng phải áp dụng yêu cầu pháp lý, compliance và security nội bộ. Khi public PR, tuyệt đối không upload token hoặc kubectl raw Secret values.

## 44. Tính toàn vẹn của approval: tránh TOCTOU

**Time-of-check vs time-of-use (TOCTOU):** kiểm thử commit A, sau đó triển khai commit B hoặc chart/image mới; evidence A không còn chứng minh B.

### Các điểm ràng buộc

1. PR approval gắn đúng **head commit SHA**.
2. Workflow chạy bằng đúng source SHA, không lấy `main` đang đổi.
3. Helm dependencies được pin; container image không dùng tag trôi.
4. Rendered manifest artifact có hash.
5. Deployment controller áp artifact/digest hoặc rendered revision đúng đã duyệt.
6. Post-deploy ghi observed config revision/version/digest để đối chiếu.
7. Nếu artifact hash/version khác, dừng/promote một change record mới.

### Ví dụ rủi ro

```text
10:00  CI test commit A, PASS
10:05  Chart dependency được cập nhật trên registry
10:10  Deploy "latest chart" từ release pipeline

Kết luận: CI PASS tại 10:00 KHÔNG chứng minh runtime manifest 10:10.
```

Giải pháp là **pin inputs và deploy đúng artifacts đã kiểm**, hoặc bắt buộc rerender/retest khi dependency thay đổi.

## 45. Khi environment drift làm evidence mất giá trị

Khác biệt giữa staging và production có thể gồm:

- Prometheus 2.x vs 3.x, feature flags khác.
- Operator CRD/Helm chart versions không đồng nhất.
- Kubernetes API version, CNI, CSI storage class, RBAC.
- Target labels/namespaces khác.
- Scrape intervals, retention, relabeling labels và remote destinations khác.
- HA topology, network egress/auth và quota khác.

**Staging PASS có giá trị trong phạm vi staging baseline**, không chứng minh mọi đặc điểm production. Evidence cần có **environment compatibility matrix** và một bước risk review nếu môi trường khác biệt ở thành phần mà change tác động.

## 46. Checklist staging smoke tests (read-only là mặc định)

Sau khi deploy **trên staging được phép**:

```bash
# Verify readiness; endpoint là lab.
curl -fsS http://127.0.0.1:9090/-/ready

# Instant query 1: API có hoạt động không?
curl -fsSG http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=vector(1)'

# Query target/job đã biết:
curl -fsSG http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=up{job="checkout"}'
```

### Những thông tin phải thu

1. HTTP status và JSON envelope status/error/warnings.
2. Targets count/discovered/active/dropped từ `/api/v1/targets`.
3. Rule groups/last evaluation/health từ `/api/v1/rules`.
4. Config reload success và loaded version/digest.
5. Samples/labels thực của canary metric.
6. Alertmanager readiness/config và test delivery nếu change ảnh hưởng alerting.
7. TSDB head series, ingestion rate, WAL/PVC headroom.
8. Grafana panel queries liên quan có data fresh, không bị No Data.

**HTTP API 200 không có nghĩa JSON `status=success` chứa mẫu**. Query có thể trả `result: []` hợp lệ nhưng biểu thức không tìm thấy series; CI phải assert expected identity/value/time.

## 47. Cách lưu kết quả API mà không lộ secrets

```bash
# Ví dụ trên staging; không dùng -v hoặc ghi authorization headers.
curl -fsSG "http://127.0.0.1:9090/api/v1/query" \
  --data-urlencode 'query=up{job="checkout"}' \
  > reports/staging-up-response.json

# Chỉ ví dụ khi runner có jq:
jq -e '
  .status == "success"
  and (.data.resultType == "vector")
  and (.data.result | length) > 0
' reports/staging-up-response.json
```

### Điểm cần cẩn trọng

- Nếu response có labels/URLs nhạy cảm, **redact trước khi upload**.
- Test phải xác minh **đúng count/targets**, không chỉ `length > 0` khi yêu cầu nhiều replicas.
- Dữ liệu query có thể stale: cần kiểm sample timestamp/freshness.
- Đừng upload raw `/api/v1/status/config` vào artifact công khai vì nó có thể lộ target topology/URLs.
- Không in bearer tokens trong URLs hoặc shell trace; dùng secret mounts/HTTP client config bảo vệ.

## 48. Kiểm đúng target inventory trong staging

Một smoke test tốt sẽ so số lượng targets và identities với desired state:

```text
Expected after change:
  checkout pods: 6
  node exporters: 4
  new payments probe: 1

Actual active targets:
  checkout pods: 6
  node exporters: 4
  new payments probe: 1

Scrape:
  up=1 cho tất cả critical targets (sau warm-up)
```

**Tập số liệu chỉ minh họa.** Expected inventory phải được lấy từ deployment API/desired state hoặc một nguồn đủ độc lập, không phải chính dữ liệu scrape đã mất.

### Thử tình huống âm

Kiểm trường hợp port name/namespace label sai khiến một ServiceMonitor không chọn target. Đây là **staging negative test**, không phải thao tác cố ý làm hỏng service production.

## 49. Canary rollout có điều kiện dừng rõ ràng

Một thay đổi config có thể qua all offline checks nhưng vẫn sai khi dữ liệu thật xuất hiện. Canary trên:

- Một Prometheus replica **có storage/labels riêng**, hoặc một test instance dùng remote/query data phù hợp.
- Một namespace/cluster có thể rollback độc lập.
- Một nhóm recording/alerting rules với test notification route.

### Stop conditions ví dụ

| Điều kiện | Vì sao dừng? |
| --- | --- |
| Critical target inventory giảm ngoài maintenance | SD/relabel break |
| `up=0` tăng có tương quan với change | Scrape connectivity |
| Active series tăng vượt budget | Cardinality/memory |
| Rule failures hoặc missed iterations tăng | Incorrect/heavy PromQL |
| Remote queue lag vượt SLO | Receiver/backpressure |
| Alert route synthetic test không có ACK | Mất notification |
| Query p95/5xx vượt guardrail | Performance regression |

**Định nghĩa trước ngưỡng và observation window.** Không chọn lại threshold sau khi nhìn kết quả rồi tuyên bố PASS.

## 50. Post-deploy verification là một quality gate riêng

Sau khi production rollout đã được phê duyệt, bắt buộc:

1. Kiểm runtime version/config hash đúng artifacts đã duyệt.
2. Kiểm `prometheus_config_last_reload_successful` hoặc các signals restart/reconcile tương ứng.
3. So active/discovered targets với expected inventory.
4. Kiểm `up` và actual metric family sample freshness.
5. Kiểm rule group evaluation failures/last duration/interval.
6. Kiểm Alertmanager route nếu change tác động alert labels.
7. Kiểm query error rate/p95 và Grafana panel samples.
8. Kiểm TSDB head series/created series/s, memory và PVC.
9. Kiểm Remote Write/OTLP queue, receiver query visibility nếu có.
10. Lưu timestamp và pass/fail per check vào change record.

**Không đánh dấu change COMPLETE chỉ vì Helm rollout status thành công.** Kubernetes Pod Ready và Prometheus web Ready không đảm bảo observability data/alert delivery đúng.

## 51. Rollback phải là phần của bài kiểm thử trước khi deploy

Một change có khả năng rollback khi:

- Có **revision/artifact trước thay đổi** được pin và lưu an toàn.
- Biết rollback bằng GitOps/Helm/Operator theo **source of truth**, không sửa generated StatefulSet trực tiếp.
- Có điều kiện kích hoạt dựa trên SLO/critical target counts/alerts/data freshness.
- Biết ai có quyền ra quyết định và ai thực hiện.
- Có phương án xử lý **schema/dữ liệu không thể rollback chỉ bằng image/tag**.
- Đã thử rollback trên staging đối với thay đổi high/critical risk.

### Bảng rollback

| Thay đổi | Có thể rollback nhanh? | Điều cần cẩn trọng |
| --- | --- | --- |
| Scrape/relabel YAML | Thường có thể đổi về config cũ | Data gaps trong lúc lỗi không tự backfill |
| Recording rule name | Trả rule cũ được nếu compatible | Series cũ/mới cùng tồn tại theo retention |
| Alertmanager route | Restore config cũ | Notifications đã gửi/silence có state |
| External labels | Trả labels cũ được | Series identity/remote dedup có thể phân nhánh |
| Prometheus major upgrade | **Không giả định** image downgrade đủ | TSDB/WAL compatibility, backup/restore |
| Retention giảm | Không thể khôi phục dữ liệu đã xóa chỉ bằng revert | Backup/long-term backend |
| PVC/storage migration | Không mặc định reversible | Snapshot/data consistency/failure domain |
| TLS/secret rotation | Có thể cần phối hợp nhiều clients | Không đưa secret cũ đã lộ trở lại |

**Rollback cấu hình không phải rollback dữ liệu**. Change record cần nêu RPO/RTO hoặc cách xử lý lịch sử không thể khôi phục.

## 52. Chứng minh rollback trên staging

Một lab/change high-risk có thể kiểm:

1. Deploy revision A (baseline) vào staging.
2. Capture target inventory, rule outputs, query freshness và labels.
3. Deploy revision B (proposed).
4. Kiểm chính xác các changes kỳ vọng.
5. Tạo một lỗi giả lập **trong staging**, không đụng production.
6. Redeploy artifact A đã pin.
7. Xác nhận target/rule/query contract quay lại baseline.
8. Ghi lại thời gian chuyển, data gap, Alertmanager/remote implications.
9. Upload test logs/observed config hashes và reviewer sign-off.

### Bằng chứng đủ mạnh

```text
Baseline version: A@sha256:...
Canary version:   B@sha256:...
Rollback version: A@sha256:...

PASS:
  - critical target count restored
  - up and recording output available
  - alert route receiver healthy
  - no unexpected config/label drift

NOTE:
  - 3-minute sample gap cannot be reconstructed from rollback alone
```

Không thay bằng ảnh chụp “Pod Running” sau rollback; phải chứng minh **data contract**, đặc biệt rules và alert routing, được phục hồi.

## 53. Evidence phải nối CI với GitOps và runtime

Một chuỗi kiểm toán:

```mermaid
flowchart LR
    G["Git commit SHA"] --> C["CI run + gates"]
    C --> A["Artifact hashes + reports"]
    A --> P["Approval record"]
    P --> D["Deployment revision"]
    D --> V["Observed runtime digest"]
    V --> S["Post-deploy SLO proof"]
```

### Tránh ba lỗ hổng

1. **Untracked manual hotfix:** runtime config thay đổi ngoài Git. Phải đưa về source-of-truth và tạo review record.
2. **Unpinned chart dependency:** rendered manifest CI khác runtime. Phải pin chart/dependency version/digest.
3. **Misleading latest artifact:** upload vào đường `reports/latest/` bị ghi đè. Dùng run ID + commit SHA + immutable reference.

Một release được xem là verified chỉ khi **observed runtime revision = approved artifact**, và các probes/SLIs liên quan đạt trong observation window.

## 54. Runbook A — `promtool check config` fail trong CI

**Triệu chứng:** CI báo YAML parse error, unknown field hoặc không đọc được `rule_files`.

### Thứ tự

1. Ghi validator command + version, exit code, input SHA.
2. Nếu YAML parse error: xem indent/quotes/duplicate keys.
3. Nếu unknown field: xem Prometheus **target version** và config schema, có đang dùng option 3.x trên binary 2.x không.
4. Nếu file not found: xem `rule_files`, relative path, mount path và CI working directory.
5. Nếu HTTPS/TLS secrets không mount trong PR: dùng **syntax-only gate** nhưng vẫn bắt buộc full validation ở protected stage.
6. Không tự đổi `--lint=none` hoặc delete rule reference để “cho xanh”.
7. Chỉnh input source, rerun đúng SHA, lưu output mới.

**Chưa nên deploy** nếu cấu hình đã dự kiến dùng trong runtime chưa qua full validation bằng environment tương thích.

## 55. Runbook B — `promtool test rules` fail dù `check rules` pass

**Triệu chứng:** PromQL parse pass nhưng expected alerts/samples không match.

### Thứ tự

1. Đọc diff expected vs actual; xem test name, `eval_time` và `interval`.
2. Kiểm rule group `interval`/`evaluation_interval` có giống fixture không.
3. Kiểm `for`: pending bắt đầu ở mốc nào, firing khi nào, reset khi condition false.
4. Kiểm labels/annotations, đặc biệt `job`/`instance`, `severity`, `team`.
5. Kiểm input series `values`, `_` (missing), `stale` và Counter reset.
6. Với `rate/increase`, đảm bảo có đủ samples và fixture counter semantics đúng.
7. Nếu function experimental cần feature flag, kiểm binary/options hỗ trợ trong **cả validator và runner**.
8. Không update expected outputs theo actual một cách máy móc; phải xác nhận **business contract**.

**Một test fail đúng là bằng chứng CI đang ngăn lỗi.** Chỉ sửa expected khi behavior mong muốn thực sự thay đổi và đã được owner duyệt.

## 56. Runbook C — Helm render pass nhưng Operator bỏ qua rule

**Triệu chứng:** CRD `PrometheusRule` tạo thành công, Prometheus `/api/v1/rules` không có group mong đợi.

### Check

1. Prometheus CR chọn `ruleSelector` và `ruleNamespaceSelector` nào?
2. CR `metadata.labels`/namespace có match không?
3. Operator logs có reconcile errors không?
4. Rule file generated có invalid expressions/name collision không?
5. Prometheus loaded config và reload status sau reconcile thế nào?
6. Có nhiều Prometheus CRs và rule rơi vào instance khác không?
7. CI fixture có test **native rule YAML** nhưng chưa validate CR selectors không?

### Fix

Sửa source-of-truth CR/labels; thêm staging assertion **group must be present in `/api/v1/rules`**, không chỉ `kubectl apply --dry-run=server`.

## 57. Runbook D — Target biến mất sau relabel config được duyệt

**Triệu chứng:** Prometheus Ready, `promtool check config` pass, Grafana `up` tỷ lệ có vẻ khỏe nhưng service mới mất metrics.

### Điều tra

1. So expected inventory vs active/discovered targets.
2. Xem dropped targets/relabel history nếu API/UI có.
3. Kiểm `action: keep/drop`, regex, source labels và label naming.
4. Kiểm `ServiceMonitor`/`PodMonitor` selectors và Service port names.
5. Kiểm Kubernetes API RBAC/network SD nếu lỗi xảy ra diện rộng.
6. Query expected metric family và timestamp, không chỉ `up==0`.
7. Nếu critical coverage giảm, dừng rollout/rollback theo trigger đã định.
8. Thêm regression fixture/target golden snapshot để lỗi không tái diễn.

**Bẫy:** không đếm chỉ các targets `up` hiện diện rồi công bố 100%; phải có mẫu số expected từ nơi khác.

## 58. Runbook E — Pipeline xanh nhưng alerts đến sai team

**Triệu chứng:** Rule firing, nhưng Alertmanager route notification tới team không đúng, hoặc bị inhibit/silence ngoài ý muốn.

### Check

1. Rule `exp_labels` trong unit tests có assert `team/severity/cluster` không?
2. Template annotations có chứa đúng giá trị labels mới không?
3. `amtool check-config` có warnings về matchers/UTF-8 không?
4. Routing matcher tree/`continue`/grouping/inhibition có đúng không?
5. Alertmanager test receiver có nhận synthetic alert trong staging không?
6. Các replicas Alertmanager dùng cùng config và gossip healthy không?
7. Có thay đổi external labels gây route mismatch không?
8. Cập nhật tests và change evidence, không sửa notification live bằng tay không audit.

**CI static có thể chứng minh parser hợp lệ; delivery canary mới chứng minh route đến receiver.**

## 59. Runbook F — Không tìm thấy artifact hoặc JUnit sau CI

**Triệu chứng:** job hiển thị “success”, nhưng reviewers không tải được `rules-junit.xml`, check logs hoặc manifest hash.

### Check

1. Test step có thực chạy hay bị skip bởi path filters?
2. `promtool test --junit` có đúng vị trí flag/version?
3. Reports directory có writable trong Docker mount không?
4. Runner upload step có `if: always()` không?
5. Artifact retention đã hết hạn hay quyền xem bị chặn?
6. Test runner có `exit 0` dù không khám phá test cases?
7. CI có ghi commit SHA / source/digest đúng không?
8. Artifact bị overwrite bởi tên `latest` hoặc re-run khác không?

### Chính sách

Nếu gate yêu cầu JUnit/evidence mà artifact bị thiếu, **không coi build xanh là đủ**. Đánh dấu `EVIDENCE_INCOMPLETE` và chạy lại từ cùng commit SHA/pinned dependencies.

## 60. Runbook G — Sau deploy active series tăng và query chậm

**Triệu chứng:** YAML/rule tests pass, canary rollout làm TSDB head series tăng gấp vài lần.

### Check

1. So `prometheus_tsdb_head_series` và series created/s trước/sau.
2. Kiểm relabel/external labels/instrumentation/OTLP resource attributes vừa thay.
3. Đọc TSDB status/cardinality trên **staging hoặc production API được cấp quyền**.
4. So samples/s, RAM/CPU, WAL/disk và query latency.
5. Nếu alert thresholds thay đổi, kiểm output cardinality của recording rules.
6. Đánh giá ingress quotas, remote write queue và memory limits.
7. Đối chiếu **cardinality budget** ghi trước change.
8. Nếu vượt stop condition, rollback và mở follow-up tối ưu metric/label contract.

**Không tăng PVC/RAM như hành động đầu tiên** khi nguyên nhân là label động như request ID; nó chỉ trì hoãn sự cố.

## 61. Runbook H — Validator khác version, results không tái hiện

**Triệu chứng:** developer chạy local PASS, runner CI FAIL unknown field/experimental function, staging lại cho kết quả khác.

### Chẩn đoán

1. In `promtool --version` ở cả local, CI, staging.
2. Xem image digest thay vì chỉ tên tag.
3. Kiểm source/version của Helm, Operator CRDs và Alertmanager.
4. Kiểm feature flags như experimental PromQL/native histogram/OTLP.
5. Kiểm config parser differences: unknown fields, UTF-8 names, matcher semantics.
6. Kiểm rules/test paths và working directories.
7. Kiểm test runner evaluation interval/start_timestamp, timezone và environment variables.
8. Chạy lại bằng **cùng immutable toolchain** với CI, lưu kết quả và mở compatibility issue nếu tool khác behavior.

### Không được làm

Không chọn một version mới tùy tiện cho CI để “làm test xanh” nếu production đang dùng version cũ. Thay đổi version là một **new change request**, phải đánh giá đầy đủ config/rules compatibility.

## 62. Lab A — Thiết lập baseline CI cho một rule và config

**Mục tiêu:** có tối thiểu ba bằng chứng có thể đọc lại: parse config, check rule file, unit test.

### Input (trong sandbox riêng của người học)

```text
prometheus.yml
rules/availability.rules.yml
tests/availability.test.yml
```

Dùng rules/test fixture đã mô tả ở mục 14–15, đảm bảo `prometheus.yml` có `rule_files` trỏ tới rule file đúng.

### Lệnh

```bash
promtool --version
promtool check config prometheus.yml
promtool check rules rules/availability.rules.yml
promtool test rules tests/availability.test.yml
```

### Nghiệm thu

- Version được ghi.
- Cả ba kiểm tra trả exit code 0.
- Test cases ở phút 3, 4, 5 kiểm đúng pending/firing/recovery.
- Một bản copy synthetic fixture đã được kiểm bằng hash.
- CI rerun trên cùng version/commit cho cùng expected results.

**Không thực hiện lab này trên file module đang được biên soạn**; đây là hướng dẫn tạo test repo của người học.

## 63. Lab B — Mutation test: sửa `for` để CI phải bắt lỗi

**Mục tiêu:** kiểm CI có thật sự bảo vệ behavior mong muốn, không chỉ chạy test có vẻ xanh.

### Baseline

```yaml
- alert: CheckoutTargetDown
  expr: up{job="checkout"} == 0
  for: 2m
```

### Mutation chỉ trong sandbox

```yaml
- alert: CheckoutTargetDown
  expr: up{job="checkout"} == 0
  for: 1m
```

Với input `up=0` bắt đầu lúc 2m:

| Eval time | Baseline `for: 2m` | Mutation `for: 1m` |
| --- | --- | --- |
| 2m | Pending | Pending |
| 3m | Pending | **Firing** |
| 4m | Firing | Firing |

Test `exp_alerts: []` tại 3m phải **fail** khi mutation làm alert firing sớm hơn. Sau đó trả rule về baseline và test PASS.

### Bài học

Một test có expected firing ở 4m nhưng **không test non-firing ở 3m** có thể bỏ lọt mutation này. Quality gate tốt phải có **positive và negative assertions** quanh ranh giới `for`.

## 64. Lab C — Kiểm sai khác zero, missing và stale

Giả sử rule health dựa trên metric `up`.

### Input cases

```yaml
input_series:
  - series: 'up{job="checkout",instance="checkout-a"}'
    values: '1 0 0 1 _ stale'
```

Các trạng thái:

- `1`: target scrape thành công.
- `0`: scrape target tồn tại nhưng fail.
- `_`: không có sample cho slot đó.
- `stale`: marker chỉ ra series đã stale, không tương đương giá trị 0.

### Bài tập

Thiết kế hai alerts:

1. Target down khi `up == 0` kéo dài theo `for`.
2. Target missing khi `monitoring_expected_target unless on(...) up` có phần tử mất.

### Đáp án

Một rule `up == 0` **không thể** phát hiện series đã biến mất khỏi instant vector. Rule missing cần **inventory được đánh giá độc lập**; test trên source không có series phải assert missing alert, không default zero.

### Nghiệm thu

CI cần test trường hợp missing **không** bị đánh giá là healthy, nhưng tránh làm page từ missing tạm thời dưới threshold đã duyệt.

## 65. Lab D — Kiểm Helm render và Operator CR tương thích

**Mục tiêu:** chỉ xuất hiện đúng các scrape jobs/rules và không mở port ngoài dự kiến sau chart update.

### Bước 1 — Render (sandbox/staging chart)

```bash
helm lint ./helm-chart -f helm/values.yaml
helm template prometheus-lab ./helm-chart \
  -n monitoring-lab \
  -f helm/values.yaml \
  > rendered-manifests.yaml
```

### Bước 2 — Review

So trước/sau các thuộc tính:

- `Prometheus.spec.replicas`, `externalLabels`, `retention`.
- `ServiceMonitor`/`PodMonitor` namespace/label selectors.
- `PrometheusRule.spec.groups`, rule label/annotation ownership.
- Containers `args`, volume mounts, PVC/SecurityContext.
- NetworkPolicy allowed flows, public Service/Ingress ports.

### Bước 3 — Validate

Trên staging cluster có CRD tương ứng:

```bash
kubectl apply --dry-run=server -f rendered-manifests.yaml
```

### Nghiệm thu

Nếu chart upgrade làm một `ServiceMonitor` đổi `metadata.labels` và Prometheus không chọn nó, CI/staging phải báo mismatch; **`helm lint` PASS riêng lẻ không đủ**.

## 66. Lab E — Alert routing từ unit labels tới receiver thử

**Mục tiêu:** chứng minh việc thay `severity` hoặc `team` không khiến notification đi sai.

### Input

```text
Rule:
  alertname=CheckoutTargetDown
  severity=page
  team=checkout

Alertmanager route:
  team=checkout, severity=page
  receiver=checkout-test-webhook (staging)
```

### Kiểm thử

1. `promtool test rules` assert labels/annotations.
2. `amtool check-config` validate matcher syntax/UTF-8 warnings.
3. Đánh giá routing tree theo spec/fixtures.
4. Trên staging được phép, gửi synthetic canary alert vào **receiver test**, không tới người trực thật.
5. Ghi receiver acknowledgment/latency và kết quả suppression/silence.

### Mutation

Nếu đổi `team=checkout` thành `team=platform`, rule test phải FAIL do `exp_labels` không match; nếu tests update theo change, staging routing test vẫn cần đánh giá receiver tương ứng.

## 67. Lab F — Evidence manifest và tính toàn vẹn artifact

**Mục tiêu:** chứng minh CI PASS thuộc đúng SHA và output không bị thay đổi sau khi kiểm.

### Các bước

1. Ghi `git rev-parse HEAD` vào build metadata (chỉ repo lab).
2. Ghi `promtool --version` và image digest.
3. Hash test/rule input files.
4. Chạy validation và test; xuất JUnit/logs.
5. Hash generated artifacts **sau khi redact**.
6. Sinh evidence manifest với run ID, exit code, timestamp UTC.
7. Upload vào artifact store theo run ID/commit SHA.
8. Người review tải artifact, kiểm hashes, đối chiếu commit.

### Kiểm thử âm

Sau khi giữ bản gốc, sửa một byte của file artifact **trong bản sao test cục bộ**. `sha256sum -c` phải báo mismatch. Không sửa artifacts đã dùng làm approval thực tế.

### Đáp án nguyên tắc

Nếu chỉ lưu hash và artifact trong cùng chỗ có thể bị ghi đè, kẻ có quyền ghi có thể thay cả hai. Với security-critical releases, thêm **immutable store/attestation/signature** và access audit.

## 68. Lab G — Canary stop conditions và post-deploy evidence

**Mục tiêu:** sau rollout một job scrape mới, xác minh không làm giảm coverage và không tăng TSDB ngoài budget.

### Kịch bản giả định

```text
Baseline:
  checkout expected targets = 6
  checkout actual targets = 6
  active series = 400.000
  rule failures/15m = 0

Proposed:
  add one approved exporter job = +1 target
  expected active series growth <= 5.000
```

### Canary assertions

1. Expected targets sau deploy = 7, actual discovered = 7.
2. Cả 7 critical targets `up=1` sau thời gian warm-up đã định.
3. `prometheus_tsdb_head_series` tăng không quá **5.000 ngoài noise budget**.
4. Không tăng rule evaluation failures/remote queue lag ngoài SLO.
5. Dashboard metric family mới có samples và labels chính xác.
6. Không mở Service/Ingress mới ra Internet.

Nếu active series tăng 100.000, **dừng rollout** và xem label cardinality; không sửa ngưỡng 5.000 thành 100.000 sau khi đã quan sát.

## 69. Lab H — Mô phỏng rollback và đóng change record

**Chỉ dành cho staging/sandbox.**

### Chuẩn bị

Hai revisions được pin: A (baseline) và B (thay đổi). Snapshot evidence của A gồm target inventory, rule outputs, app canary data, deployment digest.

### Thực hành

1. Deploy A; kiểm probe/query/alerts, capture timestamp.
2. Deploy B; quan sát change.
3. Tạo một failure condition được phê duyệt trong lab (ví dụ relabel regex loại target giả).
4. Kích hoạt rollback về A.
5. Đọc lại runtime digest và target inventory.
6. Ghi thời gian phát hiện, quyết định, rollback và data recovery.
7. Lưu evidence trước/sau, issue/PR link và người duyệt.

### Đáp án

Rollback PASS khi các **runtime contracts** quay lại baseline; vẫn phải báo data gap nếu đã có scrape thất bại. Không hứa “đã hoàn tác mọi thứ” chỉ vì ConfigMap/Helm revision trở về A.

## 70. Bài tập tự đánh giá (30 câu có đáp án)

### Bài 1 — YAML parse pass có chứng minh relabel đúng không?

**Đáp án:** Không. Parser không biết intended target inventory. Phải kiểm relabel/SD output và active-vs-expected targets trong staging.

### Bài 2 — `promtool check rules` khác `promtool test rules` ở đâu?

**Đáp án:** `check rules` kiểm file/PromQL schema và lint có hỗ trợ; `test rules` đánh giá rules trên synthetic time series rồi so expected alerts/recorded values.

### Bài 3 — Vì sao không dùng một binary `promtool latest` cho mọi fleet?

**Đáp án:** Parser/feature flags/schema khác giữa Prometheus versions. Kết quả của binary mới không bảo đảm binary cũ trong production nhận config.

### Bài 4 — `promtool check config --syntax-only` pass thì được deploy?

**Đáp án:** Không. Nó có thể bỏ kiểm file references/content; cần full validation và staging verification phù hợp.

### Bài 5 — File `tests/availability.test.yml` dùng với lệnh nào?

**Đáp án:** `promtool test rules tests/availability.test.yml`, không phải `promtool check rules tests/availability.test.yml`.

### Bài 6 — `for: 2m`, condition true từ 2m, eval mỗi 1m; lúc 3m có firing?

**Đáp án:** Chưa, ở 3m mới liên tục được 1 phút. Lúc 4m mới đạt 2m và có thể firing.

### Bài 7 — Alert hồi phục ở 5m, test gì?

**Đáp án:** Tại `eval_time: 5m` assert `exp_alerts: []` cho alert đó; nếu rule không reset trạng thái đúng thì test phải fail.

### Bài 8 — `exp_alerts: []` kiểm pending hay inactive?

**Đáp án:** Nó chỉ assert **không có alert firing** trong output của test case; không tự xác nhận pending vs inactive.

### Bài 9 — Fixture `1+0x3` có bao nhiêu samples?

**Đáp án:** Bốn samples: `1 1 1 1`.

### Bài 10 — `_`, `stale` và `0` có tương đương nhau?

**Đáp án:** Không. Chúng biểu diễn missing sample, staleness marker và một giá trị zero hợp lệ.

### Bài 11 — `time()` trong test mặc định được tính từ đâu?

**Đáp án:** Theo unit test default start timestamp Unix epoch 0; `eval_time` là offset. Dùng `start_timestamp` nếu muốn ngày/giờ deterministic khác.

### Bài 12 — Dùng `promql_expr_test` để bảo vệ recording rule nào?

**Đáp án:** Chọn expression hoặc recording metric output và expected labels/values ở một `eval_time`; test cả normal/zero/reset/missing.

### Bài 13 — Một rule `absent(up{job="checkout"})` phát hiện checkout-2 biến mất khi checkout-1 còn?

**Đáp án:** Không. Cần independent expected inventory so từng identity hoặc rule riêng cho target đã biết.

### Bài 14 — Unit test `ALERTS` firing chứng minh notification đến Slack?

**Đáp án:** Không. Cần Alertmanager route/inhibition test và một staging synthetic receiver acknowledgment.

### Bài 15 — `amtool check-config` pass có nghĩa route đã gửi tới người thật?

**Đáp án:** Không. Nó validate config/parser, không thực hiện E2E delivery; warnings strict UTF-8 matchers cũng phải được xem.

### Bài 16 — Helm `lint` pass nhưng target mất, nguyên nhân có thể?

**Đáp án:** Generated ServiceMonitor selectors, namespace, Service port name, TLS/RBAC hoặc relabel logic không match; phải kiểm generated resources và staging targets.

### Bài 17 — `PrometheusRule` CR có thể đưa trực tiếp vào `promtool check rules`?

**Đáp án:** Không. CR root là `apiVersion/kind/metadata/spec.groups`; Prometheus native rule file có root `groups`. Phải extract `spec.groups` và kiểm CRD schema riêng.

### Bài 18 — `kubectl apply --dry-run=server` có đảm bảo Operator đã nạp rules?

**Đáp án:** Không. Nó kiểm API admission, không chờ reconcile hay kiểm loaded `/api/v1/rules`.

### Bài 19 — Thêm dynamic `request_id` label, CI syntax/rule tests đủ chưa?

**Đáp án:** Chưa. Cần cardinality/performance gate trên representative workload và label contract review.

### Bài 20 — Prometheus `up=1` chứng minh metric family SLI tồn tại?

**Đáp án:** Không. Target có thể scrape 200 hợp lệ nhưng metric đã bị rename/drop; phải query expected series.

### Bài 21 — Tại sao không chỉ lưu screenshot pipeline xanh?

**Đáp án:** Không chứng minh đúng input SHA, validator version, commands, test case coverage, generated artifacts hay approval/run-time revision.

### Bài 22 — Cần những trường nào trong evidence manifest?

**Đáp án:** Commit/base SHA, CI run ID, timestamp UTC, tool versions/digests, input hashes, check statuses/exit codes/log links, environment scope và approval reference.

### Bài 23 — SHA256 file đặt cạnh artifact có chống mọi sửa đổi không?

**Đáp án:** Không. Người có quyền ghi có thể sửa cả artifact và hash; cần immutable store/signing/attestation khi threat model đòi provenance mạnh.

### Bài 24 — Một job bị skip vì path filter được ghi `PASS`?

**Đáp án:** Không. Ghi `NOT_RUN` hoặc `SKIPPED`; required tests chưa chạy không được coi đã pass.

### Bài 25 — CI run commit A xanh, deploy commit B được không?

**Đáp án:** Không dùng evidence A để phê duyệt B. Phải rerun hoặc đảm bảo deploy artifact thật sự gắn A theo policy.

### Bài 26 — Vì sao không lưu secrets để tăng khả năng tái hiện?

**Đáp án:** Secrets trong logs/artifacts tăng rủi ro rò rỉ; lưu references/hashes/metadata thích hợp, bảo vệ values trong secret manager.

### Bài 27 — Remote Write sender báo đã gửi, xác nhận remote backend khỏe thế nào?

**Đáp án:** Query synthetic metric ở **remote receiver** để đo visibility lag, kiểm queue backlog và labels, không chỉ sender counter.

### Bài 28 — Rollback config sẽ tự phục hồi samples bị mất lúc scrape fail?

**Đáp án:** Không. Config rollback không backfill missing samples. Cần ghi data gap/RPO và cơ chế backup/remote/backfill riêng nếu khả dụng.

### Bài 29 — PR sửa `external_labels` nhưng không sửa rules, test scope có thể giảm?

**Đáp án:** Không mặc định. Label identity thay đổi có thể ảnh hưởng HA dedup, remote write, Alertmanager routing, Federation và dashboards; cần integration test rộng.

### Bài 30 — Khi nào đủ điều kiện đóng change?

**Đáp án:** Gates tương thích đã PASS trên **đúng SHA/artifact**, approvals hợp lệ, canary/post-deploy SLI đạt, runtime revision khớp, data/alerts được kiểm và evidence immutable/reviewable đã lưu; không có blocker chưa xử lý.

## 71. Checklist nghiệm thu CI và lưu bằng chứng khi thay Prometheus config

### Xác định thay đổi

1. PR có change ID, issue, owner và mục tiêu nghiệp vụ?
2. Đã xác định đúng Prometheus/Alertmanager/Grafana/Operator components bị ảnh hưởng?
3. Có liệt kê clusters/namespaces/tenants liên quan?
4. Đã phân loại risk low/medium/high/critical theo nội quy?
5. Có bản baseline trước thay đổi và khả năng quay lại revision đó?
6. Có contract về số targets, recording metrics, alert routes và labels?
7. Có ngưỡng cardinality/performance/data freshness được ghi **trước rollout**?
8. Có xác định change ảnh hưởng `scrape_interval`, `evaluation_interval` hoặc retention?
9. Có kiểm bản diff ngoài phần YAML nhìn thấy, ví dụ generated Helm/Operator config?
10. Có review từ owners của alerts/SLIs/downstream dashboards liên quan?

### Pin toolchain và xác nhận compatibility

11. `promtool --version` được lưu trong artifact?
12. Promtool binary tương thích với Prometheus target version?
13. Nếu nhiều clusters khác version, có compatibility matrix/test jobs phù hợp?
14. Prometheus/Alertmanager image và Helm/chart dependencies được pin tag/digest?
15. Toolchain không tự thay thành `latest` giữa CI và deploy?
16. Có kiểm các feature flags (experimental PromQL, OTLP, native histogram) theo version?
17. Prometheus Operator CRDs và server version tương thích?
18. GitHub Actions/build actions được pin/kiểm provenance theo security policy?
19. CI runner hạn chế quyền, network và credentials cho PR không tin cậy?
20. Có thể chạy lại offline unit tests bằng cùng binaries/inputs?

### Validators

21. `promtool check config` chạy trên config thực sẽ được load?
22. Nếu dùng `--syntax-only`, có full validation bắt buộc ở bước bảo vệ khác?
23. Mọi rule file được check, không bị bỏ qua vì glob/relative path sai?
24. `promtool check rules` có lint theo policy?
25. Lint warnings được phân loại/fail/exception chứ không bị bỏ qua?
26. `promtool test rules` chạy với fixture có `rule_files` đúng?
27. `promtool check web-config` chạy khi thay HTTPS/auth?
28. `amtool check-config` chạy khi thay Alertmanager?
29. Có kiểm warnings UTF-8 matchers/parser compatibility?
30. Có kiểm exporter/client/Collector config riêng nếu change đụng ingestion?
31. Có JSON/YAML schema/lint cho Grafana/provisioning/Kubernetes resources?
32. Có validate expected source files/artifacts tồn tại và **không bị skipped**?

### Unit tests và coverage hành vi

33. Recording rules có test expected values/labels?
34. Alert rules có test firing và non-firing trước `for`?
35. Recovery làm alert hết firing đúng thời gian?
36. Input fixture gồm zero, missing, stale nếu contract cần?
37. Counter reset và scrape gaps được kiểm trên các rate queries quan trọng?
38. Test ratio queries tránh divide-by-zero và missing denominator?
39. Có test absent/target missing với independent inventory khi cần?
40. Alert exp_labels bảo vệ routing labels severity/team/cluster?
41. Alert exp_annotations bảo vệ runbook/context và không chứa secret?
42. Group evaluation order/interval dependencies đã được xem?
43. Tên recording rule/labelset không va chạm nguồn metrics?
44. Unit tests có tên/owner và liên kết incidents hoặc failure modes?
45. Một mutation test có thể khiến suite fail khi behavior sai?
46. Test suite kết thúc exit code 0 **và** có số cases expected đã chạy?

### Rendered manifest và staging

47. Helm lint/template chạy trên chart/version pinned?
48. Generated YAML/ConfigMap/Prometheus CR được inspect/validate?
49. Native `PrometheusRule.spec.groups` đã được convert/check với promtool?
50. `ServiceMonitor`/`PodMonitor` selectors đã được so với target labels/ports?
51. RBAC/NetworkPolicy/TLS/secret references được review?
52. Kubernetes server dry-run (nếu dùng) chạy trên staging CRD tương thích?
53. Operator reconcile đã tạo đúng rules/config/flags ở staging?
54. Prometheus `/-/ready` và `/api/v1/query` smoke tests thành công?
55. `/api/v1/targets` có đủ expected targets, không chỉ discovered ratio?
56. `up=1` và expected metric families có samples tươi?
57. Rule groups ở `/api/v1/rules` healthy và actual output có data?
58. Alertmanager route/synthetic receiver ACK được kiểm khi cần?
59. Grafana variables/panels chịu thay đổi có query thật/không No Data?
60. Remote Write/OTLP sender progress và receiver visibility được kiểm nếu dùng?
61. Cardinality/TSDB/CPU/memory/WAL/PVC impact nằm trong budget?
62. CI/staging không ghi credentials hay sensitive metric labels vào public artifact?

### Evidence integrity, approvals và triển khai

63. Evidence manifest có commit SHA, base SHA, CI run ID và UTC timestamp?
64. Có ghi tool versions **và** image digests thực?
65. Test logs/stdout/stderr, exit codes và JUnit được lưu khi test fail?
66. Artifact thiếu được ghi `EVIDENCE_INCOMPLETE`, không coi PASS?
67. SHA-256 của input và output artifacts đã được ghi và kiểm?
68. Đã redact secrets/PII trong manifests, labels, logs trước upload?
69. Artifact storage có scope/access audit/retention theo policy?
70. Artifact nhạy cảm không lưu ở URL public hoặc path `latest` có thể ghi đè?
71. Approval gắn với đúng commit SHA và artifact đã test?
72. Khi commit/chart/image đổi sau approval, có re-run/review theo policy?
73. Deploy revision/digest **khớp** artifact đã kiểm trong CI?
74. High-risk change có canary scope và stop conditions xác định trước?
75. Có rollback revision A được pin, không dựa vào image tag trôi?
76. Có phân biệt rollback config và khôi phục dữ liệu đã mất?
77. Post-deploy có observed runtime config/reload/target/rule evidence?
78. Monitoring/alert delivery/data freshness tiếp tục đạt SLO sau deploy?
79. Mọi failed/waived gates được ghi lý do, owner và expiry/compensating controls?
80. Chỉ đóng change khi **đúng artifact, đúng checks, đúng owner approval và đúng runtime behavior** đều được chứng minh?

## 72. Tổng kết: CI kiểm được điều gì, bằng chứng bảo vệ quyết định nào?

Đưa kiểm tra vào CI cho Prometheus là bước chuyển từ “cấu hình do người có kinh nghiệm sửa” sang “cấu hình là **phần mềm có kiểm thử, contract, provenance và khả năng rollback**”.

### Năm nguyên tắc xuyên suốt

1. **Kiểm đầu vào bằng đúng version:** `promtool check config`, `check rules`, `check web-config`, `amtool check-config` và validation Helm/Operator phù hợp với những binaries/CRDs sẽ chạy.
2. **Kiểm hành vi bằng dữ liệu giả lập:** `promtool test rules` phải có inputs bình thường, fail, recovery, missing/stale, counter resets và assertions của alert labels/annotations; “PromQL parse được” không đủ.
3. **Kiểm artifacts sau khi render:** Helm/Operator có thể tạo output khác source values; validation phải áp lên **manifest/config thực triển khai** và selectors/ports/labels.
4. **Gắn evidence với immutable identity:** commit SHA, image digests, test outputs, JUnit, exit codes, input/output hashes, UTC timestamps, approval và deployed revision. Không lấy log CI xanh cũ làm giấy thông hành cho bản mới.
5. **Kiểm staging và post-deploy:** expected targets, metric families, rule evaluation, Alertmanager delivery, remote visibility, TSDB/cardinality, Grafana query và SLO phải đạt. Có stop conditions/rollback và ghi data gap nếu xảy ra.

### Chuỗi giao việc hoàn chỉnh

```text
Change request + ownership
  -> PR + scoped diff + risk classification
  -> Syntax/schema/lint checks
  -> PromQL/rule unit tests
  -> Rendered Helm/Operator verification
  -> Staging integration + canary
  -> Approved SHA/image digest + evidence manifest
  -> Progressive deployment
  -> Post-deploy SLO/data validation
  -> Close with audit trail OR rollback with incident follow-up
```

**Định nghĩa hoàn tất:** một thay đổi không chỉ “đã deploy thành công” mà phải có bằng chứng **cấu hình đúng, logic rule đúng, deployment chọn đúng targets, dữ liệu/alerts đúng, hệ thống không bị quá tải, các kiểm tra được thực thi trên đúng commit/artifact và kết quả lưu đủ để kiểm toán**.

### Tài liệu chính thức đối chiếu

- [Prometheus — Promtool command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — Unit testing for rules: input_series, alert_rule_test, promql_expr_test](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Prometheus — Recording rules and check rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules and for semantics](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Configuration reference: scrape, remote write and relabel](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — HTTP API for targets, rules, config, TSDB status](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Management API healthy and ready](https://prometheus.io/docs/prometheus/latest/management_api/)
- [Prometheus — HTTP client config for promtool](https://prometheus.io/docs/prometheus/latest/configuration/promtool/)
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/)
- [Prometheus — Remote Write tuning](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Storage and TSDB](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — OpenTelemetry backend and OTLP receiver](https://prometheus.io/docs/guides/opentelemetry/)
- [Alertmanager — Configuration and matcher validation](https://prometheus.io/docs/alerting/latest/configuration/)
- [Prometheus Operator — API reference for Prometheus, PrometheusRule, ServiceMonitor](https://prometheus-operator.dev/docs/api-reference/api/)
- [Helm — helm lint](https://helm.sh/docs/helm/helm_lint/)
- [Helm — helm template](https://helm.sh/docs/helm/helm_template/)
- [Kubernetes — Declarative object management, dry-run and validation](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/)
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Grafana — Provisioning dashboards and data sources](https://grafana.com/docs/grafana/latest/administration/provisioning/)
- [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions)
- [GitHub Actions — Store workflow data as artifacts](https://docs.github.com/en/actions/using-workflows/storing-workflow-data-as-artifacts)
- [SLSA — Provenance and supply-chain integrity](https://slsa.dev/spec/v1.0/provenance)
