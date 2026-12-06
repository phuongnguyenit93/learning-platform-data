# Kiểm tra cấu hình và tệp quy tắc bằng promtool

## 1. Vì sao phải kiểm tra trước khi Prometheus nạp cấu hình?

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, chúng ta xây dựng chuỗi giám sát từ metrics, scrape, service discovery, relabeling, PromQL đến recording/alerting rules, TSDB, Grafana và xử lý cardinality/hiệu năng. Các thành phần này đều phụ thuộc vào hai lớp khai báo quan trọng:

- **Cấu hình Prometheus server**, thường là `prometheus.yml`: chu kỳ scrape/evaluation, `scrape_configs`, `rule_files`, Alertmanager, remote write, TSDB-related settings được hỗ trợ…
- **Tệp quy tắc (rule files)**, thường có phần mở rộng `.rules.yml`: các nhóm recording rules và alerting rules, expression PromQL, `for`, labels, annotations…

Chỉ một lỗi cũng có thể khiến hệ thống quan sát mất chức năng. Ví dụ:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 45s
```

YAML trông hợp lệ, nhưng **scrape timeout dài hơn scrape interval** là cấu hình không hợp lệ. Hoặc một biểu thức:

```promql
rate(http_requests_total[5m)
```

có dấu ngoặc sai. Nếu được đưa thẳng vào một rule file, Prometheus có thể từ chối nạp rule khi kiểm tra/reload, làm chậm thời điểm phát hiện sự cố.

**`promtool`** là công cụ dòng lệnh đi cùng dự án Prometheus. Nó giúp kiểm tra cấu hình, rule files và viết unit tests cho logic recording/alerting **trước khi cấu hình được đưa vào server đang chạy**. Đây là một bước phòng ngừa trong CI/CD và quy trình GitOps, không phải cách thay thế toàn bộ kiểm thử tích hợp/production.

> **Nguyên tắc:** `promtool check config` trả về thành công nghĩa là cấu hình vượt qua các kiểm tra mà phiên bản `promtool` đó thực hiện; **không đồng nghĩa** target scrape được, PromQL có dữ liệu đúng, alert đã đến Alertmanager hoặc dashboard hoạt động theo kỳ vọng.

### 1.1. Mục tiêu học tập

Sau bài thuộc chương **Kiểm thử**, người học có thể:

1. Phân biệt `promtool check config`, `promtool check rules`, `promtool test rules` và một số lệnh kiểm tra liên quan.
2. Hiểu cấu trúc YAML server config khác cấu trúc rule file và test fixture.
3. Kiểm tra cú pháp/sơ đồ trường, PromQL parser, files được tham chiếu và duplicate rules trong phạm vi công cụ hỗ trợ.
4. Sử dụng `--syntax-only` có chủ đích, không lấy kết quả đó thay thế kiểm tra tài liệu tham chiếu.
5. Bật lint rõ ràng và xử lý cảnh báo như một phần của CI, bao gồm ý nghĩa `--lint-fatal`.
6. Viết fixture `promtool test rules` xác nhận recording rule, alert `for`, nhãn/annotations, điều kiện không firing, missing/stale samples và counter resets.
7. Phân biệt lỗi **YAML**, **PromQL**, **quy tắc nghiệp vụ**, **dữ liệu runtime** và **kênh gửi alert**.
8. Tổ chức quy trình kiểm tra trước merge/reload cho Prometheus thuần, Helm/GitOps và Prometheus Operator.
9. Chẩn đoán lỗi đường dẫn, glob, version, quyền đọc Secret/CA, trạng thái rule đã nạp và target discovery.
10. Hoàn thành lab an toàn có bằng chứng và checklist production.

**Phạm vi áp dụng:** ví dụ sử dụng phiên bản Prometheus có các lệnh `promtool` được tài liệu chính thức mô tả. Các flag có thể thay đổi theo phiên bản; phải kiểm tra `promtool --version` và `promtool check ... --help` trong môi trường của mình. Các file YAML trình bày dưới đây là **fixture minh họa**, không phải các tệp mới được tạo ngoài bài Markdown này.

## 2. Đặt `promtool` vào đúng vị trí trong quy trình kiểm thử

### 2.1. Không có một bước “check” duy nhất chứng minh toàn bộ monitoring đúng

```mermaid
flowchart TD
    SRC["Git: prometheus.yml<br/>rules.yml / tests.yml"] --> SCHEMA["promtool check config<br/>parser/schema/references"]
    SRC --> RULES["promtool check rules<br/>rule YAML + PromQL parser"]
    SRC --> TESTS["promtool test rules<br/>fixture + expected values/alerts"]
    SCHEMA --> GATE["CI gate / review"]
    RULES --> GATE
    TESTS --> GATE
    GATE --> DEP["Deploy/reload theo quyền sở hữu"]
    DEP --> RUN["Prometheus runtime<br/>/status/config, /rules, /targets"]
    RUN --> Q["PromQL data / Grafana<br/>Alertmanager delivery"]
```

| Tầng kiểm thử | Mục tiêu | Công cụ | Có cần server đang chạy? |
| --- | --- | --- | --- |
| Cấu hình server | Đúng schema, các tham chiếu/limits được hỗ trợ | `promtool check config` | Không |
| Tệp quy tắc | YAML đúng, expression parse được, lint | `promtool check rules` | Không |
| Logic recording/alert | Kết quả đúng trên dữ liệu mô phỏng | `promtool test rules` | Không |
| Web TLS/auth config | Kiểm tra file web-config riêng | `promtool check web-config` | Không |
| Exposition exporter | Lint nội dung text metrics | `promtool check metrics` | Không cần server Prometheus; cần nội dung metrics |
| Discovery | Các targets được tìm thấy và relabel | `promtool check service-discovery` | Có thể cần truy cập API SD/cluster |
| Runtime Prometheus | Cấu hình/rules đã nạp, targets và lỗi | HTTP API, metrics, logs | **Có** |
| Đường thông báo | Alert firing, routing/silence/receiver | Alertmanager/notification tests | **Có** |

### 2.2. Ba loại YAML dễ bị nhầm

**Prometheus server config:**

```yaml
global:
  scrape_interval: 30s
rule_files:
  - rules/checkout.rules.yml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ['checkout.internal.example.org:8080']
```

**Prometheus rule file:**

```yaml
groups:
  - name: checkout-health
    rules:
      - alert: CheckoutDown
        expr: up{job="checkout"} == 0
        for: 2m
```

**promtool unit-test fixture:**

```yaml
rule_files:
  - ../rules/checkout.rules.yml
evaluation_interval: 1m
tests:
  - interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="checkout-1"}'
        values: '1 1 0 0 0'
    alert_rule_test:
      - eval_time: 4m
        alertname: CheckoutDown
        exp_alerts:
          - exp_labels:
              job: checkout
              instance: checkout-1
```

Ba khối có từ khóa trùng như `rule_files`, nhưng **không thể tráo vị trí**:

- `promtool check config` đọc file **server**.
- `promtool check rules` đọc file **groups/rules**.
- `promtool test rules` đọc file **test fixture**, bên trong tham chiếu rule files.

Fixture minh họa trên chưa kiểm tra annotations/labels của quy tắc thực và chỉ có 5 mẫu; các phần sau cung cấp bộ test đầy đủ.

### 2.3. Ranh giới bảo đảm

**Có thể phát hiện sớm:** sai YAML, key sai hoặc chưa được version hỗ trợ, `scrape_timeout` không hợp lệ, path tham chiếu không tồn tại ở môi trường kiểm tra, PromQL parser error, duplicate rules theo lint, rule outputs không khớp fixtures.

**Không thể chứng minh chỉ bằng lệnh check:** Kubernetes discovery sẽ thấy target nào, credentials/TLS ở runtime có hợp lệ không, exporter có xuất đúng metric names/labels, query heavy có vượt max samples không, recording rule có đủ data trong production, Grafana dùng đúng datasource, Alertmanager có gửi notification đến người trực hay không.

### 2.4. Khi nào phải kiểm tra lại?

- Khi đổi `scrape_configs`, service discovery hoặc relabeling.
- Khi thêm/sửa `rule_files` hoặc `PrometheusRule`.
- Khi đổi metric name/labels của exporter hay instrument library, vì dù rule parse được cũng có thể trở nên rỗng.
- Khi đổi Prometheus/Operator version, đặc biệt có fields, feature flags hoặc PromQL functions mới.
- Khi thay Helm values, GitOps templates, Secrets/CA paths, mounted rule paths.
- Trước khi reload production và trong quá trình rollback.

## 3. Chuẩn bị `promtool` đúng phiên bản

### 3.1. Cài đặt và xác định binary

`promtool` được phát hành trong bộ Prometheus binaries. Trong container image Prometheus chính thức, binary thường có sẵn; trên workstation/CI cần có executable phù hợp nền tảng và architecture.

```bash
promtool --version
promtool --help
promtool check --help
promtool check config --help
promtool check rules --help
promtool test rules --help
```

Những lệnh này đọc thông tin công cụ, không liên hệ tới server. Kiểm tra Prometheus server version thực chạy qua manifest/binary hoặc:

```http
GET /api/v1/status/buildinfo
```

**Khuyến nghị:** dùng `promtool` cùng version hoặc version đã được kiểm chứng tương thích với Prometheus binary sẽ nạp cấu hình. Một binary mới có thể chấp nhận syntax mà server cũ không hỗ trợ; ngược lại binary cũ có thể từ chối một field mới hợp lệ ở server mới.

### 3.2. Dùng nơi kiểm thử riêng, không chạy Prometheus thứ hai trên data path hiện hữu

Ba lệnh `check config`/`check rules`/`test rules` chủ yếu làm việc trên files/fixtures, **không cần khởi chạy một Prometheus TSDB server thứ hai**. Không trỏ một Prometheus process lab vào cùng `--storage.tsdb.path` của process production để “thử config”; có rủi ro lock và hỏng data.

### 3.3. Nguyên tắc làm việc theo bản cấu hình thực tế

Khi ở CI/CD:

1. Lấy đúng source cấu hình sẽ đưa vào runtime.
2. Render templates và các file referenced cần thiết vào một thư mục kiểm thử tạm **được phép**.
3. Dùng đường dẫn và working directory phù hợp với runtime.
4. Chạy `promtool` trên **đầu ra sau render**, không chỉ file Helm values hoặc YAML template chứa placeholders.
5. Không đẩy Secrets thật vào CI logs; dùng test credentials/CA fixtures phù hợp.
6. Kiểm tra exit code, không chỉ tìm từ `SUCCESS` trong output.

**Trong bài này**, những file mẫu được trình bày trong các code blocks của chính Markdown; không có lời khẳng định chúng đã được tạo trong workspace hay được chạy bằng `promtool`.

## 4. Tổ chức bộ cấu hình mẫu để kiểm tra

Giả sử một dự án giám sát có cấu trúc logic:

```text
monitoring/
├── prometheus.yml
├── rules/
│   └── checkout.rules.yml
└── tests/
    └── checkout.test.yml
```

Các đường dẫn này là **minh họa cho bài học**; nếu áp dụng trong dự án thật, tổ chức file theo GitOps/Helm conventions và xem quy tắc resolve đường dẫn của phiên bản Prometheus.

### 4.1. File `prometheus.yml`

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
  evaluation_interval: 1m

rule_files:
  - rules/checkout.rules.yml

scrape_configs:
  - job_name: checkout
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout.internal.example.org:8080
        labels:
          environment: lab
```

Lệnh:

```bash
cd monitoring
promtool check config prometheus.yml
```

Host `checkout.internal.example.org:8080` là placeholder. `promtool check config` **không cần kết nối** tới host ấy để xác minh cú pháp và schema; để biết scrape thật, cần runtime/network/Targets API.

### 4.2. File `rules/checkout.rules.yml`

```yaml
groups:
  - name: checkout-health
    interval: 1m
    rules:
      - record: job:up:sum
        expr: sum by (job) (up{job="checkout"})

      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: page
          team: checkout
        annotations:
          summary: 'Target {{ $labels.instance }} của Checkout không scrape được'
```

Lệnh:

```bash
cd monitoring
promtool check rules rules/checkout.rules.yml
```

Ở đây `record` tính tổng số targets có `up=1` trong job; `alert` phát hiện các **target còn được discover nhưng scrape thất bại**, không tự phát hiện một target bị xóa hoàn toàn khỏi discovery. Bài test sẽ kiểm tra mốc `for: 2m`.

### 4.3. File `tests/checkout.test.yml` sẽ được giới thiệu chi tiết

```bash
cd monitoring
promtool test rules tests/checkout.test.yml
```

Lệnh này **không thực thi scrape thật** đến hostname placeholder. Nó dùng samples giả định trong fixture để tính rule/PromQL expression và so với expected values.

### 4.4. Tránh nhầm đường dẫn khi đổi working directory

Với `rule_files: [rules/checkout.rules.yml]`, đường dẫn tương đối có thể được resolve theo quy tắc loader/runtime. Cách thiết kế an toàn là dùng **working directory nhất quán** giữa CI và runtime, xác minh glob/path trong môi trường được deploy, hoặc dùng absolute paths tương ứng với container mounts khi phù hợp.

Không suy “file có trên laptop” nghĩa “file được mount ở `/etc/prometheus` trong Pod”. Cũng không coi một lượt check từ thư mục khác mà báo thiếu file là dấu hiệu file YAML sai.

## 5. Kiểm tra cấu hình server bằng `promtool check config`

### 5.1. Cú pháp cơ bản

```bash
promtool check config prometheus.yml
```

Có thể truyền nhiều file:

```bash
promtool check config prometheus-a.yml prometheus-b.yml
```

Kết quả bình thường trong một bài lab (minh họa, không phải output đã chạy):

```text
Checking prometheus.yml
  SUCCESS: 1 rule files found
 SUCCESS: prometheus.yml is valid prometheus config file syntax
```

Dòng chữ chính xác thay đổi theo phiên bản, số rule files và chính sách lint. Điều đáng tin trong script là **process exit code**, kết hợp stdout/stderr cho gỡ lỗi.

### 5.2. Các lớp kiểm tra thực sự

Khi chạy bình thường, `check config` kiểm tra những thứ như:

- Cấu trúc YAML của Prometheus server config và các thuộc tính được schema hiện hành chấp nhận.
- Giá trị fields, durations, Prometheus config validation; ví dụ `scrape_timeout` không vượt `scrape_interval`.
- Cấu trúc scrape jobs, relabeling regex/flags tùy schema.
- Những file được cấu hình tham chiếu, trong phạm vi lệnh này và việc tham chiếu được hỗ trợ: rule files, các file/cert được xác minh theo version/option,…
- Các rules do `rule_files` chỉ tới, gồm PromQL parse và duplicate rule lint nếu bật.

Nó **không** tự scrape từng target, không đăng nhập Alertmanager để thử gửi message, không xác minh `job_name` hiện có trong Kubernetes và không chứng minh PromQL trả đúng dữ liệu ở runtime.

### 5.3. Lỗi cấu hình sai timeout

File lỗi:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 20s
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ['checkout.internal.example.org:8080']
```

Vì `20s > 15s`, config không hợp lệ. Một lỗi tương tự xảy ra nếu giá trị mặc định global khác job-level:

```yaml
global:
  scrape_interval: 30s
scrape_configs:
  - job_name: checkout
    scrape_interval: 10s
    scrape_timeout: 20s
    static_configs:
      - targets: ['checkout.internal.example.org:8080']
```

Không thể chỉ xem global interval 30 giây rồi coi job-level timeout 20 giây hợp lệ; **phải tính theo interval/timeout hiệu lực của từng job**.

**Cách sửa:** đặt `scrape_timeout` nhỏ hơn hoặc bằng interval tương ứng và đủ headroom để exporter trả lời, ví dụ `scrape_interval: 30s`, `scrape_timeout: 10s`. Đây là chính sách mẫu, không phải ngưỡng bắt buộc cho mọi exporter.

### 5.4. `--syntax-only` chỉ kiểm tra cú pháp/schema config

```bash
promtool check config --syntax-only prometheus.yml
```

Tùy chọn này bỏ qua **kiểm tra file và nội dung được tham chiếu trong cấu hình**, nên có thể hữu ích khi CI chưa mount các rule files/credentials cần thiết. Nhưng đó là **mức kiểm tra yếu hơn**.

Ví dụ:

```yaml
rule_files:
  - rules/checkout.rules.yml
```

Nếu file rules trên disk **không tồn tại**, `--syntax-only` có thể vẫn báo cấu hình server hợp lệ vì không đi kiểm tra referenced rule file. Khi đó **không** được merge/deploy rồi nói đã xác minh rules. Cần chạy tiếp full check ở môi trường có các tệp thật.

Quy trình:

```bash
# Kiểm tra sớm file server config khi các file tham chiếu chưa được mount.
promtool check config --syntax-only prometheus.yml

# Sau khi đã render và cung cấp các file được tham chiếu:
promtool check config prometheus.yml
```

**Không** dùng `--syntax-only` như phương án thường trực để bỏ qua lỗi missing rules/CA files.

### 5.5. Những lỗi nào cần xem thêm ngoài cấu hình?

| Tình huống | `check config` có thể phát hiện? | Cần bổ sung |
| --- | --- | --- |
| YAML indentation sai | Có | Sửa file cấu hình |
| Unknown field trong config | Thường có | So version/schema và đặt field đúng nơi |
| `scrape_timeout > scrape_interval` | Có | So giá trị hiệu lực của từng scrape job |
| Rule file tham chiếu không tồn tại | Full check có thể phát hiện | Kiểm tra glob/path/mounts |
| PromQL trong rule không parse | Full check có thể phát hiện | `check rules` và sửa expression |
| Target HTTP `/metrics` trả 404 | **Không** | Targets API, exporter/network |
| ServiceMonitor bị Prometheus CR selector loại | **Không** trên file source Helm | Xem generated config/Operator runtime |
| Query `rate(metric[5m])` rỗng vì metric vắng | **Không** | Query dữ liệu runtime/test fixtures |
| Alert `for: 5m` không firing sau 2 phút | Không phải syntax error | Unit test `for` và runtime /rules |
| Notification không tới người trực | **Không** | Alertmanager routing/receiver delivery |

### 5.6. Kiểm tra đúng agent mode

Prometheus Agent mode tập trung vào ingest/remote write và không cung cấp đầy đủ khả năng rule/query/TSDB như server. Với một file config dành riêng cho Agent, `promtool check config --agent` kiểm tra các ràng buộc của Agent:

```bash
promtool check config --agent agent.yml
```

Ví dụ một file chứa `rule_files` hợp lệ cho Prometheus server có thể **không hợp lệ trong Agent mode**. Không dùng `--agent` cho file server config bình thường hoặc coi Agent là một Prometheus server đầy đủ có thể đánh giá alerting rules.

## 6. Kiểm tra riêng rule files bằng `promtool check rules`

### 6.1. Cú pháp

```bash
promtool check rules rules/checkout.rules.yml
```

Kiểm tra nhiều files:

```bash
promtool check rules rules/checkout.rules.yml rules/platform.rules.yml
```

Tài liệu Prometheus ghi rõ: file hợp lệ được parse và kiểm tra với return code `0`; khi lỗi syntax/invalid arguments, lệnh thường trả `1`. Nếu bật `--lint-fatal`, lỗi lint được trả code `3`, không đồng nhất với syntax error.

### 6.2. Lỗi YAML không hợp lệ

```yaml
groups:
  - name: checkout
    rules:
      - alert: CheckoutDown
        expr: up{job="checkout"} == 0
        labels:
        severity: page
```

YAML ví dụ trên **có thể vẫn parse được** nhưng `severity` được đặt sai cấp so với `labels` trong rule item, nên có thể dẫn tới schema error/unknown field (tùy parser). Lỗi YAML thật sự:

```yaml
groups:
  - name: checkout
    rules:
      - alert: CheckoutDown
        expr: 'up{job="checkout"} == 0
```

có chuỗi single-quoted chưa đóng. Cần phân biệt **parser YAML không đọc được** với YAML đọc được nhưng **cấu trúc field sai**.

### 6.3. Lỗi expression PromQL

```yaml
groups:
  - name: checkout
    rules:
      - alert: CheckoutHigh5xx
        expr: sum(rate(http_requests_total{code=~"5.."}[5m])
```

Expression thiếu dấu `)`, `check rules` có thể bắt parser error **trước khi đẩy lên server**.

Phiên bản sửa:

```yaml
groups:
  - name: checkout
    rules:
      - alert: CheckoutHigh5xx
        expr: |
          sum(
            rate(http_requests_total{code=~"5.."}[5m])
          ) > 5
```

Nhưng biểu thức sửa chỉ parse **đúng cú pháp**; ngưỡng 5 requests/s có đúng với SLO thật và label `code` có tồn tại không là câu hỏi nghiệp vụ.

### 6.4. Lỗi type trong PromQL

```promql
rate(http_requests_total)
```

`rate()` đòi **range vector**, không phải instant vector. Cú pháp function call nhìn “được”, nhưng PromQL type checking sẽ báo sai kiểu đầu vào. Dạng phù hợp cho cumulative Counter:

```promql
rate(http_requests_total[5m])
```

Tuy nhiên nếu `http_requests_total` thực tế là Gauge hoặc dữ liệu Delta OTLP không được chuyển cumulative, `check rules` không thể suy ra đó là **sai loại đo** từ runtime exporter. Cần kiểm thử metric semantics và tính toán trên fixture/production.

### 6.5. Recording rule và alerting rule hợp lệ

```yaml
groups:
  - name: checkout
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{job="checkout"}[5m])
          )
      - alert: CheckoutHighErrorRate
        expr: |
          sum by (job) (
            rate(http_requests_total{job="checkout",code=~"5.."}[5m])
          ) > 5
        for: 10m
        labels:
          severity: warning
```

Đây là bộ rule **hợp lệ về mặt ý tưởng/cú pháp** khi names/labels và exporter tương thích. Nó chưa giải quyết trường hợp exporter không bao giờ xuất `code=5xx` khi không có lỗi, ngưỡng 5 có thiếu/tăng tính nhạy và số samples cần thiết để tính `rate()`; các câu hỏi đó cần unit tests và runtime verification.

### 6.6. Alert rule không phải alert notification

`check rules` có thể xác nhận `alert`, `expr`, `for`, labels và template syntax theo parser. Nó **không biết** Alertmanager receiver còn hoạt động hay Slack/PagerDuty/email credentials có hợp lệ. Ngay cả khi `promtool test rules` xác nhận alert firing, việc gửi thông báo là một bước riêng tại Alertmanager.

## 7. Lint rule và config: từ cảnh báo thành điều kiện chặn CI

### 7.1. Lint được chạy theo phiên bản và flags

Ở dòng Prometheus hiện hành:

```bash
promtool check rules --lint=all rules/checkout.rules.yml
promtool check config --lint=all prometheus.yml
```

Các lựa chọn lint:

| Lệnh | `--lint` options theo tài liệu hiện hành |
| --- | --- |
| `check rules` | `all`, `duplicate-rules`, `none` |
| `check config` | `all`, `duplicate-rules`, `too-long-scrape-interval`, `none` |

Mặc định hiện hành thường là `duplicate-rules`. `--lint=none` bỏ lint nhưng **không có nghĩa bỏ syntax/schema validation**.

### 7.2. Duplicate recording rules có thể gây nhiễu

Ví dụ:

```yaml
groups:
  - name: duplicate-recordings
    rules:
      - record: job:up:sum
        expr: sum by (job) (up)
      - record: job:up:sum
        expr: count by (job) (up)
```

Hai recording rules cùng tên và cùng labels có thể ghi vào cùng output series; ngay cả khi expressions đều parse được, kết quả có thể bị mâu thuẫn. `--lint=duplicate-rules` giúp cảnh báo/tìm trường hợp này trong phạm vi rule sets công cụ kiểm tra.

**Giới hạn:** duplicate rules lint không phải một chứng minh rằng không có trùng metric output giữa hai Prometheus instances, hai rule groups được deploy qua những release khác nhau hoặc remote write backend. Phải review tên recording rules và labels trên toàn topology.

### 7.3. `too-long-scrape-interval` liên quan lookback

Lint option `too-long-scrape-interval` trong `check config` giúp phát hiện scrape interval dài tương đối so với query lookback delta, khiến dữ liệu dễ bị xem là stale/no-data theo semantics instant vector.

```bash
promtool check config --lint=too-long-scrape-interval prometheus.yml
```

Trong phiên bản hiện hành, lệnh `check` có option `--query.lookback-delta` (mặc định `5m`) để cấu hình mức lookback được dùng cho kiểm tra tương ứng. Cấu hình runtime có thể đặt khác default; kiểm tra theo runtime.

Đừng dùng `too-long-scrape-interval` như phép thử chắc chắn cho mọi missing-data scenario. Lookback còn chịu tác động timestamp/staleness markers, evaluation interval, query offset, scrape failures và SD churn.

### 7.4. `--lint-fatal` và exit codes

```bash
promtool check rules --lint=all --lint-fatal rules/checkout.rules.yml
promtool check config --lint=all --lint-fatal prometheus.yml
```

Tài liệu CLI hiện hành:

- `0`: kiểm tra thành công, không có lỗi chặn theo flags.
- `1`: lỗi kiểm tra cú pháp/schema/files/arguments, tùy command.
- `3`: lỗi lint khi yêu cầu `--lint-fatal`.

Không gộp `1` và `3` thành “PromQL syntax error”: một rule parse đúng có thể bị lint đánh dấu duplicate.

Trong pipeline, **mọi non-zero exit code phải làm stage validation fail**. Có thể phân loại mã để đưa hướng sửa chính xác cho tác giả PR.

### 7.5. `--ignore-unknown-fields` không dành để làm hợp lệ config production

```bash
promtool check rules --ignore-unknown-fields rules/checkout.rules.yml
```

Flag chỉ bỏ qua unknown fields của rule files trong những trường hợp đặc biệt, chẳng hạn file có metadata ngoài chuẩn. Tài liệu CLI lưu ý **Prometheus server kiểm tra nghiêm ngặt**, nên nếu đem nguyên file có fields lạ vào server, Prometheus có thể từ chối.

**Không** dùng flag này để “lách” việc một PrometheusRule/helm template chứa field sai rồi deploy thẳng. Nên tách metadata build ra file riêng hoặc loại bỏ unknown fields trước khi load.

### 7.6. Lint là tiêu chuẩn review, không thay unit test

Lint phát hiện một lớp lỗi về cấu trúc/rules trùng hoặc interval bất hợp lý; nó **không** xác nhận:

- Alert `for: 2m` firing đúng mốc.
- Counter reset có được `rate()` xử lý đúng không.
- Query vector matching có cardinality đúng trên dữ liệu thật không.
- Recording rule name/labels có đồng nhất với dashboard contract.
- Alert threshold có đúng SLO và không firing khi không có traffic.

Các điều kiện ấy cần `promtool test rules`, môi trường dữ liệu đối chứng và review chuyên môn.

## 8. Viết unit test thật sự cho recording và alerting rules

`promtool test rules` đánh giá các rule files bằng **dữ liệu time series do người viết fixture cung cấp**. Nó không lấy dữ liệu từ TSDB production và không chạy scrape. Điều này cho phép tái hiện các tình huống “target DOWN 1 phút”, “DOWN đủ 2 phút”, “target trở lại UP” một cách quyết định.

### 8.1. Phân biệt ba loại đường dẫn trong ví dụ

Giả sử ba file logic như mục 4:

```text
monitoring/
  prometheus.yml
  rules/checkout.rules.yml
  tests/checkout.test.yml
```

Trong `prometheus.yml`:

```yaml
rule_files:
  - rules/checkout.rules.yml
```

Trong **`tests/checkout.test.yml`**:

```yaml
rule_files:
  - ../rules/checkout.rules.yml
```

Quy tắc quan trọng: **`rule_files` trong unit-test fixture được giải quyết tương đối với thư mục chứa test file** ở các bản promtool hiện hành, nên một fixture nằm trong `tests/` tham chiếu rules ngang cấp qua `../rules/…`. Còn trong Prometheus server config, rule paths được resolve so với **thư mục của config file** theo loader hiện hành.

Lệnh:

```bash
cd monitoring
promtool test rules tests/checkout.test.yml
```

Không copy `rule_files: [rules/checkout.rules.yml]` từ Prometheus server config sang test fixture trong thư mục `tests/` mà không chỉnh path. Path sai sẽ khiến unit test không tìm thấy rules dù rules hợp lệ.

### 8.2. Tệp rule đã có ở mục 4

Để độc lập, nhắc lại nội dung đầy đủ của `rules/checkout.rules.yml`:

```yaml
groups:
  - name: checkout-health
    interval: 1m
    rules:
      - record: job:up:sum
        expr: sum by (job) (up{job="checkout"})

      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: page
          team: checkout
        annotations:
          summary: 'Target {{ $labels.instance }} của Checkout không scrape được'
```

Vì `up` là một gauge (0 khi scrape thất bại, 1 khi thành công) của những targets đang được Prometheus discover, có thể dùng các giá trị 0/1 để test. **Chú ý:** khi target bị xóa khỏi discovery, `up` có thể biến mất thay vì 0; test tình huống đó riêng.

### 8.3. Fixture đầy đủ của `tests/checkout.test.yml`

```yaml
rule_files:
  - ../rules/checkout.rules.yml

evaluation_interval: 1m

tests:
  - name: checkout-target-down-transition
    interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="checkout-1"}'
        values: '1 1 0 0 0 0 1 1'
      - series: 'up{job="checkout",instance="checkout-2"}'
        values: '1x7'

    promql_expr_test:
      - expr: 'job:up:sum{job="checkout"}'
        eval_time: 0m
        exp_samples:
          - labels: 'job:up:sum{job="checkout"}'
            value: 2

      - expr: 'job:up:sum{job="checkout"}'
        eval_time: 3m
        exp_samples:
          - labels: 'job:up:sum{job="checkout"}'
            value: 1

      - expr: 'job:up:sum{job="checkout"}'
        eval_time: 6m
        exp_samples:
          - labels: 'job:up:sum{job="checkout"}'
            value: 2

    alert_rule_test:
      - eval_time: 3m
        alertname: CheckoutTargetDown
        exp_alerts: []

      - eval_time: 4m
        alertname: CheckoutTargetDown
        exp_alerts:
          - exp_labels:
              job: checkout
              instance: checkout-1
              severity: page
              team: checkout
            exp_annotations:
              summary: 'Target checkout-1 của Checkout không scrape được'

      - eval_time: 6m
        alertname: CheckoutTargetDown
        exp_alerts: []
```

Chạy:

```bash
promtool check rules rules/checkout.rules.yml
promtool test rules tests/checkout.test.yml
```

Đây là **fixture được soạn để chạy theo semantics chính thức**, nhưng trong bài này **chưa thực sự thực thi** bằng binary promtool. Khi áp dụng, dùng chính phiên bản dự định triển khai và điều chỉnh test nếu semantics/version khác. Không gắn nhãn “PASS đã chạy” dựa vào nội dung Markdown.

### 8.4. Tính tay timeline: vì sao ở 3 phút chưa firing?

Theo `interval: 1m`, hai chuỗi:

| Eval time | `checkout-1 up` | `checkout-2 up` | Recording `job:up:sum` | Alert checkout-1 |
| --- | ---: | ---: | ---: | --- |
| `0m` | 1 | 1 | 2 | Inactive |
| `1m` | 1 | 1 | 2 | Inactive |
| `2m` | 0 | 1 | 1 | **Pending bắt đầu** |
| `3m` | 0 | 1 | 1 | Pending, mới 1 phút |
| `4m` | 0 | 1 | 1 | **Firing**, đủ 2 phút |
| `5m` | 0 | 1 | 1 | Firing |
| `6m` | 1 | 1 | 2 | Inactive |
| `7m` | 1 | 1 | 2 | Inactive |

Alert có `for: 2m`, nên tại mốc `2m` expression lần đầu đúng, alert bắt đầu pending; tới `4m` mới đạt thời gian chờ và trở thành firing. **`promtool alert_rule_test` so sánh danh sách alert đang firing**, không liệt kê mọi alert còn pending trong `exp_alerts`.

Ở `eval_time: 3m`, `exp_alerts: []` là **bài kiểm thử âm tính có chủ đích**, không phải “quên khai báo expected”.

### 8.5. Những điều fixture đang kiểm chứng

1. `record: job:up:sum` tạo chuỗi mới có nhãn `job="checkout"` và các giá trị 2→1→2.
2. Target checkout-2 vẫn UP; alert chỉ dành cho `checkout-1`.
3. `for: 2m` không firing sớm hơn mốc.
4. Khi target phục hồi ở 6m, alert tắt (vì ví dụ không dùng `keep_firing_for`).
5. Labels `severity/team` được thêm vào alert.
6. Annotation template sử dụng `$labels.instance` và render đúng.

**Không kiểm chứng:** Prometheus có đang scrape đúng hostname thật, alert sẽ được gửi thành công tới Alertmanager, hoặc threshold ở production đã tối ưu. Các bước đó là integration/operational tests.

### 8.6. Một test fixture có thể chứa nhiều test groups

Trường `tests:` là list. Có thể tách:

- Một group “all targets UP”.
- Một group “one target DOWN đủ `for`”.
- Một group “target DOWN chưa đủ `for`”.
- Một group “target biến mất/stale”.
- Một group “counter reset”.

Tách scenario độc lập giúp report dễ đọc và giảm việc fixture dài hàng trăm dòng khó hiểu. Dùng `name` của test group để chạy chọn lọc bằng `--run` khi version hỗ trợ.

## 9. Hiểu cú pháp `values` của fixture: không phải các mẫu đều được lấy từ live TSDB

### 9.1. Bốn dạng đơn giản

| `values` | Ý nghĩa ở `interval: 1m` |
| --- | --- |
| `'1 2 3'` | Samples 1, 2, 3 tại 0m, 1m, 2m |
| `'1x3'` | Bốn samples 1, 1, 1, 1 |
| `'0+10x3'` | 0, 10, 20, 30 |
| `'30-5x3'` | 30, 25, 20, 15 |

Điểm quan trọng: `a+bxn` sinh **n+1** values, không phải n values. Khi người viết test nghĩ `'1x3'` là ba mẫu, các mốc expected có thể lệch một bước.

### 9.2. Missing sample và staleness marker

Tài liệu Prometheus hỗ trợ:

```text
_       : missing sample
stale   : staleness marker
_x3     : ba mẫu missing liên tiếp
```

Ví dụ:

```yaml
input_series:
  - series: 'up{job="checkout",instance="checkout-3"}'
    values: '1 0 stale _ 1'
```

Đọc theo mốc 1 phút:

| Time | Sample | Ý nghĩa |
| --- | --- | --- |
| 0m | 1 | Target UP |
| 1m | 0 | Target bị scrape fail |
| 2m | `stale` | Series được đánh dấu stale |
| 3m | `_` | Không có mẫu |
| 4m | 1 | Mẫu mới xuất hiện |

Với alert `up == 0 for 2m`, một mốc `0` tại 1m **không đủ** cho alert firing ở 3m nếu series đã stale và expression không còn trả đối tượng ở các evaluation tiếp theo. Đây là lỗi nhận thức phổ biến khi viết alert: “Không có metric” không giống “metric bằng 0”.

### 9.3. `stale` không phải sample giá trị 0

Không kiểm thử target biến mất bằng cách cho `up=0` mãi mãi nếu thực tế Kubernetes service discovery đã xóa target; khi target không còn được scrape, series có thể stale, và `up == 0` không còn match.

Cần bổ sung test cho **missing data**:

```promql
absent(up{job="checkout"})
```

Nhưng `absent(...)` chỉ phát hiện **toàn bộ tập series matching selector vắng** trong scope ấy, không tự nhận diện target A biến mất khi target B cùng job vẫn còn. Để kiểm tra missing *per instance*, cần inventory/expected-targets source và logic đối chứng phù hợp.

### 9.4. Start timestamp và chức năng thời gian

Mặc định test evaluation bắt đầu tại epoch `1970-01-01T00:00:00Z` (timestamp 0). Những expression dùng `time()`, `day_of_week()` hay template có thời gian có thể cho kết quả bất ngờ nếu người viết nghĩ test chạy “hôm nay”.

Tài liệu unit testing hỗ trợ:

```yaml
tests:
  - name: checkout-calendar-boundary
    start_timestamp: "2026-01-01T00:00:00Z"
    interval: 1m
    input_series:
      - series: 'up{job="checkout"}'
        values: '1x5'
    promql_expr_test:
      - expr: 'up{job="checkout"}'
        eval_time: 0m
        exp_samples:
          - labels: 'up{job="checkout"}'
            value: 1
```

Đoạn này minh họa cú pháp `start_timestamp` với một assertion vector đơn giản. Nếu dùng biểu thức `time()` tại `eval_time: 0m`, giá trị timestamp mong đợi là Unix timestamp tương ứng với `2026-01-01T00:00:00Z` (`1767225600` giây), **không phải thời điểm CI đang chạy**. Với scalar expression, cách so expected samples phải khớp schema/output của version; để bắt đầu, dùng bộ alert/record fixture ở mục 8.

### 9.5. Floating-point comparison và `fuzzy_compare`

Trong fixture có thể khai báo:

```yaml
fuzzy_compare: true
```

Tùy chọn này cho phép bỏ qua sai biệt rất nhỏ ở phần bit cuối của floating-point mantissa theo tài liệu Prometheus. Nó **không** cho phép sai số lớn như p95 lệch 100ms hoặc error ratio lệch 5%. Chỉ bật khi biểu thức có độ sai biệt machine precision được hiểu rõ; tránh làm các assertion lỏng lẻo.

### 9.6. Mô phỏng counter reset và rate

Với Counter:

```text
time:      0m  1m  2m  3m  4m  5m
counter:    0  60 120   0  60 120
```

Đường tăng 120→0 là reset do process restart, không phải traffic âm. `rate(counter[5m])` được thiết kế để điều chỉnh counter resets, nhưng kết quả chính xác tại từng evaluation time phụ thuộc range selector window, số mẫu, timestamp spacing và extrapolation.

**Không** tự viết expected `1` cho mọi điểm rồi coi test đã đúng. Nên tạo fixture với interval nhất quán, chọn evaluation time có đủ samples, chạy `promtool test rules` và tính theo semantics của Prometheus; test cả trường hợp reset ngay rìa cửa sổ.

### 9.7. Dữ liệu mô phỏng không thay thế exporter semantics

`promtool` unit tests có thể tạo Counter giảm, Histogram buckets không monotonic hoặc labels vốn không bao giờ tồn tại. Một test “PASS” vì fixture tự đặt mẫu hợp với expression không chứng minh exporter thực đang xuất đúng dữ liệu.

Vì vậy sau test offline, cần kiểm tra metric types, names, labels, sample continuity và scrape health trên runtime, nhất là khi chuyển instrument từ OpenTelemetry sang Prometheus hoặc đổi histogram classic/native.

## 10. Unit test nâng cao: nhãn, annotations, không có traffic và thứ tự đánh giá

### 10.1. Đừng chỉ test “alert có firing hay không”

Một alert thực tế có ba phần:

1. **Expression** chọn đúng series và ngưỡng.
2. **State transition** qua `for`/`keep_firing_for`.
3. **Labels và annotations** dùng để route/group trong Alertmanager và giúp người trực hành động.

Ví dụ:

```yaml
- alert: CheckoutDown
  expr: up{job="checkout"} == 0
  for: 5m
  labels:
    severity: page
    team: checkout
  annotations:
    summary: 'Instance {{ $labels.instance }} DOWN'
```

Một test chỉ có:

```yaml
- eval_time: 10m
  alertname: CheckoutDown
  exp_alerts:
    - exp_labels:
        instance: checkout-1
```

**có thể fail** vì expected labels thiếu `job`, `severity` và `team`; nội dung expected phải phản ánh **tập labels và annotations mà unit test framework so khớp**. Tránh xây test chỉ để có PASS bằng cách bỏ mọi chi tiết quan trọng.

### 10.2. Negative case: ngưỡng không bị vượt

Rule:

```yaml
groups:
  - name: checkout-errors
    rules:
      - alert: CheckoutHighErrors
        expr: checkout_errors_total > 10
        labels:
          severity: warning
```

Fixture:

```yaml
rule_files:
  - ../rules/checkout-errors.rules.yml
tests:
  - name: below-threshold-does-not-fire
    input_series:
      - series: 'checkout_errors_total{job="checkout"}'
        values: '9 10'
    alert_rule_test:
      - eval_time: 1m
        alertname: CheckoutHighErrors
        exp_alerts: []
```

Lý do: `9` và `10` không lớn hơn 10; toán tử `> 10` là **strict greater-than**, không phải `>=`. Tuy nhiên ví dụ dùng `checkout_errors_total` (Counter) so **giá trị tuyệt đối** không hợp với alert rate trong nhiều tình huống production; nó chỉ minh họa boundary comparison. Một alert lỗi thực thường dùng `rate()/increase()` với cửa sổ đủ mẫu.

### 10.3. Rate-based alert phải kiểm thử denominator và traffic rỗng

Giả sử error ratio:

```promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
> 0.05
```

Những trường hợp cần fixture riêng:

- Có traffic, error ratio dưới 5% → không firing.
- Có traffic, error ratio trên 5% đủ `for` → firing.
- Chưa có error series do exporter chưa tạo 5xx Counter → numerator có thể **vắng**, không mặc định là 0.
- Không có traffic/denominator bằng 0 → có thể không ra một tỷ lệ hữu hạn; tránh gửi alert “0% lỗi” một cách giả tạo.
- Một service có nhiều instances/status labels → aggregate đúng cùng grain; tránh vector matching errors.
- Counter reset/restart → test rate semantics và data freshness.

Với sample values `0 60 120 ...` theo phút, không tự suy rate của mọi cửa sổ nếu chưa tính các quy tắc extrapolation. Unit test là nơi **đóng đinh kỳ vọng bằng các samples cụ thể**.

### 10.4. Rule dependencies giữa các groups

Ví dụ file rules có:

```yaml
groups:
  - name: checkout-base
    interval: 1m
    rules:
      - record: job:up:sum
        expr: sum by (job) (up{job="checkout"})

  - name: checkout-derived
    interval: 1m
    rules:
      - alert: CheckoutCapacityReduced
        expr: job:up:sum{job="checkout"} < 2
        for: 2m
```

Các nhóm có thể được chạy song song bởi Prometheus runtime; **không mặc định** nhóm derived luôn thấy recording rule vừa tính trong cùng evaluation tick. Khi cần kết quả có tính xác định, thiết kế dependency/intervals rõ ràng, cân nhắc gom rules phụ thuộc vào cùng một group nếu hợp lý.

Trong `promtool test rules`, có:

```yaml
group_eval_order:
  - checkout-base
  - checkout-derived
```

để bảo đảm **thứ tự những groups được liệt kê trong unit test** tại cùng evaluation time. Theo tài liệu, chỉ thứ tự các groups trong list được đảm bảo, không có nghĩa một runtime Prometheus tự động thực thi tất cả groups y như fixture. Khi triển khai production, đừng vô ý tạo dependency cross-groups không có bảo đảm tương đương.

### 10.5. `evaluation_interval` khác `interval` của input samples

Trong file test:

```yaml
evaluation_interval: 1m
tests:
  - name: interval-example
    interval: 30s
    input_series:
      - series: 'up{job="checkout"}'
        values: '1 1 0 0 0 0 0 0 1'
```

`evaluation_interval` điều khiển chu kỳ đánh giá quy tắc mặc định (trừ group interval được khai báo). `tests[].interval` điều khiển khoảng thời gian **giữa các samples input**. Chúng không phải một trường. Nhầm hai khoảng có thể tạo alert pending/firing lệch mốc hoặc rate cần nhiều mẫu hơn dự kiến.

### 10.6. Thử nhiều nhãn route, namespace và cluster

Khi source metrics có:

```text
up{cluster="east",namespace="checkout",job="checkout",instance="a"}
up{cluster="west",namespace="checkout",job="checkout",instance="a"}
```

không nên viết recording rule `sum by(job)(up)` rồi gọi kết quả là “số target UP của cluster east”; nó gộp hai clusters. Test có các series **trùng instance/job nhưng khác cluster** giúp phát hiện mất khóa nhóm. Khi cần phân tách, sửa:

```promql
sum by (cluster, namespace, job) (
  up{job="checkout"}
)
```

Với alert routing cũng tương tự: label `cluster` thường phải có trong output để tránh hai incidents khác cluster bị nhóm chung vô tình. `check rules` không phát hiện sai nghiệp vụ kiểu này; unit test + reviewer mới nhận ra.

### 10.7. `keep_firing_for` cần test riêng

Khi alert rule có:

```yaml
for: 5m
keep_firing_for: 2m
```

alert có thể tiếp tục firing sau khi expression không còn đúng, để tránh flapping, theo khoảng thời gian cấu hình. Bộ fixture ở mục 8 **không có keep_firing_for**, nên alert dừng tại 6m. Đừng tái sử dụng expected cũ nếu thêm keep-firing; cần test mốc ngừng biểu thức, mốc grace period và thời điểm alert trở về inactive.

## 11. Điều gì có thể khiến `check rules` PASS nhưng alert vẫn sai?

### 11.1. Metric selector không match nhãn runtime

Rule:

```promql
rate(http_requests_total{job="checkout",code=~"5.."}[5m])
```

Nhưng exporter thực phát:

```text
http_server_requests_total{job="shop/checkout",http_response_status_code="503"}
```

Expression có thể parse hoàn toàn hợp lệ nhưng **không chọn được series**, nên không có alert. Phải đối chiếu label contract với instrument/OTel/Collector/Prometheus scrape labels và dùng query runtime.

### 11.2. Lỗi unit và ngưỡng

Rule:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_milliseconds_bucket[5m])
  )
) > 0.5
```

Nếu metric đo **mili giây**, ngưỡng `0.5` nghĩa là **nửa mili giây**, không phải 500ms hay 0,5 giây. Rule vẫn parse đúng; lỗi thuộc contract unit/threshold. Unit test phải có buckets/samples ở những giá trị biên thực tế, và reviewer cần xác nhận unit.

### 11.3. Missing data khác `up=0`

Khi ServiceMonitor bị selector loại, target biến mất khỏi discovery, series `up{job="checkout"}` có thể stale/vắng. Alert `up == 0` sẽ không còn match target ấy. Một query `absent(up{job="checkout"})` giúp phát hiện **cả job không có series** nhưng không tự nhận diện missing từng instance nếu job còn targets khác.

Trong CI, nên tạo fixture cho **discovery-missing** và trong runtime giám sát target counts/expected inventory.

### 11.4. Rules có nhưng chưa được load

Một file `checkout.rules.yml` pass `promtool check rules`, nhưng file ấy:

- Không được `rule_files` tham chiếu.
- Không match glob trong config.
- Không được mount vào container.
- Bị Prometheus Operator `ruleSelector/ruleNamespaceSelector` loại.
- Đã được sửa trong Git nhưng chưa sync/reconcile/reload.

Khi đó **không có rule tương ứng** trong runtime. Cần kiểm tra `/api/v1/rules` và `prometheus_config_last_reload_successful`.

### 11.5. Rule load được nhưng evaluation fail

Runtime query có thể lỗi do:

- Vector matching one-to-many/many-to-many với labels thực không giống fixture.
- Query chạm `--query.max-samples`, query cost/time limits.
- Không đủ memory, timeout, slow TSDB/disk.
- Native histogram/float sample mix khi functions không hỗ trợ.
- Remote backend thiếu dữ liệu hoặc độ trễ ingest.

`promtool check rules` là **static validation**, không thay thế theo dõi `prometheus_rule_evaluation_failures_total` hoặc `prometheus_rule_group_iterations_missed_total`.

### 11.6. Alert firing nhưng không gửi được notification

Ngay cả khi `promtool test rules` chứng minh alert firing với labels/annotations đúng, nó không test:

- Alertmanager endpoint discovery/TLS/auth.
- Routing, grouping, inhibit, silence và receivers.
- Token/webhook/email/PagerDuty/Slack credential và đường mạng.
- Chính sách gửi thông báo theo severity/team.

Cần một **integration test về alert delivery** trong môi trường được phép, không dùng test giả lập như bằng chứng production pager chắc chắn sẽ reo.

### 11.7. Rule có syntax hợp lệ nhưng hiệu năng không phù hợp

```promql
sum by (pod, route, status) (
  rate(http_requests_total[30d])
)
```

có thể parse hợp lệ nhưng đắt khi query hàng triệu series và 30 ngày dữ liệu. `promtool check rules` không benchmark query cost trên TSDB production; cần đo scope, selectors, runtime query duration, samples loaded, resource requests/limits và recording rules.

## 12. Những công cụ kiểm tra liên quan — dùng đúng mục đích

### 12.1. `promtool check web-config`

Prometheus có thể dùng file `web.yml` cho TLS/auth. Kiểm tra riêng:

```bash
promtool check web-config web.yml
```

Ví dụ cấu trúc ý tưởng:

```yaml
tls_server_config:
  cert_file: /etc/prometheus/tls/tls.crt
  key_file: /etc/prometheus/tls/tls.key
```

Nội dung phải hợp schema và các files phải tồn tại/phù hợp ở môi trường test. `check config` chỉ xác minh server config mà nó được giao; không mặc định nó đã kiểm tra mọi file TLS/web auth độc lập.

Không dùng certificate/private key production thật trong CI không được cấp quyền. Thay bằng cert/test secret có policy phù hợp, và xác minh mounts/rotation ở runtime.

### 12.2. `promtool check metrics`

Đầu vào là **Prometheus/OpenMetrics exposition text** trên stdin, không phải `prometheus.yml` và không phải `groups:` rule YAML.

```bash
cat sample.prom | promtool check metrics
```

Nếu có endpoint exporter lab được phép:

```bash
curl -fsS 'http://127.0.0.1:9100/metrics' \
  | promtool check metrics --extended
```

Flags hiện hành như `--extended` giúp thêm phân tích liên quan cardinality và `--lint=none` bỏ metric lint tùy policy. Nếu dùng pipe trong shell, bật `set -o pipefail` (với Bash hỗ trợ) để không coi `curl` thất bại nhưng cuối pipeline tình cờ trả mã 0 là bài kiểm tra thành công.

**Khác biệt:** `check metrics` kiểm tra **exposition của exporter**, không xác minh PromQL rule expression. Với native histogram/protocol khác, cần công cụ và content negotiation phù hợp.

### 12.3. `promtool check service-discovery`

```bash
promtool check service-discovery --timeout=30s prometheus.yml checkout
```

Lệnh cho job named `checkout` có thể thực hiện discovery và báo targets/labels/relabeling theo config. Đây **không phải purely offline syntax check**: một Kubernetes/EC2/Consul service-discovery plugin có thể gọi API và đòi network/credentials. Tránh chạy trên cloud production không được cấp quyền, vì nó có thể truy cập tài nguyên thật.

Nó bổ sung cho `check config` khi cần kiểm tra target relabeling; vẫn **không đảm bảo exporter endpoint HTTP 200 hoặc metrics chính xác**.

### 12.4. `promtool check healthy` và `check ready`

```bash
promtool check healthy --url=http://127.0.0.1:9090
promtool check ready --url=http://127.0.0.1:9090
```

Đây là **HTTP requests tới server đang chạy** (health/readiness), không phải validation file. Nếu server yêu cầu TLS/auth, dùng HTTP client config của promtool:

```bash
promtool check ready \
  --url=https://prometheus.internal.example.org \
  --http.config.file=client-http.yml
```

Không nhét token thật vào command line/logs; dùng file cấu hình client bảo vệ đúng quyền. `healthy/ready` thành công **không chứng minh** các rule groups đều healthy hoặc Checkout targets UP.

### 12.5. `promtool query instant/range` là smoke test dữ liệu runtime

```bash
promtool query instant \
  http://127.0.0.1:9090 \
  'up{job="checkout"}'
```

```bash
promtool query instant \
  http://127.0.0.1:9090 \
  'job:up:sum{job="checkout"}'
```

Các lệnh này **có gọi Prometheus API** và cần quyền read; với production nên scope hẹp. Không thay thế fixture unit test vì kết quả phụ thuộc dữ liệu tại thời điểm đang kiểm tra.

### 12.6. Không chạy những lệnh có tác dụng ghi khi chỉ được giao kiểm tra

`promtool` còn có commands như `push metrics`, `tsdb create-blocks-from rules` hoặc `tsdb bench write`. Đây **không phải** các bước mặc định của bài “check config/rules”, và có thể ghi dữ liệu hoặc tạo workload. Không dùng chúng để chứng minh validation đã pass, đặc biệt trên live TSDB hoặc remote backend không được phép.

## 13. Khi dùng Prometheus Operator, Helm và Kubernetes

### 13.1. PrometheusRule CR không phải standalone rule file

Trong Kubernetes, một `PrometheusRule` thường có:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-rules
  namespace: apps
  labels:
    monitoring-team: platform
spec:
  groups:
    - name: checkout-health
      rules:
        - alert: CheckoutTargetDown
          expr: up{job="checkout"} == 0
          for: 2m
          labels:
            severity: page
```

**Không chạy:**

```bash
promtool check rules prometheusrule-cr.yml
```

rồi mong nó hiểu toàn bộ Kubernetes manifest. `promtool check rules` cần root `groups:`, trong khi CR chứa `groups` **bên dưới `spec`** và metadata/API version bên ngoài. Phải:

1. Xác minh Kubernetes CRD/schema riêng.
2. Trích xuất hoặc render đúng `spec.groups` thành **standalone rules file**.
3. Chạy `promtool check rules` trên rules file được trích.
4. Thực hiện `promtool test rules` bằng fixture có test cases tương ứng.
5. Sau deploy, kiểm tra Operator đã **chọn** PrometheusRule CR và Prometheus runtime đã **nạp** các rules.

### 13.2. Ví dụ chuyển một CR sang rules file để kiểm tra (lab)

Trên một bản manifest JSON/YAML đã được phép đọc, dùng công cụ như `yq` hoặc `jq` để trích nội dung:

```bash
# Ví dụ với tài nguyên có sẵn trên cluster lab.
# JSON output mang cùng các trường trong spec; jq giữ lại nhóm rules.
kubectl -n apps get prometheusrule checkout-rules -o json \
  | jq '{groups: .spec.groups}' \
  > checkout.rules.json

# Prometheus YAML parser có thể đọc JSON hợp lệ vì JSON là tập con của YAML.
promtool check rules checkout.rules.json
```

**Đây là lệnh minh họa ngoài workspace bài học**, không thực thi trong nhiệm vụ này. Nếu CI không truy cập cluster, hãy render Helm/GitOps manifest và trích `.spec.groups` ở **build artifacts** thay vì truy cập live CR. Không chuyển cả `metadata` hay `apiVersion` vào rule file vì đó là cấu trúc khác.

### 13.3. `Prometheus` CR chọn rule bằng selector

Ví dụ:

```yaml
spec:
  ruleSelector:
    matchLabels:
      monitoring-team: platform
  ruleNamespaceSelector:
    matchLabels:
      observability: enabled
```

Lưu ý:

- `ruleSelector` chọn **metadata.labels của PrometheusRule object**.
- `ruleNamespaceSelector` chọn **metadata.labels của namespace chứa PrometheusRule object**.
- Nếu một trong hai không match, file/CR có thể hợp lệ nhưng Prometheus **không nhận rule**.
- Prometheus Operator còn bị giới hạn bởi namespace watch scope/RBAC của controller.

Đây không phải lỗi mà `promtool check rules` trên standalone groups có thể phát hiện. Phải đối chiếu CR selector, namespace labels, Operator events/logs, generated config và `/api/v1/rules`.

### 13.4. Helm values khác Prometheus server config

Một Helm values fragment:

```yaml
prometheus:
  prometheusSpec:
    ruleSelector:
      matchLabels:
        release: monitoring-stack
```

không phải file `prometheus.yml` hợp lệ cho `promtool check config`. `prometheus.prometheusSpec.ruleSelector` thuộc schema của chart, sau render sẽ sinh custom resource được Operator xử lý.

Pipeline phù hợp:

```text
Helm values / GitOps templates
       ↓ render
Prometheus/PrometheusRule/ServiceMonitor CRs
       ↓ API/CRD validation + select
Operator reconciliation
       ↓ generated config/rule files
Prometheus runtime
       ↓ query + rule health
```

**Không kết luận** “Helm lint PASS” là “PromQL rule logic PASS”, và cũng không nói “promtool check rules PASS” nghĩa “PrometheusRule đã được chọn”.

### 13.5. Ghi nhớ ba tầng xác minh sau rollout

| Tầng | Kiểm tra |
| --- | --- |
| **Nguồn Git/Helm** | Values và rendered CR có đúng labels, namespace, groups? |
| **Operator/Kubernetes** | Prometheus CR selectors match? Operator reconcile? StatefulSet/Secrets được cập nhật? |
| **Prometheus runtime** | `/api/v1/status/config`, `/api/v1/rules`, `prometheus_config_last_reload_successful`, targets/data? |

Một CR được lưu trong Kubernetes API **không đủ bằng chứng** để bảo đảm rule đang firing.

## 14. Thiết kế CI/CD: fail sớm, fail rõ lý do, không deploy từ config chưa test

### 14.1. Chuỗi kiểm tra khuyến nghị

```mermaid
flowchart TD
    PR["Pull request / changed config"] --> RENDER["Render templates + linked files"]
    RENDER --> CONF["promtool check config<br/>--lint=all --lint-fatal"]
    RENDER --> RULES["promtool check rules<br/>--lint=all --lint-fatal"]
    RULES --> UNIT["promtool test rules<br/>synthetic fixtures"]
    CONF --> GATE{"All checks PASS?"}
    UNIT --> GATE
    GATE -->|Không| FIX["Block merge/deploy<br/>error report + owner"]
    GATE -->|Có| REVIEW["Review labels, thresholds,<br/>cardinality, permissions"]
    REVIEW --> DEP["Deploy/reload qua owner"]
    DEP --> VERIFY["Check live rules, targets,<br/>evaluation failures, alert delivery"]
```

### 14.2. Bash stage mẫu

Ví dụ **script chỉ để minh họa**, giả định đã có 3 fixture files của mục 4/8 trong thư mục `monitoring/`:

```bash
#!/usr/bin/env bash
set -euo pipefail

cd monitoring

# Nên pin promtool cùng version server đích.
promtool --version

# Kiểm tra rule file trực tiếp, lint là điều kiện chặn.
promtool check rules \
  --lint=all \
  --lint-fatal \
  rules/checkout.rules.yml

# Kiểm tra config server VÀ các rule_files tham chiếu.
promtool check config \
  --lint=all \
  --lint-fatal \
  prometheus.yml

# Kiểm thử logic trên samples do fixture cung cấp.
promtool test rules tests/checkout.test.yml
```

Lệnh không reload server hay deploy; nó chỉ xác minh các artifacts được cung cấp. `set -euo pipefail` giúp pipeline dừng khi một bước trả non-zero, kể cả bước trong pipe. Nếu script chạy từ thư mục khác, điều chỉnh `cd` theo chính layout CI.

### 14.3. Vì sao thứ tự này hữu ích?

1. **Render/collect files trước**: thiếu file/path sẽ không bị che bởi template source chưa đúng.
2. **Check rules**: trả lỗi ở đúng rules file, message cụ thể cho tác giả.
3. **Check config**: xác minh server config và quan hệ tham chiếu khi files có mặt.
4. **Test rules**: xác minh nghiệp vụ, đủ samples và expected outputs.
5. **Review & deploy**: không để “validation green” là phê duyệt tự động cho mọi critical alert.
6. **Verify runtime**: xem dữ liệu/thông báo thực sự hoạt động.

### 14.4. Pin binary version và kiểm chứng nguồn tải

CI nên dùng:

- Phiên bản `promtool` đã được phê duyệt, ưu tiên khớp Prometheus target.
- Binary/image từ nguồn tin cậy, có digest/checksum/signature policy.
- Linux/Windows/macOS architecture phù hợp, tránh lẫn binary trong PATH.
- Không tự download “latest” mỗi lần chạy vì khả năng thay schema/lint khác giữa các lần build.
- Khi nâng version, xem changelog/feature flags và chạy lại fixture suite, đặc biệt các PromQL functions mới hoặc UTF-8 names.

Một rule dùng tính năng PromQL experimental có thể parse trên một `promtool` với `--enable-feature=...` nhưng **server đích không bật feature tương tự**. Không chỉ “kiểm tra trên máy người viết là được”.

### 14.5. Quản lý đường dẫn, globs và file coverage

Ví dụ `prometheus.yml`:

```yaml
rule_files:
  - rules/*.yml
```

Tình huống cần kiểm soát:

- **Glob rỗng** hoặc pattern không match artifacts đã render.
- File mới ở `rules/checkout.yaml` không match `rules/*.yml`.
- Một file được rename/move nhưng rule_files không cập nhật.
- Một rules file nằm trong release khác, không thuộc set mà CI check.
- Test fixture vẫn trỏ tới đường dẫn cũ.

Kiểm tra cú pháp của các files bạn truyền vào chưa chứng minh **mọi rule dự định chạy** đều được check. Hãy xây inventory expected rules/files và so rendered manifest, configured rule_files và actual runtime /rules.

### 14.6. GitHub Actions/GitLab CI chỉ là lớp orchestration

Một job CI có thể chạy các lệnh Bash bên trên trong container được pin version. Không cần phải cấp kubeconfig hay quyền production cho stage **static rule check/unit test**. Khi cần kiểm tra ServiceMonitor/PrometheusRule CRDs, dùng schema-validation tools và cluster/staging riêng có read-only quyền phù hợp.

**Tách quyền rõ ràng:** stage lint/unit tests không có secret/production deploy credentials; deploy stage chỉ chạy sau merge/approval theo organization policy.

### 14.7. Báo cáo máy đọc và lỗi chặn

Ở phiên bản `promtool` hiện hành, `promtool test` có option `--junit` để ghi kết quả unit tests ra JUnit XML, thuận tiện cho CI report. Kiểm tra `promtool test --help` để xác nhận vị trí flag/version.

Đừng parse mỗi chuỗi “SUCCESS” bằng `grep` làm điều kiện pass; exit codes tin cậy hơn. Với `--lint-fatal`, code `3` là failure đối với pipeline dù cú pháp file vẫn hợp lệ.

### 14.8. Có thể dùng mutation test để đánh giá độ mạnh test suite

Một cách học tập **trong bản sao fixture**:

- Thay `for: 2m` thành `for: 1m`.
- Đổi `sum by(job)` thành `sum by(instance)`.
- Đổi `expr: up == 0` thành `expr: up != 0`.
- Xóa label `severity` hoặc sửa template summary.

Nếu bộ `test rules` vẫn PASS sau khi bạn cố ý tạo sai khác nghiệp vụ rõ ràng, test suite đang **thiếu assertion**. Đây là kỹ thuật kiểm thử chất lượng fixtures, không phải lời khuyên chỉnh rule production để thử.

## 15. Reload an toàn và xác minh runtime sau khi kiểm tra

### 15.1. Cấu hình đúng syntax chưa tự được áp dụng

Prometheus có thể reload config/rules bằng cách được hỗ trợ, như gửi tín hiệu `SIGHUP` tới process hoặc request:

```http
POST /-/reload
```

Endpoint HTTP này chỉ sẵn khi server được bật `--web.enable-lifecycle`; không bật công khai để thuận tiện thử nghiệm vì đây là đường **thay đổi trạng thái**.

Với Prometheus Operator, controller/reloader sidecar thường quản lý sinh config và reload. **Không reload bằng tay trên production** nếu workflow thuộc GitOps/Operator, tránh race với reconciliation và vượt quyền quản trị.

### 15.2. Reload invalid config có ý nghĩa gì?

Tài liệu Prometheus mô tả: nếu cấu hình mới không well-formed, thay đổi **không được áp dụng**. Do vậy file trên disk/Git đã đổi không đủ chứng minh runtime đã đổi.

Sau rollout cần đối chiếu:

```http
GET /api/v1/status/config
GET /api/v1/rules
GET /api/v1/targets
GET /api/v1/alerts
```

Và Prometheus internal metrics như:

```promql
prometheus_config_last_reload_successful
```

```promql
prometheus_config_last_reload_success_timestamp_seconds
```

Một lần reload thành công vẫn **không chứng minh** metrics đã ingest đúng: exporter may be DOWN, ServiceMonitor selector có thể không chọn job, hoặc query schema đã thay đổi.

### 15.3. Rule evaluation health sau deploy

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[15m])
```

Đây là hai signals của engine về evaluation failures và missed rule-group iterations. Tên metric/labels cần xác minh theo phiên bản và scrape self-monitoring config; nếu vector rỗng vì không scrape Prometheus itself, không tự coi là 0 lỗi.

### 15.4. Alertmanager là một phần nghiệm thu riêng

Sau khi `/api/v1/rules` hiển thị alert rule loaded và `/api/v1/alerts` cho thấy firing:

- Kiểm tra Alertmanager targets kết nối được không.
- Đối chiếu labels `severity/team/cluster` dùng trong routing/grouping.
- Kiểm tra silence, inhibit, grouping delay và receiver.
- Dùng test notification trong staging theo quy trình được phê duyệt.

Một unit-test fixture có thể chứng minh annotation **render như dự kiến**, nhưng không chứng minh receiver Slack/email/PagerDuty nhận thông báo.

### 15.5. Checklist ba dạng PASS

| Trạng thái | Có bằng chứng gì? | Chưa có nghĩa gì? |
| --- | --- | --- |
| `STATIC_PASS` | `check config/rules` thành công | Không khẳng định data/alert thực |
| `UNIT_PASS` | `test rules` khớp samples/expected alerts | Không khẳng định exporter runtime cùng schema |
| `RUNTIME_PASS` | Rules loaded/healthy, targets và queries có data | Chưa đủ chứng minh notification delivery |

Chỉ coi **end-to-end monitoring đạt** khi có thêm đường Alertmanager và dashboard/SLO verification phù hợp.

## 16. Runbook phân tầng: đọc lỗi của promtool và tìm đúng nguyên nhân

Một bộ lệnh kiểm tra có thể fail ở nhiều tầng: binary/schema khác version, YAML indentation, path tham chiếu sai, parser PromQL, lint duplicate rules, fixture thiếu mẫu hoặc runtime không nạp được rule. Hãy gỡ theo thứ tự từ **đầu vào file → lệnh → biểu thức → kết quả kỳ vọng → runtime**, thay vì sửa ngẫu nhiên tất cả.

```mermaid
flowchart TD
    A["PR/config/rules test FAILED"] --> B{"promtool --version đúng<br/>với target server?"}
    B -->|Không| V["Pin tool version<br/>và kiểm tra CLI flags/schema"]
    B -->|Có| C{"check config PASS?"}
    C -->|Không| D["YAML/schema, timeouts,<br/>rule_files, relative paths"]
    C -->|Có| E{"check rules PASS?"}
    E -->|Không| F["groups/rules shape,<br/>PromQL parse/type, duplicate lint"]
    E -->|Có| G{"test rules PASS?"}
    G -->|Không| H["Fixture sample times,<br/>for/pending, labels, expected"]
    G -->|Có| I["Deploy/reload sau approval"]
    I --> J{"Runtime rules/targets<br/>data/alerts đúng?"}
    J -->|Không| K["Operator selectors/reload,<br/>metric labels, PromQL, Alertmanager"]
    J -->|Có| L["Evidence/approval:<br/>monitoring tested"]
```

### 16.1. Lỗi: file config hợp lệ nhưng rule path không tồn tại

**Triệu chứng:** `promtool check config prometheus.yml` không tìm thấy `rules/checkout.rules.yml`.

**Chẩn đoán:**

1. Đọc file config đúng đang được truyền vào lệnh.
2. Đối chiếu `rule_files` pattern với đường dẫn files đã render.
3. Xác minh directory của config file và quy tắc resolve path.
4. Nếu nằm trong Docker/Kubernetes, xác minh volume mounts đúng trong filesystem **container**, không chỉ trên laptop.
5. Tránh dùng `--syntax-only` để “sửa” missing-file failure: nó chỉ bỏ qua việc kiểm tra dependency.

### 16.2. Lỗi: unknown field hoặc unsupported feature

**Triệu chứng:** một field Prometheus mới bị `promtool` cũ từ chối.

**Chẩn đoán:**

- So `promtool --version` với Prometheus target version.
- Kiểm tra key đúng vị trí server config hay đã vô tình copy Helm/Operator CR field vào file server.
- Kiểm tra feature flags và version-gated options (native histogram, PromQL experimental functions).
- Không dùng `--ignore-unknown-fields` như cách chung để bỏ unknown fields trong config production.

**Quy tắc:** nâng binary/feature phải do operator/platform owner review; không rewrite schema âm thầm chỉ để CI xanh.

### 16.3. Lỗi: YAML parse error dù expression có vẻ đúng

Ví dụ:

```yaml
groups:
  - name: checkout
    rules:
      - alert: CheckoutDown
        expr: up{job="checkout"} == 0
        annotations:
          summary: "Host {{ $labels.instance }} down
```

Chuỗi YAML thiếu dấu đóng. Lệnh có thể fail **trước khi PromQL parser** được gọi. Đóng quotes hoặc dùng single quotes/block scalar `|`:

```yaml
annotations:
  summary: 'Host {{ $labels.instance }} down'
```

Tránh copy lỗi parser ở dòng cuối lên thành “sai alertname” nếu root cause là chuỗi chưa đóng.

### 16.4. Lỗi: PromQL function có kiểu đầu vào không hợp lệ

```promql
rate(http_requests_total)
```

Phải là range vector:

```promql
rate(http_requests_total[5m])
```

Một error type-check khác:

```promql
sum_over_time(rate(http_requests_total[5m]))
```

vì `sum_over_time` đòi range vector, còn `rate(...)` trả instant vector. Muốn tính tiếp theo thời gian, có thể cần subquery với phân giải:

```promql
sum_over_time(
  rate(http_requests_total[5m])[1h:1m]
)
```

Tuy nhiên subquery có thể rất đắt, nên phải đánh giá semantics/cost. **Mục tiêu ở đây là phân biệt parser/type errors, không khuyến nghị mọi alert dùng nested subquery.**

### 16.5. Lỗi lint duplicate rule nhưng syntax vẫn hợp lệ

Đọc:

```text
lint: duplicate rule ...
```

Rà soát các recording rules có cùng name và effective labels. Dù expr khác, output series có thể collide. **Không chỉ thêm suffix tùy tiện** nếu dashboard/remote write đang phụ thuộc recording rule name cũ; cần migration contract và owner.

### 16.6. Lỗi unit test: expected alert firing sớm hơn

Một alert:

```yaml
expr: up{job="checkout"} == 0
for: 2m
```

Input bắt đầu `up=0` tại 2m. Nếu expected `exp_alerts` có alert ở 3m, unit test fail là **đúng**: alert mới pending 1 phút. Hãy dùng timeline mốc evaluation cụ thể, không sửa `for` chỉ để test xanh nếu SLO thực yêu cầu đủ 2 phút.

### 16.7. Lỗi unit test: labels/annotations khác expected

Nếu rule thêm:

```yaml
labels:
  severity: page
  team: checkout
```

nhưng `exp_labels` chỉ có `job/instance`, có thể báo mismatch. Hãy kiểm tra:

- Labels từ source sample được giữ/truyền qua query operator thế nào?
- Labels do rule ghi đè/thêm?
- `alertname` có được kiểm tra ở field riêng không?
- Template dùng `$labels.instance` có tồn tại không?

Không xóa `severity/team` khỏi alert để làm test pass nếu Alertmanager cần chúng để route.

### 16.8. Lỗi unit test: expected recording rule trống

Fixture khai:

```yaml
series: 'up{job="checkout-api"}'
```

nhưng expr:

```promql
sum by (job) (up{job="checkout"})
```

không match. Hãy sửa **test input hoặc contract production** theo nhãn thực, không coi query rỗng là lỗi promtool.

### 16.9. Lỗi sau deploy: /rules không thấy rule dù unit test PASS

Đây thường là **deployment/selection issue**:

- `rule_files` của Prometheus server không match file.
- Files không được mount đúng.
- GitOps/Helm chưa sync.
- Operator `ruleSelector/ruleNamespaceSelector` không chọn CR.
- Config reloader chưa nạp hoặc reject.

Kiểm tra `/api/v1/status/config`, `/api/v1/rules`, Operator logs và internal reload metric. Đừng viết thêm unit tests giả cho một rule **chưa được deploy**.

### 16.10. Lỗi runtime: rule health BAD nhưng static/unit tests PASS

Nguyên nhân có thể là data cardinality vượt fixture, query matching duplicate, TSDB timeout, NaN/mixed histogram samples hoặc quota. Xem:

```http
GET /api/v1/rules
```

và:

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

Giảm phạm vi query, kiểm tra metric schema/labels thực và alert dependencies. Static validation không thay capacity test.

### 16.11. Lỗi runtime: test alert firing, notification không đến

Kiểm tra riêng Alertmanager target config, routing/inhibition/silence, receiver credential, network và delivery logs. Không đổi PromQL rule đúng để bù cho lỗi Alertmanager routing.

### 16.12. Ma trận xử lý nhanh

| Triệu chứng | Nơi xảy ra | Ưu tiên điều tra | Điều không nên làm |
| --- | --- | --- | --- |
| YAML parse error | Static | Quotes, indentation, list/map | Thêm `--ignore-unknown-fields` bừa bãi |
| Unknown config field | Schema/version | Binary version, field location | Bỏ strict validation |
| Missing rule file | Path/mount | Config dir, glob, CI artifacts | Dùng `--syntax-only` làm PASS cuối |
| Invalid PromQL call | Parser/type | Range/instant types, parentheses | Sửa metric name tùy tiện |
| Duplicate recording rule | Lint | Name + effective labels | Chấp nhận vì YAML hợp lệ |
| Alert firing sai mốc | Unit | `for`, evaluation interval, sample timeline | Gắn expected theo cảm tính |
| Annotation mismatch | Unit | Label contract, template | Xóa route labels |
| Test fixture vắng dữ liệu | Unit | Input series labels, values, times | Tạo zero series để che missing |
| Rule CR không được chọn | Operator | Rule selectors, namespace labels | Chỉnh StatefulSet trực tiếp |
| Rule runtime evaluation fail | Engine | Real labels/cardinality, limits, TSDB | Chỉ chạy check syntax lại |
| Target DOWN | Data plane | Targets API, exporter, TLS/timeout | Coi lint rules là kiểm tra scrape |
| Alert firing không notify | Alertmanager | Route, silence, receiver, network | Coi promtool unit test là paging test |

## 17. Case study: “Promtool xanh nhưng Checkout không có alert”

### 17.1. Bối cảnh

Một nhóm Checkout chuyển sang Prometheus Operator. Merge request chứa:

```text
Helm values cập nhật
PrometheusRule CR mới checkout-rules
ServiceMonitor checkout-api
PromQL alert CheckoutDown (for: 2m)
Unit test promtool pass ở laptop
```

Sau rollout, Grafana báo Checkout target DOWN nhưng không có alert CheckoutDown trong Alertmanager.

### 17.2. Mốc A — Check rules đơn lẻ PASS

Rule nhóm Checkout:

```yaml
groups:
  - name: checkout-health
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: page
```

`promtool check rules` PASS vì file YAML/PromQL hợp lệ. `promtool test rules` PASS vì fixture có nhãn `job="checkout"` và `up=0` đủ lâu.

**Kết luận:** logic tương ứng với **fixture** đã ổn, nhưng chưa kiểm tra config/CR selector hoặc thực tế nhãn job.

### 17.3. Mốc B — PrometheusRule CR không được chọn

Prometheus CR:

```yaml
spec:
  ruleSelector:
    matchLabels:
      monitoring-team: platform
  ruleNamespaceSelector:
    matchLabels:
      observability: enabled
```

PrometheusRule CR:

```yaml
metadata:
  name: checkout-rules
  namespace: apps
  labels:
    monitoring-team: checkout
```

Vì object label `monitoring-team=checkout` không match `platform`, Operator **không chọn rule**. Ngoài ra, namespace `apps` cũng cần label `observability=enabled` theo CR selector.

**Cách xác minh:** so labels của CR và namespace, xem generated config/rule files, `/api/v1/rules`. Nếu rule không có ở runtime, Alertmanager không thể nhận alert này cho dù logic fixture PASS.

### 17.4. Mốc C — Sau khi rule được chọn, expression vẫn rỗng

Sau sửa selector đúng policy, rule xuất hiện ở `/api/v1/rules` nhưng không bao giờ pending. Kiểm tra query:

```promql
up{job="checkout"}
```

trả rỗng, trong khi:

```promql
up{job="shop/checkout-api"}
```

trả các instances. Lý do là đường OpenTelemetry/ServiceMonitor đã chuẩn hóa job identity thành `shop/checkout-api`, khác fixture `checkout`. Đây là **lỗi contract nhãn** không được `check rules` phát hiện.

**Sửa đúng:** thống nhất label contract và có test fixtures phản ánh sản xuất, sửa PromQL rule có review, không đổi nhãn Scrape một cách tùy tiện nếu nhiều dashboards đang phụ thuộc chúng.

### 17.5. Mốc D — Alert firing nhưng Alertmanager vẫn không notify

Sau sửa selector, expression và chờ đủ `for: 2m`, `/api/v1/alerts` cho thấy alert firing. Tuy nhiên Alertmanager route chỉ nhận `team="platform"`, còn alert chưa có label `team` hoặc là `team="checkout"`.

**Hướng xử lý:** review Alertmanager routing/labels và test receiver trong staging, không sửa mức ngưỡng `for` hay dùng `rate()` khác khi logic rule đã đúng.

### 17.6. Kết luận case study

| Tầng | Evidence | Trạng thái |
| --- | --- | --- |
| Static rule YAML/PromQL | `promtool check rules` | PASS |
| Fixture logic | `promtool test rules` | PASS |
| Kubernetes object selection | Operator selector/namespace match | FAIL ban đầu |
| Runtime PromQL label contract | `up{job="checkout"}` | FAIL ban đầu |
| Rule loaded/firing | `/api/v1/rules`, `/alerts` | PASS sau fix |
| Delivery | Alertmanager route/receiver | FAIL cho tới khi sửa |

Đây là chuỗi **tình huống mô phỏng**; không có lời khẳng định đã chạy trên cluster thật. Bài học: một chiến lược test tốt có **nhiều tầng và bằng chứng cho từng tầng**, không dùng một dấu xanh của promtool để thay thế toàn bộ kiểm thử giám sát.

## 18. Lab có kiểm soát: từ ba file YAML tới biên bản kiểm thử

**Mục tiêu:** người học tự tổ chức một bộ fixture `prometheus.yml`, `rules/checkout.rules.yml` và `tests/checkout.test.yml` từ nội dung các mục 4 và 8; dùng `promtool` để kiểm tra offline trên **workspace lab được phép**. Các câu lệnh runtime chỉ thực hiện khi có Prometheus staging đã được cấp quyền đọc. Trong nhiệm vụ viết tài liệu này, **không tạo thêm files trên máy người dùng và không chạy các lệnh test**.

### 18.1. Điều kiện và nguyên tắc an toàn

Giả định có:

```text
promtool binary trong PATH
Prometheus version đích đã biết
Thư mục lab riêng monitoring/
  prometheus.yml
  rules/checkout.rules.yml
  tests/checkout.test.yml
Không trỏ vào Prometheus production TSDB path
Không sử dụng credentials/Secrets thật trong fixture
Không yêu cầu quyền deploy để chạy static/unit tests
```

Nếu không có binary hay quyền tạo files trong lab, thực hiện bài theo **phân tích văn bản** và ghi `NOT TESTED` cho runtime, không tự công bố PASS.

### 18.2. Bước 1 — Ghi phiên bản và xác nhận CLI

```bash
promtool --version
promtool check config --help
promtool check rules --help
promtool test rules --help
```

Ghi version/architecture. Nếu version quá cũ không hỗ trợ flag mới, không sửa bài test bằng cách loại bỏ semantics quan trọng: tìm phiên bản đã được platform owner phê duyệt tương thích với server.

### 18.3. Bước 2 — Tạo/đối chiếu file config trong lab

Sao chép **mục 4.1** vào `monitoring/prometheus.yml` trong môi trường lab, không vào đường dẫn production. Xác minh:

- Có `global.scrape_interval`, `scrape_timeout`, `evaluation_interval` hợp lệ.
- Có `rule_files: [rules/checkout.rules.yml]`.
- Có một `scrape_configs` job tên `checkout`.
- Placeholder target không chứa token/secret nội bộ.

Không cần chạy một Prometheus process để làm bước này.

### 18.4. Bước 3 — Tạo/đối chiếu rule file

Sao chép **mục 8.2** vào `monitoring/rules/checkout.rules.yml`. Kiểm tra:

```text
groups: checkout-health
group interval: 1m
record: job:up:sum
alert: CheckoutTargetDown
expr: up{job="checkout"} == 0
for: 2m
labels: severity=page, team=checkout
annotation: summary có template $labels.instance
```

Ghi rõ rule file có root `groups`, không chứa Kubernetes `apiVersion/kind/metadata/spec`.

### 18.5. Bước 4 — Tạo/đối chiếu fixture

Sao chép **mục 8.3** vào `monitoring/tests/checkout.test.yml`:

```yaml
rule_files:
  - ../rules/checkout.rules.yml
```

Đối chiếu `input_series` cho hai instances và expected `promql_expr_test/alert_rule_test`. Không thay đường dẫn thành `rules/checkout.rules.yml` khi fixture nằm trong thư mục `tests/`.

### 18.6. Bước 5 — Check cấu hình server

```bash
cd monitoring
promtool check config prometheus.yml
```

Tiêu chí: exit code 0 và không có lỗi missing referenced rule files. Nếu fail, sửa đúng file/schema/path; không thêm `--syntax-only` rồi coi đó là PASS cuối.

### 18.7. Bước 6 — Check rule file

```bash
promtool check rules rules/checkout.rules.yml
```

Tiêu chí: exit code 0. So output rule count với dự kiến **1 recording + 1 alert = 2 rules** trong bộ fixture chính.

### 18.8. Bước 7 — Bật lint như gate

```bash
promtool check config --lint=all --lint-fatal prometheus.yml
promtool check rules --lint=all --lint-fatal rules/checkout.rules.yml
```

Tiêu chí: cả hai trả code 0. Nếu có warning/lint fatal, xác định duplicate rules hoặc interval issue thay vì bỏ lint trên production.

### 18.9. Bước 8 — Unit test

```bash
promtool test rules tests/checkout.test.yml
```

Tiêu chí:

- Recording rule cho output 2 ở 0m, 1 ở 3m, 2 ở 6m.
- Alert không firing ở 3m.
- Alert firing ở 4m với đúng `job/instance/severity/team` và summary.
- Alert không firing ở 6m.

Nếu kết quả khác, đọc stdout/stderr, tính lại timeline/fixture và kiểm tra version. Không tự cập nhật expected theo actual một cách vô thức, vì điều đó có thể che lỗi logic.

### 18.10. Bước 9 — Kiểm tra negative case bằng bản sao fixture

**Chỉ trong bản sao lab**, đổi `for: 2m` thành `for: 1m`, rồi chạy lại unit test với expected giữ nguyên.

Kỳ vọng: bộ test phải phát hiện sự khác biệt (alert firing sớm hơn). Sau đó khôi phục rule về `2m` và xác minh PASS. Đây là **mutation test có chủ đích**, không chỉnh live rules hoặc gỡ alert production.

Nếu test suite không fail, đánh giá lại coverage: có assertion nào về non-firing trước `for` không?

### 18.11. Bước 10 — Kiểm tra missing/stale trên giấy

Fixture:

```yaml
input_series:
  - series: 'up{job="checkout",instance="checkout-1"}'
    values: '1 0 stale _ 1'
```

Với `for: 2m`, hãy dự đoán tại 3m có firing không. **Đáp án:** không, vì chuỗi không liên tục trả `up=0` đủ 2 phút; marker stale và missing khiến expression không còn match.

Nếu lab có binary, đưa case này thành test group riêng trước khi mở rộng rules.

### 18.12. Bước 11 — Kiểm tra lỗi parse bằng bản sao

Trong một **bản sao riêng** của rule file lab, sửa expression thành:

```promql
rate(http_requests_total[5m)
```

Chạy `promtool check rules` trên bản sao và ghi expected **non-zero exit code**. Khôi phục file lab sau khi kiểm tra. Không đưa file lỗi này vào branch production hoặc sửa file được người khác đang dùng.

### 18.13. Bước 12 — Kiểm tra referenced file và syntax-only khác nhau

Trong **bản sao config lab**, đặt `rule_files` trỏ tới một tên không tồn tại. So:

```bash
promtool check config --syntax-only prometheus-copy.yml
promtool check config prometheus-copy.yml
```

Kỳ vọng: syntax-only có thể pass vì bỏ kiểm tra referenced contents, trong khi full validation phát hiện thiếu file. **Không** xóa file thật và không sửa config production nhằm thử case này.

### 18.14. Bước 13 — Kiểm tra readiness và runtime nếu có staging

Nếu có endpoint staging đã được cấp quyền đọc:

```bash
promtool check ready --url=http://127.0.0.1:9090
promtool query instant http://127.0.0.1:9090 'up{job="checkout"}'
promtool query instant http://127.0.0.1:9090 'job:up:sum{job="checkout"}'
```

Readiness và PromQL data phụ thuộc runtime. Nếu không có staging, ghi **NOT TESTED** cho bước này; không dùng placeholder hostname để thử trên mạng công ty ngoài scope.

### 18.15. Bước 14 — Kiểm tra rule load và error

Trên Prometheus staging:

```http
GET /api/v1/rules
GET /api/v1/alerts
GET /api/v1/status/config
```

PromQL:

```promql
prometheus_config_last_reload_successful
```

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

Nếu unit test PASS nhưng runtime rule vắng, đi theo runbook selectors/mount/reload. Không kết luận Alertmanager đã nhận thông báo chỉ vì `/rules` có group.

### 18.16. Bước 15 — Ghi biên bản nghiệm thu

| Kiểm tra | Bằng chứng cần lưu | Trạng thái |
| --- | --- | --- |
| Tool version phù hợp | `promtool --version`, server version | PASS/FAIL/NOT TESTED |
| Config syntax/schema | `check config` exit code | PASS/FAIL |
| Referenced rules có đủ | Full check, file inventory | PASS/FAIL |
| Rule parser | `check rules` exit code | PASS/FAIL |
| Lint strict | `--lint=all --lint-fatal` | PASS/FAIL |
| Recording value | Fixture 0m/3m/6m | PASS/FAIL |
| Alert `for` timeline | Fixture 3m/4m/6m | PASS/FAIL |
| Alert labels/annotations | `exp_labels/exp_annotations` | PASS/FAIL |
| Negative/mutation coverage | Case sửa `for` có bị test bắt không? | PASS/FAIL/NOT TESTED |
| YAML parse negative | Bản sao expression lỗi có bị từ chối? | PASS/FAIL/NOT TESTED |
| Missing referenced file | Full check khác syntax-only | PASS/FAIL/NOT TESTED |
| Runtime config/rule load | HTTP APIs, reload metrics | PASS/FAIL/NOT TESTED |
| Target data có thật | `up` và expected metric labels | PASS/FAIL/NOT TESTED |
| Alert delivery | Alertmanager staging receiver | PASS/FAIL/NOT TESTED |
| Review/rollback owner | PR, test logs, approval | PASS/FAIL/NOT TESTED |

**Không điền PASS cho những lệnh chưa được chạy hoặc cluster chưa được kiểm chứng.** Các ví dụ trong bài là hướng dẫn học tập, không phải kết quả thực nghiệm tự động của người viết.

## 19. Chẩn đoán lỗi qua hai case đối chứng

### 19.1. Case A — promtool check config không tìm được rules

Nhóm Platform có:

```text
monitoring/
  prometheus.yml
  rules/checkout.rules.yml
  tests/checkout.test.yml
```

Trong `prometheus.yml`:

```yaml
rule_files:
  - rules/checkout.rules.yml
```

Người viết chuyển `prometheus.yml` sang thư mục `configs/` nhưng giữ nguyên `rule_files`. Giờ đường dẫn đã trở thành:

```text
monitoring/configs/rules/checkout.rules.yml
```

trong khi file thật vẫn ở:

```text
monitoring/rules/checkout.rules.yml
```

**Triệu chứng:** `promtool check config configs/prometheus.yml` fail vì không tìm được rules file. `--syntax-only` pass nhưng **không sửa vấn đề**.

**Giải pháp:** sửa `rule_files: ["../rules/checkout.rules.yml"]` nếu đúng policy, hoặc di chuyển/mount rules đến path mà config thực sẽ sử dụng. Sau đó chạy full check và unit tests.

### 19.2. Case B — check rules PASS nhưng alert `for` không firing

Alert:

```yaml
- alert: CheckoutDown
  expr: up{job="checkout"} == 0
  for: 5m
```

Input:

```text
t=0m: up=1
t=1m: up=0
t=2m: up=0
t=3m: up=0
t=4m: up=0
t=5m: up=1
```

**Kết quả:** khi expression đúng từ t=1m đến t=4m, mới chỉ 3 phút trôi qua; t=5m target UP nên không có alert firing sau đủ 5 phút. `check rules` không báo lỗi vì logic này hoàn toàn hợp cú pháp.

Nếu service owner kỳ vọng alert trong 3 phút, cần xem lại SLO và `for` — không phải sửa fixture để giả lập rằng alert đã firing. Nếu service owner muốn chống flapping, có thể thêm `keep_firing_for` nhưng phải test riêng. **Sự khác biệt giữa test syntax và test behavior là cốt lõi bài học**.

### 19.3. Kết quả rút ra

Case A là **lỗi packaging/path/deployment**; Case B là **lỗi kỳ vọng hoặc nghiệp vụ**. Cả hai đều có thể xuất hiện dù file YAML nhìn hợp lệ. Vì thế CI phải kết hợp full `check config`, `check rules`, `test rules`, review semantic và verification sau deploy.

## 20. Bài tập vận dụng có đáp án

### Bài 1 — Chọn đúng lệnh cho ba loại YAML

Có ba file: `prometheus.yml`, `rules/checkout.rules.yml`, `tests/checkout.test.yml`. Lệnh nào tương ứng?

**Đáp án:**

```bash
promtool check config prometheus.yml
promtool check rules rules/checkout.rules.yml
promtool test rules tests/checkout.test.yml
```

Không tráo ba loại file vì schema root lần lượt khác nhau.

### Bài 2 — Vì sao `promtool check config` cần chạy trước reload?

Một người sửa trực tiếp `prometheus.yml` rồi gửi `POST /-/reload`.

**Đáp án:** Nên kiểm tra bằng `promtool check config` trước vì lỗi YAML, schema, timeout và referenced rules có thể khiến reload không được áp dụng. Sau reload vẫn phải xem `prometheus_config_last_reload_successful` và `/api/v1/status/config`; lệnh check thành công **không tự reload** Prometheus.

### Bài 3 — Scrape timeout 20s với interval 15s

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 20s
```

**Đáp án:** Cấu hình không hợp lệ vì timeout lớn hơn interval. `promtool check config` có thể phát hiện. Sửa timeout ≤ 15s, có headroom cho exporter.

### Bài 4 — Global interval 30s, per-job interval 10s

```yaml
global:
  scrape_interval: 30s
scrape_configs:
  - job_name: checkout
    scrape_interval: 10s
    scrape_timeout: 20s
    static_configs:
      - targets: ['checkout:8080']
```

**Đáp án:** Vẫn không hợp lệ ở job `checkout` vì effective interval chỉ **10s**. Không đánh giá dựa vào global interval 30s.

### Bài 5 — Tại sao `--syntax-only` pass không đủ?

File `prometheus.yml` tham chiếu `rules/missing.rules.yml` không tồn tại.

**Đáp án:** `--syntax-only` bỏ kiểm tra nội dung/files được tham chiếu, nên có thể pass. Full `promtool check config prometheus.yml` mới kiểm tra liên kết tương ứng. Không dùng syntax-only làm gate duy nhất để deploy.

### Bài 6 — Lệnh `check rules` có cần Prometheus server đang chạy?

**Đáp án:** Không. Nó kiểm tra file YAML/PromQL offline bằng parser của `promtool`. Không scrape targets, không liên hệ Alertmanager và không cần TSDB production.

### Bài 7 — PromQL `rate(http_requests_total)`

Một alert rule chứa expression này. Lỗi gì?

**Đáp án:** `rate()` cần range vector, còn `http_requests_total` là instant vector. Sửa dạng `rate(http_requests_total[5m])` nếu metric thật là Counter cumulative. `check rules` có thể bắt type error, nhưng không thể biết exporter đang phát Gauge sai tên.

### Bài 8 — Duplicate rules nhưng PromQL đều hợp lệ

Hai rules cùng record name `job:up:sum`, một dùng `sum(up)`, một dùng `count(up)`.

**Đáp án:** Có rủi ro duplicate output name/labels và mâu thuẫn series. `promtool check rules --lint=duplicate-rules` hoặc `--lint=all` giúp phát hiện trong phạm vi file/rule set. Cần sửa naming/ownership hoặc điều kiện sản sinh series, không chỉ tắt lint.

### Bài 9 — `--lint-fatal` làm gì?

Một file parse tốt nhưng lint báo duplicate rule.

**Đáp án:** Với `--lint-fatal`, lint error khiến lệnh trả exit code `3` theo tài liệu CLI hiện hành. CI nên coi non-zero là fail, dù không phải lỗi YAML/parser code 1.

### Bài 10 — `--lint=none` có vô hiệu syntax validation không?

**Đáp án:** Không. Nó bỏ lint rules/scrape config (tùy command), nhưng vẫn kiểm tra cú pháp/schema chính. Không dùng nó để chữa một expression PromQL thiếu dấu ngoặc.

### Bài 11 — Test fixture dùng path sai

Cấu trúc:

```text
monitoring/rules/checkout.rules.yml
monitoring/tests/checkout.test.yml
```

Fixture chứa `rule_files: [rules/checkout.rules.yml]`.

**Đáp án:** Trong `tests/checkout.test.yml`, đường dẫn tương đối nên là `../rules/checkout.rules.yml` theo quy tắc unit-test loader hiện hành. Dùng path theo config server có thể báo missing rule file.

### Bài 12 — `'1x7'` là mấy mẫu?

**Đáp án:** Tám samples đều bằng 1. Quy tắc `axn` có mẫu đầu cộng n mẫu lặp. Với interval 1m, tương ứng 0m đến 7m.

### Bài 13 — `'0+10x3'` có các giá trị nào?

**Đáp án:** `0, 10, 20, 30` — bốn samples. `n=3` là **số lần tăng thêm**, không phải tổng số samples.

### Bài 14 — Alert `for: 2m` bắt đầu pending tại phút 2

Input `up=0` liên tục ở 2m, 3m, 4m, 5m. Phút nào alert lần đầu firing (giả định rule evaluation mỗi phút và không trễ)?

**Đáp án:** **4m**, vì t=2m là lần đầu true, t=3m mới pending một phút, t=4m đạt đủ 2 phút.

### Bài 15 — Vì sao test ở 3m có `exp_alerts: []`?

Một người nhìn thấy `up=0` và cho rằng phải có firing ngay.

**Đáp án:** `for: 2m` yêu cầu condition kéo dài đủ thời gian. 3m mới pending một phút trong fixture mục 8, nên danh sách **firing** alerts tại 3m rỗng. Đây là negative test hợp lệ, không phải thiếu expected.

### Bài 16 — Recording rule mong đợi gì ở phút 3?

Hai instances:

```text
t=3m: up{instance="checkout-1"} = 0
t=3m: up{instance="checkout-2"} = 1
```

Rule:

```promql
sum by (job) (up{job="checkout"})
```

**Đáp án:** `job:up:sum{job="checkout"} = 1` tại 3m. Output không còn label `instance` vì `sum by(job)` chỉ giữ `job`.

### Bài 17 — Test kỳ vọng thiếu `severity`

Alert rule thêm `severity: page` và `team: checkout`, test `exp_labels` chỉ có `job/instance`.

**Đáp án:** Test có thể fail do expected alert labels không khớp. Bổ sung `severity` và `team`, đồng thời kiểm tra các labels từ expression source. Không xóa route labels chỉ để test PASS.

### Bài 18 — Template annotation sử dụng một label vắng

Rule dùng:

```yaml
annotations:
  summary: 'Pod {{ $labels.pod }} down'
```

Expression chỉ giữ `job/instance`.

**Đáp án:** Template có thể render label không mong đợi/giá trị rỗng, hoặc sai thông báo. `check rules` có thể vẫn parse. Bổ sung unit test `exp_annotations` và sửa template sang một label bảo đảm tồn tại, ví dụ `$labels.instance` nếu phù hợp.

### Bài 19 — Series stale có bằng `up=0`?

Input:

```text
1 0 stale _ 1
```

**Đáp án:** Không. `stale` là staleness marker, `_` là missing sample, khác số 0. Alert `up == 0 for 2m` không được xem là firing khi condition không liên tục trả series qua thời gian chờ.

### Bài 20 — `absent(up{job="checkout"})` phát hiện mất một Pod cụ thể không?

Job Checkout còn 5 instances, một instance biến mất khỏi discovery.

**Đáp án:** Không tự động. `absent(...)` chủ yếu phát hiện **toàn bộ tập** series matching selector vắng, nên nếu còn instances khác thì nó không alert cho Pod duy nhất biến mất. Muốn expected per-target checks phải có inventory/desired series hoặc rule được thiết kế riêng.

### Bài 21 — `start_timestamp` ảnh hưởng `time()` như thế nào?

Fixture không đặt start_timestamp, nhưng tác giả nghĩ hàm `time()` trả Unix timestamp lúc chạy test.

**Đáp án:** Mặc định fixture bắt đầu tại timestamp 0 (epoch 1970), và `eval_time` tính tương đối với mốc đó. Nếu muốn kiểm tra logic lịch, khai báo `start_timestamp` cụ thể (Unix hoặc RFC3339), không phụ thuộc đồng hồ máy CI.

### Bài 22 — Hai rule groups phụ thuộc nhau

Group B đọc recording rule do group A tạo. Unit test lúc pass lúc fail vì thứ tự evaluation.

**Đáp án:** Trong test fixture có thể khai `group_eval_order: [checkout-base, checkout-derived]` để quy định order khi cùng thời điểm. Production không mặc định có dependency-order tương ứng giữa mọi groups; cân nhắc đặt rules phụ thuộc vào cùng group hoặc thiết kế offset/cadence có kiểm thử.

### Bài 23 — Có nên bật `fuzzy_compare: true` cho mọi rule?

**Đáp án:** Không. Tùy chọn chỉ nới các khác biệt rất nhỏ ở phần mantissa cuối floating point; không nên che sai ngưỡng/đơn vị hoặc khác biệt lớn trong p95/error ratio. Chỉ dùng khi hiểu nguồn sai số của biểu thức.

### Bài 24 — `PrometheusRule` CR có thể đưa thẳng vào `check rules` không?

YAML có root `apiVersion/kind/metadata/spec.groups`.

**Đáp án:** Không. `check rules` mong cấu trúc standalone `groups:`. Trích/render `.spec.groups` thành file root `groups` và kiểm tra, đồng thời validate CRD/Operator selection riêng.

### Bài 25 — Helm values pass nhưng rule runtime vắng

Chart render tạo PrometheusRule có label `release: platform`, Prometheus CR yêu cầu `release: observability`.

**Đáp án:** Selector không match; unit test/check rules vẫn có thể PASS vì logic độc lập. Sửa label/selector theo policy, xác minh object/namespace labels, generated config, `/api/v1/rules`; không chỉnh PromQL expression vô ích.

### Bài 26 — `promtool check metrics` cần file nào?

Bạn có `metrics.prom` chứa dòng `# HELP`, `# TYPE` và samples.

**Đáp án:**

```bash
cat metrics.prom | promtool check metrics
```

Lệnh lint **exposition của exporter**, không phải `prometheus.yml` hay `checkout.rules.yml`. Có thể dùng `--extended` để phân tích cardinality-related information khi version hỗ trợ.

### Bài 27 — `check service-discovery` có an toàn như check rules offline không?

Job dùng Kubernetes service discovery và credentials để gọi API server.

**Đáp án:** Không hoàn toàn. `check service-discovery` có thể truy cập API SD/cloud resources, nên cần network/credentials hợp lệ và chỉ thực hiện trong môi trường được phép. Nó không thay thế HTTP scrape health hay data correctness.

### Bài 28 — Vì sao `check web-config` là lệnh riêng?

Prometheus có `--web.config.file=web.yml` với TLS certificate/key references.

**Đáp án:** `promtool check web-config web.yml` kiểm tra file web TLS/auth theo schema riêng. `check config prometheus.yml` chỉ làm việc với server configuration được giao, không bảo đảm web-config và cert mounts đã được verify. Kiểm thử auth/TLS runtime vẫn cần sau deploy.

### Bài 29 — Thử readiness có chứng minh rules khỏe không?

`promtool check ready --url=http://prometheus:9090` PASS.

**Đáp án:** Không. Readiness cho biết endpoint/server sẵn sàng phục vụ theo probe, không xác minh mỗi rule expression, target health hoặc Alertmanager receiver. Cần `/api/v1/rules`, rule evaluation errors, Targets API và kiểm thử notification path.

### Bài 30 — Một PR hợp lệ để deploy critical alert cần các bằng chứng gì?

PR thay Prometheus server config và một alerting rule quan trọng.

**Đáp án:** Ít nhất:

1. `promtool` version phù hợp server target.
2. Rendered config và referenced files đầy đủ; full `check config` PASS.
3. `check rules --lint=all --lint-fatal` PASS; không duplicate rules/unknown fields ngoài chủ đích.
4. `test rules` PASS cho positive, negative, `for` boundary, labels/annotations, missing data phù hợp.
5. Review unit/labels, cardinality/query cost, ownership và rollback.
6. Nếu dùng Operator/Helm, validate CRD/selector/mounts và generated config.
7. Sau deploy, xác minh reload success, loaded rules/targets/PromQL data, evaluation failures/missed iterations.
8. Integration test Alertmanager routing/receiver khi yêu cầu.

**Không thay** các bằng chứng này bằng một dòng “YAML validated” hoặc một screenshot Grafana đang xanh.

## 21. Checklist production: kiểm tra tệp nào, vào lúc nào và ai chịu trách nhiệm?

| Hạng mục | Câu hỏi nghiệm thu | Bằng chứng mong đợi |
| --- | --- | --- |
| **Nguồn cấu hình xác định?** | Git/Helm/Operator/manifest nào là source-of-truth? | PR/commit và rendered artifacts |
| **Version khớp?** | promtool có tương thích server sẽ nạp config? | `promtool --version`, server/Operator versions |
| Binary tin cậy? | Tool/image được pin version/checksum? | Artifact policy/supply-chain evidence |
| Layout rõ? | File config, rules và tests được đặt ở đâu? | Tree paths/documentation |
| YAML server config đúng? | Có parse được schema của Prometheus target? | `promtool check config` exit 0 |
| Full validation? | Không chỉ dùng `--syntax-only`? | Full check logs/exit code |
| Referenced rule files có mặt? | Glob và relative paths có match không? | Rule file inventory và full check |
| Scrape timeout hợp lệ? | Effective timeout không vượt interval? | Schema/config check |
| Job name/path/labels đúng? | `job_name`, `metrics_path`, relabeling có chủ đích? | Config review/target discovery test |
| Unknown fields? | Có field chưa được server version hỗ trợ không? | Strict check, no blanket ignore |
| Rule YAML đúng schema? | Root `groups` có đúng không? | `promtool check rules` |
| Rule name hợp lệ? | Recording/alert names và group names đúng? | Check rules, naming review |
| PromQL parse/type hợp lệ? | `rate()` có range vector, joins đúng cú pháp? | Check rules |
| Duplicate rules? | Có trùng recording name/label set? | `--lint=all --lint-fatal` |
| Long scrape interval? | Có vượt lookback profile? | Config lint thích hợp |
| Lint fatal là gate? | Non-zero exit có làm CI fail không? | CI exit code 0/1/3 |
| Metadata ngoài schema được tách? | Có cần `--ignore-unknown-fields` không? | Schema strict và file separation |
| Unit tests có fixture? | Có test `input_series` và expected không? | `promtool test rules` PASS |
| Test `for`/state transitions? | Có pending→firing→recovery cases? | Bảng timeline và assertions |
| Test false positives? | Có case bình thường không firing? | `exp_alerts: []` |
| Test missing/stale? | Mất target/metric khác 0? | `_`/`stale` test groups |
| Test counter reset? | `rate/increase` được xét với resets? | Controlled counter fixture |
| Histogram semantics? | Units/buckets/names/labels đúng? | Fixture có expected p95/ratios |
| Recording rule output? | Labels/value/aggregation đúng scope? | `promql_expr_test` |
| Alert labels? | Severity/team/cluster/instance đúng? | `exp_labels` |
| Annotation templates? | Summary/description render đúng? | `exp_annotations` |
| Ưu tiên rule groups? | Có dependency cross-groups không? | Group eval review và test ordering |
| Fixture thời gian nhất quán? | `evaluation_interval`, `interval`, `start_timestamp` đúng? | Timestamp/timeline notes |
| Không bỏ qua lỗi precision vô cớ? | `fuzzy_compare` có lý do? | Review float tolerances |
| Test suite có bắt mutation? | Đổi `for`/labels có làm test fail? | Mutation test sandbox evidence |
| CI không có quyền production? | Static tests chạy không cần deploy secrets? | CI service account permissions |
| Test file coverage đầy đủ? | Rules mới có corresponding fixtures không? | File inventory/test matrix |
| Helm values đã render? | Không check raw values như Prometheus config? | Rendered manifests |
| PrometheusRule CR được kiểm tra riêng? | CRD/schema, `spec.groups` đã trích đúng? | Validation artifact + rule check |
| Operator selectors đã review? | `ruleSelector/ruleNamespaceSelector` match? | CR labels/ns labels |
| Config generated/runtime đúng? | Operator thực chọn rules và jobs? | `/api/v1/status/config`, `/rules` |
| Reload thành công? | Cấu hình mới có hiệu lực? | `prometheus_config_last_reload_successful` |
| Rule evaluation khỏe? | Không evaluation failure/missed iteration? | Engine metrics |
| Targets/metric data có? | Exporter thật xuất expected labels/metric types? | `/targets`/PromQL/API |
| Query cost được xét? | Rule có quá nặng hoặc có duplicate series? | Query stats/TSDB workload review |
| Cardinality được kiểm soát? | Recording outputs không tạo nhãn động? | Series count/index review |
| Alertmanager endpoint khỏe? | Prometheus gửi alerts thành công? | Alertmanager config/targets |
| Delivery tested? | Alert đến đúng receiver/team? | Staging notification evidence |
| Quy trình rollback? | Ai phục hồi config/rules khi thất bại? | Versioned release/owner |
| Không sửa live files bằng tay? | Thay đổi qua GitOps/source-of-truth? | Change management evidence |
| Kết quả có phân loại? | Static/Unit/Runtime/Delivery từng loại PASS? | Test report |
| Chưa chạy thì ghi gì? | Không khai PASS giả? | `NOT TESTED` hoặc blocker |

### 21.1. Ma trận lệnh thực hành

| Bạn muốn biết… | Lệnh phù hợp | Điều nó không bảo đảm |
| --- | --- | --- |
| File server config hợp lệ? | `promtool check config prometheus.yml` | Không test target scrape thật |
| Chỉ parser config sơ bộ? | `promtool check config --syntax-only prometheus.yml` | Không kiểm tra referenced file content |
| Rule YAML/PromQL parse được? | `promtool check rules rules.yml` | Không xác nhận business correctness |
| Rule có duplicate lint? | `promtool check rules --lint=all --lint-fatal rules.yml` | Không loại mọi collision runtime |
| Rule firing đúng timeline? | `promtool test rules fixture.yml` | Không test Alertmanager delivery |
| Web TLS/auth file hợp lệ? | `promtool check web-config web.yml` | Không chứng minh ingress policy runtime |
| Exporter text format có vấn đề? | `cat metrics.prom \| promtool check metrics` | Không chứng minh toàn bộ PromQL |
| Discovery/relabel targets ra sao? | `promtool check service-discovery config.yml job` | Có thể gọi mạng/API; không test exporter trả metric |
| Prometheus healthy/ready? | `promtool check healthy/ready --url=...` | Không chứng minh rule health |
| Metrics/runtime hiện có? | `promtool query instant ...` | Phụ thuộc dữ liệu runtime và quyền đọc |
| Rule đã nạp? | HTTP `/api/v1/rules` | Không chứng minh alert delivery |
| Cấu hình đã reload? | HTTP `/api/v1/status/config` + reload metric | Không chứng minh targets UP |

### 21.2. Phân loại kết quả trước khi phê duyệt

Một báo cáo kỹ thuật có thể dùng:

```text
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
CHAPTER: Kiểm thử
LESSON: Kiểm tra cấu hình và tệp quy tắc bằng promtool

PROMTOOL_VERSION: <approved version>
PROMETHEUS_TARGET_VERSION: <target version>
CONFIG_CHECK: PASS / FAIL / NOT TESTED
RULES_CHECK: PASS / FAIL / NOT TESTED
LINT_FATAL: PASS / FAIL / NOT TESTED
RULE_UNIT_TEST: PASS / FAIL / NOT TESTED
RENDERED_ARTIFACTS_CHECK: PASS / FAIL / NOT TESTED
OPERATOR_SELECTOR_CHECK: PASS / FAIL / N/A / NOT TESTED
RUNTIME_LOAD_CHECK: PASS / FAIL / NOT TESTED
TARGET_DATA_CHECK: PASS / FAIL / NOT TESTED
RULE_EVALUATION_HEALTH: PASS / FAIL / NOT TESTED
ALERT_DELIVERY_CHECK: PASS / FAIL / NOT TESTED

EVIDENCE: <CI logs, fixture paths, API readouts, timestamps>
OWNER: <service/platform owner>
REVIEWER: <reviewer>
ROLLBACK: <approved procedure>
```

Một unit test PASS trên fixture nhưng `RUNTIME_LOAD_CHECK=NOT TESTED` không phải thất bại vô điều kiện của bài học; đó là **ranh giới bằng chứng cần nói rõ** trước khi production release.

## 22. Tổng kết và tài liệu tham khảo

### 22.1. Hành trình chuẩn của một thay đổi rule

```text
Thay đổi prometheus.yml / rules
               |
               v
       Render + inventory
               |
               v
    promtool check config
               |
               v
    promtool check rules
       lint --lint-fatal
               |
               v
     promtool test rules
       expected values/alerts
               |
               v
    Review + change approval
               |
               v
       Deploy/reconcile
               |
               v
    Prometheus /config /rules
        /targets /alerts
               |
               v
  Grafana/SLO + Alertmanager
     delivery verification
```

### 22.2. Sáu điều phải nhớ

1. **Chọn đúng loại file và đúng lệnh.** `check config` dành cho Prometheus server config; `check rules` dành cho standalone `groups:` rules; `test rules` dành cho fixture có `input_series` và expected values/alerts. `PrometheusRule` CR và Helm values cần render/trích cấu trúc đúng.
2. **Đừng coi `--syntax-only` là kiểm tra toàn vẹn.** Full config check có phạm vi rộng hơn đối với referenced files/rules; các path, globs và volume mounts phải được xác minh.
3. **Lint là phần bổ sung của static validation.** `--lint=all --lint-fatal` giúp CI từ chối duplicate rules hoặc cấu hình đáng ngờ theo version, nhưng không chứng minh expression đúng ý nghĩa nghiệp vụ.
4. **Logic chỉ được kiểm chứng bằng dữ liệu đối chứng.** Unit tests phải có samples, evaluation interval, mốc `for`, expected labels/annotations, trường hợp không firing, stale/missing và counter reset khi cần.
5. **Rule được lưu trong Git chưa chắc đã được Prometheus nạp.** Với Operator/Helm, cần kiểm tra selectors, namespaces, generated config, reload status, rule health và target data ở runtime.
6. **Alert firing không đồng nghĩa notification đến người trực.** Alertmanager routing/receiver, auth/TLS/network và chính sách vận hành cần kiểm thử riêng.

### 22.3. Tiêu chí hoàn thành bài học

Bạn thực sự sử dụng được `promtool` khi có thể:

- Giải thích vì sao một file server config chứa timeout sai bị chặn trước deploy.
- Phân biệt kết quả `check config --syntax-only` với full check khi thiếu rule file.
- Tìm lỗi PromQL parse/type dù YAML hoàn toàn hợp lệ.
- Viết fixture đếm target UP và chứng minh alert firing đúng mốc `for`.
- Thiết kế negative test cho missing/stale/threshold chưa đạt.
- Giải thích vì sao một PrometheusRule CR đã apply nhưng rule runtime không có.
- Xây CI gate dùng exit codes, lint fatal và pinned promtool version.
- Nêu bằng chứng runtime và Alertmanager nào còn phải thu thập sau unit tests.

### Tài liệu tham khảo chính thức

- [Prometheus — promtool command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): cú pháp `check config`, `check rules`, `test rules`, lint flags, exit status, metric/service discovery/health checks.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): YAML server config, `global`, `scrape_configs`, `rule_files`, relabeling, reload semantics và schema.
- [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): groups, recording rules, alerting rules, interval/labels, syntax checking và evaluation.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, labels/annotations và alert states.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `rule_files`, `input_series`, `values`, `_`/`stale`, `eval_time`, `exp_alerts`, `exp_samples`, `start_timestamp` và `group_eval_order`.
- [Prometheus — HTTP configuration for promtool](https://prometheus.io/docs/prometheus/latest/configuration/promtool/): `--http.config.file`, TLS/auth khi lệnh phải liên hệ Prometheus server.
- [Prometheus — PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range selectors, lookback, staleness và types.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate/increase/absent/histogram_quantile` và tính đúng dữ liệu.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation, vector matching và output label semantics.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): status config, rules, alerts, targets, query APIs để xác minh runtime.
- [Prometheus — Web configuration and TLS/auth](https://prometheus.io/docs/prometheus/latest/configuration/https/): cấu hình xác thực/TLS và bảo vệ web endpoints.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): ranh giới tin cậy cho configs, query APIs và admin/lifecycle endpoints.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): Prometheus/PrometheusRule CRD schema, rule selectors và generated config ownership.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): monitor/rule selection, generated config, reconciliation và thực hành gỡ lỗi.
- [Kubernetes — Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/): phân biệt CRD/CR với file cấu hình native của ứng dụng.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): kết nối query Grafana tới Prometheus runtime và verify dashboard.
