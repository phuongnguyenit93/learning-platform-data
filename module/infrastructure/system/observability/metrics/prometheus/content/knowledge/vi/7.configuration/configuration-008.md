# Kiểm tra cấu hình bằng promtool trước khi áp dụng

## 1. Vì sao phải kiểm tra cấu hình trước khi reload Prometheus?

Trong chương **Cấu hình** của module **OBSERVABILITY_METRICS_PROMETHEUS**, một thay đổi `prometheus.yml` không đơn thuần là sửa YAML. Nó có thể tác động tới lịch scrape, cách tìm target, nhãn qua relabeling, truy vấn PromQL, ghi dữ liệu vào TSDB, recording/alerting rules và cả dashboard Grafana. Một thay đổi không hợp lệ có thể bị từ chối khi khởi động hoặc reload. Một thay đổi hợp lệ về cú pháp nhưng sai về mục đích vẫn có thể khiến metric biến mất, làm tăng cardinality hoặc tạo cảnh báo sai.

**Nguyên tắc vận hành:** trước mỗi lần áp dụng cấu hình, phải thực hiện **kiểm tra tĩnh bằng `promtool`**, tiếp theo là **kiểm thử hành vi khi cần**, rồi **xác minh trạng thái thực tế** sau khi Prometheus nạp cấu hình.

Ví dụ, định nghĩa:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout:8080"]
```

có thể đúng cú pháp, nhưng `checkout:8080` chỉ được scrape thành công nếu tên DNS/port đó truy cập được từ **môi trường mạng của Prometheus** và endpoint cung cấp metrics hợp lệ. `promtool check config` giúp xác minh cấu trúc cấu hình, **không gọi HTTP thực tế đến mọi target** để chứng minh target đang chạy.

Sau bài học, bạn có thể:

1. Phân biệt cấu hình Prometheus, rule files và dữ liệu kiểm thử rules.
2. Chạy `promtool check config`, `promtool check rules` và `promtool test rules` đúng lúc.
3. Xây dựng lab có cấu hình hợp lệ, lỗi có chủ đích và test cảnh báo có `for`.
4. Thiết lập cổng kiểm tra trước khi merge hoặc deploy, sử dụng cùng phiên bản `promtool` phù hợp với Prometheus đích.
5. Reload hoặc restart an toàn, xác minh `/-/ready`, `up`, rule evaluation và tính toàn vẹn dữ liệu quan sát.
6. Sử dụng runbook phân loại lỗi YAML, schema, PromQL, rules, nhãn, service discovery và lỗi runtime.

## 2. Promtool là gì và kiểm tra được đến đâu?

`promtool` là công cụ dòng lệnh thuộc hệ sinh thái Prometheus, thường được cung cấp cùng một bản phân phối Prometheus hoặc trong image chính thức có chứa binary tương ứng. Nó hỗ trợ nhiều tác vụ; ba lệnh cốt lõi cho vòng đời cấu hình là:

| Lệnh | Đầu vào | Mục đích chính | Không bảo đảm |
| --- | --- | --- | --- |
| `promtool check config prometheus.yml` | File cấu hình Prometheus | Phân tích và kiểm tra tính hợp lệ cấu trúc/các tùy chọn, phát hiện nhiều lỗi trong rule files được tham chiếu | DNS, mạng, endpoint metrics, chính sách alert có đúng nghiệp vụ |
| `promtool check rules rules/checkout.rules.yml` | Một hoặc nhiều file recording/alerting rules | Kiểm tra cú pháp và cấu trúc các nhóm rule, biểu thức PromQL | Rule có tạo dữ liệu đúng hoặc firing tại thời điểm mong đợi |
| `promtool test rules rules.test.yml` | File unit test rule, tham chiếu rule files và chuỗi giả lập | Mô phỏng đánh giá rule trên dữ liệu đầu vào và đối chiếu kết quả kỳ vọng | Hành vi của toàn bộ môi trường production, lịch scrape/discovery, delivery qua Alertmanager |

Mức độ kiểm tra cụ thể có thể khác giữa các phiên bản. Một binary `promtool` cũ có thể không hiểu cấu hình/PromQL được Prometheus mới hỗ trợ; một bản mới có thể chấp nhận tính năng mà server cũ chưa hỗ trợ. **Ưu tiên chạy đúng phiên bản tương ứng server Prometheus mục tiêu**, hoặc ít nhất kiểm thử bằng phiên bản thực tế sẽ dùng trong triển khai.

### Sơ đồ ba lớp xác minh

```mermaid
flowchart TD
    A["Thay đổi prometheus.yml / rules/*.yml"] --> B["1. Kiểm tra tĩnh<br/>promtool check config / check rules"]
    B -->|PASS| C["2. Kiểm thử hành vi<br/>promtool test rules, review nhãn và target"]
    B -->|FAIL| X["Sửa lỗi, chưa triển khai"]
    C -->|PASS| D["3. Áp dụng có kiểm soát<br/>reload / rolling restart"]
    C -->|FAIL| X
    D --> E["Xác minh runtime<br/>ready, targets, config, rules, PromQL"]
    E -->|Sai khác| F["Khôi phục cấu hình / triển khai lại an toàn"]
    E -->|Đúng| G["Ghi nhận thay đổi và tiếp tục giám sát"]
```

Đừng xem `promtool check config` như một lệnh “dry-run” thực hiện đầy đủ discovery, gọi HTTP và chạy alert. Đây là một **bộ kiểm tra trước khi áp dụng**, cần kết hợp với thử nghiệm và quan sát sau triển khai.

## 3. Chuẩn bị promtool và kiểm tra phiên bản

Trên máy đã cài binary Prometheus/promtool:

```bash
promtool --version
prometheus --version
```

So sánh các phiên bản thực thi. Khi server chạy trong container, bạn có thể chạy binary có trong image đã chọn hoặc tạo container tạm để kiểm tra file từ host. Ví dụ dưới dùng **`prom/prometheus:v3.5.0` như một tag minh họa pin version**, không khẳng định đây là bản mới nhất hoặc còn được hỗ trợ cho production ở thời điểm đọc. Trong vận hành thật, kiểm tra bản vá bảo mật, release notes và pin image digest khi cần kiểm soát supply chain.

Với Docker Compose có service tên `prometheus` và mount cấu hình tương ứng:

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  --version
```

Đây là cách tái sử dụng image của dịch vụ để kiểm tra, nhưng chỉ dùng khi image thực sự có `promtool` và Compose service mount file cần kiểm. Không cần sửa server đang chạy để chạy một lệnh kiểm tra tĩnh.

Nếu chạy trực tiếp bằng Docker từ **thư mục dự án lab** trên host Linux/macOS có Bash:

```bash
docker run --rm \
  --mount "type=bind,src=$(pwd),dst=/work,readonly" \
  --entrypoint=promtool \
  prom/prometheus:v3.5.0 \
  --version
```

Mount kiểu `readonly` giúp công cụ đọc config/rules nhưng không sửa workspace host. Đối với PowerShell hoặc Docker Desktop, phải điều chỉnh cách khai báo đường dẫn host theo shell và file sharing. Tránh sao chép lệnh `$(pwd)` vào shell không hỗ trợ cú pháp Bash.

## 4. Cấu trúc lab để kiểm tra trước khi áp dụng

Tạo cây thư mục thử nghiệm riêng:

```bash
mkdir -p prometheus-config-lab/rules
cd prometheus-config-lab
```

Tạo ba file:

```text
prometheus-config-lab/
├── prometheus.yml
├── rules/
│   └── checkout.rules.yml
└── checkout.rules.test.yml
```

Trong một dự án lớn, thư mục rules có thể chứa nhiều file. Sử dụng đường dẫn tương đối hoặc tuyệt đối **nhất quán với môi trường chạy promtool và Prometheus**: một đường dẫn hợp lệ ở host chưa chắc tồn tại tại vị trí đó trong container.

### File 1 — `prometheus.yml`

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: lab

rule_files:
  - rules/*.rules.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: checkout
    metrics_path: /metrics
    static_configs:
      - targets: ["checkout:8080"]
        labels:
          env: lab
          service: checkout
```

Giải thích:

- `global.scrape_interval=15s` là khoảng cách mặc định giữa hai lần scrape.
- `scrape_timeout=10s` không vượt `scrape_interval`; nếu cấu hình timeout lớn hơn khoảng scrape tương ứng, config có thể không được chấp nhận.
- `evaluation_interval=30s` là chu kỳ đánh giá rule mặc định; nhóm rule có thể có `interval` riêng.
- `external_labels.cluster=lab` phục vụ nhận diện nguồn khi giao tiếp với các hệ thống bên ngoài như Alertmanager/remote storage; không nên nhầm với việc tự gắn `cluster` vào **mọi** series trả về qua local PromQL.
- `rule_files` nạp các rule files theo glob; nếu không khớp file mong đợi vì sai đường dẫn, bộ kiểm thử không thể kiểm tra nội dung mà nó chưa đọc.
- `job_name=prometheus` tự scrape Prometheus qua `localhost:9090`, đúng khi tiến trình HTTP Prometheus chạy trong cùng network namespace với chính nó.
- `job_name=checkout` dùng tên target minh họa. Nếu chưa có exporter tên `checkout` trong cùng mạng, `promtool check config` vẫn có thể PASS nhưng target thật sẽ **DOWN**.

### File 2 — `rules/checkout.rules.yml`

```yaml
groups:
  - name: checkout-observability
    interval: 30s
    rules:
      - record: job:checkout_http_requests:rate5m
        expr: |
          sum by (job) (
            rate(checkout_http_requests_total{job="checkout"}[5m])
          )

      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Checkout target cannot be scraped"
```

- Recording rule chạy `rate` cho từng Counter trước rồi mới cộng theo job, tránh tính sai khi từng instance reset Counter riêng.
- Alert `CheckoutTargetDown` giữ các nhãn từ `up` (`job`, `instance`...) và thêm `severity`; nó chuyển sang firing khi điều kiện đúng liên tục trong thời gian `for: 2m`.
- Alert này phát hiện **target đã được discovery nhưng scrape lỗi**. Nếu cả target bị loại khỏi discovery và không còn `up`, phép so sánh `up == 0` có thể rỗng; cần thiết kế kiểm tra expected target count hoặc inventory riêng.
- Chưa cấu hình Alertmanager trong lab, vì mục tiêu là **kiểm tra rule và thời điểm firing**. Việc gửi thông báo thật cần kết nối/routing riêng.

### File 3 — `checkout.rules.test.yml`

```yaml
rule_files:
  - rules/checkout.rules.yml

evaluation_interval: 1m

tests:
  - name: target-down-after-two-minutes
    interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="checkout:8080"}'
        values: '1 1 0 0 0 0 1'
    alert_rule_test:
      - eval_time: 3m
        alertname: CheckoutTargetDown
        exp_alerts: []

      - eval_time: 4m
        alertname: CheckoutTargetDown
        exp_alerts:
          - exp_labels:
              job: checkout
              instance: checkout:8080
              severity: warning
            exp_annotations:
              summary: "Checkout target cannot be scraped"
```

Với dữ liệu giả lập cách nhau một phút, mẫu `up` lần lượt là: 1 lúc 0 phút, 1 lúc 1 phút, rồi 0 từ phút 2 đến phút 5, trở lại 1 ở phút 6. Điều kiện alert bắt đầu đúng từ phút 2. Tại phút 3, `for: 2m` chưa đủ nên chưa firing; tại phút 4, điều kiện đã duy trì hai phút và alert được kỳ vọng firing. Test này giúp phát hiện việc thay đổi `for`, selector hoặc nhãn output làm thay hành vi dự kiến.

**Giới hạn ví dụ:** thời điểm đánh giá và cách mô phỏng sample là của PromQL/rule test, không tái hiện lỗi DNS, service discovery hay quá trình gửi thông báo qua Alertmanager. Với rules có cửa sổ `rate(...[5m])`, cần xây dựng input_series đầy đủ mẫu và assertion riêng cho recording rule.

## 5. Chạy `promtool check config` đúng cách

Đứng tại thư mục `prometheus-config-lab` (chứa ba file trên) và thực hiện:

```bash
promtool check config prometheus.yml
```

Nếu dùng container kiểm tra:

```bash
docker run --rm \
  --mount "type=bind,src=$(pwd),dst=/work,readonly" \
  --workdir /work \
  --entrypoint=promtool \
  prom/prometheus:v3.5.0 \
  check config prometheus.yml
```

Cách đặt `--workdir /work` giúp file cấu hình và `rule_files` tương đối được giải quyết trong không gian làm việc hợp lý ở ví dụ này. Tuy nhiên, với triển khai production cần kiểm tra chính xác đường dẫn hiệu lực trong container/server; đặc biệt khi Prometheus thực thi với `--config.file` ở vị trí khác.

### Diễn giải kết quả

- **Exit code 0** cùng thông báo thành công cho biết lệnh kiểm tra tĩnh đã hoàn tất theo logic của phiên bản promtool đang dùng.
- **Exit code khác 0** hoặc lỗi đọc file/cấu hình nghĩa là phải sửa trước khi áp dụng; không được tiếp tục chỉ vì nội dung “trông như YAML đúng”.
- Output có thể liệt kê các file/rules được đọc và các cảnh báo; lưu lại trong CI logs để truy vết.
- Nếu một đường dẫn rule bị sai hoặc matcher glob không khớp file nào, kiểm tra để chắc rằng các **rule dự định đưa lên production thực sự đã được kiểm tra**, không chỉ file cấu hình gốc.

Không nhầm `promtool check config` với thao tác khởi động Prometheus: lệnh **không tạo một Prometheus server đang thu thập metrics** và không thay đổi cấu hình của tiến trình đang chạy.

## 6. Kiểm tra rules độc lập bằng `promtool check rules`

Sau khi kiểm tra file config, chạy riêng:

```bash
promtool check rules rules/checkout.rules.yml
```

Khi thư mục có nhiều file, có thể truyền các tên file cụ thể, hoặc glob được shell mở rộng trong môi trường hỗ trợ:

```bash
promtool check rules rules/*.rules.yml
```

Trong môi trường Windows/PowerShell hoặc shell không mở rộng glob như Bash, cần bảo đảm công cụ nhận được **danh sách file thực sự**. Nếu có vấn đề, truyền từng đường dẫn file thay vì giả định glob sẽ luôn được mở rộng. Với lệnh chạy trong container, cũng cần bảo đảm các file được mount đúng.

### Phân biệt recording và alerting rules

| Đối tượng | Trường bắt buộc có ý nghĩa | Cần review ngoài cú pháp |
| --- | --- | --- |
| Recording rule | `record`, `expr` | Tên đầu ra, nhãn còn lại, cách tổng hợp Counter/Histogram, cardinality |
| Alerting rule | `alert`, `expr`, `for` tùy chọn, `labels` và `annotations` tùy chọn | Ngưỡng, độ nhạy, sự hiện diện của input, nhãn định tuyến, khả năng runbook |
| Rule group | `name`, `rules`, `interval` tùy chọn | Lịch đánh giá, tải CPU, các phụ thuộc giữa recording/alert rules |

Một ví dụ sai về logic vẫn có thể **đúng cú pháp**:

```promql
# Sai ý định nếu Counter từ nhiều instance có thể reset độc lập:
rate(sum by (job) (checkout_http_requests_total[5m]))
```

Biểu thức trên không phải cách viết hợp lệ theo kiểu dữ liệu PromQL: `sum by(...)` nhận instant vector, còn `checkout_http_requests_total[5m]` là range vector; hơn nữa, muốn tính tỷ lệ từ Counter nhiều instance thì phải thực hiện `rate` trước rồi tổng hợp. Cách đúng:

```promql
sum by (job) (
  rate(checkout_http_requests_total[5m])
)
```

Ví dụ sai khác nhưng **hợp lệ cú pháp** là `sum(rate(checkout_http_requests_total[5m]))` trong một recording rule mà dashboard cần nhãn `job`: nó có thể cho một tổng toàn cục, làm mất phân tích theo job. Promtool không thể biết yêu cầu nghiệp vụ của dashboard; reviewer phải kiểm tra các chiều nhãn đầu ra.

## 7. Kiểm thử hành vi bằng `promtool test rules`

Tại cùng thư mục lab:

```bash
promtool test rules checkout.rules.test.yml
```

Đây là **unit test có đầu vào và kết quả kỳ vọng**. Nếu test FAIL, hãy đọc chi tiết actual/expected và phân loại:

1. Biểu thức thật sự sai điều kiện/ngưỡng.
2. Mốc thời gian `for` bị tính khác dự định.
3. Mismatch nhãn: `job`, `instance`, `severity` hoặc nhãn do aggregation giữ lại.
4. Annotations không khớp bản mong đợi.
5. Dữ liệu giả lập chưa đủ mẫu cho `rate` hay query range.
6. Bài test không tham chiếu đúng rule file đang được deploy.

Không sửa expected results chỉ để chuyển build sang xanh nếu thay đổi làm mất yêu cầu cảnh báo. Trong quy trình chuẩn, test chính là hợp đồng hành vi của SLO, điều kiện firing và nhãn định tuyến.

### Kiểm thử recording rule bằng dữ liệu giả lập

Giả sử muốn có thêm unit test cho `job:checkout_http_requests:rate5m`. Bạn phải chuẩn bị chuỗi `checkout_http_requests_total{job="checkout",instance=...}` với **nhiều mẫu theo thời gian** trong test, rồi thêm `promql_expr_test` (hoặc biểu mẫu tương đương theo phiên bản đang dùng) để so đầu ra. Ví dụ cấu trúc minh họa:

```yaml
# Ví dụ độc lập minh họa phần assertions trong promtool rule test.
promql_expr_test:
  - expr: 'sum by (job) (rate(checkout_http_requests_total[5m]))'
    eval_time: 5m
    exp_samples:
      - labels: '{job="checkout"}'
        value: 2
```

Đây chỉ là **đoạn cần đặt bên trong một phần tử của `tests:`**, không phải file test độc lập hoàn chỉnh. Giá trị mong đợi `2` chỉ đúng khi input_series đã được thiết kế để tạo chính xác 2 request/giây và có đủ mẫu; không copy assertion này vào file lab nếu chưa bổ sung dữ liệu Counter tương ứng. Đối với Counter reset, dữ liệu mẫu cần mô phỏng reset để test `rate` đúng.

### Kiểm thử trường hợp No data

Một rule kiểu `up{job="checkout"} == 0` chỉ firing khi đã có series `up` cho target và giá trị bằng 0. Nếu target **chưa từng được discovery** hoặc biến mất khỏi tập target, selector có thể rỗng chứ không tự trả 0. Cần thêm unit test hoặc kiểm thử tích hợp về expected target/metric presence khi có yêu cầu giám sát đầy đủ.

Promtool không tự biết “checkout bắt buộc có 3 replica” trừ khi bạn cung cấp nguồn sự thật hoặc biểu thức so sánh phù hợp. Hãy viết tests cho các trường hợp quan trọng: target down, mất hoàn toàn target, khởi động không đủ mẫu và trạng thái phục hồi sau alert.

## 8. Cố tình tạo lỗi để hiểu thông báo của promtool

Trong **bản sao của thư mục lab**, thử các lỗi sau, kiểm tra và khôi phục file trước khi chuyển bước. Đừng chỉnh file production chỉ để tập cách đọc lỗi.

### 8.1. Lỗi YAML: sai thụt đầu dòng

Ví dụ lỗi:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout
  static_configs:
    - targets: ["checkout:8080"]
```

`static_configs` có thể được hiểu sai cấp cấu trúc do thụt lề, gây lỗi phân tích hoặc trường không mong đợi. Sửa thành:

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout:8080"]
```

### 8.2. Lỗi timeout lớn hơn scrape interval

```yaml
global:
  scrape_interval: 10s
  scrape_timeout: 30s
```

Đây là sự mâu thuẫn cấu hình. Không nên kéo dài timeout vượt lịch scrape; phải cân nhắc tăng scrape interval hoặc giảm timeout cho phù hợp. Kiểm tra lại cấu hình sau khi sửa.

### 8.3. Lỗi PromQL trong recording rule

```yaml
groups:
  - name: invalid-rules
    rules:
      - record: job:requests:rate5m
        expr: 'sum(rate(checkout_http_requests_total[5m])'
```

Biểu thức thiếu dấu đóng ngoặc, nên bộ phân tích PromQL không thể chấp nhận. Nếu YAML hợp lệ nhưng biểu thức sai, `check rules`/`check config` có thể báo lỗi ở lớp PromQL thay vì YAML.

### 8.4. Sai đường dẫn rules

```yaml
rule_files:
  - /etc/prometheus/rules/checkout.rules.yml
```

Đường dẫn này chỉ đúng nếu file **thực sự nằm** tại `/etc/prometheus/rules/checkout.rules.yml` trong môi trường Prometheus chạy. Nếu chạy `promtool` tại host mà file chỉ tồn tại trong container, có thể nhận lỗi không tìm thấy file. Hai cách xử lý:

- Dùng cấu trúc tương đối nhất quán trong project và thiết lập working directory/mount phù hợp.
- Hoặc kiểm tra từ **chính container/image** với các mounts giống lúc deploy.

Không thêm cờ bỏ qua kiểm tra chỉ vì sai đường dẫn; phải xác minh rule files dự định nạp đã thực sự được kiểm.

### 8.5. “PASS” nhưng target sai

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-does-not-exist:8080"]
```

Đây có thể là một cấu hình hợp lệ về mặt tĩnh. `promtool check config` có thể PASS, trong khi runtime báo lỗi DNS và `up=0`. Cách phát hiện là kiểm tra trạng thái `/targets`, PromQL `up` và logs **sau khi áp dụng**, không dựa duy nhất vào promtool.

### 8.6. “PASS” nhưng metric bị drop nhầm

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'checkout_.*'
        action: drop
```

Cấu hình trên có thể hợp lệ nhưng **loại tất cả metrics bắt đầu bằng `checkout_`** sau scrape. Điều này có thể làm dashboard và alerts mất tín hiệu nghiệp vụ. Phải kiểm tra lý do có rule drop, so `scrape_samples_scraped` với `scrape_samples_post_metric_relabeling` và thực hiện truy vấn metric dự kiến sau ingest.

## 9. Kiểm tra với Docker/Compose để tránh lệch môi trường

Một lỗi phổ biến là `promtool` trên laptop PASS nhưng khi chạy trong Docker, cấu hình lại không nạp được vì đường dẫn rules hoặc phiên bản binary khác nhau.

Giả sử `compose.yaml`:

```yaml
services:
  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules:/etc/prometheus/rules:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090

volumes:
  prometheus-data:
```

**Quan trọng về đường dẫn:** file `prometheus.yml` của lab trước đó tham chiếu `rules/*.rules.yml` theo tương đối. Trong Compose này, Prometheus đọc config tại `/etc/prometheus/prometheus.yml` và rules được mount vào `/etc/prometheus/rules`. Để không phụ thuộc giả định working directory, trong **biến thể Docker** hãy đổi thành đường dẫn tuyệt đối:

```yaml
rule_files:
  - /etc/prometheus/rules/*.rules.yml
```

Sau đó kiểm tra bằng cùng mounts:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules/checkout.rules.yml
```

Việc `docker compose run` tạo container tạm cho kiểm tra **không** thực hiện reload config của Prometheus đang chạy. Đối với unit test, cần mount cả `checkout.rules.test.yml` vào đường dẫn container hoặc chạy `promtool test rules` trên host/CI có đầy đủ test files; ở ví dụ Compose trên, file test ở root host **chưa được mount**, nên không thể giả định nó có ở trong container.

### Lưu ý riêng cho Windows và Docker Desktop

- Đường dẫn tương đối bind mount dựa trên thư mục project Compose; kiểm tra `docker compose config` để xem cấu hình sau nội suy.
- Docker Desktop phải được phép truy cập thư mục host; quyền NTFS, chia sẻ file và cơ chế Linux container khác host Linux truyền thống.
- Không sử dụng `localhost` để scrape container ứng dụng khác. Từ Prometheus container, `localhost` là chính Prometheus; tên service Docker (ví dụ `checkout:8080`) chỉ giải quyết được khi cùng network phù hợp.

## 10. Tạo cổng kiểm tra trong CI/CD

Một pipeline tốt không đợi đến khi Prometheus restart mới biết cấu hình lỗi. Có thể đặt bước **validation** bắt buộc trước merge/deploy:

```mermaid
flowchart LR
    PR["Thay đổi config/rules"] --> V["Lint và promtool check config"]
    V --> R["promtool check rules"]
    R --> T["promtool test rules"]
    T --> REV["Review: nhãn, SLO, target, bảo mật"]
    REV --> DEP["Deploy/reload có kiểm soát"]
    DEP --> POST["Post-deploy verification"]
```

Ví dụ script Bash cho runner có binary `promtool` phù hợp, chạy **từ thư mục project**:

```bash
#!/usr/bin/env bash
set -euo pipefail

promtool --version

# Chặn cấu hình không hợp lệ.
promtool check config prometheus.yml

# Kiểm tra tường minh file rule quan trọng.
promtool check rules rules/checkout.rules.yml

# Kiểm thử hành vi alerting/recording được định nghĩa trong test.
promtool test rules checkout.rules.test.yml

echo "Prometheus configuration checks: PASS"
```

`set -euo pipefail` khiến script dừng khi một lệnh trả mã lỗi, khi có biến chưa khai báo hoặc khi pipeline lỗi trong shell hỗ trợ Bash. Đây là **ví dụ về bước CI**; để đưa vào GitHub Actions, GitLab CI, Jenkins hoặc hệ thống khác, gọi script từ job có đúng dependencies và quyền đọc.

### Checklist CI không thể bỏ

1. Pin phiên bản `promtool` hoặc image theo target Prometheus đang deploy.
2. Sử dụng **toàn bộ file config/rules sẽ triển khai**, không chỉ subset tình cờ được glob match.
3. Không đưa token, private key, mật khẩu vào output job hoặc commit config.
4. Kiểm tra cú pháp **và** unit tests cho rules quan trọng.
5. Review diff của `relabel_configs`, `metric_relabel_configs`, `job_name`, `external_labels` và `scrape_interval`.
6. Có đường quay lui: lưu phiên bản config/rules trước đó và kế hoạch reload/restart.
7. Sau deploy vẫn thực hiện kiểm tra runtime; CI xanh không có nghĩa các endpoints thật sẽ UP.

### Khi có nhiều file môi trường

Nếu `dev/prometheus.yml`, `staging/prometheus.yml` và `prod/prometheus.yml` khác nhau, hãy chạy `promtool check config` cho **từng file có thể được deploy**. Đừng chỉ kiểm tra cấu hình “mẫu” rồi tự động coi các file prod đã được xác nhận. Với template sinh config qua Helm, Jsonnet hoặc hệ thống khác, nên kiểm tra **kết quả render cuối cùng** tương ứng từng môi trường.

## 11. Áp dụng cấu hình đã kiểm tra như thế nào?

Một thay đổi đạt `check config` không tự nạp vào tiến trình đang chạy. Bạn cần chọn cách áp dụng phù hợp với môi trường:

| Cách áp dụng | Yêu cầu | Đặc điểm |
| --- | --- | --- |
| Gửi tín hiệu `SIGHUP` | Quyền gửi signal đến tiến trình | Reload cấu hình/rules mà không cần bật HTTP lifecycle |
| `POST /-/reload` | Bật `--web.enable-lifecycle` và kiểm soát truy cập | Tự động hóa qua HTTP; cần quản lý bề mặt an ninh |
| Restart/recreate Prometheus | Quyền quản trị tiến trình/container | Đơn giản nhưng có gián đoạn scrape và đọc lại command-line flags |

### Quy trình SIGHUP với Compose

Sau khi đã chạy `check config` và `check rules` thành công:

```bash
docker compose kill -s SIGHUP prometheus
```

Tên `kill` ở Docker Compose không có nghĩa gửi `SIGKILL` trong lệnh này: tham số `-s SIGHUP` gửi signal để Prometheus cố gắng reload. Cần xem logs, trang configuration và các metrics liên quan sau khi reload. Lệnh trả mã 0 chỉ chứng minh thao tác gửi signal thành công theo Docker, **không tự chứng minh cấu hình mới đã được Prometheus áp dụng**.

### Quy trình HTTP lifecycle (chỉ khi đã được bảo vệ)

Nếu môi trường đã bật `--web.enable-lifecycle` và endpoint được bảo vệ phù hợp, có thể yêu cầu:

```bash
curl -fsS -X POST http://127.0.0.1:9090/-/reload
```

Không bật `--web.enable-lifecycle` hoặc `--web.enable-admin-api` một cách tùy tiện trên Prometheus có giao diện/API công khai. HTTP reload là thao tác quản trị; cần xác thực/mạng hạn chế và policy thay đổi.

### Khi nào phải restart thay vì chỉ reload?

- Đổi `--storage.tsdb.path`, `--storage.tsdb.retention.time` hoặc một **command-line flag**: phải khởi động lại/tạo lại tiến trình để flag mới có hiệu lực.
- Nâng cấp binary/image: cần quy trình nâng cấp, tương thích TSDB và backup phù hợp.
- Đổi `scrape_configs`, `global` và `rule_files` trong file cấu hình: có thể reload theo cơ chế hỗ trợ, không nhất thiết restart.
- Đổi network namespace/mounts của container: Compose có thể cần recreate container để áp dụng thay đổi.

Những thay đổi liên quan lưu trữ/retention cần được phân biệt với thay đổi scrape và rules để tránh gián đoạn không cần thiết.

## 12. Kiểm chứng cấu hình đã được nạp thực tế

Sau reload/restart, quan sát tại Prometheus; không dừng ở việc `promtool` PASS.

### 12.1. Trạng thái và API cơ bản

```bash
# Prometheus đã sẵn sàng phục vụ HTTP chưa?
curl -fsS http://127.0.0.1:9090/-/ready

# Trạng thái healthy của tiến trình
curl -fsS http://127.0.0.1:9090/-/healthy

# Trạng thái target dưới dạng JSON
curl -fsS http://127.0.0.1:9090/api/v1/targets

# Cấu hình đang hoạt động dưới dạng JSON
curl -fsS http://127.0.0.1:9090/api/v1/status/config

# Danh sách rules đang được load dưới dạng JSON
curl -fsS http://127.0.0.1:9090/api/v1/rules
```

Trong production, không mặc định địa chỉ `127.0.0.1:9090` truy cập được từ mọi host/container. Lấy endpoint phù hợp với network/TLS/auth của môi trường. Tránh xuất log chứa cấu hình nhạy cảm ra hệ thống không được kiểm soát.

### 12.2. Truy vấn PromQL sau reload

```promql
# 1. Kiểm tra các target hiện được scrape
up
```

```promql
# 2. Target checkout có UP không?
up{job="checkout"}
```

```promql
# 3. Xác minh metric nghiệp vụ vẫn hiện diện
checkout_http_requests_total{job="checkout"}
```

```promql
# 4. Quan sát sample count trước/sau metric relabeling
scrape_samples_scraped{job="checkout"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout"}
```

```promql
# 5. Kiểm tra rule evaluation failures
prometheus_rule_evaluation_failures_total
```

```promql
# 6. Kiểm tra recording rule đã sinh dữ liệu (khi input đủ mẫu)
job:checkout_http_requests:rate5m
```

**Chạy từng biểu thức độc lập**. Các query có `job="checkout"` chỉ trả dữ liệu khi job đó đã được discovery và scrape thành công. `rate` cần ít nhất hai mẫu trong cửa sổ, nên recording rule `rate5m` có thể chưa có kết quả ngay sau khi một target mới xuất hiện. Một vector rỗng **không đồng nghĩa zero**.

### 12.3. Kiểm tra trang giao diện

Trên giao diện Prometheus, kiểm tra:

1. **Targets**: có job/instance mong đợi, trạng thái `UP`/`DOWN` và lỗi scrape cụ thể.
2. **Configuration**: nội dung cấu hình server đã nạp, không phải chỉ file trên disk.
3. **Rules**: recording/alerting rules hiện diện và đánh giá được.
4. **Alerts**: trạng thái inactive/pending/firing tương ứng với hành vi mong muốn.
5. **Query**: các bộ lọc `job`, `instance`, `service`, `env` và nhãn nghiệp vụ trả dữ liệu phù hợp.

Với Grafana, kiểm tra datasource trỏ đúng Prometheus, query còn nhận đủ nhãn và panels không bị “No data” sau thay đổi. Không dùng transform “null to zero” để che mất scrape hoặc metric bị drop.

## 13. Kiểm tra việc reload thành công qua metrics nội bộ

Prometheus cung cấp các metric nội bộ để quan sát bản thân nó. Tùy phiên bản, các metric sau thường hữu ích:

```promql
# Giá trị 1 nếu lần reload cấu hình gần nhất thành công, 0 nếu thất bại.
prometheus_config_last_reload_successful
```

```promql
# Timestamp Unix (giây) của lần reload thành công gần nhất.
prometheus_config_last_reload_success_timestamp_seconds
```

```promql
# Lỗi thực thi rules
prometheus_rule_evaluation_failures_total
```

```promql
# Số series TSDB head để phát hiện cardinality tăng không mong đợi.
prometheus_tsdb_head_series
```

**Cách diễn giải thực tế:**

- `prometheus_config_last_reload_successful = 1` cho biết lần reload mà metric phản ánh được coi là thành công; nó **không chứng minh** target đều UP hoặc các truy vấn nghiệp vụ đúng.
- Timestamp có thể hỗ trợ xác nhận reload xảy ra sau lúc deploy, nhưng nên đối chiếu log/config hiện hành, không chỉ một metric.
- Nếu metrics không có theo phiên bản đang dùng, tra cứu metadata của server đích và logs; không giả định tên metric luôn bất biến giữa mọi phiên bản.
- Nếu thay đổi làm cardinality tăng, `prometheus_tsdb_head_series` là chỉ số toàn server; cần phân tích nhãn và số series theo job/metric trước khi kết luận nguyên nhân.

Khi cấu hình mới không hợp lệ, Prometheus thường giữ cấu hình đã nạp thành công trước đó khi reload thất bại. **Không được dựa vào giả định này để bỏ bước kiểm tra**, mà phải xác minh server vẫn chạy theo cấu hình mong đợi và thực hiện rollback/sửa lỗi theo runbook.

## 14. Rollback khi cấu hình mới có vấn đề

Một rollback có kiểm soát nên trả lại **bộ file cấu hình và rule đã được xác nhận** trước đó, thay vì chỉ undo một dòng. Quy trình:

1. Xác định lần triển khai gần nhất đã gây sai lệch: commit, version config, thời điểm reload và danh sách jobs bị ảnh hưởng.
2. Khoanh vùng nguyên nhân: promtool FAIL hay PASS nhưng runtime target DOWN/nhãn đổi/rules không firing?
3. Chọn lại bộ `prometheus.yml` và rule files **đã biết chạy tốt**, khôi phục bằng cơ chế quản lý cấu hình của tổ chức.
4. Chạy lại `promtool check config`, `check rules` và test liên quan trên **bộ rollback**.
5. Reload hoặc restart theo quy trình, xác minh `prometheus_config_last_reload_successful`, targets, PromQL và rule state.
6. Ghi nhận những mẫu dữ liệu bị thiếu trong lúc sự cố: Prometheus không tự tạo lại những lần scrape đã bỏ lỡ.

Nếu thay đổi chỉ nằm ở scrape/rules, rollback thường là revert config và reload. Nếu thay đổi liên quan TSDB flags/image hoặc external storage, rollback phức tạp hơn: cần xem tương thích dữ liệu và chuẩn bị backup, không đổi image về bản cũ mà chưa kiểm tra.

### Tại sao không chỉ xóa rule lỗi?

Xóa một rule sau sự cố có thể làm im lặng alert quan trọng hoặc mất recording metric mà các dashboard khác sử dụng. Cần khôi phục đúng hợp đồng giám sát đã hoạt động trước đó. Nếu rule có nguy cơ gây quá tải, có thể cô lập theo quy trình vận hành khẩn cấp, nhưng phải theo dõi ảnh hưởng downstream và có kế hoạch phục hồi.

## 15. Runbook lỗi theo lớp kiểm tra

| Triệu chứng | Lớp lỗi nghi ngờ | Hướng kiểm tra |
| --- | --- | --- |
| YAML parse error | Cú pháp, indent, dấu ngoặc kép | Đọc line/column trong output promtool, sửa thụt lề |
| Unknown field / invalid duration | Schema hoặc giá trị cấu hình | Kiểm tra tài liệu tương ứng phiên bản Prometheus đích |
| Cannot find `prometheus.yml` | Đường dẫn host/container, mount | Xem working directory, `--config.file` và Compose volume |
| Không đọc được `rule_files` | Glob/path, quyền đọc | Xác định file có trên disk và được mount vào đúng vị trí |
| `promtool check rules` FAIL | YAML/PromQL/rule syntax | Kiểm tra biểu thức `expr`, tên alert/record và nhóm |
| `promtool test rules` FAIL | Hành vi rule khác expected | So mốc `for`, số mẫu, nhãn, annotations |
| Cả ba lệnh PASS nhưng `up=0` | DNS/network/TLS/HTTP, exporter chưa chạy | Xem `/targets`, lỗi scrape và tuyến kết nối từ Prometheus |
| Cả ba lệnh PASS nhưng không còn metric | Metric relabel drop, nhãn/metric đổi, exporter bỏ phát | So `/metrics` với selector và sample counts post-relabel |
| Config file đổi nhưng server dùng config cũ | Chưa reload hoặc reload lỗi | Xem `/api/v1/status/config`, reload metrics và logs |
| Rule xuất hiện nhưng không có series output | Input rỗng hoặc chưa đủ mẫu cho `rate` | Truy vấn `expr` raw; kiểm tra khoảng thời gian |
| Alert không gửi dù đang firing | Alertmanager routing/receiver/connectivity | Kiểm tra alerts trước, sau đó cấu hình Alertmanager |
| Reload làm tăng load/TSDB series | Thay scrape interval, thêm targets/nhãn, histogram | So `scrape_samples_scraped`, head series, số targets |
| CI PASS, prod FAIL | Khác version promtool/server hoặc file render/mount | Kiểm thử trên artifact cuối cùng và đúng môi trường đích |

### Một lộ trình xử lý sự cố ngắn

```text
promtool check config FAIL?
  Có -> sửa lỗi cấu trúc/đường dẫn/rules, CHƯA reload
  Không
    -> promtool test rules FAIL?
       Có -> so actual/expected, không triển khai rule lỗi
       Không
         -> áp dụng theo change process
         -> reload success metric và config endpoint đúng?
            Không -> rollback cấu hình/reload
            Có
              -> targets UP? metric nghiệp vụ có dữ liệu?
                 Không -> điều tra discovery/mạng/relabel/instrumentation
                 Có -> xác minh recording rules/alerts/Grafana/SLO
```

## 16. Những sai lầm cần tránh

### 16.1. Kiểm tra config nhưng quên test rule

Một alert đúng PromQL nhưng chọn ngưỡng sai vẫn qua `check rules`. Các alert quan trọng nên có test mô phỏng: tình huống bình thường, điều kiện vượt ngưỡng, thời gian `for`, hồi phục, mất dữ liệu và labels output.

### 16.2. Dùng promtool khác phiên bản production

Kiểm tra bằng binary không tương thích với server mục tiêu có thể làm pipeline PASS nhưng server từ chối khi reload. Sử dụng binary/image có version phù hợp với production và kiểm thử artifact đã render.

### 16.3. Chỉ kiểm tra file local, quên mounts trong container

File `rules/checkout.rules.yml` trên laptop không bảo đảm file có ở `/etc/prometheus/rules/checkout.rules.yml` trong container. Kiểm tra thật đường dẫn, mode read-only và quyền đọc theo user runtime.

### 16.4. Bật lifecycle/admin API để tiện reload

HTTP reload/admin endpoints là thao tác quản trị. Không bật chúng trên endpoint truy cập công cộng chỉ để pipeline dễ gọi. Sử dụng SIGHUP hoặc reload endpoint được kiểm soát chặt chẽ.

### 16.5. Đồng nhất `up=1` với hệ thống giám sát đúng

`up=1` chỉ chứng minh scrape target thành công. Cấu hình relabeling sai vẫn có thể loại metric cần thiết; một rule hợp lệ vẫn có thể không đánh giá đúng ngữ nghĩa. Cần kiểm tra **metric presence**, series labels, alerts và dashboards.

### 16.6. Coi dữ liệu rỗng là số 0

Nếu dashboard mới không có series vì đổi `job_name` hoặc nhãn, bù `or vector(0)` vô điều kiện có thể che giấu lỗi. Hãy phân biệt dữ liệu bằng 0 với metric không tồn tại; bổ sung kiểm tra sức khỏe telemetry.

### 16.7. Sửa trực tiếp production mà không có rollback

Mọi thay đổi nên có diff, reviewer, kết quả check/test, bản cấu hình trước đó và phương án phục hồi. Đặc biệt quan trọng với rules liên quan SLO hoặc báo động production.

## 17. Bài tập có đáp án

### Bài 1 — Chọn đúng lệnh kiểm tra

Bạn được giao ba việc: (A) kiểm tra `prometheus.yml` trước deploy; (B) kiểm tra cú pháp một file alert; (C) chứng minh alert firing sau khi target DOWN liên tục hai phút. Chọn lệnh:

```bash
# A
promtool check config prometheus.yml

# B
promtool check rules rules/checkout.rules.yml

# C
promtool test rules checkout.rules.test.yml
```

**Giải thích:** A phát hiện lỗi cấu hình, B tập trung vào rule syntax, C chạy các mẫu giả lập để xác minh hành vi. Không lệnh nào một mình chứng minh checkout exporter đang có thể truy cập từ production.

### Bài 2 — Phân biệt lỗi cú pháp và lỗi runtime

Đoạn sau được `promtool check config` chấp nhận:

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout.internal.invalid:8080"]
```

Trong môi trường lab, sau reload `up{job="checkout"}` trả 0. Bạn nên làm gì?

**Đáp án gợi ý:** xem trang Targets và lỗi scrape cụ thể, kiểm tra DNS và khả năng kết nối từ network namespace của Prometheus, xác minh exporter port/metrics path và chính sách mạng. `promtool` PASS là kết quả kiểm tra tĩnh, không phải kết quả kết nối runtime.

### Bài 3 — Tính thời điểm firing

Trong test với `evaluation_interval: 1m`, `up` bằng 1 ở phút 0 và 1, bằng 0 từ phút 2 đến 5; rule `expr: up == 0` có `for: 2m`. Khi nào kỳ vọng firing?

**Đáp án:** condition bắt đầu đúng ở phút 2; tại phút 3 vẫn pending, và tới phút 4 đủ hai phút liên tục nên firing (trong mô hình đánh giá đơn giản của unit test). Nếu `up` trở lại 1 tại phút 6, biểu thức không còn đúng và alert có thể resolved theo các semantics áp dụng. Production còn phụ thuộc lịch đánh giá, độ trễ và các tùy chọn alerting liên quan.

### Bài 4 — Phân biệt `check config` và `test rules`

Một người sửa `for: 2m` thành `for: 20m` mà không đổi PromQL. `promtool check rules` PASS. Có nên triển khai không?

**Đáp án:** chưa đủ bằng chứng. Cú pháp vẫn hợp lệ, nhưng thay đổi ngưỡng thời gian có thể phá SLO hoặc chính sách ứng cứu. Unit test kiểm tra alert firing ở phút 4 sẽ FAIL, nhờ đó reviewer phát hiện thay đổi hành vi.

### Bài 5 — Phát hiện nhãn bị drop

CI PASS nhưng sau reload biểu đồ checkout trắng; `up{job="checkout"}=1`. Các bước?

**Gợi ý:** kiểm tra `checkout_http_requests_total` tại exporter `/metrics`, so với PromQL raw trong Prometheus; xem `metric_relabel_configs` và số samples trước/sau relabeling; xác nhận nhãn `job`, `service`, `env` còn đúng. Không điền số 0 vào dashboard trước khi xác định nguyên nhân mất dữ liệu.

### Bài 6 — Thiết kế một pipeline an toàn

Đề xuất thứ tự những bước cần có trước/sau deploy:

1. Quản lý config/rules trong hệ thống version control, review diff và chọn artifact cụ thể.
2. Render config cuối cùng theo môi trường.
3. Chạy `check config` và `check rules` bằng promtool phù hợp phiên bản server.
4. Chạy `test rules` đối với các alert/recording rules có hợp đồng hành vi.
5. Kiểm tra an toàn của endpoint, label cardinality, target discovery và quy tắc relabeling.
6. Áp dụng thông qua SIGHUP/reload được bảo vệ hoặc restart theo change process.
7. Kiểm tra reload metrics, `/status/config`, targets, PromQL, rules/alerts và Grafana.
8. Rollback khi post-deploy validation FAIL và ghi nhận khoảng dữ liệu thiếu.

**Tiêu chí đạt:** người học phân biệt được tĩnh/hành vi/runtime, không bỏ qua bước review, chỉ áp dụng cấu hình đã kiểm tra, có rollback và không đánh đồng config PASS với dịch vụ đang khỏe.

## 18. Checklist tổng kết

Trước mỗi lần áp dụng thay đổi cấu hình Prometheus, xác nhận:

- [ ] Các thay đổi `prometheus.yml`, rules và files được tham chiếu đã được review.
- [ ] Đúng phiên bản `promtool` đối với Prometheus mục tiêu; file render/mount đúng môi trường.
- [ ] `promtool check config` PASS trên file cấu hình **thực sự sẽ triển khai**.
- [ ] `promtool check rules` PASS cho các rule files cần nạp.
- [ ] `promtool test rules` PASS với dữ liệu đầu vào/expected thể hiện những tình huống quan trọng.
- [ ] Đã kiểm tra tác động của `scrape_interval`, `scrape_timeout`, discovery, relabeling, nhãn và cardinality.
- [ ] Không có bí mật nhạy cảm bị ghi vào repository hoặc logs CI.
- [ ] Phương pháp reload/restart có kiểm soát và bản rollback đã chuẩn bị.
- [ ] Sau áp dụng, reload được xác nhận thành công; config/rules endpoints phản ánh bản mới.
- [ ] `up`, metrics nghiệp vụ, recording rules, alerting rules và Grafana được xác minh.
- [ ] Mất target, thiếu metric và giá trị bằng 0 được phân biệt rõ trong giám sát.

**Kết luận:** `promtool` là cổng chặn thay đổi cấu hình có lỗi trước khi chúng ảnh hưởng đến Prometheus. Nhưng kiểm tra cấu hình **không tương đương kiểm tra hệ thống đang chạy**. Quy trình đáng tin cậy là **validate cấu hình → test rules → review tác động → áp dụng có kiểm soát → xác minh target/metric/alert thực tế → có đường rollback**. Thực hành quy trình này liên tục giúp nền tảng scrape, discovery/relabeling, TSDB, PromQL, Grafana và alerting vận hành an toàn khi số lượng dịch vụ và quy mô giám sát tăng lên.
