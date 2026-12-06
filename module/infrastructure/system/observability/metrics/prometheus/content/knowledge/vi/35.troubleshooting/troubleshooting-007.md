# Lỗi ghép vector, kết quả mất nhãn và sai tỷ lệ do tổng hợp không đúng

Một đội vận hành Prometheus nhận thấy dashboard báo tỷ lệ lỗi HTTP 30%, trong khi từ access logs ước tính chỉ 14%. Khi thêm nhãn `team` từ metric `service_info`, truy vấn PromQL phát sinh lỗi `many-to-many matching not allowed`. Sau khi sửa bằng `sum`, biểu đồ lại mất `namespace` khiến kết quả của hai môi trường bị cộng chung. Cuối cùng, query `rate(sum(counter))` còn tạo đỉnh traffic ngay lúc một Pod restart.

Ba triệu chứng này thường liên quan nhưng **không phải cùng một lỗi**: **vector matching** ghép các phần tử theo labelset, **aggregation** quyết định các chiều nhãn được giữ lại, còn **Counter/rate semantics** quyết định cách tính trước khi tổng hợp. Sửa một triệu chứng bằng `group_left` hoặc `sum` tùy tiện có thể tạo lỗi thống kê, che mất dữ liệu hoặc làm mất khả năng drill-down.

Bài thuộc chương **Xử lý sự cố** của module `OBSERVABILITY_METRICS_PROMETHEUS` — vận hành Prometheus từ mô hình metrics chuỗi thời gian, scrape/discovery/relabeling, thiết kế nhãn, PromQL, recording/alerting rules, TSDB, Grafana đến hiệu năng và cardinality. Trọng tâm là **chẩn đoán và sửa các lỗi ghép vector, mất nhãn và sai tỷ lệ sau aggregation** bằng những truy vấn nhỏ có thể kiểm chứng, không phải mẹo “thử thêm `on()` cho chạy”.

**Nguyên tắc:** trước mỗi phép toán giữa hai vector, hãy trả lời: **mỗi bên có những series nào, khóa ghép là gì, khóa ấy có duy nhất ở bên cần duy nhất không, những nhãn nào phải còn trong kết quả, và đại lượng đang tính có thể cộng/trung bình theo những chiều nào?** Với Counter, thực hiện `rate` trước `sum` để xử lý reset theo từng series; với tỷ lệ, cộng **tử số và mẫu số cùng phạm vi** rồi mới chia.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích instant vector, labelset, series identity và quy tắc **one-to-one** mặc định của phép toán PromQL.
2. Phân biệt `on(...)` với `ignoring(...)` khi ghép nhãn.
3. Chỉ dùng `group_left` hoặc `group_right` khi biết rõ bên **many** và bên **one**.
4. Chẩn đoán `many-to-many matching not allowed`, `duplicate series for match group` và trường hợp ghép không ra series.
5. Giải thích vì sao arithmetic operators, `sum by`/`sum without`, `on` và `bool` làm mất/giữ các nhãn hoặc metric name khác nhau.
6. Dùng `count by(...)` và `count without(...)` để kiểm tra tính duy nhất của khóa ghép.
7. Thiết kế phép tính tỷ lệ lỗi/SLO bằng **ratio of sums**, không mặc định `avg` trên pod/service ratios.
8. Hiểu trọng số của traffic khi gộp tỷ lệ, đồng thời không làm mất nhãn `environment, cluster, namespace, service`.
9. Tránh chia sai do status-code selector, zero denominator, No Data, stale series hoặc mismatched labels.
10. Tính đúng Counter rate khi các replicas reset độc lập, kể cả histogram buckets.
11. Viết recording/alerting rules có labels rõ ràng, test bằng `promtool` và query HTTP API.
12. Thiết lập runbook điều tra, cách kiểm trước/sau deploy và giới hạn của Grafana/remote-query aggregation.

## 2. Sơ đồ ba tầng cần kiểm tra

```mermaid
flowchart LR
    RAW["Raw series: metric name + labels + samples"]
    RATE["Rate/increase per Counter series"]
    AGG["Aggregation by/without: giữ chiều cần thiết"]
    MATCH["Vector matching: on/ignoring, cardinality"]
    RESULT["Result labels + values"]
    RAW --> RATE --> AGG --> MATCH --> RESULT
    RAW -->|"Gauges/metadata không dùng rate"| AGG
```

Ví dụ tính tỷ lệ lỗi HTTP cấp service:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

Đường đi:

1. Chọn Counter series cần thiết từ TSDB.
2. `rate(...[5m])` xử lý reset **từng series**.
3. `sum by` tạo tử/mẫu **cùng khóa `cluster,namespace,service`**.
4. `/` ghép one-to-one theo các nhãn còn lại và trả tỷ lệ **không đơn vị**.

**Không thêm `group_left` nếu không có nhu cầu many-to-one thực sự.** Ở ví dụ trên, hai phía đã được aggregate về **một series cho mỗi nhóm nhãn**, nên matching mặc định là đủ.

## 3. Nhận biết một vector và các nhãn của nó

Giả sử query tại một thời điểm có:

```text
http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="a",status="200"} 9000
http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="a",status="500"} 100
http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="b",status="200"} 800
http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="b",status="500"} 200
```

Đây là **bốn time series riêng** vì `pod`/`status` khác nhau; mỗi series là một instant-vector element trong kết quả truy vấn hiện tại. Với phép toán `a / b`, Prometheus **không** tự hiểu hai bên đang nói về cùng service, trừ khi các **matching labels** phù hợp.

### 3.1. Khóa ghép không chỉ là metric name

Trong vector matching mặc định, phần tử được ghép bằng **tập nhãn và giá trị nhãn** (không dựa vào sample value), thông thường bỏ qua vai trò metric name khi so các series từ hai tên metric khác nhau theo quy tắc arithmetic. Những nhãn “phụ” như `pod,instance,method,status,le,container,job` có thể làm hai series **không khớp**.

### 3.2. Missing label khác label value cụ thể

Một series có `namespace="shop"` và series khác không có `namespace` **không phải cùng labelset** theo matching mặc định. Với `on(namespace)`, nhiều series không có namespace có thể rơi vào cùng nhóm khóa rỗng, gây match collision hoặc join sai phạm vi. Không dùng `on(service)` nếu tên service lặp giữa namespaces/clusters mà không có lý do tường minh.

### 3.3. Labels là một phần của correctness

Nếu `cluster` bị loại khi gộp, một dashboard có thể trông đẹp vì số series ít đi nhưng đang **cộng dữ liệu production và staging**. Việc giữ đúng nhãn không chỉ phục vụ presentation; nó quyết định denominator, scope, ownership và routing alert.

## 4. Vector-vector arithmetic mặc định là one-to-one

Cho hai vector:

```text
A: request_errors{service="checkout",method="GET"}  2
A: request_errors{service="checkout",method="POST"} 3

B: request_total{service="checkout",method="GET"}   100
B: request_total{service="checkout",method="POST"}  150
```

Truy vấn:

```promql
request_errors / request_total
```

Hai metric names khác nhau nhưng labelsets tương ứng như nhau, nên kết quả arithmetic:

```text
{service="checkout",method="GET"}  0.02
{service="checkout",method="POST"} 0.02
```

Đây là **hai tỷ lệ theo method**, chưa phải tỷ lệ của toàn service. Nếu thêm `status` ở phía errors, matching mặc định có thể trả **empty vector**, dù các samples bên trái và phải đều tồn tại.

### 4.1. Không có match → phần tử bị bỏ

PromQL vector-vector arithmetic **không tạo NULL/NaN/0 mặc định** cho phần tử không tìm thấy cặp; nó **loại phần tử unmatched**. Grafana “No data” có thể chỉ vì hai phía không khớp nhãn — không hẳn exporter thiếu dữ liệu.

### 4.2. Lỗi matching và kết quả rỗng khác nhau

| Triệu chứng | Ý nghĩa thường gặp |
|---|---|
| Query trả empty vector | Có thể không có cặp labels hợp lệ |
| Error duplicate series on one side | Khóa ghép không duy nhất ở bên phải duy nhất |
| Error many-to-many | Cả hai phía có nhiều phần tử cùng khóa, không được phép cho arithmetic |
| Query chạy nhưng output chỉ còn vài labels | Aggregation hoặc vector matching đã giảm/bỏ chiều |
| Query trả NaN/+Inf | Có phép chia với denominator zero hoặc sample đặc biệt |

**Phải xem HTTP API `status/error/warnings/infos`, không coi mọi query không có đường trên Grafana là cùng một lỗi.**

## 5. `on(...)`: chỉ ghép theo danh sách nhãn

`on(namespace,service)` yêu cầu khớp **đúng giá trị** của `namespace` và `service`, bỏ qua những nhãn khác khi xét equality của khóa ghép.

```promql
method:http_errors:rate5m
  / on (namespace, service, method)
method:http_requests:rate5m
```

Ở biểu thức này, các chiều `namespace,service,method` là khóa ghép. Nhưng nếu LHS có nhiều series `status` cho cùng khóa và RHS một series, phải quyết định **gộp status trước** hoặc dùng group modifier đúng semantics.

### 5.1. Khi nào `on` nguy hiểm?

```promql
rate(http_requests_total{status=~"5.."}[5m])
/
on (service)
rate(http_requests_total[5m])
```

Nếu có nhiều pods/status codes trên mỗi service, **cả hai bên có nhiều series cùng `service`**; query có thể lỗi many-to-many. Nếu một phía vô tình chỉ có một series, query có thể chạy nhưng **ghép khác pod/namespace**, tạo kết quả khó nhận biết.

### 5.2. Dùng khóa đúng scope

Nếu service `checkout` tồn tại ở `prod-us/shop` và `staging-us/shop`, `on(service)` là khóa **không đủ** cho tenancy. Ưu tiên `on(cluster,namespace,service)` khi các dimensions này là contract dữ liệu. Nếu `namespace` không có trong một metric, cần chuẩn hóa ở ingress/recording layer hoặc dùng mapping identity đáng tin; không làm rơi nhãn khác đi để query có kết quả.

## 6. `ignoring(...)`: ghép theo mọi nhãn trừ danh sách

`ignoring(status)` có nghĩa **bỏ qua `status` trong matching key**, giữ các nhãn còn lại trong quy tắc so sánh. Ví dụ khi **đã lọc chỉ status 500** và RHS không có status:

```promql
method_status:http_errors:rate5m{status="500"}
/
ignoring(status)
method:http_requests:rate5m
```

Nếu LHS chỉ một status series trên mỗi `method` và các nhãn còn lại giống RHS, one-to-one có thể thành công. Nhưng nếu LHS chứa cả status 500 và 503 cho cùng method, `ignoring(status)` tạo hai phần tử cùng matching key → cần gộp status hoặc matching many-to-one đúng.

### 6.1. So sánh `on` và `ignoring`

| Cách dùng | Khóa ghép | Đặc điểm |
|---|---|---|
| Mặc định | Nhãn phù hợp đầy đủ | Dễ trả empty khi một phía thêm labels |
| `on(service)` | Chỉ `service` | Dễ bỏ qua `cluster/namespace` quan trọng |
| `on(cluster,namespace,service)` | Ba nhãn nêu ra | Cố định contract scope |
| `ignoring(status)` | Tất cả nhãn **trừ status** | Giữ kiểm tra các chiều không chủ động bỏ |
| `ignoring(pod,instance,status)` | Các nhãn còn lại | Có thể tạo khóa không duy nhất sau khi bỏ nhiều chiều |

**`ignoring` không có nghĩa các nhãn bị bỏ “biến mất khỏi source series”**. Nó thay **matching key**, còn nhãn output phụ thuộc operator/grouping. Không dùng `ignoring` như một cách xóa labels khỏi TSDB.

## 7. `group_left`: bên trái có nhiều phần tử cùng một khóa

Khi LHS có nhiều `method,status` còn RHS chỉ một total theo `method`, phép chia many-to-one có thể hợp lệ:

```promql
method_status:http_errors:rate5m
/
on (namespace, service, method)
group_left
method:http_requests:rate5m
```

Điều kiện: RHS **phải có đúng một series** trên mỗi `namespace,service,method`. Kết quả còn có các series phía trái (many-side), gồm nhãn `status` nếu được giữ theo quy tắc; đây là tỷ lệ **từng status/method**, không phải tổng 5xx ratio của service.

### 7.1. Vì sao không gắn `group_left` cho mọi phép chia?

`group_left` nói “bên phải là một”, **không tạo tính duy nhất cho bên phải**. Nếu RHS có hai series do `region` hoặc `instance` khác nhau nhưng matching key bỏ qua những nhãn ấy, Prometheus vẫn báo lỗi duplicate series/many-to-many. Giải pháp là **sửa khóa và tính đúng granularity**, không đổi `group_left` thành `group_right` một cách ngẫu nhiên.

### 7.2. Nhãn trong `group_left(label)` lấy từ đâu?

`group_left(team)` sao chép thêm label `team` **từ bên one-side (RHS)** vào các kết quả phía many-side:

```promql
(
  sum by (cluster, namespace, service, pod) (
    rate(http_requests_total[5m])
  )
)
* on (cluster, namespace, service)
  group_left(team)
  service_info
```

Ở đây muốn metadata `service_info` có **một series duy nhất cho mỗi cluster/namespace/service**, với value bằng 1. Nếu có nhiều service_info cùng khóa thì phép join **không còn đúng many-to-one**.

### 7.3. Khi thiếu `team` trên RHS

`group_left(team)` không sinh một giá trị `team` thần kỳ. Với một series RHS không có nhãn ấy, output không có nhãn tương ứng. Phải kiểm dữ liệu metadata/canonical mapping; không tự mặc định group modifier là `label_replace`.

## 8. `group_right`: bên phải mới là phía many

Đảo vị trí vectors có thể yêu cầu `group_right`:

```promql
service_info
* on (cluster, namespace, service)
  group_right(team)
sum by (cluster, namespace, service, pod) (
  rate(http_requests_total[5m])
)
```

**Ví dụ trên có ý nghĩa khi** `service_info` là one-side unique và có value 1: `group_right(team)` lấy nhãn `team` từ one-side (LHS) để thêm vào kết quả phía many-side (RHS). Nếu metadata value khác 1, phép nhân sẽ làm sai rate. Trong thực tế, mẫu **traffic * on(...) group_left(team) service_info** dễ đọc hơn.

### 8.1. Không đảo phép chia tùy tiện

`errors / total` khác `total / errors`. Nếu đổi thứ tự chỉ để dùng `group_right`, bạn đã **đổi đại lượng**. Định hướng phép toán trước rồi mới chọn cardinality modifier; với phép nhân metadata-value-1, thứ tự có thể hoán đổi về số học nhưng labels output có thể khác.

### 8.2. Quy tắc duy nhất của output

PromQL yêu cầu mỗi result series phải có **labelset duy nhất**. Một phép join có thể lỗi dù mỗi bên có match nếu hai kết quả sẽ có labelsets trùng nhau sau khi bỏ nhãn. Khi gặp lỗi, xác minh tính duy nhất của matching key và result labelsets, không chỉ đếm số raw series.

## 9. Đọc đúng lỗi “many-to-many matching not allowed”

Ví dụ metadata:

```text
service_info{cluster="prod",namespace="shop",service="checkout",pod="a",team="payments"} 1
service_info{cluster="prod",namespace="shop",service="checkout",pod="b",team="payments"} 1

http_request_rate{cluster="prod",namespace="shop",service="checkout",pod="a"} 10
http_request_rate{cluster="prod",namespace="shop",service="checkout",pod="b"} 20
```

Thử:

```promql
http_request_rate
* on (cluster, namespace, service)
  group_left(team)
service_info
```

Với matching key `cluster=prod,namespace=shop,service=checkout`, cả hai bên đều có **hai series**. `group_left` không cho phép RHS có 2 series cùng key; phép ghép trở thành many-to-many và bị từ chối.

### 9.1. Cách sửa A: nếu metadata ổn định trên mọi Pod

Nếu cả hai dòng `service_info` thực sự cùng team, tạo **một series duy nhất** theo khóa service:

```promql
http_request_rate
* on (cluster, namespace, service)
  group_left(team)
max by (cluster, namespace, service, team) (
  service_info
)
```

**Điều kiện để mẫu này đúng:** mỗi service có **một team duy nhất** trong từng cluster/namespace. Nếu hai team khác nhau, `max by(...,team)` vẫn tạo hai series RHS trên một matching key và join lỗi — đây là một **tín hiệu hợp đồng metadata bị vi phạm**, không phải cần xóa thêm `team`.

### 9.2. Cách sửa B: nếu metadata thật sự theo Pod

Nếu owner khác nhau giữa các Pods, giữ `pod` trong khóa:

```promql
http_request_rate
* on (cluster, namespace, service, pod)
  group_left(team)
service_info
```

Điều kiện RHS unique theo `cluster,namespace,service,pod`. Khi query nguyên bản phía trái đã có nhãn `pod` thì đây có thể là phép join đúng. Không aggregate rate xuống cấp service trước rồi lại mong có thể ghép metadata ở cấp pod — **chiều pod đã mất**.

### 9.3. Cách sửa C: nhận lỗi metadata và không join

Nếu không thể xác định “mỗi service thuộc đúng một team” hay “mỗi Pod có đúng một owner”, không nên gộp tùy ý bằng `max` rồi coi data là đúng. Chặn rollout quy tắc mới, sửa nguồn `service_info`, dedup HA labels hoặc resource mapping. Một query chạy được nhưng gán sai owner có thể page nhầm team.

## 10. Đếm duplicate keys trước khi áp group modifier

Kiểm uniqueness của RHS:

```promql
count by (cluster, namespace, service) (
  service_info
)
```

Chỉ những khóa có nhiều hơn một RHS series:

```promql
count by (cluster, namespace, service) (
  service_info
) > 1
```

Theo ví dụ lỗi, kết quả:

```text
{cluster="prod",namespace="shop",service="checkout"} 2
```

Nếu muốn ghép theo `pod`:

```promql
count by (cluster, namespace, service, pod) (
  service_info
) > 1
```

Nếu query sau trả empty, nó chỉ chứng tỏ **ở timestamp hiện tại không có hơn một series trên những keys đó**. Nó không chứng minh metadata luôn đúng trong suốt lịch sử hoặc không có stale series. Kiểm theo thời gian, deploys và remote HA dedup nếu lỗi chỉ xuất hiện chập chờn.

### 10.1. Xem những nhãn đang tạo ra duplicates

```promql
count by (cluster, namespace, service, pod, team, job, instance) (
  service_info
)
```

Nếu chỉ khác `job`, có thể do hai scrape jobs thu cùng một endpoint. Nếu chỉ khác `replica`, có thể do HA Prometheus remote-write mà query backend không dedup. Nếu khác `team`, đó là xung đột metadata. **Không drop `replica` trước khi backend HA dedup đã có contract**, vì cộng/ghép có thể làm nhân đôi values.

### 10.2. So hai bên trước khi ghép

```promql
count by (cluster, namespace, service) (
  http_request_rate
)
```

```promql
count by (cluster, namespace, service) (
  service_info
)
```

| Số phần tử LHS | Số phần tử RHS | Kết luận |
|---:|---:|---|
| 1 | 1 | One-to-one, thường không cần group modifier |
| 5 | 1 | Many-to-one, có thể dùng `group_left` |
| 1 | 5 | One-to-many, có thể dùng `group_right` nếu đúng nghiệp vụ |
| 5 | 5 | Many-to-many, arithmetic không hỗ trợ; sửa keys/aggregation |
| 0 | 1 | Không có LHS để ghép; không có kết quả |
| 5 | 0 | Không có RHS; LHS unmatched bị bỏ |

**Đây là phân loại theo cùng matching key**, không phải tổng toàn vector. Một vector có hàng nghìn series vẫn có thể ghép one-to-one nếu mỗi matching key chỉ có một phần tử.

## 11. Khi không có lỗi nhưng kết quả đột nhiên biến mất

Hai phía đều có dữ liệu:

```text
LHS: request_errors{cluster="prod",service="checkout",namespace="shop"} 5
RHS: request_total{cluster="prod",service="checkout",namespace="shop",region="ap-southeast-1"} 100
```

`request_errors / request_total` không ghép theo mặc định do RHS có `region` mà LHS thiếu. Kiểm từng vế:

```promql
request_errors
```

```promql
request_total
```

Rồi chọn **cách sửa đúng dữ liệu**:

```promql
request_errors
/
ignoring(region)
request_total
```

Chỉ hợp lệ nếu `region` không mang ý nghĩa phân tách đáng giữ cho kết quả và RHS vẫn unique sau khi bỏ region. Nếu cùng service thực sự triển khai **hai regions**, bỏ `region` có thể tạo **duplicate match** hoặc ghép sai scope. Khi đó cần phân chia numerator theo region, hoặc aggregate denominator ở cùng granularity theo yêu cầu SLO.

### 11.1. So list labelsets thực

```promql
count by (__name__, cluster, namespace, service, region, pod, status) (
  {__name__=~"request_errors|request_total"}
)
```

Query dạng liệt kê trên chỉ dùng khi số series nhỏ/đã giới hạn scope. Nó giúp phát hiện labelset lệch nhưng không thay thế việc xem một số raw series đầy đủ. Nếu dùng regex rộng không giới hạn trên TSDB lớn, query có thể đắt; thu hẹp bằng `job,environment,cluster,service`.

### 11.2. Đừng dùng `on()` trống tùy tiện

`on()` với danh sách nhãn trống khiến mọi phần tử được xét cùng **khóa match rỗng**. Nếu mỗi phía nhiều phần tử, rất dễ lỗi many-to-many; nếu một phía đúng một phần tử, đó là phép ghép với một giá trị global trên toàn vector — **chỉ nên dùng khi business thực sự muốn scalar-like global normalization**.

### 11.3. Matching không tự xử lý No Data

Nếu một RHS thực sự absent do stale/lookup window, thêm `ignoring(...)` không tạo sample mới. Phân biệt **mismatch labels** (hai bên có series nhưng key khác) với **missing series** (một bên không có data). Kiểm `count_over_time`, `up`/inventory và timestamps nếu nghi missing.

## 12. Nhãn biến mất do `sum` mà không có `by`

```promql
sum(rate(http_requests_total[5m]))
```

cho **một kết quả tổng** của tất cả series phù hợp tại timestamp, **bỏ mọi nhãn phân nhóm**; không còn `cluster,namespace,service,method,status,pod`. Đây có thể là lựa chọn đúng cho toàn hệ, nhưng thường **sai** nếu dashboard vẽ từng service.

Để giữ ba chiều:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

Để loại các nhãn cụ thể mà giữ những nhãn còn lại:

```promql
sum without (instance, pod, status, method) (
  rate(http_requests_total[5m])
)
```

### 12.1. `by` và `without` khác nhau khi schema labels thay đổi

| Cú pháp | Nhãn được giữ | Nguy cơ |
|---|---|---|
| `sum by(cluster,namespace,service)` | Chỉ ba nhãn chỉ định (nếu có) | Bỏ chiều mới như region/tenant nếu không cập nhật |
| `sum without(pod,instance)` | Mọi nhãn khác hai nhãn ấy | Vô tình giữ status/method/build_id, tăng cardinality |
| `sum(...)` | Không có nhãn grouping | Trộn tất cả scope |

Chọn `by` khi muốn **hợp đồng nhãn output cố định** như SLO theo cluster/namespace/service. Chọn `without` khi biết chính xác những nhãn là implementation details và các nhãn còn lại cùng granularity. Không coi hai biểu thức tương đương trong mọi tương lai khi instrumentation thêm nhãn mới.

### 12.2. Bỏ nhãn khiến alerts gộp nhầm

```promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
```

cộng lỗi 5xx của mọi namespace/cluster cùng `service`. Nếu production và staging đều có service `checkout`, một lỗi staging có thể làm alert production fire, hoặc traffic prod lớn che lỗi staging. Giữ đầy đủ các nhãn scope để đánh giá đúng policy.

## 13. Metric name biến mất không đồng nghĩa label dữ liệu mất

`__name__` là tên metric, cũng là một nhãn đặc biệt. Với arithmetic vector-vector:

```promql
http_requests_total / http_requests_total
```

metric name **bị loại khỏi kết quả** theo semantics PromQL; output thường hiển thị:

```text
{cluster="prod",namespace="shop",service="checkout",pod="a",status="200"} 1
```

Sự biến mất `__name__` trong một phép chia **không phải mất service/namespace**. Nếu cần tên metric bền vững cho output, dùng recording rule:

```yaml
groups:
  - name: demo
    rules:
      - record: service:http_error:ratio5m
        expr: |
          sum by (cluster, namespace, service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
          /
          sum by (cluster, namespace, service) (
            rate(http_requests_total[5m])
          )
```

### 13.1. `bool` thay đổi giá trị và metric name

```promql
up == 0
```

mặc định **lọc** và giữ sample gốc của những target có `up=0` (giá trị là 0), còn targets có `up=1` bị bỏ.

```promql
up == bool 0
```

trả **1** cho target có `up=0` và **0** cho target có `up=1` (những phần tử hiện diện phù hợp), đồng thời bỏ metric name. `bool` **không tạo 0** cho targets **absent/unmatched**.

### 13.2. Lỗi đếm targets down

```promql
count(up == 0)
```

đếm số target đang có `up=0`. Ngược lại:

```promql
count(up == bool 0)
```

đếm **cả targets up=0 lẫn up=1** (tức số targets có series), không phải số targets down. Nếu đã dùng `bool`, lấy:

```promql
sum(up == bool 0)
```

để cộng giá trị 1/0 của targets hiện có, nhưng cần thêm **expected inventory** nếu targets biến khỏi discovery.

## 14. Set operators `and`/`or`/`unless` không phải arithmetic joins

```promql
rate(http_requests_total[5m])
and on (cluster, namespace, service)
service_info
```

`and` **giữ các giá trị từ LHS** nếu có ít nhất một matching element RHS; nó **không nhân** giá trị metadata, không copy `team`. Các set operators cho phép matching membership theo nhiều phần tử, không dùng `group_left`/`group_right`.

| Toán tử | Công dụng | Lưu ý |
|---|---|---|
| `and` | Giữ LHS có match RHS | Không copy thêm nhãn từ RHS |
| `or` | Union LHS và phần RHS không match | Không phải fallback zero hoàn chỉnh theo business |
| `unless` | Giữ LHS không có match RHS | Kiểm absence tương đối giữa hai inventories |
| `* on(...) group_left(...)` | Nhân numeric + enrichment | RHS unique theo matching key |

### 14.1. Kiểm inventory thiếu metadata

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
unless on (cluster, namespace, service)
service_info
```

Query này trả traffic-series có source nhưng **không có service_info match**, hữu ích để phát hiện metadata mapping thiếu. Nó không cho biết team là ai; muốn enrich thì sửa metadata và join riêng.

### 14.2. Set operator không chữa nhiều loại dữ liệu trùng

Nếu `service_info` có hai team khác nhau cho cùng service, `and` chỉ kiểm **có một metadata match nào đó**, không kiểm tính nhất quán team. Thêm query `count by(cluster,namespace,service)(service_info)>1` hoặc assertion uniqueness.

## 15. Bảng chọn toán tử theo mục tiêu

| Mục tiêu | Cách tiếp cận | Tránh |
|---|---|---|
| Tỷ lệ 5xx theo service | `sum by(keys)(rate(5xx)) / sum by(keys)(rate(all))` | `avg(pod ratio)` không trọng số |
| Thêm owner/team cho Pod rates | `* on(service keys) group_left(team) unique_service_info` | Join metadata có duplicates |
| Lọc traffic chỉ của service có metadata | `and on(service keys) service_info` | Nhân nhầm metadata value ≠1 |
| Tìm service thiếu metadata | `unless on(service keys) service_info` | Coi No Data như zero |
| Giữ traffic theo namespace và service | `sum by(cluster,namespace,service)` | `sum by(service)` nếu trùng tên |
| Tỷ lệ theo status | `group_left` khi giữ nhiều status/one total | `group_left` cho global SLO ratio |
| Đếm những target down hiện có | `count(up==0)` hoặc `sum(up==bool 0)` | `count(up==bool 0)` |
| Phát hiện Counter reset | `resets(counter[window])` từng series | `resets(sum(counter) ...)` |
| p95 classic histogram | `histogram_quantile(φ,sum by(keys,le)(rate(bucket[window])))` | `avg(pod_p95)` |

**Tóm lại:** thứ tự quyết định là **granularity nghiệp vụ → dữ liệu nguồn → hàm Counter → aggregation → matching → output labels**, không phải “thử group modifier tới khi query hết lỗi”.

## 16. Vì sao trung bình các tỷ lệ thường sai?

Giả sử hai Pods cùng thuộc một service nhưng phục vụ lưu lượng rất khác nhau:

| Pod | Total requests/phút | 5xx requests/phút | Tỷ lệ lỗi Pod |
|---|---:|---:|---:|
| A | 90 | 9 | 9/90 = 10% |
| B | 10 | 5 | 5/10 = 50% |
| **Toàn service** | **100** | **14** | **14/100 = 14%** |

Nếu cho mỗi Pod trọng số bằng nhau:

```text
avg(pod_error_ratio) = (10% + 50%) / 2 = 30%
```

Nếu trả lời câu hỏi “trong tất cả requests của service, bao nhiêu phần trăm bị lỗi?”:

```text
service_error_ratio = (9 + 5) / (90 + 10) = 14%
```

**Đây không phải sai số làm tròn**. Một request trên Pod B được đại diện lớn hơn chín lần khi lấy trung bình hai tỷ lệ Pod. SLO dựa trên tổng số requests cần **ratio of sums**: cộng tử/mẫu theo cùng population rồi mới chia.

### 16.1. Truy vấn đúng cho Counter

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

Với các rates phù hợp bảng trên, kết quả là **0,14**. Cả hai vế có cùng time window và nhãn grouping. `rate` xử lý resets riêng từng Counter trước khi aggregate.

### 16.2. Anti-pattern: trung bình tỷ lệ Pods

```promql
avg by (cluster, namespace, service) (
  (
    sum by (cluster, namespace, service, pod) (
      rate(http_requests_total{status=~"5.."}[5m])
    )
    /
    sum by (cluster, namespace, service, pod) (
      rate(http_requests_total[5m])
    )
  )
)
```

Đây là **trung bình tỷ lệ lỗi của các Pods có tỷ lệ hợp lệ**, không phải tỷ lệ lỗi theo requests của toàn service. Nó chỉ hợp lý nếu business thực sự muốn “Pod trung bình có tỷ lệ lỗi bao nhiêu?” với Pods trọng số bằng nhau.

### 16.3. Khi một Pod có ít traffic

| Pod | Total rate | Error rate | Pod ratio |
|---|---:|---:|---:|
| A | 1000/s | 10/s | 1% |
| B | 1/s | 1/s | 100% |
| Toàn service | 1001/s | 11/s | ≈1,099% |

`avg(1%,100%)=50,5%` nhưng tỷ lệ request thực tế khoảng 1,099%. Nếu muốn phát hiện Pod B bất thường dù ít traffic, hiển thị thêm **top Pod ratios** với minimum traffic filter; đừng thay SLO của toàn service bằng trung bình không trọng số.

## 17. Trung bình theo thời gian cũng cần trọng số

Hai cửa sổ một phút có traffic khác nhau:

```text
Phút 1: 1 lỗi / 1 request      = 100%
Phút 2: 1 lỗi / 999 requests   ≈ 0,1001%
```

Trung bình hai tỷ lệ phút khoảng 50,05%; tỷ lệ theo tổng events là **2/1000=0,2%**. `avg_over_time` trên tỷ lệ đã tính theo từng phút **không tự tương đương** error ratio dài hạn.

### 17.1. Truy vấn event-weighted trong một cửa sổ dài

```promql
sum by (cluster, namespace, service) (
  increase(http_requests_total{status=~"5.."}[30d])
)
/
sum by (cluster, namespace, service) (
  increase(http_requests_total[30d])
)
```

Đây là ý tưởng tổng số events 5xx chia tổng requests trong 30 ngày, có xử lý Counter resets/extrapolation. **Truy vấn raw 30d có thể rất đắt**: thực tế cần recording rules, retention và remote query backend đủ capacity, nhưng không được thay bằng `avg` tùy tiện làm đổi mẫu số nghiệp vụ.

### 17.2. Không nhầm metric của một ngày và trung bình samples

Một recording rule `service:http_error:ratio5m` được lưu mỗi phút tạo một time series của **tỷ lệ từng cửa sổ 5m**. `avg_over_time(service:http_error:ratio5m[30d])` cho trung bình các ratios trong ngày tháng; nó không tổng hợp đúng request-count weighting, nhất là khi traffic theo giờ/ngày thay đổi mạnh.

## 18. Sai do tổng hợp làm mất ranh giới môi trường

```text
prod/shop/checkout: total=900/s, 5xx=9/s  → 1%
dev/shop/checkout:  total=10/s,  5xx=5/s  → 50%
```

```promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
```

Kết quả là `14/910 ≈ 1,538%` — **không phải** tỷ lệ production (1%) hoặc dev (50%). Vì đã `sum by(service)`, không thể tách lại môi trường từ kết quả này.

Để bảo toàn phạm vi:

```promql
sum by (environment, cluster, namespace, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (environment, cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

### 18.1. Không phải thêm càng nhiều labels càng tốt

Nếu giữ `pod,instance,route,method,status` khi chỉ cần SLO cấp service, output có quá nhiều tỷ lệ con và khó alert. Giữ nhãn đủ định danh SLO scope; khi muốn tỷ lệ theo route, thêm `route` vào **cả numerator và denominator**.

### 18.2. Nhãn môi trường/tenant là một phần contract

Service `api` có thể tồn tại ở nhiều namespaces và clusters. Nếu multi-tenant backend dùng `tenant` hoặc `organization`, đừng loại các nhãn này trong `sum` hoặc `on` trừ khi thật sự muốn gộp toàn bộ. Tiêu đề Grafana panel ghi “prod” không chứng minh PromQL đã lọc production.

## 19. Counter reset: bắt buộc `rate` trước aggregation

```text
Thời điểm     Pod A   Pod B    Tổng
00:00         100    1000     1100
00:01         120    1080     1200
00:02           4    1130     1134  ← Pod A reset
00:03          14    1180     1194
```

Sai:

```promql
rate(
  (
    sum by (cluster, namespace, service) (
      http_requests_total
    )
  )[5m:1m]
)
```

Tổng giảm 1200→1134 dù chỉ A reset; PromQL có thể diễn giải là **toàn service reset**, không nhận biết từng series. Nếu Pod B tăng đủ nhanh khiến tổng không giảm, reset A lại bị **che hoàn toàn**.

Đúng:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

`rate` xử lý reset trên mỗi `pod,instance,status` series, rồi tổng rates. Nếu Pod mới có labelset mới hoặc missing samples, PromQL vẫn không thể khôi phục events chưa từng đo.

### 19.1. Tìm Pod có dấu hiệu Counter reset

```promql
sum by (cluster, namespace, service, pod) (
  resets(http_requests_total[30m])
)
```

Nếu metric có nhiều series theo `status`, tổng `resets` có thể lớn hơn **số lần restart thực** vì nhiều Counters cùng reset. Kiểm `process_start_time_seconds`, container restart count và deploys trước khi kết luận.

### 19.2. `irate` có cùng yêu cầu thứ tự

```promql
sum by (cluster, namespace, service) (
  irate(http_requests_total[5m])
)
```

`irate` phản ứng nhanh hơn khi vẽ tín hiệu biến động, nhưng dễ nhiễu và không phù hợp với nhiều alerts. Giống `rate`, phải áp lên **từng Counter series** trước `sum` để không che resets.

## 20. Mẫu số và tử số phải cùng population

```text
status=200 → 80 requests
status=404 →  5 requests
status=500 → 10 requests
status=503 →  5 requests
Total      →100 requests
```

Error ratio 5xx là 15/100=15%:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

### 20.1. Sai: mẫu số chỉ đếm 2xx

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total{status=~"2.."}[5m]))
```

Với bảng trên, phép chia sai này tính 15/80=18,75%, không phải 15%. Nó đo **5xx/2xx**, không phải **5xx/tất cả requests**.

### 20.2. Sai: numerator prod nhưng denominator mọi môi trường

```promql
sum by (service) (
  rate(http_requests_total{environment="prod",status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
```

Nếu denominator gồm cả dev/staging, tỷ lệ prod bị pha loãng. **Cả hai vế phải dùng cùng environment/tenant scope**, cùng time window và cùng population of requests.

### 20.3. Sai: downstream attempts thay external requests

Gateway có thể retry nội bộ: `gateway_requests_total` đo requests từ clients, `backend_request_attempts_total` đo attempts xuống service. Không lấy backend errors chia gateway requests nếu SLO yêu cầu lỗi trên external requests, trừ khi có mapping rõ. Metric name giống “requests” chưa đủ để khẳng định cùng population.

## 21. Mẫu số bằng 0: NaN, +Inf và empty khác nhau

Với matched float samples:

- `0 / 0` có thể ra `NaN`.
- Giá trị dương chia 0 có thể ra `+Inf`.
- Nếu denominator **không có series**, vector arithmetic **không tạo kết quả**, không tự sinh 0.

### 21.1. Lọc những services có denominator dương

```promql
(
  sum by (cluster, namespace, service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  /
  sum by (cluster, namespace, service) (
    rate(http_requests_total[5m])
  )
)
and on (cluster, namespace, service)
(
  sum by (cluster, namespace, service) (
    rate(http_requests_total[5m])
  ) > 0
)
```

`and` chỉ giữ tỷ lệ có denominator dương. Đây là chính sách hiển thị một tỷ lệ được định nghĩa, **không phải** kết luận expected service khỏe khi không có telemetry.

### 21.2. Đừng dùng epsilon mặc định

```promql
# ANTI-PATTERN nếu chưa định nghĩa smoothing.
numerator / (denominator + 0.000001)
```

Epsilon làm thay đổi tỷ lệ traffic thấp và có thể che denominator zero/missing. Nếu có nhu cầu thống kê về minimum sample hoặc smoothing, phải định nghĩa riêng và test rõ.

## 22. Numerator 5xx absent: zero-fill có điều kiện

Một số exporter chỉ tạo Counter status 500 **sau lỗi đầu tiên**. Nếu denominator có requests đầy đủ nhưng numerator empty, phép chia sẽ không có kết quả. Khi source contract **xác nhận** không có series 5xx nghĩa không phát sinh 5xx, có thể dùng:

```promql
(
  sum by (cluster, namespace, service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  or on (cluster, namespace, service)
  (
    0 * sum by (cluster, namespace, service) (
      rate(http_requests_total[5m])
    )
  )
)
/
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

`or on(keys)` giữ numerator thật khi có, chỉ dùng zero theo denominator-derived vector ở services có total-series hiện diện. Khác `or vector(0)`, cách này giữ đúng nhãn và không tạo một service zero toàn cục.

### 22.1. Denominator rate=0 vẫn cần quy tắc

`0/0=NaN` nếu Counter tổng đủ samples nhưng không tăng. Lọc denominator dương như mục 21 hoặc hiển thị **NoTraffic** riêng; không tự công bố 0% SLO khi không có request.

### 22.2. Zero-fill có thể che mất data

Nếu numerator biến mất vì metric relabeling, exporter bug, permission, scrape loss hoặc remote lag, nó **không có nghĩa không có lỗi**. Chỉ dùng fallback khi hiểu instrumentation contract và vẫn theo dõi data coverage/freshness.

### 22.3. Granularity hai phía phải giống nhau

Nếu numerator vẫn theo `route` còn denominator đã theo service, `or on(service)` có thể giữ LHS theo route và gây matching/scope sai ở phép chia tiếp. Aggregate **cả hai vế** về cùng keys trước fallback.

## 23. `avg`, `sum` và `max` trả lời những câu hỏi khác nhau

Ba Pods có request rates:

```text
pod-a 100 req/s
pod-b  10 req/s
pod-c   5 req/s
```

| Truy vấn | Kết quả | Ý nghĩa |
|---|---:|---|
| `sum(rate(...))` | 115 req/s | Tổng throughput service |
| `avg(rate(...))` | 38,333 req/s | Throughput trung bình một series/Pod |
| `max(rate(...))` | 100 req/s | Pod lớn nhất |
| `count(rate(...))` | 3 | Số series có rate |

Không gọi `avg(rate(...))` là “throughput service” vì nó không cộng tất cả requests. Trong một deployment HA hoặc sharded, `sum` có thể đúng khi mỗi Pod thực hiện công việc khác nhau; nếu hai pipelines cùng đo một request thì **sum bị double count** và cần sửa instrumentation/dedup.

### 23.1. `avg_over_time` khác `avg by`

`avg by(service)(rate(Counter[5m]))` lấy trung bình **giữa các series** tại một timestamp. `avg_over_time(metric[5m])` lấy trung bình **các samples của cùng series theo thời gian**. Từ “trung bình” không đủ để suy ra phép toán hay trọng số.

### 23.2. Một Gauge có thể được sum

```promql
sum by (cluster, namespace, service) (
  http_inflight_requests
)
```

Nếu `http_inflight_requests` là Gauge của số requests đang xử lý ở mỗi Pod (không double count), sum cho tổng concurrent requests hợp lý. `rate(http_inflight_requests[5m])` chỉ là tốc độ biến đổi Gauge, **không** phải request throughput.

### 23.3. Max của Pod ratio không phải service ratio

`max by(service)(pod_error_ratio)` trả tỷ lệ Pod tệ nhất và có thể hữu ích cho troubleshooting, nhưng không thay event-weighted service ratio. Hiển thị thêm minimum sample count để tránh báo động vì một Pod chỉ nhận một request.

## 24. Scalar operations không phải vector matching

```promql
rate(http_requests_total[5m]) * 100
```

`100` là scalar, nên không cần matching labels. Những nhãn bình thường của vector side được giữ; metric name thường bị loại theo arithmetic semantics. Phép nhân này **không gộp** Pods/services. Nếu kết quả chỉ còn một series, hãy xem selectors/aggregation trước đó.

Khác với:

```promql
rate(http_requests_total[5m]) / service_requests:rate5m
```

Trong đó RHS là **instant vector**. Nếu denominator chỉ có `service` mà numerator thêm `pod,status`, one-to-one có thể không match; cần tổng hợp hoặc matching many-to-one đúng nghiệp vụ.

## 25. Comparison `bool` có thể làm đếm sai

```promql
up == 0
```

lọc chỉ những target có `up=0`. Còn:

```promql
up == bool 0
```

trả 1 cho targets down và 0 cho targets up; chỉ xét targets **có series**. Metric name bị loại với `bool`.

### 25.1. Đếm số target lỗi

```promql
count(up == 0)
```

đếm số target đang có `up=0`. Nhưng:

```promql
count(up == bool 0)
```

đếm **mọi target có series**, bao gồm phần tử có giá trị bool 0. Nếu dùng `bool`, phải:

```promql
sum(up == bool 0)
```

để đếm các phần tử có giá trị 1. Cả hai cách chưa phát hiện targets đã biến khỏi service discovery; cần expected inventory.

### 25.2. Comparison giữa hai vectors

`vectorA > vectorB` lọc các matching pairs có điều kiện đúng; `vectorA > bool vectorB` trả 0/1 **chỉ cho các pairs đã match**. Phần tử unmatched không được điền false. `bool` không phải phương pháp sửa No Data.

## 26. Lỗi do nhãn bị mất khi dùng `label_replace` hoặc relabeling

`label_replace` có thể tạo/sửa một nhãn dựa vào nhãn khác:

```promql
label_replace(
  service_info,
  "service",
  "$1",
  "app_name",
  "(.*)"
)
```

Ví dụ có ý nghĩa **chỉ khi `app_name` là canonical service name**; nếu một số series không có `app_name` hoặc regex không khớp, join có thể thiếu nhãn. `label_replace` **không tìm kiếm mapping ngoài Prometheus**, không giải quyết uniqueness và không tạo source-of-truth cho tenancy.

### 26.1. Kiểm mapping trước khi ghép

```promql
count by (cluster, namespace, service) (
  label_replace(service_info, "service", "$1", "app_name", "(.*)")
) > 1
```

Nếu RHS có duplicates trên match key thì vẫn không thể group_left. Với nhiều metadata fields như `service.name` từ OTel, phải kiểm translation strategy/labelling ở ingestion, không tạo keys trùng bằng một regex quá rộng.

### 26.2. `relabel_configs` không giống `metric_relabel_configs`

- Target relabeling tác động target labels trước scrape.
- Metric relabeling có thể đổi/drop series khi ingest.
- `label_replace` trong PromQL chỉ sửa labels **ở kết quả truy vấn**.

Nếu `namespace` mất ngay từ ingest vì relabeling, truy vấn `sum by(namespace)` không thể phục hồi namespace chính xác. Sửa pipeline và kiểm labels tại targets/discovery trước, không “phỏng đoán” namespace từ Pod name.

## 27. Nhãn thay đổi sau rollout: kiểm cùng identity

```text
Trước rollout:
  http_requests_total{service="checkout",namespace="shop",pod="a"}

Sau rollout:
  http_requests_total{service_name="checkout",k8s_namespace_name="shop",pod="b"}
```

Query `sum by(namespace,service)` chỉ hoạt động đúng với một phần labels ở giai đoạn cũ; new labels có thể rơi vào nhóm **không có namespace/service** (nếu series vẫn match metric selector), làm numerator/denominator lệch.

### 27.1. Kiểm dữ liệu mới và cũ

```promql
count by (namespace, service) (
  http_requests_total{job="checkout"}
)
```

```promql
count by (k8s_namespace_name, service_name) (
  http_requests_total{job="checkout"}
)
```

Nếu cùng metric name trộn hai schema, cần migration contract rõ: normalize labels ở ingest, gắn version/source labels để canary và sửa recording rule sau khi dữ liệu đã thống nhất. Một số `count by(namespace,service)` có labels trống **không có nghĩa service thật tên rỗng**.

### 27.2. Dùng join với metadata chỉ khi khóa hợp lệ

Một service_info canonical có thể giúp gán metadata vào raw rates, nhưng nó vẫn phải unique. Không dùng `group_left` để giả định mọi Pod cũ/mới thuộc một namespace nếu data model/mapping chưa được xác nhận.

## 28. Histogram p95 sai vì tổng hợp sai bucket hoặc trung bình quantiles

Với classic histogram:

```text
http_request_duration_seconds_bucket{service="checkout",pod="a",le="0.1"}
http_request_duration_seconds_bucket{service="checkout",pod="a",le="0.5"}
http_request_duration_seconds_bucket{service="checkout",pod="a",le="+Inf"}
... bucket series tương ứng của pod=b
```

Để lấy p95 của toàn service:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, namespace, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

**Thứ tự:** `rate` từng bucket Counter trước (reset-safe), `sum by(...,le)` gộp cùng bucket boundary, rồi `histogram_quantile` trên phân phối đã gộp.

### 28.1. Không được làm trung bình p95 của Pods

```promql
# SAI nếu muốn p95 của tất cả requests toàn service.
avg by (cluster, namespace, service) (
  histogram_quantile(
    0.95,
    sum by (cluster, namespace, service, pod, le) (
      rate(http_request_duration_seconds_bucket[5m])
    )
  )
)
```

p95 không tuyến tính và không thể tổng hợp bằng trung bình p95. Pod ít request có p95 rất cao không thể có trọng số ngang Pod hàng triệu requests trong p95 service.

### 28.2. Thiếu `le` tạo kết quả không hợp lệ

```promql
# SAI: classic histogram mất bucket boundary.
histogram_quantile(
  0.95,
  sum by (cluster, namespace, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

`histogram_quantile` trên classic buckets cần nhãn `le` để biết cumulative boundaries. Nếu mất `le`, input không còn cấu trúc cần thiết; query có thể trả rỗng/NaN hoặc warnings tùy implementation, chứ không phải p95 đáng tin cậy.

### 28.3. Mismatched bucket schemes

Nếu Pods chạy versions khác nhau xuất bucket boundaries khác nhau, gộp classic buckets có thể thiếu một số `le` series ở một Pod. Cần chuẩn hóa histogram bounds trong instrumentation/deploy, kiểm +Inf bucket, units và label schema. PromQL không thể tái tạo chính xác phân phối từ buckets không tương thích tùy ý.

## 29. Native histogram khác classic histogram

Với native histogram series:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, namespace, service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Native histogram chứa phân phối ngay trong một sample, không cần `le`. Tuy nhiên:

- Cần Prometheus/query backend/version hỗ trợ native histograms.
- Query range có thể chứa mix float/native histograms; một số phép toán bỏ elements và trả warnings.
- Merging bucket schemas chỉ hợp lệ nếu compatible; có thể mất output/warning khi incompatibility.
- Arithmetic giữa native histogram samples và float không hỗ trợ cùng tất cả operators.
- Counter reset có thể được nhận diện qua bucket/count/schema, không chỉ một float giảm.

### 29.1. Không sửa lỗi native bằng `sum by(le)`

`le` là chiều của classic buckets. Thêm `le` vào grouping của native histogram có thể không mang nghĩa và che lỗi thực. Xác định **sample type** bằng `HELP/TYPE` và response warnings trước khi dùng công thức.

### 29.2. Summary client quantiles không cộng được

```promql
http_request_duration_seconds{quantile="0.95"}
```

Nếu đây là Summary quantile tính tại client, `avg by(service)` hoặc `sum by(service)` của các quantile samples **không tạo ra p95 service**. Để p95 toàn service có thể gộp, ưu tiên histogram appropriately instrumented. Summary `_sum`/`_count` có thể tính mean (khi sum là Counter hợp lệ), không reconstruct p95.

## 30. Một lỗi nhãn làm gấp đôi remote series

Giả sử hai Prometheus HA replicas scrape cùng exporters và remote write:

```text
http_requests_total{cluster="prod",replica="a",service="checkout",pod="1"} ...
http_requests_total{cluster="prod",replica="b",service="checkout",pod="1"} ...
```

Nếu global query backend chưa dedup:

```promql
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

có thể gần **gấp đôi traffic thực**, dù biểu thức đúng khi các series là workloads khác nhau. Đây là **duplicate ingestion/logical measurement issue**, không giải bằng `avg` bừa bãi vì replicas có thể thiếu samples hoặc không hoàn toàn giống nhau.

### 30.1. Phân biệt HA replica và Pod replica

- Pod A và Pod B phục vụ **những requests khác nhau**: thường **sum** là đúng.
- Prometheus replica A và B **scrape cùng một Pod**: cần **HA dedup** ở query/backend hoặc chọn một dữ liệu canonical.
- Hai exporters khác nhau đo cùng một logical event: phải định nghĩa data source/canonical metric.

### 30.2. `replica` bị mất nhãn không có nghĩa đã dedup

```promql
sum without (replica) (
  rate(http_requests_total[5m])
)
```

chỉ **cộng** hai replica series và **bỏ nhãn replica**, không deduplicate. Hệ còn có thể báo gấp đôi. Dedup phải dùng cơ chế được backend hỗ trợ, với HA labels/ingest/query policy được kiểm thử.

### 30.3. Self-check số lượng nguồn

```promql
count by (cluster, service, pod) (
  http_requests_total
)
```

Một count > 1 **không tự chứng minh duplicate ingestion** nếu metric còn `status/method/route`; cần thêm các nhãn đó để xác định một logical sample stream. Dùng bảng labelsets/metadata và các query có scope hẹp.

## 31. Recording rules: kiểm hợp đồng nhãn từ lúc ghi

Ví dụ hai recording rules được thiết kế cặp đôi:

```yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, namespace, service) (
            rate(http_requests_total[5m])
          )

      - record: service:http_5xx:rate5m
        expr: |
          sum by (cluster, namespace, service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )

      - record: service:http_5xx:ratio5m
        expr: |
          service:http_5xx:rate5m
          /
          service:http_requests:rate5m
```

Cả hai rates có cùng output labelset **cluster,namespace,service**. Phép chia mặc định one-to-one, không cần `on` hoặc group modifier. Trong cùng group, rules theo thứ tự bảo đảm consumer có thể sử dụng output của rules trước trong cùng evaluation theo semantics.

### 31.1. Khi một vế của recording rule bỏ nhãn

```yaml
# ANTI-PATTERN: tử theo service, mẫu theo service+namespace.
- record: service:http_5xx:rate5m
  expr: sum by (service) (rate(http_requests_total{status=~"5.."}[5m]))

- record: service:http_requests:rate5m
  expr: sum by (namespace,service) (rate(http_requests_total[5m]))
```

Hai labels sets khác nhau nên phép chia mặc định **không match**. Thêm `on(service)` có thể tạo duplicate matches giữa nhiều namespaces hoặc trộn sai môi trường. **Sửa ngay tại recording rule output schema** bằng việc giữ cùng scope labels.

### 31.2. `labels` của rule có thể ghi đè labels nguồn

```yaml
- record: service:http_5xx:rate5m
  expr: |
    sum by (environment, cluster, namespace, service) (
      rate(http_requests_total{status=~"5.."}[5m])
    )
  labels:
    environment: production
```

Nếu expression trả dữ liệu cả staging và prod, đặt cố định `environment: production` **không phải lọc** mà **ghi đè nhãn output**, có thể làm sai scope hoặc đụng labelsets. Phải lọc đúng environment tại selector hoặc tách groups/tenant. Rule labels không thay thế access control hoặc data provenance.

### 31.3. Không tạo recording metric name bị xung đột

Hai rules cùng ghi một metric name + labelset và timestamp có thể tạo duplicate/append errors, hoặc consumers đọc dữ liệu khó hiểu. Dùng naming conventions, unique label identities và test rule outputs/cardinality. Không gộp hai semantics khác nhau dưới một recording metric name chỉ vì tên gọn.

## 32. Lỗi khi tính availability thay vì error ratio

Hai cách định nghĩa availability:

1. **Request success ratio**: số requests thành công / tất cả requests.
2. **Target availability**: số targets `up=1` / tổng targets expected.

Hai đại lượng này **không tương đương**:

```promql
# Request-based success ratio, nếu 2xx là định nghĩa success.
sum by (cluster, namespace, service) (
  rate(http_requests_total{status=~"2.."}[5m])
)
/
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

```promql
# Tỷ lệ targets được scrape thành công trong những targets đang có series.
sum by (job) (up)
/
count by (job) (up)
```

Metric thứ hai **chỉ tính targets đang thuộc inventory hiện tại**; target bị xóa khỏi discovery có thể không còn `up` và không được tính vào mẫu số. Cần expected inventory khi mục tiêu là số targets được deploy, không chỉ discovered targets.

### 32.1. Không dùng `avg(up)` làm service SLO request success

`avg by(job)(up)` đo tỷ lệ targets scrape thành công (trên target series còn hiện diện), không đo requests bị lỗi. Một Pod có up=1 có thể trả HTTP 500 cho mọi request, và một Pod có up=0 có thể vẫn nhận traffic ngoài monitoring network.

### 32.2. Nhãn output quyết định page routing

Nếu request success ratio chỉ còn `job`, alert annotations thiếu `namespace/service` có thể page sai team; cần giữ đúng identity labels trong recording expression và labels của alert rule. Không chỉnh Grafana legend để bù một label đã bị mất trước khi alert evaluation.

## 33. Quy trình debug vector matching trong sáu bước

Giả sử truy vấn đích:

```promql
(
  sum by (cluster, namespace, service, pod) (
    rate(http_requests_total[5m])
  )
)
* on (cluster, namespace, service)
  group_left(team)
service_info
```

### Bước 1 — Chạy riêng LHS

```promql
sum by (cluster, namespace, service, pod) (
  rate(http_requests_total{cluster="prod",namespace="shop"}[5m])
)
```

Kiểm số series, labels, timestamps và giá trị. Nếu empty, không tìm lỗi join trước khi sửa source selector/scrape/staleness.

### Bước 2 — Chạy riêng RHS

```promql
service_info{cluster="prod",namespace="shop"}
```

Kiểm labels `team`, `service`, giá trị metric (thường 1), nguồn từ service nào và duplicates giữa Pods/replicas.

### Bước 3 — Xác định matching key

```text
cluster + namespace + service
```

Đây là ranh giới logical service. Không bỏ `namespace` để khớp tạm nếu nhiều tenant trùng tên service.

### Bước 4 — Đếm phía nhiều/phía một

```promql
count by (cluster, namespace, service) (
  service_info{cluster="prod",namespace="shop"}
)
```

Giá trị >1 ở RHS khiến `group_left` không thể dùng trực tiếp. Nếu RHS đã unique nhưng LHS cũng chỉ một series, không cần group modifier.

### Bước 5 — Đối chiếu nhãn output kỳ vọng

```text
Expected:
  {cluster="prod",namespace="shop",service="checkout",pod="a",team="payments"}
  {cluster="prod",namespace="shop",service="checkout",pod="b",team="payments"}
```

Nếu output không có `team`, xem RHS có thật team label không, `group_left(team)` có lấy từ one-side đúng không và có filter/aggregation nào sau join drop team không.

### Bước 6 — Kiểm giá trị và data freshness

Nếu `service_info` value là 2 chứ không phải 1, phép nhân sẽ **nhân đôi rate**; metadata series dùng để enrich nên có contract value 1 hoặc được biến đổi hợp lệ. Kiểm local/remote query lag và snapshot cùng timestamp.

**Không sửa bằng cách thêm `group_left`, xóa labels, hoặc `max` trước khi xác minh 6 bước.**

## 34. Dùng Prometheus HTTP API để xem lỗi đầy đủ

```bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=count by(cluster,namespace,service)(service_info) > 1'
```

Một query sai vector matching có thể trả JSON `status:"error"` với `errorType` và `error` mô tả duplicate series/matching failure. Với query hợp lệ nhưng không match, API có thể trả `status:"success"` và `data.result:[]`.

### 34.1. Đừng nhầm HTTP code với PromQL result

| HTTP/API | Diễn giải |
|---|---|
| 200 + `result` có series | Query có output |
| 200 + `result:[]` | Query hợp lệ nhưng no matching series |
| 400 + `errorType="bad_data"` | Có thể lỗi cú pháp, kiểu hoặc semantic query |
| 422 + `errorType="execution"` | Có thể evaluation error như many-to-many tùy version |
| 503 hoặc timeout | Query processing/timeout/unavailable, không tự là label mismatch |
| 401/403 | HTTP auth/access policy, không sửa bằng `group_left` |

HTTP status và `errorType` cụ thể có thể phụ thuộc Prometheus/reverse proxy/backend version. Hãy lưu **query, timestamp, error class, request ID đã được redacted**; không dán credentials trong URL/API logs.

### 34.2. Dùng cùng timestamp cho hai phía

```bash
curl --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=service_info{cluster="prod",namespace="shop"}' \
  --data-urlencode 'time=1765000000'
```

`1765000000` là timestamp ví dụ, **không phải thời gian hiện tại**. Truy vấn LHS/RHS ở cùng T để tránh suy diễn khác biệt do metrics vừa xuất hiện/biến mất giữa hai lần query. Đối với temporal bugs, chạy lại tại T−1m và T+1m.

### 34.3. Xem warnings/infos

Prometheus bản mới có thể trả thêm `warnings`/`infos` cho native histogram/mixed sample types, sửa monotonicity hoặc incompatible operations. Đừng chỉ nhìn `data.result`; ví dụ query native histogram có thể mất series vì incompatible bucket schemas trong khi những series float vẫn hiện.

## 35. Debug từng lớp, không chỉ query cuối

Khi query cuối sai, tạo bảng điều tra:

| Lớp | Probe | Điều kiểm |
|---|---|---|
| Raw | `http_requests_total{...}` | Metric type/labels/source |
| Từng Counter | `rate(metric[5m])` | Resets, gaps, time window |
| Numerator | `sum by(keys)(rate(5xx))` | Events lỗi, scope |
| Denominator | `sum by(keys)(rate(all))` | Tổng events, denominator>0 |
| Key inventory | `count by(keys)(...)` | Unique keys của từng bên |
| Join | `LHS / on(keys) RHS` hoặc matching mặc định | Matching cardinality |
| Output | `count by(keys)(result)` | Nhãn kết quả, duplicates/missing |
| Consumer | Recording/alert/Grafana | Alert labels/routing, display |

### 35.1. Tìm phạm vi trùng trước

Trên backend có nhiều clusters, luôn lọc một cluster/service trước khi chạy query diagnostics. Nếu dùng `{__name__=~".*"}` trên toàn TSDB rất dễ tạo truy vấn đắt; không tăng query limits chỉ để nhìn tất cả series.

### 35.2. Query dễ tạo nhầm many-to-many

```promql
rate(http_requests_total[5m])
/
on (service)
service_requests:rate5m
```

LHS có nhiều Pods/status, RHS một service → cần many-to-one (nếu muốn tỷ lệ từng raw series), nhưng đó thường **không phải** service 5xx ratio. Đừng “chữa” bằng `group_left` mà quên requirement phải aggregate LHS thành total/numerator đúng.

### 35.3. Kiểm fingerprint của result labels

Hai series với labels sau arithmetic:

```text
{cluster="prod",service="checkout"} 0.1
{cluster="prod",service="checkout"} 0.2
```

không phải hai result series hợp lệ độc lập tại cùng instant evaluation — output series phải có **distinct labelsets**. Nếu một phép join sẽ tạo labels trùng, engine có thể từ chối; sửa granularity/keys hoặc chọn reduction hợp lệ, không chỉ bỏ những labels khiến collision khó thấy.

## 36. Matching errors không nhất thiết do Prometheus query engine

Một lỗi sai nhãn có thể phát sinh từ **instrumentation, scrape/relabeling, remote-write ingestion hoặc datasource layer**.

```mermaid
flowchart LR
    E["Exporter/SDK labels"] --> S["Scrape + relabel"]
    S --> T["Prometheus TSDB / remote write"]
    T --> Q["PromQL match + aggregate"]
    Q --> R["Recording/alert rules"]
    R --> D["Grafana / Alertmanager"]
```

Nếu SDK đổi tên `service.name` thành `service_name`, downstream query `by(service)` không tự sửa. Nếu remote storage giữ cả HA replicas, aggregation có thể double count dù local Prometheus query đúng. Nếu Grafana panel transform xóa field labels, query engine có thể đã trả đúng và lỗi nằm ở visualization.

### 36.1. Local vs remote datasource test

Chạy cùng query tại cùng timestamp trên:

1. Prometheus local ở cluster nguồn.
2. Long-term backend/global query endpoint (nếu dùng).
3. Grafana datasource đã cấu hình (để xác nhận chính xác URL/tenant).

Nếu local đúng nhưng global sai, xem dedup, external labels, remote write queue/tenant, downsampling và lookback/staleness. Nếu API đúng nhưng Grafana legend thiếu labels, xem transformations/overrides, query options và panel alias.

### 36.2. `up=1` không kiểm matching correctness

`up=1` chỉ chứng minh scrape target thành công. Metric names/labels có thể vẫn sai, Counter có thể bị double count, và recording rule có thể bỏ nhãn. Vì thế **monitor cả dữ liệu lẫn query results**, không chỉ availability.

## 37. Mở Rules API khi recording output sai

```bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/rules'
```

Kiểm rule group `name/file/interval`, individual rule `health/lastError/evaluationTime`, và output metric name. Lỗi many-to-many trong một recording rule thường làm evaluation failure, còn query `sum by(service)` hợp lệ nhưng mất `namespace` có thể được đánh giá **health=ok**.

### 37.1. Theo dõi failure và missed riêng

```promql
increase(prometheus_rule_evaluation_failures_total[10m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[10m])
```

Lỗi vector matching có thể khiến Counter failures tăng mà duration không quá dài; một subquery rất đắt có thể khiến missed iterations dù không lỗi. Hai signals khác nhau, cần xem `rule_group`/instance và logs.

### 37.2. Lỗi hợp lệ nhưng sai tỷ lệ không làm Counter tăng

`avg(pod_error_ratio)` là biểu thức PromQL hợp lệ và có thể chạy nhanh; rule engine **không biết business muốn request-weighted ratio**. Unit test với Pods traffic khác nhau và semantic review là bắt buộc, không chỉ `promtool check rules`.

## 38. Đơn vị tỷ lệ: fraction, phần trăm, rate

| Biểu thức | Kết quả | Đơn vị |
|---|---|---|
| `rate(http_requests_total[5m])` | 20 | requests/giây |
| `increase(http_requests_total[5m])` | ~6000 | requests trong 5m, ước tính |
| `sum(rate(5xx))/sum(rate(all))` | 0,14 | Tỷ lệ fraction 0–1 khi population hợp lệ |
| `100 * (ratio)` | 14 | Phần trăm % |
| `histogram_quantile(0.95, ...)` | 0,2 | Giây nếu Histogram instrument theo seconds |

### 38.1. Đừng nhân 100 hai lần

Nếu recording rule đã lưu `service:http_error_percent:rate5m` với expression `100 * numerator/denominator`, Grafana panel Unit “Percent (0–100)” là đúng; nếu panel dùng “Percent (0–1)” sẽ hiển thị sai. Ưu tiên lưu **fraction 0–1** trong recording rules, để consumer chọn format phù hợp và tránh làm sai alert threshold.

### 38.2. Không chia rate cho increase nếu mục tiêu là ratio

`rate(errors[5m])` có đơn vị lỗi/giây, `increase(total[5m])` có đơn vị requests/5m; chia chúng tạo đơn vị 1/giây, không còn fraction. **Tử/mẫu phải có cùng loại hàm và cùng time window**.

## 39. Bài thực hành A — tính ratio có trọng số

Hai Pods của checkout có traffic như sau:

```text
Pod A: HTTP 200 = 81/min, HTTP 500 = 9/min  → 90 total/min.
Pod B: HTTP 200 =  5/min, HTTP 500 = 5/min  → 10 total/min.
```

Tính tay:

```text
Pod A ratio = 9/90 = 10%.
Pod B ratio = 5/10 = 50%.
Trung bình hai Pod ratios = (10% + 50%)/2 = 30%.
Service request-weighted ratio = (9+5)/(90+10) = 14%.
```

**Câu hỏi:** nên chọn 30% hay 14% cho service SLO theo user requests? **Đáp án: 14%** vì SLO đánh giá xác suất một request thuộc service lỗi, không phải tỷ lệ của một Pod được chọn ngẫu nhiên.

### 39.1. Truy vấn PromQL

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

**Tiêu chí đạt:** giải thích được vì sao query này đúng dù hai Pods có traffic chênh lệch; không chỉ học thuộc công thức.

## 40. Bài thực hành B — test tỷ lệ bằng `promtool`

File rule:

```yaml
# /lab/checkout.rules.yml
groups:
  - name: checkout-ratio
    interval: 1m
    rules:
      - record: service:http_5xx:ratio5m
        expr: |
          sum by (cluster, namespace, service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
          /
          sum by (cluster, namespace, service) (
            rate(http_requests_total[5m])
          )
```

File test:

```yaml
# /lab/checkout.test.yml
rule_files:
  - /lab/checkout.rules.yml

evaluation_interval: 1m
fuzzy_compare: true

tests:
  - name: request-weighted-ratio
    interval: 1m
    input_series:
      - series: 'http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="a",status="200"}'
        values: '0+81x6'
      - series: 'http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="a",status="500"}'
        values: '0+9x6'
      - series: 'http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="b",status="200"}'
        values: '0+5x6'
      - series: 'http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="b",status="500"}'
        values: '0+5x6'

    promql_expr_test:
      - expr: 'service:http_5xx:ratio5m{cluster="prod",namespace="shop",service="checkout"}'
        eval_time: 6m
        exp_samples:
          - labels: 'service:http_5xx:ratio5m{cluster="prod",namespace="shop",service="checkout"}'
            value: 0.14

      - expr: 'count by(cluster,namespace,service) (http_requests_total)'
        eval_time: 6m
        exp_samples:
          - labels: '{cluster="prod",namespace="shop",service="checkout"}'
            value: 4
```

### 40.1. Vì sao expected value là 0,14?

`0+81x6` biểu diễn bảy mẫu theo phút, mỗi phút tăng 81. Tương tự bốn Counters có mức tăng 81, 9, 5, 5. `rate` tính events/giây trên từng series; các factors giây triệt tiêu trong tỷ số 14/100 = 0,14. `count by` của bốn raw series là 4.

### 40.2. Chạy trong môi trường có các files lab

```bash
promtool check rules /lab/checkout.rules.yml
promtool test rules /lab/checkout.test.yml
```

Đây là các lệnh học viên cần thực thi trong lab, **không phải tuyên bố đã chạy chúng**. `fuzzy_compare` chỉ bỏ khác biệt floating point rất nhỏ, không thể coi 0,14 và 0,30 bằng nhau. Pin `promtool` cùng version family với Prometheus production.

## 41. Bài thực hành C — phát hiện metadata duplicate

Cho:

```text
service_info{cluster="prod",namespace="shop",service="checkout",pod="a",team="payments"} 1
service_info{cluster="prod",namespace="shop",service="checkout",pod="b",team="payments"} 1

service_requests:rate5m{cluster="prod",namespace="shop",service="checkout",pod="a"} 1.5
service_requests:rate5m{cluster="prod",namespace="shop",service="checkout",pod="b"} 0.167
```

### 41.1. Query nào lỗi?

```promql
service_requests:rate5m
* on (cluster, namespace, service)
  group_left(team)
service_info
```

**Đáp án:** RHS có hai series cùng key `cluster,namespace,service`. `group_left` đòi RHS one-side unique, nên query báo duplicate/many-to-many.

### 41.2. Kiểm bằng query

```promql
count by (cluster, namespace, service) (
  service_info
) > 1
```

Kết quả ví dụ:

```text
{cluster="prod",namespace="shop",service="checkout"} 2
```

### 41.3. Chọn một trong hai data contracts

Nếu owner là theo service và mọi Pod cùng team:

```promql
service_requests:rate5m
* on (cluster, namespace, service)
  group_left(team)
max by (cluster, namespace, service, team) (
  service_info
)
```

Nếu owner là theo Pod:

```promql
service_requests:rate5m
* on (cluster, namespace, service, pod)
  group_left(team)
service_info
```

**Không tự chọn bằng cách nào query chạy được.** Nếu có hai `team` khác nhau cho cùng service và mục tiêu là owner theo service, metadata contract đang bị vi phạm. `max by(...,team)` sẽ vẫn tạo nhiều RHS series, không sửa được.

## 42. Bài thực hành D — kết quả mất nhãn sau aggregation

Hai raw series:

```text
http_requests_total{environment="prod",cluster="eu",namespace="shop",service="checkout"}
http_requests_total{environment="dev",cluster="eu",namespace="shop",service="checkout"}
```

Một recording rule:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Câu hỏi:

1. Output còn nhãn `environment`, `cluster` và `namespace` không? **Không.**
2. Có thể thêm `on(environment,namespace,service)` sau đó để tách prod/dev không? **Không**, labels nguồn đã bị loại khỏi output.
3. Nếu alert routing theo `namespace`, có rủi ro gì? **Page nhầm team hoặc không route được**.
4. Sửa đúng chỗ nào? **Tại aggregation đầu tiên**:

```promql
sum by (environment, cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

### 42.1. Kiểm nhãn trước/sau

```promql
count by (environment, cluster, namespace, service) (
  http_requests_total
)
```

So sánh với group labels của recording output qua `/api/v1/query`. Đừng sửa bằng Grafana legend hoặc alert annotation khi dữ liệu nhãn đã mất từ upstream rule.

## 43. Bài thực hành E — nhãn HA làm nhân đôi traffic

Cho cùng một logical metric từ hai Prometheus replicas:

```text
http_requests_total{cluster="prod",replica="a",service="api",pod="p1"} ...
http_requests_total{cluster="prod",replica="b",service="api",pod="p1"} ...
```

**Câu hỏi:** có nên viết:

```promql
sum without (replica) (
  rate(http_requests_total[5m])
)
```

để dedup không?

**Đáp án:** Không. Query chỉ cộng cả hai replica rồi bỏ nhãn, traffic có thể gần gấp đôi. Cần HA dedup của backend/query layer, source/canonical series selection hoặc cấu hình remote-write HA labels đúng thiết kế. Không dùng `avg` qua replica tùy tiện, vì traffic loss và missing samples sẽ khiến result bị undercount và che lỗi một replica.

### 43.1. Phân biệt Pod replicas và Prometheus replicas

Pod p1 và p2 phục vụ requests khác nhau → thường **sum**. Prometheus replica A/B cùng scrape Pod p1 → **cần dedup**. Cả hai có tên “replica” nhưng semantics khác; dùng nhãn tách biệt `pod` và `prometheus_replica` cho dễ phân tích.

## 44. Bài thực hành F — classic histogram giữ nhãn `le`

Hai Pods có latency histogram buckets với cùng boundaries.

**Mục tiêu:** tính p95 cấp service, không lấy trung bình p95 cấp Pod.

```promql
histogram_quantile(
  0.95,
  sum by (cluster, namespace, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

### 44.1. Thử một thay đổi sai

```promql
histogram_quantile(
  0.95,
  sum by (cluster, namespace, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

**Đáp án:** Classic histogram mất `le` nên không còn bucket boundaries cần thiết. Không thể diễn giải output thành p95 đúng. Test thêm missing `+Inf`, unit ms/s không nhất quán và Pod gửi bucket schemes khác nhau.

### 44.2. Native histogram

Với native histogram, sử dụng histogram sample metric (không phải classic `_bucket`) và `sum by(cluster,namespace,service)(rate(native_histogram[5m]))` trước `histogram_quantile`, tùy schema/Prometheus version hỗ trợ. **Không thêm `le` giả**.

## 45. Runbook A — `many-to-many` hoặc `duplicate series for match group`

**Triệu chứng:** PromQL trả lỗi execution như `found duplicate series for the match group`, `many-to-many matching not allowed` hoặc `multiple matches for labels: grouping labels must ensure unique matches`.

### 45.1. Quy trình điều tra

1. Lưu **query nguyên bản**, evaluation timestamp, Prometheus version, datasource và error message đã redacted.
2. Chạy **LHS riêng** và **RHS riêng** tại cùng timestamp; không vội thay `on(...)`.
3. Xác định chính xác matching labels, ví dụ `cluster,namespace,service`.
4. Đếm cardinality **theo keys trên mỗi bên**:

```promql
count by (cluster, namespace, service) (
  service_info
) > 1
```

```promql
count by (cluster, namespace, service) (
  sum by (cluster, namespace, service, pod) (
    rate(http_requests_total[5m])
  )
)
```

5. Xem duplicates do `pod`, `instance`, `replica`, `job` hay metadata `team` khác nhau.
6. Quyết định **one-side canonical** theo data model. Nếu metadata service-level, phải chỉ một series/key; nếu metadata pod-level, thêm `pod` vào matching key.
7. Nếu cần aggregate metadata bằng `max by` hoặc `group`, phải chứng minh các series được gộp **thật sự đồng nhất về giá trị/ý nghĩa**, không tạo join sai.
8. Kiểm kết quả sau sửa: không có duplicate labels, đúng số series, đúng values và team mapping.
9. Thêm regression test và kiểm dynamic cardinality khi autoscale/deploy.

### 45.2. Vì sao sửa `group_left` bằng `group_right` có thể sai?

`group_right` chỉ đổi bên nào được phép có nhiều series. Nếu LHS/RHS đều có nhiều series cùng key, lỗi vẫn tồn tại. Nếu bạn đảo tử/mẫu để làm query chạy, ratio cũng đổi nghĩa. Hãy giữ business formula trước rồi sửa **granularity hoặc uniqueness**.

### 45.3. Không lạm dụng `topk(1, ...)` để chọn metadata

`topk(1, service_info)` chỉ chọn một series có giá trị lớn, không bảo đảm chọn **owner chính xác** khi giá trị đều 1; kết quả có thể thay đổi theo series. Sửa metadata source hoặc quy tắc ownership thay vì chọn tùy ý.

### 45.4. Điều kiện đóng incident

Matching-key uniqueness được kiểm ở đúng scope; query không lỗi; ratio/labels đúng ở PromQL và recording rules; alerts route đúng owner; có monitoring hoặc test chống duplicate data tái phát.

## 46. Runbook B — query không trả kết quả dù hai vế có series

**Triệu chứng:** `status=success, data.result=[]`, Grafana báo “No data”.

### 46.1. Phân loại

| Câu hỏi | Dấu hiệu | Hướng xử lý |
|---|---|---|
| LHS có series tại T? | LHS empty | Source/scrape/selector/time range |
| RHS có series tại T? | RHS empty | Missing denominator/metadata/retention |
| Cả hai có nhưng labels khác? | Matching keys không bằng | Chuẩn hóa labels hoặc aggregate đúng scope |
| Có stale marker? | Instant empty nhưng historical range có sample | Data freshness/target lifecycle |
| Có float/native histogram incompatible? | Response warnings/infos | Đúng sample type/operator |
| Query đã lọc sai? | Matcher `status="500"` không có | Kiểm naming/schema/status semantics |

### 46.2. Trình tự truy vấn

```promql
# 1. LHS riêng
sum by (cluster, namespace, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
```

```promql
# 2. RHS riêng
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

```promql
# 3. Keys có ở mẫu nhưng không ở tử
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
unless on (cluster, namespace, service)
sum by (cluster, namespace, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
```

Truy vấn `unless` này tìm services có denominator rate nhưng thiếu numerator match. Nó **không chứng minh numerator=0**; cần kiểm instrumentation contract, nhất là các counters chỉ xuất khi lần đầu tăng.

### 46.3. Không sửa bằng `or vector(0)` toàn cục

Một global zero có thể thêm một series không có nhãn khi không có match, khiến panel “hết No data” nhưng alert hoàn toàn sai. Fallback phải gắn vào **denominator-derived keys** và chỉ khi zero semantics đúng.

### 46.4. Điều kiện đóng incident

Hai phía có dữ liệu đúng source/time/labels; sau aggregation, có matching pairs như kỳ vọng; output không còn mất service/cluster; absence được giám sát riêng; kết quả bằng với phép tính kiểm độc lập.

## 47. Runbook C — query có kết quả nhưng mất nhãn hoặc route sai team

**Triệu chứng:** bảng chỉ có `service`, không có `namespace` hoặc `team`; alert đến một receiver không đúng ownership.

### 47.1. Truy vết nhãn ngược upstream

1. Lấy output labelset từ `/api/v1/query`, không chỉ Grafana legend.
2. Xem recording rule cuối đã `sum by` những nhãn nào.
3. Xem các recording rules trung gian: nhãn mất ở bước nào là không thể khôi phục tự động.
4. Kiểm `on/ignoring` và group modifier: có cố ý bỏ matching labels? Có kỳ vọng RHS `team` từ one-side?
5. Kiểm metadata `service_info` có label `team` không và unique theo đúng keys?
6. Kiểm relabeling/OTel resource promotion: namespace/service có được ingest từ đầu?
7. Kiểm Grafana transformations/legend overrides có ẩn fields dù Prometheus output đúng?
8. Kiểm Alertmanager route labels: `severity/team/namespace` có còn ở firing alert không?

### 47.2. Cảnh giác template annotations

```yaml
annotations:
  summary: "Checkout error ratio cao ở {{ $labels.namespace }}"
```

Nếu rule expression đã bỏ nhãn `namespace`, template có thể render rỗng/giá trị không mong muốn. Cách sửa là giữ `namespace` đúng từ query hoặc gắn owner metadata bằng join unique, **không hardcode namespace trong annotation** khi một rule phục vụ nhiều namespaces.

### 47.3. Đóng sự cố

Đối chiếu exact output labels của recording và firing alert với contract `environment,cluster,namespace,service,team`; Grafana hiển thị đúng; owner on-call nhận test notification trong staging.

## 48. Runbook D — tỷ lệ cao/thấp sai dù query chạy thành công

**Triệu chứng:** dashboard báo 30% lỗi nhưng access logs/request counts chỉ 14%; hoặc production SLO bị thay đổi theo staging traffic.

### 48.1. Bốn phép kiểm bắt buộc

1. **Population:** tử số có phải subset của mẫu số và đo cùng event loại/cửa sổ không?
2. **Weights:** có đang `avg` các tỷ lệ Pod/time bins thay vì tổng events không?
3. **Scope labels:** có bỏ `environment,cluster,namespace,tenant` trong grouping không?
4. **Counter semantics:** `rate`/`increase` có được tính trên từng series trước `sum` không?

### 48.2. Dấu hiệu lỗi tương ứng

| Triệu chứng | Lỗi thường gặp | Sửa |
|---|---|---|
| Ratio gần mean Pod ratios | `avg(pod ratio)` | Ratio of sums |
| Ratio pha loãng bởi staging | `sum by(service)` | Giữ environment/cluster/namespace |
| Rate spike lúc Pod restart | `rate(sum(counter))` | `sum(rate(counter))` |
| 5xx ratio quá cao | 5xx/2xx denominator | Chia 5xx/all requests |
| Ratio NaN | Denominator=0 | Định nghĩa NoTraffic/undefined |
| Ratio empty | Missing 5xx or unmatched labels | Kiểm series/matching/zero-fill policy |
| Ratio gần gấp đôi | HA duplicate ingestion | Backend dedup, không `sum without(replica)` |
| Ratio theo route sai | Tử/mẫu khác `route` granularity | Group cả hai cùng keys |
| p95 quá thấp/cao | Avg Pod p95 hoặc thiếu `le` | Aggregate histogram distributions |

### 48.3. Cross-check độc lập

Chọn một khoảng cố định và một service duy nhất. So request-count totals từ access logs/synthetic traffic với Counter increases có xem xét resets/extrapolation. Phải so cùng timestamp/timezone, filters, retries và cả missing-data coverage. Một query chạy được và `up=1` không đủ để chứng minh tỷ lệ đúng.

### 48.4. Điều kiện đóng incident

Tỷ lệ được xác minh trên một dataset nhỏ có thể tính tay, kết quả PromQL khớp trong tolerance hợp lệ, nhãn scope còn đủ, Counter resets/No Data không gây sai lệch, có regression tests.

## 49. Runbook E — Counter rate, histogram p95 hoặc HA bị nhân đôi

**Triệu chứng:** CPU/query load tăng, `rate` có spike bất thường sau restart, histogram p95 bỗng lệch, hoặc backend báo traffic gấp hai lần local Prometheus.

### 49.1. Nếu Counter rate sai

1. Kiểm input series và raw values theo `pod,instance,status`.
2. Xác định Counter reset bằng `resets(metric[30m])` theo từng series.
3. Xem expression có `rate(sum(counter))` hoặc `increase(sum(counter))` không.
4. Kiểm sample gap, stale markers, Pod identity churn và OTLP temporality.
5. Sửa thành `sum by(keys)(rate(counter[5m]))`, so cùng window.
6. Đo throughput thực từ access logs/synthetic traffic có kiểm timestamp.

### 49.2. Nếu classic histogram p95 sai

1. Kiểm metric `_bucket` có cumulative `le` values và `+Inf` bucket đủ không.
2. Kiểm time unit từ instrumentation; seconds vs milliseconds lệch 1000×.
3. Áp `rate` từng bucket trước khi aggregate.
4. `sum by(keys,le)`, không làm mất `le`.
5. Dùng `histogram_quantile` **sau khi** có histogram đã gộp.
6. Kiểm thiếu bucket/non-monotonic buckets và API warnings/infos.
7. Không tổng hợp p95 từ Summary/client-side quantiles bằng `avg`.

### 49.3. Nếu global backend double count

1. Query raw series với labels `replica,job,instance,pod` ở local và global.
2. Xác minh cùng exporter có được hai Prometheus HA replicas scrape không.
3. Kiểm backend có dedup trên label `replica` theo cluster/group đúng không.
4. Không dùng `sum without(replica)` làm dedup.
5. Kiểm remote-write external labels và policy tenant, nhất là khi hai pipelines cùng gửi logical metric.
6. Sau sửa, so tổng requests trong cửa sổ cố định, không chỉ một instant Gauge.

### 49.4. Kết thúc và ghi nhận

Chụp snapshot kết quả truy vấn có **source version, timestamp, exact labels, sample type, warnings và datasource ID**. Không gửi raw tokens/cookie vào ticket. Ghi rõ là lỗi instrumentation, ingestion, query aggregation hay dashboard formatting để ngăn tái phát ở sai tầng.

## 50. Kiểm thử và canary: sửa query nhưng giữ đúng semantics

Một thay đổi PromQL có thể được syntax check chấp nhận, nhưng sai về business. Pipeline đề xuất:

```text
Source metric contract
  ↓
promtool check rules
  ↓
promtool test rules với data có thể tính tay
  ↓
Nhận xét labelsets và cardinality
  ↓
Canary trên một scope nhỏ
  ↓
So với request counts/histogram nguồn
  ↓
Đánh giá alerts/dashboards
  ↓
Rollout + rollback plan
```

### 50.1. Những test cases bắt buộc

| Case | Expected |
|---|---|
| Một Pod | Ratio đúng theo tổng |
| Hai Pods volume 90/10 | 14%, **không** 30% |
| Hai environments cùng service | Tách 2 output series |
| Metadata unique | Join thành công, labels owner đúng |
| Metadata duplicate | Diagnostic count >1; không chọn owner tùy ý |
| Metadata absent | Join không silently gán owner giả |
| Counter reset | `sum(rate(...))` không có spike vô lý |
| Series missing | Query No Data policy rõ |
| Numerator absent nhưng denominator có | Zero-fill chỉ khi contract cho phép |
| Denominator zero | Không gọi NaN là 0% |
| Classic histogram | Giữ `le`, gộp buckets rồi p95 |
| Native histogram | Dùng schema/sample-type đúng version |
| HA duplicate | Dedupe logic, không cộng gấp đôi |
| Alert labels | Giữ tenant/namespace/service/team cho routing |

### 50.2. Thử thay đổi trong cùng timestamp

Với mỗi biểu thức cũ/mới, dùng cùng time range `[start,end]`, step, label selectors và datasource. Lưu:

```text
Old query:
  value: 0.30
  labels: {service=checkout}

New query:
  value: 0.14
  labels: {cluster=prod,namespace=shop,service=checkout}

Fixture interpretation:
  14 failed requests / 100 total requests = 0.14
```

Đây là số giả định của ví dụ lab. Production cần readback từ sources thật, không lấy các con số ở đây làm baseline.

### 50.3. Không để false-positive alert vì đổi labels

Thay đổi `by(...)` có thể tạo labelset mới của recording series và làm series cũ stale; alert `for` có thể reset dù tỷ lệ không đổi. Khi rollout quan trọng, kiểm:

- Metrics mới và cũ có cùng semantics/time window không?
- Alert labels thay đổi có làm Alertmanager thấy instance alert mới không?
- Có cần giai đoạn dual-recording/shadow query tách tên để so parity không?
- Grafana panels/recording-rule consumers đã chuyển đồng bộ chưa?
- Sau rollback có series outputs bị stale và mất lịch sử không?

### 50.4. Tiêu chí rollback

Rollback nếu query mới gây execution errors, tăng cardinality/timeouts, mất `namespace/tenant`, tính SLO sai so dữ liệu thật, hoặc routing alert sai. Rollback phải được thực hiện cùng change review; đừng làm rơi các nguồn canonical chỉ vì muốn graph “ít đường” hơn.

## 51. Những ngộ nhận và anti-pattern

| Ngộ nhận | Giải thích đúng |
|---|---|
| “Thêm `on(service)` luôn hết lỗi.” | Có thể bỏ qua namespace/cluster quan trọng và gây duplicates |
| “`ignoring(status)` luôn là group_left.” | One-to-one vẫn cần uniqueness của keys |
| “`group_left` tự xóa duplicates RHS.” | RHS vẫn phải unique theo matching key |
| “`group_right` chỉ là cách viết khác của group_left.” | Hai phía many/one khác nhau; có thể đổi nhãn kết quả |
| “Lỗi many-to-many nghĩa Prometheus cần nhiều RAM hơn.” | Chủ yếu do matching cardinality/data contract |
| “Cứ `max` metadata là đúng owner.” | Có thể giấu xung đột/team mapping |
| “Vector divide trả 0 khi labels không khớp.” | Unmatched elements bị loại |
| “`bool` tạo 0 cho metric absent.” | Chỉ matched/existing vector elements nhận 0/1 |
| “`count(up == bool 0)` đếm targets down.” | Nó đếm cả up và down hiện diện |
| “`sum` không có `by` vẫn giữ namespace.” | Aggregation toàn cục bỏ nhãn nhóm |
| “`by(service)` là scope an toàn toàn doanh nghiệp.” | Service name có thể trùng cluster/tenant |
| “`without(instance)` luôn tương đương `by(service)`.” | Nhãn mới như route/status có thể được giữ khác nhau |
| “`label_replace` khôi phục mọi nhãn bị drop.” | Nó chỉ biến đổi nhãn từ dữ liệu còn có |
| “Metric name biến mất sau arithmetic là TSDB lỗi.” | `__name__` thường bị loại theo arithmetic semantics |
| “`avg(pod ratio)` là service error ratio.” | Request-weighted ratio phải là tổng errors/tổng requests |
| “`avg_over_time(ratio)` là tỷ lệ errors của cả tháng.” | Không weight theo event count |
| “Mẫu số dùng chỉ requests 2xx là đủ.” | Đó là 5xx/2xx, không phải 5xx/tất cả requests |
| “Dùng 30d range rồi `avg_over_time` sẽ tự chính xác.” | Cần kiểm cửa sổ, reset, trọng số, data coverage |
| “`rate(sum(counter))` xử lý mọi Pod restart.” | Resets độc lập có thể bị che hoặc gộp sai |
| “`sum without(replica)` là HA dedup.” | Nó cộng, có thể double count |
| “`or vector(0)` lúc nào cũng sửa No Data.” | Có thể che mất telemetry và mất labels |
| “Denominator=0 nghĩa ratio=0%.” | 0/0 undefined, không tự bằng 0 |
| “Missing numerator luôn bằng 0 errors.” | Có thể exporter/ingest/relabel lỗi |
| “Một Pod p95 rất cao phải kéo đều p95 service.” | Histogram quantile cần gộp distributions, không avg p95 |
| “Classic histogram không cần `le` sau sum.” | Cần `le` để xác định bucket boundaries |
| “Native histogram cũng cần `le`.” | Native hist sample đã chứa bucket distributions |
| “Một `up=1` chứng minh labels và ratio đúng.” | Scrape thành công không chứng minh query semantics |
| “Grafana legend thiếu nhãn nghĩa Prometheus mất nhãn.” | Có thể panel transform/alias đang ẩn nhãn |
| “`promtool check rules` chứng minh SLO formula đúng.” | Chỉ kiểm syntax/validation |
| “Rule health=ok chứng minh ratio business đúng.” | PromQL có thể chạy tốt nhưng thống kê sai |

## 52. Câu hỏi tự kiểm tra

1. **Mặc định vector-vector matching là gì?** One-to-one trên matching labelsets.
2. **Unmatched LHS khi chia vector/vector trở thành 0?** Không, bị loại.
3. **`on(service)` kiểm thêm cluster không?** Không.
4. **`ignoring(status)` bỏ gì khỏi matching key?** Nhãn status.
5. **`group_left` yêu cầu phía nào unique?** RHS, là one-side.
6. **`group_right` yêu cầu phía nào unique?** LHS, là one-side.
7. **`group_left(team)` lấy team từ đâu?** RHS/one-side.
8. **Nếu RHS có hai service_info cùng key, group_left giải quyết không?** Không.
9. **Query kiểm RHS duplicate?** `count by(keys)(RHS)>1`.
10. **Có thể `max by(...,team)` sửa hai team cùng service không?** Không, còn nhiều keys theo team.
11. **Khi nào join metadata theo Pod?** Khi owner/metadata thực sự là Pod-level.
12. **Nếu join chạy nhưng kết quả thiếu LHS services?** Kiểm RHS missing và keys, matching unmatched dropped.
13. **`on()` rỗng nghĩa gì?** Matching theo khóa không nhãn, dễ collision.
14. **`sum(metric)` giữ service label không?** Không.
15. **`sum by(cluster,namespace,service)` giữ gì?** Các nhãn được nêu (nếu có ở input).
16. **`sum without(pod)` có thể giữ status không?** Có.
17. **`__name__` thường ra sao sau phép chia vector?** Bị loại.
18. **`up==bool 0` có tạo series cho target absent?** Không.
19. **`count(up==bool 0)` có đếm mọi target hiện diện?** Có.
20. **`sum(up==bool 0)` có ý nghĩa gì?** Số targets hiện diện có up=0.
21. **Set `and` có nhân values không?** Không, giữ LHS members matching.
22. **Set `unless` giúp gì?** Tìm LHS không có RHS match.
23. **Error ratio 90 requests/9 errors và 10 requests/5 errors là bao nhiêu?** 14%.
24. **Trung bình hai Pod ratios là bao nhiêu?** 30%, không phải service ratio.
25. **Tỷ lệ dịch vụ nên weight theo gì?** Tổng requests/events.
26. **`avg_over_time` của ratio theo phút có là tỷ lệ tháng?** Không nhất thiết.
27. **`rate` nên đặt trước `sum` vì sao?** Để xử lý Counter resets từng series.
28. **Tại sao `rate(sum(counter))` sai?** Resets của các sources bị trộn/che.
29. **`resets` đếm Pod restarts chính xác không?** Không, đếm decreases quan sát được từng series.
30. **Mẫu số 5xx/2xx có là error ratio của mọi requests?** Không.
31. **Nếu denominator=0 và numerator=0?** NaN/undefined cho float matched data.
32. **Denominator absent trả gì trong vector matching?** No match/empty.
33. **Khi nào zero-fill numerator hợp lệ?** Có total data và source contract xác nhận no error series nghĩa 0 lỗi.
34. **`or vector(0)` có giữ scope service không?** Không đảm bảo.
35. **`rate` và `increase` có thể chia lẫn để tạo ratio không?** Không vì lệch đơn vị.
36. **Classic histogram p95 cần giữ nhãn nào?** `le`.
37. **p95 service có là trung bình p95 Pod không?** Không.
38. **Native histogram cần `le` không?** Không.
39. **`sum without(replica)` có dedup HA không?** Không.
40. **Đếm duplicate `count by(service)(metric)` có đủ kết luận không?** Chưa, còn status/method/pod labels.
41. **Một query HTTP 200 `result:[]` có phải lỗi parser không?** Không.
42. **Dữ liệu có trong hai phía nhưng query empty kiểm gì?** Matching labels/key/granularity.
43. **PromQL API có thể cung cấp thông tin gì ngoài result?** ErrorType, error, warnings, infos.
44. **Rule health=ok đủ chứng minh SLO đúng không?** Không.
45. **Nếu alert mất namespace, sửa đâu?** Aggregation/label mapping upstream.
46. **Khi Pod auto-scale, `on(service,pod)` có luôn đúng không?** Cần metadata pod identity và uniqueness thật.
47. **`group_left` luôn tăng cardinality?** Có thể giữ nhiều LHS series, không tự giảm như aggregate.
48. **Khi nào chọn `max(pod_ratio)`?** Diagnostics Pod tệ nhất, không thay weighted service ratio.
49. **Thay labels có thể làm alert `for` reset không?** Có, alert identity thay.
50. **Ba bằng chứng cuối cùng khi sửa lỗi?** Kết quả số đúng, labelsets đúng, quy tắc consumers/alerts đúng.

## 53. Checklist nghiệm thu production cho truy vấn và rule

| Hạng mục | Tiêu chí đạt |
|---|---|
| Business definition | Xác định ratio, rate hay histogram quantile cần tính |
| Numerator/denominator | Cùng request population và cùng window |
| Counter semantics | `rate`/`increase` áp từng Counter trước aggregate |
| Query inputs | LHS/RHS có samples tại cùng evaluation time |
| Matching cardinality | Biết one-to-one, many-to-one, one-to-many |
| Matching keys | Có tenant/environment/cluster/namespace/service khi cần |
| Unique one-side | `count by(keys)(one-side) <= 1` ở scope hợp lệ |
| Metadata enrichment | `service_info` có value và owner/team đúng contract |
| Duplicate sources | HA remote-write và exporters không double count |
| Missing matches | Có policy cho unmatched/absent, không tự coi zero |
| Comparison behavior | Biết `bool` và filter khác nhau |
| Set operators | `and/or/unless` dùng để set membership, không cộng/nhân |
| Aggregation keys | Nhãn service/namespace/tenant còn trong output |
| `by` vs `without` | Đã review tác động khi thêm labels mới |
| Metric name | Hiểu arithmetic có thể loại `__name__` |
| Alerts routing | Labels `severity/team/namespace/service` đúng sau recording rules |
| Per-Pod ratio | Không dùng average Pod ratio thay request-weighted SLO |
| Time weighting | Không dùng `avg_over_time` thay event-weighted ratio |
| Denominator>0 | Định nghĩa rõ undefined/NoTraffic |
| Numerator absent | Chỉ zero-fill khi có source contract chứng minh |
| No Data | Có expected inventory và data freshness alerts |
| Range selector | Cửa sổ dữ liệu đủ samples, đúng units |
| Histograms | Classic giữ `le`, native dùng histogram sample |
| Quantiles | Không avg/sum p95 của Pods/Summary |
| Histogram units | Seconds/milliseconds nhất quán |
| Relabeling | Không drop/migrate labels âm thầm |
| OTel translation | `service.name`/`job/instance` mapping đúng |
| Remote backend | Dedup và tenancy/query identity đúng |
| API diagnostics | `status, errorType, warnings, infos` đã xem |
| Rules API | Recording/alert rules loaded và expected groups |
| Rule health | Không có expression errors, nhưng còn semantic tests |
| CI | `promtool check rules` và `promtool test rules` |
| Test ratios | Có fixture traffic-weighted 90/10 ra 14% |
| Test duplicates | Có test/query đếm one-side duplicate keys |
| Test labels | Output giữ expected environment/namespace/service |
| Test Counter reset | Có samples reset độc lập mỗi Pod |
| Test no-data | Numerator absent và denominator zero được kiểm |
| Test histograms | Bucket aggregation và quantile sanity checks |
| Performance | Query cardinality, execution time trong budget |
| Grafana | Panel transforms không che labels/empty data |
| Canary | Đã so query cũ/mới trên cùng timestamp/datasource |
| Rollback | Có owner và phương án khôi phục recording/routing |
| Evidence | Query, timestamp, labels, version, expected/observed có lưu |

### 53.1. Mẫu biên bản điều tra

```text
INCIDENT: prometheus-vector-matching-and-aggregation
OWNER: Observability/Service Team
ENVIRONMENT: <prod / staging>
DATASOURCE: <Prometheus URL hoặc tenant, không bao gồm token>
PROMETHEUS VERSION: <đối chiếu binary>
EVALUATION TIME: <Unix timestamp/UTC>

SYMPTOM:
  Execution error / Empty vector / Lost labels / Wrong ratio / Histogram

INPUT CHECKS:
  LHS exists: PASS / FAIL / NOT_RUN
  RHS exists: PASS / FAIL / NOT_RUN
  Matching keys: <cluster,namespace,service,...>
  One-side uniqueness: PASS / FAIL / NOT_RUN
  Counter reset handling: PASS / FAIL / NOT_RUN
  Missing data policy: PASS / FAIL / NOT_RUN

RESULT:
  Expected sample value: <giá trị và units>
  Observed sample value: <giá trị và units>
  Expected output labels: <tập nhãn>
  Observed output labels: <tập nhãn>
  Query warnings/errors: <đã redacted>

CONSUMERS:
  Recording rule health: PASS / FAIL / NOT_RUN
  Alert labels/routing: PASS / FAIL / NOT_RUN
  Grafana labels/display: PASS / FAIL / NOT_RUN

REMEDIATION:
  Root cause: <matching / aggregation / ingestion / presentation>
  Change: <commit/version>
  Canary result: <PASS/FAIL>
  Rollback owner: <team>
  Blockers: <ghi cụ thể hoặc NONE>
```

**Không đánh dấu PASS chỉ vì query đã hết lỗi cú pháp.** Một phép `avg` sai có thể chạy hoàn toàn thành công; phải kiểm **giá trị tính tay, nhãn kết quả và nghĩa thống kê** trên dữ liệu cụ thể.

## 54. Tài liệu tham khảo chính thức

- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): one-to-one, `on`, `ignoring`, `group_left`, `group_right`, uniqueness, arithmetic/comparison, `bool`, `and/or/unless`, `sum by/without` và output labels.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `irate`, `resets`, `histogram_quantile`, native histograms và caveats khi aggregate Counters.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vector types, staleness, lookback, metric/label selectors.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `query_range`, `/api/v1/rules`, `errorType`, warnings/infos.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules`, `promql_expr_test`, fixtures, `fuzzy_compare`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): group evaluation, labels, rule output/recording naming.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert expressions, `for`, labels/annotations, pending/firing.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check rules` và `test rules`.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): metric units, suffixes, label conventions.
- [Prometheus — Recording rules best practices](https://prometheus.io/docs/practices/rules/): aggregate-over-Counters, request ratios, SLO semantics.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic histograms, cumulative buckets, Summary quantile limitations.
- [Prometheus — Native histogram specification](https://prometheus.io/docs/specs/native_histograms/): schema compatibility, counter resets, merge.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric name, labelset identity, time series.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): source/receiver pipelines, external labels và backlog.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape relabeling, external labels, rule_files, metric_relabeling.

**Ghi nhớ:** ba bước phân tích không được đánh đổi cho nhau. **(1) Vector matching:** xác định đúng matching keys, one-side uniqueness, `on/ignoring` và chiều `group_left/right`. **(2) Labels:** quyết định scope `environment/cluster/namespace/service` trước `sum by/without`, kiểm metadata `team` chỉ từ source đáng tin, không cho kết quả mất nhãn âm thầm. **(3) Aggregation/statistics:** xử lý Counter resets bằng `rate` trước `sum`, tính **tỷ lệ của tổng events**, không mặc định trung bình tỷ lệ Pod; với histogram, gộp phân phối trước quantile. Một query hợp lệ **chưa chắc thống kê đúng** và một query empty **chưa chắc thiếu dữ liệu nguồn**. Nghiệm thu bằng các phép tính tay trên fixture, kiểm nhãn từng giai đoạn, `promtool` và readback trên datasource thật; giữ runbook và rollback cho các recording/alerting rules ảnh hưởng SLO.
