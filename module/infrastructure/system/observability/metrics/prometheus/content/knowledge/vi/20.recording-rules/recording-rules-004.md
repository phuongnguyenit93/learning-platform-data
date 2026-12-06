# Chu kỳ đánh giá, thứ tự quy tắc và phụ thuộc giữa kết quả trong Prometheus

## 1. Vì sao recording rule có thể cho số liệu trễ dù scrape vẫn khỏe?

Một hệ thống Prometheus theo dõi dịch vụ checkout. Ứng dụng xuất counter HTTP requests và histogram latency, Prometheus scrape mỗi 15 giây. Nhóm SRE cấu hình ba recording rules để tính:

1. Tổng số request/giây của từng job.
2. Tốc độ HTTP 5xx của từng job.
3. Tỷ lệ lỗi bằng **5xx rate / tổng request rate**.

Sau đó một alerting rule dùng tỷ lệ lỗi đã ghi để báo khi ngưỡng SLO bị vượt.

Khi load test bắt đầu, truy vấn PromQL gốc phản ứng nhanh nhưng recording rule và alert có lúc xuất hiện muộn. Sau khi đội vận hành tách các recording rules thành hai nhóm, alert bắt đầu nhận giá trị từ vòng trước hoặc không có dữ liệu ngay lúc khởi động.

Nguyên nhân có thể không nằm ở network hay scrape. **Cách Prometheus lập lịch, sắp xếp và đánh giá các rule groups** quyết định dữ liệu trung gian sẵn sàng vào thời điểm nào.

Trong bài này, chúng ta tìm hiểu chủ đề **“Chu kỳ đánh giá, thứ tự quy tắc và phụ thuộc giữa kết quả”** thuộc chương **Quy tắc ghi** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Đây là một phần trọng yếu khi vận hành Prometheus từ scrape, PromQL, TSDB đến recording/alerting rules, Grafana và quản lý hiệu năng/cardinality.

### Mục tiêu học tập

Sau bài, bạn có thể:

- Phân biệt `scrape_interval`, `evaluation_interval` và `interval` của từng rule group.
- Mô tả một vòng rule evaluation: truy vấn PromQL → tạo sample → lưu TSDB → rule tiếp theo.
- Hiểu khi nào có thể sử dụng kết quả recording rule của bước trước trong **cùng group**.
- Phân biệt thứ tự rule trong group với việc các **group khác nhau không có thứ tự phụ thuộc được bảo đảm**.
- Thiết kế dependency chain dạng DAG, không vòng lặp, có mức phân giải và phạm vi nhãn hợp lý.
- Giải thích các triệu chứng: kết quả trễ một vòng, không có dữ liệu ở startup, số liệu bậc thang, missed evaluations, stale samples và alert bị trễ.
- Sử dụng `query_offset` đúng mục đích khi dữ liệu được ingest chậm.
- Kiểm tra cấu hình bằng `promtool check config`, `promtool check rules` và unit test bằng `promtool test rules`.
- Quan sát hiệu năng rule engine qua self-metrics và giao diện/API Rules.
- Xây một lab có rule phụ thuộc theo chuỗi và unit test kết quả tại từng thời điểm.

## 2. Recording rule làm gì trong hệ thống Prometheus?

Một recording rule là một **instant PromQL expression được đánh giá định kỳ**. Kết quả vector sau khi đánh giá được ghi trở lại TSDB dưới tên metric mới.

Ví dụ:

```yaml
groups:
  - name: checkout-requests
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
```

Nếu biểu thức trả:

```text
{job="checkout"} 120
{job="billing"} 45
```

Prometheus sẽ ghi các time series:

```text
job:http_requests:rate5m{job="checkout"} 120
job:http_requests:rate5m{job="billing"} 45
```

Tên metric mới ở `record`, bộ labels đầu ra từ kết quả expression (có thể bổ sung/ghi đè bằng `labels` của group/rule), và giá trị được ghi tại timestamp của lần đánh giá.

### 2.1. Không phải exporter và không phải scrape

```mermaid
flowchart LR
    S["Ứng dụng / exporter"] -->|"HTTP scrape"| P["Prometheus ingester"]
    P --> T["TSDB: raw metrics"]
    T --> Q["PromQL rule expression"]
    E["Rule group scheduler"] --> Q
    Q --> R["Recording rule result"]
    R --> T
    T --> G["Grafana / alerting rules / API"]
```

Các recording rules **không tự gọi HTTP exporter** và không làm tăng tần suất scrape. Chúng chỉ tính trên những time series đã sẵn có trong nguồn dữ liệu của Prometheus.

### 2.2. Lợi ích và chi phí

| Lợi ích | Đổi lại phải chấp nhận |
| --- | --- |
| Dashboard không phải lặp lại PromQL nặng | Rule group phải được đánh giá liên tục |
| Có tên metric ổn định cho các biểu thức dùng chung | Phải quản lý schema tên, nhãn và đơn vị |
| Có thể dùng làm input cho alerting rules | Có lịch đánh giá, độ trễ, rủi ro thiếu series |
| Giảm truy vấn lặp trên raw metrics | Tạo **series mới** và tiêu thụ CPU, RAM, TSDB, remote write |
| Tính lại các tỷ lệ ở phạm vi đã chọn | Không thể khôi phục các chiều đã bị `sum by` loại khỏi output |

Một recording rule ghi sẵn tổng RPS theo `job` sẽ không tự cung cấp lại RPS theo `instance` hoặc `route` nếu những chiều ấy đã bị tổng hợp mất.

## 3. Ba chiếc đồng hồ: scrape, global evaluation và group interval

Prometheus có ít nhất ba nhịp liên quan đến dữ liệu:

| Tham số | Ở đâu? | Chức năng |
| --- | --- | --- |
| `global.scrape_interval` | `prometheus.yml` | Chu kỳ Prometheus thu thập metrics từ targets, mặc định thường 1 phút nếu không ghi đè |
| `scrape_configs[].scrape_interval` | Từng scrape job | Ghi đè chu kỳ scrape cho job đó |
| `global.evaluation_interval` | `prometheus.yml` | Chu kỳ đánh giá mặc định cho rule groups; mặc định 1 phút |
| `groups[].interval` | YAML rule file | Chu kỳ đánh giá riêng của group, ghi đè `global.evaluation_interval` |
| `groups[].query_offset` | YAML rule file | Dịch timestamp đánh giá của group về quá khứ; không thay đổi chu kỳ |
| `global.rule_query_offset` | `prometheus.yml` | Mức query offset mặc định cho groups không ghi đè |

Ví dụ cấu hình đầy đủ ở hai file giả định:

**prometheus.yml**

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 1m

rule_files:
  - "rules/checkout.rules.yml"

scrape_configs:
  - job_name: checkout-api
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["127.0.0.1:8080"]
```

**rules/checkout.rules.yml**

```yaml
groups:
  - name: checkout-fast
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job) (rate(http_requests_total[5m]))

  - name: checkout-capacity
    interval: 5m
    rules:
      - record: job:http_requests:rate1h
        expr: sum by(job) (rate(http_requests_total[1h]))
```

Điều này có nghĩa:

- Prometheus **cố scrape** checkout mỗi 15 giây.
- `checkout-fast` được đánh giá theo nhịp 30 giây.
- `checkout-capacity` được đánh giá theo nhịp 5 phút.
- Một group khác không khai báo `interval` sẽ dùng `global.evaluation_interval=1m`.

**Quan trọng:** `rate(...[5m])` có **cửa sổ lấy mẫu 5 phút**, còn `interval: 30s` là **chu kỳ thực thi truy vấn**. Hai đại lượng hoàn toàn khác nhau.

### 3.1. Không có công thức bắt buộc evaluation_interval = scrape_interval

Bạn có thể scrape 15s và đánh giá rule 30s. Bạn cũng có thể scrape 30s và đánh giá một group 15s, nhưng lúc đó có nhiều lần evaluate diễn ra giữa hai lần scrape mà **không có sample mới** từ target.

Chọn group interval dựa trên:

- Mức độ mới dữ liệu mà dashboard và alert cần.
- Tần suất scrape và độ trễ ingest.
- Cửa sổ rate/histogram query.
- Thời gian query thực tế, CPU/TSDB load và số groups.
- Mức độ chấp nhận missed evaluations và sampling lag.

Không chọn `interval: 1s` để kỳ vọng có một sample exporter mới mỗi giây khi scrape còn 30s.

### 3.2. Một số nhịp ví dụ, không phải thời điểm thực tế được bảo đảm

```text
Scrape 15s (minh họa):
12:00:00   12:00:15   12:00:30   12:00:45   12:01:00
    ●          ●          ●          ●          ●

Group A 30s (minh họa):
12:00:00               12:00:30               12:01:00
    ◆                      ◆                      ◆

Group B 60s (minh họa):
12:00:00                                        12:01:00
    ◇                                               ◇
```

Trong server thực, nhóm có lịch/slotted timestamp do scheduler xác định; **không nên giả định mọi group đều bắt đầu vào đúng giây 00 của mỗi phút** hoặc đồng bộ chính xác với scrape. Trước thời điểm query, các scrapes có thể còn đang chạy; dữ liệu mới nhất chưa chắc đã được ingest.

## 4. Một lần evaluation bao gồm những bước nào?

Với một recording rule:

1. Đến thời điểm đánh giá theo lịch của **rule group**.
2. Prometheus chạy PromQL expression tại timestamp đánh giá của group (có tính đến `query_offset` nếu có).
3. Expression nhận dữ liệu TSDB sẵn có cho timestamp đó và trả instant vector.
4. Recording rule tạo tên metric đầu ra và áp dụng các labels đã cấu hình.
5. Engine kiểm tra số series/limit, xử lý lỗi query nếu có và ghi samples đầu ra.
6. Những rules tiếp theo được evaluate theo cơ chế group, có thể sử dụng metric đã ghi trước đó khi phụ thuộc được bảo đảm.
7. Group hoàn tất chu kỳ; hệ thống ghi lại thời gian và trạng thái đánh giá.

```mermaid
flowchart TD
    A["Đến lần đánh giá group"] --> B["Chọn evaluation timestamp"]
    B --> C["Rule 1: chạy PromQL"]
    C --> D["Rule 1: ghi metric mới vào TSDB"]
    D --> E["Rule 2: đọc kết quả Rule 1"]
    E --> F["Rule 2: ghi metric mới"]
    F --> G["Alerting rule: đọc metric Rule 2"]
    G --> H["Cập nhật trạng thái pending/firing"]
    H --> I["Kết thúc group, ghi monitoring metrics"]
```

Sơ đồ thể hiện mô hình **sequential mặc định của một group** có thứ tự phụ thuộc. Khi bật feature flag đánh giá độc lập đồng thời, một số rules không phụ thuộc có thể chạy song song, nhưng các quan hệ phụ thuộc mà engine phát hiện vẫn cần được tôn trọng.

### 4.1. “Cùng evaluation timestamp” không có nghĩa cùng wall-clock execution instant

Trong một group mặc định, rules được chạy **theo thứ tự** nhưng cùng timestamp logic của vòng đánh giá. Ví dụ Rule 1 mất 200ms, Rule 2 mất 30ms. Cả hai vẫn tính trên một evaluation timestamp của group, không phải “Rule 2 lấy thời gian thực hơn 230ms”.

Đặc điểm này giúp rule phụ thuộc tránh trộn hai thời điểm logic khác nhau trong cùng vòng.

### 4.2. Những sample mới được tạo không tự có lịch sử

Một recording rule vừa được thêm lúc 14:00 sẽ bắt đầu tạo samples theo các lần evaluate sau đó. Nó **không tự điền** kết quả cho 7 ngày trước chỉ vì raw metrics trong TSDB có lịch sử 7 ngày.

Muốn có lịch sử recording rule cần cơ chế backfill riêng, được kiểm soát và đối chiếu phiên bản công cụ. Đừng để dashboard truy vấn historical recording rule rồi kết luận raw data đã biến mất.

## 5. Thứ tự rule bên trong một group

Theo chế độ đánh giá thông thường, Prometheus duyệt các rules trong một group theo **thứ tự chúng xuất hiện trong danh sách `rules`**. Đây không chỉ là thứ tự trình bày cho con người; nó quyết định liệu kết quả trung gian có sẵn cho rule sau **trong cùng lần đánh giá**.

Ví dụ:

```yaml
groups:
  - name: checkout-slo
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job) (rate(http_requests_total[5m]))

      - record: job:http_errors:rate5m
        expr: |
          sum by(job) (
            rate(http_requests_total{status=~"5.."}[5m])
          )

      - record: job:http_error_ratio:ratio5m
        expr: |
          job:http_errors:rate5m
          /
          on(job)
          job:http_requests:rate5m

      - alert: CheckoutHighErrorRatio
        expr: |
          (job:http_error_ratio:ratio5m > 0.05)
          and on(job)
          (job:http_requests:rate5m > 1)
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "HTTP 5xx ratio cao ở job {{ $labels.job }}"
```

Đọc thứ tự:

- Rule 1 tạo tổng RPS.
- Rule 2 tạo error RPS.
- Rule 3 dùng **hai metrics do Rule 1 và Rule 2 vừa ghi** để tính tỷ lệ.
- Alerting rule dùng ratio của Rule 3 cùng request rate của Rule 1.

Trong kịch bản này, nếu các inputs hợp lệ, tất cả sử dụng **một timestamp đánh giá chung** tại mỗi chu kỳ của group.

### 5.1. Điều kiện để dependency chain thực sự hoạt động

1. Rules cần thuộc **cùng một group**.
2. Producer đứng **trước** consumer trong `rules` ở chế độ sequential.
3. Consumer phải tham chiếu **đúng metric name và labels** mà producer tạo ra.
4. Producer có kết quả tại timestamp đã chọn, không bị lỗi hoặc empty.
5. Các phiên bản/feature flags của engine cần được hiểu; nếu có parallel rule evaluation, dependency thực sự phải được nhận diện.
6. Không có recording rule khác ghi trùng metric name/labelset không kiểm soát.

Sắp xếp đúng **chưa đủ** khi metric thiếu hoặc PromQL matcher không khớp.

### 5.2. Group list và file order không tương đương dependency order

Nếu bạn đặt group A trước group B trong cùng YAML:

```yaml
groups:
  - name: producer
    # ...
  - name: consumer
    # ...
```

điều đó **không bảo đảm** Group A hoàn tất trước Group B. Không xây pipeline bắt buộc phải đọc “giá trị của cùng tick” bằng cách chỉ dựa vào thứ tự các group trong file.

## 6. Rule phụ thuộc mà đặt sai thứ tự sẽ xảy ra gì?

Giả sử trong cùng group, Rule C sử dụng metric do Rule A ghi nhưng lại đứng **trước** A:

```yaml
groups:
  - name: reversed-example
    interval: 30s
    rules:
      - record: job:http_error_ratio:ratio5m
        expr: job:http_errors:rate5m / on(job) job:http_requests:rate5m

      - record: job:http_requests:rate5m
        expr: sum by(job) (rate(http_requests_total[5m]))

      - record: job:http_errors:rate5m
        expr: sum by(job) (rate(http_requests_total{status=~"5.."}[5m]))
```

Trong chế độ sequential thông thường:

- Khi ratio được đánh giá, request/error rates **chưa được cập nhật ở chu kỳ hiện tại**.
- Nếu TSDB đã có mẫu của các metrics này từ một chu kỳ trước và còn nằm trong lookback, ratio có thể dùng **giá trị cũ**.
- Nếu chưa từng có samples của các metrics đó, query ratio có thể trả **vector rỗng**.
- Kết quả có thể trông như “trễ một nhịp”, nhưng độ trễ không được bảo đảm luôn đúng một tick vì lookback, missed evaluations, staleness và input availability còn ảnh hưởng.

**Không có cảnh báo bắt buộc về một dependency order sai nếu biểu thức PromQL vẫn đúng cú pháp.** Đây là lỗi ngữ nghĩa có thể âm thầm ảnh hưởng dashboard và alert.

### 6.1. Sửa đúng thứ tự producer → consumer

```text
Raw counters
  ├── job:http_requests:rate5m
  └── job:http_errors:rate5m
              ↓
       job:http_error_ratio:ratio5m
              ↓
       CheckoutHighErrorRatio
```

Đặt hai producers trước ratio, rồi đặt alert sau ratio. Test kết quả theo nhiều timestamps, đặc biệt sau khởi động/reload và sau một lần gián đoạn ingest.

## 7. Các group khác nhau chạy độc lập: không có “thứ tự toàn cục”

Trong Prometheus, rule groups có lịch chạy riêng, có thể thực thi đồng thời. Vì vậy group này **không có cơ chế dependency scheduling** đảm bảo đợi group khác hoàn thành rồi mới chạy, dù hai group cùng khai báo `interval: 30s`.

Ví dụ cấu hình **nguy hiểm nếu cần kết quả đồng bộ cùng tick**:

```yaml
groups:
  - name: requests-producer
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job) (rate(http_requests_total[5m]))

  - name: error-ratio-consumer
    interval: 30s
    rules:
      - record: job:http_error_ratio:ratio5m
        expr: |
          sum by(job) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
          /
          on(job)
          job:http_requests:rate5m
```

Tại một thời điểm thực tế:

- Consumer có thể bắt đầu trước producer cập nhật timestamp mới.
- Consumer có thể thấy một giá trị producer cũ nhưng vẫn hợp lệ về lookback.
- Consumer có thể không thấy producer tại lần đầu chạy hoặc sau lỗi.
- Cách chạy giữa groups có thể khác sau reload, scale CPU hoặc thay đổi thời lượng query.

Việc đặt group đầu tiên trong YAML hoặc lưu group A ở file được load trước file B **không giải quyết** vấn đề thứ tự.

### 7.1. Thiết kế an toàn cho phụ thuộc chặt

Nếu consumer **bắt buộc dùng kết quả cùng evaluation timestamp**, ưu tiên đặt producer và consumer trong **cùng rule group**, theo đúng thứ tự.

Nếu hai nhóm cần độc lập để scale, hãy xem dependency qua group boundary là một **hợp đồng dữ liệu có độ trễ**:

- Consumer chấp nhận dùng bản ghi gần nhất từ producer hay không?
- Độ trễ tối đa chấp nhận được là bao nhiêu?
- Cần query offset hay phạm vi lịch sử khác?
- Làm thế nào biết producer đã bỏ lỡ lần evaluate?
- Missing/stale producer phải được alert riêng như thế nào?

Không kỳ vọng “đặt hai group interval bằng nhau” tự tạo đồng bộ.

### 7.2. group_eval_order trong unit test không phải production scheduler

`promtool test rules` hỗ trợ một trường `group_eval_order` trong test YAML để **cố định thứ tự các rule groups trong phạm vi unit test** ở một timestamp. Tính năng này giúp kiểm thử kết quả có tính quyết định.

Nó **không** cấu hình thứ tự thực thi groups trong Prometheus production. Một bài test có `group_eval_order: [producer, consumer]` PASS không chứng minh deployment production sẽ giữ thứ tự đó.

Nếu thiết kế đòi hỏi thứ tự cố định giữa groups, hãy sửa kiến trúc rule, không dựa vào thứ tự chỉ có trong test.

## 8. Feature flag concurrent-rule-eval: ngoại lệ quan trọng

Tài liệu Prometheus mô tả mặc định **rules trong cùng group được đánh giá tuần tự**, nhưng một số phiên bản hỗ trợ feature flag:

```text
--enable-feature=concurrent-rule-eval
```

Khi bật feature này, engine có thể đánh giá **những rules được xác định là độc lập** cùng lúc, nhằm giảm thời gian chờ. Những rule có dependency mà engine phát hiện vẫn phải được điều phối phù hợp.

### 8.1. Vì sao cần đề cập đến flag này?

Khi so sánh tài liệu, log và performance trên nhiều clusters, không nên khẳng định “mọi rule trong group luôn luôn chạy từng cái một” bất kể cấu hình.

Trong chế độ thông thường, danh sách `rules` là thứ tự tuần tự. Khi bật concurrent mode, thứ tự thực tế của **những rules độc lập** có thể không còn nối tiếp đúng từng dòng, trong khi một dependency chain được nhận diện vẫn cần thứ tự dữ liệu.

### 8.2. Hướng thiết kế an toàn

- Ghi rõ version Prometheus và feature flags ở môi trường đang chạy.
- Đặt dependency rõ qua metric names cụ thể; tránh vòng lặp và alias khiến quan hệ khó hiểu.
- Không dựa vào thứ tự side effects giữa các rules độc lập.
- Đừng dùng concurrency để “chữa” một dependency chain quá dài mà không kiểm tra tải query và query timeouts.
- Kiểm thử bằng `promtool`/integration test với version/feature flags của production khi behavior có thể thay đổi.

Tài liệu tham khảo: [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/) và [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).

## 9. Thiết kế cây phụ thuộc dạng DAG

Một hệ thống có nhiều recording rules nên mô hình hóa dependencies như một **directed acyclic graph — DAG**, có các nút là metric đầu vào/đầu ra và cạnh là phép sử dụng kết quả.

```mermaid
flowchart TD
    R["http_requests_total (raw counter)"] --> A["A: job:http_requests:rate5m"]
    R --> B["B: job:http_errors:rate5m"]
    A --> C["C: job:http_error_ratio:ratio5m"]
    B --> C
    C --> D["D: alert CheckoutHighErrorRatio"]
    A --> D
    R --> E["E: job:http_requests:rate1h (độc lập)"]
```

Một DAG rõ ràng giúp:

- Xác định producers trước consumers.
- Quyết định chain nào cần ở cùng group.
- Dự đoán nếu một producer lỗi sẽ ảnh hưởng đến các consumers nào.
- Chọn group interval theo độ tươi dữ liệu mà alert/dashboard cần.
- Tránh tính trùng biểu thức nặng ở nhiều rules.

### 9.1. Không tạo dependency vòng

Ví dụ **không nên làm**:

```yaml
groups:
  - name: cyclic-bad-example
    rules:
      - record: lab:metric_a
        expr: lab:metric_b + 1

      - record: lab:metric_b
        expr: lab:metric_a + 1
```

Dù hai expression có thể hợp lệ về cú pháp, chúng không biểu diễn một DAG không vòng. Kết quả có thể phụ thuộc vào sample cũ và tạo một phản hồi lặp qua nhiều evaluation ticks, hoặc mất dữ liệu ở startup.

Không kỳ vọng Prometheus tự giải phương trình đồng thời hay phát hiện mọi chu trình logic. Thiết kế lại sao cho producers dựa trên **raw input hoặc một tầng kết quả thấp hơn**, không dựa lẫn nhau thành vòng.

### 9.2. Chọn số tầng hợp lý

Một chain 8 tầng, mỗi tầng có biểu thức phức tạp, kéo dài thời gian đánh giá toàn group và làm việc debug khó hơn.

Hãy cân nhắc:

- Rule tổng hợp nào thật sự được dùng lại?
- Có thể tính ratio từ hai rates đã ghi thay vì tạo thêm năm lớp alias không?
- Có thể đặt những nhánh độc lập sang group khác mà không tạo phụ thuộc chéo?
- Một vài biểu thức ít dùng có thể để Grafana truy vấn trực tiếp thay vì ghi thêm series?

Ưu tiên một DAG **ngắn, dễ mô tả và có unit tests**.

## 10. Chu kỳ đánh giá khác độ dài cửa sổ PromQL

Ba tham số có thể cùng xuất hiện trong một hệ thống:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
```

```yaml
groups:
  - name: api-rates
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job) (rate(http_requests_total[5m]))
```

Ở đây:

- Scrape cố lấy mẫu mỗi `15s`.
- Group tính lại metric mỗi `30s`.
- Mỗi lần tính, `rate()` sử dụng những raw samples trong **5 phút trước evaluation timestamp**.

Vì vậy một sample mới của recording rule **không đại diện chính xác “30 giây dữ liệu”**. Nó là kết quả của truy vấn trên cửa sổ 5 phút, được ghi mỗi 30 giây.

### 10.1. Vì sao output có dạng bậc thang?

Nếu Grafana query một recording rule chạy mỗi 1 phút nhưng panel refresh 5 giây, nhiều lần refresh có thể hiển thị **cùng sample gần nhất**, cho cảm giác đồ thị bước bậc.

Đây không phải lỗi: panel refresh không buộc rule group tính lại ngay. Nếu cần độ phân giải thời gian cao hơn, đánh giá trade-off giữa group interval, chi phí rule query và tần suất scrape.

### 10.2. Query nhanh hơn scrape dễ gặp dữ liệu cũ

Giả sử scrape 30s và evaluation 10s:

```text
Scrape:  00s         30s         60s
         ●-----------●-----------●
Eval:    00s 10s 20s 30s 40s 50s 60s
         ◆   ◆   ◆   ◆   ◆   ◆   ◆
```

Tại 10s/20s, exporter chưa có sample scrape mới trong ví dụ. `rate(...[5m])` có thể trả giá trị không thay đổi hoặc gần nhau dù rule mới được evaluate. Một số query có thể trống nếu cửa sổ ngắn và chưa đủ hai samples.

### 10.3. Một phút evaluation không đồng nghĩa một phút trễ cố định

Độ trễ có nhiều thành phần:

```text
tín hiệu phát sinh
  → đợi scrape tiếp theo
  → scrape + ingest xong
  → đợi rule group evaluate
  → PromQL thực thi + ghi result
  → dashboard/alert query hoặc notification pipeline
```

Độ trễ quan sát cuối phụ thuộc tương quan pha của các chu kỳ, thời gian xử lý, cache/query và những lần evaluate bị bỏ qua. Không cộng máy móc 15s+30s rồi cam kết toàn hệ thống phản ứng trong đúng 45s.

## 11. query_offset: xử lý dữ liệu đến chậm, không phải điều chỉnh chu kỳ

Một metric được scrape nhưng ingest trễ hoặc dữ liệu đến từ remote write target có thể chưa sẵn sàng tại evaluation timestamp mới nhất. Khi đó rule có thể thiếu một hoặc nhiều raw series.

Prometheus hỗ trợ group-level `query_offset`: đánh giá biểu thức tại một timestamp **lùi về quá khứ** so với lịch group.

Ví dụ:

```yaml
groups:
  - name: delayed-ingest-rates
    interval: 30s
    query_offset: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job) (rate(http_requests_total[5m]))
```

Cấu hình này **không làm group chạy mỗi 1 phút**; nó vẫn được kích hoạt theo `interval: 30s`, nhưng truy vấn ở timestamp lùi 1 phút để chờ dữ liệu đến đủ.

### 11.1. Global default và per-group override

Trong `prometheus.yml` của các phiên bản hỗ trợ:

```yaml
global:
  evaluation_interval: 1m
  rule_query_offset: 30s
```

Một group:

```yaml
groups:
  - name: checkout-rates
    interval: 30s
    query_offset: 45s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job) (rate(http_requests_total[5m]))
```

Group này áp dụng mức `45s`, ghi đè global offset `30s`. Phải xác minh những fields này được phiên bản Prometheus đang dùng hỗ trợ; không sao chép vào môi trường legacy rồi giả định sẽ hoạt động.

### 11.2. Khác với PromQL offset trên selector

`query_offset` của group điều chỉnh **evaluation timestamp của toàn group**. Còn PromQL:

```promql
rate(http_requests_total[5m] offset 1m)
```

chỉ dịch cửa sổ truy vấn **của selector tương ứng**.

Không trộn vô tình cả hai:

```yaml
query_offset: 1m
rules:
  - record: job:http_requests:rate5m
    expr: sum by(job)(rate(http_requests_total[5m] offset 1m))
```

Trong tình huống này dữ liệu input còn bị lấy lùi thêm một phút ở selector, khiến kết quả xa hiện tại hơn dự kiến. Đây có thể là chủ ý khi phân tích lịch sử, nhưng không phải default để chữa delayed ingest.

### 11.3. Offset có thể làm dashboard hiển thị “chậm”

Khi `query_offset` được áp dụng, result được đánh giá theo timestamp lịch sử. Cần phân biệt **sample timestamp** của recording rule với wall-clock time khi rule engine chạy.

Một dashboard hỏi “latest sample” có thể thấy dữ liệu mới nhất mang timestamp đã được lùi, dù rule group vẫn evaluate đều. Chỉ dùng offset đủ để dữ liệu đầu vào sẵn sàng; theo dõi hậu quả với alert `for`, staleness và yêu cầu độ tươi của dashboard.

### 11.4. Offset không tạo thứ tự giữa groups

Dù group B có `query_offset: 30s`, điều đó không bảo đảm group A có kết quả đúng 30 giây trước, vì:

- A có thể missed evaluation.
- A và B có các pha/timestamps và intervals khác nhau.
- A có thể chưa được load hoặc query A trả empty.
- Offset không tạo cơ chế chờ producer hoàn thành.

Nếu phải có **same-cycle consistency** giữa producer và consumer, đặt chúng trong cùng group.

## 12. Alerting rule phụ thuộc recording rule: tác động đến for

Trong một group, một alerting rule có thể đọc kết quả recording rule phía trước.

```yaml
groups:
  - name: checkout-errors
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job)(rate(http_requests_total[5m]))

      - record: job:http_errors:rate5m
        expr: sum by(job)(rate(http_requests_total{status=~"5.."}[5m]))

      - alert: CheckoutErrorRateHigh
        expr: |
          (
            job:http_errors:rate5m
            /
            on(job)
            job:http_requests:rate5m
          ) > 0.05
        for: 5m
        labels:
          severity: warning
```

Điều cần hiểu:

- `for: 5m` là yêu cầu điều kiện alert tồn tại trong khoảng thời gian đánh giá, **không** có nghĩa Prometheus tự scrape thường xuyên hơn trong 5 phút.
- Alert chỉ được xét lại theo group interval (30s trong ví dụ).
- Phải có những evaluation hợp lệ để cập nhật pending/firing; lỗi hoặc thiếu dữ liệu có thể ảnh hưởng trạng thái alert.
- Nếu alert đứng trước recording rule producer, nó có thể đọc sample cũ/empty như một query khác.
- Khi group có query offset hoặc missed evaluations, thời điểm alert thể hiện và phản ứng thực tế cần được kiểm tra theo môi trường.

### 12.1. Độ trễ phát alert không chỉ là for

Một công thức khái niệm:

```text
Độ trễ phát hiện ≈ scrape/ingest wait
                + đợi đến group eval
                + thời gian xử lý queries
                + for duration (nếu có)
                + nhịp/độ trễ còn lại của alert pipeline
```

Đây **không phải phép cộng chính xác** vì phase, query offset, missed evaluations và notification pipeline khác nhau. Thử nghiệm cảnh báo bằng synthetic time series và timeline giúp biết hành vi thực.

### 12.2. Không có lỗi HTTP không giống numerator = 0

Với PromQL:

```promql
sum by(job) (rate(http_requests_total{status=~"5.."}[5m]))
```

nếu job chưa có series HTTP 5xx nào, phép tổng hợp có thể trả **không có series** cho job thay vì một sample 0. Khi chia với total rate, kết quả ratio cũng có thể không có series, dù total RPS >0.

Nếu dashboard cần ratio bằng 0 khi có traffic nhưng không có lỗi, một mẫu xử lý có điều kiện là:

```promql
(
  sum by(job) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  or on(job)
  (
    0 * sum by(job) (
      rate(http_requests_total[5m])
    )
  )
)
/
on(job)
sum by(job) (
  rate(http_requests_total[5m])
)
```

`or on(job)` thêm mẫu 0 cho job **có total traffic series** nhưng không có error series; nó **không** biến job mất toàn bộ exporter thành khỏe. Khi mẫu số bằng 0, cần chính sách no-traffic riêng. Trước khi đưa vào recording rule/alert, xác minh labels và ngữ nghĩa để không che dữ liệu thiếu.

## 13. Trường hợp producer không có kết quả

Một recording rule có thể tạo **vector rỗng** dù PromQL hợp lệ:

- Counter đầu vào chưa có đủ hai samples để tính `rate(...[5m])`.
- Source service chưa có target hoặc chưa phát metric.
- Metrics bị metric relabeling loại trước ingest.
- Query matcher `job`/`instance`/`status` không khớp labels thật.
- Một vector matching operator đòi hỏi nhãn phù hợp nhưng không có match.
- Target vừa bị stale hoặc series không hiện diện trong lookback.

Ví dụ producer:

```promql
sum by(job)(rate(http_requests_total{job="checkout-api"}[5m]))
```

Nếu chỉ có một sample counter tại thời điểm đầu, `rate` không thể tính tốc độ tin cậy. Kết quả không có series → consumer phụ thuộc cũng không có series.

### 13.1. Không dùng vector(0) để che mọi trường hợp rỗng

```promql
sum(rate(http_requests_total[5m])) or vector(0)
```

Biểu thức này có thể trả 0 khi query không có dữ liệu. Nhưng việc không có metric do scrape fail hoặc service discovery sai sẽ bị hiểu nhầm là RPS=0, nguy hiểm với alert và dashboard.

Chỉ áp dụng zero-fill khi bạn đã thiết kế **inventory và semantics no-data**, không phải chữa mọi lỗi nguồn.

### 13.2. Nếu producer lỗi, consumer không được bảo đảm dùng giá trị mới

Một rule bị lỗi query, vượt series limit hoặc miss evaluate có thể không ghi sample của vòng đó. Consumer có thể đọc sample trước đó còn trong lookback hoặc mất series, tùy timestamp/staleness. Đây là lý do cần self-monitoring **rule engine**, không chỉ target `up`.

### 13.3. Series biến mất sau rule reconfigure

Nếu một recording rule từng ghi 100 series nhưng bây giờ chỉ ghi 80 series vì query/filter thay đổi, các series cũ có thể được đánh dấu stale theo cơ chế TSDB/rule engine. Dashboard cần xử lý thời điểm chuyển tiếp; không coi “không thấy sample” luôn bằng 0.

Thay đổi tên metric, nhóm nhãn và rule group sau release cũng làm series identity thay đổi. Nên có migration và thử nghiệm query trước/sau rollout.

## 14. Missed evaluations: khi một group chạy lâu hơn interval

Rule group không thể liên tục khởi chạy các chu kỳ mới trong khi chu kỳ trước vẫn chưa hoàn tất. Nếu tổng thời gian xử lý vượt group interval, những evaluation ticks tiếp theo có thể bị **bỏ qua**.

Ví dụ:

```text
Group interval = 30s
Evaluation cycle bắt đầu 10:00:00, query phức tạp chạy 74s.

10:00:00  [==================== group đang chạy ====================]
10:00:30             x  tick bị miss
10:01:00                               x  tick có thể bị miss
10:01:14  group hoàn tất
10:01:30  tick tiếp theo có thể bắt đầu nếu scheduler sẵn sàng
```

Các timestamps minh họa, không phải một cam kết chính xác về pha/ticker của Prometheus. Kết quả là recording metric có thể có **lỗ hổng theo thời gian**, alert phản ứng muộn hoặc biểu đồ bước bậc lớn.

### 14.1. Nguyên nhân làm group evaluation chậm

- Query quét nhiều triệu raw series.
- `rate(...[1h])` được tính trên quá nhiều labelsets hoặc cửa sổ dài.
- `histogram_quantile` phải tổng hợp rất nhiều classic histogram buckets.
- PromQL vector matching có tập dữ liệu lớn hoặc duplicate labels.
- TSDB/CPU/memory/IO của Prometheus bị quá tải.
- Group có một chuỗi nhiều rules nặng cần chạy nối tiếp.
- Nhiều groups cùng lúc tăng tải query hệ thống.
- Query timeout hoặc series limit do cấu hình/rule bị vượt.

### 14.2. Tín hiệu self-monitoring quan trọng

Với một Prometheus có tự scrape, thường có những metrics như:

```promql
prometheus_rule_group_last_duration_seconds
```

```promql
rate(prometheus_rule_group_iterations_missed_total[5m])
```

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

Metric names, labels và khả năng xuất phụ thuộc version/runtime; hãy xác nhận trong self-scrape của Prometheus đang chạy.

| Metric | Câu hỏi |
| --- | --- |
| `prometheus_rule_group_last_duration_seconds` | Lần đánh giá group gần nhất tốn bao lâu? |
| `prometheus_rule_group_iterations_missed_total` | Có bỏ lỡ những chu kỳ do group quá chậm không? |
| `prometheus_rule_evaluation_failures_total` | Rule engine đã ghi nhận lỗi đánh giá bao nhiêu lần? |
| `prometheus_rule_group_last_evaluation_timestamp_seconds` (nếu có) | Lần đánh giá gần nhất theo timestamp là khi nào? |

Nếu hệ thống có nhiều groups, xem metric theo label `rule_group` hoặc các labels thực tế mà server dùng. Không giả định nhãn luôn là tên ngắn trong YAML; Prometheus có thể định danh group bằng tên gắn file/path.

### 14.3. So duration với interval

Nếu group có `interval: 30s` mà duration thường ~28s, headroom rất ít. Một đợt query chậm hơn có thể gây missed evaluation.

Không đặt một alert chung “duration > 0.8 × interval” nếu chưa biết cách biểu diễn per-group interval trên metrics đang dùng. Khi có metric interval do phiên bản cung cấp, có thể so trực tiếp; nếu không, tạo rule/dashboard có ngưỡng phù hợp với nhóm.

## 15. Limit số series đầu ra của recording rules

Rule group có thể cấu hình `limit` để giới hạn số output series mỗi recording rule và số alerts mà alerting rule sinh ra:

```yaml
groups:
  - name: checkout-controlled
    interval: 1m
    limit: 1000
    rules:
      - record: job_route:http_requests:rate5m
        expr: |
          sum by(job, route) (
            rate(http_requests_total[5m])
          )
```

Khi một rule vượt giới hạn, evaluation được coi là lỗi và các series đầu ra của rule đó **bị loại cho lần đánh giá ấy** theo quy tắc của Prometheus. Đây là cơ chế bảo vệ, **không** phải một cách chọn “1000 series đầu tiên” và cũng không thay thế thiết kế nhãn tốt.

### 15.1. Hậu quả với dependency chain

Nếu producer có hơn 1000 route labels và không ghi được kết quả kỳ này, consumer có thể không có mẫu mới. Nếu vẫn có sample cũ, query có thể nhìn thấy giá trị trễ tùy staleness/lookback. Alert hoặc dashboard downstream vì thế có thể lỗi/empty mà không phải do biểu thức của consumer.

### 15.2. Tránh cardinality cao ngay tại nguồn

Các nhãn như `user_id`, `request_id`, raw URL, timestamp động hoặc order ID là lựa chọn nguy hiểm cho metrics HTTP. Nếu ghi recording rule `sum by(job,user_id)`, bạn chỉ tạo thêm series trên tập nhãn có thể vô hạn.

Thiết kế route template và labels hữu hạn trước, rồi chọn mức tổng hợp phù hợp:

```promql
sum by(job, route)(rate(http_requests_total[5m]))
```

Nếu muốn tính tỷ lệ lỗi job, thường chỉ cần `job`. Không giữ `instance`/`pod` một cách không cần thiết nếu mục tiêu là service-level alert.

## 16. Labels và metric names cũng là hợp đồng phụ thuộc

Một consumer chỉ nhìn thấy series producer khi **tên metric và bộ nhãn phù hợp**.

Ví dụ producer:

```yaml
- record: job:http_requests:rate5m
  expr: |
    sum by (job, cluster) (
      rate(http_requests_total[5m])
    )
```

Consumer:

```promql
job:http_requests:rate5m{job="checkout",cluster="prod-east"}
```

Nếu sau một deployment producer đổi sang `sum by(job)` và bỏ `cluster`, consumer matcher có `cluster="prod-east"` sẽ không tìm thấy series.

### 16.1. Group labels và rule labels

Prometheus cho phép định nghĩa labels chung ở group hoặc tại từng rule:

```yaml
groups:
  - name: checkout-observability
    labels:
      team: payments
      environment: production
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job)(rate(http_requests_total[5m]))
        labels:
          team: commerce
```

Ở ví dụ trên, `team` ở **rule** sẽ ghi đè `team` ở **group** nếu trùng key. Các labels mới hoặc bị override sẽ trở thành một phần series identity của recording metric.

Không dùng label constant ghi đè `job`/`cluster` có ý nghĩa mà không đánh giá tác động tới consumers.

### 16.2. Tránh xung đột metric name và labels

Hai recording rules cùng tạo metric name và labelset giống nhau tại cùng timestamp có thể gây xung đột ghi sample hoặc hành vi khó kiểm soát, đặc biệt khi chúng ở nhiều group. Đặt names theo scope và aggregation rõ ràng; phân chia ownership của series.

Ví dụ naming convention được khuyến nghị thường có dạng:

```text
level:metric:operations
job:http_requests:rate5m
job:http_errors:rate5m
job:http_error_ratio:ratio5m
```

Trong hệ thống thực, chuẩn tên của tổ chức cần đủ rõ để tránh hai nhóm cùng sở hữu `job:http_requests:rate5m` nhưng dùng các bộ lọc hoặc đơn vị khác nhau.

### 16.3. Những nhãn đã bỏ sẽ không thể khôi phục từ recording series

Nếu ghi `sum by(job)`, dashboard sau này không thể tách chính xác thành `status`/`route` từ time series đã tổng hợp đó. Hãy quyết định **mức tổng hợp** theo các consumer thực tế; khi cần nhiều cấp, thiết kế rules ở các cấp riêng và theo dõi chi phí.

## 17. Không tính average của ratio hay quantile đã tổng hợp

Dependency chain có thể đúng thứ tự nhưng **sai toán học**.

### 17.1. Ratio phải dùng tổng tử số/tổng mẫu số

Sai:

```promql
avg by(cluster) (
  job:http_error_ratio:ratio5m
)
```

Nếu job A xử lý 10 RPS và job B xử lý 1000 RPS, lấy trung bình hai tỷ lệ lỗi cho chúng trọng số như nhau.

Đúng hơn, khi muốn error ratio toàn cluster:

```promql
sum by(cluster) (
  job:http_errors:rate5m
)
/
sum by(cluster) (
  job:http_requests:rate5m
)
```

Điều này yêu cầu hai recording metrics còn nhãn `cluster`. Nếu producer đã loại nhãn đó, phải điều chỉnh producer/chain.

### 17.2. Không trung bình p95 của các replicas

Nếu mỗi instance có p95 latency riêng, lấy `avg by(service)(instance:p95)` không cho p95 của tổng requests. Với classic histogram, ghi bucket rates đã gộp và **giữ `le`**:

```yaml
groups:
  - name: checkout-latency
    interval: 30s
    rules:
      - record: service:http_duration_seconds_bucket:rate5m
        expr: |
          sum by(service, le) (
            rate(http_request_duration_seconds_bucket[5m])
          )

      - record: service:http_duration_seconds:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            service:http_duration_seconds_bucket:rate5m
          )
```

Đây là một dependency chain hợp lệ trong cùng group, và đúng mô hình classic histogram khi input có buckets tương thích. Nếu nguồn dùng native histograms, cần truy vấn và naming phù hợp khác; không dùng `le` của classic một cách máy móc.

### 17.3. Không gọi rate() lần nữa lên recording metric đã là rate

Recording metric `service:http_duration_seconds_bucket:rate5m` lưu **bucket rates**, không phải cumulative counters gốc. Query:

```promql
rate(service:http_duration_seconds_bucket:rate5m[5m])
```

không phải cách “làm mượt thêm” histogram; nó tính đạo hàm của những rate values và sai đơn vị. Consumer dùng trực tiếp metric đã ghi khi muốn tính p95 từ bucket rates.

## 18. Bảo đảm group evaluation không quá đắt

Có nhiều rule độc lập, cùng dùng raw metrics hàng trăm nghìn series, mỗi query chạy hàng giây. Nếu đặt tất cả trong một group, **thời gian group** có thể là tổng thời gian từng query ở chế độ sequential thông thường.

Các kỹ thuật:

1. **Đo self-metrics trước**: duration, missed iterations và failures.
2. **Loại cardinality vô ích ở nguồn**: raw URL/request ID, label fan-out, duplicate scrape.
3. **Chọn window phù hợp**: không dùng `[1h]` cho mọi dashboard cần phản hồi nhanh.
4. **Tối ưu expression**: tính `rate` từng counter rồi aggregate; tránh repeated joins không cần thiết.
5. **Chia nhánh độc lập thành các groups** nếu cần concurrency — nhưng không tách producers/consumers có dependency chặt qua ranh giới group.
6. **Giữ group interval phù hợp** với query cost và latency mục tiêu.
7. **Dùng recording rules nhiều tầng có chọn lọc**, không tạo vô hạn tầng.
8. **Thử tác động sau thay đổi**: so duration/missed evaluations và chất lượng alert.

### 18.1. Vì sao không cứ giảm interval cho nhanh?

Nếu một group mất trung bình 12s và bạn đặt interval 10s, các chu kỳ liên tiếp có nguy cơ bị miss; kết quả có thể **ít samples hơn** chứ không mới hơn. Không thể khắc phục query nặng bằng lịch chạy dày hơn.

### 18.2. Vì sao tăng interval cũng có giá?

Tăng group interval từ 30s lên 5m giúp giảm số lần chạy query, nhưng dashboard/alert chỉ được refresh theo vòng 5m. Nếu alert cần phát hiện SLO mất trong vài phút, lựa chọn này không còn phù hợp.

### 18.3. Không phải group nào cũng cần một cadence

- Group chứa alerts nhạy về availability: interval ngắn phù hợp, có headroom.
- Group tính weekly capacity trends: interval dài hơn.
- Group dùng queries phức tạp, phục vụ reporting: đánh giá cost/latency và có thể tách.
- Group có dependency chain: **chọn một interval chung cho tất cả mắt xích** trong group, chấp nhận trade-off hoặc thiết kế lại chain.

## 19. Unit testing rules: xác minh thứ tự và kết quả theo thời điểm

Prometheus cung cấp `promtool test rules` để kiểm thử rules từ YAML và synthetic time series. Đây là cách quan trọng để bắt lỗi dependency order mà `promtool check rules` chỉ kiểm tra cú pháp có thể không phát hiện.

### 19.1. Định nghĩa chain đơn giản, không cần HTTP exporter

Tạo một file thử nghiệm mang tên `dependency.rules.yml` trong **lab riêng của người học**:

```yaml
groups:
  - name: dependency-lab
    interval: 1m
    rules:
      - record: lab:queue_depth:doubled
        expr: lab_queue_depth * 2

      - record: lab:queue_depth:quadrupled
        expr: lab:queue_depth:doubled * 2

      - alert: LabQueueHigh
        expr: lab:queue_depth:quadrupled > 16
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Queue depth over threshold in lab"
```

Trong mỗi vòng:

1. Rule A lấy `lab_queue_depth` và nhân 2.
2. Rule B lấy kết quả rule A vừa ghi và nhân tiếp 2, nên tổng bằng `4 × lab_queue_depth`.
3. Alert dùng kết quả Rule B và chỉ firing khi điều kiện duy trì đủ `for: 2m` theo các evaluation ticks.

### 19.2. Định nghĩa dữ liệu input giả lập

Tạo `dependency.test.yml`:

```yaml
rule_files:
  - dependency.rules.yml

evaluation_interval: 1m

tests:
  - name: dependent-recording-rules
    interval: 1m
    input_series:
      - series: 'lab_queue_depth{service="checkout"}'
        values: '2+1x6'

    promql_expr_test:
      - expr: lab:queue_depth:doubled
        eval_time: 3m
        exp_samples:
          - labels: 'lab:queue_depth:doubled{service="checkout"}'
            value: 10

      - expr: lab:queue_depth:quadrupled
        eval_time: 3m
        exp_samples:
          - labels: 'lab:queue_depth:quadrupled{service="checkout"}'
            value: 20

    alert_rule_test:
      - eval_time: 4m
        alertname: LabQueueHigh
        exp_alerts: []

      - eval_time: 5m
        alertname: LabQueueHigh
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: warning
            exp_annotations:
              summary: "Queue depth over threshold in lab"
```

Ý nghĩa `values: '2+1x6'` theo cú pháp promtool:

| Thời điểm | Raw queue depth | Doubled | Quadrupled | Alert status |
| --- | ---: | ---: | ---: | --- |
| 0m | 2 | 4 | 8 | Không active |
| 1m | 3 | 6 | 12 | Không active |
| 2m | 4 | 8 | 16 | Không active, vì không `>16` |
| 3m | 5 | 10 | 20 | Bắt đầu pending |
| 4m | 6 | 12 | 24 | Vẫn pending |
| 5m | 7 | 14 | 28 | Firing theo điều kiện duy trì 2m |
| 6m | 8 | 16 | 32 | Tiếp tục firing nếu còn điều kiện |

Bảng thể hiện một môi trường unit test với input đều đặn và không mất mẫu. Ở production, lỗi scrape, query offset, missed eval hoặc staleness có thể khiến timeline thực tế khác.

### 19.3. Chạy kiểm tra

```bash
promtool check rules dependency.rules.yml
promtool test rules dependency.test.yml
```

Lệnh đầu kiểm tra YAML/PromQL rules có hợp lệ về cú pháp. Lệnh thứ hai thực sự đánh giá synthetic data và so expected values/alert states.

Đây là hướng dẫn thực hành dành cho người học, **không phải lệnh được worker chạy trong repository** ở STEP 4.

### 19.4. Thử đặt Rule B lên trước A

Thay thứ tự trong `dependency.rules.yml`:

```yaml
rules:
  - record: lab:queue_depth:quadrupled
    expr: lab:queue_depth:doubled * 2

  - record: lab:queue_depth:doubled
    expr: lab_queue_depth * 2

  - alert: LabQueueHigh
    expr: lab:queue_depth:quadrupled > 16
    for: 2m
    labels:
      severity: warning
    annotations:
      summary: "Queue depth over threshold in lab"
```

Trong chế độ sequential mặc định, `lab:queue_depth:quadrupled` sẽ không dùng được producer vừa tính của cùng tick. Unit test về giá trị 20 tại 3m hoặc trạng thái alert có thể không còn PASS. Đây là phép thử hiệu quả để minh họa **dependency order là một phần của correctness**, không chỉ style của YAML.

Nếu server/version bật concurrent-rule-eval, phải kiểm tra cách engine phát hiện dependency; unit test dựa trên promtool được dùng cần tương đồng với production.

### 19.5. Kiểm thử lỗi lúc startup và no-data

Mở rộng `input_series` bằng missing samples hoặc `stale` theo cú pháp promtool để xem rule/alert phản ứng khi producer mất dữ liệu. Trường `group_eval_order` chỉ hữu ích khi bạn **cố ý** kiểm thử nhiều groups; không sử dụng nó như một giải pháp production scheduling.

## 20. Lab vận hành: cài rules vào Prometheus và kiểm tra API

Sau unit test, có thể đưa một rule đơn giản vào Prometheus local, sử dụng một metric thực tế đã có như `up` để thấy evaluation cadence.

### 20.1. Prometheus config cho lab

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

rule_files:
  - "lab.rules.yml"

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

Địa chỉ localhost chỉ đúng khi server Prometheus có thể tự kết nối cổng 9090 trong cùng network namespace. Trong Docker/Kubernetes, cần thay bằng endpoint reachable thích hợp.

### 20.2. Một producer và consumer ít phụ thuộc nguồn

File `lab.rules.yml`:

```yaml
groups:
  - name: rule-order-operations
    interval: 30s
    rules:
      - record: lab:targets_up:count
        expr: sum(up{job="prometheus"})

      - record: lab:targets_up:doubled
        expr: lab:targets_up:count * 2
```

Cấu hình này thực hiện hai recording rules mỗi 30s. Nếu một target `job="prometheus"` đang up, bạn thường thấy:

```promql
lab:targets_up:count
```

và:

```promql
lab:targets_up:doubled
```

với các giá trị gần `1` và `2` tương ứng. Nếu có nhiều targets hoặc trạng thái khác, số sẽ khác; dựa vào `sum(up{job="prometheus"})` thực tế.

### 20.3. Kiểm tra và reload

```bash
promtool check config ./prometheus.yml
promtool check rules ./lab.rules.yml
```

Prometheus có thể reload rule files thông qua `SIGHUP` hoặc HTTP reload endpoint `/-/reload` khi lifecycle API được cho phép. **Không tự expose API reload công khai** và không reload production ngoài quy trình quản trị.

### 20.4. Xem Rules giao diện/API

Trong giao diện Prometheus, mở trang Rules để kiểm tra:

- Group `rule-order-operations` có được load không?
- `interval` đang là 30s hay khác?
- Lần đánh giá gần nhất và duration bao nhiêu?
- Producer/consumer có last evaluation error không?
- Các recording metrics có sample và timestamp hợp lý không?

Prometheus HTTP API có endpoint `/api/v1/rules` cho thông tin rule groups/rules. Giao diện và schema chi tiết có thể khác theo phiên bản; tránh hard-code vị trí menu hoặc fields mà không kiểm tra.

### 20.5. Câu hỏi về đồng hồ

Thử đổi `interval: 30s` thành `1m` trong lab (sau khi hiểu quy trình reload) và quan sát tần suất sample mới của `lab:targets_up:count`. Grafana query mỗi 5s vẫn không buộc group chạy nhiều hơn.

Sau đó giữ `interval: 30s` nhưng đổi `global.scrape_interval` thành `30s`, để thấy rằng group cadence và scrape cadence là hai cấu hình độc lập.

## 21. Theo dõi quy tắc phụ thuộc trong Grafana

Một dashboard dành cho chính Prometheus server nên có:

| Panel | Nguồn số liệu | Câu hỏi |
| --- | --- | --- |
| Rule group last duration | `prometheus_rule_group_last_duration_seconds` | Group có đang mất nhiều thời gian không? |
| Missed evaluation rate | `rate(prometheus_rule_group_iterations_missed_total[5m])` | Có tick nào bị bỏ qua vì chậm không? |
| Rule evaluation failures | `increase(prometheus_rule_evaluation_failures_total[15m])` | Có lỗi rule engine trong 15m không? |
| Rule group last evaluation | Self-metric timestamp nếu có | Group còn đánh giá đều không? |
| Recording result freshness | Metric đã ghi + timestamp, khi có ý nghĩa | Giá trị mới nhất của chain cách hiện tại bao lâu? |
| Scrape health | `up{job="prometheus"}` hoặc target job | Nguồn dữ liệu đang được scrape không? |
| Source raw rate | Raw `rate` expression | Producer có khác dữ liệu nguồn không? |
| Recorded rate/ratio | Recording metric | Consumer có trễ/missing so với source? |

### 21.1. Đo tuổi mẫu với timestamp()

Nếu recording metric là một instant-vector float được cập nhật định kỳ:

```promql
time() - timestamp(lab:targets_up:count)
```

Giá trị là số giây giữa evaluation time của truy vấn và timestamp sample được Prometheus chọn. Nó giúp điều tra freshness, đặc biệt khi group có `query_offset`.

**Giới hạn:** khi series đã stale, metric có thể biến mất nên phép trừ không có kết quả; metric này cũng không phân biệt “group chưa chạy” với “producer output rỗng” nếu không có inventory. Không chỉ nhìn tuổi sample để chứng nhận toàn hệ thống khỏe.

### 21.2. Đọc raw và recorded trên cùng biểu đồ

Nếu raw query là:

```promql
sum by(job)(rate(http_requests_total[5m]))
```

và recording series:

```promql
job:http_requests:rate5m
```

so chúng trên cùng time range và cùng labels. Dự kiến recorded metrics có **mật độ sample bằng evaluation frequency**, khác raw query được đánh giá theo mỗi query step. Các giá trị không nhất thiết khớp từng điểm nếu timestamps khác.

### 21.3. Tránh chọn sai unit

Recording metric `job:http_error_ratio:ratio5m` có đơn vị tỷ lệ 0–1. Nếu Grafana đã chọn Percent (0–1), không nhân 100 lần nữa. `job:http_requests:rate5m` có đơn vị requests/s, không phải tổng requests trong 5 phút.

## 22. Khi nào nên tách group, khi nào nên giữ cùng group?

| Tình huống | Khuyến nghị |
| --- | --- |
| Bản ghi B phải dùng A ở **cùng evaluation tick** | **Giữ A và B trong cùng group**, producer trước consumer |
| Alert dùng recording metric vừa tính | Giữ alert sau producer trong group nếu cần phụ thuộc chặt |
| Hai rules độc lập, mỗi rule query nặng | Có thể chia groups để chạy độc lập và giảm group critical path |
| Rule reporting chỉ cần cập nhật mỗi 10 phút | Tách vào group cadence dài hơn |
| Consumer chấp nhận cached/previous output từ group khác | Có thể dùng cross-group metric nhưng phải thiết kế lag/no-data rõ |
| Rule chain quá dài, duration gần interval | Tối ưu query; cân nhắc cấu trúc lại hoặc kiểm soát độ trễ |
| Có nhiều phiên bản rules trùng output name | Phân tách ownership, tránh collision và kiểm tra deploy |
| Thường xuyên miss evaluations | Giảm query cost / sửa sizing/interval; không chỉ hạ interval |
| Dữ liệu đến chậm | Cân nhắc group `query_offset` và tác động timestamps |
| Bật concurrent-rule-eval | Xác minh dependency detection, load tăng do query concurrency và tests |

**Nguyên tắc:** nhóm theo **độ chặt của dependency và cadence yêu cầu**, không chỉ theo tên folder, team hoặc thứ tự file.

## 23. Các anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Consumer đứng trước producer trong cùng group | Đọc sample cũ hoặc empty | Đảo thứ tự theo DAG |
| Producer và consumer ở hai groups nhưng mong same-tick | Không có thứ tự đảm bảo | Đưa vào cùng group |
| Cho hai groups cùng `interval=30s` rồi coi là đồng bộ | Phase/concurrency vẫn độc lập | Thiết kế dependency rõ |
| Dùng `group_eval_order` trong test và tin production sẽ làm vậy | Test PASS nhưng runtime có thể race | Không coi test setting là runtime ordering |
| Gọi `rate(recorded_rate[5m])` | Sai đơn vị và semantics | Consumer dùng trực tiếp rate recording |
| Tính ratio bằng `avg(ratio_by_instance)` | Trọng số traffic sai | Tổng numerators/denominators rồi chia |
| Trung bình p95 các instances | Không tạo p95 của phân phối gộp | Gộp histogram buckets/`le` |
| Group interval 5s nhưng scrape 1m | Nhiều evaluation không có sample mới, tăng tải | Chọn cadence theo freshness thực |
| Query `rate[10s]` khi scrape 30s | Thiếu samples cho rate, vector rỗng | Chọn range đủ samples |
| Đặt mọi rules vào một group để đảm bảo order | Query chain rất dài, có thể miss ticks | Giữ chain phụ thuộc; tách nhánh độc lập |
| Tăng group interval tùy tiện để giảm CPU | Dashboard/alert chậm hơn | Xác định latency SLO và đo cost |
| Dùng `query_offset` như giải pháp đồng bộ group | Không bảo đảm producer đã chạy | Chỉ dùng offset cho ingest delay |
| Ghi trùng metric name/labelset từ hai groups | Collision hoặc dữ liệu khó giải thích | Một owner cho mỗi recording series |
| Đặt `limit` nhưng coi đó là phép cắt bớt series | Rule bị lỗi và không ghi kết quả kỳ đó | Giảm cardinality ở nguồn |
| Trả 0 cho mọi no-data bằng `or vector(0)` | Che scrape/producer failures | Theo dõi coverage riêng |
| Không kiểm tra rules sau reload | Syntax đúng nhưng dependency semantics sai | promtool check + unit test + canary |
| Alert phụ thuộc một rule bỏ lỡ ticks | Alert trễ, có thể mất trạng thái kỳ vọng | Monitor missed evaluations và kiểm thử |
| Copy labels động như request_id vào recording output | Bùng nổ cardinality TSDB | Bounded labels, route template |
| Tin một feature flag không đổi từ version này sang version khác | Ordering/performance behavior thay đổi | Kiểm tra version, flags, release docs |

## 24. Quy trình đưa recording-rule chain vào production

### Bước 1 — Định nghĩa ý nghĩa từng metric

Ghi rõ input, output name, đơn vị, labels, mục đích dashboard/alert, chủ sở hữu và TTL kỳ vọng của dữ liệu.

### Bước 2 — Vẽ DAG phụ thuộc

Mỗi recording rule là một nút. Các cạnh chỉ tới rules cung cấp dữ liệu đầu vào. Tránh vòng. Xác định những chain cần cùng evaluation timestamp.

### Bước 3 — Chọn nhóm và chu kỳ

Đặt những producers/consumers phụ thuộc chặt vào cùng group. Chọn `interval` theo yêu cầu freshness và query cost, không theo cảm tính.

### Bước 4 — Thiết kế query đúng toán học

Counter dùng `rate` trước `sum`. Histogram classic giữ `le` khi tổng hợp buckets. Ratio cộng numerators/denominators trước khi chia ở cấp cao hơn; kiểm tra labels.

### Bước 5 — Chạy promtool check rules/config

Kiểm tra syntax cả main config và rules. Nếu lỗi, dừng rollout; không dựa vào reload tự khôi phục một YAML lỗi.

### Bước 6 — Viết unit test về giá trị và timeline

Test output producer/consumer tại nhiều timestamps, alert pending/firing, khi raw series missing và khi có counter reset. Dùng `promtool test rules` với synthetic series.

### Bước 7 — Triển khai canary hoặc lab

Kiểm tra phiên bản Prometheus, feature flags, query_offset, số group được load, self-metrics và trạng thái Rules.

### Bước 8 — So với raw PromQL

Cho cùng input/labels/time range, so recorded rate/ratio với original query. Giải thích mọi độ trễ theo group cadence, scrape và offset.

### Bước 9 — Theo dõi chi phí và cardinality

Theo dõi group duration, missed iterations, failures, số series đầu ra và tác động lên TSDB/remote write.

### Bước 10 — Đánh giá alert và rollback

Thử tình huống lỗi/traffic/no-data, xác định ai được paging. Chuẩn bị rollback nếu label schema hoặc recorded metric thay đổi làm dashboard/alerts mất dữ liệu.

## 25. Bài tập thực hành bổ sung

### Bài tập A — Chọn cadence

Một target scrape mỗi 20s. Dashboard đòi RPS cập nhật không quá một phút, query `rate[5m]` mất 100ms. Bạn chọn group `interval=30s` hay `interval=5m`?

*Gợi ý:* 30s phù hợp hơn mục tiêu freshness và chi phí query nhỏ. `rate[5m]` là cửa sổ số liệu, không bắt buộc group interval 5 phút.

### Bài tập B — Sửa thứ tự

```yaml
rules:
  - record: lab:ratio
    expr: lab:errors / lab:total
  - record: lab:total
    expr: sum(rate(http_requests_total[5m]))
  - record: lab:errors
    expr: sum(rate(http_requests_total{status=~"5.."}[5m]))
```

*Gợi ý:* Đưa `lab:total` và `lab:errors` lên trước `lab:ratio`, rồi xem xét trường hợp numerator empty và denominator bằng 0.

### Bài tập C — Nhận diện cross-group dependency

Group A tạo `lab:total`, group B lấy `lab:total * 2`, cả hai có interval 30s. Đặt A trên B trong file có đảm bảo B dùng giá trị cùng tick?

*Đáp án:* Không. Hai group độc lập; muốn same-cycle, đặt chung group, producer trước consumer.

### Bài tập D — Phân biệt query_offset và interval

Group có `interval=30s, query_offset=1m`. Sau 10 phút wall-clock, có bao nhiêu lần group dự kiến đánh giá nếu không miss? Dữ liệu đầu vào nhìn về thời điểm nào?

*Đáp án:* Khoảng 20 evaluation opportunities trong 10 phút lý tưởng; query timestamp mỗi lần lùi 1 phút so với scheduled timestamp. Phase thực tế/khởi động quyết định con số chính xác ở ranh giới.

### Bài tập E — Tính chi phí series

Một rule ghi `sum by(service,route,status)` trên 8 services, mỗi service 40 routes và 5 statuses. Tối đa bao nhiêu label combinations nếu tất cả tổ hợp tồn tại?

*Đáp án:* `8 × 40 × 5 = 1.600` series. Nếu chỉ cần service-level error ratio, nên cân nhắc ghi theo `service` để giảm cardinality.

### Bài tập F — Lỗi khó hiểu của alert

Trong một giờ, `up=1` liên tục, nhưng một recording metric có gaps 2–3 phút và alert dựa trên nó không firing đúng lúc. Bạn kiểm tra gì?

*Gợi ý:* Giao diện Rules, rule group duration, `prometheus_rule_group_iterations_missed_total`, failures, producer query empty, series limit và query_offset. `up=1` không chứng minh rule engine không có lỗi.

### Bài tập G — SQL-style dependency suy diễn sai

Có thể dùng `group_left` trong PromQL để “chờ” một recording rule của group khác hoàn thành không?

*Đáp án:* Không. `group_left` là vector matching modifier theo labels; nó không có cơ chế scheduling hoặc synchronization giữa rule groups.

## 26. Câu hỏi ôn tập và phỏng vấn

**Câu 1.** `evaluation_interval` khác `scrape_interval` thế nào?

*Đáp án:* Scrape interval điều khiển lấy samples từ target; evaluation interval điều khiển chạy rules. Một cái không tự thay đổi cái kia.

**Câu 2.** Một group khai báo `interval: 15s`, trong khi global `evaluation_interval: 1m`. Group chạy theo cái nào?

*Đáp án:* Theo 15s do group-specific override; group khác không khai báo interval dùng global 1m.

**Câu 3.** Vì sao hai rules trong cùng group có thể dùng một timestamp mặc dù chạy tuần tự?

*Đáp án:* Group evaluate ở một timestamp logic chung cho chu kỳ; wall-clock execution diễn ra nối tiếp, không đổi timestamp đánh giá của từng rule.

**Câu 4.** Producer đặt sau consumer có được Prometheus tự sửa thứ tự không?

*Đáp án:* Không nên dựa vào việc tự sửa. Ở chế độ sequential, consumer có thể dùng dữ liệu cũ/empty. Thiết kế producer trước consumer và kiểm chứng.

**Câu 5.** Hai groups cùng file và interval có thứ tự đánh giá không?

*Đáp án:* Không có bảo đảm dependency order giữa groups; chúng được lập lịch độc lập và có thể chạy đồng thời.

**Câu 6.** `group_eval_order` trong unit test có làm production scheduler ưu tiên group A không?

*Đáp án:* Không, trường đó chỉ cố định ordering trong test của promtool.

**Câu 7.** `query_offset` có dùng để trì hoãn việc chạy group không?

*Đáp án:* Không. Nó dịch evaluation timestamp về quá khứ, không đổi chu kỳ `interval`.

**Câu 8.** Vì sao một recording rule mới được thêm không có dữ liệu lịch sử cũ?

*Đáp án:* Nó bắt đầu ghi samples từ các lần evaluation kể từ khi được nạp, không tự backfill dữ liệu quá khứ.

**Câu 9.** Group interval 10s, query mất 25s. Điều gì có thể xảy ra?

*Đáp án:* Các evaluation ticks trong lúc group còn chạy có thể bị miss, tạo gaps và tăng `prometheus_rule_group_iterations_missed_total`.

**Câu 10.** Alert `for: 5m` có bị ảnh hưởng khi group miss evaluation không?

*Đáp án:* Có thể. Trạng thái alert dựa vào các lần evaluation; gaps/failures và no-data có thể trì hoãn hoặc làm thay đổi kỳ vọng pending/firing.

**Câu 11.** `promtool check rules` có bảo đảm kết quả ghi đúng khi producer/consumer bị đảo thứ tự?

*Đáp án:* Không. Nó chủ yếu xác minh rules hợp lệ về syntax; cần unit/integration tests cho hành vi/timeline.

**Câu 12.** Tính p95 toàn service bằng `avg(instance_p95)` có đúng không?

*Đáp án:* Không. Với classic histogram, phải gộp bucket rates theo `le` (và các labels cần giữ), rồi tính `histogram_quantile`.

**Câu 13.** Nếu một recording metric dùng `sum by(job)`, consumer có thể lọc theo `instance` không?

*Đáp án:* Không, vì `instance` đã bị tổng hợp khỏi kết quả; cần thay producer hoặc giữ một rule ở cấp instance.

**Câu 14.** `limit: 500` có nghĩa Prometheus lấy 500 series đầu tiên không?

*Đáp án:* Không. Khi một rule vượt output limit, evaluation bị coi là lỗi và kết quả vượt giới hạn bị loại theo quy tắc của engine.

**Câu 15.** Bật `concurrent-rule-eval` có khiến mọi rules trong group chạy đồng thời bất kể phụ thuộc không?

*Đáp án:* Không. Feature có thể đánh giá đồng thời các rules được xác định là độc lập; dependency cần được engine phát hiện và tôn trọng. Cần kiểm tra version/flags và test đúng behavior.

## 27. Tổng kết: quy tắc vận hành nên ghi nhớ

1. **Recording rule là một truy vấn PromQL định kỳ ghi lại instant-vector results vào TSDB**, không phải lệnh scrape exporter mới.
2. `global.evaluation_interval` là chu kỳ mặc định; `groups[].interval` ghi đè cho group. `scrape_interval`, group interval và `rate[5m]` là các khái niệm khác nhau.
3. Trong cấu hình mặc định, **rules trong cùng group chạy tuần tự theo danh sách** và chia sẻ **một evaluation timestamp**; một rule có thể dùng output của rule đứng trước.
4. **Các groups chạy độc lập; không có dependency order được bảo đảm giữa groups**, bất kể thứ tự file hoặc interval giống nhau.
5. Thiết kế dependency dưới dạng **DAG ngắn**, producer trước consumer, không tạo vòng. Alert phụ thuộc chặt nên được kiểm chứng cùng chain.
6. `concurrent-rule-eval` là ngoại lệ cần hiểu: những rules độc lập có thể được đánh giá song song khi feature flag bật; không dựa vào thứ tự side effect của rules độc lập.
7. `query_offset` giúp xử lý dữ liệu ingest chậm bằng cách lùi timestamp đánh giá, **không** đồng bộ groups và không làm group chạy thưa hơn.
8. Khi group quá chậm, những lần evaluation có thể bị **missed**; quan sát duration, failures và missed iterations của chính Prometheus.
9. Recording rules có thể **mất dữ liệu** khi input rỗng, query lỗi, vượt limit hoặc thiếu sample. No-data không đồng nghĩa 0 hay khỏe.
10. Test syntax với `promtool check rules`; test ngữ nghĩa và thứ tự bằng `promtool test rules`; không coi `group_eval_order` trong test là runtime scheduling.
11. Kiểm soát metric name, labels, scope và đơn vị. Tối ưu cardinality tại instrumentation và chọn aggregation hợp lý để giảm TSDB/query cost.
12. Dashboard/alerts phải ghi rõ cadence, query window, sự khác nhau giữa raw và recorded metrics, và phải có runbook khi results stale/missing.

### Tài liệu tham khảo chính thức

- [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups, interval, order, labels, query_offset, series limit và missed evaluations.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `evaluation_interval`, `rule_query_offset` và `rule_files`.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules`, `input_series`, `promql_expr_test`, `alert_rule_test` và `group_eval_order`.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): concurrent evaluation of independent rules.
- [Prometheus — Best practices: recording rules](https://prometheus.io/docs/practices/rules/): naming convention, aggregation và ratio đúng.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, alert state và templating.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range query, timestamp, lookback và staleness.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, `timestamp` và `time`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/rules`, quy trình query và API kiểm tra trạng thái.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): check, test và các công cụ hỗ trợ vận hành.
