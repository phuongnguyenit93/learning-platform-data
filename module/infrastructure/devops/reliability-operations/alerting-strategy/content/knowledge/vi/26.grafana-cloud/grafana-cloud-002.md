# Chọn nguồn dữ liệu và biểu thức đánh giá phù hợp

Một cảnh báo tốt bắt đầu từ câu hỏi vận hành cần trả lời. Nếu muốn biết người dùng có hoàn tất thanh toán hay không, metric request và kết quả nghiệp vụ thường phù hợp hơn việc tìm chuỗi lỗi trong log. Nếu muốn biết vì sao request chậm, trace và log giúp tìm dependency gây trễ. Nếu muốn phát hiện một batch không publish dữ liệu đúng hạn, timestamp publish hoặc heartbeat thường rõ ràng hơn số log của job.

Grafana Cloud có thể tập trung nhiều loại telemetry như metrics, logs, traces và profiles. Chọn đúng data source và biểu thức đánh giá giúp cảnh báo phản ánh tác động thực, có thể giải thích và ổn định khi chạy theo lịch. Bài học này thuộc **DEVOPS_ALERTING_STRATEGY**, tập trung vào việc chọn nguồn dữ liệu và cách biến dữ liệu đó thành điều kiện alert có thể hành động.

## 1. Bắt đầu từ câu hỏi, sau đó mới chọn data source

Trước khi mở query editor, hãy viết một câu hỏi vận hành cụ thể:

- Người dùng có đang gặp lỗi hoặc timeout không?
- Tỷ lệ request tốt có đang vi phạm SLO không?
- Độ trễ p95 của một route có tăng bất thường không?
- Queue có đang tích tụ và xử lý chậm hơn deadline không?
- Job có publish dữ liệu mới đúng lịch không?
- Lỗi chỉ xuất hiện ở một dependency, region hay nhóm người dùng?

Mỗi câu hỏi cần một đơn vị đo, một phạm vi và một hành động. Ví dụ “CPU cao” là tín hiệu tài nguyên; “checkout không hoàn tất giao dịch trong thời hạn” là tác động dịch vụ. CPU có thể giúp giải thích nguyên nhân, nhưng chưa chắc là điều kiện tốt nhất để page.

### Các loại nguồn telemetry

| Nguồn | Dữ liệu điển hình | Ngôn ngữ truy vấn | Phù hợp nhất với |
|---|---|---|---|
| Metrics | Counter, gauge, histogram, summary | PromQL hoặc ngôn ngữ của backend | SLI/SLO, tỷ lệ lỗi, latency, saturation, queue age |
| Logs | Sự kiện có timestamp, severity và thuộc tính | LogQL với Loki; truy vấn riêng của backend khác | Phát hiện mẫu sự kiện, lỗi cụ thể, thông tin chẩn đoán |
| Traces | Span, parent-child, thời gian và dependency | TraceQL với Tempo | Điều tra đường đi request, dependency chậm, lỗi theo span |
| Profiles | Mẫu CPU, memory và stack | Truy vấn/filters của profiling backend | Điều tra tiêu thụ tài nguyên và hotspot trong code |
| Events / job state | Job run, deployment, publish, heartbeat | Query theo data source hoặc metric đã export | Deadline, tiến độ, trạng thái batch và thay đổi hệ thống |
| Cloud provider metrics | Load balancer, database, queue, instance và dịch vụ cloud | PromQL-compatible hoặc query của provider | Sức khỏe dịch vụ cloud và dependency hạ tầng |

Trong Grafana Cloud, Metrics thường được truy vấn qua backend tương thích Prometheus, Logs qua Loki/LogQL và Traces qua Tempo/TraceQL. Tên sản phẩm, tính năng và cú pháp có thể thay đổi theo integration hoặc phiên bản. Hãy xác minh data source thực tế đang cấu hình trong workspace trước khi triển khai rule.

## 2. Chọn metrics cho điều kiện định lượng

Metrics là lựa chọn mặc định tốt khi câu hỏi có thể diễn đạt bằng số đo theo thời gian. Chúng hỗ trợ tổng hợp, tính rate, percentile và so sánh với ngưỡng.

Các dạng metric thường gặp:

- **Counter:** tổng số request, lỗi, retry hoặc message đã xử lý; thường dùng hàm rate hoặc increase.
- **Gauge:** queue depth, số worker đang chạy, timestamp publish gần nhất, số connection đang mở.
- **Histogram:** phân bố latency hoặc kích thước request; có thể tính percentile từ bucket.
- **Summary:** thống kê quantile được tạo tại client; cần hiểu cách tổng hợp trước khi cộng giữa instance.

Chọn counter cho số sự kiện tích lũy, gauge cho trạng thái hiện tại và histogram khi cần phân tích phân bố. Không dùng gauge thay counter nếu muốn đo tốc độ phát sinh; không cộng trực tiếp quantile từ summary của nhiều instance như thể chúng là histogram.

### Ví dụ: tỷ lệ lỗi request

Giả sử metric http_requests_total có labels service, route, environment và status. Với request production, error ratio trong 5 phút:

~~~promql
sum by (service, route) (
  rate(http_requests_total{
    environment="production",
    status=~"5.."
  }[5m])
)
/
sum by (service, route) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

Tử số và mẫu số phải cùng ranh giới đo, cùng loại traffic và cùng phạm vi. Nếu SLI xem timeout hoặc một số 429 là request xấu, hãy đưa các kết quả đó vào metric bad theo hợp đồng thay vì chỉ giả định mọi 5xx là toàn bộ lỗi.

Không để mẫu số bằng 0 bị hiểu thành dịch vụ hoàn hảo. Cần xử lý no traffic hoặc telemetry missing riêng; nếu dùng volume gate, hãy giữ một alert độc lập cho thao tác quan trọng có ít request.

### Ví dụ: p95 latency từ histogram

Với histogram http_request_duration_seconds_bucket:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, route) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

Biểu thức này ước lượng p95 theo bucket. Nhãn le phải được giữ khi tổng hợp bucket; nếu bỏ nhãn này, histogram không còn đủ thông tin để tính quantile. Chỉ giữ labels cần phân tích để tránh tạo quá nhiều alert instance.

### Ví dụ: SLO burn rate

Nếu error budget ratio là 0,001 cho SLO 99,9%, burn rate bằng error ratio chia cho 0,001. Một rule có thể dùng recording rule đã chuẩn hóa:

~~~promql
service:checkout_error_ratio:rate5m / 0.001
~~~

Burn rate giúp đánh giá tốc độ tiêu thụ ngân sách lỗi, nhưng phải dùng đúng SLI và kỳ SLO. Không áp dụng một hằng số chung cho mọi service.

## 3. Chọn logs khi cần nhận diện sự kiện cụ thể

Logs phù hợp khi điều kiện alert gắn với một sự kiện có ý nghĩa, ví dụ:

- Job phát ra thông báo publish_failed.
- Một connector liên tục từ chối xác thực.
- Ứng dụng ghi nhận lỗi schema hoặc migration.
- Một thao tác nghiệp vụ thất bại với loại nguyên nhân cụ thể.

Với Loki, LogQL thường bắt đầu bằng stream selector dựa trên labels có cardinality thấp, sau đó lọc nội dung hoặc parse structured log.

### Ví dụ: đếm sự kiện thanh toán thất bại

~~~logql
sum by (service) (
  count_over_time(
    {service="checkout", environment="production"}
    |= "payment_failed"
    [5m]
  )
)
~~~

Nếu log có JSON ổn định, có thể parse trường:

~~~logql
sum by (service) (
  count_over_time(
    {service="checkout", environment="production"}
    | json
    | event="payment_failed"
    [5m]
  )
)
~~~

Đây là số sự kiện log, không nhất thiết là số logical request lỗi. Một request có thể ghi nhiều log; sampling hoặc mất log cũng có thể làm số đếm thấp hơn thực tế. Nếu cần SLI availability, ưu tiên metric request được instrument đúng ranh giới. Dùng log alert để phát hiện một lớp sự kiện hoặc lỗi cụ thể và để bổ sung ngữ cảnh điều tra.

### Labels của Loki và cardinality

Nên dùng labels ổn định như service, environment, cluster hoặc region để chọn stream. Các giá trị như request ID, user ID, order ID hoặc trace ID thường có cardinality rất cao; chúng nên nằm trong structured metadata hoặc nội dung log nếu backend hỗ trợ, không nên biến thành stream label mặc định.

Alert từ logs cần có giới hạn số lượng, cửa sổ thời gian và điều kiện phân loại rõ ràng. Một dòng ERROR có thể là lỗi được xử lý hoặc lỗi client không ảnh hưởng dịch vụ. Hãy lọc event có ý nghĩa vận hành và đo số lần theo cửa sổ.

## 4. Chọn traces để hiểu dependency và đường đi request

Trace thể hiện một request đi qua các service và span con. Nó hữu ích để trả lời:

- Thời gian bị tiêu tốn ở service nào?
- Database, cache hay downstream API nào đang chậm?
- Lỗi xuất hiện ở span nào trong một trace?
- Một nhóm request cụ thể có đi qua dependency bất thường không?

Với Grafana Tempo, TraceQL có thể lọc trace theo resource và span attributes. Ví dụ minh họa:

~~~traceql
{ resource.service.name = "checkout" && status = error }
~~~

Cú pháp và tên thuộc tính phụ thuộc phiên bản Tempo, cấu trúc instrumentation và schema span. Kiểm tra query editor của data source để dùng đúng trường đã được gửi.

### Traces không phải lúc nào cũng là nguồn tốt nhất để page

Tracing thường có sampling. Nếu chỉ một phần request được giữ lại, số trace lỗi quan sát được không tương đương số request lỗi thực. Tail sampling có thể ưu tiên trace lỗi nhưng vẫn cần hiểu policy và giới hạn lưu trữ. Vì vậy:

- Dùng metric request hoặc SLI làm tín hiệu chính cho availability và burn rate.
- Dùng trace để xác định dependency, span và nguyên nhân.
- Dùng exemplars hoặc liên kết từ metric tới trace để chuyển từ tín hiệu tổng hợp sang ví dụ cụ thể.
- Không diễn giải trace count như request count nếu sampling không đảm bảo đầy đủ.

## 5. Profiles và cloud metrics phục vụ câu hỏi khác nhau

Profiles giúp tìm đoạn code tiêu thụ CPU hoặc memory; chúng thường hữu ích sau khi latency hoặc saturation đã tăng. Profile không trực tiếp chứng minh người dùng đang gặp lỗi. Hãy dùng nó làm nguồn điều tra hoặc tín hiệu bổ trợ.

Cloud provider metrics có thể đo connection count, throttling, queue depth, storage latency hoặc trạng thái load balancer. Chúng giúp theo dõi dependency do nhà cung cấp quản lý. Tuy nhiên, metric hạ tầng cần được liên kết với SLI dịch vụ:

- Database connection count cao có thể là dấu hiệu áp lực, nhưng connection pool cao chưa chắc gây tác động.
- Queue depth tăng có thể bình thường trong giờ cao điểm; queue age hoặc deadline miss thường gần với trải nghiệm hơn.
- Instance CPU cao có thể không ảnh hưởng request nếu còn capacity; CPU thấp cũng không chứng minh API khả dụng.

Chọn metric thể hiện tác động hoặc giới hạn sắp chạm, rồi dùng cloud metric để xác định nguyên nhân.

## 6. Khi nào cần nhiều data source?

Một cảnh báo có thể dùng một nguồn chính và nhiều nguồn hỗ trợ. Ví dụ:

| Câu hỏi | Nguồn chính | Nguồn bổ sung |
|---|---|---|
| Checkout có đang lỗi vượt SLO? | Request metrics | Logs, traces |
| Job có publish đúng deadline? | Publish timestamp/job state | Logs, queue metrics |
| Database có làm chậm API? | API latency hoặc error SLI | Database metrics, traces |
| Một region có bị ảnh hưởng? | SLI phân vùng region | Synthetic probe từ nhiều vị trí |
| Có lỗi schema mới sau deploy? | Validation counter | Logs, deployment events |

Không cần buộc mọi tín hiệu thành một biểu thức phức tạp. Một alert chính có thể phát theo SLI; dashboard và runbook hiển thị các nguồn bổ sung để điều tra. Cách này giữ điều kiện page dễ hiểu và tránh phụ thuộc quá nhiều backend.

### Kết hợp nhiều query trong Grafana

Grafana-managed alert rule có thể truy vấn data source rồi dùng expression để xử lý kết quả. Một pipeline phổ biến:

1. **Query A:** lấy error ratio theo service và route từ Prometheus.
2. **Expression B – Reduce:** lấy giá trị cần đánh giá từ chuỗi thời gian, ví dụ Last hoặc Max.
3. **Expression C – Threshold:** kiểm tra giá trị B có vượt ngưỡng hay không.
4. **Alert condition:** chọn C làm điều kiện firing.

Chọn phép Reduce theo ý nghĩa metric:

| Phép Reduce | Khi phù hợp | Rủi ro nếu chọn sai |
|---|---|---|
| Last | Giá trị hiện tại như queue depth hoặc gauge | Một mẫu cuối bị nhiễu có thể gây cảnh báo |
| Max | Không muốn bỏ lỡ spike trong cửa sổ | Một spike rất ngắn có thể tạo false positive |
| Min | Kiểm tra giá trị tối thiểu hoặc availability probe | Có thể page vì một lần probe lỗi đơn lẻ |
| Mean | Đánh giá mức trung bình trong cửa sổ | Có thể che spike ngắn nhưng nghiêm trọng |
| Sum | Đếm tổng sự kiện hoặc lượng công việc | Chỉ đúng khi query trả chuỗi có ý nghĩa cộng được |

Nếu query trả nhiều series, Reduce thường được áp dụng cho từng series và labels được giữ làm alert dimensions. Không xóa labels quan trọng quá sớm; nếu gộp mọi route/region thành một giá trị, người trực sẽ không biết phạm vi ảnh hưởng.

### Join hoặc math giữa nhiều nguồn

Grafana expressions có thể thực hiện phép toán hoặc kết hợp query trong những trường hợp được hỗ trợ. Trước khi chia hoặc join:

- Hai query phải cùng đơn vị hoặc được chuyển đổi đúng.
- Timestamp và time range cần tương thích.
- Labels phải khớp hoặc được chuẩn hóa rõ ràng.
- Không ghép series theo một label không duy nhất.
- Xác định hành vi khi một phía không có dữ liệu.

Ví dụ chia error count cho request count từ hai nguồn khác nhau có thể sai nếu một nguồn dùng logical request, nguồn kia đếm từng attempt. Ưu tiên tính SLI trong cùng nguồn và cùng ranh giới đo; dùng nguồn thứ hai để đối chiếu.

## 7. Chọn loại alert rule phù hợp

Grafana hỗ trợ các cách quản lý alert rule khác nhau tùy data source:

**Grafana-managed alert rule** được đánh giá bởi Grafana Alerting. Nó có thể dùng query từ data source được hỗ trợ và expressions để Reduce, Math hoặc Threshold. Cách này phù hợp khi cần kết hợp data source hoặc dùng notification policy và contact point của Grafana.

**Data source-managed alert rule** được đánh giá tại backend hỗ trợ rule, chẳng hạn Prometheus-compatible backend. Rule thường dùng ngôn ngữ truy vấn và cơ chế evaluation của backend đó. Cách này phù hợp khi muốn quản lý rule gần dữ liệu, dùng recording rule hoặc quy trình Prometheus hiện có.

Không phải mọi data source đều hỗ trợ cả hai kiểu. Khả năng provisioning, expression và trạng thái no-data/error phụ thuộc phiên bản Grafana và plugin. Hãy xác nhận loại rule có thể dùng trước khi thiết kế.

### Ví dụ Grafana-managed rule

Một rule đơn giản có thể có cấu trúc:

~~~text
Query A: Prometheus
  Error ratio theo service, route

Expression B: Reduce
  Input: A
  Function: Last

Expression C: Threshold
  Input: B
  Condition: Above 0.02

Alert condition: C
Pending period: 2m
Evaluation interval: 1m
~~~

Đây là sơ đồ cấu hình, không phải file provisioning đầy đủ. Với rule nhiều chiều, kiểm tra preview để chắc chắn mỗi service/route tạo đúng alert instance. Đừng dùng dashboard variable hoặc template variable chỉ tồn tại khi người dùng mở dashboard; alert evaluation chạy độc lập.

### Ví dụ Prometheus-managed rule

~~~yaml
groups:
  - name: checkout-sli
    interval: 1m
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          (
            sum by (service, route) (
              rate(http_requests_total{
                service="checkout",
                environment="production",
                status=~"5.."
              }[5m])
            )
            /
            sum by (service, route) (
              rate(http_requests_total{
                service="checkout",
                environment="production"
              }[5m])
            )
          ) > 0.02
        for: 2m
        labels:
          severity: page
          owner_team: payments
        annotations:
          summary: "Checkout error ratio vượt 2%"
          description: "Kiểm tra SLI, route và dependency của checkout."
~~~

Ví dụ giả định metric có labels như trong biểu thức và mọi 5xx được xem là bad. Ngưỡng, for và evaluation interval cần được hiệu chỉnh theo SLO và đặc tính lưu lượng thực tế.

## 8. Chọn thời gian truy vấn và evaluation phù hợp

Một query đúng nhưng dùng cửa sổ không phù hợp vẫn có thể tạo cảnh báo kém:

- Cửa sổ quá ngắn làm rate thiếu mẫu và dao động.
- Cửa sổ quá dài làm chậm phát hiện.
- Evaluation interval quá dày tạo tải query mà không tăng chất lượng tín hiệu.
- Query range không đủ dữ liệu để tính rate hoặc percentile.
- Dashboard range và alert evaluation range khác nhau, khiến kết quả preview khó so sánh.

Với counter, hàm rate cần đủ samples trong range vector. Chọn cửa sổ phù hợp với scrape interval và lưu lượng. Với batch job, cửa sổ cần bao phủ lịch chạy và thời gian cho phép. Với synthetic check mỗi phút, alert cần tính tới chu kỳ probe và số lần thất bại mong muốn.

Hãy xem xét:

| Thành phần | Câu hỏi |
|---|---|
| Scrape / ingest interval | Dữ liệu mới xuất hiện bao lâu một lần? |
| Query range | Có đủ samples để tính toán ổn định không? |
| Evaluation interval | Rule cần được đánh giá thường xuyên tới mức nào? |
| Pending period / for | Điều kiện phải duy trì bao lâu trước khi firing? |
| Recovery behavior | Cần điều kiện ổn định bao lâu để resolved? |
| Data retention | Có đủ lịch sử cho cửa sổ dài và baseline không? |

Đừng đặt pending period dài hơn thời gian người dùng có thể chấp nhận lỗi. Với sự cố nghiêm trọng, dùng một guardrail nhanh riêng thay vì kéo dài toàn bộ cửa sổ.

## 9. Xử lý No Data và Error đúng cách

Trong Grafana Alerting, query có thể trả dữ liệu bình thường, không có data hoặc lỗi khi thực thi. Đây là các trạng thái khác nhau:

- **Normal:** query trả kết quả và điều kiện không vi phạm.
- **Pending/Firing:** điều kiện vượt ngưỡng và duy trì theo thời gian cấu hình.
- **No Data:** query chạy nhưng không có series hoặc không có điểm dữ liệu phù hợp.
- **Error:** query hoặc evaluation thất bại.
- **Resolved:** điều kiện đã trở lại bình thường theo policy.

Không mặc định No Data là Normal. Nếu metric biến mất do exporter chết, alert availability có thể im lặng dù hệ thống đang lỗi. Ngược lại, một dataset không có traffic vào ban đêm có thể không cần page.

### Thiết kế No Data theo loại tín hiệu

| Tín hiệu | No Data có thể có nghĩa | Hành động phù hợp |
|---|---|---|
| Request metrics của service hoạt động liên tục | Exporter, scrape hoặc đường metric lỗi | Alert telemetry health; đối chiếu ingress/synthetic |
| Metric của batch theo lịch | Job chưa chạy, exporter mất hoặc lịch không có run | So sánh deadline và expected schedule |
| Synthetic check | Probe không chạy hoặc kết quả không được ingest | Kiểm tra probe runner và alert pipeline |
| Log query | Không có event phù hợp hoặc log ingestion bị gián đoạn | Kiểm tra log volume/agent health và semantics |
| Trace query | Không có trace do sampling hoặc không có request | Không kết luận service khỏe chỉ từ trace absence |

Tách cảnh báo “service không khỏe” khỏi “không thể quan sát service”. Cả hai đều cần xử lý nhưng có owner và runbook khác nhau.

### Kiểm tra metric bị mất

Với Prometheus-compatible data source, có thể dùng absent_over_time hoặc metric up để phát hiện telemetry không còn được scrape:

~~~promql
absent_over_time(
  http_requests_total{service="checkout"}[10m]
)
~~~

Hoặc kiểm tra target:

~~~promql
up{job="checkout"} == 0
~~~

Các biểu thức này cần labels và target thực tế. up bằng 0 chỉ phát hiện target đã được scrape nhưng thất bại; nếu target biến mất khỏi service discovery, cần kiểm tra series absence hoặc discovery health.

## 10. Thiết kế labels và đơn vị nhất quán

Alert dimensions cần đủ để định tuyến và điều tra:

- service: dịch vụ chịu tác động.
- environment: production, staging hoặc môi trường khác.
- region: phạm vi địa lý.
- route hoặc operation: hành trình/API bị ảnh hưởng.
- owner_team: đội chịu trách nhiệm.
- severity: mức phản ứng.

Labels phải ổn định, có danh mục và không chứa dữ liệu nhạy cảm. Không đưa request ID, user ID, email, raw URL hoặc timestamp vào labels. Các trường này làm tăng cardinality và có thể tạo quá nhiều alert instance.

Đơn vị cũng cần nhất quán:

- Latency: giây hoặc millisecond, chuyển đổi rõ ràng.
- Throughput: request/giây hoặc event/giây.
- Queue age: giây.
- Error ratio: tỷ lệ từ 0 đến 1 hoặc phần trăm, không trộn hai dạng.
- Byte/size: dùng đơn vị nhất quán giữa query và threshold.

Nếu query trả latency bằng giây nhưng threshold được nhập theo millisecond, alert có thể không bao giờ firing hoặc luôn firing.

## 11. Dùng recording rules cho biểu thức lặp lại

Khi nhiều dashboard và alert cần cùng một SLI, hãy cân nhắc recording rule để tính một lần và tái sử dụng. Điều này giúp:

- Giữ một định nghĩa metric chuẩn.
- Giảm query phức tạp lặp lại.
- Dễ kiểm tra và so sánh giữa dashboard và alert.
- Có thể cải thiện hiệu năng khi query gốc tốn kém.

Ví dụ recording rule:

~~~yaml
groups:
  - name: service-sli-recording
    interval: 1m
    rules:
      - record: service:request_error_ratio:rate5m
        expr: |
          sum by (service, route, region) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
          /
          sum by (service, route, region) (
            rate(http_requests_total[5m])
          )
~~~

Tên metric ghi nhận nên mô tả phép tính và cửa sổ. Tài liệu hóa labels, đơn vị, traffic scope và cách phân loại lỗi. Không tái sử dụng một recording rule nếu các service có định nghĩa “bad request” khác nhau.

## 12. Quy trình chọn nguồn và viết biểu thức

Thực hiện theo trình tự:

1. **Nêu tác động:** mô tả điều người dùng hoặc người trực cần biết.
2. **Chọn SLI:** request success, latency, freshness, queue age hoặc business outcome.
3. **Chọn nguồn chính:** metrics cho số đo liên tục; logs cho event cụ thể; traces cho dependency; events cho job/deploy state.
4. **Xác định schema:** tên metric/label, log fields, span attributes, đơn vị và owner.
5. **Viết query nhỏ:** lọc đúng service/environment và kiểm tra dữ liệu thô trước.
6. **Tổng hợp đúng:** dùng rate/increase, histogram quantile, count_over_time hoặc expression phù hợp.
7. **Kiểm tra labels:** giữ chiều cần routing và tránh cardinality cao.
8. **Chọn evaluation:** time range, interval, pending period và recovery.
9. **Xác định No Data/Error:** quy định rõ mỗi trạng thái và đường cảnh báo telemetry.
10. **Kiểm thử lịch sử:** chạy query trên thời gian có incident và khoảng bình thường.
11. **Kiểm thử delivery:** xác nhận alert tới đúng owner, contact point và notification policy.
12. **Ghi runbook:** nêu dashboard, query, dependency và hành động đầu tiên.

## 13. Kiểm thử biểu thức trước khi bật paging

Một query hiển thị đẹp trên dashboard chưa chắc phù hợp cho alert. Trước khi bật rule, hãy kiểm tra:

- Query trả series đúng cho từng service, route và region.
- Tử số/mẫu số dùng cùng traffic scope và ranh giới đo.
- Unit của query khớp threshold.
- Hàm rate có đủ samples và xử lý counter reset đúng.
- Histogram giữ nhãn bucket cần thiết.
- Log query đếm event có ý nghĩa, không đếm mọi dòng ERROR.
- Trace query không bị hiểu nhầm là số request đầy đủ khi có sampling.
- Reduce function phản ánh đúng mục tiêu: Last, Max, Min, Mean hoặc Sum.
- Threshold đúng chiều và đúng scale.
- No Data, Error và metric absence được thử riêng.
- Query không phụ thuộc dashboard variable hoặc user session.
- Alert instance giữ labels cần cho routing và runbook.

### Bộ tình huống kiểm thử tối thiểu

| Tình huống | Kết quả mong đợi |
|---|---|
| Dữ liệu bình thường | Rule Normal |
| Metric vượt ngưỡng liên tục | Pending rồi Firing đúng thời gian |
| Spike ngắn dưới pending period | Không page nếu policy yêu cầu duy trì |
| Metric biến mất | No Data hoặc telemetry alert theo thiết kế |
| Data source lỗi | Error state và kênh thông báo phù hợp |
| Một route lỗi, route khác tốt | Chỉ alert instance của route bị ảnh hưởng |
| Một region lỗi | Labels và route giữ đúng region |
| Dữ liệu phục hồi | Resolved sau điều kiện recovery |
| Query trả nhiều series | Không bị gộp nhầm thành một alert |
| Receiver không gửi được | Delivery failure được phát hiện bằng kiểm thử pipeline riêng |

## 14. Những lỗi thường gặp khi chọn data source

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Dùng log count làm SLI request | Một request ghi nhiều log hoặc log bị sampling | Dùng request metrics tại ranh giới chuẩn |
| Dùng trace count như request count | Sampling làm sai tỷ lệ | Dùng metrics cho SLI, trace cho điều tra |
| Page theo CPU mà không có tác động | Nhiều cảnh báo không cần hành động | Liên kết saturation với latency, errors hoặc queue age |
| Query không giữ labels | Không biết service/route/region nào lỗi | Giữ dimensions cần thiết tới alert instance |
| Join hai nguồn khác semantics | Tỷ lệ hoặc phép toán sai | Chuẩn hóa đơn vị, thời gian và ranh giới đo |
| Xem No Data là Normal | Mất telemetry làm cảnh báo im lặng | Quy định No Data và telemetry health riêng |
| Dùng raw ID làm label | Cardinality và số alert tăng mạnh | Dùng label ổn định, đưa ID vào log/trace |
| Dùng dashboard variable trong alert | Evaluation độc lập không có giá trị biến | Viết query với labels và scope tĩnh rõ ràng |
| Chọn Reduce Max cho mọi metric | Một spike đơn lẻ tạo page | Chọn Reduce theo ý nghĩa tín hiệu |
| Không thử Error state | Data source outage không được nhận diện | Mô phỏng query error và kiểm tra notification |

## 15. Checklist chọn data source và expression

### Nguồn dữ liệu

- [ ] Câu hỏi vận hành và tác động người dùng đã rõ.
- [ ] Data source có telemetry đúng ranh giới và độ phủ cần thiết.
- [ ] Metrics, logs, traces, profiles và events được dùng đúng vai trò.
- [ ] Sampling, retention và ingest delay đã được hiểu.
- [ ] Schema, labels, fields, span attributes và units đã được xác nhận.
- [ ] Owner của data source và pipeline ingestion đã rõ.

### Biểu thức đánh giá

- [ ] Query đúng phạm vi service/environment/region.
- [ ] Công thức và phép tổng hợp phù hợp với loại metric.
- [ ] Không chia cho zero hoặc biến no data thành zero một cách vô tình.
- [ ] Labels cần routing được giữ lại.
- [ ] Reduce, Math và Threshold có semantics rõ.
- [ ] Evaluation interval, time range và pending period phù hợp.
- [ ] No Data và Error có hành vi được định nghĩa.
- [ ] Có recording rule nếu phép tính được dùng lặp lại.

### Vận hành

- [ ] Đã replay query trên dữ liệu bình thường và incident.
- [ ] Đã thử metric absence và data source error.
- [ ] Alert có owner, dashboard và runbook.
- [ ] Đã xác nhận contact point và notification policy.
- [ ] Có kiểm thử thông báo firing và resolved.

## 16. Bài tập tự kiểm tra

Một dịch vụ checkout có ba tín hiệu:

- Prometheus metric ghi nhận 12.000 request trong 5 phút, trong đó 240 request trả kết quả bad.
- Loki có 600 dòng log chứa chuỗi payment_failed.
- Tempo lưu 150 trace lỗi, nhưng tracing đang lấy mẫu 20% request.

**Câu hỏi 1:** Nguồn nào phù hợp nhất để tính error ratio của request?

**Đáp án gợi ý:** Prometheus metric, vì nó đếm request theo một ranh giới đo đã định nghĩa. Error ratio là 240 / 12.000 = 2%.

**Câu hỏi 2:** Có thể kết luận có 600 request thanh toán thất bại từ log count không?

**Đáp án gợi ý:** Không. Một request có thể ghi nhiều dòng log; log có thể bị sampling hoặc thiếu. Cần xác định event semantics và correlation trước khi dùng làm số request.

**Câu hỏi 3:** Có thể lấy 150 trace lỗi chia cho 12.000 request để tính error ratio không?

**Đáp án gợi ý:** Không. Trace chỉ lấy mẫu 20%, nên số trace quan sát không phải số request lỗi đầy đủ. Dùng trace để điều tra span và dependency.

**Câu hỏi 4:** Nếu Grafana query trả No Data, có thể xem checkout đang khỏe không?

**Đáp án gợi ý:** Không. Kiểm tra traffic thực, scrape/ingestion, data source và synthetic journey. No Data là trạng thái quan sát riêng.

**Câu hỏi 5:** Với Grafana-managed rule, nên làm gì sau query A?

**Đáp án gợi ý:** Reduce theo đúng ý nghĩa chuỗi thời gian, giữ labels cần thiết, rồi áp Threshold với đơn vị phù hợp. Kiểm tra preview cho từng alert instance và thử cả No Data/Error.

## Ghi nhớ

Chọn data source theo câu hỏi vận hành: metrics cho SLI và số đo định lượng, logs cho sự kiện, traces cho đường đi và dependency, profiles cho điều tra tài nguyên, events cho trạng thái job và thay đổi. Chọn expression theo semantics của dữ liệu, giữ đúng đơn vị và labels, hiểu sampling và ingest delay, đồng thời định nghĩa No Data/Error như các trạng thái riêng. Một alert nên có nguồn chính dễ giải thích; các nguồn khác bổ sung bằng chứng và runbook. Kiểm thử query trên dữ liệu bình thường, incident, metric absence và data source failure trước khi bật paging.
