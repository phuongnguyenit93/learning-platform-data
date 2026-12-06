# Kiểm thử ghép vector với khóa trùng hoặc bên ghép bị thiếu

## Mục tiêu bài học và bài toán vận hành

Trong chương **Kiểm thử** của module **OBSERVABILITY_METRICS_PROMETHEUS**, PromQL không có phép `JOIN` kiểu cơ sở dữ liệu quan hệ. Khi kết hợp hai **instant vectors** bằng toán tử số học/so sánh hoặc dùng các toán tử tập hợp, Prometheus đối chiếu **tập nhãn dùng làm khóa ghép tại đúng thời điểm đánh giá**. Nếu bộ nhãn đó bị trùng hoặc một phía không có chuỗi phù hợp, biểu thức có thể **báo lỗi**, **đánh rơi kết quả** hoặc **diễn giải sai dữ liệu**.

Đây là rủi ro rất thực tế khi vận hành: một Grafana panel hiển thị `No data` dù ứng dụng vẫn phát metrics; một recording rule ngừng cập nhật sau khi thêm replica/exporter; một alert tỷ lệ lỗi biến mất đúng lúc một phía không được scrape; hoặc việc dùng `group_left` để “chữa” duplicate vô tình nhân sai kết quả.

**Câu hỏi cần giải quyết:** Khi nào ghép vector hợp lệ, khi nào khóa bị trùng, khi nào phép toán không có cặp ghép, và làm thế nào viết **test fixtures có thể lặp lại** để phát hiện các trường hợp đó trước khi đưa PromQL/rules vào production?

Sau bài học người học sẽ:

1. Diễn giải quan hệ **một–một**, **nhiều–một**, **một–nhiều** và trường hợp **nhiều–nhiều**.
2. Xác định khóa ghép thực tế tạo bởi `on(...)`, `ignoring(...)` hoặc mặc định.
3. Kiểm tra **tính duy nhất** của phía được giả định là “one side” trước khi dùng `group_left`/`group_right`.
4. Hiểu lỗi `many-to-many matching not allowed`, `multiple matches for labels` và `grouping labels must ensure unique matches` theo bản Prometheus đang chạy.
5. Xây fixture có **khóa trùng do label không nằm trong `on(...)`**, khác với series trùng **toàn bộ labelset**.
6. Kiểm thử **RHS vắng**, **LHS vắng**, giá trị **0**, `stale` và trường hợp thiếu một phần nhóm.
7. Chứng minh `bool` **không tự bù chuỗi thiếu** và `or vector(0)` không sinh 0 cho từng khóa một cách thần kỳ.
8. Dùng `count by(...)`, `group by(...)` và `unless on(...)` làm câu truy vấn chẩn đoán.
9. Xây bảng test expected labels, values và cardinality; không chỉ kiểm tra một giá trị trên dashboard.
10. Viết `promtool test rules` với `input_series`, `promql_expr_test` và `alert_rule_test`; phân biệt positive test với negative test lỗi evaluation.
11. Kiểm tra mismatch do `instance`/`job`, nhiều cluster, HA replica, `kube_*_info`, service discovery và relabeling.
12. Thiết kế guardrail về **data presence** và **uniqueness** cho recording/alerting rules mà không làm hỏng chính phép ghép.
13. Dùng API/Grafana/Prometheus rule state để phân biệt `empty vector`, parse/evaluation error và HTTP transport error.
14. Xây runbook điều tra dữ liệu thiếu và trùng nhãn, phục hồi rule mà không che mất sự cố thật.

Bài dùng tiếng Việt và ví dụ trong một môi trường **staging giả định**, phù hợp với nội dung module về scrape, labels, PromQL, recording/alerting rules, Grafana và cardinality. Không chạy lệnh, áp cấu hình hay unit tests trong quá trình soạn nội dung. Trong phần test, `PASS` chỉ là **kỳ vọng để người học tự xác minh**, không phải kết quả đã thực hiện. Các tính năng có khác biệt theo phiên bản được đánh dấu rõ.

## 1. Mô hình ghép vector: không phải SQL JOIN

### 1.1. Ghép là đối chiếu giữa hai instant vectors

Giả sử:
- Bên trái chứa tỷ lệ lỗi theo `cluster,service,code`.
- Bên phải chứa tổng request rate theo `cluster,service`.

Ta muốn chia lỗi theo code cho tổng requests của cùng service:

```promql
service_error_rate5m
/
on (cluster, service)
group_left
service_request_rate5m
```

Nếu bên phải có **chính xác một chuỗi** cho mỗi `(cluster,service)`, mỗi chuỗi mã lỗi ở bên trái có thể dùng chung mẫu số. Nếu bên phải có **hai chuỗi** cùng `(cluster,service)`, phép toán không biết phải dùng mẫu số nào và cần fail thay vì âm thầm chọn một.

### 1.2. Sơ đồ cardinality

```mermaid
flowchart LR
    subgraph L["Bên trái: service_error_rate5m"]
      A["prod/checkout code=500, value=10"]
      B["prod/checkout code=404, value=4"]
      C["prod/billing code=500, value=2"]
    end
    subgraph R["Bên phải: service_request_rate5m"]
      X["prod/checkout value=100"]
      Y["prod/billing value=50"]
    end
    A --> X
    B --> X
    C --> Y
```

Kết quả mong muốn:
- Checkout/500: `10/100 = 0.10`.
- Checkout/404: `4/100 = 0.04`.
- Billing/500: `2/50 = 0.04`.

Đây là **nhiều–một** vì nhiều chuỗi ở trái có cùng khóa `(prod,checkout)`. Cần `group_left` với phép số học. Nếu không khai báo quan hệ đúng, việc một khóa xuất hiện nhiều lần ở một phía có thể gây lỗi.

### 1.3. Định nghĩa khóa ghép khác tập nhãn đầy đủ

| Biểu thức | Phần nào được dùng làm khóa? | Khi nào dễ lỗi? |
| --- | --- | --- |
| `left / right` | Theo matching mặc định: labelsets phải phù hợp (ngoài xử lý metric name) | Hai bên còn nhãn `instance`/`code` khác nhau |
| `left / on(cluster,service) right` | Chỉ `cluster,service` | Nhiều series cùng `cluster,service` ở một phía |
| `left / ignoring(code) right` | Tất cả nhãn trừ `code`, theo rules matching | `instance`/`job` khác khiến không match |
| `left / on(cluster,service) group_left right` | `cluster,service`, nhiều trái → một phải | **RHS** có hai chuỗi với cùng khóa |
| `left / on(cluster,service) group_right right` | `cluster,service`, một trái → nhiều phải | **LHS** có hai chuỗi với cùng khóa |
| `left and on(cluster,service) right` | Kiểm tra **có tồn tại** khóa ở RHS | Không phải phép chia hay data enrichment |
| `left unless on(cluster,service) right` | Giữ LHS **không có** khóa ở RHS | Đúng để tìm missing RHS, không phải fill |

**Một instant vector không có hai phần tử với toàn bộ labelset giống hệt nhau tại cùng timestamp.** Khi nói “khóa trùng”, bài muốn nói hai **series khác nhau về một hay nhiều nhãn** nhưng **trùng sau khi chỉ xét các nhãn ghép**. Ví dụ `instance="a"` và `instance="b"` có thể cùng `cluster="prod",service="checkout"`.

### 1.4. Không phải mọi toán tử cho phép group modifiers

Theo tài liệu PromQL:
- `group_left` và `group_right` dành cho phép toán **số học, so sánh và một số phép toán số học đặc biệt** theo phiên bản.
- Các toán tử tập hợp `and`, `or`, `unless` **không dùng `group_left`/`group_right`**; chúng thực hiện matching theo tính tồn tại và cho phép nhiều entries ở mỗi phía.
- `on(...)`/`ignoring(...)` có thể dùng cho vector matching của cả arithmetic/comparison/set operators.
- Với histogram mẫu native, một số tổ hợp số học/so sánh không hợp lệ và có thể bị loại khỏi kết quả kèm annotations; đừng chẩn đoán tất cả dòng bị loại là “thiếu RHS”.

### 1.5. Cơ chế fail là chủ đích bảo vệ sự đúng đắn

Nếu có hai candidates ở phía “one”, Prometheus **không chọn ngẫu nhiên**, vì phép toán sẽ không có nghĩa xác định. Một số thông báo thường gặp:

```text
found duplicate series for the match group ... on the right hand-side ...
many-to-many matching not allowed: matching labels must be unique on one side

multiple matches for labels: many-to-one matching must be explicit

multiple matches for labels: grouping labels must ensure unique matches
```

Đoạn này minh họa **nhóm lỗi**, không phải output nguyên văn cho một phiên bản duy nhất. Tên nhóm nhãn/errorType và việc bên nào được ghi trong lỗi tùy biểu thức/engine version. Không biến “error message chứa duplicate” thành lời khuyên xóa một series bất kỳ.

## 2. Bộ dữ liệu gốc để kiểm thử

### 2.1. Quy ước dữ liệu giả định

Ta dùng **recording metrics đã được tính sẵn theo cửa sổ 5 phút**, vì trọng tâm là **matching**, không phải cách `rate()` tính Counter. Với hệ thật, numerator/denominator phải được tạo đúng từ Counters và cùng time window.

```text
# A: rates phía trái
service_error_rate5m{cluster="prod",service="checkout",code="500"}  10
service_error_rate5m{cluster="prod",service="checkout",code="404"}   4
service_error_rate5m{cluster="prod",service="billing",code="500"}    2

# B: rates phía phải
service_request_rate5m{cluster="prod",service="checkout"}         100
service_request_rate5m{cluster="prod",service="billing"}           50
```

Mỗi dòng là **một sample tại cùng timestamp đánh giá**. Giá trị 10/100 là samples/second đã chuẩn hóa; đơn vị hai phía đồng nhất nên kết quả không có đơn vị (ratio).

### 2.2. Bảng khóa và kết quả

| LHS series | Khóa `cluster,service` | RHS tương ứng | Giá trị kỳ vọng |
| --- | --- | --- | ---: |
| Checkout/code500 = 10 | prod/checkout | Checkout = 100 | 0.10 |
| Checkout/code404 = 4 | prod/checkout | Checkout = 100 | 0.04 |
| Billing/code500 = 2 | prod/billing | Billing = 50 | 0.04 |

Nếu dùng `on(cluster,service) group_left`, output của phép **số học** giữ nhãn từ phía nhiều (trái), ví dụ:

```text
{cluster="prod",service="checkout",code="500"} 0.10
{cluster="prod",service="checkout",code="404"} 0.04
{cluster="prod",service="billing",code="500"}  0.04
```

Tên metric `__name__` **bị loại với phép số học vector/vector**. Khi lưu thành recording rule, series mới nhận tên từ trường `record:`, chứ không còn tên từ input.

### 2.3. Quan sát hai phía trước khi ghép

```promql
service_error_rate5m

service_request_rate5m

count by (cluster, service) (
  service_error_rate5m
)

count by (cluster, service) (
  service_request_rate5m
)
```

Ở fixture này, `count by` của LHS cho checkout = 2, RHS checkout = 1. **LHS trùng khóa là đúng** nếu định làm nhiều–một với `group_left`. Chỉ cảnh báo duplication của **phía dự kiến duy nhất**, chứ không áp `count >1` máy móc lên mọi nguồn.

### 2.4. Thiết lập điều kiện kiểm thử

Để test có ý nghĩa, luôn ghi:
- Biểu thức chính xác, `on/ignoring` và `group_left/right`.
- Tập labels **trước** và **sau** aggregation.
- Thời điểm `eval_time`, step/interval, lookback và nguồn metrics.
- Kết quả mong đợi: **labels, giá trị, số series**.
- Sự thiếu mặt: `absent`, sample missing, `stale` hoặc giá trị 0.
- Behavior khi trùng: **lỗi có chủ đích**, không “pass với một chuỗi sai”.
- Version Prometheus và loại dữ liệu float/native histogram nếu liên quan.

## 3. Ma trận test bắt buộc trước khi triển khai

| Case | Trạng thái LHS | Trạng thái RHS | Operator/matching | Kỳ vọng |
| --- | --- | --- | --- | --- |
| C01 | Một LHS mỗi khóa | Một RHS mỗi khóa | `on`, one-to-one | Một output mỗi khóa |
| C02 | Nhiều LHS khác `code` | Một RHS mỗi khóa | `on ... group_left` | Nhiều outputs hợp lệ |
| C03 | Một LHS mỗi khóa | Nhiều RHS khác `instance` | `on ... group_right` | Nhiều outputs khi đúng hướng |
| C04 | Nhiều LHS mỗi khóa | Một RHS, không group modifier | `on` | **Evaluation error** do uniqueness |
| C05 | Nhiều LHS | Nhiều RHS cùng khóa | `group_left` | **Evaluation error** do one-side duplicate |
| C06 | Một LHS | Hai RHS cùng khóa | `group_left` | **Evaluation error** |
| C07 | LHS có khóa mới | RHS thiếu khóa đó | Số học | LHS không có output tương ứng |
| C08 | LHS thiếu, RHS có | Số học | Không có output cho RHS orphan |
| C09 | LHS sample 0, RHS có | Chia | Output bằng 0 nếu mẫu số >0 |
| C10 | LHS >0, RHS 0 | Chia | `+Inf` theo floating-point semantics; cần guard |
| C11 | LHS và RHS không match do `job` | `ignoring`/`on` được sửa | Matching | Có output khi khóa hợp lệ |
| C12 | Khóa trùng vì nhiều clusters | Bỏ `cluster` trong `on` | Matching | Lỗi hoặc cross-cluster nguy hiểm |
| C13 | RHS có hai HA replicas | Chưa dedup theo schema | `group_left` | Lỗi, không “tự chọn một replica” |
| C14 | RHS thiếu một thời điểm | `stale`/lookback | Số học | Output có thể biến mất theo thời gian |
| C15 | Một phía thiếu | So sánh `bool` | Boolean matching | **Vắng kết quả**, không tự 0 |
| C16 | RHS thiếu | `unless on(...)` | Set difference | LHS orphan được giữ nguyên |
| C17 | RHS trùng | `and on(...)` | Set intersection | Kiểm tra tồn tại, không lỗi many-to-many như số học |
| C18 | RHS không có series | `absent(...)` | Presence | Một series giá trị 1 (theo rules nhãn) |
| C19 | Info labels xung đột | `group_left(team)` | Enrichment | Lỗi uniqueness/không rõ team, cần sửa nguồn |
| C20 | Duplicate bị che bởi `sum by` | Aggregate trước ghép | Số học | Query chạy nhưng có thể **double-count** |

Đây là **specification kiểm thử**, chưa phải các case đã được thực thi. Các giá trị và errors phải được xác minh với binary/version dùng trong môi trường.

## 4. One-to-one: xác định khóa đúng trước khi thêm modifier

### 4.1. Điều kiện

Với hai vectors chỉ có một chuỗi mỗi `(cluster,service)`:

```promql
service_total_error_rate5m
/
on (cluster, service)
service_request_rate5m
```

Trong fixture này, mỗi bên phải đảm bảo uniqueness per key. Nếu `service_total_error_rate5m` là một recording rule:

```promql
sum by (cluster, service) (
  service_error_rate5m
)
```

thì checkout tổng lỗi = 14, request = 100, ratio = 0.14; billing 2/50 = 0.04. **Không** dùng `group_left` nếu sau aggregation hai phía đều thực sự 1:1.

### 4.2. Mặc định không match vì labelsets khác nhau

Ví dụ:

```text
a{cluster="prod",service="checkout",job="api"} = 10
b{cluster="prod",service="checkout",job="slo"} = 100
```

`a / b` (matching mặc định) không có cặp vì nhãn `job` khác nhau. Câu sửa có thể là:

```promql
a / on (cluster, service) b
```

hoặc `ignoring(job)` **nếu những nhãn khác thật sự giống nhau**. Không dùng `ignoring(instance,job,namespace,cluster)` quá rộng để “bắt” match mọi thứ; phải xác minh không ghép sai service/cluster.

### 4.3. Test label schema chứ không chỉ giá trị

Hai kết quả có cùng `value=0.1` nhưng labels khác nhau có thể phá dashboard aggregation/alert routing. Với `promtool test rules`, sử dụng `exp_samples.labels` và `value` để kiểm cả **series identity**. Một alert `team="payments"` biến mất do `group_left` chưa include label có thể route nhầm dù arithmetic vẫn đúng.

### 4.4. Những phép kiểm nhanh

```promql
count by (cluster, service) (service_total_error_rate5m) > 1

count by (cluster, service) (service_request_rate5m) > 1

count by (cluster, service) (service_total_error_rate5m)

count by (cluster, service) (service_request_rate5m)
```

Hai truy vấn `>1` trả **empty vector** khi mọi khóa duy nhất **và metric có mặt**; empty vector cũng có thể vì toàn nguồn thiếu! Dùng song song `absent(...)`/`up`/expected inventory để tránh “không duplicate” giả khi chưa có metrics.

## 5. Khóa trùng: phân biệt LHS “many” hợp lệ với RHS “one” bị phá vỡ

### 5.1. Một khóa ghép trùng không tự động là lỗi dữ liệu

Ở fixture `service_error_rate5m`:

```text
LHS key (prod,checkout):
  code=500 → 10
  code=404 → 4

RHS key (prod,checkout):
  value=100
```

Hai chuỗi trái **khác nhau theo `code`**. Nếu mục tiêu là tỷ lệ theo `code`, đây là một quan hệ nhiều–một hợp lệ; dùng:

```promql
service_error_rate5m
/
on (cluster, service)
group_left
service_request_rate5m
```

Kết quả ba chuỗi đúng như ``2`. `group_left` là **khai báo cardinality** cho phép nhiều phần tử trái chia sẻ một phần tử phải, **không phải** lệnh “bỏ qua kiểm tra trùng”.

### 5.2. Test cố tình bỏ `group_left`

```promql
service_error_rate5m
/
on (cluster, service)
service_request_rate5m
```

Với checkout có 2 chuỗi LHS cùng khóa và 1 RHS, one-to-one matching bị vi phạm. Tùy version, engine báo kiểu **multiple matches for labels: many-to-one matching must be explicit** hoặc một lỗi uniqueness có liên quan. Đây là **negative test cần mong đợi evaluation failure**, không phải mong đợi ratio 0.10/0.04.

### 5.3. Làm trùng phía phải bằng hai replicas

Giả định exporter/recording rule mới tạo:

```text
service_request_rate5m{cluster="prod",service="checkout",source="replica-a"} 100
service_request_rate5m{cluster="prod",service="checkout",source="replica-b"} 100
```

Nếu `on(cluster,service)`, cả hai RHS có **cùng khóa**. Câu query `group_left` phía trên sẽ lỗi vì phía **one** (RHS) không duy nhất. Dù hai values đều `100`, Prometheus không tự coi chúng như một observation hay chọn đại một series.

Kiểm tra:

```promql
count by (cluster, service) (
  service_request_rate5m
) > 1
```

Kỳ vọng với fixture trùng: một sample có labels `cluster="prod",service="checkout"` và **value 2**. Phép `>1` mặc định là **filter** giữ nguyên value 2, không trả value 1 trừ khi thêm `bool` (và phép so sánh vector/scalar giữ output phù hợp).

### 5.4. Vì sao không sửa bằng `group_right`?

Một “cách sửa” sai:

```promql
service_error_rate5m
/
on (cluster, service)
group_right
service_request_rate5m
```

Đây là chuyển giả định sang **LHS một, RHS nhiều**, trong khi LHS checkout đang **hai code**. Quan hệ thực vẫn nhiều–nhiều, không hợp lệ cho phép số học. Kể cả sau khi aggregate LHS thành một, `group_right` có thể tạo **hai tỷ lệ cho hai replicas** thay vì một tỷ lệ service duy nhất; điều đó chưa chắc phản ánh business identity cần báo cáo.

**Sửa ở nguồn:** xác định duplicate là HA replicas thật cần dedup hay hai nguồn metrics khác nghĩa. Chọn nguồn/canonical labels/aggregation phù hợp **trước** khi ghép.

### 5.5. Lỗi “grouping labels must ensure unique matches”

Giả sử có thêm label `team` bên phải và muốn copy sang output:

```promql
service_error_rate5m
/
on (cluster, service)
group_left(team)
service_request_rate5m
```

Nếu RHS có nhiều chuỗi theo cùng khóa, `team` khác nhau hoặc cùng một output labelset từ các matches, engine có thể báo lỗi về uniqueness hoặc grouping labels. **Không** copy `team` từ phía “one” khi nó **không có giá trị duy nhất**. Thử:

```promql
count by (cluster, service) (service_request_rate5m)

count by (cluster, service, team) (service_request_rate5m)
```

Nếu một service có nhiều teams có trách nhiệm thật, phải định nghĩa owner chính hoặc cấu trúc data model rõ; không đơn giản `max by(cluster,service,team)` rồi mong quan hệ trở thành duy nhất theo `cluster,service`.

### 5.6. Khi nào một aggregation làm “hết lỗi” nhưng sai số?

Ví dụ:

```promql
sum by (cluster, service) (
  service_request_rate5m
)
```

Nếu hai replicas đều scrape **cùng 100 req/s**, kết quả là **200 req/s**, có thể khiến tỷ lệ lỗi bị chia đôi. Syntax đúng và uniqueness đúng sau `sum` **không đảm bảo ngữ nghĩa đúng**.

Cách chọn aggregation cần xét **quá trình tạo metric**:
- `sum` đúng nếu các chuỗi là **các phần traffic không trùng nhau** (các shards/instances độc lập).
- `max` hoặc `min` có thể phù hợp khi metrics HA duplicates có giá trị đồng nhất, nhưng chỉ khi bảo đảm uniqueness semantically và xử lý replica lag theo policy.
- Chọn một replica/canonical writer hoặc dùng hệ backend hỗ trợ HA dedup là lựa chọn kiến trúc khác.
- Không dùng `max` để “lọc” hai nhóm sai nhãn nếu giá trị khác nhau do thực sự khác service/cluster.

### 5.7. Test bảo vệ trước aggregation

Đặt các assertion sau trước khi quyết định phép cộng:

```promql
count by (cluster, service) (
  service_request_rate5m
)

count by (cluster, service) (
  service_request_rate5m
) > 1

count by (cluster, service, source) (
  service_request_rate5m
)
```

Lấy mẫu các giá trị `source`/`instance`/`replica` và so timestamp/rate; quyết định đó là duplicates của cùng input hay traffic partitions cần sum. **Không** copy một quy tắc “hễ trùng thì sum” vào mọi môi trường.

## 6. One-to-many và `group_right`: cùng nguyên tắc nhưng đảo phía

### 6.1. Fixture đảo chiều

```text
# LHS: one per service
service_request_rate5m{cluster="prod",service="checkout"} 100

# RHS: many per code
service_error_rate5m{cluster="prod",service="checkout",code="500"} 10
service_error_rate5m{cluster="prod",service="checkout",code="404"} 4
```

Biểu thức:

```promql
service_request_rate5m
/
on (cluster, service)
group_right
service_error_rate5m
```

Phép chia theo đúng thứ tự LHS/RHS nên cho `100/10=10` và `100/4=25`. **Không** nhận nhầm chúng là tỷ lệ lỗi 0.1/0.04: `group_right` không tự đảo toán tử. Nếu muốn tỷ lệ lỗi, nên để errors ở trái và requests ở phải với `group_left` cho dễ đọc.

### 6.2. Duplicate ở LHS khi dùng `group_right`

Nếu `service_request_rate5m` có hai chuỗi `source=a/b` cùng `(cluster,service)`, phía “one” trái không duy nhất và phép toán lỗi. Không đổi modifier để cứu; phải sửa data ownership hoặc aggregation theo ý nghĩa.

### 6.3. Nhãn output phụ thuộc cardinality

Với `group_right`, phần nhiều nằm **RHS**. Các nhãn khác biệt giữa hai mã lỗi (ví dụ `code`) có thể được bảo tồn trong output để phân biệt series. `group_right(label)` dùng bổ sung nhãn từ **one side (LHS)** vào output.

Phải kiểm tra labels thật bằng test chứ không suy từ cú pháp “right” là output sẽ giữ mọi nhãn bất kể toán tử. Với phép số học, metric name bị bỏ; với so sánh không dùng `bool` có quy tắc khác về `__name__`.

## 7. Không tìm thấy RHS: phép số học làm mất chuỗi

### 7.1. Fixture RHS mất service billing

Giả sử:

```text
LHS:
  checkout/code500 10
  checkout/code404 4
  billing/code500 2

RHS:
  checkout 100
  # billing service_request_rate5m không có sample nào ở thời điểm truy vấn
```

Biểu thức `group_left` chỉ trả hai chuỗi checkout; **billing/code500 biến mất**. Không có error “cannot find RHS” theo mặc định. Đây là lý do missing match nguy hiểm hơn duplicate: phép toán vẫn chạy với kết quả **không đầy đủ**.

### 7.2. Ba trạng thái tuyệt đối không được đánh đồng

| Trạng thái RHS | Giá trị/series | Khi `left / right` | Ý nghĩa vận hành |
| --- | --- | --- | --- |
| Có RHS = 100 | Sample float 100 | Có ratio | Dữ liệu có mặt |
| Có RHS = 0 | Sample float 0 | Có `+Inf` hoặc `NaN` tùy LHS | Lỗi mẫu số/traffic 0, không phải absent |
| Không có RHS | **Không có element** | LHS orphan biến mất | Thiếu chuỗi/mismatch/stale |
| Có RHS = NaN | Float NaN | Có thể lan NaN | Dữ liệu không hữu dụng/invalid |
| RHS stale | Không được chọn sau stale marker/lookback | LHS orphan biến mất | Vấn đề freshness/scrape |

Kết quả `+Inf`/`NaN` theo semantics float 0 **không phải lỗi cardinality**. Khi mẫu số 0, cần test/guard để dashboard không vẽ tỷ lệ vô hạn như một kết quả hợp lệ.

### 7.3. `bool` không tự sản xuất zero cho key thiếu

Ví dụ:

```promql
service_error_rate5m
> bool on (cluster, service)
group_left
service_request_rate5m
```

Với checkout có cặp, kết quả so sánh sẽ là `0` hoặc `1` (trong ví dụ `10>100` là false → 0). **Billing thiếu RHS vẫn không xuất hiện**. `bool` chỉ biến kết quả so sánh của **những cặp match hợp lệ** thành 0/1; nó **không** “outer join” tự tạo sample cho chuỗi không có cặp.

### 7.4. `absent()` không trả thiếu theo từng service một cách mặc định

```promql
absent(
  service_request_rate5m{
    cluster="prod"
  }
)
```

Nếu **bất kỳ service nào** trong selector còn series, `absent()` trả **empty vector**. Nó **không** sinh riêng một sample `billing=1` khi checkout vẫn có dữ liệu. Dùng `unless on(...)` với expected inventory để tìm keys thiếu, hoặc dùng `absent` cho **một selector đủ cụ thể** (ví dụ `service="billing"`) nếu biết danh sách service cần kiểm.

### 7.5. Giữ orphan ở phía trái để kiểm thử

```promql
service_error_rate5m
unless on (cluster, service)
service_request_rate5m
```

Kỳ vọng một sample:

```text
{cluster="prod",service="billing",code="500"} 2
```

`unless` là set difference: giữ LHS entries mà **không có khóa RHS**. Nó không làm phép chia và không thay đổi giá trị `2`. Nếu LHS có hai codes mà RHS missing, cả hai codes có thể được trả về; nên aggregate `group by` theo keys nếu chỉ cần một alert cho service.

### 7.6. Tìm RHS orphan khi LHS không có

```promql
service_request_rate5m
unless on (cluster, service)
service_error_rate5m
```

Trong dữ liệu bình thường, requests có thể tồn tại nhưng **không có errors** (metric lỗi bị exporter bỏ khi không có sự kiện). Điều này có thể hoàn toàn hợp lệ hoặc là mất instrumentation; phải xác định metric contract. Không page “LHS missing” mặc định khi không có lỗi HTTP 5xx là một trạng thái kinh doanh bình thường.

## 8. Không tìm thấy LHS: zero hợp lệ hay thiếu dữ liệu?

### 8.1. Một service không có lỗi có thể không export error series

Giả sử:
- `service_request_rate5m{cluster="prod",service="checkout"}=100`.
- Không có `service_error_rate5m` cho checkout vì exporter không xuất zero-series khi zero errors.

Nếu dashboard muốn **error ratio = 0** trong trường hợp **traffic >0 và đã xác thực instrumentation**, có thể bổ sung fallback zero từ **bên có key tồn tại**:

```promql
(
  sum by (cluster, service) (
    service_error_rate5m
  )
  or on (cluster, service)
  (
    0 * service_request_rate5m
  )
)
/
on (cluster, service)
(
  service_request_rate5m > 0
)
```

Để biểu thức trên hoạt động đúng:
- `service_request_rate5m` phải **duy nhất** theo `(cluster,service)`.
- `sum by (cluster,service)` của error series đã xác định tổng lỗi cho toàn service.
- `or on(...)` chỉ thêm zero khi **RHS có service** mà LHS chưa có error.
- Phép so sánh `> 0` (không `bool`) giữ giá trị request rate làm mẫu số và loại mẫu số không dương.
- Điều này **chỉ hợp lý** khi absence của error series thực sự có nghĩa **zero errors**, không phải exporter bị down/lost scrape.

### 8.2. Vì sao `or vector(0)` không phải zero-fill per-service?

```promql
service_error_rate5m
or vector(0)
```

`vector(0)` tạo **một chuỗi không có nhãn** với giá trị 0; không tạo một chuỗi cho `cluster=prod,service=billing`. Nếu input có nhiều services, output có thể chứa một global unlabeled zero, tạo dashboard không thể gắn đúng service. Cần fallback có nhãn từ **expected inventory/denominator**.

### 8.3. Vì sao zero-fill mọi missing RHS là nguy hiểm?

Giả sử lỗi billing = 2 req/s nhưng request denominator bị mất. Nếu ép RHS = 0, phép `2/0` ra `+Inf`; nếu ép numerator = 0 và denominator cũng vắng, có thể làm dashboard hiển thị 0 hoặc NaN tùy biểu thức, **che mất outage monitoring**.

**Quy tắc:** Chỉ fill zero cho thứ có semantic “zero khi vắng” đã được định nghĩa và kiểm thử. Với một phía cần thiết cho ratio/alert SLO, **missing data là tín hiệu chất lượng riêng**, không phải giá trị 0.

### 8.4. Kỳ vọng về `NaN` và `Inf`

Nếu mẫu số = 0:
- `positive / 0` → `+Inf` theo IEEE 754.
- `0 / 0` → `NaN`.
- Nếu không có series mẫu số → **không có output**.
- Nếu cần finite ratio, lọc `denominator > 0` (so sánh filter) và cảnh báo riêng denominator=0 khi có ý nghĩa bất thường.

Không dùng `clamp_min(denominator,1)` bừa bãi để biến “mẫu số nhỏ/zero” thành tỷ lệ giả mà không nêu giả định.

## 9. Duplicate do HA, job, cluster và nhãn `info`

### 9.1. HA replica khiến key logic trùng

Dữ liệu:
```text
service_request_rate5m{
  cluster="prod",service="checkout",prometheus_replica="a"
} 100
service_request_rate5m{
  cluster="prod",service="checkout",prometheus_replica="b"
} 100
```

Nếu muốn ghép theo `(cluster,service)`, đây là **hai RHS cùng khóa**. Nguyên nhân có thể là hai Prometheus replicas được query qua backend dài hạn chưa thực hiện HA dedup. Không “sửa” bằng cách chọn `group_right` hoặc xóa `prometheus_replica` trong cả hệ thống một cách mù quáng.

Cần phân biệt:
- **Replica metrics:** cùng workload được thu hai lần, cần dedup logic theo backend/canonical series identity.
- **Shards:** mỗi source có tập targets khác nhau, có thể cần tổng hợp khi đúng business semantics.
- **Distinct clusters:** hai hệ thống có cùng `service` nhưng giá trị độc lập; **giữ nhãn `cluster`**.
- **Duplicate scrape target:** hai jobs khác nhau cùng scrape một exporter; kiểm tra SD/relabeling.

### 9.2. Khi bỏ `cluster` gây cross-cluster match

```promql
service_error_rate5m
/
on (service)
group_left
service_request_rate5m
```

Nếu `service="checkout"` tồn tại ở `cluster="prod-eu"` và `"prod-us"`, RHS có hai chuỗi cùng `service` và phép toán có thể báo duplicate. Trường hợp một cluster thiếu RHS, nó có thể **ghép nhầm sang cluster khác** với cùng service nếu chỉ một candidate còn sống. Đây là **silent semantic error** nguy hiểm hơn lỗi duplicate.

**Sửa:** dùng khóa `on(cluster,service)` (thêm `namespace`, `environment`/`tenant` khi thực sự định danh) và test trường hợp hai clusters trùng service.

### 9.3. `job` và `instance` từ scrape có thể làm mất match

```text
service_error_rate5m{cluster="prod",service="checkout",job="app",instance="10.0.0.1:8080"} 10
service_request_rate5m{cluster="prod",service="checkout",job="recording",instance="prom-a:9090"} 100
```

Matching mặc định có thể không tìm cặp. `on(cluster,service)` thường phù hợp **nếu dữ liệu bên phải đã aggregate đúng thành một value mỗi service**. Nếu còn nhiều app instances bên trái/trái phải, cần chọn cardinality và aggregation có ý nghĩa, không chỉ bỏ `instance` cho mọi vector.

### 9.4. Info-metric enrichment: chọn đúng cardinality

Ví dụ:

```text
pod_cpu_usage_rate5m{cluster="prod",namespace="pay",pod="checkout-0",container="web"} 0.7
pod_info{cluster="prod",namespace="pay",pod="checkout-0",node="node-a"} 1
```

Enrichment:

```promql
pod_cpu_usage_rate5m
*
on (cluster, namespace, pod)
group_left(node)
pod_info
```

Nếu `pod_info` có một chuỗi duy nhất cho mỗi `(cluster,namespace,pod)`, output giữ `container="web"` và thêm `node="node-a"`. Giá trị `0.7 × 1 = 0.7`.

Nếu một Pod info metric được scrape bởi hai jobs/replicas, hoặc xuất cả `node-a` và `node-b` cho cùng Pod trong rollout/staleness overlap, RHS không còn duy nhất. **Không** dùng `sum by(pod,node)` làm “dedup” khi vẫn còn hai nodes theo key ghép `pod`.

### 9.5. Đảm bảo source info đúng ở từng timestamp

Kubernetes-style info metrics có thể có:
- Pod từng được schedule trên node A, sau đó Pod mới trùng tên/identity ở node B.
- Scrape/lifecycle stale markers chưa xuất hiện đúng lúc.
- Hai exporters/kube-state-metrics replicas cùng xuất series, khác nhãn `instance`.
- `uid`/`namespace` không được giữ khiến cùng pod name ở hai objects bị coi là một.

Với Pod metrics có `uid`, cân nhắc key `(cluster,namespace,pod,uid)` nếu đủ dữ liệu ở cả hai sides và phù hợp semantic identity. Không ghép hai Pods mới/cũ có cùng name nhưng khác UID trong dữ liệu cũ.

### 9.6. Chẩn đoán uniqueness info metrics

```promql
count by (cluster, namespace, pod) (
  pod_info
) > 1

count by (cluster, namespace, pod, node) (
  pod_info
)

count by (cluster, namespace, pod, instance, job) (
  pod_info
)
```

Nếu có duplicate, diff labels và metric values trước khi quyết định aggregation/dedup. Nhất là khi muốn `group_left(node)`, phải có **một node tin cậy** cho mỗi key theo timestamp.

## 10. Kiểm tra bên ghép thiếu bằng các toán tử tập hợp

### 10.1. `and`, `or`, `unless` không cộng hay chia giá trị

Với hai instant vectors:
- `A and on(keys) B`: giữ các phần tử của **A** có ít nhất một khóa tương ứng ở B; **giá trị từ A**.
- `A unless on(keys) B`: giữ các phần tử của **A** không tìm được khóa ở B; **giá trị từ A**.
- `A or on(keys) B`: giữ mọi phần tử A, rồi thêm các phần tử B có khóa **chưa có** trong A; không thực hiện số học.

Các operators này cho phép matching kiểu tồn tại ngay cả khi A/B có nhiều entries cho một key. **Không thêm `group_left` hay `group_right` vào `and/or/unless`**.

### 10.2. Kiểm tra hai chiều là bắt buộc

Muốn biết hai vectors có cùng keyset `(cluster,service)`:

```promql
group by (cluster, service) (
  service_error_rate5m
)
unless on (cluster, service)
group by (cluster, service) (
  service_request_rate5m
)
```

Nó trả các keys chỉ có phía trái. Đảo chiều:

```promql
group by (cluster, service) (
  service_request_rate5m
)
unless on (cluster, service)
group by (cluster, service) (
  service_error_rate5m
)
```

Tuy nhiên **không có lỗi requests** ở service nhiều khi là trạng thái bình thường. Vì vậy so hai keysets chỉ là chẩn đoán cấu trúc, không tự là alert. Cần data contract xác định bên nào bắt buộc có mặt.

### 10.3. Dùng nguồn expected inventory độc lập

Giả sử có metric inventory:

```text
service_expected{cluster="prod",service="checkout"} 1
service_expected{cluster="prod",service="billing"} 1
```

Để phát hiện một service không có request-rate series:

```promql
service_expected
unless on (cluster, service)
service_request_rate5m
```

Nếu billing bị mất phía RHS, output:

```text
{cluster="prod",service="billing"} 1
```

Điều quan trọng là `service_expected` phải do **nguồn inventory đáng tin** tạo ra, không xây dựng từ chính `service_request_rate5m` mất dữ liệu rồi dùng nó làm inventory; nếu cả hai cùng mất, phép kiểm không phát hiện được.

### 10.4. `group` là existence projection, không phải dedup giá trị

```promql
group by (cluster, service) (
  service_error_rate5m
)
```

`group by` trả 1 cho mỗi key group có ít nhất một sample, bất kể giá trị numeric của sample. Nó hữu ích để so **keysets**; không dùng làm phép tổng hợp lưu lượng vì sẽ mất giá trị gốc.

`count by(...)` phục vụ **cardinality test**, trong khi `group by(...)` phục vụ **presence test**. Hai phép này trả câu trả lời khác nhau, và bài kiểm thử tốt thường dùng cả hai.

### 10.5. Missing per-key khác `absent(metric)` toàn cục

```promql
absent(
  service_request_rate5m{cluster="prod",service="billing"}
)
```

Dùng selector đủ cụ thể thì `absent` có thể trả một series giá trị 1 khi billing không có sample. Nhưng:

```promql
absent(service_request_rate5m{cluster="prod"})
```

sẽ trả empty nếu checkout còn; **không tự enumerate mọi service bị thiếu**. Với danh sách services động, `unless on(...)` từ inventory là pattern thường phù hợp hơn.

### 10.6. `absent_over_time` xét cả cửa sổ

```promql
absent_over_time(
  service_request_rate5m{
    cluster="prod",
    service="billing"
  }[10m]
)
```

Hàm này trả 1 khi không có sample nào trong **cửa sổ 10 phút** cho selector. Nó không báo “service này không có sample ở đúng timestamp hiện tại” nếu vẫn có sample vài phút trước. Nếu cần kiểm tra một service/tenant inventory động, dùng các recordings và phép `unless` với cửa sổ thích hợp, không copy `absent_over_time` trên một metric rộng mà kỳ vọng per-service alert.

### 10.7. Zero-sample vẫn tính là “có mặt”

Nếu `service_request_rate5m{cluster="prod",service="billing"}=0`:
- `absent(...)` trả empty.
- `group by(cluster,service)(...)` trả 1.
- `service_expected unless ...` không trả billing.
- Phép chia ratio có thể `NaN/+Inf` nếu mẫu số 0.

Đây là lý do phải có **hai assertion độc lập**:
1. Presence: key có tồn tại hay không?
2. Numeric validity: giá trị có dương/hữu hạn/đúng semantics không?

## 11. Nhãn kết quả, collisions và kiểu mẫu cũng cần được kiểm thử

### 11.1. Kết quả toán tử không chỉ có value

Ví dụ enrichment:

```promql
pod_cpu_usage_rate5m
*
on (cluster, namespace, pod)
group_left(node)
pod_info
```

Expected output cần kiểm:
- `cluster="prod"`.
- `namespace="pay"`.
- `pod="checkout-0"`.
- `container="web"` (nhãn many-side).
- `node="node-a"` (nhãn được copy từ RHS one-side).
- Giá trị = 0.7 theo fixture.

Nếu node bị mất hoặc thành `node-b`, query có thể vẫn chạy nhưng **không còn đúng** để tính cost/placement/SLO.

### 11.2. `on` và `group_left(...)` có quy tắc nhãn

Ví dụ:

```promql
pod_cpu_usage_rate5m
*
on (cluster, namespace, pod)
group_left(node)
pod_info
```

`node` được copy từ phía one-side vì khai báo trong `group_left(node)`. Không ghi `on(cluster,namespace,pod,node) group_left(node)`: theo quy tắc PromQL, nhãn không được đồng thời ở cả hai danh sách `on` và `group_left`. Nếu phía trái đã có nhãn `node` mà không nhất quán với phía phải, cần xác định label contract trước khi enrich.

### 11.3. Kết quả có thể bị lỗi vì không duy nhất sau copying labels

Một phép matching có thể phát hiện “multiple matches for labels: grouping labels must ensure unique matches” khi nhiều pairs cho ra output không phân biệt được theo nhãn. Với `group_left`, không được giả định chỉ cần có modifier là có thể copy mọi nhãn tùy ý; uniqueness của one-side và uniqueness output là các ràng buộc cần được kiểm chứng.

### 11.4. `bool` thay đổi giá trị, không sửa cardinality

```promql
service_total_error_rate5m
> bool on (cluster, service)
service_request_rate5m
```

Khi **có một cặp hợp lệ**, output là 1 nếu điều kiện đúng, 0 nếu sai; nhưng phần tử không có match vẫn bị loại. Với phép so sánh giữa vectors, metric name và nhãn output khác nhau giữa `bool`, `on` và `group_right`; hãy assertions labels cùng numeric values.

### 11.5. Float và native histogram

Một số hệ hiện expose **native histogram samples**. Toán tử số học giữa histogram và float/histogram có quy tắc riêng; phép toán không hợp lệ có thể **loại phần tử** và đưa info/warn annotations thay vì một numeric ratio.

Với bài kiểm thử liên quan histogram:
- Biết input là float hay native histogram tại timestamp đó.
- Không dùng test fixture float rồi kết luận native histogram tương tự trong mọi toán tử.
- Kiểm tra API annotations/warnings/infos khi có.
- Đối với tỷ lệ lỗi, thường dùng `rate(..._count)` hoặc metrics float-derived đã chuẩn hóa nếu đúng instrumentation.

### 11.6. Các lỗi semantic mà test phải bắt

| Kết quả | Chạy không lỗi? | Có đúng không? |
| --- | --- | --- |
| Ratio 0.10 với nhãn đầy đủ | Có | Có nếu mẫu số đúng |
| Ratio 0.05 vì hai HA replicas bị `sum` | Có | **Sai** (đếm đôi denominator) |
| Ratio 0.10 nhưng mất nhãn `team` cần route | Có | Có thể sai |
| Checkout được ghép với denominator cluster khác | Có thể | **Sai** |
| Billing biến mất vì RHS missing | Có | **Không đầy đủ** |
| Câu ghép trả `many-to-many` error | Không | Phát hiện constraint |
| `bool` 0 cho match false | Có | Đúng |
| `bool` không ra sample cho missing match | Có | Đúng theo semantics |

**Tiêu chí kỹ thuật:** Một bài test chỉ assert `value` và bỏ qua `labels/cardinality/presence` sẽ không phát hiện nhiều lỗi quan trọng nhất của vector matching.

## 12. Unit test tích cực với `promtool test rules`

### 12.1. Cấu trúc cần biết

Prometheus cung cấp `promtool test rules <test.yml>` để chạy test fixtures **không cần tự mở một Prometheus Server**. File test có các fields:
- `rule_files`: các file recording/alerting rules để nạp.
- `evaluation_interval`: chu kỳ đánh giá.
- `tests[]`, `interval`, `input_series` và `values`.
- `promql_expr_test[]` với `expr`, `eval_time`, `exp_samples`.
- `alert_rule_test[]` với `alertname`, `eval_time`, `exp_alerts`.

`exp_samples` kiểm **tất cả samples** tại thời điểm kiểm thử, gồm labels và values. Để kiểm output rỗng, dùng `exp_samples: []` theo schema version hỗ trợ.

### 12.2. File recording rule ví dụ `join-rules.yml`

```yaml
groups:
  - name: service-matching
    interval: 1m
    rules:
      - record: app:http_error_ratio:by_code
        expr: |
          service_error_rate5m
          /
          on (cluster, service)
          group_left
          service_request_rate5m
```

**Đây là một đoạn file rule độc lập trong bài học, chưa được tạo/chạy ngoài thực tế**. Các input metrics là **đã tính sẵn**; trong hệ thật cần xử lý Counters và cửa sổ `rate` trước khi record ratio. Dùng `promtool check rules join-rules.yml` để kiểm syntax trước khi test; syntax pass không kiểm chứng uniqueness runtime.

### 12.3. File `join-rules.test.yml` với ba test cases

```yaml
rule_files:
  - join-rules.yml

evaluation_interval: 1m

tests:
  - name: happy-path-many-left-one-right
    interval: 1m
    input_series:
      - series: 'service_error_rate5m{cluster="prod",service="checkout",code="500"}'
        values: '10 10 10'
      - series: 'service_error_rate5m{cluster="prod",service="checkout",code="404"}'
        values: '4 4 4'
      - series: 'service_error_rate5m{cluster="prod",service="billing",code="500"}'
        values: '2 2 2'
      - series: 'service_request_rate5m{cluster="prod",service="checkout"}'
        values: '100 100 100'
      - series: 'service_request_rate5m{cluster="prod",service="billing"}'
        values: '50 50 50'

    promql_expr_test:
      - expr: app:http_error_ratio:by_code
        eval_time: 1m
        exp_samples:
          - labels: 'app:http_error_ratio:by_code{cluster="prod",service="checkout",code="500"}'
            value: 0.10
          - labels: 'app:http_error_ratio:by_code{cluster="prod",service="checkout",code="404"}'
            value: 0.04
          - labels: 'app:http_error_ratio:by_code{cluster="prod",service="billing",code="500"}'
            value: 0.04

  - name: missing-rhs-drops-only-orphan
    interval: 1m
    input_series:
      - series: 'service_error_rate5m{cluster="prod",service="checkout",code="500"}'
        values: '10 10 10'
      - series: 'service_error_rate5m{cluster="prod",service="billing",code="500"}'
        values: '2 2 2'
      - series: 'service_request_rate5m{cluster="prod",service="checkout"}'
        values: '100 100 100'

    promql_expr_test:
      - expr: app:http_error_ratio:by_code
        eval_time: 1m
        exp_samples:
          - labels: 'app:http_error_ratio:by_code{cluster="prod",service="checkout",code="500"}'
            value: 0.10

  - name: zero-numerator-is-not-absent
    interval: 1m
    input_series:
      - series: 'service_error_rate5m{cluster="prod",service="checkout",code="500"}'
        values: '0 0 0'
      - series: 'service_request_rate5m{cluster="prod",service="checkout"}'
        values: '100 100 100'

    promql_expr_test:
      - expr: app:http_error_ratio:by_code
        eval_time: 1m
        exp_samples:
          - labels: 'app:http_error_ratio:by_code{cluster="prod",service="checkout",code="500"}'
            value: 0
```

Test 1 xác minh **nhiều–một hợp lệ**. Test 2 xác minh **thiếu RHS làm billing biến mất theo semantics**, không gán zero giả. Test 3 xác minh **zero LHS là một sample hợp lệ**.

### 12.4. Cách người học chạy (trên môi trường được phép)

```bash
promtool check rules join-rules.yml
promtool test rules join-rules.test.yml
```

Giữ hai file cùng thư mục, hoặc sửa path `rule_files` tương ứng. `promtool` phải có version tương thích với PromQL/feature đang dùng; một file test pass không đảm bảo Prometheus production đang scrape đúng labels và không bị duplicates từ SD/federation/HA.

### 12.5. Test thiếu cả hai phía

Nếu muốn assert một query không có bất kỳ element nào, có thể dùng fixture không có `service_request_rate5m` và test:

```yaml
promql_expr_test:
  - expr: app:http_error_ratio:by_code
    eval_time: 1m
    exp_samples: []
```

Đây là **fragment bổ sung vào một case có input_series thích hợp**, không phải một test file độc lập. Khi `exp_samples: []`, test kiểm **vector rỗng** thay vì một sample zero. Đừng dùng expected 0 để đại diện empty.

### 12.6. Giới hạn của test khi chỉ dùng một timestamp

Một test ở `eval_time:1m` không đủ:
- Một source có thể mất ở phút 3 rồi quay lại phút 4.
- `stale` và lookback có thể khiến instant vector đổi theo thời điểm.
- Một duplicate từ rollout chỉ tồn tại trong 30 giây.
- HA replicas có timestamps lệch nhau.
- Recording rules có `for` và thứ tự evaluation khác nhau.

Cần test **nhiều timestamps và các fixture ranh giới** ở phần sau.

## 13. Negative test khi ghép gây lỗi evaluation

### 13.1. Không viết giả trường `exp_error` vào `promql_expr_test`

Trong schema unit test công khai của `promtool test rules`, `promql_expr_test` có `expr`, `eval_time` và `exp_samples`, **không có field `exp_error` như một cơ chế chuẩn để test một lỗi expected mà suite vẫn PASS**. Vì vậy:
- Dùng unit tests bình thường để chứng minh **đầu vào hợp lệ** và **kết quả mong đợi**.
- Dùng unit tests của **query chẩn đoán uniqueness** để kiểm duplicate fixture mà không chạy phép ghép lỗi.
- Dùng một harness/integration test **có PromQL engine và test data riêng**, kiểm HTTP API trả **evaluation error** khi cố tình chạy phép ghép sai.
- Nếu chọn chạy `promtool test rules` với fixture chứa recording rule bị lỗi, process có thể trả nonzero; **nonzero đó không nên được trình bày là PASS của bộ rule tests chính**.

### 13.2. Rule chẩn đoán duplicate khóa (không ghép)

Ví dụ file `duplicate-guard.rules.yml`:

```yaml
groups:
  - name: vector-match-guards
    interval: 1m
    rules:
      - alert: DuplicateRequestRateJoinKey
        expr: |
          count by (cluster, service) (
            service_request_rate5m
          ) > 1
        for: 0m
        labels:
          severity: warning
        annotations:
          summary: "Duplicate RHS key found"
```

Rule này không dùng arithmetic join, nên ngay cả khi RHS có duplicates, nó **có thể đánh giá và báo số lượng trùng**. `for: 0m` khiến cảnh báo chuyển firing ngay khi điều kiện đúng tại evaluation, còn `for:5m` có thể dùng ở production để giảm flapping sau khi hiểu vòng đời nguồn metrics.

### 13.3. Test duplicate detection như một positive assertion

Ví dụ file `duplicate-guard.test.yml`:

```yaml
rule_files:
  - duplicate-guard.rules.yml

evaluation_interval: 1m

tests:
  - name: duplicate-rhs-is-detected
    interval: 1m
    input_series:
      - series: 'service_request_rate5m{cluster="prod",service="checkout",source="a"}'
        values: '100 100 100'
      - series: 'service_request_rate5m{cluster="prod",service="checkout",source="b"}'
        values: '100 100 100'

    promql_expr_test:
      - expr: |
          count by (cluster, service) (
            service_request_rate5m
          ) > 1
        eval_time: 1m
        exp_samples:
          - labels: '{cluster="prod",service="checkout"}'
            value: 2

    alert_rule_test:
      - eval_time: 1m
        alertname: DuplicateRequestRateJoinKey
        exp_alerts:
          - exp_labels:
              cluster: prod
              service: checkout
              severity: warning
            exp_annotations:
              summary: "Duplicate RHS key found"
```

Lệnh minh họa:

```bash
promtool check rules duplicate-guard.rules.yml
promtool test rules duplicate-guard.test.yml
```

Kết quả kỳ vọng là **rule cảnh báo duplicate**, không phải các ratios 0.1. Với test này không nạp `join-rules.yml` vào `rule_files` vì recording rule join có thể fail trong cùng fixture trước khi assertion chẩn đoán được đánh giá.

### 13.4. Kiểm thử evaluation error qua Prometheus API

Trong **staging được phép**, có cùng fixture duplicate ở bộ dữ liệu thực của test Prometheus, thử một instant query:

```bash
curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode \
  'query=service_error_rate5m / on(cluster,service) group_left service_request_rate5m'
```

Kỳ vọng loại response (ví dụ minh họa, không phải captured output):

```json
{
  "status": "error",
  "errorType": "execution",
  "error": "found duplicate series for the match group ... matching labels must be unique ..."
}
```

API HTTP code thường thuộc **422 Unprocessable Entity** cho evaluation errors, nhưng chính xác status/message phải kiểm theo version. Bài test integration cần assert:
- `status="error"` chứ không có `status="success"`.
- `errorType` là loại evaluation phù hợp.
- Message có dấu hiệu uniqueness/matching và khóa cần điều tra.
- Không có ratio silently fabricated.
- Các queries uniqueness chẩn đoán trả dữ liệu đầy đủ.

**Lưu ý quan trọng:** `input_series` trong `promtool test rules` **không tự nạp dữ liệu vào một Prometheus đang chạy**. Để gọi API với fixture phải có một server test được cấp series tương ứng qua phương tiện hợp lệ (exporter/staging fixture/import pipeline đã được quản lý). Không gửi API query đến production rồi tuyên bố đã chạy negative test với dữ liệu chỉ nằm trên giấy.

### 13.5. Tránh kiểm tra thông báo lỗi quá cứng

Không assert toàn bộ chuỗi lỗi nguyên văn vì:
- Prometheus version thay đổi wording.
- Thứ tự liệt kê labelsets/series có thể thay đổi.
- Dấu ngoặc/key format khác theo engine/API.
- Lỗi có thể nêu “right-hand-side” hoặc “grouping labels must ensure unique matches” tùy phép.

Kiểm **lớp lỗi**, **tên khóa**, response type, và behavior failure; giữ exact error text trong diagnostics để người vận hành truy nguyên, nhưng đừng làm test brittle vì dấu câu.

### 13.6. Một bộ test tốt có hai luồng độc lập

```mermaid
flowchart TD
  CASE["Fixture cùng tập labels và samples"] --> GOOD["Valid matching fixture"]
  CASE --> BAD["Intentional duplicate fixture"]
  GOOD --> UNIT["promtool test rules: values, labels, cardinality"]
  BAD --> GUARD["promtool test rules: count by key > 1"]
  BAD --> API["Isolated PromQL API integration: expect execution error"]
  UNIT --> REVIEW["Correctness review"]
  GUARD --> REVIEW
  API --> REVIEW
```

**Nguyên tắc học thuật:** Không đánh đồng một **test pass** (bộ input hợp lệ cho expected output) với một **test mong đợi engine fail** vì invariant cardinality bị phá vỡ.

## 14. Kiểm thử theo thời gian: missing sample, stale và lookback

### 14.1. Một instant-vector là ảnh chụp tại một thời điểm

PromQL binary vector matching được thực hiện trên **những series hiện diện trong instant vector tại timestamp đang đánh giá**. Một service có RHS ở 10:00 nhưng mất ở 10:04 không được bảo đảm có cùng kết quả join tại cả hai thời điểm.

Điều này ảnh hưởng:
- `/api/v1/query?time=...`.
- Mỗi step của `/api/v1/query_range`.
- Các lần đánh giá `recording rules`/`alerting rules`.
- Unit tests dùng `eval_time:1m` và `eval_time:3m`.

Một join đúng ở T0 có thể rỗng ở T1, rồi lỗi duplicate ở T2 sau rollout. Vì vậy test một snapshot không đủ chứng minh pipeline ổn định.

### 14.2. `_` và `stale` trong `promtool` khác nhau

Tài liệu `promtool test rules` hỗ trợ input values:
- `_`: **missing sample** tại bước đó.
- `stale`: **staleness marker**; series được xem là không còn hiện diện trong instant-vector sau marker theo semantics engine.
- `1+0x3`: shorthand cho bốn sample cùng giá trị 1.

Mỗi dấu có ý nghĩa khác nhau:
- Nếu scrape tại một step bị thiếu **nhưng chưa có stale marker**, instant selector vẫn có thể chọn một sample trước đó trong lookback window.
- Khi có stale marker, instant selector không tiếp tục dùng sample trước marker như dữ liệu mới.
- `absent_over_time` có thể chưa trả 1 nếu vẫn còn sample hợp lệ trong cửa sổ quá khứ.

Không ghi một test kiểu “`_` nghĩa RHS lập tức biến mất” mà chưa xét lookback/staleness.

### 14.3. Mẫu temporal unit test

Ví dụ **một fragment `tests[]`** (không phải test file đầy đủ):

```yaml
- name: rhs-becomes-stale
  interval: 1m
  input_series:
    - series: 'join_lhs{cluster="prod",service="checkout"}'
      values: '10 10 10 10'
    - series: 'join_rhs{cluster="prod",service="checkout"}'
      values: '100 100 stale _'

  promql_expr_test:
    - expr: 'join_lhs / on(cluster,service) join_rhs'
      eval_time: 1m
      exp_samples:
        - labels: '{cluster="prod",service="checkout"}'
          value: 0.10

    - expr: 'join_lhs / on(cluster,service) join_rhs'
      eval_time: 2m
      exp_samples: []
```

Điểm kiểm thử: ở `1m` RHS hiện diện; ở `2m` RHS mang stale marker nên cặp match biến mất. Không tự suy một alert `for:5m` sẽ firing chỉ từ một lần missing; cần test alerting rule state riêng.

### 14.4. Thiếu một sample không nhất thiết mất instant-vector ngay

Fixture khác:

```yaml
- name: missing-scrape-without-explicit-stale
  interval: 1m
  input_series:
    - series: 'join_lhs{cluster="prod",service="checkout"}'
      values: '10 10 10 10'
    - series: 'join_rhs{cluster="prod",service="checkout"}'
      values: '100 100 _ _'
```

Ở `2m`, tùy lookback semantics và timestamp gần nhất, instant selector có thể vẫn thấy sample `100` từ `1m` (nếu chưa stale và trong lookback). **Đừng gán `exp_samples: []` một cách máy móc**. Trước khi chọn assertion, kiểm tra binary/version và `--query.lookback-delta` cũng như staleness behavior.

### 14.5. Query range có nhiều kết quả khác nhau theo step

Ví dụ nhận dữ liệu:
- 12:00: RHS có, ratio checkout = 0.1.
- 12:01: RHS có, ratio = 0.1.
- 12:02: RHS stale, checkout biến mất.
- 12:03: RHS vẫn thiếu, checkout biến mất.
- 12:04: RHS trở lại, checkout ratio = 0.1.

Grafana có thể vẽ một **khoảng trống**, nhưng khoảng trống có thể là **mismatch nhãn, stale, scrape outage hoặc explicit filter**, không nhất thiết business errors = 0. Test phải xem raw series per step và `up`/target availability.

### 14.6. Time alignment của `rate()` và recording rules

Nếu denominator là:

```promql
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

và numerator là:

```promql
sum by (cluster, service, code) (
  rate(http_errors_total[5m])
)
```

hai biểu thức cần được đánh giá tại **cùng query timestamp/step**. Một range selector có thể không đủ số samples để tính `rate()` ở bước đầu hoặc sau outage; lúc đó một phía rỗng dù raw Counter vẫn từng tồn tại. Không chỉ test raw `up` mà bỏ qua window requirements và rate counter-reset behavior.

### 14.7. Thử nghiệm với `offset` và `@` có chủ đích

`offset` và `@` có thể làm một phía lấy dữ liệu ở thời điểm khác:

```promql
service_error_rate5m
/
on (cluster, service)
service_request_rate5m offset 5m
```

Câu này **cố tình lệch thời gian**; một series đã bị đổi label/stale trong 5 phút có thể tạo match/mismatch khác. Không dùng `offset` như phương pháp “chữa” missing RHS mà không có mục đích phân tích so sánh quá khứ.

### 14.8. Test có high-cardinality churn

Nếu hàng nghìn Pods thay mới liên tục, các metrics có `pod`/`uid` có thể:
- Tồn tại cả Pod cũ/mới với cùng service key.
- Bị stale lệch thời gian giữa hai scrape jobs.
- Tạo duplicate transient đúng lúc recording rule evaluate.
- Làm một service có cardinality 1 vào ban ngày và 2 trong rollout.

Test nên có **rollout overlap fixture**, không chỉ steady state. Nếu lấy source `pod_info` để enrich, cân nhắc `uid` trong matching hoặc filter đúng owners/pod phase; xác định tính đúng đắn trước khi tối ưu query.

## 15. Property-based và metamorphic tests: kiểm bất biến của khóa

### 15.1. Định nghĩa invariants rõ ràng

Đối với tỷ lệ theo code của ví dụ:
- **I1 (RHS uniqueness):** với mọi `(cluster,service)`, RHS có tối đa một series trong tập được query.
- **I2 (LHS cardinality):** LHS có thể có nhiều code values cùng key nhưng không được trùng toàn bộ series identity.
- **I3 (Expected coverage):** một service có error rate mà không có request denominator phải được báo là missing data.
- **I4 (Correctness):** mọi output ratio đúng `numerator/denominator` khi denominator >0.
- **I5 (Isolation):** không ghép khác `cluster/namespace/tenant` khi business identity đòi tách.
- **I6 (Label preservation):** output giữ những nhãn cần cho dashboard/alert routing.
- **I7 (Version):** phép toán và sample types được binary/test engine hỗ trợ.

### 15.2. Metamorphic test 1 — Thêm nhãn ngoài key vào RHS

Fixture hợp lệ:

```text
request{cluster="prod",service="checkout",source="a"} 100
```

Thêm một series khác chỉ khác `source`:

```text
request{cluster="prod",service="checkout",source="b"} 100
```

Với `on(cluster,service) group_left`, kỳ vọng query lỗi uniqueness **dù các values bằng nhau**. Nếu query sau aggregation vẫn trả ratio không đổi, cần kiểm tra khả năng aggregation đã cố tình dedup hai sources và đúng semantics hay không.

### 15.3. Metamorphic test 2 — Đổi một label trong khóa

Đổi `cluster` của RHS từ `prod` thành `staging`, giữ service checkout. Với `on(cluster,service)`, kết quả checkout/prod phải **biến mất** hoặc được báo orphan, không được dùng denominator staging.

Nếu query vẫn trả ratio checkout/prod, kiểm tra đã vô tình viết `on(service)` hoặc bỏ `cluster` trong normalization chưa.

### 15.4. Metamorphic test 3 — Bỏ RHS của một khóa

Khi bỏ request denominator billing:
- Checkout outputs **không đổi**.
- Billing outputs biến mất khỏi arithmetic join.
- `service_error_rate5m unless on(cluster,service) service_request_rate5m` xuất hiện billing.
- `service_expected unless on(...) service_request_rate5m` xuất hiện billing (nếu inventory có).
- Các keys không bị thiếu vẫn giữ nguyên values/labels.

Một query biến mất **mọi services** khi chỉ một RHS mất có thể phản ánh aggregation/filter/`absent` sai phạm vi.

### 15.5. Metamorphic test 4 — Thêm một code ở phía many

Thêm:

```text
service_error_rate5m{cluster="prod",service="checkout",code="429"} 3
```

Với `group_left` và một RHS checkout 100:
- Có thêm một output code429 ratio 0.03.
- Các outputs code500/code404 không đổi.
- RHS uniqueness không thay đổi.
- Cardinality output tăng đúng 1, không nhân số series ở RHS.

Nếu query báo duplicate sau khi thêm một code, có thể **quên `group_left`** hoặc output-label collision do expression khác.

### 15.6. Metamorphic test 5 — Zero, NaN và denominator zero

Đưa lần lượt:
- Error code500 = 0, denominator 100 → result 0.
- Error code500 = 10, denominator 0 → result `+Inf` hoặc bị **filter** nếu có guard denominator>0.
- LHS missing, denominator 100 → default join không ra result cho key; fallback zero chỉ khi policy.
- LHS missing, RHS missing → không được tự sinh service key.
- Float NaN → kiểm tra chart/alert behavior và không coi NaN là absent.

Đặt expected outputs khác nhau, không gom tất cả về 0.

### 15.7. Metamorphic test 6 — Ngày triển khai nhiều sources

Trong một đợt rollout, giả định RHS thay từ một exporter sang hai exporters:
- Trước rollout: count by(key)=1, join thành công.
- Overlap: count=2, join lỗi (nếu không có dedup hợp lệ).
- Sau rollout: count=1, join phục hồi.

Một pipeline có phát hiện anomaly “RHS count>1” sẽ báo nguyên nhân tốt hơn chỉ nhìn rule failures. Test các cửa sổ timepoint trước/trong/sau rollout.

### 15.8. Không cần thư viện property-based mới để bắt lỗi cơ bản

Có thể triển khai ma trận invariants bằng:
- `promtool test rules` cho positive fixtures, zero/missing/timepoint.
- Test runner/harness đơn giản đọc API cho negative fixtures trong **staging test TSDB**.
- CI assertion về expected labels/count/errorType.
- PromQL guard alerts chạy trên dữ liệu thực có expected inventory.

Chọn công cụ phù hợp quy định; **không chạy Python/Gradle hay tạo test runner trong nhiệm vụ worker STEP 4**. Bài học chỉ định nghĩa test methodology để người học/Prime thực hiện ở các giai đoạn kiểm thử riêng.

## 16. Guardrail trong recording/alerting rules

### 16.1. Tách rule chẩn đoán khỏi rule nghiệp vụ

Nếu recording rule chính:

```promql
service_error_rate5m
/
on (cluster, service)
group_left
service_request_rate5m
```

bị duplicate RHS và **không evaluate được**, một alert phụ thuộc **cùng biểu thức lỗi** cũng có thể không sinh series. Vì vậy guard độc lập phải dùng những biểu thức **không cần join** để kiểm invariant đầu vào.

### 16.2. Alert duplicate bên “one”

```yaml
groups:
  - name: vector-matching-data-integrity
    interval: 1m
    rules:
      - alert: DuplicateRequestRateJoinKey
        expr: |
          count by (cluster, service) (
            service_request_rate5m
          ) > 1
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Trùng khóa denominator: {{ $labels.cluster }}/{{ $labels.service }}"
          description: >-
            RHS service_request_rate5m có hơn một chuỗi
            cho cùng (cluster,service). Kiểm tra job,
            instance, replica, target discovery và aggregation.
```

**`for:5m` chỉ là ví dụ**: duplicate ngắn trong rollout có thể hết trước 5m và không firing, nhưng rule nghiệp vụ vẫn có thể fail trong khoảng đó. Nếu yêu cầu SLO cần phát hiện ngay duplicate transient, điều chỉnh rule/evaluation/monitoring theo policy và chấp nhận noise.

### 16.3. Alert expected service thiếu denominator

Giả sử `service_expected` là inventory metric độc lập:

```yaml
groups:
  - name: service-metrics-coverage
    interval: 1m
    rules:
      - alert: ExpectedServiceRequestRateMissing
        expr: |
          service_expected
          unless on (cluster, service)
          service_request_rate5m
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Mất denominator: {{ $labels.cluster }}/{{ $labels.service }}"
          description: >-
            Inventory vẫn có service nhưng không có
            service_request_rate5m tương ứng.
            Kiểm tra scrape, relabeling, stale và rate window.
```

Nếu `service_expected` cũng mất do cùng một failure domain, alert này **có thể không firing**. Cần external observer/`up`/inventory health. Không dùng chính denominator làm nguồn tạo `service_expected` rồi xem đây là phát hiện độc lập.

### 16.4. Check zero denominator khác missing

```promql
service_request_rate5m == 0

service_expected
unless on (cluster, service)
service_request_rate5m
```

Hai biểu thức trả hai loại bất thường khác nhau:
- `==0`: sample **có mặt** và value zero.
- `unless`: sample **không có mặt** theo key.

Một service không có traffic trong giờ đêm có thể cho denominator=0 hoàn toàn hợp lệ. Chỉ page khi kết hợp business expectation (traffic>0 theo giờ/region, synthetic checks hay SLO).

### 16.5. Guard riêng cho recording rule bị lỗi

Có thể theo dõi (cần đối chiếu version):
- `prometheus_rule_evaluation_failures_total`: evaluation failures.
- `prometheus_rule_group_iterations_missed_total`: missed evaluations.
- `prometheus_rule_group_last_duration_seconds`: rule group runtime.
- `prometheus_rule_group_interval_seconds`: configured interval.
- `/api/v1/rules`: rule state, last error/health khi có.

Đặt rule diagnostics ở một monitoring path đủ độc lập. Nếu **cùng Prometheus** bị quá tải/query engine lỗi, chính alert rules giám sát nó có thể không được evaluate; theo dõi server qua **HA replica/external Prometheus**.

### 16.6. Cách giảm duplicate có điều kiện

Có thể tạo recording rule chuẩn hóa, chẳng hạn:

```promql
max by (cluster, service) (
  service_request_rate5m
)
```

**Chỉ hợp lý** nếu data contract đã chứng minh nhiều series là replicas của **cùng logical metric**; nếu thực ra hai instances phục vụ traffic khác nhau, `max` làm mất tổng. Nếu cùng một service có hai regions mà không có `region` trong key, aggregation này có thể che cả một failure domain.

Một lựa chọn khác:

```promql
sum by (cluster, service) (
  service_request_rate5m
)
```

chỉ đúng nếu data source là **những phần độc lập cần cộng**, không phải HA duplicates. Chọn aggregation theo semantic test; đừng dùng aggregation làm “công cụ ép PromQL hết báo lỗi” không cần hiểu.

### 16.7. Test nhãn output khi dùng recording rules

Nếu source expression ra labels `cluster,service,code`, recording rule:

```yaml
- record: app:http_error_ratio:by_code
  expr: |
    service_error_rate5m
    /
    on (cluster, service)
    group_left
    service_request_rate5m
```

phải được test đầy đủ `exp_samples.labels`. Các alert downstream route bằng `service`/`team`/`cluster` cần xác nhận những nhãn này thực sự tồn tại sau recording và không bị rule labels override sai.

### 16.8. Không gộp guard data-quality và symptom vào một biểu thức khó debug

Tránh một alert expression duy nhất vừa kiểm duplicate, vừa fallback zero, vừa chia, vừa giữ stale samples, vừa đánh giá SLO. Nên tách:
1. **Input source health**.
2. **Uniqueness per key**.
3. **Expected-key coverage**.
4. **Numeric ratio/business SLO**.

Khi một tầng lỗi, người trực có thể biết vì sao thay vì chỉ thấy “No data”.

## 17. Nhìn kết quả qua HTTP API và Grafana để không nhầm lỗi với No data

### 17.1. Query thành công nhưng empty vector

Một instant query không có cặp match có thể trả **HTTP 200** với dữ liệu dạng:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

Đây là **ví dụ rút gọn**, không phải response capture từ production. Nó nghĩa PromQL được evaluate thành **một vector rỗng**, không nhất thiết target down. Cần phân biệt:
- Không có key chung theo `on/ignoring`.
- Một phía biến mất/stale.
- Filter trước/sau join loại tất cả values.
- Query evaluation timestamp nằm ngoài retention hoặc không có series.
- Type/operator loại histogram elements (có thể kèm annotations).

### 17.2. Lỗi matching là evaluation error, không phải một vector rỗng

Khi duplicate one-side vi phạm cardinality, HTTP API có thể trả:

```json
{
  "status": "error",
  "errorType": "execution",
  "error": "found duplicate series for the match group ... many-to-many matching not allowed ..."
}
```

Ở Prometheus HTTP API, lỗi evaluation thường dùng mã **422**, nhưng exact code/string tùy phiên bản và lớp gateway. Cần ghi cả **HTTP status**, `status` JSON, `errorType`, `error` và expression. Một reverse proxy có thể trả 502/504 do upstream; đó không phải tự động là duplicate matching.

### 17.3. Cách kiểm tra một timestamp cụ thể

```bash
curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=service_error_rate5m / on(cluster,service) group_left service_request_rate5m' \
  --data-urlencode 'time=2026-12-06T08:00:00Z'
```

Timestamp chỉ minh họa. Dùng endpoint staging được phép, có HTTPS/auth nếu listener yêu cầu. Nếu query chạy ở thời điểm nằm ngoài retention sẽ trả empty và không chứng minh join lỗi. Để debug production, lấy timestamp từ Grafana panel thật (UTC/timezone) và đừng chọn ngẫu nhiên.

### 17.4. Kiểm hai input vectors tại **cùng một time**

```bash
curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=service_error_rate5m' \
  --data-urlencode 'time=2026-12-06T08:00:00Z'

curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=service_request_rate5m' \
  --data-urlencode 'time=2026-12-06T08:00:00Z'
```

So labels nguồn, values, số series và timestamps. Nếu ở hai times khác nhau, sự khác biệt có thể do deployment/staleness; không thể kết luận key overlap chỉ từ một screenshot mỗi bên.

### 17.5. Dùng API và `stats=all` cho dữ liệu lớn

```bash
curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=count by(cluster,service) (service_request_rate5m) > 1' \
  --data-urlencode 'stats=all'
```

`stats=all` có thể cung cấp query timings/samples theo version. Dùng khi cần đo query cost/để kiểm debug, không bật mọi lần refresh. Một query cardinality rộng có thể vẫn nặng khi dataset lớn; lọc `cluster`/`namespace` phù hợp.

### 17.6. Grafana cần xem raw query response

Khi Grafana báo **No data**:
1. Mở Query Inspector/Explore với identity được cấp quyền.
2. Xác minh datasource thực (Prometheus Server hay Mimir/Thanos).
3. Xem query expression, time range, step và response.
4. Kiểm `result: []` (evaluation success) hay `status: error` (evaluation failure).
5. Nếu query trả 200 + result rỗng, kiểm raw LHS/RHS và `unless`.
6. Nếu query báo uniqueness, kiểm labelset phía one với `count by(...) > 1`.
7. Nếu Grafana trả 502/504 do proxy, xem upstream/network/timeouts trước khi quy lỗi PromQL.

**Không** gọi một rule lỗi many-to-many là “thiếu metric” khi API đã trả evaluation error; hai tình huống cần runbook khác nhau.

### 17.7. Rule status và Prometheus metrics

Với recording/alerting rules, xem:
- `/api/v1/rules`: trạng thái/lastError/health khi có.
- `prometheus_rule_evaluation_failures_total`: đếm lỗi evaluate.
- `prometheus_rule_group_last_duration_seconds`: thời gian đánh giá.
- `prometheus_rule_group_iterations_missed_total`: missed evaluation.
- `/api/v1/alerts`: trạng thái alert khi có.

Nếu một recording rule không sinh output vì missing RHS, engine vẫn có thể **đánh giá thành công** (empty result), không nhất thiết tăng evaluation failures. Guard **presence** vì vậy cần độc lập với guard **error**.

### 17.8. Experimental fill modifiers không phải “mẹo mặc định”

Tài liệu Prometheus phiên bản mới mô tả **experimental** `fill`, `fill_left` và `fill_right` sau khi bật `--enable-feature=promql-binop-fill-modifiers`. Ví dụ nguyên lý:

```promql
left_metric
/
on (cluster, service)
fill_right(1)
right_metric
```

Điều này có thể bù sample float **khi một phía không có match**, nhưng:
- Cú pháp/tính năng **không mặc định** và có thể không tồn tại trong phiên bản đang dùng.
- Nó **không sửa khóa trùng** hoặc tạo key bị thiếu ở **cả hai phía**.
- Khi `group_left/right` copy nhãn từ one-side bị thiếu, nhãn đó không thể tự xuất hiện từ hư không.
- Giá trị default (ở đây 1) là **quyết định ngữ nghĩa**, có thể làm ratio sai nghiêm trọng nếu mẫu số vốn phải có thật.
- Fill modifiers không dùng cho `and/or/unless`.

Bài học ưu tiên dạy **phát hiện và kiểm thử missing**, không khuyến nghị bật experimental feature để che mất lỗi dữ liệu.

## 18. Case study: rollout hai exporters gây duplicate, rồi thiếu denominator

### 18.1. Kiến trúc giả định

Một service `checkout` có:
- `service_error_rate5m` theo `cluster,service,code`.
- `service_request_rate5m` theo `cluster,service`.
- Recording rule `app:http_error_ratio:by_code` dùng `group_left`.
- Grafana panel hiển thị ratio và alert SLO dựa trên recording series.

Giai đoạn rollout exporter:
- T0: chỉ exporter A xuất request rate.
- T1: exporter B được chạy song song, cả A/B xuất cùng logical request rate với nhãn `source` khác nhau.
- T2: A được gỡ, B tiếp tục hoạt động.
- T3: B bị lỗi scrape và RHS biến mất.

### 18.2. Bảng biến cố

| Thời điểm | RHS cho checkout | `count by(cluster,service)` | Kết quả join | Guard nên phát hiện |
| --- | --- | ---: | --- | --- |
| T0 | A = 100 | 1 | 0.10 / 0.04 | Không duplicate |
| T1 | A = 100, B = 100 | 2 | **Evaluation error** | Duplicate join key |
| T2 | B = 100 | 1 | 0.10 / 0.04 | Hết duplicate |
| T3 | Không có sample | Không có series | **Empty** cho checkout | Expected denominator missing |

Đây là dữ liệu **giả định**. Một time range có thể có overlap/stale subtleties; không suy một timestamp đơn lẻ đại diện cả giai đoạn.

### 18.3. Ba cách “chữa” sai

1. **`sum by(cluster,service)` trên RHS:** tại T1 thành 200, ratio 0.05 thay vì 0.10 → **double-count**.
2. **`or vector(0)` trên ratio:** không sinh service-key 0 có nhãn; có thể thêm một global zero lạ vào Grafana.
3. **Xóa `cluster` khỏi `on` để dễ match:** có thể ghép checkout prod với checkout staging khi prod mất RHS.

### 18.4. Quy trình sửa

1. Tách metrics nguồn A/B theo `source` và xem chúng thực sự đo cùng logical workload hay hai traffic partitions.
2. Nếu là replica duplicates, sửa scrape/discovery/dedup architecture hoặc chọn canonical series với policy rõ.
3. Nếu là traffic partitions, aggregate đúng bằng sum sau khi bảo đảm không trùng traffic.
4. Kiểm tra uniqueness `count by(cluster,service)` trước và sau.
5. Kiểm tra coverage từ `service_expected` trước khi chốt ratio.
6. Chạy lại positive fixtures và isolated negative tests trong staging.
7. Kiểm tra recording rule output labels, expected numeric ratios, Grafana panel và alert routing.
8. Monitor rollout theo timestamp để không bỏ lỡ transient duplicate ở T1.

### 18.5. Tiêu chí phục hồi

- RHS có **một canonical value mỗi key**, đúng theo data contract.
- Nếu có errors/requests phù hợp, ratio numerically correct.
- Không có silent cross-cluster matches hoặc series biến mất không được báo.
- Duplicate guard không firing trong trạng thái ổn định, missing guard có expected coverage.
- Rule evaluation failures về baseline.
- Grafana query trả success và series đầy đủ, không phải ratios đã bị double-count.
- Có bằng chứng test/rules theo từng giai đoạn rollout và owner cho source metrics.

## 19. Runbook 16 bước khi ghép vector báo lỗi hoặc mất kết quả

### 19.1. Chuỗi xử lý tiêu chuẩn

1. **Ghi biểu thức nguyên vẹn:** Toàn bộ LHS, RHS, `on/ignoring`, `group_left/right`, toán tử.
2. **Xác định triệu chứng:** HTTP evaluation error hay result rỗng hay value sai?
3. **Lấy thời điểm:** Query timestamp, range step, scrape interval, lookback, rollout time.
4. **Xác nhận query owner:** Local Prometheus hay Mimir/Thanos/query frontend, version, feature flags.
5. **Chạy raw LHS ở đúng timestamp:** Số series, nhãn, giá trị; không chỉ nhìn `sum`.
6. **Chạy raw RHS ở đúng timestamp:** Chỉ rõ phía dự kiến “one”.
7. **Định nghĩa match key:** Danh sách label names và semantic identity, bao gồm cluster/namespace/tenant nếu cần.
8. **Đo uniqueness:** `count by(keys)` mỗi phía, tập trung vào one-side.
9. **Chẩn đoán source duplicates:** `job`, `instance`, `source`, `replica`, SD/relabeling/HA/shards.
10. **Tìm orphan keys:** `LHS unless on(keys) RHS` và chiều ngược lại; inventory độc lập.
11. **Kiểm tra zero/stale:** Value=0, NaN/Inf, missing sample, stale marker/rate window.
12. **Xác minh modifiers:** `on` vs `ignoring`, `group_left` vs `group_right`, copied labels và type semantics.
13. **Chọn sửa đúng nghĩa:** Normalize labels, canonicalize source, dedup HA, aggregate partitions theo business data contract.
14. **Kiểm thử:** Positive/negative/promtool fixtures, temporal/metamorphic cases và API errors.
15. **Triển khai có kiểm soát:** Canary recording rule, dashboards, alert routing, rollback.
16. **Nghiệm thu:** Rule health, result cardinality/value/labels/presence, no double count, no data loss, owner.

### 19.2. Nhánh A — Evaluation error “many-to-many”

**Dấu hiệu:** API `status:error`, thông báo duplicate series/matching labels, recording rule lastError.

**Hành động:** Xác định bên “one”, `count by(keys) >1`, diff labels, kiểm tra HA duplicate hay nhiều sources độc lập. **Không** đổi sang `group_left`/`group_right` mù quáng; nếu RHS vẫn nhiều, lỗi còn.

### 19.3. Nhánh B — Không có error, Grafana No data

**Dấu hiệu:** API `status:success` nhưng `data.result=[]`, metrics nguồn một phía thiếu/mismatch/stale.

**Hành động:** So raw labels, `unless on(keys)`, `up` và expected inventory, `rate` window, timestamp. Chỉ zero-fill khi data contract cho phép. Không coi mọi No data là zero.

### 19.4. Nhánh C — Có kết quả nhưng ratio sai

**Dấu hiệu:** Sau `sum by(...)` query không lỗi, ratio nhỏ bất thường (ví dụ đúng 0.10 → 0.05).

**Hành động:** Kiểm tra RHS replicas, double count, source identity và aggregation semantics. So raw values per `source/replica`, không chỉ group result. Có thể cần backend HA dedup hoặc canonical writer.

### 19.5. Nhánh D — Mất service chỉ khi rollout

**Dấu hiệu:** Rule lỗi trong vài phút sau update, sau đó tự hết; `count by(keys)` đôi lúc lên 2.

**Hành động:** Kiểm tra overlap sources, stale markers, scrape intervals và labels mới. Tạo temporal tests và remediation tránh double exposure trong rollout. Không chỉ tăng alert `for` để ẩn lỗi calculation.

### 19.6. Nhánh E — Nhãn owner/team biến mất sau enrichment

**Dấu hiệu:** Ratio value đúng nhưng alert route nhầm team; label `team` không còn.

**Hành động:** Kiểm `group_left(team)` và RHS uniqueness, biết nhãn đến từ one-side; nếu RHS không có `team`, không thể copy. Có thể cần info metric canonical hoặc recording rule join riêng, test output labels.

### 19.7. Nhánh F — `bool` trả empty thay vì 0

**Dấu hiệu:** Biểu thức `A > bool on(keys) B` không có sample khi B thiếu.

**Hành động:** Đây là semantics bình thường; dùng guard missing-data hoặc fallback explicit theo data contract. Không chuyển sang `bool` và kỳ vọng outer join.

### 19.8. Nhánh G — Native histogram sample bị loại

**Dấu hiệu:** Một số elements rơi khỏi output dù LHS/RHS key có mặt; API có info/warnings về binary operator và sample types.

**Hành động:** Kiểm tra float/native histogram, toán tử tương thích, chọn float-derived metrics cho phép chia khi hợp lý. Không vội sửa `on(...)` nếu key đúng mà type không hỗ trợ.

### 19.9. Những việc không nên làm

- Xóa nhãn `cluster`, `namespace`, `tenant` chỉ để query match nhiều hơn.
- Chọn `sum` trên HA duplicates khi phải dedup.
- Dùng `max` để che hai traffic partitions khác nhau.
- Gán default zero cho denominator missing nhưng coi đó là healthy.
- Bỏ `count by` uniqueness check sau khi đã có `group_left`.
- Dùng `exp_samples: []` để “test” một negative evaluation error; empty vector là kết quả hợp lệ khác với lỗi.
- Giải thích `HTTP 422` từ proxy là cardinality error khi chưa đọc JSON `errorType`.
- Sửa nhãn metrics gốc trên production không có migration/rollback.
- Xóa TSDB/WAL/PVC để giải quyết lỗi ghép vector — đây là lỗi query/data model, không phải yêu cầu xóa dữ liệu.
- Chỉ test một timestamp rồi cho rằng rollout/HA time overlap luôn an toàn.

## 20. Lab kiểm thử an toàn trong staging

### 20.1. Điều kiện tiền kiểm

Người học cần:
- Bản `promtool` tương thích Prometheus target.
- Quyền tạo **file test riêng** trong môi trường bài lab; **không** chỉnh rule production.
- Hai file mẫu `join-rules.yml` và `join-rules.test.yml` ở ``12`.
- Hai file mẫu `duplicate-guard.rules.yml` và `duplicate-guard.test.yml` ở ``13`.
- Nếu muốn negative HTTP integration, một Prometheus **staging riêng** có test exporter/corpus tương ứng, đã được phê duyệt.
- Quyền quan sát raw input series và alerts/recording rules trên staging.

**Trong nhiệm vụ viết bài này, không tạo các file lab riêng, không chạy promtool, không gọi API hay thay đổi Prometheus.** Tất cả kết quả sau là **kỳ vọng**; học viên cần tự thực hiện trên môi trường được cấp quyền.

### 20.2. Bước 1 — Xác nhận version và syntax

```bash
promtool --version
promtool check rules join-rules.yml
promtool check rules duplicate-guard.rules.yml
```

Kiểm tra hai rule files có cú pháp hợp lệ. Kết quả `check rules` không chứng minh cardinality uniqueness khi query chạy.

### 20.3. Bước 2 — Chạy positive unit tests

```bash
promtool test rules join-rules.test.yml
```

Kỳ vọng:
- Case happy path có **3 samples**, đúng labels/ratios.
- Case missing RHS có **1 sample checkout**, billing bị loại.
- Case zero numerator có **1 sample giá trị 0**, không empty.
- Các expected labels đúng với tên recording rule.

Nếu suite fail, đọc stdout/stderr và xác minh test files được đặt cùng thư mục, version, fixture labels, test evaluation time. **Không sửa `exp_samples` chỉ để “cho xanh”** mà bỏ qua semantics.

### 20.4. Bước 3 — Chạy guard duplicate tests

```bash
promtool test rules duplicate-guard.test.yml
```

Kỳ vọng guard `count by(cluster,service) >1` trả sample value `2` và alert `DuplicateRequestRateJoinKey` firing theo fixture. Điều này cho thấy **guard chẩn đoán được duplicate**, chưa chứng minh engine đã được thử lỗi negative qua join.

### 20.5. Bước 4 — Kiểm tra điều kiện missing RHS

Trong một test corpus khác, bỏ denominator của billing. Kiểm:
- Bên trái còn billing error-rate series.
- Bên phải không có billing request-rate series.
- `A / on(...) group_left B` không trả billing.
- `A unless on(...) B` trả billing orphan.
- Nếu có `service_expected`, `service_expected unless on(...) B` trả billing.

Ghi rõ: **missing RHS không tự sinh PromQL evaluation error**.

### 20.6. Bước 5 — Kiểm tra duplicate RHS ở môi trường riêng

Nếu có server test đã nạp fixture:
1. Cho RHS checkout có hai series chỉ khác `source=a/b`.
2. Kiểm `count by(cluster,service)(RHS) >1` trả value 2.
3. Query `A / on(cluster,service) group_left B`.
4. Xác nhận API `status:error`, `errorType:execution` hoặc loại lỗi tương ứng theo version.
5. Không mong đợi một ratio “được chọn ngẫu nhiên”.
6. Khôi phục nguồn canonical test và xác minh query chạy.

Bước này **không thể được coi là đã chạy** chỉ từ file `promtool input_series`; cần test TSDB thực hoặc harness tương đương. Không tạo duplicate trên production để thử.

### 20.7. Bước 6 — Kiểm tra label collision

Với fixture enrichment `pod_cpu_usage_rate5m * on(cluster,namespace,pod) group_left(node) pod_info`:
- Chỉ một `pod_info`/key → output giữ container, thêm node đúng.
- Hai `pod_info` cùng key nhưng khác `source` hoặc `node` → reject hoặc cần chuẩn hóa one-side.
- Một Pod không có `pod_info` → output Pod đó biến mất.
- Nếu lỡ bỏ `cluster`, không được xuất hiện Pod từ cluster khác.

Test output **labels** là bắt buộc, vì nhận một value đúng mà `node/team` sai vẫn nguy hiểm.

### 20.8. Bước 7 — Test `bool` và missing

Cho có cặp checkout nhưng không có RHS billing. Query `A > bool on(...) group_left B`. Kỳ vọng:
- Checkout trả 0/1 theo so sánh sample values.
- Billing missing **không tự trả 0**.
- Nhiều RHS cùng khóa vẫn có thể gây matching error.

Không dùng `bool` để thay một missing-data detector.

### 20.9. Bước 8 — Test zero, NaN và denominator=0

Xây ba fixtures phân biệt:
- LHS = 0, RHS = 100 → zero.
- LHS = 10, RHS = 0 → positive infinity theo phép chia (hoặc bị filter nếu expression có RHS>0).
- LHS present, RHS absent → no output.

Nếu kết quả đều trở thành 0, cần review fallback/clamp/filter và data contract.

### 20.10. Bước 9 — Test timepoint/staleness

Dùng `stale` và `_` tại các `eval_time` khác nhau:
- Tại timestamp RHS có sample → join có output.
- Tại timestamp RHS có stale marker → output mất.
- Tại timestamp RHS thiếu một scrape nhưng chưa stale → có thể còn sample trong lookback.
- Khi RHS trở lại với nhãn mới → có thể mismatch/duplicate transient.

Ghi version/`--query.lookback-delta` và thời điểm đánh giá.

### 20.11. Bước 10 — Test HA và nhiều clusters

Kịch bản:
- Cùng service tồn tại ở prod-eu và prod-us.
- Hai remote-write HA replicas tạo cùng logical series.
- Một service ở prod-eu thiếu denominator.

Kỳ vọng:
- Không ghép cross-cluster vì khóa chứa `cluster`.
- Duplicate HA được chẩn đoán và xử lý theo canonicalization policy.
- Missing prod-eu không được âm thầm ghép sang prod-us.
- Không double-count sau aggregation.

### 20.12. Bước 11 — Test recording/alerting downstream

Sau khi data inputs hợp lệ:
- Recording rule `app:http_error_ratio:by_code` có đúng 3 output labels/values.
- Duplicate guard và missing guard hoạt động độc lập.
- Khi join lỗi, rule evaluation failures được giám sát.
- Khi join hợp lệ nhưng một service thiếu, missing guard firing theo policy.
- Grafana panel/query không ghi đè `No data` thành “healthy 0”.
- Downstream alert labels `cluster/service/team` đúng route.

### 20.13. Bước 12 — Lưu bằng chứng, rollback và nghiệm thu

```text
TEST_ID:
PROMETHEUS_VERSION:
PROMTOOL_VERSION:
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
MATCH_EXPRESSION:
MATCH_KEY:
INTENDED_CARDINALITY: 1:1 | N:1 | 1:N
LHS_LABELSETS_AND_COUNTS:
RHS_LABELSETS_AND_COUNTS:
EXPECTED_OUTPUT_LABELS/VALUES/COUNT:
OBSERVED_OUTPUT_LABELS/VALUES/COUNT:
MISSING_LHS_AND_RHS_CASES:
DUPLICATE_RIGHT_AND_LEFT_CASES:
API_HTTP_STATUS / ERROR_TYPE:
STALE_LOOKBACK_TIMESTAMPS:
ZERO_NAN_INF_CASES:
HA_REPLICA_AND_CLUSTER_ISOLATION:
RULE/ALERT_HEALTH:
DOUBLE_COUNT_CHECK:
GRAFANA_QUERY_INSPECTOR:
UNRUN_CASES: NOT_RUN (with reason)
VERDICT: PASS | NEEDS_FIX | INSUFFICIENT_DATA
OWNER / ROLLBACK / UTC_TIME:
```

Một suite chỉ PASS nếu có **bằng chứng test ở môi trường được phép**. Nếu chưa có isolated negative harness, ghi `NOT_RUN` cho case evaluation error thay vì tuyên bố PASS.

### 20.14. Ma trận kết quả theo mục đích

| Nhóm test | Điều gì bắt buộc đúng? | Dạng bằng chứng |
| --- | --- | --- |
| Syntax | Rule parse thành công | `promtool check rules` output |
| Validity | Labels/value/count chính xác | `promtool test rules` |
| Uniqueness | RHS `count by(key)≤1` khi cần | PromQL/table/guard |
| Duplicate fail | Nhiều one-side → evaluation error | Isolated API/harness |
| Missing coverage | LHS orphan được báo | `unless`/inventory |
| Zero numeric | 0 khác empty/NaN/Inf | Positive fixtures |
| Temporal | Stale/missing/scrape gap đúng | Multiple `eval_time` |
| HA isolation | Không trùng/double-count/cross-cluster | Labels + values theo cluster/replica |
| Downstream | Rules/Grafana/alerts đúng | API/rule health và visual check |
| Recovery | Hết lỗi mà không che mất dữ liệu | Before/after, owner, rollback |

## 21. Bài tập tình huống có đáp án

Mọi số liệu dưới đây là **giả định**, không phải dữ liệu đã thu từ hệ đang vận hành.

### Bài 1 — Một service, nhiều HTTP codes

LHS có checkout/code500 = 10, checkout/code404 = 4; RHS checkout = 100. Viết phép ghép cho tỷ lệ theo code.

**Đáp án:** `service_error_rate5m / on(cluster,service) group_left service_request_rate5m`. Checkout/code500 = 0.10 và code404 = 0.04. Phía RHS phải duy nhất theo `(cluster,service)`.

### Bài 2 — Quên `group_left`

Cùng dữ liệu bài 1 nhưng viết `A / on(cluster,service) B`. Kỳ vọng?

**Đáp án:** Với arithmetic one-to-one matching, LHS có hai chuỗi cùng key, cần explicit many-to-one; có thể bị evaluation error kiểu `multiple matches for labels`. Không phải kết quả ratio tự được nhân đúng.

### Bài 3 — Hai RHS chỉ khác replica label

RHS checkout/source=a = 100, source=b = 100. Với `group_left`, query sẽ chọn mẫu số 100 hay 200?

**Đáp án:** Không chọn giá trị nào; phía one-side có duplicate key nên phép ghép lỗi. Muốn xử lý phải xác định đó là HA duplicates hay traffic partitions, rồi chuẩn hóa phù hợp.

### Bài 4 — `sum` có thể gây sai thế nào?

Một team dùng `sum by(cluster,service)(RHS)` với hai replicas A/B đều đo 100. LHS code500=10. Kết quả?

**Đáp án:** 10/200=0.05, trong khi nếu thực tế là cùng logical traffic thì ratio đúng có thể là 0.10. Query không lỗi nhưng đã **double-count** denominator.

### Bài 5 — Điều gì khác khi hai nguồn là shards?

RHS hai instances cùng service nhưng mỗi bên phục vụ traffic **không trùng** 60 và 40 req/s. Nên dùng `max` hay `sum`?

**Đáp án:** Nếu data contract xác nhận hai phần traffic phân hoạch độc lập và cùng đơn vị, `sum=100` có thể đúng. `max=60` bỏ mất 40. Không chọn aggregation chỉ vì muốn uniqueness.

### Bài 6 — Bỏ `cluster` khỏi key

Prod-eu và prod-us đều có service checkout. Viết `on(service)` và một cluster mất RHS. Rủi ro?

**Đáp án:** Có thể lỗi duplicate khi cả hai RHS hiện diện, hoặc **ghép sai cluster** khi chỉ còn một RHS. Dùng `on(cluster,service)` và kiểm expected-key coverage.

### Bài 7 — Thiếu RHS

LHS billing/code500=2, RHS chỉ có checkout. Phép `A / on(cluster,service) group_left B` có báo lỗi không?

**Đáp án:** Mặc định không báo lỗi chỉ vì billing thiếu RHS; billing **không có output**. Dùng `A unless on(cluster,service) B` hoặc inventory check để phát hiện.

### Bài 8 — RHS có giá trị 0

LHS billing=2, RHS billing=0. Kết quả có như “RHS missing” không?

**Đáp án:** Không. 2/0 tạo `+Inf` theo IEEE 754; đây là sample present với mẫu số không hợp lệ. Missing RHS tạo **empty** cho key. Cần xử lý riêng.

### Bài 9 — Numerator zero

LHS checkout/code500=0, RHS checkout=100. Output và `absent(LHS)`?

**Đáp án:** Output ratio 0 và `absent(LHS)` trả empty do sample 0 vẫn tồn tại. Zero không phải absence.

### Bài 10 — `bool` trả zero cho khóa thiếu?

`A > bool on(cluster,service) B`, LHS billing có nhưng RHS billing thiếu. Billing có kết quả 0 không?

**Đáp án:** Không. `bool` trả 0/1 **chỉ cho những cặp match hợp lệ**. Billing không có output; dùng missing-data detector riêng.

### Bài 11 — `absent` với nhiều service

`absent(service_request_rate5m{cluster="prod"})` có phát hiện billing mất khi checkout còn không?

**Đáp án:** Không. Vì selector còn ít nhất một sample checkout, `absent` trả empty. Dùng selector billing cụ thể hoặc `service_expected unless on(...) RHS`.

### Bài 12 — `unless` giữ giá trị nào?

`service_error_rate5m unless on(cluster,service) service_request_rate5m` với billing LHS=2, RHS billing missing. Output?

**Đáp án:** Có billing LHS sample giá trị **2** và labels từ LHS. `unless` là phép tập hợp theo tồn tại, không tính ratio hay đổi giá trị thành 1.

### Bài 13 — Hai keys trùng nhưng `and` vẫn chạy

LHS và RHS mỗi bên có hai series cùng `cluster,service`, biểu thức `A and on(cluster,service) B` có bắt buộc lỗi many-to-many không?

**Đáp án:** Không. Set operators xử lý tính tồn tại, cho phép matching many-to-many theo keys. Chúng không giống phép số học; không gắn `group_left` vào `and`.

### Bài 14 — Dùng `group by` hay `count by`?

Muốn xem những keys tồn tại và muốn đo số series cho mỗi key, dùng hai phép nào?

**Đáp án:** Dùng `group by(keys)(v)` để tạo mỗi key có value 1 khi tồn tại; dùng `count by(keys)(v)` để biết cardinality thực. `count >1` là guard uniqueness.

### Bài 15 — `count >1` rỗng có bảo đảm khỏe?

Truy vấn `count by(cluster,service)(RHS)>1` trả empty. Có chắc RHS unique và có đầy đủ services không?

**Đáp án:** Chưa. Nó có thể rỗng vì toàn bộ RHS không có dữ liệu. Kiểm `up`, expected inventory, `absent` và key coverage song song.

### Bài 16 — Copy nhãn node qua `group_left`

LHS pod CPU có `pod="a",container="web"`, RHS `pod_info` duy nhất với `node="node-1"`. Cách enrich node?

**Đáp án:** `pod_cpu_usage_rate5m * on(cluster,namespace,pod) group_left(node) pod_info`. Test output giữ container và thêm node. Nếu RHS duplicate theo key, cần xử lý trước.

### Bài 17 — Pod info đổi node trong rollout

Có hai `pod_info` cho cùng `(cluster,namespace,pod)`, một `node=a` và một `node=b`. Có thể dùng `max by(cluster,namespace,pod,node)` rồi ghép?

**Đáp án:** Không giải quyết uniqueness theo `(cluster,namespace,pod)`, vì vẫn còn hai nodes. Kiểm Pod UID/nguồn metrics, stale overlap và ownership, tạo một canonical info record trước khi enrich.

### Bài 18 — Stale khác missing scrape

`promtool input_series.values` có `'100 100 stale _'` ở RHS. Tại `eval_time:2m` expected join?

**Đáp án:** RHS có stale marker tại 2m nên instant vector không còn RHS hợp lệ → output key biến mất. Nếu chỉ là `_` không có stale, một sample trước đó có thể vẫn nằm trong lookback. Không coi hai fixture tương đương.

### Bài 19 — Query range lỗi chỉ một lúc

Recording ratio chạy bình thường, lỗi đúng lúc exporter A/B overlap trong vài phút. Test nào nên thêm?

**Đáp án:** Tạo temporal fixture T0 one RHS, T1 duplicate RHS, T2 one RHS và assertion `count by(keys)`/negative execution error, rồi kiểm output trở lại đúng ở T2. Đừng chỉ kiểm timestamp sau rollout.

### Bài 20 — `promtool test rules` kiểm negative error thế nào?

Có thể đặt `exp_error: "many-to-many"` trong `promql_expr_test` theo schema công khai để suite tự PASS không?

**Đáp án:** Không nên invent field này; schema tài liệu có `expr`, `eval_time`, `exp_samples`. Dùng positive fixtures và guard duplicate test trong `promtool`, riêng integration harness/API với dữ liệu test để kiểm expected evaluation error.

### Bài 21 — API trả HTTP 200 nhưng result empty

Grafana báo No data, Prometheus API `status="success"` và `result=[]`. Có phải Prometheus parser lỗi?

**Đáp án:** Không. Đây là vector rỗng hợp lệ, có thể do missing match, staleness hoặc filters. So raw LHS/RHS ở đúng timestamp và chạy `unless`.

### Bài 22 — API trả 422 execution

API query join có `status="error"`, `errorType="execution"` và duplicate series message. Có nên fill zero?

**Đáp án:** Không. Đây là lỗi uniqueness/cardinality, không phải missing data. Kiểm one-side duplicates và sửa source/aggregation; zero-fill không giải quyết.

### Bài 23 — Kết quả ratio đúng nhưng thiếu `team`

Sau enrichment có ratio 0.1 nhưng output thiếu `team="payments"`, alert bị route sai. Bộ test chỉ assert value có đạt không?

**Đáp án:** Chưa. Phải assert **labels, values, cardinality**, kiểm `group_left(team)` và RHS owner uniqueness.

### Bài 24 — Experimental `fill_right`

Một bản Prometheus mới hỗ trợ `fill_right(1)` khi bật feature tương ứng. Có nên dùng để chữa RHS duplicate?

**Đáp án:** Không. Fill modifiers chỉ xử lý **missing matches**, không sửa duplicate keys; tính năng experimental, không mặc định và không tạo series khi hai bên cùng vắng. Default 1 có thể làm sai ratio.

### Bài 25 — Rule guard và rule chính cùng lỗi

Một alert “RHS duplicate” được viết bằng cách chia hai vectors đã trùng, rồi so ratio. Có bảo vệ tốt không?

**Đáp án:** Không. Chính phép chia lỗi thì guard có thể không evaluate. Guard cần độc lập: `count by(keys)(RHS)>1`, expected inventory `unless` và rule-evaluation-failure monitoring.

### Bài 26 — Khi nào xem là PASS?

Bộ test `promtool` cho happy path đã xanh, nhưng chưa test RHS duplicate, stale, cross-cluster và HA dedup. Có thể triển khai production vì đã đạt mọi yêu cầu không?

**Đáp án:** Chưa. Kết luận `INSUFFICIENT_DATA` cho các rủi ro chưa test; cần negative integration/diagnostic fixtures, temporal cases, đúng labels/values/cardinality và rollout/rollback plan.

## 22. Checklist nghiệm thu kiểm thử vector matching

### 22.1. Khóa và cardinality

- [ ] Xác định rõ `LHS`, `RHS`, toán tử và danh sách labels `on/ignoring`.
- [ ] Đã phân biệt 1:1, N:1 (`group_left`) và 1:N (`group_right`), biết “one side” ở đâu.
- [ ] `count by(keys)` xác nhận one-side duy nhất cho **mọi key**, không chỉ một service.
- [ ] Có fixture gây duplicate one-side và kiểm **expected evaluation error**.
- [ ] Không dùng `group_left/group_right` cho `and/or/unless`.
- [ ] Không thêm `on` quá rộng làm cross-cluster/cross-tenant matches.
- [ ] Đã kiểm label `job,instance,pod,uid,source,replica` liên quan tới scrape/HA.
- [ ] Không sửa lỗi duplicate bằng `sum` nếu đó là HA replicas cùng logical workload.
- [ ] Không dùng `max` với các traffic partitions thật sự phải cộng.
- [ ] Với info enrichment, labels từ one-side có **một giá trị đáng tin** cho mỗi key.

### 22.2. Missing, zero và time semantics

- [ ] Test RHS missing **một key**, RHS missing **tất cả**, LHS missing và cả hai missing.
- [ ] Test LHS value=0, RHS value=0, NaN/Inf và no-series tách biệt.
- [ ] `bool` không được nhầm là zero-fill các unmatched keys.
- [ ] `or vector(0)` không được coi là fallback zero theo mọi service.
- [ ] `absent(...)` được hiểu là selector không có **bất kỳ** element nào, không tự cho per-key result.
- [ ] `unless on(keys)` dùng để tìm orphan với expected inventory độc lập.
- [ ] `_` missing sample khác `stale`; test nhiều `eval_time` và lookback.
- [ ] Với `rate`, test khi không đủ samples trong range window.
- [ ] Mỗi output giữ đúng labels và không silently mất service/cluster.
- [ ] Fill modifiers experimental chỉ dùng khi version/feature và semantic default được duyệt.

### 22.3. Unit tests, integration và downstream

- [ ] `promtool check rules` kiểm syntax và `promtool test rules` kiểm fixture values/labels/count.
- [ ] `promql_expr_test.exp_samples` kiểm cả giá trị và tập nhãn hoàn chỉnh.
- [ ] Không thêm field giả `exp_error` vào `promql_expr_test` rồi nhận là standardized.
- [ ] Negative case kiểm lỗi trên isolated engine/API, không làm hỏng positive suite.
- [ ] Duplicate guard test bằng `count by(keys)>1` có `value=2` như expected.
- [ ] Có test quyền/quy trình staging; test chưa thực thi được ghi `NOT_RUN`.
- [ ] Test sau rollout với cross-cluster, HA overlap, stale và label changes.
- [ ] Recording rule output và Alertmanager routing giữ nhãn đúng.
- [ ] Theo dõi `prometheus_rule_evaluation_failures_total` riêng với data missing.
- [ ] Grafana `No data` được phân biệt với API `errorType=execution`.
- [ ] Query API 200+empty khác 422+error; không gộp vào một trạng thái.
- [ ] Có canary, rollback, owner, timestamp và test evidence.
- [ ] Không coi việc viết Markdown là đã chạy unit/integration tests hoặc STEP 6 Content QA.

## 23. Tài liệu tham khảo chính thức

Các links sau hỗ trợ kiểm tra cú pháp/semantics và cần đối chiếu với **Prometheus binary version đang triển khai**, đặc biệt native histograms và các tính năng experimental.

- [Prometheus — Operators, vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/): `on`, `ignoring`, `group_left/right`, one-to-one, many-to-one, set operators, `bool`, sample type rules và fill modifiers nếu version có.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `rule_files`, `input_series`, `values`, `_`, `stale`, `promql_expr_test`, `exp_samples`, `alert_rule_test`.
- [Prometheus — Promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check rules` và `promtool test rules`.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `absent`, `absent_over_time`, `present_over_time`, rate aggregation behavior.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, lookback, stale series, vector selectors và offset.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`/`query_range`, `time`, errors, `errorType` và HTTP status semantics.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): evaluation intervals, labels và recorded output.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alerts, `for` và rule evaluation.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB freshness, blocks và retention.
- [Prometheus — PromQL operators source](https://github.com/prometheus/prometheus/blob/main/promql/engine.go): implementation context cho uniqueness checks và matching errors; message details có thể đổi theo release.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `PrometheusRule` selectors và workload-specific rule configurations trên Kubernetes.
