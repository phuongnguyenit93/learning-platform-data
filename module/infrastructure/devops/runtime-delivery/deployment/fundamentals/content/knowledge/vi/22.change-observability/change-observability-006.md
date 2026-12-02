# Chỉ báo kỹ thuật và chỉ báo nghiệp vụ cần theo dõi

Một bản phát hành có thể hoàn tất mà không có lỗi trong pipeline nhưng vẫn làm dịch vụ chậm hơn, tăng tỷ lệ giao dịch thất bại hoặc khiến người dùng bỏ dở một quy trình quan trọng. Ngược lại, một số chỉ số hạ tầng có thể dao động trong thời gian ngắn mà không ảnh hưởng đáng kể đến kết quả người dùng. Vì vậy, xác minh sau triển khai cần quan sát đồng thời hai lớp: chỉ báo kỹ thuật cho biết hệ thống vận hành thế nào và chỉ báo nghiệp vụ cho biết người dùng cùng hoạt động kinh doanh có đang nhận được kết quả mong muốn hay không.

Chỉ báo kỹ thuật gồm latency, throughput, error rate, saturation, tài nguyên, trạng thái instance, queue, dependency và tiến độ rollout. Chỉ báo nghiệp vụ có thể gồm tỷ lệ hoàn tất giao dịch, conversion, doanh thu, số đơn hàng, tỷ lệ thanh toán thành công, thời gian hoàn thành quy trình, retention hoặc yêu cầu hỗ trợ. Mỗi chỉ báo cần có định nghĩa, nguồn dữ liệu, phạm vi quan sát, baseline và ngưỡng hành động rõ ràng.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, việc kết hợp hai lớp chỉ báo giúp nhóm đánh giá tác động của một thay đổi trong lúc canary, rolling deployment, blue-green cutover và sau khi phát hành rộng. Quyết định tiếp tục, tạm dừng hoặc rollback cần dựa trên bằng chứng liên kết với revision đang chạy và trải nghiệm người dùng.

## 1. Vì sao cần theo dõi cả chỉ báo kỹ thuật và nghiệp vụ?

Chỉ báo kỹ thuật phản ánh sức khỏe của thành phần và luồng xử lý. Chúng giúp phát hiện sớm sự cố như request chậm, timeout, thiếu tài nguyên, lỗi kết nối database hoặc queue backlog.

Chỉ báo nghiệp vụ phản ánh kết quả của các hành trình mà người dùng và tổ chức quan tâm. Chúng cho biết người dùng có đăng ký được không, thanh toán có hoàn tất không, đơn hàng có được tạo không hoặc quy trình có mất nhiều thời gian hơn không.

Hai lớp chỉ báo bổ sung cho nhau:

- CPU tăng nhưng conversion không đổi có thể là một thay đổi về tải hoặc mức sử dụng tài nguyên chưa ảnh hưởng đến người dùng.
- Error rate HTTP thấp nhưng tỷ lệ thanh toán thất bại tăng có thể cho thấy ứng dụng trả HTTP 200 dù nghiệp vụ bị từ chối.
- Latency p95 tăng nhưng số giao dịch thành công không đổi có thể báo hiệu chất lượng đang xấu đi trước khi tác động kinh doanh xuất hiện.
- Pod Ready đầy đủ nhưng số đơn hàng được tạo giảm có thể chỉ ra lỗi logic, routing, feature flag hoặc dependency nghiệp vụ.

Chỉ quan sát metric hạ tầng có thể bỏ sót lỗi nghiệp vụ. Chỉ quan sát doanh thu hoặc conversion có thể phát hiện sự cố quá muộn và khó xác định nguyên nhân kỹ thuật. Cần có cả hai lớp cùng với trace, log và thông tin release để điều tra.

## 2. Phân biệt metric, log, trace và event

Các loại telemetry có vai trò khác nhau:

- **Metric:** số liệu được tổng hợp theo thời gian, chẳng hạn request rate, p95 latency, error count hoặc số giao dịch thành công.
- **Log:** bản ghi sự kiện chi tiết, thường có timestamp, severity, message và context.
- **Trace:** chuỗi span mô tả đường đi của một request qua nhiều thành phần.
- **Event:** sự kiện có ý nghĩa về vận hành hoặc nghiệp vụ, chẳng hạn deployment started, rollout completed, payment authorized hoặc order shipped.

Metric phù hợp để theo dõi xu hướng, tạo dashboard và cảnh báo. Log hỗ trợ xem chi tiết một lỗi. Trace cho biết thời gian được tiêu thụ ở từng dependency. Event đánh dấu điều đã xảy ra và giúp liên kết thay đổi kỹ thuật với thay đổi nghiệp vụ.

Một dashboard hiệu quả thường kết hợp metric với deployment marker. Khi latency tăng lúc 10:05, người vận hành có thể nhìn thấy phiên bản mới được triển khai lúc 10:03 và kiểm tra trace hoặc log theo revision đó.

## 3. Golden signals: latency, traffic, errors và saturation

Bốn golden signals là nền tảng phổ biến để theo dõi dịch vụ:

1. **Latency:** thời gian xử lý request hoặc transaction.
2. **Traffic:** lượng yêu cầu hoặc công việc đi qua hệ thống.
3. **Errors:** số lượng hoặc tỷ lệ thao tác thất bại.
4. **Saturation:** mức độ tài nguyên hoặc thành phần đang tiến gần giới hạn.

Cần đo các tín hiệu này theo từng luồng quan trọng, không chỉ tổng hợp toàn hệ thống. Một endpoint ít traffic nhưng phục vụ chức năng thanh toán có thể quan trọng hơn endpoint đọc nội dung có lưu lượng lớn.

Latency nên có phân vị như p50, p90, p95 và p99. Traffic cần phân biệt request nhận vào với request hoàn tất thành công. Errors cần bao gồm lỗi kỹ thuật và lỗi nghiệp vụ theo định nghĩa rõ. Saturation cần quan sát CPU, memory, connection, thread pool, queue và giới hạn của dependency.

## 4. RED và USE: hai cách nhìn bổ sung

Phương pháp RED tập trung vào dịch vụ xử lý request:

- **Rate:** số request mỗi giây.
- **Errors:** tỷ lệ request lỗi.
- **Duration:** phân bố thời gian xử lý.

Phương pháp USE tập trung vào tài nguyên:

- **Utilization:** mức sử dụng tài nguyên.
- **Saturation:** lượng công việc phải chờ hoặc bị trì hoãn vì tài nguyên bận.
- **Errors:** lỗi phát sinh từ tài nguyên hoặc thiết bị.

RED phù hợp để quan sát API hoặc service. USE hữu ích khi điều tra CPU, disk, network, memory, thread pool và connection pool. Có thể dùng RED để phát hiện triệu chứng ở dịch vụ, sau đó dùng USE để tìm tài nguyên đang tạo bottleneck.

Không nên xem một metric utilization cao là bằng chứng đủ về sự cố. CPU 85% có thể bình thường nếu latency và error rate vẫn trong SLO; ngược lại, CPU 40% vẫn có thể đi cùng latency cao do lock contention hoặc dependency chậm.

## 5. Chỉ báo kỹ thuật cần theo dõi

Một bộ chỉ báo kỹ thuật cơ bản có thể gồm:

| Nhóm | Chỉ báo | Câu hỏi vận hành |
|---|---|---|
| Request | Request rate theo endpoint | Lưu lượng có thay đổi bất thường không? |
| Latency | p50, p95, p99 | Người dùng đang chờ bao lâu? |
| Reliability | Error rate, timeout, retry | Có bao nhiêu thao tác thất bại? |
| Capacity | CPU, memory, disk, network | Hệ thống còn dư địa không? |
| Runtime | Restart, OOM, crash, GC pause | Process có ổn định không? |
| Deployment | Desired/ready/available replicas | Rollout có đủ instance phục vụ không? |
| Queue | Depth, lag, oldest message age | Công việc có bị tồn đọng không? |
| Database | Connection, query latency, lock wait | Kho dữ liệu có đang là bottleneck không? |
| Dependency | Availability và latency của upstream/downstream | Dịch vụ phụ trợ có ảnh hưởng không? |
| Startup | Startup duration, readiness time | Phiên bản mới có khởi động đúng hạn không? |

Các chỉ báo cần được gắn với service, environment, region, endpoint và release revision. Khi phù hợp, nên phân tách theo phiên bản cũ và mới để so sánh tác động của rollout.

## 6. Latency và tail latency

Latency trung bình có thể che giấu một nhóm request rất chậm. Ví dụ, phần lớn request hoàn tất trong 100 ms nhưng một tỷ lệ nhỏ mất 5 giây; average có thể vẫn trông chấp nhận được trong khi người dùng gặp timeout.

Các phân vị thường dùng:

- **p50:** một nửa request có latency thấp hơn hoặc bằng giá trị này.
- **p90:** 90% request có latency thấp hơn hoặc bằng giá trị này.
- **p95:** 95% request có latency thấp hơn hoặc bằng giá trị này.
- **p99:** 99% request có latency thấp hơn hoặc bằng giá trị này.

Cần xem p95/p99 theo endpoint, region, client type và revision. Khi so sánh hai phiên bản, phải bảo đảm cửa sổ thời gian và workload tương đương. Một phiên bản có p99 xấu hơn có thể do traffic mix thay đổi thay vì code mới.

Histogram thường hữu ích hơn việc chỉ lưu average để tính percentile trên nhiều instance. Khi tổng hợp histogram, cần dùng bucket và đơn vị nhất quán. Không lấy trung bình các giá trị p99 riêng của từng pod để suy ra p99 toàn service.

## 7. Error rate và phân loại lỗi

Error rate cần định nghĩa rõ mẫu số. Có thể tính:

\[
Error\ Rate = \frac{Số\ thao\ tác\ thất\ bại}{Tổng\ số\ thao\ tác\ được\ đánh\ giá}\times 100\%
\]

Cần phân biệt:

- Lỗi HTTP 4xx do request không hợp lệ hoặc người dùng không đủ quyền.
- Lỗi HTTP 5xx do server hoặc dependency.
- Timeout ở client, gateway hoặc service.
- Retry thành công sau lần thử đầu.
- Lỗi nghiệp vụ như thanh toán bị từ chối hoặc tồn kho không đủ.
- Request bị hủy hoặc client disconnect.
- Message bị đưa vào dead-letter queue.

Không phải mọi 4xx đều là lỗi hệ thống; cũng không phải mọi HTTP 200 đều là thành công nghiệp vụ. Cần phân loại theo mục tiêu service và hành trình người dùng. Với canary, so sánh error rate theo revision và theo endpoint để tránh một luồng ít quan trọng che khuất lỗi của luồng chính.

## 8. Saturation và capacity indicators

Saturation cho biết hệ thống đang gần giới hạn xử lý đến mức nào. Các chỉ báo quan trọng:

- CPU utilization, throttling và run queue.
- Memory working set, heap, garbage collection và OOM.
- Disk IOPS, throughput và I/O wait.
- Network throughput, packet drop và connection tracking.
- Thread pool, worker pool và connection pool usage.
- Database connection count, lock wait và replication lag.
- Queue depth, consumer lag và tuổi message cũ nhất.
- Rate limit, quota và số request bị throttling.

Một dịch vụ có thể vẫn trả request thành công nhưng đang có queue tăng dần. Nếu tốc độ đến lớn hơn tốc độ xử lý trong thời gian dài, backlog sẽ tiếp tục tăng và cuối cùng ảnh hưởng SLO.

Theo dõi capacity ở cả mức instance và toàn cụm. Một pod có memory thấp không bảo đảm cluster còn đủ memory để nhận surge. Tương tự, mỗi pod mở 10 kết nối database có thể tạo ra hàng nghìn kết nối khi autoscaler tăng số replica.

## 9. Chỉ báo deployment và release

Trong thời gian triển khai, cần quan sát các chỉ báo phản ánh tiến độ và mức độ an toàn:

- Desired, current, ready và available replicas.
- Số instance đang chạy revision cũ và revision mới.
- Rollout duration và thời gian mỗi batch.
- Số pod Pending, NotReady hoặc restart.
- Số lần readiness/startup/liveness probe thất bại.
- Image pull duration và scheduling delay.
- Số lượng traffic hoặc request được gửi đến từng revision.
- Tỷ lệ canary traffic thực tế so với tỷ lệ dự kiến.
- Số lần rollout pause, retry hoặc rollback.
- Kết quả smoke test và post-deploy verification.

Cần phát ra deployment event có release ID, commit SHA, artifact digest, environment, start time, completion time và người hoặc workflow khởi tạo. Dashboard có thể dùng marker này để liên kết metric với thời điểm thay đổi.

## 10. Chỉ báo nghiệp vụ cần theo dõi

Chỉ báo nghiệp vụ phụ thuộc sản phẩm và quy trình, nhưng thường gồm:

| Nhóm | Chỉ báo ví dụ | Ý nghĩa |
|---|---|---|
| Acquisition | Sign-up start/completion | Người dùng có đăng ký thành công không? |
| Activation | First key action completion | Người dùng có đạt giá trị ban đầu không? |
| Conversion | Checkout/payment/order conversion | Quy trình có tạo kết quả mong muốn không? |
| Revenue | Revenue per transaction, total settled amount | Thay đổi có ảnh hưởng doanh thu không? |
| Transaction | Orders created, payments authorized, refunds | Giao dịch có được xử lý đúng không? |
| Engagement | Active users, sessions, feature usage | Người dùng có tiếp tục sử dụng không? |
| Retention | Return rate theo cohort | Người dùng có quay lại không? |
| Fulfillment | Orders shipped, jobs completed, SLA duration | Quy trình hậu giao dịch có hoàn tất không? |
| Support | Ticket rate, complaint rate, contact reason | Người dùng có gặp khó khăn hơn không? |
| Quality | Duplicate orders, failed bookings, invalid records | Dữ liệu nghiệp vụ có chính xác không? |

Chọn chỉ báo theo mục tiêu của thay đổi. Một release thay đổi trang thanh toán cần theo dõi checkout completion, payment authorization, payment failure và thời gian hoàn tất. Một release thay đổi worker xử lý đơn hàng cần theo dõi queue lag, số đơn được xử lý, thời gian fulfillment và số đơn bị retry hoặc xử lý trùng.

Không cần đưa mọi metric sản phẩm lên dashboard của mọi service. Chọn chỉ số liên quan trực tiếp đến chức năng thay đổi và các hành trình có thể bị ảnh hưởng.

## 11. Định nghĩa metric nghiệp vụ chính xác

Một metric nghiệp vụ cần có định nghĩa thống nhất để tránh mỗi dashboard tính một kiểu. Với mỗi chỉ báo, ghi rõ:

- Tên và mục tiêu.
- Tử số và mẫu số.
- Đơn vị đo.
- Phạm vi thời gian.
- Đơn vị phân tích: user, account, session, order hay transaction.
- Điều kiện đủ tiêu chuẩn (eligibility).
- Cửa sổ attribution.
- Cách xử lý retry, duplicate và cancellation.
- Nguồn dữ liệu và độ trễ cập nhật.
- Chủ sở hữu metric.

Ví dụ, payment success rate có thể được tính trên số payment attempt đã có kết quả cuối cùng, không phải toàn bộ request gửi đến endpoint. Nếu retry cùng một giao dịch tạo nhiều attempt, cần xác định đếm theo attempt hay theo transaction logic. Nếu không, phiên bản thay đổi retry policy có thể làm metric tăng/giảm giả tạo.

Metric phải đo cùng một định nghĩa trước và sau release. Nếu instrumentation hoặc logic tính mẫu số cũng thay đổi trong release, cần ghi rõ và kiểm chứng khả năng so sánh.

## 12. Kết hợp chỉ báo kỹ thuật với chỉ báo nghiệp vụ

Một bảng ánh xạ giúp nối triệu chứng kỹ thuật với tác động nghiệp vụ:

| Chỉ báo kỹ thuật | Chỉ báo nghiệp vụ liên quan | Giả thuyết cần kiểm tra |
|---|---|---|
| Checkout API p95 tăng | Checkout completion giảm | Người dùng bỏ dở vì trang phản hồi chậm |
| Payment dependency error tăng | Payment success giảm | Giao dịch không được xác nhận |
| Queue lag tăng | Order fulfillment time tăng | Worker xử lý chậm hoặc thiếu capacity |
| Database lock wait tăng | Booking completion giảm | Transaction bị chờ hoặc timeout |
| Cache miss tăng | Search result latency tăng | Truy vấn nguồn dữ liệu chậm |
| Authentication 5xx tăng | Sign-in completion giảm | Người dùng không đăng nhập được |
| Restart/OOM tăng | Job completion giảm | Worker bị dừng giữa xử lý |
| Deployment revision mismatch | Feature usage bất thường | Routing hoặc feature flag không nhất quán |

Ánh xạ này là giả thuyết điều tra, không phải bằng chứng nhân quả. Cần dùng trace, log, segment và thời điểm sự kiện để xác định mối liên hệ.

## 13. Baseline trước release

Để đánh giá thay đổi, cần biết trạng thái bình thường trước khi phát hành. Baseline có thể gồm:

- Metric kỹ thuật trong các khung giờ tương đương.
- Metric nghiệp vụ theo ngày trong tuần hoặc chu kỳ kinh doanh.
- Traffic mix theo endpoint, region và client.
- Error rate, latency và saturation ở revision hiện tại.
- Tỷ lệ giao dịch và conversion theo cohort.
- Tình trạng dependency và sự kiện vận hành đang diễn ra.
- Các thay đổi khác được triển khai cùng thời điểm.

Nên dùng cửa sổ baseline đủ dài để bao phủ biến động có tính chu kỳ. So sánh thứ Hai với Chủ nhật hoặc giờ thấp điểm với giờ cao điểm có thể tạo kết luận sai.

Nếu metric có seasonality, dùng cùng khung giờ hoặc phương pháp baseline theo ngày/tuần tương ứng. Ghi nhận các yếu tố bên ngoài như chiến dịch marketing, ngày nghỉ, thay đổi giá hoặc sự kiện lớn có thể làm thay đổi hành vi.

## 14. So sánh theo revision, cohort và phân khúc

Metric tổng thể có thể che giấu vấn đề ở một nhóm người dùng hoặc một phiên bản. Nên phân đoạn theo các chiều phù hợp:

- Release revision hoặc artifact digest.
- Environment, region và availability zone.
- Endpoint, operation hoặc transaction type.
- Platform, app version hoặc client type.
- Tenant, account tier hoặc nhóm người dùng.
- Cohort được xác định theo thời điểm hoặc điều kiện tham gia.
- Feature flag variant hoặc canary assignment.

Ví dụ, error rate tổng thể chỉ tăng 0,1%, nhưng trên revision mới tăng 5% ở Android client cũ. Nếu chỉ nhìn tổng, nhóm có thể bỏ qua vấn đề tương thích.

Không nên tạo nhãn có cardinality quá cao như user ID, order ID hoặc request ID trong metric label. Các giá trị định danh chi tiết nên nằm trong log hoặc trace. Metric label nên dùng tập giá trị hữu hạn và có kiểm soát để tránh làm hệ thống telemetry quá tải.

## 15. Phân biệt tương quan và quan hệ nhân quả

Nếu conversion giảm sau deployment, chưa thể kết luận deployment là nguyên nhân. Cùng thời điểm đó có thể xảy ra:

- Chiến dịch marketing thay đổi chất lượng traffic.
- Nhà cung cấp thanh toán gặp sự cố.
- Có ngày nghỉ hoặc mùa vụ.
- Giá hoặc chính sách sản phẩm thay đổi.
- Một chiến dịch khác thay đổi hành vi người dùng.
- Một dependency hoặc network provider gặp lỗi.

Để đánh giá tác động, cần so sánh nhóm có tiếp xúc với thay đổi và nhóm đối chứng nếu có thể. Canary có thể so sánh revision mới và cũ dưới cùng điều kiện traffic. A/B test có thể đo tác động sản phẩm bằng randomization và assignment ổn định.

Nếu không có nhóm đối chứng, dùng baseline theo thời gian, phân tích phân khúc và các yếu tố gây nhiễu. Kết luận cần ghi mức độ chắc chắn và giới hạn dữ liệu.

## 16. Guardrail metrics trong canary và rollout

Guardrail là chỉ báo đặt ngưỡng để ngăn thay đổi tiếp tục mở rộng khi xuất hiện rủi ro. Guardrail có thể thuộc cả kỹ thuật lẫn nghiệp vụ.

Ví dụ kỹ thuật:

- Error rate không vượt ngưỡng.
- p95/p99 latency không tăng quá mức cho phép.
- Restart, OOM hoặc probe failure không tăng bất thường.
- Queue lag không tiếp tục tăng.
- Database connections không vượt quota.

Ví dụ nghiệp vụ:

- Payment success rate không giảm quá ngưỡng.
- Order creation không giảm bất thường.
- Duplicate transaction không tăng.
- Refund hoặc cancellation rate không tăng vượt giới hạn.
- Checkout completion không suy giảm đáng kể.
- Support contact rate không tăng bất thường.

Cần định nghĩa trước ngưỡng, cửa sổ quan sát và điều kiện đủ mẫu. Một cảnh báo từ một vài giao dịch đầu tiên có thể chỉ là nhiễu; ngược lại, không nên chờ đủ mẫu nếu guardrail là lỗi nghiêm trọng như giao dịch trùng hoặc mất dữ liệu.

## 17. Thiết kế dashboard theo câu hỏi vận hành

Dashboard sau release nên giúp người trực trả lời nhanh:

1. Phiên bản nào đang chạy và ở môi trường nào?
2. Bao nhiêu traffic đang đi vào phiên bản mới?
3. Rollout đã đạt readiness và availability chưa?
4. Latency, traffic, error và saturation thay đổi ra sao?
5. Chỉ báo nghiệp vụ quan trọng có suy giảm không?
6. Dependency nào đang gây lỗi hoặc chậm?
7. Thay đổi có tập trung ở region, endpoint, client hoặc cohort nào?
8. Cần tiếp tục, pause, rollback hay điều tra thêm?

Một dashboard có thể chia thành các vùng:

- **Release context:** release ID, commit, digest, rollout state và deployment markers.
- **Technical health:** RED/golden signals, saturation và dependency health.
- **Business outcomes:** conversion, transaction success, revenue hoặc fulfillment.
- **Comparison:** revision mới so với revision cũ hoặc control.
- **Diagnostics:** trace, log và các sự kiện liên quan.

Giữ tên metric, đơn vị, timezone và khoảng thời gian nhất quán. Tránh nhồi quá nhiều chart không phục vụ quyết định. Một biểu đồ cần có ngưỡng, chú thích và link đến dữ liệu chi tiết khi cần điều tra.

## 18. Alerting: cảnh báo theo tác động và hành động

Cảnh báo tốt giúp người trực biết điều gì đang xảy ra và cần làm gì. Một alert nên có:

- Điều kiện kích hoạt rõ ràng.
- Thời gian duy trì để lọc nhiễu.
- Severity theo mức ảnh hưởng.
- Service, environment và revision liên quan.
- Dashboard hoặc truy vấn điều tra.
- Runbook hoặc hành động tiếp theo.
- Owner hoặc kênh xử lý.

Ưu tiên alert dựa trên SLO hoặc tác động người dùng thay vì mọi thay đổi CPU hay memory. Ví dụ, alert về tỷ lệ request lỗi vượt error budget burn rate thường hữu ích hơn một cảnh báo CPU vượt 80% trong một phút.

Với release, có thể tạo alert khi canary error rate vượt guardrail, available replicas giảm dưới ngưỡng, rollout không tiến triển hoặc payment success rate suy giảm. Alert nên phân biệt vấn đề cần rollback ngay với vấn đề cần điều tra thêm.

## 19. Cửa sổ quan sát và thời gian đánh giá

Không phải metric nào cũng phản ứng cùng tốc độ:

- CPU, memory và request latency có thể thay đổi trong vài giây.
- Queue lag có thể cần vài phút để bộc lộ.
- Conversion có thể cần hàng giờ hoặc ngày để đủ mẫu.
- Retention cần cửa sổ dài hơn.
- Refund, chargeback hoặc churn có thể xuất hiện muộn.

Một rollout nên có các giai đoạn quan sát:

1. **Ngay sau deploy:** readiness, smoke test, error rate, latency, restart và dependency.
2. **Sau khi có traffic:** throughput, saturation, cache, queue và phân đoạn theo revision.
3. **Sau khi có đủ giao dịch:** transaction success, conversion và các guardrail nghiệp vụ.
4. **Sau chu kỳ nghiệp vụ:** retention, fulfillment, refund, support hoặc các chỉ báo chậm.

Không nên rollback chỉ vì một metric dài hạn chưa đủ dữ liệu ngay sau vài phút. Nhưng cũng không nên tiếp tục rollout nếu có dấu hiệu kỹ thuật nghiêm trọng trong khi chờ metric nghiệp vụ.

## 20. Dữ liệu telemetry phải đáng tin cậy

Một chỉ báo chỉ hữu ích khi dữ liệu được thu thập đúng. Các vấn đề thường gặp:

- Event bị mất hoặc gửi trùng.
- Timestamp lệch giữa service hoặc thiết bị.
- Metric mới đổi định nghĩa so với baseline.
- Một số revision không phát metric do lỗi instrumentation.
- Client cũ không gửi trường mới.
- Sampling trace làm mất các request hiếm nhưng quan trọng.
- Bot hoặc traffic nội bộ làm sai mẫu số nghiệp vụ.
- Pipeline dữ liệu cập nhật trễ.
- Event được ghi trước khi transaction thực sự commit.

Cần kiểm tra chất lượng telemetry như một phần của release. Có thể dùng event count, missing field rate, duplicate rate, ingestion lag và so sánh giữa source với hệ thống downstream để xác minh instrumentation.

Với event nghiệp vụ, nên phát event tại ranh giới có ngữ nghĩa rõ ràng, chẳng hạn sau khi transaction được commit hoặc khi trạng thái đã được xác nhận. Nếu event được phát trước commit rồi transaction rollback, dashboard có thể ghi nhận giao dịch thành công giả.

## 21. Truy vết từ business event đến technical trace

Correlation ID và trace context giúp nối một hành trình nghiệp vụ với các request kỹ thuật. Ví dụ, một order ID có thể liên kết với:

- Request tạo đơn.
- Trace qua order service và inventory service.
- Message gửi đến payment worker.
- Event payment authorized.
- Event fulfillment started.
- Log hoặc trạng thái lỗi.

Không đưa ID nhạy cảm hoặc dữ liệu cá nhân trực tiếp vào metric label. Có thể dùng identifier đã được bảo vệ trong log/trace theo chính sách truy cập và retention. Với metric, giữ nhãn có cardinality thấp.

Khi một business metric suy giảm, người trực có thể chọn một giao dịch lỗi mẫu, tìm trace theo correlation ID, rồi xác định service, dependency và revision liên quan. Điều này giúp chuyển từ dấu hiệu kinh doanh sang nguyên nhân kỹ thuật nhanh hơn.

## 22. Ví dụ: theo dõi release của quy trình thanh toán

Giả sử một phiên bản mới thay đổi bước xác nhận thanh toán. Mục tiêu là giảm thời gian checkout nhưng không làm giảm tỷ lệ giao dịch thành công.

**Chỉ báo kỹ thuật:**

- Checkout API p50/p95/p99 latency.
- HTTP 5xx và timeout rate.
- Payment provider request latency và error rate.
- Database connection pool và lock wait.
- Pod readiness, restart và rollout progress.
- Queue lag của payment event consumer.

**Chỉ báo nghiệp vụ:**

- Checkout started.
- Payment attempt.
- Payment authorized.
- Order created.
- Payment failure theo reason.
- Duplicate charge hoặc duplicate order.
- Checkout completion rate.
- Support contact liên quan thanh toán.

**Cách đánh giá:**

1. Ghi baseline theo khung giờ tương đương trước release.
2. Triển khai canary với tỷ lệ traffic nhỏ và gắn release marker.
3. So sánh latency, error rate và payment success theo revision.
4. Kiểm tra guardrail duplicate charge và order creation.
5. Mở rộng traffic khi metric kỹ thuật ổn định và có đủ mẫu giao dịch.
6. Theo dõi thêm các metric chậm như refund và support contact.
7. Nếu lỗi kỹ thuật nghiêm trọng hoặc guardrail nghiệp vụ vượt ngưỡng, pause rollout và áp dụng runbook.

Nếu p95 giảm nhưng payment success giảm, không thể coi release là thành công. Nếu latency tăng nhẹ nhưng transaction success và SLO vẫn đạt, cần đánh giá theo ngưỡng đã định thay vì phản ứng với một metric đơn lẻ.

## 23. Quy tắc quyết định continue, pause và rollback

Trước rollout, cần định nghĩa điều kiện hành động:

- **Continue:** các chỉ báo kỹ thuật nằm trong guardrail, chỉ báo nghiệp vụ không suy giảm đáng kể, dữ liệu đủ tin cậy và rollout đạt readiness.
- **Pause:** có tín hiệu bất thường chưa rõ nguyên nhân, mẫu chưa đủ hoặc metric mâu thuẫn; giữ nguyên tỷ lệ traffic để điều tra.
- **Rollback hoặc disable feature:** lỗi nghiêm trọng, vi phạm SLO, guardrail quan trọng vượt ngưỡng hoặc có rủi ro dữ liệu/giao dịch.
- **Escalate:** tác động liên quan dependency ngoài quyền kiểm soát, dữ liệu sai lệch hoặc sự cố cần chủ sở hữu nghiệp vụ quyết định.

Một số điều kiện cần xử lý ngay, chẳng hạn duplicate charge, mất dữ liệu hoặc lỗi bảo mật. Không nên chờ cửa sổ thống kê đầy đủ cho các tình huống này.

Rollback code không luôn sửa được dữ liệu đã ghi. Nếu release tạo side effect hoặc thay đổi schema, cần phối hợp rollback với forward-fix, compensation hoặc phục hồi dữ liệu theo runbook.

## 24. Những lỗi thường gặp khi theo dõi thay đổi

**Chỉ xem CPU và memory:** có thể bỏ lỡ lỗi logic và suy giảm conversion.

**Chỉ xem doanh thu tổng:** khó phát hiện endpoint hoặc cohort nhỏ bị lỗi.

**Dùng average latency:** che giấu tail latency.

**Không phân đoạn theo revision:** metric của phiên bản cũ và mới bị trộn.

**Không có deployment marker:** khó liên hệ thay đổi với thời điểm metric đổi.

**Thay định nghĩa metric trong release:** số liệu trước và sau không còn so sánh trực tiếp.

**Không kiểm tra event duplication hoặc ingestion lag:** chỉ báo nghiệp vụ có thể tăng/giảm giả tạo.

**Alert quá nhiều theo tài nguyên:** người trực bị nhiễu bởi metric không có tác động.

**Alert quá muộn theo outcome:** sự cố nghiêm trọng chỉ được phát hiện sau khi người dùng đã bị ảnh hưởng lâu.

**Rollback theo một metric duy nhất:** có thể phản ứng quá mức với nhiễu hoặc bỏ qua một guardrail quan trọng khác.

## 25. Checklist quan sát trước, trong và sau release

Trước release:

- [ ] Xác định mục tiêu thay đổi và hành trình nghiệp vụ có thể bị ảnh hưởng.
- [ ] Chọn metric kỹ thuật và nghiệp vụ liên quan.
- [ ] Định nghĩa tử số, mẫu số, đơn vị và cửa sổ đo.
- [ ] Ghi baseline theo khung giờ và traffic mix phù hợp.
- [ ] Xác định guardrail, ngưỡng và thời gian duy trì.
- [ ] Kiểm tra instrumentation, event schema và dữ liệu telemetry.
- [ ] Gắn release ID, commit SHA và artifact digest.
- [ ] Chuẩn bị dashboard, alert và runbook.

Trong rollout:

- [ ] Theo dõi readiness, available replicas và rollout progress.
- [ ] So sánh latency, traffic, error và saturation theo revision.
- [ ] Theo dõi dependency, queue và retry.
- [ ] Quan sát transaction success và guardrail nghiệp vụ.
- [ ] Phân đoạn theo region, endpoint, client và cohort khi cần.
- [ ] Pause hoặc rollback theo điều kiện đã định.
- [ ] Ghi lại quyết định và mốc thời gian.

Sau release:

- [ ] Xác minh tất cả instance đang chạy đúng revision.
- [ ] Đối chiếu metric kỹ thuật với SLO.
- [ ] Đối chiếu outcome nghiệp vụ với baseline.
- [ ] Kiểm tra event bị mất, trùng và dữ liệu cập nhật trễ.
- [ ] Theo dõi các chỉ báo có chu kỳ dài hơn.
- [ ] Lưu release record và kết quả sau phát hành.
- [ ] Ghi nhận phát hiện và cập nhật guardrail/runbook nếu cần.

## Kết luận

Chỉ báo kỹ thuật cho biết hệ thống có khỏe, đủ capacity và xử lý request đúng hạn hay không; chỉ báo nghiệp vụ cho biết người dùng có hoàn tất công việc và tổ chức có đạt kết quả mong muốn hay không. Cần kết hợp golden signals, RED/USE, SLI/SLO, deployment metrics, transaction outcomes và các guardrail phù hợp với thay đổi.

Một quy trình quan sát hiệu quả bắt đầu bằng baseline và định nghĩa metric nhất quán, gắn telemetry với release revision, phân đoạn dữ liệu theo nhóm phù hợp và đặt cửa sổ đánh giá theo tốc độ phản ứng của từng chỉ báo. Khi dashboard, alert, trace và runbook được liên kết, nhóm có thể quyết định tiếp tục, tạm dừng hoặc rollback dựa trên tác động thực tế thay vì chỉ dựa vào trạng thái pipeline.

