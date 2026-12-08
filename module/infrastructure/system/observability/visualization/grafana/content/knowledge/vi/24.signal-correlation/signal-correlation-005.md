# Liên kết metric với log để kiểm tra mức ảnh hưởng

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao metrics cho thấy **mức độ và phạm vi ảnh hưởng**, còn logs cung cấp **bằng chứng ở cấp sự kiện** để điều tra.
- Phát hiện bất thường bằng các tín hiệu RED (Rate, Errors, Duration) và USE (Utilization, Saturation, Errors) phù hợp với hệ thống.
- Chọn đúng service, environment, cluster, namespace, route và khoảng thời gian khi chuyển từ một metric panel sang logs.
- Thiết kế **data links**, dashboard links và biến Grafana để truyền labels cần thiết cùng time range sang trang log explorer.
- Viết PromQL để đo request rate, error rate và latency; viết LogQL để lọc và đếm log entries trong cùng phạm vi.
- Đối chiếu metric với logs mà không nhầm **log lines**, **events**, **requests** hoặc **users bị ảnh hưởng**.
- Hiểu sự khác nhau giữa timestamp của điểm metric, cửa sổ rate(), event timestamp và ingestion time của logs.
- Chuẩn hóa tên labels giữa Prometheus và Loki, xử lý biến Multi-value/All và tránh labels cardinality cao.
- Xác minh data source, tenant, RBAC, URL encoding và giới hạn query khi triển khai drilldown.
- Đưa ra đánh giá ảnh hưởng có bằng chứng: dịch vụ/route nào bị tác động, từ khi nào, mức độ ra sao, log nào hỗ trợ giả thuyết và điều gì còn chưa xác định.

## 1. Vì sao cần liên kết metrics với logs?

Khi hệ thống checkout chậm, một dashboard metrics có thể cho thấy request rate tăng, tỷ lệ HTTP 5xx tăng và p95 latency vượt mục tiêu. Những biểu đồ này trả lời:

- Sự cố có đang xảy ra không?
- Bắt đầu từ khoảng thời gian nào?
- Service hoặc route nào có mức bất thường lớn?
- Mức độ ảnh hưởng đang tăng hay giảm?

Nhưng metrics thường đã được **tổng hợp theo nhãn và khoảng thời gian**. Một điểm error rate = 8% không cho biết request nào lỗi, message cụ thể là gì hay dependency trả về thông báo nào.

Logs bổ sung ngữ cảnh:

- payment authorization timed out
- connection pool exhausted
- inventory reservation rejected
- retry attempt=2

Khi mở logs từ một metric panel với cùng service, environment và time range, người trực có thể kiểm tra những sự kiện liên quan tới tín hiệu bất thường.

**Metrics và logs trả lời hai cấp câu hỏi khác nhau.** Metrics giúp đo phạm vi/tần suất; logs giúp xem những sự kiện cụ thể. Liên kết giữa chúng làm giảm thao tác tìm kiếm và giữ được bối cảnh điều tra.

## 2. Mô hình điều tra: từ tín hiệu tổng hợp tới sự kiện

~~~mermaid
flowchart TD
    A["Prometheus metrics: rate, errors, latency"] --> B["Phát hiện bất thường trên Grafana panel"]
    B --> C["Chọn service, environment, route và thời điểm"]
    C --> D["Data link truyền biến và time range"]
    D --> E["Loki Explore / Logs dashboard"]
    E --> F["Đọc log entries, parser fields và context"]
    F --> G["Đối chiếu metric, log và phạm vi ảnh hưởng"]
    G --> H["Ghi bằng chứng, giả thuyết và phần chưa rõ"]
~~~

Đây là quy trình điều tra khái niệm. Data link có thể mở một dashboard khác hoặc Explore; cách tạo URL và query state phụ thuộc phiên bản Grafana. Không có liên kết nào tự chứng minh metric và log đang nói về cùng một request.

### 2.1. Vai trò của từng tín hiệu

| Tín hiệu | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Metrics** | Mức độ và xu hướng ảnh hưởng | HTTP 5xx rate tăng lên 8% |
| **Logs** | Sự kiện và thông điệp nào xuất hiện | Timeout khi gọi payment |
| **Traces** | Request đi qua đâu và operation nào chậm/lỗi | Payment client span kéo dài 1,4 giây |

Bài này tập trung vào **metric → log**. Traces có thể là bước điều tra tiếp theo nếu log chứa trace ID hoặc hệ thống cung cấp exemplars/correlations phù hợp.

### 2.2. Correlation không đồng nghĩa nhân quả

Metric 5xx tăng cùng lúc log payment timeout xuất hiện là bằng chứng hai hiện tượng đồng thời. Điều đó chưa chứng minh database hoặc payment provider là nguyên nhân duy nhất. Cần kiểm tra service, route, time window, tần suất, trace và những khả năng khác như connection pool, network hoặc retry.

## 3. Chọn metric làm điểm bắt đầu

Đối với request-driven services, bộ tín hiệu RED thường hữu ích:

- **Rate:** số requests trong một đơn vị thời gian.
- **Errors:** tỷ lệ hoặc tốc độ requests lỗi.
- **Duration:** độ trễ xử lý.

Với tài nguyên hệ thống, USE bổ sung:

- **Utilization:** mức sử dụng CPU, memory, disk, network hoặc tài nguyên.
- **Saturation:** hàng đợi hoặc mức quá tải.
- **Errors:** lỗi của tài nguyên hoặc thao tác.

### 3.1. Ví dụ metric panel

Giả sử Prometheus có counter http_requests_total với labels service, environment, route và status.

**Request rate theo service:**

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production"
    }[5m]
  )
)
~~~

**Tốc độ HTTP 5xx theo service:**

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status=~"5.."
    }[5m]
  )
)
~~~

**Error rate phần trăm:**

~~~promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="production"
    }[5m]
  )
)
~~~

Đây là query minh họa. Tên metric và labels phải khớp instrumentation thật. Tử số và mẫu số cần cùng phạm vi service/environment và cùng cửa sổ. Nếu metric không phát series lỗi khi giá trị bằng 0, cần hiểu cách tạo series và xử lý No data trước khi diễn giải.

### 3.2. Latency cần đúng loại phép đo

Nếu có classic histogram http_request_duration_seconds_bucket, p95 theo service có thể được tính:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="production"
      }[5m]
    )
  )
)
~~~

Không lấy trung bình p95 của từng instance để suy ra p95 toàn service. Cần tổng hợp histogram buckets đúng cách; native histograms và các hệ thống khác có cú pháp/semantics riêng.

### 3.3. Chọn panel có khả năng drilldown

| Panel | Mục đích | Thông tin nên giữ để mở logs |
| --- | --- | --- |
| **Time series** | Nhận diện thời điểm error/latency tăng | Service labels, timestamp của điểm |
| **Table** | So sánh service/route/cluster | Các cột service, environment, route |
| **Bar chart** | Xếp hạng nhóm bị ảnh hưởng | Category và labels của nhóm |
| **Stat** | Hiển thị tín hiệu tổng hợp | Phạm vi biến và time range |

Một panel chỉ có một con số tổng hợp không đủ thông tin để mở logs theo service nếu query đã bỏ nhãn service. Khi cần drilldown, giữ dimension phù hợp trong query hoặc tạo một panel/table chi tiết riêng.

## 4. Xác định phạm vi ảnh hưởng trước khi mở logs

Trước khi click một metric panel, hãy xác định **đối tượng nào đang được đo**.

| Dimension | Câu hỏi | Ví dụ |
| --- | --- | --- |
| service | Dịch vụ nào bị tác động? | checkout |
| environment | Môi trường nào? | production |
| cluster | Cụm nào? | prod-ap-southeast |
| namespace | Namespace nào? | commerce |
| route | Endpoint nào? | /api/checkout |
| region | Khu vực nào? | ap-southeast-1 |
| status | Nhóm kết quả nào? | 5xx |

Không phải metric nào cũng có tất cả labels này. Dùng đúng dimension thực tế; đừng tạo biến dashboard cho một label không tồn tại trong data source.

### 4.1. Tổng service và một route là hai phạm vi khác nhau

Query:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

trả một series mỗi service, không còn dimension route. Muốn mở logs cho một route cụ thể, query phải giữ route:

~~~promql
sum by (service, route) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

Nếu chỉ truyền service sang logs, người dùng có thể thấy nhiều route. Đó có thể là điều mong muốn khi điều tra tổng service; nếu cần đúng endpoint, truyền cả route.

### 4.2. Không suy số người dùng bị ảnh hưởng từ request rate

Metric request/error cho biết số lượng/tỷ lệ requests. Một user có thể tạo nhiều requests; một request có thể tác động nhiều người thông qua batch hoặc background job. Muốn đo users bị ảnh hưởng cần một định nghĩa và nguồn dữ liệu phù hợp, tuân thủ quyền riêng tư.

## 5. Chuẩn hóa labels giữa Prometheus và Loki

Một trong những nguyên nhân phổ biến khiến data link mở logs nhưng không có kết quả là **tên label hai nguồn không giống nhau**.

| Ý nghĩa | Prometheus | Loki |
| --- | --- | --- |
| Service | service | service_name |
| Environment | environment | environment |
| Cluster | cluster | cluster |
| Namespace | namespace | namespace hoặc k8s_namespace_name |
| Pod | pod | pod hoặc k8s_pod_name |
| Route | route | Có thể là parsed field, không phải stream label |

Bảng trên chỉ là ví dụ. Cần kiểm tra schema thực tế của từng data source và pipeline.

### 5.1. Tạo bản đồ labels

~~~text
Prometheus.service       -> Loki.service_name
Prometheus.environment   -> Loki.environment
Prometheus.cluster       -> Loki.cluster
Prometheus.namespace     -> Loki.k8s_namespace_name
Prometheus.route         -> Loki parsed field route
~~~

Nếu route chỉ nằm trong JSON body, selector Loki không thể dùng nó như một indexed stream label. Có thể lọc sau parser:

~~~logql
{service_name="checkout",environment="production"}
  | json
  | route="/api/checkout"
~~~

Chỉ dùng pipeline parser phù hợp với log format thực tế. Nếu field route không có trong log, query sẽ không thể lọc theo route đó.

### 5.2. Dùng labels ổn định, tránh cardinality cao

Những labels như service, environment, cluster thường có số giá trị hữu hạn và phù hợp để định vị stream. Các giá trị gần như duy nhất như request_id, trace_id, user ID hoặc event ID không nên trở thành indexed stream labels chỉ để hỗ trợ drilldown.

Có thể giữ trace/request IDs trong log body hoặc structured metadata nếu pipeline hỗ trợ. Sau đó parse hoặc tìm kiếm chúng ở bước phù hợp.

## 6. Truyền time range từ metric sang logs

**Time range là một phần của ngữ nghĩa truy vấn.** Nếu metric được xem trong 30 phút nhưng link sang logs chỉ mở Last 5 minutes, người điều tra có thể bỏ sót log ở đầu sự cố.

### 6.1. Giữ nguyên dashboard time range

Grafana cung cấp các biến URL trong data links, thường dùng:

- __from và __to: biên thời gian của dashboard hiện tại.
- __url_time_range: đoạn query parameters giữ time range hiện tại.
- __value.time: timestamp của điểm dữ liệu được chọn, khi context của link có giá trị thời gian.

Ví dụ link tới một dashboard logs khác:

~~~text
/d/logs-overview/log-explorer?var-service=${__field.labels.service}&var-environment=${__field.labels.environment}&${__url_time_range}
~~~

Đây là mẫu minh họa cho data link gắn với field/series có labels tương ứng. UID/slug dashboard, tên biến và macro phải khớp cấu hình thật. Hãy dùng link editor để chọn đúng field variables; kiểm thử URL được Grafana tạo ra.

### 6.2. Dùng thời điểm của một điểm metric

Một Time series panel có thể cho người dùng click một điểm cụ thể. Khi link context cung cấp __value.time, có thể truyền timestamp đó sang trang đích như một biến:

~~~text
/d/logs-overview/log-explorer?var-service=${__field.labels.service}&var-selected_time=${__value.time}&${__url_time_range}
~~~

Trang logs có thể hiển thị selected_time để người trực biết điểm metric nào đã mở drilldown. Để thu hẹp time range quanh một điểm, cấu hình link/time picker theo khả năng phiên bản và kiểm tra kết quả thực tế; không giả định mọi Grafana version đều hỗ trợ phép cộng/trừ thời gian trong URL interpolation.

### 6.3. Chú ý cửa sổ rate

Một điểm rate(counter[5m]) tại thời điểm đánh giá t phản ánh mẫu trong cửa sổ nhìn lùi từ t về trước 5 phút. Vì vậy, nếu click điểm tại 13:05, log liên quan có thể bắt đầu từ 13:00, không chỉ đúng timestamp 13:05.

Khi điều tra, cân nhắc:

- Giữ dashboard range đầy đủ để xem bối cảnh.
- Ghi lại timestamp điểm metric được click.
- Mở logs trong cửa sổ bao phủ rate window.
- Nếu cần, mở rộng trước/sau để thấy chuỗi nguyên nhân và hậu quả.

Không coi timestamp của điểm metric là thời điểm chính xác của mọi log event trong cửa sổ.

### 6.4. Event time và ingestion time

Logs thường được truy vấn theo timestamp entry mà Loki lưu. Nếu collector gửi log trễ, event có thể có timestamp 13:00 nhưng đến Loki lúc 13:05. Refresh query không bảo đảm log xuất hiện trong Last 5 minutes nếu event timestamp đã nằm ngoài khoảng.

Khi correlation không tìm thấy log:

1. Mở rộng time range hoặc chọn absolute range.
2. Kiểm tra timezone và timestamp parser.
3. Kiểm tra collector buffer/retry và Loki ingestion limits.
4. Chạy lại cùng query sau khi xác nhận ingest.

## 7. Tạo data link từ metric panel

Data link cho phép chuyển từ một giá trị/series trong panel sang URL hoặc dashboard khác. Có thể dùng link để mở logs dashboard với biến được điền từ field labels.

### 7.1. Data link trên Time series

Quy trình tổng quát:

1. Mở panel editor của Time series.
2. Kiểm tra query trả series có labels service, environment và dimension cần thiết.
3. Mở phần **Data links** trong cấu hình field/standard options theo phiên bản.
4. Thêm link tới dashboard logs hoặc Explore.
5. Chọn đúng variable interpolation cho labels của series.
6. Giữ time range hiện tại bằng URL time range variables khi phù hợp.
7. Đặt tiêu đề rõ như “Mở logs của service này”.
8. Preview/click link để xác minh service và time range ở trang đích.

Tên menu và vị trí Data links có thể khác giữa Grafana versions và visualization plugins. Cấu hình một link thật bằng editor của phiên bản đang dùng, không dựa vào URL mẫu chưa kiểm tra.

### 7.2. Data link trên Table

Một Table thường có cột service, environment, route, error_rate. Link có thể gắn vào field service hoặc một field thích hợp để mở logs theo hàng hiện tại.

Mẫu URL dashboard đích:

~~~text
/d/logs-overview/log-explorer?var-service=${__data.fields.service}&var-environment=${__data.fields.environment}&var-route=${__data.fields.route}&${__url_time_range}
~~~

Field variable syntax có thể phụ thuộc cách Grafana biểu diễn data frame và phiên bản. Nếu không nội suy được field, chọn biến từ **Data links variable picker** và kiểm tra URL preview. Không thay bằng giá trị hardcode như checkout.

### 7.3. Link tới Explore Loki

Explore URL thường chứa trạng thái truy vấn/nguồn dữ liệu được mã hóa trong query parameter. Cấu trúc này có thể thay đổi theo phiên bản và loại query. Cách an toàn là:

- Mở Explore, chọn Loki data source và tạo query đúng.
- Dùng tính năng **Share/Copy link** hoặc lựa chọn liên kết Explore được Grafana cung cấp.
- Nếu tạo data link thủ công, lấy cấu trúc URL từ chính Grafana version đang triển khai.
- Thay các giá trị cố định bằng variables đã kiểm tra.
- Không tự ghép một chuỗi JSON URL-encoded dài theo suy đoán.

Ví dụ query đích về mặt nội dung:

~~~logql
{service_name="checkout",environment="production"} |= "ERROR"
~~~

Khi click từ metric series service=checkout, link cần ánh xạ sang Loki selector service_name=checkout; không giả định hai nguồn có cùng tên label.

## 8. Biến dashboard ở trang logs

Một dashboard logs có thể khai báo các variables:

| Variable | Loại | Ví dụ |
| --- | --- | --- |
| environment | Query/custom | production |
| service | Query/custom | checkout |
| cluster | Query/custom | prod-ap-southeast |
| namespace | Query/custom | commerce |
| route | Query/custom | /api/checkout |
| selected_time | Text/custom | timestamp từ metric link |

Biến nguồn và biến đích cần có **tên thống nhất hoặc mapping rõ ràng**. Nếu link truyền var-service, trang đích phải có variable tên service.

### 8.1. Query Loki dùng biến đơn

~~~logql
{service_name="$service",environment="$environment"} |= "ERROR"
~~~

Nếu các variable là single-value, cách interpolation đơn giản có thể phù hợp. Kiểm tra escaping và label values có ký tự đặc biệt.

### 8.2. Multi-value và All

Nếu variable cho phép chọn nhiều services, selector thường cần regex matcher:

~~~logql
{service_name=~"${service:regex}",environment=~"${environment:regex}"} |= "ERROR"
~~~

All cần được cấu hình với một giá trị phù hợp, chẳng hạn regex bao quát các giá trị cho phép. Không dùng exact matcher khi biến có nhiều giá trị và kỳ vọng nó tự trở thành OR.

### 8.3. Biến phụ thuộc

Nếu service list phụ thuộc environment, hãy cấu hình query variable theo đúng data source và dependency. Khi link truyền environment nhưng service không còn tồn tại trong môi trường đó, trang đích có thể hiển thị No data. Đó là hành vi cần giải thích, không tự đổi sang service khác.

### 8.4. Không truyền biến nhạy cảm

URL có thể được lưu trong browser history, audit logs hoặc chia sẻ cho người khác. Không truyền token, mật khẩu, customer email, session ID hoặc dữ liệu nhạy cảm trong query parameters. Áp dụng quyền tại Grafana/data source/backend.

## 9. LogQL để kiểm tra mức ảnh hưởng

Sau khi mở logs, bắt đầu bằng selector có scope hẹp:

~~~logql
{service_name="checkout",environment="production"}
~~~

Sau đó thêm filter nội dung:

~~~logql
{service_name="checkout",environment="production"} |= "ERROR"
~~~

Nếu logs là JSON:

~~~logql
{service_name="checkout",environment="production"}
  | json
  | level="ERROR"
~~~

Các query giả định log pipeline có labels và fields tương ứng. Nếu level nằm trong label hoặc tên field khác, thay bằng schema thật.

### 9.1. Đếm log entries theo service

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="production",service_name=~"checkout|payment"} |= "ERROR" [5m]
  )
)
~~~

Đây là **số log entries khớp** trong cửa sổ 5 phút, không phải số requests lỗi duy nhất. Một request có thể ghi nhiều log lines; duplicate ingestion cũng có thể làm count tăng.

### 9.2. So log patterns theo route

Nếu route là JSON field:

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout",environment="production"}
      | json
      | route="/api/checkout"
      | level="ERROR" [5m]
  )
)
~~~

Kiểm tra cú pháp và parser pipeline trong Loki version đang dùng. Nếu field route không được log, query không thể phân loại route chỉ dựa vào metric label.

### 9.3. Tìm thông điệp dependency

~~~logql
{service_name="checkout",environment="production"} |= "payment" |= "timeout"
~~~

Query tìm entries có cả nội dung phù hợp với filter pipeline. Đây là cách thu hẹp thủ công; log message không có chuẩn hóa có thể dùng từ ngữ khác, nên kiểm tra cả structured fields và các patterns liên quan.

### 9.4. Đừng biến log count thành request error rate

Nếu một request phát ra 4 log lines ERROR, LogQL count có thể tăng 4. Nếu một collector gửi duplicate, count có thể tăng thêm. Muốn tính error rate request, ưu tiên counter HTTP có instrumentation phù hợp và dùng logs để hiểu **vì sao** lỗi xuất hiện.

## 10. Đánh giá mức ảnh hưởng: từ tín hiệu tới phạm vi

Một metric panel có thể cho biết error rate tăng. Để đánh giá ảnh hưởng, cần nhìn nhiều chiều:

| Câu hỏi | Metric cần xem | Logs giúp gì? |
| --- | --- | --- |
| Bao nhiêu requests bị lỗi? | Error rate và request rate | Xác định loại lỗi xuất hiện |
| Service nào bị ảnh hưởng? | Group by service | Xác minh service/instance/route |
| Route nào bị tác động? | Group by route | Tìm message liên quan endpoint |
| Bắt đầu khi nào? | Time series, change point | Đối chiếu timestamp của sự kiện |
| Lỗi kéo dài bao lâu? | Metric theo time range | Xem log đầu/cuối và retry |
| Có dependency nào liên quan? | Dependency metrics | Message timeout/connection error |
| Có phải lỗi diện rộng? | Environment/cluster/region | So logs ở các phạm vi |

### 10.1. Ví dụ đánh giá impact

Giả sử trong 15 phút:

| Service | Requests | HTTP 5xx | Error rate |
| --- | ---: | ---: | ---: |
| checkout | 18.000 | 1.440 | 8% |
| payment | 6.000 | 900 | 15% |
| inventory | 9.000 | 45 | 0,5% |

Metrics cho thấy payment có tỷ lệ 5xx cao nhất; checkout có nhiều request lỗi tuyệt đối hơn. Logs có thể cho thấy checkout thường ghi payment authorization failed, còn payment ghi upstream bank timeout.

Có thể đưa ra nhận định ban đầu:

- Checkout và payment đều có tín hiệu bất thường.
- Payment có error rate cao hơn.
- Checkout có số request 5xx tuyệt đối lớn hơn trong khoảng.
- Log patterns gợi ý đường gọi thanh toán có timeout.

Chưa thể kết luận ngân hàng là root cause nếu chưa đối chiếu trace, network, provider metrics và các log ở phía upstream.

### 10.2. Phân biệt mức ảnh hưởng và nguyên nhân

**Impact** trả lời ai/cái gì bị ảnh hưởng và mức độ bao nhiêu. **Root cause** giải thích vì sao sự cố xảy ra. Metric và logs giúp xây dựng cả hai, nhưng cần tách bằng chứng:

- Metric: tỷ lệ/tốc độ/latency thay đổi.
- Log: sự kiện hoặc thông báo xuất hiện.
- Trace: đường đi và operation liên quan.
- Change/deployment record: thay đổi hệ thống quanh thời điểm sự cố.

Không gọi một log message có cùng timestamp là nguyên nhân gốc nếu chưa chứng minh mối liên hệ.

## 11. Đối chiếu thời gian metric và logs

Metric range query có các điểm theo step. Mỗi điểm rate(counter[5m]) là phép tính trên cửa sổ 5 phút kết thúc tại timestamp đánh giá. Logs được tìm theo timestamp của entries. Hai loại thời gian cần được căn chỉnh.

### 11.1. Ví dụ

| Mốc đánh giá metric | Query window của rate 5m | Ý nghĩa |
| --- | --- | --- |
| 13:05 | 13:00–13:05 | Rate tại mốc 13:05 |
| 13:06 | 13:01–13:06 | Rate tại mốc 13:06 |
| 13:07 | 13:02–13:07 | Rate tại mốc 13:07 |

Nếu điểm 13:05 tăng mạnh, hãy kiểm tra logs bắt đầu trước hoặc tại 13:00, không chỉ tìm đúng timestamp 13:05.

### 11.2. Time range dashboard và query window không giống nhau

Dashboard có thể xem 13:00–14:00, trong khi mỗi điểm metric dùng rate window 5 phút. Link giữ nguyên dashboard time range giúp mở logs cả giờ; người trực có thể thu hẹp quanh đoạn spike.

Nếu dùng một metric Instant query hoặc Stat, không có timestamp của từng điểm để truyền qua __value.time. Trong trường hợp đó, truyền dashboard range và variables; đừng giả định field value có timestamp.

### 11.3. Late logs

Event xảy ra lúc 13:02 nhưng đến Loki lúc 13:08. Nếu query 13:00–13:05 đã chạy trước, nó sẽ không tự cập nhật. Sau ingest, chạy lại cùng absolute range 13:00–13:05 để kiểm tra.

Nếu dashboard đang ở Last 5 minutes tại 13:08, event timestamp 13:02 có thể nằm ngoài range. Refresh không sửa được sự khác nhau giữa event time và arrival time.

### 11.4. Timezone

Grafana có thể hiển thị thời gian theo browser/local timezone hoặc UTC. Log payload có thể có Z hoặc offset như +07:00. Kiểm tra timestamp metadata của Loki và time range trong URL; không so chuỗi thời gian hiển thị nếu timezone khác nhau.

## 12. Tạo dashboard logs nhận tham số drilldown

Một dashboard logs có thể được thiết kế làm điểm đến chung cho nhiều metric panels.

### 12.1. Variables đầu vào

~~~text
environment
service
cluster
namespace
route
selected_time
~~~

Chỉ khai báo những biến thực sự cần. Ví dụ trang logs có thể mặc định:

- environment: bắt buộc chọn một môi trường.
- service: cho phép Multi-value nếu người dùng cần so nhiều service.
- cluster: All hoặc một cụm.
- route: All hoặc route cụ thể.
- selected_time: chỉ để hiển thị/đánh dấu thời điểm click nếu được truyền.

### 12.2. Query panel sử dụng variables

~~~logql
{service_name=~"${service:regex}",environment=~"${environment:regex}"}
  |= "ERROR"
~~~

Nếu service chỉ cho một giá trị và không có ký tự regex đặc biệt, exact matcher có thể phù hợp hơn. Khi dùng Multi-value/All, cấu hình matcher và All value nhất quán.

### 12.3. Bảo toàn scope từ link

Nếu metric panel ở production truyền environment=production, dashboard logs không nên tự đổi sang All hoặc môi trường mặc định khác. Kiểm tra:

- Query parameter var-environment.
- Variable có cho phép URL value không.
- Giá trị có nằm trong danh sách được phép không.
- Variable phụ thuộc có được refresh sau khi environment đổi không.
- Query cuối cùng trong Explore có đúng selector không.

### 12.4. Empty/All behavior

Nếu link thiếu biến service, trang đích có thể dùng giá trị mặc định. Điều đó có thể làm query quá rộng. Hãy chọn một trong các chính sách:

- Yêu cầu người dùng chọn service trước khi chạy query.
- Dùng All có kiểm soát trong phạm vi environment.
- Hiển thị cảnh báo “chưa có service filter” trong dashboard.

Không âm thầm query toàn bộ Loki tenant nếu người dùng mở link thiếu biến.

## 13. Data links: các biến cần biết

Grafana hỗ trợ biến nội suy cho data links. Những biến thường gặp gồm:

| Variable | Dùng để |
| --- | --- |
| __value.raw | Giá trị raw của điểm/field |
| __value.numeric | Giá trị số khi có |
| __value.text | Giá trị text được hiển thị |
| __value.time | Timestamp của điểm dữ liệu khi có |
| __field.name | Tên field hiện tại |
| __field.labels.LABEL | Giá trị label của field/series |
| __data.fields.FIELD | Giá trị field khác trong row context, theo cấu trúc data frame |
| __from, __to | Biên time range hiện tại |
| __url_time_range | Query parameters giữ time range hiện tại |

Tên và phạm vi variable có thể khác theo loại visualization/context. Sử dụng **variable picker** trong data link editor để tránh đoán sai.

### 13.1. Ví dụ data link từ series labels

~~~text
/d/logs-overview/log-explorer?var-service=${__field.labels.service}&var-environment=${__field.labels.environment}&${__url_time_range}
~~~

### 13.2. Ví dụ data link từ Table row

~~~text
/d/logs-overview/log-explorer?var-service=${__data.fields["service"]}&var-environment=${__data.fields["environment"]}&var-route=${__data.fields["route"]}&${__url_time_range}
~~~

Nếu row context hoặc field names không đúng, giá trị có thể rỗng. Preview link và click trên dữ liệu thật để xác nhận.

### 13.3. Link URL cần encoding

Các giá trị như route /api/orders?type=fast, service có dấu cách hoặc labels có ký tự đặc biệt cần được URL-encode đúng. Dùng macro/URL builder của Grafana và kiểm tra kết quả; tránh nối chuỗi thủ công có thể tạo query parameters sai hoặc làm hỏng selector.

## 14. Link tới Explore hay dashboard logs?

| Điểm đến | Khi phù hợp | Cần lưu ý |
| --- | --- | --- |
| **Loki Explore** | Điều tra tự do, sửa LogQL, đổi range | Explore URL state/query format phụ thuộc phiên bản |
| **Logs dashboard** | Quy trình on-call chuẩn, có variables và panels cố định | Cần mapping variables nguồn/đích |
| **Panel logs cùng dashboard** | Muốn xem metrics và logs cạnh nhau | Cần đồng bộ variables/time range |
| **Data source correlation** | Liên kết từ dữ liệu nguồn này sang nguồn khác theo cấu hình | Khả năng phụ thuộc Grafana version và plugin |

### 14.1. Explore phù hợp cho điều tra mở

Người dùng có thể thay selector, thêm |=, parser và filters. Cách này linh hoạt nhưng có thể tạo query rộng hoặc không thống nhất giữa các ca trực.

### 14.2. Dashboard logs phù hợp cho quy trình chuẩn

Dashboard đích có thể chứa:

- Logs raw.
- Logs ERROR theo service.
- Log count theo thời gian.
- Các fields parsed như level, route, trace ID.
- Panel ingestion lag hoặc parser errors nếu có metric.
- Link sang Tempo khi trace ID tồn tại.

Dashboard chuẩn giúp nhiều người dùng bắt đầu từ cùng một phạm vi và cùng query.

### 14.3. Panel logs cạnh metrics

Nếu cùng dashboard có cả Prometheus và Loki panels, variables chung có thể điều khiển hai nguồn. Cần xác minh cả hai data sources hiểu cùng ý nghĩa biến; service trong Prometheus có thể phải map thành service_name trong Loki.

## 15. Correlation và exemplars

Metric-to-log correlation thường dựa trên **labels, variables, time range và data links**. Một số Grafana versions còn hỗ trợ data source correlations để chuyển giá trị field từ nguồn này sang query nguồn khác.

### 15.1. Data source correlations

Data source correlation có thể cấu hình:

- Nguồn dữ liệu ban đầu.
- Trường/giá trị được trích từ kết quả.
- Data source đích.
- Query hoặc URL đích có sử dụng giá trị đó.

Ví dụ mapping service label từ metrics sang selector Loki. Kiểm tra cấu hình correlations trong Grafana version đang triển khai; không phải mọi datasource plugin đều hỗ trợ mọi kiểu correlation.

### 15.2. Exemplars thường nối metrics với traces

Prometheus histogram có thể lưu exemplars với trace ID nếu instrumentation, exporter, backend và Grafana được cấu hình. Khi click exemplar, Grafana có thể mở trace tương ứng. Đây là đường **metric → trace**, không tự là metric → log.

Sau khi mở trace, có thể tiếp tục sang logs nếu:

- Log chứa cùng trace ID.
- Tempo/Loki data sources được cấu hình.
- Derived fields hoặc data links được thiết lập.

Không giả định mọi điểm metric có exemplar hoặc mọi request đều có trace.

### 15.3. Trace ID không nên là metric label

Không thêm trace_id vào labels của counter/histogram chỉ để tạo link. Điều này có thể làm cardinality metrics tăng rất lớn. Exemplar là cơ chế phù hợp hơn khi được hỗ trợ; nếu không, giữ trace ID trong logs/traces và dùng liên kết theo thiết kế tương ứng.

## 16. Kiểm tra metric và log có cùng scope hay không

Một link có thể mở thành công nhưng trả dữ liệu không liên quan nếu các dimensions không khớp.

| Metric query | Log query | Nguy cơ sai lệch |
| --- | --- | --- |
| service=checkout | service_name=checkout | Mapping phải đúng |
| environment=production | Không lọc environment | Logs staging lẫn vào |
| Group by service | Query logs theo cluster | Thiếu service filter |
| Route label | Route parsed từ body | Parser/field có thể thiếu |
| Metric range 30m | Logs range 5m | Bỏ sót phần đầu sự cố |
| Metric status 5xx | Logs level=ERROR | Hai nhóm không tương đương |
| Rate 5m tại t | Logs chỉ tại t | Không bao phủ rate lookback window |

### 16.1. HTTP 5xx không đồng nghĩa log level ERROR

Một HTTP 500 có thể không ghi log ở level ERROR; một log ERROR có thể xảy ra trong request vẫn trả HTTP 200 do fallback. Hai tập dữ liệu cần được đối chiếu, không thay thế cho nhau.

### 16.2. Service labels không luôn bằng service names

Prometheus có thể dùng service, Loki dùng service_name, Kubernetes metadata có thể dùng app, container hoặc k8s_*. Mapping phải được ghi rõ và kiểm thử với service thật.

### 16.3. Grouping metric làm mất dimension

Nếu metric query sum by (service) loại route, data link không thể truyền route đã mất. Muốn drilldown route, hãy tạo panel theo service, route hoặc một panel chi tiết khác.

## 17. Đo và diễn giải log count đúng ngữ nghĩa

Log count có thể giúp nhận diện patterns tăng bất thường, nhưng không mặc định là request count.

### 17.1. Đếm log entries

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="production"} |= "timeout" [5m]
  )
)
~~~

Đơn vị là **số log entries chứa timeout trong cửa sổ 5 phút**, nhóm theo service name.

### 17.2. Một request có thể ghi nhiều logs

Một request có thể ghi:

~~~text
request received
payment attempt started
payment timeout
fallback selected
request completed
~~~

Một request tạo năm log entries. Nếu count bằng năm, không có nghĩa năm requests.

### 17.3. Duplicate và multiline ảnh hưởng count

Duplicate ingestion làm log count tăng. Multiline collector ghép nhiều physical lines thành một entry có thể làm count giảm so với số dòng vật lý. Do đó, cần biết query đang đếm **entries đã được Loki lưu**, không phải số dòng trong file hoặc số events nghiệp vụ duy nhất.

### 17.4. Dùng metric để đo request impact

Nếu mục tiêu là số request lỗi, dùng counter được instrument đúng:

~~~promql
sum by (service) (
  increase(
    http_requests_total{
      environment="production",
      status=~"5.."
    }[15m]
  )
)
~~~

Đây là số tăng counter ước tính trong 15 phút, không phải số log entries. So với LogQL count để tìm patterns, nhưng giữ rõ hai đơn vị.

## 18. Bảo mật và quyền khi mở drilldown

Một data link không cấp quyền truy cập dữ liệu. Người dùng vẫn cần:

- Quyền xem dashboard/folder.
- Quyền query Prometheus hoặc Loki data source.
- Tenant/namespace access phù hợp.
- Quyền Explore nếu mở Explore.
- Chính sách truy cập logs có thể chứa dữ liệu nhạy cảm.

### 18.1. Không truyền secrets trong URL

URL có thể được lưu trong browser history, logs hoặc chia sẻ. Không đưa vào query parameters:

- API keys, bearer tokens, mật khẩu.
- Session cookies hoặc signed credentials.
- Email, số điện thoại, customer identifiers nếu không được phép.
- Payload request hoặc nội dung log nhạy cảm.

### 18.2. Data links không thay RBAC

Ẩn panel hoặc bỏ link không ngăn người có quyền datasource query trực tiếp. Thực thi authorization ở Grafana, datasource proxy/backend và tenant layer.

### 18.3. Giới hạn phạm vi link

Không tạo link mặc định tới toàn bộ Loki tenant nếu metric panel chỉ đại diện một service. Truyền environment/service phù hợp và đảm bảo query selector có scope. Nếu không có giá trị biến, hiển thị trạng thái yêu cầu chọn thay vì mở query rộng ngoài dự kiến.

## 19. Troubleshooting: link mở nhưng không có logs

Khi click từ metric panel mà trang đích trả No data, kiểm tra theo thứ tự:

1. **URL:** các query parameters var-service, var-environment, from, to có được truyền không?
2. **Interpolation:** macro đã thay bằng giá trị thật hay còn nguyên chuỗi?
3. **Variable names:** tên biến ở dashboard đích có khớp không?
4. **Label mapping:** Prometheus service có được map sang Loki service_name?
5. **Regex/multi-value:** selector dùng =~ khi cần nhiều giá trị chưa?
6. **Time range:** logs có timestamp nằm trong range không?
7. **Rate window:** metric point được chọn có lookback window dài hơn timestamp đơn lẻ không?
8. **Timezone/late arrival:** entry có timestamp cũ hoặc ingest trễ không?
9. **Query filters:** ERROR, timeout, parser JSON có loại nhầm dữ liệu không?
10. **Data source/tenant:** link mở đúng Loki datasource và tenant không?
11. **Permissions:** người dùng có quyền query logs không?
12. **Limits:** line limit, query limit hoặc retention có giới hạn kết quả không?

### 19.1. Kiểm tra query độc lập

Copy selector cuối cùng vào Explore Loki và chạy trước khi nghi ngờ data link. Nếu query độc lập cũng rỗng, lỗi có thể nằm ở mapping/time range/data/permissions. Nếu Explore có kết quả nhưng link không có, kiểm tra URL interpolation và dashboard variables.

### 19.2. Kiểm tra link từ Table

Nếu link từ một hàng Table mở service sai:

- Xem data frame có field service thật không.
- Xem link context có đang trỏ đúng row hay đang dùng field/series context khác.
- Kiểm tra data.fields hoặc field labels bằng variable picker.
- Preview URL với ít nhất hai rows khác service.

### 19.3. Kiểm tra All

Nếu một service đơn lẻ hoạt động nhưng All trả No data hoặc query lỗi:

- Kiểm tra All value (ví dụ regex .*) .
- Dùng regex matcher phù hợp.
- Giới hạn environment/tenant trước khi mở rộng.
- Kiểm tra số streams/series và query duration.

## 20. Tình huống điều tra: checkout và payment cùng tăng lỗi

**Bối cảnh giả định:** Dashboard production cho thấy trong 15 phút, checkout có 8% HTTP 5xx và payment có 15%. Người trực click series payment để xem logs.

### Bước 1 — Ghi nhận tín hiệu

~~~text
Environment: production
Time range: 13:00–13:15 UTC
Service: payment
Metric: HTTP 5xx rate
Observed value: 15%
Rate window: 5m
~~~

Các giá trị trên chỉ minh họa. Trong incident thật, ghi time range tuyệt đối, data source UID và query/labels thực tế.

### Bước 2 — Click data link

Link truyền:

~~~text
var-service=payment
var-environment=production
from=now-15m
to=now
~~~

Grafana URL thực tế thường dùng epoch milliseconds hoặc relative time theo query parameters; ví dụ relative range ở trên chỉ minh họa. Với dashboard time range đã chọn, dùng macro/link editor để giữ đúng biên thời gian thay vì nhập chuỗi giờ thủ công.

### Bước 3 — Query logs

~~~logql
{service_name="payment",environment="production"} |= "timeout"
~~~

Kết quả giả định có nhiều entries upstream bank timeout trong cùng khoảng. Ghi số entries, timestamp, pod và request/trace ID nếu có.

### Bước 4 — So sánh với metric

Metric 5xx tăng cùng lúc với logs timeout là dấu hiệu tương quan. Kiểm tra thêm:

- Log timeout có tập trung vào một cluster/pod không?
- Error rate tăng ở payment hay chỉ checkout?
- Request rate có tăng đột biến không?
- Logs có bị duplicate hoặc retry lặp không?
- Time range có bao gồm rate lookback window không?

### Bước 5 — Đánh giá phạm vi

Nếu chỉ một cluster có logs timeout và metric 5xx tăng, phạm vi có thể tập trung ở cluster đó. Nếu mọi cluster đều tăng, giả thuyết dependency chung cần được kiểm tra.

### Bước 6 — Ghi kết luận thận trọng

“Trong khoảng 13:00–13:15 UTC, metric payment cho thấy HTTP 5xx rate khoảng 15%. Loki có các entries timeout upstream cùng service/environment trong khoảng tương ứng. Cần đối chiếu trace/dependency telemetry và kiểm tra cluster/provider trước khi xác định root cause.”

## 21. Kiểm thử data link trước khi chia sẻ dashboard

| Test case | Kết quả mong đợi |
| --- | --- |
| Click service checkout | Trang đích nhận đúng service |
| Click service payment | Trang đích nhận payment, không giữ giá trị checkout |
| Click production | Environment giữ production |
| Multi-value service | Selector regex match đúng tập service |
| All services | Query chạy trong scope environment đã chọn |
| Click một điểm Time series | Timestamp/metric context được truyền khi có |
| Dashboard range 30m | Logs mở cùng range |
| Rate window 5m | Người điều tra biết cần xem lookback window |
| Field route | Route được truyền nếu query còn giữ dimension |
| Late log | Có thể tìm bằng absolute range sau ingest |
| Viewer role | Link chỉ mở dữ liệu người dùng được phép |
| URL encoding | Service/route có ký tự đặc biệt không làm hỏng URL |
| Missing variable | Không mở query rộng ngoài dự kiến |
| Loki No data | Có thể chạy query độc lập để xác định nguyên nhân |

## 22. Bài thực hành có hướng dẫn

**Điều kiện:** Grafana có Prometheus và Loki data sources, người học có quyền sửa dashboard lab và Explore. Nếu không có dữ liệu thực, dùng metrics/logs giả lập được cấp trong lab và ghi rõ giới hạn kiểm chứng.

### Phần A — Tạo metric panel có dimension

1. Tạo Time series request rate theo service.
2. Tạo panel error rate theo service, environment.
3. Nếu có metric route, tạo Table theo service + route.
4. Xác nhận labels còn tồn tại trong data frame.
5. Ghi time range và rate window.

### Phần B — Tạo logs dashboard đích

6. Tạo variables environment, service, cluster và route nếu có dữ liệu.
7. Cấu hình Loki query theo labels thật.
8. Thêm panel logs raw và panel log entries count nếu phù hợp.
9. Đặt title phân biệt log entries với request count.
10. Thử single, Multi-value và All.

### Phần C — Thêm data links

11. Từ metric Time series, thêm data link tới logs dashboard.
12. Truyền service/environment từ series labels.
13. Giữ time range hiện tại.
14. Từ Table, thêm link theo row với service/route.
15. Nếu link sang Explore, tạo query state bằng chức năng Grafana cung cấp rồi kiểm thử URL.
16. Click ít nhất hai services và xác nhận giá trị biến ở trang đích.
17. Kiểm tra URL encoding và Viewer permissions.

### Phần D — Đối chiếu tín hiệu

18. Chọn một khoảng có metric 5xx tăng.
19. Mở logs theo cùng service/environment/time range.
20. Tìm message phù hợp và ghi timestamp, pod, route, trace ID nếu có.
21. So LogQL count với metric error count; giải thích vì sao chúng có thể khác nhau.
22. Nếu có Tempo, mở trace từ trace ID thật và xác minh dependency.
23. Thử late log hoặc absolute time range trong lab nếu có thể.

### Bảng nghiệm thu

| Tiêu chí | Bằng chứng cần có | Kết quả |
| --- | --- | --- |
| Metric scope | Service/environment/route được giữ đúng | PASS / FAIL / NOT TESTED |
| Data link | URL mở đúng dashboard/Explore | PASS / FAIL / NOT TESTED |
| Variable mapping | Service/Environment được truyền đúng | PASS / FAIL / NOT TESTED |
| Time range | from/to giữ đúng khoảng | PASS / FAIL / NOT TESTED |
| Rate window | Lookback được giải thích đúng | PASS / FAIL / NOT TESTED |
| Loki selector | Labels map đúng schema | PASS / FAIL / NOT TESTED |
| Multi-value/All | Regex và scope hoạt động | PASS / FAIL / NOT TESTED |
| Log semantics | Entries không bị gọi nhầm là requests | PASS / FAIL / NOT TESTED |
| Impact | Phạm vi được mô tả bằng metric và logs | PASS / FAIL / NOT TESTED |
| Permissions | Viewer chỉ thấy dữ liệu được cấp quyền | PASS / FAIL / NOT TESTED |
| URL safety | Không có secrets/PII trong parameters | PASS / FAIL / NOT TESTED |
| Troubleshooting | No data được truy ngược theo checklist | PASS / FAIL / NOT TESTED |

## 23. Câu hỏi tự đánh giá

### Câu 1

Metric error rate tăng 8%, logs có nhiều dòng timeout. Có thể kết luận timeout là root cause không?

**Gợi ý:** Chưa. Đây là tương quan. Cần đối chiếu service, time window, trace, dependency và những khả năng khác.

### Câu 2

Prometheus dùng label service, Loki dùng service_name. Data link truyền var-service có đủ để Loki selector hoạt động không?

**Gợi ý:** Không tự động. Dashboard variable service phải được ánh xạ sang Loki selector service_name.

### Câu 3

Vì sao không truyền trace_id làm metric label?

**Gợi ý:** Cardinality tăng rất lớn. Dùng exemplars khi được hỗ trợ hoặc giữ trace ID trong logs/traces.

### Câu 4

Một điểm rate(counter[5m]) lúc 13:05 có lookback window nào?

**Gợi ý:** Khoảng 13:00–13:05. Log correlation cần bao phủ cửa sổ đó và có thể mở rộng để xem bối cảnh.

### Câu 5

LogQL count trả 200 entries, Prometheus increase trả 80 requests lỗi. Có nhất thiết một nguồn sai không?

**Gợi ý:** Không. Một request có thể ghi nhiều log lines; duplicate, retry và cách lọc khác nhau cũng làm số liệu khác.

### Câu 6

Link mở đúng dashboard nhưng No data. Nên kiểm tra gì trước?

**Gợi ý:** URL variables, label mapping, time range, selector độc lập trong Explore, tenant và permissions.

### Câu 7

Metric query đã sum by service. Có thể truyền route sang logs không?

**Gợi ý:** Không nếu query đã loại route. Cần giữ dimension ở query hoặc tạo panel chi tiết.

### Câu 8

Dashboard logs có thể mặc định mở All services khi link thiếu service không?

**Gợi ý:** Chỉ khi scope và quyền đã được kiểm soát. Nếu không, yêu cầu chọn service hoặc hiển thị trạng thái thiếu biến.

## 24. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Metric và logs dùng label names khác nhau nhưng không mapping | Link mở No data | Lập bảng mapping service/service_name, namespace... |
| Không giữ service trong PromQL aggregation | Không biết mở logs cho service nào | Giữ labels cần drilldown |
| Truyền service nhưng quên environment | Logs staging lẫn production | Truyền và lọc environment |
| Giữ dashboard range nhưng bỏ qua rate window | Bỏ sót logs trước timestamp điểm | Xem lookback window |
| Chỉ tìm đúng timestamp metric | Không thấy log trong cửa sổ liên quan | Mở time range phù hợp |
| Dùng = cho Multi-value variable | Selector không match nhiều services | Dùng regex matcher và formatter |
| All value không đúng regex | Query rỗng hoặc quá rộng | Cấu hình All value có kiểm soát |
| Link Explore tự ghép JSON URL state sai | Explore không mở đúng query | Tạo link bằng Grafana UI/share link |
| Dùng field macro sai context | Variable rỗng | Dùng picker và preview URL |
| Query LogQL count được gọi là request count | Sai đánh giá impact | Ghi rõ log entries; dùng request metric |
| HTTP 5xx được đồng nhất với log ERROR | Hai tập dữ liệu không khớp | Kiểm tra semantics và instrumentation |
| Correlation được coi là nhân quả | Kết luận root cause vội vàng | Đối chiếu traces/dependencies/changes |
| Không kiểm tra late arrival | Log bị bỏ sót | Absolute range, timestamp và ingest |
| Link thiếu biến mở toàn tenant | Query rộng và tốn tài nguyên | Bắt buộc chọn scope hoặc giới hạn All |
| Đưa secrets/PII vào URL | Rò rỉ qua history/logs | Chỉ truyền labels an toàn và áp RBAC |
| Dùng trace ID làm metric label | Cardinality bùng nổ | Dùng exemplars hoặc logs/traces |
| Chỉ thử một service | Link giữ nhầm giá trị ở row khác | Test ít nhất hai services và routes |
| Không thử Viewer | Link có thể vượt kỳ vọng quyền | Kiểm tra RBAC/data source permissions |
| Dùng một metric tổng hợp để suy users affected | Sai đơn vị impact | Dùng nguồn user/session phù hợp nếu được phép |

## 25. Checklist trước khi bàn giao dashboard

- [ ] Metric panel thể hiện rõ rate, error, duration hoặc resource signal.
- [ ] Query giữ các labels cần thiết để drilldown.
- [ ] Đã xác định mapping labels giữa Prometheus và Loki.
- [ ] Data link truyền đúng service, environment và dimensions cần thiết.
- [ ] Link giữ time range hoặc thời điểm metric được chọn theo đúng context.
- [ ] Rate/increase window được giải thích khi điều tra theo timestamp điểm.
- [ ] Dashboard logs có variables và selector đúng schema.
- [ ] Multi-value/All hoạt động trong phạm vi được phép.
- [ ] Explore link được tạo/kiểm tra bằng Grafana version mục tiêu.
- [ ] URL encoding không làm hỏng labels/route.
- [ ] No data có quy trình kiểm tra query độc lập, tenant, permissions và late arrival.
- [ ] Log entry count không bị gọi nhầm là request count.
- [ ] Correlation được trình bày như bằng chứng, không khẳng định nhân quả khi chưa đủ.
- [ ] Có đường mở raw logs và traces khi cần.
- [ ] RBAC và datasource permissions được kiểm tra với Viewer.
- [ ] Không có secrets hoặc PII trong URL parameters.
- [ ] Query limits và cardinality được xem xét.
- [ ] Đã thử nhiều services, routes, environment và time ranges.
- [ ] Kết quả chưa kiểm chứng được ghi NOT TESTED.

## 26. Tài liệu tham khảo

- [Grafana: Configure data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/) — tạo links từ field/series và sử dụng biến nội suy.
- [Grafana: Data link variables](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/#data-link-variables) — biến value, field, labels và time range trong data links.
- [Grafana: Correlations](https://grafana.com/docs/grafana/latest/explore/correlations/) — cấu hình liên kết giữa các data sources trong Explore.
- [Grafana Loki: Log queries](https://grafana.com/docs/loki/latest/query/log_queries/) — stream selectors, line filters và pipeline stages.
- [Grafana Loki: Metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/) — đếm log entries và tính metric từ logs.
- [Prometheus: Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — rate, increase, histogram_quantile và các hàm PromQL.

Tên menu, variable interpolation, URL state và khả năng correlation có thể thay đổi theo phiên bản Grafana/data source plugin. Hãy xác minh bằng link editor, query preview và data sources đang triển khai.

## 27. Ghi nhớ

**Metrics cho biết mức độ và phạm vi bất thường; logs cho biết những sự kiện cụ thể xuất hiện trong phạm vi đó.** Một liên kết hữu ích phải truyền đúng service/environment/route, giữ time range và ánh xạ đúng labels giữa Prometheus với Loki. Với metric rate, timestamp của điểm đại diện một cửa sổ nhìn lùi; logs cần được xem trong khoảng tương ứng, đồng thời phải tính đến event time và ingestion delay.

Hãy dùng data links hoặc dashboard variables để mở Loki Explore/Logs dashboard, kiểm tra query độc lập và đối chiếu log entries với metric signals. Log count không tự là request count; HTTP 5xx không tự đồng nghĩa log level ERROR; correlation không tự chứng minh nhân quả. Khi đánh giá mức ảnh hưởng, ghi rõ phạm vi, đơn vị, time window, bằng chứng metric/log và phần còn chưa xác định. Đây là nền tảng để người trực chuyển từ phát hiện bất thường sang điều tra có kiểm soát mà không làm sai lệch ý nghĩa dữ liệu.
