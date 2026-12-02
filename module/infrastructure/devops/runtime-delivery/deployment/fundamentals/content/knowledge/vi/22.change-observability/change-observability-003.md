# Theo dõi tỷ lệ lỗi, độ trễ, lưu lượng và mức sử dụng tài nguyên

## 1. Vì sao phải quan sát thay đổi sau triển khai?

Một bản triển khai có thể hoàn tất ở tầng điều phối nhưng vẫn làm giảm chất lượng dịch vụ. Replica mới có thể khởi động và vượt readiness probe, trong khi tỷ lệ request lỗi tăng nhẹ, p99 latency kéo dài, lưu lượng bị dồn vào một vùng hoặc CPU bị throttling. Nếu chỉ nhìn trạng thái Pod hoặc một endpoint health, nhóm có thể bỏ lỡ suy giảm đang ảnh hưởng đến người dùng.

Quan sát thay đổi (change observability) là việc theo dõi có chủ đích các tín hiệu kỹ thuật và nghiệp vụ trước, trong và sau khi triển khai để xác định thay đổi có gây tác động ngoài dự kiến hay không. Bốn nhóm tín hiệu quan trọng thường được gọi là golden signals:

- **Error rate:** tỷ lệ request hoặc thao tác thất bại.
- **Latency:** thời gian hệ thống xử lý request hoặc hoàn thành công việc.
- **Traffic:** lượng yêu cầu hoặc công việc đi vào hệ thống.
- **Saturation/resource utilization:** mức độ bận và phần capacity còn lại của tài nguyên.

Bốn nhóm này cần được xem cùng nhau. Error rate có thể tăng vì traffic burst làm dependency quá tải; latency có thể tăng do CPU throttling dù số request không đổi; CPU có thể giảm vì traffic không đến được service; queue backlog có thể tăng dù API vẫn trả thành công vì xử lý bất đồng bộ bị chậm.

Mục tiêu quan sát sau triển khai là phát hiện thay đổi bất thường đủ sớm để quyết định tiếp tục rollout, giữ nguyên tỷ lệ traffic, dừng mở rộng hoặc kích hoạt phương án khôi phục. Kết quả cũng giúp xác định nguyên nhân, so sánh phiên bản và tạo bằng chứng cho release handoff.

Một quy trình quan sát cần trả lời:

- Các chỉ số trước và sau deploy thay đổi như thế nào?
- Lỗi có tăng theo version, endpoint, region, tenant hoặc dependency nào không?
- Độ trễ tăng ở phân vị nào và trong giai đoạn nào của request?
- Lưu lượng thực tế có đúng với traffic dự kiến không?
- CPU, memory, network, disk, connection pool và queue còn đủ headroom không?
- Sự suy giảm bắt đầu cùng thời điểm thay đổi nào?
- Metrics có đủ mới, đủ mẫu và gắn đúng release để đưa ra kết luận không?
- Ngưỡng nào yêu cầu hold, rollback hoặc escalation?

## 2. Golden signals, RED và USE

Golden signals là cách nhóm các tín hiệu quan trọng để quan sát dịch vụ. Hai phương pháp RED và USE giúp tổ chức metric chi tiết hơn.

### Golden signals

| Signal | Nội dung | Câu hỏi vận hành |
|---|---|---|
| Errors | Request lỗi, timeout, từ chối hoặc kết quả nghiệp vụ thất bại | Người dùng có gặp lỗi nhiều hơn không? |
| Latency | Thời gian xử lý request hoặc công việc | Hệ thống có chậm hơn không? |
| Traffic | Request rate, transaction rate, message rate hoặc throughput | Tải hiện tại là bao nhiêu và phân bố ra sao? |
| Saturation | Mức sử dụng hoặc hàng đợi chờ tài nguyên | Tài nguyên nào đang gần giới hạn? |

### RED cho dịch vụ request-driven

RED gồm:

- **Rate:** số request mỗi giây hoặc mỗi phút.
- **Errors:** số và tỷ lệ request lỗi.
- **Duration:** phân bố thời gian xử lý request.

RED hữu ích cho API, gateway và service xử lý request. Nên phân loại theo route hoặc operation đã chuẩn hóa, method, status class, service version và region. Tránh dùng URL đầy đủ chứa ID động làm nhãn metric.

### USE cho tài nguyên

USE gồm:

- **Utilization:** tỷ lệ tài nguyên đang được sử dụng.
- **Saturation:** mức công việc phải chờ vì tài nguyên không đáp ứng ngay.
- **Errors:** lỗi liên quan đến tài nguyên.

USE phù hợp với CPU, memory, disk, network, connection pool và thread pool. Ví dụ CPU utilization cao là tín hiệu bận; CPU throttling hoặc run queue tăng cho thấy workload phải chờ CPU. Disk utilization không chỉ là phần trăm dung lượng đã dùng; cần quan sát IOPS, throughput, latency và queue depth để biết storage có đang bão hòa hay không.

RED và USE bổ sung cho nhau. RED cho biết chất lượng của request path; USE giúp tìm tài nguyên có thể tạo ra suy giảm đó. Không nên chỉ chọn một bộ metric rồi bỏ qua dependency hoặc nghiệp vụ.

## 3. Thiết kế metric có ngữ nghĩa rõ ràng

Metric chỉ hữu ích khi người đọc biết nó đo gì, đơn vị nào, phạm vi nào và được tổng hợp ra sao. Một tên metric mơ hồ như request_count có thể đếm request nhận vào, request hoàn tất, request lỗi hoặc lần thử lại.

Mỗi metric quan trọng nên có:

- Tên ổn định và mô tả ý nghĩa.
- Loại metric và đơn vị.
- Phạm vi: service, endpoint, worker, region hoặc dependency.
- Quy tắc đếm và thời điểm ghi nhận.
- Nhãn được phép sử dụng.
- Nguồn phát metric và phiên bản instrumentation.
- Độ trễ cập nhật và thời gian lưu.
- Owner và dashboard/alert liên quan.

### Counter, gauge và histogram

| Loại metric | Ý nghĩa | Ví dụ |
|---|---|---|
| Counter | Giá trị chỉ tăng trong vòng đời tiến trình; thường dùng để tính tốc độ hoặc tổng số sự kiện | Tổng request, tổng lỗi, số retry |
| Gauge | Giá trị có thể tăng hoặc giảm theo thời gian | Số request đang chạy, memory đang dùng, queue depth |
| Histogram | Phân phối các quan sát theo bucket để tính phân vị và tổng | Request duration, query latency, payload size |
| Summary | Tổng hợp quan sát và có thể cung cấp quantile tại tiến trình | Duration quantile tại một instance |

Counter thường cần được chuyển thành rate trong một khoảng thời gian để so sánh tải. Gauge cho biết trạng thái tại thời điểm lấy mẫu. Histogram cho phép tổng hợp phân phối qua nhiều instance nếu bucket được thiết kế nhất quán.

Không nên cộng trực tiếp các quantile được tính riêng trên từng replica để suy ra quantile toàn service. Ví dụ p99 của replica A và p99 của replica B không thể lấy trung bình để có p99 toàn cụm. Với hệ thống phân tán, cần tổng hợp histogram bucket rồi tính phân vị trên dữ liệu đã gộp.

### Metric phải có đơn vị và phạm vi

Latency nên ghi rõ milliseconds hoặc seconds; throughput nên là request/second, messages/second hoặc bytes/second; memory nên ghi byte hoặc một đơn vị chuẩn. Phân biệt CPU utilization của container với node, heap với resident memory, và số kết nối đang mở với số connection pool đang chờ.

Một dashboard có thể gây quyết định sai nếu trộn metric theo đơn vị, scope hoặc khoảng thời gian khác nhau. Tên, mô tả và đơn vị nên được chuẩn hóa ngay khi instrument.

## 4. Theo dõi error rate đúng cách

Error rate thường được tính bằng số request lỗi chia cho tổng request trong cùng phạm vi và cùng khoảng thời gian:

\[
Error\ Rate = \frac{Failed\ Requests}{Total\ Requests} \times 100\%
\]

Cần xác định rõ request nào được xem là lỗi. HTTP 5xx thường là lỗi server; 4xx có thể là lỗi client hợp lệ như validation hoặc permission denied. Timeout, connection reset, retry exhaustion và lỗi nghiệp vụ có thể không xuất hiện như 5xx nhưng vẫn làm thao tác thất bại.

### Phân loại lỗi

Nên phân loại tối thiểu:

- Server error: lỗi xử lý nội bộ hoặc dependency.
- Client error: request không hợp lệ hoặc không đủ quyền.
- Timeout: thao tác không hoàn tất trong thời hạn.
- Dependency error: database, cache, broker hoặc API ngoài lỗi.
- Rejected/throttled: hệ thống chủ động từ chối do quota hoặc capacity.
- Business failure: thao tác kỹ thuật thành công nhưng kết quả nghiệp vụ không đạt.
- Cancelled/aborted: request bị hủy bởi client hoặc hệ thống.

Không nên gộp tất cả 4xx thành lỗi ứng dụng, cũng không nên bỏ qua 429 hoặc timeout nếu chúng làm người dùng không hoàn tất được công việc. Cần có định nghĩa service-level cho failed request và business failure.

### Đếm retry và request logic

Một thao tác logic có thể tạo nhiều lần gọi do retry. Nếu đếm mọi attempt, error rate ở tầng HTTP có thể khác tỷ lệ giao dịch cuối cùng thất bại. Nên quan sát cả:

- Request attempts.
- Logical operations.
- Retry count và retry exhaustion.
- Successful completion sau retry.
- Idempotency conflict hoặc duplicate operation.

Ví dụ, 100 thao tác người dùng có thể tạo 120 request attempt vì 20 lần retry. Nếu 10 attempt đầu tiên thất bại nhưng retry thành công, attempt error rate là 8,3% trong khi tỷ lệ thao tác thất bại cuối cùng có thể bằng 0%. Hai số đo trả lời hai câu hỏi khác nhau và nên được đặt tên riêng.

### Error budget và tỷ lệ lỗi

Error rate cần được đặt trong ngữ cảnh SLO. Nếu SLO availability là 99,9% trong một chu kỳ, error budget tương ứng là 0,1% request lỗi theo định nghĩa SLI đã thống nhất. Không nên dùng cùng một ngưỡng cho mọi endpoint; thao tác thanh toán hoặc đăng nhập có thể có mục tiêu khác endpoint phụ trợ.

Theo dõi cả số lỗi tuyệt đối và tỷ lệ lỗi. Với traffic rất thấp, một lỗi có thể tạo tỷ lệ cao nhưng không có ý nghĩa thống kê; với traffic rất lớn, một tỷ lệ nhỏ vẫn có thể ảnh hưởng nhiều người dùng.

## 5. Theo dõi latency theo phân vị

Latency là thời gian từ điểm bắt đầu đến khi một request hoặc công việc hoàn tất. Thời điểm bắt đầu/kết thúc cần được định nghĩa nhất quán. Ví dụ, latency tại gateway có thể gồm thời gian chờ kết nối, xử lý upstream và truyền response; latency tại ứng dụng có thể chỉ đo phần xử lý nội bộ.

Các phân vị thường dùng:

- **p50:** một nửa số quan sát có latency không vượt quá giá trị này; mô tả trải nghiệm điển hình.
- **p90/p95:** phản ánh nhóm request chậm hơn phần lớn request.
- **p99:** tập trung vào tail latency, nơi có thể xuất hiện timeout, queueing hoặc dependency chậm.
- **Maximum:** giá trị lớn nhất, nhạy với outlier và số lượng mẫu.

Average latency có thể che khuất tail latency. Ví dụ 99 request mất 50 ms và một request mất 5 giây có thể tạo average không quá lớn, nhưng người dùng gặp request chậm vẫn có trải nghiệm rất kém.

### Đo đúng ranh giới

Nên đo latency ở nhiều tầng khi cần chẩn đoán:

- Gateway/ingress: thời gian người dùng chờ ở biên.
- Application handler: thời gian xử lý trong service.
- Database query: thời gian truy vấn và chờ connection.
- Cache/broker/API ngoài: thời gian gọi dependency.
- Queue processing: thời gian từ lúc message được nhận đến lúc xử lý xong.
- End-to-end: thời gian hoàn thành toàn bộ luồng nghiệp vụ.

Không cộng các percentile của từng tầng để suy ra percentile end-to-end. Một trace có thể giúp thấy thời gian của từng span trong một request cụ thể; phân phối tổng thể cần được đo trực tiếp ở ranh giới tương ứng.

### Tail latency và queueing

Khi một tài nguyên gần bão hòa, thời gian chờ có thể tăng nhanh hơn mức tăng tải. Request có thể mất phần lớn thời gian ở connection pool, thread pool hoặc queue chứ không phải trong phần code xử lý. Vì vậy, latency cần được ghép với queue wait, in-flight count, pool wait và saturation metrics.

Cần đặt histogram bucket phù hợp với SLO. Nếu SLO p99 là 300 ms nhưng bucket lớn nhất chỉ 100 ms, hệ thống không thể quan sát tốt vùng vượt ngưỡng. Bucket quá nhiều có thể làm tăng chi phí lưu trữ và cardinality; chọn ranh giới quanh các mức có ý nghĩa vận hành.

## 6. Theo dõi traffic và thông lượng

Traffic mô tả lượng công việc hệ thống nhận và xử lý. Với API, thường đo request rate. Với worker, đo jobs/messages received và completed. Với storage, đo bytes read/written. Với streaming, đo event rate và throughput.

Các chiều cần xem:

- Incoming request rate và completed request rate.
- Request rate theo route, method, region và cohort.
- Throughput đọc/ghi database.
- Message publish/consume rate.
- Job enqueue, start, success và failure.
- Payload size và bytes/sec.
- Active sessions hoặc concurrent connections.
- Traffic phân bố theo replica, zone hoặc tenant tier.

### Incoming và completed throughput

Incoming rate cao hơn completed rate kéo dài có thể làm queue hoặc in-flight work tăng. Nếu incoming rate giảm nhưng completed rate vẫn cao, hệ thống có thể đang xử lý backlog. Chỉ nhìn một counter có thể bỏ qua trạng thái tích lũy.

Với queue, theo dõi:

- Enqueue rate.
- Dequeue/consume rate.
- Queue depth.
- Oldest message age.
- Consumer lag.
- Retry và dead-letter rate.

Queue depth tăng không nhất thiết ngay lập tức gây lỗi nếu backlog vẫn trong giới hạn thời gian nghiệp vụ. Nhưng oldest message age tăng vượt SLO có thể là dấu hiệu rõ hơn rằng công việc bị chậm.

### Phân bố traffic

Tổng traffic có thể ổn định nhưng bị lệch giữa replica hoặc region. Ví dụ một zone nhận 70% request trong khi các zone khác còn rảnh. Theo dõi request per instance, connection count, load balancer distribution và traffic theo zone giúp phát hiện hot spot.

Traffic cũng có thể thay đổi do cache hit ratio, client retry hoặc health check. Một phiên bản mới có thể tạo nhiều request nội bộ hơn cho cùng một giao dịch người dùng. Nên quan sát cả user-level operations và service-to-service calls để phát hiện amplification.

## 7. Theo dõi mức sử dụng và bão hòa tài nguyên

Resource utilization cho biết tài nguyên đang được dùng bao nhiêu. Saturation cho biết workload phải chờ hoặc bị giới hạn vì tài nguyên không đáp ứng kịp. Hai khái niệm liên quan nhưng không đồng nhất.

### CPU

Theo dõi:

- CPU usage theo process, container và node.
- CPU request/limit nếu dùng container orchestration.
- CPU throttling và thời gian bị throttle.
- Run queue hoặc load average theo ngữ cảnh hệ điều hành.
- CPU steal hoặc noisy-neighbor nếu chạy trên môi trường ảo hóa.

CPU usage cao trong thời gian ngắn có thể bình thường. Nhưng CPU throttling cao cùng latency tăng cho thấy limit có thể quá thấp hoặc workload tăng bất thường. Load average không phải phần trăm CPU; cần đọc theo số core và trạng thái tiến trình.

### Memory

Theo dõi:

- Working set hoặc resident memory.
- Heap usage và garbage collection.
- Container memory limit và phần headroom.
- Page fault, swap và memory pressure.
- OOM kill/restart.
- Cache memory và eviction.
- Memory leak trend qua thời gian.

Memory usage cao không luôn là xấu nếu hệ thống dùng memory làm cache. Cần phân biệt cache có thể giải phóng với memory bắt buộc, theo dõi eviction, GC pause và OOM. Một tiến trình có thể vượt container limit và bị kill trước khi node hết memory.

### Disk và storage

Theo dõi:

- IOPS và throughput.
- Read/write latency.
- Queue depth và utilization.
- Free capacity và tốc độ tăng dung lượng.
- Filesystem inode usage.
- Disk errors và saturation.
- Database WAL/redo, log growth và checkpoint activity.

Dung lượng còn trống và khả năng xử lý I/O là hai giới hạn khác nhau. Một volume có thể còn nhiều GB nhưng đã đạt trần IOPS hoặc latency cao. Ngược lại, I/O hiện tại thấp nhưng dung lượng sắp đầy cũng là rủi ro.

### Network

Theo dõi:

- Bytes/sec và packets/sec.
- Throughput theo interface, pod hoặc service.
- Packet loss, retransmission và connection reset.
- Connection tracking và socket exhaustion.
- DNS latency/error.
- TLS handshake latency và certificate failures.
- Network policy hoặc service mesh proxy saturation.

Network utilization thấp không chứng minh kết nối tốt nếu có packet loss hoặc DNS timeout. Với service-to-service, cần kết hợp network metrics với trace và dependency error.

### Thread, connection pool và các giới hạn logic

Tài nguyên không chỉ là CPU/RAM. Thread pool, database connection pool, file descriptor, rate limit, API quota và worker concurrency cũng có thể bão hòa.

Các tín hiệu cần theo dõi:

- Active, idle và waiting connection.
- Pool acquisition latency và timeout.
- In-flight requests và pending tasks.
- Thread count, blocked thread và queue wait.
- Open file descriptor và socket.
- Rate-limit rejection và quota remaining.
- Worker concurrency và task backlog.

Một pool có thể đạt giới hạn trong khi CPU vẫn thấp. Request khi đó chờ connection và latency tăng. Tăng pool một cách tự động có thể làm database quá tải hơn; cần kiểm tra capacity của cả hai phía.

## 8. Quan sát dependency và tác động lan truyền

Một service không hoạt động độc lập. Thay đổi ở ứng dụng có thể làm tăng tải database, cache, broker, API ngoài hoặc service khác. Cần quan sát cả service chính và các dependency quan trọng.

Với mỗi dependency, nên có:

- Request/operation rate.
- Error, timeout và retry rate.
- Latency theo phân vị.
- Connection/concurrency và queue wait.
- CPU, memory, I/O hoặc quota còn lại nếu có quyền quan sát.
- Circuit breaker state.
- Replication lag, consumer lag hoặc cache eviction.
- Tỷ lệ fallback/degraded behavior.

### Dependency amplification

Một thay đổi code có thể làm một request người dùng tạo thêm nhiều lời gọi dependency. Nếu một request trước đây gọi database hai lần nhưng phiên bản mới gọi sáu lần, cùng traffic người dùng có thể tăng database QPS gấp ba.

Theo dõi fan-out, calls per operation, retry attempts và payload size. Trace giúp xác định service nào phát sinh thêm call; metric tổng hợp giúp biết mức tăng có phổ biến hay chỉ xảy ra với một nhóm request.

### Tách lỗi nguồn và lỗi lan truyền

Nếu database chậm, nhiều service có thể cùng tăng latency và error. Không nên quy tất cả lỗi cho service vừa deploy. Cần so sánh thời điểm, dependency span, error code và service version. Nếu lỗi bắt đầu trước deploy hoặc xuất hiện đồng thời ở nhiều service không liên quan, có thể là sự cố dependency hoặc hạ tầng chung.

## 9. Gắn telemetry với release và phiên bản

Để xác định tác động của một thay đổi, metric cần cho biết request được xử lý bởi phiên bản nào và thuộc release nào. Nếu chỉ có tổng metric service, lỗi của phiên bản mới có thể bị hòa lẫn với traffic của phiên bản cũ.

Các thuộc tính hữu ích:

- Service name và environment.
- Application version hoặc build revision.
- Artifact digest hoặc release ID theo cách phù hợp.
- Deployment revision.
- Region, zone hoặc cluster.
- Route template hoặc operation name.
- Outcome class/status class.
- Canary cohort hoặc traffic weight.
- Dependency/service target.

Không nên đưa artifact digest dài, request ID, user ID, order ID hoặc URL chứa ID động vào metric labels. Các giá trị có vô số khả năng sẽ làm cardinality tăng mạnh. Những định danh chi tiết nên nằm trong log/trace hoặc release metadata có thể tra cứu.

### Version-aware comparison

Trong rolling update, dashboard nên cho phép so sánh:

- Phiên bản cũ và mới trong cùng khoảng thời gian.
- Canary cohort và control cohort.
- Region đã rollout và region chưa rollout.
- Request path bị ảnh hưởng và path không đổi.
- Error/latency trước và sau thời điểm chuyển traffic.

So sánh cần xét khác biệt traffic và mix request. Nếu phiên bản mới nhận nhiều request phức tạp hơn, latency cao hơn không nhất thiết do regression. Có thể phân tầng theo route, payload class hoặc operation type đã chuẩn hóa.

### Correlation và release markers

Ghi deployment event hoặc release marker vào hệ thống observability tại thời điểm bắt đầu, từng checkpoint và hoàn tất rollout. Marker nên chứa release ID, version, environment, region và tỷ lệ traffic. Khi xem chart, người vận hành có thể liên hệ thay đổi metric với mốc triển khai.

Đồng bộ thời gian giữa hệ thống build, deploy, metric và log. Timestamp sai lệch có thể khiến nhóm kết luận nhầm rằng lỗi xảy ra trước hoặc sau deploy.

## 10. Baseline và cách so sánh trước/sau deploy

Baseline là trạng thái tham chiếu trước khi thay đổi. Một baseline hữu ích cần được lấy trong điều kiện đủ tương đồng về traffic, thời gian trong ngày, ngày trong tuần và workload.

Nên ghi baseline cho:

- Error rate theo endpoint và operation.
- p50/p95/p99 latency.
- Request rate và completed throughput.
- CPU, memory, throttling và restart.
- Disk/network saturation.
- Connection pool wait và dependency latency.
- Queue depth, oldest message age và consumer lag.
- Business success rate và các chỉ số quan trọng.

### So sánh cùng điều kiện

Traffic thay đổi theo giờ hoặc theo ngày. So sánh 10 phút sau deploy với 10 phút trước deploy có thể không công bằng nếu traffic tăng do giờ cao điểm. Có thể so sánh với cùng khung giờ ngày trước, baseline rolling hoặc control cohort chưa nhận phiên bản mới.

Cần ghi rõ khoảng thời gian, số mẫu và khác biệt tải. Không so sánh p99 từ 20 request với p99 từ hàng triệu request rồi coi hai giá trị có độ tin cậy như nhau.

### Baseline không phải mục tiêu cố định

Nếu service vốn đã vi phạm SLO trước deploy, việc metric sau deploy không xấu hơn không có nghĩa release đạt yêu cầu. Cần phân biệt regression do release với trạng thái sức khỏe tổng thể. Gate có thể yêu cầu vừa không suy giảm quá mức vừa duy trì trong SLO đã thống nhất.

## 11. Quan sát canary và progressive rollout

Canary cho phép quan sát phiên bản mới trên một phần traffic trước khi mở rộng. Để so sánh có ý nghĩa, cần biết chính xác traffic weight, cohort và thời điểm thay đổi.

Một chuỗi quan sát:

1. Ghi baseline và release marker.
2. Triển khai phiên bản mới nhưng chưa nhận hoặc chỉ nhận traffic nội bộ.
3. Chạy smoke test và kiểm tra workload/resource.
4. Chuyển một tỷ lệ nhỏ traffic.
5. Chờ đủ số mẫu và observation interval.
6. So sánh error, latency, throughput, saturation và business metrics theo version.
7. Giữ, tăng, giảm hoặc dừng traffic theo policy.
8. Lặp lại ở mỗi checkpoint.
9. Sau khi rollout hoàn tất, tiếp tục quan sát để phát hiện tác động trễ.

### Canary cần có đối chứng phù hợp

Một nhóm canary có thể khác nhóm còn lại về region, tenant hoặc loại request. Nếu có thể, phân phối traffic sao cho cohort tương đương và giữ cách chọn ổn định. Nếu không có đối chứng trực tiếp, so sánh với baseline và phân tầng theo loại workload.

Không tăng traffic chỉ vì metric tổng service vẫn ổn. Phiên bản mới có thể gây lỗi cho một endpoint hoặc một tenant nhỏ nhưng bị che bởi phần lớn traffic không bị ảnh hưởng.

### Stop conditions

Có thể dừng mở rộng khi:

- Error rate vượt ngưỡng hoặc error budget burn tăng bất thường.
- p95/p99 latency vượt SLO hoặc tăng đáng kể so với control.
- CPU throttling, memory pressure hoặc restart tăng.
- Connection pool wait, database latency hoặc broker lag vượt ngưỡng.
- Business success rate giảm.
- Metrics không cập nhật hoặc sample size không đủ để kết luận.
- Một region hoặc cohort có tác động nghiêm trọng dù tổng thể chưa vượt ngưỡng.

Ngưỡng cần được service owner xác định trước. Không nên tùy tiện dùng cùng một con số cho tất cả service.

## 12. SLO, error budget và burn rate

Service Level Indicator (SLI) là chỉ số đo chất lượng mà người dùng nhận được. Service Level Objective (SLO) là mục tiêu cho SLI trong một khoảng thời gian. Error budget là phần sai lệch cho phép trước khi SLO bị vi phạm.

Ví dụ, nếu availability SLO là 99,9% trong 30 ngày và SLI đếm request thành công trên tổng request hợp lệ, error budget là 0,1% request lỗi trong kỳ đó. SLO có thể được định nghĩa riêng cho latency, freshness hoặc completion của tác vụ nền.

### Burn rate

Burn rate biểu thị tốc độ tiêu thụ error budget so với tốc độ cho phép để đạt SLO. Nếu budget đang bị tiêu thụ nhanh hơn nhiều lần mức bình thường, release có thể đang tạo rủi ro ngay cả khi error rate tuyệt đối chưa vượt một ngưỡng tĩnh.

Theo dõi burn rate trên cửa sổ ngắn và dài giúp phân biệt spike ngắn với suy giảm kéo dài. Một cảnh báo nhiều cửa sổ có thể giảm false positive nhưng vẫn phát hiện nhanh khi ngân sách bị tiêu hao đột ngột.

### Error budget trong rollout

Trong progressive delivery, error budget có thể được dùng như một gate. Nếu rollout làm burn rate vượt policy, dừng tăng traffic và điều tra. Nếu service đã gần cạn budget trước khi deploy, nhóm có thể yêu cầu rollout chậm hơn hoặc trì hoãn thay đổi rủi ro cao.

Không nên dùng SLO làm lý do bỏ qua lỗi nghiệp vụ quan trọng. Một thao tác thanh toán sai số tiền có thể rất nghiêm trọng dù availability và latency vẫn đạt mục tiêu.

## 13. Dashboard quan sát thay đổi

Dashboard cần giúp người vận hành trả lời nhanh: release nào đang chạy, người dùng bị ảnh hưởng ra sao, điểm nghẽn nằm ở đâu và quyết định tiếp theo là gì.

Một bố cục có thể gồm:

| Khu vực | Nội dung |
|---|---|
| Release context | Release ID, version, digest, deployment marker, traffic weight |
| Golden signals | Error rate, latency p50/p95/p99, traffic, saturation |
| Version comparison | Metric theo old/new version, canary/control |
| Resource health | CPU, memory, throttling, restart, disk, network |
| Dependency health | DB, cache, broker, API ngoài, connection/lag |
| Business outcomes | Giao dịch thành công, conversion, job completion |
| Rollout progress | Batch/region, replica state, checkpoint, decision |
| Evidence | Alert, trace, log query, smoke test và verification report |

### Dashboard phải có ngữ cảnh

Mỗi biểu đồ cần tên, đơn vị, phạm vi và thời gian. Cần hiển thị traffic hoặc sample count cạnh tỷ lệ lỗi và phân vị latency. Nếu không có dữ liệu, thể hiện trạng thái no data hoặc stale thay vì vẽ số 0.

Dashboard theo release cần có link đến deployment record, change record và runbook. Người trực không nên phải tự tìm tên image hoặc thời điểm rollout từ nhiều hệ thống.

### Không nhồi mọi metric vào một màn hình

Một dashboard tổng quan nên hiển thị các tín hiệu đủ để quyết định. Dashboard chi tiết có thể phân rã theo endpoint, region, dependency hoặc resource. Tránh quá nhiều chart không có hành động tương ứng; mỗi panel nên trả lời một câu hỏi vận hành.

## 14. Alerting và ngưỡng phản ứng

Alert cần báo một tình trạng cần hành động. Không phải mọi metric dao động đều cần gửi cảnh báo. Một alert tốt nêu rõ service, environment, tín hiệu, ngưỡng, thời gian duy trì, mức ảnh hưởng và runbook.

Các nhóm alert thường gặp:

- Error rate hoặc timeout vượt ngưỡng.
- p95/p99 latency vượt SLO.
- Traffic giảm bất thường hoặc request bị dồn vào một vùng.
- CPU throttling hoặc memory pressure kéo dài.
- OOM kill, restart loop hoặc disk gần đầy.
- Connection pool wait và rejected connection tăng.
- Queue oldest message age hoặc consumer lag vượt giới hạn.
- Dependency error/latency tăng.
- Metrics stale hoặc telemetry ingestion bị gián đoạn.

### Alert theo symptom và cause

Symptom-based alert báo người dùng đang bị ảnh hưởng, ví dụ tỷ lệ request thành công giảm. Cause-based alert báo nguyên nhân tiềm năng, ví dụ CPU throttling cao. Nên ưu tiên alert theo symptom để phản ánh tác động; cause alert giúp chẩn đoán và có thể tạo cảnh báo sớm trước khi SLO bị ảnh hưởng.

### Chống alert fatigue

- Dùng thời gian duy trì và nhiều cửa sổ phù hợp.
- Gộp alert cùng nguyên nhân hoặc cùng service.
- Có severity và routing rõ ràng.
- Tránh cảnh báo từng replica nếu vấn đề ở cấp service.
- Có runbook hoặc hành động cụ thể.
- Theo dõi alert không được xử lý và false positive.
- Không tắt alert chỉ vì nó gây phiền; điều chỉnh điều kiện và ngưỡng có bằng chứng.

Nếu telemetry backend mất dữ liệu, cần alert riêng về observability pipeline. Không thể kết luận service khỏe khi hệ thống không còn đo được service.

## 15. Cardinality, sampling và chi phí telemetry

Metrics thường được gắn labels để phân nhóm. Mỗi tổ hợp label tạo một time series. Nếu dùng user ID, request ID, order ID hoặc URL đầy đủ làm label, số series có thể tăng rất nhanh, gây tốn bộ nhớ, chi phí và làm chậm hệ thống observability.

Nhãn nên có tập giá trị giới hạn:

- service, environment và region.
- version hoặc release channel với số lượng kiểm soát.
- route template thay vì URL cụ thể.
- HTTP method và status class.
- operation name hoặc dependency name.
- outcome class và workload type.

Định danh có cardinality cao nên nằm trong log hoặc trace, nơi có thể truy vấn theo ID khi điều tra. Không dùng dữ liệu nhạy cảm hoặc thông tin cá nhân làm label.

### Sampling trace

Trace có thể được lấy mẫu để kiểm soát chi phí. Sampling cần giữ đủ trace lỗi, trace chậm và một mẫu request bình thường. Nếu chỉ lấy mẫu ngẫu nhiên thấp, lỗi hiếm hoặc tail latency có thể bị bỏ qua. Tail-based sampling có thể ưu tiên giữ trace có lỗi hoặc duration cao sau khi đã quan sát kết quả.

Metric nên được dùng để phát hiện xu hướng tổng thể; trace để phân tích một request; log để ghi sự kiện và ngữ cảnh chi tiết. Ba tín hiệu bổ sung nhau và nên liên kết bằng trace ID hoặc correlation ID.

### Retention và độ phân giải

Metric độ phân giải cao có thể hữu ích trong rollout nhưng không nhất thiết cần lưu lâu. Cần cân bằng thời gian lưu, downsampling, chi phí và yêu cầu audit. Với incident hoặc release quan trọng, có thể lưu snapshot hoặc report tại checkpoint để giữ bằng chứng sau khi dữ liệu chi tiết hết hạn.

## 16. Telemetry gap và cách diễn giải dữ liệu thiếu

Không có metric không đồng nghĩa không có lỗi. Dữ liệu có thể thiếu vì agent không chạy, scrape thất bại, exporter lỗi, network bị chặn, label bị đổi hoặc pipeline ingestion bị trễ.

Cần theo dõi:

- Last sample timestamp.
- Scrape/collection success rate.
- Ingestion delay.
- Missing series hoặc target down.
- Clock skew.
- Instrumentation version.
- Sampling rate và dropped spans.
- Dashboard query error.

Nếu metric stale vượt giới hạn, kết quả quan sát nên là UNKNOWN hoặc BLOCKED tùy policy. Không coi giá trị cuối cùng còn trên dashboard là trạng thái hiện tại nếu đã quá cũ.

### Phân biệt zero với no data

Zero request có thể là service không nhận traffic; no data có thể là collector không thu thập được. Hai trường hợp có ý nghĩa hoàn toàn khác nhau. Dashboard và alert phải giữ được sự khác biệt này.

Nếu một series biến mất sau deploy vì label version thay đổi, có thể dashboard cũ không còn hiển thị dữ liệu. Cần kiểm tra instrumentation và query trước khi kết luận service không hoạt động.

## 17. Quy trình điều tra khi metric thay đổi bất thường

Khi một tín hiệu vượt ngưỡng, nên đi theo trình tự từ xác nhận phạm vi đến kiểm tra nguyên nhân:

1. Xác nhận metric có dữ liệu mới, đúng environment và đúng release.
2. Xác định thời điểm bắt đầu, mức độ kéo dài và cohort bị ảnh hưởng.
3. So sánh phiên bản mới với phiên bản cũ và baseline.
4. Phân rã theo endpoint, region, dependency và loại workload.
5. Kiểm tra trace/log đại diện để tìm span hoặc lỗi nổi bật.
6. Đối chiếu resource saturation, queue wait và dependency health.
7. Kiểm tra thay đổi config, feature flag, schema, routing và traffic weight.
8. Đánh giá tác động nghiệp vụ và error budget.
9. Chọn hành động: tiếp tục, hold, giảm traffic, disable feature, rollback hoặc forward-fix.
10. Ghi quyết định, bằng chứng và người chịu trách nhiệm.

### Không nhầm tương quan với nguyên nhân

Metric thay đổi cùng thời điểm deploy không chứng minh deploy là nguyên nhân. Cần so sánh cohort chưa nhận thay đổi, dependency chung, traffic mix và các sự kiện hạ tầng. Tuy vậy, nếu tác động nghiêm trọng, có thể hold rollout trong lúc điều tra để giới hạn phạm vi; không cần chờ xác định nguyên nhân tuyệt đối mới dừng mở rộng.

### Dùng trace để lần theo latency

Một trace có thể cho thấy request dành 20 ms trong ứng dụng nhưng chờ 800 ms ở database connection pool hoặc API ngoài. Khi nhiều trace có cùng span chậm, kết hợp metric dependency để xác định đây là vấn đề phổ biến hay chỉ một request đặc biệt.

Log nên có release/version và correlation ID phù hợp, nhưng tránh ghi token, secret hoặc payload nhạy cảm. Giữ timestamp và severity nhất quán để đối chiếu giữa service.

## 18. Ví dụ: theo dõi canary của orders-api

Một nhóm triển khai orders-api phiên bản 4.7.0 lên production theo canary. Trước deploy, service có baseline:

- Request rate trung bình 1.200 request/giây.
- Error rate 0,15%.
- p95 latency 180 ms và p99 latency 420 ms.
- CPU trung bình 48%, memory working set 62%.
- Database connection pool wait gần 0.
- Consumer lag ổn định trong giới hạn SLO.

Nhóm ghi release marker, triển khai replica mới và chuyển 5% traffic. Dashboard phân biệt version 4.6.2 và 4.7.0.

Sau vài phút, metric cho thấy:

| Chỉ số | Version 4.6.2 | Version 4.7.0 | Nhận xét |
|---|---:|---:|---|
| Error rate | 0,15% | 0,42% | Canary cao hơn baseline |
| p95 latency | 180 ms | 260 ms | Độ trễ tăng |
| p99 latency | 420 ms | 890 ms | Tail latency tăng rõ |
| CPU usage | 48% | 67% | Tải xử lý tăng |
| DB pool wait | Gần 0 | 75 ms p95 | Có chờ connection |
| Request rate | 95% traffic | 5% traffic | Tỷ lệ routing đúng |

Trace cho thấy phiên bản mới thực hiện thêm truy vấn database cho mỗi request. Vì thế pool wait và p99 latency tăng. Nhóm giữ canary ở 5%, không tăng traffic, kiểm tra query plan và bổ sung index phù hợp trong môi trường thử nghiệm. Sau khi build artifact sửa lỗi, nhóm triển khai lại canary và lặp verification.

Nếu error rate hoặc latency vượt stop threshold, nhóm có thể chuyển traffic về phiên bản cũ theo rollback plan. Trước khi rollback, cần xác minh thay đổi schema và dữ liệu vẫn tương thích với 4.6.2.

Ví dụ cho thấy chỉ nhìn CPU hoặc deployment status sẽ bỏ sót điểm nghẽn. Kết hợp error, latency, traffic, resource và dependency metrics giúp xác định tác động và chọn hành động có căn cứ.

## 19. Checklist quan sát thay đổi trước, trong và sau deploy

**Trước triển khai:**

- [ ] Xác định golden signals và SLI quan trọng của service.
- [ ] Ghi baseline error rate, latency phân vị, traffic và resource saturation.
- [ ] Xác định dependency và metric liên quan.
- [ ] Kiểm tra dashboard, alert, trace và log đang thu thập dữ liệu mới.
- [ ] Gắn metric với service, environment, version và release marker.
- [ ] Định nghĩa stop threshold, observation window và owner.
- [ ] Kiểm tra metric labels không tạo cardinality hoặc lộ dữ liệu nhạy cảm.

**Trong rollout:**

- [ ] Theo dõi traffic weight và request distribution theo version/region.
- [ ] So sánh error rate và business failure theo cohort.
- [ ] Theo dõi p50/p95/p99 latency và timeout.
- [ ] Theo dõi CPU, throttling, memory, restart, disk và network.
- [ ] Kiểm tra pool wait, dependency latency, retry và quota.
- [ ] Theo dõi queue depth, oldest message age và consumer lag.
- [ ] Xác nhận metrics đủ mới và sample size đủ để kết luận.
- [ ] Hold hoặc dừng rollout nếu vượt ngưỡng đã định.

**Sau triển khai:**

- [ ] Hoàn tất observation window phù hợp với traffic và chu kỳ workload.
- [ ] So sánh với baseline và SLO, ghi rõ số mẫu và khoảng thời gian.
- [ ] Xác minh không còn replica hoặc worker ngoài compatibility window.
- [ ] Ghi release marker, dashboard snapshot và evidence.
- [ ] Ghi quyết định PASS, PASS WITH LIMITS, BLOCKED, FAIL hoặc UNKNOWN.
- [ ] Bàn giao known risks, dashboard, alert và follow-up cho owner.
- [ ] Đưa phát hiện và incident về backlog cải tiến instrumentation, test và rollout policy.

## 20. Kết nối change observability với độ tin cậy phát hành

Theo dõi error rate, latency, traffic và resource utilization giúp nhóm nhìn thấy tác động thực tế của một thay đổi thay vì chỉ dựa vào trạng thái triển khai. Golden signals cho biết người dùng và hệ thống đang chịu ảnh hưởng ra sao; RED giúp phân tích request path; USE giúp xác định tài nguyên bão hòa; SLI/SLO và error budget cung cấp tiêu chí để quyết định.

Telemetry cần gắn với release, version, environment và cohort để phân biệt tác động của phiên bản mới với baseline hoặc sự cố dependency khác. Dashboard phải thể hiện độ mới và số mẫu; alert phải gắn với hành động; trace và log hỗ trợ tìm nguyên nhân. Dữ liệu thiếu cần được xem là chưa đủ bằng chứng, không phải trạng thái khỏe.

Khi nhóm đo đúng ngữ nghĩa, so sánh theo cohort, theo dõi đủ observation window và áp dụng stop conditions đã thống nhất, progressive rollout có thể tăng traffic dựa trên bằng chứng. Những kết quả này tiếp tục được lưu vào release record và handoff để hỗ trợ vận hành, điều tra incident và cải thiện các lần triển khai sau.
