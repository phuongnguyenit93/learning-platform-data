# Bổ sung nhãn từ metric thông tin vào kết quả tính toán

## Mục tiêu bài học

Một biểu đồ request rate có thể cho thấy chính xác lưu lượng theo `job` và `instance` nhưng thiếu `cluster`, `team`, `region` hoặc `version` để phân nhóm trong Grafana. Những nhãn này đôi khi nằm ở một metric thông tin riêng, chẳng hạn `target_info` hoặc `kube_pod_info`, thay vì nằm trên counter cần tính toán.

PromQL cho phép **ghép hai instant vectors theo khóa nhãn** để mang các nhãn mô tả từ metric thông tin sang kết quả tính toán. Cách làm thường gặp là:

~~~promql
rate(http_requests_total[5m])
* on (job, instance) group_left (cluster, team)
target_info
~~~

Biểu thức này chỉ đúng khi cấu trúc dữ liệu thỏa hợp đồng: rate ở phía trái mang `job` và `instance`, `target_info` có **tối đa một series** cho mỗi cặp khóa tại thời điểm đánh giá, `target_info` có giá trị **1**, và các nhãn `cluster`/`team` là nhãn cần bổ sung chứ không phải nguồn dữ liệu bất thường.

Bài thuộc chương **Ghép vector** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`, nơi kết nối thu thập metrics, scrape/discovery, relabeling, PromQL, recording/alerting rules, Grafana và kiểm soát cardinality. Sau bài này, bạn có thể:

1. Giải thích bản chất **info metric** và phân biệt nhãn định danh với nhãn mô tả.
2. Chọn khóa ghép `on(...)` phù hợp, hiểu `group_left(...)` và `group_right(...)`.
3. Dự đoán cụ thể kết quả trước/sau join, gồm giá trị, tên metric và tập nhãn.
4. Đưa metadata vào kết quả `rate()`, `increase()` hoặc aggregation mà không phá counter-reset semantics.
5. Phát hiện info series trùng khóa, metadata cũ/stale, mất dữ liệu khi không có match và thay đổi nhãn làm tăng cardinality.
6. Phân biệt join truyền thống với hàm `info()` thử nghiệm của Prometheus hiện đại.
7. Kiểm tra bằng PromQL, query API, recording/alerting rules và dashboard theo tiêu chí vận hành.

**Nguyên tắc:** Chỉ “mượn nhãn” qua join khi **đúng khóa định danh, phía thông tin duy nhất cho mỗi khóa, giá trị phép toán không bị làm sai và dữ liệu metadata thực sự có mặt**.

## 1. Vì sao metric kết quả thường thiếu nhãn mô tả?

Ví dụ ứng dụng xuất counter:

~~~text
http_requests_total{job="payment-api",instance="10.0.1.10:8080",method="GET",code="200"} 12000
http_requests_total{job="payment-api",instance="10.0.1.10:8080",method="POST",code="500"} 180
http_requests_total{job="payment-api",instance="10.0.1.11:8080",method="GET",code="200"} 15000
~~~

Sau `rate(http_requests_total[5m])`, Prometheus trả những tốc độ theo `job`, `instance`, `method`, `code`. Nhưng người vận hành muốn nhóm:

- Theo **`team`** để phân quyền xử lý alert.
- Theo **`cluster`** hoặc **`region`** để so sánh khu vực.
- Theo **`version`** để kiểm tra deploy có làm lỗi tăng không.
- Theo **`node`** để tìm Pod nằm trên host nào.

Không phải tất cả nhãn này đều cần gắn vào mọi metrics của ứng dụng ngay lúc scrape. Nguồn thông tin có thể đã xuất một metric metadata riêng. Khi đó có thể **enrich tại thời điểm truy vấn** thay vì thay đổi instrumentation/relabeling.

### 1.1. Metric thông tin là gì?

Info metric thường mang giá trị **1**; thông tin thực nằm trong **nhãn**:

~~~text
# HELP target_info Metadata about a scrape target.
# TYPE target_info gauge
target_info{
  job="payment-api",
  instance="10.0.1.10:8080",
  cluster="prod-east",
  team="payments",
  version="v1.8"
} 1
~~~

Với định dạng Prometheus text thực tế, một sample cần nằm trên **một dòng**. Ví dụ đầy đủ có thể được viết:

~~~text
target_info{job="payment-api",instance="10.0.1.10:8080",cluster="prod-east",team="payments",version="v1.8"} 1
~~~

Ý tưởng của info metric:

- **`job` và `instance`** là các nhãn dùng để **định danh/ghép** trong ví dụ.
- **`cluster`, `team`, `version`** là nhãn **mô tả** cần copy vào vector kết quả.
- Giá trị mẫu **1** giúp phép nhân với rate **không đổi giá trị số**.
- Tên `target_info` là một metric phổ biến trong bối cảnh OpenTelemetry/Prometheus, nhưng **không được mặc định rằng mọi target đều xuất nó** hoặc nó luôn có đúng những nhãn ví dụ trên.

Trong mô hình dữ liệu Prometheus thông thường, **tất cả nhãn đều thuộc định danh series**, kể cả nhãn `team`/`version`. Việc gọi chúng là “data labels” của một info metric là **quy ước logic** phục vụ ghép metadata, không có nghĩa TSDB bỏ qua chúng trong series identity.

### 1.2. Khi nào nên dùng info metric?

| Nhu cầu | Hướng xử lý | Đánh đổi |
|---|---|---|
| Mọi query và alert đều cần `cluster` ổn định | Gắn nhãn qua `relabel_configs` hoặc `external_labels` phù hợp | Dễ dùng, nhưng nhãn có mặt trên nhiều series |
| Chỉ một số dashboard cần `team`/`version` | Join với info metric ở PromQL | Tiết kiệm nhãn khi ingest, nhưng tăng chi phí/độ phức tạp query |
| Metadata động theo pod/node | Info metric có khóa target ổn định | Phải xử lý staleness, thay đổi nhãn và duplicate |
| Metadata phục vụ nhiều hệ thống | Resource metadata qua OpenTelemetry/`target_info` | Có thể dùng `info()` thử nghiệm, cần version/feature flag |
| Nhãn có cardinality cực cao như request ID | **Không đưa vào metrics labels** | Dùng logs/traces cho dữ liệu từng sự kiện |

Join không tự làm metadata chính xác hoặc miễn phí. Nó chỉ kết hợp **những series đã tồn tại** theo quy tắc PromQL.

## 2. Hai tầng định danh phải phân biệt

### 2.1. Identity của time series trong TSDB

Một series được nhận diện bởi **metric name và tất cả label pairs**. Hai series:

~~~text
target_info{job="payment-api",instance="a:8080",team="payments"} 1
target_info{job="payment-api",instance="a:8080",team="platform"} 1
~~~

là **hai time series khác nhau** ở góc nhìn Prometheus vì `team` khác nhau, mặc dù người học có thể xem chúng cùng mô tả target `job="payment-api",instance="a:8080"` ở hai thời kỳ.

### 2.2. Khóa ghép được xác định bởi on/ignoring

Trong query:

~~~promql
rate(http_requests_total[5m])
* on (job, instance) group_left (team)
target_info
~~~

PromQL chỉ dùng `job` và `instance` làm **matching key**. Dù info metric còn `cluster`, `version`, chúng **không tham gia vào khóa ghép** này.

Đó là điều kiện cần để mang nhãn từ info series sang kết quả của rate. Nhưng nếu đồng thời có hai `target_info` cùng `job,instance` mà khác `team`, vế phải trở thành **nhiều phần tử cho một khóa**, dẫn đến lỗi matching.

### 2.3. Không ghép nhầm đối tượng

Nếu `job="payment-api"` xuất hiện ở nhiều cluster nhưng `instance` đều là `service:8080` thì khóa `on(job,instance)` có thể **không đủ duy nhất trên hệ thống liên cluster**. Cần thêm nhãn định danh như `cluster_id`/`tenant` nếu **cả hai phía** đều có và nó thực sự phân biệt đối tượng.

Không đưa `cluster` vào `on(...)` chỉ vì muốn mang nhãn `cluster` từ phía info: nếu rate chưa có nhãn `cluster`, matcher có thể không tìm đúng khóa, gây no-data hoặc ghép sai.

### 2.4. Sơ đồ chuyển dữ liệu

~~~mermaid
flowchart LR
    A["HTTP counter<br/>job, instance, method, code"] --> B["rate([5m])<br/>instant vector"]
    I["target_info<br/>job, instance, cluster, team, version<br/>value=1"] --> J["Khóa duy nhất<br/>job + instance"]
    B --> M["* on(job,instance)<br/>group_left(cluster,team)"]
    J --> M
    M --> O["rate giữ nguyên<br/>+ nhãn cluster,team"]
    O --> Q["sum by(cluster,team)<br/>Grafana / alerts"]
~~~

**Trình tự:** Tính đại lượng nghiệp vụ trước, chọn đúng info vector, thực hiện phép nhân với khóa ghép, sau đó tổng hợp theo metadata vừa thêm.

## 3. Cú pháp chuẩn để bổ sung nhãn

Mẫu thường gặp:

~~~promql
<instant-vector đã tính toán>
* on (<nhãn định danh>)
  group_left (<nhãn mô tả muốn thêm>)
<info metric>
~~~

Ví dụ cụ thể:

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
* on (job, instance) group_left (cluster, team)
target_info{job="payment-api"}
~~~

Mỗi thành phần có ý nghĩa độc lập:

| Thành phần | Vai trò |
|---|---|
| `rate(http_requests_total[5m])` | Vế trái, nhiều series; giá trị là request/giây |
| `*` | Phép nhân float với giá trị `1` của info; **bảo toàn số đo** |
| `on(job, instance)` | Chỉ so khớp theo hai nhãn này |
| `group_left` | Khai báo phía **trái có nhiều phần tử** cho một khóa |
| `group_left(cluster, team)` | Đồng thời copy hai nhãn từ phía **một** (bên phải) sang output |
| `target_info` | Vế phải, mỗi target nên có **một series** với giá trị 1 |

Với phép toán số học vector-vector hiện hành, tên metric `__name__` thường bị **loại khỏi output**. Đây là hành vi theo PromQL operator; đừng nhầm việc mất tên metric sau phép nhân với mất nhãn `job`/`instance`. Nếu muốn lưu kết quả có tên ổn định, hãy dùng **recording rule**.

### 3.1. Sự khác biệt giữa group_left và danh sách nhãn

~~~promql
rate(http_requests_total[5m])
* on (job, instance) group_left
target_info
~~~

Biểu thức có `group_left` nhưng **không nêu nhãn**, nên cho phép ghép nhiều-một mà **không chủ động mang thêm nhãn `cluster`/`team`** từ info. Muốn bổ sung metadata phải nêu rõ:

~~~promql
rate(http_requests_total[5m])
* on (job, instance) group_left (cluster, team)
target_info
~~~

Các nhãn trong `group_left(cluster,team)` lấy từ **phía một**; chúng không bắt buộc có mặt ở mọi info series, nhưng nếu không có thì không có giá trị để bổ sung. Không thể vừa dùng `on(cluster)` để match, vừa đưa `cluster` vào danh sách của `group_left`; với `on`, hai danh sách phải tách nhau.

### 3.2. Vì sao dùng phép nhân mà không dùng or hoặc and?

- `*` trên float samples với info value=1: bảo toàn tốc độ, mang nhãn từ phía info với `group_left`.
- `and on(...)` là **set intersection**, giữ phần tử từ phía trái nhưng **không copy nhãn** từ phía phải.
- `or` là phép **hợp** các phần tử, không phải join metadata; nó có thể đưa thêm series của info vào kết quả như dữ liệu mới.
- `+` với info value=1 làm tăng mọi giá trị lên 1, không còn đơn vị/tốc độ chính xác.
- `==` là phép so sánh/filter; dùng thay phép nhân có thể loại series một cách ngoài ý muốn.

**Giá trị info phải đúng 1.** Nếu một custom info metric có giá trị 0 hoặc 3, phép nhân sẽ biến rate thành 0 hoặc gấp 3. Không tự tin tưởng mọi metric tên `*_info` đều có sample value 1; phải đọc HELP/TYPE và kiểm tra query raw.

## 4. Ví dụ tính tay: giữ nguyên rate, bổ sung cluster và team

Xét snapshot ở thời điểm T. Giả sử `rate()` đã tính được (đơn vị request/giây):

| `job` | `instance` | `method` | `code` | Rate |
|---|---|---|---|---:|
| payment-api | a:8080 | GET | 200 | 120 |
| payment-api | a:8080 | POST | 500 | 5 |
| payment-api | b:8080 | GET | 200 | 80 |
| payment-api | b:8080 | POST | 503 | 2 |
| payment-api | c:8080 | GET | 200 | 50 |

Vế info:

| `job` | `instance` | `cluster` | `team` | `version` | `target_info` |
|---|---|---|---|---|---:|
| payment-api | a:8080 | prod-east | payments | v1.8 | 1 |
| payment-api | b:8080 | prod-east | payments | v1.8 | 1 |
| payment-api | c:8080 | prod-west | payments | v1.7 | 1 |

Query:

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
* on (job, instance) group_left (cluster, team)
target_info{job="payment-api"}
~~~

### 4.1. Bước 1: xác định khóa ghép

- Hàng GET/200 và POST/500 của `a:8080` đều có khóa `(payment-api,a:8080)`.
- Chỉ một info series có khóa đó, nên **cả hai** nhận cùng metadata.
- Hai hàng của `b:8080` cùng ghép vào info của b.
- Hàng c ghép vào info của c.

Vì phía trái có nhiều phần tử trên một khóa, phải có `group_left`; thiếu nó có thể báo lỗi cardinality về matching.

### 4.2. Bước 2: nhân giá trị rồi bổ sung nhãn

| `instance` | `method` | `code` | Rate gốc | Rate sau `*1` | Nhãn được thêm |
|---|---|---|---:|---:|---|
| a:8080 | GET | 200 | 120 | **120** | cluster=prod-east, team=payments |
| a:8080 | POST | 500 | 5 | **5** | cluster=prod-east, team=payments |
| b:8080 | GET | 200 | 80 | **80** | cluster=prod-east, team=payments |
| b:8080 | POST | 503 | 2 | **2** | cluster=prod-east, team=payments |
| c:8080 | GET | 200 | 50 | **50** | cluster=prod-west, team=payments |

Nhãn `version` **không** được mang sang vì không có trong `group_left(cluster,team)`. Nếu muốn bổ sung version:

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
* on (job, instance) group_left (cluster, team, version)
target_info{job="payment-api"}
~~~

### 4.3. Bước 3: tổng hợp theo cluster

~~~promql
sum by (cluster) (
  rate(http_requests_total{job="payment-api"}[5m])
  * on (job, instance) group_left (cluster, team)
  target_info{job="payment-api"}
)
~~~

Từ bảng:

- `prod-east` = 120 + 5 + 80 + 2 = **207 request/giây**.
- `prod-west` = **50 request/giây**.

Output:

~~~text
{cluster="prod-east"} 207
{cluster="prod-west"} 50
~~~

Đây là tốc độ **tổng của các series được quan sát tại T**, không phải số request tích lũy. Việc tổng hợp chỉ hợp lệ khi các series nguồn không đếm cùng workload hai lần.

### 4.4. Thứ tự rate, join và sum quyết định correctness

Truy vấn thông thường:

~~~promql
sum by (cluster, team) (
  rate(http_requests_total{job="payment-api"}[5m])
  * on (job, instance) group_left (cluster, team)
  target_info{job="payment-api"}
)
~~~

Lỗi phổ biến:

~~~promql
sum by (job) (
  rate(http_requests_total{job="payment-api"}[5m])
)
* on (job, instance) group_left (cluster, team)
target_info{job="payment-api"}
~~~

Vế trái đã bị `sum by(job)` loại nhãn `instance`, nên không còn khóa `(job,instance)` để gắn metadata của từng target. Query thường không match hoặc cho kết quả sai. Muốn nhóm theo metadata, phải **enrich theo định danh target trước khi bỏ khóa đó**.

Bạn có thể aggregate trước một phần **nếu vẫn giữ các nhãn khóa**. Ví dụ:

~~~promql
sum by (cluster) (
  sum by (job, instance) (
    rate(http_requests_total{job="payment-api"}[5m])
  )
  * on (job, instance) group_left (cluster)
  target_info{job="payment-api"}
)
~~~

Cách này giảm số series phải join nếu mỗi target có rất nhiều tổ hợp `method` và `code`, trong khi dashboard chỉ cần tổng theo cluster. Luôn tính `rate()` trên từng counter **trước** phép `sum` để phát hiện reset của từng series.

## 5. Quy tắc on, ignoring, group_left và group_right

### 5.1. on: chỉ ghép theo nhãn được chọn

~~~promql
rate(http_requests_total[5m])
* on (job, instance) group_left (cluster)
target_info
~~~

`on(job,instance)` bỏ qua khác biệt ở `method`, `code` và những nhãn mô tả phía info khi so khóa. Đây là lựa chọn phù hợp nếu hai nhãn ấy **định danh đúng target trên cả hai phía**.

`on` không tự chứng minh khóa đủ mạnh. Nếu nhiều cluster cùng `job,instance` trong một TSDB, phải dùng khóa thật sự phân biệt đối tượng trên cả hai phía hoặc sửa instrumentation/relabeling.

### 5.2. ignoring: loại một số nhãn khỏi phép match

`ignoring(label_list)` xét mọi nhãn còn lại làm khóa. Trong bài toán metadata, phía workload có `method`/`code`, còn phía info có `team`/`version`/`cluster`; để dùng `ignoring` cần liệt kê các nhãn khác nhau.

Ví dụ chỉ hợp lý khi **ngoài các nhãn liệt kê không còn nhãn khác**:

~~~promql
rate(http_requests_total[5m])
* ignoring (method, code, cluster, team, version)
  group_left (cluster, team)
target_info
~~~

Nếu info metric thêm một nhãn metadata mới không nằm trong `ignoring`, query có thể ngừng match. Với info joins, `on(job,instance)` thường rõ ràng và dễ bảo trì hơn.

### 5.3. group_left chỉ phía nhiều ở bên trái

~~~text
Phía trái:  nhiều series HTTP theo method/code cho một instance.
Phía phải: một target_info cho instance đó.
~~~

`group_left` báo phép **nhiều-một**; nó không cho phép phía phải có vô số series trùng khóa. Mỗi phần tử output vẫn phải có label set duy nhất.

Cú pháp:

~~~promql
LHS * on (key1, key2) group_left (extra_from_RHS) RHS
~~~

`extra_from_RHS` là nhãn lấy từ phía **một**, tức bên phải.

### 5.4. group_right khi đảo vị trí hai phía

Với info value=1, phép nhân có thể đảo:

~~~promql
target_info{job="payment-api"}
* on (job, instance) group_right (cluster, team)
rate(http_requests_total{job="payment-api"}[5m])
~~~

Lúc này phía **phải** có nhiều series theo method/code, nên dùng `group_right`. Nhãn `cluster`/`team` lấy từ phía **một** (phía trái, `target_info`). Kết quả số học vẫn là rate ban đầu vì nhân với 1.

Đặt metric cần tính ở **bên trái** và info metric ở **bên phải** với `group_left` thường dễ đọc hơn. Không đảo vế với các phép toán **không giao hoán** như phép chia hoặc trừ.

### 5.5. group modifiers không áp dụng cho set operators

~~~promql
# Lọc theo sự hiện diện của info:
rate(http_requests_total[5m])
and on (job, instance) target_info
~~~

~~~promql
# Bổ sung nhãn:
rate(http_requests_total[5m])
* on (job, instance) group_left (cluster)
target_info
~~~

`and` giữ **nhãn và giá trị của phía trái**, không copy `cluster` từ info. `group_left`/`group_right` thuộc phép toán số học/so sánh (và nhóm trường hợp tương ứng như `atan2`), **không dùng với `and`, `or`, `unless`**.

## 6. Điều kiện tối thiểu của một join an toàn

| Điều kiện | Lý do | Kiểm tra |
|---|---|---|
| Info metric có giá trị 1 | Bảo toàn đại lượng khi nhân | Query `target_info` và xem metric contract |
| Khóa ghép thực sự có mặt hai phía | Tránh no-match/ghép sai | Chạy hai vế riêng, so `job`/`instance` |
| Phía info duy nhất theo khóa | Tránh duplicate-series matching | `count by(job,instance)(target_info) > 1` |
| Nhãn bổ sung hiện diện và không xung đột | Giữ ý nghĩa metadata | Xem label sets cả hai phía |
| Metadata còn có mặt tại T | Không vô tình làm mất series sau join | Kiểm tra `target_info`, `up`, timestamp |
| Biểu thức con trả instant vector | Binary operator cần instant vectors | `rate(metric[5m])` chứ không phải range vector |
| Counter được rate trước khi sum | Không che counter resets | So rate theo từng series |
| Output không trùng label sets | Mọi phần tử phải nhận diện riêng | Xem nhãn/aggregation sau join |

### 6.1. Không nhân trực tiếp range vector

Sai kiểu:

~~~promql
http_requests_total[5m]
* on (job, instance) group_left (cluster)
target_info
~~~

`http_requests_total[5m]` là range vector. Phải dùng hàm như `rate` hoặc `increase`:

~~~promql
increase(http_requests_total[5m])
* on (job, instance) group_left (cluster)
target_info
~~~

Output ở đây là lượng request **ước lượng tăng trong 5 phút**, không phải tốc độ request/giây.

### 6.2. Không dùng info value=0 để gắn nhãn

Nếu một custom info metric có giá trị 0 khi backend lỗi, phép nhân làm mất số đo thực ở phía trái. Muốn copy nhãn và bảo toàn số liệu, cần info metric đúng quy ước giá trị 1 hoặc thiết kế cách khác. Không âm thầm biến báo lỗi 0 thành 1 rồi coi backend khỏe.

## 7. Khi thiếu match: mất dữ liệu sau join

Với phép nhân vector-vector, một phần tử phía trái **không tìm được info series khớp** sẽ bị loại khỏi kết quả. PromQL **không** tự giữ nó với `cluster="unknown"` hay cho giá trị 0.

Ví dụ phía trái có ba series đã tính rate:

~~~text
{job="payment-api",instance="a:8080",method="GET"} 120
{job="payment-api",instance="b:8080",method="GET"} 80
{job="payment-api",instance="c:8080",method="GET"} 50
~~~

Nhưng phía info chỉ có a và b. Query:

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
* on (job, instance) group_left (cluster)
target_info{job="payment-api"}
~~~

chỉ cho **a và b**. Rate c = 50 **không còn trong output**. Nếu sau đó tính `sum by(cluster)`, tổng cũng thiếu 50 request/giây; không được hiểu cluster của c có lưu lượng bằng 0.

### 7.1. Tìm những series chưa có metadata

Dùng phép set `unless` để tìm những phần tử phía workload **không có target_info tương ứng**:

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
unless on (job, instance)
target_info{job="payment-api"}
~~~

Query trên **không copy nhãn**; chỉ trả những series từ phía trái chưa tìm được khóa info match.

Đếm số series workload đang thiếu metadata:

~~~promql
count(
  rate(http_requests_total{job="payment-api"}[5m])
  unless on (job, instance)
  target_info{job="payment-api"}
)
~~~

Lưu ý: `count(...)` trên vector rỗng không nên tự được diễn giải thành một gauge 0 theo mọi trường hợp. Và “không có rate” có thể do thiếu sample dù target còn tồn tại; khi kiểm tra toàn bộ target inventory, nên so cả `up` và `target_info`.

### 7.2. Fallback bằng or khi thực sự cần giữ lại series không có info

Có thể thiết kế một fallback:

~~~promql
(
  rate(http_requests_total{job="payment-api"}[5m])
  * on (job, instance) group_left (cluster, team)
    target_info{job="payment-api"}
)
or on (job, instance, method, code)
rate(http_requests_total{job="payment-api"}[5m])
~~~

Nếu đúng hợp đồng labels, kết quả đã enrich được giữ nguyên; series thiếu info quay về rate gốc **không có cluster/team**. Ví dụ này giả định series HTTP chỉ được phân biệt bởi `job, instance, method, code`. Nếu metric có thêm `route`, `provider` hoặc nhãn khác, phải **thay lại khóa so khớp** để không ghép sai.

**Không dùng `enriched or rate` theo mặc định mà không chỉ định matching.** Vì enrich thêm `cluster`/`team`, PromQL có thể thấy hai label sets khác nhau và trả **cả hai phiên bản** một sample, gây đếm đôi.

Một cách khác là giữ join chặt nhưng tạo **alert riêng về metadata thiếu**. Khi phân nhóm theo cluster, nhóm không có cluster phải được hiểu là metadata không đầy đủ, không phải một cluster hợp lệ.

## 8. Khi nhiều info series trùng khóa: lỗi cardinality

### 8.1. Hai series có cùng job/instance

Giả sử:

~~~text
target_info{job="payment-api",instance="a:8080",cluster="prod-east",team="payments"} 1
target_info{job="payment-api",instance="a:8080",cluster="prod-east",team="platform"} 1
~~~

Hai series hợp lệ về TSDB identity vì `team` khác nhau, nhưng đối với `on(job,instance)`, chúng có **cùng khóa**. Phía info **không còn là phía một**. Query:

~~~promql
rate(http_requests_total[5m])
* on (job, instance) group_left (team)
target_info
~~~

có thể báo lỗi **multiple matches for labels** hoặc **many-to-many matching not allowed**. Prometheus không tự chọn team đúng.

### 8.2. Truy vấn kiểm tra tính duy nhất

~~~promql
count by (job, instance) (
  target_info{job="payment-api"}
) > 1
~~~

Trả các cặp `job,instance` có **nhiều hơn một info series** hiện diện tại T. Nếu dùng khóa khác, thay đúng khóa:

~~~promql
count by (cluster_id, namespace, pod) (
  demo_pod_info
) > 1
~~~

Đây là chẩn đoán cardinality, **không phải cách xử lý nguồn trùng**. Nếu mỗi target được đo bởi hai exporter hoặc hai replicas, cần xác định nguồn authoritative, sửa discovery hoặc thay khóa, không tự sum giá trị 1 rồi nghĩ rằng metadata hợp lệ.

### 8.3. max by(job,instance) không giúp chọn team đúng

~~~promql
max by (job, instance) (target_info)
~~~

Với info value=1, biểu thức có thể giảm về một series/khóa nhưng **đã xóa cả `team` và `cluster`**. Nếu thêm `team` vào `by`, các series khác team vẫn hiện diện và lỗi matching chưa được giải quyết.

`topk(1, target_info)` cũng không biết team nào đúng khi mọi info value đều là 1. Cần **làm rõ nguồn metadata và thời gian hiệu lực**, không dùng tổng hợp số học để chọn metadata tùy tiện.

### 8.4. Metadata đổi gây “identity crisis”

Khi `team` đổi từ payments sang platform nhưng `job,instance` giữ nguyên, Prometheus nhìn thấy **hai time series khác nhau**. Nếu hệ thống ingest không đánh dấu stale chính xác cho series cũ, trong một khoảng lookback có thể cùng lúc xuất hiện cả hai:

~~~text
T0: target_info{job="payment-api",instance="a:8080",team="payments"} 1
T1: target_info{job="payment-api",instance="a:8080",team="platform"} 1
~~~

Ở mốc T sau T1, nếu cả hai vẫn được instant selector chọn, join truyền thống trùng khóa và có thể thất bại. Prometheus đã mô tả hạn chế này khi giới thiệu hàm `info()`.

Cách điều tra:

1. Query raw `target_info` tại đúng T lỗi.
2. Chạy `count by(job,instance)(target_info) > 1`.
3. Kiểm tra mốc đổi nhãn, luồng scrape/OTel/remote write và stale markers.
4. Xác định nguồn metadata authoritative, cập nhật cách thu thập hoặc nhãn khóa.
5. Cân nhắc `info()` thử nghiệm nếu đáp ứng được điều kiện triển khai.

Không dùng `last_over_time(target_info[5m])` rồi nhân vào rate để che lỗi. Nó có thể kéo lại metadata đã hết hiệu lực và làm duplicate tồn tại lâu hơn.

## 9. Info metric có giá trị không phải 1

`target_info`/`*_info` thường là gauge bằng 1, nhưng điều này thuộc **metric contract**, không phải luật của PromQL.

Ví dụ:

~~~text
demo_service_info{job="payment-api",instance="a:8080",team="payments"} 0
~~~

Nếu nhân nó với `rate(http_requests_total[5m])`, tốc độ của a trở thành **0**, dù rate gốc dương. Info value=2 làm tốc độ nhân đôi.

### 9.1. Kiểm tra giá trị info

~~~promql
target_info{job="payment-api"} != 1
~~~

Lọc các series có giá trị **khác 1**. Kết quả rỗng không chứng minh “mọi target info đều bằng 1” vì series mất hoàn toàn cũng không xuất hiện. Cần kiểm tra thêm expected target inventory.

### 9.2. group() có thể chuẩn hóa sample thành 1, nhưng phải đúng ngữ nghĩa

~~~promql
rate(http_requests_total[5m])
* on (job, instance) group_left(team)
group by (job, instance, team) (target_info)
~~~

`group by(job,instance,team)(v)` trả 1 cho mỗi nhóm nhãn được chỉ định và giữ các nhãn ấy. Với info metric thuần metadata, nó có thể giúp phép nhân bảo toàn giá trị số. **Không dùng `group(target_info)` không có `by`**, vì phép aggregation ấy gộp tất cả series thành một phần tử và làm mất các nhãn khóa cần ghép. Nếu còn nhãn mô tả cần bổ sung khác, phải xem xét giữ nhãn ấy trong danh sách `by`.

**Không dùng máy móc** nếu value 0 của nguồn báo “backend down”: `group()` biến giá trị 0 thành 1 và **che ngữ nghĩa lỗi**. Trong tình huống đó, phải phân biệt metric trạng thái với metric thông tin.

## 10. Ví dụ thực tế: Node Exporter, Kubernetes và metadata tùy chỉnh

### 10.1. Bổ sung hostname của Node Exporter

Giả sử Node Exporter cung cấp:

~~~text
node_uname_info{job="node",instance="10.0.5.21:9100",nodename="worker-21",release="6.1.0"} 1
~~~

Cần tính tỷ lệ CPU không idle và mang nhãn `nodename` vào kết quả để Grafana hiển thị tên host dễ đọc:

~~~promql
(
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
* on (job, instance) group_left (nodename)
node_uname_info{job="node"}
~~~

Diễn giải:

1. `rate(node_cpu_seconds_total{mode="idle"}[5m])` lấy tỷ lệ thời gian idle/giây theo từng CPU.
2. `avg by(job,instance)` tính trung bình các CPU cùng node, **giữ khóa ghép**.
3. `1 - ...` cho tỷ lệ không idle (giữa 0 và 1 trong điều kiện bình thường).
4. Nhân với `node_uname_info` bằng 1, copy `nodename`.
5. Output có `job`, `instance`, `nodename`, giá trị vẫn là tỷ lệ không idle.

Ví dụ này giả định `node_uname_info` có mặt và `job,instance` khớp với series CPU. Kiểm tra collector và nhãn thực tế trên Node Exporter của bạn; không bắt buộc mọi exporter khác nhau phải có nhãn `release` hay `nodename`.

Để hiển thị phần trăm:

~~~promql
100 *
(
  (
    1 -
    avg by (job, instance) (
      rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
    )
  )
  * on (job, instance) group_left (nodename)
  node_uname_info{job="node"}
)
~~~

### 10.2. Bổ sung node từ kube_pod_info vào CPU của Pod

Kube-state-metrics thường xuất thông tin về Pod qua `kube_pod_info`. Một ví dụ minh họa:

~~~text
kube_pod_info{namespace="payments",pod="checkout-abc",node="worker-21",uid="pod-uid-1"} 1
~~~

Một metric container ở nguồn khác có thể mang `namespace`, `pod` nhưng không có `node`. Tính CPU trên từng Pod rồi enrich:

~~~promql
sum by (namespace, pod) (
  rate(
    container_cpu_usage_seconds_total{
      namespace="payments",
      container!="",
      pod!=""
    }[5m]
  )
)
* on (namespace, pod) group_left (node)
kube_pod_info{namespace="payments"}
~~~

Lưu ý ngữ nghĩa:

- `container_cpu_usage_seconds_total` là counter; `rate` có đơn vị CPU-second/second, thường biểu diễn **số CPU cores tương đương**.
- `sum by(namespace,pod)` gộp container trong cùng Pod, giữ khóa Pod.
- `on(namespace,pod)` ghép vào **một** `kube_pod_info` của Pod đó.
- `group_left(node)` mang node của Pod sang kết quả.
- Nếu nhiều cluster có cùng namespace/pod trong cùng TSDB, `namespace,pod` **không đủ**; phải có nhãn cluster chung hai nguồn và đưa nó vào khóa.

Ví dụ này nhằm giải thích vector matching; tập nhãn và metric cụ thể phụ thuộc phiên bản/kết cấu cAdvisor, kube-state-metrics, discovery và relabeling. Khi một Pod đổi tên hoặc được thay thế, cần hiểu sự thay đổi identity và thời điểm metadata xuất hiện/mất.

### 10.3. Bổ sung version của ứng dụng

Một exporter tự định nghĩa:

~~~text
app_release_info{job="checkout",instance="checkout-a:8080",version="2026.12.1",team="payments"} 1
app_release_info{job="checkout",instance="checkout-b:8080",version="2026.12.2",team="payments"} 1
~~~

Phân tích tốc độ lỗi 5xx theo version:

~~~promql
sum by (version) (
  rate(http_requests_total{job="checkout",code=~"5.."}[5m])
  * on (job, instance) group_left (version)
  app_release_info{job="checkout"}
)
~~~

Có thể dùng trong canary dashboard để so tốc độ lỗi giữa hai release. Tuy nhiên, **chỉ nhìn số lỗi/giây** có thể lệch nếu lưu lượng mỗi version khác nhau. Muốn tỷ lệ lỗi theo version, phải join metadata vào **cả tử số và mẫu số** hoặc tạo recording rules trước:

~~~promql
sum by (version) (
  rate(http_requests_total{job="checkout",code=~"5.."}[5m])
  * on (job, instance) group_left (version)
  app_release_info{job="checkout"}
)
/
sum by (version) (
  rate(http_requests_total{job="checkout"}[5m])
  * on (job, instance) group_left (version)
  app_release_info{job="checkout"}
)
~~~

Truy vấn trên có thể trả rỗng nếu **không có series lỗi** hoặc thiếu info cho một instance. Nó cũng có thể sinh `NaN` nếu mẫu số bằng 0. Cần kiểm tra completeness và lưu lượng tối thiểu khi dùng làm SLO. Nếu version là một nhãn cực kỳ động, có thể làm query và recording rules tạo nhiều series theo các lần rollout.

## 11. Bối cảnh OpenTelemetry: target_info và resource attributes

Khi Prometheus nhận dữ liệu OpenTelemetry, một số resource attributes có thể được ánh xạ thành nhãn của metric `target_info`. Đây là cơ sở để bổ sung metadata như cluster/region vào một phép tính:

~~~promql
rate(http_server_request_duration_seconds_count[2m])
* on (job, instance) group_left (k8s_cluster_name)
target_info
~~~

Mẫu này được tài liệu Prometheus nêu trong hướng dẫn OpenTelemetry. Điều kiện tiên quyết: hai nguồn dữ liệu có cùng identifying labels `job, instance` và `target_info` có một series hợp lệ cho mỗi khóa. Cách map `service.name`, `service.instance.id` và các resource attributes thành labels phụ thuộc cấu hình ingest/OTel receiver.

### 11.1. Vì sao không copy hết resource attributes vào mọi metric?

Nếu mọi resource attribute đều được đưa thẳng vào nhãn của mọi series:

- Số bytes của payload và index có thể tăng.
- Số series có thể thay đổi nhiều khi `version`, `pod_uid` hoặc labels động thay đổi.
- Có thể tạo nhiều tập nhãn khó ổn định cho recording rules và dashboard.

Giữ một số metadata ở `target_info` rồi enrich khi cần là một lựa chọn. **Không phải mọi metadata đều vô hại**: team/version/cluster vẫn có thể làm kết quả chia nhóm mới, gây churn nếu recording rule lưu chúng hoặc nếu query dài/rộng.

### 11.2. Chọn khóa định danh cho OTel

Đối với `target_info` trong PromQL truyền thống, sử dụng `job`/`instance` khi chúng được ánh xạ ổn định. Nếu một dịch vụ thay instance ID giữa các lần restart, data series có thể không còn match metadata cũ; nếu các series của hai collector cùng dùng identity nhưng nguồn khác nhau, có thể tạo duplicate info.

Kiểm tra:

~~~promql
count by (job, instance) (target_info) > 1
~~~

và so nhãn của rate:

~~~promql
rate(http_server_request_duration_seconds_count[2m])
~~~

trước khi bổ sung join.

## 12. Hàm info(): giải pháp thử nghiệm cho label enrichment

Từ Prometheus 3.x có hàm `info()` nhằm giảm cú pháp join thủ công với info metrics, nhưng tài liệu hiện hành vẫn xem đây là **tính năng thử nghiệm**. Để sử dụng trên server hỗ trợ, phải bật:

~~~text
--enable-feature=promql-experimental-functions
~~~

Ví dụ thay thế join truyền thống:

~~~promql
info(
  rate(http_server_request_duration_seconds_count[2m]),
  {k8s_cluster_name=~".+"}
)
~~~

Ở đây tham số đầu là **instant vector** cần enrich. Tham số thứ hai trông như vector selector nhưng thực chất là **data-label selector** với cú pháp `{...}`, dùng để chọn info series/nhãn dữ liệu phù hợp. Với matcher `=~".+"`, query yêu cầu nhãn cluster không rỗng.

Trường hợp lấy các data labels mặc định:

~~~promql
info(rate(http_server_request_duration_seconds_count[2m]))
~~~

### 12.1. Những gì info() giải quyết

- Không cần viết thủ công `* on(job,instance) group_left(label)` trong trường hợp được hỗ trợ.
- Có thể bổ sung data labels từ info series phù hợp vào các sample gốc.
- Giảm nguy cơ “identity crisis” khi data labels của một info series thay đổi: `info()` có thể ưu tiên series metadata mới hơn thay vì để join thủ công bị lỗi trùng khóa trong tình huống mô tả.

Tuy nhiên, **bản thân hàm là experimental**; không nên mặc định mọi Prometheus/Thanos/Mimir hoặc proxy có cùng cú pháp hay hành vi.

### 12.2. Giới hạn hiện hành của info()

Theo tài liệu Prometheus hiện hành:

- Mặc định xem `target_info` là metric thông tin.
- Hỗ trợ chọn tên info metric khác qua matcher `__name__`, ví dụ `{__name__="build_info"}`.
- Các nhãn **định danh được hiểu vẫn là `job` và `instance`**. Không tự khám phá khóa `namespace,pod` để thay thế ví dụ `kube_pod_info`.
- Data-label selector chỉ chứa các label matchers trong `{...}`, **không** được truyền một biểu thức instant vector bất kỳ làm tham số thứ hai.
- Đây là hành vi có thể thay đổi hoặc được thay thế trong phiên bản tương lai.

Ví dụ khi nguồn thực sự có `build_info` gắn `job`/`instance`:

~~~promql
info(
  rate(http_requests_total[5m]),
  {__name__="build_info"}
)
~~~

**Không áp dụng máy móc** ví dụ này nếu `build_info` chỉ có nhãn `version` mà **không có `job` và `instance`** tương thích với rate, hoặc nếu metadata có nhiều nguồn xung đột.

### 12.3. Khi không có info series phù hợp

Trường hợp không truyền data-label selector (hoặc tất cả matcher có thể match giá trị rỗng), `info()` có thể trả **series gốc không enrich** nếu không có info match.

Nhưng nếu bạn truyền điều kiện bắt buộc như:

~~~promql
info(
  rate(http_server_request_duration_seconds_count[2m]),
  {k8s_cluster_name=~".+"}
)
~~~

thì series không tìm được info đáp ứng yêu cầu **có thể bị loại** tại thời điểm đó. Điều này tương tự mối quan ngại về mất dữ liệu của join thủ công: phải lựa chọn giữa **bắt buộc có metadata** và **giữ lại số đo chưa enrich** theo mục tiêu vận hành.

### 12.4. Khi nào dùng group_left, khi nào dùng info()?

| Tiêu chí | `* on(...) group_left(...)` | `info()` |
|---|---|---|
| Tính ổn định/cú pháp phổ biến | Cơ chế chuẩn PromQL | Thử nghiệm, cần feature flag |
| Chọn khóa ghép | Tùy ý các nhãn có trong hai phía | Hiện trọng tâm là `job,instance` |
| Info metric | Bất kỳ metric phù hợp về giá trị và nhãn | Mặc định `target_info`; mở rộng theo tên có giới hạn |
| Chọn nhãn bổ sung | Ghi tên trong `group_left(...)` | Data-label selector hoặc mặc định dùng nhãn dữ liệu |
| Lỗi khi info đổi nhãn | Có thể duplicate trong lookback | Có xử lý ưu tiên series mới hơn trong trường hợp hỗ trợ |
| Thiếu metadata | Phần tử không match bị loại mặc định | Có thể giữ nguyên hoặc loại tùy matcher |
| Tương thích backend PromQL | Tương đối phổ quát | Phụ thuộc server/version/flag |

**Khuyến nghị thực hành:** Nắm chắc `group_left` vì nó giải thích trực tiếp cơ chế vector matching. Với OTel và `target_info`, có thể thử `info()` trong môi trường staging nếu backend đã hỗ trợ; đo cả tính đúng và chi phí query trước khi đưa vào recording/alerting rules production.

## 13. Quy trình kiểm chứng một phép ghép metadata

Một query join dễ “chạy được nhưng sai” nếu không kiểm chứng từng nhánh. Quy trình sau giúp phân biệt **lỗi selector**, **lỗi time series identity**, **lỗi cardinality** và **lỗi ngữ nghĩa**.

### 13.1. Bước 1 — xác nhận dữ liệu gốc

~~~promql
http_requests_total{job="payment-api"}
~~~

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
~~~

Kiểm tra sample có mặt, labels thực và đơn vị sau rate. Nếu `rate()` rỗng, cần xem scrape interval, thiếu sample và counter reset; không sửa join khi **vế trái vốn không có dữ liệu**.

### 13.2. Bước 2 — kiểm tra metadata

~~~promql
target_info{job="payment-api"}
~~~

Xem riêng `job`, `instance` và các nhãn muốn copy. Đừng suy đoán chỉ từ tên metric: `target_info` có thể không có vì OTel receiver chưa cấu hình xuất, collector không scrape hoặc metric mang labels khác.

Kiểm tra value=1:

~~~promql
target_info{job="payment-api"} != 1
~~~

Kiểm tra uniqueness:

~~~promql
count by (job, instance) (
  target_info{job="payment-api"}
) > 1
~~~

Nếu query uniqueness trả series, hãy sửa metadata/discovery hoặc khóa ghép trước khi hoàn tất bài toán.

### 13.3. Bước 3 — kiểm tra những phần tử không match

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
unless on (job, instance)
target_info{job="payment-api"}
~~~

Nếu còn series, chúng chưa có info match. Đây có thể là do info series stale, nhãn `instance` được relabel khác nhau, hoặc target chưa có info khi bắt đầu.

Đừng chỉ dùng `count(rate(...))` để kết luận “đã enrich 100%”. Kiểm tra **cả số series trước/sau và tập nhãn**, bởi phép nhóm theo cluster có thể che mất instance không match.

### 13.4. Bước 4 — thử join đơn giản trước khi sum

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
* on (job, instance) group_left (cluster)
target_info{job="payment-api"}
~~~

Chạy trong Prometheus expression browser ở chế độ **Table** để xem các label sets. Chỉ khi thấy mỗi series giữ đúng giá trị rate và có cluster mới thêm `sum by(cluster)`.

### 13.5. Bước 5 — so số lượng và giá trị trước/sau

Nếu hợp đồng là **info duy nhất, info value=1 và mọi series workload có match**, tổng giá trị rate trước/sau join phải bằng nhau:

~~~promql
sum(
  rate(http_requests_total{job="payment-api"}[5m])
)
~~~

~~~promql
sum(
  rate(http_requests_total{job="payment-api"}[5m])
  * on (job, instance) group_left (cluster)
  target_info{job="payment-api"}
)
~~~

Nếu hai số khác nhau, kiểm tra info value, unmatched series và số nhãn phân biệt. Hai tổng bằng nhau **chưa đủ** để chứng minh cluster/team đúng: lỗi gắn nhãn nhầm target có thể giữ nguyên tổng nhưng làm phân bổ theo cluster sai.

Để biết số series sau join:

~~~promql
count(
  rate(http_requests_total{job="payment-api"}[5m])
  * on (job, instance) group_left (cluster)
  target_info{job="payment-api"}
)
~~~

### 13.6. Kiểm tra API ở cùng thời điểm T

~~~bash
curl -G -fsS \
  --data-urlencode 'query=target_info{job="payment-api"}' \
  --data-urlencode 'time=2026-12-06T12:00:00Z' \
  http://localhost:9090/api/v1/query
~~~

Và thử từng biểu thức join tại **cùng T**. Các mốc thời gian là ví dụ, không bảo đảm dữ liệu lịch sử thực có trong Prometheus của bạn. Kiểm tra `status`, `data.result`, `warnings` và `infos` của response khi có.

Khi kết quả khác giữa Prometheus local và hệ thống truy vấn remote, kiểm tra backend/query version, external labels, federation và deduplication. Có thể các bộ nhãn ở hai hệ thống **không giống nhau**, làm thay đổi khóa matching.

### 13.7. Kiểm tra config và rules

~~~bash
promtool check config prometheus.yml
promtool check rules payment-metadata.rules.yml
~~~

Hai lệnh chỉ xác minh **syntax/cấu hình** theo phiên bản promtool. Chúng không chứng minh info value=1, uniqueness, metadata mới nhất hay alert route đúng. Phải chạy query trên dữ liệu thật, hoặc viết unit tests tương ứng cho recording/alerting rules.

## 14. Recording rules: lưu kết quả đã gắn metadata

Một dashboard có nhiều panel dùng lại `rate()*target_info` sẽ tính join nhiều lần. Recording rules cho phép tạo series mới có tên và nhãn ổn định hơn, đồng thời giảm công việc lặp lại trong truy vấn của Grafana.

Ví dụ:

~~~yaml
groups:
  - name: payment-metadata
    interval: 30s
    rules:
      - record: job_cluster:http_requests:rate5m
        expr: |
          sum by (job, cluster, team) (
            rate(http_requests_total{job="payment-api"}[5m])
            * on (job, instance) group_left (cluster, team)
            target_info{job="payment-api"}
          )

      - record: job_cluster:http_errors:rate5m
        expr: |
          sum by (job, cluster, team) (
            rate(
              http_requests_total{
                job="payment-api",
                code=~"5.."
              }[5m]
            )
            * on (job, instance) group_left (cluster, team)
            target_info{job="payment-api"}
          )
~~~

Sau khi rules nạp thành công, dashboard có thể query:

~~~promql
job_cluster:http_errors:rate5m
/
job_cluster:http_requests:rate5m
~~~

Cả hai recording metrics có cùng các nhãn `job,cluster,team` nên phép chia có thể match nếu hai phía thực sự có phần tử tương ứng.

**Giới hạn:** Nếu service không xuất counter 5xx cho đến khi gặp lỗi đầu tiên, tử số có thể **absent**, không mặc nhiên bằng 0. Nếu mẫu số bằng 0 có thể tạo NaN. Khi sử dụng làm tỷ lệ SLO, phải xử lý các trường hợp này theo metric contract và điều kiện đủ traffic.

### 14.1. Bổ sung version có nên đưa vào recording rule?

Nếu đưa `version` vào `sum by(...)`, mỗi lần deploy có version mới có thể tạo **time series recording rule mới**. Một dashboard canary ngắn hạn có thể cần điều đó, nhưng với series phục vụ retention dài, chi phí và churn tăng.

Chỉ giữ các nhãn metadata thực sự được dùng cho query/alert. Nếu dashboard chỉ cần `team`/`cluster`, không thêm `version` theo thói quen.

### 14.2. Cẩn trọng với output thay đổi khi metadata đổi

Nếu `team` của một instance đổi giữa hai lần rule evaluation, recording rule có thể chuyển từ bộ nhãn cũ sang bộ nhãn mới. Điều này tạo một series mới theo thời gian, làm panel xuất hiện khoảng trống hoặc làm alert thay identity.

Cần xem lại:

- Metadata có tính ổn định đủ lâu cho việc ghi rule không?
- Việc đổi team/version có nên đổi series identity?
- Có cần join trong truy vấn Grafana theo thời gian xem thay vì lưu dữ liệu enrich?
- Đường thu thập có đảm bảo stale markers cho info series cũ?

Recording rule không làm lỗi uniqueness biến mất; nếu biểu thức join lỗi thì rule đó cũng không tạo kết quả đúng.

## 15. Alerting và Grafana: nhãn thông tin có thể ảnh hưởng routing

### 15.1. Alert theo team sau enrichment

~~~yaml
groups:
  - name: payment-metadata-alerts
    interval: 30s
    rules:
      - alert: Payment5xxRateHighByTeam
        expr: |
          sum by (team, cluster) (
            rate(
              http_requests_total{
                job="payment-api",
                code=~"5.."
              }[5m]
            )
            * on (job, instance) group_left (team, cluster)
            target_info{job="payment-api"}
          ) > 2
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Tốc độ 5xx cao tại {{ $labels.cluster }} / {{ $labels.team }}"
~~~

Đây là cảnh báo **số lỗi HTTP 5xx/giây**, không phải tỷ lệ lỗi % (cần mẫu số traffic nếu muốn tỷ lệ). Alertmanager có thể dùng nhãn `team` để route tới nhóm sở hữu, nếu cấu hình routing đã được thiết lập.

**Rủi ro:** Khi `target_info` mất hoặc duplicate, biểu thức join có thể mất series hoặc báo lỗi; alert có thể **không firing** đúng lúc hệ thống gặp vấn đề. Cần một cảnh báo riêng giám sát tính đầy đủ của metadata, ngoài alert workload.

### 15.2. Alert thiếu info cho target scrape được

Ví dụ khi `up` và `target_info` dùng **cùng `job,instance`**:

~~~yaml
      - alert: PaymentTargetInfoMissing
        expr: |
          (up{job="payment-api"} == 1)
          unless on (job, instance)
          target_info{job="payment-api"}
        for: 3m
        labels:
          severity: warning
        annotations:
          summary: "Thiếu target_info cho {{ $labels.instance }}"
~~~

Rule này chỉ phù hợp khi `up{job="payment-api"}` phản ánh đúng các target kỳ vọng xuất `target_info`. Trong OTel deployments, `target_info` có thể được sinh trong pipeline khác `up`, vì vậy cần kiểm tra mô hình collector thực và chọn nguồn inventory thích hợp.

### 15.3. Alert info trùng khóa

~~~yaml
      - alert: PaymentTargetInfoDuplicate
        expr: |
          count by (job, instance) (
            target_info{job="payment-api"}
          ) > 1
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "target_info trùng khóa cho {{ $labels.instance }}"
~~~

Đặt cạnh cảnh báo **thiếu info** giúp phát hiện cả hai phía của vấn đề: metadata không tồn tại và metadata có nhiều bản không phân biệt được theo khóa.

### 15.4. Dashboard Grafana

| Panel | Query | Diễn giải |
|---|---|---|
| Tổng request/s theo cluster | `sum by(cluster)(rate(http_requests_total[5m]) * on(job,instance) group_left(cluster) target_info)` | Chỉ gồm những series có metadata match |
| HTTP errors/s theo team | `sum by(team)(rate(http_requests_total{code=~"5.."}[5m]) * on(job,instance) group_left(team) target_info)` | Dùng cho phân quyền vận hành |
| Info trùng khóa | `count by(job,instance)(target_info)>1` | Lỗi cardinality join |
| Rate chưa được enrich | `rate(http_requests_total[5m]) unless on(job,instance) target_info` | Dữ liệu workload thiếu info |
| Metadata raw | `target_info` | Xem nhãn hiện tại và value |
| Scrape health | `up` | Giúp phân biệt mất info với lỗi scrape |

Khi đặt variable `cluster`/`team` trong Grafana, nhớ rằng nếu những nhãn ấy **chỉ xuất hiện sau join**, selector trên metric nguồn `http_requests_total{cluster="..."}` sẽ không khớp. Lọc theo cluster cần thực hiện ở **phía info** hoặc trên kết quả đã enrich/recording rule, không giả định nhãn đã tồn tại trên counter gốc.

## 16. Các giới hạn nâng cao: loại sample, dữ liệu thiếu và chi phí query

### 16.1. Phép nhân với native histogram

Nếu vế trái là **native histogram sample** (ví dụ `rate(http_request_duration_seconds[5m])` của counter histogram), phép nhân với info metric **float value 1** ở vế phải có thể giữ nguyên cấu trúc histogram và bổ sung labels:

~~~promql
rate(http_request_duration_seconds[5m])
* on (job, instance) group_left(cluster)
target_info
~~~

Nhưng chỉ dùng khi biết hai phía có kiểu sample tương thích và histogram là loại dữ liệu bạn muốn giữ. Toán tử số học PromQL có quy tắc riêng với histogram:

- Histogram **nhân float 1** có thể bảo toàn số học và bucket populations.
- Một số phép toán khác giữa float/histogram **không hợp lệ**, phần tử có thể bị bỏ và xuất info/warn annotations.
- Để tính p95 cho **native histogram**, nên enrich histogram-rate rồi dùng `histogram_quantile` với aggregation phù hợp; không được biến nó thành phép chia/nhân bất kỳ có thể phá ngữ nghĩa.

Ví dụ:

~~~promql
histogram_quantile(
  0.95,
  sum by (cluster) (
    rate(http_request_duration_seconds[5m])
    * on (job, instance) group_left(cluster)
    target_info
  )
)
~~~

Đây là mẫu dùng với **native histogram** phù hợp. Với **classic histogram**, phải giữ nhãn `le` trong aggregation của buckets:

~~~promql
histogram_quantile(
  0.95,
  sum by (cluster, le) (
    rate(http_request_duration_seconds_bucket[5m])
    * on (job, instance) group_left(cluster)
    target_info
  )
)
~~~

Nếu xóa `le` trước `histogram_quantile()`, không thể tính classic bucket quantile đúng.

### 16.2. Fill modifiers không tự tạo metadata bị thiếu

Một số bản Prometheus có **experimental fill modifiers** cho binary operators, yêu cầu feature flag riêng `--enable-feature=promql-binop-fill-modifiers`. Chúng có thể thay thế số học bị thiếu bằng giá trị mặc định trong những trường hợp nhất định, nhưng **không thể tự sinh `cluster` hoặc `team` của info series chưa tồn tại**.

Ví dụ ý tưởng:

~~~promql
rate(http_requests_total[5m])
* on (job, instance) group_left(cluster)
  fill_right(1)
target_info
~~~

Nếu phiên bản hỗ trợ cú pháp này, việc fill phía info có thể giúp **giữ giá trị số** của phần tử không tìm được match bằng hệ số 1. Nhưng phần tử ấy **không có `cluster` để copy**, nên nó không thay thế cho dữ liệu metadata. Các modifier này còn có ràng buộc với native histograms và version. **Không sử dụng cho production mà chưa kiểm tra parser/semantics của backend mục tiêu**.

Nếu không cần độ phức tạp này, cách dễ hiểu hơn là tách cảnh báo thiếu info và duy trì dữ liệu gốc trong một dashboard khác.

### 16.3. Hiệu năng và cardinality

Join có thể tiêu tốn CPU/RAM theo số series ở hai phía và cardinality của matching keys:

- `rate(http_requests_total[5m])` có thể tạo hàng chục nghìn series theo instance/method/code/route.
- `target_info` có thể rất ít series, nhưng nếu trùng khóa sẽ làm query lỗi.
- Copy `version`/`pod_uid`/`deployment_hash` vào output có thể tạo nhiều label sets và gây **churn trên recording rules**.
- Các phép `sum by(...)` sau join có thể giảm số phần tử, nhưng không loại chi phí quét các series trước join.
- Nếu mục tiêu chỉ cần tổng mỗi target, hãy `sum by(job,instance)(rate(...))` trước join, **giữ đủ nhãn khóa** để giảm matching work.

Join tại query time **không thêm metadata labels vào series gốc trong TSDB**. Tuy nhiên, recording rules lưu kết quả đã enrich sẽ tạo **series mới** và tiêu tốn thêm storage. Đừng dùng join để “tiết kiệm cardinality” nếu sau đó ghi lại một số lượng tương đương series đã mở rộng labels.

### 16.4. So sánh với bổ sung nhãn lúc ingestion

Có hai hướng giải quyết cùng yêu cầu:

| Thuộc tính | Gắn nhãn ở scrape/ingest | Enrich tại query time |
|---|---|---|
| Nhãn có mặt trên mọi query | Có, nếu cấu hình đúng | Chỉ trong query/rule thực hiện join |
| Chi phí labels trên TSDB gốc | Có thể tăng | Không làm thay label sets của raw metrics |
| Độ phức tạp PromQL | Thấp hơn | Cao hơn, phải quản lý matching |
| Khi metadata đổi | Raw series có thể đổi identity/churn | Info series và output/rules có thể đổi identity |
| Khi info metric lỗi | Raw metrics có thể vẫn gắn nhãn cũ tùy pipeline | Join có thể mất data hoặc lỗi |
| Quản trị team/cluster ổn định | Thường phù hợp | Phù hợp khi chỉ một số queries cần |
| Metadata linh hoạt theo use case | Không linh hoạt bằng | Chọn đúng labels cần enrich ở từng truy vấn |

Với nhãn ổn định, luôn cần cho phân quyền hoặc routing khẩn cấp, **gắn nhãn ngay tại nguồn/target relabeling** thường ít rủi ro hơn phụ thuộc join tại thời điểm alert. Với nhãn chỉ dùng trong phân tích, join có thể hợp lý.

## 17. Bảng chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| Query join trả **vector rỗng** | `job/instance` không match, metadata absent, hoặc rate không có dữ liệu | Chạy hai phía riêng; `unless on(...)`; xem `up` |
| Query lỗi **many-to-many** | Hơn một info series trên mỗi khóa | `count by(job,instance)(target_info)>1`, sửa nguồn/khóa |
| Query chạy nhưng thiếu `team` | Quên `group_left(team)` hoặc info không có team | Xem labels của info, thêm tên đúng vào group list |
| Cluster bị gắn nhầm | Khóa không đủ duy nhất giữa cluster/tenant | Bổ sung định danh chung cho cả hai phía |
| Rate thay đổi sau join | Info value không bằng 1 hoặc output đã gộp sai | Xem raw info values, so tổng trước/sau |
| CPU tính theo instance nhưng không enrich | `sum by(...)` đã loại `job/instance` quá sớm | Giữ khóa ở biểu thức con trước join |
| Khi release mới, join lỗi vài phút | Info cũ và mới đồng thời hiện diện do staleness | Xem raw info và mốc đổi labels, cân nhắc `info()` |
| `info()` báo unknown function | Flag chưa bật hoặc backend không hỗ trợ | Xem phiên bản và feature flags; dùng join chuẩn |
| `info(v,{team=~".+"})` mất một số series | Matcher yêu cầu nhãn team không rỗng, nhưng info không có | Kiểm tra giá trị metadata và ý nghĩa bắt buộc |
| Alert mất sau khi join | Info bị mất/lỗi nên vector workload bị lọc | Alert thiếu info, giám sát raw metrics độc lập |
| Recording rule tăng series sau deploy | Nhãn version/deployment mới đi vào output | Giảm số labels ghi lâu dài; theo dõi TSDB head series |
| Sai p95 classic histogram | `le` bị mất trong `sum by` | Giữ `le` khi dùng `histogram_quantile` |
| `and` chỉ lọc mà không thêm label | Nhầm set matching với arithmetic join | Dùng `* on(...) group_left(...)` với info value 1 |
| `or` tạo hai bản của cùng rate | Các label sets khác nhau do metadata enrich | Chỉ định matching theo nhãn gốc hoặc thiết kế fallback rõ |
| Join trả nhiều series hơn mong đợi | Info có nhãn mới, sample type, hoặc matching/filter sai | So labels/counters tại T và cardinality trước/sau |
| Grafana variable `cluster` không lọc raw metric | Cluster chỉ có ở phía info | Lọc metadata/vector đã enrich, hoặc dùng recording rule |
| Label conflict giữa workload/info | Nhãn mô tả đã tồn tại nhưng có giá trị khác | Chọn nguồn dữ liệu authoritative, chuẩn hóa nhãn trước query |
| Backend remote khác Prometheus local | External labels/federation/dedup không nhất quán | Kiểm tra nhãn ở đúng datasource và timestamp |

### 17.1. Quy trình điều tra nhanh một query join

1. **Xem raw workload.** Query `rate(metric[5m])`, đọc labels và số series.
2. **Xem raw info.** Query `target_info` hoặc `kube_pod_info`, xác định value=1 và metadata.
3. **Kiểm tra khóa.** Xác định `on(...)` là định danh thực sự, không chỉ nhãn trùng tên.
4. **Kiểm tra uniqueness.** Chạy `count by(keys)(info_metric)>1`.
5. **Kiểm tra unmatched.** Chạy `workload unless on(keys) info_metric`.
6. **Thử join chưa aggregate.** Quan sát từng label set trong Table.
7. **So số đo.** Nhân info=1 không được thay tổng rate cho các series đều match.
8. **Mới thêm aggregation/alert.** Kiểm tra phiên bản server, labels sau join và cấu hình routing.
9. **Kiểm tra tại cùng T.** Dùng API `time=...` để tái hiện lỗi metadata chuyển đổi.
10. **Đánh giá chi phí.** Khi query rất chậm, aggregate trước join nhưng phải giữ khóa.

## 18. Bài tập thực hành có đáp án

### Bài A — Tính kết quả join hai-một

Cho vector A:

~~~text
{job="api",instance="a",method="GET"} 30
{job="api",instance="a",method="POST"} 5
{job="api",instance="b",method="GET"} 20
~~~

Info:

~~~text
target_info{job="api",instance="a",team="platform"} 1
target_info{job="api",instance="b",team="payments"} 1
~~~

Với:

~~~promql
A * on (job, instance) group_left (team) target_info
~~~

**Đáp án:** Với A là tên gọi **vector trung gian**, không phải biến PromQL thực có sẵn, output gồm ba series giá trị **30, 5, 20** không đổi. Hai series instance a mang `team="platform"`, series b mang `team="payments"`. Trong query thực phải thay A bằng một instant-vector expression hợp lệ.

### Bài B — group_left không có danh sách nhãn

Nếu viết `group_left` nhưng không có `(team)`, có copy nhãn `team` không?

**Đáp án:** Không. Modifier cho phép many-to-one matching; để mang nhãn mô tả từ phía một, cần nêu `group_left(team)`. Nhãn dùng để match như `job`/`instance` vẫn có thể nằm trong output theo quy tắc toán tử.

### Bài C — Hai info cùng khóa

Info có:

~~~text
target_info{job="api",instance="a",team="old"} 1
target_info{job="api",instance="a",team="new"} 1
~~~

**Đáp án:** Join bằng `on(job,instance) group_left(team)` không thể chọn một info duy nhất, có thể báo multiple matches/many-to-many. Kiểm tra `count by(job,instance)(target_info)>1` và sửa nguồn/staleness; không giải quyết bằng `sum(target_info)`.

### Bài D — Metadata không có ở một instance

Rate có a=10, b=20. Target info chỉ có a, giá trị 1. Query join rồi `sum` bằng bao nhiêu?

**Đáp án:** **10**, vì b không match và bị loại. Nó không tự được thêm vào nhóm unknown hay coi giá trị 0. Cần kiểm tra unmatched và giải quyết missing metadata.

### Bài E — Vì sao mất khóa sau aggregation?

~~~promql
sum by (job) (rate(http_requests_total[5m]))
* on (job, instance) group_left(team)
target_info
~~~

**Đáp án:** `sum by(job)` đã loại `instance`. Không còn khóa đủ để join từng target. Giữ `job,instance` cho đến sau bước enrich, rồi mới tổng hợp theo team/job.

### Bài F — Chọn group_right hay group_left?

Phía trái là `target_info` (một series mỗi instance), phía phải là `rate(http_requests_total[5m])` (nhiều method/code mỗi instance). Cần copy `cluster` từ info sang rate.

**Đáp án:** Dùng `target_info * on(job,instance) group_right(cluster) rate(...)`. Tuy nhiên, cách phổ biến và dễ đọc là đảo hai phía dùng `rate(...) * on(job,instance) group_left(cluster) target_info`.

### Bài G — Phân tích lỗi metric info value=0

Rate một instance là 40 req/s. Info của nó có `team="payments"` nhưng giá trị 0. Sau phép nhân bằng bao nhiêu?

**Đáp án:** **0**, không phải 40. Phép nhân dùng **giá trị sample** của info, không chỉ nhãn. Không dùng một metric trạng thái bằng 0 như info value=1 nếu muốn bảo toàn số liệu.

### Bài H — Khóa Pod qua nhiều cluster

Hai cluster có cùng `namespace="default",pod="web-0"`. Nếu dùng `on(namespace,pod)` để enrich tên node từ `kube_pod_info`, điều gì có thể xảy ra?

**Đáp án:** Hai info series trùng matching key, gây lỗi uniqueness hoặc ghép sai. Cần mang thêm khóa cluster **ở cả hai phía** và dùng `on(cluster,namespace,pod)`, hoặc đảm bảo dữ liệu đang được truy vấn chỉ thuộc một cluster.

### Bài I — Thử nghiệm info()

Phân biệt:

~~~promql
info(rate(http_requests_total[5m]))
~~~

và:

~~~promql
info(rate(http_requests_total[5m]), {team=~".+"})
~~~

**Đáp án:** `info()` là hàm thử nghiệm cần flag. Trường hợp thứ nhất có thể giữ series gốc nếu không tìm được info match; trường hợp thứ hai **yêu cầu team không rỗng**, nên series thiếu info phù hợp có thể bị loại. Cần kiểm tra server/backend hỗ trợ chức năng này.

### Bài J — sum by(cluster) đã đúng chưa?

Có ba rate: a=100, b=50, c=40. Info: a và b thuộc east; c thuộc west, tất cả bằng 1. `sum by(cluster)(rate * on(...) group_left(cluster) info)` trả gì?

**Đáp án:** `east=150` và `west=40`. Nếu c thiếu info thì `west` **không có series** từ phép join, không phải 0. Cần kiểm tra metadata coverage trước khi xem dashboard.

### Bài K — Đếm lỗi 5xx theo team có thể sai ở đâu?

Một service có 1 instance xử lý 10.000 request nhưng không tạo series `code=500` trước khi có lỗi đầu tiên. Tử số tỷ lệ lỗi dùng `rate(metric{code=~"5.."}[5m])` rồi join info. Vì sao kết quả rỗng dù service hoạt động?

**Đáp án:** Selector lỗi 5xx **chưa có series**, nên rate và join không có phần tử. Đây không phải lỗi join hay bằng chứng tỷ lệ lỗi bằng 0. Cần thiết kế metric contract xuất zero series, hoặc fallback có điều kiện dựa trên tổng traffic/metadata, đồng thời giám sát scraping và missing data riêng.

### Bài L — Vì sao alert team bị đổi identity?

Một alert có `team="payments"` trong nhãn kết quả. Sau thay đổi ownership, info metric cho team `platform` và rule tiếp tục đánh giá.

**Đáp án:** Label set của alert đổi; Alertmanager có thể xem đây là **một alert identity khác** và routing thay đổi. Phải có quy trình thay đổi metadata/ownership, cân nhắc tính ổn định của nhãn để tránh tạo churn và thông báo khó hiểu.

## 19. Checklist trước khi đưa join metadata vào production

- [ ] Xác định đúng mục tiêu: muốn **copy nhãn mô tả** nào và phục vụ dashboard/alert gì.
- [ ] Metric info tồn tại trong datasource thực và được ghi rõ **HELP/TYPE/value contract**.
- [ ] Giá trị info đúng **1** khi dùng phép nhân để bảo toàn số đo.
- [ ] Hai phía là **instant vectors**, không nhân trực tiếp range vector.
- [ ] Các nhãn dùng trong `on(...)` là khóa định danh thực, hiện diện và đồng nhất ở cả hai phía.
- [ ] Phía info **duy nhất theo matching key**; đã thử `count by(keys)(info)>1`.
- [ ] `group_left`/`group_right` đúng phía có nhiều series; nhãn bổ sung lấy từ **phía một**.
- [ ] Những nhãn trong `group_left(...)` thực sự tồn tại trên info metric.
- [ ] Tránh nhầm `and`/`or` với phép nhân enrich metadata.
- [ ] Đã so sánh số lượng/giá trị rate trước-sau join và kiểm tra unmatched bằng `unless`.
- [ ] Counter được `rate()` riêng trước `sum()` để giữ reset semantics.
- [ ] Không aggregate làm mất `job,instance` hoặc khóa Pod trước bước join.
- [ ] Nếu đa cluster/tenant, matching key không gây trùng/ghép nhầm cross-cluster.
- [ ] Đã kiểm tra metadata có thể đổi và stale-marker behavior, tránh identity crisis.
- [ ] Có giải pháp cho **missing info**, không im lặng xóa dữ liệu quan trọng.
- [ ] Không mang các labels dynamic/high-cardinality vào recording rules không cần thiết.
- [ ] Khi query native histograms, đã xác minh kiểu sample và aggregation giữ đúng `le` với classic histograms.
- [ ] Nếu dùng `info()`, đã xác minh feature flag, phiên bản và giới hạn `job/instance` hiện tại.
- [ ] Không kỳ vọng experimental fill modifiers tự tạo cluster/team khi info series không có.
- [ ] Các alert có đánh giá tác động khi metadata đổi hoặc bị mất tới Alertmanager routing.
- [ ] Kiểm tra API, `promtool check rules` và kết quả thực ở **cùng mốc T**.
- [ ] Đánh giá chi phí matching, series count và recording-rule churn trước khi rollout rộng.

**Điểm cần nhớ:** Muốn “bổ sung nhãn từ metric thông tin”, mẫu điển hình là `metric_đã_tính * on(khóa_định_danh) group_left(nhãn_mô_tả) info_metric`. Giá trị chỉ được bảo toàn khi info có value=1; nhãn chỉ được thêm khi **có info match duy nhất**, và mọi bước aggregation phải giữ khóa đến sau join. `info()` có thể làm cú pháp gọn hơn trong những trường hợp được hỗ trợ, nhưng cần nhận thức rõ giới hạn thử nghiệm và rủi ro dữ liệu thiếu.

## Tài liệu tham khảo

1. [Prometheus — Querying operators: vector matching, group_left, group_right và uniqueness](https://prometheus.io/docs/prometheus/latest/querying/operators/)
2. [Prometheus — Querying functions: info(), group() và label functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
3. [Prometheus — Using Prometheus as an OpenTelemetry backend: target_info và resource attributes](https://prometheus.io/docs/guides/opentelemetry/)
4. [Prometheus — Introducing the Experimental info() Function](https://prometheus.io/blog/2025/12/16/introducing-info-function/)
5. [Prometheus — Querying basics: vector selectors, time và staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
6. [Prometheus — Data model: metric và label identity](https://prometheus.io/docs/concepts/data_model/)
7. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
8. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
9. [Prometheus — HTTP API: query, warnings và infos](https://prometheus.io/docs/prometheus/latest/querying/api/)
10. [Prometheus — Promtool reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
11. [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/)
