# Kiểm tra cấu hình, thử quy tắc và triển khai lần lượt có kiểm chứng

Một nhóm sửa **metric_relabel_configs** để giảm cardinality. Kiểm tra YAML hợp lệ, Prometheus reload thành công và mọi targets vẫn **UP**. Tuy nhiên, một biểu thức keep đã loại mất histogram HTTP latency mà alert SLO cần. Một nhóm khác đổi **for: 5m** thành **for: 30s** khiến cảnh báo nhiễu liên tục, dù PromQL vẫn parse đúng. Nếu cập nhật đồng loạt toàn bộ Prometheus replicas, không còn canary lành để so sánh trước khi quyết định rollback.

Ba câu hỏi cần trả lời độc lập:

1. **Config/rules có cú pháp và cấu trúc hợp lệ?**
2. **Với samples và evaluation time được xác định, recording/alerting rules có hành vi đúng?**
3. **Ở môi trường thực, bản mới có được nạp và có giữ đúng target coverage, data completeness, rule health và delivery path?**

Bài thuộc chương **Quản lý thay đổi** trong module **OBSERVABILITY_METRICS_PROMETHEUS**, phục vụ vận hành Prometheus từ time series, scrape, discovery/relabeling và PromQL tới recording/alerting rules, TSDB, tích hợp Grafana, hiệu năng và cardinality. Chủ đề trực tiếp là **kiểm tra cấu hình, thử quy tắc và triển khai lần lượt có kiểm chứng**.

**Kết quả học tập**

- Phân biệt những thay đổi có thể reload YAML và những thay đổi cần restart, thay command-line flags, Kubernetes manifests hoặc controller reconciliation.
- Sử dụng **promtool check config**, **check rules**, **test rules** và kiểm tra service discovery đúng phạm vi.
- Viết unit tests theo **input_series**, **eval_time**, **exp_alerts**, **exp_samples** với ranh giới thời gian **for**.
- Thiết kế baseline và invariants cho target count, scrape success, required metrics, cardinality, alerting, remote write.
- Rollout qua **staging → canary → nhiều wave có gates**, định nghĩa tiêu chí GO/NO-GO và rollback trước khi deploy.
- Xác minh đúng bản đang chạy bằng read-only API, reload self-metrics, Targets, Rules và PromQL thay vì chỉ tin thông báo triển khai.
- Hoàn thành một change record có thể audit, lab và checklist hậu kiểm.

## 1. Tại sao quản lý thay đổi ảnh hưởng trực tiếp đến telemetry?

### 1.1. Một thay đổi nhỏ có thể ảnh hưởng cả hệ thống

| Thay đổi | Sai lầm dễ gặp | Hậu quả |
|---|---|---|
| Discovery hoặc relabel_configs | Regex keep loại nhầm namespaces | Targets biến mất, up series có thể stale |
| Scrape interval, timeout, limits | Quotas quá thấp | Scrape thất bại hoặc chậm |
| Metric relabeling | Drop metrics latency/SLI | up=1 nhưng dashboard/alerts thiếu dữ liệu |
| Metric labels | Bỏ nhãn instance/replica | Trộn series hoặc double-count |
| Recording rules | Đổi record name/aggregation labels | Downstream selectors không còn match |
| Alerting rules | Đổi for, threshold, severity | Firing sai thời điểm hoặc sai on-call routing |
| Remote write | Xóa external HA identity | Receiver conflict, queue backlog |
| TSDB, process flags | Coi mọi thứ chỉ cần reload YAML | Thay đổi không có hiệu lực hoặc cần restart |

Độ rủi ro phụ thuộc **blast radius và semantics**, không phụ thuộc độ dài Git diff. Thay một ký tự từ toán tử **>** sang **>=** có thể thay thời điểm alert match; bỏ một label có thể hợp nhất hàng nghìn series.

### 1.2. Ba lớp bằng chứng

~~~mermaid
flowchart TD
  PR["PR: proposed change"] --> Static["Static check: config + syntax + lint"]
  Static --> Unit["Deterministic unit tests for rules"]
  Unit --> Stage["Staging then one canary"]
  Stage --> Runtime["Loaded config + targets + rules + data verification"]
  Runtime --> Gate{"Guardrails pass?"}
  Gate -->|Yes| Next["Next rollout wave"]
  Gate -->|No| Back["Stop / rollback"]
~~~

- **Static PASS** chỉ cho biết một phần điều kiện cú pháp, file references và checks có thể xác minh offline.
- **Behavior PASS** chứng minh rule cho ra expected output với synthetic data/timeline do người kiểm thử quy định.
- **Runtime PASS** xác nhận Prometheus thực sự nạp bản cần triển khai, targets và metrics đúng, rules evaluate thành công, alert pipeline không suy giảm.

Không lớp nào thay thế đầy đủ hai lớp còn lại.

### 1.3. Không phải thay đổi nào cũng reload được

Prometheus nhận cấu hình từ **command-line flags**, **prometheus.yml**, referenced rule files, web configuration, và đôi khi từ **Prometheus Operator/Helm/GitOps**. YAML có thể reload bằng SIGHUP hoặc HTTP lifecycle endpoint, nhưng những flags quản lý process, listener hoặc storage có thể cần rolling restart.

Bản Prometheus mới có thể chuyển một số thiết lập từ flags vào YAML. Luôn tra chính xác **version server** và **tầng cấu hình có hiệu lực**; không giả định reload có thể thay bất kỳ flag nào.

### 1.4. Ranh giới an toàn

Không thử nghiệm bằng cách drop production targets, xóa TSDB hoặc tạo alert paging thật khi chưa được phê duyệt. Các lệnh trong bài là **ví dụ lab/CI**, không phải lệnh đã chạy trên một hệ thống cụ thể. Thực thi production cần quyền của owner, đường rollback và thời gian quan sát phù hợp.

### 1.5. Rollback không khôi phục dữ liệu lịch sử

Nếu metric_relabel loại mẫu trong 10 phút, việc hoàn nguyên config chỉ giúp các scrapes tiếp theo thu thập lại; mẫu đã không ingest **không tự xuất hiện lại**. Nếu đổi nhãn, series trước/sau cutover có thể là hai series khác nhau. Cần ghi chính xác cửa sổ ảnh hưởng và hạn chế của rollback.

## 2. Khóa phạm vi, baseline và điều kiện nghiệm thu

### 2.1. Một change record tối thiểu

~~~text
Change ID / Git commit / owner / approver:
Prometheus version and target environment:
Affected replicas, shards, namespaces, tenants:
Changed config/rule files or CRDs:
Problem and intended benefits:
Expected targets and required metric contract:
Baseline queries and time range:
Canary and rollout wave order:
Abort thresholds and rollback artifact:
Maintenance window and communication:
~~~

Mẫu này là tài liệu vận hành, không phải schema cấu hình Prometheus.

### 2.2. Baseline có số liệu, không chỉ ảnh chụp màu xanh

Giả sử job checkout có đúng ba targets tĩnh:

| Invariant | Giá trị trước thay đổi (giả định) | Cách đo |
|---|---:|---|
| Expected targets | 3 | IaC hoặc danh sách owner quản lý |
| Observed up series | 3 | count(up{job="checkout"}) |
| Healthy targets | 3 | sum(up{job="checkout"}) |
| Scrape duration p95 | 0,3 s | scrape_duration_seconds qua range |
| Post relabel samples | Khoảng 1.200/target | scrape_samples_post_metric_relabeling |
| Required SLO metric families | 12 | Instrumentation contract |
| Rule eval failures | 0/15m | Prometheus self-metrics |
| Remote-write backlog | Bình thường | Sender and receiver health |

Những số này **không phải default hoặc production target**. Một snapshot tại lúc tải thấp không đủ làm baseline cho hệ thống có autoscaling hoặc daily peak.

### 2.3. Phân biệt observed targets với expected targets

~~~promql
count(up{job="checkout"})
~~~

chỉ đếm những **up series còn được quan sát**, kể cả up=0. Nếu target bị loại khỏi discovery, up có thể biến mất thay vì về 0. Với job tĩnh phải có ba targets, một guardrail là:

~~~promql
(count(up{job="checkout"}) or vector(0)) < 3
~~~

Với Kubernetes autoscaling, expected phải được lấy từ desired workload/endpoint inventory và policy, không hardcode 3.

### 2.4. Required metrics cần tách khỏi up

Một exporter **up=1** vẫn có thể không expose metric nghiệp vụ, hoặc bị metric relabel drop. Định nghĩa một số metrics bắt buộc:

~~~promql
http_requests_total{job="checkout"}
~~~

~~~promql
http_request_duration_seconds_count{job="checkout"}
~~~

Với classic histogram, có thể cần các bucket series; với native histogram, biểu diễn và tên khác. Các tên trên là ví dụ, phải thay bằng metric contract thực và lưu ý metric event-driven chưa được khởi tạo.

### 2.5. Hợp đồng labels và cardinality

~~~text
Required stable identity:
  job, instance, service, environment, cluster (as applicable)
Aggregation:
  route, method, response_code
Avoid unbounded labels:
  request_id, user_id, raw dynamic paths
Remote HA identities if needed:
  cluster, replica
~~~

Không được giảm cardinality bằng cách drop nhãn duy nhất giúp phân biệt hai Counters độc lập. Đồng thời không được thêm random ID ở mỗi scrape để tạo series mới. Chọn **nhãn ổn định theo nguồn** và thử query results/series count trước/sau.

### 2.6. Quy định rõ GO và NO-GO

Ví dụ một canary với scrape_interval=30s, evaluation_interval=1m:

~~~text
GO:
  new revision confirmed loaded
  all expected checkout targets active
  required SLO metrics queryable
  scrape success and duration within baseline tolerance
  recording outputs and rule errors in range
  remote write and notification path healthy
  alert routing/template checked in safe staging route

NO-GO:
  failed reload, missing critical target or metric
  unexpected rule failure
  rejected samples spike or TSDB memory/series explosion
  remote receiver backlog grows without recovery
  critical alert unexpectedly missing or paging wrong team
~~~

Không quy định quan sát một mốc cố định cho mọi jobs. Với scrape 5 phút hoặc alert có **for:30m**, canary phải có đủ **lần scrape/evaluation** và bài unit test cho biên thời gian. Kế hoạch quan sát phải dựa trên detection horizon và cửa sổ rollout thật.

### 2.7. Ba phiên bản cần đối chiếu

1. **Git commit/tag được duyệt**.
2. **Artifact cấu hình đã render** (Helm/Operator/templates có thể biến đổi bản Git).
3. **Loaded config/rules được Prometheus instance nạp**.

Không dừng kiểm tra ở việc CI ghi “deployed”: pod mount có thể chưa cập nhật, reload có thể thất bại, controller có thể chưa reconcile, hoặc một replica vẫn chạy revision cũ.

### 2.8. Xác định phạm vi cho từng wave

Một job scrape chung trên hai HA replicas có thể canary trên replica A, nhưng hai replicas cần có backend/alert dedup rõ. Với sharded Prometheus, một shard chỉ scrape tập targets riêng nên cần chọn canary có tính đại diện và không đánh mất phần coverage duy nhất của shard.

Canary tốt là **rủi ro thấp, vẫn có monitor độc lập, có dữ liệu đại diện và có cách so sánh chính xác**.

## 3. Kiểm tra cấu hình trước triển khai

### 3.1. Dùng đúng phiên bản promtool

~~~bash
promtool --version
promtool check config prometheus.yml
~~~

**promtool check config** kiểm tra tính hợp lệ của cấu hình Prometheus và những thành phần tham chiếu có thể đọc được. Dùng phiên bản promtool tương thích với server cần deploy, vì một key mới ở Prometheus phiên bản mới có thể bị báo unknown field trên bản cũ.

Không chỉ lưu kết quả PASS; lưu **tool version, commit SHA và đường dẫn rendered config** để có khả năng tái hiện.

### 3.2. Không nhầm --syntax-only với full validation

~~~bash
promtool check config --syntax-only prometheus.yml
~~~

Theo tài liệu, **--syntax-only** bỏ qua validation của referenced files và nội dung. Nó có thể PASS khi một **rule_files** path chưa được mount đúng. Khi dùng làm gate trước production phải chạy **full check config**, không chỉ syntax-only.

### 3.3. Lint duplicate rules và policy

~~~bash
promtool check config --lint=duplicate-rules --lint-fatal prometheus.yml
~~~

Với promtool hiện hành, **--lint-fatal** biến lỗi lint thành non-zero exit. Cờ **--lint=all** có thể bật những rules lint khác theo version; nên đọc help của binary đã pin.

Không nhầm lint duplicate rules với kiểm thử xem **hai recording rules khác files** có tạo cùng labelset lúc runtime theo mọi khả năng. Cần review ownership/output contract và unit tests.

### 3.4. Validate riêng các rules được render

~~~bash
promtool check rules alerts.yml recording.yml
~~~

Lệnh này kiểm tra YAML/PromQL syntax của các rule files. Nếu sửa rule expression:

~~~yaml
- alert: CheckoutTargetDown
  expr: up{job="checkout"} == 0
  for: 3m
~~~

thì check rules không xác nhận **t3 pending, t4 firing** khi target down từ t1. Cần behavior tests.

### 3.5. Kiểm tra service discovery và target relabel

~~~bash
promtool check service-discovery prometheus.yml checkout
~~~

Theo promtool hiện hành, lệnh này thực hiện discovery cho scrape job **checkout** và báo kết quả gồm relabeling. Nó hữu ích khi thay regex keep/drop, source_labels, target_label hoặc labelmap.

**Giới hạn:** chạy ngoài cluster có thể thiếu network credentials/API access; kết quả không nhất thiết giống Prometheus Pod. Nó cũng không chứng minh metric_relabel giữ các metric nghiệp vụ, vì metric relabel áp dụng sau scrape chứ không phải trong bước target discovery.

### 3.6. Web config là loại file riêng

Nếu deployment dùng TLS/auth web configuration:

~~~bash
promtool check web-config web.yml
~~~

Kiểm tra syntax/config file này riêng. Không đưa passwords/tokens vào CI logs hoặc lưu file secrets trong Git; cung cấp masked mounts/secret references theo cơ chế platform được chấp thuận.

### 3.7. Trường hợp Prometheus Operator/Helm

Một **ServiceMonitor**, **PodMonitor** hoặc **PrometheusRule** là Kubernetes custom resource; nó **không đồng nhất** với cú pháp native **scrape_configs** hoặc **groups** trong prometheus.yml. Vì vậy không đưa nguyên CRD vào promtool check config như thể đó là native config.

Quy trình phù hợp:

1. Validate Helm chart/Kubernetes CRD schema trong CI.
2. Kiểm tra selectors của Prometheus Operator chọn đúng objects và namespaces.
3. Kiểm tra cấu hình/rule files **đã được controller render** mà Prometheus thực sự sẽ nạp.
4. Sau rollout, xác minh active Targets, Rules API và self-metrics của từng Prometheus pod.

Lệnh Helm/kubectl cụ thể phụ thuộc cluster và không được coi là thao tác đã thực hiện trong bài.

### 3.8. Tách lỗi syntax, reference và runtime

| Tình huống | Offline check | Cần runtime verification |
|---|---|---|
| YAML indent hoặc key sai | Có thể phát hiện | Không |
| Rule file path thiếu | Full check có thể phát hiện | Kiểm tra mounted path thật |
| Query parser lỗi | check rules | Không nếu parser version giống server |
| Job Kubernetes label selector không match | Không bảo đảm | Service Discovery/Targets |
| Metric relabel drop SLO histogram | Syntax vẫn PASS | Required metric query |
| Rule alert severity đổi sai route | Syntax vẫn PASS | Alert unit test và safe routing test |
| Config chứa supported feature nhưng server cũ | Tool version-dependent | Server version/loaded config |
| Sample limit quá thấp cho production load | Syntax vẫn PASS | Scrape behavior và sample counts |

### 3.9. Không dùng ignore-unknown-fields để né lỗi

Một số lệnh promtool có **--ignore-unknown-fields** để hỗ trợ workflow đặc biệt có metadata ngoài schema. Nhưng Prometheus thường kiểm tra config chặt; trong CI production, cờ này có thể che lỗi đánh máy hoặc lệch phiên bản. Mặc định nên dùng strict validation.

### 3.10. Kiểm tra quyền và referenced files

Các file service discovery, CA certificates, bearer tokens, web config và rule paths phải được Prometheus process/container **đọc được** khi chạy thật. Check trên laptop với quyền quản trị không chứng minh mount/permissions trong Pod đúng. Runtime check phải bao gồm config load logs và resulting Targets/Rules.

## 4. Thử rule bằng chuỗi đầu vào và evaluation time

### 4.1. Mục tiêu của promtool test rules

~~~bash
promtool test rules checkout_test.yml
~~~

**promtool test rules** đánh giá recording và alerting rules với synthetic time series, rồi so expected output. Nó không cần một Prometheus server đang chạy, không thực hiện HTTP scrape, và không gửi alert tới Alertmanager.

Trong CI, bộ test phải trả lỗi khi thay đổi làm:

- Firing sớm/trễ so với **for**.
- Không hết firing sau recovery.
- Recording metric đổi tên/aggregation labels.
- Điều kiện thiếu samples bị hiểu nhầm thành 0.
- Annotations hoặc severity/team labels ngoài dự kiến.

### 4.2. File rule minh họa hoàn chỉnh

Đặt file tên **checkout_rules.yml** trong thư mục lab:

~~~yaml
groups:
  - name: checkout-rules
    interval: 1m
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 3m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: 'Exporter {{ $labels.instance }} cannot be scraped'

      - record: job:http_requests_total:sum
        expr: |
          sum by (job) (
            http_requests_total{job="checkout"}
          )
~~~

Cảnh báo mô phỏng một target bị scrape failed liên tục. Recording rule cộng Counter trên các instances và tạo metric mới với label **job**. Đây là fixture lý tưởng để kiểm tra label contract, nhưng trong production dùng **rate từng Counter trước khi sum** nếu muốn request throughput.

### 4.3. File kiểm thử độc lập

Đặt **checkout_test.yml** cùng thư mục, hoặc điều chỉnh rule_files theo vị trí thực:

~~~yaml
rule_files:
  - checkout_rules.yml

evaluation_interval: 1m

tests:
  - name: checkout-down-boundary-and-recording-output
    interval: 1m

    input_series:
      - series: 'up{job="checkout",instance="checkout-a:9100"}'
        values: '1 0x4 1x4'
      - series: 'http_requests_total{job="checkout",instance="a"}'
        values: '0+120x10'
      - series: 'http_requests_total{job="checkout",instance="b"}'
        values: '0+60x10'

    alert_rule_test:
      - eval_time: 1m
        alertname: CheckoutTargetDown
        exp_alerts: []

      - eval_time: 3m
        alertname: CheckoutTargetDown
        exp_alerts: []

      - eval_time: 4m
        alertname: CheckoutTargetDown
        exp_alerts:
          - exp_labels:
              job: checkout
              instance: checkout-a:9100
              severity: warning
              team: platform
            exp_annotations:
              summary: "Exporter checkout-a:9100 cannot be scraped"

      - eval_time: 6m
        alertname: CheckoutTargetDown
        exp_alerts: []

    promql_expr_test:
      - expr: 'job:http_requests_total:sum'
        eval_time: 3m
        exp_samples:
          - labels: 'job:http_requests_total:sum{job="checkout"}'
            value: 540

      - expr: 'job:http_requests_total:sum'
        eval_time: 6m
        exp_samples:
          - labels: 'job:http_requests_total:sum{job="checkout"}'
            value: 1080
~~~

Đây là **hai đoạn YAML minh họa trong bài**, không phải file đã được tạo ở filesystem; các lệnh kiểm thử là hướng dẫn cho lab/CI được cấp quyền. Chỉ tuyên bố test PASS sau khi thực sự chạy trên đúng files và phiên bản promtool.

### 4.4. Giải mã timeline cho alert

**values: '1 0x4 1x4'** được mở thành:

| t | up | Điều kiện up==0 | Alert với for:3m |
|---|---:|---|---|
| 0m | 1 | false | inactive |
| 1m | 0 | true lần đầu | pending |
| 2m | 0 | true | pending |
| 3m | 0 | true | pending |
| 4m | 0 | true đủ 3m | firing |
| 5m | 0 | true | firing |
| 6m | 1 | false | resolved |
| 7–10m | 1 | false | inactive |

**0x4** là **năm** samples giá trị 0, không phải bốn. Với evaluation interval 1m, alert bắt đầu pending t1m và đạt for=3m ở t4m.

**alert_rule_test** chỉ assert tập alerts **firing**, nên **exp_alerts: [] ở t3m** không có nghĩa chưa có pending alert.

### 4.5. Giải mã expected recording output

Counter A tăng 120 mỗi phút, B tăng 60 mỗi phút. Tại 3m:

~~~text
A = 360
B = 180
sum by (job) = 540
~~~

Tại 6m:

~~~text
A = 720
B = 360
sum by (job) = 1080
~~~

Tên output phải là **job:http_requests_total:sum**, labels chỉ còn **job="checkout"**. Nếu sửa expression thành sum by(job,instance), expected sẽ FAIL vì trả nhiều series theo instance.

### 4.6. Các trường hợp kiểm thử âm tính cần thêm

- **up luôn 1:** không firing.
- **up=0 thoáng qua rồi hồi phục trước for:** không firing.
- **up biến mất:** up==0 không đồng nghĩa absent; dùng absent/expected inventory rule riêng.
- **Flapping:** pending duration reset khi điều kiện ngừng true.
- **Alert severity/team đổi:** expected labels thay đổi, cần review routing.
- **Counter reset:** recording rate phải tính rate trên từng series rồi sum.
- **Thiếu samples trong range:** rate có thể trả empty, không phải 0.
- **Rule B đọc output rule A:** kiểm tra group evaluation order và cadence.

### 4.7. Fuzzy comparison không thay expected đúng

Tùy chọn **fuzzy_compare: true** chỉ giảm độ nghiêm ngặt rất nhỏ ở bit cuối mantissa của float. Nó không cho phép lệch 1%, nhầm labels hoặc firing sai phút. Để mặc định false, chỉ bật nếu đã chứng minh vấn đề floating precision.

### 4.8. Chạy suite và xem lỗi

~~~bash
promtool --version
promtool check rules checkout_rules.yml
promtool test rules checkout_test.yml
~~~

Khi cần debug một test group:

~~~bash
promtool test rules --run='checkout-down-.*' checkout_test.yml
~~~

Bản promtool hiện hành hỗ trợ **--run**, **--debug** và **--diff** (diff được ghi experimental). Sau khi debug một subset, CI vẫn phải chạy **toàn suite**.

### 4.9. Tại sao unit test không bảo đảm production?

Input series được người viết tạo; promtool **không kiểm tra** rằng Kubernetes ServiceMonitor đã discover đúng target, exporter expose đúng labelset hoặc Alertmanager gửi notification thật. Vì vậy test rules PASS chỉ là điều kiện cần về **rule semantics**, không phải acceptance của cả Prometheus deployment.

## 5. Test relabeling, metrics contract và cardinality

### 5.1. Hai loại relabel không cùng phạm vi

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: 'observability|payments'
    action: keep
~~~

Rule trên lọc **targets** trước khi scrape. Thay regex có thể loại hàng loạt targets khỏi job, khiến **up series biến mất** chứ không nhất thiết trở thành up=0.

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'http_.*|process_.*'
    action: keep
~~~

Rule này lọc **exporter samples** sau scrape. Target vẫn có thể up=1 nhưng các metrics không khớp bị bỏ; autogenerated scrape metrics như up không bị metric relabel loại.

### 5.2. Mẫu đánh giá trước khi sửa regex

Giả sử baseline có ba targets:

~~~text
namespace=payments, pod=checkout-a
namespace=payments, pod=checkout-b
namespace=observability, pod=node-metrics
~~~

Nếu đổi target keep từ **payments|observability** sang **payments**, expected observed targets giảm còn hai. Đây có thể là thay đổi đúng nếu ownership được phân chia, hoặc là **telemetry coverage loss** nếu node metrics vẫn bắt buộc phải có.

Bảng audit phải ghi expected changes theo namespace/role, không mặc định “target count không được giảm” cho mọi thay đổi có chủ đích.

### 5.3. Bắt buộc kiểm tra nhãn source identity

Một cấu hình có nguy cơ:

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: 'instance|pod'
~~~

Nếu nhãn instance/pod giúp phân biệt hai sources độc lập, drop có thể làm các samples cùng name/labels bị hợp nhất. Hệ quả có thể là duplicate timestamp, out-of-order, hoặc silent interleaving. CI cần kiểm tra **before/after labelsets của ít nhất hai sources**, không chỉ linter regex.

### 5.4. Sample counts không phải business correctness

~~~promql
scrape_samples_scraped{job="checkout"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout"}
~~~

Hai gauge cho biết mức trước/sau filtering mỗi scrape, nhưng không chứng minh SLO metrics còn đầy đủ. Một filter có thể giảm samples từ 2000 xuống 1200 do chủ ý; cũng có thể xóa toàn bộ histogram latency. Phải kiểm **required metrics by name/labels**, so với baseline của từng job.

### 5.5. Đánh giá khả năng chịu tải sau thay đổi

~~~promql
scrape_duration_seconds{job="checkout"}
~~~

~~~promql
prometheus_tsdb_head_series
~~~

Duration tăng, TSDB head series tăng hoặc scrape timeout sau rollout có thể do thêm exporters/labels/cardinality. Không dùng head series count làm số samples/scrape; chúng đo những đại lượng khác nhau.

### 5.6. Remote write có gate riêng

Nếu thay **write_relabel_configs**, **external_labels** hoặc remote_write endpoint, local Prometheus vẫn có thể query dữ liệu khỏe trong khi receiver mất mẫu hoặc backend gặp HA collision. Hậu kiểm phải bao gồm sender queue/lag/retries, receiver errors, dữ liệu ở đúng tenant và behavior dedup.

Không coi **up=1** hay local PromQL PASS là bằng chứng remote storage đã nhận đủ data.

### 5.7. Bảng nghiệm thu thay đổi nhãn

| Trước/sau | Cần so | Điều kiện fail |
|---|---|---|
| Target relabel | Discovered → active URLs/labels | Missing expected targets |
| Metric relabel | Required metric names/labels | Missing required SLI/SLO metrics |
| Labels | Final unique series identity | Hai streams độc lập thành một |
| Dashboard | Query selectors và units | Empty, double-count, wrong label |
| Alerting | Same expected firing/routing | Alert mất hoặc page sai owner |
| Storage | Head series, resources | Cardinality spike vượt budget |
| Remote write | Replica/cluster identity và lag | Backend rejects/double-count |

## 6. Triển khai từng đợt bằng canary và promotion gates

### 6.1. Canary là gì?

Canary không chỉ là deploy cho “một Pod trước”. Nó là bước **đưa revision mới vào một phạm vi nhỏ, có thể so sánh và có thể dừng**, trong khi các Prometheus instances khác vẫn chạy revision đã biết tốt.

~~~mermaid
flowchart TD
  Change["Reviewed change R2"] --> Stage["Staging"]
  Stage --> Canary["Canary instance / representative cohort"]
  Canary --> Gate{"GO / NO-GO?"}
  Gate -->|GO| Next["Next HA replica or shard"]
  Gate -->|NO-GO| Roll["Rollback canary to R1"]
  Next --> Final["Whole-fleet verification"]
~~~

Không ép phương án này cho mọi cluster. Nếu một shard là **nguồn duy nhất** scrape một tập targets, phải có shadow monitoring hoặc staging đủ đại diện để không mất coverage nếu canary fail.

### 6.2. Bảng waves mẫu

| Wave | Phạm vi | Điều kiện vào | Điều kiện ra |
|---|---|---|---|
| 0 | Git/CI | Change record và revision đã duyệt | Full static + unit tests PASS |
| 1 | Staging | Rendered artifact đúng | Discovery/scrape/rules/notifications test PASS |
| 2 | Canary | Rollback và external monitor sẵn | Loaded config và guardrails PASS |
| 3 | 1 HA replica / 1 cohort | Canary PASS | So baseline R1/R2, critical coverage PASS |
| 4 | Những replicas/shards còn lại | Không có dấu hiệu abort | Tất cả instances cùng revision |
| 5 | Hậu kiểm | Không có wave pending | Long-window evidence và closure |

**Cohort** là đơn vị thay đổi do owner xác định (server, shard, job hoặc tập targets), không phải một thành phần cấu hình Prometheus cố định.

### 6.3. Thời gian quan sát phải dựa trên cadence

Giả sử scrape_interval=30s, evaluation_interval=1m, alert for=5m. Quan sát canary phải đủ để:

- Có nhiều lần scrape cho target quan trọng.
- Các rule groups thực hiện nhiều evaluation cycles.
- Dữ liệu sau metric relabel xuất hiện với nhãn đúng.
- Có thời gian kiểm tra alert behavior bằng unit test và test route an toàn.
- Remote-write queue, nếu có, theo kịp sau thay đổi.

Không lấy **10 phút** làm ngưỡng mặc định cho mọi workload. Một job scrape mỗi 5 phút hoặc alert for=30m có mốc phát hiện khác; cần đánh giá **số cycles, độ trễ và khả năng quan sát**.

### 6.4. Chọn canary có tính đại diện

Một exporter expose 100 samples không phản ánh rủi ro ở exporter khác expose 50.000 samples với histogram buckets. Canary có thể cần:

- Một target ở mỗi service discovery role bị thay.
- Một target có cardinality hoặc scrape duration cao.
- Một rule group có dependency recording→alert.
- Target có auth/TLS khi thay config liên quan.
- Một nguồn liên quan remote write/HA nếu sửa external labels.

Ưu tiên thực hiện case rủi ro cao ở staging trước khi bật trong production.

### 6.5. Hai HA replicas chạy hai revision có rủi ro riêng

Khi A dùng R2, B còn R1:

- Alert labels severity/team khác nhau có thể ảnh hưởng Alertmanager grouping/dedup.
- Remote backend có thể nhận hai metric identities khác nhau nếu relabel/external labels thay đổi.
- Recording outputs có thể khác trên cùng service, ảnh hưởng query-time HA dedup.
- Replica restart có thể cần WAL replay và readiness trước khi cấp wave tiếp theo.

Không xem “còn một replica hoạt động” là đủ. Phải kiểm tra **mixed-revision state** được backend và alerting pipeline chấp nhận.

### 6.6. Canary alert changes an toàn

Không tạo production pages thử nghiệm không có phê duyệt. Có thể dùng staging Alertmanager, test receiver, hoặc synthetic canary alert qua routing path được kiểm soát. Không mute tất cả alert production để thử một thay đổi nhỏ vì có thể che sự cố khác.

### 6.7. GO, HOLD và NO-GO

~~~text
GO:
  revision R2 confirmed loaded
  expected targets active and critical scrapes healthy
  required SLO metrics still queryable
  rule evaluation and output healthy
  remote write, if affected, delivering correctly
  safe alert routing test passed

HOLD:
  missing evidence, short observation window,
  unknown revision or temporary datasource access problem

NO-GO:
  failed reload, unexpected missing target/metric,
  rule evaluation failure, wrong alert route,
  rejected samples or head-series explosion,
  remote queue growing without recovery
~~~

HOLD không đồng nghĩa PASS. Khi gặp NO-GO, dừng các waves còn lại, bảo toàn bằng chứng và chuyển rollback theo runbook.

### 6.8. Reload khác rolling restart

**Reload** áp YAML/rule files trong process đang chạy. **Rolling restart** thay process/pod, thường cần nếu đổi binary, startup flags, listeners hoặc settings chưa hỗ trợ runtime reload.

Với rolling restart, xác minh ít nhất một đường monitoring còn hoạt động, startup/WAL replay hoàn tất, readiness trả kết quả phù hợp, và target/rule coverage trên replica mới đạt trước khi restart replica còn lại.

## 7. Reload cấu hình và chứng minh revision đã được nạp

### 7.1. Các cơ chế reload chính thức

Prometheus hỗ trợ reload cấu hình và referenced rules bằng tín hiệu **SIGHUP**:

~~~bash
# Chỉ là ví dụ Linux lab, dùng process ID đã biết
kill -s SIGHUP <PID>
~~~

Hoặc HTTP POST **/-/reload** khi Prometheus đã bật **--web.enable-lifecycle**:

~~~bash
# Chỉ gọi khi có quyền trên Prometheus lab
curl -X POST 'http://127.0.0.1:9090/-/reload'
~~~

HTTP lifecycle **disabled by default**. Không mở endpoint công khai hoặc nhầm với /-/quit. Các dòng lệnh này chỉ để minh họa, **không được thực thi trên production trong tác vụ viết bài**.

### 7.2. Reload lỗi không áp dụng cấu hình mới

Tài liệu Prometheus nêu rằng nếu config mới không hợp lệ, thay đổi sẽ không được áp dụng. Nhưng không được suy Git R2 đã chạy chỉ vì:

- File đã được mount vào Pod.
- Công cụ deploy báo success.
- Một replica đã reload, các replicas khác chưa.
- HTTP call được gửi mà không xác minh response/metrics.
- Alertmanager còn kết nối và dashboards cũ vẫn có dữ liệu.

Cần check **reload state, timestamp, loaded config và runtime results** cho từng instance.

### 7.3. Self-metrics của lần reload gần nhất

~~~promql
prometheus_config_last_reload_successful
~~~

Gauge 1 cho biết lần reload config gần nhất thành công, 0 là thất bại. Không chứng minh revision R2 đã được nạp nếu không đối chiếu config.

~~~promql
prometheus_config_last_reload_success_timestamp_seconds
~~~

Gauge là thời điểm **lần reload thành công gần nhất**, không phải timestamp mọi attempt. Một lần reload thất bại có thể để timestamp của thành công trước đó, trong khi successful chuyển thành 0.

### 7.4. Bảng diễn giải phối hợp

| Successful | Timestamp | Kết luận |
|---|---|---|
| 1 | Mới tăng trong wave | Có reload thành công gần đây; vẫn cần so revision |
| 0 | Không tăng | Reload gần nhất thất bại; NO-GO |
| 1 | Từ hôm qua | Có một success cũ, không chứng minh R2 đã nạp |
| Metric rỗng | Không có evidence | Kiểm tra self-scrape/server/monitor độc lập |

### 7.5. API xem loaded config

~~~bash
curl -fsS 'http://prometheus-lab:9090/api/v1/status/config'
~~~

Theo Prometheus HTTP API, response chứa **data.yaml** — cấu hình đang nạp, không bảo toàn YAML comments. So trường thay đổi với **rendered artifact** R2 đã duyệt. Tránh đưa raw response vào công khai: nó có thể chứa nội bộ topology, labels và cấu hình nhạy cảm.

### 7.6. Flags và runtime info

~~~bash
curl -fsS 'http://prometheus-lab:9090/api/v1/status/flags'
curl -fsS 'http://prometheus-lab:9090/api/v1/status/runtimeinfo'
~~~

Flags API giúp chứng minh CLI settings mới đã được dùng sau restart. Runtimeinfo có thể có thông tin start/reload nhưng fields có thể đổi theo version; ưu tiên kiểm thêm logs/self-metrics.

### 7.7. Health và readiness có nghĩa hạn chế

~~~bash
curl -fsS 'http://prometheus-lab:9090/-/healthy'
curl -fsS 'http://prometheus-lab:9090/-/ready'
~~~

Theo Management API, healthy và ready đánh giá health/readiness để server phục vụ traffic/query. Một server READY **không chứng minh** targets discovery, metric completeness hay alerting pipeline đúng.

### 7.8. Auto-reload và sidecar reloaders

Bản Prometheus mới có các cờ **--config.auto-reload** và interval. Kubernetes deployments cũng có thể dùng config-reloader sidecar/Operator reconciliation. Trước rollout cần biết cơ chế nào chủ động reload, tránh để config của tất cả replicas tự đổi đồng loạt **trước khi canary gate**.

Một kế hoạch tốt chỉ rõ **ai/điều gì** kích hoạt reload, ở **instance nào**, sau khi **artifact revision nào** được mount, và ai có quyền dừng wave.

### 7.9. Rules cũng được nạp lại

Reload cấu hình Prometheus cũng nạp referenced rule files. Vì thế rule edits cần kiểm tra **/api/v1/rules**, Prometheus rule evaluation metrics và expected outputs sau reload. Một lần reload thành công không có nghĩa tất cả rule expressions sẽ nhận dữ liệu mong đợi.

### 7.10. Bảng ghi evidence per replica

~~~text
Prometheus instance:
Current Git/rendered revision:
Reload mechanism / attempt:
prometheus_config_last_reload_successful:
Successful reload timestamp:
Loaded config relevant fields:
Startup flags correct:
Health and readiness:
Active target count vs expected:
Rule group health/evaluation:
GO / HOLD / NO-GO:
~~~

Không đánh dấu cả cluster PASS khi một replica/shard vẫn chạy revision cũ.

## 8. Kiểm chứng runtime: Targets, Rules, PromQL và remote storage

### 8.1. Xác minh Targets API

~~~bash
curl -fsS 'http://prometheus-lab:9090/api/v1/targets?state=any'
~~~

Theo Prometheus HTTP API, activeTargets/droppedTargets thường cho **labels**, **discoveredLabels**, **scrapeUrl**, **health**, **lastError**, **lastScrape**, **lastScrapeDuration**. Cần so target inventory và labels trước/sau; không chỉ nhìn tổng màu xanh ở UI.

### 8.2. Đếm targets còn được quan sát

~~~promql
count by (job) (up)
~~~

~~~promql
sum by (job) (up)
~~~

~~~promql
up{job="checkout"} == 0
~~~

**count(up)** là observed targets, bao gồm up=0. **sum(up)** là số targets đang up=1 đối với tập có series hiện diện. Nếu target bị drop khỏi discovery, up series có thể **biến mất**, không cần tạo up=0. Vì vậy expected inventory là bắt buộc.

### 8.3. Xem duration và sample counts

~~~promql
scrape_duration_seconds{job="checkout"}
~~~

~~~promql
scrape_samples_scraped{job="checkout"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout"}
~~~

So baseline theo target, cùng time window và cùng tải. Giảm sample count do một filter có chủ đích chỉ được chấp nhận nếu **required metrics còn đủ**. Tăng duration gần timeout hoặc sample count vượt limit là NO-GO nếu gây suy giảm collect.

### 8.4. API Rules và Alerts

~~~bash
curl -fsS 'http://prometheus-lab:9090/api/v1/rules'
curl -fsS 'http://prometheus-lab:9090/api/v1/alerts'
~~~

Rules API giúp xác minh rule groups đã nạp, biểu thức/labels và trạng thái evaluation. Alerts API mô tả alerts đang active. Field names có thể đổi theo version; không lấy một response trống làm bằng chứng alert logic đúng nếu không có input đáng lẽ kích hoạt.

### 8.5. Theo dõi lỗi và missed evaluations

~~~promql
increase(
  prometheus_rule_evaluation_failures_total[10m]
)
~~~

~~~promql
increase(
  prometheus_rule_group_iterations_missed_total[10m]
)
~~~

Hai metrics trên là Prometheus self-metrics. Evaluation failure hoặc skipped iterations trong canary có thể cho thấy rule mới quá nặng, query thiếu dữ liệu hoặc lỗi execution. Đọc metrics trên đúng **Prometheus self-scrape target**, và hiểu nhãn rule group theo phiên bản.

### 8.6. Rule duration so với interval

~~~promql
prometheus_rule_group_duration_seconds
~~~

Metric này thường thuộc summary family với quantiles/sum/count, không nên coi là scalar gauge duy nhất. Kiểm tra output type/labels của server, rồi so distribution với group interval được nạp. Nếu evaluation quá lâu, groups có thể missed iterations và recording series có gaps.

### 8.7. Recording output và alert presence

~~~promql
job:http_requests_total:sum{job="checkout"}
~~~

Đây là output của rule ví dụ ở mục 4. Nếu query rỗng sau reload, kiểm tra input metric, rule name, labels, group evaluation và query time. **Rỗng khác với giá trị 0**; không tự thêm or vector(0) để dashboard trông đẹp khi mất dữ liệu.

### 8.8. API truy vấn final series labels

~~~bash
curl -fsSG 'http://prometheus-lab:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}'
~~~

API có thể hiển thị labelsets đang có; dùng để kiểm tra job/instance/cluster/replica/environment sau relabel. Nếu hai exporters khác nhau bị gộp cùng series identity, API chỉ còn một labelset; cần đối chiếu Targets và raw /metrics để phân biệt writers.

### 8.9. Kiểm tra Alertmanager và routing

Rule firing tại Prometheus chưa chứng minh Alertmanager nhận và phát thông báo. Nếu sửa **severity**, **team**, **owner**, **annotations** hay Alertmanager discovery, phải kiểm tra thông qua staging hoặc kênh test được phê duyệt. Kiểm tra grouping, inhibition, silences, receiver policy và khả năng delivery; không gửi test pages vào toàn bộ on-call vô chủ đích.

### 8.10. Remote write phải được hậu kiểm riêng

Với change về write_relabel, external_labels, remote endpoints hoặc queues:

- So sender pending/retried/dropped samples theo metric names đúng version.
- So receiver errors, HA dedup và freshness tại đúng tenant.
- Truy vấn một **required metric** ở long-term backend và local Prometheus.
- Xác minh labels cluster/replica không mất, không trùng giữa independent sources.

Local up=1 và local recording rule query PASS **không bảo đảm** remote backend đã lưu đầy đủ samples.

### 8.11. Cùng measurement, cùng điều kiện so sánh

~~~text
Before:
  revision R1, instance A, interval T0..T1, load/context
After:
  revision R2, instance A, interval T2..T3, load/context
Control:
  reference replica B / staging baseline when available
Expression:
  exact PromQL, labels, step, source datasource
~~~

Nếu traffic tăng gấp đôi trong rollout, số samples/metrics có thể thay đổi hợp lệ. Phải ghi workload level, autoscaling, deploy events và seasonality thay vì tuyên bố mọi sự khác biệt là regression.

### 8.12. HOLD khi không thể chứng minh trạng thái

Nếu dashboard trả **No data**, Prometheus API không truy cập được, hoặc thông tin version/revision chưa xác định, đó là **thiếu bằng chứng**, không phải PASS. Không thúc wave mới trong lúc chưa biết canary thật sự đã load config nào.

## 9. Bộ guardrails và phát hiện regression trong rollout

### 9.1. Guardrails theo nhóm

| Nhóm | Kiểm tra chính | Kết quả xấu cần dừng |
|---|---|---|
| Reload | last_reload_successful và loaded config | Failed hoặc revision sai |
| Target coverage | Expected vs active targets, up | Missing targets ngoài policy |
| Scrape quality | up, duration, sample count | Failed scrapes hoặc response bất thường |
| Data completeness | Required metrics/labels | Missing critical SLO series |
| TSDB capacity | Head series, CPU/memory | Cardinality spike/vượt budget |
| Rule manager | Evaluation failures, missed iterations | Failing/missed critical groups |
| Alerting | Firing/labels/route | Page sai, alert bị mất |
| Remote write | Queue/receiver/freshness | Backlog/rejection kéo dài |
| HA | Replica identity/dedup | Double-count hoặc collision |

### 9.2. Guardrail cho config reload

~~~promql
prometheus_config_last_reload_successful == 0
~~~

Cảnh báo kiểu này chỉ có ý nghĩa khi **Prometheus còn hoạt động và self-metrics được scrape**. Khi process chết hoàn toàn, rule bên trong nó không chạy; cần monitor độc lập.

### 9.3. Guardrail cho target failures

~~~promql
up{job="checkout"} == 0
~~~

Nếu job hoàn toàn biến mất, query có thể rỗng. Thêm:

~~~promql
absent(up{job="checkout"})
~~~

cho việc mất cả job, hoặc expected target count so với inventory. Không nhầm một target failed với một target đã bị drop.

### 9.4. Guardrail cho required data

~~~promql
absent(http_requests_total{job="checkout"})
~~~

Biểu thức này chỉ phát hiện toàn bộ selector không có series. Nếu một trong ba expected instances mất, vẫn có thể không phát hiện. Với metrics bắt buộc theo instance, dùng inventory-aware checks.

### 9.5. Guardrail rule failures

~~~promql
increase(prometheus_rule_evaluation_failures_total[5m]) > 0
~~~

Phù hợp để cảnh báo lỗi rule manager, nhưng **không** thay thế test output. Một rule evaluate thành công nhưng expression trả empty vector có thể vẫn là regression.

### 9.6. Guardrail missed iterations

~~~promql
increase(prometheus_rule_group_iterations_missed_total[5m]) > 0
~~~

Nếu rule group mất evaluation cycles khi query quá tốn tài nguyên, một recording rule có thể có gaps dù không có syntax errors. Kiểm tra query cost, series cardinality, group interval và CPU trước khi tăng limits.

### 9.7. Guardrail về TSDB series growth

~~~promql
prometheus_tsdb_head_series
~~~

Có thể so trước/sau trong cùng một Prometheus instance, ví dụ một canary tăng từ 500.000 lên 850.000 head series sau khi thêm dynamic labels. Tăng 70% không mặc định sai cho mọi change, nhưng là dấu hiệu cần giải thích với budget. Đừng suy toàn bộ storage bytes chỉ từ series count; phải xem sample rate/histogram/retention.

### 9.8. Guardrail scrape latency

~~~promql
max_over_time(
  scrape_duration_seconds{job="checkout"}[10m]
)
~~~

Giá trị lớn nhất trong 10 phút giúp phát hiện outlier. Muốn so với timeout, có thể dùng **scrape_timeout_seconds** nếu extra_scrape_metrics đã bật trên version/job tương ứng; nếu không, lấy timeout từ loaded config và thiết kế ngưỡng đúng.

### 9.9. Guardrail cho quy tắc alert nhạy cảm

Thay alert expr/for phải test:

- Healthy state không firing.
- Condition true lần đầu không firing sớm nếu for>0.
- Đúng thời điểm boundary có firing.
- Condition false/labelset absence có resolution theo semantics.
- Annotations và severity/team đúng on-call contract.
- Thay rule không tạo duplicate alert identities.

Không dùng only production alerts count vì một giờ yên bình có thể không có input condition true; unit test synthetic và staging route là cần thiết.

### 9.10. Invariants cấp độ toàn hệ thống

Ngoài metric-specific gates, đặt quy tắc:

~~~text
No shard has unknown revision
No critical job has unexpected target loss
No SLO input metric silently disappears
No unexpected new alert routing path
No unexplained HA duplicate stream
No sustained remote write backpressure
No canary without independent monitor/rollback
~~~

Nếu một điều kiện khó đo tự động, ghi người chịu trách nhiệm **manual acceptance**, evidence và thời hạn, không bỏ qua hoàn toàn.

### 9.11. Không trang trí số liệu bằng or vector(0) tùy tiện

Trong PromQL, kết quả **empty vector** khác một sample giá trị 0. Nếu metric critical bị mất, dùng or vector(0) có thể khiến dashboard hiển thị 0 và che lỗi. Thiết kế cảnh báo **absence** tách biệt, nhất là khi áp config mới có thể đổi metric names/labels.

### 9.12. Ghi thời gian phát hiện và chốt quyết định

~~~text
Wave start UTC:
Earliest expected scrape after change:
Rule evaluation cadence:
Last successful reload:
Available query window:
Guardrail breach first seen:
Decision time:
GO / HOLD / NO-GO + owner:
~~~

Sau khi một wave PASS, ghi lại evidence **trước khi** mở wave tiếp theo. Nếu không lưu, sau incident rất khó biết lỗi xuất hiện ở cohort nào.

## 10. CI/CD gate cho config và rule changes

### 10.1. Quy trình CI theo thứ tự hợp lý

~~~mermaid
flowchart LR
  Git["Git PR"] --> Render["Render / schema validation"]
  Render --> Check["promtool check config and rules"]
  Check --> Test["promtool test rules"]
  Test --> Review["Owner/security/on-call review"]
  Review --> Stage["Staging integration"]
  Stage --> Approve["Approve canary release"]
~~~

Không bỏ qua unit tests vì check config xanh. Không chạy deploy từ một source file chưa được render thành artifact cuối cùng.

### 10.2. Sơ đồ thư mục lab minh họa

~~~text
monitoring-change/
  prometheus.yml
  rules/
    checkout_rules.yml
    infrastructure_alerts.yml
  tests/
    checkout_test.yml
    infrastructure_test.yml
~~~

Đây là cấu trúc minh họa cho người học, không phải cấu trúc repository đang được chỉnh sửa trong tác vụ viết bài. Các command tiếp theo chỉ hoạt động khi người học tạo đúng các files trên trong môi trường của họ.

### 10.3. Ví dụ pipeline shell tối thiểu

~~~bash
#!/usr/bin/env bash
set -euo pipefail

promtool --version

# Full configuration/ref checks; do not rely solely on --syntax-only
promtool check config --lint=duplicate-rules --lint-fatal prometheus.yml

# Rule file syntax and lint
promtool check rules --lint=duplicate-rules --lint-fatal \
  rules/checkout_rules.yml rules/infrastructure_alerts.yml

# Deterministic behavior tests
promtool test rules tests/checkout_test.yml
promtool test rules tests/infrastructure_test.yml
~~~

**Bash** ở đây là ví dụ cho CI runner Linux đã cài promtool. Nó không được chạy lên production. Nếu dùng PowerShell/Windows runner phải điều chỉnh shell syntax.

### 10.4. Nếu muốn thu báo cáo JUnit

Theo tài liệu promtool hiện hành, lệnh cha **test** hỗ trợ cờ **--junit**:

~~~bash
promtool test --junit=promtool-results.xml rules tests/checkout_test.yml
~~~

XML là artifact được tạo **khi lệnh chạy thực sự**, không phải file được tạo trong bài Markdown. Cần kiểm tra CLI flags theo promtool version vì option có thể thay đổi.

### 10.5. Kiểm soát exit code và “lint-warning PASS”

Một validation job đạt khi:

- Bất kỳ syntax/rule test failure nào trả nonzero và chặn merge.
- Lint policies đáng kể có **--lint-fatal** và owner phê duyệt.
- Không bỏ qua tests fail bằng shell fallback kiểu **|| true**.
- Không tự sửa expected labels/values cho giống actual khi chưa review.
- CI log có command, version, commit và test group names.

Một lint warning có thể không chặn build nếu không bật lint-fatal; cần hiểu chính sách, không gọi “lint sạch” khi đã có warnings.

### 10.6. Rule test coverage nên gắn với loại change

| Thay đổi | Unit tests ưu tiên |
|---|---|
| Alert expr/threshold | Dưới/bằng/trên ngưỡng |
| Alert for | First true, before boundary, at boundary, recovery |
| Alert severity/team | Full exp_labels và annotations |
| Recording expr | Exact output labels/value + empty case |
| Recording rate | Counter reset và range đủ samples |
| Alert dùng recording metric | Group evaluation order/dependency |
| Rename labels/metrics | Compatibility of selectors và expected outputs |
| Classic/native histogram migration | Sample type và function expectations |

Một alert có **for:3m** không được coi đã kiểm thử chỉ vì một test ở 30 phút có firing; cần test ngay trước và ngay khi đủ for.

### 10.7. CI còn cần ràng buộc invariants ngoài promtool

**promtool test rules** không mô phỏng Kubernetes discovery hoặc real exporter scrape. Với config PR, nên dùng các bước bổ sung thích hợp:

- Render Helm/Operator manifests và validate CRDs bằng tooling phù hợp.
- Kiểm tra metadata labels/namespace selectors hợp lệ.
- Đối chiếu expected target coverage và các relabel transformations với fixtures.
- Xác định required metrics không bị metric relabel filtering.
- Kiểm tra các thay đổi external_labels/write_relabel đến backend HA.
- Ước lượng thêm samples/sec và TSDB head series budget.

Không có một lệnh promtool chung thay toàn bộ các checks nói trên.

### 10.8. Kiểm thử trước và sau nâng cấp Prometheus

Pin **promtool version** tương thích runtime. Khi chuẩn bị upgrade, chạy suite trên binary mới, đồng thời so PromQL features, native histogram behavior, YAML schema và flags sẽ được dùng. Một PASS trên tool cũ không bảo đảm một field mới được server mới hiểu đúng theo cách tác giả nghĩ, và ngược lại.

### 10.9. Không cho CI vô tình thay production

CI ở giai đoạn PR nên:

- Chỉ đọc source/fixtures trong workspace build.
- Không có production write credentials nếu không cần.
- Không gọi SIGHUP hoặc POST /-/reload trong validation phase.
- Không tự chạy admin TSDB APIs.
- Không để secret configs xuất hiện trong diff/artifact public.
- Không dùng production remote-write endpoint làm nơi thử gửi synthetic bad samples.

Chuyển sang deployment cần approval và một bước riêng có quyền hạn được kiểm soát.

### 10.10. Audit trail của release

~~~text
Repository commit:
Rendered config checksum:
Rules bundle checksum:
Promtool version:
Check config output:
Check rules output:
Unit tests and cases:
Approvals:
Target environment and change ticket:
Canary rollout start UTC:
Canary GO/HOLD/NO-GO:
Remaining waves completion:
Post-deploy verification links:
Rollback artifact and contingency:
~~~

Checksum là một gợi ý để chứng minh artifact identity; loaded config API có thể không giữ comments/format giống source, nên khi so phải hiểu khác biệt rendering chứ không lấy byte-to-byte raw YAML làm invariant duy nhất.

## 11. Rollback theo đúng loại thay đổi

### 11.1. Quy tắc chung

Rollback phải được chuẩn bị **trước** khi deploy, không phải quyết định vội sau khi canary thiếu metrics. Cần một bản **known-good config/rules**, quyền triển khai, đường reload/restart, nguồn quan sát độc lập và tiêu chí xác nhận phục hồi.

~~~text
Rollback ID:
Known-good revision R1:
Current revision R2:
Affected instances/waves:
Trigger/decision maker:
Steps and ownership:
Evidence before/after:
Residual data gaps:
Dependencies to notify:
~~~

### 11.2. Rollback config YAML/rule file

Trên hệ thống có quyền:

1. Dừng các waves chưa triển khai.
2. Chọn known-good rendered artifact R1, không dùng file chưa được kiểm tra.
3. Validate **promtool check config/check rules**, và rule tests phù hợp.
4. Đưa artifact về đúng instance theo cơ chế GitOps/controller.
5. Trigger reload theo quy trình phê duyệt.
6. Kiểm **last reload successful/timestamp**, loaded config và targets/rules.
7. Giữ canary monitoring tới khi các metrics chính ổn định.

Nếu reload R2 lỗi và Prometheus còn nạp R1, tránh reload lại mù quáng; xác nhận state rồi xử lý đúng artifact.

### 11.3. Rollback cần restart

Khi thay command-line flags, binary, container image hoặc storage settings không reload được:

- Chọn image/flags known-good.
- Giữ volume/TSDB compatibility và retention concerns.
- Restart từng replica theo HA plan.
- Chờ startup/WAL replay và readiness.
- Xác minh loaded flags/config, rules, targets.
- Chỉ chuyển replica kế tiếp khi xác nhận không mất monitoring coverage.

Không rollback Prometheus binary giữa hai định dạng TSDB incompatible mà không có phương án do version-specific docs xác nhận.

### 11.4. Rollback nhãn và relabel có thể để lại lịch sử

Một change sửa **instance** hoặc đổi metric name làm TSDB có **series identity mới** sau cutover. Hoàn nguyên config tạo thêm thay đổi identity về dạng cũ. Dữ liệu đã ingested dưới nhãn mới không tự bị đổi tên; dữ liệu bị drop cũng không tự được backfill.

Hậu kiểm các dashboard/rules dùng query range xuyên mốc đổi nhãn. Ghi mốc cutover và xem các recording rules có bị **double-count series cũ/mới** trong range windows hay không.

### 11.5. Khi alert rule mới làm page sai

Tình huống alert severity/for sai:

1. Đảm bảo an toàn on-call trước: phối hợp owner/incident commander để định tuyến đúng thông báo.
2. Đánh giá risk nếu tắt alert gây blind spot; tránh blanket silence không có phạm vi.
3. Rollback rule hay chỉnh sửa theo change được phê duyệt.
4. Check unit test boundary/labels/annotations.
5. Reload và verify Rules API/trạng thái alert.
6. Kiểm tra Alertmanager notification delivery sau rollback.

Không giả định alerts đang firing sẽ resolve ngay khi một lần reload, vì **for**, **keep_firing_for**, rule state và Alertmanager grouping/silences có semantics thời gian riêng.

### 11.6. Khi metric relabel drop dữ liệu

Rollback filter giúp **scrapes tương lai** lưu lại required metrics. Mẫu đã bỏ trong khoảng R2 vẫn thiếu; nếu có source lưu lịch sử và môi trường hỗ trợ, backfill/replay cần thiết kế/approval riêng. Không gửi raw data cũ thẳng vào TSDB production khi chưa kiểm tra duplicate/out-of-order/bounds.

### 11.7. Khi canary làm tăng cardinality

Thay vì chỉ tăng TSDB memory limit, kiểm tra labels mới có unbounded values, sample/series budgets và source instrumentation. Rollback nhãn gây nở series có thể làm head series bắt đầu giảm theo staleness/GC/retention behavior, **không** nhất thiết giảm tức khắc ngay tại thời điểm reload.

Đo nhiều cycles sau rollback và kiểm tra memory/disk trước khi cho phép wave tiếp theo.

### 11.8. Khi remote write mất dữ liệu

Không giả định local rollback đồng thời rollback receiver. Nếu backend bị HA collision hoặc write relabel làm mất nhãn, phải kiểm tra sender queue/receiver state. Xác minh backlog drain và query ở đúng tenant. Thay đổi ngược label mapping khi queue còn pending có thể tạo các series thuộc nhiều labelsets; kế hoạch cần ghi rõ thứ tự.

### 11.9. Không rollback mù quáng về cấu hình gây lỗi cũ

Nếu R1 có lỗ hổng bảo mật hoặc identity collision và R2 thất bại vì một lý do khác, “git revert về R1” chưa chắc là phương án an toàn. Có thể cần một **R1-hotfix** được duyệt để giữ tính đúng metrics/security. Rollback luôn là đưa về **known-good behavior**, không phải bắt buộc đưa về đúng byte artifact cũ.

### 11.10. Nghiệm thu rollback

~~~text
All affected instances loaded safe revision:
Target inventory and health restored:
Required business metrics present:
Recording outputs and alerts correct:
No unexpected notification routing:
TSDB/cardinality and queue trends acceptable:
Data gaps and cutover timestamps documented:
Incident/change owner confirmed:
Decision: RESOLVED / DEGRADED / MONITORING:
~~~

Không đóng incident chỉ vì command rollback trả exit 0. Quy trình chứng minh trạng thái phục hồi có cấu trúc như promotion gate.

## 12. Runbook khi một wave triển khai không đạt

### 12.1. Phân loại triệu chứng

| Triệu chứng | Nhánh điều tra ưu tiên | Đừng vội kết luận |
|---|---|---|
| Reload successful=0 | Syntax, referenced files, permissions, version | R2 đang active |
| Reload successful=1 nhưng không thấy change | Loaded config, wrong pod, auto-reload timing | Git R2 đã nạp |
| Targets giảm sau target relabel | Regex, SD selectors, Kubernetes role | Exporter hỏng |
| up=1 nhưng HTTP metrics mất | Metric relabel, metric name/labels | Service không có traffic |
| Scrape duration và samples tăng | Cardinality, payload, exporter cost | Chỉ cần tăng timeout |
| Recording output rỗng | Rule loading, input absent, PromQL labels | Đúng giá trị phải là 0 |
| Alert firing sớm | for, expr, evaluation interval | Alertmanager sai |
| Alert không thông báo | Rule firing, routing, silences | PromQL chắc chắn sai |
| TSDB head series tăng mạnh | Dynamic labels, duplicated targets | Mọi tăng đều là lỗi |
| Local data tốt, remote backend thiếu | Queue, receiver, write relabel, HA | Scrape chắc lỗi |
| A đã nạp R2, B vẫn R1 | Revision skew, reloader/controller | Cluster đã deploy xong |

### 12.2. Bước 1 — dừng rollout và ghi bằng chứng

Dừng promotion tới waves tiếp theo, ghi change ID, UTC timestamp, Prometheus instance, commit/config revision, error class và chủ sở hữu. Giữ một replica hoặc reference group R1 nếu có thể để so sánh, không thực hiện một rollback diện rộng mù quáng khi chỉ canary có lỗi.

### 12.3. Bước 2 — kiểm version và loaded artifact

- CI chạy promtool phiên bản nào?
- Server bị lỗi chạy Prometheus phiên bản nào?
- Rendered file và mount paths thực tế là gì?
- Loaded config API phản ánh R1 hay R2?
- Startup flags và controller/sidecar reload status đã đồng bộ?

Một YAML hợp lệ trên tool mới có thể chứa field không được binary cũ hỗ trợ.

### 12.4. Bước 3 — đọc reload state

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
prometheus_config_last_reload_success_timestamp_seconds
~~~

Nếu successful=0, không giả định thay đổi đã áp dụng. Nếu successful=1 nhưng timestamp còn cũ, query config API để xác minh R2 có hiện hữu; có thể lệnh reload đã gửi sai instance.

### 12.5. Bước 4 — phân biệt target loss với failed scrape

~~~promql
up{job="checkout"} == 0
~~~

chỉ tìm targets hiện diện với up=0. Target bị drop khỏi discovery có thể không còn up series. Đối chiếu expected inventory và Targets API, đồng thời có:

~~~promql
absent(up{job="checkout"})
~~~

để phát hiện cả job biến mất. Với mất một trong nhiều instances, dùng expected set/count thay vì absent toàn job.

### 12.6. Bước 5 — kiểm dữ liệu SLI bắt buộc

~~~promql
http_requests_total{job="checkout"}
~~~

~~~promql
http_request_duration_seconds_count{job="checkout"}
~~~

Nếu up vẫn 1 nhưng metric bị drop, xem **metric_relabel_configs** và raw /metrics. Nếu chỉ một instance/route bị thiếu, cần so đúng expected dimensions chứ không xem một series cùng tên còn tồn tại là PASS.

### 12.7. Bước 6 — tìm quá tải mới

So before/after: scrape duration, samples post relabel, TSDB head series, process CPU/RAM, rule group duration và remote write queue. Nếu high-cardinality exporter gây spike, sửa labels/source instrumentation theo budget thay vì chỉ nâng quotas.

### 12.8. Bước 7 — xác minh rules được nạp

~~~bash
curl -fsS 'http://prometheus-lab:9090/api/v1/rules'
~~~

Nếu rule missing, xem rule_files, mounted rules, controller selector, reload status. Nếu rule present nhưng output rỗng, kiểm input samples và labels, errors/missed evaluations.

### 12.9. Bước 8 — tách Prometheus alerts và Alertmanager delivery

Một alert có thể firing trong Prometheus nhưng không thông báo vì routing labels, inhibition, silences, Alertmanager network hoặc receiver errors. Xem Rules/Alerts APIs và test receiver có quyền; không mute toàn bộ production Alertmanager để thử một rule.

### 12.10. Bước 9 — kiểm tra remote backend khi cần

Nếu local data đúng nhưng Grafana/backend thiếu, xem remote write sender/receiver/tenant, labels cluster/replica và HA dedup. Không quy mọi missing data về scrape failure khi local exporter vẫn up.

### 12.11. Bước 10 — quyết định minh bạch

- **GO:** mọi guardrail liên quan PASS trên đủ observation cycles.
- **HOLD:** thiếu evidence, chưa đủ window hoặc API tạm unavailable.
- **NO-GO/ROLLBACK:** thiếu required metrics/targets, rule failure nghiêm trọng, wrong paging route, remote ingestion lỗi hoặc cardinality vượt budget.

Owner ghi decision và thời điểm UTC để người tiếp theo không tự hiểu HOLD là GO.

### 12.12. Bước 11 — kiểm lại sau sửa/rollback

~~~text
Correct revision loaded per affected instance:
Expected targets active and scraping:
Required business metrics with correct labels:
Rule group health and recorded output:
Alert routing and delivery appropriate:
TSDB resource usage within budget:
Remote backlog/receiver status if relevant:
Known historical data gaps documented:
~~~

### 12.13. Bước 12 — viết post-incident conclusion

~~~text
Problem and first bad timestamp:
Affected waves, replicas and metrics:
Change revision and config diff:
Root cause at exact layer:
Before/after evidence:
Action and rollback/fix:
Residual data/alert gaps:
New automated regression guard:
Owner, follow-up due date:
~~~

Một kết luận “tăng timeout” không đủ nếu root cause là exporter cardinality tăng hoặc bị drop metrics sau relabel.

### 12.14. Không dùng APIs phá hủy làm biện pháp chữa nhanh

Xóa TSDB/WAL, delete_series, clean_tombstones hoặc sửa blocks không giải quyết cấu hình vẫn đang drop metrics/targets. Mọi thao tác ảnh hưởng dữ liệu phải được xử lý bằng quy trình riêng, không coi là một bước rollback config thông thường.

## 13. Case study: cùng một quy trình, nhiều lớp lỗi khác nhau

### 13.1. Case A — target relabel làm mất namespace

**Bối cảnh:** một job Kubernetes scrape các targets ở namespaces **payments** và **observability**, tổng expected=120.

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: 'payments|observability'
    action: keep
~~~

Một thay đổi rút regex chỉ còn **payments**, với suy nghĩ observability đã được một job khác thu thập. Promtool check config PASS vì cú pháp hợp lệ.

Sau canary:

~~~text
Expected target coverage: 120
Observed target count: 88
up==0 returned: almost none
Dropped/disappeared target count: 32
~~~

**Nguyên nhân:** 32 targets bị loại từ **target discovery/relabel**, nên không nhất thiết xuất hiện up=0. **Sửa:** NO-GO, đối chiếu target owner/inventory, khôi phục regex hoặc xác minh một job khác thực sự chịu trách nhiệm các targets đó.

**Gate cứu được sự cố:** expected inventory + Targets API; riêng dashboard up của 88 targets còn lại có thể đều xanh.

### 13.2. Case B — metric relabel loại latency histogram

**Bối cảnh:** job checkout có HTTP Counter và classic latency histogram phục vụ SLO alerts.

Một thay đổi nhằm giảm samples:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'http_requests_total|process_.*'
    action: keep
~~~

Cú pháp hợp lệ, up=1, scrape duration bình thường. Nhưng **http_request_duration_seconds_bucket**, **_count**, **_sum** không match và bị bỏ.

~~~text
Before filter: 2.000 samples/scrape
After filter: 1.100 samples/scrape
HTTP latency recording metric: empty
up: 1
~~~

**Gate:** required metrics queries và downstream recording rules. **Sửa:** khôi phục metrics cần thiết hoặc migration đồng bộ instrument/rules có test. Giảm sample count không được coi là thành công nếu mất observability của SLO.

### 13.3. Case C — alert for đổi, lệnh check rules vẫn PASS

Alert **CheckoutTargetDown** trước đó có **for:5m**, nhưng một commit đổi thành **for:30s** để giảm detection latency. PromQL vẫn hợp lệ, nhưng có thể page vì một scrape failure ngắn tùy interval/cadence.

Cần kiểm thử:

- Healthy không firing.
- First failed scrape chưa đủ for.
- Tại boundary firing đúng.
- Recovery không giữ firing ngoài expected.
- Severity/team annotations và routing không đổi ngoài chủ đích.

**Lưu ý:** đổi for thành 30s không bảo đảm phát hiện outage sau 30s kể từ lúc network hỏng nếu scrape_interval=60s và evaluation_interval=1m. Phải tính thêm scheduling.

### 13.4. Case D — promtool mới, server cũ

CI dùng promtool phiên bản hỗ trợ một field mới; canary Prometheus instance còn chạy binary cũ.

~~~text
CI check config: PASS
Canary reload successful: 0
Last successful reload timestamp: previous release
Loaded configuration: R1
Target graph: looks normal
~~~

Một dashboard khỏe **chỉ cho biết R1 có thể vẫn hoạt động**, không chứng minh R2 đã deploy. **Sửa:** pin version parity, inspect logs/loaded config, lên kế hoạch nâng binary riêng nếu cần. Không chuyển wave vì “mọi target vẫn UP”.

### 13.5. Case E — HA external labels thay không đồng bộ

Hai Prometheus HA replicas cùng scrape exporter; A đổi replica label, B chưa đổi hoặc **write_relabel_configs** drop replica. Remote backend có thể thấy streams trùng identity hoặc hai bản riêng bị double-count.

Local Prometheus vẫn có up=1 và rules evaluate khỏe. **Gate bắt buộc** là remote-write receiver, sender queue, backend HA dedup và query results theo đúng tenant.

**Sửa:** distinct replica identities, cluster label contract và dedup configuration theo backend. Không xóa replica label cho “đơn giản” nếu backend không có cơ chế ingest-time HA tracker riêng.

### 13.6. Case F — cardinality phình sau instrumentation

Exporter chuyển nhãn route từ **/orders/{id}** đã normalize sang raw paths **/orders/123456**, tạo rất nhiều label values khác nhau.

~~~text
Before: 500.000 TSDB head series
After 10 minutes: 850.000 head series
New scrape duration and query time: growing
Config/rule syntax: PASS
~~~

Dù head series tăng không tự chứng minh lỗi trong mọi trường hợp, đây là dấu hiệu **có khả năng vượt budget** cần tra labels mới. **Sửa:** rollback instrumentation/change label schema; không chỉ tăng memory/scrape limits khi nguồn gốc là nhãn không giới hạn.

### 13.7. Case G — revision đã mount nhưng chưa reload

Kubernetes Secret/ConfigMap volume đã chứa rendered revision mới, pipeline báo deploy successful, nhưng config reloader sidecar chưa gửi SIGHUP/HTTP reload tới process đúng.

~~~text
File on disk: R2
prometheus_config_last_reload_successful: 1
last_success_timestamp: from yesterday
/api/v1/status/config: still R1
~~~

**Kết luận:** self-metric successful=1 chỉ chứng minh lần reload trước thành công. **Sửa:** điều tra reloader/auto reload, trigger cơ chế được duyệt và xác minh loaded config trước khi GO.

### 13.8. Ma trận case studies

| Case | Offline config check | Unit rule test | Runtime gate bắt buộc |
|---|---|---|---|
| A target keep regex | PASS | Có thể test SD fixtures riêng | Expected target count/SD |
| B metric keep filter | PASS | Có thể test required downstream rules | Metric completeness |
| C for duration | PASS | **Rất cần** boundary test | Safe firing/routing |
| D binary/schema mismatch | Tool khác version | Không giải quyết compatibility | Reload state/loaded revision |
| E HA external labels | PASS | Label contract test một phần | Backend receiver/dedup |
| F dynamic cardinality | PASS | Static fixtures một phần | TSDB series, scrape latency |
| G config chưa nạp | PASS | PASS trên source rules | Loaded config và reload timestamp |

### 13.9. Nhận xét quan trọng

**Không có một lệnh duy nhất** chứng minh rollout an toàn. Một nhóm có thể chỉ đổi rules và cần unit tests rất sâu; nhóm khác đổi target discovery và cần inventory; nhóm khác sửa HA remote write và cần test receiver. Đúng quy trình là chọn **gates theo lớp bị ảnh hưởng**, nhưng luôn giữ validation, canary, loaded revision check và khả năng rollback.


## 14. Lab: kiểm chứng thay đổi bằng dữ liệu và thời điểm xác định

### 14.1. Điều kiện lab

Dữ liệu trong lab là **giả định**, có thể tính tay. Không chạy reload hay gửi alert thử trên production khi chưa được cấp quyền. Muốn thử promtool, học viên phải tạo các tệp **checkout_rules.yml** và **checkout_test.yml** theo mục 4 rồi chạy bằng đúng phiên bản.

~~~text
HA instances: prometheus-a / prometheus-b
Known-good revision: R1
Candidate revision: R2
Job checkout: 3 expected static targets
Scrape interval: 30s
Rule evaluation interval: 1m
CheckoutTargetDown: for=3m
Canary instance: prometheus-a before prometheus-b
Required metrics: http_requests_total, HTTP latency histogram
~~~

### 14.2. Bài 1 — Reload hay restart?

**Đề:** Một PR chỉ sửa **metric_relabel_configs**. Nên dùng reload hay restart?

**Đáp án:** Thông thường có thể reload YAML. Nhưng phải check loaded config, required metrics và runtime outcomes; reload success không tự bảo đảm SLO telemetry đúng.

### 14.3. Bài 2 — Thay startup flag

**Đề:** Thay startup flag, gửi SIGHUP nhưng status/flags không đổi.

**Đáp án:** Xác định option đó có hỗ trợ reload hay cần **rolling restart**. Không coi SIGHUP là cơ chế thay mọi flags.

### 14.4. Bài 3 — Check config PASS

**Đề:** **promtool check config** PASS. Đã chứng minh Kubernetes discovery tìm đủ targets chưa?

**Đáp án:** Chưa. Cần kiểm tra SD/relabel ở môi trường có credentials và đối chiếu **Targets API với expected inventory**.

### 14.5. Bài 4 — Syntax-only

**Đề:** Referenced rule file chưa có, nhưng check config --syntax-only PASS.

**Đáp án:** --syntax-only không validate referenced files. Release gate phải chạy full check, kiểm file mounts và Rules API sau deploy.

### 14.6. Bài 5 — Lint warning

**Đề:** Có lint warning, exit code vẫn 0; CI ghi “lint clean”.

**Đáp án:** Sai. Phải lưu warning, xác định policy và dùng **--lint-fatal** nếu warning phải chặn merge/deploy.

### 14.7. Bài 6 — Mở rộng input series

**Đề:** values='1 0x4 1x4', interval 1m có bao nhiêu samples?

**Đáp án:** 11 samples: t0=1; t1..5=0; t6..10=1. x4 nghĩa bốn lần lặp **sau sample đầu**, không phải bốn samples tất cả.

### 14.8. Bài 7 — Alert for boundary

**Đề:** up=0 từ t1m tới t5m, for=3m, evaluate mỗi phút. Khi nào firing?

**Đáp án:** **t4m**; pending từ t1m, chưa firing ở t3m, và resolve ở t6m khi up=1 (nếu không có keep_firing_for).

### 14.9. Bài 8 — Recording sum tại t3m

**Đề:** Counter A tăng 120/phút, Counter B tăng 60/phút, cùng bắt đầu bằng 0. Tổng tại t3m?

**Đáp án:** 360+180=**540**. Nếu rule dùng sum by(job), output labelset giữ job, không còn instance.

### 14.10. Bài 9 — Recording sum tại t6m

**Đề:** Hai Counters bài 8 có tổng ở t6m bao nhiêu?

**Đáp án:** 720+360=**1080**. Nếu rule đổi thành sum by(job,instance), unit test một output series phải FAIL do labels thay đổi.

### 14.11. Bài 10 — Observed khác expected

**Đề:** Có ba targets kỳ vọng, chỉ còn hai up series và cả hai up=1. Tỷ lệ healthy quan sát là bao nhiêu?

**Đáp án:** **100% trên observed (2/2)**, nhưng coverage chỉ **66,7% (2/3)**. NO-GO nếu mất target thứ ba không được phê duyệt.

### 14.12. Bài 11 — Target relabel drop

**Đề:** Active targets từ 120 xuống 88 sau đổi keep regex, nhưng up==0 gần như rỗng.

**Đáp án:** 32 targets có thể đã bị drop trước scrape, nên không tạo up=0. Dùng Service Discovery/Targets và expected inventory.

### 14.13. Bài 12 — Metric filtering ratio

**Đề:** Scraped samples=2000, post metric relabel=1100. Tỷ lệ mẫu bị lọc?

**Đáp án:** (2000−1100)/2000=**45%**. Cần xem required metric names và labels trước GO.

### 14.14. Bài 13 — Scrape UP nhưng SLO mất

**Đề:** up=1, nhưng HTTP latency histogram trở thành empty sau metric_relabel_configs mới.

**Đáp án:** NO-GO nếu histogram phục vụ SLO. Kiểm raw /metrics, keep/drop regex, post relabel count và recording rule inputs.

### 14.15. Bài 14 — Reload failed

**Đề:** File trên disk là R2, successful=0, dashboards vẫn bình thường.

**Đáp án:** R2 có thể **chưa được nạp**; server vẫn chạy R1. Dừng waves, đọc logs/version và status/config.

### 14.16. Bài 15 — Successful=1 nhưng timestamp cũ

**Đề:** successful=1, last success timestamp hôm qua, status/config vẫn là R1.

**Đáp án:** Chưa có bằng chứng R2 active. Quyết định **HOLD**, điều tra controller/reloader, và chỉ GO sau khi verify loaded revision.

### 14.17. Bài 16 — Readiness 200

**Đề:** /-/ready trả 200 sau khi restart Prometheus A. Có thể restart B ngay không?

**Đáp án:** Chưa đủ. Readiness nói server sẵn sàng phục vụ query, không chứng minh targets, metric SLO, rules, HA/remote backend đều ổn.

### 14.18. Bài 17 — Observation window quá ngắn

**Đề:** Scrape interval=5m, chỉ quan sát canary 1 phút mà không thấy lỗi.

**Đáp án:** **HOLD**, vì chưa đủ scrapes mới. Chọn thời lượng theo số cycles và detection horizon, không theo một con số cứng.

### 14.19. Bài 18 — Alert for dài hơn canary window

**Đề:** Alert for=30m, canary quan sát 10m và chưa có unit test boundary.

**Đáp án:** Chưa thể chứng minh alert firing đúng ở phút 30; phải có deterministic rule test và runtime monitoring phù hợp.

### 14.20. Bài 19 — Tăng head series

**Đề:** TSDB head series tăng từ 500.000 đến 850.000. Tăng bao nhiêu?

**Đáp án:** (850.000−500.000)/500.000=**70%**. Phải tìm labels/target growth và so với ngân sách; không GO nếu vượt guardrail chưa giải thích.

### 14.21. Bài 20 — Ước tính tải ingest

**Đề:** 100 targets, 2000 post relabel samples/scrape, interval=20s.

**Đáp án:** 100×2000/20=**10.000 samples/s** trong mô hình mọi scrape thành công. Không đồng nghĩa requests/s của ứng dụng hay bytes TSDB.

### 14.22. Bài 21 — Tăng scrape interval

**Đề:** Đổi từ 15s lên 60s; samples mỗi scrape không đổi. Volume/day thế nào?

**Đáp án:** Giảm lý tưởng **4 lần**, nhưng độ phân giải, độ trễ phát hiện, số samples trong rate window và alert cadence có thể thay đổi; cần kiểm chứng thêm.

### 14.23. Bài 22 — Missed evaluations

**Đề:** increase(prometheus_rule_group_iterations_missed_total[10m]) tăng sau deploy.

**Đáp án:** Rule group đã bỏ lỡ evaluation cycles; điều tra duration/query cardinality/CPU và ảnh hưởng recording/alert outputs, có thể NO-GO.

### 14.24. Bài 23 — Rule không báo error nhưng output empty

**Đề:** Evaluation failure counter bằng 0 nhưng recording metric bắt buộc không còn series.

**Đáp án:** Expression vẫn có thể evaluate hợp lệ với kết quả empty do missing inputs/labels. Kiểm exact output, required metric contract và loaded rules.

### 14.25. Bài 24 — Severity thay đổi

**Đề:** Severity warning thành critical nhưng tests chỉ kiểm PromQL expr.

**Đáp án:** Bổ sung expected labels/annotations và xác minh Alertmanager routing trong safe staging/canary receiver.

### 14.26. Bài 25 — Mixed HA revisions

**Đề:** A dùng R2, B dùng R1, output alert labels khác nhau. Có rủi ro nào?

**Đáp án:** Alertmanager grouping/dedup có thể đổi, dẫn tới duplicate notifications hoặc route sai. Phải test mixed-revision behavior trước wave B.

### 14.27. Bài 26 — Remote write thiếu dữ liệu

**Đề:** Local Prometheus up=1, recording queries đầy đủ, remote backend thiếu metrics.

**Đáp án:** Kiểm sender queue/receiver, write_relabel, tenant, external HA labels và dedup. Local thành công không chứng minh remote delivery.

### 14.28. Bài 27 — Rate gấp đôi sau đổi replica label

**Đề:** Remote Grafana báo request rate tăng 2× nhưng traffic thật không đổi.

**Đáp án:** Có thể query cộng hai HA replicas chưa dedup. Kiểm raw series labels/backend HA policy trước khi coi ứng dụng tăng traffic.

### 14.29. Bài 28 — Rollback không hồi sinh dữ liệu

**Đề:** Latency histogram bị drop suốt 12 phút. Sau rollback có đủ 12 phút mẫu đã mất?

**Đáp án:** Không. Dữ liệu không được ingest sẽ không tự có lại; ghi data gap, xem có approved backfill path nếu source vẫn giữ lịch sử.

### 14.30. Bài 29 — Rollback đổi labelset

**Đề:** R2 đổi instance labels trong 5 phút rồi trở về R1. Tại sao query range có thể xuất hiện hai tập series?

**Đáp án:** Labelset mới tạo series identity mới, còn dữ liệu cũ/mới tồn tại trong những khoảng thời gian khác nhau. Cần chú thích cutover và kiểm query aggregation/dedup.

### 14.31. Bài 30 — Thiếu bằng chứng loaded config

**Đề:** API status/config timeout, /-/healthy trả 200. Có tự GO không?

**Đáp án:** **HOLD**. Health 200 không chứng minh R2 đã nạp hoặc target/rule/data contracts đúng.

### 14.32. Bài 31 — Prometheus Operator CRD

**Đề:** ServiceMonitor YAML đưa trực tiếp vào promtool check config gây lỗi.

**Đáp án:** ServiceMonitor là Kubernetes CRD, không phải native prometheus.yml. Validate schema/CRD rồi kiểm rendered Prometheus config và Targets sau reconcile.

### 14.33. Bài 32 — Không có release owner

**Đề:** CI PASS, canary metrics chưa đủ và owner rời ca; pipeline muốn tiếp tục wave.

**Đáp án:** Giữ **HOLD** đến khi có người có quyền quyết định và bằng chứng đạt. Không để pipeline tự diễn giải absence of errors thành GO.

### 14.34. Bài 33 — CI và runtime lệch phiên bản

**Đề:** Promtool mới hỗ trợ field nhưng Prometheus server cũ reload thất bại.

**Đáp án:** Cần version parity hoặc rollout binary phù hợp, check loaded config và rollback. Không tùy đoán xóa các keys không hiểu.

### 14.35. Bài 34 — Known-good không phải luôn R1

**Đề:** R2 gây remote backlog, nhưng R1 trước đó có lỗi HA label collision. Có nên revert mù quáng về R1?

**Đáp án:** Không. Có thể cần một hotfix known-good vừa giải quyết backlog vừa không tái tạo lỗi identity; cần approval và canary như change mới.

### 14.36. Mẫu biên bản thực hành

~~~text
Module: OBSERVABILITY_METRICS_PROMETHEUS
Topic: Kiểm tra cấu hình, thử quy tắc và triển khai lần lượt có kiểm chứng

Change:
  Change ID and revision:
  Owner and approval:
  Affected config/rules/flags/CRDs:
  Prometheus/promtool version:
  Expected target and SLI contract:

Validation:
  Check config:
  Check rules:
  Test rules:
  Rendered artifact identity:

Rollout:
  Staging result:
  Canary instance and UTC timestamp:
  Loaded config and reload success:
  Expected vs observed targets:
  Required metrics and rule outputs:
  HA, Alertmanager and remote write evidence:
  Wave GO / HOLD / NO-GO decisions:

Rollback:
  Safe known-good revision:
  Trigger and owner:
  Recovery evidence:
  Historical gaps:
  Final PASS / HOLD / FAIL / NOT RUN:
~~~

Kết quả tính tay **không có nghĩa promtool hoặc deployment test đã thực sự chạy**. Khi không có runner/staging có quyền, phải ghi **NOT RUN**, không bịa exit code hoặc trạng thái PASS.

## 15. Checklist nghiệm thu, biểu mẫu và nguồn tham khảo

### 15.1. Checklist trước PR

- [ ] Change owner, reviewer, approver và rollback owner đã được chỉ định?
- [ ] Đã phân loại thay đổi: scrape/discovery/relabel/rule/TSDB/remote/flags/Operator?
- [ ] Đã biết Prometheus server version, promtool version và backend version khi cần?
- [ ] Có rendered artifact và Git revision/commit rõ ràng?
- [ ] Có expected target inventory từ nguồn đáng tin cậy, không chỉ count(up)?
- [ ] Có danh sách required metric families/labels của các SLI/SLO?
- [ ] Có dự kiến ảnh hưởng đến label identity, HA dedup và cardinality?
- [ ] Có baseline window, workload context và số liệu trước change?
- [ ] Có ranh giới phạm vi giữa HA replicas/shards/tenants?
- [ ] Có tiêu chí GO/HOLD/NO-GO bằng số liệu và rollback artifact?

### 15.2. Checklist CI và kiểm thử offline

- [ ] **promtool --version** được ghi lại trong CI log?
- [ ] **promtool check config** dùng full check, không chỉ --syntax-only?
- [ ] **promtool check rules** chạy trên rules đã render/deploy?
- [ ] Lint warnings được xử lý theo policy, dùng --lint-fatal khi phù hợp?
- [ ] **promtool test rules** có test alert boundary, recovery và recording values/labels?
- [ ] Test for=3m hoặc các giá trị for khác kiểm đúng trước, tại, sau boundary?
- [ ] Test có cả empty vector và missing metric cases nếu relevant?
- [ ] Nếu rule phụ thuộc recording output, đã test group order và cadence?
- [ ] Nếu dùng ServiceMonitor/PrometheusRule CRDs, đã validate Kubernetes schema và rendered config?
- [ ] Có so relabel before/after với ít nhất hai representative sources?
- [ ] Có đánh giá impact tới histogram buckets, cardinality và sample limits?
- [ ] Không dùng ignore-unknown-fields để bỏ qua typo vô tình?
- [ ] Mọi validation failure đều chặn merge/approval?
- [ ] Không có production write credential không cần thiết trong PR validation stage?

### 15.3. Checklist rollout theo từng wave

- [ ] Staging PASS trước canary production?
- [ ] Canary có dữ liệu đại diện và monitor độc lập?
- [ ] Một HA replica/shard khác vẫn đảm bảo coverage phù hợp với topology?
- [ ] Đã test mixed-revision HA behavior nếu A chạy R2 và B chạy R1?
- [ ] Các changes cần restart không bị nhầm với reload YAML?
- [ ] Reload trigger có kiểm soát, không bị auto-reload/sidecar race?
- [ ] prometheus_config_last_reload_successful và last success timestamp đã xác minh?
- [ ] Loaded config API phản ánh đúng intended revision?
- [ ] Ready/healthy được xem là tín hiệu process, không thay runtime acceptance?
- [ ] Active Targets/SD đúng expected inventory và target labels?
- [ ] Required business metrics queryable với đúng labelsets?
- [ ] Scrape duration, post sample counts, sample limits trong ngưỡng?
- [ ] Rule groups nạp đúng, không có evaluation failures/missed iterations mới?
- [ ] Alert labels/severity/annotations và delivery path đúng policy?
- [ ] Remote write backend/tenant/HA dedup được kiểm nếu chịu tác động?
- [ ] TSDB head series, CPU/RAM và query load trong budget?
- [ ] Observation window đủ scrape/rule/evaluation/queue cycles?
- [ ] Mỗi wave có quyết định GO/HOLD/NO-GO và evidence riêng?

### 15.4. Checklist rollback và sau thay đổi

- [ ] Known-good artifact hoặc safe hotfix đã sẵn?
- [ ] Có owner quyết định rollback và communication path?
- [ ] Nếu rollback file YAML/rules, đã xác minh reload/loaded config sau thao tác?
- [ ] Nếu rollback flags/binary, đã có rolling restart và TSDB compatibility plan?
- [ ] Đã đối chiếu target inventory, required metrics và rule outputs sau rollback?
- [ ] Historical missing samples sau metric relabel drop đã được ghi nhận?
- [ ] Nếu labels đã thay, query ranges qua cutover và HA dedup được kiểm?
- [ ] Remote queue/receiver errors/backlogs được theo dõi đến khi trở lại baseline?
- [ ] Không xóa TSDB/WAL hoặc sử dụng admin delete APIs để “chữa nhanh”?
- [ ] Sau rollout, có một khoảng quan sát đủ dài để phát hiện delayed regressions?
- [ ] Change record lưu revision, timestamps, approvals, evidence và residual risks?
- [ ] Post-incident lessons bổ sung test/invariant mới vào CI?

### 15.5. Bảng bằng chứng để chốt mỗi gate

| Gate | Bằng chứng có thể lưu | Nếu thiếu |
|---|---|---|
| Source revision | Commit/tag + artifact checksum | HOLD |
| Static correctness | promtool outputs và version | NO-GO |
| Rule behavior | Test groups/expected-vs-actual | NO-GO nếu rule critical |
| Config applied | status/config + self reload metrics | HOLD/NO-GO |
| Target coverage | Inventory vs Targets API | NO-GO nếu missing critical |
| Metric completeness | Required PromQL selectors | NO-GO nếu thiếu SLO input |
| Rule manager | Rules API + failure/missed metrics | HOLD/NO-GO |
| HA/remote storage | Backend query/queue/dedup | NO-GO khi chịu tác động |
| Notifications | Test route và receiver validation | HOLD/NO-GO khi alerting affected |
| Rollback readiness | Known-good artifact và quyền rollout | NO-GO trước khi khởi động |
| Final acceptance | Owner+UTC timestamp và evidence links | Chưa hoàn thành |

### 15.6. Nguyên tắc kết luận

**PASS về kỹ thuật local** là cấu hình/lệnh/test có kết quả đúng trong môi trường đã chỉ định. **GO production** chỉ hợp lệ khi evidence runtime tương ứng đạt guardrails và người có thẩm quyền xác nhận. **HOLD** là quyết định đúng khi không thể xác minh một điều kiện thiết yếu, kể cả khi không thấy error logs.

Không biến dấu tích trên checklist thành kết quả giả nếu chưa thực thi đo đạc tương ứng.

### 15.7. Nguồn tài liệu Prometheus chính thức

1. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): những tham số YAML, reload, referenced rule files và scrape/relabel semantics.
2. [Prometheus — promtool command-line](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): check config, check rules, check service-discovery, --syntax-only, --lint-fatal, test rules, test --junit.
3. [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): input_series, values notation, eval_time, alert_rule_test, promql_expr_test và group_eval_order.
4. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule_groups, group interval, recording outputs, missed evaluations và query_offset.
5. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): expr, for, keep_firing_for, labels và annotations.
6. [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): /-/healthy, /-/ready, SIGHUP và gated /-/reload.
7. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): status/config, status/flags, runtimeinfo, targets, rules, alerts, series và query endpoints.
8. [Prometheus — Prometheus CLI flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): --config.file, --config.auto-reload, --web.enable-lifecycle, immutable/process settings và feature flags.
9. [Prometheus — Getting started](https://prometheus.io/docs/prometheus/latest/getting_started/): scrape config, recording rules và reload workflow.
10. [Prometheus — Relabeling configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): nhãn nội bộ, keep/drop, labeldrop, metric relabel và write relabel.
11. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, labels, selectors, staleness và lookback.
12. [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): absent, absent_over_time, rate, increase, resets và các phép quan sát thời gian.
13. [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): comparisons, vector matching, aggregation, set operators.
14. [Prometheus — Metric naming best practices](https://prometheus.io/docs/practices/naming/): recording metric naming, cardinality và label dimensions.
15. [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/): alert ownership, severity, notification và metamonitoring.
16. [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): queue backpressure, WAL, remote receiver và sizing.
17. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB và retention/remote storage concepts.
18. [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): tính năng thay đổi theo version, yêu cầu compatibility trước rollout.

### 15.8. Nguồn liên quan tới công cụ triển khai

19. [Prometheus Operator — Introduction](https://prometheus-operator.dev/docs/getting-started/introduction/): Prometheus/PrometheusRule/ServiceMonitor/PodMonitor CRDs và controllers.
20. [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): debug selectors, config generation và target discovery.
21. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rollout strategies, availability và rollout status trong Kubernetes.
22. [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): datasource/query validation khi kiểm tra dashboards sau deploy.
23. [Grafana — Alerting documentation](https://grafana.com/docs/grafana/latest/alerting/): khi hệ thống dùng Grafana-managed alerting bên cạnh hoặc thay Prometheus rules, cần validation path riêng.

**Lưu ý về phiên bản:** Những cờ CLI, promtool options, metric names và fields trong HTTP API có thể thay đổi theo Prometheus version. Tài liệu gắn **latest** mô tả bản hiện hành; khi triển khai một phiên bản cũ phải đối chiếu đúng tài liệu theo version, binary đang chạy và Prometheus Operator/Helm controller đang sử dụng. Không lấy một đoạn lệnh trong bài làm bằng chứng đã chạy trên workspace hay production.

**Kết luận:** Quy trình thay đổi Prometheus đáng tin là **kiểm tra cấu hình đúng phiên bản → kiểm thử hành vi recording/alerting rules → xác minh labels/targets và required metrics → triển khai lần lượt qua canary có guardrails → xác nhận revision thực sự nạp → so runtime data và alert delivery → GO, HOLD hoặc rollback có bằng chứng**. Một YAML hợp lệ chưa bảo đảm metrics không bị lọc, một reload thành công chưa bảo đảm rule outputs đúng, và một dashboard xanh chưa chứng minh không mất targets. Chỉ khi có hợp đồng dữ liệu rõ, kiểm thử theo thời gian xác định, người phê duyệt và hậu kiểm từng wave, thay đổi mới có thể được xem là triển khai **có kiểm chứng**.
