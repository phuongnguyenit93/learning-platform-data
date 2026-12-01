# Điều tiết ngược (backpressure) khi bên xử lý không theo kịp

Trong một hệ thống bất đồng bộ, producer có thể tạo message nhanh hơn tốc độ consumer xử lý. Queue giúp hấp thụ burst ngắn và tách thời điểm gửi khỏi thời điểm xử lý, nhưng queue không làm năng lực xử lý tăng lên. Nếu tốc độ đến liên tục lớn hơn tốc độ xử lý, backlog sẽ tăng, thời gian chờ kéo dài, dữ liệu có thể hết hạn và tài nguyên như memory, disk, connection hoặc worker bị chiếm dụng. Khi queue đầy, sự cố có thể lan ngược về producer hoặc lan sang các dịch vụ dùng chung.

Điều tiết ngược (backpressure) là tập hợp cơ chế giúp hệ thống phản hồi tình trạng downstream không còn đủ năng lực, để upstream giảm tốc, tạm dừng, giới hạn hoặc từ chối công việc mới. Mục tiêu là giữ backlog trong giới hạn an toàn, bảo vệ các luồng quan trọng và duy trì thời gian hoàn thành phù hợp với yêu cầu nghiệp vụ.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, backpressure là một năng lực cần được thiết kế và kiểm chứng trước production. Dịch vụ cần biết tải đến, năng lực xử lý, giới hạn queue, thời hạn công việc, chính sách từ chối và cách khôi phục backlog. Operational Readiness Review (ORR) cần có bằng chứng rằng hệ thống xử lý được burst, phản ứng khi consumer chậm, không tích lũy công việc vô hạn và có owner/runbook khi backlog vượt ngưỡng.

## 1. Vì sao consumer không theo kịp producer

Một pipeline bất đồng bộ thường gồm producer, broker hoặc queue, consumer và một hay nhiều dependency phía sau. Mỗi thành phần có năng lực và giới hạn riêng. Backlog xuất hiện khi tốc độ message đến vượt quá tốc độ message được xử lý thành công trong một khoảng thời gian.

### 1.1. Mô hình producer và consumer

Ví dụ luồng xử lý đơn hàng:

~~~text
Checkout API
    |
    v
Order event producer
    |
    v
Message broker / queue
    |
    +----> Inventory consumer
    |
    +----> Payment consumer
    |
    +----> Notification consumer
~~~

Producer có thể phát 2.000 event/giây trong một đợt flash sale, trong khi một nhóm consumer chỉ xử lý ổn định 1.200 event/giây. Queue hấp thụ chênh lệch ban đầu, nhưng nếu tải cao kéo dài thì backlog tiếp tục tăng. Nếu message phải được xử lý trong 2 phút mà queue age đã lên 10 phút, hệ thống có thể vẫn nhận message thành công nhưng nghiệp vụ đã không còn đáp ứng SLA.

### 1.2. Nguyên nhân consumer chậm

Các nguyên nhân thường gặp:

- Consumer có CPU hoặc memory không đủ, xử lý mỗi message lâu hơn dự kiến.
- Dependency như database, payment provider hoặc API nội bộ bị chậm.
- Connection pool, thread pool hoặc giới hạn concurrency quá thấp.
- Consumer bị restart, deploy, crash loop hoặc mất kết nối broker.
- Một partition hoặc key nóng làm tải phân bố không đều.
- Message có payload lớn hoặc một nhóm message cần xử lý lâu.
- Retry liên tục khiến cùng một công việc được thực hiện nhiều lần.
- Downstream áp dụng rate limit hoặc quota thấp hơn tốc độ consumer gửi request.
- Consumer group có quá ít instance hoặc không thể scale do partition, quota hay capacity.
- Poison message liên tục thất bại và chiếm thời gian xử lý.

Không phải lúc nào thêm consumer cũng giải quyết được vấn đề. Nếu điểm nghẽn nằm ở database hoặc API ngoài, tăng số consumer có thể tạo nhiều request đồng thời hơn và làm dependency suy giảm nhanh hơn.

### 1.3. Phân biệt burst và quá tải kéo dài

Burst là lượng công việc tăng nhanh trong thời gian ngắn rồi giảm về mức bình thường. Queue hữu hạn có thể hấp thụ burst nếu có đủ dung lượng và consumer có thể xử lý backlog trong thời gian chấp nhận được.

Quá tải kéo dài xảy ra khi tốc độ đến trung bình bằng hoặc lớn hơn năng lực xử lý. Trong trường hợp này, backlog không tự giảm; queue chỉ trì hoãn thời điểm hệ thống biểu hiện lỗi.

| Tình huống | Dấu hiệu | Cách tiếp cận |
|---|---|---|
| Burst ngắn | Queue depth tăng rồi giảm, queue age vẫn trong giới hạn | Buffer hữu hạn, scale hoặc tăng xử lý tạm thời nếu downstream còn capacity |
| Consumer chậm tạm thời | Processing latency tăng, lag tăng trong một cửa sổ | Giới hạn producer, giảm concurrency gây nghẽn, xử lý dependency |
| Quá tải kéo dài | Arrival rate lớn hơn completion rate liên tục | Admission control, quota, load shedding hoặc tăng capacity bền vững |
| Poison message | Một số message lặp lại lỗi, retry tăng nhưng tiến độ không tăng | Retry có giới hạn, quarantine/DLQ và điều tra dữ liệu |
| Hot partition/key | Một partition có lag cao trong khi partition khác rảnh | Xem lại key distribution, partitioning và giới hạn tuần tự |
| Dependency outage | Nhiều consumer cùng timeout hoặc retry | Circuit breaker, pause/pull chậm, giới hạn retry và bảo vệ downstream |

## 2. Hiểu backlog, lag và thời gian chờ

Backpressure cần dựa trên tín hiệu có thể đo. Chỉ theo dõi số message trong queue chưa đủ vì một queue có 10.000 message nhỏ có thể khác một queue có 10.000 message lớn hoặc có thời gian xử lý rất khác nhau.

### 2.1. Các khái niệm cần phân biệt

- **Queue depth:** số message đang chờ xử lý.
- **Queue bytes:** tổng dung lượng payload đang chờ.
- **Consumer lag:** lượng message consumer chưa đọc hoặc chưa commit so với vị trí mới nhất của broker.
- **Oldest message age:** tuổi của message cũ nhất còn chưa hoàn tất.
- **Processing latency:** thời gian consumer xử lý một message hoặc một batch.
- **Completion rate:** số message được xử lý thành công trong một đơn vị thời gian.
- **Arrival rate:** số message được tạo hoặc nhận vào trong một đơn vị thời gian.
- **In-flight work:** công việc đã được lấy khỏi queue nhưng chưa hoàn tất hoặc chưa acknowledge.
- **Retry/DLQ rate:** số message được thử lại hoặc chuyển sang dead-letter queue.

Consumer lag có cách tính khác nhau giữa các broker. Có hệ thống đo theo offset, có hệ thống đo theo số message chưa acknowledge, có hệ thống dựa trên thời gian. Cần hiểu semantics của nền tảng trước khi đặt threshold.

### 2.2. Tốc độ đến và tốc độ xử lý

Ký hiệu:

- λ (lambda): tốc độ message đến.
- μ (mu): tốc độ xử lý thành công.
- B: backlog hiện tại.

Nếu λ lớn hơn μ, backlog tăng xấp xỉ theo chênh lệch:

~~~text
Backlog growth rate = arrival rate - completion rate
~~~

Ví dụ, producer gửi 1.500 message/giây và consumer hoàn tất 1.000 message/giây. Backlog tăng khoảng 500 message/giây. Sau 10 phút, nếu tốc độ giữ nguyên và không có giới hạn, backlog tăng khoảng 300.000 message.

Khi tải mới giảm xuống dưới năng lực xử lý, backlog mới có thể được drain. Nếu arrival rate là 700 message/giây và consumer xử lý 1.000 message/giây, năng lực dư để drain là 300 message/giây. Backlog 90.000 message cần xấp xỉ 300 giây để xử lý hết, với giả định tốc độ ổn định và không có lỗi/retry mới.

### 2.3. Little's Law và thời gian chờ

Với hệ thống ổn định, Little's Law liên hệ số công việc trong hệ thống, throughput và thời gian trung bình:

~~~text
L = lambda x W
~~~

Trong đó L là số công việc trung bình trong hệ thống, lambda là throughput trung bình và W là thời gian trung bình một công việc nằm trong hệ thống. Nếu throughput là 500 message/giây và số message trung bình trong hệ thống là 30.000, thời gian lưu trung bình xấp xỉ 60 giây.

Đây là quan hệ ở trạng thái ổn định, không nên áp dụng máy móc trong giai đoạn backlog đang tăng nhanh hoặc tải biến động mạnh. Với readiness, cần đo cả queue age thực tế và thời gian hoàn thành theo percentile, vì trung bình có thể che một nhóm message chờ rất lâu.

### 2.4. Ước lượng giới hạn queue

Queue capacity nên được tính từ giới hạn memory/disk, kích thước message, tốc độ xử lý và thời gian chờ tối đa mà nghiệp vụ chấp nhận.

Một cách ước lượng đơn giản:

~~~text
Max queued messages <= available queue memory / average message size
Queue target <= sustainable completion rate x allowed queue wait
~~~

Ví dụ, nếu consumer xử lý bền vững 800 message/giây và nghiệp vụ chấp nhận tối đa 30 giây chờ trước khi bắt đầu xử lý, queue target có thể khoảng 24.000 message. Đây chỉ là ước lượng; cần tính cả in-flight work, phân bố kích thước payload, retry, burst, overhead broker và headroom.

Không đặt queue vô hạn để tránh từ chối request. Một queue lớn có thể che quá tải trong vài giờ nhưng tạo latency rất dài, tăng chi phí và làm việc khôi phục sau outage khó hơn.

## 3. Backpressure hoạt động như thế nào

Backpressure truyền tín hiệu rằng downstream đang gần hoặc đã chạm giới hạn. Upstream dùng tín hiệu đó để điều chỉnh tốc độ gửi hoặc quyết định không nhận thêm công việc.

### 3.1. Vòng phản hồi cơ bản

~~~mermaid
flowchart TD
    A[Producer tạo công việc] --> B[Admission control]
    B --> C[Queue hữu hạn]
    C --> D[Consumer xử lý]
    D --> E[Dependency]
    E --> F[Completion / acknowledgement]
    F --> C
    C --> G{Queue hoặc age vượt ngưỡng?}
    G -->|Không| A
    G -->|Có| H[Phát tín hiệu backpressure]
    H --> I[Giảm tốc / pause / reject / defer]
    I --> A
~~~

Một hệ thống tốt không đợi queue đầy mới phản ứng. Nó bắt đầu giảm tốc khi queue depth, queue age hoặc dependency saturation tiến gần ngưỡng đã định, để còn headroom cho công việc đang in-flight.

### 3.2. Backpressure, rate limiting và load shedding

Các cơ chế này liên quan nhưng khác nhau:

| Cơ chế | Mục tiêu | Hành vi điển hình |
|---|---|---|
| Backpressure | Phản ánh năng lực downstream về upstream | Producer giảm tốc, chờ, pause hoặc chỉ gửi khi có demand/credit |
| Rate limiting | Giới hạn tốc độ hoặc số request được chấp nhận | Từ chối hoặc trì hoãn khi vượt quota theo thời gian |
| Concurrency limiting | Giới hạn số công việc chạy đồng thời | Không cấp thêm slot khi đã đạt max in-flight |
| Admission control | Quyết định có nhận công việc mới hay không | Chấp nhận, xếp hàng hữu hạn hoặc từ chối theo capacity |
| Load shedding | Bỏ hoặc từ chối công việc ít ưu tiên khi quá tải | Giữ tài nguyên cho luồng quan trọng |
| Autoscaling | Thêm/bớt năng lực xử lý | Tăng consumer hoặc worker khi còn capacity hạ tầng và downstream |

Rate limit có thể hoạt động mà không biết queue phía sau đang ở trạng thái nào. Backpressure thường dựa trên phản hồi hoặc trạng thái downstream. Load shedding là biện pháp bảo vệ khi giảm tốc và scale vẫn không đủ.

### 3.3. Backpressure end-to-end

Backpressure chỉ có tác dụng khi tín hiệu truyền tới điểm có thể điều chỉnh tải. Nếu consumer dừng đọc nhưng producer vẫn ghi vào broker vô hạn, backlog vẫn tăng. Nếu broker giới hạn producer nhưng API gateway vẫn nhận request và giữ thread chờ lâu, quá tải chỉ chuyển sang gateway.

Hãy lần theo toàn bộ chuỗi:

1. Client hoặc upstream gọi API.
2. API xác thực và quyết định nhận request.
3. Producer ghi message vào broker.
4. Broker lưu và phân phối message.
5. Consumer lấy message và gọi dependency.
6. Consumer acknowledge khi công việc hoàn tất theo semantics.
7. Kết quả được trả hoặc phát event tiếp theo.

Ở mỗi bước, xác định queue, concurrency, timeout, retry và chính sách khi đầy. Đảm bảo tín hiệu backpressure có thể đi ngược tới nguồn tạo tải hoặc một điểm admission control có quyền từ chối sớm.

## 4. Các cơ chế triển khai backpressure

Không có một cơ chế phù hợp cho mọi kiến trúc. Chọn theo giao thức, broker, mức độ kiểm soát producer, semantics message và yêu cầu latency.

### 4.1. Pull-based consumption

Consumer chủ động lấy message khi sẵn sàng thay vì broker đẩy không giới hạn. Consumer có thể giảm số message lấy mỗi lần, giảm số lần poll hoặc dừng fetch tạm thời khi dependency chậm.

Ưu điểm:

- Consumer kiểm soát tốc độ nhận việc.
- Dễ giới hạn số message in-flight.
- Không cần producer biết chi tiết trạng thái từng consumer.

Điểm cần chú ý:

- Pull quá chậm có thể làm tăng latency dù consumer còn capacity.
- Batch quá lớn làm tăng memory và thời gian xử lý.
- Nếu broker giữ message đã fetch nhưng consumer xử lý lâu, cần cấu hình visibility/lease/ack timeout phù hợp.
- Pause partition cần được thực hiện có kiểm soát để không làm mất fairness hoặc vi phạm ordering.

### 4.2. Demand hoặc credit-based flow control

Một số giao thức hoặc framework cho phép consumer báo trước số lượng item có thể nhận. Producer chỉ gửi trong giới hạn demand/credit được cấp.

Ví dụ, consumer có 20 slot xử lý rảnh thì chỉ yêu cầu tối đa 20 item tiếp theo. Khi hoàn tất một item và giải phóng slot, consumer cấp thêm demand. Cách này tạo quan hệ trực tiếp giữa năng lực xử lý và lượng công việc được gửi.

Credit cần gắn với tài nguyên thực tế. Nếu consumer cấp credit theo số message nhưng payload có kích thước rất khác nhau, một batch nhỏ về số lượng vẫn có thể vượt memory. Có thể giới hạn đồng thời theo count và byte.

### 4.3. Bounded queue

Queue phải có giới hạn theo số message, tổng byte hoặc cả hai. Khi queue gần đầy, upstream nhận tín hiệu để giảm tốc; khi queue đầy, hệ thống áp dụng chính sách đã định.

Các chính sách khi đầy:

- Chờ một khoảng hữu hạn để có slot.
- Từ chối ngay với lỗi quá tải có thể retry.
- Ghi vào durable queue khác nếu đã thiết kế cho mục đích đó.
- Hạ ưu tiên hoặc loại bỏ công việc có thể bỏ.
- Trả trạng thái accepted chỉ khi công việc đã được lưu bền vững theo hợp đồng API.

Không báo thành công nếu message chưa được lưu hoặc chưa được nhận trách nhiệm xử lý. Nếu API trả 202 Accepted, cần định nghĩa rõ khi nào công việc được coi là đã nhận và cách client truy vấn trạng thái.

### 4.4. Producer throttling

Producer có thể giảm tốc dựa trên phản hồi của broker hoặc consumer:

- Giảm số message gửi mỗi batch.
- Giảm số request đồng thời.
- Chờ theo retry-after hoặc credit.
- Pause phát message theo partition hoặc loại công việc.
- Hạ tần suất phát sinh job định kỳ.

Nếu producer không thể giảm tốc, có thể cần admission control tại API hoặc gateway trước khi tạo message. Tránh để producer giữ thread hoặc connection quá lâu trong khi chờ slot; dùng async wait, deadline và giới hạn số request đang chờ.

### 4.5. Concurrency limit

Giới hạn số công việc đang xử lý đồng thời giúp bảo vệ dependency. Ví dụ, consumer có thể chỉ cho phép tối đa 40 request đồng thời đến database dù có hàng nghìn message trong queue.

Concurrency limit cần được tính theo tổng across instances. Nếu mỗi instance cho phép 40 request và autoscaling lên 20 instance, downstream có thể nhận tới 800 request đồng thời. Cần dùng quota toàn cục, pool phía dependency hoặc giới hạn per-instance được tính theo số replica tối đa.

### 4.6. Adaptive throttling

Adaptive throttling điều chỉnh tốc độ dựa trên tín hiệu như queue age, completion latency, error rate hoặc dependency saturation. Khi downstream khỏe, tốc độ có thể tăng; khi queue hoặc latency tăng, tốc độ giảm.

Điều khiển thích nghi cần có:

- Tín hiệu đo đáng tin và cập nhật đủ nhanh.
- Giới hạn min/max để tránh tốc độ dao động cực đoan.
- Hysteresis hoặc cooldown để tránh tăng/giảm liên tục.
- Cách xử lý missing metrics hoặc telemetry stale.
- Giới hạn theo tenant/priority để không làm một nhóm bị đói tài nguyên.

Không dùng một bộ điều khiển tự động chưa kiểm thử trên production. Nếu tín hiệu lỗi, controller có thể tăng tốc đúng lúc downstream đang suy giảm.

### 4.7. Pause và resume consumer

Khi dependency gặp sự cố, consumer có thể pause fetch để tránh lấy thêm message vào bộ nhớ hoặc giữ lease. Khi dependency phục hồi, consumer resume từ vị trí an toàn.

Pause cần xem xét:

- Message đã fetch nhưng chưa xử lý.
- Ack/visibility timeout và khả năng message bị giao lại.
- Partition ownership hoặc rebalance.
- Thời hạn nghiệp vụ của message.
- Các consumer khác có thể xử lý partition đó không.
- Cơ chế resume tự động và người có quyền thao tác.

Pause không làm backlog biến mất. Nó chỉ ngăn thêm in-flight work và có thể làm queue age tăng; cần đồng thời điều tiết producer hoặc chấp nhận backlog trong giới hạn.

## 5. Admission control và chính sách từ chối

Admission control quyết định công việc mới có được nhận vào hệ thống hay không. Đây là lớp quan trọng để ngăn quá tải lan vào các queue và worker bên trong.

### 5.1. Chấp nhận theo năng lực

Một request có thể được chấp nhận khi:

- Queue còn capacity và queue age dự kiến nằm trong deadline.
- Có slot concurrency hoặc worker phù hợp.
- Dependency còn quota/headroom.
- Công việc chưa quá deadline hoặc không bị trùng.
- Tenant chưa vượt quota.

Nếu một điều kiện quan trọng không đạt, hệ thống có thể từ chối sớm. Từ chối sớm thường ít tốn tài nguyên hơn việc nhận request, giữ connection nhiều phút rồi mới thất bại.

### 5.2. Phản hồi quá tải cho client

Đối với HTTP API, có thể dùng:

- **429 Too Many Requests** khi client hoặc tenant vượt rate/quota.
- **503 Service Unavailable** khi dịch vụ tạm thời không có capacity.
- **Retry-After** khi có thể đưa ra thời điểm thử lại hợp lý.
- Mã lỗi nghiệp vụ riêng cho tác vụ bị từ chối vì deadline hoặc trạng thái không hợp lệ.

Client cần biết lỗi có thể retry hay không. Không retry tự động với mọi 4xx/5xx. Nếu client retry đồng loạt ngay sau khi nhận 503, tải có thể tăng thêm; hướng dẫn exponential backoff, jitter và số lần thử tối đa.

### 5.3. Deadline và thời gian chờ hữu ích

Mỗi công việc nên có deadline hoặc thời gian tối đa còn giá trị. Một message cần hoàn tất trong 2 phút không nên nằm trong queue 20 phút rồi mới xử lý.

Khi nhận công việc, có thể lưu created_at, deadline_at và loại ưu tiên. Consumer kiểm tra deadline trước khi bắt đầu và trước các bước tốn tài nguyên. Nếu công việc đã hết hạn, xử lý theo chính sách: bỏ an toàn, đánh dấu expired, chuyển sang DLQ hoặc yêu cầu upstream tạo lại.

Không tự bỏ message có side effect hoặc nghĩa vụ pháp lý. Cần có trạng thái cuối cùng và audit để producer/client biết công việc đã expired hay chưa.

### 5.4. Không giữ request chờ vô hạn

Một API có thể chờ queue có slot, nhưng thời gian chờ cần ngắn hơn deadline tổng. Nếu client timeout sau 5 giây còn server giữ request 60 giây, server vẫn tiêu thụ connection và worker cho một request mà client đã bỏ.

Dùng async wait, cancellation propagation và deadline. Khi client hủy, chỉ hủy công việc nếu semantics nghiệp vụ cho phép; không hủy một giao dịch đã commit hoặc một tác vụ cần hoàn tất để giữ consistency.

## 6. Load shedding và bảo vệ luồng quan trọng

Khi giảm tốc, pause hoặc autoscaling không đủ, hệ thống cần quyết định công việc nào được ưu tiên và công việc nào có thể trì hoãn hoặc từ chối.

### 6.1. Phân loại theo ưu tiên

Ví dụ với hệ thống thương mại điện tử:

| Nhóm công việc | Mức ưu tiên tham khảo | Chính sách khi quá tải |
|---|---|---|
| Xác nhận giao dịch hoặc ghi nhận đơn | Critical | Bảo vệ capacity; từ chối sớm nếu không thể xử lý an toàn |
| Đồng bộ tồn kho ảnh hưởng khả năng bán | High | Giữ throughput tối thiểu, theo dõi age chặt |
| Gửi email thông báo | Normal | Có thể trì hoãn trong giới hạn nghiệp vụ |
| Tạo báo cáo và export | Low | Pause, giảm concurrency hoặc từ chối job mới |
| Rebuild cache không cấp thiết | Low | Tạm dừng để nhường capacity |

Không để công việc low-priority chiếm toàn bộ worker hoặc connection cần cho giao dịch. Có thể dùng queue riêng, worker pool riêng, weighted fair scheduling hoặc quota theo priority.

### 6.2. Fairness và tránh starvation

Nếu chỉ xử lý priority cao, công việc ưu tiên thấp có thể không bao giờ được thực hiện. Chính sách fairness có thể dùng:

- Weighted fair queue.
- Quota tối thiểu cho từng nhóm.
- Aging: tăng ưu tiên khi công việc chờ lâu.
- Giới hạn tối đa cho một tenant hoặc producer.
- Round-robin giữa partition hoặc nhóm công việc.

Chọn chính sách theo yêu cầu nghiệp vụ. Công việc có deadline ngắn có thể cần ưu tiên theo earliest deadline first; workload theo tenant có thể cần fair share để một khách hàng không chiếm hết capacity.

### 6.3. Shed work có kiểm soát

Load shedding có thể:

- Từ chối job mới thuộc nhóm không thiết yếu.
- Bỏ event có thể tái tạo hoặc không còn giá trị sau deadline.
- Giảm tần suất cập nhật phụ trợ.
- Tạm dừng batch, export hoặc enrichment.
- Giảm số bản sao hoặc bước xử lý không thiết yếu nếu nghiệp vụ cho phép.

Mọi loại công việc bị shed cần có metric, log/audit và chính sách phục hồi. Không âm thầm drop message rồi báo producer thành công. Với message đã được nhận bền vững, phải có trạng thái kết thúc, DLQ hoặc cơ chế bù trừ.

## 7. Retry, timeout và circuit breaker trong pipeline bất đồng bộ

Retry giúp vượt qua lỗi tạm thời nhưng có thể khuếch đại quá tải. Khi consumer chậm vì dependency, retry không kiểm soát làm tăng số lần gọi, giữ worker và kéo dài queue.

### 7.1. Retry có giới hạn

Chính sách retry cần xác định:

- Loại lỗi nào được retry.
- Số lần thử tối đa.
- Exponential backoff và jitter.
- Deadline tổng.
- Idempotency key hoặc cách chống xử lý trùng.
- Nơi chuyển message khi hết retry.

Không retry lỗi vĩnh viễn như schema không hợp lệ hoặc quyền bị từ chối cho đến vô hạn. Những message này cần được quarantine hoặc chuyển DLQ để điều tra.

### 7.2. Backoff và jitter

Exponential backoff tăng khoảng chờ sau mỗi lần thất bại:

~~~text
delay_n = min(max_delay, base_delay x 2^n) + jitter
~~~

Jitter phân tán thời điểm retry để nhiều consumer không cùng gửi lại một lúc. Cần giới hạn tổng thời gian retry để message không vượt deadline.

### 7.3. Circuit breaker

Circuit breaker ngăn consumer tiếp tục gọi dependency đang lỗi hoặc chậm vượt ngưỡng. Khi breaker mở, consumer có thể pause, defer message hoặc chuyển sang fallback theo nghiệp vụ. Khi dependency phục hồi, breaker cho phép một số probe request để xác nhận trước khi mở lại hoàn toàn.

Breaker không thay thế backpressure: nó chặn hoặc giới hạn lời gọi downstream, còn backlog và tốc độ producer vẫn cần được quản lý. Nếu breaker mở mà producer vẫn phát message vô hạn, queue sẽ tiếp tục tăng.

### 7.4. Dead-letter queue và poison message

Message thất bại lặp lại có thể chuyển sang dead-letter queue sau số lần thử tối đa. DLQ giúp tách message lỗi khỏi luồng chính, nhưng cũng cần owner, alert, retention và quy trình replay.

Trước khi replay DLQ, phải xác định nguyên nhân gốc đã được sửa, schema tương thích, message còn giá trị và thao tác có idempotent. Replay hàng loạt không kiểm soát có thể tạo một burst mới.

## 8. Scaling consumer và giới hạn của autoscaling

Autoscaling có thể tăng năng lực xử lý khi backlog tăng, nhưng chỉ hiệu quả khi còn tài nguyên và downstream chịu được tải thêm.

### 8.1. Tín hiệu autoscaling

Có thể dùng:

- Consumer lag hoặc queue depth.
- Oldest message age.
- Arrival/completion rate.
- CPU/memory của consumer.
- Processing latency.
- Số message in-flight và thời gian chờ slot.

CPU thấp không có nghĩa consumer còn capacity nếu đang chờ database hoặc bị giới hạn concurrency. Ngược lại, queue depth cao có thể do một đợt burst vừa kết thúc; tăng consumer quá nhanh có thể tạo tải đột ngột lên downstream.

### 8.2. Giới hạn scale

Đặt min/max replica, scale-up rate, scale-down stabilization và quota. Tính capacity tổng khi max replica hoạt động:

~~~text
Maximum downstream concurrency =
    max consumer replicas x per-instance concurrency
~~~

Nếu database chỉ chịu 200 query đồng thời, không cấu hình 20 consumer instance với 30 query mỗi instance. Cần giới hạn tổng hoặc phân bổ pool theo capacity database.

### 8.3. Partition và parallelism

Với broker partitioned, số partition có thể giới hạn parallelism của một consumer group. Thêm instance vượt số partition có thể không tăng throughput. Thay đổi partition count có thể ảnh hưởng ordering hoặc key distribution; cần đánh giá trước.

Một key nóng có thể làm một partition có lag cao trong khi các partition khác gần như rảnh. Tăng consumer instance không giải quyết được nếu partition đó vẫn chỉ được xử lý tuần tự. Cần xem xét key design, partitioning và khả năng chia nhỏ công việc.

### 8.4. Scale down an toàn

Khi giảm consumer, cần drain công việc in-flight, dừng nhận message mới và hoàn tất hoặc release lease đúng cách. Không kill process ngay khi còn message chưa acknowledge nếu có thể tránh. Kiểm tra shutdown timeout, visibility timeout và rebalance behavior.

## 9. Backpressure và bảo đảm xử lý message

Điều tiết tải không được phá vỡ semantics của message. Khi từ chối, pause hoặc retry, hệ thống vẫn cần xác định message đã được nhận, xử lý hay commit đến đâu.

### 9.1. Acknowledge sau khi xử lý đúng thời điểm

Nếu consumer acknowledge trước khi side effect được lưu bền vững, crash sau đó có thể làm mất công việc. Nếu acknowledge quá muộn hoặc không đúng, message có thể được giao lại và tạo xử lý trùng.

Chọn ack semantics theo broker và nghiệp vụ. Với at-least-once delivery, consumer cần idempotency hoặc deduplication. Với transaction giữa message và database, cân nhắc transactional outbox/inbox hoặc cơ chế transaction được broker hỗ trợ.

### 9.2. Idempotency

Một message có thể được giao lại do timeout, rebalance, consumer crash hoặc ack thất bại. Dùng event ID hoặc idempotency key để bảo đảm xử lý lặp không tạo side effect trùng.

Ví dụ, một payment capture không được thực hiện hai lần chỉ vì consumer không nhận được acknowledgement. Idempotency record cần được lưu bền vững và có retention đủ dài so với thời gian retry/replay.

### 9.3. Ordering

Nếu thứ tự message quan trọng, backpressure và retry có thể làm message sau vượt message trước hoặc giữ một partition bị chặn. Xác định ordering scope: toàn hệ thống, theo entity/key hay không cần thứ tự.

Chỉ giữ thứ tự trong phạm vi cần thiết. Ordering toàn cục thường làm giảm throughput và tăng head-of-line blocking. Với key cụ thể, bảo đảm message cùng key đi vào partition hoặc lane có thứ tự và xử lý retry không làm sai trạng thái.

### 9.4. Message hết hạn

Một message có thể mất giá trị sau deadline, ví dụ refresh UI, thông báo trạng thái tạm thời hoặc cập nhật cache có thể tái tạo. Có thể đặt TTL/expiry để broker loại message quá cũ, nhưng phải phân biệt với giao dịch hoặc sự kiện audit không được phép mất.

Khi message hết hạn, ghi nhận số lượng, loại công việc và lý do; thông báo cho owner nếu vượt ngưỡng. Không dùng TTL queue như cách che backlog quá lớn mà không có quyết định nghiệp vụ.

## 10. Ví dụ triển khai backpressure

### 10.1. Producer chỉ gửi khi còn capacity

Pseudocode minh họa một producer có semaphore giới hạn số lần gửi đang chờ:

~~~text
onRequest(command):
    if command.deadline has passed:
        return EXPIRED

    permit = admission.acquire(timeout = 50 ms)
    if permit unavailable:
        return OVERLOADED with retry guidance

    try:
        result = broker.publish(command, deadline = command.deadline)
        if result is durable:
            return ACCEPTED with job_id
        else:
            return TEMPORARILY_UNAVAILABLE
    finally:
        admission.release(permit)
~~~

Ví dụ này giới hạn số lần publish đang diễn ra. Trong hệ thống thật, cần phân biệt permit của request API với slot consumer; giới hạn publish không thay thế queue capacity hoặc downstream concurrency.

### 10.2. Consumer điều chỉnh số message in-flight

~~~text
while running:
    if downstream_is_healthy and queue_age < target:
        demand = min(free_worker_slots, configured_batch_limit)
        messages = broker.fetch(demand)
    else:
        broker.pause_fetch()
        wait_with_deadline_and_jitter()
        continue

    for message in messages:
        if message.deadline has passed:
            mark_expired_or_route_by_policy(message)
            acknowledge_if_terminal()
            continue

        process_with_timeout_and_idempotency(message)
        acknowledge_only_after_durable_completion()
~~~

Pseudocode mô tả ý tưởng; broker thật có thể dùng poll, credit, lease, visibility timeout hoặc pause/resume API khác nhau. Phải xử lý shutdown, rebalance, cancellation và message đã fetch nhưng chưa xử lý.

### 10.3. Ví dụ cấu hình chính sách

~~~yaml
async_pipeline:
  name: order-notifications
  queue:
    max_messages: 50000
    max_bytes: 268435456
    target_oldest_age_seconds: 30
  consumer:
    min_replicas: 2
    max_replicas: 12
    max_in_flight_per_instance: 40
    batch_size: 20
    processing_timeout_seconds: 10
  admission:
    max_pending_publish_requests: 200
    wait_timeout_ms: 50
    overload_response: 503
  retry:
    max_attempts: 5
    base_delay_ms: 500
    max_delay_seconds: 60
    jitter: true
    dead_letter_after_max_attempts: true
  protection:
    pause_when_oldest_age_seconds: 60
    resume_when_oldest_age_seconds: 20
    downstream_concurrency_limit: 100
  ownership:
    service_owner: order-platform
    operations_oncall: messaging-oncall
~~~

Đây là cấu hình minh họa, không phải schema của một broker cụ thể. Giá trị queue, concurrency và timeout phải được tính từ workload, kích thước message, capacity dependency, deadline và số replica tối đa. Ngưỡng pause/resume có hysteresis để tránh dao động liên tục; cần xác định thêm cách hệ thống xử lý khi metric bị thiếu hoặc stale.

## 11. Ví dụ thực tế: consumer xử lý đơn hàng bị chậm

Giả sử checkout phát 1.800 order event/giây trong một đợt khuyến mãi. Consumer inventory xử lý ổn định 1.200 event/giây. Payment consumer phụ thuộc một provider đang tăng latency; consumer này giảm xuống còn 600 event/giây. Notification có thể xử lý chậm hơn vì không ảnh hưởng trực tiếp đến xác nhận giao dịch.

**Phát hiện:** queue depth và oldest message age tăng; completion rate thấp hơn arrival rate; payment timeout và retry tăng. Dashboard hiển thị riêng từng consumer group, partition, dependency và priority.

**Giới hạn tải:** admission control ở checkout kiểm tra capacity trước khi nhận thêm các công việc không thiết yếu. Producer nhận 503 hoặc 429 với retry guidance khi vượt giới hạn; các giao dịch đã được chấp nhận bền vững vẫn có job ID để theo dõi.

**Bảo vệ dependency:** payment consumer mở circuit breaker khi provider lỗi, giảm fetch và giới hạn số request in-flight. Retry dùng backoff và jitter, chỉ áp dụng cho lỗi tạm thời. Không tăng consumer replica vô hạn vì provider đang là điểm nghẽn.

**Ưu tiên:** inventory và order state được giữ capacity tối thiểu; notification và report job được trì hoãn. Fairness quota bảo đảm một tenant không chiếm toàn bộ queue.

**Phục hồi:** khi provider ổn định, consumer resume từng bước, tăng concurrency theo headroom và theo dõi oldest age. DLQ được xử lý riêng sau khi nguyên nhân message lỗi được khắc phục. Queue chỉ được coi là bình thường khi age, lag, completion rate và error rate trở lại mục tiêu.

Ví dụ này cho thấy backpressure cần điều phối producer, broker, consumer và dependency. Chỉ tăng số consumer khi dependency đã có capacity có thể làm sự cố nặng hơn.

## 12. Quan sát và cảnh báo backpressure

Backpressure cần telemetry riêng để đội vận hành biết hệ thống đang điều tiết vì lý do gì và người dùng hoặc nghiệp vụ có bị ảnh hưởng không.

### 12.1. Metric cần theo dõi

| Nhóm | Metric | Câu hỏi vận hành |
|---|---|---|
| Inflow | Producer arrival rate, publish success/reject | Tải đến có tăng bất thường không? |
| Queue | Depth, bytes, utilization, oldest age | Backlog có nằm trong giới hạn và deadline không? |
| Consumer | Completion rate, processing latency, in-flight count | Consumer có theo kịp và còn slot không? |
| Lag | Consumer lag theo group/partition | Điểm nghẽn nằm ở consumer nào hoặc partition nào? |
| Retry | Retry rate, attempt distribution, DLQ count | Lỗi tạm thời có bị khuếch đại thành retry storm không? |
| Dependency | Latency, timeout, connection pool, quota | Consumer chậm do downstream nào? |
| Admission | Accepted, delayed, rejected, overload response | Hệ thống đang từ chối bao nhiêu công việc? |
| Fairness | Queue/throughput theo tenant và priority | Một nhóm có chiếm capacity hoặc bị starvation không? |
| Recovery | Drain rate, estimated drain time, backlog age | Sau khi tải giảm, cần bao lâu để trở lại bình thường? |

Theo dõi cả số lượng và byte. Message payload có kích thước biến động lớn có thể làm memory hoặc disk đầy dù queue depth chưa chạm ngưỡng.

### 12.2. Cảnh báo theo ảnh hưởng và thời hạn

Alert nên phản ánh:

- Oldest message age sắp vượt SLA hoặc deadline nghiệp vụ.
- Arrival rate cao hơn completion rate kéo dài.
- Queue bytes hoặc utilization gần giới hạn.
- Consumer lag tăng liên tục ở partition/group quan trọng.
- Tỷ lệ reject hoặc delayed job tăng ảnh hưởng đến người dùng.
- Retry/DLQ tăng và tiến độ xử lý không cải thiện.
- Dependency saturation khiến consumer phải giảm tốc.
- Estimated drain time vượt thời gian phục hồi chấp nhận được.

Queue depth cao tự nó chưa chắc cần page nếu backlog đang giảm và age còn thấp. Ngược lại, queue depth nhỏ nhưng message quan trọng đã chờ quá deadline vẫn có thể là sự cố nghiêm trọng.

### 12.3. Dashboard theo pipeline và priority

Dashboard nên hiển thị arrival/completion rate, queue age, lag, in-flight, retry và DLQ theo consumer group, partition, tenant class và priority. Có thể thêm dự báo thời gian tới queue full dựa trên tốc độ tăng hiện tại, nhưng phải hiển thị giả định và độ tin cậy.

Tránh label có cardinality cao như message ID. Dùng trace/correlation ID trong log hoặc trace để điều tra một công việc cụ thể.

## 13. Runbook khi backlog vượt ngưỡng

Runbook cần giúp on-call xác định điểm nghẽn, giới hạn tải và khôi phục backlog theo thứ tự an toàn.

### Bước 1: Xác định phạm vi

Xác định queue, consumer group, partition, priority, tenant và thời điểm bắt đầu. Kiểm tra oldest age, arrival rate, completion rate, queue bytes và số message in-flight.

### Bước 2: Tìm bottleneck

So sánh processing latency và dependency latency. Kiểm tra CPU/memory, worker pool, connection pool, broker throttling, partition skew, retry và DLQ. Không giả định consumer thiếu replica nếu dependency đang bão hòa.

### Bước 3: Bảo vệ luồng quan trọng

Giảm hoặc dừng job low-priority, áp dụng quota hoặc rate limit, pause nhóm consumer không thiết yếu và dành capacity cho luồng critical. Nếu API đang nhận quá nhiều request, bật admission control theo chính sách đã duyệt.

### Bước 4: Giảm áp lực lên dependency

Giảm concurrency, mở circuit breaker hoặc tăng backoff. Không tăng retry hoặc worker count nếu downstream chưa phục hồi. Xác minh thay đổi không tạo lỗi dữ liệu hoặc vi phạm ordering.

### Bước 5: Khôi phục consumer

Sửa dependency, quota, credential, config hoặc consumer bug. Resume một nhóm nhỏ trước, xác nhận completion rate và error rate, rồi mới mở rộng.

### Bước 6: Drain backlog có kiểm soát

Ước lượng thời gian drain, giữ giới hạn downstream, theo dõi oldest age và deadline. Xử lý message expired, duplicate hoặc DLQ theo chính sách nghiệp vụ. Không chạy replay toàn bộ cùng lúc.

### Bước 7: Xác minh và đóng incident

Chỉ đóng khi queue age và lag về mục tiêu, completion rate ổn định, retry/DLQ được kiểm soát, luồng người dùng phục hồi và không còn message quan trọng bị bỏ sót. Ghi nhận nguyên nhân, tác động, quyết định shedding và action ngăn tái diễn.

## 14. Kiểm thử backpressure trước production

Không thể chứng minh backpressure chỉ bằng việc queue có giới hạn. Cần tạo tải lớn hơn năng lực xử lý và xác minh tín hiệu được truyền về upstream, tài nguyên không tăng vô hạn và hệ thống phục hồi được.

### 14.1. Kịch bản kiểm thử

| Kịch bản | Cách tạo | Điều cần xác minh |
|---|---|---|
| Burst ngắn | Tăng producer rate trong một khoảng ngắn | Queue hấp thụ burst và drain trong thời gian mục tiêu |
| Sustained overload | Duy trì arrival rate lớn hơn completion rate | Backpressure/admission control kích hoạt trước khi queue đầy |
| Consumer slowdown | Tăng processing latency hoặc giảm worker | Producer giảm tốc hoặc request bị từ chối có kiểm soát |
| Dependency outage | Làm dependency chậm/lỗi trong môi trường thử | Circuit breaker, timeout và retry không tạo storm |
| Queue full | Giới hạn queue capacity | Hệ thống trả trạng thái rõ, không mất message đã xác nhận |
| Hot partition | Tạo key phân bố lệch | Phát hiện skew, không giả định scale replica luôn tăng throughput |
| Poison message | Đưa message không hợp lệ | Retry hữu hạn, DLQ và luồng chính tiếp tục |
| Consumer restart/rebalance | Restart một nhóm consumer | Message không mất, duplicate được xử lý idempotent |
| Recovery replay | Khôi phục consumer sau backlog lớn | Replay có rate limit, downstream không bị quá tải lần hai |
| Multi-tenant burst | Một tenant tạo tải cao | Quota/fairness bảo vệ tenant khác và luồng critical |

Thử nghiệm phải có phạm vi, ngưỡng dừng và dữ liệu thử. Không tạo tải hoặc làm hỏng dependency production nếu chưa có phê duyệt và cơ chế bảo vệ.

### 14.2. Tiêu chí chấp nhận

- Queue và buffer có giới hạn theo count/bytes.
- Khi arrival rate vượt completion rate, hệ thống phát hiện xu hướng và điều tiết trước khi cạn tài nguyên.
- Producer nhận phản hồi rõ ràng khi bị delay hoặc reject.
- In-flight work, ack và retry tuân theo semantics đã định.
- Dependency không bị quá tải do consumer scale hoặc retry.
- Luồng critical giữ được capacity tối thiểu.
- Công việc low-priority có chính sách defer/shedding và không bị mất âm thầm.
- Queue age, lag, retry, DLQ và reject có dashboard/alert.
- Backlog có thể drain trong thời gian đã cam kết sau khi tải giảm.
- Runbook và owner có thể xử lý pause, resume, replay và DLQ.

## 15. Bằng chứng trong Operational Readiness Review

ORR cần xác minh backpressure được thiết kế theo capacity và yêu cầu nghiệp vụ, không chỉ dựa trên mặc định của broker.

| Hạng mục | Bằng chứng cần xem | Câu hỏi readiness |
|---|---|---|
| Workload model | Arrival rate, burst, payload size, processing time | Đã hiểu tải bình thường, peak và sustained chưa? |
| Capacity | Completion rate, consumer concurrency, dependency quota | Năng lực xử lý có được tính theo tổng replica tối đa không? |
| Queue limits | Max messages/bytes, retention, age target | Queue có giới hạn và không giữ công việc quá deadline không? |
| Backpressure path | Pull/credit, pause, throttle hoặc admission control | Tín hiệu downstream có đến được điểm tạo tải không? |
| Rejection semantics | HTTP response, retry guidance, accepted/durable contract | Client biết khi nào công việc đã được nhận không? |
| Retry/DLQ | Max attempts, backoff, jitter, poison-message handling | Retry có hữu hạn và replay có kiểm soát không? |
| Fairness | Priority, tenant quota, scheduling policy | Một nhóm có thể chiếm hoặc bị bỏ đói capacity không? |
| Dependency protection | Timeout, circuit breaker, concurrency limit | Consumer có bảo vệ dependency khi chậm không? |
| Observability | Queue age, lag, rate, bytes, in-flight, DLQ, drain time | On-call có nhận ra điểm nghẽn và mức ảnh hưởng không? |
| Recovery | Pause/resume, drain, replay và runbook | Có khôi phục backlog mà không gây overload lần hai không? |
| Testing | Burst, overload, outage, queue-full và recovery test | Hành vi điều tiết đã được chứng minh chưa? |
| Ownership | Service owner, messaging owner, dependency owner, on-call | Ai quyết định shedding, pause và thay đổi quota? |

### Checklist readiness

- [ ] Đã xác định producer, consumer, broker và dependency theo từng luồng.
- [ ] Có workload model cho tải bình thường, peak và sustained.
- [ ] Đã đo arrival rate, completion rate, processing latency và payload size.
- [ ] Queue có giới hạn count/bytes và target oldest age.
- [ ] Có admission control hoặc cơ chế producer/consumer flow control.
- [ ] Có giới hạn concurrency tổng phù hợp với dependency capacity.
- [ ] API phân biệt accepted, delayed, rejected và trạng thái công việc.
- [ ] Client retry có backoff, jitter, deadline và giới hạn số lần thử.
- [ ] Có DLQ, poison-message policy và quy trình replay.
- [ ] Priority, tenant quota và fairness được định nghĩa.
- [ ] Có chính sách hết hạn công việc và xử lý message quá deadline.
- [ ] Metric/alert theo dõi queue age, lag, rate, bytes, retry, DLQ và drain time.
- [ ] Đã thử sustained overload, dependency slowdown và queue full.
- [ ] Đã thử pause/resume, consumer restart và recovery replay.
- [ ] Runbook, owner và escalation cho backlog vượt ngưỡng đã rõ.

Nếu chưa chứng minh được hệ thống có thể từ chối hoặc giảm tải khi consumer chậm, cần ghi nhận đây là rủi ro readiness. Queue lớn hoặc autoscaling không phải bằng chứng thay thế cho backpressure.

## 16. Những sai lầm thường gặp

- **Tăng queue vô hạn:** trì hoãn lỗi và làm cạn memory/disk. Đặt giới hạn count/bytes và oldest age.
- **Chỉ nhìn queue depth:** bỏ sót message cũ, payload lớn hoặc một partition bị nghẽn. Theo dõi age, bytes và lag theo group/partition.
- **Scale consumer vô hạn:** có thể làm database hoặc provider quá tải. Giới hạn concurrency theo downstream capacity.
- **Retry ngay lập tức:** tạo retry storm khi dependency đang lỗi. Dùng backoff, jitter và max attempts.
- **Ack trước khi xử lý bền vững:** có thể mất công việc khi consumer crash. Ack theo semantics và idempotency.
- **Giữ request chờ vô hạn:** tiêu thụ connection và worker dù client đã timeout. Dùng deadline và bounded wait.
- **Từ chối mà không hướng dẫn retry:** client có thể retry đồng loạt hoặc bỏ mất công việc. Trả lỗi và retry guidance rõ.
- **Load shed không có audit:** công việc bị bỏ nhưng không ai biết. Ghi nhận, phân loại và thông báo owner.
- **Ưu tiên cao tuyệt đối:** low-priority có thể starvation. Dùng fairness, quota tối thiểu hoặc aging.
- **Pause consumer nhưng không điều tiết producer:** backlog tiếp tục tăng trong broker. Kết hợp admission control hoặc producer throttling.
- **Không tính partition skew:** thêm replica nhưng hot partition vẫn không tăng throughput. Đo lag theo partition và xem lại key design.
- **Replay backlog toàn bộ ngay:** tạo overload lần hai. Drain theo batch và giữ downstream limit.
- **Coi autoscaling là backpressure:** scale chỉ thêm capacity khi còn tài nguyên; nó không quyết định tải nào nên nhận hoặc từ chối.
- **Không định nghĩa deadline:** công việc hết giá trị vẫn được xử lý, chiếm capacity. Đặt expiry theo nghiệp vụ và có trạng thái cuối.

Backpressure hiệu quả khi hệ thống đo được chênh lệch giữa tải đến và năng lực xử lý, giữ queue trong giới hạn, truyền tín hiệu điều tiết về upstream và bảo vệ các dependency dùng chung. Khi admission control, bounded queue, concurrency limit, retry có giới hạn, fairness và load shedding phối hợp theo deadline nghiệp vụ, dịch vụ có thể hấp thụ burst mà không biến quá tải thành backlog vô hạn. Bằng chứng từ kiểm thử overload, dashboard, runbook và owner giúp ORR xác nhận rằng pipeline bất đồng bộ có thể vận hành và phục hồi an toàn khi consumer không theo kịp.
