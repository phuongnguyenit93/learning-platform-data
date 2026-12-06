# Ảnh hưởng của toán tử đến tên metric và tập nhãn đầu ra

## 1. Tại sao giá trị đúng vẫn có thể là kết quả truy vấn sai?

Khi vận hành **OBSERVABILITY_METRICS_PROMETHEUS**, chúng ta thường ghép các instant vectors để tính request error ratio, CPU utilization, dung lượng filesystem, latency hay để gắn thêm metadata vào metrics trước khi đưa lên Grafana và tạo recording/alerting rules. Mỗi phép toán PromQL tác động đồng thời lên **ba thành phần**:

1. **Giá trị mẫu:** cộng, chia, so sánh, giữ hoặc loại phần tử.
2. **Tên metric:** nhãn đặc biệt `__name__` có thể được giữ nguyên, bỏ đi hoặc lấy từ một phía.
3. **Tập nhãn kết quả:** `job`, `instance`, `cluster`, `method`, `status`, `team`... có thể được giữ, loại, hoặc bổ sung tùy vector matching và grouping.

Một biểu thức có thể tính được số `0.05` nhưng **đánh mất `service`**, dẫn đến Grafana không thể nhóm đúng theo dịch vụ. Một biểu thức khác giữ tên metric cũ dù đã chuyển thành kết quả dạng Boolean, khiến người đọc nhầm đây là Counter/Gauge nguyên bản. Nếu match sai nhãn, query có thể trả **vector rỗng** hoặc báo **many-to-many matching not allowed**.

**Mục tiêu trọng tâm của bài:** sau khi xem một toán tử, bạn phải dự đoán được **phần tử nào còn**, **giá trị nào được tính**, **tên metric đầu ra là gì** và **nhãn nào hiện diện**. Đây không chỉ là bài về dấu `+`, `>` hay `and` mà là về **danh tính của time series kết quả**.

### Kiến thức nhận được

- Phân biệt **khóa matching** với **bộ nhãn đầu ra**; hiểu `on` và `ignoring`.
- Giải thích sự khác biệt tên metric của **arithmetic**, **comparison**, **set operators** và **aggregation**.
- Dùng `bool` và `group_left`/`group_right` đúng ngữ nghĩa và đúng phía.
- Theo dõi metadata khi xây tỉ lệ, enrichment, histogram, recording/alerting rules.
- Phát hiện lỗi “đúng số nhưng sai nhãn”, “No data”, collision và cardinality.

## 2. Tên metric thực chất là nhãn đặc biệt `__name__`

Một sample Prometheus được định danh bởi **tên metric + tập nhãn**:

```text
http_requests_total{job="api",instance="api-1",method="GET",status="200"} 1200
http_requests_total{job="api",instance="api-2",method="GET",status="200"} 900
```

Về mặt mô hình dữ liệu, tên metric được thể hiện bằng **nhãn nội bộ `__name__`**. Vì vậy có thể chọn metric bằng:

```promql
http_requests_total

# Selector tương đương về điều kiện tên metric
{__name__="http_requests_total"}

# Chọn nhiều tên metric bằng matcher
{__name__=~"http_.*",job="api"}
```

**Nhưng `__name__` không phải nhãn thông thường trong mọi ngữ cảnh toán tử.** PromQL có quy tắc đặc biệt khi tạo kết quả cho phép toán số học, comparison và aggregation. Kể cả biểu thức có `on(__name__)`, phép **số học vector** vẫn bỏ tên metric đầu ra.

### Giá trị, tên và nhãn là ba thứ cần kiểm tra riêng

```text
Tên metric:    http_requests_total
Nhãn thường:   job="api", instance="api-1", status="200"
Giá trị:       1200

Sau một phép toán số học, có thể còn:
  {job="api", instance="api-1", status="200"} 60
nhưng KHÔNG còn __name__="http_requests_total".
```

Điều này không có nghĩa metric gốc bị đổi trong TSDB. **PromQL tạo một instant vector kết quả trong lúc truy vấn**; dữ liệu scrape ban đầu vẫn nguyên trạng. Nếu muốn lưu kết quả với **một tên metric mới ổn định**, dùng recording rule.

## 3. Bộ dữ liệu giả định dùng xuyên suốt bài

Giả sử Prometheus đã scrape các samples sau tại cùng thời điểm đánh giá. Đây là **giá trị giả định để học**, không cần có đúng các series này trong môi trường chạy thật:

```text
# Counter tăng theo replica và mã HTTP
http_requests_total{job="api",instance="a",method="GET",status="200"} 1000
http_requests_total{job="api",instance="a",method="GET",status="500"} 20
http_requests_total{job="api",instance="b",method="GET",status="200"} 900
http_requests_total{job="api",instance="b",method="GET",status="500"} 10

# Tổng số request/giây, đã được tính rate riêng trước khi tổng hợp
api_requests_rate5m{instance="a",job="api",service="orders"} 20
api_requests_rate5m{instance="b",job="api",service="orders"} 10

# Lỗi/giây theo HTTP status; LHS có nhiều series cho cùng instance
api_errors_rate5m{instance="a",job="api",service="orders",status="500"} 2
api_errors_rate5m{instance="a",job="api",service="orders",status="503"} 1
api_errors_rate5m{instance="b",job="api",service="orders",status="500"} 1

# Metadata: mỗi instance có một series duy nhất, value=1
api_build_info{instance="a",job="api",service="orders",team="checkout",region="ap-southeast-1"} 1
api_build_info{instance="b",job="api",service="orders",team="checkout",region="ap-southeast-1"} 1
```

Để dễ quan sát, một số bảng dưới đây ghi `{...} -> value` và bỏ các nhãn không liên quan. **Các nhãn hiện ra trong ví dụ là quan trọng**: chúng quyết định liệu các vectors có ghép được hay không và có còn phân biệt được từng series hay không.

### Hai câu hỏi luôn kiểm tra theo thứ tự

1. **Có match không?** Mỗi phần tử bên trái tìm được phần tử phù hợp ở bên phải theo khóa matching hay không?
2. **Sau match còn nhãn nào?** Toán tử đã tạo vector kết quả với tên và nhãn gì?

Không suy kết quả chỉ từ việc hai vectors có **cùng số phần tử**. Hai vectors mỗi bên hai series nhưng nhãn không khớp vẫn có thể tạo vector rỗng.

## 4. Tổng quan tác động của từng nhóm toán tử

| Nhóm | Ví dụ | Giá trị đầu ra | Tên metric đầu ra | Nhãn đầu ra |
| --- | --- | --- | --- | --- |
| Arithmetic vector/scalar | `up * 100` | Giá trị đã tính | **Bỏ** `__name__` | Thường giữ nhãn của mỗi phần tử vector |
| Arithmetic vector/vector | `a / on(instance) b` | Giá trị của cặp match | **Bỏ** `__name__` | Theo matching/grouping |
| Comparison mặc định | `up == 0` | **Lọc** phần tử, giữ giá trị gốc | **Giữ tên phía trái** theo mặc định | Nhãn của phần tử phù hợp |
| Comparison + `bool` | `up == bool 0` | 0 hoặc 1 trên phần tử match | **Bỏ** `__name__` | Theo matching/grouping |
| Comparison + `on` | `a > on(job) b` | Lọc | **Bỏ** `__name__` | Theo `on` và grouping |
| Comparison + `group_right` | `a > ignoring(x) group_right b` | Lọc | **Giữ tên phía phải** (khi không `bool`) | Theo nhóm nhiều ở phải |
| Set `and` | `a and on(instance) b` | Giữ **giá trị phía trái** nếu match | **Giữ tên phía trái** | Giữ bộ nhãn phía trái |
| Set `unless` | `a unless on(instance) b` | Giữ **giá trị phía trái** nếu không match | **Giữ tên phía trái** | Giữ bộ nhãn phía trái |
| Set `or` | `a or b` | Hợp của các phần tử, trái ưu tiên khi trùng khóa | Giữ **tên gốc của phần tử được chọn** | Giữ nhãn của phần tử được chọn |
| Aggregation thông thường | `sum by(job)(a)` | Giá trị tổng/đếm/... | Thường **bỏ** tên | Chỉ các nhãn nhóm cần giữ |
| `topk`/`bottomk` | `topk(3,a)` | Chọn các phần tử từ đầu vào | **Giữ tên gốc** của các phần tử được chọn | Giữ đầy đủ bộ nhãn được chọn |

*Các quy tắc tên metric trên dựa theo tài liệu Operators của Prometheus hiện hành; khi dùng tính năng experimental hoặc theo dõi một phiên bản Prometheus khác, cần kiểm tra kết quả thực trong Table/API. Đặc biệt, `bool` và `on` **không đồng nghĩa nhau**: một cái thay đổi giá trị so sánh, một cái thay đổi khóa ghép.*

## 5. Arithmetic: kết quả tính số bỏ tên metric

PromQL có các toán tử số học `+`, `-`, `*`, `/`, `%`, `^`. Khi chúng tác động lên **vector**, tên metric được loại khỏi kết quả, kể cả khi phép toán trông rất đơn giản.

### A. Vector nhân scalar

```promql
up{job="api"} * 100
```

Giả sử đầu vào:

```text
up{job="api",instance="a"} 1
up{job="api",instance="b"} 0
```

Đầu ra:

```text
{job="api",instance="a"} 100
{job="api",instance="b"} 0
```

**Tên `up` đã mất**, nhãn `job/instance` còn. Kết quả 100/0 là giá trị số đã biến đổi; không nên gọi nó là metric `up` gốc chỉ vì xuất phát từ `up`.

### B. Cộng scalar cũng bỏ tên

```promql
up{job="api"} + 0
```

Dù giá trị về mặt số học không đổi, **`__name__` vẫn bị bỏ**. Đây là ví dụ cho thấy tên metric là thuộc tính của **ngữ nghĩa phép toán**, không phải do giá trị thực tế có khác hay không.

### C. Vector chia vector

```promql
node_memory_MemAvailable_bytes{job="node"}
/
node_memory_MemTotal_bytes{job="node"}
```

Giả sử hai vectors có cùng nhãn `{job="node",instance="node-1"}`. Kết quả là tỷ lệ RAM available, ví dụ:

```text
{job="node",instance="node-1"} 0.25
```

Nó **không còn tên `node_memory_MemAvailable_bytes` hay `node_memory_MemTotal_bytes`**. Đây là điều hợp lý: một tỷ lệ không phải giá trị byte của metric nào trong hai đầu vào.

### D. Scalar/scalar

```promql
1 / 4
```

Trả một **scalar** là `0.25`, hoàn toàn không có danh tính series, không có tập nhãn để giữ hay bỏ.

### E. Các mẫu không khớp bị loại

Khi chia hai instant vectors, **chỉ các cặp matching hợp lệ** được giữ theo chế độ mặc định. Một instance có mặt bên trái nhưng không có bên phải sẽ **không sinh phần tử kết quả**. Nó cũng không được tự coi mẫu số bằng 0.

## 6. Matching key không giống tập nhãn đầu ra

Giả sử hai series:

```text
left_rate{job="api",instance="a",service="orders",status="500"} 2
right_rate{job="api",instance="a",service="orders"} 20
```

Nhìn bằng mắt ta có thể ghép theo `instance="a"`. Nhưng **matching mặc định** xét tất cả nhãn liên quan tới khóa danh tính, nên nhãn `status` có ở bên trái mà không có ở bên phải khiến chúng **không match**.

```promql
left_rate / right_rate
```

Kết quả có thể **rỗng**, dù số học mong muốn là `2/20 = 0.1`.

Hai từ khóa giúp chọn khóa ghép:

- `ignoring(status)`: không xét `status` khi xác định cặp match; các nhãn khác vẫn phải tương thích.
- `on(job,instance,service)`: chỉ dùng **ba nhãn này** để ghép; các nhãn khác không tham gia khóa.

```promql
left_rate
/
ignoring(status)
right_rate

left_rate
/
on(job, instance, service)
right_rate
```

Các truy vấn minh họa cho **một cặp duy nhất** khi dữ liệu chỉ có một status ở LHS. Nếu có **nhiều status cho cùng instance**, `on(...)`/`ignoring(...)` một mình có thể gây lỗi many-to-one, cần `group_left` hoặc tổng hợp trước.

**Cảnh báo:** việc thêm `on(instance)` không có nghĩa “tự động giữ tất cả labels của hai bên”. Nó chỉ thay đổi **khóa tìm cặp**. Labelset đầu ra còn phụ thuộc toán tử và group modifier.

## 7. `on(...)`: chọn khóa matching rõ ràng và có thể giảm nhãn kết quả

Ví dụ `on(job,instance)` yêu cầu một cặp có cùng hai giá trị `job` và `instance`; các nhãn còn lại **không được dùng để xác định match**.

```promql
api_errors_rate5m{status="500"}
/
on(job, instance, service)
api_requests_rate5m
```

Giả sử với instance `a` chỉ xét một status `500`, một kết quả kiểu arithmetic:

```text
{job="api",instance="a",service="orders"} 0.1
```

`status` **không ở khóa `on`**, do đó ở phép ghép 1–1 mặc định cũng không được đưa vào bộ nhãn nhóm của kết quả. Tên metric bị bỏ do toán tử `/`.

### Nguy cơ của `on(job)` quá rộng

Nếu có hai replicas cùng `job="api"` ở hai vế:

```promql
api_errors_rate5m{status="500"}
/
on(job)
api_requests_rate5m
```

có thể có nhiều phần tử LHS và nhiều phần tử RHS cùng khóa `job`. Prometheus **không biết ghép instance nào với instance nào** và có thể báo lỗi:

```text
many-to-many matching not allowed: matching labels must be unique on one side
```

**Sửa đúng:** thêm `instance` vào `on` nếu mục tiêu là đối chiếu theo replica, hoặc tổng hợp mỗi bên thành một phần tử/`job` rồi chia nếu mục tiêu là tỷ lệ cấp job.

## 8. `ignoring(...)`: bỏ nhãn khỏi khóa, nhưng không có nghĩa lúc nào cũng giữ nhãn đó

`ignoring(status)` chỉ nói “status không tham gia khóa ghép”. Với arithmetic một-một, các nhãn matching/grouping sẽ quyết định bộ nhãn kết quả; nhãn bị bỏ qua có thể **không xuất hiện** ở đầu ra.

Ví dụ:

```promql
api_errors_rate5m{status="500"}
/
ignoring(status)
api_requests_rate5m
```

Khi mỗi instance chỉ có một series lỗi `500` sau selector, đầu ra:

```text
{job="api",instance="a",service="orders"} 0.1
{job="api",instance="b",service="orders"} 0.1
```

Hai giá trị `0.1` chỉ đúng với số liệu giả định: A có 2/20, B có 1/10.

### Nhiều status thì cần group modifier

Nếu bỏ bộ lọc `{status="500"}`, instance `a` có hai errors series (`500`, `503`), đều khớp một total series khi bỏ qua `status`:

```promql
# Có thể lỗi many-to-one vì bên trái có nhiều status.
api_errors_rate5m
/
ignoring(status)
api_requests_rate5m
```

Để trả **tỷ lệ theo status** và giữ `status`, dùng `group_left`:

```promql
api_errors_rate5m
/
ignoring(status) group_left
api_requests_rate5m
```

Phần tiếp theo giải thích chính xác bộ nhãn đầu ra.

## 9. `group_left`: phía trái nhiều series, lấy thêm nhãn từ phía phải

`group_left` giải quyết **many-to-one matching**, khi nhiều phần tử của **vế trái** cùng match một phần tử của **vế phải**. Nó giữ các nhãn phân biệt của **phía nhiều**; có thể thêm nhãn từ **phía một** bằng danh sách `group_left(label, ...)`.

Với dữ liệu ví dụ:

```promql
api_errors_rate5m
/
ignoring(status) group_left
api_requests_rate5m
```

Đầu ra được mong đợi:

```text
{instance="a",job="api",service="orders",status="500"} 0.10
{instance="a",job="api",service="orders",status="503"} 0.05
{instance="b",job="api",service="orders",status="500"} 0.10
```

Ở đây:

- `instance="a"` có **hai lỗi theo status**, cùng chia cho total 20 req/s của A.
- Nhãn `status` **được giữ** vì thuộc phía nhiều (LHS).
- Tên metric `api_errors_rate5m` **bị bỏ** vì phép chia `/`.
- Không cần liệt kê `status` trong `group_left(...)`; danh sách trong modifier là nhãn từ **phía một** (RHS) muốn sao chép thêm.

### Lấy metadata của instance qua `group_left(team,region)`

Giả sử có Gauge:

```text
api_requests_rate5m{instance="a",job="api",service="orders"} 20
api_build_info{instance="a",job="api",service="orders",team="checkout",region="ap-southeast-1"} 1
```

Truy vấn:

```promql
api_requests_rate5m
*
on(job, instance, service) group_left(team, region)
api_build_info
```

Kết quả:

```text
{job="api",instance="a",service="orders",
 team="checkout",region="ap-southeast-1"} 20
```

Phép nhân `* 1` được dùng để **gắn nhãn metadata** mà không đổi giá trị `20`. Tên metric của kết quả bị bỏ; `team` và `region` được sao chép từ RHS (`api_build_info`).

### Điều kiện tính đúng: mỗi khóa RHS phải duy nhất

Với `on(job,instance,service) group_left(team,region)`, RHS phải có **tối đa một info series** cho mỗi khóa `job,instance,service`. Nếu hai series RHS chỉ khác `build_version` hoặc có metadata trùng nguồn, query có thể lỗi:

```text
multiple matches for labels: grouping labels must ensure unique matches
```

Không khắc phục bằng cách thêm càng nhiều nhãn vào `on` một cách mù quáng. Hãy kiểm tra **danh tính thực** của đối tượng và nguồn metadata, lọc info series đúng phiên bản hoặc chuẩn hóa nhãn tại instrumentation.

## 10. `group_right`: phía phải nhiều series và ngoại lệ tên metric của comparison

`group_right` giải quyết **one-to-many matching**, khi phía **phải** có nhiều phần tử hơn phía trái theo khóa được chọn.

### Nhân metadata ở trái với dữ liệu chi tiết ở phải

Nếu đảo vị trí hai biểu thức trong mục 9:

```promql
api_build_info
*
on(job, instance, service) group_right(team, region)
api_requests_rate5m
```

Kết quả là các giá trị tốc độ mang nhãn `team`/`region` (khi phía nhiều là RHS), **vẫn không có tên metric**, bởi phép nhân là arithmetic.

**`group_left` và `group_right` không chỉ thay đổi nhãn kết quả:** chúng xác định **phía nào được phép có nhiều phần tử** cho cùng một khóa matching. Dùng sai phía sẽ phát sinh lỗi uniqueness hoặc kết quả không như mong đợi.

### Ngoại lệ đáng nhớ: comparison không `bool` với `group_right`

Với **toán tử so sánh mặc định**, Prometheus thường giữ tên metric của **LHS**, nhưng khi dùng `group_right` nó **giữ tên metric của RHS** để tránh trùng tên khi phía phải có nhiều phần tử.

Ví dụ minh họa cú pháp cho một phía có một series và phía kia có nhiều series theo nhãn `endpoint`:

```promql
service_latency_budget_seconds
>
ignoring(endpoint) group_right
service_latency_observed_seconds
```

Chỉ dùng kiểu ghép này khi các nhãn còn lại thực sự cho phép xác định **một budget duy nhất** cho mỗi nhóm, RHS có nhiều endpoint; đây là ví dụ về **tác động lên tên**, chưa phải alert SLO đầy đủ. Với comparison mặc định, **tên metric RHS** được giữ theo quy tắc `group_right`. Nếu thêm `bool`, tên bị bỏ theo quy tắc `bool`.

**Đừng dựa vào tên metric đầu ra để suy ra chắc chắn giá trị nào là “observed latency”**. Với comparison mặc định, bộ lọc và chiều toán tử vẫn phụ thuộc thứ tự LHS/RHS; nếu muốn test “observed > budget” thì đặt đúng vế hoặc đổi dấu phù hợp, đồng thời kiểm tra output thực.

## 11. Comparison mặc định: lọc phần tử, giữ giá trị và thường giữ tên LHS

Các toán tử so sánh là `==`, `!=`, `>`, `<`, `>=`, `<=`. Với vector, chúng **lọc** các phần tử theo điều kiện khi không có `bool`.

Giả sử:

```text
up{job="api",instance="a"} 1
up{job="api",instance="b"} 0
```

Truy vấn:

```promql
up{job="api"} == 0
```

Kết quả:

```text
up{job="api",instance="b"} 0
```

Những điều đáng nhớ:

- `instance="a"` **biến mất** khỏi kết quả vì điều kiện sai.
- `instance="b"` được giữ, với **giá trị gốc 0**, **không phải 1** để biểu diễn true.
- Tên metric `up` được giữ trong ví dụ comparison với scalar, vì không có `bool` hay ngoại lệ khác.

Tương tự:

```promql
up{job="api"} > 0
```

trả các target `up=1` với **giá trị 1** của chúng. Với metric khác:

```promql
node_load1{job="node"} > 2
```

giữ **giá trị load thực** (ví dụ `3.5`) trên series vượt ngưỡng, không đổi thành 1.

## 12. `bool`: đổi phần tử match thành 0/1 và bỏ tên metric

`bool` thay comparison kiểu lọc bằng comparison kiểu **giá trị Boolean số**:

```promql
up{job="api"} == bool 0
```

Với hai target ban đầu:

```text
{job="api",instance="a"} 0
{job="api",instance="b"} 1
```

Trong đó `instance="a"` có `up=1` nên so với 0 là false; `instance="b"` có `up=0` nên true. **Tên metric `up` bị bỏ**.

### `bool` không tự tạo phần tử cho series mất

Nếu `instance="c"` đã bị xóa khỏi service discovery, `up{instance="c"}` không còn được chọn ở thời điểm hiện tại. `== bool 0` **không tạo thêm dòng `c=1` hay `c=0`**. Nó chỉ biến đổi giá trị trên **các phần tử được chọn và match hợp lệ**.

Trong comparison vector/vector, phần tử **không có cặp matching bên còn lại** cũng không tự nhận 0, ngay cả khi có `bool`.

### Hai phép so sánh nhìn giống nhau nhưng schema khác

| Query | Kết quả với `up{instance="b"}=0` | Tên metric |
| --- | --- | --- |
| `up == 0` | `up{instance="b"} 0` | Giữ `up` |
| `up == bool 0` | `{instance="b"} 1` | Bỏ `up` |

Nếu Grafana panel dùng legend `{{__name__}}`, hai câu truy vấn có thể tạo legend khác hẳn dù cả hai liên quan trạng thái target down.

## 13. Comparison vector/vector: `on` và `group_right` đổi cả danh tính

Với hai instant vectors khác tên metric, comparison mặc định dựa trên matching labels để lọc. **Tên metric đầu ra** tuân theo các ngoại lệ riêng.

### Không có modifier đặc biệt

```promql
node_memory_MemAvailable_bytes
<
node_memory_MemTotal_bytes
```

Nếu bộ nhãn hai vế khớp chính xác, đầu ra thường giữ tên **`node_memory_MemAvailable_bytes`** của LHS và giá trị available gốc, bởi comparison chỉ lọc.

### Có `on(instance)`

```promql
node_memory_MemAvailable_bytes
<
on(instance)
node_memory_MemTotal_bytes
```

Khi khóa `instance` cho phép ghép **một-một**, đầu ra theo quy tắc comparison dùng `on` **bỏ tên metric**. Việc chỉ dùng `instance` cũng có thể làm nhãn `job` hay `cluster` không còn trong output một-một theo grouping labels, và có rủi ro ghép nhầm nhiều cluster.

Trong production, thường cần `on(job,instance,cluster)` hoặc thậm chí **không cần `on`** khi hai nguồn đã có cùng bộ nhãn và đủ một-một.

### Có `group_right`

Với comparison không `bool` có `group_right`, **tên phía phải** được giữ (ngoại lệ của quy tắc tên phía trái). Nhưng khi dùng thêm `bool`, kết quả **không còn tên metric**.

**Không suy rằng `on`, `ignoring` và `group_right` có cùng quy tắc đối với tên:** `on` thay khóa matching, `group_right` thay phía nhiều và có ngoại lệ tên, `bool` đổi ngữ nghĩa giá trị của phép so sánh.

## 14. Set operators: `and`, `or`, `unless` không làm toán số

Ba phép tập hợp chạy trên **instant vectors**:

- `and`: giữ phần tử LHS **khi có match** bên RHS.
- `unless`: giữ phần tử LHS **khi không có match** bên RHS.
- `or`: lấy **toàn bộ LHS**, thêm các phần tử RHS **chưa có match** với LHS.

Chúng kiểm tra **sự tồn tại của series theo khóa**, không nhân/chia/cộng các sample values.

### A. `and`: lọc theo sự hiện diện, giữ LHS nguyên vẹn

```promql
up{job="api"}
and on(instance)
api_build_info
```

Nếu `api_build_info` có series cho `instance="a"` nhưng không có cho `instance="b"`:

```text
up{job="api",instance="a"} 1
```

**Giữ tên `up`, giữ giá trị `up` và nhãn LHS `job/instance`.** Nhãn `team` của RHS **không tự được copy** vào kết quả chỉ vì ta dùng `on(instance)`.

### B. `unless`: lọc những series thiếu cặp

```promql
up{job="api"} == 1
unless on(instance)
api_build_info
```

Nếu A có info, B không có info và cả hai đều UP, kết quả sẽ giữ `up{instance="b"} 1`. Tên và nhãn kết quả xuất phát từ phía trái.

### C. `or`: lấy phần tử từ hai nguồn khi cần

```promql
up{job="api"} or on(instance) api_build_info
```

Nếu A xuất hiện cả hai vế và B chỉ xuất hiện RHS, LHS của A được ưu tiên, RHS của B được bổ sung. **Kết quả có thể chứa các phần tử xuất phát từ hai metric names khác nhau.** Không gọi đây là phép cộng; không nghĩ các nhãn RHS sẽ tự gắn lên LHS.

### Giá trị 0 vẫn là “có mặt”

Một `up=0` là một **phần tử tồn tại**; với set operators, nó vẫn có thể match. `and` không kiểm tra RHS bằng 1 hay không; nó chỉ kiểm tra **RHS có series**. Muốn lọc RHS theo trạng thái `=1`, phải đặt comparison rõ:

```promql
some_metric
and on(instance)
(up{job="api"} == 1)
```

### Không dùng `group_left`/`group_right` với set operators

`and`, `or`, `unless` hoạt động bằng sự hiện diện nên có thể match các bộ có nhiều phần tử qua `on`/`ignoring`; không được dùng group modifiers theo cú pháp:

```text
# Sai: set operators không hỗ trợ group_left.
a and on(instance) group_left b
```

## 15. Matching key của `and/or/unless` không phải nhãn đầu ra

```promql
up{job="api"} and on(instance) api_build_info
```

Điều kiện `on(instance)` nói “mỗi series LHS được coi là match khi RHS có cùng `instance`”; **nó không yêu cầu output chỉ gồm nhãn instance**. Kết quả của `and` vẫn giữ **tên metric và toàn bộ nhãn của LHS**.

So sánh với phép số học:

```promql
api_requests_rate5m
*
on(instance) group_left(team)
api_build_info
```

Phép số học:

- Dùng `on(instance)` để tìm cặp.
- Dùng `group_left(team)` để cho phép RHS cấp một metadata series và đưa `team` vào output.
- Bỏ tên metric.
- Không mang về **giá trị** của RHS theo kiểu `and`, mà nhân các giá trị số (vì info metric thường bằng 1).

Hai biểu thức đều dùng `on(instance)` nhưng **bộ nhãn đầu ra không như nhau**. Không dùng một quy tắc “on luôn xóa nhãn X khỏi output” áp cho mọi loại toán tử.

## 16. Aggregation: `sum by` và `sum without` thay cả tên lẫn nhãn

Aggregation operators như `sum`, `avg`, `min`, `max`, `count`, `group`, `stddev` tổng hợp instant vectors theo khóa nhãn.

### A. `sum by(job)`

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Kết quả điển hình:

```text
{job="api"} 35
```

`instance`, `status`, `method` đã bị bỏ khỏi nhóm; **tên metric cũng không còn**. Giá trị `35` là dữ liệu ví dụ, không khẳng định tổng rate của bất kỳ cluster thật.

### B. `sum by(job,service)`

```promql
sum by (job, service) (
  api_requests_rate5m
)
```

Giữ hai nhãn `job` và `service`, trả một series cho mỗi bộ giá trị khác nhau. Kết quả minh họa:

```text
{job="api",service="orders"} 30
```

### C. `sum without(instance)`

```promql
sum without (instance) (
  api_requests_rate5m
)
```

Loại `instance` **và tên metric**, nhưng giữ các nhãn thường **khác `instance`** (ví dụ `job`/`service`; nếu nguồn còn `pod`, `region`, `version`, các nhãn ấy tiếp tục tách nhóm).

**Kinh nghiệm:** `by(...)` thường giúp xác định schema đầu ra rõ ràng; `without(...)` hữu ích khi muốn giữ tất cả nhãn còn lại, nhưng khi metric mới xuất hiện nhãn mới, số nhóm có thể tăng ngoài ý muốn.

### D. Trường hợp cố ý nhóm theo `__name__`

Vì `__name__` là nhãn đặc biệt, khi chủ động đưa `__name__` vào `by(...)` thì nhóm được phân biệt theo tên metric. Tuy nhiên đây là **trường hợp có chủ ý**, không phải cách đặt tên an toàn cho mọi phép tổng hợp. Với recording rules, nên gán **tên mới phản ánh phép tính** và tránh dựa vào việc danh tính metric gốc “tự sống sót” qua chuỗi operators.

## 17. `topk` và `bottomk` khác `sum`: giữ series gốc

`topk(k,v)` và `bottomk(k,v)` chọn một **tập con các phần tử đầu vào** dựa theo giá trị, thay vì gộp tất cả thành một phần tử/nhóm. Vì thế chúng **giữ bộ nhãn gốc, bao gồm tên metric, của các phần tử được chọn**.

```promql
topk(2, node_load1{job="node"})
```

Ví dụ đầu vào:

```text
node_load1{instance="node-a",job="node"} 5.0
node_load1{instance="node-b",job="node"} 3.0
node_load1{instance="node-c",job="node"} 1.0
```

Đầu ra:

```text
node_load1{instance="node-a",job="node"} 5.0
node_load1{instance="node-b",job="node"} 3.0
```

### `topk by(job)` không xóa các nhãn còn lại

```promql
topk by (job) (2, node_load1)
```

`by(job)` ở đây dùng để **chia nhóm chọn top 2**, nhưng phần tử được chọn vẫn giữ **toàn bộ nhãn nguồn** như `instance`. Đừng nhầm `topk by(job)` với `sum by(job)`: cái trước chọn series; cái sau **tạo series tổng hợp** với schema mới.

### `count_values()` tạo thêm nhãn

```promql
count_values("state", up{job="api"})
```

Trả số lượng series theo giá trị sample và đưa giá trị ấy vào nhãn `state`. Kết quả không giữ nguyên nhãn `instance` của từng sample; nó là aggregation tạo các nhóm mới. Không nhầm `"state"` với phép gắn metadata của `group_left`.

## 18. Tên metric đầu ra không phải kiểu dữ liệu hoặc đơn vị mới

Vì các phép toán có thể bỏ tên metric, người dùng thường cố suy “tên cũ” để tạo legend:

```promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

Đây là **CPU non-idle (%)** theo instance, **không phải** `node_cpu_seconds_total`. Việc mất `__name__` phản ánh sự thay đổi ngữ nghĩa đại lượng: Counter seconds đã thành tỷ lệ phần trăm.

### Không dựa vào `__name__` làm label duy nhất của panel

Khi hiển thị Grafana:

- Nếu query dùng arithmetic/aggregation, legend `{{__name__}}` có thể trống.
- Dùng nhãn còn lại như `{{instance}}`, `{{service}}`, `{{cluster}}` hoặc tên panel phản ánh ý nghĩa.
- Nếu cần tên chuỗi cố định để chia sẻ giữa dashboard và alerts, tạo **recording rule** với `record:` rõ ràng.

### Hàm khác toán tử

Một số hàm PromQL thay đổi giá trị, một số giữ hoặc biến đổi nhãn (ví dụ `label_replace`, `label_join`). **Không áp quy tắc “mọi hàm đều bỏ tên” một cách máy móc**. Bài tập trung vào **toán tử**; với hàm cụ thể, đọc chữ ký và tài liệu chính thức hoặc kiểm tra kết quả bằng Table/API.

## 19. Recording rules đặt lại tên và tạo series mới

Recording rule giúp lưu biểu thức thành một **metric mới** có schema nhãn rõ ràng:

```yaml
groups:
  - name: api-derived-metrics
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: service:http_errors_5xx:ratio5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api",status=~"5.."}[5m])
          )
          /
          sum by (cluster, service) (
            rate(http_requests_total{job="api"}[5m])
          )
```

Điều cần hiểu:

1. `sum by(cluster,service)` tạo series kết quả chỉ còn các nhãn nhóm đó.
2. Phép chia bỏ tên metric ở kết quả trung gian.
3. `record: service:http_errors_5xx:ratio5m` **đặt tên mới** cho series recording rule được ghi vào TSDB.
4. Với hai services khác nhau, kết quả vẫn có hai series vì nhãn `service` phân biệt chúng; nếu bỏ `service` ở aggregation, hai dịch vụ có thể bị gộp.

**Không đặt một bản ghi tốc độ thành `*_total`** như thể đó là Counter tích lũy. Các tỷ lệ/tốc độ cần tên và đơn vị thể hiện đúng phép đo, tránh người dùng gọi `rate()` lần nữa trên chuỗi đã là rate.

### Gắn nhãn bổ sung ở recording rule

```yaml
groups:
  - name: host-derived-metrics
    rules:
      - record: instance:node_cpu_non_idle:ratio5m
        expr: |
          1 - avg by (cluster, instance) (
            rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
          )
        labels:
          owner: platform
```

`labels` trên recording rule bổ sung/ghi đè nhãn theo cấu hình, nhưng **không cứu được khóa định danh đã bị gộp sai trước đó**. Ở biểu thức này cần chắc chắn `cluster` và `instance` còn phân biệt host thực tế.

## 20. Native histograms và toán tử: có khi mất phần tử chứ không chỉ mất tên

Trong Prometheus có hỗ trợ native histogram, sample trong instant vector có thể là **float** hoặc **histogram**. Cùng một phép toán trên giá trị histogram có thể hợp lệ hoặc không, độc lập với chuyện **giữ/bỏ tên metric**.

| Toán tử trên native histogram | Kết quả / ghi chú |
| --- | --- |
| `histogram * scalar` | Hợp lệ; nhân bucket populations, count, sum |
| `histogram / scalar` | Hợp lệ khi histogram **ở bên trái** |
| `scalar / histogram` | Không hợp lệ; phần tử bị loại và có info annotation |
| `histogram + histogram` | Hợp lệ với mẫu tương thích; có cảnh báo về counter resets/layout khi cần |
| `histogram - histogram` | Hợp lệ khi tương thích; kết quả mang ngữ nghĩa gauge histogram |
| `histogram * histogram` | Không hợp lệ; phần tử bị loại |
| `histogram == histogram` | Comparison hợp lệ khi các mẫu được match tương thích |
| `histogram > histogram` | Không hợp lệ; phần tử bị loại |
| `float == histogram` | Không hợp lệ; phần tử bị loại |

Khi bị loại vì kiểu mẫu không tương thích, một series có thể **không xuất hiện** ở kết quả dù matching labels hợp lệ. API có thể trả `warnings`/`infos`; phải kiểm tra trước khi kết luận chỉ là lỗi nhãn.

### Tổng hợp histogram không phải phép gộp nhãn vô điều kiện

```promql
# Classic histogram: mỗi bucket là Counter float riêng
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)

# Native histogram, chỉ đúng khi nguồn có native histogram samples
histogram_quantile(
  0.95,
  sum by (cluster, service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Classic cần giữ `le` cho các ranh giới bucket, native histogram không dùng các series `le` riêng. Các biểu thức đều có thể **không còn tên metric gốc** ở đầu ra. Dù tên bị bỏ, vẫn phải giữ `cluster`/`service` nếu muốn p95 theo dịch vụ.

## 21. Chuyện gì xảy ra khi không có cặp match?

Trong arithmetic và comparison vector/vector mặc định, **không có cặp match = không có phần tử kết quả**.

```text
LHS:
  a{instance="api-1",job="api"} 10
  a{instance="api-2",job="api"} 20

RHS:
  b{instance="api-1",job="api"} 2
  # không có api-2
```

```promql
a / b
```

Kết quả:

```text
{instance="api-1",job="api"} 5
# Không có phần tử cho api-2
```

### `bool` không lấp thiếu matching

```promql
a > bool b
```

Cho `api-1`, kết quả 1 hoặc 0 tùy so sánh. Với `api-2` **không có RHS**, nó vẫn biến mất. Không có công thức `bool` nào sinh phần tử cho một series chưa từng tồn tại.

### `or vector(0)` không lấp 0 cho mọi instance

```promql
a / b or vector(0)
```

`vector(0)` là **một phần tử không nhãn**. Nó không mang `instance="api-2"` nên không khôi phục được schema thiếu; thậm chí có thể thêm một phần tử 0 không nhãn gây hiểu sai.

### Fill modifiers experimental: phải kiểm tra phiên bản

Tài liệu Prometheus hiện hành có các modifiers **experimental** `fill(v)`, `fill_left(v)`, `fill_right(v)`, cần cờ `--enable-feature=promql-binop-fill-modifiers`. Chúng có thể cung cấp giá trị thay thế khi chỉ **một phía match bị thiếu**, nhưng:

- Không hoạt động khi **cả hai phía cùng không có series**.
- Không dùng cho set operators `and`/`or`/`unless`.
- Có giới hạn với native histogram; giá trị fill là float literal.
- Có thể tạo `+Inf`/`NaN` nếu dùng phép chia cho số 0 thay thế.
- Không phải giải pháp thay thế cho `up`, discovery/inventory hay cảnh báo thiếu dữ liệu.

Chỉ bật tính năng experimental sau khi kiểm tra hỗ trợ theo phiên bản và đánh giá rủi ro production; **không giả định mọi Prometheus đều hiểu các modifiers này**.

## 22. Làm sao phát hiện collision và many-to-many?

Hai lỗi phổ biến:

1. **Một bên có nhiều series cùng match một khóa**, trong khi query yêu cầu one-to-one.
2. **Phía được coi là “one” không duy nhất**, dù đã thêm `group_left` hoặc `group_right`.

### A. Đếm nhóm theo khóa trước khi ghép

```promql
# Bao nhiêu series lỗi cho mỗi instance?
count by (job, instance, service) (
  api_errors_rate5m
)

# Mỗi instance có đúng một total series?
count by (job, instance, service) (
  api_requests_rate5m
)

# Metadata có thực sự duy nhất theo khóa dự định không?
count by (job, instance, service) (
  api_build_info
)
```

Nếu metadata count có kết quả `> 1` trên một khóa, `group_left(team,region)` không thể tự quyết “chọn bản metadata nào”. Phải xử lý nguồn trùng, trạng thái rollout hoặc thay khóa nhận diện.

### B. Kiểm tra nhãn trước và sau

Trong Prometheus expression browser:

```promql
# Bên trái
api_errors_rate5m

# Bên phải
api_requests_rate5m

# Sau ghép
api_errors_rate5m / ignoring(status) group_left api_requests_rate5m
```

Xem **Table** để so cả tên metric, nhãn và value; **Graph** giúp quan sát khi tập thành viên thay đổi theo rollout, nhưng Table thường dễ phát hiện nhãn biến mất.

### C. Không ghép nhiều-nhiều bằng cách ép modifier

Không có `group_both` để cho phép mọi phần tử A kết hợp mọi phần tử B trong arithmetic. Nếu cả hai phía đều nhiều series cho cùng một khóa, cần **tổng hợp ít nhất một bên cho đúng mức nhóm** hoặc xác định khóa matching chi tiết hơn.

Ví dụ muốn tỷ lệ lỗi theo service:

```promql
sum by (cluster, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

Hai vế đã được aggregation thành **một series/cluster/service**. Không cần `group_left` hay `group_right`; kết quả giữ `cluster` và `service`, mất tên metric gốc.

## 23. Các truy vấn vận hành mẫu: theo dõi chính xác bộ nhãn

### A. CPU non-idle theo host

```promql
100 * (
  1 - avg by (cluster, instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

Đầu ra là phần trăm, có nhãn `cluster`/`instance` nếu chúng hiện diện trong nguồn; **không còn tên metric `node_cpu_seconds_total`**.

### B. RAM available ratio theo host

```promql
node_memory_MemAvailable_bytes{job="node"}
/
node_memory_MemTotal_bytes{job="node"}
```

Đầu ra mất tên metric; nếu hai vế có nhãn khác biệt như `exported_instance` hoặc `source`, có thể cần chuẩn hóa schema/chọn matcher cẩn thận, không mặc nhiên ghép chỉ theo `instance` nếu nhiều cluster trùng tên.

### C. Gắn team vào instance CPU series

Giả sử một `node_host_info` có **một series/host** với giá trị 1 và nhãn `team`.

```promql
rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
*
on(cluster, instance) group_left(team)
node_host_info
```

Phép nhân 1 không đổi CPU idle rate; kết quả vẫn theo từng `cpu` và có thêm `team`. Tên metric bị bỏ; nên ghi kết quả tổng hợp có tên mới nếu muốn dùng lại lâu dài.

### D. Chỉ chọn host có metadata hợp lệ

```promql
up{job="node"}
and on(cluster, instance)
node_host_info
```

Khác phép nhân, `and` **chỉ lọc** và **giữ tên/nội dung LHS `up`**, không thêm `team`.

### E. Lọc exporter down

```promql
up{job="node"} == 0
```

Đầu ra **giữ `up`**. Nếu muốn 0/1 theo mọi target đang được scrape:

```promql
up{job="node"} == bool 0
```

đầu ra mất tên `up` và nhận các giá trị 0/1 theo kết quả so sánh, vẫn **không tự có phần tử cho target đã mất khỏi discovery**.

## 24. Debug nhãn và tên trong Grafana, recording rules và API

### Bước 1 — Chạy từng vế riêng

```promql
api_errors_rate5m
api_requests_rate5m
```

Kiểm tra có **cùng nguồn cluster/job/instance** không, có nhãn `status`, `team` hoặc nhãn mới phát sinh sau deploy không.

### Bước 2 — Dùng phép toán đơn giản để thấy tên biến mất

```promql
up{job="api"}
up{job="api"} + 0
up{job="api"} == 0
up{job="api"} == bool 0
```

So bộ nhãn và `__name__` trong Table. Đừng so những kết quả chỉ theo “số dòng” vì filter có thể làm rơi các phần tử theo điều kiện.

### Bước 3 — Thử matching có khóa rõ ràng

```promql
api_errors_rate5m{status="500"}
/
on(job, instance, service)
api_requests_rate5m
```

Nếu rỗng, kiểm tra nhãn `job,instance,service` của cả hai vectors. Nếu lỗi many-to-many, kiểm tra count theo khóa như mục 22.

### Bước 4 — Kiểm tra `group_left` và schema mới

```promql
api_requests_rate5m
*
on(job, instance, service) group_left(team, region)
api_build_info
```

Mong đợi thêm `team`/`region` và **bỏ tên metric**. Nếu thiếu metadata, phần tử tương ứng **biến mất** khỏi phép nhân theo chế độ mặc định; không tự giữ nguyên value.

### Bước 5 — Xem JSON qua API

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="api"} + 0' \
  'http://127.0.0.1:9090/api/v1/query'
```

Trong `data.result[*].metric`, kiểm tra nhãn `__name__` có còn không. Sau đó thay query bằng `up{job="api"} == 0`, `up{job="api"} == bool 0` để so.

### Bước 6 — Tạo legend Grafana theo nhãn hữu ích

Nếu query là error ratio theo `service`:

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
/
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

Đặt legend theo `{{cluster}} / {{service}}` (theo syntax panel/plugin phù hợp) thay vì chỉ `{{__name__}}`. Tỷ lệ thường **không có tên metric** sau phép chia.

## 25. Những lỗi hay gặp: đúng công thức nhưng sai schema

| Lỗi | Triệu chứng | Cách sửa |
| --- | --- | --- |
| Cho rằng `up + 0` vẫn tên `up` | Legend `__name__` trống | Dùng legend từ labels hoặc recording rule |
| Cho rằng `up == 0` trả giá trị 1 khi đúng | Bảng hiện `up=0` | Nhớ comparison mặc định **lọc**, không đổi sang Boolean |
| Cho rằng `up == bool 0` giữ tên `up` | Tên metric biến mất | `bool` chủ động tạo 0/1 và bỏ tên |
| Cho rằng `on(instance)` luôn giữ mọi nhãn hai vế | Mất `job`/`service` trong arithmetic 1–1 | Chọn khóa và output schema phù hợp |
| Cho rằng `ignoring(status)` tự giữ `status` | Không còn `status` ở phép ghép một-một | Nếu LHS nhiều status và cần giữ, dùng `group_left` |
| Cho rằng `group_left(team)` lấy `team` từ LHS | Không có nhãn hoặc query lỗi | `group_left` sao chép từ **RHS (phía một)** |
| Dùng `group_right` khi LHS là phía nhiều | Lỗi uniqueness | Chọn đúng phía nhiều, đảo vế kèm sửa phép toán khi cần |
| Cho rằng `and on(instance)` thêm nhãn từ RHS | Metadata `team` không được gắn | Dùng arithmetic `* on(...) group_left(team)` với info metric 1 |
| Dùng `and` mà RHS có value 0 | LHS vẫn được giữ | Set ops xét **sự hiện diện**, không xét giá trị |
| Cho rằng `or` cộng hai metric | Kết quả trộn hai tập series | `or` là hợp tập, trái ưu tiên, không cộng |
| Dùng `sum by(job)` rồi tìm nhãn `instance` | Không thấy instance | `sum by` chỉ giữ nhãn nhóm |
| Dùng `topk by(job)` nhưng nghĩ mất `instance` | Vẫn nhiều series/instance | `topk` chọn series gốc nên giữ nhãn nguồn |
| Khóa `on(instance)` quá rộng | Cross-cluster hoặc many-to-many | Giữ `cluster`, `job`, `instance` theo danh tính thật |
| RHS của `group_left` trùng info metric | Lỗi `multiple matches` | Đảm bảo 1 info series/matching key |
| Phép toán native histogram kiểu không hợp lệ | Mất phần tử, query có annotations | Kiểm tra sample type/operator và API warnings |
| Nghĩ `bool` khôi phục target đã mất | Không có phần tử cho instance bị drop | Kiểm tra `absent`, `up` và inventory |
| Dùng `or vector(0)` thay mọi No data | Series 0 không nhãn gây hiểu nhầm | Giữ No data rõ ràng, alert missing metrics riêng |
| Đặt record `*_total` cho rate/ratio | Người khác gọi `rate()` lại | Đặt tên theo đại lượng/đơn vị mới |

## 26. Bài tập có đáp án

### Bài 1 — Tên của `up + 0`

**Đề:** `up{job="api",instance="a"}=1`. Kết quả của `up + 0` tên gì?

**Đáp án:** Không có tên metric; giá trị vẫn 1, nhãn `job/instance` được giữ. Phép arithmetic vector/scalar bỏ `__name__` kể cả khi cộng 0.

### Bài 2 — Lọc với `== 0`

**Đề:** A có `up=1`, B có `up=0`. Biểu thức `up == 0` tạo những phần tử nào?

**Đáp án:** Chỉ B, với **giá trị gốc 0** và **tên metric `up`**. A bị lọc.

### Bài 3 — Cùng dữ liệu với `bool`

**Đề:** Kết quả `up == bool 0`?

**Đáp án:** A có 0, B có 1, **không có tên metric**. Nếu C không có series `up` ở input thì không có dòng C.

### Bài 4 — `on(instance)` và nhãn nguồn

**Đề:** `a{instance="x",env="prod"} 10` và `b{instance="x",env="dev"} 2`. `a / on(instance) b` trả gì?

**Đáp án:** Với cặp input này và không có series trùng khóa, kết quả **`{instance="x"} 5`**. Nhãn `env` không dùng để match và không được giữ trong output arithmetic một-một theo `on(instance)`; tên metric bị bỏ. Cần cân nhắc nguy cơ ghép nhầm hai môi trường.

### Bài 5 — `ignoring(status)` nhưng nhiều trạng thái

**Đề:** LHS có hai lỗi `500` và `503` cho cùng instance; RHS có một total. Vì sao `LHS / ignoring(status) RHS` lỗi?

**Đáp án:** Sau khi bỏ `status` khỏi matching key, hai phần tử LHS match cùng một RHS. Muốn **giữ hai status**, dùng `/ ignoring(status) group_left RHS`. Muốn **tổng error ratio**, tổng hợp rate lỗi trên cùng khóa trước rồi chia.

### Bài 6 — Metadata từ RHS

**Đề:** `api_requests_rate5m * on(job,instance,service) group_left(team) api_build_info`, với info value 1 và team checkout.

**Đáp án:** Giá trị rate giữ nguyên, thêm `team="checkout"` từ RHS và bỏ tên metric. Nếu info series không tồn tại, phần tử rate không tự được giữ.

### Bài 7 — `and` có bổ sung `team` không?

**Đề:** `up and on(instance) api_build_info` trả gì nếu thông tin team chỉ nằm ở RHS?

**Đáp án:** Giữ `up` phía trái cho những instance có info; **không** thêm nhãn `team`. `and` chỉ kiểm tra sự hiện diện.

### Bài 8 — `or` là phép gì?

**Đề:** `a or b` có cộng hai giá trị của cùng một matching key không?

**Đáp án:** Không. `or` là hợp; khi có match, phần tử LHS được giữ, RHS tương ứng không được thêm. Các phần tử RHS không match có thể được thêm và giữ tên/nhãn gốc của RHS.

### Bài 9 — `sum by(job)` và `topk by(job)`

**Đề:** Cùng input `node_load1{job="node",instance="a"}` và `{instance="b"}`, hai phép khác nhau thế nào?

**Đáp án:** `sum by(job)` tạo **một giá trị tổng/`job`**, bỏ `instance` và tên metric; `topk by(job)(1,node_load1)` chọn **một series nguồn tốt nhất/`job`**, vẫn giữ tên `node_load1` và nhãn `instance`.

### Bài 10 — Comparison với `group_right`

**Đề:** Khi comparison không `bool` dùng `group_right`, tên metric từ bên nào được giữ?

**Đáp án:** **Bên phải (RHS)** là ngoại lệ theo tài liệu Prometheus; khi thêm `bool` thì tên bị bỏ. Không nhầm với arithmetic `group_right` vì arithmetic luôn bỏ tên.

### Bài 11 — Tại sao rate error ratio mất tên?

**Đề:** Tử và mẫu đều là biểu thức `sum by(service)(rate(...))`, rồi chia nhau.

**Đáp án:** Aggregation đã tạo series tổng hợp theo `service`; phép chia là arithmetic vector/vector nên kết quả **không có `__name__`** nhưng giữ `service`. Đặt recording rule có tên như `service:http_errors:ratio5m` nếu cần dùng lại.

### Bài 12 — Native histogram bị mất series

**Đề:** Hai series có cùng matching key nhưng một bên float sample, bên kia native histogram sample; dùng `+`.

**Đáp án:** Đây là phép toán không hợp lệ cho tổ hợp float/histogram; phần tử có thể bị **loại** và trả info annotation. Không kết luận ngay là vì labels không khớp.

### Bài 13 — Hai cluster có cùng instance

**Đề:** `on(instance)` ghép node `instance="node-1"` ở hai cluster khác nhau, gây many-to-many hoặc kết quả sai.

**Đáp án:** Dùng khóa đủ phân biệt như `on(cluster,job,instance)`, sửa metadata/target labels nếu cần và kiểm tra uniqueness trước khi ghép.

## 27. Checklist review một phép ghép vector

1. Đây là **arithmetic, comparison, set operator hay aggregation**?
2. Sau toán tử, giá trị là **phép tính mới**, **giá trị gốc được lọc**, hay **giá trị 0/1**?
3. Phép arithmetic có bỏ `__name__` như mong đợi không?
4. Với comparison, có `bool`, `on` hay `group_right` làm đổi quy tắc tên metric không?
5. Với `and/or/unless`, có giữ nguồn **LHS/RHS** đúng quy tắc không?
6. **Matching key** đang là tất cả nhãn phù hợp, `on(...)` hay `ignoring(...)`?
7. Những nhãn nào sẽ có mặt **ở output**, khác với những nhãn chỉ dùng để match?
8. Khóa matching có đủ phân biệt `cluster`/`job`/`instance` không?
9. Mỗi khóa có **đúng một phần tử** ở bên cần unique không?
10. Nếu dùng `group_left`, phía trái có thật sự là phía nhiều không và nhãn thêm lấy từ RHS?
11. Nếu dùng `group_right`, phía phải có thật sự là phía nhiều không và nhãn thêm lấy từ LHS?
12. Nếu dùng set operator, đã tránh `group_left`/`group_right` và không nhầm hiện diện với giá trị 1?
13. Nếu dùng `sum by(...)`, đã giữ những nhãn thiết yếu cho dashboard/alert như `service` và `cluster`?
14. Nếu dùng `topk`, đã hiểu nó **giữ các series nguồn** chứ không tạo tổng một series/nhóm?
15. Nếu native histogram hiện diện, phép toán có hỗ trợ sample types và có warning/info nào không?
16. Nếu một phía mất series, đã xác định **No data** khác số 0, `bool` không tự lấp thiếu?
17. Metadata info metric có đúng **một series/matching key** và không nhân nổ series?
18. Sau phép số học, legend Grafana có dùng nhãn hữu ích thay vì chỉ `__name__`?
19. Nếu biểu thức dùng lặp lại, recording rule có tên và nhãn phản ánh **đại lượng mới**?
20. Đã kiểm tra đầu ra trong Table/API, so cả **tên metric, nhãn và giá trị**, thay vì chỉ nhìn đường Graph?

**Tổng kết:** Trong PromQL, **toán tử là một phần của schema đầu ra**. Arithmetic biến giá trị và bỏ tên metric; comparison mặc định lọc, thường giữ tên phía trái nhưng có ngoại lệ `bool`/`on`/`group_right`; `and`/`unless` giữ phần tử phía trái, `or` hợp phần tử các phía; `sum by` tạo nhóm và bỏ các nhãn ngoài khóa, còn `topk` giữ các series gốc. `on`, `ignoring`, `group_left` và `group_right` không chỉ quyết định **ghép được hay không** mà còn ảnh hưởng các nhãn xuất hiện ở kết quả. Hiểu các quy tắc này giúp tránh dashboard Grafana mất legend, recording rules trùng series và cảnh báo sai nhóm khi hệ thống mở rộng.

### Tài liệu chính thức

- [Prometheus – Operators: arithmetic, comparisons, bool, sets, aggregation](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – Querying basics: data types và label matchers](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Query functions: label_replace, label_join và native histograms](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Data model: metric name, labels và time series](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus – Naming of metrics and labels](https://prometheus.io/docs/practices/naming/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
