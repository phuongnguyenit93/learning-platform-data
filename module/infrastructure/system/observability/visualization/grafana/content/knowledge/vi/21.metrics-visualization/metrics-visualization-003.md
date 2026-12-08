# Giữ đúng nhãn dịch vụ và mức gom khi truy vấn Prometheus

> **Chương:** Hiển thị metric  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Bài học tập trung vào cách định nghĩa danh tính service bằng labels, chọn mức tổng hợp phù hợp với câu hỏi vận hành, giữ các chiều cần thiết khi viết PromQL và bảo toàn ngữ nghĩa đó qua panels, variables, transformations và drill-down.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **service**, **job**, **instance**, **pod**, **namespace**, **cluster**, **region**, **route** và **version** trong dữ liệu Prometheus.
2. Xác định bộ labels ổn định để nhận diện service logic, không nhầm service với một target scrape hoặc một pod cụ thể.
3. Giải thích cách **sum**, **avg**, **min**, **max**, **count** và các phép tổng hợp theo **by(...)** hoặc **without(...)** làm thay đổi tập labels đầu ra.
4. Chọn đúng mức gom: toàn hệ thống, environment, cluster, namespace, service, route hoặc instance.
5. Áp dụng **rate()** và **increase()** trên từng chuỗi counter trước khi cộng gộp để xử lý counter reset đúng.
6. Tính error ratio theo cùng một tập service/region/route và dùng tử số, mẫu số tương thích.
7. Tính percentile từ histogram bằng cách giữ label bucket **le** và các chiều cần so sánh; tránh lấy trung bình các percentile đã tính riêng.
8. Nhận diện khi query làm rơi nhãn, giữ quá nhiều nhãn, tạo cardinality cao hoặc gộp nhầm các service khác nhau.
9. Dùng Grafana variables, legend, Table và transformations mà không làm mất danh tính nhóm hoặc đổi ngữ nghĩa số liệu.
10. Kiểm chứng truy vấn bằng Explore, Query Inspector, so sánh với query gốc và một phép đối chiếu tổng.
11. Liên kết metrics Prometheus với logs Loki và traces Tempo qua các thuộc tính tương ứng, đồng thời kiểm tra schema từng nguồn.
12. Hoàn thành bài lab và giải thích được vì sao một biểu đồ có đúng giá trị tổng nhưng sai mức phân rã vẫn có thể dẫn đến quyết định vận hành sai.

**Câu hỏi trọng tâm:** “Con số này đang đại diện cho service nào, ở phạm vi nào, và những labels nào phải được giữ lại để người xem không gộp nhầm các đối tượng?”

## 2. Vì sao nhãn dịch vụ và mức gom quan trọng?

Prometheus lưu time series. Một chuỗi được nhận diện bởi tên metric và tập labels. Cùng một metric có thể xuất hiện ở nhiều service, region, pod hoặc status code. Query tổng hợp có thể tạo một con số duy nhất, nhưng con số ấy chỉ có ý nghĩa khi người thiết kế biết **những nhóm nào đã được cộng lại**.

Ví dụ hệ thống checkout có:

- 3 environments: prod, staging, lab;
- 2 clusters trong production;
- nhiều namespaces;
- các services như checkout, payment, catalog;
- nhiều pods/instances trong mỗi service;
- nhiều routes và HTTP status codes.

Nếu query là:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

thì kết quả là request rate của mọi chuỗi khớp với metric selector, bất kể service, region hay status code. Nếu dashboard đặt tiêu đề “Checkout RPS”, tiêu đề đó sai khi query không lọc checkout.

Ngược lại:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

giữ lại một chuỗi cho mỗi giá trị service trong production. Đây là mức gom phù hợp để so sánh service, nếu instrumentation thực sự có label service nhất quán.

### 2.1. Cùng một dữ liệu, nhiều câu hỏi khác nhau

| Câu hỏi | Labels nên giữ | Ví dụ kết quả |
|---|---|---|
| Toàn production có bao nhiêu request/s? | Không cần chiều phân nhóm | Một tổng |
| Mỗi service có bao nhiêu request/s? | service | Một chuỗi mỗi service |
| Mỗi service ở từng region? | service, region | Một chuỗi mỗi cặp |
| Service nào trong cluster A lỗi? | service sau khi lọc cluster | Một chuỗi mỗi service |
| Pod nào có CPU cao? | service, pod hoặc instance | Một chuỗi mỗi pod/target |
| Route nào có nhiều lỗi? | service, route | Một chuỗi mỗi route trong service |
| Tỷ lệ 5xx theo version? | service, version | Một tỷ lệ mỗi version |

Không có một mức gom “đúng cho mọi dashboard”. Mức gom phải trả lời được câu hỏi mà panel đặt ra.

### 2.2. Aggregation làm thay đổi ý nghĩa, không chỉ số lượng đường

Giả sử ba service có request rate:

| Service | Requests/s |
|---|---:|
| checkout | 120 |
| payment | 30 |
| catalog | 250 |
| **Total** | **400** |

- **sum by(service)** cho ba chuỗi: 120, 30, 250.
- **sum(...)** cho một chuỗi: 400.
- **max(...)** cho một chuỗi: 250.
- **avg(...)** cho một chuỗi: 133,33 requests/s.

Nếu dashboard hiển thị 400 dưới tiêu đề “Top service”, query đang mất chiều service và không thể xác định service đứng đầu.

## 3. Hiểu các labels thường gặp trong observability

Tên labels tùy instrumentation, exporter, relabeling và quy ước tổ chức. Bảng sau mô tả ý nghĩa thường gặp, không phải schema bắt buộc của Prometheus.

| Label | Ý nghĩa thường gặp | Mức sử dụng |
|---|---|---|
| service hoặc service_name | Tên service logic | So sánh, lọc service |
| job | Nhóm scrape target được cấu hình trong Prometheus | Kiểm tra target, scrape health |
| instance | Địa chỉ/định danh target được scrape | Điều tra target cụ thể |
| pod | Pod Kubernetes | Điều tra workload instance |
| namespace | Namespace Kubernetes | Khoanh vùng workload |
| cluster | Cluster | So sánh môi trường triển khai |
| region | Khu vực địa lý/hạ tầng | Phân tích phân bố lỗi/traffic |
| environment | prod, staging, lab hoặc tên tương đương | Tách môi trường |
| version | Phiên bản ứng dụng/revision | So sánh rollout/canary |
| route | Route template/endpoint logic | Phân tích lỗi và traffic |
| method | HTTP method | Phân tích loại request |
| status_code | HTTP status code hoặc nhóm status | Tính lỗi |
| le | Ranh giới bucket của classic histogram | Bắt buộc giữ khi tổng hợp bucket |

### 3.1. Service không đồng nghĩa với job

**job** thường mô tả cấu hình scrape trong Prometheus. Một job có thể chứa nhiều instances. Một service logic có thể được scrape từ nhiều jobs hoặc nhiều endpoints; ngược lại, một job có thể gom nhiều targets.

Ví dụ:

- job="kubernetes-pods" có thể chứa nhiều pods thuộc nhiều services.
- service="checkout" mô tả workload logic.
- instance="10.0.2.17:8080" chỉ một target.
- pod="checkout-7d9f..." chỉ một pod cụ thể.

Nếu dashboard business đặt biến service nhưng query dùng job mà không có quan hệ một-một đã xác minh, dropdown có thể hiển thị một tập đối tượng khác với tiêu đề panel.

### 3.2. Service identity nên ổn định qua rollout

Nếu mỗi lần deploy tên service đổi từ checkout-v1 sang checkout-v2, dashboard có thể coi chúng là hai service độc lập và làm đứt xu hướng lịch sử.

Thường nên giữ:

- service là danh tính logic ổn định;
- version là chiều thay đổi theo bản phát hành;
- pod/instance là chiều vòng đời ngắn;
- environment/cluster/region là phạm vi triển khai.

Ví dụ query so version:

~~~promql
sum by (service, version) (
  rate(http_requests_total{
    service="checkout",
    environment="prod"
  }[5m])
)
~~~

Nếu labels thực tế không có version, query không thể tự tạo ra thông tin phiên bản. Cần xác nhận instrumentation hoặc nguồn metadata khác.

### 3.3. Chuẩn hóa tên nhãn giữa các nguồn

Prometheus metric labels, Loki stream labels và Tempo resource/span attributes có thể không cùng tên:

| Khái niệm | Prometheus minh họa | Loki minh họa | Tempo minh họa |
|---|---|---|---|
| Service | service | service_name | resource.service.name |
| Environment | environment | env | deployment.environment hoặc attribute đã instrument |
| Region | region | region | cloud.region |
| Instance | instance/pod | pod/host | service.instance.id |
| Version | version | version | service.version |

Các tên ở bảng là ví dụ. Phải kiểm tra schema thực của từng datasource. Không giả định biến service dùng được trong cả PromQL, LogQL và TraceQL chỉ vì tên hiển thị giống nhau.

## 4. Xác minh labels trước khi viết query

Trước khi tổng hợp, hãy xem dữ liệu nguồn trong Explore.

### 4.1. Bắt đầu từ metric thực có

Trong Grafana Explore, chọn Prometheus và thử một metric đã biết, ví dụ:

~~~promql
up
~~~

Quan sát:

- Tên metric;
- job, instance;
- các labels như cluster, namespace, pod, service nếu có;
- số series;
- timestamps và độ mới của sample.

up thường có job và instance; không phải môi trường nào cũng gắn thêm service. Không được giả định label tồn tại vì thấy tên đó trong một dashboard khác.

### 4.2. Kiểm tra một metric ứng dụng

Nếu hệ thống có counter request:

~~~promql
http_requests_total
~~~

Trong kết quả, kiểm tra các labels thực tế. Có thể dùng selector hẹp:

~~~promql
http_requests_total{environment="prod"}
~~~

Nếu query trả trống:

1. Xác nhận metric name.
2. Xác nhận label key và label value.
3. Xác nhận datasource/tenant.
4. Kiểm tra time range và sample freshness.
5. Kiểm tra target scrape và relabeling.
6. Phân biệt No data với giá trị 0.

Không tạo panel dựa trên schema tưởng tượng rồi kết luận backend thiếu dữ liệu.

### 4.3. Label không tồn tại và label rỗng

Prometheus có semantics đặc biệt cho matcher giá trị rỗng: matcher như service="" có thể khớp cả chuỗi không có label service và chuỗi có label rỗng.

Ví dụ tìm request series thiếu service identity:

~~~promql
http_requests_total{service=""}
~~~

Để yêu cầu service có giá trị không rỗng:

~~~promql
http_requests_total{service=~".+"}
~~~

Regex matcher của PromQL được neo theo toàn bộ giá trị label. Query trên là cách tìm series có service không rỗng, nếu metric và label tồn tại.

**Đừng gộp nhóm thiếu nhãn vào service hợp lệ** mà không theo dõi riêng. Một nhóm không có service có thể chỉ ra lỗi instrumentation hoặc relabeling.

## 5. by(...) và without(...): giữ đúng chiều phân nhóm

Hai cách tổng hợp phổ biến:

- **by(label1, label2)** giữ lại chỉ các labels được liệt kê.
- **without(label1, label2)** loại bỏ các labels được liệt kê và giữ các labels còn lại.

### 5.1. Dùng by(...) khi biết rõ các chiều cần giữ

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Kết quả giữ service; các labels khác như instance, pod, status_code, route bị loại khỏi output của phép tổng hợp.

Nếu cần so service theo region:

~~~promql
sum by (service, region) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Kết quả có một chuỗi cho mỗi cặp service và region đang có dữ liệu.

**Ưu điểm:** người thiết kế chủ động định nghĩa schema output. Khi metric được thêm label mới, query không tự nhiên tách thêm series theo label đó.

### 5.2. Dùng without(...) khi muốn giữ các chiều khác

~~~promql
sum without (instance, pod) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Query loại instance và pod, còn các labels khác vẫn có thể được giữ lại. Nếu metric có route, status_code, version hoặc label mới, chúng có thể tiếp tục chia output thành nhiều series.

**Rủi ro:** một label mới được thêm vào instrumentation có thể làm số series tăng hoặc thay đổi mức gom mà người thiết kế không dự kiến.

### 5.3. So sánh trực tiếp

Giả sử đầu vào có:

~~~text
service=checkout, region=ap-southeast-1, instance=pod-1, status_code=200
service=checkout, region=ap-southeast-1, instance=pod-2, status_code=500
service=checkout, region=eu-west-1, instance=pod-3, status_code=200
~~~

| Query | Labels output | Kết quả nhóm |
|---|---|---|
| sum by (service) | service | Một nhóm checkout |
| sum by (service, region) | service, region | Checkout theo từng region |
| sum without (instance) | Mọi label trừ instance | Có thể vẫn tách theo pod/status/route khác |
| sum without (instance, pod) | Mọi label trừ hai label trên | Có thể vẫn tách theo region/status/version |
| sum(...) | Không giữ labels phân nhóm | Một tổng cho toàn bộ vector đầu vào |

Chọn **by(...)** khi muốn dashboard ổn định và dễ giải thích. Chọn **without(...)** khi thật sự muốn giữ các chiều còn lại và đã kiểm soát schema labels.

## 6. Mức gom từ instance lên service

Một luồng observability thường đi qua nhiều cấp:

~~~mermaid
flowchart TD
    A["Target / instance"] --> B["Pod hoặc process"]
    B --> C["Service logic"]
    C --> D["Namespace / cluster"]
    D --> E["Environment / region"]
    E --> F["Toàn hệ thống"]
~~~

Đây là cách hình dung phổ biến, không phải mọi tổ chức đều có hierarchy như nhau. Một service có thể chạy trên nhiều namespaces hoặc clusters; một namespace có thể chứa nhiều services.

### 6.1. Từ instance lên service

Giả sử http_requests_total được phát theo instance và có label service:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

rate() tính tốc độ tăng của từng counter series; sum by(service) cộng các instance cùng service.

### 6.2. Từ service lên region

~~~promql
sum by (region) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Kết quả là request rate theo region, không còn phân biệt service. Nếu muốn biết service nào gây traffic trong region, giữ cả hai labels:

~~~promql
sum by (region, service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

### 6.3. Từ pod lên namespace

Nếu metric có label namespace và pod:

~~~promql
sum by (namespace) (
  rate(container_cpu_usage_seconds_total{
    environment="prod"
  }[5m])
)
~~~

Metric ví dụ là counter tích lũy CPU seconds; rate() cho mức sử dụng CPU theo core-seconds/second (thường diễn giải gần với số core đang dùng). Cần kiểm tra metric semantics và label thực tế của exporter. Nếu muốn so workload trong namespace, giữ thêm pod hoặc container:

~~~promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{
    environment="prod"
  }[5m])
)
~~~

### 6.4. Tránh gom qua nhiều cấp rồi không còn đường drill-down

Một panel tổng theo region hữu ích cho overview, nhưng cần có panel/table hoặc data link để đi tới service trong region. Nếu mọi query chỉ sum(...), người xem không thể tìm nhóm nào gây spike.

Dashboard nên có mức tổng quan và mức phân rã, với variables/time range nhất quán.

## 7. Chọn phép tổng hợp phù hợp với loại metric

Không phải metric nào cũng cộng được hoặc nên lấy trung bình.

| Phép tổng hợp | Ý nghĩa | Trường hợp thường dùng | Rủi ro |
|---|---|---|---|
| sum | Tổng các giá trị trong nhóm | Request rate, bytes, số lỗi, CPU usage cộng gộp phù hợp | Có thể đếm trùng nếu series đại diện cùng sự kiện |
| avg | Trung bình số học các series | So giá trị trung bình của các instance tương đương | Không tự là trung bình có trọng số |
| min | Giá trị nhỏ nhất | Free disk thấp nhất, replica thấp nhất | Một instance bất thường có thể chi phối |
| max | Giá trị lớn nhất | CPU/latency gauge lớn nhất, queue peak | Không thể hiện phân bố |
| count | Số series trong vector | Số series/targets có dữ liệu | Không phải số request hoặc người dùng |
| topk | Chọn K series có giá trị cao nhất | Top service/route/instance theo một chỉ số | Không tự tính nhóm Other |
| bottomk | Chọn K series thấp nhất | Node có dung lượng trống thấp | Chiều tốt/xấu tùy metric |

### 7.1. count không phải tổng lượng request

~~~promql
count by (service) (
  up
)
~~~

Query đếm số series up trong mỗi service, nếu up có label service. Nó không đếm requests, pods đang chạy một cách tuyệt đối, hay người dùng. Một target có thể biến mất khỏi vector và không còn được đếm. Nếu một target biến mất trong khi các target khác vẫn còn, count/min trên những series còn lại không tự chứng minh inventory đầy đủ; cần đối chiếu target discovery hoặc nguồn inventory độc lập.

### 7.2. avg không phải lúc nào cũng là trung bình toàn service

~~~promql
avg by (service) (
  rate(http_requests_total[5m])
)
~~~

Đây là trung bình của các series rate trong từng service, không phải tổng request rate. Nếu các instances có traffic rất khác nhau, trung bình series không đại diện tổng tải.

Để biết tổng requests/s của service, thường dùng:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

### 7.3. Gauge và counter có semantics khác nhau

- **Counter:** chỉ tăng hoặc reset về 0 khi process restart; ví dụ http_requests_total. Dùng rate() hoặc increase() để phân tích mức tăng.
- **Gauge:** có thể tăng/giảm; ví dụ temperature, queue_depth, memory_bytes. Có thể xem avg, max, min theo câu hỏi.
- **Histogram:** biểu diễn phân phối bằng buckets (classic) hoặc native histogram; percentile cần phép tính phù hợp.
- **Summary:** có thể cung cấp quantiles đã tính tại client; không thể cộng các quantiles này để có percentile tổng.

Chọn aggregation theo ý nghĩa đo lường, không theo việc phép toán nào làm biểu đồ đẹp.

## 8. rate() trước sum(): quy tắc quan trọng với counter

### 8.1. Vì sao phải tính rate trên từng chuỗi?

Mỗi instance có counter riêng. Một instance có thể restart và counter reset về 0. rate() nhận biết reset trên từng chuỗi theo các samples của chuỗi đó.

Mẫu query khuyến nghị:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Trình tự:

1. Chọn từng counter series.
2. Tính rate trên cửa sổ 5 phút, xử lý counter reset.
3. Cộng rate của các series cùng service.
4. Giữ label service.

### 8.2. Vì sao không cộng counter trước rồi mới tính rate?

Không nên lấy tổng các counter từ nhiều instances rồi mới tính rate trên tổng đó. Khi một instance reset trong khi các instance khác vẫn tăng, tổng counter có thể che khuất reset riêng của instance. Điều này làm sai ước lượng tăng.

**Quy tắc thực hành:** sum(rate(counter[window])), không phải cộng các counter thô rồi mới tính rate trên tổng.

### 8.3. rate() và increase() trả lời câu hỏi khác nhau

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Trả request/second trung bình ước lượng trong cửa sổ 5 phút.

~~~promql
sum by (service) (
  increase(http_requests_total[5m])
)
~~~

Ước lượng tổng số request tăng trong cửa sổ 5 phút. Do cách Prometheus nội suy/extrapolate theo samples ở biên, kết quả increase() có thể là số thực, không nhất thiết số nguyên.

Đặt đúng unit và tên panel:

- Requests/s — rate 5m;
- Requests — increase 5m.

Không gọi cả hai là “request count hiện tại”.

## 9. Giữ đúng labels khi tính error ratio

Một lỗi phổ biến là tính tử số và mẫu số ở hai mức gom khác nhau rồi chia. Query có thể trả dữ liệu nhưng kết quả không còn tương ứng với một nhóm có ý nghĩa.

### 9.1. Error ratio theo service

Giả sử http_requests_total có label status_code và mọi request đều được đếm trong counter tổng:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Tử số là request 5xx/giây theo service; mẫu số là tất cả request/giây theo cùng service. Output giữ service, nên mỗi tỷ lệ khớp đúng service tương ứng.

### 9.2. Error ratio theo service và region

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum by (service, region) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Hai vế phải giữ cùng labels phân nhóm. Nếu tử số là service,region còn mẫu số chỉ là service, phép chia có thể cần vector matching rõ ràng hoặc tạo kết quả sai ngữ nghĩa; đừng mặc định PromQL sẽ tự ghép theo ý người thiết kế.

### 9.3. Không lấy trung bình các tỷ lệ theo instance

Giả sử:

| Instance | Requests | Errors | Error ratio |
|---|---:|---:|---:|
| pod-A | 1.000 | 10 | 1% |
| pod-B | 10 | 5 | 50% |
| **Tổng** | **1.010** | **15** | **1,485%** |

Trung bình số học hai tỷ lệ là 25,5%, sai xa tỷ lệ của toàn service. Phải cộng tử số và mẫu số rồi chia:

\[
\text{Service error ratio} =
\frac{\sum \text{Errors}}{\sum \text{Requests}}
=
\frac{15}{1010}
\approx 1.485\%
\]

**Không dùng avg của error ratios từng instance** để đại diện error ratio toàn service khi traffic không bằng nhau.

### 9.4. Xử lý trường hợp không có traffic hoặc thiếu series

Nếu mẫu số bằng 0, ratio không thể được diễn giải như một tỷ lệ lỗi có ý nghĩa. Nếu numerator không có series, điều đó không tự chứng minh số lỗi bằng 0; có thể instrumentation chỉ tạo series khi lỗi xuất hiện.

Hãy:

- Hiển thị request rate/mẫu số cạnh ratio.
- Phân biệt 0 traffic, No data và query error.
- Chỉ dùng or vector(0) hoặc kỹ thuật zero-fill khi đã chứng minh semantics mong muốn và bảo đảm không che mất thiếu telemetry.
- Không tô xanh một ratio trống như thể availability đã được xác minh.

## 10. Histogram: giữ le và mức gom đúng

Classic histogram tạo các series bucket có label le, cùng các series _sum và _count. Khi tính percentile, phải tổng hợp bucket trên đúng các chiều và giữ lại le.

### 10.1. p95 theo service

Giả sử metric classic histogram là http_request_duration_seconds_bucket:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

- rate() tính tốc độ tăng từng bucket counter.
- sum by(le, service) cộng buckets giữa instances của cùng service, vẫn giữ ranh giới le.
- histogram_quantile(0.95, ...) ước lượng p95 cho phân phối tổng hợp của từng service.

Nếu bỏ le khỏi phép tổng hợp, bucket boundary bị mất và histogram_quantile không thể tính đúng từ vector đó.

### 10.2. p95 theo service và region

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, region) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

Giữ thêm region để so từng service ở từng vùng. Nếu bỏ region, các vùng được gộp lại thành phân phối toàn service.

### 10.3. Không lấy trung bình các p95

Nếu p95 của pod-A là 100 ms và p95 của pod-B là 900 ms, trung bình 500 ms không nhất thiết là p95 của service. Cần gộp histogram buckets trước rồi mới tính quantile, miễn dữ liệu bucket tương thích và cùng đơn vị/semantics.

Với native histograms, cú pháp và cách tổng hợp có thể khác classic histogram; phải kiểm tra loại histogram và phiên bản Prometheus. Không áp dụng máy móc query _bucket khi datasource đang lưu native histogram không có bucket series cổ điển.

## 11. Vector matching và phép toán giữa các nhóm

Khi chia hai vector trong PromQL, phép toán mặc định ghép các series có cùng tập labels (bỏ metric name) theo quy tắc one-to-one. Nếu hai vế có tập labels khác nhau, kết quả có thể thiếu, không ghép hoặc cần chỉ rõ matching.

### 11.1. Cách đơn giản: chuẩn hóa labels hai vế trước

Ví dụ error ratio ở mục 9 dùng sum by(service) cho cả tử và mẫu. Hai vector cùng có service, nên matching rõ ràng và dễ đọc.

Đây thường là cách dễ kiểm tra nhất cho dashboard.

### 11.2. on(...) chỉ định labels dùng để ghép

Ví dụ khái niệm:

~~~promql
errors_by_service
/
on (service)
requests_by_service
~~~

on(service) yêu cầu ghép theo label service. Tên metric ở đây chỉ là placeholder cho recording rules/expressions đã tồn tại, không phải metric mặc định của Prometheus.

### 11.3. ignoring(...) bỏ qua labels khi ghép

~~~promql
errors_by_service
/
ignoring (status_code)
requests_by_service
~~~

Dùng khi hai vector có thêm một label khác nhau cần bỏ qua để matching. Phải hiểu cardinality của hai phía trước khi áp dụng.

### 11.4. group_left/group_right không phải cách sửa tùy tiện

Các modifier này cho phép many-to-one hoặc one-to-many vector matching trong trường hợp có quan hệ cardinality được xác định. Nếu dùng sai, query có thể báo lỗi many-to-many hoặc nhân bản giá trị ngoài ý muốn.

Với dashboard cơ bản, ưu tiên aggregate hai vế về cùng tập labels trước khi chia. Chỉ dùng group modifiers khi hiểu rõ phía nào unique và vì sao cần mang thêm labels từ phía còn lại.

## 12. Label cardinality và chi phí của mức phân rã

Mỗi tổ hợp metric name + label values là một time series. Giữ thêm nhiều labels làm số series tăng theo số tổ hợp.

Ví dụ metric có:

- 20 services;
- 5 regions;
- 10 versions;
- 50 routes;
- 6 status groups.

Số tổ hợp lý thuyết có thể lên đến:

\[
20 \times 5 \times 10 \times 50 \times 6 = 300{,}000
\]

Không phải mọi tổ hợp đều tồn tại, nhưng ví dụ cho thấy một query phân rã quá sâu có thể làm dashboard nặng.

### 12.1. Labels có cardinality cao cần tránh

Không nên đưa các giá trị thay đổi gần như mỗi request vào labels metrics:

- request_id;
- trace_id;
- user_id hoặc email;
- session/token;
- raw URL chứa ID như /users/12345;
- timestamp hoặc giá trị ngẫu nhiên;
- error message tự do có nội dung vô hạn.

Dùng route template như /users/{id} nếu instrumentation hỗ trợ, và để trace ID/request ID ở logs/traces hoặc exemplars theo thiết kế phù hợp.

### 12.2. Service label cần ổn định và có số lượng kiểm soát

service là chiều rất hữu ích cho dashboard, nhưng không nên gán mỗi pod hoặc mỗi request một tên service mới. Dùng service identity logic; các chiều version, pod, instance và route tách riêng khi thực sự cần drill-down.

### 12.3. Giới hạn số series trên dashboard không chữa cardinality nguồn

topk(10, ...) giảm số series hiển thị trong kết quả của expression, nhưng backend vẫn phải xử lý dữ liệu đầu vào phù hợp để tính ranking. Giới hạn ở Grafana transformations hoặc Table cũng không đồng nghĩa nguồn không phải query hàng nghìn series.

Tối ưu instrumentation và query scope trước khi thêm panel/transform.

## 13. Chọn labels cho từng câu hỏi dashboard

Một ma trận thiết kế giúp giữ nhất quán:

| Panel | Labels lọc | Labels giữ trong output | Labels thường bỏ |
|---|---|---|---|
| Toàn production RPS | environment | Không có | service, instance, route... |
| RPS theo service | environment | service | instance, pod, route, status |
| 5xx theo service | environment, status 5xx | service | instance, pod |
| 5xx theo region/service | environment, status 5xx | region, service | instance, pod |
| CPU theo pod | environment, cluster | namespace, pod | labels không cần |
| p95 theo version | environment, service | version, le trong bước bucket | instance, pod |
| Error ratio theo route | service, environment | route (và service nếu nhiều service) | instance, status code sau aggregation |
| Scrape health theo target | job hoặc service | job, instance | Không gom mất target |

### 13.1. Lọc và nhóm là hai thao tác khác nhau

- **Filter:** chọn tập dữ liệu đầu vào, ví dụ environment="prod".
- **Group:** quyết định labels được giữ sau aggregation, ví dụ sum by(service).
- **Legend/display name:** quyết định người xem thấy tên nào.
- **Transformation:** có thể đổi cách trình bày dữ liệu sau query.

Một query có thể lọc service="checkout" rồi sum by(region) để trả một series mỗi region trong checkout. Nó không phải query “theo service” vì service đã bị lọc cố định và không còn là chiều phân nhóm.

### 13.2. Tránh bỏ scope khỏi title

Nếu query cố định environment="prod" nhưng title chỉ ghi “Requests/s”, hãy cân nhắc ghi “Checkout prod requests/s” hoặc hiển thị variables/scope rõ. Một panel không nên bắt người đọc phải mở Query editor mới biết dữ liệu đến từ đâu.

## 14. PromQL patterns thường dùng trong dashboard

### 14.1. Request rate toàn service

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Đơn vị: requests/s. Giữ service, cộng instances và các chiều không cần cho câu hỏi overview.

### 14.2. Request rate theo service và route

~~~promql
sum by (service, route) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Dùng khi muốn tìm route có traffic cao/thấp trong từng service. Cần route label đã chuẩn hóa để tránh cardinality từ raw path.

### 14.3. Error count/rate theo service

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
~~~

Đơn vị: errors/s, không phải error ratio.

### 14.4. Error ratio theo service

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Đơn vị ratio 0–1 trước khi format percent trong Grafana. Cần có traffic/mẫu số và xử lý No data.

### 14.5. CPU usage theo service

Giả sử metric container CPU counter có labels service/namespace/pod:

~~~promql
sum by (service) (
  rate(container_cpu_usage_seconds_total{
    environment="prod"
  }[5m])
)
~~~

Diễn giải đơn vị cần dựa vào metric exporter. Kết quả tổng theo service thường gần với số core đang sử dụng nếu metric là CPU seconds counter theo container và không cộng trùng parent/child cgroups. Kiểm tra exporter/schema để tránh double count.

### 14.6. Memory usage theo service

Nếu container_memory_working_set_bytes là gauge:

~~~promql
sum by (service) (
  container_memory_working_set_bytes{
    environment="prod"
  }
)
~~~

Đơn vị bytes. Chỉ cộng các container thực sự thuộc service và không đếm trùng các cấp container/cgroup.

### 14.7. Scrape health theo service

Nếu metric up có label service:

~~~promql
min by (service) (
  up{environment="prod"}
)
~~~

min trả 0 nếu có ít nhất một target hiện diện trong vector có giá trị 0, và 1 khi mọi series hiện diện trong nhóm có giá trị 1. Nếu target biến mất hoàn toàn khỏi vector, phép min không thể biết target mong đợi đã mất; ngay cả khi các target còn lại đều up=1, kết quả có thể vẫn là 1. Cần đối chiếu target discovery hoặc nguồn inventory độc lập. min không phải business health.

### 14.8. Top 5 services theo request rate

~~~promql
topk(
  5,
  sum by (service) (
    rate(http_requests_total{
      environment="prod"
    }[5m])
  )
)
~~~

Top 5 được xếp theo requests/s tại mỗi evaluation time. Với Range query, tập Top 5 có thể thay đổi theo từng mốc; tổng số series xuất hiện trên toàn biểu đồ có thể nhiều hơn năm.

## 15. Grafana variables: chọn service mà không mất ngữ nghĩa labels

Variables giúp dùng lại dashboard cho nhiều service/region/environment. Query phải nội suy đúng theo kiểu chọn.

### 15.1. Query variable lấy service options

Một Classic Query variable Prometheus có thể dùng:

~~~text
label_values(http_requests_total, service)
~~~

Hoặc Query Builder/Label values tương ứng trong phiên bản Grafana đang dùng. Cần kiểm tra metric này có đại diện đủ services hay không; service chưa nhận request có thể chưa xuất hiện trong metric counter.

### 15.2. Dùng biến service trong PromQL

Ví dụ single-value:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
~~~

Khi variable có multi-value, dùng regex matcher với formatter phù hợp:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~"${service:regex}"
  }[5m])
)
~~~

SERVICE_REGEX là placeholder cho nội suy Grafana theo định dạng regex của variable service. Trong dashboard thực tế, chọn formatter được Grafana hỗ trợ và kiểm tra query sau nội suy bằng Query Inspector/Explore, đặc biệt khi bật Multi-value hoặc Include All.

### 15.3. Variable parent-child

Một chuỗi có thể là:

~~~text
environment → cluster → namespace → service → instance
~~~

Query con cần tham chiếu parent và giữ đúng label key của datasource. Đặt biến theo thứ tự cha trước con. Nếu đổi environment, hãy xác nhận cluster/service/instance options được làm mới và lựa chọn cũ không còn lọt vào panel.

### 15.4. Đừng dùng một biến để đại diện hai schema khác nhau

Prometheus có thể dùng service, Loki dùng service_name, Tempo dùng resource.service.name. Có thể dùng một biến logic service ở dashboard, nhưng phải ánh xạ sang đúng field cho từng datasource. Không chèn cùng một đoạn matcher PromQL vào LogQL/TraceQL một cách máy móc.

## 16. Legend, display name và nhãn sau truy vấn

Query trả đúng labels nhưng dashboard vẫn có thể làm người xem hiểu sai nếu legend hoặc Table bỏ mất chiều phân nhóm.

### 16.1. Legend nên thể hiện labels quan trọng

Với query:

~~~promql
sum by (service, region) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Legend nên chứa cả service và region, ví dụ theo format được panel/version hỗ trợ:

~~~text
{{service}} / {{region}}
~~~

Nếu chỉ hiển thị service, hai region có thể có hai đường cùng tên checkout; người xem không biết đường nào thuộc vùng nào.

### 16.2. Table cần có cột group key

Khi đổi query thành Table, phải giữ field/label dùng làm định danh nhóm:

- service;
- region;
- version hoặc route khi cần.

Không chỉ giữ một cột Value rồi đặt tiêu đề “Requests by service”. Cần cột service để người xem truy ngược.

### 16.3. Đặt display name không thay label dữ liệu

Display name có thể đổi tên hiển thị của field/series, nhưng không tự sửa nhãn nguồn hoặc semantics của query. Nếu legend hiển thị “Checkout” trong khi series là service="checkout-v2", cần giải thích mapping hoặc sửa instrumentation/alias có chủ đích.

### 16.4. Không bỏ labels quá sớm

Nếu một transformation Organize fields ẩn cột service trước khi join với query errors, bước Join by field sau đó không còn khóa ghép. Giữ labels định danh đến khi hoàn thành các phép join/group, rồi mới ẩn cột phụ.

## 17. Transformations: giữ cùng một khóa nhóm khi kết hợp query

Grafana transformations xử lý kết quả query ở phía Grafana. Chúng hữu ích cho việc trình bày nhưng không thay thế định nghĩa aggregation đúng ở Prometheus.

### 17.1. Ví dụ hai queries cùng group key

- Query A: request rate theo service.
- Query B: 5xx rate theo service.

Sau query, Table cần ghép theo field service, không ghép theo thứ tự dòng.

~~~text
Query A: service | requests_per_second
Query B: service | errors_per_second
                  ↓
             Join by field: service
                  ↓
Table: service | requests/s | errors/s
~~~

Nếu query A sắp alphabetically còn query B sắp theo error rate, ghép theo row position có thể ghép nhầm service.

### 17.2. Group by và Reduce

- **Group by** ở transformation có thể nhóm các rows theo fields trong kết quả.
- **Reduce** có thể rút gọn một chuỗi về Last/Mean/Min/Max tùy lựa chọn.
- **Organize fields** có thể đổi tên, sắp xếp hoặc ẩn field.
- **Join by field** ghép các frames theo khóa.

Tên và cách hiển thị transformation có thể khác theo phiên bản. Luôn kiểm tra frame output sau từng bước.

### 17.3. Query aggregation và transformation aggregation khác nhau

| Tầng | Ví dụ | Tác động |
|---|---|---|
| PromQL | sum by(service)(rate(...)) | Backend trả vector đã được tổng hợp |
| Grafana Reduce | Last/Mean/Max | Rút gọn dữ liệu trả về theo cấu hình |
| Grafana Group by | Group rows theo field | Xử lý frame phía Grafana |
| Organize fields | Ẩn pod, giữ service | Chỉ đổi cách trình bày |

Nếu backend có thể tổng hợp đúng theo service, thường nên làm tại PromQL để giảm số series/points gửi tới Grafana. Nhưng vẫn cần giữ dữ liệu chi tiết ở Explore hoặc dashboard drill-down khi điều tra instance.

### 17.4. Kiểm tra frame sau transformations

Trước khi publish:

1. Mở tab/inspection output của transformations.
2. Kiểm tra còn service và các dimensions cần thiết không.
3. Kiểm tra số rows có khớp số nhóm kỳ vọng không.
4. So giá trị với query trực tiếp trong Explore.
5. Thử khi một query không có series hoặc thiếu một service.
6. Xác minh join không tạo hàng trùng hoặc ghép nhầm.

## 18. Vector labels, label_replace và chuẩn hóa dữ liệu

Đôi khi dữ liệu lịch sử dùng label key khác nhau hoặc cần tạo nhãn trình bày tạm thời. PromQL có hàm label_replace() để tạo/sửa label dựa trên regex.

Ví dụ minh họa:

~~~promql
label_replace(
  up{job=~".+"},
  "service",
  "$1",
  "job",
  "(.*)"
)
~~~

Query trên tạo label service từ giá trị job. Chỉ phù hợp nếu quy ước của hệ thống xác nhận job chính là service identity trong tập dữ liệu đó. Nếu một job chứa nhiều services, phép đổi tên này tạo danh tính sai.

label_replace() có thể giúp tương thích tạm thời hoặc kiểm tra, nhưng không thay thế chuẩn hóa instrumentation/relabeling ở nguồn. Nếu dashboard nào cũng phải đoán service từ job, cần cải thiện schema.

## 19. Liên kết mức gom Prometheus với Loki và Tempo

Một panel Prometheus hiển thị 5xx theo service/region. Người điều tra muốn mở Loki/Tempo đúng service và thời gian.

### 19.1. Ánh xạ schema trước khi tạo link

| Dimension | Prometheus | Loki | Tempo |
|---|---|---|---|
| Service | service | service_name | resource.service.name |
| Region | region | region | cloud.region hoặc attribute thực |
| Environment | environment | env | deployment.environment hoặc field thực |
| Version | version | version | service.version |
| Pod | pod | pod | Resource attribute tương ứng nếu có |

Không phải mọi nguồn đều có đủ dimensions. Nếu thiếu region trong Tempo, link có thể lọc service/time nhưng không thể lọc region một cách đáng tin.

### 19.2. Prometheus query

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
~~~

### 19.3. Loki query

Giả sử stream labels thực là service_name, env, region:

~~~logql
{service_name="checkout", env="prod", region="ap-southeast-1"}
| json
| level="error"
~~~

Đây là logs có level error, không tự tương đương với số request 5xx. Một request có thể phát nhiều logs hoặc không ghi log.

### 19.4. Tempo TraceQL

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Nếu Tempo có resource attribute region/version, có thể thêm filter phù hợp cú pháp TraceQL của phiên bản. Kiểm tra Explore trước khi cấu hình data link.

### 19.5. Giữ time range và quyền

Data link/correlation nên mang:

- service;
- region/environment khi nguồn đích hỗ trợ;
- time range quanh spike;
- trace ID nếu có;
- datasource đích đúng.

Nếu link mở No data, kiểm tra label mapping, time range, permissions và ingestion delay trước khi kết luận không có logs/traces.

## 20. Phân biệt tổng hợp đúng với đếm trùng

Một query sum by(service) chỉ có ý nghĩa khi các chuỗi đầu vào đại diện cho các phần dữ liệu rời nhau hoặc các phần đóng góp cần cộng.

Các lỗi thường gặp:

- Cùng một request được instrument ở cả gateway và ứng dụng, rồi cộng hai metric thành tổng request duy nhất.
- Container metrics có cả cgroup parent và child, cộng cả hai gây double count.
- Hai scrape jobs thu cùng endpoint và được cộng lại.
- Replica/shard labels chưa được xử lý đúng.
- Histogram bucket từ cùng một nguồn bị cộng lặp qua remote-write/HA replicas nếu deduplication không được cấu hình đúng.

### 20.1. Kiểm tra nguồn series

Trước khi sum:

1. Xác định metric được phát ở tầng nào: ingress, gateway, app, client hay exporter.
2. Kiểm tra các labels phân biệt replicas, cluster, job và instance.
3. Xác minh các chuỗi có phải bản sao cùng dữ liệu không.
4. So tổng ở query hẹp với dashboard/nguồn đối chiếu đã được xác nhận.
5. Nếu dùng HA Prometheus/remote write, hiểu cơ chế deduplication của backend.

### 20.2. Tổng hai metric khác tên không tự tạo ra một tổng hợp hợp lệ

Ví dụ gateway_http_requests_total và app_http_requests_total có thể cùng đếm một request ở hai tầng. Cộng hai metric để tạo “total requests” có thể đếm mỗi request hai lần. Hãy chọn một định nghĩa chuẩn hoặc trình bày hai tầng riêng.

## 21. Lỗi thường gặp khi giữ nhãn và mức gom

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
|---|---|---|
| Mọi service thành một đường | Dùng sum(...), mất label service | Dùng sum by(service) nếu cần phân service |
| Một service xuất hiện hàng trăm đường | Giữ pod, instance, route không cần | Chọn lại labels trong by(...) |
| Service đổi tên sau deploy | Dùng version làm service identity | Giữ service ổn định, version là label riêng |
| Job dropdown không tương ứng service | Nhầm job với service | Kiểm tra instrumentation/relabeling |
| Tỷ lệ lỗi theo service quá cao/thấp | Tử/mẫu khác grouping hoặc scope | Chuẩn hóa cùng by(...) |
| Trung bình p95 sai | Average các quantiles riêng | Tổng hợp histogram buckets rồi tính quantile |
| CPU tổng tăng gấp đôi | Parent/child cgroup hoặc scrape trùng | Kiểm tra series nguồn và labels |
| Query count bị gọi là request count | count đếm series | Đặt tên đúng và dùng counter cho request |
| Service không có traffic biến mất khỏi dropdown | Variable lấy từ request metric | Dùng inventory/discovery metric thích hợp |
| Series không có service label bị gộp lẫn | Không kiểm tra service="" | Theo dõi nhóm thiếu label riêng |
| Multi-value trả No data | Dùng = thay vì =~, hoặc escape sai | Dùng matcher/formatter đúng |
| Legend trùng tên | Bỏ region/version khi đặt display name | Hiện đủ dimensions quan trọng |
| Join ghép sai service | Ghép theo row position | Join by field service |
| without(instance) vẫn tách theo route | Các labels khác còn được giữ | Dùng by(...) allowlist nếu cần |
| Query chậm sau khi thêm labels | Cardinality tăng | Bỏ ID/raw path, tổng hợp sớm |
| Logs/Tempo không khớp service | Schema labels khác | Ánh xạ từng datasource |
| Ratio trống bị tô xanh | No data/0 traffic không được xử lý | Hiện freshness, traffic và Unknown |
| Tổng request lớn bất thường | Đếm hai tầng hoặc HA replicas | Xác minh nguồn và dedup |
| p95 panel thiếu kết quả | Bỏ label le trong aggregation | Giữ le khi xử lý classic histogram |
| Bảng chỉ có Value | Đã ẩn group key quá sớm | Giữ service/region tới cuối transform |

## 22. Bài lab: xây dashboard request rate và error ratio theo service

### 22.1. Điều kiện

Có Grafana kết nối Prometheus. Ưu tiên metric ứng dụng có counter request và labels đã xác minh. Nếu lab chỉ có up, có thể thực hành grouping theo job/instance, nhưng không giả vờ đó là business request rate.

Không tạo metrics production hoặc chỉnh instrumentation ngoài quyền của bài.

### 22.2. Bước A — Khám phá labels

Trong Explore:

~~~promql
up
~~~

Ghi job, instance và các labels thực tế. Nếu có http_requests_total, kiểm tra:

~~~promql
http_requests_total
~~~

Ghi các labels: service, environment, region, status_code, version nếu tồn tại.

### 22.3. Bước B — Xác định service identity

Trả lời:

- service có tồn tại không?
- Nó có ổn định giữa các pods và versions không?
- Có nhiều jobs cho cùng service không?
- Có series service="" không?
- Có raw URL/ID làm tăng cardinality không?

Nếu không có label service, ghi dependency thiếu và dùng một chiều đã xác minh (ví dụ job) cho bài tập grouping; nêu rõ giới hạn.

### 22.4. Bước C — Query tổng theo service

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Kiểm tra:

- Mỗi series output có label service.
- Instance/pod không còn tách đường.
- Unit là requests/s.
- Tổng các service khớp với query tổng toàn production trong cùng scope, nếu tất cả series đã được phân nhóm đầy đủ.

### 22.5. Bước D — Query theo service và region

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

So số series và giải thích vì sao nhiều hơn query B. Kiểm tra labels region có đầy đủ hay có nhóm thiếu nhãn.

### 22.6. Bước E — Tính error ratio

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Đặt cạnh RPS. Kiểm tra hai vế giữ cùng service và scope. Nếu không có lỗi trong data, kết quả có thể trống thay vì 0; xác minh metric schema trước khi zero-fill.

### 22.7. Bước F — Tạo panel và legend

1. Panel Time series cho RPS theo service.
2. Panel Table cho service, request rate, 5xx rate và error ratio.
3. Legend chứa service; nếu group theo region thì chứa cả service và region.
4. Unit percent/requests per second đúng.
5. Data links sang Explore khi nguồn hỗ trợ.
6. Không ẩn group key trước khi hoàn thành joins.

### 22.8. Bước G — Thử by và without

Chạy hai biểu thức:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

~~~promql
sum without (instance, pod) (
  rate(http_requests_total[5m])
)
~~~

So labels output và số series. Giải thích các labels nào còn lại trong query thứ hai. Nếu metric lab không có các labels này, ghi kết quả thực thay vì giả định.

### 22.9. Bước H — Kiểm tra counter reset

Nếu có một series counter đã reset trong lịch sử, dùng Range query để xem rate() theo từng instance trước và sau reset. Không cố restart service production để tạo reset. So sánh cách tổng rate từng instance rồi sum với cách cộng counter thô rồi rate; giải thích vì sao cách thứ hai không phù hợp.

### 22.10. Bước I — Đối chiếu

Tại cùng time range, scope và evaluation:

- Query tổng RPS toàn production.
- Query RPS theo service.
- Cộng các service đã phân nhóm.
- Kiểm tra nhóm service thiếu label.
- Giải thích mọi sai khác do lọc, dữ liệu thiếu, double count hoặc metric coverage.

**Không đánh dấu đạt nếu chưa xác minh nhóm dữ liệu có bị bỏ khỏi tổng hay không.**

## 23. Case study: dashboard báo checkout tăng gấp đôi traffic

### 23.1. Hiện tượng

Sau rollout, panel “Requests/s by service” báo checkout tăng từ 100 lên 200. Người trực nghi traffic thực sự tăng gấp đôi.

Query ban đầu:

~~~promql
sum without (pod) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
~~~

Metric mới được thêm labels version, route và status_code. Vì query dùng without(pod) nên các labels này tiếp tục phân tách output. Panel Table có nhiều dòng, và người xem cộng nhầm các rows đã tổng hợp ở một tầng khác; một số series cũng được scrape từ hai jobs.

### 23.2. Trình tự kiểm tra

1. Mở Explore và xem toàn bộ labels của metric.
2. Xác định có duplicate scrape jobs hay không.
3. Xác nhận metric được đếm ở gateway hay application; có đang cộng hai tầng không.
4. Thử sum by(service) để tạo một chuỗi theo service.
5. So với query rate theo từng instance trước khi sum.
6. So cùng time range với một nguồn đối chiếu độc lập đã được xác nhận.
7. Kiểm tra variables có đang chọn cùng environment/cluster trước và sau rollout không.

### 23.3. Query rõ ràng hơn

Nếu mục tiêu là tổng request rate checkout trong production:

~~~promql
sum(
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
~~~

Nếu mục tiêu là so traffic theo version:

~~~promql
sum by (version) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
~~~

Query thứ nhất cho một tổng; query thứ hai giữ version. Cả hai vẫn cần kiểm tra duplicate series và metric source.

### 23.4. Bài học

- without(pod) không có nghĩa “chỉ theo service”; mọi labels khác có thể còn lại.
- Thêm labels có thể thay đổi số series và kết quả grouping.
- Một con số tăng có thể là traffic thực, double scrape, đổi instrumentation hoặc đổi scope.
- Legend/Table cần cho thấy dimensions còn lại.
- Trước khi báo incident traffic spike, phải xác minh định nghĩa metric và nguồn scrape.

## 24. Bài tập tự đánh giá

### Bài tập A — Chọn labels giữ lại

Với các câu hỏi sau, viết tập labels output phù hợp:

1. Tổng RPS toàn production.
2. RPS mỗi service.
3. RPS mỗi service và region.
4. CPU mỗi pod trong namespace.
5. p95 mỗi service và version.
6. 5xx ratio theo route trong checkout.

Nêu labels cần lọc và labels cần giữ riêng.

### Bài tập B — Giải thích by và without

Đầu vào có labels service, region, instance, pod, route, status_code.

- sum by(service) giữ lại những gì?
- sum without(instance,pod) giữ lại những gì?
- Query nào ổn định hơn nếu instrumentation thêm label version vào tuần tới?
- Trường hợp nào without lại tiện hơn?

### Bài tập C — Rate và reset

Ba instances của service có counter lần lượt tăng bình thường, một instance restart và counter reset. Vì sao sum(rate(counter[5m])) xử lý đúng hơn việc rate trên tổng counter đã cộng? Mô tả dữ liệu cần quan sát để xác minh.

### Bài tập D — Error ratio

Hai pods có 1.000 requests/10 errors và 10 requests/5 errors. Tính:

1. Ratio từng pod.
2. Trung bình số học của hai ratios.
3. Ratio toàn service bằng tổng errors chia tổng requests.

Giải thích tại sao đáp án 2 không đại diện service.

**Đáp án:** 1%, 50%; trung bình 25,5%; ratio toàn service 15/1.010 ≈ 1,485%.

### Bài tập E — Histogram

Một query p95 theo service trả trống sau khi người học sửa sum by(le,service) thành sum by(service). Giải thích vai trò label le và cách phục hồi query đúng cho classic histogram.

### Bài tập F — Join hai query trong Grafana

Query A sắp service theo alphabet, Query B sắp theo error rate. Người học Join by row order và thấy checkout nhận số lỗi của payment. Vì sao xảy ra? Hãy sửa bằng Join by field service và kiểm tra missing rows.

### Bài tập G — Cardinality

Metric route có label raw path /users/1001, /users/1002, /users/1003. Hãy giải thích tác động đến series count và đề xuất route template. Nêu vì sao không nên đưa trace_id/user_id vào metric labels.

### Bài tập H — Service và job

Một Prometheus job kubernetes-pods chứa pods của 20 services. Vì sao sum by(job) không thể thay cho sum by(service) trong dashboard service overview? Cần instrumentation/relabeling nào để có service identity đúng?

### Bài tập I — Labels thiếu

Query http_requests_total{service=""} trả một số series. Điều đó có thể cho biết gì? Vì sao không nên gán chúng vào service tên unknown trong mọi phép tổng mà không có panel theo dõi instrumentation quality?

### Bài tập J — Cross-signal

Prometheus giữ service, Loki dùng service_name, Tempo dùng resource.service.name. Hãy thiết kế data link từ panel 5xx tới logs/traces và liệt kê các điều kiện để link giữ đúng scope/time range.

### Bài tập K — Kiểm chứng tăng traffic gấp đôi

Dựa trên case study, đưa ra ít nhất năm giả thuyết khác nhau và một query/kiểm tra cho từng giả thuyết: duplicate scrape, đổi version, thay labels, scope variables, metric source ở gateway/app, counter reset hoặc thay đổi traffic thật.

## 25. Checklist nghiệm thu query và dashboard theo service

- [ ] Đã xác minh metric và labels thực trong Explore.
- [ ] service đại diện service logic ổn định; không nhầm với job, instance hoặc pod.
- [ ] Các labels environment, cluster, namespace, region, version được hiểu rõ.
- [ ] Đã xác định câu hỏi và mức gom cần thiết trước khi viết query.
- [ ] by(...) giữ đúng allowlist labels của output.
- [ ] without(...) được dùng có chủ đích và đã kiểm tra các labels còn lại.
- [ ] Counter dùng rate()/increase() trên từng series trước khi sum.
- [ ] Unit của rate và increase được ghi đúng.
- [ ] Error ratio có tử/mẫu cùng grouping và cùng scope.
- [ ] Không lấy trung bình các ratios instance để đại diện service khi traffic khác nhau.
- [ ] Histogram classic giữ le trong aggregation trước histogram_quantile.
- [ ] Không lấy trung bình các p95/p99 riêng để tạo percentile tổng.
- [ ] count được diễn giải là số series, không phải request count.
- [ ] avg, min, max, sum phù hợp semantics của metric.
- [ ] Vector matching và labels giữa hai vế arithmetic đã được xác minh.
- [ ] Missing/empty service labels được kiểm tra riêng.
- [ ] Không có labels cardinality cao như user_id, trace_id, raw URL trong metrics.
- [ ] Không cộng trùng gateway/app, cgroup parent/child hoặc HA replicas.
- [ ] Legend/Table giữ các group keys cần thiết để nhận diện series.
- [ ] Transformations join theo field labels, không theo vị trí dòng.
- [ ] Variables single/multi/All dùng đúng matcher và formatter.
- [ ] Data links Prometheus/Loki/Tempo ánh xạ đúng schema từng nguồn.
- [ ] No data, zero traffic, stale sample và query error được phân biệt.
- [ ] Query Inspector/Explore xác nhận scope, labels và kết quả.
- [ ] Có phép đối chiếu tổng theo cùng time range và filters.
- [ ] Có đường drill-down từ service tới region/route/instance khi cần.
- [ ] Title, description và unit nêu rõ metric, service scope và cửa sổ.

## 26. Ghi nhớ

**Labels xác định nhóm nào đang được đo; aggregation quyết định nhóm nào còn lại sau query.** Một dashboard Prometheus đáng tin phải giữ service identity ổn định, phân biệt service với job/instance/pod, và chọn by(...) hoặc without(...) theo câu hỏi cụ thể.

Với counter, hãy tính rate()/increase() trên từng chuỗi trước khi cộng. Với error ratio, tổng hợp tử số và mẫu số theo cùng labels. Với classic histogram, giữ le rồi mới tính percentile. Trong Grafana, giữ group key qua legend, Table và transformations; join theo label chứ không theo thứ tự dòng. Cuối cùng, kiểm tra labels thiếu, cardinality, scrape trùng và schema Prometheus–Loki–Tempo. **Con số tổng chỉ có ý nghĩa khi người xem biết nó đã gộp những gì và vẫn có thể truy ngược tới service/region/route cần điều tra.**
