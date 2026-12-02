# Phân tích hàng đợi tăng, công việc tồn đọng và độ trễ xử lý

Trong một đợt mở bán, API checkout trả **202 Accepted chỉ sau 80 ms**. Dashboard HTTP latency xanh, tỷ lệ 5xx thấp. Tuy nhiên, khách hàng phải chờ **12 phút** mới nhận được xác nhận đơn hàng; một số giao dịch bị xử lý lại nhiều lần, và hàng nghìn công việc đang nằm trong hàng đợi. Nếu chỉ xem request latency hoặc số lượng message trong queue, đội vận hành có thể đánh giá sai mức ảnh hưởng, chọn cách tăng workers không phù hợp hoặc tuyên bố phục hồi khi dữ liệu còn sai.

**Hàng đợi (queue)** giúp tách nơi tạo công việc khỏi nơi xử lý, hấp thụ những đợt tải ngắn và hỗ trợ xử lý bất đồng bộ. Nhưng queue **không tạo thêm công suất**: khi tốc độ nhận công việc vượt tốc độ xử lý hữu ích, nợ công việc tích tụ và độ trễ đầu-cuối tăng. Ngược lại, số message trong queue giảm nhanh chưa chắc là tin tốt nếu message đã bị **drop, timeout, đưa vào dead-letter queue (DLQ), chuyển sang trạng thái in-flight rồi mắc kẹt hoặc bị xác nhận trước khi giao dịch thực sự hoàn tất**.

Bài học thuộc chương **Sự cố hiệu năng** trong module **DEVOPS_INCIDENT_MANAGEMENT**. Nội dung hướng tới điều hành sự cố dịch vụ: phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp và chuyển bằng chứng thành postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Sau bài học, bạn có thể:**

1. Phân biệt **queue depth, backlog, consumer lag, in-flight, retry, DLQ** và các loại độ trễ chờ/xử lý/đầu-cuối.
2. Tính tốc độ tích lũy backlog và **ước lượng thời gian xả tồn** với giả định và giới hạn rõ ràng.
3. Phát hiện nút cổ chai do **arrival burst, consumers chậm, downstream quota, partition skew, poison messages, retry storm hoặc ack sai**.
4. Đánh tác động người dùng bằng **logical operations hoàn tất đúng hạn** thay vì chỉ dựa vào HTTP 202 hoặc số message đã dequeue.
5. Chọn biện pháp **backpressure, admission control, ưu tiên hàng đợi, mở rộng consumer, giảm retry và redrive** theo điều kiện an toàn dữ liệu.
6. Thiết kế runbook, tiêu chí Monitoring/Resolved, bản ghi quyết định Incident Command và hoạt động game day cho sự cố backlog.

## 1. Một giao dịch bất đồng bộ đi qua những trạng thái nào?

Ví dụ khách hàng yêu cầu tạo đơn:

~~~mermaid
flowchart LR
    U["Người dùng gửi checkout"] --> A["API xác thực và nhận yêu cầu"]
    A -->|"202 Accepted / receipt ID"| Q["Queue hoặc stream"]
    Q --> C["Consumer/worker nhận công việc"]
    C --> D["DB / payment / external dependency"]
    D --> R["Kết quả nghiệp vụ được ghi đúng"]
    R --> N["Thông báo kết quả cho người dùng"]
    C -->|"Lỗi tạm thời"| T["Retry / delay / backoff"]
    T --> Q
    C -->|"Lỗi không xử lý được"| X["DLQ / trạng thái cần can thiệp"]
    Q -->|"Quá hạn hoặc drop theo policy"| F["Công việc không hoàn tất"]
~~~

Ở mỗi ranh giới, nghĩa của từ **“đã xong”** khác nhau:

| Mốc | Điều đã xảy ra | Chưa được phép kết luận |
|---|---|---|
| **API trả 202** | Yêu cầu được chấp nhận theo hợp đồng API. | Không có nghĩa đơn hàng đã được thanh toán/xác nhận. |
| **Enqueued** | Một message hoặc work item đã được ghi vào cơ chế hàng đợi. | Không bảo đảm consumer đã nhận hoặc kết quả nghiệp vụ đúng. |
| **Dequeued/delivered** | Consumer đã nhận quyền xử lý message. | Không bảo đảm xử lý thành công hoặc đã bền vững. |
| **Handler returned success** | Một bước thực thi báo thành công. | Có thể còn transaction commit, publish kết quả hoặc thông báo. |
| **Ack/commit offset** | Hệ thống đánh dấu tiến độ theo cơ chế delivery. | Không bảo đảm business effect đúng nếu logic ack sớm hoặc thiếu transaction. |
| **Business completed** | Kết quả nghiệp vụ có thể xác minh, đúng dữ liệu, không trùng. | Chưa chắc người dùng đã nhận thông báo hay đạt deadline. |
| **User-facing completed** | Người dùng nhận được trạng thái cuối cùng đúng hạn theo hợp đồng. | Có thể còn cleanup hoặc báo cáo hậu kiểm, nhưng tác động cần được đánh giá rõ. |

**Không có một tên trạng thái queue áp dụng cho mọi sản phẩm.** Một stream lưu log, một broker work queue và một hệ thống job scheduler định nghĩa “pending”, “delivered”, “acked” hoặc “committed” khác nhau. Khi áp dụng bài này, phải xem tài liệu và instrumentation của nền tảng thực tế.

## 2. Từ vựng vận hành: cái gì thực sự đang tồn?

| Thuật ngữ | Định nghĩa thực dụng | Điều cần hỏi khi triage |
|---|---|---|
| **Arrival/enqueue rate** | Số công việc mới được chấp nhận và ghi vào queue trên đơn vị thời gian. | Có đếm retry như việc mới? Có bị từ chối trước enqueue? |
| **Pending/ready/visible** | Công việc chưa được consumer nhận để xử lý theo trạng thái của broker. | Metric có bao gồm delayed messages không? |
| **In-flight/unacked/in-progress** | Công việc đang được giao/đang xử lý, chưa có xác nhận cuối. | Có bao nhiêu job mắc kẹt, đã hết visibility/lease chưa? |
| **Queue depth** | Số message trong một trạng thái hoặc một tổng trạng thái do công cụ định nghĩa. | Depth gồm ready, in-flight, delayed hay chỉ một phần? |
| **Backlog** | Khối lượng công việc đã nhận nhưng **chưa hoàn tất theo kết quả mục tiêu**. | Có bao gồm retry, DLQ, job ẩn, downstream pending? |
| **Consumer/partition lag** | Chênh lệch tiến độ nguồn và tiến độ consumer theo broker/stream. | Offset lag có tương đương số logical jobs còn phải hoàn thành không? |
| **Oldest message age** | Thời gian kể từ mốc của công việc già nhất trong phạm vi được đo. | Có bỏ qua delayed, in-flight, DLQ hoặc poison message? |
| **Queue wait time** | Thời gian từ enqueue tới lúc bắt đầu xử lý. | Có tính các lần retry, scheduled delay hoặc broker redelivery không? |
| **Processing/service time** | Thời gian từ bắt đầu xử lý đến khi một attempt hoặc logical work hoàn tất. | Có bao gồm chờ DB/vendor và commit không? |
| **End-to-end completion time** | Từ thao tác/nhu cầu ban đầu đến kết quả nghiệp vụ cuối. | HTTP 202 chỉ là một mốc giữa; có tính retry và thông báo không? |
| **Retry/requeue count** | Số lần thử lại/giao lại một công việc. | Có khuếch đại tải hoặc tạo tác dụng phụ trùng lặp? |
| **Dead-letter queue (DLQ)** | Nơi tập trung message không thể xử lý bình thường theo policy. | Ai sở hữu, nguyên nhân gì, khi nào và bằng cách nào redrive? |
| **Drop/expiry/cancelled** | Công việc không đi đến thành công do hủy, hết hạn hoặc mất khỏi luồng bình thường. | Có outcome rõ, đối soát được và được báo cho người dùng không? |

**Queue depth thấp không đồng nghĩa backlog nghiệp vụ thấp.** Ví dụ broker báo còn 10 message “ready”, nhưng 20.000 request đã được giao sang consumer và đang chờ downstream, 2.000 message ở DLQ. Phần công việc chưa đạt kết quả vẫn lớn.

Ngược lại, **queue depth cao không luôn là sự cố**: batch ETL được phép xử lý trong cửa sổ 6 giờ có thể có hàng triệu message đang chờ, miễn **oldest age, deadline, throughput và dữ liệu** phù hợp với cam kết. Cần so với **SLO của loại công việc**, không so một ngưỡng độ sâu duy nhất cho mọi queue.

## 3. Ba loại độ trễ dễ bị trộn lẫn

Giả sử một logical order có các mốc:

~~~text
09:00:00.000  Người dùng bấm thanh toán
09:00:00.080  API trả 202 Accepted
09:00:00.100  Công việc được enqueue
09:03:20.100  Consumer bắt đầu xử lý
09:03:21.300  Xử lý/ghi kết quả nghiệp vụ hoàn tất
09:03:21.500  Người dùng nhận trạng thái đã xác nhận
~~~

Khi đó:

\[
W_{\text{queue}}=t_{\text{start-processing}}-t_{\text{enqueued}}
\]

\[
W_{\text{processing}}=t_{\text{business-completed}}-t_{\text{start-processing}}
\]

\[
W_{\text{end-to-end}}=t_{\text{user-result}}-t_{\text{user-request}}
\]

Từ dữ liệu trên:

- **API response latency:** 80 ms.
- **Queue waiting time:** **200 giây** = 3 phút 20 giây.
- **Processing time:** **1,2 giây**.
- **End-to-end user time:** **201,5 giây** = 3 phút 21,5 giây.

**Một API nhanh 80 ms vẫn có thể là trải nghiệm chậm hơn 3 phút.** Tình trạng này không nhất thiết tạo HTTP 5xx; nếu SLO nghiệp vụ yêu cầu hoàn tất trong 10 giây, đây là suy giảm rõ rệt.

### Khi có nhiều lần xử lý lại

Một công việc có thể được enqueue lần đầu, xử lý thất bại, đợi retry rồi thành công. Cần tách:

- **First enqueue time** của logical operation.
- **Attempt enqueue/attempt start time** cho từng lần thử.
- **Time spent waiting**, **backoff/delay**, **service time mỗi attempt**.
- **Final business completion** hoặc final failure/expiry.

Không dùng timestamp của **lần retry cuối** thay cho thời điểm người dùng bắt đầu chờ; làm vậy sẽ **cắt mất phần độ trễ đã trải qua**.

### Cẩn trọng với đồng hồ

Nếu enqueue timestamp lấy từ client và start timestamp lấy từ server có đồng hồ lệch, phép trừ có thể âm hoặc sai. Ưu tiên mốc do hệ thống có cơ chế đồng bộ đáng tin cậy, kiểm tra clock skew và time source. Ghi ngày, múi giờ và độ chính xác; với latency rất nhỏ, nên dùng **monotonic timer trong cùng tiến trình** khi có thể.

## 4. Bảo toàn dòng công việc và công thức tăng backlog

Để phân tích một queue, trước tiên định nghĩa **cùng một đơn vị công việc** và **cùng ranh giới đếm**. Trong khoảng \([t_0,t_1]\):

\[
B(t_1)=B(t_0)+A-D
\]

Trong đó:

- \(B(t)\): số công việc còn trong **tập trạng thái đang xét** tại thời điểm \(t\).
- \(A\): số công việc **đi vào** tập đó trong khoảng đo.
- \(D\): số công việc **rời khỏi** tập đó trong khoảng đo, bất kể rời theo cách gì.

Với queue thực tế, \(D\) có thể là **đã giao vào in-flight**, không phải đã hoàn tất thành công. Nếu muốn tính **business backlog**, phải mở rộng ranh giới để bao gồm trạng thái pending, in-flight, scheduled retry và công việc chưa đối soát, đồng thời ghi rõ cách tính **drop, expiry, fail-final và DLQ**. Một message redelivery có thể làm bộ đếm attempt tăng nhưng **không tạo thêm nhu cầu nghiệp vụ mới**.

### 4.1. Ước lượng tốc độ tăng tồn

Giả sử một queue công việc mới:

- **Accepted arrival rate:** 900 jobs/s.
- **Successful departures** trong cùng phạm vi không có requeue/drop: 600 jobs/s.
- Mức backlog ban đầu: 0.

Nếu cả hai tốc độ giữ nguyên trong **10 phút**, chênh ròng:

\[
g=900-600=300\;\text{jobs/s}
\]

\[
\Delta B=300\times 600=180\,000\;\text{jobs}
\]

**180.000** là backlog tăng theo giả định. Trong thực tế, nếu có jobs bị từ chối trước enqueue, chuyển DLQ, retry hoặc nhiều tầng queue, phải điều chỉnh sổ đếm theo ranh giới; không thể suy ra đúng chỉ bằng **edge ingress RPS − worker completion RPS**.

### 4.2. Ước lượng thời gian xả backlog

Giả sử backlog hiện tại \(B_0\) công việc, tốc độ hoàn tất khả dụng \(\mu\), tốc độ **công việc mới cùng loại được chấp nhận** là \(\lambda\), hai tốc độ ổn định và \(\mu>\lambda\). Nếu không có các nhánh rời khác:

\[
T_{\text{drain}}\approx\frac{B_0}{\mu-\lambda}
\]

Ví dụ:

~~~text
Backlog hiện có:              36.000 jobs
Tốc độ hoàn tất hữu ích:         700 jobs/s
Công việc mới được nhận:         400 jobs/s
Tốc độ xả ròng:                  300 jobs/s
Ước lượng xả về 0:         36.000/300 = 120 giây
~~~

**Không thể dùng công thức nếu \(\mu\le\lambda\)** để hứa “sẽ xong sau vài phút”. Khi \(\mu=\lambda\), backlog không có xu hướng giảm trong mô hình; khi \(\mu<\lambda\), nó còn tăng.

Và ngay cả khi \(\mu>\lambda\), ước lượng 120 giây **không phải ETA chắc chắn**: công việc có thời gian xử lý không đồng nhất, retries, partition skew, downstream throttling, TTL, DLQ và lưu lượng đến có thể đổi theo từng giây.

### 4.3. Tốc độ nhận khác tốc độ hoàn tất hữu ích

Trong hệ thống có xác nhận sớm, metric **dequeued/acked per second** có thể vượt **business goodput**. Cần đo các tốc độ tách biệt:

\[
\text{Goodput}=\frac{\text{số logical jobs hoàn tất đúng nghiệp vụ}}{\Delta t}
\]

\[
\text{Final-failure rate}=\frac{\text{số logical jobs thất bại vĩnh viễn}}{\Delta t}
\]

Không gộp “đã cố xử lý 10 lần” thành “10 đơn hàng đã hoàn tất”. Khi dùng dấu hiệu queue để điều hành sự cố, ưu tiên **logical business outcome**, không chỉ throughput của broker.

## 5. Little's Law: hiểu mối quan hệ giữa tồn, throughput và thời gian

Với **hệ thống ổn định** và ranh giới đo nhất quán, Little's Law:

\[
L=\lambda W
\]

- \(L\): số công việc trung bình đang nằm trong hệ thống.
- \(\lambda\): throughput trung bình của dòng công việc khi trạng thái ổn định.
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Ví dụ hệ thống ổn định hoàn tất **100 jobs/s**, mỗi job ở trong toàn hệ thống trung bình **2 giây**, thì \(L\approx200\) jobs. Nếu cùng throughput thật sự còn **100 jobs/s** nhưng thời gian ở trong hệ thống tăng thành **12 giây**, lượng công việc đồng thời trung bình có thể lên gần **1.200**.

**Không thay \(\lambda\) bằng offered load tùy tiện** khi phần lớn request bị từ chối hoặc bị requeue. **Không áp công thức trạng thái ổn định vào một incident đang tích backlog 300 jobs/s**, vì điều kiện cân bằng không còn thỏa.

Một công thức lý tưởng hóa khác giúp hình dung **capacity**:

\[
\rho=\frac{\lambda}{c\mu_{\text{worker}}}
\]

Ở đây \(c\) là số workers đồng thời, \(\mu_{\text{worker}}\) là tốc độ phục vụ bình quân của một worker khi công việc thực sự sử dụng worker. Nếu \(c=20\), mỗi worker xử lý lý tưởng **10 jobs/s**, công suất mô hình \(c\mu_{\text{worker}}=200\) jobs/s. Với nhu cầu 190 jobs/s, \(\rho=0{,}95\): hệ thống còn rất ít headroom trước biến động.

Đây chỉ là **mô hình sơ bộ**, không tính phân phối service time, khóa, mạng, quotas, partition constraints, retry, scheduling hoặc batching. Không suy “95% utilization = p95 latency cụ thể” khi không biết queueing model và workload.

## 6. Đọc hình dạng biểu đồ: backlog tăng, đứng yên hoặc giảm

| Mẫu đồng thời | Cách diễn giải có thể | Kiểm tra tiếp |
|---|---|---|
| **Depth tăng, oldest age tăng, completion giữ trần** | Arrival vượt capacity, queue đang tích nợ. | Logical arrivals, consumer utilization, downstream bottleneck, deadline. |
| **Depth tăng, completion giảm, errors/timeout tăng** | Consumer/dependency suy giảm năng lực. | Pool wait, query duration, retry storm, crash/rebalance. |
| **Depth cao ổn định, oldest age thấp, deadline vẫn đạt** | Buffer/backlog được thiết kế, chưa chắc incident. | SLO loại job, workload theo giờ, oldest age theo nhóm. |
| **Depth giảm, completion thành công tăng, age giảm** | Có dấu hiệu xả tồn đúng cách. | Goodput, DLQ/drop/retries, E2E và sample coverage. |
| **Depth giảm, DLQ/drop tăng, goodput không đổi** | Công việc có thể bị chuyển nhánh hoặc mất, không phải phục hồi. | DLQ reason, error outcome, reconciliation. |
| **Depth thấp, oldest age rất cao** | Một vài job kẹt/poison, phân vùng nóng hoặc queue chưa xử lý công việc già. | Partition/consumer, message ID, attempt history. |
| **Depth cao nhưng oldest age bằng 0/trống** | Có thể metric chỉ đo visible, thiếu delayed/in-flight hoặc instrumentation lỗi. | Coverage, queue semantics, per-state counts. |
| **CPU worker thấp, depth tăng** | Chờ I/O/pool/vendor, không được scheduling, idle do partition skew. | Worker states, DB pool, consumer assignment, locks. |
| **Consumer count tăng, completion không tăng** | Nút cổ chai ở DB/vendor, partition limit, lock hoặc cold start. | Per-worker and per-partition throughput, downstream headroom. |
| **Lag tổng giảm, nhóm khách vẫn chậm** | Jobs cũ/khó có thể vẫn tồn; aggregate che cohort. | Oldest age, p95 E2E theo loại việc, poison/DLQ. |

Điểm quan trọng: **slope (xu hướng thay đổi) nhiều khi hữu ích hơn một giá trị depth tức thời**. Một queue có 100.000 jobs và đang giảm 1.000/s có thể có rủi ro thấp hơn queue có 5.000 jobs nhưng đang tăng 2.000/s, tùy deadline và mức nghiêm trọng.

### Đánh giá dự báo vi phạm deadline

Nếu oldest age đã **45 giây**, deadline end-to-end là **60 giây**, chỉ còn 15 giây dư địa theo phép đo tương ứng. Tuy nhiên, không thể cộng giản đơn queue age với một p95 processing time từ một tập mẫu khác để tạo ra p95 end-to-end chuẩn xác. Để đánh giá rủi ro, dùng **job deadline_remaining**, phân phối thời gian xử lý và số lượng jobs có nguy cơ trễ; nếu cần, chạy synthetic có kiểm soát.

## 7. Queue depth và lag khác nhau giữa broker, stream và job system

Không có một metric “backlog” chuẩn dùng chung cho Kafka, RabbitMQ, SQS hay một job queue nội bộ.

| Nền tảng/kiểu hệ thống | Metric/khái niệm minh họa | Những điều không nên đồng nhất |
|---|---|---|
| **Work queue kiểu RabbitMQ** | Messages ready, unacknowledged, total; per-queue consumer rate. | Ready giảm có thể vì messages chuyển sang unacked; chưa chắc business completed. |
| **Work queue kiểu Amazon SQS** | Approximate number visible/not visible/delayed, approximate age of oldest message. | Giá trị được báo là **ước lượng**, có độ trễ; metric tuổi không bao gồm mọi trạng thái như nhau và có semantics phụ thuộc cơ chế redrive. |
| **Kafka consumer group** | Consumer lag thường là chênh lệch log end offset và offset đã commit/được theo dõi của consumer. | Lag tính bằng **offset records**, không tự là số logical jobs chưa hoàn tất; commit sớm/trễ và message filtering gây khác biệt. |
| **Job scheduler/batch** | Pending jobs, running jobs, retry jobs, execution duration, deadline misses. | “Running” có thể đang chờ resource hoặc dependency, không phải đang thực hiện hữu ích. |
| **Stream processing phân vùng** | Per-partition input rate, processing rate, consumer lag, watermark/event-time lag. | Tổng lag nhỏ có thể che một partition bị chậm; event-time lag khác queue wait. |
| **Queue tự thiết kế trong DB** | Rows pending/leased/failed, lease expiry, transaction wait và queue scan cost. | Đếm rows có thể không phản ánh locks, retries và thời gian trả kết quả nghiệp vụ. |

### 7.1. Kafka: offset lag không phải thời gian chờ

Nếu một partition có log end offset 120.000 và group đã commit tới offset 110.000 theo cùng quy ước, lag số bản ghi khoảng **10.000**. Nhưng:

- Có thể có bản ghi đã xử lý mà **chưa commit**, hoặc ngược lại **commit trước khi side effect thực sự bền vững**.
- Một record có thể không tương ứng một logical operation duy nhất.
- Một partition nóng có thể kéo dài độ trễ dù tổng group lag của nhiều partition không nổi bật.
- Số offset lag không tự cho biết **oldest event age**: record event time có thể rất cũ, hoặc producer vừa ghi một burst mới.

Cần đo **per-partition lag, processing time, commit behavior và business completion**. Không mặc định tăng số consumers vượt số partitions sẽ làm throughput tăng cho cùng group.

### 7.2. SQS/work queue: visible, in-flight và DLQ

Message đã được consumer nhận có thể trở thành **in-flight/invisible** trong một khoảng **visibility timeout**. Khi consumer không hoàn tất hoặc không xác nhận đúng, message có thể xuất hiện lại và được xử lý lại. Điều này tạo nguy cơ **duplicate processing**. Muốn hiểu backlog, phải xem visible, in-flight, delayed, DLQ, age và kết quả cuối.

Các số “Approximate...” và “Age...” có **ngữ nghĩa/độ trễ riêng của dịch vụ**; không dùng độ chính xác giả kiểu “còn đúng 1.043 message” khi metric chỉ là ước lượng. Cần biết quy tắc xử lý poison messages và tuổi message trong hệ thống đang triển khai.

### 7.3. Queue theo ưu tiên và phân vùng

Một queue tổng có 100 workers nhưng **một key/partition chỉ cho phép một consumer thực thi tuần tự**. Khi một tenant tạo nhiều việc vào partition đó, 99 workers khác có thể rảnh; scale thêm workers không chữa được hotspot.

Nếu có priority queues, metrics toàn cục có thể cho độ trễ thấp của việc ưu tiên cao nhưng công việc ưu tiên thấp **bị starvation** nhiều giờ. Mỗi nhóm có deadline riêng; đừng lấy bình quân E2E để chứng minh cả hai đã khỏe.

## 8. Phân tích thời gian: đừng chỉ đo request đã hoàn tất

### 8.1. Những mẫu dễ gây thiên lệch

- **Completion-only histogram:** jobs chậm nhất vẫn đang chờ, nên p95 processing/completion nhìn rất tốt.
- **Retry reset age:** tuổi được tính từ lần enqueue lại cuối cùng, làm công việc đã chờ 20 phút trông như mới 10 giây.
- **Ack before commit:** broker cho thấy đã hoàn tất, nhưng database transaction hoặc outbox còn pending.
- **No traffic:** không có job hoàn tất, p95 trống; hệ thống có thể đang không nhận được input do upstream outage.
- **Dead-letter diversion:** phần “khó” biến khỏi queue chính, làm average/p95 tốt hơn nhưng khách hàng vẫn thất bại.
- **Head-of-line blocking:** một job lớn hoặc poison block những job sau trên cùng partition/ordering key.
- **Clock skew:** tuổi âm hoặc latency sai do timestamp giữa hệ thống lệch.

### 8.2. Dùng metric theo logical operation và deadline

Một **good job** có thể được định nghĩa:

> “Một logical order được ghi trạng thái cuối cùng đúng, không ghi trùng, hoàn thành trong vòng 30 giây kể từ lúc API chấp nhận.”

Khi đó:

\[
\text{On-time completion ratio}=
\frac{N_{\text{unique orders completed correctly before deadline}}}
{N_{\text{eligible unique orders accepted}}}
\]

**Mẫu số và cửa sổ phải nhất quán về cohort.** Nếu đếm các job hoàn tất trong 5 phút chia cho số job mới nhận trong cùng 5 phút, kết quả có thể vượt 100% khi đang xả backlog hoặc giảm bất thường khi job có độ trễ lớn. Để đánh tỷ lệ đúng hạn của một cohort, cần xét các logical operations **được nhận trong cohort/cửa sổ vào** và theo dõi outcome đến deadline; dashboard thời gian thực có thể dùng rolling estimates riêng với nhãn **pending/unresolved**.

Các chỉ số bổ trợ: **age p95 của pending**, oldest age, **age at completion**, **number already past deadline**, **completed-on-time counts**, fail-final, in-flight, DLQ và số lượng cần đối soát.

### 8.3. Đo qua nhiều bước và nhiều queue

Một đơn có thể đi qua:

~~~text
Accepted → payment-queue → payment-worker → order-queue
         → order-worker → notification-queue → thông báo người dùng
~~~

Nếu chỉ nhìn notification-queue, bạn có thể bỏ qua 15 phút chờ ở payment-queue. Cần **correlation ID/logical operation ID** được bảo vệ, ghi mốc từng bước và kết quả cuối; không đưa raw ID nhạy cảm lên metric labels.

## 9. Bộ metric quan sát nên có

| Nhóm | Metric gợi ý | Câu hỏi trả lời |
|---|---|---|
| **Nhu cầu/arrival** | Logical new jobs/s, HTTP attempts/s, accepted, rejected. | Tăng nhu cầu thật hay retry? Công việc bị chặn trước queue? |
| **Trạng thái queue** | Ready/visible, delayed, in-flight, unacked, pending, per-priority/per-partition. | Công việc đang ở đâu? |
| **Độ tuổi** | Oldest age, pending-age histogram, jobs past deadline. | Bao nhiêu khách hàng đã chờ quá lâu? |
| **Xử lý** | Started, attempted, completed success, final failure, handler p50/p95/p99, consumer lag. | Tốc độ tạo kết quả hữu ích hay chỉ thử đi thử lại? |
| **Retry/DLQ** | Retry attempts, requeues, DLQ size/age, expiry, drops. | Có nợ công việc bị đẩy ra ngoài queue chính không? |
| **Workers** | Active/ready, concurrency limit, task wait, CPU throttling, memory/GC, crash/restarts. | Worker bị giới hạn ở compute hay bị kẹt? |
| **Downstream** | DB pool pending, query/lock wait, vendor quota/429, request timeouts. | Tác vụ bị giữ lâu ở dependency nào? |
| **Business outcome** | Orders confirmed on time, orders pending, payment reconciliation, unique outcome IDs. | Người dùng có thật sự nhận đúng kết quả? |
| **Độ phủ** | Metric collection health, consumer heartbeat, per-partition coverage. | Biểu đồ trống do khỏe hay telemetry mất? |

### 9.1. Event mẫu để truy được toàn bộ vòng đời

~~~yaml
logical_job_id: 'order-reference-protected'
job_type: confirm_order
priority: checkout_critical
region: region-a
attempt: 2
first_accepted_at: '2026-12-01T09:02:00+07:00'
attempt_enqueued_at: '2026-12-01T09:03:10+07:00'
attempt_started_at: '2026-12-01T09:03:25+07:00'
attempt_finished_at: '2026-12-01T09:03:27+07:00'
outcome: retry_scheduled
failure_class: transient_dependency_timeout
final_business_state: pending
deadline_at: '2026-12-01T09:02:30+07:00'
retry_policy_version: v3
trace_reference: 'Trace phân quyền'
~~~

Đây là **mẫu thông tin**, không phải cấu hình của broker. Nó cho thấy logical job **đã trễ deadline** dù attempt thứ hai mất 2 giây; không được dùng thời gian của attempt thứ hai để ghi toàn bộ trải nghiệm chỉ 2 giây. Trong sản phẩm thật phải giữ **hồ sơ có quyền truy cập**, không gắn mã thanh toán, email, token hay thông tin định danh vào metrics có cardinality cao.

## 10. PromQL và SQL minh họa cách nhìn backlog

Các tên metric và schema trong mục này là **giả định**. Chỉ dùng khi ứng dụng đã instrument đúng các counter/gauge với đơn vị, label và semantics tương ứng.

### 10.1. Dòng vào và dòng hoàn tất

~~~promql
# Logical jobs mới được chấp nhận, không tính lại cho mỗi retry:
sum by (queue, job_type) (
  rate(job_accepted_total{service="order-worker"}[5m])
)

# Logical jobs hoàn tất nghiệp vụ thành công:
sum by (queue, job_type) (
  rate(job_business_outcomes_total{
    service="order-worker",outcome="success"
  }[5m])
)

# Final failure, tách khỏi retries trung gian:
sum by (queue, job_type) (
  rate(job_business_outcomes_total{
    service="order-worker",outcome="final_failure"
  }[5m])
)
~~~

**Không lấy accepted của queue A trừ completion của queue B nếu đơn vị hoặc ranh giới công việc khác nhau.** Nếu một công việc đi qua nhiều hàng đợi, các counter từng bước có thể lớn hơn số logical jobs duy nhất.

### 10.2. Depth và tuổi công việc

~~~promql
# Pending jobs, metric gauge đã được ứng dụng định nghĩa:
sum by (queue, region, job_type) (
  job_pending_count{service="order-worker"}
)

# Tuổi công việc già nhất, đơn vị giây:
max by (queue, region, job_type) (
  job_oldest_pending_age_seconds{service="order-worker"}
)

# Job đã vượt deadline, tính theo trạng thái nghiệp vụ:
sum by (queue, region, job_type) (
  job_overdue_count{service="order-worker"}
)
~~~

Nếu metric tuổi trống vì queue không có pending jobs, cần xác minh hệ thống **vẫn nhận và hoàn tất công việc**, không tự gán giá trị đó là bằng chứng tất cả khách hàng đã khỏe. Nếu có consumer lag gauge theo offset, **không dùng rate() trên lag như một counter**; theo dõi xu hướng của gauge và cách broker định nghĩa lag.

### 10.3. p95 thời gian chờ theo loại job

~~~promql
histogram_quantile(
  0.95,
  sum by (le, job_type, region) (
    rate(job_queue_wait_seconds_bucket{
      service="order-worker",outcome="started"
    }[5m])
  )
)
~~~

Truy vấn này chỉ đo **jobs đã bắt đầu xử lý** nếu histogram được cập nhật tại thời điểm start; jobs **vẫn đang chờ** không hiện trong phân bố. Vì vậy nó không thay thế **oldest pending age, overdue count và pending-age histogram**. Với histogram cổ điển, các bucket cần tương thích về **le** và đơn vị giây; không tính p95 toàn hệ thống bằng cách lấy trung bình p95 từng pod.

### 10.4. SQL theo cohort accepted để không nhầm cửa sổ

Ví dụ cú pháp **PostgreSQL** khi có bảng logical_jobs trong kho phân tích:

~~~sql
SELECT
    job_type,
    region,
    COUNT(*) AS accepted_jobs,
    COUNT(*) FILTER (
        WHERE final_status = 'success'
          AND business_completed_at <= deadline_at
    ) AS completed_on_time,
    COUNT(*) FILTER (
        WHERE final_status IN ('pending', 'running', 'retrying')
    ) AS unresolved_jobs,
    COUNT(*) FILTER (
        WHERE final_status = 'final_failure'
    ) AS final_failed_jobs
FROM logical_jobs
WHERE accepted_at >= TIMESTAMPTZ '2026-12-01 09:00:00+07'
  AND accepted_at < TIMESTAMPTZ '2026-12-01 09:05:00+07'
GROUP BY job_type, region;
~~~

Chỉ diễn giải **on-time completion ratio** là số cuối cùng khi cohort đã qua deadline và đủ dữ liệu về các outcome. Khi cohort còn nhiều job pending, phải nêu rõ **chưa thể đánh giá kết quả cuối**. Nếu dùng timestamp timezone khác nhau hoặc delayed ingestion, cần xử lý đúng. Trong môi trường thật có thể cần khử trùng theo logical operation ID và đối chiếu kết quả không mất/mất trùng.

## 11. Triage: tìm nguyên nhân backlog trước khi thêm workers

Một luồng triage thực tế:

1. **Xác nhận ảnh hưởng:** người dùng chờ gì, deadline nào bị lỡ, số logical jobs đang pending/final-failed và phạm vi nào?
2. **Kiểm tra telemetry:** queue metric đúng queue/group/partition không; lag là gauge hay counter, sample có bị thiếu?
3. **Tách arrival và completion:** logical accepted, retry attempts, consumer started, successful final outcomes.
4. **Đọc tuổi cùng depth:** oldest age, overdue jobs và xu hướng, không chỉ số message.
5. **Khoanh vùng theo loại job/tenant/partition/priority:** có một key/hot partition hoặc job type bị chặn không?
6. **Đi theo một job bị chậm:** enqueue → assigned → processing → dependency → commit → final outcome.
7. **Kiểm tra worker và downstream:** ready workers, CPU/GC, DB pool/locks, vendor 429, thread starvation, crash/rebalance.
8. **Kiểm tra retry, DLQ, expiry và ack:** queue giảm do xử lý đúng hay mất/chuyển công việc?
9. **Đánh severity và declare** khi tác động hoặc rủi ro đạt ngưỡng; không chờ RCA mới phối hợp ứng phó.
10. **Lựa chọn mitigation có guard**, kiểm chứng trên cả queue metrics và logical business outcomes.

### 11.1. Cây quyết định nhanh

~~~mermaid
flowchart TD
    A["Backlog hoặc oldest age tăng"] --> B{"Logical arrivals có tăng?"}
    B -->|"Có"| C{"Attempt rate tăng mạnh hơn logical demand?"}
    C -->|"Có"| R["Điều tra retry amplification / timeout"]
    C -->|"Không"| S["Điều tra surge, admission, ưu tiên và capacity"]
    B -->|"Không"| D{"Completion throughput có giảm?"}
    D -->|"Có"| E{"Workers ready và active đúng mức?"}
    E -->|"Không"| W["Crash/rebalance/scheduling/concurrency limits"]
    E -->|"Có"| F["Downstream slow, locks, pool, quota, poison job?"]
    D -->|"Không"| P["Kiểm tra partition skew, age, priority và semantics metric"]
    R --> G["Đo goodput, retries, DLQ và tác động người dùng"]
    S --> G
    W --> G
    F --> G
    P --> G
    G --> H["Chọn mitigation có rollback + recovery guard"]
~~~

Đây là **thứ tự tìm kiếm bằng chứng**, không phải sơ đồ xác định root cause tự động. Ví dụ nhu cầu tăng cùng lúc consumer suy giảm, hoặc retry làm độ tuổi tăng dù có thêm workers.

### 11.2. Ma trận giả thuyết – bằng chứng

| Dấu hiệu | Giả thuyết | Bằng chứng cần thêm |
|---|---|---|
| Arrivals tăng, completions gần như giữ mức tối đa. | Nhu cầu vượt công suất. | Burst theo logical operation, concurrency, quotas, backlog slope. |
| Accepted ổn, completions giảm, DB waits tăng. | Consumer giữ transaction/connection quá lâu. | Trace handler, pool acquire, DB lock/query time. |
| Attempts tăng, unique jobs ổn, DLQ tăng. | Retry storm, lỗi dependency hoặc poison jobs. | Attempts/job, error classes, backoff và lease/visibility. |
| Chỉ một partition lag rất cao, consumers khác rảnh. | Hot partition, ordering key hoặc consumer affinity. | Per-partition lag/throughput, key distribution, assignment. |
| Queue ready thấp, in-flight cao, oldest tuổi cao. | Công việc đã giao nhưng bị kẹt ở consumers hoặc lease dài. | Consumer heartbeats, in-flight duration, visibility timeout, downstream. |
| Tasks luôn được consume nhưng final success thấp. | Ack sớm, lỗi business commit, DLQ/drop hoặc đo sai. | Job outcome ledger, transaction/outbox, reconciliation. |
| Completions trồi sụt sau mỗi vài phút. | Consumer crash/rebalance, GC, autoscaling flapping. | Restart, rebalance events, GC pause, scaling timeline. |
| Queue age tăng nhưng một loại job thành công đúng hạn. | Job type khác bị starvation; priority inversion. | Age/overdue theo priority/tenant/job type. |
| DLQ về 0 sau khi redrive, lỗi tái phát. | Replay chưa sửa cơ chế hoặc tạo duplicate. | Poison reason, idempotency, business checksum, retry backoff. |

## 12. Những nguyên nhân đặc thù của queue và consumer

### 12.1. Consumer chậm vì dependency

Một consumer lấy job rất nhanh nhưng gọi DB mất 3 giây thay vì 100 ms. **Processing time tăng**, connection bị giữ lâu, workers active=max, queue tăng. Tăng số consumers có thể làm database nặng hơn. Cần kiểm tra downstream headroom và giảm tác động trước.

### 12.2. Partition skew hoặc ordering constraint

Một partition chứa phần lớn jobs trong khi các partition khác gần như rỗng. Thêm consumers vượt số partitions **không tăng parallelism** cho partition nóng. Đổi partitioning key hoặc phá ordering có thể gây sai thứ tự nghiệp vụ; đây là thay đổi rủi ro cao, thường cần thiết kế/kiểm thử ngoài thời gian khẩn cấp.

### 12.3. Poison message, redelivery và DLQ

Một job có dữ liệu không hợp lệ hoặc thao tác không thể hoàn tất có thể thất bại lặp lại, chặn công việc sau hoặc tạo retry storm. Nếu broker hỗ trợ **max delivery attempts và DLQ**, cần ghi rõ **reason, owner, mức độ tác động và quy trình sửa/redrive**.

Không “xóa message lỗi cho sạch queue” nếu đó là giao dịch thanh toán hoặc đơn hàng cần đối soát. Nếu chuyển DLQ là biện pháp cô lập để các job khác tiến lên, **nghiệp vụ của message đó vẫn chưa hoàn tất**.

### 12.4. Visibility timeout/lease và xử lý trùng

Nếu một worker cần 90 giây để xử lý nhưng visibility timeout chỉ 30 giây, message có thể được giao lại khi worker đầu vẫn đang chạy. Hai consumer có thể cùng thực hiện tác dụng phụ. Tăng visibility timeout vô hạn cũng có rủi ro: khi worker chết, công việc bị giữ quá lâu không được giao lại. Cần **lease renewal hợp lệ, timeout theo workload, heartbeat và idempotency**.

### 12.5. Ack/commit không đúng ranh giới nghiệp vụ

Nếu consumer ack sau khi đọc message nhưng **trước khi commit DB**, một crash ở giữa có thể làm mất công việc. Nếu commit nghiệp vụ xong nhưng ack không thành công, message có thể giao lại và tạo trùng nếu không có idempotency. Không mặc định broker cung cấp **exactly-once end-to-end** cho mọi side effect tới DB/payment/vendor.

Mẫu thiết kế có thể bao gồm **idempotency key, transactional outbox/inbox, deduplication, commit semantics được xác minh và reconciliation**, tùy nền tảng.

### 12.6. Priority inversion và tuổi công việc

Trong sự cố, job ưu tiên cao có thể chiếm hết workers và job ưu tiên thấp già đi. Điều này có thể được chấp nhận tạm thời nếu được **đánh giá tác động, có deadline và kế hoạch drain**. Nhưng nếu job ưu tiên thấp là đối soát tài chính đến hạn, bỏ qua nó có thể tạo rủi ro lớn. “Ưu tiên thấp” không đồng nghĩa “không quan trọng”.

### 12.7. Không đủ consumer thực sự sẵn sàng

Deployment báo 20 replicas nhưng chỉ 8 workers đang giữ assignment; phần còn lại crash loop, chờ cold start hoặc không được phân partition. Cần theo dõi **ready consumers thực**, heartbeats, assignment, throughput per consumer và thời gian rebalance, không chỉ pod count.

## 13. Chiến lược giảm thiểu backlog theo đúng nút cổ chai

| Hướng can thiệp | Khi hữu ích | Rủi ro cần kiểm tra | Bằng chứng hiệu quả |
|---|---|---|---|
| **Tăng consumers/parallelism** | Worker là nút cổ chai và partitions/dependencies còn headroom. | Quota DB/vendor, memory, ordering, rebalances. | Goodput tăng, wait/age giảm, downstream không xấu đi. |
| **Giới hạn ingress/admission** | Công việc mới vượt công suất và dịch vụ hỗ trợ từ chối/hoãn an toàn. | 429/503, khách hàng bị từ chối, fairness, mất nhu cầu. | Core transactions đúng hạn hơn, rejected demand được đo rõ. |
| **Backpressure/flow control** | Producer có thể giảm tốc khi consumer bị nghẽn. | Producer có thể treo, tạo hàng chờ phía upstream. | Độ trễ tổng, retry và độ sâu các tầng đều được quản lý. |
| **Giảm retry + jitter/budget** | Attempts tăng vượt logical demand. | Cần đủ cơ hội retry với lỗi tạm thời và deadline. | Attempts/job giảm, logical success tăng, không giao dịch trùng. |
| **Tạm dừng batch không thiết yếu** | Batch cạnh tranh CPU/IO/DB với công việc trọng yếu. | Deadline batch và backlog mới tích tụ. | Goodput ưu tiên tăng, tồn batch có owner/drain plan. |
| **Ưu tiên công việc gần deadline** | Nhiều job có giá trị thời gian khác nhau và policy cho phép. | Starvation loại khác, vi phạm ordering. | Số deadline misses giảm, nhóm khác không bị bỏ mặc. |
| **Rollback query/config làm consumer chậm** | Trace và change timeline ủng hộ regression. | Transaction compatibility, retry/in-flight, rollback data. | Processing time giảm và business completion tăng. |
| **Chỉnh batch/prefetch/concurrency** | Overhead hoặc fetch behavior không phù hợp workload. | Batches quá lớn làm lock hoặc trì hoãn ack; duplicate khi crash. | Tail E2E, fair scheduling, retries và DB load cải thiện. |
| **Cô lập poison messages sang DLQ** | Một số message chặn tiến độ của các job hợp lệ khác. | Tác động của message lỗi vẫn còn; cần owner/redrive. | Queue khác tiến lên và DLQ được kiểm kê, không mất việc. |
| **Chuyển vùng/failover** | Một broker/consumer pool/dependency suy giảm và nơi khác đủ capacity. | Ordering, duplicate, split brain, consistency, quota. | Cả nguồn và đích phục vụ đúng, reconciliation pass. |
| **Xả backlog theo đợt có kiểm soát** | Downstream đã phục hồi nhưng tăng đột ngột có thể lại bão hòa. | Throttle hoặc retry storm thứ hai. | Oldest age và overdue giảm đều, không tạo lỗi thứ cấp. |

### Lưu ý quan trọng về “xóa backlog”

“Drain” chỉ có nghĩa **xử lý hết công việc theo mục tiêu đã thỏa thuận**. Nó **không** có nghĩa xóa message, đẩy tất cả vào DLQ hoặc ack hàng loạt để dashboard sạch. Với thanh toán, hành động như vậy có thể dẫn đến **mất đơn, ghi tiền trùng hoặc vi phạm đối soát**.

Nếu một loại công việc có thể **hủy hợp lệ** (ví dụ gợi ý không còn phù hợp sau TTL), cần có **định nghĩa nghiệp vụ, số lượng đã hủy, người phê duyệt và outcome rõ**, không coi hủy như hoàn tất thành công.

## 14. Mở rộng consumer: tính công suất và kiểm tra downstream

### 14.1. Công suất lý tưởng theo worker

Giả sử mỗi worker hoàn tất trung bình **5 jobs/s** và có 40 workers thực sự độc lập, năng lực lý tưởng khoảng:

\[
C_{\text{ideal}}=40\times 5=200\;\text{jobs/s}
\]

Nếu arrivals là 260 jobs/s, backlog tăng khoảng **60 jobs/s** nếu không có drop/retry và mọi job đồng nhất. Thêm 20 workers có thể nâng công suất lý tưởng lên 300/s **chỉ khi**:

- Broker cho phép concurrency/partition assignment đủ.
- DB/vendor có thể phục vụ thêm và không bị pool/lock contention.
- Worker thực sự ready, không chỉ có thêm pod.
- Không vi phạm thứ tự, idempotency, quota, memory hoặc resource limit.

### 14.2. Nút cổ chai chuyển từ worker sang DB

Nếu DB chỉ phục vụ hữu ích tối đa khoảng **220 transaction/s** cho request mix hiện tại, tăng workers tới mức công suất danh nghĩa 300/s không tạo ra **300 thành công/s**. Thay vào đó, DB wait và retry có thể tăng, khiến goodput giảm.

Do đó, before/after scale nên ghi:

- Worker concurrency và completion **thành công** mỗi giây.
- DB pool active/pending/acquire wait, query latency, lock/IO.
- Broker lag và oldest age theo partition.
- Retry/redelivery, timeout và dead-letter.
- **End-to-end business latency** và phân đoạn khách hàng.

### 14.3. Prefetch và batch size

Prefetch lớn có thể làm broker cho rằng nhiều messages đã được consumer nhận, nhưng các message này **chỉ nằm trong bộ nhớ consumer**, chưa thực thi. Điều này gây **in-flight cao, queue ready giảm**, phân phối không công bằng và redelivery lớn khi consumer crash.

Batching có thể giảm overhead, nhưng batch dài tăng **head-of-line latency, memory, lock time và thời gian rollback**. Điều chỉnh phải dựa trên **p95 E2E, độ tuổi pending, data correctness** chứ không chỉ số messages/s.

## 15. Thiết kế ưu tiên và deadline để giảm tác động

Không phải mọi job có cùng hậu quả nếu chậm:

| Loại công việc | Ví dụ deadline | Cách xử lý khi backlog tăng |
|---|---|---|
| **Tác vụ giao dịch thời gian thực** | Thanh toán/giữ chỗ cần hoàn tất trong vài giây hoặc hợp đồng cụ thể. | Ưu tiên hoàn tất đúng, tránh chờ vô hạn, rõ trạng thái retry/idempotency. |
| **Tác vụ xác nhận bất đồng bộ** | Gửi biên nhận hoặc xác nhận đơn theo SLO đã định. | Đo E2E từ accepted đến kết quả, không chỉ handler latency. |
| **Batch/reporting** | Kịp trước kỳ tổng hợp/ngày làm việc. | Có thể trì hoãn có kiểm soát nhưng phải theo dõi tuổi và deadline. |
| **Tác vụ định kỳ/bảo trì** | Cleanup, cache refresh, recompute. | Có thể giảm ưu tiên nếu không làm hỏng tính đúng và tính bảo mật. |
| **Đối soát dữ liệu** | Theo mốc tài chính/tuân thủ. | Không đánh “low priority” chỉ vì chạy nền; có rủi ro cao khi trễ. |

Nên đo **deadline remaining** theo từng job và **number of jobs already overdue**. Một queue có depth lớn vẫn có thể an toàn nếu mọi job còn đủ thời gian; một queue có 50 jobs nhưng tất cả đã quá hạn 30 phút có thể là incident nghiêm trọng.

### Tránh gây starvation

Nếu bật ưu tiên “checkout” tuyệt đối suốt 2 giờ, job đối soát có thể không bao giờ chạy. Thiết kế cần **fairness, capacity reserve hoặc cơ chế aging** khi nghiệp vụ cho phép; nếu buộc tạm dừng job, ghi owner, deadline và cách xử lý khi tải giảm.

## 16. Kiểm soát retry, DLQ và phục hồi dữ liệu

### 16.1. Retry có giới hạn

Các tham số cần xem theo từng loại lỗi:

- **Retryable vs non-retryable**: lỗi timeout/vendor có thể tạm thời; schema invalid thường cần can thiệp dữ liệu.
- **Max attempts và tổng deadline**: không thử mãi sau khi thao tác đã hết giá trị.
- **Backoff + jitter**: tránh mọi consumer retry đồng thời.
- **Visibility/lease renewal**: không để hai consumer xử lý trùng cùng một logical job.
- **Idempotency key** cho các side effects có thể bị gọi lại.
- **Outcome cuối**: success, final failure, cancelled/expired hoặc cần sửa dữ liệu.

### 16.2. DLQ là đầu ra quản lý lỗi, không phải thùng rác

Mỗi DLQ record nên có **job reference, original accepted time, failure class, attempts, payload reference phân quyền, owner và next action**. Phải có cơ chế **phân loại, sửa nguyên nhân, thử redrive với mẫu nhỏ, đo duplicate/side effects, rồi mở rộng**.

Ví dụ không nên:

> “Đẩy 5.000 đơn lỗi sang DLQ để queue chính về 0, rồi đóng incident.”

Nên:

> “Cô lập 5.000 jobs có schema lỗi theo policy để giải phóng queue; giữ chúng trong phạm vi incident, gán data owner, công bố tác động và kế hoạch xử lý/đối soát; chỉ xác nhận phục hồi khi rủi ro còn lại đạt tiêu chí chấp nhận rõ ràng.”

Nếu công việc liên quan thanh toán đã bị charge nhưng trạng thái đơn chưa ghi, phải **đối soát trước khi retry/redrive**, tránh tự động charge lại.

### 16.3. Exactly-once và tác dụng phụ nghiệp vụ

Một hệ thống stream có thể cung cấp bảo đảm xử lý nhất quán **trong một phạm vi cụ thể**, nhưng side effect sang DB, email, payment provider hoặc API khác không mặc nhiên nhận được exactly-once end-to-end. Cần thiết kế **dedup, idempotency, transaction/outbox hoặc reconciliation** phù hợp.

Trong incident, **đừng xóa offset, reset consumer group hoặc replay hàng loạt** khi chưa có kế hoạch phạm vi, dự báo tải, dedup và phê duyệt. Những thao tác đó có thể làm tái xử lý hàng triệu events, thay đổi thứ tự hoặc tạo chi phí/ảnh hưởng mới.

## 17. Chọn ngưỡng cảnh báo: tuổi và deadline quan trọng hơn depth một mình

| Loại cảnh báo | Khi hữu ích | Tránh bẫy |
|---|---|---|
| **Oldest pending age vượt ngưỡng** | Công việc sắp/đã trễ SLO. | Broker có thể bỏ qua in-flight/delayed/poison; phải hiểu metric. |
| **Overdue logical jobs tăng** | Trực tiếp phản ánh công việc vi phạm deadline. | Phải tính đúng accepted cohort và clock. |
| **Arrival > completion kéo dài** | Backlog sẽ tăng nếu ranh giới được xác định. | Attempts/requeues khác logical arrivals. |
| **Lag theo partition** | Phát hiện hot partition/consumer bị kẹt. | Tổng lag che nhóm nhỏ; offset lag khác thời gian. |
| **Consumer readiness/heartbeat mất** | Không có worker thực sự tiến độ. | Nhiều pod Ready nhưng không có partition assignment. |
| **Retry/DLQ/drop tăng** | Lỗi nghiệp vụ hoặc dependency lan rộng. | Queue chính giảm không được tô xanh giả. |
| **Queue age p95 và end-to-end latency** | Nhìn trải nghiệm của nhiều công việc. | Completion-only histogram có survivor bias. |
| **No-data/telemetry gap** | Tránh hiểu thiếu metric thành khỏe. | Số lượng mẫu quá ít làm percentile không ổn định. |

**Không có ngưỡng “10.000 messages = SEV2” chung.** Một queue gửi email marketing có thể chấp nhận tồn lớn trong vài giờ; một queue xác nhận đơn phải hoàn tất trong vài giây có thể nghiêm trọng với 100 messages trễ. Severity phải dựa vào **tác động, thời lượng, rủi ro dữ liệu và khả năng khôi phục**.

### Cảnh báo dự báo vi phạm thời hạn

Nếu backlog đang tăng ròng 300 jobs/s, công suất phục vụ không tăng và oldest age tiến sát deadline, cần thông báo sớm cho on-call **trước khi** tất cả jobs timeout. Với workload có phân bố không đồng đều, hãy dùng nhiều tín hiệu:

1. **Age/deadline remaining** của công việc cũ.
2. **Arrival/completion trend** và saturation.
3. **Number pending/overdue** theo mức ưu tiên.
4. **Good-event ratio** của cohort đủ thời gian đánh giá.
5. **Dependency health và retry amplification**.

## 18. Incident Command: điều phối backlog thành các workstreams rõ ràng

Khi người dùng bị ảnh hưởng hoặc nguy cơ dữ liệu đáng kể, cần kích hoạt quy trình incident theo severity policy. Trong một sự cố backlog, nhiều nhóm thường có một phần lời giải: producer, broker, worker, DB, payment và data.

| Vai trò | Đầu ra chịu trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Scope, severity tạm, ưu tiên giảm tác động, phân quyền thay đổi, nhịp cập nhật, quyết định Monitoring/Resolved dựa trên evidence. |
| **Technical Lead** | Bản đồ arrival/completion, giả thuyết bottleneck, kế hoạch mitigation an toàn và kết quả đo. |
| **Producer/API owner** | Logical demand, accepted/rejected, admission control, retry phía producer và tính đúng HTTP 202. |
| **Broker/stream owner** | Queue states, lag per partition, retention, consumer assignment, delivery/ack semantics và quota. |
| **Consumer/worker owner** | Throughput, retries, processing time, concurrency, failure class, idempotency. |
| **DB/vendor SME** | Pool/lock/quota, downstream latency, rủi ro mở rộng throughput. |
| **Data/business owner** | Giao dịch pending, duplicate/missing, đối soát, tiêu chí hoàn thành cuối và rủi ro tài chính. |
| **Communications Lead** | Thông điệp mô tả tác động thật, workaround an toàn và mốc cập nhật tiếp. |
| **Scribe** | Timeline, metric nguồn, actor, quyết định, điều chưa biết, action result và handoff. |

### Đầu ra khi declare

- Incident ID và **impact statement**: “Một phần đơn được nhận nhưng chưa xác nhận đúng hạn”.
- **Mốc** impact start, detected, declared (có nguồn và uncertainty).
- **Phạm vi**: queue/job type, vùng, tenant, sản phẩm, số jobs quá hạn và nguy cơ dữ liệu.
- **IC, Technical Lead, workstream owners**, Communications, Scribe và kênh chính.
- **Tốc độ arrival/completion**, depth, oldest age, retry/DLQ và goodput cùng cửa sổ.
- **Giả thuyết tạm**, hành động ưu tiên và giờ cập nhật tiếp.

Không cần biết chắc poison message hay DB quota mới declare nếu đơn hàng đang không hoàn tất. **Điều tra và giảm tác động có thể song song**.

## 19. Mẫu quyết định mitigation và handoff

~~~yaml
incident_id: INC-QUEUE-107
state: RESPONDING
severity: SEV2
impact: 'Đơn đã được nhận, xác nhận trễ hơn deadline tại vùng A'
incident_commander: 'IC ca trực'
technical_lead: 'Order worker TL'
queue_scope: 'order-confirmation-region-a'
evidence:
  accepted_logical_jobs_per_s: 600
  successful_completions_per_s: 300
  oldest_pending_age_s: 90
  business_deadline_s: 30
  overdue_jobs: 'Đang đo từ hệ thống giao dịch'
hypotheses:
  - cause: db_query_regression
    confidence: suspected
    evidence: 'Query duration và DB pool pending tăng sau rollout'
mitigation:
  proposal: 'Rollback query path và giới hạn retry vô ích'
  actor: 'Order worker on-call'
  decision_owner: 'Incident Commander'
  approval: 'Change approver theo policy'
  risks:
    - 'Giữ trạng thái giao dịch nhất quán trong rollback'
    - 'Không xử lý trùng hoặc bỏ sót job'
  fallback: 'Giảm admission theo policy và tạm dừng batch phụ'
  verify:
    - 'Successful logical completions tăng'
    - 'Oldest age và jobs overdue giảm'
    - 'Retry/DLQ không tăng bất thường'
    - 'Giao dịch đầu-cuối và đối soát đúng'
next_update_at: '2026-12-01T09:20:00+07:00'
~~~

Đây chỉ là **schema minh họa**. Các giá trị trong đó phải được thay bằng **dữ liệu thật của service**, cùng nguồn và timestamp. Phải giữ lịch sử các quyết định thay đổi và ai duyệt, không sửa lại nhận định cũ như thể đội trực đã biết root cause từ đầu.

### Handoff khi chuyển ca

~~~text
INC-QUEUE-107 — HANDOFF
State và severity: RESPONDING / SEV2
Phạm vi: Order confirmation vùng A, checkout đã nhận nhưng kết quả chậm
Điều đã kiểm chứng: DB query duration tăng; pool pending cao
Chưa biết: Một số payment callbacks còn chờ đối soát
Biện pháp đã làm: Rollback query path; giới hạn retry có kiểm soát
Backlog: ghi count theo ready/in-flight/retry/DLQ; oldest age và time window
Business: số logical orders thành công, thất bại, chưa rõ kết quả, overdue
Owner tiếp: Consumer TL + data owner
Next check: 09:20, kiểm tra successful completion, pool, oldest age
Nếu tái phát: page IC, quay điều tra; không redrive hàng loạt chưa duyệt
~~~

Người nhận cần **xác nhận đã nhận**. Một câu “queue đang giảm rồi” không đủ để tiếp tục xử lý an toàn, nhất là khi còn retry và giao dịch chưa rõ trạng thái.

## 20. Tình huống xuyên suốt: tồn 108.000 đơn xác nhận trong flash sale

**Giả định học tập:** Checkout chấp nhận yêu cầu nhanh rồi đưa công việc **xác nhận đơn hàng** vào queue. Mỗi **logical order** được ghi đúng một lần trong sổ công việc, dù HTTP request có thể retry. Mức dịch vụ mục tiêu là xác nhận trong **30 giây** cho nhóm đơn này. Một đường query mới làm consumer chậm; producer vẫn tiếp nhận đơn nhanh.

### 20.1. Dữ liệu sự cố ban đầu

Giả sử trong 6 phút đầu sau khi tác động bắt đầu, hệ thống có:

- **Accepted logical jobs:** trung bình **600 jobs/s**.
- **Business successful completion:** trung bình **300 jobs/s**.
- Không có requeue/drop/final-failure khác đáng kể **trong phép ước lượng này**.
- Backlog tăng ròng **300 jobs/s**.

Từ 09:02 đến 09:08 là **360 giây**:

\[
\Delta B=300\times360=108\,000\;\text{jobs}
\]

Đây là **phép tính mô hình**, không phải khẳng định từng message thực tế đều đang ở trạng thái ready. Khi triage phải đối soát pending, in-flight, retries, DLQ và ledger nghiệp vụ.

### 20.2. Tại sao HTTP dashboard xanh?

API chỉ cần enqueue thành công và trả **202 Accepted**. Nó có thể có p95 80 ms nhưng không nhìn thấy 108.000 đơn đang chờ xác nhận. Các dấu hiệu cần ưu tiên là:

- **Oldest pending age** tăng và nhiều đơn vượt deadline 30 giây.
- **Consumer completion rate** chỉ bằng nửa tốc độ nhận.
- **Queue wait time** tăng, DB query/connection hold time tăng.
- **User-facing order confirmation** chậm, một số khách retry vì chưa thấy kết quả.
- **Risk of duplicate/missing payment state** khi replay hoặc retry không đúng.

### 20.3. Timeline điều phối

| Mốc (UTC+07:00) | Quan sát hoặc quyết định | Bằng chứng cần ghi |
|---|---|---|
| **08:55** | Flash sale chuẩn bị chạy; các consumers đang khỏe. | Baseline accepted/completed, capacity/quota, owner on-call. |
| **09:00** | Mở bán; nhu cầu checkout tăng. | Event chiến dịch, chưa tự coi là incident. |
| **09:02** | Order confirmations bắt đầu trễ deadline trong một cohort. | Impact start **ước lượng** dựa trên ledger và telemetry. |
| **09:05** | Alert oldest age/deadline miss phát; on-call xác nhận tác động. | DETECTED, queue scope, sample và nguồn. |
| **09:08** | IC declare SEV2 tạm theo policy; mô hình 6 phút cho thấy backlog tăng ~108.000 jobs. | Tách mô hình ước lượng khỏi số pending thực tế; mở bridge và phân vai. |
| **09:10** | Trace thấy DB query duration và pool wait tăng; worker xử lý chậm. | Giả thuyết query regression, không khẳng định RCA vội. |
| **09:14** | IC duyệt rollback query path, giảm retry và ngừng batch không thiết yếu có điều kiện. | Mitigation card: owner, approver, rủi ro, reversal, kỳ vọng. |
| **09:17** | Successful completion tăng, nhưng jobs quá hạn vẫn nhiều. | Đang giảm tác động, **chưa** Monitoring. |
| **09:20** | Backlog nghiệp vụ quan sát được ~72.000 jobs; accepted 350/s, completions 950/s tại cửa sổ ngắn. | Net drain lý tưởng 600/s; ước lượng 120 giây **nếu** tốc độ ổn định. |
| **09:25** | Pending của luồng chính về ngưỡng thấp; DLQ, in-flight và ledger được đối soát. | Không dùng dự báo 09:22 làm cam kết: thực tế có biến động và retry. |
| **09:30** | Các đơn từng bị trễ đã có kết quả hoặc xử lý theo policy; kiểm tra dữ liệu không trùng/mất. | Business owner xác nhận E2E/reconciliation, kiểm tra nhóm ít traffic. |
| **09:32** | IC chuyển sang Monitoring, cửa sổ minh họa 20 phút. | Monitoring owner, SLI/deadline, queue states, retry và next update. |
| **09:42** | Không tái phát; arrival/completion, oldest age, DLQ và business outcome ổn. | Kiểm tra giữa cửa sổ, vẫn MONITORING. |
| **09:52** | Đủ 20 phút liên tục và bộ tiêu chí phục hồi đã đạt. | IC xác nhận RESOLVED, evidence pack và rủi ro còn lại. |
| **09:56** | Communications Lead thông báo đã xác nhận phục hồi. | Giờ gửi thông báo tách khỏi recovered_at. |
| **10:08** | Đóng điều phối, chuyển action items sang owner hậu kiểm. | CLOSED, handoff, deadline và điều kiện reopen. |

Các giá trị 72.000 jobs và 950/s ở 09:20 là **quan sát minh họa**, không phải số phải suy ra từ mọi mốc trước; arrival và service rates thay đổi trong lúc mitigation. Công thức \(72.000/(950-350)=120\) giây chỉ là **ước lượng tức thời**; thực tế có thể cần lâu hơn do retries, DLQ, phân vùng và xử lý dữ liệu.

### 20.4. Diễn giải thời gian

- **Impact start:** 09:02; **detected:** 09:05 → **detection delay 3 phút**.
- **Declared:** 09:08 → từ detected tới declare **3 phút**.
- **Rollback bắt đầu:** 09:14; tác động giảm được quan sát từ 09:17.
- **Monitoring:** 09:32–09:52 → **20 phút liên tục** theo tiêu chí ví dụ.
- **Impact start tới recovered:** 09:02–09:52 → **50 phút** theo quy ước xác nhận.
- **Thông báo:** 09:56 và **Closed:** 10:08. Không tự cộng thời gian đến Closed vào downtime nếu người dùng đã phục hồi theo chứng cứ trước đó.

Đây là các mốc của **một incident**, không tự gọi là MTTD/MTTR trung bình trên một tập. Khi postmortem có dữ liệu mạnh hơn, nếu impact start/impact end cần hiệu chỉnh, ghi **correction có nguồn, actor và timestamp**, không sửa lặng lẽ timeline của người trực.

### 20.5. Những gì có thể làm sai

**Sai lầm 1 — Tăng consumers x10:** Database query đang chậm và pool wait tăng; nhiều consumers hơn có thể chỉ làm DB quá tải thêm.

**Sai lầm 2 — Đánh Resolved lúc 09:17:** Successful completion tăng là tín hiệu mitigation nhưng nhiều jobs đã quá hạn, in-flight và dữ liệu còn cần đối soát.

**Sai lầm 3 — Chỉ xem ready messages lúc 09:25:** Ready giảm có thể do in-flight hoặc DLQ; phải xác minh **final outcomes**.

**Sai lầm 4 — Replay mọi đơn lỗi:** Có thể charge trùng nếu chưa phân biệt trạng thái thanh toán trước khi retry.

## 21. Monitoring và Resolved: điều kiện phục hồi toàn bộ vòng đời

### 21.1. Điều kiện vào Monitoring

- **Accepted logical demand** và **successful business completion** không còn chênh lệch mất kiểm soát.
- Queue depth, **oldest age, overdue count và lag từng partition** về xu hướng an toàn; các job còn tồn có owner và deadline.
- Retry storm, DLQ growth, consumer crash/rebalance và dependency bottleneck đang được kiểm soát.
- Các **job quan trọng** đã được xác minh end-to-end ban đầu; không còn rủi ro dữ liệu chưa xử lý.
- Có **monitoring plan**, người theo dõi, phạm vi, cửa sổ, nhịp cập nhật và cách quay lại ứng phó.

Đối với workflow được thiết kế xử lý trong 24 giờ, có thể vào Monitoring khi backlog còn nhưng có kế hoạch xả trong deadline. Đối với xác nhận thanh toán trong vài giây, không thể coi trạng thái ổn nếu nhiều đơn vẫn trễ. **Tiêu chí tùy SLO và rủi ro**, không có ngưỡng chung “queue phải bằng 0”.

### 21.2. Recovery evidence pack

| Kiểm tra | Bằng chứng cần có | Bẫy phải tránh |
|---|---|---|
| **Kết quả người dùng** | Logical operations hoàn thành đúng, tỷ lệ đúng hạn đạt ngưỡng trong nhóm có dữ liệu hợp lệ. | API 202 và HTTP latency xanh là đủ. |
| **Công việc còn tồn** | Ready, delayed, in-flight, retries, DLQ và job unresolved được kiểm kê. | Chỉ nhìn queue depth chính. |
| **Tuổi và deadline** | Oldest age, number overdue và các cohort từng lỗi đạt chính sách. | Depth nhỏ nhưng một job trọng yếu vẫn kẹt. |
| **Throughput** | Accepted, started, successful completion và final failure được đo đúng ranh giới. | Dequeue/ack được gọi là success. |
| **Downstream** | DB/vendor/worker đã ổn, không tạo saturation hoặc retry mới. | Thêm consumers nhưng DB pool vẫn chờ. |
| **Tính toàn vẹn** | Duplicate/missing orders, payment reconciliation, dead-letter resolution theo policy. | Queue rỗng nhờ drop/ack sớm. |
| **Phân đoạn** | Vùng, tenant, priority, job type, partition bị ảnh hưởng đều được kiểm tra. | Tổng lag thấp che một partition nóng. |
| **Độ ổn định** | Cửa sổ/chu kỳ nghiệp vụ đại diện, telemetry còn hoạt động, synthetic được xác minh. | Không có dữ liệu = đã phục hồi. |
| **Trách nhiệm** | Technical Lead/data owner xác nhận chuyên môn, IC phê duyệt và ghi timestamp. | Bot tự đóng khi alert ngừng firing. |

### 21.3. Khi lỗi quay lại

Nếu oldest age tăng hoặc DLQ tăng trong cửa sổ Monitoring, báo IC, đánh severity theo tác động mới và quay RESPONDING theo guard. Nếu policy yêu cầu **20 phút liên tục**, phải reset cửa sổ khi tái phát chứ không cộng các khoảng ổn định trước/sau lỗi. Nếu đã Resolved rồi xảy ra một đợt mới, áp dụng tiêu chí **reopen hoặc tạo incident mới có liên kết**, giữ event/timeline cũ.

## 22. Truyền thông cho khách hàng khi công việc đã được nhận nhưng chưa xong

Truyền thông đúng với queue incident thường khác lỗi API thuần túy: người dùng có thể nhận thông báo “yêu cầu đã được chấp nhận” nhưng **không biết trạng thái cuối**. Hướng dẫn retry bừa có thể gây **giao dịch trùng**.

### Mẫu thông báo ban đầu

> **09:10 — Đang điều tra.** Một phần yêu cầu tạo đơn hiện được tiếp nhận nhưng xác nhận đơn có thể chậm hơn bình thường. Đội ngũ đang kiểm tra hệ thống xử lý nền và tình trạng đơn đã gửi. Nếu chưa thấy xác nhận, vui lòng kiểm tra trạng thái đơn trước khi gửi lại yêu cầu. Chúng tôi sẽ cập nhật lúc 09:25.

### Mẫu giảm tác động

> **09:18 — Đang giảm tác động.** Chúng tôi đã điều chỉnh hệ thống xử lý đơn và ghi nhận tốc độ xác nhận được cải thiện. Một số đơn đã tiếp nhận vẫn đang chờ xử lý hoặc đối soát; chúng tôi chưa xác nhận dịch vụ đã phục hồi hoàn toàn. Cập nhật tiếp lúc 09:30.

### Mẫu Monitoring

> **09:34 — Đang theo dõi.** Hàng đợi xác nhận đơn và thời gian hoàn tất giao dịch đang trở lại mức chấp nhận. Đội kỹ thuật tiếp tục kiểm tra các đơn từng bị trễ, giao dịch cần đối soát và tính ổn định trước khi công bố phục hồi đầy đủ.

### Mẫu Resolved

> **09:56 — Đã xác nhận phục hồi.** Dịch vụ xác nhận đơn được xác minh phục hồi lúc 09:52. Các giao dịch tồn đọng đã được xử lý hoặc quản lý theo tiêu chí phục hồi, và đội ngũ đã kiểm tra kết quả nghiệp vụ cùng dữ liệu liên quan. Chúng tôi tiếp tục đánh giá cơ chế gây chậm để ngăn tái diễn.

**Tránh công bố thông tin nhạy cảm** về ID khách hàng, payment token hoặc chi tiết broker/credential. Nếu chỉ một vùng hoặc loại đơn còn ảnh hưởng, thông điệp phải nêu đúng phạm vi; không khẳng định “mọi đơn đã xong” khi vẫn có tồn đọng thuộc luồng đặc biệt.

## 23. Postmortem không đổ lỗi: học từ backlog và deadline misses

Postmortem phải giải thích **vì sao hệ thống tiếp nhận nhanh nhưng hoàn tất chậm**, guard nào thiếu, điều gì trong luồng retry/ack làm tác động kéo dài và vì sao các quyết định giảm thiểu hợp lý hay chưa đủ theo dữ liệu lúc đó.

### Các câu hỏi cần trả lời

1. **Impact:** bao nhiêu logical jobs nhận trong khoảng ảnh hưởng, bao nhiêu trễ deadline, thất bại cuối hoặc cần đối soát?
2. **Tải:** nhu cầu thật có tăng, hay attempts tăng do retry/redelivery? Forecast/capacity tính theo đơn vị nào?
3. **Điểm nghẽn đầu tiên:** producer, broker, partition, consumer, DB, vendor, quota hay ack/commit?
4. **Cách đo:** queue depth có bao gồm in-flight/delayed/DLQ? Oldest age có bao gồm poison messages và retries không?
5. **Lỗi mẫu:** p95 chỉ trên completed jobs có che chờ lâu của jobs chưa xử lý không?
6. **Thiết kế:** số partitions, concurrency, prefetch, lease/visibility và DLQ policy có phù hợp workload không?
7. **Tính đúng:** idempotency, outbox/inbox, dedup, retry và transaction reconciliation có giữ đúng kết quả?
8. **Điều phối:** IC có biết rõ tác động người dùng và quyền pause admission/redrive/scale không?
9. **Giảm thiểu:** biện pháp nào thực sự làm goodput tăng, cái nào chỉ làm ready queue giảm?
10. **Khôi phục:** evidence nào xác nhận backlog được xử lý đúng; còn nhóm thấp traffic/ưu tiên thấp bị bỏ sót không?
11. **Truyền thông:** có hướng dẫn người dùng tránh retry trùng hoặc cập nhật về các đơn còn pending không?
12. **Hành động cải tiến:** sửa metric, runbook, quota, tests, code hoặc quy trình phê duyệt gì và kiểm chứng ra sao?

**Không đổ lỗi** nghĩa là không dừng phân tích ở câu “người trực đáng lẽ phải tăng workers”. Phải xem vì sao dashboard chỉ hiển thị RPS của API, cảnh báo không đo overdue jobs, capacity test không mô phỏng DB query chậm hay runbook không nêu rủi ro của redrive.

### Action items có thể nghiệm thu

| Khoảng trống | Thay đổi cụ thể | Owner minh họa | Kiểm chứng |
|---|---|---|---|
| HTTP 202 che độ trễ kết quả cuối. | Thêm business completion SLI và accepted-cohort deadline ratio. | Checkout/data owner | Inject slow consumer: SLI báo lỗi dù API p95 vẫn xanh. |
| Dashboard chỉ có queue depth. | Hiển thị ready, in-flight, retry, DLQ, oldest age và overdue. | Observability owner | Game day move jobs sang DLQ: không báo recovered giả. |
| Retry làm tăng lượng công việc. | Áp retry budget, jitter, timeout/lease và idempotency. | Worker owner | Dependency timeout test không tạo duplicate hoặc retry storm. |
| Hot partition làm một tenant trễ. | Tạo alert per-partition lag và kiểm tra partition key/ordering. | Streaming owner | Inject skew: cảnh báo đúng cohort và không phá thứ tự. |
| Scale consumers quá mức làm DB nghẽn. | Cấu hình concurrency budget kết hợp DB/vendor headroom. | Platform + DB owner | Load test tăng consumers mà goodput không suy giảm. |
| DLQ không có owner. | Thiết kế triage/redrive checklist, classification và reconciliation. | Queue/data owner | Poison job được cô lập, sửa và redrive an toàn có audit. |
| Tuyên bố phục hồi trước khi giao dịch xử lý xong. | Recovery guard dựa on-time outcome, overdue, DLQ, reconciliation. | Service owner | Game day queue chính rỗng nhưng jobs final-failed: không Resolved. |
| Chuyển ca thiếu trạng thái job pending. | Mẫu handoff có logical outstanding, owner, mốc kế tiếp. | On-call program owner | Diễn tập đổi IC, người nhận tái dựng được rủi ro trong vài phút. |

Mỗi action item cần **owner thực tế, mức ưu tiên, deadline và tiêu chí chấp nhận**. “Đã thêm dashboard” chưa chứng minh hiệu quả nếu dashboard vẫn không nhìn thấy những đơn trễ trong một buổi diễn tập.

## 24. Game day: diễn tập backlog tăng và khôi phục an toàn

Mục tiêu của game day là kiểm tra khả năng **phát hiện, phân biệt nguyên nhân, điều phối, giảm tác động và kiểm chứng dữ liệu** trong môi trường được phê duyệt.

| Vòng diễn tập | Fault injection có kiểm soát | Bằng chứng mong đợi |
|---|---|---|
| **Arrival burst** | Tăng logical accepted rate trong môi trường thử nghiệm vượt công suất worker. | Đội tính đúng backlog slope và rủi ro deadline. |
| **Consumer bị chậm** | Inject DB query latency/connection wait giới hạn. | Không scale consumer vô điều kiện; phát hiện bottleneck downstream. |
| **Retry storm** | Vendor trả lỗi tạm thời, clients/workers retry. | Attempts tăng khác logical demand; budget/backoff giảm amplification. |
| **Poison message** | Một nhóm jobs không thể parse hoặc validate. | Phân loại, cô lập có owner; không drop hoặc replay mù. |
| **Hot partition** | Đưa phần lớn công việc tới một ordering key. | Per-partition lag alert; không coi thêm consumers là giải pháp tất yếu. |
| **Ack/commit failure** | Simulate worker crash ở ranh giới commit/ack. | Idempotency/recovery không tạo kết quả trùng hoặc mất. |
| **In-flight/visibility timeout** | Worker xử lý lâu hơn lease trong sandbox. | Redelivery/duplicate được phát hiện và kiểm soát. |
| **False recovery** | Queue chính rỗng vì chuyển DLQ hoặc còn in-flight. | Guard ngăn RESOLVED khi business outcomes chưa đạt. |
| **Bàn giao ca** | IC/worker owner đổi người khi còn backlog. | Có đầy đủ scope, owner, next check và đường rollback. |

### Tiêu chí đánh giá

- Có nhận diện **accepted logical operations khác attempts và dequeue**?
- Có kiểm tra **pending/ready + in-flight + delayed/retry + DLQ**?
- Có đo **oldest age, overdue, queue wait, processing và E2E**?
- Có phát hiện **consumer skew hoặc dependency bottleneck** thay vì scale mù?
- Mọi thao tác có **người duyệt, khả năng đảo ngược và tính đúng dữ liệu**?
- Có tách **mitigation một phần** khỏi recovery đã chứng minh?
- Có gửi thông báo đúng tác động và mốc tiếp theo?
- Có postmortem/action items sau diễn tập với bằng chứng nghiệm thu?

Không chạy load test gây tăng backlog, poison-message injection hoặc replay trên production đang phục vụ người dùng nếu chưa có kế hoạch bảo vệ, kiểm soát dữ liệu, phê duyệt và khả năng rollback.

## 25. Runbook nhanh khi queue và độ trễ xử lý tăng

~~~text
1. IMPACT
   Logical jobs nào chưa hoàn tất đúng hạn? Phạm vi, overdue, dữ liệu?

2. QUEUE STATES
   Ready/visible, in-flight/unacked, delayed, retry, DLQ, drop/expiry.

3. RATES
   Logical arrivals, attempts, accepted, dequeue, final success/failure.

4. AGES
   Oldest pending age, p95 queue wait, processing time, E2E, deadlines.

5. BROKER SEMANTICS
   Partition/group lag, consumer assignment, prefetch, lease/ack behavior.

6. BOTTLENECK
   CPU/GC, threads, DB pool/locks, vendor rate limit, network, hot key.

7. DECLARE
   Severity theo impact; IC, Tech Lead, broker/worker/data SMEs, Comms.

8. MITIGATE SAFELY
   Owner, approver, limit retries, admission, targeted scale/rollback.

9. VERIFY
   Goodput tăng, overdue/age giảm, không DLQ/drop/duplicate mới.

10. DRAIN WITH GUARDS
    Quan sát accepted/new load, capacity, per-cohort, data reconciliation.

11. MONITOR AND RESOLVE
    Cửa sổ, sample, queue states, E2E, owner và IC approval.

12. LEARN
    Postmortem không đổ lỗi; sửa alerts, SLO, runbook, game day.
~~~

### Checklist cho Incident Commander

- [ ] Đã ghi **user impact và deadline** thay vì chỉ “queue nhiều message”?
- [ ] Đã phân biệt **logical accepted, HTTP attempts, started, acked và final success**?
- [ ] Đã ghi rõ semantics của **queue depth/lag** theo sản phẩm, group và partition?
- [ ] Có chỉ số **oldest age, overdue jobs, in-flight, delayed, retry và DLQ**?
- [ ] Đã kiểm tra **p95 của jobs chưa hoàn tất** có bị bỏ khỏi histogram?
- [ ] Đã tách **queue wait, processing time và end-to-end latency**?
- [ ] Có kiểm tra **producer surge vs consumer slowdown** bằng cửa sổ nhất quán?
- [ ] Có xem **partition skew, worker readiness, DB/vendor quota và retry amplification**?
- [ ] Khi tăng consumers, đã xác minh **downstream headroom và ordering**?
- [ ] Khi giới hạn nhận việc, đã đo **nhu cầu hợp lệ bị từ chối** và có thông điệp phù hợp?
- [ ] Khi redrive, đã xác minh **idempotency, ledger và khả năng ghi trùng/mất**?
- [ ] Biện pháp mitigation có **owner, người duyệt, phạm vi, rollback và số liệu hậu kiểm**?
- [ ] Có kế hoạch **drain backlog với giả định công suất**, không hứa ETA không có căn cứ?
- [ ] Recovery kiểm tra **tất cả nhóm từng ảnh hưởng, DLQ, pending, final outcomes và dữ liệu**?
- [ ] IC đã xác nhận Resolved, Communications ghi mốc gửi riêng, follow-up có owner?

## 26. Sai lầm thường gặp và cách tránh

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| **Queue depth cao = incident chắc chắn.** | Báo động sai với workload batch có deadline dài. | Xem oldest age, overdue, SLO và user outcomes. |
| **HTTP 202 nhanh = đơn hàng đã xong.** | Bỏ sót hàng nghìn giao dịch chậm. | Theo dõi logical completion E2E và cohort accepted. |
| **Queue rỗng = mọi việc hoàn tất.** | In-flight/DLQ/drop hoặc ack sớm bị che. | Kiểm kê trạng thái và đối soát business ledger. |
| **Lag Kafka = số người dùng chưa được phục vụ.** | Offset và logical jobs bị nhầm. | Kiểm tra commit, partitioning và final outcomes. |
| **Tăng consumers thật nhiều.** | DB/vendor bị bão hòa, duplicate/rebalance tăng. | Headroom, partition count, concurrency budget, đo goodput. |
| **Backlog tăng nên tăng CPU ngay.** | Không giải quyết DB pool/lock hoặc hot partition. | Traces, worker states, dependency wait. |
| **Một poison message được bỏ đi là xong.** | Giao dịch thất bại không có owner. | DLQ có classification, data owner và redrive/reconcile. |
| **Replay offset toàn bộ để chắc chắn không mất.** | Xử lý trùng hoặc thay đổi thứ tự, overload. | Phạm vi replay, idempotency, ledger và approval. |
| **p95 processing xanh là mọi job nhanh.** | Jobs đang chờ không có mẫu trong histogram. | Oldest pending age, overdue, E2E từ accepted. |
| **Lấy số hoàn tất cửa sổ này chia số mới nhận cửa sổ này.** | On-time ratio sai khi backlog đang xả. | Cohort theo accepted time và final outcomes cùng cohort. |
| **Cứ đổi visibility timeout dài hơn.** | Job chết sẽ mắc kẹt lâu hơn, tăng impact. | Lease/heartbeat và idempotency theo thời gian xử lý. |
| **Đếm retry như nhu cầu người dùng mới.** | Forecast và capacity assessment méo. | Logical IDs/attempts tách biệt. |
| **Đóng khi queue chính sạch nhưng data chưa đối soát.** | Mất/trùng đơn hoặc thu tiền. | Recovery evidence pack có reconciliation và DLQ. |
| **Một partition khỏe tức cả consumer group khỏe.** | Hot partition hoặc tenant vẫn chậm. | Theo dõi per-partition/per-cohort lag, age và outcomes. |
| **Ước lượng drain time thành cam kết ETA.** | Khách hàng nhận thông tin sai khi tốc độ đổi. | Nêu giả định/độ bất định, cập nhật từ dữ liệu thực. |

## 27. Bài tập tự kiểm tra và đáp án

### Bài 1 — Đo queue wait và E2E

Một job được accepted lúc 12:00:00, enqueue lúc 12:00:00,100, bắt đầu xử lý 12:03:20,100, ghi kết quả lúc 12:03:21,300 và client nhận thông báo lúc 12:03:21,500. Queue wait và E2E là bao nhiêu?

**Đáp án:** Queue wait = **200 giây**; E2E = **201,5 giây**. Processing time = **1,2 giây**. Nếu chỉ xem HTTP 202 hoặc handler latency thì bỏ qua phần chờ quan trọng.

### Bài 2 — Tính backlog tăng trong 10 phút

Queue nhận 900 logical jobs/s, hoàn tất 600 jobs/s, cùng ranh giới và không có drop/requeue trong mô hình. Sau 10 phút backlog tăng bao nhiêu?

**Đáp án:** \(900-600=300\) jobs/s; \(300\times600=180.000\) jobs. Cần nêu giả định, không áp ngay cho edge RPS hoặc nhiều queue nối tiếp.

### Bài 3 — Khi nào có thể ước lượng drain time?

Backlog 36.000 jobs, successful completions 700/s, logical arrivals 400/s. Giả sử ổn định, không requeue/drop, thời gian xả?

**Đáp án:** \(36.000/(700-400)=120\) giây. Đây là **ước lượng có điều kiện**, không phải ETA cam kết.

### Bài 4 — Service rate bằng arrival rate

Một queue có backlog 50.000 jobs và cả arrival/complete đều 500 jobs/s. Theo mô hình ổn định, backlog có tự giảm không?

**Đáp án:** **Không**; net drain = 0, backlog không giảm nếu các tốc độ giữ nguyên và không có nhánh khác. Cần tăng successful capacity hoặc giảm accepted arrivals theo chính sách.

### Bài 5 — Queue depth giảm vì message vào in-flight

Broker báo ready từ 10.000 xuống 100, nhưng in-flight tăng lên 9.800, business completions gần như không đổi. Có thể nói backlog đã xả xong không?

**Đáp án:** **Không.** Phần lớn message chỉ chuyển sang in-flight, chưa có kết quả. Cần theo dõi acknowledgements đúng semantics, successful logical outcomes, age và DLQ.

### Bài 6 — Kafka lag và logical jobs

Một partition có log end offset 120.000 và committed offset 110.000 theo cùng convention. Lag khoảng bao nhiêu? Đó có phải chính xác 10.000 đơn chưa hoàn thành?

**Đáp án:** Offset lag khoảng **10.000 records** theo cách đếm minh họa. **Không phải chắc chắn 10.000 logical orders**: records có thể không tương ứng từng đơn, một số đã xử lý chưa commit, hoặc commit trước khi side effect cuối hoàn tất.

### Bài 7 — Hot partition

Consumer group có 12 consumers nhưng một partition chứa 90% backlog; các consumers khác hầu như idle. Tăng group lên 24 consumers có bảo đảm hết nghẽn?

**Đáp án:** **Không.** Concurrency của một partition còn phụ thuộc cơ chế ordering/assignment. Cần xem per-partition lag, hot key và khả năng xử lý song song an toàn; không phá ordering khi chưa đánh giá dữ liệu.

### Bài 8 — Một số jobs bị trễ nhưng p95 processing xanh

p95 handler time = 100 ms, oldest pending age = 12 phút, 500 đơn đã quá deadline. Dịch vụ có thể Resolved không?

**Đáp án:** **Chưa.** Handler nhanh trên jobs đã bắt đầu không phản ánh thời gian chờ của jobs còn pending. Cần xử lý tác động, cải thiện E2E outcome và kiểm chứng deadline.

### Bài 9 — Poison messages và DLQ

100 message có schema lỗi được chuyển DLQ, queue chính về gần 0, nhưng đó là 100 giao dịch chưa xác nhận. Hành động tiếp là gì?

**Đáp án:** Gán owner, phân loại failure, giữ reference phân quyền, sửa nguyên nhân và **redrive có kiểm soát/idempotency**, đối soát kết quả, truyền thông nếu khách hàng bị ảnh hưởng. Không xem chuyển DLQ là success.

### Bài 10 — Visibility timeout và xử lý trùng

Worker xử lý đơn mất 90 giây, visibility timeout 30 giây. Có thể xảy ra gì?

**Đáp án:** Message có thể được giao lại khi worker đầu vẫn chạy, dẫn đến **hai attempts đồng thời và nguy cơ side effect trùng**. Cần lease renewal/timeout policy phù hợp, idempotency và theo dõi duplicate.

### Bài 11 — Tính tỷ lệ đúng hạn theo cohort

Trong 5 phút có 1.000 logical jobs được accepted; sau khi qua hết deadline, 860 hoàn thành đúng hạn, 90 hoàn thành muộn và 50 final-failed. Tỷ lệ on-time là bao nhiêu?

**Đáp án:** \(860/1.000=86\%\). 90 muộn và 50 final-failed đều **không đạt deadline success**. Không lấy số jobs completed trong một cửa sổ thời gian khác làm mẫu số.

### Bài 12 — Có nên scale consumer ngay?

CPU consumer 40%, worker threads chủ yếu WAITING vì DB connection pool pending cao, query latency tăng. Tăng consumer từ 10 lên 50 có phải ưu tiên an toàn?

**Đáp án:** **Không.** Nút cổ chai ở DB/connection hold; thêm consumers có thể làm DB quá tải. Cần xem query, locks, pool budget, giảm retry/concurrency và rollback nếu có bằng chứng.

### Bài 13 — Đếm retries sai đơn vị

100 logical orders, mỗi đơn thất bại 2 lần rồi thành công lần thứ ba. Có bao nhiêu processing attempts và bao nhiêu đơn thành công?

**Đáp án:** **300 attempts** và **100 logical orders thành công**. Nếu gọi 300 “đơn hàng đã xử lý thành công” là sai, làm goodput và capacity assessment bị thổi phồng.

### Bài 14 — Xác minh một queue ít traffic

Một queue đối soát chỉ chạy theo giờ, trong 10 phút Monitoring không có message. Dashboard p95 trống và backlog 0. Có đủ bằng chứng phục hồi không?

**Đáp án:** **Chưa.** Cần kiểm tra chu kỳ job gần nhất, synthetic hoặc một chu kỳ có ý nghĩa, trạng thái scheduler, nguồn dữ liệu và kết quả đối soát; no-data không phải healthy.

### Bài 15 — Priority starvation

Đội ưu tiên checkout, khiến batch biên nhận bị ngừng 3 giờ; biên nhận có deadline pháp lý 2 giờ. Có thể coi sự cố đã được giảm thiểu an toàn chỉ vì checkout khỏe?

**Đáp án:** **Không thể chỉ xét checkout.** Phải xác định tác động và deadline của biên nhận, cập nhật severity/scope, có owner/công suất dành cho batch và thông báo phù hợp. Ưu tiên thấp không đồng nghĩa được bỏ qua nghĩa vụ.

### Bài 16 — Mốc sự cố

Ảnh hưởng bắt đầu 09:02, detect 09:05, declare 09:08, vào Monitoring 09:32, Resolved 09:52, thông báo 09:56 và Closed 10:08. Tính detection delay và khoảng từ impact start tới recovered.

**Đáp án:** Detection delay **3 phút**; từ 09:02 đến 09:52 là **50 phút** theo quy ước tình huống. Thời gian gửi thông báo và Closed là mốc quy trình riêng.

### Bài 17 — Tại sao không replay toàn bộ?

Sau crash, consumer group đã xử lý một phần thanh toán nhưng ack/commit bị mất; on-call định reset offset và replay tất cả message. Rủi ro gì?

**Đáp án:** Replay có thể tạo **charge/đơn trùng**, tăng tải và làm thay đổi thứ tự nếu side effect không idempotent. Cần kiểm kê kết quả đã commit, phân vùng/phạm vi replay, kiểm tra dedup/idempotency và có phê duyệt cùng cơ chế đối soát.

### Bài 18 — API latency đã khỏe, queue còn trễ

Sau rollback, API 202 p95 70 ms, 5xx dưới ngưỡng; oldest pending age 20 phút và 1.500 logical orders còn unresolved. Có được đánh RESOLVED?

**Đáp án:** **Không.** User journey chưa phục hồi dù API nhận nhanh. Cần đánh giá outstanding jobs, deadline, DLQ, successful outcomes, dữ liệu và monitoring guard; chỉ có thể nói một phần hệ thống đã cải thiện.

## 28. Kết luận

**Hàng đợi là bộ đệm để điều tiết công việc, không phải bộ máy xóa bỏ tải hoặc cam kết phục hồi tự động.** Một queue có thể ngày càng sâu vì dòng vào lớn hơn dòng ra; cũng có thể trông nông đi vì công việc chuyển in-flight, DLQ hoặc bị bỏ. Vì vậy, phân tích sự cố cần nhìn **arrival → accepted → pending/in-flight/retry → business completion**, đồng thời đo **queue wait, processing time, end-to-end latency, oldest age và deadline misses**.

Khi backlog tăng, hãy tìm **điểm nghẽn và hậu quả người dùng** trước khi scale consumers hoặc reset offsets. Kiểm soát retry và admission, ưu tiên đúng loại công việc, bảo vệ idempotency, đối soát DLQ và dữ liệu, dự báo drain time với giả định minh bạch. Incident Command điều phối các thay đổi có người chịu trách nhiệm và đường lui; quyết định Resolved phải dựa trên **kết quả nghiệp vụ đã được chứng minh**, không chỉ một đường queue depth xanh.

Cuối cùng, postmortem không đổ lỗi, cải tiến dashboard/runbook và game day có kiểm chứng sẽ biến sự cố tồn đọng thành một năng lực vận hành tốt hơn: **phát hiện sớm công việc sắp trễ, giảm tác động an toàn và phục hồi đầy đủ mà không bỏ sót công việc của người dùng**.
