# Xây dựng bảng theo dõi sức khỏe và hành trình nghiệp vụ quan trọng

Một dashboard vận hành tốt phải giúp người trực trả lời nhanh hai câu hỏi: dịch vụ có đang phục vụ người dùng bình thường không, và nếu có vấn đề thì luồng nghiệp vụ nào đang bị ảnh hưởng? CPU, memory, request rate hay trạng thái pod chỉ mô tả một phần tình trạng kỹ thuật. Một hệ thống vẫn có thể có CPU thấp và tất cả pod đều Ready nhưng người dùng không thể hoàn tất thanh toán vì một dependency lỗi, một bước xử lý bị kẹt hoặc dữ liệu chưa đồng bộ.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, dashboard cần kết nối sức khỏe kỹ thuật với kết quả nghiệp vụ. Nhóm xây dựng bảng theo dõi để phát hiện suy giảm, xác định phạm vi ảnh hưởng, điều tra nguyên nhân và xác minh phục hồi. Các biểu đồ phải dựa trên SLI/SLO, hành trình người dùng, telemetry có nguồn gốc rõ ràng và runbook mà người trực có thể hành động theo.

## Dashboard vận hành cần trả lời điều gì?

Một dashboard không chỉ là tập hợp biểu đồ. Mỗi bảng theo dõi cần có đối tượng sử dụng, quyết định cần hỗ trợ và hành động tiếp theo khi dữ liệu bất thường.

| Câu hỏi | Thông tin cần có | Quyết định được hỗ trợ |
|---|---|---|
| Dịch vụ có đang phục vụ không? | Availability, tỷ lệ request thành công, latency, traffic | Xác định sự cố đang xảy ra và mức độ ảnh hưởng |
| Người dùng có hoàn tất nghiệp vụ không? | Success rate, conversion, số giao dịch hoàn tất, bước bị bỏ dở | Xác định luồng nghiệp vụ đang hỏng dù hạ tầng có vẻ khỏe |
| Suy giảm bắt đầu từ đâu? | Dependency latency/error, trace, queue age, database và network signals | Khoanh vùng thành phần gây lỗi |
| Tình trạng có vượt SLO không? | SLI theo cửa sổ thời gian, error budget và burn rate | Quyết định ưu tiên xử lý và kiểm soát release |
| Có đủ năng lực phục vụ không? | Saturation, backlog, capacity headroom và xu hướng tăng | Giảm tải, mở rộng hoặc điều chỉnh workload |
| Sau thay đổi, dịch vụ đã phục hồi chưa? | Release annotation, health checks, business synthetic checks | Tiếp tục rollout, dừng rollout hoặc rollback |

Một dashboard có ích cần dẫn người xem từ tín hiệu tổng quan đến bằng chứng chi tiết. Người trực không nên phải mở hàng chục biểu đồ không liên quan để biết dịch vụ nào đang ảnh hưởng người dùng.

## Phân biệt sức khỏe kỹ thuật và sức khỏe nghiệp vụ

### Sức khỏe kỹ thuật

Sức khỏe kỹ thuật phản ánh khả năng các thành phần hệ thống xử lý tải và giao tiếp với nhau. Các tín hiệu thường dùng:

- Request rate hoặc throughput.
- Error rate, timeout, connection reset và retry.
- Latency theo phân vị p50, p95, p99.
- CPU, memory, disk I/O, network và connection pool.
- Số instance/pod healthy, restart, eviction và readiness.
- Queue depth, oldest message age và consumer lag.
- Database connection, query latency, lock và replication lag.
- Dependency health, circuit breaker state và external provider response.

Các tín hiệu này giúp giải thích hệ thống đang chịu tải như thế nào và thành phần nào có dấu hiệu suy giảm. Tuy nhiên, một chỉ số tài nguyên đơn lẻ không thể đại diện cho trải nghiệm người dùng. CPU cao có thể là một đợt batch bình thường; CPU thấp có thể xuất hiện khi request bị chặn ở một dependency không phản hồi.

### Sức khỏe nghiệp vụ

Sức khỏe nghiệp vụ cho biết người dùng có hoàn thành mục tiêu của họ hay không. Ví dụ:

- Tỷ lệ tạo đơn thành công trên tổng số yêu cầu hợp lệ.
- Tỷ lệ thanh toán được xác nhận trên số payment intent đã gửi.
- Thời gian từ lúc tiếp nhận đơn đến lúc đơn chuyển sang trạng thái xử lý.
- Số giao dịch đang ở trạng thái pending quá thời hạn.
- Tỷ lệ upload hoàn tất và số file không thể truy cập sau khi upload.
- Tỷ lệ đăng nhập thành công, phân biệt lỗi người dùng với lỗi hệ thống.
- Số message nghiệp vụ chưa được xử lý và tuổi của message lâu nhất.
- Tỷ lệ đối soát khớp giữa hệ thống nguồn và hệ thống đích.

Một metric nghiệp vụ phải có định nghĩa rõ ràng về sự kiện bắt đầu, sự kiện kết thúc, mẫu số, điều kiện loại trừ và trạng thái cuối. Ví dụ “tỷ lệ thanh toán thành công” cần nói rõ tính trên payment intent hợp lệ, lần thử thanh toán hay đơn hàng; nếu thay đổi mẫu số giữa các dashboard, người xem có thể hiểu sai xu hướng.

### Kết hợp hai góc nhìn

Dashboard sức khỏe nên đặt kết quả người dùng cạnh tín hiệu kỹ thuật liên quan. Khi tỷ lệ hoàn tất đơn giảm, người trực có thể xem tiếp latency của payment provider, số request 429/5xx, connection pool và queue backlog. Cách bố trí này giúp trả lời cả “đang hỏng ở đâu?” lẫn “người dùng bị ảnh hưởng thế nào?”.

## Chọn hành trình nghiệp vụ quan trọng

Một hành trình nghiệp vụ là chuỗi bước mà người dùng hoặc hệ thống phải hoàn thành để đạt một kết quả có ý nghĩa. Không nên theo dõi mọi event trong sản phẩm như nhau. Hãy ưu tiên hành trình có tác động trực tiếp đến doanh thu, dữ liệu, nghĩa vụ pháp lý, trải nghiệm cốt lõi hoặc cam kết dịch vụ.

Ví dụ hành trình đặt hàng:

~~~mermaid
flowchart TD
    A[Người dùng bắt đầu checkout] --> B[Xác thực giỏ hàng]
    B --> C[Giữ tồn kho]
    C --> D[Tạo payment intent]
    D --> E[Xác nhận thanh toán]
    E --> F[Tạo đơn hoàn tất]
    F --> G[Gửi xác nhận cho người dùng]
~~~

Với mỗi bước, xác định:

- Tên bước và định danh event ổn định.
- Điều kiện bắt đầu, thành công, thất bại và hủy hợp lệ.
- Owner của thành phần xử lý.
- Dependency bắt buộc và dependency tùy chọn.
- Thời gian kỳ vọng để hoàn thành.
- Cách liên kết bước với request, trace hoặc business transaction.
- Cách phát hiện trạng thái bị kẹt hoặc kết quả không xác định.

Hành trình cần phản ánh quy trình thực tế. Nếu một bước chạy bất đồng bộ, không nên coi việc enqueue message là nghiệp vụ đã hoàn tất nếu người dùng chỉ nhận được kết quả sau khi consumer xử lý xong. Cần phân biệt “đã tiếp nhận”, “đang xử lý” và “đã hoàn tất”.

## Xây dựng SLI cho sức khỏe và hành trình

Service Level Indicator (SLI) là chỉ số đo mức dịch vụ thực tế theo một định nghĩa cụ thể. SLI nên được chọn từ góc nhìn người dùng hoặc consumer, sau đó liên kết với các tín hiệu kỹ thuật để hỗ trợ điều tra.

### Availability và success rate

Với một API, có thể định nghĩa:

~~~text
Success rate =
  số request hợp lệ hoàn tất thành công
  / tổng số request hợp lệ được ghi nhận
~~~

Phải xác định rõ lỗi nào thuộc trách nhiệm dịch vụ. Ví dụ, request bị từ chối vì dữ liệu đầu vào không hợp lệ có thể không phải lỗi availability của nền tảng; request hợp lệ nhưng thất bại do database hoặc dependency có thể phải tính là lỗi dịch vụ. Không nên loại bỏ quá nhiều status code chỉ để dashboard trông xanh.

### Latency

Latency cần đo ở ranh giới mà người dùng hoặc consumer cảm nhận. Với API đồng bộ, đo từ lúc nhận request đến khi trả response. Với tác vụ bất đồng bộ, đo cả thời gian chờ trong queue và thời gian xử lý.

Không chỉ dùng average. Một số ít request rất chậm có thể ảnh hưởng nặng đến nhóm người dùng cụ thể nhưng bị trung bình che khuất. Nên theo dõi p50, p95 và p99, đồng thời phân đoạn theo endpoint hoặc nhóm nghiệp vụ có ý nghĩa.

### Freshness và completion time

Với dữ liệu đồng bộ bất đồng bộ, đo thời gian từ lúc thay đổi được chấp nhận tại nguồn đến lúc có thể đọc hoặc sử dụng ở đích. Với workflow, đo thời gian từ event bắt đầu đến trạng thái hoàn tất. Các chỉ số này phản ánh chất lượng mà request rate đơn thuần không thể hiện.

### SLI theo từng bước và toàn hành trình

Một hành trình nhiều bước có thể có success rate tổng thể thấp hơn từng bước riêng lẻ. Nếu xác suất hoàn tất của mỗi bước độc lập là 99,5% và có sáu bước bắt buộc, xác suất hoàn tất toàn hành trình xấp xỉ \(0,995^6\), tức khoảng 97,0%. Trong thực tế, lỗi có thể tương quan nên cần đo trực tiếp end-to-end thay vì chỉ nhân các tỷ lệ bước.

Theo dõi:

- Success rate của từng bước.
- Completion rate toàn hành trình.
- Drop-off giữa các bước.
- Thời gian hoàn tất end-to-end.
- Số giao dịch pending hoặc stuck quá ngưỡng.
- Tỷ lệ retry, duplicate và compensation.

## Thiết kế SLO và error budget cho dashboard

Service Level Objective (SLO) xác định mục tiêu cho một SLI trong một cửa sổ thời gian. Ví dụ minh họa:

| SLI | SLO minh họa | Cửa sổ |
|---|---:|---|
| API checkout success rate | 99,9% | 30 ngày |
| Checkout latency p95 | Dưới 800 ms | 30 ngày |
| Order completion freshness | 99% hoàn tất trong 2 phút | 7 ngày |
| Payment status freshness | 99,9% cập nhật trong 30 giây | 30 ngày |

Các mục tiêu trên chỉ là ví dụ; service owner và business owner phải thống nhất dựa trên kỳ vọng người dùng, năng lực hệ thống và chi phí vận hành. Không nên đặt SLO chỉ vì một công cụ monitoring có sẵn threshold mặc định.

Dashboard cần hiển thị:

- Giá trị SLI hiện tại và xu hướng theo cửa sổ phù hợp.
- SLO target và khoảng cách đến mục tiêu.
- Error budget còn lại hoặc đã tiêu thụ.
- Burn rate, tức tốc độ tiêu thụ error budget so với tốc độ cho phép.
- Phân đoạn theo endpoint, vùng hoặc luồng quan trọng khi có ý nghĩa.

Một SLI có thể đang đạt mục tiêu trong cửa sổ dài nhưng vừa có một đợt suy giảm nghiêm trọng. Burn-rate alert giúp phát hiện tốc độ tiêu thụ error budget nhanh hơn bình thường. Dashboard cần phân biệt trạng thái tức thời với trạng thái SLO theo cửa sổ dài để tránh kết luận sai.

## Bố cục dashboard theo tầng

Không nên đưa mọi metric lên một màn hình. Hãy tổ chức dashboard theo tầng, mỗi tầng phục vụ một loại câu hỏi.

### Tầng 1: Service overview

Đây là màn hình đầu tiên cho on-call và service owner. Nên có:

- Trạng thái tổng thể và thời điểm cập nhật dữ liệu.
- Availability/success rate và latency p95/p99.
- Traffic hiện tại so với baseline.
- Error budget và burn rate của SLO quan trọng.
- Completion rate của hành trình nghiệp vụ chính.
- Các alert đang mở và incident đang diễn ra.
- Deployment/release annotation gần nhất.
- Link đến dashboard dependency, runbook và trace explorer.

Overview phải cho thấy điều gì đang bất thường mà không yêu cầu người xem đọc từng biểu đồ. Trạng thái màu chỉ là hỗ trợ trực quan; luôn kèm số liệu, thời gian và định nghĩa để tránh màu xanh gây cảm giác an toàn giả.

### Tầng 2: Business journey

Mỗi hành trình quan trọng nên có dashboard riêng với:

- Số giao dịch bắt đầu, hoàn tất, thất bại và bị hủy.
- Tỷ lệ chuyển đổi qua từng bước.
- Latency hoặc completion time theo bước và end-to-end.
- Số trạng thái pending/stuck và tuổi của giao dịch lâu nhất.
- Phân đoạn theo kênh, vùng hoặc loại giao dịch nếu có ý nghĩa.
- Lỗi nghiệp vụ và lỗi kỹ thuật được phân biệt.
- Link đến trace hoặc business transaction cụ thể để điều tra.

Dashboard này giúp business owner và incident commander hiểu mức ảnh hưởng mà không cần diễn giải các metric hạ tầng.

### Tầng 3: Service internals

Khi overview báo có vấn đề, nhóm phát triển và SRE cần drill down:

- Request rate, error rate và latency theo endpoint.
- Thread/worker pool, queue depth và concurrency.
- CPU, memory, garbage collection và restart.
- Database query latency, connection pool, lock và replication.
- Dependency request, timeout, retry và circuit breaker.
- Network, DNS, TLS và load balancer health.
- Logs và traces liên quan đến lỗi.

### Tầng 4: Infrastructure và dependency

Dashboard này phục vụ platform/network/database owner:

- Node/VM/pod health và capacity.
- Disk/inode, IOPS, throughput và storage latency.
- Network packet loss, bandwidth và connection tracking.
- Cluster quorum, replica health và replication lag.
- Managed service quota, provider errors và maintenance events.
- Backup status và khả năng khôi phục khi phù hợp.

Mỗi tầng cần link điều hướng rõ ràng. Không sao chép cùng một biểu đồ vào nhiều nơi nếu định nghĩa khác nhau; hãy dùng cùng nguồn metric hoặc ghi rõ sự khác biệt.

## Chọn biểu đồ phù hợp với câu hỏi

| Loại biểu đồ | Khi nên dùng | Lưu ý |
|---|---|---|
| Time series | Xu hướng latency, traffic, errors, saturation | Giữ đơn vị và khoảng thời gian rõ ràng |
| Single stat / scorecard | Giá trị hiện tại, SLO còn lại, backlog | Luôn kèm timestamp và ngưỡng |
| Heatmap | Phân bố latency hoặc kích thước request | Phù hợp để thấy đuôi phân phối và thay đổi theo thời gian |
| Histogram/percentile | p50/p95/p99 và phân bố độ trễ | Bucket phải đủ phù hợp với SLO |
| Funnel | Drop-off qua các bước nghiệp vụ | Mẫu số phải nhất quán giữa các bước |
| Stacked area/bar | Thành phần lỗi hoặc traffic theo nhóm | Tránh quá nhiều series làm khó đọc |
| Table | Top endpoint, dependency hoặc giao dịch lỗi | Dùng để drill down, giới hạn số hàng và có link chi tiết |
| State timeline | Trạng thái deployment, circuit breaker, replica hoặc job | Phải có event annotation và nguồn trạng thái |

Không dùng gauge hoặc màu đỏ/xanh thay cho định nghĩa SLI. Một gauge CPU 80% không đồng nghĩa dịch vụ sắp hỏng; cần xem CPU throttling, latency, queue và headroom trong bối cảnh tải. Biểu đồ phải phục vụ câu hỏi cụ thể.

## Kết nối metrics, logs và traces

Dashboard tổng quan cho biết vị trí cần điều tra; metrics, logs và traces cung cấp bằng chứng để hiểu nguyên nhân.

### Metrics

Metrics là số liệu được tổng hợp theo thời gian như request count, error count, latency histogram, queue depth và CPU utilization. Chúng phù hợp cho dashboard, alert và xu hướng. Metric label nên có tập giá trị giới hạn, ví dụ service, environment, region, endpoint template hoặc status class.

Không đưa user ID, email, order ID, request ID hoặc giá trị tùy ý có số lượng rất lớn vào label metric. Cardinality cao làm tăng chi phí lưu trữ và truy vấn, thậm chí khiến hệ thống telemetry không hoạt động. Dùng trace/log để tra cứu định danh cụ thể.

### Logs

Log ghi lại sự kiện có ngữ cảnh. Log có cấu trúc nên chứa timestamp, severity, service, environment, operation, outcome và correlation/trace ID khi phù hợp. Không ghi access token, mật khẩu, dữ liệu thanh toán hoặc nội dung nhạy cảm chỉ để tiện điều tra.

Dashboard có thể hiển thị log count theo severity hoặc link đến truy vấn log đã lọc theo service, thời gian và trace ID. Log phải dùng timestamp nhất quán và có retention phù hợp với yêu cầu điều tra.

### Distributed traces

Trace thể hiện một request hoặc business transaction đi qua nhiều service dưới dạng các span. Nó giúp nhận diện dependency chậm, retry, queue wait và đoạn xử lý gây lỗi.

Nên truyền trace context qua HTTP, message broker và các ranh giới bất đồng bộ theo chuẩn instrumentation đang dùng. Với một hành trình nghiệp vụ, có thể gắn business transaction reference đã được bảo vệ hoặc pseudonymous ID vào span để liên kết các bước mà không lộ dữ liệu cá nhân.

### Liên kết ba loại telemetry

Một luồng điều tra hữu ích:

~~~text
Dashboard thấy checkout success rate giảm
             |
             v
Drill down theo bước payment authorization
             |
             v
Metric cho thấy provider timeout tăng
             |
             v
Trace chỉ ra span gọi provider mất 4 giây
             |
             v
Log cùng trace ID cho biết HTTP 504
             |
             v
Runbook kiểm tra provider, retry budget và circuit breaker
~~~

Liên kết cần được kiểm tra thực tế. Một trace ID được ghi trong log nhưng trace không được lưu, hoặc dashboard link dùng sai time range, sẽ làm chậm quá trình điều tra.

## Chuẩn hóa metric và định nghĩa nghiệp vụ

Dashboard chỉ đáng tin khi metric có định nghĩa thống nhất giữa ứng dụng, monitoring và người dùng dữ liệu.

Với mỗi metric, lưu:

- Tên và mô tả dễ hiểu.
- Đơn vị: request/second, milliseconds, bytes, percentage, transaction count...
- Loại metric: counter, gauge, histogram hoặc derived metric.
- Nguồn tạo và phiên bản instrumentation.
- Labels/dimensions được phép.
- Công thức, mẫu số và điều kiện loại trừ.
- Owner và dashboard sử dụng.
- Retention, sampling và giới hạn độ chính xác nếu có.

Ví dụ metric nghiệp vụ:

~~~text
order_checkout_started_total
order_checkout_completed_total
order_checkout_failed_total
order_checkout_pending
order_checkout_completion_duration_seconds
payment_authorization_errors_total
~~~

Tên metric chỉ là ví dụ. Cần thống nhất semantics giữa các service và tránh định nghĩa cùng tên nhưng khác ý nghĩa. Counter nên tăng đơn điệu trong vòng đời process và được xử lý reset khi process restart. Gauge phản ánh trạng thái tại thời điểm đo. Histogram hỗ trợ phân tích phân phối latency.

### Ví dụ truy vấn SLI

Với hệ thống dùng Prometheus, một truy vấn khái niệm cho tỷ lệ lỗi HTTP 5xx:

~~~promql
sum(rate(http_server_requests_total{service="orders-api",status=~"5.."}[5m]))
/
sum(rate(http_server_requests_total{service="orders-api"}[5m]))
~~~

Đây là tỷ lệ 5xx trên toàn bộ request được metric ghi nhận, chưa chắc là SLI chính thức. Cần loại trừ health check hoặc request không thuộc user-facing contract theo định nghĩa đã thống nhất. Nếu tổng request bằng 0, truy vấn cần xử lý trường hợp không có traffic để tránh hiển thị giá trị gây hiểu nhầm.

Ví dụ truy vấn p95 latency từ histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{
      service="orders-api"
    }[5m])
  )
)
~~~

Tên metric và label phụ thuộc instrumentation. Kiểm tra unit, bucket và aggregation trước khi dùng cho SLO. Không cộng percentile của từng instance để tạo percentile toàn hệ thống; cần tổng hợp histogram bucket rồi tính quantile trên tập dữ liệu đã gộp.

## Theo dõi hành trình bằng event và funnel

Để xây dựng business dashboard, ứng dụng cần phát event nhất quán cho các bước nghiệp vụ. Một event nên có:

- Event name và schema version.
- Event timestamp và thời điểm ingest.
- Business transaction ID dạng không nhạy cảm hoặc đã pseudonymize.
- Step name, outcome và reason code.
- Service/producer và environment.
- Correlation/trace context nếu có.
- Các thuộc tính phân đoạn được cho phép.

Ví dụ:

~~~json
{
  "event_name": "checkout_step_completed",
  "schema_version": 1,
  "transaction_ref": "txn_7f3a",
  "step": "payment_authorization",
  "outcome": "success",
  "event_time": "2026-12-01T10:15:30Z",
  "service": "orders-api",
  "environment": "production"
}
~~~

Đây là ví dụ minh họa. Không đưa tên, email, số thẻ, địa chỉ hoặc payload nhạy cảm vào event chỉ để phân đoạn dashboard. Transaction reference phải được quản lý theo chính sách dữ liệu và không được dùng làm metric label có cardinality cao.

Funnel cần xử lý trường hợp:

- Người dùng hủy hợp lệ trước khi hoàn tất.
- Một bước được gửi lại hoặc event bị duplicate.
- Event đến sai thứ tự do xử lý bất đồng bộ.
- Một giao dịch bị bỏ dở và không có event kết thúc.
- Event bị trễ hoặc mất trong pipeline telemetry.

Nếu chỉ đếm event bắt đầu và kết thúc trong cùng một cửa sổ thời gian, các giao dịch bắt đầu ở cuối cửa sổ có thể chưa kịp hoàn tất, khiến conversion giảm giả tạo. Nên dùng cohort theo thời điểm bắt đầu và chờ đủ thời gian hoàn tất, hoặc đo theo trạng thái giao dịch hiện tại.

## Freshness, missing data và chất lượng telemetry

Dashboard có thể hiển thị giá trị cũ mà người xem không nhận ra. Mỗi bảng theo dõi cần thể hiện:

- Thời điểm dữ liệu mới nhất.
- Scrape/ingest delay.
- Tỷ lệ series hoặc event bị thiếu nếu có thể đo.
- Sampling rate đối với traces.
- Trạng thái pipeline telemetry và lỗi exporter/collector.
- Múi giờ và cửa sổ thời gian đang xem.

Không có metric không đồng nghĩa hệ thống khỏe. Nếu exporter dừng, collector mất kết nối hoặc pipeline event bị nghẽn, dashboard có thể trống trong khi dịch vụ đang gặp sự cố. Cần có tín hiệu giám sát chính hệ thống observability, chẳng hạn heartbeat hoặc alert khi telemetry không cập nhật.

Với metric quan trọng, hãy tạo synthetic check độc lập hoặc heartbeat từ một nguồn khác để phát hiện blind spot. Khi dữ liệu không đủ mới hoặc không đủ tin cậy, dashboard nên hiển thị trạng thái unknown/stale thay vì xanh.

## Thiết kế alert gắn với dashboard và hành động

Dashboard hỗ trợ điều tra; alert báo cho người có trách nhiệm khi cần hành động. Không nên tạo page cho mọi metric vượt một ngưỡng tùy ý.

Alert có thể dựa trên:

- SLO burn rate hoặc error budget consumption.
- Business completion rate giảm bất thường.
- Pending/stuck transaction vượt ngưỡng.
- Queue oldest message age vượt mục tiêu.
- Dependency timeout hoặc error tăng kéo dài.
- Replica lag vượt freshness objective hoặc RPO.
- Capacity headroom thấp kèm dấu hiệu saturation.
- Telemetry pipeline không cập nhật.

Mỗi alert nên có:

- Tên rõ ràng, service và environment.
- Điều kiện kích hoạt, cửa sổ đánh giá và mức độ.
- Impact người dùng/nghiệp vụ có thể xảy ra.
- Dashboard link với time range và filter phù hợp.
- Runbook link, owner và escalation path.
- Điều kiện resolve hoặc xác minh đã phục hồi.

Ví dụ định nghĩa alert:

~~~yaml
alert:
  name: CheckoutCompletionRateLow
  service: orders-api
  severity: page
  condition: checkout_completion_rate < 0.97
  for: 10m
  impact: "Người dùng không hoàn tất được checkout"
  dashboard: "service-overview/checkout-journey"
  runbook: "runbooks/checkout-degraded"
  owner: "orders-oncall"
~~~

Ngưỡng và thời gian trong ví dụ không phải mặc định. Alert thực tế phải dựa trên baseline, SLO và mức ảnh hưởng. Với tỷ lệ, cần có minimum sample size hoặc điều kiện traffic để tránh alert từ vài request. Cần phân biệt alert page cần phản hồi ngay với ticket/warning có thể xử lý trong giờ làm việc.

## Tránh dashboard gây hiểu nhầm

Các lỗi thiết kế thường gặp:

- **Quá nhiều biểu đồ:** người trực không nhận ra tín hiệu quan trọng.
- **Không có định nghĩa metric:** cùng tên nhưng khác mẫu số hoặc đơn vị.
- **Chỉ hiển thị average:** che giấu tail latency.
- **Dùng CPU làm đại diện availability:** bỏ qua lỗi nghiệp vụ và dependency.
- **Không hiển thị traffic:** tỷ lệ lỗi cao từ vài request có thể bị hiểu như sự cố diện rộng, hoặc traffic về 0 bị nhầm là hệ thống khỏe.
- **Funnel không xử lý event trễ/duplicate:** conversion bị tính sai.
- **Không hiển thị thời điểm dữ liệu:** số liệu cũ trông như trạng thái hiện tại.
- **Cardinality quá cao:** dashboard và hệ thống metrics trở nên chậm hoặc tốn kém.
- **Lộ dữ liệu cá nhân:** label, log hoặc event chứa thông tin nhạy cảm.
- **Không có link runbook:** người trực thấy bất thường nhưng không biết bước tiếp theo.
- **Không kiểm tra dashboard sau thay đổi:** release làm đổi tên metric hoặc schema khiến biểu đồ trống.
- **Không giám sát telemetry:** dashboard mất dữ liệu nhưng không ai được cảnh báo.

Mỗi panel cần có tiêu đề mô tả điều đang đo, đơn vị, khoảng thời gian, nguồn dữ liệu và ngưỡng nếu có. Nếu một biểu đồ không hỗ trợ quyết định hoặc điều tra cụ thể, cân nhắc bỏ nó.

## Quy trình xây dựng dashboard

### Bước 1: Xác định người xem và quyết định

Phân biệt nhu cầu của on-call, service owner, business owner, platform team và incident commander. Không phải ai cũng cần cùng một mức chi tiết. Overview nên hỗ trợ quyết định nhanh; dashboard chuyên sâu phục vụ điều tra.

### Bước 2: Chọn hành trình nghiệp vụ trọng yếu

Vẽ luồng bắt đầu, các bước bắt buộc, kết quả thành công, thất bại và hủy hợp lệ. Xác định owner, dependency và mức độ quan trọng của từng bước.

### Bước 3: Định nghĩa SLI/SLO

Chọn availability, latency, completion, freshness hoặc correctness phù hợp. Viết công thức, mẫu số, cửa sổ, điều kiện loại trừ và mục tiêu. Xác định metric nào là nguồn chuẩn.

### Bước 4: Kiểm kê telemetry

Kiểm tra metrics, logs, traces, business events, synthetic checks và release annotations đã có chưa. Bổ sung instrumentation cho bước quan trọng còn thiếu. Kiểm tra cardinality, sampling, privacy và retention.

### Bước 5: Thiết kế bố cục theo tầng

Đặt overview và business journey lên đầu; sau đó là service internals, infrastructure và dependency. Tạo link drill-down có filter phù hợp và runbook tương ứng.

### Bước 6: Xác minh số liệu

Đối chiếu metric với log, dữ liệu nghiệp vụ hoặc truy vấn nguồn. Tạo tình huống thử thành công, thất bại, timeout, duplicate và event trễ để kiểm tra funnel cùng success rate. Xác minh timezone, unit, denominator và freshness.

### Bước 7: Kiểm thử alert và runbook

Tạo tình huống vượt ngưỡng trong môi trường kiểm thử hoặc dùng dữ liệu mô phỏng. Xác nhận alert đến đúng owner, dashboard link mở đúng filter và runbook có thể thực hiện. Đo thời gian từ phát hiện đến khi người trực xác định được impact.

### Bước 8: Đưa vào vận hành và duy trì

Ghi owner, version, nguồn metric và lịch review. Rà soát sau mỗi release có thay đổi instrumentation, sau incident và khi hành trình nghiệp vụ thay đổi.

## Ví dụ: dashboard cho hành trình checkout

Một dịch vụ thương mại điện tử có luồng checkout gồm xác thực giỏ hàng, giữ tồn kho, ủy quyền thanh toán và tạo đơn. Nhóm xây dựng bốn tầng dashboard:

| Panel | Metric | Mục đích |
|---|---|---|
| Checkout overview | Started, completed, failed, completion rate | Biết số giao dịch và kết quả tổng thể |
| Step funnel | Success/drop-off theo validate, reserve, authorize, create | Tìm bước có tỷ lệ thất bại tăng |
| End-to-end latency | p50/p95/p99 từ start đến order confirmed | Đo trải nghiệm người dùng |
| Pending transactions | Count và oldest age theo trạng thái | Phát hiện giao dịch bị kẹt |
| Payment dependency | Timeout, 429/5xx, latency, retry, circuit state | Đánh giá nhà cung cấp thanh toán |
| Inventory dependency | Reserve failures, latency và lock contention | Phát hiện vấn đề tồn kho |
| Service saturation | Worker pool, database pool, CPU và queue | Xác định giới hạn năng lực |
| SLO and release | Error budget, burn rate và deployment annotation | Liên hệ suy giảm với thay đổi gần nhất |

Trong một đợt phát hành, completion rate giảm từ baseline 98,8% xuống 91%. Overview cho thấy traffic vẫn bình thường, nhưng funnel ghi nhận drop-off tập trung ở bước authorize payment. Dependency dashboard cho thấy HTTP 429 tăng và retry count cao; trace xác nhận thời gian chờ ở payment provider tăng. Người trực mở runbook để kiểm tra quota, Retry-After, retry budget và circuit breaker. Incident commander có thể thông báo rằng phần lớn người dùng vẫn duyệt giỏ hàng được nhưng thanh toán bị ảnh hưởng.

Sau khi giảm concurrency theo policy và chuyển một phần traffic theo phương án đã phê duyệt, completion rate phục hồi. Dashboard ghi nhận release annotation, thời điểm áp dụng biện pháp và thời điểm SLI trở lại mục tiêu. Dữ liệu này được lưu làm bằng chứng trong incident review và ORR.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên xác minh:

- Danh sách hành trình nghiệp vụ critical và owner của từng hành trình.
- Sơ đồ bước, event bắt đầu/kết thúc, điều kiện thất bại và hủy hợp lệ.
- Định nghĩa SLI/SLO, công thức, denominator, cửa sổ và error budget.
- Dashboard overview, business journey, service internals và infrastructure/dependency.
- Metrics, logs, traces và business events có thể liên kết qua correlation context.
- Freshness, missing telemetry, sampling và trạng thái pipeline observability được theo dõi.
- Dashboard hiển thị traffic, error, latency, saturation và business completion.
- Alert có owner, severity, impact, dashboard link, runbook và escalation.
- Kiểm thử funnel với duplicate, late event, cancellation và missing event.
- Kiểm thử synthetic journey và các tình huống suy giảm dependency.
- Chính sách privacy, retention, metric cardinality và quyền truy cập dashboard.
- Kết quả diễn tập: người trực có thể nhận diện impact và tìm runbook trong thời gian mục tiêu.
- Rủi ro còn lại, người phụ trách và thời hạn khắc phục.

Nếu dashboard chỉ có CPU, memory và pod count mà không thể cho biết người dùng có hoàn tất nghiệp vụ hay không, khả năng quan sát chưa đủ để bàn giao. Nếu business event không đáng tin, SLI có thể tạo cảm giác tốt hoặc xấu sai lệch. ORR cần ghi rõ các khoảng trống và điều kiện cần hoàn tất.

## Duy trì dashboard sau khi go-live

Dashboard cần được xem như một phần của sản phẩm vận hành. Service owner chịu trách nhiệm về hành trình và SLI/SLO; nhóm phát triển duy trì instrumentation, event schema và trace context; SRE/operations duy trì dashboard, alert, error budget và runbook; platform team quản lý collector, storage và quyền truy cập; business owner xác nhận định nghĩa kết quả nghiệp vụ.

Rà soát dashboard khi thêm endpoint, thay đổi workflow, thêm dependency, đổi schema event, chuyển vùng, thay hệ thống metrics hoặc thay SLO. Sau mỗi incident, xác định panel nào giúp phát hiện và panel nào còn thiếu. Sau release, xác minh metric không bị mất do đổi label hoặc tên instrumentation. Định kỳ loại bỏ panel lỗi thời, link hỏng và alert không còn owner.

Xây dựng bảng theo dõi sức khỏe và hành trình nghiệp vụ quan trọng giúp đội ngũ nhìn thấy cả tình trạng hệ thống lẫn kết quả người dùng. Khi dashboard có định nghĩa SLI/SLO rõ ràng, telemetry liên kết được, dữ liệu đủ mới, alert gắn với runbook và owner cụ thể, nhóm có thể phát hiện suy giảm sớm, điều tra nhanh và đưa ra quyết định vận hành dựa trên bằng chứng trong Operational Readiness Review.
