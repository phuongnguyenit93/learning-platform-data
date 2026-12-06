# Kiểm tra quy tắc bằng promtool và xác minh kết quả trên dữ liệu mẫu

Một recording rule có thể **đúng cú pháp YAML và PromQL nhưng sai về số liệu**. Ví dụ, quy tắc tính HTTP 5xx ratio từ Counter được định nghĩa hợp lệ, Prometheus tải file thành công, nhưng kết quả của một dịch vụ không có series HTTP 5xx lại biến mất khỏi dashboard. Một trường hợp khác: quy tắc dùng `sum` trước `rate`, làm reset của từng instance bị che khuất; hoặc rule gộp nhầm `production` với `staging` vì bỏ nhãn `environment`.

Để tránh đưa các lỗi đó vào vận hành, cần hai tầng kiểm thử:

1. **Kiểm tra cấu trúc và cú pháp:** `promtool check rules` phát hiện file rule không hợp lệ mà không cần khởi động Prometheus.
2. **Kiểm tra hành vi bằng dữ liệu có đáp án:** `promtool test rules` chạy rules trên **các time series giả lập** và so sánh kết quả thực với **giá trị, nhãn và thời điểm kỳ vọng**.

Sau hai tầng kiểm thử offline, vẫn cần **xác minh khi Prometheus thật nạp và đánh giá rule**, đối chiếu kết quả của metric được ghi mới với biểu thức gốc, theo dõi lỗi/độ trễ/chi phí rule evaluation. Cả ba bước bổ sung cho nhau; không bước nào thay thế hoàn toàn bước còn lại.

Bài thuộc chương **Quy tắc ghi** của module `OBSERVABILITY_METRICS_PROMETHEUS`, gắn với việc vận hành Prometheus từ thu thập metrics dạng chuỗi thời gian, scrape, service discovery, relabeling, PromQL đến recording/alerting rules, TSDB, Grafana và quản lý cardinality.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `promtool check rules`, `promtool check config` và `promtool test rules` về đầu vào và loại lỗi có thể phát hiện.
2. Viết file recording rules `groups → name → interval → rules → record/expr` đúng cấu trúc.
3. Tạo file unit test với `rule_files`, `evaluation_interval`, `tests`, `input_series`, `interval`, `promql_expr_test` và `exp_samples`.
4. Đọc cú pháp dữ liệu giả `0+60x8`, `1x4`, `_` và `stale`, dự đoán số points và timestamp.
5. Kiểm chứng chính xác **rate, tổng hợp qua labels, tỷ lệ lỗi và zero-fallback có điều kiện** trên dữ liệu có kết quả tính tay.
6. Kiểm thử trường hợp biên: chưa đủ mẫu cho `rate`, không có 5xx, traffic bằng 0, thiếu một instance, Counter reset hoặc stale.
7. Phát hiện lỗi sai nhãn, nhầm đơn vị, quên `rate` trước `sum`, nhầm empty vector với giá trị 0.
8. Thiết kế quy trình CI và triển khai an toàn; sau reload kiểm tra `/api/v1/rules`, query kết quả thực và các metrics tự giám sát rule engine.
9. Hiểu giới hạn của unit test: dữ liệu giả lập không tự kiểm tra toàn bộ scrape/discovery/remote write/retention trong production.

## 2. Ba lớp xác minh một recording rule

| Lớp | Công cụ | Đảm bảo được | Không đảm bảo |
|---|---|---|---|
| **Static validation** | `promtool check rules rules.yml` | YAML, cấu trúc rule và cú pháp PromQL hợp lệ theo phiên bản promtool | Query đúng ý nghĩa nghiệp vụ, nguồn có dữ liệu, nhãn không trùng |
| **Behavioral unit test** | `promtool test rules tests.yml` | Rule cho ra **labels và values kỳ vọng** trên input series đã định nghĩa | Dữ liệu thật đã instrument đúng, target scrape ổn, nhãn ngoài test không thay |
| **Runtime/integration validation** | Prometheus `/api/v1/rules`, `/api/v1/query`, metrics rule engine | Rules đã tải và đánh giá, series được ghi vào TSDB, hiệu năng trong môi trường thật | Không thay thế kiểm thử trường hợp biên mà môi trường thật chưa xảy ra |

**Phương châm:** “`check` PASS” chứng tỏ Prometheus có thể **hiểu** rules file; “`test` PASS” chứng tỏ PromQL có hành vi **đúng trên bộ dữ liệu đã kiểm thử**; “runtime PASS” chứng tỏ môi trường đã **nạp/chạy được** rule. Để an tâm vận hành cần cả ba, cộng với review định nghĩa metric và SLO.

```mermaid
flowchart TD
    A["Chỉnh sửa recording rules"] --> B["promtool check rules"]
    B -->|Không đạt| FIX["Sửa YAML / PromQL / labels"]
    FIX --> B
    B -->|Đạt| C["promtool test rules với fixtures"]
    C -->|Không đạt| FIX2["Xem expected vs actual<br/>sửa rule hoặc test"]
    FIX2 --> C
    C -->|Đạt| D["Review thay đổi và triển khai"]
    D --> E["Reload Prometheus có kiểm soát"]
    E --> F["/api/v1/rules và series trong TSDB"]
    F --> G["Đối chiếu query gốc<br/>+ rule evaluation health"]
```

## 3. Chuẩn bị môi trường và phiên bản promtool

`promtool` được phân phối cùng Prometheus. Để tránh việc parser và evaluator của test khác môi trường triển khai, nên dùng **promtool cùng phiên bản Prometheus Server đích**, đặc biệt khi biểu thức sử dụng native histograms, feature flags hoặc các hàm PromQL mới.

```bash
promtool --version
promtool check rules --help
promtool test rules --help
```

Nếu chạy trong container có Prometheus/promtool, cần mount các file rules và fixtures vào môi trường đó; **không mặc định** mọi image runtime chứa shell hoặc có cùng đường dẫn. Trên Windows, gọi binary `promtool.exe`; các ví dụ dùng shell Unix chỉ để minh họa thao tác.

### 3.1. Ba file khác chức năng

Một cấu trúc lab điển hình:

```text
prometheus-lab/
├── prometheus.yml        # Cấu hình Server, có rule_files trỏ đến rules.yml
├── rules.yml             # Các recording/alerting rules được Prometheus chạy
└── rules.test.yml        # Input giả lập và các expected outputs cho promtool
```

**Đây là các tên file mô phỏng trong bài học.** Bài chỉ hướng dẫn cách tạo và kiểm tra chúng trong lab hoặc repository của bạn; chúng không phải các tệp đang được tạo bên cạnh tài liệu này.

| File | Được đưa cho lệnh nào? | Có nạp vào Prometheus Server? |
|---|---|---|
| `prometheus.yml` | `promtool check config prometheus.yml` | **Có**, làm cấu hình chính |
| `rules.yml` | `promtool check rules rules.yml` | **Có** nếu được liệt kê trong `rule_files` của Server |
| `rules.test.yml` | `promtool test rules rules.test.yml` | **Không**; đây là fixture/unit test |

Đừng đặt `tests`/`input_series` trong `rules.yml` rồi mong Prometheus nạp: file recording rules có schema khác file unit test. Ngược lại, `promtool test rules` nhận **tên file test**, từ đó tự tìm những rules files được liệt kê trong `rule_files` của test.

## 4. Bộ ví dụ chính: ba recording rules về HTTP traffic

Để có một ví dụ tự chứa có thể tính tay, ta giả định metric Counter:

```text
http_requests_total{job="api",instance="a",code="200"}
http_requests_total{job="api",instance="a",code="500"}
http_requests_total{job="api",instance="b",code="200"}
```

Mỗi series đếm số requests thuộc một instance và HTTP status. Nhãn thật có thể tên là `status`, `status_code`, `uri` hoặc `outcome` tùy framework; **các ví dụ dùng `code` thống nhất từ đầu đến cuối**. Bộ dữ liệu demo không đòi hỏi exporter có thật.

Mục tiêu của ba rules:

1. `job:http_requests:rate5m` — tổng request/s của `job="api"`.
2. `job:http_5xx:rate5m` — HTTP 5xx/s của job.
3. `job:http_5xx:ratio5m` — tỷ lệ 5xx nếu tổng request/s dương. Nếu **không có series 5xx nhưng có mẫu số hợp lệ**, giả định ứng dụng chỉ xuất Counter 5xx khi từng có lỗi và cho phép **fallback tử số thành 0**.

### 4.1. Nội dung hoàn chỉnh của `rules.yml`

```yaml
groups:
  - name: api-rates
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: job:http_5xx:rate5m
        expr: |
          sum by (job) (
            rate(
              http_requests_total{
                job="api",
                code=~"5.."
              }[5m]
            )
          )

      - record: job:http_5xx:ratio5m
        expr: |
          (
            (
              job:http_5xx:rate5m
              or on (job)
              (0 * job:http_requests:rate5m)
            )
            /
            on (job)
            job:http_requests:rate5m
          )
          and on (job)
          (job:http_requests:rate5m > 0)
```

**Ý nghĩa từng bước:**

- `rate(counter[5m])` tính tốc độ tăng của **từng Counter series trước**, có xử lý reset của từng instance/status.
- `sum by(job)` cộng các rates theo job, bỏ `instance` và `code`; kết quả có đơn vị requests/s.
- `code=~"5.."` chọn HTTP 5xx có giá trị 3 ký tự bắt đầu bằng 5 (ví dụ 500, 502, 503). Hãy sửa nếu exporter công bố mã khác dạng chuỗi ba ký tự.
- `or on(job)(0 * requests_rate)` tạo **zero có nhãn job của denominator** khi series 5xx hoàn toàn vắng, nhưng **không** tạo job từ hư không nếu cả denominator cũng vắng.
- `and on(job)(requests_rate > 0)` loại kết quả tỷ lệ khi không có request (mẫu số bằng 0); không coi `0/0` là 0%.
- Ba rules nằm **cùng một group**, được đánh giá **tuần tự theo thứ tự xuất hiện**, tại cùng evaluation timestamp. Rule thứ ba có thể sử dụng kết quả của hai rules trước **trong cùng chu kỳ đánh giá group**.

**Quan trọng về hợp đồng instrumentation:** fallback 0 trong bài chỉ hợp lý khi việc **vắng series 5xx** đồng nghĩa không có lỗi *và* denominator phản ánh đầy đủ requests. Nếu metric 5xx có thể bị mất vì scrape, metric relabeling hoặc instrumentation hỏng, zero-fallback có thể che lỗi quan sát. Trong production, hãy có cảnh báo `up`/target inventory riêng.

### 4.2. File `prometheus.yml` tham chiếu rule

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

rule_files:
  - rules.yml

scrape_configs:
  - job_name: api
    static_configs:
      - targets:
          - api-a:8080
          - api-b:8080
```

Đây chỉ là ví dụ cấu hình cho lab; trong môi trường thực tế, cần thay targets, path, authentication, TLS và discovery. Nếu `http_requests_total` không có `job="api"` đúng như rule, `promtool check rules` **vẫn có thể PASS**, nhưng kết quả runtime rỗng. Vì vậy validation tĩnh không thay thế việc kiểm tra nhãn/targets.

## 5. Kiểm tra cấu trúc bằng `promtool check rules`

Ở thư mục chứa `rules.yml`, chạy:

```bash
promtool check rules rules.yml
```

Nếu rule file hợp lệ, lệnh trả **exit code 0** và thông báo thành công (ví dụ có bao nhiêu rules được nhận diện); chi tiết output tùy phiên bản. Đây là cách phát hiện sớm:

- YAML sai indentation hoặc sai cấu trúc `groups/rules`.
- Thiếu `record`/`expr`, tên rule không hợp lệ, field không được hỗ trợ.
- Cú pháp PromQL sai như thiếu ngoặc hoặc range selector không hợp lệ.
- Một số cấu hình/lint về duplicate rules tùy phiên bản và flags.

Với phiên bản promtool hỗ trợ các flags tương ứng:

```bash
promtool check rules --lint=all --lint-fatal rules.yml
```

`--lint-fatal` có thể khiến lint warning làm job CI thất bại. Kiểm tra `promtool check rules --help` của phiên bản dùng trong pipeline; đừng giả định mọi cờ mới đã có trên tất cả bản Prometheus cũ.

### 5.1. Khi có nhiều rule files

```bash
promtool check rules rules-api.yml rules-platform.yml
```

`promtool check rules` kiểm tra **các rule files được chỉ định**, không có nghĩa đã đọc toàn bộ `prometheus.yml` và cấu hình scrape. Để kiểm tra **cấu hình Prometheus cùng tham chiếu rule files**, chạy:

```bash
promtool check config prometheus.yml
```

Lệnh `check config` có thể kiểm tra các rule files mà config tham chiếu và các phần cấu hình khác. Dẫu vậy, nó không kết nối exporter để xác nhận `http_requests_total` thực sự tồn tại hay có labels phù hợp. Không bỏ bước `test rules` và kiểm tra runtime.

### 5.2. Một sửa lỗi cú pháp không đảm bảo đúng toán học

Ví dụ file sau vẫn có thể hợp lệ về cú pháp:

```yaml
groups:
  - name: wrong-business-logic
    rules:
      - record: job:http_5xx:ratio5m
        expr: |
          avg by (job) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
```

Nhưng nó trả **trung bình error requests/s giữa các series**, không phải **tỷ lệ lỗi trên tổng requests**. Checker không thể suy ý định kinh doanh từ tên `ratio5m`; chỉ **test có expected answers** mới phát hiện được kiểu sai này.

## 6. Mô hình của `promtool test rules`

Một file unit test thường gồm:

```yaml
rule_files:
  - rules.yml

evaluation_interval: 1m

tests:
  - name: mot-truong-hop-kiem-thu
    interval: 1m
    input_series:
      - series: 'metric{label="value"}'
        values: '1+1x6'
    promql_expr_test:
      - expr: metric
        eval_time: 5m
        exp_samples:
          - labels: 'metric{label="value"}'
            value: 6
```

Đây là **khung cú pháp** để dễ quan sát trường dữ liệu; ví dụ tiếp theo mới kiểm thử ba rules HTTP của mục 4.

| Field | Thuộc đâu? | Ý nghĩa |
|---|---|---|
| `rule_files` | Gốc test file | Danh sách các **rules file** cần load, thường được giải quyết tương đối theo thư mục test file |
| `evaluation_interval` | Gốc test file | Nhịp rule evaluation trong phép thử, mặc định thường 1 phút |
| `tests[]` | Gốc test file | Các test groups/scenarios độc lập, mỗi nhóm có fixtures riêng |
| `name` | Mỗi test group | Tên kịch bản để định vị kết quả, không phải tên rule group |
| `interval` | Test group | Khoảng cách giữa các **input samples** được giả lập |
| `input_series[]` | Test group | Từng chuỗi đầu vào với nhãn và các sample values |
| `promql_expr_test[]` | Test group | Các biểu thức PromQL cần kiểm tra tại thời điểm xác định |
| `expr` | Mỗi biểu thức test | Có thể là **tên metric recording rule được tạo**, hoặc biểu thức PromQL khác |
| `eval_time` | Mỗi biểu thức test | Thời gian tính từ mốc khởi đầu của scenario, ví dụ `6m` |
| `exp_samples[]` | Mỗi biểu thức test | **Toàn bộ danh sách** samples kỳ vọng gồm nhãn và giá trị |

`promql_expr_test` không chỉ dành cho recording rules: bạn có thể kiểm thử cả biểu thức raw như `sum(rate(...))` để đối chiếu. Tuy nhiên khi mục tiêu là rule output, hãy đặt `expr` bằng **tên metric đã `record`**, nhờ vậy bạn kiểm chứng cả tên/nhãn và kết quả được rule tạo.

## 7. Cú pháp giá trị mẫu `values:`

Promtool có ngôn ngữ ngắn gọn để định nghĩa dữ liệu theo các bước thời gian:

| Giá trị | Dãy được mở rộng | Ý nghĩa |
|---|---|---|
| `'0 10 20 30'` | 0, 10, 20, 30 | Bốn sample values liên tiếp |
| `'0+60x5'` | 0, 60, 120, 180, 240, 300 | **6 samples**: một giá trị ban đầu và **5 bước cộng 60** |
| `'1x4'` | 1, 1, 1, 1, 1 | Viết tắt của `1+0x4` |
| `'100-10x3'` | 100, 90, 80, 70 | Ba bước trừ 10 |
| `'0+120x8'` | 0, 120, …, 960 | **9 samples**, rất tiện dựng Counter |
| `'1 _ _ stale'` | 1, không có, không có, stale | `_` là **sample bị thiếu**, `stale` là stale marker |
| `'1 _x3 stale'` | 1, ba khoảng thiếu, stale | Rút gọn dãy missing samples |

**Quan trọng:** `0+60x5` không phải 5 mẫu; nó có **6 mẫu** ở các thời điểm 0, 1, 2, 3, 4, 5 phút nếu `interval: 1m` và start=0. Nhầm số mẫu thường khiến bạn test `rate(...[5m])` ở thời điểm chưa đủ dữ liệu.

### 7.1. `interval` của input khác `evaluation_interval`

Với:

```yaml
evaluation_interval: 1m
tests:
  - interval: 30s
    input_series:
      - series: 'demo_counter{job="api"}'
        values: '0+30x10'
```

- Input samples xuất hiện ở 0s, 30s, 60s, ... 300s.
- Rules được đánh giá theo `evaluation_interval: 1m` (trừ khi nhóm rule định nghĩa `interval` riêng).
- `eval_time: 5m` là thời điểm **kiểm tra output** trong scenario, không phải “đợi thực 5 phút”.

Thử nghiệm chạy theo **thời gian mô phỏng**. Không cần chờ ngoài đời cho các mốc 5, 10 hay 60 phút; cần cung cấp đủ samples trong fixture.

### 7.2. `_` không bằng số 0; `stale` không là chuỗi rỗng

```yaml
- series: 'up{job="api",instance="a"}'
  values: '1 1 _ _ stale _'
```

- `0` là một sample **có mặt** với giá trị bằng zero.
- `_` đại diện một mốc input **không có sample**.
- `stale` đánh dấu mốc series không còn hiện hành.

Khi thử `rate` trên một Counter có gaps, không kết luận giá trị phải bằng 0 vì không có samples mới. Một cửa sổ có 0 hoặc 1 mẫu Counter không thể cho ra rate hữu ích; một khoảng có 2 mẫu vẫn cần xét extrapolation và sự kiện reset.

## 8. File unit test hoàn chỉnh: `rules.test.yml`

Dưới đây là **fixture tham chiếu** cho ba rules của `rules.yml` ở mục 4. Các series chỉ dùng `job`, `instance` và `code` nhằm tách rõ phép tổng hợp qua nhãn.

```yaml
rule_files:
  - rules.yml

evaluation_interval: 1m

tests:
  - name: co-loi-5xx
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",instance="a",code="200"}'
        values: '0+60x8'
      - series: 'http_requests_total{job="api",instance="a",code="500"}'
        values: '0+60x8'
      - series: 'http_requests_total{job="api",instance="b",code="200"}'
        values: '0+120x8'
    promql_expr_test:
      - expr: job:http_requests:rate5m
        eval_time: 6m
        exp_samples:
          - labels: 'job:http_requests:rate5m{job="api"}'
            value: 4
      - expr: job:http_5xx:rate5m
        eval_time: 6m
        exp_samples:
          - labels: 'job:http_5xx:rate5m{job="api"}'
            value: 1
      - expr: job:http_5xx:ratio5m
        eval_time: 6m
        exp_samples:
          - labels: 'job:http_5xx:ratio5m{job="api"}'
            value: 0.25

  - name: khong-co-series-5xx
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",instance="a",code="200"}'
        values: '0+120x8'
      - series: 'http_requests_total{job="api",instance="b",code="200"}'
        values: '0+60x8'
    promql_expr_test:
      - expr: job:http_requests:rate5m
        eval_time: 6m
        exp_samples:
          - labels: 'job:http_requests:rate5m{job="api"}'
            value: 3
      - expr: job:http_5xx:rate5m
        eval_time: 6m
        exp_samples: []
      - expr: job:http_5xx:ratio5m
        eval_time: 6m
        exp_samples:
          - labels: 'job:http_5xx:ratio5m{job="api"}'
            value: 0

  - name: khong-co-traffic
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",instance="a",code="200"}'
        values: '0+0x8'
    promql_expr_test:
      - expr: job:http_requests:rate5m
        eval_time: 6m
        exp_samples:
          - labels: 'job:http_requests:rate5m{job="api"}'
            value: 0
      - expr: job:http_5xx:ratio5m
        eval_time: 6m
        exp_samples: []
```

Sau khi tạo `rules.yml` và `rules.test.yml` **cùng một thư mục** trong lab, chạy:

```bash
promtool check rules rules.yml
promtool test rules rules.test.yml
```

**Kỳ vọng:** checker và test command hoàn thành thành công trên phiên bản Prometheus tương thích. Bài học này chỉ cung cấp nội dung để bạn tự chạy trong lab; ở bước soạn tài liệu không có lệnh promtool nào được thực thi thay người học.

### 8.1. Vì sao `value: 4` là đúng?

Input của kịch bản đầu tiên:

| Series | Tăng mỗi 1 phút | `rate(...[5m])` ổn định | Ghi chú |
|---|---:|---:|---|
| instance a, code 200 | +60 | 60/60 = **1 request/s** | Counter tăng đều |
| instance a, code 500 | +60 | 60/60 = **1 request/s** | Một nhánh 5xx |
| instance b, code 200 | +120 | 120/60 = **2 requests/s** | Counter tăng đều |
| **Tổng job api** | **+240/phút** | **4 requests/s** | Cộng rates từng series |

Tại `eval_time: 6m`, đã có các mẫu đầu vào qua nhiều phút. `rate` trên chuỗi tăng đều sẽ cho các giá trị ổn định ở trên; `sum by(job)` cho đúng **4**. Không lấy `240` rồi gọi đó là requests/s — 240 là **requests trên mỗi phút**, phải chia cho 60 giây.

### 8.2. Vì sao tỷ lệ bằng 0.25?

Trong cùng kịch bản:

\[
\text{5xx rate} = 1\ \text{request/s}
\]

\[
\text{total rate} = 1 + 1 + 2 = 4\ \text{requests/s}
\]

\[
\text{5xx ratio} = \frac{1}{4}=0.25=25\%
\]

Rule ghi tỷ lệ **0.25** (không nhân 100). Grafana có thể format tỷ lệ 0–1 thành **25%**; không được vừa nhân 100 trong rule rồi vừa format như fraction một lần nữa.

### 8.3. Vì sao kịch bản không có 5xx phải có hai kết quả khác nhau?

Kịch bản thứ hai cố ý **không cung cấp bất kỳ series `code="5xx"`**:

- `job:http_requests:rate5m` vẫn có dữ liệu, bằng **3 requests/s**.
- `job:http_5xx:rate5m` là **empty vector**, không phải một series bằng 0.
- Rule ratio dùng `or on(job)(0*requests_rate)` để tạo zero **theo đúng labelset của job có mẫu số**, kết quả ratio = **0**.

**Phải test cả hai:** nếu chỉ kiểm thử tỷ lệ 0 mà không kiểm thử empty vector ở rule lỗi, có thể không phát hiện rằng dữ liệu đầu vào đã bị thiết kế sai hoặc một rule tự bù zero quá sớm.

### 8.4. Vì sao kịch bản không có traffic không được ghi 0%?

Kịch bản thứ ba có một Counter được xuất với giá trị **không tăng**, nên request rate = **0**. Numerator không có series 5xx. Fallback tạo tử số 0; phép chia `0/0` tạo `NaN` trước khi điều kiện `requests_rate > 0` lọc kết quả. Rule ratio cuối cùng **không có phần tử nào**.

Điều này thể hiện chính sách “**không có traffic ⇒ tỷ lệ không xác định/N/A**”, thay vì báo 0% một cách đánh lừa. Nếu nghiệp vụ muốn báo một giá trị khác cho no-traffic, cần định nghĩa và test riêng, đồng thời duy trì cảnh báo mất scrape.

## 9. Cách đọc kết quả và debug khi test FAIL

`promtool test rules` so sánh tập samples **thực tế** với `exp_samples`. Nếu sai, output thường chỉ ra test, biểu thức và expected/actual. Hãy kiểm tra ba tầng:

1. **Tên metric:** `job:http_requests:rate5m` có đúng `record` không? Đừng nhầm tên từ file `prometheus.yml`.
2. **Nhãn:** output còn `instance`/`code` không? Bạn có vô tình dùng `sum without(code)` và giữ nhãn instance, khác với `sum by(job)` mong muốn?
3. **Giá trị và thời điểm:** liệu `rate` cần đủ hai samples, query có đúng window, Counter có reset, unit là requests/s hay requests/minute?

Ví dụ cố ý sửa test đầu tiên thành:

```yaml
- expr: job:http_requests:rate5m
  eval_time: 6m
  exp_samples:
    - labels: 'job:http_requests:rate5m{job="api"}'
      value: 5 # Sai có chủ ý; kết quả thực theo fixture là 4.
```

Khi test FAIL vì expected 5 nhưng actual 4, **đừng “chữa” bằng cách đổi rule thành `* 1.25`**. Trước hết tính tay, xác nhận dữ liệu mẫu, thứ tự `rate → sum`, loại labels và định nghĩa của request rate.

### 9.1. Nhãn là một phần của đáp án

Giả sử expected:

```text
job:http_requests:rate5m{job="api"} 4
```

Nhưng rule thực trả:

```text
job:http_requests:rate5m{job="api",instance="a"} 2
job:http_requests:rate5m{job="api",instance="b"} 2
```

Tổng bằng 4 nhưng **rule không đạt yêu cầu**: người dùng muốn một series **theo job**, chứ không phải hai series **theo instance**. Unit test cần so **đầy đủ labels và số series**, không chỉ một con số tổng cộng.

### 9.2. `exp_samples: []` có ý nghĩa gì?

```yaml
- expr: job:http_5xx:ratio5m
  eval_time: 6m
  exp_samples: []
```

Đây là assertion **không có mẫu nào trong kết quả tại mốc đánh giá**, khác với:

```yaml
- expr: job:http_5xx:ratio5m
  eval_time: 6m
  exp_samples:
    - labels: 'job:http_5xx:ratio5m{job="api"}'
      value: 0
```

Một alert/rule có thể thay đổi ý nghĩa nghiêm trọng khi nhà phát triển thay empty vector thành zero chỉ để “dashboard không bị lỗ”.

## 10. Thời điểm `eval_time` và cửa sổ `rate`

Mẫu `0+60x8` ở `interval: 1m` tạo samples:

```text
T (phút)   Counter (nhánh tăng 60/phút)
 0         0
 1         60
 2         120
 3         180
 4         240
 5         300
 6         360
 7         420
 8         480
```

`rate(counter[5m])` tại thời điểm `6m` xem các samples trong cửa sổ **(1m,6m]**: ranh giới trái mở, phải đóng. Với dãy tăng đều, `rate` vẫn là 1/s, bất kể số mẫu chính xác trong cửa sổ có thể khác cách đếm ngây thơ “6 mẫu”.

**Bẫy thường gặp:**

- `eval_time: 0m`: mới có một sample tại t=0, nên `rate(...[5m])` không có đủ hai samples để tính. Rule output có thể **empty**, dù Counter gốc tồn tại.
- `eval_time: 1m`: có thể đã đủ hai samples để tính tốc độ, nhưng behavior của extrapolation/lịch sử rất ngắn cần hiểu; test quan trọng nên chọn mốc sau khi có đủ dữ liệu.
- `eval_time: 6m`: có lịch sử đủ cho thử nghiệm có tốc độ ổn định; dễ so sánh kết quả tay.
- `eval_time` không nhất thiết là timestamp ngoài đời hiện tại; `promtool` dựng dữ liệu ở mốc mô phỏng của test.

### 10.1. Test với mốc khởi đầu tùy chỉnh

Theo tài liệu Prometheus mới, mỗi test group có thể sử dụng `start_timestamp` (Unix timestamp hoặc RFC3339). Ví dụ:

```yaml
tests:
  - name: test-with-start-timestamp
    start_timestamp: "2026-01-01T00:00:00Z"
    interval: 1m
    input_series:
      - series: 'demo_gauge{job="api"}'
        values: '1 2 3 4'
    promql_expr_test:
      - expr: demo_gauge
        eval_time: 2m
        exp_samples:
          - labels: 'demo_gauge{job="api"}'
            value: 3
```

Khi dùng `start_timestamp`, cả samples và `time()` được neo tại mốc mới; `eval_time` **vẫn là khoảng thời gian tương đối** từ mốc đó. Tính năng/field có thể chưa có ở bản promtool rất cũ; xem tài liệu theo phiên bản nếu test parser báo unknown field.

## 11. Kiểm thử Counter reset mà không viết sai thứ tự

Counter thường reset về 0 sau khi ứng dụng khởi động lại. Prometheus `rate` cố nhận biết reset **trên từng series**; nếu `sum` các Counter raw trước rồi `rate`, reset của một instance có thể bị che bởi Counter của instance khác.

**Mẫu đúng:**

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

**Mẫu dễ sai về nghiệp vụ (một trường hợp cú pháp có thể hợp lệ nhờ subquery):**

```promql
rate(
  (
    sum by (job) (http_requests_total{job="api"})
  )[5m:1m]
)
```

Có thể mở rộng fixture bằng dãy Counter giảm đột ngột:

```yaml
tests:
  - name: counter-reset
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",instance="a",code="200"}'
        values: '0 60 120 180 0 60 120 180 240'
      - series: 'http_requests_total{job="api",instance="b",code="200"}'
        values: '0+60x8'
    # Viết promql_expr_test và exp_samples sau khi tính rate
    # theo từng series, xét reset/extrapolation ở eval_time chọn.
```

**Cẩn thận về expected:** không mặc định bộ đếm reset về 0 tại một mốc scrape nghĩa là khoảng ngay trước reset có thêm đúng 60 requests; những requests ngay trước reset có thể **không quan sát được**. Vì `rate` sử dụng các samples đã lưu cùng quy tắc extrapolation, tính expected phải theo dữ liệu fixture và thuật toán, không ép kết quả thành throughput “mong muốn” theo nghiệp vụ nếu dữ liệu không nói vậy.

Nên bổ sung một bài test riêng cho:

- Counter giảm do reset ở một instance.
- Counter instance khác vẫn tăng.
- Một sample bị mất ở `_`.
- Từng nhãn `code` có thời điểm khởi tạo khác nhau.

Những trường hợp đó kiểm tra thứ tự `rate → sum` chặt chẽ hơn trường hợp tăng đều.

## 12. Dữ liệu vắng và stale: thử để không tạo “xanh giả”

Một rules file chạy đúng trên dữ liệu liên tục chưa chắc hoạt động đúng khi exporter biến mất. Promtool hỗ trợ mẫu missing và stale:

```yaml
tests:
  - name: target-stale
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",instance="a",code="200"}'
        values: '0 60 120 stale _ _ _ _ _ _ _'
    promql_expr_test:
      - expr: job:http_requests:rate5m
        eval_time: 10m
        exp_samples: []
      - expr: job:http_5xx:ratio5m
        eval_time: 10m
        exp_samples: []
```

Đến `10m`, không còn raw Counter samples trong cửa sổ 5 phút gần đó để `rate` tính, nên không có recording result. Trên production, mất samples cần đi cùng alert về `up` và target inventory.

**Không khẳng định “vừa gặp stale ⇒ mọi `rate[5m]` lập tức rỗng”**: range selector có thể vẫn thấy các samples trước stale còn thuộc cửa sổ; kết quả phụ thuộc thời điểm, số mẫu và cách xử lý staleness. Thử nghiệm ở `10m` cố ý chọn khoảng đủ xa để điều kiện trống rõ ràng.

### 12.1. Khi cả numerator và denominator vắng

Với phép `E or on(job) (0*R)`, fallback chỉ có thể tạo zero nếu `R` **có một series**. Nếu `R` cũng vắng, rule ratio cũng không có output. Không dùng:

```promql
# Có thể tạo một zero KHÔNG mang nhãn job.
job:http_5xx:ratio5m or vector(0)
```

để che missing data. `vector(0)` không tự tạo một series zero trên mỗi job/instance đã biến mất; nó có thể làm dashboard xuất một “job trống” nhìn như dữ liệu hợp lệ.

## 13. Bộ ca kiểm thử tối thiểu cho một recording rule quan trọng

| Ca kiểm thử | Dữ liệu mẫu | Kỳ vọng |
|---|---|---|
| Dữ liệu chuẩn | Hai instances có counters tăng đều | Rule trả đúng rate, labels, ratio |
| Không có series 5xx | Có denominator, không có numerator | Raw errors rate empty; ratio zero **nếu hợp đồng metric cho phép** |
| Không có traffic | Counter có sample nhưng đứng yên | Requests rate 0; ratio empty/N/A |
| Không có input nào | `input_series: []` hoặc không match selector | Recording result empty |
| Target stale | Counter biến mất và cửa sổ hết samples | Rule rate/ratio empty, phải kiểm tra coverage |
| Counter reset | Một instance reset, instance khác tăng | `rate` từng Counter trước `sum`; không nhân nhầm resets |
| Thiếu một sample | Có `_` giữa các mốc | Rate xử lý gap theo các samples thực, không tự điền zero |
| Nhãn thêm/đổi | Thêm `route`/`code`/`environment` | Nhóm `by(...)` trả đúng labelset, không trộn môi trường |
| Nhiều job | `job=api` và `job=worker` | Rule có filter phù hợp, không lẫn series |
| Vi phạm mẫu số | Denominator bằng 0, numerator dương | Không ghi 0% giả; cần xác định chính sách no-traffic |
| Loại sample khác | Native histogram, nếu rule xử lý histogram | Phiên bản và hàm tương thích, có expected type/value |
| Thay đổi cadence | Input 15s nhưng evaluation 1m | Độ dài cửa sổ và số samples được hiểu đúng |

**Nguyên tắc ưu tiên:** test không chỉ “giá trị phổ biến”. Tập ca thiếu dữ liệu, sai labels và reset có thể ngăn lỗi production lớn hơn nhiều so với thêm một loạt test trên những Counter tăng đều.

## 14. Đừng bỏ qua semantics của nhãn và kiểu dữ liệu

### 14.1. Gộp sai môi trường vẫn có thể PASS trên fixture đơn giản

Nếu hệ thống có `environment="production"` và `"staging"`, rule:

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

sẽ **gộp cả hai environments** nếu selector không lọc một môi trường cụ thể. Với fixture chỉ có production, unit test PASS nhưng rule vẫn sai đối với cluster thực có nhiều environments.

Hai cách sửa tùy mục tiêu:

```promql
# Chỉ ghi production.
sum by (job) (
  rate(http_requests_total{job="api",environment="production"}[5m])
)
```

```promql
# Giữ riêng series theo từng môi trường.
sum by (job, environment) (
  rate(http_requests_total{job="api"}[5m])
)
```

Khi thay đổi rule, **phải sửa cả test fixtures** để có ít nhất hai environments, nếu không test vẫn không thể chứng minh rule tách đúng nhóm.

### 14.2. Tên metric của recording rule và labels kết quả

Ví dụ:

```yaml
- record: job:http_requests:rate5m
  expr: sum by (job) (rate(http_requests_total[5m]))
  labels:
    owner: platform
```

Kết quả được ghi với tên `job:http_requests:rate5m` và thêm/ghi đè `owner="platform"`. Test cần mong đợi nhãn đó:

```yaml
exp_samples:
  - labels: 'job:http_requests:rate5m{job="api",owner="platform"}'
    value: 4
```

Nếu `labels` ở group và rule cùng định nghĩa một khóa, **rule-level label** có quyền ghi đè khóa đó trong output. Tránh dùng override label như `job`/`instance` trừ khi thực sự có chủ đích; có thể tạo collisions hoặc mất dấu nguồn.

### 14.3. Classic histogram và native histogram cần test khác

Rule tính p95 từ classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

phải có fixtures cho từng `_bucket{le="..."}`, trong đó classic buckets **tích lũy theo ngưỡng** và `+Inf` tổng observations. Test cần kiểm tra cả bucket labels và p95 ước lượng, không tự lấy trung bình p95 của replicas.

Với native histogram samples, promtool hỗ trợ dạng **native histogram notation** trong `values` ở những phiên bản tương ứng; không dùng fixture float cổ điển rồi khẳng định đã kiểm thử native histogram branch. Đối với schema/bucket conversion, hãy tham khảo **hướng dẫn phiên bản cụ thể** và thêm test nội dung phù hợp khi thật sự sử dụng loại sample này.

## 15. Group order, rule dependency và `group_eval_order`

Trong một **rule group**, Prometheus đánh giá các rules tuần tự theo thứ tự xuất hiện, cùng evaluation timestamp. Vì vậy ba rules ở mục 4 được đặt cùng `api-rates`, với request/error rates **trước** ratio.

**Nếu tách sang nhiều rule groups:**

```yaml
groups:
  - name: api-base
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))

  - name: api-derived
    interval: 1m
    rules:
      - record: job:http_requests:rate5m:scaled
        expr: job:http_requests:rate5m * 100
```

Không dựa vào **thứ tự hai groups** để bảo đảm rule phụ thuộc luôn thấy kết quả mới cùng chu kỳ trong production: groups có lịch đánh giá riêng, thậm chí có thể chạy đồng thời. Test fixture có thể có:

```yaml
group_eval_order:
  - api-base
  - api-derived
```

Field này chỉ quy định **thứ tự evaluation của những groups được chỉ định trong unit test** ở cùng thời điểm. Nó **không biến deployment runtime thành một pipeline đồng bộ** giữa các group. Nếu phụ thuộc chặt, nên đặt các rules liên quan trong cùng group, hoặc chấp nhận trễ và kiểm thử một cách rõ ràng.

### 15.1. `interval` và `query_offset`

Một group có thể đặt:

```yaml
groups:
  - name: api-rates
    interval: 1m
    query_offset: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))
```

`query_offset` khiến group đánh giá dữ liệu ở timestamp **lùi lại** theo offset để đợi samples từ scrape/remote storage đến đủ; chi tiết hỗ trợ và mặc định tùy phiên bản. Khi thay đổi offset, kết quả ở mốc đánh giá có thể sử dụng các samples khác; fixtures và expected time phải được thiết kế phù hợp. Không dùng offset như giải pháp chung cho exporter hỏng.

## 16. Floating-point comparison và `fuzzy_compare`

`rate`/`histogram_quantile` thường sử dụng số thực dấu phẩy động, phép nội suy và extrapolation. Tính tay ra `0.1` có thể không trùng khớp từng bit mantissa với kết quả máy.

File test có thể dùng:

```yaml
rule_files:
  - rules.yml
evaluation_interval: 1m
fuzzy_compare: true
tests:
  # ...
```

Theo tài liệu Prometheus, `fuzzy_compare` chỉ **nới rất nhẹ** phép so float (về cơ bản bỏ qua khác biệt ở bit cuối của mantissa). Nó **không** dung thứ việc expected 0.20 nhưng actual 0.25, không cho phép lệch ngưỡng lớn hay đổi nhãn.

**Ưu tiên thiết kế fixtures có kết quả dễ biểu diễn**, ví dụ 4 req/s và tỷ lệ 0.25 ở bài này, để test có thể giữ `fuzzy_compare: false` mặc định và dễ debug. Bật fuzzy chỉ khi thật sự có sai lệch vòng số không ảnh hưởng tới nghiệp vụ; ghi rõ lý do.

## 17. Phân biệt unit test và kiểm thử triển khai

### 17.1. Những gì unit test **không** kiểm tra được

Ngay cả khi mọi scenarios trong `rules.test.yml` PASS, hệ thống production vẫn có thể:

- Không scrape đúng `/metrics` vì `metrics_path`, TLS/auth, target discovery hoặc relabeling sai.
- Exporter đổi `status` thành `code`, khiến selector trong rule không khớp.
- Counter bị reset/churn nhiều hơn dữ liệu demo.
- Prometheus không nạp file do `rule_files` trỏ sai path, permissions hoặc reload thất bại.
- Rule evaluation bị timeout/miss do cardinality lớn hoặc TSDB chậm.
- Alerting/recording outputs chưa tích lũy đủ samples sau lần deploy mới.
- Downstream Grafana hay remote_write không đọc được series do nhãn/retention khác.
- Rule trùng tên/labelset với metric khác khiến ghi samples bị xung đột.

Do đó chỉ dùng `promtool test rules` như **bằng chứng hành vi với dữ liệu được mô hình hóa**, không phải giấy chứng nhận end-to-end cho toàn bộ pipeline.

### 17.2. Kiểm tra trước khi reload

```bash
promtool check config prometheus.yml
promtool check rules rules.yml
promtool test rules rules.test.yml
```

Lệnh cuối cùng kiểm thử trên dữ liệu giả lập, không đọc TSDB production. Chạy cả ba trước khi reload là một **checklist an toàn**, không thay thế code review và canary.

## 18. Reload Prometheus và xác minh rules đã nạp

Prometheus có thể reload cấu hình/rules bằng **SIGHUP** hoặc HTTP lifecycle API nếu được bật. Không mở lifecycle endpoint công khai vì có thể cho phép thay đổi cấu hình khi có quyền truy cập.

Ví dụ qua HTTP khi Prometheus đã khởi chạy với `--web.enable-lifecycle`:

```bash
curl --fail --silent --show-error \
  -X POST \
  http://127.0.0.1:9090/-/reload
```

Nếu không bật HTTP lifecycle, dùng phương thức quản trị hệ thống tương ứng (ví dụ gửi SIGHUP đúng tiến trình) hoặc quy trình reload của Operator/container orchestrator. **Đừng tự giả định** POST reload sẽ hoạt động trong mọi cluster.

Kiểm tra rules đã nạp:

```bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/rules?type=record'
```

Endpoint `/api/v1/rules` trả thông tin rule groups và rules được nạp. Lọc `type=record` giúp tập trung vào recording rules; các trường/flags hỗ trợ có thể khác một chút theo phiên bản. Tìm group `api-rates` và record names `job:http_requests:rate5m`, `job:http_5xx:rate5m`, `job:http_5xx:ratio5m`.

**Không chỉ đọc HTTP 200:** API có thể trả thành công trong khi một rule có `health=err`, expression không tạo series hoặc chỉ chưa được đánh giá. Xem log và các trường evaluation state/lastError khi có.

### 18.1. Query metric được ghi mới

```bash
curl --fail --silent --show-error --get \
  --data-urlencode 'query=job:http_requests:rate5m{job="api"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

```bash
curl --fail --silent --show-error --get \
  --data-urlencode 'query=job:http_5xx:ratio5m{job="api"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Kiểm tra `data.result[].metric` (labels), `data.result[].value` (timestamp + float string) và warnings/infos nếu API trả. Nếu metric chưa xuất, xem:

1. Rule đã nạp chưa?
2. Group đã chạy ít nhất một kỳ evaluation chưa?
3. Input Counter/`rate` có đủ samples chưa?
4. Có filter `job="api"` đúng với dữ liệu không?
5. Rule có trả empty vector bởi thiếu numerator/denominator hoặc no-traffic không?
6. Có lỗi evaluation, vượt limit hoặc duplicate labelsets không?

### 18.2. So raw PromQL với recording result ở **cùng timestamp**

Rule được đánh giá theo cadence của group (ví dụ mỗi 1 phút), trong khi một instant query trên Grafana thường đánh giá ở timestamp do panel/refresh chọn. Nếu hai thời điểm khác nhau, kết quả có thể lệch ngay cả khi rule hoàn toàn đúng.

Để đối chiếu công bằng, lấy một timestamp `T` khi rule đã đánh giá, sau đó so:

```promql
job:http_requests:rate5m{job="api"}
```

với:

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

ở **cùng `T`** và cùng nguồn Prometheus. Với time range, so chuỗi sau khi rule đã tạo đủ lịch sử (không thể có sample recording metric trước lúc rule lần đầu chạy, trừ dữ liệu đã tồn tại trước đó).

**Khi có `query_offset` hoặc rule dependencies**, query raw ở `T` chưa chắc dùng cùng “thời gian dữ liệu” với rule; cần điều chỉnh phép đối chiếu cho đúng offset và cadence. Trong production còn có scrape jitter, staleness, remote storage lag và Counter resets.

## 19. Tự giám sát rule engine

Prometheus công bố metrics liên quan đến việc đánh giá rules; tên có thể thay đổi theo version, vì vậy hãy kiểm tra `/metrics` của chính Prometheus Server. Những tên thường gặp:

```promql
# Số rule evaluations thất bại trong cửa sổ 5 phút.
increase(prometheus_rule_evaluation_failures_total[5m])
```

```promql
# Rule group evaluations bị bỏ qua do đánh giá quá chậm.
increase(prometheus_rule_group_iterations_missed_total[5m])
```

```promql
# Độ dài lần đánh giá gần nhất của rule group, nếu metric có mặt.
prometheus_rule_group_last_duration_seconds
```

**Không nhầm:** một rule evaluation có `health=ok` nhưng **output rỗng** khi không có dữ liệu đầu vào vẫn có thể là hành vi PromQL đúng; metrics evaluation failures không nhất thiết tăng khi selector không khớp. Vì vậy cần theo dõi cả **số series đầu ra**, inventory kỳ vọng và chất lượng dữ liệu nguồn.

### 19.1. Rule group quá chậm sẽ tạo gaps

Nếu việc đánh giá một group kéo dài lâu hơn interval, Prometheus có thể **bỏ lỡ chu kỳ kế tiếp**, để lại khoảng trống trong series ghi mới. Metric `prometheus_rule_group_iterations_missed_total` giúp phát hiện. Khi đó:

- Thu hẹp selector và giảm cardinality không cần thiết.
- Tách các rules nặng theo mục đích, cân nhắc cadence/interval hợp lý.
- Giảm subquery range/resolution nếu không cần quá chi tiết.
- Dùng recording rules phân tầng đúng cách nhưng chú ý dependencies giữa groups.
- Xem query limits, TSDB I/O, memory và CPU.

**Đừng chỉ tăng rule group interval** để làm giảm số lần chạy nếu SLO/alerting đòi hỏi phản ứng nhanh. Tối ưu phải dựa trên trade-off giữa chi phí và độ tươi của dữ liệu.

### 19.2. Rule output cardinality

Một recording rule ghi **một series mới cho mỗi labelset** mà expression trả về. Nếu `expr` giữ nhãn `pod`, `instance`, `route`, `user_id`, số series đầu ra có thể tăng nhanh. Mỗi lần rule evaluation tiếp tục ghi samples vào TSDB.

Ví dụ:

```promql
# Group chính xác theo job; không giữ pod/route nếu không cần.
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Với `sum by(job,route,instance)`, output có thể hàng nghìn series thay vì một. Test phải kiểm tra **labels kết quả** cùng số series; CI lẫn runtime monitor cần xem tác động lưu trữ.

## 20. Kiểm tra trong CI/CD

Một pipeline tối thiểu:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Chạy tại thư mục lab chứa rules.yml và rules.test.yml.
promtool --version
promtool check rules rules.yml
promtool test rules rules.test.yml

# Nếu có prometheus.yml đầy đủ và các file tham chiếu hiện diện:
promtool check config prometheus.yml
```

`set -e` khiến pipeline dừng ở command có exit status khác 0; `-u` phát hiện shell variable chưa đặt, `pipefail` không che lỗi lệnh trong pipeline. Khi chạy trong GitHub Actions/GitLab CI/Jenkins, dùng Prometheus/promtool image hoặc binary **được pin theo phiên bản triển khai**, không tải một bản “latest” không kiểm soát.

### 20.1. JUnit output và lọc tests

Phiên bản promtool hỗ trợ có thể xuất kết quả unit test dạng JUnit XML để CI hiển thị:

```bash
promtool test --junit ./promtool-junit.xml rules rules.test.yml
```

`--junit` là flag của `promtool test` (có thể đặt trước subcommand `rules`); kiểm tra `promtool test --help` trên bản dùng thực tế.

Để chạy riêng test groups có tên khớp regex:

```bash
promtool test rules --run 'co-loi-5xx' rules.test.yml
```

Cờ `--run` là tùy chọn được tài liệu CLI hiện hành công bố; không phải bản promtool cũ nào cũng hỗ trợ. Chạy toàn bộ test ở pipeline chính, không chỉ nhóm được lọc khi đang debug.

### 20.2. Cần review cả source fixture và expected

Một test có thể “PASS” vì người viết cập nhật **expected** theo một rule sai, thay vì phát hiện bug. Với PR thay rule, yêu cầu reviewer xác nhận:

- Fixture đại diện câu hỏi nghiệp vụ nào?
- Expected value được suy ra từ **công thức độc lập** hay chép từ output hiện tại?
- Có kiểm tra units, time window và labelsets?
- Có trường hợp không có series, traffic 0, reset/stale?
- Việc thêm label có tạo series mới hoặc làm thay đổi nhiều dashboards?
- Thay đổi rule có làm thay đổi ngữ nghĩa SLO/alerts và retention?

**Ưu tiên review theo hành vi**, không chỉ nhìn diff YAML.

## 21. Những giới hạn/version trap

### 21.1. Kết quả của unit test phụ thuộc phiên bản PromQL

Prometheus có thể thay đổi chức năng/kiểu mẫu hỗ trợ qua các phiên bản, đặc biệt là native histograms và các hàm thử nghiệm. Chạy promtool khác bản Server có thể dẫn tới:

- `check rules` chấp nhận hoặc từ chối cú pháp khác.
- `test rules` không hỗ trợ một sample type/hàm mới hoặc đòi cờ feature tương ứng.
- Kết quả nội suy histogram/annotations khác nhau.
- Field mới trong rule/test YAML bị báo unknown field ở bản cũ.

**Biện pháp:** khóa phiên bản promtool theo môi trường production, dùng tài liệu của đúng release, nâng version đồng bộ. Với experimental features, hãy xác nhận riêng cả **check** và **test** thực thi được, vì parser check và evaluation engine có thể không hỗ trợ hoàn toàn giống nhau trong một số bản.

### 21.2. Test không trực tiếp đo scrape lẫn remote write

`input_series` mô phỏng **samples đã nằm trong hệ query**, không mô phỏng toàn bộ service discovery → relabeling → scrape → TSDB. Nếu cần kiểm tra nhãn sau discovery/relabeling, dùng một bài integration test riêng với target thật/fixture exporter. Nếu cần xác minh remote write, kiểm tra đồng bộ backend đích, giới hạn ingestion và nhãn được `write_relabel_configs` giữ.

### 21.3. Rule group limit và lỗi runtime

Một rule group có thể dùng `limit` để giới hạn số output series. Khi expression trả nhiều series hơn giới hạn, Prometheus có thể đánh dấu evaluation error và **không ghi kết quả mong muốn**. Tình huống này không tự biểu hiện trong unit tests ít series. Nên đo cardinality ở môi trường canary và theo dõi rule evaluation failures, không chỉ kiểm tra câu lệnh `sum` về mặt cú pháp.

## 22. Bảng troubleshooting

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra |
|---|---|---|
| `promtool check rules` FAIL | YAML/PromQL sai, tên rule invalid, field lạ | Xem vị trí dòng, indentation, parser message |
| `promtool check rules` PASS nhưng `test rules` FAIL | Sai logic/labels/value/expected time | Tính tay, xem input/expected/actual |
| `rule_files` không tìm được `rules.yml` | Đường dẫn tương đối sai | Đặt test cạnh rule hoặc sửa đường dẫn theo test file |
| Expected có 5 samples nhưng `0+60x5` tạo 6 | Hiểu sai mở rộng `xN` | Liệt kê thời điểm 0..N bằng tay |
| Rate tại 0m empty | Chưa đủ hai Counter samples | Chọn eval_time sau khi có dữ liệu |
| Kết quả 4 thay vì 240 | Đơn vị rate là requests/s, không phải /min | Chia chênh Counter theo giây |
| Ratio 0% ở test nhưng production trống | Trong production numerator/denominator khác fixture | Kiểm tra labels và tập series thật |
| Ratio trống khi no traffic | `and` cố ý lọc denominator = 0 | Đây có thể là chính sách N/A đúng; xác nhận yêu cầu |
| Label khác expected | Sai `by`/`without`, rule labels override | So labelsets đầy đủ, không chỉ giá trị |
| Hai test groups ảnh hưởng nhau | Fixture/test isolation hiểu sai, rule state không đúng | Tách scenario và khai báo input của từng test |
| Rule PASS test nhưng runtime không có series | Chưa reload, không scrape, thiếu raw data, eval error | `/api/v1/rules`, `up`, query nguồn |
| Runtime series có gaps | Missed evaluations, chậm, restart, staleness | Metrics rule-group, log và query window |
| Rule query trả giá trị khác expression tính trực tiếp | Không cùng evaluation timestamp, offset, input data thay | So cùng T, cadence, offset |
| Test dùng histogram FAIL | Fixture type/schema khác Prometheus version | Kiểm tra native/classic sample và docs đúng bản |
| Lint warning không làm CI thất bại | Chưa bật lint fatal hoặc chưa cấu hình CI | Dùng cờ phù hợp và kiểm tra exit status |
| Rule thất bại với nhiều series thật | Cardinality/query limits vượt ngân sách | Giảm labels, tối ưu truy vấn, đo memory/CPU |
| `promtool test rules` PASS nhưng 5xx SLO sai | 5xx label thực khác fixture hoặc sai SLI definition | Kiểm tra instrumentation, statuses, denominator và SLO |

## 23. Bài thực hành 1 — chạy bộ test chuẩn

Trong một thư mục lab, tạo đúng nội dung `rules.yml` ở mục 4 và `rules.test.yml` ở mục 8. Sau đó:

```bash
promtool --version
promtool check rules rules.yml
promtool test rules rules.test.yml
```

**Yêu cầu báo cáo:**

1. Chụp/ghi exit status và thông báo kết quả từng lệnh.
2. Tính tay throughput: instance a code 200 = 1 req/s, a code 500 = 1 req/s, b code 200 = 2 req/s.
3. Nêu expected của ba recording rules tại 6m: **4 req/s**, **1 error/s**, **0.25**.
4. Giải thích vì sao test no-5xx có error rate rule **empty** nhưng ratio **0**.
5. Giải thích vì sao test no-traffic có request rate **0** nhưng ratio **empty**.
6. Xác minh output metric name/labels khớp chính xác `exp_samples`.

**Tiêu chí đạt:** bạn không chỉ báo “3 tests PASS” mà có thể giải thích độc lập từng giá trị, nhãn và ý nghĩa của empty vector.

## 24. Bài thực hành 2 — tạo lỗi có chủ đích rồi sửa

### Bài A: sai group label

Thay:

```promql
sum by (job) (rate(http_requests_total{job="api"}[5m]))
```

bằng:

```promql
sum by (job, instance) (rate(http_requests_total{job="api"}[5m]))
```

**Dự đoán:** `promtool check rules` vẫn PASS nhưng test expected **một series `job="api"` value 4** sẽ FAIL vì rule sinh các series tách instance. Sửa bằng cách trả lại `sum by(job)` khi SLI thật là toàn job; hoặc nếu yêu cầu mới là per-instance, đổi **tên rule, nhãn kỳ vọng, dashboard và test** theo spec mới.

### Bài B: sai đơn vị

Đổi `rate` thành `increase`:

```promql
sum by (job) (increase(http_requests_total{job="api"}[5m]))
```

**Dự đoán:** cú pháp hợp lệ nhưng result có đơn vị **requests trong khoảng** (ước lượng), không còn requests/s. Nếu vẫn ghi metric `:rate5m` và expected `4`, test phải thất bại. Không “chữa” bằng cách đổi expected thành một giá trị lớn rồi giữ tên metric `rate5m`; tên phải phản ánh đơn vị/ý nghĩa mới.

### Bài C: bỏ zero-fallback

Đổi ratio rule thành:

```promql
job:http_5xx:rate5m
/
on (job)
job:http_requests:rate5m
```

**Dự đoán:** kịch bản có 5xx vẫn ra `0.25`, nhưng kịch bản không có series 5xx **không còn ratio 0**; test sẽ FAIL. Từ đó thảo luận khi nào fallback 0 an toàn, khi nào nó che instrumentation error.

### Bài D: bỏ điều kiện denominator dương

Giữ fallback nhưng bỏ `and on(job)(requests_rate > 0)`. Trong kịch bản no-traffic, tỷ lệ có thể có **`NaN`** vì `0/0`, khác với expected empty. Thảo luận vì sao một dashboard nên hiển thị **N/A/no traffic** chứ không báo 0% lỗi.

## 25. Bài thực hành 3 — bổ sung ca dữ liệu thiếu và Counter reset

1. Thêm một test group có `values` chứa `_` và `stale`. Chọn `eval_time` đủ xa để rate window không còn mẫu; assert `exp_samples: []`.
2. Thêm Counter reset cho instance a. Tính tay expected trên từng đoạn mẫu, rồi viết `promql_expr_test` cho `rate` đơn instance và aggregate job.
3. Thêm một series `environment="staging"`. Nếu rule chỉ dành cho production, bổ sung label selector và sửa expected tương ứng.
4. Thêm một metric với `job="worker"`, kiểm tra rule `job="api"` không đưa worker vào kết quả.
5. Nếu chương trình cần metric theo `route`, viết lại rule theo `sum by(job,route)` và tạo fixtures có hai routes; tính lại số output series.
6. Đặt `evaluation_interval` trong fixture thành 30s trong khi group interval là 1m, rồi giải thích vì sao không thể mặc định mọi `eval_time` là một lần rule đã chạy.

**Điều cần nộp:** nội dung test cases, expected sample labels/values, phép tính tay (kể cả điều gì không xác định do reset hoặc gaps) và giải thích lỗi giả định đã phòng được.

## 26. Checklist CI và triển khai production

| Kiểm tra | Đạt khi |
|---|---|
| Quyền sở hữu rules | Có chủ sở hữu, tên group và mục tiêu SLI/SLO rõ |
| Version | Promtool phù hợp Prometheus Server; feature flags tương thích |
| YAML/PromQL | `promtool check rules` exit 0 |
| Config integration | `promtool check config` xác minh cấu hình Server và rule_files |
| Logic | `promtool test rules` có assertions về values/labels/empty |
| Coverage | Có traffic, no-5xx, no-traffic, reset, missing/stale, multi-label |
| Đơn vị | Counter dùng `rate`/`increase` đúng; ratio 0–1 hay % nhất quán |
| Nhãn | `job`/`environment`/`instance` được giữ/bỏ theo spec |
| Dependency | Rules phụ thuộc trong cùng group hoặc có chiến lược evaluation rõ |
| Missing data | Không biến mọi empty vector thành zero; có alert scrape |
| Cardinality | Số series output phù hợp ngân sách TSDB |
| CI | Tool exit nonzero làm thất bại, không bỏ qua test lỗi |
| Reload | Có quy trình reload/canary được phép, không mở lifecycle public |
| Runtime API | `/api/v1/rules?type=record` thấy rule đã nạp và health |
| Runtime query | Recording series xuất hiện với labels/values như dự kiến |
| Time alignment | So raw expression và recording result ở cùng timestamp/offset |
| Performance | Rule evaluation failures/missed iterations được giám sát |
| Regression | Thay đổi nhãn/window/metric name luôn có test và review |
| Rollback | Có phiên bản rules trước đó và quy trình phục hồi cấu hình |

## 27. Tài liệu tham khảo chính thức

- [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): cấu trúc group/rule, `record`/`expr`, `interval`, `labels`, `limit` và tải lại cấu hình.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): schema `rule_files`/`input_series`/`promql_expr_test`/`exp_samples`, cách viết giá trị `a+bxN`, `_` và `stale`.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check rules`, `check config`, `test rules`, `--run`, JUnit và lint flags theo phiên bản.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `rule_files`, `evaluation_interval` và reload.
- [Prometheus — HTTP API: Rules](https://prometheus.io/docs/prometheus/latest/querying/api/#rules): `/api/v1/rules`, lọc recording rules và inspect health.
- [Prometheus — HTTP API: Instant queries](https://prometheus.io/docs/prometheus/latest/querying/api/#instant-queries): `/api/v1/query`, timestamp, nhãn và giá trị samples.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, staleness và cách đánh giá theo thời gian.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, extrapolation và Counter resets.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`, `on`, `or`, `and` và vector matching.
- [Prometheus — Recording rules best practices](https://prometheus.io/docs/practices/rules/): naming conventions, aggregation, dimension và readability.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): reload, readiness và lifecycle.

**Ghi nhớ:** `promtool check rules` xác nhận **cú pháp**, `promtool test rules` xác nhận **hành vi trên dữ liệu mẫu có expected outputs**, còn xác minh runtime chứng minh **rule đã được Prometheus tải và đánh giá với dữ liệu thật**. Một recording rule đáng tin cần được test cả giá trị, nhãn, timestamp và trạng thái **không có dữ liệu**. Cả kiểm thử offline lẫn xác minh production đều cần giữ đúng ý nghĩa nghiệp vụ của dữ liệu, không chỉ đạt kết quả cú pháp thành công.
