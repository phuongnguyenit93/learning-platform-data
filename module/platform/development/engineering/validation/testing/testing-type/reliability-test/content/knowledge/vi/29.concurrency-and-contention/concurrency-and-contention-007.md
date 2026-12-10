# Giới hạn hàng đợi để tránh tích lũy vô hạn

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), hàng đợi giúp tách tốc độ tiếp nhận công việc khỏi tốc độ xử lý. Tuy nhiên, nếu hệ thống nhận công việc nhanh hơn năng lực xử lý trong thời gian dài mà không giới hạn số lượng hoặc dung lượng, backlog sẽ tăng liên tục. Hàng đợi có thể chiếm hết bộ nhớ, dung lượng đĩa, connection, thread hoặc quota; độ trễ tăng đến mức request hết hạn; công việc cũ không còn giá trị vẫn tiếp tục được xử lý; và một dependency chậm có thể kéo sập các thành phần khác.

Bài học này hướng dẫn cách thiết kế, cấu hình và kiểm thử hàng đợi có giới hạn. Trọng tâm là xác định capacity theo năng lực và thời hạn nghiệp vụ, kiểm soát admission, áp dụng backpressure và load shedding, quản lý concurrency, retry và dead-letter, theo dõi tuổi công việc, rồi kiểm chứng hệ thống giữ được giới hạn tài nguyên và phục hồi backlog sau khi quá tải kết thúc.

Sau bài học, bạn có thể:

- Giải thích vì sao queue không giới hạn biến quá tải tạm thời thành sự cố kéo dài.
- Phân biệt queue depth, queue age, arrival rate, service rate và thời gian chờ.
- Ước lượng capacity dựa trên năng lực xử lý, bộ nhớ, thời hạn nghiệp vụ và burst.
- Thiết kế bounded queue cho request đồng bộ, worker pool và message broker.
- Chọn chính sách khi queue đầy: block, reject, shed, persist, defer hoặc degrade.
- Áp dụng backpressure, admission control, rate limit và concurrency limit.
- Kiểm soát retry, delayed message, dead-letter queue và công việc hết hạn.
- Bảo đảm công bằng giữa tenant, nhóm ưu tiên và loại công việc.
- Thiết kế fault injection cho consumer chậm, dependency lỗi và burst traffic.
- Đo SLI/SLO, backlog recovery, tài nguyên và bằng chứng phục hồi.

## 1. Vì sao hàng đợi cần giới hạn?

Hàng đợi lưu công việc đang chờ được xử lý. Nó có thể xuất hiện trong bộ nhớ của ứng dụng, thread pool, connection pool, message broker, scheduler, database, API gateway hoặc dịch vụ cloud. Dù được triển khai ở đâu, queue đều có một giới hạn vật lý: bộ nhớ, dung lượng lưu trữ, số connection, số thread, thời gian chờ hoặc thời hạn nghiệp vụ.

Nếu tốc độ đến lớn hơn tốc độ xử lý, backlog tăng. Một queue không giới hạn chỉ trì hoãn thời điểm lỗi xuất hiện. Thay vì từ chối sớm một phần request, hệ thống giữ lại tất cả cho đến khi tài nguyên cạn hoặc công việc không còn hữu ích.

Ví dụ, một dịch vụ xử lý hóa đơn nhận 800 tác vụ mỗi giây nhưng worker chỉ hoàn tất 500 tác vụ mỗi giây. Backlog tăng trung bình 300 tác vụ mỗi giây. Sau 10 phút, hàng đợi đã tích lũy khoảng 180.000 tác vụ, chưa tính burst hoặc retry. Nếu mỗi tác vụ giữ 8 KB metadata và payload trong bộ nhớ, queue có thể chiếm hơn 1,4 GB trước khi tính overhead của object, reference và runtime. Nếu queue được lưu trên đĩa, nó vẫn có thể làm đầy volume, tăng I/O và kéo dài thời gian phục hồi.

Queue dài cũng tạo ra độ trễ. Một request có thể được chấp nhận thành công nhưng phải chờ hàng giờ trước khi xử lý. Nếu deadline của công việc chỉ là vài phút, việc giữ nó trong queue không mang lại giá trị. Khi công việc cũ cuối cùng được chạy, kết quả có thể đã lỗi thời hoặc gây side effect không còn phù hợp.

### 1.1 Hệ quả của queue không giới hạn

- **Memory exhaustion:** object, payload và metadata tích lũy đến khi heap hoặc memory limit cạn.
- **Disk exhaustion:** persistent queue, log, retry topic hoặc spool file chiếm hết dung lượng.
- **Latency tăng:** công việc mới phải chờ sau backlog cũ.
- **Timeout amplification:** client timeout rồi gửi lại, tạo thêm công việc trong khi bản gốc vẫn còn.
- **Retry storm:** nhiều tác vụ thất bại được đưa lại queue cùng lúc.
- **Resource starvation:** công việc nền chiếm thread, connection hoặc I/O của request quan trọng.
- **Deadline violation:** công việc được xử lý sau khi đã hết hạn.
- **Recovery kéo dài:** sau sự cố, backlog lớn cần nhiều giờ để drain.
- **Failure propagation:** một dependency chậm khiến queue của service gọi nó tăng, rồi làm cạn tài nguyên ở các service khác.
- **Data retention risk:** message tồn quá lâu, vượt retention hoặc bị xóa trước khi xử lý.

Một queue có giới hạn tạo ra điểm kiểm soát rõ ràng. Khi đạt ngưỡng, hệ thống có thể từ chối, trì hoãn, giảm tốc, chuyển sang chế độ suy giảm hoặc yêu cầu upstream giảm tải. Hành vi phải được thiết kế theo ý nghĩa nghiệp vụ của công việc.

## 2. Các đại lượng cần hiểu trước khi đặt capacity

Không thể chọn queue capacity chỉ bằng một con số tùy ý. Cần hiểu tốc độ đến, tốc độ xử lý, độ dài queue, thời gian chờ, concurrency và kích thước công việc.

### 2.1 Arrival rate và service rate

- **Arrival rate (λ):** số công việc đến trong một đơn vị thời gian.
- **Service rate (μ):** số công việc hệ thống xử lý hoàn tất trong một đơn vị thời gian.
- **Queue depth:** số công việc đang chờ.
- **In-flight work:** số công việc đã được lấy khỏi queue và đang xử lý.
- **Queue age:** tuổi của công việc cũ nhất hoặc thời gian một công việc đã chờ.
- **Wait time:** thời gian từ lúc được nhận vào queue đến lúc bắt đầu xử lý.
- **Completion latency:** tổng thời gian từ lúc tiếp nhận đến lúc hoàn tất.

Nếu λ lớn hơn μ trong một khoảng thời gian đủ dài, queue tăng. Nếu λ nhỏ hơn μ, hệ thống có thể drain backlog, nhưng chỉ khi còn capacity và không có retry/burst khác.

Với một worker xử lý trung bình 20 tác vụ mỗi giây, 10 worker có năng lực lý thuyết khoảng 200 tác vụ mỗi giây. Năng lực thực tế có thể thấp hơn do contention, dependency, lock, GC, network hoặc giới hạn quota. Cần đo throughput ở tải đại diện thay vì nhân số worker theo lý thuyết.

### 2.2 Little’s Law

Trong hệ thống ổn định, Little’s Law mô tả quan hệ:

\[
L = \lambda W
\]

Trong đó:

- L là số công việc trung bình trong hệ thống;
- λ là arrival rate trung bình;
- W là thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu hệ thống tiếp nhận 100 công việc mỗi giây và thời gian từ lúc vào queue đến khi hoàn tất trung bình là 3 giây, số công việc trung bình trong hệ thống xấp xỉ 300.

Little’s Law hữu ích để kiểm tra tính hợp lý giữa throughput, queue size và latency. Nó không tự xác định capacity an toàn khi hệ thống quá tải, phân bố service time lệch hoặc công việc bị retry. Hãy dùng số liệu thực tế và xem cả percentile, không chỉ giá trị trung bình.

### 2.3 Queue depth không đủ để đánh giá

Hai queue có cùng 10.000 message có thể mang rủi ro khác nhau:

- Queue A có tác vụ nhẹ, worker xử lý 5.000 message mỗi giây.
- Queue B có tác vụ gọi đối tác, mỗi message mất 2 giây và chỉ có 20 worker.
- Queue C có công việc đã chờ 6 giờ, trong khi deadline nghiệp vụ là 10 phút.

Vì vậy, cần kết hợp depth với oldest age, estimated drain time, message size, service rate, retry count và deadline. Một queue có depth nhỏ nhưng oldest age lớn có thể đang bị kẹt do poison message hoặc partition không được tiêu thụ.

### 2.4 Ước lượng thời gian drain

Nếu backlog có B công việc, tốc độ xử lý hiện tại là μ và tốc độ tiếp tục đến là λ, khi μ lớn hơn λ thì thời gian drain xấp xỉ:

\[
T_{\text{drain}} = \frac{B}{\mu-\lambda}
\]

Ví dụ, backlog có 60.000 công việc, worker xử lý 1.000 công việc mỗi phút và vẫn nhận 400 công việc mỗi phút. Năng lực dành cho backlog chỉ còn 600 công việc mỗi phút, nên thời gian drain xấp xỉ 100 phút.

Nếu λ bằng hoặc lớn hơn μ, backlog không thể giảm. Tăng queue capacity chỉ làm thời gian chờ và tài nguyên cần thiết tăng thêm.

## 3. Chọn loại queue và nơi lưu trữ

Queue có thể nằm trong bộ nhớ hoặc được lưu bền vững. Mỗi lựa chọn có giới hạn và cách phục hồi riêng.

| Loại queue | Ví dụ | Ưu điểm | Rủi ro cần kiểm thử |
|---|---|---|---|
| In-memory queue | BlockingQueue, channel, executor queue | Độ trễ thấp, đơn giản | Mất khi process restart, chiếm heap |
| Persistent broker | Kafka, RabbitMQ, cloud queue | Bền vững, tách producer/consumer | Disk quota, retention, partition và backlog |
| Database-backed queue | Bảng job hoặc outbox | Transaction với dữ liệu nghiệp vụ | Lock contention, index growth, polling load |
| Thread-pool queue | Executor task queue | Điều phối concurrency trong process | Thread starvation, queue memory và task age |
| Gateway/request queue | API gateway, load balancer | Hấp thụ burst ngắn | Giữ request lâu, timeout và connection exhaustion |
| Delayed/retry queue | Scheduled message, retry topic | Tách retry khỏi luồng chính | Retry storm và message hết hạn |

Không có một loại queue tốt nhất cho mọi công việc. Chọn theo yêu cầu durability, latency, ordering, throughput, replay, deadline và cách xử lý khi đầy.

### 3.1 In-memory queue

In-memory queue phù hợp với công việc ngắn hạn và có thể mất khi process restart, hoặc khi dữ liệu nguồn có thể tái tạo. Phải giới hạn capacity theo memory budget. Cần tính cả payload, object overhead, reference, queue node và dữ liệu giữ bởi task đang chạy.

Nếu queue lưu object lớn, nên lưu ID hoặc reference đến payload bền vững thay vì giữ toàn bộ payload trong heap. Tuy nhiên, reference phải còn hợp lệ và dữ liệu nguồn phải được giữ đủ lâu.

### 3.2 Persistent message broker

Broker lưu message bền vững nhưng vẫn cần giới hạn:

- dung lượng topic/queue;
- retention theo thời gian hoặc dung lượng;
- số partition và consumer concurrency;
- quota producer;
- message size;
- retry và dead-letter;
- tốc độ replay;
- dung lượng replica và log segment.

Persistent không có nghĩa vô hạn. Nếu producer tiếp tục ghi khi consumer không theo kịp, broker có thể hết disk hoặc retention xóa message cần thiết. Cần có ngưỡng cảnh báo, quota và chính sách producer khi broker gần giới hạn.

### 3.3 Database-backed queue

Một bảng job có thể dùng trạng thái PENDING, RUNNING, COMPLETED và FAILED. Nếu không giới hạn số job hoặc retention, bảng sẽ tăng liên tục. Polling và cập nhật trạng thái có thể gây lock contention và index bloat.

Cần quy định:

- capacity hoặc quota theo tenant/job type;
- thời gian lưu job hoàn tất;
- cleanup/archive policy;
- index phục vụ claim;
- lease timeout cho worker chết;
- số worker và batch size;
- transaction giữa business update và job state;
- cơ chế deduplication.

Không xóa job chưa hoàn tất chỉ để giảm kích thước bảng. Dùng archive và retention theo trạng thái, có thể khôi phục hoặc điều tra khi cần.

## 4. Thiết kế bounded queue

Bounded queue có capacity tối đa xác định. Khi queue đạt capacity, hành vi tiếp nhận mới phải được quy định rõ.

### 4.1 Xác định capacity từ nhiều giới hạn

Capacity cần thỏa các giới hạn:

1. **Memory budget:** tổng memory của queued payload và overhead nằm trong ngân sách.
2. **Storage budget:** persistent backlog không vượt quota hoặc dung lượng dành cho nó.
3. **Deadline:** công việc mới không phải chờ lâu hơn thời hạn nghiệp vụ.
4. **Drain objective:** backlog tối đa có thể được xử lý trong thời gian phục hồi chấp nhận được.
5. **Dependency capacity:** số công việc chờ không được biến thành burst vượt năng lực downstream.
6. **Fairness:** một tenant hoặc job type không chiếm toàn bộ capacity.
7. **Operational headroom:** còn không gian cho retry, recovery và các tác vụ quan trọng.

Capacity nên có ngưỡng cảnh báo thấp hơn giới hạn cứng. Ví dụ, warning ở 70%, admission reduction ở 85% và reject ở 100%. Các ngưỡng này chỉ minh họa; phải dựa trên tốc độ tăng backlog và thời gian cần để phản ứng.

### 4.2 Tính capacity theo bộ nhớ

Một ước lượng ban đầu:

\[
C_{\text{memory}} =
\frac{M_{\text{queue budget}}}
{S_{\text{payload}} + S_{\text{overhead}}}
\]

Trong đó:

- M là memory được dành riêng cho queue;
- S payload là kích thước trung bình hoặc phân vị cao của payload;
- S overhead là chi phí object, reference, metadata và cấu trúc queue.

Ví dụ, ngân sách queue là 256 MiB, payload trung bình 4 KiB và overhead 2 KiB. Capacity lý thuyết khoảng 43.690 item. Trong thực tế cần dùng payload percentile, hệ số an toàn, GC headroom và tải của các thành phần khác. Không nên đặt capacity sát giới hạn lý thuyết.

### 4.3 Tính capacity theo deadline

Nếu worker xử lý μ công việc mỗi giây và có n công việc đang chờ, thời gian chờ trung bình đơn giản có thể ước lượng bằng n/μ khi service time gần đồng nhất và không có nhiều yếu tố khác.

Ví dụ, worker xử lý 200 công việc mỗi giây. Nếu queue có 20.000 công việc, thời gian chờ ước lượng đã khoảng 100 giây. Nếu deadline nghiệp vụ là 30 giây, capacity 20.000 là quá lớn dù bộ nhớ vẫn còn.

Với service time biến thiên, nhiều worker, priority hoặc partition, cần mô phỏng hoặc đo wait time thực tế. Đặt giới hạn sao cho oldest age và p95 queue wait không vượt mục tiêu.

### 4.4 Capacity theo tenant và loại công việc

Một queue toàn cục có thể bị một tenant hoặc loại công việc chiếm hết. Có thể dùng:

- quota theo tenant;
- queue riêng theo priority;
- partition theo key;
- concurrency limit theo job type;
- weighted fair scheduling;
- reserved capacity cho công việc quan trọng;
- quota riêng cho retry và replay.

Quota phải có giới hạn tổng để tổng các tenant không vượt capacity toàn hệ thống. Không chỉ giới hạn từng tenant mà bỏ quên tổng capacity.

## 5. Chính sách khi queue đầy

Queue đầy là một tình huống bình thường cần được thiết kế. Không nên để runtime tự quyết định bằng cách cấp phát thêm memory đến khi process chết.

### 5.1 Các chính sách chính

| Chính sách | Hành vi | Phù hợp khi | Rủi ro |
|---|---|---|---|
| Block producer | Producer chờ đến khi có chỗ | Producer có thể chịu backpressure | Giữ thread/connection, gây head-of-line blocking |
| Reject new work | Từ chối công việc mới | Caller có thể thử lại hoặc báo lỗi | Cần response rõ và retry policy |
| Load shedding | Loại bỏ công việc ít ưu tiên | Giữ năng lực cho critical path | Phải xác định rõ công việc có thể bỏ |
| Defer upstream | Yêu cầu upstream gửi sau | Có cơ chế lịch hoặc retry an toàn | Client có thể retry đồng loạt |
| Persist to bounded storage | Lưu vào vùng bền vững có quota | Công việc cần durability | Vẫn có giới hạn disk và retention |
| Degrade feature | Tắt chức năng phụ | Có thể tiếp tục luồng chính | Cần thông báo đúng trạng thái |
| Coalesce | Gộp nhiều công việc tương đương | Công việc cập nhật trạng thái mới nhất | Không phù hợp với event cần giữ từng lần |

Chọn một chính sách theo ý nghĩa công việc. Ví dụ, không nên drop một lệnh thanh toán đã được chấp nhận; cần lưu bền vững hoặc từ chối trước khi xác nhận accepted. Ngược lại, một tác vụ refresh cache có thể coalesce nhiều yêu cầu thành một lần refresh mới nhất.

### 5.2 Phản hồi khi từ chối

Nếu queue đầy và request không được lưu bền vững, API không được trả thông báo “đã tiếp nhận”. Có thể trả mã overload phù hợp như 429 hoặc 503, kèm Retry-After nếu hệ thống biết thời điểm thử lại hợp lý.

Phản hồi cần phân biệt:

- request chưa được nhận;
- request đã được lưu và đang chờ;
- request đã được xử lý một phần;
- kết quả chưa xác định;
- request bị từ chối do capacity.

Nếu producer timeout sau khi broker đã nhận message, kết quả có thể chưa xác định. Dùng message ID hoặc idempotency key để tra cứu/deduplicate trước khi gửi lại.

### 5.3 Drop oldest, drop newest và coalesce

Một số queue có thể loại bỏ phần tử khi đầy:

- **Drop newest:** từ chối công việc mới, giữ backlog hiện tại.
- **Drop oldest:** bỏ công việc cũ nhất để ưu tiên dữ liệu mới.
- **Drop lowest priority:** bỏ công việc ít quan trọng.
- **Coalesce by key:** giữ một công việc mới nhất cho cùng đối tượng.

Mỗi chính sách có ngữ nghĩa khác nhau. Drop oldest có thể bỏ mất công việc đã được hứa xử lý; drop newest có thể làm dữ liệu mới không được cập nhật; coalesce chỉ an toàn nếu công việc là cập nhật trạng thái có thể gộp, không phải event cần giữ lịch sử.

## 6. Backpressure và admission control

Backpressure giúp upstream giảm tốc khi downstream không đủ năng lực. Admission control quyết định có nhận thêm công việc hay không dựa trên capacity và trạng thái hiện tại.

### 6.1 Backpressure theo tín hiệu downstream

Có thể giảm tốc producer dựa trên:

- queue depth;
- oldest message age;
- consumer lag;
- service rate;
- CPU/memory hoặc connection pool;
- downstream error/timeout rate;
- disk utilization;
- deadline budget.

Không nên chỉ dựa vào depth. Ví dụ, queue depth thấp nhưng consumer đã dừng hoàn toàn; hoặc depth cao nhưng worker có năng lực drain rất lớn. Kết hợp nhiều tín hiệu giúp quyết định chính xác hơn.

### 6.2 Admission control

Admission controller có thể kiểm tra trước khi nhận:

1. Tổng capacity còn đủ không?
2. Tenant/job type có vượt quota không?
3. Công việc còn đủ thời gian để xử lý trước deadline không?
4. Dependency cần thiết có đang mở circuit breaker không?
5. Công việc có thể được lưu bền vững không?
6. Có idempotency key hoặc deduplication phù hợp không?
7. Hệ thống có đang trong chế độ recovery hoặc load shedding không?

Nếu không đạt, từ chối hoặc defer với trạng thái rõ ràng. Đừng nhận một công việc chỉ vì có thể ghi thêm một record nếu không có khả năng xử lý trong thời hạn hợp lý.

### 6.3 Backpressure xuyên nhiều dịch vụ

Trong chuỗi A → B → C, nếu C chậm, B có thể tích lũy queue và A vẫn tiếp tục gửi. B cần truyền tín hiệu giảm tốc hoặc từ chối để A không đẩy thêm công việc.

Nếu mỗi tầng có queue không giới hạn, backlog có thể nhân lên qua toàn chuỗi. Hãy đặt giới hạn tại mỗi ranh giới và định nghĩa ai chịu trách nhiệm retry. Tránh để A, B và C cùng retry độc lập cho một thao tác.

### 6.4 Load shedding

Load shedding loại bỏ hoặc từ chối công việc khi hệ thống vượt ngưỡng. Có thể ưu tiên:

- giữ request tương tác quan trọng;
- tạm ngừng analytics hoặc reporting;
- giảm tần suất refresh;
- bỏ telemetry không thiết yếu theo sampling policy;
- từ chối batch mới;
- trì hoãn email hoặc notification;
- bảo vệ capacity cho reconciliation và recovery.

Không shed các công việc đã được xác nhận accepted nếu chúng có cam kết phải xử lý, trừ khi có quy trình bù trừ và thông báo phù hợp.

## 7. Concurrency limit và worker pool

Queue capacity kiểm soát số công việc đang chờ; concurrency limit kiểm soát số công việc đang chạy. Cả hai cần phối hợp.

Nếu concurrency quá thấp, throughput không tận dụng được năng lực. Nếu quá cao, hệ thống có thể cạn connection, memory, CPU hoặc quota downstream.

### 7.1 Ước lượng concurrency

Có thể ước lượng concurrency ban đầu bằng Little’s Law:

\[
N \approx \lambda T
\]

Trong đó N là số công việc đồng thời cần có, λ là throughput mục tiêu và T là thời gian xử lý trung bình. Ví dụ, mục tiêu 100 tác vụ mỗi giây với thời gian xử lý 0,2 giây cần khoảng 20 tác vụ đồng thời ở trạng thái ổn định.

Đây chỉ là ước lượng. Cần thử tải để xác định điểm mà throughput không còn tăng nhưng latency, lock hoặc resource contention tăng nhanh. Concurrency phải bị giới hạn bởi capacity của dependency, không chỉ CPU của worker.

### 7.2 Queue và worker pool

Một cấu hình worker pool cần có:

- số worker tối thiểu/tối đa;
- queue capacity;
- task timeout/deadline;
- rejection policy;
- shutdown behavior;
- task cancellation;
- metric active/queued/rejected;
- cách phục hồi task khi process restart.

Ví dụ Java với queue hữu hạn:

~~~java
int workers = 8;
int queueCapacity = 500;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    workers,
    workers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Ví dụ này giới hạn 8 tác vụ chạy đồng thời và 500 tác vụ chờ. Khi queue đầy, AbortPolicy từ chối task mới bằng RejectedExecutionException. Ứng dụng cần bắt và chuyển lỗi đó thành phản hồi overload phù hợp. Không bắt exception rồi âm thầm bỏ task nếu caller đã được thông báo accepted.

### 7.3 CallerRunsPolicy và tác động backpressure

CallerRunsPolicy có thể khiến thread gọi thực hiện task khi pool và queue đầy, tạo backpressure tự nhiên. Tuy nhiên, nếu thread đó là request thread hoặc event loop, nó có thể bị block và ảnh hưởng các request khác.

Kiểm thử cần xác minh:

- thread nào thực thi task bị từ chối;
- request latency tăng đến mức nào;
- event loop có bị block không;
- timeout và cancellation có hoạt động;
- caller có bị giữ connection quá lâu không.

Không chọn rejection policy chỉ dựa vào tính tiện lợi. Cần biết nó làm thay đổi nơi thực thi và tác động đến tài nguyên nào.

### 7.4 Shutdown và deploy

Khi process dừng hoặc deploy, queue trong bộ nhớ có thể mất. Cần xác định:

- có ngừng nhận task mới trước shutdown không;
- worker có drain task đang chạy không;
- task đang chờ có được persist không;
- timeout graceful shutdown là bao lâu;
- task bị interrupt có được retry an toàn không;
- lease hoặc lock có hết hạn để worker khác tiếp quản không.

Với công việc quan trọng, in-memory queue thường không đủ nếu không có nguồn dữ liệu bền vững để tái tạo.

## 8. Deadline, expiration và công việc hết hạn

Một công việc có thể vẫn nằm trong queue nhưng không còn giá trị khi bắt đầu xử lý. Ví dụ, cập nhật trạng thái giao diện sau 2 giây có thể hữu ích, nhưng sau 20 phút thì không còn cần thiết.

Mỗi job nên có thể có:

- created_at;
- deadline hoặc expires_at;
- priority;
- tenant/job type;
- idempotency key;
- attempt count;
- payload reference;
- correlation ID.

Worker cần kiểm tra deadline trước khi thực hiện side effect. Nếu công việc đã hết hạn, đánh dấu expired hoặc coalesce theo chính sách, không tiếp tục xử lý chỉ vì message còn tồn.

### 8.1 Queue age quan trọng hơn depth trong nhiều tình huống

Oldest age cho biết công việc cũ nhất đã chờ bao lâu. Nếu queue depth tăng nhưng oldest age vẫn thấp do throughput cao, rủi ro có thể khác với queue depth thấp nhưng một partition bị kẹt nhiều giờ.

Theo dõi:

- oldest message age;
- p50/p95 queue wait;
- số công việc quá deadline;
- age theo tenant, partition và priority;
- số message bị redeliver;
- thời gian xử lý từ lúc accepted đến completed.

### 8.2 Expiration và cleanup

Cleanup cần tránh xóa message còn phải xử lý. Có thể:

- chuyển expired job sang trạng thái terminal;
- lưu metadata để audit;
- xóa payload lớn sau retention;
- giữ idempotency record đủ lâu để chống retry muộn;
- archive kết quả hoàn tất;
- tách cleanup khỏi luồng xử lý chính.

Retention phải phối hợp với retry window, reconciliation window và yêu cầu audit. Nếu xóa deduplication record quá sớm, message cũ được phát lại có thể tạo side effect trùng.

## 9. Retry queue và dead-letter queue

Retry là một nguồn tăng backlog. Nếu worker lỗi và đưa message trở lại queue ngay lập tức, nó có thể chiếm capacity và ngăn công việc mới được xử lý.

### 9.1 Retry có giới hạn

Định nghĩa:

- lỗi nào có thể retry;
- số lần tối đa;
- exponential backoff và jitter;
- tổng thời gian retry;
- deadline của công việc;
- retry budget theo dependency;
- cách xử lý kết quả chưa xác định;
- idempotency và deduplication.

Không retry lỗi validation hoặc contract violation vô hạn. Các lỗi này thường cần cách ly và điều tra.

### 9.2 Delayed retry

Đưa message thất bại vào delayed queue hoặc retry topic giúp tách công việc đang chờ retry khỏi luồng chính. Tuy nhiên, delayed queue cũng cần capacity, retention và chính sách expiration.

Khi dependency phục hồi, không phát lại toàn bộ delayed message cùng lúc. Dùng rate limit, jitter và giới hạn concurrency để tránh retry storm.

### 9.3 Dead-letter queue

DLQ giữ message vượt quá số lần retry hoặc không thể xử lý tự động. DLQ không phải nơi lưu trữ vô hạn. Cần:

- quota và retention;
- cảnh báo theo depth và oldest age;
- phân loại nguyên nhân;
- quyền truy cập và quy trình xử lý;
- replay có kiểm soát;
- audit cho thao tác sửa và phát lại;
- xác minh idempotency khi replay.

Poison message không nên được đưa lại queue chính liên tục. Nó có thể gây vòng lặp lỗi và chiếm capacity. Cách ly message, giữ bằng chứng và xử lý theo quy trình.

## 10. Fairness và ưu tiên công việc

Nếu một nhóm công việc tạo tải lớn, nó có thể chiếm toàn bộ queue và worker, khiến tác vụ quan trọng bị đói tài nguyên.

### 10.1 Priority queue

Có thể chia thành:

- critical;
- high;
- normal;
- bulk/background.

Nhưng priority cao có thể làm starvation cho priority thấp nếu không có cơ chế công bằng. Cần đặt quota hoặc weighted scheduling để mọi nhóm được phục vụ theo chính sách.

### 10.2 Tenant isolation

Một tenant gửi burst lớn không nên chiếm hết capacity của các tenant khác. Có thể dùng:

- per-tenant queue quota;
- concurrency limit;
- token bucket;
- weighted fair queue;
- reserved capacity;
- maximum payload size;
- admission rate theo tenant.

Kiểm tra cả tenant bình thường và tenant gây tải cao. Đo latency và completion rate theo tenant để phát hiện noisy neighbor.

### 10.3 Partition và ordering

Partition theo key giúp giữ thứ tự cho một đối tượng hoặc nhóm nghiệp vụ, nhưng partition nóng có thể tạo backlog riêng. Queue depth tổng có thể thấp trong khi một partition đã quá tải.

Theo dõi lag và oldest age theo partition. Nếu tăng partition hoặc đổi key, cần xem xét thứ tự xử lý, idempotency và khả năng replay.

## 11. Tính bền vững và bảo toàn công việc khi queue đầy

Với công việc đã được xác nhận accepted, hệ thống cần bảo đảm nó được lưu bền vững hoặc có nguồn để tái tạo. Không được trả accepted trước khi message/job đã được ghi vào nơi có durability phù hợp.

### 11.1 Acceptance boundary

Xác định chính xác thời điểm request được xem là accepted:

- đã vào in-memory queue;
- đã commit vào database;
- broker đã xác nhận publish;
- message đã được replicate theo durability policy;
- outbox record đã commit cùng transaction nghiệp vụ.

Nếu chỉ vào memory queue, process restart có thể làm mất task. Nếu broker xác nhận trước khi replicate đủ mức yêu cầu, có thể mất message khi failover. Acceptance contract cần nói rõ điều gì đã được bảo đảm.

### 11.2 Queue đầy khi công việc có giá trị cao

Với lệnh thanh toán, tạo đơn hoặc yêu cầu xóa dữ liệu, không nên drop im lặng. Các lựa chọn:

- từ chối trước acceptance với mã overload rõ ràng;
- lưu vào durable queue có quota và xác nhận thành công sau commit;
- defer upstream nếu caller có thể giữ operation;
- dùng admission token để giới hạn acceptance;
- tách critical queue với capacity được dành riêng.

Nếu hệ thống đã trả accepted, cần giữ operation ID để caller tra cứu. Nếu không thể giữ công việc, cập nhật trạng thái và bù trừ theo hợp đồng nghiệp vụ.

### 11.3 Queue và database cùng một transaction

Transactional outbox có thể bảo đảm thay đổi nghiệp vụ và yêu cầu phát event được ghi cùng transaction. Tuy nhiên, outbox table vẫn cần giới hạn tăng trưởng, index và cleanup. Publisher chậm có thể khiến bảng outbox phình to.

Theo dõi tuổi record chưa publish, tốc độ publish, dung lượng bảng và checkpoint cleanup. Không xóa outbox chưa được publish chỉ để giảm backlog.

## 12. Thiết kế kiểm thử bounded queue

Mỗi kịch bản nên xác định capacity, arrival rate, service rate, loại công việc, policy khi đầy, trạng thái mong đợi và bằng chứng.

### 12.1 Kiểm thử queue capacity

1. Cấu hình capacity nhỏ và xác minh giá trị runtime.
2. Gửi công việc ở tốc độ thấp hơn service rate.
3. Tăng tốc độ đến vượt service rate trong thời gian xác định.
4. Quan sát depth và oldest age tăng.
5. Đưa queue đến ngưỡng warning và admission reduction.
6. Đưa queue đến giới hạn cứng.
7. Xác minh policy block/reject/shed/defer đúng cấu hình.
8. Kiểm tra memory, disk, thread và connection không vượt ngân sách.
9. Giảm arrival rate để worker drain backlog.
10. Xác minh queue trở về mức bình thường và không mất hoặc trùng công việc.

### 12.2 Kiểm thử producer nhanh hơn consumer

Giả thuyết: khi producer nhanh hơn consumer, hệ thống giữ backlog trong capacity và truyền backpressure hoặc từ chối trước khi tài nguyên cạn.

Thử nhiều tỷ lệ λ/μ:

- λ thấp hơn μ;
- λ gần μ;
- λ cao hơn μ trong burst ngắn;
- λ cao hơn μ kéo dài;
- λ tăng đột ngột rồi giảm;
- consumer dừng hoàn toàn trong một khoảng thời gian.

Đo tốc độ tăng depth, thời gian đạt ngưỡng, rejection rate, oldest age và thời gian drain. Kiểm tra hệ thống không tự mở rộng vô hạn hoặc tiếp tục nhận công việc vượt capacity.

### 12.3 Kiểm thử consumer chậm hoặc dừng

Tạo consumer xử lý chậm, bị pause hoặc mất kết nối dependency. Xác minh:

- queue tăng đến giới hạn;
- producer nhận tín hiệu backpressure;
- retry không chiếm hết queue;
- critical job vẫn được phục vụ theo policy;
- khi consumer phục hồi, backlog drain với tốc độ an toàn;
- downstream không bị quá tải do replay.

### 12.4 Kiểm thử queue đầy

Khi queue đầy, kiểm tra từng hành vi:

- producer block có thời hạn rồi được giải phóng;
- reject trả mã và nội dung rõ;
- shed chỉ loại công việc được phép bỏ;
- coalesce giữ trạng thái mới nhất đúng key;
- accepted job không biến mất;
- retry cùng idempotency key không tạo job thứ hai;
- metric rejection và queue saturation được cập nhật.

### 12.5 Kiểm thử process restart

Với in-memory queue, restart process khi có công việc đang chờ. Xác minh chính sách mất/khôi phục đúng thiết kế. Với persistent queue, restart broker hoặc worker và kiểm tra message không mất, offset/lease đúng, không có side effect trùng.

Không giả định mọi message được xử lý exactly-once. Xác định delivery semantics thực tế và kiểm tra idempotency ở consumer.

## 13. Fault injection cho queue và quá tải

Fault injection nên tạo các điều kiện khiến backlog hình thành và kiểm tra khả năng hệ thống tự bảo vệ.

| Fault | Cách tạo | Kết quả cần xác minh |
|---|---|---|
| Consumer slowdown | Tăng thời gian xử lý | Queue có giới hạn, oldest age cảnh báo |
| Consumer outage | Dừng consumer có kiểm soát | Producer bị backpressure/reject khi đạt ngưỡng |
| Downstream timeout | Dependency chậm hoặc timeout | Retry có giới hạn, queue không phình vô hạn |
| Burst producer | Tăng arrival rate đột ngột | Capacity và load shedding hoạt động |
| Large payload | Gửi payload gần giới hạn | Message size limit và memory budget được bảo vệ |
| Poison message | Một message luôn lỗi | Chuyển DLQ sau số lần retry quy định |
| Broker disk pressure | Giới hạn storage thử nghiệm | Producer bị chặn/từ chối trước khi broker mất ổn định |
| Worker crash | Dừng worker khi đang xử lý | Lease/re-delivery và idempotency đúng |
| Retry storm | Làm dependency lỗi hàng loạt | Backoff, jitter và retry budget ngăn burst |
| Hot partition | Dồn key vào một partition | Lag riêng được phát hiện và cách ly |
| Tenant noisy neighbor | Một tenant gửi burst | Quota/fairness bảo vệ tenant khác |
| Scheduler catch-up | Tạo nhiều job quá hạn | Catch-up rate và concurrency được giới hạn |

### 13.1 Xác định điều kiện dừng

Trước khi chạy fault, xác định capacity tối đa, resource threshold, phạm vi queue, thời lượng và phương án cleanup. Dừng thử nghiệm nếu memory/disk chạm ngưỡng an toàn, hệ thống ngoài phạm vi bị ảnh hưởng, công cụ fault không còn kiểm soát được, hoặc công việc có nguy cơ mất mà không thể tái tạo.

Ghi lại fault ID, thời điểm, target, tỷ lệ lỗi, tải nền và điều kiện dừng. Sau thử nghiệm, xác minh fault đã được gỡ và queue đang drain.

## 14. Đo SLI/SLO và backlog recovery

Một queue ổn định cần được đánh giá bằng cả trạng thái queue và kết quả nghiệp vụ.

### 14.1 Chỉ số quan sát

| Chỉ số | Ý nghĩa |
|---|---|
| Queue depth | Số công việc đang chờ |
| Oldest message age | Tuổi công việc chờ lâu nhất |
| Queue wait p50/p95/p99 | Phân bố thời gian chờ |
| Arrival rate | Tốc độ công việc đến |
| Completion rate | Tốc độ công việc hoàn tất |
| In-flight count | Số công việc đang xử lý |
| Rejection rate | Tỷ lệ công việc bị từ chối |
| Backpressure duration | Thời gian upstream bị giảm tốc |
| Retry rate | Tỷ lệ công việc phải thử lại |
| DLQ depth and age | Số lượng và tuổi message cách ly |
| Estimated drain time | Thời gian ước lượng để xử lý backlog |
| Resource utilization | Memory, disk, thread, connection, CPU |
| Expired job count | Số công việc hết deadline trước khi xử lý |
| Business completion rate | Tỷ lệ công việc đạt kết quả nghiệp vụ |
| Duplicate side-effect rate | Tỷ lệ tác động bị lặp |

Metric nên được phân tách theo queue, tenant, priority, partition và job type khi cần. Tránh đưa message ID hoặc user ID có cardinality cao vào label metric.

### 14.2 SLO queue và SLO nghiệp vụ

Ví dụ SLO minh họa:

- 99% job loại A bắt đầu xử lý trong 5 giây sau acceptance.
- 99,9% job được accepted có kết quả cuối trong 2 phút.
- Queue oldest age của luồng quan trọng không vượt 30 giây.
- Rejection được trả trong 100 ms khi capacity đã đầy.
- Backlog sau burst được drain trong 10 phút mà không vượt resource budget.
- Không mất job đã accepted và không có side effect trùng trong kịch bản retry/restart.

SLO cần dựa trên cam kết sản phẩm và thời hạn nghiệp vụ. Một queue depth thấp không chứng minh SLO đạt nếu job vẫn bị kẹt ở một partition hoặc DLQ.

### 14.3 Đánh giá khả năng phục hồi backlog

Sau khi tải giảm hoặc dependency phục hồi, đo:

- thời điểm arrival rate trở lại bình thường;
- thời điểm service rate vượt arrival rate;
- thời gian oldest age giảm;
- thời gian backlog trở về baseline;
- tỷ lệ job hết hạn;
- retry/DLQ tăng thêm;
- downstream latency khi replay;
- thời điểm business completion rate ổn định.

Nếu backlog chỉ giảm khi ngừng toàn bộ traffic mới, hệ thống chưa có năng lực phục hồi trong điều kiện vận hành bình thường. Có thể cần capacity headroom hoặc admission control mạnh hơn.

## 15. Ví dụ tổng hợp: queue gửi thông báo

Giả sử Notification service nhận 1.000 job mỗi giây nhưng nhà cung cấp email chỉ cho phép xử lý 600 email mỗi giây. Nếu không giới hạn, queue tăng 400 job mỗi giây. Sau 15 phút, backlog tăng khoảng 360.000 job.

Thiết kế:

- Queue persistent với capacity hữu hạn.
- Admission quota theo tenant.
- Worker concurrency được giới hạn theo quota nhà cung cấp.
- Rate limiter giới hạn tốc độ gửi.
- Job có deadline và idempotency key.
- Retry dùng delayed queue, exponential backoff và jitter.
- Poison message chuyển DLQ.
- Công việc cập nhật trạng thái có thể coalesce theo recipient và loại thông báo nếu hợp đồng cho phép.
- Email quan trọng có priority riêng và capacity dự phòng.

Kịch bản kiểm thử:

1. Đo baseline với provider giả lập ở tốc độ 600 email/giây.
2. Tăng producer lên 1.000 job/giây trong 10 phút.
3. Xác minh queue depth tăng nhưng không vượt capacity.
4. Xác minh admission controller giảm tốc hoặc reject đúng policy khi đạt ngưỡng.
5. Làm provider trả 429 và Retry-After.
6. Kiểm tra worker không retry dồn và delayed queue cũng có giới hạn.
7. Tạo một poison message để xác minh DLQ.
8. Giảm producer về 300 job/giây.
9. Theo dõi backlog drain, oldest age và provider latency.
10. Đối soát job accepted, rejected, expired, sent và DLQ.
11. Xác minh không có email gửi trùng do retry hoặc worker restart.

Nếu người dùng đã được thông báo email accepted, job cần được lưu bền vững. Nếu queue đầy trước acceptance, API phải từ chối rõ ràng. Không được trả “đã gửi” khi chỉ mới ghi nhận yêu cầu.

## 16. Bằng chứng và báo cáo kiểm thử

Một báo cáo cần giúp tái dựng quá trình queue tăng, đạt ngưỡng, áp dụng policy và drain sau fault.

Lưu tối thiểu:

- queue name, loại queue và cấu hình runtime;
- capacity cứng, warning threshold và quota;
- payload size distribution;
- worker count, concurrency và service rate;
- arrival rate và tải nền;
- queue depth, oldest age và wait-time percentiles;
- thời điểm admission reduction, block, reject hoặc shed;
- memory, disk, thread, connection và CPU;
- retry attempts, delayed queue và DLQ;
- operation ID hoặc message ID đã lọc;
- số job accepted, completed, rejected, expired và duplicate;
- thời gian backlog drain;
- business SLI/SLO trước, trong và sau fault;
- fault ID, timeline, cleanup và giới hạn còn lại.

### 16.1 Mẫu timeline

| Mốc | Sự kiện | Bằng chứng |
|---|---|---|
| T0 | Baseline | Depth, age, arrival/service rate, resources |
| T1 | Bắt đầu burst hoặc fault | Fault ID, producer rate, consumer state |
| T2 | Queue tăng | Depth, oldest age, estimated drain |
| T3 | Chạm warning threshold | Admission policy và alert |
| T4 | Queue đầy | Reject/block/shed metrics và API response |
| T5 | Fault kết thúc | Dependency/consumer health |
| T6 | Backlog drain | Completion rate, age và resource utilization |
| T7 | Ổn định | SLI/SLO, job reconciliation, DLQ |

Không kết luận PASS chỉ vì queue không vượt capacity. Cần xác minh công việc accepted không mất, công việc bị từ chối được phản hồi rõ, tài nguyên không vượt ngân sách và backlog phục hồi trong mục tiêu.

## 17. Sai lầm thường gặp

- **Dùng queue không giới hạn để hấp thụ burst:** chỉ trì hoãn lỗi và làm tài nguyên cạn. Đặt capacity cứng và policy khi đầy.
- **Chỉ giới hạn số message:** payload có thể có kích thước rất khác nhau. Giới hạn cả byte, message size và memory budget.
- **Chỉ theo dõi depth:** bỏ qua queue age, partition lag và deadline. Theo dõi oldest age và wait-time percentile.
- **Đặt capacity theo dung lượng tối đa của máy:** không dành headroom cho request, GC, cache và recovery. Dùng budget riêng và hệ số an toàn.
- **Block producer vô thời hạn:** giữ thread và connection, làm lỗi lan truyền. Dùng bounded wait hoặc reject.
- **Trả accepted trước khi persist:** process restart có thể làm mất job. Xác định acceptance boundary.
- **Retry ngay lập tức:** tạo retry storm và chiếm queue. Dùng delayed retry, backoff, jitter và retry budget.
- **Để DLQ không giới hạn:** poison message chuyển vấn đề sang một queue khác. Đặt quota, retention và alert.
- **Không đặt deadline cho job:** công việc cũ tiếp tục tiêu thụ capacity dù không còn giá trị. Dùng expiration và kiểm tra trước side effect.
- **Không cô lập tenant:** một tenant có thể chiếm toàn bộ capacity. Áp dụng quota và fair scheduling.
- **Tăng concurrency mà không xét downstream:** làm dependency quá tải. Đặt giới hạn theo năng lực nhỏ nhất trong chuỗi.
- **Replay backlog ở tốc độ tối đa:** gây quá tải trở lại. Giới hạn replay rate và theo dõi downstream.
- **Xóa job accepted để giảm backlog:** vi phạm cam kết xử lý. Chỉ shed công việc được phép bỏ và lưu audit.
- **Không kiểm tra restart/shutdown:** in-memory queue có thể mất job hoặc xử lý trùng. Kiểm thử durability và idempotency.
- **Coi queue drain là phục hồi hoàn tất:** job có thể đã hết hạn hoặc tạo side effect sai. Đối soát kết quả nghiệp vụ.

## 18. Checklist hoàn tất

Trước khi kết luận hàng đợi được giới hạn và có khả năng phục hồi, hãy xác nhận:

- [ ] Đã xác định arrival rate, service rate, queue depth, queue age và service time.
- [ ] Capacity được tính theo memory, storage, deadline và drain objective.
- [ ] Có giới hạn cả số lượng và kích thước/dung lượng payload.
- [ ] Queue có warning threshold và hard limit.
- [ ] Chính sách khi đầy được xác định: block, reject, shed, defer, persist hoặc coalesce.
- [ ] API phân biệt accepted với rejected và chỉ xác nhận sau durable acceptance.
- [ ] Backpressure và admission control truyền tín hiệu đến upstream.
- [ ] Worker concurrency phù hợp năng lực dependency.
- [ ] Tenant, priority và partition được bảo vệ khỏi starvation/noisy neighbor.
- [ ] Job có deadline/expiration và chính sách xử lý khi hết hạn.
- [ ] Retry có giới hạn, backoff, jitter, idempotency và delayed queue.
- [ ] DLQ có capacity, retention, alert và quy trình replay.
- [ ] Shutdown/restart không làm mất hoặc nhân đôi công việc ngoài semantics đã định.
- [ ] Đã kiểm thử burst, consumer slowdown/outage, queue full, poison message và retry storm.
- [ ] Memory, disk, thread, connection và downstream load nằm trong ngân sách.
- [ ] Backlog drain và business completion đạt SLO sau fault.
- [ ] Báo cáo có cấu hình runtime, timeline, queue metrics, reconciliation và giới hạn còn lại.

## Kết luận

Hàng đợi cần giới hạn để biến quá tải thành một trạng thái có thể kiểm soát. Capacity phải dựa trên bộ nhớ, dung lượng lưu trữ, năng lực xử lý, deadline và thời gian drain; khi queue đầy, hệ thống cần block có thời hạn, từ chối, giảm tải, defer hoặc coalesce theo ngữ nghĩa nghiệp vụ. Kết hợp admission control, backpressure, concurrency limit, retry có giới hạn và theo dõi queue age giúp bảo vệ tài nguyên và giữ công việc quan trọng. Kiểm thử phải chứng minh cả công việc được accepted, công việc bị từ chối, tính toàn vẹn sau restart và khả năng drain backlog sau khi fault kết thúc.

