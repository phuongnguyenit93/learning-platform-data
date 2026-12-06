# by và without quyết định tập nhãn của kết quả

Một dashboard Grafana hiển thị lưu lượng của dịch vụ <code>checkout</code> thành **sáu đường** — mỗi instance hoặc vùng một đường — trong khi người trực vận hành chỉ muốn **một đường cho mỗi service và môi trường**. Bạn dùng <code>sum()</code> trong PromQL và thấy số liệu đã được cộng, nhưng khi thay <code>by</code> bằng <code>without</code>, bảng kết quả bất ngờ có thêm các series. Tại sao cùng là “tổng hợp” nhưng **số lượng và tập nhãn của kết quả** lại khác?

Lý do là **aggregation không chỉ tính toán giá trị; nó còn quyết định danh tính của mỗi time series đầu ra**. Trong PromQL, <code>by (...)</code> và <code>without (...)</code> tạo ra các **nhóm dựa trên nhãn khác nhau**. Chọn sai sẽ làm lẫn staging với production, gộp các vùng cần theo dõi riêng, phá nhãn định tuyến cảnh báo hoặc tạo recording rule với hàng nghìn series ngoài dự kiến.

Trong chương **Phép tổng hợp** của module **OBSERVABILITY_METRICS_PROMETHEUS**, bài này hướng dẫn từ cách đọc một instant vector, hình thành nhóm theo labels, áp dụng <code>sum</code>/<code>avg</code>/<code>count</code>, đến các bài toán vận hành Counter, histogram, recording/alerting rules, Grafana, service discovery, TSDB và cardinality.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Đọc cú pháp aggregation và giải thích chính xác sự khác nhau giữa **giữ nhãn** bằng <code>by</code> và **loại nhãn** bằng <code>without</code>.
- Tự tính danh sách series kết quả từ bảng mẫu có nhiều <code>service</code>, <code>environment</code>, <code>region</code>, <code>instance</code>.
- Biết khi nào <code>sum by (service, environment)</code> và <code>sum without (instance)</code> cho cùng số liệu; khi nào chúng khác nhau hoàn toàn.
- Dự đoán nhãn <code>job</code>, <code>region</code>, <code>owner_team</code> còn hay mất sau aggregation, kể cả khi mọi giá trị của nhãn đó giống nhau.
- Tính <code>rate()</code> **trước** <code>sum()</code> đối với Counter; tổng hợp histogram đúng nhãn <code>le</code>.
- Tổng hợp numerator và denominator của một tỷ lệ theo **cùng nhãn**, tránh lấy trung bình sai trọng số.
- Viết recording rules, alerts và truy vấn Grafana mà không vô tình thay đổi phạm vi môi trường hay cardinality.

## 2. Một instant vector có thể chứa nhiều series

Giả sử Prometheus đã scrape metrics từ nhiều ứng dụng và bạn tính được tốc độ request/giây tại một thời điểm:

~~~promql
rate(http_requests_total{job="api",code="200"}[5m])
~~~

Kết quả minh họa gồm sáu series, tất cả đều có <code>job="api"</code> và <code>code="200"</code>:

| <code>service</code> | <code>environment</code> | <code>region</code> | <code>instance</code> | Tốc độ (req/s) |
|---|---|---|---|---:|
| checkout | prod | ap-southeast-1 | pod-a | 5 |
| checkout | prod | ap-southeast-1 | pod-b | 7 |
| checkout | prod | eu-west-1 | pod-c | 3 |
| checkout | staging | ap-southeast-1 | pod-s | 2 |
| payments | prod | ap-southeast-1 | pod-p1 | 9 |
| payments | prod | ap-southeast-1 | pod-p2 | 4 |

Để viết gọn, hãy gọi kết quả của phép <code>rate()</code> là **V**. Trên thực tế V là một **instant vector**: tại mỗi thời điểm đánh giá, mỗi phần tử mang **một giá trị** cùng **một tập nhãn**.

Một series đầy đủ có thể trông như:

~~~text
{job="api", code="200", service="checkout",
 environment="prod", region="ap-southeast-1", instance="pod-a"}  5
~~~

Trong Prometheus, danh tính một series dựa vào **tên metric và toàn bộ tập nhãn**. Hai instance khác nhau tạo hai series dù các nhãn <code>job</code>, <code>service</code> và <code>environment</code> giống hệt. Để cộng hai giá trị thành một, engine phải xác định **những nhãn nào được dùng để chia nhóm**.

### Một sơ đồ cho hai lựa chọn

~~~mermaid
flowchart TD
    A["6 series đầu vào<br/>job, code, service, environment,<br/>region, instance"] --> B{"Chọn tập nhãn<br/>dùng để nhóm"}
    B --> C["by(service, environment)<br/>CHỈ giữ 2 nhãn"]
    B --> D["without(instance)<br/>BỎ instance, GIỮ các nhãn khác"]
    C --> E["3 nhóm<br/>checkout/prod = 15<br/>checkout/staging = 2<br/>payments/prod = 13"]
    D --> F["4 nhóm<br/>checkout/prod/ap = 12<br/>checkout/prod/eu = 3<br/>checkout/staging/ap = 2<br/>payments/prod/ap = 13"]
~~~

Điểm khác biệt mấu chốt: <code>by</code> là **danh sách cho phép**; <code>without</code> là **danh sách loại bỏ**. Cả hai đều **đánh giá trên những nhãn thực sự có mặt** trong vector đầu vào.

## 3. Cú pháp PromQL chính thức của aggregation

PromQL cho phép viết modifier trước hoặc sau phần biểu thức:

~~~promql
# Cách 1: modifier trước.
sum by (service, environment) (
  rate(http_requests_total{job="api"}[5m])
)

# Cách 2: modifier sau, cùng ý nghĩa.
sum(
  rate(http_requests_total{job="api"}[5m])
) by (service, environment)

# Không dùng cả by và without trong cùng một aggregation.
sum without (instance) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Dạng tổng quát:

~~~text
<aggregation> [by|without (<danh_sách_nhãn>)] (<biểu_thức_instant_vector>)

hoặc

<aggregation> (<biểu_thức_instant_vector>) [by|without (<danh_sách_nhãn>)]
~~~

Một số aggregation operator phổ biến: <code>sum</code>, <code>avg</code>, <code>min</code>, <code>max</code>, <code>count</code>, <code>group</code>, <code>topk</code>, <code>bottomk</code>, <code>quantile</code>, <code>stddev</code>, <code>stdvar</code>, <code>count_values</code>.

<code>by</code>/<code>without</code> thuộc về **aggregation operator**, không thuộc về một metric selector. Sai:

~~~promql
# SAI CÚ PHÁP: by không phải modifier của range selector.
rate(http_requests_total by (service)[5m])
~~~

Đúng là đặt modifier ở phép tổng hợp:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

## 4. <code>by</code>: giữ đúng những nhãn liệt kê

Xét:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{job="api",code="200"}[5m])
)
~~~

Prometheus thực hiện logic:

1. Chạy <code>rate(...[5m])</code> để nhận sáu giá trị tại thời điểm đánh giá.
2. Với mỗi phần tử, lấy **giá trị của hai nhãn** <code>service</code> và <code>environment</code> làm khóa nhóm.
3. Đặt các series có cùng khóa nhóm vào cùng một nhóm.
4. Tính tổng các giá trị trong từng nhóm.
5. Trả về **một series cho mỗi nhóm**, chỉ giữ hai nhãn được nêu.

Kết quả:

| Tập nhãn đầu ra | Giá trị (req/s) | Cách tính |
|---|---:|---|
| <code>{service="checkout",environment="prod"}</code> | 15 | 5 + 7 + 3 |
| <code>{service="checkout",environment="staging"}</code> | 2 | 2 |
| <code>{service="payments",environment="prod"}</code> | 13 | 9 + 4 |

<code>region</code>, <code>instance</code>, <code>job</code>, <code>code</code> đều **không còn** trong kết quả, dù chúng hiện diện trên mọi phần tử đầu vào và thậm chí <code>job="api"</code>, <code>code="200"</code> đều có cùng giá trị.

### Vì sao một nhãn đồng nhất vẫn bị loại?

<code>by</code> **không có luật “tự giữ nhãn nếu mọi phần tử có cùng giá trị”**. Chỉ các nhãn được liệt kê mới được giữ. Ví dụ:

~~~promql
sum by (service) (
  rate(http_requests_total{job="api",environment="prod"}[5m])
)
~~~

Mặc dù bạn đã lọc <code>environment="prod"</code> ở selector, output **không giữ nhãn environment** vì modifier chỉ có <code>service</code>. Điều này rất quan trọng nếu biểu thức dùng làm alert hoặc recording rule: người nhận có thể không còn biết kết quả đến từ môi trường nào.

Muốn output giữ môi trường, viết:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{job="api",environment="prod"}[5m])
)
~~~

### <code>by</code> như một phép chiếu tập nhãn

Có thể hình dung phép toán như:

~~~text
labels đầu vào: {job, code, service, environment, region, instance}
by(service, environment)
labels đầu ra : {service, environment}
~~~

Giá trị được cộng theo **những nhóm có cùng tập nhãn giữ lại**. Nhãn đã loại không thể truy vấn lại từ kết quả bằng phép lọc ở bước sau.

## 5. <code>without</code>: xóa những nhãn liệt kê, giữ nhãn còn lại

Xét:

~~~promql
sum without (instance) (
  rate(http_requests_total{job="api",code="200"}[5m])
)
~~~

Ở đây Prometheus loại <code>instance</code> khỏi khóa nhóm và khỏi nhãn kết quả, còn giữ **mọi nhãn khác đang có**. Trong bộ dữ liệu mẫu, kết quả là:

| Tập nhãn đầu ra (rút gọn) | Giá trị (req/s) | Cách tính |
|---|---:|---|
| <code>{job="api",code="200",service="checkout",environment="prod",region="ap-southeast-1"}</code> | 12 | 5 + 7 |
| <code>{job="api",code="200",service="checkout",environment="prod",region="eu-west-1"}</code> | 3 | 3 |
| <code>{job="api",code="200",service="checkout",environment="staging",region="ap-southeast-1"}</code> | 2 | 2 |
| <code>{job="api",code="200",service="payments",environment="prod",region="ap-southeast-1"}</code> | 13 | 9 + 4 |

Lần này chỉ có hai pod cùng service, environment và **region** được cộng vào một nhóm; pod ở <code>eu-west-1</code> không nhập với nhóm <code>ap-southeast-1</code>. Vì vậy <code>without(instance)</code> trả **bốn** nhóm, còn <code>by(service, environment)</code> chỉ trả **ba** nhóm.

### Khi có nhiều nhãn đại diện cho instance

Một hệ thống Kubernetes có thể gắn:

~~~text
instance="10.0.2.5:8080"
pod="checkout-7cddc9-abc12"
container="app"
endpoint="metrics"
prometheus="central"
replica="a"
~~~

Nếu bạn chỉ viết <code>without(instance)</code>, các nhãn <code>pod</code>, <code>container</code>, <code>endpoint</code>, <code>replica</code> **vẫn còn**. Khi <code>pod</code> khác nhau, các series **không thể gộp lại** chỉ vì đã bỏ <code>instance</code>.

Ví dụ muốn loại cả <code>instance</code> và <code>pod</code>:

~~~promql
sum without (instance, pod) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Nhưng những nhãn còn lại vẫn phải được kiểm tra. Không có phép toán nào “tự hiểu” bạn muốn nhóm theo service nếu còn nhãn khác phân biệt các instances.

## 6. <code>by</code> và <code>without</code> khi nào tương đương?

Hai biểu thức:

~~~promql
sum by (service, environment, region, job, code) (
  rate(http_requests_total{job="api",code="200"}[5m])
)
~~~

và:

~~~promql
sum without (instance) (
  rate(http_requests_total{job="api",code="200"}[5m])
)
~~~

cho cùng nhãn/nhóm **trong bộ dữ liệu mẫu đã nêu**, vì mỗi đầu vào chỉ có các nhãn:

~~~text
{job, code, service, environment, region, instance}
~~~

Loại <code>instance</code> nghĩa là giữ đúng <code>{job,code,service,environment,region}</code>. Nhưng nếu ngày mai instrumentation hoặc discovery thêm nhãn <code>pod</code>, hai biểu thức **không còn tương đương**:

- <code>by(service, environment, region, job, code)</code> **bỏ nhãn pod mới**.
- <code>without(instance)</code> **giữ nhãn pod mới**, có thể tách thêm nhiều nhóm.

Đó là sự khác nhau giữa:

| Thuộc tính | <code>by (...)</code> | <code>without (...)</code> |
|---|---|---|
| Chính sách nhãn | **Allowlist** những nhãn cần giữ | **Denylist** những nhãn cần bỏ |
| Thêm một nhãn mới vào input | Output không đổi tập nhãn nếu nhãn mới không được liệt kê | Nhãn mới tự động được giữ, trừ khi thêm vào danh sách bỏ |
| Dùng cho dashboard hợp đồng nhãn ổn định | Thường dễ dự đoán | Cần kiểm tra nhãn phát sinh |
| Dùng cho recording rule giữ metadata chưa biết trước | Có thể mất metadata không nêu | Thường giữ được nhiều nhãn hữu ích |
| Nguy cơ | Gộp quá rộng, làm mất nhãn cần thiết | Không gộp đủ, làm tăng series đầu ra |

Không có lựa chọn nào **luôn tốt hơn**. Chọn theo hợp đồng nhãn và mục đích vận hành, không dựa trên quy tắc “PromQL nào ngắn hơn”.

## 7. <code>by ()</code>, <code>without ()</code> và không có modifier

Ba biểu thức dễ nhầm:

~~~promql
sum(rate(http_requests_total{job="api"}[5m]))

sum by () (rate(http_requests_total{job="api"}[5m]))

sum without () (rate(http_requests_total{job="api"}[5m]))
~~~

Chúng có ngữ nghĩa:

| Biểu thức | Khóa nhóm | Kết quả |
|---|---|---|
| <code>sum(v)</code> | Không giữ nhãn nào | Một tổng chung cho các phần tử đầu vào khi có dữ liệu |
| <code>sum by () (v)</code> | Danh sách giữ **rỗng** | Cũng tổng hợp thành một nhóm không có nhãn |
| <code>sum without () (v)</code> | Danh sách loại **rỗng** | Giữ mọi nhãn đầu vào ngoại trừ tên metric, thường không gộp những series khác nhãn |

**Cẩn trọng:** <code>without ()</code> **không có nghĩa “bỏ hết nhãn”**; nó có nghĩa “không bỏ nhãn thông thường nào”. Nếu đầu vào có 100 instance với nhãn instance khác nhau, <code>sum without () (...)</code> thường vẫn trả 100 nhóm.

Khi <code>sum()</code> trên một vector rỗng, Prometheus có thể trả **không có series** chứ không phải một series giá trị 0. Không xây alert dựa trên giả định mọi phép sum rỗng sẽ trả số 0.

## 8. Tên metric sau aggregation và nhãn bị thiếu

### 8.1. Tên metric <code>__name__</code>

Theo ngữ nghĩa aggregation hiện hành, với các phép tổng hợp thông thường như <code>sum</code>, <code>avg</code>, <code>count</code>, cả <code>by</code> lẫn <code>without</code> đều **loại tên metric khỏi tập nhãn kết quả**. Ví dụ:

~~~promql
sum by (service) (process_resident_memory_bytes)
~~~

Kết quả có thể được biểu diễn:

~~~text
{service="checkout"}  1048576000
{service="payments"}   524288000
~~~

Không còn tên <code>process_resident_memory_bytes</code> trên các phần tử kết quả tức thời. Với recording rule, bạn **chủ động gán tên mới** bằng trường <code>record</code>.

**Ngoại lệ cần biết:** <code>topk</code>/<code>bottomk</code> có hành vi giữ lại phần tử và nhãn gốc của những phần tử được chọn; đừng áp máy móc quy tắc “mọi aggregation đều giảm nhãn” cho chúng. Phần sau trình bày riêng.

### 8.2. Nhãn được nêu nhưng không có trên một số series

Giả sử service A có nhãn <code>region</code> còn service B không có vì exporter/discovery chưa chuẩn hóa:

~~~text
{service="checkout",region="ap-southeast-1",instance="a"} 5
{service="checkout",region="ap-southeast-1",instance="b"} 7
{service="payments",instance="p1"}                       9
~~~

Query:

~~~promql
sum by (service, region) (up)
~~~

chỉ là **ví dụ cú pháp nhóm**; muốn chạy trên bảng giá trị trên, phải thay <code>up</code> bằng metric có những label/value tương ứng. Điều quan trọng: Prometheus **không tự gán <code>region="unknown"</code>** khi nhãn nguồn vắng mặt. Output của nhóm thiếu region không có thông tin vùng có nghĩa.

Để phát hiện metadata thiếu, có thể quan sát target labels/discovery, xây quy tắc kiểm tra metadata ở nguồn hoặc đưa nhãn có kiểm soát vào scrape/relabeling. Không tự chèn <code>region="prod"</code> hay giá trị đoán chỉ để làm panel đầy đủ.

### 8.3. Nhãn bị mất không tự phục hồi

~~~promql
# Sau bước này chỉ còn nhãn service.
sum by (service) (rate(http_requests_total[5m]))
~~~

Bạn **không thể** tiếp tục <code>sum by (service, region)</code> trên kết quả ấy và mong Prometheus tái tạo các vùng đã gộp. Dữ liệu từng vùng đã bị tổng hợp mất ở bước trước.

Khi viết chuỗi phép tổng hợp, phải xác định tất cả các chiều cần giữ **ngay từ đầu**, hoặc tính lại từ vector có nhãn chi tiết.

## 9. Aggregation với Counter: <code>rate()</code> trước, <code>sum()</code> sau

Một sai lầm gây spike trên dashboard:

~~~promql
# SAI CÚ PHÁP theo cách dùng range selector thông thường:
rate(sum by (service) (http_requests_total)[5m])
~~~

<code>[5m]</code> của range selector không được gắn trực tiếp vào output của <code>sum()</code>. Có thể dùng subquery để biến một instant expression thành range vector, nhưng với **Counter**, tính <code>rate()</code> trên Counter đã cộng vẫn có thể sai reset semantics.

Đúng:

~~~promql
# Tốc độ req/s theo service và environment.
sum by (service, environment) (
  rate(http_requests_total{job="api"}[5m])
)

# Tương tự nhưng giữ tất cả chiều khác, chỉ bỏ instance/pod:
sum without (instance, pod) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

### Vì sao thứ tự tính quan trọng?

Giả sử Counter của pod A tăng từ 900 lên 950, pod B restart và Counter giảm từ 600 về 10. Nếu trước hết cộng hai raw counters thành một series, phép cộng sẽ giảm mạnh, trong khi đó là **reset của pod B**, không phải một sự kiện âm trên service. Tính <code>rate()</code> (hoặc <code>increase()</code>) riêng trên mỗi Counter giúp Prometheus nhận diện reset từng instance, sau đó mới cộng tốc độ.

<code>sum by(service)(rate(...))</code> có đơn vị **request/giây**, còn <code>sum by(service)(increase(...[5m]))</code> có đơn vị **request tăng trong 5 phút**. Hai loại kết quả không nên dùng cùng ngưỡng trong alert.

### Đừng gộp khác semantics

~~~promql
sum by (service, environment) (
  rate(http_requests_total{
    job="api",code=~"2.."
  }[5m])
)
~~~

Ở đây chỉ tổng các HTTP status 2xx. Nếu bỏ selector <code>code=~"2.."</code>, kết quả có thể bao gồm cả 4xx/5xx. Nếu dùng <code>by(service,environment)</code>, nhãn <code>code</code> bị loại khỏi output, nhưng điều đó **không đồng nghĩa tự lọc chỉ 2xx**. Lọc **trước** aggregation, còn nhóm nhãn **sau** khi chọn series.

## 10. Các aggregation operator khác cũng bị chi phối bởi tập nhãn

Cho input <code>up{job="api"}</code>, mỗi target có giá trị 1 nếu lần scrape gần nhất thành công, 0 nếu thất bại:

~~~promql
# Mỗi service có bao nhiêu target còn up=1 tại mốc đánh giá?
sum by (service, environment) (
  up{job="api"}
)

# Mỗi service có bao nhiêu series up đang được quan sát,
# bao gồm cả series có giá trị up=0?
count by (service, environment) (
  up{job="api"}
)

# Số targets bị DOWN theo service, nhờ lọc up==0.
count by (service, environment) (
  up{job="api"} == 0
)

# Trạng thái health xấu nhất: 0 nếu có ít nhất một target down.
min by (service, environment) (
  up{job="api"}
)

# Tỷ lệ targets thành công ở lần scrape gần nhất:
# (không phản ánh uptime nghiệp vụ, chưa xử lý target vắng mặt).
avg by (service, environment) (
  up{job="api"}
)
~~~

So sánh:

| Operator | Giá trị kết quả | Khi nào dùng |
|---|---|---|
| <code>sum</code> | Tổng các phần tử cùng nhóm | Lưu lượng, dung lượng, tổng số target UP |
| <code>count</code> | **Số phần tử** trong nhóm, không phải tổng các giá trị | Đếm series/target hiện diện |
| <code>avg</code> | Trung bình cộng các phần tử trong nhóm | Giá trị trung bình per-instance khi có cùng ý nghĩa |
| <code>min</code>/<code>max</code> | Giá trị thấp/cao nhất trong nhóm | Mức xấu nhất, cao nhất, giới hạn |
| <code>group</code> | 1 nếu nhóm có ít nhất một phần tử | Kiểm tra tồn tại nhóm theo labels |
| <code>stddev</code>/<code>stdvar</code> | Độ phân tán giá trị theo nhóm | Phân tích mất cân bằng trên các instance |
| <code>quantile</code> | Phân vị **giữa các phần tử hiện tại của vector** | Phân tích phân bố giá trị giữa instances, không phải p95 requests |

### <code>count(up)</code> không phải <code>sum(up)</code>

Nếu một service có ba targets với <code>up</code> lần lượt là 1, 1, 0:

~~~text
count by(service)(up) = 3
sum by(service)(up)   = 2
avg by(service)(up)   = 2 / 3
~~~

Đây là phép toán **theo một timestamp**, không phải tỷ lệ scrape thành công trong 24 giờ. Muốn xem lịch sử phải dùng range query/over-time functions với thiết kế phù hợp.

**Lưu ý missing target:** nếu một replica biến mất khỏi discovery và không còn series <code>up</code>, <code>count(up)</code> có thể giảm, còn <code>avg(up)</code> có thể tăng thành 1; không được kết luận hệ thống hoàn toàn khỏe nếu chưa so với expected replica inventory.

## 11. <code>topk</code>, <code>bottomk</code> và <code>count_values</code> là những trường hợp đặc biệt

### <code>topk</code> không gộp số liệu theo kiểu <code>sum</code>

~~~promql
# Ba instance có bộ nhớ cao nhất trên toàn môi trường đã chọn.
topk(3, process_resident_memory_bytes{environment="prod"})

# Ba instance cao nhất TRONG MỖI service.
topk by (service) (
  3,
  process_resident_memory_bytes{environment="prod"}
)
~~~

Đối với <code>topk</code>, <code>by(service)</code> chia input thành các nhóm service **để chọn top 3 bên trong từng nhóm**, nhưng các phần tử được chọn vẫn giữ **các nhãn gốc**, ví dụ <code>instance</code> và <code>region</code>. Điều này khác <code>sum by(service)</code>, vốn trả một tổng mỗi service và loại các nhãn không được nêu.

Không coi <code>topk by(service)(3, v)</code> là “một series/service”; nếu mỗi service có đủ ba instance, có thể nhận **ba series/service**.

Trong một **range query**, thành viên top 3 có thể thay đổi theo từng thời điểm đánh giá; không mặc định Graph chỉ còn đúng ba đường trong toàn khoảng. <code>topk</code> chọn mỗi bước riêng, các đường xuất hiện/biến mất theo thứ hạng.

### <code>count_values</code> đếm theo **giá trị sample**

~~~promql
# Đếm các series up có giá trị 0 hoặc 1, theo service.
count_values by (service) ("scrape_value", up{job="api"})
~~~

Kết quả có thể chứa:

~~~text
{service="checkout",scrape_value="1"} 2
{service="checkout",scrape_value="0"} 1
~~~

<code>scrape_value</code> là một **nhãn mới** được tạo từ **giá trị sample** (0 hoặc 1), không phải từ tên label hiện có. Nếu muốn đếm số instance theo nhãn <code>version</code> đã xuất sẵn trên series, dùng:

~~~promql
count by (service, version) (up{job="api"})
~~~

Không dùng <code>count_values("version", up)</code> để đếm label <code>version</code>; nó sẽ lấy giá trị <code>up</code> để điền vào nhãn mới tên <code>version</code>, không phải đọc giá trị version của target.

## 12. Histogram: giữ <code>le</code> với classic buckets

Classic histogram về latency có các series:

~~~text
http_request_duration_seconds_bucket{service="api",instance="a",le="0.1"}
http_request_duration_seconds_bucket{service="api",instance="a",le="0.5"}
http_request_duration_seconds_bucket{service="api",instance="a",le="+Inf"}
...
~~~

Để tính p95 của **toàn service** trên classic histogram, thường dùng:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment, le) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

Vai trò của nhãn:

- <code>instance</code> bị bỏ nên các bucket cùng ranh giới được cộng trên các pod.
- <code>service</code>, <code>environment</code> được giữ để trả phân vị riêng từng nhóm.
- <code>le</code> (**less than or equal**) **phải được giữ** qua aggregation để hàm <code>histogram_quantile</code> nhận đủ cấu trúc classic histogram.

Một lỗi nghiêm trọng:

~~~promql
# SAI NGỮ NGHĨA cho classic histogram:
# đã bỏ nhãn le, histogram_quantile không còn các bucket boundaries.
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

<code>by(service)</code> trong ví dụ sai loại luôn <code>le</code>; các bucket khác ranh giới bị cộng chung, kết quả không còn thông tin cấu trúc bucket để ước lượng p95.

Có thể viết bằng <code>without</code> khi bạn biết chính xác các nhãn muốn bỏ:

~~~promql
histogram_quantile(
  0.95,
  sum without (instance, pod) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

Nhưng nếu output còn <code>job</code>, <code>region</code>, <code>method</code>, <code>code</code> hoặc nhãn khác, bạn vẫn đang tính **các phân vị theo những chiều ấy**, chứ không tự tạo một p95 chung cho toàn service. Do đó <code>by(service,environment,le)</code> thường dễ kiểm soát phạm vi hơn khi xây dashboard ở mức service.

### Native histogram: không cần <code>le</code>

Nếu metric là **native histogram**, các buckets được lưu trong sample histogram, không phải series float phân biệt bởi nhãn <code>le</code>. Khi đó biểu thức phổ biến là:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment) (
    rate(http_request_duration_seconds{
      environment="prod"
    }[5m])
  )
)
~~~

**Đừng áp query native histogram lên một metric chỉ xuất classic histogram và ngược lại.** Cần kiểm tra dữ liệu thực tế, phiên bản, warnings/annotations và ngữ nghĩa histogram mà client library xuất.

### Trung bình latency: tổng sum/count trước khi chia

~~~promql
sum by (service, environment) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service, environment) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Đây là **trung bình có trọng số theo số observations**. Không lấy <code>avg()</code> của các latency trung bình từng pod rồi giả định đó là latency trung bình toàn service nếu lưu lượng mỗi pod khác nhau.

## 13. Ratio và binary vector matching: phải nhóm cùng chiều

Ví dụ tính tỷ lệ HTTP 5xx theo từng service/environment:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{
    code=~"5..", environment="prod"
  }[5m])
)
/
sum by (service, environment) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Hai vế dùng **chung tập nhãn đầu ra** <code>{service,environment}</code>, vì vậy phép chia vector có thể ghép phần tử có cùng khóa nhãn. Giá trị trả tỷ lệ <code>0..1</code> khi mẫu số dương và các metric có dữ liệu đầy đủ.

Không đúng ý định:

~~~promql
# Hai phía khác tập nhãn: tử có region, mẫu không có region.
sum by (service, environment, region) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service, environment) (
  rate(http_requests_total[5m])
)
~~~

Với binary vector matching mặc định, những phần tử có tập nhãn khác nhau **không tự ghép**. Kết quả có thể rỗng hoặc thiếu những nhóm mong đợi, chứ không phải Prometheus tự “broadcast” mẫu số service xuống từng region.

### <code>on</code>/<code>ignoring</code> không thay cho <code>by</code>/<code>without</code>

Phân biệt:

| Cú pháp | Giai đoạn | Vai trò |
|---|---|---|
| <code>sum by (service)</code> | Aggregation | **Gộp nhiều phần tử** và quyết định labels output |
| <code>sum without (instance)</code> | Aggregation | Gộp phần tử sau khi bỏ instance khỏi khóa nhóm |
| <code>on (service)</code> | Binary vector matching | Chọn labels dùng để **ghép hai vectors** trong phép toán nhị phân |
| <code>ignoring (instance)</code> | Binary vector matching | Bỏ một số nhãn khi **ghép** hai vectors |
| <code>group_left/group_right</code> | Binary vector matching | Cho phép một-một-nhiều hoặc nhiều-một trong trường hợp phù hợp |

Các modifier <code>on</code>, <code>ignoring</code>, <code>group_left</code> không tự tính tổng. Ghép vector còn phải thỏa cardinality hợp lệ; nếu kết quả match nhiều-nhiều không xác định, Prometheus có thể trả lỗi. Khi bài toán chỉ cần tính tỷ lệ theo service, cách dễ kiểm tra nhất thường là **aggregate cả numerator và denominator về đúng cùng tập nhãn trước khi chia**.

### Mẫu số bằng 0 hoặc series vắng mặt

Nếu service chưa có traffic, sample của tỷ lệ có thể không xác định hoặc rỗng. Không kết luận “tỷ lệ lỗi 0%” khi không có quan sát. Đặt ngưỡng lưu lượng tối thiểu nếu alert yêu cầu tính chất thống kê, và giám sát scrape availability/missing series riêng.

## 14. Multi-level aggregation: nhãn đã bỏ không thể phục hồi

Giả sử bạn muốn vừa xem tổng throughput theo region, vừa xem tổng theo service:

~~~promql
# Theo từng service/environment/region.
sum by (service, environment, region) (
  rate(http_requests_total[5m])
)

# Theo service/environment, đã cộng qua mọi region.
sum by (service, environment) (
  rate(http_requests_total[5m])
)
~~~

Cả hai tính từ nguồn chi tiết. Nếu đã tổng hợp thành:

~~~promql
sum by (service, environment) (
  rate(http_requests_total[5m])
)
~~~

thì dùng tiếp:

~~~promql
sum by (service, environment, region) (
  sum by (service, environment) (
    rate(http_requests_total[5m])
  )
)
~~~

**không khôi phục được nhãn region**. Chúng đã bị loại ở tầng trong; phép tổng hợp ngoài không biết đóng góp từng vùng.

Một chiều thường **nên bị loại** ở mức service overview là <code>instance</code>/<code>pod</code>; nhưng <code>region</code>, <code>environment</code> hay <code>owner_team</code> có thể cần cho dashboard, phân loại sự cố và tuyến cảnh báo.

### Đừng cộng các tỷ lệ phần trăm rồi chia theo số nhóm

Ví dụ:

~~~text
Pod A: 90 thành công / 100 attempts = 90%
Pod B: 1 thành công /  1 attempt  = 100%

avg(90%,100%) = 95%            # Sai nếu muốn toàn bộ requests
(90+1)/(100+1) = 90.10%       # Đúng theo trọng số attempts
~~~

Với metrics, giữ các **thành phần cộng được** (numerator, denominator) tới lúc aggregate đủ phạm vi, rồi mới tính ratio.

## 15. Thiết kế hợp đồng nhãn trước khi chọn <code>by</code>/<code>without</code>

Một quy ước nhãn cho hệ thống quan sát có thể gồm:

| Nhãn | Vai trò | Có nên giữ trong output mức service? |
|---|---|---|
| <code>service</code> | Tên dịch vụ ổn định | Thường **có** |
| <code>environment</code> | prod/staging/dev | **Có** để tránh gộp sai môi trường |
| <code>region</code> | Vị trí triển khai | Có nếu cần so sự cố vùng |
| <code>owner_team</code> | Nhóm chịu trách nhiệm | Có nếu cần routing alert |
| <code>job</code> | Tên job scrape | Giữ khi các job có semantics khác nhau |
| <code>instance</code>/<code>pod</code> | Replica hiện tại | Thường **bỏ** khi tổng hợp mức service |
| <code>container</code>/<code>endpoint</code> | Chi tiết endpoint thu thập | Phụ thuộc metric, tránh vô tình chia nhóm |
| <code>code</code>/<code>method</code> | Phân loại HTTP | Giữ khi muốn breakdown; bỏ khi muốn tổng |
| <code>user_id</code>, <code>request_id</code> | ID động/nhạy cảm | **Không nên tạo label** từ đầu |

**Nguyên tắc:** việc một label có mặt không đồng nghĩa nó cần được giữ. Với <code>by</code>, bạn quyết định rõ **các chiều có ý nghĩa ở tầng hiển thị**. Với <code>without</code>, bạn quyết định rõ **các chiều muốn gộp lại**, và chấp nhận những chiều khác vẫn có mặt.

### Xung đột metadata từ service discovery

Prometheus có thể thêm nhãn qua <code>relabel_configs</code>, và instrumentation có thể tự xuất nhãn trùng tên. Nếu hai nguồn dùng <code>service</code>/<code>environment</code> không nhất quán, aggregation có thể gộp nhầm hoặc tách sai. Hãy xác định nguồn sự thật:

1. Service catalog/deployment metadata xác định <code>service</code>, <code>environment</code>, <code>region</code>.
2. Exporter xác định các nhãn ngữ nghĩa metric như HTTP <code>code</code>, <code>method</code>, <code>outcome</code>.
3. Relabeling chuẩn hóa ở scrape pipeline theo hợp đồng thống nhất.
4. Query và recording rules dùng đúng những nhãn đã được xác minh trên Targets và trong raw metrics.

Đừng chữa lỗi label bằng cách viết <code>sum(v)</code> bỏ sạch mọi nhãn: nó có thể trộn traffic giữa vùng, môi trường hoặc dịch vụ và tạo số đúng về mặt số học nhưng **sai ngữ nghĩa vận hành**.

## 16. <code>by</code>/<code>without</code> và cardinality của TSDB

Một phép tổng hợp tại **thời điểm truy vấn** có thể giảm số phần tử trả về, ví dụ từ 50.000 series thành 10 series:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Nhưng điều đó **không xóa 49.990 series gốc khỏi TSDB**. Prometheus vẫn phải lưu metrics đã ingest và thường phải đọc các series đầu vào để tính toán. <code>sum by</code> giúp làm output gọn và giảm khối lượng render cho Grafana; nó không thay thế thiết kế nhãn low-cardinality ở instrumentation, metric relabeling hay retention.

Ngược lại, <code>without(instance)</code> có thể giữ các nhãn biến động như <code>pod</code>, <code>revision</code> hoặc <code>path</code> khiến số series output gần bằng số series input:

~~~promql
# Có thể trả nhiều series nếu vẫn còn pod/path/version.
sum without (instance) (
  rate(http_requests_total[5m])
)
~~~

### Khi thêm recording rule

Recording rule ghi **series đã tính toán** vào TSDB mỗi chu kỳ evaluation:

~~~yaml
groups:
  - name: api-aggregation
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              job="api"
            }[5m])
          )
~~~

Ở đây output có thể chỉ một vài series theo <code>service/environment</code>, giúp dashboard query nhẹ hơn. Nhưng recording rule **bổ sung series mới**, không xóa các raw series; việc mất nhãn instance/region trong recording output cũng đồng nghĩa không thể dùng recording series này để drill-down theo những chiều ấy.

### Thêm nhãn mới là một thay đổi dữ liệu

Nếu một release thêm <code>region</code>, <code>owner_team</code> hay <code>version</code> vào instrumentation:

- Với <code>sum by(service,environment)</code>, schema output vẫn ổn định nếu hai nhãn ấy vẫn có mặt và đúng.
- Với <code>sum without(instance)</code>, những nhãn mới có thể xuất hiện trong output và làm **tăng số nhóm**, thay đổi giá trị từng series và nhãn dùng bởi alerting/Grafana.

Điều này giải thích vì sao trong một số recording rules cần mức ổn định cao, <code>by</code> là hợp đồng nhãn rõ ràng hơn; ngược lại, quy ước recording rules chính thức của Prometheus khuyên dùng <code>without</code> có chủ đích để giữ các nhãn hữu ích không nêu trước. Cần cân bằng **khả năng mở rộng schema** với **độ ổn định của consumer**.

## 17. Recording rules: đặt tên và bảo toàn nhãn quan trọng

Ví dụ một rule tổng throughput của service:

~~~yaml
groups:
  - name: checkout-recordings
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment, region, owner_team) (
            rate(http_requests_total{
              job="api"
            }[5m])
          )
~~~

Nhãn <code>owner_team</code> được giữ nếu có trên input; giúp alerting tiếp tục biết người sở hữu. Nếu bỏ <code>owner_team</code> trong <code>by</code>, output sẽ mất nhãn ấy dù tất cả raw metrics đều có.

Một phương án khác:

~~~yaml
groups:
  - name: checkout-recordings
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum without (instance, pod) (
            rate(http_requests_total{job="api"}[5m])
          )
~~~

Ở phương án <code>without</code>, bạn phải xem output còn những chiều nào như <code>code</code>, <code>method</code>, <code>region</code>, <code>endpoint</code>. Tên record <code>job:http_requests:rate5m</code> là **đề xuất minh họa**, chỉ đúng nếu semantics/nhãn thật sự là tầng job và kết quả không vô tình tách theo một chiều khác.

### Nguyên tắc bảo trì

- Viết rõ mức aggregation trong tên recording rule hoặc tài liệu contract.
- Kiểm tra nhãn output bằng Prometheus expression browser trước khi release.
- Không đổi <code>by</code> sang <code>without</code> mà không xác minh ảnh hưởng đến series count và nhãn Alertmanager.
- Nếu cần tỷ lệ, record các thành phần **rate numerator** và **rate denominator** theo đúng cùng chiều rồi chia.
- Giữ test query/rule trong quy trình CI khi có thể; nội dung ví dụ ở đây chỉ là tài liệu STEP 4.

## 18. Alerting rules: nhãn đầu ra quyết định định tuyến

Alertmanager thường sử dụng <code>service</code>, <code>environment</code>, <code>region</code>, <code>severity</code> hoặc <code>owner_team</code> để định tuyến, nhóm và hiển thị cảnh báo.

Ví dụ:

~~~yaml
groups:
  - name: api-alerts
    rules:
      - alert: ServiceHttp5xxRateHigh
        expr: |
          sum by (service, environment, region, owner_team) (
            rate(http_requests_total{
              job="api",
              environment="prod",
              code=~"5.."
            }[5m])
          ) > 2
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "HTTP 5xx cao ở {{ $labels.service }} / {{ $labels.region }}"
          description: "Kiểm tra các instance, dependency và deploy gần đây."
~~~

Đây là ngưỡng **2 lỗi/giây** minh họa, không phải SLO mặc định. Alert output giữ <code>service</code>, <code>environment</code>, <code>region</code>, <code>owner_team</code> nên routing/annotations có dữ liệu cần thiết **nếu những nhãn ấy thực sự có trên metrics**.

Sai lầm phổ biến:

~~~promql
# Đây là alert theo toàn bộ tập đầu vào, mất cả service/environment.
sum(rate(http_requests_total{code=~"5.."}[5m])) > 2
~~~

Nó có thể cộng lỗi của mọi service và môi trường trong phạm vi selector. Nếu alert firing, kết quả không còn label nào giúp xác định service có vấn đề; người trực phải điều tra ngược từ dữ liệu chi tiết.

### Khi nào cần báo mức service, mức region hay mức instance?

| Mục tiêu alert | Gợi ý tập nhãn |
|---|---|
| Lỗi của **toàn service** | <code>by(service,environment)</code> |
| Lỗi **từng vùng** của service | <code>by(service,environment,region)</code> |
| Lỗi **từng instance** | Không aggregate hoặc <code>by(service,environment,instance)</code> |
| Lỗi theo **owner team** | Giữ <code>owner_team</code> và đảm bảo metadata chuẩn |

Phạm vi alert nên phản ánh cách điều tra và quyền sở hữu. Cảnh báo mọi pod riêng lẻ tạo nhiều noise; gộp mọi region lại có thể che một vùng hỏng. Không có một modifier phù hợp cho toàn bộ alerts.

## 19. Grafana: legend, template variables và ngữ nghĩa hiển thị

Grafana có thể vẽ mỗi series output thành một đường, thường sử dụng labels trong legend:

~~~promql
# Một đường mỗi service/environment.
sum by (service, environment) (
  rate(http_requests_total{job="api"}[$__rate_interval])
)

# Một đường mỗi service/environment/region.
sum by (service, environment, region) (
  rate(http_requests_total{job="api"}[$__rate_interval])
)
~~~

<code>$__rate_interval</code> là **biến của Grafana Prometheus datasource**, không phải cú pháp PromQL chạy nguyên xi trong expression browser. Khi thử trực tiếp trên Prometheus, thay nó bằng cửa sổ cụ thể như <code>[5m]</code>.

Các legend có thể dùng:

~~~text
{{service}} / {{environment}}
{{service}} / {{region}}
~~~

Nếu query dùng <code>sum by(service)</code> rồi legend viết <code>{{region}}</code>, region **không còn** trong kết quả, Grafana không thể “đọc lại” nhãn đó. Sửa query để giữ <code>region</code> nếu cần split theo vùng, không chỉ sửa legend.

### Vẽ lưu lượng và vẽ latency cần hai kiểu aggregation

~~~promql
# Throughput: cộng rate, vẫn là requests/giây.
sum by (service) (
  rate(http_requests_total[5m])
)

# Mean latency: ratio của tổng duration-rate và count-rate.
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Nếu chỉ viết <code>avg by(service)(http_request_duration_seconds_sum)</code> rồi gọi là latency, kết quả sai vì <code>_sum</code> là Counter tích lũy của tổng durations, không phải thời gian request trung bình tại một thời điểm.

## 20. Thực hành A: dùng Prometheus có sẵn, không cần sửa ứng dụng

Giả sử có Prometheus tại <code>http://localhost:9090</code> và một job self-scrape <code>job="prometheus"</code>. Nếu job có tên khác, hãy thay theo nhãn thực tế.

### Bước 1 — Xác nhận nguồn

~~~bash
curl -fsS 'http://localhost:9090/-/ready'

curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up'
~~~

Truy vấn <code>up</code> cho biết những target có series ở thời điểm hiện tại. Đừng tự giả định <code>job="prometheus"</code> nếu môi trường chỉ dùng các tên job khác.

### Bước 2 — So ba dạng aggregation

~~~promql
# Tổng tất cả target UP trên những series đang có.
sum(up)

# Tổng target UP theo job.
sum by (job) (up)

# Bỏ instance, nhưng giữ mọi nhãn còn lại như job/cluster.
sum without (instance) (up)
~~~

So <code>result</code> của ba query qua expression browser hoặc API. Với một Prometheus self-scrape duy nhất, số phần tử có thể rất ít nên bạn chưa thấy rõ khác biệt. Để học được <code>by</code>/<code>without</code>, thử trên job có nhiều instances/regions hoặc chuyển sang bảng mẫu ở mục 21.

### Bước 3 — So target hiện diện và target đang khỏe

~~~promql
# Đếm mọi series up được quan sát, kể cả up=0.
count by (job) (up)

# Đếm những series up đúng bằng 1.
count by (job) (up == 1)

# Đếm những series up đúng bằng 0.
count by (job) (up == 0)
~~~

Kết quả từ <code>count(...)</code> của một nhóm rỗng có thể không tồn tại thay vì 0; không lập tỷ lệ bằng cách chia các nhóm thiếu một cách thiếu kiểm soát.

### Bước 4 — API xác minh nhãn đầu ra

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) (up)'

curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum without (instance) (up)'
~~~

Trong JSON, xem <code>data.result[].metric</code> để biết nhãn **đang được giữ trên mỗi kết quả**, và <code>data.result[].value</code> để biết giá trị tổng. Thao tác này tốt hơn chỉ nhìn đường chart vì legend có thể che bớt nhãn.

### Bước 5 — Kiểm tra trên các giá trị ứng dụng

Nếu hệ thống có <code>http_requests_total</code>:

~~~promql
sum by (service, environment) (
  rate(http_requests_total[5m])
)

sum without (instance) (
  rate(http_requests_total[5m])
)
~~~

Ghi lại số series và label sets, đối chiếu với những nhãn thêm bởi service discovery và metric instrumentation. Nếu một query không trả gì, kiểm tra raw metric/labels và scrape health trước khi kết luận aggregation sai.

## 21. Thực hành B: tính tay bằng bảng dữ liệu

Dùng sáu dòng dữ liệu trong mục 2 (req/s: 5, 7, 3, 2, 9, 4).

| Biểu thức trên V | Kết quả cần thu được | Giải thích |
|---|---|---|
| <code>sum(V)</code> | <code>{} 30</code> | Tổng 5+7+3+2+9+4 |
| <code>sum by(service)(V)</code> | checkout 17; payments 13 | Gộp cả prod/staging và vùng |
| <code>sum by(service,environment)(V)</code> | checkout/prod 15; checkout/staging 2; payments/prod 13 | Bỏ region/instance |
| <code>sum by(service,environment,region)(V)</code> | checkout/prod/ap 12; checkout/prod/eu 3; checkout/staging/ap 2; payments/prod/ap 13 | Giữ region |
| <code>sum without(instance)(V)</code> | Bốn nhóm giống dòng trên **kèm job/code** | Bỏ chỉ instance |
| <code>count by(service)(V)</code> | checkout 4; payments 2 | Đếm số series |
| <code>max by(service)(V)</code> | checkout 7; payments 9 | Lấy giá trị lớn nhất mỗi service |
| <code>avg by(service)(V)</code> | checkout 4,25; payments 6,5 | Trung bình theo series, không phải latency theo request |

**Bài thực hành:** nếu thêm nhãn <code>pod</code> khác nhau cho mỗi dòng, những biểu thức nào giữ nguyên kết quả, biểu thức nào tăng số nhóm?

**Đáp án:** <code>sum by(service,...)</code> chỉ giữ nhãn nêu rõ nên không đổi khóa nhóm vì nhãn <code>pod</code> mới; <code>sum without(instance)</code> giữ <code>pod</code> và có thể tách mỗi pod thành một nhóm. <code>sum(V)</code> vẫn ra 30 khi các giá trị không đổi.

## 22. Chẩn đoán lỗi bằng bảng triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
|---|---|---|
| Grafana có nhiều đường dù đã dùng sum | <code>without(instance)</code> còn <code>pod</code>, <code>region</code>, <code>method</code> | Kiểm tra <code>data.result[].metric</code>; dùng <code>by</code> rõ chiều hoặc bỏ thêm nhãn |
| Chỉ một đường nhưng gộp sai production/staging | <code>by(service)</code> bỏ <code>environment</code> | Giữ <code>environment</code> và lọc môi trường |
| Alert không có nhãn <code>owner_team</code> | Aggregation <code>by</code> không liệt kê owner | Giữ owner hoặc gán metadata có kiểm chứng |
| Query <code>sum without(instance)(...)</code> trả 1 series/pod | Nhãn <code>pod</code> vẫn phân biệt các series | Thêm <code>pod</code> vào without hoặc dùng by rõ chiều |
| <code>histogram_quantile</code> trả rỗng/vô lý | Classic histogram bị bỏ nhãn <code>le</code> | Giữ <code>le</code> trong <code>by</code> |
| Tỷ lệ 5xx query rỗng | Numerator/denominator khác tập nhãn sau aggregation | Aggregate cả hai về chung tập nhãn; kiểm tra missing samples |
| Topk vẫn hiển thị <code>instance</code> | <code>topk</code> giữ labels của phần tử được chọn | Đây là semantics bình thường, không giống sum |
| <code>count(up)</code> lớn hơn số target khỏe | <code>count</code> đếm cả <code>up=0</code> | Dùng <code>sum(up)</code> hoặc <code>count(up==1)</code> |
| Phát hành exporter mới khiến recording series tăng | <code>without</code> tự giữ nhãn mới | Review tập nhãn output và thay đổi contract |
| Giảm nhãn trong query nhưng TSDB vẫn nặng | Query aggregation không giảm raw ingestion | Sửa instrumentation/cardinality ở nguồn |
| Giá trị rate service spike sau pod restart | Counter bị cộng trước rate/increase | Tính rate từng series trước rồi sum |
| Một số nhóm bị mất sau scrape lỗi | Không có input series ở thời điểm đánh giá | Kiểm tra Targets, staleness, absent, inventory |

### Checklist ba câu hỏi trước khi sửa

1. **Đang nhóm theo cái gì?** Viết ra tập nhãn output chính xác thay vì nói “theo dịch vụ” một cách chung chung.
2. **Đang tính cái gì?** Tổng throughput, trung bình có trọng số, số target hiện diện, p95 requests hay giá trị max giữa các pods có semantics khác nhau.
3. **Khi nhóm mất đi thì điều gì xảy ra?** Series không tồn tại khác series có giá trị 0; cần giám sát sự hiện diện của target và metadata riêng.

## 23. Bài tập tự đánh giá và đáp án

### Bài 1 — <code>by</code> giữ nhãn gì?

Input có <code>{job,service,environment,region,instance}</code>; truy vấn <code>sum by(service,environment)(v)</code> trả nhãn nào?

**Đáp án:** chỉ <code>service</code> và <code>environment</code>; loại <code>job</code>, <code>region</code>, <code>instance</code> và tên metric.

### Bài 2 — <code>without</code> bỏ nhãn gì?

Vẫn input như trên; <code>sum without(instance)(v)</code> trả nhãn nào?

**Đáp án:** giữ <code>job</code>, <code>service</code>, <code>environment</code>, <code>region</code>; bỏ <code>instance</code> và tên metric.

### Bài 3 — Hai cách viết có tương đương không?

<code>sum by(service)(v)</code> và <code>sum without(instance)(v)</code> với input chỉ gồm <code>service,instance</code>?

**Đáp án:** với tập nhãn này, **có**. Nhưng thêm <code>region</code>, <code>job</code> hoặc <code>pod</code> thì không còn tương đương.

### Bài 4 — <code>sum without ()</code>

<code>sum without () (up)</code> có bỏ hết labels để chỉ trả một số không?

**Đáp án:** không. Danh sách loại rỗng nên **giữ lại các nhãn thông thường** (loại tên metric); thường vẫn là một nhóm/target nếu target labels khác nhau.

### Bài 5 — <code>sum by ()</code>

<code>sum by () (up)</code> có mấy nhóm khi input có 20 series?

**Đáp án:** thường một nhóm không có nhãn, với giá trị tổng 20 số <code>up</code>. Nếu tất cả 20 bằng 1 thì tổng 20; nếu có 3 target có <code>up=0</code>, tổng 17.

### Bài 6 — Đếm target DOWN

<code>count by(job)(up)</code> có đếm riêng DOWN không?

**Đáp án:** không. Nó đếm tất cả series <code>up</code> hiện diện; muốn đếm DOWN, lọc <code>up == 0</code> trước <code>count</code>.

### Bài 7 — Counter reset

Vì sao nên viết <code>sum by(service)(rate(requests_total[5m]))</code> thay vì cộng Counter trước rate?

**Đáp án:** reset của từng instance cần được xử lý trước aggregation; nếu cộng raw Counter, một reset có thể bị che bởi tăng ở instance khác.

### Bài 8 — p95 của classic histogram

Muốn tính p95 toàn service. <code>sum by(service)(rate(duration_bucket[5m]))</code> có đủ không?

**Đáp án:** không. Phải giữ <code>le</code> trong output của classic buckets, ví dụ <code>sum by(service,le)(rate(duration_bucket[5m]))</code> rồi mới <code>histogram_quantile</code>.

### Bài 9 — Tỷ lệ lỗi

Numerator giữ <code>region</code> nhưng denominator chỉ có <code>service</code>. Tự động ghép có an toàn không?

**Đáp án:** không. Phải định nghĩa tỷ lệ theo cùng tập chiều, aggregate cả tử/mẫu cùng khóa và kiểm tra số mẫu/traffic.

### Bài 10 — <code>topk</code>

<code>topk by(service)(3, v)</code> có nghĩa một series/service không?

**Đáp án:** không. Nó có thể chọn ba series **trong mỗi service**, giữ các nhãn gốc của ba phần tử ấy.

### Bài 11 — Quy tắc recording

Một rule có <code>sum by(service,environment)(...)</code>; muốn alert route theo <code>owner_team</code> đã có ở raw metrics. Làm gì?

**Đáp án:** sửa contract của recording rule để giữ <code>owner_team</code> khi phù hợp, rồi test output/alerts; không thể phục hồi nhãn từ series đã mất sau aggregation.

### Bài 12 — TSDB và cardinality

<code>sum by(service)(v)</code> trả 5 series thay vì 200.000; vậy raw TSDB có lập tức giảm 199.995 series không?

**Đáp án:** không. Query aggregation chỉ thay **output truy vấn**; raw metrics vẫn được ingest/lưu. Muốn giảm cardinality phải xem instrumentation, label design, metric relabeling và chính sách lưu trữ.

### Bài 13 — Nhãn mới sau deploy

Tất cả target được thêm <code>version</code>. Tác động lên <code>sum by(service)(v)</code> và <code>sum without(instance)(v)</code>?

**Đáp án:** query <code>by(service)</code> không giữ <code>version</code>; query <code>without(instance)</code> giữ <code>version</code>, có thể tách nhóm theo phiên bản và thay đổi số series output.

### Bài 14 — Nhãn đồng nhất

Tất cả input có <code>job="api"</code>. <code>sum by(service)(v)</code> có tự giữ <code>job</code> không?

**Đáp án:** không; chỉ những nhãn trong <code>by</code> được giữ, ngay cả khi <code>job</code> đồng nhất.

## 24. Checklist triển khai và tài liệu tham khảo

Trước khi đưa một query aggregation vào production:

| Cần kiểm tra | Câu hỏi nghiệm thu |
|---|---|
| Đúng dữ liệu input? | Metric, job, environment và labels được chọn có đúng không? |
| Đúng đơn vị? | Rate/giây, total trong cửa sổ, bytes, seconds hay ratio? |
| Đúng tập nhãn output? | Đã liệt kê cụ thể từng key cần giữ/bỏ? |
| Không trộn môi trường/vùng? | <code>environment</code>/<code>region</code> có bị gộp vô ý? |
| Đủ nhãn định tuyến alert? | <code>service</code>, <code>owner_team</code>, <code>severity</code> có được giữ? |
| Counter đúng thứ tự? | <code>rate/increase</code> trước <code>sum</code>? |
| Histogram đúng cấu trúc? | Classic có <code>le</code>, native không dùng <code>le</code>? |
| Ratio đúng trọng số? | Aggregate numerator/denominator rồi mới chia? |
| Dữ liệu trống được xử lý? | Phân biệt 0 với absent và target biến mất? |
| Nhãn thêm mới có kiểm soát? | Có test behavior của <code>without</code> khi schema thay đổi? |
| Cardinality và TSDB ổn định? | Đã kiểm tra input series, output series, recording overhead? |
| Grafana legend đúng? | Legend chỉ dùng labels còn trong output? |

Tài liệu chính thức:

- [Prometheus — Aggregation operators và by/without](https://prometheus.io/docs/prometheus/latest/querying/operators/#aggregation-operators): cú pháp, tập nhãn, <code>sum</code>, <code>avg</code>, <code>count</code>, <code>topk</code> và nhãn kết quả.
- [Prometheus — Recording rules best practices](https://prometheus.io/docs/practices/rules/): tên recording rule, tổng hợp ratio đúng trọng số và sử dụng <code>without</code> để giữ metadata.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vector, label selectors và thời điểm đánh giá.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, <code>histogram_quantile</code>, xử lý native histogram.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): xem <code>data.result[].metric</code> và kết quả của <code>/api/v1/query</code>.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): labels và annotations dùng để định tuyến, hiển thị alert.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): thiết kế nhãn ổn định, đơn vị và cardinality.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): sử dụng PromQL, legend và biến rate interval trên dashboard.

**Kết luận:** <code>by</code> và <code>without</code> không chỉ là hai cách viết gọn của <code>sum</code>. <code>by</code> định nghĩa **những nhãn phải được giữ lại**, còn <code>without</code> định nghĩa **những nhãn bị loại bỏ**. Tập nhãn còn lại chính là khóa tạo nhóm, quyết định số series, giá trị tổng hợp và thông tin vận hành mà Grafana, recording rules hoặc Alertmanager còn nhìn thấy. Hãy thiết kế tập nhãn đầu ra theo câu hỏi thực tế, tính <code>rate()</code> trước <code>sum()</code> cho Counter, giữ <code>le</code> khi gộp classic histogram, và aggregate các thành phần tỷ lệ theo cùng chiều. Như vậy Prometheus mới tạo được tín hiệu tin cậy từ nhiều instance, vùng và môi trường mà không che mất thông tin cần thiết khi sự cố xảy ra.
