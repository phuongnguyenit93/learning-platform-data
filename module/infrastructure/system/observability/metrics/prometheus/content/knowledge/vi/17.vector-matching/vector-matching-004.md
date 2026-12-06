# group_left và group_right cho quan hệ nhiều với một hoặc một với nhiều trong PromQL

## 1. Bài toán: cùng một service có nhiều chuỗi chi tiết và một chuỗi tổng

Trong vận hành Prometheus, dữ liệu được chia thành **time series theo bộ nhãn**. Ví dụ một HTTP service có một counter theo `method` và `status`, nhưng một metric hạn mức hoặc một recording rule tổng hợp chỉ có **một series cho mỗi service**. Khi chia số request lỗi cho tổng số request, hoặc nhân một throughput của từng instance với hệ số chung của service, PromQL cần biết **series nào ghép với series nào**.

Một trường hợp minh họa:

| Metric | Labels | Giá trị |
| --- | --- | ---: |
| `demo_http_rps` | `service="checkout", instance="a", code="200"` | 80 |
| `demo_http_rps` | `service="checkout", instance="a", code="500"` | 20 |
| `demo_instance_capacity_rps` | `service="checkout", instance="a", tier="gold"` | 100 |

Nếu muốn tính mỗi status chiếm bao nhiêu phần so với capacity của instance `a`:

- 80/100 = 0,80 với code 200.
- 20/100 = 0,20 với code 500.

Vấn đề: **hai series ở bên trái** cùng khớp **một series ở bên phải** khi chỉ xét `service` và `instance`. Đây là quan hệ *nhiều-với-một* (**many-to-one**), đòi hỏi `group_left` với một phép toán nhị phân thích hợp.

Bài học thuộc chương **Ghép vector** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Chúng ta sẽ đi từ quy tắc khớp nhãn của PromQL đến ví dụ production, các lỗi duplicate, bài lab và ảnh hưởng đến recording/alerting rules, Grafana và cardinality.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt vector matching mặc định một-một với quan hệ nhiều-với-một và một-với-nhiều.
2. Sử dụng đúng `on()`, `ignoring()`, `group_left`, `group_right`.
3. Xác định phía nào là “many” và phía nào bắt buộc duy nhất theo khóa ghép.
4. Hiểu ngoặc của `group_left(label)`/`group_right(label)` dùng để **đưa nhãn từ phía one vào kết quả**, không phải để định nghĩa khóa ghép.
5. Viết PromQL tính tỷ lệ request theo status hoặc bổ sung metadata vào metric.
6. Chẩn đoán lỗi `many-to-many matching not allowed`, `multiple matches for labels` và trường hợp query trả rỗng.
7. Phân biệt ghép vector với phép tổng hợp `sum by` và các toán tử tập hợp `and`, `or`, `unless`.
8. Tránh nhân cardinality, gộp nhầm cluster và làm mất metric trên dashboard/alerting.

## 2. Nền tảng: một phần tử của instant vector là gì?

PromQL có nhiều loại dữ liệu. Với **instant vector**, tại một thời điểm đánh giá, mỗi phần tử là:

- Một bộ nhãn xác định series.
- Giá trị sample tại thời điểm được chọn (float hoặc native histogram trong trường hợp được hỗ trợ).
- Timestamp của sample theo cơ chế Prometheus.

Ví dụ:

```text
http_requests_total{job="api",instance="a",method="GET",status="200"}  1200
http_requests_total{job="api",instance="a",method="GET",status="500"}    40
http_requests_total{job="api",instance="b",method="GET",status="200"}   850
```

Ba dòng trên là **ba series** vì bộ nhãn khác nhau. PromQL không ghép series theo vị trí dòng hay theo thứ tự exporter xuất dữ liệu.

Khi thực hiện phép tính giữa **hai instant vectors**, PromQL xác định cặp phần tử dựa vào **khóa ghép (matching key)** tạo từ labels, rồi mới tính phép toán trên values.

Một biểu thức:

```promql
left_vector / right_vector
```

không tương đương chia từng dòng số 1 bên trái cho dòng số 1 bên phải. Nếu không có cặp series khớp, kết quả mặc định **không chứa phần tử** tương ứng.

### 2.1. Metric name và labels không tự đảm bảo phép join đúng

Hai metric khác tên thường được dùng để join:

```text
demo_http_rps{service="checkout",instance="a",code="200"} 80
demo_instance_capacity_rps{service="checkout",instance="a",tier="gold"} 100
```

Nếu muốn ghép trên `service` và `instance`, cần khai báo rõ trong PromQL vì hai phía có nhãn khác nhau (`code` so với `tier`).

Các toán tử nhị phân số học như `+`, `-`, `*`, `/` loại **metric name** trong kết quả theo ngữ nghĩa PromQL hiện hành. Không dùng tên metric đầu ra để phân biệt các series có bộ nhãn kết quả giống hệt nhau.

## 3. Matching mặc định, on() và ignoring()

### 3.1. Mặc định: một-với-một theo các labels

Ví dụ:

```text
LHS:
demo_errors_rps{service="checkout",instance="a"} 5

RHS:
demo_requests_rps{service="checkout",instance="a"} 100
```

Nếu hai bên có cùng bộ nhãn dùng cho matching, phép chia:

```promql
demo_errors_rps / demo_requests_rps
```

cho ra một phần tử với giá trị `0.05`. Đây là trường hợp **one-to-one**: một phần tử bên trái khớp một phần tử bên phải.

Với ví dụ nhiều status và một capacity có `tier` ở trên, khớp mặc định không đủ vì labelsets khác nhau.

### 3.2. on(): chỉ dùng các labels được nêu để tìm cặp

```promql
demo_http_rps
  / on(service, instance)
demo_instance_capacity_rps
```

`on(service, instance)` bảo Prometheus **chỉ xét hai nhãn service và instance** khi ghép. Nó không quy định phía nào được phép nhiều series trên cùng khóa.

Ở ví dụ `demo_http_rps`, bên trái có hai series với khóa `checkout/a`, trong khi RHS chỉ có một. Nếu không khai báo group modifier, truy vấn có thể báo lỗi về cardinality matching thay vì tự chia cả hai dòng.

### 3.3. ignoring(): bỏ qua labels được nêu khi tìm cặp

Ví dụ hai vector chỉ khác nhãn `status`:

```text
LHS: {service="checkout",instance="a",status="500"} 5
RHS: {service="checkout",instance="a"} 100
```

Có thể dùng:

```promql
errors_by_status
  / ignoring(status)
total_requests
```

nhưng nếu LHS có **nhiều status trên cùng khóa**, vẫn cần group modifier.

**Cẩn thận:** `ignoring(status)` không có nghĩa “chỉ ghép theo service và instance”. Nếu RHS còn nhãn `tier`, `namespace` hay `cluster` mà LHS không có, các nhãn đó vẫn ảnh hưởng matching. Khi cần khóa chính xác, `on(service,instance)` thường dễ kiểm soát hơn.

### 3.4. on/ignoring không làm phép tổng hợp

`on()` và `ignoring()` chỉ chọn các nhãn tham gia **ghép**, không gọi `sum()` và không làm giảm số series. Nếu bạn cần một series duy nhất mỗi service, phải tổng hợp bằng `sum by(service)` hoặc loại duplicate từ nguồn, thay vì hy vọng `on(service)` tự gộp dữ liệu.

## 4. Cardinality của khóa ghép: một-một, nhiều-một, một-nhiều

Định nghĩa một **nhóm ghép** là tập series có cùng giá trị đối với tất cả labels trong `on(...)`, hoặc tương đương sau khi loại các labels trong `ignoring(...)`.

| Dạng quan hệ trong từng nhóm | Bên trái | Bên phải | Cần gì? |
| --- | ---: | ---: | --- |
| Một-với-một | 1 | 1 | Vector matching bình thường |
| Nhiều-với-một | 2 hoặc hơn | **1** | `group_left` |
| Một-với-nhiều | **1** | 2 hoặc hơn | `group_right` |
| Nhiều-với-nhiều khi dùng toán tử số học | 2 hoặc hơn | 2 hoặc hơn | **Không hợp lệ**; phải sửa/tổng hợp dữ liệu |
| Không có cặp tương ứng | 1 hoặc hơn | 0 | Phần tử không có match bị bỏ khỏi kết quả mặc định |

Đây là quan hệ **theo từng khóa ghép**, không phải so tổng độ dài hai vectors.

Ví dụ vector trái có 10.000 series, vector phải có 100 series; điều này **không tự chứng minh** `group_left` là đúng. Với một khóa cụ thể, nếu RHS có 2 series thì phía “one” đã không còn duy nhất và biểu thức có thể bị lỗi.

### 4.1. Quy tắc nhớ nhanh

- `group_left`: **left là phía nhiều**. Bên phải là phía **một**.
- `group_right`: **right là phía nhiều**. Bên trái là phía **một**.
- Chỉ có một phía được phép có nhiều series cho cùng một matching key khi dùng các group modifiers.
- Kết quả phải phân biệt được các series bằng **bộ nhãn đầu ra duy nhất**.

```text
group_left:

LHS:  a/code=200  ─┐
                    ├──> RHS: a/capacity=100
LHS:  a/code=500  ─┘

group_right:

LHS:  service=checkout/scale=2
                      ├──> RHS: checkout/instance=a
                      └──> RHS: checkout/instance=b
```

## 5. Cú pháp chính xác của group_left và group_right

Dạng phổ biến của PromQL:

```promql
<left_expr> <operator> on(label_a, label_b) group_left <right_expr>

<left_expr> <operator> on(label_a, label_b) group_left(extra_label)
  <right_expr>

<left_expr> <operator> on(label_a, label_b) group_right <right_expr>

<left_expr> <operator> ignoring(label_c) group_right(extra_label)
  <right_expr>
```

Những dấu `<left_expr>` trong ví dụ là placeholder cú pháp, không phải tên metric để chạy trực tiếp.

| Phần | Vai trò |
| --- | --- |
| `<left_expr>` / `<right_expr>` | Hai instant-vector expressions |
| `+`, `-`, `*`, `/`, toán tử so sánh | Phép toán giữa các mẫu đã ghép |
| `on(service,instance)` | **Khóa ghép** chỉ gồm service, instance |
| `ignoring(code)` | Bỏ code khỏi khóa ghép, còn các labels khác vẫn xét |
| `group_left` | Cho phép nhiều series LHS ghép một series RHS |
| `group_right` | Cho phép một series LHS ghép nhiều series RHS |
| `group_left(tier)` | Thêm nhãn `tier` từ **phía one ở RHS** vào kết quả |
| `group_right(owner)` | Thêm nhãn `owner` từ **phía one ở LHS** vào kết quả |

**Không nhầm hai danh sách labels:**

- Labels bên trong `on(...)` hay `ignoring(...)` xác định **ai ghép với ai**.
- Labels bên trong `group_left(...)` hay `group_right(...)` xác định **metadata bổ sung nào lấy từ phía one**.

Với `on(...)`, một label không được xuất hiện đồng thời trong danh sách `on` và danh sách label của group modifier. Ví dụ `on(instance) group_left(instance)` là cấu hình không hợp lệ về danh sách nhãn chồng lấn.

### 5.1. Có thể không khai báo labels trong group modifier

```promql
demo_http_rps
  / on(service, instance) group_left
demo_instance_capacity_rps
```

Truy vấn cho phép mỗi series chi tiết ở trái dùng cùng capacity ở phải. Không có yêu cầu phải viết `group_left()` hoặc `group_left(tier)` nếu không cần copy thêm nhãn từ phía “one”.

### 5.2. Phạm vi toán tử

Theo ngữ nghĩa PromQL, group modifiers dùng cho **phép toán nhị phân số học, so sánh và trigonometric binary operators được hỗ trợ**. Không đặt `group_left`/`group_right` với `and`, `or`, `unless`; các toán tử tập hợp có cơ chế tồn tại nhãn riêng.

Group modifier cũng **không áp dụng** cho phép toán vector với scalar như `metric / 100`, vì scalar không có tập series cần giải quyết cardinality.

## 6. Ví dụ đầy đủ group_left: hai status chia chung một capacity

Giả sử tại một thời điểm có dữ liệu:

**Vector trái — nhiều series trong mỗi instance:**

| service | instance | code | `demo_http_rps` |
| --- | --- | --- | ---: |
| checkout | a | 200 | 80 |
| checkout | a | 500 | 20 |
| checkout | b | 200 | 45 |
| checkout | b | 500 | 5 |

**Vector phải — một series trên mỗi instance:**

| service | instance | tier | `demo_instance_capacity_rps` |
| --- | --- | --- | ---: |
| checkout | a | gold | 100 |
| checkout | b | silver | 50 |

### 6.1. Sai lầm: chỉ dùng on()

```promql
demo_http_rps
  / on(service, instance)
demo_instance_capacity_rps
```

Với khóa `checkout/a` có **hai** series trái. Prometheus không mặc định cho phép một RHS match nhiều LHS trong phép toán số học. Tùy truy vấn và phiên bản, có thể nhận lỗi kiểu *many-to-one matching must be explicit*.

### 6.2. Đúng: thêm group_left

```promql
demo_http_rps
  / on(service, instance) group_left
demo_instance_capacity_rps
```

Kết quả:

| service | instance | code | Giá trị |
| --- | --- | --- | ---: |
| checkout | a | 200 | 0.80 |
| checkout | a | 500 | 0.20 |
| checkout | b | 200 | 0.90 |
| checkout | b | 500 | 0.10 |

Mỗi status ở phía trái được chia cho capacity của **đúng instance** bên phải. Nhãn `code` giúp phân biệt các series kết quả.

### 6.3. Giữ nhãn tier từ phía one

```promql
demo_http_rps
  / on(service, instance) group_left(tier)
demo_instance_capacity_rps
```

Kết quả giữ thêm nhãn `tier`:

```text
{service="checkout",instance="a",code="200",tier="gold"}   0.8
{service="checkout",instance="a",code="500",tier="gold"}   0.2
{service="checkout",instance="b",code="200",tier="silver"} 0.9
{service="checkout",instance="b",code="500",tier="silver"} 0.1
```

**Vì sao `tier` được phép copy?** Nó nằm trên RHS là **phía one**. Prometheus không cho phép bạn dùng `group_left(...)` như lệnh copy tùy tiện label từ hai phía; nhãn bổ sung trong ngoặc phải thuộc phía “one” của phép ghép.

### 6.4. Phép chia không tự biết các đơn vị có ý nghĩa hay không

Ví dụ đang chia “requests/s” cho “capacity requests/s” nên tỷ lệ không có đơn vị; điều này hợp lý. Nhưng nếu bạn chia byte bởi requests hoặc counter tích lũy bởi một gauge capacity tức thời, giá trị có thể không đúng câu hỏi vận hành.

**Vector matching chỉ giải quyết định danh series; nó không sửa sai đơn vị hay cách tính toán metric.**

## 7. Group_left trong truy vấn request rate thực tế

Thay gauge tổng hợp nhân tạo bằng counter request ứng dụng:

```text
http_requests_total{
  job="checkout-api",
  instance="api-1",
  method="GET",
  code="200"
}

http_requests_total{
  job="checkout-api",
  instance="api-1",
  method="GET",
  code="500"
}
```

Mục tiêu: tính **tỷ lệ requests theo từng status trong tổng requests của cùng job, instance và method**.

### 7.1. Tử số: rate theo status

```promql
sum by (job, instance, method, code) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

Tập kết quả có thể chứa nhiều `code` cho cùng `job,instance,method`.

### 7.2. Mẫu số: tổng rate không chia theo status

```promql
sum by (job, instance, method) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

Sau `sum by(...)`, RHS có **tối đa một series cho mỗi `job,instance,method`** nếu biểu thức hợp lệ.

### 7.3. Ghép theo khóa chung bằng group_left

```promql
sum by (job, instance, method, code) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
/
on(job, instance, method) group_left
sum by (job, instance, method) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

Giá trị ví dụ:

| method | code | RPS status | Tổng RPS method | Tỷ lệ |
| --- | --- | ---: | ---: | ---: |
| GET | 200 | 90 | 100 | 0.90 |
| GET | 500 | 10 | 100 | 0.10 |
| POST | 200 | 18 | 20 | 0.90 |
| POST | 500 | 2 | 20 | 0.10 |

Kết quả `0.10` nghĩa là 10%, không phải 0,10%. Khi đưa vào Grafana, chọn unit phần trăm theo thang 0–1 hoặc nhân 100 rồi dùng thang 0–100.

### 7.4. Tại sao phải rate() trước sum()?

Counter reset khi ứng dụng restart. PromQL `rate()` có thể xử lý reset **trên từng series gốc**. Sau đó mới `sum by(...)`. Đừng gộp các counter của nhiều instance trước rồi mới tính rate, vì có thể làm mất dấu hiệu reset riêng của một instance.

### 7.5. Nếu chỉ cần 5xx ratio toàn method, không cần group_left

```promql
sum by (job, instance, method) (
  rate(http_requests_total{
    job="checkout-api",
    code=~"5.."
  }[5m])
)
/
sum by (job, instance, method) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

Hai vector đều có một series trên mỗi `job,instance,method`, vì vậy **one-to-one là đủ**. Dùng `group_left` khi bạn thật sự muốn giữ các series chi tiết hơn (như từng code) ở phía nhiều.

**Nguyên tắc:** nếu có thể tổng hợp hai bên về cùng bộ labels mà vẫn giữ nguyên câu hỏi, thường không cần group modifier.

## 8. Ví dụ group_right: một hệ số dịch vụ, nhiều instance ở phía phải

Giả sử có:

**Vector trái — một series mỗi service:**

```text
demo_service_scale{service="checkout",owner="commerce"} 2
demo_service_scale{service="billing",owner="payments"} 3
```

**Vector phải — nhiều series mỗi service:**

```text
demo_instance_rps{service="checkout",instance="a"} 10
demo_instance_rps{service="checkout",instance="b"} 20
demo_instance_rps{service="billing",instance="c"}  5
```

Mục tiêu là **nhân** throughput từng instance với một hệ số service đã được xác định trước, đồng thời bổ sung nhãn `owner` vào kết quả.

### 8.1. Đúng: many nằm ở RHS nên dùng group_right

```promql
demo_service_scale
  * on(service) group_right(owner)
demo_instance_rps
```

Kết quả:

```text
{service="checkout",instance="a",owner="commerce"} 20
{service="checkout",instance="b",owner="commerce"} 40
{service="billing",instance="c",owner="payments"} 15
```

- `service` là khóa ghép.
- RHS có nhiều instance mỗi service.
- LHS có đúng một hệ số mỗi service.
- `group_right` cho phép một LHS ghép nhiều RHS.
- `group_right(owner)` copy `owner` từ **LHS phía one**.

### 8.2. Đừng đảo toán hạng chỉ để đổi group modifier nếu dùng phép chia

`a * b` có giá trị bằng `b * a` với các float phù hợp, nhưng `a / b` **không** bằng `b / a`. Nếu đổi bên trong một phép chia chỉ để viết `group_right` thay `group_left`, bạn có thể vô tình đảo tử/mẫu.

Ví dụ:

```promql
demo_instance_rps
  / on(service) group_left(owner)
demo_service_scale
```

là throughput / scale. Nhưng:

```promql
demo_service_scale
  / on(service) group_right(owner)
demo_instance_rps
```

lại là scale / throughput. Hai kết quả có ý nghĩa hoàn toàn khác. **Chọn vị trí LHS/RHS theo phép toán trước, rồi chọn group modifier đúng cardinality**.

## 9. So sánh group_left với group_right trên cùng cấu trúc

| Nội dung | `group_left` | `group_right` |
| --- | --- | --- |
| Phía nhiều | **LHS** | **RHS** |
| Phía duy nhất theo khóa ghép | RHS | LHS |
| Giữ chi tiết của phía nào? | Thường phía trái | Thường phía phải |
| Extra labels trong ngoặc lấy từ đâu? | **RHS** | **LHS** |
| Ví dụ | Status breakdown / instance total | Service metadata × instance values |
| Dạng nhớ | `many_L * on(key) group_left one_R` | `one_L * on(key) group_right many_R` |
| Khi one-side có duplicate cùng khóa | Lỗi | Lỗi |

### 9.1. Group modifier không phải phép SQL JOIN tổng quát

Không có khái niệm “cross join mọi dòng cùng service” bằng `group_left`. PromQL yêu cầu **phía one thật sự là duy nhất** và bộ nhãn đầu ra phân biệt được tất cả series.

Ví dụ:

```text
LHS:  {service="checkout",code="200"} 80
      {service="checkout",code="500"} 20

RHS:  {service="checkout",tier="gold"} 100
      {service="checkout",tier="silver"} 200
```

Hai phía đều có **2 series cho service checkout**. Với một phép toán số học và `on(service)`, không thể dùng `group_left` hoặc `group_right` để tự lấy 4 tổ hợp. Trước hết phải trả lời: *mỗi status nên ghép với tier nào?* Sau đó sửa labels/nguồn hoặc aggregate để có một phía duy nhất.

## 10. Giàu ngữ cảnh hóa metric bằng info metric

Một use case quen thuộc: metric hiệu năng có nhiều series mỗi máy, còn một info metric có một series mỗi máy và chứa metadata ít thay đổi như hostname.

Ví dụ:

```text
node_cpu_seconds_total{job="node",instance="node-a:9100",cpu="0",mode="user"} ...
node_cpu_seconds_total{job="node",instance="node-a:9100",cpu="1",mode="user"} ...

node_uname_info{
  job="node",
  instance="node-a:9100",
  nodename="payments-node-a",
  sysname="Linux"
} 1
```

Ta muốn tính CPU usage từng mode và giữ `nodename` để Grafana hiển thị.

### 10.1. Query mẫu với group_left(nodename)

```promql
sum by (job, instance, mode) (
  rate(node_cpu_seconds_total{
    job="node",
    mode!="idle"
  }[5m])
)
*
on(job, instance) group_left(nodename)
node_uname_info{job="node"}
```

Đầu ra có thể có:

```text
{job="node",instance="node-a:9100",mode="user",nodename="payments-node-a"}   ...
{job="node",instance="node-a:9100",mode="system",nodename="payments-node-a"} ...
```

- Bên trái: nhiều mode cho cùng `job,instance`.
- Bên phải: một `node_uname_info` cho cùng `job,instance`, nếu exporter không bị duplicate.
- `group_left(nodename)` bổ sung nhãn từ phía one vào các series bên trái.
- Giá trị info metric ở đây là `1`, nên phép nhân giữ nguyên magnitude của CPU rate.

**Điều kiện quan trọng:** nếu info metric **không phải 1**, phép nhân làm thay đổi số liệu. Chỉ dùng mẫu enrichment “nhân với info metric” khi biết rõ info metric mang giá trị 1 và có định danh duy nhất. Với nhiều nguồn info metrics bị scrape trùng, phải chuẩn hóa/loại duplicate trước.

### 10.2. Không ghép metadata chỉ theo instance khi nhiều cluster

Trong hạ tầng nhiều cluster, cùng `instance="10.0.0.7:9100"` có thể xuất hiện ở hai cluster khác nhau. Nếu query:

```promql
... * on(instance) group_left(nodename) node_uname_info
```

có nguy cơ trộn metadata hoặc gặp duplicate nếu `instance` trùng.

Nên dùng khóa có namespace định danh đủ mạnh, ví dụ `on(cluster,job,instance)`, với điều kiện cả hai phía có nhãn `cluster` thống nhất. **Không tự thêm `cluster` vào khóa nếu một phía không có nhãn đó**: khi ấy query có thể không khớp series nào.

### 10.3. Metadata Kubernetes: lưu ý nhãn thật

Khi sử dụng `kube_pod_info` hoặc `kube_pod_labels`, tùy kube-state-metrics mà nhãn định danh có thể gồm `cluster`, `namespace`, `pod`, `uid` hoặc các nhãn thêm.

Trước khi viết:

```promql
pod_cpu_usage
  * on(namespace, pod) group_left(label_team)
kube_pod_labels
```

phải xác nhận:

1. Cả hai metric có cùng `namespace`/`pod` theo đúng ngữ nghĩa.
2. RHS có đúng **một series mỗi namespace/pod** trong phạm vi query.
3. Label `label_team` thực sự tồn tại ở RHS.
4. Không có duplicate do hai kube-state-metrics replicas cùng được scrape với các labels khác nhau.
5. Pod name không trùng trong nhiều cluster; thêm cluster vào khóa nếu cần.

Đây là mẫu diễn giải, không phải query đảm bảo chạy trên mọi Kubernetes setup.

## 11. Chọn khóa ghép đúng: không ít quá, không nhiều quá

Khóa ghép quá **ít labels** có thể trộn các đối tượng khác nhau. Khóa quá **nhiều labels** có thể làm query trả rỗng vì hai bên không có cùng metadata.

### 11.1. Quá ít: chỉ on(service)

Giả sử:

```text
LHS: requests{cluster="east",service="checkout",instance="a",code="500"}
RHS: capacity{cluster="east",service="checkout"} 100
     capacity{cluster="west",service="checkout"} 200
```

Nếu dùng `on(service) group_left` thì RHS có 2 series cùng khóa `service="checkout"`; Prometheus báo duplicate phía one. Nếu chỉ giữ một RHS bằng cách bỏ điều kiện cluster tùy tiện, bạn còn nguy cơ ghép sai khu vực.

Nên xem xét:

```promql
requests
  / on(cluster, service) group_left
capacity
```

Với điều kiện RHS duy nhất cho mỗi `cluster,service`.

### 11.2. Quá nhiều: ghép theo nhãn có chỉ một phía

```text
LHS: {service="checkout",instance="a",code="500"}
RHS: {service="checkout",instance="a",tier="gold"}
```

Nếu yêu cầu `on(service,instance,code)`, RHS không có `code` nên **không khớp**. Sửa thành `on(service,instance)`; `code` được giữ như nhãn chi tiết ở phía many.

### 11.3. Hai phương án on và ignoring

Cho LHS labels `{service,instance,code}`, RHS labels `{service,instance,tier}`:

- `on(service,instance)`: đúng khóa.
- `ignoring(code)`: **chưa đủ** vì RHS còn `tier`.
- `ignoring(code,tier)`: có thể ghép theo service/instance trong tình huống labels chỉ như mô tả.
- `on(service,instance)` thường an toàn hơn nếu tương lai một phía thêm label metadata không nằm trong matching key.

Tuy nhiên, `on(...)` cũng có rủi ro bỏ qua nhãn quan trọng như `cluster`; phải xác định danh tính đối tượng thực trước khi cố định khóa.

## 12. Chẩn đoán lỗi duplicate trên phía one

Một lỗi hay gặp có dạng tương tự:

```text
found duplicate series for the match group {service="checkout"}
on the right hand-side of the operation:
many-to-many matching not allowed:
matching labels must be unique on one side
```

Thông báo chính xác phụ thuộc phiên bản và loại lỗi. **Điểm chung**: theo matching labels đã chọn, phía được cho là “one” thực tế có **nhiều series**.

Ví dụ:

```text
demo_instance_capacity_rps{service="checkout",instance="a",tier="gold"}   100
demo_instance_capacity_rps{service="checkout",instance="a",tier="silver"} 120
```

Với:

```promql
demo_http_rps
  / on(service, instance) group_left(tier)
demo_instance_capacity_rps
```

RHS chứa hai series cho khóa `checkout/a`, nên `group_left` **không hợp lệ**, cho dù hai series khác `tier`.

### 12.1. Dùng count by() phát hiện duplicate key

```promql
count by (service, instance) (
  demo_instance_capacity_rps
) > 1
```

Nếu kết quả có series với giá trị lớn hơn 1, phía one không duy nhất theo khóa.

Nếu muốn giữ `cluster` và `service`:

```promql
count by (cluster, service) (
  demo_service_scale
) > 1
```

**Lưu ý:** query chẩn đoán phải dùng cùng phạm vi selectors với RHS của phép join gốc. Nếu query gốc chỉ chọn `job="kube-state-metrics"`, query count cũng cần chọn đúng như vậy.

### 12.2. Sửa duplicate theo đúng dữ liệu

Các cách hợp lệ tùy tình huống:

1. **Sửa scrape/discovery trùng**: tránh nhiều targets cùng xuất một info metric có ý nghĩa là một.
2. **Thêm khóa phân biệt**: ví dụ `cluster` hoặc `namespace`, nếu thật sự mô tả hai đối tượng khác nhau và có nhãn tương ứng trên cả hai phía.
3. **Chọn nguồn authoritative**: filter job/instance/replica của metadata với tiêu chí rõ ràng.
4. **Aggregate RHS** bằng `max by(...)`, `sum by(...)` hoặc toán tử tương ứng **chỉ khi phép tổng hợp có ngữ nghĩa chính xác**. Ví dụ tính capacity tổng có thể cần sum; nhưng đối với nhãn metadata như `owner`, sum 2 info series có thể biến value 1 thành 2 và làm sai phép nhân.
5. **Thiết kế recording rule** để cung cấp một series duy nhất mỗi khóa ghép nếu nghiệp vụ đòi hỏi.

**Không dùng `topk(1, ...)` hoặc `max by(...)` như mẹo xóa lỗi** khi chưa biết duplicate đại diện cho điều gì. Nó có thể che lỗi giám sát hai cluster hoặc metadata mâu thuẫn.

## 13. Lỗi kết quả mất tính duy nhất sau khi ghép

Ngay cả khi phía one duy nhất, Prometheus vẫn yêu cầu **mỗi series kết quả phân biệt được bằng labels**. Nếu sau phép toán số học nhiều series trở thành cùng bộ nhãn đầu ra, query có thể bị từ chối với thông báo dạng:

```text
multiple matches for labels:
grouping labels must ensure unique matches
```

Ví dụ phải chú ý:

- LHS có nhiều series chỉ khác nhau bởi **nhãn tên metric** nhưng arithmetic sẽ loại metric name.
- Một quy tắc `on()`/`ignoring()` khiến các series được ghép khác nhau nhưng labels đầu ra không còn phân biệt.
- Cố copy nhãn từ phía one mà xảy ra va chạm với nhãn cùng tên trên phía many hoặc làm rối danh tính.

**Quy tắc an toàn:** trước khi thực hiện join, ghi ra các labelsets dự kiến của kết quả và xác nhận các dòng khác nhau vẫn phân biệt được bởi ít nhất một label hợp lệ.

### 13.1. Đừng sửa bằng nhãn động

Nếu gặp duplicate output, thêm `request_id` hay timestamp để “tạo khác biệt” là giải pháp nguy hiểm: cardinality tăng rất nhanh, sai ngữ nghĩa metric và đẩy áp lực sang exporter/TSDB.

Hãy sửa **khóa ghép**, **phạm vi dữ liệu**, hoặc **phép tổng hợp**, không tạo nhãn vô hạn.

## 14. Khi không có RHS match: kết quả thường bị loại, không tự thành 0

Giả sử có:

```text
LHS: demo_http_rps{service="checkout",instance="c",code="200"} 30
RHS: không có demo_instance_capacity_rps{service="checkout",instance="c"}
```

Query:

```promql
demo_http_rps
  / on(service,instance) group_left
demo_instance_capacity_rps
```

sẽ **không trả series cho instance c** theo cơ chế matching mặc định. Không diễn giải vector rỗng như “capacity bằng 0” hoặc “RPS bằng 0”. **Không có cặp ghép là tình trạng dữ liệu thiếu.**

Trong các phiên bản Prometheus mới có thể tồn tại những modifier thử nghiệm để điền giá trị missing, nhưng không nên mặc định feature đó được bật và cũng không nên tự điền 0 cho capacity trong một phép chia: 0 làm mất ý nghĩa tỷ lệ.

### 14.1. Tìm những series phía many không có đối tác

Sử dụng toán tử tập hợp để tìm LHS series không có khóa tương ứng trên RHS:

```promql
demo_http_rps
unless on(service, instance)
demo_instance_capacity_rps
```

Đây là cách kiểm tra chất lượng dữ liệu: nó giữ các series HTTP RPS có `service,instance` nhưng không tìm thấy capacity tương ứng.

### 14.2. Tìm thiếu dữ liệu cho một khóa được kỳ vọng

```promql
absent(
  demo_instance_capacity_rps{
    service="checkout",
    instance="c"
  }
)
```

`absent` có thể hữu ích cho target cố định, nhưng không tự phát hiện một replica đang thiếu trong danh sách biến động nếu không có nguồn inventory kỳ vọng. Với discovery động, cần danh sách hoặc metric độc lập về đối tượng phải tồn tại.

### 14.3. Không nhầm vắng dữ liệu với phép chia cho 0

Nếu RHS tồn tại và có giá trị `0`, đây là vấn đề **toán học/ý nghĩa dữ liệu**, khác với RHS không tồn tại. Truy vấn có thể xuất `+Inf` hoặc `NaN` đối với float, khiến panel hoặc alert có hành vi không mong muốn. Cần định nghĩa chính sách xử lý denominator không hợp lệ thay vì tự suy từ việc không có match.

## 15. group_left/group_right và toán tử so sánh

Group modifiers cũng dùng được với **phép so sánh vector-vector**, ví dụ khi một metric có nhiều route nhưng một threshold được đặt cho mỗi instance.

Dữ liệu:

```text
http_active_requests{service="checkout",instance="a",route="/pay"}  25
http_active_requests{service="checkout",instance="a",route="/cart"}  8

http_active_requests_limit{service="checkout",instance="a"} 20
```

Filter những route vượt ngưỡng:

```promql
http_active_requests
  > on(service, instance) group_left
http_active_requests_limit
```

Kết quả chỉ giữ series `route="/pay"` vì 25 > 20; giá trị giữ lại theo phép so sánh filter mặc định là giá trị của LHS (25), không tự biến thành 1.

### 15.1. bool làm gì?

```promql
http_active_requests
  > bool on(service, instance) group_left
http_active_requests_limit
```

Với những phần tử **có match hợp lệ**, kết quả có giá trị 1 nếu đúng và 0 nếu sai.

Nhưng `bool` **không tự thêm series bị thiếu match**. Nếu một route không có RHS limit, route ấy **không xuất hiện**, không thành 0.

Với phép so sánh vector-vector, metric name của kết quả có thể phụ thuộc việc dùng `on`, `group_right` và `bool`. Khi lưu thành recording rule hoặc xử lý dashboard, hãy dựa vào bộ nhãn kết quả và semantics của operator thay vì tin tên metric tự được giữ nguyên.

### 15.2. Cảnh báo khi threshold/limit biến mất

Một alert chỉ dựa vào kết quả so sánh có thể **im lặng** nếu metadata limit ở RHS không còn. Nên có alert chất lượng dữ liệu cho missing RHS, ví dụ `unless on(...)` như phần trên, khi service cần giám sát đầy đủ.

## 16. group modifiers không dùng với and, or, unless

Các toán tử tập hợp:

- `and`: giữ series LHS khi có series RHS khớp.
- `or`: hợp nhất các series dựa trên nhãn.
- `unless`: giữ series LHS không có series RHS khớp.

Chúng **không kết hợp giá trị số học theo từng cặp** như `+`, `*`, `/`. Những phép toán này có thể hoạt động với matching nhiều-với-nhiều theo ngữ nghĩa **tồn tại nhãn**, không phải phép nhân mọi tổ hợp.

Ví dụ giữ CPU rate của những target mà `up=1`:

```promql
sum by (job, instance, mode) (
  rate(node_cpu_seconds_total{job="node"}[5m])
)
and on(job, instance)
(up{job="node"} == 1)
```

Ở đây một series `up` của target có thể khớp nhiều series mode từ LHS. `and on(job,instance)` làm **membership filtering** và giữ giá trị phía trái; nó không cần `group_left`.

Sai cú pháp/ý tưởng:

```promql
node_cpu_seconds_total
and on(job, instance) group_left
up
```

Toán tử tập hợp không dùng group modifier. Nếu muốn ghép giá trị số học hoặc thêm metadata, dùng phép nhân/chia thích hợp và group modifier; nếu chỉ kiểm tra sự tồn tại, dùng set operator.

## 17. Group matching với histogram: nên hiểu phép tính trước

Một classic histogram như `http_request_duration_seconds_bucket` tạo nhiều series theo nhãn `le`. Giả sử muốn tính **CDF tại từng bucket** (tỷ lệ observations nhỏ hơn hoặc bằng ranh giới bucket) cho mỗi instance:

```promql
sum by (job, instance, le) (
  rate(http_request_duration_seconds_bucket[5m])
)
/
on(job, instance) group_left
sum by (job, instance) (
  rate(http_request_duration_seconds_count[5m])
)
```

- LHS có nhiều bucket `le` mỗi `job,instance`.
- RHS có đúng một tổng count rate mỗi `job,instance`.
- `group_left` giữ các bucket riêng biệt và chia cùng mẫu số.
- Kết quả là tỷ lệ tích lũy cho từng bucket, không phải percentile tự tính.

Nếu muốn p95 chung:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Trường hợp này **không cần group_left**: `histogram_quantile` dùng trực tiếp các bucket rate sau tổng hợp. Khi dùng native histogram, các toán tử số học được phép trên histogram samples có **giới hạn riêng** (không phải mọi phép nhân/chia đều hợp lệ). Các ví dụ CDF trên dành cho classic histogram với sample float.

### 17.1. Không xóa le rồi hy vọng có thể khôi phục

Với classic histogram, `le` phân biệt bucket. Nếu bạn `sum without(le)` trước khi tính CDF hoặc p95, bạn đã làm mất thông tin phân phối. Group modifier không tạo lại được những bucket đã bị tổng hợp mất.

## 18. Không làm “nở” kết quả và TSDB bằng phép join

Một phép `group_left` không nhân từng LHS với tất cả RHS: nó yêu cầu **mỗi khóa có một RHS**. Vì vậy với một join hợp lệ, số phần tử kết quả thường không vượt số series phía many có match, trừ những vấn đề khác do biểu thức tạo ra.

Tuy nhiên query có thể rất đắt khi:

- LHS có hàng trăm nghìn series do `status`, `route`, `pod`, `container` hoặc labels động.
- RHS là info metric có nhiều bản sao và không duy nhất, gây lỗi.
- Label enrichment thêm nhiều chiều phân tích và người dùng lưu các kết quả chi tiết thành recording rules.
- Mỗi lần dashboard refresh chạy lại những `rate()`/`sum by(...)` lớn và phép join phức tạp.
- Metadata `owner`/`team` không ổn định, làm thay đổi labelset output theo thời gian và sinh series mới.

**Vector matching không giải quyết high cardinality ở nguồn.** Nếu exporter gắn `user_id` hoặc `request_id` vào mọi request, phải sửa instrumentation. Không dùng join để “cứu” metric có nhãn vô hạn.

### 18.1. Kiểm soát số series trước và sau

Trước khi ghép:

```promql
count(demo_http_rps)
```

```promql
count(demo_instance_capacity_rps)
```

Đếm số series ở kết quả:

```promql
count(
  demo_http_rps
    / on(service,instance) group_left
  demo_instance_capacity_rps
)
```

Đo số phần tử giúp biết có mất match/không như dự kiến. Nhưng nếu query **bị lỗi duplicate**, hàm `count()` không thể cứu phép join; phải chẩn đoán trước bằng `count by(key)` trên phía one.

### 18.2. Recording rules khi nào hữu ích?

Với join đắt và nhiều dashboard dùng chung, một recording rule có thể lưu sẵn kết quả:

```yaml
groups:
  - name: checkout-vector-matching
    interval: 30s
    rules:
      - record: job_instance_method_code:http_requests:ratio5m
        expr: |
          sum by (job, instance, method, code) (
            rate(http_requests_total{job="checkout-api"}[5m])
          )
          /
          on(job, instance, method) group_left
          sum by (job, instance, method) (
            rate(http_requests_total{job="checkout-api"}[5m])
          )
```

Rule trên tạo các series đầu ra theo `job,instance,method,code`. Trước khi vận hành, xác minh mẫu số khác 0, ý nghĩa nhãn và số series mới, vì recording rules tiêu tốn thêm CPU, bộ nhớ và TSDB. Rule chỉ tính toán theo `evaluation_interval`/group interval, **không scrape thêm dữ liệu từ exporter**.

## 19. Bài lab: exporter giả lập với một phía nhiều, một phía duy nhất

Để có thể thực hành mà không cần một cụm Kubernetes hay ứng dụng Java, ta dựng một endpoint metrics local bằng **Python standard library**. Worker không thực thi script này trong repository; các đoạn sau để người học chạy trong môi trường lab đã được cho phép.

### 19.1. Tạo endpoint xuất metrics tĩnh

Lưu nội dung thành `vector_matching_exporter.py` trong thư mục lab:

```python
from http.server import BaseHTTPRequestHandler, HTTPServer

METRICS = """# HELP demo_http_rps Synthetic requests per second, for vector matching lab
# TYPE demo_http_rps gauge
demo_http_rps{service="checkout",instance="a",code="200"} 80
demo_http_rps{service="checkout",instance="a",code="500"} 20
demo_http_rps{service="checkout",instance="b",code="200"} 45
demo_http_rps{service="checkout",instance="b",code="500"} 5

# HELP demo_instance_capacity_rps Synthetic per-instance capacity
# TYPE demo_instance_capacity_rps gauge
demo_instance_capacity_rps{service="checkout",instance="a",tier="gold"} 100
demo_instance_capacity_rps{service="checkout",instance="b",tier="silver"} 50

# HELP demo_service_scale Synthetic scaling factor
# TYPE demo_service_scale gauge
demo_service_scale{service="checkout",owner="commerce"} 2
"""

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_response(404)
            self.end_headers()
            return

        body = METRICS.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

HTTPServer(("127.0.0.1", 9821), Handler).serve_forever()
```

Khởi chạy:

```bash
python3 vector_matching_exporter.py
```

Kiểm tra bằng một terminal khác:

```bash
curl -fsS http://127.0.0.1:9821/metrics
```

Các gauge là số **giả lập, tĩnh**, không phải request thật. Vì vậy trong lab chỉ tính instant-vector arithmetic, không tính `rate(demo_http_rps[5m])`: gauge tĩnh không phải counter. Với dữ liệu production hãy dùng counter và `rate()` theo phần 7.

### 19.2. Cấu hình scrape

Bổ sung job vào cấu hình Prometheus lab:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: vector-matching-lab
    metrics_path: /metrics
    static_configs:
      - targets: ["127.0.0.1:9821"]
```

Kiểm tra cú pháp:

```bash
promtool check config ./prometheus.yml
```

Chạy/reload Prometheus theo môi trường lab. Xác nhận:

```promql
up{job="vector-matching-lab"}
```

Sau khi `up=1`, thực hiện các query tiếp theo.

### 19.3. Lab A: group_left

```promql
demo_http_rps
/
on(service,instance) group_left(tier)
demo_instance_capacity_rps
```

Kỳ vọng bốn phần tử kết quả:

```text
a, code=200, tier=gold    0.80
a, code=500, tier=gold    0.20
b, code=200, tier=silver  0.90
b, code=500, tier=silver  0.10
```

Nếu query thiếu `tier` nhưng giá trị vẫn đúng, kiểm tra đã viết `group_left(tier)` chưa. Nếu giá trị sai, kiểm tra label matching và dữ liệu exporter.

### 19.4. Lab B: group_right

```promql
demo_service_scale
*
on(service) group_right(owner)
demo_http_rps
```

Kỳ vọng các giá trị:

```text
checkout/a/code=200, owner=commerce  160
checkout/a/code=500, owner=commerce   40
checkout/b/code=200, owner=commerce   90
checkout/b/code=500, owner=commerce   10
```

RHS có bốn series checkout, LHS có đúng một series checkout. `group_right` giữ các series chi tiết ở RHS và copy `owner` từ LHS.

### 19.5. Lab C: cố tình bỏ group modifier

Thử:

```promql
demo_http_rps / on(service,instance) demo_instance_capacity_rps
```

Kỳ vọng gặp lỗi liên quan nhiều-với-một vì phía trái có hai `code` trên cùng instance. Thêm lại `group_left` để sửa.

### 19.6. Lab D: cố tình tạo duplicate trên phía one

Trong exporter lab, nếu thêm một dòng:

```text
demo_instance_capacity_rps{service="checkout",instance="a",tier="silver"} 120
```

Lưu ý đây là một **series khác** vì nhãn tier khác. Nhưng với khóa `on(service,instance)`, RHS có hai series cho `checkout/a`, khiến `group_left` không còn hợp lệ.

Query chẩn đoán:

```promql
count by(service,instance)(demo_instance_capacity_rps) > 1
```

Phép sửa không phải `group_right`: bởi LHS cũng có nhiều code; cả hai phía đều nhiều đối với khóa đó. Hãy khôi phục một capacity authoritative hoặc thay đổi mô hình dữ liệu/khóa ghép cho đúng.

Sau khi sửa exporter, đợi Prometheus scrape lại rồi kiểm tra. Có thể các series đã xóa khỏi payload cần thời gian/staleness để không còn xuất hiện trong instant query.

### 19.7. Lab E: thiếu RHS

Xóa dòng capacity cho instance b trong exporter, đợi scrape nhận tình trạng mới. Query:

```promql
demo_http_rps unless on(service,instance) demo_instance_capacity_rps
```

khi đó có thể trả hai series `code` của instance b, vì chúng không tìm thấy đối tác bên RHS. Đây là tín hiệu dữ liệu thiếu mà `group_left` tự nó không hiển thị.

### 19.8. Dọn dẹp

Dừng HTTP server lab bằng Ctrl+C; khôi phục `prometheus.yml` được quản lý theo môi trường; chạy `promtool check config` và reload/restart đúng quy trình. Không để job lab trong Prometheus production và không gán metrics giả lập vào dashboard thật.

## 20. Quy trình debug một query group_left/group_right bị lỗi

Khi query phức tạp báo lỗi, hãy thu nhỏ từng tầng.

### Bước 1 — Xem từng vế độc lập

```promql
demo_http_rps
```

```promql
demo_instance_capacity_rps
```

Xác nhận:

- Cả hai vector có series tại thời điểm query.
- Các nhãn `service`, `instance` có cùng giá trị và cùng định nghĩa.
- Labels chỉ có một phía như `code`, `tier` được hiểu rõ.
- Mẫu không bị stale/missing do scrape hoặc metric relabeling.

### Bước 2 — Chỉ rõ khóa ghép

Liệt kê các labels cần thiết để **định danh cùng một đối tượng**. Đừng chỉ chọn khóa ít nhất giúp query trả kết quả. Nếu có cluster, namespace hoặc tenant quan trọng, thêm vào khóa và đảm bảo cả hai phía đều có.

### Bước 3 — Kiểm tra uniqueness của phía one

Với `group_left`:

```promql
count by (service, instance) (demo_instance_capacity_rps) > 1
```

Với `group_right`, kiểm tra tương tự trên **LHS** bằng matching key của query:

```promql
count by (service) (demo_service_scale) > 1
```

### Bước 4 — Thử join không copy labels

```promql
demo_http_rps
/
on(service,instance) group_left
demo_instance_capacity_rps
```

Nếu hoạt động, sau đó thêm `group_left(tier)` và kiểm tra output labels. Đừng thêm đồng thời nhiều labels metadata khi chưa biết nguồn và tính duy nhất của chúng.

### Bước 5 — Tìm unmatched

```promql
demo_http_rps unless on(service,instance) demo_instance_capacity_rps
```

Nếu có nhiều series unmatched, kiểm tra wrong matcher, thiếu RHS, instance khác naming hoặc scrape source chưa cập nhật.

### Bước 6 — Đếm series kết quả và kiểm tra đơn vị

Đếm output, đối chiếu số many-side series có match, nhìn các values để chắc chắn phép cộng/nhân/chia đang có ý nghĩa.

### Bước 7 — Đưa vào recording/alerting rules sau cùng

Khi query đã đúng trong Prometheus expression browser, mới đưa vào recording/alerting rules và Grafana. Đánh giá thời gian query, chi phí series và ngữ nghĩa khi RHS biến mất. Rule `for` không khôi phục một alert expression đang trả vector rỗng do missing join.

## 21. Các anti-pattern thường gặp

| Anti-pattern | Vì sao sai | Cách đúng |
| --- | --- | --- |
| Dùng `group_left` cho mọi phép chia | Không cần nếu đã one-to-one, có thể che hiểu nhầm dữ liệu | Kiểm tra cardinality trước |
| Bỏ `group_left` khi LHS có nhiều status | One-to-one mặc định không cho phép một RHS khớp nhiều LHS | Thêm modifier đúng hoặc aggregate |
| Chọn `group_right` chỉ vì thích giữ metric bên phải | Phụ thuộc vị trí many-side, không phải sở thích tên metric | Chọn đúng toán hạng và cardinality |
| Dùng `on(service)` qua nhiều cluster | Trộn hoặc duplicate dữ liệu các cluster | Thêm các labels định danh như cluster/namespace |
| Dùng `ignoring(code)` trong khi RHS có tier | Tier vẫn tham gia matching | Dùng `on(service,instance)` hoặc ignoring đầy đủ |
| Copy `code` trong `group_left(code)` khi code ở phía many | Group modifier list lấy labels từ one-side | Code đã được giữ từ many-side; chỉ copy tier RHS |
| Thêm `group_left` để giải quyết both-sides duplicate | Many-to-many arithmetic không hợp lệ | Sửa nguồn, chọn khóa, aggregate có ý nghĩa |
| Dùng `sum by(service)` cho info metric value=1 bị scrape trùng | Phép cộng biến value thành 2, làm phép nhân sai | Loại duplicate từ nguồn hoặc chọn authoritative |
| Dùng `topk(1)` để giấu duplicate metadata | Có thể lấy nhầm owner/cluster | Chẩn đoán nguyên nhân, thiết kế khóa đúng |
| Hiểu no match như giá trị 0 | Vector matching mặc định loại unmatched | Theo dõi thiếu RHS bằng `unless`/`absent` |
| Đảo biểu thức chia để đổi `group_left` thành `group_right` | Đảo tử/mẫu làm thay đổi đại lượng | Bảo toàn toán học, chọn modifier phù hợp |
| Thêm `group_left` với `and` | Set operators không hỗ trợ group modifiers | Dùng `and on(key)` độc lập |
| Dùng nhãn request_id làm khóa join | Cardinality tăng rất lớn | Dùng service/instance/route template/metadata ổn định |
| Tính p95 bằng tỷ lệ `_bucket` bất kỳ | Ratio bucket là CDF, không phải quantile p95 | `histogram_quantile` hoặc SLO bucket đúng ngưỡng |
| Bỏ qua lỗi TSDB/scrape khi vế RHS rỗng | Có thể do target mất hoặc relabeling drop metric | Xem `up`, Targets, query vế RHS trước |

## 22. Câu hỏi tự đánh giá

**Câu 1.** LHS có 5 series status mỗi `instance`, RHS có một series tổng mỗi `instance`. Nên dùng modifier nào?

*Đáp án:* `group_left`, vì phía trái nhiều, phía phải một; ghép bằng `on(instance)` hoặc khóa định danh đầy đủ hơn nếu cần.

**Câu 2.** `group_left(tier)` lấy nhãn `tier` từ bên nào?

*Đáp án:* Phía one, tức RHS. `on(...)` xác định khóa; `group_left(tier)` chỉ yêu cầu thêm metadata tier vào output.

**Câu 3.** Nếu `group_right(owner)`, phía nào được phép nhiều series và owner được lấy từ đâu?

*Đáp án:* RHS được phép nhiều series trên cùng matching key; `owner` phải có ở phía one, tức LHS.

**Câu 4.** Vì sao `A / on(service) group_left B` bị lỗi khi B có hai series cùng service?

*Đáp án:* B là phía one của `group_left` nhưng không duy nhất theo `service`. Phải sửa khóa, nguồn metadata hoặc aggregate B theo ngữ nghĩa phù hợp.

**Câu 5.** `ignoring(code)` có tương đương `on(service,instance)` khi RHS còn nhãn `tier` không?

*Đáp án:* Không. `ignoring(code)` vẫn xét `tier` và các nhãn khác; `on(service,instance)` chỉ xét hai nhãn đã nêu.

**Câu 6.** Nếu một instance không có RHS capacity, kết quả tỷ lệ là 0 phải không?

*Đáp án:* Không. Mặc định phần tử không có match biến mất khỏi kết quả. Dùng `unless on(...)` để tìm unmatched và thiết kế alert missing data riêng.

**Câu 7.** Muốn giữ node CPU metrics khi `up=1`, có bắt buộc `group_left` không?

*Đáp án:* Không. `and on(job,instance) (up==1)` là phép lọc theo tồn tại, hoạt động với quan hệ nhiều series CPU trên một target.

**Câu 8.** Vì sao kết quả của `service_scale / instance_rps` khác `instance_rps / service_scale` dù modifiers đã đảo đúng?

*Đáp án:* Phép chia không giao hoán. Modifier chỉ cho phép matching, không đổi ngữ nghĩa số học.

**Câu 9.** Có thể ghép vector CPU với `node_uname_info` bằng phép nhân để lấy `nodename` nếu value info bằng 1 không?

*Đáp án:* Có, khi đúng một info series mỗi khóa và labelset phù hợp. `* on(job,instance) group_left(nodename) node_uname_info` là mẫu enrichment hợp lệ.

**Câu 10.** Vì sao dù đã có group_left, query vẫn có thể đắt?

*Đáp án:* Nó không giảm cardinality LHS, phải duyệt nhiều series và có thể tính lại `rate()/sum()` lớn. Recording rules hoặc tối ưu instrumentation có thể cần thiết, tùy chi phí.

## 23. Những điểm cần nhớ

- **`group_left` là nhiều-trái/một-phải; `group_right` là một-trái/nhiều-phải.**
- `on(...)` và `ignoring(...)` xác định **khóa ghép**. Danh sách `group_left(...)`/`group_right(...)` là những nhãn bổ sung **lấy từ phía one**.
- **Phía one phải duy nhất theo từng matching key.** Nếu cả hai phía nhiều, toán tử số học hoặc so sánh không có many-to-many join tự do.
- Không đồng nhất `group_left` với `sum by`; một cái ghép series, một cái tổng hợp giá trị.
- Chọn toán hạng theo ngữ nghĩa phép tính trước, đặc biệt với `/` và `-`, rồi chọn group modifier đúng chiều.
- Nếu thiếu match, series không tự bằng 0. Dùng `unless on(...)` hoặc kiểm tra inventory để phát hiện thiếu metadata/metric.
- `and`, `or`, `unless` không dùng `group_left`/`group_right`; chúng có ngữ nghĩa tập hợp riêng.
- Metadata enrichment bằng phép nhân với info metric chỉ đúng khi giá trị info metric và tính duy nhất được đảm bảo.
- Dùng `count by(keys) > 1` để tìm duplicate phía one trước khi viết join phức tạp.
- Giữ khóa định danh đủ mạnh như `cluster`, `namespace`, `job`, `instance` khi cần để tránh trộn các nguồn khác nhau.
- Với production, đo cardinality, query latency, missing-data behavior và thử nghiệm recording/alerting rules trước khi đưa vào dashboard chính thức.

### Tài liệu tham khảo

- [Prometheus — Operators: vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/#vector-matching): `on`, `ignoring`, `group_left`, `group_right`.
- [Prometheus — Operators: many-to-one and one-to-many](https://prometheus.io/docs/prometheus/latest/querying/operators/#many-to-one-and-one-to-many-vector-matches): cú pháp và ví dụ nhiều-với-một.
- [Prometheus — Operators: logical/set operators](https://prometheus.io/docs/prometheus/latest/querying/operators/#logicalset-binary-operators): `and`, `or`, `unless`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, labels và selector.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): ghi kết quả PromQL, rule group intervals.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric/labels tạo định danh time series.
