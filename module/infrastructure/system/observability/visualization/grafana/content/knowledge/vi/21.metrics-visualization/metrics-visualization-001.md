# Chọn metric theo câu hỏi vận hành và hợp đồng đo đạc

## 1. Mục tiêu bài học

Trong chương **Hiển thị metric** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana giúp truy vấn và trực quan hóa metrics từ Prometheus hoặc nguồn tương thích, rồi kết nối kết quả với logs của Loki và traces của Tempo để phân tích sự cố. Chất lượng dashboard bắt đầu từ một quyết định trước cả việc chọn Stat, Time series hay Heatmap: **metric nào thực sự trả lời câu hỏi vận hành?**

Một dashboard có thể có hàng chục đường biểu đồ nhưng vẫn không giúp người trực trả lời “dịch vụ có đang phục vụ request thành công không?”, “độ trễ của người dùng tăng từ lúc nào?” hoặc “hệ thống đang nghẽn ở tài nguyên nào?”. Nguyên nhân thường là metric được chọn theo tên quen thuộc, theo những gì exporter tình cờ cung cấp, hoặc theo khả năng vẽ của Grafana, thay vì theo **định nghĩa đo đạc có thể kiểm chứng**.

Sau bài học, người học có thể:

1. Chuyển câu hỏi vận hành thành một hoặc nhiều đại lượng cần đo.
2. Xác định **measurement contract** (hợp đồng đo đạc): đối tượng, sự kiện, population, đơn vị, loại metric, nhãn, phạm vi thời gian, phép tổng hợp và độ mới.
3. Phân biệt Counter, Gauge, Histogram và Summary trong mô hình metric Prometheus.
4. Chọn metric theo các câu hỏi **RED** (Rate, Errors, Duration) và **USE** (Utilization, Saturation, Errors), đồng thời hiểu giới hạn của từng khung.
5. Chọn đúng counter rate, error ratio, histogram buckets, quantile, gauge và phép tổng hợp trong PromQL.
6. Tránh các sai lầm như cộng các p95, lấy rate của gauge, trộn nhiều tenant, so hai metric khác population hoặc biến No data thành 0.
7. Kiểm tra metric và labels trong Grafana Explore, chọn visualization/Unit phù hợp và xác minh kết quả với logs/traces.
8. Thiết kế một danh mục metric nhỏ, rõ ý nghĩa, đủ phục vụ câu hỏi vận hành và có thể bảo trì.

> **Phạm vi ví dụ:** tên metric, labels và giá trị trong bài là minh họa, không khẳng định đã tồn tại trong môi trường người học. Truy vấn chỉ có kết quả nếu ứng dụng/exporter đã instrument và Prometheus hoặc nguồn tương thích đã scrape/ingest dữ liệu. Cần thay tên theo metric thực tế trước khi dùng.

## 2. Bắt đầu bằng câu hỏi vận hành, không bắt đầu bằng tên metric

Trước khi mở Grafana, viết câu hỏi mà người dùng cần trả lời. Một câu hỏi tốt xác định được **đối tượng**, **đại lượng**, **phạm vi** và **quyết định** cần đưa ra.

| Câu hỏi vận hành | Đại lượng cần đo | Metric hoặc phép tính phù hợp |
|---|---|---|
| Có bao nhiêu request đang được xử lý? | Lưu lượng theo thời gian | Counter request → rate |
| Bao nhiêu request thất bại? | Số lỗi hoặc tỷ lệ lỗi | Counter theo status code |
| Người dùng đang chờ bao lâu? | Phân bố thời gian xử lý | Histogram duration |
| Service có bị quá tải không? | CPU, memory, queue, connection pool | Gauge và saturation metrics |
| Có instance nào ngừng scrape? | Trạng thái thu thập | Metric up hoặc health tương ứng |
| Queue có đang tích tụ? | Độ sâu queue và tốc độ xử lý | Gauge queue depth, counter enqueue/dequeue |
| Bản deploy mới có làm xấu trải nghiệm? | Latency, errors, traffic theo version | Histogram/counters với nhãn release có kiểm soát |
| Dependency nào gây chậm? | Duration theo downstream/span | Histogram theo dependency hoặc trace spans |

**Ví dụ:** câu hỏi “checkout có chậm không?” còn quá rộng. Có thể tách thành:

- p95 latency của HTTP request trong production có vượt mục tiêu không?
- p95 tăng ở route nào, trong cửa sổ nào?
- Lưu lượng có tăng cùng thời điểm không?
- HTTP 5xx có tăng không?
- CPU, queue hoặc downstream latency có dấu hiệu bão hòa không?

Những câu hỏi này cần **nhiều metric có quan hệ rõ**, không phải một metric “performance” chung chung.

### 2.1. Từ câu hỏi tới dashboard

~~~mermaid
flowchart TD
    Q[Câu hỏi vận hành] --> O[Đối tượng và population]
    O --> M[Chọn đại lượng và metric type]
    M --> C[Measurement contract<br/>unit, labels, window, aggregation]
    C --> P[PromQL / query nguồn]
    P --> V[Grafana visualization + Unit]
    V --> X[Kiểm chứng Explore, logs, traces]
    X --> D[Quyết định vận hành có căn cứ]
~~~

Nếu không thể giải thích metric đếm **cái gì**, đo **ai**, trong **khoảng nào** và có đơn vị gì, chưa nên đưa nó thành KPI nổi bật trên dashboard.

## 3. Measurement contract: hợp đồng đo đạc

Hai metric có tên gần giống nhau không nhất thiết có thể so sánh hoặc chia cho nhau. Trước khi dùng một metric, ghi lại hợp đồng đo đạc tối thiểu.

### 3.1. Những thành phần cần xác định

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Entity / Scope** | Đang đo ứng dụng, service, instance, route hay dependency nào? | service=checkout, environment=prod |
| **Event / State** | Đếm sự kiện hay đo trạng thái tại một thời điểm? | Request hoàn tất / số kết nối đang mở |
| **Population** | Những đối tượng nào được tính vào mẫu số? | HTTP requests đã nhận tại middleware |
| **Unit** | Đơn vị vật lý/đếm là gì? | requests, requests/s, seconds, bytes, cores |
| **Metric type** | Counter, Gauge, Histogram hay Summary? | Counter request; Histogram duration |
| **Temporality** | Giá trị tích lũy, delta hay snapshot? | Counter tăng từ lúc process khởi động |
| **Labels / Dimensions** | Có thể phân nhóm theo chiều nào? | service, environment, route |
| **Aggregation** | Có thể sum, avg, max hay cần histogram merge? | Sum request rate theo service |
| **Time window / Step** | Phép tính dùng cửa sổ và bước đánh giá nào? | rate(...[5m]), step 1m |
| **Freshness** | Dữ liệu trễ bao lâu, có scrape đều không? | scrape interval 15s |
| **Missing data** | Không có series nghĩa là 0, chưa instrument hay scrape lỗi? | No data cần kiểm tra up |
| **Owner / Source** | Ai tạo metric và nguồn nào cung cấp? | Nhóm ứng dụng / Prometheus |

### 3.2. Ví dụ hợp đồng cho HTTP request

| Thuộc tính | Định nghĩa minh họa |
|---|---|
| Tên | `http_requests_total` |
| Mô tả | Tổng số HTTP requests hoàn tất được ứng dụng ghi nhận |
| Type | Counter |
| Unit | requests |
| Population | Request đi qua middleware; không gồm request bị từ chối trước middleware |
| Labels | service, environment, method, route, code |
| Không dùng label | user_id, raw URL, request ID, token |
| Rate query | rate(...[5m]) |
| Error definition | code thuộc nhóm HTTP 5xx |
| Mẫu số error ratio | Tất cả HTTP requests trong cùng population và window |
| Owner | Nhóm ứng dụng |

Hợp đồng này giúp người viết dashboard hiểu vì sao **số request ở gateway** có thể khác **số request ở application**. Một request retry qua nhiều service có thể được đếm ở nhiều tầng; cộng các metric ấy thành “tổng request của hệ thống” có thể đếm trùng.

### 3.3. Tên metric và Unit

Prometheus thường khuyến nghị tên metric có hậu tố mô tả đơn vị hoặc ý nghĩa:

- `http_requests_total` — counter đếm requests.
- `http_request_duration_seconds` — histogram duration theo giây.
- `process_resident_memory_bytes` — memory theo byte.
- `node_cpu_seconds_total` — counter thời gian CPU theo giây.

Tên metric là một phần của hợp đồng, nhưng **không thay thế documentation**. Đừng suy ra một metric là counter chỉ vì tên có `_total` mà không kiểm tra loại và cách exporter tạo dữ liệu. Với OpenTelemetry, tên và quy ước chuyển đổi sang Prometheus có thể phụ thuộc SDK/collector/exporter; hãy đọc metadata và schema thực tế.

## 4. Chọn metric theo RED và USE

RED và USE là hai khung giúp rà soát những câu hỏi quan trọng. Chúng không phải danh sách metric bắt buộc, cũng không thay thế hợp đồng đo đạc.

### 4.1. RED cho service xử lý request

| Thành phần | Câu hỏi | Đại lượng | Metric minh họa |
|---|---|---|---|
| **Rate** | Có bao nhiêu request đi qua mỗi giây? | Request rate | rate(http_requests_total[5m]) |
| **Errors** | Bao nhiêu request thất bại? | Error count/rate/ratio | Counter có label status |
| **Duration** | Request mất bao lâu? | Latency distribution/quantile | http_request_duration_seconds_bucket |

RED phù hợp với API, web service và các thành phần xử lý request. Nhưng cần định nghĩa rõ “request” là request nhận vào, request hoàn tất, request retry hay request được phục vụ thành công.

### 4.2. USE cho tài nguyên và hàng đợi

| Thành phần | Câu hỏi | Đại lượng | Metric minh họa |
|---|---|---|---|
| **Utilization** | Tài nguyên đang được dùng bao nhiêu? | CPU utilization, memory usage, pool usage | Gauge hoặc tỷ lệ tính toán |
| **Saturation** | Có nhu cầu vượt năng lực hoặc phải chờ không? | Queue depth, throttling, pending work | Gauge/counter |
| **Errors** | Tài nguyên hoặc thao tác có lỗi không? | Disk errors, connection failures | Counter/Gauge theo định nghĩa |

USE phù hợp với node, disk, network, thread pool, connection pool và queue. Một CPU utilization thấp không chứng minh service không bị nghẽn: có thể thread đang chờ database, lock hoặc giới hạn connection.

### 4.3. Kết hợp RED và USE

- RED cho biết **người dùng đang trải nghiệm điều gì**.
- USE giúp tìm **tài nguyên hoặc hàng đợi nào có thể giải thích triệu chứng**.

Ví dụ p95 tăng và error rate tăng cùng lúc, nhưng CPU chỉ 20%. Khi đó cần kiểm tra queue depth, downstream duration, connection pool và logs; không nên kết luận hệ thống bình thường chỉ vì CPU thấp.

## 5. Chọn đúng metric type

Prometheus có bốn metric types phổ biến trong mô hình instrumentation: **Counter, Gauge, Histogram, Summary**. Metric type quyết định phép tính hợp lý trong PromQL.

### 5.1. Counter — số tích lũy chỉ tăng

Counter biểu diễn một tổng tích lũy chỉ tăng, ngoại trừ reset khi process khởi động lại hoặc counter được khởi tạo lại.

~~~promql
http_requests_total
process_cpu_seconds_total
http_errors_total
~~~

**Câu hỏi phù hợp:** có bao nhiêu sự kiện đã xảy ra, tốc độ sự kiện đang tăng thế nào?

Với counter, thường dùng:

~~~promql
rate(http_requests_total[5m])
~~~

để ước lượng **số sự kiện mỗi giây** trong cửa sổ 5 phút, hoặc:

~~~promql
increase(http_requests_total[1h])
~~~

để ước lượng **số sự kiện tăng thêm trong một giờ**. `rate()` và `increase()` xử lý counter reset phù hợp hơn so với lấy hiệu hai điểm thô.

**Không dùng** `rate()` cho một Gauge như số kết nối hiện tại. Cũng không dùng counter tích lũy trực tiếp làm “số request trong 5 phút”: counter có thể tăng từ lúc process bắt đầu và tiếp tục giữ giá trị lớn.

### 5.2. Gauge — giá trị có thể tăng và giảm

Gauge là giá trị tại thời điểm quan sát, có thể tăng hoặc giảm:

~~~promql
process_resident_memory_bytes
node_memory_MemAvailable_bytes
http_active_requests
queue_depth
~~~

**Câu hỏi phù hợp:** hiện đang có bao nhiêu kết nối, memory còn bao nhiêu, queue đang dài bao nhiêu?

Có thể dùng:

~~~promql
max_over_time(queue_depth[15m])
~~~

để tìm queue depth lớn nhất trong 15 phút, hoặc:

~~~promql
avg_over_time(process_resident_memory_bytes[5m])
~~~

để xem giá trị trung bình theo cửa sổ. Chọn phép tổng hợp theo câu hỏi; không lấy `rate(queue_depth[5m])` rồi gọi kết quả là queue depth.

### 5.3. Histogram — phân bố các quan sát

Histogram ghi nhận các quan sát vào các bucket và thường có tổng quan sát (`_count`) cùng tổng giá trị (`_sum`). Classic Prometheus histogram thường có series `_bucket` với label `le`, trong đó các bucket là **lũy tích**.

Ví dụ metric:

~~~text
http_request_duration_seconds_bucket{le="0.1"}
http_request_duration_seconds_bucket{le="0.3"}
http_request_duration_seconds_bucket{le="1"}
http_request_duration_seconds_bucket{le="+Inf"}
http_request_duration_seconds_sum
http_request_duration_seconds_count
~~~

Histogram phù hợp khi cần:

- p50/p90/p95/p99 trên population có thể gộp.
- Phân bố latency theo thời gian bằng Heatmap.
- Tỷ lệ quan sát dưới một ngưỡng SLO.
- So sánh phân bố giữa service/version, nếu bucket schema tương thích.

Với classic histogram, tính p95 ước lượng:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

`rate()` được áp dụng lên các bucket counter; giữ `le` trong phép tổng hợp để `histogram_quantile()` nhận được biên bucket. Kết quả có đơn vị giống metric gốc, ở ví dụ này là **seconds**.

### 5.4. Summary — quantiles được tính tại instrumentation

Summary thường xuất ra quantile đã tính ở phía client/instrumentation cùng `_sum` và `_count`. Ví dụ có thể có quantile 0.5, 0.9, 0.99. Quantile của Summary **không thể cộng hoặc gộp đúng cách qua nhiều instance** như histogram buckets.

Nếu muốn một p95 toàn service từ nhiều pod, classic/native histogram thường linh hoạt hơn. Nếu nguồn chỉ có Summary quantiles, cần hiểu phạm vi từng series và không lấy trung bình p95 của các pod.

### 5.5. Bảng chọn type

| Câu hỏi | Type nên xem xét | Phép tính thường dùng | Tránh |
|---|---|---|---|
| Tổng request đã xử lý | Counter | Giá trị counter hoặc increase() | Gọi counter thô là req/s |
| Request/giây | Counter | rate() | rate() trên Gauge |
| Số kết nối đang mở | Gauge | Giá trị hiện tại, max/avg over time | increase() như counter |
| Queue đang dài bao nhiêu | Gauge | Current/max/avg | Chỉ xem CPU |
| p95 latency gộp nhiều pod | Histogram | histogram_quantile() trên buckets đã sum đúng | Average p95 |
| p95 từng instance đã instrument | Summary/Histogram | Đọc quantile theo đúng scope | Cộng quantiles |

## 6. Xác định population: ai được tính vào metric?

Metric chỉ có ý nghĩa khi biết **mẫu đo**. Một hệ thống có thể xuất nhiều metric mang tên “requests” nhưng mỗi metric đo ở một điểm khác nhau.

| Nơi ghi nhận | Population có thể đo | Sai lầm khi so sánh |
|---|---|---|
| Load balancer | Request tới ingress, kể cả request không vào app | So trực tiếp với app requests đã qua middleware |
| API gateway | Request sau auth/routing | Bỏ qua request bị từ chối trước gateway |
| Application handler | Request vào handler | Không tính lỗi ở proxy hoặc kết nối |
| Database client | Lượt gọi query/retry | Coi một query là một user request |
| Trace spans | Những spans được tạo và được sample | Coi sample traces là toàn bộ request population |

### 6.1. Mẫu số của error ratio phải khớp tử số

Tỷ lệ lỗi HTTP 5xx được tính:

\[
\text{5xx ratio} = \frac{\text{5xx requests}}{\text{all requests in the same population}}
\]

Nếu tử số là 5xx tại application nhưng mẫu số là tổng request ở gateway, tỷ lệ không còn là error ratio của cùng một population. Nếu một tầng retry request nhiều lần, việc cộng metrics giữa các tầng có thể đếm trùng.

**Quy tắc:** tử số và mẫu số phải có cùng scope, cùng filters quan trọng và cùng time window; chỉ khác điều kiện định nghĩa lỗi.

### 6.2. Route label cần ổn định

Label route nên là route template như `/orders/{order_id}`, không phải URL thô như `/orders/948372`. URL chứa ID động tạo rất nhiều series và làm metric cardinality tăng nhanh.

Tránh label chứa user ID, email, session ID, request ID, raw URL/query string, trace ID hoặc token. Những thông tin cần tìm kiếm theo từng request thường phù hợp với logs/traces, không phải labels metric có cardinality cao.

## 7. Labels: chiều phân tích phải hữu ích và có giới hạn

Labels cho phép phân nhóm và lọc series. Nhưng mỗi tổ hợp label tạo ra một time series riêng; thêm dimensions không giới hạn có thể làm cardinality tăng rất nhanh.

### 7.1. Bộ labels thực dụng

| Label | Mục đích | Quy tắc |
|---|---|---|
| service | Phân biệt service | Tên ổn định, không thay theo request |
| environment | Tách prod/staging/dev | Giá trị hữu hạn, chuẩn hóa |
| method | GET/POST/... | Tập hữu hạn |
| route | Endpoint template | Không dùng raw URL |
| code | HTTP status hoặc nhóm status | Chọn granularity cần thiết |
| region/cluster | Phạm vi triển khai | Có kiểm soát số lượng |
| version | So sánh release | Giữ quy ước và vòng đời labels rõ |

Không nhất thiết metric nào cũng cần tất cả labels. Ví dụ metric process memory có thể cần service/instance nhưng không cần method/route/code.

### 7.2. Cardinality tăng theo tích các giá trị

Nếu metric có 10 services, 3 environments, 5 methods, 80 route templates và 6 code groups, tổ hợp lý thuyết có thể lên tới:

\[
10 \times 3 \times 5 \times 80 \times 6 = 72{,}000
\]

series cho **một metric family** trước khi tính instance/region/replicas. Đây là phép nhân minh họa; số series thực tế phụ thuộc các tổ hợp xuất hiện.

Nếu thay route bằng raw URL hoặc thêm user_id, số series có thể tăng theo lượng request. Cardinality cao làm tốn bộ nhớ, index, ingest, query và dashboard.

### 7.3. Dùng labels để phân nhóm, logs/traces để đi sâu

Metric nên giúp trả lời “service/route nào có error rate cao?”. Khi đã xác định route hoặc service, dùng Loki để tìm log và Tempo để tìm trace theo context/ID. Không cố đưa mọi thuộc tính chi tiết vào label chỉ để filter dashboard.

## 8. Chọn phép tổng hợp theo ý nghĩa metric

Các phép `sum`, `avg`, `max`, `min`, `count` không thể thay thế cho nhau. Chúng trả lời những câu hỏi khác nhau.

| Phép tổng hợp | Câu hỏi phù hợp | Ví dụ | Rủi ro |
|---|---|---|---|
| sum | Tổng traffic/lỗi/bytes qua các instance | Tổng requests/s của service | Đếm trùng nếu mỗi tầng đo cùng event |
| avg | Giá trị trung bình của các instance | CPU trung bình | Che giấu một instance quá tải |
| max | Instance/bucket tệ nhất | Queue depth cao nhất | Không mô tả phần lớn hệ thống |
| min | Tài nguyên còn ít nhất | Memory available thấp nhất | Cần hiểu ý nghĩa min theo scope |
| count | Có bao nhiêu series/đối tượng | Số instance có metric | Không phải số event |

### 8.1. Rate theo service

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Trước hết áp dụng `rate()` cho từng counter series, sau đó cộng theo service. Đây là mẫu phổ biến để tổng hợp request rate qua các instances của một service.

### 8.2. Error ratio theo service

~~~promql
100 *
sum by (service) (
  rate(http_requests_total{environment="prod",code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Đơn vị kết quả là **percent 0–100** vì biểu thức nhân 100. Nếu muốn fraction 0–1 thì bỏ `100 *` và chọn unit phù hợp. Khi mẫu số bằng 0 hoặc không có series, kết quả có thể No data/NaN; không diễn giải tự động thành 0%.

### 8.3. Không lấy trung bình của các tỷ lệ nếu muốn tỷ lệ toàn population

Giả sử:

| Service | Requests | 5xx | Error ratio |
|---|---:|---:|---:|
| A | 9.900 | 99 | 1% |
| B | 100 | 10 | 10% |

Trung bình cộng hai tỷ lệ là **5,5%**, nhưng tỷ lệ gộp toàn requests là:

\[
\frac{99 + 10}{9{,}900 + 100} \times 100 \approx 1.10\%
\]

Nếu dashboard cần error ratio của toàn population, phải **chia tổng errors cho tổng requests**, không lấy avg các phần trăm từng service. Nếu câu hỏi là so sánh chất lượng từng service, giữ từng tỷ lệ riêng.

## 9. Chọn histogram và quantile theo câu hỏi latency

### 9.1. Mean không thay thế p95

Mean latency có thể bị kéo bởi một số request rất chậm, hoặc che giấu tail khi phần lớn request nhanh. p95 trả lời “95% quan sát nằm dưới ngưỡng ước lượng này”, còn p99 tập trung sâu hơn vào tail.

| Metric | Trả lời | Hạn chế |
|---|---|---|
| Mean/average | Mức trung bình | Không cho biết phân bố/tail |
| p50 | Trung vị | Có thể bỏ qua nhóm request chậm |
| p95 | Tail cao của phần lớn request | Độ chính xác phụ thuộc buckets/sample |
| p99 | Tail rất cao | Dễ nhiễu khi số mẫu thấp |
| Histogram | Hình dạng phân bố và tần suất | Cần thiết kế buckets và query đúng |

Không có quantile nào luôn đúng. API tương tác có thể cần p95/p99; batch job có thể cần duration theo job class và thời gian hoàn thành; hệ thống có lượng request rất thấp cần thận trọng khi diễn giải p99.

### 9.2. Classic histogram: tính quantile

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

Đây là p95 ước lượng của **toàn bộ population checkout trong phạm vi query**, gộp các series trước khi tính quantile. Đơn vị là seconds nếu histogram ghi seconds.

Để giữ p95 riêng từng route:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, route, le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

Chỉ giữ route nếu cardinality được kiểm soát và câu hỏi cần phân tích theo route.

### 9.3. Tỷ lệ request dưới ngưỡng

Nếu classic histogram có bucket biên 0,3 giây:

~~~promql
sum(
  rate(http_request_duration_seconds_bucket{
    service="checkout",
    le="0.3"
  }[5m])
)
/
sum(
  rate(http_request_duration_seconds_count{
    service="checkout"
  }[5m])
)
~~~

Biểu thức trả **fraction requests có duration ≤ 0,3 giây** trên cùng scope, nếu metric bucket/count tương ứng tồn tại. Nhân 100 nếu muốn phần trăm. Đây có thể là một SLI phù hợp nếu mục tiêu dịch vụ định nghĩa ngưỡng 300 ms; ngưỡng phải xuất phát từ SLO/nhu cầu người dùng, không chọn tùy ý.

### 9.4. Bucket boundaries ảnh hưởng độ chính xác

Histogram chỉ biết số quan sát nằm trong từng dải. Với classic histogram, p95 được nội suy giữa các bucket boundaries; bucket quá rộng ở vùng quan trọng làm kết quả quantile kém chính xác.

Ví dụ một hệ thống có SLO 300 ms nên có bucket boundaries đủ hữu ích quanh vùng đó, thay vì chỉ có 0,1 s và 1 s. Không thể khôi phục chính xác duration từng request bên trong bucket từ dữ liệu tổng hợp.

### 9.5. Native histogram và Summary

Prometheus native histograms có cấu trúc bucket khác classic histogram và hỗ trợ các phép tính tương ứng trong PromQL. Khả năng ingest/query/render phụ thuộc phiên bản Prometheus, Grafana và exporter. **Không áp dụng máy móc** truy vấn classic `_bucket{le=...}` cho native histogram.

Summary quantiles được tính tại instrumentation thường không thể gộp qua replicas. Nếu cần quantile tổng service, cân nhắc histogram và xác minh schema trước khi triển khai.

## 10. Chọn metric cho tài nguyên và saturation

### 10.1. CPU: utilization cần đúng phạm vi

Metric `process_cpu_seconds_total` là counter thời gian CPU tích lũy, không phải CPU percentage trực tiếp. Một query rate có thể biểu diễn CPU cores đang tiêu thụ trung bình theo process:

~~~promql
sum by (service) (
  rate(process_cpu_seconds_total{service="checkout"}[5m])
)
~~~

Kết quả có thể được hiểu là **CPU-seconds per second**, tương đương số CPU cores trung bình được sử dụng theo scope đã tổng hợp. Để thành phần trăm, phải xác định denominator (số cores/capacity được cấp) và nhân/chia phù hợp.

Với node exporter, công thức CPU utilization thường dựa trên rate của `node_cpu_seconds_total` theo mode; phải xử lý idle và các mode theo hướng dẫn exporter. Không coi một metric process CPU là toàn bộ CPU node.

### 10.2. Memory: usage, available và limit

Memory có thể được nhìn theo resident memory của process, working set/usage ở container, available memory ở node hoặc memory limit được cấp.

Một biểu đồ chỉ có bytes resident không trả lời container đã gần chạm limit chưa. Nếu cần tỷ lệ, phải chia usage cho **limit cùng scope** và xác định cách xử lý limit không có hoặc bằng 0.

### 10.3. Queue và connection pool

Queue depth là Gauge, thường cần nhìn cả **giá trị hiện tại**, **max theo cửa sổ** và **tốc độ xử lý**. Queue tăng liên tục trong khi throughput không tăng có thể là dấu hiệu saturation. Chỉ một snapshot queue=0 không chứng minh trước đó không nghẽn.

Với connection pool, cần các đại lượng connections in use, available/idle, max connections, waiters và wait duration/timeouts. Tỷ lệ sử dụng pool nên dùng tử số và mẫu số cùng pool, cùng thời điểm và cùng đơn vị. Nếu max connections thay đổi theo cấu hình, dashboard cần phản ánh limit mới thay vì hard-code một hằng số.

## 11. Chọn metric theo SLI/SLO và mức độ tác động

Một metric có thể đo đúng kỹ thuật nhưng không đại diện trải nghiệm người dùng. SLI cần định nghĩa rõ điều kiện “good event” và tổng population.

\[
\text{Availability} =
\frac{\text{eligible successful requests}}{\text{all eligible requests}}
\]

\[
\text{Latency SLI} =
\frac{\text{eligible requests under threshold}}{\text{all eligible requests}}
\]

**Eligible** phải được định nghĩa: có tính health checks, internal traffic, retry, cancelled requests hay không? Nếu các môi trường hoặc route có chính sách khác nhau, cần ghi rõ.

### 11.1. Đừng nhầm metric kỹ thuật với SLI

| Metric kỹ thuật | SLI có thể cần | Vì sao |
|---|---|---|
| CPU utilization | Tỷ lệ request thành công | CPU thấp không chứng minh người dùng thành công |
| Pod Ready | Tỷ lệ request có kết quả tốt | Pod Ready không bảo đảm dependency khỏe |
| HTTP 5xx count | Error ratio trên population đủ điều kiện | Count không chuẩn hóa theo traffic |
| p95 duration | Tỷ lệ request dưới latency threshold | p95 chỉ là một quantile |
| Queue depth | Thời gian chờ hoặc tỷ lệ job hoàn thành đúng hạn | Queue length không trực tiếp là user latency |

### 11.2. Error budget và burn rate

Khi có SLO, có thể quan sát **error budget burn rate** để biết tốc độ tiêu thụ ngân sách lỗi. Công thức cụ thể phụ thuộc SLI, SLO target, compliance window và cách xử lý request không đủ điều kiện. Không lấy error ratio bất kỳ rồi gọi là burn rate nếu chưa chia cho error budget allowance.

Dashboard nên phân biệt **SLO target**, **Observed SLI** và **Error budget remaining/burn rate**. Ngưỡng cảnh báo cần theo quy trình alerting riêng; màu threshold trên panel không tự tạo alert.

## 12. Chọn metric và visualization trong Grafana

Sau khi xác định hợp đồng đo đạc, mới chọn panel.

| Dạng dữ liệu/câu hỏi | Visualization thường phù hợp | Điều cần cấu hình |
|---|---|---|
| Giá trị hiện tại: targets UP, queue depth | Stat | Unit, thresholds, No data behavior |
| Giá trị thay đổi theo thời gian: req/s, CPU | Time series | Unit, legend, time range, query step |
| Phân bố latency theo thời gian | Heatmap | Bucket interpretation, Y unit, color scale |
| Top service/route theo lỗi | Table hoặc Bar chart | Sort, filter, limit, labels |
| Một số SLI hiện tại | Stat/Gauge | Unit, target, population, window |
| Tương quan hai đại lượng | XY chart | X/Y numeric, cùng scope/time window |

### 12.1. Unit phải xuất phát từ metric contract

| Metric/query | Unit nên đặt | Không nên đặt |
|---|---|---|
| rate(http_requests_total[5m]) | requests/sec | requests |
| increase(http_requests_total[1h]) | requests | requests/sec |
| process_resident_memory_bytes | bytes | percent nếu chưa chia limit |
| Histogram duration seconds | seconds | milliseconds nếu chưa nhân 1000 |
| Error ratio đã nhân 100 | Percent (0–100) | Percent (0–1) |
| Fraction từ 0 đến 1 | Fraction hoặc Percent (0–1) | Percent (0–100) nếu chưa nhân 100 |

Định dạng Unit trong Grafana **không tự thay đổi giá trị query**. Đổi nhãn từ seconds sang milliseconds mà không đổi dữ liệu sẽ làm người đọc sai 1.000 lần.

### 12.2. Title và description cần nói rõ scope

Một panel tốt nên giúp người xem biết đối tượng, metric, cửa sổ, đơn vị, phạm vi environment/tenant và population.

Ví dụ tiêu đề: **Checkout — HTTP 5xx ratio (%) · rolling 5m · prod**. Tiêu đề “Errors” quá chung nếu không có mô tả bổ sung.

## 13. Khám phá và xác minh metric trong Grafana Explore

### 13.1. Quy trình tìm metric

1. Mở **Explore**, chọn Prometheus data source đúng môi trường/tenant.
2. Kiểm tra query builder hoặc metric browser để tìm metric có liên quan tới câu hỏi.
3. Đọc metric name, labels, type, help/metadata nếu data source cung cấp.
4. Chạy query thô ở chế độ Table hoặc Time series để hiểu giá trị và nhãn.
5. Kiểm tra time range, scrape freshness và trạng thái target.
6. Viết phép tính PromQL theo type; so sánh với raw series.
7. Mở Query inspector để xem request, response, step và thời gian query.
8. Chỉ đưa query đã hiểu vào dashboard; ghi Unit và description.

### 13.2. Kiểm tra target và metric availability

~~~promql
up{job="checkout"}
~~~

`up` thường cho biết Prometheus scrape target thành công (1) hay thất bại (0) trong lần scrape gần nhất. Selector `job="checkout"` chỉ phù hợp nếu job label thực sự có tên ấy. Không có series có thể do target chưa được cấu hình, label khác hoặc quyền/tenant.

Kiểm tra metric có series:

~~~promql
count by (service) (
  http_requests_total{environment="prod"}
)
~~~

Đây là số **time series** theo service trong kết quả, không phải số request. Không dùng tên panel “Request count” cho biểu thức `count(...)` này.

### 13.3. Kiểm tra freshness

~~~promql
time() - timestamp(up{job="checkout"})
~~~

Kết quả là độ lệch giữa thời điểm đánh giá và timestamp sample, theo giây, nếu series tồn tại. Đây là chỉ dấu freshness cho sample `up`, không phải phép đo độ trễ toàn bộ pipeline metrics/logs/traces.

## 14. Kết hợp metrics với logs và traces

Metrics cho biết **xu hướng và mức độ**; logs/traces giúp tìm **sự kiện và đường đi cụ thể**.

~~~mermaid
flowchart TD
    M[Metric: p95 tăng / 5xx tăng] --> Q[Chốt service, environment,<br/>time range và metric contract]
    Q --> L[Loki: lọc ERROR/timeout<br/>cùng scope và thời gian]
    L --> T{Có trace ID hoặc trace context?}
    T -->|Có| X[Tempo: mở trace và spans]
    T -->|Không| S[Search theo service/time<br/>nếu có hỗ trợ]
    S --> X
    X --> R[Đối chiếu dependency, span duration,<br/>errors và giả thuyết nguyên nhân]
~~~

Ví dụ LogQL nếu Loki có labels tương ứng:

~~~logql
{environment="prod",service_name="checkout"} |= "timeout"
~~~

Nếu log có `trace_id`, có thể mở trace tương ứng trong Tempo qua data link/correlation đã cấu hình. Metrics và logs có thể dùng tên label khác nhau (`service` so với `service_name`); traces thường có resource attributes như `service.name`. Phải xác minh mapping, data source UID, tenant và quyền.

**Không dùng trace sampling để thay thế request counter** nếu cần tổng số request hoặc error ratio toàn population. Một trace sample chỉ đại diện một phần dữ liệu theo chính sách sampling.

## 15. Những sai lầm thường gặp khi chọn metric

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| Chọn metric vì tên nghe giống câu hỏi | Tên không mô tả đầy đủ population/type/unit | Đọc metadata và measurement contract |
| Dùng counter thô làm req/s | Counter là tổng tích lũy | Dùng rate() |
| Dùng rate() cho Gauge | Gauge có thể tăng/giảm | Đọc giá trị, avg_over_time hoặc max_over_time phù hợp |
| Lấy trung bình p95 của các pod | Quantiles không gộp tuyến tính | Tổng hợp histogram buckets rồi tính quantile |
| Chia 5xx app cho tổng request gateway | Tử/mẫu khác population | Dùng cùng scope và filters |
| Dùng count series như số event | count() đếm series | Đọc _count/counter hoặc event metric đúng |
| Coi No data là 0 | Có thể mất scrape, thiếu label, retention hoặc quyền | Kiểm tra up, freshness và query |
| Thêm user_id/request_id làm label | Cardinality bùng nổ | Đưa chi tiết vào logs/traces |
| Dùng average CPU cho mọi instance | Một instance nghẽn có thể bị che | Xem max/phân phối theo instance |
| Gọi error count là error ratio | Không chuẩn hóa theo traffic | Chia errors cho requests cùng population |
| Đổi Unit trong Grafana mà không đổi query | Nhãn hiển thị không đổi số gốc | Chuyển đổi dữ liệu đúng hoặc đặt Unit đúng |
| So p95 của hai service khác bucket schema | Sai khác có thể do instrument | Chuẩn hóa bucket/contract hoặc nêu giới hạn |
| So metrics prod với logs staging | Khác tenant/environment | Giữ scope qua variables và links |
| Dùng quá nhiều panel metrics | Tăng tải và làm loãng câu hỏi | Chọn bộ metric tối thiểu theo mục tiêu |

## 16. Checklist thiết kế danh mục metric cho dashboard

Trước khi thêm metric vào dashboard, trả lời:

- [ ] Câu hỏi vận hành cụ thể mà metric này trả lời là gì?
- [ ] Đang đo event hay state? Metric type là Counter, Gauge, Histogram hay Summary?
- [ ] Population được tính có mô tả rõ không? Những request nào được loại trừ?
- [ ] Đơn vị của metric gốc và query output là gì?
- [ ] Labels có ổn định, hữu ích và có cardinality kiểm soát không?
- [ ] Phép tổng hợp có giữ đúng scope không? Có nguy cơ đếm trùng không?
- [ ] Time window, query step và scrape interval có hợp lý không?
- [ ] No data, zero, stale và target down có được phân biệt không?
- [ ] Nếu là latency, có histogram/buckets phù hợp và cách tính quantile đúng không?
- [ ] Dashboard title, description, legend và Unit có nói đúng ý nghĩa không?
- [ ] Query đã được kiểm tra trong Explore và Query inspector chưa?
- [ ] Có thể drilldown tới logs/traces với cùng environment/service/time range không?
- [ ] Có owner chịu trách nhiệm metric và tài liệu hợp đồng đo đạc không?

## 17. Bài thực hành: từ câu hỏi tới metric và panel

### 17.1. Tình huống

Nhóm on-call cần dashboard cho service `checkout` production. Họ muốn biết:

1. Traffic có tăng đột biến không?
2. Tỷ lệ HTTP 5xx có vượt ngưỡng nội bộ không?
3. Người dùng có đang chờ lâu hơn không?
4. Nếu latency tăng, có dấu hiệu saturation không?
5. Có thể tìm log và trace liên quan không?

### 17.2. Viết measurement contract

| Câu hỏi | Metric type | Metric minh họa | Query output | Unit |
|---|---|---|---|---|
| Traffic | Counter | http_requests_total | rate(...[5m]) | requests/sec |
| 5xx ratio | Counter có label code | http_requests_total | rate(5xx) / rate(all) × 100 | Percent 0–100 |
| Latency p95 | Histogram | http_request_duration_seconds_bucket | histogram_quantile(0.95, ...) | seconds |
| CPU | Counter thời gian CPU | process_cpu_seconds_total | rate() theo service | CPU cores trung bình |
| Queue depth | Gauge | queue_depth | Giá trị hiện tại/max | items |
| Target health | Gauge do Prometheus tạo | up | Giá trị 0/1 | none |

Các metric names là giả định; nếu hệ thống không instrument chúng, phải tìm metric tương đương hoặc bổ sung instrumentation theo quy trình của nhóm.

### 17.3. Viết các truy vấn mẫu

**Traffic:**

~~~promql
sum(
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
~~~

**HTTP 5xx ratio:**

~~~promql
100 *
sum(rate(http_requests_total{
  environment="prod",
  service="checkout",
  code=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  environment="prod",
  service="checkout"
}[5m]))
~~~

**p95 latency:**

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[5m])
  )
)
~~~

**Queue depth hiện tại:**

~~~promql
queue_depth{
  environment="prod",
  service="checkout"
}
~~~

**Target scrape health:**

~~~promql
up{
  environment="prod",
  job="checkout"
}
~~~

Không có metric `queue_depth` hoặc label `job="checkout"` thì query tương ứng không có dữ liệu; cần đối chiếu exporter/schema thật.

### 17.4. Chọn panel và kiểm tra

| Panel | Visualization | Cấu hình chính |
|---|---|---|
| Traffic | Time series | requests/sec, legend theo service |
| 5xx ratio | Stat + Time series | Percent 0–100, threshold theo SLO |
| p95 | Time series | Seconds, mô tả histogram và window |
| Queue depth | Time series/Stat | Items, current và max nếu cần |
| Target health | Stat/Table | Giá trị 0/1, phân biệt No data |

Trong Grafana:

1. Chạy từng query trong **Explore** trước.
2. Kiểm tra nhãn và dữ liệu theo cùng time range.
3. Tạo panel phù hợp và đặt Unit đúng.
4. Mở Query inspector kiểm tra expression, step và thời gian chạy.
5. Thử thay environment/service nếu dashboard có variables.
6. Khi p95/5xx bất thường, mở Loki và Tempo với cùng scope/thời gian.

### 17.5. Bài tập phân tích

Giả sử dashboard cho kết quả minh họa:

| Khoảng | Traffic | 5xx ratio | p95 | Queue depth |
|---|---:|---:|---:|---:|
| 03:00–03:05 | 100 req/s | 0,2% | 180 ms | 3 |
| 03:05–03:10 | 160 req/s | 0,3% | 210 ms | 4 |
| 03:10–03:15 | 280 req/s | 2,8% | 850 ms | 42 |
| 03:15–03:20 | 250 req/s | 2,1% | 720 ms | 35 |

**Câu hỏi:**

1. Những metric nào cùng thay đổi trong giai đoạn 03:10–03:15?
2. Có thể kết luận traffic tăng là nguyên nhân trực tiếp gây lỗi không?
3. Metric nào cần mở rộng để kiểm tra saturation?
4. Cần tìm logs/traces như thế nào để kiểm chứng?

**Đáp án định hướng:** traffic, 5xx ratio, p95 và queue depth cùng tăng; đây là tương quan theo thời gian, chưa chứng minh quan hệ nhân quả. Kiểm tra CPU, connection pool, downstream latency, queue throughput và deployment events; dùng Loki lọc timeout/error cùng khoảng, sau đó mở Tempo trace nếu có trace ID/context.

## 18. Bài tập tự kiểm tra

### Bài tập A — Counter hay Gauge?

Chọn type và phép tính phù hợp cho:

1. Tổng số request kể từ khi process khởi động.
2. Số request đang chạy đồng thời.
3. Tổng số giây CPU process đã sử dụng.
4. Số message đang chờ trong queue.

**Đáp án:** (1) Counter, dùng rate()/increase() cho tốc độ/số tăng trong cửa sổ; (2) Gauge; (3) Counter, dùng rate() để xem CPU cores trung bình; (4) Gauge.

### Bài tập B — Error ratio

Service A có 9.000 requests và 90 lỗi; service B có 100 requests và 10 lỗi. Tính error ratio từng service, trung bình cộng hai tỷ lệ và tỷ lệ gộp.

**Đáp án:** A = 1%; B = 10%; trung bình cộng = 5,5%; tỷ lệ gộp = 100/9.100 ≈ 1,10%. Nếu câu hỏi là tỷ lệ toàn requests, dùng tỷ lệ gộp.

### Bài tập C — Vì sao không cộng p95?

Hai pod có p95 lần lượt 100 ms và 900 ms. Người thiết kế dashboard lấy trung bình thành 500 ms làm p95 service.

**Đáp án:** sai. Quantile không gộp tuyến tính; phải gộp histogram buckets tương thích rồi tính histogram_quantile() hoặc dùng dữ liệu phân bố phù hợp.

### Bài tập D — No data hay zero?

Metric queue depth không xuất hiện ở một instance. Có thể đặt giá trị 0 không?

**Đáp án định hướng:** chưa. Kiểm tra target scrape, instrumentation, label selector, quyền và freshness. Chỉ ghi 0 nếu contract xác nhận queue được quan sát và thực sự rỗng.

### Bài tập E — Label nào nên tránh?

Metric request có labels service, environment, route, user_id, request_id. Hãy đề xuất labels giữ lại và nơi lưu thông tin còn lại.

**Đáp án:** thường giữ service/environment/route template có cardinality kiểm soát; bỏ user_id/request_id khỏi labels metric, chuyển chi tiết sang logs/traces có chính sách truy cập phù hợp.

### Bài tập F — Chọn metric cho “API chậm”

Một dashboard chỉ hiển thị CPU trung bình. Vì sao chưa đủ để kết luận API không chậm? Nêu ít nhất ba metric cần bổ sung.

**Đáp án định hướng:** CPU thấp không loại trừ queue, lock, network hoặc dependency latency. Bổ sung request duration histogram/p95, request rate, error ratio, queue depth, connection pool và downstream latency.

### Bài tập G — Unit

Query `rate(http_requests_total[5m])` trả 42. Người thiết kế đặt Unit là requests. Điều gì chưa đúng?

**Đáp án:** output là requests/second, nên Unit cần là requests/sec. Unit chỉ định dạng số, không đổi phép tính.

### Bài tập H — Scope của tử số và mẫu số

Tử số đếm 5xx ở application; mẫu số đếm tất cả requests ở gateway. Vì sao ratio không còn phản ánh error ratio của cùng population?

**Đáp án:** hai metric đo ở hai điểm khác nhau, có thể khác retry, request bị chặn và population. Phải chọn tử/mẫu cùng scope hoặc ghi rõ đây là tỷ lệ giữa hai đại lượng khác tầng, không gọi là error ratio chuẩn.

### Checklist hoàn thành

- [ ] Chuyển được câu hỏi vận hành thành đại lượng cần đo.
- [ ] Viết được measurement contract với population, unit, type, labels, window và owner.
- [ ] Phân biệt Counter, Gauge, Histogram và Summary.
- [ ] Áp dụng RED/USE theo đúng câu hỏi.
- [ ] Dùng rate()/increase() đúng cho counter và không áp dụng cho gauge.
- [ ] Tổng hợp histogram đúng trước khi tính quantile.
- [ ] Giữ tử số/mẫu số cùng population khi tính ratio.
- [ ] Kiểm soát label cardinality và tránh ID động.
- [ ] Phân biệt zero, No data, stale và target down.
- [ ] Xác minh metric trong Explore và Unit trong panel Grafana.
- [ ] Biết drilldown metrics → logs → traces với cùng scope.

## 19. Tài liệu tham khảo chính thức

- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/).
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
- [Prometheus — Query functions: rate, increase, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Prometheus — Naming metrics](https://prometheus.io/docs/practices/naming/).
- [Prometheus — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/).
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/).
- [Grafana — Configure standard options and units](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/).
- [Grafana — Heatmap visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/heatmap/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/).

**Ghi nhớ:** chọn metric tốt bắt đầu từ **câu hỏi vận hành và measurement contract**, không bắt đầu từ một tên metric hay một loại biểu đồ. Phải biết metric đo **ai/cái gì, ở đâu, theo đơn vị nào, với population và thời gian nào**; sau đó mới chọn phép tổng hợp, PromQL, Unit và visualization. Metric đúng giúp dashboard trả lời đúng câu hỏi; metrics, logs và traces được liên kết đúng phạm vi mới giúp người vận hành kiểm chứng nguyên nhân.
