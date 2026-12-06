# Tạo recording rule và cảnh báo có thể kiểm thử bằng promtool

Một đội phụ trách dịch vụ thanh toán `checkout` muốn theo dõi tỷ lệ lỗi HTTP 5xx. Dashboard hiện dùng biểu thức dài `sum(rate(...[5m])) / sum(rate(...[5m]))` và tải lại liên tục. Đội quyết định tạo **recording rules** để tính sẵn các tốc độ/tỷ lệ, rồi thêm cảnh báo khi tỷ lệ lỗi vượt 20% đủ ba phút và lưu lượng lớn hơn 1 request/giây. Vấn đề là: làm sao chứng minh các quy tắc **tính đúng, giữ đúng nhãn, không báo động khi lưu lượng thấp, không xem mất telemetry là hệ thống khỏe**, trước khi đưa chúng lên Prometheus thật?

Đây là bài **thực hành tổng hợp** thuộc module **OBSERVABILITY_METRICS_PROMETHEUS**: từ thiết kế metric Counter và labels, cửa sổ `rate`, recording/alerting rule, cho tới unit testing bằng `promtool test rules`, kiểm CI, cách triển khai và xử lý sai lệch. Người học sẽ tạo một dự án mẫu có **`rules.yml` và `test.yml` có thể sao chép**, không cần chạy Prometheus Server để tính các cases kiểm thử.

> **Quy ước an toàn:** mọi tên service/job, sample và endpoint đều giả lập. Các file được trình bày **bên trong bài học**; nếu muốn chạy, người học tự sao chép chúng vào một **sandbox riêng có quyền sử dụng**. Không sửa `prometheus.yml`, rules hoặc Alertmanager production khi chưa được duyệt. Trong quá trình viết bài này không tạo file test nào ngoài tệp Markdown được giao và không thực thi thay đổi runtime.

## 1. Mục tiêu đầu ra của dự án

Sau khi hoàn tất, người học có thể:

1. Tạo hai recording rules cho **request rate** và **5xx rate**, cùng một recording rule **error ratio**, tất cả được tổng hợp theo `service`.
2. Giải thích lý do phải dùng `rate` trên **Counter từng series trước khi `sum`** để xử lý Counter reset.
3. Chọn metric name rõ đơn vị và output labels ổn định để dùng lại trong dashboard/alerting.
4. Viết alert `CheckoutHigh5xxRatio` với ngưỡng 20%, lưu lượng tối thiểu 1 req/s và `for: 3m`.
5. Viết alert độc lập `CheckoutTelemetryMissing` dựa trên `absent_over_time` mà không ép No data thành tỷ lệ lỗi 0%.
6. Tạo test fixtures bằng `input_series`, `interval`, cú pháp `a+bxn`, gồm nhiều instances và status codes.
7. Dùng `promql_expr_test` xác nhận **metric name, toàn bộ labelset và value**.
8. Dùng `alert_rule_test` kiểm **pending không firing**, firing thật, labels và annotations đã render.
9. Thiết kế cả cases **không được fire**: healthy, zero traffic và low traffic với error ratio cao.
10. Thử mutation trong sandbox để chứng minh suite có thể bắt regression.
11. Tích hợp `promtool check rules` và `promtool test rules` vào CI, pin phiên bản Prometheus.
12. Lập checklist triển khai/canary/rollback, không nhầm unit tests với kiểm tra scrape, TSDB hoặc Alertmanager runtime.

## 2. Deliverables và tiêu chí nghiệm thu

| Deliverable | Nội dung | Điều kiện PASS |
|---|---|---|
| `rules.yml` | 3 recording rules + 2 alerting rules | `promtool check rules` PASS |
| `test.yml` | 5 test scenarios và expected outputs | `promtool test rules` PASS trên bản phù hợp |
| Bảng oracle | Dữ liệu gốc, requests/s, errors/s, ratio | Tính tay khớp PromQL |
| Alert contract | Severity/team/service/job, annotations, `for` | Đúng expected pending/firing |
| Regression demonstration | Mutation có chủ đích làm test fail | Có một lỗi nhãn + một lỗi ngưỡng/logic |
| CI gate | Rule validation và unit tests | Fail là chặn merge |
| Rollout checklist | Canary, Targets/Rules API, alert route, rollback | Không được coi unit test là QA runtime |

**Nguyên tắc nghiệm thu:** một rule có thể trả **đúng số nhưng sai nhãn**; một alert có thể có điều kiện đúng nhưng vẫn **pending**. Vì vậy không chỉ so “0,25”, mà phải so cả tên metric, labels, số series và thời gian đánh giá.

## 3. Kiến trúc kiểm thử tổng thể

~~~mermaid
flowchart TD
  REQ["SLO: 5xx ratio & request volume"] --> RULE["rules.yml<br/>recording + alerting"]
  REQ --> ORACLE["Oracle tính tay<br/>giá trị + labels + timeline"]
  DATA["test.yml<br/>input_series, timestamps"] --> TOOL["promtool test rules"]
  RULE --> TOOL
  ORACLE --> TOOL
  TOOL -->|PASS| CI["CI gate + review"]
  TOOL -->|FAIL| FIX["Tìm lỗi rules/fixtures/expected"]
  FIX --> TOOL
  CI --> CANARY["Sandbox/staging canary<br/>Targets + Rules + Alerts"]
  CANARY --> PROD["Production rollout có phê duyệt"]
~~~

`promtool test rules` dùng test dữ liệu được định nghĩa tường minh, **không cần kết nối dữ liệu production** và không xác nhận exporter/service discovery hoặc Alertmanager route thật. Hãy dùng tầng kiểm thử này để phát hiện lỗi logic sớm, rồi xác minh behavior khi deploy.

## 4. Định nghĩa yêu cầu nghiệp vụ trước khi viết PromQL

Dịch vụ `checkout` xuất Counter:

~~~text
http_requests_total{
  job="api",
  service="checkout",
  instance="a",
  method="GET",
  code="200"
}
~~~

Các quy tắc:

- Tổng HTTP requests/s: cộng rates các series có `job="api"`, giữ **duy nhất `service`**.
- HTTP 5xx requests/s: tương tự nhưng chỉ `code=~"5.."`; giả định exporter dùng nhãn `code` có ba chữ số.
- Error ratio: **tổng 5xx requests/s chia tổng requests/s theo service**, không phải trung bình ratios theo Pod.
- Alert ratio cao: `service="checkout"`, ratio **lớn hơn 0,20**, request rate **lớn hơn 1/s** và kéo dài **3 phút**.
- Alert mất telemetry: không thấy bất kỳ request Counter sample nào của service checkout trong **10 phút**; điều kiện phải tiếp diễn **2 phút** mới firing.

Ngưỡng và thời gian chỉ là **giả định học tập**, không mặc nhiên là SLO phù hợp production. Trong triển khai thật, xác định owner, error-budget policy, load floor, severities và runbook link trước khi merge.

## 5. Ba contract của output: giá trị, nhãn và thời gian

| Output | Type | Expected labels | Đơn vị |
|---|---|---|---|
| `service:http_requests:rate5m` | Recorded float sample | `service` | requests/s |
| `service:http_errors:rate5m` | Recorded float sample | `service` | 5xx requests/s |
| `service:http_errors:ratio5m` | Recorded float sample | `service` | Ratio 0..1 khi dữ liệu hợp lệ |
| `CheckoutHigh5xxRatio` | Alert instance | `service,team,severity` | Pending/Firing |
| `CheckoutTelemetryMissing` | Alert instance | `job,service,team,severity` | Pending/Firing |

`service:http_errors:ratio5m` có thể là `NaN` khi cả tử và mẫu đều bằng 0; **không** tuyên bố mọi ratio luôn thuộc 0..1 trong trường hợp thiếu data. Với một phép chia vector mà denominator **không có series**, kết quả có thể là **empty vector**, khác với `0/0 => NaN`.

Ngoài ra, recording rule gán **tên metric mới** cho output. Một phép `sum by(service)(rate(...))` thuần thường không còn `__name__`; sau `record:` sẽ có metric name đúng như khai báo.

## 6. Bảng oracle tình huống HIGH: ratio cao, đủ traffic

Thiết kế fixture hai instances cùng service, hai status codes:

| Instance | 200 / phút | 500 / phút | Tổng / phút | Error / phút |
|---|---:|---:|---:|---:|
| a | 60 | 30 | 90 | 30 |
| b | 120 | 30 | 150 | 30 |
| **Tổng** | **180** | **60** | **240** | **60** |

Vì Counters tăng tuyến tính, ở timestamp `10m` với đủ samples:

~~~text
requests/s = 240 / 60 = 4
errors/s   =  60 / 60 = 1
error ratio = 1 / 4 = 0.25 (25%)
~~~

Alert high ratio phải được giữ pending ban đầu và **firing sau khi điều kiện liên tục đủ `for: 3m`**. Ở mốc `10m`, đủ thời gian để firing; ở `2m`, chưa đủ thời gian.

## 7. Bảng oracle tình huống HEALTHY: có traffic nhưng không vượt ngưỡng

Fixture healthy vẫn có **240 requests/phút** nhưng chỉ **30 errors/phút**:

| Instance | 200 / phút | 500 / phút | Tổng / phút |
|---|---:|---:|---:|
| a | 60 | 10 | 70 |
| b | 150 | 20 | 170 |
| Tổng | 210 | 30 | 240 |

Expected tại `10m`:

~~~text
requests/s = 4
errors/s   = 0.5
ratio      = 0.125 (12.5%)
High5xxRatio alert = NOT FIRING
MissingTelemetry alert = NOT FIRING
~~~

**Vì sao dùng nhiều instances?** Nếu chỉ một instance, một người sửa nhầm aggregation thành `sum by(instance)` có thể không bị bắt nếu chỉ kiểm value; hai instances với tốc độ khác nhau sẽ phơi bày cả lỗi **cardinality và labelset**.

## 8. Hai trường hợp không được nhầm với HIGH

**ZERO TRAFFIC, metrics vẫn được scrape:**

~~~text
Mọi Counter vẫn có sample mỗi phút nhưng không tăng.
requests/s = 0
errors/s = 0
0/0 = NaN (một sample không hữu hạn), không là ratio 0.
High5xxRatio alert: NOT FIRING.
MissingTelemetry alert: NOT FIRING (series hiện diện).
~~~

**LOW VOLUME, ratio cao:**

~~~text
4 Counter series, mỗi series tăng 3 mỗi phút.
requests/s = 4*3/60 = 0.2
errors/s   = 2*3/60 = 0.1
ratio      = 0.1/0.2 = 0.5
High5xxRatio alert: NOT FIRING vì request rate 0.2 <= 1.
MissingTelemetry alert: NOT FIRING vì có sample.
~~~

Tình huống thứ năm, **MISSING TELEMETRY**, không có bất kỳ series `http_requests_total{job="api",service="checkout"}` nào. Kỳ vọng `absent_over_time(...[10m])` trả 1 và sau `for: 2m` alert MissingTelemetry firing. Việc một service khác như `search` còn traffic không được che việc checkout biến mất.

## 9. Chuẩn bị sandbox và phiên bản công cụ

Hai file ở mục tiếp theo là artifacts để **người học tự tạo**, ví dụ bố cục trong thư mục sandbox:

~~~text
prometheus-rule-lab/
  rules.yml
  test.yml
~~~

Không cần tạo/promote `prometheus.yml` hoặc chạy Prometheus Server. Cần bản `promtool` từ cùng release với Prometheus dự kiến deploy; kiểm:

~~~bash
promtool --version
promtool check rules rules.yml
promtool test rules test.yml
~~~

Đối với container image/CI, dùng pinned image digest hoặc version; không dùng `latest` không kiểm soát khiến test bị đổi semantics khi Prometheus nâng cấp. Có thể chạy các lệnh trên hệ điều hành của người học nếu đường dẫn phù hợp. Không phát tán credentials/TSDB thật vào sandbox.

## 10. Vì sao `rate` phải đứng trước `sum`

Đúng:

~~~promql
sum by(service) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Sai về nghiệp vụ khi các Counter instances có reset:

~~~promql
# Cố cộng raw Counters trước khi tính tốc độ (không dùng):
sum by(service) (http_requests_total)
~~~

Biểu thức `sum` trên Counters thô không phải request rate; nếu đem nó vào đồ thị traffic, nó chỉ là tổng tích lũy tăng dần. Với subquery kiểu `rate((sum by(service)(http_requests_total))[5m:1m])`, nếu một Pod reset nhưng Pod khác vẫn tăng, reset có thể bị che khi cộng raw Counter trước, làm `rate` sai. Hãy xử lý reset ở mức **từng Counter series** bằng `rate`, **sau đó** mới aggregate.

## 11. Tên recording rules và label contract

Tên:

~~~text
service:http_requests:rate5m
service:http_errors:rate5m
service:http_errors:ratio5m
~~~

Là quy ước mô tả: cấp độ `service`, metric source và phép toán/cửa sổ. Chúng không khiến Prometheus tự chọn cửa sổ `5m`; **biểu thức `rate(...[5m])` mới quyết định window**.

Giữ nhãn `service` và bỏ `job,instance,code,method` trong recorded SLI toàn service để:

- Alert routing ổn định theo service.
- Không tạo một recorded series cho từng Pod ephemeral.
- Tránh thay đổi cardinality khi instrumentation thêm `pod`, `revision` hoặc `instance`.
- Giữ query ngắn, dễ dùng trong Grafana.

Nếu cần phân biệt cluster/region, phải thiết kế output contract mới như `sum by(cluster,service)`; đừng tình cờ giữ `region` bằng `sum without(instance)` rồi coi đó là series global.

## 12. Artifact hoàn chỉnh số 1: `rules.yml`

Sao chép **nguyên khối** YAML dưới đây vào file `rules.yml` **trong sandbox riêng**. Bản này có ba recording rules và hai alerts trong **cùng group**, các rules được evaluate lần lượt theo thứ tự khai báo.

~~~yaml
groups:
  - name: checkout-sli
    interval: 1m
    rules:
      # 1) Tổng HTTP request Counter rate theo service.
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api"}[5m])
          )

      # 2) Tổng 5xx Counter rate theo service.
      - record: service:http_errors:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api",code=~"5.."}[5m])
          )

      # 3) Ratio từ hai recording rules vừa tạo.
      - record: service:http_errors:ratio5m
        expr: |
          service:http_errors:rate5m
          /
          on (service)
          service:http_requests:rate5m

      # 4) Ratio cao và đủ lưu lượng; giữ pending 3 phút.
      - alert: CheckoutHigh5xxRatio
        expr: |
          (
            service:http_errors:ratio5m{service="checkout"} > 0.20
          )
          and on (service)
          (
            service:http_requests:rate5m{service="checkout"} > 1
          )
        for: 3m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "5xx ratio cao ở {{ $labels.service }}"

      # 5) Không có request telemetry cho checkout.
      - alert: CheckoutTelemetryMissing
        expr: |
          absent_over_time(
            http_requests_total{job="api",service="checkout"}[10m]
          )
        for: 2m
        labels:
          severity: critical
          team: payments
        annotations:
          summary: "Không có request telemetry cho {{ $labels.service }}"
~~~

Ở đây, alert ratio cao có **2 gate**: ratio trên 20% và traffic trên 1 req/s. Các recording rules có cùng labelset `{service="..."}` nên `on(service)` match một-một. Nếu trong production một metric có nhiều series cùng service do label khác (ví dụ còn `region`), sẽ cần aggregate/naming rõ trước khi chia.

## 13. Tại sao đặt cả năm rules vào một group?

Prometheus đánh giá rules trong **một group** theo thứ tự, cùng evaluation timestamp. Do đó:

~~~text
T0: http_requests_total được đọc ở cửa sổ [5m].
  ↓
Recording service:http_requests:rate5m.
  ↓
Recording service:http_errors:rate5m.
  ↓
Recording service:http_errors:ratio5m.
  ↓
Alert CheckoutHigh5xxRatio đọc series vừa tính.
  ↓
Alert CheckoutTelemetryMissing kiểm source telemetry.
~~~

Nếu chia nhiều groups có phụ thuộc nhau, thứ tự evaluate giữa groups **không được bảo đảm tự nhiên**. Trong unit test, `group_eval_order` có thể chỉ rõ thứ tự; production cần cân nhắc thiết kế dependency giữa groups và evaluation lag. Với dự án nhỏ này, cùng group giúp mô hình đơn giản và tránh hành vi bất định.

Không nên tạo vòng phụ thuộc giữa recording rules hay ghi cùng metric name/labelset ở nhiều rules khác nhau. Kiểm `promtool check rules` và rule lint trước khi deploy.

## 14. Contract của cảnh báo ratio cao

~~~text
alertname: CheckoutHigh5xxRatio
identity label: service="checkout"
added labels: team="payments", severity="warning"
condition: ratio > 0.20 AND requests_rate > 1
for: 3m
annotation rendered:
  summary="5xx ratio cao ở checkout"
~~~

Không có `instance` hoặc `code` trong output, vì các recording rules đã aggregate theo service. Cảnh báo này là một **service-level alert**; dùng `$labels.instance` trong annotation sẽ không có ý nghĩa vì nhãn ấy đã bị loại.

Tại thời điểm giá trị high xuất hiện lần đầu, alert thường chuyển sang **Pending**. Nó chỉ **Firing** sau khi điều kiện liên tục thỏa `for: 3m` theo rule evaluation cadence. Alertmanager routing/notification grouping có thể có thêm `group_wait`, `group_interval`, `repeat_interval` riêng; những timers này **không phải** `for`.

## 15. Contract của cảnh báo mất telemetry

~~~text
alertname: CheckoutTelemetryMissing
condition: absent_over_time(http_requests_total{job="api",service="checkout"}[10m])
for: 2m
expected source-match labels from absent_over_time:
  job="api", service="checkout"
added labels:
  team="payments", severity="critical"
annotation:
  summary="Không có request telemetry cho checkout"
~~~

`absent_over_time` trả kết quả khi **không có bất kỳ sample nào** match selector trong 10 phút; một Counter hiện diện với giá trị 0 **không** thỏa. Nếu service `search` vẫn xuất metrics nhưng `checkout` hoàn toàn mất, alert cho checkout vẫn phải fire.

Giới hạn cần nhớ:

- Alert không phân biệt intentional scale-to-zero với lỗi mất exporter nếu không có **expected service inventory**.
- Nó kiểm **cả service**, không phát hiện một instance của service biến mất nếu instance khác vẫn phát telemetry.
- Khi Prometheus Server tự chết, alert chạy bên trong chính server có thể không gửi thông báo; cần monitoring độc lập/HA phù hợp.
- `10m` là khoảng kiểm absence, `2m` là thời gian pending **sau khi** điều kiện absence bắt đầu đúng; không gộp hai khái niệm.

## 16. Bộ dữ liệu của test cases độc lập với Prometheus Server

`promtool` định nghĩa series nhân tạo theo:

~~~yaml
input_series:
  - series: 'http_requests_total{job="api",service="checkout",instance="a",code="200"}'
    values: '0+60x15'
~~~

Trong `interval: 1m`, ký hiệu `0+60x15` có **16 samples**: t=0m giá trị 0, t=1m 60, ..., t=15m 900. `0x15` cũng có 16 samples đều bằng 0. Đây là **input mẫu định kỳ**, không phải 15 requests.

Chọn `eval_time: 10m` để `rate(...[5m])` có nhiều samples bên trong cửa sổ và kết quả ổn định. Đừng kiểm giá trị rate tại t=0m, vì cần ít nhất **hai** samples để tính Counter rate.

## 17. Một số chi tiết quan trọng của `test.yml`

Các fields:

| Field | Ý nghĩa |
|---|---|
| `rule_files` | Các rule files sẽ được nạp và đánh giá trong test |
| `evaluation_interval` | Nhịp đánh giá rules, ở bài này 1m |
| `interval` | Nhịp samples trong một test group, ở bài này 1m |
| `tests[].name` | Mô tả scenario độc lập |
| `input_series` | Dataset giả lập với metric labels và values theo thời gian |
| `promql_expr_test[].expr` | Expression sẽ chạy ở `eval_time` |
| `exp_samples` | Expected **đầy đủ labelset + value** |
| `alert_rule_test[].alertname` | Alert rule cần kiểm |
| `exp_alerts` | Expected alerts đang **firing**, không gồm pending |
| `exp_labels`, `exp_annotations` | Alert labels và annotations sau template expansion |

Từng phần tử trong `tests` có input dataset riêng, không chia sẻ sample state với test scenario khác. Các dòng `exp_samples: []` hoặc `exp_alerts: []` có nghĩa **kết quả kỳ vọng rỗng**, không phải một sample bằng 0.

## 18. Tách 5 scenarios có chủ đích

| Test group | Data | Ratio | Gate volume | Expected high alert | Expected missing alert |
|---|---|---:|---|---|---|
| `high-traffic-high-errors` | 4 Counters checkout tăng đều | 25% | Đạt 4 req/s | Firing ở 10m | Không |
| `healthy-traffic` | 4 Counters checkout tăng đều | 12,5% | Đạt 4 req/s | Không | Không |
| `missing-checkout` | Chỉ có data service search | Không có | Không có | Không | Firing ở 2m |
| `zero-traffic` | Counter checkout vẫn export, không tăng | 0/0 NaN | Không đạt | Không | Không |
| `low-traffic-high-errors` | 4 Counters checkout tăng 3/phút | 50% | Không đạt 0,2 req/s | Không | Không |

Kiểm đúng những ca **không được báo** là quan trọng như kiểm một ca báo thật. Nếu chỉ viết fixture high error, bạn có thể vô tình triển khai alert luôn fire cả khi service không có traffic.

## 19. Artifact hoàn chỉnh số 2: `test.yml`

Sao chép **toàn bộ** khối YAML bắt đầu ở đây đến dấu đóng code fence ở phần cuối của mục này vào `test.yml` trong cùng thư mục sandbox với `rules.yml`. Dữ liệu đầu vào **chỉ xuất hiện trong `test.yml`**, không cần một exporter thật.

~~~yaml
rule_files:
  - rules.yml
evaluation_interval: 1m
fuzzy_compare: true
group_eval_order:
  - checkout-sli

tests:
  # SCENARIO 1: high error ratio + sufficient request volume.
  - name: high-traffic-high-errors
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",service="checkout",instance="a",method="GET",code="200"}'
        values: '0+60x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="a",method="GET",code="500"}'
        values: '0+30x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="b",method="GET",code="200"}'
        values: '0+120x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="b",method="GET",code="500"}'
        values: '0+30x15'

    promql_expr_test:
      # Raw aggregate expression loses __name__, retaining only service.
      - expr: 'sum by(service)(rate(http_requests_total{job="api"}[5m]))'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 4

      # Recording rule assigns new __name__.
      - expr: 'service:http_requests:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout"}'
            value: 4

      - expr: 'service:http_errors:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_errors:rate5m{service="checkout"}'
            value: 1

      - expr: 'service:http_errors:ratio5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_errors:ratio5m{service="checkout"}'
            value: 0.25

      # The service named ghost must NOT be invented by the rules.
      - expr: 'service:http_requests:rate5m{service="ghost"}'
        eval_time: 10m
        exp_samples: []

    alert_rule_test:
      # Not enough pending time to fire.
      - eval_time: 2m
        alertname: CheckoutHigh5xxRatio
        exp_alerts: []

      # Condition has remained true long enough.
      - eval_time: 10m
        alertname: CheckoutHigh5xxRatio
        exp_alerts:
          - exp_labels:
              service: checkout
              team: payments
              severity: warning
            exp_annotations:
              summary: "5xx ratio cao ở checkout"

      - eval_time: 10m
        alertname: CheckoutTelemetryMissing
        exp_alerts: []

  # SCENARIO 2: 12.5% errors, below the 20% threshold.
  - name: healthy-traffic
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",service="checkout",instance="a",method="GET",code="200"}'
        values: '0+60x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="a",method="GET",code="500"}'
        values: '0+10x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="b",method="GET",code="200"}'
        values: '0+150x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="b",method="GET",code="500"}'
        values: '0+20x15'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout"}'
            value: 4

      - expr: 'service:http_errors:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_errors:rate5m{service="checkout"}'
            value: 0.5

      - expr: 'service:http_errors:ratio5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_errors:ratio5m{service="checkout"}'
            value: 0.125

    alert_rule_test:
      - eval_time: 10m
        alertname: CheckoutHigh5xxRatio
        exp_alerts: []

      - eval_time: 10m
        alertname: CheckoutTelemetryMissing
        exp_alerts: []

  # SCENARIO 3: checkout gone, another service still has traffic.
  - name: missing-checkout
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",service="search",instance="x",method="GET",code="200"}'
        values: '0+60x15'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples: []

      - expr: 'absent_over_time(http_requests_total{job="api",service="checkout"}[10m])'
        eval_time: 10m
        exp_samples:
          - labels: '{job="api",service="checkout"}'
            value: 1

    alert_rule_test:
      # The missing condition is pending but not firing.
      - eval_time: 1m
        alertname: CheckoutTelemetryMissing
        exp_alerts: []

      # Condition has persisted for 2 minutes.
      - eval_time: 2m
        alertname: CheckoutTelemetryMissing
        exp_alerts:
          - exp_labels:
              job: api
              service: checkout
              team: payments
              severity: critical
            exp_annotations:
              summary: "Không có request telemetry cho checkout"

      - eval_time: 10m
        alertname: CheckoutHigh5xxRatio
        exp_alerts: []

  # SCENARIO 4: all Counter series exist but remain at zero.
  - name: zero-traffic
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",service="checkout",instance="a",method="GET",code="200"}'
        values: '0x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="a",method="GET",code="500"}'
        values: '0x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="b",method="GET",code="200"}'
        values: '0x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="b",method="GET",code="500"}'
        values: '0x15'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout"}'
            value: 0

      - expr: 'service:http_errors:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_errors:rate5m{service="checkout"}'
            value: 0

      # Absence is NOT true when series are present with value zero.
      - expr: 'absent_over_time(http_requests_total{job="api",service="checkout"}[10m])'
        eval_time: 10m
        exp_samples: []

    alert_rule_test:
      - eval_time: 10m
        alertname: CheckoutHigh5xxRatio
        exp_alerts: []

      - eval_time: 10m
        alertname: CheckoutTelemetryMissing
        exp_alerts: []

  # SCENARIO 5: 50% errors but only 0.2 requests/second.
  - name: low-traffic-high-errors
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",service="checkout",instance="a",method="GET",code="200"}'
        values: '0+3x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="a",method="GET",code="500"}'
        values: '0+3x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="b",method="GET",code="200"}'
        values: '0+3x15'
      - series: 'http_requests_total{job="api",service="checkout",instance="b",method="GET",code="500"}'
        values: '0+3x15'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout"}'
            value: 0.2

      - expr: 'service:http_errors:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_errors:rate5m{service="checkout"}'
            value: 0.1

      - expr: 'service:http_errors:ratio5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_errors:ratio5m{service="checkout"}'
            value: 0.5

    alert_rule_test:
      - eval_time: 10m
        alertname: CheckoutHigh5xxRatio
        exp_alerts: []

      - eval_time: 10m
        alertname: CheckoutTelemetryMissing
        exp_alerts: []
~~~

**Điểm quan trọng:** `promql_expr_test` kiểm metric name và labels sau recording rules; `alert_rule_test` chỉ liệt kê **alerts đang Firing**. Một case Pending tương ứng `exp_alerts: []`. Không dùng `exp_alerts: []` để diễn tả query parser error; nếu query lỗi, test phải báo FAIL và cần sửa syntax/cardinality.

## 20. Chạy test suite và đọc đầu ra của promtool

Trong thư mục **sandbox riêng** chứa hai YAML vừa sao chép:

~~~bash
promtool --version
promtool check rules rules.yml
promtool test rules test.yml
~~~

Mục tiêu của `check rules` là kiểm cú pháp/schema của rule file; mục tiêu `test rules` là đánh giá rules với samples giả lập và so kết quả thực với expected. Cú pháp có thể được chạy mà **không cần Prometheus Server** hoặc Alertmanager đang chạy.

Một ví dụ thông báo khi bài test PASS:

~~~text
Unit Testing:  test.yml
  SUCCESS
~~~

Đây là **đầu ra minh họa cần đạt**, không phải log đã được chạy trong quá trình biên soạn. Khi một case FAILED, giữ nguyên expected output/fixture, đọc chi tiết `exp` và `got`; đừng sửa test cho xanh trước khi hiểu lý do.

## 21. Assert metric name của recording rule

Hai biểu thức:

~~~promql
sum by (service) (rate(http_requests_total{job="api"}[5m]))

service:http_requests:rate5m{service="checkout"}
~~~

đều kỳ vọng **giá trị 4 req/s** trong fixture HIGH, nhưng tên metric khác:

~~~text
Biểu thức sum by(...) thuần:
  {service="checkout"} = 4

Recorded series:
  service:http_requests:rate5m{service="checkout"} = 4
~~~

`promql_expr_test` cố ý có **hai assertions khác nhau**. Nó sẽ phát hiện sai lệch nếu người viết rule đổi nhầm `record:` thành metric name khác hoặc làm rơi nhãn `service`.

Metric name của recording rule chính là nhãn đặc biệt `__name__` trong TSDB; khi báo cáo output contract, đừng chỉ so value mà bỏ `__name__`.

## 22. Assert nhãn và cardinality: đúng số chưa chắc đúng service

Source có bốn series theo `instance=a|b` và `code=200|500`, mỗi series còn có `job=api,method=GET`. Recording rule:

~~~promql
sum by (service) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

chỉ ghi **một** series:

~~~text
service:http_requests:rate5m{service="checkout"} 4
~~~

Không được giữ `instance`, `code`, `job` hay `method` vì rule thiết kế tổng per service. Một thay đổi từ `sum by(service)` sang `sum by(instance)` có thể vẫn cho tổng số 4 **nếu người đọc cộng bằng mắt**, nhưng output thực là **hai series** và mất nhãn service. Unit test expected đúng một labelset sẽ FAIL.

Trong production, nếu cần giữ `cluster` hoặc `namespace`, phải sửa **hợp đồng dữ liệu trước** (và test), không tự cho phép thêm labels chỉ vì xuất hiện trong exporter.

## 23. Assert `ratio` bằng tổng lỗi chia tổng lưu lượng

Từ fixtures HIGH:

~~~text
Success a = 60/min = 1 req/s
Failure a = 30/min = 0.5 req/s
Success b = 120/min = 2 req/s
Failure b = 30/min = 0.5 req/s

Global requests/s = 1 + .5 + 2 + .5 = 4
Global 5xx/s = .5 + .5 = 1
Global 5xx ratio = 1 / 4 = 0.25
~~~

Ở trường hợp HEALTHY, tổng 240/phút và lỗi 30/phút → ratio `0.125`. Cả hai scenario đều kiểm được thresholds và output. Một suite chỉ có HIGH sẽ dễ bỏ qua bug “alert luôn fire vì dùng nhầm comparison `>= 0`”.

**Không** tính `avg(rate(5xx) / rate(all))` cho các instances khi tải khác nhau; ratio per-instance là những tỷ lệ có trọng số khác nhau, trung bình số học thường sai toàn service. Dùng tổng tử/tổng mẫu sau khi `rate` Counter từng series.

## 24. Timeline kiểm alert HIGH có `for: 3m`

Với `evaluation_interval: 1m`, Counter fixtures từ phút 0 đến phút 15:

~~~text
t=0m:    rate[5m] chưa đủ 2 samples -> chưa có biểu thức HIGH.
t>=1m:   bắt đầu có ít nhất 2 samples; volume và ratio tăng về mức ổn định.
t=2m:    chưa đủ thời gian pending 3m -> không firing.
t=10m:   biểu thức đã ổn định và đúng liên tục nhiều cycles -> firing.
~~~

Trong YAML:

~~~yaml
alert_rule_test:
  - eval_time: 2m
    alertname: CheckoutHigh5xxRatio
    exp_alerts: []
  - eval_time: 10m
    alertname: CheckoutHigh5xxRatio
    exp_alerts:
      - exp_labels:
          service: checkout
          team: payments
          severity: warning
        exp_annotations:
          summary: "5xx ratio cao ở checkout"
~~~

Đây là **đoạn trích**, test file hoàn chỉnh vẫn ở mục 19. Nếu cần kiểm chính xác giây đầu tiên Pending/Firing, xây fixture đơn giản với giá trị ngưỡng đủ cao từ mốc đã xác định và test thêm nhiều `eval_time`; dữ liệu `rate` ở sát biên cửa sổ còn chịu extrapolation.

## 25. Timeline kiểm alert MISSING có `for: 2m`

Trong scenario MISSING, có data của `search` nhưng **không** có sample checkout:

~~~text
t=0m:  absent_over_time(...checkout...[10m]) trả 1
       -> điều kiện MISSING xuất hiện lần đầu, Pending.
t=1m:  vẫn Pending, chưa firing.
t=2m:  điều kiện tồn tại liên tục 2 phút -> Firing.
t=10m: nếu không có checkout, vẫn điều kiện MISSING đúng.
~~~

Test ở `1m` mong `exp_alerts: []`, ở `2m` mong một alert gồm `job=api`, `service=checkout`, `team=payments`, `severity=critical`. Đó là nhãn suy từ exact matchers của `absent_over_time` cộng labels do rule tự thêm.

**Lưu ý thực chiến:** nếu trước khi t=0 đã có checkout samples, alert cần đợi đủ **10m cửa sổ không có samples**, rồi thêm **2m pending** trước khi firing. Trong unit test này dataset bắt đầu không có checkout từ đầu, nên lần evaluate ở t0 đã nhìn thấy absence; không được suy rằng mọi lỗi missing thực tế fire sau đúng 2 phút kể từ lần scrape cuối.

## 26. Vì sao scenario ZERO không được gắn nhãn “missing”?

Với `values: '0x15'`, mỗi Counter có **16 samples**, tất cả value 0. `rate` ra 0, nên:

~~~text
request rate 0
error rate   0
ratio = 0/0 = NaN
absent_over_time(...[10m]) -> empty vector (vẫn có samples)
~~~

Ở test file, chúng ta assert request/error rates `value: 0` và absence expression `exp_samples: []`, đồng thời hai alerts **không firing** tại t10.

Không thêm `or vector(0)` vào ratio để che sự khác biệt giữa **zero traffic** và **no telemetry**. Nếu SLO chính thức định nghĩa zero traffic là “không có lỗi” thì có thể thiết kế một query/reporting policy riêng, nhưng giữ alert mất telemetry độc lập để không đánh mất tín hiệu hỏng instrumentation.

## 27. Vì sao ratio 50% không đủ để fire trong scenario LOW?

Tất cả bốn Counters chỉ tăng 3 mỗi phút:

~~~text
Total requests = 4 × 3/min = 12/min = 0.2 req/s
5xx errors      = 2 × 3/min = 6/min = 0.1 req/s
Error ratio     = 0.1/0.2 = 0.5 = 50%
~~~

Ratio `0.5 > 0.20` là đúng, nhưng request rate `0.2 > 1` là sai. Phép `and on(service)` chỉ giữ series từ vế trái nếu vế phải **có** series sau phép so sánh `>1`. Nhờ vậy alert không fire ở traffic quá thấp.

Ngưỡng volume gate không phải chiến thuật loại bỏ toàn bộ rare-but-critical errors. Với thanh toán thất bại hoàn toàn ở một request duy nhất, có thể cần alert khác dựa trên availability, synthetic transactions hoặc absolute error counts; hãy thiết kế alert coverage theo SLO/threat model.

## 28. Khi `promql_expr_test` trả expected empty

Trong scenario MISSING:

~~~yaml
- expr: 'service:http_requests:rate5m{service="checkout"}'
  eval_time: 10m
  exp_samples: []
~~~

Mặc dù service `search` có input và recording rule có thể sinh metric `service:http_requests:rate5m{service="search"}`, selector **checkout** phải rỗng. Đó là expected behavior.

Trong scenario HIGH:

~~~yaml
- expr: 'service:http_requests:rate5m{service="ghost"}'
  eval_time: 10m
  exp_samples: []
~~~

Đây là negative assertion bảo đảm rule không tự tạo dữ liệu cho service không có input. **Không** thay `exp_samples: []` thành `value: 0`; một sample có giá trị 0 **đã hiện diện** là dữ kiện khác.

## 29. `fuzzy_compare` chỉ dung sai float rất nhỏ

`fuzzy_compare: true` trong test format giúp tránh mismatch ở **bit cuối mantissa** khi có float arithmetic; không phải cho phép một ratio nghiệp vụ sai đáng kể.

~~~text
Expected 0.25, got 0.25   → đúng
Expected 0.125, got 0.125 → đúng
Expected 0.25, got 0.5    → sai ngưỡng/logic, không được bỏ qua
Expected service label, got instance label → sai contract, không phải float error
~~~

`increase()` và `rate()` có extrapolation, nên nếu mở rộng fixtures với Counter resets/scrape gaps, không tính expected đơn giản bằng `(last-first)/window` mà bỏ qua range boundaries. Đối chiếu Prometheus engine/version, ghi chính xác `interval`, `eval_time`, samples thuộc cửa sổ và đặc tính reset.

## 30. Khi hai recording rules phụ thuộc nhau

Trong `rules.yml`, ratio dùng **hai recorded metrics**:

~~~promql
service:http_errors:rate5m
  / on(service)
service:http_requests:rate5m
~~~

Nếu thay thứ tự và đưa ratio trước hai rates trong cùng group, ratio có thể đọc những samples từ lần evaluate trước (hoặc chưa có metric lần đầu), làm output trễ/rỗng. Theo tài liệu, rules trong cùng group được đánh giá **tuần tự** với cùng evaluation timestamp, nên bài chủ động đặt hai rates trước ratio.

Nếu tách sang nhiều groups:

~~~yaml
group_eval_order:
  - checkout-rates
  - checkout-ratio
  - checkout-alerts
~~~

`group_eval_order` trong test hỗ trợ mô phỏng thứ tự evaluate **theo nhóm**. Nó **không** tự áp đặt thứ tự giữa những rule groups production; thay đổi group layout cần xem xét rule ordering/evaluation semantics thật.

## 31. Source Counter reset và test extension

Ví dụ một process restart:

~~~yaml
input_series:
  - series: 'http_requests_total{job="api",service="checkout",instance="a",code="200"}'
    values: '0 60 120 180 10 70 130 190 250 310 370'
~~~

Ở phút 4, Counter giảm 180 → 10 do reset. Nếu lấy `last-first` thẳng, tốc độ có thể bị âm hoặc thấp giả. `rate()` của Prometheus nhận diện Counter reset và điều chỉnh khi tính tốc độ.

Để mở rộng suite:

1. Thêm một `tests[]` scenario riêng với một instance reset, instance khác không reset.
2. Tính request rate bằng `rate(counter[5m])` **trên mỗi series**, sau đó `sum by(service)`.
3. Chạy test trên bản `promtool` đã pin, đối chiếu extrapolation tại `eval_time: 4m,5m,8m`.
4. Tránh chọn numeric oracle chỉ dựa trên raw last-first; nếu cần con số chính xác, kiểm engine tại từng timestamp.
5. Xác nhận labels `service` vẫn đúng, không sinh tốc độ âm do reset.

Đây là **bài mở rộng**, không thêm vào hai file chuẩn để giữ baseline có oracle tính tay đơn giản, có thể chạy và dễ review.

## 32. Scrape gaps và staleness làm `rate` rỗng

Syntax fixture hỗ trợ `_` cho missing sample và `stale` cho stale marker:

~~~yaml
input_series:
  - series: 'http_requests_total{job="api",service="checkout",instance="a",code="200"}'
    values: '0 60 120 _ _ stale _ _'
~~~

Những ký hiệu này khác Counter bằng 0:

- `_`: không có sample tại slot đó, nhưng instant selector có thể tìm mẫu gần nhất theo lookback.
- `stale`: series bị đánh dấu stale và instant selector sau mốc ấy không chọn lại sample trước stale.
- `rate(...[5m])`: chỉ tính khi có ít nhất hai samples float hợp lệ trong cửa sổ của **chính series đó**.
- Khi không có valid error numerator, vector division có thể trở thành **empty**, không đương nhiên 0% lỗi.

Với Prometheus v3, range selectors có biên trái mở/phải đóng, khác với một số hành vi ở v2; pin version trong CI và kiểm fixture tại biên rõ ràng khi nâng cấp.

## 33. Quy tắc về nhãn không được phá trong dự án

Mọi nguồn metric có thể có:

~~~text
job, instance, service, method, code
cluster, namespace, pod, revision, replica (tùy hệ thống)
~~~

Nhưng rule per service đã khai báo `sum by(service)` chỉ giữ service. Điều này có lợi:

- Giảm cardinality của recorded series so với per-pod series.
- Tránh `pod`, `instance` hoặc `revision` thay đổi sau deployment làm chart/alerts biến động.
- Giữ alert routing ổn định.

**Nguy cơ:** nếu nhiều clusters có cùng `service="checkout"` trong một Prometheus/remote query scope, `sum by(service)` sẽ gộp các clusters. Cần sửa thành `sum by(cluster,service)` khi multi-cluster là yêu cầu thật, và test expected labelsets theo cluster.

Đối với HA remote backends, `sum` trên dữ liệu của hai replicas chưa dedup có thể nhân đôi request rates. Một ratio có thể vẫn giữ nguyên vì cả tử/mẫu đều nhân đôi, nên phải kiểm riêng recorded **request rate** và nguồn HA dedup. Unit tests fixtures không thay thế integration test dedup/sharding.

## 34. Dùng output recorded metric đúng đơn vị

Các output:

~~~promql
service:http_requests:rate5m
service:http_errors:rate5m
service:http_errors:ratio5m
~~~

khác Counter `http_requests_total`:

| Metric | Loại logic | Có nên áp `rate()` lại? |
|---|---|---|
| `http_requests_total` | Counter raw | Có, khi cần tốc độ |
| `service:http_requests:rate5m` | Gauge-like rate đã tính | **Không** |
| `service:http_errors:rate5m` | Gauge-like rate đã tính | **Không** |
| `service:http_errors:ratio5m` | Gauge-like ratio đã tính | **Không** |

Không đặt `rate(service:http_requests:rate5m[5m])` trong dashboard như thể metric này còn là Counter. Nếu cần tỷ lệ lỗi trong 30 phút, cần thiết kế dữ liệu/recording rule cho cửa sổ phù hợp, không lấy `avg_over_time` của các ratios rồi coi là weighted global ratio.

## 35. Cách đọc lỗi `promtool check rules`

Những lỗi thường gặp:

| Nhóm | Ví dụ | Cách sửa |
|---|---|---|
| Indentation YAML | `expr:` sai mức indent | Kiểm group/rules array, YAML parse |
| PromQL syntax | Thiếu `)` hoặc `[5m]` | Chạy `promtool check rules` |
| Rule name | `record:` không hợp lệ | Dùng metric name hợp lệ |
| Label names | Key label không hợp lệ | Sửa `labels` theo data model |
| Duplicate rules | Cùng output name/labelset | Loại duplicate, phân vùng đúng |
| Field sai schema | `interval: 60` khi cần duration | Dùng `1m` hoặc `60s` |
| Lint warnings | Duplicate hoặc naming convention | Xem flags `--lint`/release |

`check rules` không chứng minh toán học của ratio đúng hay alert fire ở đúng thời điểm; sau khi checker PASS vẫn phải chạy **unit test**.

## 36. Cách đọc lỗi `promtool test rules`

Ví dụ failure:

~~~text
exp:
  service:http_errors:ratio5m{service="checkout"} 0.25
got:
  service:http_errors:ratio5m{service="checkout"} 0.75
~~~

Hãy kiểm lỗi thường gặp: numerator dùng `code="200"` thay `code=~"5.."`, mẫu số dùng sai service/job, trùng scrape, hoặc expected fixture nhập không đúng. Nếu `got` là:

~~~text
service:http_errors:ratio5m{instance="a"} ...
service:http_errors:ratio5m{instance="b"} ...
~~~

thì vấn đề là **labelset/cardinality**, không phải chỉ numeric.

Với alert test FAIL, xem `exp_labels` và `exp_annotations` đã render; `team` hoặc `severity` khác sẽ làm test fail dù điều kiện toán học đúng.

## 37. Chạy các bài test đã chọn trong quá trình debug

Kiểm với `promtool test rules --help` của version đang dùng. Một số release hỗ trợ:

~~~bash
# Liệt kê flags của bản cài:
promtool test rules --help

# Lọc test group theo regex:
promtool test rules --run 'high-traffic-high-errors' test.yml

# Xem thông tin chi tiết (nếu release hỗ trợ):
promtool test rules --debug test.yml

# In diff màu giữa expected và actual (một số release ghi experimental):
promtool test rules --diff test.yml
~~~

Khi sửa test, chạy **toàn bộ suite** một lần nữa, không chỉ một group đang debug. Đặc biệt, fixtures độc lập dễ tạo ra regression ở healthy/missing mà một HIGH-only test không phát hiện.

## 38. Unit test không thay thế Prometheus/Alertmanager runtime

| Điều đã kiểm bằng promtool | Điều vẫn cần kiểm sau deploy |
|---|---|
 Rule file parse hợp lệ | Prometheus đã reload rule file chưa? |
 Expr output đúng cho fixture | Exporter thực có labels/status code như fixture? |
 `for` firing theo dữ liệu giả lập | Rule group evaluation có missed iterations? |
 Alert labels/annotations đúng | Alertmanager route/silence/inhibition thực đúng? |
 `rate` trên Counter mẫu | Scrape interval/jitter/missing samples thực đúng? |
 Output service-level labels | HA replicas/shards/remote backend dedup đúng? |
 Missing telemetry condition | Có expected service inventory và external monitoring? |

Một suite unit test xanh không chứng minh alert notification thực đã được gửi hoặc dashboard Grafana đã dùng đúng datasource. Cần canary/staging riêng và monitor sau rollout.

## 39. Cấu hình Prometheus tối thiểu để nạp rule (minh họa)

Để sử dụng rule trong Prometheus Server chạy thật, file `prometheus.yml` phải **tham chiếu** rule file:

~~~yaml
global:
  scrape_interval: 30s
  evaluation_interval: 1m
rule_files:
  - /etc/prometheus/rules/checkout.yml
scrape_configs:
  - job_name: api
    static_configs:
      - targets:
          - 'api.example.internal:9100'
~~~

Đoạn trên **chỉ minh họa**, giả định target expose `http_requests_total` và rule file được mount đúng path. Nếu dùng Prometheus Operator, cần dùng PrometheusRule CRD/selector phù hợp, không chỉnh generated `prometheus.yml` trong Pod.

Trước thay đổi production: review PR, `promtool check config`, `check rules`, `test rules`; phân phối và reload/rollout theo quy trình được duyệt, sau đó **đọc lại Rules API trên từng replica**. Không gửi request `/-/reload` công khai; lifecycle endpoint cần bật có chủ đích và bảo vệ.

## 40. Kiểm sau deploy bằng HTTP API ở direct instance

Ví dụ **read-only** trên sandbox hoặc endpoint đã được cấp quyền:

~~~bash
# Kiểm rule đang được server nạp, không chỉ có file trên disk.
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=record'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'

# Xem alerts hiện tại (Pending/Firing) của server.
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'

# Xem thông tin reload active config.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
~~~

Kiểm lần lượt:

1. Group `checkout-sli` xuất hiện và có đúng **5 rules**.
2. Ba recorded metrics có outputs như query contract khi raw metrics đã có.
3. Alert state đúng khi traffic/error changes xảy ra; không chủ động gây traffic lỗi production để test.
4. Rule health, lastEvaluation và evaluation duration ổn định.
5. Metrics/logs không có lỗi reload/evaluation mới.
6. Nếu có HA replicas, **đọc từng process trực tiếp**, không chỉ query qua LB/dedup.

Một rule tồn tại trong `/api/v1/rules` chưa đảm bảo đã ghi được samples; có thể expression trả empty vì target/labels sai hoặc chưa đủ hai samples cho `rate[5m]`.

## 41. Quan sát trạng thái alert và nhãn tổng hợp

Prometheus có series nội bộ `ALERTS` cho alerts đang Pending hoặc Firing:

~~~promql
ALERTS{alertname="CheckoutHigh5xxRatio",alertstate="pending"}
ALERTS{alertname="CheckoutHigh5xxRatio",alertstate="firing"}
~~~

Các series này mang nhãn alertname/alertstate cộng những labels liên quan. Một alert từ `service:http_errors:ratio5m` theo service có thể có `service="checkout"`, `team="payments"`, `severity="warning"`, nhưng **không còn `instance`** nếu đã aggregate.

Trong unit test, `exp_alerts` chỉ kiểm **Firing**, không tự kiểm Pending. Nếu muốn quan sát Pending trên runtime, dùng Prometheus Alerts page, `/api/v1/alerts` hoặc `ALERTS{alertstate="pending"}`; nếu cần automated tests cho pending state chi tiết, xây thêm runtime/integration scenario theo approval.

Alertmanager có thể gộp và route alerts dựa vào labels; một bộ labels sai sẽ gây sai receiver hoặc duplicate alert groups dù `expr` trả đúng ratio.

## 42. Tích hợp CI với rule validation + tests

Một CI runner được chuẩn bị sẵn `promtool` **phiên bản pinned** có thể chạy:

~~~bash
set -eu
promtool --version
promtool check rules rules.yml
promtool test rules test.yml
~~~

Quy tắc merge:

- **Không merge** nếu check rules hoặc test rules exit nonzero.
- Không dùng `|| true` để che test failures.
- Không tự động cập nhật `exp_samples` theo actual output mà bỏ review SLI contract.
- Khi đổi `record:` name, `sum by()` labels hoặc thresholds/`for`, phải cập nhật unit tests tương ứng trong cùng PR.
- CI phải kiểm đầy đủ `test.yml` sau khi sửa, không chỉ case `--run`.
- Giữ diagnostics của failed assertions trong logs được phân quyền, tránh in raw metrics có user IDs/PII hoặc tokens.
- Pin release vì PromQL semantics, flags và native histogram support thay đổi giữa versions.

Nếu CI môi trường container, nên chọn image chứa `promtool` đúng release và xác nhận entrypoint/path; không viết lệnh phụ thuộc vào một tag `latest` không cố định. Unit test chạy tại build time, không dùng credentials tới Prometheus production.

## 43. Test mutation: chứng minh các assertions thật sự có tác dụng

**Chỉ sửa bản sao `rules.yml` trong sandbox**, chạy test và khôi phục. Đề xuất:

| Mutation | Lỗi kỳ vọng | Test nào bắt? |
|---|---|---|
| `sum by(service)` → `sum by(instance)` ở requests rate | Output thiếu `service`, tăng series | Recording metric exp_samples |
| `code=~"5.."` → `code="200"` | Error rate trở thành success rate | Errors rate/ration numeric |
| Alert ratio threshold `0.20` → `0.30` | HIGH 25% không fire | Firing test ở 10m |
| Bỏ `for: 3m` | HIGH có thể fire khi t2 | Pending test ở 2m |
| Bỏ volume gate `> 1` | LOW 50% fire sai | LOW alert test |
| Đổi `absent_over_time` thành `vector(0)` | Tạo sample 0 không nhãn ngay cả khi telemetry đủ; alert có thể fire sai | HEALTHY/ZERO alert tests và MISSING labels |
| Gắn label `instance` vào recorded metric | Sai contract service-only | Expected labelset |

**Mục tiêu:** ít nhất hai mutations khác nhóm phải làm suite FAIL, trong đó một lỗi **label** và một lỗi **alert behavior**. Nếu mọi mutation vẫn PASS, suite chưa đủ bảo vệ hợp đồng.

## 44. Mở rộng fixture khi thêm service/region/cluster

Giả sử production có:

~~~text
http_requests_total{service="checkout",cluster="vn",instance="a",...}
http_requests_total{service="checkout",cluster="sg",instance="b",...}
~~~

Với `sum by(service)`, hai clusters có thể bị gộp. Nếu SLO muốn alert riêng từng cluster, recording rules nên dùng:

~~~promql
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Sau đó ratio division phải match `on(cluster,service)` và alert thêm `cluster` vào expected labels, annotations/routing. Một migration như vậy phải cập nhật đồng bộ:

1. Source metric labels và scrape relabeling.
2. Recording rules và naming convention.
3. Alert expressions, ownership/routing labels.
4. Fixtures multi-cluster và expected samples.
5. Grafana variables/dashboards.
6. HA dedup + query layer assumptions.

Không thêm label động `request_id`, `user_id` hoặc `pod_uid` vào recorded SLI; có thể gây cardinality nổ khi traffic tăng.

## 45. Khi dùng Prometheus Operator và PrometheusRule CRD

Nếu hệ thống chạy Prometheus Operator, cùng rules có thể được đóng gói vào `PrometheusRule`:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-sli
  namespace: monitoring
  labels:
    prometheus: main
spec:
  groups:
    - name: checkout-sli
      interval: 1m
      rules:
        - record: service:http_requests:rate5m
          expr: sum by(service)(rate(http_requests_total{job="api"}[5m]))
        # Các rules còn lại phải chuyển nguyên vẹn từ rules.yml.
~~~

Đây là **đoạn minh họa CRD, không phải manifest hoàn chỉnh để deploy**. Prometheus CRD cần `ruleSelector`/`ruleNamespaceSelector` phù hợp với labels/namespace của resource. Một CRD được apply thành công chưa chứng minh Operator đã sinh config mới, config-reloader đã reload hay alert đang được đánh giá.

Nghiệm thu phải đọc Rules API trên từng replica/shard như mục 40, xác nhận ngữ nghĩa nhãn/values tương tự fixtures. Tránh sửa generated YAML trực tiếp trong Pod vì Operator có thể reconcile ghi đè.

## 46. Check sự phụ thuộc của Alertmanager sau khi test rules

`promtool test rules` **không** gửi notifications đến Alertmanager. Để notification hoạt động trong production, cần thêm:

~~~text
Prometheus alerting config có active Alertmanager endpoints
    ↓
Firing alert labels/annotations đúng
    ↓
Alertmanager route/group_by/receiver đúng
    ↓
Silences và inhibitions được áp như thiết kế
    ↓
Notification integration gửi và nhận thành công
~~~

Nếu một alert Firing trong Prometheus mà không có notification:

- Kiểm <code>/api/v1/alertmanagers</code> có endpoints đang hoạt động.
- Kiểm Alertmanager routing và receivers, không tự thay silence/inhibition.
- Kiểm labels `team`/`severity` do rule tạo, nhãn external (như `cluster`) và HA dedup.
- Phân biệt `for` timer trong Prometheus với `group_wait/group_interval/repeat_interval` ở Alertmanager.

Chỉ chạy end-to-end notification test với **receiver/canary được phép**, tránh gửi page thật cho đội trực ngoài ý muốn.

## 47. Rule evaluation health và giới hạn chi phí

Recording rules giúp giảm query cost cho dashboard, nhưng bản thân chúng vẫn phải được evaluate theo interval. Khi output mất hoặc No data:

~~~promql
prometheus_rule_evaluation_failures_total
prometheus_rule_group_last_duration_seconds
~~~

Tên self-metrics có thể khác theo version, nhưng các nhóm tín hiệu cần theo dõi gồm rule evaluation failures, missed iterations, duration, số rule groups và reload status. Một rule chậm hơn evaluation interval có thể khiến các lần evaluate tiếp theo bị bỏ qua, tạo gaps trong recorded series.

Ngoài ra, output `sum by(service)` có cardinality theo số service hiện diện; nếu labels của `service` do ứng dụng tạo động (ví dụ user IDs vô tình đưa vào service), recording rules vẫn có thể bùng nổ. Không mặc định mọi recording rule đều luôn “rẻ” chỉ vì expression đã được ghi trước.

## 48. Bảo vệ pipeline thay đổi rule trong production

Sơ đồ gating:

~~~mermaid
flowchart LR
  PR["Rule change PR"] --> LINT["promtool check rules"]
  LINT --> UNIT["promtool test rules"]
  UNIT --> REVIEW["SLO + labels + noise review"]
  REVIEW --> CANARY["Staging/canary verification"]
  CANARY --> ROLLOUT["Controlled per-replica rollout"]
  ROLLOUT --> MON["Observe rules, alerts, load"]
  MON --> DONE{"Gate PASS?"}
  DONE -->|Yes| CLOSE["Complete + evidence"]
  DONE -->|No| BACK["Rollback last-known-good"]
~~~

**Sau merge**: đánh giá loaded rule revision, actual target labels và alert states. Nếu Canary phát hiện lỗi, rollback qua GitOps/reloader/restart strategy phù hợp, rồi xác minh từng replica; không chỉ `git revert` rồi cho rằng server tự trở về.

## 49. Lab A — Dựng `rules.yml` và `test.yml` trong sandbox

**Mục tiêu:** có một suite có thể chạy độc lập với Prometheus Server, biết cách đọc kết quả và xác nhận đúng files.

### Chuẩn bị

1. Chọn thư mục sandbox có quyền ghi của chính người học.
2. Sao chép **nguyên toàn bộ** code block `rules.yml` từ mục 12.
3. Sao chép **nguyên toàn bộ** code block `test.yml` từ mục 19.
4. Kiểm không vô tình thêm Markdown headings, code fences hoặc text giải thích vào hai file YAML.
5. Kiểm `rule_files: [rules.yml]` tham chiếu path tồn tại tương đối với test file.

### Chạy

~~~bash
# Chạy trên bản sao sandbox, không sửa production rules.
promtool --version
promtool check rules rules.yml
promtool test rules test.yml
~~~

### Kết quả kỳ vọng

~~~text
check rules: SUCCESS / exit 0
test rules:  SUCCESS / exit 0
5 scenarios được đánh giá:
  high-traffic-high-errors
  healthy-traffic
  missing-checkout
  zero-traffic
  low-traffic-high-errors
~~~

**PASS Lab A:** chỉ ra được 3 recording rules + 2 alerts trong rule file, 5 test groups và mỗi expected result quan trọng bằng cách tra YAML. Một lần có SUCCESS chưa đủ nếu người học không phân biệt `check rules` với `test rules`.

## 50. Lab B — Tính oracle bằng tay trước khi nhìn kết quả

**Đề bài:** từ `input_series` HIGH và HEALTHY, điền bảng:

| Case | Requests/s | Errors/s | Ratio | High alert ở t10 |
|---|---:|---:|---:|---|
| HIGH | ? | ? | ? | ? |
| HEALTHY | ? | ? | ? | ? |
| LOW VOLUME | ? | ? | ? | ? |
| ZERO | ? | ? | ? | ? |

**Đáp án:**

| Case | Requests/s | Errors/s | Ratio | High alert ở t10 |
|---|---:|---:|---|---|
| HIGH | 4 | 1 | 0.25 | Firing |
| HEALTHY | 4 | 0.5 | 0.125 | Không |
| LOW VOLUME | 0.2 | 0.1 | 0.5 | Không (volume gate) |
| ZERO | 0 | 0 | NaN | Không |

**PASS Lab B:** tính `rate()` có đơn vị requests/s, phân biệt tỷ lệ 0.25 với 25, và không ghi 0 cho kết quả `0/0`. Nếu số expected không khớp, kiểm ngay các increments trong `input_series` trước khi sửa PromQL.

## 51. Lab C — Kiểm Pending và Firing theo evaluation timeline

### Bài toán

Alert HIGH có `for: 3m`, alert MISSING có `for: 2m`. Từ `alert_rule_test` trong `test.yml`, hãy trả lời:

1. HIGH ở `2m` có firing không?
2. HIGH ở `10m` có firing không?
3. MISSING ở `1m` có firing không?
4. MISSING ở `2m` có firing không khi dataset chưa từng có checkout?
5. `exp_alerts: []` có nghĩa là alert đã resolve hoàn toàn không?

### Đáp án

1. **Không**: chưa đủ `for`, dù điều kiện có thể đang Pending.
2. **Có**: dữ liệu cao liên tục và đủ thời gian.
3. **Không**: MISSING mới Pending.
4. **Có**: điều kiện absence đúng từ t0, đủ 2m.
5. **Không chắc**: trong unit test, chỉ khẳng định **không có firing alert** tại mốc đó. Alert có thể chưa active, Pending hoặc đã resolved.

**PASS Lab C:** diễn giải đúng hai đồng hồ `range [10m]` và `for:2m`, không trộn với các timers của Alertmanager.

## 52. Lab D — Phân biệt ZERO TRAFFIC với MISSING TELEMETRY

### Fixture A — Counter vẫn hiện diện

~~~yaml
input_series:
  - series: 'http_requests_total{job="api",service="checkout",instance="a",code="200"}'
    values: '0x15'
~~~

Đây là đoạn dữ liệu độc lập minh họa; bài test chuẩn đã có **bốn series** zero traffic.

### Fixture B — Không có checkout samples

~~~yaml
input_series:
  - series: 'http_requests_total{job="api",service="search",instance="x",code="200"}'
    values: '0+60x15'
~~~

Kiểm:

~~~promql
absent_over_time(http_requests_total{job="api",service="checkout"}[10m])
~~~

Expected: ở A, output empty vì checkout có sample value0; ở B, output `{job="api",service="checkout"} 1`. Điều này chứng minh **metric presence** khác với **metric value**.

**PASS Lab D:** thiết kế được alert riêng cho missing telemetry, đồng thời giải thích vì sao không dùng `or vector(0)` để giấu missing data trên SLI.

## 53. Lab E — Volume gate phòng tránh false positives

Trong HIGH:

~~~text
ratio=0.25 > 0.20
requests rate=4 > 1
→ High alert hợp lệ.
~~~

Trong LOW:

~~~text
ratio=0.5 > 0.20
requests rate=0.2 < 1
→ High alert KHÔNG được fire.
~~~

### Thực hành

1. Xác minh các `promql_expr_test` trong `low-traffic-high-errors` cho rate/ratio.
2. Xác minh alert test ở `10m` mong `exp_alerts: []`.
3. Trong bản sao sandbox, thử bỏ nhánh gate `and on(service)(rate > 1)` khỏi rule.
4. Chạy `promtool test rules test.yml`.
5. Kỳ vọng LOW alert test FAIL; khôi phục rule để suite PASS.

**PASS Lab E:** biết volume gate tác động tới **alert predicate**, không thay thế metric availability/low-traffic monitoring.

## 54. Lab F — Mutation testing cho nhãn và threshold

**Chỉ làm trên rule file trong sandbox.** Baseline: `promtool test rules test.yml` được mong đợi PASS trước khi mutation.

### Mutation 1 — Sai nhãn

~~~promql
# Thay sai:
sum by (instance) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Expected failure: recording `service:http_requests:rate5m` không còn output `{service="checkout"} 4`; có nhiều series theo instance và alert downstream có thể sai.

### Mutation 2 — Sai threshold

~~~text
Alert comparison từ > 0.20 thành > 0.30.
HIGH fixture ratio = 0.25.
~~~

Expected failure: HIGH ở `10m` sẽ không Firing, trái `exp_alerts`. Sau đó khôi phục chính xác file baseline và chạy toàn suite lại.

**PASS Lab F:** hai mutations khác nhóm đều bị phát hiện; không “sửa” expected cho khớp lỗi.

## 55. Lab G — Thiết kế change review & CI gate

### Yêu cầu

Lập checklist PR cho thay đổi cảnh báo checkout gồm:

~~~text
Change owner:
Reason for threshold:
Source metric: http_requests_total
Required labels: job,service,code,instance
Recorded labels: service
Windows: rate 5m, absent 10m
Alert for: high 3m, missing 2m
Volume gate: >1 req/s
Test cases: HIGH,HEALTHY,MISSING,ZERO,LOW
Promtool version:
Rollback revision:
Canary owner:
~~~

Gating:

~~~bash
set -eu
promtool check rules rules.yml
promtool test rules test.yml
~~~

Đề xuất reviewers phê duyệt khi suite bảo vệ đúng labels/values và không lẫn zero/missing; rollout có monitor riêng cho scrape failures, rule evaluations và HA replicas.

**PASS Lab G:** một PR thay đổi logic phải có corresponding tests và giải thích về alert noise/cost; review không chỉ nhìn “PromQL parse được”.

## 56. Case study A — Metric đổi nhãn `code` thành `status`

Sau khi ứng dụng được nâng cấp, HTTP instrumentation đổi:

~~~text
Trước: http_requests_total{service="checkout",code="500"}
Sau:   http_requests_total{service="checkout",status="500"}
~~~

Recording rule vẫn filter `code=~"5.."`. Query `service:http_requests:rate5m` vẫn có data vì không lọc code, nhưng `service:http_errors:rate5m` có thể **trở thành empty**. Phép chia ratio không match series và cũng empty; alert HIGH im lặng.

### Quy trình phát hiện

1. Query raw Counter không filter code để thấy labels thực.
2. So `code` và `status` trong samples/metadata sau scrape và metric relabel.
3. Thêm test fixture về **source label contract** hoặc integration test exporter.
4. Cập nhật rule/producer theo review, không dùng regex match mọi status label một cách tùy tiện.
5. Kiểm lại request rate, error rate, ratio, alert và missing telemetry độc lập.

**Giới hạn của suite:** nếu mọi fixture luôn có nhãn `code`, unit test có thể PASS dù producer production đã đổi thành `status`. Cần canary kiểm **raw labels thật**.

## 57. Case study B — Trung bình tỷ lệ lỗi theo instance làm sai global SLI

Một team thay global ratio bằng:

~~~promql
avg by(service) (
  sum by(service,instance) (
    rate(http_requests_total{code=~"5.."}[5m])
  )
  /
  sum by(service,instance) (
    rate(http_requests_total[5m])
  )
)
~~~

Nếu hai instances có tổng tải khác nhau, trung bình per-instance ratios **không bằng** tổng lỗi / tổng requests. Với case HIGH:

~~~text
Instance a: 30 errors / 90 total = 0.3333...
Instance b: 30 errors / 150 total = 0.2
Arithmetic mean ≈ (0.3333 + 0.2)/2 = 0.2667
Correct global ratio = 60/240 = 0.25
~~~

**Bộ fixture HIGH cố ý có skew traffic** để phát hiện bug: expected `0.25` nhưng query sai trả khoảng `0.2667`. Nếu hai instances luôn có tải bằng nhau, lỗi này có thể bị che. Hãy giữ ít nhất một data case asymmetric.

## 58. Case study C — Bỏ volume gate tạo alert nhiễu

Dịch vụ checkout có một phút chỉ 12 requests, 6 trong số đó lỗi. Ratio = 50%, nhưng số lượng mẫu quá ít và chính sách alert được thiết kế chỉ áp khi request rate vượt 1/s.

Một lập trình viên giản lược:

~~~promql
service:http_errors:ratio5m{service="checkout"} > 0.20
~~~

và bỏ nhánh volume gate. Alert có thể Firing khi ratio 50% dù chỉ 0.2 req/s. Trong suite đã có scenario LOW ở phút10; `alert_rule_test` mong **không Firing**, vì thế bắt được thay đổi.

**Quan trọng:** gate không phải bảo đảm an toàn mọi SLO; ứng dụng rất ít traffic vẫn có thể ngừng phục vụ hoàn toàn. Cần một alert khác cho synthetic checkout/availability hoặc absolute failures theo chính sách, không dùng mỗi ratio gate để khẳng định hệ thống khỏe.

## 59. Case study D — No data bị hiển thị thành 0%

Một Grafana panel dùng:

~~~promql
service:http_errors:ratio5m{service="checkout"} or vector(0)
~~~

Khi source metrics biến mất, vế trái trống; `vector(0)` trả sample không có nhãn với value0. Dashboard hiển thị “0% lỗi”, khiến đội vận hành tưởng service ổn định.

Unit test MISSING trong dự án giữ hai điều kiện độc lập:

- Recorded ratio cho checkout có thể empty vì không có source.
- `CheckoutTelemetryMissing` vẫn Firing sau đúng delay theo fixture.

**Không dùng fallback 0 để thay alert dữ liệu mất.** Với dashboard nếu cần một card hiển thị số, hãy thiết kế No data state riêng, kèm alert availability và timestamp freshness.

## 60. Case study E — Trùng scrape HA khiến request rate gấp đôi

Một hệ thống remote query thu hai replicas Prometheus cùng scrape checkout:

~~~text
Replica a: 4 requests/s
Replica b: 4 requests/s (same source, HA copy)
Global sum without HA dedup: 8 requests/s (SAI)
~~~

Nếu cả lỗi và tổng đều bị nhân đôi, error ratio vẫn:

~~~text
errors = 2/s
requests = 8/s
ratio = 2/8 = 0.25  (trông vẫn đúng)
~~~

Vì vậy suite phải assert riêng `service:http_requests:rate5m=4` và `service:http_errors:rate5m=1`, không chỉ ratio 0.25. Tuy nhiên fixture offline không mô phỏng được toàn bộ HA query dedup/multi-cluster topology; cần integration test remote query backend với nhãn replica/shard rõ ràng.

## 61. Case study F — Test PASS nhưng rule chưa được nạp trong Prometheus

Một PR chỉnh `rules.yml`, CI chạy `promtool test rules` thành công. Nhưng `prometheus.yml` ở server không chứa đúng đường dẫn `rule_files`, hoặc Prometheus Operator không chọn PrometheusRule CRD do nhãn/namespace selector. Dashboard:

~~~promql
service:http_errors:ratio5m{service="checkout"}
~~~

trả empty dù raw `http_requests_total` vẫn có data.

### Các bước chẩn đoán

1. Xác minh source artifact revision được deploy và rule file nằm ở path đúng.
2. Đọc `/api/v1/status/config` để xem loaded `rule_files`.
3. Đọc `/api/v1/rules?type=record` để xem actual groups/rules.
4. Kiểm reload success/last time và group evaluation health.
5. Query trực tiếp raw metric, kiểm rate window và labels.
6. Xác minh trên **từng replica**, không chỉ một request qua load balancer.

**Bài học:** unit test bảo vệ tính toán; **deployment verification** chứng minh production process thực sự chạy đúng rules. Không coi `promtool` SUCCESS là bằng chứng đã phát alert/notify người trực.

## 62. Câu hỏi tự đánh giá có đáp án

**1. Recording rule khác truy vấn PromQL trên dashboard ở đâu?**

**Đáp án:** recording rule được evaluate định kỳ và **ghi kết quả thành time series mới** với tên từ `record:`, giúp tái sử dụng và giảm chi phí truy vấn lặp lại.

**2. Dự án tạo bao nhiêu recording rules và alerts?**

**Đáp án:** **3 recording rules**: requests rate, errors rate, ratio; **2 alerts**: high 5xx ratio và missing telemetry.

**3. Vì sao phải tính `rate` Counter trước `sum`?**

**Đáp án:** `rate` xử lý Counter resets theo từng series; sum raw Counters trước có thể che reset và cho tốc độ sai.

**4. Metrics đầu vào của bài tên gì?**

**Đáp án:** `http_requests_total`, Counter với `job,service,instance,method,code`.

**5. Output labels của recorded request rate là gì?**

**Đáp án:** chỉ `service` vì expression dùng `sum by(service)`.

**6. Tên metric được lưu của recorded request rate là gì?**

**Đáp án:** `service:http_requests:rate5m`; đây là nhãn `__name__` mới được rule gán.

**7. HIGH fixture có tổng requests bao nhiêu mỗi phút?**

**Đáp án:** **240/phút** từ a 90 và b 150, tương đương **4 requests/s**.

**8. HIGH fixture có bao nhiêu errors mỗi giây?**

**Đáp án:** **1/s** vì 60 lỗi 5xx/phút.

**9. HIGH fixture có ratio bao nhiêu?**

**Đáp án:** **0.25 hay 25%**: errors/s 1 chia requests/s 4.

**10. HEALTHY fixture có ratio bao nhiêu?**

**Đáp án:** **0.125 hay 12,5%**: 30 lỗi/phút trên 240 requests/phút.

**11. Vì sao LOW có ratio50% nhưng alert HIGH không fire?**

**Đáp án:** request rate chỉ **0.2/s**, không vượt volume gate `>1/s`.

**12. Trong ZERO, request rate và error rate là gì?**

**Đáp án:** đều **0/s**, vì Counter có samples nhưng không tăng.

**13. Trong ZERO, ratio `0/0` có bằng 0 không?**

**Đáp án:** không, là **NaN** theo floating-point arithmetic, khác empty vector.

**14. Nếu source Counter của checkout mất hoàn toàn, recording ratio có trở thành 0% không?**

**Đáp án:** không mặc định. Các recorded inputs có thể rỗng nên ratio không có series; cần alert missing telemetry độc lập.

**15. `absent_over_time` có trả 1 khi Counter vẫn có samples value0 không?**

**Đáp án:** không. Nó chỉ kiểm **sự hiện diện samples trong range**, không xét value0 là thiếu data.

**16. Alert `CheckoutTelemetryMissing` cần bao lâu để fire?**

**Đáp án:** phải có **10m không có matching samples** rồi điều kiện vẫn đúng liên tục **2m**; trong fixture chưa có checkout từ t0 nên firing tại t2.

**17. Alert HIGH có ngưỡng nào và `for` bao lâu?**

**Đáp án:** ratio **>0.20**, requests rate **>1 req/s**, **`for: 3m`**.

**18. Trong `alert_rule_test`, `exp_alerts: []` nghĩa gì?**

**Đáp án:** không có **firing alerts** kỳ vọng tại mốc đó; chưa chứng minh alert hoàn toàn inactive vì có thể Pending.

**19. `promql_expr_test` kiểm gì ngoài numeric value?**

**Đáp án:** tên metric, **toàn bộ labelset**, số series và kết quả rỗng hay có samples.

**20. `0+60x15` đại diện cho bao nhiêu samples?**

**Đáp án:** **16 samples**, từ 0 tại t0 đến 900 ở t15 với interval1m.

**21. `0x15` có nghĩa 15 lần scrape không?**

**Đáp án:** theo expanding notation là **16 samples bằng 0** (một sample gốc và 15 bước thêm), không phải 15 samples.

**22. `evaluation_interval` và `interval` trong test khác gì?**

**Đáp án:** `evaluation_interval` xác định nhịp evaluate rules, còn `interval` trong test group là khoảng cách giữa input samples.

**23. `group_eval_order` trong test dùng để làm gì?**

**Đáp án:** xác định thứ tự evaluate các **rule groups trong unit test** khi có phụ thuộc; không thay runtime production scheduling.

**24. Vì sao đặt hai recording rates trước ratio trong cùng group?**

**Đáp án:** rules trong một group evaluate tuần tự; ratio cần đọc outputs của hai rules đứng trước cùng evaluation timestamp.

**25. `promtool check rules` và `promtool test rules` khác nhau thế nào?**

**Đáp án:** check rules kiểm YAML/PromQL syntax và lint; test rules dùng fixtures kiểm **kết quả tính toán/alert states**.

**26. `promtool test rules` có cần Prometheus Server đang chạy không?**

**Đáp án:** không. Unit tests được đánh giá bằng `promtool` với dữ liệu `input_series`.

**27. Unit test có chứng minh exporter production dùng nhãn `code` không?**

**Đáp án:** không. Fixture giả định input labels; cần integration check raw telemetry thực.

**28. Vì sao nên giữ test case HEALTHY ngoài HIGH?**

**Đáp án:** chứng minh alert **không fire** khi ratio dưới threshold, tránh alert luôn active do predicate sai.

**29. Vì sao thêm `service="ghost"` vào expected empty query?**

**Đáp án:** kiểm rule không tự tạo series giả cho service không có input.

**30. `fuzzy_compare: true` có chấp nhận expected ratio0.25 nhưng got0.2667 không?**

**Đáp án:** không; nó chỉ nới sai lệch rất nhỏ ở bit cuối float, không che phép tính sai.

**31. Thay `sum by(service)` thành `sum by(instance)` làm gì?**

**Đáp án:** thay output labelset và cardinality; expected service-only recording series sẽ không còn khớp.

**32. Vì sao không `rate()` lại trên recorded request rate?**

**Đáp án:** metric `:rate5m` đã là tốc độ/Gauge-like value, không còn raw Counter.

**33. `absent_over_time` có biết một Pod mất nếu Pod khác cùng service còn phát không?**

**Đáp án:** không. Nó kiểm absence của **toàn bộ selector**, cần expected inventory để tìm missing replicas.

**34. Alertmanager `group_wait` có phải Prometheus `for` không?**

**Đáp án:** không. `for` điều khiển Pending→Firing trên Prometheus, còn `group_wait` điều khiển trì hoãn notification ở Alertmanager.

**35. CI unit tests xanh có chứng minh Prometheus đã nạp rules mới không?**

**Đáp án:** không. Cần kiểm loaded rule files, Rules API và outputs trên từng replica sau deploy.

**36. Vì sao chỉ kiểm ratio có thể bỏ qua lỗi trùng HA replicas?**

**Đáp án:** khi cả errors và total đều bị nhân đôi, ratio vẫn giữ 25% dù request rate ghi sai; kiểm riêng rates và HA dedup.

**37. Nếu `rate(...[5m])` không có series, hai nguyên nhân thường gặp?**

**Đáp án:** ít hơn **hai samples** trong cửa sổ hoặc label selector không match source (ngoài scrape/staleness issues).

**38. Vì sao nên pin phiên bản promtool trong CI?**

**Đáp án:** parser/PromQL semantics, format/flags và features (như histogram) có thể thay đổi giữa releases.

**39. Mutation testing dùng để làm gì?**

**Đáp án:** cố tình làm sai nhãn, threshold hoặc volume gate trong sandbox để chứng minh suite **có phát hiện regression**.

**40. Điều kiện nghiệm thu cuối của dự án là gì?**

**Đáp án:** rule file hợp lệ, 5 fixtures có expected labels/values/alerts đúng, suite PASS với promtool pinned, mutations quan trọng FAIL như mong đợi, và có canary/runtime verification cùng rollback khi triển khai thật.

## 63. Checklist nghiệm thu bài thực hành

| Nhóm | Tiêu chí | Kết quả cần có |
|---|---|---|
| **Source** | Dataset dựa vào metric `http_requests_total` | Counter increments và labels rõ |
| Source | Chỉ lọc `job="api"` đúng scope | Không tính nhầm scrape jobs |
| Source | 5xx filter đúng `code=~"5.."` | Không lẫn 200/400 |
| Source | Có hai instances với traffic khác nhau | Bắt được lỗi avg-of-ratios |
| **Rules** | Có 3 recording rules | Requests, errors, ratio |
| Rules | `rate` trước `sum` | Counter resets được xử lý đúng |
| Rules | `sum by(service)` | Không giữ instance/code/method/job |
| Rules | Ratio dùng `on(service)` | Key match rõ và unique |
| Rules | Group order đúng | Ratio ở sau hai rates |
| **Alerts** | HIGH threshold >0.20 | Case HIGH kích hoạt |
| Alerts | Request volume gate >1/s | LOW không kích hoạt |
| Alerts | `for: 3m` | Có Pending/Firing tests |
| Alerts | Severity/team/service labels | Alert routing contract ổn định |
| Alerts | Missing dùng `absent_over_time(...[10m])` | Không lẫn No data với 0 |
| Alerts | Missing `for: 2m` | Có negative và positive tests |
| Alerts | Annotations render từ labels | Summary đúng service |
| **Fixtures** | HIGH 240/min, 60 errors/min | Rate4, errors1, ratio0.25 |
| Fixtures | HEALTHY 240/min, 30 errors/min | Rate4, errors0.5, ratio0.125 |
| Fixtures | MISSING có search nhưng không có checkout | Missing firing t2 |
| Fixtures | ZERO có Counter samples value0 | Không Missing, không HIGH |
| Fixtures | LOW ratio0.5 với rate0.2 | Gate chặn HIGH |
| **Tests** | `exp_samples` có đầy đủ name/labels/value | Đúng output contract |
| Tests | `exp_samples: []` cho selector ghost | Không tạo series giả |
| Tests | `exp_alerts: []` kiểm no-firing | Không coi Pending là Firing |
| Tests | `exp_labels`/`exp_annotations` đúng | Team/severity/summary khớp |
| Tests | `fuzzy_compare` không che sai logic | Ratio sai đáng kể vẫn FAIL |
| Tests | Mutations nhãn + threshold bị phát hiện | Suite có sức chống regression |
| **Tooling** | `promtool --version` đã ghi | Version pinned |
| Tooling | `promtool check rules` | Exit 0 |
| Tooling | `promtool test rules` | Exit 0 |
| **Rollout** | CI chặn merge khi tests fail | Không có `|| true` |
| Rollout | Rule được nạp vào Prometheus thật | Rules API trên từng replica |
| Rollout | Samples/rule evaluation khỏe sau đủ cycles | Không No data bất ngờ |
| Rollout | Alertmanager route và receiver đúng | Có canary được duyệt |
| Rollout | HA dedup, label/cardinality được kiểm | Không duplicate rates |
| Rollout | Rollback revision/owner rõ | Không triển khai mù |

**Quy tắc PASS:** với một người mới học, chỉ cần dựng đúng hai file trong sandbox, giải thích được các oracle và nhận kết quả `promtool` tương ứng. Với một thay đổi production, cần thêm review/canary, kiểm đúng **process đã nạp rules** và notification routing, vì unit test không kiểm đường dữ liệu thực.

## 64. Tài liệu chính thức và lưu ý phiên bản

Các nguồn sau nên được kiểm với **Prometheus/promtool release đang dùng**, vì cú pháp, flags và semantics có thể tiến hóa:

- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `rule_files`, `tests`, `input_series`, `values` dạng `a+bxn`, `promql_expr_test`, `exp_samples`, `alert_rule_test`, `exp_alerts` và alert annotations.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): YAML groups/rules, name `record:`, sequential evaluation trong group, `interval`, labels, reload và rule evaluation limits.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, labels/annotations templates, Pending/Firing, `ALERTS` time series.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check rules`, `promtool test rules`, các flags `--run`, `--debug`, `--diff`, JUnit output tùy release.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): Instant/range vectors, sample lookback, labels, `offset`, query time.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`, `on/ignoring`, vector matching, comparison filters, set `and`.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `absent_over_time`, Counter resets và extrapolation, zero traffic behavior.
- [Prometheus — Best practices for recording rules](https://prometheus.io/docs/practices/rules/): naming convention `level:metric:operations` và nhất quán recorded metrics.
- [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/): alert semantics, meaningful labels và runbook/context.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `rule_files`, `scrape_configs`, `evaluation_interval` và reload.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/rules`, `/api/v1/alerts`, runtime config và per-process readback.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `PrometheusRule` CRD và `ruleSelector`/`ruleNamespaceSelector`.
- [Prometheus — v3 Migration guide](https://prometheus.io/docs/prometheus/latest/migration/): chú ý thay đổi range selection boundaries và các tính năng khi pin test runner.

**Giới hạn cần công bố rõ:** hai artifact `rules.yml` và `test.yml` trong bài được soạn theo tài liệu schema chính thức và có oracle tính tay, nhưng **không có log thực thi `promtool` trên runtime ở lượt viết này**. Người học phải chạy trong sandbox để xác minh với đúng release, sau đó CI và staging canary kiểm thêm ngữ nghĩa của deployment thực. Không in credentials, không đụng đến files ngoài hai đường dẫn bài được giao.

## 65. Kết luận

Dự án biến một yêu cầu “cảnh báo khi HTTP 5xx cao” thành **hợp đồng có thể kiểm thử**: ba recording rules tính request rate, error rate và tỷ lệ lỗi; hai alerting rules bảo vệ **high error ratio có traffic gate** và **missing telemetry**. Mỗi kết quả được mô tả bằng *metric name, labelset, giá trị, cửa sổ thời gian và trạng thái alert*, không chỉ là một con số trên dashboard.

Bộ `test.yml` có năm kịch bản độc lập: **HIGH 25%/4 req/s**, **HEALTHY 12,5%/4 req/s**, **MISSING checkout**, **ZERO Counter có sample nhưng không tăng** và **LOW 50%/0,2 req/s**. Nhờ đó, một thay đổi sai ở `sum by(service)`, code matcher, ngưỡng 20%, `for:3m` hoặc volume gate có thể bị phát hiện trong CI trước khi tác động đến cảnh báo thực. `promql_expr_test` bảo vệ tên metrics/labels/values; `alert_rule_test` bảo vệ firing timeline và expanded labels/annotations.

Quy trình chuẩn là **xác định SLI → tạo rules → tính oracle → viết fixtures → promtool check/test → mutation regression → CI review → staging/canary → quan sát sau deploy**. Không trộn `No data` với 0, không avg các per-instance error ratios, không đánh đồng alert Pending với Firing, và không xem một unit test PASS là bằng chứng Prometheus/Alertmanager production đã load và route đúng. Khi cần vận hành thực, kiểm từng replica, giữ last-known-good revision và rollback theo change approval.
