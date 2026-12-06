# Viết kiểm thử quy tắc bằng chuỗi đầu vào và thời điểm đánh giá xác định

Một nhóm vận hành cập nhật alert **ExporterDown** để giảm nhiễu. Cú pháp YAML hợp lệ, Prometheus reload thành công, dashboard vẫn có dữ liệu, nhưng khi exporter thật sự bị mất, cảnh báo không chuyển sang trạng thái **firing** đúng thời điểm. Ở nhóm khác, recording rule dùng **rate** được đổi nhãn làm một cảnh báo phụ thuộc không còn tìm thấy series. Những lỗi này không thể phát hiện bằng kiểm tra cú pháp đơn thuần.

Cách phòng ngừa là kiểm thử **cùng rule logic** trên các **chuỗi mẫu đầu vào do ta quy định** và đối chiếu **kết quả tại những thời điểm đánh giá cụ thể**. Prometheus cung cấp công cụ **promtool test rules** để làm điều đó mà không cần một server Prometheus đang hoạt động hoặc tạo sự cố thật trên hệ thống.

Bài thuộc chương **Kiểm thử** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Module hướng đến vận hành Prometheus từ time-series model, scrape, discovery, relabeling, PromQL và recording/alerting rules đến TSDB, Grafana, cardinality và hiệu năng. Bài này tập trung vào **kiểm thử hành vi của rule bằng test data và đồng hồ mô phỏng có tính xác định**.

**Kết quả học tập**

1. Phân biệt **kiểm tra cú pháp**, **unit test PromQL/rules**, **test tích hợp với scrape** và **test thực tế kênh cảnh báo**.
2. Viết đúng cấu trúc **rule_files**, **evaluation_interval**, **tests**, **input_series**, **values**, **alert_rule_test** và **promql_expr_test**.
3. Đọc các ký hiệu chuỗi **a+bxN**, **axN**, **_**, **_xN**, **stale** và quy chúng thành thời điểm lấy mẫu.
4. Chọn **eval_time** để kiểm tra alert ở trạng thái chưa đủ thời gian **for**, bắt đầu firing và phục hồi.
5. Kiểm tra recording rules bằng **giá trị và labels**, không chỉ kiểm tra biểu thức PromQL có parse được.
6. Làm chủ **start_timestamp**, các hàm liên quan thời gian, **external_labels**, **external_url** và **group_eval_order**.
7. Bao phủ counter reset, cửa sổ rate, mất mẫu, staleness, nhiều replicas, nhãn và kết quả rỗng.
8. Đưa unit test vào CI với phiên bản promtool cố định, kiểm chứng regression và biết giới hạn của unit tests.

## 1. Tư duy kiểm thử rule dựa trên dữ liệu và thời gian

### 1.1. Ba lớp kiểm thử khác nhau

| Lớp kiểm thử | Ví dụ | Trả lời được | Chưa trả lời được |
|---|---|---|---|
| **Syntax/config validation** | promtool check rules | YAML, PromQL, schema rule hợp lệ? | Rule có firing đúng phút, labels đúng không? |
| **Deterministic unit test** | promtool test rules | Với input giả định tại T, expression/alert trả gì? | Scrape network, TLS, SD, Alertmanager thực tế có chạy? |
| **Integration/end-to-end** | Test exporter/Prometheus/Alertmanager riêng | Ingest, rule eval, alert delivery có hoạt động? | Không thay unit test edge cases logic một cách rẻ và nhanh |

Một kiểm thử tốt về **for: 3m** có thể tạo input **up** chuyển từ 1 sang 0 ở phút thứ nhất và hỏi kết quả ở phút 3, 4 và 6. Không cần tắt exporter production để xác nhận.

### 1.2. Rule được kiểm thử như hàm theo thời gian

~~~text
Rule files:
  alert: CheckoutTargetDown
  expr: up{job="checkout"} == 0
  for: 3m

Test group:
  interval: 1m
  input:
    t=0m  up=1
    t=1m  up=0
    t=2m  up=0
    t=3m  up=0
    t=4m  up=0
    t=5m  up=0
    t=6m  up=1

Expected firing alerts:
  t=1m  []
  t=3m  []
  t=4m  [checkout-a]
  t=6m  []
~~~

Đây là **mô hình**: pending bắt đầu khi expression trở thành true và rule được evaluate lần đầu tại **1m**. Với evaluation interval 1m và for=3m, thời điểm chuyển firing là **4m**, miễn rule vẫn true ở đó.

### 1.3. Prometheus không evaluate liên tục

~~~mermaid
flowchart LR
  Samples["Synthetic input series"] --> Engine["PromQL evaluator"]
  Clock["Evaluation clock"] --> Engine
  Rule["Rule files + for + labels"] --> Engine
  Engine --> Expected["Samples / firing alerts"]
  Expected --> Compare["Promtool assertions: PASS / FAIL"]
~~~

Một alert có for không đo **thời gian thật trên đồng hồ của người chạy test**. Nó đo sự liên tục của điều kiện qua **evaluation timeline mô phỏng**, nên kiểm tra vài phút có thể diễn ra rất nhanh.

### 1.4. Tính xác định là hợp đồng

Trong cùng test data, rule files, phiên bản Prometheus, evaluation time và options, kết quả cần tái lập được. Để giảm các kiểm thử mong manh:

- Khai báo rõ evaluation_interval và series interval.
- Dùng các giá trị đầu vào tối thiểu nhưng biểu đạt đầy đủ case.
- Assert ở **thời điểm ranh giới** trước và sau for, và lúc recovery.
- So đúng **labels, annotations, values và tập kết quả rỗng**.
- Pin phiên bản promtool trong CI, ghi rõ các feature flags/phần mở rộng PromQL.
- Không phụ thuộc Prometheus production, thời điểm hệ thống hiện tại hoặc dữ liệu ngẫu nhiên.

### 1.5. Những gì unit test không mô phỏng

**input_series** do người viết test đưa thẳng vào môi trường đánh giá; nó không tự dựng Kubernetes service discovery, không thực hiện HTTP scrape, không chạy target relabeling/metric relabeling hay kiểm tra remote_write. Nếu một label **job="checkout"** biến mất từ pipeline thực, unit test có thể vẫn PASS vì test đã tự inject label đó.

Muốn bảo vệ cả hệ thống, kết hợp unit tests với integration tests của discovery, scrape, ingest và Alertmanager. Đừng gọi một file rule-test PASS là bảo đảm cảnh báo ngoài đời đã gửi đến người trực.

## 2. Công cụ promtool: kiểm tra cú pháp so với kiểm thử hành vi

### 2.1. Hai lệnh có mục đích riêng

~~~bash
# Kiểm tra cú pháp / cấu trúc rule files
promtool check rules alerts.yml

# Chạy unit tests được mô tả trong test file
promtool test rules rules_test.yml
~~~

**check rules** chỉ biết rule expressions/configs hợp lệ. **test rules** dùng chuỗi dữ liệu và assertions để xác nhận kết quả.

### 2.2. File test tham chiếu rule files

Một bộ tài liệu thông thường trên repo của nhóm:

~~~text
monitoring/
  rules/
    alerts.yml
    recording.yml
  tests/
    checkout_test.yml
~~~

Trong **checkout_test.yml**:

~~~yaml
rule_files:
  - ../rules/alerts.yml
  - ../rules/recording.yml

evaluation_interval: 1m

tests:
  - name: checkout-smoke
    interval: 1m
    input_series: []
    alert_rule_test: []
    promql_expr_test: []
~~~

Đây là **khung cấu trúc**, chưa phải bộ kiểm thử có giá trị: không có input hay assertions. Các đường dẫn tương đối trong **rule_files** cần được kiểm tra từ đúng ngữ cảnh promtool/working directory trong CI; không giả định một working directory bất kỳ.

### 2.3. Cấu trúc test theo tài liệu chính thức

~~~yaml
rule_files:
  - alerts.yml
  - recording.yml

evaluation_interval: 1m
fuzzy_compare: false

group_eval_order:
  - base-recordings
  - dependent-alerts

tests:
  - name: baseline
    start_timestamp: "2026-01-01T00:00:00Z"
    interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="api-a:9100"}'
        values: '1x5'
    external_labels:
      cluster: staging
    external_url: "https://prometheus.example.test"
    alert_rule_test: []
    promql_expr_test: []
~~~

**Từng field có vai trò riêng**; một số trường ở đây để minh họa nơi đặt chứ không phải bắt buộc ở mọi test. Không dùng domain giả định như endpoint production.

### 2.4. Ý nghĩa các field đầu tệp

| Field | Tác dụng |
|---|---|
| **rule_files** | Những tệp rule thực sự được dùng để evaluate; hỗ trợ glob theo tài liệu |
| **evaluation_interval** | Tần suất mô phỏng evaluate rules, mặc định 1m |
| **fuzzy_compare** | So float mềm hơn chút ở bit cuối mantissa, mặc định false |
| **group_eval_order** | Thứ tự evaluate những rule groups được liệt kê tại cùng thời điểm |
| **tests** | Các nhóm tình huống, mỗi nhóm có data và assertions |

Nếu không cần phụ thuộc thứ tự group, đừng đưa group_eval_order chỉ để trông đầy đủ. Nếu recording rule feed alert rule, thứ tự phải được chỉ định hoặc thiết kế để không dựa vào thứ tự tình cờ.

### 2.5. Ý nghĩa các field của một test group

| Field | Tác dụng |
|---|---|
| **name** | Tên tình huống; có thể dùng lọc khi chạy --run |
| **start_timestamp** | Mốc thời gian 0 của test group, mặc định Unix epoch |
| **interval** | Khoảng cách giữa các mẫu input_series, mặc định evaluation_interval |
| **input_series** | Chuỗi dữ liệu giả định theo metric name và labels |
| **alert_rule_test** | Assert các **firing alerts** cho alertname tại eval_time |
| **promql_expr_test** | Assert vector samples của một PromQL expression tại eval_time |
| **external_labels** | Labels bên ngoài rule, sử dụng trong alert templates |
| **external_url** | External URL cung cấp cho alert templates |

### 2.6. Check syntax không chạy test data

Một rule:

~~~yaml
- alert: TargetDown
  expr: up == 0
  for: 3m
~~~

có thể hợp lệ hoàn toàn khi **check rules**, nhưng **không có assertion nào** về việc một target mới mất bao lâu mới firing. Vì vậy pipeline CI chỉ có **promtool check rules** là chưa đủ.

### 2.7. Một test file có thể kiểm tra nhiều rule files

~~~bash
promtool test rules test-alerts.yml test-recording.yml test-edge-cases.yml
~~~

Người viết có thể chia theo loại rule, loại tình huống hoặc mức độ criticality. Mỗi test group nên self-contained và có tên biểu đạt hành vi; tên mơ hồ "test1" không giúp khi CI báo FAIL.

## 3. Chuỗi đầu vào: input_series và values

### 3.1. Định nghĩa một time series

~~~yaml
input_series:
  - series: 'up{job="checkout",instance="api-a:9100"}'
    values: '1 1 0 0 0 1'
~~~

Với **interval: 1m**, đây là sáu samples tại t=0,1,2,3,4,5 phút:

| t | value |
|---|---:|
| 0m | 1 |
| 1m | 1 |
| 2m | 0 |
| 3m | 0 |
| 4m | 0 |
| 5m | 1 |

Tên/nhãn dùng dạng **PromQL series notation**: metric name rồi các labels. Không đặt timestamp trực tiếp bên trong mỗi sample value; timestamps được suy từ interval và start_timestamp.

### 3.2. a+bxN — mở rộng thành N+1 samples

~~~yaml
values: '10+5x4'
~~~

được mở thành:

~~~text
10 15 20 25 30
~~~

Ở đây **N=4 là số bước tăng sau sample đầu**, tổng cộng **5 samples**, không phải 4. Đây là lỗi off-by-one phổ biến khi đặt eval_time ở cuối chuỗi.

### 3.3. a-bxN — chuỗi giảm dần

~~~yaml
values: '10-2x4'
~~~

tương đương:

~~~text
10 8 6 4 2
~~~

Ký hiệu thích hợp cho gauge giảm hoặc một Counter reset được biểu diễn rõ bằng các đoạn ghép; nó không tự có semantics "counter reset" trong parser. Việc reset là do PromQL rate/increase xử lý theo chuỗi Counter.

### 3.4. axN — lặp một giá trị N+1 lần

~~~yaml
values: '0x5'
~~~

tương đương sáu số 0:

~~~text
0 0 0 0 0 0
~~~

Ví dụ **up** ở trạng thái down liên tục và **for: 5m**; cần kiểm tra chính xác phút đầu điều kiện bắt đầu true.

### 3.5. Ghép các đoạn

~~~yaml
values: '1x2 0x3 1x2'
~~~

mở thành:

~~~text
1 1 1 0 0 0 0 1 1 1
~~~

Với interval 1m: ba lần up=1 ở 0m..2m; bốn lần up=0 ở 3m..6m; ba lần up=1 ở 7m..9m. Đừng bỏ qua **một sample đầu tiên** của mỗi đoạn mở rộng.

### 3.6. Dấu _ đại diện missing sample

~~~yaml
values: '1 _ 1'
~~~

Trong test data có một **khoảng không có sample ở vị trí giữa**. Điều đó không nhất thiết có nghĩa PromQL instant selector ở thời điểm giữa trả **empty**: PromQL có thể dùng sample trước trong **lookback window**, nếu chưa có stale marker.

Không đồng nhất **mất một scrape** với một staleness marker.

### 3.7. _xN lặp missing samples

~~~yaml
values: '1 _x3 stale'
~~~

mở thành:

~~~text
1 _ _ _ stale
~~~

Đây là cách gọn để diễn đạt gap rồi series trở nên stale. Ký hiệu **_x3** là ba missing samples, không phải giá trị 0, không làm một Counter tự reset.

### 3.8. stale — marker chấm dứt series

~~~yaml
values: '1 1 stale _ 0'
~~~

**stale** thể hiện sample đánh dấu time series không còn hiện diện. Query instant sau stale thường không tiếp tục nhìn thấy sample cũ như một series hiện tại; khi sample 0 xuất hiện ở thời điểm sau, series có thể xuất hiện lại.

Với ký hiệu **_**, không có marker nên sample trước có thể còn được dùng trong lookback; sự khác biệt đặc biệt quan trọng khi kiểm thử alert **absent()** hoặc **up==0**.

### 3.9. Không tạo artificial input rồi suy công cụ scrape đã làm gì

Promtool rule test không gửi GET /metrics. Nếu mô phỏng:

~~~yaml
series: 'up{job="checkout",instance="api-a:9100"}'
values: '1 0 0'
~~~

bạn đang **tiêm trực tiếp up time series** như input, chứ không tạo một HTTP 500 để Prometheus tự sinh up=0. Các rule sẽ thấy đúng samples bạn cung cấp.

### 3.10. Bảng quy đổi nhanh ký hiệu

| values | Mở rộng | Số timestamps |
|---|---|---:|
| 5 | 5 | 1 |
| 5x3 | 5 5 5 5 | 4 |
| 1+2x3 | 1 3 5 7 | 4 |
| 9-3x2 | 9 6 3 | 3 |
| 1 _ 2 | 1 (missing) 2 | 3 |
| 1 _x2 stale | 1 (missing) (missing) stale | 4 |
| 1x2 0x2 | 1 1 1 0 0 0 | 6 |

Các giá trị âm, thập phân, Inf/NaN hoặc native histogram yêu cầu đúng cú pháp phiên bản; không dùng các literal phức tạp khi chưa cần.

### 3.11. Native histogram test data là trường hợp nâng cao

Prometheus documentation có notation dạng:

~~~yaml
input_series:
  - series: 'request_duration_seconds{job="checkout"}'
    values: '{{schema:1 sum:3 count:4 buckets:[1 3] offset:0}}'
~~~

Phần giữa hai dấu ngoặc kép **{{ ... }}** mô tả một native histogram sample; các fields như schema, sum, count, zero bucket, positive/negative buckets, offset và reset hint cần được hiểu đúng. Native histogram input không phải classic float bucket series có nhãn le.

Không sao chép ví dụ histogram tùy ý vào production tests mà không kiểm tra Prometheus/promtool version và sample type. Với người mới, nên bắt đầu bằng float series để làm chủ eval_time/for.

## 4. Trục thời gian: interval, evaluation_interval, eval_time

### 4.1. Hai đồng hồ khác nhau

- **tests[].interval:** khoảng cách giữa các samples được mở rộng trong input_series.
- **evaluation_interval:** khoảng cách evaluate rules trong môi trường test; nếu không khai báo thì mặc định **1m**.

Ví dụ:

~~~yaml
evaluation_interval: 1m
tests:
  - name: sampling-every-30-seconds
    interval: 30s
    input_series:
      - series: 'up{job="checkout"}'
        values: '1 0 0 0 0'
~~~

Samples lần lượt ở 0s, 30s, 60s, 90s, 120s. Rule groups có thể được evaluate ở 0s, 60s, 120s theo **evaluation_interval**; các sample nằm ở 30s và 90s vẫn ảnh hưởng PromQL range/instant selection.

**Đừng nhầm** evaluation_interval với scrape_interval trong prometheus.yml. Test chỉ có simulated input sample interval, không chạy scrape scheduler thật.

### 4.2. eval_time là offset trong test group

~~~yaml
promql_expr_test:
  - expr: 'up{job="checkout"}'
    eval_time: 2m
    exp_samples:
      - labels: 'up{job="checkout"}'
        value: 0
~~~

**eval_time: 2m** yêu cầu xét expression ở phút thứ hai tương đối với start_timestamp; nó không có nghĩa chạy test trong 2 phút thật.

### 4.3. Mốc mặc định là Unix epoch 0

Khi **start_timestamp** không được khai báo, mốc 0 là **1970-01-01T00:00:00Z**. Hàm PromQL **time()** ở eval_time=5m trả giá trị **300** (giây Unix), nếu không có start_timestamp khác.

Không viết rule có time() rồi kỳ vọng ngày/giờ hiện tại của developer laptop. Đây chính là ưu điểm của deterministic test.

### 4.4. start_timestamp làm timeline mô phỏng gần thực tế

~~~yaml
tests:
  - name: business-hours
    start_timestamp: "2026-01-01T00:00:00Z"
    interval: 1m
    input_series:
      - series: 'up{job="checkout"}'
        values: '1x5'
    promql_expr_test:
      - expr: 'vector(time() - 1767225600)'
        eval_time: 5m
        exp_samples:
          - labels: '{}'
            value: 300
~~~

Unix timestamp của **2026-01-01T00:00:00Z** là **1767225600**; eval_time=5m tương ứng 00:05:00Z. Ví dụ giúp test các rule dùng time/day-of-week/business-hour semantics mà không phụ thuộc đồng hồ hôm nay.

### 4.5. Bảng hai trục thời gian

Giả sử start_timestamp=2026-01-01T00:00:00Z, interval=30s và evaluation_interval=1m:

| Sample index | Offset | UTC |
|---|---|---|
| 0 | 0s | 00:00:00 |
| 1 | 30s | 00:00:30 |
| 2 | 60s | 00:01:00 |
| 3 | 90s | 00:01:30 |
| 4 | 120s | 00:02:00 |

Rule evaluate ở 00:00, 00:01, 00:02 theo lịch 1m. Ở 00:01, một range selector có thể thấy samples tới 00:01 theo window của nó; không tự thấy sample tương lai ở 00:01:30.

### 4.6. Biên trái range selector và số mẫu cần thiết

PromQL range selector sử dụng cửa sổ thời gian mà **biên trái bị loại, biên phải được lấy**. Ví dụ tại t=5m:

~~~promql
rate(http_requests_total[5m])
~~~

xét khoảng **(0m, 5m]**. Sample ở đúng 0m không nằm trong cửa sổ; muốn rate hoạt động cần **tối thiểu hai samples** được thấy trong window. Viết fixtures chỉ có hai samples ở t=0m và t=5m là một bẫy: tại t5m, range có thể chỉ còn sample ở 5m nên rate trả rỗng.

### 4.7. Hàm rate có extrapolation

Ngay cả khi Counter tăng đều, rate tính trên range có thể **ngoại suy đến biên cửa sổ**, và điều chỉnh reset khi được phát hiện. Vì vậy muốn assert một giá trị chính xác:

1. Chọn interval có đủ samples.
2. Ghi rõ eval_time/range.
3. Tính hoặc đối chiếu PromQL extrapolation cho phiên bản test.
4. Tránh "expected rate = chênh hai mẫu / độ dài range" nếu các mẫu không phủ đủ cửa sổ.
5. Dùng **fuzzy_compare** chỉ khi khác biệt floating point ở mức rất nhỏ, không dùng nó che sai window.

### 4.8. Dùng eval_time để kiểm tra before/at/after

Một thay đổi rule có **for: 3m** nên có ít nhất:

~~~text
1m: condition true, alert chưa firing
3m: condition true, alert vẫn chưa firing
4m: condition true, alert firing
6m: condition false, alert không còn firing
~~~

Nếu chỉ assert ở 10m, test có thể PASS dù logic firing quá sớm hoặc quá trễ vài phút. Test tại các ranh giới mới phát hiện regressions timing.

## 5. Kiểm thử alert rule đầy đủ: từ pending đến firing

### 5.1. File 1 — rules.yml

Ví dụ sau là một tệp rule độc lập có hai nhóm: alerting rule và recording rule. Trong môi trường lab, đặt nó cạnh test.yml hoặc chỉnh đường dẫn rule_files phù hợp.

~~~yaml
groups:
  - name: checkout-alerts
    interval: 1m
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 3m
        labels:
          severity: warning
        annotations:
          summary: 'Exporter {{ $labels.instance }} cannot be scraped'

  - name: checkout-recordings
    interval: 1m
    rules:
      - record: job:http_requests_total:sum
        expr: sum by (job) (http_requests_total{job="checkout"})
~~~

Đối với alert trên, **job** và **instance** được giữ từ input up series, **severity** là label do rule thêm, còn **summary** là annotation template. Promtool sẽ đối chiếu nhãn và annotation kỳ vọng, không chỉ tên alert.

### 5.2. File 2 — test.yml

~~~yaml
rule_files:
  - rules.yml

evaluation_interval: 1m

tests:
  - name: checkout-down-after-three-minutes
    interval: 1m

    input_series:
      - series: 'up{job="checkout",instance="checkout-a:9100"}'
        values: '1 0x4 1x4'
      - series: 'http_requests_total{job="checkout",instance="api-a"}'
        values: '0+120x10'
      - series: 'http_requests_total{job="checkout",instance="api-b"}'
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
            exp_annotations:
              summary: "Exporter checkout-a:9100 cannot be scraped"

      - eval_time: 6m
        alertname: CheckoutTargetDown
        exp_alerts: []

    promql_expr_test:
      - expr: 'sum by (job) (up{job="checkout"})'
        eval_time: 4m
        exp_samples:
          - labels: '{job="checkout"}'
            value: 0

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

**Ghi chú kiểm thử:** đoạn trên được soạn theo cú pháp tham khảo chính thức; cần dùng đúng phiên bản promtool ở dự án để chạy thực tế. Tệp ví dụ **không tự được tạo ra trên máy** trong lần biên soạn Markdown này.

### 5.3. Giải mã input series

Chuỗi up **1 0x4 1x4** mở thành:

| eval_time | up | Trạng thái điều kiện |
|---|---:|---|
| 0m | 1 | False |
| 1m | 0 | True, bắt đầu pending |
| 2m | 0 | True, pending |
| 3m | 0 | True, pending |
| 4m | 0 | True, đủ 3 phút → firing |
| 5m | 0 | True, firing |
| 6m | 1 | False, resolve |
| 7–10m | 1 | False |

**0x4** là năm samples giá trị 0, kéo dài từ 1m tới 5m. Cẩn thận đừng nhầm nó chỉ tạo bốn samples, khiến t5 bị tính là recovery.

### 5.4. Giải mã recording rule input

Hai series:

~~~text
api-a: 0 120 240 360 480 600 720 ...
api-b: 0  60 120 180 240 300 360 ...
~~~

Ở **t3m**: 360+180=**540**. Ở **t6m**: 720+360=**1080**. Rule tổng theo **job** làm mất instance label, nên expected output chỉ có **job="checkout"** và tên recording metric.

Nếu vô tình sửa rule thành **sum by(job,instance)**, unit test ở t3m sẽ FAIL do trả hai series có nhãn instance, ngay cả khi tổng giá trị toàn job vẫn đúng.

### 5.5. alert_rule_test chỉ kiểm tra firing alerts

~~~yaml
- eval_time: 3m
  alertname: CheckoutTargetDown
  exp_alerts: []
~~~

Điều này khẳng định **không có firing alert** ở 3m. Nó **không chứng minh không có pending alert**: trong ví dụ, điều kiện đã true từ 1m và alert đang pending.

Muốn kiểm tra state transitions ở lớp khác, xem Prometheus rule state/ALERTS time series theo đúng phiên bản, hoặc kiểm thử integration. Ở unit test cơ bản, điều quan trọng là assert **không firing sớm**, **firing khi đủ for** và **không firing sau recovery**.

### 5.6. Tại t4m, so đủ labels và annotations

~~~yaml
exp_alerts:
  - exp_labels:
      job: checkout
      instance: checkout-a:9100
      severity: warning
    exp_annotations:
      summary: "Exporter checkout-a:9100 cannot be scraped"
~~~

**exp_labels** bao gồm labels từ input sample và labels rule, nhưng **không thêm alertname** như một exp_label. Alert name được chọn riêng bởi **alertname: CheckoutTargetDown**.

Nếu rule thêm **cluster: prod**, test hiện tại FAIL (và cần update assertions nếu đây là thay đổi có chủ đích). Đây là ưu điểm: test phát hiện thay đổi alert identity/label contract.

### 5.7. Tại t6m phải kiểm tra recovery

Nếu chỉ assert t4m có firing, một rule lỗi như **expr: up{job="checkout"} >= 0** vẫn có thể tạo cảnh báo kéo dài dù exporter hồi phục. Assertion **exp_alerts: [] ở t6m** bảo vệ điều kiện kết thúc.

Nếu dùng **keep_firing_for** trên rule, cần sửa expected timeline: alert có thể tiếp tục firing có chủ đích sau khi điều kiện false. Không coi mọi recovery ở t6m đều phải resolve ngay với mọi config.

### 5.8. Test file càng nhỏ càng dễ giải thích

Một test group có thể có nhiều assertions, nhưng không nên trộn hết 40 services và nhiều logic không liên quan. Tách theo hành vi: outage có for, missing target, threshold recovery, recorded rate, label formatting, edge cases. Sự cô lập giảm khả năng một test FAIL vì tình huống khác không liên quan.

### 5.9. Lệnh chạy trong lab

~~~bash
promtool check rules rules.yml
promtool test rules test.yml
~~~

Nếu được chạy tại thư mục chứa hai file, promtool xử lý chúng theo file names ở ví dụ. Không tự claim **PASS thực tế** nếu chưa chạy lệnh trên một cặp tệp có thật và phiên bản tool cụ thể.

## 6. Kiểm thử recording rules: giá trị, nhãn và cửa sổ rate

### 6.1. Vì sao recording rule cần test riêng?

Một recording rule có thể **parse hợp lệ** nhưng tính sai do một trong các lỗi:

- Sum trước rate làm che Counter resets giữa replicas.
- Thiếu/giữ sai labels trong **sum by**.
- Selector bỏ sót environment hoặc tenant.
- Cửa sổ range quá ngắn, dữ liệu chỉ có một sample.
- Query trả **empty vector** nhưng không tạo lỗi parser.
- Giá trị sau conversion có đơn vị seconds thay vì milliseconds.
- Rule A dùng output của rule B nhưng B chưa evaluate trước nó.

Unit test cần bảo vệ cả **ý nghĩa toán học** lẫn contract của nhãn kết quả.

### 6.2. Một recording rule tổng hợp Counter

~~~yaml
groups:
  - name: checkout-recordings
    interval: 1m
    rules:
      - record: job:http_requests_total:sum
        expr: |
          sum by (job) (
            http_requests_total{job="checkout"}
          )
~~~

Với hai series tại 3m là 360 và 180, expected recording output là:

~~~text
job:http_requests_total:sum{job="checkout"} 540
~~~

Không nên assert chỉ 540; **labels** cũng là output contract. Nếu rule bất ngờ xuất ra hai series theo instance, kết quả tổng trên dashboard có thể vẫn 540 nhưng downstream alert selector sẽ khác.

### 6.3. PromQL test với một recording metric

~~~yaml
promql_expr_test:
  - expr: 'job:http_requests_total:sum'
    eval_time: 3m
    exp_samples:
      - labels: 'job:http_requests_total:sum{job="checkout"}'
        value: 540
~~~

Cách này kiểm tra **sản phẩm của recording rule**, không chỉ tính lại biểu thức nguồn. Nếu rule được đổi tên, bỏ khỏi rule_files hoặc bị đổi nhãn, test phải FAIL.

### 6.4. Một Counter đều 120 yêu cầu mỗi phút

Fixture:

~~~yaml
input_series:
  - series: 'http_requests_total{job="checkout",instance="a"}'
    values: '0+120x8'
  - series: 'http_requests_total{job="checkout",instance="b"}'
    values: '0+60x8'
~~~

Ở mỗi phút:

- A tăng 120/minute = 2 requests/s.
- B tăng 60/minute = 1 request/s.
- Tổng ổn định = 3 requests/s.

Rule:

~~~yaml
- record: job:http_requests:rate5m
  expr: |
    sum by (job) (
      rate(http_requests_total{job="checkout"}[5m])
    )
~~~

### 6.5. Chọn eval_time cẩn thận khi test rate

Với interval=1m và t5m, range **(0m,5m]** có samples t1m..t5m; đủ để extrapolate ra full window khi Counter đều theo mẫu đã cho. Kết quả kỳ vọng:

~~~yaml
promql_expr_test:
  - expr: 'job:http_requests:rate5m'
    eval_time: 5m
    exp_samples:
      - labels: 'job:http_requests:rate5m{job="checkout"}'
        value: 3
~~~

Nếu chỉ có samples t0 và t5, phép rate tại t5 có thể trả rỗng vì biên trái 0m bị loại. Không "sửa" expected bằng số 0 khi raw query là empty.

### 6.6. Vì sao rate trước sum?

Giả sử một replica A reset Counter từ 1000 xuống 30, replica B vẫn tăng 500→550. Khi sum Counter trước rate, tổng có thể giảm, tạo ra một reset giả trên population hoặc che reset của từng replica. Khi **rate từng series trước sum**, PromQL điều chỉnh reset per-series tốt hơn.

~~~promql
sum by (job) (
  rate(http_requests_total[5m])
)
~~~

khác ý nghĩa với:

~~~promql
rate(
  job:http_requests_total:sum[5m]
)
~~~

Tình huống thứ hai có thể sai khi group có một số replicas reset độc lập. Unit test nên có **một case không reset** và **một case reset một replica**, để kiểm chứng thiết kế recording rule.

### 6.7. Counter reset trong test input

~~~yaml
input_series:
  - series: 'http_requests_total{instance="a"}'
    values: '100 110 120 5 15 25'
~~~

Đây là Counter reset tại mẫu thứ tư (120→5). Với range đủ samples, **rate** phát hiện giảm và điều chỉnh reset. Nhưng giá trị trả về còn phụ thuộc **cửa sổ và extrapolation**; đừng lấy raw subtraction 25−100 rồi chia thời gian.

Nếu muốn assert rate chính xác, hãy tự tính theo thuật toán hoặc chạy promtool với window/timestamps đã cố định; một test không chính xác có thể làm người học chọn expected sai rồi sửa rule đúng thành sai.

### 6.8. Chuỗi không đủ samples

~~~yaml
input_series:
  - series: 'requests_total{job="new"}'
    values: '_ _ 10 _ _'
~~~

Trong window chỉ có một Counter sample thực, **rate(requests_total[2m])** có thể không xuất ra series. Một recording rule có output rỗng không đồng nghĩa Counter tăng 0. Phân biệt **no rate data** với **0 req/s** để không làm dashboard/alerts diễn giải sai.

### 6.9. Test đơn vị metric

Một duration metric có thể là seconds, nhưng được đổi nhãn sang milliseconds cho dashboard. Nếu rule:

~~~promql
1000 * rate(http_request_duration_seconds_sum[5m])
~~~

thì kết quả là milliseconds per second, chưa phải latency trung bình. Muốn mean duration cần chia sum rate cho count rate. Unit test có thể kiểm tra cả công thức lẫn đơn vị bằng input dễ tính và một assertion được diễn giải rõ.

### 6.10. Test regression khi đổi nhãn

Đổi rule từ:

~~~promql
sum by (job) (http_requests_total)
~~~

thành:

~~~promql
sum by (job, instance) (http_requests_total)
~~~

làm thay đổi output từ một series/job sang nhiều series/instance. Những query/alerts dùng contract cũ có thể không nhận dữ liệu mong muốn. Giữ **expected labels** trong test để review có cơ sở thay vì chỉ sửa số.

## 7. Phụ thuộc giữa các rule groups và group_eval_order

### 7.1. Một alert đọc kết quả của recording rule

~~~mermaid
flowchart LR
  Input["http_requests_total per replica"] --> Rec["base-rate group<br>job:http_requests:rate5m"]
  Rec --> Alert["high-traffic group<br>CheckoutHighTraffic"]
  Alert --> Firing["Firing alert"]
~~~

Một alerting rule có thể đọc recording metric được tạo **ở cùng evaluation timestamp**. Nếu rule groups chạy theo thứ tự không được bảo đảm, một trong các groups có thể nhìn thấy output cũ hoặc thiếu output trong lần evaluate đầu.

### 7.2. rules.yml có hai groups phụ thuộc

~~~yaml
groups:
  - name: base-rate
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{job="checkout"}[5m])
          )

  - name: high-traffic
    interval: 1m
    rules:
      - alert: CheckoutHighTraffic
        expr: job:http_requests:rate5m{job="checkout"} > 2.9
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Checkout request rate above threshold"
~~~

Để mô hình đơn giản, các Counter series tăng đều 120/min và 60/min. Vùng ổn định của recording rate khoảng 3/s; condition >2.9 khi đã có đủ dữ liệu cửa sổ.

### 7.3. test.yml chỉ định thứ tự

~~~yaml
rule_files:
  - rules.yml

evaluation_interval: 1m

group_eval_order:
  - base-rate
  - high-traffic

tests:
  - name: recording-fed-alert
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="checkout",instance="a"}'
        values: '0+120x8'
      - series: 'http_requests_total{job="checkout",instance="b"}'
        values: '0+60x8'

    promql_expr_test:
      - expr: 'job:http_requests:rate5m{job="checkout"}'
        eval_time: 5m
        exp_samples:
          - labels: 'job:http_requests:rate5m{job="checkout"}'
            value: 3

    alert_rule_test:
      - eval_time: 5m
        alertname: CheckoutHighTraffic
        exp_alerts:
          - exp_labels:
              job: checkout
              severity: warning
            exp_annotations:
              summary: "Checkout request rate above threshold"
~~~

Trong một bài test tinh gọn, người học nên có thêm assertion ở **t4m** (trước thời điểm firing). Input theo bộ đếm đều có rate tạo dần theo extrapolation; cần đánh giá chính xác phút điều kiện vượt ngưỡng khi chọn for/threshold. Ví dụ trên kiểm tra một mốc ổn định đã firing sau khi threshold true đủ lâu.

### 7.4. group_eval_order chỉ bảo đảm các groups được liệt kê

Theo tài liệu Prometheus, thứ tự đánh giá **chỉ được bảo đảm cho những group names xuất hiện trong group_eval_order** tại cùng evaluation time. Không viết một test pass tình cờ dựa vào vị trí groups không liệt kê trong file YAML rồi coi đó là contract.

### 7.5. Thứ tự nội bộ và lệch interval

Ngay cả khi group_eval_order rõ ràng, một group interval 1m còn group phụ thuộc interval 5m có thể đọc giá trị recording cũ ở một số mốc. Xác định **evaluation_interval**, **group interval** và downstream freshness SLA; test nên có nhiều eval_time qua từng biên interval, không chỉ một snapshot mà tình cờ dữ liệu đã đủ.

### 7.6. Phụ thuộc vòng tròn là mùi thiết kế

~~~text
Group A recording expr đọc metric của B
Group B recording expr đọc metric của A
~~~

Đây không còn là phụ thuộc có hướng rõ ràng; kết quả có thể phụ thuộc lần evaluation trước hoặc lịch group. Tốt hơn chia rõ **raw metrics → base recording → derived recording → alerts** và tránh vòng trong hệ thống rules.

### 7.7. Cùng tên alert ở nhiều rules

Prometheus cho phép nhiều rules có cùng alertname. Với **alert_rule_test**, một case theo alertname phải liệt kê **hợp của tất cả firing alerts** mang tên đó, không chỉ kết quả của một rule được người viết chọn. Nếu test FAIL vì có thêm một alert từ rule thứ hai, đó có thể là lỗi thiết kế trùng tên hoặc expected chưa đầy đủ.

## 8. Labels, annotations và templates trong alert assertions

### 8.1. Labels là một phần của hành vi

Một alert không chỉ có biểu thức boolean. Nó có các labels nhận từ input time series, labels bổ sung từ rule và annotations được expand theo templates. Các thành phần ảnh hưởng routing Alertmanager, dedup và thông điệp gửi người trực.

~~~yaml
- alert: ExporterDown
  expr: up{job="checkout"} == 0
  for: 3m
  labels:
    severity: critical
    owner: platform
  annotations:
    summary: "Exporter {{ $labels.instance }} is down"
~~~

Nếu team chuyển severity=critical thành warning, test cần ghi nhận thay đổi routing policy một cách chủ động.

### 8.2. Assert nhãn chính xác, không quên labels từ input

~~~yaml
- eval_time: 4m
  alertname: ExporterDown
  exp_alerts:
    - exp_labels:
        job: checkout
        instance: checkout-a:9100
        severity: critical
        owner: platform
      exp_annotations:
        summary: "Exporter checkout-a:9100 is down"
~~~

Đừng chỉ ghi severity rồi mong test sẽ tự bỏ qua job/instance; unit test assertion về một firing alert là **bộ nhãn/annotations kỳ vọng**, không phải một tìm kiếm substring.

### 8.3. external_labels và external_url phục vụ templates

~~~yaml
tests:
  - name: label-context
    interval: 1m
    external_labels:
      cluster: staging
    external_url: "https://prometheus.example.test"
    input_series:
      - series: 'up{job="checkout",instance="checkout-a:9100"}'
        values: '0x6'
~~~

Nếu rule annotation viết:

~~~yaml
annotations:
  summary: 'Exporter {{ $labels.instance }} in {{ $externalLabels.cluster }} down'
  link: '{{ $externalURL }}/graph'
~~~

thì test cần assert output **staging** và URL tương ứng. **external_labels** không được mặc định cộng như labels của input metric trong mọi expression; ở đây nó cung cấp context cho **alert template**.

### 8.4. Ví dụ assert expanded template

~~~yaml
alert_rule_test:
  - eval_time: 4m
    alertname: ExporterDown
    exp_alerts:
      - exp_labels:
          job: checkout
          instance: checkout-a:9100
          severity: critical
          owner: platform
        exp_annotations:
          summary: "Exporter checkout-a:9100 in staging down"
          link: "https://prometheus.example.test/graph"
~~~

Ví dụ này giả định rule có **for:3m**, input up=0 từ t0m và alert firing trước t4m. Nếu rule chạy với một external_url khác, test sẽ cố ý FAIL, hữu ích khi template link contract cần ổn định.

### 8.5. Tránh nhầm external label với label routing

Một Prometheus cấu hình external_labels có thể dùng chúng khi giao tiếp với các hệ thống ngoài như Alertmanager/remote write, nhưng **unit test exp_labels** dựa trên output alert rule theo semantics test, không phải tập labels hoàn chỉnh sau mọi bước Alertmanager relabel/route. Đừng tự thêm cluster vào exp_labels chỉ vì external_labels tồn tại, trừ khi rule thực sự gắn cluster trong labels của firing alert.

### 8.6. Template thay đổi mà expression không đổi vẫn cần test

~~~text
Before summary: Exporter checkout-a:9100 is down
After summary:  Checkout checkout-a:9100 unavailable
~~~

Nếu nội dung ảnh hưởng vận hành (ví dụ runbook URL, cluster name, owner), unit test nên báo thay đổi. Chỉ check expr result sẽ bỏ lọt lỗi khiến người trực nhận thông tin thiếu hoặc nhầm cluster.

### 8.7. Nhiều target cùng firing

Nếu input gồm hai series up==0 với instance A và B, một alert rule có thể tạo **hai alert instances**. **exp_alerts** phải liệt kê cả hai, mỗi alert có bộ exp_labels và exp_annotations riêng. Một test chỉ assert A và bỏ B sẽ không còn thể hiện đúng output kỳ vọng.

### 8.8. Không kiểm thử routing Alertmanager bằng promtool rule test

Unit test cho alert rule chứng minh **alert object** được tạo đúng; nó không kết nối Alertmanager và không kiểm tra receiver matching, grouping, inhibition, silences hoặc delivery tới Slack/email/on-call. Những lớp đó cần kiểm thử độc lập có quyền, không được ghi PASS chỉ từ alert_rule_test.

## 9. Missing samples, staleness, absence và kết quả rỗng

### 9.1. Bốn trạng thái không giống nhau

| Input hoặc kết quả | Nghĩa | Tác động rule |
|---|---|---|
| Giá trị **0** | Có một sample mang số 0 | up==0 là true; rate có thể dùng trong Counter |
| Ký hiệu **_** | Không chèn sample ở thời điểm đó | Instant selector có thể vẫn thấy sample cũ trong lookback |
| Ký hiệu **stale** | Series được đánh dấu không còn hiện diện | Instant selector sau marker thường không nhìn thấy sample cũ |
| **Empty vector** | PromQL không trả phần tử nào | Không giống vector có sample giá trị 0 |

Thiếu samples không tự động làm alert nào đó bằng 0. Một rule **up == 0** chỉ true với **up sample có giá trị 0**, trong khi **absent(up)** có thể true khi không còn series.

### 9.2. Test phân biệt missing với stale

~~~yaml
rule_files:
  - rules.yml

evaluation_interval: 1m

tests:
  - name: missing-does-not-equal-stale
    interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="a"}'
        values: '1 _x2 stale _x3'

    promql_expr_test:
      - expr: 'up{job="checkout",instance="a"}'
        eval_time: 2m
        exp_samples:
          - labels: 'up{job="checkout",instance="a"}'
            value: 1

      - expr: 'absent(up{job="checkout",instance="a"})'
        eval_time: 3m
        exp_samples:
          - labels: '{job="checkout",instance="a"}'
            value: 1
~~~

Ở **t2m**, sample gần nhất từ 0m vẫn nằm trong lookback mặc định khi chưa có stale marker, nên instant selector có thể trả 1. Ở **t3m**, marker stale xuất hiện; absent() có thể trả 1 cho labelset có matchers đã nêu.

**Lưu ý:** đây là ví dụ cho PromQL lookback mặc định được sử dụng bởi unit-test engine. Nếu phiên bản/tham số lookback khác, phải xác minh behavior thực và cập nhật test.

### 9.3. Một alert vắng target cần expression riêng

~~~yaml
- alert: CheckoutNoTargets
  expr: absent(up{job="checkout"})
  for: 2m
  labels:
    severity: critical
  annotations:
    summary: "No checkout up series found"
~~~

Tạo input:

~~~yaml
input_series:
  - series: 'up{job="checkout",instance="a"}'
    values: '1 1 stale _x5'
~~~

Nếu không có series up khác trong job, **absent** bắt đầu true ở t2m; với eval mỗi 1m, alert bắt đầu firing ở **t4m**. Nếu thay stale thành một missing sample đơn lẻ và sample trước vẫn nằm trong lookback, expression có thể chưa true.

### 9.4. absense toàn job khác absence của một target

~~~promql
absent(up{job="checkout"})
~~~

trả result khi **tất cả** up series cho checkout vắng mặt. Nếu còn instance B sống, một instance A biến mất sẽ **không** kích hoạt alert toàn job.

Đối với targets động trong Kubernetes, inventory mong đợi cần đến từ Deployment/StatefulSet/ServiceMonitor/target allocation hoặc nguồn quản lý ổn định; unit test trực tiếp trên up không kiểm tra được nguồn này trừ khi bạn tạo thêm series inventory.

### 9.5. Kiểm thử expected target count

Một rule đơn giản dùng số target kỳ vọng tĩnh:

~~~yaml
- alert: CheckoutTargetCountLow
  expr: (count(up{job="checkout"}) or vector(0)) < 2
  for: 2m
~~~

Input hai series, sau đó một series stale:

~~~yaml
input_series:
  - series: 'up{job="checkout",instance="a"}'
    values: '1x7'
  - series: 'up{job="checkout",instance="b"}'
    values: '1 1 stale _x5'
~~~

Từ t2m chỉ còn A, count=1 <2; alert có thể bắt đầu firing ở t4m. Cách này phù hợp **lab/static inventory**; không dùng expected=2 bất biến cho một workload tự autoscale.

### 9.6. exp_samples: [] là một assertion thực

~~~yaml
promql_expr_test:
  - expr: 'http_requests_total{job="unknown"}'
    eval_time: 3m
    exp_samples: []
~~~

Đây là kiểm tra rằng query trả **không có bất kỳ sample nào**. Nó khác:

~~~yaml
promql_expr_test:
  - expr: 'vector(0)'
    eval_time: 3m
    exp_samples:
      - labels: '{}'
        value: 0
~~~

Trong alerting, **empty vector** có thể làm condition không có active alert instance, trong khi vector(0) có thể bị so sánh theo operator/bool modifiers khác nhau. Không tự thay empty bằng zero khi đọc kết quả.

### 9.7. Khi một test PASS nhưng business metric thiếu

Một unit test với:

~~~yaml
input_series:
  - series: 'http_requests_total{job="checkout"}'
    values: '0+10x5'
~~~

chỉ chứng minh rule sẽ xử lý metric **nếu metric này được cung cấp**. Nó không chứng minh exporter thật có metric, label job được target relabel đúng hoặc remote backend có dữ liệu. Viết integration test cho required metric presence và scrape metrics nếu contract quan trọng.

### 9.8. Stale marker khác Counter reset

~~~yaml
values: '100 200 stale _ 5 15'
~~~

Đây là series bị đánh dấu stale rồi xuất hiện lại, không giống một Counter giảm 200→5 trong một chuỗi liên tục. PromQL rate/resets và alerting behavior có thể khác đáng kể. Nên có test riêng cho **reset tại cùng series** và **series biến mất/tái xuất hiện**.

### 9.9. Kiểm tra metric bị đổi label

Nếu input có **job="checkout-v2"** nhưng rule vẫn lọc **job="checkout"**, PromQL có thể trả empty. Unit test nên mô phỏng rename có chủ đích và khẳng định rule cần cập nhật; ngược lại, không tự sửa expected để cho tất cả PASS mà không review tác động dashboard/alerts.

## 10. Negative tests và ma trận các tình huống quan trọng

### 10.1. Happy path chưa đủ

Nếu một alert chỉ được kiểm thử khi expression chắc chắn true rất lâu, các lỗi sau có thể lọt:

- Firing **sớm hơn for**.
- Không resolve sau recovery.
- Firing khi có dữ liệu **NaN/missing/stale** không nên firing.
- Bị duplicate khi hai rules cùng alertname.
- Nhầm nhãn service/namespace/instance.
- Alert mất khi recording rule trễ một evaluation tick.
- Rate che Counter reset trong tổng nhiều replicas.
- Tác động của Alertmanager routing do severity label thay đổi.

Mỗi loại lỗi cần fixture tối thiểu có expected rõ ràng.

### 10.2. Ma trận kiểm thử một alert up==0

| Case | Input up | Mốc cần test | Expected |
|---|---|---|---|
| Healthy | 1 liên tục | Sau nhiều phút | Không firing |
| First fail | 1→0 | Ngay tick đầu 0 | Không firing nếu for>0 |
| Before boundary | 1→0 liên tục | Ngay trước đủ for | Không firing |
| At boundary | 0 liên tục | Đủ for và có evaluation | Firing |
| Recovered | 0→1 | Tick rule nhìn thấy 1 | Hết firing, trừ keep_firing_for |
| Flapping | 0→1→0 | Sau lần trở về 0 | Pending duration tính lại |
| Missing sample | 1→_→1 | Khoảng gap | Không tự coi là 0 |
| Stale | 1→stale | Sau stale | up==0 không tự firing |
| No series | Không có up data | Bất cứ thời điểm nào | up==0 empty; absent có thể true |
| Multiple instances | A=0, B=1 | Đủ for cho A | Chỉ alert cho A |
| Label rename | job thay | Eval filter cũ | Empty; cần review contract |

### 10.3. Kiểm thử hai instances khác trạng thái

~~~yaml
tests:
  - name: only-one-instance-fails
    interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="a"}'
        values: '0x6'
      - series: 'up{job="checkout",instance="b"}'
        values: '1x6'
    alert_rule_test:
      - eval_time: 3m
        alertname: CheckoutTargetDown
        exp_alerts:
          - exp_labels:
              job: checkout
              instance: a
              severity: warning
            exp_annotations:
              summary: "Exporter a cannot be scraped"
~~~

Giả sử dùng **rules.yml** ở mục 5 với for=3m và rule group interval=1m. Ở t3m, A có đủ 3 phút true tính từ t0m, B không firing. Khi input B cũng down, expected phải bổ sung alert B; không chỉ check số alert bằng 1 một cách mù quáng.

### 10.4. Test flapping và for reset

~~~yaml
input_series:
  - series: 'up{job="checkout",instance="a"}'
    values: '1 0 0 1 0 0 0 0 1'
~~~

Với for=3m và eval mỗi 1m:

- t1m đầu tiên down → pending.
- t3m up=1 → lần down trước **không đủ for**, pending reset.
- t4m down trở lại → pending mới.
- t7m vẫn down → đạt 3m, firing.
- t8m up=1 → resolve (nếu không keep_firing_for).

Nếu một test bỏ mốc t3m, lỗi không reset pending khi recovery có thể bị bỏ qua.

### 10.5. Test so sánh > và >= ở boundary

~~~promql
error_ratio > 0.05
~~~

khác:

~~~promql
error_ratio >= 0.05
~~~

Với fixture error_ratio=0.05 chính xác, phép **>** là false còn **>=** là true. Nên assert **dưới**, **bằng**, **trên** threshold cho alert quan trọng. Đây là regression dễ xảy ra khi sửa expression trong review.

### 10.6. Empty vectors phải có test riêng

Rule:

~~~promql
sum(rate(http_requests_total{job="checkout"}[5m])) > 100
~~~

không có Counter samples có thể cho **empty result**, khác việc Counter có số request rate=0. Nếu muốn "no traffic" alert, bạn phải xác định liệu một service chưa có traffic nhưng có healthy exporter được xử lý như zero, hay phải có metric presence riêng.

### 10.7. Không kiểm thử bằng dữ liệu trái thực tế một cách vô thức

Ví dụ Histogram classic _bucket{le="0.5"}=50 nhưng _bucket{le="+Inf"}=20 là dataset không nhất quán; một rule histogram_quantile có thể sửa monotonicity hoặc đưa warning, làm test khó diễn giải. Nếu muốn kiểm tra malformed input, hãy đặt tên đó là **negative test** và ghi rõ expected error/behavior, không dùng làm happy path.

### 10.8. Nhãn ảnh hưởng vector matching

Hai series:

~~~text
request_errors_total{job="checkout",namespace="prod"}
request_total{job="checkout"}
~~~

không tự match trong một phép chia PromQL thông thường. Khi test alert error rate, hãy đưa **cả labels và mẫu numerator/denominator** tương thích hoặc xác định vector matching bằng **on(...)**, **ignoring(...)**. Không tạo input thiếu nhãn rồi âm thầm đổi expected thành rỗng mà không giải thích.

### 10.9. Test recording rules chịu HA duplicate

Nếu hai Prometheus replicas scrape cùng exporter nhưng remote backend query không deduplicate, aggregate request rate có thể bị double-count. Unit test rule input có thể mô phỏng hai series có labels replica khác nhau và kiểm tra aggregation; tuy nhiên test không thay backend HA dedup verification hay remote_write integration test.

### 10.10. Fuzzy compare không phải một ngưỡng dung sai tùy ý

~~~yaml
fuzzy_compare: true
~~~

Tài liệu Prometheus mô tả nó bỏ qua sai khác rất nhỏ ở **bit cuối mantissa**. Nó **không** có nghĩa chấp nhận sai lệch 1%, sai labels, thiếu series, khác alert state hoặc lỗi PromQL extrapolation rõ rệt. Mặc định để false, chỉ bật khi có lý do floating-point đã được chứng minh.

## 11. CI/CD cho unit testing rule files

### 11.1. Chạy local theo thứ tự

Trong checkout repo có rules và tests thật:

~~~bash
promtool --version
promtool check rules rules/alerts.yml rules/recording.yml
promtool test rules tests/checkout_test.yml
~~~

Lệnh thứ nhất giúp biết version; thứ hai check syntax; thứ ba chạy assertions. **Không** đổi thứ tự rồi chỉ dựa vào lint PASS để báo unit test PASS.

### 11.2. Thực thi trong shell CI

Một job CI đã cài Prometheus/promtool phiên bản được duyệt có thể chạy:

~~~bash
set -euo pipefail

promtool --version
promtool check rules ./rules/alerts.yml ./rules/recording.yml
promtool test rules ./tests/checkout_test.yml
promtool test rules ./tests/recording_test.yml
~~~

Đây là shell script ví dụ, không tạo thêm file trong bài này. Với Windows runner hoặc shell khác, cú pháp shell phải được điều chỉnh. CI nên fail khi promtool trả exit code khác 0 và không được tiếp tục deploy rules.

### 11.3. Xuất JUnit XML

Promtool hiện có cờ **--junit** ở lệnh cha test để lưu kết quả dạng JUnit XML:

~~~bash
promtool test --junit=promtool-results.xml rules tests/checkout_test.yml
~~~

File XML là **artifact của một CI run** khi lệnh được thực thi thật, không được tạo chỉ vì ví dụ xuất hiện trong tài liệu. Cách dùng cờ có thể thay theo phiên bản, luôn đối chiếu **promtool test --help** của binary được pin.

### 11.4. Chạy subset test groups

~~~bash
promtool test rules --run='checkout-.*' tests/checkout_test.yml
~~~

Theo tài liệu promtool hiện hành, cờ **--run** lọc nhóm test có **name** khớp biểu thức chính quy. Dùng khi debug local; CI chính nên chạy **toàn bộ** tests để không bỏ sót regression.

### 11.5. Chế độ debug và diff

~~~bash
promtool test rules --debug tests/checkout_test.yml
~~~

~~~bash
promtool test rules --diff tests/checkout_test.yml
~~~

**--diff** đang được ghi chú **experimental** trong tài liệu Prometheus, có thể thay đổi. Những cờ này giúp giải thích expected/actual, không sửa test data tự động.

### 11.6. Không lạm dụng ignore-unknown-fields

~~~bash
promtool test rules --ignore-unknown-fields tests/checkout_test.yml
~~~

Cờ cho phép bỏ qua một số trường YAML không biết, thường dùng khi có metadata ngoài schema. Nhưng trong CI production, nó có thể che **typo** trong key của fixture hoặc config được ghép tự động. Chỉ dùng khi có contract mở rộng được mô tả rõ và vẫn có bước schema validation nghiêm ngặt.

### 11.7. Pin Prometheus/promtool version

- Dùng binary đã version pin hoặc container image dùng tag/digest có thể truy xuất.
- Không chỉ dựa vào tag **latest** trong CI.
- Chạy tests bằng phiên bản tương ứng với Prometheus deployment nếu rules dùng native histogram, subquery hay experimental functions.
- Ghi **promtool --version** vào CI log.
- Khi nâng Prometheus, chạy test suite ở **cả version cũ và mới** nếu tổ chức cần xác nhận compatibility trước rollout.

Một PASS ở phiên bản A không tuyệt đối bảo đảm ở phiên bản B nếu parser/function/feature-gate semantics thay đổi.

### 11.8. Test results là gate trước reload/deploy

~~~mermaid
flowchart TD
  PR["Pull request sửa rules"] --> Syntax["promtool check rules"]
  Syntax -->|PASS| Unit["promtool test rules"]
  Unit -->|PASS| Review["Review labels/alert policy"]
  Review -->|Approved| Deploy["Stage/deploy + reload"]
  Deploy --> Integrate["Scrape/Alerts/API end-to-end checks"]
  Syntax -->|FAIL| Stop["Block merge"]
  Unit -->|FAIL| Stop
~~~

Đừng deploy chỉ vì YAML parsable: unit tests bắt lỗi semantic; staging/integration tests bắt lỗi discovery/ingest/routing mà unit test không thể thấy.

### 11.9. Bảo trì fixtures theo rule semantics

Khi production rule thật sự đổi ngưỡng/labels:

1. Ghi yêu cầu thay đổi và tác động tới on-call policy.
2. Tạo/đổi test chứng minh hành vi mới.
3. Đánh giá vì sao expected cũ FAIL.
4. Chỉ cập nhật expected sau khi reviewers hiểu behavior mới.
5. Không xóa cả test group chỉ để PR xanh.
6. Chạy đầy đủ CI và stage verification.

Test suite không có giá trị nếu luôn được sửa để khớp output hiện tại mà không có một tiêu chuẩn kỳ vọng độc lập.

### 11.10. Kết hợp test loại rule và test end-to-end

| Checkpoint | Công cụ | Ngăn chặn |
|---|---|---|
| YAML syntax / PromQL parse | promtool check rules | Rule không load |
| Recording output | promtool test rules | Sai giá trị/labels |
| Alert for/labels/annotations | promtool test rules | Firing sai thời điểm/routing metadata |
| Scrape/relabel metrics | Prometheus stage + Targets API | Missing inputs thật |
| Rule evaluation metrics | Prometheus self-metrics | Evaluation failures/slow rules |
| Alertmanager routing | Staging canary/integration | Wrong receiver/inhibition/silence |
| Notification delivery | Authorized end-to-end alert test | Mất thông báo dù rule firing |

Một chương trình test đáng tin cần đủ các lớp, nhưng không chạy test canary tùy tiện làm phiền on-call nếu chưa có quyền và lịch kiểm tra phù hợp.

## 12. Lab: thiết kế test cases và đối chiếu theo timeline

### 12.1. Điều kiện lab

Tất cả dữ liệu ở mục này **là ví dụ mô phỏng**. Có thể làm phép tính tay mà không chạy phần mềm. Nếu có một môi trường học tập được cấp quyền, người học tự tạo **rules.yml** và **test.yml** của riêng họ theo ví dụ mục 5, sau đó dùng promtool được pin phiên bản. Trong tác vụ biên soạn bài này, **không tạo các file lab hoặc chạy test trên repository thật**.

### 12.2. Inventory giả định

~~~text
Rule group: checkout-alerts
Evaluation interval: 1m
Alert: CheckoutTargetDown
Expr: up{job="checkout"} == 0
for: 3m
severity: warning

Expected target identity:
  job=checkout
  instance=checkout-a:9100

Timeline:
  at 0m: up=1
  at 1m: up=0
  at 2m: up=0
  at 3m: up=0
  at 4m: up=0
  at 5m: up=0
  at 6m: up=1
~~~

Nhắc lại: **alert_rule_test chỉ assert tập firing**, không assert toàn bộ trạng thái pending một cách trực tiếp.

### 12.3. Bài 1 — giá trị mở rộng N+1

**Đề:** values='5+3x4' là gì?

**Đáp án:** **5 8 11 14 17** (năm samples). x4 nghĩa bốn bước tăng sau sample đầu, không phải bốn samples.

### 12.4. Bài 2 — chuỗi giữ nguyên

**Đề:** values='0x4' mở rộng ra bao nhiêu mẫu zero?

**Đáp án:** Năm samples **0 0 0 0 0**. Với interval 1m và bắt đầu t0, chúng ở t0..t4.

### 12.5. Bài 3 — diễn giải chuỗi outage

**Đề:** values='1 0x4 1x4' tạo up nào?

**Đáp án:** Một mẫu 1 ở t0; năm mẫu 0 ở t1..t5; năm mẫu 1 ở t6..t10.

### 12.6. Bài 4 — thời điểm pending bắt đầu

**Đề:** Rule up==0, for=3m, eval mỗi 1m, up lần đầu thành 0 ở t1m. Pending bắt đầu khi nào?

**Đáp án:** Ở **t1m**, thời điểm rule đánh giá lần đầu thấy expression true. Ở t1m chưa phải firing.

### 12.7. Bài 5 — trước boundary

**Đề:** Tại eval_time=3m, rule với dữ liệu bài 4 có firing không?

**Đáp án:** **Không**; mới liên tục true được hai phút tính từ t1m. Test cần:

~~~yaml
- eval_time: 3m
  alertname: CheckoutTargetDown
  exp_alerts: []
~~~

### 12.8. Bài 6 — đúng boundary

**Đề:** Tại eval_time=4m có firing không?

**Đáp án:** **Có**, vì condition liên tục true từ t1m tới t4m, đủ ba phút qua các evaluation ticks.

~~~yaml
- eval_time: 4m
  alertname: CheckoutTargetDown
  exp_alerts:
    - exp_labels:
        job: checkout
        instance: checkout-a:9100
        severity: warning
      exp_annotations:
        summary: "Exporter checkout-a:9100 cannot be scraped"
~~~

Output này giả định rule annotation giống mục 5.

### 12.9. Bài 7 — recovery

**Đề:** Khi up=1 ở t6m, test alert kỳ vọng gì nếu không có keep_firing_for?

**Đáp án:** **exp_alerts: []**. Một alert không còn expression true thì không tiếp tục firing trong unit test mặc định.

### 12.10. Bài 8 — flapping

**Đề:** values='1 0 0 1 0 0 0 0 1', for=3m; firing ở phút nào?

**Đáp án:** Lần down đầu t1m bị cắt bởi up=1 tại t3m, nên không firing. Lần down thứ hai bắt đầu t4m; đến **t7m** đủ ba phút và firing. t8m trở lại healthy thì resolve.

### 12.11. Bài 9 — mất mẫu không phải down

**Đề:** values='1 _ 1' với rule up==0 có alert down chỉ vì dấu _ không?

**Đáp án:** Không. _ không thêm sample có giá trị 0. Instant query có thể vẫn dùng sample 1 trước đó trong lookback, tùy window.

### 12.12. Bài 10 — marker stale

**Đề:** values='1 1 stale _ _', kiểm tra up==0 và absent(up) tại t3m sẽ khác ra sao?

**Đáp án:** up==0 có thể empty vì series đã stale; absent(up) có thể trả một phần tử 1. Không viết alert down chỉ dựa trên up==0 rồi cho rằng phát hiện mọi target missing.

### 12.13. Bài 11 — empty và zero

**Đề:** Với query không match series, exp_samples nên ghi một mẫu value=0 hay []?

**Đáp án:** **[]** khi kỳ vọng **empty vector**. Chỉ ghi value=0 nếu expression thực trả một sample có giá trị 0.

### 12.14. Bài 12 — recording value tại t3m

**Đề:** Hai Counter rates có instant totals ở t3m lần lượt 360 và 180, rule sum by(job) cho kết quả nào?

**Đáp án:** **540**, nhãn output **job="checkout"**, không còn instance. Kiểm tra exp_samples đầy đủ.

### 12.15. Bài 13 — recording value tại t6m

**Đề:** Một Counter tăng 120/min và một Counter tăng 60/min, đều bắt đầu 0 ở t0. Tổng Counter tại t6m là bao nhiêu?

**Đáp án:** 720+360=**1080**. Nếu recording expr trở thành sum by(job,instance), expected phải FAIL do output labels thay đổi.

### 12.16. Bài 14 — rate per second

**Đề:** Từ hai Counter của bài 13, steady-state rates là bao nhiêu?

**Đáp án:** A=2/s, B=1/s, tổng=**3/s** khi window/biên đủ mẫu. Cẩn thận window **(0m,5m]** ở eval_time=5m; cần đủ samples t1..t5.

### 12.17. Bài 15 — Counter reset

**Đề:** values='100 150 200 10 40 70' là Counter có reset ở đâu?

**Đáp án:** Giảm 200→10 giữa samples thứ ba và thứ tư. rate/increase có logic điều chỉnh reset; không lấy 70−100 rồi chia thời gian. Nên có test rate-before-sum để không trộn reset các replicas.

### 12.18. Bài 16 — biên trái range vector

**Đề:** Có samples tại t0 và t5, query rate(metric[5m]) ở eval_time=5m có đủ hai samples không?

**Đáp án:** Không chắc; range (0m,5m] loại t0 nên chỉ còn sample t5, rate có thể trả empty. Phải thêm samples trung gian hoặc chọn window/eval_time rõ.

### 12.19. Bài 17 — group_eval_order

**Đề:** Alert ở group high-traffic dùng recording metric của group base-rate tại cùng T. Nên đặt thứ tự nào?

**Đáp án:**

~~~yaml
group_eval_order:
  - base-rate
  - high-traffic
~~~

Nếu group chưa được evaluate trước, alert có thể nhìn thấy output cũ hoặc thiếu dữ liệu ở lần đầu.

### 12.20. Bài 18 — external labels trong template

**Đề:** Test group external_labels.cluster=staging, annotation chứa templating cluster. Expected annotation phải là gì?

**Đáp án:** Nội dung được expand với **staging**. Nếu rule cũng ghi instance và URL, exp_annotations phải có nguyên giá trị cụ thể. Không nhất thiết tự thêm cluster vào exp_labels nếu rule không gắn nó.

### 12.21. Bài 19 — nhiều alert cùng tên

**Đề:** Hai rules khác nhau cùng alertname ExporterDown và cả hai firing tại T. Test case chỉ liệt kê một alert được không?

**Đáp án:** Không. **exp_alerts** của alertname đó phải chứa **hợp đầy đủ các firing alerts** thuộc tên đó ở thời điểm T.

### 12.22. Bài 20 — so threshold biên

**Đề:** Rule error_ratio>0.05 ở T với input error_ratio=0.05. Có firing ngay không?

**Đáp án:** Không; phép so sánh **>** không bao gồm bằng. Với **>=** sẽ match và có thể pending/firing tùy for.

### 12.23. Bài 21 — time() mặc định

**Đề:** Không có start_timestamp, time() tại eval_time=5m trả gì?

**Đáp án:** **300** giây kể từ Unix epoch, không phải wall-clock hiện tại. Dùng start_timestamp RFC3339 nếu cần test calendar semantics.

### 12.24. Bài 22 — thời gian tuyệt đối

**Đề:** start_timestamp=2026-01-01T00:00:00Z, eval_time=5m tương ứng timestamp nào?

**Đáp án:** 2026-01-01T00:05:00Z, Unix seconds **1767225900**.

### 12.25. Bài 23 — interval input khác interval evaluate

**Đề:** input interval=30s, rule evaluation_interval=1m. Một mẫu ở t90s có ảnh hưởng kết quả evaluate ở t60s không?

**Đáp án:** Không, đó là future sample. Mẫu ở t90s có thể ảnh hưởng lần evaluate tiếp theo t120s.

### 12.26. Bài 24 — fuzzy_compare

**Đề:** Expected 100 nhưng actual 99, có nên bật fuzzy_compare để PASS?

**Đáp án:** Không. Tùy chọn chỉ bỏ qua khác biệt float rất nhỏ ở bit cuối mantissa; sai 1 là lỗi logic/dữ liệu cần sửa.

### 12.27. Bài 25 — syntax-pass vs behavior-pass

**Đề:** promtool check rules trả exit 0, có nghĩa alert sẽ firing sau đúng 3 phút không?

**Đáp án:** Không. Cần chạy **promtool test rules** với input_series/alert_rule_test hoặc integration test.

### 12.28. Bài 26 — negative test trong CI

**Đề:** Sau sửa rule, test cho nhãn severity FAIL. Có nên xóa exp_labels.severity để build xanh?

**Đáp án:** Không tự động. Phải quyết định severity mới có được phê duyệt về chính sách on-call không; sau đó mới sửa assertion phù hợp.

### 12.29. Bài 27 — giới hạn unit tests

**Đề:** promtool test rules PASS có chứng minh Kubernetes SD đang đưa đúng target labels vào Prometheus không?

**Đáp án:** Không. Test inject chuỗi giả định trực tiếp; discovery/scrape/relabel thuộc integration test khác.

### 12.30. Bài 28 — alert delivery

**Đề:** Alert rule unit test firing đúng. Đã chứng minh Alertmanager gửi notification thành công chưa?

**Đáp án:** Chưa. Routing/inhibition/silences/notification delivery phải được kiểm tra end-to-end theo quyền và môi trường an toàn.

### 12.31. Bài 29 — native histogram fixture

**Đề:** Một input sample dạng **{{schema:... buckets:[...]}}** có thể được xử lý như classic _bucket{le=...} float series không?

**Đáp án:** Không. Đây là notation native histogram; query functions/aggregation khác, và version compatibility phải được kiểm tra.

### 12.32. Bài 30 — kết luận kiểm thử

**Đề:** Điều gì chứng minh một rule test thực sự bảo vệ sản phẩm?

**Đáp án:** Test có input được kiểm soát, eval_time rõ, expected labels/values/annotations/empty behavior đúng, PASS được xác minh trên promtool version thực, có các edge cases quan trọng và được chạy tự động trước deployment.

### 12.33. Mẫu biên bản lab

~~~text
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
LESSON: Kiểm thử rules bằng input_series và eval_time

Promtool version:
Rule file name / group:
Test file name / test group:
Evaluation interval:
Input series interval:
start_timestamp:
Expanded sample timeline:
Alert / recording expression:
for / keep_firing_for:
Assertions before/at/after threshold:
Expected labels and annotations:
Expected PromQL output:
Observed promtool result (nếu đã chạy):
Missing/stale/reset cases:
Any difference and diagnosis:
PASS / FAIL / NOT RUN:
Owner, review and follow-up:
~~~

Nếu không có môi trường chạy test thật, đánh dấu **NOT RUN**, không bịa exit 0 hoặc nói đã chạy promtool. Bài tính tay giúp xây fixture; PASS kỹ thuật phải do test runner xác minh.

## 13. Runbook: vì sao promtool test rules FAIL?

### 13.1. Phân loại lỗi trước khi sửa expected

| Triệu chứng | Khả năng | Kiểm tra |
|---|---|---|
| Lỗi đọc test file | Sai YAML indentation/field names/path | Schema và rule_files |
| Lỗi mở rules.yml | Đường dẫn tương đối/working directory sai | Chạy từ thư mục test đã xác định |
| Lỗi parse PromQL | Unsupported function, dấu ngoặc hoặc matcher sai | promtool check rules, version |
| Unknown field | Viết sai tên key; test schema khác version | Không vội bật ignore-unknown-fields |
| Expected 1 firing, actual 0 | Chưa đủ for, sai eval_time hoặc rule expr false | Timeline và rule evaluation tick |
| Expected 0, actual 1 | Rule firing quá sớm, thay ngưỡng, pending bắt đầu sớm | Dữ liệu đầu vào + for |
| Expected value khác actual | Sai sample expansion, range window, extrapolation | Mở rộng a+bxN thành bảng thời gian |
| Expected labels khác actual | sum by, template/label bổ sung, recording metric name | Full labelset |
| Alert summary sai | Template $labels/$externalLabels/external_url | exp_annotations |
| Rate empty dù Counter có dữ liệu | Thiếu hai samples trong range, stale, biên trái | eval_time, range selector |
| Query tồn tại nhưng test expected empty | Lookback nhặt sample cũ từ dấu _ | Dùng stale marker khi muốn end series |
| Kết quả khác theo phiên bản | Native histogram, PromQL feature flags, defaults | Pin promtool/server version |
| Test order flaky | Dependent groups không có group_eval_order | Khai báo thứ tự đúng |
| CI PASS nhưng production fail | Test không bao phủ discovery/scrape/Alertmanager | Integration/end-to-end tests |

### 13.2. Bước 1 — ghi phiên bản và đúng cặp file

~~~bash
promtool --version
promtool check rules rules.yml
promtool test rules test.yml
~~~

Đọc **error output** theo loại: syntax, test YAML, rule expression, expected-vs-actual. Không sửa expected trước khi biết vì sao actual khác.

### 13.3. Bước 2 — xem error ở chính test group

Một file có nhiều tests cần tên riêng:

~~~yaml
tests:
  - name: checkout-for-boundary
  - name: checkout-recovery
  - name: checkout-missing-samples
~~~

Khi debug local:

~~~bash
promtool test rules --run='checkout-for-boundary' --debug test.yml
~~~

**--run** lọc theo tên/regex; khi đã sửa, bắt buộc chạy lại **toàn bộ test suite**, không chỉ subset.

### 13.4. Bước 3 — mở rộng values bằng tay

Khi báo expected firing ở 3m mà actual không firing, hãy lập bảng:

~~~text
values: '1 0x4 1x4'
index:   0 1 2 3 4 5 6 7 8 9 10
value:   1 0 0 0 0 0 1 1 1 1  1
~~~

Nếu condition true từ **t1m** và for=3m, mốc firing là t4m, không phải t3m. Đây là cách sửa lỗi off-by-one thường gặp.

### 13.5. Bước 4 — kiểm tra eval_time có vượt input không

Nếu test chỉ tạo samples đến t5m nhưng assertion hỏi t20m, PromQL có thể trả empty do staleness/lookback, trừ khi rule ghi series khác. Tạo đủ input timeline hoặc rút gọn eval_time theo chủ đích; không mặc định sample cuối tồn tại mãi.

### 13.6. Bước 5 — check thời gian của range selectors

~~~promql
rate(http_requests_total[5m])
~~~

Tại eval_time=5m, selector lấy khoảng (0m,5m]. Nếu chỉ có t0 và t5, t0 không nằm trong range. Nếu expected 2/s và actual empty, sửa fixture thêm samples trong range thay vì sửa PromQL đúng thành biểu thức trả một số sai.

### 13.7. Bước 6 — phân biệt missing và stale

Nếu test dùng dấu **_** để mô phỏng target mất hẳn, instant query có thể vẫn thấy sample trước. Muốn mô phỏng staleness, dùng **stale** tại mốc đúng; muốn mô phỏng mất một scrape nhưng series vẫn hiện diện, dùng **_**. Các hai tình huống cần test riêng.

### 13.8. Bước 7 — xem labels chính xác

PromQL:

~~~promql
sum by (job) (http_requests_total)
~~~

thường tạo vector với label **job** nhưng không còn instance hay tên metric gốc. Recording rule đặt **tên metric mới** và có thể gắn nhãn khác. Trong **promql_expr_test**, labels expected phải khớp output của expression được đánh giá, không phải labels của raw input.

### 13.9. Bước 8 — kiểm tra annotation template

Nếu expected summary còn nguyên chuỗi placeholder thay vì giá trị đã expand, test sẽ fail. Khi rule có:

~~~yaml
summary: 'Exporter {{ $labels.instance }} down'
~~~

thì exp_annotations.summary phải là ví dụ **Exporter checkout-a:9100 down**. Nếu template dùng external labels, test group phải khai báo external_labels tương ứng.

### 13.10. Bước 9 — cảnh giác với repeated alertnames

Nếu nhiều rules trong rule_files cùng tên **ExporterDown**, test case theo alertname nhận union của firing alerts. Một actual alert "thừa" có thể đến từ rule thứ hai, không nhất thiết do rule chính bắn hai lần. Kiểm tra names/labels và tái cấu trúc alert naming nếu trùng tên không có lý do.

### 13.11. Bước 10 — review float precision

Nếu actual 0.30000000000000004 và expected 0.3, có thể là sai khác floating point rất nhỏ. **fuzzy_compare:true** có thể thích hợp nếu chỉ khác bit cuối mantissa, nhưng không dùng nó để bỏ qua actual=0.27 hoặc việc thiếu series.

Trước khi bật fuzzy_compare, xác nhận tất cả labels và số series đã đúng; ghi lý do trong test review.

### 13.12. Bước 11 — khi nâng Prometheus/promtool

- Ghi cặp version trước/sau.
- Chạy toàn suite trên binary mới trong CI/stage.
- Đánh giá changes ở native histogram schemas/PromQL feature gates/label-name handling.
- Kiểm tra test schema options, CLI flags.
- Nếu semantics đổi, cập nhật expected có lý do và review.
- Tránh copy giá trị expected từ output mới chỉ để build xanh.

### 13.13. Bước 12 — báo cáo kết quả có thể tái hiện

~~~text
ISSUE:
  Promtool version:
  Rule file(s):
  Test file and group:
  Failure class: syntax / timing / labels / float / input / version
  Input_series expansion:
  evaluation_interval / interval / start_timestamp:
  eval_time:
  Expected labels/value/alerts:
  Actual labels/value/alerts:
  Root cause:
  Rule fix or test-data fix:
  Regression case added:
  Full suite status (PASS/FAIL/NOT RUN):
~~~

Nếu chưa chạy promtool thật trên fixture, không ghi **PASS**; đối với một Markdown lesson biên soạn ví dụ, thuật ngữ phù hợp là **đã xây dựng fixture minh họa, chưa chạy test runner**.

## 14. Hệ thống hóa: từ một quy tắc đến một test suite đáng tin

### 14.1. Cách nhóm test theo hành vi

| Nhóm | Dữ liệu tối thiểu | Assertions nên có |
|---|---|---|
| Alert threshold | Dưới/bằng/trên ngưỡng | Không firing/firing đúng |
| for duration | False→True liên tục | Trước/đúng boundary |
| Recovery | True→False | Firing resolves hoặc keep_firing_for |
| Flapping | True→False→True | Pending duration reset |
| Missing vs stale | _ và stale | Empty vs old value vs absent |
| Recording sum | 2 replicas | Giá trị + labels đúng |
| Recording rate | Counter tăng đều | Rate tại cửa sổ đủ samples |
| Counter reset | Một replica giảm | rate-before-sum semantics |
| Vector matching | Labels khác nhau | Expected matches/drop |
| Alert templates | instance, cluster, URL | Full exp_annotations |
| Multiple alerts | A down, B healthy; rồi cả hai | Đúng tập exp_alerts |
| Group dependency | Base record→derived alert | Đúng group_eval_order |
| Time/calendar | start_timestamp RFC3339 | time/day-of-week đúng |
| Histogram | Classic/native sample data | Hàm/labels/sample types đúng |
| Label collision | Hai series trùng sau aggregation | Test phân biệt outputs |
| CI/version | Same fixture on pinned binary | Reproducible PASS |

### 14.2. Đặt tên test có ý nghĩa

Thay vì:

~~~yaml
tests:
  - name: test1
~~~

nên chọn:

~~~yaml
tests:
  - name: checkout-target-down-fires-at-4m
  - name: checkout-target-down-recovers-at-6m
  - name: checkout-missing-sample-is-not-zero
  - name: checkout-rate-recording-keeps-job-only
~~~

Tên rõ giúp triage CI khi hàng trăm tests cùng chạy.

### 14.3. Tách test dữ liệu khỏi biểu thức cần kiểm tra

Không viết một expected expression dựa trên chính output của rule rồi xem đó là oracle đáng tin, ví dụ tự query rule và chép result vào expected mà không tính lại. Với số đơn giản, có thể giải thích bằng tay tại timeline, sau đó mới dùng promtool xác minh.

### 14.4. Regression bảo vệ hợp đồng alert routing

Một alert output khác ở **severity/team/owner/cluster** có thể khiến Alertmanager gửi nhầm người dù expr math đúng. Test labels/annotations cần được xem là một API contract của on-call pipeline.

### 14.5. Regression bảo vệ contract của recording metric

Recording rule đổi tên, đổi aggregation labels hoặc từ histogram classic sang native là thay đổi dễ ảnh hưởng dashboards và downstream rules. Unit tests phải assert **metric name/labels/sample type** phù hợp; migration cần test hai kiểu biểu diễn và thời điểm cutover.

### 14.6. Chi phí và độ ổn định của test suite

- Dùng mở rộng ký hiệu thay cho hàng nghìn numbers nhập tay.
- Giữ mỗi test group một behavior chính.
- Test edge cases quan trọng thay vì mọi tổ hợp vô nghĩa.
- Tránh external data/network để giữ deterministic.
- Tối ưu fixtures lớn bằng những series tối thiểu.
- Không biến một số liệu floating-point không chắc chắn thành expected "cứng" khi chưa hiểu extrapolation.
- Chạy cả fast unit tests và slower integration checks trên CI phù hợp.

### 14.7. Bảo mật khi tạo test data

Không sao chép secret labels/tokens, thật của users, hostnames nhạy cảm hoặc production notification URLs vào test fixtures public. Dùng **synthetic labels**, test domains và dummy values. Nếu ghi lại payload từ staging, loại bỏ identifiers/PII theo policy trước khi đưa vào repo.

### 14.8. Nghiệm thu không chỉ là exit code 0

Một bộ test chất lượng cần bảo đảm:

1. **Rule files thực sự được tham chiếu** bởi tests.
2. Fixtures phản ánh **contract instrumentation** chứ không chỉ labels tưởng tượng.
3. Có assertions cho **thời điểm biên** và trạng thái recovery.
4. Có cả **alert_rule_test** và **promql_expr_test** khi rule phụ thuộc recording metrics.
5. Thực hiện được trong CI trên version pin và fail khi regression thật.
6. Có integration checks cho scrape, rule evaluation và Alertmanager routing bên ngoài unit test.
7. Có người review thay đổi expected theo product/on-call policy.

Không sửa code hay data bằng cách vô hiệu hóa test khi nó phát hiện một mismatch có ý nghĩa nghiệp vụ.

## 15. Checklist nghiệm thu và tài liệu tham khảo

### 15.1. Checklist trước khi viết fixture

- [ ] Đã xác định rule là **recording** hay **alerting**?
- [ ] Đã ghi rõ rule name, group name, expression, for/keep_firing_for và labels/annotations?
- [ ] Có **rule_files** thực tế để test runner load?
- [ ] Có các **đầu vào đặc trưng**, không chỉ một happy path?
- [ ] Metrics/labels trong input_series có phản ánh instrumentation contract?
- [ ] Có kiểm tra đơn vị của duration, Counter và expected aggregation dimensions?
- [ ] Nếu dùng rate/increase/resets, có đủ samples trong range?
- [ ] Có quyết định stable labels, external labels và ảnh hưởng tới Alertmanager routing?

### 15.2. Checklist cấu hình unit test

- [ ] Test file có đúng schema **rule_files, evaluation_interval, tests**?
- [ ] Mỗi test group có tên diễn đạt hành vi?
- [ ] **interval** và **evaluation_interval** được đặt có chủ đích?
- [ ] Nếu dùng calendar/time() functions, **start_timestamp** được khai báo rõ?
- [ ] Đã chuyển thử a+bxN, axN thành bảng để tránh N+1 off-by-one?
- [ ] Đã phân biệt ký hiệu **_** với **stale**, và với sample giá trị 0?
- [ ] Đã hiểu eval_time là offset từ start_timestamp?
- [ ] Nếu nhiều rule groups phụ thuộc nhau, group_eval_order có đủ group names?
- [ ] Nếu native histograms hoặc experimental PromQL, đã pin tool version/features?
- [ ] fuzzy_compare chỉ bật vì khác biệt floating point cực nhỏ được xác minh?

### 15.3. Checklist alert_rule_test

- [ ] Có case **condition false** thì không firing?
- [ ] Có case **đúng tick đầu true** nhưng chưa đủ for?
- [ ] Có case **ngay trước boundary** thì chưa firing?
- [ ] Có case **đủ for** và kết quả firing đúng?
- [ ] Có case **recovery** hoặc **keep_firing_for** nếu được sử dụng?
- [ ] Có case **flapping** và kiểm tra pending timer reset?
- [ ] exp_alerts liệt kê **toàn bộ firing alerts** cho cùng alertname?
- [ ] exp_labels gồm input labels và rule-added labels, không tự thêm alertname?
- [ ] exp_annotations là **giá trị template đã expand**, không còn placeholder?
- [ ] Đã mô phỏng multiple instances, một instance healthy và một down?
- [ ] Có kiểm thử severity/team/owner vì chúng ảnh hưởng routing?
- [ ] Không nhầm exp_alerts: [] với "alert không pending" hoặc "target khỏe"?

### 15.4. Checklist promql_expr_test và recording rules

- [ ] Có query **output recording metric**, không chỉ expression đầu vào?
- [ ] Có expected **giá trị và labelsets** cụ thể?
- [ ] Có test sự khác biệt giữa empty vector và sample value=0?
- [ ] Nếu sum by/without, expected labels phản ánh dimensions còn lại?
- [ ] Nếu rate/Counter reset, đã thử reset tại một replica?
- [ ] Có kiểm tra **rate before sum** với nhiều instances?
- [ ] Có test exact threshold > vs >= và điều kiện không đạt?
- [ ] Không mặc định metric name được giữ sau mọi aggregation/function?
- [ ] Có test group dependency khi rule B dùng output rule A?
- [ ] Có test missing data và staleness/re-appear nếu rule phụ thuộc presence?
- [ ] Có so behavior trước/sau classic/native histogram migration khi cần?

### 15.5. Checklist CI và vận hành

- [ ] CI log ghi **promtool --version**?
- [ ] Rule syntax được kiểm tra trước khi test hành vi?
- [ ] Tất cả test files/groups chạy khi merge/deploy, không chỉ subset --run?
- [ ] Một failed assertion làm CI fail và chặn deploy?
- [ ] Có JUnit/debug output hỗ trợ triage mà không lộ secrets?
- [ ] Không dùng ignore-unknown-fields để che YAML typo?
- [ ] Binary version tương thích với Prometheus production?
- [ ] Có chạy tests trên phiên bản mới trước khi nâng Prometheus?
- [ ] Có integration tests cho discovery/scrape/Alertmanager ngoài unit tests?
- [ ] Có chính sách review khi đổi alert severity/threshold/labels?
- [ ] Không tự sửa expected chỉ để build xanh mà không giải thích thay đổi?

### 15.6. Bảng ghi nhớ test format

| Test field | Hình thức | Cần nhớ |
|---|---|---|
| rule_files | List filenames/globs | Tệp rules thực được load |
| evaluation_interval | Duration | Mặc định 1m |
| fuzzy_compare | Boolean | Mặc định false |
| group_eval_order | List group names | Chỉ bảo đảm thứ tự groups trong list |
| tests[].name | String | Đặt tên có ý nghĩa |
| tests[].start_timestamp | Unix seconds/RFC3339 | Default Unix epoch 0 |
| tests[].interval | Duration | Khoảng giữa samples trong values |
| tests[].input_series | List series + values | Data giả định, không scrape |
| values | 1+2x3, 0x4, _, stale | Coi chừng N+1 |
| tests[].external_labels | Map | Ngữ cảnh cho alert templates |
| tests[].external_url | URL | Ngữ cảnh cho alert templates |
| alert_rule_test[].eval_time | Duration | Offset từ start_timestamp |
| alert_rule_test[].alertname | String | Alert name cần assert |
| alert_rule_test[].exp_alerts | List hoặc [] | **Chỉ firing alerts** |
| exp_labels/exp_annotations | Map | Full expected output |
| promql_expr_test[].expr | PromQL | Expression cần query |
| promql_expr_test[].exp_samples | List labels+value hoặc [] | Phân biệt empty với 0 |

### 15.7. Ma trận quyết định cuối

| Mục tiêu | Phương pháp | Không thay thế được |
|---|---|---|
| Phát hiện YAML sai | promtool check rules | Behavior at time T |
| Alert firing đúng sau for | alert_rule_test ở nhiều eval_time | Alertmanager delivery |
| Kiểm thử output recording | promql_expr_test với expected label/value | Network scrape |
| Khẳng định target biến mất | stale/absent fixture | Target discovery thật |
| Kiểm tra Counter reset | Counter input giảm + rate assertion | Production TSDB anomalies |
| Kiểm tra time boundary | explicit interval, eval_time | Wall-clock integration |
| Test external templates | external_labels/external_url và exp_annotations | Alertmanager routing |
| Test phụ thuộc rule groups | group_eval_order | Production scheduling lag |
| Test native histogram rules | Histogram notation + compatible promtool | Backend export protocols |
| Chặn regression trước deploy | CI chạy toàn test suite | Staging integration |

### 15.8. Template nghiệm thu

~~~text
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
TOPIC: Viết kiểm thử quy tắc bằng chuỗi đầu vào và thời điểm đánh giá xác định

RULE:
  Rule file(s):
  Group name / interval:
  Rule name and expression:
  Alert for / keep_firing_for:
  Recording name / expected labels:

TEST:
  Test file / test group:
  Promtool version:
  Start timestamp:
  Input series interval:
  Evaluation interval:
  Expanded values timeline:
  Expected firing at boundary times:
  Expected recording values/labels:
  Negative tests: missing/stale/reset/recovery:
  External labels/templates:
  Group_eval_order:
  Floating point comparison policy:

VALIDATION:
  promtool check rules result:
  promtool test rules result:
  CI job/commit:
  Version parity with server:
  Limitations not covered by unit test:
  Integration follow-up:
  PASS / FAIL / NOT RUN:
~~~

Không đánh dấu **PASS** khi mới đọc bài hay thiết kế fixtures bằng tay; PASS kỹ thuật phải đến từ **một lần chạy thật** bằng đúng promtool version với các file test/rules thực tồn tại.

### 15.9. Tài liệu Prometheus chính thức

1. [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): schema, examples, a+bxN, missing/stale, native histograms, start_timestamp, alert_rule_test và promql_expr_test.
2. [Prometheus — promtool command-line](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): check rules, test rules, --run, --debug, --diff, JUnit và công cụ debug.
3. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): record/expr/labels, group intervals và rule_files.
4. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert/expr/for/keep_firing_for/labels/annotations.
5. [Prometheus — PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range selector, staleness, instant/range samples và evaluation time.
6. [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, resets, absent, time và histogram functions.
7. [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): comparison semantics, vector matching, sum by/without và label behavior.
8. [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/): mẫu PromQL để thiết kế test.
9. [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/): chọn ngưỡng, severity và phân biệt alert failure với service issue.
10. [Prometheus — Metric naming](https://prometheus.io/docs/practices/naming/): recording metric names và label dimensions.
11. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic/native histogram và query semantics.
12. [Prometheus — Native histogram specification](https://prometheus.io/docs/specs/native_histograms/): schemas, Counter behavior và compatibility.
13. [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): PromQL experimental features.
14. [Prometheus — Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): global/rule_files/evaluation_interval.
15. [Prometheus — Rule unit testing source](https://github.com/prometheus/prometheus/blob/main/docs/configuration/unit_testing_rules.md): unit-test format và chuỗi mẫu.
16. [Prometheus — Alertmanager overview](https://prometheus.io/docs/alerting/latest/overview/): routing, dedup, silences; nằm ngoài phạm vi promtool rule unit test.

### 15.10. Khi nào chuyển sang kiểm thử tích hợp?

Sau unit tests, trên staging có quyền, nên kiểm tra:

1. Prometheus load đúng **rule_files**.
2. Service discovery/relabel đưa đúng labels vào targets.
3. Exporters expose metric names/units/labels như fixtures đã giả định.
4. Recording-rule output có giá trị và cadence đúng.
5. Alert chuyển pending/firing/resolved theo dữ liệu kiểm soát.
6. Alertmanager routing/inhibition/silences không làm mất notification cần thiết.
7. Query Grafana trên datasource đúng và người trực nhận được canary alert theo quy trình được phê duyệt.

Không làm thử nghiệm này bằng cách tắt exporter hoặc tạo outage trên production khi chưa có quyền/chế độ bảo vệ.

**Lưu ý phiên bản:** Ví dụ được soạn theo **tài liệu Prometheus hiện hành**. Một số fields/PromQL features, đặc biệt native histograms, experimental functions, CLI flags và alert state, có thể khác giữa các phiên bản. Khi triển khai, đối chiếu **promtool --version**, phiên bản Prometheus server và tài liệu đúng version; chỉ kết luận test PASS sau khi đã chạy công cụ thực tế.

**Kết luận:** Kiểm thử rule có tính xác định phải làm rõ **input_series → timestamps → eval_time → PromQL/recording/alert evaluation → expected labels, values, annotations hoặc tập rỗng**. Những lỗi như alert firing quá sớm, Counter reset bị gộp sai, query thiếu sample hay target stale sẽ không bị phát hiện chỉ bằng YAML syntax checker. Với **promtool test rules**, các tình huống đó được giữ thành test suite nhanh, có thể tái lập và chạy trước mỗi lần cập nhật rules. Unit test bảo vệ logic; integration test và giám sát độc lập vẫn cần để chứng minh scrape, ingest và alert delivery hoạt động trong vận hành thật.
